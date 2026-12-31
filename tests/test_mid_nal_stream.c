#include "../src/mid_nal_stream.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define CAP 32u
static unsigned checks;
#define CHECK(x) do { ++checks; assert(x); } while (0)
struct sink { unsigned count; int reject; uint8_t *expected_work; };
static const uint8_t wire[] = {0,0,0,5, 0x67,0,0,3,1, 0,0,0,2, 0x65,0x80};
static int consume(void *v, uint8_t *p, size_t n)
{
    struct sink *s = v;
    size_t i;
    CHECK(p == s->expected_work);
    CHECK(n == (s->count ? 2u : 5u));
    CHECK(p[0] == (s->count ? 0x65 : 0x67));
    CHECK(p[n-1] == (s->count ? 0x80 : 1));
    for (i=0; i<MID_NAL_PADDING; ++i) CHECK(p[n+i] == 0);
    memset(p, 0x55, n); /* model decoder in-place mutation */
    if (s->reject) return -1;
    ++s->count;
    return 0;
}
static void setup(struct mid_nal_stream *s, struct sink *out, uint8_t *r, uint8_t *w)
{
    memset(out,0,sizeof(*out));out->expected_work=w+1;
    memset(r,0xa5,CAP+2);memset(w,0xa5,CAP+MID_NAL_PADDING+2);
    CHECK(mid_nal_init(s,r+1,CAP,w+1,CAP+MID_NAL_PADDING,consume,out)==MID_STREAM_OK);
    CHECK(mid_nal_begin(s,1)==MID_STREAM_OK);
}
int main(void)
{
    struct mid_nal_stream s;
    struct sink out;
    uint8_t r[CAP+2],w[CAP+MID_NAL_PADDING+2];
    size_t i,j;
    static const uint8_t bad[][9]={
      {0,0,0,1,0x65}, /* missing payload */
      {0,0,0,2,0xe5,0x80}, /* forbidden bit */
      {0,0,0,2,0x6d,0x80}, /* unsupported NAL type */
      {0,0,0,5,0x65,0,0,1,0x80}, /* embedded start code */
      {0,0,0,5,0x65,0,0,3,4}, /* invalid emulation prevention */
      {0,0,0,4,0x65,0,0,3} /* dangling prevention byte */
    };
    for(i=0;i<=sizeof(wire);++i)for(j=i;j<=sizeof(wire);++j){
        setup(&s,&out,r,w);
        CHECK(mid_nal_feed(&s,1,wire,i)==MID_STREAM_OK);
        CHECK(mid_nal_feed(&s,1,wire+i,j-i)==MID_STREAM_OK);
        CHECK(mid_nal_feed(&s,1,wire+j,sizeof(wire)-j)==MID_STREAM_OK);
        CHECK(mid_nal_end(&s,1)==MID_STREAM_OK);
        CHECK(s.records==2 && s.payload_bytes==7 && s.max_payload==5 && out.count==2);
        CHECK(r[1]==0x65 && r[2]==0x80); /* receiver was not mutated */
        CHECK(r[0]==0xa5 && r[CAP+1]==0xa5 && w[0]==0xa5 && w[sizeof w-1]==0xa5);
    }
    for(i=0;i<sizeof bad/sizeof bad[0];++i){
        setup(&s,&out,r,w);
        CHECK(mid_nal_feed(&s,1,bad[i],4u+bad[i][3])==MID_STREAM_CONSUMER);
        CHECK(out.count==0 && s.records==0);
        CHECK(mid_nal_feed(&s,1,wire,sizeof wire)==MID_STREAM_STATE);
        CHECK(mid_nal_end(&s,1)==MID_STREAM_STATE);
    }
    setup(&s,&out,r,w);out.reject=1;
    CHECK(mid_nal_feed(&s,1,wire,sizeof wire)==MID_STREAM_CONSUMER);
    CHECK(s.records==0 && mid_nal_end(&s,1)==MID_STREAM_STATE);
    out.reject=0;
    CHECK(mid_nal_begin(&s,2)==MID_STREAM_OK);
    CHECK(mid_nal_feed(&s,1,wire,sizeof wire)==MID_STREAM_STALE);
    CHECK(mid_nal_feed(&s,2,wire,sizeof wire)==MID_STREAM_OK);
    CHECK(mid_nal_end(&s,2)==MID_STREAM_OK && s.records==2);
    CHECK(mid_nal_begin(&s,2)==MID_STREAM_STALE && s.records==2);
    setup(&s,&out,r,w);
    CHECK(mid_nal_feed(&s,1,r+1,2)==MID_STREAM_ARGUMENT);
    CHECK(mid_nal_end(&s,1)==MID_STREAM_STATE);
    CHECK(mid_nal_init(&s,r,CAP,r,CAP+MID_NAL_PADDING,consume,&out)==MID_STREAM_ARGUMENT);
    CHECK(mid_nal_init(&s,r,CAP,w,CAP+MID_NAL_PADDING-1,consume,&out)==MID_STREAM_ARGUMENT);
    printf("R02AR_NAL_UNIT_PASS %u assertions\n",checks);
    return 0;
}
