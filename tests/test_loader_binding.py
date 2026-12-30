"""Synthetic tests: these are not real QNX observations."""
import copy
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_loader_binding import REF, compare_placement, record_check

def fake_elf(paddr=0x8000):
    b=bytearray(256)
    b[:7]=b'\x7fELF\x01\x01\x01'
    struct.pack_into('<HHIIIIIHHHHHH',b,16,3,42,1,0,52,0,9,52,32,1,0,0,0)
    struct.pack_into('<8I',b,52,1,0,0,paddr,256,256,5,4)
    return bytes(b)

def fixture():
    b={'gf':0x100000,'libc':0x200000}
    gf_h=b['gf']+REF['gf']['helper']
    libc_d=b['libc']+REF['libc']['data']
    return dict(schema='cic-mid-fpscr-binding-v1',source='isolated_spare_observation',
        reviewed_artifact_sha256='a'*64,
        providers={k:dict(file_sha256=REF[k]['sha'],load_bias=hex(v)) for k,v in b.items()},
        observed=dict(global_helper=hex(gf_h),global_data=hex(libc_d),
            client_startup_helper=hex(gf_h),gf_got_address=hex(b['gf']+REF['gf']['got']),
            gf_got_target=hex(libc_d),libc_got_address=hex(b['libc']+REF['libc']['got']),
            libc_got_target=hex(libc_d)))

class PlacementTests(unittest.TestCase):
    def test_metadata_only(self):
        r=compare_placement(fake_elf(), fake_elf(0x9000))
        self.assertTrue(r['physical_address_only'])
        self.assertEqual(r['differing_bytes'],1)
        self.assertFalse(r['exact_file_identity'])

    def test_identical(self):
        self.assertTrue(compare_placement(fake_elf(),fake_elf())['exact_file_identity'])

    def test_changed_code(self):
        b=bytearray(fake_elf());b[180]=1
        with self.assertRaises(ValueError):
            compare_placement(fake_elf(),bytes(b))

    def test_changed_virtual_address(self):
        b=bytearray(fake_elf());b[60]=4
        with self.assertRaises(ValueError):
            compare_placement(fake_elf(),bytes(b))

    def test_changed_envelope(self):
        b=bytearray(fake_elf());b[36]=1
        with self.assertRaises(ValueError):
            compare_placement(fake_elf(),bytes(b))

class TraceTests(unittest.TestCase):
    def test_consistent(self):
        r=record_check(fixture())
        self.assertTrue(r['record_internally_consistent'])
        self.assertEqual(r['client_startup_helper_provider'],'gf')
        self.assertEqual(r['gf_got_data_provider'],'libc')
        for k in ('safe_to_deploy','runtime_behavior_verified','observation_authenticity_verified','strict_graphics_audit_overridden'):
            self.assertIs(r[k],False)

    def test_split_data(self):
        r=fixture();r['observed']['gf_got_target']=hex(0x100000+REF['gf']['data'])
        self.assertFalse(record_check(r)['record_internally_consistent'])

    def test_lookup_differs_from_startup(self):
        r=fixture();r['observed']['global_helper']=hex(0x200000+REF['libc']['helper'])
        self.assertFalse(record_check(r)['record_internally_consistent'])

    def test_missing_actual_relocation(self):
        r=fixture();del r['observed']['client_startup_helper']
        with self.assertRaises(ValueError):
            record_check(r)

    def test_wrong_got(self):
        r=fixture();r['observed']['gf_got_address']='0x100004'
        with self.assertRaises(ValueError):
            record_check(r)

    def test_unknown_target(self):
        r=fixture();r['observed']['libc_got_target']='0x12345678'
        with self.assertRaises(ValueError):
            record_check(r)

    def test_variant_hash_rejected(self):
        r=fixture();r['providers']['gf']['file_sha256']=REF['gf']['variant']
        with self.assertRaises(ValueError):
            record_check(r)

    def test_overlap(self):
        r=fixture();r['providers']['libc']['load_bias']='0x100000'
        with self.assertRaises(ValueError):
            record_check(r)

    def test_overflow(self):
        r=fixture();r['providers']['libc']['load_bias']='0xffff0000'
        with self.assertRaises(ValueError):
            record_check(r)

    def test_outside_spare_scope(self):
        r=fixture();r['source']='synthetic'
        with self.assertRaises(ValueError):
            record_check(r)

    def test_malformed(self):
        r=fixture();r['observed']['global_helper']=5
        with self.assertRaises(ValueError):
            record_check(r)

if __name__=='__main__':
    unittest.main()
