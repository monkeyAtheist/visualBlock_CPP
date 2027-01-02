#include "model.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <utility>

#include "dll.h"
#include "ihmrules.h"
#include "resources.h"
#include "view.h"

namespace fl {

const char* const kViExt = ".vi.json";
const char* const kProjectFile = "project.json";
const int kProjectFormat = 3;   // 3 : il dit des options (« build », « run »…, options.h), ou il est purement textuel (« kind ») ; 2 : il choisit une vue web (« ihm ») ; 1 sinon
const char* const kProjectText = "text";
const char* const kGlobalsFile = "globals.json";
const char* const kMacrosFile = "macros.json";
const char* const kTypesFile = "types.json";
const char* const kClassesDir = "classes";
const char* const kNodeVar = "var";
const char* const kNodeSubVi = "subvi";
const char* const kScopeInOut = "inout";
const char* const kAccessRead = "read";
const char* const kAccessWrite = "write";
const char* const kNodeComment = "comment";
const char* const kNodeCode = "code";
const char* const kNodeProp = "prop";
const char* const kNodeMethod = "method";
const char* const kNodeArgCount = "argcount";
const char* const kNodeArgNext = "argnext";
const char* const kNodeArgWrite = "argwrite";
const char* const kNodeFormat = "format";
const char* const kNodePrintf = "printf";
const char* const kNodeScan = "scan";
const char* const kNodeMacro = "macro";
const char* const kNodeMacroCall = "macrocall";
const char* const kNodeBundle = "bundle";
const char* const kNodeUnbundle = "unbundle";
const char* const kNodeEnum = "enum";
const char* const kNodeToEnum = "toenum";
const char* const kNodeNew = "new";
const char* const kNodeInvoke = "invoke";
const char* const kNodeDelete = "delete";
const char* const kNodeSelf = "self";
const char* const kNodeObjProp = "objprop";
const char* const kNodeIhmProp = "ihmprop";
const char* const kIhmPropVar = "var";
const char* const kIhmPropGlobal = "global";
const char* const kIhmPropElement = "element";
const char* const kIhmPropDecor = "decor";
const char* const kIhmPropWired = "wired";
const char* const kIhmPropKind = "kind";
const char* const kPinIhmId = "id";
const char* const kNodeIhmCall = "ihmcall";
const char* const kIhmCallWindow = "window";
const char* const kIhmCallMethod = "method";
const char* const kPanelOn = "on";
const char* const kPanelPageVar = "pageVar";
const char* const kPanelMenuVar = "menuVar";
const char* const kPopupKind = "popup";
const char* const kPopupMain = "!main";
const char* const kPopupClose = "!close";
const char* const kNodeParent = "parent";
const char* const kNodeCallSite = "callsite";
const char* const kNodeArgText = "argtext";
const char* const kPropCtor = "ctor";
const char* const kPropStatic = "static";
const char* const kRoleMethod = "method";
const char* const kRoleConstructor = "constructor";
const char* const kRoleDestructor = "destructor";

namespace {
// Les opérateurs qu'une méthode peut définir (0.46) : le symbole, le nom de fichier que l'éditeur donne à la méthode, ce
// qu'en disent les noms du code généré.
struct OperatorName {
    const char* op;
    const char* member;
    const char* ascii;
};
const OperatorName kOperators[] = {{"+", "Additionner", "plus"},  {"-", "Soustraire", "minus"}, {"*", "Multiplier", "times"},
                                   {"/", "Diviser", "divide"},    {"==", "Égal", "equal"},       {"<", "Inférieur", "less"}};
const OperatorName* findOperator(const std::string& op)
{
    for (const OperatorName& o : kOperators)
        if (op == o.op) return &o;
    return nullptr;
}
}  // namespace

bool isOperatorSymbol(const std::string& op) { return findOperator(op) != nullptr; }
std::string operatorFunction(const std::string& op) { return "opérateur " + op; }
std::string operatorMemberName(const std::string& op)
{
    const OperatorName* o = findOperator(op);
    return o ? o->member : op;
}
std::string operatorAscii(const std::string& op)
{
    const OperatorName* o = findOperator(op);
    return o ? o->ascii : "operator";
}
const char* const kCodeText = "text";
const char* const kCodeInputs = "inputs";
const char* const kCodeOutputs = "outputs";
const char* const kCodeTitle = "title";
const char* const kNodeWhile = "while";
const char* const kNodeFor = "for";
const char* const kNodeCase = "case";
const char* const kNodeSequence = "sequence";
const char* const kNodeDisable = "disable";
const char* const kNodeTimed = "timed";
const char* const kNodeTry = "try";
const char* const kNodeTask = "task";
const char* const kNodeExclusive = "exclusive";
const char* const kNodeSpecialize = "specialize";
const char* const kNodeEvent = "event";
const char* const kEventValue = "value";
const char* const kEventClosed = "closed";
const char* const kEventTimeout = "timeout";

const std::vector<IhmGesture>& ihmGestures()
{
    static const std::vector<IhmGesture> gestures = {
        {"click", "onClick", "clic", "kEventClick", true, ""},
        {"double", "onDouble", "double clic", "kEventDouble", true, ""},
        {"key", "onKey", "touche", "kEventKey", true, ""},
        {"focus", "onFocus", "focus reçu", "kEventFocus", false, ""},
        {"blur", "onBlur", "focus perdu", "kEventBlur", false, ""},
        {"cell", "onCell", "case changée", "kEventCell", false, "table"},
        {"pick", "onPick", "case choisie", "kEventPick", false, "table"},
        {"open", "onOpen", "branche ouverte", "kEventOpen", false, "tree"},
        {"fold", "onFold", "branche refermée", "kEventFold", false, "tree"},
        {"shut", "onClose", "fenêtre fermée", "kEventShut", false, "popup"},
    };
    return gestures;
}

const IhmGesture* ihmGesture(const std::string& event)
{
    for (const IhmGesture& g : ihmGestures())
        if (event == g.event) return &g;
    return nullptr;
}

const std::vector<std::string>& callbackKeys()
{
    static const std::vector<std::string> keys = [] {
        std::vector<std::string> out = {kPanelOn};
        for (const IhmGesture& g : ihmGestures()) out.push_back(g.key);
        return out;
    }();
    return keys;
}

const char* const kDisableOn = "on";
const char* const kDisableOff = "off";
const char* const kDisableDebug = "debug";
const char* const kDisableMacro = "macro";
const char* const kPinIndex = "i";
const char* const kPinCount = "n";
const char* const kPinStop = "stop";
const char* const kPinSelector = "sel";
const char* const kPinPeriod = "period";
const char* const kPinTurns = "count";
const char* const kPinReset = "reset";
const char* const kPinElapsed = "elapsed";
const char* const kPinLate = "late";
const char* const kPinErrorCode = "code";
const char* const kPinErrorMessage = "message";
const char* const kPinRethrow = "rethrow";
const char* const kPinToken = "token";
const char* const kPinLock = "lock";
const char* const kPinTimeout = "timeout";
const char* const kPinEventSource = "source";
const char* const kPinEventValue = "value";
const char* const kPinEventBefore = "before";
const char* const kPinEventTime = "time";
const char* const kPinEventWhat = "what";
const char* const kPinEventX = "x";
const char* const kPinEventY = "y";
const char* const kPinEventKey = "key";
const char* const kPinEventRow = "row";
const char* const kPinEventCol = "col";
const char* const kPinEventName = "name";

const int kViFormat = 58;   // le format des VI que cette version écrit ; leur histoire, juste après (déclaré dans model.h, 0.43)

namespace {

// Format des fichiers de VI. Un VI est écrit dans le plus ancien format qui sait le représenter : il
// reste lisible par les versions antérieures tant qu'il n'utilise rien de plus récent qu'elles.
//   1 : blocs et fils ;  2 : structures (boucles, condition) ;  3 : tableaux (tunnels indexés) ;
//   4 : variables (table « variables », nœuds « var »). Jusqu'au format 3, les entrées et sorties
//   d'un VI étaient des nœuds « control » et « indicator » : ils sont convertis à la lecture ;
//   5 : séquence, désactivation, condition à plusieurs cas, boucle While « continuer si vrai » ;
//   6 : passage d'un cadre d'une séquence aux suivants ;  7 : boucle cadencée, gestion d'erreur ;
//   8 : tracé d'un fil choisi à la main (« route ») ;  9 : bloc au nombre d'entrées réglé (« repeat ») ;
//   10 : nœud de code C++ (« code ») ;  11 : variable entière affichée en hexadécimal ou en binaire ;
//   12 : entrée et sortie d'un VI, bloc de base aux exemplaires réglés ;
//   13 : registre à décalage qui travaille sur une variable (« var » sur le tunnel, 0.20) ;
//   14 : sortie répétable (« repeat » sur une variable de portée « out », 0.21) ;
//   15 : forme variadique d'une entrée ou d'une sortie répétable (« form »), nœuds d'arguments (0.22) ;
//   16 : nœuds de format (0.24) ;  17 : macros du VI, désactivation selon une condition, valeur d'une macro (0.25) ;
//   18 : macro-fonction et directive dans les macros du VI, appel d'une macro (0.28) ;
//   19 : tâche, une structure dont le cadre s'exécute dans un fil d'exécution à lui (0.29) ;
//   20 : section exclusive, jeton d'arrêt câblé sur une tâche, variable d'un type référence : file
//        d'attente, notificateur, jeton d'arrêt (0.33) ;
//   21 : boucle For aux tours parallèles, section de lecture, variable qui est un verrou lecteurs-écrivain
//        ou un compteur atomique (0.34) ;
//   22 : variable qui est une liaison, une écoute ou un socket UDP (0.35) ;
//   23 : variable qui est une session web, un serveur HTTP ou une requête reçue (0.36) ;
//   24 : variable qui est une connexion SSH (0.37) ;
//   25 : variable ou broche d'un type nommé du projet, « Assembler » et « Désassembler » (0.38) ;
//   26 : nombres de 8 à 64 bits, flottant simple, constante typée, énumération (0.39) ;
//   27 : « Assembler » ou « Désassembler » qui montre le champ d'un champ (0.40) ;
//   28 : membre d'une classe (« role », « access »), nœuds d'une classe : « new », « invoke », « delete », « self » (0.41) ;
//   29 : nœud « Propriétés » d'un objet, « objprop » (0.42) ;
//   30 : méthode protégée (« access » : « protected »), virtuelle (« virtual »), virtuelle pure (« pure »), nœud
//        « Méthode parente », « parent » (0.44) ;
//   31 : surcharge d'une fonction (« overload » : son nom), constructeur choisi par « Instancier » ou par « Méthode
//        parente » (« ctor » dans ses propriétés, 0.45) ;
//   32 : méthode qui définit un opérateur de sa classe (« operator » : son symbole, 0.46) ;
//   33 : méthode de classe (« static »), méthode constante (« const »), « Propriétés » de la classe (« static » dans ses
//        propriétés, 0.47) ;
//   34 : variable, ou broche d'un nœud de code, qui est une fenêtre (« window », 0.48) ;
//   35 : variable, ou broche d'un nœud de code, qui est une image, ou une file, un notificateur d'images (« image »,
//        0.50) ;
//   36 : variable, ou broche d'un nœud de code, qui est une caméra ou une vidéo (« camera », « video », 0.51) ;
//   37 : variable, ou broche d'un nœud de code, qui est un son, ou une file, un notificateur de sons (« sound », 0.52) ;
//   38 : entrée, sortie, entrée et sortie de type générique (« any », « num », « any[] », « num[] ») : un VI générique ;
//        nœuds « Lieu de l'appel » (« callsite ») et « Texte de l'argument » (« argtext », 0.55) ;
//   39 : variable, ou broche d'un nœud de code, qui est un dictionnaire (« dict<string,f64> », 0.56) ;
//   40 : structure de spécialisation (« specialize »), ses cadres et leurs types (« values », « default », 0.57) ;
//   41 : variable, ou broche d'un nœud de code, qui est un appareil BLE connecté (« ble », 0.58) ;
//   42 : face-avant où un élément est posé ou réglé (« panel », ses « items », 0.59) ;
//   43 : réglages de l'IHM du programme (« ihm » de « panel », 0.61) ;
//   44 : la fenêtre de l'IHM au démarrage, agrandie ou en plein écran, et son contenu mis à l'échelle (« start », « fit »
//        de « ihm », 0.62) ;
//   45 : variable globale du projet posée sur la face-avant (« global » d'un élément de « panel »), en commande ou en
//        indicateur ; elle peut être la commande d'arrêt de l'IHM (« stop » de « ihm ») ;
//   46 : structure d'événements (« event »), ses cadres et leurs événements (« values » : « value » d'une commande,
//        « closed », « timeout ») ;
//   47 : nœud « Propriétés » d'un élément de l'IHM (« ihmprop ») : sa cible (« var », « global », « element » ou
//        « decor ») et ses lignes (« items ») ;
//   48 : sur la face-avant, un panneau et des onglets (« kind » : « panel », « tabs » ; leurs « pages », « side »,
//        « pageVar »), et ce qui est posé dedans (« in », « page » d'un élément de « panel ») ;
//   49 : sur la face-avant, une barre de menus (« kind » : « menu » ; ses « menus », « dock », « menuVar ») ;
//   50 : VI de rappel d'un élément de la face-avant (« on » d'un élément de « panel » : le nom d'un VI du projet), que
//        le programme appelle quand l'utilisateur règle sa commande ;
//   51 : gestes de l'utilisateur sur un élément : un clic, un double clic, une touche, le clavier qui y vient ou s'en va
//        (« event » : « click », « double », « key », « focus », « blur », et leur cible, « var », « element » ou
//        « decor », dans un cadre d'une structure d'événements), et leurs VI de rappel (« onClick », « onDouble »,
//        « onKey », « onFocus », « onBlur » d'un élément de « panel ») ;
//   52 : nœud « Méthode » d'un élément de l'IHM (« ihmcall ») : sa cible (« var », « global », « element » ou « decor », ou
//        « window » : la fenêtre) et sa méthode (« method ») ;
//   53 : gestes de l'utilisateur dans un tableur et dans un arbre : une case changée ou choisie, une branche ouverte ou
//        refermée (« event » : « cell », « pick », « open », « fold »), et leurs VI de rappel (« onCell », « onPick »,
//        « onOpen », « onFold » d'un élément de « panel ») ;
//   54 : nœud « Propriétés » ou « Méthode » dont l'élément arrive sur un fil, par son ID (« wired », et la sorte qu'on y
//        attend, « kind ») ;
//   55 : sur la face-avant, un trait, une forme, une horloge sans variable (« kind » : « line », « shape », « clock ») ;
//   56 : sur la face-avant, une fenêtre de plus (« kind » : « popup » ; « parent », « at », « shown », « modal »…), et ce
//        qu'elle contient ; l'utilisateur la ferme (« event » : « shut », et son VI de rappel, « onClose ») ; un nœud
//        « Méthode » ou « Propriétés » qui l'ouvre, la ferme, dit si elle est ouverte ;
//   57 : sur la face-avant, un cadre web sans variable, qui montre la page de sa fiche (« kind » : « web ») ;
//   58 : un réglage d'un élément de la face-avant suit une valeur (« rules » d'un élément de « panel » : ihmrules.h).
// kViFormat, déclaré dans model.h, est défini hors de cet espace anonyme, juste avant lui.
const std::size_t kMaxRoute = 31;    // cotes du tracé d'un fil : toujours en nombre impair
// Un panneau, des onglets sur la face-avant (format 48) : les bornes de ce qu'un VI en enregistre, celles d'une vue
// (view.cpp).
const std::size_t kMaxPanelPages = 100;   // les onglets d'un décor « tabs »
const std::size_t kMaxPanelMenus = 200;   // les menus d'une barre de menus (format 49), leurs articles et leurs séparateurs
const int kMaxPanelDepth = 8;             // les conteneurs autour d'un élément, l'un dans l'autre
const int kMaxPopupDepth = 8;             // les fenêtres dont une fenêtre dépend, l'une de l'autre (format 56)
const int kMaxPopupPlace = 100000;        // la place d'une fenêtre à l'ouverture, en pixels
// L'IHM du programme (0.61) : les bornes de ce qu'un VI en enregistre.
const std::size_t kMaxIhmTitle = 200;   // les octets du titre de la fenêtre
const int kMaxIhmEdge = 100000;         // le coin de la zone, en pixels de la feuille
const int kMinIhmSide = 80;             // ses côtés
const int kMaxIhmSide = 10000;
const int kIhmWidth = 640;              // la zone d'une IHM qui n'en dit pas
const int kIhmHeight = 480;
const double kMaxRouteValue = 100000;
const std::size_t kMaxFrames = 64;   // cas d'une condition, cadres d'une séquence
const char* const kLegacyControl = "control";
const char* const kLegacyIndicator = "indicator";
const int kMaxDepth = 32;          // imbrication maximale des structures
const double kMinStructW = 120;
const double kMinStructH = 80;
const double kMinCodeW = 160;      // nœud de code C++
const double kMinCodeH = 80;

}  // namespace

bool isStructureType(const std::string& type)
{
    return type == kNodeWhile || type == kNodeFor || type == kNodeCase || type == kNodeSequence || type == kNodeDisable ||
           type == kNodeTimed || type == kNodeTry || type == kNodeTask || type == kNodeExclusive || type == kNodeSpecialize ||
           type == kNodeEvent;
}

bool isLoopType(const std::string& type)
{
    return type == kNodeWhile || type == kNodeFor || type == kNodeTimed;
}

bool isReservedPin(const std::string& id)
{
    for (const char* pin : {kPinIndex, kPinCount, kPinStop, kPinSelector, kPinPeriod, kPinTurns, kPinReset, kPinElapsed, kPinLate,
                            kPinErrorCode, kPinErrorMessage, kPinRethrow, kPinToken, kPinLock, kPinTimeout, kPinEventSource, kPinEventValue,
                            kPinEventBefore, kPinEventTime, kPinEventWhat, kPinEventX, kPinEventY, kPinEventKey, kPinEventRow, kPinEventCol, kPinEventName})
        if (id == pin) return true;
    return false;
}

std::size_t minFrames(const std::string& type)
{
    if (type == kNodeTry) return 3;
    if (type == kNodeCase || type == kNodeDisable) return 2;
    return isStructureType(type) ? 1 : 0;
}

std::size_t maxFrames(const std::string& type)
{
    if (type == kNodeCase || type == kNodeSequence || type == kNodeSpecialize || type == kNodeEvent) return kMaxFrames;
    return minFrames(type);
}

std::string disableState(const Node& n)
{
    const std::string state = n.props["state"].asString();
    return state == kDisableOn || state == kDisableDebug || state == kDisableMacro ? state : std::string(kDisableOff);
}

// Les variables que nomment les événements des cadres : ceux de leur valeur, ou les gestes sur l'élément qui les montre.
static std::vector<std::string> namedVars(const Node& n, bool gestures)
{
    std::vector<std::string> vars;
    if (n.type != kNodeEvent) return vars;
    for (const Diagram& frame : n.frames) {
        for (const Json& e : frame.values.items()) {
            const std::string kind = e["event"].asString();
            const std::string var = (gestures ? ihmGesture(kind) != nullptr : kind == kEventValue) ? e["var"].asString() : std::string();
            if (!var.empty() && std::find(vars.begin(), vars.end(), var) == vars.end()) vars.push_back(var);
        }
    }
    return vars;
}

std::vector<std::string> eventVars(const Node& n)
{
    return namedVars(n, false);
}

std::vector<std::string> gestureVars(const Node& n)
{
    return namedVars(n, true);
}

bool continuesWhileTrue(const Node& n)
{
    return n.type == kNodeWhile && n.props["condition"].asString() == "continue";
}

bool isParallel(const Node& n)
{
    return n.type == kNodeFor && n.props["parallel"].asBool(false);
}

int parallelWorkers(const Node& n)
{
    const int workers = n.props["workers"].asInt(0);
    return workers < 0 ? -1 : workers;
}

bool readsOnly(const Node& n)
{
    return n.type == kNodeExclusive && n.props["access"].asString() == "read";
}

std::string taskName(const Node& n)
{
    return n.type == kNodeTask ? trim(n.props["name"].asString()) : std::string();
}

const Tunnel* Node::findTunnel(const std::string& tunnelId) const
{
    for (const Tunnel& t : tunnels)
        if (t.id == tunnelId) return &t;
    return nullptr;
}

const Node* Diagram::findNode(const std::string& id) const
{
    for (const Node& n : nodes)
        if (n.id == id) return &n;
    return nullptr;
}

namespace {

bool readEndpoint(const Json& j, Endpoint& e)
{
    if (!j.isArray() || j.size() != 2 || !j.at(0).isString() || !j.at(1).isString()) return false;
    e.node = j.at(0).asString();
    e.pin = j.at(1).asString();
    return !e.node.empty() && !e.pin.empty();
}

Json endpointJson(const Endpoint& e)
{
    Json a = Json::array();
    a.push(e.node);
    a.push(e.pin);
    return a;
}

// La cible d'un nœud de l'IHM : une seule, la première dite, dans l'ordre « var », « global », « element », « decor », puis
// « wired », vrai ou rien ; « kind » ne va qu'avec lui. Rend vrai s'il en a une.
bool normalizeIhmTarget(Json& props)
{
    bool aimed = false;
    for (const char* target : {kIhmPropVar, kIhmPropGlobal, kIhmPropElement, kIhmPropDecor}) {
        if (!props.has(target)) continue;
        if (aimed || !props[target].isString() || props[target].asString().empty()) props.remove(target);
        else aimed = true;
    }
    const bool wired = !aimed && props[kIhmPropWired].asBool(false);
    if (props.has(kIhmPropWired) && !wired) props.remove(kIhmPropWired);
    if (props.has(kIhmPropKind) && (!wired || !props[kIhmPropKind].isString() || props[kIhmPropKind].asString().empty())) props.remove(kIhmPropKind);
    return aimed || wired;
}

// Le nœud « Méthode » (format 52) : sa cible, ou à défaut la fenêtre, et sa méthode, un texte non vide. Ce qu'il vise et ce
// qu'il lui fait faire se vérifient à l'analyse.
void normalizeIhmCall(Json& props)
{
    const bool aimed = normalizeIhmTarget(props);
    if (props.has(kIhmCallWindow)) {
        if (aimed || !props[kIhmCallWindow].asBool(false)) props.remove(kIhmCallWindow);
        else props.set(kIhmCallWindow, Json(true));
    }
    if (props.has(kIhmCallMethod) && (!props[kIhmCallMethod].isString() || props[kIhmCallMethod].asString().empty())) props.remove(kIhmCallMethod);
}

// Le nœud « Propriétés » d'un élément de l'IHM (format 47) : sa cible, et ses lignes, des textes non vides (« clé » pour une
// lecture, « =clé » pour une écriture). Le reste est écarté ; ce que le nœud vise et ce qu'il montre se vérifient à
// l'analyse.
void normalizeIhmProp(Json& props)
{
    normalizeIhmTarget(props);
    Json items = Json::array();
    for (const Json& item : props["items"].items()) {
        const std::string s = item.isString() ? item.asString() : std::string();
        if (!s.empty() && s != "=") items.push(Json(s));
    }
    props.set("items", items);
}

// Par quoi commence l'ID d'office d'un décor : sa sorte, telle que l'éditeur la nomme (DECOR_STEMS, web/js/doc.js).
std::string decorStem(const std::string& kind)
{
    static const std::map<std::string, std::string> stems = {{"text", "Texte"}, {"frame", "Cadre"}, {"panel", "Panneau"}, {"tabs", "Onglets"}, {"menu", "Menu"},
                                                             {"line", "Trait"}, {"shape", "Forme"}, {"clock", "Horloge"}, {"web", "Page"}, {"popup", "Fenetre"}};
    const auto it = stems.find(kind);
    return it == stems.end() ? "Decor" : it->second;
}

// L'ID des décors d'une face-avant (« name ») : ceux qui en ont un bon, que nul autre n'a pris avant eux, le gardent ; les
// autres en reçoivent un, le nom de leur sorte et le premier numéro libre, dans l'ordre du fichier. Un VI d'avant n'en a
// aucun : lu deux fois, il reçoit deux fois les mêmes, et les enregistre avec lui.
void nameDecors(std::vector<PanelItem>& panel)
{
    std::set<std::string> taken;
    std::vector<PanelItem*> unnamed;
    for (PanelItem& item : panel) {
        if (item.id.empty()) continue;
        const std::string name = item.data["name"].asString();
        if (isItemName(name) && taken.insert(name).second) item.name = name;
        else unnamed.push_back(&item);
    }
    for (PanelItem* item : unnamed) {
        const std::string stem = decorStem(item->data["kind"].asString());
        for (int k = 1; item->name.empty(); ++k)
            if (taken.insert(stem + std::to_string(k)).second) item->name = stem + std::to_string(k);
        item->data.set("name", Json(item->name));
    }
}

struct Reader {
    std::set<std::string> nodeIds;
    std::set<std::string> wireIds;
    int autoId = 0;
    std::string err;

