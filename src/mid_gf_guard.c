#include "mid_gf_guard.h"

static int geometry(unsigned w,unsigned h,enum mid_gf_format f)
{
    return w && h && w<=800u && h<=480u && !(w&1u) && !(h&1u)
        && f==MID_GF_ARGB1555_LE;
}
static int valid_layer(const struct mid_gf_layer_key *k)
{
    return k && k->device && k->display && k->token;
}
static int same_layer(const struct mid_gf_layer_key *a,
                      const struct mid_gf_layer_key *b)
{
    return a->device==b->device && a->display==b->display
        && a->id==b->id && a->token==b->token;
}

int mid_gf_validate_create(const struct mid_gf_create_request *r)
{
    size_t i,j;
    if (!r || !r->layers || !r->count || r->count>16u || r->flags
        || !geometry(r->width,r->height,r->format))
        return MID_GF_GUARD_INVALID;
    for (i=0;i<r->count;++i) {
        const struct mid_gf_layer_key *k=&r->layers[i];
        if (!valid_layer(k) || k->device!=r->layers[0].device
            || k->display!=r->layers[0].display)
            return MID_GF_GUARD_INVALID;
        for (j=0;j<i;++j)
            if (k->token==r->layers[j].token || k->id==r->layers[j].id)
                return MID_GF_GUARD_INVALID;
    }
    return MID_GF_GUARD_OK;
}

int mid_gf_validate_stage(const struct mid_gf_layer_key *k,
                           const struct mid_gf_surface_key *s,size_t n,
                           unsigned w,unsigned h,enum mid_gf_format f)
{
    size_t i,j;
    if (!valid_layer(k) || !s || !n || n>4u || !geometry(w,h,f))
        return MID_GF_GUARD_INVALID;
    for (i=0;i<n;++i) {
        if (!s[i].token || s[i].device!=k->device || s[i].display!=k->display
            || s[i].width!=w || s[i].height!=h || s[i].format!=f)
            return MID_GF_GUARD_INVALID;
        for (j=0;j<i;++j)
            if (s[i].token==s[j].token) return MID_GF_GUARD_INVALID;
    }
    return MID_GF_GUARD_OK;
}

static int phase(const struct mid_gf_guard *g,enum mid_gf_guard_phase p)
{
    if (!g) return MID_GF_GUARD_INVALID;
    if (g->phase==MID_GF_BLOCKED) return MID_GF_GUARD_RECOVERY_REQUIRED;
    return g->phase==p?MID_GF_GUARD_OK:MID_GF_GUARD_WRONG_PHASE;
}
static int block(struct mid_gf_guard *g)
{
    g->phase=MID_GF_BLOCKED;
    return MID_GF_GUARD_RECOVERY_REQUIRED;
}
int mid_gf_guard_uncertain(struct mid_gf_guard *g)
{
    if (!g || g->phase==MID_GF_NEW) return MID_GF_GUARD_INVALID;
    return block(g);
}
int mid_gf_guard_init(struct mid_gf_guard *g,const struct mid_gf_layer_key *k,
                      uint32_t owner,unsigned w,unsigned h,enum mid_gf_format f)
{
    if (!g || !valid_layer(k) || !owner || !geometry(w,h,f))
        return MID_GF_GUARD_INVALID;
    if (g->phase==MID_GF_BLOCKED) return MID_GF_GUARD_RECOVERY_REQUIRED;
    if (g->phase!=MID_GF_NEW) return MID_GF_GUARD_WRONG_PHASE;
    g->layer=*k;
    g->owner=owner; g->width=w; g->height=h; g->format=f;
    g->last_sequence=0; g->confirmed_front=0; g->candidate=0;
    g->phase=MID_GF_IDLE;
    return MID_GF_GUARD_OK;
}

/* A combined wrapper query cannot prove actual server state. Only a trusted,
 * independently validated observation from outside this model is eligible.
 * Nothing here authenticates such an observation in the real vehicle. */
