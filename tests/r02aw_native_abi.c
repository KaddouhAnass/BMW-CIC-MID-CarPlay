/* Compile-only ABI gate. No target code is executed by this check. */
#include <stdint.h>
#include <stddef.h>
#include <sys/platform.h>
#if !defined(__QNXNTO__) || !defined(__SH4__) || !defined(__LITTLEENDIAN__)
#error Expected QNX Neutrino SH4 little endian
#endif
typedef char aw_pointer32[(sizeof(void*)==4)?1:-1];
typedef char aw_size32[(sizeof(size_t)==4)?1:-1];
typedef char aw_uint32[(sizeof(uint32_t)==4)?1:-1];
typedef char aw_uint16[(sizeof(uint16_t)==2)?1:-1];
typedef char aw_uint8[(sizeof(uint8_t)==1)?1:-1];
/* The compiler may emit lower SH subtype for an object without instructions.
 * The actual linked ELF is audited independently; no flags are patched. */
