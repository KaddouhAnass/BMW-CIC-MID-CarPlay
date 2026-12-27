#include "mid_gf_recovery.h"

static int layer_equal(const struct mid_gf_layer_key *a,const struct mid_gf_layer_key *b)
{
    return a->device==b->device && a->display==b->display &&
           a->id==b->id && a->token==b->token;
}
static int boolean(unsigned v){return v<=1u;}
static int disjoint(const void *a,size_t na,const void *b,size_t nb)
{
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return a && b && na && nb && na<=UINTPTR_MAX-x && nb<=UINTPTR_MAX-y &&
           (x+na<=y || y+nb<=x);
}

/* Never infer the state of a native object from an old model pointer.
 * Only copy and compare stable local transaction identifiers. */
static int complete(const struct mid_gf_pipeline *p)
{
    if(!p || p->phase!=MID_PIPE_BLOCKED || p->memory.phase!=MID_MEM_BLOCKED ||
       !p->sync.layer.device || !p->sync.layer.display || !p->sync.layer.token ||
       !p->sync.owner || !p->sync.lease || !p->frame || !p->context ||
       !p->generation || !p->candidate || !p->baseline.key.token ||
       !p->baseline.generation || !p->sync.baseline_tag || !p->sync.candidate_tag ||
       p->sync.baseline_tag==p->sync.candidate_tag ||
       p->baseline.key.token==p->candidate || !p->last_sequence ||
       p->baseline.key.device!=p->sync.layer.device ||
       p->baseline.key.display!=p->sync.layer.display ||
       p->baseline.key.token!=p->sync.baseline_front ||
       p->memory.staging.key.device!=p->sync.layer.device ||
       p->memory.staging.key.display!=p->sync.layer.display ||
       p->memory.staging.key.token!=p->candidate ||
       p->memory.staging.generation!=p->generation ||
       p->sync.frame!=p->frame || p->sync.generation!=p->generation ||
       (p->sync.candidate!=p->candidate && p->sync.candidate!=0) ||
       !p->sync.sequence || p->sync.sequence>p->last_sequence)
        return 0;
    return 1;
}
int mid_recovery_capture(const struct mid_gf_pipeline *p,uint32_t incident,
                         uint32_t boot,uint32_t epoch,uint32_t cut,
                         uint32_t revision,struct mid_recovery_anchor *a)
{
    struct mid_recovery_anchor v;
    if(!a || !complete(p) || !incident || !boot || !epoch || !revision ||
       cut<p->last_sequence || cut==UINT32_MAX)
        return MID_GF_GUARD_INVALID;
    /* No output writes into the guard or either original recorded mapping.
     * Only integer interval checks; these pointers are never followed. */
    if(!disjoint(a,sizeof *a,p,sizeof *p) ||
       !disjoint(a,sizeof *a,p->baseline.base,p->baseline.map_bytes) ||
       !disjoint(a,sizeof *a,p->memory.staging.base,p->memory.staging.map_bytes))
        return MID_GF_GUARD_INVALID;
    v.incident=incident;v.boot=boot;v.observer_epoch=epoch;
    v.cut_sequence=cut;v.freeze_revision=revision;v.layer=p->sync.layer;
    v.owner=p->sync.owner;v.lease=p->sync.lease;v.frame=p->frame;
    v.context=p->context;v.generation=p->generation;
    v.baseline=p->baseline.key.token;v.baseline_generation=p->baseline.generation;
    v.baseline_tag=p->sync.baseline_tag;v.candidate=p->candidate;
    v.candidate_tag=p->sync.candidate_tag;
    *a=v;return 0;
}
static int same_anchor(const struct mid_recovery_anchor *a,const struct mid_recovery_anchor *b)
{
    return a->incident==b->incident && a->boot==b->boot &&
           a->observer_epoch==b->observer_epoch && a->cut_sequence==b->cut_sequence &&
           a->freeze_revision==b->freeze_revision && layer_equal(&a->layer,&b->layer) &&
           a->owner==b->owner && a->lease==b->lease && a->frame==b->frame &&
           a->context==b->context && a->generation==b->generation &&
           a->baseline==b->baseline && a->baseline_generation==b->baseline_generation &&
           a->baseline_tag==b->baseline_tag && a->candidate==b->candidate &&
           a->candidate_tag==b->candidate_tag;
}
static enum mid_recovery_result sample(const struct mid_recovery_anchor *a,
                                        const struct mid_recovery_sample *s)
{
    if(!s || s->source!=MID_GF_EVIDENCE_INDEPENDENT || s->proof!=MID_REC_PROOF_ALL ||
       s->incident!=a->incident || s->boot!=a->boot || s->observer_epoch!=a->observer_epoch ||
       s->cut_sequence!=a->cut_sequence || s->begin_sequence<=a->cut_sequence || s->end_sequence<=s->begin_sequence ||
       s->revision_before!=a->freeze_revision || s->revision_after!=a->freeze_revision ||
       !layer_equal(&a->layer,&s->layer) || s->owner!=a->owner || s->lease!=a->lease ||
       s->frame!=a->frame || s->context!=a->context || s->generation!=a->generation ||
       s->baseline!=a->baseline || s->baseline_generation!=a->baseline_generation ||
       s->baseline_tag!=a->baseline_tag || s->candidate!=a->candidate ||
       s->candidate_tag!=a->candidate_tag || s->baseline_intact!=1 ||
       s->reconciled!=1 || s->no_pending!=1 || s->no_work!=1 || s->no_foreign_refs!=1 ||
       !boolean(s->priority) || !boolean(s->mapped) || !boolean(s->bound) ||
       !boolean(s->caches_clear) || !boolean(s->released) ||
       !boolean(s->candidate_visible) || !boolean(s->candidate_complete))
        return MID_REC_UNRESOLVED;
    /* Cross-check lifetime claims, including explicit context cache evidence.
     * A released generation must have an independently verified tombstone,
     * not merely an absent pointer or a successful wrapper return. */
    if(s->mapped==s->released ||
       (s->bound && (!s->mapped || s->bound_context!=a->context || s->caches_clear)) ||
       (!s->bound && (s->bound_context || !s->caches_clear)) ||
       (s->released && s->candidate_complete))
        return MID_REC_UNRESOLVED;
    if(s->front==a->candidate && s->state_tag==a->candidate_tag){
        if(!s->candidate_visible || !s->candidate_complete || !s->mapped || !s->bound)
            return MID_REC_UNRESOLVED;
        return MID_REC_CANDIDATE_VISIBLE;
    }
    if(s->front!=a->baseline || s->state_tag!=a->baseline_tag || s->candidate_visible)
        return MID_REC_UNRESOLVED;
    if(s->released)return MID_REC_BASELINE_RELEASED;
    return s->bound?MID_REC_BASELINE_BOUND:MID_REC_BASELINE_UNBOUND;
}
enum mid_recovery_result mid_recovery_assess(const struct mid_gf_pipeline *p,
    const struct mid_recovery_anchor *a,const struct mid_recovery_sample *first,
    const struct mid_recovery_sample *second)
{
    struct mid_recovery_anchor expected;
    enum mid_recovery_result x,y;
    if(!a || !first || !second ||
       mid_recovery_capture(p,a->incident,a->boot,a->observer_epoch,
                            a->cut_sequence,a->freeze_revision,&expected) ||
       !same_anchor(a,&expected))
        return MID_REC_UNRESOLVED;
    x=sample(a,first);y=sample(a,second);
    if(x==MID_REC_UNRESOLVED || x!=y || second->begin_sequence<=first->end_sequence ||
       first->priority!=second->priority ||
       first->candidate_complete!=second->candidate_complete)
        return MID_REC_UNRESOLVED;
    return x;
}
