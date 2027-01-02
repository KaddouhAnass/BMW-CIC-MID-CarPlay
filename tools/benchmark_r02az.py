#!/usr/bin/env python3
"""Offline generated H.264 allocation experiment, not a target RAM measurement."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CAP = 5242880
BASE = 2361056
FRAME = 800 * 480 * 3 // 2
SIZES = [65568, 65632, 25600, 798752, 829472, 576032]
ENV = dict(os.environ, LC_ALL="C", ASAN_OPTIONS="detect_leaks=0")


def run(args, **kw):
    return subprocess.run([str(x) for x in args], cwd=ROOT, env=ENV,
                          check=True, **kw)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixture(w, name, refs):
    stem = w / f"{name}-{refs}"
    h264, yuv, source, meta = [stem.with_suffix(s) for s in (".h264", ".yuv", ".c", ".json")]
    extra = ["-g", "30", "-crf", "23"] if name == "motion" else ["-g", "12", "-slices", "4", "-crf", "28"]
    run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
         "testsrc2=size=800x480:rate=30", "-frames:v", "30", "-an",
         "-c:v", "libx264", "-threads", "1", "-profile:v", "baseline",
         "-bf", "0", "-refs", refs, "-pix_fmt", "yuv420p", "-colorspace", "smpte170m",
         "-color_range", "tv", "-color_primaries", "smpte170m", "-color_trc", "smpte170m",
         *extra, "-f", "h264", h264])
    sps = run(["ffmpeg", "-nostdin", "-v", "info", "-i", h264, "-c:v", "copy",
               "-bsf:v", "trace_headers", "-f", "null", "-"], capture_output=True,
              text=True).stderr
    signalled = re.findall(r"\bmax_num_ref_frames\s+\S+\s*=\s*(\d+)", sps)
    assert signalled and {int(x) for x in signalled} == {refs}, signalled
    run(["ffmpeg", "-nostdin", "-v", "error", "-i", h264, "-pix_fmt", "yuv420p",
         "-f", "rawvideo", yuv])
    assert yuv.stat().st_size == FRAME * 30
    run(["python3", "tests/r02ar_fixture.py", h264, source, meta])
    return source, yuv, dict(json.loads(meta.read_text()), sps_max_num_ref_frames=refs,
                             fixture=name, yuv_sha256=digest(yuv.read_bytes()))


def elf(path, executable=False):
    header = run(["readelf", "-h", path], capture_output=True, text=True).stdout
    for p in (r"Class:.*ELF32", r"Data:.*little endian", r"Machine:.*(?:SuperH|Renesas)",
              r"Flags:.*0x9, sh4\s*$"):
        assert re.search(p, header, re.M), (path, p)
    if executable:
        assert "INTERP" not in run(["readelf", "-l", path], capture_output=True, text=True).stdout


def build(w, decoder, names, variant, *, build_label=None, decoder_flags=(), link_flags=()):
    sh4 = variant == "strict-sh4"
    cc = os.environ.get("SH4_CC" if sh4 else "CC", "sh4-linux-gnu-gcc" if sh4 else "cc")
    if sh4:
        flags = "-O2 -m4 -ml -Wa,--isa=sh4 -mdiv=call-div1 -ffreestanding -fno-builtin -fno-pie -fno-stack-protector".split()
        link = "-m4 -ml -nostdlib -static -no-pie -Wl,-e,_start".split()
    elif variant == "sanitized":
        flags = "-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie".split()
        link = ["-fsanitize=address,undefined", "-no-pie"]
    else:
        flags, link = ["-O2"], []
    d = w / (build_label or variant)
    d.mkdir()
    common = []
    for i, name in enumerate(names, 1):
        obj = d / (name + ".o")
        run([cc, *flags, *decoder_flags, "-std=c99", "-I", decoder, "-include", ROOT/"tests/r02az_alloc.h",
             f"-DR02AZ_SITE={i}", "-c", decoder/name, "-o", obj])
        if sh4:
            elf(obj)
        common.append(obj)
    io = "io_sh4.c" if sh4 else "io_host.c"
    for src in ["src/mid_stream.c", "src/mid_nal_stream.c", "tests/r02az_decode_trace.c",
                "tests/sh4/decoder/arena.c", "tests/sh4/decoder/" + io]:
        obj = d / (Path(src).name + ".o")
        run([cc, *flags, "-std=c99", "-Wall", "-Wextra", "-Werror",
             "-DR02E_ARENA_SIZE=5242880", *([] if sh4 else ["-DR02E_HOST"]),
             "-I", decoder, "-c", src, "-o", obj])
        if sh4:
            elf(obj)
        common.append(obj)
    if sh4:
        for src in ("tests/sh4/start.S", "tests/sh4/decoder/write.S"):
            obj = d / (Path(src).name + ".o")
            run([cc, "-m4", "-ml", "-Wa,--isa=sh4", "-fno-pie", "-c", src, "-o", obj])
            elf(obj)
            common.append(obj)
    return cc, flags, [*link, *link_flags], common, d


def check(capture, yuv, names, meta, ptr, decoder):
    refs = meta["sps_max_num_ref_frames"]
    sha = hashlib.sha256()
    with capture.open("rb") as f:
        for session in range(2):
            with yuv.open("rb") as ref:
                for frame in range(30):
                    actual = f.read(FRAME)
                    expected = ref.read(FRAME)
                    assert len(actual) == FRAME and actual == expected, (session, frame)
                    sha.update(actual)
                assert not ref.read(1)
        trace = f.read()
    assert len(trace) >= 40
    magic, version, frames, sessions, pointer, cap, count, total, base, width = struct.unpack_from("<10I", trace)
    assert (magic, version, frames, sessions, pointer, cap, base, width) == (
        0x5a413052, 1, 60, 2, ptr, CAP, BASE, 10)
    assert 0 < count <= 256 and len(trace) == (1 + count) * 40
    active, extents, peak_groups, markers, picture_counts = {}, [], [], [], []
    live = peak = reserve = ids = pictures = 0
    lines = [0] + [len((decoder/n).read_bytes().splitlines()) for n in names]
    for op, ident, site, line, n, reported_live, reported_peak, reported_reserve, reported_blocks, reported_allocs in struct.iter_unpack("<10I", trace[40:]):
        if op == 1:
            ids += 1
            assert ident == ids and ident not in active and n > 0
            assert (site == 0 and ident <= 6 and n == SIZES[ident-1]) or (
                0 < site <= len(names) and 0 < line <= lines[site])
            aligned = (n + 15) & ~15
            for index, (capacity, owner) in enumerate(extents):
                if owner is None and capacity >= aligned:
                    break
            else:
                index = len(extents)
                extents.append((aligned, None))
                reserve += aligned
            extents[index] = (extents[index][0], ident)
            filename = names[site-1] if site else "persistent-model"
            active[ident] = (filename, line, n, index)
            if filename == "h264bsd_dpb.c" and line == 1026:
                assert n == FRAME + 47
                pictures += 1
            live += n
            if live > peak:
                peak = live
                grouped = collections.Counter((a,b,c) for a,b,c,_ in active.values())
                peak_groups = [dict(file=a,line=b,size=c,count=k,bytes=c*k)
                               for (a,b,c),k in sorted(grouped.items())]
        elif op == 2:
            assert ident in active and active[ident][2] == n
            _, _, _, index = active.pop(ident)
            assert extents[index][1] == ident
            extents[index] = (extents[index][0], None)
            live -= n
        elif op == 3:
            assert ident == len(markers)+1 and (site,line,n)==(0,0,0)
            assert set(active)==set(range(1,7)) and live==BASE
            markers.append(reserve)
            picture_counts.append(pictures)
            pictures = 0
        else:
            raise AssertionError("unknown event")
        assert (live, peak, reserve, len(active), ids) == (
            reported_live, reported_peak, reported_reserve, reported_blocks, reported_allocs)
        assert 0 <= live <= reserve <= CAP
    assert not active and live == 0 and len(markers)==2 and ids == total
    assert picture_counts == [refs+1]*2
    assert sum(g["bytes"] for g in peak_groups)==peak
    return dict(meta, pointer_size=ptr, frames_exact=60, sessions=2, events=count,
                allocations=ids, peak_live=peak, reserved=reserve, headroom=CAP-reserve,
                session_end_reserved=markers, dpb_picture_allocations=picture_counts,
                peak_groups=peak_groups, capture_sha256=sha.hexdigest(),
                trace_sha256=digest(trace), final_live=live)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("arch", choices=["host", "sh4"])
    p.add_argument("output", type=Path)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="r02az-") as tmp:
        w = Path(tmp)
        run(["python3", "tools/prepare_h264bsd.py", a.upstream.resolve(), w/"verified"])
        decoder = w/"verified/src"
        names = sorted(f.name for f in decoder.glob("*.c"))
        fixtures = [fixture(w, name, r) for name in ("motion", "multislice") for r in (1,2,3)]
        results = []
        for variant in ["optimized", "sanitized"] if a.arch == "host" else ["strict-sh4"]:
            cc, flags, link, common, d = build(w, decoder, names, variant)
            ptr = 4 if a.arch == "sh4" else struct.calcsize("P")
            for source, yuv, meta in fixtures:
                obj, exe = d/"fixture.o", d/"decode"
                run([cc, *flags, "-std=c99", "-c", source, "-o", obj])
                run([cc, *link, *common, obj, "-lgcc", "-o", exe])
                if a.arch == "sh4":
                    elf(obj)
                    elf(exe, True)
                runners = [[],] if a.arch == "host" else [
                    [os.environ.get("SH4_QEMU","qemu-sh4"), "-cpu", cpu] for cpu in ("sh7750r", "sh7785")]
                for runner in runners:
                    with (d/"capture").open("wb") as out:
                        run([*runner, exe], stdout=out, timeout=180)
                    report = check(d/"capture", yuv, names, meta, ptr, decoder)
                    print("R02AZ_RESULT", variant, runner, meta["fixture"],
                          meta["sps_max_num_ref_frames"], "peak", report["peak_live"],
                          "reserve", report["reserved"], "headroom", report["headroom"],
                          "frames", report["frames_exact"], flush=True)
                    results.append(report)
        assert len(results)==12
        if a.arch == "sh4":
            assert results[::2]==results[1::2]
            results = results[::2] + results[1::2]
        assert results[:6]==results[6:]
        for start in (0,3):
            group = results[start:start+3]
            assert all(group[i]["peak_live"] < group[i+1]["peak_live"] for i in (0,1))
            assert all(group[i]["reserved"] < group[i+1]["reserved"] for i in (0,1))
            assert group[2]["peak_live"]-group[0]["peak_live"] >= 2*(FRAME+47)
        report = dict(architecture=a.arch, actual_target_runtime_tested=False,
                      arena_capacity=CAP, persistent_model_bytes=BASE,
                      variants=["optimized","sanitized"] if a.arch=="host" else ["sh7750r","sh7785"],
                      results=results[:6])
        a.output.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
        print("PASS R02AZ: 720 exact frames; independent allocation replay; matching variants")


if __name__ == "__main__":
    main()
