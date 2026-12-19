#include "../src/mid_frame_fast.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define W 512u
#define H 512u
#define N (W*H)
static uint8_t Y[N], U[N/4], V[N/4], R[N*2], F[N*2];

static void exhaustive(void)
{
    unsigned m,l,u,v;
    struct mid_plane y={Y,sizeof Y,W},a={U,sizeof U,W/2},b={V,sizeof V,W/2};
    for(u=0;u<256;u++)for(v=0;v<256;v++){
        U[u*256+v]=(uint8_t)u; V[u*256+v]=(uint8_t)v;
    }
    for(m=0;m<2;m++){
        for(l=0;l<256;l+=4){
            unsigned row,col;
            for(row=0;row<H;row++)
                for(col=0;col<W;col++)Y[row*W+col]=(uint8_t)(l+2*(row&1)+(col&1));
            assert(mid_yuv420_to_argb1555(y,a,b,R,sizeof R,W*2,W,H,(enum mid_matrix)m)==0);
            assert(mid_yuv420_to_argb1555_fast(y,a,b,F,sizeof F,W*2,W,H,(enum mid_matrix)m)==0);
            if(memcmp(R,F,sizeof R)!=0){
                fprintf(stderr,"mismatch matrix=%u luma group=%u\n",m,l);exit(1);
            }
        }
    }
    puts("PASS: all 33,554,432 Y/U/V/matrix pixel combinations equal R01 reference");
}

static void padded(void)
{
    uint8_t yy[15]={16,81,145,235,0, 128,100,200,16,0, 0,0,0,0,0};
    uint8_t uu[4]={90,54,0,0},vv[4]={240,34,0,0},r[32],f[32];
    struct mid_plane y={yy,sizeof yy,5},u={uu,sizeof uu,4},v={vv,sizeof vv,4};
    enum mid_matrix m;
    for(m=MID_BT601;m<=MID_BT709;m++){
        memset(r,0x5a,sizeof r);memset(f,0x5a,sizeof f);
        assert(mid_yuv420_to_argb1555(y,u,v,r,sizeof r,13,4,2,m)==0);
        assert(mid_yuv420_to_argb1555_fast(y,u,v,f,sizeof f,13,4,2,m)==0);
        assert(memcmp(r,f,sizeof r)==0);
        assert(mid_yuv420_to_argb1555_fast(y,u,v,f,20,13,4,2,m)==-1);
        assert(mid_yuv420_to_argb1555_fast(y,u,v,f,sizeof f,7,4,2,m)==-1);
        assert(mid_yuv420_to_argb1555_fast(y,u,v,f,sizeof f,13,3,2,m)==-1);
        assert(mid_yuv420_to_argb1555_fast(y,u,v,NULL,sizeof f,13,4,2,m)==-1);
        assert(mid_yuv420_to_argb1555_fast(y,u,v,f,sizeof f,13,4,2,(enum mid_matrix)9)==-1);
    }
    y.len=8;
    assert(mid_yuv420_to_argb1555_fast(y,u,v,f,sizeof f,13,4,2,MID_BT601)==-1);
    puts("PASS: padded pitches, untouched padding and invalid input checks");
}
int main(void){padded();exhaustive();return 0;}
