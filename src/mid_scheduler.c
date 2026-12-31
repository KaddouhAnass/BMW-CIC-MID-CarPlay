#include "mid_scheduler.h"
#include <string.h>

static void notice(struct mid_scheduler *s)
{
    s->discarded=(struct mid_sched_frame){0,0};
    s->discard_reason=s->input_drop=MID_SCHED_KEEP;
}
static void discard(struct mid_scheduler *s,enum mid_sched_drop why)
{
    if(!s->pending.id)return;
    s->discarded=s->pending;
    s->discard_reason=why;
    s->pending=(struct mid_sched_frame){0,0};
}
static int block(struct mid_scheduler *s,int result)
{
    discard(s,MID_SCHED_DROP_BLOCKED);
    if(s->active.id)s->stop=1;
    s->phase=MID_SCHED_BLOCKED;
    return result;
}
static enum mid_sched_drop admission(const struct mid_scheduler *s)
{
    if(s->phase==MID_SCHED_DRAINING)return MID_SCHED_DROP_END;
    if(!s->observation||s->now-s->observed_ms>s->evidence_age)return MID_SCHED_DROP_EVIDENCE;
    if(s->priority)return MID_SCHED_DROP_PRIORITY;
    if(s->stop)return MID_SCHED_DROP_STOP;
    return MID_SCHED_KEEP;
}
static void enforce(struct mid_scheduler *s)
{
    enum mid_sched_drop reason=admission(s);
    if(s->active.id&&(reason||s->now-s->active.capture_ms>s->max_age))s->stop=1;
    reason=admission(s);
    if(reason)discard(s,reason);
    else if(s->pending.id&&s->now-s->pending.capture_ms>s->max_age)discard(s,MID_SCHED_DROP_AGE);
}
static int current(const struct mid_scheduler *s,uint32_t epoch)
{
    if(!s||!s->max_age||!epoch)return MID_SCHED_INVALID;
    if(epoch!=s->epoch)return MID_SCHED_STALE;
    if(s->phase==MID_SCHED_BLOCKED)return MID_SCHED_UNCERTAIN;
    if(s->phase==MID_SCHED_IDLE)return MID_SCHED_STATE;
    return MID_SCHED_OK;
}
static int advance(struct mid_scheduler *s,uint32_t now)
{
    notice(s);
    if(now<s->now)return block(s,MID_SCHED_CLOCK);
    s->now=now;enforce(s);return MID_SCHED_OK;
}
static void drain(struct mid_scheduler *s)
{
    s->phase=MID_SCHED_DRAINING;
    enforce(s);
}
int mid_sched_init(struct mid_scheduler *s,uint32_t max_age,uint32_t evidence_age)
{
    if(!s||!max_age||!evidence_age)return MID_SCHED_INVALID;
    memset(s,0,sizeof(*s));s->max_age=max_age;s->evidence_age=evidence_age;
    return MID_SCHED_OK;
}
int mid_sched_begin(struct mid_scheduler *s,uint32_t epoch,uint32_t now)
{
    uint32_t max_age,evidence_age;
    if(!s||!s->max_age||!epoch)return MID_SCHED_INVALID;
    if(epoch<=s->epoch)return MID_SCHED_STALE;
    if(s->phase==MID_SCHED_BLOCKED)return MID_SCHED_UNCERTAIN;
    if(s->phase!=MID_SCHED_IDLE)return MID_SCHED_STATE;
    if(now<s->now){notice(s);return block(s,MID_SCHED_CLOCK);}
    max_age=s->max_age;evidence_age=s->evidence_age;
    memset(s,0,sizeof(*s));s->max_age=max_age;s->evidence_age=evidence_age;
    s->phase=MID_SCHED_ACTIVE;s->epoch=epoch;s->now=now;return MID_SCHED_OK;
}
int mid_sched_tick(struct mid_scheduler *s,uint32_t epoch,uint32_t now)
{
    int rc=current(s,epoch);return rc?rc:advance(s,now);
}
int mid_sched_observe(struct mid_scheduler *s,uint32_t epoch,uint32_t now,uint32_t seq,unsigned priority)
{
    int rc=current(s,epoch);
    if(rc)return rc;
    if(!seq||priority>1u)return MID_SCHED_INVALID;
    if(seq<=s->observation)return MID_SCHED_STALE;
    if((rc=advance(s,now)))return rc;
    s->observation=seq;s->observed_ms=now;s->priority=priority;
    enforce(s);return MID_SCHED_OK;
}
int mid_sched_claim(struct mid_scheduler *s,uint32_t epoch,uint32_t now,uint32_t record)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!record)return MID_SCHED_INVALID;
    if(s->phase!=MID_SCHED_ACTIVE)return MID_SCHED_STATE;
    if(record<=s->last_record)return MID_SCHED_STALE;
    if(record-s->last_record!=1u)return MID_SCHED_GAP;
    if((rc=advance(s,now)))return rc;
    if(s->decoding||admission(s))return MID_SCHED_WAIT;
    s->last_record=s->decoding=record;return MID_SCHED_OK;
}
int mid_sched_done(struct mid_scheduler *s,uint32_t epoch,uint32_t now,uint32_t record,unsigned consumed)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!record||consumed>1u)return MID_SCHED_INVALID;
    if(!s->decoding||record!=s->decoding)return MID_SCHED_STALE;
    if((rc=advance(s,now)))return rc;
    s->decoding=0;
    if(!consumed)drain(s);
    return MID_SCHED_OK;
}
int mid_sched_offer(struct mid_scheduler *s,uint32_t epoch,uint32_t now,uint32_t record,uint32_t frame,uint32_t capture)
{
    enum mid_sched_drop reason;
    int rc=current(s,epoch);if(rc)return rc;
    if(!record||!frame||capture>now)return MID_SCHED_INVALID;
    if(record!=s->decoding||frame<=s->last_frame||capture<s->last_capture)return MID_SCHED_STALE;
    if((rc=advance(s,now)))return rc;
    s->last_frame=frame;s->last_capture=capture;
    reason=admission(s);
    if(!reason&&now-capture>s->max_age)reason=MID_SCHED_DROP_AGE;
    if(reason){s->input_drop=reason;return MID_SCHED_DROPPED;}
    rc=s->pending.id?MID_SCHED_REPLACED:MID_SCHED_OK;
    discard(s,MID_SCHED_DROP_REPLACED);
    s->pending=(struct mid_sched_frame){frame,capture};return rc;
}
int mid_sched_take(struct mid_scheduler *s,uint32_t epoch,uint32_t now)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(s->phase!=MID_SCHED_ACTIVE)return MID_SCHED_STATE;
    if((rc=advance(s,now)))return rc;
    if(admission(s)||s->active.id||!s->pending.id)return MID_SCHED_WAIT;
    s->active=s->pending;s->pending=(struct mid_sched_frame){0,0};
    return MID_SCHED_OK;
}
int mid_sched_retire(struct mid_scheduler *s,uint32_t epoch,uint32_t now,uint32_t frame,unsigned confirmed)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!frame||confirmed>1u)return MID_SCHED_INVALID;
    if(frame!=s->active.id)return MID_SCHED_STALE;
    if((rc=advance(s,now)))return rc;
    if(!confirmed)return block(s,MID_SCHED_UNCERTAIN);
    s->active=(struct mid_sched_frame){0,0};s->stop=0;return MID_SCHED_OK;
}
int mid_sched_end(struct mid_scheduler *s,uint32_t epoch,uint32_t now)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(s->phase!=MID_SCHED_ACTIVE)return MID_SCHED_STATE;
    if((rc=advance(s,now)))return rc;
    drain(s);return MID_SCHED_OK;
}
int mid_sched_close(struct mid_scheduler *s,uint32_t epoch,uint32_t now,unsigned confirmed)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(confirmed>1u)return MID_SCHED_INVALID;
    if(s->phase!=MID_SCHED_DRAINING)return MID_SCHED_STATE;
    if((rc=advance(s,now)))return rc;
    if(!confirmed)return block(s,MID_SCHED_UNCERTAIN);
    if(s->active.id||s->decoding)return MID_SCHED_WAIT;
    s->phase=MID_SCHED_IDLE;return MID_SCHED_OK;
}
