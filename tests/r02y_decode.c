/* Trusted generated Baseline H.264 fixture only. RAM model, no QNX/GF I/O.
 * A fresh logical lease per frame is allowed only after complete retirement
 * of the previous one. This explicitly does NOT model continuous scanout. */
#include "../src/mid_gf_pipeline.h"
#include "r02y_ram_model.h"
#include "h264bsd_decoder.h"
#include "sh4/decoder/arena.h"
#include "sh4/decoder/io.h"
#ifdef R02AR_STREAM
#include "../src/mid_nal_stream.h"
#endif
#include <string.h>
#include <stdint.h>
#define W 800u
#define H 480u
#define N (W*H)
#define BAND 16u
#define FP 1664u
#define SP 1728u
#define OFFSET 16u
#define FR_BYTES (OFFSET+FP*H+16u)
#define ST_BYTES (OFFSET+SP*H+16u)
#define EXPECTED 30u
#ifdef R02AT_ENDURANCE
static unsigned frame_limit=EXPECTED;
#else
#define frame_limit EXPECTED
#endif
#define MAX_INPUT (8u*1024u*1024u)
#ifndef R02Y_PRIORITY
#error R02Y_PRIORITY must be 0 or 1
#endif
#ifndef R02AR_STREAM
extern const uint8_t r02e_fixture[];
#else
extern const uint8_t r02ar_wire[];
extern const size_t r02ar_wire_len;
#define R02AR_CAP 65536u
#define R02AR_GUARD 16u
#if !defined(R02AR_FRAGMENT) || (R02AR_FRAGMENT != 0 && R02AR_FRAGMENT != 1)
#error R02AR_FRAGMENT must be 0 or 1
#endif
static u32 nal_id, same_address_retries;
#ifndef R02AS_SESSION
static struct mid_nal_stream nal_stream;
static u32 feed_calls;
#else
static uint32_t session_generation_base;
#endif
#endif
extern const size_t r02e_fixture_len;
static storage_t decoder;
static unsigned frames,publishes,skips,restores,priority_visible;
static uint8_t *front,*stage,*scratch;
static int retired_previous=1;
#ifdef R02AV_SCHEDULED
static uint32_t av_present_id;
static int av_offer_frame(const uint8_t *pixels);
#endif

static int words(const uint32_t *p,size_t n)
{
    uint8_t buffer[128];size_t i;
    if(n>sizeof buffer/4)return -1;
    for(i=0;i<n;i++){
        uint32_t v=p[i];
        buffer[4*i]=(uint8_t)v;buffer[4*i+1]=(uint8_t)(v>>8);
        buffer[4*i+2]=(uint8_t)(v>>16);buffer[4*i+3]=(uint8_t)(v>>24);
    }
    return r02e_write(buffer,n*4);
}
static int canaries(void)
{
    size_t i;unsigned row;
    for(i=0;i<FR_BYTES;i++)if(front[i]!=0x37)return -1;
    for(i=0;i<OFFSET;i++)if(stage[i]!=0xa5)return -1;
    for(row=0;row<H;row++)
        for(i=W*2u;i<SP;i++)if(stage[OFFSET+(size_t)row*SP+i]!=0xa5)return -1;
    for(i=OFFSET+SP*H;i<ST_BYTES;i++)if(stage[i]!=0xa5)return -1;
    return 0;
}
/* Capture candidate active pixels while the test model still marks the
 * staging allocation mapped. For published frames this is the independently
 * modeled current front, before hand-back. For skipped frames it is only
 * a sealed candidate, explicitly not visible. */
