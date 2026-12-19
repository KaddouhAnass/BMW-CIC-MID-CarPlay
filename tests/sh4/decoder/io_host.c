#include "io.h"
#include <errno.h>
#include <unistd.h>
int r02e_write(const void *p, size_t n)
{
    const unsigned char *b=p;
    while(n) {
        ssize_t k=write(STDOUT_FILENO,b,n);
        if(k<0 && errno==EINTR) continue;
        if(k<=0 || (size_t)k>n) return -1;
        b+=k; n-=(size_t)k;
    }
    return 0;
}
