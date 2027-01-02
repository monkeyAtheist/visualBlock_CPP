// Un programme écrit hors de Filaire, qui appelle la bibliothèque du projet DemoBibliotheque.
//
// Compilez d'abord le projet dans Filaire ; la bibliothèque et son en-tête sont dans build/bin. Puis, depuis ce dossier :
//
//   MinGW, avec la DLL          g++ caller.cpp -I../build/bin ../build/bin/libDemoBibliotheque.dll.a -o ../build/bin/caller.exe
//   MinGW, avec la .lib         g++ -static caller.cpp -I../build/bin ../build/bin/DemoBibliotheque.lib -o caller.exe
//   Linux, avec la .so          g++ caller.cpp -I../build/bin -L../build/bin -lDemoBibliotheque -Wl,-rpath,../build/bin -o caller
//   Linux, avec la .a           g++ caller.cpp -I../build/bin ../build/bin/libDemoBibliotheque.a -o caller
//
// L'en-tête dit aussi ce qu'il faut à Visual Studio.
#include <cstdio>

#include "DemoBibliotheque.h"

int main()
{
    const double measurements[] = {5.0, 5.125, 4.875, 5.25};

    // Un tableau reçu, un tableau rendu : la bibliothèque l'alloue, et le reprend par DemoBibliotheque_free.
    double* corrected = nullptr;
    size_t count = 0;
    if (DemoBibliotheque_Corriger(measurements, 4, 2.0, 0.5, &corrected, &count) != DEMOBIBLIOTHEQUE_OK) {
        std::printf("erreur : %s\n", DemoBibliotheque_last_error());
        return 1;
    }
    std::printf("corrigees :");
    for (size_t k = 0; k < count; ++k) std::printf(" %g", corrected[k]);
    std::printf("\n");

    // Des nombres rendus. Une sortie dont on n'a que faire se passe à NULL.
    double mean = 0, maximum = 0;
    if (DemoBibliotheque_Statistiques(corrected, count, &mean, nullptr, &maximum) != DEMOBIBLIOTHEQUE_OK) {
        std::printf("erreur : %s\n", DemoBibliotheque_last_error());
        return 1;
    }
    std::printf("moyenne = %g, maximum = %g\n", mean, maximum);
    DemoBibliotheque_free(corrected);

    // Une chaîne rendue, en UTF-8.
    char* text = nullptr;
    if (DemoBibliotheque_Libelle("U_alim", mean, &text) == DEMOBIBLIOTHEQUE_OK) std::printf("%s\n", text);
    DemoBibliotheque_free(text);

    // Une erreur levée par le VI : un code de retour, son code et son message.
    const int status = DemoBibliotheque_Statistiques(nullptr, 0, &mean, nullptr, nullptr);
    std::printf("serie vide : %d, erreur %d, %s\n", status, static_cast<int>(DemoBibliotheque_last_error_code()), DemoBibliotheque_last_error());
    return status == DEMOBIBLIOTHEQUE_ERROR ? 0 : 1;
}
