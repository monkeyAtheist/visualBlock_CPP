// Exemple de bibliothèque C++ utilisée par des blocs personnalisés.
// Tout fichier .h / .cpp placé dans le dossier « blocs » du projet est compilé avec le programme.
#pragma once

namespace geometrie {

double hypotenuse(double a, double b);
void rectangle(double largeur, double hauteur, double* aire, double* perimetre);

}  // namespace geometrie
