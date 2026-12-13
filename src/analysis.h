// analysis.h — analyse d'un projet : interfaces des VI, ordre d'exécution, inférence de types
// et diagnostics. L'éditeur et le générateur de code s'appuient tous deux sur ce résultat :
// c'est la seule implémentation des règles du langage.
#pragma once

#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>

#include "model.h"

namespace fl {

struct Diagnostic {
    std::string severity;   // "error" ou "warning"
    std::string vi;         // vide pour un diagnostic de projet
    std::string node;       // nœud concerné (peut être vide)
    std::string pin;
    std::string wire;
    std::string message;
    // Nœud de code C++ : ligne de son texte que le diagnostic concerne, à partir de 1 ; 0 s'il n'en
    // désigne aucune. La colonne n'est donnée que par un compilateur.
    int line = 0;
    int column = 0;
    bool compiler = false;  // diagnostic venu du compilateur (voir compileDiagnostics) et non de l'analyse
    // Une ligne d'une liste de macros (0.28) : son rang, dans celle du projet (vi vide) ou celle du VI ;
    // -1 sinon. La page des macros marque la ligne.
    int macro = -1;

    Json toJson() const;
};

// Entrée ou sortie d'un VI : une de ses variables de portée « in » ou « out ». Une variable de portée
// « inout » figure dans les deux listes, avec le même identifiant : l'appel a une broche de chaque côté.
const int kViRepeatMax = 16;       // entrée ou sortie répétable d'un VI : nombre d'exemplaires de l'appel, au plus
const int kViRepeatDefault = 2;    // et sur un appel tout juste posé

struct Terminal {
    std::string id;      // identifiant de la variable ; sert d'identifiant de broche quand le VI est appelé en sous-VI
    std::string name;
    std::string ident;   // identifiant C++ (paramètre de la fonction générée)
    Type type = Type::Unknown;
    Json def;            // valeur initiale
    std::string base;    // entier affiché en « hex » ou en « bin » ; vide : décimal
    bool read = true;          // le VI lit cette variable (lecture câblée)
    bool written = false;      // le VI y écrit (écriture câblée) : une entrée est alors passée par copie
    bool needsInit = false;    // sortie à mettre à sa valeur initiale en tête de fonction
    bool inout = false;        // entrée et sortie à la fois : un seul paramètre, passé par référence
    // Entrée répétable (0.18) : un tableau, dont chaque élément arrive par sa propre entrée sur l'appel ;
    // elle vient toujours la dernière des entrées. kViRepeatMax entrées au plus, kViRepeatDefault d'abord.
    // Sortie répétable (0.21) : un tableau, dont chaque élément sort par sa propre sortie de l'appel, la
    // dernière des sorties ; avec une entrée répétable, l'appel en a autant que d'entrées, chacune en face
    // de la sienne. Une de chaque au plus par VI.
    bool repeats = false;
    // Entrée : les valeurs que le VI attend (0.14), celles des cas d'une condition dont elle pilote le
    // sélecteur. L'éditeur les propose à la constante câblée sur l'appel ; le code n'en dépend pas.
    std::vector<Json> values;
};

struct ViInterface {
    std::vector<Terminal> inputs;    // entrées, de haut en bas sur la feuille
    std::vector<Terminal> outputs;   // sorties, de haut en bas
    std::string funcName;            // nom de la fonction C++ et des fichiers générés : vi_<Nom>
    // Forme de la fonction pour l'entrée et la sortie répétables (0.22) : vide, des tableaux
    // (std::vector) ; « c », la liste variable du C (int32_t nombre, ...) ; « template », le modèle
    // variadique du C++, défini dans l'en-tête.
    std::string form;
    const Terminal* repeatedInput() const;
    const Terminal* repeatedOutput() const;
};

// Une variable vue d'un VI : une des siennes, ou une globale du projet qu'il utilise.
struct VarInfo {
    std::string id;
    std::string name;
    std::string scope;              // "local", "in", "out", "inout" ou "global"
    Type type = Type::Unknown;      // type résolu
    bool automatic = false;         // type déduit de ce qu'on y écrit
    std::string ident;              // identifiant C++ : paramètre, variable locale, ou flg::nom
    Json def;                       // valeur initiale
    std::string base;               // entier écrit en « hex » ou en « bin » ; vide : décimal
    bool constant = false;          // globale en lecture seule
    int reads = 0;                  // accès en lecture (dans le VI ; dans tout le projet pour ProjectAnalysis::globals)
    int writes = 0;                 // accès en écriture
    int liveReads = 0;              // lectures d'où part un fil : les seules qui lisent vraiment
    int liveWrites = 0;             // écritures câblées : les seules qui écrivent vraiment
    bool surelyWritten = false;     // une écriture câblée s'exécute à coup sûr (hors boucle For et condition)
    std::string firstNode;          // son accès le plus haut sur la feuille, pour y accrocher un diagnostic
};

struct InputInfo {
    bool connected = false;
    Endpoint source;
    std::string wire;                  // fil qui arrive sur la broche
    Type sourceType = Type::Unknown;   // type produit par la source
    Type type = Type::Unknown;         // type attendu par la broche, une fois résolu
    bool coerced = false;              // conversion numérique implicite
    bool hasDefault = false;
    Json def;
};

enum class NodeKind {
    Invalid, Block, VarRead, VarWrite, SubVi, Comment, Code, While, For, Case, Sequence, Disable, Timed, Try,
    ArgCount, ArgNext, ArgWrite   // arguments de l'entrée et de la sortie répétables du VI (0.22)
};

inline bool isStructure(NodeKind k)
{
    return k == NodeKind::While || k == NodeKind::For || k == NodeKind::Case || k == NodeKind::Sequence || k == NodeKind::Disable ||
           k == NodeKind::Timed || k == NodeKind::Try;
}

// Boucle : elle seule porte des registres à décalage et des tunnels indexés.
inline bool isLoop(NodeKind k)
{
    return k == NodeKind::While || k == NodeKind::For || k == NodeKind::Timed;
}

// Ce sur quoi une condition aiguille : un booléen (deux cas, Vrai puis Faux), ou les valeurs d'un
// entier ou d'une chaîne, avec un cas par défaut.
enum class CaseKind { Bool, Int, String };

struct NodeInfo {
    const Node* node = nullptr;
    NodeKind kind = NodeKind::Invalid;
    const BlockDef* block = nullptr;        // pour Block
    std::shared_ptr<const BlockDef> own;    // nœud de propriétés ou de méthode (0.19) : la définition faite pour lui
    std::string callee;                     // pour SubVi
    std::string var;                        // pour VarRead et VarWrite : identifiant de la variable
    std::string argVar;                     // pour ArgCount, ArgNext, ArgWrite : la variable répétable du VI (0.22)
    std::vector<PinDef> inputs;             // broches effectives du nœud
    std::vector<PinDef> outputs;
    Type generic = Type::Unknown;           // type générique résolu (num / any)
    int mapRank = 0;                        // bloc « map » qui reçoit des tableaux : leur nombre de dimensions (0.15)
    std::map<std::string, InputInfo> in;    // par identifiant de broche d'entrée
    std::map<std::string, Type> out;        // type de chaque sortie
    std::set<std::string> usedOut;          // sorties d'où part au moins un fil
    bool dead = false;                      // dans le cadre écarté d'une structure de désactivation : analysé, jamais généré

