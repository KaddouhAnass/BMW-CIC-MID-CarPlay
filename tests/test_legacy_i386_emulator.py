"""Status mapping only: do not require or run QEMU in these unit tests."""
import pathlib
import sys
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from probe_legacy_i386_emulator import classify


class ClassifyTests(unittest.TestCase):
    def test_full(self):
        self.assertEqual(classify(0, 0, 0), "independent_probes_passed")

    def test_child_enoexec(self):
        self.assertEqual(classify(0, 0, 108), "direct_emulation_only_child_enoexec")

    def test_child_other(self):
        self.assertEqual(classify(0, 0, None), "direct_emulation_only_child_failed")

    def test_static_failure(self):
        self.assertEqual(classify(1, 0, 0), "blocked")

    def test_dynamic_failure(self):
        self.assertEqual(classify(0, -8, 0), "blocked")


if __name__ == "__main__":
    unittest.main()
