#define _POSIX_C_SOURCE 200809L
#include "../src/mid_frame.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <inttypes.h>
#define W 800
#define H 480
#define N (W*H)
static uint8_t frame[N*3/2], out[N*2];
static double sec(void){struct timespec t; if(clock_gettime(CLOCK_MONOTONIC,&t))exit(1);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char **argv)
{
    FILE *in,*dst;
    unsigned count=0; size_t n; double total=0;
    uint64_t s=0; double t;
    if(argc!=3){fprintf(stderr,"usage: %s input.yuv output.argb1555le\n",argv[0]);return 2;}
    in=fopen(argv[1],"rb");dst=fopen(argv[2],"wb");
    if(!in||!dst){perror("open");return 2;}
    while((n=fread(frame,1,sizeof(frame),in)) != 0){
        struct mid_plane y={frame,N,W},u={frame+N,N/4,W/2},v={frame+N+N/4,N/4,W/2};
        if(n!=sizeof(frame)){fputs("truncated input frame\n",stderr);return 3;}
        t=sec();
        if(mid_yuv420_to_argb1555(y,u,v,out,sizeof(out),2*W,W,H,MID_BT601))return 4;
        total+=sec()-t;
        if(count==0 && fwrite(out,1,sizeof(out),dst)!=sizeof(out))return 5;
        count++;s+=out[count%(N*2)];
    }
    if(ferror(in)||fclose(in)||fclose(dst)||!count)return 6;
    printf("Host-only: %u frames 800x480, conversion total %.6f seconds, mean %.3f ms/frame; checksum %" PRIu64 "\n",count,total,1000*total/count,s);
    return 0;
}
