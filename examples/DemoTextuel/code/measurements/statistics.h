#pragma once

#include <cstddef>
#include <vector>

namespace measurements {

/// Ce qu'on retient d'une série.
struct Summary {
    double minimum = 0;
    double maximum = 0;
    double mean = 0;
    double deviation = 0;           // l'écart type
    std::size_t minimumIndex = 0;   // le rang du minimum dans la série
    std::size_t maximumIndex = 0;
};

/// Le résumé d'une série ; d'une série vide, des zéros.
Summary summarize(const std::vector<double>& values);

}  // namespace measurements
