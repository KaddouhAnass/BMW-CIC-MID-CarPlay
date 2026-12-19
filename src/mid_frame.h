#ifndef MID_FRAME_H
#define MID_FRAME_H
#include <stddef.h>
#include <stdint.h>

/* Offline framebuffer-format prototype. Does not attach to a real display.
 * Input: planar, limited-range 8-bit YUV420P; even width/height.
 * Output: byte-packed little-endian ARGB1555, opaque alpha.
 * Buffers must not overlap; pitches measured in bytes. */
enum mid_matrix { MID_BT601 = 0, MID_BT709 = 1 };
struct mid_plane {
    const uint8_t *data;
    size_t len;
    size_t pitch;
};
int mid_yuv420_to_argb1555(struct mid_plane y, struct mid_plane u,
                         struct mid_plane v, uint8_t *dst, size_t dst_len,
                         size_t dst_pitch, unsigned width, unsigned height,
                         enum mid_matrix matrix);
#endif