static int observe(struct mid_gf_guard *g,const struct mid_gf_observation *o,
                    uint32_t expected_front)
{
    if (!o || o->source!=MID_GF_EVIDENCE_INDEPENDENT
        || !same_layer(&o->layer,&g->layer) || o->owner!=g->owner
        || o->state_reconciled!=1u || !o->front
        || o->sequence<=g->last_sequence
        || (expected_front && o->front!=expected_front))
        return block(g);
    g->last_sequence=o->sequence;
    return MID_GF_GUARD_OK;
}
int mid_gf_guard_prepare(struct mid_gf_guard *g,const struct mid_gf_surface_key *s,
                         const struct mid_gf_observation *o)
{
    int rc=phase(g,MID_GF_IDLE);
    if (rc) return rc;
    rc=mid_gf_validate_stage(&g->layer,s,1,g->width,g->height,g->format);
    if (rc) return rc;
    rc=observe(g,o,g->confirmed_front);
    if (rc) return rc;
    g->confirmed_front=o->front;
    if (s->token==o->front) return MID_GF_GUARD_INVALID;
    g->candidate=s->token;
    g->phase=MID_GF_PREPARED;
    return MID_GF_GUARD_OK;
}

int mid_gf_guard_finish_report(struct mid_gf_guard *g,int wrapper_status,
                               unsigned independent_completion)
{
    int rc=phase(g,MID_GF_PREPARED);
    if (rc==MID_GF_GUARD_WRONG_PHASE && g->phase!=MID_GF_NEW) return block(g);
    if (rc) return rc;
    if (wrapper_status || independent_completion!=1u) return block(g);
    g->phase=MID_GF_FINISHED;
    return MID_GF_GUARD_OK;
}
int mid_gf_guard_authorize_update(struct mid_gf_guard *g,
                                  const struct mid_gf_observation *o)
{
    int rc=phase(g,MID_GF_FINISHED);
    if (rc) return rc;
    rc=observe(g,o,g->confirmed_front);
    if (rc) return rc;
    g->phase=MID_GF_UPDATE_AUTHORIZED;
    return MID_GF_GUARD_OK;
}
int mid_gf_guard_update_report(struct mid_gf_guard *g,int wrapper_status)
{
    int rc=phase(g,MID_GF_UPDATE_AUTHORIZED);
    if (rc==MID_GF_GUARD_WRONG_PHASE && g->phase!=MID_GF_NEW) return block(g);
    if (rc) return rc;
    if (wrapper_status) return block(g); /* never retry failed commit */
    g->phase=MID_GF_AWAITING_CONFIRMATION;
    return MID_GF_GUARD_OK;
}
int mid_gf_guard_confirm(struct mid_gf_guard *g,const struct mid_gf_observation *o)
{
    int rc=phase(g,MID_GF_AWAITING_CONFIRMATION);
    if (rc) return rc;
    rc=observe(g,o,g->candidate);
    if (rc) return rc;
    g->confirmed_front=g->candidate;
    g->candidate=0;
    g->phase=MID_GF_IDLE;
    return MID_GF_GUARD_OK;
}
int mid_gf_guard_cancel(struct mid_gf_guard *g,const struct mid_gf_observation *o)
{
    int rc;
    if (!g) return MID_GF_GUARD_INVALID;
    if (g->phase==MID_GF_BLOCKED || g->phase==MID_GF_UPDATE_AUTHORIZED
        || g->phase==MID_GF_AWAITING_CONFIRMATION) return block(g);
    if (g->phase!=MID_GF_PREPARED && g->phase!=MID_GF_FINISHED)
        return MID_GF_GUARD_WRONG_PHASE;
    rc=observe(g,o,g->confirmed_front);
    if (rc) return rc;
    g->candidate=0;
    g->phase=MID_GF_IDLE;
    return MID_GF_GUARD_OK;
}
