/* Independent scalar BT.601 reference for synthetic fixture output.
 * Deliberately does not link the production frame-conversion code. */
#include <stdio.h>
#include <stdint.h>
#define W 800u
#define H 480u
#define N (W*H)
#ifndef R02_REFERENCE_FRAMES
#define R02_REFERENCE_FRAMES 30u
#endif
static uint8_t yuv[N*3/2], packed[N*2];
static unsigned q(int v)
{
    int rounded;
    if(v<=0)return 0;
    rounded=(v+128)/2048;
    return rounded>31?31u:(unsigned)rounded;
}
int main(void)
{
    size_t n;unsigned f=0,i,j;
    while((n=fread(yuv,1,sizeof yuv,stdin))!=0) {
        if(n!=sizeof yuv)return 2;
        for(i=0;i<H;i++)for(j=0;j<W;j++) {
            unsigned k=i*W+j,c=(i/2)*(W/2)+j/2;
            int y=298*((int)yuv[k]-16);
            int u=(int)yuv[N+c]-128,v=(int)yuv[N+N/4+c]-128;
            unsigned p=0x8000u | q(y+409*v)*1024u |
                  q(y-100*u-208*v)*32u | q(y+516*u);
            packed[2*k]=(uint8_t)p;packed[2*k+1]=(uint8_t)(p/256u);
        }
        if(fwrite(packed,1,sizeof packed,stdout)!=sizeof packed)return 3;
        f++;
    }
    return ferror(stdin)||fflush(stdout)||f!=R02_REFERENCE_FRAMES?4:0;
}
