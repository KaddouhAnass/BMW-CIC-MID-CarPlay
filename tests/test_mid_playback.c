#include "../src/mid_playback.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define W 4u
#define H 4u
static uint8_t ydata[16],udata[4],vdata[4],scratch[W*2*2];
static struct mid_plane y={ydata,16,W},u={udata,4,W/2},v={vdata,4,W/2};
struct mock {
    uint64_t now;
    unsigned reads, begin, writes, commits, aborts, owned, rows;
    int fail_clock,fail_write,fail_abort,regress_on_commit;
    struct mid_playback *p;
    int check_reentry;
};
static int clock_ms(void *ctx,uint64_t *t)
{
    struct mock *m=ctx;m->reads++;
    if(m->fail_clock)return -1;
    if(m->check_reentry)assert(mid_playback_begin_epoch(m->p,0)==MID_PRESENT_BUSY);
    *t=m->now;return 0;
}
static int begin(void *ctx,unsigned w,unsigned h)
{
    struct mock *m=ctx;assert(w==W && h==H && !m->owned);
    m->begin++;m->owned=1;m->rows=0;m->now++;return 0;
}
static int write_rows(void *ctx,unsigned row,unsigned n,const uint8_t *p,size_t pitch)
{
    struct mock *m=ctx;assert(m->owned && row==m->rows && n<=H-row && pitch==W*2 && p);
    m->writes++;m->now++;if(m->fail_write)return -1;
    m->rows+=n;return 0;
}
static int commit(void *ctx)
{
    struct mock *m=ctx;assert(m->owned&&m->rows==H);
    m->commits++;m->owned=0;
    if(m->regress_on_commit)m->now=0;
    else m->now++;
    return 0;
}
static int abort_frame(void *ctx)
{
    struct mock *m=ctx;assert(m->owned);
    m->aborts++;if(m->fail_abort)return -1;
    m->owned=0;m->now++;return 0;
}
static const struct mid_surface_ops ops={begin,write_rows,commit,abort_frame,0};
static int offer(struct mid_playback *p,uint64_t pts)
{
    return mid_playback_offer(p,pts,y,u,v,W,H,MID_BT601,2,scratch,sizeof scratch);
}
int main(void)
{
    struct mock m={0};struct mid_presenter presenter;struct mid_playback p;
    assert(mid_presenter_init(&presenter,&ops,&m)==0);
    assert(mid_playback_init(&p,&presenter,clock_ms,&m,10)==0);
    m.p=&p;m.now=100;m.check_reentry=1;
    assert(offer(&p,0)==MID_PLAY_NOT_STARTED);
    assert(mid_playback_begin_epoch(&p,500)==0);
    assert(offer(&p,500)==MID_PLAY_PRESENTED && m.now==104);
    assert(p.stats.attempt_ms_total==4 && p.stats.attempt_ms_max==4);
    assert(offer(&p,500)==MID_PLAY_BAD_PTS && offer(&p,499)==MID_PLAY_BAD_PTS);
    m.now=110;assert(offer(&p,520)==MID_PLAY_EARLY && m.begin==1);
    m.now=120;assert(offer(&p,520)==MID_PLAY_PRESENTED);
    m.now=151;assert(offer(&p,540)==MID_PLAY_LATE && m.begin==2);
    assert(offer(&p,540)==MID_PLAY_BAD_PTS);
    m.now=170;assert(offer(&p,560)==MID_PLAY_PRESENTED); /* inclusive deadline */
    assert(p.stats.late_commits==1 && p.stats.max_commit_lateness_ms==14);
    m.now=173;assert(offer(&p,580)==MID_PLAY_CLOCK_ERROR && !p.started);
    assert(offer(&p,580)==MID_PLAY_NOT_STARTED);
    m.now=200;assert(mid_playback_begin_epoch(&p,0)==0);
    assert(offer(&p,UINT64_MAX)==MID_PLAY_BAD_PTS); /* due arithmetic overflow */
    m.fail_clock=1;assert(offer(&p,0)==MID_PLAY_CLOCK_ERROR && !p.started);
    m.fail_clock=0;m.now=220;assert(mid_playback_begin_epoch(&p,0)==0);
    m.regress_on_commit=1;
    assert(offer(&p,0)==MID_PLAY_PRESENTED && !p.started);
    assert(p.stats.presented==4 && p.stats.timed_attempts==3 && p.stats.timing_errors==3);
    m.regress_on_commit=0;m.now=250;assert(mid_playback_begin_epoch(&p,0)==0);
    m.fail_write=1;m.fail_abort=1;
    assert(offer(&p,0)==MID_PRESENT_RECOVERY_REQUIRED && presenter.blocked);
    unsigned before=m.reads;
    assert(offer(&p,33)==MID_PRESENT_RECOVERY_REQUIRED);
    assert(mid_playback_begin_epoch(&p,0)==MID_PRESENT_RECOVERY_REQUIRED);
    assert(m.reads==before && m.owned && p.stats.blocked==2 && p.stats.failed==1);
    assert(p.stats.epochs==4 && p.stats.early==1 && p.stats.late==1);
    puts("PASS: PTS order/overflow, early retry, inclusive deadline, late drop, clock regression/error, epoch reset, reentry, late completion telemetry, post-commit clock error, recovery latch");
    return 0;
}
