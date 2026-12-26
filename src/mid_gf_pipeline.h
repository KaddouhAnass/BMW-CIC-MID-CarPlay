#ifndef MID_GF_PIPELINE_H
#define MID_GF_PIPELINE_H
#include "mid_gf_memory.h"
#include "mid_gf_sync.h"
#include "mid_bands.h"

/*
 * R02Y one-shot RAM transaction. This is not a QNX GF backend. No device
 * calls, cache operations, real mappings, real fence or ownership service.
 * All storage is caller-owned valid RAM. Observations/reports are trusted
 * model inputs; a future adapter must independently establish them.
 * Single-threaded, non-reentrant. Caller must not mutate the structure or
 * invoke child guards directly, and must not use a stale authorization.
 * Actual simulated actions occur outside the coordinator, only after the
 * corresponding phase grants one permission, followed immediately by a
 * report. A blocked transaction grants no recovery/release permission.
 */
enum mid_pipe_phase {
    MID_PIPE_NEW=0, MID_PIPE_READY, MID_PIPE_BIND_AUTH, MID_PIPE_BOUND,
    MID_PIPE_RENDERED, MID_PIPE_FINISHED, MID_PIPE_UPDATE_AUTH,
    MID_PIPE_WAIT_FRONT, MID_PIPE_VISIBLE, MID_PIPE_RESTORE_AUTH,
    MID_PIPE_WAIT_RESTORE, MID_PIPE_RESTORED, MID_PIPE_UNBIND_AUTH,
    MID_PIPE_UNBOUND, MID_PIPE_RELEASE_AUTH, MID_PIPE_RETIRED,
    MID_PIPE_BLOCKED
};
struct mid_gf_pipeline {
    enum mid_pipe_phase phase;
    struct mid_mem_guard memory;
    struct mid_sync_guard sync;
    struct mid_mem_desc baseline;
    uint32_t frame, generation, candidate, context, last_sequence;
};
typedef int (*mid_pipe_cancel)(void *);
/* Baseline readback must match the validated front descriptor. New guard
 * per independent modeled lease; never reset/reuse a blocked instance. */
int mid_pipe_init(struct mid_gf_pipeline *,const struct mid_mem_desc *,
                  const struct mid_mem_desc *,const struct mid_sync_observation *);
int mid_pipe_prepare(struct mid_gf_pipeline *,uint32_t frame,uint32_t context,
                     uint32_t state_tag,const struct mid_sync_observation *);
int mid_pipe_bind_report(struct mid_gf_pipeline *,uint32_t generation,uint32_t context,
                         int wrapper_status,unsigned independently_bound);
/* Check fresh original-state evidence and every input/scratch/map range
 * before copying any band. Cancellation is a pure cooperative predicate;
 * partial rendering is unresolved and blocks rather than pretending abort.
 * Other than this callback no adapter/device action occurs in render. */
int mid_pipe_render(struct mid_gf_pipeline *,const struct mid_sync_observation *,
                    struct mid_plane y,struct mid_plane u,struct mid_plane v,
                    enum mid_matrix,unsigned band_rows,uint8_t *scratch,size_t scratch_len,
                    mid_pipe_cancel,void *);
int mid_pipe_finish(struct mid_gf_pipeline *,int wrapper_status,
                    const struct mid_sync_completion *);
int mid_pipe_authorize_update(struct mid_gf_pipeline *,const struct mid_sync_observation *);
int mid_pipe_update_report(struct mid_gf_pipeline *,int wrapper_status);
int mid_pipe_confirm_front(struct mid_gf_pipeline *,const struct mid_sync_observation *);
/* Clean stop after FINISHED (no publish) or VISIBLE (restore required).
 * Earlier/uncertain work blocks; caller must not issue a release or restore
 * command on a guess. */
int mid_pipe_stop(struct mid_gf_pipeline *,const struct mid_sync_observation *);
int mid_pipe_restore_report(struct mid_gf_pipeline *,int wrapper_status);
int mid_pipe_confirm_restore(struct mid_gf_pipeline *,const struct mid_sync_observation *);
int mid_pipe_authorize_unbind(struct mid_gf_pipeline *,const struct mid_sync_observation *);
int mid_pipe_unbind_report(struct mid_gf_pipeline *,uint32_t generation,uint32_t context,
                           int wrapper_status,unsigned independently_cleared);
int mid_pipe_authorize_release(struct mid_gf_pipeline *,const struct mid_sync_observation *);
int mid_pipe_release_report(struct mid_gf_pipeline *,uint32_t generation,
                            int wrapper_status,unsigned independently_released);
/* Asynchronous uncertainty notification (called at a serialized boundary).
 * Never attempts recovery. Both subordinate guards become inaccessible. */
int mid_pipe_invalidate(struct mid_gf_pipeline *);
#endif
