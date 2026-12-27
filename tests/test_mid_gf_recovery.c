#include "../src/mid_gf_recovery.h"
#include "r02y_ram_model.h"
#include <string.h>
#ifdef R02AA_SH4
#include "sh4/decoder/io.h"
extern void r02aa_linux_exit(int) __attribute__((noreturn));
#else
#include <stdio.h>
#include <stdlib.h>
#endif

#define W 16u
#define H 8u
#define FP 40u
#define SP 44u
#define OFF 8u
#define FR (OFF+FP*H+8u)
#define ST (OFF+SP*H+8u)
#define SCR (W*2u*2u)
static unsigned assertions,incidents,assessments,rejections;
static const char *label;
#ifdef R02AA_SH4
/* Freestanding Linux-user test only, never part of a native QNX build. */
int memcmp(const void *a,const void *b,size_t n)
{
    const unsigned char *x=a,*y=b;
    size_t i;for(i=0;i<n;i++)if(x[i]!=y[i])return (int)x[i]-(int)y[i];
    return 0;
}
static void out(const char *s)
{
    size_t n=0;while(s[n])n++;
    if(r02e_write(s,n))r02aa_linux_exit(1);
}
static void die(void){r02aa_linux_exit(1);}
#else
static void out(const char *s){if(fputs(s,stdout)==EOF)exit(1);}
static void die(void){exit(1);}
#endif
static void number(unsigned value)
{
    char b[16];unsigned i=sizeof b-1;
    b[i]=0;do{b[--i]=(char)('0'+value%10u);value/=10u;}while(value);
    out(b+i);
}
static void check(int ok,const char *what,unsigned line)
{
    assertions++;
    if(!ok){out("FAIL ");out(label);out(":");number(line);out(" ");out(what);out("\n");die();}
}
#define CHECK(x) check((x),#x,__LINE__)
union front_storage {uint32_t align;uint8_t b[FR];};
union stage_storage {uint32_t align;uint8_t b[ST];};
struct fixture {
    union front_storage front;
    union stage_storage stage;
    struct mid_gf_pipeline p;
    struct r02y_model m;
    uint8_t y[W*H],u[W*H/4],v[W*H/4],scratch[SCR];
};
static void start(struct fixture *f)
{
    struct mid_mem_desc a={{1,2,10,W,H,MID_GF_ARGB1555_LE},f->front.b,FR,OFF,FP,1,MID_MEM_VERIFIED_EXTENT,0};
    struct mid_mem_desc b={{1,2,11,W,H,MID_GF_ARGB1555_LE},f->stage.b,ST,OFF,SP,7,MID_MEM_VERIFIED_EXTENT,1};
    struct mid_sync_observation o;
    memset(f,0,sizeof *f);memset(f->front.b,0x37,FR);memset(f->stage.b,0xa5,ST);
    memset(f->y,90,sizeof f->y);memset(f->u,83,sizeof f->u);memset(f->v,170,sizeof f->v);
    r02y_model_init(&f->m,&a,&b,40,60);
    o=r02y_observe(&f->m);CHECK(mid_pipe_init(&f->p,&a,&b,&o)==0);
}
static int render(struct fixture *f,mid_pipe_cancel cancel,void *ctx)
{
    struct mid_plane y={f->y,sizeof f->y,W},u={f->u,sizeof f->u,W/2},v={f->v,sizeof f->v,W/2};
    struct mid_sync_observation o=r02y_observe(&f->m);
    return mid_pipe_render(&f->p,&o,y,u,v,MID_BT601,2,f->scratch,sizeof f->scratch,cancel,ctx);
}
/* Use the existing independent fake service, not handcrafted guard phases. */
static void reach(struct fixture *f,enum mid_pipe_phase target)
{
    struct mid_gf_pipeline *p=&f->p;struct r02y_model *m=&f->m;
    struct mid_sync_observation o;struct mid_sync_completion c;
    while(p->phase!=target){
        switch(p->phase){
        case MID_PIPE_READY:
            o=r02y_observe(m);CHECK(mid_pipe_prepare(p,m->frame,m->context,m->candidate_tag,&o)==0);break;
        case MID_PIPE_BIND_AUTH:
            CHECK(r02y_bind(m,p)==0);CHECK(mid_pipe_bind_report(p,m->stage.generation,m->context,0,1)==0);break;
        case MID_PIPE_BOUND:CHECK(render(f,0,0)==0);break;
        case MID_PIPE_RENDERED:
            CHECK(r02y_finish(m,p)==0);c=r02y_completion(m);CHECK(mid_pipe_finish(p,0,&c)==0);break;
        case MID_PIPE_FINISHED:
            o=r02y_observe(m);CHECK(mid_pipe_authorize_update(p,&o)==0);break;
        case MID_PIPE_UPDATE_AUTH:
            CHECK(r02y_update(m,p,1)==0);CHECK(mid_pipe_update_report(p,0)==0);break;
        case MID_PIPE_WAIT_FRONT:
            o=r02y_observe(m);CHECK(mid_pipe_confirm_front(p,&o)==0);break;
        case MID_PIPE_VISIBLE:
            o=r02y_observe(m);CHECK(mid_pipe_stop(p,&o)==0);break;
        case MID_PIPE_RESTORE_AUTH:
            CHECK(r02y_restore(m,p,1)==0);CHECK(mid_pipe_restore_report(p,0)==0);break;
        case MID_PIPE_WAIT_RESTORE:
            o=r02y_observe(m);CHECK(mid_pipe_confirm_restore(p,&o)==0);break;
        case MID_PIPE_RESTORED:
            o=r02y_observe(m);CHECK(mid_pipe_authorize_unbind(p,&o)==0);break;
        case MID_PIPE_UNBIND_AUTH:
            CHECK(r02y_unbind(m,p,1)==0);CHECK(mid_pipe_unbind_report(p,m->stage.generation,m->context,0,1)==0);break;
        case MID_PIPE_UNBOUND:
            o=r02y_observe(m);CHECK(mid_pipe_authorize_release(p,&o)==0);break;
        case MID_PIPE_RELEASE_AUTH:
            CHECK(r02y_release(m,p,1)==0);CHECK(mid_pipe_release_report(p,m->stage.generation,0,1)==0);break;
        default:CHECK(0);
        }
    }
}
static int cancel_band(void *ctx){unsigned *n=ctx;return ++*n>=3;}

