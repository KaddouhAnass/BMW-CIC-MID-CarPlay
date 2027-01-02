#ifndef R02AZ_ALLOC_H
#define R02AZ_ALLOC_H
/* Instrument only compiled pinned decoder calls. Include stdlib before
 * defining function-like macros so system declarations are untouched. */
#include <stddef.h>
#include <stdlib.h>
void *r02az_alloc(size_t,unsigned,unsigned);
void r02az_free(void *,unsigned,unsigned);
#ifdef R02AZ_SITE
#define malloc(n) r02az_alloc((n),R02AZ_SITE,__LINE__)
#define free(p) r02az_free((p),R02AZ_SITE,__LINE__)
#endif
#endif