    bool diagram(const Json& d, Diagram& out, int depth)
    {
        if (depth > kMaxDepth) {
            err = "structures imbriquées trop profondément";
            return false;
        }
        for (const Json& nj : d["nodes"].items()) {
            Node n;
            n.id = nj["id"].asString();
            n.type = nj["type"].asString();
            n.x = nj["x"].asNumber();
            n.y = nj["y"].asNumber();
            if (nj["props"].isObject()) n.props = nj["props"];
            if (n.id.empty() || n.type.empty()) {
                err = "nœud sans identifiant ou sans type";
                return false;
            }
            if (!nodeIds.insert(n.id).second) {
                err = "identifiant de nœud en double : " + n.id;
                return false;
            }
            if (n.isStructure() && !structure(nj, n, depth)) return false;
            if (n.type == kNodeCode) {
                n.w = std::max(kMinCodeW, nj["w"].asNumber(280));
                n.h = std::max(kMinCodeH, nj["h"].asNumber(140));
            }
            if (n.type == kNodeIhmProp) normalizeIhmProp(n.props);
            if (n.type == kNodeIhmCall) normalizeIhmCall(n.props);
            out.nodes.push_back(std::move(n));
        }
        for (const Json& wj : d["wires"].items()) {
            Wire w;
            w.id = wj["id"].asString();
            if (!readEndpoint(wj["from"], w.from) || !readEndpoint(wj["to"], w.to)) {
                err = "fil mal formé (« from » et « to » doivent être des paires [nœud, broche])";
                return false;
            }
            while (w.id.empty() || wireIds.count(w.id)) w.id = "w_auto" + std::to_string(++autoId);
            wireIds.insert(w.id);
            readRoute(wj["route"], w.route);
            out.wires.push_back(std::move(w));
        }
        return true;
    }

    // Tracé d'un fil : un nombre impair de cotes. Ce n'est que du dessin : un tracé qui n'a pas
    // cette forme est laissé de côté, et le fil se trace seul, plutôt que de refuser tout le VI.
    static void readRoute(const Json& rj, std::vector<double>& route)
    {
        route.clear();
        if (!rj.isArray() || rj.size() % 2 == 0 || rj.size() > kMaxRoute) return;
        for (const Json& v : rj.items()) {
            const double c = v.isNumber() ? v.asNumber() : std::nan("");
            if (!(c >= -kMaxRouteValue && c <= kMaxRouteValue)) {
                route.clear();
                return;
            }
            route.push_back(std::round(c));
        }
    }

    bool structure(const Json& nj, Node& n, int depth)
    {
        n.w = std::max(kMinStructW, nj["w"].asNumber(240));
        n.h = std::max(kMinStructH, nj["h"].asNumber(160));

        std::set<std::string> tunnelIds;
        for (const Json& tj : nj["tunnels"].items()) {
            Tunnel t;
            t.id = tj["id"].asString();
            t.kind = tj["kind"].asString();
            t.y = tj["y"].asNumber();
            t.indexing = tj["mode"].asString() == "index" && t.kind != "shift";
            if (t.id.empty() || (t.kind != "in" && t.kind != "out" && t.kind != "shift" && t.kind != "pass")) {
                err = "tunnel mal formé dans la structure " + n.id + " (« kind » vaut in, out, shift ou pass)";
                return false;
            }
            if (tj.has("var")) {
                // Registre sur une variable (0.20) : seul un registre à décalage en porte une.
                if (t.kind != "shift" || !tj["var"].isString() || tj["var"].asString().empty()) {
                    err = "tunnel mal formé dans la structure " + n.id + " (« var » ne se porte que sur un registre à décalage, et nomme une variable)";
                    return false;
                }
                t.var = tj["var"].asString();
            }
            if (isReservedPin(t.id)) {
                err = "identifiant de tunnel réservé : " + t.id;
                return false;
            }
            if (!tunnelIds.insert(t.id).second) {
                err = "identifiant de tunnel en double dans la structure " + n.id + " : " + t.id;
                return false;
            }
            n.tunnels.push_back(std::move(t));
        }

        const std::size_t given = nj["frames"].size();
        if (given > maxFrames(n.type)) {
            err = "la structure " + n.id + " a trop de cadres";
            return false;
        }
        n.frames.resize(std::max(given, minFrames(n.type)));
        for (std::size_t k = 0; k < given; ++k) {
            const Json& fj = nj["frames"].at(k);
            Diagram& frame = n.frames[k];
            if (!diagram(fj, frame, depth + 1)) return false;
            frame.w = std::max(0.0, fj["w"].asNumber(0));
            if (n.type == kNodeEvent) frame.values = eventValues(fj["values"]);
            else if (fj["values"].isArray()) frame.values = fj["values"];
            frame.isDefault = n.type != kNodeEvent && fj["default"].asBool(false);
        }
        return true;
    }