/* This is an explicitly synthetic, synchronous observer. It takes all
 * factual fields from the separately maintained fake service, not the
 * coordinator state. Epoch/revision/proof flags are assumed for the model,
 * NOT an implementation of a QNX readback or hardware barrier. */
static struct mid_recovery_sample observe(const struct r02y_model *m,
                    const struct mid_recovery_anchor *a,uint32_t begin)
{
    struct mid_recovery_sample s;
    memset(&s,0,sizeof s);
    s.source=MID_GF_EVIDENCE_INDEPENDENT;s.proof=MID_REC_PROOF_ALL;
    s.incident=a->incident;s.boot=a->boot;s.observer_epoch=a->observer_epoch;
    s.cut_sequence=a->cut_sequence;s.begin_sequence=begin;s.end_sequence=begin+1;
    s.revision_before=a->freeze_revision;s.revision_after=a->freeze_revision;
    s.layer=m->layer;s.owner=m->owner;s.lease=m->lease;
    s.frame=m->frame;s.context=m->context;s.generation=m->stage.generation;
    s.baseline=m->front.key.token;s.baseline_generation=m->front.generation;
    s.baseline_tag=m->original_tag;s.candidate=m->stage.key.token;s.candidate_tag=m->candidate_tag;
    s.front=m->front_token;s.state_tag=m->tag;s.bound_context=m->bound?m->context:0;
    s.baseline_intact=1;s.reconciled=m->reconciled;s.no_pending=!m->pending;
    s.no_work=1;s.no_foreign_refs=1;
    s.mapped=m->mapped;s.bound=m->bound;s.caches_clear=!m->bound;s.released=!m->mapped;
    s.candidate_visible=m->front_token==m->stage.key.token;
    s.candidate_complete=m->mapped && m->marked_complete;s.priority=m->priority;
    return s;
}
static void assess(const struct fixture *f,const struct mid_recovery_anchor *a,
                   const struct mid_recovery_sample *first,const struct mid_recovery_sample *second,
                   enum mid_recovery_result expected)
{
    unsigned char before[sizeof *f],ab[sizeof *a],fb[sizeof *first],sb[sizeof *second];
    memcpy(before,f,sizeof before);
    if(a)memcpy(ab,a,sizeof ab);
    if(first)memcpy(fb,first,sizeof fb);
    if(second)memcpy(sb,second,sizeof sb);
    {
        enum mid_recovery_result actual=mid_recovery_assess(&f->p,a,first,second);
        if(actual!=expected){out("assessment ");number(assessments);out(": expected=");number((unsigned)expected);out(" actual=");number((unsigned)actual);out("\n");}
        CHECK(actual==expected);
    }
    CHECK(memcmp(before,f,sizeof before)==0);
    if(a)CHECK(memcmp(ab,a,sizeof ab)==0);
    if(first)CHECK(memcmp(fb,first,sizeof fb)==0);
    if(second)CHECK(memcmp(sb,second,sizeof sb)==0);
    assessments++;if(expected==MID_REC_UNRESOLVED)rejections++;
}
/* Reject single-field corruption of every proof and critical identity,
 * time/order and lifetime claim. Test each first and second capture, and
 * paired corruption, not merely disagreement between two snapshots. */
