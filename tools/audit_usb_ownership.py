#!/usr/bin/env python3
"""R02AN exact static support/ownership inventory; never operates USB.
Only metadata from a pinned decoded reference is emitted, no vendor bytes.
An import, export or configuration entry never proves runtime ownership.
"""
import argparse
import collections
import json
import struct
import tempfile
from pathlib import Path

from audit_qnx_imports import Elf
from audit_usb_callers import regular_extents
from audit_usb_contract import IFS_SHA, PAIRS, require, sha

CLIENTS = {
    'sbin/devb-umass': (PAIRS['sbin/devb-umass'][1], 26),
    'usr/HBproject/CicMidNavSecond': ('1a77adefe6d9bb8a1181e8f3af6f9c025b02da8d19ce47267e61b8bd291af0f9', 7),
    'usr/bin/usbPowerMonitor': ('bbe713ae24fd236b3d40e18d797045cecda46ade61fa2ef28ddf2e465bc00537', 9),
    'usr/bin/vdev-medialaunch': ('9a2a9e90a2a5876f9c976e72353109e992a31bdd4ce3a71cdfd4f48a78216e7b', 23),
}
GROUPS = {
    'connection': {'usbd_connect','usbd_disconnect'},
    'attachment': {'usbd_attach','usbd_detach'},
    'configuration_or_reset': {'usbd_select_config','usbd_select_interface','usbd_reset_device','usbd_reset_pipe','usbd_feature'},
    'pipe_or_transfer': {'usbd_open_pipe','usbd_close_pipe','usbd_alloc_urb','usbd_free_urb','usbd_setup_bulk','usbd_setup_interrupt','usbd_setup_vendor','usbd_io','usbd_abort_pipe','usbd_urb_status'},
    'query_or_descriptor': {'usbd_hcd_info','usbd_hcd_ext_info','usbd_topology','usbd_topology_ext','usbd_device_descriptor','usbd_configuration_descriptor','usbd_interface_descriptor','usbd_endpoint_descriptor','usbd_parse_descriptors','usbd_string','usbd_device_extra','usbd_device_lookup','usbd_status'},
    'allocation_or_other': {'usbd_alloc','usbd_free','usbd_mphys','usbd_set_event_priority'},
}
SERVER_GROUPS = {
    'resource_manager': {'resmgr_attach','resmgr_detach','dispatch_create','dispatch_block','dispatch_handler'},
    'ipc': {'ChannelCreate','ChannelDestroy','MsgReceivev','MsgReply_r','MsgReplyv','MsgReplyv_r','MsgSendv_r'},
    'dynamic_module': {'dlopen','dlsym','dlclose'},
    'lifecycle': {'pthread_create','pthread_join','pthread_cancel','mmap','munmap'},
}
ENUM = 'etc/config/umass-enum.cfg'
IPOD = 'etc/ipod.cfg'
CONFIGS = {ENUM:'0c8aad34bb930c464916190d6984d362917725a38cb1bb54b2f09ab3cd2b6d94',
           IPOD:'4a2789bb9e1a753879e6179397897697664b7db32d410f6256c9b48f341b11db'}
# These are observations only, never commands or physical port assignments.
BLOCKERS = ('installed_zusb_and_reference_match', 'separate_bench_and_recovery',
            'authorized_runtime_loader', 'physical_port_route',
            'independent_stock_owner_and_session_state', 'verified_noninterference_and_handback',
            'authorized_receiver_protocol')

def callable_export(elf,name):
    return [s for s in elf.lookup(name) if s['defined'] and s['bind'] in (1,2)
            and s['kind']==2 and s['visibility'] in (0,3)]

def imported_slots(elf,prefix=None):
    names = set()
    for i,kind in elf.relocations():
        s=elf.symbols[i]
        if kind!=164 or s['defined'] or (prefix is not None and not s['name'].startswith(prefix)):
            continue
        require(i and s['name'] and s['bind'] in (1,2) and s['kind'] in (0,2),'invalid callable import')
        names.add(s['name'])
    return names

def classify(names):
    groups={k: sorted(names & v) for k,v in GROUPS.items()}
    flat=[n for values in groups.values() for n in values]
    require(len(flat)==len(set(flat)) and set(flat)==names,'unclassified or overlapping USB imports')
    return groups

def client_report(client,provider):
    require('libusbdi.so.2' in client.needed and provider.soname=='libusbdi.so.2'
            and not provider.versions,'unexpected USB dependency')
    names=imported_slots(client,'usbd_')
    declared={s['name'] for s in client.symbols if s['name'].startswith('usbd_') and not s['defined']}
    require(names==declared and names,'missing callable relocations')
    require(all(len(callable_export(provider,n))==1 for n in names),'missing or ambiguous USB export')
    version_indices=None
    if client.versions:
        off=client.offset(client.one(0x6ffffff0),2*len(client.symbols))
        version_indices=sorted({struct.unpack_from('<H',client.data,off+2*i)[0]
                                for i,s in enumerate(client.symbols)
                                if not s['defined'] and s['name'] in names})
        require(version_indices==[0],'unreviewed USB version index')
    return {'distinct_usb_slots':len(names),'unique_provider_name_type_matches':len(names),
            'client_has_version_metadata':client.versions,'usb_version_indices':version_indices,
            'version_resolution_verified':False,
            'groups':classify(names),'full_dependency_closure_checked':False}

