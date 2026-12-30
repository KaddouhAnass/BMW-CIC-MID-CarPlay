#ifndef MID_STREAM_H
#define MID_STREAM_H
#include <stddef.h>
#include <stdint.h>

/* Project-local synthetic framing only: four-byte big-endian byte count,
 * then that many opaque bytes. NOT a USB, iAP2 or CarPlay wire format.
 * No I/O, allocation, decoder, threads, or authentication. One owner.
 * Object, scratch and input must be disjoint; consumer must not reenter
 * or retain the borrowed payload. Reset downstream state separately.
 */
#define MID_STREAM_MAX_PAYLOAD ((size_t)262144)
#define MID_STREAM_MAX_CHUNK ((size_t)65536)
enum mid_stream_result {
    MID_STREAM_OK = 0, MID_STREAM_STALE = 1,
    MID_STREAM_STATE = -1, MID_STREAM_LENGTH = -2,
    MID_STREAM_CONSUMER = -3, MID_STREAM_TRUNCATED = -4,
    MID_STREAM_ARGUMENT = -5
};
typedef int (*mid_stream_consumer)(void *context, const uint8_t *payload,
                                  size_t bytes);
struct mid_stream {
    uint8_t *scratch;
    size_t capacity, have, expected, header_have;
    uint8_t header[4];
    uint32_t epoch;
    int active, failed;
    mid_stream_consumer consume;
    void *context;
};
int mid_stream_init(struct mid_stream *, uint8_t *, size_t,
                    mid_stream_consumer, void *);
int mid_stream_begin(struct mid_stream *, uint32_t epoch);
int mid_stream_feed(struct mid_stream *, uint32_t epoch,
                    const uint8_t *, size_t);
int mid_stream_end(struct mid_stream *, uint32_t epoch);
#endif
