#ifndef MID_PRESENTER_H
#define MID_PRESENTER_H
#include "mid_bands.h"

/*
 * Abstract, synchronous staging-surface transaction. This is NOT the QNX GF
 * ABI. Implementations must obey these contracts before being used.
 * begin: 0 owns private staging; nonzero means no ownership was acquired.
 * write: copy/consume rows before return; never retain data pointer.
 * commit: 0 publishes exactly one complete frame and releases transaction;
 *         nonzero publishes nothing, ownership remains for abort.
 * abort: 0 discards staging and releases transaction with prior front intact;
 *        nonzero means recovery is uncertain; presenter latches blocked.
 * cancelled: optional pure cooperative check; nonzero requests abort.
 * No callback may modify input or scratch, touch another owner's surface,
 * or reinitialize presenter. No cross-thread access or asynchronous guarantee.
 */
struct mid_surface_ops {
    int (*begin)(void *, unsigned width, unsigned height);
    int (*write)(void *, unsigned first_row, unsigned rows,
                 const uint8_t *, size_t pitch);
    int (*commit)(void *);
    int (*abort)(void *);
    int (*cancelled)(void *);
};
struct mid_presenter {
    struct mid_surface_ops ops;
    void *context;
    unsigned busy, blocked;
};
enum mid_present_result {
    MID_PRESENT_OK=0, MID_PRESENT_INVALID=-1, MID_PRESENT_BUSY=-2,
    MID_PRESENT_CANCELLED=-3, MID_PRESENT_BEGIN_FAILED=-4,
    MID_PRESENT_WRITE_FAILED=-5, MID_PRESENT_COMMIT_FAILED=-6,
    MID_PRESENT_RECOVERY_REQUIRED=-7
};
/* Initialize a new presenter once, never reset an active or blocked one.
 * Recovery from a blocked state belongs to a separately validated backend.
 */
int mid_presenter_init(struct mid_presenter *, const struct mid_surface_ops *, void *);
int mid_present_frame(struct mid_presenter *, struct mid_plane y,
    struct mid_plane u, struct mid_plane v, unsigned width, unsigned height,
    enum mid_matrix matrix, unsigned band_rows, uint8_t *scratch,
    size_t scratch_len);
#endif
