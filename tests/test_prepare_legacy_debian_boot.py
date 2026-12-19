"""Static ISO-record tests; no media, emulator or installation needed."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from prepare_legacy_debian_boot import entry, dual32, extract_verified


def fixture(name=b"vmlinuz;1", lba=10, length=15, flags=0):
    n = 33 + len(name) + (not len(name) % 2)
    b = bytearray(n)
    b[0] = n
    struct.pack_into("<I", b, 2, lba)
    struct.pack_into(">I", b, 6, lba)
    struct.pack_into("<I", b, 10, length)
    struct.pack_into(">I", b, 14, length)
    b[25] = flags
    b[32] = len(name)
    b[33:33 + len(name)] = name
    return b


class TestBootRecords(unittest.TestCase):
    def test_regular(self):
        self.assertEqual(entry(fixture(), 100000), ("vmlinuz", 10, 15, False))

    def test_bad_endian(self):
        b = fixture()
        b[6] = 1
        with self.assertRaises(ValueError):
            entry(b, 100000)

    def test_bad_extent(self):
        with self.assertRaises(ValueError):
            entry(fixture(lba=50), 1000)

    def test_multi_extent(self):
        with self.assertRaises(ValueError):
            entry(fixture(flags=128), 100000)

    def test_invalid_name(self):
        b = fixture()
        b[32] = 255
        with self.assertRaises(ValueError):
            entry(b, 100000)

    def test_wrong_image_no_output(self):
        with tempfile.TemporaryDirectory() as d:
            iso = Path(d) / "fake.iso"
            iso.write_bytes(b"bad")
            out = Path(d) / "out"
            with self.assertRaises(ValueError):
                extract_verified(iso, out)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
