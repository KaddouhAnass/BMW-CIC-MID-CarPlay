"""Public-only envelope regression; never load a private vendor binary."""
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import probe_gf_memory_contract as p


class SyntheticElf:
    def __init__(self,good=True):
        data=bytearray([0x5a])*p.RX_EXT
        if good:
            for lit in p.GOT_LITERALS.values():
                struct.pack_into("<I",data,lit,0x19128-lit)
        self.data=bytes(data)

    def offset(self,addr,size):
        if addr<0 or addr+size>len(self.data):
            raise ValueError("out of mapping")
        return addr


class MemoryProbeEnvelope(unittest.TestCase):
    def test_unknown_reference_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"bad.so"
            path.write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                p.run(path,"/no/emulator")

    def test_case_inventory(self):
        self.assertEqual(set(p.EXTENTS),{name for name,_,_ in p.MATRIX})
        self.assertEqual(sum(len(list(cases())) for _,cases,_ in p.MATRIX),77)
        self.assertEqual(len(p.STATIC_SITES),19)

    def test_extended_rx_and_rw_do_not_overlap(self):
        f=p.MemoryFixture(SyntheticElf(),"gf_surface_free")
        self.assertEqual(f.image[0x13020:0x130b4],bytes([0x5a])*0x94)
        self.assertEqual(struct.unpack_from("<8I",f.image,52)[4:7],(p.RX_EXT,p.RX_EXT,5))
        self.assertEqual(struct.unpack_from("<8I",f.image,84)[1:3],(p.RX_EXT,p.DATA))
        self.assertEqual(struct.unpack_from("<8I",f.image,84)[4:7],(p.RW_SIZE,p.RW_SIZE,6))
        self.assertLessEqual(p.BASE+p.RX_EXT,p.DATA)

    def test_got_literal_relocated_only_to_synthetic_data(self):
        e=SyntheticElf()
        f=p.MemoryFixture(e,"gf_context_create")
        off,size=p.EXTENTS["gf_context_create"]
        lit=p.GOT_LITERALS["gf_context_create"]
        actual=bytes(f.image[off:off+size]);expected=bytearray(e.data[off:off+size])
        struct.pack_into("<I",expected,lit-off,p.GOT-(p.BASE+lit))
        self.assertEqual(actual,bytes(expected))
        self.assertEqual(struct.unpack_from("<II",f.image,p.RX_EXT+p.GOT-p.DATA+0x220),(p.MUTEX,p.HEAD))

    def test_unexpected_got_rejected(self):
        with self.assertRaisesRegex(ValueError,"GOT base"):
            p.MemoryFixture(SyntheticElf(False),"gf_context_create")

    def test_out_of_range_refused(self):
        f=p.MemoryFixture(SyntheticElf(),"gf_surface_free")
        with self.assertRaises(ValueError):
            f.words(p.DATA+p.RW_SIZE,[0])
        with self.assertRaises(ValueError):
            f.reserve(p.RX_EXT-1,2)
        with self.assertRaises(ValueError):
            f.reserve(0x13020,4)

    def test_shims_fit_and_duplicate_refused(self):
        f=p.MemoryFixture(SyntheticElf(),"iod_surface_get_by_sid")
        self.assertEqual(f.output_shim("reply",0,"reply",2),p.BASE+0x400)
        self.assertEqual(f.output_shim("offset",0,"offset",1),p.BASE+0x500)
        self.assertEqual(f.image[0x600:0x700],bytes(0x100))
        with self.assertRaises(ValueError):
            f.output_shim("reply",0,"reply")
        with self.assertRaises(ValueError):
            f.output_shim("unknown",0,"invalid")
        with self.assertRaises(ValueError):
            f.output_shim("long",0,"reply",10)

    def test_two_free_dispatch(self):
        f=p.MemoryFixture(SyntheticElf(),"gf_context_free")
        ptr=f.two_frees(p.SCRATCH,"first","second")
        self.assertEqual(ptr,p.BASE+0x300)
        self.assertEqual(len(f.records),2)
        self.assertEqual(f.image[0x380:0x400],bytes(0x80))


if __name__=="__main__":unittest.main()
