#!/usr/bin/env python3
"""Read-only R02AK audit of exact owner-supplied reference firmware.

No executable or firmware output, no USB access and no target execution.
Inputs are the pinned raw MID/HIGH .0pb files and exact MID boot libc.
LZO decoding uses an existing local liblzo2 (or private miniLZO build).
Only hashes, metadata, symbol names and comparison results are emitted.
"""
import argparse
import ctypes
import ctypes.util
import hashlib
import json
import struct
import tempfile
from pathlib import Path

from audit_qnx_imports import Elf, symbol_requirements

MID_SHA = '3841339655f1f5339715effa6fae8cf8f0dd1d0e3a3865ad853bddd74ce15c3a'
HIGH_SHA = 'f16bf78b0f6f2a911a7a447c2b0be6a1375c96cdb01ff5d0b9dee8f7d19a94f2'
LIBC_SHA = '3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e'
IFS_SHA = '02d40e9dcfb2db29f97b0b4b9e2c6eadf0b26e0b7307fc7824346bc8ff9aaa77'
MID_HBCIFS = 0x740004
HIGH_IMAGEFS = 0x580004
# Full raw hashes independently pinned from the respective directory extents.
# First two pairs also match the earlier firmware_comparison.json.
PAIRS = {
    'sbin/io-usb': (122923, '745d6f60b0f4964777ed4e35d5d99aeea373756c9f01d28d45f33472e31e0d4d', '1a6d27ef29f5f9a27ec1fe1cedef704b170d48ee308c556990ace3a19e17e941', 2),
    'lib/libusbdi.so.2': (48079, 'f448d913601e97cb70f18cf99ac7e98282bd36f8fd459b5984bf69dbff81a103', 'b52aeb480be1441d9ac57d6809b35592d2bdc354a954a5a5dbf26b3ba89a117d', 6),
    'lib/dll/devu-ehci.so': (36253, 'b27abfcc52d0c50836ca59865f8bb897b9dfef7683f98534b7fa8ad8bafc06c5', '82eda910f2b35ed2b078e7983c0ba28b857b2309a3d9ac87659c6066fea7ddd7', 6),
    'lib/dll/devu-ohci.so': (29545, 'c8acc440d7bbeee9fb71ab8580bf9543e8315ad2cda89e8bee0cb886a8760ffe', '5a854257e33c9daa3ff01c6eb68293f0a5cebb16091973967a1a5411dd9e9b45', 6),
    'sbin/devb-umass': (30716, '8f72145410dff5b9708c363e1ecdff3bccd853101c591ff2f380491c2686bb10', '5dcf571dda5a6a1540c6681b3deb19236542b069869fc0d4b97d482427cfcd0d', 3),
}
API_GROUPS = {
    'observation': ('usbd_connect', 'usbd_disconnect', 'usbd_topology', 'usbd_topology_ext', 'usbd_hcd_info', 'usbd_device_lookup'),
    'descriptors': ('usbd_device_descriptor', 'usbd_configuration_descriptor', 'usbd_interface_descriptor', 'usbd_endpoint_descriptor', 'usbd_descriptor'),
    'attachment': ('usbd_attach', 'usbd_detach', 'usbd_select_config', 'usbd_select_interface'),
    'data_transfer': ('usbd_open_pipe', 'usbd_close_pipe', 'usbd_alloc_urb', 'usbd_free_urb', 'usbd_setup_bulk', 'usbd_setup_interrupt', 'usbd_io', 'usbd_urb_status', 'usbd_abort_pipe'),
}
MID_CONFIGS = {'etc/ipod.cfg', 'etc/config/umass-enum.cfg', 'usr/bin/usbPowerMonitor'}
HIGH_CONFIGS = {'etc/ipod.cfg', 'etc/config/umass-enum-en5-in-car.cfg', 'usr/bin/usbPowerMonitor'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_imagefs(blob, names):
    """Parse bounded named regular extents, rejecting duplicates/truncation.
    Never materialize directory-provided paths or execute any file.
    """
    require(len(blob) >= 32 and blob[:7] == b'imagefs', 'invalid imagefs')
    p, = struct.unpack_from('<I', blob, 16)
    require(32 <= p <= len(blob)-2, 'invalid directory offset')
    found = {}
    terminated = False
    while p <= len(blob)-2:
        size, = struct.unpack_from('<H', blob, p)
        if not size:
            terminated = True
            break
        require(24 <= size <= len(blob)-p, 'invalid directory record')
        mode, = struct.unpack_from('<I', blob, p+8)
        if mode & 0o170000 == 0o100000:
            require(size >= 33, 'short regular directory record')
            off, length = struct.unpack_from('<II', blob, p+24)
            namebytes = blob[p+32:p+size]
            require(b'\0' in namebytes, 'unterminated regular filename')
            name = namebytes.split(b'\0', 1)[0].decode('latin1')
            if name in names:
                require(name not in found and off <= len(blob) and length <= len(blob)-off, 'duplicate or out-of-bounds extent')
                found[name] = (off, blob[off:off+length])
        p += size
    require(terminated and set(found) == set(names), 'incomplete imagefs inventory')
    return found


def unpack_mid(data, lzo_path=None):
    require(sha(data) == MID_SHA, 'unexpected MID firmware hash')
    off = MID_HBCIFS
    require(data[off:off+8] == b'hbcifs\0\0', 'wrong HBCIFS header')
    n, compressed = struct.unpack_from('<II', data, off+8)
    require((n, compressed) == (66207872, 33587046) and off+64+compressed <= len(data), 'unexpected HBCIFS bounds')
    src = data[off+64:off+64+compressed]
    library = lzo_path or ctypes.util.find_library('lzo2')
    require(library, 'provide a local liblzo2 or private miniLZO build')
    fn = ctypes.CDLL(library).lzo1x_decompress_safe
    fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p]
    fn.restype = ctypes.c_int
    dest = ctypes.create_string_buffer(n)
    actual = ctypes.c_size_t(n)
    require(fn(src, len(src), dest, ctypes.byref(actual), None) == 0 and actual.value == n, 'LZO decode failed or wrong size')
    output = dest.raw
    require(sha(output) == IFS_SHA, 'decompressed image fingerprint mismatch')
    return output


