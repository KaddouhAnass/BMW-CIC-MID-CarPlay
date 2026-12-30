"""Synthetic sectionless ELF fixtures; no original SDK or firmware needed."""
import contextlib
import hashlib
import io
import json
import pathlib
import struct
import sys
import tempfile
import unittest
from unittest import mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
import audit_r02z_native
from audit_qnx_imports import Elf, compare, requirements


def sample(provider=False, copy_size=80, func_kind=2, missing=False, versioned=False, reloc_kind=162):
    base=0x1000
    buf=bytearray(0x800)
    # Layout for structural test; not executable code.
    symoff=0x200; stroff=0x300; hashoff=0x380; reloff=0x400; dynoff=0x480; interoff=0x180
    names=b'\0func\0obj\0libc.so.2\0'; buf[stroff:stroff+len(names)]=names
    def sym(i,name,size,kind,defined):
        struct.pack_into('<IIIBBH',buf,symoff+16*i,name,0x1200 if defined else 0,size,0x10|kind,0,1 if defined else 0)
    sym(1,0 if missing else 1,8,func_kind,provider)
    sym(2,6,copy_size,1,True)
    struct.pack_into('<6I',buf,hashoff,1,3,1,0,2,0)
    tags=[(4,base+hashoff),(5,base+stroff),(6,base+symoff),(10,len(names)),(11,16)]
    if provider:
        tags.append((14,10))
    else:
        tags.extend([(1,10),(7,base+reloff),(8,24),(9,12)])
        struct.pack_into('<6I',buf,reloff,base+0x700,(1<<8)|164,0,base+0x704,(2<<8)|reloc_kind,0)
    if versioned: tags.append((0x6ffffff0,base+0x600))
    tags.append((0,0))
    for i,t in enumerate(tags):struct.pack_into('<2I',buf,dynoff+8*i,*t)
    loader=b'/usr/lib/ldqnx.so.2\0';buf[interoff:interoff+len(loader)]=loader
    buf[:16]=b'\x7fELF\x01\x01\x01'+bytes(9)
    struct.pack_into('<HHIIIIIHHHHHH',buf,16,3 if provider else 2,42,1,base+0x700,52,0,9,52,32,2 if provider else 3,0,0,0)
    struct.pack_into('<8I',buf,52,1,0,base,base,len(buf),len(buf),7,0x1000)
    struct.pack_into('<8I',buf,84,2,dynoff,base+dynoff,base+dynoff,len(tags)*8,len(tags)*8,6,4)
    if not provider:struct.pack_into('<8I',buf,116,3,interoff,base+interoff,base+interoff,len(loader),len(loader),4,1)
    return buf


class AuditTests(unittest.TestCase):
    def read(self,b):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'sample';p.write_bytes(b);return Elf(p)
    def test_copy_included(self):
        req,types=requirements(self.read(sample()));self.assertEqual(set(req),{'func','obj'});self.assertTrue(req['obj']['copy']);self.assertEqual(types,[162,164])
    def test_good(self):self.assertTrue(compare(self.read(sample()),self.read(sample(provider=True)))['all_symbols_matched'])
    def test_copy_size(self):self.assertFalse(compare(self.read(sample()),self.read(sample(provider=True,copy_size=84)))['all_symbols_matched'])
    def test_wrong_type(self):self.assertFalse(compare(self.read(sample()),self.read(sample(provider=True,func_kind=1)))['all_symbols_matched'])
    def test_missing(self):self.assertFalse(compare(self.read(sample()),self.read(sample(provider=True,missing=True)))['all_symbols_matched'])
    def test_versions(self):
        with self.assertRaises(ValueError):compare(self.read(sample()),self.read(sample(provider=True,versioned=True)))
    def test_unknown_relocation(self):
        with self.assertRaises(ValueError):requirements(self.read(sample(reloc_kind=99)))
    def test_truncated(self):
        with self.assertRaises(ValueError):self.read(sample()[:-1])
    def test_bad_hash_count(self):
        b=sample(); struct.pack_into('<I',b,0x384,0xffffffff)
        with self.assertRaises(ValueError):self.read(b)
    def test_unreachable_export(self):
        b=sample(provider=True);struct.pack_into("<I",b,0x390,0)
        self.assertFalse(compare(self.read(sample()),self.read(b))["all_symbols_matched"])
    def test_hash_cycle(self):
        b=sample(provider=True);struct.pack_into("<I",b,0x394,1)
        with self.assertRaises(ValueError):compare(self.read(sample()),self.read(b))
    def test_reloc_bounds(self):
        b=sample();struct.pack_into('<I',b,0x400,0xffffffff)
        with self.assertRaises(ValueError):requirements(self.read(b))


EXPECTED_R02Z_ARTIFACTS = (
    "unit-O0-reference", "unit-O0-fast", "unit-O2-reference", "unit-O2-fast",
    "decode-O0-motion-p0", "decode-O0-motion-p1",
    "decode-O0-multislice-p0", "decode-O0-multislice-p1",
    "decode-O2-motion-p0", "decode-O2-motion-p1",
    "decode-O2-multislice-p0", "decode-O2-multislice-p1",
)


