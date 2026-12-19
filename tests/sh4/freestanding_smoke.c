/* Portable renderer architecture smoke test; no Linux/QNX libc. */
#include "../../src/mid_presenter.h"
#include "../../src/mid_frame_fast.h"
#include "../../src/mid_bounds.h"

typedef char pointer_is_32bit[sizeof(void*)==4?1:-1];
typedef char size_is_32bit[sizeof(size_t)==4?1:-1];
void *memcpy(void *dst,const void *src,size_t n){
    uint8_t *d=dst;const uint8_t *s=src;size_t i;
    for(i=0;i<n;i++)d[i]=s[i];
    return dst;
}
void *memset(void *dst,int c,size_t n){
    uint8_t *d=dst;size_t i;
    for(i=0;i<n;i++)d[i]=(uint8_t)c;
    return dst;
}
static int same(const uint8_t *a,const uint8_t *b,size_t n){
    size_t i;for(i=0;i<n;i++)if(a[i]!=b[i])return 0;
    return 1;
}

#define W 8u
#define H 6u
#define N (W*H)
static uint8_t ydata[N],udata[N/4],vdata[N/4],a[N*2],b[N*2],scratch[W*2*4];
static struct mid_plane y={ydata,sizeof ydata,W},u={udata,sizeof udata,W/2},v={vdata,sizeof vdata,W/2};
struct mock { uint8_t stage[N*2],front[N*2]; unsigned row,owned,fail,aborts; };
static int begin(void *o,unsigned w,unsigned h){
    struct mock *m=o;if(m->owned||w!=W||h!=H)return 1;
    m->row=0;m->owned=1;return 0;
}
static int write_rows(void *o,unsigned first,unsigned rows,const uint8_t *p,size_t pitch){
    struct mock *m=o;
    if(!m->owned||m->row!=first||pitch!=W*2||rows>H-first)return 1;
    if(m->fail&&first)return 1;
    memcpy(m->stage+first*pitch,p,rows*pitch);m->row+=rows;return 0;
}
static int commit(void *o){
    struct mock *m=o;if(!m->owned||m->row!=H)return 1;
    memcpy(m->front,m->stage,sizeof m->front);m->owned=0;return 0;
}
static int abort_frame(void *o){
    struct mock *m=o;if(!m->owned)return 1;
    m->aborts++;m->owned=0;return 0;
}

int smoke_main(void){
    uint16_t word=0x1234;
    uint32_t seed=0x725ae375u;
    unsigned m,j,k;
    struct mock mock;
    struct mid_presenter p;
    struct mid_surface_ops ops={begin,write_rows,commit,abort_frame,0};
    if(((const uint8_t*)&word)[0]!=0x34)return 10;
    /* Isolate static initializers, volatile runtime bounds and cross-module
       by-value plane validation before conversion. Distinct exit codes are
       diagnostic failures, not successful smoke results. */
    if(y.data!=ydata || u.data!=udata || v.data!=vdata)return 20;
    if(y.len!=N || y.pitch!=W || u.len!=N/4 || v.len!=N/4 ||
       u.pitch!=W/2 || v.pitch!=W/2)return 21;
    {
        volatile uint32_t n=N,pitch=W,cols=W,rows=H;
        if(!mid_buffer_fits32(n,pitch,cols,rows))return 22;
        if(mid_buffer_fits32(n-1,pitch,cols,rows))return 23;
    }
    if(mid_validate_bands(y,u,v,W,H,MID_BT601,4,scratch,sizeof scratch))return 24;
    memset(ydata,16,sizeof ydata);memset(udata,128,sizeof udata);memset(vdata,128,sizeof vdata);
    if(mid_yuv420_to_argb1555(y,u,v,a,sizeof a,W*2,W,H,MID_BT601))return 11;
    for(k=0;k<N;k++)if(a[k*2]!=0||a[k*2+1]!=0x80)return 12;
    /* Invalid inputs must not write even a single byte. */
    {
        struct mid_plane bad=y;
        bad.len--;
        if(mid_yuv420_to_argb1555(bad,u,v,a,sizeof a,W*2,W,H,MID_BT601)!=-1)return 25;
        if(mid_yuv420_to_argb1555_fast(y,u,v,a,sizeof a-1,W*2,W,H,MID_BT601)!=-1)return 26;
        if(mid_yuv420_to_argb1555(y,u,v,a,sizeof a,W*2,W,H,(enum mid_matrix)2)!=-1)return 27;
        for(k=0;k<N;k++)if(a[k*2]!=0||a[k*2+1]!=0x80)return 28;
    }

    /* 256 deterministic frames per matrix; 24,576 packed pixels. */
    for(m=0;m<2;m++)for(j=0;j<256;j++){
        for(k=0;k<N;k++){seed=1664525u*seed+1013904223u;ydata[k]=(uint8_t)(seed>>24);}
        for(k=0;k<N/4;k++){seed=1664525u*seed+1013904223u;udata[k]=(uint8_t)(seed>>24);seed=1664525u*seed+1013904223u;vdata[k]=(uint8_t)(seed>>24);}
        if(mid_yuv420_to_argb1555(y,u,v,a,sizeof a,W*2,W,H,(enum mid_matrix)m))return 13;
        if(mid_yuv420_to_argb1555_fast(y,u,v,b,sizeof b,W*2,W,H,(enum mid_matrix)m)||!same(a,b,sizeof a))return 14;
        memset(&mock,0,sizeof mock);
        if(mid_presenter_init(&p,&ops,&mock))return 15;
        if(mid_present_frame(&p,y,u,v,W,H,(enum mid_matrix)m,4,scratch,sizeof scratch)||!same(mock.front,a,sizeof a))return 16;
        /* First band may have reached staging; second write fails. Front unchanged. */
        mock.fail=1;
        if(mid_present_frame(&p,y,u,v,W,H,(enum mid_matrix)m,4,scratch,sizeof scratch)!=MID_PRESENT_WRITE_FAILED)return 17;
        if(mock.owned||mock.aborts!=1||!same(mock.front,a,sizeof a))return 18;
    }
    return 0;
}
