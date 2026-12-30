"""Synthetic-only tests; no BMW or QNX binaries or headers."""
import copy
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_fpscr_layout import compare, layout, PINNED, pc_literal

def fixture(va, got, slot):
    # Artificial bytes, not a vendor function: NOPs + PC-relative addressing
    # fields sufficient to exercise the two-literal structural validator.
    b = bytearray(struct.pack('<20H', *([9] * 20)) + bytes(8))
    struct.pack_into('<H', b, 4, 0xc708)
    struct.pack_into('<H', b, 6, 0xdc08)
    struct.pack_into('<H', b, 12, 0xd007)
    struct.pack_into('<II', b, 40, (got - va - 40) & 0xffffffff,
                     (slot - got) & 0xffffffff)
    return b

def rows():
    return [dict(role=role, instruction_sha256='test-instruction-hash',
                 instruction_bytes=40, function_size=48, relocation_type=163,
                 relocation_addend=0, relocation_symbol='synthetic_object',
                 data_size=8, data_initial_sha256='test-data-hash',
                 data_symbol_global_default=True, data_segment_writable=True,
                 symbolic_binding=False) for role in PINNED]

class LayoutTests(unittest.TestCase):
    def test_pc_align(self):
        self.assertEqual(pc_literal(0x1000, 6, 0xdc08), 0x1028)

    def test_two_layouts(self):
        for va, got, slot in [(0x1000, 0x3000, 0x3100), (0x5000, 0x4000, 0x4200)]:
            self.assertEqual(layout(va, fixture(va, got, slot), got), (got, slot))

    def test_invalid_opcode(self):
        b = fixture(0x1000, 0x3000, 0x3100)
        b[5] = 0x00
        with self.assertRaises(ValueError):
            layout(0x1000, b, 0x3000)

    def test_wrong_literal(self):
        b = fixture(0x1000, 0x3000, 0x3100)
        b[6] = 9
        with self.assertRaises(ValueError):
            layout(0x1000, b, 0x3000)

    def test_wrong_got(self):
        with self.assertRaises(ValueError):
            layout(0x1000, fixture(0x1000, 0x3000, 0x3100), 0x4000)

    def test_unaligned_slot(self):
        with self.assertRaises(ValueError):
            layout(0x1000, fixture(0x1000, 0x3000, 0x3101), 0x3000)

    def test_short_body(self):
        with self.assertRaises(ValueError):
            layout(0x1000, bytes(40), 0x3000)

    def test_compare_and_no_runtime_claim(self):
        r = compare(rows())
        self.assertEqual(r['comparison'], 'identical_normalized_layout')
        for name in ('safe_to_deploy', 'runtime_symbol_selection_verified',
                     'runtime_behavior_verified', 'strict_graphics_audit_overridden'):
            self.assertIs(r[name], False)

    def test_compare_altered_data(self):
        r = rows()
        r[1]['data_initial_sha256'] = 'different'
        self.assertEqual(compare(r)['comparison'], 'different')

    def test_compare_altered_relocation(self):
        r = rows()
        r[1]['relocation_symbol'] = 'another'
        self.assertEqual(compare(r)['comparison'], 'different')

    def test_compare_duplicate_role(self):
        r = rows()
        r[2] = copy.deepcopy(r[1])
        with self.assertRaises(ValueError):
            compare(r)

if __name__ == '__main__':
    unittest.main()