def config_summary(data):
    counts=collections.Counter()
    active=0; commented=0; duplicate_driver_rows=0
    for line in data.decode('ascii').splitlines():
        line=line.strip()
        if line.startswith(('#',';')):
            if line[1:].lstrip().startswith('vendor='):commented+=1
            continue
        if not line.startswith('vendor='):continue
        fields=collections.defaultdict(list)
        for fragment in line.split(','):
            k,sep,v=fragment.partition('=')
            require(sep and k and v,'malformed enumeration field')
            fields[k].append(v)
        require(len(fields['type'])==1 and len(fields['vendor'])==1 and len(fields['device'])==1,'ambiguous enumeration row')
        active+=1
        counts[fields['type'][0]]+=1
        duplicate_driver_rows+=len(fields['driver'])>1
    return {'active_rows':active,'commented_vendor_rows':commented,
            'by_type':dict(sorted(counts.items())),'rows_with_multiple_driver_fields':duplicate_driver_rows}

def ipod_summary(data):
    # Count only enabled assignments and commented examples; do not return values.
    section=None; active=collections.Counter(); commented_sections=0
    for raw in data.decode('ascii').splitlines():
        line=raw.strip()
        if line.startswith(('#',';')):
            if line[1:].lstrip().startswith('['):commented_sections+=1
            continue
        if line.startswith('[') and line.endswith(']'):
            section=line[1:-1];active[section]+=0
        elif '=' in line:
            require(section is not None,'assignment without section')
            active[section]+=1
    return {'active_sections':dict(sorted(active.items())),
            'commented_section_examples':commented_sections}

def audit(data):
    require(sha(data)==IFS_SHA,'unexpected decoded MID image fingerprint')
    names=set(CLIENTS)|set(PAIRS)|set(CONFIGS)
    extents={n:data[o:o+s] for n,o,s in regular_extents(data) if n in names}
    require(set(extents)==names,'incomplete pinned file set')
    for n, (size,digest,_,_) in PAIRS.items():
        require(len(extents[n])==size and sha(extents[n])==digest,'unexpected pair: '+n)
    for n,digest in CONFIGS.items():
        require(sha(extents[n])==digest,'unexpected config: '+n)
    with tempfile.TemporaryDirectory(prefix='r02an-private-') as td:
        def get(n):
            p=Path(td)/'input.elf'
            p.write_bytes(extents[n])
            return Elf(p)
        provider=get('lib/libusbdi.so.2')
        clients={}
        for n,(digest,count) in CLIENTS.items():
            require(sha(extents[n])==digest,'unexpected client: '+n)
            result=client_report(get(n),provider)
            require(result['distinct_usb_slots']==count,'unexpected USB import count')
            clients[n]=result
        server=get('sbin/io-usb')
        require(server.kind==2 and server.needed==['libc.so.2'],'unexpected server envelope')
        require(b'io_usb_dll_entry\0' in server.data,'server entry-name literal missing')
        server_slots=imported_slots(server)
        server_groups={k:sorted(server_slots&v) for k,v in SERVER_GROUPS.items()}
        require(all(set(server_groups[k])==v for k,v in SERVER_GROUPS.items()),'server role evidence differs')
        controllers={}
        for n in ('lib/dll/devu-ehci.so','lib/dll/devu-ohci.so'):
            e=get(n)
            require(e.kind==3 and e.needed==['libc.so.2'] and e.soname==Path(n).name,'unexpected driver envelope')
            entries=[s for s in e.lookup('io_usb_dll_entry') if s['defined'] and s['bind']==1
                     and s['visibility']==0 and s['kind']==1 and s['size']==36]
            require(len(entries)==1,'missing controller entry object')
            controllers[n]={'unique_driver_entry_object':True,'entry_object_bytes':36,'soname':e.soname}
    return {'revision':'R02AN','mid_ifs2_sha256':IFS_SHA,'clients':clients,
            'server_entry_name_literal_present':True,'server_import_groups':server_groups,'controller_modules':controllers,
            'enumeration_config':config_summary(extents[ENUM]),'ipod_config':ipod_summary(extents[IPOD]),
            'total_usb_provider_name_type_matches':sum(r['unique_provider_name_type_matches'] for r in clients.values()),
            'unresolved_runtime_gates':list(BLOCKERS),
            'runtime_ownership_verified':False,'native_execution':False,'usb_access':False,
            'runtime_probe_authorized':False,'carplay_session':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('decoded_mid_imagefs',type=Path)
    a=p.parse_args()
    try:
        report=audit(a.decoded_mid_imagefs.read_bytes())
    except (ValueError,OSError,struct.error,UnicodeError) as exc:
        p.exit(1,f'ownership audit rejected: {exc}\n')
    print(json.dumps(report,indent=2,sort_keys=True))

if __name__=='__main__':
    main()
