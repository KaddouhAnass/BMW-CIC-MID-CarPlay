/* Build/run only in an isolated licensed target lab, never in-car.
   Static artifact verification is not actual target execution. */
#define _POSIX_C_SOURCE 200112L
#ifndef _QNX_SOURCE
#define _QNX_SOURCE 1
#endif
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <time.h>
#ifndef __QNXNTO__
#error QNX Neutrino target required
#endif
#if !defined(__sh__) && !defined(__SH4__)
#error SuperH target required
#endif
typedef char ptr_must_be_32bit[(sizeof(void*)==4)?1:-1];
typedef char size_must_be_32bit[(sizeof(size_t)==4)?1:-1];
int main(void)
{
    uint16_t x=0x1234u;
    const uint8_t *p=(const uint8_t*)&x;
    struct timespec t;
    if(p[0]!=0x34 || p[1]!=0x12) return 2;
    if(clock_gettime(CLOCK_MONOTONIC,&t)) return 3;
    puts("PASS: QNX/SH 32-bit little endian and monotonic clock (runtime only)");
    return 0;
}
