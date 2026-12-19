/* Host or standalone QNX experiment, no real display I/O. */
#define _POSIX_C_SOURCE 200112L
#if defined(__QNXNTO__) && !defined(_QNX_SOURCE)
#define _QNX_SOURCE 1
#endif
#include "../src/mid_bands.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define W 800u
#define H 480u
#define N (W*H)
static uint8_t y[N],u[N/4],v[N/4],full[N*2];
static uint32_t seed=0x12345678u;
static uint8_t next_byte(void){seed=1664525u*seed+1013904223u;return (uint8_t)(seed>>24);}
static uint32_t hash(uint32_t h,const uint8_t *p,size_t n){
    size_t i;for(i=0;i<n;i++)h=(h^p[i])*16777619u;return h;
}
struct context {uint32_t digest;unsigned next, calls;int hashing;};
static int sink(void *o,unsigned first,unsigned rows,const uint8_t *p,size_t pitch){
    struct context *s=o;
    if(first!=s->next || pitch!=W*2 || rows>H-first)return 1;
    if(s->hashing)s->digest=hash(s->digest,p,rows*pitch);
    s->calls++;s->next+=rows;
    return 0;
}
static double now(void){
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)){perror("clock_gettime");exit(2);}
    return (double)t.tv_sec+(double)t.tv_nsec*1e-9;
}
int main(int argc,char **argv){
    const unsigned bands[]={2,8,16,32,64,480};
    unsigned reps=40,i,j,m;size_t k;
    struct mid_plane a={y,sizeof y,W},b={u,sizeof u,W/2},c={v,sizeof v,W/2};
    if(argc>2)return 2;
    if(argc==2){char *end;unsigned long n=strtoul(argv[1],&end,10);
        if(end==argv[1]||*end||n<1||n>10000)return 2;
        reps=(unsigned)n;}
    for(k=0;k<sizeof y;k++)y[k]=next_byte();
    for(k=0;k<sizeof u;k++){u[k]=next_byte();v[k]=next_byte();}
    printf("800x480, reference kernel, %u frames/sample; sink callback counts only during timing\n",reps);
    puts("Scratch allocation excludes decoder/input storage and sink destination; test process also retains a comparison frame.");
    for(m=0;m<2;m++){
        uint32_t expected;
        double start=now(),finish;
        for(j=0;j<reps;j++)if(mid_yuv420_to_argb1555(a,b,c,full,sizeof full,W*2,W,H,(enum mid_matrix)m))return 3;
        finish=now();
        expected=hash(2166136261u,full,sizeof full);
        printf("BT.%s full frame: %.3f ms/frame, output bytes=%lu, hash=%08lx\n",m?"709":"601",1000*(finish-start)/reps,(unsigned long)sizeof full,(unsigned long)expected);
        for(i=0;i<sizeof bands/sizeof bands[0];i++){
            size_t len=W*2*bands[i];
            uint8_t *scratch=malloc(len);
            struct context s={2166136261u,0,0,1};
            if(!scratch)return 4;
            if(mid_render_bands(a,b,c,W,H,(enum mid_matrix)m,bands[i],scratch,len,sink,&s)||s.next!=H||s.digest!=expected){free(scratch);return 5;}
            start=now();
            for(j=0;j<reps;j++){
                s.next=0;s.calls=0;s.hashing=0;
                if(mid_render_bands(a,b,c,W,H,(enum mid_matrix)m,bands[i],scratch,len,sink,&s)||s.next!=H){free(scratch);return 6;}
            }
            finish=now();
            printf("  band=%3u rows, scratch=%6lu bytes, calls=%3u, %.3f ms/frame\n",bands[i],(unsigned long)len,s.calls,1000*(finish-start)/reps);
            free(scratch);
        }
    }
    puts("PASS: all band hashes match full frame; no display, copy or decoder timing");
    return 0;
}
