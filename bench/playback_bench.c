/* Native-lab READY source, NOT a flash image. Only an embedded synthetic
 * stream can be decoded. Two RAM mock surfaces by default; optional
 * digest-only sink retains no pixels. No device/GF or vehicle I/O.
 * Throughput isolates decode/drain/staged conversion/hash timing; paced
 * uses actual POSIX monotonic clock and bounded waits with R02F scheduler. */
#define _POSIX_C_SOURCE 200112L
#if defined(__QNXNTO__) && !defined(_QNX_SOURCE)
#define _QNX_SOURCE 1
#endif
#include "../src/mid_playback.h"
#include "../src/mid_posix_clock.h"
#include "../tests/sh4/decoder/arena.h"
#include "h264bsd_decoder.h"
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
#ifdef MID_REQUIRE_QNX_TARGET
#if !defined(__QNXNTO__) || !defined(__SH4__) || !defined(__LITTLEENDIAN__)
#error Requires native QNX little-endian SH4 compiler
#endif
#define MID_REQUIRE_32BIT 1
#endif
#ifdef MID_REQUIRE_32BIT
typedef char ptr32[(sizeof(void*)==4)?1:-1];
typedef char size32[(sizeof(size_t)==4)?1:-1];
#endif
#define W 800u
#define H 480u
#define N (W*H)
#define PACKED (N*2u)
#ifndef MID_BENCH_BAND
#define MID_BENCH_BAND 16u
#endif
#if MID_BENCH_BAND < 2 || MID_BENCH_BAND > 480 || (MID_BENCH_BAND & 1)
#error MID_BENCH_BAND must be even and between 2 and 480
#endif
#define BAND MID_BENCH_BAND
#define FRAMES 30u
#define NS_PER_MS UINT64_C(1000000)
#define MAX_INPUT (8u*1024u*1024u)
extern const uint8_t r02g_fixture[];
extern const size_t r02g_fixture_len;
extern const uint32_t r02g_yuv_fnv[FRAMES],r02g_packed_fnv[FRAMES];
extern const char r02g_fixture_name[];
#ifdef MID_BENCH_DIGEST_ONLY
#include "../src/mid_digest_sink.h"
#define MOCK_SURFACE_BYTES 0u
#else
#define MOCK_SURFACE_BYTES (2u*PACKED)
struct mock {
    uint8_t *front,*stage;
    unsigned owned,next,commits;
};
#endif
struct bench {
#ifdef MID_BENCH_DIGEST_ONLY
    struct mid_digest_sink m;
#else
    struct mock m;
#endif
    struct mid_presenter presenter;
    struct mid_playback playback;
    uint8_t *scratch;
    uint32_t front_hash;
    unsigned paced,frames,presented,late;
    uint64_t decode_ns,drain_ns,present_ns,admission_ns,hash_ns,wait_ns,wall_ns;
};
static storage_t decoder;
static struct bench b;
static uint32_t hash32(const uint8_t *p,size_t n)
{
    uint32_t h=UINT32_C(2166136261);size_t i;
    for(i=0;i<n;i++)h=(h^p[i])*UINT32_C(16777619);
    return h;
}
static int elapsed(uint64_t start,uint64_t *sum)
{
    uint64_t end,d;
    if(mid_posix_now_ns(&end)||end<start)return -1;
    d=end-start;
    if(d>UINT64_MAX-*sum)return -1;
    *sum+=d;return 0;
}
#ifndef MID_BENCH_DIGEST_ONLY
static int begin(void *ctx,unsigned w,unsigned h)
{
    struct mock *m=ctx;
    if(m->owned||!m->front||!m->stage||m->front==m->stage||w!=W||h!=H)return -1;
    m->owned=1;m->next=0;return 0;
}
static int write_rows(void *ctx,unsigned first,unsigned rows,const uint8_t *p,size_t pitch)
{
    struct mock *m=ctx;
    if(!m->owned||first!=m->next||first>H||rows>H-first||!rows||pitch!=W*2u)return -1;
    memcpy(m->stage+(size_t)first*pitch,p,(size_t)rows*pitch);
    m->next+=rows;return 0;
}
static int commit(void *ctx)
{
    struct mock *m=ctx;uint8_t *old;
    if(!m->owned||m->next!=H)return -1;
    old=m->front;m->front=m->stage;m->stage=old;m->owned=0;m->commits++;return 0;
}
static int abort_frame(void *ctx)
{
    struct mock *m=ctx;
    if(!m->owned)return -1;
    m->owned=0;return 0;
}
static const struct mid_surface_ops ops={begin,write_rows,commit,abort_frame,0};
#else
#define ops mid_digest_ops
#endif
static uint32_t visible_hash(void)
{
#ifdef MID_BENCH_DIGEST_ONLY
    return b.m.front_digest;
#else
    return hash32(b.m.front,PACKED);
#endif
}
static int present(u8 *p)
{
    uint64_t start,pts=(uint64_t)b.frames*1000u/30u;
    unsigned tries;
    int rc=MID_PRESENT_INVALID;
    uint32_t h;
    struct mid_plane y={p,N,W},u={p+N,N/4,W/2},v={p+N+N/4,N/4,W/2};
    /* Independent per-frame verification is outside timed presentation.
       This cost still affects the paced deadlines, by design and disclosure. */
    if(mid_posix_now_ns(&start))return 41;
    h=hash32(p,N*3/2);
    if(elapsed(start,&b.hash_ns)||h!=r02g_yuv_fnv[b.frames])return 42;
    if(!b.paced) {
        if(mid_posix_now_ns(&start))return 43;
        rc=mid_present_frame(&b.presenter,y,u,v,W,H,MID_BT601,BAND,b.scratch,W*2u*BAND);
        if(elapsed(start,&b.present_ns))return 44;
    } else {
        for(tries=0;tries<8;tries++){
            if(mid_posix_now_ns(&start))return 43;
            rc=mid_playback_offer(&b.playback,pts,y,u,v,W,H,MID_BT601,BAND,b.scratch,W*2u*BAND);
            if(elapsed(start,rc==0?&b.present_ns:&b.admission_ns))return 44;
            if(rc!=MID_PLAY_EARLY)break;
            /* Wait/retry SAME borrowed picture before advancing decoder. */
            if(pts>UINT64_MAX-b.playback.wall_base||mid_posix_now_ns(&start))return 45;
            if(mid_posix_wait_until_ms(b.playback.wall_base+pts,1000u)||elapsed(start,&b.wait_ns))return 46;
        }
    }
    if(rc==0){b.front_hash=r02g_packed_fnv[b.frames];b.presented++;}
    else if(b.paced&&rc==MID_PLAY_LATE)b.late++;
    else return 47;
    if(b.m.owned||b.m.commits!=b.presented||b.presenter.blocked)return 48;
    if(mid_posix_now_ns(&start))return 49;
    h=visible_hash();
    if(elapsed(start,&b.hash_ns)||h!=b.front_hash)return 50;
    b.frames++;
    return 0;
}
static int drain(void)
{
    u32 id,idr,errors;u8 *p;
    for(;;){
        uint64_t start;int rc;
        if(mid_posix_now_ns(&start))return 21;
        p=h264bsdNextOutputPicture(&decoder,&id,&idr,&errors);
        if(elapsed(start,&b.drain_ns))return 22;
        if(!p)return 0;
        if(errors||h264bsdPicWidth(&decoder)*16u!=W||h264bsdPicHeight(&decoder)*16u!=H||b.frames>=FRAMES)return 23;
        if((rc=present(p))!=0)return rc;
    }
}
static int report(uint64_t resolution)
{
    struct r02e_arena_stats a=r02e_stats();
    if(a.live||a.live_blocks||a.failures||a.faults)return 31;
#if defined(__QNXNTO__) && defined(__SH4__)
    puts("build_arch=QNX_SH4 hardware_not_attested");
#else
    printf("build_arch=host_non_QNX pointer_bytes=%lu\n",(unsigned long)sizeof(void*));
#endif
    printf("fixture=%s mode=%s frames=%u presented=%u late=%u clock_resolution_ns=%llu\n",
        r02g_fixture_name,b.paced?"paced":"throughput",b.frames,b.presented,b.late,(unsigned long long)resolution);
    /* Do not report FPS as target speed. Wall includes validation and waits.
       Components are real measurements on the process that ran this program. */
    printf("TIMING_NS decode=%llu drain=%llu staged_present=%llu admission=%llu verify=%llu wait=%llu wall=%llu\n",
        (unsigned long long)b.decode_ns,(unsigned long long)b.drain_ns,(unsigned long long)b.present_ns,
        (unsigned long long)b.admission_ns,(unsigned long long)b.hash_ns,(unsigned long long)b.wait_ns,(unsigned long long)b.wall_ns);
    if(b.paced)printf("SCHEDULE early_retries=%llu late_commits=%llu max_commit_lateness_ms=%llu\n",
        (unsigned long long)b.playback.stats.early,(unsigned long long)b.playback.stats.late_commits,
        (unsigned long long)b.playback.stats.max_commit_lateness_ms);
    printf("PROFILE sink=%s converter=%s band_rows=%u\n",
#ifdef MID_BENCH_DIGEST_ONLY
        "digest_only",
#else
        "two_pixel_surfaces",
#endif
#ifdef MID_BAND_FAST
        "lut",
#else
        "reference",
#endif
        BAND);
    printf("HEAP peak_requested_bytes=%lu reserved_extent_bytes=%lu cap_bytes=%lu surfaces_bytes=%u scratch_bytes=%u live_after_shutdown=%lu\n",
        (unsigned long)a.peak_live,(unsigned long)a.reserved,(unsigned long)a.capacity,MOCK_SURFACE_BYTES,W*2u*BAND,(unsigned long)a.live);
#ifdef MID_BENCH_DIGEST_ONLY
    puts("PASS: every decoded YUV and committed band digest matched fixture oracle; no retained pixels or graphics operations");
#else
    puts("PASS: every decoded YUV and visible-front FNV matched the embedded fixture oracle; no actual graphics operations");
#endif
    return 0;
}
int main(int argc,char **argv)
{
    uint8_t *bytes=0;
    u32 pos=0,used,id=0,status;
    unsigned stall=0;int rc=0,initialized=0;
    uint64_t wall,start,resolution;
    struct timespec res;
    if(argc>2||(argc==2&&strcmp(argv[1],"throughput")&&strcmp(argv[1],"paced"))){
        fputs("usage: playback_bench [throughput|paced] (embedded fixture only)\n",stderr);return 2;
    }
    b.paced=(argc==2&&!strcmp(argv[1],"paced"));
    if(!r02g_fixture_len||r02g_fixture_len>MAX_INPUT)return 11;
    if(clock_getres(CLOCK_MONOTONIC,&res)||mid_timespec_ns(&res,&resolution)||!resolution)return 10;
    b.scratch=r02e_alloc(W*2u*BAND);bytes=r02e_alloc(r02g_fixture_len+64);
#ifdef MID_BENCH_DIGEST_ONLY
    if(!b.scratch||!bytes||mid_digest_init(&b.m,W,H,0xa5)){rc=12;goto cleanup;}
    b.front_hash=visible_hash();
#else
    b.m.front=r02e_alloc(PACKED);b.m.stage=r02e_alloc(PACKED);
    if(!b.scratch||!bytes||!b.m.front||!b.m.stage){rc=12;goto cleanup;}
    memset(b.m.front,0xa5,PACKED);b.front_hash=visible_hash();
#endif
    memcpy(bytes,r02g_fixture,r02g_fixture_len);memset(bytes+r02g_fixture_len,0,64);
    if(mid_presenter_init(&b.presenter,&ops,&b.m)||
       mid_playback_init(&b.playback,&b.presenter,mid_posix_clock_ms,0,12)){rc=19;goto cleanup;}
    if(h264bsdInit(&decoder,1)){rc=13;goto cleanup;}
    initialized=1;
    if(mid_posix_now_ns(&wall)){rc=20;goto cleanup;}
    if(b.paced&&mid_playback_begin_epoch(&b.playback,0)){rc=20;goto cleanup;}
    while(pos<(u32)r02g_fixture_len){
        used=0;
        if(mid_posix_now_ns(&start)){rc=20;goto cleanup;}
        status=h264bsdDecode(&decoder,bytes+pos,(u32)r02g_fixture_len-pos,id,&used);
        if(elapsed(start,&b.decode_ns)){rc=20;goto cleanup;}
        if(used>(u32)r02g_fixture_len-pos){rc=14;goto cleanup;}
        if(!used){if(++stall>4){rc=15;goto cleanup;}}else stall=0;
        pos+=used;
        if(status==H264BSD_HDRS_RDY){
            if(h264bsdPicWidth(&decoder)*16u!=W||h264bsdPicHeight(&decoder)*16u!=H||
                h264bsdProfile(&decoder)!=66||h264bsdVideoRange(&decoder)){rc=16;goto cleanup;}
        }else if(status==H264BSD_PIC_RDY){
            id++;if((rc=drain())!=0)goto cleanup;
        }else if(status!=H264BSD_RDY){rc=17;goto cleanup;}
    }
    if(mid_posix_now_ns(&start)){rc=20;goto cleanup;}
    h264bsdFlushBuffer(&decoder);
    if(elapsed(start,&b.decode_ns)){rc=20;goto cleanup;}
    if((rc=drain())!=0)goto cleanup;
    if(elapsed(wall,&b.wall_ns)){rc=20;goto cleanup;}
    if(b.frames!=FRAMES||b.presented+b.late!=FRAMES||(!b.paced&&b.presented!=FRAMES)||
       (b.paced&&(b.playback.stats.timing_errors||b.playback.stats.presented!=b.presented||
       b.playback.stats.late!=b.late||b.playback.stats.failed||b.playback.stats.cancelled||
       b.playback.stats.blocked||b.playback.stats.attempts!=b.presented||
       b.playback.stats.timed_attempts!=b.presented)))rc=18;
cleanup:
    if(initialized)h264bsdShutdown(&decoder);
    r02e_free(bytes);r02e_free(b.scratch);
#ifndef MID_BENCH_DIGEST_ONLY
    r02e_free(b.m.front);r02e_free(b.m.stage);
#endif
    if(rc){fprintf(stderr,"FAIL: playback benchmark exit=%d frames=%u\n",rc,b.frames);return rc;}
    return report(resolution);
}