    // Les événements que traite un cadre d'une structure d'événements (format 46), un objet chacun : « value », avec la
    // commande qu'il concerne (« var ») et « last » s'il ne faut garder que le dernier ; « closed » ; « timeout » ; un geste
    // (format 51), avec sa cible — « var », « element » ou « decor », la première dite — ou sans elle, dans la fenêtre. Ce
    // que cette version ne connaît pas est écarté, comme un événement dit deux fois dans le cadre.
    static Json eventValues(const Json& values)
    {
        Json out = Json::array();
        std::set<std::string> seen;
        for (const Json& v : values.items()) {
            if (!v.isObject()) continue;
            const std::string kind = v["event"].asString();
            Json e = Json::object();
            e.set("event", kind);
            std::string key = kind;
            if (kind == kEventValue) {
                const std::string var = v["var"].isString() ? v["var"].asString() : std::string();
                if (var.empty()) continue;
                e.set("var", var);
                if (v["last"].asBool(false)) e.set("last", true);
                key += "\n" + var;
            } else if (const IhmGesture* gesture = ihmGesture(kind)) {
                bool aimed = false;
                for (const char* target : {kIhmPropVar, kIhmPropElement, kIhmPropDecor}) {
                    const std::string said = v[target].isString() ? v[target].asString() : std::string();
                    if (aimed || said.empty()) continue;
                    aimed = true;
                    e.set(target, said);
                    key += std::string("\n") + target + "\n" + said;
                }
                if (!aimed && !gesture->window) continue;
            } else if (kind != kEventClosed && kind != kEventTimeout) {
                continue;
            }
            if (seen.insert(key).second) out.push(e);
        }
        return out;
    }
};

// Type déclaré d'une variable : un type concret, ou « auto ».
bool isConcreteTypeName(const std::string& type)
{
    return isConcrete(parseType(type));
}

bool readVariable(const Json& vj, Variable& v)
{
    if (!vj.isObject()) return false;
    v.id = vj["id"].asString();
    v.name = trim(vj["name"].asString());
    v.type = vj["type"].asString("f64");
    v.scope = vj["scope"].asString("local");
    if (vj.has("default")) v.def = vj["default"];
    v.constant = vj["const"].asBool(false);
    v.description = vj["description"].asString();
    const std::string base = vj["base"].asString();
    if ((base == "hex" || base == "bin") && isIntegerBase(parseType(v.type).base)) v.base = base;   // tout entier (0.39)
    v.repeat = vj["repeat"].asBool(false);
    v.form = vj["form"].asString();
    if (v.form != "c" && v.form != "template") v.form.clear();   // une autre valeur : le tableau
    return !v.id.empty();
}

// Commandes et indicateurs d'avant le format 4 : chacun devient une variable et un accès.
void convertLegacyTerminals(Vi& vi)
{
    std::set<std::string> ids;
    std::set<std::string> names;
    std::set<std::string> inputs;   // noms des commandes converties
    for (const Variable& v : vi.variables) {
        ids.insert(v.id);
        names.insert(v.name);
    }
    const auto freshId = [&](const std::string& wanted) {
        std::string id = wanted;
        for (int k = 2; !ids.insert(id).second; ++k) id = wanted + "_" + std::to_string(k);
        return id;
    };
    const auto convert = [&](Node& n, bool control) {
        Variable v;
        v.id = freshId(n.id);
        v.name = trim(n.props["label"].asString());
        v.scope = control ? "in" : "out";
        v.type = n.props["dataType"].asString();
        if (!isConcreteTypeName(v.type)) v.type = control ? "f64" : "auto";
        if (control && n.props.has("default")) v.def = n.props["default"];
        // Une commande et un indicateur pouvaient porter le même libellé ; deux variables de même
        // nom seraient la même variable. La sortie prend un nom à elle. (Deux commandes, ou deux
        // indicateurs, de même libellé étaient déjà une erreur : ils le restent.)
        if (control) {
            inputs.insert(v.name);
        } else if (!v.name.empty() && inputs.count(v.name)) {
            const std::string base = v.name + " (sortie)";
            v.name = base;
            for (int k = 2; names.count(v.name); ++k) v.name = base + " " + std::to_string(k);
        }
        names.insert(v.name);
        vi.converted = true;
        Json props = Json::object();
        props.set("var", v.id);
        props.set("access", control ? kAccessRead : kAccessWrite);
        n.type = kNodeVar;
        n.props = props;
        vi.variables.push_back(std::move(v));
    };
    // Les commandes d'abord : en cas de libellé partagé, c'est l'entrée qui garde le nom.
    forEachNode(vi.diagram, [&](Node& n) {
        if (n.type == kLegacyControl) convert(n, true);
    });
    forEachNode(vi.diagram, [&](Node& n) {
        if (n.type == kLegacyIndicator) convert(n, false);
    });
}

void writeDiagram(std::string& s, const Diagram& d, int indent);

void writeNode(std::string& s, const Node& n, int indent)
{
    const std::string pad(static_cast<std::size_t>(indent), ' ');
    Json j = Json::object();
    j.set("id", n.id);
    j.set("type", n.type);
    j.set("x", n.x);
    j.set("y", n.y);
    if (n.isStructure() || n.type == kNodeCode) {
        j.set("w", n.w);
        j.set("h", n.h);
    }
    if (n.props.isObject() && n.props.size() > 0) j.set("props", n.props);
    if (!n.isStructure()) {
        s += pad + j.dumpInline();
        return;
    }
    Json tunnels = Json::array();
    for (const Tunnel& t : n.tunnels) {
        Json tj = Json::object();
        tj.set("id", t.id);
        tj.set("kind", t.kind);
        tj.set("y", t.y);
        if (t.indexing) tj.set("mode", "index");
        if (!t.var.empty()) tj.set("var", t.var);
        tunnels.push(tj);
    }
    j.set("tunnels", tunnels);

    // Les cadres s'écrivent sur plusieurs lignes, à la suite de la ligne du nœud.
    std::string head = j.dumpInline();
    head.pop_back();   // accolade fermante
    s += pad + head + ", \"frames\": [";
    for (std::size_t k = 0; k < n.frames.size(); ++k) {
        const Diagram& frame = n.frames[k];
        s += k ? ",\n" : "\n";
        s += pad + "  {\n";
        // Ce qui est propre au cadre : sa largeur (séquence à plat), les valeurs de son cas (condition).
        if (frame.w > 0) s += pad + "    \"w\": " + Json::numberToString(frame.w) + ",\n";
        if (frame.values.isArray()) s += pad + "    \"values\": " + frame.values.dumpInline() + ",\n";
        if (frame.isDefault) s += pad + "    \"default\": true,\n";
        writeDiagram(s, frame, indent + 4);
        s += pad + "  }";
    }
    s += "\n" + pad + "]}";
}

void writeDiagram(std::string& s, const Diagram& d, int indent)
{
    const std::string pad(static_cast<std::size_t>(indent), ' ');
    s += pad + "\"nodes\": [";
    for (std::size_t i = 0; i < d.nodes.size(); ++i) {
        s += i ? ",\n" : "\n";
        writeNode(s, d.nodes[i], indent + 2);
    }
    s += d.nodes.empty() ? "],\n" : "\n" + pad + "],\n";
    s += pad + "\"wires\": [";
    for (std::size_t i = 0; i < d.wires.size(); ++i) {
        const Wire& w = d.wires[i];
        Json j = Json::object();
        j.set("id", w.id);
        j.set("from", endpointJson(w.from));
        j.set("to", endpointJson(w.to));
        if (!w.route.empty()) {
            Json route = Json::array();
            for (const double c : w.route) route.push(Json(c));
            j.set("route", route);
        }
        s += i ? ",\n" : "\n";
        s += pad + "  " + j.dumpInline();
    }
    s += d.wires.empty() ? "]\n" : "\n" + pad + "]\n";
}

// Une fenêtre de plus (format 56).
bool isPanelPopup(const PanelItem& item) { return !item.id.empty() && item.data["kind"].asString() == kPopupKind; }

// Un décor qui contient d'autres éléments : un panneau, des onglets, une fenêtre.
bool holdsPanelItems(const PanelItem& item)
{
    if (item.id.empty()) return false;
    const std::string kind = item.data["kind"].asString();
    return kind == "panel" || kind == "tabs" || kind == kPopupKind;
}

// Une barre de menus (format 49).
bool isPanelMenu(const PanelItem& item) { return !item.id.empty() && item.data["kind"].asString() == "menu"; }

// Les menus d'une barre de menus sur la face-avant : ceux d'une vue (readMenus, view.cpp), sans l'écran où mène un
// article — une face-avant n'en a pas. Un menu dit son nom, son titre, s'il est grisé, et ses « items » : des articles,
// qui disent de même les leurs, et des séparateurs ({ "sep": true }). Ce qui ne tient pas est écarté : un nom qui ne
// convient pas, ou qui sert déjà dans la barre ; une ligne de trop.
Json panelMenus(const Json& said)
{
    std::set<std::string> names;
    std::size_t lines = 0;
    const auto entry = [&](const Json& ej, Json& out) {
        const std::string id = ej["id"].asString();
        if (lines >= kMaxPanelMenus || !ej["id"].isString() || !isItemName(id) || !names.insert(id).second) return false;
        ++lines;
        out = Json::object();
        out.set("id", Json(id));
        if (ej["title"].isString() && !ej["title"].asString().empty()) out.set("title", ej["title"]);
        if (ej["dimmed"].asBool()) out.set("dimmed", Json(true));
        return true;
    };
    Json menus = Json::array();
    for (const Json& mj : said.items()) {
        Json menu;
        if (!entry(mj, menu)) continue;
        Json articles = Json::array();
        for (const Json& aj : mj["items"].items()) {
            Json article = Json::object();
            if (aj["sep"].asBool()) {
                if (lines >= kMaxPanelMenus) break;
                ++lines;
                article.set("sep", Json(true));
            } else if (!entry(aj, article)) {
                continue;
            }
            articles.push(article);
        }
        if (articles.size() > 0) menu.set("items", articles);
        menus.push(menu);
    }
    return menus;
}

// Les réglages qu'une fenêtre est seule à avoir (format 56), dans l'ordre de la table des éléments.
const char* const kPopupKeys[] = {"parent", "at", "shown", "modal", "closable", "movable", "resizable", "top"};

// Un panneau, des onglets sur la face-avant (format 48), tels que l'éditeur les lit aussi (settleHolders, web/js/doc.js).
// Des onglets disent leurs « pages » ([{ id, title }] : un nom qui convient, une fois chacun, cent au plus), le côté de
// leur barre (« side » : « bottom », « left », « right », « none » ; en haut, d'office, ne s'écrit pas) et la variable de
// l'onglet montré (« pageVar » : l'identifiant d'une variable du VI, ou d'une variable globale posée sur sa face-avant —
// variables, globals). Un élément dit ce qui le contient (« in » : l'identifiant d'un panneau ou d'onglets de cette
// face-avant) et, dans des onglets, son onglet (« page », un des leurs ; sans rien dire, le premier). Ce qui ne tient pas
// est écarté : l'élément est alors sur la feuille. Les deux règles qui gardent un arbre sont celles des vues
// (readHolders, view.cpp) : dans l'ordre de la liste, l'élément qui fermerait une boucle ; puis, de la feuille vers le
// fond, celui qui aurait plus de huit conteneurs autour de lui.
// Et une barre de menus (format 49) : ses « menus » (panelMenus), le bord où elle se colle (« dock » : « bottom »,
// « left », « right » ; en haut, d'office, ne s'écrit pas) et la variable qui reçoit le nom de l'article choisi
// (« menuVar », comme « pageVar »).
void settlePanelHolders(std::vector<PanelItem>& panel, const std::set<std::string>& variables, const std::set<std::string>& globals)
{
    const auto keyOf = [](const PanelItem& item) { return !item.var.empty() ? "v\n" + item.var : !item.global.empty() ? "g\n" + item.global : "d\n" + item.id; };
    // La variable que nomme un décor sous cette clé : une du VI, ou une globale posée sur sa face-avant ; sinon, rien.
    const auto settleVar = [&](PanelItem& item, const char* key) {
        const std::string id = item.data[key].asString();
        if (!item.data[key].isString() || (!variables.count(id) && !globals.count(id))) item.data.remove(key);
    };
    // Les fenêtres (format 56) : aucune n'est dans rien, et chacune dit celle dont elle dépend.
    std::vector<std::pair<std::string, Json*>> popups;
    for (PanelItem& item : panel)
        if (isPanelPopup(item)) popups.emplace_back(item.id, &item.data);
    settlePopups(popups);
    std::map<std::string, std::size_t> holders;   // la clé d'un décor qui contient -> son rang dans la liste
    for (std::size_t k = 0; k < panel.size(); ++k) {
        PanelItem& item = panel[k];
        if (isPanelMenu(item)) {
            if (const Json menus = panelMenus(item.data["menus"]); menus.size() > 0) item.data.set("menus", menus);
            else item.data.remove("menus");
            const std::string dock = item.data["dock"].asString();
            if (dock != "bottom" && dock != "left" && dock != "right") item.data.remove("dock");
            settleVar(item, kPanelMenuVar);
        }
        if (!holdsPanelItems(item)) continue;
        holders[keyOf(item)] = k;
        if (item.data["kind"].asString() != "tabs") continue;
        Json pages = Json::array();
        std::set<std::string> names;
        for (const Json& pj : item.data["pages"].items()) {
            const std::string id = pj["id"].asString();
            if (pages.size() >= kMaxPanelPages || !pj["id"].isString() || !isItemName(id) || !names.insert(id).second) continue;
            Json page = Json::object();
            page.set("id", Json(id));
            if (pj["title"].isString() && !pj["title"].asString().empty()) page.set("title", pj["title"]);
            pages.push(page);
        }
        if (pages.size() > 0) item.data.set("pages", pages);
        else item.data.remove("pages");
        const std::string side = item.data["side"].asString();
        if (side != "bottom" && side != "left" && side != "right" && side != "none") item.data.remove("side");
        settleVar(item, kPanelPageVar);
    }
    // Qui est dans quoi : la clé d'un élément -> celle de son conteneur.
    std::map<std::string, std::string> inside;
    for (const PanelItem& item : panel) {
        const std::string to = "d\n" + item.data["in"].asString();
        if (!item.data["in"].isString() || !holders.count(to)) continue;
        const std::string key = keyOf(item);
        bool loop = false;
        for (std::string k = to;;) {
            if (k == key) {
                loop = true;
                break;
            }
            const auto up = inside.find(k);
            if (up == inside.end()) break;
            k = up->second;
        }
        if (!loop) inside[key] = to;
    }
    std::map<std::string, int> depth;
    for (const PanelItem& start : panel) {
        std::vector<std::string> chain;
        std::string k = keyOf(start);
        while (inside.count(k) && !depth.count(k)) {
            chain.push_back(k);
            k = inside[k];
        }
        int d = depth.count(k) ? depth[k] : 0;
        for (auto it = chain.rbegin(); it != chain.rend(); ++it) {
            ++d;
            if (d > kMaxPanelDepth) {
                inside.erase(*it);
                d = 0;
            }
            depth[*it] = d;
        }
    }
    for (PanelItem& item : panel) {
        const auto in = inside.find(keyOf(item));
        if (in == inside.end()) {
            item.data.remove("in");
            item.data.remove("page");
            continue;
        }
        if (!item.data.has("page")) continue;
        const PanelItem& holder = panel[holders[in->second]];
        const std::vector<Json>& pages = holder.data["pages"].items();
        const std::string page = item.data["page"].asString();
        if (holder.data["kind"].asString() != "tabs" || std::none_of(pages.begin(), pages.end(), [&](const Json& pj) { return pj["id"].asString() == page; }))
            item.data.remove("page");
    }
}

}  // namespace

std::vector<PopupFault> settlePopups(const std::vector<std::pair<std::string, Json*>>& popups)
{
    std::vector<PopupFault> faults;
    std::map<std::string, std::string> above;   // une fenêtre -> l'autre dont elle dépend
    std::set<std::string> known;
    for (const auto& popup : popups) known.insert(popup.first);
    const auto release = [&](const std::pair<std::string, Json*>& popup, PopupFault::Why why) {
        faults.push_back({popup.first, (*popup.second)["parent"].asString(), why});
        popup.second->remove("parent");
        above.erase(popup.first);
    };
    for (const auto& popup : popups) {
        Json& data = *popup.second;
        // Elle n'est dans rien, se voit quel que soit l'écran, et son rang de tabulation n'aurait pas de sens.
        for (const char* key : {"in", "page", "screen", "tab", "invisible"}) data.remove(key);
        // Un réglage à sa valeur d'office ne s'écrit pas.
        for (const char* on : {"shown", "modal", "top"})
            if (data.has(on) && !data[on].asBool(false)) data.remove(on);
        for (const char* off : {"closable", "movable", "resizable"})
            if (data.has(off) && data[off].asBool(true)) data.remove(off);
        if (data.has("at")) {
            const std::vector<Json>& said = data["at"].items();
            Json at = Json::array();
            for (const Json& v : said)
                if (v.isNumber() && std::isfinite(v.asNumber())) at.push(Json(static_cast<int>(std::lround((std::min)((std::max)(v.asNumber(), 0.0), double(kMaxPopupPlace))))));
            if (said.size() == 2 && at.size() == 2) data.set("at", at);
            else data.remove("at");
        }
        const std::string parent = data["parent"].asString();
        if (parent.empty()) {
            data.remove("parent");
            continue;
        }
        if (parent == kPopupMain) continue;
        if (!known.count(parent)) {
            release(popup, PopupFault::Why::Unknown);
            continue;
        }
        bool loop = false;
        for (std::string k = parent; !loop;) {
            loop = k == popup.first;
            const auto up = above.find(k);
            if (up == above.end()) break;
            k = up->second;
        }
        if (loop) release(popup, PopupFault::Why::Loop);
        else above[popup.first] = parent;
    }
    for (const auto& popup : popups) {
        int depth = 0;
        for (auto up = above.find(popup.first); up != above.end(); up = above.find(up->second)) ++depth;
        if (depth >= kMaxPopupDepth) release(popup, PopupFault::Why::Deep);
    }
    return faults;
}

bool Vi::fromJson(const Json& j, Vi& out, std::string& err)
{
    if (!j.isObject()) {
        err = "le fichier ne contient pas un objet JSON";
        return false;
    }
    const int format = j["format"].asInt(1);
    if (format > kViFormat) {
        err = "format de VI plus récent que cette version de l'outil";
        return false;
    }
    out.description = j["description"].asString();
    out.converted = false;
    // Membre d'une classe (0.41) : son rôle et sa portée. Une méthode publique n'écrit ni l'un ni l'autre.
    out.role = j["role"].asString(kRoleMethod);
    if (out.role != kRoleConstructor && out.role != kRoleDestructor) out.role = kRoleMethod;
    out.isPrivate = j["access"].asString() == "private";
    // Depuis la 0.44 : protégée, virtuelle, virtuelle pure (qui est aussi virtuelle).
    out.isProtected = j["access"].asString() == "protected";
    out.isPure = j["pure"].asBool(false);
    out.isVirtual = out.isPure || j["virtual"].asBool(false);
    // Une surcharge (0.45) : le nom de sa fonction, un nom de VI permis.
    out.overload = trim(j["overload"].asString());
    if (!out.overload.empty() && !isValidName(out.overload)) {
        err = "nom de fonction surchargée invalide : « " + out.overload + " »";
        return false;
    }
    // Un opérateur de la classe (0.46) : son symbole, sur une méthode seulement ; un constructeur, un destructeur l'ignorent.
    out.op = j["operator"].asString();
    if (!out.op.empty() && !isOperatorSymbol(out.op)) {
        err = "opérateur inconnu : « " + out.op + " » (+, -, *, /, == ou <)";
        return false;
    }
    if (out.role != kRoleMethod) out.op.clear();
    // Une méthode de classe, une méthode constante (0.47) : une méthode seulement.
    out.isStatic = out.role == kRoleMethod && j["static"].asBool(false);
    out.isConst = out.role == kRoleMethod && j["const"].asBool(false);
    out.variables.clear();
    std::set<std::string> varIds;
    for (const Json& vj : j["variables"].items()) {
        Variable v;
        if (!readVariable(vj, v)) {
            err = "variable sans identifiant";
            return false;
        }
        if (!varIds.insert(v.id).second) {
            err = "identifiant de variable en double : " + v.id;
            return false;
        }
        if (v.scope != "in" && v.scope != "out" && v.scope != kScopeInOut) v.scope = "local";   // les globales vivent dans le projet
        v.constant = false;   // seule une globale peut être constante ou porter une description
        v.description.clear();
        out.variables.push_back(std::move(v));
    }
    std::vector<std::string> ignored;   // une macro mal formée : écartée, l'analyse dit ce qui manque
    out.macros = readMacros(j["macros"], "macros", ignored);
    // Sa face-avant (0.59). Un élément dont la variable n'existe plus, ou donné deux fois, est écarté. Celui d'une variable
    // globale du projet (format 45) est gardé : le VI ne la connaît pas, l'analyse dira si elle existe encore.
    out.panel.clear();
    std::set<std::string> placed, placedGlobals;
    for (const Json& pj : j["panel"]["items"].items()) {
        if (!pj.isObject()) continue;
        PanelItem item;
        item.var = pj["var"].asString();
        item.global = item.var.empty() && pj["global"].isString() ? pj["global"].asString() : std::string();
        item.id = item.var.empty() && item.global.empty() ? pj["id"].asString() : std::string();
        if (!item.var.empty() ? !varIds.count(item.var) : item.global.empty() && item.id.empty()) continue;
        const std::string key = !item.var.empty() ? "v\n" + item.var : !item.global.empty() ? "g\n" + item.global : "d\n" + item.id;
        if (!placed.insert(key).second) continue;
        item.data = pj;
        if (!item.var.empty()) item.data.remove("global");   // l'un ou l'autre : la variable du VI passe avant
        // Ses VI de rappel (formats 50 et 51) : le nom d'un VI, pour ce que l'utilisateur règle — l'élément d'une variable, des
        // onglets, une barre de menus —, et pour un geste sur n'importe quel élément. Pour la valeur d'un autre décor, ou sous
        // un nom qu'un VI ne peut pas porter, la clé est écartée ; le VI existe-t-il, convient-il : l'analyse le dit.
        const bool told = item.id.empty() || panelTeller(item) != nullptr;
        for (const std::string& name : callbackKeys()) {
            if (!item.data.has(name)) continue;
            const std::string vi = item.data[name].isString() ? trim(item.data[name].asString()) : std::string();
            if ((name != kPanelOn || told) && isValidName(vi)) item.data.set(name, Json(vi));
            else item.data.remove(name);
        }
        if (!item.global.empty()) placedGlobals.insert(item.global);
        out.panel.push_back(std::move(item));
    }
    // Ses réglages qui suivent une valeur (format 58), celle d'une variable du VI, ou d'une globale posée sur sa face-avant. La sorte de
    // l'élément d'une variable dépend de son type, qu'on ne sait pas encore : un réglage qu'elle n'a pas ne lui fait rien.
    for (PanelItem& item : out.panel) {
        if (!item.data.has("rules")) continue;
        Json known = Json::array();
        for (const Json& rule : item.data["rules"].items())
            if (const std::string id = rule["var"].asString(); varIds.count(id) || placedGlobals.count(id)) known.push(rule);
        if (const Json rules = readRules(known, item.id.empty() ? std::string() : faceDecorKind(item), std::string(), ignored); rules.size() > 0) item.data.set("rules", rules);
        else item.data.remove("rules");
    }
    settlePanelHolders(out.panel, varIds, placedGlobals);   // un panneau, des onglets, ce qu'ils contiennent (format 48) ; une barre de menus (49)
    nameDecors(out.panel);
    // L'IHM du programme (0.61) : ce qu'on en connaît, et rien d'autre. Une zone se mesure en pixels entiers ; la commande
    // d'arrêt doit être une variable du VI, ou une variable globale posée sur sa face-avant (format 45).
    out.ihm = Json();
    if (const Json& ij = j["panel"]["ihm"]; ij.isObject()) {
        const auto whole = [](const Json& v, int low, int high, int def) {
            if (!v.isNumber()) return def;
            const double n = v.asNumber();
            return n < low ? low : n > high ? high : static_cast<int>(n < 0 ? n - 0.5 : n + 0.5);
        };
        Json ihm = Json::object();
        ihm.set("on", Json(ij["on"].asBool(false)));
        std::string title = ij["title"].asString();
        if (title.size() > kMaxIhmTitle) {
            // Coupé entre deux caractères, jamais au milieu de l'un d'eux.
            std::size_t cut = kMaxIhmTitle;
            while (cut > 0 && (static_cast<unsigned char>(title[cut]) & 0xC0) == 0x80) --cut;
            title.resize(cut);
        }
        if (!title.empty()) ihm.set("title", Json(title));
        Json zone = Json::object();
        zone.set("x", Json(whole(ij["zone"]["x"], 0, kMaxIhmEdge, 0)));
        zone.set("y", Json(whole(ij["zone"]["y"], 0, kMaxIhmEdge, 0)));
        zone.set("w", Json(whole(ij["zone"]["w"], kMinIhmSide, kMaxIhmSide, kIhmWidth)));
        zone.set("h", Json(whole(ij["zone"]["h"], kMinIhmSide, kMaxIhmSide, kIhmHeight)));
        ihm.set("zone", zone);
        if (ij["end"].asString() == "close") ihm.set("end", Json("close"));
        const std::string stop = ij["stop"].asString();
        if (!stop.empty() && (varIds.count(stop) || placedGlobals.count(stop))) ihm.set("stop", Json(stop));
        // La fenêtre au démarrage (0.62) : à la taille de la zone (rien d'écrit), agrandie, ou en plein écran ; son contenu :
        // à sa taille (rien d'écrit), ou mis à l'échelle de la fenêtre.
        const std::string start = ij["start"].asString();
        if (start == "maximized" || start == "fullscreen") ihm.set("start", Json(start));
        if (ij["fit"].asString() == "scale") ihm.set("fit", Json("scale"));
        out.ihm = ihm;
    }
    out.diagram = Diagram();
    Reader reader;
    if (!reader.diagram(j["diagram"], out.diagram, 0)) {
        err = reader.err;
        return false;
    }
    convertLegacyTerminals(out);
    return true;
}

Json Variable::toJson() const
{
    Json j = Json::object();
    j.set("id", id);
    j.set("name", name);
    j.set("type", type);
    j.set("scope", scope);
    if (!def.isNull()) j.set("default", def);
    if (constant) j.set("const", true);
    if (!description.empty()) j.set("description", description);
    if (!base.empty()) j.set("base", base);
    if (repeat) j.set("repeat", true);
    if (!form.empty()) j.set("form", form);
    return j;
}

const Variable* Vi::findVariable(const std::string& id) const
{
    for (const Variable& v : variables)
        if (v.id == id) return &v;
    return nullptr;
}

const char* panelTeller(const PanelItem& item)
{
    if (item.id.empty()) return nullptr;
    const std::string kind = item.data["kind"].asString();
    return kind == "tabs" ? kPanelPageVar : kind == "menu" ? kPanelMenuVar : nullptr;
}

const PanelItem* Vi::panelItem(const std::string& varId) const
{
    for (const PanelItem& item : panel)
        if (!item.var.empty() && item.var == varId) return &item;
    return nullptr;
}

const PanelItem* Vi::globalItem(const std::string& globalId) const
{
    for (const PanelItem& item : panel)
        if (!item.global.empty() && item.global == globalId) return &item;
    return nullptr;
}

bool Vi::hasVariables() const
{
    if (!variables.empty()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeVar; });
    return found;
}

