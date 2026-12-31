/* Event trace consumed by independent Python oracle. Synthetic clocks and
 * workload only, no real decoder, transport, display, memory ownership. */
#include "../src/mid_scheduler.h"
#include "sh4/decoder/io.h"
#include <stddef.h>
#include <string.h>
enum op { INIT,BEGIN,TICK,OBSERVE,CLAIM,DONE,OFFER,TAKE,RETIRE,END,CLOSE };
static struct mid_scheduler s;
static unsigned scenario,events,checks,failed;
static char line[512];
static size_t pos;
static void number(uint32_t v)
{
    char b[12];unsigned n=0;
    do{b[n++]=(char)('0'+v%10u);v/=10u;}while(v);
    if(pos)line[pos++]=',';
    while(n)line[pos++]=b[--n];
}
static void emit(const uint32_t *v,size_t n)
{
    size_t i;pos=0;
    for(i=0;i<n;i++)number(v[i]);
    line[pos++]='\n';
    if(r02e_write(line,pos))failed=1;
}
static void check(int ok,unsigned lineno)
{
    checks++;
    if(!ok){uint32_t v[]={999,scenario,lineno,events};emit(v,4);failed=1;}
}
#define CHECK(x) check((x),__LINE__)
static int event(enum op op,uint32_t ep,uint32_t now,uint32_t a,uint32_t b,uint32_t c)
{
    int rc=MID_SCHED_INVALID;
    switch(op){
    case INIT:rc=mid_sched_init(&s,a,b);break;
    case BEGIN:rc=mid_sched_begin(&s,ep,now);break;
    case TICK:rc=mid_sched_tick(&s,ep,now);break;
    case OBSERVE:rc=mid_sched_observe(&s,ep,now,a,b);break;
    case CLAIM:rc=mid_sched_claim(&s,ep,now,a);break;
    case DONE:rc=mid_sched_done(&s,ep,now,a,b);break;
    case OFFER:rc=mid_sched_offer(&s,ep,now,a,b,c);break;
    case TAKE:rc=mid_sched_take(&s,ep,now);break;
    case RETIRE:rc=mid_sched_retire(&s,ep,now,a,b);break;
    case END:rc=mid_sched_end(&s,ep,now);break;
    case CLOSE:rc=mid_sched_close(&s,ep,now,a);break;
    }
    events++;
    {
        const uint32_t fields[]={scenario,op,ep,now,a,b,c,(uint32_t)(rc+16),
            s.phase,s.epoch,s.now,s.max_age,s.evidence_age,s.last_record,s.decoding,
            s.last_frame,s.last_capture,s.observation,s.observed_ms,s.priority,s.stop,
            s.pending.id,s.pending.capture_ms,s.active.id,s.active.capture_ms,
            s.discarded.id,s.discarded.capture_ms,s.discard_reason,s.input_drop};
        emit(fields,sizeof fields/sizeof fields[0]);
    }
    CHECK(!s.stop||s.active.id);
    CHECK(!s.pending.id||s.pending.id!=s.active.id);
    CHECK(!s.pending.id||s.pending.id<=s.last_frame);
    CHECK(!s.active.id||s.active.id<=s.last_frame);
    CHECK(!s.decoding||s.decoding==s.last_record);
    CHECK(s.phase!=MID_SCHED_IDLE||(!s.pending.id&&!s.active.id&&!s.decoding));
    CHECK(s.phase==MID_SCHED_ACTIVE||!s.pending.id);
    return rc;
}
#define E(o,e,t,a,b,c,expected) CHECK(event((o),(e),(t),(a),(b),(c))==(expected))
#define EV(o,e,t,expected) E(o,e,t,0,0,0,expected)
static void setup(unsigned id)
{
    scenario=id;
    E(INIT,0,0,100,40,0,MID_SCHED_OK);
}
static void directed(void)
{
    setup(1);
    E(INIT,0,0,0,40,0,MID_SCHED_INVALID);
    EV(BEGIN,1,0,MID_SCHED_OK);
    E(CLAIM,1,0,1,0,0,MID_SCHED_WAIT);
    E(OBSERVE,1,0,1,0,0,MID_SCHED_OK);
    E(CLAIM,1,1,2,0,0,MID_SCHED_GAP);
    E(CLAIM,1,1,1,0,0,MID_SCHED_OK);
    E(CLAIM,1,2,2,0,0,MID_SCHED_WAIT);
    E(OFFER,1,3,1,1,0,MID_SCHED_OK);
    EV(TAKE,1,3,MID_SCHED_OK);
    E(OFFER,1,4,1,2,4,MID_SCHED_OK);
    E(OFFER,1,5,1,3,4,MID_SCHED_REPLACED);
    CHECK(s.discarded.id==2&&s.pending.id==3&&s.active.id==1);
    E(OFFER,1,5,1,3,4,MID_SCHED_STALE);
    E(OFFER,1,5,1,4,3,MID_SCHED_STALE);
    E(OFFER,1,5,1,4,6,MID_SCHED_INVALID);
    E(DONE,1,5,1,1,0,MID_SCHED_OK);
    E(DONE,1,5,1,1,0,MID_SCHED_STALE);
    E(OBSERVE,1,6,2,1,0,MID_SCHED_OK);
    CHECK(s.stop&&s.active.id==1&&!s.pending.id&&s.discarded.id==3);
    E(OBSERVE,1,7,3,0,0,MID_SCHED_OK);
    E(CLAIM,1,7,2,0,0,MID_SCHED_WAIT);
    EV(TAKE,1,7,MID_SCHED_WAIT);
    E(RETIRE,1,8,3,1,0,MID_SCHED_STALE);
    E(RETIRE,1,8,1,1,0,MID_SCHED_OK);
    E(CLAIM,1,9,2,0,0,MID_SCHED_OK);
    E(OFFER,1,10,2,4,10,MID_SCHED_OK);
    EV(TAKE,1,10,MID_SCHED_OK);
    EV(END,1,11,MID_SCHED_OK);
    EV(BEGIN,2,12,MID_SCHED_STATE);
    E(CLOSE,1,12,1,0,0,MID_SCHED_WAIT);
    E(OFFER,1,12,2,5,12,MID_SCHED_DROPPED);
    CHECK(s.input_drop==MID_SCHED_DROP_END);
    E(DONE,1,13,2,1,0,MID_SCHED_OK);
    E(CLOSE,1,13,1,0,0,MID_SCHED_WAIT);
    E(RETIRE,1,14,4,1,0,MID_SCHED_OK);
    E(CLOSE,1,14,1,0,0,MID_SCHED_OK);
    EV(BEGIN,1,15,MID_SCHED_STALE);
    EV(BEGIN,2,15,MID_SCHED_OK);
    E(OBSERVE,1,15,100,1,0,MID_SCHED_STALE);
    E(DONE,1,15,2,1,0,MID_SCHED_STALE);
    E(RETIRE,1,15,4,1,0,MID_SCHED_STALE);
    E(CLAIM,2,15,1,0,0,MID_SCHED_WAIT);
    E(OBSERVE,2,15,1,0,0,MID_SCHED_OK);
    E(CLAIM,2,15,1,0,0,MID_SCHED_OK);
    E(DONE,2,15,1,0,0,MID_SCHED_OK);
    CHECK(s.phase==MID_SCHED_DRAINING);
    E(CLOSE,2,15,0,0,0,MID_SCHED_UNCERTAIN);
    EV(BEGIN,3,16,MID_SCHED_UNCERTAIN);

    setup(2);
    EV(BEGIN,10,0,MID_SCHED_OK);
    E(OBSERVE,10,0,1,0,0,MID_SCHED_OK);
    E(CLAIM,10,40,1,0,0,MID_SCHED_OK); /* inclusive evidence boundary */
    E(OFFER,10,40,1,1,0,MID_SCHED_OK);
    EV(TICK,10,41,MID_SCHED_OK);
    CHECK(!s.pending.id&&s.discard_reason==MID_SCHED_DROP_EVIDENCE);
    E(OBSERVE,10,41,1,0,0,MID_SCHED_STALE);
    E(OBSERVE,10,41,2,0,0,MID_SCHED_OK);
    E(OFFER,10,41,1,2,0,MID_SCHED_OK);
    EV(TAKE,10,41,MID_SCHED_OK);
    E(OBSERVE,10,80,3,0,0,MID_SCHED_OK);
    EV(TICK,10,100,MID_SCHED_OK);
    CHECK(!s.stop);
    EV(TICK,10,101,MID_SCHED_OK);
    CHECK(s.stop&&s.active.id==2); /* inclusive candidate age boundary */
    E(OFFER,10,101,1,3,101,MID_SCHED_DROPPED);
    CHECK(s.input_drop==MID_SCHED_DROP_STOP);
    E(RETIRE,10,101,2,0,0,MID_SCHED_UNCERTAIN);
    E(RETIRE,10,101,2,1,0,MID_SCHED_UNCERTAIN);
    CHECK(s.active.id==2&&s.decoding==1&&s.phase==MID_SCHED_BLOCKED);

    setup(3);
    EV(BEGIN,20,100,MID_SCHED_OK);
    E(OBSERVE,20,100,1,0,0,MID_SCHED_OK);
    E(CLAIM,20,100,1,0,0,MID_SCHED_OK);
    E(OFFER,20,100,1,1,0,MID_SCHED_OK);
    EV(TICK,20,101,MID_SCHED_OK);
    CHECK(s.discard_reason==MID_SCHED_DROP_AGE);
    E(OFFER,20,101,1,2,0,MID_SCHED_DROPPED);
    CHECK(s.input_drop==MID_SCHED_DROP_AGE);
    E(OFFER,20,101,1,3,101,MID_SCHED_OK);
    EV(TAKE,20,101,MID_SCHED_OK);
    EV(TICK,20,100,MID_SCHED_CLOCK);
    CHECK(s.active.id==3&&s.stop&&s.phase==MID_SCHED_BLOCKED);
    EV(BEGIN,21,102,MID_SCHED_UNCERTAIN);

    setup(4);
    EV(BEGIN,UINT32_MAX,UINT32_MAX-40u,MID_SCHED_OK);
    E(OBSERVE,UINT32_MAX,UINT32_MAX-40u,UINT32_MAX,0,0,MID_SCHED_OK);
    E(OBSERVE,UINT32_MAX,UINT32_MAX-40u,1,1,0,MID_SCHED_STALE);
    E(CLAIM,UINT32_MAX,UINT32_MAX,1,0,0,MID_SCHED_OK);
    E(OFFER,UINT32_MAX,UINT32_MAX,1,UINT32_MAX,UINT32_MAX-40u,MID_SCHED_OK);
    E(OFFER,UINT32_MAX,UINT32_MAX,1,1,UINT32_MAX,MID_SCHED_STALE);
    EV(TAKE,UINT32_MAX,UINT32_MAX,MID_SCHED_OK);
    EV(END,UINT32_MAX,UINT32_MAX,MID_SCHED_OK);
    E(DONE,UINT32_MAX,UINT32_MAX,1,1,0,MID_SCHED_OK);
    E(RETIRE,UINT32_MAX,UINT32_MAX,UINT32_MAX,1,0,MID_SCHED_OK);
    E(CLOSE,UINT32_MAX,UINT32_MAX,1,0,0,MID_SCHED_OK);
    EV(BEGIN,1,0,MID_SCHED_STALE);
    EV(BEGIN,0,0,MID_SCHED_INVALID);

    setup(5);
    EV(BEGIN,100,0,MID_SCHED_OK);
    E(OBSERVE,100,0,1,0,0,MID_SCHED_OK);
    E(CLAIM,100,0,1,0,0,MID_SCHED_OK);
    E(OFFER,100,0,1,1,0,MID_SCHED_OK);
    EV(TAKE,100,0,MID_SCHED_OK);
    E(OFFER,100,1,1,2,0,MID_SCHED_OK);
    E(OBSERVE,100,41,2,0,0,MID_SCHED_OK);
    CHECK(s.stop&&s.active.id==1&&!s.pending.id&&s.discard_reason==MID_SCHED_DROP_EVIDENCE);
    E(OFFER,100,41,1,3,41,MID_SCHED_DROPPED);
    E(DONE,100,41,1,1,0,MID_SCHED_OK);
    E(RETIRE,100,41,1,1,0,MID_SCHED_OK);
    E(CLAIM,100,41,2,0,0,MID_SCHED_OK);
    E(DONE,100,42,2,0,0,MID_SCHED_OK);
    E(CLOSE,100,42,1,0,0,MID_SCHED_OK);
    EV(BEGIN,101,41,MID_SCHED_CLOCK);
    EV(BEGIN,102,42,MID_SCHED_UNCERTAIN);

    setup(6);
    EV(BEGIN,200,0,MID_SCHED_OK);
    E(OBSERVE,200,0,1,2,0,MID_SCHED_INVALID);
    E(OBSERVE,200,0,1,0,0,MID_SCHED_OK);
    E(CLAIM,200,0,1,0,0,MID_SCHED_OK);
    E(OFFER,200,1,1,1,0,MID_SCHED_OK);
    EV(TAKE,200,1,MID_SCHED_OK);
    E(OFFER,200,2,1,2,1,MID_SCHED_OK);
    E(DONE,200,3,1,0,0,MID_SCHED_OK);
    CHECK(s.phase==MID_SCHED_DRAINING&&s.active.id==1&&s.stop&&
          !s.decoding&&!s.pending.id&&s.discarded.id==2);
    E(CLAIM,200,4,2,0,0,MID_SCHED_STATE);
    E(CLOSE,200,4,1,0,0,MID_SCHED_WAIT);
    E(CLOSE,200,4,0,0,0,MID_SCHED_UNCERTAIN);
    CHECK(s.active.id==1&&s.stop&&s.phase==MID_SCHED_BLOCKED);
    E(RETIRE,200,5,1,1,0,MID_SCHED_UNCERTAIN);
    EV(BEGIN,201,5,MID_SCHED_UNCERTAIN);
}
/* Deterministic sources have one waiting work item. On WAIT, no next
 * compressed record is created; think of a cooperative source, not USB.
 * Each completed record emits one fake frame (some emit two), never pixels.
 * Presentation completion is a modeled independent retirement report. */
