#!/usr/bin/env python3
"""R02AM: exact-reference-only, static SH callsite and stock client audit.

Accepts only the fingerprinted owner-supplied decoded MID imagefs and
matching HIGH libusbdi from R02AK. No firmware bytes or disassembly output,
device access, target execution, protocol packet construction or deployment.
"""
import argparse
import json
import struct
import tempfile
from pathlib import Path

from audit_qnx_imports import Elf
from audit_usb_contract import IFS_SHA, PAIRS, compare_placement, read_imagefs, sha

LIB = 'lib/libusbdi.so.2'
SELECTED = ('usbd_connect', 'usbd_disconnect', 'usbd_hcd_info',
            'usbd_hcd_ext_info', 'usbd_topology', 'usbd_topology_ext')

# Reviewed, pinned function ranges, including literal pools. Two private
# local helper ranges are labeled by role, not presumed exported signatures.
REGIONS = {
    'usbd_connect': (0x8140,620),
    'usbd_disconnect': (0x83c0,248),
    'usbd_hcd_info': (0x8640,44),
    'usbd_hcd_ext_info': (0x85c0,120),
    'usbd_topology': (0x8700,44),
    'usbd_topology_ext': (0x8680,116),
    'usbdi_open': (0x7e80,220),
    'usbdi_sendcmd': (0x54a0,184),
    'usbdi_init_client_globals': (0x7e00,116),
    'local_copy_parameters': (0x7da0,96),
    'local_thread_setup': (0x7c60,320),
}

# A selected BS(R)F callsite and preceding PC-relative literal load are
# reviewed against each fingerprinted reference. The only nonadjacent
# load is in a repeated detach loop; it resides in callee-saved r9.
SITES = {
    'usbd_connect': [(0x81aa,0x81a8,'calloc'),(0x8224,0x8222,'local_copy_parameters'),
        (0x8230,0x822e,'usbdi_open'),(0x827e,0x827c,'usbdi_sendcmd'),
        (0x828c,0x828a,'usbdi_memory_info'),(0x8292,0x8290,'usbdi_init_client_globals'),
        (0x82a0,0x829e,'free'),(0x82cc,0x82ca,'local_thread_setup'),
        (0x8342,0x8340,'usbdi_memchunk_destroy'),(0x834a,0x8348,'close'),
        (0x8362,0x8360,'__get_errno_ptr'),(0x836c,0x836a,'free')],
    'usbd_disconnect': [(0x83e4,0x83e2,'usbdi_memchunk_destroy'),
        (0x83f0,0x83ee,'pthread_mutex_destroy'),(0x8408,0x8400,'usbd_detach'),
        (0x8428,0x8426,'usbdi_memchunk_destroy'),(0x843e,0x843c,'free'),
        (0x844a,0x8448,'pthread_mutex_destroy'),(0x8458,0x8456,'pthread_cancel'),
        (0x8462,0x8460,'pthread_join'),(0x846a,0x8468,'close'),
        (0x8472,0x8470,'free')],
    'usbd_hcd_info': [(0x8654,0x8652,'usbd_hcd_ext_info')],
    'usbd_hcd_ext_info': [(0x85ec,0x85ea,'usbdi_sendcmd')],
    'usbd_topology': [(0x8714,0x8712,'usbd_topology_ext')],
    'usbd_topology_ext': [(0x86b0,0x86ae,'usbdi_sendcmd'),(0x86c6,0x86c4,'memcpy')],
    'usbdi_sendcmd': [(0x5532,0x5530,'MsgSendv_r')],
    'usbdi_open': [(0x7efa,0x7ef8,'open'),(0x7f08,0x7f06,'sleep'),(0x7f24,0x7f22,'open')],
    'usbdi_init_client_globals': [(0x7e18,0x7e16,'pthread_mutex_init'),
        (0x7e48,0x7e46,'usbdi_memchunk_init')],
    'local_thread_setup': [(0x7c7e,0x7c7c,'pthread_attr_init'),
        (0x7c84,0x7c82,'pthread_self'),(0x7c96,0x7c94,'pthread_getschedparam'),
        (0x7cae,0x7cac,'pthread_attr_setschedpolicy'),(0x7cba,0x7cb8,'pthread_attr_setschedparam'),
        (0x7cc4,0x7cc2,'pthread_attr_setinheritsched'),(0x7cce,0x7ccc,'pthread_attr_setstacksize'),
        (0x7cda,0x7cd8,'sigfillset'),(0x7cec,0x7cea,'pthread_sigmask'),
        (0x7d00,0x7cfe,'pthread_create'),(0x7d08,0x7d06,'pthread_sleepon_lock'),
        (0x7d10,0x7d0e,'pthread_sleepon_signal'),(0x7d16,0x7d14,'pthread_sleepon_unlock'),
        (0x7d22,0x7d20,'pthread_sigmask'),(0x7d2a,0x7d28,'pthread_attr_destroy')],
    'local_copy_parameters': [],
}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def read(e,va,n):
    p=e.offset(va,n)
    return e.data[p:p+n]


def u16(e,va):
    return struct.unpack('<H',read(e,va,2))[0]


