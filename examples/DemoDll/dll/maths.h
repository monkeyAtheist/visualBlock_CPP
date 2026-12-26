/* maths.h — les fonctions mathématiques de la bibliothèque C : msvcrt.dll sous Windows, libm.so.6 sous Linux. */

/* x élevé à la puissance y. */
double pow(double x, double y);

/* La racine carrée de x. */
double sqrt(double x);

/* Sépare x en une mantisse, dans [0,5 ; 1[, et une puissance de deux : x = mantisse × 2^exponent.
   exponent est un int* : une sortie du bloc. */
double frexp(double x, int* exponent);

/* L'entier immédiatement inférieur ou égal à x. */
double floor(double x);
