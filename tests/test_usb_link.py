import hashlib
import json
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_usb_link import (EXPECTED, LAYOUT_FIELDS, MARKER, USB_NAMES,
                           audit, extract_layout, resolve, validate_layout)
LAYOUT = dict(zip(LAYOUT_FIELDS, (4,48,0,4,6,8,512,0,8,0,1,2,36,4,12,16,18)))

def layout_elf(data):
    return SimpleNamespace(data=data, loads=[(0,0x1000,len(data),len(data),4)])

def sym(name, kind=2, defined=True, size=0):
    return dict(name=name,kind=kind,defined=defined,size=size,bind=1,visibility=0)

def fixture():
    data = MARKER + struct.pack('<17I', *LAYOUT.values())
    ref = [SimpleNamespace(kind=3, flags=9, versions=False,tags={},soname=n,
                           sha256=h, lookup=lambda name: []) for n,h in EXPECTED.items()]
    ref[0].lookup=lambda name: [sym(name)] if name in USB_NAMES else []
    ref[1].lookup=lambda name: [sym('errno',1,size=4)] if name=='errno' else []
    exe=layout_elf(data)
    exe.kind=2;exe.flags=9;exe.interpreters=['/usr/lib/ldqnx.so.2']
    exe.needed=list(EXPECTED);exe.versions=False;exe.tags={}
    exe.sha256='0'*64
    exe.symbols=[sym('',defined=False),*[sym(n,defined=False) for n in USB_NAMES],sym('errno',1,size=4)]
    exe.relocations=lambda: iter([(i,164) for i in range(1,7)]+[(7,162)])
    return exe,ref

class AuditTests(unittest.TestCase):
    def test_valid_layout(self):
        self.assertEqual(extract_layout(fixture()[0]),LAYOUT)
    def test_invalid_field(self):
        bad=dict(LAYOUT,connect_flags=47)
        with self.assertRaises(ValueError):validate_layout(bad)
    def test_absent_marker(self):
        with self.assertRaises(ValueError):extract_layout(layout_elf(b'no marker'))
    def test_duplicate_marker(self):
        b=fixture()[0].data
        with self.assertRaises(ValueError):extract_layout(layout_elf(b+b))
    def test_truncated_marker(self):
        with self.assertRaises(ValueError):extract_layout(layout_elf(fixture()[0].data[:-4]))
    def test_success(self):
        exe,refs=fixture();r=audit(exe,refs)
        self.assertTrue(r['all_unique_symbols_matched'])
        self.assertFalse(r['runtime_compatibility_verified'])
        self.assertEqual(len(r['requirements']),7)
    def test_wrong_reference_hash(self):
        exe,refs=fixture();refs[0].sha256='1'*64
        with self.assertRaises(ValueError):audit(exe,refs)
    def test_wrong_flags(self):
        exe,refs=fixture();exe.flags=1
        with self.assertRaises(ValueError):audit(exe,refs)
    def test_missing_provider(self):
        exe,refs=fixture()
        with self.assertRaises(ValueError):audit(exe,refs[:1])
    def test_extra_needed(self):
        exe,refs=fixture();exe.needed.append('unexpected.so')
        with self.assertRaises(ValueError):audit(exe,refs)
    def test_missing_relocation(self):
        exe,refs=fixture();exe.relocations=lambda: iter([(i,164) for i in range(1,6)]+[(7,162)])
        with self.assertRaises(ValueError):audit(exe,refs)
    def test_versioned(self):
        exe,refs=fixture();exe.versions=True
        with self.assertRaises(ValueError):audit(exe,refs)
    def test_mismatch(self):
        exe,refs=fixture();refs[1].lookup=lambda n: [sym(n,1,size=8)] if n=='errno' else []
        self.assertFalse(audit(exe,refs)['all_unique_symbols_matched'])
    def test_ambiguous(self):
        exe,refs=fixture();refs[1].lookup=lambda n: [sym(n)]
        self.assertFalse(audit(exe,refs)['all_unique_symbols_matched'])
    def test_wrong_usb_provider(self):
        exe,refs=fixture();refs[0].lookup=lambda n: []
        refs[1].lookup=lambda n: [sym(n)]
        self.assertFalse(audit(exe,refs)['all_unique_symbols_matched'])
    def test_published_evidence(self):
        r=json.loads((ROOT/'evidence'/'r02al_usb_native.json').read_text())
        self.assertEqual(r['reference_sha256'],EXPECTED)
        self.assertEqual(set(r['source_sha256']),{'usb_link_probe.c','usb_rate_arithmetic.c'})
        for name,digest in r['source_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT/'bench'/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(r['sdk']['sp3']['header_sha256'],r['sdk']['632a']['header_sha256'])
        self.assertEqual(r['sdk']['sp3']['library_sha256'],r['sdk']['632a']['library_sha256'])
        self.assertEqual(r['export_comparison']['shared'],45)
        self.assertEqual(len(r['export_comparison']['mid_only']),8)
        self.assertFalse(r['runtime_executed'])
        self.assertEqual(set(r['sdk']),{'sp3','632a'})
        for v in r['sdk'].values():
            self.assertEqual(set(v['builds']),{'O0','O2'})
            for build in v['builds'].values():
                self.assertEqual(build['reference_sha256'],EXPECTED)
                self.assertEqual(build['elf_flags'],'0x9')
                self.assertEqual(build['compiler_layout'],LAYOUT)
                self.assertTrue(build['all_unique_symbols_matched'])
                self.assertFalse(build['runtime_compatibility_verified'])
                self.assertEqual(build['usb_relocations'],dict.fromkeys(USB_NAMES,[164]))
                self.assertEqual(len(build['requirements']),10)
                self.assertEqual({row['name'] for row in build['requirements'] if row['providers']==['libusbdi.so.2']},set(USB_NAMES))
                self.assertTrue(all(row['status']=='present' for row in build['requirements']))

if __name__=='__main__':unittest.main()
