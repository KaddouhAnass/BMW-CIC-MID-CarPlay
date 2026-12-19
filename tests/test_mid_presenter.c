#include "../src/mid_presenter.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define W 18u
#define H 10u
#define BYTES (W*H*2)
#define PITCH (W*2+5)
#define BAND 4u

struct mock {
    uint8_t front[PITCH*H],stage[PITCH*H],baseline[PITCH*H];
    unsigned begin,write,commit,abort,next,owned,checks;
    unsigned fail_begin,fail_write,fail_commit,fail_abort,cancel_at;
    struct mid_presenter *p;
    int reentrant;
};
static uint8_t Y[W*H],U[W*H/4],V[W*H/4],scratch[W*2*BAND],expected[PITCH*H];
static struct mid_plane y={Y,sizeof Y,W},u={U,sizeof U,W/2},v={V,sizeof V,W/2};

static int begin(void *ctx,unsigned w,unsigned h) {
    struct mock *m=ctx;
    assert(!m->owned && w==W && h==H);
    assert(!memcmp(m->front,m->baseline,sizeof m->front));
    m->begin++;
    if(m->fail_begin)return -1;
    m->owned=1;m->next=0;memset(m->stage,0xa5,sizeof m->stage);
    if(m->reentrant)assert(mid_present_frame(m->p,y,u,v,W,H,MID_BT601,BAND,scratch,sizeof scratch)==MID_PRESENT_BUSY);
    return 0;
}
static int write_rows(void *ctx,unsigned row,unsigned rows,const uint8_t *bytes,size_t pitch){
    unsigned i;struct mock *m=ctx;
    assert(m->owned && row==m->next && rows<=H-row && pitch==W*2);
    assert(!memcmp(m->front,m->baseline,sizeof m->front));
    m->write++;
    if(m->write==m->fail_write)return -1;
    for(i=0;i<rows;i++)memcpy(m->stage+(row+i)*PITCH,bytes+i*pitch,pitch);
    m->next+=rows;
    return 0;
}
static int commit(void *ctx){
    struct mock *m=ctx;
    assert(m->owned && m->next==H && !memcmp(m->front,m->baseline,sizeof m->front));
    m->commit++;
    if(m->fail_commit)return -1;
    memcpy(m->front,m->stage,sizeof m->front);m->owned=0;return 0;
}
static int abort_frame(void *ctx){
    struct mock *m=ctx;
    assert(m->owned && !memcmp(m->front,m->baseline,sizeof m->front));
    m->abort++;
    if(m->fail_abort)return -1;
    m->owned=0;return 0;
}
static int cancel(void *ctx){struct mock *m=ctx;return ++m->checks==m->cancel_at;}
static const struct mid_surface_ops ops={begin,write_rows,commit,abort_frame,cancel};

static void reset(struct mock *m,struct mid_presenter *p) {
    memset(m,0,sizeof *m);memset(m->front,0x33,sizeof m->front);
    memcpy(m->baseline,m->front,sizeof m->front);m->p=p;
    assert(mid_presenter_init(p,&ops,m)==0);
}
static int render(struct mid_presenter *p){return mid_present_frame(p,y,u,v,W,H,MID_BT601,BAND,scratch,sizeof scratch);}
static void untouched(struct mock *m){assert(!memcmp(m->front,m->baseline,sizeof m->front));}
int main(void){
    struct mid_presenter p;
    struct mock m;
    unsigned i;
    for(i=0;i<sizeof Y;i++)Y[i]=(uint8_t)(i*29u);
    for(i=0;i<sizeof U;i++){U[i]=(uint8_t)(i*13u);V[i]=(uint8_t)(i*37u);}
    memset(expected,0xa5,sizeof expected);
    assert(mid_yuv420_to_argb1555(y,u,v,expected,sizeof expected,PITCH,W,H,MID_BT601)==0);

    reset(&m,&p);m.reentrant=1;
    assert(render(&p)==0 && m.begin==1 && m.write==3 && m.commit==1 && !m.abort && !m.owned);
    assert(!memcmp(m.front,expected,sizeof expected));
    /* Invalid preflight: no callbacks. */
    reset(&m,&p);
    assert(mid_present_frame(&p,y,u,v,W,H,MID_BT601,BAND,scratch,sizeof scratch-1)==MID_PRESENT_INVALID);
    assert(!m.begin && !m.checks);
    /* Cancellation before acquisition, before any band, between bands,
       and after final band immediately before commit. */
    for(i=1;i<=5;i++){
        reset(&m,&p);m.cancel_at=i;
        assert(render(&p)==MID_PRESENT_CANCELLED);
        untouched(&m);assert(!m.commit && !m.owned);
        assert(m.begin==(i>1) && m.abort==(i>1));
        assert(m.write==(i>2?i-2:0));
    }
    reset(&m,&p);m.fail_begin=1;
    assert(render(&p)==MID_PRESENT_BEGIN_FAILED && m.begin==1 && !m.abort && !m.write && !m.owned);untouched(&m);
    for(i=1;i<=3;i++){
        reset(&m,&p);m.fail_write=i;
        assert(render(&p)==MID_PRESENT_WRITE_FAILED && m.write==i && m.abort==1 && !m.commit && !m.owned);untouched(&m);
    }
    reset(&m,&p);m.fail_commit=1;
    assert(render(&p)==MID_PRESENT_COMMIT_FAILED && m.commit==1 && m.abort==1 && !m.owned);untouched(&m);
    /* A failed discard requires external recovery and prevents reuse. */
    reset(&m,&p);m.fail_write=2;m.fail_abort=1;
    assert(render(&p)==MID_PRESENT_RECOVERY_REQUIRED && m.owned && p.blocked && m.abort==1);untouched(&m);
    assert(render(&p)==MID_PRESENT_RECOVERY_REQUIRED && m.begin==1 && m.abort==1 && m.write==2);
    puts("PASS: transactional staging parity, preflight, cancellation at every boundary, reentry, begin/write/commit failure, discard failure latch");
    return 0;
}
