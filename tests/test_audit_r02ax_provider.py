"""Non-executable artificial ELF records plus pinned public historical evidence."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import audit_r02ax_provider as ax

ROOT=Path(__file__).resolve().parents[1]
PRIOR=ROOT/"evidence/r02aw_native_audit.json"

def fixture():
    b=bytearray(0x1800)
    names=bytearray(b"\0")
    symbols=[(0,0,0,0,0,0)]
    for n in ax.FUNCTIONS:
        i=len(symbols);symbols.append((len(names),0x1800+i*16,8,0x12,0,1))
        names.extend(n.encode()+b"\0")
    for n,v,s,info,section in [("errno",0x2800,4,0x11,2),
                                ("_end",0x2900,0,0x10,0xfff1)]:
        symbols.append((len(names),v,s,info,0,section));names.extend(n.encode()+b"\0")
    soname=len(names);names.extend(b"libc.so.2\0")
    b[0x400:0x400+len(names)]=names
    for i,s in enumerate(symbols):struct.pack_into("<IIIBBH",b,0x200+i*16,*s)
    chain=[0]+list(range(2,len(symbols)))+[0]
    struct.pack_into("<"+"I"*(3+len(chain)),b,0x500,1,len(symbols),1,*chain)
    rel=[(0x2400,165,0x1800),(0x2404,(8<<8)|163,0),
         (0x2408,(8<<8)|1,2),(0x240c,(9<<8)|1,0)]
    for i,r in enumerate(rel):struct.pack_into("<IIi",b,0x700+i*12,*r)
    struct.pack_into("<IIi",b,0x750,0x2410,(1<<8)|164,0)
    tags=[(4,0x1500),(5,0x1400),(6,0x1200),(10,len(names)),(11,16),
          (14,soname),(3,0x2400),(7,0x1700),(8,48),(9,12),
          (23,0x1750),(2,12),(20,7),(0x6ffffffb,1),(0,0)]
    for i,t in enumerate(tags):struct.pack_into("<II",b,0x1000+i*8,*t)
    b[:16]=b"\x7fELF\x01\x01\x01"+bytes(9)
    struct.pack_into("<HHIIIIIHHHHHH",b,16,3,42,1,0x1800,52,0,9,52,32,3,0,0,0)
    struct.pack_into("<8I",b,52,1,0,0x1000,0,0x1000,0x1000,5,0x1000)
    struct.pack_into("<8I",b,84,1,0x1000,0x2000,0,0x800,0x900,6,0x1000)
    struct.pack_into("<8I",b,116,2,0x1000,0x2000,0,len(tags)*8,len(tags)*8,6,4)
    return b

class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path=Path(self.dir.name)/"provider"
        self.b=fixture()

    def obj(self):
        self.path.write_bytes(self.b)
        return ax.ProviderAudit(self.path)

    def change(self,offset,value,fmt="<I"):
        struct.pack_into(fmt,self.b,offset,value)

    def reject(self,offset,value,method="construct",fmt="<I"):
        self.change(offset,value,fmt)
        with self.assertRaises(ValueError):
            a=self.obj()
            if method=="relocations":a.relocations()
            if method=="exports":a.named_requirements()

    def test_prior_pinned(self):
        self.assertEqual(ax.read_prior(PRIOR),64)
    def test_modified_prior(self):
        p=Path(self.dir.name)/"prior";p.write_bytes(PRIOR.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"digest mismatch"):ax.read_prior(p)
    def test_fixture_passes_profile_but_not_real_pin(self):
        a=self.obj()
        self.assertEqual(len(a.named_requirements()),8)
        self.assertEqual(a.relocations()["total"],5)
        self.assertEqual(a.relocations()["by_type"],{"1":2,"163":1,"164":1,"165":1})
        with self.assertRaisesRegex(ValueError,"exact reference"):ax.audit(self.path,PRIOR)
    def test_errors_not_runtime_claims(self):
        self.obj()
        # Exercise the report path with a synthetic pin only; private production pin never changes.
        with patch.object(ax,"REFERENCE_SHA",hashlib.sha256(self.b).hexdigest()), patch.object(ax,"read_prior",return_value=64):
            r=ax.audit(self.path,PRIOR)
        self.assertIs(r["actual_target_runtime_tested"],False)
        self.assertIs(r["native_executable_bytes_rechecked"],False)
        self.assertIs(r["runtime_bindings_verified"],False)
    def test_wrong_cpu(self): self.reject(36,8)
    def test_nonexec_entry(self): self.reject(24,0x2400)
    def test_odd_entry(self): self.reject(24,0x1801)
    def test_wx_load(self): self.reject(52+24,7)
    def test_unaligned_mapping(self): self.reject(84+28,3)
    def test_overlap_mapping(self): self.reject(84+8,0x1800)
    def test_function_unmapped(self): self.reject(0x200+16+4,0x4000,"exports")
    def test_function_in_rw(self): self.reject(0x200+16+4,0x2400,"exports")
    def test_undefined_named(self): self.reject(0x200+16+14,0,fmt="<H")
    def test_function_size_overflow(self): self.reject(0x200+16+8,0xffffffff,"exports")
    def test_weak_requirement(self): self.reject(0x200+16+12,0x22,"exports",fmt="<B")
    def test_hidden_export(self): self.reject(0x200+16+13,2,"exports",fmt="<B")
    def test_errno_wrong_size(self): self.reject(0x200+8*16+8,8,"exports")
    def test_errno_unaligned(self): self.reject(0x200+8*16+4,0x2801,"exports")
    def test_errno_read_only(self): self.reject(0x200+8*16+4,0x1800,"exports")
    def test_dest_unaligned(self): self.reject(0x700,0x2401,"relocations")
    def test_dest_rx(self): self.reject(0x700,0x1800,"relocations")
    def test_duplicate_destination(self): self.reject(0x70c,0x2400,"relocations")
    def test_relative_addend_outside(self): self.reject(0x708,0x4000,"relocations")
    def test_missing_reloc_symbol(self): self.reject(0x710,163,"relocations")
    def test_dir32_addend_outside_object(self): self.reject(0x720,4,"relocations")
    def test_bad_end_marker(self): self.reject(0x200+9*16+4,0x28ff,"relocations")
    def test_plt_object(self): self.reject(0x754,(8<<8)|164,"relocations")
    def test_wrong_table_relocation(self): self.reject(0x754,(1<<8)|163,"relocations")
    def test_nonzero_got_addend(self): self.reject(0x714,1,"relocations")
    def test_hash_cycle(self): self.reject(0x500+16,1,"exports")
    def test_short_file(self):
        self.b=self.b[:-1]
        with self.assertRaises(ValueError):self.obj()

if __name__=="__main__": unittest.main()
