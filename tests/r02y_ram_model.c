#include "r02y_ram_model.h"
#include <string.h>
void r02y_model_init(struct r02y_model *m,const struct mid_mem_desc *f,
                     const struct mid_mem_desc *s,uint32_t frame,uint32_t lease)
{
    memset(m,0,sizeof *m);m->front=*f;m->stage=*s;
    m->layer.device=f->key.device;m->layer.display=f->key.display;
    m->layer.id=2;m->layer.token=3;m->owner=4;m->lease=lease;
    m->front_token=f->key.token;m->original_tag=0x100;m->tag=m->original_tag;
    m->candidate_tag=0x200;m->frame=frame;m->context=0x300;
    m->mapped=1;m->reconciled=1;
}
struct mid_sync_observation r02y_observe(struct r02y_model *m)
{
    struct mid_sync_observation o;
    memset(&o,0,sizeof o);
    o.source=MID_GF_EVIDENCE_INDEPENDENT; /* synthetic service-side model */
    o.layer=m->layer;o.owner=m->owner;o.lease=m->lease;o.sequence=++m->seq;
    o.front=m->front_token;o.state_tag=m->tag;o.reconciled=m->reconciled;
    o.no_pending=!m->pending;o.priority=m->priority;
    return o;
}
struct mid_sync_completion r02y_completion(const struct r02y_model *m)
{
    struct mid_sync_completion c;
    memset(&c,0,sizeof c);
    c.source=MID_SYNC_COMPLETION_INDEPENDENT; /* model only */
    c.layer=m->layer;c.owner=m->owner;c.lease=m->lease;c.frame=m->frame;
    c.candidate=m->stage.key.token;c.generation=m->stage.generation;
    c.complete=m->marked_complete;
    return c;
}
static int original(const struct r02y_model *m)
{
    return m->front_token==m->front.key.token && m->tag==m->original_tag &&
           m->reconciled && !m->pending;
}
int r02y_bind(struct r02y_model *m,const struct mid_gf_pipeline *p)
{
    if(p->phase!=MID_PIPE_BIND_AUTH || !original(m) || m->bound || !m->mapped || m->priority)return -1;
    m->binds++;m->bound=1;return 0;
}
int r02y_finish(struct r02y_model *m,const struct mid_gf_pipeline *p)
{
    if(p->phase!=MID_PIPE_RENDERED || !original(m) || !m->bound || !m->mapped)return -1;
    /* Synthetic completion after synchronous RAM rendering, not a hardware fence. */
    m->marked_complete=1;return 0;
}
int r02y_update(struct r02y_model *m,const struct mid_gf_pipeline *p,unsigned apply)
{
    if(p->phase!=MID_PIPE_UPDATE_AUTH || !original(m) || !m->bound || !m->mapped ||
       !m->marked_complete || m->priority)return -1;
    m->updates++;
    if(apply){m->front_token=m->stage.key.token;m->tag=m->candidate_tag;}
    return 0;
}
int r02y_restore(struct r02y_model *m,const struct mid_gf_pipeline *p,unsigned apply)
{
    if(p->phase!=MID_PIPE_RESTORE_AUTH || m->front_token!=m->stage.key.token ||
       m->tag!=m->candidate_tag || m->pending || !m->reconciled || !m->mapped)return -1;
    m->restores++;
    if(apply){m->front_token=m->front.key.token;m->tag=m->original_tag;}
    return 0;
}
int r02y_unbind(struct r02y_model *m,const struct mid_gf_pipeline *p,unsigned apply)
{
    if(p->phase!=MID_PIPE_UNBIND_AUTH || !original(m) || !m->bound || !m->mapped)return -1;
    m->unbinds++;if(apply)m->bound=0;return 0;
}
int r02y_release(struct r02y_model *m,const struct mid_gf_pipeline *p,unsigned apply)
{
    if(p->phase!=MID_PIPE_RELEASE_AUTH || !original(m) || m->bound || !m->mapped)return -1;
    m->releases++;if(apply)m->mapped=0;return 0;
}
