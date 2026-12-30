#include "../src/mid_gf_pipeline.h"
#include "r02y_ram_model.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 16u
#define H 8u
#define FP 40u
#define SP 44u
#define OFF 8u
#define ST (OFF+SP*H+8u)
#define FR (OFF+FP*H+8u)
#define SCR (W*2u*2u)
static unsigned assertions,scenarios;
static const char *current;
static void check(int ok,const char *what,unsigned line)
{
    assertions++;
    if(!ok){fprintf(stderr,"FAIL %s:%u %s\n",current,line,what);exit(1);}
}
#define CHECK(x) check((x),#x,__LINE__)
enum fault {
    GOOD, CANCEL_COMPLETE, PRIORITY_VISIBLE, PRIORITY_CONFIRM,
    WRONG_BASELINE, WRONG_LAYER, OVERLAP_MAP, SHORT_MAP,
    BIND_ERROR, BIND_UNVERIFIED, BIND_GENERATION,
    STALE_RENDER, PRIORITY_RENDER, CANCEL_BAND, SCRATCH_FRONT, SCRATCH_STAGE,
    INPUT_ALIAS, SHORT_PLANE, SHORT_SCRATCH, FINISH_ERROR, VSYNC_ONLY,
    WRONG_FRAME, WRONG_GEN, FINISH_NOT_COMPLETE, PRIORITY_UPDATE, REUSE_RENDER_OBS,
    UPDATE_FAIL_BEFORE, UPDATE_FAIL_AFTER, UPDATE_NO_EFFECT, PENDING_FRONT, LOST_OWNER,
    STOP_AUTHORIZED, INVALIDATE_AUTHORIZED, STOP_WAIT_FRONT, BAD_FRONT_TAG,
    RESTORE_FAIL_BEFORE, RESTORE_FAIL_AFTER, RESTORE_NO_EFFECT, LOST_ON_STOP,
    PENDING_RESTORE, OUT_OF_ORDER_RELEASE, PENDING_UNBIND, UNBIND_ERROR,
    CACHE_UNKNOWN, WRONG_CONTEXT, STALE_RELEASE, LOST_RELEASE,
    RELEASE_ERROR, RELEASE_UNVERIFIED, RELEASE_WRONG_GEN, EARLY_RESTORE_REPORT,
    CANCEL_FIRST, CANCEL_FINAL, INPUT_FRONT, INPUT_STAGE, INPUT_COORD,
    PLANES_ALIAS, SEQUENCE_WRAP, INVALIDATE_RESTORED, EARLY_FINISH
};
struct spec {const char *name;enum fault fault;unsigned blocked,binds,updates,restores,unbinds,releases,rows,front,mapped,bound;};
#define S(n,f,b,bi,u,r,un,rel,rows,front,map,bo) {n,f,b,bi,u,r,un,rel,rows,front,map,bo}
static const struct spec cases[]={
    S("nominal",GOOD,0,1,1,1,1,1,H,10,0,0),
    S("priority after finish, no publish",CANCEL_COMPLETE,0,1,0,0,1,1,H,10,0,0),
    S("priority after confirmed candidate",PRIORITY_VISIBLE,0,1,1,1,1,1,H,10,0,0),
    S("priority during confirmation",PRIORITY_CONFIRM,0,1,1,1,1,1,H,10,0,0),
    S("wrong original front",WRONG_BASELINE,1,0,0,0,0,0,0,10,1,0),
    S("wrong layer",WRONG_LAYER,1,0,0,0,0,0,0,10,1,0),
    S("aliased mappings",OVERLAP_MAP,2,0,0,0,0,0,0,10,1,0),
    S("undersized map",SHORT_MAP,2,0,0,0,0,0,0,10,1,0),
    S("bind failure after fake bind",BIND_ERROR,1,1,0,0,0,0,0,10,1,1),
    S("binding not independently verified",BIND_UNVERIFIED,1,1,0,0,0,0,0,10,1,1),
    S("wrong binding generation",BIND_GENERATION,1,1,0,0,0,0,0,10,1,1),
    S("stale render observation",STALE_RENDER,1,1,0,0,0,0,0,10,1,1),
    S("priority before render",PRIORITY_RENDER,1,1,0,0,0,0,0,10,1,1),
    S("cancel between bands",CANCEL_BAND,1,1,0,0,0,0,2,10,1,1),
    S("scratch overlaps original",SCRATCH_FRONT,1,1,0,0,0,0,0,10,1,1),
    S("scratch overlaps candidate",SCRATCH_STAGE,1,1,0,0,0,0,0,10,1,1),
    S("scratch overlaps input",INPUT_ALIAS,1,1,0,0,0,0,0,10,1,1),
    S("short input plane",SHORT_PLANE,1,1,0,0,0,0,0,10,1,1),
    S("short scratch",SHORT_SCRATCH,1,1,0,0,0,0,0,10,1,1),
    S("finish error",FINISH_ERROR,1,1,0,0,0,0,H,10,1,1),
    S("vsync is not completion",VSYNC_ONLY,1,1,0,0,0,0,H,10,1,1),
    S("completion wrong frame",WRONG_FRAME,1,1,0,0,0,0,H,10,1,1),
    S("completion wrong generation",WRONG_GEN,1,1,0,0,0,0,H,10,1,1),
    S("completion unverified",FINISH_NOT_COMPLETE,1,1,0,0,0,0,H,10,1,1),
    S("priority before update",PRIORITY_UPDATE,1,1,0,0,0,0,H,10,1,1),
    S("reuse render observation",REUSE_RENDER_OBS,1,1,0,0,0,0,H,10,1,1),
    S("update error before mutation",UPDATE_FAIL_BEFORE,1,1,1,0,0,0,H,10,1,1),
    S("update error after mutation",UPDATE_FAIL_AFTER,1,1,1,0,0,0,H,11,1,1),
    S("update success without mutation",UPDATE_NO_EFFECT,1,1,1,0,0,0,H,10,1,1),
    S("pending candidate query",PENDING_FRONT,1,1,1,0,0,0,H,11,1,1),
    S("ownership lost at candidate",LOST_OWNER,1,1,1,0,0,0,H,11,1,1),
    S("stop after authorization",STOP_AUTHORIZED,1,1,0,0,0,0,H,10,1,1),
    S("invalidate after authorization",INVALIDATE_AUTHORIZED,1,1,0,0,0,0,H,10,1,1),
    S("stop before readback",STOP_WAIT_FRONT,1,1,1,0,0,0,H,11,1,1),
    S("candidate state-tag mismatch",BAD_FRONT_TAG,1,1,1,0,0,0,H,11,1,1),
    S("restore error before mutation",RESTORE_FAIL_BEFORE,1,1,1,1,0,0,H,11,1,1),
    S("restore error after mutation",RESTORE_FAIL_AFTER,1,1,1,1,0,0,H,10,1,1),
    S("restore success without mutation",RESTORE_NO_EFFECT,1,1,1,1,0,0,H,11,1,1),
    S("ownership lost before hand-back",LOST_ON_STOP,1,1,1,0,0,0,H,11,1,1),
    S("pending original readback",PENDING_RESTORE,1,1,1,1,0,0,H,10,1,1),
    S("premature release",OUT_OF_ORDER_RELEASE,1,1,1,0,0,0,H,11,1,1),
    S("pending references before unbind",PENDING_UNBIND,1,1,1,1,0,0,H,10,1,1),
    S("unbind error after mutation",UNBIND_ERROR,1,1,1,1,1,0,H,10,1,0),
    S("context cache not cleared",CACHE_UNKNOWN,1,1,1,1,1,0,H,10,1,0),
    S("wrong context report",WRONG_CONTEXT,1,1,1,1,1,0,H,10,1,0),
    S("stale release observation",STALE_RELEASE,1,1,1,1,1,0,H,10,1,0),
    S("ownership lost before release",LOST_RELEASE,1,1,1,1,1,0,H,10,1,0),
    S("release error after logical unmap",RELEASE_ERROR,1,1,1,1,1,1,H,10,0,0),
    S("release not independently verified",RELEASE_UNVERIFIED,1,1,1,1,1,1,H,10,0,0),
    S("wrong release generation",RELEASE_WRONG_GEN,1,1,1,1,1,1,H,10,0,0),
    S("restore report before update",EARLY_RESTORE_REPORT,1,1,0,0,0,0,H,10,1,1),
    S("cancel before first write",CANCEL_FIRST,1,1,0,0,0,0,0,10,1,1),
    S("cancel after final band",CANCEL_FINAL,1,1,0,0,0,0,H,10,1,1),
    S("input overlaps original map",INPUT_FRONT,1,1,0,0,0,0,0,10,1,1),
    S("input overlaps candidate map",INPUT_STAGE,1,1,0,0,0,0,0,10,1,1),
    S("input overlaps coordinator",INPUT_COORD,1,1,0,0,0,0,0,10,1,1),
    S("input planes overlap",PLANES_ALIAS,1,1,0,0,0,0,0,10,1,1),
    S("observation sequence wraps",SEQUENCE_WRAP,1,1,0,0,0,0,H,10,1,1),
    S("invalidation after restore confirmation",INVALIDATE_RESTORED,1,1,1,1,0,0,H,10,1,1),
    S("finish report before rendering",EARLY_FINISH,1,1,0,0,0,0,0,10,1,1)
};
union front_storage {uint32_t align;uint8_t b[FR];};
union stage_storage {uint32_t align;uint8_t b[ST];};
static int cancel(void *p){unsigned *n=p;return ++*n>=3;}
struct cancel_state {unsigned calls,target;};
static int cancel_at(void *p)
{
    struct cancel_state *s=p;
    return ++s->calls==s->target;
}
static void run(const struct spec *s)
{
    union front_storage front;union stage_storage stage;
    uint8_t ybuf[W*H],ubuf[W*H/4],vbuf[W*H/4],scratch[SCR],ref[W*H*2];
    uint8_t *work=scratch;size_t worklen=sizeof scratch;
    struct mid_plane y={ybuf,sizeof ybuf,W},u={ubuf,sizeof ubuf,W/2},v={vbuf,sizeof vbuf,W/2};
    struct mid_mem_desc f={{1,2,10,W,H,MID_GF_ARGB1555_LE},front.b,FR,OFF,FP,1,MID_MEM_VERIFIED_EXTENT,0};
    struct mid_mem_desc d={{1,2,11,W,H,MID_GF_ARGB1555_LE},stage.b,ST,OFF,SP,7,MID_MEM_VERIFIED_EXTENT,1};
    struct mid_gf_pipeline p;
    struct r02y_model m;struct mid_sync_observation o,renderobs;struct mid_sync_completion c;
    enum fault fault=s->fault;unsigned i,row,cancel_checks=0;int rc;
    struct cancel_state cancel_state={0,0};
    mid_pipe_cancel cancel_cb=0;
    current=s->name;scenarios++;
    memset(&p,0,sizeof p);memset(front.b,0x37,sizeof front.b);memset(stage.b,0xa5,sizeof stage.b);
    for(i=0;i<sizeof ybuf;i++)ybuf[i]=(uint8_t)(16+(i*7u)%220u);
    memset(ubuf,83,sizeof ubuf);memset(vbuf,170,sizeof vbuf);
    CHECK(mid_yuv420_to_argb1555(y,u,v,ref,sizeof ref,W*2u,W,H,MID_BT601)==0);
    r02y_model_init(&m,&f,&d,40,60);o=r02y_observe(&m);
    if(fault==WRONG_BASELINE)o.front++;
    if(fault==WRONG_LAYER)o.layer.device++;
    if(fault==OVERLAP_MAP)d.base=front.b;
    if(fault==SHORT_MAP)d.map_bytes=OFF+SP*H-1;
    rc=mid_pipe_init(&p,&f,&d,&o);if(rc)goto end;
    o=r02y_observe(&m);rc=mid_pipe_prepare(&p,m.frame,m.context,m.candidate_tag,&o);if(rc)goto end;
    CHECK(r02y_bind(&m,&p)==0);
    rc=mid_pipe_bind_report(&p,d.generation+(fault==BIND_GENERATION),m.context,
                            fault==BIND_ERROR?19:0,fault!=BIND_UNVERIFIED);if(rc)goto end;
    if(fault==EARLY_FINISH){rc=mid_pipe_finish(&p,0,0);goto end;}
    if(fault==PRIORITY_RENDER)m.priority=1;
    if(fault==SEQUENCE_WRAP)m.seq=(uint32_t)-2;
    o=r02y_observe(&m);if(fault==STALE_RENDER)o.sequence--;
    renderobs=o;
    if(fault==SCRATCH_FRONT)work=front.b;
    if(fault==SCRATCH_STAGE)work=stage.b;
    if(fault==INPUT_ALIAS)work=ybuf;
    if(fault==INPUT_FRONT){y.data=front.b;y.len=sizeof ybuf;}
    if(fault==INPUT_STAGE){y.data=stage.b;y.len=sizeof ybuf;}
    if(fault==INPUT_COORD){u.data=(uint8_t *)&p;u.len=sizeof ubuf;}
    if(fault==PLANES_ALIAS)u.data=ybuf;
    if(fault==SHORT_SCRATCH)worklen--;
    if(fault==SHORT_PLANE)y.len--;
    if(fault==CANCEL_FIRST || fault==CANCEL_FINAL){
        cancel_state.target=fault==CANCEL_FIRST?1u:2u+H/2u;
        cancel_cb=cancel_at;
    }else if(fault==CANCEL_BAND)cancel_cb=cancel;
    rc=mid_pipe_render(&p,&o,y,u,v,MID_BT601,2,work,worklen,
                       cancel_cb,fault==CANCEL_FIRST || fault==CANCEL_FINAL?
                       (void *)&cancel_state:(void *)&cancel_checks);
    if(rc){
        if(fault==CANCEL_FIRST || fault==CANCEL_FINAL)CHECK(m.marked_complete==0);
        goto end;
    }
    CHECK(r02y_finish(&m,&p)==0);c=r02y_completion(&m);
    if(fault==VSYNC_ONLY)c.source=MID_SYNC_COMPLETION_VSYNC;
    if(fault==WRONG_FRAME)c.frame++;
    if(fault==WRONG_GEN)c.generation++;
    if(fault==FINISH_NOT_COMPLETE)c.complete=0;
    rc=mid_pipe_finish(&p,fault==FINISH_ERROR?7:0,&c);if(rc)goto end;
    if(fault==EARLY_RESTORE_REPORT){rc=mid_pipe_restore_report(&p,0);goto end;}
    if(fault==CANCEL_COMPLETE){
        m.priority=1;o=r02y_observe(&m);rc=mid_pipe_stop(&p,&o);if(rc)goto end;
        goto unbind;
    }
    if(fault==PRIORITY_UPDATE)m.priority=1;
    o=r02y_observe(&m);if(fault==REUSE_RENDER_OBS)o=renderobs;
    rc=mid_pipe_authorize_update(&p,&o);if(rc)goto end;
    if(fault==STOP_AUTHORIZED){o=r02y_observe(&m);rc=mid_pipe_stop(&p,&o);goto end;}
    if(fault==INVALIDATE_AUTHORIZED){rc=mid_pipe_invalidate(&p);goto end;}
    CHECK(r02y_update(&m,&p,fault!=UPDATE_FAIL_BEFORE && fault!=UPDATE_NO_EFFECT)==0);
    rc=mid_pipe_update_report(&p,(fault==UPDATE_FAIL_BEFORE||fault==UPDATE_FAIL_AFTER)?19:0);if(rc)goto end;
    if(fault==STOP_WAIT_FRONT){o=r02y_observe(&m);rc=mid_pipe_stop(&p,&o);goto end;}
    if(fault==PENDING_FRONT)m.pending=1;
    if(fault==LOST_OWNER)m.owner++;
    if(fault==PRIORITY_CONFIRM)m.priority=1;
    o=r02y_observe(&m);if(fault==BAD_FRONT_TAG)o.state_tag++;
    rc=mid_pipe_confirm_front(&p,&o);if(rc)goto end;
    if(fault==OUT_OF_ORDER_RELEASE){o=r02y_observe(&m);rc=mid_pipe_authorize_release(&p,&o);goto end;}
    if(fault==LOST_ON_STOP)m.owner++;
    if(fault==PRIORITY_VISIBLE)m.priority=1;
    o=r02y_observe(&m);rc=mid_pipe_stop(&p,&o);if(rc)goto end;
    CHECK(r02y_restore(&m,&p,fault!=RESTORE_FAIL_BEFORE && fault!=RESTORE_NO_EFFECT)==0);
    rc=mid_pipe_restore_report(&p,(fault==RESTORE_FAIL_BEFORE||fault==RESTORE_FAIL_AFTER)?19:0);if(rc)goto end;
    if(fault==PENDING_RESTORE)m.pending=1;
    o=r02y_observe(&m);rc=mid_pipe_confirm_restore(&p,&o);if(rc)goto end;
    if(fault==INVALIDATE_RESTORED){rc=mid_pipe_invalidate(&p);goto end;}
unbind:
    if(fault==PENDING_UNBIND)m.pending=1;
    o=r02y_observe(&m);rc=mid_pipe_authorize_unbind(&p,&o);if(rc)goto end;
    CHECK(r02y_unbind(&m,&p,1)==0);
    rc=mid_pipe_unbind_report(&p,d.generation,m.context+(fault==WRONG_CONTEXT),
                              fault==UNBIND_ERROR?9:0,fault!=CACHE_UNKNOWN);if(rc)goto end;
    if(fault==LOST_RELEASE)m.owner++;
    o=r02y_observe(&m);if(fault==STALE_RELEASE)o.sequence--;
    rc=mid_pipe_authorize_release(&p,&o);if(rc)goto end;
    CHECK(r02y_release(&m,&p,1)==0);
    rc=mid_pipe_release_report(&p,d.generation+(fault==RELEASE_WRONG_GEN),
                               fault==RELEASE_ERROR?7:0,fault!=RELEASE_UNVERIFIED);
end:
    if(s->blocked==2){CHECK(rc==MID_GF_GUARD_INVALID);CHECK(p.phase==MID_PIPE_NEW);}
    else if(s->blocked){
        CHECK(rc==MID_GF_GUARD_RECOVERY_REQUIRED);CHECK(p.phase==MID_PIPE_BLOCKED);
        o=r02y_observe(&m);
        CHECK(mid_pipe_prepare(&p,m.frame,m.context,m.candidate_tag,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
        CHECK(mid_pipe_authorize_update(&p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
        CHECK(mid_pipe_stop(&p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
        CHECK(mid_pipe_authorize_unbind(&p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
        CHECK(mid_pipe_authorize_release(&p,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
        CHECK(r02y_update(&m,&p,1)==-1);CHECK(r02y_restore(&m,&p,1)==-1);
        CHECK(r02y_unbind(&m,&p,1)==-1);CHECK(r02y_release(&m,&p,1)==-1);
        if(fault==SEQUENCE_WRAP)
            CHECK(mid_pipe_render(&p,&o,y,u,v,MID_BT601,2,work,worklen,0,0)==
                  MID_GF_GUARD_RECOVERY_REQUIRED);
    } else {
        CHECK(rc==0);CHECK(p.phase==MID_PIPE_RETIRED);CHECK(p.memory.phase==MID_MEM_RETIRED);
        CHECK(p.sync.phase==MID_SYNC_RETIRED);CHECK(p.sync.candidate==0);
        o=r02y_observe(&m);CHECK(mid_pipe_init(&p,&f,&d,&o)==MID_GF_GUARD_WRONG_PHASE);
        CHECK(mid_pipe_authorize_release(&p,&o)==MID_GF_GUARD_WRONG_PHASE);
    }
    CHECK(m.binds==s->binds);CHECK(m.updates==s->updates);CHECK(m.restores==s->restores);
    CHECK(m.unbinds==s->unbinds);CHECK(m.releases==s->releases);CHECK(m.front_token==s->front);
    CHECK(m.mapped==s->mapped);CHECK(m.bound==s->bound);
    if(fault==CANCEL_FIRST || fault==CANCEL_FINAL || fault==EARLY_FINISH)
        CHECK(m.marked_complete==0);
    for(i=0;i<sizeof front.b;i++)CHECK(front.b[i]==0x37);
    for(i=0;i<OFF;i++)CHECK(stage.b[i]==0xa5);
    for(row=0;row<H;row++){
        for(i=0;i<W*2u;i++)CHECK(stage.b[OFF+row*SP+i]==(row<s->rows?ref[row*W*2u+i]:0xa5));
        for(i=W*2u;i<SP;i++)CHECK(stage.b[OFF+row*SP+i]==0xa5);
    }
    for(i=OFF+SP*H;i<sizeof stage.b;i++)CHECK(stage.b[i]==0xa5);
}
int main(void)
{
    size_t i;
    for(i=0;i<sizeof cases/sizeof cases[0];i++)run(&cases[i]);
    printf("R02Y pipeline: %u scenarios, %u assertions passed\n",scenarios,assertions);
    return 0;
}
