// model.h — modèle de données : projet, VI, diagramme, nœuds et fils.
//
// Sur disque :
//   <workspace>/<Projet>/project.json        manifeste du projet
//   <workspace>/<Projet>/globals.json        variables globales du projet (absent s'il n'y en a pas)
//   <workspace>/<Projet>/<Nom>.vi.json       un fichier par VI
//   <workspace>/<Projet>/classes/<Classe>/<Membre>.vi.json
//                                            un membre d'une classe du projet (0.41) : une méthode, son
//                                            constructeur, son destructeur ; un diagramme au format d'un VI
//   <workspace>/<Projet>/code/               fichiers C et C++ libres du projet (codefiles.h)
//   <workspace>/<Projet>/blocs/              blocs C++ du projet (*.blocks.json, *.h, *.cpp)
//   <workspace>/<Projet>/dll/                bibliothèques (DLL) du projet (0.49) : <nom>.json, <nom>.h, et la DLL (dll.h)
//   <workspace>/<Projet>/ihm/<vue>/          une vue web du projet : son modèle, vue.ihm.json, sa page et ses fichiers (view.h)
//   <workspace>/<Projet>/build/              produits : gen/ (C++ généré), bin/ (exécutable)
#pragma once

#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "blocks.h"
#include "codefiles.h"
#include "json.h"
#include "options.h"
#include "util.h"

