/*
 * For the offline linker only: no graphics implementation.
 * This artificial provider aborts if ever called. Never install it,
 * package it with the client, or put it in a target library search path.
 */
#include "gf_contract.h"
#include <stdlib.h>

cic_gf_surface_info_t *gf_surface_get_info(
    cic_gf_surface_t surface, cic_gf_surface_info_t *info)
{
    (void)surface;
    (void)info;
    abort();
    return 0;
}
