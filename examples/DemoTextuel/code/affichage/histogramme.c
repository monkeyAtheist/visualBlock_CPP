#include "histogramme.h"

#include <stdio.h>

enum { INTERVALLES_MAX = 40 };

static int dans_les_bornes(int valeur, int minimum, int maximum)
{
    return valeur < minimum ? minimum : valeur > maximum ? maximum : valeur;
}

void histogramme(const double *valeurs, size_t nombre, int intervalles, int largeur)
{
    int comptes[INTERVALLES_MAX] = {0};
    double bas, haut, pas;
    int plus_grand = 1;
    size_t k;
    int i;

    if (nombre == 0) return;
    intervalles = dans_les_bornes(intervalles, 1, INTERVALLES_MAX);

    bas = haut = valeurs[0];
    for (k = 1; k < nombre; ++k) {
        if (valeurs[k] < bas) bas = valeurs[k];
        if (valeurs[k] > haut) haut = valeurs[k];
    }
    pas = (haut - bas) / intervalles;

    for (k = 0; k < nombre; ++k) {
        i = pas > 0 ? dans_les_bornes((int)((valeurs[k] - bas) / pas), 0, intervalles - 1) : 0;
        if (++comptes[i] > plus_grand) plus_grand = comptes[i];
    }

    for (i = 0; i < intervalles; ++i) {
        const int longueur = comptes[i] * largeur / plus_grand;
        int n;
        printf("  %5.1f à %5.1f |", bas + i * pas, bas + (i + 1) * pas);
        for (n = 0; n < longueur; ++n) putchar('#');
        printf(" %d\n", comptes[i]);
    }
}
