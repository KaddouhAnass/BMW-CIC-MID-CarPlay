#include "../src/mid_stream_session.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define CAP 32u
static unsigned checks;
#define CHECK(x) do { ++checks; assert(x); } while(0)
struct model { unsigned opens,consumes,flushes,closes;uint32_t epoch;int live,open_error,decode_error,flush_error,close_error; };
static int open_model(void *v,uint32_t ep)
{
    struct model *m=v;CHECK(!m->live && ep>m->epoch);m->opens++;m->epoch=ep;
    m->live=1;return m->open_error;
}
static int consume(void *v,uint8_t *p,size_t n)
{
    struct model *m=v;CHECK(m->live&&n==2&&p[0]==0x65&&p[1]==0x80);
    m->consumes++;p[1]=0;return m->decode_error;
}
static int flush_model(void *v,uint32_t ep)
{
    struct model *m=v;CHECK(m->live&&ep==m->epoch);m->flushes++;return m->flush_error;
}
static int close_model(void *v,uint32_t ep)
{
    struct model *m=v;CHECK(m->live&&ep==m->epoch);m->closes++;
    if(m->close_error)return -1;
    m->live=0;return 0;
}
static uint8_t rx[CAP+2],work[CAP+MID_NAL_PADDING+2];
static const uint8_t good[]={0,0,0,2,0x65,0x80},bad[]={0,0,0,0};
static void zeroed(void)
{
    size_t i;for(i=1;i<=CAP;i++)CHECK(rx[i]==0);
    for(i=1;i<=CAP+MID_NAL_PADDING;i++)CHECK(work[i]==0);
    CHECK(rx[0]==0xa5&&rx[sizeof(rx)-1]==0xa5&&work[0]==0xa5&&work[sizeof(work)-1]==0xa5);
}
static void setup(struct mid_stream_session *s,struct model *m)
{
    memset(m,0,sizeof(*m));memset(rx,0xa5,sizeof(rx));memset(work,0xa5,sizeof(work));
    CHECK(mid_session_init(s,rx+1,CAP,work+1,CAP+MID_NAL_PADDING,open_model,consume,flush_model,close_model,m)==0);
    zeroed();CHECK(mid_session_begin(s,1)==0);
}
int main(void)
{
    struct mid_stream_session s;struct model m;size_t i;
    /* Every incomplete prefix, including partial header and partial payload. */
    for(i=0;i<sizeof good;i++){
        setup(&s,&m);
        CHECK(mid_session_feed(&s,1,good,i)==0);
        CHECK(mid_session_finish(&s,1)==(i?MID_STREAM_TRUNCATED:MID_STREAM_OK));
        CHECK(m.flushes==(i?0u:1u)&&m.consumes==0&&m.closes==1&&!m.live);
        zeroed();CHECK(mid_session_begin(&s,2)==0);
        CHECK(mid_session_feed(&s,1,good,sizeof good)==MID_STREAM_STALE);
        CHECK(mid_session_finish(&s,1)==MID_STREAM_STALE);
        CHECK(mid_session_abort(&s,1)==MID_STREAM_STALE);
        CHECK(mid_session_begin(&s,3)==MID_STREAM_STATE);
        CHECK(mid_session_feed(&s,2,good,sizeof good)==0);
        CHECK(mid_session_finish(&s,2)==0&&m.consumes==1&&m.closes==2);
        zeroed();
    }
    setup(&s,&m);CHECK(mid_session_feed(&s,1,good,sizeof good)==0);
    CHECK(mid_session_abort(&s,1)==0&&s.last_end==0&&m.flushes==0&&m.closes==1);
    zeroed();
    setup(&s,&m);CHECK(mid_session_feed(&s,1,bad,sizeof bad)==MID_STREAM_LENGTH);
    CHECK(s.phase==MID_SESSION_FAILED&&mid_session_finish(&s,1)==MID_STREAM_STATE);
    CHECK(mid_session_feed(&s,1,good,sizeof good)==MID_STREAM_STATE);
    CHECK(mid_session_abort(&s,1)==0&&s.last_end==MID_STREAM_STATE&&m.flushes==0);
    zeroed();
    setup(&s,&m);m.decode_error=1;
    CHECK(mid_session_feed(&s,1,good,sizeof good)==MID_STREAM_CONSUMER);
    CHECK(mid_session_abort(&s,1)==0&&m.closes==1&&m.flushes==0);
    setup(&s,&m);m.flush_error=1;
    CHECK(mid_session_finish(&s,1)==MID_SESSION_FLUSH_ERROR&&m.closes==1&&s.phase==MID_SESSION_IDLE);
    zeroed();
    setup(&s,&m);m.close_error=1;
    CHECK(mid_session_abort(&s,1)==MID_SESSION_CLOSE_ERROR&&s.phase==MID_SESSION_BLOCKED);
    CHECK(mid_session_begin(&s,2)==MID_SESSION_BLOCKED_ERROR&&mid_session_abort(&s,1)==MID_SESSION_BLOCKED_ERROR);
    CHECK(m.opens==1&&m.closes==1&&m.flushes==0);
    setup(&s,&m);CHECK(mid_session_abort(&s,1)==0);m.open_error=1;
    CHECK(mid_session_begin(&s,2)==MID_SESSION_OPEN_ERROR&&s.phase==MID_SESSION_BLOCKED);
    CHECK(mid_session_begin(&s,3)==MID_SESSION_BLOCKED_ERROR&&m.opens==2&&m.closes==1);
    setup(&s,&m);CHECK(mid_session_feed(&s,1,(const uint8_t *)&s,1)==MID_STREAM_ARGUMENT);
    CHECK(mid_session_abort(&s,1)==0);
    CHECK(mid_session_begin(&s,UINT32_MAX)==0&&mid_session_abort(&s,UINT32_MAX)==0);
    CHECK(mid_session_begin(&s,1)==MID_STREAM_STALE);
    CHECK(mid_session_init(&s,(uint8_t *)&s,CAP,work+1,CAP+MID_NAL_PADDING,open_model,consume,flush_model,close_model,&m)==MID_STREAM_ARGUMENT);
    printf("R02AS_SESSION_UNIT_PASS %u assertions\n",checks);
    return 0;
}
