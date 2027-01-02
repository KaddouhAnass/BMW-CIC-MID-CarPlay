/* Fixed trusted synthetic YUV workload, CPU/RAM only. No native QNX. */
#include "../src/mid_bands.h"
#include "sh4/decoder/io.h"
#include <string.h>

#define W 800u
#define H 480u
#define N (W*H)
#ifndef R02AY_BAND
#define R02AY_BAND 16u
#endif
#ifndef R02AY_REPEATS
#define R02AY_REPEATS 24u
#endif

static uint8_t y[N],u[N/4u],v[N/4u],out[2u*N],scratch[W*2u*R02AY_BAND];
static uint32_t rng=0xd67a612fu;
static uint8_t next_byte(void)
{
    rng=1664525u*rng+1013904223u;
    return (uint8_t)(rng>>24);
}

static int copy_sink(void *ctx,unsigned row,unsigned rows,const uint8_t *p,size_t pitch)
{
    unsigned *next=ctx;
    if(*next!=row||pitch!=W*2u||!rows||row>H||rows>H-row)return -1;
    memcpy(out+(size_t)row*pitch,p,(size_t)rows*pitch);
    *next+=rows;
    return 0;
}

static uint32_t digest(const uint8_t *p,size_t n)
{
    uint32_t d=2166136261u;
    size_t i;
    for(i=0;i<n;i++)d=(d^p[i])*16777619u;
    return d;
}

int smoke_main(void)
{
    struct mid_plane a={y,sizeof y,W},b={u,sizeof u,W/2u},c={v,sizeof v,W/2u};
    uint32_t result[6]={0x59413052u,R02AY_BAND,R02AY_REPEATS,0,0,0};
    uint8_t wire[sizeof result];
    unsigned m,iter,next,i;
    for(i=0;i<N;i++)y[i]=next_byte();
    for(i=0;i<N/4u;i++){u[i]=next_byte();v[i]=next_byte();}
    /* Each matrix renders exactly REPEATS frames. The final full-frame
     * digest of each matrix excludes timing and is checked against scalar
     * reference, while the copied frame and sink order are verified on
     * every iteration. No output except six LE words. */
    for(m=0;m<2;m++){
        for(iter=0;iter<R02AY_REPEATS;iter++){
            next=0;
            if(mid_render_bands(a,b,c,W,H,(enum mid_matrix)m,R02AY_BAND,
                    scratch,sizeof scratch,copy_sink,&next)||next!=H)return 1;
        }
        result[3+m]=digest(out,sizeof out);
    }
    result[5]=sizeof scratch;
    for(i=0;i<6;i++){
        uint32_t p=result[i];wire[4*i]=(uint8_t)p;wire[4*i+1]=(uint8_t)(p>>8);
        wire[4*i+2]=(uint8_t)(p>>16);wire[4*i+3]=(uint8_t)(p>>24);
    }
    return r02e_write(wire,sizeof wire)?2:0;
}
#ifdef R02E_HOST
int main(void){return smoke_main();}
#endif
