#!/usr/bin/env python3
"""Compare decoder-only GCC optimization candidates; never measure CIC MID FPS."""
import argparse
import json
import os
from pathlib import Path
import resource
import re
import statistics
import subprocess
import tempfile
import time

import benchmark_r02az as az

# All other objects use the established R02AZ compiler flags. LTO applies
# only to the verified decoder objects; no source or encoding modifications.
CANDIDATES = {
    "baseline": ([], []),
    "o3": (["-O3"], []),
    "lto": (["-flto"], ["-O2", "-flto"]),
}
REPEATS = 5


def compiler_flags(candidate, sh4, sanitized=False):
    dec, link = CANDIDATES[candidate]
    if sanitized:
        # Preserve sanitizers in the optimizer comparison. Only the decoder
        # objects change optimization level; link-time optimization must use
        # the same sanitizer instrumentation at link as in the compile pass.
        link = ["-O1" if candidate == "baseline" else "-O2", *link]
    if sh4 and candidate == "lto":
        # LTO performs machine code generation at link time.
        link = [*link, "-m4", "-ml", "-Wa,--isa=sh4", "-mdiv=call-div1",
                "-ffreestanding", "-fno-builtin", "-fno-pie", "-fno-stack-protector"]
    return dec, link


def compile_fixture(build, source, exe, sh4):
    cc, flags, link, common, d = build
    obj = d/"fixture.o"
    az.run([cc, *flags, "-std=c99", "-c", source, "-o", obj])
    # LTO requires the linker compiler driver, not raw ld.
    az.run([cc, *link, *common, obj, "-lgcc", "-o", exe])
    if sh4:
        az.elf(obj)
        az.elf(exe, True)


def text_size(exe):
    # ELF sections rather than disk size, which can include debug data.
    output = az.run(["readelf", "-W", "-S", exe], capture_output=True, text=True).stdout
    sections = {}
    for line in output.splitlines():
        match = re.match(r"\s*\[\s*\d+\]\s+(\.text|\.rodata|\.data|\.bss)\s+\S+\s+\S+\s+\S+\s+([0-9a-fA-F]+)\b", line)
        if match:
            sections[match.group(1)] = int(match.group(2), 16)
    assert ".text" in sections and ".bss" in sections
    return sections


def runner_models(sh4):
    if not sh4:
        return {"host": []}
    qemu = os.environ.get("SH4_QEMU", "qemu-sh4")
    return {cpu: [qemu, "-cpu", cpu] for cpu in ("sh7750r", "sh7785")}


def timed(runner, exe):
    start_r = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    az.run([*runner, exe], stdout=subprocess.DEVNULL, timeout=180)
    stop = time.perf_counter_ns()
    stop_r = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = stop_r.ru_utime + stop_r.ru_stime - start_r.ru_utime - start_r.ru_stime
    return {"wall_ms": round((stop-start)/1e6, 3), "child_cpu_ms": round(cpu*1000, 3)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("arch", choices=("host", "sh4"))
    p.add_argument("output", type=Path)
    a = p.parse_args()
    sh4 = a.arch == "sh4"
    with tempfile.TemporaryDirectory(prefix="r02ba-") as temp:
        w = Path(temp)
        az.run(["python3", "tools/prepare_h264bsd.py", a.upstream.resolve(), w/"verified"])
        decoder = w/"verified/src"
        names = sorted(f.name for f in decoder.glob("*.c"))
        fixtures = [az.fixture(w, name, refs) for name in ("motion", "multislice") for refs in (1,2,3)]
        results, timings = [], []
        oracle = {}
        models = runner_models(sh4)
        # All 6 bitstreams must pass on every candidate and model. Timing
        # is intentionally restricted to two 3-reference fixtures.
        configs = ["strict-sh4"] if sh4 else ["optimized", "sanitized"]
        for config in configs:
            builds = {}
            for candidate in CANDIDATES:
                dec, link = compiler_flags(candidate, sh4, config == "sanitized")
                builds[candidate] = az.build(w, decoder, names, config,
                    build_label=config+"-"+candidate, decoder_flags=dec, link_flags=link)
            ptr = 4 if sh4 else az.struct.calcsize("P")
            for source, yuv, meta in fixtures:
                shape, refs = meta["fixture"], meta["sps_max_num_ref_frames"]
                exes = {}
                for candidate, build in builds.items():
                    exe = build[-1]/"decode"
                    compile_fixture(build, source, exe, sh4)
                    exes[candidate] = exe
                    sections = text_size(exe)
                    for model, runner in models.items():
                        capture = build[-1]/"capture"
                        with capture.open("wb") as out:
                            az.run([*runner, exe], stdout=out, timeout=180)
                        report = az.check(capture, yuv, names, meta, ptr, decoder)
                        key = (shape, refs)
                        if key not in oracle:
                            assert candidate == "baseline"
                            oracle[key] = report
                        else:
                            assert oracle[key] == report, (config, candidate, model, key)
                        result = dict(config=config, candidate=candidate, model=model,
                                      fixture=shape, refs=refs, frames_exact=report["frames_exact"],
                                      encoded_sha256=report["fixture_sha256"],
                                      capture_sha256=report["capture_sha256"],
                                      trace_sha256=report["trace_sha256"],
                                      reserve=report["reserved"], sections=sections)
                        results.append(result)
                        print("R02BA_EXACT",config,candidate,model,shape,refs,
                              "frames",result["frames_exact"],"text",sections[".text"],
                              "reserve",result["reserve"],flush=True)
                if refs == 3 and config != "sanitized":
                    for model, runner in models.items():
                        # Warm each executable once; rotate execution order
                        # to mitigate systematic ordering/load effects.
                        for exe in exes.values():
                            timed(runner, exe)
                        samples = {candidate: [] for candidate in CANDIDATES}
                        order = list(CANDIDATES)
                        for repetition in range(REPEATS):
                            for candidate in order[repetition%3:]+order[:repetition%3]:
                                samples[candidate].append(timed(runner, exes[candidate]))
                        for candidate, data in samples.items():
                            row = dict(candidate=candidate, model=model, fixture=shape,
                                       refs=refs, repeats=REPEATS, samples=data,
                                       median_wall_ms=statistics.median(x["wall_ms"] for x in data),
                                       median_child_cpu_ms=statistics.median(x["child_cpu_ms"] for x in data))
                            timings.append(row)
                            print("R02BA_TIMING",json.dumps(row,sort_keys=True),flush=True)
        # 6 streams × 3 candidates × 2 host builds OR 2 SH4 models × 60 frames.
        assert len(results)==36 and sum(r["frames_exact"] for r in results)==2160
        assert len(timings)==(12 if sh4 else 6)
        report = dict(arch=a.arch, actual_target_runtime_tested=False,
                      candidate_flags=CANDIDATES, results=results, timings=timings)
        a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
        print("PASS R02BA: 2160 exact frames; identical allocation traces; timing informational only",flush=True)


if __name__ == "__main__":
    main()
