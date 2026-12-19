import pathlib,struct,tempfile,unittest,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from check_qnx_runtime_deps import audit

def sample(name=b"libc.so.2",rpath=False,bad_offset=False,terminated=True):
    base=0x1000;off=52+96
    loader=b"/usr/lib/ldqnx.so.2\0";dynoff=off+len(loader)
    strings=b"\0"+name+b"\0"
    entries=[(5,0),(10,len(strings)),(1,999 if bad_offset else 1)]
    if rpath:entries.append((15,1))
    if terminated:entries.append((0,0))
    str_off=dynoff+8*len(entries);entries[0]=(5,base+str_off)
    dyn=b"".join(struct.pack("<II",*e) for e in entries)
    size=str_off+len(strings)+4
    hdr=b"\x7fELF\x01\x01\x01"+bytes(9)+struct.pack("<HHIIIIIHHHHHH",2,42,1,base+size-4,52,0,9,52,32,3,0,0,0)
    load=struct.pack("<IIIIIIII",1,0,base,base,size,size,5,4096)
    interp=struct.pack("<IIIIIIII",3,off,base+off,base+off,len(loader),len(loader),4,1)
    d=struct.pack("<IIIIIIII",2,dynoff,base+dynoff,base+dynoff,len(dyn),len(dyn),4,4)
    return hdr+load+interp+d+loader+dyn+strings+bytes(4)
class RuntimeDepsTests(unittest.TestCase):
    def run_case(self,raw,ok):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"file";p.write_bytes(raw)
            if ok:self.assertEqual(audit(p),["libc.so.2"])
            else:
                with self.assertRaises(ValueError):audit(p)
    def test_expected(self):self.run_case(sample(),True)
    def test_legacy_sh3e_requires_opt_in(self):
        b=bytearray(sample());struct.pack_into("<I",b,36,8)
        self.run_case(b,False)
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"file";p.write_bytes(b)
            self.assertEqual(audit(p,allow_sh3e=True),["libc.so.2"])
    def test_wrong_lib(self):self.run_case(sample(b"libgf.so"),False)
    def test_rpath(self):self.run_case(sample(rpath=True),False)
    def test_bad_offset(self):self.run_case(sample(bad_offset=True),False)
    def test_missing_null(self):self.run_case(sample(terminated=False),False)
if __name__=="__main__":unittest.main()
