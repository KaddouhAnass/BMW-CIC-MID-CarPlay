#ifndef CIC_GF_CONTRACT_H
#define CIC_GF_CONTRACT_H

/*
 * Narrow, research-only declaration derived from the R02Q observed ABI.
 * It intentionally does not supply vendor GF headers or driver interfaces.
 * Use only on the fingerprinted reference and only after target checks.
 */
#include <stddef.h>
#include <stdint.h>

typedef struct cic_gf_opaque_surface *cic_gf_surface_t;

typedef struct cic_gf_surface_info {
    uint32_t sid;
    int32_t width;
    int32_t height;
    uint32_t pixel_format;
    uint32_t pitch_bytes;
    void *virtual_address;
    /* Two observed little-endian words; avoid SH4 uint64_t tail padding. */
    uint32_t physical_address[2];
    uint32_t palette_count;
    const void *palette;
    uint32_t flags;
    /* Conservative extra storage totaling 68 bytes, not a verified vendor sizeof.
       R02Q confirmed only the first 44 written bytes. */
    uint32_t reserved[6];
} cic_gf_surface_info_t;

#define CIC_GF_CHECK(name, predicate) typedef char cic_gf_check_##name[(predicate) ? 1 : -1]
CIC_GF_CHECK(pointer_width, sizeof(void*) == 4);
CIC_GF_CHECK(storage_size, sizeof(cic_gf_surface_info_t) == 68);
CIC_GF_CHECK(sid, offsetof(cic_gf_surface_info_t, sid) == 0);
CIC_GF_CHECK(width, offsetof(cic_gf_surface_info_t, width) == 4);
CIC_GF_CHECK(height, offsetof(cic_gf_surface_info_t, height) == 8);
CIC_GF_CHECK(pixel_format, offsetof(cic_gf_surface_info_t, pixel_format) == 12);
CIC_GF_CHECK(pitch, offsetof(cic_gf_surface_info_t, pitch_bytes) == 16);
CIC_GF_CHECK(vaddr, offsetof(cic_gf_surface_info_t, virtual_address) == 20);
CIC_GF_CHECK(paddr, offsetof(cic_gf_surface_info_t, physical_address) == 24);
CIC_GF_CHECK(palette_count, offsetof(cic_gf_surface_info_t, palette_count) == 32);
CIC_GF_CHECK(palette, offsetof(cic_gf_surface_info_t, palette) == 36);
CIC_GF_CHECK(flags, offsetof(cic_gf_surface_info_t, flags) == 40);
#undef CIC_GF_CHECK

extern cic_gf_surface_info_t *gf_surface_get_info(
    cic_gf_surface_t surface, cic_gf_surface_info_t *info);

#endif