namespace fl {

extern const char* const kViExt;         // ".vi.json"
extern const int kViFormat;              // le format des VI que cette version écrit (model.cpp dit leur histoire)
extern const char* const kProjectFile;   // "project.json"
extern const int kProjectFormat;         // le plus récent format de project.json que cette version lit : 3
extern const char* const kProjectText;   // « text » : la sorte (« kind ») d'un projet purement textuel
extern const char* const kGlobalsFile;   // "globals.json"
extern const char* const kMacrosFile;    // "macros.json" : macros du projet (0.25)
extern const char* const kTypesFile;     // "types.json" : types nommés du projet, les clusters (0.38)
extern const char* const kClassesDir;    // "classes" : un dossier par classe du projet, ses membres (0.41)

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
extern const char* const kNodeTask;        // "task"      : tâche, son cadre s'exécute dans un fil d'exécution à lui (0.29)
extern const char* const kNodeExclusive;   // "exclusive" : section exclusive, son cadre s'exécute sous un verrou (0.33)
// Structure de spécialisation (0.57) : dans un VI générique, un cadre par sorte de type ; chaque instance du VI garde le premier
// cadre dont les types (« values ») conviennent à son T, ou le cadre par défaut (« default »).
extern const char* const kNodeSpecialize;  // "specialize"
// Structure d'événements (format 46) : un cadre par événement de l'IHM — « valeur changée » d'une commande, « fenêtre
// fermée », « délai écoulé », ou ce qu'on fait d'un élément sans rien y régler : un clic, une touche (format 51). Elle
// attend le prochain événement que ses cadres traitent, et exécute le cadre qui le traite. Chaque cadre dit les siens
// (« values », voir Diagram).
extern const char* const kNodeEvent;       // "event"
// Les événements d'un cadre : la clé « event » de chacun, et ce qu'elle vaut.
extern const char* const kEventValue;      // "value"   : la commande « var » a été réglée dans la fenêtre ; « last » : ne garder que le dernier
extern const char* const kEventClosed;     // "closed"  : l'utilisateur ferme la fenêtre
extern const char* const kEventTimeout;    // "timeout" : rien n'est venu dans le délai de la structure
// Un geste de l'utilisateur sur un élément de l'IHM (format 51 des VI, format 9 des vues). Un cadre le traite (« event »), sur
// l'élément qui montre une variable (« var »), sur un élément de la vue web, par son ID (« element »), sur un décor de la
// face-avant du VI (« decor », son identifiant) ; sans l'un d'eux, dans la fenêtre. Un élément nomme pour lui un VI de rappel
// (« onClick »…), comme « on » pour sa valeur. Ce qu'on fait dans un tableur, dans un arbre — une case changée ou choisie, une
// branche ouverte ou refermée — en est aussi (format 53 des VI, format 10 des vues), et ne se dit que de lui ; de même une
// fenêtre qu'il ferme (format 56 des VI, format 12 des vues).
struct IhmGesture {
    const char* event;      // « click » : dans un cadre, et entre le programme et sa page (resources/panel_events.h)
    const char* key;        // « onClick » : la clé de son VI de rappel, sur un élément
    const char* said;       // « clic » : comme on le dit
    const char* constant;   // « kEventClick » : sa sorte, dans la bibliothèque d'exécution
    bool window;            // la fenêtre le reçoit aussi : un clic, une touche ; pas le clavier qui va d'un élément à un autre
    const char* form;       // la seule sorte où il se fait : « table », « tree » (format 53), « popup » (56) ; vide : n'importe laquelle
};
const std::vector<IhmGesture>& ihmGestures();
const IhmGesture* ihmGesture(const std::string& event);   // nul : aucun ne porte ce mot
extern const char* const kNodeProp;        // "prop"      : propriétés d'une valeur (props.class, props.items), 0.19
extern const char* const kNodeMethod;      // "method"    : méthode d'une valeur (props.class, props.method), 0.19
// Arguments de l'entrée et de la sortie répétables du VI (0.22) : leur nombre, la valeur suivante, et
// l'écriture de la sortie suivante. Sous la forme « liste variable du C », c'est ainsi seulement que le VI
// les lit et les écrit.
extern const char* const kNodeArgCount;    // "argcount"  : « Nombre d'arguments »
extern const char* const kNodeArgNext;     // "argnext"   : « Argument suivant »
extern const char* const kNodeArgWrite;    // "argwrite"  : « Écrire l'argument suivant »
// Nœuds de format (0.24) : leur format (props.format) en fait les broches, une par conversion (formats.h).
extern const char* const kNodeFormat;      // "format"    : « Formater », une chaîne mise en forme (snprintf)
extern const char* const kNodePrintf;      // "printf"    : « Afficher selon un format » (printf)
extern const char* const kNodeScan;        // "scan"      : « Lire selon un format » (sscanf)
extern const char* const kNodeMacro;       // "macro"     : « Valeur d'une macro » (props.name), 0.25
extern const char* const kNodeMacroCall;   // "macrocall" : « Appeler une macro » (props.name, props.repeat), 0.28
// Clusters (0.38) : props.type nomme le type du projet, props.items les champs montrés, par leur identifiant.
extern const char* const kNodeBundle;      // "bundle"    : « Assembler », un cluster à partir de ses champs
extern const char* const kNodeUnbundle;    // "unbundle"  : « Désassembler », les champs d'un cluster
// Les deux nœuds d'une énumération du projet (0.39), props.type : son nom.
extern const char* const kNodeEnum;        // "enum"      : « Constante », l'un de ses noms (props.value : l'identifiant de la valeur)
extern const char* const kNodeToEnum;      // "toenum"    : « Vers l'énumération », d'un entier ou d'une chaîne
// Les nœuds d'une classe du projet (0.41), props.type : son nom. Le fil d'une classe porte une référence à un objet.
extern const char* const kNodeNew;         // "new"       : « Instancier », un objet neuf (les entrées de son constructeur)
extern const char* const kNodeInvoke;      // "invoke"    : « Méthode », l'une de ses méthodes (props.method : le nom du membre)
extern const char* const kNodeDelete;      // "delete"    : « Détruire », l'objet libéré (son destructeur exécuté)
extern const char* const kNodeSelf;        // "self"      : « Cet objet », dans un membre de la classe : l'objet sur lequel il s'exécute
// « Méthode parente » (0.44), comme le nœud Call Parent Method de LabVIEW : dans un membre d'une classe dérivée, il
// exécute ce membre tel que la classe de base le définit (une méthode redéfinie, ou le constructeur). Aucune propriété :
// le membre où il est posé dit tout.
extern const char* const kNodeParent;      // "parent"
// Les deux nœuds de l'appel (0.55) : ce que le VI apprend de l'appel qui l'exécute, que le générateur lui passe en arguments
// cachés. « Lieu de l'appel » donne le VI et le bloc appelants, le fichier et la ligne du C++ de l'appel ; « Texte de
// l'argument » ce qui est câblé, à l'appel, sur une entrée du VI (props.var : la variable de cette entrée).
extern const char* const kNodeCallSite;    // "callsite"
extern const char* const kNodeArgText;     // "argtext"
// La surcharge (0.45) : « Instancier », et « Méthode parente » dans un constructeur, choisissent le constructeur qu'ils
// exécutent parmi ceux de la classe (props.ctor : son nom de membre) ; sans choix, le premier, dans l'ordre des noms.
extern const char* const kPropCtor;        // "ctor"
// « Propriétés » d'un objet (0.42), comme le Property Node de LabVIEW : props.type, la classe ; props.items, une ligne par
// attribut, dans l'ordre où elles s'exécutent : son identifiant pour une lecture (« f2 »), précédé de « = » pour une
// écriture (« =f2 »).
extern const char* const kNodeObjProp;     // "objprop"
// « Propriétés » d'un élément de l'IHM (format 47), comme le Property Node d'un contrôle de LabVIEW : il lit et écrit,
// pendant que le programme tourne, les réglages de la fiche d'un élément — ceux de la table des éléments
// (resources/ihm.elements.json). Sa cible, l'une de cinq propriétés : « var », une variable du VI, et « global », une
// variable globale du projet — tous les éléments qui la montrent, sur la face-avant comme sur la vue web — ; « element »,
// un élément de la vue web du projet, par son nom ; « decor », un décor de la face-avant du VI, par son identifiant ;
// « wired » (vrai, format 54), l'élément dont l'ID arrive sur un fil, à la broche « id » du nœud. « kind », avec « wired »
// seulement : la sorte d'élément qu'on y attend, une forme ou un décor de la table ; sans elle, n'importe laquelle.
// props.items : une ligne par réglage, dans l'ordre où elles s'exécutent : sa clé pour une lecture (« max »), précédée
// de « = » pour une écriture (« =max »).
extern const char* const kNodeIhmProp;     // "ihmprop"
extern const char* const kIhmPropVar;      // "var"
extern const char* const kIhmPropGlobal;   // "global"
extern const char* const kIhmPropElement;  // "element"
extern const char* const kIhmPropDecor;    // "decor"
extern const char* const kIhmPropWired;    // "wired"
extern const char* const kIhmPropKind;     // "kind"
extern const char* const kPinIhmId;        // "id"     : l'ID reçu ; aucun réglage de la table ne s'appelle ainsi
// « Méthode » d'un élément de l'IHM (format 52), comme l'Invoke Node d'un contrôle de LabVIEW : il fait faire quelque chose à
// un élément, ou à la fenêtre du programme, pendant qu'il tourne. Sa cible est l'une des cinq de « Propriétés », ou la
// fenêtre (« window » : vrai). « method » : la méthode, l'une de celles de la table des éléments (« methods »,
// resources/ihm.elements.json) ; ses entrées sont les broches du nœud.
extern const char* const kNodeIhmCall;     // "ihmcall"
extern const char* const kIhmCallWindow;   // "window"
extern const char* const kIhmCallMethod;   // "method"
// Le VI de rappel d'un élément de l'IHM (format 50 des VI, format 7 des vues), comme la fonction de rappel d'un contrôle
// de LabWindows/CVI : la clé « on » d'un élément lié à une commande — sur une face-avant (PanelItem), sur une vue web
// dessinée (ViewItem, view.h) — nomme un VI du projet, que le programme appelle quand l'utilisateur règle la commande
// (view.h, « Les VI de rappel de l'IHM »).
extern const char* const kPanelOn;         // "on"
extern const char* const kPanelPageVar;    // "pageVar" : la variable qui dit l'onglet montré par des onglets (format 48)
extern const char* const kPanelMenuVar;    // "menuVar" : celle qui reçoit l'article choisi dans une barre de menus (format 49)
// Une fenêtre de l'IHM en plus de la sienne (format 56 des VI, format 12 des vues), comme les panels de LabWindows/CVI : un
// décor d'une face-avant, un élément d'une vue, de sorte « popup », qui en contient d'autres comme un panneau (« in »), et
// que le programme ouvre et ferme. « parent » dit celle dont elle dépend — une autre fenêtre, par son identifiant, ou la
// fenêtre principale (kPopupMain) — : elle s'affiche dans elle, et se ferme avec elle. Sans lui, c'est une vraie fenêtre, à
// part.
extern const char* const kPopupKind;       // "popup"
extern const char* const kPopupMain;       // "!main"
// Ce que fait un bouton ou un article de menu d'une vue (« to ») : « # » suivi du nom d'une fenêtre l'ouvre ; ceci referme
// celle où il est.
extern const char* const kPopupClose;      // "!close"
// Met au propre les réglages des fenêtres d'une IHM, chacune par son identifiant et par ce qui la décrit, dans leur ordre. Un
// parent qui ne tient pas — inconnu, qui fermerait une boucle, une chaîne de plus de huit fenêtres — est retiré, et rendu :
// la fenêtre ne dépend alors de rien.
struct PopupFault {
    enum class Why { Unknown, Loop, Deep };
    std::string id;
    std::string parent;
    Why why = Why::Unknown;
};
std::vector<PopupFault> settlePopups(const std::vector<std::pair<std::string, Json*>>& popups);
// Les clés d'un élément qui nomment un VI de rappel : « on », puis celle de chaque geste. Et ceux qu'un élément nomme :
// fn(clé, nom du VI), dans cet ordre.
const std::vector<std::string>& callbackKeys();
template <typename Fn>
void forEachCallback(const Json& element, Fn&& fn)
{
    for (const std::string& key : callbackKeys())
        if (const std::string vi = element[key].asString(); !vi.empty()) fn(key, vi);
}
// Les membres de classe (0.47) : « Propriétés » de la classe, sans objet (props.static : true), lit et écrit ses attributs de
// classe et lit ses constantes ; « Méthode » appelle une méthode de classe sans objet, d'après la méthode elle-même.
extern const char* const kPropStatic;      // "static"
// Les rôles d'un membre de classe (0.41), clé « role » de son fichier ; une méthode n'en écrit pas.
extern const char* const kRoleMethod;        // "method"
extern const char* const kRoleConstructor;   // "constructor"
extern const char* const kRoleDestructor;    // "destructor"
// Les opérateurs d'une classe (0.46) : une méthode qui porte la clé « operator » définit cet opérateur pour les objets de sa
// classe. Les blocs « Additionner », « Soustraire », « Multiplier », « Diviser », « Égal ? » et « Inférieur ? » l'appliquent
// quand leur entrée x reçoit un tel objet ; « Différent ? » nie « == », « Supérieur ? », « Supérieur ou égal ? » et
// « Inférieur ou égal ? » passent par « < », entrées échangées ou résultat nié.
bool isOperatorSymbol(const std::string& op);            // « + », « - », « * », « / », « == », « < »
std::string operatorFunction(const std::string& op);     // le nom de sa fonction, que montre l'éditeur : « opérateur + »
std::string operatorMemberName(const std::string& op);   // le nom de fichier que l'éditeur lui donne : « Additionner »
std::string operatorAscii(const std::string& op);        // pour les noms du code généré : « plus »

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
extern const char* const kDisableMacro;    // "macro" : Actif si props.condition est vraie à la compilation (#if), Inactif sinon (0.25)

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
// Tâche, sur son bord gauche (0.33) :
extern const char* const kPinToken;          // "token"   : jeton d'arrêt qu'elle prend ; non câblée, celui de qui la lance
// Section exclusive, sur son bord gauche (0.33) :
extern const char* const kPinLock;           // "lock"    : verrou ou sémaphore qu'elle tient ; non câblée, celui des variables partagées
// Structure d'événements (format 46), sur son bord gauche :
extern const char* const kPinTimeout;        // "timeout" : le délai de l'attente, en millisecondes ; non câblée, elle attend sans délai
// et dans chaque cadre, ce que le cadre apprend de l'événement :
extern const char* const kPinEventSource;    // "source"  : le nom de la commande réglée, l'ID de l'élément ; vide pour un autre événement
extern const char* const kPinEventValue;     // "value"   : sa valeur
extern const char* const kPinEventBefore;    // "before"  : celle qu'elle avait juste avant
extern const char* const kPinEventTime;      // "time"    : l'instant du geste, en millisecondes, sur le compteur de « Compteur (ms) »
extern const char* const kPinEventWhat;      // "what"    : un geste (format 51) : lequel, en un mot, « clic », « touche »…
extern const char* const kPinEventX;         // "x"       : un clic : où, en pixels, depuis le coin haut gauche de l'élément
extern const char* const kPinEventY;         // "y"
extern const char* const kPinEventKey;       // "key"     : une touche : laquelle, « A », « Entrée », « Ctrl+S »
extern const char* const kPinEventRow;       // "row"     : une case d'un tableur (format 53) : sa ligne, à partir de 0 ; −1 : une colonne entière
extern const char* const kPinEventCol;       // "col"     : sa colonne, à partir de 0 ; −1 : une ligne entière
extern const char* const kPinEventName;      // "name"    : le nom de sa colonne ; celui d'une branche ouverte ou refermée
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
//
// Un registre à décalage peut travailler sur une variable ("var" : son identifiant, 0.20) plutôt que
// sur une copie : il lit la variable au début de chaque tour et y écrit, à la fin, la valeur câblée
// à droite. Il n'a pas de valeur initiale à câbler ; à droite et dehors, la valeur de la variable
// après la boucle.
struct Tunnel {
    std::string id;     // identifiant de broche, unique dans la structure
    std::string kind;   // "in", "out", "shift", ou "pass" : passage d'un cadre d'une séquence aux suivants
    double y = 0;       // position le long du bord, relative au coin haut gauche de la structure
    bool indexing = false;
    std::string var;    // registre sur une variable : son identifiant ; vide, le registre travaille sur une copie
};

struct Diagram;
struct Node;

// État normalisé d'une structure de désactivation : kDisableOn, kDisableOff, kDisableDebug ou kDisableMacro.
std::string disableState(const Node& n);
// Boucle While dont la condition se lit « continuer si vrai » (props.condition = "continue"), au
// lieu de « arrêter si vrai ».
bool continuesWhileTrue(const Node& n);
// Boucle For dont les tours s'exécutent en même temps (props.parallel, 0.34), et sur combien de fils
// d'exécution (props.workers) : 0, autant que le processeur a de cœurs ; −1, un par tour ; sinon ce nombre.
bool isParallel(const Node& n);
int parallelWorkers(const Node& n);
// Section exclusive qui ne tient son verrou lecteurs-écrivain que pour lire (props.access = "read", 0.34).
bool readsOnly(const Node& n);
// Le nom d'une tâche (props.name, 0.34), sans espaces autour ; vide si elle n'en a pas.
std::string taskName(const Node& n);
// Les commandes qu'écoute une structure d'événements (format 46) : la variable de chaque « valeur changée » de ses cadres,
// dans l'ordre des cadres, chacune une fois. Vide pour un autre nœud.
std::vector<std::string> eventVars(const Node& n);
// Et celles dont elle attend un geste sur l'élément qui les montre (format 51), de même.
std::vector<std::string> gestureVars(const Node& n);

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
//              pour une structure de spécialisation, les types que le cadre accepte ;
//              pour une structure d'événements, les événements que le cadre traite, un objet chacun :
//              {"event": "value", "var": "v1", "last": true}, {"event": "closed"}, {"event": "timeout"},
//              {"event": "click", "element": "Texte1"} (IhmGesture) ;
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
    // Entrée répétable (0.18) : l'appel a une entrée par élément du tableau, qu'on ajoute comme celles
    // d'Additionner. Sortie répétable (0.21) : l'appel a une sortie par élément, en face de chaque entrée
    // répétable s'il y en a une, comme les éléments d'« Indexer un tableau ».
    bool repeat = false;
    // Forme de la fonction C++ pour ses valeurs (0.22) : vide, un tableau (std::vector) ; « c », la liste
    // variable du C (... et va_list) ; « template », le modèle variadique du C++. Celle de l'entrée
    // répétable vaut pour le VI ; celle d'une sortie répétable, quand le VI n'a pas d'entrée répétable.
    std::string form;

