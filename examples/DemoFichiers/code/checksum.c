/* checksum.c : du C, compilé en C. */
#include "checksum.h"

unsigned int fletcher16(const char* text)
{
    unsigned int a = 0, b = 0;
    for (; *text; ++text) {
        a = (a + (unsigned char)*text) % 255;
        b = (b + a) % 255;
    }
    return (b << 8) | a;
}
