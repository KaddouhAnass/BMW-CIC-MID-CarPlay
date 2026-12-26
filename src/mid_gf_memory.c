#include "mid_gf_memory.h"
#include <string.h>

#define OK MID_GF_GUARD_OK
#define INVALID MID_GF_GUARD_INVALID
#define WRONG MID_GF_GUARD_WRONG_PHASE
#define BLOCK MID_GF_GUARD_RECOVERY_REQUIRED

/* Integer interval check before any pointer arithmetic. An actual allocation
 * must exist and be owned by the trusted caller; integer validation cannot
 * prove that. Reject ranges whose exclusive end cannot be represented. */
static int interval(const void *base,size_t len,uintptr_t *start,uintptr_t *end)
{
    uintptr_t s;
    if (!base || !len) return 0;
    s=(uintptr_t)base;
    if (len>(uintptr_t)-1-s) return 0;
    *start=s; *end=s+(uintptr_t)len;
    return 1;
}

int mid_mem_validate(const struct mid_mem_desc *d,struct mid_mem_layout *out)
{
    struct mid_mem_layout x;
    uintptr_t start,end;
    if (!d || !out || d->source!=MID_MEM_VERIFIED_EXTENT || !d->generation
        || !d->key.device || !d->key.display || !d->key.token
        || !d->key.width || !d->key.height || d->key.width>800u
        || d->key.height>480u || (d->key.width&1u) || (d->key.height&1u)
        || d->key.format!=MID_GF_ARGB1555_LE || d->writable>1u
        || !interval(d->base,d->map_bytes,&start,&end)
        || d->pixel_offset>=d->map_bytes || ((start+(uintptr_t)d->pixel_offset)&1u))
        return INVALID;
    x.row_bytes=(size_t)d->key.width*2u;
    if (d->pitch<x.row_bytes || (d->pitch&1u)
        || d->pitch>(size_t)-1/d->key.height) return INVALID;
    x.full_extent=d->pitch*d->key.height;
    x.active_extent=x.full_extent-d->pitch+x.row_bytes;
    if (x.full_extent>d->map_bytes-d->pixel_offset) return INVALID;
    *out=x;
    return OK;
}

int mid_mem_validate_pair(const struct mid_mem_desc *front,const struct mid_mem_desc *stage)
{
    struct mid_mem_layout a,b;
    uintptr_t a0,a1,b0,b1;
    if (mid_mem_validate(front,&a) || mid_mem_validate(stage,&b) || stage->writable!=1u
        || front->key.device!=stage->key.device || front->key.display!=stage->key.display
        || front->key.token==stage->key.token || front->key.width!=stage->key.width
        || front->key.height!=stage->key.height || front->key.format!=stage->key.format
        || !interval(front->base,front->map_bytes,&a0,&a1)
        || !interval(stage->base,stage->map_bytes,&b0,&b1)
        || (a0<b1 && b0<a1)) return INVALID;
    return OK;
}

static int block(struct mid_mem_guard *g)
{
    g->phase=MID_MEM_BLOCKED;
    return BLOCK;
}
static int access(struct mid_mem_guard *g,uint32_t gen)
{
    if (!g) return INVALID;
    if (g->phase==MID_MEM_BLOCKED) return BLOCK;
    if (g->phase==MID_MEM_NEW || g->phase==MID_MEM_RETIRED) return WRONG;
    if (!gen || gen!=g->staging.generation) return block(g);
    return OK;
}

int mid_mem_init(struct mid_mem_guard *g,const struct mid_mem_desc *front,
                   const struct mid_mem_desc *stage)
{
    struct mid_mem_layout l;
    if (!g) return INVALID;
    if (g->phase==MID_MEM_BLOCKED) return BLOCK;
    if (g->phase!=MID_MEM_NEW) return WRONG;
    if (mid_mem_validate_pair(front,stage) || mid_mem_validate(stage,&l)) return INVALID;
    g->staging=*stage;g->layout=l;g->context=0;g->next_row=0;
    g->phase=MID_MEM_UNBOUND;return OK;
}

