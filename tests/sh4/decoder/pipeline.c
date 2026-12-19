/* Synthetic embedded H.264 ONLY. No runtime media input, no vehicle access.
 * Each output record is YUV420P followed by little-endian ARGB1555.
 * A final fixed-size trailer records fixture count and allocator statistics. */
#include "../../../src/mid_frame_fast.h"
#include "../../../src/mid_bands.h"
#include "h264bsd_decoder.h"
#include "arena.h"
#include "io.h"
#include <string.h>
#include <stdint.h>
#define W 800u
#define H 480u
#define N (W*H)
#define BAND 16u
#define EXPECTED 30u
#define MAX_INPUT (8u*1024u*1024u)
#ifndef R02E_MODE
#error R02E_MODE is required: 0=reference, 1=fast, 2=band
#endif
#if R02E_MODE < 0 || R02E_MODE > 2
#error invalid R02E_MODE
#endif
extern const uint8_t r02e_fixture[];
extern const size_t r02e_fixture_len;
static storage_t decoder;
static unsigned frames;
static uint8_t *packed;
static size_t packed_len;
#if R02E_MODE == 2
static unsigned next_row;
static int band_sink(void *ctx,unsigned first,unsigned rows,const uint8_t *p,size_t pitch)
{
    (void)ctx;
    if(first!=next_row || !rows || rows>H-first || pitch!=W*2u) return -1;
    if(r02e_write(p,(size_t)rows*pitch)) return -1;
    next_row+=rows;
    return 0;
}
#endif
static int drain(void)
{
    u32 id,idr,errors; u8 *p;
    while((p=h264bsdNextOutputPicture(&decoder,&id,&idr,&errors))!=0) {
        struct mid_plane y={p,N,W},u={p+N,N/4,W/2},v={p+N+N/4,N/4,W/2};
        if(errors || h264bsdPicWidth(&decoder)*16u!=W ||
           h264bsdPicHeight(&decoder)*16u!=H || frames>=EXPECTED) return 21;
        if(r02e_write(p,N*3/2)) return 22;
#if R02E_MODE == 2
        next_row=0;
        if(mid_render_bands(y,u,v,W,H,MID_BT601,BAND,packed,packed_len,band_sink,0)
            || next_row!=H) return 23;
#else
#if R02E_MODE == 1
        if(mid_yuv420_to_argb1555_fast(y,u,v,packed,packed_len,W*2,W,H,MID_BT601)) return 23;
#else
        if(mid_yuv420_to_argb1555(y,u,v,packed,packed_len,W*2,W,H,MID_BT601)) return 23;
#endif
        if(r02e_write(packed,packed_len)) return 24;
#endif
        frames++;
    }
    return 0;
}
static int trailer(void)
{
    struct r02e_arena_stats s=r02e_stats();
    uint32_t fields[]={0x31453252u,1u,R02E_MODE,frames,(uint32_t)r02e_fixture_len,
        (uint32_t)packed_len,(uint32_t)s.peak_live,(uint32_t)s.reserved,
        (uint32_t)s.capacity,(uint32_t)s.live,(uint32_t)s.live_blocks,
        (uint32_t)s.allocations,(uint32_t)s.failures,(uint32_t)s.faults,
        sizeof(void*),sizeof(size_t)};
    uint8_t buf[sizeof fields];size_t i;
    if(s.live || s.live_blocks || s.failures || s.faults) return 31;
    for(i=0;i<sizeof fields/sizeof fields[0];i++){
        uint32_t x=fields[i];buf[4*i]=(uint8_t)x;buf[4*i+1]=(uint8_t)(x>>8);
        buf[4*i+2]=(uint8_t)(x>>16);buf[4*i+3]=(uint8_t)(x>>24);
    }
    return r02e_write(buf,sizeof buf)?32:0;
}
int smoke_main(void)
{
    u8 *bytes=0;u32 pos=0,used=0,id=0,status;
    unsigned stall=0;int rc=0,initialized=0;
    if(!r02e_fixture_len || r02e_fixture_len>MAX_INPUT) return 11;
    packed_len=R02E_MODE==2?W*2*BAND:N*2;
    packed=r02e_alloc(packed_len);
    bytes=r02e_alloc(r02e_fixture_len+64);
    if(!packed||!bytes){rc=12;goto cleanup;}
    memcpy(bytes,r02e_fixture,r02e_fixture_len);
    memset(bytes+r02e_fixture_len,0,64);
    if(h264bsdInit(&decoder,1)){rc=13;goto cleanup;}
    initialized=1;
    while(pos<(u32)r02e_fixture_len) {
        used=0; status=h264bsdDecode(&decoder,bytes+pos,(u32)r02e_fixture_len-pos,id,&used);
        if(used>(u32)r02e_fixture_len-pos){rc=14;goto cleanup;}
        if(!used){if(++stall>4){rc=15;goto cleanup;}}else stall=0;
        pos+=used;
        if(status==H264BSD_HDRS_RDY) {
            if(h264bsdPicWidth(&decoder)*16u!=W || h264bsdPicHeight(&decoder)*16u!=H ||
               h264bsdProfile(&decoder)!=66 || h264bsdVideoRange(&decoder)){rc=16;goto cleanup;}
        } else if(status==H264BSD_PIC_RDY) {
            id++;if((rc=drain())!=0)goto cleanup;
        } else if(status!=H264BSD_RDY){rc=17;goto cleanup;}
    }
    h264bsdFlushBuffer(&decoder);
    if((rc=drain())!=0)goto cleanup;
    if(frames!=EXPECTED)rc=18;
cleanup:
    if(initialized)h264bsdShutdown(&decoder);
    r02e_free(bytes); r02e_free(packed);
    if(rc)return rc;
    return trailer();
}
#ifdef R02E_HOST
int main(void){return smoke_main();}
#endif
