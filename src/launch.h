// launch.h — ce qui suit une compilation réussie : copier ce qu'elle a produit là où le projet le demande, puis le lancer.
//
// « Exécuter » lance le programme du projet. Une bibliothèque ne s'exécute pas seule : son projet peut nommer un programme
// cible (options.h, « run »), celui qui la charge — un banc de test, une application existante, python — et sa ligne de
// commande. Il trouve la DLL dans le PATH, où son dossier passe en tête, ou à côté de lui si le projet demande de l'y copier.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "process.h"
#include "workspace.h"

namespace fl {

// Ce que « Exécuter » lance.
struct RunPlan {
    Command command;                   // le programme, ses arguments, son dossier, ses variables d'environnement
    bool host = false;                 // un programme cible, et non celui du projet
    std::vector<std::string> notes;    // ce qu'il faut savoir avant : la DLL vient d'être copiée à côté de lui
    std::vector<OptionNote> warnings;  // ce qui l'empêchera sans doute de marcher : il est en 32 bits, et la DLL en 64
    std::string error;                 // rien ne peut être lancé, et pourquoi
    std::string errorKey;              // l'option en cause : « run.program », « run.dir »
};

// args : la ligne de commande donnée au lancement (« filaire run … -- », la console), à la place de celle du projet. À
// demander après la compilation : une étape a pu produire le programme cible, et la DLL se copie ici à côté de lui. dry : ne
// rien copier, pour seulement dire ce qui serait lancé.
RunPlan planRun(const PreparedBuild& build, const std::optional<std::vector<std::string>>& args = std::nullopt, bool dry = false);

// Où en est un projet, pour la page de ses options, sans rien écrire :
//   output    { path, name, usual, folder, exists, size, time } : ce qu'il produit (usual : le nom qu'il a d'office, sans
//             extension ; time : l'heure Unix de son fichier) ;
//   run       { line, dir, error } : ce qu'« Exécuter » lancerait ;
//   notes     [{ key, index, text }] : ce qui manque à ses options, dans l'un ou l'autre mode ;
//   commands  { dir, lines: [{ what, line }], error } : une ligne de commande de chaque sorte, pour ce mode et ce compilateur ;
//             absent sans compilateur (nul).
Json optionsReport(const Project& project, bool debug, const Toolchain* toolchain);

// Copie ce qui vient d'être produit dans le dossier que nomme le projet (« build.copy ») : le programme ou la DLL, avec les
// fichiers qui vont à côté ; une bibliothèque statique, avec son en-tête. Ce qui y est déjà, identique, n'est pas refait.
// said dit ce qui a été copié ; vide, rien ne l'a été. Faux, et pourquoi, si un fichier ne se laisse pas écrire.
bool deliver(const PreparedBuild& build, std::string& said, std::string& err);

// Ce que veut dire le code d'un programme que Windows n'a pas pu démarrer, ou que le système a arrêté : « Il lui manque une
// DLL… ». Vide s'il n'y a rien à en dire.
std::string explainExit(int code);

// Le processeur que demande un programme ou une bibliothèque : « 32 bits », « 64 bits », « ARM 64 bits ». Vide si le fichier
// ne le dit pas : un script, ou un programme .NET qui prend celui du poste.
std::string machineOf(const fs::path& file);

}  // namespace fl
