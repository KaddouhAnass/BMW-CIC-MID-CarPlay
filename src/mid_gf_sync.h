#ifndef MID_GF_SYNC_H
#define MID_GF_SYNC_H
#include "mid_gf_guard.h"

/* Offline single-threaded policy. Values are local IDs, never GF ABI handles.
 * A future adapter must independently establish each asserted observation.
 * No real fence, ownership lease, state digest, or recovery backend exists here.
 * A newer sequence is not proof of freshness on hardware. No calls to GF.
 */
enum mid_sync_phase {
    MID_SYNC_NEW=0, MID_SYNC_IDLE, MID_SYNC_PREPARED, MID_SYNC_COMPLETE,
    MID_SYNC_UPDATE_AUTH, MID_SYNC_WAIT_FRONT, MID_SYNC_VISIBLE,
    MID_SYNC_RESTORE_AUTH, MID_SYNC_WAIT_RESTORE, MID_SYNC_RETIRED,
    MID_SYNC_BLOCKED
};
enum mid_sync_completion_source {
    MID_SYNC_COMPLETION_NONE=0, MID_SYNC_COMPLETION_WRAPPER,
    MID_SYNC_COMPLETION_VSYNC, MID_SYNC_COMPLETION_INDEPENDENT
};
struct mid_sync_observation {
    enum mid_gf_evidence_source source;
    struct mid_gf_layer_key layer;
    uint32_t owner, lease, sequence, front, state_tag;
    unsigned reconciled, no_pending, priority;
};
struct mid_sync_completion {
    enum mid_sync_completion_source source;
    struct mid_gf_layer_key layer;
    uint32_t owner, lease, frame, candidate, generation;
    unsigned complete;
};
struct mid_sync_guard {
    enum mid_sync_phase phase;
    struct mid_gf_layer_key layer;
    uint32_t owner, lease, sequence, baseline_front, baseline_tag;
    uint32_t frame, candidate, generation, candidate_tag;
    unsigned stop;
};
/* Start only from a never-used zeroed guard. All entries fail closed once
 * blocked. The owner/lease must remain unchanged through restoration.
 * Baseline and candidate state tags must denote independently compared
 * complete relevant state, not a hash of the GF combined query.
 */
int mid_sync_init(struct mid_sync_guard *,const struct mid_sync_observation *);
int mid_sync_prepare(struct mid_sync_guard *,uint32_t frame,uint32_t surface,
                     uint32_t generation,uint32_t state_tag,const struct mid_sync_observation *);
int mid_sync_complete(struct mid_sync_guard *,const struct mid_sync_completion *);
int mid_sync_authorize_update(struct mid_sync_guard *,const struct mid_sync_observation *);
int mid_sync_update_report(struct mid_sync_guard *,int);
int mid_sync_confirm_front(struct mid_sync_guard *,const struct mid_sync_observation *);
/* Stop: independently reconcile original or candidate and require no pending
 * references. If an update has been authorized but its report/readback is
 * unresolved, block; never authorize restoration based on a guess.
 * Priority assertion is permitted only for stopping/restoration. */
int mid_sync_stop(struct mid_sync_guard *,const struct mid_sync_observation *);
int mid_sync_restore_report(struct mid_sync_guard *,int);
int mid_sync_confirm_restore(struct mid_sync_guard *,const struct mid_sync_observation *);
/* Release permission is local and only for the matching candidate generation,
 * with another fresh original-state observation; actual free still requires
 * the separate memory policy (and independent context/mapping checks). */
int mid_sync_authorize_release(struct mid_sync_guard *,uint32_t surface,uint32_t generation,
                               const struct mid_sync_observation *);
#endif