bool Vi::hasStructures() const
{
    for (const Node& n : diagram.nodes)
        if (n.isStructure()) return true;
    return false;
}

bool Vi::hasArrays() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        for (const Tunnel& t : n.tunnels) found = found || t.indexing;
    });
    return found;
}

bool Vi::hasExecutionStructures() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        if (n.type == kNodeSequence || n.type == kNodeDisable || continuesWhileTrue(n)) found = true;
        if (n.type != kNodeCase) return;
        if (n.frames.size() != 2 || n.props.has("selector")) found = true;
        for (const Diagram& frame : n.frames) found = found || frame.values.isArray() || frame.isDefault;
    });
    return found;
}

bool Vi::hasPassages() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        for (const Tunnel& t : n.tunnels) found = found || t.kind == "pass";
    });
    return found;
}

bool Vi::hasTimeAndErrors() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeTimed || n.type == kNodeTry; });
    return found;
}

bool Vi::hasRoutes() const
{
    const std::function<bool(const Diagram&)> any = [&](const Diagram& d) {
        for (const Wire& w : d.wires)
            if (!w.route.empty()) return true;
        for (const Node& n : d.nodes)
            for (const Diagram& frame : n.frames)
                if (any(frame)) return true;
        return false;
    };
    return any(diagram);
}

