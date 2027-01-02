#!/usr/bin/env python3
"""Measure the two R02BB fast paths independently; not target FPS."""
import argparse
import json
from pathlib import Path
import statistics
import tempfile

import benchmark_r02az as az
import benchmark_r02ba as ba
import benchmark_r02bb as bb
from prepare_r02bd import MODES, SHOW, FLUSH, prepare_mode

REPEATS = 4  # each candidate goes first exactly once, after warmups


def boundary_test(build, decoder, mode, defs, sh4, models):
    cc, flags, link, common, d = build
    obj, exe = d/"bitstream.o", d/"bitstream"
    az.run([cc, *flags, "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
            *([] if sh4 else ["-DR02E_HOST"]), *defs,
            "-I", decoder, "-c", "tests/r02bb_bitstream.c", "-o", obj])
    required = {"h264bsd_stream.c.o"}
    if sh4:
        required |= {"start.S.o", "io_sh4.c.o", "write.S.o"}
    selected = [p for p in common if p.name in required]
    assert {p.name for p in selected} == required
    az.run([cc, *link, obj, *selected, "-lgcc", "-o", exe])
    if sh4:
        az.elf(obj)
        az.elf(exe, True)
    for model, runner in models.items():
        az.run([*runner, exe], timeout=120)
        print("R02BD_BOUNDARY", mode, model, bb.STATES, bb.ADVANCES, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("arch", choices=("host", "sh4"))
    p.add_argument("output", type=Path)
    a = p.parse_args()
    sh4 = a.arch == "sh4"
    with tempfile.TemporaryDirectory(prefix="r02bd-") as temp:
        w = Path(temp)
        defs = {mode: prepare_mode(a.upstream.resolve(), w/mode, mode) for mode in MODES}
        decoders = {mode: w/mode/"src" for mode in MODES}
        full = decoders["inline"]
        names = sorted(f.name for f in full.glob("*.c"))
        all_files = sorted(f.name for f in full.iterdir())
        # Byte-exact full mapping and a single anchored mapping removed in
        # each ablation. No changes to implementation or allocation sites.
        for mode, dec in decoders.items():
            assert sorted(f.name for f in dec.iterdir()) == all_files
            for name in all_files:
                expected = (full/name).read_bytes()
                if name == "h264bsd_stream.h":
                    if mode == "show-only":
                        expected = expected.replace(FLUSH, b"")
                    elif mode == "flush-only":
                        expected = expected.replace(SHOW, b"")
                assert (dec/name).read_bytes() == expected, (mode, name)
        assert defs["baseline"] == [] and all(defs[m] == ["-DR02BB_INLINE_BITS"] for m in MODES[1:])
        fixtures = [az.fixture(w, name, refs) for name in ("motion","multislice") for refs in (1,2,3)]
        results, timings, boundaries = [], [], []
        oracle = {}
        models = ba.runner_models(sh4)
        configs = ["strict-sh4"] if sh4 else ["optimized","sanitized"]
        for config in configs:
            builds = {}
            for mode in MODES:
                builds[mode] = az.build(w, decoders[mode], names, config,
                                       build_label=config+"-"+mode, decoder_flags=defs[mode])
                boundary_test(builds[mode], decoders[mode], mode, defs[mode], sh4, models)
                boundaries.extend(dict(config=config, mode=mode, model=model,
                                       states=bb.STATES, advances=bb.ADVANCES) for model in models)
            ptr = 4 if sh4 else az.struct.calcsize("P")
            for source, yuv, meta in fixtures:
                shape, refs = meta["fixture"], meta["sps_max_num_ref_frames"]
                exes = {}
                for mode, build in builds.items():
                    exe = build[-1]/"decode"
                    ba.compile_fixture(build, source, exe, sh4)
                    exes[mode] = exe
                    sections = ba.text_size(exe)
                    # Selected decoder translation units, excluding harness.
                    subset = sum(ba.text_size(build[-1]/(n+".o"))[".text"]
                                 for n in ("h264bsd_stream.c","h264bsd_cavlc.c","h264bsd_vlc.c"))
                    for model, runner in models.items():
                        capture = build[-1]/"capture"
                        with capture.open("wb") as out:
                            az.run([*runner, exe], stdout=out, timeout=180)
                        report = az.check(capture, yuv, names, meta, ptr, decoders[mode])
                        key = (shape, refs)
                        if key not in oracle:
                            assert mode == "baseline"
                            oracle[key] = report
                        else:
                            assert oracle[key] == report, (config, mode, model, key)
                        result = dict(config=config, mode=mode, model=model, fixture=shape,
                                      refs=refs, frames_exact=report["frames_exact"],
                                      encoded_sha256=report["fixture_sha256"],
                                      capture_sha256=report["capture_sha256"],
                                      trace_sha256=report["trace_sha256"], reserve=report["reserved"],
                                      sections=sections, decoder_subset_text=subset)
                        results.append(result)
                        print("R02BD_EXACT", config, mode, model, shape, refs,
                              result["frames_exact"], sections[".text"], subset, flush=True)
                if refs == 3 and config != "sanitized":
                    for model, runner in models.items():
                        for exe in exes.values():
                            ba.timed(runner, exe)
                        samples = {m: [] for m in MODES}
                        for i in range(REPEATS):
                            for m in MODES[i:] + MODES[:i]:
                                samples[m].append(ba.timed(runner, exes[m]))
                        for m, data in samples.items():
                            row = dict(mode=m, model=model, fixture=shape, refs=refs,
                                       repeats=REPEATS, samples=data,
                                       median_wall_ms=statistics.median(x["wall_ms"] for x in data),
                                       median_child_cpu_ms=statistics.median(x["child_cpu_ms"] for x in data))
                            timings.append(row)
                            print("R02BD_TIMING", json.dumps(row, sort_keys=True), flush=True)
        assert len(results) == 48 and sum(r["frames_exact"] for r in results) == 2880
        assert len(boundaries) == 8 and sum(r["advances"] for r in boundaries) == 21364608
        assert len(timings) == (16 if sh4 else 8)
        report = dict(arch=a.arch, actual_target_runtime_tested=False,
                      native_qnx_runtime_tested=False, results=results,
                      boundaries=boundaries, timings=timings)
        a.output.write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
        print("PASS R02BD: 2880 exact frames, allocation parity, 21364608 cursor advances", flush=True)


if __name__ == "__main__":
    main()