    Json toJson() const;
};

// Macro (0.25) : un #define du projet (macros.json) ou d'un VI (clé « macros »). Son nom est un
// identifiant C ; sa valeur, un texte d'une ligne, vide pour une macro seulement définie. Une macro
// désactivée reste dans la liste et s'écrit en commentaire : c'est ainsi qu'on bascule une compilation
// conditionnelle sans rien effacer.
//
// Depuis la 0.28, une entrée de la liste est aussi :
//   - une macro-fonction, NOM(a, b) : ses paramètres (« params », « ... » en dernier pour une macro
//     variadique) et son corps, qui peut tenir sur plusieurs lignes ; « statement » l'enveloppe dans
//     do { … } while (0), pour qu'elle s'emploie comme une instruction ; « result » dit ce que rend son
//     appel dans un diagramme (« Appeler une macro ») ;
//   - une directive : #ifdef, #ifndef et #undef d'un nom, #if et #elif d'une condition, #else, #endif,
//     #error d'un message. Les directives conditionnelles s'emboîtent dans l'ordre de la liste.
struct Macro {
    std::string directive;              // "" : un #define ; sinon ifdef, ifndef, if, elif, else, endif, undef, error
    std::string name;                   // #define, #ifdef, #ifndef, #undef
    std::string value;                  // #define : sa valeur, son corps ; #if et #elif : la condition ; #error : le message
    std::string description;
    bool active = true;                 // #define, #undef et #error : décochés, ils s'écrivent en commentaire
    bool function = false;              // macro-fonction (0.28)
    std::vector<std::string> params;    // ses paramètres ; « ... » en dernier pour une macro variadique
    bool statement = false;             // son corps s'écrit do { … } while (0)
    std::string result;                 // ce que rend son appel : "" (selon la macro), "first", "none" ou un type

