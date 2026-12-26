#ifndef MID_GF_GUARD_H
#define MID_GF_GUARD_H

#include <stddef.h>
#include <stdint.h>

/*
 * Offline, single-owner policy contract. All keys and format tags below are
 * project-local identifiers, NOT QNX GF handles, ABI values or authorization
 * tokens. No device calls. The caller supplies observations from a separately
 * validated adapter; this module cannot authenticate them or prove ownership.
 * Do not use a GF wrapper return or its combined query as independent evidence.
 */
enum mid_gf_format { MID_GF_ARGB1555_LE = 1 };
struct mid_gf_layer_key {
    uint32_t device, display, id, token;
};
struct mid_gf_surface_key {
    uint32_t device, display, token;
    unsigned width, height;
    enum mid_gf_format format;
};
struct mid_gf_create_request {
    const struct mid_gf_layer_key *layers;
    size_t count;
    unsigned width, height;
    enum mid_gf_format format;
    unsigned flags; /* local policy currently accepts only zero */
};

enum mid_gf_evidence_source {
    MID_GF_EVIDENCE_NONE=0,
    MID_GF_EVIDENCE_WRAPPER_COMBINED=1,
    MID_GF_EVIDENCE_INDEPENDENT=2
};
struct mid_gf_observation {
    enum mid_gf_evidence_source source;
    struct mid_gf_layer_key layer;
    uint32_t sequence, owner, front;
    unsigned state_reconciled; /* exactly 1: no unresolved prior update */
};
enum mid_gf_guard_phase {
    MID_GF_NEW=0, MID_GF_IDLE, MID_GF_PREPARED, MID_GF_FINISHED,
    MID_GF_UPDATE_AUTHORIZED, MID_GF_AWAITING_CONFIRMATION, MID_GF_BLOCKED
};
enum mid_gf_guard_result {
    MID_GF_GUARD_OK=0, MID_GF_GUARD_INVALID=-1,
    MID_GF_GUARD_WRONG_PHASE=-2, MID_GF_GUARD_RECOVERY_REQUIRED=-3
};
struct mid_gf_guard {
    enum mid_gf_guard_phase phase;
    struct mid_gf_layer_key layer;
    uint32_t owner, last_sequence, confirmed_front, candidate;
    unsigned width,height;
    enum mid_gf_format format;
};

/*
 * Counts are bounded before reading any arrays. The conservative research
 * policy accepts only even nonzero dimensions up to the reference 800x480,
 * the local ARGB1555 tag, and zero caller flags. Validated lists do not imply
 * the driver supports these requests. All input arrays must be valid storage
 * of the declared length. No allocation or mapping is attempted here.
 */
int mid_gf_validate_create(const struct mid_gf_create_request *);
int mid_gf_validate_stage(const struct mid_gf_layer_key *,
                           const struct mid_gf_surface_key *, size_t,
                           unsigned, unsigned, enum mid_gf_format);

/*
 * Start with a zero-initialized NEW guard. One candidate surface at a time;
 * the guard cannot be reset after an uncertain update. Calls are synchronous,
 * single-threaded, and the caller must not change public fields directly.
 * Sequence numbers must increase; they are a stale-evidence check, not a
 * hardware clock or an authentication mechanism.
 */
int mid_gf_guard_init(struct mid_gf_guard *, const struct mid_gf_layer_key *,
                      uint32_t owner, unsigned, unsigned, enum mid_gf_format);
int mid_gf_guard_prepare(struct mid_gf_guard *, const struct mid_gf_surface_key *,
                         const struct mid_gf_observation *);
int mid_gf_guard_finish_report(struct mid_gf_guard *, int wrapper_status,
                               unsigned independent_completion);
int mid_gf_guard_authorize_update(struct mid_gf_guard *,
                                  const struct mid_gf_observation *);
int mid_gf_guard_update_report(struct mid_gf_guard *, int wrapper_status);
int mid_gf_guard_confirm(struct mid_gf_guard *, const struct mid_gf_observation *);
int mid_gf_guard_cancel(struct mid_gf_guard *, const struct mid_gf_observation *);
int mid_gf_guard_uncertain(struct mid_gf_guard *);
#endif
