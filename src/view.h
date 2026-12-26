// view.h — la vue web d'un projet : une page écrite à la main, que le programme sert à sa fenêtre à la place de la
// face-avant de son VI principal, et qui lit et règle ses variables.
//
// Le projet la choisit dans project.json : "ihm": {"kind": "web", "view": "principale"}. Sans cette clé, rien ne change :
// l'IHM du programme est la face-avant de son VI principal si elle se dit telle (panel.ihm.on), sinon il n'en a pas.
//
// Une vue est un dossier du projet, ihm/<nom>/ :
//   vue.ihm.json        son modèle : la fenêtre, la page, les variables locales liées
//   index.html, …       la page et ses fichiers (feuilles de style, scripts, images, dans des sous-dossiers au besoin)
//
//   {
//     "format": 1,
//     "window": {"title": "Banc de mesure", "w": 800, "h": 480, "end": "close", "stop": "arrêter"},
//     "page": "index.html",
//     "vars": [{"var": "évolution", "role": "indicator"}]
//   }
//
// Les liaisons sont celles d'une face-avant (faceBindings, codegen.h) : une entrée du VI principal, une entrée et sortie,
// est une commande, que la page règle ; une sortie, un indicateur, qu'elle lit. Une variable locale ne se lie que si
// « vars » la nomme, par son identifiant ou par son nom, avec son rôle. Le diagramme les lit et les écrit comme toujours.
//
// Le programme emporte les fichiers du dossier (fl_ihm_page.cpp), avec deux fichiers que l'outil y ajoute : filaire.js,
// par lequel la page lit, règle et écoute les variables (web/js/filaire.js), et vue.json, ce que l'outil sait de la vue
// à la compilation — la fenêtre, et chaque variable liée avec son rôle, son type et la forme de ses valeurs.
//
// L'éditeur visuel, qui posera des éléments (« items ») dans ce même modèle, n'existe pas encore.
#pragma once

#include <map>
#include <string>
#include <vector>

#include "analysis.h"
#include "codegen.h"
#include "model.h"

namespace fl {

extern const char* const kIhmDir;         // "ihm" : les vues du projet, un dossier chacune
extern const char* const kViewFile;       // "vue.ihm.json" : le modèle d'une vue
extern const char* const kViewName;       // "principale" : la vue d'un projet qui choisit une vue web sans la nommer
extern const int kViewFormat;             // le plus récent format de vue.ihm.json que cette version lit : 1
extern const std::uintmax_t kViewBytes;   // ce que pèsent au plus les fichiers d'une vue : le programme les emporte

// Un nom de vue : celui d'un dossier, que tous les systèmes acceptent ; des lettres sans accent, des chiffres, « - » et
// « _ », quarante caractères au plus.
bool isViewName(const std::string& name);

// Lit la vue « name » du projet de ce dossier : son modèle, et la liste de ses fichiers. Ce qui empêche de s'en servir
// est dans View::problems ; ce que la lecture a écarté, dans View::remarks.
View loadView(const fs::path& projectDir, const std::string& name);

// Les liaisons de la vue du projet avec son VI principal.
struct ViewLinks {
    std::map<std::string, bool> bound;   // les variables liées, par identifiant ; vrai : une commande
    std::string stop;                    // la commande booléenne que la fermeture de la fenêtre met à vrai ; vide : aucune
    std::vector<std::string> errors;     // ce qui empêche de construire le programme
    std::vector<std::string> warnings;
};
ViewLinks viewLinks(const Project& project, const ProjectAnalysis& analysis);

// Ce que l'analyse dit de la vue : ses erreurs et ses avertissements, parmi les diagnostics du projet.
void checkView(const Project& project, ProjectAnalysis& result);

// fl_ihm_page.cpp pour un programme à vue web : les fichiers de la vue, filaire.js et vue.json, compilés dans le
// programme, qui les sert lui-même à sa fenêtre. Faux, et pourquoi, si une ressource de l'outil manque ou si un fichier
// de la vue ne se lit plus.
bool generateViewPage(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, GeneratedFile& out, std::string& err);

// vue.json : ce que la page sait de la vue — la fenêtre, et chaque variable liée (identifiant, nom, rôle, type, forme).
std::string viewJson(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links);

// Les fichiers d'une vue neuve, pris dans les ressources de l'outil (resources/vue) : leur chemin dans le dossier de la
// vue, et leur contenu. Faux si une ressource manque.
bool starterView(std::vector<std::pair<std::string, std::string>>& files, std::string& err);

}  // namespace fl
