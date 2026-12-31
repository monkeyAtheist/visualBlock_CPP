// textproject.h — un projet purement textuel : du C et du C++ écrits à la main, sans diagramme.
//
// project.json le dit (« kind » : « text », format 3). Tout est dans code/ et ses sous-dossiers (codefiles.h), le main compris ;
// rien n'en est généré, sauf une petite source, fl_console.cpp, qui rend sa sortie immédiate quand c'est l'éditeur qui lance
// le programme. Le reste de l'outil — compilation, objets repris, exécution, erreurs rendues à leur ligne — est le même.
//
// Il peut avoir une IHM, dessinée comme celle d'un projet à diagrammes : codeui.h dit ce qui en est écrit, et ui.h, l'en-tête par
// lequel son code la conduit.
//
// « exclude » (project.json) nomme les sources que le programme laisse de côté : un fichier, ou un dossier entier.
#pragma once

#include <string>
#include <utility>
#include <vector>

#include "analysis.h"
#include "codegen.h"
#include "model.h"

namespace fl {

// La variable d'environnement que porte un programme lancé par l'éditeur ou par « filaire run » : fl_console.cpp la lit.
extern const char* const kConsoleVariable;   // "FILAIRE_CONSOLE"

// Ce qu'il y a à dire du projet avant de compiler : aucune source, aucun main, plusieurs main. Des avertissements, sauf le
// premier : c'est l'éditeur de liens qui tranche, un main pouvant venir d'une macro ou d'une bibliothèque.
void checkTextProject(const Project& project, ProjectAnalysis& result);

// Ce que la compilation prend du projet : le nom du programme, sa sortie, fl_console.cpp. Refuse un projet sans source.
bool generateTextProject(const Project& project, GeneratedProject& out, std::string& err);

// Les fichiers d'un projet neuf, par leur chemin dans code/. language : « c » ou « cpp » ; output : « exe », « dll » ou « lib ».
std::vector<std::pair<std::string, std::string>> starterTextProject(const std::string& name, const std::string& language, const std::string& output);

}  // namespace fl
