#include "mid_stream.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static unsigned checks;
#define CHECK(x) do { ++checks; assert(x); } while (0)

static const uint8_t wire[] = {0,0,0,3, 1,2,3, 0,0,0,1, 4,
                               0,0,0,5, 5,6,7,8,9};
static const uint8_t expected[] = {1,2,3,4,5,6,7,8,9};
struct sink {
    size_t count, offset;
    int reject;
};
static int receive(void *v, const uint8_t *p, size_t n)
{
    struct sink *s = v;
    static const size_t lengths[] = {3,1,5};
    if (s->reject) return -1;
    CHECK(s->count < 3);
    CHECK(n == lengths[s->count]);
    CHECK(!memcmp(expected + s->offset, p, n));
    s->offset += n;
    ++s->count;
    return 0;
}
static void init(struct mid_stream *s, struct sink *out, uint8_t *ram)
{
    memset(out, 0, sizeof(*out));
    memset(ram, 0xa5, 12);
    CHECK(mid_stream_init(s, ram + 1, 10, receive, out) == MID_STREAM_OK);
    CHECK(mid_stream_begin(s, 1) == MID_STREAM_OK);
}
static void complete(struct mid_stream *s, struct sink *out, uint8_t *ram)
{
    CHECK(mid_stream_end(s, 1) == MID_STREAM_OK);
    CHECK(out->count == 3 && out->offset == sizeof(expected));
    CHECK(ram[0] == 0xa5 && ram[11] == 0xa5);
}
static void boundaries(void)
{
    struct mid_stream s;
    struct sink out;
    uint8_t ram[12];
    size_t i, j;
    /* Every possible pair of cut positions, including empty chunks. */
    for (i = 0; i <= sizeof(wire); ++i) {
        for (j = i; j <= sizeof(wire); ++j) {
            init(&s, &out, ram);
            CHECK(mid_stream_feed(&s, 1, wire, i) == MID_STREAM_OK);
            CHECK(mid_stream_feed(&s, 1, wire+i, j-i) == MID_STREAM_OK);
            CHECK(mid_stream_feed(&s, 1, wire+j, sizeof(wire)-j) == MID_STREAM_OK);
            complete(&s, &out, ram);
        }
    }
    init(&s, &out, ram);
    for (i = 0; i < sizeof(wire); ++i)
        CHECK(mid_stream_feed(&s, 1, wire+i, 1) == MID_STREAM_OK);
    complete(&s, &out, ram);
}
static void faults(void)
{
    struct mid_stream s;
    struct sink out;
    uint8_t ram[12];
    const uint8_t invalid[][4] = {{0,0,0,0},{0,0,0,11},{255,255,255,255}};
    size_t i;
    for (i = 0; i < sizeof(invalid)/sizeof(invalid[0]); ++i) {
        init(&s, &out, ram);
        CHECK(mid_stream_feed(&s,1,invalid[i],4) == MID_STREAM_LENGTH);
        CHECK(mid_stream_feed(&s,1,wire,sizeof(wire)) == MID_STREAM_STATE);
        CHECK(out.count == 0 && ram[1] == 0xa5 && ram[10] == 0xa5);
        CHECK(mid_stream_end(&s,1) == MID_STREAM_STATE);
    }
    for (i = 1; i < 7; ++i) {
        init(&s, &out, ram);
        CHECK(mid_stream_feed(&s,1,wire,i) == MID_STREAM_OK);
        CHECK(mid_stream_end(&s,1) == MID_STREAM_TRUNCATED);
        CHECK(out.count == 0);
        CHECK(mid_stream_begin(&s,1) == MID_STREAM_STALE);
        CHECK(mid_stream_begin(&s,2) == MID_STREAM_OK);
        CHECK(mid_stream_feed(&s,1,wire,sizeof(wire)) == MID_STREAM_STALE);
        CHECK(mid_stream_end(&s,1) == MID_STREAM_STALE);
        CHECK(mid_stream_begin(&s,3) == MID_STREAM_STATE);
        CHECK(mid_stream_feed(&s,2,wire,sizeof(wire)) == MID_STREAM_OK);
        CHECK(mid_stream_end(&s,2) == MID_STREAM_OK && out.count == 3);
    }
    init(&s,&out,ram);
    out.reject = 1;
    CHECK(mid_stream_feed(&s,1,wire,sizeof(wire)) == MID_STREAM_CONSUMER);
    CHECK(mid_stream_feed(&s,1,wire,sizeof(wire)) == MID_STREAM_STATE);
    CHECK(out.count == 0);
    CHECK(mid_stream_end(&s,1) == MID_STREAM_STATE);
    init(&s,&out,ram);
    CHECK(mid_stream_feed(&s,1,wire,MID_STREAM_MAX_CHUNK+1) == MID_STREAM_ARGUMENT);
    CHECK(mid_stream_end(&s,1) == MID_STREAM_STATE);
    init(&s,&out,ram);
    CHECK(mid_stream_feed(&s,1,NULL,1) == MID_STREAM_ARGUMENT);
    CHECK(mid_stream_end(&s,1) == MID_STREAM_STATE);
    CHECK(mid_stream_begin(&s,UINT32_MAX) == MID_STREAM_OK);
    CHECK(mid_stream_feed(&s,UINT32_MAX,NULL,0) == MID_STREAM_OK);
    CHECK(mid_stream_end(&s,UINT32_MAX) == MID_STREAM_OK);
    CHECK(mid_stream_begin(&s,1) == MID_STREAM_STALE);
    CHECK(mid_stream_init(&s,ram,0,receive,&out) == MID_STREAM_ARGUMENT);
    CHECK(mid_stream_init(&s,ram,MID_STREAM_MAX_PAYLOAD+1,receive,&out) == MID_STREAM_ARGUMENT);
}

