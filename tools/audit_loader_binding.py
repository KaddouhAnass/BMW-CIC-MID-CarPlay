#!/usr/bin/env python3
"""Offline R02AI: compare reference ELF placement and inspect binding records.

No device/process access, no binary execution, no mutation, no assertion that
an input record is genuine. A consistent record is necessary, not sufficient,
for independently reviewed spare-bench evidence.
"""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

REF = {
    'gf': dict(sha='6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b',
               variant='d963af0f80995cded6a050275b9df06bd1e0f77c56f26bbe177bf7b37a10294a',
               helper=0x16ebc, data=0x19048, got=0x19370, span=0x19564),
    'libc': dict(sha='3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e',
                 variant='37cd08bc4322996713f71204eb4fa031bc55fcebf06aa45a94625700b72519f5',
                 helper=0x5f17c, data=0x65f58, got=0x66c80, span=0x67c20),
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def compare_placement(a, b):
    """Only PT_LOAD p_paddr is excluded from comparison; never edit inputs."""
    require(len(a) == len(b) and len(a) >= 52, 'ELF length mismatch')
    require(a[:52] == b[:52] and a[:7] == b'\x7fELF\x01\x01\x01',
            'not matching ELF32 little-endian headers')
    etype, machine, version, _, poff, _, flags, ehsize, entsize, count, *_ = struct.unpack_from('<HHIIIIIHHHHHH', a, 16)
    require((etype, machine, version, flags, ehsize, entsize) == (3, 42, 1, 9, 52, 32)
            and count and 52 <= poff <= len(a) - count * 32, 'unexpected ELF envelope')
    ignored = set()
    placements = []
    for i in range(count):
        pos = poff + i * 32
        x, y = struct.unpack_from('<8I', a, pos), struct.unpack_from('<8I', b, pos)
        if x[0] != 1:
            require(x == y, 'non-PT_LOAD header mismatch')
            continue
        require(x[:3] == y[:3] and x[4:] == y[4:], 'PT_LOAD logical mapping mismatch')
        require(x[4] <= x[5] and x[1]+x[4] <= len(a)
                and x[2]+x[5] <= 2**32, 'invalid PT_LOAD range')
        ignored.update(range(pos+12, pos+16))
        placements.append(dict(index=i, reference_p_paddr=hex(x[3]), variant_p_paddr=hex(y[3])))
    require(placements, 'no PT_LOAD')
    differences = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    require(all(i in ignored for i in differences), 'bytes differ outside PT_LOAD p_paddr')
    return dict(reference_sha256=digest(a), variant_sha256=digest(b),
                length=len(a), differing_bytes=len(differences),
                physical_address_only=True, load_headers=placements,
                exact_file_identity=(a == b))

def address(value):
    require(type(value) is str and re.fullmatch(r'0x[0-9a-fA-F]{1,8}', value) is not None,
            'address must be a 32-bit hexadecimal string')
    n=int(value,16)
    require(n != 0 and n % 4 == 0, 'unusable address')
    return n

def record_check(record):
    require(type(record) is dict and set(record) == {
        'schema','source','reviewed_artifact_sha256','providers','observed'
    }, 'invalid record keys')
    require(record['schema'] == 'cic-mid-fpscr-binding-v1' and
            record['source'] == 'isolated_spare_observation', 'wrong record scope')
    sha=record['reviewed_artifact_sha256']
    require(type(sha) is str and re.fullmatch(r'[0-9a-f]{64}',sha) is not None,
            'missing reviewed artifact digest')
    providers=record['providers']
    require(type(providers) is dict and set(providers) == set(REF), 'exact two providers required')
    bases={}
    for role,s in REF.items():
        p=providers[role]
        require(type(p) is dict and set(p)=={'file_sha256','load_bias'}, 'invalid provider record')
        require(p['file_sha256']==s['sha'], 'private reference mismatch')
        b=address(p['load_bias'])
        require(b + s['span'] <= 2**32, 'overflowing provider mapping')
        bases[role]=b
    a,b=bases['gf'],bases['libc']
    require(a+REF['gf']['span']<=b or b+REF['libc']['span']<=a, 'overlapping providers')
    o=record['observed']
    require(type(o) is dict and set(o)=={
        'global_helper','global_data','client_startup_helper','gf_got_address',
        'gf_got_target','libc_got_address','libc_got_target'
    }, 'incomplete or unexpected observations')
    v={k:address(n) for k,n in o.items()}
    helper={bases[k]+s['helper']:k for k,s in REF.items()}
    data={bases[k]+s['data']:k for k,s in REF.items()}
    for k,s in REF.items():
        require(v[k+'_got_address']==bases[k]+s['got'], 'incorrect observed GOT address')
    require(v['global_helper'] in helper and v['client_startup_helper'] in helper,
            'unrecognized helper binding')
    require(all(v[k] in data for k in ('global_data','gf_got_target','libc_got_target')),
            'unrecognized data binding')
    consistent=(v['global_helper']==v['client_startup_helper'] and
                v['global_data']==v['gf_got_target']==v['libc_got_target'])
    return dict(record_internally_consistent=consistent,
                global_helper_provider=helper[v['global_helper']],
                client_startup_helper_provider=helper[v['client_startup_helper']],
                global_data_provider=data[v['global_data']],
                gf_got_data_provider=data[v['gf_got_target']],
                libc_got_data_provider=data[v['libc_got_target']],
                observation_authenticity_verified=False,
                runtime_behavior_verified=False,
                strict_graphics_audit_overridden=False, safe_to_deploy=False)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='command',required=True)
    p=sub.add_parser('placement')
    for n in ('gf_ref','gf_variant','libc_ref','libc_variant'):
        p.add_argument(n,type=Path)
    p=sub.add_parser('record')
    p.add_argument('json',type=Path)
    args=ap.parse_args()
    try:
        if args.command=='placement':
            result={}
            for role in REF:
                a=getattr(args,role+'_ref').read_bytes()
                b=getattr(args,role+'_variant').read_bytes()
                require(digest(a)==REF[role]['sha'] and digest(b)==REF[role]['variant'],
                        'unrecognized private inputs')
                result[role]=compare_placement(a,b)
            result['runtime_symbol_selection_verified']=False
        else:
            result=record_check(json.loads(args.json.read_text()))
        print(json.dumps(result,indent=2))
        return 0 if result.get('record_internally_consistent',True) else 1
    except (ValueError,OSError,struct.error,TypeError) as e:
        ap.exit(2,'Rejected: '+str(e)+'\n')

if __name__=='__main__':
    raise SystemExit(main())
