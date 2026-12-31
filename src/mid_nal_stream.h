#ifndef MID_NAL_STREAM_H
#define MID_NAL_STREAM_H
#include "mid_stream.h"

/* Restricted project-local synthetic records: exactly one complete raw H.264
 * NAL (without Annex B start code) per length-prefixed record. Not a parser
 * for arbitrary live/hostile data or an Apple protocol implementation.
 * Single serialized owner; no callback reentry or retained pointers.
 * Caller resets decoder separately for every new session. */
#define MID_NAL_PADDING ((size_t)64)
typedef int (*mid_nal_consumer)(void *, uint8_t *mutable_nal, size_t bytes);
struct mid_nal_stream {
    struct mid_stream receiver;
    uint8_t *work;
    size_t work_bytes;
    size_t records, payload_bytes, max_payload;
    mid_nal_consumer consume;
    void *context;
};
int mid_nal_init(struct mid_nal_stream *, uint8_t *receive, size_t capacity,
                 uint8_t *work, size_t work_bytes, mid_nal_consumer, void *);
int mid_nal_begin(struct mid_nal_stream *, uint32_t epoch);
int mid_nal_feed(struct mid_nal_stream *, uint32_t epoch, const uint8_t *, size_t);
int mid_nal_end(struct mid_nal_stream *, uint32_t epoch);
#endif
