"""Create/verify a local synthetic-fixture source bundle; never accepts media from a phone."""
import argparse
import hashlib
import json
from pathlib import Path

FRAMES, YUV, PACKED = 30, 800*480*3//2, 800*480*2
LIMIT = 8*1024*1024

def sha(b):
    return hashlib.sha256(b).hexdigest()

def fnv(data):
    h = 2166136261
    for x in data:
        h = ((h ^ x) * 16777619) & 0xffffffff
    return h

def create(stream, yuv, packed, out, name):
    data, y, p = [path.read_bytes() for path in (stream,yuv,packed)]
    if not 0 < len(data) <= LIMIT or len(y)!=FRAMES*YUV or len(p)!=FRAMES*PACKED:
        raise ValueError("unexpected fixture dimensions/frame lengths")
    out.mkdir()
    src = ["#include <stddef.h>\n#include <stdint.h>\n",
           "const uint8_t r02g_fixture[]={\n"]
    src += [",".join(map(str,data[i:i+24]))+",\n" for i in range(0,len(data),24)]
    src += ["};\nconst size_t r02g_fixture_len=sizeof(r02g_fixture);\n"]
    for label,raw,n in (("yuv",y,YUV),("packed",p,PACKED)):
        hashes=[fnv(raw[i*n:(i+1)*n]) for i in range(FRAMES)]
        src += [f"const uint32_t r02g_{label}_fnv[30]={{"+",".join(f"UINT32_C(0x{x:08x})" for x in hashes)+"};\n"]
    src += [f'const char r02g_fixture_name[]="{name}";\n']
    code="".join(src).encode()
    (out/"fixture.c").write_bytes(code)
    (out/"manifest.json").write_text(json.dumps({
        "schema":1,"fixture":name,"width":800,"height":480,"fps":30,"frames":30,
        "stream_bytes":len(data),"stream_sha256":sha(data),"reference_yuv_sha256":sha(y),
        "reference_packed_sha256":sha(p),"source_sha256":sha(code)
    },indent=2)+"\n")
    print(f"PASS: generated trusted {name} source bundle; {len(data)} compressed bytes")

def verify(out):
    m=json.loads((out/"manifest.json").read_text())
    if (m.get("schema"),m.get("width"),m.get("height"),m.get("fps"),m.get("frames"))!=(1,800,480,30,30):
        raise ValueError("unexpected fixture metadata")
    if m.get("fixture") not in ("motion","multislice") or not isinstance(m.get("stream_bytes"),int) or not 0<m["stream_bytes"]<=LIMIT:
        raise ValueError("unexpected fixture name/size")
    for field in ("stream_sha256","reference_yuv_sha256","reference_packed_sha256","source_sha256"):
        if not isinstance(m.get(field),str) or len(m[field])!=64 or any(x not in "0123456789abcdef" for x in m[field]):
            raise ValueError(f"invalid {field}")
    src=out/"fixture.c"
    if src.is_symlink() or not src.is_file() or sha(src.read_bytes())!=m["source_sha256"]:
        raise ValueError("fixture source SHA256 mismatch")
    print(f"PASS: fixture source matches LOCAL manifest ({m['fixture']}); not an authenticity signature")
    return m

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("create")
    for n in ("stream","yuv","packed","output"):c.add_argument(n,type=Path)
    c.add_argument("name",choices=("motion","multislice"))
    v=sub.add_parser("verify");v.add_argument("output",type=Path)
    a=p.parse_args()
    try:
        if a.cmd=="create":create(a.stream,a.yuv,a.packed,a.output,a.name)
        else:verify(a.output)
    except (OSError,ValueError,TypeError) as e:raise SystemExit(f"FAIL: {e}")
if __name__=="__main__":main()
