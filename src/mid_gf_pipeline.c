#include "mid_gf_pipeline.h"

#define INVALID MID_GF_GUARD_INVALID
#define WRONG MID_GF_GUARD_WRONG_PHASE
#define BLOCK MID_GF_GUARD_RECOVERY_REQUIRED
static int block(struct mid_gf_pipeline *p)
{
    /* Coordinator is the sole authority: never reuse either child, even
     * if a child had already accepted an observation or retired. */
    p->phase=MID_PIPE_BLOCKED;
    (void)mid_mem_invalidate(&p->memory);
    return BLOCK;
}
static int phase(struct mid_gf_pipeline *p,enum mid_pipe_phase expected)
{
    if(!p)return INVALID;
    if(p->phase==MID_PIPE_BLOCKED)return BLOCK;
    if(p->phase==expected)return 0;
    /* An out-of-order report/operation during a live transaction is
     * ambiguous, so latch. A never-used or retired guard is not reusable. */
    if(p->phase==MID_PIPE_NEW || p->phase==MID_PIPE_RETIRED)return WRONG;
    return block(p);
}
struct range { uintptr_t a,b; };
static int range(const void *p,size_t n,struct range *r)
{
    uintptr_t a=(uintptr_t)p;
    if(!p || !n || n>(uintptr_t)-1-a)return 0;
    r->a=a;r->b=a+(uintptr_t)n;return 1;
}
static int disjoint(struct range a,struct range b)
{
    return a.b<=b.a || b.b<=a.a;
}
static int layer_equal(const struct mid_gf_layer_key *a,const struct mid_gf_layer_key *b)
{
    return a->device==b->device && a->display==b->display &&
           a->id==b->id && a->token==b->token;
}
static int observe(struct mid_gf_pipeline *p,const struct mid_sync_observation *o,
                   uint32_t front,uint32_t tag,unsigned priority_allowed)
{
    if(!o || o->source!=MID_GF_EVIDENCE_INDEPENDENT ||
       !layer_equal(&p->sync.layer,&o->layer) || o->owner!=p->sync.owner ||
       o->lease!=p->sync.lease || o->sequence<=p->last_sequence ||
       o->front!=front || o->state_tag!=tag || o->reconciled!=1 ||
       o->no_pending!=1 || o->priority>1 || (!priority_allowed && o->priority))
        return block(p);
    p->last_sequence=o->sequence;return 0;
}
static int baseline(struct mid_gf_pipeline *p,const struct mid_sync_observation *o,
                    unsigned priority_allowed)
{
    return observe(p,o,p->sync.baseline_front,p->sync.baseline_tag,priority_allowed);
}
static int candidate(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    return observe(p,o,p->candidate,p->sync.candidate_tag,1);
}
int mid_pipe_init(struct mid_gf_pipeline *p,const struct mid_mem_desc *front,
                  const struct mid_mem_desc *stage,const struct mid_sync_observation *o)
{
    struct range a,b,c;
    int rc=phase(p,MID_PIPE_NEW);
    if(rc)return rc;
    if(mid_mem_validate_pair(front,stage) || !o ||
       !range(front->base,front->map_bytes,&a) || !range(stage->base,stage->map_bytes,&b) ||
       !range(p,sizeof *p,&c) || !disjoint(a,c) || !disjoint(b,c))return INVALID;
    if(o->layer.device!=front->key.device || o->layer.display!=front->key.display ||
       o->front!=front->key.token)return block(p);
    if(mid_mem_init(&p->memory,front,stage) || mid_sync_init(&p->sync,o))return block(p);
    p->baseline=*front;p->candidate=stage->key.token;p->generation=stage->generation;
    p->last_sequence=o->sequence;p->phase=MID_PIPE_READY;return 0;
}
int mid_pipe_prepare(struct mid_gf_pipeline *p,uint32_t frame,uint32_t context,
                     uint32_t tag,const struct mid_sync_observation *o)
{
    int rc=phase(p,MID_PIPE_READY);
    if(rc)return rc;
    if(!context || baseline(p,o,0) ||
       mid_sync_prepare(&p->sync,frame,p->candidate,p->generation,tag,o))return block(p);
    p->context=context;p->frame=frame;p->phase=MID_PIPE_BIND_AUTH;return 0;
}
int mid_pipe_bind_report(struct mid_gf_pipeline *p,uint32_t gen,uint32_t context,
                         int status,unsigned verified)
{
    int rc=phase(p,MID_PIPE_BIND_AUTH);
    if(rc)return rc;
    if(gen!=p->generation || context!=p->context ||
       mid_mem_bind_report(&p->memory,gen,context,status,verified))return block(p);
    p->phase=MID_PIPE_BOUND;return 0;
}
struct sink {struct mid_gf_pipeline *p;mid_pipe_cancel cancel;void *context;};
static int band(void *ctx,unsigned first,unsigned rows,const uint8_t *data,size_t pitch)
{
    struct sink *s=ctx;
    if(s->cancel && s->cancel(s->context))return -1;
    return mid_mem_write_rows(&s->p->memory,s->p->generation,first,rows,data,pitch,rows*pitch);
}
int mid_pipe_render(struct mid_gf_pipeline *p,const struct mid_sync_observation *o,
                    struct mid_plane y,struct mid_plane u,struct mid_plane v,
                    enum mid_matrix matrix,unsigned band_rows,uint8_t *scratch,size_t scratch_len,
                    mid_pipe_cancel cancel,void *ctx)
{
    struct sink s;
    struct range r[7];unsigned i,j,w,h;
    int rc=phase(p,MID_PIPE_BOUND);
    if(rc)return rc;
    w=p->baseline.key.width;h=p->baseline.key.height;
    if(baseline(p,o,0) || mid_validate_bands(y,u,v,w,h,matrix,band_rows,scratch,scratch_len))
        return block(p);
    /* The existing renderer checks extents, not aliasing. Refuse all
     * overlap of the supplied complete storage intervals, including unused
     * padding, scratch and coordinator storage, before any conversion. */
    if(!range(y.data,y.len,&r[0])||!range(u.data,u.len,&r[1])||
       !range(v.data,v.len,&r[2])||!range(scratch,scratch_len,&r[3])||
       !range(p->baseline.base,p->baseline.map_bytes,&r[4])||
       !range(p->memory.staging.base,p->memory.staging.map_bytes,&r[5])||
       !range(p,sizeof *p,&r[6]))return block(p);
    for(i=0;i<7;i++)for(j=i+1;j<7;j++)if(!disjoint(r[i],r[j]))return block(p);
    if(cancel && cancel(ctx))return block(p);
    if(mid_mem_begin(&p->memory,p->generation,1))return block(p);
    s.p=p;s.cancel=cancel;s.context=ctx;
    if(mid_render_bands(y,u,v,w,h,matrix,band_rows,scratch,scratch_len,band,&s))
        return block(p);
    if(cancel && cancel(ctx))return block(p);
    p->phase=MID_PIPE_RENDERED;return 0;
}
int mid_pipe_finish(struct mid_gf_pipeline *p,int status,const struct mid_sync_completion *c)
{
    int rc=phase(p,MID_PIPE_RENDERED);
    if(rc)return rc;
    if(status || mid_sync_complete(&p->sync,c) ||
       mid_mem_seal_report(&p->memory,p->generation,status,1))return block(p);
    p->phase=MID_PIPE_FINISHED;return 0;
}
int mid_pipe_authorize_update(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    int rc=phase(p,MID_PIPE_FINISHED);
    if(rc)return rc;
    if(p->memory.phase!=MID_MEM_SEALED || baseline(p,o,0) ||
       mid_sync_authorize_update(&p->sync,o))return block(p);
    p->phase=MID_PIPE_UPDATE_AUTH;return 0;
}
int mid_pipe_update_report(struct mid_gf_pipeline *p,int status)
{
    int rc=phase(p,MID_PIPE_UPDATE_AUTH);
    if(rc)return rc;
    if(mid_sync_update_report(&p->sync,status))return block(p);
    p->phase=MID_PIPE_WAIT_FRONT;return 0;
}
int mid_pipe_confirm_front(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    int rc=phase(p,MID_PIPE_WAIT_FRONT);
    if(rc)return rc;
    if(candidate(p,o) || mid_sync_confirm_front(&p->sync,o))return block(p);
    p->phase=MID_PIPE_VISIBLE;return 0;
}
int mid_pipe_stop(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    if(!p)return INVALID;
    if(p->phase==MID_PIPE_BLOCKED)return BLOCK;
    if(p->phase==MID_PIPE_NEW || p->phase==MID_PIPE_RETIRED)return WRONG;
    if(p->phase==MID_PIPE_FINISHED){
        if(baseline(p,o,1) || mid_sync_stop(&p->sync,o))return block(p);
        p->phase=MID_PIPE_RESTORED;return 0;
    }
    if(p->phase==MID_PIPE_VISIBLE){
        if(candidate(p,o) || mid_sync_stop(&p->sync,o))return block(p);
        p->phase=MID_PIPE_RESTORE_AUTH;return 0;
    }
    return block(p);
}
int mid_pipe_restore_report(struct mid_gf_pipeline *p,int status)
{
    int rc=phase(p,MID_PIPE_RESTORE_AUTH);
    if(rc)return rc;
    if(mid_sync_restore_report(&p->sync,status))return block(p);
    p->phase=MID_PIPE_WAIT_RESTORE;return 0;
}
int mid_pipe_confirm_restore(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    int rc=phase(p,MID_PIPE_WAIT_RESTORE);
    if(rc)return rc;
    if(baseline(p,o,1) || mid_sync_confirm_restore(&p->sync,o))return block(p);
    p->phase=MID_PIPE_RESTORED;return 0;
}
int mid_pipe_authorize_unbind(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    int rc=phase(p,MID_PIPE_RESTORED);
    if(rc)return rc;
    if(p->memory.phase!=MID_MEM_SEALED || p->sync.phase!=MID_SYNC_RETIRED ||
       p->memory.context!=p->context || baseline(p,o,1))return block(p);
    p->phase=MID_PIPE_UNBIND_AUTH;return 0;
}
int mid_pipe_unbind_report(struct mid_gf_pipeline *p,uint32_t gen,uint32_t context,
                           int status,unsigned cleared)
{
    int rc=phase(p,MID_PIPE_UNBIND_AUTH);
    if(rc)return rc;
    if(gen!=p->generation || context!=p->context ||
       mid_mem_unbind_report(&p->memory,gen,context,status,cleared))return block(p);
    p->phase=MID_PIPE_UNBOUND;return 0;
}
int mid_pipe_authorize_release(struct mid_gf_pipeline *p,const struct mid_sync_observation *o)
{
    int rc=phase(p,MID_PIPE_UNBOUND);
    if(rc)return rc;
    if(p->memory.phase!=MID_MEM_UNBOUND || baseline(p,o,1) ||
       mid_sync_authorize_release(&p->sync,p->candidate,p->generation,o) ||
       mid_mem_authorize_release(&p->memory,p->generation,1))return block(p);
    p->phase=MID_PIPE_RELEASE_AUTH;return 0;
}
int mid_pipe_release_report(struct mid_gf_pipeline *p,uint32_t gen,int status,unsigned released)
{
    int rc=phase(p,MID_PIPE_RELEASE_AUTH);
    if(rc)return rc;
    if(status || gen!=p->generation || mid_mem_release_report(&p->memory,gen,released))
        return block(p);
    p->phase=MID_PIPE_RETIRED;return 0;
}
int mid_pipe_invalidate(struct mid_gf_pipeline *p)
{
    if(!p)return INVALID;
    if(p->phase==MID_PIPE_NEW || p->phase==MID_PIPE_RETIRED)return WRONG;
    return block(p);
}
