#ifndef MID_BANDS_H
#define MID_BANDS_H
#include "mid_frame.h"

/* Synchronous sink: consumes exactly rows*pitch bytes before returning.
 * Data is tightly packed LE ARGB1555; scratch is reused on the next call.
 * No pointer may be retained. On sink failure, earlier bands may have
 * been consumed. Real presentation requires separate transactional
 * surface ownership and a final commit; this API performs neither.
 */
typedef int (*mid_band_sink)(void *context, unsigned first_row,
    unsigned rows, const uint8_t *data, size_t pitch);

enum mid_band_result {
    MID_BAND_OK = 0, MID_BAND_INVALID = -1, MID_BAND_SINK_FAILED = -2
};

/* Same geometry/bounds preflight as render, with no sink or writes. */
int mid_validate_bands(struct mid_plane y, struct mid_plane u,
    struct mid_plane v, unsigned width, unsigned height,
    enum mid_matrix matrix, unsigned band_rows, const uint8_t *scratch,
    size_t scratch_len);

/* Convert a whole YUV420P frame using an even-height scratch band.
 * Validate all geometry and input bounds before invoking the sink.
 * Uses the R01 reference kernel, avoiding per-band LUT initialization.
 * Scratch and input planes must not overlap. Sink must not modify inputs.
 */
int mid_render_bands(struct mid_plane y, struct mid_plane u,
    struct mid_plane v, unsigned width, unsigned height,
    enum mid_matrix matrix, unsigned band_rows, uint8_t *scratch,
    size_t scratch_len, mid_band_sink sink, void *context);

#endif
