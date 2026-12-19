#include "mid_presenter.h"

struct sink_context { struct mid_presenter *p; int reason; };

static int valid(const struct mid_surface_ops *o)
{
    return o && o->begin && o->write && o->commit && o->abort;
}

int mid_presenter_init(struct mid_presenter *p,const struct mid_surface_ops *ops,void *ctx)
{
    if (!p || !valid(ops)) return MID_PRESENT_INVALID;
    p->ops=*ops; p->context=ctx; p->busy=0; p->blocked=0;
    return MID_PRESENT_OK;
}

static int cancelled(struct mid_presenter *p)
{
    return p->ops.cancelled && p->ops.cancelled(p->context);
}

static int deliver(void *opaque,unsigned first,unsigned rows,const uint8_t *data,size_t pitch)
{
    struct sink_context *s=opaque;
    if (cancelled(s->p)) { s->reason=MID_PRESENT_CANCELLED; return -1; }
    if (s->p->ops.write(s->p->context,first,rows,data,pitch)) {
        s->reason=MID_PRESENT_WRITE_FAILED; return -1;
    }
    return 0;
}

int mid_present_frame(struct mid_presenter *p,struct mid_plane y,
    struct mid_plane u,struct mid_plane v,unsigned width,unsigned height,
    enum mid_matrix matrix,unsigned band_rows,uint8_t *scratch,size_t scratch_len)
{
    int result;
    struct sink_context s={p,MID_PRESENT_INVALID};
    if (!p || !valid(&p->ops)) return MID_PRESENT_INVALID;
    if (p->blocked) return MID_PRESENT_RECOVERY_REQUIRED;
    if (p->busy) return MID_PRESENT_BUSY;
    if (mid_validate_bands(y,u,v,width,height,matrix,band_rows,scratch,scratch_len))
        return MID_PRESENT_INVALID;
    p->busy=1;
    if (cancelled(p)) {result=MID_PRESENT_CANCELLED;goto done;}
    if (p->ops.begin(p->context,width,height)) {result=MID_PRESENT_BEGIN_FAILED;goto done;}
    result=mid_render_bands(y,u,v,width,height,matrix,band_rows,scratch,scratch_len,deliver,&s);
    if (result!=MID_BAND_OK) {result=s.reason;goto discard;}
    if (cancelled(p)) {result=MID_PRESENT_CANCELLED;goto discard;}
    if (p->ops.commit(p->context)) {result=MID_PRESENT_COMMIT_FAILED;goto discard;}
    result=MID_PRESENT_OK;
    goto done;
discard:
    if (p->ops.abort(p->context)) {
        p->blocked=1;
        result=MID_PRESENT_RECOVERY_REQUIRED;
    }
done:
    p->busy=0;
    return result;
}
