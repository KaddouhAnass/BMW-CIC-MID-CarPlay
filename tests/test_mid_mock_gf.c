#include "../src/mid_mock_gf.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define W 8u
#define H 4u
#define ROW (W*2u)
#define PA 20u
#define PB 24u
static uint8_t a[PA*H],b[PB*H],y[W*H],u[W*H/4],v[W*H/4];
static uint8_t scratch[ROW*2],expected[ROW*H];
static const struct mid_plane Y={y,sizeof y,W},U={u,sizeof u,W/2},V={v,sizeof v,W/2};
static struct mid_mock_surface sa={a,sizeof a,PA,W,H,MID_MOCK_ARGB1555_LE};
static struct mid_mock_surface sb={b,sizeof b,PB,W,H,MID_MOCK_ARGB1555_LE};
static const struct mid_surface_ops *o=&mid_mock_gf_ops;
static void verify(const struct mid_mock_surface *s,const uint8_t *pixels,uint8_t guard)
{
    unsigned row;size_t i;
    for(row=0;row<H;row++){
        assert(!memcmp(s->pixels+row*s->pitch,pixels+row*ROW,ROW));
        for(i=ROW;i<s->pitch;i++)assert(s->pixels[row*s->pitch+i]==guard);
    }
}
static void padding(void)
{
    unsigned row,i;
    for(row=0;row<H;row++){
        for(i=ROW;i<PA;i++)assert(a[row*PA+i]==0xa5);
        for(i=ROW;i<PB;i++)assert(b[row*PB+i]==0x5a);
    }
}
static int present(struct mid_presenter *p)
{
    return mid_present_frame(p,Y,U,V,W,H,MID_BT601,2,scratch,sizeof scratch);
}
int main(void)
{
    struct mid_mock_gf m;
    struct mid_presenter p;
    struct mid_mock_surface bad;
    const unsigned faults[]={MID_MOCK_FAIL_BEGIN,MID_MOCK_FAIL_WRITE,
        MID_MOCK_FAIL_FINISH,MID_MOCK_FAIL_VSYNC,MID_MOCK_FAIL_PUBLISH};
    const int results[]={MID_PRESENT_BEGIN_FAILED,MID_PRESENT_WRITE_FAILED,
        MID_PRESENT_COMMIT_FAILED,MID_PRESENT_COMMIT_FAILED,MID_PRESENT_COMMIT_FAILED};
    unsigned i,finish,sync,publish;
    uint8_t previous[PB*H],*front;
    memset(a,0xa5,sizeof a);memset(b,0x5a,sizeof b);
    for(i=0;i<sizeof y;i++)y[i]=(uint8_t)(16+i*6);
    memset(u,92,sizeof u);memset(v,160,sizeof v);
    assert(!mid_yuv420_to_argb1555(Y,U,V,expected,sizeof expected,ROW,W,H,MID_BT601));

    assert(mid_mock_gf_init(0,&sa,&sb));
    bad=sb;bad.pitch=ROW-1;assert(mid_mock_gf_init(&m,&sa,&bad));
    bad=sb;bad.capacity=PB*H-1;assert(mid_mock_gf_init(&m,&sa,&bad));
    bad=sb;bad.format=(enum mid_mock_format)0;assert(mid_mock_gf_init(&m,&sa,&bad));
    bad=sb;bad.height=2;assert(mid_mock_gf_init(&m,&sa,&bad));
    bad=sb;bad.pitch=SIZE_MAX;assert(mid_mock_gf_init(&m,&sa,&bad));
    bad=sa;bad.pixels=a+1;assert(mid_mock_gf_init(&m,&sa,&bad));
    assert(mid_mock_gf_init(&m,&sa,&sa));
    assert(!mid_mock_gf_init(&m,&sa,&sb));

    assert(o->write(&m,0,2,scratch,ROW));assert(o->commit(&m));assert(o->abort(&m));
    assert(o->begin(&m,4,H));assert(!o->begin(&m,W,H));assert(o->begin(&m,W,H));
    assert(o->write(&m,2,2,scratch,ROW));assert(o->write(&m,0,0,scratch,ROW));
    assert(o->write(&m,0,H+1,scratch,ROW));assert(o->write(&m,0,2,scratch,ROW+2));
    assert(o->write(&m,0,2,a,ROW));assert(o->write(&m,0,2,b,ROW));
    assert(o->commit(&m));assert(!o->abort(&m));assert(!m.owned);padding();

    assert(!mid_presenter_init(&p,o,&m));
    assert(present(&p)==MID_PRESENT_OK);assert(m.front.pixels==b);
    assert(m.commits==1&&m.finish_checks==1&&m.sync_checks==1&&m.publish_checks==1);
    verify(&m.front,expected,0x5a);padding();
    memcpy(previous,m.front.pixels,m.front.pitch*H);front=m.front.pixels;
    memset(y,235,sizeof y);
    for(i=0;i<sizeof faults/sizeof faults[0];i++){
        finish=m.finish_checks;sync=m.sync_checks;publish=m.publish_checks;
        m.faults=faults[i];m.fail_write_at=2;
        assert(present(&p)==results[i]);
        assert(m.front.pixels==front&&!memcmp(previous,front,m.front.pitch*H));
        assert(!m.owned&&!m.blocked&&!p.blocked&&m.commits==1);
        assert(m.finish_checks==finish+(i>=2));
        assert(m.sync_checks==sync+(i>=3));
        assert(m.publish_checks==publish+(i>=4));
        padding();
    }
    m.faults=0;m.cancel_requested=1;
    assert(present(&p)==MID_PRESENT_CANCELLED);assert(m.front.pixels==front);
    m.cancel_requested=0;
    assert(present(&p)==MID_PRESENT_OK);assert(m.front.pixels==a&&m.commits==2);
    assert(!mid_yuv420_to_argb1555(Y,U,V,expected,sizeof expected,ROW,W,H,MID_BT601));
    verify(&m.front,expected,0xa5);padding();
    memcpy(previous,a,sizeof a);front=a;
    m.faults=MID_MOCK_FAIL_WRITE|MID_MOCK_FAIL_ABORT;m.fail_write_at=2;
    assert(present(&p)==MID_PRESENT_RECOVERY_REQUIRED);assert(m.blocked&&m.owned&&p.blocked);
    assert(!memcmp(previous,front,sizeof a));finish=m.finish_checks;
    m.faults=0;
    assert(present(&p)==MID_PRESENT_RECOVERY_REQUIRED);
    assert(o->begin(&m,W,H));assert(o->write(&m,2,2,scratch,ROW));assert(o->commit(&m));assert(o->abort(&m));
    assert(!memcmp(previous,front,sizeof a)&&m.finish_checks==finish&&m.commits==2);
    padding();
    puts("PASS: padded two-surface mock geometry, alias refusal, ordered writes, finish/sync/publish failures, cancellation and recovery latch");
    return 0;
}
