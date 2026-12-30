#include "statistiques.h"

#include <algorithm>
#include <cmath>
#include <numeric>

namespace mesures {

Resume resumer(const std::vector<double>& valeurs)
{
    Resume resume;
    if (valeurs.empty()) return resume;

    const auto bornes = std::minmax_element(valeurs.begin(), valeurs.end());
    resume.minimum = *bornes.first;
    resume.maximum = *bornes.second;
    resume.rangDuMinimum = static_cast<std::size_t>(bornes.first - valeurs.begin());
    resume.rangDuMaximum = static_cast<std::size_t>(bornes.second - valeurs.begin());

    const double nombre = static_cast<double>(valeurs.size());
    resume.moyenne = std::accumulate(valeurs.begin(), valeurs.end(), 0.0) / nombre;
    double carres = 0;
    for (const double valeur : valeurs) carres += (valeur - resume.moyenne) * (valeur - resume.moyenne);
    resume.ecartType = std::sqrt(carres / nombre);
    return resume;
}

}  // namespace mesures
