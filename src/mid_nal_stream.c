#include "mid_nal_stream.h"
#include <string.h>

static int interval(const void *p, size_t bytes, uintptr_t *lo, uintptr_t *hi)
{
    if (!p || !bytes || bytes > UINTPTR_MAX - (uintptr_t)p) return 0;
    *lo = (uintptr_t)p; *hi = *lo + bytes;
    return 1;
}
static int disjoint(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t al, ah, bl, bh;
    return interval(a, an, &al, &ah) && interval(b, bn, &bl, &bh) &&
           (ah <= bl || bh <= al);
}

static int deliver(void *v, const uint8_t *p, size_t n)
{
    struct mid_nal_stream *s = v;
    unsigned kind;
    size_t i;
    unsigned zeros = 0;
    if (n < 2 || n > s->work_bytes - MID_NAL_PADDING ||
        (p[0] & 0x80) || s->records == SIZE_MAX ||
        n > SIZE_MAX - s->payload_bytes) return -1;
    kind = p[0] & 31u;
    /* Only the ordinary generated Baseline fixture record types. No
     * leading start code, reserved/extension types or concatenated NALs. */
    if (kind != 1 && kind != 5 && kind != 6 && kind != 7 &&
        kind != 8 && kind != 9) return -1;
    for (i = 1; i < n; ++i) {
        if (zeros == 2) {
            if (p[i] <= 2) return -1;
            if (p[i] == 3) {
                if (i + 1 == n || p[i+1] > 3) return -1;
                zeros = 0;
                continue;
            }
        }
        zeros = p[i] == 0 ? zeros + 1 : 0;
    }
    /* h264bsd may remove emulation prevention bytes in place and may
     * retry the same NAL address. Do not mutate or retain receiver bytes. */
    memcpy(s->work, p, n);
    memset(s->work + n, 0, MID_NAL_PADDING);
    if (s->consume(s->context, s->work, n)) return -1;
    ++s->records;
    s->payload_bytes += n;
    if (n > s->max_payload) s->max_payload = n;
    return 0;
}

int mid_nal_init(struct mid_nal_stream *s, uint8_t *receive, size_t capacity,
                 uint8_t *work, size_t work_bytes, mid_nal_consumer consume, void *ctx)
{
    if (!s || !consume || !capacity || capacity > MID_STREAM_MAX_PAYLOAD ||
        work_bytes < capacity + MID_NAL_PADDING ||
        !disjoint(s, sizeof(*s), receive, capacity) ||
        !disjoint(s, sizeof(*s), work, work_bytes) ||
        !disjoint(receive, capacity, work, work_bytes)) return MID_STREAM_ARGUMENT;
    memset(s, 0, sizeof(*s));
    s->work = work; s->work_bytes = work_bytes;
    s->consume = consume; s->context = ctx;
    return mid_stream_init(&s->receiver, receive, capacity, deliver, s);
}

int mid_nal_begin(struct mid_nal_stream *s, uint32_t epoch)
{
    int rc;
    if (!s) return MID_STREAM_ARGUMENT;
    rc = mid_stream_begin(&s->receiver, epoch);
    if (!rc) s->records = s->payload_bytes = s->max_payload = 0;
    return rc;
}
int mid_nal_feed(struct mid_nal_stream *s, uint32_t epoch, const uint8_t *p, size_t n)
{
    if (!s) return MID_STREAM_ARGUMENT;
    if (n && (!disjoint(p, n, s, sizeof(*s)) ||
              !disjoint(p, n, s->receiver.scratch, s->receiver.capacity) ||
              !disjoint(p, n, s->work, s->work_bytes)))
        return mid_stream_feed(&s->receiver, epoch, NULL, n);
    return mid_stream_feed(&s->receiver, epoch, p, n);
}
int mid_nal_end(struct mid_nal_stream *s, uint32_t epoch)
{
    return s ? mid_stream_end(&s->receiver, epoch) : MID_STREAM_ARGUMENT;
}
