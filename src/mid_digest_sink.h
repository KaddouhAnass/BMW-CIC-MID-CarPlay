#ifndef MID_DIGEST_SINK_H
#define MID_DIGEST_SINK_H
#include "mid_presenter.h"

/* Synthetic, digest-only transactional sink. NO pixel surface is retained,
 * and no device is opened. It models ordering/commit/abort semantics but
 * cannot model actual frame-buffer memory, bus traffic, or display output. */
struct mid_digest_sink {
    unsigned width,height,owned,next,commits;
    uint32_t front_digest,pending_digest;
};
int mid_digest_init(struct mid_digest_sink *,unsigned,unsigned,uint8_t initial);
uint32_t mid_digest_update(uint32_t,const uint8_t *,size_t);
extern const struct mid_surface_ops mid_digest_ops;
#endif
