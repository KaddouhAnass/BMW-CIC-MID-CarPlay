#include "mid_gf_memory.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define OK MID_GF_GUARD_OK
#define INVALID MID_GF_GUARD_INVALID
#define WRONG MID_GF_GUARD_WRONG_PHASE
#define BLOCK MID_GF_GUARD_RECOVERY_REQUIRED
#define FMT MID_GF_ARGB1555_LE

static union { uint32_t align; uint8_t b[128]; } front,stage;
static union { uint32_t align; uint8_t b[64]; } src;
static unsigned cases;

static struct mid_mem_desc desc(uint8_t *p,uint32_t token)
{
    struct mid_mem_desc d={{1,2,token,8,4,FMT},p,128,8,20,7,MID_MEM_VERIFIED_EXTENT,1};
    return d;
}
static void layout_tests(void)
{
    struct mid_mem_desc d=desc(stage.b,8);
    struct mid_mem_layout l={1,2,3};
    assert(mid_mem_validate(&d,&l)==OK);
    assert(l.row_bytes==16 && l.active_extent==76 && l.full_extent==80);++cases;
    d.map_bytes=88;assert(mid_mem_validate(&d,&l)==OK);++cases;
    d.map_bytes=87;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.map_bytes=84;assert(mid_mem_validate(&d,&l)==INVALID);++cases; /* active only */
    d=desc(stage.b,8);d.pitch=16;assert(mid_mem_validate(&d,&l)==OK && l.full_extent==64);++cases;
    d=desc(stage.b,8);d.pitch=14;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.pitch=17;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.pitch=(size_t)-2;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.pixel_offset=1;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.pixel_offset=128;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.pixel_offset=(size_t)-1;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.base=0;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.base=(uint8_t *)(uintptr_t)((uintptr_t)-1-1);assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.map_bytes=0;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.key.width=0;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.key.width=9;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.key.width=802;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.key.height=482;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.key.format=(enum mid_gf_format)0x1510;
    assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.source=MID_MEM_WRAPPER_INFO;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.source=MID_MEM_UNVERIFIED;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.source=MID_MEM_VERIFIED_EXTENT;d.generation=0;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d=desc(stage.b,8);d.writable=2;assert(mid_mem_validate(&d,&l)==INVALID);++cases;
    d.writable=0;assert(mid_mem_validate(&d,&l)==OK);++cases;
    l.row_bytes=123;l.active_extent=456;l.full_extent=789;d.key.device=0;
    assert(mid_mem_validate(&d,&l)==INVALID && l.row_bytes==123 && l.active_extent==456 && l.full_extent==789);++cases;
    assert(mid_mem_validate(0,&l)==INVALID && mid_mem_validate(&d,0)==INVALID);++cases;
}
static void pair_tests(void)
{
    struct mid_mem_desc a=desc(front.b,7),b=desc(stage.b,8);
    a.writable=0;
    assert(mid_mem_validate_pair(&a,&b)==OK);++cases;
    b.writable=0;assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b.writable=1;b.key.token=7;assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b.key.token=8;b.key.device=3;assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b.key.device=1;b.key.display=3;assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b=desc(stage.b,8);b.key.width=6;assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b=desc(front.b,8);assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b=desc(front.b+32,8);b.map_bytes=96;
    assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
    b=desc(stage.b,8);b.source=MID_MEM_WRAPPER_INFO;
    assert(mid_mem_validate_pair(&a,&b)==INVALID);++cases;
}
static struct mid_mem_guard fresh(void)
{
    struct mid_mem_guard g={0};
    struct mid_mem_desc a=desc(front.b,7),b=desc(stage.b,8);
    assert(mid_mem_init(&g,&a,&b)==OK);return g;
}
static struct mid_mem_guard bound(void)
{
    struct mid_mem_guard g=fresh();
    assert(mid_mem_bind_report(&g,7,42,0,1)==OK);return g;
}
static struct mid_mem_guard writing(void)
{
    struct mid_mem_guard g=bound();
    assert(mid_mem_begin(&g,7,1)==OK);return g;
}
static void sealed(struct mid_mem_guard *g)
{
    *g=writing();
    assert(mid_mem_write_rows(g,7,0,4,src.b,16,64)==OK);
    assert(mid_mem_seal_report(g,7,0,1)==OK);
}
static void blocked(struct mid_mem_guard *g)
{
    struct mid_mem_desc a=desc(front.b,7),b=desc(stage.b,8);
    assert(g->phase==MID_MEM_BLOCKED);
    assert(mid_mem_init(g,&a,&b)==BLOCK);
    assert(mid_mem_bind_report(g,7,42,0,1)==BLOCK);
    assert(mid_mem_begin(g,7,1)==BLOCK);
    assert(mid_mem_write_rows(g,7,0,1,src.b,16,16)==BLOCK);
    assert(mid_mem_seal_report(g,7,0,1)==BLOCK);
    assert(mid_mem_unbind_report(g,7,42,0,1)==BLOCK);
    assert(mid_mem_authorize_release(g,7,1)==BLOCK);
    assert(mid_mem_release_report(g,7,1)==BLOCK);
}
static void normal(void)
{
    struct mid_mem_guard g=writing();
    unsigned i,j;
    memset(front.b,0xa5,sizeof(front.b));memset(stage.b,0xa5,sizeof(stage.b));
    for(i=0;i<64;++i)src.b[i]=(uint8_t)i;
    assert(mid_mem_write_rows(&g,7,0,2,src.b,16,32)==OK);
    assert(mid_mem_write_rows(&g,7,2,2,src.b+32,16,32)==OK);
    for(i=0;i<4;++i) {
        for(j=0;j<16;++j)assert(stage.b[8+i*20+j]==(uint8_t)(i*16+j));
        for(j=16;j<20;++j)assert(stage.b[8+i*20+j]==0xa5);
    }
    for(i=0;i<8;++i)assert(stage.b[i]==0xa5);
    for(i=88;i<128;++i)assert(stage.b[i]==0xa5);
    for(i=0;i<128;++i)assert(front.b[i]==0xa5);
    assert(mid_mem_seal_report(&g,7,0,1)==OK);
    assert(mid_mem_write_rows(&g,7,0,1,src.b,16,16)==WRONG);
    assert(mid_mem_authorize_release(&g,7,1)==WRONG);
    assert(mid_mem_unbind_report(&g,7,42,0,1)==OK);
    assert(mid_mem_authorize_release(&g,7,1)==OK);
    assert(mid_mem_release_report(&g,7,1)==OK);
    assert(g.phase==MID_MEM_RETIRED && !g.staging.base && !g.staging.generation);
    assert(mid_mem_write_rows(&g,7,0,1,src.b,16,16)==WRONG);
    ++cases;
}
static void bad_writes(void)
{
    unsigned i,j;
    for(i=0;i<10;++i) {
        struct mid_mem_guard g=writing();
        unsigned first=0,n=2;
        size_t pitch=16,len=32;
        const uint8_t *p=src.b;
        memset(stage.b,0xa5,sizeof(stage.b));
        switch(i) {
        case 0:first=1;break;case 1:n=0;break;case 2:n=5;break;
        case 3:pitch=15;break;case 4:len=31;break;case 5:p=0;break;
        case 6:p=stage.b;break;case 7:p=stage.b+100;break;
        case 8:pitch=(size_t)-1;len=(size_t)-1;break;
        case 9:p=(const uint8_t *)(uintptr_t)((uintptr_t)-1-1);break;
        }
        assert(mid_mem_write_rows(&g,7,first,n,p,pitch,len)==INVALID);
        assert(g.next_row==0 && g.phase==MID_MEM_WRITING);
        for(j=0;j<sizeof(stage.b);++j)assert(stage.b[j]==0xa5);
        ++cases;
    }
    {
        struct mid_mem_guard g=writing();
        memset(stage.b,0xa5,sizeof(stage.b));
        assert(mid_mem_write_rows(&g,8,0,1,src.b,16,16)==BLOCK);
        for(j=0;j<sizeof(stage.b);++j)assert(stage.b[j]==0xa5);
        blocked(&g);++cases;
    }
}
static void failures(void)
{
    struct mid_mem_guard g;
    struct mid_mem_desc a=desc(front.b,7),b=desc(stage.b,8);
    g=fresh();assert(mid_mem_init(&g,&a,&b)==WRONG);++cases;
    g=fresh();assert(mid_mem_bind_report(&g,7,42,19,1)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_mem_bind_report(&g,7,42,0,0)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_mem_bind_report(&g,7,0,0,1)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_mem_bind_report(&g,6,42,0,1)==BLOCK);blocked(&g);++cases;
    g=bound();assert(mid_mem_bind_report(&g,7,42,0,1)==BLOCK);blocked(&g);++cases;
    g=bound();assert(mid_mem_begin(&g,7,0)==BLOCK);blocked(&g);++cases;
    g=writing();assert(mid_mem_seal_report(&g,7,0,1)==BLOCK);blocked(&g);++cases;
    g=writing();assert(mid_mem_write_rows(&g,7,0,4,src.b,16,64)==OK);
    assert(mid_mem_seal_report(&g,7,0,0)==BLOCK);blocked(&g);++cases;
    g=writing();assert(mid_mem_write_rows(&g,7,0,4,src.b,16,64)==OK);
    assert(mid_mem_seal_report(&g,7,19,1)==BLOCK);blocked(&g);++cases;
    sealed(&g);assert(mid_mem_unbind_report(&g,7,42,0,0)==BLOCK);blocked(&g);++cases;
    sealed(&g);assert(mid_mem_unbind_report(&g,7,43,0,1)==BLOCK);blocked(&g);++cases;
    g=bound();assert(mid_mem_unbind_report(&g,7,42,19,1)==BLOCK);blocked(&g);++cases;
    g=writing();assert(mid_mem_unbind_report(&g,7,42,0,1)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_mem_authorize_release(&g,7,0)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_mem_release_report(&g,7,1)==BLOCK);blocked(&g);++cases;
    g=fresh();assert(mid_mem_authorize_release(&g,7,1)==OK);
    assert(mid_mem_release_report(&g,7,0)==BLOCK);blocked(&g);++cases;
    g=writing();assert(mid_mem_invalidate(&g)==BLOCK);blocked(&g);++cases;
    g=bound();assert(mid_mem_unbind_report(&g,7,42,0,1)==OK);
    assert(mid_mem_authorize_release(&g,7,1)==OK);assert(mid_mem_release_report(&g,7,1)==OK);
    assert(mid_mem_init(&g,&a,&b)==WRONG);++cases;
}

