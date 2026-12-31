import json
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from audit_usb_ownership import (BLOCKERS, CLIENTS, GROUPS, audit, classify,
                                 client_report, config_summary, imported_slots, ipod_summary)

def symbol(name,defined=False,kind=2,bind=1,visibility=0):
    return dict(name=name,defined=defined,kind=kind,bind=bind,visibility=visibility)

class FakeElf:
    def __init__(self, symbols, relocs=(), versions=False, indices=()):
        self.symbols=[symbol('',bind=0),*symbols]
        self.relocs=relocs
        self.needed=['libusbdi.so.2']
        self.soname='libusbdi.so.2'
        self.versions=versions
        self.data=struct.pack('<'+'H'*len(indices),*indices)
    def relocations(self):
        return iter(self.relocs)
    def lookup(self,n):
        return (s for s in self.symbols if s['name']==n)
    def one(self,k):
        if k!=0x6ffffff0:raise ValueError('unexpected tag')
        return 0
    def offset(self,v,n):
        if v!=0 or n>len(self.data):raise ValueError('bad version range')
        return 0

class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.name='usbd_attach'
        self.client=FakeElf([symbol(self.name)],[(1,164)])
        self.provider=FakeElf([symbol(self.name,True)])
    def test_exact_provider(self):
        r=client_report(self.client,self.provider)
        self.assertEqual(r['unique_provider_name_type_matches'],1)
        self.assertEqual(r['groups']['attachment'],[self.name])
        self.assertFalse(r['full_dependency_closure_checked'])
        self.assertFalse(r['version_resolution_verified'])
    def test_missing_provider(self):
        with self.assertRaises(ValueError):client_report(self.client,FakeElf([]))
    def test_wrong_symbol_type(self):
        with self.assertRaises(ValueError):client_report(self.client,FakeElf([symbol(self.name,True,kind=1)]))
    def test_hidden_export(self):
        with self.assertRaises(ValueError):client_report(self.client,FakeElf([symbol(self.name,True,visibility=2)]))
    def test_ambiguous_exports(self):
        with self.assertRaises(ValueError):client_report(self.client,FakeElf([symbol(self.name,True)]*2))
    def test_bad_import_kind(self):
        with self.assertRaises(ValueError):imported_slots(FakeElf([symbol(self.name,kind=1)],[(1,164)]))
    def test_non_slot_relocation(self):
        with self.assertRaises(ValueError):client_report(FakeElf([symbol(self.name)],[(1,163)]),self.provider)
    def test_duplicate_slots_are_distinct_names(self):
        c=FakeElf([symbol(self.name)],[(1,164),(1,164)])
        self.assertEqual(client_report(c,self.provider)['distinct_usb_slots'],1)
    def test_missing_dependency(self):
        self.client.needed=[]
        with self.assertRaises(ValueError):client_report(self.client,self.provider)
    def test_versions_record_zero_not_verified(self):
        c=FakeElf([symbol(self.name)],[(1,164)],True,[0,0])
        r=client_report(c,self.provider)
        self.assertEqual(r['usb_version_indices'],[0])
        self.assertFalse(r['version_resolution_verified'])
    def test_unreviewed_version_index(self):
        c=FakeElf([symbol(self.name)],[(1,164)],True,[0,2])
        with self.assertRaises(ValueError):client_report(c,self.provider)
    def test_truncated_version_table(self):
        c=FakeElf([symbol(self.name)],[(1,164)],True,[0])
        with self.assertRaises(ValueError):client_report(c,self.provider)
    def test_unknown_api(self):
        with self.assertRaises(ValueError):classify({'usbd_unknown'})
    def test_configuration_comment_and_duplicate(self):
        d=b'#vendor=a,device=b,type=X\nvendor=a,device=b,type=Y,driver=x,driver=z\n'
        self.assertEqual(config_summary(d),{'active_rows':1,'commented_vendor_rows':1,
            'by_type':{'Y':1},'rows_with_multiple_driver_fields':1})
    def test_ambiguous_config_type(self):
        with self.assertRaises(ValueError):config_summary(b'vendor=a,device=b,type=X,type=Y')
    def test_malformed_config(self):
        with self.assertRaises(ValueError):config_summary(b'vendor=a,device=b,type=X,broken')
    def test_ipod_examples_are_not_enabled(self):
        self.assertEqual(ipod_summary(b'[one]\na=b\n; [example]\n; x=y\n[two]\n'),
                         {'active_sections':{'one':1,'two':0},'commented_section_examples':1})
    def test_wrong_fingerprint(self):
        with self.assertRaises(ValueError):audit(b'not reference')
    def test_actual_record_consistency(self):
        report=json.loads((ROOT/'evidence/r02an_usb_ownership.json').read_text())
        self.assertEqual(set(report['clients']),set(CLIENTS))
        self.assertEqual(report['total_usb_provider_name_type_matches'],65)
        for n,c in report['clients'].items():
            self.assertEqual(c['distinct_usb_slots'],CLIENTS[n][1])
            self.assertEqual(c['unique_provider_name_type_matches'],CLIENTS[n][1])
            names=[name for values in c['groups'].values() for name in values]
            self.assertEqual(len(names),len(set(names)))
            self.assertEqual(classify(set(names)),c['groups'])
            self.assertIn('usbd_attach',names)
            self.assertFalse(c['version_resolution_verified'])
        self.assertEqual(sum(bool(c['groups']['pipe_or_transfer']) for c in report['clients'].values()),2)
        self.assertEqual(sum(bool(c['groups']['configuration_or_reset']) for c in report['clients'].values()),3)
        self.assertEqual({v['entry_object_bytes'] for v in report['controller_modules'].values()},{36})
        self.assertEqual(report['enumeration_config']['active_rows'],9)
        self.assertEqual(sum(report['enumeration_config']['by_type'].values()),9)
        self.assertEqual(report['unresolved_runtime_gates'],list(BLOCKERS))
        for key in ('runtime_probe_authorized','runtime_ownership_verified','native_execution','usb_access','carplay_session'):
            self.assertIs(report[key],False)

if __name__=='__main__':unittest.main()
