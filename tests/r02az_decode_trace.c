/* R02AZ: decode trusted generated media + allocation trace only.
 * Not an application, a QNX test, renderer, live parser or USB transport. */
#include "r02az_alloc.h"
#include "sh4/decoder/arena.h"
#include "sh4/decoder/io.h"
#include "../src/mid_nal_stream.h"
#include "h264bsd_decoder.h"
#include <stdint.h>
#include <string.h>

#define WIDTH 800u
#define HEIGHT 480u
#define FRAME_BYTES (WIDTH*HEIGHT*3u/2u)
#define FRAMES 30u
#define SESSIONS 2u
#define CAP 65536u
#define GUARD 16u
#define MAX_EVENTS 256u
#define FIELD_COUNT 10u
#define BASELINE 2361056u
#define ARENA_CAP 5242880u
extern const uint8_t r02ar_wire[];
extern const size_t r02ar_wire_len;
extern const size_t r02e_fixture_len;

struct live_alloc {void *p; uint32_t id; size_t size;};
static struct live_alloc active[MAX_EVENTS];
static uint32_t events[MAX_EVENTS][FIELD_COUNT];
static unsigned used, next_id, trace_error;
static storage_t decoder;
static struct mid_nal_stream stream;
static unsigned frames,nal_id;

static void event(unsigned op,unsigned id,unsigned site,unsigned line,size_t size)
{
    struct r02e_arena_stats a=r02e_stats();
    uint32_t fields[FIELD_COUNT]={op,id,site,line,(uint32_t)size,(uint32_t)a.live,
        (uint32_t)a.peak_live,(uint32_t)a.reserved,(uint32_t)a.live_blocks,(uint32_t)a.allocations};
    if(used>=MAX_EVENTS||size>UINT32_MAX||a.failures||a.faults){trace_error=1;return;}
    memcpy(events[used++],fields,sizeof fields);
}

void *r02az_alloc(size_t n,unsigned site,unsigned line)
{
    void *p;
    unsigned i;
    if(trace_error||used>=MAX_EVENTS||n>UINT32_MAX){trace_error=1;return 0;}
    if(!n)n=1;
    for(i=0;i<MAX_EVENTS&&active[i].p;i++){}
    if(i==MAX_EVENTS){trace_error=1;return 0;}
    p=r02e_alloc(n);
    if(!p){trace_error=1;return 0;}
    active[i].p=p;active[i].size=n;active[i].id=++next_id;
    event(1,active[i].id,site,line,n);
    return p;
}

void r02az_free(void *p,unsigned site,unsigned line)
{
    unsigned i;
    if(!p)return;
    for(i=0;i<MAX_EVENTS;i++)if(active[i].p==p)break;
    if(i==MAX_EVENTS){trace_error=1;return;}
    r02e_free(p);
    event(2,active[i].id,site,line,active[i].size);
    active[i].p=0;
}

static int words(const uint32_t *p,size_t n)
{
    uint8_t b[FIELD_COUNT*4u];size_t i;
    if(n>FIELD_COUNT)return -1;
    for(i=0;i<n;i++){
        uint32_t v=p[i];b[4*i]=(uint8_t)v;b[4*i+1]=(uint8_t)(v>>8);
        b[4*i+2]=(uint8_t)(v>>16);b[4*i+3]=(uint8_t)(v>>24);
    }
    return r02e_write(b,n*4u);
}

static int drain(void)
{
    u32 id,is_idr,errors;u8 *p;
    while((p=h264bsdNextOutputPicture(&decoder,&id,&is_idr,&errors))!=0){
        if(errors||h264bsdPicWidth(&decoder)*16u!=WIDTH||
           h264bsdPicHeight(&decoder)*16u!=HEIGHT||frames>=FRAMES)return -1;
        if(r02e_write(p,FRAME_BYTES))return -1;
        frames++;
    }
    return 0;
}

