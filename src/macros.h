// macros.h — macros et compilation conditionnelle (0.25). Une macro est un #define, du projet (sa page,
// macros.json, écrite dans fl_macros.h) ou d'un VI (en tête de son fichier). Une structure de
// désactivation « selon une condition » retient son cadre Actif quand sa condition, une expression du
// préprocesseur, est vraie à la compilation : #ifdef SIMULATION, #ifndef FL_DEBUG, #if NB_VOIES > 4.
// Une macro dont la valeur est un littéral se lit aussi dans le diagramme (« Valeur d'une macro »).
//
// 0.28 : une liste de macros a aussi ses macros-fonctions, NOM(a, b), variadiques ou non, et ses
// directives, #ifdef, #ifndef, #if, #elif, #else, #endif, #undef, #error. Elle se lit donc dans l'ordre,
// comme le fait le préprocesseur, et ce qu'elle définit dépend du mode Débogage (FL_DEBUG) : l'analyse
// la lit deux fois, sans puis avec FL_DEBUG, et retient de chaque entrée si elle est compilée.
#pragma once

#include <cstddef>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "blocks.h"
#include "model.h"

namespace fl {

// Une macro définie, telle que la voit le préprocesseur à un point du code (0.28).
struct MacroDef {
    std::string value;                  // sa valeur, son corps
    bool function = false;              // macro-fonction
    std::vector<std::string> params;    // ses paramètres, « ... » en dernier si elle est variadique
    bool statement = false;             // do { … } while (0)
    std::string result;                 // ce que rend son appel dans un diagramme (voir Macro::result)
    bool project = true;                // définie par le projet, et non par le VI
    bool predefined = false;            // définie par le compilateur (__cplusplus, _WIN32…) ou par le build (FL_DEBUG)
};
using MacroSet = std::map<std::string, MacroDef>;

// Faute d'un nom de macro ; vide s'il est permis. Un nom de macro s'écrit en capitales (A à Z, chiffres
// et _, sans chiffre au début), comme le veut l'usage du C : le #define remplace son nom partout dans
// le code, et le code que génère Filaire n'emploie pas de tels noms. FL_ est réservé (FL_DEBUG…), ainsi
// que les noms que le C++ définit déjà (NAN, INFINITY…).
std::string macroNameError(const std::string& name);

// Faute d'une valeur de macro ; vide si elle convient : une ligne, sans « \ » en fin de ligne.
std::string macroValueError(const std::string& value);

// Fautes d'une entrée d'une liste de macros, quel que soit le chemin de compilation : son nom, la valeur
// d'une macro, les paramètres et le corps d'une macro-fonction (# et ## à leur place, __VA_ARGS__ dans
// une macro variadique, __VA_OPT__ en C++20), le texte d'une directive. standard : « c++17 », « c++20 » ou « c++23 ».
std::vector<std::string> macroEntryErrors(const Macro& m, const std::string& standard);

// Fautes de l'emboîtement des directives d'une liste : un #else sans #if, un #elif après #else, un #if
// sans son #endif… Chacune avec le rang de l'entrée qu'elle concerne.
std::vector<std::pair<std::size_t, std::string>> macroNestingErrors(const std::vector<Macro>& list);

// Une liste lue dans l'ordre, comme le préprocesseur, à partir des macros start. project : la liste est
// celle du projet (« du projet » dans les messages), sinon celle d'un VI, qui ne redéfinit ni ne retire
// une macro du projet.
struct MacroRun {
    MacroSet defined;                                          // les macros définies au bout de la liste
    std::vector<char> live;                                    // chaque entrée est-elle sur le chemin compilé ?
    std::vector<std::pair<std::size_t, std::string>> faults;   // une condition illisible, une redéfinition…
    std::vector<std::size_t> errors;                           // les #error atteints
};
MacroRun runMacros(const std::vector<Macro>& list, const MacroSet& start, bool project);

// Ce que le compilateur et le build définissent avant la première ligne : __cplusplus selon la norme,
// _WIN32, __linux__ ou __APPLE__ selon le système, FL_DEBUG en mode Débogage.
MacroSet predefinedMacros(const std::string& standard, bool debug);
// Les mêmes pour un projet, avec celles que ses options définissent dans ce mode (« NOM » vaut 1, « NOM=valeur ») : ses
// listes de macros et ses diagrammes les voient, puisque le compilateur les voit.
MacroSet startMacros(const Project& project, bool debug);

// Les noms que définissent les #define actifs d'une liste, toutes branches comprises.
std::set<std::string> macroNames(const std::vector<Macro>& list);
// Ceux que définissent les options du projet, dans l'un ou l'autre mode ; et tous ceux du projet, sa liste comprise.
std::set<std::string> optionMacroNames(const Project& project);
std::set<std::string> projectMacroNames(const Project& project);

// Évalue une condition comme le fait #if : defined(X) et defined X, !, &&, ||, == != < <= > >=,
// + - * / %, parenthèses, entiers (décimaux, 0x…, 0b…). Un identifiant vaut la valeur entière de sa
// macro, et 0 s'il n'est pas défini ; une macro-fonction n'y a pas sa place. Faux, avec la raison dans
// err, si elle ne se lit pas.
bool evalCondition(const std::string& condition, const MacroSet& macros, bool& value, std::string& err);

// La directive qui ouvre un cadre retenu quand la condition est vraie (negate faux) ou fausse (negate
// vrai) : #ifdef X pour defined(X), #ifndef X pour !defined(X), #if … sinon.
std::string conditionDirective(const std::string& condition, bool negate);

// Type d'une valeur de macro lue dans le diagramme : un entier (8, 0x10, -3, ou une expression entière
// comme (4 * 2)), un flottant (2.5, 1e-3), une chaîne ("banc"), un booléen (true, false) ; Unknown
// sinon, ou pour une valeur vide.
Type macroValueType(const std::string& value, const MacroSet& macros);

// Ce que rend l'appel d'une macro-fonction dans un diagramme : « none » (rien, une instruction),
// « first » (le type de la première entrée) ou un type. Une instruction ne rend rien ; à défaut d'un
// choix, une macro qui a des paramètres rend le type de la première entrée.
std::string macroResult(const MacroDef& m);

}  // namespace fl