int mid_mem_bind_report(struct mid_mem_guard *g,uint32_t gen,uint32_t ctx,
                        int status,unsigned verified)
{
    int rc=access(g,gen);
    if (rc) return rc;
    if (g->phase!=MID_MEM_UNBOUND || !ctx || status || verified!=1u) return block(g);
    g->context=ctx;g->phase=MID_MEM_BOUND;return OK;
}

int mid_mem_begin(struct mid_mem_guard *g,uint32_t gen,unsigned owned)
{
    int rc=access(g,gen);
    if (rc) return rc;
    if (g->phase!=MID_MEM_BOUND) return WRONG;
    if (owned!=1u) return block(g);
    g->next_row=0;g->phase=MID_MEM_WRITING;return OK;
}

int mid_mem_write_rows(struct mid_mem_guard *g,uint32_t gen,unsigned first,unsigned rows,
                       const uint8_t *src,size_t sp,size_t len)
{
    uintptr_t a0,a1,b0,b1;
    size_t need,row;
    unsigned i;
    int rc=access(g,gen);
    if (rc) return rc;
    if (g->phase!=MID_MEM_WRITING) return WRONG;
    row=g->layout.row_bytes;
    if (!rows || first!=g->next_row || first>=g->staging.key.height
        || rows>g->staging.key.height-first || sp<row
        || (rows>1u && sp>((size_t)-1-row)/(rows-1u))) return INVALID;
    need=(rows-1u)*sp+row;
    if (len<need || !interval(src,len,&a0,&a1)
        || !interval(g->staging.base,g->staging.map_bytes,&b0,&b1)
        || (a0<b1 && b0<a1)) return INVALID;
    for (i=0;i<rows;++i) {
        size_t at=g->staging.pixel_offset+(size_t)(first+i)*g->staging.pitch;
        memcpy(g->staging.base+at,src+(size_t)i*sp,row);
    }
    g->next_row+=rows;return OK;
}

int mid_mem_seal_report(struct mid_mem_guard *g,uint32_t gen,int status,unsigned verified)
{
    int rc=access(g,gen);
    if (rc) return rc;
    if (g->phase!=MID_MEM_WRITING || g->next_row!=g->staging.key.height
        || status || verified!=1u) return block(g);
    g->phase=MID_MEM_SEALED;return OK;
}

int mid_mem_unbind_report(struct mid_mem_guard *g,uint32_t gen,uint32_t ctx,
                          int status,unsigned cleared)
{
    int rc=access(g,gen);
    if (rc) return rc;
    if ((g->phase!=MID_MEM_BOUND && g->phase!=MID_MEM_SEALED)
        || !ctx || ctx!=g->context || status || cleared!=1u) return block(g);
    g->context=0;g->next_row=0;g->phase=MID_MEM_UNBOUND;return OK;
}

int mid_mem_authorize_release(struct mid_mem_guard *g,uint32_t gen,unsigned not_used)
{
    int rc=access(g,gen);
    if (rc) return rc;
    if (g->phase!=MID_MEM_UNBOUND || g->context) return WRONG;
    if (not_used!=1u) return block(g);
    g->phase=MID_MEM_RELEASE_AUTHORIZED;return OK;
}

int mid_mem_release_report(struct mid_mem_guard *g,uint32_t gen,unsigned released)
{
    int rc=access(g,gen);
    if (rc) return rc;
    if (g->phase!=MID_MEM_RELEASE_AUTHORIZED || released!=1u) return block(g);
    memset(&g->staging,0,sizeof(g->staging));
    memset(&g->layout,0,sizeof(g->layout));
    g->context=0;g->next_row=0;g->phase=MID_MEM_RETIRED;return OK;
}

int mid_mem_invalidate(struct mid_mem_guard *g)
{
    if (!g) return INVALID;
    if (g->phase==MID_MEM_NEW || g->phase==MID_MEM_RETIRED) return WRONG;
    return block(g);
}