static uint8_t maxram[MID_STREAM_MAX_PAYLOAD+2];
static uint8_t zeros[4096];
static int receive_max(void *v, const uint8_t *p, size_t n)
{
    size_t i;
    unsigned *calls = v;
    CHECK(n == MID_STREAM_MAX_PAYLOAD);
    for (i = 0; i < n; ++i) CHECK(p[i] == 0);
    ++*calls;
    return 0;
}
static void max_record(void)
{
    struct mid_stream s;
    unsigned calls = 0;
    size_t n;
    const uint8_t header[4] = {0,4,0,0};
    memset(maxram,0xa5,sizeof(maxram));
    CHECK(mid_stream_init(&s,maxram+1,MID_STREAM_MAX_PAYLOAD,receive_max,&calls) == MID_STREAM_OK);
    CHECK(mid_stream_begin(&s,1) == MID_STREAM_OK);
    CHECK(mid_stream_feed(&s,1,header,4) == MID_STREAM_OK);
    for (n=0; n<MID_STREAM_MAX_PAYLOAD; n+=sizeof(zeros))
        CHECK(mid_stream_feed(&s,1,zeros,sizeof(zeros)) == MID_STREAM_OK);
    CHECK(mid_stream_end(&s,1) == MID_STREAM_OK);
    CHECK(calls == 1 && maxram[0] == 0xa5 && maxram[sizeof(maxram)-1] == 0xa5);
}

/* Independent file oracle: compare recovered bytes against another read of
 * a trusted, generated fixture. Records are arbitrary blocks, NOT H.264 AUs.
 * No decoder or live phone receives these bytes. */
struct file_sink { FILE *oracle; size_t bytes, records; };
static int receive_file(void *v, const uint8_t *p, size_t n)
{
    struct file_sink *s = v;
    uint8_t b[4096];
    CHECK(n <= sizeof(b));
    CHECK(fread(b,1,n,s->oracle) == n);
    CHECK(!memcmp(p,b,n));
    s->bytes += n;
    ++s->records;
    return 0;
}
static void fixture(const char *path)
{
    FILE *source = fopen(path,"rb");
    struct file_sink out;
    struct mid_stream s;
    uint8_t ram[4096], framed[4100];
    size_t n, i, step, total=0;
    memset(&out,0,sizeof(out));
    out.oracle=fopen(path,"rb");
    CHECK(source && out.oracle);
    CHECK(mid_stream_init(&s,ram,sizeof(ram),receive_file,&out) == MID_STREAM_OK);
    CHECK(mid_stream_begin(&s,1) == MID_STREAM_OK);
    while ((n=fread(framed+4,1,sizeof(ram),source)) != 0) {
        framed[0]=0; framed[1]=0; framed[2]=(uint8_t)(n>>8); framed[3]=(uint8_t)n;
        total+=n;
        for (i=0; i<n+4; i+=step) {
            step=1+(i*17+total)%257;
            if (step>n+4-i) step=n+4-i;
            CHECK(mid_stream_feed(&s,1,framed+i,step) == MID_STREAM_OK);
        }
    }
    CHECK(!ferror(source));
    CHECK(mid_stream_end(&s,1) == MID_STREAM_OK);
    CHECK(total>0 && total==out.bytes && fgetc(out.oracle)==EOF && !ferror(out.oracle));
    printf("Fixture: %zu bytes, %zu reconstructed records, exact byte equality\n",out.bytes,out.records);
    fclose(source);
    fclose(out.oracle);
}
int main(int argc, char **argv)
{
    boundaries(); faults(); max_record();
    if (argc==2) fixture(argv[1]);
    CHECK(argc==1 || argc==2);
    printf("R02AJ: %u assertions passed\n",checks);
    return 0;
}
