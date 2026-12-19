#ifndef MID_PLAYBACK_H
#define MID_PLAYBACK_H
#include "mid_presenter.h"
#include <stdint.h>

/*
 * Synchronous decoded-frame admission and timing, not a transport or thread.
 * One owner, one borrowed decoded image per call. No queue, no retained plane.
 * EARLY: caller may retry the SAME borrowed image while it is still valid,
 *        or discard presentation; never advance decoder and retry stale data.
 * LATE: presentation is dropped; decoder must still process reference frames.
 * A due frame is consumed even if the presenter fails/cancels. No automatic
 * replay; the next newer decoded image may be offered if backend is healthy.
 * PTS and monotonic clock are in milliseconds. Epoch start maps first PTS
 * to current clock. Admission late budget is inclusive. A commit can still
 * finish late after admission; telemetry counts this without pretending to
 * undo a completed transaction. No sleeps or invented clock.
 * An epoch reset affects presentation timing only, not decoder state or
 * backend ownership; never clears a recovery-required latch.
 */
typedef int (*mid_clock_ms)(void *, uint64_t *);
enum mid_play_result {
    MID_PLAY_PRESENTED=0, MID_PLAY_LATE=1, MID_PLAY_EARLY=2,
    MID_PLAY_CLOCK_ERROR=-10, MID_PLAY_NOT_STARTED=-11, MID_PLAY_BAD_PTS=-12
};
/* Ordinary presenter error codes (-1..-7) are preserved. */
struct mid_playback_stats {
    uint64_t attempts, timed_attempts, presented, late, early, cancelled;
    uint64_t failed, blocked, timing_errors, epochs;
    uint64_t attempt_ms_total, attempt_ms_max;
    uint64_t late_commits, max_commit_lateness_ms;
};
struct mid_playback {
    struct mid_presenter *presenter;
    mid_clock_ms clock;
    void *clock_context;
    uint64_t pts_base, wall_base, last_pts, last_clock, late_budget_ms;
    unsigned started, have_pts, have_clock, busy;
    struct mid_playback_stats stats;
};
/* Initialize a new controller, never reinitialize a busy/blocked controller. */
int mid_playback_init(struct mid_playback *,struct mid_presenter *,mid_clock_ms,void *,uint64_t);
int mid_playback_begin_epoch(struct mid_playback *,uint64_t first_pts);
int mid_playback_offer(struct mid_playback *,uint64_t pts,
    struct mid_plane y,struct mid_plane u,struct mid_plane v,
    unsigned width,unsigned height,enum mid_matrix matrix,unsigned band_rows,
    uint8_t *scratch,size_t scratch_len);
#endif