// Un bloc dont on a réglé le nombre d'entrées porte la propriété « repeat ». Le modèle ne connaît pas
// les bibliothèques de blocs : il s'en tient à ce que dit le nœud, et « repeat » est réservé à cet
// usage dans toute définition de bloc.
bool Vi::hasRepeats() const
{
    const std::function<bool(const Diagram&)> any = [&](const Diagram& d) {
        for (const Node& n : d.nodes) {
            if (n.frames.empty() && n.type != kNodeVar && n.type != kNodeSubVi && n.type != kNodeComment && n.type != kNodeCode &&
                n.props.has("repeat"))
                return true;
            for (const Diagram& frame : n.frames)
                if (any(frame)) return true;
        }
        return false;
    };
    return any(diagram);
}

bool Vi::hasCode() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeCode; });
    return found;
}

bool Vi::hasBases() const
{
    for (const Variable& v : variables)
        if (!v.base.empty()) return true;
    return false;
}

// Blocs de base dont les exemplaires datent de la 0.12 : un nœud qui en règle le nombre aurait, lu
// par une version antérieure, des fils vers des broches qu'elle ne connaît pas.
bool Vi::hasGroupRepeats() const
{
    static const std::set<std::string> grouped = {"arr.index",  "arr.replace", "arr.subset",  "arr.append", "arr.search",
                                                  "str.sub",    "str.code",    "bits.test",   "bits.set",   "bits.toggle",
                                                  "bits.field", "bits.set_field"};
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        if (grouped.count(n.type) && n.props.has(kPropRepeat)) found = true;
    });
    return found;
}

bool Vi::hasInOut() const
{
    for (const Variable& v : variables)
        if (v.scope == kScopeInOut) return true;
    return false;
}

// Un registre qui travaille sur une variable serait lu par une version antérieure comme un registre
// sans valeur initiale : le VI changerait de sens sans rien dire.
bool Vi::hasVarRegisters() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        for (const Tunnel& t : n.tunnels) found = found || !t.var.empty();
    });
    return found;
}

// Une sortie répétable : une version antérieure refuserait la variable, et les appels du VI auraient
// des fils partant de sorties qu'elle ne connaît pas.
bool Vi::hasRepeatOutputs() const
{
    for (const Variable& v : variables)
        if (v.repeat && v.scope == "out") return true;
    return false;
}

// Une forme variadique changerait, lue par une version antérieure, la fonction que le VI devient ; les
// nœuds d'arguments y seraient des blocs inconnus.
bool Vi::hasVariadic() const
{
    for (const Variable& v : variables)
        if (!v.form.empty()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeArgCount || n.type == kNodeArgNext || n.type == kNodeArgWrite; });
    return found;
}

// Un nœud de format serait, pour une version antérieure, un bloc inconnu.
bool Vi::hasFormats() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeFormat || n.type == kNodePrintf || n.type == kNodeScan; });
    return found;
}

// Une macro du VI, une désactivation selon une condition ou une valeur de macro : une version antérieure
// ne les connaîtrait pas.
bool Vi::hasMacros() const
{
    if (!macros.empty()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        found = found || n.type == kNodeMacro || (n.type == kNodeDisable && disableState(n) == kDisableMacro);
    });
    return found;
}

// Une macro-fonction ou une directive du VI, un appel de macro : la 0.25 ne les lirait pas.
bool Vi::hasModernMacros() const
{
    for (const Macro& m : macros)
        if (m.modern()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeMacroCall; });
    return found;
}

// Une tâche (0.29) : pour une version antérieure, une structure inconnue.
bool Vi::hasTasks() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeTask; });
    return found;
}

// Ce que la 0.33 apporte aux VI : une section exclusive, un jeton d'arrêt câblé sur une tâche, une
// variable d'un type référence. Une version antérieure perdrait le type de la variable en enregistrant.
bool Vi::hasSync() const
{
    bool found = false;
    const std::function<void(const Diagram&)> scan = [&](const Diagram& d) {
        for (const Node& n : d.nodes) {
            found = found || n.type == kNodeExclusive;
            if (n.type == kNodeTask)
                for (const Wire& w : d.wires) found = found || (w.to.node == n.id && w.to.pin == kPinToken);
            for (const Diagram& f : n.frames) scan(f);
        }
    };
    scan(diagram);
    for (const Variable& v : variables) found = found || isReference(parseType(v.type));
    return found;
}

// Ce que la 0.34 apporte aux VI : une boucle For aux tours parallèles, une section exclusive qui ne tient
// son verrou que pour lire, une variable qui est un verrou lecteurs-écrivain ou un compteur atomique.
bool Vi::hasParallel() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || isParallel(n) || readsOnly(n); });
    for (const Variable& v : variables) found = found || isLateReference(parseType(v.type));
    return found;
}

// Ce que la 0.35 apporte aux VI : une variable, ou une borne, qui est une liaison, une écoute ou un socket
// UDP. Une version antérieure en perdrait le type en enregistrant. (Les blocs de la famille Liaisons, eux,
// n'y sont que des blocs inconnus, qu'elle garde tels quels.)
bool Vi::hasLinks() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsLink(parseType(v.type));
    return found;
}

// Ce que la 0.36 apporte aux VI : une variable qui est une session web, un serveur HTTP ou une requête
// reçue. (Les blocs de la famille Web ne sont, pour une version antérieure, que des blocs inconnus.)
bool Vi::hasWeb() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsWeb(parseType(v.type));
    return found;
}

// Ce que la 0.37 apporte aux VI : une variable qui est une connexion SSH. (Les blocs du groupe SSH ne sont,
// pour une version antérieure, que des blocs inconnus.)
bool Vi::hasSsh() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || parseType(v.type).base == Base::Ssh;
    return found;
}

// Ce que la 0.38 apporte aux VI : une variable ou une broche d'un nœud de code dont le type est un type nommé
// du projet (un cluster), un nœud « Assembler » ou « Désassembler ».
bool Vi::hasNamedTypes() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || isNamed(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        found = found || n.type == kNodeBundle || n.type == kNodeUnbundle;
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || isNamed(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.39 apporte aux VI : une variable ou une broche d'un nœud de code dont le type est un entier de 8
// à 64 bits autre que i32, ou un flottant simple ; une constante qui dit son type (props.type) ; la constante
// d'une énumération, la conversion vers une énumération, une condition dont les cas sont ses noms.
bool Vi::hasNumberTypes() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || hasLateNumber(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        found = found || n.type == kNodeEnum || n.type == kNodeToEnum;
        if (n.type == kNodeCase) found = found || n.props["selector"].asString() == "enum";
        if (startsWith(n.type, "const.") && n.props.has("type")) found = true;
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || hasLateNumber(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.40 apporte aux VI : un « Assembler » ou un « Désassembler » qui montre le champ d'un champ, son
// élément de props.items étant un chemin (« f4.f1 »).
bool Vi::hasNestedFields() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeBundle && n.type != kNodeUnbundle) return;
        for (const Json& item : n.props["items"].items()) found = found || item.asString().find('.') != std::string::npos;
    });
    return found;
}

// Ce que la 0.41 apporte aux VI : un membre d'une classe, ou l'un des nœuds d'une classe.
bool Vi::hasClasses() const
{
    bool found = isMember() || role != kRoleMethod || isPrivate;
    forEachNode(diagram, [&](const Node& n) {
        found = found || n.type == kNodeNew || n.type == kNodeInvoke || n.type == kNodeDelete || n.type == kNodeSelf;
    });
    return found;
}

// Ce que la 0.42 apporte aux VI : le nœud « Propriétés » d'un objet.
bool Vi::hasObjectProperties() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeObjProp; });
    return found;
}

// Ce que la 0.44 apporte aux VI : une méthode protégée, virtuelle ou virtuelle pure, le nœud « Méthode parente ».
bool Vi::hasInheritance() const
{
    bool found = isProtected || isVirtual || isPure;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeParent; });
    return found;
}

// Ce que la 0.46 apporte aux VI : une méthode qui définit un opérateur de sa classe.
bool Vi::hasOperators() const { return !op.empty(); }

// Ce que la 0.47 apporte aux VI : une méthode de classe ou constante, le nœud « Propriétés » de la classe.
bool Vi::hasClassMembers() const
{
    bool found = isStatic || isConst;
    forEachNode(diagram, [&](const Node& n) { found = found || (n.type == kNodeObjProp && n.props[kPropStatic].asBool(false)); });
    return found;
}

// Ce que la 0.48 apporte aux VI : une variable, ou une broche d'un nœud de code, qui est une fenêtre. Une version
// antérieure en perdrait le type en enregistrant. (Les blocs de la famille Système ne sont, pour elle, que des blocs
// inconnus, qu'elle garde tels quels.)
bool Vi::hasWindows() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsSystem(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || needsSystem(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.50 apporte aux VI : une variable, ou une broche d'un nœud de code, qui est une image (ou une file, un
// notificateur d'images). Une version antérieure en perdrait le type en enregistrant. (Les blocs de la famille Image ne
// sont, pour elle, que des blocs inconnus, qu'elle garde tels quels.)
bool Vi::hasImages() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsImage(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || needsImage(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.51 apporte aux VI : une variable, ou une broche d'un nœud de code, qui est une caméra ou une vidéo. Une version
// antérieure en perdrait le type en enregistrant. (Les blocs de la famille Vidéo ne sont, pour elle, que des blocs inconnus,
// qu'elle garde tels quels.)
bool Vi::hasVideos() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsVideo(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || needsVideo(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.52 apporte aux VI : une variable, ou une broche d'un nœud de code, qui est un son (ou une file, un
// notificateur de sons). Une version antérieure en perdrait le type en enregistrant. (Les blocs de la famille Son ne sont,
// pour elle, que des blocs inconnus, qu'elle garde tels quels.)
bool Vi::hasSounds() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsSound(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || needsSound(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.55 apporte aux VI : une entrée, une sortie, une entrée et sortie de type générique, qui font du VI un VI
// générique ; les nœuds « Lieu de l'appel » et « Texte de l'argument ». Une version antérieure lirait le type générique
// comme un flottant, et perdrait les deux nœuds.
bool Vi::hasGenerics() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || (isGenericBase(parseType(v.type).base) && !hasItem(parseType(v.type)));
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeCallSite || n.type == kNodeArgText; });
    return found;
}

// Ce que la 0.45 apporte aux VI : la surcharge d'une fonction, le constructeur choisi d'« Instancier » ou de « Méthode
// parente ».
bool Vi::hasOverloads() const
{
    bool found = !overload.empty();
    forEachNode(diagram, [&](const Node& n) {
        found = found || ((n.type == kNodeNew || n.type == kNodeParent) && !n.props[kPropCtor].asString().empty());
    });
    return found;
}

// Ce que la 0.56 apporte aux VI : une variable, ou une broche d'un nœud de code, qui est un dictionnaire. Une version
// antérieure en perdrait le type en enregistrant. (Les blocs de la famille Dictionnaire ne sont, pour elle, que des blocs
// inconnus, qu'elle garde tels quels.)
bool Vi::hasDicts() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || isDict(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || isDict(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que la 0.57 apporte aux VI : la structure de spécialisation. Une version antérieure ne la connaîtrait pas.
bool Vi::hasSpecializations() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeSpecialize; });
    return found;
}

// Ce que la 0.58 apporte aux VI : une variable, ou une broche d'un nœud de code, qui est un appareil BLE connecté. Une version
// antérieure en perdrait le type en enregistrant. (Les blocs de la connexion GATT ne sont, pour elle, que des blocs inconnus,
// qu'elle garde tels quels.)
bool Vi::hasBle() const
{
    bool found = false;
    for (const Variable& v : variables) found = found || needsBle(parseType(v.type));
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeCode) return;
        for (const char* side : {"inputs", "outputs"})
            for (const Json& pin : n.props[side].items()) found = found || needsBle(parseType(pin["type"].asString()));
    });
    return found;
}

// Ce que le format 45 apporte aux VI : une variable globale du projet posée sur la face-avant. Une version antérieure
// écarterait son élément en lisant le VI.
bool Vi::hasPanelGlobals() const
{
    for (const PanelItem& item : panel)
        if (!item.global.empty()) return true;
    return false;
}

// Ce que le format 46 apporte aux VI : la structure d'événements. Une version antérieure ne la connaîtrait pas.
bool Vi::hasEvents() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeEvent; });
    return found;
}

// Ce que le format 47 apporte aux VI : le nœud « Propriétés » d'un élément de l'IHM.
bool Vi::hasIhmProperties() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeIhmProp; });
    return found;
}

// Ce que le format 48 apporte aux VI : sur la face-avant, un panneau ou des onglets, et un élément posé dedans. Une
// version antérieure garderait le décor sans le dessiner, et poserait sur la feuille ce qu'il contenait, à une place
// comptée de son intérieur.
bool Vi::hasPanelHolders() const
{
    for (const PanelItem& item : panel)
        if (holdsPanelItems(item) || item.data.has("in")) return true;
    return false;
}

// Ce que le format 49 apporte aux VI : une barre de menus sur la face-avant. Une version antérieure la garderait sans
// la dessiner, et rien ne choisirait plus ses articles.
bool Vi::hasPanelMenus() const { return std::any_of(panel.begin(), panel.end(), isPanelMenu); }

