#include "mid_playback.h"

/* Saturating telemetry counters; no wraparound after long uptime. */
static void add(uint64_t *n,uint64_t v)
{
    *n=UINT64_MAX-*n<v?UINT64_MAX:*n+v;
}
static int read_clock(struct mid_playback *p,uint64_t *now)
{
    if(p->clock(p->clock_context,now) || (p->have_clock && *now<p->last_clock)) {
        add(&p->stats.timing_errors,1);
        p->started=0; /* require explicit new timing epoch */
        return MID_PLAY_CLOCK_ERROR;
    }
    p->last_clock=*now; p->have_clock=1;
    return 0;
}
static int check(struct mid_playback *p)
{
    if(!p || !p->presenter || !p->clock)return MID_PRESENT_INVALID;
    if(p->busy || p->presenter->busy)return MID_PRESENT_BUSY;
    if(p->presenter->blocked){add(&p->stats.blocked,1);return MID_PRESENT_RECOVERY_REQUIRED;}
    return 0;
}
int mid_playback_init(struct mid_playback *p,struct mid_presenter *presenter,
                      mid_clock_ms clock,void *ctx,uint64_t budget)
{
    if(!p || !presenter || !clock || presenter->busy || presenter->blocked)
        return MID_PRESENT_INVALID;
    *p=(struct mid_playback){0};
    p->presenter=presenter;p->clock=clock;p->clock_context=ctx;p->late_budget_ms=budget;
    return 0;
}
int mid_playback_begin_epoch(struct mid_playback *p,uint64_t first_pts)
{
    int rc=check(p);uint64_t now;
    if(rc)return rc;
    p->busy=1;
    rc=read_clock(p,&now);
    if(!rc) {
        p->pts_base=first_pts;p->wall_base=now;p->have_pts=0;p->started=1;
        add(&p->stats.epochs,1);
    }
    p->busy=0;
    return rc;
}
int mid_playback_offer(struct mid_playback *p,uint64_t pts,
    struct mid_plane y,struct mid_plane u,struct mid_plane v,
    unsigned width,unsigned height,enum mid_matrix matrix,unsigned band_rows,
    uint8_t *scratch,size_t scratch_len)
{
    int rc=check(p);
    uint64_t delta,due,now,finish;
    if(rc)return rc;
    if(!p->started)return MID_PLAY_NOT_STARTED;
    if(pts<p->pts_base || (p->have_pts && pts<=p->last_pts))return MID_PLAY_BAD_PTS;
    delta=pts-p->pts_base;
    if(delta>UINT64_MAX-p->wall_base)return MID_PLAY_BAD_PTS;
    due=p->wall_base+delta;
    p->busy=1;
    if((rc=read_clock(p,&now))!=0)goto done;
    if(now<due){add(&p->stats.early,1);rc=MID_PLAY_EARLY;goto done;}
    /* Both late and due decisions consume this strictly increasing PTS. */
    p->last_pts=pts;p->have_pts=1;
    if(now-due>p->late_budget_ms){add(&p->stats.late,1);rc=MID_PLAY_LATE;goto done;}
    add(&p->stats.attempts,1);
    rc=mid_present_frame(p->presenter,y,u,v,width,height,matrix,band_rows,scratch,scratch_len);
    if(rc==MID_PRESENT_OK)add(&p->stats.presented,1);
    else if(rc==MID_PRESENT_CANCELLED)add(&p->stats.cancelled,1);
    else add(&p->stats.failed,1);
    /* The presentation outcome must remain truthful even if timing fails
       AFTER a commit. read_clock then invalidates epoch; never replay. */
    if(!read_clock(p,&finish)) {
        uint64_t elapsed=finish-now;
        add(&p->stats.timed_attempts,1);
        add(&p->stats.attempt_ms_total,elapsed);
        if(elapsed>p->stats.attempt_ms_max)p->stats.attempt_ms_max=elapsed;
        if(rc==MID_PRESENT_OK) {
            uint64_t late=finish-due;
            if(late>p->stats.max_commit_lateness_ms)p->stats.max_commit_lateness_ms=late;
            if(late>p->late_budget_ms)add(&p->stats.late_commits,1);
        }
    }
done:
    p->busy=0;
    return rc;
}
