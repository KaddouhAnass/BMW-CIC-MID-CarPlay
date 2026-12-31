#include "mid_frame_slot.h"
#include <string.h>

static int disjoint(const void *a,size_t an,const void *b,size_t bn)
{
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return a&&b&&an&&bn&&an<=UINTPTR_MAX-x&&bn<=UINTPTR_MAX-y&&
           (x+an<=y||y+bn<=x);
}
static int current(const struct mid_frame_slot *s,uint32_t epoch)
{
    if(!s||!s->data||!epoch)return MID_SLOT_ARGUMENT;
    if(epoch!=s->epoch)return MID_SLOT_STALE;
    if(s->phase==MID_SLOT_BLOCKED)return MID_SLOT_UNCERTAIN;
    if(s->phase==MID_SLOT_IDLE)return MID_SLOT_STATE;
    return MID_SLOT_OK;
}
static void empty(struct mid_frame_slot *s)
{
    memset(s->data,0,s->bytes);s->id=0;s->phase=MID_SLOT_EMPTY;
}
int mid_slot_init(struct mid_frame_slot *s,uint8_t *data,size_t n)
{
    if(!s||!disjoint(s,sizeof(*s),data,n))return MID_SLOT_ARGUMENT;
    memset(s,0,sizeof(*s));s->data=data;s->bytes=n;
    memset(data,0,n);return MID_SLOT_OK;
}
int mid_slot_begin(struct mid_frame_slot *s,uint32_t epoch)
{
    if(!s||!s->data||!epoch)return MID_SLOT_ARGUMENT;
    if(epoch<=s->epoch)return MID_SLOT_STALE;
    if(s->phase==MID_SLOT_BLOCKED)return MID_SLOT_UNCERTAIN;
    if(s->phase!=MID_SLOT_IDLE)return MID_SLOT_STATE;
    s->epoch=epoch;s->last_id=0;empty(s);return MID_SLOT_OK;
}
int mid_slot_store(struct mid_frame_slot *s,uint32_t epoch,uint32_t id,const uint8_t *src,size_t n)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!id||n!=s->bytes||!disjoint(src,n,s,sizeof(*s))||!disjoint(src,n,s->data,s->bytes))
        return MID_SLOT_ARGUMENT;
    if(id<=s->last_id)return MID_SLOT_STALE;
    if(s->phase!=MID_SLOT_EMPTY)return MID_SLOT_STATE;
    memcpy(s->data,src,n);s->id=s->last_id=id;s->phase=MID_SLOT_WAITING;
    return MID_SLOT_OK;
}
int mid_slot_discard(struct mid_frame_slot *s,uint32_t epoch,uint32_t id)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!id)return MID_SLOT_ARGUMENT;
    if(id!=s->id)return MID_SLOT_STALE;
    if(s->phase!=MID_SLOT_WAITING)return MID_SLOT_STATE;
    empty(s);return MID_SLOT_OK;
}
int mid_slot_take(struct mid_frame_slot *s,uint32_t epoch,uint32_t id)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!id)return MID_SLOT_ARGUMENT;
    if(id!=s->id)return MID_SLOT_STALE;
    if(s->phase!=MID_SLOT_WAITING)return MID_SLOT_STATE;
    s->phase=MID_SLOT_ACTIVE;return MID_SLOT_OK;
}
int mid_slot_retire(struct mid_frame_slot *s,uint32_t epoch,uint32_t id,unsigned confirmed)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(!id||confirmed>1u)return MID_SLOT_ARGUMENT;
    if(id!=s->id)return MID_SLOT_STALE;
    if(s->phase!=MID_SLOT_ACTIVE)return MID_SLOT_STATE;
    if(!confirmed){s->phase=MID_SLOT_BLOCKED;return MID_SLOT_UNCERTAIN;}
    empty(s);return MID_SLOT_OK;
}
int mid_slot_close(struct mid_frame_slot *s,uint32_t epoch)
{
    int rc=current(s,epoch);if(rc)return rc;
    if(s->phase!=MID_SLOT_EMPTY)return MID_SLOT_STATE;
    s->phase=MID_SLOT_IDLE;return MID_SLOT_OK;
}
