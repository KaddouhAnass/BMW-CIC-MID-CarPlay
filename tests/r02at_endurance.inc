/* One process, one session controller, one arena. Trusted synthetic clips.
 * The same four-round scenario sequence must not grow arena reservation after
 * the first round. This is not an in-car, real-time or native QNX benchmark. */
#include "r02as_session_helpers.inc"
#define ROUNDS 4u
#define SESSIONS 17u
#define LONG_FRAMES 180u
#define FIRST_EPOCH 100u
extern const uint8_t r02at_long_wire[];
extern const size_t r02at_long_wire_len;
static size_t plateau_reserved,plateau_peak;
static unsigned total_frames,total_stale,total_feeds;

static int stale_probe(uint32_t epoch)
{
    return mid_session_feed(&session,epoch,r02ar_wire,1)!=MID_STREAM_STALE||
           mid_session_finish(&session,epoch)!=MID_STREAM_STALE||
           mid_session_abort(&session,epoch)!=MID_STREAM_STALE||
           mid_session_begin(&session,epoch)!=MID_STREAM_STALE;
}
static int feed_mixed(uint32_t epoch,const uint8_t *p,size_t n,unsigned *feeds)
{
    static const size_t sizes[]={1,7,257,4093,65536,3,1021};
    size_t step;
    unsigned phase=epoch%7u;
    while(n){
        step=sizes[phase];phase=(phase+1u)%7u;
        if(step>n)step=n;
        if(mid_session_feed(&session,epoch,p,step))return -1;
        ++*feeds;p+=step;n-=step;
    }
    return 0;
}
static int one_session(unsigned round,unsigned slot,uint8_t *r,uint8_t *w)
{
    const unsigned kind=slot==16u?9u:(slot%2u?8u:slot/2u);
    const uint32_t epoch=FIRST_EPOCH+round*SESSIONS+slot;
    const unsigned want=kind==9u?LONG_FRAMES:kind>=7u?EXPECTED:8u;
    const int finish=kind==2u||kind>=7u;
    const uint8_t *p=kind==9u?r02at_long_wire:kind==8u?r02as_next_wire:r02ar_wire;
    size_t n=kind==9u?r02at_long_wire_len:kind==8u?r02as_next_wire_len:r02ar_wire_len;
    const struct r02e_arena_stats before=r02e_stats();
    struct r02e_arena_stats after;
    const unsigned f0=flushes,o0=opens,c0=closes,rej0=rejects;
    unsigned stale=0,feeds=0,prior_calls;
    int stop=0,end=0,rc;
    static const uint8_t bad_length[]={0,0,0,0},bad_nal[]={0,0,0,2,0xe5,0x80};
    if(kind<7u)n=r02as_old_boundary;
    if(kind==1u){n+=2;end=MID_STREAM_TRUNCATED;}
    if(kind==2u){n+=5;end=stop=MID_STREAM_TRUNCATED;}
    if(kind==6u)n=r02as_old_partial_slice;
    if(kind>=3u&&kind<=5u)end=MID_STREAM_STATE;
    frame_limit=kind==9u?LONG_FRAMES:EXPECTED;
    if(!buffers_zero(r,w)||mid_session_begin(&session,epoch))return 91;
    if(epoch>FIRST_EPOCH){
        if(stale_probe(epoch-1u))return 92;
        stale+=4;
    }
    if(epoch>FIRST_EPOCH+1u){
        if(stale_probe(FIRST_EPOCH))return 92;
        stale+=4;
    }
    if(frames||decoder_calls||session.nal.records||!buffers_zero(r,w))return 93;
    if(feed_mixed(epoch,p,n,&feeds)||(kind<7u&&frames!=want))return 94;
    if(kind>=3u&&kind<=5u){
        prior_calls=decoder_calls;
        if(kind==3u)rc=mid_session_feed(&session,epoch,bad_length,sizeof bad_length);
        else if(kind==4u)rc=mid_session_feed(&session,epoch,bad_nal,sizeof bad_nal);
        else {
            inject_reject=1;
            rc=mid_session_feed(&session,epoch,r02ar_wire+r02as_old_boundary,r02as_next_record_bytes);
            inject_reject=0;
        }
        if(rc!=(kind==3u?MID_STREAM_LENGTH:MID_STREAM_CONSUMER)||
           session.phase!=MID_SESSION_FAILED||decoder_calls!=prior_calls||
           mid_session_feed(&session,epoch,r02ar_wire,1)!=MID_STREAM_STATE||
           mid_session_finish(&session,epoch)!=MID_STREAM_STATE||frames!=want||
           decoder_calls!=prior_calls||flushes!=f0)return 95;
    }
    rc=finish?mid_session_finish(&session,epoch):mid_session_abort(&session,epoch);
    after=r02e_stats();
    if(rc!=stop||session.last_end!=end||frames!=want||session.phase!=MID_SESSION_IDLE||
       decoder_live||!retired_previous||!buffers_zero(r,w)||
       opens!=o0+1u||closes!=c0+1u||flushes!=f0+(kind>=7u)||
       rejects!=rej0+(kind==5u)||mid_session_finish(&session,epoch)!=MID_STREAM_STATE||
       after.live!=baseline.live||after.live_blocks!=baseline.live_blocks||
       after.failures||after.faults||after.allocations<=before.allocations||
       after.reserved<before.reserved||after.peak_live<before.peak_live||
       after.reserved>after.capacity||after.peak_live>after.reserved)return 96;
    /* All allocation profiles must have warmed up in round zero. */
    if(round&&(after.reserved!=plateau_reserved||after.peak_live!=plateau_peak))return 97;
    total_frames+=frames;total_stale+=stale;total_feeds+=feeds;
    {
        uint32_t fields[]={0x54413032u,1u,round,slot,epoch,kind,frames,
          (uint32_t)session.nal.records,decoder_calls,rejects-rej0,stale,feeds,
          (uint32_t)rc,(uint32_t)session.last_end,flushes-f0,opens-o0,closes-c0,
          (uint32_t)after.live,(uint32_t)after.live_blocks,(uint32_t)after.allocations,
          (uint32_t)after.reserved,(uint32_t)after.peak_live,(uint32_t)after.failures,
          (uint32_t)after.faults,same_address_retries,opens,closes,
          (uint32_t)sizeof(void*),(uint32_t)after.capacity,session_generation_base+frames,
          frame_limit,(uint32_t)n};
        if(words(fields,sizeof fields/sizeof fields[0]))return 98;
    }
    return 0;
}
int smoke_main(void)
{
    uint8_t *r=0,*w=0;unsigned round,slot;
    struct r02e_arena_stats a;
    int rc=0;
    if(!r02ar_wire_len||!r02as_next_wire_len||!r02at_long_wire_len||
       r02as_old_partial_slice!=r02as_old_boundary+r02as_next_record_bytes||
       r02as_old_partial_slice>r02ar_wire_len||r02as_next_record_bytes<=5u)return 90;
    r=r02e_alloc(R02AR_CAP+2u*R02AR_GUARD);
    w=r02e_alloc(R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    scratch=r02e_alloc(W*2u*BAND);front=r02e_alloc(FR_BYTES);stage=r02e_alloc(ST_BYTES);
    if(!r||!w||!scratch||!front||!stage){rc=90;goto cleanup;}
    memset(r,0xa5,R02AR_CAP+2u*R02AR_GUARD);
    memset(w,0xa5,R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    memset(front,0x37,FR_BYTES);memset(stage,0xa5,ST_BYTES);
    baseline=r02e_stats();
    if(mid_session_init(&session,r+R02AR_GUARD,R02AR_CAP,w+R02AR_GUARD,
                        R02AR_CAP+MID_NAL_PADDING,open_decoder,session_decode,flush_decoder,close_decoder,0)){
        rc=90;goto cleanup;
    }
    for(round=0;round<ROUNDS;round++){
        for(slot=0;slot<SESSIONS;slot++){
            rc=one_session(round,slot,r,w);if(rc)goto cleanup;
        }
        a=r02e_stats();
        if(!round){plateau_reserved=a.reserved;plateau_peak=a.peak_live;}
    }
cleanup:
    /* Only process-private emergency teardown; never retry a failed case. */
    if(decoder_live){h264bsdShutdown(&decoder);decoder_live=0;}
    r02e_free(r);r02e_free(w);r02e_free(scratch);r02e_free(front);r02e_free(stage);
    if(rc)return rc;
    a=r02e_stats();
    if(a.live||a.live_blocks||a.failures||a.faults)return 99;
    {
        uint32_t fields[]={0x46413032u,1u,ROUNDS,SESSIONS,total_frames,opens,closes,flushes,
          rejects,total_stale,total_feeds,(uint32_t)baseline.live,(uint32_t)baseline.live_blocks,
          (uint32_t)a.allocations,(uint32_t)a.live,(uint32_t)a.live_blocks,
          (uint32_t)a.failures,(uint32_t)a.faults,(uint32_t)a.capacity,
          (uint32_t)a.reserved,(uint32_t)a.peak_live,(uint32_t)plateau_reserved,
          (uint32_t)plateau_peak,(uint32_t)sizeof(void*)};
        return words(fields,sizeof fields/sizeof fields[0])?100:0;
    }
}
