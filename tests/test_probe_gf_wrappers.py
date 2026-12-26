"""No proprietary input required; test the wrapper harness envelope."""
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import probe_gf_wrappers as p


class HarnessTest(unittest.TestCase):
    def test_unknown_reference_stops_before_emulator(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = pathlib.Path(tmp) / "unrecognized.so"
            f.write_bytes(b"not an approved reference")
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                p.run(f, "/not/a/real/emulator")

    def test_fixture_permissions_and_function_bytes(self):
        name = "gf_draw_blit1"
        at, size, _, _ = p.CASES[name]
        fn = bytes([0x11]) * size
        elf = p.fixture(name, fn, 0x3d98, next(p.probe_cases(name)))
        self.assertEqual(elf[:7], b"\x7fELF\x01\x01\x01")
        self.assertEqual(elf[at:at+size], fn)
        self.assertEqual(struct.unpack_from("<I", elf, 52+24)[0], 5)
        self.assertEqual(struct.unpack_from("<I", elf, 84+24)[0], 6)
        self.assertEqual(len(elf), p.RX_SIZE+p.RW_SIZE)

    def test_bad_literal_pool_fails(self):
        with self.assertRaisesRegex(ValueError, "literal out of range"):
            p.emit(bytearray(4096), 0x100, 0x900, [(1, 17)])

    def test_signed_argument_and_return_are_word_exact(self):
        case = list(p.probe_cases("gf_draw_blit1"))[1]
        self.assertEqual(case["expect"][3], p.word(-4))
        self.assertEqual(case["expect"][7], p.word(-2))
        self.assertEqual(case["expect"][10], p.word(-19))


if __name__ == "__main__":
    unittest.main()
