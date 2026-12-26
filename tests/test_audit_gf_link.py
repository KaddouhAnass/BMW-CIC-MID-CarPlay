"""Synthetic contract checks; do not require firmware, SDK, or target hardware."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_gf_link import EXPECTED, audit


def symbol(name, defined, kind=2, size=0):
    return dict(name=name, defined=defined, kind=kind, size=size, bind=1, visibility=0)


class Provider:
    def __init__(self, name, exports):
        self.kind = 3
        self.flags = 9
        self.soname = name
        self.versions = False
        self.interpreters = []
        self.tags = {}
        self.sha256 = EXPECTED[name]
        self.symbols = exports

    def lookup(self, name):
        return (s for s in self.symbols if s["name"] == name)


class Client:
    kind = 2
    flags = 9
    interpreters = ["/usr/lib/ldqnx.so.2"]
    needed = ["libgf.so.1", "libc.so.2"]
    versions = False
    tags = {}
    sha256 = "synthetic"

    def __init__(self):
        self.symbols = [symbol("", False, 0),
                        symbol("gf_surface_get_info", False),
                        symbol("exit", False)]
        self.relocs = [(1, 164), (2, 164)]

    def relocations(self):
        return iter(self.relocs)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.exe = Client()
        self.gf = Provider("libgf.so.1", [symbol("gf_surface_get_info", True)])
        self.libc = Provider("libc.so.2", [symbol("exit", True)])
        self.providers = [self.gf, self.libc]

    def test_expected(self):
        report = audit(self.exe, self.providers)
        self.assertTrue(report["all_unique_symbols_matched"])
        self.assertEqual(report["gf_relocations"], [164])
        self.assertFalse(report["runtime_compatibility_verified"])

    def test_missing_relocation(self):
        self.exe.relocs = [(2, 164)]
        with self.assertRaises(ValueError):
            audit(self.exe, self.providers)

    def test_missing_provider(self):
        with self.assertRaises(ValueError):
            audit(self.exe, [self.gf])

    def test_wrong_digest(self):
        self.gf.sha256 = "other"
        with self.assertRaises(ValueError):
            audit(self.exe, self.providers)

    def test_ambiguous_gf(self):
        self.libc.symbols.append(symbol("gf_surface_get_info", True))
        self.assertFalse(audit(self.exe, self.providers)["all_unique_symbols_matched"])

    def test_wrong_gf_kind(self):
        self.gf.symbols = [symbol("gf_surface_get_info", True, 1)]
        self.assertFalse(audit(self.exe, self.providers)["all_unique_symbols_matched"])

    def test_copy_size(self):
        self.exe.symbols.append(symbol("errno", True, 1, 4))
        self.exe.relocs.append((3, 162))
        self.libc.symbols.append(symbol("errno", True, 1, 8))
        self.assertFalse(audit(self.exe, self.providers)["all_unique_symbols_matched"])


if __name__ == "__main__":
    unittest.main()
