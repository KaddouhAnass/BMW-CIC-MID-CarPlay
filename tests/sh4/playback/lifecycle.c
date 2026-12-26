/* Fixture-only decoded frame lifecycle test. No QNX, graphics or vehicle I/O.
 * Record = 12 little-endian u32 metadata + decoded YUV + visible mock front.
 * Normal and fault schedules use a deterministic, synthetic clock. */
#include "../../../src/mid_playback.h"
#ifdef R02S_MOCK_GF
#include "../../../src/mid_mock_gf.h"
#endif
#include "h264bsd_decoder.h"
#include "../decoder/arena.h"
#include "../decoder/io.h"
#include <string.h>
#include <stdint.h>
#define W 800u
#define H 480u
#define N (W*H)
#define BAND 16u
#define PACKED (N*2u)
#ifdef R02S_MOCK_GF
#define FRONT_PITCH 1664u
#define STAGE_PITCH 1728u
#endif
#define EXPECTED 30u
#define MAX_INPUT (8u*1024u*1024u)
#ifndef R02F_FAULTS
#error R02F_FAULTS must be 0 or 1
#endif
extern const uint8_t r02e_fixture[];
extern const size_t r02e_fixture_len;
static storage_t decoder;
static unsigned frames;
static uint8_t *scratch;
static struct mid_presenter presenter;
static struct mid_playback playback;
struct mock {
    uint8_t *front,*stage,*old_front;
#ifdef R02S_MOCK_GF
    struct mid_mock_gf gf;
#endif
    uint64_t now;
    unsigned current,front_id,owned,next,broken;
    unsigned begins,writes,commits,aborts,checks,frame_writes,frame_checks;
    unsigned fail_begin,fail_write,fail_commit,fail_abort,cancel_at;
};
static struct mock m;

static int invariant(struct mock *x)
{
    if(!x->owned || x->front!=x->old_front || x->front==x->stage){
        x->broken=1;return -1;
    }
    return 0;
}
static int begin(void *ctx,unsigned w,unsigned h)
{
    struct mock *x=ctx;
    x->begins++;x->now++;
    if(x->owned || !x->front || !x->stage || w!=W || h!=H){x->broken=1;return -1;}
#ifdef R02S_MOCK_GF
    x->gf.faults=x->fail_begin?MID_MOCK_FAIL_BEGIN:0;
    if(mid_mock_gf_ops.begin(&x->gf,w,h))return -1;
#else
    if(x->fail_begin)return -1;
#endif
    x->old_front=x->front;x->next=0;x->owned=1;
    return 0;
}
static int write_rows(void *ctx,unsigned first,unsigned rows,const uint8_t *p,size_t pitch)
{
    struct mock *x=ctx;
    x->writes++;x->frame_writes++;
    if(x->frame_writes%10u==0)x->now++;
    if(invariant(x) || first!=x->next || first>H || rows>H-first || !rows || pitch!=W*2u){
        x->broken=1;return -1;
    }
#ifdef R02S_MOCK_GF
    x->gf.faults=x->frame_writes==x->fail_write?MID_MOCK_FAIL_WRITE:0;
    x->gf.fail_write_at=first;
    if(mid_mock_gf_ops.write(&x->gf,first,rows,p,pitch))return -1;
#else
    if(x->frame_writes==x->fail_write)return -1;
    memcpy(x->stage+(size_t)first*pitch,p,(size_t)rows*pitch);
#endif
    x->next+=rows;
    return 0;
}
static int commit(void *ctx)
{
    struct mock *x=ctx;uint8_t *old;
    x->commits++;x->now++;
    if(invariant(x)||x->next!=H){x->broken=1;return -1;}
#ifdef R02S_MOCK_GF
    x->gf.faults=x->fail_commit?MID_MOCK_FAIL_VSYNC:0;
    if(mid_mock_gf_ops.commit(&x->gf))return -1;
    old=x->front;x->front=x->gf.front.pixels;x->stage=x->gf.staging.pixels;
    if(x->stage!=old){x->broken=1;return -1;}
#else
    if(x->fail_commit)return -1;
    old=x->front;x->front=x->stage;x->stage=old;
#endif
    x->front_id=x->current;x->owned=0;return 0;
}
static int abort_frame(void *ctx)
{
    struct mock *x=ctx;
    x->aborts++;x->now++;
    if(invariant(x))return -1;
#ifdef R02S_MOCK_GF
    x->gf.faults=x->fail_abort?MID_MOCK_FAIL_ABORT:0;
    if(mid_mock_gf_ops.abort(&x->gf))return -1;
#else
    if(x->fail_abort)return -1;
#endif
    x->owned=0;return 0;
}
static int cancelled(void *ctx)
{
    struct mock *x=ctx;
    x->checks++;x->frame_checks++;
    return x->frame_checks==x->cancel_at;
}
static int clock_ms(void *ctx,uint64_t *now)
{
    struct mock *x=ctx;*now=x->now;return 0;
}
static const struct mid_surface_ops ops={begin,write_rows,commit,abort_frame,cancelled};
static int write_u32(const uint32_t *fields,size_t n)
{
    uint8_t buf[128];size_t i;
    if(n>sizeof buf/4)return -1;
    for(i=0;i<n;i++){
        uint32_t v=fields[i];buf[4*i]=(uint8_t)v;buf[4*i+1]=(uint8_t)(v>>8);
        buf[4*i+2]=(uint8_t)(v>>16);buf[4*i+3]=(uint8_t)(v>>24);
    }
    return r02e_write(buf,n*4);
}
#ifdef R02S_MOCK_GF
/* Compare padding on both allocations after every offered image and write
 * only active pixels to the existing independent R02F byte oracle. */
