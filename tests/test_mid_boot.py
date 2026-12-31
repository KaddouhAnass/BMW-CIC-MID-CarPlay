import json
import struct
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from audit_mid_boot import (BLOCK, STARTUP_SIZE, STORED_SIZE, IMAGE_SIZE, PINS,
    decode_blocks, startup_header, additive_checksum_zero, config_fields, audit)

class BootTests(unittest.TestCase):
    def test_decode_partial_blocks(self):
        self.assertEqual(decode_blocks(b'\0\x01a\0\x02bc\0\0',3,lambda b,n:b),(b'abc',2))
    def test_missing_terminator(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\x01a',1,lambda b,n:b)
    def test_trailing_bytes(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\0x',0,lambda b,n:b)
    def test_truncated_block(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\x04a',4,lambda b,n:b)
    def test_empty_block(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\x01a\0\0',1,lambda b,n:b'')
    def test_excess_output(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\x01a\0\0',1,lambda b,n:b'ab')
    def test_short_stream(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\x01a\0\0',2,lambda b,n:b)
    def test_block_maximum(self):
        with self.assertRaises(ValueError):decode_blocks(b'\0\x01a\0\0',BLOCK+1,lambda b,n:b'x'*(BLOCK+1))
    def header(self):
        b=bytearray(256)
        struct.pack_into('<IHBBHH9I',b,0,0x00ff7eeb,1,9,0,256,42,0,0,0,0,
                         STARTUP_SIZE+IMAGE_SIZE,STARTUP_SIZE,STORED_SIZE,0,IMAGE_SIZE)
        return b
    def test_header(self):
        self.assertEqual(startup_header(self.header())['imagefs_bytes'],IMAGE_SIZE)
    def test_header_truncated(self):
        with self.assertRaises(ValueError):startup_header(self.header()[:48])
    def test_wrong_architecture(self):
        b=self.header();struct.pack_into('<H',b,10,3)
        with self.assertRaises(ValueError):startup_header(b)
    def test_wrong_size(self):
        b=self.header();struct.pack_into('<I',b,36,1024)
        with self.assertRaises(ValueError):startup_header(b)
    def test_checksums(self):
        self.assertTrue(additive_checksum_zero(struct.pack('<II',1,0xffffffff)))
        self.assertFalse(additive_checksum_zero(struct.pack('<I',1)))
        with self.assertRaises(ValueError):additive_checksum_zero(b'abc')
    def profile(self):
        return b'# xres=1024\ndrivername=fpga\nxres=800\nyres=480\nrefresh=60\npixel_format=argb1555\n'
    def test_profile(self):
        self.assertEqual(config_fields(self.profile())['width'],800)
    def test_duplicate_profile(self):
        with self.assertRaises(ValueError):config_fields(self.profile()+b'xres=800\n')
    def test_wrong_profile(self):
        with self.assertRaises(ValueError):config_fields(self.profile().replace(b'800',b'640'))
    def test_wrong_firmware(self):
        with self.assertRaises(ValueError):audit(b'fake')
    def test_private_metadata_consistency(self):
        j=json.loads((ROOT/'evidence/r02ao_boot.json').read_text())
        self.assertEqual(j['lzo_blocks'],204)
        self.assertEqual(j['startup_header']['imagefs_bytes'],IMAGE_SIZE)
        self.assertEqual({n:r['sha256'] for n,r in j['reference_files'].items()},PINS)
        self.assertEqual(j['first_imagefs_usb_inventory']['parsed'],54)
        self.assertEqual(len(j['first_imagefs_usb_inventory']['rejected']),10)
        self.assertEqual(j['first_imagefs_usb_inventory']['clients'],[])
        self.assertEqual(len(j['driver_callable_exports']),7)
        self.assertTrue(all(j['additive_checksum_zero'].values()))
        for k in ('actual_hardware_identity_verified','native_qnx_runtime_verified',
                  'configured_refresh_is_measured_fps','first_real_frame_verified','vehicle_access'):
            self.assertIs(j[k],False)
if __name__=='__main__':unittest.main()