// Ce que le format 55 apporte aux VI : un trait, une forme, une horloge qui montre l'heure du PC. Une version antérieure les
// retirerait de la face-avant en l'enregistrant.
bool Vi::hasPanelDrawings() const
{
    return std::any_of(panel.begin(), panel.end(), [](const PanelItem& item) {
        const std::string kind = item.id.empty() ? std::string() : item.data["kind"].asString();
        return kind == "line" || kind == "shape" || kind == "clock";
    });
}

// Ce que le format 57 apporte aux VI : un cadre web qui n'est à aucune variable. De même.
bool Vi::hasPanelPages() const
{
    return std::any_of(panel.begin(), panel.end(), [](const PanelItem& item) { return !item.id.empty() && item.data["kind"].asString() == "web"; });
}

// Ce que le format 58 apporte aux VI : un réglage d'un élément qui suit une valeur. Une version antérieure garderait la clé sans
// rien en faire : l'élément ne changerait plus.
bool Vi::hasPanelRules() const
{
    return std::any_of(panel.begin(), panel.end(), [](const PanelItem& item) { return item.data.has("rules"); });
}

// Ce que le format 50 apporte aux VI : le VI de rappel d'un élément de la face-avant. Une version antérieure garderait la
// clé sans rien en faire : son programme n'appellerait pas le VI.
bool Vi::hasCallbacks() const
{
    bool found = false;
    for (const PanelItem& item : panel) forEachCallback(item.data, [&](const std::string&, const std::string&) { found = true; });
    return found;
}

// Ce que le format 51 apporte aux VI : ce que l'utilisateur fait d'un élément sans rien y régler, dans un cadre d'une
// structure d'événements ou par un VI de rappel ; le format 53, ce qu'il fait dans un tableur, dans un arbre. Une version
// antérieure écarterait l'événement du cadre, et n'appellerait pas le VI.
bool Vi::hasGestures(bool inside) const
{
    bool found = false;
    const auto take = [&](const IhmGesture& gesture) { found = found || !inside || *gesture.form; };
    for (const PanelItem& item : panel)
        forEachCallback(item.data, [&](const std::string& key, const std::string&) {
            for (const IhmGesture& gesture : ihmGestures())
                if (key == gesture.key) take(gesture);
        });
    forEachNode(diagram, [&](const Node& n) {
        if (n.type != kNodeEvent) return;
        for (const Diagram& frame : n.frames)
            for (const Json& e : frame.values.items())
                if (const IhmGesture* gesture = ihmGesture(e["event"].asString())) take(*gesture);
    });
    return found;
}

// Ce que le format 52 apporte aux VI : le nœud « Méthode » d'un élément de l'IHM. Une version antérieure ne le connaîtrait pas.
bool Vi::hasIhmMethods() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeIhmCall; });
    return found;
}

// Ce que le format 54 apporte aux VI : un nœud de l'IHM dont l'élément arrive sur un fil. Une version antérieure écarterait
// cette cible, et le fil n'aurait plus de broche.
bool Vi::hasWiredTargets() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || ((n.type == kNodeIhmProp || n.type == kNodeIhmCall) && n.props[kIhmPropWired].asBool(false)); });
    return found;
}

// Ce que le format 56 apporte aux VI : une fenêtre de plus sur la face-avant, et ce qui ne s'adresse qu'à une fenêtre — un cadre
// d'une structure d'événements ou un VI de rappel qui attend qu'on la ferme, un nœud qui l'ouvre, la ferme, ou dit si elle est
// ouverte. Une version antérieure poserait sur la feuille ce que la fenêtre contient, et ne connaîtrait pas ces mots.
bool Vi::hasPopups() const
{
    const IhmGesture& shut = *ihmGesture("shut");
    bool found = std::any_of(panel.begin(), panel.end(), [&](const PanelItem& item) { return isPanelPopup(item) || item.data.has(shut.key); });
    forEachNode(diagram, [&](const Node& n) {
        if (n.type == kNodeEvent) {
            for (const Diagram& frame : n.frames)
                for (const Json& e : frame.values.items()) found = found || e["event"].asString() == shut.event;
        } else if (n.type == kNodeIhmCall) {
            const std::string method = n.props[kIhmCallMethod].asString();
            const bool window = n.props[kIhmCallWindow].asBool(false);
            found = found || method == "show" || (!window && (method == "front" || method == "close"));
        } else if (n.type == kNodeIhmProp) {
            for (const Json& item : n.props["items"].items()) {
                const std::string s = item.asString();
                const std::string key = !s.empty() && s[0] == '=' ? s.substr(1) : s;
                for (const char* own : kPopupKeys) found = found || key == own;
            }
        }
    });
    return found;
}

int Vi::format() const
{
    if (hasPanelRules()) return 58;
    if (hasPanelPages()) return 57;
    if (hasPopups()) return 56;
    if (hasPanelDrawings()) return 55;
    if (hasWiredTargets()) return 54;
    if (hasGestures(true)) return 53;
    if (hasIhmMethods()) return 52;
    if (hasGestures()) return 51;
    if (hasCallbacks()) return 50;
    if (hasPanelMenus()) return 49;
    if (hasPanelHolders()) return 48;
    if (hasIhmProperties()) return 47;
    if (hasEvents()) return 46;
    if (hasPanelGlobals()) return 45;
    if (hasIhm() && (ihm["start"].isString() || ihm["fit"].isString())) return 44;
    if (hasIhm()) return 43;
    if (hasPanel()) return 42;
    if (hasBle()) return 41;
    if (hasSpecializations()) return 40;
    if (hasDicts()) return 39;
    if (hasGenerics()) return 38;
    if (hasSounds()) return 37;
    if (hasVideos()) return 36;
    if (hasImages()) return 35;
    if (hasWindows()) return 34;
    if (hasClassMembers()) return 33;
    if (hasOperators()) return 32;
    if (hasOverloads()) return 31;
    if (hasInheritance()) return 30;
    if (hasObjectProperties()) return 29;
    if (hasClasses()) return 28;
    if (hasNestedFields()) return 27;
    if (hasNumberTypes()) return 26;
    if (hasNamedTypes()) return 25;
    if (hasSsh()) return 24;
    if (hasWeb()) return 23;
    if (hasLinks()) return 22;
    if (hasParallel()) return 21;
    if (hasSync()) return 20;
    if (hasTasks()) return 19;
    if (hasModernMacros()) return 18;
    if (hasMacros()) return 17;
    if (hasFormats()) return 16;
    if (hasVariadic()) return 15;
    if (hasRepeatOutputs()) return 14;
    if (hasVarRegisters()) return 13;
    if (hasInOut() || hasGroupRepeats()) return 12;
    if (hasBases()) return 11;
    if (hasCode()) return 10;
    if (hasRepeats()) return 9;
    if (hasRoutes()) return 8;
    if (hasTimeAndErrors()) return 7;
    if (hasPassages()) return 6;
    if (hasExecutionStructures()) return 5;
    if (hasVariables()) return 4;
    return hasArrays() ? 3 : (hasStructures() ? 2 : 1);
}

std::string Vi::toText() const
{
    std::string s = "{\n  \"format\": " + std::to_string(format()) + ",\n  \"description\": " + Json::quote(description) + ",\n";
    // Membre d'une classe (0.41) : son rôle s'il n'est pas une méthode, sa portée s'il est privé ; protégé, virtuel ou
    // virtuel pur depuis la 0.44.
    if (role != kRoleMethod) s += "  \"role\": " + Json::quote(role) + ",\n";
    if (isPrivate) s += "  \"access\": \"private\",\n";
    else if (isProtected) s += "  \"access\": \"protected\",\n";
    if (isPure) s += "  \"pure\": true,\n";
    else if (isVirtual) s += "  \"virtual\": true,\n";
    if (!overload.empty()) s += "  \"overload\": " + Json::quote(overload) + ",\n";   // 0.45
    if (!op.empty()) s += "  \"operator\": " + Json::quote(op) + ",\n";               // 0.46
    if (isStatic) s += "  \"static\": true,\n";                                       // 0.47
    if (isConst) s += "  \"const\": true,\n";
    if (!variables.empty()) {
        s += "  \"variables\": [";
        for (std::size_t i = 0; i < variables.size(); ++i) s += (i ? ",\n    " : "\n    ") + variables[i].toJson().dumpInline();
        s += "\n  ],\n";
    }
    if (!macros.empty()) {
        s += "  \"macros\": [";
        for (std::size_t i = 0; i < macros.size(); ++i) s += (i ? ",\n    " : "\n    ") + macros[i].toJson().dumpInline();
        s += "\n  ],\n";
    }
    // Sa face-avant (0.59) : un élément par ligne ; puis les réglages de l'IHM du programme (0.61), sur la leur.
    if (!panel.empty() || hasIhm()) {
        s += "  \"panel\": {";
        if (!panel.empty()) {
            s += "\"items\": [";
            for (std::size_t i = 0; i < panel.size(); ++i) s += (i ? ",\n    " : "\n    ") + panel[i].data.dumpInline();
            s += "\n  ]";
        }
        if (hasIhm()) s += std::string(panel.empty() ? "" : ",\n    ") + "\"ihm\": " + ihm.dumpInline();
        s += "},\n";
    }
    s += "  \"diagram\": {\n";
    writeDiagram(s, diagram, 4);
    s += "  }\n}\n";
    return s;
}

const Variable* Project::findGlobal(const std::string& id) const
{
    for (const Variable& g : globals)
        if (g.id == id) return &g;
    return nullptr;
}

bool Project::isExcluded(const std::string& codeFile) const
{
    return std::any_of(excluded.begin(), excluded.end(), [&](const std::string& e) { return codeFile == e || startsWith(codeFile, e + "/"); });
}

const TypeDef* Project::findType(const std::string& typeName) const
{
    for (const TypeDef& t : types)
        if (t.name == typeName) return &t;
    return nullptr;
}

std::string Project::missingType(const std::string& typeText) const
{
    const std::string named = namedTypeOf(parseType(typeText));
    return named.empty() || findType(named) ? std::string() : named;
}

Json TypeField::toJson() const
{
    Json j = Json::object();
    j.set("id", id);
    j.set("name", name);
    j.set("type", type);
    if (!def.isNull()) j.set("default", def);
    if (!description.empty()) j.set("description", description);
    if (isPublic) j.set("access", "public");
    else if (isProtected) j.set("access", "protected");   // 0.44
    if (isConst) j.set("const", true);                    // 0.47 : une constante, qui est aussi de la classe
    else if (isStatic) j.set("static", true);
    return j;
}

Json TypeValue::toJson() const
{
    Json j = Json::object();
    j.set("id", id);
    j.set("name", name);
    j.set("value", static_cast<double>(value));
    if (!description.empty()) j.set("description", description);
    return j;
}

Json TypeDef::toJson() const
{
    Json j = Json::object();
    j.set("id", id);
    j.set("kind", kind);
    j.set("name", name);
    if (!description.empty()) j.set("description", description);
    // L'héritage d'une classe (0.44) : son interface, sa classe de base, ses interfaces.
    if (isClass() && isInterface) j.set("interface", true);
    if (isClass() && !base.empty()) j.set("base", base);
    if (isClass() && !interfaces.empty()) {
        Json list = Json::array();
        for (const std::string& i : interfaces) list.push(Json(i));
        j.set("interfaces", list);
    }
    if (isClass() && isFinal) j.set("final", true);           // 0.47
    if (isClass() && isSingleton) j.set("singleton", true);
    if (!library.empty()) j.set("library", library);          // 0.49 : un type d'une bibliothèque, que l'éditeur ne change pas
    if (isEnum()) {
        Json vs = Json::array();
        for (const TypeValue& v : values) vs.push(v.toJson());
        j.set("values", vs);
        return j;
    }
    Json fs = Json::array();
    for (const TypeField& f : fields) fs.push(f.toJson());
    j.set("fields", fs);
    return j;
}

const TypeValue* TypeDef::value(const std::string& valueId) const
{
    for (const TypeValue& v : values)
        if (v.id == valueId) return &v;
    return nullptr;
}

bool TypeDef::usesInheritance() const
{
    if (!isClass()) return false;
    bool found = isInterface || !base.empty() || !interfaces.empty();
    for (const TypeField& f : fields) found = found || f.isProtected;
    return found;
}

bool TypeDef::usesClassMembers() const
{
    if (!isClass()) return false;
    bool found = isFinal || isSingleton;
    for (const TypeField& f : fields) found = found || f.isStatic || f.isConst;
    return found;
}

const TypeField* TypeDef::field(const std::string& fieldId) const
{
    for (const TypeField& f : fields)
        if (f.id == fieldId) return &f;
    return nullptr;
}

std::vector<TypeDef> readTypes(const Json& list, const std::string& origin, std::vector<std::string>& warnings)
{
    std::vector<TypeDef> out;
    std::set<std::string> ids;
    for (const Json& tj : list.items()) {
        TypeDef t;
        t.id = tj["id"].asString();
        t.kind = tj["kind"].asString("cluster");
        t.name = trim(tj["name"].asString());
        t.description = tj["description"].asString();
        if (!tj.isObject() || t.id.empty() || !ids.insert(t.id).second) {
            warnings.push_back(origin + " : type sans identifiant, ou identifiant en double");
            continue;
        }
        if (t.kind == "enum") {
            // Une énumération (0.39) : ses valeurs. Celle qui ne dit pas ce qu'elle vaut suit la précédente, comme en C.
            std::set<std::string> valueIds;
            long long next = 0;
            for (const Json& vj : tj["values"].items()) {
                TypeValue v;
                v.id = vj["id"].asString();
                v.name = trim(vj["name"].asString());
                v.description = vj["description"].asString();
                if (!vj.isObject() || v.id.empty() || !valueIds.insert(v.id).second) {
                    warnings.push_back(origin + " : l'énumération « " + t.name + " » a une valeur sans identifiant, ou un identifiant en double");
                    continue;
                }
                v.value = next;
                if (vj.has("value")) {
                    const Json& number = vj["value"];
                    v.valid = number.isNumber() && number.asNumber() == std::floor(number.asNumber()) && std::fabs(number.asNumber()) <= 2147483648.0;
                    if (v.valid) v.value = static_cast<long long>(number.asNumber());
                }
                next = v.value + 1;
                t.values.push_back(std::move(v));
            }
            out.push_back(std::move(t));
            continue;
        }
        if (t.kind != "cluster" && t.kind != "class") {
            warnings.push_back(origin + " : le type « " + t.name + " » est d'une sorte que cette version de l'outil ne connaît pas (« " +
                               t.kind + " »), il est écarté");
            continue;
        }
        // L'héritage d'une classe (0.44) : son interface, sa classe de base, ses interfaces. L'analyse vérifie qu'elles
        // existent et qu'elles sont de la bonne sorte.
        if (t.kind == "class") {
            t.isInterface = tj["interface"].asBool(false);
            t.isFinal = tj["final"].asBool(false);           // 0.47
            t.isSingleton = tj["singleton"].asBool(false);
            t.base = trim(tj["base"].asString());
            for (const Json& ij : tj["interfaces"].items()) {
                const std::string name = trim(ij.asString());
                if (!name.empty()) t.interfaces.push_back(name);
            }
        }
        std::set<std::string> fieldIds;
        for (const Json& fj : tj["fields"].items()) {
            TypeField f;
            f.id = fj["id"].asString();
            f.name = trim(fj["name"].asString());
            f.type = fj["type"].asString("f64");
            if (fj.has("default")) f.def = fj["default"];
            f.description = fj["description"].asString();
            f.isPublic = t.kind == "class" && fj["access"].asString() == "public";   // un attribut (0.41)
            f.isProtected = t.kind == "class" && fj["access"].asString() == "protected";   // 0.44
            // Un attribut de classe, une constante de classe (0.47), qui l'est aussi.
            f.isConst = t.kind == "class" && fj["const"].asBool(false);
            f.isStatic = f.isConst || (t.kind == "class" && fj["static"].asBool(false));
            if (!fj.isObject() || f.id.empty() || !fieldIds.insert(f.id).second) {
                warnings.push_back(origin + " : le type « " + t.name + " » a un champ sans identifiant, ou un identifiant en double");
                continue;
            }
            t.fields.push_back(std::move(f));
        }
        out.push_back(std::move(t));
    }
    return out;
}

