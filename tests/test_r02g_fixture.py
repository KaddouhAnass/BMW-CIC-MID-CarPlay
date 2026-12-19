import json
import tempfile
import unittest
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from r02g_fixture import verify,sha,fnv
class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.src=self.root/"fixture.c";self.src.write_bytes(b"fixture")
        self.m={"schema":1,"fixture":"motion","width":800,"height":480,"fps":30,"frames":30,
                "stream_bytes":100,"stream_sha256":sha(b"a"),"reference_yuv_sha256":sha(b"b"),
                "reference_packed_sha256":sha(b"c"),"source_sha256":sha(b"fixture")}
        self.write()
    def write(self): (self.root/"manifest.json").write_text(json.dumps(self.m))
    def tearDown(self):self.tmp.cleanup()
    def test_valid(self):self.assertEqual(verify(self.root)["fixture"],"motion")
    def test_tamper(self):
        self.src.write_bytes(b"changed")
        with self.assertRaises(ValueError):verify(self.root)
    def test_missing(self):
        self.src.unlink()
        with self.assertRaises(ValueError):verify(self.root)
    def test_wrong_dimensions(self):
        self.m["width"]=640;self.write()
        with self.assertRaises(ValueError):verify(self.root)
    def test_fnv(self):self.assertEqual(fnv(b"hello"),0x4f9f2cab)
if __name__=="__main__":unittest.main()
