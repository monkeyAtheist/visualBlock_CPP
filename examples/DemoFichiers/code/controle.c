/* controle.c : du C, compilé en C. */
#include "controle.h"

unsigned int fletcher16(const char* texte)
{
    unsigned int a = 0, b = 0;
    for (; *texte; ++texte) {
        a = (a + (unsigned char)*texte) % 255;
        b = (b + a) % 255;
    }
    return (b << 8) | a;
}
