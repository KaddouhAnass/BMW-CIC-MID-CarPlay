#ifndef MID_FRAME_FAST_H
#define MID_FRAME_FAST_H
#include "mid_frame.h"

/* Experimental alternate kernel, with the same contract as the R01
 * reference. Bit-for-bit equality is tested, but target speed is unknown. */
int mid_yuv420_to_argb1555_fast(struct mid_plane y, struct mid_plane u,
                               struct mid_plane v, uint8_t *dst,
                               size_t dst_len, size_t dst_pitch,
                               unsigned width, unsigned height,
                               enum mid_matrix matrix);
#endif
