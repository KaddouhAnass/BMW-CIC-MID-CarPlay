#ifndef MID_GF_RECOVERY_H
#define MID_GF_RECOVERY_H
#include "mid_gf_pipeline.h"

/*
 * R02AA diagnostic ONLY. No mutating recovery actions, no reset, no retry,
 * no authorization, no pointer dereference into surface storage.
 * Inputs are trusted model observations; no hardware authentication,
 * concurrency exclusion or proof of actual observer independence exists.
 * A caller must preserve the blocked guard and freeze all project actions.
 * Classifications describe the sampled past, not a durable safe state.
 */
enum mid_recovery_result {
    MID_REC_UNRESOLVED=0,
    MID_REC_BASELINE_BOUND,
    MID_REC_BASELINE_UNBOUND,
    MID_REC_BASELINE_RELEASED,
    MID_REC_CANDIDATE_VISIBLE
};
/* All domains must be independently established. A combined GF wrapper
 * query/return, vsync, or absence of an error cannot satisfy any domain.
 * Required claims include complete relevant original state/content,
 * ownership, all active/queued/foreign resource references, exact mapping
 * and allocator generation (including a verified release tombstone),
 * context/cache state, completion state, and coherent event sequencing. */
enum mid_recovery_proof {
    MID_REC_PROOF_LAYER=1u,
    MID_REC_PROOF_OWNER=2u,
    MID_REC_PROOF_REFERENCES=4u,
    MID_REC_PROOF_MAPPING=8u,
    MID_REC_PROOF_CONTEXT=16u,
    MID_REC_PROOF_WORK=32u,
    MID_REC_PROOF_BASELINE=64u,
    MID_REC_PROOF_ORDER=128u,
    MID_REC_PROOF_ALL=255u
};
/* IDs and counters are local, not native GF handles. The observer's
 * read counters and pipeline observation sequence MUST belong to one
 * nonwrapping domain during a boot/observer epoch. event_revision is a
 * separate nonwrapping mutation watermark covering ALL relevant state;
 * freeze_revision is its independently captured value at the incident
 * barrier. No rollback, reboot, restart or identifier reuse is permitted
 * in this diagnostic; those require external investigation. */
struct mid_recovery_anchor {
    uint32_t incident, boot, observer_epoch, cut_sequence, freeze_revision;
    struct mid_gf_layer_key layer;
    uint32_t owner, lease, frame, context, generation;
    uint32_t baseline, baseline_generation, baseline_tag, candidate, candidate_tag;
};
struct mid_recovery_sample {
    enum mid_gf_evidence_source source;
    unsigned proof;
    uint32_t incident, boot, observer_epoch, cut_sequence;
    uint32_t begin_sequence, end_sequence, revision_before, revision_after;
    struct mid_gf_layer_key layer;
    uint32_t owner, lease, frame, context, generation;
    uint32_t baseline, baseline_generation, baseline_tag, candidate, candidate_tag;
    uint32_t front, state_tag, bound_context;
    unsigned baseline_intact, reconciled, no_pending, no_work, no_foreign_refs;
    unsigned mapped, bound, caches_clear, released, candidate_visible, candidate_complete;
    unsigned priority;
};
/* Take an identity-only snapshot AFTER blocking. Early failures lacking
 * a complete validated transaction are intentionally unresolved. Return 0
 * on success; failure does not modify the destination. Epochs/barrier
 * are supplied by the independent observer, not generated here. */
int mid_recovery_capture(const struct mid_gf_pipeline *,uint32_t incident,
                         uint32_t boot,uint32_t observer_epoch,uint32_t cut_sequence,
                         uint32_t freeze_revision,struct mid_recovery_anchor *);
/* Read two distinct, monotonic, fully coherent observations from one stable
 * frozen revision and the same transaction. Even BASELINE_RELEASED is a
 * diagnostic report, NEVER permission to restart or reuse a guard.
 * Both p and all evidence are const. No child guard is called. */
enum mid_recovery_result mid_recovery_assess(const struct mid_gf_pipeline *,
    const struct mid_recovery_anchor *,const struct mid_recovery_sample *,
    const struct mid_recovery_sample *);
#endif
