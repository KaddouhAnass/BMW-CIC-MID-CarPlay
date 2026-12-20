#include "mid_bands.h"
#include "mid_validate.h"
#ifdef MID_BAND_FAST
#include "mid_frame_fast.h"
#define BAND_CONVERTER mid_yuv420_to_argb1555_fast
#else
#define BAND_CONVERTER mid_yuv420_to_argb1555
#endif

int mid_validate_bands(struct mid_plane y, struct mid_plane u,
    struct mid_plane v, unsigned width, unsigned height,
    enum mid_matrix matrix, unsigned band_rows, const uint8_t *scratch,
    size_t scratch_len)
{
    size_t w=width,h=height,band=band_rows,pitch;
    if (mid_validate_planes(&y,&u,&v,w,h,matrix) ||
        !band || (band&1)) return MID_BAND_INVALID;
    pitch=2*w;
    if (band>h) band=h;
    if (mid_validate_output(scratch,scratch_len,pitch,w,band))
        return MID_BAND_INVALID;
    return MID_BAND_OK;
}

int mid_render_bands(struct mid_plane y, struct mid_plane u,
    struct mid_plane v, unsigned width, unsigned height,
    enum mid_matrix matrix, unsigned band_rows, uint8_t *scratch,
    size_t scratch_len, mid_band_sink sink, void *context)
{
    size_t w=width,h=height,band=band_rows,row,pitch;
    if (!sink || mid_validate_bands(y,u,v,width,height,matrix,band_rows,scratch,scratch_len))
        return MID_BAND_INVALID;
    pitch=2*w;
    if (band>h) band=h;
    for(row=0;row<h;){
        size_t rows=h-row<band?h-row:band;
        size_t yo=row*y.pitch,uo=(row/2)*u.pitch,vo=(row/2)*v.pitch;
        struct mid_plane a={y.data+yo,y.len-yo,y.pitch};
        struct mid_plane b={u.data+uo,u.len-uo,u.pitch};
        struct mid_plane c={v.data+vo,v.len-vo,v.pitch};
        if (BAND_CONVERTER(a,b,c,scratch,scratch_len,pitch,
            width,(unsigned)rows,matrix)) return MID_BAND_INVALID;
        if (sink(context,(unsigned)row,(unsigned)rows,scratch,pitch))
            return MID_BAND_SINK_FAILED;
        row+=rows;
    }
    return MID_BAND_OK;
}
