#include "../src/mid_bounds.h"
#include <assert.h>
#include <stdio.h>
static int ref(uint32_t n,uint32_t p,uint32_t c,uint32_t r){
    if(!r||!c||p<c||n<c)return 0;
    return r==1||(r-1)<=(n-c)/p;
}
static uint32_t seed=0x843dabe0u;
static uint32_t next(void){seed=1664525u*seed+1013904223u;return seed;}
int main(void){
    const uint32_t a[]={0,1,2,3,4,65535,65536,65537,0x7fffffffu,0x80000000u,0xfffffffeu,0xffffffffu};
    unsigned i,j,k,l;
    for(i=0;i<sizeof a/sizeof a[0];i++)for(j=0;j<sizeof a/sizeof a[0];j++)
    for(k=0;k<sizeof a/sizeof a[0];k++)for(l=0;l<sizeof a/sizeof a[0];l++)
        assert(mid_buffer_fits32(a[i],a[j],a[k],a[l])==ref(a[i],a[j],a[k],a[l]));
    for(i=0;i<100000;i++){
        uint32_t n=next(),p=next(),c=next(),r=next();
        assert(mid_buffer_fits32(n,p,c,r)==ref(n,p,c,r));
    }
    assert(mid_buffer_fits32(48,8,8,6));
    assert(!mid_buffer_fits32(47,8,8,6));
    puts("PASS: 20,736 boundary combinations + 100,000 deterministic 32-bit bounds comparisons");
    return 0;
}
