#ifndef MID_POSIX_CLOCK_H
#define MID_POSIX_CLOCK_H
#include <stdint.h>
#include <time.h>
/* Monotonic POSIX adapter. No device access. Checked conversions. */
int mid_timespec_ns(const struct timespec *,uint64_t *);
int mid_posix_now_ns(uint64_t *);
int mid_posix_clock_ms(void *,uint64_t *);
/* Bounded wait until the millisecond clock reaches target; no busy-loop. */
int mid_posix_wait_until_ms(uint64_t target_ms,uint64_t max_wait_ms);
#endif
