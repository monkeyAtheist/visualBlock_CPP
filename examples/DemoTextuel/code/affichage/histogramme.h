#pragma once

/* Cet en-tête est lu par du C (histogramme.c) et par du C++ (main.cpp) : « extern "C" » donne aux deux le même nom à
   l'édition de liens. Sans lui, « histogramme » serait introuvable. */

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Dessine une série dans la console : une barre par intervalle, la plus longue de « largeur » caractères. */
void histogramme(const double *valeurs, size_t nombre, int intervalles, int largeur);

#ifdef __cplusplus
}
#endif
