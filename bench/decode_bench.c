/* OFFLINE ONLY — pinned decoder, trusted generated fixture, no hardware I/O.
 * The benchmark never writes decoded video to disk. It hashes frame bytes
 * OUTSIDE timed decode/conversion sections. Hashes are comparison checks,
 * not security authentication. */
#define _POSIX_C_SOURCE 200112L
#if defined(__QNXNTO__) && !defined(_QNX_SOURCE)
#define _QNX_SOURCE 1 /* legacy QNX time.h exposes CLOCK_MONOTONIC via this */
#endif
#include "../src/mid_frame_fast.h"
#include "h264bsd_decoder.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define W 800u
#define H 480u
#define N (W*H)
#define EXPECTED_FRAMES 90u
#define MAX_INPUT (8u*1024u*1024u)
typedef int (*kernel)(struct mid_plane,struct mid_plane,struct mid_plane,
                      uint8_t*,size_t,size_t,unsigned,unsigned,enum mid_matrix);
struct results {
    uint32_t yh,rh;
    unsigned frames;
    double decode,convert,hash,drain;
    kernel convert_fn;
};
static uint8_t packed[N*2];
static double now(void){
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)){perror("clock_gettime");exit(2);}
    return (double)t.tv_sec+(double)t.tv_nsec*1e-9;
}
static uint32_t hash_bytes(uint32_t hash,const uint8_t *p,size_t len){
    size_t i;
    for(i=0;i<len;i++)hash=(hash^p[i])*16777619u;
    return hash;
}
static int drain(storage_t *dec,struct results *r){
    u32 id,idr,errors;u8 *p;
    for(;;){
        double t=now();
        p=h264bsdNextOutputPicture(dec,&id,&idr,&errors);
        r->drain+=now()-t;
        if(!p)return 0;
        if(errors || h264bsdPicWidth(dec)*16u!=W ||
           h264bsdPicHeight(dec)*16u!=H || r->frames>=EXPECTED_FRAMES)return -1;
        {
            struct mid_plane y={p,N,W},u={p+N,N/4,W/2},v={p+N+N/4,N/4,W/2};
            t=now();
            if(r->convert_fn(y,u,v,packed,sizeof packed,W*2,W,H,MID_BT601))return -1;
            r->convert+=now()-t;
        }
        t=now();
        r->yh=hash_bytes(r->yh,p,N*3/2);
        r->rh=hash_bytes(r->rh,packed,sizeof packed);
        r->hash+=now()-t;
        r->frames++;
    }
}
int main(int argc,char **argv){
    FILE *input=NULL;
    long bytes=0;u8 *buf=NULL;
    u32 pos=0,used=0,next_id=0,status;
    unsigned stall=0;
    int ret=1,init=0;
    storage_t dec;
    struct results r={2166136261u,2166136261u,0,0,0,0,0,mid_yuv420_to_argb1555};
    const char *name="reference";
    double start,finish,t;
    if(argc<2||argc>3){
        fprintf(stderr,"usage: %s generated_fixture.h264 [reference|candidate]\n",argv[0]);return 2;
    }
    if(argc==3){
        if(!strcmp(argv[2],"candidate")){r.convert_fn=mid_yuv420_to_argb1555_fast;name="candidate";}
        else if(strcmp(argv[2],"reference"))return 2;
    }
    input=fopen(argv[1],"rb");
    if(!input){perror("input");goto cleanup;}
    if(fseek(input,0,SEEK_END)||(bytes=ftell(input))<=0||
        bytes>(long)MAX_INPUT||fseek(input,0,SEEK_SET))goto cleanup;
    buf=malloc((size_t)bytes+64);
    if(!buf||fread(buf,1,(size_t)bytes,input)!=(size_t)bytes)goto cleanup;
    memset(buf+bytes,0,64);
    fclose(input);input=NULL;
    if(h264bsdInit(&dec,1))goto cleanup;
    init=1;
    start=now();
    while(pos<(u32)bytes){
        used=0;
        t=now();status=h264bsdDecode(&dec,buf+pos,(u32)bytes-pos,next_id,&used);
        r.decode+=now()-t;
        if(used>(u32)bytes-pos)goto cleanup;
        if(!used){if(++stall>4)goto cleanup;}else stall=0;
        pos+=used;
        if(status==H264BSD_HDRS_RDY){
            if(h264bsdPicWidth(&dec)*16u!=W||h264bsdPicHeight(&dec)*16u!=H||
               h264bsdProfile(&dec)!=66||h264bsdVideoRange(&dec))goto cleanup;
        }else if(status==H264BSD_PIC_RDY){
            next_id++;
            if(drain(&dec,&r))goto cleanup;
        }else if(status!=H264BSD_RDY)goto cleanup;
    }
    t=now();h264bsdFlushBuffer(&dec);r.decode+=now()-t;
    if(drain(&dec,&r)||r.frames!=EXPECTED_FRAMES)goto cleanup;
    finish=now();
    printf("kernel=%s frames=%u compressed_bytes=%ld output_buffer_bytes=%lu\n",
           name,r.frames,bytes,(unsigned long)sizeof packed);
#if defined(__QNXNTO__) && (defined(__sh__) || defined(__SH4__))
    puts("build_arch=QNX/SH (hardware not independently attested)");
#elif defined(__x86_64__)
    puts("build_arch=x86-64 host");
#else
    puts("build_arch=other CPU/OS");
#endif
    printf("decode_ms_per_frame=%.3f drain_ms_per_frame=%.3f convert_ms_per_frame=%.3f hash_ms_per_frame=%.3f wall_ms_per_frame=%.3f\n",
      1000*r.decode/r.frames,1000*r.drain/r.frames,1000*r.convert/r.frames,
      1000*r.hash/r.frames,1000*(finish-start)/r.frames);
    printf("yuv_fnv1a32=%08lx argb1555_fnv1a32=%08lx\n",
           (unsigned long)r.yh,(unsigned long)r.rh);
    puts("PASS: expected synthetic frame count; no display operations");
    ret=0;
cleanup:
    if(init)h264bsdShutdown(&dec);
    if(input)fclose(input);
    free(buf);
    if(ret)fprintf(stderr,"benchmark stopped at bytes=%u/%ld frames=%u\n",(unsigned)pos,bytes,r.frames);
    return ret;
}