static void negatives(const struct fixture *f,const struct mid_recovery_anchor *a,
                      struct mid_recovery_sample x,struct mid_recovery_sample y)
{
    struct mid_recovery_sample b,c;
    struct mid_recovery_anchor bad;
    unsigned i;
#define BAD(field,value) do {b=x;c=y;b.field=(value);c.field=(value); \
    assess(f,a,&b,&y,MID_REC_UNRESOLVED);assess(f,a,&x,&c,MID_REC_UNRESOLVED); \
    assess(f,a,&b,&c,MID_REC_UNRESOLVED);} while(0)
    BAD(source,MID_GF_EVIDENCE_WRAPPER_COMBINED);BAD(source,MID_GF_EVIDENCE_NONE);
    BAD(proof,0);BAD(proof,MID_REC_PROOF_ALL|256u);
    for(i=0;i<8;i++){BAD(proof,MID_REC_PROOF_ALL&~(1u<<i));}
    BAD(incident,a->incident+1);BAD(boot,a->boot+1);BAD(observer_epoch,a->observer_epoch+1);
    BAD(cut_sequence,a->cut_sequence+1);BAD(begin_sequence,a->cut_sequence);BAD(end_sequence,a->cut_sequence);
    BAD(revision_before,a->freeze_revision+1);BAD(revision_after,a->freeze_revision+1);
    BAD(layer.device,x.layer.device+1);BAD(layer.display,x.layer.display+1);
    BAD(layer.id,x.layer.id+1);BAD(layer.token,x.layer.token+1);
    BAD(owner,x.owner+1);BAD(lease,x.lease+1);BAD(frame,x.frame+1);
    BAD(context,x.context+1);BAD(generation,x.generation+1);
    BAD(baseline,x.baseline+1);BAD(baseline_generation,x.baseline_generation+1);
    BAD(baseline_tag,x.baseline_tag+1);BAD(candidate,x.candidate+1);BAD(candidate_tag,x.candidate_tag+1);
    BAD(front,999);BAD(state_tag,999);BAD(baseline_intact,0);BAD(reconciled,0);
    BAD(no_pending,0);BAD(no_work,0);BAD(no_foreign_refs,0);BAD(priority,2);
    BAD(mapped,2);BAD(bound,2);BAD(caches_clear,2);BAD(released,2);
    BAD(candidate_visible,2);BAD(candidate_complete,2);
    BAD(mapped,!x.mapped);BAD(bound,!x.bound);BAD(caches_clear,!x.caches_clear);
    BAD(released,!x.released);BAD(candidate_visible,!x.candidate_visible);
    BAD(bound_context,x.bound_context?0:x.context);
    if(x.candidate_visible||x.released){BAD(candidate_complete,!x.candidate_complete);}
