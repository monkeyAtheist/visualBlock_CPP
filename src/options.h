// options.h — les options d'un projet : ce que « standard », « cstandard », « build » et « run » de project.json disent de
// sa compilation, de ce qu'elle produit et de son exécution. Toutes sont facultatives : un projet qui n'en dit rien se
// compile comme il l'a toujours fait, et son project.json reste au format qu'il avait.
//
//   "build": {
//     "name": "pilote64",                         le nom du fichier produit, sans extension (d'office : celui du projet)
//     "bits": "32",                               son architecture, « 32 » ou « 64 » (d'office : celle du compilateur)
//     "window": true,                             Windows : sans console (true) ou avec (false) ; d'office, selon l'IHM
//     "icon": "res/pilote.ico",                   Windows : l'icône du programme ou de la DLL
//     "version": { "number": "1.2.0", "product": …, "company": …, "description": …, "copyright": … },
//     "copy": "C:/Banc/plugins",                  où copier ce qui est produit
//     "files": ["data/cal.json", "x/*.dll"],      ce qui se copie à côté de ce qui est produit
//     "warnings", "werror", "optimize", "symbols" des choix (CompileOptions)
//     "defines", "includes", "libdirs", "libs", "flags", "cflags", "cxxflags", "ldflags"   des listes
//     "before": […], "after": […]                 des commandes, avant et après la compilation
//     "debug": { … }, "release": { … }            les choix et les listes d'un seul mode
//   },
//   "run": { "program": …, "args": …, "dir": …, "env": { "NOM": "valeur" }, "copy": true }
//
// Un chemin est relatif au dossier du projet, ou entier. Il peut nommer une variable d'environnement : %NOM% ou ${NOM}.
#pragma once

#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "json.h"
#include "util.h"

namespace fl {

// Ce qui règle le compilateur et l'éditeur de liens. Un projet le dit pour ses deux modes, puis, s'il le veut, pour un seul :
// un choix d'un mode remplace l'autre, une liste s'y ajoute.
struct CompileOptions {
    std::string warnings;                 // « none », « all », « extra », « strict » ; vide : ceux que le compilateur donne de lui-même
    std::optional<bool> werror;           // un avertissement arrête la compilation ; vide : non
    std::string optimize;                 // « 0 », « g », « 1 », « 2 », « 3 », « s », « fast » ; vide : 0 en Débogage, 2 en Optimisé
    std::string symbols;                  // « none », « normal », « full » ; vide : « normal » en Débogage, aucun en Optimisé
    std::vector<std::string> defines;     // « NOM » ou « NOM=valeur »
    std::vector<std::string> includes;    // dossiers d'en-têtes
    std::vector<std::string> libdirs;     // dossiers de bibliothèques
    std::vector<std::string> libs;        // bibliothèques : un nom (« user32 »), ou un fichier
    std::vector<std::string> flags;       // options du compilateur, pour le C et le C++
    std::vector<std::string> cflags;      // … pour le C seul
    std::vector<std::string> cxxflags;    // … pour le C++ seul
    std::vector<std::string> ldflags;     // options de l'édition de liens
};

// Ce que montre Windows dans les propriétés du fichier produit, onglet « Détails ».
struct VersionInfo {
    std::string number;        // « 1.2 », « 1.2.0.4 » : quatre nombres au plus
    std::string product;
    std::string company;
    std::string description;
    std::string copyright;
    bool empty() const { return number.empty() && product.empty() && company.empty() && description.empty() && copyright.empty(); }
};

struct ProjectOptions {
    std::string cstandard = "c11";        // la norme des fichiers C : « c89 » à « c23 »
    std::string name;                     // le nom de ce qui est produit ; vide : celui du projet
    std::string bits;                     // « 32 », « 64 » ; vide : ce que fait le compilateur (toolchainFor, toolchain.h)
    std::optional<bool> window;           // sans console sous Windows ; vide : sans, si le programme a une IHM
    std::string icon;
    VersionInfo version;
    std::string copy;                     // le dossier où copier ce qui est produit
    std::vector<std::string> files;       // les fichiers et les dossiers à copier à côté
    std::vector<std::string> before;      // les étapes d'avant la compilation, et d'après
    std::vector<std::string> after;
    CompileOptions both, debug, release;  // pour les deux modes, et pour chacun
    // L'exécution. Une DLL ne s'exécute pas seule : « program » est le programme qui la charge.
    std::string program;
    std::string args;                     // sa ligne de commande, telle qu'on l'a tapée
    std::string dir;                      // son dossier de travail ; vide : celui du projet, ou celui du programme cible
    std::vector<std::pair<std::string, std::string>> env;
    bool besideProgram = false;           // copier la DLL à côté de son programme cible

