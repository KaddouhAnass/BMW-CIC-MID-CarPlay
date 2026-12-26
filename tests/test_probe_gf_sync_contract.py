#!/usr/bin/env python3
"""Public evidence cross-check, no reference files required."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
m,h=(json.loads((root/"evidence"/f"r02x_{k}_sync_contract.json").read_text()) for k in ("mid","high"))
assert m["library_sha256"]=="6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b"
assert h["library_sha256"]=="d963af0f80995cded6a050275b9df06bd1e0f77c56f26bbe177bf7b37a10294a"
assert m["functions"]==h["functions"]
for x in (m,h):
    assert x["case_count"]==31==sum(len(f["cases"]) for f in x["functions"].values())
    for k in ("target_runtime_tested","actual_ownership_proven","actual_completion_proven","independent_readback_proven"):
        assert x[k] is False
def find(fn,case):
    return next(x for x in m["functions"][fn]["cases"] if x["case"]==case)
assert not find("gf_layer_attach","local_only_bit1")["service_called"]
assert find("gf_layer_attach","service_success_lock_failure")["calls"]==["alloc","service","lock","error","free"]
assert find("gf_layer_detach","service_error_ignored")["local_cleanup_called"]
assert find("gf_layer_update_multi","service_failure")["pending_cleared"]
assert not find("gf_layer_update_multi","mixed_display_rejected")["pending_cleared"]
assert find("iod_layer_query_state","status_0")["copy_helper_invoked"]
assert not find("iod_layer_query_state","status_19")["copy_helper_invoked"]
assert find("gf_display_wait_vsync","status_0")["reply_bytes"]==0
print("R02X published evidence: 31 MID + 31 HIGH cases, identical wrapper observations")
