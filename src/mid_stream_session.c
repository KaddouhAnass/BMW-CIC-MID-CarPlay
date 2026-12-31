#include "mid_stream_session.h"
#include <string.h>

static int separate(const void *a,size_t an,const void *b,size_t bn)
{
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return a&&b&&an&&bn&&an<=UINTPTR_MAX-x&&bn<=UINTPTR_MAX-y&&
           (x+an<=y||y+bn<=x);
}
static void clear_buffers(struct mid_stream_session *s)
{
    memset(s->nal.receiver.scratch,0,s->nal.receiver.capacity);
    memset(s->nal.work,0,s->nal.work_bytes);
}
int mid_session_init(struct mid_stream_session *s,uint8_t *rx,size_t cap,
                     uint8_t *work,size_t work_bytes,mid_session_event open,
                     mid_nal_consumer consume,mid_session_event flush,
                     mid_session_event close,void *ctx)
{
    int rc;
    if(!s||!open||!consume||!flush||!close||
       !separate(s,sizeof(*s),rx,cap)||!separate(s,sizeof(*s),work,work_bytes))
        return MID_STREAM_ARGUMENT;
    rc=mid_nal_init(&s->nal,rx,cap,work,work_bytes,consume,ctx);
    if(rc)return rc;
    s->phase=MID_SESSION_IDLE;s->epoch=0;s->last_end=MID_STREAM_OK;
    s->open=open;s->flush=flush;s->close=close;s->context=ctx;
    clear_buffers(s);
    return MID_STREAM_OK;
}
static int current(const struct mid_stream_session *s,uint32_t epoch)
{
    if(!s||!s->open||!epoch)return MID_STREAM_ARGUMENT;
    if(epoch!=s->epoch)return MID_STREAM_STALE;
    if(s->phase==MID_SESSION_BLOCKED)return MID_SESSION_BLOCKED_ERROR;
    return MID_STREAM_OK;
}
int mid_session_begin(struct mid_stream_session *s,uint32_t epoch)
{
    int rc;
    if(!s||!s->open||!epoch)return MID_STREAM_ARGUMENT;
    if(epoch<=s->epoch)return MID_STREAM_STALE;
    if(s->phase==MID_SESSION_BLOCKED)return MID_SESSION_BLOCKED_ERROR;
    if(s->phase!=MID_SESSION_IDLE)return MID_STREAM_STATE;
    rc=mid_nal_begin(&s->nal,epoch);if(rc)return rc;
    s->epoch=epoch;s->last_end=MID_STREAM_OK;
    /* No retry or automatic cleanup after uncertain initialization. */
    if(s->open(s->context,epoch)){
        s->last_end=mid_nal_end(&s->nal,epoch);
        s->phase=MID_SESSION_BLOCKED;
        return MID_SESSION_OPEN_ERROR;
    }
    s->phase=MID_SESSION_ACTIVE;
    return MID_STREAM_OK;
}
int mid_session_feed(struct mid_stream_session *s,uint32_t epoch,const uint8_t *p,size_t n)
{
    int rc=current(s,epoch);
    if(rc)return rc;
    if(s->phase!=MID_SESSION_ACTIVE)return MID_STREAM_STATE;
    if(n&&!separate(s,sizeof(*s),p,n))p=0;
    rc=mid_nal_feed(&s->nal,epoch,p,n);
    if(rc)s->phase=MID_SESSION_FAILED;
    return rc;
}
static int close_session(struct mid_stream_session *s,uint32_t epoch,int outcome)
{
    if(s->close(s->context,epoch)){
        s->phase=MID_SESSION_BLOCKED;
        return MID_SESSION_CLOSE_ERROR;
    }
    clear_buffers(s);
    s->phase=MID_SESSION_IDLE;
    return outcome;
}
int mid_session_finish(struct mid_stream_session *s,uint32_t epoch)
{
    int rc=current(s,epoch);
    if(rc)return rc;
    if(s->phase!=MID_SESSION_ACTIVE)return MID_STREAM_STATE;
    s->last_end=mid_nal_end(&s->nal,epoch);
    rc=s->last_end;
    if(rc==MID_STREAM_OK&&s->flush(s->context,epoch))rc=MID_SESSION_FLUSH_ERROR;
    return close_session(s,epoch,rc);
}
int mid_session_abort(struct mid_stream_session *s,uint32_t epoch)
{
    int rc=current(s,epoch);
    if(rc)return rc;
    if(s->phase!=MID_SESSION_ACTIVE&&s->phase!=MID_SESSION_FAILED)
        return MID_STREAM_STATE;
    s->last_end=mid_nal_end(&s->nal,epoch);
    /* Discard even on a clean record boundary. Do not flush. */
    return close_session(s,epoch,MID_STREAM_OK);
}
