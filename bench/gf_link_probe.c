/*
 * Compile-and-link check only. This program has no graphics attachment,
 * device access, firmware changes, layer operations or phone transport.
 * The wrapper exists to force a real reference to the candidate API.
 * main does not call it; never run this artifact in the vehicle.
 */
#include "gf_contract.h"
#ifndef CIC_GF_HOST_LAYOUT_ONLY
#ifndef __QNXNTO__
#error QNX Neutrino target required
#endif
#if !defined(__sh__) && !defined(__SH4__)
#error SuperH target required
#endif
#endif

cic_gf_surface_info_t *cic_gf_get_info_link_reference(
    cic_gf_surface_t surface, cic_gf_surface_info_t *info)
{
    return gf_surface_get_info(surface, info);
}

int main(void)
{
    return 0;
}
