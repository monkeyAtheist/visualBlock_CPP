// analysis.h — analyse d'un projet : interfaces des VI, ordre d'exécution, inférence de types
// et diagnostics. L'éditeur et le générateur de code s'appuient tous deux sur ce résultat :
// c'est la seule implémentation des règles du langage.
#pragma once

#include <map>
#include <memory>
#include <set>
#include <string>
#include <utility>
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
    // Un fichier libre du projet, « outils.cpp » (dossier code/) : line et column y sont. Vide sinon.
    std::string file;
    // Un élément de la face-avant du VI, sous la clé que lui donne l'éditeur : « v:v2 » (une variable du VI), « g:g1 » (une
    // variable globale). L'éditeur montre la face-avant, cet élément choisi. Sans VI, l'ID d'un élément de l'IHM du projet
    // (un projet textuel, codeui.cpp) : c'est elle qu'il montre. Vide sinon.
    std::string element;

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
    // Entrée de type chaîne dont la valeur va, dans le VI, à une entrée qui attend un chemin du disque (« path » d'un
    // bloc, ou d'un sous-VI) : la sorte de chemin, et les sortes de fichiers proposées. L'éditeur offre de parcourir
    // le disque à ce qui la nourrit ; le code n'en dépend pas.
    std::string path;
    std::vector<std::string> files;
    // De même quand la valeur va, dans le VI, à l'entrée « ID » d'un nœud « Propriétés » ou « Méthode » de l'IHM (format 54) :
    // l'éditeur propose les ID des éléments à la constante câblée sur l'appel.
    bool ihm = false;
    // Entrée dont « Texte de l'argument » (0.55) lit le texte : l'appel donne aussi, en argument caché, ce qui y est câblé.
    bool texted = false;
};

struct ViInterface {
    std::vector<Terminal> inputs;    // entrées, de haut en bas sur la feuille
    std::vector<Terminal> outputs;   // sorties, de haut en bas
    std::string funcName;            // nom de la fonction C++ et des fichiers générés : vi_<Nom>
    // La surcharge (0.45). callName : le nom de la fonction C++ d'un VI, celui que ses surcharges partagent, vi_<Fonction> ;
    // funcName, sans surcharge. fn : le nom de la fonction, celui que montre l'éditeur (Vi::function). overloads : les clés
    // de ses surcharges, la sienne comprise, s'il en a ; pour un membre, celles de sa classe. Un appel d'une fonction
    // surchargée lui donne des arguments du type exact de ses entrées : le C++ choisit ainsi la bonne.
    std::string callName;
    std::string fn;
    std::vector<std::string> overloads;
    // Forme de la fonction pour l'entrée et la sortie répétables (0.22) : vide, des tableaux
    // (std::vector) ; « c », la liste variable du C (int32_t nombre, ...) ; « template », le modèle
    // variadique du C++, défini dans l'en-tête.
    std::string form;
    // Membre d'une classe (0.41) : sa classe C++ et le nom C++ de sa fonction membre (fl_construct et fl_destruct pour
    // le constructeur et le destructeur) ; vides pour un VI. funcName est alors le nom de son fichier, cls_<Classe>_<membre>.
    std::string owner;
    std::string member;
    // Un opérateur de la classe (0.46) : son symbole ; member est alors « operator+ ». Sa fonction rend sa sortie, et ne prend
    // que son entrée : « flrt::Ref<Vecteur> operator+(const flrt::Ref<Vecteur>& autre) ».
    std::string op;
    // Membres de classe (0.47) : une méthode de classe, « static », qui s'appelle sans objet, flt::Classe::fonction(…) ;
    // une méthode constante, « const », dont le diagramme ne change pas l'objet.
    bool isStatic = false;
    bool isConst = false;
    // Un VI générique (0.55) : ses entrées et ses sorties de type générique (« any », « num », « any[] », « num[] ») partagent
    // un type T, que chaque appel déduit de ce qui y est câblé, par la règle des blocs de base. Le C++ en fait un modèle de
    // fonction, template <typename T> ; une borne générique y a pour type T, ou un tableau de T. Une sortie automatique y
    // prend, une fois connues toutes les instances, la forme qu'elle a dans chacune : T (ou un tableau de T) si elle suit T,
    // sinon le type, le même partout, que le diagramme y écrit.
    bool generic = false;
    // « Lieu de l'appel » (0.55) : la fonction reçoit en argument caché le lieu de chaque appel, flrt::CallSite ; les entrées dont
    // « Texte de l'argument » lit le texte (Terminal::texted), chacune un texte de plus, après lui.
    bool callSite = false;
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
    // Partagée entre des fils d'exécution (0.29) : une tâche y accède, et autre chose aussi, et l'un des deux
    // l'écrit. Chaque lecture et chaque écriture passe alors par le verrou des variables partagées.
    bool shared = false;
    // Sa valeur va à une entrée qui attend un chemin du disque (après la 0.62), comme celle d'un Terminal : une commande de
    // l'IHM qui la montre fait alors choisir ce chemin. Ne vaut que pour une chaîne ; vide : pas un chemin.
    std::string path;
    std::vector<std::string> files;
};

