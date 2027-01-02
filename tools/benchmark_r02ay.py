#!/usr/bin/env python3
"""Compare synthetic band-render+RAM-copy profiles on host or Linux SH4 QEMU.

All timing is subprocess host wall / child CPU time, not simulated cycles
or real head-unit FPS. The 32-bit workload never runs a QNX binary.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import statistics
import struct
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
BANDS=(2,16,64)
PROFILES=("scalar","stack","const")
REPEATS=24
TRIALS=3


def run(cmd,**kw):
    return subprocess.run(cmd,cwd=ROOT,check=True,timeout=120,**kw)


def compile_case(cc,arch,profile,band,folder):
    flags=["-O2","-std=c99","-Wall","-Wextra","-Werror","-fstack-usage"]
    if arch=="sh4":
        flags+=["-m4","-ml","-Wa,--isa=sh4","-mdiv=call-div1","-ffreestanding",
                "-fno-builtin","-fno-pie","-fno-stack-protector"]
    if profile!="scalar": flags+=["-DMID_BAND_FAST"]
    if profile=="const": flags+=["-DMID_FAST_CONST_TABLES"]
    flags += [f"-DR02AY_BAND={band}",f"-DR02AY_REPEATS={REPEATS}"]
    if arch=="host": flags+=["-DR02E_HOST"]
    io="io_sh4" if arch=="sh4" else "io_host"
    sources=["src/mid_frame.c","src/mid_frame_fast.c","src/mid_validate.c",
             "src/mid_bands.c","tests/r02ay_render.c",f"tests/sh4/decoder/{io}.c"]
    if arch=="sh4": sources+=["tests/sh4/start.S","tests/sh4/decoder/write.S"]
    folder.mkdir()
    objects=[]
    for idx,s in enumerate(sources):
        obj=folder/f"{idx}.o"
        run([cc,*flags,"-c",s,"-o",str(obj)])
        objects.append(str(obj))
    # The scalar build intentionally leaves the unused fast converter in
    # the ELF. Compare only stack vs const object/stack figures.
    link=["-m4","-ml","-nostdlib","-static","-no-pie","-Wl,-e,_start"] if arch=="sh4" else []
    exe=folder/"render"
    run([cc,*link,*objects,"-lgcc","-o",str(exe)])
    if arch=="sh4":
        hdr=run(["readelf","-h",str(exe)],capture_output=True,text=True).stdout
        import re
        if not all(re.search(expr,hdr,re.M) for expr in (
            r"Class:.*ELF32",r"Data:.*little endian",r"Machine:.*(SuperH|Renesas)",
            r"Flags:.*0x9, sh4\s*$")):
            raise ValueError("not strict base SH4")
        if "INTERP" in run(["readelf","-l",str(exe)],capture_output=True,text=True).stdout:
            raise ValueError("unexpected SH4 interpreter")
    stacks=(folder/"1.su").read_text().splitlines()
    matches=[x for x in stacks if "mid_yuv420_to_argb1555_fast" in x]
    if len(matches)!=1: raise ValueError("missing converter stack report")
    parts=matches[0].split("\t")
    if len(parts)!=3: raise ValueError("invalid stack report")
    # GCC's SH4 report may classify bounded dynamic stack; retain qualifier.
    static_stack=int(parts[1])
    return exe,{"converter_stack_bytes":static_stack,"stack_qualifier":parts[2],
                 "converter_object_bytes":(folder/"1.o").stat().st_size,
                 "executable_file_bytes":exe.stat().st_size}


def cpu_time():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime


def measure(exe,arch,cpu,qemu,band):
    argv=[str(exe)] if arch=="host" else [qemu,"-cpu",cpu,str(exe)]
    start_cpu=cpu_time();start=time.perf_counter_ns()
    result=run(argv,capture_output=True)
    wall=time.perf_counter_ns()-start
    child=round((cpu_time()-start_cpu)*1e9)
    if len(result.stdout)!=24: raise ValueError("unexpected render record length")
    magic,b,repeat,a,c,sz=struct.unpack("<6I",result.stdout)
    if (magic,b,repeat,sz)!=(0x59413052,band,REPEATS,band*1600):
        raise ValueError("wrong render record")
    return (a,c),{"wall_ns":wall,"host_child_cpu_ns":child}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("arch",choices=("host","sh4"))
    p.add_argument("report",type=Path)
    args=p.parse_args()
    arch=args.arch
    cc=os.environ.get("CC","cc") if arch=="host" else os.environ.get("SH4_CC","sh4-linux-gnu-gcc")
    qemu=os.environ.get("SH4_QEMU","qemu-sh4")
    cpus=("host",) if arch=="host" else ("sh7750r","sh7785")
    results=[];oracle=None
    with tempfile.TemporaryDirectory(prefix="r02ay-") as d:
        root=Path(d)
        builds={(b,p):compile_case(cc,arch,p,b,root/f"{b}-{p}")
                for b in BANDS for p in PROFILES}
        for cpu in cpus:
            for band in BANDS:
                rows={p:[] for p in PROFILES}
                # Warm up then alternate execution direction; no speed threshold.
                for profile in PROFILES:
                    value,_=measure(builds[band,profile][0],arch,cpu,qemu,band)
                    if oracle is None: oracle=value
                    if value!=oracle: raise ValueError("scalar/profile/CPU digest mismatch")
                for trial in range(TRIALS):
                    order=PROFILES if trial%2==0 else tuple(reversed(PROFILES))
                    for profile in order:
                        value,t=measure(builds[band,profile][0],arch,cpu,qemu,band)
                        if value!=oracle: raise ValueError("render digest mismatch")
                        rows[profile].append(t)
                for profile,trials in rows.items():
                    results.append(dict(cpu=cpu,band_rows=band,scratch_bytes=band*1600,
                        profile=profile,frames_per_run=REPEATS*2,
                        **builds[band,profile][1],trials=trials,
                        median_wall_ns=int(statistics.median(t["wall_ns"] for t in trials)),
                        median_host_child_cpu_ns=int(statistics.median(t["host_child_cpu_ns"] for t in trials))))
    report=dict(scope="synthetic renderer + RAM copy, subprocess timing; not actual FPS",
                arch=arch,compiler=run([cc,"--version"],capture_output=True,text=True).stdout.splitlines()[0],
                emulation=run([qemu,"--version"],capture_output=True,text=True).stdout.splitlines()[0] if arch=="sh4" else None,
                cpu_model_emulation_not_cycle_accurate=arch=="sh4",actual_target_runtime_tested=False,
                oracle_digest=list(oracle),results=results)
    args.report.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("R02AY_RESULT "+json.dumps(report,sort_keys=True))

if __name__=="__main__":main()
