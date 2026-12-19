"""Parser and containment tests; no SDK or external binaries executed."""
import pathlib
import sys
import tempfile
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from check_legacy_linux_runtime import version_needs, exports, strong_imports, local_file
from probe_qnx_host import tiny_i386

NEEDS = """Version needs section '.gnu.version_r' contains 1 entry:
  000000: Version: 1  File: libc.so.6  Cnt: 1
  0x0010: Name: GLIBC_2.0  Flags: none  Version: 2
"""

SYMS = """   1: 00000000 0 FUNC GLOBAL DEFAULT UND exit@GLIBC_2.0 (2)
   2: 00000000 0 NOTYPE WEAK DEFAULT UND optional
   3: 00000000 0 FUNC GLOBAL DEFAULT 7 own
"""


class TestLegacyRuntime(unittest.TestCase):
    def test_imports_provider(self):
        needs = version_needs(NEEDS)
        self.assertEqual(needs, {2: ("libc.so.6", "GLIBC_2.0")})
        self.assertEqual(strong_imports(SYMS, needs), ([("libc.so.6", "exit@GLIBC_2.0")], 1))

    def test_wrong_version(self):
        with self.assertRaises(ValueError):
            strong_imports(SYMS.replace("exit@GLIBC_2.0", "exit@GLIBC_2.1"), version_needs(NEEDS))

    def test_unversioned_strong_rejected(self):
        with self.assertRaises(ValueError):
            strong_imports(SYMS.replace("exit@GLIBC_2.0 (2)", "exit"), version_needs(NEEDS))

    def test_duplicate_version_index(self):
        with self.assertRaises(ValueError):
            version_needs(NEEDS + "  0x0020: Name: GLIBC_2.1 Flags: none Version: 2\n")

    def test_exports(self):
        s = """1: 00001000 2 FUNC GLOBAL DEFAULT 7 exit@@GLIBC_2.0
2: 00000000 0 FUNC GLOBAL DEFAULT UND other@GLIBC_2.0 (2)
3: 00001000 2 FUNC GLOBAL HIDDEN 7 hidden@GLIBC_2.0
4: 00001000 2 FUNC WEAK DEFAULT 7 alias@GLIBC_2.0"""
        self.assertEqual(exports(s), {"exit@GLIBC_2.0", "alias@GLIBC_2.0"})

    def test_containment_and_machine(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d) / "root"
            lib = root / "lib"
            lib.mkdir(parents=True)
            target = lib / "libc-2.3.2.so"
            target.write_bytes(tiny_i386())
            (lib / "libc.so.6").symlink_to(target.name)
            self.assertEqual(local_file(root, "libc.so.6"), target)
            outside = root.parent / "elsewhere"
            outside.write_bytes(tiny_i386())
            (lib / "bad.so").symlink_to(outside)
            with self.assertRaises(ValueError):
                local_file(root, "bad.so")
            with self.assertRaises(ValueError):
                local_file(root, "../elsewhere")
            target.write_bytes(b"not ELF")
            with self.assertRaises(ValueError):
                local_file(root, "libc.so.6")


if __name__ == "__main__":
    unittest.main()