def pc_long(e,site):
    ins=u16(e,site)
    require(ins>>12==13,'not PC-relative MOV.L')
    addr=((site+4)&~3)+(ins&255)*4
    return (ins>>8)&15,struct.unpack('<I',read(e,addr,4))[0]


def pc_word(e,site):
    ins=u16(e,site)
    require(ins>>12==9,'not PC-relative MOV.W')
    return (ins>>8)&15,struct.unpack('<h',read(e,site+4+2*(ins&255),2))[0]


def bsrf_target(e,site,load_site):
    reg,value=pc_long(e,load_site)
    require(u16(e,site)==(reg<<8|3) and u16(e,site+2)==9,'wrong BSRF register or delay slot')
    require(load_site==site-2 or (site,load_site,reg)==(0x8408,0x8400,9),
            'unreviewed nonadjacent branch load')
    return (site+4+value)&0xffffffff


def plt_name(e,target):
    # Exact observed four-instruction SH PIC thunk. Resolve through the
    # actual DT_JMPREL table, never by ordinal or nearest symbol.
    require([u16(e,target+i) for i in (0,2,4,6)]==[0xd001,0x00ce,0x402b,9],
            'unexpected PLT envelope')
    _,off=pc_long(e,target)
    got=e.one(3)+off
    require(e.one(20)==7,'expected RELA PLT')
    sz=e.one(2)
    require(sz%12==0,'invalid PLT relocation size')
    data=read(e,e.one(23),sz)
    matches=[]
    for dst,info,_ in struct.iter_unpack('<IIi',data):
        if dst==got:
            require(info&255==164 and 0<info>>8<len(e.symbols),'wrong PLT relocation')
            matches.append(e.symbols[info>>8]['name'])
    require(len(matches)==1,'missing or ambiguous GOT provider')
    return matches[0]


def sym_range(e,name):
    entries=[i for i,s in enumerate(e.symbols) if s['name']==name and s['defined'] and s['kind']==2]
    require(len(entries)==1,'ambiguous function symbol: '+name)
    _,v,n,_,_,_=struct.unpack('<IIIBBH',read(e,e.one(6)+16*entries[0],16))
    require(v%2==0 and n>0 and n%2==0,'invalid symbol range')
    return v,n


def checked_regions(mid,high):
    results={}
    for name,(start,size) in REGIONS.items():
        if not name.startswith('local_'):
            require(sym_range(mid,name)==sym_range(high,name)==(start,size),'symbol extent mismatch')
        a,b=read(mid,start,size),read(high,start,size)
        require(a==b,'different reviewed code regions')
        calls=[]
        for site,load_site,expected in SITES[name]:
            require(start<=load_site<site<start+size-1,'call beyond reviewed range')
            for e in (mid,high):
                target=bsrf_target(e,site,load_site)
                if expected.startswith('local_'):
                    require(target==REGIONS[expected][0],'local branch target differs')
                else:
                    require(plt_name(e,target)==expected,'PLT symbol differs')
            calls.append(expected)
        results[name]={'bytes':size,'same_code_and_literals':True,'sha256':sha(a),
                       'reviewed_call_targets':calls}
    return results


def store_long_offset(ins,base):
    # Only MOV.L register to direct / small displacement destination.
    if (ins&0xf00f)==0x2002 and (ins>>8)&15==base:
        return 0
    if ins>>12==1 and (ins>>8)&15==base:
        return (ins&15)*4
    return None


def query_layout(e):
    # HCD output consists of nine contiguous 4-byte stores to the caller
    # buffer register after a status branch. Topology uses an explicit
    # MOV.W byte count into the copy length register. These are local
    # code observations, not proof of full structure semantics.
    offsets=[n for p in range(0x85f8,0x861c,2)
             if (n:=store_long_offset(u16(e,p),8)) is not None]
    require(offsets==list(range(0,36,4)),'unexpected HCD write footprint')
    require(pc_word(e,0x86c0)==(6,512),'unexpected topology copy length')
    require(u16(e,0x85f0)==0x2008 and u16(e,0x85f2)==0x8b13 and
            u16(e,0x86b6)==0x2888 and u16(e,0x86b8)==0x8b07,'query success guards differ')
    require(u16(e,0x864e)==0x6653 and u16(e,0x8650)==0xe500 and
            u16(e,0x870e)==0x6653 and u16(e,0x8710)==0xe500,'legacy wrapper forwarding differs')
    require(u16(e,0x8698)==0x655c,'topology bus index extension differs')
    require(u16(e,0x5536)==0x600b,'service return normalization differs')
    return {'hcd_output_bytes':36,'topology_output_bytes':512,
            'hcd_stores':len(offsets),'copy_on_zero_status_paths':True,
            'legacy_wrappers_forward_index_zero':True,
            'topology_index_zero_extended_byte':True,'ipc_return_negated':True}


