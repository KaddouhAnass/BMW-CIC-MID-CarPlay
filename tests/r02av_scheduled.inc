/* R02AV: serialized scheduling + one owned YUV slot + actual decoder
 * + guarded RAM presenter. Synthetic timestamps, never hardware/USB. */
#include "../src/mid_stream_session.h"
#include "../src/mid_scheduler.h"
#include "../src/mid_frame_slot.h"
#if !defined(R02AV_CASE) || R02AV_CASE < 0 || R02AV_CASE > 3
#error R02AV_CASE must be 0..3
#endif
#define YUV_BYTES (N*3u/2u)
#define SLOT_GUARD 16u
#define AV_EVENT 0x45564132u
#define AV_FRAME 0x46564132u
#define AV_PRESENT 0x50564132u
#define AV_SESSION 0x53564132u
#define AV_FINAL 0x5a564132u
enum av_op { AV_INIT,AV_BEGIN,AV_TICK,AV_OBSERVE,AV_CLAIM,AV_DONE,AV_OFFER,AV_TAKE,AV_RETIRE,AV_END,AV_CLOSE };
extern const uint8_t r02as_next_wire[];
extern const size_t r02as_next_wire_len,r02as_old_boundary;
static struct mid_scheduler sched;
static struct mid_frame_slot slot;
static struct mid_stream_session session;
static struct r02e_arena_stats baseline;
static uint8_t *owned;
static uint32_t av_epoch,av_now,av_seq,due_record,copy_record;
static unsigned av_priority,av_real,av_calls,av_claims,av_done,av_stores,av_discards,av_presented,av_retired,av_delayed,av_waits,av_flushes,av_partial,av_feeds,age_pending;
static unsigned opens,closes;
static int decoder_live;

static int slot_guards(void)
{
    size_t i;
    for(i=0;i<SLOT_GUARD;i++)if(owned[i]!=0xa5||owned[SLOT_GUARD+YUV_BYTES+i]!=0xa5)return -1;
    return 0;
}
static int slot_zero(void)
{
    size_t i;
    if(slot_guards())return -1;
    for(i=0;i<YUV_BYTES;i++)if(slot.data[i])return -1;
    return 0;
}
static int slot_match(void)
{
    if(slot_guards())return -1;
    if(sched.pending.id)return slot.phase!=MID_SLOT_WAITING||slot.id!=sched.pending.id||sched.active.id?-1:0;
    if(sched.active.id)return slot.phase!=MID_SLOT_ACTIVE||slot.id!=sched.active.id?-1:0;
    return slot.id||!(slot.phase==MID_SLOT_EMPTY||slot.phase==MID_SLOT_IDLE)?-1:0;
}
/* Log every scheduler call in the same independent-oracle field order
 * as R02AU, using binary fixed-width words. A discarded waiting frame
 * must be erased from the exactly matching private slot immediately. */