    bool isDefine() const { return directive.empty(); }
    bool variadic() const { return function && !params.empty() && params.back() == "..."; }
    // Ce qu'une version d'avant la 0.28 ne lirait pas : une macro-fonction, une directive.
    bool modern() const { return !directive.empty() || function || statement || !result.empty(); }
    Json toJson() const;
};

// Les directives d'une liste de macros (0.28), dans leur forme écrite (« ifdef » pour #ifdef).
bool isMacroDirective(const std::string& directive);

// Lit une liste de macros ; les entrées mal formées sont écartées et signalées dans warnings.
std::vector<Macro> readMacros(const Json& list, const std::string& origin, std::vector<std::string>& warnings);
// Texte du fichier macros.json : une macro par ligne.
std::string macrosText(const std::vector<Macro>& macros);

extern const char* const kScopeInOut;    // "inout" : entrée et sortie du VI
extern const char* const kAccessRead;    // "read"
extern const char* const kAccessWrite;   // "write"

// Un membre d'une classe (0.41) se désigne, parmi les VI du projet, par « Classe:membre » : le deux-points, qu'aucun
// nom de fichier n'admet, ne se confond avec aucun nom de VI.
std::string memberKey(const std::string& cls, const std::string& member);
// Vrai si la clé est celle d'un membre ; cls et member en reçoivent les deux parties.
bool splitMemberKey(const std::string& key, std::string& cls, std::string& member);
// Une clé de VI permise : un nom de VI, ou celle d'un membre, dont la classe porte un nom de type qui est aussi un
// nom de dossier, et le membre un nom de fichier. why dit ce qui ne va pas.
bool isViKey(const std::string& key, std::string* why = nullptr);

// Un élément de la face-avant d'un VI (0.59) : la commande ou l'indicateur d'une variable (« var », son identifiant), ou
// un décor (« id », « kind » : un texte, un cadre). Sa place, sa taille, son style et ses réglages sont ceux que l'éditeur
// écrit : le cœur les garde tels quels. D'une variable locale, il lit seulement le rôle (« role » : « control », une
// commande ; sinon un indicateur).
//
// Deux décors contiennent d'autres éléments (format 48) : le panneau (« panel ») et les onglets (« tabs », leurs
// « pages »). Un élément dit ce qui le contient (« in », l'identifiant du décor) et son onglet (« page ») ; le cœur
// écarte ce qui ne tient pas — un conteneur inconnu, une boucle, plus de huit l'un dans l'autre — et laisse le dessin à
// l'éditeur et à la page du programme.
//
// Une variable globale du projet s'y pose aussi (« global », son identifiant, format 45) : son rôle se lit de même, et
// tous les VI du programme la lisent et l'écrivent alors à travers la face-avant (faceGlobals, codegen.h). Le VI ne sait
// pas si elle existe encore : c'est l'analyse qui le dit.
//
// Un décor porte deux noms. « id », que rien ne montre et qui ne change pas : c'est lui que visent un nœud « Propriétés » et
// ce qui se range dans un conteneur. « name », son ID pour l'utilisateur : celui de sa fiche, celui que dit le nœud. Chaque
// décor a le sien, à lui seul ; à qui n'en a pas — un fichier d'avant —, la lecture en donne un (« Texte1 », « Cadre2 »).
struct PanelItem {
    std::string var;      // l'identifiant de la variable ; vide pour une globale, pour un décor
    std::string global;   // l'identifiant de la variable globale ; vide sinon
    std::string id;       // l'identifiant du décor ; vide pour une variable
    std::string name;     // l'ID du décor, celui que l'utilisateur voit et règle ; vide pour une variable
    Json data;            // l'élément entier, tel qu'il s'écrit