static int consume(void *ctx,uint8_t *p,size_t n)
{
    u32 used_bytes,status;unsigned stalls=0;
    (void)ctx;
    do {
        used_bytes=0;
        status=h264bsdDecode(&decoder,p,(u32)n,nal_id,&used_bytes);
        if(used_bytes&&used_bytes!=(u32)n)return -1;
        if(!used_bytes&&++stalls>4)return -1;
        if(status==H264BSD_HDRS_RDY){
            if(h264bsdPicWidth(&decoder)*16u!=WIDTH||h264bsdPicHeight(&decoder)*16u!=HEIGHT||
               h264bsdProfile(&decoder)!=66||h264bsdVideoRange(&decoder))return -1;
        }else if(status==H264BSD_PIC_RDY){nal_id++;if(drain())return -1;}
        else if(status!=H264BSD_RDY)return -1;
    }while(!used_bytes);
    return trace_error?-1:0;
}

static int check_range(const uint8_t *p,size_t n)
{
    size_t i;for(i=0;i<n;i++)if(p[i]!=0xa5)return -1;
    return 0;
}

int smoke_main(void)
{
    /* Reserve the same six persistent sizes as prior scheduled fixture.
     * Only the guarded receive and mutable NAL buffers are used for decoding;
     * scratch, front, stage, owned slot are touched sentinel reservations,
     * NOT actual GF surfaces, rendering or scheduler execution. */
    const size_t sizes[]={CAP+2u*GUARD,CAP+MID_NAL_PADDING+2u*GUARD,
        25600u,798752u,829472u,FRAME_BYTES+2u*GUARD};
    uint8_t *buf[6]={0};unsigned i,session;
    struct r02e_arena_stats a;int rc=0;
    if(!r02e_fixture_len||r02e_fixture_len>8u*1024u*1024u||
       !r02ar_wire_len||r02ar_wire_len>16u*1024u*1024u)return 11;
    for(i=0;i<6;i++){
        buf[i]=r02az_alloc(sizes[i],0,__LINE__);
        if(!buf[i]){rc=12;goto cleanup;}
        memset(buf[i],0xa5,sizes[i]);
    }
    a=r02e_stats();
    if(a.live!=BASELINE||a.live_blocks!=6||a.capacity!=ARENA_CAP){rc=13;goto cleanup;}
    for(session=1;session<=SESSIONS;session++){
        size_t pos=0;
        frames=nal_id=0;
        if(h264bsdInit(&decoder,1)){rc=14;goto cleanup;}
        if(mid_nal_init(&stream,buf[0]+GUARD,CAP,buf[1]+GUARD,CAP+MID_NAL_PADDING,consume,0)||
           mid_nal_begin(&stream,session)){rc=15;goto shutdown;}
        while(pos<r02ar_wire_len){
            size_t n=(pos%2)?4093u:257u;
            if(n>r02ar_wire_len-pos)n=r02ar_wire_len-pos;
            if(mid_nal_feed(&stream,session,r02ar_wire+pos,n)){rc=16;goto shutdown;}
            pos+=n;
        }
        if(mid_nal_end(&stream,session)){rc=17;goto shutdown;}
        h264bsdFlushBuffer(&decoder);
        if(drain()||frames!=FRAMES){rc=18;goto shutdown;}
shutdown:
        h264bsdShutdown(&decoder);
        if(rc)goto cleanup;
        if(check_range(buf[0],GUARD)||check_range(buf[0]+GUARD+CAP,GUARD)||
           check_range(buf[1],GUARD)||check_range(buf[1]+GUARD+CAP+MID_NAL_PADDING,GUARD)){
            rc=19;goto cleanup;
        }
        for(i=2;i<6;i++)if(check_range(buf[i],sizes[i])){rc=19;goto cleanup;}
        a=r02e_stats();
        if(trace_error||a.live!=BASELINE||a.live_blocks!=6||a.failures||a.faults){rc=20;goto cleanup;}
        event(3,session,0,0,0);
    }
cleanup:
    for(i=0;i<6;i++)r02az_free(buf[i],0,__LINE__);
    a=r02e_stats();
    if(rc)return rc;
    if(trace_error||a.live||a.live_blocks||a.failures||a.faults)return 21;
    {
        uint32_t header[]={0x5a413052u,1u,FRAMES*SESSIONS,SESSIONS,
            (uint32_t)sizeof(void*),(uint32_t)a.capacity,used,next_id,BASELINE,FIELD_COUNT};
        if(words(header,FIELD_COUNT))return 22;
    }
    for(i=0;i<used;i++)if(words(events[i],FIELD_COUNT))return 23;
    return 0;
}

#ifdef R02E_HOST
int main(void){return smoke_main();}
#endif
