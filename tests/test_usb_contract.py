"""Public tests: no firmware, SDK, private artifacts or devices."""
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from audit_usb_contract import (
    API_GROUPS, PAIRS, compare_placement, read_imagefs, compatible, unpack_mid
)


def image(entries, terminate=True):
    """Independent tiny image model with fixed directory and payload area."""
    data=bytearray(256)
    data[:7]=b'imagefs'
    struct.pack_into('<I',data,16,32)
    p=32
    for name,off,length in entries:
        raw=name.encode()+b'\0'
        size=32+len(raw)
        struct.pack_into('<HHII',data,p,size,0,1,0o100555)
        struct.pack_into('<II',data,p+24,off,length)
        data[p+32:p+size]=raw
        p+=size
    if not terminate:
        data[p:p+2]=b'\xff\xff'
    data[240:244]=b'abcd'
    return bytes(data)


def elf(kind=3,flags=9):
    a=bytearray(160)
    a[:7]=b'\x7fELF\x01\x01\x01'
    struct.pack_into('<HHIIIIIHHHHHH',a,16,kind,42,1,0,52,0,flags,52,32,2,0,0,0)
    struct.pack_into('<8I',a,52,1,0,0x1000,0x2000,160,160,5,4)
    struct.pack_into('<8I',a,84,2,120,0x1078,0,8,8,4,4)
    return a


class ImageTests(unittest.TestCase):
    def test_read_exact(self):
        self.assertEqual(read_imagefs(image([('lib/a',240,4)]),{'lib/a'}),{'lib/a':(240,b'abcd')})

    def test_missing(self):
        with self.assertRaises(ValueError):
            read_imagefs(image([('lib/a',240,4)]),{'lib/b'})

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            read_imagefs(image([('lib/a',240,4),('lib/a',240,4)]),{'lib/a'})

    def test_out_of_bounds(self):
        with self.assertRaises(ValueError):
            read_imagefs(image([('lib/a',255,2)]),{'lib/a'})

    def test_bad_directory(self):
        with self.assertRaises(ValueError):
            read_imagefs(image([('lib/a',240,4)],False),{'lib/a'})

    def test_wrong_mid_before_decompression(self):
        with self.assertRaisesRegex(ValueError,'hash'):
            unpack_mid(b'not firmware','/nonexistent/library')


class PlacementTests(unittest.TestCase):
    def test_dso_physical_only(self):
        a=elf()
        b=bytearray(a)
        b[64]=7
        self.assertEqual(compare_placement(a,b)['differing_bytes'],1)

    def test_executable_flags8(self):
        a=elf(2,8)
        b=bytearray(a)
        b[65]=1
        self.assertEqual(compare_placement(a,b)['elf_flags'],'0x8')

    def test_reject_code_difference(self):
        a=elf()
        b=bytearray(a)
        b[150]=1
        with self.assertRaises(ValueError):
            compare_placement(a,b)

    def test_reject_other_header_field(self):
        a=elf()
        b=bytearray(a)
        b[60]=1
        with self.assertRaises(ValueError):
            compare_placement(a,b)

    def test_reject_non_load_physical_field(self):
        a=elf()
        b=bytearray(a)
        b[96]=1
        with self.assertRaises(ValueError):
            compare_placement(a,b)

    def test_symbol_kind_visibility_copy_size(self):
        s={'kind':1,'copy':True,'size':4}
        p={'kind':1,'bind':1,'defined':True,'visibility':0,'size':4}
        self.assertTrue(compatible(s,p))
        for key,value in [('kind',2),('bind',0),('defined',False),('visibility',2),('size',8)]:
            self.assertFalse(compatible(s,dict(p,**{key:value})))


class PublishedEvidenceTests(unittest.TestCase):
    def test_pinned_evidence_consistency(self):
        j=json.loads((ROOT/'evidence/r02ak_usb_contract.json').read_text())
        old=json.loads((ROOT/'evidence/firmware_comparison.json').read_text())
        self.assertEqual(set(j['pairs']),set(PAIRS))
        for name,(size,msha,hsha,diff) in PAIRS.items():
            r=j['pairs'][name]
            self.assertEqual((r['size_bytes'],r['mid_sha256'],r['high_sha256'],r['differing_bytes']),(size,msha,hsha,diff))
            self.assertIs(r['p_paddr_only'],True)
            if 'root/'+name in old['shared_libraries']:
                previous=old['shared_libraries']['root/'+name]
                self.assertEqual((previous['bytes'],previous['mid_sha256'],previous['high_sha256']), (size,msha,hsha))
        e=j['usbd_callable_exports']
        self.assertEqual(len(e),53)
        self.assertEqual(e,sorted(set(e)))
        self.assertTrue(all(set(v)<=set(e) for v in API_GROUPS.values()))
        rows=[x['native_libc_imports'] for x in j['pairs'].values() if x['native_libc_imports'] is not None]
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(x['requirements'] for x in rows),316)
        self.assertEqual(sum(x['matched'] for x in rows),316)
        self.assertTrue(all(not x['unmatched'] for x in rows))
        self.assertIsNone(j['pairs']['sbin/devb-umass']['native_libc_imports'])
        self.assertEqual(j['mid_config_inventory']['etc/ipod.cfg'],j['high_config_inventory']['etc/ipod.cfg'])
        self.assertNotEqual(j['mid_config_inventory']['etc/config/umass-enum.cfg'],j['high_config_inventory']['etc/config/umass-enum-en5-in-car.cfg'])
        for k in ('runtime_verified','vehicle_usb_routing_verified','phone_connection_verified'):
            self.assertIs(j[k],False)


if __name__=='__main__':
    unittest.main()