static int check_padding(const struct mid_mock_surface *s)
{
    unsigned r;size_t col;
    for(r=0;r<H;r++)
        for(col=W*2u;col<s->pitch;col++)
            if(s->pixels[(size_t)r*s->pitch+col]!=0xa5)return -1;
    return 0;
}
static int write_front(void)
{
    unsigned r;
    if(m.gf.owned!=m.owned || m.gf.blocked!=presenter.blocked ||
       m.gf.front.pixels!=m.front || m.gf.staging.pixels!=m.stage ||
       m.gf.commits!=playback.stats.presented ||
       check_padding(&m.gf.front)||check_padding(&m.gf.staging))
        return -1;
    for(r=0;r<H;r++)
        if(r02e_write(m.gf.front.pixels+r*m.gf.front.pitch,W*2u))return -1;
    return 0;
}
#endif
static int present(u8 *p)
{
    const unsigned i=frames;
    uint64_t pts=(uint64_t)(i%15u)*1000u/30u;
    uint64_t due=1000u+(i>=15u?500u:0u)+pts;
    unsigned b=m.begins,w=m.writes,c=m.commits,a=m.aborts,k=m.checks;
    uint64_t total=playback.stats.attempt_ms_total;
    unsigned early=(i==2||i==22);
    int rc;
    struct mid_plane y={p,N,W},u={p+N,N/4,W/2},v={p+N+N/4,N/4,W/2};
    m.current=i;m.frame_writes=0;m.frame_checks=0;
    m.fail_begin=m.fail_write=m.fail_commit=m.fail_abort=m.cancel_at=0;
    if(R02F_FAULTS) {
        if(i==6)m.cancel_at=1;
        if(i==8)m.cancel_at=9;
        if(i==11)m.cancel_at=32;
        if(i==13)m.fail_begin=1;
        if(i==15)m.fail_write=12;
        if(i==17)m.fail_commit=1;
        if(i==25){m.fail_write=3;m.fail_abort=1;}
    }
    if(i==0 || i==15) {
        if(m.now>due)return 41;
        m.now=due;
        if(mid_playback_begin_epoch(&playback,0))return 42;
    }
    {
        uint64_t start=early?due-2u:due;
        if(R02F_FAULTS && (i==4||i==9))start=due+13u;
        if(i==20)start=due+12u; /* admitted exactly at budget, completes late */
        if(m.now>start)return 43;
        m.now=start;
    }
    rc=mid_playback_offer(&playback,pts,y,u,v,W,H,MID_BT601,BAND,scratch,W*2u*BAND);
    if(early) {
        if(rc!=MID_PLAY_EARLY)return 44;
        m.now=due;
        rc=mid_playback_offer(&playback,pts,y,u,v,W,H,MID_BT601,BAND,scratch,W*2u*BAND);
    }
    if(m.broken)return 45;
    {
        uint32_t record[]={i,(uint32_t)rc,early,(uint32_t)playback.stats.epochs,
            m.front_id,m.begins-b,m.writes-w,m.commits-c,m.aborts-a,m.checks-k,
            (uint32_t)(playback.stats.attempt_ms_total-total),
            m.owned|(presenter.blocked<<1)};
        if(write_u32(record,sizeof record/sizeof record[0]) ||
           r02e_write(p,N*3/2) ||
#ifdef R02S_MOCK_GF
           write_front()
#else
           r02e_write(m.front,PACKED)
#endif
           )return 46;
    }
    return 0;
}
static int drain(void)
{
    u32 id,idr,errors;u8 *p;
    while((p=h264bsdNextOutputPicture(&decoder,&id,&idr,&errors))!=0){
        int rc;
        if(errors || h264bsdPicWidth(&decoder)*16u!=W ||
           h264bsdPicHeight(&decoder)*16u!=H || frames>=EXPECTED)return 21;
        if((rc=present(p))!=0)return rc;
        frames++;
    }
    return 0;
}
static int trailer(void)
{
    struct r02e_arena_stats a=r02e_stats();
    struct mid_playback_stats s=playback.stats;
    uint32_t data[]={0x31463252u,2u,R02F_FAULTS,frames,(uint32_t)r02e_fixture_len,
        (uint32_t)s.attempts,(uint32_t)s.timed_attempts,(uint32_t)s.presented,
        (uint32_t)s.late,(uint32_t)s.early,(uint32_t)s.cancelled,(uint32_t)s.failed,
        (uint32_t)s.blocked,(uint32_t)s.timing_errors,(uint32_t)s.epochs,
        (uint32_t)s.attempt_ms_total,(uint32_t)s.attempt_ms_max,
        (uint32_t)s.late_commits,(uint32_t)s.max_commit_lateness_ms,
        (uint32_t)a.peak_live,(uint32_t)a.reserved,(uint32_t)a.capacity,
        (uint32_t)a.live,(uint32_t)a.live_blocks,(uint32_t)a.allocations,
        (uint32_t)a.failures,(uint32_t)a.faults,sizeof(void*),sizeof(size_t),
        (uint32_t)presenter.blocked};
    if(a.live||a.live_blocks||a.failures||a.faults)return 31;
    return write_u32(data,sizeof data/sizeof data[0])?32:0;
}
int smoke_main(void)
{
    u8 *bytes=0;u32 pos=0,used=0,id=0,status;
    unsigned stall=0;int rc=0,initialized=0;
    if(!r02e_fixture_len||r02e_fixture_len>MAX_INPUT)return 11;
    scratch=r02e_alloc(W*2u*BAND);
    bytes=r02e_alloc(r02e_fixture_len+64);
#ifdef R02S_MOCK_GF
    m.front=r02e_alloc(FRONT_PITCH*H);m.stage=r02e_alloc(STAGE_PITCH*H);
    if(!scratch||!bytes||!m.front||!m.stage){rc=12;goto cleanup;}
    memset(m.front,0xa5,FRONT_PITCH*H);memset(m.stage,0xa5,STAGE_PITCH*H);
    {
        struct mid_mock_surface a={m.front,FRONT_PITCH*H,FRONT_PITCH,W,H,MID_MOCK_ARGB1555_LE};
        struct mid_mock_surface b={m.stage,STAGE_PITCH*H,STAGE_PITCH,W,H,MID_MOCK_ARGB1555_LE};
        if(mid_mock_gf_init(&m.gf,&a,&b)){rc=12;goto cleanup;}
    }
#else
    m.front=r02e_alloc(PACKED);m.stage=r02e_alloc(PACKED);
    if(!scratch||!bytes||!m.front||!m.stage){rc=12;goto cleanup;}
    memset(m.front,0xa5,PACKED);
#endif
    m.front_id=UINT32_MAX;
    memcpy(bytes,r02e_fixture,r02e_fixture_len);memset(bytes+r02e_fixture_len,0,64);
    if(mid_presenter_init(&presenter,&ops,&m) ||
        mid_playback_init(&playback,&presenter,clock_ms,&m,12)){rc=19;goto cleanup;}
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
    h264bsdFlushBuffer(&decoder);
    if((rc=drain())!=0)goto cleanup;
    if(frames!=EXPECTED){rc=18;goto cleanup;}
    /* A reset is NOT recovery: a failed abort must still block a new epoch. */
    if(R02F_FAULTS && mid_playback_begin_epoch(&playback,0)!=MID_PRESENT_RECOVERY_REQUIRED){
        rc=47;goto cleanup;
    }
cleanup:
    if(initialized)h264bsdShutdown(&decoder);
    /* Private RAM mock teardown, not a physical backend recovery operation. */
    r02e_free(bytes);r02e_free(scratch);r02e_free(m.front);r02e_free(m.stage);
    if(rc)return rc;
    return trailer();
}
#ifdef R02E_HOST
int main(void){return smoke_main();}
#endif

