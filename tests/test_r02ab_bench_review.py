"""Synthetic-only evidence bookkeeping tests. No BMW or QNX dependencies."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import r02ab_bench_review as gate

def sha(label):
    return hashlib.sha256(("R02AB synthetic only:" + str(label)).encode()).hexdigest()

def common(root, seq):
    return {"subject": root["subject"], "session": root["session"],
            "sequence": seq, "evidence_sha256": sha("evidence" + str(seq)),
            "operator": "person-000000000001", "reviewer": "person-000000000002"}

def full(kind="synthetic", location="spare_bench"):
    root = gate.blank_bundle()
    root.update(subject="target-000000000001", session="session-000000000001",
                location=location, data_class=kind)
    for seq in (1, 2):
        root["identification"][seq-1] = {
            **common(root, seq), "source": "ecu_identification_read_only",
            "read_only": True, "ecu_family": "CIC_MID", "ecu_label": "CIC",
            "zusb": "0000001", "hardware_id": "TEST-HW", "software_id": "TEST-SW"}
    root["installed_reference"] = {**common(root, 3),
                                   "source": "authorized_installed_readback",
                                   **gate.REFERENCE}
    root["artifact_sha256"] = {"ram": sha("ram"), "display": sha("display")}
    for seq, (name, source, role) in enumerate(gate.STAGES, 4):
        root["records"][name] = {**common(root, seq), "source": source,
                                 "result": "reviewed",
                                 "artifact_sha256": root["artifact_sha256"][role] if role else None}
    return root

class ReviewTests(unittest.TestCase):
    def check(self, root, first=None, disposition=None):
        before = copy.deepcopy(root)
        out = gate.evaluate(root)
        self.assertEqual(root, before)  # pure, non-mutating evaluation
        for key in ("hardware_authorized", "target_execution_authorized", "flash_authorized",
                    "actual_target_runtime_tested", "evidence_authenticity_verified"):
            self.assertIs(out[key], False)
        if first is not None:
            self.assertEqual(out["first_unresolved_gate"], first)
        if disposition is not None:
            self.assertEqual(out["disposition"], disposition)
        return out

    def test_blank(self):
        self.check(gate.blank_bundle(), "identity_intake", "BLOCKED_OR_INCOMPLETE")

    def test_reference_pins_match_preceding_public_evidence(self):
        evidence = ROOT / "evidence"
        firmware = json.loads((evidence/"firmware_comparison.json").read_text())
        leaf = json.loads((evidence/"r02r_mid_leaf_probe.json").read_text())
        audit = json.loads((evidence/"r02z_native_audit.json").read_text())
        self.assertEqual(firmware["firmware"], "9283251A.0pb")
        self.assertEqual(gate.REFERENCE["hmi_sha256"], firmware["hmi_symbols"]["MID"]["hmi_sha256"])
        self.assertEqual(gate.REFERENCE["libgf_sha256"], leaf["library_sha256"])
        self.assertEqual(len(audit["results"]), 12)
        for result in audit["results"]:
            self.assertEqual(gate.REFERENCE["libc_sha256"], result["provider_sha256"])
        self.assertFalse(audit["actual_target_runtime_tested"])
        self.assertFalse(leaf["qnx_runtime_tested"])

    def test_template_matches_code(self):
        self.assertEqual(json.loads((ROOT / "bench/r02ab_intake_template.json").read_text()),
                         gate.blank_bundle())

    def test_complete_synthetic_never_authorizes(self):
        r = self.check(full(), disposition="SYNTHETIC_ONLY")
        self.assertTrue(r["records_complete_for_manual_review"])
        self.assertIsNone(r["first_unresolved_gate"])
        self.assertEqual(len(r["gates"]), 3 + len(gate.STAGES))

    def test_complete_private_label_still_manual(self):
        r = self.check(full("private_review"), disposition="MANUAL_REVIEW_ONLY")
        self.assertTrue(r["records_complete_for_manual_review"])

    def test_vehicle_cannot_satisfy_bench(self):
        r = self.check(full("private_review", "vehicle_read_only"), "spare_bench_only",
                       "BLOCKED_OR_INCOMPLETE")
        self.assertTrue(all(x["status"] == "BLOCKED" for x in r["gates"][2:]))

    def test_vehicle_identity_only(self):
        root = full("private_review", "vehicle_read_only")
        root["installed_reference"] = None
        self.check(root, "spare_bench_only", "BLOCKED_OR_INCOMPLETE")

    def test_all_halts(self):
        for reason in gate.HALTS:
            with self.subTest(reason=reason):
                root = full("private_review")
                root["halt_reason"] = reason
                self.check(root, "halt", "BLOCKED_OR_INCOMPLETE")

    def test_missing_each_identification(self):
        for i in (0, 1):
            with self.subTest(i=i):
                root = full()
                root["identification"][i] = None
                self.check(root, "identity_intake")

    def test_identity_conflict_each_field(self):
        for name, value in (("ecu_family", "CIC_HIGH"), ("ecu_label", "CIC-MID"),
                            ("zusb", "0000002"), ("hardware_id", "OTHER-HW"),
                            ("software_id", None)):
            with self.subTest(name=name):
                root = full()
                root["identification"][1][name] = value
                self.check(root, "identity_intake")

    def test_high_or_unknown_no_match_even_if_consistent(self):
        for value in ("CIC_HIGH", "UNKNOWN"):
            with self.subTest(value=value):
                root = full()
                for rec in root["identification"]:
                    rec["ecu_family"] = value
                self.check(root, "identity_intake")

    def test_numeric_zusb_rejected_not_normalized(self):
        root = full()
        root["identification"][1]["zusb"] = 1
        with self.assertRaises(gate.InvalidBundle):
            gate.evaluate(root)

    def test_reference_missing(self):
        root = full()
        root["installed_reference"] = None
        self.check(root, "installed_reference")

    def test_reference_package_number_not_substitute(self):
        root = full()
        for rec in root["identification"]:
            rec["zusb"] = "9283251"  # synthetic coincidence with package stem
        root["installed_reference"] = None
        self.check(root, "installed_reference")

    def test_every_reference_fingerprint_mismatch(self):
        for key in gate.REFERENCE:
            with self.subTest(key=key):
                root = full()
                root["installed_reference"][key] = sha("other")
                self.check(root, "installed_reference")

    def test_archive_reference_not_installed(self):
        root = full()
        root["installed_reference"]["source"] = "downloaded_archive"
        with self.assertRaises(gate.InvalidBundle):
            gate.evaluate(root)

    def test_every_missing_gate_blocks_all_later_records(self):
        for i, (name, _, _) in enumerate(gate.STAGES):
            with self.subTest(name=name):
                root = full("private_review")
                root["records"][name] = None
                r = self.check(root, name, "BLOCKED_OR_INCOMPLETE")
                self.assertTrue(all(x["status"] == "BLOCKED" for x in r["gates"][4+i:]))

    def test_every_explicit_negative_review(self):
        for name, _, _ in gate.STAGES:
            for result in ("unresolved", "rejected"):
                with self.subTest(name=name, result=result):
                    root = full()
                    root["records"][name]["result"] = result
                    self.check(root, name)

    def test_each_out_of_order_review(self):
        for name, _, _ in gate.STAGES:
            with self.subTest(name=name):
                root = full()
                root["records"][name]["sequence"] -= 1
                self.check(root, name)

    def test_each_wrong_artifact(self):
        for name, _, role in gate.STAGES:
            if role:
                with self.subTest(name=name):
                    root = full()
                    root["records"][name]["artifact_sha256"] = sha("wrong")
                    self.check(root, name)

    def test_missing_artifact_digest(self):
        for role, name in (("ram", "ram_artifact_review"),
                           ("display", "graphics_contract")):
            with self.subTest(role=role):
                root = full()
                root["artifact_sha256"][role] = None
                self.check(root, name)

    def test_artifact_roles_not_interchangeable(self):
        root = full()
        root["artifact_sha256"]["display"] = root["artifact_sha256"]["ram"]
        with self.assertRaises(gate.InvalidBundle):
            gate.evaluate(root)

    def test_non_artifact_observation_cannot_claim_payload(self):
        root = full()
        root["records"]["observer_layer"]["artifact_sha256"] = sha("ram")
        with self.assertRaises(gate.InvalidBundle):
            gate.evaluate(root)

    def test_source_kind_enforced_for_every_stage(self):
        for name, _, _ in gate.STAGES:
            with self.subTest(name=name):
                root = full()
                root["records"][name]["source"] = "wrapper_return_only"
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_every_record_subject_session_mismatch(self):
        for key, value in (("subject", "target-000000000002"),
                           ("session", "session-000000000002")):
            for i in range(3+len(gate.STAGES)):
                with self.subTest(key=key, index=i):
                    root = full()
                    refs = root["identification"]+[root["installed_reference"]]+list(root["records"].values())
                    refs[i][key] = value
                    with self.assertRaises(gate.InvalidBundle):
                        gate.evaluate(root)

    def test_every_record_same_operator_reviewer(self):
        for i in range(3+len(gate.STAGES)):
            with self.subTest(index=i):
                root = full()
                refs = root["identification"]+[root["installed_reference"]]+list(root["records"].values())
                refs[i]["reviewer"] = refs[i]["operator"]
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_reused_review_envelope(self):
        root = full()
        root["records"]["observer_owner"]["evidence_sha256"] = root["records"]["observer_layer"]["evidence_sha256"]
        with self.assertRaises(gate.InvalidBundle):
            gate.evaluate(root)

    def test_all_invalid_sequence_types(self):
        for value in (True, False, 0, -1, 2**32, "4", 1.5, None):
            with self.subTest(value=value):
                root = full()
                root["records"]["bench_setup"]["sequence"] = value
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_out_of_order_identity_or_reference(self):
        for seqs in ((2, 1, 3), (1, 2, 2)):
            with self.subTest(seqs=seqs):
                root = full()
                for rec, seq in zip(root["identification"]+[root["installed_reference"]], seqs):
                    rec["sequence"] = seq
                self.check(root, "identity_intake" if seqs[0] > seqs[1] else "installed_reference")

    def test_read_only_exact_boolean(self):
        for value in (1, "true", False, None):
            with self.subTest(value=value):
                root = full()
                root["identification"][0]["read_only"] = value
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_bad_digests(self):
        for value in ("0"*64, "a"*63, "A"*64, "g"*64, None, 42, []):
            with self.subTest(value=value):
                root = full()
                root["records"]["bench_setup"]["evidence_sha256"] = value
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_unexpected_fields_rejected(self):
        for index in range(4):
            with self.subTest(index=index):
                root = full()
                obj = [root, root["identification"][0], root["installed_reference"],
                       root["records"]["bench_setup"]][index]
                obj["raw_diagnostic_data"] = "private"
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_wrong_schema_version_and_bool(self):
        for value in (True, 0, 2, "1"):
            with self.subTest(value=value):
                root = full()
                root["schema_version"] = value
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(root)

    def test_privacy_no_raw_ids_in_result(self):
        root = full()
        text = json.dumps(self.check(root))
        for token in (root["subject"], root["session"], root["identification"][0]["zusb"],
                      root["identification"][0]["hardware_id"], root["identification"][0]["software_id"],
                      root["identification"][0]["operator"], root["installed_reference"]["hmi_sha256"]):
            self.assertNotIn(token, text)

    def test_malformed_root_types(self):
        for value in (None, [], 3, "x", {}):
            with self.subTest(value=value):
                with self.assertRaises(gate.InvalidBundle):
                    gate.evaluate(value)

class FileTests(unittest.TestCase):
    def cli(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"private_input.json"
            path.write_bytes(data)
            result = subprocess.run([sys.executable, str(ROOT/"tools/r02ab_bench_review.py"),
                                     str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, timeout=5)
            self.assertEqual(path.read_bytes(), data)
            self.assertNotIn(str(path), result.stdout+result.stderr)
            return result.returncode, json.loads(result.stdout)

    def test_invalid_json_inputs(self):
        for data in (b'{"x":1,"x":2}', b'{"a": NaN}', b'{"a": Infinity}',
                     b'not json', b'\xff', b'['*1500+b']'*1500, b' '*65537):
            with self.subTest(size=len(data)):
                code, result = self.cli(data)
                self.assertEqual(code, 2)
                self.assertIs(result["hardware_authorized"], False)
                self.assertEqual(result["disposition"], "INVALID_BUNDLE")

    def test_cli_dispositions(self):
        for root, expected in ((gate.blank_bundle(), 1), (full(), 1),
                               (full("private_review"), 0)):
            with self.subTest(expected=expected):
                code, result = self.cli(json.dumps(root).encode())
                self.assertEqual(code, expected)
                self.assertIs(result["hardware_authorized"], False)

    def test_cli_error_hides_unknown_values_and_keys(self):
        root = full()
        root["private-key-unexpected"] = "private-value-unexpected"
        code, result = self.cli(json.dumps(root).encode())
        self.assertEqual(code, 2)
        self.assertNotIn("private-key-unexpected", json.dumps(result))
        self.assertNotIn("private-value-unexpected", json.dumps(result))

if __name__ == "__main__":
    unittest.main(verbosity=2)
