#pragma once

#include <string>
#include <vector>

namespace measurements {

/// Une ligne du fichier : l'heure, telle qu'elle y est écrite, et la valeur.
struct Reading {
    std::string time;
    double value = 0;
};

/// Les relevés d'un fichier CSV : « heure;valeur », sous une ligne de titres. Les décimales suivent un point ou une virgule.
/// Lève std::runtime_error si le fichier ne s'ouvre pas, s'il est vide, ou à la première ligne qui ne se lit pas.
std::vector<Reading> read(const std::string& path);

}  // namespace measurements
