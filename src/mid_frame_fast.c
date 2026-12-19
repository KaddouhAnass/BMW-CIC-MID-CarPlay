#include "mid_frame_fast.h"

/* An unsigned range check combines both clipping directions.
 * Input to quant5 is bounded by the coefficient arithmetic below.
 * For v in [-128,65407], (v+128)>>11 yields 0..31.
 * Outside that range, negative values become large unsigned integers
 * and positive ones exceed 65535. No signed shift or overflow. */
static inline unsigned quant5_fast(int v)
{
    uint32_t x = (uint32_t)(v + 128);
    return x < 65536u ? (unsigned)(x >> 11) : (v < 0 ? 0u : 31u);
}

static inline void write_pixel(uint8_t *d, int l, int r, int g, int b)
{
    unsigned p = 0x8000u | (quant5_fast(l+r)<<10) |
        (quant5_fast(l+g)<<5) | quant5_fast(l+b);
    d[0]=(uint8_t)p;
    d[1]=(uint8_t)(p>>8);
}

static int fits(size_t len, size_t pitch, size_t cols, size_t rows)
{
    if (!rows || !cols || pitch < cols || len < cols) return 0;
    return rows==1 || (rows-1)<=(len-cols)/pitch;
}

int mid_yuv420_to_argb1555_fast(struct mid_plane y, struct mid_plane u,
                               struct mid_plane v, uint8_t *dst,
                               size_t dst_len, size_t dst_pitch,
                               unsigned width, unsigned height,
                               enum mid_matrix matrix)
{
    size_t w=width,h=height,row,col;
    int rv,gu,gv,bu;
    int lum[256], red[256], green_u[256],green_v[256],blue[256];
    unsigned i;
    if (!y.data || !u.data || !v.data || !dst || !w || !h ||
        (w&1) || (h&1) || w>SIZE_MAX/2 ||
        (matrix!=MID_BT601 && matrix!=MID_BT709)) return -1;
    if (!fits(y.len,y.pitch,w,h) || !fits(u.len,u.pitch,w/2,h/2) ||
        !fits(v.len,v.pitch,w/2,h/2) || !fits(dst_len,dst_pitch,w*2,h))
        return -1;
    if (matrix==MID_BT601) {rv=409;gu=100;gv=208;bu=516;}
    else {rv=459;gu=55;gv=136;bu=541;}
    /* Small tables replace multiplications in the inner loop. Stack
     * use is ~5 KiB for 32-bit int; initialized per call, no shared state.
     * This is a benchmark candidate, not yet the default on any target. */
    for(i=0;i<256;i++){
        int c=(int)i-128;
        lum[i]=298*((int)i-16);
        red[i]=rv*c;
        green_u[i]=-gu*c;
        green_v[i]=-gv*c;
        blue[i]=bu*c;
    }
    for(row=0;row<h;row+=2){
        const uint8_t *y0=y.data+row*y.pitch,*y1=y0+y.pitch;
        const uint8_t *up=u.data+row/2*u.pitch,*vp=v.data+row/2*v.pitch;
        uint8_t *d0=dst+row*dst_pitch,*d1=d0+dst_pitch;
        for(col=0;col<w;col+=2){
            unsigned a=*up++,b=*vp++;
            int rr=red[b],gg=green_u[a]+green_v[b],bb=blue[a];
            write_pixel(d0+2*col,lum[y0[col]],rr,gg,bb);
            write_pixel(d0+2*col+2,lum[y0[col+1]],rr,gg,bb);
            write_pixel(d1+2*col,lum[y1[col]],rr,gg,bb);
            write_pixel(d1+2*col+2,lum[y1[col+1]],rr,gg,bb);
        }
    }
    return 0;
}
