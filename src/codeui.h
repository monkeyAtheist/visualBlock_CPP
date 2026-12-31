// codeui.h — l'IHM d'un projet purement textuel (textproject.h), et ui.h, l'en-tête que l'outil en écrit pour son code.
//
// Elle se dessine comme celle d'un projet à diagrammes, et project.json la choisit de même (« ihm », view.h). Mais un projet textuel
// n'a pas de variables à lier : chaque élément y porte lui-même sa valeur, et le code la lit, l'écrit, et apprend ce que
// l'utilisateur fait, par sa constante — comme avec le fichier .uir et l'en-tête de LabWindows/CVI :
//
//   #include "ui.h"
//
//   void OnStart(const UiEvent *event) { ui_set(UI_SPEED, ui_get(UI_SETPOINT)); }
//
//   int main(void) { return ui_run(); }
//
// Le modèle (vue.ihm.json, format 16) dit de plus, d'un élément :
//
//   {"id": "Setpoint", "kind": "slider", "type": "i32", "default": 20, "max": 100, "on": "OnSetpoint", "x": 40, "y": 60, "w": 240},
//   {"id": "Mode", "kind": "select", "choices": [{"id": "Slow", "title": "Lent"}, {"id": "Fast", "title": "Rapide"}], "default": 1, "x": 40, "y": 120},
//   {"id": "Trace", "kind": "chart", "curves": [{"id": "Setpoint", "title": "Consigne"}, {"id": "Speed", "title": "Vitesse"}], "x": 320, "y": 40}
//
// « type » : ce qu'il porte, parmi ce que sa forme admet (« code.values », dans la table des éléments ; le premier d'office).
// « default » : sa valeur de départ — le rang d'un choix, les lignes d'une liste. « choices » : ceux d'une liste déroulante, chacun
// son nom dans le code et le texte qu'elle montre ; un texte seul (« "COM1" ») est les deux. « curves » : de même, les courbes d'un
// graphe ; un graphe déroulant en a ce nombre-là. « role » dit, là où sa forme admet les deux, si l'utilisateur le règle. Les clés des
// VI de rappel (« on », « onClick »…) nomment ici des fonctions du projet ; un article de menu a la sienne (« on »), et la fenêtre les
// siennes (« onClose »…).
//
// Trois textes en sortent :
//   code/ui.h         à côté des sources du projet : la constante de chaque élément et de ce qu'il a de rangs (ses choix, ses onglets,
//                     ses articles…), les prototypes des fonctions que l'IHM appelle, puis ce que tout projet y trouve
//                     (resources/ui_api.h) et les réglages d'un élément (UI_PROP_…). Il est réécrit à chaque enregistrement de l'IHM et
//                     avant chaque compilation ;
//   fl_ui.cpp         la même chose pour ce qui fait vivre l'IHM (resources/ui_transport.h) : une table, et la fenêtre ;
//   fl_ihm_page.cpp   la page de la fenêtre, comme pour tout projet (view.h).
//
// Le reste de l'outil — la page, la fenêtre de bureau, l'aperçu — attend un VI principal et ses variables : codeUi les lui donne. C'est
// un projet dérivé, où chaque élément qui porte une valeur montre une variable de son nom ; rien n'en est écrit nulle part.
#pragma once

#include <string>
#include <utility>
#include <vector>

#include "analysis.h"
#include "codegen.h"
#include "model.h"
#include "view.h"