static int av_event(enum av_op op,uint32_t epoch,uint32_t now,uint32_t a,uint32_t b,uint32_t c)
{
    int rc=MID_SCHED_INVALID;
    switch(op){
    case AV_INIT:rc=mid_sched_init(&sched,a,b);break;
    case AV_BEGIN:rc=mid_sched_begin(&sched,epoch,now);break;
    case AV_TICK:rc=mid_sched_tick(&sched,epoch,now);break;
    case AV_OBSERVE:rc=mid_sched_observe(&sched,epoch,now,a,b);break;
    case AV_CLAIM:rc=mid_sched_claim(&sched,epoch,now,a);break;
    case AV_DONE:rc=mid_sched_done(&sched,epoch,now,a,b);break;
    case AV_OFFER:rc=mid_sched_offer(&sched,epoch,now,a,b,c);break;
    case AV_TAKE:rc=mid_sched_take(&sched,epoch,now);break;
    case AV_RETIRE:rc=mid_sched_retire(&sched,epoch,now,a,b);break;
    case AV_END:rc=mid_sched_end(&sched,epoch,now);break;
    case AV_CLOSE:rc=mid_sched_close(&sched,epoch,now,a);break;
    }
    {
        uint32_t v[]={AV_EVENT,op,epoch,now,a,b,c,(uint32_t)(rc+16),
          sched.phase,sched.epoch,sched.now,sched.max_age,sched.evidence_age,sched.last_record,sched.decoding,
          sched.last_frame,sched.last_capture,sched.observation,sched.observed_ms,sched.priority,sched.stop,
          sched.pending.id,sched.pending.capture_ms,sched.active.id,sched.active.capture_ms,
          sched.discarded.id,sched.discarded.capture_ms,sched.discard_reason,sched.input_drop};
        if(words(v,sizeof v/sizeof v[0]))return -98;
    }
    if(rc>=0&&sched.discarded.id){
        if(mid_slot_discard(&slot,epoch,sched.discarded.id)||slot_zero())return -98;
        av_discards++;copy_record=0;
        if(!sched.pending.id)due_record=0;
    }
    if(rc>=0&&op!=AV_OFFER&&op!=AV_TAKE&&op!=AV_RETIRE&&op!=AV_BEGIN&&op!=AV_CLOSE&&slot_match())
        return -98;
    return rc;
}
static int av_step(unsigned delta,unsigned priority)
{
    av_now+=delta;
    if(av_event(AV_TICK,av_epoch,av_now,0,0,0)||
       av_event(AV_OBSERVE,av_epoch,av_now,++av_seq,priority,0))return -1;
    av_priority=priority;return 0;
}
static int av_present_pending(void)
{
    uint32_t id=sched.pending.id;
    int rc;
    if(!id)return 0;
    if(slot_match()||!retired_previous||av_event(AV_TAKE,av_epoch,av_now,0,0,0)||
       mid_slot_take(&slot,av_epoch,id)||slot_match())return -1;
    {
        uint32_t v[]={AV_PRESENT,av_epoch,id,copy_record,av_real,av_now};
        if(words(v,sizeof v/sizeof v[0]))return -1;
    }
    av_present_id=id;
    rc=present(slot.data);
    if(rc||!retired_previous){
        /* No successful retirement report on a failed guarded transaction. */
        (void)av_event(AV_RETIRE,av_epoch,av_now,id,0,0);
        (void)mid_slot_retire(&slot,av_epoch,id,0);
        return -1;
    }
    av_presented++;
    if(av_real>copy_record)av_delayed++;
    if(av_event(AV_RETIRE,av_epoch,av_now,id,1,0)||
       mid_slot_retire(&slot,av_epoch,id,1)||slot_zero()||slot_match())return -1;
    av_retired++;copy_record=due_record=0;
    return 0;
}
static int av_offer_frame(const uint8_t *p)
{
    uint32_t id=frames+1u,rec=sched.decoding;
    int rc;
    if(!rec||av_step(20u,R02AV_CASE==2&&id==9u?1u:av_priority))return -1;
    rc=av_event(AV_OFFER,av_epoch,av_now,rec,id,av_now);
    if(rc==MID_SCHED_OK||rc==MID_SCHED_REPLACED){
        /* copy exactly one whole decoded frame, never store the borrowed p */
        if(mid_slot_store(&slot,av_epoch,id,p,YUV_BYTES)||slot_match())return -1;
        copy_record=rec;av_stores++;
        if(R02AV_CASE&&id%(R02AV_CASE==2?4u:3u)==0u)due_record=rec+1u;
        if(R02AV_CASE==2&&id==15u)age_pending=1;
    }else if(rc!=MID_SCHED_DROPPED||slot_match())return -1;
    {
        uint32_t v[]={AV_FRAME,av_epoch,id,rec,av_now,(uint32_t)rc,slot.id};
        if(words(v,sizeof v/sizeof v[0])||r02e_write(p,YUV_BYTES))return -1;
    }
    if(!R02AV_CASE&&av_present_pending())return -1;
    return 0;
}
static int av_claim(void)
{
    uint32_t next=sched.last_record+1u;
    int rc=av_event(AV_CLAIM,av_epoch,av_now,next,0,0);
    if(rc==MID_SCHED_WAIT){
        av_waits++;
        /* Cooperative synthetic source retains this exact next record. */
        if(!av_priority||av_step(20,0))return -1;
        rc=av_event(AV_CLAIM,av_epoch,av_now,next,0,0);
    }
    if(rc)return -1;
    av_claims++;return 0;
}
static int av_done_credit(unsigned consumed)
{
    uint32_t rec=sched.decoding;
    if(!rec||av_event(AV_DONE,av_epoch,av_now,rec,consumed,0))return -1;
    av_done++;return 0;
}
static int av_service(void)
{
    unsigned i;
    if(age_pending){
        age_pending=0;
        /* Hold the source at a complete-record boundary. Independently
         * refresh evidence during the deliberate 120-ms synthetic stall. */
        for(i=0;i<6u;i++)if(av_step(20,0))return -1;
        if(sched.pending.id||slot.phase!=MID_SLOT_EMPTY)return -1;
    }
    if(due_record&&av_real>=due_record&&av_present_pending())return -1;
    return 0;
}
static int av_open(void *ctx,uint32_t epoch)
{
    (void)ctx;
    if(decoder_live||!retired_previous||slot_zero())return -1;
    av_epoch=epoch;av_seq=0;av_priority=0;
    av_real=av_calls=av_claims=av_done=av_stores=av_discards=av_presented=av_retired=av_delayed=av_waits=av_flushes=av_partial=av_feeds=age_pending=0;
    due_record=copy_record=0;
    frames=publishes=skips=restores=priority_visible=nal_id=same_address_retries=0;
    session_generation_base=epoch*1000u;
    if(av_event(AV_BEGIN,epoch,++av_now,0,0,0)||mid_slot_begin(&slot,epoch)||slot_match()||
       av_event(AV_OBSERVE,epoch,av_now,++av_seq,0,0)||h264bsdInit(&decoder,1))return -1;
    decoder_live=1;opens++;memset(stage,0xa5,ST_BYTES);return 0;
}
static int av_consume(void *ctx,uint8_t *p,size_t n)
{
    if(!decoder_live||sched.decoding!=av_real+1u||av_calls!=av_real)return -1;
    av_calls++;
    return decode_nal(ctx,p,n);
}
static int av_send_one(const uint8_t *p,size_t n,unsigned partial)
{
    size_t step,left=n;unsigned fragments=0;
    if(av_claim())return -1;
    while(left){
        step=fragments==0?1u:fragments==1?3u:4093u;
        if(step>left)step=left;
        if(mid_session_feed(&session,av_epoch,p,step))return -1;
        av_feeds++;fragments++;p+=step;left-=step;
    }
    if(partial){
        if(av_calls!=av_real||session.nal.records!=av_real||av_done_credit(0))return -1;
        av_partial++;
        return 0;
    }
    av_real++;
    if(av_calls!=av_real||session.nal.records!=av_real||av_done_credit(1)||av_service())return -1;
    return 0;
}
static int av_send(const uint8_t *p,size_t n)
{
    while(n){
        size_t len;
        if(n<4u)return -1;
        len=((size_t)p[0]<<24)|((size_t)p[1]<<16)|((size_t)p[2]<<8)|p[3];
        if(len<2u||len>R02AR_CAP||len>n-4u)return -1;
        if(av_send_one(p,len+4u,0))return -1;
        p+=len+4u;n-=len+4u;
    }
    return 0;
}
static int av_flush(void *ctx,uint32_t epoch)
{
    (void)ctx;
    /* Only called by R02AS after explicit clean completion. A synthetic
     * terminal work credit (not a NAL or compressed queue entry) permits
     * any delayed decoder output to be offered before closing. */
    if(!decoder_live||epoch!=av_epoch||av_claim())return -1;
    av_flushes++;
    h264bsdFlushBuffer(&decoder);
    if(drain()||av_done_credit(1)||av_service()||av_present_pending()||frames!=EXPECTED||!retired_previous)return -1;
    return 0;
}
static int av_close(void *ctx,uint32_t epoch)
{
    struct r02e_arena_stats a;
    (void)ctx;
    if(!decoder_live||epoch!=av_epoch||!retired_previous)return -1;
    if(sched.phase==MID_SCHED_ACTIVE&&av_event(AV_END,epoch,av_now,0,0,0))return -1;
    if(sched.phase!=MID_SCHED_DRAINING||sched.decoding||sched.active.id||sched.pending.id||
       slot.phase!=MID_SLOT_EMPTY||slot_zero()||canaries())return -1;
    h264bsdShutdown(&decoder);memset(&decoder,0,sizeof decoder);decoder_live=0;closes++;
    a=r02e_stats();
    if(a.live!=baseline.live||a.live_blocks!=baseline.live_blocks||a.failures||a.faults)return -1;
    if(av_event(AV_CLOSE,epoch,av_now,1,0,0)||mid_slot_close(&slot,epoch)||slot_match()||slot_zero())return -1;
    return 0;
}
static int stream_zero(const uint8_t *r,const uint8_t *w)
{
    size_t i;
    if(stream_guards(r,w))return -1;
    for(i=0;i<R02AR_CAP;i++)if(r[R02AR_GUARD+i])return -1;
    for(i=0;i<R02AR_CAP+MID_NAL_PADDING;i++)if(w[R02AR_GUARD+i])return -1;
    return 0;
}
static int session_summary(const uint8_t *r,const uint8_t *w,unsigned want,unsigned partial)
{
    struct r02e_arena_stats a=r02e_stats();
    if(frames!=want||av_calls!=av_real||av_claims!=av_done||av_claims!=av_real+av_flushes+av_partial||
       av_stores!=av_discards+av_retired||av_presented!=av_retired||
       av_partial!=partial||av_flushes!=!partial||session.phase!=MID_SESSION_IDLE||
       sched.phase!=MID_SCHED_IDLE||slot.phase!=MID_SLOT_IDLE||decoder_live||
       stream_zero(r,w)||slot_zero()||a.live!=baseline.live||a.live_blocks!=baseline.live_blocks)return -1;
    {
        uint32_t v[]={AV_SESSION,1,R02AV_CASE,av_epoch,frames,av_real,av_calls,av_claims,av_done,av_stores,av_discards,av_presented,av_retired,av_delayed,av_waits,av_flushes,av_partial,
          (uint32_t)session.last_end,(uint32_t)baseline.live,(uint32_t)baseline.live_blocks,
          (uint32_t)a.live,(uint32_t)a.live_blocks,(uint32_t)a.peak_live,(uint32_t)a.reserved,
          (uint32_t)a.failures,(uint32_t)a.faults,(uint32_t)sizeof(void*),publishes,skips,restores,priority_visible,av_feeds};
        return words(v,sizeof v/sizeof v[0]);
    }
}
int smoke_main(void)
{
    uint8_t *r=0,*w=0;
    int rc=0;
    struct r02e_arena_stats a;
    const unsigned partial=R02AV_CASE==3;
    if(!r02ar_wire_len||!r02as_next_wire_len||r02as_old_boundary+2u>r02ar_wire_len)return 101;
    r=r02e_alloc(R02AR_CAP+2u*R02AR_GUARD);
    w=r02e_alloc(R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    scratch=r02e_alloc(W*2u*BAND);front=r02e_alloc(FR_BYTES);stage=r02e_alloc(ST_BYTES);
    owned=r02e_alloc(YUV_BYTES+2u*SLOT_GUARD);
    if(!r||!w||!scratch||!front||!stage||!owned){rc=102;goto cleanup;}
    memset(r,0xa5,R02AR_CAP+2u*R02AR_GUARD);
    memset(w,0xa5,R02AR_CAP+MID_NAL_PADDING+2u*R02AR_GUARD);
    memset(front,0x37,FR_BYTES);memset(stage,0xa5,ST_BYTES);memset(owned,0xa5,YUV_BYTES+2u*SLOT_GUARD);
    baseline=r02e_stats();
    if(mid_slot_init(&slot,owned+SLOT_GUARD,YUV_BYTES)||slot_zero()||
       av_event(AV_INIT,0,0,100,40,0)||
       mid_session_init(&session,r+R02AR_GUARD,R02AR_CAP,w+R02AR_GUARD,R02AR_CAP+MID_NAL_PADDING,av_open,av_consume,av_flush,av_close,0)){
        rc=103;goto cleanup;
    }
    if(mid_session_begin(&session,10)||av_send(r02ar_wire,partial?r02as_old_boundary:r02ar_wire_len)){
        rc=104;goto cleanup;
    }
    if(partial){
        if(av_send_one(r02ar_wire+r02as_old_boundary,2,1)||mid_session_abort(&session,10)||session.last_end!=MID_STREAM_TRUNCATED){
            rc=105;goto cleanup;
        }
    }else if(mid_session_finish(&session,10)||session.last_end){rc=106;goto cleanup;}
    if(session_summary(r,w,partial?8u:EXPECTED,partial)){rc=107;goto cleanup;}
    if(mid_session_begin(&session,11)||
       av_event(AV_CLAIM,10,av_now,1,0,0)!=MID_SCHED_STALE||
       mid_slot_store(&slot,10,1,r,1)!=MID_SLOT_STALE||
       mid_session_feed(&session,10,r02ar_wire,1)!=MID_STREAM_STALE||
       av_send(r02as_next_wire,r02as_next_wire_len)||mid_session_finish(&session,11)||session.last_end||
       session_summary(r,w,EXPECTED,0)){
        rc=108;goto cleanup;
    }
cleanup:
    /* Emergency process-private cleanup on failure, never hardware recovery. */
    if(decoder_live){h264bsdShutdown(&decoder);decoder_live=0;}
    r02e_free(r);r02e_free(w);r02e_free(scratch);r02e_free(front);r02e_free(stage);r02e_free(owned);
    if(rc)return rc;
    a=r02e_stats();
    if(a.live||a.live_blocks||a.failures||a.faults||opens!=2||closes!=2)return 109;
    {
        uint32_t v[]={AV_FINAL,1,R02AV_CASE,opens,closes,(uint32_t)a.live,(uint32_t)a.live_blocks,
          (uint32_t)a.failures,(uint32_t)a.faults,(uint32_t)a.capacity,(uint32_t)a.peak_live,
          (uint32_t)a.reserved,(uint32_t)a.allocations,(uint32_t)sizeof(void*),
          (uint32_t)baseline.live,(uint32_t)baseline.live_blocks,YUV_BYTES,SLOT_GUARD};
        return words(v,sizeof v/sizeof v[0])?110:0;
    }
}
