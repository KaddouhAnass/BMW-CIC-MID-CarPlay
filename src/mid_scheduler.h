#ifndef MID_SCHEDULER_H
#define MID_SCHEDULER_H
#include <stdint.h>

/* Serialized, metadata-only experimental policy. No byte queue, borrowed
 * pointer retention, allocation, threads, GF, real clock or USB operations.
 * Caller must own any external candidate storage and independently confirm
 * decoder closure and presenter retirement through the separate guards.
 * No return value licenses a physical release or abort. */
enum mid_sched_phase { MID_SCHED_IDLE, MID_SCHED_ACTIVE, MID_SCHED_DRAINING, MID_SCHED_BLOCKED };
enum mid_sched_result {
    MID_SCHED_OK=0, MID_SCHED_WAIT=1, MID_SCHED_REPLACED=2, MID_SCHED_DROPPED=3,
    MID_SCHED_INVALID=-1, MID_SCHED_STALE=-2, MID_SCHED_STATE=-3,
    MID_SCHED_CLOCK=-4, MID_SCHED_UNCERTAIN=-5, MID_SCHED_GAP=-6
};
enum mid_sched_drop {
    MID_SCHED_KEEP=0, MID_SCHED_DROP_AGE, MID_SCHED_DROP_PRIORITY,
    MID_SCHED_DROP_EVIDENCE, MID_SCHED_DROP_STOP, MID_SCHED_DROP_REPLACED,
    MID_SCHED_DROP_END, MID_SCHED_DROP_BLOCKED
};
struct mid_sched_frame { uint32_t id,capture_ms; };
struct mid_scheduler {
    enum mid_sched_phase phase;
    uint32_t epoch,now,max_age,evidence_age;
    uint32_t last_record,decoding,last_frame,last_capture;
    uint32_t observation,observed_ms;
    unsigned priority,stop;
    struct mid_sched_frame pending,active,discarded;
    enum mid_sched_drop discard_reason,input_drop;
};
/* Init a new instance only; never reset an unresolved existing instance.
 * Times are caller-established monotonic uint32 milliseconds, no wrapping.
 * IDs are nonzero; epochs strictly increase, record IDs contiguous from 1,
 * frame IDs strictly increase in a session, capture times nondecreasing.
 * The caller supplies periodic ticks and fresh independent observations.
 * Unknown/stale evidence pauses admissions; deadline/priority while active
 * latches a stop request until matching confirmed retirement. */
int mid_sched_init(struct mid_scheduler *,uint32_t max_age,uint32_t evidence_age);
int mid_sched_begin(struct mid_scheduler *,uint32_t epoch,uint32_t now);
int mid_sched_tick(struct mid_scheduler *,uint32_t epoch,uint32_t now);
int mid_sched_observe(struct mid_scheduler *,uint32_t epoch,uint32_t now,uint32_t sequence,unsigned priority);
/* One complete record credit. WAIT means upstream retains the next record,
 * not a license to skip a NAL or buffer an unbounded compressed stream.
 * Offer only while matching decode work is outstanding, before done. */
int mid_sched_claim(struct mid_scheduler *,uint32_t epoch,uint32_t now,uint32_t record);
int mid_sched_done(struct mid_scheduler *,uint32_t epoch,uint32_t now,uint32_t record,unsigned consumed);
int mid_sched_offer(struct mid_scheduler *,uint32_t epoch,uint32_t now,uint32_t record,uint32_t frame,uint32_t capture_ms);
/* Only metadata for fully decoded candidate frames. Latest waiting frame
 * replaces the older waiting frame; never overwrite active work. discarded
 * reports removed waiting metadata; input_drop separately explains a
 * rejected decoded input. Observe after each valid operation (invalid and
 * stale operations do not change state). No pointers or payload managed. */
int mid_sched_take(struct mid_scheduler *,uint32_t epoch,uint32_t now);
int mid_sched_retire(struct mid_scheduler *,uint32_t epoch,uint32_t now,uint32_t frame,unsigned independently_retired);
int mid_sched_end(struct mid_scheduler *,uint32_t epoch,uint32_t now);
/* End closes admission; new epoch requires no outstanding work AND a
 * separate confirmed decoder close. Uncertain close/retirement/clock
 * permanently blocks; no automatic recovery, no implied physical stop. */
int mid_sched_close(struct mid_scheduler *,uint32_t epoch,uint32_t now,unsigned independently_closed);
#endif