namespace fl {

extern const char* const kUiHeader;   // "ui.h" : son nom, à la racine de code/

// Un nom, tel qu'une constante le porte : « SelectedPort » et « selected-port » donnent « SELECTED_PORT » ; « XYGraph », « XY_GRAPH ».
std::string uiConstant(const std::string& name);

// Le nom d'une fonction que l'IHM appelle convient-il ? Un nom du C, qu'aucun mot du C ou du C++, qu'aucune fonction courante de
// leurs bibliothèques, ni ui.h ne prend. why : sinon, pourquoi.
bool isUiFunction(const std::string& name, std::string* why = nullptr);

struct CodeUi {
    // Un rang d'un élément, qui a sa constante : un choix, un onglet, un article de menu, une branche, une courbe. Un écran.
    struct Part {
        std::string name;        // ce que le programme en connaît : le texte d'un choix, le nom d'un onglet
        std::string said;        // ce que l'utilisateur en voit : son titre
        std::string constant;    // « UI_PORT_COM1 »
        std::string code;        // d'un choix, d'une courbe : son nom dans le code, dont vient sa constante ; vide : « name »
    };
    // Un élément de la vue ; son rang, à partir de 1, est la valeur de sa constante.
    struct Element {
        ViewItem item;           // tel que la vue le dit
        std::string constant;    // « UI_SELECTED_PORT »
        std::string value = "None";   // ce qu'il porte : le nom d'un flrt::ui::Kind (resources/ui_transport.h)
        Type type = Type::Unknown;
        bool control = false;    // l'utilisateur le règle
        Json initial;            // sa valeur de départ, telle que le programme la lit ; nul : celle d'office
        std::vector<Part> parts;
        int curves = 0;          // d'un graphe déroulant
    };
    // Une fonction que l'IHM appelle, et pour quoi. element : son numéro ; 0, la fenêtre. article : son rang, d'un article de menu,
    // sinon −1.
    struct Reaction {
        int element = 0;
        std::string key;         // « onClick » : la clé du modèle
        std::string event;       // « CLICK » : UI_EVENT_CLICK
        int article = -1;
        std::string function;
    };
    // Une de ces fonctions, une fois, et où une source du projet la définit ; sans fichier, aucune ne le fait. called : fl_ui.cpp peut
    // l'appeler — définie, ou nommée par une macro qui la définit peut-être.
    struct Function {
        std::string name;
        std::string file;
        int line = 0;
        bool called = false;
    };

    Project project;                      // le projet dérivé, sa vue comprise
    ProjectAnalysis analysis;
    ViewLinks links;
    IhmShown shown;
    std::vector<Element> elements;        // dans l'ordre de la vue
    std::vector<Part> screens;
    std::vector<Reaction> reactions;      // dans l'ordre où le programme les appelle
    std::vector<Function> functions;      // dans l'ordre où l'IHM les nomme
    bool hasMain = false;                 // une source du projet définit main, et non WinMain
    std::vector<Diagnostic> remarks;      // ce qu'il y a à en dire : ce qui empêche de construire le programme, et le reste
    bool ok() const;                      // rien ne l'empêche

    const Function* function(const std::string& name) const;
};
// L'IHM d'un projet textuel qui en a une (Project::hasView), et ce que ses sources en font.
CodeUi codeUi(const Project& project);

// Le texte de ui.h ; faux, et pourquoi, si une ressource de l'outil manque.
bool uiHeader(const CodeUi& ui, std::string& text, std::string& err);
// Ce texte est-il celui d'un ui.h que l'outil a écrit ? Celui de l'utilisateur n'est jamais touché.
bool isUiHeader(const std::string& text);
// Écrit code/ui.h s'il a changé ; faux, et pourquoi, s'il ne s'écrit pas ou si celui qui s'y trouve est à l'utilisateur.
bool writeUiHeader(const fs::path& projectDir, const std::string& text, std::string& err);
// Écrit code/ui.h d'après l'IHM du projet ; rien si le projet n'en a pas, ou si elle a une erreur : l'analyse la dit.
bool refreshUiHeader(const Project& project, std::string& err);
// Le code/ui.h de ce projet est-il celui de l'outil ? removeUiHeader le retire alors : le projet n'a plus d'IHM.
bool hasUiHeader(const fs::path& projectDir);
void removeUiHeader(const fs::path& projectDir);

// Ce que l'analyse d'un projet textuel dit de son IHM (checkTextProject).
void checkCodeUi(const Project& project, ProjectAnalysis& result);
// Ce que la compilation en prend : ui.h, fl_ui.cpp, la page de la fenêtre, le runtime (generateTextProject).
bool generateCodeUi(const Project& project, GeneratedProject& out, std::string& err);

// Ce que l'éditeur en sait : la constante de chaque élément et de ses rangs, où chaque fonction est définie.
Json codeUiJson(const CodeUi& ui);

// La source de départ d'un projet textuel neuf qui a une IHM : son chemin dans code/, son contenu (starterTextProject).
std::pair<std::string, std::string> starterUiSource(const std::string& name, const std::string& language);

}  // namespace fl
