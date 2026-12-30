/* Offline calculation of payload bandwidth for a hypothetical byte count
 * and sample rate, in MiB/s. No USB or clock calls, no measured throughput.
 * A genuine SH4 arithmetic object also ensures we do not infer e_flags
 * from compiler options: inspect the emitted ELF instead.
 */
double cic_usb_mib_per_second(unsigned payload_bytes,
                              double records_per_second)
{
    return ((double)payload_bytes * records_per_second) / 1048576.0;
}
