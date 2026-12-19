import tempfile
import unittest
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from check_qnx_sdk_layout import inventory,HOST_EXEC,HOST_FILES,TARGET_FILES

class SDKLayoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        self.host=root/"host";self.target=root/"target";self.qcc=self.host/"usr/bin/qcc"
        for root,paths,mode in ((self.host,HOST_EXEC+("usr/bin/qcc",),0o700),
                                (self.host,HOST_FILES,0o600),(self.target,TARGET_FILES,0o600)):
            for path in paths:
                f=root/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"fixture");f.chmod(mode)
    def tearDown(self):self.tmp.cleanup()
    def test_complete(self):
        self.assertEqual(inventory(self.host,self.target,self.qcc)["status"],"minimum_layout_present")
    def test_missing(self):
        (self.target/TARGET_FILES[0]).unlink()
        self.assertEqual(inventory(self.host,self.target,self.qcc)["status"],"blocked")
    def test_nonexec(self):
        self.qcc.chmod(0o600)
        self.assertIn("host:qcc",inventory(self.host,self.target,self.qcc)["not_executable"])
    def test_empty(self):
        (self.host/HOST_FILES[0]).write_bytes(b"")
        self.assertEqual(inventory(self.host,self.target,self.qcc)["status"],"blocked")
if __name__=="__main__":unittest.main()
