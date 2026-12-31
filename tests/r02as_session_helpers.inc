/* Shared synthetic-only lifecycle callbacks for R02AS/R02AT. */
#include "../src/mid_stream_session.h"
extern const uint8_t r02as_next_wire[];
extern const size_t r02as_next_wire_len,r02as_old_boundary,r02as_old_partial_slice,r02as_next_record_bytes;
static struct mid_stream_session session;
static unsigned opens,closes,flushes,decoder_calls,rejects;
static int decoder_live,inject_reject;
static struct r02e_arena_stats baseline;

static int open_decoder(void *ctx,uint32_t epoch)
{
    (void)ctx;
    if(decoder_live||!retired_previous)return -1;
    if(h264bsdInit(&decoder,1))return -1;
    decoder_live=1;opens++;
    frames=publishes=skips=restores=priority_visible=0;
    nal_id=same_address_retries=decoder_calls=0;
    session_generation_base=epoch*1000u;
    memset(stage,0xa5,ST_BYTES);
    return 0;
}
static int session_decode(void *ctx,uint8_t *p,size_t n)
{
    if(!decoder_live)return -1;
    if(inject_reject){rejects++;return -1;} /* trusted record; simulated consumer refusal */
    decoder_calls++;
    return decode_nal(ctx,p,n);
}
static int flush_decoder(void *ctx,uint32_t epoch)
{
    (void)ctx;
    if(!decoder_live||session_generation_base!=epoch*1000u)return -1;
    flushes++;
    h264bsdFlushBuffer(&decoder);
    return drain()||frames!=frame_limit||!retired_previous ? -1:0;
}
static int close_decoder(void *ctx,uint32_t epoch)
{
    struct r02e_arena_stats a;
    (void)ctx;
    if(!decoder_live||session_generation_base!=epoch*1000u)return -1;
    h264bsdShutdown(&decoder);
    memset(&decoder,0,sizeof decoder); /* discard all cached decoder pointers */
    decoder_live=0;closes++;
    a=r02e_stats();
    return a.live!=baseline.live||a.live_blocks!=baseline.live_blocks||
           a.failures||a.faults||!retired_previous||canaries() ? -1:0;
}
static int buffers_zero(const uint8_t *r,const uint8_t *w)
{
    size_t i;
    if(stream_guards(r,w))return 0;
    for(i=0;i<R02AR_CAP;i++)if(r[R02AR_GUARD+i])return 0;
    for(i=0;i<R02AR_CAP+MID_NAL_PADDING;i++)if(w[R02AR_GUARD+i])return 0;
    return 1;
}