class R02ZNativeAuditTests(unittest.TestCase):
    def workspace(self, root, artifacts=None, missing=()):
        builds = root / "builds"
        builds.mkdir()
        artifacts = artifacts or {}
        for name in EXPECTED_R02Z_ARTIFACTS:
            if name not in missing:
                (builds / name).write_bytes(artifacts.get(name, sample()))
        provider = root / "synthetic-libc.so.2"
        provider.write_bytes(sample(provider=True))
        return builds, provider

    def run_audit(self, builds, provider, patch_fingerprint=True):
        argv = ["audit_r02z_native.py", str(builds), str(provider)]
        stdout, stderr = io.StringIO(), io.StringIO()
        patcher = (mock.patch.object(
            audit_r02z_native, "REFERENCE_SHA",
            hashlib.sha256(provider.read_bytes()).hexdigest())
            if patch_fingerprint else contextlib.nullcontext())
        with patcher, mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            try:
                status = audit_r02z_native.main()
            except SystemExit as exc:
                status = exc.code
        return status, stdout.getvalue(), stderr.getvalue()

    def summary_for(self, builds, provider):
        status, stdout, stderr = self.run_audit(builds, provider)
        self.assertEqual(stderr, "")
        return status, json.loads(stdout)

    def assert_no_runtime_claim(self, summary):
        self.assertIs(summary["runtime_compatibility_verified"], False)
        self.assertIs(summary["actual_target_runtime_tested"], False)
        for result in summary["results"]:
            self.assertIs(result.get("runtime_compatibility_verified", False), False)

    def test_valid_twelve_artifact_summary(self):
        self.assertEqual(len(EXPECTED_R02Z_ARTIFACTS), 12)
        self.assertEqual(tuple(audit_r02z_native.EXPECTED), EXPECTED_R02Z_ARTIFACTS)
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(pathlib.Path(d))
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 0)
        self.assertEqual(summary["expected"], 12)
        self.assertEqual(summary["audited"], 12)
        self.assertEqual(summary["complete_symbol_matches"], 12)
        self.assertEqual(summary["strict_sh4_count"], 12)
        self.assertEqual(tuple(r["name"] for r in summary["results"]),
                         EXPECTED_R02Z_ARTIFACTS)
        self.assert_no_runtime_claim(summary)

    def test_missing_expected_artifact_fails_closed(self):
        missing = EXPECTED_R02Z_ARTIFACTS[0]
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(pathlib.Path(d), missing=(missing,))
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 1)
        self.assertEqual(summary["audited"], 11)
        self.assertEqual(summary["complete_symbol_matches"], 11)
        self.assertEqual(summary["strict_sh4_count"], 11)
        self.assertEqual(summary["results"][0]["name"], missing)
        self.assertIn("error", summary["results"][0])
        self.assert_no_runtime_claim(summary)

    def test_truncated_expected_artifact_fails_closed(self):
        malformed = EXPECTED_R02Z_ARTIFACTS[0]
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(
                pathlib.Path(d), artifacts={malformed: sample()[:-1]})
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 1)
        self.assertEqual(summary["audited"], 11)
        self.assertIn("error", summary["results"][0])
        self.assert_no_runtime_claim(summary)

    def test_wrong_elf_flags_do_not_pass_on_matching_imports(self):
        artifact = EXPECTED_R02Z_ARTIFACTS[0]
        non_strict = bytearray(sample())
        struct.pack_into("<I", non_strict, 36, 0x8)
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(
                pathlib.Path(d), artifacts={artifact: bytes(non_strict)})
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 1)
        self.assertEqual(summary["complete_symbol_matches"], 12)
        self.assertEqual(summary["strict_sh4_count"], 11)
        self.assertEqual(summary["results"][0]["elf_flags"], "0x8")
        self.assertIs(summary["results"][0]["all_symbols_matched"], True)
        self.assert_no_runtime_claim(summary)

    def test_copy_size_mismatch_does_not_pass_on_strict_flags(self):
        artifact = EXPECTED_R02Z_ARTIFACTS[0]
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(
                pathlib.Path(d), artifacts={artifact: sample(copy_size=84)})
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 1)
        self.assertEqual(summary["complete_symbol_matches"], 11)
        self.assertEqual(summary["strict_sh4_count"], 12)
        self.assertIs(summary["results"][0]["all_symbols_matched"], False)
        self.assertEqual(
            next(r for r in summary["results"][0]["requirements"]
                 if r["name"] == "obj")["status"],
            "type_or_copy_size_mismatch")
        self.assert_no_runtime_claim(summary)

    def test_wrong_interpreter_is_rejected(self):
        artifact = EXPECTED_R02Z_ARTIFACTS[0]
        wrong_interpreter = bytearray(sample())
        wrong_interpreter[0x180] = ord("x")
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(
                pathlib.Path(d), artifacts={artifact: bytes(wrong_interpreter)})
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 1)
        self.assertEqual(summary["audited"], 11)
        self.assertIn("error", summary["results"][0])
        self.assertIn("single-libc QNX executable", summary["results"][0]["error"])
        self.assert_no_runtime_claim(summary)

    def test_wrong_needed_library_is_rejected(self):
        artifact = EXPECTED_R02Z_ARTIFACTS[0]
        wrong_needed = bytearray(sample())
        wrong_needed[0x30A] = ord("x")
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(
                pathlib.Path(d), artifacts={artifact: bytes(wrong_needed)})
            status, summary = self.summary_for(builds, provider)
        self.assertEqual(status, 1)
        self.assertEqual(summary["audited"], 11)
        self.assertIn("error", summary["results"][0])
        self.assertIn("single-libc QNX executable", summary["results"][0]["error"])
        self.assert_no_runtime_claim(summary)

    def test_wrong_provider_digest_is_rejected_without_mocking_pin(self):
        with tempfile.TemporaryDirectory() as d:
            builds, provider = self.workspace(pathlib.Path(d))
            status, stdout, stderr = self.run_audit(
                builds, provider, patch_fingerprint=False)
        self.assertEqual(status, 2)
        self.assertEqual(stdout, "")
        self.assertIn("expected exact private MID 9283251A libc reference", stderr)


if __name__=='__main__':unittest.main()
