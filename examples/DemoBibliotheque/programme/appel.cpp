// Un programme écrit hors de Filaire, qui appelle la bibliothèque du projet DemoBibliotheque.
//
// Compilez d'abord le projet dans Filaire ; la bibliothèque et son en-tête sont dans build/bin. Puis, depuis ce dossier :
//
//   MinGW, avec la DLL          g++ appel.cpp -I../build/bin ../build/bin/libDemoBibliotheque.dll.a -o ../build/bin/appel.exe
//   MinGW, avec la .lib         g++ -static appel.cpp -I../build/bin ../build/bin/DemoBibliotheque.lib -o appel.exe
//   Linux, avec la .so          g++ appel.cpp -I../build/bin -L../build/bin -lDemoBibliotheque -Wl,-rpath,../build/bin -o appel
//   Linux, avec la .a           g++ appel.cpp -I../build/bin ../build/bin/libDemoBibliotheque.a -o appel
//
// L'en-tête dit aussi ce qu'il faut à Visual Studio.
#include <cstdio>

#include "DemoBibliotheque.h"

int main()
{
    const double mesures[] = {5.0, 5.125, 4.875, 5.25};

    // Un tableau reçu, un tableau rendu : la bibliothèque l'alloue, et le reprend par DemoBibliotheque_free.
    double* corrigees = nullptr;
    size_t nombre = 0;
    if (DemoBibliotheque_Corriger(mesures, 4, 2.0, 0.5, &corrigees, &nombre) != DEMOBIBLIOTHEQUE_OK) {
        std::printf("erreur : %s\n", DemoBibliotheque_last_error());
        return 1;
    }
    std::printf("corrigees :");
    for (size_t k = 0; k < nombre; ++k) std::printf(" %g", corrigees[k]);
    std::printf("\n");

    // Des nombres rendus. Une sortie dont on n'a que faire se passe à NULL.
    double moyenne = 0, maximum = 0;
    if (DemoBibliotheque_Statistiques(corrigees, nombre, &moyenne, nullptr, &maximum) != DEMOBIBLIOTHEQUE_OK) {
        std::printf("erreur : %s\n", DemoBibliotheque_last_error());
        return 1;
    }
    std::printf("moyenne = %g, maximum = %g\n", moyenne, maximum);
    DemoBibliotheque_free(corrigees);

    // Une chaîne rendue, en UTF-8.
    char* texte = nullptr;
    if (DemoBibliotheque_Libelle("U_alim", moyenne, &texte) == DEMOBIBLIOTHEQUE_OK) std::printf("%s\n", texte);
    DemoBibliotheque_free(texte);

    // Une erreur levée par le VI : un code de retour, son code et son message.
    const int rendu = DemoBibliotheque_Statistiques(nullptr, 0, &moyenne, nullptr, nullptr);
    std::printf("serie vide : %d, erreur %d, %s\n", rendu, static_cast<int>(DemoBibliotheque_last_error_code()), DemoBibliotheque_last_error());
    return rendu == DEMOBIBLIOTHEQUE_ERROR ? 0 : 1;
}
