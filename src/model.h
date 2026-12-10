// model.h — modèle de données : projet, VI, diagramme, nœuds et fils.
//
// Sur disque :
//   <workspace>/<Projet>/project.json        manifeste du projet
//   <workspace>/<Projet>/globals.json        variables globales du projet (absent s'il n'y en a pas)
//   <workspace>/<Projet>/<Nom>.vi.json       un fichier par VI
//   <workspace>/<Projet>/blocs/              blocs C++ du projet (*.blocks.json, *.h, *.cpp)
//   <workspace>/<Projet>/build/              produits : gen/ (C++ généré), bin/ (exécutable)
#pragma once

#include <map>
#include <string>
#include <vector>

#include "blocks.h"
#include "json.h"
#include "util.h"

namespace fl {

extern const char* const kViExt;         // ".vi.json"
extern const char* const kProjectFile;   // "project.json"
extern const char* const kGlobalsFile;   // "globals.json"

// Types de nœuds traités directement par l'outil (tous les autres sont des blocs de bibliothèque).
extern const char* const kNodeVar;         // "var"       : accès à une variable (props.var, props.access)
extern const char* const kNodeSubVi;       // "subvi"     : appel d'un autre VI du projet (props.vi)
extern const char* const kNodeComment;     // "comment"   : texte libre, sans effet sur le code
extern const char* const kNodeCode;        // "code"      : nœud de code C++ (voir plus bas)
extern const char* const kNodeWhile;       // "while"     : boucle While (au moins une itération)
extern const char* const kNodeFor;         // "for"       : boucle For (N itérations)
extern const char* const kNodeCase;        // "case"      : condition, un cadre par cas
extern const char* const kNodeSequence;    // "sequence"  : séquence, ses cadres s'exécutent l'un après l'autre
extern const char* const kNodeDisable;     // "disable"   : désactivation, deux cadres, Actif puis Inactif
extern const char* const kNodeTimed;       // "timed"     : boucle cadencée, un tour par période
extern const char* const kNodeTry;         // "try"       : gestion d'erreur, trois cadres (voir kTryBody)

// Nœud de code C++ : le texte saisi dans le nœud (props.text) est recopié dans le code généré. Il
// communique par ses broches, déclarées dans le nœud :
//   props.inputs, props.outputs : listes de { "id", "name", "type" } ; l'identifiant est celui de la
//     broche, stable, et le nom celui de la variable C++ que le texte emploie ;
//   props.title : son titre, facultatif ;  w, h : ses dimensions sur la feuille.
extern const char* const kCodeText;        // "text"
extern const char* const kCodeInputs;      // "inputs"
extern const char* const kCodeOutputs;     // "outputs"
extern const char* const kCodeTitle;       // "title"

bool isStructureType(const std::string& type);
// Boucle : While, For ou cadencée. Elle seule porte des registres à décalage et des tunnels indexés.
bool isLoopType(const std::string& type);
// Nombre de cadres d'une structure : un seul pour une boucle, deux pour une désactivation, deux ou
// plus pour une condition, un ou plus pour une séquence, trois pour une gestion d'erreur.
std::size_t minFrames(const std::string& type);
std::size_t maxFrames(const std::string& type);

// État d'une structure de désactivation (props.state) : lequel de ses deux cadres est retenu.
extern const char* const kDisableOn;       // "on"    : le cadre Actif s'exécute
extern const char* const kDisableOff;      // "off"   : le cadre Inactif s'exécute (valeur par défaut)
extern const char* const kDisableDebug;    // "debug" : Actif dans un build de débogage (FL_DEBUG), Inactif sinon

// Cadres d'une gestion d'erreur, dans l'ordre : ce qu'on essaie ; ce qu'on fait si une erreur y est
// levée ; ce qu'on fait dans tous les cas, erreur ou non, avant de continuer.
const std::size_t kTryBody = 0;
const std::size_t kTryCatch = 1;
const std::size_t kTryFinally = 2;

// Broches propres aux structures ; un tunnel ne peut pas porter ces identifiants.
extern const char* const kPinIndex;      // "i"    : numéro de l'itération en cours (intérieur d'une boucle)
extern const char* const kPinCount;      // "n"    : nombre d'itérations d'une boucle For
extern const char* const kPinStop;       // "stop" : condition d'arrêt d'une boucle While ou cadencée (intérieur)
extern const char* const kPinSelector;   // "sel"  : sélecteur d'une condition
// Boucle cadencée, toutes à l'intérieur. Lues à la fin de chaque tour :
extern const char* const kPinPeriod;     // "period"  : durée d'un tour, en millisecondes
extern const char* const kPinTurns;      // "count"   : nombre de tours (non câblée : sans fin)
extern const char* const kPinReset;      // "reset"   : vrai, le tour suivant redevient le tour 0
// et données au début de chaque tour :
extern const char* const kPinElapsed;    // "elapsed" : instant prévu du début du tour, en ms depuis le tour 0
extern const char* const kPinLate;       // "late"    : ce tour a commencé en retard
// Gestion d'erreur, à l'intérieur du cadre « En cas d'erreur » :
extern const char* const kPinErrorCode;      // "code"    : code de l'erreur attrapée
extern const char* const kPinErrorMessage;   // "message" : son message
extern const char* const kPinRethrow;        // "rethrow" : vrai à la fin du cadre, l'erreur reprend son chemin
bool isReservedPin(const std::string& id);

// Passage d'une donnée à travers le bord d'une structure.
//   in    : entre par le bord gauche ;
//   out   : sort par le bord droit ;
//   shift : registre à décalage d'une boucle. La valeur câblée à droite pendant une itération
//           ressort à gauche à l'itération suivante ; à gauche et dehors se câble la valeur initiale,
//           à droite et dehors se lit la valeur finale.
//
// Sur une boucle, un tunnel peut indexer ("mode": "index") : en entrée il reçoit un tableau et en
// donne un élément par itération ; en sortie il réunit en un tableau la valeur de chaque itération.
struct Tunnel {
    std::string id;     // identifiant de broche, unique dans la structure
    std::string kind;   // "in", "out", "shift", ou "pass" : passage d'un cadre d'une séquence aux suivants
    double y = 0;       // position le long du bord, relative au coin haut gauche de la structure
    bool indexing = false;
};

struct Diagram;
struct Node;

// État normalisé d'une structure de désactivation : kDisableOn, kDisableOff ou kDisableDebug.
std::string disableState(const Node& n);
// Boucle While dont la condition se lit « continuer si vrai » (props.condition = "continue"), au
// lieu de « arrêter si vrai ».
bool continuesWhileTrue(const Node& n);

struct Node {
    std::string id;     // unique dans tout le VI, structures comprises
    std::string type;
    double x = 0;       // position relative au coin haut gauche du cadre qui contient le nœud
    double y = 0;
    Json props = Json::object();

