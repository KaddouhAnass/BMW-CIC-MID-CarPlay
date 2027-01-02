#!/usr/bin/env python3
"""Evaluate an opt-in portable bit-reader candidate; no native runtime claims."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess
import tempfile

import benchmark_r02az as az
import benchmark_r02ba as ba

CANDIDATES = ("baseline", "inline")
REPEATS = 5
# 38 lengths, four address prefixes, two byte patterns, all bit positions
# from 0 to 8 past the end, and all 41 flush lengths.
LENGTHS = list(range(33)) + [63,64,65,127,128]
STATES = 8 * sum(8*n+9 for n in LENGTHS)
ADVANCES = STATES * 41


def boundary_test(build, decoder, candidate, sh4, models):
    cc, flags, link, common, d = build
    obj = d/"bitstream.o"
    exe = d/"bitstream"
    defs = ["-DR02BB_INLINE_BITS"] if candidate == "inline" else []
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
        print("R02BB_BOUNDARY",candidate,model,"states",STATES,"advances",ADVANCES,flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("arch", choices=("host", "sh4"))
    p.add_argument("output", type=Path)
    a = p.parse_args()
    sh4 = a.arch == "sh4"
    with tempfile.TemporaryDirectory(prefix="r02bb-") as temp:
        w = Path(temp)
        az.run(["python3","tools/prepare_h264bsd.py",a.upstream.resolve(),w/"baseline"])
        az.run(["python3","tools/prepare_r02bb.py",a.upstream.resolve(),w/"candidate"])
        decoders = {"baseline":w/"baseline/src","inline":w/"candidate/src"}
        names = sorted(f.name for f in decoders["baseline"].glob("*.c"))
        assert names == sorted(f.name for f in decoders["inline"].glob("*.c"))
        modified = sorted(p.name for p in decoders["baseline"].iterdir()
                          if p.read_bytes() != (decoders["inline"]/p.name).read_bytes())
        assert modified == ["h264bsd_stream.c","h264bsd_stream.h"]
        fixtures = [az.fixture(w,name,refs) for name in ("motion","multislice") for refs in (1,2,3)]
        results, timings, boundaries = [], [], []
        oracle = {}
        models = ba.runner_models(sh4)
        configs = ["strict-sh4"] if sh4 else ["optimized","sanitized"]
        for config in configs:
            builds = {}
            for candidate in CANDIDATES:
                dec = decoders[candidate]
                defs = ["-DR02BB_INLINE_BITS"] if candidate=="inline" else []
                builds[candidate] = az.build(w,dec,names,config,
                    build_label=config+"-"+candidate,decoder_flags=defs)
                boundary_test(builds[candidate],dec,candidate,sh4,models)
                boundaries.extend(dict(config=config,candidate=candidate,model=model,
                                       states=STATES,advances=ADVANCES) for model in models)
            ptr = 4 if sh4 else az.struct.calcsize("P")
            for source,yuv,meta in fixtures:
                shape,refs=meta["fixture"],meta["sps_max_num_ref_frames"]
                exes={}
                for candidate,build in builds.items():
                    exe=build[-1]/"decode"
                    ba.compile_fixture(build,source,exe,sh4)
                    exes[candidate]=exe
                    sections=ba.text_size(exe)
                    for model,runner in models.items():
                        capture=build[-1]/"capture"
                        with capture.open("wb") as out:
                            az.run([*runner,exe],stdout=out,timeout=180)
                        report=az.check(capture,yuv,names,meta,ptr,decoders[candidate])
                        key=(shape,refs)
                        if key not in oracle:
                            assert candidate=="baseline"
                            oracle[key]=report
                        else:
                            assert oracle[key]==report,(config,candidate,model,key)
                        result=dict(config=config,candidate=candidate,model=model,fixture=shape,
                                    refs=refs,frames_exact=report["frames_exact"],
                                    encoded_sha256=report["fixture_sha256"],
                                    capture_sha256=report["capture_sha256"],
                                    trace_sha256=report["trace_sha256"],
                                    reserve=report["reserved"],sections=sections)
                        results.append(result)
                        print("R02BB_EXACT",config,candidate,model,shape,refs,
                              "frames",result["frames_exact"],"text",sections[".text"],
                              "reserve",result["reserve"],flush=True)
                if refs==3 and config!="sanitized":
                    for model,runner in models.items():
                        for exe in exes.values():
                            ba.timed(runner,exe)
                        samples={c:[] for c in CANDIDATES}
                        for i in range(REPEATS):
                            order=CANDIDATES if i%2==0 else CANDIDATES[::-1]
                            for c in order:
                                samples[c].append(ba.timed(runner,exes[c]))
                        for c,data in samples.items():
                            row=dict(candidate=c,model=model,fixture=shape,refs=refs,
                                     repeats=REPEATS,samples=data,
                                     median_wall_ms=statistics.median(x["wall_ms"] for x in data),
                                     median_child_cpu_ms=statistics.median(x["child_cpu_ms"] for x in data))
                            timings.append(row)
                            print("R02BB_TIMING",json.dumps(row,sort_keys=True),flush=True)
        assert len(results)==24 and sum(r["frames_exact"] for r in results)==1440
        assert len(boundaries)==4
        assert len(timings)==(8 if sh4 else 4)
        report=dict(arch=a.arch,actual_target_runtime_tested=False,native_qnx_compiler_tested=False,
                    modified=modified,results=results,boundaries=boundaries,timings=timings)
        a.output.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        print("PASS R02BB: 1440 exact frames; allocation parity; independent reader boundary checks",flush=True)


if __name__=="__main__":
    main()
