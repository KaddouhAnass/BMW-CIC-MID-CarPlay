/* Included only by the R02AS variant of the previously tested presenter.
 * New decoder instance in the same process and same bounded arena, never
 * a real USB/graphics recovery. Only original generated fixtures. */
#include "../src/mid_stream_session.h"
#if !defined(R02AS_CASE) || R02AS_CASE < 0 || R02AS_CASE > 7
#error R02AS_CASE must be 0..7
#endif
extern const uint8_t r02as_next_wire[];
extern const size_t r02as_next_wire_len,r02as_old_boundary,r02as_old_partial_slice,r02as_next_record_bytes;
static struct mid_stream_session session;
static unsigned opens,closes,flushes,decoder_calls,rejects,stale_checks;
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
    return drain()||frames!=EXPECTED||!retired_previous ? -1:0;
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
static int send_range(uint32_t epoch,const uint8_t *p,size_t n)
{
    size_t step;
    while(n){
        step=n>4093u?4093u:n;
        if(mid_session_feed(&session,epoch,p,step))return -1;
        p+=step;n-=step;
    }
    return 0;
}
static int buffers_zero(const uint8_t *r,const uint8_t *w)
{
    size_t i;
    if(stream_guards(r,w))return 0;
    for(i=0;i<R02AR_CAP;i++)if(r[R02AR_GUARD+i])return 0;
    for(i=0;i<R02AR_CAP+MID_NAL_PADDING;i++)if(w[R02AR_GUARD+i])return 0;
    return 1;
}
int smoke_main(void)
{
    uint8_t *r=0,*w=0;
    static const uint8_t invalid_length[]={0,0,0,0};
    static const uint8_t invalid_nal[]={0,0,0,2,0xe5,0x80};
    struct r02e_arena_stats after_old={0},after_new={0},a;
    int rc=0,old_rc=0,old_end=0,expected_end=0,expected_rc=0,feed_error=0;
    unsigned old_frames=0,old_records=0,old_calls=0,old_retries=0;
    size_t cut=r02as_old_boundary;
    const unsigned want_old=R02AS_CASE==7?EXPECTED:8u;
    if(!r02ar_wire_len||!r02as_next_wire_len||r02as_old_partial_slice!=cut+r02as_next_record_bytes||
       r02as_old_partial_slice>r02ar_wire_len||r02as_next_record_bytes<=5u)return 71;
    r=r02e_alloc(R02AR_CAP+2u*R02AR_GUARD);
    w=r02e_alloc(R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    scratch=r02e_alloc(W*2u*BAND);front=r02e_alloc(FR_BYTES);stage=r02e_alloc(ST_BYTES);
    if(!r||!w||!scratch||!front||!stage){rc=72;goto cleanup;}
    memset(r,0xa5,R02AR_CAP+2u*R02AR_GUARD);
    memset(w,0xa5,R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    memset(front,0x37,FR_BYTES);memset(stage,0xa5,ST_BYTES);
    baseline=r02e_stats();
    if(mid_session_init(&session,r+R02AR_GUARD,R02AR_CAP,w+R02AR_GUARD,
                        R02AR_CAP+MID_NAL_PADDING,open_decoder,session_decode,flush_decoder,close_decoder,0)||
       mid_session_begin(&session,10)){rc=73;goto cleanup;}
    if(R02AS_CASE==1){cut+=2;expected_end=MID_STREAM_TRUNCATED;}
    if(R02AS_CASE==2){cut+=5;expected_end=expected_rc=MID_STREAM_TRUNCATED;}
    if(R02AS_CASE==6)cut=r02as_old_partial_slice;
    if(R02AS_CASE==7)cut=r02ar_wire_len;
    if(send_range(10,r02ar_wire,cut)||(R02AS_CASE!=7&&frames!=want_old)){rc=74;goto cleanup;}
    if(R02AS_CASE==3||R02AS_CASE==4||R02AS_CASE==5){
        unsigned before=decoder_calls;
        if(R02AS_CASE==3)feed_error=mid_session_feed(&session,10,invalid_length,sizeof invalid_length);
        if(R02AS_CASE==4)feed_error=mid_session_feed(&session,10,invalid_nal,sizeof invalid_nal);
        if(R02AS_CASE==5){
            inject_reject=1;
            feed_error=mid_session_feed(&session,10,r02ar_wire+r02as_old_boundary,r02as_next_record_bytes);
            inject_reject=0;
        }
        expected_end=MID_STREAM_STATE;
        if(feed_error!=(R02AS_CASE==3?MID_STREAM_LENGTH:MID_STREAM_CONSUMER)||
           decoder_calls!=before||session.phase!=MID_SESSION_FAILED||
           mid_session_feed(&session,10,r02as_next_wire,1)!=MID_STREAM_STATE||
           mid_session_finish(&session,10)!=MID_STREAM_STATE||decoder_calls!=before||
           frames!=want_old||flushes){rc=75;goto cleanup;}
    }
    old_frames=frames;old_records=(unsigned)session.nal.records;
    old_calls=decoder_calls;old_retries=same_address_retries;
    if(R02AS_CASE==2||R02AS_CASE==7)old_rc=mid_session_finish(&session,10);
    else old_rc=mid_session_abort(&session,10);
    if(R02AS_CASE==7)old_frames=frames;
    old_end=session.last_end;
    after_old=r02e_stats();
    if(old_rc!=expected_rc||old_end!=expected_end||frames!=want_old||frames!=old_frames||
       flushes!=(R02AS_CASE==7?1u:0u)||closes!=1||decoder_live||
       session.phase!=MID_SESSION_IDLE||!buffers_zero(r,w)||
       after_old.live!=baseline.live||after_old.live_blocks!=baseline.live_blocks){rc=76;goto cleanup;}
    if(mid_session_begin(&session,10)!=MID_STREAM_STALE||mid_session_begin(&session,11)){rc=77;goto cleanup;}
    if(mid_session_feed(&session,10,r02ar_wire,1)!=MID_STREAM_STALE||
       mid_session_finish(&session,10)!=MID_STREAM_STALE||
       mid_session_abort(&session,10)!=MID_STREAM_STALE||
       mid_session_begin(&session,10)!=MID_STREAM_STALE||
       frames||decoder_calls||session.nal.records||!buffers_zero(r,w)){rc=78;goto cleanup;}
    stale_checks=4;
    if(send_range(11,r02as_next_wire,r02as_next_wire_len)||
       mid_session_finish(&session,11)||frames!=EXPECTED||!retired_previous||
       session.phase!=MID_SESSION_IDLE||decoder_live||opens!=2||closes!=2||
       flushes!=(R02AS_CASE==7?2u:1u)||!buffers_zero(r,w)){rc=79;goto cleanup;}
    after_new=r02e_stats();
    if(after_new.live!=baseline.live||after_new.live_blocks!=baseline.live_blocks||
       mid_session_finish(&session,11)!=MID_STREAM_STATE){rc=80;goto cleanup;}
cleanup:
    /* Process-private emergency allocation cleanup only: do not authorize
       a restart or flush on a failed test. */
    if(decoder_live){h264bsdShutdown(&decoder);decoder_live=0;}
    r02e_free(r);r02e_free(w);r02e_free(scratch);r02e_free(front);r02e_free(stage);
    if(rc)return rc;
    a=r02e_stats();
    if(a.live||a.live_blocks||a.failures||a.faults)return 81;
    {
        uint32_t fields[]={0x53413230u,1u,R02AS_CASE,old_frames,frames,opens,closes,flushes,
          (uint32_t)old_rc,(uint32_t)old_end,old_records,(uint32_t)session.nal.records,
          old_calls,decoder_calls,rejects,stale_checks,
          (uint32_t)baseline.live,(uint32_t)baseline.live_blocks,
          (uint32_t)after_old.live,(uint32_t)after_old.live_blocks,
          (uint32_t)after_new.live,(uint32_t)after_new.live_blocks,
          (uint32_t)a.live,(uint32_t)a.live_blocks,(uint32_t)a.failures,(uint32_t)a.faults,
          (uint32_t)a.capacity,(uint32_t)a.peak_live,(uint32_t)a.reserved,
          (uint32_t)sizeof(void*),same_address_retries,old_retries};
        return words(fields,sizeof fields/sizeof fields[0])?82:0;
    }
}
