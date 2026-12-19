#include "mid_frame.h"

/* Check the entire accessed footprint, including padded strides. */
static int fits(size_t len, size_t pitch, size_t cols, size_t rows)
{
    if (!rows || !cols || pitch < cols || len < cols) return 0;
    return rows == 1 || (rows - 1) <= (len - cols) / pitch;
}

static unsigned quant5(int v)
{
    /* v is Q8 intensity. Clip before dividing to avoid signed shifts. */
    if (v <= 0) return 0;
    if (v >= 255*256) return 31;
    return ((unsigned)(v + 128) >> 11);
}

static void pixel(uint8_t *dst, unsigned y, int r, int g, int b)
{
    int l = 298*((int)y - 16);
    unsigned p = 0x8000u | (quant5(l+r) << 10) |
                 (quant5(l+g) << 5) | quant5(l+b);
    dst[0]=(uint8_t)p; dst[1]=(uint8_t)(p>>8);
}

int mid_yuv420_to_argb1555(struct mid_plane y, struct mid_plane u,
                         struct mid_plane v, uint8_t *dst, size_t dst_len,
                         size_t dst_pitch, unsigned width, unsigned height,
                         enum mid_matrix matrix)
{
    size_t row, col, w=width, h=height;
    int rv, gu, gv, bu;
    if (!y.data || !u.data || !v.data || !dst || !w || !h ||
        (w&1) || (h&1) || w > SIZE_MAX/2 ||
        (matrix!=MID_BT601 && matrix!=MID_BT709)) return -1;
    if (!fits(y.len,y.pitch,w,h) ||
        !fits(u.len,u.pitch,w/2,h/2) ||
        !fits(v.len,v.pitch,w/2,h/2) ||
        !fits(dst_len,dst_pitch,w*2,h)) return -1;
    if (matrix==MID_BT601) {rv=409; gu=100; gv=208; bu=516;}
    else {rv=459; gu=55; gv=136; bu=541;}
    for(row=0;row<h;row+=2) {
        const uint8_t *y0=y.data+row*y.pitch, *y1=y0+y.pitch;
        const uint8_t *up=u.data+row/2*u.pitch, *vp=v.data+row/2*v.pitch;
        uint8_t *d0=dst+row*dst_pitch, *d1=d0+dst_pitch;
        for(col=0;col<w;col+=2) {
            int U=(int)up[col/2]-128, V=(int)vp[col/2]-128;
            int rr=rv*V, gg=-gu*U-gv*V, bb=bu*U;
            pixel(d0+2*col,y0[col],rr,gg,bb);
            pixel(d0+2*col+2,y0[col+1],rr,gg,bb);
            pixel(d1+2*col,y1[col],rr,gg,bb);
            pixel(d1+2*col+2,y1[col+1],rr,gg,bb);
        }
    }
    return 0;
}