    // Structures. « inputs », « outputs », « in » et « out » décrivent la face extérieure (le bord vu
    // du diagramme qui contient la structure) ; ce qui suit décrit la face intérieure, vue des cadres.
    std::vector<PinDef> innerSources;       // i, N, tunnels d'entrée, registres (valeur de l'itération précédente), passages
    std::vector<PinDef> innerSinks;         // condition d'arrêt, tunnels de sortie, registres (valeur suivante), passages
    std::map<std::string, Type> innerOut;   // type de chaque source intérieure
    std::set<std::string> innerUsed;        // sources intérieures d'où part au moins un fil
    std::vector<std::set<std::string>> innerReads;   // par cadre : celles d'où part un fil dans ce cadre
    std::vector<std::map<std::string, InputInfo>> innerIn;   // par cadre : ce qui arrive sur chaque destination intérieure
    std::vector<std::vector<std::string>> frameOrder;        // par cadre : nœuds dans l'ordre d'exécution
    std::vector<char> frameLive;            // par cadre : il est généré (faux pour le cadre écarté d'une désactivation)
    CaseKind caseKind = CaseKind::Bool;     // pour Case
    bool catches = false;                   // pour Try : le cadre « En cas d'erreur » a un contenu, il attrape l'erreur
    // Boucle : ses registres qui travaillent sur une variable (0.20), registre -> variable. Un tel
    // registre lit la variable au début de chaque tour et y écrit à la fin ; il n'a pas de copie.
    std::map<std::string, std::string> registerVars;
};

struct ViAnalysis {
    bool ok = false;                        // aucune erreur dans ce VI
    std::vector<std::string> order;         // nœuds du diagramme du VI, dans l'ordre d'exécution
    std::map<std::string, NodeInfo> nodes;  // tous les nœuds analysés, structures et leur contenu compris
    ViInterface iface;
    std::vector<std::string> callees;       // sous-VI appelés (sans doublon), code désactivé compris
    std::vector<std::string> liveCallees;   // ceux que le code généré appelle vraiment
    std::map<std::string, VarInfo> vars;    // variables du VI et globales qu'il utilise, par identifiant
    std::vector<std::string> locals;        // variables locales utilisées, dans l'ordre de la table
    std::map<std::string, int> sequence;    // rang d'exécution de chaque nœud dans son cadre, à partir de 1 (commentaires exclus)
    // Désactivations « selon une condition » (0.25) : la valeur de leur condition, sans puis avec FL_DEBUG.
    std::map<std::string, std::pair<bool, bool>> conditions;
    // Les lignes de ses macros (0.28) : chacune est-elle compilée, sans puis avec FL_DEBUG ?
    std::vector<std::pair<bool, bool>> macroLive;
};

struct ProjectAnalysis {
    std::map<std::string, ViAnalysis> vis;
    std::map<std::string, VarInfo> globals;   // variables globales du projet, par identifiant
    std::vector<Diagnostic> diagnostics;
    std::vector<std::pair<bool, bool>> macroLive;   // les lignes des macros du projet : compilées sans, puis avec FL_DEBUG (0.28)

    bool hasErrors(const std::string& vi) const;
    // VI nécessaires à l'exécution de « root », appelés avant appelants. Vide si root est inconnu.
    std::vector<std::string> closure(const std::string& root) const;
    Json toJson() const;   // forme envoyée à l'éditeur
};

ProjectAnalysis analyzeProject(const Project& project);

}  // namespace fl
