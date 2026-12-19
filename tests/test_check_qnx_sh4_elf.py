"""Test only the static verifier with synthetic ELF headers, not executables."""
import pathlib
import struct
import tempfile
import unittest
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from check_qnx_sh4_elf import inspect

def sample(machine=42, flags=9, loader=b"/usr/lib/ldqnx.so.2\0", klass=1, endian=1, entry=True, execute=True, dynamic=True):
    # Synthetic file layout, not executable instructions or actual QNX library.
    base=0x1000
    off=52+3*32
    dynoff=off+len(loader)
    payload=loader+bytes(8)+bytes(4)
    size=off+len(payload)
    ident=b"\x7fELF"+bytes([klass,endian,1])+bytes(9)
    hdr=struct.pack("<HHIIIIIHHHHHH",2,machine,1,base+dynoff+8 if entry else 0,52,0,flags,52,32,3,0,0,0)
    load=struct.pack("<IIIIIIII",1,0,base,base,size,size,5 if execute else 4,4096)
    interp=struct.pack("<IIIIIIII",3,off,base+off,base+off,len(loader),len(loader),4,1)
    dyn=struct.pack("<IIIIIIII",2 if dynamic else 0,dynoff,base+dynoff,base+dynoff,8,8,4,4)
    return ident+hdr+load+interp+dyn+payload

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
    def test_legacy_sh3e_requires_opt_in(self):
        self.run_sample(sample(flags=8),False)
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"legacy.elf";p.write_bytes(sample(flags=8))
            self.assertIn("subtype=0x8",inspect(p,allow_sh3e=True))
            p.write_bytes(sample(flags=12))
            with self.assertRaises(ValueError):inspect(p,allow_sh3e=True)
    def test_no_entry(self):self.run_sample(sample(entry=False),False)
    def test_no_exec_segment(self):self.run_sample(sample(execute=False),False)
    def test_no_dynamic(self):self.run_sample(sample(dynamic=False),False)
    def test_truncated(self):self.run_sample(sample()[:-1],False)

if __name__=="__main__":unittest.main()
