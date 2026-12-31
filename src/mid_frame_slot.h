#ifndef MID_FRAME_SLOT_H
#define MID_FRAME_SLOT_H
#include <stddef.h>
#include <stdint.h>

/* Caller-owned private RAM, no mappings, GF, threads or borrowed pointers
 * retained. One fixed-size decoded frame. Independent scheduler policy
 * must authorize each operation; this slot does not establish hardware
 * ownership or permit physical release. Serialized, non-reentrant. */
enum mid_slot_phase { MID_SLOT_IDLE, MID_SLOT_EMPTY, MID_SLOT_WAITING, MID_SLOT_ACTIVE, MID_SLOT_BLOCKED };
enum mid_slot_result { MID_SLOT_OK=0,MID_SLOT_ARGUMENT=-1,MID_SLOT_STALE=-2,MID_SLOT_STATE=-3,MID_SLOT_UNCERTAIN=-4 };
struct mid_frame_slot {
    uint8_t *data;
    size_t bytes;
    uint32_t epoch,id,last_id;
    enum mid_slot_phase phase;
};
/* Init only an independently new/quiescent object with disjoint storage.
 * Store copies synchronously; source must not overlap storage or object.
 * No replacement without explicit matching waiting-frame discard.
 * Active data is read-only to caller and stays protected until proof. */
int mid_slot_init(struct mid_frame_slot *,uint8_t *,size_t);
int mid_slot_begin(struct mid_frame_slot *,uint32_t epoch);
int mid_slot_store(struct mid_frame_slot *,uint32_t epoch,uint32_t id,const uint8_t *source,size_t bytes);
int mid_slot_discard(struct mid_frame_slot *,uint32_t epoch,uint32_t id);
int mid_slot_take(struct mid_frame_slot *,uint32_t epoch,uint32_t id);
int mid_slot_retire(struct mid_frame_slot *,uint32_t epoch,uint32_t id,unsigned independently_retired);
int mid_slot_close(struct mid_frame_slot *,uint32_t epoch);
#endif
