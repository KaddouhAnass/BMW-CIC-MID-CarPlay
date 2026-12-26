#ifndef R02Y_RAM_MODEL_H
#define R02Y_RAM_MODEL_H
#include "../src/mid_gf_pipeline.h"

/* Independent test-model state; not an implementation of GF. The fake
 * service may fail before OR after a state mutation. No actual allocation
 * or pointer release happens in model actions. */
struct r02y_model {
    struct mid_mem_desc front,stage;
    struct mid_gf_layer_key layer;
    uint32_t owner,lease,seq,front_token,tag,original_tag,candidate_tag,frame,context;
    unsigned priority,pending,reconciled,marked_complete,bound,mapped;
    unsigned binds,updates,restores,unbinds,releases;
};
void r02y_model_init(struct r02y_model *,const struct mid_mem_desc *,
                     const struct mid_mem_desc *,uint32_t frame,uint32_t lease);
struct mid_sync_observation r02y_observe(struct r02y_model *);
struct mid_sync_completion r02y_completion(const struct r02y_model *);
int r02y_bind(struct r02y_model *,const struct mid_gf_pipeline *);
int r02y_finish(struct r02y_model *,const struct mid_gf_pipeline *);
int r02y_update(struct r02y_model *,const struct mid_gf_pipeline *,unsigned apply);
int r02y_restore(struct r02y_model *,const struct mid_gf_pipeline *,unsigned apply);
int r02y_unbind(struct r02y_model *,const struct mid_gf_pipeline *,unsigned apply);
int r02y_release(struct r02y_model *,const struct mid_gf_pipeline *,unsigned apply);
#endif
