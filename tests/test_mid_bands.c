#include "../src/mid_bands.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

struct sink_context {
    uint8_t *out;
    size_t pitch, width_bytes;
    unsigned height, next, calls, fail_at;
};
static int copy_sink(void *opaque,unsigned first,unsigned rows,
                     const uint8_t *data,size_t pitch)
{
    struct sink_context *s=opaque;
    unsigned i;
    assert(first==s->next && rows>0 && rows<=s->height-first);
    assert(pitch==s->width_bytes);
    s->calls++;
    if(s->fail_at==s->calls)return 1;
    for(i=0;i<rows;i++)
        memcpy(s->out+(first+i)*s->pitch,data+i*pitch,pitch);
    s->next+=rows;
    return 0;
}
static uint32_t state=0x83a56bf2u;
static uint8_t rnd(void){state=state*1664525u+1013904223u;return (uint8_t)(state>>24);}
static void trial(unsigned w,unsigned h,unsigned band,enum mid_matrix m)
{
    /* Deliberately odd strides, minimal legal input lengths, unaligned scratch. */
    size_t yp=w+3,up=w/2+5,vp=w/2+1,dp=w*2+7;
    size_t yl=(h-1)*yp+w,ul=(h/2-1)*up+w/2,vl=(h/2-1)*vp+w/2;
    size_t sl=w*2*(band<h?band:h),dl=dp*h,i;
    uint8_t *y=malloc(yl),*u=malloc(ul),*v=malloc(vl);
    uint8_t *ref=malloc(dl),*out=malloc(dl),*scratch=malloc(sl+2);
    struct mid_plane a={y,yl,yp},b={u,ul,up},c={v,vl,vp};
    struct sink_context s={out,dp,w*2,h,0,0,0};
    assert(y&&u&&v&&ref&&out&&scratch);
    for(i=0;i<yl;i++)y[i]=rnd();
    for(i=0;i<ul;i++)u[i]=rnd();
    for(i=0;i<vl;i++)v[i]=rnd();
    memset(ref,0x5a,dl);memset(out,0x5a,dl);memset(scratch,0x91,sl+2);
    assert(mid_yuv420_to_argb1555(a,b,c,ref,dl,dp,w,h,m)==0);
    assert(mid_render_bands(a,b,c,w,h,m,band,scratch+1,sl,copy_sink,&s)==0);
    assert(s.next==h && s.calls==(h+band-1)/band && memcmp(ref,out,dl)==0);
    assert(scratch[0]==0x91 && scratch[sl+1]==0x91);
    /* No sink invocation on invalid entire-frame geometry. */
    s.calls=s.next=0;
    assert(mid_render_bands(a,b,c,w,h,m,band,scratch+1,sl-1,copy_sink,&s)==MID_BAND_INVALID);
    a.len--;
    assert(mid_render_bands(a,b,c,w,h,m,band,scratch+1,sl,copy_sink,&s)==MID_BAND_INVALID);
    a.len++;
    assert(mid_render_bands(a,b,c,w,h,m,3,scratch+1,sl,copy_sink,&s)==MID_BAND_INVALID);
    assert(mid_render_bands(a,b,c,w,h,m,band,scratch+1,sl,NULL,&s)==MID_BAND_INVALID);
    assert(mid_render_bands(a,b,c,w,h,(enum mid_matrix)3,band,scratch+1,sl,copy_sink,&s)==MID_BAND_INVALID);
    assert(s.calls==0);
    s.fail_at=1;s.calls=0;
    assert(mid_render_bands(a,b,c,w,h,m,band,scratch+1,sl,copy_sink,&s)==MID_BAND_SINK_FAILED);
    assert(s.calls==1 && s.next==0);
    if(band<h){
        s.calls=s.next=0;s.fail_at=2;
        assert(mid_render_bands(a,b,c,w,h,m,band,scratch+1,sl,copy_sink,&s)==MID_BAND_SINK_FAILED);
        assert(s.calls==2 && s.next==band);
    }
    free(y);free(u);free(v);free(ref);free(out);free(scratch);
}
int main(void){
    const unsigned bands[]={2,4,6,16,32,64,480,482};
    const unsigned dims[][2]={{2,2},{4,6},{18,10},{32,24},{800,480}};
    unsigned m,i,j;
    for(m=0;m<2;m++)for(i=0;i<sizeof dims/sizeof dims[0];i++)
        for(j=0;j<sizeof bands/sizeof bands[0];j++)
            trial(dims[i][0],dims[i][1],bands[j],(enum mid_matrix)m);
    puts("PASS: 80 configurations, full-frame byte parity, padding and scratch guards, invalid geometry, fail-stop sink");
    return 0;
}