def connection_layout(e):
    # Small reviewed input/output anchors only; not an exhaustive CFG.
    # The first four original SDK field offsets agree with R02AL.
    require(u16(e,0x81c2)==0x6a92 and u16(e,0x81d0)==0x5192,
            'connection path or flags access differs')
    require(u16(e,0x8264)==0x7104 and u16(e,0x8266)==0x6111 and
            u16(e,0x826e)==0x7106 and u16(e,0x8270)==0x6111,
            'connection version fields differ')
    require(u16(e,0x82da)==0x2082 and u16(e,0x8284)==0x2998 and
            u16(e,0x82d2)==0x2998,'success output/error branch anchors differ')
    require(u16(e,0x83d4)==0x2888 and u16(e,0x83f4)==0xe002,
            'null disconnect path differs')
    return {'sdk_field_offsets_agree':{'path':0,'vusb':4,'vusbd':6,'flags':8},
            'success_path_connection_pointer_write':True,
            'null_disconnect_nonzero_status':True,
            'connect_and_disconnect_are_not_read_only':True}


def regular_extents(data):
    require(data[:7]==b'imagefs' and len(data)>=32,'invalid imagefs')
    p=struct.unpack_from('<I',data,16)[0]
    require(32<=p<=len(data)-2,'bad directory')
    seen=set()
    while p<=len(data)-2:
        n=struct.unpack_from('<H',data,p)[0]
        if not n:
            return
        require(24<=n<=len(data)-p,'bad directory record')
        mode=struct.unpack_from('<I',data,p+8)[0]
        if mode&0o170000==0o100000:
            require(n>=33,'short regular record')
            off,size=struct.unpack_from('<II',data,p+24)
            raw=data[p+32:p+n]
            require(b'\0' in raw and off<=len(data) and size<=len(data)-off,'bad file extent')
            name=raw.split(b'\0',1)[0].decode('latin1')
            require(name and name not in seen,'duplicate file name')
            seen.add(name)
            yield name,off,size
        p+=n
    raise ValueError('unterminated directory')


def inventory(data,temp):
    parsed=0
    rejected=[]
    rows=[]
    candidate_count=0
    path=Path(temp)/'sample.elf'
    files=list(regular_extents(data))
    for name,off,size in files:
        if data[off:off+7]!=b'\x7fELF\x01\x01\x01':
            continue
        candidate_count+=1
        blob=data[off:off+size]
        path.write_bytes(blob)
        try:
            e=Elf(path)
            imports=sorted({s['name'] for s in e.symbols if s['name'].startswith('usbd_') and not s['defined']})
            if 'libusbdi.so.2' in e.needed or imports:
                relocs=list(e.relocations())
                slots=sorted({e.symbols[i]['name'] for i,k in relocs if k==164 and e.symbols[i]['name'] in imports})
                require(imports==slots,'incomplete USB JMP_SLOT set: '+name)
                rows.append({'file':name,'sha256':sha(blob),'library_needed':'libusbdi.so.2' in e.needed,
                             'usb_callable_imports':len(imports),'selected_jmp_slots':sorted(set(slots)&set(SELECTED)),
                             'usb_jmp_slots':len(slots)})
            parsed+=1
        except (ValueError,struct.error,UnicodeError) as err:
            rejected.append({'file':name,'reason':str(err)})
    return {'regular_files':len(files),'elf32_le_candidates':candidate_count,'parsed':parsed,
            'rejected':rejected,'clients':sorted(rows,key=lambda x:x['file'])}


def audit(data,high_blob):
    require(sha(data)==IFS_SHA,'unexpected MID imagefs hash')
    size,msha,hsha,diff=PAIRS[LIB]
    mid_blob=read_imagefs(data,{LIB})[LIB][1]
    require(len(mid_blob)==len(high_blob)==size and sha(mid_blob)==msha and sha(high_blob)==hsha,'wrong USB library hash')
    require(compare_placement(mid_blob,high_blob)['differing_bytes']==diff,'placement comparison differs')
    with tempfile.TemporaryDirectory(prefix='r02am-private-') as td:
        mp,hp=Path(td)/'mid.so',Path(td)/'high.so'
        mp.write_bytes(mid_blob);hp.write_bytes(high_blob)
        mid,high=Elf(mp),Elf(hp)
        calls=checked_regions(mid,high)
        layout=query_layout(mid)
        lifecycle=connection_layout(mid)
        require(layout==query_layout(high) and lifecycle==connection_layout(high),'layout differs')
        callers=inventory(data,td)
    return {'revision':'R02AM','mid_ifs2_sha256':IFS_SHA,'mid_libusbdi_sha256':msha,
            'high_libusbdi_sha256':hsha,'regions':calls,'reviewed_calls':sum(len(v['reviewed_call_targets']) for v in calls.values()),
            'query_layout':layout,'connection_layout':lifecycle,'stock_inventory':callers,
            'native_execution':False,'usb_access':False,'carplay_session':False,'physical_port_ownership_verified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mid_ifs2',type=Path);p.add_argument('high_libusbdi',type=Path)
    a=p.parse_args()
    try:
        print(json.dumps(audit(a.mid_ifs2.read_bytes(),a.high_libusbdi.read_bytes()),indent=2,sort_keys=True))
    except (ValueError,OSError,struct.error) as err:
        p.exit(1,f'R02AM audit rejected: {err}\n')


if __name__=='__main__':
    main()