    bool isControl() const { return data["role"].asString() == "control"; }
    // Un graphe (0.60) : graphe déroulant, graphe, graphe XY. C'est l'éditeur qui le dessine ; le cœur n'en retient que
    // ceci : exécuté depuis sa face-avant, le VI n'écrit pas dans la console une sortie qu'un graphe montre.
    bool isGraph() const
    {
        const std::string style = data["style"].asString();
        return style == "chart" || style == "graph" || style == "xy";
    }
};
// La clé sous laquelle un décor nomme la variable qu'il règle quand on s'en sert : des onglets, une barre de menus ; nulle
// pour un autre élément.
const char* panelTeller(const PanelItem& item);

struct Vi {
    std::string name;          // nom du fichier sans extension ; « Classe:membre » pour un membre de classe (0.41)
    std::string description;
    // Membre d'une classe (0.41) : sa classe et son nom de membre, que donne son dossier (classes/<Classe>/) ; vides
    // pour un VI. Son rôle (méthode, constructeur, destructeur) et sa portée sont écrits dans son fichier.
    std::string cls;
    std::string member;
    std::string role = "method";
    bool isPrivate = false;    // une méthode privée : seuls les membres de sa classe l'appellent
    bool isProtected = false;  // une méthode protégée (0.44) : les membres de sa classe et des classes qui en dérivent
    bool isVirtual = false;    // une méthode virtuelle (0.44) : une classe dérivée peut la redéfinir
    bool isPure = false;       // virtuelle pure (0.44) : sans code ; sa classe est abstraite, et ne s'instancie pas
    // Surcharge (0.45) : le nom de la fonction dont ce VI, ou cette méthode, est une surcharge (clé « overload » de son
    // fichier). Vide : son nom de fichier. Les VI du projet de même nom de fonction, les méthodes d'une classe de même nom
    // de fonction, se distinguent par leurs entrées ; l'éditeur nomme leurs fichiers « Mesure », « Mesure (2) »…
    std::string overload;
    // Opérateur (0.46) : le symbole de l'opérateur que définit cette méthode (clé « operator » de son fichier), « + »,
    // « - », « * », « / », « == » ou « < » ; vide pour une méthode ordinaire. Son nom de fonction est « opérateur + » : les
    // méthodes d'un même opérateur sont ses surcharges, quels que soient leurs noms de fichiers.
    std::string op;
    // Membres de classe (0.47) : une méthode de classe (« static » : true), qui s'exécute sans objet, comme une fonction
    // membre static du C++ ; une méthode constante (« const » : true), dont le diagramme ne change pas l'objet. Une méthode
    // seulement (un opérateur peut être constant) ; l'analyse refuse ce qui ne va pas ensemble.
    bool isStatic = false;
    bool isConst = false;
    bool isMember() const { return !cls.empty(); }
    bool isOperator() const { return !op.empty() && isMember() && role == kRoleMethod; }
    // Le nom de la fonction (0.45) : celui que montre l'éditeur, et que le C++ emploie, partagé par ses surcharges.
    std::string function() const
    {
        if (isOperator()) return operatorFunction(op);
        return !overload.empty() && role == kRoleMethod ? overload : isMember() ? member : name;
    }
    // Donne au VI sa clé : son nom, et pour un membre sa classe et son nom de membre ; un VI perd rôle et portée.
    void setKey(const std::string& key);
    std::vector<Variable> variables;   // locales, entrées et sorties du VI
    std::vector<Macro> macros;         // macros du VI (0.25), définies en tête de son fichier
    // Sa face-avant (0.59) : les éléments que l'on y a posés ou réglés. Une entrée, une sortie qui n'y figure pas a quand
    // même sa commande, son indicateur, que l'éditeur place d'office.
    std::vector<PanelItem> panel;
    const PanelItem* panelItem(const std::string& varId) const;
    const PanelItem* globalItem(const std::string& globalId) const;   // l'élément d'une variable globale posée sur la face-avant
    // L'IHM du programme (0.61, « ihm » de sa face-avant) : quand ce VI est le VI principal du projet, sa face-avant est
    // l'IHM du programme construit, montrée dans une fenêtre à lui. « on » : en service ; « title » : le titre de la
    // fenêtre (vide : le nom du projet) ; « zone » : la partie de la face-avant qu'elle montre (x, y, w, h, en pixels de la
    // feuille) ; « end » : « close » si la fenêtre se ferme quand le diagramme a fini (sinon elle reste) ; « stop » :
    // l'identifiant de la commande booléenne que la fermeture de la fenêtre met à vrai. Nul s'il n'y en a pas.
    Json ihm;
    bool hasIhm() const { return ihm.isObject(); }                          // des réglages d'IHM, en service ou non
    bool ihmOn() const { return ihm.isObject() && ihm["on"].asBool(false); }  // en service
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
    bool hasVarRegisters() const; // registre à décalage qui travaille sur une variable (0.20)
    bool hasRepeatOutputs() const;   // sortie répétable (0.21)
    bool hasVariadic() const;     // forme variadique, ou nœud d'arguments (0.22)
    bool hasFormats() const;      // nœud de format (0.24)
    bool hasMacros() const;       // macro du VI, désactivation selon une condition, valeur d'une macro (0.25)
    bool hasModernMacros() const; // macro-fonction ou directive du VI, appel d'une macro (0.28)
    bool hasTasks() const;        // une tâche (0.29)
    bool hasSync() const;         // section exclusive, jeton d'arrêt d'une tâche, variable d'un type référence (0.33)
    bool hasParallel() const;     // boucle For aux tours parallèles, section de lecture, verrou lecteurs-écrivain ou compteur (0.34)
    bool hasLinks() const;        // variable qui est une liaison, une écoute ou un socket UDP (0.35)
    bool hasWeb() const;          // variable qui est une session web, un serveur HTTP ou une requête reçue (0.36)
    bool hasSsh() const;          // variable qui est une connexion SSH (0.37)
    bool hasNamedTypes() const;   // variable ou broche d'un type nommé du projet, nœud « Assembler » ou « Désassembler » (0.38)
    bool hasNumberTypes() const;  // variable ou broche d'un entier de 8 à 64 bits ou d'un flottant simple, constante typée, énumération (0.39)
    bool hasNestedFields() const; // « Assembler » ou « Désassembler » qui montre le champ d'un champ (0.40)
    bool hasClasses() const;      // membre d'une classe, nœud d'une classe : instancier, appeler, détruire, cet objet (0.41)
    bool hasObjectProperties() const;   // nœud « Propriétés » d'un objet (0.42)
    bool hasInheritance() const;  // méthode protégée, virtuelle ou virtuelle pure, nœud « Méthode parente » (0.44)
    bool hasOverloads() const;    // surcharge d'une fonction, constructeur choisi par « Instancier » ou « Méthode parente » (0.45)
    bool hasOperators() const;    // méthode qui définit un opérateur de sa classe (0.46)
    bool hasClassMembers() const; // méthode de classe ou constante, « Propriétés » de la classe (0.47)
    bool hasWindows() const;      // variable, ou broche d'un nœud de code, qui est une fenêtre (0.48)
    bool hasImages() const;       // variable, ou broche d'un nœud de code, qui est une image (0.50)
    bool hasVideos() const;       // variable, ou broche d'un nœud de code, qui est une caméra ou une vidéo (0.51)
    bool hasSounds() const;       // variable, ou broche d'un nœud de code, qui est un son (0.52)
    bool hasGenerics() const;     // entrée ou sortie générique, « Lieu de l'appel », « Texte de l'argument » (0.55)
    bool hasDicts() const;        // variable, ou broche d'un nœud de code, qui est un dictionnaire (0.56)
    bool hasSpecializations() const;   // structure de spécialisation (0.57)
    bool hasBle() const;          // variable, ou broche d'un nœud de code, qui est un appareil BLE (0.58)
    bool hasPanel() const { return !panel.empty(); }   // face-avant où un élément est posé ou réglé (0.59)
    // hasIhm(), plus haut : réglages de l'IHM du programme (0.61)
    bool hasPanelGlobals() const;   // variable globale du projet posée sur la face-avant
    bool hasEvents() const;         // structure d'événements (format 46)
    bool hasIhmProperties() const;  // nœud « Propriétés » d'un élément de l'IHM (format 47)
    bool hasPanelHolders() const;   // panneau ou onglets sur la face-avant, élément posé dedans (format 48)
    bool hasPanelMenus() const;     // barre de menus sur la face-avant (format 49)
    bool hasPanelDrawings() const;  // trait, forme, horloge sans variable sur la face-avant (format 55)
    bool hasPanelPages() const;     // cadre web sans variable sur la face-avant (format 57)
    bool hasPanelRules() const;     // réglage d'un élément de la face-avant qui suit une valeur (format 58)
    bool hasCallbacks() const;      // VI de rappel d'un élément de la face-avant (format 50)
    // Geste sur un élément : dans une structure d'événements, ou son VI de rappel (format 51) ; inside : seulement ceux d'un
    // tableur, d'un arbre (format 53).
    bool hasGestures(bool inside = false) const;
    bool hasIhmMethods() const;     // nœud « Méthode » d'un élément de l'IHM (format 52)
    bool hasWiredTargets() const;   // nœud « Propriétés » ou « Méthode » dont l'élément arrive sur un fil (format 54)
    bool hasPopups() const;         // fenêtre de plus sur la face-avant, geste ou nœud qui ne s'adresse qu'à une fenêtre (format 56)
    int format() const;           // plus ancien format de fichier capable de représenter ce VI
};

