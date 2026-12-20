"""Run comparison checks on synthetic ELF metadata without any SDK input."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

from test_audit_qnx_imports import sample
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from compare_qnx_profiles import Elf, NAMES, matrix


class ProfileComparison(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.previous = self.root / 'a'
        self.current = self.root / 'b'
        self.provider = self.root / 'provider'
        self.provider.write_bytes(sample(provider=True))
        self.lib = Elf(self.provider)
        self.manifest = dict(reference_libc_sha256=self.lib.sha256, artifacts=[])
        for i, name in enumerate(NAMES):
            data = sample()
            data[-1] = i
            for folder in (self.previous, self.current):
                path = folder / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(data)
            self.manifest['artifacts'].append(dict(
                artifact=name, sha256=hashlib.sha256(data).hexdigest()))

    def compare(self):
        return matrix(self.previous, self.current, self.lib, Elf(self.provider),
                      self.lib, self.manifest)

    def test_identical_contracts(self):
        report = self.compare()
        self.assertTrue(report['static_checks_passed'])
        self.assertEqual(len(report['profiles']), 10)
        self.assertFalse(report['target_execution_verified'])

    def test_copy_size_mismatch(self):
        self.provider.write_bytes(sample(provider=True, copy_size=84))
        report = self.compare()
        self.assertFalse(report['static_checks_passed'])
        self.assertFalse(report['profiles'][0]['current']['sdk_matches'])

    def test_changed_import(self):
        (self.current / NAMES[0]).write_bytes(sample(func_kind=1))
        report = self.compare()
        self.assertFalse(report['profiles'][0]['same_requirements'])
        self.assertFalse(report['static_checks_passed'])

    def test_reference_mismatch(self):
        self.manifest['reference_libc_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'reference libc'):
            self.compare()

    def test_changed_baseline(self):
        (self.previous / NAMES[1]).write_bytes(sample())
        with self.assertRaisesRegex(ValueError, 'baseline digest'):
            self.compare()

    def test_duplicate_manifest(self):
        self.manifest['artifacts'][-1] = self.manifest['artifacts'][0]
        with self.assertRaisesRegex(ValueError, 'manifest'):
            self.compare()

    def test_missing_file(self):
        (self.current / NAMES[0]).unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.compare()

    def test_symlink_rejected(self):
        path = self.current / NAMES[0]
        path.unlink()
        path.symlink_to(self.previous / NAMES[0])
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.compare()


if __name__ == '__main__':
    unittest.main()