#undef BAD
    /* Reuse, overlap, reversed and zero-duration captures; two internally
     * coherent snapshots with different facts at the same claimed revision. */
    assess(f,a,&x,&x,MID_REC_UNRESOLVED);assess(f,a,&y,&x,MID_REC_UNRESOLVED);
    b=y;b.begin_sequence=x.end_sequence;assess(f,a,&x,&b,MID_REC_UNRESOLVED);
    b=y;b.end_sequence=b.begin_sequence;assess(f,a,&x,&b,MID_REC_UNRESOLVED);
    b=y;b.priority=!x.priority;assess(f,a,&x,&b,MID_REC_UNRESOLVED);
    if(!x.candidate_visible&&!x.released){b=y;b.candidate_complete=!x.candidate_complete;assess(f,a,&x,&b,MID_REC_UNRESOLVED);}
    b=y;b.begin_sequence=UINT32_MAX;b.end_sequence=0;assess(f,a,&x,&b,MID_REC_UNRESOLVED);
    b=y;b.front=a->baseline;b.state_tag=a->baseline_tag;b.candidate_visible=0;
    b.candidate_complete=0;b.mapped=0;b.released=1;b.bound=0;b.bound_context=0;b.caches_clear=1;
    if(!x.released)assess(f,a,&x,&b,MID_REC_UNRESOLVED);
    b=y;b.front=a->candidate;b.state_tag=a->candidate_tag;b.candidate_visible=1;
    b.candidate_complete=1;b.mapped=1;b.released=0;b.bound=1;b.bound_context=a->context;b.caches_clear=0;
    if(!x.candidate_visible)assess(f,a,&x,&b,MID_REC_UNRESOLVED);
#define ANCHOR(field,value) do{bad=*a;bad.field=(value);assess(f,&bad,&x,&y,MID_REC_UNRESOLVED);}while(0)
    ANCHOR(incident,0);ANCHOR(boot,0);ANCHOR(observer_epoch,0);
    ANCHOR(cut_sequence,a->cut_sequence-1);ANCHOR(cut_sequence,UINT32_MAX);
    ANCHOR(freeze_revision,a->freeze_revision+1);ANCHOR(layer.token,a->layer.token+1);
    ANCHOR(owner,a->owner+1);ANCHOR(lease,a->lease+1);ANCHOR(frame,a->frame+1);
    ANCHOR(context,a->context+1);ANCHOR(generation,a->generation+1);
    ANCHOR(baseline,a->baseline+1);ANCHOR(baseline_generation,a->baseline_generation+1);
    ANCHOR(baseline_tag,a->baseline_tag+1);ANCHOR(candidate,a->candidate+1);
    ANCHOR(candidate_tag,a->candidate_tag+1);
