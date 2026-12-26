#include "mid_mock_gf.h"
#include <limits.h>
#include <stdint.h>
#include <string.h>

static int extent(const struct mid_mock_surface *s, size_t *n)
{
    size_t w = s->width, h = s->height;
    if (!s->pixels || !w || !h || (w & 1) || (h & 1) ||
        w > SIZE_MAX / 2 || s->format != MID_MOCK_ARGB1555_LE ||
        s->pitch < 2*w || s->pitch > SIZE_MAX/h)
        return -1;
    *n = s->pitch*h;
    if (*n > s->capacity || (uintptr_t)s->pixels > UINTPTR_MAX-*n)
        return -1;
    return 0;
}
static int overlaps(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    if (x>UINTPTR_MAX-an || y>UINTPTR_MAX-bn) return 1;
    return x<y+bn && y<x+an;
}
static int compatible(const struct mid_mock_surface *a,
                      const struct mid_mock_surface *b)
{
    size_t an,bn;
    return !extent(a,&an) && !extent(b,&bn) &&
        a->width==b->width && a->height==b->height &&
        !overlaps(a->pixels,an,b->pixels,bn);
}
static void count(unsigned *n)
{
    if (*n != UINT_MAX) ++*n;
}
int mid_mock_gf_init(struct mid_mock_gf *m, const struct mid_mock_surface *a,
                      const struct mid_mock_surface *b)
{
    if (!m || !a || !b || !compatible(a,b)) return -1;
    memset(m,0,sizeof *m);
    m->front=*a; m->staging=*b; m->initialized=1;
    return 0;
}
static int begin(void *opaque,unsigned w,unsigned h)
{
    struct mid_mock_gf *m=opaque;
    if (!m || !m->initialized || m->owned || m->blocked ||
        w!=m->front.width || h!=m->front.height ||
        !compatible(&m->front,&m->staging) || (m->faults&MID_MOCK_FAIL_BEGIN))
        return -1;
    m->next_row=0; m->owned=1; return 0;
}
static int write_rows(void *opaque,unsigned first,unsigned rows,
                      const uint8_t *src,size_t pitch)
{
    struct mid_mock_gf *m=opaque;
    size_t an,bn,srcn;
    unsigned i;
    if (!m || !m->owned || m->blocked || !src ||
        first!=m->next_row || first>m->staging.height ||
        !rows || rows>m->staging.height-first ||
        extent(&m->front,&an) || extent(&m->staging,&bn) ||
        pitch!=(size_t)m->staging.width*2 || pitch>SIZE_MAX/rows)
        return -1;
    srcn=pitch*rows;
    if (overlaps(src,srcn,m->front.pixels,an) ||
        overlaps(src,srcn,m->staging.pixels,bn) ||
        ((m->faults&MID_MOCK_FAIL_WRITE) && first==m->fail_write_at))
        return -1;
    /* Copy only active row bytes. Pitch may differ between both surfaces.
       Neither existing padding nor the visible surface is ever written. */
    for (i=0;i<rows;++i)
        memcpy(m->staging.pixels+(size_t)(first+i)*m->staging.pitch,
               src+(size_t)i*pitch,pitch);
    m->next_row+=rows;
    return 0;
}
static int commit(void *opaque)
{
    struct mid_mock_gf *m=opaque;
    struct mid_mock_surface old;
    if (!m || !m->owned || m->blocked || m->next_row!=m->staging.height)
        return -1;
    /* These are simulated checkpoints, not vendor operations or proof
       that a real GF flip can provide atomic/error-free semantics. */
    count(&m->finish_checks);
    if (m->faults&MID_MOCK_FAIL_FINISH) return -1;
    count(&m->sync_checks);
    if (m->faults&MID_MOCK_FAIL_VSYNC) return -1;
    count(&m->publish_checks);
    if (m->faults&MID_MOCK_FAIL_PUBLISH) return -1;
    old=m->front; m->front=m->staging; m->staging=old;
    m->owned=0; count(&m->commits); return 0;
}
static int abort_frame(void *opaque)
{
    struct mid_mock_gf *m=opaque;
    if (!m || !m->owned || m->blocked) return -1;
    if (m->faults&MID_MOCK_FAIL_ABORT) {m->blocked=1;return -1;}
    m->owned=0; m->next_row=0; return 0;
}
static int cancelled(void *opaque)
{
    struct mid_mock_gf *m=opaque;
    return m && m->cancel_requested;
}
const struct mid_surface_ops mid_mock_gf_ops={
    begin,write_rows,commit,abort_frame,cancelled
};
