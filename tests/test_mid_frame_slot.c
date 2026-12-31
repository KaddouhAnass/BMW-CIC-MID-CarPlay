#include "../src/mid_frame_slot.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define N 64u
static unsigned checks;
#define CHECK(x) do{checks++;assert(x);}while(0)
static void zero(const uint8_t *p)
{
    size_t i;CHECK(p[0]==0xa5&&p[N+1]==0xa5);
    for(i=1;i<=N;i++)CHECK(!p[i]);
}
int main(void)
{
    struct mid_frame_slot s;uint8_t buf[N+2],src[N],saved[N];unsigned i;
    memset(buf,0xa5,sizeof buf);memset(src,0x37,N);memcpy(saved,src,N);
    CHECK(mid_slot_init(&s,(uint8_t *)&s,N)==MID_SLOT_ARGUMENT);
    CHECK(mid_slot_init(&s,buf+1,N)==0);zero(buf);
    CHECK(mid_slot_begin(&s,1)==0);
    CHECK(mid_slot_store(&s,1,1,src,N-1)==MID_SLOT_ARGUMENT);
    CHECK(mid_slot_store(&s,1,1,buf+1,N)==MID_SLOT_ARGUMENT);
    CHECK(mid_slot_store(&s,1,1,(const uint8_t *)&s,N)==MID_SLOT_ARGUMENT);
    CHECK(mid_slot_store(&s,1,1,src,N)==0);
    memset(src,0x11,N);CHECK(!memcmp(buf+1,saved,N));
    CHECK(mid_slot_store(&s,1,2,src,N)==MID_SLOT_STATE);
    CHECK(mid_slot_discard(&s,1,2)==MID_SLOT_STALE);
    CHECK(mid_slot_discard(&s,1,1)==0);zero(buf);
    CHECK(mid_slot_store(&s,1,1,src,N)==MID_SLOT_STALE);
    CHECK(mid_slot_store(&s,1,2,src,N)==0);
    CHECK(mid_slot_take(&s,1,2)==0);
    CHECK(mid_slot_store(&s,1,3,src,N)==MID_SLOT_STATE);
    CHECK(mid_slot_discard(&s,1,2)==MID_SLOT_STATE);
    CHECK(mid_slot_close(&s,1)==MID_SLOT_STATE);
    CHECK(mid_slot_retire(&s,1,1,1)==MID_SLOT_STALE);
    CHECK(mid_slot_retire(&s,1,2,1)==0);zero(buf);
    CHECK(mid_slot_close(&s,1)==0);
    CHECK(mid_slot_begin(&s,1)==MID_SLOT_STALE);
    CHECK(mid_slot_begin(&s,2)==0);
    CHECK(mid_slot_store(&s,1,3,src,N)==MID_SLOT_STALE);
    CHECK(mid_slot_store(&s,2,1,src,N)==0&&mid_slot_take(&s,2,1)==0);
    CHECK(mid_slot_retire(&s,2,1,0)==MID_SLOT_UNCERTAIN);
    CHECK(mid_slot_retire(&s,2,1,1)==MID_SLOT_UNCERTAIN);
    CHECK(mid_slot_close(&s,2)==MID_SLOT_UNCERTAIN&&mid_slot_begin(&s,3)==MID_SLOT_UNCERTAIN);
    for(i=1;i<=N;i++)CHECK(buf[i]==0x11);
    CHECK(buf[0]==0xa5&&buf[N+1]==0xa5);
    printf("R02AV_SLOT_PASS %u assertions\n",checks);return 0;
}