#undef ANCHOR
    assess(f,0,&x,&y,MID_REC_UNRESOLVED);assess(f,a,0,&y,MID_REC_UNRESOLVED);
    assess(f,a,&x,0,MID_REC_UNRESOLVED);
}
enum action { INVALIDATE, FAIL_BEFORE, FAIL_AFTER, PARTIAL };
struct incident_case { const char *name;enum mid_pipe_phase phase;enum action action;enum mid_recovery_result result;};
static const struct incident_case cases[]={
    {"before binding",MID_PIPE_BIND_AUTH,INVALIDATE,MID_REC_BASELINE_UNBOUND},
    {"bind error before effect",MID_PIPE_BIND_AUTH,FAIL_BEFORE,MID_REC_BASELINE_UNBOUND},
    {"bind error after effect",MID_PIPE_BIND_AUTH,FAIL_AFTER,MID_REC_BASELINE_BOUND},
    {"bound",MID_PIPE_BOUND,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"partial band cancelled",MID_PIPE_BOUND,PARTIAL,MID_REC_BASELINE_BOUND},
    {"rendered",MID_PIPE_RENDERED,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"finished",MID_PIPE_FINISHED,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"update authorized",MID_PIPE_UPDATE_AUTH,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"update error before effect",MID_PIPE_UPDATE_AUTH,FAIL_BEFORE,MID_REC_BASELINE_BOUND},
    {"update error after effect",MID_PIPE_UPDATE_AUTH,FAIL_AFTER,MID_REC_CANDIDATE_VISIBLE},
    {"before confirmation",MID_PIPE_WAIT_FRONT,INVALIDATE,MID_REC_CANDIDATE_VISIBLE},
    {"candidate visible",MID_PIPE_VISIBLE,INVALIDATE,MID_REC_CANDIDATE_VISIBLE},
    {"restore authorized",MID_PIPE_RESTORE_AUTH,INVALIDATE,MID_REC_CANDIDATE_VISIBLE},
    {"restore error before effect",MID_PIPE_RESTORE_AUTH,FAIL_BEFORE,MID_REC_CANDIDATE_VISIBLE},
    {"restore error after effect",MID_PIPE_RESTORE_AUTH,FAIL_AFTER,MID_REC_BASELINE_BOUND},
    {"before restoration confirmation",MID_PIPE_WAIT_RESTORE,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"restored",MID_PIPE_RESTORED,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"unbind authorized",MID_PIPE_UNBIND_AUTH,INVALIDATE,MID_REC_BASELINE_BOUND},
    {"unbind error before effect",MID_PIPE_UNBIND_AUTH,FAIL_BEFORE,MID_REC_BASELINE_BOUND},
    {"unbind error after effect",MID_PIPE_UNBIND_AUTH,FAIL_AFTER,MID_REC_BASELINE_UNBOUND},
    {"unbound",MID_PIPE_UNBOUND,INVALIDATE,MID_REC_BASELINE_UNBOUND},
    {"release authorized",MID_PIPE_RELEASE_AUTH,INVALIDATE,MID_REC_BASELINE_UNBOUND},
    {"release error before effect",MID_PIPE_RELEASE_AUTH,FAIL_BEFORE,MID_REC_BASELINE_UNBOUND},
    {"release error after effect",MID_PIPE_RELEASE_AUTH,FAIL_AFTER,MID_REC_BASELINE_RELEASED}
};
static void capture_failures(struct fixture *f,struct mid_recovery_anchor *a,uint32_t cut)
{
    unsigned char before[sizeof *a],state[sizeof *f];
    memcpy(before,a,sizeof before);memcpy(state,f,sizeof state);
    CHECK(mid_recovery_capture(&f->p,0,7,8,cut,9,a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,0,8,cut,9,a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,0,cut,9,a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,cut,0,a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,0,9,a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,UINT32_MAX,9,a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,cut,9,0)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,cut,9,(struct mid_recovery_anchor *)(void *)&f->p)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,cut,9,(struct mid_recovery_anchor *)(void *)f->front.b)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&f->p,6,7,8,cut,9,(struct mid_recovery_anchor *)(void *)f->stage.b)==MID_GF_GUARD_INVALID);
    CHECK(memcmp(before,a,sizeof before)==0);CHECK(memcmp(state,f,sizeof state)==0);
}
static void run(const struct incident_case *k)
{
    struct fixture f;struct mid_gf_pipeline *p=&f.p;struct r02y_model *m=&f.m;
    struct mid_recovery_anchor a;
    struct mid_recovery_sample x,y;
    struct mid_sync_observation o;
    unsigned apply=k->action==FAIL_AFTER,i,n=0;
    uint32_t cut;
    int rc=0;
    label=k->name;incidents++;start(&f);reach(&f,k->phase);
    if(k->action==INVALIDATE)rc=mid_pipe_invalidate(p);
    else if(k->action==PARTIAL)rc=render(&f,cancel_band,&n);
    else switch(k->phase){
        case MID_PIPE_BIND_AUTH:
            if(apply)CHECK(r02y_bind(m,p)==0);
            rc=mid_pipe_bind_report(p,m->stage.generation,m->context,19,0);break;
        case MID_PIPE_UPDATE_AUTH:
            CHECK(r02y_update(m,p,apply)==0);rc=mid_pipe_update_report(p,19);break;
        case MID_PIPE_RESTORE_AUTH:
            CHECK(r02y_restore(m,p,apply)==0);rc=mid_pipe_restore_report(p,19);break;
        case MID_PIPE_UNBIND_AUTH:
            CHECK(r02y_unbind(m,p,apply)==0);rc=mid_pipe_unbind_report(p,m->stage.generation,m->context,19,0);break;
        case MID_PIPE_RELEASE_AUTH:
            CHECK(r02y_release(m,p,apply)==0);rc=mid_pipe_release_report(p,m->stage.generation,19,0);break;
        default:CHECK(0);
    }
    CHECK(rc==MID_GF_GUARD_RECOVERY_REQUIRED);CHECK(p->phase==MID_PIPE_BLOCKED);
    cut=m->seq+1;memset(&a,0x5a,sizeof a);capture_failures(&f,&a,cut);
    CHECK(mid_recovery_capture(p,6,7,8,cut,9,&a)==0);
    x=observe(m,&a,cut+1);y=observe(m,&a,cut+3);
    assess(&f,&a,&x,&y,k->result);
    negatives(&f,&a,x,y);
    /* Observer classifications (including RELEASED) cannot reset the
     * coordinator or grant any of the five fake mutation actions. */
    o=r02y_observe(m);
    CHECK(mid_pipe_bind_report(p,m->stage.generation,m->context,0,1)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_pipe_prepare(p,m->frame,m->context,m->candidate_tag,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_pipe_authorize_update(p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_pipe_stop(p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_pipe_authorize_unbind(p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_pipe_authorize_release(p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(r02y_bind(m,p)==-1);CHECK(r02y_update(m,p,1)==-1);CHECK(r02y_restore(m,p,1)==-1);
    CHECK(r02y_unbind(m,p,1)==-1);CHECK(r02y_release(m,p,1)==-1);
    for(i=0;i<FR;i++)CHECK(f.front.b[i]==0x37);
}
static void non_incidents(void)
{
    struct fixture f;struct mid_recovery_anchor a,b;
    struct mid_gf_pipeline zero;
    label="missing blocked transaction or incomplete identity";
    memset(&zero,0,sizeof zero);memset(&a,0x33,sizeof a);memcpy(&b,&a,sizeof a);
    CHECK(mid_recovery_capture(0,6,7,8,9,10,&a)==MID_GF_GUARD_INVALID);
    CHECK(mid_recovery_capture(&zero,6,7,8,9,10,&a)==MID_GF_GUARD_INVALID);
    start(&f);CHECK(mid_recovery_capture(&f.p,6,7,8,9,10,&a)==MID_GF_GUARD_INVALID);
    CHECK(mid_pipe_invalidate(&f.p)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_recovery_capture(&f.p,6,7,8,9,10,&a)==MID_GF_GUARD_INVALID);
    start(&f);reach(&f,MID_PIPE_RETIRED);
    CHECK(mid_recovery_capture(&f.p,6,7,8,100,10,&a)==MID_GF_GUARD_INVALID);
    CHECK(memcmp(&a,&b,sizeof a)==0);
}
/* Same fake service produces internally coherent but adverse observations
 * after an actual blocked confirmation. No mock guard fields are rewritten. */
static void model_conflicts(void)
{
    struct fixture f;struct mid_recovery_anchor a;
    struct mid_recovery_sample x,y;struct mid_sync_observation o;
    unsigned i;uint32_t cut;
    label="adverse model state at candidate confirmation";
    for(i=0;i<6;i++){
        start(&f);reach(&f,MID_PIPE_WAIT_FRONT);
        switch(i){
        case 0:f.m.owner++;break;
        case 1:f.m.lease++;break;
        case 2:f.m.pending=1;break;
        case 3:f.m.reconciled=0;break;
        case 4:f.m.tag++;break;
        default:f.m.front_token=99;break;
        }
        o=r02y_observe(&f.m);
        CHECK(mid_pipe_confirm_front(&f.p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
        cut=f.m.seq+1;CHECK(mid_recovery_capture(&f.p,6,7,8,cut,9,&a)==0);
        x=observe(&f.m,&a,cut+1);y=observe(&f.m,&a,cut+3);
        assess(&f,&a,&x,&y,MID_REC_UNRESOLVED);incidents++;
    }
}
#ifdef R02AA_SH4
int smoke_main(void)
#else
int main(void)
#endif
{
    size_t i;non_incidents();
    for(i=0;i<sizeof cases/sizeof cases[0];i++)run(&cases[i]);
    model_conflicts();
    out("R02AA recovery: ");number(incidents);out(" blocked incidents, ");
    number(assessments);out(" assessments, ");number(rejections);out(" rejected, ");
    number(assertions);out(" assertions passed\n");
    return 0;
}
