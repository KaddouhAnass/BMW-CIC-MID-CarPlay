#include "mid_gf_sync.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned checks;
static void check(int ok,const char *s)
{
    ++checks;if(!ok){fprintf(stderr,"FAIL: %s\n",s);exit(1);}
}
#define CHECK(x) check((x),#x)
static const struct mid_gf_layer_key key={1,2,3,4};
static struct mid_sync_observation obs(uint32_t seq,uint32_t front,uint32_t tag)
{
    struct mid_sync_observation o;
    memset(&o,0,sizeof(o));o.source=MID_GF_EVIDENCE_INDEPENDENT;o.layer=key;
    o.owner=5;o.lease=6;o.sequence=seq;o.front=front;o.state_tag=tag;
    o.reconciled=1;o.no_pending=1;return o;
}
static struct mid_sync_completion complete(void)
{
    struct mid_sync_completion c;
    memset(&c,0,sizeof(c));c.source=MID_SYNC_COMPLETION_INDEPENDENT;c.layer=key;
    c.owner=5;c.lease=6;c.frame=9;c.candidate=11;c.generation=12;c.complete=1;
    return c;
}
static void reach(struct mid_sync_guard *g,enum mid_sync_phase target)
{
    struct mid_sync_observation o=obs(1,10,20);
    struct mid_sync_completion c=complete();
    memset(g,0,sizeof(*g));
    if(target==MID_SYNC_NEW)return;
    CHECK(mid_sync_init(g,&o)==0);
    if(target==MID_SYNC_IDLE)return;
    o.sequence=2;
    CHECK(mid_sync_prepare(g,9,11,12,21,&o)==0);
    if(target==MID_SYNC_PREPARED)return;
    CHECK(mid_sync_complete(g,&c)==0);
    if(target==MID_SYNC_COMPLETE)return;
    o.sequence=3;
    CHECK(mid_sync_authorize_update(g,&o)==0);
    if(target==MID_SYNC_UPDATE_AUTH)return;
    CHECK(mid_sync_update_report(g,0)==0);
    if(target==MID_SYNC_WAIT_FRONT)return;
    o=obs(4,11,21);CHECK(mid_sync_confirm_front(g,&o)==0);
    if(target==MID_SYNC_VISIBLE)return;
    o.sequence=5;o.priority=1;
    CHECK(mid_sync_stop(g,&o)==0);
    if(target==MID_SYNC_RESTORE_AUTH)return;
    CHECK(mid_sync_restore_report(g,0)==0);
    if(target==MID_SYNC_WAIT_RESTORE)return;
    o=obs(6,10,20);o.priority=1;
    CHECK(mid_sync_confirm_restore(g,&o)==0);
    CHECK(target==MID_SYNC_RETIRED);
}
static void fail_latched(struct mid_sync_guard *g,int rc)
{
    struct mid_sync_observation o=obs(100,10,20);
    CHECK(rc==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(g->phase==MID_SYNC_BLOCKED);
    CHECK(mid_sync_stop(g,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_sync_authorize_release(g,11,12,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
    CHECK(mid_sync_init(g,&o)==MID_GF_GUARD_RECOVERY_REQUIRED);
}
static struct mid_sync_observation corrupt(struct mid_sync_observation o,unsigned i)
{
    switch(i){
    case 0:o.source=MID_GF_EVIDENCE_NONE;break;
    case 1:o.source=MID_GF_EVIDENCE_WRAPPER_COMBINED;break;
    case 2:o.layer.device++;break;
    case 3:o.layer.display++;break;
    case 4:o.layer.id++;break;
    case 5:o.layer.token++;break;
    case 6:o.owner++;break;
    case 7:o.lease++;break;
    case 8:o.sequence=1;break;
    case 9:o.front++;break;
    case 10:o.state_tag++;break;
    case 11:o.reconciled=0;break;
    case 12:o.no_pending=0;break;
    case 13:o.priority=2;break;
    default:exit(2);
    }
    return o;
}
int main(void)
{
    struct mid_sync_guard g;
    struct mid_sync_observation o;
    struct mid_sync_completion c;
    unsigned i;
    /* Full handback, priority request, and one-shot release eligibility. */
    reach(&g,MID_SYNC_RETIRED);
    o=obs(7,10,20);o.priority=1;
    CHECK(mid_sync_authorize_release(&g,11,12,&o)==0);
    CHECK(g.candidate==0);
    o.sequence=8;fail_latched(&g,mid_sync_authorize_release(&g,11,12,&o));
    /* No rendered frame was published, but only completed draw can retire. */
    reach(&g,MID_SYNC_IDLE);o=obs(2,10,20);o.priority=1;
    CHECK(mid_sync_stop(&g,&o)==0);CHECK(g.phase==MID_SYNC_RETIRED);
    reach(&g,MID_SYNC_COMPLETE);o=obs(3,10,20);o.priority=1;
    CHECK(mid_sync_stop(&g,&o)==0);CHECK(g.phase==MID_SYNC_RETIRED);
    o.sequence=4;CHECK(mid_sync_authorize_release(&g,11,12,&o)==0);
    reach(&g,MID_SYNC_PREPARED);o=obs(3,10,20);o.priority=1;
    fail_latched(&g,mid_sync_stop(&g,&o));
    reach(&g,MID_SYNC_UPDATE_AUTH);o=obs(4,10,20);o.priority=1;
    fail_latched(&g,mid_sync_stop(&g,&o));
    reach(&g,MID_SYNC_WAIT_FRONT);o=obs(4,11,21);o.priority=1;
    fail_latched(&g,mid_sync_stop(&g,&o));
    reach(&g,MID_SYNC_UPDATE_AUTH);fail_latched(&g,mid_sync_update_report(&g,19));
    reach(&g,MID_SYNC_RESTORE_AUTH);fail_latched(&g,mid_sync_restore_report(&g,19));
    reach(&g,MID_SYNC_COMPLETE);o=obs(3,10,20);o.priority=1;
    fail_latched(&g,mid_sync_authorize_update(&g,&o));
    reach(&g,MID_SYNC_WAIT_FRONT);o=obs(4,11,21);o.priority=1;
    CHECK(mid_sync_confirm_front(&g,&o)==0);CHECK(g.stop==1);
    o.sequence=5;CHECK(mid_sync_stop(&g,&o)==0);
    /* Reject every stale/mismatched observation at all decisive transitions. */
    for(i=0;i<14;i++){
        reach(&g,MID_SYNC_IDLE);o=corrupt(obs(2,10,20),i);
        fail_latched(&g,mid_sync_prepare(&g,9,11,12,21,&o));
        reach(&g,MID_SYNC_COMPLETE);o=corrupt(obs(3,10,20),i);
        fail_latched(&g,mid_sync_authorize_update(&g,&o));
        reach(&g,MID_SYNC_WAIT_FRONT);o=corrupt(obs(4,11,21),i);
        fail_latched(&g,mid_sync_confirm_front(&g,&o));
        reach(&g,MID_SYNC_VISIBLE);o=corrupt(obs(5,11,21),i);
        fail_latched(&g,mid_sync_stop(&g,&o));
        reach(&g,MID_SYNC_WAIT_RESTORE);o=corrupt(obs(6,10,20),i);
        fail_latched(&g,mid_sync_confirm_restore(&g,&o));
        reach(&g,MID_SYNC_RETIRED);o=corrupt(obs(7,10,20),i);
        fail_latched(&g,mid_sync_authorize_release(&g,11,12,&o));
    }
    for(i=0;i<11;i++){
        reach(&g,MID_SYNC_PREPARED);c=complete();
        switch(i){
        case 0:c.source=MID_SYNC_COMPLETION_WRAPPER;break;
        case 1:c.source=MID_SYNC_COMPLETION_VSYNC;break;
        case 2:c.layer.token++;break;
        case 3:c.owner++;break;
        case 4:c.lease++;break;
        case 5:c.frame++;break;
        case 6:c.candidate++;break;
        case 7:c.generation++;break;
        case 8:c.complete=0;break;
        case 9:c.source=MID_SYNC_COMPLETION_NONE;break;
        case 10:c.complete=2;break;
        }
        fail_latched(&g,mid_sync_complete(&g,&c));
    }
    reach(&g,MID_SYNC_RETIRED);o=obs(7,10,20);
    fail_latched(&g,mid_sync_authorize_release(&g,11,13,&o));
    reach(&g,MID_SYNC_RETIRED);o=obs(7,10,20);
    fail_latched(&g,mid_sync_authorize_release(&g,10,12,&o));
    reach(&g,MID_SYNC_IDLE);o=obs(2,10,20);
    fail_latched(&g,mid_sync_prepare(&g,0,11,12,21,&o));
    reach(&g,MID_SYNC_IDLE);o=obs(2,10,20);
    fail_latched(&g,mid_sync_prepare(&g,9,10,12,21,&o));
    reach(&g,MID_SYNC_IDLE);o=obs(2,10,20);
    fail_latched(&g,mid_sync_prepare(&g,9,11,0,21,&o));
    reach(&g,MID_SYNC_IDLE);o=obs(2,10,20);
    fail_latched(&g,mid_sync_prepare(&g,9,11,12,0,&o));
    reach(&g,MID_SYNC_NEW);o=obs(1,10,20);o.priority=1;
    fail_latched(&g,mid_sync_init(&g,&o));
    reach(&g,MID_SYNC_NEW);o=obs(0,10,20);
    fail_latched(&g,mid_sync_init(&g,&o));
    reach(&g,MID_SYNC_NEW);o=obs(UINT32_MAX,10,20);
    CHECK(mid_sync_init(&g,&o)==0);o.sequence=1;
    fail_latched(&g,mid_sync_prepare(&g,9,11,12,21,&o));
    reach(&g,MID_SYNC_IDLE);c=complete();
    CHECK(mid_sync_complete(&g,&c)==MID_GF_GUARD_WRONG_PHASE);
    CHECK(g.phase==MID_SYNC_IDLE);
    CHECK(mid_sync_update_report(&g,0)==MID_GF_GUARD_WRONG_PHASE);
    CHECK(mid_sync_restore_report(&g,0)==MID_GF_GUARD_WRONG_PHASE);
    CHECK(mid_sync_init(0,0)==MID_GF_GUARD_INVALID);
    printf("R02X sync/handback: %u checks passed\n",checks);
    return 0;
}
