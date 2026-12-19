#ifndef R02E_IO_H
#define R02E_IO_H
#include <stddef.h>
/* Writes exactly n bytes on success to stdout; never accesses a device. */
int r02e_write(const void *data, size_t n);
#endif