// Ce chemin, tel qu'on le dit d'une variable : « path », « files ». Rien d'une valeur qui n'en est pas un.
void pathJson(const VarInfo& v, Json& j);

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
    ArgCount, ArgNext, ArgWrite,   // arguments de l'entrée et de la sortie répétables du VI (0.22)
    Task,                          // tâche, un fil d'exécution à elle (0.29)
    Exclusive,                     // section exclusive, sous le verrou des variables partagées (0.33)
    CallSite, ArgText,             // « Lieu de l'appel », « Texte de l'argument » (0.55)
    Specialize,                    // structure de spécialisation, un cadre par sorte de type T (0.57)
    Event                          // structure d'événements, un cadre par événement de l'IHM (format 46)
};

inline bool isStructure(NodeKind k)
{
    return k == NodeKind::While || k == NodeKind::For || k == NodeKind::Case || k == NodeKind::Sequence || k == NodeKind::Disable ||
           k == NodeKind::Timed || k == NodeKind::Try || k == NodeKind::Task || k == NodeKind::Exclusive || k == NodeKind::Specialize ||
           k == NodeKind::Event;
}

// Boucle : elle seule porte des registres à décalage et des tunnels indexés.
inline bool isLoop(NodeKind k)
{
    return k == NodeKind::While || k == NodeKind::For || k == NodeKind::Timed;
}

// Un événement que traite un cadre d'une structure d'événements (format 46), tel que l'analyse l'a retenu.
struct EventWish {
    std::string kind;   // kEventValue, kEventClosed, kEventTimeout, ou le mot d'un geste (IhmGesture, model.h)
    // « valeur changée » : l'identifiant de la commande, une variable du VI ou une globale du projet. Un geste : celle que
    // montre l'élément ; ou bien l'élément d'une vue web, par son ID, le décor de la face-avant du VI, par son identifiant ;
    // rien : la fenêtre.
    std::string var;
    bool last = false;  // ne garder que le dernier
    std::string element;
    std::string decor;
    std::string said;   // un geste : l'élément tel qu'on le dit, que l'événement rend — le nom de sa variable, son ID
};
// Ce cadre apprend-il cela de l'événement qu'il traite ? Pour les bornes d'un geste : lequel (kPinEventWhat), l'endroit
// d'un clic (kPinEventX, kPinEventY), la touche (kPinEventKey), la case d'un tableur (kPinEventRow, kPinEventCol), le nom de
// sa colonne ou celui d'une branche (kPinEventName).
bool eventGives(const std::vector<EventWish>& events, const std::string& pin);

// Ce sur quoi une condition aiguille : un booléen (deux cas, Vrai puis Faux), ou les valeurs d'un
// entier ou d'une chaîne, avec un cas par défaut ; ou les noms d'une énumération du projet (0.39), où le cas
// par défaut n'est demandé que si un nom n'a pas de cas.
enum class CaseKind { Bool, Int, String, Enum };

