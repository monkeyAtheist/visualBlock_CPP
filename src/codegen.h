// codegen.h — génération du code C++ à partir d'un projet analysé.
//
// Règles :
//   - un VI devient une fonction « void vi_<Nom>(entrées..., sorties&...) », dans vi_<Nom>.h / .cpp ;
//   - une variable d'entrée est un paramètre, une variable de sortie un paramètre par référence, une
//     variable locale une variable déclarée en tête de fonction, une variable globale une variable de
//     l'espace de noms flg (fl_globals.h / .cpp), une constante du projet un « inline constexpr » du
//     même espace de noms ; une lecture en prend la valeur, une écriture l'affecte ;
//   - un sous-VI devient un appel de cette fonction ;
//   - chaque bloc devient une variable locale (ou des instructions), dans l'ordre du flot de données ;
//   - une boucle devient un « for », une condition un « if / else » ; un registre à décalage ou un
//     tunnel de sortie devient une variable déclarée juste avant la structure ;
//   - le VI principal reçoit un main.cpp : entrées lues sur la ligne de commande, sorties affichées.
#pragma once

#include <string>
#include <vector>

#include "analysis.h"
#include "model.h"

namespace fl {

struct GeneratedFile {
    std::string name;      // relatif au dossier build/gen
    std::string content;
};

struct GeneratedProject {
    std::vector<GeneratedFile> files;
    std::vector<std::string> sources;       // .cpp générés, relatifs à build/gen
    std::string exeName;                    // nom de l'exécutable, sans extension
};

// En-tête et source d'un VI. Le VI doit être sans erreur (ViAnalysis::ok).
std::vector<GeneratedFile> generateVi(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);

// fl_globals.h et fl_globals.cpp : les variables globales et les constantes du projet.
std::vector<GeneratedFile> generateGlobals(const Project& project, const ProjectAnalysis& analysis);

// main.cpp exécutant le VI indiqué.
GeneratedFile generateMain(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);

// Tout le nécessaire pour compiler le VI principal du projet. Échoue si le VI principal ou l'un
// des VI qu'il appelle contient des erreurs.
bool generateProject(const Project& project, const ProjectAnalysis& analysis, GeneratedProject& out, std::string& err);

// Nom d'exécutable dérivé du nom du projet.
std::string executableName(const Project& project);

}  // namespace fl
