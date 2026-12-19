#define _POSIX_C_SOURCE 200112L
#include "../src/mid_posix_clock.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    struct timespec t;
    uint64_t ns,a,b;
    t.tv_sec=1;t.tv_nsec=234567890;
    assert(mid_timespec_ns(&t,&ns)==0&&ns==UINT64_C(1234567890));
    t.tv_nsec=-1;assert(mid_timespec_ns(&t,&ns)!=0);
    t.tv_nsec=1000000000L;assert(mid_timespec_ns(&t,&ns)!=0);
    t.tv_nsec=0;t.tv_sec=(time_t)-1;
    if((time_t)-1<(time_t)0)assert(mid_timespec_ns(&t,&ns)!=0);
    assert(mid_timespec_ns(0,&ns)!=0&&mid_timespec_ns(&t,0)!=0);
    assert(mid_posix_clock_ms(0,&a)==0);
    assert(mid_posix_wait_until_ms(a+2,100)==0);
    assert(mid_posix_clock_ms(0,&b)==0&&b>=a+2);
    assert(mid_posix_wait_until_ms(b+5000,100)!=0);
    assert(mid_posix_wait_until_ms(b,1001)!=0);
    puts("PASS: POSIX monotonic clock conversion, checked ranges, bounded real-clock wait");
    return 0;
}
