#ifndef MID_STREAM_SESSION_H
#define MID_STREAM_SESSION_H
#include "mid_nal_stream.h"

/* Synthetic, serialized session lifecycle. No live transport or GF operation.
 * finish requires the caller's independently known complete end-of-video;
 * clean record framing alone is NOT that proof. Abort never flushes.
 * Callbacks must not reenter or retain borrowed NALs. Open/close failures
 * latch permanently: only external, confirmed quiescence permits a new
 * object. Successful close must prove decoder teardown and retired RAM
 * transactions. This is a caller contract, not hardware attestation. */
enum mid_session_phase {
    MID_SESSION_IDLE, MID_SESSION_ACTIVE, MID_SESSION_FAILED, MID_SESSION_BLOCKED
};
enum mid_session_result {
    MID_SESSION_OPEN_ERROR = -6, MID_SESSION_FLUSH_ERROR = -7,
    MID_SESSION_CLOSE_ERROR = -8, MID_SESSION_BLOCKED_ERROR = -9
};
typedef int (*mid_session_event)(void *, uint32_t epoch);
struct mid_stream_session {
    struct mid_nal_stream nal;
    enum mid_session_phase phase;
    uint32_t epoch;
    int last_end;
    mid_session_event open, flush, close;
    void *context;
};
int mid_session_init(struct mid_stream_session *, uint8_t *rx, size_t capacity,
                     uint8_t *work, size_t work_bytes,
                     mid_session_event open, mid_nal_consumer consume,
                     mid_session_event flush, mid_session_event close, void *);
int mid_session_begin(struct mid_stream_session *, uint32_t);
int mid_session_feed(struct mid_stream_session *, uint32_t, const uint8_t *, size_t);
int mid_session_finish(struct mid_stream_session *, uint32_t);
int mid_session_abort(struct mid_stream_session *, uint32_t);
#endif
