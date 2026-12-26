#ifndef MID_GF_MEMORY_H
#define MID_GF_MEMORY_H
#include "mid_gf_guard.h"

/*
 * Offline RAM-only memory/lifetime policy. No vendor structures, GF calls,
 * mmap/munmap, hardware ownership, cache operations or device pointers are
 * obtained by this module. Caller must supply valid owned RAM objects and
 * correctly reported lengths for tests; real device mapping and independent
 * ownership/completion evidence remain separate, unimplemented prerequisites.
 * Raw surface-info fields are not sufficient evidence of a writable mapping.
 */
enum mid_mem_source { MID_MEM_UNVERIFIED=0, MID_MEM_WRAPPER_INFO=1,
                      MID_MEM_VERIFIED_EXTENT=2 };
struct mid_mem_desc {
    struct mid_gf_surface_key key;
    uint8_t *base;
    size_t map_bytes, pixel_offset, pitch;
    uint32_t generation;
    enum mid_mem_source source;
    unsigned writable;
};
struct mid_mem_layout {
    size_t row_bytes, active_extent, full_extent;
};
enum mid_mem_phase {
    MID_MEM_NEW=0, MID_MEM_UNBOUND, MID_MEM_BOUND, MID_MEM_WRITING,
    MID_MEM_SEALED, MID_MEM_RELEASE_AUTHORIZED, MID_MEM_RETIRED, MID_MEM_BLOCKED
};
struct mid_mem_guard {
    enum mid_mem_phase phase;
    struct mid_mem_desc staging;
    struct mid_mem_layout layout;
    uint32_t context;
    unsigned next_row;
};

/* Validate the complete padded rows, not just the last active byte.
 * Also validate the address arithmetic and 16-bit alignment. Results are
 * local policy limits, not an assertion of hardware pitch/format support.
 * On failure, output layout is left unchanged. */
int mid_mem_validate(const struct mid_mem_desc *, struct mid_mem_layout *);
/* Require matching format, geometry, device/display keys, different surface
 * tokens and disjoint entire mapping intervals. Front may be read-only. */
int mid_mem_validate_pair(const struct mid_mem_desc *, const struct mid_mem_desc *);
/* Start with a zero-initialized, never used guard. Single-threaded caller
 * contract, never change public fields directly; no reset of blocked/retired
 * instances, remapping or reattaching in this model. */
int mid_mem_init(struct mid_mem_guard *, const struct mid_mem_desc *front,
                   const struct mid_mem_desc *staging);
int mid_mem_bind_report(struct mid_mem_guard *, uint32_t generation, uint32_t context,
                        int wrapper_status, unsigned binding_independently_verified);
int mid_mem_begin(struct mid_mem_guard *, uint32_t generation,
                  unsigned privately_owned);
/* Copy sequential complete active rows, never padding. Source must be a
 * valid separate RAM object; source and entire destination map cannot overlap.
 * A failed argument check performs no writes. Generation mismatch blocks.
 */
int mid_mem_write_rows(struct mid_mem_guard *, uint32_t generation,
                       unsigned first, unsigned rows, const uint8_t *src,
                       size_t src_pitch, size_t src_bytes);
int mid_mem_seal_report(struct mid_mem_guard *, uint32_t generation,
                        int wrapper_status, unsigned independently_complete);
int mid_mem_unbind_report(struct mid_mem_guard *, uint32_t generation,
                          uint32_t context, int wrapper_status,
                          unsigned all_context_caches_independently_cleared);
int mid_mem_authorize_release(struct mid_mem_guard *, uint32_t generation,
                               unsigned independently_not_displayed_or_pending);
/* A wrapper/void return is never sufficient confirmation. This is a model,
 * not a release function. The actual unmap/free belongs to a future adapter. */
int mid_mem_release_report(struct mid_mem_guard *, uint32_t generation,
                            unsigned independently_released);
int mid_mem_invalidate(struct mid_mem_guard *);
#endif
