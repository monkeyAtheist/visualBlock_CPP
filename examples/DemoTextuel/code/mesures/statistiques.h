#pragma once

#include <cstddef>
#include <vector>

namespace mesures {

/// Ce qu'on retient d'une série.
struct Resume {
    double minimum = 0;
    double maximum = 0;
    double moyenne = 0;
    double ecartType = 0;
    std::size_t rangDuMinimum = 0;
    std::size_t rangDuMaximum = 0;
};

/// Le résumé d'une série ; d'une série vide, des zéros.
Resume resumer(const std::vector<double>& valeurs);

}  // namespace mesures
