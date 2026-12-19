#include "../src/mid_frame.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned word(const uint8_t *p){ return p[0] | (unsigned)p[1]<<8; }
static void block(unsigned yy,unsigned uu,unsigned vv,unsigned expected)
{
    uint8_t yp[6]={(uint8_t)yy,(uint8_t)yy,0,(uint8_t)yy,(uint8_t)yy,0};
    uint8_t up[1]={(uint8_t)uu},vp[1]={(uint8_t)vv},d[12];
    struct mid_plane y={yp,6,3},u={up,1,1},v={vp,1,1};
    memset(d,0x5a,sizeof(d));
    assert(mid_yuv420_to_argb1555(y,u,v,d,12,6,2,2,MID_BT601)==0);
    assert(word(d)==expected && word(d+2)==expected &&
           word(d+6)==expected && word(d+8)==expected);
    assert(d[4]==0x5a && d[5]==0x5a && d[10]==0x5a && d[11]==0x5a);
    assert(mid_yuv420_to_argb1555(y,u,v,d,9,6,2,2,MID_BT601)==-1);
    assert(mid_yuv420_to_argb1555(y,u,v,d,12,3,2,2,MID_BT601)==-1);
    assert(mid_yuv420_to_argb1555(y,u,v,d,12,6,1,2,MID_BT601)==-1);
    assert(mid_yuv420_to_argb1555(y,u,v,d,12,6,2,2,(enum mid_matrix)9)==-1);
    y.len=4;
    assert(mid_yuv420_to_argb1555(y,u,v,d,12,6,2,2,MID_BT601)==-1);
}
int main(void)
{
    block(16,128,128,0x8000); /* limited black */
    block(235,128,128,0xffff); /* limited white */
    block(81,90,240,0xfc00); /* red */
    block(145,54,34,0x83e0); /* green */
    block(41,240,110,0x801f); /* blue */
    /* BT.709 neutral gray and byte order. */
    {
        uint8_t yp[4]={128,128,128,128},up[1]={128},vp[1]={128},d[8];
        struct mid_plane y={yp,4,2},u={up,1,1},v={vp,1,1};
        assert(mid_yuv420_to_argb1555(y,u,v,d,8,4,2,2,MID_BT709)==0);
        assert(word(d)==0xc210);
    }
    puts("PASS: 5 BT.601 colors, BT.709 gray, opaque bit, LE packing, padded strides, invalid arguments");
    return 0;
}
