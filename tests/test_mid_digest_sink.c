#include "../src/mid_digest_sink.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static uint32_t hash(const uint8_t *p,size_t n)
{
    uint32_t h=2166136261u;size_t i;for(i=0;i<n;i++)h=(h^p[i])*16777619u;return h;
}
int main(void)
{
    struct mid_digest_sink m;struct mid_presenter p;
    uint8_t pixels[32],uniform[32],scratch[16],ybuf[16],u[4],v[4],ref[32];
    uint32_t initial;unsigned i;
    struct mid_plane y={ybuf,sizeof ybuf,4},up={u,sizeof u,2},vp={v,sizeof v,2};
    for(i=0;i<sizeof pixels;i++)pixels[i]=(uint8_t)i;
    memset(uniform,0xa5,sizeof uniform);memset(ybuf,100,sizeof ybuf);memset(u,90,sizeof u);memset(v,200,sizeof v);
    assert(mid_digest_init(&m,4,4,0xa5)==0);initial=hash(uniform,sizeof uniform);assert(m.front_digest==initial);
    assert(mid_digest_init(&m,3,4,0)==-1);assert(m.front_digest==initial);
    assert(mid_digest_ops.begin(&m,4,2)!=0);
    assert(mid_digest_ops.write(&m,0,2,pixels,8)!=0);
    assert(mid_digest_ops.begin(&m,4,4)==0);assert(mid_digest_ops.begin(&m,4,4)!=0);
    assert(mid_digest_ops.write(&m,2,2,pixels,8)!=0);assert(mid_digest_ops.write(&m,0,2,pixels,7)!=0);
    assert(mid_digest_ops.write(&m,0,2,pixels,8)==0);assert(mid_digest_ops.commit(&m)!=0);
    assert(m.front_digest==initial&&m.owned&&m.commits==0);
    assert(mid_digest_ops.abort(&m)==0);assert(!m.owned&&m.front_digest==initial);
    assert(mid_digest_ops.begin(&m,4,4)==0);assert(mid_digest_ops.write(&m,0,2,pixels,8)==0);
    assert(mid_digest_ops.write(&m,2,2,pixels+16,8)==0);assert(mid_digest_ops.commit(&m)==0);
    assert(m.front_digest==hash(pixels,sizeof pixels)&&!m.owned&&m.commits==1);
    assert(mid_digest_ops.abort(&m)!=0);
    assert(mid_presenter_init(&p,&mid_digest_ops,&m)==0);
    assert(mid_yuv420_to_argb1555(y,up,vp,ref,sizeof ref,8,4,4,MID_BT601)==0);
    assert(mid_present_frame(&p,y,up,vp,4,4,MID_BT601,2,scratch,sizeof scratch)==0);
    assert(m.front_digest==hash(ref,sizeof ref)&&m.commits==2&&!m.owned);
    assert(mid_present_frame(&p,y,up,vp,4,4,MID_BT601,2,scratch,sizeof scratch-1)!=0);
    assert(m.front_digest==hash(ref,sizeof ref)&&m.commits==2&&!m.owned);
    puts("PASS: digest transaction, invalid ordering, incomplete abort, commit, presenter and reference parity");
    return 0;
}
