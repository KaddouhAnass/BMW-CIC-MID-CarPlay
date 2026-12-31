#!/usr/bin/env python3
"""R02AO: fingerprint-pinned, private MID first-boot image audit.
No image or firmware output; reads static contents only, never boots them.
Local miniLZO/liblzo2 performs bounded decompression of the original data.
"""
import argparse
import ctypes
import ctypes.util
import json
import struct
import tempfile
from pathlib import Path

from audit_qnx_imports import Elf
from audit_usb_callers import regular_extents, inventory
from audit_usb_contract import MID_SHA, require, sha

START=0x180004
HEADER_SIZE=256
STARTUP_SIZE=53512
STORED_SIZE=5894240
IMAGE_SIZE=13252176
BOOT_SHA='4d99ed1aea65ac1e2167f36f4748ccc5e89dc88c72d89603119be83ba2ca9cda'
IMAGE_SHA='e8d2426847cd130770bf7eb5aba4a07df53b95e01cd9e6e733c23c73eba67d37'
EXPECTED_BLOCKS=204
BLOCK=65536
PINS={
    'proc/boot/procnto-instr':'2502cd51d0b3247747164bbb2704e41e6c0eb3be0a963fdd74b3508028a8693c',
    'proc/boot/libc.so.2':'3efad924ac6b537a17eb3437aac494a3275bdd05c226e8a12ee7538aa573170e',
    'usr/lib/libgf.so.1':'6434e3742f3fbe524a7a70c0dff40de8f57b8b8ae268b9ed7d97224e190c7f5b',
    'usr/lib/libffb.so.2':'1f7e761c979adb2dba3214ca24eb46ade4f11e770f6448cf3e024f1b9ac495e9',
    'lib/dll/devg-fpga.so':'fca2552bc036666d3851b99e1efb8fc0375f5b65bb91ba8f2f57bd7c7901feee',
    'usr/bin/pci-sh7785':'b6678535ae1ff4cf89cbd78afb8cb86f4da0ba640ec4e2c54bdf81baa5732eac',
    'sbin/io-display':'2be13652e127de9ab307bf0263da4d79c5b443948c84c092546948f04a0765ab',
    'usr/bin/layermanager':'b31998a352600742bbae92eb0017952a485159022228c1b1aed6b78f1a797250',
    'etc/system/config/display_narrow.conf':'a1ac6c636b36d37e17e16d5cb653c95640a0a5334b0c90061d76099fc46cbfa2',
    'etc/system/config/display_special.conf':'4214583116bc30e0624c0dc890bc8ff310e7b265ad8743083e2117872b0c5569',
    'etc/layermanager.cfg':'f2f1b0f92893173f1b09a4a4944dd84bf2f1b4273d6f284c81012e9db8ec13cd',
}
DRIVER_EXPORTS={'devg_get_rendfuncs','devg_get_memfuncs','devg_get_modefuncs',
                'devg_get_corefuncs','devg_get_vcapfuncs','devg_get_contextfuncs','devg_get_miscfuncs'}

def decode_blocks(data, expected, decompress):
    """Exact length-prefixed LZO stream; no trailing bytes tolerated."""
    p=0; out=bytearray(); count=0
    while True:
        require(p+2<=len(data),'missing block terminator')
        n=int.from_bytes(data[p:p+2],'big');p+=2
        if n==0:break
        require(n<=len(data)-p and len(out)<expected,'invalid compressed extent')
        limit=min(BLOCK,expected-len(out))
        chunk=decompress(data[p:p+n],limit)
        require(0<len(chunk)<=limit,'empty or excess decompressed block')
        p+=n;out.extend(chunk);count+=1
    require(p==len(data) and len(out)==expected,'unexpected stream length')
    return bytes(out),count

def additive_checksum_zero(data):
    require(len(data)%4==0,'unaligned additive checksum input')
    return sum(v[0] for v in struct.iter_unpack('<I',data))&0xffffffff==0

def lzo_decoder(path=None):
    library=path or ctypes.util.find_library('lzo2')
    require(library,'provide compatible local liblzo2 or miniLZO build')
    lib=ctypes.CDLL(library)
    fn=lib.lzo1x_decompress_safe
    fn.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.c_void_p]
    fn.restype=ctypes.c_int
    def decompress(block,limit):
        dst=ctypes.create_string_buffer(limit)
        size=ctypes.c_size_t(limit)
        require(fn(block,len(block),dst,ctypes.byref(size),None)==0 and size.value<=limit,'LZO block rejected')
        return dst.raw[:size.value]
    return decompress