const int kTypesFormat = 6;

std::string typesText(const std::vector<TypeDef>& types)
{
    bool inheritance = false, members = false, images = false, sounds = false, dicts = false;
    for (const TypeDef& t : types) {
        inheritance = inheritance || t.usesInheritance();
        members = members || t.usesClassMembers();
        // Un champ, un attribut qui est une image (0.50) : la 0.49 ne le lirait pas ; un son (0.52) : la 0.51 non plus ; un
        // dictionnaire (0.56) : la 0.55 non plus.
        for (const TypeField& f : t.fields) {
            images = images || needsImage(parseType(f.type));
            sounds = sounds || needsSound(parseType(f.type));
            dicts = dicts || isDict(parseType(f.type));
        }
    }
    std::string s = std::string("{\n  \"format\": ") + (dicts ? "6" : sounds ? "5" : images ? "4" : members ? "3" : inheritance ? "2" : "1") +
                    ",\n  \"types\": [";
    for (std::size_t i = 0; i < types.size(); ++i) {
        const TypeDef& t = types[i];
        s += i ? ",\n    {\n" : "\n    {\n";
        s += "      \"id\": " + Json::quote(t.id) + ", \"kind\": " + Json::quote(t.kind) + ", \"name\": " + Json::quote(t.name);
        if (!t.description.empty()) s += ", \"description\": " + Json::quote(t.description);
        // L'héritage d'une classe (0.44), sur la ligne du type.
        if (t.isClass() && t.isInterface) s += ", \"interface\": true";
        if (t.isClass() && !t.base.empty()) s += ", \"base\": " + Json::quote(t.base);
        if (t.isClass() && !t.interfaces.empty()) {
            s += ", \"interfaces\": [";
            for (std::size_t k = 0; k < t.interfaces.size(); ++k) s += (k ? ", " : "") + Json::quote(t.interfaces[k]);
            s += "]";
        }
        if (t.isClass() && t.isFinal) s += ", \"final\": true";           // 0.47
        if (t.isClass() && t.isSingleton) s += ", \"singleton\": true";
        if (t.isEnum()) {
            s += ",\n      \"values\": [";
            for (std::size_t k = 0; k < t.values.size(); ++k) s += (k ? ",\n        " : "\n        ") + t.values[k].toJson().dumpInline();
            s += t.values.empty() ? "]\n    }" : "\n      ]\n    }";
            continue;
        }
        s += ",\n      \"fields\": [";
        for (std::size_t k = 0; k < t.fields.size(); ++k) s += (k ? ",\n        " : "\n        ") + t.fields[k].toJson().dumpInline();
        s += t.fields.empty() ? "]\n    }" : "\n      ]\n    }";
    }
    s += types.empty() ? "]\n}\n" : "\n  ]\n}\n";
    return s;
}

bool renameTypeInVi(Vi& vi, const std::string& from, const std::string& to)
{
    bool changed = false;
    const auto renamed = [&](const std::string& text, std::string& out) {
        out = renamedTypeText(text, from, to);
        return out != text;
    };
    std::string fresh;
    for (Variable& v : vi.variables) {
        if (!renamed(v.type, fresh)) continue;
        v.type = fresh;
        changed = true;
    }
    forEachNode(vi.diagram, [&](Node& n) {
        // Les nœuds qui nomment un type du projet : ceux d'un cluster, ceux d'une énumération (0.39), la
        // condition dont les cas sont les noms d'une énumération, et ceux d'une classe (0.41).
        if (n.type == kNodeBundle || n.type == kNodeUnbundle || n.type == kNodeEnum || n.type == kNodeToEnum ||
            (n.type == kNodeCase && n.props.has("type")) || n.type == kNodeNew || n.type == kNodeInvoke || n.type == kNodeDelete ||
            n.type == kNodeSelf || n.type == kNodeObjProp) {
            if (renamed(n.props["type"].asString(), fresh)) {
                n.props.set("type", fresh);
                changed = true;
            }
        } else if (n.type == kNodeCode) {
            for (const char* side : {"inputs", "outputs"}) {
                if (!n.props[side].isArray()) continue;
                Json pins = n.props[side];
                bool touched = false;
                for (Json& pin : pins.items()) {
                    if (!pin.isObject() || !renamed(pin["type"].asString(), fresh)) continue;
                    pin.set("type", fresh);
                    touched = true;
                }
                if (touched) {
                    n.props.set(side, pins);
                    changed = true;
                }
            }
        }
    });
    return changed;
}

std::vector<Variable> readGlobals(const Json& list, const std::string& origin, std::vector<std::string>& warnings)
{
    std::vector<Variable> out;
    std::set<std::string> ids;
    for (const Json& gj : list.items()) {
        Variable g;
        if (!readVariable(gj, g) || !ids.insert(g.id).second) {
            warnings.push_back(origin + " : variable globale sans identifiant, ou identifiant en double");
            continue;
        }
        g.scope = "global";
        if (!isConcreteTypeName(g.type)) g.type = "f64";   // une globale a toujours un type déclaré
        out.push_back(std::move(g));
    }
    return out;
}

bool isMacroDirective(const std::string& directive)
{
    static const char* const known[] = {"ifdef", "ifndef", "if", "elif", "else", "endif", "undef", "error"};
    for (const char* k : known)
        if (directive == k) return true;
    return false;
}

namespace {
// La clé du texte d'une directive : le nom (#ifdef X), la condition (#if …), le message (#error …).
const char* directiveKey(const std::string& directive)
{
    if (directive == "ifdef" || directive == "ifndef" || directive == "undef") return "name";
    if (directive == "if" || directive == "elif") return "condition";
    if (directive == "error") return "message";
    return nullptr;
}
}  // namespace

Json Macro::toJson() const
{
    Json j = Json::object();
    if (!directive.empty()) {
        j.set("directive", directive);
        if (const char* key = directiveKey(directive)) j.set(key, std::string(key) == "name" ? name : value);
        if (!description.empty()) j.set("description", description);
        if (!active && (directive == "undef" || directive == "error")) j.set("active", false);
        return j;
    }
    j.set("name", name);
    if (function) {
        Json ps = Json::array();
        for (const std::string& p : params) ps.push(Json(p));
        j.set("params", ps);
    }
    if (!value.empty()) j.set("value", value);
    if (statement) j.set("statement", true);
    if (!result.empty()) j.set("result", result);
    if (!description.empty()) j.set("description", description);
    if (!active) j.set("active", false);
    return j;
}

std::vector<Macro> readMacros(const Json& list, const std::string& origin, std::vector<std::string>& warnings)
{
    std::vector<Macro> out;
    for (const Json& mj : list.items()) {
        if (mj.isObject() && mj.has("directive")) {
            // Une directive (0.28) : son texte, s'il en a un, peut être vide le temps de la saisie.
            const std::string directive = mj["directive"].asString();
            if (!isMacroDirective(directive)) {
                warnings.push_back(origin + " : la directive « " + directive + " » n'existe pas, elle est écartée");
                continue;
            }
            Macro m;
            m.directive = directive;
            if (const char* key = directiveKey(directive)) (std::string(key) == "name" ? m.name : m.value) = mj[key].asString();
            m.description = mj["description"].asString();
            m.active = (directive == "undef" || directive == "error") ? mj["active"].asBool(true) : true;
            out.push_back(std::move(m));
            continue;
        }
        if (!mj.isObject() || !mj["name"].isString()) {
            warnings.push_back(origin + " : une macro sans nom est écartée");
            continue;
        }
        Macro m;
        m.name = mj["name"].asString();
        m.value = mj["value"].asString();
        m.description = mj["description"].asString();
        m.active = mj["active"].asBool(true);
        if (mj.has("params")) {
            // Macro-fonction (0.28) : ses paramètres, un texte chacun, vérifiés à l'analyse.
            m.function = true;
            for (const Json& p : mj["params"].items()) m.params.push_back(p.asString());
            m.statement = mj["statement"].asBool(false);
            m.result = mj["result"].asString();
        }
        out.push_back(std::move(m));
    }
    return out;
}

std::string macrosText(const std::vector<Macro>& macros)
{
    // Format 2 (0.28) : une macro-fonction ou une directive, que la 0.25 ne lirait pas.
    bool modern = false;
    for (const Macro& m : macros) modern = modern || m.modern();
    std::string s = std::string("{\n  \"format\": ") + (modern ? "2" : "1") + ",\n  \"macros\": [";
    for (std::size_t i = 0; i < macros.size(); ++i) s += (i ? ",\n    " : "\n    ") + macros[i].toJson().dumpInline();
    s += macros.empty() ? "]\n}\n" : "\n  ]\n}\n";
    return s;
}

std::string globalsText(const std::vector<Variable>& globals)
{
    // Format 2 : une variable entière s'y affiche dans une base (0.11) ; la 0.10 ne la lirait pas.
    bool bases = false;
    for (const Variable& g : globals) bases = bases || !g.base.empty();
    std::string s = std::string("{\n  \"format\": ") + (bases ? "2" : "1") + ",\n  \"variables\": [";
    for (std::size_t i = 0; i < globals.size(); ++i) {
        Json gj = globals[i].toJson();
        gj.remove("scope");
        s += (i ? ",\n    " : "\n    ") + gj.dumpInline();
    }
    s += globals.empty() ? "]\n}\n" : "\n  ]\n}\n";
    return s;
}

std::string memberKey(const std::string& cls, const std::string& member) { return cls + ":" + member; }

// Un nom tel que les accesseurs le comparent (0.42) : en ASCII, en minuscules, sans « _ ».
static std::string accessorWord(const std::string& name)
{
    std::string out;
    for (char c : asciiIdent(name))
        if (c != '_') out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
    return out;
}

FieldAccessors findFieldAccessors(const Project& project, const std::string& cls, const std::string& fieldName, bool boolean,
                                  const std::string& fieldType)
{
    static const char* const gets[] = {"get", "lire", "obtenir", "read"};
    static const char* const bools[] = {"is", "est"};
    static const char* const sets[] = {"set", "ecrire", "definir", "regler", "write"};
    FieldAccessors out;
    bool setterTyped = false;
    const std::string base = accessorWord(fieldName);
    if (base.empty()) return out;
    for (const auto& kv : project.vis) {
        const Vi& m = kv.second;
        // Une méthode publique, pas un opérateur (0.46), ni une méthode de classe (0.47).
        if (m.cls != cls || m.role != kRoleMethod || m.isPrivate || m.isProtected || !m.op.empty() || m.isStatic) continue;
        int ins = 0;
        int outs = 0;
        bool repeats = false;
        for (const Variable& v : m.variables) {
            if (v.scope == "in" || v.scope == kScopeInOut) ++ins;
            if (v.scope == "out" || v.scope == kScopeInOut) ++outs;
            if (v.scope != "local" && v.repeat) repeats = true;
        }
        if (repeats) continue;
        const std::string word = accessorWord(m.function());
        const auto named = [&](const char* const* prefixes, std::size_t count) {
            for (std::size_t i = 0; i < count; ++i)
                if (word == prefixes[i] + base) return true;
            return false;
        };
        if (out.getter.empty() && ins == 0 && outs == 1 && (named(gets, 4) || (boolean && named(bools, 2)))) out.getter = m.member;
        if (ins == 1 && outs == 0 && named(sets, 5)) {
            // Plusieurs setters de ce nom (0.45) : celui qui reçoit le type de l'attribut l'emporte.
            bool typed = false;
            for (const Variable& v : m.variables)
                if ((v.scope == "in" || v.scope == kScopeInOut) && !fieldType.empty() && v.type == fieldType) typed = true;
            if (out.setter.empty() || (typed && !setterTyped)) out.setter = m.member;
            setterTyped = setterTyped || typed;
        }
    }
    return out;
}

// Le nom d'un attribut dans celui de ses accesseurs (0.43) : les espaces et les caractères qu'un nom de fichier n'admet
// pas, en tête, en fin ou en suite, deviennent un seul « _ » entre deux mots.
static std::string accessorStem(const std::string& fieldName)
{
    std::string stem;
    bool gap = false;
    for (char c : fieldName) {
        const unsigned char u = static_cast<unsigned char>(c);
        if (u < 0x20 || c == ' ' || c == '<' || c == '>' || c == ':' || c == '"' || c == '/' || c == '\\' || c == '|' || c == '?' || c == '*') {
            gap = true;
            continue;
        }
        if (gap && !stem.empty()) stem += '_';
        gap = false;
        stem += c;
    }
    return stem;
}

std::string accessorName(const std::string& fieldName, bool setter) { return (setter ? "set_" : "get_") + accessorStem(fieldName); }