    // Les mêmes, telles que project.json les dit, remises en forme : « cstandard », « build », « run ». L'éditeur les lit.
    Json json = Json::object();

    CompileOptions forMode(bool debugMode) const;
};

// Les normes du C++ d'un projet : du C++17 au C++23 pour un diagramme, dont le code généré demande le C++17 ; à partir du
// C++11 pour un projet textuel.
bool isCppStandard(const std::string& standard, bool text);
// L'année d'une norme, « c++20 » : 20 ; « c11 » : 11 ; « c89 » : 89.
int standardYear(const std::string& standard);

// Lit les options d'un manifeste (project.json). Une clé inconnue, une valeur qui ne va pas sont écartées, et le disent
// dans warnings.
ProjectOptions readOptions(const Json& manifest, std::vector<std::string>& warnings);

// Change une option dans un manifeste. key : « build.name », « build.version.number », « build.debug.optimize », « run.args »,
// « cstandard »… value : le texte, le booléen, la liste ou, pour run.env, l'objet ; null, vide, ou ce qui vaut d'office la
// retire, et les objets vides avec elle. Faux, et pourquoi, si la clé ou la valeur ne va pas : le manifeste n'a pas changé.
bool setOption(Json& manifest, const std::string& key, const Json& value, std::string& err);

// Un manifeste dit-il des options ? Il est alors au format 3 : une version de Filaire qui ne les connaît pas le signale.
bool hasOptions(const Json& manifest);

// --- Les textes des options -----------------------------------------------------------------------------------------------------

// Une ligne de commande en arguments. Les espaces séparent ; des guillemets les gardent, où qu'ils s'ouvrent
// (--titre="un deux"), des apostrophes de même au début d'un argument ou après « = ». Rien d'autre n'a de sens : un « \ »
// reste un « \ », et « C:\banc\ » entre guillemets finit bien par lui.
std::vector<std::string> splitArguments(const std::string& line);

// Un texte où %NOM% et ${NOM} deviennent leur valeur : celle de more, sinon celle de l'environnement. Une variable qui
// n'existe pas reste telle quelle ; missing, s'il est donné, reçoit son nom.
using Variables = std::vector<std::pair<std::string, std::string>>;
std::string expandVariables(const std::string& text, const Variables& more, std::vector<std::string>* missing = nullptr);
// Une commande, telle que l'interpréteur du système la lit : les deux écritures y valent partout, et deviennent la sienne,
// %NOM% pour cmd, ${NOM} pour sh. C'est lui qui met les valeurs.
std::string shellVariables(const std::string& line, const Variables& more);

// Le chemin que dit une option : entier, ou relatif au dossier du projet. Rendu entier, sans « . » ni « .. ».
fs::path optionPath(const fs::path& projectDir, const std::string& text);
// Le même, vu du dossier de compilation (<projet>/build) : « vendor/include » donne « ../vendor/include ». Les lignes de
// commande d'un projet déplacé restent ainsi les mêmes.
std::string buildPath(const std::string& text);

// Le nom d'un fichier produit : celui d'un fichier, sans extension ni caractère que Windows refuse.
bool isOutputName(const std::string& name, std::string* why = nullptr);
// « 1.2 » : les quatre nombres 1, 2, 0, 0, chacun sous 65536.
bool parseVersion(const std::string& text, int numbers[4]);

// Les ressources de Windows d'un programme ou d'une DLL (gen/ressources.rc) : son icône, sous le nom que dit icon, et sa
// version. Que de l'ASCII : les accents s'y écrivent « \x00e9 », ce que windres et rc lisent de même.
bool hasResources(const ProjectOptions& options);
std::string resourceScript(const ProjectOptions& options, const std::string& file, bool dll, const std::string& icon);
// Le contenu d'une icône (.ico), tel quel ; celui d'une image PNG de 256 points de côté au plus devient celui d'une icône.
// Faux pour autre chose, et pourquoi : « n'est pas une icône (.ico) ni une image PNG ».
bool toIcon(std::string& data, std::string& why);

}  // namespace fl