struct NodeInfo {
    const Node* node = nullptr;
    NodeKind kind = NodeKind::Invalid;
    const BlockDef* block = nullptr;        // pour Block
    std::shared_ptr<const BlockDef> own;    // nœud de propriétés ou de méthode (0.19) : la définition faite pour lui
    std::string callee;                     // pour SubVi
    // L'appel d'un VI générique (0.55) : la clé de l'instance qu'il exécute, le typeId de T (« f64 », « Mesure[] ») ; T est dans
    // « generic ». Un nœud de code (0.55) : les VI que son texte appelle par leur nom, dans l'ordre du texte, sans doublon.
    std::string instance;
    std::vector<std::string> named;
    // Un bloc qui applique un opérateur d'une classe à des objets (0.46) : la clé du membre qu'il exécute, à chaque étape,
    // de gauche à droite (x + y, puis + y2…). Vide pour un calcul sur des nombres.
    std::vector<std::string> operators;
    std::string var;                        // pour VarRead et VarWrite : identifiant de la variable
    std::string argVar;                     // pour ArgCount, ArgNext, ArgWrite : la variable répétable du VI (0.22)
    std::vector<PinDef> inputs;             // broches effectives du nœud
    std::vector<PinDef> outputs;
    Type generic = Type::Unknown;           // type générique résolu (num / any)
    Base key = Base::Unknown;               // clé résolue d'un bloc de la famille Dictionnaire (0.56, « key ») : $K
    Type represented = Type::Unknown;       // constante dont le type se choisit (0.39, « represents ») : celui que dit le nœud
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
    // Structure de spécialisation (0.57), dans l'analyse d'une instance du VI générique : le cadre que T choisit ; −1 dans
    // l'analyse du VI lui-même, T inconnu, ou si aucun cadre n'accepte T.
    int chosen = -1;
    CaseKind caseKind = CaseKind::Bool;     // pour Case
    // Structure d'événements (format 46). Par cadre : les événements qu'il traite, sans ceux que l'analyse refuse ; et
    // le type de la valeur d'un « valeur changée » dans ce cadre — celui de ses commandes si elles ont toutes le même,
    // Unknown sinon : la valeur ne s'y lit pas. Le cadre « délai écoulé » : −1 si la structure n'en a pas.
    std::vector<std::vector<EventWish>> events;
    std::vector<Type> eventValue;
    int timeoutFrame = -1;
    bool catches = false;                   // pour Try : le cadre « En cas d'erreur » a un contenu, il attrape l'erreur
    // Boucle : ses registres qui travaillent sur une variable (0.20), registre -> variable. Un tel
    // registre lit la variable au début de chaque tour et y écrit à la fin ; il n'a pas de copie.
    std::map<std::string, std::string> registerVars;
};

// Ce qu'attend une ligne ou une remarque d'un bloc (« when », blocks.h) est-il là, sur ce nœud : une valeur de ce réglage ; un fil sur
// cette entrée, ou autre chose que ce qu'ils valent d'office ; « absent », rien de cela ?
bool holds(const NodeInfo& info, const LineCondition& condition);

