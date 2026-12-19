import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("prepare_h264bsd", Path(__file__).resolve().parents[1] / "tools" / "prepare_h264bsd.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class SourceLockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = Path(self.tmp.name) / "src"
        self.src.mkdir()
        self.p = self.src / "test.c"
        self.p.write_bytes(b"/* source */\n")
        self.expected = {"test.c": mod.blob_sha(self.p.read_bytes())}

    def test_valid(self):
        self.assertEqual(mod.verify(self.src, self.expected), {"test.c": self.p.read_bytes()})

    def test_missing(self):
        self.p.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            mod.verify(self.src, self.expected)

    def test_extra(self):
        (self.src / "extra.c").write_text("int extra;")
        with self.assertRaisesRegex(ValueError, "extra"):
            mod.verify(self.src, self.expected)

    def test_tampering(self):
        self.p.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            mod.verify(self.src, self.expected)

    def test_symlink(self):
        self.p.rename(self.src / "backup")
        self.p.symlink_to(self.src / "backup")
        with self.assertRaisesRegex(ValueError, "regular"):
            mod.verify(self.src, self.expected)

    def test_patch(self):
        src = b"(q0 - p0) << 2;\n" * 7
        patched = mod.patch_deblocking(src)
        self.assertEqual(patched.count(b"(q0 - p0) * 4"), 7)
        self.assertNotIn(b"(q0 - p0) << 2", patched)
        with self.assertRaises(ValueError):
            mod.patch_deblocking(src * 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
