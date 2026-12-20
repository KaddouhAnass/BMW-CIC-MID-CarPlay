#include "mid_digest_sink.h"
#define FNV_OFFSET UINT32_C(2166136261)
#define FNV_PRIME UINT32_C(16777619)
uint32_t mid_digest_update(uint32_t h,const uint8_t *p,size_t n)
{
    size_t i;
    for(i=0;i<n;i++)h=(h^p[i])*FNV_PRIME;
    return h;
}
int mid_digest_init(struct mid_digest_sink *m,unsigned width,unsigned height,uint8_t initial)
{
    size_t w=width,h=height,i,n;
    if(!m||!w||!h||(w&1)||(h&1)||w>SIZE_MAX/2||h>SIZE_MAX/(w*2))return -1;
    n=w*2*h;
    m->width=width;m->height=height;m->owned=0;m->next=0;m->commits=0;
    m->front_digest=FNV_OFFSET;m->pending_digest=FNV_OFFSET;
    for(i=0;i<n;i++)m->front_digest=(m->front_digest^initial)*FNV_PRIME;
    return 0;
}
static int begin(void *ctx,unsigned w,unsigned h)
{
    struct mid_digest_sink *m=ctx;
    if(!m||m->owned||w!=m->width||h!=m->height||!w||!h)return -1;
    m->owned=1;m->next=0;m->pending_digest=FNV_OFFSET;return 0;
}
static int write(void *ctx,unsigned first,unsigned rows,const uint8_t *p,size_t pitch)
{
    struct mid_digest_sink *m=ctx;
    if(!m||!p||!m->owned||first!=m->next||first>m->height||!rows||rows>m->height-first||!pitch||
       pitch!=(size_t)m->width*2u||rows>SIZE_MAX/pitch)return -1;
    m->pending_digest=mid_digest_update(m->pending_digest,p,pitch*rows);
    m->next+=rows;return 0;
}
static int commit(void *ctx)
{
    struct mid_digest_sink *m=ctx;
    if(!m||!m->owned||m->next!=m->height||m->commits==UINT32_MAX)return -1;
    m->front_digest=m->pending_digest;m->commits++;m->owned=0;return 0;
}
static int abort_frame(void *ctx)
{
    struct mid_digest_sink *m=ctx;
    if(!m||!m->owned)return -1;
    m->owned=0;m->next=0;m->pending_digest=FNV_OFFSET;return 0;
}
const struct mid_surface_ops mid_digest_ops={begin,write,commit,abort_frame,0};
