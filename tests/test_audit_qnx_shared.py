"""Synthetic sectionless DSO fixtures; no proprietary binaries required."""
import pathlib
import struct
import sys
import tempfile
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
from audit_qnx_imports import Elf
from audit_qnx_shared import compare_direct, compare_exports


def fixture(soname='libdemo.so.1', needed=(), exports=(), imports=(),
            relocations=(), versions=False, flags=9, rpath=False):
    base = 0x1000
    buf = bytearray(0x1000)
    symoff, stroff, hashoff, reloff, dynoff = 0x200, 0x400, 0x600, 0x800, 0xa00
    names = bytearray(b'\0')
    def string(s):
        pos = len(names); names.extend(s.encode() + b'\0'); return pos
    syms = [(n, size, kind, 1) for n, size, kind in exports]
    syms.extend((n, size, kind, 0) for n, size, kind in imports)
    for i, (name, size, kind, defined) in enumerate(syms, 1):
        struct.pack_into('<IIIBBH', buf, symoff + 16*i, string(name),
                         base+0xe00 if defined else 0, size, 0x10|kind, 0, defined)
    count = len(syms) + 1
    # One hash bucket; all nonzero symbols chained by index.
    words = [1, count, 1 if syms else 0, 0] + list(range(2, count)) + ([0] if syms else [])
    struct.pack_into('<%dI' % len(words), buf, hashoff, *words)
    tags = [(4, base+hashoff), (5, base+stroff), (6, base+symoff), (11, 16),
            (14, string(soname))]
    tags += [(1, string(n)) for n in needed]
    if rpath:
        tags += [(15, string('/unexpected'))]
    if relocations:
        tags += [(7, base+reloff), (8, len(relocations)*12), (9, 12)]
        for i, (idx, kind) in enumerate(relocations):
            struct.pack_into('<III', buf, reloff+12*i, base+0xe00+i*4,
                             idx<<8|kind, 0)
    if versions:
        tags.append((0x6ffffff0, base+0xf00))
    tags.extend([(10, len(names)), (0, 0)])
    buf[stroff:stroff+len(names)] = names
    for i, tag in enumerate(tags):
        struct.pack_into('<II', buf, dynoff+8*i, *tag)
    buf[:16] = b'\x7fELF\x01\x01\x01' + bytes(9)
    struct.pack_into('<HHIIIIIHHHHHH', buf, 16, 3, 42, 1, 0, 52, 0, flags,
                     52, 32, 2, 0, 0, 0)
    struct.pack_into('<8I', buf, 52, 1, 0, base, base, len(buf), len(buf), 7, 0x1000)
    struct.pack_into('<8I', buf, 84, 2, dynoff, base+dynoff, base+dynoff,
                     len(tags)*8, len(tags)*8, 6, 4)
    return buf


class SharedTests(unittest.TestCase):
    def elf(self, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'sample'
            p.write_bytes(fixture(**kwargs))
            return Elf(p)

    def consumer(self, **kwargs):
        opts = dict(needed=('a.so',), imports=[('func', 0, 2)],
                    relocations=[(1, 164)])
        opts.update(kwargs)
        return self.elf(**opts)

    def provider(self, **kwargs):
        opts = dict(soname='a.so', exports=[('func', 8, 2)])
        opts.update(kwargs)
        return self.elf(**opts)

    def test_unique(self):
        r = compare_direct(self.consumer(), [self.provider()])
        self.assertTrue(r['all_unique_symbols_matched'])
        self.assertEqual(r['counts'], {'present': 1})
        self.assertFalse(r['runtime_compatibility_verified'])

    def test_missing(self):
        r = compare_direct(self.consumer(), [self.provider(exports=[])])
        self.assertEqual(r['counts'], {'missing': 1})
        self.assertFalse(r['all_unique_symbols_matched'])

    def test_type_mismatch(self):
        r = compare_direct(self.consumer(), [self.provider(exports=[('func', 8, 1)])])
        self.assertEqual(r['counts'], {'type_or_copy_size_mismatch': 1})

    def test_multiple_providers_ambiguous(self):
        r = compare_direct(self.consumer(needed=('a.so', 'b.so')),
                           [self.provider(soname='b.so'), self.provider()])
        self.assertEqual(r['counts'], {'ambiguous': 1})
        self.assertEqual([x['provider'] for x in r['requirements'][0]['candidates']],
                         ['a.so', 'b.so'])

    def test_duplicate_provider_rejected(self):
        with self.assertRaises(ValueError):
            compare_direct(self.consumer(), [self.provider(), self.provider()])

    def test_missing_or_extra_provider_rejected(self):
        for providers in ([], [self.provider(soname='b.so')],
                          [self.provider(), self.provider(soname='b.so')]):
            with self.assertRaises(ValueError):
                compare_direct(self.consumer(), providers)

    def test_dir32_external(self):
        r = compare_direct(self.consumer(relocations=[(1, 1)]), [self.provider()])
        self.assertEqual(r['relocation_types'], [1])
        self.assertTrue(r['all_unique_symbols_matched'])

    def test_dir32_internal(self):
        r = compare_direct(self.consumer(exports=[('local', 8, 2)],
                                          relocations=[(1, 1), (2, 164)]),
                           [self.provider()])
        self.assertEqual(r['counts'], {'present': 1})

    def test_copy_disallowed(self):
        c = self.consumer(exports=[('local', 8, 1)], relocations=[(1, 162)])
        with self.assertRaises(ValueError):
            compare_direct(c, [self.provider()])

    def test_unknown_relocation_rejected(self):
        with self.assertRaises(ValueError):
            compare_direct(self.consumer(relocations=[(1, 99)]), [self.provider()])

    def test_version_or_rpath_rejected(self):
        for kw in ({'versions': True}, {'rpath': True}, {'flags': 8}):
            with self.assertRaises(ValueError):
                compare_direct(self.consumer(**kw), [self.provider()])
            with self.assertRaises(ValueError):
                compare_direct(self.consumer(), [self.provider(**kw)])

    def test_export_signature_counts(self):
        ref = self.provider(exports=[('match', 8, 2), ('object', 4, 1),
                                      ('kind', 4, 1), ('old', 4, 2)])
        cand = self.provider(exports=[('match', 15, 2), ('object', 8, 1),
                                       ('kind', 4, 2), ('new', 4, 2)])
        r = compare_exports(ref, cand)
        self.assertEqual(r['counts'], {'name_kind_object_size_match': 1,
            'object_size_mismatch': 1, 'kind_mismatch': 1,
            'reference_only': 1, 'candidate_only': 1})
        self.assertFalse(r['runtime_compatibility_verified'])

    def test_export_soname_mismatch(self):
        with self.assertRaises(ValueError):
            compare_exports(self.provider(), self.provider(soname='b.so'))


if __name__ == '__main__':
    unittest.main()
