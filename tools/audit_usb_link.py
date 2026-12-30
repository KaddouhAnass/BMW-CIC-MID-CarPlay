#!/usr/bin/env python3
"""R02AL compile-only native USB link audit against exact MID providers.

This program only reads local ELF files. It does not execute a QNX ELF,
connect to USB, mutate the target, or establish runtime ABI compatibility.
"""
import argparse
import json
import struct
from pathlib import Path

from audit_qnx_imports import Elf, symbol_requirements

EXPECTED = {
    'libusbdi.so.2': 'f448d913601e97cb70f18cf99ac7e98282bd36f8fd459b5984bf69dbff81a103',
    'libc.so.2': '3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e',
}
USB_NAMES = ('usbd_connect','usbd_disconnect','usbd_topology','usbd_hcd_info','usbd_hcd_ext_info','usbd_topology_ext')
LAYOUT_FIELDS = (
    'sizeof_pointer','sizeof_connect','connect_path','connect_vusb',
    'connect_vusbd','connect_flags','sizeof_topology','topology_ports',
    'sizeof_port_attachment','port_upstream_devno','port_upstream_port',
    'port_upstream_port_speed','sizeof_hcd_info','hcd_controller',
    'hcd_capabilities','hcd_ndev','hcd_vhcd',
)
MARKER = struct.pack('<III',0x5542534c,0x52414c31,len(LAYOUT_FIELDS))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_layout(layout):
    require(set(layout)==set(LAYOUT_FIELDS) and layout['sizeof_pointer']==4,
            'unexpected compiler-layout envelope')
    fields = (
        ('sizeof_connect',('connect_path','connect_vusb','connect_vusbd','connect_flags'),(4,2,2,4)),
        ('sizeof_topology',('topology_ports',),(layout['sizeof_port_attachment'],)),
        ('sizeof_port_attachment',('port_upstream_devno','port_upstream_port','port_upstream_port_speed'),(1,1,1)),
        ('sizeof_hcd_info',('hcd_controller','hcd_capabilities','hcd_ndev','hcd_vhcd'),(8,4,1,2)),
    )
    for size, offsets, widths in fields:
        n=layout[size]
        require(type(n) is int and 0<n<=65536,'invalid compiler-layout size')
        for off,width in zip(offsets,widths):
            require(type(layout[off]) is int and 0<=layout[off]<=n-width,'field beyond compiler layout')
    return layout


def extract_layout(exe):
    hits=set()
    count=12+4*len(LAYOUT_FIELDS)
    for off,_,filesize,_,_ in exe.loads:
        end=off+filesize
        pos=off
        while True:
            pos=exe.data.find(MARKER,pos,end)
            if pos<0:break
            if pos+count<=end and pos%4==0:
                hits.add(pos)
            pos+=1
    require(len(hits)==1,'missing or ambiguous file-backed compiler layout marker')
    vals=struct.unpack_from('<'+'I'*len(LAYOUT_FIELDS),exe.data,hits.pop()+12)
    return validate_layout(dict(zip(LAYOUT_FIELDS,vals)))


def resolve(need, candidates):
    suitable=[(n,s) for n,s in candidates if need['kind'] in (0,s['kind'])
              and (not need['copy'] or s['size']==need['size'])]
    return suitable[0] if len(candidates)==len(suitable)==1 else None


def audit(exe, providers):
    require(exe.kind==2 and exe.flags==9 and exe.interpreters==['/usr/lib/ldqnx.so.2']
            and len(exe.needed)==2 and set(exe.needed)==set(EXPECTED),
            'not expected strict SH4 dual-library QNX executable')
    supplied={}
    for p in providers:
        require(p.kind==3 and p.flags==9 and not p.versions
                and not any(t in p.tags for t in (15,29))
                and p.soname not in supplied and EXPECTED.get(p.soname)==p.sha256,
                'unexpected reference provider')
        supplied[p.soname]=p
    require(set(supplied)==set(EXPECTED),'both exact MID providers required')
    req,relocs=symbol_requirements(exe)
    require(set(n for n in req if n.startswith('usbd_'))==set(USB_NAMES),
            'unexpected USB import set')
    live={n:sorted({kind for i,kind in exe.relocations()
                   if exe.symbols[i]['name']==n and kind==164}) for n in USB_NAMES}
    require(all(live.values()),'missing live USB JMP_SLOT relocation')
    rows=[]
    for n,r in sorted(req.items()):
        candidates=[(soname,s) for soname in exe.needed for s in supplied[soname].lookup(n)
                    if s['defined'] and s['bind'] in (1,2) and s['visibility'] in (0,3)]
        match=resolve(r,candidates)
        status='present' if match else 'unmatched_or_ambiguous'
        if n in USB_NAMES and (not match or match[0]!='libusbdi.so.2' or match[1]['kind']!=2):
            status='incorrect_usb_provider'
        rows.append({'name':n,'kind':r['kind'],'copy_bytes':r['size'] if r['copy'] else None,
                     'status':status,'providers':[p for p,_ in candidates]})
    return {'client_sha256':exe.sha256,'elf_flags':hex(exe.flags),'needed':exe.needed,
            'reference_sha256':{n:p.sha256 for n,p in supplied.items()},
            'relocation_types':relocs,'usb_relocations':live,'compiler_layout':extract_layout(exe),
            'requirements':rows,'all_unique_symbols_matched':all(r['status']=='present' for r in rows),
            'runtime_compatibility_verified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('client',type=Path)
    p.add_argument('usb_reference',type=Path)
    p.add_argument('libc_reference',type=Path)
    a=p.parse_args()
    try:
        report=audit(Elf(a.client),[Elf(a.usb_reference),Elf(a.libc_reference)])
    except (ValueError,OSError,struct.error) as e:
        p.exit(2,f'USB link audit rejected: {e}\n')
    print(json.dumps(report,indent=2,sort_keys=True))
    return 0 if report['all_unique_symbols_matched'] else 1


if __name__=='__main__':
    raise SystemExit(main())