static int capture(const struct r02y_model *m,const uint8_t *pixels,unsigned published)
{
    const uint8_t *visible;
    unsigned row;
    if(!m->mapped || !m->marked_complete || !m->bound || canaries())return -1;
    if(published){
        if(m->front_token!=m->stage.key.token)return -1;
        visible=m->stage.base;
    }else{
        if(m->front_token!=m->front.key.token)return -1;
        visible=m->stage.base;
    }
    if(r02e_write(pixels,N*3u/2u))return -1;
    for(row=0;row<H;row++)
        if(r02e_write(visible+OFFSET+(size_t)row*SP,W*2u))return -1;
    return 0;
}
static int present(u8 *pixels)
{
    struct mid_gf_pipeline p;
    struct r02y_model m;
    struct mid_sync_observation o;
    struct mid_sync_completion c;
    unsigned frame_index=frames;
#ifdef R02AV_SCHEDULED
    frame_index=av_present_id-1u;
#endif
    uint32_t generation=frame_index+1;
#ifdef R02AS_SESSION
    generation+=session_generation_base;
#endif
    struct mid_mem_desc f={{1,2,10,W,H,MID_GF_ARGB1555_LE},front,FR_BYTES,OFFSET,FP,1,MID_MEM_VERIFIED_EXTENT,0};
    struct mid_mem_desc s={{1,2,11,W,H,MID_GF_ARGB1555_LE},stage,ST_BYTES,OFFSET,SP,generation,MID_MEM_VERIFIED_EXTENT,1};
    struct mid_plane y={pixels,N,W},u={pixels+N,N/4,W/2},v={pixels+N+N/4,N/4,W/2};
    unsigned early=R02Y_PRIORITY && (frame_index%5u)==2u;
    unsigned late=R02Y_PRIORITY && (frame_index%5u)==3u;
    if(!retired_previous)return 40;
    retired_previous=0;
    memset(&p,0,sizeof p);memset(stage,0xa5,ST_BYTES);
    r02y_model_init(&m,&f,&s,generation,generation+99);
    o=r02y_observe(&m);if(mid_pipe_init(&p,&f,&s,&o))return 41;
    o=r02y_observe(&m);if(mid_pipe_prepare(&p,m.frame,m.context,m.candidate_tag,&o))return 42;
    if(r02y_bind(&m,&p)||mid_pipe_bind_report(&p,s.generation,m.context,0,m.bound))return 43;
    o=r02y_observe(&m);
    if(mid_pipe_render(&p,&o,y,u,v,MID_BT601,BAND,scratch,W*2u*BAND,0,0))return 44;
    if(canaries()||r02y_finish(&m,&p))return 45;
    c=r02y_completion(&m);if(mid_pipe_finish(&p,0,&c))return 46;
    if(early){
        m.priority=1;o=r02y_observe(&m);
        if(mid_pipe_stop(&p,&o)||p.phase!=MID_PIPE_RESTORED)return 47;
        if(capture(&m,pixels,0))return 59;
        skips++;
    }else{
        o=r02y_observe(&m);if(mid_pipe_authorize_update(&p,&o))return 48;
        if(r02y_update(&m,&p,1)||mid_pipe_update_report(&p,0))return 49;
        if(late){m.priority=1;priority_visible++;}
        o=r02y_observe(&m);
        if(mid_pipe_confirm_front(&p,&o)||p.phase!=MID_PIPE_VISIBLE ||
           m.front_token!=s.key.token||m.tag!=m.candidate_tag||canaries())return 50;
        publishes++;
        if(capture(&m,pixels,1))return 59;
        o=r02y_observe(&m);if(mid_pipe_stop(&p,&o)||p.phase!=MID_PIPE_RESTORE_AUTH)return 51;
        if(r02y_restore(&m,&p,1)||mid_pipe_restore_report(&p,0))return 52;
        o=r02y_observe(&m);if(mid_pipe_confirm_restore(&p,&o))return 53;
        restores++;
    }
    o=r02y_observe(&m);if(mid_pipe_authorize_unbind(&p,&o))return 54;
    if(r02y_unbind(&m,&p,1)||mid_pipe_unbind_report(&p,s.generation,m.context,0,!m.bound))return 55;
    if(canaries())return 56;
    o=r02y_observe(&m);if(mid_pipe_authorize_release(&p,&o))return 56;
    if(r02y_release(&m,&p,1)||mid_pipe_release_report(&p,s.generation,0,!m.mapped))return 57;
    if(p.phase!=MID_PIPE_RETIRED||p.memory.phase!=MID_MEM_RETIRED||
       p.sync.phase!=MID_SYNC_RETIRED||m.front_token!=f.key.token||
       m.tag!=m.original_tag||m.bound||m.mapped||m.pending||
       m.binds!=1||m.updates!=!early||m.restores!=!early||m.unbinds!=1||m.releases!=1)return 58;
    retired_previous=1;
    {
        uint32_t record[]={frame_index,(uint32_t)!early,early,late,m.binds,m.updates,m.restores,
                           m.unbinds,m.releases,m.front_token,s.generation,m.lease};
        if(words(record,sizeof record/sizeof record[0]))return 59;
    }
    return 0;
}
static int drain(void)
{
    u32 id,idr,errors;u8 *p;
    while((p=h264bsdNextOutputPicture(&decoder,&id,&idr,&errors))!=0){
        int rc;
        if(errors||h264bsdPicWidth(&decoder)*16u!=W||
           h264bsdPicHeight(&decoder)*16u!=H||frames>=frame_limit)return 21;
#ifdef R02AV_SCHEDULED
        rc=av_offer_frame(p);if(rc)return rc;
#else
        rc=present(p);if(rc)return rc;
#endif
        frames++;
    }
    return 0;
}
#ifndef R02AS_SESSION
static int trailer(void)
{
    struct r02e_arena_stats a=r02e_stats();
    uint32_t fields[]={0x59323052u,1u,R02Y_PRIORITY,frames,publishes,skips,restores,priority_visible,
        (uint32_t)a.capacity,(uint32_t)a.peak_live,(uint32_t)a.reserved,(uint32_t)a.live,
        (uint32_t)a.live_blocks,(uint32_t)a.allocations,(uint32_t)a.failures,(uint32_t)a.faults,
        (uint32_t)sizeof(void*),(uint32_t)sizeof(size_t),FR_BYTES,ST_BYTES,W*2u*BAND,
        (uint32_t)r02e_fixture_len};
    if(a.live||a.live_blocks||a.failures||a.faults)return 31;
    return words(fields,sizeof fields/sizeof fields[0])?32:0;
}
#endif /* !R02AS_SESSION */
#ifdef R02AR_STREAM
/* Complete raw NAL records are decoded synchronously from the adapter's
 * separate mutable work area. On zero consumption the pinned decoder
 * explicitly requests the SAME buffer and length; do not copy it again. */