struct ViAnalysis {
    bool ok = false;                        // aucune erreur dans ce VI
    std::vector<std::string> order;         // nœuds du diagramme du VI, dans l'ordre d'exécution
    std::map<std::string, NodeInfo> nodes;  // tous les nœuds analysés, structures et leur contenu compris
    ViInterface iface;
    std::vector<std::string> callees;       // sous-VI appelés (sans doublon), code désactivé compris
    std::vector<std::string> liveCallees;   // ceux que le code généré appelle vraiment
    std::map<std::string, VarInfo> vars;    // variables du VI et globales qu'il utilise, par identifiant
    std::map<std::string, int> sequence;    // rang d'exécution de chaque nœud dans son cadre, à partir de 1 (commentaires exclus)
    // Désactivations « selon une condition » (0.25) : la valeur de leur condition, sans puis avec FL_DEBUG.
    std::map<std::string, std::pair<bool, bool>> conditions;
    // Les lignes de ses macros (0.28) : chacune est-elle compilée, sans puis avec FL_DEBUG ?
    std::vector<std::pair<bool, bool>> macroLive;
    // Le constructeur d'une classe dérivée (0.44) dont le diagramme n'appelle pas celui de sa base par « Méthode
    // parente » : la clé de celui-ci, que le code exécute d'abord ; il n'a pas d'entrée. Vide sinon.
    std::string baseConstructor;
    // L'analyse d'une instance d'un VI générique (0.55) : le type T avec lequel son diagramme a été vérifié. Unknown pour
    // l'analyse du VI lui-même, où T reste générique.
    Type param = Type::Unknown;
    // Pour les nœuds « Propriétés » de l'IHM (format 47), ce que l'éditeur offre : les sortes — formes et décors de la
    // table des éléments — des éléments qui montrent chaque variable du VI, par identifiant : sur sa face-avant, et sur la
    // vue web dessinée du projet pour le VI principal ; et la sorte de chaque décor de sa face-avant (checkIhmProps, view.h).
    std::map<std::string, std::vector<std::string>> ihmVars;
    std::map<std::string, std::string> ihmDecors;
    // Et pour les nœuds « Méthode » (format 52) : les méthodes de chacune de ces variables (« v3 ») et de chacun de ces
    // décors (« #d1 »), dans l'ordre de la table des éléments.
    std::map<std::string, std::vector<std::string>> ihmMethods;
    // Les constantes de texte du VI qui sont l'ID d'un élément de l'IHM (format 54) : câblées sur l'entrée « ID » d'un nœud
    // « Propriétés » ou « Méthode », ou sur celle d'un sous-VI qui l'y mène. Le nœud, et ce qu'il vaut. checkIhmProps dit
    // celles que rien ne porte, et l'éditeur y fait suivre un élément qu'on renomme.
    std::vector<std::pair<std::string, std::string>> ihmIds;
};

// Une instance d'un VI générique (0.55) : son diagramme analysé avec un type T que le projet emploie, à l'appel d'un diagramme
// ou depuis un nœud de code qui nomme ce type (vi_Carre<float>).
// La structure de spécialisation (0.57) : les sortes de types qu'un cadre accepte, leur identifiant et leur nom (« int »,
// « entier ») ; le nom d'un cadre, ses types, et « défaut » s'il l'est (« entier, flottant »).
const std::vector<std::pair<std::string, std::string>>& specializeKinds();
std::string specializeFrameLabel(const Diagram& frame);

struct ViInstance {
    Type param;                             // T
    std::string key;                        // typeId(T) : « f64 », « Mesure[] »
    ViAnalysis analysis;
    std::vector<std::string> callers;       // les appels qui l'emploient : « « Main », bloc n7 »
    std::vector<Diagnostic> diagnostics;    // ses fautes, telles que l'analyse de l'instance les a trouvées
    // Le programme l'exécute : un appel hors de toute instance l'emploie, hors du cadre écarté d'une désactivation, ou une
    // instance qu'il exécute. Seules celles-là sont générées, et leurs fautes dites dans le VI.
    bool live = false;
    bool ok() const;
};

// Un type nommé du projet (0.38), tel que le code généré l'écrit : une struct de l'espace flt, ses champs dans
// l'ordre de leur déclaration.
struct FieldInfo {
    std::string id;
    std::string name;
    std::string ident;              // identifiant C++ du membre
    Type type = Type::Unknown;
    Json def;                       // valeur initiale
    std::string description;
    bool isPublic = false;          // attribut d'une classe (0.41) : public ; privé sinon
    bool isProtected = false;       // protégé (0.44) : ses membres et ceux des classes qui en dérivent
    std::string owner;              // la classe qui le déclare (0.44)
    // Un attribut de classe (0.47) : « static inline » en C++, un seul pour toute la classe, que « Propriétés » de la classe
    // lit et écrit sans objet ; une constante de classe, qui l'est aussi et ne s'écrit pas : « static constexpr ».
    bool isStatic = false;
    bool isConst = false;
    // Ses accesseurs (0.42) : le nom de la méthode publique de sa classe qui le rend (getter) et de celle qui le change
    // (setter), reconnues à leur nom et à leur forme ; vides s'il n'en a pas.
    std::string getter;
    std::string setter;
};

