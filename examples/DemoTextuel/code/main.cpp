// DemoTextuel : un projet sans diagramme, écrit en C++ et en C. Ses fichiers se rangent dans des dossiers, et son main()
// est celui-ci.
//
//     DemoTextuel                      lit code/donnees/temperatures.csv
//     DemoTextuel mesures.csv 10       un autre fichier, et dix barres à l'histogramme
//
// Dans Filaire, ces arguments s'écrivent au-dessus de la console.

#include "affichage/console.h"
#include "affichage/histogramme.h"
#include "mesures/lecture.h"
#include "mesures/statistiques.h"

#include <cstdlib>
#include <exception>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

namespace {

void ligne(const char* nom, double valeur, const std::string& suite = "")
{
    std::cout << "  " << nom << std::fixed << std::setprecision(1) << std::setw(6) << valeur << " °C" << suite << "\n";
}

}  // namespace

int main(int argc, char* argv[])
{
    affichage::enUtf8();
    const std::string chemin = argc > 1 ? argv[1] : "code/donnees/temperatures.csv";
    const int barres = argc > 2 ? std::atoi(argv[2]) : 6;

    try {
        const std::vector<mesures::Releve> releves = mesures::lire(chemin);
        std::vector<double> valeurs;
        for (const mesures::Releve& releve : releves) valeurs.push_back(releve.valeur);
        const mesures::Resume resume = mesures::resumer(valeurs);

        std::cout << releves.size() << " relevés lus dans " << chemin << "\n\n";
        ligne("minimum    ", resume.minimum, " à " + releves[resume.rangDuMinimum].heure);
        ligne("maximum    ", resume.maximum, " à " + releves[resume.rangDuMaximum].heure);
        ligne("moyenne    ", resume.moyenne);
        ligne("écart type ", resume.ecartType);
        std::cout << "\n";
        histogramme(valeurs.data(), valeurs.size(), barres, 40);
    } catch (const std::exception& erreur) {
        std::cerr << erreur.what() << "\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