// Type nommé du projet (0.38), dans types.json. Un cluster (« kind » : « cluster ») réunit des champs, chacun
// avec son nom, son type et sa valeur initiale ; il devient une struct de l'espace flt dans le code généré.
// Les VI le désignent par son nom, ses champs par leur identifiant : renommer un champ ne défait aucun fil.
struct TypeField {
    std::string id;
    std::string name;
    std::string type = "f64";   // un type concret : « f64 », « string[] », le nom d'un autre type du projet
    Json def;                   // valeur initiale ; absente : 0, faux, chaîne vide, tableau vide
    std::string description;
    bool isPublic = false;      // attribut d'une classe (0.41) : public (« access » : « public »), sinon privé
    bool isProtected = false;   // protégé (0.44, « access » : « protected ») : ses membres et ceux des classes dérivées
    // Membres de classe (0.47) : un attribut de classe (« static » : true), un seul pour toute la classe ; une constante de
    // classe (« const » : true), un attribut de classe qui ne s'écrit pas, et qui est une valeur.
    bool isStatic = false;
    bool isConst = false;

    Json toJson() const;
};

// Une valeur d'une énumération (0.39) : son nom, et l'entier qu'il vaut. Les VI la désignent par son identifiant :
// la renommer, ou changer ce qu'elle vaut, ne défait aucune constante ni aucun cas.
struct TypeValue {
    std::string id;
    std::string name;
    long long value = 0;        // un entier de 32 bits ; non écrit dans le fichier : la valeur précédente plus un, comme en C
    bool valid = true;          // faux si le fichier écrit pour elle autre chose qu'un entier
    std::string description;

    Json toJson() const;
};

// Une énumération (0.39, « kind » : « enum ») réunit des noms, chacun valant un entier ; elle devient un enum class
// de l'espace flt. Elle a des valeurs (« values ») là où un cluster a des champs (« fields »).
// Une classe (0.41, « kind » : « class ») a des attributs, qui sont ses champs (« fields »), chacun public ou privé ;
// ses membres sont des diagrammes, dans classes/<Classe>/. Elle devient une class C++ de l'espace flt, et son fil
// porte une référence à un objet, flrt::Ref.
// Depuis la 0.44, une classe peut hériter d'une autre (« base » : son nom), sur autant de niveaux que l'on veut, et
// implémenter des interfaces (« interfaces » : leurs noms). Une interface est une classe (« interface » : true) sans
// attribut, dont toutes les méthodes sont virtuelles pures : elle ne dit que leurs entrées et leurs sorties.
struct TypeDef {
    std::string id;
    std::string kind = "cluster";
    std::string name;
    std::string description;
    std::vector<TypeField> fields;
    std::vector<TypeValue> values;
    std::string base;                       // la classe dont elle hérite (0.44) ; vide : aucune
    std::vector<std::string> interfaces;    // les interfaces qu'elle implémente (0.44)
    bool isInterface = false;               // une interface (0.44)
    // Depuis la 0.47 : une classe finale (« final » : true), dont aucune classe ne dérive ; une classe à instance unique
    // (« singleton » : true), dont « Instancier » rend toujours le même objet, créé à son premier usage.
    bool isFinal = false;
    bool isSingleton = false;
    // Un type d'une bibliothèque (0.49) : une struct ou une enum de son en-tête, que le projet emploie sans l'écrire dans
    // types.json ; le nom de la bibliothèque. Vide pour un type du projet.
    std::string library;

