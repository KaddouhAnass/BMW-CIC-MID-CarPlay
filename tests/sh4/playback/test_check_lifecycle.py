"""Corruption and lifecycle-metadata rejection regression for the oracle."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
import check_lifecycle as c

class LifecycleOracleTests(unittest.TestCase):
    def setUp(self):
        self.saved=c.W,c.H,c.YUV,c.PACKED,c.CAP
        c.W,c.H,c.YUV,c.PACKED,c.CAP=2,2,6,8,512
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.yuv=self.root/"ref.yuv";self.rgb=self.root/"ref.argb"
        self.fixture=self.root/"fixture";self.fixture.write_bytes(b"x")
        self.output=self.root/"out"
        self.yuv.write_bytes(b"".join(bytes([i])*6 for i in range(30)))
        self.rgb.write_bytes(b"".join(bytes([i])*8 for i in range(30)))
        data=bytearray();front=0xffffffff
        for i in range(30):
            result,b,w,commit,a,k,ms,state=c.FAULTS.get(i,c.OK)
            if result==0:front=i
            data.extend(c.RECORD.pack(i,result&c.U32MAX,int(i in (2,22)),1+i//15,
                                      front,b,w,commit,a,k,ms,state))
            data.extend(bytes([i])*6)
            data.extend(bytes([0xa5 if front==c.U32MAX else front])*8)
        self.trailer=[0x31463252,2,1,30,1,24,24,17,2,2,3,4,5,0,2,104,6,1,17,
                      160,160,512,0,0,10,0,0,4,4,1]
        self.data=bytes(data)
        self.good=self.data+c.TRAILER.pack(*self.trailer)

    def tearDown(self):
        c.W,c.H,c.YUV,c.PACKED,c.CAP=self.saved
        self.temp.cleanup()

    def verify(self,data):
        self.output.write_bytes(data)
        with contextlib.redirect_stdout(io.StringIO()):
            c.check(self.output,self.yuv,self.rgb,self.fixture,1,4)

    def test_valid(self):self.verify(self.good)
    def test_bad_decoded_byte(self):
        b=bytearray(self.good);b[c.RECORD.size]^=1
        with self.assertRaisesRegex(ValueError,"YUV"):self.verify(b)
    def test_partial_front_on_drop(self):
        b=bytearray(self.good)
        row=4*(c.RECORD.size+c.YUV+c.PACKED)+c.RECORD.size+c.YUV
        b[row]=4
        with self.assertRaisesRegex(ValueError,"front"):self.verify(b)
    def test_forged_success(self):
        b=bytearray(self.good);row=4*(c.RECORD.size+c.YUV+c.PACKED)
        b[row+4:row+8]=b"\0"*4
        with self.assertRaisesRegex(ValueError,"metadata"):self.verify(b)
    def test_truncation_and_extra(self):
        for b in (self.good[:-1],self.good+b"x"):
            with self.assertRaises(ValueError):self.verify(b)
    def test_latch_and_leak(self):
        for index,value in ((29,0),(22,1),(12,4),(17,0)):
            fields=self.trailer[:];fields[index]=value
            with self.assertRaises(ValueError):self.verify(self.data+c.TRAILER.pack(*fields))
if __name__=="__main__":unittest.main(verbosity=2)
