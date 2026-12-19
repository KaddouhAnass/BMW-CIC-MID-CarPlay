#include "mid_validate.h"
#include "mid_bounds.h"

int mid_validate_planes(const struct mid_plane *y, const struct mid_plane *u,
                        const struct mid_plane *v, size_t w, size_t h,
                        enum mid_matrix matrix)
{
    if (!w || !h || (w & 1u) || (h & 1u) || w > SIZE_MAX / 2)
        return -1;
    if (matrix != MID_BT601 && matrix != MID_BT709) return -1;
    if (!y || !u || !v) return -1;
    if (!y->data || !u->data || !v->data) return -1;
    if (!mid_buffer_fits(y->len, y->pitch, w, h)) return -1;
    if (!mid_buffer_fits(u->len, u->pitch, w/2, h/2)) return -1;
    if (!mid_buffer_fits(v->len, v->pitch, w/2, h/2)) return -1;
    return 0;
}

int mid_validate_output(const uint8_t *dst, size_t len, size_t pitch,
                        size_t w, size_t h)
{
    if (!dst || !w || !h || w > SIZE_MAX / 2) return -1;
    return mid_buffer_fits(len,pitch,w*2,h) ? 0 : -1;
}