static int decode_nal(void *context, uint8_t *p, size_t bytes)
{
    u32 used,status;unsigned stalls=0;int rc;
    (void)context;
    do {
        used=0;
        status=h264bsdDecode(&decoder,p,(u32)bytes,nal_id,&used);
        if(used && used!=(u32)bytes)return 61;
        if(!used){if(++stalls>4)return 62;same_address_retries++;}
        if(status==H264BSD_HDRS_RDY){
            if(h264bsdPicWidth(&decoder)*16u!=W||h264bsdPicHeight(&decoder)*16u!=H||
               h264bsdProfile(&decoder)!=66||h264bsdVideoRange(&decoder))return 63;
        }else if(status==H264BSD_PIC_RDY){
            nal_id++;if((rc=drain())!=0)return rc;
        }else if(status!=H264BSD_RDY)return 64;
    }while(!used);
    return 0;
}
static int stream_guards(const uint8_t *r, const uint8_t *w)
{
    size_t i;
    for(i=0;i<R02AR_GUARD;i++){
        if(r[i]!=0xa5||r[R02AR_GUARD+R02AR_CAP+i]!=0xa5||
           w[i]!=0xa5||w[R02AR_GUARD+R02AR_CAP+MID_NAL_PADDING+i]!=0xa5)return -1;
    }
    return 0;
}
#ifdef R02AS_SESSION
#ifdef R02AV_SCHEDULED
#include "r02av_scheduled.inc"
#elif defined(R02AT_ENDURANCE)
#include "r02at_endurance.inc"
#else
#include "r02as_session_case.inc"
#endif
#else
int smoke_main(void)
{
    uint8_t *r=0,*w=0;size_t pos=0,n;int rc=0,initialized=0;
    if(!r02e_fixture_len||r02e_fixture_len>MAX_INPUT||
       !r02ar_wire_len||r02ar_wire_len>2u*MAX_INPUT)return 11;
    r=r02e_alloc(R02AR_CAP+2u*R02AR_GUARD);
    w=r02e_alloc(R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    scratch=r02e_alloc(W*2u*BAND);
    front=r02e_alloc(FR_BYTES);stage=r02e_alloc(ST_BYTES);
    if(!r||!w||!scratch||!front||!stage){rc=12;goto cleanup;}
    memset(r,0xa5,R02AR_CAP+2u*R02AR_GUARD);
    memset(w,0xa5,R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    memset(front,0x37,FR_BYTES);
    if(h264bsdInit(&decoder,1)){rc=13;goto cleanup;}
    initialized=1;
    if(mid_nal_init(&nal_stream,r+R02AR_GUARD,R02AR_CAP,
                   w+R02AR_GUARD,R02AR_CAP+MID_NAL_PADDING,decode_nal,0)||
       mid_nal_begin(&nal_stream,1)){rc=65;goto cleanup;}
    while(pos<r02ar_wire_len){
        n=R02AR_FRAGMENT ? MID_STREAM_MAX_CHUNK : 1u;
        if(n>r02ar_wire_len-pos)n=r02ar_wire_len-pos;
        if(mid_nal_feed(&nal_stream,1,r02ar_wire+pos,n)){rc=66;goto cleanup;}
        feed_calls++;
        pos+=n;
    }
    /* Never flush an incomplete/poisoned upstream stream. */
    if(mid_nal_end(&nal_stream,1)||stream_guards(r,w)){rc=67;goto cleanup;}
    h264bsdFlushBuffer(&decoder);if((rc=drain())!=0)goto cleanup;
    if(frames!=EXPECTED||!retired_previous||!same_address_retries){rc=18;goto cleanup;}
cleanup:
    if(initialized)h264bsdShutdown(&decoder);
    if(r&&w&&initialized&&stream_guards(r,w))rc=68;
    r02e_free(r);r02e_free(w);r02e_free(scratch);r02e_free(front);r02e_free(stage);
    if(rc)return rc;
    rc=trailer();if(rc)return rc;
    {
        uint32_t fields[]={0x52413230u,1u,R02AR_FRAGMENT,(uint32_t)r02ar_wire_len,
           (uint32_t)nal_stream.records,(uint32_t)nal_stream.payload_bytes,
           (uint32_t)nal_stream.max_payload,feed_calls,R02AR_CAP,
           R02AR_CAP+MID_NAL_PADDING,same_address_retries,2u*R02AR_GUARD*2u};
        return words(fields,sizeof fields/sizeof fields[0])?69:0;
    }
}
#endif /* !R02AS_SESSION */
#else
int smoke_main(void)
{
    u8 *bytes=0;u32 pos=0,used=0,id=0,status;
    unsigned stall=0;int rc=0,initialized=0;
    if(!r02e_fixture_len||r02e_fixture_len>MAX_INPUT)return 11;
    scratch=r02e_alloc(W*2u*BAND);bytes=r02e_alloc(r02e_fixture_len+64);
    front=r02e_alloc(FR_BYTES);stage=r02e_alloc(ST_BYTES);
    if(!scratch||!bytes||!front||!stage){rc=12;goto cleanup;}
    memset(front,0x37,FR_BYTES);memcpy(bytes,r02e_fixture,r02e_fixture_len);
    memset(bytes+r02e_fixture_len,0,64);
    if(h264bsdInit(&decoder,1)){rc=13;goto cleanup;}
    initialized=1;
    while(pos<(u32)r02e_fixture_len){
        used=0;status=h264bsdDecode(&decoder,bytes+pos,(u32)r02e_fixture_len-pos,id,&used);
        if(used>(u32)r02e_fixture_len-pos){rc=14;goto cleanup;}
        if(!used){if(++stall>4){rc=15;goto cleanup;}}else stall=0;
        pos+=used;
        if(status==H264BSD_HDRS_RDY){
            if(h264bsdPicWidth(&decoder)*16u!=W||h264bsdPicHeight(&decoder)*16u!=H||
               h264bsdProfile(&decoder)!=66||h264bsdVideoRange(&decoder)){rc=16;goto cleanup;}
        }else if(status==H264BSD_PIC_RDY){
            id++;if((rc=drain())!=0)goto cleanup;
        }else if(status!=H264BSD_RDY){rc=17;goto cleanup;}
    }
    h264bsdFlushBuffer(&decoder);if((rc=drain())!=0)goto cleanup;
    if(frames!=EXPECTED||!retired_previous){rc=18;goto cleanup;}
cleanup:
    if(initialized)h264bsdShutdown(&decoder);
    /* Process-private RAM teardown only. Not a physical recovery operation;
     * a blocked model must never continue decoding/presenting another frame. */
    r02e_free(bytes);r02e_free(scratch);r02e_free(front);r02e_free(stage);
    if(rc)return rc;
    return trailer();
}
#endif /* R02AR_STREAM */
#ifdef R02E_HOST
int main(void){return smoke_main();}
#endif
