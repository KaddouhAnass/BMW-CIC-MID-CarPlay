#include "mid_gf_guard.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define OK MID_GF_GUARD_OK
#define INVALID MID_GF_GUARD_INVALID
#define WRONG MID_GF_GUARD_WRONG_PHASE
#define BLOCK MID_GF_GUARD_RECOVERY_REQUIRED
#define FMT MID_GF_ARGB1555_LE
static const struct mid_gf_layer_key layer={1,2,0,3};
static const struct mid_gf_surface_key back={1,2,88,800,480,FMT};
static unsigned cases;

static struct mid_gf_observation obs(uint32_t seq,uint32_t front)
{
    struct mid_gf_observation o={MID_GF_EVIDENCE_INDEPENDENT,{1,2,0,3},seq,42,front,1};
    return o;
}
static struct mid_gf_guard fresh(void)
{
    struct mid_gf_guard g={0};
    assert(mid_gf_guard_init(&g,&layer,42,800,480,FMT)==OK);
    return g;
}
static struct mid_gf_guard prepared(void)
{
    struct mid_gf_guard g=fresh();
    struct mid_gf_observation o=obs(1,77);
    assert(mid_gf_guard_prepare(&g,&back,&o)==OK);
    return g;
}
static struct mid_gf_guard finished(void)
{
    struct mid_gf_guard g=prepared();
    assert(mid_gf_guard_finish_report(&g,0,1)==OK);
    return g;
}
static struct mid_gf_guard authorized(void)
{
    struct mid_gf_guard g=finished();
    struct mid_gf_observation o=obs(2,77);
    assert(mid_gf_guard_authorize_update(&g,&o)==OK);
    return g;
}
static struct mid_gf_guard awaiting(void)
{
    struct mid_gf_guard g=authorized();
    assert(mid_gf_guard_update_report(&g,0)==OK);
    return g;
}
static void blocked(struct mid_gf_guard *g)
{
    struct mid_gf_observation o=obs(99,77);
    assert(g->phase==MID_GF_BLOCKED);
    assert(mid_gf_guard_init(g,&layer,42,800,480,FMT)==BLOCK);
    assert(mid_gf_guard_prepare(g,&back,&o)==BLOCK);
    assert(mid_gf_guard_finish_report(g,0,1)==BLOCK);
    assert(mid_gf_guard_authorize_update(g,&o)==BLOCK);
    assert(mid_gf_guard_update_report(g,0)==BLOCK);
    assert(mid_gf_guard_confirm(g,&o)==BLOCK);
    assert(mid_gf_guard_cancel(g,&o)==BLOCK);
}
static void create_validation(void)
{
    struct mid_gf_layer_key arr[16];
    struct mid_gf_create_request r={arr,1,800,480,FMT,0};
    unsigned i;
    for(i=0;i<16;++i) {arr[i]=layer;arr[i].id=i;arr[i].token=i+3;}
    for(i=1;i<=16;++i) {r.count=i;assert(mid_gf_validate_create(&r)==OK);++cases;}
    r.count=0;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.count=17;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.count=(size_t)-1;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.count=2;arr[1].device=4;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    arr[1].device=1;arr[1].display=4;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    arr[1].display=2;arr[1].token=3;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    arr[1].token=4;arr[1].id=0;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    arr[1].id=1;arr[1].token=0;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    arr[1].token=4;r.flags=1;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.flags=0;r.width=802;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.width=799;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.width=800;r.height=0;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.height=480;r.format=(enum mid_gf_format)0x1510;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    r.format=FMT;r.layers=0;assert(mid_gf_validate_create(&r)==INVALID);++cases;
    assert(mid_gf_validate_create(0)==INVALID);++cases;
}
static void stage_validation(void)
{
    struct mid_gf_surface_key s[4];
    unsigned i;
    for(i=0;i<4;++i) {s[i]=back;s[i].token+=i;}
    for(i=1;i<=4;++i) {assert(mid_gf_validate_stage(&layer,s,i,800,480,FMT)==OK);++cases;}
    assert(mid_gf_validate_stage(&layer,s,0,800,480,FMT)==INVALID);++cases;
    assert(mid_gf_validate_stage(&layer,s,5,800,480,FMT)==INVALID);++cases;
    assert(mid_gf_validate_stage(&layer,s,(size_t)-1,800,480,FMT)==INVALID);++cases;
    s[1].token=s[0].token;assert(mid_gf_validate_stage(&layer,s,2,800,480,FMT)==INVALID);++cases;
    s[1]=back;s[1].token=89;s[1].width=798;
    assert(mid_gf_validate_stage(&layer,s,2,800,480,FMT)==INVALID);++cases;
    s[1].width=800;s[1].display=3;assert(mid_gf_validate_stage(&layer,s,2,800,480,FMT)==INVALID);++cases;
    s[1].display=2;s[1].format=(enum mid_gf_format)0;assert(mid_gf_validate_stage(&layer,s,2,800,480,FMT)==INVALID);++cases;
    assert(mid_gf_validate_stage(&layer,0,1,800,480,FMT)==INVALID);++cases;
    assert(mid_gf_validate_stage(0,s,1,800,480,FMT)==INVALID);++cases;
}
static void normal_transactions(void)
{
    struct mid_gf_guard g=fresh();
    struct mid_gf_observation o=obs(1,77);
    struct mid_gf_surface_key next=back;
    assert(mid_gf_guard_confirm(&g,&o)==WRONG);
    assert(mid_gf_guard_init(&g,&layer,42,800,480,FMT)==WRONG);
    assert(mid_gf_guard_prepare(&g,&back,&o)==OK);
    assert(mid_gf_guard_authorize_update(&g,&o)==WRONG);
    assert(mid_gf_guard_finish_report(&g,0,1)==OK);
    o.sequence=2;
    assert(mid_gf_guard_authorize_update(&g,&o)==OK);
    assert(mid_gf_guard_authorize_update(&g,&o)==WRONG);
    assert(mid_gf_guard_update_report(&g,0)==OK);
    assert(g.confirmed_front==77 && g.phase==MID_GF_AWAITING_CONFIRMATION);
    assert(mid_gf_guard_prepare(&g,&back,&o)==WRONG);
    o.sequence=3;o.front=88;
    assert(mid_gf_guard_confirm(&g,&o)==OK);
    assert(g.confirmed_front==88 && g.candidate==0 && g.phase==MID_GF_IDLE);
    o.sequence=4;next.token=77;
    assert(mid_gf_guard_prepare(&g,&next,&o)==OK);
    o.sequence=5;
    assert(mid_gf_guard_cancel(&g,&o)==OK);
    assert(g.confirmed_front==88 && g.phase==MID_GF_IDLE);
    ++cases;
    /* Same surface as confirmed front is refused before any publication. */
    o.sequence=6;
    assert(mid_gf_guard_prepare(&g,&back,&o)==INVALID);
    assert(g.phase==MID_GF_IDLE);++cases;
}
static void bad_observations(void)
{
    unsigned i;
    for(i=0;i<10;++i) {
        struct mid_gf_guard g=fresh();
        struct mid_gf_observation o=obs(1,77);
        switch(i) {
        case 0:o.source=MID_GF_EVIDENCE_WRAPPER_COMBINED;break;
        case 1:o.source=MID_GF_EVIDENCE_NONE;break;
        case 2:o.sequence=0;break;
        case 3:o.owner=99;break;
        case 4:o.layer.id=1;break;
        case 5:o.layer.device=7;break;
        case 6:o.layer.display=7;break;
        case 7:o.layer.token=7;break;
        case 8:o.front=0;break;
        case 9:o.state_reconciled=0;break;
        }
        assert(mid_gf_guard_prepare(&g,&back,&o)==BLOCK);
        blocked(&g);++cases;
    }
    {
        struct mid_gf_guard g=fresh();
        assert(mid_gf_guard_prepare(&g,&back,0)==BLOCK);
        blocked(&g);++cases;
    }
    for(i=0;i<3;++i) {
        struct mid_gf_guard g=finished();
        struct mid_gf_observation o=obs(2,77);
        if(i==0)o.sequence=1;
        if(i==1)o.front=99;
        if(i==2)o.source=MID_GF_EVIDENCE_WRAPPER_COMBINED;
        assert(mid_gf_guard_authorize_update(&g,&o)==BLOCK);
        blocked(&g);++cases;
    }
    for(i=0;i<4;++i) {
        struct mid_gf_guard g=awaiting();
        struct mid_gf_observation o=obs(3,88);
        if(i==0)o.sequence=2;
        if(i==1)o.front=77;
        if(i==2)o.owner=99;
        if(i==3)o.source=MID_GF_EVIDENCE_WRAPPER_COMBINED;
        assert(mid_gf_guard_confirm(&g,&o)==BLOCK);
        assert(g.confirmed_front==77);
        blocked(&g);++cases;
    }
}
static void failure_transactions(void)
{
    struct mid_gf_guard g;
    struct mid_gf_observation o=obs(2,77);
    g=prepared();assert(mid_gf_guard_finish_report(&g,0,0)==BLOCK);blocked(&g);++cases;
    g=prepared();assert(mid_gf_guard_finish_report(&g,19,1)==BLOCK);blocked(&g);++cases;
    g=prepared();assert(mid_gf_guard_finish_report(&g,0,2)==BLOCK);blocked(&g);++cases;
    g=authorized();assert(mid_gf_guard_update_report(&g,19)==BLOCK);blocked(&g);++cases;
    g=authorized();assert(mid_gf_guard_cancel(&g,&o)==BLOCK);blocked(&g);++cases;
    g=awaiting();assert(mid_gf_guard_cancel(&g,&o)==BLOCK);blocked(&g);++cases;
    g=prepared();o.sequence=1;assert(mid_gf_guard_cancel(&g,&o)==BLOCK);blocked(&g);++cases;
    g=finished();o.sequence=2;assert(mid_gf_guard_cancel(&g,&o)==OK);++cases;
    g=prepared();assert(mid_gf_guard_uncertain(&g)==BLOCK);blocked(&g);++cases;
    g=prepared();assert(mid_gf_guard_update_report(&g,0)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_gf_guard_finish_report(&g,0,1)==BLOCK);blocked(&g);++cases;
    g=awaiting();assert(mid_gf_guard_update_report(&g,0)==BLOCK);blocked(&g);++cases;
    g=fresh();o=obs(1,88);o.source=MID_GF_EVIDENCE_WRAPPER_COMBINED;
    assert(mid_gf_guard_prepare(&g,&back,&o)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_gf_guard_prepare(&g,0,&o)==INVALID);assert(g.phase==MID_GF_IDLE);++cases;
}
int main(void)
{
    create_validation();stage_validation();normal_transactions();
    bad_observations();failure_transactions();
    printf("R02V guarded policy scenarios passed: %u\n",cases);
    return 0;
}
