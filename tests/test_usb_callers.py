import json
import re
import struct
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from audit_usb_callers import (SELECTED, REGIONS, SITES, audit, bsrf_target,
    pc_long, pc_word, plt_name, regular_extents, store_long_offset)

class FileFixture:
    def __init__(self,size=128):
        self.data=bytearray(size)
        self.symbols=[{'name':''},{'name':'sample'}]
    def offset(self,v,n):
        if v<0 or n<0 or v+n>len(self.data):
            raise ValueError('out of range')
        return v
    def one(self,k):
        return {2:12,3:0x200,20:7,23:64}[k]
    def put(self,off,fmt,*vals):
        struct.pack_into('<'+fmt,self.data,off,*vals)

class Tests(unittest.TestCase):
    def test_pc_long_alignment_and_signed_branch(self):
        e=FileFixture()
        e.put(2,'H',0xd101);e.put(8,'I',0xfffffff0)
        self.assertEqual(pc_long(e,2),(1,0xfffffff0))
        e.put(4,'HH',0x0103,9)
        self.assertEqual(bsrf_target(e,4,2),0xfffffff8)
    def test_pc_word_sign_extension(self):
        e=FileFixture();e.put(2,'H',0x9602);e.put(10,'h',-32)
        self.assertEqual(pc_word(e,2),(6,-32))
    def test_wrong_literal_opcode(self):
        e=FileFixture();e.put(2,'H',0xc101)
        with self.assertRaises(ValueError):pc_long(e,2)
    def test_wrong_branch_register(self):
        e=FileFixture();e.put(2,'H',0xd101);e.put(8,'I',8)
        e.put(4,'HH',0x0203,9)
        with self.assertRaises(ValueError):bsrf_target(e,4,2)
    def test_wrong_delay(self):
        e=FileFixture();e.put(2,'H',0xd101);e.put(8,'I',8)
        e.put(4,'HH',0x0103,0)
        with self.assertRaises(ValueError):bsrf_target(e,4,2)
    def test_unreviewed_separated_literal(self):
        e=FileFixture();e.put(2,'H',0xd101);e.put(8,'I',8)
        e.put(12,'HH',0x0103,9)
        with self.assertRaises(ValueError):bsrf_target(e,12,2)
    def plt_fixture(self):
        e=FileFixture();e.put(16,'HHHHI',0xd001,0x00ce,0x402b,9,0x20)
        e.put(64,'IIi',0x220,(1<<8)|164,0)
        return e
    def test_plt_resolution(self):
        self.assertEqual(plt_name(self.plt_fixture(),16),'sample')
    def test_wrong_plt_relocation(self):
        e=self.plt_fixture();e.put(68,'I',(1<<8)|162)
        with self.assertRaises(ValueError):plt_name(e,16)
    def test_wrong_plt_got(self):
        e=self.plt_fixture();e.put(64,'I',0x224)
        with self.assertRaises(ValueError):plt_name(e,16)
    def test_wrong_thunk(self):
        e=self.plt_fixture();e.put(20,'H',9)
        with self.assertRaises(ValueError):plt_name(e,16)
    def test_store_width_and_offset(self):
        self.assertEqual(store_long_offset(0x2812,8),0)
        self.assertEqual(store_long_offset(0x1818,8),32)
        self.assertIsNone(store_long_offset(0x2811,8))
        self.assertIsNone(store_long_offset(0x1718,8))
    def image_fixture(self):
        b=bytearray(100);b[:7]=b'imagefs'
        struct.pack_into('<I',b,16,32)
        struct.pack_into('<H',b,32,36)
        struct.pack_into('<I',b,40,0o100644)
        struct.pack_into('<II',b,56,80,5)
        b[64:68]=b'abc\0'
        return b
    def test_imagefs_extent(self):
        self.assertEqual(list(regular_extents(self.image_fixture())),[('abc',80,5)])
    def test_truncated_extent(self):
        b=self.image_fixture();struct.pack_into('<I',b,60,30)
        with self.assertRaises(ValueError):list(regular_extents(b))
    def test_bad_name(self):
        b=self.image_fixture();b[64:68]=b'abcd'
        with self.assertRaises(ValueError):list(regular_extents(b))
    def test_wrong_reference_closed(self):
        with self.assertRaises(ValueError):audit(b'',b'')
    def test_unique_workflow_job_names(self):
        names=[]
        workflows=sorted((ROOT/'.github/workflows').glob('*.yml'))
        self.assertGreaterEqual(len(workflows),20)
        for path in workflows:
            text=path.read_text()
            jobs=text.split('\njobs:\n',1)[1]
            chunks=re.split(r'^  ([A-Za-z0-9_-]+):\s*$',jobs,flags=re.M)
            self.assertGreaterEqual(len(chunks),3,path.name)
            for job,body in zip(chunks[1::2],chunks[2::2]):
                name=re.search(r'^    name:\s*([^\n]+)',body,re.M)
                names.append(name.group(1).strip() if name else job)
        self.assertEqual(len(names),len(set(names)))
        self.assertTrue({'regression','stream','public-evidence','r02am-usb-callers'}<=set(names))
    def test_required_checks_run_on_all_prs(self):
        for name in ('host-regression.yml','r02aj-stream.yml','r02ak-usb.yml'):
            text=(ROOT/'.github/workflows'/name).read_text()
            # The three owner-selected required contexts must not skip
            # doc-only PRs due to trigger path filters.
            match=re.search(r'^  pull_request:[ \t]*\n(.*?)(?=^ {0,2}\S|\Z)',text,re.M|re.S)
            self.assertIsNotNone(match,name)
            self.assertEqual(match.group(1).strip(),'',name)
    def test_stored_evidence(self):
        p=ROOT/'evidence/r02am_usb_callers.json'
        r=json.loads(p.read_text())
        self.assertEqual(set(r['regions']),set(REGIONS))
        self.assertEqual(r['reviewed_calls'],48)
        self.assertEqual(sum(len(v['reviewed_call_targets']) for v in r['regions'].values()),48)
        for name,v in r['regions'].items():
            self.assertEqual(v['bytes'],REGIONS[name][1])
            self.assertTrue(v['same_code_and_literals'])
            self.assertEqual(v['reviewed_call_targets'],[s[2] for s in SITES[name]])
        q=r['query_layout']
        self.assertEqual((q['hcd_output_bytes'],q['topology_output_bytes'],q['hcd_stores']),(36,512,9))
        self.assertEqual(r['connection_layout']['sdk_field_offsets_agree'],{'path':0,'vusb':4,'vusbd':6,'flags':8})
        inv=r['stock_inventory']
        self.assertEqual((inv['regular_files'],inv['elf32_le_candidates'],inv['parsed'],len(inv['rejected'])),(290,135,121,14))
        self.assertEqual(len(inv['clients']),4)
        self.assertEqual(sum(x['usb_jmp_slots'] for x in inv['clients']),65)
        self.assertEqual(sum(len(x['selected_jmp_slots']) for x in inv['clients']),13)
        self.assertTrue(all(x['library_needed'] and x['usb_callable_imports']==x['usb_jmp_slots'] and
                            set(x['selected_jmp_slots'])<=set(SELECTED) for x in inv['clients']))
        for name in ('native_execution','usb_access','carplay_session','physical_port_ownership_verified'):
            self.assertFalse(r[name])

if __name__=='__main__':
    unittest.main()
