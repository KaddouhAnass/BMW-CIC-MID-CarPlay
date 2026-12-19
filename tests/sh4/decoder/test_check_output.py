import contextlib
import io
import tempfile
import unittest
from pathlib import Path
import check_output as c

class OracleTests(unittest.TestCase):
    def setUp(self):
        self.saved = c.W,c.H,c.FRAMES,c.YUV,c.PACKED
        c.W,c.H,c.FRAMES,c.YUV,c.PACKED=2,2,2,6,8
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.yuv=self.root/"ref.yuv"; self.yuv.write_bytes(b"abcdefABCDEF")
        self.packed=self.root/"ref.argb"; self.packed.write_bytes(b"12345678ABCDEFGH")
        self.out=self.root/"out"
        self.frames=b"abcdef12345678ABCDEFABCDEFGH"
        self.cap=4*1024*1024
        self.meta=(0x31453252,1,0,2,50,8,122,128,self.cap,0,0,3,0,0,4,4)
        self.valid=self.frames+c.TRAILER.pack(*self.meta)

    def tearDown(self):
        c.W,c.H,c.FRAMES,c.YUV,c.PACKED=self.saved
        self.tmp.cleanup()

    def check(self, data):
        self.out.write_bytes(data)
        with contextlib.redirect_stdout(io.StringIO()):
            return c.check(self.out,self.yuv,self.packed,50,0,4,self.cap)

    def test_valid(self):
        self.assertEqual(self.check(self.valid),122)

    def test_pixel_mismatch(self):
        for index in (0,6,14,20):
            corrupted=bytearray(self.valid)
            corrupted[index]^=1
            with self.subTest(index=index), self.assertRaisesRegex(ValueError,"byte mismatch"):
                self.check(corrupted)

    def test_truncated(self):
        with self.assertRaises(ValueError):
            self.check(self.valid[:-1])

    def test_trailing(self):
        with self.assertRaises(ValueError):
            self.check(self.valid+b"x")

    def test_wrong_mode(self):
        meta=list(self.meta);meta[2]=1
        with self.assertRaisesRegex(ValueError,"Incorrect metadata"):
            self.check(self.frames+c.TRAILER.pack(*meta))

    def test_leak_or_fault(self):
        for index in (9,10,12,13):
            meta=list(self.meta);meta[index]=1
            with self.subTest(index=index), self.assertRaisesRegex(ValueError,"Invalid arena"):
                self.check(self.frames+c.TRAILER.pack(*meta))

    def test_wrong_cap(self):
        meta=list(self.meta);meta[8]=3*1024*1024
        with self.assertRaisesRegex(ValueError,"Invalid arena"):
            self.check(self.frames+c.TRAILER.pack(*meta))

if __name__ == "__main__":
    unittest.main(verbosity=2)