// Une valeur d'une énumération (0.39), telle que le code généré l'écrit : un énumérateur d'un enum class.
struct ValueInfo {
    std::string id;
    std::string name;
    std::string ident;              // identifiant C++ de l'énumérateur
    long long value = 0;
    std::string description;
};

struct TypeInfo {
    std::string id;
    std::string name;
    std::string ident;              // identifiant C++ de la struct, ou de l'enum class, sans flt::
    std::string description;
    std::vector<FieldInfo> fields;
    bool isEnum = false;            // une énumération (0.39) : elle a des valeurs, pas de champs
    std::vector<ValueInfo> values;
    // Une classe (0.41) : ses attributs sont ses champs, au nom C++ suivi de « _ » ; ses membres, des VI du projet
    // sous la clé « Classe:membre », le constructeur et le destructeur compris, dans l'ordre de leur nom.
    bool isClass = false;
    std::vector<std::string> members;
    std::string constructor;        // la clé de son constructeur ; vide s'il n'en a pas (depuis la 0.45, le premier)
    std::vector<std::string> constructors;   // ses constructeurs (0.45), dans l'ordre de leur nom
    std::string destructor;         // de même pour son destructeur
    // L'héritage (0.44). Une interface : une classe sans attribut, aux méthodes toutes virtuelles pures. base : la classe
    // dont elle hérite, et ancestors toute la chaîne, de sa base à la racine ; interfaces : celles qu'elle déclare, et
    // allInterfaces celles qu'elle implémente, les siennes et celles de ses ancêtres. Abstraite : une interface, ou une
    // classe qui a des méthodes virtuelles pures que rien ne redéfinit (missing, leurs clés « Classe:membre »). overrides :
    // par nom de membre, la clé de la méthode virtuelle qu'il redéfinit.
    bool isInterface = false;
    std::string base;
    std::vector<std::string> interfaces;
    std::vector<std::string> ancestors;
    std::vector<std::string> allInterfaces;
    bool isAbstract = false;
    std::vector<std::string> missing;
    std::map<std::string, std::string> overrides;
    // Depuis la 0.47 : finale, aucune classe n'en dérive ; à instance unique, « Instancier » rend toujours le même objet,
    // flt::Classe::fl_instance(), créé à son premier usage.
    bool isFinal = false;
    bool isSingleton = false;
    // La surcharge (0.45) : « using Parent::nom; », pour chaque classe parente dont les fonctions membres de ce nom C++
    // resteraient masquées par les siennes, qui en surchargent une ou en redéfinissent une partie. isProtected : dans la
    // section protégée, aucune de celles qu'il rend visibles n'étant publique.
    struct Using {
        std::string parent;   // le nom de la classe parente
        std::string ident;    // le nom C++ de la fonction membre
        bool isProtected = false;
    };
    std::vector<Using> usings;
    // Les noms C++ sous lesquels le C++ trouve, dans la classe, plusieurs fonctions membres (0.45), « fl_construct » s'il
    // y a plusieurs constructeurs : un appel leur donne des arguments du type exact de leurs paramètres.
    std::set<std::string> overloadedIdents;

    const FieldInfo* field(const std::string& fieldId) const;
    const ValueInfo* value(const std::string& valueId) const;
};

