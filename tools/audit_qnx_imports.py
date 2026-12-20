#!/usr/bin/env python3
"""Read-only, section-header-independent ELF32/SH dynamic-contract audit.

Checks names, symbol kinds, COPY sizes and relocation forms, NOT calling
conventions or runtime compatibility. Never loads/executes either binary.
Only original unversioned SysV-hash QNX input is supported; fail closed
on version metadata and unfamiliar relocation forms. No firmware outputs.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path


class Elf:
    def __init__(self, path):
        self.data = Path(path).read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        b = self.data
        if len(b) < 52 or b[:7] != b'\x7fELF\x01\x01\x01':
            raise ValueError('expected ELF32 little-endian v1')
        h = struct.unpack_from('<HHIIIIIHHHHHH', b, 16)
        self.kind, machine, version, _, phoff, _, self.flags, ehsize, phentsize, phnum, *_ = h
        if machine != 42 or self.kind not in (2, 3) or version != 1 or ehsize != 52:
            raise ValueError('expected SuperH executable or shared object')
        if phentsize != 32 or not phnum or phoff + 32*phnum > len(b):
            raise ValueError('invalid program header table')
        self.loads = []
        dynamics = []
        self.interpreters = []
        for i in range(phnum):
            typ, off, va, _, fs, ms, pf, _ = struct.unpack_from('<8I', b, phoff+32*i)
            if typ in (1, 2, 3) and (fs > ms or off+fs > len(b) or va+ms > 2**32):
                raise ValueError('invalid segment bounds')
            if typ == 1:
                self.loads.append((off, va, fs, ms, pf))
            elif typ == 2:
                dynamics.append((off, va, fs))
            elif typ == 3:
                raw = b[off:off+fs]
                if not raw.endswith(b'\0') or b'\0' in raw[:-1]:
                    raise ValueError('invalid interpreter')
                self.interpreters.append(raw[:-1].decode('ascii'))
        if len(dynamics) != 1:
            raise ValueError('expected one PT_DYNAMIC')
        off, va, size = dynamics[0]
        if not size or size % 8 or self.offset(va, size) != off:
            raise ValueError('invalid dynamic segment')
        self.tags = {}
        for pos in range(off, off+size, 8):
            tag, v = struct.unpack_from('<II', b, pos)
            if tag == 0:
                break
            self.tags.setdefault(tag, []).append(v)
        else:
            raise ValueError('missing DT_NULL')
        strsz = self.one(10)
        so = self.offset(self.one(5), strsz)
        self.strings = b[so:so+strsz]
        if self.one(11) != 16:
            raise ValueError('unsupported dynamic symbol entry size')
        hashaddr = self.one(4)
        nbucket, count = struct.unpack_from('<II', b, self.offset(hashaddr, 8))
        if not nbucket or not count or count > len(b)//16 or nbucket > len(b)//4:
            raise ValueError('invalid SysV hash dimensions')
        hash_off=self.offset(hashaddr, (2+nbucket+count)*4)
        words=struct.unpack_from(f'<{nbucket+count}I',b,hash_off+8)
        if any(i>=count for i in words):
            raise ValueError('invalid SysV hash index')
        self.buckets=words[:nbucket]
        self.chains=words[nbucket:]
        symoff = self.offset(self.one(6), count*16)
        self.symbols = []
        for i in range(count):
            name, value, size, info, other, shndx = struct.unpack_from('<IIIBBH', b, symoff+16*i)
            self.symbols.append({'name': self.string(name), 'size': size, 'kind': info&15,
                                 'bind': info>>4, 'visibility': other&3, 'defined': shndx!=0})
        self.versions = any(t in self.tags for t in (0x6ffffff0, 0x6ffffffc, 0x6ffffffd, 0x6ffffffe, 0x6fffffff))
        self.needed = [self.string(i) for i in self.tags.get(1, [])]
        self.soname = self.string(self.one(14)) if 14 in self.tags else None

    def one(self, tag):
        if len(self.tags.get(tag, [])) != 1:
            raise ValueError(f'missing/duplicate dynamic tag {tag:#x}')
        return self.tags[tag][0]

    def offset(self, va, size):
        if size < 0 or va+size > 2**32:
            raise ValueError('invalid virtual range')
        candidates = {off+va-start for off,start,fs,_,_ in self.loads if start <= va and va+size <= start+fs}
        if len(candidates) != 1:
            raise ValueError('ambiguous or non-file-backed virtual range')
        return candidates.pop()

    def string(self, i):
        if i >= len(self.strings):
            raise ValueError('bad dynamic string offset')
        end = self.strings.find(b'\0', i)
        if end < 0:
            raise ValueError('unterminated dynamic string')
        return self.strings[i:end].decode('ascii')

    def lookup(self, name):
        # Follow the actual SysV dynamic-loader name lookup chain.
        h=0
        for c in name.encode('ascii'):
            h=(h<<4)+c
            high=h&0xf0000000
            if high:
                h^=high>>24
            h&=~high
        i=self.buckets[h%len(self.buckets)]
        seen=set()
        while i:
            if i in seen:
                raise ValueError('cycle in SysV hash chain')
            seen.add(i)
            sym=self.symbols[i]
            if sym['name']==name:
                yield sym
            i=self.chains[i]

    def relocations(self):
        tables=[]
        for addr, size, ent, width in ((7,8,9,12),(17,18,19,8)):
            if addr in self.tags or size in self.tags:
                if self.one(ent)!=width:
                    raise ValueError('unsupported relocation entry width')
                tables.append((self.one(addr),self.one(size),width))
        if any(t in self.tags for t in (23,2,20)):
            typ=self.one(20)
            if typ not in (7,17):
                raise ValueError('unsupported PLT relocation format')
            tables.append((self.one(23),self.one(2),12 if typ==7 else 8))
        ranges=[]
        for va, size, width in tables:
            if size%width:
                raise ValueError('misaligned relocation table')
            off=self.offset(va,size)
            if any(off<end and start<off+size for start,end in ranges):
                raise ValueError('overlapping relocation tables')
            ranges.append((off,off+size))
            for p in range(off,off+size,width):
                dest, info=struct.unpack_from('<II',self.data,p)
                idx,kind=info>>8,info&255
                if idx>=len(self.symbols):
                    raise ValueError('bad relocation symbol index')
                if kind!=0 and not any(start<=dest and dest+4<=start+ms for _,start,_,ms,_ in self.loads):
                    raise ValueError('relocation target outside PT_LOAD')
                yield idx,kind


def requirements(exe):
    if exe.kind!=2 or exe.interpreters!=['/usr/lib/ldqnx.so.2'] or exe.needed!=['libc.so.2']:
        raise ValueError('not the expected single-libc QNX executable')
    return symbol_requirements(exe)


def symbol_requirements(exe, *, shared=False):
    """Shared relocation inventory; strict executable envelope stays in requirements()."""
    if exe.versions or any(t in exe.tags for t in (15,29)):
        raise ValueError('unsupported symbol versions or runtime search path')
    req={}
    def add(i,copy=False):
        s=exe.symbols[i]
        if not s['name'] or s['bind'] not in (1,2):
            raise ValueError('unsupported external symbol binding')
        r=dict(s,copy=copy)
        if s['name'] in req and req[s['name']]!=r:
            raise ValueError('ambiguous external symbol')
        req[s['name']]=r
    for i,s in enumerate(exe.symbols):
        if not s['defined'] and s['name']:
            add(i)
    reloc_types=set()
    for i,kind in exe.relocations():
        reloc_types.add(kind)
        if kind==162: # R_SH_COPY: symbol is defined in exe but supplied by libc.
            if shared:
                raise ValueError('COPY relocation in shared-object contract')
            if not i or not exe.symbols[i]['defined'] or exe.symbols[i]['kind']!=1 or not exe.symbols[i]['size']:
                raise ValueError('invalid COPY relocation')
            add(i,copy=True)
        elif kind in (163,164) or (shared and kind==1): # GLOB_DAT/JMP_SLOT; shared DIR32
            if not i:
                raise ValueError('missing relocation symbol')
            if not exe.symbols[i]['defined']:
                add(i)
        elif kind in (0,165):
            if i:
                raise ValueError('unsupported symbol-bearing NONE/RELATIVE relocation')
        else:
            raise ValueError(f'unsupported SH relocation type {kind}')
    return req, sorted(reloc_types)


def compare(exe, provider):
    req, reloc_types = requirements(exe)
    if provider.kind!=3 or provider.soname!='libc.so.2' or provider.versions:
        raise ValueError('unsupported provider type, SONAME or symbol versions')
    results=[]
    for name,r in sorted(req.items()):
        candidates=[s for s in provider.lookup(name) if s['defined'] and s['bind'] in (1,2) and s['visibility'] in (0,3)]
        compatible=[s for s in candidates if s['kind']==r['kind'] or r['kind']==0]
        # COPY requires an exact object size, not just a name match.
        if r['copy']:
            compatible=[s for s in compatible if s['size']==r['size']]
        status='present' if compatible else ('missing' if not candidates else 'type_or_copy_size_mismatch')
        results.append({'name':name,'kind':r['kind'],'copy_bytes':r['size'] if r['copy'] else None,
                        'weak':r['bind']==2,'status':status,
                        'provider_sizes':sorted({s['size'] for s in candidates}) if r['copy'] else None})
    return {'executable_sha256':exe.sha256,'provider_sha256':provider.sha256,'provider_soname':provider.soname,
            'provider_flags':hex(provider.flags),'relocation_types':reloc_types,'requirements':results,
            'all_symbols_matched':all(r['status']=='present' for r in results),
            'runtime_compatibility_verified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('executable',type=Path);p.add_argument('libc',type=Path,nargs='?');a=p.parse_args()
    try:
        exe=Elf(a.executable)
        if a.libc:
            report=compare(exe,Elf(a.libc))
        else:
            req,types=requirements(exe)
            report={'executable_sha256':exe.sha256,'relocation_types':types,'requirements':req,
                    'provider_checked':False,'runtime_compatibility_verified':False}
        print(json.dumps(report,indent=2,sort_keys=True))
        return 0 if report.get('all_symbols_matched',True) else 1
    except (OSError,ValueError,struct.error) as exc:
        p.exit(2,f'FAIL: {exc}\n')


if __name__=='__main__':
    raise SystemExit(main())