    bool isEnum() const { return kind == "enum"; }
    bool isClass() const { return kind == "class"; }
    // Ce que la 0.44 apporte à un type : héritage, interface, attribut protégé. types.json passe alors au format 2.
    bool usesInheritance() const;
    // Ce que la 0.47 apporte : attribut ou constante de classe, classe finale ou à instance unique. Format 3.
    bool usesClassMembers() const;
    Json toJson() const;
    const TypeField* field(const std::string& fieldId) const;
    const TypeValue* value(const std::string& valueId) const;
};

struct DllLibrary;

// Une vue web du projet (view.h) : le dossier ihm/<nom>, dont le modèle, vue.ihm.json, dit la fenêtre, puis soit les éléments
// que l'éditeur visuel y a posés (« items ») et que le programme dessine, soit la page écrite à la main (« page ») ; et les
// variables du VI principal que la vue lit et règle. Le programme sert la page et ses fichiers à sa fenêtre, à la place de la
// face-avant du VI principal. Une vue peut avoir plusieurs écrans (« screens ») : la fenêtre en montre un à la fois.
struct ViewVar {
    std::string var;    // une variable du VI principal : son identifiant (« v3 »), ou son nom
    std::string role;   // pour une variable locale : « control » (la page la règle) ou « indicator » ; vide : un indicateur
};
struct ViewFile {
    std::string path;   // son chemin dans le dossier de la vue, celui que la page demande : « images/fond.png »
    std::uintmax_t size = 0;
};
// Un élément d'une vue dessinée : la commande ou l'indicateur d'une variable (« var »), sous une forme (« kind » : « slider »,
// « led », « chart »… celles d'une face-avant), ou un décor (« kind » : « label », « frame », « image », « html »…). Sa place,
// sa taille et ses réglages sont ceux que l'éditeur écrit : le cœur les garde tels quels (comme PanelItem).
struct ViewItem {
    std::string id;     // son nom dans la vue, unique : « e3 »
    std::string kind;   // sa forme, ou la sorte du décor
    std::string var;    // la variable du VI principal qu'il montre : son identifiant, ou son nom ; vide : un décor, ou pas encore lié.
                        // Des onglets y nomment celle qui dit l'onglet montré ; une barre de menus, celle qui reçoit l'article choisi
    std::string screen; // l'écran où il est, par son nom ; vide : il est sur tous les écrans
    Json data;          // l'élément entier, tel qu'il s'écrit
};
// Un écran d'une vue : la fenêtre en montre un à la fois, le premier au départ. Les éléments restent dans une seule liste ;
// chacun dit l'écran où il est (« screen »), ou n'en dit rien et se voit sur tous.
struct ViewScreen {
    std::string id;     // son nom dans la vue, unique parmi les écrans : « reglages » ; la règle des noms d'éléments
    std::string title;  // ce qu'une barre d'écrans en écrit ; vide : son nom
};
struct View {
    bool code = false;                   // celle d'un projet textuel : ses éléments portent eux-mêmes leur valeur (codeui.h)
    std::string name;                    // le nom de la vue, celui de son dossier
    fs::path dir;                        // <projet>/ihm/<nom>
    int format = 1;
    std::string page;                    // la page écrite à la main : « index.html » ; vide : la vue est dessinée
    bool hasItems = false;               // le modèle a une liste d'éléments (« items »), même vide
    std::vector<ViewItem> items;         // ses éléments, dans l'ordre où ils se dessinent
    std::vector<ViewScreen> screens;     // ses écrans, dans l'ordre ; aucun : la vue n'a qu'un écran, qui ne se nomme pas
    // La vue est dessinée par le programme, d'après ses éléments : elle n'a pas de page écrite à la main.
    bool drawn() const { return page.empty() && hasItems; }
    // La fenêtre, normalisée comme celle d'une face-avant (Vi::ihm) : « title », « w » et « h » en pixels, « start »
    // (« maximized », « fullscreen »), « fit » (« scale »), « end » (« close »), « stop » (une commande booléenne),
    // « theme » (« dark », « system ») et, pour une vue qui a des écrans, « screen » (la variable qui dit l'écran montré).
    // Et la fenêtre elle-même : « kind » (« desktop » : une fenêtre de bureau, que le programme crée et dessine sans
    // navigateur), avec ses réglages à elle — « closable », « resizable », « movable » (false), « top » (true).
    Json window;
    std::vector<ViewVar> vars;           // « vars » : les variables locales liées, et leur rôle
    std::vector<ViewFile> files;         // les fichiers que le programme servira, triés ; le modèle n'en est pas
    std::string digest;                  // l'empreinte du texte d'où vient ce modèle (contentDigest) ; vide : il ne vient pas du disque
    std::vector<std::string> problems;   // ce qui empêche de s'en servir : le dossier manque, le modèle ne se lit pas…
    std::vector<std::string> remarks;    // ce qui y a été écarté, sans l'empêcher
};

