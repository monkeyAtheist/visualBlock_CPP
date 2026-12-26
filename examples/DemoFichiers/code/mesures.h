// mesures.h : chaque fonction déclarée ici devient un bloc de la famille « Fichiers C/C++ ».
#pragma once

#include <string>
#include <vector>

namespace mesures {

// La moyenne des valeurs ; 0 s'il n'y en a pas.
double moyenne(const std::vector<double>& valeurs);

// Ramène les valeurs entre 0 et maximum. Une référence se lit et s'écrit : une entrée et une sortie.
void normaliser(std::vector<double>& valeurs, double maximum = 1.0);

// La somme des carrés, chacun calculé par le VI « Carre » du projet.
double energie(const std::vector<double>& valeurs);

// Une phrase à afficher.
std::string resume(const std::string& nom, const std::vector<double>& valeurs);

}  // namespace mesures
