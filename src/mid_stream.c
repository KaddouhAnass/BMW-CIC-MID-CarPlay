#include "mid_stream.h"
#include <string.h>

int mid_stream_init(struct mid_stream *s, uint8_t *scratch, size_t capacity,
                    mid_stream_consumer consume, void *context)
{
    if (!s || !scratch || !capacity || capacity > MID_STREAM_MAX_PAYLOAD ||
        !consume) return MID_STREAM_ARGUMENT;
    memset(s, 0, sizeof(*s));
    s->scratch = scratch;
    s->capacity = capacity;
    s->consume = consume;
    s->context = context;
    return MID_STREAM_OK;
}

int mid_stream_begin(struct mid_stream *s, uint32_t epoch)
{
    if (!s || !s->scratch || !epoch) return MID_STREAM_ARGUMENT;
    if (epoch <= s->epoch) return MID_STREAM_STALE;
    if (s->active) return MID_STREAM_STATE;
    s->epoch = epoch;
    s->active = 1;
    s->failed = 0;
    s->header_have = s->expected = s->have = 0;
    return MID_STREAM_OK;
}

static int fail(struct mid_stream *s, int why)
{
    s->failed = 1;
    return why;
}

int mid_stream_feed(struct mid_stream *s, uint32_t epoch,
                    const uint8_t *p, size_t bytes)
{
    if (!s || !s->scratch) return MID_STREAM_ARGUMENT;
    if (epoch != s->epoch || !epoch) return MID_STREAM_STALE;
    if (!s->active || s->failed) return MID_STREAM_STATE;
    if ((!p && bytes) || bytes > MID_STREAM_MAX_CHUNK)
        return fail(s, MID_STREAM_ARGUMENT);
    while (bytes) {
        size_t n;
        if (!s->expected) {
            uint32_t length;
            n = 4 - s->header_have;
            if (n > bytes) n = bytes;
            memcpy(s->header + s->header_have, p, n);
            s->header_have += n;
            p += n;
            bytes -= n;
            if (s->header_have != 4) continue;
            length = ((uint32_t)s->header[0] << 24) |
                     ((uint32_t)s->header[1] << 16) |
                     ((uint32_t)s->header[2] << 8) |
                     (uint32_t)s->header[3];
            if (!length || length > s->capacity)
                return fail(s, MID_STREAM_LENGTH);
            s->expected = (size_t)length;
            s->have = 0;
        }
        n = s->expected - s->have;
        if (n > bytes) n = bytes;
        if (n) {
            memcpy(s->scratch + s->have, p, n);
            s->have += n;
            p += n;
            bytes -= n;
        }
        if (s->have == s->expected) {
            if (s->consume(s->context, s->scratch, s->expected))
                return fail(s, MID_STREAM_CONSUMER);
            s->header_have = s->expected = s->have = 0;
        }
    }
    return MID_STREAM_OK;
}

int mid_stream_end(struct mid_stream *s, uint32_t epoch)
{
    int result;
    if (!s || !s->scratch) return MID_STREAM_ARGUMENT;
    if (epoch != s->epoch || !epoch) return MID_STREAM_STALE;
    if (!s->active) return MID_STREAM_STATE;
    result = s->failed ? MID_STREAM_STATE :
             s->header_have ? MID_STREAM_TRUNCATED : MID_STREAM_OK;
    s->active = 0;
    s->failed = result != MID_STREAM_OK;
    s->header_have = s->expected = s->have = 0;
    return result;
}