    // Structures et nœuds de code : dimensions sur la feuille.
    double w = 0;
    double h = 0;
    // Structures uniquement.
    std::vector<Tunnel> tunnels;
    std::vector<Diagram> frames;   // un diagramme par cadre

    bool isStructure() const { return isStructureType(type); }
    const Tunnel* findTunnel(const std::string& tunnelId) const;
};

struct Endpoint {
    std::string node;
    std::string pin;
};

struct Wire {
    std::string id;     // unique dans tout le VI
    Endpoint from;      // source de la donnée
    Endpoint to;        // destination
    // Tracé choisi à la main dans l'éditeur ; vide, le fil se trace seul. Le cœur ne fait que le
    // garder : c'est une affaire de dessin (voir geometry.js), sans effet sur le code généré.
    std::vector<double> route;
};

// Un diagramme est une liste de nœuds et de fils : celui du VI, ou celui d'un cadre de structure.
// Un fil relie deux broches du même diagramme. Dans le cadre d'une structure, l'identifiant de la
// structure elle-même désigne sa face intérieure : [structure, tunnel] en « from » est la donnée qui
// entre, en « to » la donnée qui sort. Vu du diagramme qui contient la structure, c'est l'inverse.
//
// Quand le diagramme est le cadre d'une structure, il peut porter en plus :
//   w        : sa largeur, pour une séquence présentée à plat (ses cadres sont des bandes côte à côte) ;
//   values   : pour une condition sur un entier ou une chaîne, les valeurs du sélecteur qui mènent à
//              ce cas ; nul pour une condition sur un booléen (deux cadres, Vrai puis Faux) ;
//   isDefault: ce cas est celui des valeurs qu'aucun autre ne nomme.
struct Diagram {
    std::vector<Node> nodes;
    std::vector<Wire> wires;
    double w = 0;
    Json values;
    bool isDefault = false;

