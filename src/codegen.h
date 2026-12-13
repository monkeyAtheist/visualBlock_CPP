// codegen.h — génération du code C++ à partir d'un projet analysé.
//
// Règles :
//   - un VI devient une fonction « void vi_<Nom>(entrées..., sorties&...) », dans vi_<Nom>.h / .cpp ;
//   - une variable d'entrée est un paramètre, une variable de sortie un paramètre par référence, une
//     variable locale une variable déclarée en tête de fonction, une variable globale une variable de
//     l'espace de noms flg (fl_globals.h / .cpp), une constante du projet un « inline constexpr » du
//     même espace de noms ; une lecture en prend la valeur, une écriture l'affecte ;
//   - un sous-VI devient un appel de cette fonction ;
//   - un nœud de code C++ devient une fonction du fichier, « code_<nœud> », dont les paramètres sont
//     ses broches et le corps son texte, et un appel de cette fonction (voir emitCode) ;
//   - chaque bloc devient une variable locale (ou des instructions), dans l'ordre du flot de données ;
//   - une boucle devient un « for », une condition un « if / else » ; un registre à décalage ou un
//     tunnel de sortie devient une variable déclarée juste avant la structure ;
//   - le VI principal reçoit un main.cpp : entrées lues sur la ligne de commande, sorties affichées.
#pragma once

#include <map>
#include <string>
#include <utility>
#include <vector>

#include "analysis.h"
#include "model.h"

namespace fl {

// Repère dans un fichier généré : ce qui commence à cette ligne vient de ce nœud. Les repères d'un
// fichier sont rangés par ligne ; ils servent à rendre au bloc une erreur du compilateur.
struct SourceMark {
    int line = 0;          // à partir de 1
    std::string node;
    // Texte d'un nœud de code C++, recopié à partir de cette ligne : son nombre de lignes, et les
    // espaces ajoutées devant chacune. Zéro pour le commentaire qui précède un bloc.
    int textLines = 0;
    int indent = 0;
};

struct GeneratedFile {
    std::string name;      // relatif au dossier build/gen
    std::string content;
    std::string vi;        // VI dont ce fichier est le code ; vide pour les autres fichiers
    std::vector<SourceMark> marks;

    GeneratedFile() = default;
    GeneratedFile(std::string fileName, std::string text) : name(std::move(fileName)), content(std::move(text)) {}
};

// D'où vient la ligne d'un fichier généré.
struct SourcePlace {
    std::string vi;        // vide : le fichier n'est pas le code d'un VI
    std::string node;      // vide : la ligne ne vient d'aucun nœud (inclusions, signature)
    int line = 0;          // nœud de code C++ : ligne de son texte, à partir de 1 ; 0 hors de son texte
    int column = 0;
};

struct GeneratedProject {
    std::vector<GeneratedFile> files;
    std::vector<std::string> sources;       // .cpp générés, relatifs à build/gen
    std::string exeName;                    // nom de l'exécutable, sans extension
};

// En-tête et source d'un VI. Le VI doit être sans erreur (ViAnalysis::ok).
// values, s'il est donné (0.20, pour la fiche d'un fil dans l'éditeur), reçoit l'expression C++ de
// chaque valeur du VI telle que le code l'écrit : « nœud.broche » pour une sortie (ou ce qui sort d'une
// structure), « nœud:broche » pour ce qu'une structure donne à ses cadres.
std::vector<GeneratedFile> generateVi(const Project& project, const ProjectAnalysis& analysis, const std::string& viName,
                                      std::map<std::string, std::string>* values = nullptr);

// fl_globals.h et fl_globals.cpp : les variables globales et les constantes du projet.
std::vector<GeneratedFile> generateGlobals(const Project& project, const ProjectAnalysis& analysis);
// fl_macros.h : les macros du projet (0.25), incluses par chaque VI quand le projet en a.
GeneratedFile generateMacros(const Project& project);

// main.cpp exécutant le VI indiqué.
GeneratedFile generateMain(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);

// Tout le nécessaire pour compiler le VI principal du projet. Échoue si le VI principal ou l'un
// des VI qu'il appelle contient des erreurs.
bool generateProject(const Project& project, const ProjectAnalysis& analysis, GeneratedProject& out, std::string& err);

// Rend à son nœud la ligne « line » (à partir de 1) du fichier généré « file », nommé comme le
// compilateur le nomme : seul compte le nom, sans les dossiers.
SourcePlace locate(const GeneratedProject& generated, const std::string& file, int line, int column);

// Nom d'exécutable dérivé du nom du projet.
std::string executableName(const Project& project);

}  // namespace fl