struct Project {
    std::string name;
    fs::path dir;
    // Un projet purement textuel (« kind » : « text » dans project.json, textproject.h) : du C et du C++ écrits à la main,
    // dans code/, avec leur propre main. Il n'a ni VI, ni blocs, ni types ; rien n'en est généré, sinon son IHM (codeui.h).
    bool text = false;
    std::string type = "exe";              // ce que le projet produit : « exe », « dll » ou « lib » (une bibliothèque statique)
    std::vector<std::string> exports;      // les VI qu'une bibliothèque exporte, par leur nom (« exports » de project.json)
    bool isLibrary() const { return type != "exe"; }
    std::string mainVi;
    // L'IHM du programme que le projet choisit (« ihm » de project.json) : « web », une vue web, celle de ihm/<ihmView> ;
    // vide : la face-avant du VI principal si elle se dit l'IHM du programme (panel.ihm.on), sinon aucune.
    std::string ihmKind;
    std::string ihmView;
    View view;                             // la vue web, lue avec le projet ; sans nom si le projet n'en a pas
    bool hasView() const { return ihmKind == "web"; }
    std::vector<Variable> globals;         // variables globales, communes à tous les VI
    std::vector<TypeDef> types;            // types nommés du projet (types.json, 0.38)
    std::vector<Macro> macros;             // macros du projet (macros.json, 0.25), vues de tous les VI
    std::string standard = "c++17";        // norme du C++ des programmes : « c++17 », « c++20 » (0.28) ou « c++23 »
    ProjectOptions options;                // ses options de compilation et d'exécution (options.h)
    std::map<std::string, Vi> vis;         // triés par nom
    BlockLibrary blocks;                   // blocs de base + blocs du projet
    std::vector<fs::path> userSources;     // blocs/*.cpp et *.c, compilés avec le programme
    bool hasUserBlocksDir = false;
    std::vector<CodeFile> codeFiles;       // les fichiers C et C++ libres de code/, compilés avec le programme
    std::map<std::string, std::string> drafts;   // leur texte tel que l'éditeur le montre, pas encore enregistré : par leur nom dans code/
    std::vector<std::string> codeFolders;  // les sous-dossiers de code/, même vides
    // Les sources d'un projet textuel que le programme laisse de côté (« exclude » de project.json) : un fichier, ou un dossier entier.
    std::vector<std::string> excluded;
    bool isExcluded(const std::string& codeFile) const;
    std::vector<std::shared_ptr<const DllLibrary>> libraries;   // les bibliothèques de dll/ (0.49)
    std::vector<std::string> warnings;     // fichiers illisibles, blocs invalides…

    const Variable* findGlobal(const std::string& id) const;
    const TypeDef* findType(const std::string& typeName) const;   // le type de ce nom
    // Le nom du type nommé que ce texte de type emploie et que le projet n'a pas ; vide si tout y est.
    std::string missingType(const std::string& typeText) const;
};

// Lit une liste de variables globales : celle de globals.json, ou la clé « globals » d'un
// project.json d'avant la 0.5. Les entrées mal formées sont écartées et signalées dans warnings.
std::vector<Variable> readGlobals(const Json& list, const std::string& origin, std::vector<std::string>& warnings);
// Texte du fichier globals.json : une variable par ligne.
std::string globalsText(const std::vector<Variable>& globals);

// Lit la liste des types de types.json. Les entrées mal formées sont écartées et signalées dans warnings.
std::vector<TypeDef> readTypes(const Json& list, const std::string& origin, std::vector<std::string>& warnings);

// Les accesseurs d'un attribut de la classe cls (0.42) : la méthode publique qui le rend (getter) et celle qui le
// change (setter), reconnues à leur nom et à leur forme. Getter : « get », « lire », « obtenir » ou « read » (« is » ou
// « est » aussi, pour un booléen) suivi du nom de l'attribut, aucune entrée et une seule sortie ; setter : « set »,
// « écrire », « définir », « régler » ou « write » suivi de son nom, une seule entrée et aucune sortie ; ni l'un ni
// l'autre n'a d'entrée ou de sortie répétable. La casse, les accents et les séparateurs ne comptent pas : « get_gain »,
// « getGain », « Lire gain ». La première, dans l'ordre des clés, l'emporte ; vides s'il n'y en a pas. Depuis la 0.45, le
// nom est celui de la fonction, que ses surcharges partagent : parmi les setters de ce nom, celui dont l'entrée est du
// type de l'attribut (fieldType, son texte de type) passe devant. Ce sont des noms de membre, ceux de leurs fichiers.
struct FieldAccessors {
    std::string getter;
    std::string setter;
};
FieldAccessors findFieldAccessors(const Project& project, const std::string& cls, const std::string& fieldName, bool boolean,
                                  const std::string& fieldType = std::string());
// Le nom d'un accesseur que l'éditeur crée (0.43) : « get_ » ou « set_ », puis le nom de l'attribut, dont les espaces
// et les caractères qu'un nom de fichier n'admet pas deviennent « _ » : « gain max » donne « get_gain_max ».
std::string accessorName(const std::string& fieldName, bool setter);
// Le nom d'un accesseur dont l'attribut change de nom (0.43) : sa fin, le nom de l'attribut tel qu'il y est écrit, prend
// le nouveau : « get_gain » et « getGain », de « gain », deviennent « get_pente » et « getPente » pour « pente ». Vide
// si l'accesseur ne finit pas ainsi : il ne peut pas suivre.
std::string renamedAccessor(const std::string& accessor, const std::string& oldField, const std::string& newField);
// Texte du fichier types.json : un type par bloc, un champ par ligne. Au format 1, ou 2 si un type se sert de
// l'héritage (0.44), 3 s'il a un attribut ou une constante de classe, ou s'il est une classe finale ou à instance unique
// (0.47) : une version antérieure ne le lit pas, plutôt que de le lire de travers.
std::string typesText(const std::vector<TypeDef>& types);
extern const int kTypesFormat;   // le plus récent format de types.json que cette version lit : 3
// Les textes de type d'un VI où le type nommé « from » devient « to » : ses variables, les broches de ses nœuds
// de code, ses nœuds « Assembler » et « Désassembler », ceux d'une classe (0.41). Vrai si quelque chose a changé.
bool renameTypeInVi(Vi& vi, const std::string& from, const std::string& to);

// Lit le fichier d'un VI, ou d'un membre de classe (0.41) ; le nom du VI n'est pas posé. Rend faux en disant pourquoi.
bool readViFile(const fs::path& file, Vi& out, std::string& err);

// Charge un projet complet. Les VI illisibles sont signalés dans warnings et ignorés. Les membres d'une classe
// (0.41) sont lus dans classes/<Classe>/ pour chaque classe de types.json, sous la clé « Classe:membre ». bits : une architecture à
// la place de la sienne (« build.bits », options.h).
bool loadProject(const fs::path& dir, Project& out, std::string& err, const std::string& bits = std::string());

}  // namespace fl