struct ProjectAnalysis {
    std::map<std::string, ViAnalysis> vis;
    std::map<std::string, VarInfo> globals;   // variables globales du projet, par identifiant
    // Les types nommés du projet (0.38), un type après ceux qu'il contient : l'ordre où fl_types.h les écrit. Les
    // classes (0.41) y sont aussi, chacune après les clusters de ses attributs.
    std::vector<TypeInfo> types;
    bool typesOk = true;   // faux si types.json a une erreur : rien ne se génère tant qu'elle n'est pas corrigée
    const TypeInfo* findType(const std::string& name) const;
    const TypeInfo* findType(Type t) const;   // celui d'un cluster, d'un tableau ou d'une file de clusters
    // Les champs que traverse le chemin d'un champ montré par « Assembler » ou « Désassembler » (0.40) : des
    // identifiants de champs séparés par des points, « f4.f1 » désignant le champ f1 du cluster que porte le champ
    // f4 de t. Vide si le chemin ne mène à rien ; why reçoit alors le message à montrer sur le nœud.
    // Sur un objet (0.44), le premier pas peut être un attribut hérité, « t1/f2 » (classField).
    std::vector<const FieldInfo*> fieldPath(const TypeInfo& t, const std::string& path, std::string* why = nullptr) const;
    // Vrai si la classe « derived » est « base », en hérite, ou implémente l'interface « base » (0.44).
    bool derives(const std::string& derived, const std::string& base) const;
    // L'attribut que désigne une ligne de « Propriétés » sur un objet de la classe t (0.44) : « f2 », l'un des siens, ou
    // « t1/f2 », l'attribut f2 de la classe d'identifiant t1, dont elle hérite. Nul s'il n'y en a pas.
    const FieldInfo* classField(const TypeInfo& t, const std::string& item) const;
    std::vector<Diagnostic> diagnostics;
    std::vector<std::pair<bool, bool>> macroLive;   // les lignes des macros du projet : compilées sans, puis avec FL_DEBUG (0.28)
    // Les instances des VI génériques (0.55) : par VI, une par type T employé, dans l'ordre où l'analyse les a rencontrées.
    std::map<std::string, std::vector<ViInstance>> instances;
    // Un projet qui produit une bibliothèque : par VI (hors membres de classe), sa fonction C, et pourquoi il ne s'exporte pas
    // (vide s'il le peut). Vide pour un programme.
    std::map<std::string, std::pair<std::string, std::string>> exportable;
    // Les variables globales qu'une IHM montre : par identifiant, les VI dont la face-avant en a un élément (« global »,
    // format 45), et celles que la vue web du projet lie. L'éditeur le dit dans la page « Variables globales ».
    std::map<std::string, std::vector<std::string>> faces;
    std::set<std::string> viewed;
    // Pour les nœuds « Propriétés » de l'IHM (format 47), ce que l'éditeur offre (checkIhmProps, view.h) : les sortes des
    // éléments qui montrent chaque variable globale, sur une face-avant ou sur la vue web ; et les éléments de la vue web
    // dessinée du projet, dans son ordre — leur nom, leur sorte, la variable qu'ils montrent (vide : un décor), et les VI qui
    // les visent par leur nom, par un tel nœud ou par un geste qu'attend une structure d'événements (format 51) : l'éditeur y
    // fait suivre un élément qu'on renomme.
    struct IhmNamed {
        std::string id;
        std::string kind;
        std::string var;
        std::vector<std::string> aimed;
    };
    std::map<std::string, std::vector<std::string>> ihmGlobals;
    std::vector<IhmNamed> ihmElements;
    std::map<std::string, std::vector<std::string>> ihmMethods;   // de même (format 52) : « g2 », « #jauge »
    // Ce qu'un ID reçu sur un fil (format 54) peut désigner dans les IHM du projet (ihmNames, view.h), sans doublon : celle du
    // programme d'abord. L'éditeur les propose à la constante câblée sur l'entrée « ID » d'un nœud.
    std::vector<std::string> ihmNames;
    // Les VI qui visent ainsi les éléments de chaque variable globale, qu'une IHM la montre ou non : la page « Variables
    // globales » de l'éditeur le dit, et une globale visée ne se retire pas (Workspace::setGlobals).
    std::map<std::string, std::vector<std::string>> ihmAimed;
    const ViInstance* instance(const std::string& vi, const std::string& key) const;

    bool hasErrors(const std::string& vi) const;
    // VI nécessaires à l'exécution de « root », appelés avant appelants. Vide si root est inconnu.
    std::vector<std::string> closure(const std::string& root) const;
    Json toJson() const;   // forme envoyée à l'éditeur
};

ProjectAnalysis analyzeProject(const Project& project);

}  // namespace fl