def compare_placement(a, b):
    require(len(a) == len(b) and len(a) >= 52 and a[:52] == b[:52] and a[:7] == b'\x7fELF\x01\x01\x01', 'ELF envelope mismatch')
    kind, machine, version, _, phoff, _, flags, ehsize, entsize, count, *_ = struct.unpack_from('<HHIIIIIHHHHHH', a, 16)
    require(kind in (2,3) and (machine,version,ehsize,entsize)==(42,1,52,32) and flags in (8,9)
            and count and 52 <= phoff <= len(a)-32*count, 'unsupported ELF header')
    allowed = set()
    for i in range(count):
        off = phoff+32*i
        x, y = struct.unpack_from('<8I', a, off), struct.unpack_from('<8I', b, off)
        if x[0] == 1:
            require(x[:3] == y[:3] and x[4:] == y[4:] and x[4] <= x[5]
                    and x[1]+x[4] <= len(a) and x[2]+x[5] <= 2**32, 'invalid logical mapping')
            allowed.update(range(off+12,off+16))
        else:
            require(x == y, 'non-load header differs')
    diffs = [i for i,(x,y) in enumerate(zip(a,b)) if x != y]
    require(allowed and all(i in allowed for i in diffs), 'difference outside physical load address')
    return {'elf_flags':hex(flags), 'differing_bytes':len(diffs), 'p_paddr_only':True}


def compatible(need, candidate):
    return candidate['defined'] and candidate['bind'] in (1,2) and candidate['visibility'] in (0,3) and (
        need['kind']==0 or need['kind']==candidate['kind']) and (not need['copy'] or need['size']==candidate['size'])


def audit_libc(client, libc):
    require(client.needed == ['libc.so.2'] and not libc.versions and libc.soname == 'libc.so.2', 'unexpected libc-only dependency')
    needs, relocs = symbol_requirements(client, shared=client.kind==3)
    missing = [n for n,s in sorted(needs.items()) if not any(compatible(s,p) for p in libc.lookup(n))]
    return {'requirements':len(needs),'matched':len(needs)-len(missing),'unmatched':missing,'relocation_types':relocs}


