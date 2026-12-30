/* Offline compile/link-only workload: calculate bytes of framebuffer traffic
 * per second for one full pitched frame copy, in MiB/s. No GF calls, device
 * access, timing measurement, or target execution. */
double cic_gf_frame_mib_per_second(unsigned pitch_bytes,
                                   unsigned frame_height,
                                   double frames_per_second)
{
    return ((double)pitch_bytes * (double)frame_height *
            frames_per_second) / 1048576.0;
}