static void workload(unsigned k)
{
    static const unsigned cadence[]={33,16,16,10,20,33,10,16};
    static const unsigned decode[]={10,55,10,5,80,25,5,60};
    static const unsigned present[]={15,15,80,80,10,120,55,60};
    uint32_t ep=1000u+k,now,next_due=0,decoder_due=0,presenter_due=0,capture=0,seq=0,frame=0;
    int ended=0,rc;
    setup(10u+k);EV(BEGIN,ep,0,MID_SCHED_OK);
    for(now=0;now<=2800u&&!failed;now+=5u){
        EV(TICK,ep,now,MID_SCHED_OK);
        if(now%10u==0u&&!(k>=4u&&now>=700u&&now<830u)){
            unsigned priority=(k>=2u&&now>=300u&&now<450u)||(k>=5u&&now>=1400u&&now<1570u);
            E(OBSERVE,ep,now,++seq,priority,0,MID_SCHED_OK);
        }
        if(now==2400u){EV(END,ep,now,MID_SCHED_OK);ended=1;}
        if(s.active.id&&now>=presenter_due){
            uint32_t id=s.active.id;
            E(RETIRE,ep,now,id,1,0,MID_SCHED_OK);
        }
        if(s.decoding&&now>=decoder_due){
            uint32_t rec=s.decoding;
            unsigned n=(k%2u&&rec%7u==0u)?2u:1u;
            unsigned i;
            for(i=0;i<n;i++){
                rc=event(OFFER,ep,now,rec,++frame,capture);
                CHECK(rc==MID_SCHED_OK||rc==MID_SCHED_REPLACED||rc==MID_SCHED_DROPPED);
            }
            E(DONE,ep,now,rec,1,0,MID_SCHED_OK);
        }
        if(ended){
            if(!s.decoding&&!s.active.id){
                E(CLOSE,ep,now,1,0,0,MID_SCHED_OK);
                break;
            }
            E(CLOSE,ep,now,1,0,0,MID_SCHED_WAIT);
            continue;
        }
        rc=event(TAKE,ep,now,0,0,0);
        CHECK(rc==MID_SCHED_OK||rc==MID_SCHED_WAIT);
        if(rc==MID_SCHED_OK)presenter_due=now+present[k];
        if(now>=next_due){
            rc=event(CLAIM,ep,now,s.last_record+1u,0,0);
            CHECK(rc==MID_SCHED_OK||rc==MID_SCHED_WAIT);
            if(rc==MID_SCHED_OK){
                capture=next_due;next_due=now+cadence[k];decoder_due=now+decode[k];
            }
        }
    }
    CHECK(ended&&s.phase==MID_SCHED_IDLE&&!s.active.id&&!s.pending.id&&!s.decoding);
}
#ifdef R02AU_SH4
int smoke_main(void)
#else
int main(void)
#endif
{
    unsigned i;
    directed();
    for(i=0;i<8u&&!failed;i++)workload(i);
    {uint32_t v[]={998,events,checks,failed};emit(v,4);}
    return failed?1:0;
}