std::string renamedAccessor(const std::string& accessor, const std::string& oldField, const std::string& newField)
{
    const std::string from = accessorStem(oldField);
    const std::string to = accessorStem(newField);
    if (from.empty() || to.empty()) return "";
    const auto endsWith = [&](const std::string& tail) {
        return accessor.size() > tail.size() && accessor.compare(accessor.size() - tail.size(), tail.size(), tail) == 0;
    };
    if (endsWith(from)) return accessor.substr(0, accessor.size() - from.size()) + to;
    // Écrit en « camelCase » : « getGain », pour « gain », devient « getPente ».
    const auto capital = [](std::string s) {
        if (!s.empty() && s[0] >= 'a' && s[0] <= 'z') s[0] = static_cast<char>(s[0] - 'a' + 'A');
        return s;
    };
    if (capital(from) != from && endsWith(capital(from))) return accessor.substr(0, accessor.size() - from.size()) + capital(to);
    return "";
}

bool splitMemberKey(const std::string& key, std::string& cls, std::string& member)
{
    const std::size_t colon = key.find(':');
    if (colon == std::string::npos) return false;
    cls = key.substr(0, colon);
    member = key.substr(colon + 1);
    return true;
}

bool isViKey(const std::string& key, std::string* why)
{
    std::string cls, member;
    if (!splitMemberKey(key, cls, member)) return isValidName(key, why);
    if (!isTypeName(cls)) {
        if (why) *why = "« " + cls + " » n'est pas un nom de classe";
        return false;
    }
    return isValidName(cls, why) && isValidName(member, why);
}

void Vi::setKey(const std::string& key)
{
    name = key;
    if (splitMemberKey(key, cls, member)) return;
    cls.clear();
    member.clear();
    role = kRoleMethod;
    isPrivate = false;
    isProtected = false;
    isVirtual = false;
    isPure = false;
    op.clear();   // un opérateur n'est que d'une classe (0.46)
    isStatic = false;   // de même une méthode de classe ou constante (0.47)
    isConst = false;
}

bool readViFile(const fs::path& file, Vi& out, std::string& err)
{
    std::string text;
    if (!readFile(file, text)) {
        err = "lecture impossible";
        return false;
    }
    try {
        return Vi::fromJson(Json::parse(text), out, err);
    } catch (const JsonError& e) {
        err = e.what();
        return false;
    }
}

namespace {

// Les blocs de base, les mêmes pour tous les projets : leur catalogue ne se lit qu'une fois, et de nouveau quand son texte
// a changé (--dev le prend sur le disque). Le relire pour chaque projet prenait presque tout le temps de l'état du
// workspace, que l'éditeur demande après chaque enregistrement : une demi-seconde avec une cinquantaine de projets.
struct BaseBlocks {
    std::string text;
    std::shared_ptr<const BlockLibrary> blocks;
    std::vector<std::string> warnings;
};

std::shared_ptr<const BaseBlocks> baseBlocks(std::string& err)
{
    static const char* const kCatalog = "core.blocks.json";
    auto fresh = std::make_shared<BaseBlocks>();
    if (!loadResource(std::string("resources/") + kCatalog, fresh->text)) {
        err = std::string("ressource interne manquante : ") + kCatalog;
        return nullptr;
    }
    static std::mutex door;
    static std::shared_ptr<const BaseBlocks> kept;
    const std::lock_guard<std::mutex> lock(door);
    if (kept && kept->text == fresh->text) return kept;
    auto blocks = std::make_shared<BlockLibrary>();
    try {
        blocks->addFromJson(Json::parse(fresh->text), kCatalog, fresh->warnings);
    } catch (const JsonError& e) {
        err = std::string(kCatalog) + " : " + e.what();
        return nullptr;
    }
    fresh->blocks = std::move(blocks);
    kept = std::move(fresh);
    return kept;
}

}  // namespace

bool loadProject(const fs::path& dir, Project& out, std::string& err, const std::string& bits)
{
    out = Project();
    out.dir = dir;
    std::error_code ec;
    if (!fs::is_directory(dir, ec)) {
        err = "dossier de projet introuvable : " + nativePath(dir);
        return false;
    }

    std::string text;
    if (!readFile(dir / kProjectFile, text)) {
        err = "ce dossier n'est pas un projet (fichier project.json absent) : " + nativePath(dir);
        return false;
    }
    Json manifest;
    try {
        manifest = Json::parse(text);
    } catch (const JsonError& e) {
        err = std::string("project.json : ") + e.what();
        return false;
    }
    out.name = manifest["name"].asString(fromPath(dir.filename()));
    out.type = manifest["type"].asString("exe");
    if (out.type != "exe" && out.type != "dll" && out.type != "lib") {
        out.warnings.push_back("project.json : la sortie « " + out.type + " » n'est pas connue (exe, dll ou lib) : un programme (exe) est retenu");
        out.type = "exe";
    }
    for (const Json& e : manifest["exports"].items())
        if (e.isString() && std::find(out.exports.begin(), out.exports.end(), e.asString()) == out.exports.end()) out.exports.push_back(e.asString());
    out.mainVi = manifest["main"].asString();
    // Norme du C++ des programmes (0.28) : le C++17 à défaut.
    out.standard = manifest["standard"].asString("c++17");
    if (!isCppStandard(out.standard, false)) {
        out.warnings.push_back("project.json : la norme « " + out.standard + " » n'est pas connue (c++17, c++20 ou c++23) : le C++17 est retenu");
        out.standard = "c++17";
    }
    out.options = readOptions(manifest, out.warnings);
    if (!bits.empty()) out.options.bits = bits;
    if (const std::string kind = manifest["kind"].asString(); kind == kProjectText) out.text = true;
    else if (!kind.empty() && kind != "diagram")
        out.warnings.push_back("project.json : la sorte de projet « " + kind + " » n'est pas connue (diagram ou text) : c'est un projet à diagrammes qui est retenu");
    // L'IHM du programme que le projet choisit : une vue web, lue avec lui (view.h). Sans cette clé, c'est la face-avant du
    // VI principal qui dit si elle est l'IHM du programme.
    if (const Json& ihm = manifest["ihm"]; ihm.isObject()) {
        out.ihmKind = ihm["kind"].asString();
        out.ihmView = ihm["view"].asString(kViewName);
        if (out.hasView()) out.view = loadView(dir, out.ihmView, nullptr, out.text);
    }
    // Le manifeste prend le plus petit format qui le décrit (Workspace::writeManifest) : le 2 pour une vue web, le 3 pour des
    // options. Une version qui ne les connaît pas le dit, plutôt que de construire le programme sans elles.
    if (manifest["format"].asInt(1) > kProjectFormat)
        out.warnings.push_back("project.json : format plus récent que cette version de l'outil. Ce qu'elle n'y connaît pas est ignoré.");

    // Un projet purement textuel : ses fichiers, son IHM s'il en a une (codeui.h), et rien d'autre.
    if (out.text) {
        out.mainVi.clear();
        out.exports.clear();
        for (const Json& e : manifest["exclude"].items())
            if (e.isString() && !e.asString().empty()) out.excluded.push_back(e.asString());
        out.codeFiles = loadCodeFiles(dir, out.warnings, &out.codeFolders, true);
        return true;
    }

    // Variables globales : le fichier dédié, ou à défaut la liste d'un project.json d'avant la 0.5.
    std::string globalsRaw;
    if (readFile(dir / kGlobalsFile, globalsRaw)) {
        try {
            const Json gj = Json::parse(globalsRaw);
            if (gj["format"].asInt(1) > 2) out.warnings.push_back(std::string(kGlobalsFile) + " : format plus récent que cette version de l'outil");
            else out.globals = readGlobals(gj["variables"], kGlobalsFile, out.warnings);
        } catch (const JsonError& e) {
            out.warnings.push_back(std::string(kGlobalsFile) + " : " + e.what());
        }
        if (manifest["globals"].size() > 0)
            out.warnings.push_back("project.json : sa liste « globals » est ignorée, les variables globales sont dans globals.json");
    } else {
        out.globals = readGlobals(manifest["globals"], kProjectFile, out.warnings);
    }

    // Types nommés du projet (0.38) : les clusters.
    std::string typesRaw;
    if (readFile(dir / kTypesFile, typesRaw)) {
        try {
            const Json tj = Json::parse(typesRaw);
            if (tj["format"].asInt(1) > kTypesFormat) out.warnings.push_back(std::string(kTypesFile) + " : format plus récent que cette version de l'outil");
            else out.types = readTypes(tj["types"], kTypesFile, out.warnings);
        } catch (const JsonError& e) {
            out.warnings.push_back(std::string(kTypesFile) + " : " + e.what());
        }
    }

    // Macros du projet (0.25).
    std::string macrosRaw;
    if (readFile(dir / kMacrosFile, macrosRaw)) {
        try {
            const Json mj = Json::parse(macrosRaw);
            if (mj["format"].asInt(1) > 2) out.warnings.push_back(std::string(kMacrosFile) + " : format plus récent que cette version de l'outil");
            else out.macros = readMacros(mj["macros"], kMacrosFile, out.warnings);
        } catch (const JsonError& e) {
            out.warnings.push_back(std::string(kMacrosFile) + " : " + e.what());
        }
    }

    // Blocs de base, puis blocs du projet.
    const std::shared_ptr<const BaseBlocks> base = baseBlocks(err);
    if (!base) return false;
    out.blocks = BlockLibrary(base->blocks);
    out.warnings.insert(out.warnings.end(), base->warnings.begin(), base->warnings.end());

    const fs::path blocsDir = dir / "blocs";
    if (fs::is_directory(blocsDir, ec)) {
        out.hasUserBlocksDir = true;
        std::vector<fs::path> libs;
        for (const auto& entry : fs::directory_iterator(blocsDir, ec)) {
            if (!entry.is_regular_file(ec)) continue;
            const std::string file = fromPath(entry.path().filename());
            const std::string lower = toLowerAscii(file);
            if (endsWith(lower, ".blocks.json")) libs.push_back(entry.path());
            else if (endsWith(lower, ".cpp") || endsWith(lower, ".cc") || endsWith(lower, ".cxx") || endsWith(lower, ".c"))
                out.userSources.push_back(entry.path());
        }
        std::sort(libs.begin(), libs.end());
        std::sort(out.userSources.begin(), out.userSources.end());
        for (const fs::path& lib : libs) {
            const std::string origin = "blocs/" + fromPath(lib.filename());
            std::string libText;
            if (!readFile(lib, libText)) {
                out.warnings.push_back(origin + " : lecture impossible");
                continue;
            }
            try {
                out.blocks.addFromJson(Json::parse(libText), origin, out.warnings);
            } catch (const JsonError& e) {
                out.warnings.push_back(origin + " : " + e.what());
            }
        }
    }

    // Les bibliothèques (0.49), dans dll/ : leurs types (les struct et les enum de leur en-tête que leurs fonctions
    // emploient), qui ne prennent pas le nom d'un type de types.json, puis leurs blocs.
    {
        std::vector<std::string> taken;
        for (const TypeDef& t : out.types) taken.push_back(t.name);
        for (const std::shared_ptr<DllLibrary>& lib : loadLibraries(dir, taken, out.options.bits, out.warnings)) {
            for (const TypeDef& t : lib->types) out.types.push_back(t);
            out.blocks.addFromJson(libraryBlocks(*lib), std::string(kDllDir) + "/" + lib->def.name + ".json", out.warnings);
            out.libraries.push_back(lib);
        }
    }

    // Les fichiers C et C++ libres, dans code/ : les fonctions de leurs en-têtes deviennent des blocs.
    out.codeFiles = loadCodeFiles(dir, out.warnings, &out.codeFolders);
    out.blocks.addFromJson(codeBlocks(out.codeFiles), std::string(kCodeDir) + "/", out.warnings);

    // VI : tous les fichiers *.vi.json du dossier du projet.
    std::vector<fs::path> files;
    for (const auto& entry : fs::directory_iterator(dir, ec)) {
        if (!entry.is_regular_file(ec)) continue;
        if (endsWith(fromPath(entry.path().filename()), kViExt)) files.push_back(entry.path());
    }
    std::sort(files.begin(), files.end());
    for (const fs::path& file : files) {
        const std::string fileName = fromPath(file.filename());
        const std::string viName = fileName.substr(0, fileName.size() - std::string(kViExt).size());
        Vi vi;
        std::string viErr;
        if (!readViFile(file, vi, viErr)) {
            out.warnings.push_back(fileName + " : " + viErr);
            continue;
        }
        // Un rôle, une portée n'ont de sens que pour un membre de classe : un VI les perd.
        vi.role = kRoleMethod;
        vi.isPrivate = false;
        vi.isProtected = false;
        vi.isVirtual = false;
        vi.isPure = false;
        vi.op.clear();   // de même un opérateur (0.46)
        vi.name = viName;
        out.vis[viName] = std::move(vi);
    }

    // Membres des classes (0.41) : classes/<Classe>/<membre>.vi.json, pour chaque classe de types.json. Un dossier
    // de classes/ qu'aucune classe ne nomme est signalé, et laissé tel quel.
    std::set<std::string> classNames;
    for (const TypeDef& t : out.types) {
        if (!t.isClass()) continue;
        classNames.insert(t.name);
        const fs::path classDir = dir / kClassesDir / toPath(t.name);
        if (!fs::is_directory(classDir, ec)) continue;
        std::vector<fs::path> members;
        for (const auto& entry : fs::directory_iterator(classDir, ec)) {
            if (!entry.is_regular_file(ec)) continue;
            if (endsWith(fromPath(entry.path().filename()), kViExt)) members.push_back(entry.path());
        }
        std::sort(members.begin(), members.end());
        for (const fs::path& file : members) {
            const std::string fileName = fromPath(file.filename());
            const std::string member = fileName.substr(0, fileName.size() - std::string(kViExt).size());
            const std::string where = std::string(kClassesDir) + "/" + t.name + "/" + fileName;
            Vi vi;
            std::string viErr;
            if (!readViFile(file, vi, viErr)) {
                out.warnings.push_back(where + " : " + viErr);
                continue;
            }
            vi.cls = t.name;
            vi.member = member;
            vi.name = memberKey(t.name, member);
            out.vis[vi.name] = std::move(vi);
        }
    }
    if (fs::is_directory(dir / kClassesDir, ec)) {
        for (const auto& entry : fs::directory_iterator(dir / kClassesDir, ec)) {
            if (!entry.is_directory(ec)) continue;
            const std::string folder = fromPath(entry.path().filename());
            bool known = false;
            for (const std::string& name : classNames) known = known || toLowerAscii(name) == toLowerAscii(folder);
            if (!known)
                out.warnings.push_back(std::string(kClassesDir) + "/" + folder + " : aucune classe du projet ne porte ce nom, ses fichiers sont ignorés");
        }
    }
    return true;
}

}  // namespace fl
