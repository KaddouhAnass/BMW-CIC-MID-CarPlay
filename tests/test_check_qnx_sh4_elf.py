"""Test only the static verifier with synthetic ELF headers, not executables."""
import pathlib
import struct
import tempfile
import unittest
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from check_qnx_sh4_elf import inspect

def sample(machine=42, flags=9, loader=b"/usr/lib/ldqnx.so.2\0", klass=1, endian=1):
    ident = b"\x7fELF" + bytes([klass,endian,1]) + bytes(9)
    hdr = struct.pack("<HHIIIIIHHHHHH",2,machine,1,0,52,0,flags,52,32,1,0,0,0)
    ph = struct.pack("<IIIIIIII",3,84,0,0,len(loader),len(loader),4,1)
    return ident+hdr+ph+loader

class TestVerifier(unittest.TestCase):
    def run_sample(self,b,valid):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"test.elf";p.write_bytes(b)
            if valid:
                self.assertIn("PASS",inspect(p))
            else:
                with self.assertRaises(ValueError):inspect(p)
    def test_expected(self):self.run_sample(sample(),True)
    def test_wrong_machine(self):self.run_sample(sample(machine=62),False)
    def test_wrong_endian(self):self.run_sample(sample(endian=2),False)
    def test_wrong_class(self):self.run_sample(sample(klass=2),False)
    def test_wrong_loader(self):self.run_sample(sample(loader=b"/lib/ld-linux.so.2\0"),False)
    def test_wrong_sh_subtype(self):self.run_sample(sample(flags=12),False)
    def test_truncated(self):self.run_sample(sample()[:-1],False)

if __name__=="__main__":unittest.main()
