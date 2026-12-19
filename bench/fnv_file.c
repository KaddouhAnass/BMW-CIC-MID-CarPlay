/* Host fixture comparison helper. FNV-1a32, not cryptographic integrity. */
#include <stdio.h>
#include <stdint.h>
int main(int argc,char **argv){
    unsigned char b[32768];size_t n,i;uint32_t h=2166136261u;FILE *f;
    if(argc!=2||(f=fopen(argv[1],"rb"))==NULL)return 2;
    while((n=fread(b,1,sizeof b,f))!=0)for(i=0;i<n;i++)h=(h^b[i])*16777619u;
    if(ferror(f)){fclose(f);return 3;}
    fclose(f);printf("%08lx\n",(unsigned long)h);return 0;
}
