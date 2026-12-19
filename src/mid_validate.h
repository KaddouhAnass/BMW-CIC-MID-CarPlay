#ifndef MID_VALIDATE_H
#define MID_VALIDATE_H
#include "mid_frame.h"

/* Internal shared read-only validation. No memory reads through plane data. */
int mid_validate_planes(const struct mid_plane *y, const struct mid_plane *u,
                        const struct mid_plane *v, size_t width, size_t height,
                        enum mid_matrix matrix);
int mid_validate_output(const uint8_t *dst, size_t len, size_t pitch,
                        size_t width, size_t height);
#endif
