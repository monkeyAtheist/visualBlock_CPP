#include "geometrie.h"

#include <cmath>

namespace geometrie {

double hypotenuse(double a, double b)
{
    return std::sqrt(a * a + b * b);
}

void rectangle(double largeur, double hauteur, double* aire, double* perimetre)
{
    *aire = largeur * hauteur;
    *perimetre = 2.0 * (largeur + hauteur);
}

}  // namespace geometrie
