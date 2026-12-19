"""Static parsing tests; does not execute the ELF test fixture."""
import pathlib
import struct
import sys
import tempfile
import unittest
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from probe_qnx_host import tiny_i386, elf_info

def dynamic_fixture():
    raw=b"/lib/ld-linux.so.2\0"
    ident=b"\x7fELF\x01\x01\x01"+bytes(9)
    hdr=struct.pack("<HHIIIIIHHHHHH",2,3,1,0,52,0,0,52,32,1,0,0,0)
    return ident+hdr+struct.pack("<IIIIIIII",3,84,0,0,len(raw),len(raw),4,1)+raw

class ProbeTests(unittest.TestCase):
    def read(self,raw):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"fixture";p.write_bytes(raw)
            return elf_info(p)
    def test_tiny_header(self):
        raw=tiny_i386()
        self.assertEqual(raw[:7],b"\x7fELF\x01\x01\x01")
        self.assertEqual(struct.unpack_from("<H",raw,18)[0],3)
        self.assertEqual(raw[84:],b"\xb8\x01\x00\x00\x00\x31\xdb\xcd\x80")
    def test_dynamic(self):
        self.assertEqual(self.read(dynamic_fixture())["interpreter"],"/lib/ld-linux.so.2")
    def test_static_rejected(self):
        with self.assertRaises(ValueError):self.read(tiny_i386())
    def test_truncation(self):
        with self.assertRaises(ValueError):self.read(dynamic_fixture()[:-1])
    def test_non_i386(self):
        raw=bytearray(dynamic_fixture());raw[18]=42
        with self.assertRaises(ValueError):self.read(raw)

if __name__=="__main__":unittest.main()