#define W 800u
#define H 480u
#define F_PITCH 1728u
#define B_PITCH 1664u
#define OFFSET 16u
#define BAND_ROWS 8u
static union { uint32_t align; uint8_t b[F_PITCH*H]; } big_front;
static union { uint32_t align; uint8_t b[OFFSET+B_PITCH*H+16u]; } big_stage;
static uint8_t band[W*2u*BAND_ROWS];
static uint16_t pattern(unsigned x,unsigned y)
{
    return (uint16_t)(0x8000u|((x&31u)<<10)|((y&31u)<<5)|((x^y)&31u));
}
static void full_pattern(void)
{
    struct mid_mem_guard g={0};
    struct mid_mem_desc a={{1,2,7,W,H,FMT},big_front.b,sizeof(big_front.b),0,F_PITCH,21,MID_MEM_VERIFIED_EXTENT,0};
    struct mid_mem_desc b={{1,2,8,W,H,FMT},big_stage.b,sizeof(big_stage.b),OFFSET,B_PITCH,22,MID_MEM_VERIFIED_EXTENT,1};
    unsigned r,j,x;
    memset(big_front.b,0xa5,sizeof(big_front.b));memset(big_stage.b,0xa5,sizeof(big_stage.b));
    assert(mid_mem_init(&g,&a,&b)==OK);
    assert(mid_mem_bind_report(&g,22,42,0,1)==OK && mid_mem_begin(&g,22,1)==OK);
    for(r=0;r<H;r+=BAND_ROWS) {
        for(j=0;j<BAND_ROWS;++j)for(x=0;x<W;++x) {
            uint16_t v=pattern(x,r+j);
            band[2u*(j*W+x)]=(uint8_t)v;band[2u*(j*W+x)+1]=(uint8_t)(v>>8);
        }
        assert(mid_mem_write_rows(&g,22,r,BAND_ROWS,band,W*2u,sizeof(band))==OK);
    }
    /* Independently recompute every pixel's expected word from coordinates.
     * Check padding, prefix, suffix and the entire front remain untouched. */
    for(r=0;r<H;++r) {
        for(x=0;x<W;++x) {
            size_t at=OFFSET+(size_t)r*B_PITCH+2u*x;
            unsigned expected=0x8000u+(x%32u)*1024u+(r%32u)*32u+((x^r)%32u);
            assert(((unsigned)big_stage.b[at]+256u*(unsigned)big_stage.b[at+1])==expected);
        }
        for(x=W*2u;x<B_PITCH;++x)assert(big_stage.b[OFFSET+(size_t)r*B_PITCH+x]==0xa5);
    }
    for(x=0;x<OFFSET;++x)assert(big_stage.b[x]==0xa5);
    for(x=OFFSET+B_PITCH*H;x<sizeof(big_stage.b);++x)assert(big_stage.b[x]==0xa5);
    for(x=0;x<sizeof(big_front.b);++x)assert(big_front.b[x]==0xa5);
    assert(mid_mem_seal_report(&g,22,0,1)==OK);
    assert(mid_mem_unbind_report(&g,22,42,0,1)==OK);
    assert(mid_mem_authorize_release(&g,22,1)==OK);
    assert(mid_mem_release_report(&g,22,1)==OK);
    ++cases;
    puts("R02W RAM pattern: 384000 pixels, 60 bands, padding/front/canaries intact");
}
int main(void)
{
    layout_tests();pair_tests();normal();bad_writes();failures();full_pattern();
    printf("R02W memory/lifetime scenarios passed: %u\n",cases);
    return 0;
}