    const Node* findNode(const std::string& id) const;   // parmi les nœuds de ce diagramme seulement
};

// Applique fn à chaque nœud, à toutes les profondeurs.
template <typename D, typename Fn>
void forEachNode(D& diagram, Fn&& fn)
{
    for (auto& n : diagram.nodes) {
        fn(n);
        for (auto& frame : n.frames) forEachNode(frame, fn);
    }
}

// Une variable : un nom, un type, une valeur de départ et une portée. Sur le diagramme, chaque nœud
// « var » est un accès à une variable, en lecture (il fournit sa valeur) ou en écriture (il la change).
//
// Portée :
//   local  : n'existe que dans le VI ;
//   in     : entrée du VI. Sa valeur de départ est fournie par l'appelant (broche d'entrée du
//            sous-VI, option --nom du programme) ; à défaut, c'est sa valeur initiale ;
//   out    : sortie du VI. Sa valeur finale est rendue à l'appelant (broche de sortie, affichage) ;
//   inout  : entrée et sortie à la fois (kScopeInOut). Elle part de la valeur fournie par l'appelant,
//            et sa valeur finale lui est rendue : l'appel a les deux broches, sur la même ligne, et
//            la fonction générée la reçoit par référence ;
//   global : partagée par tous les VI du projet ; déclarée dans globals.json, et nulle part ailleurs.
//            Une globale peut être constante : elle se lit, elle ne s'écrit pas.
//
// L'identifiant est stable : les nœuds y renvoient (props.var), ainsi que les broches des appels du
// VI pour une entrée ou une sortie. Le nom, lui, se change librement.
struct Variable {
    std::string id;
    std::string name;
    std::string type = "f64";   // "f64", "i32[]"… ; "auto" : le type de ce qu'on y écrit (ni entrée ni globale)
    std::string scope = "local";
    Json def;                   // valeur initiale ; absente : 0, faux, chaîne vide, tableau vide
    bool constant = false;      // globales seulement : lecture seule
    std::string description;    // globales seulement : à quoi elle sert, reprise en commentaire dans le C++
    std::string base;           // entiers seulement : affichage « hex » (0x0FFF) ou « bin » (0b0101_1010) ; vide : décimal

    Json toJson() const;
};

extern const char* const kScopeInOut;    // "inout" : entrée et sortie du VI
extern const char* const kAccessRead;    // "read"
extern const char* const kAccessWrite;   // "write"

struct Vi {
    std::string name;          // nom du fichier sans extension
    std::string description;
    std::vector<Variable> variables;   // locales, entrées et sorties du VI
    Diagram diagram;
    bool converted = false;            // lu dans un format antérieur : commandes et indicateurs convertis

    // Lit un VI. Les commandes et indicateurs des formats 1 à 3 deviennent des variables : une
    // commande, une entrée lue ; un indicateur, une sortie écrite. Leur identifiant de nœud devient
    // celui de la variable, si bien que les appels existants du VI restent câblés.
    static bool fromJson(const Json& j, Vi& out, std::string& err);
    std::string toText() const;   // JSON formaté : une variable, un nœud et un fil par ligne
    const Variable* findVariable(const std::string& id) const;
    bool hasStructures() const;
    bool hasArrays() const;       // tunnel indexé
    bool hasVariables() const;    // table des variables ou nœud « var »
    bool hasExecutionStructures() const;   // séquence, désactivation, condition à valeurs, While « continuer si vrai »
    bool hasPassages() const;     // fil d'un cadre d'une séquence à un cadre suivant
    bool hasTimeAndErrors() const;   // boucle cadencée, gestion d'erreur
    bool hasRoutes() const;       // fil au tracé choisi à la main
    bool hasRepeats() const;      // bloc dont le nombre d'entrées a été réglé
    bool hasCode() const;         // nœud de code C++
    bool hasBases() const;        // variable entière affichée en hexadécimal ou en binaire
    bool hasInOut() const;        // variable à la fois entrée et sortie du VI
    bool hasGroupRepeats() const; // bloc de base aux exemplaires réglés, dont le groupe date de la 0.12
    int format() const;           // plus ancien format de fichier capable de représenter ce VI
};

struct Project {
    std::string name;
    fs::path dir;
    std::string type = "exe";
    std::string mainVi;
    std::vector<Variable> globals;         // variables globales, communes à tous les VI
    std::map<std::string, Vi> vis;         // triés par nom
    BlockLibrary blocks;                   // blocs de base + blocs du projet
    std::vector<fs::path> userSources;     // blocs/*.cpp et *.c, compilés avec le programme
    bool hasUserBlocksDir = false;
    std::vector<std::string> warnings;     // fichiers illisibles, blocs invalides…

    const Variable* findGlobal(const std::string& id) const;
};

// Lit une liste de variables globales : celle de globals.json, ou la clé « globals » d'un
// project.json d'avant la 0.5. Les entrées mal formées sont écartées et signalées dans warnings.
std::vector<Variable> readGlobals(const Json& list, const std::string& origin, std::vector<std::string>& warnings);
// Texte du fichier globals.json : une variable par ligne.
std::string globalsText(const std::vector<Variable>& globals);

// Charge un projet complet. Les VI illisibles sont signalés dans warnings et ignorés.
bool loadProject(const fs::path& dir, Project& out, std::string& err);

}  // namespace fl
