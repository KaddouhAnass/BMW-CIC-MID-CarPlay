/* OFFLINE TEST ONLY. For trusted synthetic constrained-baseline streams.
 * Upstream h264bsd is a separate dependency; never feed arbitrary phone data
 * to this test executable. It does not open a graphics device or a car. */
#define _POSIX_C_SOURCE 200809L
#include "../src/mid_frame.h"
#include "h264bsd_decoder.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <stdint.h>
#define W 800u
#define H 480u
#define N (W*H)
static uint8_t packed[N*2];
static unsigned frames;
static double conversion;
static double sec(void){struct timespec t; if(clock_gettime(CLOCK_MONOTONIC,&t))exit(1);return t.tv_sec+t.tv_nsec*1e-9;}
static int drain(storage_t *s,FILE *yuv,FILE *rgb)
{
    u32 id,idr,err; u8 *p;
    while((p=h264bsdNextOutputPicture(s,&id,&idr,&err))!=NULL){
        double t; struct mid_plane y={p,N,W},u={p+N,N/4,W/2},v={p+N+N/4,N/4,W/2};
        if(err || h264bsdPicWidth(s)*16u!=W || h264bsdPicHeight(s)*16u!=H)return -1;
        t=sec();
        if(mid_yuv420_to_argb1555(y,u,v,packed,sizeof(packed),W*2,W,H,MID_BT601))return -1;
        conversion+=sec()-t;
        if(fwrite(p,1,N*3/2,yuv)!=N*3/2)return -1;
        if(!frames && fwrite(packed,1,sizeof(packed),rgb)!=sizeof(packed))return -1;
        frames++;
    }
    return 0;
}
int main(int argc,char **argv)
{
    FILE *in,*yuv,*rgb; long bytes; u8 *buf; u32 pos=0,used=0,next_id=0; int stall=0,fail=0;
    storage_t dec; double t,decode=0;
    if(argc!=4){fprintf(stderr,"usage: %s trusted_synthetic.h264 decoded.yuv first.argb1555\n",argv[0]);return 2;}
    in=fopen(argv[1],"rb");yuv=fopen(argv[2],"wb");rgb=fopen(argv[3],"wb");
    if(!in||!yuv||!rgb){perror("open"); return 2;}
    if(fseek(in,0,SEEK_END)||(bytes=ftell(in))<=0||bytes>8*1024*1024||fseek(in,0,SEEK_SET))return 3;
    buf=malloc((size_t)bytes+64);if(!buf)return 3;
    if(fread(buf,1,(size_t)bytes,in)!=(size_t)bytes)return 3;
    fclose(in);memset(buf+bytes,0,64);
    if(h264bsdInit(&dec,1)!=0)return 4;
    while(pos<(u32)bytes){
        u32 status;
        t=sec(); status=h264bsdDecode(&dec,buf+pos,(u32)bytes-pos,next_id,&used);decode+=sec()-t;
        if(used>(u32)bytes-pos){fail=1;break;}
        if(!used){if(++stall>4){fail=1;break;}}else stall=0;
        pos+=used;
        if(status==H264BSD_HDRS_RDY){
            if(h264bsdPicWidth(&dec)*16u!=W || h264bsdPicHeight(&dec)*16u!=H || h264bsdProfile(&dec)!=66 || h264bsdVideoRange(&dec)){fail=1;break;}
        }else if(status==H264BSD_PIC_RDY){
            next_id++;
            if(drain(&dec,yuv,rgb)){fail=1;break;}
        }else if(status!=H264BSD_RDY){fail=1;break;}
    }
    if(!fail){h264bsdFlushBuffer(&dec);if(drain(&dec,yuv,rgb))fail=1;}
    h264bsdShutdown(&dec);free(buf);
    if(fclose(yuv)||fclose(rgb))fail=1;
    if(fail||!frames){fprintf(stderr,"decode stopped: pos=%u bytes=%ld frames=%u\n",pos,bytes,frames);return 5;}
    printf("h264bsd host-only: %u frames, decode %.3f ms/frame, conversion %.3f ms/frame\n",frames,1000*decode/frames,1000*conversion/frames);
    return 0;
}
