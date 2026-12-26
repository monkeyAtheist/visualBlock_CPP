// mesures.cpp : écrit à la main, compilé et lié avec le code que Filaire génère.
#include "mesures.h"

#include <algorithm>
#include <sstream>

#include "vi_Carre.h"  // le VI « Carre » : void vi_Carre(double x, double& y)

namespace mesures {

double moyenne(const std::vector<double>& valeurs)
{
    if (valeurs.empty()) return 0.0;
    double somme = 0.0;
    for (const double v : valeurs) somme += v;
    return somme / static_cast<double>(valeurs.size());
}

void normaliser(std::vector<double>& valeurs, double maximum)
{
    if (valeurs.empty()) return;
    const auto bornes = std::minmax_element(valeurs.begin(), valeurs.end());
    const double bas = *bornes.first;
    const double etendue = *bornes.second - bas;
    for (double& v : valeurs) v = etendue > 0.0 ? (v - bas) / etendue * maximum : 0.0;
}

double energie(const std::vector<double>& valeurs)
{
    double somme = 0.0;
    for (const double v : valeurs) {
        double carre = 0.0;
        vi_Carre(v, carre);
        somme += carre;
    }
    return somme;
}

std::string resume(const std::string& nom, const std::vector<double>& valeurs)
{
    std::ostringstream texte;
    texte << nom << " : " << valeurs.size() << " valeurs, moyenne " << moyenne(valeurs);
    return texte.str();
}

}  // namespace mesures
