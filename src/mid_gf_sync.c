#include "mid_gf_sync.h"

static int same_layer(const struct mid_gf_layer_key *a,const struct mid_gf_layer_key *b)
{
    return a->device==b->device && a->display==b->display &&
           a->id==b->id && a->token==b->token;
}
static int block(struct mid_sync_guard *g)
{
    if(g)g->phase=MID_SYNC_BLOCKED;
    return MID_GF_GUARD_RECOVERY_REQUIRED;
}
static int phase(struct mid_sync_guard *g,enum mid_sync_phase expected)
{
    if(!g)return MID_GF_GUARD_INVALID;
    if(g->phase==MID_SYNC_BLOCKED)return MID_GF_GUARD_RECOVERY_REQUIRED;
    return g->phase==expected?MID_GF_GUARD_OK:MID_GF_GUARD_WRONG_PHASE;
}
static int credible(const struct mid_sync_observation *o)
{
    return o && o->source==MID_GF_EVIDENCE_INDEPENDENT && o->layer.device &&
           o->layer.display && o->layer.token && o->owner && o->lease &&
           o->sequence && o->front && o->state_tag &&
           o->reconciled==1 && o->no_pending==1 && o->priority<=1;
}
static int reconcile(struct mid_sync_guard *g,const struct mid_sync_observation *o,
                     uint32_t front,uint32_t tag,unsigned allow_priority)
{
    if(!credible(o) || !same_layer(&g->layer,&o->layer) ||
       g->owner!=o->owner || g->lease!=o->lease || o->sequence<=g->sequence ||
       o->front!=front || o->state_tag!=tag || (!allow_priority && o->priority))
        return block(g);
    g->sequence=o->sequence;
    return MID_GF_GUARD_OK;
}
int mid_sync_init(struct mid_sync_guard *g,const struct mid_sync_observation *o)
{
    int rc=phase(g,MID_SYNC_NEW);
    if(rc)return rc;
    if(!credible(o) || o->priority)return block(g);
    g->layer=o->layer;g->owner=o->owner;g->lease=o->lease;
    g->sequence=o->sequence;g->baseline_front=o->front;g->baseline_tag=o->state_tag;
    g->phase=MID_SYNC_IDLE;
    return 0;
}
int mid_sync_prepare(struct mid_sync_guard *g,uint32_t frame,uint32_t surface,
                     uint32_t generation,uint32_t tag,const struct mid_sync_observation *o)
{
    int rc=phase(g,MID_SYNC_IDLE);
    if(rc)return rc;
    if(!frame || !surface || !generation || !tag || surface==g->baseline_front)
        return block(g);
    rc=reconcile(g,o,g->baseline_front,g->baseline_tag,0);
    if(rc)return rc;
    g->frame=frame;g->candidate=surface;g->generation=generation;g->candidate_tag=tag;
    g->phase=MID_SYNC_PREPARED;return 0;
}
int mid_sync_complete(struct mid_sync_guard *g,const struct mid_sync_completion *c)
{
    int rc=phase(g,MID_SYNC_PREPARED);
    if(rc)return rc;
    if(!c || c->source!=MID_SYNC_COMPLETION_INDEPENDENT || c->complete!=1 ||
       !same_layer(&g->layer,&c->layer) || c->owner!=g->owner || c->lease!=g->lease ||
       c->frame!=g->frame || c->candidate!=g->candidate || c->generation!=g->generation)
        return block(g);
    g->phase=MID_SYNC_COMPLETE;return 0;
}
int mid_sync_authorize_update(struct mid_sync_guard *g,const struct mid_sync_observation *o)
{
    int rc=phase(g,MID_SYNC_COMPLETE);
    if(rc)return rc;
    if(g->stop)return block(g);
    rc=reconcile(g,o,g->baseline_front,g->baseline_tag,0);
    if(rc)return rc;
    g->phase=MID_SYNC_UPDATE_AUTH;return 0;
}
int mid_sync_update_report(struct mid_sync_guard *g,int status)
{
    int rc=phase(g,MID_SYNC_UPDATE_AUTH);
    if(rc)return rc;
    if(status)return block(g);
    g->phase=MID_SYNC_WAIT_FRONT;return 0;
}
int mid_sync_confirm_front(struct mid_sync_guard *g,const struct mid_sync_observation *o)
{
    int rc=phase(g,MID_SYNC_WAIT_FRONT);
    if(rc)return rc;
    /* If priority arrived, allow read-only reconciliation; the caller may
     * immediately stop but no further publication may be authorized. */
    rc=reconcile(g,o,g->candidate,g->candidate_tag,1);
    if(rc)return rc;
    g->stop=o->priority;g->phase=MID_SYNC_VISIBLE;return 0;
}
int mid_sync_stop(struct mid_sync_guard *g,const struct mid_sync_observation *o)
{
    int rc;
    if(!g)return MID_GF_GUARD_INVALID;
    if(g->phase==MID_SYNC_BLOCKED)return MID_GF_GUARD_RECOVERY_REQUIRED;
    if(g->phase==MID_SYNC_NEW || g->phase==MID_SYNC_RETIRED)
        return MID_GF_GUARD_WRONG_PHASE;
    g->stop=1;
    if(g->phase==MID_SYNC_VISIBLE){
        rc=reconcile(g,o,g->candidate,g->candidate_tag,1);
        if(rc)return rc;
        g->phase=MID_SYNC_RESTORE_AUTH;return 0;
    }
    /* PREPARED may have an in-flight draw. It is not safe to retire merely
     * from layer readback; wait for independent completion or block. */
    if(g->phase==MID_SYNC_IDLE || g->phase==MID_SYNC_COMPLETE){
        rc=reconcile(g,o,g->baseline_front,g->baseline_tag,1);
        if(rc)return rc;
        g->phase=MID_SYNC_RETIRED;return 0;
    }
    return block(g);
}
int mid_sync_restore_report(struct mid_sync_guard *g,int status)
{
    int rc=phase(g,MID_SYNC_RESTORE_AUTH);
    if(rc)return rc;
    if(status)return block(g);
    g->phase=MID_SYNC_WAIT_RESTORE;return 0;
}
int mid_sync_confirm_restore(struct mid_sync_guard *g,const struct mid_sync_observation *o)
{
    int rc=phase(g,MID_SYNC_WAIT_RESTORE);
    if(rc)return rc;
    rc=reconcile(g,o,g->baseline_front,g->baseline_tag,1);
    if(rc)return rc;
    g->phase=MID_SYNC_RETIRED;return 0;
}
int mid_sync_authorize_release(struct mid_sync_guard *g,uint32_t surface,uint32_t generation,
                               const struct mid_sync_observation *o)
{
    int rc=phase(g,MID_SYNC_RETIRED);
    if(rc)return rc;
    if(!g->candidate || surface!=g->candidate || generation!=g->generation)
        return block(g);
    rc=reconcile(g,o,g->baseline_front,g->baseline_tag,1);
    if(rc)return rc;
    /* One-shot permission, not an actual release or a durable guarantee. */
    g->candidate=0;return 0;
}
