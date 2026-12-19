#include "io.h"
#include <stdint.h>
/* Linux/QEMU test syscall, NOT QNX. Only stdout of the research process. */
extern long r02e_linux_write(int fd, const void *data, size_t len);
int r02e_write(const void *p, size_t n)
{
    const uint8_t *b=p;
    while(n) {
        long k=r02e_linux_write(1,b,n);
        if(k==-4) continue; /* Linux EINTR */
        if(k<=0 || (size_t)k>n) return -1;
        b+=k; n-=(size_t)k;
    }
    return 0;
}
/* No cross-glibc dependency, no SH4A instructions. */
void *memcpy(void *dst,const void *src,size_t n)
{
    uint8_t *d=dst; const uint8_t *s=src;
    size_t i; for(i=0;i<n;i++)d[i]=s[i]; return dst;
}
void *memset(void *dst,int value,size_t n)
{
    uint8_t *d=dst;size_t i;
    for(i=0;i<n;i++)d[i]=(uint8_t)value;
    return dst;
}
void *memmove(void *dst,const void *src,size_t n)
{
    uint8_t *d=dst;const uint8_t *s=src;
    size_t i;
    if((uintptr_t)d<(uintptr_t)s){for(i=0;i<n;i++)d[i]=s[i];}
    else {while(n){n--;d[n]=s[n];}}
    return dst;
}
