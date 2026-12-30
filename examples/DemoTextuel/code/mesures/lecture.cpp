#include "lecture.h"

#include <fstream>
#include <sstream>
#include <stdexcept>

namespace mesures {

std::vector<Releve> lire(const std::string& chemin)
{
    std::ifstream fichier(chemin);
    if (!fichier) throw std::runtime_error("Le fichier « " + chemin + " » ne s'ouvre pas.");

    std::vector<Releve> releves;
    std::string texte;
    std::getline(fichier, texte);   // les titres des colonnes
    for (int numero = 2; std::getline(fichier, texte); ++numero) {
        if (!texte.empty() && texte.back() == '\r') texte.pop_back();   // un fichier de Windows, lu ailleurs
        if (texte.empty()) continue;

        const std::string::size_type coupe = texte.find(';');
        std::string nombre = coupe == std::string::npos ? "" : texte.substr(coupe + 1);
        const std::string::size_type virgule = nombre.find(',');
        if (virgule != std::string::npos) nombre[virgule] = '.';

        Releve releve;
        releve.heure = texte.substr(0, coupe);
        std::istringstream lecture(nombre);
        if (!(lecture >> releve.valeur)) throw std::runtime_error(chemin + ", ligne " + std::to_string(numero) + " : « " + texte + " » n'est pas un relevé.");
        releves.push_back(releve);
    }
    if (releves.empty()) throw std::runtime_error("Le fichier « " + chemin + " » n'a aucun relevé.");
    return releves;
}

}  // namespace mesures
