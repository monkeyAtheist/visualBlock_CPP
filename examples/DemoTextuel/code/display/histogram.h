#pragma once

/* Cet en-tête est lu par du C (histogram.c) et par du C++ (main.cpp) : « extern "C" » donne aux deux le même nom à
   l'édition de liens. Sans lui, « histogram » serait introuvable. */

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Dessine une série dans la console : une barre par intervalle, la plus longue de « width » caractères. */
void histogram(const double *values, size_t count, int bins, int width);

#ifdef __cplusplus
}
#endif
