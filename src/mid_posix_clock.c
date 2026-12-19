#define _POSIX_C_SOURCE 200112L
#if defined(__QNXNTO__) && !defined(_QNX_SOURCE)
#define _QNX_SOURCE 1
#endif
#include "mid_posix_clock.h"
#include <errno.h>
#define NS_PER_S UINT64_C(1000000000)
#define NS_PER_MS UINT64_C(1000000)
int mid_timespec_ns(const struct timespec *t,uint64_t *out)
{
    uint64_t s,n;
    if(!t||!out||t->tv_nsec<0||t->tv_nsec>=1000000000L)return -1;
    s=(uint64_t)t->tv_sec; /* negative signed input becomes huge and fails */
    n=(uint64_t)t->tv_nsec;
    if(s>(UINT64_MAX-n)/NS_PER_S)return -1;
    *out=s*NS_PER_S+n;return 0;
}
int mid_posix_now_ns(uint64_t *out)
{
    struct timespec t;
    if(!out||clock_gettime(CLOCK_MONOTONIC,&t))return -1;
    return mid_timespec_ns(&t,out);
}
int mid_posix_clock_ms(void *ctx,uint64_t *out)
{
    uint64_t n;(void)ctx;
    if(!out||mid_posix_now_ns(&n))return -1;
    *out=n/NS_PER_MS;return 0;
}
int mid_posix_wait_until_ms(uint64_t target,uint64_t max_wait)
{
    uint64_t now,last,delta;
    unsigned i;
    if(max_wait>1000u||mid_posix_clock_ms(0,&now))return -1;
    last=now;
    if(target>now && target-now>max_wait)return -1;
    for(i=0;i<64;i++){
        struct timespec t;
        if(now>=target)return 0;
        delta=target-now;
        t.tv_sec=(time_t)(delta/1000u);
        t.tv_nsec=(long)((delta%1000u)*NS_PER_MS);
        if(nanosleep(&t,0)&&errno!=EINTR)return -1;
        if(mid_posix_clock_ms(0,&now)||now<last)return -1;
        last=now;
    }
    return -1;
}