def api_exports(usb):
    require(usb.soname=='libusbdi.so.2' and not usb.versions, 'unexpected USB provider')
    names = sorted({s['name'] for s in usb.symbols if s['name'].startswith('usbd_') and s['defined']})
    return [n for n in names if any(s['defined'] and s['kind']==2 and s['bind'] in (1,2)
                                  and s['visibility'] in (0,3) for s in usb.lookup(n))]


def audit(mid_data, high_data, libc_path, lzo_path=None):
    require(sha(high_data)==HIGH_SHA and sha(Path(libc_path).read_bytes())==LIBC_SHA, 'unexpected HIGH/libc fingerprint')
    decoded = unpack_mid(mid_data,lzo_path)
    mid = read_imagefs(decoded, set(PAIRS)|MID_CONFIGS)
    high_len, = struct.unpack_from('<I',high_data,HIGH_IMAGEFS+8)
    require(high_len==0x389ec00 and HIGH_IMAGEFS+high_len<=len(high_data), 'unexpected HIGH imagefs bounds')
    high = read_imagefs(high_data[HIGH_IMAGEFS:HIGH_IMAGEFS+high_len], set(PAIRS)|HIGH_CONFIGS)
    libc = Elf(libc_path)
    rows = {}
    exports = None
    with tempfile.TemporaryDirectory(prefix='r02ak-private-') as td:
        for idx,(name,(size,msha,hsha,diffs)) in enumerate(PAIRS.items()):
            mo,a = mid[name]
            ho,b = high[name]
            require(len(a)==len(b)==size and sha(a)==msha and sha(b)==hsha, 'unexpected file fingerprint: '+name)
            row = compare_placement(a,b)
            require(row['differing_bytes']==diffs, 'unexpected placement comparison: '+name)
            row.update(size_bytes=size,mid_sha256=msha,high_sha256=hsha,
                       mid_imagefs_offset=hex(mo),high_imagefs_offset=hex(ho))
            # Temporary private binary only, never placed into project output.
            path = Path(td)/str(idx)
            path.write_bytes(a)
            e = Elf(path)
            row['needed'] = e.needed
            if e.needed == ['libc.so.2']:
                row['native_libc_imports'] = audit_libc(e,libc)
                require(not row['native_libc_imports']['unmatched'], 'unmatched libc import')
            else:
                row['native_libc_imports'] = None
            if name=='lib/libusbdi.so.2':
                exports=api_exports(e)
            rows[name]=row
    require(exports is not None and all(set(v)<=set(exports) for v in API_GROUPS.values()), 'missing USB API group')
    def config_meta(inventory, keys):
        return {n:{'size_bytes':len(inventory[n][1]),'sha256':sha(inventory[n][1])} for n in sorted(keys)}
    return {'scope':'offline static reference audit only; no target operation',
            'mid_firmware_sha256':MID_SHA,'high_firmware_sha256':HIGH_SHA,'mid_ifs2_sha256':IFS_SHA,
            'mid_hbcifs_compressed_bytes':33587046,'mid_hbcifs_decoded_bytes':66207872,
            'mid_libc_sha256':LIBC_SHA,'pairs':rows,'usbd_callable_exports':exports,
            'documented_api_groups':{k:list(v) for k,v in API_GROUPS.items()},
            'mid_config_inventory':config_meta(mid,MID_CONFIGS),'high_config_inventory':config_meta(high,HIGH_CONFIGS),
            'runtime_verified':False,'vehicle_usb_routing_verified':False,'phone_connection_verified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mid',type=Path);p.add_argument('high',type=Path);p.add_argument('mid_libc',type=Path)
    p.add_argument('--lzo-library',help='absolute path to installed liblzo2 or a private miniLZO build')
    args=p.parse_args()
    try:
        report=audit(args.mid.read_bytes(),args.high.read_bytes(),args.mid_libc,args.lzo_library)
    except (OSError,ValueError,struct.error) as e:
        p.exit(1,f'USB audit rejected: {e}\n')
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
