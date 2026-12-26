#ifndef MID_MOCK_GF_H
#define MID_MOCK_GF_H

#include "mid_presenter.h"

/*
 * Host RAM model only. No QNX header, GF handle, layer, device, driver,
 * framebuffer, ioctl, transport or native runtime. The format tag is
 * local to this mock; it is not a QNX gf_format_t value.
 *
 * The caller owns two disjoint, fully allocated buffers and must keep
 * their descriptors and storage unchanged until this mock is destroyed.
 * Calls are synchronous and single-owner. Never reinitialize a blocked
 * instance as a model of recovery of a real device.
 */
enum mid_mock_format { MID_MOCK_ARGB1555_LE = 1 };
struct mid_mock_surface {
    uint8_t *pixels;
    size_t capacity, pitch;
    unsigned width, height;
    enum mid_mock_format format;
};
enum mid_mock_fault {
    MID_MOCK_FAIL_BEGIN = 1u, MID_MOCK_FAIL_WRITE = 2u,
    MID_MOCK_FAIL_FINISH = 4u, MID_MOCK_FAIL_VSYNC = 8u,
    MID_MOCK_FAIL_PUBLISH = 16u, MID_MOCK_FAIL_ABORT = 32u
};
struct mid_mock_gf {
    struct mid_mock_surface front, staging;
    unsigned initialized, owned, blocked, next_row;
    unsigned faults, fail_write_at, cancel_requested;
    unsigned commits, finish_checks, sync_checks, publish_checks;
};

/* Validate both complete surface extents, format, row pitch and non-aliasing.
 * Does not allocate or initialize the supplied pixels. */
int mid_mock_gf_init(struct mid_mock_gf *, const struct mid_mock_surface *,
                     const struct mid_mock_surface *);
extern const struct mid_surface_ops mid_mock_gf_ops;

#endif