def startup_header(blob):
    require(len(blob)>=HEADER_SIZE,'short startup header')
    sig,ver,flags,flags2,hsize,machine,*fields=struct.unpack_from('<IHBBHH9I',blob)
    require((sig,ver,flags,flags2,hsize,machine)==(0x00ff7eeb,1,9,0,256,42),'unexpected startup envelope')
    ram_size,startup_size,stored_size,_,image_size=fields[4:9]
    require((startup_size,stored_size,image_size,ram_size)==(STARTUP_SIZE,STORED_SIZE,IMAGE_SIZE,STARTUP_SIZE+IMAGE_SIZE),
            'unexpected startup size contract')
    return {'version':ver,'flags1':flags,'machine':machine,'header_bytes':hsize,
            'startup_bytes':startup_size,'stored_bytes':stored_size,'imagefs_bytes':image_size}

def config_fields(data):
    selected={'drivername','xres','yres','refresh','pixel_format'}
    result={}
    for raw in data.decode('ascii').splitlines():
        line=raw.strip()
        if not line or line.startswith('#'):continue
        k,sep,v=line.partition('=')
        if sep and k in selected:
            require(k not in result,'duplicate display field')
            result[k]=v
    require(result=={'drivername':'fpga','xres':'800','yres':'480','refresh':'60','pixel_format':'argb1555'},
            'unexpected display fields')
    return {'driver':'fpga','width':800,'height':480,'configured_refresh_hz':60,'pixel_format':'argb1555'}

def audit(raw,lzo_path=None):
    require(sha(raw)==MID_SHA,'unexpected MID firmware hash')
    header=startup_header(raw[START:START+HEADER_SIZE])
    startup=raw[START:START+STARTUP_SIZE]
    require(sha(startup)==BOOT_SHA,'startup fingerprint mismatch')
    require(all(s in startup for s in (b'SH7785 (SH4A)\0',b'HB SH7785\0',b'startup-sh7785\0')),
            'target marker missing')
    encoded=raw[START+STARTUP_SIZE:START+STORED_SIZE]
    require(additive_checksum_zero(startup) and additive_checksum_zero(encoded),'startup or stored checksum mismatch')
    decoded,blocks=decode_blocks(encoded[:-4],IMAGE_SIZE,lzo_decoder(lzo_path))
    require(additive_checksum_zero(decoded),'decoded checksum mismatch')
    require(blocks==EXPECTED_BLOCKS and sha(decoded)==IMAGE_SHA,'first imagefs fingerprint mismatch')
    ext={n:decoded[o:o+s] for n,o,s in regular_extents(decoded) if n in PINS}
    require(set(ext)==set(PINS) and all(sha(ext[n])==digest for n,digest in PINS.items()),'pinned extent mismatch')
    configs={n:config_fields(ext[n]) for n in PINS if n.endswith('.conf')}
    require(b'graphicChip=FPGA16' in ext['etc/layermanager.cfg'],'layer manager chip marker missing')
    with tempfile.TemporaryDirectory(prefix='r02ao-private-') as td:
        path=Path(td)/'ref.elf'
        def get(n):
            path.write_bytes(ext[n]); return Elf(path)
        driver=get('lib/dll/devg-fpga.so')
        require(driver.needed==['libffb.so.2','libc.so.2'],'driver dependency differs')
        for n in DRIVER_EXPORTS:
            symbols=[s for s in driver.lookup(n) if s['defined'] and s['kind']==2 and s['bind']==1 and s['visibility']==0]
            require(len(symbols)==1,'driver callable export missing')
        layer=get('usr/bin/layermanager')
        require('libgf.so.1' in layer.needed,'layer service dependency differs')
        coverage=inventory(decoded,td)
    require(coverage['regular_files']==101 and coverage['elf32_le_candidates']==64
            and coverage['parsed']==54 and len(coverage['rejected'])==10 and not coverage['clients'],
            'unexpected first-image USB scan result')
    return {'revision':'R02AO','mid_firmware_sha256':MID_SHA,'startup_sha256':BOOT_SHA,'first_imagefs_sha256':IMAGE_SHA,
            'startup_header':header,'lzo_blocks':blocks,'additive_checksum_zero':{'startup':True,'stored_compressed':True,'decoded_imagefs':True},'cpu_markers':['SH7785 (SH4A)','HB SH7785','startup-sh7785'],
            'reference_files':{n:{'sha256':sha(ext[n]),'bytes':len(ext[n])} for n in sorted(PINS)},
            'display_profiles':configs,'layer_manager_chip_marker':'FPGA16','driver_callable_exports':sorted(DRIVER_EXPORTS),
            'driver_dependencies':driver.needed,'layer_manager_requires_gf':True,
            'first_imagefs_usb_inventory':coverage,'configured_refresh_is_measured_fps':False,
            'actual_hardware_identity_verified':False,'native_qnx_runtime_verified':False,
            'first_real_frame_verified':False,'vehicle_access':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exact_mid',type=Path)
    p.add_argument('--lzo-library')
    a=p.parse_args()
    try: report=audit(a.exact_mid.read_bytes(),a.lzo_library)
    except (OSError,ValueError,struct.error,UnicodeError) as e:p.exit(1,f'MID boot audit rejected: {e}\n')
    print(json.dumps(report,indent=2,sort_keys=True))
if __name__=='__main__':main()
