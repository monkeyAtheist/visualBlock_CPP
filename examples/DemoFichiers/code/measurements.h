// measurements.h : chaque fonction déclarée ici devient un bloc de la famille « Fichiers C/C++ ».
#pragma once

#include <string>
#include <vector>

namespace measurements {

// La moyenne des valeurs ; 0 s'il n'y en a pas.
double average(const std::vector<double>& values);

// Ramène les valeurs entre 0 et maximum. Une référence se lit et s'écrit : une entrée et une sortie.
void normalize(std::vector<double>& values, double maximum = 1.0);

// La somme des carrés, chacun calculé par le VI « Carre » du projet.
double energy(const std::vector<double>& values);

// Une phrase à afficher.
std::string summary(const std::string& name, const std::vector<double>& values);

}  // namespace measurements
