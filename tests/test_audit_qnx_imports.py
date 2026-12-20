"""Synthetic sectionless ELF fixtures; no original SDK or firmware needed."""
import pathlib
import struct
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from audit_qnx_imports import Elf, compare, requirements


def sample(provider=False, copy_size=80, func_kind=2, missing=False, versioned=False, reloc_kind=162):
    base=0x1000
    buf=bytearray(0x800)
    # Layout for structural test; not executable code.
    symoff=0x200; stroff=0x300; hashoff=0x380; reloff=0x400; dynoff=0x480; interoff=0x180
    names=b'\0func\0obj\0libc.so.2\0'; buf[stroff:stroff+len(names)]=names
    def sym(i,name,size,kind,defined):
        struct.pack_into('<IIIBBH',buf,symoff+16*i,name,0x1200 if defined else 0,size,0x10|kind,0,1 if defined else 0)
    sym(1,0 if missing else 1,8,func_kind,provider)
    sym(2,6,copy_size,1,True)
    struct.pack_into('<6I',buf,hashoff,1,3,1,0,2,0)
    tags=[(4,base+hashoff),(5,base+stroff),(6,base+symoff),(10,len(names)),(11,16)]
    if provider:
        tags.append((14,10))
    else:
        tags.extend([(1,10),(7,base+reloff),(8,24),(9,12)])
        struct.pack_into('<6I',buf,reloff,base+0x700,(1<<8)|164,0,base+0x704,(2<<8)|reloc_kind,0)
    if versioned: tags.append((0x6ffffff0,base+0x600))
    tags.append((0,0))
    for i,t in enumerate(tags):struct.pack_into('<2I',buf,dynoff+8*i,*t)
    loader=b'/usr/lib/ldqnx.so.2\0';buf[interoff:interoff+len(loader)]=loader
    buf[:16]=b'\x7fELF\x01\x01\x01'+bytes(9)
    struct.pack_into('<HHIIIIIHHHHHH',buf,16,3 if provider else 2,42,1,base+0x700,52,0,9,52,32,2 if provider else 3,0,0,0)
    struct.pack_into('<8I',buf,52,1,0,base,base,len(buf),len(buf),7,0x1000)
    struct.pack_into('<8I',buf,84,2,dynoff,base+dynoff,base+dynoff,len(tags)*8,len(tags)*8,6,4)
    if not provider:struct.pack_into('<8I',buf,116,3,interoff,base+interoff,base+interoff,len(loader),len(loader),4,1)
    return buf


class AuditTests(unittest.TestCase):
    def read(self,b):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'sample';p.write_bytes(b);return Elf(p)
    def test_copy_included(self):
        req,types=requirements(self.read(sample()));self.assertEqual(set(req),{'func','obj'});self.assertTrue(req['obj']['copy']);self.assertEqual(types,[162,164])
    def test_good(self):self.assertTrue(compare(self.read(sample()),self.read(sample(provider=True)))['all_symbols_matched'])
    def test_copy_size(self):self.assertFalse(compare(self.read(sample()),self.read(sample(provider=True,copy_size=84)))['all_symbols_matched'])
    def test_wrong_type(self):self.assertFalse(compare(self.read(sample()),self.read(sample(provider=True,func_kind=1)))['all_symbols_matched'])
    def test_missing(self):self.assertFalse(compare(self.read(sample()),self.read(sample(provider=True,missing=True)))['all_symbols_matched'])
    def test_versions(self):
        with self.assertRaises(ValueError):compare(self.read(sample()),self.read(sample(provider=True,versioned=True)))
    def test_unknown_relocation(self):
        with self.assertRaises(ValueError):requirements(self.read(sample(reloc_kind=99)))
    def test_truncated(self):
        with self.assertRaises(ValueError):self.read(sample()[:-1])
    def test_bad_hash_count(self):
        b=sample(); struct.pack_into('<I',b,0x384,0xffffffff)
        with self.assertRaises(ValueError):self.read(b)
    def test_unreachable_export(self):
        b=sample(provider=True);struct.pack_into("<I",b,0x390,0)
        self.assertFalse(compare(self.read(sample()),self.read(b))["all_symbols_matched"])
    def test_hash_cycle(self):
        b=sample(provider=True);struct.pack_into("<I",b,0x394,1)
        with self.assertRaises(ValueError):compare(self.read(sample()),self.read(b))
    def test_reloc_bounds(self):
        b=sample();struct.pack_into('<I',b,0x400,0xffffffff)
        with self.assertRaises(ValueError):requirements(self.read(b))


if __name__=='__main__':unittest.main()
