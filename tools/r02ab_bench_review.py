#!/usr/bin/env python3
"""Offline, fail-closed review-bundle checker. NEVER authorizes target actions.

Only reads a bounded local JSON file. No BMW/QNX APIs, device access,
commands, firmware, network, credentials, or hardware control.
Evidence digests and review labels are assertions, not authenticated proof.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA_VERSION = 1
MAX_BYTES = 65536
REFERENCE = {
    "hmi_sha256": "9980fff2906ca25084a7156aa00593825b7b4dbf008b5135b235e797a5a5ef01",
    "libgf_sha256": "6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b",
    "libc_sha256": "3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e",
}
# Review records, in linear evidence/review order. This is a planning
# dependency model, NOT an operation schedule or hardware permission.
STAGES = (
    ("bench_setup", "bench_inspection", None),
    ("factory_baseline", "factory_function_observation", None),
    ("recovery_plan", "recovery_plan_review", None),
    ("ram_artifact_review", "static_artifact_review", "ram"),
    ("native_startup", "native_startup_observation", "ram"),
    ("ram_output", "ram_output_observation", "ram"),
    ("graphics_contract", "graphics_contract_review", "display"),
    ("observer_layer", "observer_validation", None),
    ("observer_owner", "observer_validation", None),
    ("observer_references", "observer_validation", None),
    ("observer_mapping", "observer_validation", None),
    ("observer_context", "observer_validation", None),
    ("observer_work", "observer_validation", None),
    ("observer_baseline", "observer_validation", None),
    ("observer_order", "observer_validation", None),
    ("handback_plan", "handback_plan_review", "display"),
    ("display_artifact_review", "static_artifact_review", "display"),
    ("frame_observation", "independent_frame_observation", "display"),
    ("handback_observation", "independent_handback_observation", "display"),
    ("post_test_baseline", "factory_function_observation", "display"),
)
ROOT_FIELDS = {
    "schema_version", "data_class", "subject", "session", "location",
    "identification", "installed_reference", "artifact_sha256", "records",
    "halt_reason",
}
COMMON = {"subject", "session", "sequence", "evidence_sha256", "operator", "reviewer"}
ID_FIELDS = COMMON | {"source", "ecu_family", "ecu_label", "zusb",
                      "hardware_id", "software_id", "read_only"}
REF_FIELDS = COMMON | {"source", "hmi_sha256", "libgf_sha256", "libc_sha256"}
REVIEW_FIELDS = COMMON | {"source", "result", "artifact_sha256"}
HALTS = {"identity_conflict", "unexpected_mutation", "power_instability",
         "factory_function_loss", "ownership_uncertain", "observer_unavailable",
         "runtime_fault", "rollback_uncertain", "operator_stop"}

class InvalidBundle(ValueError):
    pass

def require(condition, label):
    if not condition:
        # Labels are fixed schema paths; never echo user-supplied data.
        raise InvalidBundle(label)

def fields(obj, expected, label):
    require(type(obj) is dict and set(obj) == expected, label)

def pattern(value, regex):
    return type(value) is str and re.fullmatch(regex, value) is not None

def digest(value):
    return pattern(value, r"[0-9a-f]{64}") and value != "0" * 64

def counter(value):
    return type(value) is int and 0 < value < 2**32

def blank_bundle():
    return {
        "schema_version": SCHEMA_VERSION, "data_class": "private_review",
        "subject": None, "session": None, "location": None,
        "identification": [None, None], "installed_reference": None,
        "artifact_sha256": {"ram": None, "display": None},
        "records": {name: None for name, _, _ in STAGES},
        "halt_reason": None,
    }

def validate_common(record, root, path):
    require(record["subject"] == root["subject"] and root["subject"] is not None,
            path + ".subject")
    require(record["session"] == root["session"] and root["session"] is not None,
            path + ".session")
    require(counter(record["sequence"]), path + ".sequence")
    require(digest(record["evidence_sha256"]), path + ".evidence_sha256")
    require(pattern(record["operator"], r"person-[0-9a-f]{12}"), path + ".operator")
    require(pattern(record["reviewer"], r"person-[0-9a-f]{12}"), path + ".reviewer")
    require(record["operator"] != record["reviewer"], path + ".separate_reviewers")

def validate_bundle(root):
    fields(root, ROOT_FIELDS, "root.fields")
    require(type(root["schema_version"]) is int and root["schema_version"] == SCHEMA_VERSION,
            "root.schema_version")
    require(root["data_class"] in ("private_review", "synthetic"), "root.data_class")
    require(root["subject"] is None or pattern(root["subject"], r"target-[0-9a-f]{12}"),
            "root.subject")
    require(root["session"] is None or pattern(root["session"], r"session-[0-9a-f]{12}"),
            "root.session")
    require(root["location"] in (None, "vehicle_read_only", "spare_bench"), "root.location")
    require(root["halt_reason"] is None or
            (type(root["halt_reason"]) is str and root["halt_reason"] in HALTS),
            "root.halt_reason")
    fields(root["artifact_sha256"], {"ram", "display"}, "root.artifact_sha256")
    for role in ("ram", "display"):
        h = root["artifact_sha256"][role]
        require(h is None or digest(h), "root.artifact_sha256." + role)
    require(root["artifact_sha256"]["ram"] is None or
            root["artifact_sha256"]["ram"] != root["artifact_sha256"]["display"],
            "root.artifact_roles_must_differ")
    require(type(root["identification"]) is list and len(root["identification"]) == 2,
            "identification.length")
    for i, rec in enumerate(root["identification"]):
        path = "identification." + str(i)
        if rec is None:
            continue
        fields(rec, ID_FIELDS, path + ".fields")
        validate_common(rec, root, path)
        require(rec["source"] in ("ecu_identification_read_only", "uif_read_only"),
                path + ".source")
        require(rec["read_only"] is True, path + ".read_only")
        require(rec["ecu_family"] in ("CIC_MID", "CIC_HIGH", "UNKNOWN"), path + ".ecu_family")
        require(pattern(rec["ecu_label"], r"[A-Za-z0-9_. -]{1,24}") and
                rec["ecu_label"].strip() == rec["ecu_label"] and bool(rec["ecu_label"]),
                path + ".ecu_label")
        # Preserve the exact reported number, including leading zeroes.
        # This conservative format is not a BMW-wide definition of ZUSB.
        require(pattern(rec["zusb"], r"[0-9]{7,8}"), path + ".zusb")
        for name in ("hardware_id", "software_id"):
            require(rec[name] is None or pattern(rec[name], r"[A-Za-z0-9_.-]{1,16}"),
                    path + "." + name)
    ref = root["installed_reference"]
    if ref is not None:
        fields(ref, REF_FIELDS, "installed_reference.fields")
        validate_common(ref, root, "installed_reference")
        require(ref["source"] == "authorized_installed_readback",
                "installed_reference.source")
        for name in REFERENCE:
            require(digest(ref[name]), "installed_reference." + name)
    fields(root["records"], {name for name, _, _ in STAGES}, "records.fields")
    for name, source, role in STAGES:
        rec = root["records"][name]
        if rec is None:
            continue
        path = "records." + name
        fields(rec, REVIEW_FIELDS, path + ".fields")
        validate_common(rec, root, path)
        require(rec["source"] == source, path + ".source")
        require(rec["result"] in ("reviewed", "unresolved", "rejected"), path + ".result")
        if role is None:
            require(rec["artifact_sha256"] is None, path + ".artifact_sha256")
        else:
            require(digest(rec["artifact_sha256"]), path + ".artifact_sha256")
    # Each record digest represents a separately reviewed evidence envelope,
    # not necessarily a different raw file. Reject repeated envelopes.
    present = [rec for rec in root["identification"] if rec is not None]
    if ref is not None:
        present.append(ref)
    present.extend(rec for rec in root["records"].values() if rec is not None)
    hashes = [rec["evidence_sha256"] for rec in present]
    require(len(set(hashes)) == len(hashes), "root.replayed_evidence_envelope")

def evaluate(root):
    validate_bundle(root)
    steps = []
    previous = 0
    blocked = False

    def add(name, status, reason=None):
        nonlocal blocked
        row = {"gate": name, "status": status}
        if reason:
            row["reason"] = reason
        steps.append(row)
        if status != "RECORDED_FOR_REVIEW":
            blocked = True

    def seq_ok(record):
        nonlocal previous
        if record["sequence"] <= previous:
            return False
        previous = record["sequence"]
        return True

    # A declared stop cannot be bypassed by supplying later reviewed records.
    if root["halt_reason"] is not None:
        add("halt", "STOPPED", root["halt_reason"])
    elif root["subject"] is None or root["session"] is None or root["location"] is None:
        add("identity_intake", "MISSING", "subject_session_location")
    else:
        a, b = root["identification"]
        if a is None or b is None:
            add("identity_intake", "MISSING", "two_read_only_captures")
        elif not seq_ok(a) or not seq_ok(b):
            add("identity_intake", "REJECTED", "capture_order")
        elif any(a[k] != b[k] for k in
                 ("ecu_family", "ecu_label", "zusb", "hardware_id", "software_id")):
            add("identity_intake", "REJECTED", "identification_conflict")
        elif a["ecu_family"] != "CIC_MID":
            add("identity_intake", "REJECTED", "mid_identity_not_established")
        else:
            add("identity_intake", "RECORDED_FOR_REVIEW")
    # Vehicle read-only identification is the END of the vehicle path.
    # All installed-file fingerprint/review and execution evidence belongs
    # to a separately identified spare; never solicit a live-car extraction.
    if blocked:
        if steps[-1]["gate"] == "halt":
            add("identity_intake", "BLOCKED", "declared_stop")
        add("spare_bench_only", "BLOCKED", "earlier_gate")
    elif root["location"] != "spare_bench":
        add("spare_bench_only", "STOPPED", "vehicle_read_only_not_a_test_bench")
    else:
        add("spare_bench_only", "RECORDED_FOR_REVIEW")
    if blocked:
        add("installed_reference", "BLOCKED", "earlier_gate")
    elif root["installed_reference"] is None:
        add("installed_reference", "MISSING", "installed_fingerprints_not_supplied")
    elif not seq_ok(root["installed_reference"]):
        add("installed_reference", "REJECTED", "review_order")
    elif any(root["installed_reference"][k] != v for k, v in REFERENCE.items()):
        add("installed_reference", "REJECTED", "different_reference_requires_reanalysis")
    else:
        add("installed_reference", "RECORDED_FOR_REVIEW")
    for name, _, role in STAGES:
        rec = root["records"][name]
        if blocked:
            add(name, "BLOCKED", "earlier_gate")
        elif rec is None:
            add(name, "MISSING", "review_evidence_not_supplied")
        elif not seq_ok(rec):
            add(name, "REJECTED", "review_order")
        elif rec["result"] != "reviewed":
            add(name, "REJECTED", "review_unresolved_or_rejected")
        elif role is not None and rec["artifact_sha256"] != root["artifact_sha256"][role]:
            add(name, "REJECTED", "artifact_identity_mismatch")
        else:
            add(name, "RECORDED_FOR_REVIEW")
    # Even a syntactically complete private bundle never proves truth.
    # There is deliberately no EXECUTE, READY, or AUTHORIZE outcome.
    disposition = ("SYNTHETIC_ONLY" if root["data_class"] == "synthetic" else
                   "BLOCKED_OR_INCOMPLETE" if blocked else "MANUAL_REVIEW_ONLY")
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": "offline evidence bookkeeping; labels and digests are not verified proof",
        "disposition": disposition,
        "hardware_authorized": False,
        "target_execution_authorized": False,
        "flash_authorized": False,
        "actual_target_runtime_tested": False,
        "evidence_authenticity_verified": False,
        "records_complete_for_manual_review": not blocked,
        "first_unresolved_gate": next((s["gate"] for s in steps
                                      if s["status"] != "RECORDED_FOR_REVIEW"), None),
        "gates": steps,
    }

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidBundle("json.duplicate_key")
        result[key] = value
    return result

def reject_constant(_):
    raise InvalidBundle("json.nonfinite_number")

def read_bundle(path):
    # One known local file, bounded before parsing. Never follows any path
    # supplied inside JSON; no raw diagnostic export is opened.
    filename = Path(path)
    require(filename.is_file() and not filename.is_symlink(), "json.regular_file")
    with filename.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, "json.size")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicates,
                          parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        if isinstance(exc, InvalidBundle):
            raise
        raise InvalidBundle("json.invalid") from None

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", nargs="?", help="private sanitized JSON manifest")
    parser.add_argument("--template", action="store_true", help="print blank manifest")
    args = parser.parse_args(argv)
    if args.template and args.bundle is None:
        print(json.dumps(blank_bundle(), indent=2))
        return 0
    if args.template or args.bundle is None:
        parser.error("use one bundle path or --template")
    try:
        result = evaluate(read_bundle(args.bundle))
    except (OSError, InvalidBundle, TypeError, RecursionError) as exc:
        # InvalidBundle messages are fixed schema paths. Never print raw
        # diagnostic values, arbitrary keys, parser details, or OS paths.
        reason = str(exc) if isinstance(exc, InvalidBundle) else "json.invalid_or_unreadable"
        print(json.dumps({"disposition": "INVALID_BUNDLE", "reason": reason,
                          "hardware_authorized": False,
                          "target_execution_authorized": False,
                          "flash_authorized": False}), file=sys.stdout)
        return 2
    print(json.dumps(result, indent=2))
    # 0 only for a structurally complete private review bundle, never
    # hardware approval. Synthetic or incomplete bundles are nonzero.
    return 0 if result["disposition"] == "MANUAL_REVIEW_ONLY" else 1

if __name__ == "__main__":
    sys.exit(main())
