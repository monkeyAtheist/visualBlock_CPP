// Exemple de bibliothèque C++ utilisée par des blocs personnalisés.
// Tout fichier .h / .cpp placé dans le dossier « blocs » du projet est compilé avec le programme.
#pragma once

namespace geometry {

double hypotenuse(double a, double b);
void rectangle(double width, double height, double* area, double* perimeter);

}  // namespace geometry
