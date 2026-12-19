/* Standalone benchmark; no framebuffer access, network or vehicle I/O. */
#define _POSIX_C_SOURCE 200112L
#if defined(__QNXNTO__) && !defined(_QNX_SOURCE)
#define _QNX_SOURCE 1 /* legacy QNX time.h exposes CLOCK_MONOTONIC via this */
#endif
#include "../src/mid_frame_fast.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define W 800u
#define H 480u
#define N (W*H)
static uint8_t y[N],u[N/4],v[N/4],r[N*2],f[N*2];
static uint32_t seed=0x12345678u;
static uint8_t next_byte(void){seed=1664525u*seed+1013904223u;return (uint8_t)(seed>>24);}
static uint32_t digest(const uint8_t *p,size_t n){
    uint32_t h=2166136261u;size_t i;
    for(i=0;i<n;i++)h=(h^p[i])*16777619u;
    return h;
}
static double now(void){
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)){perror("clock_gettime");exit(2);}
    return (double)t.tv_sec+(double)t.tv_nsec*1e-9;
}
typedef int (*kernel)(struct mid_plane,struct mid_plane,struct mid_plane,
                       uint8_t*,size_t,size_t,unsigned,unsigned,enum mid_matrix);
static double time_one(kernel k,uint8_t *dst,unsigned reps,enum mid_matrix m){
    struct mid_plane a={y,sizeof y,W},b={u,sizeof u,W/2},c={v,sizeof v,W/2};
    double start=now();unsigned i;
    for(i=0;i<reps;i++)if(k(a,b,c,dst,N*2,W*2,W,H,m))exit(3);
    return (now()-start)*1000.0/reps;
}
int main(int argc,char **argv){
    unsigned reps=60,round,m;size_t i; const char *target;
    if(argc>2){fprintf(stderr,"usage: %s [repetitions 1..10000]\n",argv[0]);return 2;}
    if(argc==2){char *end;unsigned long n=strtoul(argv[1],&end,10);
        if(*end||end==argv[1]||n<1||n>10000)return 2;
        reps=(unsigned)n;
    }
#if defined(__QNXNTO__) && (defined(__sh__) || defined(__SH4__))
    target="QNX/SH target (execution environment not independently attested)";
#elif defined(__x86_64__)
    target="x86-64 host";
#else
    target="other CPU/OS";
#endif
    for(i=0;i<sizeof y;i++)y[i]=next_byte();
    for(i=0;i<sizeof u;i++){u[i]=next_byte();v[i]=next_byte();}
    printf("Conversion only; %s; 800x480; %u iterations per sample\n",target,reps);
    for(m=0;m<2;m++){
        double best_r=1e99,best_f=1e99;
        /* Warm up both, alternate test order, compare all bytes outside timing. */
        time_one(mid_yuv420_to_argb1555,r,1,(enum mid_matrix)m);
        time_one(mid_yuv420_to_argb1555_fast,f,1,(enum mid_matrix)m);
        for(round=0;round<5;round++){
            double a,b;
            if(round&1){
                b=time_one(mid_yuv420_to_argb1555_fast,f,reps,(enum mid_matrix)m);
                a=time_one(mid_yuv420_to_argb1555,r,reps,(enum mid_matrix)m);
            }else{
                a=time_one(mid_yuv420_to_argb1555,r,reps,(enum mid_matrix)m);
                b=time_one(mid_yuv420_to_argb1555_fast,f,reps,(enum mid_matrix)m);
            }
            if(memcmp(r,f,sizeof r)){fputs("FAIL: output differs\n",stderr);return 4;}
            if(a<best_r)best_r=a;
            if(b<best_f)best_f=b;
            printf("BT.%s round %u: reference %.3f ms, candidate %.3f ms\n",m?"709":"601",round+1,a,b);
        }
        printf("BT.%s best: reference %.3f ms candidate %.3f ms ratio %.3fx; FNV1a32=%08lx\n",
          m?"709":"601",best_r,best_f,best_f>0?best_r/best_f:0,(unsigned long)digest(f,sizeof f));
    }
    puts("PASS: both kernels produce identical output; no decode/display timing");
    return 0;
}
