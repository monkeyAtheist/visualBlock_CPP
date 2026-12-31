// desktop_transport.cpp — la fenêtre de bureau d'un programme (après la 0.62) : sa vue dessinée dans une fenêtre du
// système, sans navigateur ni serveur. Voir desktop_transport.h.
//
// Trois parties :
//   1. le registre des emplacements (ce que panel_transport.h déclare), sans serveur : la fenêtre lit et règle les
//      valeurs dans le même processus, sous leur verrou ;
//   2. la vue : le modèle vue.json, dessiné élément par élément comme le fait la page web (web/js/elements.js,
//      table.js, tree.js, viewsheet.js, graph.js, plot.js, vue.js), aux mêmes places, aux mêmes tailles et aux mêmes
//      couleurs (web/style.css, web/vue.css) ;
//   3. la fenêtre : SDL3 l'ouvre et donne les événements, Dear ImGui dessine et tient la saisie de texte.
//
// Ce que la fenêtre de bureau ne fait pas, et que la fenêtre du navigateur fait : la feuille de style et le script de
// la vue (perso.css, perso.js), ses blocs de HTML, le menu d'un graphe (copier ses valeurs, exporter son image).
//
// Le clavier est tenu ici, et non par la navigation de Dear ImGui : la touche Tab suit l'ordre que la vue règle
// (« tab »), les flèches règlent une glissière ou une liste déroulante au lieu de changer d'élément, et un écran qui
// s'en va rend le clavier à personne — comme dans la page.
//
// Ce que l'utilisateur règle dans la fenêtre, et sa fermeture, sont aussi des événements pour le diagramme (les
// structures d'événements, format 46 des VI) : la fenêtre les annonce par les appels de panel_events.h, comme le
// serveur de la page — windowOpen avant le départ du diagramme, userAssign pour chaque réglage (assign, plus bas),
// userGestures pour ce qu'il fait d'un élément, un clic, une touche, une case changée, une branche ouverte (tellGestures,
// plus bas ; formats 51 et 53 des VI), windowClosing quand on la ferme.
//
// Un réglage qu'un diagramme écrit à un élément pendant que le programme tourne (le nœud « Propriétés », format 47 des
// VI ; flrt::Property, fl_panel.h) arrive avec les valeurs, sous le nom « <variable>.<réglage> » ou
// « #<élément>.<réglage> » : la fenêtre le pose par-dessus les réglages du modèle et refait l'élément par le chemin de
// sa naissance (noteProp, plus bas), comme la page (web/js/sheet.js, web/js/vue.js). L'état et l'apparence s'écrivent
// de même : un élément que le diagramme grise ou cache pendant un geste le finit comme s'il perdait le clavier — la
// saisie en cours d'un champ, d'une case de tableur est prise, ce qu'on tenait est relâché, une liste dépliée se replie
// sans rien choisir.
//
// Une vue peut avoir plusieurs fenêtres, à la façon des panels de LabWindows/CVI (le décor « popup », format 12 des
// vues). Celle qui dépend de la fenêtre du programme, ou d'une autre, s'affiche dedans : c'est une fenêtre fille de Dear
// ImGui (drawPopups). Celle qui ne dépend d'aucune est une fenêtre du système : elle a sa Window — son dessinateur, son
// contexte de Dear ImGui, son State —, et drawWindow, handle et l'échelle y passent chacune à son tour (use). Ce qui vaut
// pour toutes est dans Common : lesquelles sont ouvertes, laquelle a le clavier, la modale. Ouvrir et fermer se disent
// comme les valeurs, dans la case « #<fenêtre>.shown » ; les règles sont celles de la page (web/js/windows.js).
//
// Pour les essais, des variables d'environnement : FILAIRE_BUREAU_SCRIPT (des gestes joués sans souris ni clavier, et
// l'état de la fenêtre écrit dans un fichier), FILAIRE_BUREAU_TRACE (chaque réglage, sur la sortie d'erreur),
// FILAIRE_BUREAU_CHRONO (la première image, le nombre d'images), FILAIRE_BUREAU_VUE (un fichier vue.json lu à la place
// de celui du programme), FILAIRE_BUREAU_ICONE (un fichier d'icône lu à la place de celui de la vue),
// FILAIRE_BUREAU_ECHELLE, FILAIRE_BUREAU_THEME, FILAIRE_BUREAU_POLICE, FILAIRE_BUREAU_POLICE_GRAS et
// FILAIRE_BUREAU_POLICE_FIXE (un fichier de police ; « aucune » : la police incluse de Dear ImGui, celle d'un poste qui
// n'a aucune des polices cherchées), FILAIRE_BUREAU_POLICES (un dossier de polices de plus, lu avant ceux du poste quand
// un élément nomme la sienne), FILAIRE_BUREAU_MESURES (« windows » : la hauteur des polices telle que Windows la lit dans
// leurs fichiers ; « hhea » : comme ailleurs), FILAIRE_BUREAU_VIRGULE (« 1 » : l'ordinateur écrit ses nombres avec une
// virgule, pour ce qu'un tableur copie ; « 0 » : avec un point), FILAIRE_BUREAU_SEULE (« 1 » : un système qui n'ouvre pas
// d'autre fenêtre que celle du programme ; les autres s'affichent alors dedans), et FILAIRE_IHM_STOP_MS (ce qu'on laisse au
// diagramme pour finir quand on ferme la fenêtre), comme la fenêtre web.

#include "desktop_transport.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cfloat>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <deque>
#include <functional>
#include <initializer_list>
#include <iterator>
#include <locale>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <system_error>
#include <thread>
#include <utility>
#include <vector>

#include <SDL3/SDL.h>
#define SDL_MAIN_HANDLED   // main est celui du programme : SDL n'a pas à le remplacer
#include <SDL3/SDL_main.h>

#include "imgui.h"
#include "imgui_internal.h"   // ClearActiveID : rendre le clavier à personne
#include "imgui_impl_sdl3.h"
#include "imgui_impl_sdlrenderer3.h"

#include "disk_transport.h"
#include "fl_json.h"
#include "frame_transport.h"
#include "panel_events.h"
#include "panel_transport.h"

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <dwrite.h>
#endif

// Dear ImGui et ce fichier se compilent avec les mêmes symboles : ceux que donnent l'outil (src/tiers.cpp) et le CMakeLists.txt
// d'un projet.
static_assert(sizeof(ImWchar) == 4, "compilez avec IMGUI_USE_WCHAR32, comme Filaire : un émoji n'entre pas dans seize bits");

namespace fl::panel {

namespace {

using Clock = std::chrono::steady_clock;
using flrt::JsonKind;
using flrt::JsonValue;

// ----------------------------------------------------------------------------------------------------------------------
// 1. Le registre
// ----------------------------------------------------------------------------------------------------------------------

struct Gone {
    std::string json;
    std::uint64_t changed = 0;
    std::vector<Sample> trail;
    std::uint64_t before = 0;
    bool drawn = false;     // c'était une image
    Picture picture;        // … la dernière
};

struct Registry {
    std::mutex mu;                              // les listes ; pris avant le verrou d'un emplacement, jamais après
    std::vector<Slot*> slots;
    std::map<std::string, Gone> gone;           // la dernière valeur des emplacements détruits
    std::map<std::string, std::size_t> traced;  // les variables des graphes déroulants, et la longueur de leur trace
    Clock::time_point origin = Clock::now();
    std::atomic<std::uint64_t> version{1};
    std::atomic<bool> open{false};              // la fenêtre est ouverte
    std::atomic<bool> windowGone{false};        // elle est fermée
    std::atomic<bool> done{false};              // le diagramme a fini
    std::atomic<int> code{0};
    std::string error;                          // l'erreur qui l'a arrêté (sous mu)
    Orders orders;                              // ce que le diagramme fait faire aux éléments (sous mu)
    std::atomic<bool> raising{false};           // … et à la fenêtre : la mettre au premier plan,
    std::atomic<bool> closing{false};           //   la fermer
    // Le réveil de la fenêtre : elle attend un événement tant que rien ne change ; un changement lui en envoie un, et un
    // seul tant qu'elle ne l'a pas lu.
    std::atomic<bool> listening{false};
    std::atomic<bool> woken{false};
    std::atomic<bool> read{false};              // le disque lui a répondu (told) : une image est due
    std::atomic<std::uint32_t> wakeEvent{0};
    // La boîte de dialogue en cours (sous mu) ; askMu : une à la fois, pris avant mu.
    std::mutex askMu;
    bool dialogOpen = false;
    bool answered = false;
    std::uint64_t dialogId = 0;
    Clock::time_point dialogUntil{};            // quand une popup se referme d'elle-même ; l'instant zéro : jamais
    Dialog dialog;
    Answer answer;
    // Les notifications que la fenêtre n'a pas encore prises, chacune avec son rang : la première que donne le programme a 1 (sous mu).
    std::vector<std::pair<std::uint64_t, Notice>> notices;
    std::uint64_t noticeId = 0;
};
constexpr std::chrono::milliseconds kLate{1500};   // ce qu'on laisse à la fenêtre pour refermer une popup au bout de son temps

Registry& registry()
{
    static Registry* r = new Registry;   // jamais détruit : le fil du diagramme peut encore s'en servir quand main finit
    return *r;
}

void wake(Registry& r)
{
    if (!r.listening.load() || r.woken.exchange(true)) return;
    SDL_Event event;
    SDL_zero(event);
    event.type = r.wakeEvent.load();
    event.common.timestamp = SDL_GetTicksNS();
    // Ajouté à la file, jamais poussé. SDL_PushEvent appelle d'abord, sous son verrou et dans le fil qui pousse, ceux qui
    // regardent les événements — onExpose, plus bas. Or qui réveille tient le verrou d'une valeur (fl_panel.h prend sa
    // version sous ce verrou) ou celui du registre, et la fenêtre, redessinée depuis onExpose pendant qu'on la tire par
    // sa barre de titre ou par son bord, tient le verrou de SDL et attend celui de la valeur : les deux fils
    // s'attendaient, et le programme se figeait — vu sous Wine, une fois sur dix. SDL_PeepEvents n'appelle personne :
    // SDL_events.h le dit du filtre (« events added with SDL_PeepEvents() do not »), et SDL_PushEvent n'est, dans SDL 3.4,
    // que cet appel précédé de l'autre. Le fil qui attend est réveillé de même.
    if (SDL_PeepEvents(&event, 1, SDL_ADDEVENT, 0, 0) <= 0) r.woken = false;   // la file est pleine, ou fermée : le prochain changement réessaiera
}

// Le disque a répondu à la fenêtre : elle a une image à faire. De n'importe quel fil.
void told()
{
    Registry& r = registry();
    r.read = true;
    wake(r);
}

std::uint64_t bump(Registry& r)
{
    const std::uint64_t version = ++r.version;
    wake(r);
    return version;
}

}  // namespace

std::uint64_t nextVersion()
{
    return bump(registry());
}

double elapsed()
{
    return std::chrono::duration<double>(Clock::now() - registry().origin).count();
}

void add(Slot& slot)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    r.slots.push_back(&slot);
    r.gone.erase(slot.id);
    if (const auto traced = r.traced.find(slot.id); traced != r.traced.end()) slot.trace(traced->second);
}

void remove(Slot& slot)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    const auto at = std::find(r.slots.begin(), r.slots.end(), &slot);
    if (at == r.slots.end()) return;
    r.slots.erase(at);
    if (!r.open) return;   // sans fenêtre, personne ne la lira
    Gone last;
    slot.trail(0, ~std::uint64_t{0}, last.trail, last.before);
    last.drawn = slot.picture(last.picture);
    if (slot.snapshot(0, last.json, last.changed)) {
        last.changed = bump(r);   // la fenêtre la relit une dernière fois : elle ne changera plus
        r.gone[slot.id] = std::move(last);
    }
}

// Un programme à fenêtre de bureau n'a ni dossier d'exécution ni serveur : ces fonctions ne servent qu'à l'édition de
// liens (fl_panel.h les nomme).
bool open(int&, char**) { return false; }
void start() {}
void finish(int) {}
int port() { return 0; }
bool openIhm(const Ihm&) { return false; }
int closeIhm(int code, const std::string&) { return code; }

// Les méthodes de l'IHM (format 52 des VI) : la fenêtre lit ces ordres avec les valeurs (pull, plus bas), et les exécute dans son
// fil (obey).
void order(const std::string& id, const std::string& method, const std::string& args)
{
    Registry& r = registry();
    if (!r.open) return;   // sans fenêtre, personne ne le lira
    const std::lock_guard<std::mutex> lock(r.mu);
    Order given;
    given.id = id;
    given.method = method;
    given.args = args;
    given.version = bump(r);
    r.orders.give(std::move(given));
}

void resetValues(const std::vector<std::string>& ids)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    for (Slot* slot : r.slots)
        if (std::find(ids.begin(), ids.end(), slot->id) != ids.end()) slot->reset();
}

void clearTrails(const std::string& id, const std::vector<std::string>& traced)
{
    Registry& r = registry();
    std::string ranks;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        for (const std::string& name : traced) {
            std::uint64_t next = 0;
            for (Slot* slot : r.slots)
                if (slot->id == name) next = slot->clearTrail();
            ranks += (ranks.empty() ? "\"" : ",\"") + name + "\":" + std::to_string(next);
        }
    }
    order(id, "clear", "\"trails\":{" + ranks + "},\"t\":" + std::to_string(elapsed()));
}

void raiseWindow()
{
    Registry& r = registry();
    r.raising = true;
    bump(r);
}

void closeWindow()
{
    Registry& r = registry();
    if (r.done) return;   // le diagramme a fini : la fenêtre reste, ou se ferme, comme le projet le dit
    r.closing = true;
    bump(r);
}

bool asks()
{
    Registry& r = registry();
    return r.open && !r.windowGone;
}

bool ask(const Dialog& dialog, Answer& answer)
{
    Registry& r = registry();
    if (!asks()) return false;
    answer = Answer();
    const std::lock_guard<std::mutex> one(r.askMu);
    if (r.windowGone || r.done) return true;   // plus personne pour répondre
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        r.dialog = dialog;
        ++r.dialogId;
        r.dialogUntil = dialog.delay > 0 ? Clock::now() + std::chrono::milliseconds(dialog.delay) : Clock::time_point{};
        r.dialogOpen = true;
        r.answered = false;
    }
    bump(r);
    for (;;) {
        {
            const std::lock_guard<std::mutex> lock(r.mu);
            // Au bout de son temps, c'est la fenêtre qui referme une popup : elle seule sait ce qu'on y a coché ou écrit. Une fenêtre
            // que le système retient — on la tient par sa barre de titre — ne retient pas le diagramme.
            const bool late = !r.answered && r.dialogUntil != Clock::time_point{} && Clock::now() > r.dialogUntil + kLate;
            if (r.answered || r.windowGone || late) {
                if (r.answered) answer = r.answer;
                else if (late && !r.windowGone && (dialog.kind == "popup" || dialog.late > 0)) answer.button = dialog.late;
                r.dialogOpen = false;
                break;
            }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    bump(r);
    return true;
}

bool notify(const Notice& notice)
{
    Registry& r = registry();
    if (!asks()) return false;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        r.notices.emplace_back(++r.noticeId, notice);
        if (r.notices.size() > kNotices) r.notices.erase(r.notices.begin());
    }
    bump(r);
    return true;
}

namespace {

// ----------------------------------------------------------------------------------------------------------------------
// 2. La vue : son modèle (vue.json, écrit par src/view.cpp)
// ----------------------------------------------------------------------------------------------------------------------

const JsonValue* member(const JsonValue& o, const char* name)
{
    const JsonValue* found = nullptr;
    for (const flrt::JsonMember& m : o.members)
        if (m.name == name) found = &m.value;
    return found;
}

const JsonValue* member(const JsonValue& o, const std::string& name)
{
    return member(o, name.c_str());
}

bool hasNumber(const JsonValue& o, const char* name)
{
    const JsonValue* v = member(o, name);
    return v && v->kind == JsonKind::Number && std::isfinite(v->number);
}

double numberOf(const JsonValue& o, const char* name, double fallback)
{
    const JsonValue* v = member(o, name);
    return v && v->kind == JsonKind::Number && std::isfinite(v->number) ? v->number : fallback;
}

std::string textOf(const JsonValue& o, const char* name, const std::string& fallback = std::string())
{
    const JsonValue* v = member(o, name);
    return v && v->kind == JsonKind::String ? v->text : fallback;
}

// Un réglage par oui ou par non ; ce qui n'en est pas un vaut « fallback ».
bool flagOf(const JsonValue& o, const char* name, bool fallback)
{
    const JsonValue* v = member(o, name);
    return v && v->kind == JsonKind::Bool ? v->boolean : fallback;
}

std::string orElse(const std::string& text, const std::string& fallback) { return text.empty() ? fallback : text; }

bool endsWith(const std::string& s, const char* tail)
{
    const std::size_t n = std::strlen(tail);
    return s.size() >= n && s.compare(s.size() - n, n, tail) == 0;
}

// --- Les types du projet, et ce qu'un type est (web/js/types.js) -----------------------------------------------------

struct TypeValue {
    std::string id;
    std::string name;
    double value = 0;
};

struct TypeField {
    std::string id;
    std::string name;
    std::string type;
    JsonValue initial;                // sa valeur de départ, s'il en dit une
    bool hasInitial = false;
};

struct TypeDef {
    std::string name;
    std::string kind;                 // « enum », « cluster », « class »
    std::vector<TypeValue> values;    // une énumération
    std::vector<TypeField> fields;    // un cluster
};

using Types = std::vector<TypeDef>;

const TypeDef* typeNamed(const Types& types, const std::string& name)
{
    for (const TypeDef& t : types)
        if (t.name == name) return &t;
    return nullptr;
}

// « f64[][] » : la base f64, le rang 2 ; « dict<string,f64> » : la base dict, ses clés et ses valeurs.
struct Split {
    std::string base;
    int rank = 0;
    std::string key;
    std::string item;
};

Split splitType(const std::string& type)
{
    Split s;
    if (type.rfind("dict<", 0) == 0 && !type.empty() && type.back() == '>') {
        const std::size_t comma = type.find(',');
        if (comma != std::string::npos) {
            s.base = "dict";
            s.key = type.substr(5, comma - 5);
            s.item = type.substr(comma + 1, type.size() - comma - 2);
            return s;
        }
    }
    s.base = type;
    while (endsWith(s.base, "[]")) {
        s.base.erase(s.base.size() - 2);
        ++s.rank;
    }
    return s;
}

std::string makeType(const std::string& base, int rank)
{
    std::string out = base;
    for (int k = 0; k < rank; ++k) out += "[]";
    return out;
}

struct IntKind {
    int bits = 32;
    bool isSigned = true;
};

bool intKind(const std::string& base, IntKind& kind)
{
    static const struct {
        const char* name;
        int bits;
        bool isSigned;
    } kInts[] = {{"i8", 8, true}, {"u8", 8, false}, {"i16", 16, true}, {"u16", 16, false}, {"i32", 32, true}, {"u32", 32, false}, {"i64", 64, true}, {"u64", 64, false}};
    for (const auto& entry : kInts) {
        if (base != entry.name) continue;
        kind.bits = entry.bits;
        kind.isSigned = entry.isSigned;
        return true;
    }
    return false;
}

bool isIntBase(const std::string& base)
{
    IntKind kind;
    return intKind(base, kind);
}

bool isFloatBase(const std::string& base) { return base == "f64" || base == "f32"; }
bool isRealBase(const std::string& base) { return isIntBase(base) || isFloatBase(base); }

bool isEnumBase(const Types& types, const std::string& base)
{
    const TypeDef* t = typeNamed(types, base);
    return t && t->kind == "enum";
}

bool isClusterBase(const Types& types, const std::string& base)
{
    const TypeDef* t = typeNamed(types, base);
    return t && t->kind == "cluster";
}

bool isNumberType(const std::string& type)
{
    const Split s = splitType(type);
    return s.rank == 0 && isRealBase(s.base);
}

bool isScalarEnum(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    return s.rank == 0 && isEnumBase(types, s.base);
}

bool isScalarCluster(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    return s.rank == 0 && isClusterBase(types, s.base);
}

// Un dictionnaire dont les entrées se saisissent : des clés chaînes ou entières, des valeurs nombres, booléens ou chaînes.
bool isWritableDict(const std::string& type)
{
    const Split s = splitType(type);
    if (s.base != "dict" || s.key == "key") return false;
    const Split value = splitType(s.item);
    return value.rank == 0 && (isRealBase(value.base) || value.base == "bool" || value.base == "string");
}

// Une valeur qui se saisit en texte (types.js, isEditable).
bool isEditable(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    if (s.base == "mat") return s.rank == 0;
    if (s.base == "dict") return isWritableDict(type);
    if (s.base == "image" || s.base == "sound" || isClusterBase(types, s.base)) return false;
    if (!(isRealBase(s.base) || s.base == "bool" || s.base == "string" || s.base == "c64" || isEnumBase(types, s.base))) return false;
    return s.rank < 2 || (s.rank == 2 && s.base != "string");
}

// La saisie occupe-t-elle plusieurs lignes ? (une chaîne par ligne, une rangée par ligne)
bool isMultiline(const std::string& type)
{
    const Split s = splitType(type);
    return s.base == "string" || s.rank > 1 || s.base == "mat" || s.base == "dict";
}

// Ce qui se montre dans une fenêtre : une valeur d'un type connu (elements.js, onPanel). Une référence, un objet, une
// session n'y ont pas d'élément.
bool onPanel(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    if (s.base == "dict") return s.key != "key" && !s.item.empty();
    if (const TypeDef* named = typeNamed(types, s.base)) return named->kind != "class";
    return isRealBase(s.base) || s.base == "bool" || s.base == "string" || s.base == "c64" || s.base == "mat" || s.base == "image" || s.base == "sound";
}

// Comment les valeurs d'un type se rangent dans un tableur (web/js/table.js, tableKind) : un tableau de clusters, un champ
// par colonne ; un tableau de valeurs simples, une seule colonne ; un tableau à deux dimensions ou une matrice, une rangée
// par ligne ; un dictionnaire, une clé par ligne. None : ce type n'a pas de tableur.
enum class TableKind { None, Records, List, Grid, Dict };

TableKind tableKind(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    if (type == "mat" || s.rank == 2) return TableKind::Grid;
    if (s.base == "dict" && s.rank == 0) return TableKind::Dict;
    if (s.rank != 1) return TableKind::None;
    return isClusterBase(types, s.base) ? TableKind::Records : TableKind::List;
}

// Le type d'une de ses lignes : un élément du tableau, une rangée, la valeur d'une clé.
std::string lineTypeOf(const std::string& type)
{
    if (type == "mat") return "f64[]";
    const Split s = splitType(type);
    return s.base == "dict" ? s.item : makeType(s.base, s.rank - 1);
}

// --- Ce qu'un type permet de tracer (web/js/plot.js) -----------------------------------------------------------------

struct PlotShape {
    int kind = 0;        // 0 : rien ; 1 : un signal ; 2 : des abscisses et des ordonnées ; 3 : un point
    std::string a;       // le signal : ses valeurs ; sinon les abscisses
    std::string b;       // le signal : son pas ; sinon les ordonnées
    std::string c;       // le signal : son origine, s'il en a une
};

std::string lowered(std::string s)
{
    for (char& ch : s)
        if (ch >= 'A' && ch <= 'Z') ch = static_cast<char>(ch - 'A' + 'a');
    return s;
}

std::string trimmed(const std::string& s)
{
    std::size_t a = 0;
    std::size_t b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t' || s[a] == '\n' || s[a] == '\r')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\n' || s[b - 1] == '\r')) --b;
    return s.substr(a, b - a);
}

// Ce qu'un cluster donne à tracer, d'après ses champs : un signal (un seul tableau de nombres, et un pas nommé « dt »,
// « dx » ou « pas » ; son origine, « t0 », « x0 » ou « origine ») ; des abscisses et des ordonnées (deux tableaux de
// nombres) ; un point (deux nombres).
PlotShape plotShape(const Types& types, const std::string& base)
{
    PlotShape shape;
    const TypeDef* t = typeNamed(types, base);
    if (!t || t->kind != "cluster") return shape;
    std::vector<const TypeField*> arrays;
    std::vector<const TypeField*> numbers;
    for (const TypeField& f : t->fields) {
        const Split s = splitType(f.type);
        if (!isRealBase(s.base)) continue;
        if (s.rank == 1) arrays.push_back(&f);
        else if (s.rank == 0) numbers.push_back(&f);
    }
    const auto named = [&](std::initializer_list<const char*> names) -> const TypeField* {
        for (const TypeField* f : numbers) {
            const std::string name = lowered(trimmed(f->name));
            for (const char* wanted : names)
                if (name == wanted) return f;
        }
        return nullptr;
    };
    const TypeField* step = named({"dt", "dx", "pas"});
    if (arrays.size() == 1 && step) {
        shape.kind = 1;
        shape.a = arrays[0]->id;
        shape.b = step->id;
        if (const TypeField* origin = named({"t0", "x0", "origine"})) shape.c = origin->id;
    } else if (t->fields.size() == 2 && arrays.size() == 2) {
        shape.kind = 2;
        shape.a = arrays[0]->id;
        shape.b = arrays[1]->id;
    } else if (t->fields.size() == 2 && numbers.size() == 2) {
        shape.kind = 3;
        shape.a = numbers[0]->id;
        shape.b = numbers[1]->id;
    }
    return shape;
}

// Les graphes qui conviennent à un type, celui d'office en premier ; aucun s'il ne se trace pas.
std::vector<std::string> plotStyles(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    if (type.empty() || s.base == "dict") return {};
    if (isRealBase(s.base)) {
        if (s.rank == 0) return {"chart"};
        if (s.rank == 1) return {"graph"};
        if (s.rank == 2) return {"graph", "xy"};
        return {};
    }
    if (s.base == "mat") return s.rank == 0 ? std::vector<std::string>{"graph", "xy"} : std::vector<std::string>{};
    if (s.base == "c64") {
        if (s.rank == 1) return {"xy", "graph"};
        if (s.rank == 2) return {"xy"};
        return {};
    }
    const PlotShape shape = plotShape(types, s.base);
    if (shape.kind == 1) return s.rank <= 1 ? std::vector<std::string>{"graph"} : std::vector<std::string>{};
    if (shape.kind == 2) return s.rank <= 1 ? std::vector<std::string>{"xy"} : std::vector<std::string>{};
    if (shape.kind == 3) return s.rank == 1 ? std::vector<std::string>{"xy"} : std::vector<std::string>{};
    return {};
}

bool isPlot(const std::string& style) { return style == "chart" || style == "graph" || style == "xy"; }

// Les formes qu'un élément peut prendre, la première d'office (web/js/elements.js, stylesFor).
std::vector<std::string> stylesFor(const Types& types, const std::string& type, bool control)
{
    std::vector<std::string> out;
    const std::vector<std::string> plots = control ? std::vector<std::string>() : plotStyles(types, type);
    const Split s = splitType(type);
    if (type == "bool") out = control ? std::vector<std::string>{"button", "switch", "check", "rocker", "toggle", "lit"} : std::vector<std::string>{"led", "check"};
    else if (isNumberType(type)) {
        out = control ? std::vector<std::string>{"field", "slider", "knob"} : std::vector<std::string>{"field", "bar", "gauge", "tank", "thermo", "big", "seven", "clock"};
        out.insert(out.end(), plots.begin(), plots.end());
    } else if (isScalarEnum(types, type)) out = {control ? "select" : "field"};
    else if (isScalarCluster(types, type)) {
        out = {"group"};
        out.insert(out.end(), plots.begin(), plots.end());
    } else if (type == "string") out = control ? std::vector<std::string>{"text", "tree", "files"} : std::vector<std::string>{"text", "tree", "web"};
    else if (type == "image") out = control ? std::vector<std::string>{"text"} : std::vector<std::string>{"picture", "text"};
    else {
        out = s.rank == 1 && s.base != "dict" && !control ? std::vector<std::string>{"list", "text"} : std::vector<std::string>{"text"};
        if (tableKind(types, type) != TableKind::None) out.push_back("table");
        out.insert(out.end(), plots.begin(), plots.end());
    }
    return out;
}

std::string styleOf(const Types& types, const std::string& type, bool control, const std::string& wanted)
{
    const std::vector<std::string> styles = stylesFor(types, type, control);
    return std::find(styles.begin(), styles.end(), wanted) != styles.end() ? wanted : styles.front();
}

// La forme d'un champ de cluster, dans un groupe : celle d'office de son type ; une image y dit sa taille, ses pixels restent
// à la variable (elements.js, clusterElement).
std::string partStyle(const Types& types, const std::string& type, bool control)
{
    return styleOf(types, type, control, type == "image" ? std::string("text") : std::string());
}

// Un bouton porte son nom : il n'a pas de libellé au-dessus de lui (elements.js, isKey).
bool isKey(const std::string& style) { return style == "button" || style == "lit"; }

// Une barre, une glissière sont couchées, ou debout (« dir » : « v ») ; un réservoir, un thermomètre sont toujours debout
// (elements.js, isUpright).
bool isUpright(const std::string& style, const JsonValue& props)
{
    return style == "tank" || style == "thermo" || ((style == "bar" || style == "slider") && textOf(props, "dir") == "v");
}

// Les formes qui ont une échelle la montrent graduée d'office (« scale »), sauf une barre, qui ne l'est que si on le
// demande (elements.js, hasScale et scaleShown).
bool scaleShown(const std::string& style, const JsonValue& props)
{
    if (style != "bar" && style != "gauge" && style != "tank" && style != "thermo" && style != "knob") return false;
    return flagOf(props, "scale", style != "bar");
}

// Les formes qui prennent la couleur qu'on leur règle (« color ») à la place de celle de leur type (elements.js, isTinted).
bool isTinted(const std::string& style)
{
    return style == "bar" || style == "gauge" || style == "tank" || style == "thermo" || style == "knob" || style == "big" || style == "seven";
}

// --- La vue ----------------------------------------------------------------------------------------------------------

struct Var {
    std::string id;
    std::string name;
    std::string type;
    std::string base;         // la base dans laquelle ses entiers s'écrivent : « hex », « bin », ou rien
    bool control = false;
    bool global = false;
    JsonValue initial;        // sa valeur avant que le programme ait rien dit
    bool hasInitial = false;
    std::string path;         // le diagramme en attend un chemin du disque : « open », « save », « folder », « any » ; vide : non
    std::string files;        // … de ces sortes de fichiers : « Images|*.png;*.jpg »
};

struct Screen {
    std::string id;
    std::string title;
};

// Un onglet d'un élément « tabs ».
struct Page {
    std::string id;
    std::string title;
};

// Une ligne d'une barre de menus : un menu, un article d'un menu, un séparateur.
struct MenuLine {
    std::string id;                 // le nom que la variable de la barre reçoit ; vide : un séparateur
    std::string title;
    std::string to;                 // l'écran où il mène de plus
    bool dimmed = false;
    std::vector<MenuLine> lines;    // pour un menu : ses articles et ses séparateurs
    // Un menu qui a un article se déroule ; sans aucun, il en est un lui-même : on clique son titre.
    bool unfolds() const
    {
        return std::any_of(lines.begin(), lines.end(), [](const MenuLine& line) { return !line.id.empty(); });
    }
};

struct Item {
    std::string id;
    std::string kind;         // la forme que le modèle demande
    std::string style;        // celle qu'il prend : la sienne si elle convient à sa variable, sinon celle d'office
    JsonValue props;          // l'élément, entier : ses réglages — ceux du modèle, sous ceux que le diagramme lui a écrits
    JsonValue model;          // tel que le modèle le dit ; gardé à la première écriture du diagramme
    std::vector<std::pair<std::string, JsonValue>> written;   // ce que le diagramme lui a écrit : réglage, valeur — null : retiré
    const Var* v = nullptr;   // sa variable ; pour un élément lié à rien, « own »
    Var own;
    bool decor = false;
    bool loose = false;       // lié à rien : il se dessine, et rien ne s'y règle
    bool over = false;        // un cadre posé sur une forme : il est devant elle (readVue)
    std::string screen;       // son écran — celui de son conteneur, s'il en a un — ; vide : il est sur tous
    int tab = 0;              // son rang de tabulation, ou 0
    float x = 0;              // sa place, depuis le coin de la vue, ou du contenu de son conteneur
    float y = 0;
    float w = 0;
    float h = 0;              // 0 : la hauteur de son contenu
    int in = -1;              // le rang, dans la vue, de ce qui le contient — un panneau, des onglets, une fenêtre de plus — ; -1 : la fenêtre principale
    std::size_t page = 0;     // … et le rang de l'onglet où il est
    // Pour un panneau, des onglets : ce qu'ils tiennent (leurs rangs dans la vue), dans l'ordre du dessin.
    std::vector<std::size_t> held;
    std::vector<Page> pages;          // les onglets
    int side = 0;                     // où est leur barre : 0, en haut ; 1, en bas ; 2, à gauche ; 3, à droite ; 4, cachée
    const Var* pageVar = nullptr;     // la variable qui dit l'onglet montré
    // Pour une barre de menus, tournée vers le bord que dit « side » (0 à 3) : ses menus, et la commande de texte qui reçoit
    // le nom de l'article choisi.
    std::vector<MenuLine> menus;
    const Var* pickVar = nullptr;
    // Une fenêtre de plus (« popup ») : le rang de celle dont elle dépend, sinon kMain ou kAlone.
    int parent = -2;
    int popup = -1;           // celle où il est — pour une fenêtre, elle-même — ; -1 : la fenêtre principale
};
// Une fenêtre de plus dépend de la fenêtre principale, ou d'aucune : c'est alors une vraie fenêtre, à part.
constexpr int kMain = -1;
constexpr int kAlone = -2;

struct Vue {
    std::string title;
    float w = 820;
    float h = 500;
    bool scale = true;         // la zone suit la taille de la fenêtre ; faux : elle garde la sienne
    bool closeAtEnd = false;
    std::string stop;          // la commande que la fermeture de la fenêtre met à vrai
    int start = 0;             // 0, à la taille de la vue ; 1, agrandie ; 2, en plein écran
    std::string theme;
    std::string screenVar;     // la variable qui dit l'écran montré
    std::string icon;
    bool closable = true;      // la croix ferme la fenêtre pendant que le diagramme tourne
    bool resizable = true;
    bool movable = true;
    bool top = false;          // toujours au premier plan
    std::vector<Var> vars;
    std::vector<Item> items;
    std::vector<std::size_t> roots;   // les éléments posés sur la fenêtre même, dans l'ordre du dessin
    std::vector<int> popups;          // ses autres fenêtres, dans l'ordre du modèle
    std::vector<Screen> screens;
    Types types;
};

// La variable qu'un élément nomme : par son identifiant, sinon par son nom ; une variable du VI principal d'abord, sinon
// une variable globale du projet (viewsheet.js, variableOf ; src/view.cpp).
const Var* variableOf(const std::vector<Var>& vars, const std::string& said)
{
    if (said.empty()) return nullptr;
    for (const bool global : {false, true}) {
        for (const Var& v : vars)
            if (v.global == global && v.id == said) return &v;
        for (const Var& v : vars)
            if (v.global == global && v.name == said) return &v;
    }
    return nullptr;
}

// Les décors et les formes que cette fenêtre dessine : ceux du designer (src/view.cpp, kDecors et kForms). Un élément
// d'une autre sorte — le designer en a appris un que ce runtime ne connaît pas encore — n'empêche rien : lié à une
// variable, il prend la forme d'office de son type (readVue, styleOf), comme dans la page une forme qui ne convient pas ;
// lié à rien, il garde sa place, vide (drawDecor). L'outil l'a dit en avertissement (src/view.cpp, kDesktopKinds), et
// tests/test_vue_bureau.py tient les trois listes d'accord.
bool isDecorKind(const std::string& kind)
{
    return kind == "label" || kind == "frame" || kind == "image" || kind == "html" || kind == "nav" || kind == "goto" || kind == "panel" || kind == "tabs" || kind == "menu" ||
           kind == "popup" || kind == "line" || kind == "shape";
}

// Une fenêtre de plus (format 12 des vues) : elle s'ouvre et se ferme pendant que le programme tourne.
bool isPopup(const Item& it) { return it.kind == "popup"; }

// Un décor qui contient d'autres éléments (viewsheet.js, holds) : un panneau, des onglets, une fenêtre de plus.
bool holdsItems(const std::string& kind) { return kind == "panel" || kind == "tabs" || kind == "popup"; }

// Un décor qui prend le pointeur partout où il est, et pas seulement sur ses boutons : ce qu'il couvre ne s'atteint pas à
// travers lui.
bool coversItems(const std::string& kind) { return holdsItems(kind) || kind == "menu"; }

bool isFormKind(const std::string& kind)
{
    static const char* const kForms[] = {"button", "switch", "check", "led", "field", "slider", "bar", "select", "text", "list", "group", "chart", "graph", "xy",
                                         "rocker", "toggle", "lit", "knob", "gauge", "tank", "thermo", "big", "table", "tree", "seven", "clock", "picture", "files", "web"};
    for (const char* form : kForms)
        if (kind == form) return true;
    return false;
}

// Ce qu'un élément montre tant qu'il n'est lié à aucune variable : son type, et s'il se règle (viewsheet.js, SAMPLES). Une
// liste déroulante et un groupe n'existent que par leur variable.
bool sampleOf(const std::string& kind, std::string& type, bool& control)
{
    static const struct {
        const char* kind;
        const char* type;
        bool control;
    } kSamples[] = {{"button", "bool", true}, {"switch", "bool", true}, {"check", "bool", true}, {"led", "bool", false}, {"field", "f64", true}, {"slider", "f64", true},
                    {"bar", "f64", false},    {"text", "string", false}, {"list", "f64[]", false}, {"chart", "f64", false}, {"graph", "f64[]", false}, {"xy", "c64[]", false},
                    {"rocker", "bool", true}, {"toggle", "bool", true}, {"lit", "bool", true}, {"knob", "f64", true}, {"gauge", "f64", false}, {"tank", "f64", false},
                    {"thermo", "f64", false}, {"big", "f64", false}, {"table", "f64[][]", true}, {"tree", "string", true}, {"seven", "f64", false},
                    {"clock", "f64", false},  {"picture", "image", false}, {"files", "string", true}, {"web", "string", false}};
    for (const auto& sample : kSamples) {
        if (kind != sample.kind) continue;
        type = sample.type;
        control = sample.control;
        return true;
    }
    return false;
}

// Le nom d'une forme, selon son rôle (viewsheet.js, nameOf).
std::string formName(const std::string& kind, bool control)
{
    if (kind == "field") return control ? "Champ" : "Afficheur";
    if (kind == "text") return control ? "Champ de texte" : "Afficheur de texte";
    if (kind == "check" && !control) return "Case";
    static const struct {
        const char* kind;
        const char* name;
    } kNames[] = {{"button", "Bouton"}, {"switch", "Interrupteur"}, {"check", "Case à cocher"}, {"led", "Voyant"}, {"slider", "Glissière"}, {"bar", "Barre"}, {"select", "Liste déroulante"},
                  {"list", "Liste"},    {"group", "Groupe"},        {"chart", "Graphe déroulant"}, {"graph", "Graphe"}, {"xy", "Graphe XY"},
                  {"rocker", "Interrupteur à bascule"}, {"toggle", "Interrupteur à levier"}, {"lit", "Bouton lumineux"}, {"knob", "Bouton rotatif"}, {"gauge", "Cadran"},
                  {"tank", "Réservoir"}, {"thermo", "Thermomètre"}, {"big", "Grand afficheur"}, {"table", "Tableur"}, {"tree", "Arbre"},
                  {"seven", "Afficheur 7 segments"}, {"clock", "Horloge"}, {"picture", "Afficheur d'image"}, {"files", "Explorateur de fichiers"},
                  {"web", "Cadre web"}};
    for (const auto& entry : kNames)
        if (kind == entry.kind) return entry.name;
    return kind;
}

// Le rang de tabulation d'un élément (« tab », un entier à partir de 1), ou 0 : il n'en a pas.
int tabRank(const JsonValue& item)
{
    const double rank = std::round(numberOf(item, "tab", 0));
    return rank >= 1 && rank <= 32767 ? static_cast<int>(rank) : 0;
}

// Ce que montre une horloge (« dial ») : l'heure en chiffres (« digits »), en 7 segments (« seven »), sinon des aiguilles : rien.
std::string dialOf(const JsonValue& props)
{
    const std::string dial = textOf(props, "dial");
    return dial == "digits" || dial == "seven" ? dial : std::string();
}

// L'un de ces mots, ou celui qu'on prend sans eux.
std::string oneOf(const std::string& said, std::initializer_list<const char*> words, const char* other)
{
    for (const char* word : words)
        if (said == word) return said;
    return other;
}

bool wholeSaid(const JsonValue& props, const char* key, double lo, double hi, float& out);   // plus bas, avec l'apparence

// La direction d'un trait : « h », couché ; « v », debout ; « down », « up », d'un coin à l'autre.
std::string wayOf(const JsonValue& props) { return oneOf(textOf(props, "way"), {"v", "down", "up"}, "h"); }

// Le relief d'un trait, d'une forme, d'un cadre, et le style de son trait (decor.js, reliefOf et dashOf) : une flèche reste à
// plat ; ce qui est en relief est toujours plein.
bool hasHeads(const JsonValue& props) { return oneOf(textOf(props, "ends"), {"end", "start", "both"}, "none") != "none"; }
std::string reliefOf(const JsonValue& props) { return hasHeads(props) ? "flat" : oneOf(textOf(props, "relief"), {"raised", "sunken", "etched"}, "flat"); }
std::string dashOf(const JsonValue& props) { return reliefOf(props) != "flat" ? "solid" : oneOf(textOf(props, "dash"), {"dash", "dot", "dashdot", "double"}, "solid"); }

// L'épaisseur d'un trait (thickOf) : un relief en veut deux pixels, un trait double trois.
float leastOf(const JsonValue& props) { return reliefOf(props) != "flat" ? 2.0f : dashOf(props) == "double" ? 3.0f : 1.0f; }
float thickOf(const JsonValue& props)
{
    float thick = 2;
    wholeSaid(props, "thick", 1, 60, thick);
    return (std::max)(leastOf(props), thick);
}

// La pointe d'une flèche, d'après l'épaisseur du trait : sa longueur, et la moitié de sa largeur (headOf) ; ce que prend une
// flèche en travers, autant de pixels que son trait à un nombre pair près (acrossOf).
struct Head {
    float length = 0;
    float half = 0;
};
Head headOf(float thick)
{
    const float length = (std::max)(9.0f, 4 * thick);
    return {length, 0.45f * length};
}
float acrossOf(float thick)
{
    const float wide = std::ceil(0.9f * (std::max)(9.0f, 4 * thick));
    return wide + (std::fmod(std::fabs(wide - thick), 2.0f) != 0 ? 1.0f : 0.0f);
}

// La taille d'office d'un élément : sa largeur, et sa hauteur quand elle se règle (elements.js, defaultSize ;
// viewsheet.js, sizeOf). Un trait couché ou debout impose son épaisseur, ou celle de ses pointes (decor.js, drawnSize).
void defaultSize(const Types& types, Item& it)
{
    float w = 0;
    float h = 0;
    if (it.kind == "line") {
        const std::string way = wayOf(it.props);
        const float across = hasHeads(it.props) ? acrossOf(thickOf(it.props)) : thickOf(it.props);
        w = way == "h" ? 200.0f : way == "v" ? across : 160.0f;
        h = way == "h" ? across : way == "v" ? 200.0f : 100.0f;
        if (way == "h") it.h = h;
        if (way == "v") it.w = w;
    } else if (it.kind == "shape") {
        w = 140;
        h = 90;
    } else if (it.kind == "frame" || it.kind == "panel") {
        w = 240;
        h = 160;
    } else if (it.kind == "tabs") {
        w = 320;
        h = 200;
    } else if (isPopup(it)) {
        w = 320;
        h = 240;
    } else if (it.kind == "html") {
        w = 240;
        h = 120;
    } else if (it.decor) {
        w = 0;
    } else if (it.v->type.empty()) {
        w = 170;
    } else if (isPlot(it.style)) {
        w = it.style == "xy" ? 300.0f : 380.0f;
        h = it.style == "xy" ? 300.0f : 230.0f;
    } else if (it.style == "table") {
        w = 320;
        h = 180;
    } else if (it.style == "tree") {
        w = 220;
        h = 200;
    } else if (it.style == "files") {
        w = 320;
        h = 240;
    } else if (it.style == "web") {
        w = 360;
        h = 260;
    } else {
        const std::string& type = it.v->type;
        if (type == "bool") w = it.style == "button" ? 120.0f : 150.0f;
        else if (isNumberType(type)) {
            // Un cadran, un bouton rotatif, un réservoir, un thermomètre ont leur taille ; ce qui est debout, la sienne.
            static const struct {
                const char* style;
                float w;
                float h;
            } kSizes[] = {{"gauge", 200, 172}, {"knob", 150, 150}, {"tank", 110, 190}, {"thermo", 90, 200}, {"big", 180, 0}, {"seven", 180, 0}};
            w = it.style == "slider" || it.style == "bar" ? 200.0f : 150.0f;
            if (isUpright(it.style, it.props)) {
                w = 80;
                h = 180;
            }
            for (const auto& size : kSizes) {
                if (it.style != size.style) continue;
                w = size.w;
                h = size.h;
            }
            // Une horloge à aiguilles est aussi haute que large, son nom au-dessus ; celle qui écrit l'heure tient sur une ligne.
            if (it.style == "clock") {
                w = dialOf(it.props).empty() ? 130.0f : 180.0f;
                h = dialOf(it.props).empty() ? 150.0f : 0.0f;
            }
        } else if (it.style == "picture") {
            w = 240;
            h = 190;
        } else if (isScalarEnum(types, type)) w = 170;
        else if (isScalarCluster(types, type)) w = 230;
        else if (type == "string") {
            const bool tall = numberOf(it.props, "lines", 1) > 1;
            w = tall ? 240.0f : 200.0f;
            h = tall ? 90.0f : 0.0f;
        } else if (it.style == "list") {
            w = 170;
            h = 150;
        } else if (isMultiline(type)) {
            w = 240;
            h = 100;
        } else w = 220;
    }
    if (it.w <= 0) it.w = w;
    if (it.h <= 0) it.h = h;
}

// Une variable dit-elle un onglet (vue.js, saysRank) ? Il lui faut un nombre — son rang, à partir de 0 — ou un texte, son nom.
bool saysRank(const Var& v) { return v.type == "string" || isNumberType(v.type); }

// Ce qui contient chaque élément (viewsheet.js, holdersOf ; src/view.cpp) : celui qui ne nomme pas un panneau, des onglets
// ou une fenêtre de la vue (« in ») est sur la fenêtre principale. Deux règles gardent un arbre, quoi que dise le modèle : dans
// l'ordre de la liste, l'élément qui fermerait une boucle reste sur la fenêtre ; puis, de la fenêtre vers le fond, celui qui
// aurait plus de huit conteneurs autour de lui y revient, avec ce qu'il contient. Un élément contenu est sur l'écran de son
// conteneur, et sur l'onglet qu'il dit (« page »), sinon sur le premier. Une fenêtre n'est dans rien.
void readHolders(Vue& vue)
{
    constexpr int kHoldDepth = 8;   // viewsheet.js, HOLD_DEPTH
    std::vector<Item>& items = vue.items;
    std::map<std::string, int> ranks;
    for (std::size_t k = 0; k < items.size(); ++k) ranks.emplace(items[k].id, static_cast<int>(k));
    const auto at = [&](int k) -> Item& { return items[static_cast<std::size_t>(k)]; };
    for (int k = 0; k < static_cast<int>(items.size()); ++k) {
        const auto found = ranks.find(textOf(at(k).props, "in"));
        if (isPopup(at(k)) || found == ranks.end() || !holdsItems(at(found->second).kind)) continue;
        int up = found->second;
        while (up >= 0 && up != k) up = at(up).in;
        if (up < 0) at(k).in = found->second;
    }
    std::vector<int> depth(items.size(), -1);
    for (int start = 0; start < static_cast<int>(items.size()); ++start) {
        std::vector<int> chain;
        int k = start;
        while (k >= 0 && depth[static_cast<std::size_t>(k)] < 0) {
            chain.push_back(k);
            k = at(k).in;
        }
        int d = k >= 0 ? depth[static_cast<std::size_t>(k)] : -1;
        for (auto link = chain.rbegin(); link != chain.rend(); ++link) {
            if (++d > kHoldDepth) {
                at(*link).in = -1;
                d = 0;
            }
            depth[static_cast<std::size_t>(*link)] = d;
        }
    }
    for (std::size_t k = 0; k < items.size(); ++k) {
        Item& it = items[k];
        if (it.in >= 0) {
            int root = it.in;
            while (at(root).in >= 0) root = at(root).in;
            it.screen = at(root).screen;
            if (isPopup(at(root))) it.popup = root;
            const std::vector<Page>& pages = at(it.in).pages;
            const std::string said = textOf(it.props, "page");
            for (std::size_t n = 0; n < pages.size(); ++n)
                if (pages[n].id == said) it.page = n;
        }
        if (isPopup(it)) {
            it.popup = static_cast<int>(k);
            vue.popups.push_back(it.popup);
        } else (it.in >= 0 ? at(it.in).held : vue.roots).push_back(k);
    }
    // À chaque niveau, dans l'ordre du modèle, le dernier dessus ; un cadre reste derrière ce qu'il entoure, mais devant une
    // forme posée avant lui : il vient juste après elle (paintOrder, viewsheet.js).
    const auto settle = [&](std::vector<std::size_t>& list) {
        std::vector<std::size_t> behind;
        std::vector<std::size_t> others;
        std::size_t spot = 0;   // où vient un cadre, parmi les autres : après la dernière forme ; aucune encore, tout au fond
        for (const std::size_t k : list) {
            if (items[k].kind != "frame") {
                others.push_back(k);
                if (items[k].kind == "shape") spot = others.size();
            } else {
                items[k].over = spot > 0;
                if (spot == 0) behind.push_back(k);
                else others.insert(others.begin() + static_cast<std::ptrdiff_t>(spot++), k);
            }
        }
        behind.insert(behind.end(), others.begin(), others.end());
        list = std::move(behind);
    };
    settle(vue.roots);
    for (Item& it : items) settle(it.held);
}

// Celle dont dépend chaque fenêtre de plus (« parent » : sheet.js, parentsOf ; src/model.cpp, settlePopups) : la principale
// (« !main »), une autre, ou aucune. Un parent qu'on n'a pas, qui fermerait une boucle, ou au bout d'une chaîne de plus de huit
// ne compte pas.
void readParents(Vue& vue)
{
    constexpr int kPopupDepth = 8;
    const auto up = [&](int k) { return vue.items[static_cast<std::size_t>(k)].parent; };
    for (const int k : vue.popups) {
        Item& it = vue.items[static_cast<std::size_t>(k)];
        const std::string said = textOf(it.props, "parent");
        const auto found = std::find_if(vue.popups.begin(), vue.popups.end(), [&](int other) { return vue.items[static_cast<std::size_t>(other)].id == said; });
        it.parent = said == "!main" ? kMain : kAlone;
        if (found == vue.popups.end()) continue;
        int other = *found;
        while (other >= 0 && other != k) other = up(other);
        if (other < 0) it.parent = *found;
    }
    for (const int k : vue.popups) {
        int depth = 0;
        for (int other = up(k); other >= 0; other = up(other)) ++depth;
        if (depth >= kPopupDepth) vue.items[static_cast<std::size_t>(k)].parent = kAlone;
    }
}

// Celle de ce nom, ou -1.
int popupNamed(const Vue& vue, const std::string& id)
{
    for (const int k : vue.popups)
        if (vue.items[static_cast<std::size_t>(k)].id == id) return k;
    return -1;
}

// Ce que dit « to », d'un bouton, d'un article de menu : ouvrir une fenêtre (« #Reglages »), fermer celle où il est ; sinon un écran.
const char* const kClose = "!close";
bool opensPopup(const std::string& to) { return to.size() > 1 && to[0] == '#'; }
bool movesPopup(const std::string& to) { return to == kClose || opensPopup(to); }

// Ce qu'on lit sur sa barre : son titre, à défaut son nom.
std::string popupTitle(const Item& it) { return orElse(textOf(it.props, "text"), it.id); }

// Les onglets d'un élément « tabs » (viewsheet.js, pagesOf) : ceux qui ont un nom, une fois chacun ; où est leur barre, et
// la variable qui dit celui qu'on voit.
void readPages(const std::vector<Var>& vars, Item& it)
{
    if (const JsonValue* pages = member(it.props, "pages"); pages && pages->kind == JsonKind::Array) {
        for (const JsonValue& pj : pages->items) {
            if (pj.kind != JsonKind::Object) continue;
            Page page;
            page.id = textOf(pj, "id");
            page.title = orElse(textOf(pj, "title"), page.id);
            const bool known = std::any_of(it.pages.begin(), it.pages.end(), [&](const Page& other) { return other.id == page.id; });
            if (!page.id.empty() && !known) it.pages.push_back(page);
        }
    }
    const std::string side = textOf(it.props, "side");
    it.side = side == "bottom" ? 1 : side == "left" ? 2 : side == "right" ? 3 : side == "none" ? 4 : 0;
    const Var* said = variableOf(vars, textOf(it.props, "var"));
    if (said && saysRank(*said)) it.pageVar = said;
}

// Les menus d'une barre de menus (web/js/sheet.js, menusOf) : ceux qui ont un nom, et leurs articles — ceux qui ont un nom,
// et les séparateurs —, dans l'ordre ; un nom déjà pris dans la barre écarte celui qui le reprend. Puis le bord vers lequel
// elle est tournée, et la commande de texte qui reçoit le nom de l'article choisi.
void readMenus(const std::vector<Var>& vars, Item& it)
{
    std::set<std::string> taken;
    const auto named = [&](const JsonValue& said, MenuLine& line) {
        if (said.kind != JsonKind::Object) return false;
        line.id = textOf(said, "id");
        if (line.id.empty() || !taken.insert(line.id).second) return false;
        line.title = orElse(textOf(said, "title"), line.id);
        line.to = textOf(said, "to");
        line.dimmed = flagOf(said, "dimmed", false);
        return true;
    };
    if (const JsonValue* menus = member(it.props, "menus"); menus && menus->kind == JsonKind::Array) {
        for (const JsonValue& mj : menus->items) {
            MenuLine menu;
            if (!named(mj, menu)) continue;
            if (const JsonValue* lines = member(mj, "items"); lines && lines->kind == JsonKind::Array) {
                for (const JsonValue& lj : lines->items) {
                    MenuLine line;
                    if ((lj.kind == JsonKind::Object && flagOf(lj, "sep", false)) || named(lj, line)) menu.lines.push_back(line);
                }
            }
            it.menus.push_back(menu);
        }
    }
    const std::string dock = textOf(it.props, "dock");
    it.side = dock == "bottom" ? 1 : dock == "left" ? 2 : dock == "right" ? 3 : 0;
    const Var* picked = variableOf(vars, textOf(it.props, "var"));
    if (picked && picked->type == "string" && picked->control) it.pickVar = picked;
}

// Un élément, d'après ce que le modèle en dit — ou ce qu'il en dit sous les réglages que le diagramme lui a écrits
// (redress, plus bas) : sa sorte, sa variable, sa forme, sa place. Faux s'il n'a pas de nom. Reste à faire une fois
// l'élément à sa place dans la liste, où son adresse ne change plus : settle.
bool itemOf(const Vue& vue, const JsonValue& ij, Item& it)
{
    it.id = textOf(ij, "id");
    it.kind = textOf(ij, "kind");
    if (it.id.empty()) return false;
    // Sa variable ; une variable que la fenêtre ne sait pas montrer (une référence, un objet) le laisse lié à rien.
    const Var* named = variableOf(vue.vars, textOf(ij, "var"));
    if (named && !onPanel(vue.types, named->type)) named = nullptr;
    // Une forme que cette fenêtre ne connaît pas dit parfois laquelle la remplace le mieux (« fallback » : une bascule se
    // rabat sur un interrupteur) : l'outil l'écrit d'après la table des éléments (src/view.cpp, viewJson).
    const std::string standIn = !isFormKind(it.kind) && isFormKind(textOf(ij, "fallback")) ? textOf(ij, "fallback") : std::string();
    // Un décor ; ou un élément d'une sorte que cette fenêtre ne connaît pas, lié à rien, et que rien ne remplace : sa
    // place (drawDecor). Lié à une variable, il est une forme : celle qui le remplace, sinon celle d'office de son type
    // (styleOf, plus bas).
    it.decor = isDecorKind(it.kind) || (!isFormKind(it.kind) && !named && standIn.empty());
    it.props = ij;
    it.x = static_cast<float>(numberOf(ij, "x", 0));
    it.y = static_cast<float>(numberOf(ij, "y", 0));
    it.w = static_cast<float>((std::max)(0.0, numberOf(ij, "w", 0)));
    it.h = static_cast<float>((std::max)(0.0, numberOf(ij, "h", 0)));
    if (!isPopup(it)) it.screen = textOf(ij, "screen");   // une fenêtre se voit quel que soit l'écran de la principale
    it.tab = tabRank(ij);
    if (it.kind == "tabs") readPages(vue.vars, it);
    if (it.kind == "menu") readMenus(vue.vars, it);
    it.style = it.kind;
    if (!it.decor) {
        it.v = named;
        if (it.v) {
            // Sa forme, si elle convient à sa variable ; pour une forme que cette fenêtre ne connaît pas, celle qui la
            // remplace ; sinon, celle d'office.
            it.style = styleOf(vue.types, it.v->type, it.v->control, isFormKind(it.kind) ? it.kind : standIn);
        } else {
            // Lié à rien : de quoi le dessiner, à la façon de sa forme — ou de celle qui la remplace.
            it.loose = true;
            if (!standIn.empty()) it.style = standIn;
            bool control = false;
            sampleOf(it.style, it.own.type, control);
            const std::string role = textOf(ij, "role");
            it.own.control = role.empty() ? control : role == "control";
            it.own.name = textOf(ij, "label", formName(it.style, it.own.control));
        }
    }
    return true;
}

// Un élément lié à rien se montre par sa propre variable ; et chacun a sa taille d'office.
void settle(const Types& types, Item& it)
{
    if (!it.decor && it.loose) it.v = &it.own;
    defaultSize(types, it);
}

bool readVue(const std::string& json, Vue& vue, std::string& why)
{
    JsonValue doc;
    try {
        doc = flrt::JsonReader(json).document();
    } catch (const flrt::JsonFault& fault) {
        why = "sa description ne se lit pas (" + fault.what + ")";
        return false;
    }
    if (doc.kind != JsonKind::Object) {
        why = "sa description n'est pas un objet";
        return false;
    }
    vue.title = textOf(doc, "title");
    vue.w = static_cast<float>((std::max)(1.0, numberOf(doc, "w", 820)));
    vue.h = static_cast<float>((std::max)(1.0, numberOf(doc, "h", 500)));
    vue.scale = textOf(doc, "fit", "scale") != "fixed";
    vue.closeAtEnd = textOf(doc, "end") == "close";
    vue.stop = textOf(doc, "stop");
    const std::string start = textOf(doc, "start");
    vue.start = start == "maximized" ? 1 : start == "fullscreen" ? 2 : 0;
    vue.theme = textOf(doc, "theme");
    vue.screenVar = textOf(doc, "screen");
    vue.icon = textOf(doc, "icon");
    vue.closable = flagOf(doc, "closable", true);
    vue.resizable = flagOf(doc, "resizable", true);
    vue.movable = flagOf(doc, "movable", true);
    vue.top = flagOf(doc, "top", false);

    if (const JsonValue* types = member(doc, "types"); types && types->kind == JsonKind::Array) {
        for (const JsonValue& tj : types->items) {
            if (tj.kind != JsonKind::Object) continue;
            TypeDef t;
            t.name = textOf(tj, "name");
            t.kind = textOf(tj, "kind");
            if (const JsonValue* values = member(tj, "values"); values && values->kind == JsonKind::Array) {
                for (const JsonValue& vj : values->items) {
                    if (vj.kind != JsonKind::Object) continue;
                    TypeValue value;
                    value.id = textOf(vj, "id");
                    value.name = textOf(vj, "name");
                    value.value = numberOf(vj, "value", 0);
                    t.values.push_back(value);
                }
            }
            if (const JsonValue* fields = member(tj, "fields"); fields && fields->kind == JsonKind::Array) {
                for (const JsonValue& fj : fields->items) {
                    if (fj.kind != JsonKind::Object) continue;
                    TypeField field;
                    field.id = textOf(fj, "id");
                    field.name = textOf(fj, "name");
                    field.type = textOf(fj, "type");
                    if (const JsonValue* initial = member(fj, "default"); initial && initial->kind != JsonKind::Null) {
                        field.initial = *initial;
                        field.hasInitial = true;
                    }
                    t.fields.push_back(field);
                }
            }
            if (!t.name.empty()) vue.types.push_back(t);
        }
    }
    if (const JsonValue* variables = member(doc, "variables"); variables && variables->kind == JsonKind::Array) {
        for (const JsonValue& vj : variables->items) {
            if (vj.kind != JsonKind::Object) continue;
            Var v;
            v.id = textOf(vj, "id");
            v.name = textOf(vj, "name");
            v.type = textOf(vj, "type");
            v.base = textOf(vj, "base");
            v.control = textOf(vj, "role") == "control";
            v.global = textOf(vj, "scope") == "global";
            if (const JsonValue* initial = member(vj, "default"); initial && initial->kind != JsonKind::Null) {
                v.initial = *initial;
                v.hasInitial = true;
            }
            v.path = textOf(vj, "path");
            if (const JsonValue* files = member(vj, "files"); files && files->kind == JsonKind::Array)
                for (const JsonValue& sort : files->items)
                    if (sort.kind == JsonKind::String) v.files += (v.files.empty() ? "" : "|") + sort.text;
            if (!v.id.empty()) vue.vars.push_back(v);
        }
    }
    if (const JsonValue* screens = member(doc, "screens"); screens && screens->kind == JsonKind::Array) {
        for (const JsonValue& sj : screens->items) {
            if (sj.kind != JsonKind::Object) continue;
            Screen screen;
            screen.id = textOf(sj, "id");
            screen.title = textOf(sj, "title", screen.id);
            if (!screen.id.empty()) vue.screens.push_back(screen);
        }
    }
    const JsonValue* items = member(doc, "items");
    if (!items || items->kind != JsonKind::Array) {
        why = "la vue n'est pas dessinée";   // une page écrite à la main : l'outil la refuse avant (src/view.cpp)
        return false;
    }
    vue.items.reserve(items->items.size());
    for (const JsonValue& ij : items->items) {
        if (ij.kind != JsonKind::Object) continue;
        Item it;
        if (itemOf(vue, ij, it)) vue.items.push_back(std::move(it));
    }
    // L'adresse d'un élément ne change plus, la liste est faite.
    for (Item& it : vue.items) settle(vue.types, it);
    readHolders(vue);
    readParents(vue);
    return true;
}

// --- Les réglages que le diagramme écrit (le nœud « Propriétés », format 47 des VI) -------------------------------------------
//
// Une propriété voyage comme une variable, parmi les valeurs du programme, sous le nom « <variable>.<réglage> » — elle
// vise tous les éléments qui montrent cette variable — ou « #<élément>.<réglage> » — l'élément de ce nom. Elle vaut le
// réglage, ou null quand le diagramme l'a retiré : l'élément reprend alors son réglage d'office. La fenêtre garde, par
// élément, ce que le diagramme a écrit, le pose par-dessus les réglages du modèle, et refait l'élément par le chemin de
// sa naissance — sa place et sa taille comprises. Ce qui se lit de ses réglages à chaque image (son libellé, ses bornes,
// sa couleur, son apparence) suit de lui-même. C'est ce que fait la page (web/js/sheet.js : propName, propValue,
// withProps ; web/js/vue.js).

// Ce que le nom d'une propriété désigne : « v2.max », le réglage « max » des éléments qui montrent la variable v2 ;
// « #e3.text », celui de l'élément nommé e3. Le dernier point sépare. Faux si ce n'en est pas un.
bool propName(const std::string& id, bool& element, std::string& target, std::string& key)
{
    const std::size_t dot = id.rfind('.');
    if (dot == std::string::npos || dot < 1 || dot + 1 >= id.size()) return false;
    element = id[0] == '#';
    if (element && dot < 2) return false;
    target = element ? id.substr(1, dot - 1) : id.substr(0, dot);
    key = id.substr(dot + 1);
    return true;
}

// Deux valeurs d'un réglage sont-elles la même ? Un réglage est un oui ou un non, un nombre, un texte — ou rien.
bool sameSetting(const JsonValue& a, const JsonValue& b)
{
    if (a.kind != b.kind) return false;
    if (a.kind == JsonKind::Bool) return a.boolean == b.boolean;
    if (a.kind == JsonKind::Number) return a.number == b.number;
    if (a.kind == JsonKind::String) return a.text == b.text;
    return true;
}

// Refait un élément d'après ce que le modèle en dit, sous ce que le diagramme lui a écrit. Son nom ne change pas : c'est
// par lui qu'on le retrouve, et ce qu'on y tient ou y saisit (les parties, par clé) reste le sien. Ce qui le contient, son
// onglet et ce qu'il contient non plus, ni la fenêtre dont en dépend une autre : le diagramme n'écrit ni « in », ni « page »,
// ni « parent ».
void redress(const Vue& vue, Item& it)
{
    JsonValue props = it.model;
    for (const auto& entry : it.written) {
        props.members.erase(std::remove_if(props.members.begin(), props.members.end(), [&](const flrt::JsonMember& m) { return m.name == entry.first; }), props.members.end());
        if (entry.second.kind == JsonKind::Null) continue;   // retiré : le réglage d'office
        flrt::JsonMember m;
        m.name = entry.first;
        m.value = entry.second;
        props.members.push_back(std::move(m));
    }
    Item fresh;
    if (!itemOf(vue, props, fresh)) return;   // un nom vidé : ne se peut, le nœud n'écrit que des réglages
    fresh.id = it.id;
    fresh.model = std::move(it.model);
    fresh.written = std::move(it.written);
    fresh.in = it.in;
    fresh.page = it.page;
    fresh.held = std::move(it.held);
    fresh.parent = it.parent;
    fresh.popup = it.popup;
    if (it.in >= 0) fresh.screen = it.screen;   // celui de son conteneur
    it = std::move(fresh);
    settle(vue.types, it);
}

// Le programme dit ce que vaut une propriété : les éléments qu'elle vise la gardent, et sont refaits. Ce qui n'est ni un
// oui ou un non, ni un nombre fini, ni un texte non vide retire le réglage — le texte vide est un réglage absent.
// Vrai si un élément a changé.
bool noteProp(Vue& vue, const std::string& id, const JsonValue& wire)
{
    bool element = false;
    std::string target;
    std::string key;
    if (!propName(id, element, target, key)) return false;
    JsonValue value;
    if (wire.kind == JsonKind::Bool || (wire.kind == JsonKind::Number && std::isfinite(wire.number)) || (wire.kind == JsonKind::String && !wire.text.empty())) value = wire;
    bool changed = false;
    for (Item& it : vue.items) {
        if (element ? it.id != target : it.decor || it.loose || !it.v || it.v->id != target) continue;
        const auto found = std::find_if(it.written.begin(), it.written.end(), [&](const std::pair<std::string, JsonValue>& entry) { return entry.first == key; });
        if (found != it.written.end() && sameSetting(found->second, value)) continue;
        if (it.written.empty()) it.model = it.props;
        if (found == it.written.end()) it.written.emplace_back(key, value);
        else found->second = value;
        redress(vue, it);
        changed = true;
    }
    return changed;
}

// Le diagramme a-t-il écrit ce réglage à cet élément — fût-ce pour le retirer ?
bool wrote(const Item& it, const char* key)
{
    for (const auto& entry : it.written)
        if (entry.first == key) return true;
    return false;
}

// ----------------------------------------------------------------------------------------------------------------------
// Les couleurs : les deux palettes de web/style.css
// ----------------------------------------------------------------------------------------------------------------------

constexpr ImU32 rgb(unsigned hex, unsigned alpha = 255)
{
    return (static_cast<ImU32>(alpha) << 24) | ((hex & 0xFFu) << 16) | (hex & 0xFF00u) | ((hex >> 16) & 0xFFu);
}

struct Palette {
    ImU32 ink, ink2, slate, slate2, paper, panel, panel2, line, line2, hi, err, surface, pop, onInk, onColor, ledOff, ledAmber, invalid, errText, selection;
    ImU32 plotBg, plotGrid, plotZero, backdrop, edge, hover;
    ImU32 info, ok, warn, ask;   // la nature d'une popup ; une erreur a celle de « err »
    ImU32 tF64, tI32, tBool, tString, tC64, tMat, tImage, tSound, tDict, tCluster, tEnum, tOther;
    ImU32 curves[8];   // les courbes d'un graphe, dans cet ordre, jamais recyclées (plot.js, COLORS)
    bool dark;
};

const Palette kLight = {
    rgb(0x18222e), rgb(0x33404f), rgb(0x566373), rgb(0x8a94a0), rgb(0xfcfdfe), rgb(0xeef1f4), rgb(0xe2e7ec), rgb(0xc6cdd6), rgb(0xdbe0e6), rgb(0xffd23f), rgb(0xcf2b2b),
    rgb(0xffffff), rgb(0xffffff), rgb(0xffffff), rgb(0xffffff), rgb(0xe4e9ee), rgb(0xe0a010), rgb(0xfff3f3), rgb(0x9c1f1f), rgb(0x2160c4, 61),
    rgb(0xffffff), rgb(0xe6eaee), rgb(0xaab3bd), rgb(0x18222e, 89), rgb(0x8a94a3), rgb(0xe2e7ec),
    rgb(0x2160c4), rgb(0x1b7f38), rgb(0xb4690e), rgb(0x6a4cc2),
    rgb(0xe07a10), rgb(0x2160c4), rgb(0x2b9a48), rgb(0xc83a96), rgb(0x6a4cc2), rgb(0xa4470d), rgb(0x1f7f9e), rgb(0xb25050), rgb(0x8b5e3c), rgb(0x8f4a63), rgb(0x96780a), rgb(0x8a94a0),
    {rgb(0x257de0), rgb(0xf47230), rgb(0x00b894), rgb(0xf2a600), rgb(0xee7fac), rgb(0x008a17), rgb(0x6a4ce2), rgb(0xec4647)},
    false,
};

const Palette kDark = {
    rgb(0xe6eaef), rgb(0xcbd2d9), rgb(0xa2acb7), rgb(0x77818d), rgb(0x151a20), rgb(0x1c2229), rgb(0x252c34), rgb(0x424b56), rgb(0x313941), rgb(0xffd23f), rgb(0xfe6b68),
    rgb(0x2c343d), rgb(0x1f262d), rgb(0x101419), rgb(0x101419), rgb(0x3b434d), rgb(0xf0b429), rgb(0x472021), rgb(0xfe6b68), rgb(0x6ea5fd, 87),
    rgb(0x11151b), rgb(0x2b3138), rgb(0x5b646f), rgb(0x000000, 140), rgb(0x6b7681), rgb(0x38424d),
    rgb(0x6ea5fd), rgb(0x4fce74), rgb(0xeea244), rgb(0xb89eff),
    rgb(0xfe912f), rgb(0x6ea5fd), rgb(0x41ca63), rgb(0xff6dc7), rgb(0xa692ff), rgb(0xf77f40), rgb(0x45b7df), rgb(0xfa7d7b), rgb(0xd2986c), rgb(0xdf85a4), rgb(0xcca627), rgb(0xa5b1c0),
    {rgb(0x338ced), rgb(0xe76624), rgb(0x00a888), rgb(0xd28e05), rgb(0xe24d8b), rgb(0x0aac23), rgb(0x9887ef), rgb(0xeb6263)},
    true,
};

// La couleur d'un type : celle de son fil sur le diagramme (types.js, typeClass).
ImU32 typeColor(const Palette& c, const Types& types, const std::string& type)
{
    const std::string base = splitType(type).base;
    if (base == "mat") return c.tMat;
    if (base == "image") return c.tImage;
    if (base == "sound") return c.tSound;
    if (base == "dict") return c.tDict;
    if (const TypeDef* named = typeNamed(types, base)) return named->kind == "enum" ? c.tEnum : c.tCluster;
    if (isFloatBase(base)) return c.tF64;
    if (isIntBase(base)) return c.tI32;
    if (base == "bool") return c.tBool;
    if (base == "string") return c.tString;
    if (base == "c64") return c.tC64;
    return c.tOther;
}

// La couleur de la k-ième courbe : grise au-delà de la huitième.
ImU32 curveColor(const Palette& c, std::size_t k)
{
    return k < 8 ? c.curves[k] : rgb(0x8a94a0);
}

// color-mix(in srgb, a part%, b)
ImU32 mix(ImU32 a, ImU32 b, float part)
{
    const auto channel = [&](int shift) {
        const float x = static_cast<float>((a >> shift) & 0xFFu) * part + static_cast<float>((b >> shift) & 0xFFu) * (1.0f - part);
        return static_cast<ImU32>(x + 0.5f) << shift;
    };
    return channel(0) | channel(8) | channel(16) | 0xFF000000u;
}

// « #rgb » ou « #rrggbb » : la couleur qu'un texte se donne ; faux sinon.
bool cssColor(const std::string& text, ImU32& out)
{
    if (text.size() != 4 && text.size() != 7) return false;
    if (text[0] != '#') return false;
    unsigned value = 0;
    for (std::size_t k = 1; k < text.size(); ++k) {
        const char ch = text[k];
        const int digit = ch >= '0' && ch <= '9' ? ch - '0' : ch >= 'a' && ch <= 'f' ? ch - 'a' + 10 : ch >= 'A' && ch <= 'F' ? ch - 'A' + 10 : -1;
        if (digit < 0) return false;
        value = value * 16 + static_cast<unsigned>(digit);
        if (text.size() == 4) value = value * 16 + static_cast<unsigned>(digit);
    }
    out = rgb(value);
    return true;
}

// La couleur qu'un élément se donne (« color »), comme la lit la page (colorOf, web/js/scale.js) : un des quatre noms que
// chaque thème teint à sa façon — les couleurs des voyants —, ou un code écrit, le même dans les deux thèmes ; faux pour
// le reste, et « out » garde ce qu'il valait.
bool saidColor(const Palette& c, const std::string& said, ImU32& out)
{
    if (said == "green") out = c.tBool;
    else if (said == "red") out = c.err;
    else if (said == "amber") out = c.ledAmber;
    else if (said == "blue") out = c.tI32;
    else return cssColor(said, out);
    return true;
}

// ----------------------------------------------------------------------------------------------------------------------
// Les polices : celles du système, lues dans leurs fichiers
// ----------------------------------------------------------------------------------------------------------------------

struct Face {
    ImFont* font = nullptr;
    std::string path;     // son fichier ; aucun pour la police incluse d'ImGui
    // Ses lignes, pour un corps de 1, comme une page les fait (faceMetrics) : leur hauteur — l'ascendante et la descendante ;
    // Dear ImGui compte en hauteur, une page en corps —, la part de l'ascendante — où tombe la ligne de base —, et l'interligne
    // que la police demande en plus (line-height: normal).
    float ratio = 1.2f;
    float rise = 0.8f;
    float gap = 0;
    // Les mêmes, comme Dear ImGui les lit : toujours dans la table « hhea » de son fichier. Quand ce ne sont pas celles de la
    // page, la police se charge à une autre échelle, et ses lettres descendent d'autant (shaped) : shift, en centièmes de sa hauteur.
    float fit = 1.2f;
    float fitRise = 0.8f;
    float shift = 0;
    int index = 0;        // sa place dans son fichier, quand c'est une collection (.ttc)
    // Ce qu'on lui a demandé (faceOf) : sa famille — 0, la police de la fenêtre ; 1, sa police à chasse fixe ; au-delà,
    // celle qu'un élément se règle —, sa graisse, sa pente. Quand le poste n'a pas la pente ou la graisse demandée, la face
    // la plus proche en tient lieu : penchée (slant), épaissie (thick), comme une page le fait.
    int family = 0;
    int weight = 400;
    bool italic = false;
    float slant = 0;
    float thick = 0;
};

void faceMetrics(const std::string& path, int index, Face& face);
ImFontConfig shaped(const Face& of, float line, float rise);
ImFont* addFont(const std::string& path, int index, ImFontConfig config);
void addUndrawn(const Face& into);
void complete(const Face& face, const std::vector<std::string>& others);

bool readable(const std::string& path)
{
    std::FILE* f = std::fopen(path.c_str(), "rb");
    if (f) std::fclose(f);
    return f != nullptr;
}

// La première police de la liste qui se trouve sur le poste, dans out ; faux, et out intact, si aucune n'y est.
// extras : des polices dont les caractères s'ajoutent aux siens (des symboles qu'elle n'a pas), si elles s'y trouvent.
bool faceFrom(const std::vector<std::string>& paths, const std::vector<std::string>& extras, Face& out)
{
    for (const std::string& path : paths) {
        if (!readable(path)) continue;
        Face face;
        face.path = path;
        faceMetrics(path, 0, face);
        const ImFontConfig config = shaped(face, face.ratio, face.rise);
        face.shift = config.GlyphOffset.y;
        face.font = addFont(path, 0, config);
        if (!face.font) continue;
        complete(face, extras);
        out = face;
        return true;
    }
    return false;
}

// La police que dit cette variable d'environnement, sinon la première de la liste que le poste a, sinon celle d'ImGui.
// « aucune », dans la variable : celle d'ImGui, sans chercher.
Face loadFace(const char* forced, const std::vector<std::string>& candidates, const std::vector<std::string>& extras)
{
    Face face;
    std::vector<std::string> paths;
    const char* wanted = std::getenv(forced);
    const bool none = wanted && std::string(wanted) == "aucune";   // un essai veut la police incluse
    if (wanted && *wanted) paths.push_back(wanted);
    paths.insert(paths.end(), candidates.begin(), candidates.end());
    if (none) paths.clear();
    if (!faceFrom(paths, extras, face)) {
        face.font = ImGui::GetIO().Fonts->AddFontDefaultVector();
        addUndrawn(face);
    }
    return face;
}

// --- Les polices du poste, par leur nom : celle qu'un élément se règle (« font »), et les graisses, les pentes que les
// quatre polices de la fenêtre n'ont pas (« bold », « italic »). Les dossiers de polices ne sont lus que si une vue le
// demande, une fois, et seulement leurs en-têtes : SDL ouvre les fichiers, qui prend les chemins en UTF-8 sous Windows
// aussi — les polices d'un utilisateur sont dans son dossier, dont le nom peut porter un accent. -------------------------

// Une face du poste : une police dans un fichier, sous un des noms de sa famille.
struct FontFile {
    std::string family;   // en minuscules
    int weight = 400;     // de 1 à 1000 : 400 normale, 600 demi-grasse, 700 grasse
    int width = 5;        // de 1 à 9 : 5 normale
    bool italic = false;
    std::string path;     // en UTF-8
    int index = 0;        // sa place dans une collection (.ttc)
};

unsigned be16(const unsigned char* p) { return static_cast<unsigned>(p[0]) << 8 | p[1]; }
unsigned long be32(const unsigned char* p)
{
    return static_cast<unsigned long>(p[0]) << 24 | static_cast<unsigned long>(p[1]) << 16 | static_cast<unsigned long>(p[2]) << 8 | p[3];
}

bool readAt(SDL_IOStream* io, unsigned long at, unsigned char* out, std::size_t n)
{
    return SDL_SeekIO(io, static_cast<Sint64>(at), SDL_IO_SEEK_SET) >= 0 && SDL_ReadIO(io, out, n) == n;
}

// La liste des tables de la police qui commence à « start » (0, ou sa place dans une collection) : 16 octets par table.
bool sfntTables(SDL_IOStream* io, unsigned long start, std::vector<unsigned char>& tables)
{
    unsigned char head[12];
    if (!readAt(io, start, head, 12)) return false;
    const unsigned long kind = be32(head);
    if (kind != 0x00010000ul && kind != 0x4F54544Ful && kind != 0x74727565ul) return false;   // TrueType, « OTTO », « true »
    const unsigned count = be16(head + 4);
    if (count == 0 || count > 256) return false;
    tables.assign(16u * count, 0);
    return readAt(io, start + 12, tables.data(), tables.size());
}

// Où est cette table dans le fichier, et sa longueur ; faux si la police ne l'a pas.
bool sfntTable(const std::vector<unsigned char>& tables, const char* tag, unsigned long& at, unsigned long& length)
{
    for (std::size_t k = 0; k + 16 <= tables.size(); k += 16) {
        if (std::memcmp(&tables[k], tag, 4) != 0) continue;
        at = be32(&tables[k + 8]);
        length = be32(&tables[k + 12]);
        return true;
    }
    return false;
}

void appendUtf8(std::string& s, unsigned long cp)
{
    if (cp < 0x80) s += static_cast<char>(cp);
    else if (cp < 0x800) {
        s += static_cast<char>(0xC0 | (cp >> 6));
        s += static_cast<char>(0x80 | (cp & 0x3F));
    } else if (cp < 0x10000) {
        s += static_cast<char>(0xE0 | (cp >> 12));
        s += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        s += static_cast<char>(0x80 | (cp & 0x3F));
    } else {
        s += static_cast<char>(0xF0 | ((cp >> 18) & 0x07));
        s += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
        s += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        s += static_cast<char>(0x80 | (cp & 0x3F));
    }
}

// Les noms de famille d'une police (table « name »), en minuscules : son nom typographique (16) d'abord — « Segoe UI »,
// pour toutes ses graisses —, puis celui que Windows range par quatre styles (1) — « Segoe UI Semibold » ; dans toutes les
// langues où elle les dit.
std::vector<std::string> familyNames(SDL_IOStream* io, unsigned long at, unsigned long length)
{
    std::vector<std::string> typographic;
    std::vector<std::string> legacy;
    if (length < 6 || length > (1ul << 20)) return typographic;
    std::vector<unsigned char> t(length);
    if (!readAt(io, at, t.data(), t.size())) return typographic;
    const unsigned count = be16(&t[2]);
    const unsigned long strings = be16(&t[4]);
    for (unsigned k = 0; k < count; ++k) {
        const unsigned long rec = 6 + 12ul * k;
        if (rec + 12 > length) break;
        const unsigned platform = be16(&t[rec]);
        const unsigned encoding = be16(&t[rec + 2]);
        const unsigned id = be16(&t[rec + 6]);
        const unsigned long len = be16(&t[rec + 8]);
        const unsigned long off = strings + be16(&t[rec + 10]);
        if ((id != 1 && id != 16) || off + len > length) continue;
        std::string name;
        if (platform == 0 || (platform == 3 && (encoding == 0 || encoding == 1 || encoding == 10))) {
            // UTF-16, l'octet de poids fort d'abord.
            for (unsigned long i = 0; i + 1 < len; i += 2) {
                unsigned long cp = be16(&t[off + i]);
                if (cp >= 0xD800 && cp < 0xDC00 && i + 3 < len) {
                    const unsigned long low = be16(&t[off + i + 2]);
                    if (low >= 0xDC00 && low < 0xE000) {
                        cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00);
                        i += 2;
                    }
                }
                appendUtf8(name, cp);
            }
        } else if (platform == 1 && encoding == 0) {
            // Mac Roman : lu s'il ne sort pas de l'ASCII.
            bool plain = true;
            for (unsigned long i = 0; i < len; ++i) plain = plain && t[off + i] < 0x80;
            if (!plain) continue;
            name.assign(reinterpret_cast<const char*>(&t[off]), len);
        } else continue;
        name = lowered(trimmed(name));
        std::vector<std::string>& into = id == 16 ? typographic : legacy;
        if (!name.empty() && std::find(into.begin(), into.end(), name) == into.end()) into.push_back(name);
    }
    for (const std::string& name : legacy)
        if (std::find(typographic.begin(), typographic.end(), name) == typographic.end()) typographic.push_back(name);
    return typographic;
}

// Une face d'un fichier : les noms de sa famille, sa graisse, sa largeur, sa pente (tables « name », « OS/2 », « head »).
// Faux pour une police que Dear ImGui ne saurait pas dessiner : sans contours — des images, comme une police d'émojis —,
// ou sans la table qui dit où sont ses caractères.
bool faceInfo(SDL_IOStream* io, unsigned long start, std::vector<std::string>& families, int& weight, int& width, bool& italic)
{
    std::vector<unsigned char> tables;
    if (!sfntTables(io, start, tables)) return false;
    unsigned long at = 0;
    unsigned long length = 0;
    for (const char* needed : {"cmap", "hhea", "hmtx"})
        if (!sfntTable(tables, needed, at, length)) return false;
    const bool outlines = (sfntTable(tables, "glyf", at, length) && sfntTable(tables, "loca", at, length)) || sfntTable(tables, "CFF ", at, length);
    if (!outlines) return false;
    if (!sfntTable(tables, "name", at, length)) return false;
    families = familyNames(io, at, length);
    if (families.empty()) return false;
    weight = 400;
    width = 5;
    italic = false;
    bool bold = false;
    unsigned char head[54];
    if (!sfntTable(tables, "head", at, length) || length < 54 || !readAt(io, at, head, sizeof head)) return false;
    const unsigned macStyle = be16(head + 44);
    bold = (macStyle & 1u) != 0;
    italic = (macStyle & 2u) != 0;
    unsigned char os2[64];
    if (sfntTable(tables, "OS/2", at, length) && length >= 64 && readAt(io, at, os2, sizeof os2)) {
        const unsigned said = be16(os2 + 4);
        const unsigned wide = be16(os2 + 6);
        const unsigned selection = be16(os2 + 62);
        if (said >= 1 && said <= 9) weight = static_cast<int>(said) * 100;   // d'anciennes polices comptent de 1 à 9
        else if (said >= 10 && said <= 1000) weight = static_cast<int>(said);
        else if (bold) weight = 700;
        if (wide >= 1 && wide <= 9) width = static_cast<int>(wide);
        italic = italic || (selection & 0x201u) != 0;   // italique, ou oblique
    } else if (bold) weight = 700;
    return true;
}

// Les faces d'un fichier de police : une, ou celles de sa collection.
void fontsOf(const std::string& path, std::vector<FontFile>& out)
{
    SDL_IOStream* io = SDL_IOFromFile(path.c_str(), "rb");
    if (!io) return;
    std::vector<unsigned long> starts;
    unsigned char head[12];
    if (readAt(io, 0, head, sizeof head)) {
        if (std::memcmp(head, "ttcf", 4) == 0) {
            const unsigned long count = (std::min)(be32(head + 8), 64ul);
            for (unsigned long k = 0; k < count; ++k) {
                unsigned char at[4];
                if (!readAt(io, 12 + 4 * k, at, sizeof at)) break;
                starts.push_back(be32(at));
            }
        } else starts.push_back(0);
    }
    for (std::size_t k = 0; k < starts.size(); ++k) {
        std::vector<std::string> families;
        FontFile file;
        if (!faceInfo(io, starts[k], families, file.weight, file.width, file.italic)) continue;
        file.path = path;
        file.index = static_cast<int>(k);
        for (const std::string& family : families) {
            file.family = family;
            out.push_back(file);
        }
    }
    SDL_CloseIO(io);
}

SDL_EnumerationResult SDLCALL fontEntry(void* userdata, const char*, const char* name)
{
    static_cast<std::vector<std::string>*>(userdata)->emplace_back(name);
    return SDL_ENUM_CONTINUE;
}

// Les polices d'un dossier et de ses sous-dossiers, dans l'ordre de leurs noms : le même d'un disque à l'autre.
void fontsIn(const std::string& dir, int depth, std::vector<FontFile>& out)
{
    std::vector<std::string> names;
    if (!SDL_EnumerateDirectory(dir.c_str(), fontEntry, &names)) {
        SDL_ClearError();   // un dossier qui n'existe pas n'est pas une erreur de la fenêtre
        return;
    }
    std::sort(names.begin(), names.end());
#if defined(_WIN32)
    const char separator = '\\';
#else
    const char separator = '/';
#endif
    for (const std::string& name : names) {
        const std::string path = dir + separator + name;
        const std::size_t dot = name.find_last_of('.');
        const std::string kind = dot == std::string::npos ? std::string() : lowered(name.substr(dot + 1));
        if (kind == "ttf" || kind == "otf" || kind == "ttc" || kind == "otc") {
            fontsOf(path, out);
        } else if (depth < 5) {
            SDL_PathInfo info;
            if (SDL_GetPathInfo(path.c_str(), &info) && info.type == SDL_PATHTYPE_DIRECTORY) fontsIn(path, depth + 1, out);
        }
    }
}

// Les dossiers de polices du poste. FILAIRE_BUREAU_POLICES : un dossier de plus, lu d'abord — pour les essais.
std::vector<std::string> fontFolders()
{
    std::vector<std::string> dirs;
    SDL_Environment* env = SDL_GetEnvironment();
    const auto said = [&](const char* name) {
        const char* value = env ? SDL_GetEnvironmentVariable(env, name) : nullptr;
        return std::string(value ? value : "");
    };
    if (const std::string more = said("FILAIRE_BUREAU_POLICES"); !more.empty()) dirs.push_back(more);
#if defined(_WIN32)
    const std::string root = said("WINDIR");
    dirs.push_back((root.empty() ? std::string("C:\\Windows") : root) + "\\Fonts");
    if (const std::string local = said("LOCALAPPDATA"); !local.empty()) dirs.push_back(local + "\\Microsoft\\Windows\\Fonts");   // celles qu'un utilisateur installe pour lui
#else
    dirs.emplace_back("/usr/share/fonts");
    dirs.emplace_back("/usr/local/share/fonts");
    if (const std::string home = said("HOME"); !home.empty()) {
        dirs.push_back(home + "/.fonts");
        dirs.push_back(home + "/.local/share/fonts");
    }
#endif
    return dirs;
}

// Les fichiers d'une famille que Windows montre aux programmes sans qu'elle soit dans ses dossiers de polices : une application
// l'apporte avec elle, comme le Terminal de Windows 11 apporte Cascadia Mono. Une page s'en sert ; DirectWrite, qui les connaît
// toutes, dit où elles sont. Ailleurs que sous Windows, aucun.
#if defined(_WIN32)
template <class T>
struct Lent {   // ce que DirectWrite prête, et qu'il faut lui rendre
    T* it = nullptr;
    Lent() = default;
    Lent(const Lent&) = delete;
    Lent& operator=(const Lent&) = delete;
    ~Lent()
    {
        if (it) it->Release();
    }
};

constexpr DWORD kSystemOnly = 0x0800;   // LOAD_LIBRARY_SEARCH_SYSTEM32 : tous les en-têtes ne le nomment pas

// Le chemin du fichier d'une de ces polices ; vide si elle n'est pas dans un fichier du poste, ou si Windows l'imite d'une autre.
std::string suppliedPath(IDWriteFont& font)
{
    Lent<IDWriteFontFace> face;
    Lent<IDWriteFontFile> file;
    Lent<IDWriteFontFileLoader> loader;
    Lent<IDWriteLocalFontFileLoader> local;
    UINT32 count = 1;   // toutes ont un seul fichier, sauf d'anciennes que Dear ImGui ne lit pas
    const void* key = nullptr;
    UINT32 size = 0;
    UINT32 length = 0;
    if (font.GetSimulations() != DWRITE_FONT_SIMULATIONS_NONE || FAILED(font.CreateFontFace(&face.it)) || FAILED(face.it->GetFiles(&count, &file.it)) || !file.it) return {};
    if (FAILED(file.it->GetReferenceKey(&key, &size)) || FAILED(file.it->GetLoader(&loader.it))) return {};
    if (FAILED(loader.it->QueryInterface(__uuidof(IDWriteLocalFontFileLoader), reinterpret_cast<void**>(&local.it)))) return {};
    if (FAILED(local.it->GetFilePathLengthFromKey(key, size, &length))) return {};
    std::vector<wchar_t> wide(length + 1, L'\0');
    if (FAILED(local.it->GetFilePathFromKey(key, size, wide.data(), length + 1))) return {};
    std::vector<char> path(3 * wide.size(), '\0');   // un signe d'UTF-16 fait trois octets d'UTF-8 au plus
    return WideCharToMultiByte(CP_UTF8, 0, wide.data(), -1, path.data(), static_cast<int>(path.size()), nullptr, nullptr) ? std::string(path.data()) : std::string();
}

std::vector<std::string> suppliedFonts(const std::string& family)
{
    using Create = HRESULT(WINAPI*)(DWRITE_FACTORY_TYPE, REFIID, IUnknown**);
    static const Create create = [] {
        const HMODULE library = LoadLibraryExW(L"dwrite.dll", nullptr, kSystemOnly);
        return library ? reinterpret_cast<Create>(reinterpret_cast<void (*)()>(GetProcAddress(library, "DWriteCreateFactory"))) : nullptr;
    }();
    std::vector<std::string> paths;
    std::vector<wchar_t> name(family.size() + 1, L'\0');   // il n'a jamais plus de signes en UTF-16 qu'en UTF-8
    if (!create || !MultiByteToWideChar(CP_UTF8, 0, family.c_str(), -1, name.data(), static_cast<int>(name.size()))) return paths;
    Lent<IDWriteFactory> factory;
    Lent<IDWriteFontCollection> all;
    Lent<IDWriteFontFamily> fonts;
    UINT32 at = 0;
    BOOL there = FALSE;
    if (FAILED(create(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory), reinterpret_cast<IUnknown**>(&factory.it))) || FAILED(factory.it->GetSystemFontCollection(&all.it, FALSE))) return paths;
    if (FAILED(all.it->FindFamilyName(name.data(), &at, &there)) || !there || FAILED(all.it->GetFontFamily(at, &fonts.it))) return paths;
    for (UINT32 k = 0; k < fonts.it->GetFontCount(); ++k) {
        Lent<IDWriteFont> font;
        if (FAILED(fonts.it->GetFont(k, &font.it))) continue;
        const std::string path = suppliedPath(*font.it);
        if (!path.empty() && std::find(paths.begin(), paths.end(), path) == paths.end()) paths.push_back(path);
    }
    return paths;
}
#else
std::vector<std::string> suppliedFonts(const std::string&) { return {}; }
#endif

// Ce qu'il en coûte de prendre une graisse pour une autre, comme une page choisit (CSS, font-weight) : pour une graisse
// normale, celles qui la suivent jusqu'à 500, puis les plus légères, puis les plus grasses ; pour une légère, les plus
// légères d'abord ; pour une grasse, les plus grasses d'abord.
int weightCost(int wanted, int has)
{
    if (wanted >= 400 && wanted <= 500) {
        if (has >= wanted && has <= 500) return has - wanted;
        if (has < wanted) return 200 + wanted - has;
        return 1200 + has - 500;
    }
    if (wanted < 400) return has <= wanted ? wanted - has : 1000 + has - wanted;
    return has >= wanted ? has - wanted : 1000 + wanted - has;
}

// La face d'une famille qui va le mieux à cette graisse et à cette pente : la largeur normale d'abord, puis la pente, puis
// la graisse. Nul si le poste n'a pas la famille.
const FontFile* fontMatch(const std::vector<FontFile>& files, const std::string& family, int weight, bool italic)
{
    const FontFile* best = nullptr;
    long least = 0;
    for (const FontFile& file : files) {
        if (file.family != family) continue;
        const long cost = 100000L * std::abs(file.width - 5) + (file.italic != italic ? 10000L : 0L) + weightCost(weight, file.weight);
        if (!best || cost < least) {
            best = &file;
            least = cost;
        }
    }
    return best;
}

// Les polices qui tiennent lieu d'une autre : celles de mêmes mesures que les postes sans Windows ont à la place des
// siennes, et ce que valent les familles que CSS nomme sans guillemets — une page s'en sert de la même façon.
const char* const kFontStandIns[][2] = {
    {"times new roman", "liberation serif"}, {"times new roman", "tinos"},
    {"arial", "liberation sans"}, {"arial", "arimo"},
    {"courier new", "liberation mono"}, {"courier new", "cousine"},
    {"georgia", "gelasio"}, {"calibri", "carlito"}, {"cambria", "caladea"},
    {"serif", "times new roman"}, {"serif", "liberation serif"}, {"serif", "dejavu serif"},
    {"sans-serif", "arial"}, {"sans-serif", "liberation sans"}, {"sans-serif", "dejavu sans"},
    {"monospace", "consolas"}, {"monospace", "courier new"}, {"monospace", "dejavu sans mono"}, {"monospace", "liberation mono"},
    {"cursive", "comic sans ms"}, {"fantasy", "impact"},
};

// Ce qu'une page ne montre pas, même dans une police qui le dessine : la liste d'Unicode (Default_Ignorable_Code_Point, sans
// U+FFA0, que Chromium montre) — une césure facultative, un joint, une marque de sens, le sélecteur qui suit le triangle de
// « ⚠️ » — et la teinte d'un émoji. Par intervalles, comme Dear ImGui les veut.
constexpr ImWchar kHidden[] = {0x00AD, 0x00AD, 0x034F, 0x034F, 0x061C, 0x061C, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180F,
                               0x200B, 0x200F, 0x202A, 0x202E, 0x2060, 0x206F, 0x3164, 0x3164, 0xFE00, 0xFE0F, 0xFEFF, 0xFEFF,
                               0xFFF0, 0xFFF8, 0x1BCA0, 0x1BCA3, 0x1D173, 0x1D17A, 0x1F3FB, 0x1F3FF, 0xE0000, 0xE0FFF, 0};

// La largeur d'une espace que la police n'a pas, comme une page la calcule : une part du corps, ou de l'avance d'un autre signe
// de cette police (of).
struct FontSpace {
    ImWchar c;
    float part;
    ImWchar of;
};
constexpr FontSpace kFontSpaces[] = {{0x2000, 1.0f / 2, 0}, {0x2001, 1, 0}, {0x2002, 1.0f / 2, 0}, {0x2003, 1, 0}, {0x2004, 1.0f / 3, 0}, {0x2005, 1.0f / 4, 0},
                                     {0x2006, 1.0f / 6, 0}, {0x2007, 1, '0'}, {0x2008, 1, '.'}, {0x2009, 1.0f / 5, 0}, {0x200A, 1.0f / 16, 0}, {0x2028, 1, ' '},
                                     {0x2029, 1, ' '}, {0x202F, 1.0f / 2, ' '}, {0x205F, 4.0f / 18, 0}, {0x3000, 1, 0}};

const FontSpace* undrawn(ImWchar c)
{
    static constexpr FontSpace hidden{0, 0, 0};
    for (const ImWchar* range = kHidden; *range != 0; range += 2)
        if (c >= range[0] && c <= range[1]) return &hidden;
    for (const FontSpace& space : kFontSpaces)
        if (space.c == c) return &space;
    return nullptr;
}

int undrawnIndex(ImFontAtlas*, ImFontConfig*, ImWchar c)
{
    return undrawn(c) ? static_cast<int>(c) : 0;
}

bool undrawnGlyph(ImFontAtlas*, ImFontConfig* source, ImFontBaked* baked, void*, int index, ImFontGlyph* glyph, float* advance)
{
    const FontSpace* as = undrawn(static_cast<ImWchar>(index));
    if (!as) return false;
    const float width = as->part * (as->of != 0 ? baked->GetCharAdvance(as->of) : baked->Size * source->ExtraSizeScale);
    if (advance) *advance = width;
    if (glyph) {
        glyph->AdvanceX = width;
        glyph->Visible = 0;
    }
    return true;
}

// Complète une police par ce qui ne se dessine pas : aucun fichier, une source de Dear ImGui qui n'a que ces caractères-là. Elle
// passe avant les autres polices : une page ne va pas chercher ailleurs une espace que la sienne n'a pas, elle en calcule la
// largeur ; et Dear ImGui mettrait « � » à la place d'un caractère invisible qu'aucune n'a.
void addUndrawn(const Face& into)
{
    static const ImFontLoader loader = [] {
        ImFontLoader l;
        l.Name = "filaire_blancs";
        l.FontSrcGetGlyphIndexFromCodepoint = undrawnIndex;
        l.FontBakedLoadGlyph = undrawnGlyph;
        return l;
    }();
    ImFontConfig config;
    config.MergeMode = true;
    config.DstFont = into.font;
    config.FontLoader = &loader;
    config.ExtraSizeScale = 1 / into.ratio;
    ImGui::GetIO().Fonts->AddFont(&config);
}

// Ajoute à l'atlas la police de ce fichier, lue en entier ; index : sa place dans une collection. Nul si le fichier ne se
// lit pas, ou n'est pas une police que Dear ImGui sait lire — une police de symboles, par exemple : il le dirait par une
// erreur, qui arrêterait le programme ; elle est tue le temps de l'essayer.
// Un même fichier sert souvent plusieurs fois — la police de la fenêtre et ses symboles complètent toutes les autres
// (complete), une police se recharge pour des lignes plus hautes (tallFace) — : il est lu une fois, et gardé, car l'atlas y
// prend ses lettres à mesure qu'on les écrit.
ImFont* addFont(const std::string& path, int index, ImFontConfig config)
{
    static std::map<std::string, std::vector<unsigned char>> files;
    const auto found = files.try_emplace(path);
    std::vector<unsigned char>& own = found.first->second;
    if (found.second) {
        std::size_t size = 0;
        void* data = SDL_LoadFile(path.c_str(), &size);
        if (!data) SDL_ClearError();
        else if (size > 100 && size < (std::size_t{1} << 30)) own.assign(static_cast<const unsigned char*>(data), static_cast<const unsigned char*>(data) + size);
        SDL_free(data);
    }
    if (own.empty()) return nullptr;
    config.FontDataOwnedByAtlas = false;
    config.FontNo = static_cast<ImU32>(index);
    config.GlyphExcludeRanges = kHidden;
    config.Flags |= ImFontFlags_NoLoadError;
    ImGuiIO& io = ImGui::GetIO();
    const bool asserted = io.ConfigErrorRecoveryEnableAssert;
    const bool logged = io.ConfigErrorRecoveryEnableDebugLog;
    const bool shown = io.ConfigErrorRecoveryEnableTooltip;
    io.ConfigErrorRecoveryEnableAssert = io.ConfigErrorRecoveryEnableDebugLog = io.ConfigErrorRecoveryEnableTooltip = false;
    ImFont* font = io.Fonts->AddFontFromMemoryTTF(own.data(), static_cast<int>(own.size()), 0.0f, &config);
    io.ConfigErrorRecoveryEnableAssert = asserted;
    io.ConfigErrorRecoveryEnableDebugLog = logged;
    io.ConfigErrorRecoveryEnableTooltip = shown;
    return font;
}

// Windows ne donne pas à une page les mêmes mesures d'une police que les autres systèmes (faceMetrics). FILAIRE_BUREAU_MESURES,
// pour les essais : « windows », ou « hhea ».
bool windowsMetrics()
{
    if (const char* said = std::getenv("FILAIRE_BUREAU_MESURES"); said && *said) return std::string(said) == "windows";
#if defined(_WIN32)
    return true;
#else
    return false;
#endif
}

// Les mesures d'une police d'un fichier, pour un corps de 1. Dear ImGui la règle sur l'ascendante et la descendante de sa table
// « hhea » (fit, fitRise). Une page prend celles que le système lui donne (ratio, rise, gap) : les mêmes, sauf sous Windows, qui
// lit dans la table « OS/2 » la place que ses lettres peuvent prendre (usWinAscent, usWinDescent) et retire de l'interligne ce
// que cette place a de plus ; et, partout, celles que la police nomme quand elle le demande (sTypoAscender, sTypoDescender :
// fsSelection, bit 7). Segoe UI a les mêmes des deux côtés ; Consolas, Calibri ou Cambria, non : une ligne de Consolas fait 1,17
// fois son corps sous Windows, et 1 d'après « hhea ».
void faceMetrics(const std::string& path, int index, Face& face)
{
    SDL_IOStream* io = SDL_IOFromFile(path.c_str(), "rb");
    if (!io) return;
    const auto signedAt = [](const unsigned char* p) { return static_cast<float>(static_cast<std::int16_t>(be16(p))); };
    unsigned long start = 0;
    unsigned char head[12];
    unsigned char at4[4];
    if (readAt(io, 0, head, sizeof head) && std::memcmp(head, "ttcf", 4) == 0 && readAt(io, 12 + 4ul * static_cast<unsigned long>(index), at4, sizeof at4)) start = be32(at4);
    std::vector<unsigned char> tables;
    unsigned long at = 0;
    unsigned long length = 0;
    unsigned char a[10];
    unsigned char b[20];
    if (sfntTables(io, start, tables) && sfntTable(tables, "hhea", at, length) && readAt(io, at, a, sizeof a) && sfntTable(tables, "head", at, length) && readAt(io, at, b, sizeof b)) {
        const float em = static_cast<float>(be16(b + 18));
        const float ascent = signedAt(a + 4);
        const float descent = -signedAt(a + 6);
        if (em > 0 && ascent > 0 && ascent + descent > 0) {
            float up = ascent;
            float down = descent;
            float more = signedAt(a + 8);
            unsigned char o[78];
            if (sfntTable(tables, "OS/2", at, length) && length >= sizeof o && readAt(io, at, o, sizeof o)) {
                const float winUp = static_cast<float>(be16(o + 74));
                const float winDown = std::fabs(signedAt(o + 76));   // des polices l'écrivent négative
                if ((be16(o + 62) & 0x80u) != 0 && signedAt(o + 68) - signedAt(o + 70) > 0) {
                    up = signedAt(o + 68);
                    down = -signedAt(o + 70);
                    more = signedAt(o + 72);
                } else if (windowsMetrics() && winUp + winDown > 0) {
                    more = ascent + descent + more - winUp - winDown;
                    up = winUp;
                    down = winDown;
                }
            }
            face.fit = (ascent + descent) / em;
            face.fitRise = ascent / (ascent + descent);
            face.ratio = (up + down) / em;
            face.rise = up / (up + down);
            face.gap = (std::max)(0.0f, more / em);
        }
    }
    SDL_CloseIO(io);
}

// De quoi charger une police pour que ses lignes aient cette hauteur (line, pour un corps de 1), leur ligne de base à cette part
// de leur haut (rise). Dear ImGui donne à une police la hauteur de ses propres mesures, et pose ses lettres sur son ascendante :
// à une autre hauteur, elles gardent leur corps (ExtraSizeScale) et se décalent (GlyphOffset, dit pour une hauteur de cent
// pixels, et qui suit les autres). Dear ImGui arrondit cette ascendante par excès : d'un demi-pixel en moyenne, qu'on lui reprend
// à la hauteur d'une ligne de 13 px. Rien à changer, comme pour Segoe UI : la police se charge telle qu'elle est.
ImFontConfig shaped(const Face& of, float line, float rise)
{
    ImFontConfig config;
    if (std::fabs(line - of.fit) < 1e-4f && std::fabs(rise - of.fitRise) < 1e-4f) return config;
    config.ExtraSizeScale = of.fit / line;
    config.SizePixels = 100;
    config.GlyphOffset.y = 100 * (rise - of.fitRise) - 0.5f * 100 / (13 * line);
    return config;
}

// De quoi compléter une police qu'on vient de charger par une autre, qui a les caractères qu'elle n'a pas : au même corps, sur
// la même ligne de base, comme dans une page. Son décalage est dit pour la même taille que le sien : Dear ImGui arrête le
// programme quand cette taille manque.
ImFontConfig completing(const std::string& path, const Face& into)
{
    static std::map<std::string, Face> measured;   // les mêmes fichiers complètent toutes les polices
    const auto found = measured.try_emplace(path);
    const Face& other = found.first->second;
    if (found.second) faceMetrics(path, 0, found.first->second);
    ImFontConfig merged;
    merged.MergeMode = true;
    merged.DstFont = into.font;
    merged.ExtraSizeScale = other.fit / into.ratio;
    merged.SizePixels = into.font->Sources[0]->SizePixels;
    merged.GlyphOffset.y = into.shift;
    return merged;
}

// Complète une police qu'on vient de charger : un caractère qu'elle n'a pas se prend dans la première de celles-ci qui l'a.
void complete(const Face& face, const std::vector<std::string>& others)
{
    addUndrawn(face);
    for (const std::string& path : others)
        if (!path.empty() && path != face.path) addFont(path, 0, completing(path, face));
}

// Où Dear ImGui pose la ligne de base d'une police de cette hauteur, en pixels sous le haut de sa ligne.
float footing(const Face& f, float size)
{
    return f.font->GetFontBaked(size)->Ascent + std::floor(f.shift * (size / 100) + 0.5f);
}

constexpr float kSlant = 0.2f;     // une police penchée faute d'italique : ce que ses lettres avancent par pixel de hauteur
constexpr float kThick = 0.045f;   // une police épaissie faute de gras : l'écart de sa seconde écriture, pour un corps de 1

// Les polices que la fenêtre a chargées et celles qu'elle connaît : une face par famille, graisse et pente demandées.
// Deux familles sont celles de la fenêtre — 0, sa police ; 1, sa police à chasse fixe — ; les suivantes sont celles que des
// éléments se règlent (familySaid). Chaque vraie fenêtre a les siennes : ses lettres sont chez sa carte graphique, et le rang
// d'une famille n'y vaut que pour elle. Le fil de la fenêtre seul s'en sert.
struct FontBook {
    std::vector<FontFile> files;                      // les polices du poste, lues la première fois qu'il en faut une
    std::set<std::string> asked;                      // les familles demandées à Windows, faute d'être dans ses dossiers (suppliedFonts)
    bool listed = false;
    bool named = false;                               // les deux familles de la fenêtre ont leurs noms
    std::vector<std::vector<std::string>> families;   // par rang : les noms cherchés, dans l'ordre
    std::map<std::string, int> ranks;                 // « georgia,times new roman,times,serif » : son rang
    std::map<long, Face> faces;
    std::map<std::pair<const ImFont*, int>, Face> talls;   // une face, dans des lignes de cette hauteur, en millièmes de son corps
    // Les fichiers où se prennent les caractères qu'une police n'a pas : la police de la fenêtre, puis ses symboles ; pour sa
    // police à chasse fixe, une autre du même genre d'abord.
    std::vector<std::string> more;
    std::vector<std::string> fixedMore;

    const std::vector<std::string>& others(int family) const { return family == 1 ? fixedMore : more; }
};
FontBook* fontBook = nullptr;   // celles de la fenêtre qu'on dessine (use)

long faceKey(int family, int weight, bool italic) { return family * 100000L + weight * 2L + (italic ? 1L : 0L); }

// Au départ : les quatre polices de la fenêtre, telles qu'elle les a chargées, et ce qui complète les autres.
void startFonts(const Face& regular, const Face& bold, const Face& heavy, const Face& mono, const std::vector<std::string>& more, const std::vector<std::string>& fixedMore)
{
    FontBook& book = *fontBook;
    book = FontBook();
    book.families.assign(2, {});
    book.faces[faceKey(0, 400, false)] = regular;
    book.faces[faceKey(0, 600, false)] = bold;
    book.faces[faceKey(0, 700, false)] = heavy;
    book.faces[faceKey(1, 400, false)] = mono;
    book.more = more;
    book.fixedMore = fixedMore;
}

// Les noms des deux familles de la fenêtre, lus dans leurs fichiers ; et les polices du poste.
void listFonts()
{
    FontBook& book = *fontBook;
    if (!book.listed) {
        book.listed = true;
        for (const std::string& dir : fontFolders()) fontsIn(dir, 0, book.files);
    }
    if (book.named) return;
    book.named = true;
    for (int family = 0; family < 2; ++family) {
        const Face& face = book.faces[faceKey(family, 400, false)];
        if (face.path.empty()) continue;
        std::vector<FontFile> own;
        fontsOf(face.path, own);
        for (const FontFile& file : own)
            if (file.index == face.index) book.families[static_cast<std::size_t>(family)].push_back(file.family);
    }
}

// La face de la fenêtre qui tient lieu de celle-ci quand le poste n'a rien de mieux : la plus proche en graisse, penchée
// et épaissie s'il le faut.
Face standIn(int family, int weight, bool italic)
{
    FontBook& book = *fontBook;
    const int base = family == 1 ? 1 : 0;
    const int nearest = base == 1 ? 400 : weight >= 700 ? 700 : weight >= 600 ? 600 : 400;
    Face face = book.faces[faceKey(base, nearest, false)];
    face.family = family;
    face.weight = weight;
    face.italic = italic;
    face.slant = italic ? kSlant : 0.0f;
    face.thick = weight >= 600 && nearest < 600 ? kThick : 0.0f;
    return face;
}

// La face d'une famille à cette graisse (400, 600 ou 700) et à cette pente. Le poste l'a : son fichier est chargé, une
// fois. Il a la famille sans cette pente ou sans cette graisse : la face la plus proche, penchée, épaissie — ce que fait
// une page. Il n'a pas la famille : la suivante de celles que l'élément a nommées, et pour finir la police de la fenêtre.
Face faceOf(int family, int weight, bool italic)
{
    FontBook& book = *fontBook;
    if (family < 0 || family >= static_cast<int>(book.families.size())) family = 0;
    const long key = faceKey(family, weight, italic);
    if (const auto found = book.faces.find(key); found != book.faces.end()) return found->second;
    listFonts();
    Face face;
    bool got = false;
    const std::vector<std::string> names = book.families[static_cast<std::size_t>(family)];
    for (std::size_t k = 0; k < names.size() && !got; ++k) {
        if (names[k] == "system-ui") break;   // la police de la fenêtre
        // Ce nom, puis ce qui en tient lieu.
        std::vector<std::string> tried{names[k]};
        for (std::size_t t = 0; t < tried.size() && tried.size() < 16; ++t)
            for (const auto& pair : kFontStandIns)
                if (tried[t] == pair[0] && std::find(tried.begin(), tried.end(), pair[1]) == tried.end()) tried.emplace_back(pair[1]);
        for (std::size_t t = 0; t < tried.size() && !got; ++t) {
            if (!fontMatch(book.files, tried[t], weight, italic) && book.asked.insert(tried[t]).second)
                for (const std::string& path : suppliedFonts(tried[t])) fontsOf(path, book.files);
            while (const FontFile* file = fontMatch(book.files, tried[t], weight, italic)) {
                // Son fichier est-il déjà chargé pour une autre demande ?
                const Face* loaded = nullptr;
                for (const auto& entry : book.faces)
                    if (entry.second.path == file->path && entry.second.index == file->index && entry.second.font) loaded = &entry.second;
                if (loaded) face = *loaded;
                else {
                    face = Face();
                    face.path = file->path;
                    face.index = file->index;
                    faceMetrics(file->path, file->index, face);
                    const ImFontConfig config = shaped(face, face.ratio, face.rise);
                    face.shift = config.GlyphOffset.y;
                    face.font = addFont(file->path, file->index, config);
                    if (face.font) complete(face, book.others(family));
                }
                if (!face.font) {
                    // Un fichier que Dear ImGui ne lit pas : comme s'il n'y était pas.
                    const std::string bad = file->path;
                    book.files.erase(std::remove_if(book.files.begin(), book.files.end(), [&](const FontFile& f) { return f.path == bad; }), book.files.end());
                    continue;
                }
                face.family = family;
                face.weight = weight;
                face.italic = italic;
                face.slant = italic && !file->italic ? kSlant : 0.0f;
                face.thick = weight >= 600 && file->weight < 600 ? kThick : 0.0f;
                got = true;
                break;
            }
        }
    }
    if (!got) {
        if (family >= 2) {
            face = faceOf(0, weight, italic);   // « …, var(--font) » : la police de la fenêtre finit la liste
            face.family = family;
        } else face = standIn(family, weight, italic);
    }
    book.faces[key] = face;
    return face;
}

Face tallFace(const Face& of, float line);

// Une face dans les lignes d'un texte de plusieurs lignes (tallFace), gardée. line : leur hauteur, pour un corps de 1 —
// celle d'une page (line-height: 1.35), ou celle que veut une case de tableur.
Face tallOf(const Face& of, float line = 1.35f)
{
    FontBook& book = *fontBook;
    const std::pair<const ImFont*, int> key{of.font, static_cast<int>(line * 1000 + 0.5f)};
    const auto found = book.talls.find(key);
    Face face = found != book.talls.end() ? found->second : tallFace(of, line);
    if (found == book.talls.end()) book.talls[key] = face;
    face.family = of.family;
    face.weight = of.weight;
    face.italic = of.italic;
    face.slant = of.slant;
    face.thick = of.thick;
    return face;
}

// La police qu'un élément se règle (« font »), comme la page la lit (fontOf, web/js/scale.js) : « sans », celle de la
// fenêtre ; « mono », sa police à chasse fixe ; « serif », une police à empattements ; ou des noms de polices du PC, séparés
// par des virgules — la première que le poste a. Rend le rang de sa famille (faceOf) ; -1 pour ce qui ne peut pas être un
// nom, et l'élément garde alors les polices de sa forme.
// Un nom : une lettre ou un chiffre, puis des lettres, des chiffres, des espaces, des points, des tirets — 64 caractères au
// plus. Hors de l'ASCII, la page demande une lettre ou un chiffre d'Unicode ; ici tout caractère y passe pour une lettre,
// sauf les signes du bloc Latin-1 et la ponctuation générale : c'est la seule approximation.
std::size_t charBytes(const std::string& s, std::size_t at);

int familySaid(const std::string& said)
{
    const std::string text = trimmed(said);
    if (text == "sans") return 0;
    if (text == "mono") return 1;
    std::vector<std::string> names;
    if (text == "serif") names = {"georgia", "times new roman", "times", "serif"};
    else {
        std::size_t at = 0;
        while (at <= text.size()) {
            const std::size_t end = (std::min)(text.find(',', at), text.size());
            std::string name = trimmed(text.substr(at, end - at));
            at = end + 1;
            if (name.size() >= 2 && (name.front() == '"' || name.front() == '\'') && name.back() == name.front()) name = trimmed(name.substr(1, name.size() - 2));
            if (name.empty()) continue;
            std::size_t count = 0;
            for (std::size_t k = 0; k < name.size();) {
                const unsigned char lead = static_cast<unsigned char>(name[k]);
                const std::size_t n = charBytes(name, k);
                bool letter = (lead >= '0' && lead <= '9') || (lead >= 'A' && lead <= 'Z') || (lead >= 'a' && lead <= 'z');
                if (lead >= 0x80) {
                    unsigned long cp = n == 2 ? lead & 0x1Fu : n == 3 ? lead & 0x0Fu : lead & 0x07u;
                    for (std::size_t j = 1; j < n; ++j) cp = (cp << 6) | (static_cast<unsigned char>(name[k + j]) & 0x3Fu);
                    const bool sign = (cp < 0xC0 && cp != 0xAA && cp != 0xB5 && cp != 0xBA && cp != 0xB2 && cp != 0xB3 && cp != 0xB9 && !(cp >= 0xBC && cp <= 0xBE)) || cp == 0xD7 || cp == 0xF7 ||
                                      (cp >= 0x2000 && cp < 0x2070);
                    letter = !sign;
                }
                const bool joint = lead == ' ' || lead == '.' || lead == '_' || lead == '-';
                if (!(letter || (count > 0 && joint))) return -1;
                k += n;
                ++count;
            }
            if (count > 64) return -1;
            names.push_back(lowered(name));
        }
        if (names.empty()) return -1;
    }
    std::string key;
    for (const std::string& name : names) key += (key.empty() ? "" : ",") + name;
    FontBook& book = *fontBook;
    if (book.families.size() < 2) book.families.resize(2);
    const auto found = book.ranks.find(key);
    if (found != book.ranks.end()) return found->second;
    book.families.push_back(names);
    const int rank = static_cast<int>(book.families.size()) - 1;
    book.ranks[key] = rank;
    return rank;
}

// La même police dans des lignes plus hautes, celles d'un texte de plusieurs lignes dans une page (line-height). ImGui écrit
// un tel texte à la hauteur de sa police, sans interligne à régler : cette police-ci a donc la hauteur de la ligne voulue
// (line, pour un corps de 1), et ses caractères sont au milieu de la ligne.
Face tallFace(const Face& of, float line)
{
    Face face = of;
    if (of.path.empty() || of.ratio >= line) return face;
    const float rise = 0.5f + (of.rise - 0.5f) * (of.ratio / line);
    const ImFontConfig config = shaped(of, line, rise);
    ImFont* font = addFont(of.path, of.index, config);
    if (!font) return face;
    face.font = font;
    face.shift = config.GlyphOffset.y;
    face.ratio = line;
    face.rise = rise;
    complete(face, fontBook->others(of.family));
    return face;
}

std::vector<std::string> fontPaths(const std::vector<const char*>& windows, const std::vector<const char*>& other)
{
    std::vector<std::string> out;
#if defined(_WIN32)
    const char* root = std::getenv("WINDIR");
    const std::string dir = std::string(root && *root ? root : "C:\\Windows") + "\\Fonts\\";
    for (const char* name : windows) out.push_back(dir + name);
    (void)other;
#else
    for (const char* path : other) out.emplace_back(path);
    (void)windows;
#endif
    return out;
}

// Les fichiers de la police à chasse fixe, dans l'ordre de la page (--mono, web/style.css) : Cascadia Mono, puis Cascadia Code —
// le Terminal de Windows 11 les garde chez lui —, puis Consolas.
std::vector<std::string> fixedPaths()
{
    std::vector<std::string> paths = fontPaths({"CascadiaMono.ttf"}, {});
    bool found = !paths.empty() && readable(paths.front());
    for (const char* family : {"cascadia mono", "cascadia code"}) {
        if (found) break;
        std::vector<FontFile> files;
        for (const std::string& path : suppliedFonts(family)) fontsOf(path, files);
        const FontFile* file = fontMatch(files, family, 400, false);
        found = file != nullptr;
        if (file) paths.push_back(file->path);
    }
    const std::vector<std::string> others = fontPaths({"consola.ttf", "cour.ttf"}, {"/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"});
    paths.insert(paths.end(), others.begin(), others.end());
    return paths;
}

// ----------------------------------------------------------------------------------------------------------------------
// Le dessin : des pixels du modèle aux pixels de la fenêtre
// ----------------------------------------------------------------------------------------------------------------------

// L'état et l'apparence qu'un élément se règle (web/js/scale.js, lookOf ; web/style.css, « L'apparence et l'état réglés
// d'un élément »), pour ce que sa forme en prend : ce que lookOf, plus bas, lit de ses réglages.
struct Look {
    bool dimmed = false;       // « dimmed » : pâli, sans couleur, hors d'atteinte
    bool invisible = false;    // « invisible » : pas dessiné, sa place gardée
    int family = -1;           // « font » : la famille de ses lettres (faceOf) ; négative : les polices de sa forme
    float size = 0;            // « size » : le corps des lettres de son corps ; 0 : celui de sa forme
    int weight = 0;            // « bold » : 1, grasses ; -1, maigres ; 0 : ce que vaut sa forme
    bool italic = false;       // « italic »
    bool inked = false;        // « ink » : la couleur des lettres de son corps
    ImU32 ink = 0;
    bool labelInked = false;   // « labelInk » : celle de son libellé
    ImU32 labelInk = 0;
    bool filled = false;       // « fill » : son fond
    ImU32 fill = 0;
    int onFill = 0;            // l'encre de ce qui s'écrit sur ce fond, quand « ink » ne la dit pas : 1, la sombre ; 2, la claire ; 3, celle qui s'écrit sur les couleurs
    bool edged = false;        // « border » : la couleur de sa bordure
    ImU32 edge = 0;
    float edgeW = -1;          // « borderWidth » : son épaisseur ; négative : celle de sa forme
    float round = -1;          // « radius » : l'arrondi de ses coins ; négatif : aucun
};

struct Ctx {
    ImDrawList* dl = nullptr;
    float k = 1;            // pixels de la fenêtre par pixel du modèle
    ImVec2 o{0, 0};         // le coin de la zone
    float wide = 0;         // la largeur de ce qui porte l'élément, en pixels du modèle : la vue, l'intérieur d'un conteneur
    const Palette* c = nullptr;
    Face regular;
    Face bold;              // la demi-grasse (600) : un libellé, un bouton, un titre
    Face heavy;             // la grasse (700) : le nombre d'un grand afficheur, celui d'un cadran
    Face mono;
    Face tall;              // la police à chasse fixe, dans les lignes d'un texte de plusieurs lignes
    bool inert = false;     // le diagramme a fini : plus rien ne se règle
    bool leaving = false;   // son écran s'en va : ce qui est tenu est relâché, ce qui est saisi est pris
    // L'apparence réglée de l'élément qu'on dessine (dress) : « c » est alors la palette de son corps — son encre, son fond
    // y remplacent ceux de la fenêtre — ; « page », celle de la fenêtre, où s'écrit son libellé ; « on », celle de ce qui
    // s'écrit sur son fond réglé.
    Look look;
    const Palette* page = nullptr;
    const Palette* on = nullptr;
    bool ghost = false;     // grisé ou invisible : ni la souris ni le clavier ne l'atteignent, et ce qui est dessous les reçoit

    const Palette& window() const { return page ? *page : *c; }
    const Palette& written() const { return on ? *on : *c; }

    float X(float x) const { return std::floor(o.x + x * k + 0.5f); }
    float Y(float y) const { return std::floor(o.y + y * k + 0.5f); }
    float T(float t) const { return (std::max)(1.0f, std::floor(t * k + 0.5f)); }   // l'épaisseur d'un trait : un pixel au moins
    // La hauteur de police qu'ImGui attend pour un corps de « css » pixels du modèle : un nombre entier de pixels de la
    // fenêtre, les seuls qu'il dessine nets. Le corps réel s'en écarte de 3 % au plus à l'échelle 1.
    float size(const Face& f, float css) const { return (std::max)(1.0f, std::floor(css * f.ratio * k + 0.5f)); }
};

// Où poser un texte (le haut de sa police, pour ImGui) dans une ligne de hauteur « line », en pixels de la fenêtre, dont
// le haut est à « top » : la police centrée dans la ligne, comme dans une page, la ligne de base sur un pixel entier.
float textTop(const Face& f, float size, float top, float line)
{
    const float baseline = std::floor(top + (line - size) / 2) + std::floor(f.rise * size + 0.5f);
    return baseline - footing(f, size);
}

// Ce qui est au-dessus d'un texte de plusieurs lignes que Dear ImGui écrit lui-même : « pad » pixels, et ce que sa ligne de base
// a de trop haut, ou de trop bas, une fois arrondie comme il l'arrondit — un pixel au plus, le même à chaque ligne.
float linesPad(const Face& f, float size, float pad)
{
    return (std::max)(0.0f, pad + std::floor(f.rise * size + 0.5f) - footing(f, size));
}

// Comment se dessine ce qu'on dessine en ce moment : tout ce qui se dessine passe par col(), qui le lit. Un élément
// invisible ne dessine rien (mute). Un élément grisé est sans couleur (grey) et pâli, à 45 % : à plat sur le fond uni
// qu'on lui connaît (flat, under) — c'est alors exactement ce que donne une page, qui pâlit l'élément d'un bloc — ; sinon
// par l'opacité de Dear ImGui, partie par partie, et ce qui s'écrit sur un fond vif y est un peu plus pâle que dans la page.
struct Tone {
    bool mute = false;
    bool grey = false;
    bool flat = false;
    ImU32 under = 0;
};
Tone drawTone;   // le fil de la fenêtre seul dessine

constexpr float kDimmed = 0.45f;   // .fl-dimmed : opacity 0.45

// Une couleur sans couleur (filter: grayscale(1)) ; sa transparence lui reste.
ImU32 greyed(ImU32 c)
{
    const float light = 0.2126f * static_cast<float>(c & 0xFFu) + 0.7152f * static_cast<float>((c >> 8) & 0xFFu) + 0.0722f * static_cast<float>((c >> 16) & 0xFFu);
    const ImU32 l = (std::min)(255u, static_cast<ImU32>(light + 0.5f));
    return (c & 0xFF000000u) | (l << 16) | (l << 8) | l;
}

// … et pâlie à plat sur ce fond : ce qu'on en voit à 45 % d'opacité par-dessus lui.
ImU32 flattened(ImU32 c, ImU32 under) { return (c & 0xFF000000u) | (mix(greyed(c), under, kDimmed) & 0x00FFFFFFu); }

// La couleur, avec l'opacité du moment (un élément inerte est à 60 %) et le ton du moment.
ImU32 col(ImU32 c)
{
    if (drawTone.mute) return c & 0x00FFFFFFu;
    if (drawTone.grey) c = drawTone.flat ? flattened(c, drawTone.under) : greyed(c);
    return ImGui::GetColorU32(c);
}

// L'arrondi d'un coin, en pixels de la fenêtre. Un nombre entier : d'un autre, Dear ImGui trace le trait à cheval sur deux pixels, et
// il est flou — à l'échelle 125 % ou 150 %, celle de bien des portables.
float cornerOf(const Ctx& g, float round) { return round > 0 ? (std::max)(1.0f, std::floor(round * g.k + 0.5f)) : 0.0f; }

// Un rectangle plein, et son trait à l'intérieur de ses bords, net au pixel. round : l'arrondi de ses coins, en pixels du
// modèle (border-radius) ; son trait le suit.
void box(const Ctx& g, float x, float y, float w, float h, ImU32 fill, ImU32 border, float bw, float round = 0)
{
    const float x0 = g.X(x);
    const float y0 = g.Y(y);
    const float x1 = g.X(x + w);
    const float y1 = g.Y(y + h);
    const float least = (std::min)(x1 - x0, y1 - y0) / 2;
    const float r = (std::min)(cornerOf(g, round), std::floor(least));
    if (r >= 0.5f) {
        if (fill >> 24) g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(fill), r);
        if (!(border >> 24) || bw <= 0) return;
        // Son trait : Dear ImGui le trace en dedans du rectangle qu'on lui donne, de son bord à son épaisseur.
        g.dl->AddRect({x0, y0}, {x1, y1}, col(border), r, (std::min)(g.T(bw), least));
        return;
    }
    if (fill >> 24) g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(fill));
    if (!(border >> 24) || bw <= 0) return;
    const float t = g.T(bw);
    const ImU32 b = col(border);
    g.dl->AddRectFilled({x0, y0}, {x1, y0 + t}, b);
    g.dl->AddRectFilled({x0, y1 - t}, {x1, y1}, b);
    g.dl->AddRectFilled({x0, y0 + t}, {x0 + t, y1 - t}, b);
    g.dl->AddRectFilled({x1 - t, y0 + t}, {x1, y1 - t}, b);
}

// Un rectangle plein, sans trait, dont certains coins seulement sont arrondis (corners : ImDrawFlags_RoundLeft…).
void slab(const Ctx& g, float x, float y, float w, float h, ImU32 fill, float round, ImDrawFlags corners)
{
    if (!(fill >> 24)) return;
    const float x0 = g.X(x);
    const float y0 = g.Y(y);
    const float x1 = g.X(x + w);
    const float y1 = g.Y(y + h);
    const float r = round > 0 ? (std::min)(round * g.k, (std::min)(x1 - x0, y1 - y0) / 2) : 0.0f;
    if (r >= 0.5f) g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(fill), r, corners);
    else g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(fill));
}

// Un cadre en tirets, d'un pixel si on ne lui règle pas d'épaisseur : la place de ce qui ne se dessine pas.
void dashedBox(const Ctx& g, float x, float y, float w, float h, ImU32 border, float bw = 1)
{
    if (bw <= 0) return;
    const float x0 = g.X(x);
    const float y0 = g.Y(y);
    const float x1 = g.X(x + w);
    const float y1 = g.Y(y + h);
    const float t = (std::min)(g.T(bw), (std::min)(x1 - x0, y1 - y0) / 2);
    const float dash = (std::max)(2.0f, std::floor(3 * g.k + 0.5f));
    const ImU32 b = col(border);
    for (float at = x0; at < x1; at += 2 * dash) {
        const float end = (std::min)(x1, at + dash);
        g.dl->AddRectFilled({at, y0}, {end, y0 + t}, b);
        g.dl->AddRectFilled({at, y1 - t}, {end, y1}, b);
    }
    for (float at = y0; at < y1; at += 2 * dash) {
        const float end = (std::min)(y1, at + dash);
        g.dl->AddRectFilled({x0, at}, {x0 + t, end}, b);
        g.dl->AddRectFilled({x1 - t, at}, {x1, end}, b);
    }
}

// La largeur d'un texte, en pixels du modèle.
float textWidth(const Ctx& g, const Face& f, float css, const std::string& s)
{
    return f.font->CalcTextSizeA(g.size(f, css), FLT_MAX, 0.0f, s.c_str(), s.c_str() + s.size()).x / g.k;
}

// Retire le dernier caractère d'un texte en UTF-8, entier.
void dropLast(std::string& s)
{
    if (s.empty()) return;
    while (s.size() > 1 && (static_cast<unsigned char>(s.back()) & 0xC0u) == 0x80u) s.pop_back();   // ses octets de suite
    s.pop_back();                                                                                   // son octet de tête, ou son seul octet
}

// Le nombre d'octets du caractère qui commence là.
std::size_t charBytes(const std::string& s, std::size_t at)
{
    const unsigned char lead = static_cast<unsigned char>(s[at]);
    std::size_t n = lead >= 0xF0u ? 4 : lead >= 0xE0u ? 3 : lead >= 0xC0u ? 2 : 1;
    return (std::min)(n, s.size() - at);
}

// Ce qui finit un texte coupé : le caractère « … » ; trois points pour une police qui ne l'a pas — la police incluse de
// Dear ImGui, sur un poste qui n'a aucune de celles qu'on cherche —, où il se dessinerait « ? ».
const char* dotsOf(const Face& f) { return f.font->IsGlyphInFont(0x2026) ? "…" : "..."; }

// Le texte coupé à cette largeur, trois points à la fin (text-overflow: ellipsis).
std::string fitted(const Ctx& g, const Face& f, float css, const std::string& s, float width)
{
    if (width <= 0 || textWidth(g, f, css, s) <= width + 0.05f) return s;
    const char* dots = dotsOf(f);
    // Ce qui tient de lui sans ses points ; il en reste à retirer de quoi les poser.
    const char* end = s.c_str() + s.size();
    f.font->CalcTextSizeA(g.size(f, css), (std::max)(1.0f, (width + 0.05f) * g.k), 0.0f, s.c_str(), end, &end);
    std::string cut(s.c_str(), end);
    if (cut.size() == s.size()) dropLast(cut);
    while (!cut.empty() && textWidth(g, f, css, cut + dots) > width) dropLast(cut);
    return cut + dots;
}

// Écrit un texte à cet endroit de la fenêtre (le haut de sa police), de cette couleur déjà passée par col(). Une face
// penchée faute d'italique avance ses lettres d'autant plus qu'elles montent au-dessus de leur ligne de base ; une face
// épaissie faute de gras les écrit deux fois, à un trait d'écart.
void write(ImDrawList* dl, const Face& f, float size, ImVec2 at, ImU32 color, const char* begin, const char* end = nullptr)
{
    if (!(color >> 24)) return;
    const int first = dl->VtxBuffer.Size;
    dl->AddText(f.font, size, at, color, begin, end);
    if (f.thick > 0) dl->AddText(f.font, size, {at.x + (std::max)(1.0f, std::floor(size * f.thick + 0.5f)), at.y}, color, begin, end);
    if (f.slant > 0) {
        const float base = at.y + footing(f, size);
        for (int k = first; k < dl->VtxBuffer.Size; ++k) dl->VtxBuffer[k].pos.x += (base - dl->VtxBuffer[k].pos.y) * f.slant;
    }
}

// Un texte d'une ligne, dans une boîte de ligne de hauteur « line » (0 : celle de la police) ; align : 0 à gauche, 1 au
// centre, 2 à droite de la largeur w.
void text(const Ctx& g, const Face& f, float css, float line, float x, float y, ImU32 color, const std::string& s, int align = 0, float w = 0)
{
    if (s.empty()) return;
    const float size = g.size(f, css);
    float px = g.o.x + x * g.k;
    if (align != 0) {
        const float tw = f.font->CalcTextSizeA(size, FLT_MAX, 0.0f, s.c_str(), s.c_str() + s.size()).x;
        px += align == 1 ? (w * g.k - tw) / 2 : w * g.k - tw;
    }
    const float py = textTop(f, size, g.o.y + y * g.k, line > 0 ? line * g.k : size);
    write(g.dl, f, size, {std::floor(px + 0.5f), py}, col(color), s.c_str(), s.c_str() + s.size());
}

// Un texte replié à une largeur (white-space: pre-wrap ; overflow-wrap: anywhere) : ses lignes. Une largeur nulle ne
// replie rien : seules les fins de ligne du texte coupent.
std::vector<std::string> wrapped(const Ctx& g, const Face& f, float css, const std::string& whole, float width)
{
    std::vector<std::string> lines;
    std::size_t at = 0;
    while (at <= whole.size()) {
        const std::size_t end = (std::min)(whole.find('\n', at), whole.size());
        std::string rest = whole.substr(at, end - at);
        at = end + 1;
        if (width <= 0 || textWidth(g, f, css, rest) <= width) {
            lines.push_back(rest);
            continue;
        }
        while (!rest.empty()) {
            // Le plus de mots qui tiennent ; un mot plus long que la ligne se coupe où il faut.
            std::size_t fit = 0;        // les octets qui tiennent
            std::size_t space = 0;      // la dernière espace parmi eux
            std::size_t k = 0;
            while (k < rest.size()) {
                const std::size_t n = charBytes(rest, k);
                if (textWidth(g, f, css, rest.substr(0, k + n)) > width && k > 0) break;
                k += n;
                fit = k;
                if (rest[k - 1] == ' ') space = k;
            }
            if (fit >= rest.size()) {
                lines.push_back(rest);
                break;
            }
            const std::size_t cut = space > 0 ? space : (std::max)(fit, charBytes(rest, 0));
            lines.push_back(rest.substr(0, cut));
            rest.erase(0, cut);
        }
    }
    return lines;
}

// Le cerne de ce qui a le clavier (outline: 2px solid var(--hi)), à « offset » pixels de sa boîte. Il suit l'arrondi qu'on
// règle à l'élément (rounded) ; le cerne d'une de ses parties, que cet arrondi ne touche pas, a des coins droits.
void focusRing(const Ctx& g, float x, float y, float w, float h, float offset = 1, bool rounded = true)
{
    const float t = g.T(2);
    const float d = g.T(offset) + t;
    const ImVec2 a{g.X(x) - d, g.Y(y) - d};
    const ImVec2 b{g.X(x + w) + d, g.Y(y + h) + d};
    const ImU32 c = col(g.c->hi);
    if (rounded && g.look.round > 0) {
        const float least = (std::min)(g.X(x + w) - g.X(x), g.Y(y + h) - g.Y(y)) / 2;
        g.dl->AddRect(a, b, c, (std::min)(g.look.round * g.k, least) + d, t);
        return;
    }
    g.dl->AddRectFilled(a, {b.x, a.y + t}, c);
    g.dl->AddRectFilled({a.x, b.y - t}, b, c);
    g.dl->AddRectFilled({a.x, a.y + t}, {a.x + t, b.y - t}, c);
    g.dl->AddRectFilled({b.x - t, a.y + t}, {b.x, b.y - t}, c);
}

// --- Ce que la page dessine en SVG — un cadran, un bouton rotatif — : des arcs, des traits obliques, des textes posés sur
// leur ligne de base. Rien n'y suit les pixels de la fenêtre : tout y est lissé. --------------------------------------

constexpr double kPi = 3.14159265358979323846;

// Un point du modèle, dans la fenêtre, sans l'arrondir.
ImVec2 spot(const Ctx& g, float x, float y) { return {g.o.x + x * g.k, g.o.y + y * g.k}; }

// Le bout arrondi d'un trait (stroke-linecap: round) : un demi-disque autour de ce point de la fenêtre, tourné vers cet
// angle — en radians, comme Dear ImGui les compte : 0 vers la droite, π/2 vers le bas. Il commence un pixel avant le bout du
// trait : bord à bord, leurs deux lissages laisseraient voir le fond entre eux, en pointillé. Sauf d'une couleur qui n'est pas
// pleine — une commande estompée —, où ce pixel se verrait deux fois.
void roundCap(const Ctx& g, ImVec2 at, float radius, float towards, ImU32 color)
{
    const ImU32 ink = col(color);
    g.dl->PathArcTo(at, radius, towards - IM_PI / 2, towards + IM_PI / 2, (std::max)(6, static_cast<int>(radius * 2)));
    if ((ink >> 24) == 0xFF) {
        const float c = std::cos(towards);
        const float s = std::sin(towards);
        g.dl->PathLineTo({at.x - s * radius - c, at.y + c * radius - s});
        g.dl->PathLineTo({at.x + s * radius - c, at.y - c * radius - s});
    }
    g.dl->PathFillConvex(ink);
}

// Un trait d'un point du modèle à un autre, de cette épaisseur ; round : ses bouts sont arrondis.
void stroke(const Ctx& g, float x0, float y0, float x1, float y1, float width, ImU32 color, bool round = false)
{
    ImVec2 a = spot(g, x0, y0);
    ImVec2 b = spot(g, x1, y1);
    const float t = (std::max)(1.0f, width * g.k);
    const float dx = b.x - a.x;
    const float dy = b.y - a.y;
    const float length = std::sqrt(dx * dx + dy * dy);
    if (length <= 0) return;
    const bool thin = t < 3;   // un trait fin : ses bouts arrondis le prolongent d'une demi-épaisseur, sans qu'on voie leur rondeur
    if (round && thin) {
        const float more = t / 2 / length;
        a = {a.x - dx * more, a.y - dy * more};
        b = {b.x + dx * more, b.y + dy * more};
    }
    g.dl->PathLineTo(a);
    g.dl->PathLineTo(b);
    g.dl->PathStroke(col(color), t);
    if (!round || thin) return;
    const float towards = std::atan2(dy, dx);
    roundCap(g, b, t / 2, towards, color);
    roundCap(g, a, t / 2, towards + IM_PI, color);
}

// Un arc de cercle autour d'un point du modèle, d'un angle à l'autre dans le sens des aiguilles d'une montre — en degrés,
// 0 vers le haut, comme la page les compte (web/js/scale.js) —, d'un trait de cette épaisseur ; round : ses bouts sont
// arrondis.
void arc(const Ctx& g, float cx, float cy, float r, double from, double to, float width, ImU32 color, bool round = false)
{
    if (!(to > from) || r <= 0) return;
    const ImVec2 c = spot(g, cx, cy);
    const float radius = r * g.k;
    const float t = (std::max)(1.0f, width * g.k);
    const float a0 = static_cast<float>((from - 90) * kPi / 180);
    const float a1 = static_cast<float>((to - 90) * kPi / 180);
    g.dl->PathArcTo(c, radius, a0, a1, (std::max)(2, static_cast<int>(std::ceil((a1 - a0) * radius / 2.5f))));
    g.dl->PathStroke(col(color), t);
    if (!round) return;
    roundCap(g, {c.x + radius * std::cos(a1), c.y + radius * std::sin(a1)}, t / 2, a1 + IM_PI / 2, color);
    roundCap(g, {c.x + radius * std::cos(a0), c.y + radius * std::sin(a0)}, t / 2, a0 - IM_PI / 2, color);
}

// Un disque, autour d'un point du modèle.
void disc(const Ctx& g, float cx, float cy, float r, ImU32 color)
{
    const float radius = r * g.k;
    g.dl->AddCircleFilled(spot(g, cx, cy), radius, col(color), (std::max)(12, static_cast<int>(radius * 2.5f)));
}

// Un cercle, son trait à cheval sur ce rayon : AddCircle lui retire un demi-point, et le fait de peu de côtés.
void ring(const Ctx& g, float cx, float cy, float r, float width, ImU32 color)
{
    const float radius = r * g.k;
    const int sides = (std::min)(360, (std::max)(24, static_cast<int>(radius * 2)));
    g.dl->PathArcTo(spot(g, cx, cy), radius, 0, static_cast<float>(2 * kPi * (sides - 1) / sides), sides - 1);
    g.dl->PathStroke(col(color), (std::max)(1.0f, width * g.k), ImDrawFlags_Closed);
}

// La ligne de base d'un texte de ce corps, centré dans une ligne de hauteur « line » dont le haut est à « top », en pixels
// du modèle : où elle tombe dans la fenêtre, sur un pixel entier (comme textTop).
float baselineIn(const Ctx& g, const Face& f, float css, float top, float line)
{
    const float size = g.size(f, css);
    return std::floor(g.o.y + top * g.k + (line * g.k - size) / 2) + std::floor(f.rise * size + 0.5f);
}

// La ligne de base d'un texte d'un dessin, donnée en pixels du modèle : où elle tombe dans la fenêtre, sur un pixel entier.
// central : la hauteur donnée est celle du milieu de ses lettres (dominant-baseline: central), non de leur ligne de base.
float baselineAt(const Ctx& g, const Face& f, float css, float y, bool central = false)
{
    const float lift = central ? (f.rise - 0.5f) * g.size(f, css) : 0.0f;
    return std::floor(g.o.y + y * g.k + lift + 0.5f);
}

// Un texte posé sur sa ligne de base, donnée en pixels de la fenêtre ; anchor : 0, il commence en x ; 1, il y est centré ;
// 2, il y finit (text-anchor).
void textOn(const Ctx& g, const Face& f, float css, float x, float baseline, ImU32 color, const std::string& s, int anchor = 0)
{
    if (s.empty()) return;
    const float size = g.size(f, css);
    const float tw = anchor == 0 ? 0.0f : f.font->CalcTextSizeA(size, FLT_MAX, 0.0f, s.c_str(), s.c_str() + s.size()).x;
    const float px = g.o.x + x * g.k - (anchor == 1 ? tw / 2 : anchor == 2 ? tw : 0.0f);
    write(g.dl, f, size, {std::floor(px + 0.5f), baseline - footing(f, size)}, col(color), s.c_str(), s.c_str() + s.size());
}

// --- Ce que l'apparence réglée change à une partie d'un élément. Chacune de ces fonctions est une règle de la feuille de
// style de la page : elle ne vaut que pour les parties que cette règle nomme, et c'est qui dessine la partie qui l'appelle.

// Les lettres d'une partie qui prend la graisse et la pente réglées (« bold », « italic ») : une case, un bouton, un état,
// une valeur, une liste, une unité, le texte d'un décor. bolder : faux pour les chiffres déjà gras d'un cadran et d'un grand
// afficheur, que « bold » ne change pas et que son contraire rend maigres.
Face lettered(const Ctx& g, const Face& own, bool bolder = true)
{
    int weight = own.weight;
    if (g.look.weight > 0 && bolder) weight = 600;
    else if (g.look.weight < 0) weight = 400;
    const bool italic = own.italic || g.look.italic;
    if (weight == own.weight && italic == own.italic) return own;
    return faceOf(own.family, weight, italic);
}

// Le corps des lettres d'une partie qui prend la taille réglée (« size »).
float sizedOr(const Ctx& g, float own) { return g.look.size > 0 ? g.look.size : own; }

// La couleur de la bordure d'une partie qui prend celle qu'on règle (« border ») ; l'élément que le programme refuse garde
// la sienne.
ImU32 edgeOf(const Ctx& g, ImU32 own, bool refused = false) { return g.look.edged && !refused ? g.look.edge : own; }

// Son épaisseur (« borderWidth »), et l'arrondi de ses coins (« radius ») — less : ce qu'une partie logée dans une autre
// en retire.
float edgeWidth(const Ctx& g, float own) { return g.look.edgeW >= 0 ? g.look.edgeW : own; }
float roundOf(const Ctx& g, float less = 0) { return g.look.round > 0 ? (std::max)(0.0f, g.look.round - less) : 0.0f; }

// Le fond d'une partie qui prend tel quel celui qu'on règle (« fill ») : la case d'une commande, un bouton relâché.
ImU32 fillOf(const Ctx& g, ImU32 own) { return g.look.filled ? g.look.fill : own; }

// ----------------------------------------------------------------------------------------------------------------------
// Les valeurs : du JSON des emplacements au texte montré, et retour (web/js/types.js, elements.js)
// ----------------------------------------------------------------------------------------------------------------------
//
// Une valeur voyage comme fl_panel.h l'écrit : un flottant en nombre (« NaN » et les infinis en texte), un entier en
// nombre (un entier de 64 bits hors de ±2^53 en chiffres), un complexe en [réel, imaginaire], une matrice en lignes, une
// énumération par son entier, un cluster en objet dont les clés sont les identifiants de ses champs, un dictionnaire en
// objet.

bool asNumber(const JsonValue& v, double& out)
{
    if (v.kind == JsonKind::Number) {
        out = v.number;
        return true;
    }
    if (v.kind != JsonKind::String) return false;
    if (v.text == "NaN") out = std::nan("");
    else if (v.text == "Infinity") out = HUGE_VAL;
    else if (v.text == "-Infinity") out = -HUGE_VAL;
    else {
        char* end = nullptr;
        out = std::strtod(v.text.c_str(), &end);   // un entier de 64 bits hors de ±2^53 voyage en chiffres
        return end && *end == 0 && !v.text.empty();
    }
    return true;
}

// Number(v) d'une valeur qui devrait être un nombre : NaN pour ce qui n'en est pas un.
double numberOr(const JsonValue* v, double fallback)
{
    double n = 0;
    return v && asNumber(*v, n) ? n : fallback;
}

// Un nombre écrit comme JavaScript l'écrit (String(n)) : le moins de chiffres qui le relisent, sans exposant de 1e-6 à 1e21.
std::string jsNumber(double n)
{
    if (std::isnan(n)) return "NaN";
    if (std::isinf(n)) return n > 0 ? "Infinity" : "-Infinity";
    if (n == 0) return "0";
    char buf[48];
    for (int digits = 0; digits <= 16; ++digits) {
        std::snprintf(buf, sizeof buf, "%.*e", digits, n);
        if (std::strtod(buf, nullptr) == n) break;
    }
    // « -d.ddddde±xx » : ses chiffres, et la place de la virgule.
    std::string digits;
    const char* p = buf;
    const bool negative = *p == '-';
    if (negative) ++p;
    for (; *p && *p != 'e'; ++p)
        if (*p != '.') digits += *p;
    const int exponent = *p == 'e' ? std::atoi(p + 1) : 0;
    while (digits.size() > 1 && digits.back() == '0') digits.pop_back();
    const int count = static_cast<int>(digits.size());
    const int point = exponent + 1;   // les chiffres avant la virgule
    std::string out = negative ? "-" : "";
    if (count <= point && point <= 21) {
        out += digits + std::string(static_cast<std::size_t>(point - count), '0');
    } else if (0 < point && point <= 21) {
        out += digits.substr(0, static_cast<std::size_t>(point)) + "." + digits.substr(static_cast<std::size_t>(point));
    } else if (-6 < point && point <= 0) {
        out += "0." + std::string(static_cast<std::size_t>(-point), '0') + digits;
    } else {
        out += digits.substr(0, 1);
        if (count > 1) out += "." + digits.substr(1);
        out += std::string("e") + (point - 1 < 0 ? "-" : "+") + std::to_string(std::abs(point - 1));
    }
    return out;
}

// Un nombre à tant de décimales, comme JavaScript l'écrit (toFixed) : c'est ainsi que la page l'écrit. Exactement à
// mi-chemin — 2,5 sans décimale, 0,125 avec deux —, JavaScript s'éloigne de zéro, là où printf prend le chiffre pair : on
// arrondit alors ici. Un nombre est à mi-chemin quand n × 2^(d+1) est un entier impair ; il s'écrit dans ce cas exactement
// avec d + 1 décimales, dont la dernière est un 5. Zéro négatif s'écrit sans son signe.
std::string fixedText(double n, int digits)
{
    const int d = (std::max)(0, (std::min)(12, digits));
    char buf[400];
    if (n == 0) n = 0;
    const double doubled = std::ldexp(std::fabs(n), d + 1);   // exact : une puissance de deux
    if (std::isfinite(doubled) && doubled < 9007199254740992.0 && doubled == std::floor(doubled) && std::fmod(doubled, 2.0) == 1.0) {
        std::snprintf(buf, sizeof buf, "%.*f", d + 1, std::fabs(n));
        std::string s = buf;
        if (!s.empty() && s.back() == '5') {
            s.pop_back();
            if (d == 0) s.pop_back();   // la virgule
            bool carry = true;          // une unité de plus au dernier chiffre gardé
            for (std::size_t i = s.size(); carry && i-- > 0;) {
                if (s[i] == '.') continue;
                if (s[i] == '9') s[i] = '0';
                else {
                    s[i] = static_cast<char>(s[i] + 1);
                    carry = false;
                }
            }
            if (carry) s.insert(s.begin(), '1');
            return (n < 0 ? "-" : "") + s;
        }
    }
    std::snprintf(buf, sizeof buf, "%.*f", d, n);
    return buf;
}

// Un flottant écrit pour être lu : ses décimales si l'élément les règle, sinon son écriture la plus courte.
std::string floatShown(double n, const JsonValue* props)
{
    if (std::isnan(n)) return "NaN";
    if (std::isinf(n)) return n > 0 ? "+∞" : "−∞";
    if (props) {
        const JsonValue* digits = member(*props, "digits");
        if (digits && digits->kind == JsonKind::Number && digits->number == std::floor(digits->number)) return fixedText(n, static_cast<int>(digits->number));
    }
    return jsNumber(n);
}

// Un flottant tel que son emplacement le lit.
std::string floatWire(double n)
{
    if (std::isnan(n)) return "\"NaN\"";
    if (std::isinf(n)) return n > 0 ? "\"Infinity\"" : "\"-Infinity\"";
    return flrt::shortest_text(n);
}

// --- Les entiers : exacts jusqu'à 64 bits, dans leur base ------------------------------------------------------------

struct Whole {
    bool negative = false;
    std::uint64_t magnitude = 0;
};

constexpr double kExact = 9007199254740992.0;   // 2^53 : au-delà, un nombre ne porte plus tous les entiers

// La valeur d'un entier lue de son emplacement : un nombre, ou une chaîne de chiffres ; 0 pour tout le reste.
Whole wholeOf(const JsonValue* v)
{
    Whole out;
    if (!v) return out;
    if (v->kind == JsonKind::String) {
        const std::string& s = v->text;
        const bool negative = !s.empty() && s[0] == '-';
        const std::size_t from = negative ? 1 : 0;
        if (s.size() > from && s.size() <= 21 && s.find_first_not_of("0123456789", from) == std::string::npos) {
            out.negative = negative;
            out.magnitude = std::strtoull(s.c_str() + from, nullptr, 10);
        }
        return out;
    }
    if (v->kind != JsonKind::Number || !std::isfinite(v->number)) return out;
    const double n = std::round(v->number);
    out.negative = n < 0;
    const double size = std::fabs(n);
    out.magnitude = size >= 18446744073709551615.0 ? ~std::uint64_t{0} : static_cast<std::uint64_t>(size);
    return out;
}

double wholeNumber(const Whole& w)
{
    const double size = static_cast<double>(w.magnitude);
    return w.negative ? -size : size;
}

// L'entier tel que son emplacement le lit : un nombre, ou ses chiffres entre guillemets hors de ±2^53.
std::string wholeWire(const Whole& w)
{
    const std::string digits = (w.negative && w.magnitude != 0 ? "-" : "") + std::to_string(w.magnitude);
    return w.magnitude <= static_cast<std::uint64_t>(kExact) ? digits : "\"" + digits + "\"";   // en flottant, 2^53 + 1 vaudrait 2^53
}

std::uint64_t maskOf(int bits)
{
    return bits >= 64 ? ~std::uint64_t{0} : (std::uint64_t{1} << bits) - 1;
}

// Les bits de l'entier dans son type (un entier signé en complément à deux).
std::uint64_t patternOf(const Whole& w, int bits)
{
    const std::uint64_t value = w.negative ? std::uint64_t{0} - w.magnitude : w.magnitude;
    return value & maskOf(bits);
}

// L'entier que ces bits valent dans ce type.
Whole fromPattern(std::uint64_t pattern, const IntKind& kind)
{
    Whole out;
    pattern &= maskOf(kind.bits);
    const bool top = kind.isSigned && ((pattern >> (kind.bits - 1)) & 1u) != 0;
    out.negative = top;
    out.magnitude = top ? (std::uint64_t{0} - pattern) & maskOf(kind.bits) : pattern;
    return out;
}

// Un entier écrit dans sa base : « 42 », « 0x002A », « 0b0010_1010 » (types.js, intText).
std::string wholeText(const Whole& value, const std::string& base, const IntKind& kind)
{
    const std::uint64_t pattern = patternOf(value, kind.bits);
    if (base != "hex" && base != "bin") {
        const Whole w = fromPattern(pattern, kind);
        return (w.negative ? "-" : "") + std::to_string(w.magnitude);
    }
    std::string digits;
    const unsigned radix = base == "hex" ? 16u : 2u;
    std::uint64_t rest = pattern;
    do {
        digits.insert(digits.begin(), "0123456789ABCDEF"[rest % radix]);
        rest /= radix;
    } while (rest != 0);
    const std::size_t step = base == "hex" ? 2 : 4;
    while (digits.size() % step) digits.insert(digits.begin(), '0');
    if (base == "hex") return "0x" + digits;
    std::string grouped;
    for (std::size_t k = 0; k < digits.size(); ++k) {
        if (k > 0 && k % 4 == 0) grouped += '_';
        grouped += digits[k];
    }
    return "0b" + grouped;
}

// Les bornes d'un type d'entier, en flottants.
void wholeRange(const IntKind& kind, Whole& lo, Whole& hi)
{
    lo.negative = kind.isSigned;
    lo.magnitude = kind.isSigned ? std::uint64_t{1} << (kind.bits - 1) : 0;
    hi.negative = false;
    hi.magnitude = kind.isSigned ? (std::uint64_t{1} << (kind.bits - 1)) - 1 : maskOf(kind.bits);
}

// Lit un entier comme le programme lit ses options (types.js, parseInteger) : espaces autour, signe facultatif, 0x pour
// l'hexadécimal, 0b pour le binaire, « _ » entre deux chiffres. Hors du décimal, un nombre sans signe est un motif, des
// bits du type : 0xFFFFFFFF vaut -1 pour i32.
bool parseInteger(const std::string& text, const IntKind& kind, Whole& out)
{
    const std::string word = trimmed(text);
    std::size_t at = 0;
    char sign = 0;
    if (at < word.size() && (word[at] == '+' || word[at] == '-')) sign = word[at++];
    unsigned radix = 10;
    if (at + 2 < word.size() && word[at] == '0' && (word[at + 1] == 'x' || word[at + 1] == 'X' || word[at + 1] == 'b' || word[at + 1] == 'B')) {
        radix = word[at + 1] == 'x' || word[at + 1] == 'X' ? 16u : 2u;
        at += 2;
    }
    const std::string body = word.substr(at);
    if (body.empty() || body.front() == '_' || body.back() == '_' || body.find("__") != std::string::npos) return false;
    std::uint64_t big = 0;
    for (const char ch : body) {
        if (ch == '_') continue;
        const int digit = ch >= '0' && ch <= '9' ? ch - '0' : ch >= 'a' && ch <= 'f' ? ch - 'a' + 10 : ch >= 'A' && ch <= 'F' ? ch - 'A' + 10 : 99;
        if (digit >= static_cast<int>(radix)) return false;
        if (big > (~std::uint64_t{0} - static_cast<std::uint64_t>(digit)) / radix) return false;   // plus de 64 bits : hors de tout type
        big = big * radix + static_cast<std::uint64_t>(digit);
    }
    Whole lo;
    Whole hi;
    wholeRange(kind, lo, hi);
    if (sign == '-') {
        if (big > lo.magnitude) return false;
        out.negative = big != 0;
        out.magnitude = big;
        return true;
    }
    if (radix == 10 || sign == '+') {
        if (big > hi.magnitude) return false;
        out.negative = false;
        out.magnitude = big;
        return true;
    }
    if (big > maskOf(kind.bits)) return false;
    out = fromPattern(big, kind);
    return true;
}

// Un nombre quelconque ramené à un entier de ce type : arrondi, puis borné (types.js, clampInt).
Whole clampWhole(const IntKind& kind, double n)
{
    Whole lo;
    Whole hi;
    wholeRange(kind, lo, hi);
    if (std::isnan(n)) return Whole();
    const double rounded = std::round(n);
    if (rounded <= wholeNumber(lo)) return lo;
    if (rounded >= wholeNumber(hi)) return hi;
    Whole out;
    out.negative = rounded < 0;
    out.magnitude = static_cast<std::uint64_t>(std::fabs(rounded));
    return out;
}

// --- Les nombres saisis ----------------------------------------------------------------------------------------------

// Où finit le nombre qui commence en s[at] — des chiffres, une virgule ou un point, un exposant — ; « at » s'il n'y en a pas.
std::size_t numberEnd(const std::string& s, std::size_t at)
{
    std::size_t k = at;
    const auto digits = [&]() {
        const std::size_t from = k;
        while (k < s.size() && s[k] >= '0' && s[k] <= '9') ++k;
        return k > from;
    };
    const bool whole = digits();
    bool part = false;
    if (k < s.size() && (s[k] == '.' || s[k] == ',')) {
        ++k;
        part = digits();
        if (!whole && !part) return at;
    } else if (!whole) return at;
    if (k < s.size() && (s[k] == 'e' || s[k] == 'E')) {
        const std::size_t mark = k;
        ++k;
        if (k < s.size() && (s[k] == '+' || s[k] == '-')) ++k;
        if (!digits()) k = mark;
    }
    return k;
}

double decimalOf(std::string word)
{
    for (char& ch : word)
        if (ch == ',') ch = '.';
    return std::strtod(word.c_str(), nullptr);
}

// Un nombre saisi (Number(texte), la virgule décimale acceptée) : faux si ce n'en est pas un.
bool parseFloat(const std::string& text, double& out)
{
    const std::string word = trimmed(text);
    if (word.empty()) return false;
    std::size_t at = 0;
    if (word[at] == '+' || word[at] == '-') ++at;
    if (word.compare(at, std::string::npos, "Infinity") == 0) {
        out = word[0] == '-' ? -HUGE_VAL : HUGE_VAL;
        return true;
    }
    if (word.size() > 2 && word[0] == '0' && std::strchr("xXbBoO", word[1])) {
        // 0x1F, 0b101, 0o17 : sans signe, comme Number.
        const int base = word[1] == 'x' || word[1] == 'X' ? 16 : word[1] == 'b' || word[1] == 'B' ? 2 : 8;
        double n = 0;
        for (std::size_t k = 2; k < word.size(); ++k) {
            const char c = word[k];
            const int digit = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : base;
            if (digit >= base) return false;
            n = n * base + digit;
        }
        out = n;
        return true;
    }
    const std::size_t end = numberEnd(word, at);
    if (end == at || end != word.size()) return false;
    out = decimalOf(word);
    return true;
}

// --- Les complexes : [réel, imaginaire] ------------------------------------------------------------------------------

void complexOf(const JsonValue* v, double& re, double& im)
{
    re = 0;
    im = 0;
    if (!v) return;
    if (v->kind == JsonKind::Array) {
        if (v->items.size() > 0) re = numberOr(&v->items[0], 0);
        if (v->items.size() > 1) im = numberOr(&v->items[1], 0);
        if (std::isnan(re)) re = 0;
        if (std::isnan(im)) im = 0;
        return;
    }
    const double n = numberOr(v, 0);
    re = std::isfinite(n) ? n : 0;
}

// 1+2i, 0.5-3i, 3+0i : comme le programme les écrit.
std::string complexText(const JsonValue* v)
{
    double re = 0;
    double im = 0;
    complexOf(v, re, im);
    return jsNumber(re) + (std::signbit(im) ? "-" : "+") + jsNumber(std::fabs(im)) + "i";
}

// Lit un complexe : « 1+2i », « 3-0,5i », « 2i », « -i », « 4 » ; i ou j, les espaces ignorés.
bool parseComplex(const std::string& text, double& re, double& im)
{
    std::string t;
    for (const char ch : text)
        if (ch != ' ' && ch != '\t' && ch != '\n' && ch != '\r') t += ch;
    if (t.empty()) return false;
    std::size_t at = 0;
    const char first = t[0] == '+' || t[0] == '-' ? t[0] : 0;
    if (first) at = 1;
    const std::size_t one = numberEnd(t, at);
    const auto unit = [&](std::size_t k) { return k + 1 == t.size() && (t[k] == 'i' || t[k] == 'j'); };
    if (one > at && one == t.size()) {   // un réel
        re = decimalOf(t);
        im = 0;
        return true;
    }
    if (one < t.size() && unit(one)) {   // un imaginaire seul : « 2i », « -i »
        re = 0;
        im = (first == '-' ? -1.0 : 1.0) * (one > at ? decimalOf(t.substr(at, one - at)) : 1.0);
        return true;
    }
    if (one == at || one >= t.size() || (t[one] != '+' && t[one] != '-')) return false;
    const char second = t[one];
    const std::size_t two = numberEnd(t, one + 1);
    if (two >= t.size() || !unit(two)) return false;
    re = decimalOf(t.substr(0, one));
    im = (second == '-' ? -1.0 : 1.0) * (two > one + 1 ? decimalOf(t.substr(one + 1, two - one - 1)) : 1.0);
    return true;
}

// --- Écrire une valeur lue -------------------------------------------------------------------------------------------

void dump(const JsonValue& v, std::string& out)
{
    switch (v.kind) {
        case JsonKind::Null: out += "null"; break;
        case JsonKind::Bool: out += v.boolean ? "true" : "false"; break;
        case JsonKind::Number: out += flrt::shortest_text(v.number); break;
        case JsonKind::String: out += flrt::json_quoted(v.text); break;
        case JsonKind::Array:
            out += '[';
            for (std::size_t k = 0; k < v.items.size(); ++k) {
                if (k) out += ',';
                dump(v.items[k], out);
            }
            out += ']';
            break;
        case JsonKind::Object:
            out += '{';
            for (std::size_t k = 0; k < v.members.size(); ++k) {
                if (k) out += ',';
                out += flrt::json_quoted(v.members[k].name) + ":";
                dump(v.members[k].value, out);
            }
            out += '}';
            break;
    }
}

std::string dumped(const JsonValue& v)
{
    std::string out;
    dump(v, out);
    return out;
}

bool truthy(const JsonValue* v)
{
    return v && ((v->kind == JsonKind::Bool && v->boolean) || (v->kind == JsonKind::Number && v->number != 0) || (v->kind == JsonKind::String && !v->text.empty()));
}

// Le nom de la valeur d'une énumération d'après son entier ; « unknown » pour celle qu'elle n'a pas.
std::string enumName(const TypeDef* t, const JsonValue* v, bool mark)
{
    if (!t) return std::string();
    if (!v || v->kind == JsonKind::Null) return t->values.empty() ? std::string() : t->values.front().name;
    const double n = numberOr(v, std::nan(""));
    for (const TypeValue& value : t->values)
        if (value.value == n) return value.name;
    return mark ? "? (" + (std::isnan(n) ? std::string("?") : jsNumber(n)) + ")" : std::string();
}

std::string replaced(std::string s, char from, const char* to)
{
    std::string out;
    for (const char ch : s) {
        if (ch == from) out += to;
        else out += ch;
    }
    return out;
}

// Une chaîne à saisir entre guillemets : vide, des espaces au bord, un « = » (pour une clé), un guillemet au début, une fin
// de ligne. Sinon, telle quelle.
std::string quotedIf(const std::string& s, bool isKey)
{
    const bool needs = s.empty() || trimmed(s) != s || (isKey && s.find('=') != std::string::npos) || s[0] == '"' || s.find('\n') != std::string::npos ||
                       s.find('\r') != std::string::npos;
    return needs ? flrt::json_quoted(s) : s;
}

std::string valueText(const Types& types, const std::string& type, const JsonValue* value, const std::string& intBase);

// Les entrées d'un dictionnaire dans l'ordre où le programme les range : des entiers croissants, des chaînes dans l'ordre
// de leurs octets.
std::vector<const flrt::JsonMember*> sortedEntries(const std::string& key, const JsonValue* value)
{
    std::vector<const flrt::JsonMember*> entries;
    if (!value || value->kind != JsonKind::Object) return entries;
    for (const flrt::JsonMember& m : value->members) entries.push_back(&m);
    if (isIntBase(key)) {
        const auto whole = [](const std::string& k, double& n) {
            const std::size_t from = !k.empty() && k[0] == '-' ? 1 : 0;
            if (k.size() <= from || k.find_first_not_of("0123456789", from) != std::string::npos) return false;
            n = std::strtod(k.c_str(), nullptr);
            return true;
        };
        std::stable_sort(entries.begin(), entries.end(), [&](const flrt::JsonMember* a, const flrt::JsonMember* b) {
            double x = 0;
            double y = 0;
            const bool hasX = whole(a->name, x);
            const bool hasY = whole(b->name, y);
            if (!hasX || !hasY) return hasX && !hasY;
            return x < y;
        });
    } else {
        std::stable_sort(entries.begin(), entries.end(), [](const flrt::JsonMember* a, const flrt::JsonMember* b) { return a->name < b->name; });
    }
    return entries;
}

// Le texte de saisie d'une valeur, celui que parseValue relit : « 2.5 », « 1; 2.5; 4 », « 0x0FFF » (types.js, valueText).
std::string valueText(const Types& types, const std::string& type, const JsonValue* value, const std::string& intBase)
{
    const Split s = splitType(type);
    if (s.base == "mat") return valueText(types, "f64[][]", value, std::string());
    if (s.base == "image" || s.base == "sound" || isClusterBase(types, s.base)) return std::string();
    IntKind kind;
    if (s.base == "dict") {
        std::string out;
        IntKind keyKind;
        const bool intKey = intKind(s.key, keyKind);
        const std::string itemBase = splitType(s.item).base;
        for (const flrt::JsonMember* entry : sortedEntries(s.key, value)) {
            if (!out.empty()) out += '\n';
            if (intKey) {
                JsonValue k;
                k.kind = JsonKind::String;
                k.text = entry->name;
                out += wholeText(wholeOf(&k), intBase, keyKind);
            } else out += quotedIf(entry->name, true);
            out += " = ";
            if (itemBase == "string") out += quotedIf(entry->value.kind == JsonKind::String ? entry->value.text : std::string(), false);
            else out += valueText(types, s.item, &entry->value, std::string());
        }
        return out;
    }
    const TypeDef* named = typeNamed(types, s.base);
    const auto scalar = [&](const JsonValue* v) -> std::string {
        if (s.base == "string") return v && v->kind == JsonKind::String ? v->text : std::string();
        if (s.base == "bool") return truthy(v) ? "vrai" : "faux";
        if (intKind(s.base, kind)) return wholeText(wholeOf(v), intBase, kind);
        if (s.base == "c64") return complexText(v);
        if (named) return enumName(named, v, true);
        const double n = numberOr(v, 0);
        return jsNumber(std::isfinite(n) ? n : 0);
    };
    if (s.rank == 0) return scalar(value);
    static const std::vector<JsonValue> kNone;
    const std::vector<JsonValue>& items = value && value->kind == JsonKind::Array ? value->items : kNone;
    std::string out;
    if (s.rank > 1) {
        const std::string row = makeType(s.base, s.rank - 1);
        for (std::size_t k = 0; k < items.size(); ++k) {
            if (k) out += '\n';
            out += valueText(types, row, &items[k], intBase);
        }
        return out;
    }
    for (std::size_t k = 0; k < items.size(); ++k) {
        const JsonValue* v = &items[k];
        if (s.base == "string") {
            if (k) out += '\n';
            out += replaced(v->kind == JsonKind::String ? v->text : std::string(), '\n', " ");
            continue;
        }
        if (k) out += "; ";
        if (s.base == "bool") out += truthy(v) ? "V" : "F";
        else out += scalar(v);
    }
    return out;
}

// Un nombre écrit à la française, deux décimales au plus : la durée d'un son.
std::string frenchNumber(double n)
{
    std::string s = fixedText(n, 2);
    while (!s.empty() && s.back() == '0') s.pop_back();
    if (!s.empty() && s.back() == '.') s.pop_back();
    return replaced(s, '.', ",");
}

// Une valeur écrite pour être lue : celle d'un indicateur, d'un champ au repos (elements.js, shownText). intBase : la
// base dans laquelle ses entiers s'écrivent.
std::string shownText(const Types& types, const std::string& type, const JsonValue* value, const JsonValue* props, const std::string& intBase)
{
    const Split s = splitType(type);
    if (type == "image") {
        const double w = value && value->kind == JsonKind::Object ? numberOf(*value, "w", 0) : 0;
        const double h = value && value->kind == JsonKind::Object ? numberOf(*value, "h", 0) : 0;
        return w > 0 ? "image " + jsNumber(w) + " × " + jsNumber(h) : std::string("image vide");
    }
    if (type == "sound") {
        const double n = value && value->kind == JsonKind::Object ? numberOf(*value, "n", 0) : 0;
        if (!(n > 0)) return "son vide";
        const double fe = numberOf(*value, "fe", 0);
        const double voices = numberOf(*value, "voies", 0);
        return "son de " + frenchNumber(fe > 0 ? n / fe : 0) + " s, " + jsNumber(fe) + " Hz, " + (voices == 1 ? std::string("mono") : voices == 2 ? std::string("stéréo") : jsNumber(voices) + " voies");
    }
    if (s.rank == 0 && s.base == "string" && value && value->kind == JsonKind::Object) {
        // Des octets qui ne sont pas du texte : en hexadécimal.
        const std::string hex = textOf(*value, "hex");
        std::string out = "octets : ";
        for (std::size_t k = 0; k < hex.size(); ++k) {
            if (k > 0 && k % 2 == 0) out += ' ';
            out += hex[k] >= 'a' && hex[k] <= 'f' ? static_cast<char>(hex[k] - 'a' + 'A') : hex[k];
        }
        return out;
    }
    if (s.rank == 0 && isFloatBase(s.base)) return floatShown(numberOr(value, std::nan("")), props);
    IntKind kind;
    if (s.rank == 0 && intKind(s.base, kind)) return wholeText(wholeOf(value), intBase, kind);
    if (isScalarCluster(types, type)) return std::string();
    if (!isEditable(types, type)) {
        if (s.rank == 0) return std::string();
        const std::size_t count = value && value->kind == JsonKind::Array ? value->items.size() : 0;
        return "tableau de " + std::to_string(count) + (count > 1 ? " éléments" : " élément");
    }
    return valueText(types, type, value, intBase);
}

// Une valeur sur une ligne, pour la liste d'un tableau : un cluster par le nom de ses champs, une énumération par le nom
// de sa valeur (elements.js, lineText). most : ce qu'on en montrera au plus, en octets — un tableau n'est pas écrit au-delà.
std::string lineText(const Types& types, const std::string& type, const JsonValue* x, const JsonValue* props, const std::string& intBase, std::size_t most = std::string::npos)
{
    const Split s = splitType(type);
    if (s.base == "dict") return isEditable(types, type) ? replaced(valueText(types, type, x, std::string()), '\n', " ; ") : std::string("dictionnaire");
    if (s.rank > 0) {
        std::string out = "[";
        if (x && x->kind == JsonKind::Array) {
            for (std::size_t k = 0; k < x->items.size() && out.size() <= most; ++k) out += (k ? ", " : "") + lineText(types, makeType(s.base, s.rank - 1), &x->items[k], props, intBase, most);
        }
        return out + "]";
    }
    if (const TypeDef* named = typeNamed(types, s.base)) {
        if (named->kind == "enum") return enumName(named, x, false);
        std::string out = "{";
        bool first = true;
        for (const TypeField& f : named->fields) {
            out += (first ? "" : ", ") + f.name + ": " + lineText(types, f.type, x && x->kind == JsonKind::Object ? member(*x, f.id) : nullptr, nullptr, std::string());
            first = false;
        }
        return out + "}";
    }
    if (type == "bool") return truthy(x) ? "vrai" : "faux";
    if (type == "c64") return complexText(x);
    if (type == "string" && x && x->kind == JsonKind::String) return x->text;
    return shownText(types, type, x, props, intBase);
}

// --- Lire une valeur saisie : le texte qu'un emplacement lit (types.js, parseValue) ----------------------------------

bool parseScalar(const Types& types, const std::string& base, const std::string& text, std::string& wire)
{
    if (base == "string") {
        wire = flrt::json_quoted(text);
        return true;
    }
    if (base == "c64") {
        double re = 0;
        double im = 0;
        if (!parseComplex(text, re, im)) return false;
        wire = "[" + floatWire(re) + "," + floatWire(im) + "]";
        return true;
    }
    const std::string word = trimmed(text);
    if (base == "bool") {
        const std::string k = lowered(word);
        if (k == "v" || k == "vrai" || k == "true" || k == "t" || k == "oui" || k == "1") wire = "true";
        else if (k == "f" || k == "faux" || k == "false" || k == "non" || k == "0") wire = "false";
        else return false;
        return true;
    }
    if (const TypeDef* named = typeNamed(types, base)) {
        // Une énumération se saisit par le nom de l'une de ses valeurs.
        if (named->kind != "enum") return false;
        for (const TypeValue& value : named->values) {
            if (value.name != word) continue;
            wire = jsNumber(value.value);
            return true;
        }
        return false;
    }
    IntKind kind;
    const bool whole = intKind(base, kind);
    if (whole) {
        // 0x1F, 0b0101_1010, -0x10 : comme dans le programme. Un nombre à virgule s'arrondit, plus bas.
        Whole value;
        if (parseInteger(word, kind, value)) {
            wire = wholeWire(value);
            return true;
        }
        const std::size_t at = !word.empty() && (word[0] == '+' || word[0] == '-') ? 1 : 0;
        if (word.size() > at + 1 && word[at] == '0' && (word[at + 1] == 'x' || word[at + 1] == 'X' || word[at + 1] == 'b' || word[at + 1] == 'B')) return false;
    }
    double n = 0;
    if (!parseFloat(word, n)) return false;
    wire = whole ? wholeWire(clampWhole(kind, n)) : floatWire(n);
    return true;
}

// Où finit la chaîne entre guillemets qui commence la ligne : l'indice qui suit son guillemet fermant ; npos s'il n'y en a pas.
std::size_t quotedEnd(const std::string& line)
{
    for (std::size_t k = 1; k < line.size(); ++k) {
        if (line[k] == '\\') ++k;
        else if (line[k] == '"') return k + 1;
    }
    return std::string::npos;
}

// Une chaîne JSON entre guillemets : sa valeur ; faux si ce n'en est pas une.
bool unquoted(const std::string& text, std::string& out)
{
    try {
        const JsonValue v = flrt::JsonReader(text).document();
        if (v.kind != JsonKind::String) return false;
        out = v.text;
        return true;
    } catch (const flrt::JsonFault&) {
        return false;
    }
}

// Les entrées saisies d'un dictionnaire : une par ligne, « clé = valeur » ; une ligne vide ne compte pas.
bool parseDict(const Types& types, const std::string& type, const std::string& text, std::string& wire)
{
    const Split s = splitType(type);
    const std::string valueBase = splitType(s.item).base;
    IntKind keyKind;
    const bool intKey = intKind(s.key, keyKind);
    std::set<std::string> seen;
    std::string out = "{";
    std::size_t at = 0;
    while (at <= text.size()) {
        const std::size_t end = (std::min)(text.find('\n', at), text.size());
        const std::string line = trimmed(text.substr(at, end - at));
        at = end + 1;
        if (line.empty()) continue;
        std::string k;
        std::string rest;
        if (line[0] == '"') {
            const std::size_t close = quotedEnd(line);
            if (close == std::string::npos || !unquoted(line.substr(0, close), k)) return false;
            rest = line.substr(close);
            std::size_t skip = 0;
            while (skip < rest.size() && (rest[skip] == ' ' || rest[skip] == '\t')) ++skip;
            if (skip >= rest.size() || rest[skip] != '=') return false;
            rest.erase(0, skip + 1);
        } else {
            const std::size_t eq = line.find('=');
            if (eq == std::string::npos) return false;
            k = trimmed(line.substr(0, eq));
            rest = line.substr(eq + 1);
        }
        if (intKey) {
            Whole key;
            if (!parseInteger(k, keyKind, key)) return false;
            k = (key.negative && key.magnitude != 0 ? "-" : "") + std::to_string(key.magnitude);
        }
        if (!seen.insert(k).second) return false;
        const std::string v = trimmed(rest);
        std::string value;
        if (valueBase == "string") {
            std::string plain = v;
            if (!v.empty() && v[0] == '"') unquoted(v, plain);
            value = flrt::json_quoted(plain);
        } else if (!parseScalar(types, valueBase, v, value)) return false;
        if (out.size() > 1) out += ',';
        out += flrt::json_quoted(k) + ":" + value;
    }
    wire = out + "}";
    return true;
}

// Lit une valeur saisie : faux si le texte ne convient pas au type.
bool parseValue(const Types& types, const std::string& type, const std::string& text, std::string& wire)
{
    const Split s = splitType(type);
    if (s.base == "mat") {
        // Une rangée par ligne, toutes de même longueur.
        if (!parseValue(types, "f64[][]", text, wire)) return false;
        const JsonValue rows = flrt::JsonReader(wire).document();
        for (const JsonValue& row : rows.items)
            if (row.items.size() != rows.items.front().items.size()) return false;
        return true;
    }
    if (s.base == "dict") return isWritableDict(type) && parseDict(types, type, text, wire);
    if (s.rank == 0) return parseScalar(types, s.base, text, wire);
    if (!isEditable(types, type)) return false;
    std::string source;
    for (const char ch : text)
        if (ch != '\r') source += ch;
    const bool named = isEnumBase(types, s.base);   // les noms d'une énumération peuvent contenir des espaces : seul le point-virgule les sépare
    const auto row = [&](const std::string& line, std::string& out) {
        out = "[";
        std::size_t k = 0;
        while (k <= line.size()) {
            std::size_t end = k;
            while (end < line.size() && line[end] != ';' && (named || (line[end] != ' ' && line[end] != '\t' && line[end] != '\n'))) ++end;
            const std::string word = trimmed(line.substr(k, end - k));
            k = end + 1;
            if (word.empty()) continue;
            std::string item;
            if (!parseScalar(types, s.base, word, item)) return false;
            if (out.size() > 1) out += ',';
            out += item;
        }
        out += "]";
        return true;
    };
    if (s.rank > 1) {
        std::string out = "[";
        std::size_t at = 0;
        while (at <= source.size()) {
            const std::size_t end = (std::min)(source.find('\n', at), source.size());
            const std::string line = source.substr(at, end - at);
            at = end + 1;
            if (trimmed(line).empty()) continue;
            std::string items;
            if (!row(line, items)) return false;
            if (out.size() > 1) out += ',';
            out += items;
        }
        wire = out + "]";
        return true;
    }
    if (s.base == "string") {
        std::string out = "[";
        if (!source.empty()) {
            std::size_t at = 0;
            while (at <= source.size()) {
                const std::size_t end = (std::min)(source.find('\n', at), source.size());
                if (out.size() > 1) out += ',';
                out += flrt::json_quoted(source.substr(at, end - at));
                at = end + 1;
            }
        }
        wire = out + "]";
        return true;
    }
    return row(named ? replaced(source, '\n', ";") : source, wire);
}

// La valeur de départ d'un type, telle qu'elle voyage : 0, faux, un texte vide, un tableau vide ; la première valeur d'une
// énumération ; pour un cluster, celles de ses champs.
std::string defaultWire(const Types& types, const std::string& type, int depth = 0)
{
    const Split s = splitType(type);
    if (s.base == "dict") return "{}";
    if (s.rank > 0 || s.base == "mat") return "[]";
    if (const TypeDef* named = typeNamed(types, s.base)) {
        if (named->kind == "enum") return named->values.empty() ? std::string("0") : jsNumber(named->values.front().value);
        std::string out = "{";
        if (depth < 16) {
            for (const TypeField& f : named->fields) {
                if (!onPanel(types, f.type)) continue;
                if (out.size() > 1) out += ',';
                out += flrt::json_quoted(f.id) + ":" + (f.hasInitial && !isScalarCluster(types, f.type) ? dumped(f.initial) : defaultWire(types, f.type, depth + 1));
            }
        }
        return out + "}";
    }
    if (s.base == "bool") return "false";
    if (s.base == "string") return "\"\"";
    if (s.base == "c64") return "[0,0]";
    if (s.base == "image" || s.base == "sound") return "null";
    return "0";
}

JsonValue jsonOf(const std::string& text)
{
    try {
        return flrt::JsonReader(text).document();
    } catch (const flrt::JsonFault&) {
        return JsonValue();
    }
}

// ----------------------------------------------------------------------------------------------------------------------
// L'échelle d'un élément gradué : une barre, un réservoir, un thermomètre, un cadran, un bouton rotatif (web/js/scale.js)
// ----------------------------------------------------------------------------------------------------------------------
//
// Ses bornes, ses graduations, ses zones de couleur, la place d'une valeur le long d'une barre ou sur l'arc d'un cadran :
// les calculs de la page, repris un à un. Là où scale.js change, ceci change avec lui : tests/test_vue_bureau.py demande à
// scale.js, sous Node, ce que la fenêtre doit trouver.

// Math.round : à l'entier le plus proche, une moitié vers le haut (-2,5 donne -2).
double jsRound(double x)
{
    const double below = std::floor(x);
    return x - below >= 0.5 ? below + 1 : below;
}

// Number(v.toPrecision(12)) : un pas se compte en décimal — 51 pas de 0,05 font 2,55, pas 2,5500000000000003.
double twelveDigits(double v)
{
    if (!std::isfinite(v)) return v;
    char buf[40];
    std::snprintf(buf, sizeof buf, "%.12g", v);
    return std::strtod(buf, nullptr);
}

// Un nombre réglé dans une fiche, ou rien (numberOf) : un nombre fini, ou un texte qui en écrit un. Faux pour une clé
// absente ou vide, un texte qui n'est pas un nombre, un nombre qui n'est pas fini ; « out » garde alors ce qu'il valait.
bool saidNumber(const JsonValue* v, double& out)
{
    if (!v) return false;
    double n = 0;
    if (v->kind == JsonKind::Number) n = v->number;
    else if (v->kind == JsonKind::String) {
        const std::string word = trimmed(v->text);
        std::size_t at = 0;
        if (at < word.size() && (word[at] == '+' || word[at] == '-')) ++at;
        const std::size_t end = numberEnd(word, at);
        if (end == at || end != word.size() || word.find(',') != std::string::npos) return false;
        n = std::strtod(word.c_str(), nullptr);
    } else return false;
    if (!std::isfinite(n)) return false;
    out = n;
    return true;
}

// Les bornes d'une échelle : celles qu'on a réglées (« min », « max ») ; sans bas, 0 ; sans haut, 100 — ou 100 de plus que
// le bas, quand il est au-dessus. flat : le haut n'est pas au-dessus du bas, et rien ne s'y mesure.
struct Range {
    double from = 0;
    double to = 100;
    bool flat = false;
};

Range rangeOf(const JsonValue& props)
{
    Range r;
    saidNumber(member(props, "min"), r.from);
    r.to = r.from < 100 ? 100 : r.from + 100;
    saidNumber(member(props, "max"), r.to);
    r.flat = !(r.to > r.from);
    return r;
}

// La part de l'échelle qu'une valeur atteint, de 0 à 1 ; 0 pour ce qui n'est pas un nombre.
double partOf(const Range& r, double n)
{
    if (r.flat || !std::isfinite(n)) return 0;
    return (std::min)(1.0, (std::max)(0.0, (n - r.from) / (r.to - r.from)));
}

// Une valeur ramenée dans les bornes, et à un pas compté depuis le bas ; entière, pour une variable entière.
double stepped(const Range& r, double value, double step, bool integer)
{
    const auto bound = [&](double v) { return (std::min)(r.to, (std::max)(r.from, v)); };
    double v = bound(std::isnan(value) ? 0 : value);
    if (step > 0) v = bound(r.from + jsRound((v - r.from) / step) * step);
    return integer ? jsRound(v) : twelveDigits(v);
}

// Un pas « rond » : 1, 2, 2,5 ou 5 fois une puissance de dix.
bool roundStep(double step)
{
    if (!(step > 0) || !std::isfinite(step)) return false;
    double m = step / std::pow(10.0, std::floor(std::log10(step)));
    if (m >= 9.999999) m /= 10;
    else if (m < 1) m *= 10;
    for (const double x : {1.0, 2.0, 2.5, 5.0})
        if (std::fabs(m - x) < 1e-9) return true;
    return false;
}

bool nearWhole(double x) { return std::fabs(x - jsRound(x)) < 1e-9; }

// Le nombre de divisions d'une échelle quand on ne le dit pas : parmi 5, 4, 6, 3 et 2, la première qui donne un pas rond
// et des graduations qui en sont des multiples ; à défaut la première qui donne un pas rond ; à défaut 4. integer : les
// valeurs sont entières, et un pas l'est aussi tant que l'échelle s'y prête ; faute de pas rond, une division par unité
// jusqu'à dix unités, sinon la première qui tombe sur des entiers (divisionsOf).
int divisionsOf(const Range& r, bool integer)
{
    const double span = r.to - r.from;
    static const int kTries[] = {5, 4, 6, 3, 2};
    const bool whole = integer && nearWhole(r.from) && nearWhole(span);
    const auto fits = [&](int n) { return roundStep(span / n) && (!whole || nearWhole(span / n)); };
    for (const int n : kTries)
        if (fits(n) && nearWhole(r.from / (span / n))) return n;
    for (const int n : kTries)
        if (fits(n)) return n;
    if (whole) {
        if (span <= 10) return static_cast<int>(jsRound(span));
        for (const int n : kTries)
            if (nearWhole(span / n)) return n;
    }
    return 4;
}

// En combien de parts de petits traits partagent un pas : 5, 4 ou 2, la première qui donne un pas rond — et entier, pour
// des valeurs entières. À défaut 5 ; aucun petit trait entre des entiers qui se suivent.
int subdivisions(double step, bool integer)
{
    for (const int parts : {5, 4, 2})
        if (roundStep(step / parts) && (!integer || nearWhole(step / parts))) return parts;
    return integer ? 1 : 5;
}

// Les graduations d'une échelle : les valeurs des grands traits, les deux bouts compris ; celles des petits traits ; l'écart
// entre deux grands traits. Une échelle plate n'en a pas.
struct Marks {
    std::vector<double> major;
    std::vector<double> minor;
    double step = 0;
};

// count : le nombre de divisions voulu, de 1 à 50 ; autre chose : au mieux (ticksOf).
Marks marksOf(const Range& r, double count, bool integer)
{
    Marks t;
    if (r.flat) return t;
    const int n = count == std::floor(count) && count >= 1 && count <= 50 ? static_cast<int>(count) : divisionsOf(r, integer);
    if (n < 1) {
        // Une étendue d'un milliardième sur une variable entière : la page n'y trace que le haut.
        t.major.push_back(r.to);
        t.step = HUGE_VAL;
        return t;
    }
    t.step = (r.to - r.from) / n;
    for (int k = 0; k <= n; ++k) t.major.push_back(k == n ? r.to : r.from + k * t.step);
    const int parts = subdivisions(t.step, integer);
    for (int k = 0; k < n; ++k)
        for (int j = 1; j < parts; ++j) t.minor.push_back(r.from + (k + static_cast<double>(j) / parts) * t.step);
    return t;
}

// Le nombre de divisions qu'un élément demande (« ticks ») : Math.round(Number(ticks)), ou 0.
double saidDivisions(const JsonValue& props)
{
    double n = 0;
    return saidNumber(member(props, "ticks"), n) ? jsRound(n) : 0;
}

// Une graduation écrite : avec trois chiffres significatifs du pas, sans zéro de trop — 0, 13.8, 27.5, 41.3, 55 (tickText).
std::string markText(double value, double step)
{
    if (!std::isfinite(value)) return std::string();
    const int size = std::fabs(step) > 0 && std::isfinite(step) ? static_cast<int>(std::floor(std::log10(std::fabs(step)))) : 0;
    std::string text = fixedText(value, (std::min)(12, (std::max)(0, 2 - size)));
    if (text.find('.') != std::string::npos) {
        while (!text.empty() && text.back() == '0') text.pop_back();
        if (!text.empty() && text.back() == '.') text.pop_back();
    }
    return text == "-0" ? std::string("0") : text;
}

// Les zones de couleur d'une échelle (« zones » : [{ from, color }]) : chacune commence à « from » et va jusqu'à la
// suivante, la dernière jusqu'en haut ; sous la première, l'élément garde sa couleur. Rangées et bornées à l'échelle ; ce
// qui est mal écrit, vide ou hors de l'échelle est écarté ; de deux zones qui commencent au même endroit, la dernière
// écrite l'emporte (zonesOf).
struct Zone {
    double from = 0;
    double to = 0;
    ImU32 color = 0;
};

std::vector<Zone> zonesOf(const Palette& c, const JsonValue& props, const Range& r)
{
    std::vector<Zone> out;
    const JsonValue* said = member(props, "zones");
    if (r.flat || !said || said->kind != JsonKind::Array) return out;
    std::vector<Zone> list;
    for (const JsonValue& z : said->items) {
        if (z.kind != JsonKind::Object) continue;
        Zone zone;
        const JsonValue* color = member(z, "color");
        if (!saidNumber(member(z, "from"), zone.from) || !color || color->kind != JsonKind::String || !saidColor(c, color->text, zone.color)) continue;
        if (zone.from < r.to) list.push_back(zone);
    }
    std::stable_sort(list.begin(), list.end(), [](const Zone& a, const Zone& b) { return a.from < b.from; });
    for (std::size_t k = 0; k < list.size(); ++k) {
        const double from = (std::max)(r.from, list[k].from);
        const double to = k + 1 < list.size() ? (std::min)(r.to, (std::max)(from, list[k + 1].from)) : r.to;
        if (to > from) out.push_back({from, to, list[k].color});
    }
    return out;
}

// La couleur d'une valeur d'après les zones de son échelle : celle de la zone où elle tombe ; faux s'il n'y en a pas, et
// « color » garde ce qu'il valait (zoneAt).
bool zoneAt(const std::vector<Zone>& zones, double n, ImU32& color)
{
    bool found = false;
    if (!std::isfinite(n)) return false;
    for (const Zone& z : zones) {
        if (n < z.from) continue;
        color = z.color;
        found = true;
    }
    return found;
}

// L'arc d'un cadran s'ouvre vers le bas : il tourne de 240°, de -120° à +120° autour du haut, dans le sens des aiguilles
// d'une montre. L'angle d'une part de l'échelle, en degrés : 0 vers le haut (angleOf).
constexpr double kSweep = 240;

double angleOf(double part) { return (part - 0.5) * kSweep; }

// ----------------------------------------------------------------------------------------------------------------------
// L'état de la fenêtre
// ----------------------------------------------------------------------------------------------------------------------

// Ce que la fenêtre garde d'un indicateur tracé : ses écritures, une par point du graphe déroulant.
struct Trail {
    std::vector<double> n;      // le rang de l'écriture
    std::vector<double> t;      // son instant, en secondes
    std::vector<double> v;      // sa valeur
    std::uint64_t count = 0;
    std::uint64_t seen = 0;
    std::size_t limit = kTrail;
    double from = 0;            // l'instant d'où son temps repart : celui où le diagramme l'a effacée
};

struct Shown {
    JsonValue value;            // la dernière valeur lue ; avant, sa valeur de départ
    bool has = false;           // le programme l'a dite
    unsigned turn = 0;          // … tant de fois : qui en tire quelque chose de long ne le refait que si elle change
    Trail trail;
    Picture picture;            // d'une image, ses pixels : sa valeur ne dit que sa taille
};

// Ce qu'une partie d'élément qui se règle garde d'une image à la suivante : un bouton, un champ, une glissière.
struct Part {
    std::string text;           // la saisie en cours
    std::string known;          // la valeur que le champ connaît : la dernière que le programme lui a donnée, ou qu'il a donnée
    bool active = false;        // le champ a le clavier
    bool typing = false;        // … et ce qu'on y tape n'est pas encore pris
    std::string start;          // … le texte qu'il montrait quand on a commencé de taper
    bool invalid = false;       // ce qui y est écrit ne convient pas
    bool down = false;          // un bouton tenu
    bool byKey = false;         // … par le clavier
    bool on = false;            // ce qu'un booléen montre
    double number = 0;          // ce qu'une glissière, un bouton rotatif montrent pendant qu'on les tire
    bool dragging = false;
    double before = 0;          // … et ce qu'un bouton rotatif valait quand on l'a pris
    bool open = false;          // une liste déroulante dépliée
    int row = 0;                // … et la ligne que le clavier y désigne
    float scroll = 0;           // ce qu'une liste doit défiler à sa prochaine image
    std::string refusal;        // pourquoi le programme a refusé son dernier réglage
};

// Ce qu'un graphe garde : son zoom, ses courbes cachées, le rectangle qu'on y tire.
struct PlotView {
    std::set<std::size_t> hidden;
    bool zoomed = false;
    double xa = 0;
    double xb = 1;
    double ya = 0;
    double yb = 1;
    bool dragging = false;
    float x0 = 0;
    float y0 = 0;
    float x1 = 0;
    float y1 = 0;
    std::string kind;
};

// Un arrêt de la touche Tab : ce qui prend le clavier dans la fenêtre.
struct Stop {
    std::string key;
    int rank = 0;
    bool text = false;          // un champ de saisie : c'est Dear ImGui qui lui donne le clavier
};

struct Texture {
    SDL_Texture* texture = nullptr;
    float w = 0;
    float h = 0;
    SDL_Texture* grey = nullptr;   // la même sans couleur, pour l'élément grisé : faite la première fois qu'il en faut une
    bool greyTried = false;
};

// L'image d'une variable, telle qu'un élément la montre : donnée à la carte graphique quand le programme la change, ou quand son
// cadre en demande une moins réduite.
struct Canvas {
    SDL_Texture* texture = nullptr;
    int w = 0;                                // sa taille à elle
    int h = 0;
    std::shared_ptr<const std::uint8_t> of;   // les pixels dont elle vient
    int by = 0;                               // … de combien ils sont réduits
    bool grey = false;                        // sans couleur, pour un élément grisé
    long long made = 0;                       // combien de fois elle a été refaite : l'image qui ne change pas ne coûte rien
};

// Ce que montrent des onglets : comme l'écran d'une vue (State, plus bas), pour chacun.
struct Paged {
    std::size_t page = 0;       // l'onglet qu'on voit
    std::size_t next = 0;       // celui qu'on verra à l'image suivante
    bool leaving = false;       // … : cette image est la dernière de celui qu'on voit
    bool open = true;           // la fenêtre en change d'elle-même ; faux : seul le diagramme le fait
    bool told = false;          // leur variable a dit une première fois ce qu'elle vaut
    std::string value;          // ce qu'elle valait à la dernière lecture
};

// Une touche frappée, à dire au programme : son nom, et le numéro du premier geste qui la suit. Dear ImGui les compte, et
// en étale sur plusieurs images ce qui lui arrive d'un coup.
struct Typed {
    std::string key;
    ImU32 next = 0;
};
// Ce qu'on vient de faire dans un tableur, dans un arbre, à dire au programme : cet élément, son rang dans la vue ; et ses
// gestes, tous de la même sorte — un collage change plusieurs cases (panel_events.h, « case changée »).
struct Doing {
    int rank = -1;
    std::vector<Gesture> gestures;
};

// Ce qu'un tableur garde d'une image à la suivante (web/js/table.js) : la case choisie, la saisie en cours, ce que la souris
// tire, les largeurs qu'elle a données, son défilement.
struct TableView {
    std::map<std::string, double> widths;   // les largeurs tirées à la souris, par identifiant de colonne
    // La case choisie, et l'autre coin de ce qu'on a choisi avec elle ; whole : 1, des lignes entières ; 2, des colonnes entières.
    std::ptrdiff_t r = -1;
    std::ptrdiff_t c = 0;
    std::ptrdiff_t r2 = -1;
    std::ptrdiff_t c2 = 0;
    int whole = 0;
    // Où l'utilisateur est allé en dernier, et ce que le programme en sait (keep) : ce qui est entier, la ligne, la colonne.
    using Spot = std::array<std::ptrdiff_t, 3>;
    Spot kept{-1, -1, -1};
    Spot known{-1, -1, -1};
    // La saisie posée sur une case : sa ligne — dans un dictionnaire, celle de sa clé —, sa colonne par son identifiant.
    bool editing = false;
    std::ptrdiff_t er = 0;
    std::string ekey;
    std::string ecol;
    std::string before;                     // ce que la case disait quand on l'a ouverte
    std::string text;                       // ce qu'on y écrit
    bool quick = false;                     // on a commencé à taper sur la case : les flèches valident
    bool fresh = false;                     // elle s'ouvre : Dear ImGui lui donne le clavier à sa première image
    bool newline = false;                   // Alt+Entrée vient d'y demander une ligne de plus
    std::string refusal;                    // pourquoi la case ne prend pas ce qui y est écrit
    bool list = false;                      // celle d'une énumération : une liste dépliée
    int row = 0;                            // … et la ligne que le clavier y désigne
    // Ce que la souris tient : une case, des lignes, des colonnes qu'on choisit en glissant, le bord d'une colonne ; un bouton.
    // Pan : un doigt, qui fait défiler.
    enum class Drag { None, Cell, Row, Column, Edge, Pan };
    Drag drag = Drag::None;
    std::string dragColumn;                 // … le bord de cette colonne
    float dragX = 0;                        // … pris là
    double dragW = 0;                       // … quand elle avait cette largeur
    int armed = 0;                          // … le bouton (TableFrame::On), sa ligne, sa colonne
    std::ptrdiff_t armedR = -1;
    std::ptrdiff_t armedC = -1;
    std::string edge;                       // la colonne dont le bord vient d'être pris : le reprendre aussitôt lui rend sa largeur
    double edgeAt = 0;
    std::string note;                       // ce qu'un collage a laissé de côté, dit un moment
    double noteUntil = 0;
    float sx = 0;                           // son défilement, en pixels de la fenêtre
    float sy = 0;
    float k = 0;                            // … à cette échelle
    bool atEnd = true;                      // sa dernière ligne était en vue
    std::size_t lines = 0;                  // … et elle en avait tant
    bool focused = false;                   // il avait le clavier
    // Pour les essais : ses colonnes, en JSON ; les lignes dessinées, de la première à la dernière.
    std::string told;
    std::pair<std::ptrdiff_t, std::ptrdiff_t> drawn{0, -1};
};

// Une branche d'un arbre (web/js/tree.js) : le nom que le diagramme en lit, ce qu'on en montre, et ses propres branches.
struct Branch {
    std::string id;
    std::string title;
    bool open = false;                      // ouverte au départ
    bool dimmed = false;                    // elle ne se choisit pas
    std::vector<Branch> items;
};

// Ce qu'un arbre garde d'une image à la suivante.
struct TreeView {
    std::vector<Branch> branches;
    std::string from;                       // d'où elles viennent : on ne les relit que si cela change
    std::map<std::string, bool> turned;     // les branches qu'on a ouvertes ou refermées
    std::string at;                         // la branche que désigne le clavier ; vide : aucune
    std::string revealed;                   // la valeur jusqu'à laquelle il s'est ouvert
    std::string armed;                      // la branche que la souris tient
    bool armedMark = false;                 // … par son repère, qui l'ouvre et la referme
    bool panned = false;                    // un doigt le fait défiler
    float sx = 0;                           // son défilement, en pixels de la fenêtre
    float sy = 0;
    float k = 0;                            // … à cette échelle
    bool focused = false;                   // il avait le clavier
    std::string told;                       // pour les essais : ses lignes, en JSON
};

// Un fil qui fait ce que la fenêtre ne peut pas attendre : lire un dossier, qui est peut-être sur un lecteur du réseau qui ne répond
// plus ; tenir ouverte la boîte des fichiers du système. Il ne fait qu'une chose à la fois ; une demande remplace celle qu'il n'a pas
// encore commencée. Il n'est ni joint ni détruit : la fenêtre se ferme sans l'attendre, et il finit avec le programme.
class Errand {
public:
    void ask(std::function<void()> job);

private:
    struct Desk {
        std::mutex mu;
        std::condition_variable news;
        std::function<void()> job;          // ce qu'il a à faire ; vide : rien
        std::thread* thread = nullptr;
    };
    Desk* desk_ = nullptr;
};

// Un dossier lu, du fil qui l'a lu à celui de la fenêtre.
struct DiskMail {
    std::mutex mu;
    int ask = 0;                            // le numéro de la demande à laquelle il répond ; 0 : rien de nouveau
    fl::disk::Listing listing;
};

// Ce qu'un explorateur de fichiers garde d'une image à la suivante (web/js/files.js, createFiles).
struct FilesView {
    // Ce qu'il attend du disque : le dossier de départ ; un dossier où l'on va ; celui où mène la valeur ; le même, relu.
    enum class For { Nothing, Start, Go, Follow, Again };
    Errand errand;
    std::shared_ptr<DiskMail> mail = std::make_shared<DiskMail>();
    For waiting = For::Nothing;
    int asks = 0;                           // le numéro de sa dernière demande : une réponse plus ancienne ne compte plus
    Clock::time_point asked{};              // … quand
    Clock::time_point again{};              // quand relire le dossier qu'il montre
    std::string row;                        // la ligne où mettre le repère en arrivant là où l'on va
    std::string led;                        // ce que la valeur nomme dans le dossier où elle mène
    std::string from;                       // ses réglages : s'ils changent, il repart
    bool started = false;                   // le dossier de départ a été lu, ou ne se lit pas
    std::string home;                       // … son chemin, tel que le disque le dit ; vide : il ne se lit pas
    fl::disk::Listing first;                // … et ce qu'il contient
    bool seen = false;                      // il montre un dossier : listing
    bool lost = false;                      // … qui ne se lit pas : celui de départ
    fl::disk::Listing listing;
    std::vector<std::size_t> rows;          // ses lignes : leur rang dans ce dossier
    std::string trouble;                    // pourquoi le dossier demandé ne se lit pas
    std::string followed;                   // la valeur à laquelle il est déjà allé
    std::string named;                      // le chemin complet de ce qu'elle nomme : sa ligne est celle qu'on voit choisie
    std::string at;                         // la ligne que désigne le clavier, par son nom ; vide : aucune
    bool reveal = false;                    // … à montrer
    bool leads = false;                     // la valeur vient d'y mener : c'est la ligne choisie, à montrer
    std::string armed;                      // la ligne que la souris tient
    bool panned = false;                    // un doigt le fait défiler
    float sy = 0;                           // son défilement, en pixels de la fenêtre
    float k = 0;                            // … à cette échelle
    bool focused = false;                   // il avait le clavier
    std::string told;                       // pour les essais : ce qu'il montre, en JSON
};

// La boîte des fichiers du système, ouverte par le petit dossier d'un champ : ce qu'elle rend, d'un autre fil.
struct BoxMail {
    std::mutex mu;
    bool done = false;                      // elle est refermée
    fl::disk::Picked how = fl::disk::Picked::Closed;
    std::string path;
    std::string why;
    // Ce que SDL lit de nous tant que sa boîte est ouverte.
    std::vector<std::string> words;
    std::vector<SDL_DialogFileFilter> filters;
    void tell(fl::disk::Picked with, const std::string& chosen, const std::string& trouble)
    {
        const std::lock_guard<std::mutex> lock(mu);
        how = with;
        path = chosen;
        why = trouble;
        done = true;
    }
};

// Une fenêtre de plus : ouverte ou non, où elle est, qui est devant (web/js/windows.js). Une par élément de la vue, au même
// rang ; vide de sens pour ceux qui n'en sont pas.
struct Pane {
    bool open = false;          // ouverte ; on ne la voit que si celles dont elle dépend le sont aussi (popupSeen)
    bool seen = false;          // on la voit
    bool leaving = false;       // … pour la dernière image : ce qu'on y tenait est relâché, ce qu'on y saisissait est pris
    bool placed = false;        // elle a pris sa place, dans celle où elle s'affiche : elle y revient quand on la rouvre
    float x = 0;                // cette place : le coin de son cadre, en pixels du modèle
    float y = 0;
    float w = 0;                // la taille de son contenu, que l'utilisateur lui a donnée par ses bords ; 0 : celle de ses réglages
    float h = 0;
    unsigned turn = 0;          // la dernière passée devant a le plus grand
    std::string last;           // ce qui avait le clavier dans elle
    std::string back;           // ce qui l'avait quand elle s'est ouverte
    bool resized = false;       // le diagramme vient de lui écrire sa taille, sa place : une vraie fenêtre les prend
    bool moved = false;
};

struct State;

// Une notification du programme, dans un coin de la fenêtre qui avait le clavier quand elle est arrivée.
struct Card {
    std::uint64_t id = 0;
    Notice of;
    int host = kMain;
    bool seen = false;          // on l'a vue : son temps court
    bool read = false;          // le pointeur est sur elle : elle attend
    bool closed = false;        // elle s'en va à l'image suivante
    Clock::time_point until{};  // quand elle s'en va d'elle-même ; l'instant zéro : jamais
};

// Un texte replié, et la largeur où il l'a été ; deux, quand il défile : avec et sans la barre (folded).
struct Folds {
    std::string of;
    float size = 0;
    float width[2] = {-1, -1};
    std::vector<std::string> lines[2];
    std::size_t last = 1;
};

// Ce que toutes les fenêtres du programme ont en commun : la vue, ce qu'on lit et ce qu'on règle, les écrans, la boîte de
// dialogue, lesquelles sont ouvertes.
struct Common {
    Vue vue;
    std::map<std::string, Shown> shown;     // la dernière valeur lue de chaque variable, par identifiant
    std::uint64_t seen = 0;                 // la version du registre déjà lue
    bool ended = false;                     // le diagramme a fini
    int code = 0;                           // sur ce code
    std::string error;                      // sur cette erreur
    int frames = 3;                         // les images encore à dessiner avant d'attendre un événement
    std::map<std::string, Part> parts;      // par clé : « consigne », « reglages/f2 »
    std::map<std::string, PlotView> plots;
    std::map<std::string, TableView> tables;
    std::map<std::string, TreeView> trees;
    std::map<std::string, FilesView> files;
    std::shared_ptr<BoxMail> box;           // la boîte des fichiers du système, ouverte ; une seule à la fois
    std::string boxFor;                     // … pour ce champ
    int boxHost = kMain;                    // … dans cette fenêtre
    Errand boxErrand;                       // … dans ce fil, quand elle attend qu'on la referme
    std::unique_ptr<fl::frame::Server> pages;   // ce qui donne au navigateur la page d'un cadre web : ouvert à la première
    std::string pagesPlace;                 // … d'où elles viennent : les fichiers de la vue, le dossier courant
    const Desktop* desktop = nullptr;       // d'où viennent les images de la vue
    std::map<std::string, JsonValue> defaults;   // la valeur de départ d'un type, lue une fois
    std::string dots;                       // ce qui finit un texte coupé : « … », ou trois points
    std::string faces;                      // les fichiers des quatre polices, en JSON, pour les essais
    long long drawn = 0;                    // les images dessinées
    bool watched = false;                   // un essai joue la fenêtre : elle dit aussi où est chaque case d'un tableur, et tout ce qu'il montre
    Clock::time_point redrawAt{};           // quand redessiner, si rien n'arrive d'ici là (redrawIn)
    // Ce que le diagramme fait faire à un élément (les méthodes, format 52 des VI) : lu avec les valeurs, fait à l'image suivante.
    std::vector<Order> orders;
    std::map<std::string, int> scrollTo;    // la ligne à montrer, par élément ; -1 : la dernière. Elle attend qu'il se montre
    std::set<std::pair<std::string, int>> hears;   // ce que le programme attend des gestes : une cible, une sorte (panel_events.h)
    // Les écrans : ceux de la fenêtre principale.
    std::size_t screen = 0;                 // celui qu'on voit
    std::size_t screenNext = 0;             // celui qu'on verra à l'image suivante
    bool leaving = false;                   // … : cette image est la dernière de celui qu'on voit
    const Var* screenVar = nullptr;         // la variable qui le dit
    bool screenFree = true;                 // la fenêtre en change d'elle-même ; faux : seul le diagramme le fait
    bool screenTold = false;                // la variable a dit une première fois ce qu'elle vaut
    std::string screenValue;                // ce qu'elle valait à la dernière lecture
    std::vector<Paged> paged;               // les onglets : un par élément de la vue, au même rang (vide de sens pour les autres)
    // Les fenêtres de plus.
    std::vector<Pane> panes;                // une par élément de la vue, au même rang
    std::vector<int> opened;                // celles qui sont ouvertes, de la plus ancienne à la dernière
    bool floats = false;                    // la principale est en plein écran : celles qui ne dépendent d'aucune s'affichent dans elle
    std::set<int> lifted;                   // … ou le système n'a pas voulu de celles-ci
    unsigned turns = 0;                     // le dernier rang donné à une fenêtre passée devant
    bool quit = false;                      // un bouton de la fenêtre principale la ferme (« !close »)
    std::vector<State*> windows;            // les vraies fenêtres, la principale d'abord
    int active = kMain;                     // celle qui a le clavier, ou qui l'a eu la dernière
    bool here = false;                      // l'une d'elles l'a : c'est dans ce programme que l'utilisateur travaille
    int raising = kAlone;                   // celle à mettre devant les autres du bureau ; kAlone : aucune
    // La boîte de dialogue montrée, une popup : dans la fenêtre qui avait le clavier, c'est là qu'on regarde.
    std::uint64_t dialogId = 0;
    bool dialogShown = false;
    int dialogHost = kMain;
    Dialog dialog;
    std::string dialogText;                 // ce qu'on y écrit ; la valeur d'un curseur
    std::vector<bool> dialogOn;             // ses cases, telles qu'on les a cochées
    int dialogPick = -1;                    // la réponse qu'on y a choisie ; -1 : aucune
    std::string dialogRefusal;
    bool dialogFocus = false;
    // Ce qui y a le clavier : « 0 », « 1 »… (ses boutons), « saisie », « curseur », « case2 », « choix » (des réponses dont on change par
    // les flèches), « choix2 » (un bouton par réponse), « menu », « croix » ; vide : rien.
    std::string dialogAt;
    std::vector<std::string> dialogStops;   // par où y passe la touche Tab, dans l'ordre
    bool dialogKeys = false;                // le clavier l'y a mené : son cerne se dessine
    bool dialogReveal = false;              // … à l'instant : ce qui défile va le montrer
    bool dialogTyping = false;              // sa saisie a le clavier : ce qu'on frappe y va
    bool dialogUnrolled = false;            // sa liste est dépliée,
    int dialogRow = 0;                      // … et le clavier y désigne cette ligne
    bool dialogFresh = false;               // sa saisie n'a pas encore eu le clavier : dans plusieurs lignes, le curseur ira au bout
    Clock::time_point dialogUntil{};        // quand elle se referme d'elle-même ; l'instant zéro : jamais
    ImVec4 dialogBox{};                     // où elle est, dans sa fenêtre
    // Les notifications, de la plus ancienne à la dernière.
    std::vector<Card> cards;
};

// Ce que la souris est en train de tirer d'une fenêtre de plus : elle, par sa barre ; son bord droit, son bord bas, son coin.
enum class Grip { None, Inside, Bar, Cross, East, South, Corner, Edge };
struct Dragged {
    int rank = -1;              // aucune
    Grip by = Grip::None;
    ImVec2 from{0, 0};          // où l'on a appuyé, en pixels de la fenêtre
    ImVec2 had{0, 0};           // sa place, ou sa taille, à ce moment-là
};

// Une vraie fenêtre du programme : la principale, ou une autre qui ne dépend d'aucune.
struct State {
    Common& all;
    const int mine;                         // celle des fenêtres de la vue qu'elle montre ; kMain : la principale
    explicit State(Common& common, int shows = kMain) : all(common), mine(shows) {}
    State(const State&) = delete;
    State& operator=(const State&) = delete;
    // Ce qu'elle a en commun avec les autres (Common), sous les mêmes noms.
    Vue& vue = all.vue;
    std::map<std::string, Shown>& shown = all.shown;
    std::uint64_t& seen = all.seen;
    bool& ended = all.ended;
    int& code = all.code;
    std::string& error = all.error;
    int& frames = all.frames;
    std::map<std::string, Part>& parts = all.parts;
    std::map<std::string, PlotView>& plots = all.plots;
    std::map<std::string, TableView>& tables = all.tables;
    std::map<std::string, TreeView>& trees = all.trees;
    std::map<std::string, FilesView>& files = all.files;
    std::shared_ptr<BoxMail>& box = all.box;
    std::string& boxFor = all.boxFor;
    Errand& boxErrand = all.boxErrand;
    const Desktop*& desktop = all.desktop;
    std::map<std::string, JsonValue>& defaults = all.defaults;
    std::string& dots = all.dots;
    std::string& faces = all.faces;
    long long& drawn = all.drawn;
    bool& watched = all.watched;
    Clock::time_point& redrawAt = all.redrawAt;
    std::vector<Order>& orders = all.orders;
    std::map<std::string, int>& scrollTo = all.scrollTo;
    std::set<std::pair<std::string, int>>& hears = all.hears;
    std::size_t& screen = all.screen;
    std::size_t& screenNext = all.screenNext;
    bool& leaving = all.leaving;
    const Var*& screenVar = all.screenVar;
    bool& screenFree = all.screenFree;
    bool& screenTold = all.screenTold;
    std::string& screenValue = all.screenValue;
    std::vector<Paged>& paged = all.paged;
    std::vector<Pane>& panes = all.panes;
    std::uint64_t& dialogId = all.dialogId;
    bool& dialogShown = all.dialogShown;
    Dialog& dialog = all.dialog;
    std::string& dialogText = all.dialogText;
    std::string& dialogRefusal = all.dialogRefusal;
    bool& dialogFocus = all.dialogFocus;
    bool& dialogKeys = all.dialogKeys;
    bool& dialogTyping = all.dialogTyping;
    // Ce qui est à elle.
    std::map<std::string, Texture> images;  // les images de la vue, par nom de fichier, données à sa carte graphique
    std::map<std::string, Canvas> canvases; // celles que des variables portent, par élément
    SDL_Renderer* renderer = nullptr;
    std::map<std::string, std::string> said;   // ce que chaque élément montre, pour les essais
    std::map<std::string, std::string> scales; // ce que chaque élément gradué montre de son échelle, en JSON, pour eux aussi
    std::map<std::string, std::string> shapes; // … ce que dessinent un afficheur 7 segments, une horloge, une image : ses cases, ses aiguilles, sa texture
    std::map<std::string, std::string> looks;  // l'état et l'apparence que chaque élément se règle, en JSON, pour eux encore
    std::map<std::string, Folds> folds;        // les textes repliés d'une popup, d'une notification
    std::map<std::string, float> scrolled;     // de combien un texte de plusieurs lignes et une liste ont défilé, pour eux de même
    std::map<std::string, ImVec4> zones;    // où se trouve chaque partie qui se règle : là où les essais cliquent
    std::map<std::string, ImVec4> rects;    // la boîte de chaque élément dessiné, en pixels du modèle : x, y, largeur, hauteur
    std::map<std::string, ImVec4> holds;    // … et l'intérieur de chaque conteneur : où se pose ce qu'il contient
    float zoneK = 1;                        // l'échelle de la zone à la dernière image, et son coin
    ImVec2 zoneOrigin{0, 0};
    bool barX = false;                      // la vue, à sa taille, défile : dans sa largeur, dans sa hauteur
    bool barY = false;
    int iconW = 0;                          // l'icône donnée à la fenêtre
    int iconH = 0;
    // Le clavier.
    std::string focus;                      // l'arrêt qui l'a
    bool focusVisible = false;              // c'est le clavier qui l'y a mené : son cerne se dessine
    bool reveal = false;                    // … à l'instant : une vue qui défile va le montrer
    std::string focusAsk;                   // le champ de saisie qui doit le prendre à sa prochaine image
    std::string focusAsked;                 // … à qui Dear ImGui le donne, une image ou deux plus tard
    int focusWait = 0;
    std::string entry;                      // la saisie ouverte dans une case de tableur : la touche Tab y est au tableur
    std::string letters;                    // ce qu'on vient de taper dans une liste, dans un arbre : une ligne s'y cherche par ses premières lettres
    double lettersAt = 0;                   // … quand
    std::string hint;                       // ce que le pointeur désignait à l'image d'avant et qui a une bulle (hint, plus bas)
    std::string hintNow;                    // … et à cette image
    double hintSince = 0;                   // … depuis quand le pointeur y est posé
    ImVec2 hintAt{0, 0};                    // … et où
    std::string hintQuiet;                  // ce qu'on vient de cliquer : sa bulle ne revient que si le pointeur le quitte
    std::vector<Stop> stops;                // les arrêts de cette image, dans l'ordre du dessin
    std::vector<Stop> order;                // ceux de l'image d'avant, dans l'ordre de la touche Tab
    bool popup = false;                     // une liste déroulante était dépliée à l'image d'avant : le clavier est à elle
    bool popupNow = false;                  // … et l'est à cette image
    bool clickTaken = false;                // le clic de cette image est allé à un arrêt de la touche Tab
    std::vector<int> focusTo;               // les éléments à qui le diagramme donne le clavier : au premier d'entre eux qui le prend
    int focusTries = 0;                     // … et les images qui restent pour l'y trouver
    // Les fenêtres qui s'affichent dans celle-ci (arrange). « Elle », ci-dessous, se dit par « mine ».
    int front = mine;                       // celle qui est devant ; elle, quand aucune ne l'est
    unsigned turn = 0;                      // la dernière passée devant a le plus grand (Pane::turn) : le sien
    std::string last;                       // ce qui avait le clavier dans elle, à côté des autres
    std::string had;                        // ce qui l'avait à l'image d'avant
    std::string kept;                       // ce qui l'avait quand une autre fenêtre du programme l'a pris : on le lui rend au retour (awayKeys)
    bool arranged = false;                  // ce qui était ouvert au départ l'est
    std::vector<int> bringing;              // celles à faire passer devant, dans cet ordre
    int entering = kAlone;                  // celle à qui donner le clavier, une fois dessinée ; kAlone : aucune
    int enterIn = 0;                        // … dans tant d'images : ses arrêts sont ceux de l'image d'avant
    std::string giveBack;                   // … ou plutôt l'arrêt à qui le rendre, s'il y est encore
    std::vector<int> path;                  // la modale qui retient les autres, après celles où elle est ; vide : il n'y en a pas ici
    bool still = false;                     // elle attend qu'on referme une modale, une boîte de dialogue montrée dans une autre
    std::vector<int> over;                  // celles qui sont sous le pointeur : la plus grande d'abord, celle où il est pour finir
    Grip part = Grip::None;                 // … et ce qu'il y a d'elle sous lui
    bool veiled = false;                    // il est sur ce qu'une modale retient
    ImGuiWindow* pointed = nullptr;         // la fenêtre de Dear ImGui qui est sous lui ; ce qui est couvert n'en voit rien
    Dragged drag;
    const Palette* colors = nullptr;        // les couleurs de la vue : celles d'une fenêtre, quel que soit ce qui la porte
    // Ce qu'on fait d'un élément sans rien y régler (tellGestures). Un élément est ici son rang dans la vue ; une liste va
    // de l'intérieur vers le dehors : lui, puis ses conteneurs.
    bool onView = false;                    // le pointeur est, à cette image, sur la vue ou sur la liste d'un menu,
    int under = -1;                         // … et sur cet élément ; -1 : sur aucun
    bool pressedIn = false;                 // l'appui en cours a commencé sur la vue,
    std::vector<int> pressed;               // … sur ces éléments,
    ImVec2 pressedAt{0, 0};                 // … et à cet endroit de la fenêtre
    std::vector<int> keyed;                 // ceux qui avaient le clavier à l'image d'avant
    std::deque<Typed> typed;                // les touches frappées, pas encore dites
    std::vector<Doing> doings;              // ce qu'on a fait à cette image dans un tableur, dans un arbre
    // Le menu déroulé d'une barre de menus : un seul à la fois, dans toute la fenêtre.
    std::ptrdiff_t menuBar = -1;            // le rang de sa barre dans la vue ; -1 : aucun n'est déroulé
    std::size_t menuAt = 0;                 // … et le sien dans sa barre
    bool menuFresh = false;                 // il vient de l'être : sa liste se montre depuis le haut
    bool menuReveal = false;                // le clavier vient de passer à un de ses articles : elle défile jusqu'à lui
    ImVec4 menuPlace{0, 0, 0, 0};           // la taille de la fenêtre et le coin de la vue à cet instant : s'ils changent, il se referme
    ImVec4 menuBox{0, 0, 0, 0};             // la boîte de sa barre, en pixels de la fenêtre
    ImVec4 menuList{0, 0, 0, 0};            // … et celle de sa liste
    std::string menuOver;                   // le titre où était le pointeur à l'image d'avant
    std::string menuOverNow;                // … et à cette image
    std::string menuLeft;                   // la barre dont un article avait le clavier quand son menu s'est refermé : Tab en repart
    // La ligne d'état, en bas à droite : la principale en a une.
    std::string status;
    bool statusError = false;
    bool statusSaid = false;                // la fin du diagramme y a été dite
};

const Item& itemAt(const State& st, int rank) { return st.vue.items[static_cast<std::size_t>(rank)]; }
Pane& paneAt(const State& st, int rank) { return st.panes[static_cast<std::size_t>(rank)]; }
bool among(const std::vector<int>& list, int rank) { return std::find(list.begin(), list.end(), rank) != list.end(); }

// Celle dont dépend une fenêtre de plus : son rang ; kMain ou kAlone, la chaîne finit là.
int parentOf(const Common& all, int popup) { return all.vue.items[static_cast<std::size_t>(popup)].parent; }

// On voit une fenêtre quand elle est ouverte, et toutes celles dont elle dépend.
bool popupSeen(const Common& all, int popup)
{
    for (int k = popup; k >= 0; k = parentOf(all, k))
        if (!all.panes[static_cast<std::size_t>(k)].open) return false;
    return true;
}

// La vraie fenêtre où s'affiche celle-ci : la principale (kMain), ou celle, à part, du bout de sa chaîne.
int hostOf(const Common& all, int popup)
{
    int k = popup;
    while (k >= 0 && parentOf(all, k) >= 0) k = parentOf(all, k);
    return k >= 0 && parentOf(all, k) == kAlone && !all.floats && !all.lifted.count(k) ? k : kMain;
}

// L'élément à qui est cet arrêt, cette zone (« reglages/f2 », « menu1/fichier ») : son rang dans la vue ; -1 : aucun.
int ownerOf(const State& st, const std::string& key)
{
    const std::size_t cut = (std::min)(key.find('/'), key.size());
    for (std::size_t k = 0; k < st.vue.items.size(); ++k)
        if (st.vue.items[k].id.size() == cut && key.compare(0, cut, st.vue.items[k].id) == 0) return static_cast<int>(k);
    return -1;
}

// La fenêtre où est cet arrêt.
int windowOf(const State& st, const std::string& key)
{
    const int owner = ownerOf(st, key);
    return owner < 0 ? st.mine : itemAt(st, owner).popup;
}

// Est-il dans celle-ci, ou dans une de celles qui s'affichent dans elle ?
bool isInside(const State& st, const std::string& key, int popup)
{
    for (int k = key.empty() ? kMain : windowOf(st, key); k >= 0; k = parentOf(st.all, k))
        if (k == popup) return true;
    return false;
}

// Demande une image dans tant de secondes, si rien n'en fait dessiner une d'ici là.
void redrawIn(State& st, double seconds)
{
    const Clock::time_point at = Clock::now() + std::chrono::milliseconds(static_cast<long long>((std::max)(0.0, seconds) * 1000) + 1);
    if (st.redrawAt == Clock::time_point{} || at < st.redrawAt) st.redrawAt = at;
}

// Le diagramme a effacé une trace : at, le rang de la prochaine écriture ; t, l'instant. Elle repart de rien, ses numéros et son
// temps aussi.
void wipe(Trail& trail, std::uint64_t at, double t)
{
    trail.n.clear();
    trail.t.clear();
    trail.v.clear();
    trail.count = 0;
    trail.seen = at;
    trail.from = t;
}

void feed(Trail& trail, std::uint64_t at, const std::vector<Sample>& samples)
{
    std::size_t skip = 0;
    if (at < trail.seen) skip = static_cast<std::size_t>(trail.seen - at);
    else if (at > trail.seen) {
        trail.count += at - trail.seen;   // des écritures ont échappé : une coupure dans la courbe
        if (!trail.v.empty()) {
            trail.n.push_back(static_cast<double>(trail.count - 1));
            trail.t.push_back(trail.t.back());
            trail.v.push_back(std::nan(""));
        }
    }
    for (std::size_t k = skip; k < samples.size(); ++k) {
        trail.n.push_back(static_cast<double>(trail.count++));
        trail.t.push_back(samples[k].t - trail.from);
        trail.v.push_back(samples[k].v);
    }
    trail.seen = (std::max)(trail.seen, at + samples.size());
    const std::size_t limit = (std::max)(std::size_t{1}, trail.limit);
    if (trail.v.size() > limit) {
        const auto extra = static_cast<std::ptrdiff_t>(trail.v.size() - limit);
        trail.n.erase(trail.n.begin(), trail.n.begin() + extra);
        trail.t.erase(trail.t.begin(), trail.t.begin() + extra);
        trail.v.erase(trail.v.begin(), trail.v.begin() + extra);
    }
}

// Un nombre dans les paramètres d'un ordre ; « otherwise » s'il n'y est pas.
double numberIn(const JsonValue& args, const char* name, double otherwise)
{
    const JsonValue* v = member(args, name);
    return v && v->kind == JsonKind::Number ? v->number : otherwise;
}
JsonValue argsOf(const Order& order)
{
    try {
        return flrt::JsonReader("{" + order.args + "}").document();
    } catch (const flrt::JsonFault&) {
        return JsonValue();
    }
}

// Les traces qu'un ordre efface : la variable, le rang de sa prochaine écriture, l'instant.
struct Cleared {
    std::string id;
    std::uint64_t at = 0;
    double t = 0;
};
std::vector<Cleared> clearedBy(const Order& order)
{
    std::vector<Cleared> out;
    const JsonValue args = argsOf(order);
    if (const JsonValue* trails = member(args, "trails"))
        for (const flrt::JsonMember& m : trails->members) out.push_back({m.name, static_cast<std::uint64_t>(m.value.number), numberIn(args, "t", 0)});
    return out;
}

// La ligne que le diagramme veut voir de cet élément, s'il en a demandé une (obey) : il défile jusqu'à elle, une fois.
bool takeLine(State& st, const std::string& key, int& line)
{
    const auto wanted = st.scrollTo.find(key);
    if (wanted == st.scrollTo.end()) return false;
    line = wanted->second;
    st.scrollTo.erase(wanted);
    st.frames = (std::max)(st.frames, 3);
    return true;
}
const float kLowest = 1e9f;   // tout en bas : Dear ImGui borne le défilement à ce qu'il y a

bool putPopup(Common& all, int popup, bool open);
void bringPopup(Common& all, int popup, int from);
void popupWrote(State& st, int popup, const std::string& key);

// Un ordre du diagramme pour un élément : lui donner le clavier, montrer une de ses lignes ; pour une fenêtre, la mettre devant les
// autres. Il se fait à l'image suivante, quand l'élément est là, avec les valeurs et les réglages écrits avant lui.
void obey(State& st, const Order& order)
{
    std::vector<int> aimed;   // celui de cet ID (« #Texte1 »), ou ceux qui montrent cette variable
    for (std::size_t k = 0; k < st.vue.items.size(); ++k) {
        const Item& it = st.vue.items[k];
        if (order.id[0] == '#' ? it.id == order.id.substr(1) : !it.decor && !it.loose && it.v->id == order.id) aimed.push_back(static_cast<int>(k));
    }
    if (aimed.empty()) return;
    st.frames = (std::max)(st.frames, 3);
    if (order.method == "focus") {
        for (State* const window : st.all.windows) {
            std::vector<int> theirs;
            for (const int rank : aimed)
                if (hostOf(st.all, itemAt(st, rank).popup) == window->mine) theirs.push_back(rank);
            if (theirs.empty()) continue;
            window->focusTo = theirs;
            window->focusTries = 4;
        }
    } else if (order.method == "front") {
        for (const int rank : aimed) bringPopup(st.all, rank, kAlone);
    } else if (order.method == "scroll") {
        const int line = static_cast<int>(numberIn(argsOf(order), "line", -1));
        for (const int rank : aimed) st.scrollTo[st.vue.items[static_cast<std::size_t>(rank)].id] = line;
    }
}

void openDialog(State& st, const Dialog& d, Clock::time_point until);
void showNotice(State& st, std::uint64_t id, const Notice& notice);

// Lit dans le registre ce qui a changé depuis la dernière image. Rend vrai s'il y avait quelque chose.
bool pull(State& st)
{
    Registry& r = registry();
    // La version d'abord, les valeurs ensuite : un changement qui arrive entre les deux sera lu deux fois, jamais perdu.
    const std::uint64_t version = r.version.load();
    if (version == st.seen) return false;
    std::vector<std::pair<std::string, std::string>> changed;
    std::vector<std::pair<std::string, Picture>> pictures;
    bool done = false;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        // La fin d'abord, son erreur ensuite : le diagramme écrit l'erreur avant de dire qu'il a fini, et une fin lue ici
        // a donc toujours la sienne.
        done = r.done.load();
        std::string json;
        std::vector<Sample> samples;
        // Ce que le diagramme fait faire aux éléments : un graphe s'efface avant de recevoir ce qui suit ; le reste attend les
        // valeurs, et les réglages écrits avant lui (obey).
        for (const Order& order : r.orders.since(st.seen, version)) {
            if (order.method != "clear") st.orders.push_back(order);
            else for (const auto& [id, at, t] : clearedBy(order)) wipe(st.shown[id].trail, at, t);
        }
        for (const Slot* slot : r.slots) {
            samples.clear();
            std::uint64_t before = 0;
            if (slot->trail(st.seen, version, samples, before)) feed(st.shown[slot->id].trail, before, samples);
            std::uint64_t at = 0;
            json.clear();
            if (!slot->snapshot(st.seen, json, at)) continue;
            changed.emplace_back(slot->id, json);
            if (Picture picture; slot->picture(picture)) pictures.emplace_back(slot->id, std::move(picture));
        }
        for (const auto& entry : r.gone) {
            const std::vector<Sample>& kept = entry.second.trail;
            std::size_t from = kept.size();
            while (from > 0 && kept[from - 1].version > st.seen) --from;
            std::size_t to = from;
            while (to < kept.size() && kept[to].version <= version) ++to;
            if (to > from) feed(st.shown[entry.first].trail, entry.second.before + from, std::vector<Sample>(kept.begin() + static_cast<std::ptrdiff_t>(from), kept.begin() + static_cast<std::ptrdiff_t>(to)));
            if (entry.second.changed <= st.seen) continue;
            changed.emplace_back(entry.first, entry.second.json);
            if (entry.second.drawn) pictures.emplace_back(entry.first, entry.second.picture);
        }
        if (r.dialogOpen && !r.answered && r.dialogId != st.dialogId) {
            st.dialogId = r.dialogId;
            openDialog(st, r.dialog, r.dialogUntil);
        }
        if (!r.dialogOpen && st.dialogShown) {
            st.dialogShown = false;
            st.frames = 3;
        }
        for (const auto& said : r.notices) showNotice(st, said.first, said.second);
        r.notices.clear();
        st.error = r.error;
    }
    st.ended = done;
    st.code = r.code.load();
    for (const auto& entry : changed) {
        try {
            JsonValue value = flrt::JsonReader(entry.second).document();
            // Ce qui n'est pas une variable de la vue : le réglage d'un de ses éléments, que le diagramme écrit (le nœud
            // « Propriétés ») — la fenêtre ne le prend pas pour une valeur.
            const bool variable = std::any_of(st.vue.vars.begin(), st.vue.vars.end(), [&](const Var& v) { return v.id == entry.first; });
            bool element = false;
            std::string target;
            std::string key;
            if (!variable && propName(entry.first, element, target, key)) {
                // Une fenêtre ouverte, ou fermée ; un autre de ses réglages : sa place, sa taille suivent.
                const int popup = element ? popupNamed(st.vue, target) : -1;
                if (popup >= 0 && key == "shown") {
                    putPopup(st.all, popup, value.kind == JsonKind::Bool && value.boolean);
                    continue;
                }
                if (noteProp(st.vue, entry.first, value)) {
                    st.frames = (std::max)(st.frames, 3);   // une taille d'office se prend en deux images
                    if (popup >= 0) popupWrote(st, popup, key);
                }
                continue;
            }
            Shown& s = st.shown[entry.first];
            s.value = std::move(value);
            s.has = true;
            ++s.turn;
        } catch (const flrt::JsonFault&) {
            // une valeur qui ne se lit pas garde la précédente
        }
    }
    for (auto& entry : pictures) st.shown[entry.first].picture = std::move(entry.second);
    for (const Order& order : std::exchange(st.orders, {})) obey(st, order);
    st.seen = version;
    return true;
}

// Règle une commande. Faux, et pourquoi, si le programme la refuse. Tout ce que la fenêtre règle passe ici, et rien
// d'autre : c'est un geste de l'utilisateur — la valeur, et son événement pour les structures d'événements qui
// l'attendent (userAssign, panel_events.h ; le verrou de leurs files se prend après celui du registre, jamais avant).
bool assign(const std::string& id, const std::string& json, bool latch, bool held, std::string& refusal)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    for (Slot* slot : r.slots) {
        if (slot->id != id || !slot->control) continue;
        refusal.clear();
        const bool ok = userAssign(*slot, json, latch && !slot->everyone, held, refusal);
        // Pour les essais : chaque réglage que la fenêtre fait, et l'instant.
        static const bool traced = std::getenv("FILAIRE_BUREAU_TRACE") != nullptr;
        if (traced) {
            std::fprintf(stderr, "IHM : %8.3f s  %s = %s%s%s%s\n", elapsed(), slot->name.c_str(), json.c_str(), latch ? " (armé)" : "", held ? " (tenu)" : "", ok ? "" : " REFUSÉ");
            std::fflush(stderr);
        }
        return ok;
    }
    refusal.clear();
    return false;
}

void release(const std::string& id)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    for (Slot* slot : r.slots)
        if (slot->id == id && slot->control) slot->release();
}

// ----------------------------------------------------------------------------------------------------------------------
// Le clavier : qui l'a, et la touche Tab
// ----------------------------------------------------------------------------------------------------------------------

// Pour Dear ImGui, plus rien n'a le clavier : ni le champ qui l'avait, ni celui à qui il devait le rendre à cette image —
// un champ d'une ligne qu'Entrée vient de valider.
void dropActive()
{
    ImGui::ClearActiveID();
    ImGui::GetCurrentContext()->InputTextReactivateId = 0;
}

// Rend le clavier à personne.
void blur(State& st)
{
    st.focus.clear();
    st.focusAsk.clear();
    st.focusAsked.clear();
    dropActive();
}

void focusTo(State& st, const Stop& stop)
{
    st.focus = stop.key;
    st.focusVisible = true;
    st.reveal = true;
    st.focusAsked.clear();
    if (stop.text) {
        st.focusAsk = stop.key;   // Dear ImGui le lui donnera quand il se dessinera
    } else {
        st.focusAsk.clear();
        dropActive();   // un champ qui l'avait le perd : sa saisie est prise
    }
    st.frames = 3;
}

// Le pointeur est un doigt sur l'écran : il ne survole rien, et glisse pour faire défiler.
bool touched() { return ImGui::GetIO().MouseSource == ImGuiMouseSource_TouchScreen; }

// Une touche vient d'être frappée, sans Ctrl ni Alt : comme dans une page (:focus-visible), le cerne de ce qui a le clavier
// se montre alors, même si c'est la souris qui l'y a mené.
bool keyed()
{
    const ImGuiIO& io = ImGui::GetIO();
    if (io.KeyCtrl || io.KeyAlt || io.KeySuper) return false;
    const ImVector<ImGuiInputEvent>& events = ImGui::GetCurrentContext()->InputEventsTrail;
    return std::any_of(events.begin(), events.end(), [](const ImGuiInputEvent& e) { return e.Type == ImGuiInputEventType_Key && e.Key.Down && ImGui::IsKeyboardKey(e.Key.Key); });
}

// Une touche enfoncée que Dear ImGui n'a pas encore lue : il la lira à l'image suivante.
bool keyWaits()
{
    const ImVector<ImGuiInputEvent>& events = ImGui::GetCurrentContext()->InputEventsQueue;
    return std::any_of(events.begin(), events.end(), [](const ImGuiInputEvent& e) { return e.Type == ImGuiInputEventType_Key && e.Key.Down && ImGui::IsKeyboardKey(e.Key.Key) && !ImGui::IsLRModKey(e.Key.Key); });
}

std::vector<int> outward(const State& st, int rank);
void closeMenu(State& st);

// Les arrêts de l'image d'avant, dans l'ordre de la touche Tab : ce qui a un rang d'abord, du plus petit au plus grand, puis le
// reste dans l'ordre du dessin.
void gather(State& st)
{
    st.order.clear();
    for (const Stop& stop : st.stops)
        if (stop.rank > 0) st.order.push_back(stop);
    std::stable_sort(st.order.begin(), st.order.end(), [](const Stop& a, const Stop& b) { return a.rank < b.rank; });
    for (const Stop& stop : st.stops)
        if (stop.rank <= 0) st.order.push_back(stop);
    st.stops.clear();
}

// La touche Tab, avant de dessiner : d'un arrêt au suivant ; après le dernier, le premier. Sans rien qui ait le clavier, Tab
// prend le premier arrêt, Maj+Tab le dernier. Quand d'autres fenêtres s'affichent dans celle-ci, elle reste dans celle où est le
// clavier.
void tabbing(State& st)
{
    if (!st.focus.empty()) st.menuLeft.clear();
    if (!st.focus.empty() && !st.dialogShown && keyed()) st.focusVisible = true;
    if (!st.entry.empty() && st.focus == st.entry) return;   // elle valide la saisie, et passe à la case d'à côté
    const ImGuiIO& io = ImGui::GetIO();
    // Le diagramme donne le clavier à un élément (obey) : au premier arrêt qui est à lui, ou à ce qu'il contient. Une boîte de
    // dialogue le garde jusqu'à sa réponse ; un élément qui ne le prend pas, grisé ou caché, n'a rien au bout de quelques images.
    if (!st.focusTo.empty() && !st.dialogShown) {
        const auto theirs = [&](const Stop& stop) {
            const std::vector<int> all = outward(st, ownerOf(st, stop.key));
            return std::any_of(all.begin(), all.end(), [&](int rank) { return among(st.focusTo, rank); });
        };
        const auto stop = std::find_if(st.order.begin(), st.order.end(), theirs);
        if (stop != st.order.end()) {
            closeMenu(st);
            focusTo(st, *stop);
        } else {
            st.frames = (std::max)(st.frames, 2);
        }
        if (stop != st.order.end() || --st.focusTries <= 0) st.focusTo.clear();
    }
    if (st.dialogShown || st.order.empty()) return;   // une liste dépliée se replie sur Tab, et le clavier passe au suivant
    if (!ImGui::IsKeyPressed(ImGuiKey_Tab, true) || io.KeyCtrl || io.KeyAlt || io.KeySuper) return;
    std::vector<Stop> order = st.order;
    if (std::any_of(st.vue.popups.begin(), st.vue.popups.end(), [&](int k) { return k != st.mine && paneAt(st, k).seen && hostOf(st.all, k) == st.mine; })) {
        const int in = windowOf(st, st.focus);
        order.erase(std::remove_if(order.begin(), order.end(), [&](const Stop& stop) { return windowOf(st, stop.key) != in; }), order.end());
        if (order.empty()) return;
    }
    std::ptrdiff_t at = -1;
    for (std::size_t k = 0; k < order.size(); ++k)
        if (order[k].key == st.focus) at = static_cast<std::ptrdiff_t>(k);
    const auto count = static_cast<std::ptrdiff_t>(order.size());
    // Un menu déroulé se referme. Ses articles ne sont pas des arrêts : du clavier qui est à l'un d'eux — ou qui y était quand
    // le menu s'est refermé de lui-même —, les titres de la barre sont avant, et ce qui la suit après.
    const std::string bar = st.menuBar < 0 ? st.menuLeft : st.vue.items[static_cast<std::size_t>(st.menuBar)].id + "/";
    st.menuBar = -1;
    for (std::size_t k = 0; at < 0 && !bar.empty() && k < order.size(); ++k)
        if (order[order.size() - 1 - k].key.compare(0, bar.size(), bar) == 0) at = count - 1 - static_cast<std::ptrdiff_t>(k) + (io.KeyShift ? 1 : 0);
    const std::ptrdiff_t next = io.KeyShift ? (at <= 0 ? count - 1 : at - 1) : (at < 0 || at == count - 1 ? 0 : at + 1);
    focusTo(st, order[static_cast<std::size_t>(next)]);
}

// ----------------------------------------------------------------------------------------------------------------------
// Ce qu'on fait d'un élément sans rien y régler : un clic, une touche, le clavier qui vient ou s'en va (web/js/gestures.js)
// ----------------------------------------------------------------------------------------------------------------------

// Un caractère qui s'écrit : ni l'espace, ni une touche.
bool isWritten(SDL_Keycode code) { return code > 0x20 && code != 0x7F && (code < 0x80 || code >= 0xA0) && code != 0xFFFD && code < 0x110000; }

// Le nom d'une frappe, celui que lui donne la page (gestures.js, keyName) : « A », « Ctrl+S », « Maj+Tab », « F5 » ; un
// autre caractère se dit tel qu'il s'écrit, Maj comprise : « ? », « é », « 1 ». Vide pour une touche qui n'en est pas une à
// elle seule : Maj, Ctrl. code : ce qu'elle donne, avec Maj et Verr. Maj.
std::string keyName(SDL_Keycode code, SDL_Keymod mod)
{
    // Le pavé numérique : ce qu'il écrit, ou la touche qu'il est sans Verr. Num.
    static const struct {
        SDL_Keycode code;
        SDL_Keycode locked;
        SDL_Keycode free;
    } kPad[] = {{SDLK_KP_0, SDLK_0, SDLK_INSERT},          {SDLK_KP_1, SDLK_1, SDLK_END},           {SDLK_KP_2, SDLK_2, SDLK_DOWN},
                {SDLK_KP_3, SDLK_3, SDLK_PAGEDOWN},        {SDLK_KP_4, SDLK_4, SDLK_LEFT},          {SDLK_KP_5, SDLK_5, SDLK_UNKNOWN},
                {SDLK_KP_6, SDLK_6, SDLK_RIGHT},           {SDLK_KP_7, SDLK_7, SDLK_HOME},          {SDLK_KP_8, SDLK_8, SDLK_UP},
                {SDLK_KP_9, SDLK_9, SDLK_PAGEUP},          {SDLK_KP_PERIOD, SDLK_PERIOD, SDLK_DELETE}, {SDLK_KP_ENTER, SDLK_RETURN, SDLK_RETURN},
                {SDLK_KP_DIVIDE, SDLK_SLASH, SDLK_SLASH},  {SDLK_KP_MULTIPLY, SDLK_ASTERISK, SDLK_ASTERISK}, {SDLK_KP_MINUS, SDLK_MINUS, SDLK_MINUS},
                {SDLK_KP_PLUS, SDLK_PLUS, SDLK_PLUS}};
    static const struct {
        SDL_Keycode code;
        const char* name;
    } kNames[] = {{SDLK_RETURN, "Entrée"}, {SDLK_ESCAPE, "Échap"},  {SDLK_TAB, "Tab"},          {SDLK_LEFT_TAB, "Tab"}, {SDLK_BACKSPACE, "Retour arrière"}, {SDLK_DELETE, "Suppr"},
                  {SDLK_INSERT, "Inser"},  {SDLK_SPACE, "Espace"},  {SDLK_HOME, "Début"},       {SDLK_END, "Fin"},                  {SDLK_PAGEUP, "Page préc."},
                  {SDLK_PAGEDOWN, "Page suiv."}, {SDLK_UP, "Haut"}, {SDLK_DOWN, "Bas"},         {SDLK_LEFT, "Gauche"},              {SDLK_RIGHT, "Droite"},
                  {SDLK_APPLICATION, "Menu"},    {SDLK_MENU, "Menu"}, {SDLK_PAUSE, "Pause"}};
    if (const auto* pad = std::find_if(std::begin(kPad), std::end(kPad), [&](const auto& one) { return one.code == code; }); pad != std::end(kPad)) code = (mod & SDL_KMOD_NUM) ? pad->locked : pad->free;
    const bool letter = (code >= 'a' && code <= 'z') || (code >= 'A' && code <= 'Z');
    const bool written = !letter && isWritten(code);
    std::string name;
    if (letter) name.assign(1, static_cast<char>(code & ~0x20u));
    else if (written) {
        char utf8[8] = {};
        SDL_UCS4ToUTF8(code, utf8);
        name = utf8;
    } else if (code >= SDLK_F1 && code <= SDLK_F12) name = "F" + std::to_string(code - SDLK_F1 + 1);
    else if (code >= SDLK_F13 && code <= SDLK_F24) name = "F" + std::to_string(code - SDLK_F13 + 13);
    else if (const auto* key = std::find_if(std::begin(kNames), std::end(kNames), [&](const auto& one) { return one.code == code; }); key != std::end(kNames)) name = key->name;
    if (name.empty()) return name;
    return std::string((mod & SDL_KMOD_CTRL) ? "Ctrl+" : "") + ((mod & SDL_KMOD_ALT) ? "Alt+" : "") + ((mod & SDL_KMOD_SHIFT) && !written ? "Maj+" : "") + name;
}

// Celui d'une touche du clavier, dans sa disposition ; « € », « @ » : AltGr a servi à écrire le caractère, et ne se dit pas.
std::string strokeName(SDL_Scancode scancode, SDL_Keymod mod)
{
    const auto level = static_cast<SDL_Keymod>(mod & (SDL_KMOD_SHIFT | SDL_KMOD_CAPS));
    const SDL_Keycode code = SDL_GetKeyFromScancode(scancode, level, false);
    if (mod & (SDL_KMOD_MODE | SDL_KMOD_RALT)) {
        const SDL_Keycode third = SDL_GetKeyFromScancode(scancode, static_cast<SDL_Keymod>(level | SDL_KMOD_MODE), false);
        if (third != code && isWritten(third)) return keyName(third, SDL_KMOD_NONE);
    }
    return keyName(code, mod);
}

// Une touche vient d'être frappée, et donnée à Dear ImGui : elle se dira une fois servie.
void noteKey(State& st, const std::string& key)
{
    if (!key.empty() && !st.hears.empty()) st.typed.push_back({key, ImGui::GetCurrentContext()->InputEventsNextEventId});
}

// Un texte, un cadre, un trait, une forme laissent passer le pointeur à ce qu'ils couvrent (web/vue.css) ; celui dont le
// programme attend un clic le prend, et le montre.
bool isThin(const Item& it) { return it.kind == "label" || it.kind == "frame" || it.kind == "line" || it.kind == "shape"; }
bool takesClick(const State& st, const Item& it) { return isThin(it) && (st.hears.count({"#" + it.id, kEventClick}) || st.hears.count({"#" + it.id, kEventDouble})); }

// Un élément et ses conteneurs, de l'intérieur vers le dehors ; aucun pour -1.
std::vector<int> outward(const State& st, int rank)
{
    std::vector<int> ranks;
    for (; rank >= 0; rank = st.vue.items[static_cast<std::size_t>(rank)].in) ranks.push_back(rank);
    return ranks;
}

// Dit des gestes au programme, tous de la même sorte, s'il l'attend : sur cet élément — par son ID, puis par la variable qu'il
// montre —, ou sur la fenêtre (-1).
void tellAll(const State& st, int rank, const std::vector<Gesture>& gestures)
{
    std::vector<std::string> targets{std::string()};
    std::string shown;
    if (rank >= 0) {
        const Item& it = st.vue.items[static_cast<std::size_t>(rank)];
        targets = {"#" + it.id};
        if (!it.decor && !it.loose) {
            shown = it.v->id;
            targets.push_back(shown);
        } else if (const Var* set = it.pageVar ? it.pageVar : it.pickVar) {
            shown = set->id;   // des onglets, une barre de menus : la variable qu'ils règlent
        }
    }
    for (const std::string& target : targets) {
        if (gestures.empty() || !st.hears.count({target, gestures.front().kind})) continue;
        Registry& r = registry();
        const std::lock_guard<std::mutex> lock(r.mu);
        const auto slot = std::find_if(r.slots.begin(), r.slots.end(), [&](const Slot* one) { return one->id == shown; });
        userGestures(target, gestures, slot == r.slots.end() ? nullptr : *slot);
    }
}
void tell(const State& st, int rank, const Gesture& gesture) { tellAll(st, rank, {gesture}); }
// … à la fenêtre où l'on est, une fois dit à ces éléments-là, de l'intérieur vers le dehors. Une fenêtre de plus est la dernière à
// entendre ce qu'on fait dans elle : celle où elle s'affiche n'en sait rien.
void tellWindow(const State& st, const std::vector<int>& heard, const Gesture& gesture)
{
    if (heard.empty() || !isPopup(itemAt(st, heard.back()))) tell(st, st.mine, gesture);
}

// À la fin d'une image, quand chaque élément a servi : ce qu'un geste y a réglé est parti avant lui. one : les pixels de la
// fenêtre pour un pixel d'une page, à l'échelle 1. boxed : une boîte de dialogue était là à cette image ; la frappe ou le
// clic qui vient de la refermer était pour elle.
void tellClick(State& st, float one, bool boxed);
void tellGestures(State& st, float one, bool boxed)
{
    if (st.hears.empty()) return;
    const ImGuiContext& ui = *ImGui::GetCurrentContext();
    // Les frappes servies à cette image étaient à qui avait le clavier avant elle. Une boîte de dialogue garde les siennes.
    while (!st.typed.empty() && (ui.InputEventsQueue.empty() || st.typed.front().next <= ui.InputEventsQueue.front().EventId)) {
        const Gesture stroke{kEventKey, 0, 0, st.typed.front().key};
        st.typed.pop_front();
        if (boxed) continue;
        for (const int rank : st.keyed) tell(st, rank, stroke);
        tellWindow(st, st.keyed, stroke);
    }
    // Le clavier a changé de place, ou il est à une autre fenêtre du programme. Une boîte de dialogue le prend le temps d'une
    // réponse : rien ne se dit tant qu'elle est là.
    if (!boxed) {
        const std::vector<int> now = outward(st, st.all.active == st.mine ? ownerOf(st, st.focus) : -1);
        const std::vector<int> before = std::exchange(st.keyed, now);
        for (const int rank : before)
            if (!among(now, rank)) tell(st, rank, {kEventBlur, 0, 0, std::string()});
        for (const int rank : now)
            if (!among(before, rank)) tell(st, rank, {kEventFocus, 0, 0, std::string()});
    }
    // Ce qu'un tableur, un arbre disent d'eux-mêmes suit le geste qui l'a fait, comme dans la page : une touche, l'arrivée du
    // clavier ; un appui, qui choisit une case avant que son relâchement ne fasse un clic ; ou ce clic lui-même. Une case qu'on
    // quitte a changé avant qu'on en choisisse une autre, quel que soit le tableur dessiné le premier.
    std::vector<Doing> doings = std::exchange(st.doings, {});
    std::stable_partition(doings.begin(), doings.end(), [](const Doing& doing) { return doing.gestures.front().kind != kEventPick; });
    const bool byClick = ImGui::IsMouseReleased(0);
    if (byClick) tellClick(st, one, boxed);
    for (const Doing& doing : doings) tellAll(st, doing.rank, doing.gestures);
    if (!byClick) tellClick(st, one, boxed);
}

// Un clic : le bouton principal, relâché où il a été appuyé — à quatre pixels près : au-delà, on tirait une glissière.
void tellClick(State& st, float one, bool boxed)
{
    const ImGuiContext& ui = *ImGui::GetCurrentContext();
    const ImVec2 mouse = ui.IO.MousePos;
    const std::vector<int> under = outward(st, st.under);
    if (st.under >= 0 && takesClick(st, st.vue.items[static_cast<std::size_t>(st.under)])) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    if (ImGui::IsMouseClicked(0)) {
        st.pressedIn = st.onView && !boxed;
        st.pressed = under;
        st.pressedAt = mouse;
    }
    if (!ImGui::IsMouseReleased(0) || !std::exchange(st.pressedIn, false)) return;
    if (!st.onView || boxed || std::hypot(mouse.x - st.pressedAt.x, mouse.y - st.pressedAt.y) > 4 * one) return;
    const float x = (mouse.x - st.zoneOrigin.x) / st.zoneK;
    const float y = (mouse.y - st.zoneOrigin.y) / st.zoneK;
    const auto put = [](int kind, float left, float top) { return Gesture{kind, static_cast<int>(std::lround(left)), static_cast<int>(std::lround(top)), std::string()}; };
    for (const int kind : {kEventClick, kEventDouble}) {
        if (kind == kEventDouble && ui.IO.MouseClickedLastCount[0] % 2 != 0) break;
        for (const int rank : under) {
            const Item& it = itemAt(st, rank);
            const ImVec4& box = isPopup(it) ? st.holds[it.id] : st.rects[it.id];   // dans une fenêtre, l'endroit se compte de son contenu
            if (among(st.pressed, rank)) tell(st, rank, put(kind, x - box.x, y - box.y));
        }
        tellWindow(st, under, put(kind, x, y));
    }
}

// ----------------------------------------------------------------------------------------------------------------------
// Ce qui prend le pointeur et le clavier
// ----------------------------------------------------------------------------------------------------------------------

struct Touch {
    bool pressed = false;    // appuyé à l'instant : le bouton de la souris, ou Espace, ou Entrée
    bool released = false;   // relâché à l'instant
    bool over = false;       // … le pointeur encore dessus (toujours vrai au clavier)
    bool byKey = false;      // c'est le clavier
    bool held = false;       // la souris le tient
    bool hovered = false;
    bool clicked = false;    // un clic entier : appuyé, puis relâché dessus
    bool focus = false;      // il a le clavier
    bool ring = false;       // … et le clavier l'y a mené : son cerne se dessine
};

// Une zone qui prend le pointeur, sans rien dessiner. tabStop : la touche Tab s'y arrête, Espace et Entrée l'actionnent.
Touch hotZone(const Ctx& g, State& st, const std::string& key, float x, float y, float w, float h, int rank, bool tabStop = true, bool enabled = true)
{
    const ImVec2 a{g.X(x), g.Y(y)};
    const ImVec2 b{g.X(x + w), g.Y(y + h)};
    st.zones[key] = ImVec4(a.x, a.y, b.x, b.y);
    Touch t;
    if (g.ghost) {
        // Grisé ou invisible : rien ne l'atteint, et il ne prend le pointeur à rien de ce qui est dessous (« inert »).
        if (st.focus == key) st.focus.clear();
        return t;
    }
    const bool live = enabled && !g.inert && !g.leaving;
    ImGui::SetCursorScreenPos(a);
    ImGui::BeginDisabled(!live);
    t.clicked = ImGui::InvisibleButton(key.c_str(), {(std::max)(1.0f, b.x - a.x), (std::max)(1.0f, b.y - a.y)});
    ImGui::EndDisabled();
    t.hovered = live && ImGui::IsItemHovered();
    t.held = live && ImGui::IsItemActive();
    if (live && ImGui::IsItemActivated()) {
        t.pressed = true;
        if (tabStop) {
            // Comme un bouton d'une page : un clic lui donne le clavier, sans cerne.
            st.clickTaken = true;
            st.focus = key;
            st.focusVisible = false;
            st.focusAsk.clear();
            st.focusAsked.clear();
        }
    }
    if (live && ImGui::IsItemDeactivated()) {
        t.released = true;
        t.over = ImGui::IsItemHovered();
    }
    if (t.hovered) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    if (tabStop && live) {
        st.stops.push_back({key, rank, false});
        if (st.focus == key) {
            t.focus = true;
            t.ring = st.focusVisible;
            if (!st.dialogShown && !st.popup) {
                if (ImGui::IsKeyPressed(ImGuiKey_Space, false) || ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false)) {
                    t.pressed = true;
                    t.byKey = true;
                }
                if (ImGui::IsKeyReleased(ImGuiKey_Space) || ImGui::IsKeyReleased(ImGuiKey_Enter) || ImGui::IsKeyReleased(ImGuiKey_KeypadEnter)) {
                    t.released = true;
                    t.over = true;
                    t.byKey = true;
                }
            }
        }
    } else if (st.focus == key) {
        st.focus.clear();   // il ne se règle plus : le clavier n'est plus à lui
    }
    return t;
}

// --- La saisie de texte : celle de Dear ImGui, dans une boîte dessinée ici -------------------------------------------

struct EditHooks {
    std::string* text = nullptr;
    // ↑ ou ↓ dans un champ de nombre : un pas de plus, de moins. Rend le texte à montrer ; faux : rien ne change.
    std::function<bool(int direction, std::string& shown)> nudge;
    bool newline = false;   // Alt+Entrée, dans une case de tableur : une fin de ligne à la place de ce qui y est choisi
    int most = 0;           // le plus de caractères ; 0 : sans limite
    bool toEnd = false;     // le curseur va au bout du texte
};

int editCallback(ImGuiInputTextCallbackData* data)
{
    auto* hooks = static_cast<EditHooks*>(data->UserData);
    if (data->EventFlag == ImGuiInputTextFlags_CallbackResize) {
        hooks->text->resize(static_cast<std::size_t>(data->BufTextLen));
        data->Buf = hooks->text->data();
    } else if (data->EventFlag == ImGuiInputTextFlags_CallbackEdit && hooks->most > 0) {
        // Un caractère de trop n'entre pas ; d'un texte collé, il n'entre que ce qui tient. Comptés comme dans une page (maxlength) :
        // un émoji en vaut deux.
        const auto tail = [](char c) { return (static_cast<unsigned char>(c) & 0xC0u) == 0x80u; };
        int over = -hooks->most;
        for (int k = 0; k < data->BufTextLen; ++k) over += tail(data->Buf[k]) ? 0 : static_cast<unsigned char>(data->Buf[k]) >= 0xF0u ? 2 : 1;
        while (over > 0 && data->CursorPos > 0) {
            int from = data->CursorPos - 1;
            while (from > 0 && tail(data->Buf[from])) --from;
            over -= static_cast<unsigned char>(data->Buf[from]) >= 0xF0u ? 2 : 1;
            data->DeleteChars(from, data->CursorPos - from);
        }
    } else if (data->EventFlag == ImGuiInputTextFlags_CallbackHistory && hooks->nudge) {
        // Le texte d'un champ qui a le clavier est à ImGui : il ne se remplace qu'ici.
        std::string shown(data->Buf, static_cast<std::size_t>(data->BufTextLen));
        if (hooks->nudge(data->EventKey == ImGuiKey_UpArrow ? 1 : -1, shown)) {
            data->DeleteChars(0, data->BufTextLen);
            data->InsertChars(0, shown.c_str(), shown.c_str() + shown.size());
            data->SelectAll();
        }
    } else if (data->EventFlag == ImGuiInputTextFlags_CallbackAlways && hooks->newline) {
        hooks->newline = false;
        const int from = (std::min)(data->SelectionStart, data->SelectionEnd);
        const int to = (std::max)(data->SelectionStart, data->SelectionEnd);
        if (to > from) {
            data->DeleteChars(from, to - from);
            data->CursorPos = from;
            data->ClearSelection();
        }
        data->InsertChars(data->CursorPos, "\n");
    } else if (data->EventFlag == ImGuiInputTextFlags_CallbackAlways && std::exchange(hooks->toEnd, false)) {
        data->CursorPos = data->SelectionStart = data->SelectionEnd = data->BufTextLen;
    }
    return 0;
}

// Un texte collé garde ses tabulations — des cases copiées d'un tableur —, comme dans la page. Dear ImGui ne les laisse
// entrer que dans un champ qui prend aussi la touche Tab, qui mène ici au suivant : on ne le lui dit qu'à l'image où l'on colle.
ImGuiInputTextFlags pastedTabs()
{
    const ImGuiIO& io = ImGui::GetIO();
    const bool pasted = (io.KeyCtrl && ImGui::IsKeyPressed(ImGuiKey_V)) || (io.KeyShift && ImGui::IsKeyPressed(ImGuiKey_Insert));
    return pasted ? ImGuiInputTextFlags_AllowTabInput : ImGuiInputTextFlags_None;
}

// Les couleurs et les mesures d'un champ de Dear ImGui dans une boîte dessinée ici : sans fond ni trait à lui, son texte à
// (padX, padY) de la boîte, en pixels de la fenêtre.
void pushEditStyle(const Ctx& g, float padX, float padY, ImU32 ink)
{
    const float round = roundOf(g);   // dans une boîte aux coins arrondis, sa barre de défilement n'a pas de fond et s'arrondit
    ImGui::PushStyleVar(ImGuiStyleVar_FramePadding, ImVec2(padX, padY));
    ImGui::PushStyleVar(ImGuiStyleVar_FrameRounding, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_FrameBorderSize, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_ScrollbarSize, std::floor(11 * g.k));
    ImGui::PushStyleVar(ImGuiStyleVar_ScrollbarRounding, round * g.k);
    ImGui::PushStyleColor(ImGuiCol_FrameBg, IM_COL32(0, 0, 0, 0));
    ImGui::PushStyleColor(ImGuiCol_Text, ink);
    ImGui::PushStyleColor(ImGuiCol_TextSelectedBg, g.c->selection);
    ImGui::PushStyleColor(ImGuiCol_InputTextCursor, ink);
    ImGui::PushStyleColor(ImGuiCol_ScrollbarBg, round > 0 ? IM_COL32(0, 0, 0, 0) : col(g.written().line2));
    ImGui::PushStyleColor(ImGuiCol_ScrollbarGrab, col(g.c->slate2));
    ImGui::PushStyleColor(ImGuiCol_ScrollbarGrabHovered, col(g.c->slate));
    ImGui::PushStyleColor(ImGuiCol_ScrollbarGrabActive, col(g.c->ink2));
}

void popEditStyle()
{
    ImGui::PopStyleColor(8);
    ImGui::PopStyleVar(5);
}

struct Edit {
    bool active = false;      // le champ a le clavier
    bool entered = false;     // Entrée vient d'y être frappée (Ctrl+Entrée dans un champ de plusieurs lignes)
    bool left = false;        // il vient d'être quitté après une modification
    bool escaped = false;     // Échap vient d'y être frappée : la saisie est abandonnée
};

// Un champ de saisie dans la boîte [x, y, w, h] du modèle, dont le fond et le trait sont déjà dessinés. lines : faux, une
// ligne ; vrai, plusieurs. readOnly : un texte qui se lit, se choisit et se copie, sans se modifier — la touche Tab ne s'y
// arrête pas. tail : d'une ligne plus longue que lui, c'est la fin qu'on voit, tant qu'on n'y écrit pas — celle d'un chemin est le
// nom du fichier.
Edit editBox(const Ctx& g, State& st, const std::string& key, int rank, float x, float y, float w, float h, const Face& face, float css, float padX, float padY, std::string& buffer, ImU32 ink,
             bool lines = false, bool readOnly = false, bool enabled = true, const std::function<bool(int, std::string&)>& nudge = nullptr, bool tail = false)
{
    const float size = g.size(face, css);
    const ImVec2 a{g.X(x), g.Y(y)};
    const ImVec2 b{g.X(x + w), g.Y(y + h)};
    const bool live = enabled && !g.inert;
    if (!readOnly) st.zones[key] = ImVec4(a.x, a.y, b.x, b.y);
    // Une ligne écrite ici, et non par Dear ImGui.
    const auto writeLine = [&](float top) {
        const float pad = std::floor(padX * g.k + 0.5f);
        const float over = tail ? (std::max)(0.0f, std::ceil(textWidth(g, face, css, buffer) * g.k) - (b.x - a.x - 2 * pad)) : 0.0f;
        if (over > 0) g.dl->PushClipRect({a.x + pad, a.y}, {b.x - pad, b.y}, true);
        else g.dl->PushClipRect(a, b, true);
        write(g.dl, face, size, {a.x + pad - over, top}, col(ink), buffer.c_str(), buffer.c_str() + buffer.size());
        g.dl->PopClipRect();
    };
    if (g.ghost) {
        // Grisé ou invisible : son texte, sans la saisie de Dear ImGui — rien ne l'atteint. Le diagramme vient-il de le
        // griser ou de le cacher pendant qu'on y écrivait (le nœud « Propriétés ») ? Il perd le clavier, et sa saisie est
        // prise, comme chaque fois qu'un champ le perd — la page fait de même (settle, web/js/sheet.js). Il ne le
        // recevra pas non plus de la touche Tab, qui l'y menait à l'instant.
        Edit gone;
        if (!readOnly && ImGui::GetActiveID() == ImGui::GetID(("##" + key).c_str())) {
            gone.left = true;
            ImGui::ClearActiveID();
        }
        if (st.focus == key) st.focus.clear();
        if (st.focusAsk == key) st.focusAsk.clear();
        if (st.focusAsked == key) st.focusAsked.clear();
        if (!lines) {
            writeLine(textTop(face, size, a.y, b.y - a.y));
            return gone;
        }
        const float left = a.x + std::floor(padX * g.k + 0.5f);
        g.dl->PushClipRect(a, b, true);
        float top = a.y + linesPad(face, size, std::floor(padY * g.k + 0.5f));
        for (std::size_t at = 0; at <= buffer.size() && top < b.y; top += size) {
            const std::size_t end = (std::min)(buffer.find('\n', at), buffer.size());
            write(g.dl, face, size, {left, top}, col(ink), buffer.c_str() + at, buffer.c_str() + end);
            at = end + 1;
        }
        g.dl->PopClipRect();
        return gone;
    }
    // Une police penchée ou épaissie faute de mieux (write) : Dear ImGui écrirait son texte tel qu'est son fichier. Tant
    // qu'un champ d'une ligne n'a pas le clavier, son texte est donc écrit ici, comme partout ailleurs, et celui de Dear
    // ImGui est tu ; pendant la saisie, c'est le sien qu'on voit — droit, maigre. De même pour un texte dont on voit la fin.
    const std::string id = "##" + key;
    const bool written = !lines && (tail || face.slant > 0 || face.thick > 0) && ImGui::GetActiveID() != ImGui::GetID(id.c_str());
    ImGui::PushFont(face.font, size);
    const float padTop = lines ? linesPad(face, size, std::floor(padY * g.k + 0.5f)) : (std::max)(0.0f, textTop(face, size, a.y, b.y - a.y) - a.y);
    pushEditStyle(g, std::floor(padX * g.k + 0.5f), padTop, col(ink));
    if (written) ImGui::PushStyleColor(ImGuiCol_Text, IM_COL32(0, 0, 0, 0));
    ImGui::SetCursorScreenPos(a);
    EditHooks hooks;
    hooks.text = &buffer;
    hooks.nudge = nudge;
    ImGuiInputTextFlags flags = ImGuiInputTextFlags_EnterReturnsTrue;
    if (readOnly) flags |= ImGuiInputTextFlags_ReadOnly;
    else flags |= ImGuiInputTextFlags_CallbackResize | pastedTabs();
    if (!lines && !readOnly) flags |= ImGuiInputTextFlags_AutoSelectAll;
    if (nudge) flags |= ImGuiInputTextFlags_CallbackHistory;
    Edit e;
    ImGui::BeginDisabled(!live && !readOnly);
    if (!readOnly && live && st.focusAsk == key) {
        ImGui::SetKeyboardFocusHere();
        st.focusAsk.clear();
        st.focusAsked = key;
        st.focusWait = 4;
    }
    if (lines) {
        e.entered = ImGui::InputTextMultiline(id.c_str(), buffer.data(), buffer.capacity() + 1, {b.x - a.x, b.y - a.y}, flags, readOnly ? nullptr : editCallback, &hooks);
        // Le diagramme en montre une ligne : à l'image suivante, quand Dear ImGui saura la hauteur de ce qui vient d'y être écrit.
        ImGuiWindow* const parent = ImGui::GetCurrentWindow();
        if (!parent->DC.ChildWindows.empty()) {
            ImGuiWindow* const inside = parent->DC.ChildWindows.back();
            st.scrolled[key] = inside->Scroll.y;
            if (int line = 0; takeLine(st, key, line)) {
                const auto count = 1 + std::count(buffer.begin(), buffer.end(), '\n');
                ImGui::SetScrollY(inside, line < 0 || line >= count ? kLowest : size * static_cast<float>(line));
            }
        }
    } else {
        ImGui::SetNextItemWidth(b.x - a.x);
        e.entered = ImGui::InputText(id.c_str(), buffer.data(), buffer.capacity() + 1, flags, readOnly ? nullptr : editCallback, &hooks);
    }
    if (written) writeLine(a.y + padTop);
    ImGui::EndDisabled();
    e.entered = e.entered && live;
    // Entrée laisse le clavier à un champ d'une ligne : ImGui le lui retire le temps de cette image et le lui rend à la
    // suivante, tout son texte choisi. Il ne l'a donc pas quitté.
    e.active = (ImGui::IsItemActive() || (e.entered && !lines)) && !readOnly;
    // Échap rend au champ son texte d'avant la saisie et le quitte : rien n'est alors à prendre.
    e.escaped = !readOnly && ImGui::IsItemDeactivated() && ImGui::IsKeyPressed(ImGuiKey_Escape, false);
    e.left = !readOnly && live && ImGui::IsItemDeactivatedAfterEdit() && !e.entered && !e.escaped;
    if (written) ImGui::PopStyleColor();
    popEditStyle();
    ImGui::PopFont();
    if (readOnly) return e;
    if (live) st.stops.push_back({key, rank, true});
    if (e.active) {
        st.clickTaken = true;
        st.focus = key;
        st.focusVisible = true;
        st.focusAsked.clear();
    } else if (st.focus == key) {
        // Il vient de le recevoir de la touche Tab (ImGui le lui donne à l'image suivante), ou il l'a perdu.
        if (st.focusAsk == key || (st.focusAsked == key && st.focusWait-- > 0)) st.frames = (std::max)(st.frames, 2);
        else {
            st.focus.clear();
            st.focusAsked.clear();
        }
    }
    return e;
}

// ----------------------------------------------------------------------------------------------------------------------
// L'état et l'apparence réglés d'un élément : ses réglages lus (web/js/scale.js, lookOf), pour ce que sa forme en prend
// ----------------------------------------------------------------------------------------------------------------------

// Ce que chaque forme et chaque décor prennent de l'apparence : les clés de leur ligne dans la table des éléments
// (resources/ihm.elements.json, « keys »), dans son ordre. La page n'a pas besoin de cette liste — sa feuille de style ne
// touche que les parties qu'une forme a — ; ici, un réglage qu'une forme ne prend pas n'est pas lu. L'état (« dimmed »,
// « invisible ») est à tous. tests/test_vue_bureau.py tient cette liste d'accord avec la table.
const struct {
    const char* kind;
    const char* keys;
} kLookKeys[] = {
    {"button", "font size bold italic ink fill border borderWidth radius"},
    {"switch", "labelInk font size bold italic ink fill border radius"},
    {"check", "labelInk font size bold italic ink fill border radius"},
    {"led", "labelInk font size bold italic ink"},
    {"field", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"slider", "labelInk font size bold italic ink"},
    {"bar", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"select", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"text", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"list", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"group", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"chart", "labelInk font ink fill border borderWidth radius"},
    {"graph", "labelInk font ink fill border borderWidth radius"},
    {"xy", "labelInk font ink fill border borderWidth radius"},
    {"rocker", "labelInk font size bold italic ink fill border radius"},
    {"toggle", "labelInk font size bold italic ink fill border radius"},
    {"lit", "font size bold italic ink fill border borderWidth radius"},
    {"knob", "labelInk font bold italic ink fill border"},
    {"gauge", "labelInk font bold italic ink"},
    {"tank", "labelInk font size bold italic ink fill border"},
    {"thermo", "labelInk font size bold italic ink fill border"},
    {"big", "labelInk size font bold italic fill border borderWidth radius"},
    {"table", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"tree", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"seven", "labelInk font fill border borderWidth radius"},
    {"clock", "labelInk font ink fill border"},
    {"picture", "labelInk font fill border borderWidth radius"},
    {"files", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"web", "labelInk font size bold italic ink fill border borderWidth radius"},
    {"label", "size bold font italic fill border borderWidth radius"},
    {"frame", "font size bold italic ink fill border borderWidth radius"},
    {"shape", "fill border borderWidth radius"},
    {"image", "border borderWidth radius"},
    {"nav", "font size bold italic ink fill border borderWidth radius"},
    {"goto", "font size bold italic ink fill border borderWidth radius"},
    {"panel", "font size bold italic ink fill border borderWidth radius"},
    {"tabs", "font size bold italic ink fill border borderWidth radius"},
    {"menu", "font size bold italic ink fill border borderWidth radius"},
    {"popup", "font size bold italic ink fill border borderWidth radius"},
};

const char* lookKeys(const std::string& kind)
{
    for (const auto& line : kLookKeys)
        if (kind == line.kind) return line.keys;
    return nullptr;
}

// Cette clé est-elle un mot de la liste ?
bool takesKey(const char* keys, const char* key)
{
    const std::size_t n = std::strlen(key);
    for (const char* at = std::strstr(keys, key); at; at = std::strstr(at + n, key))
        if ((at == keys || at[-1] == ' ') && (at[n] == ' ' || at[n] == '\0')) return true;
    return false;
}

// Un entier réglé dans ses bornes (wholeOf) ; faux, et « out » intact, pour une clé absente, ce qui n'est pas un nombre, ce
// qui sort des bornes.
bool wholeSaid(const JsonValue& props, const char* key, double lo, double hi, float& out)
{
    double said = 0;
    if (!saidNumber(member(props, key), said)) return false;
    const double whole = jsRound(said);
    if (!(whole >= lo && whole <= hi)) return false;
    out = static_cast<float>(whole);
    return true;
}

// La clarté d'une couleur, de 0 (noir) à 1 (blanc) : sa luminance relative (lightOf).
double lightOf(ImU32 color)
{
    const auto part = [&](int shift) {
        const double c = static_cast<double>((color >> shift) & 0xFFu) / 255;
        return c <= 0.04045 ? c / 12.92 : std::pow((c + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * part(0) + 0.7152 * part(8) + 0.0722 * part(16);
}

// L'état et l'apparence d'un élément d'après ses réglages, comme la page les lit (lookOf) : ce qui est mal écrit est sans
// effet. kind : sa forme telle qu'elle est dessinée, ou sa sorte de décor.
Look lookOf(const Palette& c, const JsonValue& props, const std::string& kind)
{
    Look look;
    const auto flag = [&](const char* key, bool wanted) {
        const JsonValue* v = member(props, key);
        return v && v->kind == JsonKind::Bool && v->boolean == wanted;
    };
    const auto said = [&](const char* key) {
        const JsonValue* v = member(props, key);
        return v && v->kind == JsonKind::String ? v->text : std::string();
    };
    look.dimmed = flag("dimmed", true);
    look.invisible = flag("invisible", true);
    const char* keys = lookKeys(kind);
    if (!keys) return look;
    if (takesKey(keys, "font")) {
        const JsonValue* v = member(props, "font");
        if (v && v->kind == JsonKind::String) look.family = familySaid(v->text);
    }
    if (takesKey(keys, "size")) wholeSaid(props, "size", 6, 400, look.size);
    if (takesKey(keys, "bold")) look.weight = flag("bold", true) ? 1 : flag("bold", false) ? -1 : 0;
    if (takesKey(keys, "italic")) look.italic = flag("italic", true);
    ImU32 ink = 0;
    const bool inked = saidColor(c, said("ink"), ink);
    if (takesKey(keys, "ink") && inked) {
        look.inked = true;
        look.ink = ink;
    }
    if (takesKey(keys, "labelInk")) look.labelInked = saidColor(c, said("labelInk"), look.labelInk);
    if (takesKey(keys, "fill")) {
        const std::string fill = said("fill");
        look.filled = saidColor(c, fill, look.fill);
        // Sans couleur de lettres réglée, ce qui s'écrit sur ce fond prend l'encre qui s'y lit (inkOn) : sur une couleur
        // nommée, que chaque thème teint, celle qui s'écrit sur les couleurs ; sur une couleur écrite, la sombre dès que le
        // fond est assez clair.
        if (look.filled && !inked) look.onFill = fill[0] != '#' ? 3 : lightOf(look.fill) > 0.19 ? 1 : 2;
    }
    if (takesKey(keys, "border")) look.edged = saidColor(c, said("border"), look.edge);
    if (takesKey(keys, "borderWidth")) wholeSaid(props, "borderWidth", 0, 20, look.edgeW);
    if (takesKey(keys, "radius")) wholeSaid(props, "radius", 0, 100, look.round);
    return look;
}

// Les polices d'un élément qui se règle la sienne (« font ») : tout ce qu'il écrit la prend, son libellé aussi, et ce
// qu'il écrivait en chasse fixe (.fl-font : --font et --mono).
void dressFonts(Ctx& g, const Look& look)
{
    if (look.family < 0) return;
    g.regular = faceOf(look.family, 400, false);
    g.bold = faceOf(look.family, 600, false);
    g.heavy = faceOf(look.family, 700, false);
    g.mono = g.regular;
    g.tall = tallOf(g.mono);
}

// Habille le contexte où se dessine un élément de l'apparence qu'il se règle : ses polices ; la palette de son corps
// (body) et celle de ce qui s'écrit sur son fond réglé (written), que l'appelant garde le temps du dessin.
void dress(Ctx& g, const Look& look, const std::string& kind, Palette& body, Palette& written)
{
    g.look = look;
    g.page = g.c;
    body = *g.c;
    // .fl-ink > .fe > .fe-body : --ink, --ink-2, --slate. .fl-fill > .fe > .fe-body : --surface, --plot-bg.
    if (look.inked) body.ink = body.ink2 = body.slate = look.ink;
    if (look.filled) body.surface = body.plotBg = look.fill;
    written = body;
    if (look.onFill == 1 || look.onFill == 2) {
        // .fl-on-light, .fl-on-dark : l'encre, la grille et les couleurs de courbes du thème qui va à ce fond.
        const bool dark = look.onFill == 2;
        const Palette& of = dark ? kDark : kLight;
        written.ink = of.ink;
        written.ink2 = of.ink2;
        written.slate = written.plotZero = written.line = of.slate;
        written.plotGrid = written.line2 = dark ? rgb(0xe6eaef, 51) : rgb(0x18222e, 36);   // --grid-on-dark, --grid-on-light
        std::copy(std::begin(of.curves), std::end(of.curves), std::begin(written.curves));
        written.dark = dark;
    } else if (look.onFill == 3) {
        // .fl-on-tint : ce qui s'écrit sur les couleurs.
        written.ink = written.ink2 = written.slate = written.plotZero = written.line = body.onColor;
        written.plotGrid = written.line2 = body.dark ? rgb(0x101419, 64) : rgb(0xffffff, 77);   // --grid-on-color
    }
    if (kind == "group" && look.onFill) body = written;   // un groupe : tout son corps est écrit sur son fond
    g.c = &body;
    g.on = &written;
    dressFonts(g, look);
}

// Ce qu'un essai lit de l'apparence d'un élément (« looks », dans l'état que la fenêtre écrit) : son état, et les fichiers
// de ses polices quand il en règle une, ou une graisse, une pente — penchée, épaissie : faute de mieux.
std::string lookSeen(const Ctx& g, const Look& look, bool flat)
{
    const auto file = [](const Face& face) {
        const std::size_t cut = face.path.find_last_of("/\\");
        std::string name = cut == std::string::npos ? face.path : face.path.substr(cut + 1);
        if (face.slant > 0) name += " (penchée)";
        if (face.thick > 0) name += " (épaissie)";
        return flrt::json_quoted(name);
    };
    std::string out = std::string("{\"dimmed\":") + (look.dimmed ? "true" : "false") + ",\"invisible\":" + (look.invisible ? "true" : "false") + ",\"flat\":" + (flat ? "true" : "false");
    if (look.family >= 0 || look.weight != 0 || look.italic) {
        Ctx own = g;
        own.look = look;
        dressFonts(own, look);
        out += ",\"sans\":" + file(lettered(own, own.regular)) + ",\"mono\":" + file(lettered(own, own.mono)) + ",\"title\":" + file(lettered(own, own.bold));
    }
    return out + "}";
}

// ----------------------------------------------------------------------------------------------------------------------
// Les éléments (web/js/elements.js) : même géométrie que la page — un libellé de 16,8 px, 3 px, puis le corps
// ----------------------------------------------------------------------------------------------------------------------

constexpr float kLabelLine = 16.8f;   // .fe-label : 12 px, interligne 1,4
constexpr float kBodyTop = 19.8f;     // le libellé, puis 3 px
constexpr float kBoxH = 28;           // .fe-box
constexpr float kBarH = 16;           // une barre sans nombre à côté d'elle, dans un groupe ; avec le sien, la ligne de ce nombre (readLine)
constexpr float kAreaH = 63;          // un champ de plusieurs lignes sans hauteur réglée : trois lignes
constexpr float kListH = 92;          // une liste sans hauteur réglée (dans un groupe) : cinq lignes

// La hauteur d'une ligne « normale » d'une police pour un corps de « css » pixels : celle qu'une page donne à ce qui n'a pas
// d'interligne à soi — un bouton, une liste déroulante, la valeur d'une barre. Son ascendante, sa descendante et l'interligne
// qu'elle demande, arrondis chacun, comme un navigateur les compte.
float normalLine(const Face& f, float css)
{
    const float whole = css * f.ratio;
    return std::floor(whole * f.rise + 0.5f) + std::floor(whole * (1 - f.rise) + 0.5f) + std::floor(css * f.gap + 0.5f);
}

// La case d'un élément (.fe-box) avec ce qu'on lui règle : l'épaisseur de son trait, le corps de ses lettres, la hauteur
// de sa ligne et la sienne. Sans taille ni épaisseur réglée, elle garde ses 28 px ; sinon elle suit sa ligne (height: auto ;
// min-height: 28px ; line-height: 1.3) : un afficheur l'écrit en haut de ce que laissent son trait et ses 3 px de marge ; un
// champ de saisie la tient au milieu, jamais plus basse que la ligne normale de sa police ; une liste déroulante n'écoute
// pas l'interligne — sa ligne est la ligne normale de sa police, entre deux pixels à elle.
enum class BoxSort { Output, Input, Select };
struct BoxLook {
    float bw = 1;       // l'épaisseur de son trait
    float css = 13;     // le corps de ses lettres
    float line = 20;    // la hauteur de sa ligne
    float h = kBoxH;    // la sienne
};
BoxLook boxLook(const Ctx& g, float ownBorder, BoxSort sort, const Face& face)
{
    BoxLook b;
    b.bw = edgeWidth(g, ownBorder);
    b.css = sizedOr(g, 13);
    if (g.look.size <= 0 && g.look.edgeW < 0) {
        b.line = kBoxH - 6 - 2 * b.bw;
        return b;
    }
    const float normal = normalLine(face, b.css);
    b.line = sort == BoxSort::Select ? normal + 2 : sort == BoxSort::Input ? (std::max)(1.3f * b.css, normal) : 1.3f * b.css;
    b.h = (std::max)(kBoxH, b.line + 6 + 2 * b.bw);
    return b;
}

// Le haut de ce qui est haut de « tall » dans un corps haut de « h » : au milieu, ou à son haut s'il le dépasse.
float midTop(float y, float h, float tall) { return y + (std::max)(0.0f, (h - tall) / 2); }

// La hauteur d'un bouton (.fe-key) : ses 32 px ; avec une taille ou une épaisseur réglée, celle de son nom (min-height:
// 32px ; une ligne de 1,4 em, 0,2 em dessus et dessous, son trait).
float keyTall(const Ctx& g) { return g.look.size > 0 || g.look.edgeW >= 0 ? (std::max)(32.0f, 1.8f * sizedOr(g, 13) + 2 * edgeWidth(g, 2)) : 32.0f; }

// La ligne de la valeur écrite à côté d'une barre, d'une glissière (.fe-readout), ou dessous quand elles sont debout : la ligne
// normale de sa police — pour ses 13 px à chasse fixe, 15 px dans Cascadia Mono, Consolas ou DejaVu Sans Mono.
float readLine(const Face& face, float css) { return normalLine(face, css); }

// Où va ce qu'on règle : l'emplacement de la variable, ou le champ d'un cluster, qui repart alors tout entier.
struct Sink {
    std::function<bool(const std::string& wire, bool latch, bool held, std::string& refusal)> say;
    std::function<void()> release;
};

// Un élément à dessiner : celui d'une variable, ou celui d'un champ dans un groupe.
struct Spec {
    std::string key;                  // sa clé : « consigne », « reglages/f2 »
    std::string type;
    std::string style;
    std::string name;                 // le nom de sa variable : son libellé, s'il n'en dit pas d'autre
    const JsonValue* props = nullptr; // ses réglages
    std::string base;                 // la base dans laquelle ses entiers s'écrivent
    bool control = false;
    bool global = false;
    bool compact = false;             // un champ d'un groupe : son nom à gauche de son corps
    bool sized = false;               // sa hauteur est réglée : son dessin la remplit (style.css, « La hauteur réglée »)
    int tab = 0;
    const Item* item = nullptr;       // l'élément de la vue, pour un graphe : ce qu'il trace avec sa variable
};

// Ce qu'un tableur, un arbre disent d'eux-mêmes au programme, à la fin de l'image (tellGestures) : ces gestes-là, tous de la
// même sorte, s'il les attend. heard : les attend-il ? Un champ d'un groupe n'est pas un élément : il n'en dit rien.
bool heard(const State& st, const Spec& s, int kind)
{
    if (!s.item || st.hears.empty()) return false;
    return st.hears.count({"#" + s.item->id, kind}) > 0 || (!s.item->loose && s.item->v && st.hears.count({s.item->v->id, kind}) > 0);
}
void noteDoing(State& st, const Spec& s, std::vector<Gesture> gestures)
{
    if (gestures.empty() || !heard(st, s, gestures.front().kind)) return;
    st.doings.push_back({static_cast<int>(s.item - st.vue.items.data()), std::move(gestures)});
}

const JsonValue& noProps()
{
    static const JsonValue* empty = [] {
        auto* v = new JsonValue;
        v->kind = JsonKind::Object;
        return v;
    }();
    return *empty;
}

JsonValue numberValue(double n)
{
    JsonValue v;
    if (std::isfinite(n)) {
        v.kind = JsonKind::Number;
        v.number = n;
    } else {
        v.kind = JsonKind::String;
        v.text = std::isnan(n) ? "NaN" : n > 0 ? "Infinity" : "-Infinity";
    }
    return v;
}

std::string unitSuffix(const JsonValue& props)
{
    const std::string unit = textOf(props, "unit");
    return unit.empty() ? unit : " " + unit;
}

// Règle par le puits, et garde le refus du programme s'il y en a un.
void sayTo(State& st, Part& p, const Sink& sink, const std::string& wire, bool latch = false, bool held = false)
{
    std::string why;
    if (sink.say && !sink.say(wire, latch, held, why)) p.refusal = why.empty() ? std::string("refusé") : why;
    else p.refusal.clear();
    st.frames = 3;
}

// Un champ où l'on écrit garde ce qu'on y tape jusqu'à ce que ce soit pris, qu'on y renonce ou qu'on le quitte. Le reste du
// temps, qu'il ait le clavier ou non, il montre la valeur du programme : celle que le diagramme vient d'écrire, ou de remettre à
// sa valeur initiale (typedIn, web/js/elements.js). cur : cette valeur ; words : comme elle s'y écrit.
void follow(Part& p, const std::string& key, const std::string& cur, std::string words)
{
    const bool news = p.known != cur;
    p.known = cur;
    if (p.active && (p.typing || !news)) return;   // la même, et le clavier ici : ce qu'on y lit est ce qu'on vient d'y taper
    p.invalid = false;
    if (p.text == words) return;
    p.text = std::move(words);
    // Le texte d'un champ qui a le clavier est à ImGui : il faut lui dire de relire le nôtre. Tout l'ancien était choisi, la
    // frappe allait le remplacer : le nouveau l'est aussi ; sinon, le curseur va à sa fin.
    const ImGuiID id = ImGui::GetID(("##" + key).c_str());
    ImGuiInputTextState* const at = p.active && ImGui::GetActiveID() == id ? ImGui::GetInputTextState(id) : nullptr;
    if (!at) return;
    const int from = (std::min)(at->GetSelectionStart(), at->GetSelectionEnd());
    const int to = (std::max)(at->GetSelectionStart(), at->GetSelectionEnd());
    if (from == 0 && to == at->TextLen) at->ReloadUserBufAndSelectAll();
    else at->ReloadUserBufAndMoveToEnd();
}

// before : le texte du champ avant cette image. S'il a changé, on y tape.
void typeInto(Part& p, const std::string& before)
{
    if (p.text == before) return;
    if (!p.typing) p.start = before;
    p.typing = true;
}

// Prend-on à cette image ce que montre le champ ? Quand on l'y valide ; à chaque frappe, si on le veut (live) ; quand on
// quitte le champ après y avoir tapé, sauf si on a repris sa frappe et qu'il est comme il était.
bool taking(const Part& p, const Edit& e, bool live)
{
    return e.entered || (p.typing && (live || (e.left && p.text != p.start)));
}

// Ce qu'on a tapé dans un champ est pris : wire, dit au programme si ce n'est pas la valeur qu'il a déjà. S'il le refuse, le
// champ reprend à l'image suivante la valeur que le programme garde.
void take(State& st, Part& p, const Sink& sink, const std::string& cur, const std::string& wire)
{
    p.typing = false;
    if (wire == cur) return;
    sayTo(st, p, sink, wire);
    p.known = wire;
}

// Un afficheur : la boîte d'un indicateur, au milieu de la hauteur du corps [y, h], son texte en chasse fixe. dashed : une
// commande qui ne se règle pas ici. Son fond est la surface du corps — le fond réglé, s'il y en a un —, et son texte est
// écrit dessus.
void readout(const Ctx& g, State& st, const Spec& s, float x, float y, float w, float h, ImU32 tc, const std::string& shown, bool dashed = false)
{
    const Face face = lettered(g, g.mono);
    BoxLook b = boxLook(g, 1, BoxSort::Output, face);
    if (s.sized) b.h = (std::max)(1.0f, h);
    const float top = midTop(y, h, b.h);
    if (dashed) {
        box(g, x, top, w, b.h, g.c->surface, 0, 0, roundOf(g));
        dashedBox(g, x, top, w, b.h, edgeOf(g, tc), b.bw);
    } else box(g, x, top, w, b.h, g.c->surface, edgeOf(g, tc), b.bw, roundOf(g));
    std::string line = shown;
    for (char& ch : line)
        if (ch == '\n') ch = ' ';
    const float pad = b.bw + 7;
    text(g, face, b.css, b.line, x + pad, top + (b.h - b.line) / 2, g.written().ink, fitted(g, face, b.css, line, w - 2 * pad));
    st.said[s.key] = shown;
}

// --- Booléen : un bouton, un interrupteur, une case, un voyant --------------------------------------------------------

// Le levier d'un interrupteur à levier, d'une seule pièce : son axe (un disque de 10 px), sa tige (6 px de large) et, 14 px
// plus loin, sa boule (14 px) — vers le bas, ou vers le haut. Le contour est suivi dans le sens des aiguilles d'une montre :
// le tour de l'axe d'un bord de la tige à l'autre, puis celui de la boule.
// u : ce qu'y vaut un pixel de ces mesures, plus d'un quand on l'a agrandi (grown).
void lever(const Ctx& g, float cx, float cy, bool up, ImU32 color, float u)
{
    const float a = std::atan2(4.0f, 3.0f);                // où la tige quitte l'axe : à 3 px du milieu, sur un cercle de 5
    const float b = std::atan2(std::sqrt(40.0f), 3.0f);    // où elle rejoint la boule : à 3 px du milieu, sur un cercle de 7
    if (up) {
        g.dl->PathArcTo(spot(g, cx, cy), 5 * u * g.k, -a, IM_PI + a, 18);
        g.dl->PathArcTo(spot(g, cx, cy - 14 * u), 7 * u * g.k, IM_PI - b, 2 * IM_PI + b, 24);
    } else {
        g.dl->PathArcTo(spot(g, cx, cy), 5 * u * g.k, IM_PI - a, 2 * IM_PI + a, 18);
        g.dl->PathArcTo(spot(g, cx, cy + 14 * u), 7 * u * g.k, -b, IM_PI + b, 24);
    }
    g.dl->PathFillConcave(col(color));
}

// Le nombre de signes d'un texte, ses blancs de bord ôtés.
int signs(const std::string& s)
{
    const std::size_t from = s.find_first_not_of(" \t\r\n");
    if (from == std::string::npos) return 0;
    const std::size_t to = s.find_last_not_of(" \t\r\n");
    int n = 0;
    for (std::size_t k = from; k <= to; k += charBytes(s, k)) ++n;
    return n;
}

// Ce que vaut un pixel des mesures d'un voyant, d'une case, d'un interrupteur (wide × tall, d'office) quand sa hauteur est
// réglée : son dessin grandit en gardant ses proportions, tant que le corps le permet. Le texte qui dit son état garde sa
// place à côté — six pixels et demi par signe —, jusqu'à la moitié de la largeur (style.css, « La hauteur réglée », --u).
float grown(const Ctx& g, const Spec& s, float w, float h, float wide, float tall)
{
    if (!s.sized) return 1;
    float room = 0;
    if (!flagOf(*s.props, "hideText", false)) {
        const int letters = (std::max)(signs(textOf(*s.props, "onText", "vrai")), signs(textOf(*s.props, "offText", "faux")));
        if (letters) room = (std::min)(w / 2, static_cast<float>(letters) * 6.5f * sizedOr(g, 12.5f) / 12.5f + 6);
    }
    return (std::max)(0.05f, (std::max)((std::min)(1.0f, (std::min)(h / tall, w / wide)), (std::min)(h / tall, (w - room) / wide)));
}

// L'action mécanique d'un booléen : celle qu'on a réglée, sinon celle de sa forme — un bouton s'arme au relâchement, les
// autres commutent à l'appui. Sur une variable globale, que plusieurs tâches lisent, armer devient commuter au même
// instant (elements.js, actionOf).
std::string boolAction(const JsonValue& props, const std::string& style, bool global)
{
    std::string action = textOf(props, "action");
    static const char* const kActions[] = {"switch-press", "switch-release", "switch-hold", "latch-press", "latch-release", "latch-hold"};
    if (std::find(std::begin(kActions), std::end(kActions), action) == std::end(kActions)) action = style == "button" ? "latch-release" : "switch-press";
    if (global && action.rfind("latch", 0) == 0) action = "switch" + action.substr(5);
    return action;
}

void bodyBool(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h)
{
    const ImU32 tc = typeColor(*g.c, st.vue.types, s.type);
    Part& p = st.parts[s.key];
    const bool now = value && value->kind == JsonKind::Bool && value->boolean;
    const std::string action = boolAction(*s.props, s.style, s.global);
    const bool holds = action == "switch-hold" || action == "latch-hold";
    if (!(p.down && holds)) p.on = now;   // tenu : le doigt décide
    const auto say = [&](bool b, bool latch = false, bool held = false) {
        p.on = b;
        sayTo(st, p, sink, b ? "true" : "false", latch, held);
    };
    const auto press = [&](bool byKey) {
        p.down = true;
        p.byKey = byKey;
        if (action == "switch-press") say(!p.on);
        else if (action == "switch-hold") say(true);
        else if (action == "latch-press") say(true, true);
        else if (action == "latch-hold") say(true, true, true);
        st.frames = 3;
    };
    const auto let = [&](bool over) {
        if (!p.down) return;
        p.down = false;
        if (action == "switch-release" && over) say(!p.on);
        else if (action == "switch-hold") say(false);
        else if (action == "latch-release" && over) say(true, true);
        else if (action == "latch-hold" && sink.release) sink.release();
        st.frames = 3;
    };
    const auto behave = [&](float bx, float by, float bw, float bh) {
        if (!s.control) return Touch();
        const Touch t = hotZone(g, st, s.key, bx, by, bw, bh, s.tab);
        if (t.pressed && !p.down) press(t.byKey);
        else if (t.released && p.down && p.byKey == t.byKey) let(t.over);
        if (p.down && ((p.byKey && !t.focus) || g.inert || g.leaving)) let(false);   // le clavier est parti ailleurs, le diagramme a fini, ou son écran s'en va
        return t;
    };

    if (s.style == "button" || s.style == "lit") {
        // Le bouton porte son nom ; enfoncé, il descend de ses 3 px d'ombre et prend la couleur de son type. Un bouton
        // lumineux porte en plus une lampe, qui dit sa valeur : vrai, il reste enfoncé, mais clair, sa lampe allumée de la
        // couleur qu'il se donne (« color »), celle de son type sinon. Rien ne garde sa place à l'ombre d'un bouton
        // lumineux dont la hauteur n'est pas réglée : elle dépasse sous lui, comme dans la page.
        // Ce qu'on lui règle : son fond relâché, sa bordure — et son ombre, qui en a la couleur et les coins —, ses lettres,
        // et sa hauteur avec elles (keyTall) — ou sa hauteur même. Enfoncé, il garde la couleur de son type, et son nom la
        // couleur qui s'écrit sur les couleurs : ni le fond réglé ni l'encre qui s'y lit ne le suivent là. Un nom trop long,
        // coupé, part de la gauche.
        const bool lamp = s.style == "lit";
        const Face face = lettered(g, g.bold);
        const float css = sizedOr(g, 13);
        const float bw = edgeWidth(g, 2);
        const float tall = s.sized ? (std::max)(1.0f, h - 3) : keyTall(g);
        const float top = midTop(y, h, tall + (lamp && !s.sized ? 0.0f : 3.0f));
        const Touch t = behave(x, top, w, tall + 3);
        const bool sunk = p.on || (p.down && (p.byKey || t.hovered));
        const bool full = sunk && !(lamp && p.on);   // plein de sa couleur : enfoncé — sauf le bouton lumineux allumé
        const float dy = sunk ? 3.0f : 0.0f;
        const ImU32 edge = edgeOf(g, tc);
        const float round = roundOf(g);
        if (!sunk) {
            // Son ombre : les 3 px qui dépassent dessous.
            if (round > 0) box(g, x, top + 3, w, tall, edge, 0, 0, round);
            else box(g, x, top + tall, w, 3, edge, 0, 0);
        }
        const ImU32 pale = mix(tc, g.c->surface, 0.09f);
        box(g, x, top + dy, w, tall, full ? tc : sunk ? pale : fillOf(g, pale), edge, bw, round);
        const std::string name = orElse(textOf(*s.props, "text"), s.name);
        const ImU32 ink = full ? g.c->onColor : g.written().ink;
        if (lamp) {
            // La lampe (14 px), 8 px, puis le nom : ensemble, au milieu de ce que laissent le trait et ses 12 px de marge.
            const float room = (std::max)(0.0f, w - 24 - 2 * bw);
            const std::string shown = fitted(g, face, css, name, (std::max)(0.0f, room - 22));
            const float start = x + bw + 12 + (room - 22 - textWidth(g, face, css, shown)) / 2;
            ImU32 glow = tc;
            saidColor(*g.c, textOf(*s.props, "color"), glow);
            const ImVec2 centre = spot(g, start + 7, top + dy + tall / 2);
            const float ring = g.T(1);
            g.dl->AddCircleFilled(centre, 7 * g.k - ring, col(p.on ? glow : g.c->ledOff), 28);
            g.dl->AddCircle(centre, 7 * g.k - ring / 2, col(g.written().ink), 28, ring);
            text(g, face, css, tall, start + 22, top + dy, ink, shown);
        } else {
            const std::string shown = fitted(g, face, css, name, w - 24 - 2 * bw);
            text(g, face, css, tall, x + bw + 12, top + dy, ink, shown, shown == name ? 1 : 0, w - 24 - 2 * bw);
        }
        if (t.ring) focusRing(g, x, top + dy, w, tall, 2);
        // Ce qu'un essai en lit : son nom ; et, pour un bouton lumineux, sa lampe.
        st.said[s.key] = lamp ? name + (p.on ? " (allumé)" : " (éteint)") : name;
        return;
    }
    // Son état, écrit à côté (.fe-state) : il prend les lettres qu'on règle, et l'encre du corps ; il n'est pas écrit sur le
    // fond réglé. La forme elle-même prend la couleur de sa bordure et l'arrondi de ses coins ; son fond, quand elle en a
    // un, est la surface du corps.
    const std::string state = p.on ? textOf(*s.props, "onText", "vrai") : textOf(*s.props, "offText", "faux");
    const Face stateFace = lettered(g, g.regular);
    const float stateCss = sizedOr(g, 12.5f);
    const ImU32 edge = edgeOf(g, tc);
    const float round = roundOf(g);
    // Leurs mesures d'office, et ce qu'un de leurs pixels vaut dans la hauteur qu'on règle (grown).
    static const struct { const char* style; float w; float h; } kDrawn[] = {{"switch", 46, 22}, {"rocker", 58, 28}, {"toggle", 26, 46}, {"check", 22, 22}};
    float wide = 20;
    float tall = 20;
    for (const auto& d : kDrawn) {
        if (s.style != d.style) continue;
        wide = d.w;
        tall = d.h;
    }
    const float u = grown(g, s, w, h, wide, tall);
    wide *= u;
    tall *= u;
    // Un trait agrandi : un nombre entier de pixels, sans arrondir au-dessus, comme une page.
    const auto stroke = [&](float t) { return u == 1 ? t : (std::max)(1.0f, std::floor(t * u * g.k)) / g.k; };
    const float top = y + (std::max)(0.0f, (h - tall) / 2);
    const Touch t = s.style == "led" ? Touch() : behave(x, top, wide, tall);
    if (s.style == "switch") {
        box(g, x, top, wide, tall, p.on ? mix(tc, g.c->surface, 0.22f) : g.c->surface, edge, stroke(2), round);
        box(g, x + (p.on ? 28 : 4) * u, top + 4 * u, 14 * u, 14 * u, p.on ? tc : g.c->slate2, 0, 0, roundOf(g, 4));
    } else if (s.style == "rocker") {
        // Un interrupteur à bascule : deux moitiés de 26 px, « O » et « I », qu'un trait sépare ; celle de son état est
        // pleine — grise pour « O », de la couleur de son type pour « I ».
        // Sur un fond réglé, la moitié « O » se teinte de l'encre qui s'y lit, et ses deux lettres la prennent. Ses moitiés
        // suivent, en dedans du trait, l'arrondi de ses coins.
        const Palette& on = g.written();
        const float bw = stroke(2);
        const float inner = roundOf(g, bw);
        const float half = x + bw + (wide - 3 * bw) / 2;   // le trait qui les sépare
        box(g, x, top, wide, tall, g.c->surface, edge, bw, round);
        if (p.on) slab(g, half, top + bw, x + wide - bw - half, tall - 2 * bw, tc, inner, ImDrawFlags_RoundRight);
        else slab(g, x + bw, top + bw, half - x - bw, tall - 2 * bw, g.look.filled ? mix(on.ink, g.c->surface, 0.14f) : g.c->panel2, inner, ImDrawFlags_RoundLeft);
        box(g, half, top + bw, bw, tall - 2 * bw, edge, 0, 0);
        text(g, g.bold, 12 * u, 24 * u, x + 2 * u, top + 2 * u, p.on ? on.slate : on.ink, "O", 1, 26 * u);
        text(g, g.bold, 12 * u, 24 * u, x + 30 * u, top + 2 * u, p.on ? g.c->onColor : g.look.onFill ? on.ink : g.c->slate, "I", 1, 26 * u);
    } else if (s.style == "toggle") {
        // Un interrupteur à levier : le levier pointe vers le bas, et vers le haut quand la valeur est vraie ; il prend alors
        // la couleur de son type, et son boîtier s'en teinte.
        box(g, x, top, wide, tall, p.on ? mix(tc, g.c->surface, 0.22f) : g.c->surface, edge, stroke(2), round);
        lever(g, x + 13 * u, top + 23 * u, p.on, p.on ? tc : g.c->slate2, u);
    } else if (s.style == "check") {
        box(g, x, top, wide, tall, g.c->surface, edge, stroke(s.control ? 2.0f : 1.0f), round);
        if (p.on) {
            // Sa coche : deux côtés d'un rectangle de 9 px sur 15, tourné d'un huitième de tour (.fe-check::after).
            const float in = s.control ? 2.0f : 1.0f;
            const float cx = x + (in + 9.5f) * u;
            const float cy = top + (in + 7.5f) * u;
            const ImVec2 points[3] = {spot(g, cx - 7.42f * u, cy + 1.06f * u), spot(g, cx - 2.12f * u, cy + 6.36f * u), spot(g, cx + 7.42f * u, cy - 3.18f * u)};
            g.dl->AddPolyline(points, 3, col(tc), 3 * u * g.k);
        }
    } else {
        // Un voyant : un disque de 20 px — un carré, s'il le dit (« shape ») —, cerclé d'encre, puis d'un anneau de 3 px de
        // la couleur du fond. Allumé, il prend la couleur qu'il se donne (« color »), le vert des booléens sinon.
        ImU32 lit = g.c->tBool;
        saidColor(*g.c, textOf(*s.props, "color"), lit);
        const ImU32 light = p.on ? lit : g.c->ledOff;
        if (textOf(*s.props, "shape") == "square") {
            const float in = stroke(1) + 3 * u;
            box(g, x, top, wide, tall, g.c->surface, g.c->ink, stroke(1));
            box(g, x + in, top + in, wide - 2 * in, tall - 2 * in, light, 0, 0);
        } else {
            const ImVec2 centre = spot(g, x + 10 * u, top + 10 * u);
            const int sides = (std::max)(40, static_cast<int>(25 * u * g.k));
            const float ring = 10 * u * g.k - g.T(stroke(1));
            g.dl->AddCircleFilled(centre, 10 * u * g.k, col(g.c->ink), sides);
            g.dl->AddCircleFilled(centre, ring, col(g.c->surface), sides);
            g.dl->AddCircleFilled(centre, ring - 3 * u * g.k, col(light), sides);
        }
    }
    if (t.ring) focusRing(g, x, top, wide, tall, 2);
    if (!flagOf(*s.props, "hideText", false)) text(g, stateFace, stateCss, tall, x + wide + 6, top, g.c->ink2, fitted(g, stateFace, stateCss, state, w - wide - 6));
    st.said[s.key] = state;
}

// --- Nombre : un champ et ses deux pas, une glissière, une barre, un réservoir, un thermomètre, un cadran, un bouton
// rotatif, un grand afficheur ------------------------------------------------------------------------------------------

// Une couleur, comme une feuille de style l'écrit : « #c00000 ».
std::string colorText(ImU32 c)
{
    char buf[8];
    std::snprintf(buf, sizeof buf, "#%02x%02x%02x", static_cast<unsigned>(c & 0xFFu), static_cast<unsigned>((c >> 8) & 0xFFu), static_cast<unsigned>((c >> 16) & 0xFFu));
    return buf;
}

// Ce qu'un élément gradué montre de son échelle, pour les essais (« scales », dans l'état que la fenêtre écrit) : ses
// bornes ; ses graduations et ce qu'elles écrivent — celles qui s'effacent, par leur rang — ; ses zones de couleur ; son
// repère ; la part que sa valeur atteint, et la couleur qu'elle y prend.
std::string scaleSeen(const Range& r, bool scaled, const Marks& marks, const std::vector<std::string>& texts, const std::vector<bool>& hidden, const std::vector<Zone>& zones, bool marked,
                      double mark, double part, ImU32 color)
{
    const auto list = [](const std::vector<double>& values) {
        std::string out = "[";
        for (std::size_t k = 0; k < values.size(); ++k) out += (k ? "," : "") + flrt::shortest_text(values[k]);
        return out + "]";
    };
    std::string out = "{\"from\":" + flrt::shortest_text(r.from) + ",\"to\":" + flrt::shortest_text(r.to) + ",\"flat\":" + (r.flat ? "true" : "false") + ",\"scaled\":" + (scaled ? "true" : "false");
    out += ",\"major\":" + list(marks.major) + ",\"minor\":" + list(marks.minor) + ",\"texts\":[";
    for (std::size_t k = 0; k < texts.size(); ++k) out += (k ? "," : "") + flrt::json_quoted(texts[k]);
    out += "],\"hidden\":[";
    bool first = true;
    for (std::size_t k = 0; k < hidden.size(); ++k) {
        if (!hidden[k]) continue;
        out += (first ? "" : ",") + std::to_string(k);
        first = false;
    }
    out += "],\"zones\":[";
    for (std::size_t k = 0; k < zones.size(); ++k)
        out += (k ? ",[" : "[") + flrt::shortest_text(zones[k].from) + "," + flrt::shortest_text(zones[k].to) + "," + flrt::json_quoted(colorText(zones[k].color)) + "]";
    out += "],\"mark\":" + (marked ? flrt::shortest_text(mark) : std::string("null")) + ",\"part\":" + flrt::shortest_text(part) + ",\"color\":" + flrt::json_quoted(colorText(color)) + "}";
    return out;
}

// De deux graduations écrites qui se chevaucheraient, la seconde s'efface — sauf la première et la dernière de l'échelle,
// qui restent toujours (elements.js, thinLabels). spans : où chacune commence et finit le long de l'échelle, en pixels du
// modèle ; il en faut trois pixels entre deux voisines.
std::vector<bool> thinned(const std::vector<std::pair<float, float>>& spans)
{
    std::vector<bool> hidden(spans.size(), false);
    if (spans.size() < 3) return hidden;
    const auto apart = [](const std::pair<float, float>& a, const std::pair<float, float>& b) { return a.second + 3 <= b.first || b.second + 3 <= a.first; };
    const std::pair<float, float> last = spans.back();
    std::pair<float, float> kept = spans.front();
    for (std::size_t k = 1; k + 1 < spans.size(); ++k) {
        if (apart(kept, spans[k]) && apart(spans[k], last)) kept = spans[k];
        else hidden[k] = true;
    }
    return hidden;
}

// Une forme arrondie en haut, droite en bas, en pixels de la fenêtre : le tube d'un thermomètre, ce qui le remplit. Plus
// basse que son arrondi, elle le réduit à sa hauteur, comme une page le fait.
void roundedTop(const Ctx& g, float left, float top, float right, float bottom, ImU32 color)
{
    if (bottom <= top || right <= left) return;
    const float r = (std::min)((right - left) / 2, bottom - top);
    g.dl->PathArcTo({left + r, top + r}, r, IM_PI, IM_PI * 1.5f, 8);
    g.dl->PathArcTo({right - r, top + r}, r, IM_PI * 1.5f, IM_PI * 2, 8);
    g.dl->PathLineTo({right, bottom});
    g.dl->PathLineTo({left, bottom});
    g.dl->PathFillConvex(col(color));
}

// Un arrêt de ce qui peint une barre d'un bout à l'autre de son échelle : sa part de l'échelle, de 0 à 1, et sa couleur.
struct Tint {
    float at = 0;
    ImU32 color = 0;
};

// Ce qui est rempli prend la couleur de la zone où tombe la valeur ; ou bien (« paint ») chaque zone y garde la sienne, à sa
// place (« zones »), ou elles s'y fondent l'une dans l'autre (« blend »). Rend alors les arrêts d'un dégradé tout le long de
// l'échelle, du bas vers le haut — own : la couleur de l'élément, sous la première zone. Rien : une seule couleur (scale.js,
// stopsOf).
std::vector<Tint> stopsOf(const JsonValue& props, const std::vector<Zone>& zones, const Range& range, ImU32 own)
{
    std::vector<Tint> stops;
    const std::string paint = textOf(props, "paint");
    if (zones.empty() || (paint != "zones" && paint != "blend")) return stops;
    if (partOf(range, zones.front().from) > 0) stops.push_back({0, own});
    for (const Zone& z : zones) {
        const float at = static_cast<float>(partOf(range, z.from));
        if (paint == "zones" && !stops.empty()) stops.push_back({at, stops.back().color});
        stops.push_back({at, z.color});
    }
    stops.push_back({1, stops.back().color});
    return stops;
}

// Une boîte de la fenêtre dont certains coins sont arrondis : en haut à gauche, puis dans le sens des aiguilles d'une montre.
void cornered(const Ctx& g, ImVec2 a, ImVec2 b, float r, bool tl, bool tr, bool br, bool bl, ImU32 color)
{
    const auto corner = [&](bool round, float x, float y, float sx, float sy, float from) {
        if (round && r > 0) g.dl->PathArcTo({x + sx * r, y + sy * r}, r, from, from + IM_PI / 2, 8);
        else g.dl->PathLineTo({x, y});
    };
    corner(tl, a.x, a.y, 1, 1, IM_PI);
    corner(tr, b.x, a.y, -1, 1, IM_PI * 1.5f);
    corner(br, b.x, b.y, -1, -1, 0);
    corner(bl, a.x, b.y, 1, -1, IM_PI / 2);
    g.dl->PathFillConvex(color);
}

// Peint de ces arrêts ce qui est rempli d'une barre : la boîte [a, b], en pixels de la fenêtre, dont l'échelle va du pixel
// « zero » au pixel « whole » — vers la droite, ou vers le haut (up). r0, r1 : l'arrondi de ses coins là où elle commence, et
// là où elle finit. Chaque arrêt tombe sur un pixel entier ; entre deux, la couleur passe de l'une à l'autre.
void paintAlong(const Ctx& g, const std::vector<Tint>& stops, ImVec2 a, ImVec2 b, float zero, float whole, bool up, float r0, float r1)
{
    const float from = up ? b.y : a.x;
    const float to = up ? a.y : b.x;
    const float way = up ? -1.0f : 1.0f;
    const float length = (to - from) * way;
    if (stops.empty() || length <= 0 || (up ? b.x - a.x : b.y - a.y) <= 0 || zero == whole) return;
    // Ses bouts arrondis se dessinent à part, sur ces longueurs-ci.
    const float cap0 = (std::min)(length, std::ceil(r0));
    const float cap1 = (std::min)(length - cap0, std::ceil(r1));
    const auto slice = [&](float p, float q) { return up ? ImVec4(a.x, q, b.x, p) : ImVec4(p, a.y, q, b.y); };
    for (std::size_t k = 1; k < stops.size(); ++k) {
        const Tint& s0 = stops[k - 1];
        const Tint& s1 = stops[k];
        const auto pixel = [&](float at) {
            const float p = std::floor(zero + (whole - zero) * at + 0.5f);
            return way > 0 ? (std::max)(from, (std::min)(to, p)) : (std::min)(from, (std::max)(to, p));
        };
        // La couleur de ce pas du dégradé à ce pixel.
        const auto shade = [&](float p) {
            const float at = (p - zero) / (whole - zero);
            const float part = s1.at > s0.at ? (std::max)(0.0f, (std::min)(1.0f, (at - s0.at) / (s1.at - s0.at))) : 1.0f;
            return col(mix(s1.color, s0.color, part));
        };
        const float p = pixel(s0.at);
        const float q = pixel(s1.at);
        // Ce qui en tombe entre les deux bouts : un rectangle, d'une couleur à l'autre.
        const float m0 = way * (std::max)(way * p, way * (from + way * cap0));
        const float m1 = way * (std::min)(way * q, way * (to - way * cap1));
        if ((m1 - m0) * way > 0) {
            const ImVec4 r = slice(m0, m1);
            const ImU32 c0 = shade(m0);
            const ImU32 c1 = shade(m1);
            if (up) g.dl->AddRectFilledMultiColor({r.x, r.y}, {r.z, r.w}, c1, c1, c0, c0);
            else g.dl->AddRectFilledMultiColor({r.x, r.y}, {r.z, r.w}, c0, c1, c1, c0);
        }
        // Ce qui en tombe dans un bout arrondi : ce bout, vu à travers ce pas seulement, chacun de ses points à sa couleur.
        for (int end = 0; end < 2; ++end) {
            const float c0 = end ? to - way * cap1 : from;
            const float c1 = end ? to : from + way * cap0;
            const float e0 = way * (std::max)(way * p, way * c0);
            const float e1 = way * (std::min)(way * q, way * c1);
            if ((e1 - e0) * way <= 0) continue;
            const ImVec4 seen = slice(e0, e1);
            // Un pixel de plus du côté droit de ce bout : ce qu'il a de fondu à son bord tombe hors de ce qu'on voit.
            const ImVec4 r = slice(end ? c0 - way : c0, end ? c1 : c1 + way);
            g.dl->PushClipRect({seen.x, seen.y}, {seen.z, seen.w}, true);
            const int first = g.dl->VtxBuffer.Size;
            const float round = (std::min)(end ? r1 : r0, (std::min)((c1 - c0) * way, (up ? b.x - a.x : b.y - a.y) / 2));
            if (up) cornered(g, {r.x, r.y}, {r.z, r.w}, round, end == 1, end == 1, end == 0, end == 0, shade(e0));
            else cornered(g, {r.x, r.y}, {r.z, r.w}, round, end == 0, end == 1, end == 1, end == 0, shade(e0));
            for (ImDrawVert* v = g.dl->VtxBuffer.Data + first; v < g.dl->VtxBuffer.Data + g.dl->VtxBuffer.Size; ++v)
                v->col = (v->col & IM_COL32_A_MASK) | (shade(up ? v->pos.y : v->pos.x) & ~IM_COL32_A_MASK);
            g.dl->PopClipRect();
        }
    }
}

// Le couvercle d'un réservoir (« lid »), au-dessus de sa cuve, dont le haut est à « top » : une plaque et sa poignée (« flat »,
// 10 px), ou un dôme posé sur un filet (« dome », 16 px). lidTall : sa hauteur ; nulle, le réservoir est ouvert.
float lidTall(const JsonValue& props)
{
    const std::string lid = textOf(props, "lid");
    return lid == "flat" ? 10.0f : lid == "dome" ? 16.0f : 0.0f;
}
void drawLid(const Ctx& g, bool dome, float x, float top, float w, ImU32 rim, ImU32 inside)
{
    if (!dome) {
        box(g, x, top - 5, w, 5, rim, 0, 0);
        const float at = x + w / 2 - 11;
        box(g, at, top - 10, 22, 2, rim, 0, 0);
        box(g, at, top - 8, 2, 4, rim, 0, 0);
        box(g, at + 20, top - 8, 2, 4, rim, 0, 0);
        return;
    }
    const float left = g.X(x);
    const float right = g.X(x + w);
    const float base = g.Y(top);
    const float rx = (right - left) / 2;
    const float ry = base - g.Y(top - 16);
    const float t = g.T(2);
    if (rx <= t || ry <= t) return;
    // Deux demi-ellipses de même centre : son trait, puis ce qu'il entoure ; et le filet d'un pixel sur lequel il pose.
    const auto half = [&](float ax, float ay, ImU32 color) {
        constexpr int kSteps = 48;
        for (int k = 0; k <= kSteps; ++k) {
            const float a = IM_PI + IM_PI * static_cast<float>(k) / kSteps;
            g.dl->PathLineTo({left + rx + ax * std::cos(a), base + ay * std::sin(a)});
        }
        g.dl->PathFillConvex(col(color));
    };
    half(rx, ry, rim);
    half(rx - t, ry - t, inside);
    g.dl->AddRectFilled({left, base - g.T(1)}, {right, base}, col(rim));
}

// Une barre, un réservoir, un thermomètre : une valeur le long d'une échelle (elements.js, levelElement). Couchée et sans
// graduation, une barre reste ce qu'elle a toujours été : la barre, puis sa valeur. Graduée, son échelle est dessous.
// Le nombre d'un élément debout, écrit dessous, au milieu : ses lignes. Comme dans la page, plus large que l'élément il passe
// à la ligne à ses espaces — avant son unité —, et la piste lui laisse ces lignes ; un mot plus large que l'élément le
// dépasse des deux côtés.
std::vector<std::string> readLines(const Ctx& g, const Face& face, float css, const std::string& shown, float w)
{
    std::vector<std::string> lines;
    std::string line;
    std::size_t at = 0;
    while (at < shown.size()) {
        std::size_t end = shown.find(' ', at);
        if (end == std::string::npos) end = shown.size();
        if (end > at) {
            const std::string word = shown.substr(at, end - at);
            const std::string longer = line.empty() ? word : line + " " + word;
            if (line.empty() || textWidth(g, face, css, longer) <= w) line = longer;
            else {
                lines.push_back(line);
                line = word;
            }
        }
        at = end + 1;
    }
    lines.push_back(line);   // une ligne au moins : la place du nombre est gardée
    return lines;
}

// Debout, la valeur est dessous, les graduations à gauche ; un réservoir est large, ouvert en haut ou sous son couvercle, un
// thermomètre a un tube et sa boule. Ce qui est rempli prend la couleur de la zone où tombe la valeur, ou celles de ses zones
// (stopsOf). La hauteur qu'on règle à une barre couchée est la sienne, ses graduations comprises ; debout, elle prend, comme le
// tube d'un thermomètre, ce qu'on ajoute à sa largeur d'office (style.css, « La hauteur réglée »).
void bodyLevel(const Ctx& g, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h, ImU32 tc)
{
    const JsonValue& props = *s.props;
    const Range range = rangeOf(props);
    const bool upright = isUpright(s.style, props);
    const std::vector<Zone> zones = zonesOf(*g.c, props, range);
    const double now = numberOr(value, 0);
    const double part = partOf(range, now);
    const float filled = static_cast<float>(part);
    ImU32 fill = tc;
    zoneAt(zones, now, fill);
    const std::vector<Tint> stops = stopsOf(props, zones, range, tc);
    const bool digits = flagOf(props, "readout", true);
    const std::string shown = shownText(st.vue.types, s.type, value, &props, s.base) + unitSuffix(props);
    const bool scaled = scaleShown(s.style, props) && !range.flat;
    Marks marks;
    std::vector<std::string> texts;
    if (scaled) {
        marks = marksOf(range, saidDivisions(props), !isFloatBase(splitType(s.type).base));
        for (const double v : marks.major) texts.push_back(markText(v, marks.step));
    }
    double mark = 0;
    const bool marked = saidNumber(member(props, "mark"), mark) && !range.flat && mark >= range.from && mark <= range.to;
    const float markAt = static_cast<float>(partOf(range, mark));
    std::vector<bool> hidden(texts.size(), false);
    const ImU32 slate = g.c->slate;
    const float one = g.T(1);
    st.said[s.key] = shown;
    // Ce qu'on lui règle : les lettres de sa valeur ; la couleur du trait de sa barre — et, pour une barre seulement, son
    // épaisseur et l'arrondi de ses coins, que ce qui la remplit suit en dedans. Sa surface est celle du corps.
    const Face face = lettered(g, g.mono);
    const float css = sizedOr(g, 13);
    const float line = readLine(face, css);
    const ImU32 rim = edgeOf(g, tc);
    const float bw = s.style == "bar" ? edgeWidth(g, 1) : 1.0f;
    const float round = s.style == "bar" ? roundOf(g) : 0.0f;
    const float inset = bw > 0 ? g.T(bw) : 0.0f;

    if (!upright) {
        marks.minor.clear();                         // couchée, une échelle n'a que ses grands traits
        const float barH = s.sized ? (std::max)(4.0f, h - (scaled ? 17.0f : 0.0f)) : (std::max)(14.0f, 2 * bw);
        const float block = scaled ? barH + 17 : barH;                 // la barre, et son échelle dessous
        const float rowH = s.sized ? (std::max)(block, h) : (std::max)(block, digits ? line : kBarH);   // … ou la ligne de son nombre, plus haute
        const float top = y + (std::max)(0.0f, (h - rowH) / 2);
        const float readW = digits ? (std::max)(textWidth(g, face, css, "000000"), textWidth(g, face, css, shown)) : 0.0f;
        const float trackW = digits ? (std::max)(20.0f, w - 6 - readW) : w;
        const float barTop = top + (rowH - block) / 2;
        box(g, x, barTop, trackW, barH, g.c->surface, rim, bw, round);
        {
            const ImVec2 a{g.X(x) + inset, g.Y(barTop) + inset};
            const ImVec2 b{g.X(x + bw + (trackW - 2 * bw) * filled), g.Y(barTop + barH) - inset};
            const float corners = (std::min)(roundOf(g, 1) * g.k, (std::min)(b.x - a.x, b.y - a.y) / 2);
            if (!stops.empty()) paintAlong(g, stops, a, b, a.x, g.X(x + trackW) - inset, false, corners, corners);
            else if (b.x > a.x && b.y > a.y) g.dl->AddRectFilled(a, b, col(fill), corners);
        }
        // Le repère : un trait en travers de la barre, qui la dépasse de 2 px.
        if (marked) box(g, x + bw - 1 + (trackW - 2 * bw) * markAt, barTop - 2, 2, barH + 4, g.c->err, 0, 0);
        if (scaled) {
            // Un trait par division, et sa valeur dessous : la première part du bord, la dernière y finit, les autres sont
            // au milieu de leur trait.
            const float below = barTop + barH;
            std::vector<float> lefts;
            std::vector<std::pair<float, float>> spans;
            for (std::size_t k = 0; k < marks.major.size(); ++k) {
                const float at = x + trackW * static_cast<float>(partOf(range, marks.major[k]));
                const float tw = textWidth(g, g.mono, 10.5f, texts[k]);
                const float left = k == 0 ? at : k + 1 == marks.major.size() ? at - tw : at - tw / 2;
                lefts.push_back(left);
                spans.emplace_back(left, left + tw);
                const float tick = g.X(at - 0.5f);
                g.dl->AddRectFilled({tick, g.Y(below + 1)}, {tick + one, g.Y(below + 5)}, col(slate));
            }
            hidden = thinned(spans);
            for (std::size_t k = 0; k < texts.size(); ++k)
                if (!hidden[k]) text(g, g.mono, 10.5f, 10.5f, lefts[k], below + 6, slate, texts[k]);
        }
        if (digits) text(g, face, css, rowH, x + trackW + 6, top, g.c->ink, shown, 2, readW);
        st.scales[s.key] = scaleSeen(range, scaled, marks, texts, hidden, zones, marked, mark, part, fill);
        return;
    }

    // Debout : la piste prend la hauteur que la valeur, dessous, lui laisse ; graduée, elle garde 6 px en haut et en bas,
    // pour ses nombres. L'échelle a la largeur de sa plus longue graduation ; elle et la colonne sont au milieu.
    const bool tank = s.style == "tank";
    const bool thermo = s.style == "thermo";
    const std::vector<std::string> lines = digits ? readLines(g, face, css, shown, w) : std::vector<std::string>();
    const float readH = static_cast<float>(lines.size()) * line;
    const float trackH = (std::max)(1.0f, h - (digits ? readH + 4 : 0.0f));
    const float pad = scaled ? 6.0f : 0.0f;
    const float lid = tank ? lidTall(props) : 0.0f;   // le couvercle est au-dessus de l'échelle
    const float top = y + pad + lid;
    const float tall = (std::max)(1.0f, trackH - 2 * pad - lid);
    float scaleW = 0;
    if (scaled) {
        std::size_t longest = 1;
        for (const std::string& t : texts) longest = (std::max)(longest, t.size());
        scaleW = (static_cast<float>(longest) + 1.5f) * textWidth(g, g.mono, 10.5f, "0");
    }
    const float side = scaled ? scaleW + 3 : 0.0f;
    // Ce que vaut un pixel des mesures d'un thermomètre, qui grossit avec sa largeur tant que sa hauteur le permet.
    const float u = thermo && s.sized ? (std::max)(1.0f, (std::min)((w - 66) / 24, h / 110)) : 1.0f;
    const float barW = s.sized ? (std::max)(14.0f, (std::min)(w - 66, w - side)) : 14.0f;
    const float columnW = tank ? (std::max)(0.0f, w - side) : thermo ? 24 * u : barW;
    const float start = x + (w - side - columnW) / 2;
    const float columnX = start + side;
    // La hauteur le long de laquelle la valeur monte : celle du tube, pour un thermomètre, que sa boule raccourcit de 20 px.
    const float span = thermo ? (std::max)(1.0f, tall - 20 * u) : tall;
    if (scaled) {
        const auto level = [&](double v) { return top + span - span * static_cast<float>(partOf(range, v)); };
        const float edge = start + scaleW;
        for (const double v : marks.minor) {
            const float tick = g.Y(level(v) - 0.5f);
            g.dl->AddRectFilled({g.X(edge - 3), tick}, {g.X(edge), tick + one}, col(g.c->slate2));
        }
        std::vector<std::pair<float, float>> spans;
        for (const double v : marks.major) spans.emplace_back(level(v) - 5.25f, level(v) + 5.25f);
        hidden = thinned(spans);
        for (std::size_t k = 0; k < marks.major.size(); ++k) {
            const float at = level(marks.major[k]);
            const float tick = g.Y(at - 0.5f);
            g.dl->AddRectFilled({g.X(edge - 5), tick}, {g.X(edge), tick + one}, col(slate));
            if (!hidden[k]) text(g, g.mono, 10.5f, 10.5f, start, at - 5.25f, slate, texts[k], 2, scaleW - 8);
        }
    }
    if (thermo) {
        // Un tube de 10 px, arrondi en haut, ouvert en bas sur sa boule de 24 px, qui le recouvre de 4 px.
        const float tubeX = columnX + 7 * u;
        const float left = g.X(tubeX);
        const float right = g.X(tubeX + 10 * u);
        const float head = g.Y(top);
        const float foot = g.Y(top + span);
        const float level = foot - std::floor((foot - head - one) * filled + 0.5f);
        roundedTop(g, left, head, right, foot, rim);
        roundedTop(g, left + one, head + one, right - one, foot, g.c->surface);
        if (!stops.empty()) paintAlong(g, stops, {left + one, level}, {right - one, foot}, foot, head + one, true, 0, (right - left) / 2 - one);
        else roundedTop(g, left + one, level, right - one, foot, fill);
        if (marked) box(g, tubeX - 2, top + span - (span - 1) * markAt - 1, 10 * u + 4, 2, g.c->err, 0, 0);
        disc(g, columnX + 12 * u, top + tall - 12 * u, 12 * u, stops.empty() ? fill : stops.front().color);
    } else {
        // Une barre : 14 px au moins, un trait d'un pixel si on ne lui en règle pas d'autre. Un réservoir : toute la largeur,
        // un trait de 2 px, ouvert en haut, ou sous son couvercle.
        const float wide = tank ? 2.0f : bw;
        const float left = g.X(columnX);
        const float right = g.X(columnX + columnW);
        const float head = g.Y(top);
        const float foot = g.Y(top + tall);
        const float t = tank ? g.T(2) : inset;
        const float roof = tank ? 0.0f : t;
        if (tank) {
            g.dl->AddRectFilled({left, head}, {right, foot}, col(g.c->surface));
            const ImVec2 a{left + t, foot - t - std::floor((foot - head - t - roof) * filled + 0.5f)};
            const ImVec2 b{right - t, foot - t};
            if (!stops.empty()) paintAlong(g, stops, a, b, b.y, head, true, 0, 0);
            else g.dl->AddRectFilled(a, b, col(fill));
            g.dl->AddRectFilled({left, head}, {left + t, foot}, col(rim));
            g.dl->AddRectFilled({right - t, head}, {right, foot}, col(rim));
            g.dl->AddRectFilled({left + t, foot - t}, {right - t, foot}, col(rim));
            if (lid > 0) drawLid(g, textOf(props, "lid") == "dome", columnX, top, columnW, rim, g.c->surface);
        } else {
            box(g, columnX, top, columnW, tall, g.c->surface, rim, bw, round);
            const ImVec2 a{left + t, foot - t - std::floor((std::max)(0.0f, foot - head - 2 * t) * filled + 0.5f)};
            const ImVec2 b{right - t, foot - t};
            const float corners = (std::min)(roundOf(g, 1) * g.k, (std::min)(b.x - a.x, b.y - a.y) / 2);
            if (!stops.empty()) paintAlong(g, stops, a, b, b.y, head + t, true, corners, corners);
            else if (b.x > a.x && b.y > a.y) g.dl->AddRectFilled(a, b, col(fill), corners);
        }
        // Le repère dépasse de 3 px, de chaque côté, ce que le trait entoure.
        if (marked) box(g, columnX + wide - 3, top + tall - wide - (tall - wide - (tank ? 0.0f : wide)) * markAt - 1, columnW - 2 * wide + 6, 2, g.c->err, 0, 0);
    }
    for (std::size_t k = 0; k < lines.size(); ++k) text(g, face, css, line, x, y + h - readH + static_cast<float>(k) * line, g.c->ink, lines[k], 1, w);
    st.scales[s.key] = scaleSeen(range, scaled, marks, texts, hidden, zones, marked, mark, part, fill);
}

// Les mesures d'un cadran et d'un bouton rotatif dans leur dessin, qui prend la taille de l'élément en gardant ses
// proportions : sa largeur et sa hauteur, son centre, le rayon de son arc et l'épaisseur de son trait (elements.js, DIAL et
// KNOB).
struct Dial {
    float w;
    float h;
    float cx;
    float cy;
    float r;
    float band;
};
constexpr Dial kGauge = {200, 152, 100, 96, 86, 9};
constexpr Dial kKnob = {150, 132, 75, 70, 46, 3.5f};

// Un cadran, un bouton rotatif : une valeur sur un arc de 240°, ouvert vers le bas (elements.js, gaugeElement et
// knobElement). L'arc d'un cadran a la couleur de l'élément, et celles de ses zones ; son aiguille dit la valeur, écrite au
// centre. L'arc d'un bouton rotatif est gris, et se colore jusqu'à la valeur ; on le tourne en tirant autour de son
// centre, ou d'un clic sur son échelle ; au clavier, les flèches ajoutent ou retirent un pas, Page précédente et Page
// suivante dix, Début et Fin vont aux bornes.
void bodyDial(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h, ImU32 tc)
{
    const JsonValue& props = *s.props;
    const bool knob = s.style == "knob";
    const Dial& geo = knob ? kKnob : kGauge;
    const Range range = rangeOf(props);
    IntKind kind;
    const bool whole = intKind(splitType(s.type).base, kind);
    Part& p = st.parts[s.key];
    const double now = numberOr(value, 0);
    if (!p.dragging) p.number = now;
    // Le dessin, à la plus grande échelle qui tient dans le corps, en son milieu.
    const float ks = (std::max)(0.01f, (std::min)(w / geo.w, h / geo.h));
    const float cx = x + (w - geo.w * ks) / 2 + geo.cx * ks;
    const float cy = y + (h - geo.h * ks) / 2 + geo.cy * ks;
    const float r = geo.r * ks;
    const float band = geo.band * ks;
    // Le point de l'arc, ou d'un cercle de ce rayon, à cet angle (pointAt).
    const auto around = [&](float radius, double deg) {
        const double a = (deg - 90) * kPi / 180;
        return ImVec2(cx + radius * static_cast<float>(std::cos(a)), cy + radius * static_cast<float>(std::sin(a)));
    };
    const auto spoke = [&](double at, float r0, float r1, float width, ImU32 color) {
        const ImVec2 a = around(r0 * ks, angleOf(at));
        const ImVec2 b = around(r1 * ks, angleOf(at));
        stroke(g, a.x, a.y, b.x, b.y, width * ks, color, true);
    };

    Touch t;
    if (knob && s.control) {
        t = hotZone(g, st, s.key, x, y, w, h, s.tab);
        double said = 0;
        const double fine = saidNumber(member(props, "step"), said) && said > 0 ? said : whole ? 1 : (range.to - range.from) / 200;
        const bool commit = textOf(props, "when") == "commit";
        const auto wireOf = [&](double n) { return whole ? wholeWire(clampWhole(kind, n)) : floatWire(n); };
        // Pendant qu'on tourne, la valeur se lit ; elle est prise à chaque pas, sauf si on ne la veut qu'au relâchement. Au
        // clavier (typed), elle est toujours prise.
        const auto turn = [&](double wanted, bool typed) {
            const double next = stepped(range, wanted, fine, whole);
            if (next == p.number) return;
            p.number = next;
            if (typed || !commit) sayTo(st, p, sink, wireOf(next));
            st.frames = 3;
        };
        // Où est le pointeur autour du centre du bouton, dans les mesures du dessin : sa distance au centre, son angle (0 vers
        // le haut) et la part de l'échelle qu'il désigne — dans l'ouverture du bas, le bout le plus proche (partAt).
        const ImVec2 mouse = ImGui::GetIO().MousePos;
        const ImVec2 centre = spot(g, cx, cy);
        const double unit = static_cast<double>(ks * g.k);
        const double away = std::hypot((mouse.x - centre.x) / unit, (mouse.y - centre.y) / unit);
        const double deg = std::atan2(static_cast<double>(mouse.x - centre.x), static_cast<double>(centre.y - mouse.y)) * 180 / kPi;
        const double pointed = (std::min)(1.0, (std::max)(0.0, deg / kSweep + 0.5));
        if (t.pressed && !t.byKey) {
            // Trop près du centre, l'angle ne dit rien ; hors du cadran ou dans son ouverture, on ne le prend pas.
            if (away >= 5 && away <= geo.r + 24 && std::fabs(deg) <= 140) {
                p.dragging = true;
                p.before = p.number;
                turn(range.from + pointed * (range.to - range.from), false);
            }
        } else if (p.dragging && t.held) {
            // Par l'ouverture du bas, on ne saute pas d'un bout de l'échelle à l'autre.
            if (away >= 5 && std::fabs(pointed - partOf(range, p.number)) <= 0.5) turn(range.from + pointed * (range.to - range.from), false);
        }
        if (p.dragging && !t.held) {
            // Relâché — ou le diagramme a fini, ou son écran s'en va.
            p.dragging = false;
            if (commit && p.number != p.before) sayTo(st, p, sink, wireOf(p.number));
            st.frames = 3;
        }
        if (t.focus && !st.dialogShown && !st.popup && !g.inert) {
            double steps = 0;
            if (ImGui::IsKeyPressed(ImGuiKey_UpArrow) || ImGui::IsKeyPressed(ImGuiKey_RightArrow)) steps = 1;
            else if (ImGui::IsKeyPressed(ImGuiKey_DownArrow) || ImGui::IsKeyPressed(ImGuiKey_LeftArrow)) steps = -1;
            else if (ImGui::IsKeyPressed(ImGuiKey_PageUp)) steps = 10;
            else if (ImGui::IsKeyPressed(ImGuiKey_PageDown)) steps = -10;
            if (steps != 0) turn((std::isnan(p.number) ? 0 : p.number) + steps * fine, true);
            else if (ImGui::IsKeyPressed(ImGuiKey_Home, false)) turn(range.from, true);
            else if (ImGui::IsKeyPressed(ImGuiKey_End, false)) turn(range.to, true);
        }
    } else p.dragging = false;

    const double shownNumber = knob ? p.number : now;
    const double part = partOf(range, shownNumber);
    const std::vector<Zone> zones = zonesOf(*g.c, props, range);
    // L'arc entier d'abord, puis chaque zone par-dessus ; une zone qui touche un bout de l'arc lui donne sa couleur,
    // arrondi compris.
    arc(g, cx, cy, r, angleOf(0), angleOf(1), band, knob ? g.c->line : tc, true);
    for (const Zone& z : zones) {
        const double ends[2] = {partOf(range, z.from), partOf(range, z.to)};
        arc(g, cx, cy, r, angleOf(ends[0]), angleOf(ends[1]), band, z.color);
        for (const double end : ends) {
            if (end > 0 && end < 1) continue;
            const ImVec2 at = around(r, angleOf(end));
            disc(g, at.x, at.y, band / 2, z.color);
        }
    }
    if (knob && part > 0) arc(g, cx, cy, r, angleOf(0), angleOf(part), band, tc, true);
    // Les graduations : celles d'un cadran sont dans l'arc, de petits traits entre les grands ; celles d'un bouton rotatif
    // sont dehors, et un nombre s'y écarte de l'arc — il s'écrit vers la gauche à gauche, vers la droite à droite.
    const bool scaled = scaleShown(s.style, props) && !range.flat;
    Marks marks;
    std::vector<std::string> texts;
    if (scaled) {
        marks = marksOf(range, saidDivisions(props), whole);
        if (knob) marks.minor.clear();               // un bouton rotatif n'a que ses grands traits
        for (const double v : marks.minor) spoke(partOf(range, v), geo.r - 9, geo.r - 13, 1, g.c->slate2);
        for (const double v : marks.major) {
            const double deg = angleOf(partOf(range, v));
            const ImVec2 at = around((knob ? geo.r + 14 : geo.r - 30) * ks, deg);
            const double lean = std::sin(deg * kPi / 180);
            const int anchor = !knob || std::fabs(lean) < 0.3 ? 1 : lean < 0 ? 2 : 0;
            texts.push_back(markText(v, marks.step));
            if (knob) spoke(partOf(range, v), geo.r + 3, geo.r + 7, 1.6f, g.c->ink2);
            else spoke(partOf(range, v), geo.r - 9, geo.r - 18, 1.6f, g.c->ink2);
            textOn(g, g.regular, 10 * ks, at.x, baselineAt(g, g.regular, 10 * ks, at.y, true), g.c->slate, texts.back(), anchor);
        }
    }
    // Le repère : un trait en travers de l'arc.
    double mark = 0;
    const bool marked = saidNumber(member(props, "mark"), mark) && !range.flat && mark >= range.from && mark <= range.to;
    if (marked) spoke(partOf(range, mark), geo.r - geo.band / 2 - 3, geo.r + geo.band / 2 + 3, 2.5f, g.c->err);

    const bool digits = flagOf(props, "readout", true);
    const JsonValue moving = numberValue(whole ? std::round(p.number) : p.number);
    const std::string shown = shownText(st.vue.types, s.type, knob && p.dragging ? &moving : value, &props, s.base);
    const double turned = angleOf(part) * kPi / 180;
    const float sine = static_cast<float>(std::sin(turned));
    const float cosine = static_cast<float>(std::cos(turned));
    if (knob) {
        // Son corps : un disque de la couleur de son type, très claire — un peu moins quand on le tient —, cerclé de 2 px ;
        // son index, un trait de 4 px ; sa valeur dessous, avec son unité.
        // Ce qu'on lui règle : le fond de son corps quand on ne le tient pas, la couleur de son cercle, les lettres de sa
        // valeur.
        const float edge = 2 * ks * g.k;
        const ImVec2 centre = spot(g, cx, cy);
        g.dl->AddCircleFilled(centre, 35 * ks * g.k - edge / 2, col(p.dragging ? mix(tc, g.c->surface, 0.22f) : fillOf(g, mix(tc, g.c->surface, 0.09f))));
        g.dl->AddCircle(centre, 35 * ks * g.k, col(edgeOf(g, tc)), 0, edge);
        stroke(g, cx + 15 * ks * sine, cy - 15 * ks * cosine, cx + 28 * ks * sine, cy - 28 * ks * cosine, 4 * ks, tc, true);
        const Face face = lettered(g, g.mono);
        if (digits) textOn(g, face, 13 * ks, cx, baselineAt(g, face, 13 * ks, cy + 51 * ks), g.c->ink, shown + unitSuffix(props), 1);
        if (t.ring) focusRing(g, x, y, w, h, 2);
    } else {
        // Son aiguille : un triangle de 6,8 px de base, dont la pointe s'arrête à 36 px de l'arc ; son moyeu, par-dessus ;
        // sa valeur en gras sous le centre, et son unité, de la couleur de l'élément.
        const float reach = (geo.r - 36) * ks;
        const float half = 3.4f * ks;
        g.dl->AddTriangleFilled(spot(g, cx - half * cosine, cy - half * sine), spot(g, cx + reach * sine, cy - reach * cosine), spot(g, cx + half * cosine, cy + half * sine), col(tc));
        disc(g, cx, cy, 8 * ks, tc);
        disc(g, cx, cy, 5 * ks, g.c->surface);
        if (digits) {
            // Ses chiffres sont gras d'office : « bold » n'y change rien, son contraire les rend maigres.
            const std::string unit = textOf(props, "unit");
            const Face face = lettered(g, g.heavy, false);
            textOn(g, face, 24 * ks, cx, baselineAt(g, face, 24 * ks, cy + 36 * ks), g.c->ink, shown, 1);
            if (!unit.empty()) textOn(g, g.regular, 11.5f * ks, cx, baselineAt(g, g.regular, 11.5f * ks, cy + 51 * ks), tc, unit, 1);
        }
    }
    st.said[s.key] = shown + unitSuffix(props);
    // Une aiguille, l'arc qu'un bouton rotatif a parcouru gardent la couleur de l'élément : ses zones ne colorent que l'arc.
    st.scales[s.key] = scaleSeen(range, scaled, marks, texts, std::vector<bool>(texts.size(), false), zones, marked, mark, part, tc);
}

// La taille des chiffres d'un grand afficheur (« size ») : de 6 à 400 px ; 40 d'office.
float bigSize(const JsonValue& props)
{
    double said = 0;
    if (!saidNumber(member(props, "size"), said)) return 40;
    const double size = jsRound(said);
    return size >= 6 && size <= 400 ? static_cast<float>(size) : 40.0f;
}

// La boîte d'un grand afficheur avec ce qu'on lui règle : il n'a de boîte (boxed) que s'il a un fond, une bordure ou une
// épaisseur ; elle garde alors 2 px dessus et dessous (pad × 2), 8 px de chaque côté, et son trait.
struct BigLook {
    float size = 40;
    bool boxed = false;
    float pad = 0;    // 1 : la boîte a ses marges
    float bw = 0;
    float h = 44;
};
// w, h : la place de l'élément quand sa hauteur est réglée ; sa boîte la remplit, et ses chiffres y grandissent si on ne règle
// pas leur taille : tant que sept chiffres et son unité tiennent dans sa largeur, et jamais à moins des 40 px d'office que ne
// l'exige sa hauteur (style.css, « La hauteur réglée »).
BigLook bigLook(const Ctx& g, const JsonValue& props, float w = 0, float h = 0)
{
    BigLook b;
    const bool edged = g.look.edged || g.look.edgeW >= 0;
    b.boxed = g.look.filled || edged;
    b.pad = b.boxed ? 2.0f : 0.0f;
    b.bw = !edged ? 0.0f : g.look.edgeW >= 0 ? g.look.edgeW : 1.0f;
    b.size = bigSize(props);
    if (h > 0) {
        double said = 0;
        const bool lettered = saidNumber(member(props, "size"), said) && jsRound(said) >= 6 && jsRound(said) <= 400;
        const std::string unit = textOf(props, "unit");
        const float wide = 4.25f + (unit.empty() ? 0.0f : 0.18f + 0.22f * static_cast<float>(signs(unit)));
        const float room = w - 2 * b.bw - 8 * b.pad;
        if (!lettered) b.size = (std::max)(1.0f, (std::min)((h - 2 * b.pad - 2 * b.bw) / 1.1f, (std::max)(40.0f, room / wide)));
        b.h = h;
        return b;
    }
    b.h = b.size * 1.1f + 2 * b.pad + 2 * b.bw;
    return b;
}

// --- Les chiffres à sept segments (web/js/shapes.js ; qui change l'un change l'autre) -----------------------------------

constexpr float kSevenH = 54;   // un écran de chiffres à sept segments dont rien ne règle la hauteur
constexpr float kClockH = 48;   // … une horloge qui écrit l'heure

// Une case a dix de large et dix-huit de haut, dans ses mesures à elle. Ses segments, chacun par ses coins : a, en haut ; b et
// c, à droite ; d, en bas ; e et f, à gauche ; g, au milieu. Elle penche ; d'une case à la suivante, le point décimal tient.
struct Segment {
    int count;
    ImVec2 at[6];
};
constexpr Segment kSegments[] = {
    {4, {{1.6f, 0}, {8.4f, 0}, {7, 1.7f}, {3, 1.7f}}},
    {5, {{8.8f, 0.4f}, {8.8f, 8.4f}, {8, 8.9f}, {7.1f, 8}, {7.1f, 2.1f}}},
    {5, {{8.8f, 9.6f}, {8.8f, 17.6f}, {7.1f, 15.9f}, {7.1f, 10}, {8, 9.1f}}},
    {4, {{1.6f, 18}, {3, 16.3f}, {7, 16.3f}, {8.4f, 18}}},
    {5, {{1.2f, 9.6f}, {2, 9.1f}, {2.9f, 10}, {2.9f, 15.9f}, {1.2f, 17.6f}}},
    {5, {{1.2f, 0.4f}, {2.9f, 2.1f}, {2.9f, 8}, {2, 8.9f}, {1.2f, 8.4f}}},
    {6, {{2.4f, 9}, {3.2f, 8.15f}, {6.8f, 8.15f}, {7.6f, 9}, {6.8f, 9.85f}, {3.2f, 9.85f}}},
};
constexpr float kCellStep = 11.5f;
constexpr float kCellHigh = 18;
constexpr float kCellColon = 5;
constexpr float kCellLean = 0.0875f;

struct Cell {
    unsigned lit = 0;     // ses segments allumés : le premier bit est a, le septième g
    bool dot = false;     // son point décimal
    bool colon = false;   // les deux points d'une heure, dans une case étroite
};

// Les segments qu'allume un signe : un chiffre, une lettre de l'hexadécimal, le signe moins. Faux : il ne s'écrit pas ainsi.
bool segmentsOf(char sign, unsigned& lit)
{
    static const struct {
        char sign;
        const char* lit;
    } kLit[] = {{'0', "abcdef"}, {'1', "bc"},      {'2', "abdeg"},  {'3', "abcdg"}, {'4', "bcfg"}, {'5', "acdfg"}, {'6', "acdefg"}, {'7', "abc"}, {'8', "abcdefg"},
                {'9', "abcdfg"}, {'A', "abcefg"}, {'B', "cdefg"}, {'C', "adef"},  {'D', "bcdeg"}, {'E', "adefg"}, {'F', "aefg"},   {'-', "g"}};
    for (const auto& entry : kLit) {
        if (entry.sign != sign) continue;
        lit = 0;
        for (const char* p = entry.lit; *p; ++p) lit |= 1u << static_cast<unsigned>(*p - 'a');
        return true;
    }
    return false;
}

// Un nombre écrit, en cases (shapes.js, cellsOf) : le point va à la case du chiffre qu'il suit ; sur un nombre de cases donné, il
// se range à droite, derrière des cases éteintes ou des zéros ; ce qui n'y tient pas, ou n'est pas un nombre : des tirets.
std::vector<Cell> cellsOf(const std::string& text, int places = 0, bool zeros = false)
{
    std::string said;
    for (std::size_t k = 0; k < text.size();) {
        if (text.compare(k, 3, "\xE2\x88\x92") == 0) {   // le signe moins de la typographie
            said += '-';
            k += 3;
            continue;
        }
        const char c = text[k++];
        if (c != '_') said += c >= 'a' && c <= 'z' ? static_cast<char>(c - 'a' + 'A') : c;   // « _ » groupe les chiffres du binaire
    }
    const std::size_t sign = !said.empty() && said[0] == '-' ? 1 : 0;
    if (said.size() > sign + 1 && said[sign] == '0' && (said[sign + 1] == 'X' || said[sign + 1] == 'B')) said.erase(sign, 2);   // « 0x », « 0b »
    const auto digits = [&said](std::size_t from, std::size_t to) {
        for (std::size_t k = from; k < to; ++k)
            if (!((said[k] >= '0' && said[k] <= '9') || (said[k] >= 'A' && said[k] <= 'F') || said[k] == '.' || said[k] == ':')) return false;
        return true;
    };
    bool known = sign == 1 && said.find_first_not_of("-:") == std::string::npos;   // l'heure qu'on n'a pas
    if (!known && said.find_first_of("0123456789ABCDEF") != std::string::npos) {
        const std::size_t power = said.find_last_of("+-");   // « 1e+21 »
        known = power == std::string::npos || power < sign ? digits(sign, said.size())
                                                           : power > sign && said[power - 1] == 'E' && power + 1 < said.size() &&
                                                                 said.find_first_not_of("0123456789", power + 1) == std::string::npos && digits(sign, power - 1);
    }
    std::vector<Cell> cells;
    if (!known) said = "---";
    for (const char c : said) {
        Cell cell;
        if (c == '.') {
            if (!cells.empty() && !cells.back().dot && !cells.back().colon) {
                cells.back().dot = true;
                continue;
            }
            cell.dot = true;
        } else if (c == ':') cell.colon = true;
        else if (!segmentsOf(c, cell.lit)) continue;
        cells.push_back(cell);
    }
    if (places < 1 || places > 16) return cells;
    const std::size_t count = static_cast<std::size_t>(places);
    Cell lead;
    if (!known || cells.size() > count) {
        segmentsOf('-', lead.lit);
        return std::vector<Cell>(count, lead);
    }
    if (zeros) segmentsOf('0', lead.lit);
    cells.insert(cells.begin() + (zeros && said[0] == '-' ? 1 : 0), count - cells.size(), lead);
    return cells;
}

// Ces cases, pour les essais (« shapes ») : les segments allumés de chacune, « _ » pour aucun, puis son point ; « : » pour
// les deux points d'une heure.
std::string cellsSeen(const std::vector<Cell>& cells)
{
    std::string out;
    for (const Cell& cell : cells) {
        if (!out.empty()) out += ' ';
        if (cell.colon) out += ':';
        else if (!cell.lit) out += '_';
        for (unsigned bit = 0; bit < 7; ++bit)
            if (cell.lit & (1u << bit)) out += static_cast<char>('a' + bit);
        if (cell.dot) out += '.';
    }
    return "{\"cells\":" + flrt::json_quoted(out) + "}";
}

float cellsWidth(const std::vector<Cell>& cells)
{
    float wide = kCellHigh * kCellLean;
    for (const Cell& cell : cells) wide += cell.colon ? kCellColon : kCellStep;
    return wide;
}

// Un dessin qui a ses mesures à lui, posé dans un rectangle comme un navigateur y pose un dessin SVG : en entier, sans le
// déformer, au milieu. u : ce qu'y vaut une de ses mesures.
struct Fit {
    float x = 0;
    float y = 0;
    float u = 0;
};
Fit fitIn(float x, float y, float w, float h, float wide, float high)
{
    Fit f;
    f.u = (std::max)(0.0f, (std::min)(w / wide, h / high));
    f.x = x + (w - wide * f.u) / 2;
    f.y = y + (h - high * f.u) / 2;
    return f;
}

// Des cases, à partir de ce coin. off : l'encre des segments éteints ; transparente, on ne les voit pas.
void drawCells(const Ctx& g, const std::vector<Cell>& cells, float left, float top, float u, ImU32 on, ImU32 off)
{
    float along = kCellHigh * kCellLean;
    const auto dot = [&](float px, float py, float r, ImU32 ink) {
        if (ink >> 24) disc(g, left + (along + px - kCellLean * py) * u, top + py * u, r * u, ink);
    };
    for (const Cell& cell : cells) {
        if (cell.colon) {
            dot(2.5f, 5.6f, 1.05f, on);
            dot(2.5f, 12.4f, 1.05f, on);
            along += kCellColon;
            continue;
        }
        unsigned bit = 1;
        for (const Segment& segment : kSegments) {
            const ImU32 ink = cell.lit & bit ? on : off;
            bit <<= 1;
            if (!(ink >> 24)) continue;
            ImVec2 corners[6];
            for (int k = 0; k < segment.count; ++k) corners[k] = spot(g, left + (along + segment.at[k].x - kCellLean * segment.at[k].y) * u, top + segment.at[k].y * u);
            g.dl->AddConvexPolyFilled(corners, segment.count, col(ink));
        }
        dot(10.35f, 17.05f, 0.95f, cell.dot ? on : off);
        along += kCellStep;
    }
}

// L'écran où s'écrivent des chiffres à sept segments : sa boîte ; rend la place d'un dessin de ces mesures dans ses marges.
Fit sevenScreen(const Ctx& g, float x, float y, float w, float h, ImU32 tc, float wide, float high)
{
    const float bw = edgeWidth(g, 1);
    box(g, x, y, w, h, g.c->surface, edgeOf(g, tc), bw, roundOf(g));
    return fitIn(x + bw + 9, y + bw + 6, w - 2 * (bw + 9), h - 2 * (bw + 6), wide, high);
}

// L'encre des segments éteints (« ghost ») : on les devine, à sept pour cent.
ImU32 ghostInk(const Ctx& g, const JsonValue& props) { return flagOf(props, "ghost", true) ? (g.written().ink & 0x00FFFFFFu) | (18u << 24) : 0; }

void bodySeven(const Ctx& g, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h, ImU32 tc)
{
    const JsonValue& props = *s.props;
    const std::string shown = shownText(st.vue.types, s.type, value, &props, s.base);
    double places = 0;
    if (saidNumber(member(props, "places"), places)) places = jsRound(places);
    const std::vector<Cell> cells = cellsOf(shown, places >= 1 && places <= 16 ? static_cast<int>(places) : 0, flagOf(props, "zeros", false));
    // Son unité, à droite de ses chiffres : la place qu'on lui laisse est comptée d'après le nombre de ses lettres.
    const std::string unit = trimmed(textOf(props, "unit"));
    const float wide = cellsWidth(cells);
    const float tall = s.sized ? (std::max)(1.0f, h) : kSevenH;
    const Fit at = sevenScreen(g, x, midTop(y, h, tall), w, tall, tc, wide + (unit.empty() ? 0.0f : 1.2f + 6.6f * 0.62f * static_cast<float>(signs(unit))), kCellHigh);
    st.said[s.key] = shown + unitSuffix(props);
    st.shapes[s.key] = cellsSeen(cells);
    if (at.u <= 0) return;
    drawCells(g, cells, at.x, at.y, at.u, tc, ghostInk(g, props));
    const Face face = lettered(g, g.regular);
    if (!unit.empty()) textOn(g, face, 6.6f * at.u, at.x + (wide + 1.2f) * at.u, baselineAt(g, face, 6.6f * at.u, at.y + kCellHigh * at.u), g.written().slate, unit);
}

// --- Une horloge (web/js/shapes.js, clockOf ; elements.js, clockElement) --------------------------------------------------

struct Hour {
    bool known = false;
    double hour = 0;      // l'angle de chaque aiguille, en degrés, 0 vers le haut
    double minute = 0;
    double second = 0;
    std::string time;     // « 14:32:07 », ou « 14:32 » sans les secondes
    std::string date;     // « mercredi 30 décembre 2026 »
};

// L'heure de ce poste à cet instant ; faux : le système ne la sait pas.
bool localTime(std::time_t at, std::tm& t)
{
#if defined(_WIN32)
    return localtime_s(&t, &at) == 0;
#else
    return localtime_r(&at, &t) != nullptr;
#endif
}

// L'heure de ce poste à cet instant, donné en secondes depuis 1970 (« Horodatage »). Inconnue : zéro, ce que vaut une variable
// que rien n'a encore écrite ; un nombre qui n'est pas fini, ou hors du calendrier.
Hour hourOf(double instant, bool seconds)
{
    static const char* const kDays[] = {"dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"};
    static const char* const kMonths[] = {"janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"};
    Hour out;
    if (instant == 0 || !std::isfinite(instant) || std::fabs(instant) > 2.6e11) return out;
    std::tm t{};
    if (!localTime(static_cast<std::time_t>(std::floor(instant)), t)) return out;
    const int year = t.tm_year + 1900;
    if (year < 1 || year > 9999 || t.tm_wday < 0 || t.tm_wday > 6 || t.tm_mon < 0 || t.tm_mon > 11) return out;
    const auto two = [](int n) { return (n < 10 ? "0" : "") + std::to_string(n); };
    out.known = true;
    out.hour = (t.tm_hour % 12 + t.tm_min / 60.0) * 30;
    out.minute = (t.tm_min + t.tm_sec / 60.0) * 6;
    out.second = t.tm_sec * 6;
    out.time = two(t.tm_hour) + ":" + two(t.tm_min) + (seconds ? ":" + two(t.tm_sec) : std::string());
    out.date = std::string(kDays[t.tm_wday]) + " " + (t.tm_mday == 1 ? std::string("1er") : std::to_string(t.tm_mday)) + " " + kMonths[t.tm_mon] + " " + std::to_string(year);
    return out;
}

// Une heure écrite autour de ce point : ses chiffres ont tous la même largeur, elle ne bouge pas quand ils changent.
void textSteady(const Ctx& g, const Face& f, float css, float x, float baseline, ImU32 color, const std::string& s)
{
    const float size = g.size(f, css);
    const auto wide = [&](char c) { return f.font->CalcTextSizeA(size, FLT_MAX, 0.0f, &c, &c + 1).x; };
    const auto digit = [](char c) { return c >= '0' && c <= '9'; };
    float most = 0;
    for (char c = '0'; c <= '9'; ++c) most = (std::max)(most, wide(c));
    float whole = 0;
    for (const char c : s) whole += digit(c) ? most : wide(c);
    float at = g.o.x + x * g.k - whole / 2;
    for (const char c : s) {
        const float own = wide(c);
        const float cell = digit(c) ? most : own;
        write(g.dl, f, size, {std::floor(at + (cell - own) / 2 + 0.5f), baseline - footing(f, size)}, col(color), &c, &c + 1);
        at += cell;
    }
}

void bodyClock(const Ctx& g, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h, ImU32 tc)
{
    const JsonValue& props = *s.props;
    const std::string dial = dialOf(props);
    const bool seconds = flagOf(props, "seconds", true);
    const bool dated = flagOf(props, "date", false);
    double instant = numberOr(value, 0);
    if (s.item && s.item->loose) {
        // Liée à rien, elle montre l'heure du poste : la fenêtre la redessine à chaque seconde qui commence.
        instant = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
        redrawIn(st, 1.005 - (instant - std::floor(instant)));
    }
    const Hour now = hourOf(instant, seconds);
    st.said[s.key] = now.known ? now.date + ", " + now.time : std::string("pas d'heure");
    // La couleur qu'on lui règle : celle de l'aiguille des secondes, ou de l'heure écrite.
    ImU32 hand = dial.empty() ? g.c->err : dial == "seven" ? tc : g.written().ink;
    saidColor(*g.c, textOf(props, "color"), hand);
    const Face letters = lettered(g, g.regular);
    const auto dateAt = [&](const Fit& at, float middle, float line, float css, ImU32 ink) {
        if (dated && now.known) textOn(g, letters, css * at.u, at.x + middle * at.u, baselineAt(g, letters, css * at.u, at.y + line * at.u), ink, now.date, 1);
    };
    if (dial == "digits") {
        // L'heure en chiffres gras. Elle n'a de boîte que si on lui règle un fond, une bordure.
        const float wide = seconds || dated ? 94.0f : 60.0f;
        const float tall = s.sized ? (std::max)(1.0f, h) : kClockH;
        const float top = midTop(y, h, tall);
        const float bw = g.look.edged ? 1.0f : 0.0f;
        if (g.look.filled || bw > 0) box(g, x, top, w, tall, g.look.filled ? g.look.fill : 0, bw > 0 ? g.look.edge : 0, bw);
        const Fit at = fitIn(x + bw, top + bw, w - 2 * bw, tall - 2 * bw, wide, dated ? 29.0f : 20.0f);
        if (at.u <= 0) return;
        const Face face = lettered(g, g.heavy, false);
        textSteady(g, face, 18 * at.u, at.x + wide / 2 * at.u, baselineAt(g, face, 18 * at.u, at.y + 16.4f * at.u), hand, now.known ? now.time : seconds ? "--:--:--" : "--:--");
        dateAt(at, wide / 2, 26.6f, 5.8f, g.written().slate);
        return;
    }
    if (dial == "seven") {
        const std::vector<Cell> cells = cellsOf(now.known ? now.time : seconds ? "--:--:--" : "--:--");
        const float wide = cellsWidth(cellsOf(seconds || dated ? "00:00:00" : "00:00"));
        const float tall = s.sized ? (std::max)(1.0f, h) : kSevenH;
        const Fit at = sevenScreen(g, x, midTop(y, h, tall), w, tall, tc, wide, dated ? 26.0f : kCellHigh);
        st.shapes[s.key] = cellsSeen(cells);
        if (at.u <= 0) return;
        drawCells(g, cells, at.x + (wide - cellsWidth(cells)) / 2 * at.u, at.y, at.u, hand, ghostInk(g, props));
        dateAt(at, wide / 2, 24.4f, 5, g.written().slate);
        return;
    }
    // Un cadran : un cercle, un trait par heure, plus long et plus épais toutes les trois heures, des aiguilles. Avec les
    // chiffres (« numerals »), les traits se retirent vers le bord.
    const Fit at = fitIn(x, y, w, h, 100, dated ? 110.0f : 100.0f);
    st.shapes[s.key] = now.known ? "{\"hands\":[" + jsNumber(now.hour) + "," + jsNumber(now.minute) + "," + jsNumber(now.second) + "]}" : std::string("{\"hands\":null}");
    if (at.u <= 0) return;
    const float u = at.u;
    const float cx = at.x + 50 * u;
    const float cy = at.y + 50 * u;
    const ImU32 ink = g.written().ink;
    const bool numbered = flagOf(props, "numerals", false);
    const auto spoke = [&](double deg, float from, float to, float wide, ImU32 color) {
        const float sine = static_cast<float>(std::sin(deg * kPi / 180));
        const float cosine = static_cast<float>(std::cos(deg * kPi / 180));
        stroke(g, cx + from * u * sine, cy - from * u * cosine, cx + to * u * sine, cy - to * u * cosine, wide * u, color, true);
    };
    disc(g, cx, cy, 47 * u, g.c->surface);
    ring(g, cx, cy, 47 * u, 2 * u, edgeOf(g, ink));
    for (int k = 0; k < 12; ++k) spoke(k * 30, numbered ? 43.0f : 42.5f, numbered ? 40.5f : k % 3 ? 37.5f : 33.5f, k % 3 ? 1.5f : 3.0f, ink);
    for (int k = 1; numbered && k <= 12; ++k) {
        const double turned = k * 30 * kPi / 180;
        const float css = 9.5f * u;
        textOn(g, letters, css, cx + 34 * u * static_cast<float>(std::sin(turned)), baselineAt(g, letters, css, cy - 34 * u * static_cast<float>(std::cos(turned)), true), ink, std::to_string(k), 1);
    }
    if (now.known) {
        spoke(now.hour, -5, 22, 4.4f, ink);
        spoke(now.minute, -6, 34, 3, ink);
        if (seconds) spoke(now.second, -9, 37, 1.4f, hand);
        disc(g, cx, cy, 3 * u, hand);
    }
    dateAt(at, 50, 107.5f, 6.4f, g.c->slate);
}

void bodyNumber(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h)
{
    const Types& types = st.vue.types;
    const JsonValue& props = *s.props;
    // Sa couleur : celle de son type ; celle qu'on lui règle (« color ») la remplace, pour tout ce qu'il dessine, sur les
    // formes qui la prennent.
    ImU32 tc = typeColor(*g.c, types, s.type);
    if (isTinted(s.style)) saidColor(*g.c, textOf(props, "color"), tc);
    if (s.style == "gauge" || s.style == "knob") {
        bodyDial(g, st, s, value, sink, x, y, w, h, tc);
        return;
    }
    if (s.style == "bar" || s.style == "tank" || s.style == "thermo") {
        bodyLevel(g, st, s, value, x, y, w, h, tc);
        return;
    }
    if (s.style == "seven") {
        bodySeven(g, st, s, value, x, y, w, h, tc);
        return;
    }
    if (s.style == "clock") {
        bodyClock(g, st, s, value, x, y, w, h, tc);
        return;
    }
    Part& p = st.parts[s.key];
    IntKind kind;
    const bool whole = intKind(splitType(s.type).base, kind);
    const bool hasLo = hasNumber(props, "min");
    const bool hasHi = hasNumber(props, "max");
    const double lo = numberOf(props, "min", 0);
    const double hi = numberOf(props, "max", 0);
    const double step = numberOf(props, "step", 0) > 0 ? numberOf(props, "step", 1) : 1;
    const double now = numberOr(value, 0);
    const float top = y + (std::max)(0.0f, (h - kBoxH) / 2);
    const auto bound = [&](double n) {
        if (hasHi) n = (std::min)(hi, n);
        if (hasLo) n = (std::max)(lo, n);
        return n;
    };
    const auto wireOf = [&](double n) { return whole ? wholeWire(clampWhole(kind, n)) : floatWire(n); };
    const auto shownOf = [&](const JsonValue* v) { return shownText(types, s.type, v, &props, s.base) + unitSuffix(props); };

    if (s.style == "big") {
        // Un grand afficheur : la valeur en grands chiffres gras, de la couleur de l'élément ; son unité à côté, grise, aux
        // deux cinquièmes de sa taille, sur la même ligne de base ; le tout au milieu. Une valeur trop longue est coupée.
        // Ce qu'on lui règle : un fond, une bordure — il n'en a que si on lui en règle —, l'arrondi de ses coins ; il garde
        // alors 2 px dessus et dessous, 8 px de chaque côté. Ses chiffres sont gras d'office ; son unité prend l'encre qui
        // se lit sur son fond.
        const BigLook big = s.sized ? bigLook(g, props, w, h) : bigLook(g, props);
        const float size = big.size;
        const float line = size * 1.1f;
        const float bigTop = midTop(y, h, big.h);
        if (big.boxed) box(g, x, bigTop, w, big.h, g.look.filled ? g.look.fill : 0, big.bw > 0 ? edgeOf(g, tc) : 0, big.bw, roundOf(g));
        const float side = big.bw + big.pad * 4;
        const float room = (std::max)(1.0f, w - 2 * side);
        const Face face = lettered(g, g.heavy, false);
        const Face& unitFace = g.regular;   // son unité ne penche pas
        const std::string unit = textOf(props, "unit");
        const float unitW = unit.empty() ? 0.0f : 0.18f * size + textWidth(g, unitFace, 0.4f * size, unit);
        const std::string digits = fitted(g, face, size, shownText(types, s.type, value, &props, s.base), (std::max)(1.0f, room - unitW));
        const float digitsW = textWidth(g, face, size, digits);
        const float start = x + side + (room - digitsW - unitW) / 2;
        const float baseline = baselineIn(g, face, size, bigTop + (big.h - line) / 2, line);
        textOn(g, face, size, start, baseline, tc, digits);
        if (!unit.empty()) textOn(g, unitFace, 0.4f * size, start + digitsW + 0.18f * size, baseline, g.written().slate, unit);
        st.said[s.key] = shownOf(value);
        return;
    }

    if (s.style == "slider") {
        // La glissière d'un navigateur : une piste de 8 px, pleine jusqu'au bouton, un bouton rond de 16 px ; sa valeur à
        // droite. Debout (« dir » : « v »), elle monte — son bas est le minimum —, et sa valeur est dessous.
        const bool upright = isUpright(s.style, props);
        const double from = hasLo ? lo : 0;
        const double to = hasHi ? hi : (from < 100 ? 100 : from + 100);
        if (!p.dragging) p.number = now;
        const JsonValue moving = numberValue(whole ? std::round(p.number) : p.number);
        const std::string shown = shownOf(p.dragging ? &moving : value);
        // Ce qu'on lui règle : les lettres de sa valeur, et son encre ; sa piste est celle d'un navigateur.
        const Face face = lettered(g, g.mono);
        const float css = sizedOr(g, 13);
        const float line = readLine(face, css);
        const float readW = (std::max)(textWidth(g, face, css, "000000"), textWidth(g, face, css, shown));
        const float part = static_cast<float>(to > from && std::isfinite(p.number) ? (std::min)(1.0, (std::max)(0.0, (p.number - from) / (to - from))) : 0);
        // Sa piste : le long de la largeur, ou de la hauteur ; 28 px en travers. Debout, elle laisse au nombre ses lignes.
        const std::vector<std::string> lines = upright ? readLines(g, face, css, shown, w) : std::vector<std::string>();
        const float readH = static_cast<float>(lines.size()) * line;
        const float length = upright ? (std::max)(20.0f, h - readH - 4) : (std::max)(20.0f, w - 6 - readW);
        const float left = upright ? x + (w - kBoxH) / 2 : x;
        const float head = upright ? y : top;
        const bool pale = ((tc >> 8) & 0xFFu) > 0x70u;   // une couleur claire : le reste de la piste est sombre, comme dans Chromium
        const ImU32 rest = pale ? rgb(0x3b3b3b) : rgb(0xefefef);
        const float r = 4 * g.k;
        const float one = g.T(1);
        if (upright) {
            const float cx = left + kBoxH / 2;
            const float knob = head + length - 8 - (length - 16) * part;
            g.dl->AddRectFilled({g.X(cx - 4), g.Y(head + 2)}, {g.X(cx + 4), g.Y(head + length - 2)}, col(rgb(0x858585)), r);
            g.dl->AddRectFilled({g.X(cx - 4) + one, g.Y(head + 2) + one}, {g.X(cx + 4) - one, g.Y(head + length - 2) - one}, col(rest), r);
            g.dl->AddRectFilled({g.X(cx - 4) + one, g.Y(knob)}, {g.X(cx + 4) - one, g.Y(head + length - 2) - one}, col(tc), r);
            g.dl->AddCircleFilled({g.o.x + cx * g.k, g.o.y + knob * g.k}, 8 * g.k, col(tc), 32);
        } else {
            const float cy = head + kBoxH / 2;
            const float knob = left + 8 + (length - 16) * part;
            g.dl->AddRectFilled({g.X(left + 2), g.Y(cy - 4)}, {g.X(left + length - 2), g.Y(cy + 4)}, col(rgb(0x858585)), r);
            g.dl->AddRectFilled({g.X(left + 2) + one, g.Y(cy - 4) + one}, {g.X(left + length - 2) - one, g.Y(cy + 4) - one}, col(rest), r);
            g.dl->AddRectFilled({g.X(left + 2) + one, g.Y(cy - 4) + one}, {g.X(knob), g.Y(cy + 4) - one}, col(tc), r);
            g.dl->AddCircleFilled({g.o.x + knob * g.k, g.o.y + cy * g.k}, 8 * g.k, col(tc), 32);
        }
        const Touch t = upright ? hotZone(g, st, s.key, left, head, kBoxH, length, s.tab) : hotZone(g, st, s.key, left, head, length, kBoxH, s.tab);
        const bool commit = textOf(props, "when") == "commit";
        // Le pas : celui de l'élément ; pour un flottant qui n'en dit rien, un deux-centième de l'étendue.
        const double q = !whole && !hasNumber(props, "step") ? (to - from) / 200 : step;
        const auto snapped = [&](double n) {
            n = from + std::round((n - from) / q) * q;
            if (!whole) n = twelveDigits(n);   // le pas se compte en décimal, comme le fait un navigateur
            return (std::min)(to, (std::max)(from, whole ? std::round(n) : n));
        };
        if (t.held) {
            const ImVec2 mouse = ImGui::GetIO().MousePos;
            const float along = upright ? (g.o.y + (head + length - 8) * g.k - mouse.y) : (mouse.x - (g.o.x + (left + 8) * g.k));
            const double frac = (std::min)(1.0, (std::max)(0.0, static_cast<double>(along / ((length - 16) * g.k))));
            const double n = snapped(from + frac * (to - from));
            p.dragging = true;
            if (n != p.number) {
                p.number = n;
                if (!commit) sayTo(st, p, sink, wireOf(n));
                st.frames = 3;
            }
        } else if (p.dragging) {
            p.dragging = false;
            if (commit) sayTo(st, p, sink, wireOf(p.number));
            st.frames = 3;
        }
        if (t.focus && !t.held && !st.dialogShown && !st.popup && !g.inert) {
            // Au clavier : les flèches d'un pas, les pages de dix, Début et Fin aux bornes.
            double moved = p.number;
            const double big = (std::max)(q, (to - from) / 10);
            if (ImGui::IsKeyPressed(ImGuiKey_RightArrow) || ImGui::IsKeyPressed(ImGuiKey_UpArrow)) moved += q;
            else if (ImGui::IsKeyPressed(ImGuiKey_LeftArrow) || ImGui::IsKeyPressed(ImGuiKey_DownArrow)) moved -= q;
            else if (ImGui::IsKeyPressed(ImGuiKey_PageUp)) moved += big;
            else if (ImGui::IsKeyPressed(ImGuiKey_PageDown)) moved -= big;
            else if (ImGui::IsKeyPressed(ImGuiKey_Home, false)) moved = from;
            else if (ImGui::IsKeyPressed(ImGuiKey_End, false)) moved = to;
            moved = snapped(std::isfinite(moved) ? moved : from);
            if (moved != p.number) {
                p.number = moved;
                sayTo(st, p, sink, wireOf(moved));
            }
        }
        if (upright) {
            if (t.ring) focusRing(g, left + 4, head, kBoxH - 8, length, 2);
            for (std::size_t k = 0; k < lines.size(); ++k) text(g, face, css, line, x, y + h - readH + static_cast<float>(k) * line, g.c->ink, lines[k], 1, w);
        } else {
            if (t.ring) focusRing(g, left, head + 4, length, kBoxH - 8, 2);
            text(g, face, css, kBoxH, left + length + 6, head, g.c->ink, shown, 2, readW);
        }
        st.said[s.key] = shown;
        return;
    }

    if (!s.control) {
        readout(g, st, s, x, y, w, h, tc, shownOf(value));
        return;
    }

    // Un champ : sa boîte, ses deux pas, son unité. La boîte prend ce qu'on règle de la bordure, du fond et des lettres ;
    // ses pas gardent leurs 28 px, à mi-hauteur d'une boîte plus haute, et ne prennent que la couleur du trait. Une hauteur
    // réglée à l'élément est celle de la boîte, et ses pas la partagent.
    const Face face = lettered(g, g.mono);
    const Face unitFace = lettered(g, g.regular);
    BoxLook b = boxLook(g, 2, BoxSort::Input, face);
    if (s.sized) b.h = (std::max)(1.0f, h);
    const float boxTop = midTop(y, h, b.h);
    const float unitCss = sizedOr(g, 12);
    const std::string unit = textOf(props, "unit");
    const float unitW = unit.empty() ? 0 : 6 + textWidth(g, unitFace, unitCss, unit);
    const float inputW = (std::max)(20.0f, w - 18 - unitW);
    const std::string cur = whole ? wholeWire(wholeOf(value)) : floatWire(now);
    const auto written = [&](const JsonValue* v) { return whole ? wholeText(wholeOf(v), s.base, kind) : floatShown(numberOr(v, 0), nullptr); };
    // Ce qui est écrit, lu comme le type le lit, puis ramené dans les bornes ; faux si ce n'est pas un nombre.
    const auto read = [&](const std::string& typed, std::string& wire, double& n) {
        if (!parseValue(types, s.type, typed, wire)) return false;
        const JsonValue v = jsonOf(wire);
        n = numberOr(&v, 0);
        if (v.kind == JsonKind::Number || !whole) {   // un entier de 64 bits hors de ±2^53 voyage en chiffres : il n'est pas borné
            const double inside = bound(n);
            if (inside != n) {
                n = inside;
                wire = wireOf(n);
            }
        }
        return true;
    };
    follow(p, s.key, cur, written(value));
    const bool refused = !p.refusal.empty();
    box(g, x, boxTop, inputW, b.h, p.invalid ? g.c->invalid : fillOf(g, mix(tc, g.c->surface, 0.09f)), p.invalid || refused ? g.c->err : edgeOf(g, tc), b.bw, roundOf(g));
    // Un pas de plus ou de moins, à partir de ce qui est écrit si c'est un nombre, sinon de la valeur ; dans les bornes.
    bool stepped = false;
    const auto nudged = [&](int direction, std::string& shown) {
        std::string wire;
        double typed = 0;
        const double startAt = read(shown, wire, typed) ? typed : std::isfinite(now) ? now : 0;
        double moved = startAt + direction * step;
        if (!whole) {
            char buf[40];
            std::snprintf(buf, sizeof buf, "%.12g", moved);   // 0,1 + 0,2 s'écrit 0,3
            moved = std::strtod(buf, nullptr);
        } else moved = std::round(moved);
        moved = bound(moved);
        std::string got;
        if (!parseValue(types, s.type, jsNumber(moved), got)) return false;
        const JsonValue v = jsonOf(got);
        shown = written(&v);
        p.invalid = false;
        take(st, p, sink, cur, got);
        stepped = true;
        st.frames = 3;
        return true;
    };
    const std::string before = p.text;
    const Edit e = editBox(g, st, s.key, s.tab, x, boxTop, inputW, b.h, face, b.css, b.bw + 7, 0, p.text, p.invalid ? g.c->ink : g.written().ink, false, false, true, nudged);
    if (!stepped) typeInto(p, before);
    std::string wire;
    double typed = 0;
    const bool ok = read(p.text, wire, typed);
    if (e.active) p.invalid = !ok;
    const bool live = textOf(props, "when") == "input";
    if (ok && taking(p, e, live)) {
        take(st, p, sink, cur, wire);
        if (!e.active || e.entered) {
            const JsonValue v = jsonOf(wire);
            p.text = written(&v);
        }
    }
    p.active = e.active;
    if (!e.active) p.typing = false;
    if (e.active) focusRing(g, x, boxTop, inputW, b.h);
    // Les pas : un clic ajoute ou retire le pas, dans les bornes.
    int nudge = 0;
    const float sx = x + inputW;
    const float stepH = (s.sized ? b.h : kBoxH) / 2;
    const float stepsTop = boxTop + (b.h - 2 * stepH) / 2;
    const ImU32 stepInk = g.written().ink;
    for (int half = 0; half < 2; ++half) {
        const float sy = stepsTop + stepH * static_cast<float>(half);
        box(g, sx, sy - (half ? 1 : 0), 18, half ? stepH + 1 : stepH, g.c->surface, edgeOf(g, tc, refused), 1);
        const Touch t = hotZone(g, st, s.key + (half ? "/moins" : "/plus"), sx, sy, 18, stepH, 0, false);   // pas un arrêt de la touche Tab, comme dans la page
        if (t.clicked) nudge = half ? -1 : 1;
        if (t.hovered) g.dl->AddRectFilled({g.X(sx) + g.T(1), g.Y(sy) + g.T(1)}, {g.X(sx + 18) - g.T(1), g.Y(sy + stepH) - g.T(1)}, col(g.c->panel2));
        const float cx = g.o.x + (sx + 9) * g.k;
        const float cy = g.o.y + (sy + stepH / 2) * g.k;
        const float d = 3 * g.k;
        if (half) g.dl->AddTriangleFilled({cx - d, cy - d * 0.7f}, {cx + d, cy - d * 0.7f}, {cx, cy + d * 0.8f}, col(stepInk));
        else g.dl->AddTriangleFilled({cx - d, cy + d * 0.7f}, {cx + d, cy + d * 0.7f}, {cx, cy - d * 0.8f}, col(stepInk));
    }
    if (nudge != 0) nudged(nudge, p.text);   // le clic a pris le clavier au champ : son texte est de nouveau le nôtre
    if (!unit.empty()) text(g, unitFace, unitCss, b.h, sx + 18 + 6, boxTop, g.c->slate, unit);
    st.said[s.key] = p.text + unitSuffix(props);
}

// --- Énumération : une liste déroulante, ou le nom de sa valeur ------------------------------------------------------

// Ce qu'on tape, quand le clavier est à une liste, à un arbre, à un tableur, qui n'ont pas de champ de saisie : la fenêtre
// le demande au système comme pour un champ, dont le texte s'écrirait en at, sur une ligne de cette hauteur. Pas pour un
// doigt sur l'écran : le clavier du système s'y ouvrirait.
void wantLetters(ImVec2 at, float height)
{
    if (touched()) return;
    ImGuiPlatformImeData& ime = ImGui::GetCurrentContext()->PlatformImeData;
    ime.WantVisible = ime.WantTextInput = true;
    ime.InputPos = at;
    ime.InputLineHeight = height;
    ime.ViewportId = ImGui::GetMainViewport()->ID;
}

// La minuscule d'une lettre du latin, du grec ou du cyrillique qui s'écrit sur deux octets ; un autre signe reste ce qu'il est.
unsigned lowered(unsigned cp)
{
    if ((cp >= 0xC0 && cp <= 0xDE && cp != 0xD7) || (cp >= 0x391 && cp <= 0x3A9) || (cp >= 0x410 && cp <= 0x42F)) return cp + 0x20;
    if (cp >= 0x400 && cp <= 0x40F) return cp + 0x50;
    if (cp == 0x178) return 0xFF;
    if (cp < 0x100 || cp > 0x17E || cp == 0x130 || cp == 0x138 || cp == 0x149) return cp;
    const unsigned capital = (cp >= 0x139 && cp <= 0x148) || cp >= 0x179 ? 1u : 0u;   // les capitales y sont les nombres impairs
    return (cp & 1u) == capital ? cp + 1 : cp;
}

// Un texte sans ses accents ni ses majuscules, pour y chercher ce qu'on tape. Du latin, du grec et du cyrillique ; le reste
// d'Unicode y passe tel quel : c'est la seule approximation.
std::string plainText(const std::string& s)
{
    // Les lettres de U+00C0 à U+00FF, puis de U+0100 à U+017F, sans leur accent ; un point : celle-là n'en a pas à perdre.
    static const char kLatin[] = "aaaaaa.ceeeeiiii.nooooo..uuuuy..aaaaaa.ceeeeiiii.nooooo..uuuuy.y"
                                 "aaaaaaccccccccdd..eeeeeeeeeegggggggghh..iiiiiiiii...jjkk.llllll."
                                 "...nnnnnn...oooooo..rrrrrrsssssssstttt..uuuuuuuuuuuuwwyyyzzzzzz.";
    std::string out;
    for (std::size_t k = 0; k < s.size();) {
        const std::size_t n = charBytes(s, k);
        const unsigned char lead = static_cast<unsigned char>(s[k]);
        if (n == 1) out += lead >= 'A' && lead <= 'Z' ? static_cast<char>(lead + ('a' - 'A')) : s[k];
        else if (n == 2) {
            unsigned cp = ((lead & 0x1Fu) << 6) | (static_cast<unsigned char>(s[k + 1]) & 0x3Fu);
            if (cp >= 0x300 && cp < 0x370) {
                k += n;   // un accent posé sur la lettre d'avant
                continue;
            }
            const char bare = cp >= 0xC0 && cp < 0xC0 + sizeof kLatin - 1 ? kLatin[cp - 0xC0] : '.';
            if (bare != '.') out += bare;
            else {
                cp = lowered(cp);
                out += static_cast<char>(0xC0u | (cp >> 6));
                out += static_cast<char>(0x80u | (cp & 0x3Fu));
            }
        } else out.append(s, k, n);
        k += n;
    }
    return out;
}

// Des lettres tapées dans une liste, dans un arbre, mènent à la ligne qui commence par elles : la première à partir de
// celle qu'on a, en rond. La même lettre, redite, va à la suivante ; au-delà de 0,7 s de silence, une lettre commence une
// autre recherche. title(k) : ce que dit la ligne k ; go(k) : on y va. Une espace n'en est une que dans une recherche ; but :
// un signe qui n'en est jamais une, parce qu'il fait autre chose.
constexpr double kTyping = 0.7;
bool typing(const State& st) { return !st.letters.empty() && ImGui::GetTime() - st.lettersAt <= kTyping; }

template <class Title, class Go>
void typeAhead(State& st, std::ptrdiff_t count, std::ptrdiff_t at, const Title& title, const Go& go, ImWchar but = 0)
{
    for (const ImWchar typed : ImGui::GetIO().InputQueueCharacters) {
        if (count <= 0 || typed < 32 || typed == 127 || typed == but || (typed == ' ' && !typing(st))) continue;
        char one[5] = {};
        ImTextCharToUtf8(one, typed);
        st.letters = typing(st) && st.letters != one ? st.letters + one : std::string(one);
        st.lettersAt = ImGui::GetTime();
        const std::string wanted = plainText(st.letters);
        const std::ptrdiff_t from = (std::max)(std::ptrdiff_t{0}, st.letters == one ? at + 1 : at);
        for (std::ptrdiff_t k = 0; k < count; ++k) {
            const std::ptrdiff_t line = (from + k) % count;
            if (plainText(title(line)).compare(0, wanted.size(), wanted) != 0) continue;
            go(line);
            at = line;
            break;
        }
    }
}

// La liste dépliée d'une énumération, sous sa boîte (at, en pixels de la fenêtre), ou au-dessus s'il n'y a pas la place.
// C'est une fenêtre à part, qui garde les couleurs de la fenêtre — pas celles qu'on règle à l'élément — et la police de
// l'élément. width : sa largeur ; row : la ligne que le clavier y désigne ; opening : elle s'ouvre à cette image. Entrée,
// Espace, un clic choisissent une ligne ; Tab en dit une aussi, et c'est à l'appelant de voir si c'est la choisir ; Échap et
// un clic ailleurs la replient. Des lettres mènent à la valeur qui commence par elles.
struct Dropped {
    bool open = true;                // elle est encore dépliée
    int chosen = -1;                 // la ligne choisie
    ImGuiKey key = ImGuiKey_None;    // … ou repliée, par cette touche ; aucune : par la souris
};

Dropped dropList(const Ctx& g, State& st, const std::string& key, const ImVec4& at, float width, const std::vector<TypeValue>& values, int& row, bool opening)
{
    Dropped out;
    const Palette& pal = g.window();
    const std::string popup = "##choix/" + key;
    const int count = static_cast<int>(values.size());
    if (opening) {
        ImGui::OpenPopup(popup.c_str());
        st.letters.clear();
    }
    const float rowH = std::floor(24 * g.k + 0.5f);
    const float border = g.T(1);
    // Dix lignes au plus, sous ce qui la déplie ; au-dessus, quand elle n'y tient pas et qu'il y a là plus de place. Moins de lignes si
    // elle ne tient ni ici ni là : elle défile, plutôt que de finir hors de la fenêtre.
    const ImVec2 screen = ImGui::GetIO().DisplaySize;
    const float whole = rowH * static_cast<float>((std::min)(count, 10)) + 2 * border;
    const bool over = at.w + whole > screen.y && at.y > screen.y - at.w;
    const float room = over ? at.y : screen.y - at.w;
    const float height = whole <= room ? whole : (std::max)(1.0f, std::floor((room - 2 * border) / rowH)) * rowH + 2 * border;
    const float top = over ? at.y - height : at.w;
    ImGui::SetNextWindowPos({(std::max)(0.0f, (std::min)(at.x, screen.x - width)), top});
    ImGui::SetNextWindowSize({width, height});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(border, border));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, border);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_PopupRounding, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_ScrollbarSize, std::floor(11 * g.k));
    ImGui::PushStyleVar(ImGuiStyleVar_Alpha, 1.0f);
    ImGui::PushStyleColor(ImGuiCol_PopupBg, pal.pop);
    ImGui::PushStyleColor(ImGuiCol_Border, pal.ink);
    if (ImGui::BeginPopup(popup.c_str(), ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoResize)) {
        st.popupNow = true;
        wantLetters({at.x, at.y}, at.w - at.y);
        ImDrawList* dl = ImGui::GetWindowDrawList();
        const float size = g.size(g.mono, 13);
        // La touche qui vient de la déplier n'y choisit rien.
        const auto pressed = [&](ImGuiKey k, bool again = false) { return !opening && ImGui::IsKeyPressed(k, again); };
        const int before = row;
        if (pressed(ImGuiKey_DownArrow, true)) ++row;
        if (pressed(ImGuiKey_UpArrow, true)) --row;
        if (pressed(ImGuiKey_PageDown, true)) row += 9;
        if (pressed(ImGuiKey_PageUp, true)) row -= 9;
        if (pressed(ImGuiKey_Home)) row = 0;
        if (pressed(ImGuiKey_End)) row = count - 1;
        row = (std::max)(0, (std::min)(row, count - 1));
        for (const ImGuiKey k : {ImGuiKey_Enter, ImGuiKey_KeypadEnter, ImGuiKey_Tab, ImGuiKey_Space}) {
            if (!pressed(k) || (k == ImGuiKey_Space && typing(st))) continue;
            out.chosen = row;
            out.key = k;
        }
        typeAhead(st, count, row, [&](std::ptrdiff_t k) { return values[static_cast<std::size_t>(k)].name; }, [&](std::ptrdiff_t k) { row = static_cast<int>(k); });
        // La ligne désignée reste en vue.
        if (opening || row != before) {
            const float seen = ImGui::GetWindowSize().y - 2 * border;
            const float y0 = rowH * static_cast<float>(row);
            if (y0 < ImGui::GetScrollY()) ImGui::SetScrollY(y0);
            else if (y0 + rowH > ImGui::GetScrollY() + seen) ImGui::SetScrollY(y0 + rowH - seen);
            st.frames = 3;
        }
        for (int k = 0; k < count; ++k) {
            const ImVec2 a = ImGui::GetCursorScreenPos();
            const float rowW = ImGui::GetContentRegionAvail().x;
            ImGui::PushID(k);
            if (ImGui::InvisibleButton("##ligne", {rowW, rowH})) out.chosen = k;
            ImGui::PopID();
            if (ImGui::IsItemHovered() && (ImGui::GetIO().MouseDelta.x != 0 || ImGui::GetIO().MouseDelta.y != 0)) row = k;
            const bool marked = k == row;
            if (marked) dl->AddRectFilled(a, {a.x + rowW, a.y + rowH}, pal.ink);
            const std::string label = fitted(g, g.mono, 13, values[static_cast<std::size_t>(k)].name, (rowW - 18 * g.k) / g.k);
            write(dl, g.mono, size, {std::floor(a.x + 8 * g.k), textTop(g.mono, size, a.y, rowH)}, marked ? pal.onInk : pal.ink, label.c_str());
            st.zones[key + "/" + std::to_string(k)] = ImVec4(a.x, a.y, a.x + rowW, a.y + rowH);
        }
        if (pressed(ImGuiKey_Escape)) out.key = ImGuiKey_Escape;
        // Grisée ou cachée par le diagramme pendant qu'elle est dépliée, elle se replie, et rien n'est choisi ; de même quand
        // son écran s'en va.
        if (g.ghost || g.leaving) out.chosen = -1;
        if (g.ghost || g.leaving || out.chosen >= 0 || out.key == ImGuiKey_Escape) {
            ImGui::CloseCurrentPopup();
            out.open = false;
        }
        ImGui::EndPopup();
    } else out.open = false;   // un clic ailleurs l'a repliée
    ImGui::PopStyleColor(2);
    ImGui::PopStyleVar(7);
    st.frames = (std::max)(st.frames, 1);
    return out;
}

// Une bulle : ce que dit de plus ce que le pointeur désigne (l'attribut « title » d'une page), une demi-seconde après qu'il
// s'y est posé ; un clic l'enlève (hintQuiet), un doigt n'en montre pas. on : ce qu'il désigne ; says : ce qu'elle dit,
// 2 000 octets au plus.
void hint(const Ctx& g, State& st, const std::string& on, const std::string& says)
{
    if (says.empty() || touched() || st.popup || st.popupNow || st.dialogShown) return;
    st.hintNow = on;
    const ImGuiIO& io = ImGui::GetIO();
    const double now = ImGui::GetTime();
    const bool moved = io.MouseDelta.x != 0 || io.MouseDelta.y != 0;
    if (st.hint != on || (moved && now < st.hintSince + 0.5)) {
        st.hintSince = now;
        st.hintAt = io.MousePos;
    }
    if (st.hintQuiet == on) return;
    const double left = st.hintSince + 0.5 - now;
    if (left > 0) {
        redrawIn(st, left);
        return;
    }
    std::string whole = says.substr(0, 2000);
    while (!whole.empty() && whole.size() < says.size() && (static_cast<unsigned char>(says[whole.size()]) & 0xC0u) == 0x80u) whole.pop_back();
    if (whole.size() < says.size()) whole += dotsOf(g.regular);
    st.said["#bulle"] = whole;
    const Palette& pal = g.window();
    const ImVec2 screen = ImGui::GetIO().DisplaySize;
    const std::vector<std::string> lines = wrapped(g, g.regular, 12, whole, (std::min)(420.0f, screen.x / g.k - 24));
    const float size = g.size(g.regular, 12);
    const float lineH = std::floor(normalLine(g.regular, 12) * g.k + 0.5f);
    float w = 0;
    for (const std::string& line : lines) w = (std::max)(w, textWidth(g, g.regular, 12, line) * g.k);
    w = std::ceil(w + 16 * g.k);
    const float h = lineH * static_cast<float>(lines.size()) + std::floor(8 * g.k);
    // Sous le pointeur, ou au-dessus s'il n'y a pas la place ; elle ne le suit pas.
    const ImVec2 mouse = st.hintAt;
    const ImVec2 at{std::floor((std::max)(0.0f, (std::min)(mouse.x + 8 * g.k, screen.x - w))), std::floor(mouse.y + 20 * g.k + h <= screen.y ? mouse.y + 20 * g.k : (std::max)(0.0f, mouse.y - 8 * g.k - h))};
    ImGui::SetNextWindowPos(at);
    ImGui::SetNextWindowSize({w, h});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 0.0f);
    if (ImGui::Begin("##bulle", nullptr, ImGuiWindowFlags_Tooltip | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoResize |
                                             ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoBackground)) {
        ImDrawList* dl = ImGui::GetWindowDrawList();
        const float t = g.T(1);
        dl->AddRectFilled(at, {at.x + w, at.y + h}, pal.slate2);
        dl->AddRectFilled({at.x + t, at.y + t}, {at.x + w - t, at.y + h - t}, pal.pop);
        for (std::size_t k = 0; k < lines.size(); ++k)
            write(dl, g.regular, size, {std::floor(at.x + 8 * g.k), textTop(g.regular, size, at.y + std::floor(4 * g.k) + lineH * static_cast<float>(k), lineH)}, pal.ink, lines[k].c_str(), lines[k].c_str() + lines[k].size());
        st.zones["#bulle"] = ImVec4(at.x, at.y, at.x + w, at.y + h);
    }
    ImGui::End();
    ImGui::PopStyleVar(3);
}

void bodyEnum(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h)
{
    const Types& types = st.vue.types;
    const ImU32 tc = typeColor(*g.c, types, s.type);
    const TypeDef* named = typeNamed(types, splitType(s.type).base);
    const std::string name = enumName(named, value, false);
    if (!s.control) {
        readout(g, st, s, x, y, w, h, tc, name);
        return;
    }
    // Sa boîte prend ce qu'on règle de la bordure, du fond et des lettres ; sa flèche a l'encre de son nom.
    const Face face = lettered(g, g.mono);
    BoxLook b = boxLook(g, 2, BoxSort::Select, face);
    if (s.sized) b.h = (std::max)(1.0f, h);
    const float top = midTop(y, h, b.h);
    const ImU32 ink = g.written().ink;
    Part& p = st.parts[s.key];
    const std::vector<TypeValue> none;
    const std::vector<TypeValue>& values = named ? named->values : none;
    const double now = numberOr(value, std::nan(""));
    int current = -1;
    for (std::size_t k = 0; k < values.size(); ++k)
        if (values[k].value == now) current = static_cast<int>(k);
    const auto choose = [&](int k) {
        if (k < 0 || k >= static_cast<int>(values.size()) || k == current) return;
        sayTo(st, p, sink, jsNumber(values[static_cast<std::size_t>(k)].value));
    };
    const bool refused = !p.refusal.empty();
    box(g, x, top, w, b.h, fillOf(g, mix(tc, g.c->surface, 0.09f)), refused ? g.c->err : edgeOf(g, tc), b.bw, roundOf(g));
    text(g, face, b.css, b.h, x + b.bw + 11, top, ink, fitted(g, face, b.css, name, w - b.bw - 11 - 22));   // 7 px de marge, et les 4 px qu'un navigateur garde devant le nom
    {
        // Sa flèche, à droite.
        const float cx = g.o.x + (x + w - 13) * g.k;
        const float cy = g.o.y + (top + b.h / 2) * g.k;
        const float d = 4 * g.k;
        g.dl->AddTriangleFilled({cx - d, cy - d * 0.5f}, {cx + d, cy - d * 0.5f}, {cx, cy + d * 0.7f}, col(ink));
    }
    const Touch t = hotZone(g, st, s.key, x, top, w, b.h, s.tab);
    bool opening = t.clicked && !t.byKey;
    if (t.focus && !st.dialogShown && !st.popup && !g.inert) {
        // Au clavier, repliée : les flèches passent à la valeur d'avant, à la suivante ; Espace et Entrée la déplient.
        if (t.pressed && t.byKey) opening = true;
        else if (ImGui::IsKeyPressed(ImGuiKey_DownArrow)) choose(current + 1);
        else if (ImGui::IsKeyPressed(ImGuiKey_UpArrow)) choose(current < 0 ? 0 : current - 1);
        else if (ImGui::IsKeyPressed(ImGuiKey_Home, false)) choose(0);
        else if (ImGui::IsKeyPressed(ImGuiKey_End, false)) choose(static_cast<int>(values.size()) - 1);
    }
    if (opening && !values.empty()) {
        p.row = (std::max)(0, current);
        p.open = true;
    }
    if (t.ring || p.open) focusRing(g, x, top, w, b.h);
    if (p.open) {
        const Dropped drop = dropList(g, st, s.key, {g.X(x), g.Y(top), g.X(x + w), g.Y(top + b.h)}, g.X(x + w) - g.X(x), values, p.row, opening);
        if (drop.chosen >= 0 && drop.key != ImGuiKey_Tab) choose(drop.chosen);
        p.open = drop.open;
    }
    st.said[s.key] = name;
}

// --- Cluster : un groupe, un élément par champ -----------------------------------------------------------------------

float element(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h, int depth = 0);

// La valeur de départ d'un type, lue : gardée, car un groupe la demande à chaque image.
const JsonValue* defaultOf(State& st, const std::string& type)
{
    auto found = st.defaults.find(type);
    if (found == st.defaults.end()) found = st.defaults.emplace(type, jsonOf(defaultWire(st.vue.types, type))).first;
    return &found->second;
}

// Ce que vaut un champ dans la valeur de son cluster ; sa valeur de départ s'il n'y est pas.
const JsonValue* fieldValue(State& st, const TypeField& f, const JsonValue* cluster)
{
    if (cluster && cluster->kind == JsonKind::Object)
        if (const JsonValue* v = member(*cluster, f.id)) return v;
    if (f.hasInitial && !isScalarCluster(st.vue.types, f.type)) return &f.initial;
    return defaultOf(st, f.type);
}

float compactHeight(const Types& types, const std::string& type, bool control, int depth, const Ctx* g);

// La hauteur du corps d'un élément quand rien ne la règle.
float bodyNatural(const Types& types, const std::string& type, const std::string& style, bool control, const JsonValue& props, int depth = 0, const Ctx* g = nullptr)
{
    // g : le contexte où l'élément se dessine, habillé de ce qu'on lui règle — ses lettres, l'épaisseur de son trait
    // changent la hauteur de sa case, de son bouton, de son nombre ; sans lui, ses mesures d'office.
    const auto boxed = [&](float ownBorder, BoxSort sort) { return g ? boxLook(*g, ownBorder, sort, lettered(*g, g->mono)).h : kBoxH; };
    if (isPlot(style)) return 180;
    if (style == "table") return 180 - kBodyTop;
    if (style == "tree") return 200 - kBodyTop;
    if (style == "files") return 240 - kBodyTop;
    if (style == "picture") return 190 - kBodyTop;
    if (style == "web") return 260 - kBodyTop;
    if (type == "bool") {
        // Un bouton a 32 px, et 3 px d'ombre dessous ; l'ombre d'un bouton lumineux déborde de sa boîte. Les autres ont la
        // hauteur de leur forme, ou celle de la ligne de leur état quand ses lettres sont plus hautes.
        if (style == "button" || style == "lit") return (g ? keyTall(*g) : 32.0f) + (style == "button" ? 3.0f : 0.0f);
        static const struct { const char* style; float h; } kBools[] = {{"rocker", 28}, {"toggle", 46}, {"led", 20}};
        float part = 22;
        for (const auto& b : kBools)
            if (style == b.style) part = b.h;
        return g && g->look.size > 0 ? (std::max)(part, 1.4f * g->look.size) : part;
    }
    if (isNumberType(type)) {
        // Un cadran et un bouton rotatif ont la hauteur de leur dessin ; ce qui est debout, celle que sa taille d'office lui
        // laisse sous son nom ; un grand afficheur, celle de ses chiffres ; une barre graduée, celle de la barre et de son
        // échelle.
        if (style == "gauge") return kGauge.h;
        if (style == "knob") return kKnob.h;
        if (style == "big") return g ? bigLook(*g, props).h : bigSize(props) * 1.1f;
        if (style == "seven") return kSevenH;
        if (style == "clock") return dialOf(props).empty() ? 150 - kBodyTop : dialOf(props) == "digits" ? kClockH : kSevenH;
        if (isUpright(style, props)) return (style == "tank" ? 190.0f : style == "thermo" ? 200.0f : 180.0f) - kBodyTop;
        if (style == "bar") {
            // La barre et son échelle, ou la ligne de son nombre, plus haute (bodyLevel).
            const float barH = g ? (std::max)(14.0f, 2 * edgeWidth(*g, 1)) : 14.0f;
            const float block = scaleShown(style, props) && !rangeOf(props).flat ? barH + 17 : barH;
            const float line = !flagOf(props, "readout", true) || !g ? kBarH : readLine(lettered(*g, g->mono), sizedOr(*g, 13));
            return (std::max)(block, line);
        }
        if (style == "slider") return kBoxH;
        return boxed(control ? 2.0f : 1.0f, control ? BoxSort::Input : BoxSort::Output);
    }
    if (isScalarEnum(types, type)) return boxed(control ? 2.0f : 1.0f, control ? BoxSort::Select : BoxSort::Output);
    if (isScalarCluster(types, type)) {
        const TypeDef* named = typeNamed(types, splitType(type).base);
        float inside = 0;
        int count = 0;
        if (named && depth < 8) {
            for (const TypeField& f : named->fields) {
                if (!onPanel(types, f.type)) continue;
                inside += (count++ ? 6.0f : 0.0f) + compactHeight(types, f.type, control, depth + 1, g);
            }
        }
        if (!count) inside = 20.8f;   // « Ce cluster n'a pas de champ à montrer. »
        const float border = control ? 2.0f : 1.0f;
        return 2 * (g ? edgeWidth(*g, border) : border) + 16 + inside;
    }
    if (style == "list") return kListH;
    const bool tall = type == "string" ? numberOf(props, "lines", 1) > 1 : isMultiline(type);
    if (tall) return kAreaH;
    const bool editable = control && isEditable(types, type);
    return boxed(editable ? 2.0f : 1.0f, editable ? BoxSort::Input : BoxSort::Output);
}

// La hauteur d'un champ dans un groupe : son nom à gauche de son corps ; un groupe dans un groupe, son nom au-dessus.
float compactHeight(const Types& types, const std::string& type, bool control, int depth, const Ctx* g)
{
    const std::string style = partStyle(types, type, control);
    const float body = bodyNatural(types, type, style, control, noProps(), depth, g);
    if (style == "group") return kBodyTop + body;
    if (style == "button") return body;   // le bouton porte son nom
    return (std::max)(kLabelLine, body);
}

void bodyCluster(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h, int depth)
{
    const Types& types = st.vue.types;
    const ImU32 tc = typeColor(*g.c, types, s.type);
    const TypeDef* named = typeNamed(types, splitType(s.type).base);
    // Ce qu'on lui règle : sa surface est celle du corps ; son trait prend la couleur, l'épaisseur, l'arrondi. Ses champs
    // sont dessinés dans le même habit : leurs cases, leurs boutons prennent ce qui est réglé au groupe.
    const float border = edgeWidth(g, s.control ? 2.0f : 1.0f);
    box(g, x, y, w, h, g.c->surface, edgeOf(g, tc), border, roundOf(g));
    const float fx = x + border + 8;
    const float fw = (std::max)(10.0f, w - 2 * (border + 8));
    float at = y + border + 8;
    bool any = false;
    if (named && depth < 8) {
        for (const TypeField& f : named->fields) {
            if (!onPanel(types, f.type)) continue;
            any = true;
            Spec part;
            part.key = s.key + "/" + f.id;
            part.type = f.type;
            part.style = partStyle(types, f.type, s.control);
            part.name = f.name;
            part.props = &noProps();
            part.control = s.control;
            part.compact = true;
            part.tab = s.tab;
            // Un champ réglé : le groupe repart tout entier, ce champ changé. Un bouton d'un groupe n'arme rien.
            Sink into;
            into.say = [&st, &types, &sink, named, value, id = f.id](const std::string& wire, bool, bool, std::string& refusal) {
                std::string whole = "{";
                const auto put = [&whole](const std::string& name, const std::string& json) {
                    if (whole.size() > 1) whole += ',';
                    whole += flrt::json_quoted(name) + ":" + json;
                };
                for (const TypeField& other : named->fields) {
                    if (!onPanel(types, other.type)) continue;
                    put(other.id, other.id == id ? wire : dumped(*fieldValue(st, other, value)));
                }
                if (value && value->kind == JsonKind::Object) {
                    for (const flrt::JsonMember& m : value->members) {
                        bool known = false;
                        for (const TypeField& other : named->fields) known = known || (other.id == m.name && onPanel(types, other.type));
                        if (!known) put(m.name, dumped(m.value));
                    }
                }
                whole += "}";
                return sink.say ? sink.say(whole, false, false, refusal) : true;
            };
            at += element(g, st, part, fieldValue(st, f, value), into, fx, at, fw, 0, depth + 1) + 6;
        }
    }
    if (!any) text(g, g.regular, 12, 16.8f, fx + 6, at + 2, g.c->slate, fitted(g, g.regular, 12, "Ce cluster n'a pas de champ à montrer.", fw - 12));
}

// --- Tout le reste : un texte, saisi comme dans les propriétés d'une variable ; une liste -----------------------------

// Les couleurs et les mesures d'une barre de défilement, pour une liste et pour un texte de plusieurs lignes.
void pushScrollStyle(const Ctx& g)
{
    // Dans une boîte aux coins arrondis, la barre n'a pas de fond et s'arrondit : rien ne doit dépasser des coins.
    const float round = roundOf(g);
    ImGui::PushStyleVar(ImGuiStyleVar_ScrollbarSize, std::floor(11 * g.k));
    ImGui::PushStyleVar(ImGuiStyleVar_ScrollbarRounding, round * g.k);
    ImGui::PushStyleColor(ImGuiCol_ScrollbarBg, round > 0 ? IM_COL32(0, 0, 0, 0) : col(g.written().line2));
    ImGui::PushStyleColor(ImGuiCol_ScrollbarGrab, col(g.c->slate2));
    ImGui::PushStyleColor(ImGuiCol_ScrollbarGrabHovered, col(g.c->slate));
    ImGui::PushStyleColor(ImGuiCol_ScrollbarGrabActive, col(g.c->ink2));
}

void popScrollStyle()
{
    ImGui::PopStyleColor(4);
    ImGui::PopStyleVar(2);
}

// Une liste : un tableau à une dimension, un élément par ligne, son rang devant. Elle défile ; la touche Tab s'y arrête,
// et les flèches la font défiler.
void bodyList(const Ctx& g, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h)
{
    const Types& types = st.vue.types;
    const ImU32 tc = typeColor(*g.c, types, s.type);
    static const std::vector<JsonValue> kNone;
    const std::vector<JsonValue>& items = value && value->kind == JsonKind::Array ? value->items : kNone;
    const std::size_t shown = (std::min)(items.size(), std::size_t{500});
    const std::string item = makeType(splitType(s.type).base, 0);
    // Ce qu'on lui règle : son trait, l'arrondi de ses coins ; les lettres de ses lignes ; sa surface est celle du corps, et
    // ce qui y est écrit — ses lignes, leur rang, leurs filets — prend l'encre qui se lit sur un fond réglé.
    const Palette& on = g.written();
    const Face face = lettered(g, g.mono);
    const float bw = edgeWidth(g, 1);
    box(g, x, y, w, h, g.c->surface, edgeOf(g, tc), bw, roundOf(g));
    const float t = g.T(1);
    const float inset = bw > 0 ? g.T(bw) : 0.0f;
    const ImVec2 a{g.X(x) + inset, g.Y(y) + inset};
    const ImVec2 b{g.X(x + w) - inset, g.Y(y + h) - inset};
    if (b.x - a.x < 4 || b.y - a.y < 4) return;
    st.zones[s.key] = ImVec4(a.x, a.y, b.x, b.y);
    const float size = g.size(face, sizedOr(g, 12.5f));
    const float lineH = std::floor(normalLine(face, sizedOr(g, 12.5f)) * g.k + 0.5f);   // la ligne normale de sa police
    const float rowH = std::floor(lineH + 3 * g.k + 0.5f);                              // … 1 px au-dessus et au-dessous, son trait
    const float noteSize = g.size(face, 12);
    const float noteH = std::floor(noteSize + 4 * g.k + 0.5f);
    const float digit = face.font->CalcTextSizeA(size, FLT_MAX, 0.0f, "0").x;
    const float cellX = std::floor(6 * g.k + 3 * digit + 8 * g.k);
    std::vector<std::string> lines(shown);
    std::string said;
    float widest = 0;
    for (std::size_t k = 0; k < shown; ++k) {
        lines[k] = replaced(lineText(types, item, &items[k], s.props, s.base), '\n', " ");
        widest = (std::max)(widest, face.font->CalcTextSizeA(size, FLT_MAX, 0.0f, lines[k].c_str(), lines[k].c_str() + lines[k].size()).x);
        said += (k ? "\n" : "") + lines[k];
    }
    std::string note;
    if (items.size() > shown) note = "… " + std::to_string(items.size() - shown) + " de plus";
    else if (items.empty()) note = "tableau vide";
    if (!note.empty()) said += (said.empty() ? "" : "\n") + note;
    st.said[s.key] = said;
    const float contentW = cellX + widest + 6 * g.k;
    const float contentH = rowH * static_cast<float>(shown) + (note.empty() ? 0.0f : noteH);
    ImGui::SetCursorScreenPos(a);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_ChildBorderSize, 0.0f);
    ImGui::PushStyleColor(ImGuiCol_ChildBg, IM_COL32(0, 0, 0, 0));
    pushScrollStyle(g);
    const std::string id = "##liste/" + s.key;
    if (ImGui::BeginChild(id.c_str(), {b.x - a.x, b.y - a.y}, ImGuiChildFlags_None, ImGuiWindowFlags_HorizontalScrollbar | ImGuiWindowFlags_NoSavedSettings | (g.inert ? ImGuiWindowFlags_NoInputs : 0))) {
        ImDrawList* dl = ImGui::GetWindowDrawList();
        const ImVec2 o = ImGui::GetCursorScreenPos();
        const float top = ImGui::GetWindowPos().y;
        const float bottom = top + ImGui::GetWindowSize().y;
        const float fullW = (std::max)(contentW, ImGui::GetWindowSize().x);
        for (std::size_t k = 0; k < shown; ++k) {
            const float y0 = o.y + rowH * static_cast<float>(k);
            if (y0 + rowH < top || y0 > bottom) continue;
            const std::string rank = std::to_string(k);
            const float rankW = face.font->CalcTextSizeA(size, FLT_MAX, 0.0f, rank.c_str()).x;
            const float ty = textTop(face, size, y0 + g.k, lineH);
            write(dl, face, size, {std::floor(o.x + 6 * g.k + (std::max)(0.0f, 3 * digit - rankW)), ty}, col(on.slate), rank.c_str());
            write(dl, face, size, {o.x + cellX, ty}, col(on.ink), lines[k].c_str(), lines[k].c_str() + lines[k].size());
            dl->AddRectFilled({o.x, y0 + rowH - t}, {o.x + fullW, y0 + rowH}, col(on.line2));
        }
        if (!note.empty()) {
            const float y0 = o.y + rowH * static_cast<float>(shown);
            // Ses trois points, comme ceux d'un texte coupé : ceux que sa police sait dessiner.
            const std::string drawn = items.size() > shown ? dotsOf(face) + note.substr(std::string("…").size()) : note;
            write(dl, face, noteSize, {std::floor(o.x + 6 * g.k), textTop(face, noteSize, y0 + 2 * g.k, noteSize)}, col(on.slate), drawn.c_str());
        }
        ImGui::Dummy({contentW, contentH});
        if (!g.inert) {
            st.stops.push_back({s.key, s.tab, false});
            if (ImGui::IsWindowHovered() && ImGui::IsMouseClicked(0)) {
                st.clickTaken = true;
                st.focus = s.key;
                st.focusVisible = false;
                st.focusAsk.clear();
                st.focusAsked.clear();
            }
            if (st.focus == s.key && !st.dialogShown && !st.popup) {
                const float page = (std::max)(rowH, ImGui::GetWindowSize().y - rowH);
                float to = ImGui::GetScrollY();
                if (ImGui::IsKeyPressed(ImGuiKey_DownArrow)) to += rowH;
                if (ImGui::IsKeyPressed(ImGuiKey_UpArrow)) to -= rowH;
                if (ImGui::IsKeyPressed(ImGuiKey_PageDown) || ImGui::IsKeyPressed(ImGuiKey_Space)) to += page;
                if (ImGui::IsKeyPressed(ImGuiKey_PageUp)) to -= page;
                if (ImGui::IsKeyPressed(ImGuiKey_Home, false)) to = 0;
                if (ImGui::IsKeyPressed(ImGuiKey_End, false)) to = ImGui::GetScrollMaxY();
                to = (std::max)(0.0f, (std::min)(ImGui::GetScrollMaxY(), to));
                if (to != ImGui::GetScrollY()) {
                    ImGui::SetScrollY(to);
                    st.frames = 3;
                }
            }
        }
        st.scrolled[s.key] = ImGui::GetScrollY();
        if (int line = 0; takeLine(st, s.key, line)) ImGui::SetScrollY(line < 0 || line >= static_cast<int>(shown) ? kLowest : rowH * static_cast<float>(line));
    }
    ImGui::EndChild();
    popScrollStyle();
    ImGui::PopStyleColor(1);
    ImGui::PopStyleVar(2);
    if (st.focus == s.key && st.focusVisible) focusRing(g, x, y, w, h, 2);
}

// ----------------------------------------------------------------------------------------------------------------------
// Le disque (web/js/files.js, web/js/filebrowser.js) : les chemins, et ce qu'un champ de texte fait choisir
// ----------------------------------------------------------------------------------------------------------------------
//
// La fenêtre ne lit le disque que par ce que le programme lui donne (Desktop::disk, disk_transport.h), et jamais dans son propre
// fil : un lecteur du réseau qui ne répond plus la figerait.

void Errand::ask(std::function<void()> job)
{
    if (!desk_) {
        Desk* const desk = new Desk;
        try {
            desk->thread = new std::thread([desk] {
                for (;;) {
                    std::function<void()> next;
                    {
                        std::unique_lock<std::mutex> lock(desk->mu);
                        desk->news.wait(lock, [desk] { return static_cast<bool>(desk->job); });
                        next.swap(desk->job);
                    }
                    next();
                }
            });
        } catch (const std::system_error&) {
            delete desk;
            job();   // le système n'a plus de fil à donner : la fenêtre attendra
            return;
        }
        desk_ = desk;
    }
    {
        const std::lock_guard<std::mutex> lock(desk_->mu);
        desk_->job = std::move(job);
    }
    desk_->news.notify_one();
}

// Les chemins, comme filebrowser.js les lit. sep : ce qui y sépare les dossiers sur ce système ; sous Windows, « / » aussi.

// Le dernier nom d'un chemin.
std::string baseName(const std::string& path)
{
    std::size_t end = path.size();
    while (end > 0 && (path[end - 1] == '/' || path[end - 1] == '\\')) --end;
    if (end == 0) return path;
    const std::size_t cut = path.find_last_of("/\\", end - 1);
    const std::size_t from = cut == std::string::npos ? 0 : cut + 1;
    return path.substr(from, end - from);
}

std::string joinPath(const std::string& folder, const std::string& name, char sep)
{
    return !folder.empty() && folder.back() == sep ? folder + name : folder + sep + name;
}

bool isLetter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }

bool isAbsolute(const std::string& path, char sep)
{
    if (sep != '\\') return !path.empty() && path[0] == '/';
    return (path.size() >= 3 && isLetter(path[0]) && path[1] == ':' && (path[2] == '\\' || path[2] == '/')) || path.compare(0, 2, "\\\\") == 0;
}

// Le dossier qui contient ce chemin ; vide pour un nom seul, pour une racine.
std::string parentOf(const std::string& path, char sep)
{
    const std::size_t cut = path.find_last_of(sep == '\\' ? "/\\" : "/");
    if (cut == std::string::npos || cut + 1 == path.size()) return std::string();
    const std::string head = path.substr(0, cut);
    if (sep != '\\') return head.empty() ? std::string("/") : head;
    if (head.size() == 2 && isLetter(head[0]) && head[1] == ':') return head + sep;   // le lecteur lui-même
    return head.compare(0, 2, "\\\\") == 0 && head.find_first_of("/\\", 2) == std::string::npos ? std::string() : head;   // « \\serveur » seul n'est pas un dossier
}

// Un chemin tel qu'il se compare : sous Windows, la casse n'y compte pas.
std::string foldedPath(const std::string& path, char sep)
{
    if (sep != '\\') return path;
    std::string out;
    for (std::size_t k = 0; k < path.size();) {
        const std::size_t n = charBytes(path, k);
        if (n == 1) out += path[k] == '/' ? '\\' : path[k] >= 'A' && path[k] <= 'Z' ? static_cast<char>(path[k] + ('a' - 'A')) : path[k];
        else if (n == 2) {
            const unsigned cp = lowered(((static_cast<unsigned char>(path[k]) & 0x1Fu) << 6) | (static_cast<unsigned char>(path[k + 1]) & 0x3Fu));
            out += static_cast<char>(0xC0u | (cp >> 6));
            out += static_cast<char>(0x80u | (cp & 0x3Fu));
        } else out.append(path, k, n);
        k += n;
    }
    return out;
}

bool samePath(const std::string& a, const std::string& b, char sep) { return foldedPath(a, sep) == foldedPath(b, sep); }

// Ce chemin est-il celui de ce dossier, ou de quelque chose qui y est ?
bool within(const std::string& path, const std::string& folder, char sep)
{
    const std::string one = foldedPath(path, sep);
    std::string all = foldedPath(folder, sep);
    if (one == all) return true;
    if (all.empty() || all.back() != sep) all += sep;
    return one.compare(0, all.size(), all) == 0;
}

// Une étape d'un chemin : son nom, et le chemin jusqu'à elle.
struct Step {
    std::string name;
    std::string path;
};

// « C:\Users\moi » donne C:, Users, moi ; un partage du réseau (\\serveur\partage) tient lieu de lecteur.
std::vector<Step> crumbsOf(const std::string& path, char sep)
{
    std::vector<Step> out;
    std::string at;
    std::size_t from = 0;
    if (sep == '\\') {
        if (path.size() >= 2 && isLetter(path[0]) && path[1] == ':') from = 2;
        else if (path.compare(0, 2, "\\\\") == 0) {
            const std::size_t server = path.find(sep, 2);
            if (server != std::string::npos && server > 2 && server + 1 < path.size() && path[server + 1] != sep) from = (std::min)(path.find(sep, server + 1), path.size());
        }
        if (from > 0) {
            at = path.substr(0, from);
            out.push_back({at, from == 2 ? at + sep : at});
            at = out.back().path;
        }
    } else if (!path.empty() && path[0] == sep) {
        at = path.substr(0, 1);
        out.push_back({at, at});
        from = 1;
    }
    while (from < path.size()) {
        const std::size_t to = (std::min)(path.find(sep, from), path.size());
        if (to > from) {
            const std::string part = path.substr(from, to - from);
            at = at.empty() ? part : joinPath(at, part, sep);
            out.push_back({part, at});
        }
        from = to + 1;
    }
    return out;
}

// Les étapes que montre un explorateur, de la plus haute où l'on peut aller jusqu'à ce dossier. home : celui dont on ne sort pas ;
// vide : on va partout, et sous Windows l'ordinateur les précède toutes.
std::vector<Step> stepsOf(const std::string& path, char sep, const std::string& home)
{
    std::vector<Step> out;
    if (!home.empty()) out.push_back({baseName(home), home});
    else if (sep == '\\') out.push_back({"Ce PC", std::string()});
    for (const Step& step : crumbsOf(path, sep))
        if (home.empty() || (within(step.path, home, sep) && !samePath(step.path, home, sep))) out.push_back(step);
    return out;
}

// Le chemin d'une ligne de ce dossier ; l'ordinateur n'en a pas, et un lecteur y est le sien : « C: » est « C:\ ».
std::string pathIn(const std::string& folder, const std::string& name, char sep)
{
    if (!folder.empty()) return joinPath(folder, name, sep);
    return !name.empty() && (name.back() == '/' || name.back() == '\\') ? name : name + sep;
}

// Un chemin complet, ses « . » et ses « .. » suivis, sans séparateur à la fin : ce que vaut, pour l'explorateur, celui que le
// diagramme écrit.
std::string straightPath(const std::string& path, char sep)
{
    std::string out;
    std::vector<std::string> names;
    for (const Step& step : crumbsOf(sep == '\\' ? replaced(path, '/', "\\") : path, sep)) {
        if (out.empty()) out = step.path;
        else if (step.name == "..") {
            if (!names.empty()) names.pop_back();
        } else if (step.name != ".") names.push_back(step.name);
    }
    for (const std::string& name : names) out = joinPath(out, name, sep);
    return out;
}

// La taille et la date d'un fichier, comme on les écrit (filebrowser.js, sizeText et dateText).
std::string sizeText(std::uint64_t bytes)
{
    static const char* const kUnits[] = {"Ko", "Mo", "Go", "To"};
    static const char* const kSpace = "\xC2\xA0";   // une espace qui ne coupe pas la ligne
    if (bytes < 1024) return std::to_string(bytes) + (bytes == 1 ? " octet" : " octets");
    double n = static_cast<double>(bytes) / 1024;
    std::size_t unit = 0;
    for (; n >= 1024 && unit < 3; ++unit) n /= 1024;
    std::string out = fixedText(n, n < 10 ? 1 : 0);
    if (out.size() > 2 && out.compare(out.size() - 2, 2, ".0") == 0) out.resize(out.size() - 2);
    for (std::size_t at = out.find('.') == std::string::npos ? out.size() : 0; at > 3; at -= 3) out.insert(at - 3, kSpace);
    return replaced(out, '.', ",") + kSpace + kUnits[unit];
}

std::string dateText(long long time)
{
    std::tm t{};
    if (time == 0 || !localTime(static_cast<std::time_t>(time), t)) return std::string();
    char buf[64];
    std::snprintf(buf, sizeof buf, "%02d/%02d/%04d %02d:%02d", t.tm_mday, t.tm_mon + 1, t.tm_year + 1900, t.tm_hour, t.tm_min);
    return buf;
}

// Un signe de 16 px, au trait (filebrowser.js, ICONS) ; at : son coin, en pixels de la fenêtre ; ink, fill : déjà passées par col().
enum class Sign { Folder, File, Drive, Up };
void sign(ImDrawList* dl, float k, ImVec2 at, Sign which, ImU32 ink, ImU32 fill = 0)
{
    const auto to = [&](float x, float y) { return ImVec2(at.x + x * k, at.y + y * k); };
    const auto stroke = [&](std::initializer_list<ImVec2> points, ImDrawFlags closed = ImDrawFlags_None) {
        for (const ImVec2& p : points) dl->PathLineTo(p);
        dl->PathStroke(ink, 1.3f * k, closed);
    };
    if (which == Sign::Folder) {
        const ImVec2 shape[] = {to(1.5f, 3.5f), to(5.8f, 3.5f), to(7.3f, 5.3f), to(14.5f, 5.3f), to(14.5f, 12.5f), to(1.5f, 12.5f)};
        if (fill >> 24) dl->AddConcavePolyFilled(shape, 6, fill);
        for (const ImVec2& p : shape) dl->PathLineTo(p);
        dl->PathStroke(ink, 1.3f * k, ImDrawFlags_Closed);
    } else if (which == Sign::File) {
        stroke({to(3.5f, 1.5f), to(9.5f, 1.5f), to(12.5f, 4.5f), to(12.5f, 14.5f), to(3.5f, 14.5f)}, ImDrawFlags_Closed);
        stroke({to(9.5f, 1.5f), to(9.5f, 4.5f), to(12.5f, 4.5f)});
    } else if (which == Sign::Drive) {
        stroke({to(1.5f, 9.5f), to(14.5f, 9.5f), to(14.5f, 13.5f), to(1.5f, 13.5f)}, ImDrawFlags_Closed);
        stroke({to(3, 9.5f), to(4.5f, 3.5f), to(11.5f, 3.5f), to(13, 9.5f)});
        stroke({to(11.5f, 11.5f), to(12.5f, 11.5f)});
    } else {
        stroke({to(8, 13), to(8, 3)});
        stroke({to(4, 7), to(8, 3), to(12, 7)});
    }
}

// Ce que le petit dossier d'un champ fait choisir : le titre de la boîte, ce que dit sa bulle (files.js, WISH_TITLES et WISH_TIPS).
struct Choice {
    const char* kind;
    const char* title;
    const char* tip;
};
const Choice kChoices[] = {
    {"open", "Choisir un fichier", "Parcourir le disque pour choisir un fichier"},
    {"save", "Choisir un fichier à écrire", "Parcourir le disque pour choisir où écrire le fichier"},
    {"folder", "Choisir un dossier", "Parcourir le disque pour choisir un dossier"},
    {"any", "Choisir un fichier ou un dossier", "Parcourir le disque pour choisir un fichier ou un dossier"},
};

// … celui de ce champ : ce que dit son réglage (« browse »), sinon ce que le diagramme attend de sa variable. Nul : il n'en a pas.
// Comme wishOf (files.js) et ihmPicksFiles (src/view.cpp).
const Choice* choiceOf(const State& st, const Spec& s)
{
    if (!st.desktop || !st.desktop->disk || !s.item || s.item->loose || !s.item->v || s.type != "string") return nullptr;
    const std::string said = textOf(*s.props, "browse");
    if (said == "none" || numberOf(*s.props, "lines", 1) > 1) return nullptr;
    for (const std::string& kind : {said, s.item->v->path})
        for (const Choice& choice : kChoices)
            if (kind == choice.kind) return &choice;
    return nullptr;
}

// Les extensions que SDL attend d'une sorte de fichiers : « csv;txt » pour « *.csv;*.txt » ; « * » si ses motifs disent autre chose.
std::string extensionsOf(const std::string& patterns)
{
    std::string out;
    for (std::size_t from = 0; from <= patterns.size();) {
        const std::size_t to = (std::min)(patterns.find(';', from), patterns.size());
        const std::string one = patterns.substr(from, to - from);
        const bool plain = one.size() > 2 && one.compare(0, 2, "*.") == 0 && std::all_of(one.begin() + 2, one.end(), [](char c) { return isLetter(c) || (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.'; });
        if (!plain) return "*";
        out += (out.empty() ? "" : ";") + one.substr(2);
        from = to + 1;
    }
    return out;
}

// La boîte que SDL a ouverte se referme : files, ce qu'on y a choisi ; nul, elle ne s'est pas ouverte. De n'importe quel fil.
void SDLCALL boxClosed(void* userdata, const char* const* files, int)
{
    const std::unique_ptr<std::shared_ptr<BoxMail>> mail(static_cast<std::shared_ptr<BoxMail>*>(userdata));
    if (!files) (*mail)->tell(fl::disk::Picked::Missing, std::string(), std::string("la boîte des fichiers ne s'ouvre pas : ") + SDL_GetError());
    else if (!files[0]) (*mail)->tell(fl::disk::Picked::Closed, std::string(), std::string());
    else (*mail)->tell(fl::disk::Picked::Chosen, files[0], std::string());
    told();
}

// Fait choisir un chemin pour un champ, par la boîte des fichiers du système, devant la fenêtre : celle de Windows, dans un fil qui
// attend qu'on la referme ; ailleurs, celle que SDL trouve — le portail du bureau, zenity. value : le chemin que le champ a déjà.
void openBox(State& st, const Spec& s, const Choice& choice, const std::string& value)
{
    const fl::disk::Tools& disk = *st.desktop->disk;
    SDL_Window* const window = SDL_GetRenderWindow(st.renderer);
    fl::disk::Wish wish;
    wish.kind = choice.kind;
    wish.title = choice.title;
    if (wish.kind != "folder") wish.kinds = disk.kindsOf(orElse(textOf(*s.props, "files"), s.item->v->files));
    wish.value = value;
    st.box = std::make_shared<BoxMail>();
    st.boxFor = s.item->id;
    st.all.boxHost = st.mine;
    if (disk.box) {
        void* const owner = SDL_GetPointerProperty(SDL_GetWindowProperties(window), SDL_PROP_WINDOW_WIN32_HWND_POINTER, nullptr);
        st.boxErrand.ask([mail = st.box, pick = disk.pick, owner, wish] {
            std::string path;
            std::string why;
            fl::disk::Picked how = fl::disk::Picked::Missing;
            try {
                how = pick(wish, owner, path, why);
            } catch (const std::exception& e) {
                why = std::string("la boîte des fichiers ne s'ouvre pas : ") + e.what();
            }
            mail->tell(how, path, why);
            told();
        });
        return;
    }
    BoxMail& mail = *st.box;
    if (wish.kind != "folder") {
        for (const fl::disk::Kind& kind : wish.kinds) {
            mail.words.push_back(kind.name);
            mail.words.push_back(extensionsOf(kind.patterns));
        }
        mail.words.push_back("Tous les fichiers");
        mail.words.push_back("*");
        for (std::size_t k = 0; k + 1 < mail.words.size(); k += 2) mail.filters.push_back({mail.words[k].c_str(), mail.words[k + 1].c_str()});
    }
    const std::string at = trimmed(value).empty() ? disk.here() + disk.sep : isAbsolute(value, disk.sep) ? value : joinPath(disk.here(), value, disk.sep);
    const SDL_PropertiesID said = SDL_CreateProperties();
    SDL_SetPointerProperty(said, SDL_PROP_FILE_DIALOG_WINDOW_POINTER, window);
    SDL_SetStringProperty(said, SDL_PROP_FILE_DIALOG_TITLE_STRING, wish.title.c_str());
    SDL_SetStringProperty(said, SDL_PROP_FILE_DIALOG_LOCATION_STRING, at.c_str());
    SDL_SetPointerProperty(said, SDL_PROP_FILE_DIALOG_FILTERS_POINTER, mail.filters.data());
    SDL_SetNumberProperty(said, SDL_PROP_FILE_DIALOG_NFILTERS_NUMBER, static_cast<Sint64>(mail.filters.size()));
    SDL_ShowFileDialogWithProperties(wish.kind == "folder" ? SDL_FILEDIALOG_OPENFOLDER : wish.kind == "save" ? SDL_FILEDIALOG_SAVEFILE : SDL_FILEDIALOG_OPENFILE, &boxClosed,
                                     new std::shared_ptr<BoxMail>(st.box), said);
    SDL_DestroyProperties(said);
}

// La boîte des fichiers s'est refermée : ce qu'on y a choisi est la valeur du champ qui l'a ouverte, comme si on l'y avait tapé.
void takeBox(State& st)
{
    if (!st.box) return;
    fl::disk::Picked how = fl::disk::Picked::Closed;
    std::string path;
    {
        const std::lock_guard<std::mutex> lock(st.box->mu);
        if (!st.box->done) return;
        how = st.box->how;
        path = st.box->path;
        if (how == fl::disk::Picked::Missing) {
            // Là où l'on vient de cliquer ; si cette fenêtre n'est plus là, dans la principale.
            const auto host = std::find_if(st.all.windows.begin(), st.all.windows.end(), [&](const State* w) { return w->mine == st.all.boxHost; });
            State& said = host == st.all.windows.end() ? st : **host;
            said.status = st.box->why;
            said.statusError = true;
        }
    }
    st.box.reset();
    if (how != fl::disk::Picked::Chosen || st.ended) return;
    for (const Item& it : st.vue.items) {
        if (it.id != st.boxFor || it.decor || it.loose || !it.v) continue;
        Part& p = st.parts[it.id];
        p.typing = p.invalid = false;
        Sink sink;
        sink.say = [&it](const std::string& wire, bool latch, bool held, std::string& refusal) { return assign(it.v->id, wire, latch, held, refusal); };
        sayTo(st, p, sink, flrt::json_quoted(path));
    }
}

// Le petit dossier au bout d'un champ de texte (.fe-browse) : 28 px, dont deux sur le bord du champ. [y, h] : sa hauteur.
void browseKey(const Ctx& g, State& st, const Spec& s, const Choice& choice, float x, float y, float h, ImU32 edge, const std::string& value)
{
    const std::string key = s.key + "/parcourir";
    const Touch t = hotZone(g, st, key, x, y, 28, h, s.tab);
    const Palette& on = g.written();
    box(g, x, y, 28, h, t.hovered ? mix(on.ink, g.c->surface, 0.10f) : g.c->surface, edge, 1);
    sign(g.dl, g.k, {g.X(x + 6), g.Y(y + (h - 16) / 2)}, Sign::Folder, col(t.hovered ? on.ink : on.ink2));
    if (t.ring) focusRing(g, x, y, 28, h, 1, false);
    if (t.hovered) hint(g, st, key, choice.tip);
    if ((t.clicked || (t.pressed && t.byKey)) && !st.box) openBox(st, s, choice, value);
}

// Un texte coupé à 20 000 caractères, trois points à la fin : ce qu'un afficheur montre d'une valeur très longue.
std::string capped(const std::string& s)
{
    std::size_t at = 0;
    std::size_t count = 0;
    while (at < s.size() && count < 20000) {
        at += charBytes(s, at);
        ++count;
    }
    return at < s.size() ? s.substr(0, at) + "…" : s;
}

void bodyText(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h)
{
    const Types& types = st.vue.types;
    const JsonValue& props = *s.props;
    const ImU32 tc = typeColor(*g.c, types, s.type);
    const bool editable = s.control && isEditable(types, s.type);
    const bool tall = s.type == "string" ? numberOf(props, "lines", 1) > 1 : isMultiline(s.type);
    Part& p = st.parts[s.key];
    const Face face = lettered(g, g.mono);
    const float css = sizedOr(g, 13);

    if (!editable) {
        if (s.style == "list" && splitType(s.type).rank == 1) {
            bodyList(g, st, s, value, x, y, w, h);
            return;
        }
        const std::string shown = capped(s.type == "string" && value && value->kind == JsonKind::String ? value->text : shownText(types, s.type, value, &props, s.base));
        if (!tall) {
            readout(g, st, s, x, y, w, h, tc, shown, s.control);
            return;
        }
        // Plusieurs lignes : un texte qui défile, se choisit et se copie. Sa boîte a la hauteur de l'élément ; ses lignes
        // suivent le corps de ses lettres.
        const float bw = edgeWidth(g, 1);
        box(g, x, y, w, h, g.c->surface, s.control ? 0 : edgeOf(g, tc), bw, roundOf(g));
        if (s.control) dashedBox(g, x, y, w, h, edgeOf(g, tc), bw);
        p.text = shown;
        pushScrollStyle(g);
        editBox(g, st, s.key, s.tab, x + bw, y + bw, w - 2 * bw, h - 2 * bw, tallOf(face), css, 7, 3, p.text, g.written().ink, true, true);
        popScrollStyle();
        st.said[s.key] = shown;
        return;
    }

    const std::string cur = value ? dumped(*value) : defaultWire(types, s.type);
    const auto written = [&](const JsonValue* v) { return s.type == "string" ? (v && v->kind == JsonKind::String ? v->text : std::string()) : valueText(types, s.type, v, s.base); };
    follow(p, s.key, cur, written(value));
    const BoxLook b = boxLook(g, 2, BoxSort::Input, face);
    // Une commande dont la valeur est un chemin : un petit dossier, à droite du champ, le fait choisir sur le disque.
    const Choice* const choice = choiceOf(st, s);
    const float fw = choice ? (std::max)(1.0f, w - 26) : w;
    const bool filling = tall || s.sized;   // sa boîte a la hauteur de l'élément
    const float by = filling ? y : midTop(y, h, b.h);
    const float bh = filling ? (std::max)(1.0f, h) : b.h;
    const bool refused = !p.refusal.empty();
    const ImU32 ink = p.invalid ? g.c->ink : g.written().ink;
    box(g, x, by, fw, bh, p.invalid ? g.c->invalid : fillOf(g, mix(tc, g.c->surface, 0.09f)), p.invalid || refused ? g.c->err : edgeOf(g, tc), b.bw, roundOf(g));
    if (tall) pushScrollStyle(g);
    const std::string before = p.text;
    const Edit e = tall ? editBox(g, st, s.key, s.tab, x + b.bw, by + b.bw, w - 2 * b.bw, bh - 2 * b.bw, tallOf(face), b.css, 7, 3, p.text, ink, true)
                        : editBox(g, st, s.key, s.tab, x, by, fw, bh, face, b.css, b.bw + 7, 0, p.text, ink, false, false, true, nullptr, choice != nullptr);
    if (tall) popScrollStyle();
    typeInto(p, before);
    std::string wire;
    const bool ok = parseValue(types, s.type, p.text, wire);
    if (e.active) p.invalid = !ok;
    const bool live = textOf(props, "when") == "input";
    if (ok && taking(p, e, live)) take(st, p, sink, cur, dumped(jsonOf(wire)));
    if (tall && e.entered) st.focusAsk = s.key;   // Ctrl+Entrée valide, et la saisie continue
    p.active = e.active;
    if (!e.active) p.typing = false;
    if (choice) {
        const float kh = s.sized ? bh : kBoxH;
        browseKey(g, st, s, *choice, x + w - 28, by + (bh - kh) / 2, kh, edgeOf(g, tc, refused), p.text);
    }
    if (e.active) focusRing(g, x, by, fw, bh);
    st.said[s.key] = p.text;
}

// ----------------------------------------------------------------------------------------------------------------------
// Les graphes : ce qu'ils calculent (web/js/plot.js) et leur dessin (web/js/graph.js)
// ----------------------------------------------------------------------------------------------------------------------
//
// Trois graphes, comme dans la page : « chart », le graphe déroulant (un nombre, dont chaque écriture ajoute un point) ;
// « graph », le graphe (un tableau, une courbe par ligne d'un tableau à deux dimensions ou d'une matrice, un signal, des
// complexes par leurs deux parties) ; « xy », le graphe XY. Une valeur qui n'est pas finie coupe la courbe.

struct Curve {
    std::string name;
    std::vector<double> x;    // ses abscisses ; aucune quand elles sont régulières : x0 + i·dx
    std::vector<double> y;
    bool regular = true;
    double x0 = 0;
    double dx = 1;
    double at(std::size_t i) const { return regular ? x0 + static_cast<double>(i) * dx : x[i]; }
};

double finiteOr(const JsonValue* v, double fallback)
{
    const double n = numberOr(v, std::nan(""));
    return std::isfinite(n) ? n : fallback;
}

double stepOr(const JsonValue* v)
{
    const double n = numberOr(v, std::nan(""));
    return std::isfinite(n) && n != 0 ? n : 1;
}

std::vector<double> numbersOf(const JsonValue* a)
{
    std::vector<double> out;
    if (!a || a->kind != JsonKind::Array) return out;
    out.reserve(a->items.size());
    for (const JsonValue& v : a->items) out.push_back(numberOr(&v, std::nan("")));
    return out;
}

// Les courbes que la valeur d'un type donne à un graphe de ce style. name : celui de la variable ; x0 et dx : les
// abscisses d'un tableau, 0 et 1 d'office.
std::vector<Curve> seriesOf(const Types& types, const std::string& style, const std::string& type, const JsonValue* value, const std::string& name, const JsonValue* x0, const JsonValue* dx)
{
    const Split s = splitType(type);
    const bool num = isRealBase(s.base);
    const auto many = [&](const char* label, std::size_t k) { return (name.empty() ? std::string() : name + ", ") + label + " " + std::to_string(k); };
    const auto regular = [&](std::vector<double> y, const std::string& label) {
        Curve c;
        c.name = label;
        c.y = std::move(y);
        c.x0 = finiteOr(x0, 0);
        c.dx = stepOr(dx);
        return c;
    };
    static const std::vector<JsonValue> kNone;
    const std::vector<JsonValue>& rows = value && value->kind == JsonKind::Array ? value->items : kNone;
    const auto part = [](const JsonValue& z, std::size_t k) { return z.kind == JsonKind::Array && k < z.items.size() ? numberOr(&z.items[k], std::nan("")) : std::nan(""); };
    const auto field = [](const JsonValue* c, const std::string& id) -> const JsonValue* { return c && c->kind == JsonKind::Object ? member(*c, id) : nullptr; };
    const auto pair = [](std::vector<double> xs, std::vector<double> ys, const std::string& label) {
        const std::size_t n = (std::min)(xs.size(), ys.size());
        xs.resize(n);
        ys.resize(n);
        Curve c;
        c.name = label;
        c.regular = false;
        c.x = std::move(xs);
        c.y = std::move(ys);
        return c;
    };
    const auto parts = [&](const std::vector<JsonValue>& list, std::size_t k) {
        std::vector<double> out;
        out.reserve(list.size());
        for (const JsonValue& z : list) out.push_back(part(z, k));
        return out;
    };
    const PlotShape shape = s.base == "dict" ? PlotShape() : plotShape(types, s.base);
    std::vector<Curve> out;
    if (style == "graph") {
        if (num && s.rank == 1) out.push_back(regular(numbersOf(value), name));
        else if ((num && s.rank == 2) || (s.base == "mat" && s.rank == 0)) {
            for (std::size_t k = 0; k < rows.size(); ++k) out.push_back(regular(numbersOf(&rows[k]), many("ligne", k)));
        } else if (s.base == "c64" && s.rank == 1) {
            out.push_back(regular(parts(rows, 0), name.empty() ? std::string("réel") : name + ", réel"));
            out.push_back(regular(parts(rows, 1), name.empty() ? std::string("imaginaire") : name + ", imaginaire"));
        } else if (shape.kind == 1) {
            const auto one = [&](const JsonValue* signal, const std::string& label) {
                Curve c;
                c.name = label;
                c.y = numbersOf(field(signal, shape.a));
                c.x0 = shape.c.empty() ? 0 : finiteOr(field(signal, shape.c), 0);
                c.dx = stepOr(field(signal, shape.b));
                return c;
            };
            if (s.rank == 0) out.push_back(one(value, name));
            else if (s.rank == 1)
                for (std::size_t k = 0; k < rows.size(); ++k) out.push_back(one(&rows[k], many("signal", k)));
        }
        return out;
    }
    if (style != "xy") return out;
    if (s.base == "c64" && s.rank == 1) out.push_back(pair(parts(rows, 0), parts(rows, 1), name));
    else if (s.base == "c64" && s.rank == 2) {
        for (std::size_t k = 0; k < rows.size(); ++k) {
            const std::vector<JsonValue>& row = rows[k].kind == JsonKind::Array ? rows[k].items : kNone;
            out.push_back(pair(parts(row, 0), parts(row, 1), many("ligne", k)));
        }
    } else if ((num && s.rank == 2) || (s.base == "mat" && s.rank == 0)) {
        // La première ligne donne les abscisses de toutes les autres.
        const std::vector<double> xs = rows.empty() ? std::vector<double>() : numbersOf(&rows[0]);
        for (std::size_t k = 1; k < rows.size(); ++k) out.push_back(pair(xs, numbersOf(&rows[k]), many("ligne", k)));
    } else if (shape.kind == 2) {
        const auto one = [&](const JsonValue* c, const std::string& label) { return pair(numbersOf(field(c, shape.a)), numbersOf(field(c, shape.b)), label); };
        if (s.rank == 0) out.push_back(one(value, name));
        else if (s.rank == 1)
            for (std::size_t k = 0; k < rows.size(); ++k) out.push_back(one(&rows[k], many("courbe", k)));
    } else if (shape.kind == 3 && s.rank == 1) {
        std::vector<double> xs;
        std::vector<double> ys;
        for (const JsonValue& p : rows) {
            xs.push_back(numberOr(field(&p, shape.a), std::nan("")));
            ys.push_back(numberOr(field(&p, shape.b), std::nan("")));
        }
        out.push_back(pair(std::move(xs), std::move(ys), name));
    }
    return out;
}

// La courbe d'une trace : ses « length » derniers points, en numéros ou en secondes.
Curve trailCurve(const Trail* trail, const std::string& name, bool time, std::size_t length)
{
    Curve c;
    c.name = name;
    c.regular = false;
    if (!trail) return c;
    const std::size_t total = trail->v.size();
    const std::size_t from = total - (std::min)(total, (std::max)(std::size_t{1}, length));
    const std::vector<double>& xs = time ? trail->t : trail->n;
    c.x.assign(xs.begin() + static_cast<std::ptrdiff_t>(from), xs.end());
    c.y.assign(trail->v.begin() + static_cast<std::ptrdiff_t>(from), trail->v.end());
    return c;
}

// --- Les échelles ----------------------------------------------------------------------------------------------------

struct Extent {
    bool any = false;
    double xMin = HUGE_VAL;
    double xMax = -HUGE_VAL;
    double yMin = HUGE_VAL;
    double yMax = -HUGE_VAL;
};

Extent extentOf(const std::vector<const Curve*>& shown)
{
    Extent e;
    for (const Curve* s : shown) {
        for (std::size_t i = 0; i < s->y.size(); ++i) {
            const double y = s->y[i];
            const double x = s->at(i);
            if (!std::isfinite(y) || !std::isfinite(x)) continue;
            e.xMin = (std::min)(e.xMin, x);
            e.xMax = (std::max)(e.xMax, x);
            e.yMin = (std::min)(e.yMin, y);
            e.yMax = (std::max)(e.yMax, y);
        }
    }
    e.any = e.xMin <= e.xMax;
    return e;
}

// « 2e-4 » écrit en décimal, puis lu : le nombre le plus proche de 0,0002, et non un produit qui s'en écarte d'un cheveu.
double decimal(int mantissa, int exponent)
{
    char buf[40];
    std::snprintf(buf, sizeof buf, "%de%d", mantissa, exponent);
    return std::strtod(buf, nullptr);
}

// Le pas « rond » (1, 2 ou 5 fois une puissance de dix) qui donne à peu près « count » graduations sur une étendue.
double niceStep(double span, double count)
{
    if (!(span > 0) || !std::isfinite(span)) return 1;
    const double raw = span / (std::max)(1.0, count);
    const int e = static_cast<int>(std::floor(std::log10(raw)));
    const double r = raw / decimal(1, e);
    return r <= 1 ? decimal(1, e) : r <= 2 ? decimal(2, e) : r <= 5 ? decimal(5, e) : decimal(1, e + 1);
}

// Un multiple d'un pas rond, débarrassé de l'erreur d'arrondi du produit (0.6000000000000001).
double tidy(double v)
{
    char buf[40];
    std::snprintf(buf, sizeof buf, "%.12g", v);
    return std::strtod(buf, nullptr);
}

struct Ticks {
    double step = 1;
    std::vector<double> ticks;
};

// Les graduations d'un axe de min à max. Le pas est rond, d'après le nombre de graduations voulu ; ou celui qu'on donne
// (un repère orthonormé a le même sur ses deux axes).
Ticks ticksOf(double min, double max, double count, double step = 0)
{
    Ticks out;
    out.step = step > 0 ? step : niceStep(max - min, count);
    const double first = std::ceil(min / out.step - 1e-9);
    if (!std::isfinite(first)) return out;
    for (double k = first; k * out.step <= max + out.step * 1e-9 && out.ticks.size() < 200; ++k) out.ticks.push_back(k == 0 ? 0 : tidy(k * out.step));
    return out;
}

// Une étendue élargie à des bornes rondes, pour un axe automatique ; une étendue nulle s'ouvre autour de sa valeur.
void niceRange(double min, double max, double count, double& a, double& b, int depth = 0)
{
    if (!(max > min)) {
        const double pad = min == 0 || !std::isfinite(min) ? 1 : std::fabs(min) * 0.1;
        const double mid = std::isfinite(min) ? min : 0;
        a = mid - pad;
        b = mid + pad;
        if (depth == 0 && b > a) niceRange(mid - pad, mid + pad, count, a, b, 1);
        return;
    }
    const double step = niceStep(max - min, count);
    a = tidy(std::floor(min / step + 1e-9) * step);
    b = tidy(std::ceil(max / step - 1e-9) * step);
}

// Le texte d'une graduation, d'après le pas de son axe et sa plus grande valeur : les mêmes décimales, le même exposant
// pour toutes.
std::string tickText(double v, double step, double top)
{
    if (!std::isfinite(v)) return std::string();
    const double big = (std::max)(std::fabs(top), step);
    if (big >= 1e6 || big < 1e-3) {
        const int e = static_cast<int>(std::floor(std::log10(big) + 1e-9));
        const double scale = decimal(1, e);
        const int d = (std::max)(0, (std::min)(6, -static_cast<int>(std::floor(std::log10(step / scale) + 1e-9))));
        return v == 0 ? std::string("0") : fixedText(v / scale, d) + "e" + std::to_string(e);
    }
    const int d = (std::max)(0, (std::min)(8, -static_cast<int>(std::floor(std::log10(step) + 1e-9))));
    return fixedText(v, d);
}

// Une valeur lue sous le pointeur : six chiffres significatifs.
std::string readText(double v)
{
    if (std::isnan(v)) return "NaN";
    if (std::isinf(v)) return v > 0 ? "+∞" : "−∞";
    if (v == 0) return "0";
    const double a = std::fabs(v);
    char buf[48];
    if (a >= 1e6 || a < 1e-4) {
        std::snprintf(buf, sizeof buf, "%.4e", v);   // « 1.2340e+06 » : sans ses zéros de fin, l'exposant sans les siens
        const std::string s = buf;
        const std::size_t e = s.find('e');
        if (e == std::string::npos) return s;
        std::string mantissa = s.substr(0, e);
        if (mantissa.find('.') != std::string::npos) {
            while (mantissa.back() == '0') mantissa.pop_back();
            if (mantissa.back() == '.') mantissa.pop_back();
        }
        const int exponent = std::atoi(s.c_str() + e + 1);
        return mantissa + "e" + (exponent < 0 ? "-" : "+") + std::to_string(std::abs(exponent));
    }
    std::snprintf(buf, sizeof buf, "%.6g", v);
    return jsNumber(std::strtod(buf, nullptr));
}

// --- Alléger une longue courbe ---------------------------------------------------------------------------------------

struct Column {
    int col = 0;
    double first = 0;
    double lo = 0;
    double hi = 0;
    double last = 0;
    bool gap = false;   // une valeur non finie, ou une colonne vide, la sépare de la précédente
};

// Les points d'indice from à to (exclu) d'une courbe aux abscisses croissantes, ramenés à « cols » colonnes entre les
// abscisses xa et xb : pour chaque colonne qui a des points, son premier, son plus bas, son plus haut et son dernier.
std::vector<Column> thin(const Curve& s, std::size_t from, std::size_t to, double xa, double xb, int cols)
{
    std::vector<Column> out;
    const double scale = cols / (xb - xa);
    bool broken = true;
    for (std::size_t i = from; i < to; ++i) {
        const double y = s.y[i];
        const double x = s.at(i);
        if (!std::isfinite(y) || !std::isfinite(x)) {
            broken = true;
            continue;
        }
        const int col = static_cast<int>((std::min)(static_cast<double>(cols - 1), (std::max)(0.0, std::floor((x - xa) * scale))));
        if (!out.empty() && out.back().col == col && !broken) {
            Column& cur = out.back();
            cur.lo = (std::min)(cur.lo, y);
            cur.hi = (std::max)(cur.hi, y);
            cur.last = y;
            continue;
        }
        Column cur;
        cur.col = col;
        cur.first = cur.lo = cur.hi = cur.last = y;
        cur.gap = broken;
        broken = false;
        out.push_back(cur);
    }
    return out;
}

// Les indices [from, to[ des points d'une courbe aux abscisses croissantes qui tombent entre xa et xb, avec un voisin de
// chaque côté pour que la courbe entre et sorte du cadre.
void spanOf(const Curve& s, double xa, double xb, std::size_t& from, std::size_t& to)
{
    const std::size_t n = s.y.size();
    from = to = 0;
    if (!n) return;
    const double count = static_cast<double>(n);
    if (s.regular) {
        const double a = std::floor(((std::min)(xa, xb) - s.x0) / s.dx);
        const double b = std::ceil(((std::max)(xa, xb) - s.x0) / s.dx);
        const double lo = (std::min)(a, b);
        const double hi = (std::max)(a, b);
        if (std::isnan(lo) || std::isnan(hi)) return;
        from = static_cast<std::size_t>((std::min)(count, (std::max)(0.0, lo - 1)));
        to = static_cast<std::size_t>((std::max)(0.0, (std::min)(count, hi + 2)));
        return;
    }
    std::size_t lo = 0;
    std::size_t hi = n;
    while (lo < hi) {
        const std::size_t mid = (lo + hi) / 2;
        if (s.x[mid] < xa) lo = mid + 1;
        else hi = mid;
    }
    from = lo > 0 ? lo - 1 : 0;
    hi = n;
    while (lo < hi) {
        const std::size_t mid = (lo + hi) / 2;
        if (s.x[mid] <= xb) lo = mid + 1;
        else hi = mid;
    }
    to = (std::min)(n, lo + 1);
}

// L'indice du point d'une courbe aux abscisses croissantes le plus proche de l'abscisse x ; faux si elle est vide.
bool nearestIndex(const Curve& s, double x, std::size_t& index)
{
    const std::size_t n = s.y.size();
    if (!n) return false;
    if (s.regular) {
        const double k = std::round((x - s.x0) / s.dx);
        index = std::isnan(k) ? 0 : static_cast<std::size_t>((std::min)(static_cast<double>(n - 1), (std::max)(0.0, k)));
        return true;
    }
    std::size_t lo = 0;
    std::size_t hi = n - 1;
    while (lo < hi) {
        const std::size_t mid = (lo + hi) / 2;
        if (s.x[mid] < x) lo = mid + 1;
        else hi = mid;
    }
    index = lo > 0 && std::fabs(s.x[lo - 1] - x) <= std::fabs(s.x[lo] - x) ? lo - 1 : lo;
    return true;
}

// --- La géométrie : ce qu'on voit (les bornes des axes) et où (le cadre du tracé) ------------------------------------

struct PlotProps {
    std::string xLabel;
    std::string yLabel;
    std::string plot;       // « line », « points », « both »
    bool square = false;
    const JsonValue* item = nullptr;   // xMin, xMax, yMin, yMax : absents, ils sont automatiques
};

struct Geom {
    float left = 0;
    float top = 8;
    float plotW = 20;
    float plotH = 20;
    double xa = 0;
    double xb = 1;
    double ya = 0;
    double yb = 1;
    Ticks xTicks;
    Ticks yTicks;
    float W = 0;
    float H = 0;
};

Geom plotLayout(const Ctx& g, float W, float H, const std::string& kind, const PlotProps& props, const std::vector<const Curve*>& shown, const PlotView& view)
{
    Geom out;
    out.W = W;
    out.H = H;
    const Extent ext = extentOf(shown);
    const float right = 12;
    const float bottom = 20 + (props.xLabel.empty() ? 0.0f : 15.0f);
    out.plotH = (std::max)(20.0f, H - out.top - bottom);
    const double yCount = (std::max)(2.0, std::floor(static_cast<double>(out.plotH) / 28));
    // L'axe Y : ses bornes réglées, sinon une étendue ronde autour des courbes.
    double ya = 0;
    double yb = 1;
    if (ext.any) niceRange(ext.yMin, ext.yMax, yCount, ya, yb);
    if (hasNumber(*props.item, "yMin")) ya = numberOf(*props.item, "yMin", ya);
    if (hasNumber(*props.item, "yMax")) yb = numberOf(*props.item, "yMax", yb);
    if (!(yb > ya)) niceRange(ya, ya, yCount, ya, yb);
    // L'axe X : celui des courbes, au plus juste ; rond pour un graphe XY.
    double xa = ext.any ? ext.xMin : 0;
    double xb = ext.any ? ext.xMax : 1;
    if (kind == "xy" && ext.any) niceRange(ext.xMin, ext.xMax, 6, xa, xb);
    if (hasNumber(*props.item, "xMin")) xa = numberOf(*props.item, "xMin", xa);
    if (hasNumber(*props.item, "xMax")) xb = numberOf(*props.item, "xMax", xb);
    if (!(xb > xa)) {
        xa -= 0.5;
        xb += 0.5;
    }
    if (view.zoomed) {
        xa = view.xa;
        xb = view.xb;
        ya = view.ya;
        yb = view.yb;
    }
    Ticks yTicks = ticksOf(ya, yb, yCount);
    const auto widthOf = [&](const Ticks& ticks) {
        float widest = 0;
        for (const double v : ticks.ticks) widest = (std::max)(widest, textWidth(g, g.regular, 11, tickText(v, ticks.step, (std::max)(std::fabs(ya), std::fabs(yb)))));
        return widest;
    };
    const float labelled = props.yLabel.empty() ? 0.0f : 15.0f;
    out.left = std::ceil(widthOf(yTicks)) + 10 + labelled;
    out.plotW = (std::max)(20.0f, W - out.left - right);
    const bool square = kind == "xy" && props.square;
    if (square) {
        // Un repère orthonormé : la même longueur pour une unité sur les deux axes ; l'axe le plus serré s'élargit.
        const double ux = (xb - xa) / static_cast<double>(out.plotW);
        const double uy = (yb - ya) / static_cast<double>(out.plotH);
        if (ux > uy) {
            const double mid = (ya + yb) / 2;
            ya = mid - (ux * static_cast<double>(out.plotH)) / 2;
            yb = mid + (ux * static_cast<double>(out.plotH)) / 2;
            yTicks = ticksOf(ya, yb, yCount);
            out.left = std::ceil(widthOf(yTicks)) + 10 + labelled;
            out.plotW = (std::max)(20.0f, W - out.left - right);
        } else {
            const double mid = (xa + xb) / 2;
            xa = mid - (uy * static_cast<double>(out.plotW)) / 2;
            xb = mid + (uy * static_cast<double>(out.plotW)) / 2;
        }
    }
    // Un repère orthonormé a le même pas sur ses deux axes.
    out.xTicks = square ? ticksOf(xa, xb, 0, yTicks.step) : ticksOf(xa, xb, (std::max)(2.0, std::floor(static_cast<double>(out.plotW) / 72)));
    out.yTicks = yTicks;
    out.xa = xa;
    out.xb = xb;
    out.ya = ya;
    out.yb = yb;
    return out;
}

// --- Le dessin -------------------------------------------------------------------------------------------------------

// Un trait brisé, par morceaux : ImGui ne dessine pas d'un coup plus de 65 536 sommets.
struct Stroke {
    ImDrawList* dl = nullptr;
    ImU32 color = 0;
    float width = 1;
    std::vector<ImVec2> points;
    void to(const ImVec2& p)
    {
        points.push_back(p);
        if (points.size() >= 2048) {
            lift();
            points.push_back(p);
        }
    }
    void lift()
    {
        if (points.size() >= 2) dl->AddPolyline(points.data(), static_cast<int>(points.size()), color, width);
        points.clear();
    }
};

// Une marque de point, centrée, de rayon r (en pixels de la fenêtre).
void plotMark(ImDrawList* dl, std::size_t shape, float x, float y, float r, ImU32 color)
{
    if (r < 1.6f) {
        dl->AddRectFilled({x - r, y - r}, {x + r, y + r}, color);
        return;
    }
    switch (shape % 8) {
        case 1: dl->AddRectFilled({x - r * 0.85f, y - r * 0.85f}, {x + r * 0.85f, y + r * 0.85f}, color); break;
        case 2: dl->AddTriangleFilled({x, y - r * 1.1f}, {x + r, y + r * 0.8f}, {x - r, y + r * 0.8f}, color); break;
        case 3: dl->AddQuadFilled({x, y - r * 1.15f}, {x + r * 1.15f, y}, {x, y + r * 1.15f}, {x - r * 1.15f, y}, color); break;
        case 4: dl->AddTriangleFilled({x, y + r * 1.1f}, {x - r, y - r * 0.8f}, {x + r, y - r * 0.8f}, color); break;
        case 5:
        case 6: {
            const float d = shape % 8 == 5 ? r * 0.8f : 0.0f;
            const float e = shape % 8 == 5 ? r * 0.8f : r;
            const float width = (std::max)(1.2f, r * 0.55f);
            dl->AddLine({x - e, y - d}, {x + e, y + d}, color, width);
            dl->AddLine({x - d, y + e}, {x + d, y - e}, color, width);
            break;
        }
        case 7: dl->AddRectFilled({x - r * 0.4f, y - r}, {x + r * 0.4f, y + r}, color); break;
        default: dl->AddCircleFilled({x, y}, r, color, 16); break;
    }
}

float markSize(double n) { return n <= 40 ? 3.5f : n <= 400 ? 2.6f : n <= 4000 ? 1.8f : 1.2f; }

constexpr std::size_t kScatterMax = 20000;   // au-delà, un nuage de points n'est dessiné qu'en partie

// Un texte tourné d'un quart de tour, qui se lit de bas en haut, centré sur un point du modèle : le nom de l'axe Y.
void textTurned(const Ctx& g, const Face& f, float css, float cx, float cy, ImU32 color, const std::string& s)
{
    if (s.empty()) return;
    const float size = g.size(f, css);
    const ImVec2 dim = f.font->CalcTextSizeA(size, FLT_MAX, 0.0f, s.c_str(), s.c_str() + s.size());
    // ImGui écarte les lettres qui sortent du cadre de découpe avant de les dessiner : le texte s'écrit donc d'abord à
    // plat dans ce cadre, puis ses sommets sont portés à leur place.
    const ImVec2 corner{std::floor(g.dl->GetClipRectMin().x) + 1, std::floor(g.dl->GetClipRectMin().y) + 1};
    const ImVec2 middle{corner.x + std::floor(dim.x / 2), corner.y + std::floor(dim.y / 2)};
    const ImVec2 centre{std::floor(g.o.x + cx * g.k + 0.5f), std::floor(g.o.y + cy * g.k + 0.5f)};
    const int first = g.dl->VtxBuffer.Size;
    write(g.dl, f, size, corner, col(color), s.c_str(), s.c_str() + s.size());
    for (int k = first; k < g.dl->VtxBuffer.Size; ++k) {
        ImVec2& p = g.dl->VtxBuffer[k].pos;
        const float dx = p.x - middle.x;
        const float dy = p.y - middle.y;
        p = ImVec2(centre.x + dy, centre.y - dx);
    }
}

struct PlotScale {
    const Ctx* g = nullptr;
    const Geom* geom = nullptr;
    float ox = 0;   // le coin du tracé, en pixels du modèle
    float oy = 0;
    // La place d'une valeur dans le tracé, en pixels du modèle ; bornée : un point très loin du cadre ne fait pas déborder
    // les calculs du dessin.
    float px(double x) const
    {
        const double at = static_cast<double>(geom->left) + (x - geom->xa) / (geom->xb - geom->xa) * static_cast<double>(geom->plotW);
        return static_cast<float>((std::max)(-30000.0, (std::min)(30000.0, at)));
    }
    float py(double y) const
    {
        const double at = static_cast<double>(geom->top) + static_cast<double>(geom->plotH) - (y - geom->ya) / (geom->yb - geom->ya) * static_cast<double>(geom->plotH);
        return static_cast<float>((std::max)(-30000.0, (std::min)(30000.0, at)));
    }
    ImVec2 at(double x, double y) const { return ImVec2(g->o.x + (ox + px(x)) * g->k, g->o.y + (oy + py(y)) * g->k); }
};

void plotPaint(const Ctx& g, const PlotScale& sc, const std::string& kind, const PlotProps& props, const std::vector<Curve>& series, const std::set<std::size_t>& hidden)
{
    const Geom& G = *sc.geom;
    const float ox = sc.ox;
    const float oy = sc.oy;
    const float t = g.T(1);
    const float x0 = g.X(ox + G.left);
    const float y0 = g.Y(oy + G.top);
    const float x1 = g.X(ox + G.left + G.plotW);
    const float y1 = g.Y(oy + G.top + G.plotH);
    g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(g.c->plotBg));
    // Le quadrillage, discret ; le zéro, un peu plus marqué.
    const auto vertical = [&](double v, ImU32 color) {
        const float x = g.X(ox + sc.px(v));
        if (x >= x0 && x < x1) g.dl->AddRectFilled({x, y0}, {x + t, y1}, col(color));
    };
    const auto horizontal = [&](double v, ImU32 color) {
        const float y = g.Y(oy + sc.py(v));
        if (y >= y0 && y < y1) g.dl->AddRectFilled({x0, y}, {x1, y + t}, col(color));
    };
    for (const double v : G.xTicks.ticks) vertical(v, g.c->plotGrid);
    for (const double v : G.yTicks.ticks) horizontal(v, g.c->plotGrid);
    if (G.ya < 0 && G.yb > 0) horizontal(0, g.c->plotZero);
    if (kind == "xy" && G.xa < 0 && G.xb > 0) vertical(0, g.c->plotZero);
    box(g, ox + G.left, oy + G.top, G.plotW, G.plotH, 0, g.c->line, 1);
    // Les graduations et les noms des axes : de l'encre, jamais la couleur d'une courbe.
    const double yTop = (std::max)(std::fabs(G.ya), std::fabs(G.yb));
    for (const double v : G.yTicks.ticks) text(g, g.regular, 11, 14, ox, oy + sc.py(v) - 7, g.c->slate, tickText(v, G.yTicks.step, yTop), 2, G.left - 6);
    const double xTop = (std::max)(std::fabs(G.xa), std::fabs(G.xb));
    float lastEnd = -1e9f;
    for (const double v : G.xTicks.ticks) {
        const std::string label = tickText(v, G.xTicks.step, xTop);
        const float w = textWidth(g, g.regular, 11, label);
        const float x = (std::min)(G.W - w / 2 - 1, (std::max)(w / 2 + 1, sc.px(v)));
        if (x - w / 2 < lastEnd + 6) continue;   // une graduation qui toucherait la précédente n'est pas écrite
        text(g, g.regular, 11, 0, ox + x - w / 2, oy + G.top + G.plotH + 5, g.c->slate, label);
        lastEnd = x + w / 2;
    }
    if (!props.xLabel.empty()) text(g, g.regular, 11, 0, ox + G.left, oy + G.top + G.plotH + 20, g.c->ink2, fitted(g, g.regular, 11, props.xLabel, G.plotW), 1, G.plotW);
    if (!props.yLabel.empty()) textTurned(g, g.regular, 11, ox + 10, oy + G.top + G.plotH / 2, g.c->ink2, fitted(g, g.regular, 11, props.yLabel, G.plotH));
    // Les courbes, dans le cadre.
    g.dl->PushClipRect({x0, y0}, {x1, y1}, true);
    const bool withLine = props.plot != "points";
    const bool withMarks = props.plot == "points" || props.plot == "both";
    for (std::size_t k = 0; k < series.size(); ++k) {
        if (hidden.count(k)) continue;
        const Curve& s = series[k];
        const ImU32 color = col(curveColor(*g.c, k));
        const std::size_t n = s.y.size();
        Stroke stroke;
        stroke.dl = g.dl;
        stroke.color = color;
        stroke.width = (std::max)(1.0f, 1.6f * g.k);
        if (kind == "xy") {
            const std::size_t stride = (std::max)(std::size_t{1}, (n + kScatterMax - 1) / kScatterMax);
            if (withLine) {
                for (std::size_t i = 0; i < n; i += stride) {
                    const double x = s.at(i);
                    const double y = s.y[i];
                    if (!std::isfinite(x) || !std::isfinite(y)) stroke.lift();
                    else stroke.to(sc.at(x, y));
                }
                stroke.lift();
            }
            if (withMarks) {
                const float r = markSize(static_cast<double>(n) / static_cast<double>(stride)) * g.k;
                for (std::size_t i = 0; i < n; i += stride) {
                    const double x = s.at(i);
                    const double y = s.y[i];
                    if (!std::isfinite(x) || !std::isfinite(y)) continue;
                    const ImVec2 p = sc.at(x, y);
                    plotMark(g.dl, k, p.x, p.y, r, color);
                }
            }
            continue;
        }
        // Des abscisses croissantes : seuls les points du cadre comptent, et une longue courbe est ramenée à une colonne
        // par pixel (son plus bas et son plus haut y restent).
        std::size_t from = 0;
        std::size_t to = 0;
        spanOf(s, G.xa, G.xb, from, to);
        if (to < from) to = from;
        if (withLine) {
            if (static_cast<double>(to - from) > 3.0 * static_cast<double>(G.plotW)) {
                const int cols = (std::max)(1, static_cast<int>(std::floor(G.plotW + 0.5f)));
                for (const Column& c : thin(s, from, to, G.xa, G.xb, cols)) {
                    const float x = g.o.x + (ox + G.left + (static_cast<float>(c.col) + 0.5f) * G.plotW / static_cast<float>(cols)) * g.k;
                    const auto point = [&](double y) { return ImVec2(x, g.o.y + (oy + sc.py(y)) * g.k); };
                    if (c.gap) stroke.lift();
                    stroke.to(point(c.first));
                    stroke.to(point(c.lo));
                    stroke.to(point(c.hi));
                    stroke.to(point(c.last));
                }
            } else {
                for (std::size_t i = from; i < to; ++i) {
                    const double y = s.y[i];
                    const double x = s.at(i);
                    if (!std::isfinite(y) || !std::isfinite(x)) stroke.lift();
                    else stroke.to(sc.at(x, y));
                }
            }
            stroke.lift();
        }
        if (withMarks || to - from == 1) {
            const std::size_t count = to - from;
            const std::size_t stride = (std::max)(std::size_t{1}, (count + kScatterMax - 1) / kScatterMax);
            const float r = (withMarks ? markSize(static_cast<double>(count) / static_cast<double>(stride)) : 2.6f) * g.k;
            for (std::size_t i = from; i < to; i += stride) {
                const double y = s.y[i];
                const double x = s.at(i);
                if (!std::isfinite(y) || !std::isfinite(x)) continue;
                const ImVec2 p = sc.at(x, y);
                plotMark(g.dl, k, p.x, p.y, r, color);
            }
        }
    }
    g.dl->PopClipRect();
}

// --- Le graphe d'un élément ------------------------------------------------------------------------------------------

// Ce qu'une variable vaut à présent : ce que le programme en a dit, sinon sa valeur de départ.
const JsonValue* valueOfVar(State& st, const Var& v)
{
    const auto found = st.shown.find(v.id);
    if (found != st.shown.end() && found->second.has) return &found->second.value;
    if (v.hasInitial && !isScalarCluster(st.vue.types, v.type)) return &v.initial;
    return defaultOf(st, v.type);
}

// Ce qu'un élément montre avec sa variable (« more », dans cet ordre), nommé par son identifiant, sinon par son nom. Un
// graphe : les indicateurs de la vue qui se tracent de la même façon. Un arbre : le tableau de textes qui donne ses
// branches — un seul, une commande aussi.
std::vector<const Var*> moreOf(const Vue& vue, const Item& it)
{
    std::vector<const Var*> out;
    if (it.decor || it.loose || !it.v) return out;
    const JsonValue* more = member(it.props, "more");
    if (!more || more->kind != JsonKind::Array) return out;
    const bool tree = it.style == "tree";
    const auto fits = [&](const Var& v) {
        if (tree) return v.type == "string[]" && v.id != it.v->id;
        if (v.control || v.id == it.v->id || !onPanel(vue.types, v.type)) return false;
        const std::vector<std::string> styles = plotStyles(vue.types, v.type);
        return std::find(styles.begin(), styles.end(), it.style) != styles.end();
    };
    for (const JsonValue& said : more->items) {
        if (said.kind != JsonKind::String) continue;
        const Var* found = nullptr;
        for (const Var& v : vue.vars)
            if (!found && v.id == said.text && fits(v)) found = &v;
        for (const Var& v : vue.vars)
            if (!found && v.name == said.text && fits(v)) found = &v;
        if (found && std::find(out.begin(), out.end(), found) == out.end()) out.push_back(found);
        if (tree && !out.empty()) break;
    }
    return out;
}

// Le nombre d'écritures qu'un graphe déroulant garde.
std::size_t historyOf(const Item& it)
{
    const double wanted = std::round(numberOf(it.props, "history", 0));
    return static_cast<std::size_t>((std::min)(65536.0, (std::max)(16.0, wanted != 0 ? wanted : 1024.0)));
}

void bodyPlot(const Ctx& g0, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h)
{
    const Types& types = st.vue.types;
    const JsonValue& item = *s.props;
    const ImU32 tc = typeColor(*g0.c, types, s.type);
    // Ce qu'on lui règle : sa surface est celle du corps ; son trait prend la couleur, l'épaisseur, l'arrondi. Tout ce que
    // le graphe dessine dedans — sa légende, son tracé, sa grille, ses courbes — prend ce qui se lit sur un fond réglé.
    const float edge = edgeWidth(g0, 1);
    box(g0, x, y, w, h, g0.c->surface, edgeOf(g0, tc), edge, roundOf(g0));
    Ctx g = g0;
    g.c = &g0.written();
    // Ses courbes.
    const std::string label = orElse(textOf(item, "label"), s.name);
    std::vector<Curve> series;
    const std::vector<const Var*> more = s.item ? moreOf(st.vue, *s.item) : std::vector<const Var*>();
    if (s.style == "chart") {
        if (s.item && !s.item->loose) {
            const bool time = textOf(item, "xMode") == "time";
            const std::size_t length = historyOf(*s.item);
            const auto trailOf = [&](const Var& v) -> const Trail* {
                const auto found = st.shown.find(v.id);
                return found == st.shown.end() ? nullptr : &found->second.trail;
            };
            series.push_back(trailCurve(trailOf(*s.item->v), label, time, length));
            for (const Var* m : more) series.push_back(trailCurve(trailOf(*m), m->name, time, length));
        }
    } else {
        const JsonValue* x0 = member(item, "x0");
        const JsonValue* dx = member(item, "dx");
        series = seriesOf(types, s.style, s.type, value, label, x0, dx);
        for (const Var* m : more) {
            std::vector<Curve> extra = seriesOf(types, s.style, m->type, valueOfVar(st, *m), m->name, x0, dx);
            for (Curve& c : extra) series.push_back(std::move(c));
        }
    }
    {
        // Les noms que l'on a donnés aux courbes, un par ligne ; une ligne vide laisse le sien à la courbe.
        const std::string names = textOf(item, "names");
        std::size_t at = 0;
        for (std::size_t k = 0; k < series.size() && at <= names.size(); ++k) {
            const std::size_t end = (std::min)(names.find('\n', at), names.size());
            const std::string name = trimmed(names.substr(at, end - at));
            if (!name.empty()) series[k].name = name;
            at = end + 1;
        }
    }
    PlotProps props;
    props.item = &item;
    props.xLabel = orElse(textOf(item, "xLabel"), s.style == "chart" && textOf(item, "xMode") == "time" ? "temps (s)" : "");
    props.yLabel = orElse(textOf(item, "yLabel"), textOf(item, "unit"));
    props.plot = textOf(item, "plot");
    if (props.plot != "points" && props.plot != "both" && props.plot != "line") props.plot = s.style == "xy" && splitType(s.type).base == "c64" && props.plot.empty() ? "points" : "line";
    props.square = flagOf(item, "square", false);

    PlotView& view = st.plots[s.key];
    // Une courbe cachée qui n'existe plus n'est plus cachée : celle qui prendrait son rang se verrait.
    for (auto k = view.hidden.begin(); k != view.hidden.end();) {
        if (*k >= series.size() && !series.empty()) k = view.hidden.erase(k);
        else ++k;
    }
    std::vector<const Curve*> shown;
    std::size_t points = 0;
    for (std::size_t k = 0; k < series.size(); ++k) {
        if (view.hidden.count(k)) continue;
        shown.push_back(&series[k]);
        points += series[k].y.size();
    }

    // Dans sa boîte : son trait, 6 px de marge (4 en bas), la légende dès deux courbes, puis le tracé.
    const float fx = x + edge + 6;
    float fy = y + edge + 6;
    const float fw = w - 2 * (edge + 6);
    float fh = h - 2 * edge - 10;
    const auto nameOf = [&](std::size_t k) { return series[k].name.empty() ? "courbe " + std::to_string(k + 1) : series[k].name; };
    if (series.size() >= 2 && fw > 30) {
        // La légende : un clic sur une entrée cache ou remontre sa courbe.
        const float keyH = normalLine(g.regular, 11.5f);
        const bool pointsOnly = props.plot == "points";
        const float sample = pointsOnly ? 7.0f : 14.0f;
        struct Key {
            float x, y, w;
            std::string name;
            bool more;
        };
        std::vector<Key> keys;
        float cx = 0;
        float cy = 0;
        const auto place = [&](float kw, const std::string& name, bool isMore) {
            if (cx > 0 && cx + kw > fw) {
                cx = 0;
                cy += keyH + 2;
            }
            keys.push_back({cx, cy, kw, name, isMore});
            cx += kw + 10;
        };
        for (std::size_t k = 0; k < series.size() && k < 8; ++k) {
            const std::string name = fitted(g, g.regular, 11.5f, nameOf(k), fw - 4 - sample - 5);
            place(4 + sample + 5 + textWidth(g, g.regular, 11.5f, name), name, false);
        }
        if (series.size() > 8) {
            const std::string note = "+ " + std::to_string(series.size() - 8) + (series.size() > 9 ? " autres, en gris" : " autre, en gris");
            place(textWidth(g, g.regular, 11.5f, note), note, true);
        }
        const float legendH = (std::max)(18.0f, cy + keyH);
        const float shift = cy == 0 ? (18 - keyH) / 2 : 0.0f;   // une seule rangée : centrée dans ses 18 px
        for (std::size_t k = 0; k < keys.size(); ++k) {
            const Key& key = keys[k];
            const float kx = fx + key.x;
            const float ky = fy + key.y + shift;
            if (key.more) {
                text(g, g.regular, 11.5f, keyH, kx, ky, g.c->slate, key.name);
                continue;
            }
            const bool off = view.hidden.count(k) > 0;
            const Touch touch = hotZone(g, st, s.key + "/courbe/" + std::to_string(k), kx, ky, key.w, keyH, s.tab);
            if (touch.clicked || (touch.pressed && touch.byKey)) {
                if (off) view.hidden.erase(k);
                else view.hidden.insert(k);
                st.frames = 3;
            }
            if (touch.hovered) box(g, kx, ky, key.w, keyH, g.c->panel, 0, 0);
            const ImU32 tint = curveColor(*g.c, k);
            const ImU32 faded = (tint & 0x00FFFFFFu) | (static_cast<ImU32>(0.3f * 255) << 24);
            if (pointsOnly) g.dl->AddCircleFilled({g.o.x + (kx + 2 + 3.5f) * g.k, g.o.y + (ky + keyH / 2) * g.k}, 3.5f * g.k, col(off ? faded : tint), 16);
            else box(g, kx + 2, ky + keyH / 2 - 1.5f, 14, 3, off ? faded : tint, 0, 0);
            const float tx = kx + 2 + sample + 5;
            text(g, g.regular, 11.5f, keyH, tx, ky, off ? g.c->slate2 : g.c->ink2, key.name);
            if (off) {
                const float tw = textWidth(g, g.regular, 11.5f, key.name);
                g.dl->AddRectFilled({g.X(tx), g.Y(ky + keyH / 2)}, {g.X(tx + tw), g.Y(ky + keyH / 2) + g.T(1)}, col(g.c->slate2));
            }
            if (touch.ring) focusRing(g, kx, ky, key.w, keyH, 1, false);
        }
        fy += legendH + 4;
        fh -= legendH + 4;
    }
    std::string said = std::string(s.style == "chart" ? "Graphe déroulant" : s.style == "xy" ? "Graphe XY" : "Graphe") + " : " + std::to_string(shown.size()) + (shown.size() > 1 ? " courbes, " : " courbe, ") +
                       std::to_string(points) + (points > 1 ? " points" : " point");
    if (fw < 30 || fh < 30) {
        st.said[s.key] = said;
        return;
    }
    const Geom G = plotLayout(g, fw, fh, s.style, props, shown, view);
    PlotScale sc;
    sc.g = &g;
    sc.geom = &G;
    sc.ox = fx;
    sc.oy = fy;
    plotPaint(g, sc, s.style, props, series, view.hidden);
    if (points == 0) text(g, g.regular, 12, 16.8f, fx, fy + fh * 0.4f, g.c->slate2, "aucun point", 1, fw);
    {
        // Pour les essais : ce que le graphe montre, ses bornes et son cadre.
        char buf[200];
        std::snprintf(buf, sizeof buf, " | vue=%.12g,%.12g,%.12g,%.12g | cadre=%d,%d,%d,%d | zoom=%d", G.xa, G.xb, G.ya, G.yb, static_cast<int>(std::floor(fx + G.left + 0.5f)), static_cast<int>(std::floor(fy + G.top + 0.5f)),
                      static_cast<int>(std::floor(G.plotW + 0.5f)), static_cast<int>(std::floor(G.plotH + 0.5f)), view.zoomed ? 1 : 0);
        said += buf;
        said += " | noms=";
        for (std::size_t k = 0; k < series.size(); ++k) said += (k ? ";" : "") + nameOf(k) + (view.hidden.count(k) ? " (cachée)" : "");
        st.said[s.key] = said;
    }

    // Le pointeur : un rectangle tiré agrandit ce qu'il entoure, un double-clic revient à l'échelle automatique ; sans
    // rien tirer, une étiquette donne les valeurs sous le pointeur.
    ImGui::SetNextItemAllowOverlap();
    const Touch touch = hotZone(g, st, s.key + "/tracé", fx, fy, fw, fh, 0, false);
    if (touch.hovered || touch.held) ImGui::SetMouseCursor(ImGuiMouseCursor_Arrow);
    const ImVec2 mouse = ImGui::GetIO().MousePos;
    const float mx = (mouse.x - g.o.x) / g.k - fx;   // le pointeur, dans le tracé, en pixels du modèle
    const float my = (mouse.y - g.o.y) / g.k - fy;
    const bool inPlot = mx >= G.left && mx <= G.left + G.plotW && my >= G.top && my <= G.top + G.plotH;
    const auto reset = [&] {
        if (!view.zoomed) return;
        view.zoomed = false;
        st.frames = 3;
    };
    if (touch.pressed && !touch.byKey && inPlot) {
        view.dragging = true;
        view.x0 = view.x1 = mx;
        view.y0 = view.y1 = my;
    }
    if (view.dragging && touch.held) {
        view.x1 = (std::min)(G.left + G.plotW, (std::max)(G.left, mx));
        view.y1 = (std::min)(G.top + G.plotH, (std::max)(G.top, my));
    }
    if (view.dragging && !touch.held) {
        view.dragging = false;
        const float dw = std::fabs(view.x1 - view.x0);
        const float dh = std::fabs(view.y1 - view.y0);
        // Un rectangle agrandit ce qu'il entoure ; un trait presque horizontal, l'axe X seul ; presque vertical, l'axe Y seul.
        if (touch.released && (dw >= 8 || dh >= 8)) {
            const auto fxOf = [&](float px) { return G.xa + static_cast<double>((px - G.left) / G.plotW) * (G.xb - G.xa); };
            const auto fyOf = [&](float py) { return G.ya + static_cast<double>((G.top + G.plotH - py) / G.plotH) * (G.yb - G.ya); };
            double xa = G.xa;
            double xb = G.xb;
            double ya = G.ya;
            double yb = G.yb;
            if (dw >= 8) {
                xa = fxOf((std::min)(view.x0, view.x1));
                xb = fxOf((std::max)(view.x0, view.x1));
            }
            if (dh >= 8) {
                ya = fyOf((std::max)(view.y0, view.y1));
                yb = fyOf((std::min)(view.y0, view.y1));
            }
            if (xb > xa && yb > ya) {
                view.zoomed = true;
                view.xa = xa;
                view.xb = xb;
                view.ya = ya;
                view.yb = yb;
            }
        }
        st.frames = 3;
    }
    if (touch.hovered && ImGui::IsMouseDoubleClicked(0)) reset();
    if (view.zoomed) {
        // « Échelle auto », en haut à droite du tracé.
        const std::string name = "Échelle auto";
        const float bw = textWidth(g, g.regular, 11.5f, name) + 16;
        const float bh = std::floor(11.5f * g.regular.ratio + 0.5f) + 4;
        const float bx = fx + fw - 16 - bw;
        const float by = fy + 12;
        const Touch button = hotZone(g, st, s.key + "/auto", bx, by, bw, bh, s.tab);
        box(g, bx, by, bw, bh, button.hovered ? g.c->panel : g.c->surface, g.c->line, 1);
        text(g, g.regular, 11.5f, bh, bx, by, g.c->ink2, name, 1, bw);
        if (button.ring) focusRing(g, bx, by, bw, bh, 1, false);
        if (button.clicked || (button.pressed && button.byKey)) reset();
    }
    if (view.dragging) {
        const float ax = (std::min)(view.x0, view.x1);
        const float ay = (std::min)(view.y0, view.y1);
        const float bx = (std::max)(view.x0, view.x1);
        const float by = (std::max)(view.y0, view.y1);
        const ImVec2 a{g.X(fx + ax), g.Y(fy + ay)};
        const ImVec2 b{g.X(fx + bx), g.Y(fy + by)};
        g.dl->AddRectFilled(a, b, IM_COL32(255, 210, 63, 56));
        g.dl->AddRect(a, {b.x + 1, b.y + 1}, IM_COL32(0xb8, 0x93, 0x0f, 255), 0.0f, g.T(1));
        st.frames = (std::max)(st.frames, 1);
        return;
    }
    if (!touch.hovered || !inPlot || shown.empty()) return;

    // Sous le pointeur.
    struct Row {
        ImU32 color;
        std::string value;
        std::string name;
    };
    std::vector<Row> rows;
    std::string head;
    float anchor = mx;
    const auto ring = [&](double vx, double vy, ImU32 color) {
        const float px = sc.px(vx);
        const float py = sc.py(vy);
        if (px < G.left - 1 || px > G.left + G.plotW + 1 || py < G.top - 1 || py > G.top + G.plotH + 1) return;
        const ImVec2 p = sc.at(vx, vy);
        g.dl->AddCircleFilled(p, 5 * g.k, col(g.c->plotBg), 20);
        g.dl->AddCircleFilled(p, 3 * g.k, col(color), 20);
    };
    std::vector<std::size_t> ranks;   // le rang de chaque courbe montrée qui a des points
    for (std::size_t k = 0; k < series.size(); ++k)
        if (!view.hidden.count(k) && !series[k].y.empty()) ranks.push_back(k);
    if (ranks.empty()) return;
    if (s.style == "xy") {
        // Le point le plus proche du pointeur, à 30 pixels au plus.
        bool found = false;
        std::size_t bestCurve = 0;
        std::size_t bestIndex = 0;
        float best = 0;
        for (const std::size_t k : ranks) {
            const Curve& c = series[k];
            for (std::size_t i = 0; i < c.y.size(); ++i) {
                const double vx = c.at(i);
                const double vy = c.y[i];
                if (!std::isfinite(vx) || !std::isfinite(vy)) continue;
                const float dx = sc.px(vx) - mx;
                const float dy = sc.py(vy) - my;
                const float d2 = dx * dx + dy * dy;
                if (!found || d2 < best) {
                    found = true;
                    best = d2;
                    bestCurve = k;
                    bestIndex = i;
                }
            }
        }
        if (!found || best > 30.0f * 30.0f) return;
        const Curve& c = series[bestCurve];
        const double vx = c.at(bestIndex);
        const double vy = c.y[bestIndex];
        const ImU32 tint = curveColor(*g.c, bestCurve);
        ring(vx, vy, tint);
        anchor = sc.px(vx);
        head = c.name;
        rows.push_back({tint, readText(vx), orElse(props.xLabel, "x")});
        rows.push_back({tint, readText(vy), orElse(props.yLabel, "y")});
    } else {
        // Le trait suit l'abscisse du point le plus proche de la première courbe ; chaque courbe donne sa valeur la plus proche.
        const double vx = G.xa + static_cast<double>((mx - G.left) / G.plotW) * (G.xb - G.xa);
        const Curve& first = series[ranks.front()];
        std::size_t index = 0;
        if (!nearestIndex(first, vx, index)) return;
        const double at = first.at(index);
        if (!std::isfinite(at)) return;
        anchor = sc.px(at);
        if (anchor >= G.left - 1 && anchor <= G.left + G.plotW + 1) {
            const float lx = g.X(fx + anchor);
            g.dl->AddRectFilled({lx, g.Y(fy + G.top)}, {lx + g.T(1), g.Y(fy + G.top + G.plotH)}, col(g.c->slate));
        }
        head = orElse(props.xLabel, s.style == "chart" ? "point" : "x") + " = " + readText(at);
        for (const std::size_t k : ranks) {
            const Curve& c = series[k];
            std::size_t i = 0;
            if (!nearestIndex(c, at, i)) continue;
            const double vy = c.y[i];
            const ImU32 tint = curveColor(*g.c, k);
            if (std::isfinite(vy)) ring(c.at(i), vy, tint);
            rows.push_back({tint, readText(vy), !c.name.empty() ? c.name : ranks.size() > 1 ? "courbe " + std::to_string(k + 1) : props.yLabel});
        }
    }
    // L'étiquette : la valeur d'abord, le nom ensuite ; à droite du trait, à gauche s'il n'y a pas la place.
    const float lineH = 15.5f;
    const std::size_t count = (std::min)(rows.size(), std::size_t{9});
    const std::string rest = rows.size() > 9 ? "et " + std::to_string(rows.size() - 9) + " autres" : std::string();
    float tw = head.empty() ? 0.0f : textWidth(g, g.regular, 11.5f, head);
    for (std::size_t k = 0; k < count; ++k) tw = (std::max)(tw, 10 + 6 + textWidth(g, g.mono, 12, rows[k].value) + (rows[k].name.empty() ? 0.0f : 6 + textWidth(g, g.regular, 11.5f, rows[k].name)));
    if (!rest.empty()) tw = (std::max)(tw, textWidth(g, g.regular, 11.5f, rest));
    tw = (std::min)(220.0f, tw + 16);
    const float th = 10 + lineH * static_cast<float>((head.empty() ? 0 : 1) + count + (rest.empty() ? 0 : 1));
    float tx = anchor + 12 + tw > fw ? anchor - 12 - tw : anchor + 12;
    tx = (std::max)(0.0f, tx);
    const float ty = (std::max)(0.0f, (std::min)(fh - th, my - th / 2));
    g.dl->PushClipRect({g.X(fx), g.Y(fy)}, {g.X(fx + fw), g.Y(fy + fh)}, true);
    g.dl->AddRectFilled({g.X(fx + tx) + g.T(1), g.Y(fy + ty) + g.T(2)}, {g.X(fx + tx + tw) + g.T(2), g.Y(fy + ty + th) + g.T(3)}, IM_COL32(0, 0, 0, g.c->dark ? 90 : 30));
    box(g, fx + tx, fy + ty, tw, th, g.c->surface, g.c->line, 1);
    float row = fy + ty + 5;
    if (!head.empty()) {
        text(g, g.regular, 11.5f, lineH, fx + tx + 8, row, g.c->slate, fitted(g, g.regular, 11.5f, head, tw - 16));
        row += lineH;
    }
    for (std::size_t k = 0; k < count; ++k) {
        box(g, fx + tx + 8, row + lineH / 2 - 1, 10, 2, rows[k].color, 0, 0);
        const float vw = textWidth(g, g.mono, 12, rows[k].value);
        text(g, g.mono, 12, lineH, fx + tx + 8 + 16, row, g.c->ink, rows[k].value);
        text(g, g.regular, 11.5f, lineH, fx + tx + 8 + 16 + vw + 6, row, g.c->slate, fitted(g, g.regular, 11.5f, rows[k].name, tw - 16 - 16 - vw - 6));
        row += lineH;
    }
    if (!rest.empty()) text(g, g.regular, 11.5f, lineH, fx + tx + 8, row, g.c->slate, rest);
    g.dl->PopClipRect();
    st.said[s.key + "/lecture"] = head;
}

// --- Un tableur (web/js/table.js) : une valeur faite de plusieurs, montrée en lignes et en colonnes, une par case -----
//
// Il montre ce que les diagrammes produisent (tableKind) : un tableau de clusters, une ligne par élément et une colonne
// par champ ; un tableau de valeurs simples, une seule colonne ; un tableau à deux dimensions, une matrice ; un
// dictionnaire, sa clé d'abord. Deux parties, comme dans la page : ce que sont les colonnes et les lignes d'une valeur, la
// même valeur une case ou une ligne changées, ce qui se copie et ce qui se colle ; puis, plus bas, ce qu'on en voit et ce
// qu'on y fait (TableFrame). Une valeur n'est jamais changée en place : chaque réglage en rend une neuve, qui part entière.

struct TableColumn {
    enum class At { Field, Key, Self, Rank };
    std::string id;                     // celui du champ, qui survit à un champ renommé ; « @ », les clés ; « 0 », la seule colonne ; d'une grille, son rang
    std::string name;                   // le nom du champ, « Clé », « Valeur », un rang
    std::string title;                  // celui que la fiche lui donne, sinon son nom
    std::string type;
    At at = At::Self;                   // d'où vient la case : un champ, la clé, la ligne même, un rang de la rangée
    std::size_t rank = 0;               // son rang dans la valeur, quoi que dise la fiche : un diagramme la reconnaît par là
    const TypeField* field = nullptr;
    int w = -1;                         // sa largeur réglée, ou -1
    JsonValue look;                     // ses décimales (« digits »), comme lineText les lit
    bool hidden = false;
};

// Un entier réglé dans ses bornes, ou -1 (wholeIn).
int wholeIn(const JsonValue* v, int low, int high)
{
    if (!v || v->kind != JsonKind::Number || !(v->number >= low && v->number <= high) || v->number != std::floor(v->number)) return -1;
    return static_cast<int>(v->number);
}

// Ce que la fiche dit de chaque colonne (« cols » : [{ id, title, w, digits, hidden }]), sans ce qui n'en nomme aucune.
std::vector<const JsonValue*> columnSettings(const JsonValue& props)
{
    std::vector<const JsonValue*> out;
    const JsonValue* cols = member(props, "cols");
    if (!cols || cols->kind != JsonKind::Array) return out;
    for (const JsonValue& c : cols->items)
        if (c.kind == JsonKind::Object && !textOf(c, "id").empty()) out.push_back(&c);
    return out;
}

std::size_t longest(const JsonValue* rows)
{
    std::size_t n = 0;
    if (!rows || rows->kind != JsonKind::Array) return n;
    for (const JsonValue& row : rows->items)
        if (row.kind == JsonKind::Array) n = (std::max)(n, row.items.size());
    return n;
}

// Le nombre de colonnes d'une grille : la plus longue rangée, ou plus si la fiche en nomme davantage — une grille vide
// montre celles qu'on lui a nommées. Un rang nommé a quatre chiffres au plus et reste sous mille : au-delà, il est mal écrit.
std::size_t gridWidth(const JsonValue* value, const JsonValue& props)
{
    std::size_t n = longest(value);
    for (const JsonValue* set : columnSettings(props)) {
        const std::string id = textOf(*set, "id");
        const bool digits = id.size() <= 4 && std::all_of(id.begin(), id.end(), [](char ch) { return ch >= '0' && ch <= '9'; }) && (id.size() == 1 || id[0] != '0');
        if (digits && std::atoi(id.c_str()) < 1000) n = (std::max)(n, static_cast<std::size_t>(std::atoi(id.c_str())) + 1);
    }
    return n;
}

// Les colonnes d'une valeur, dans l'ordre où le tableur les montre, les cachées comprises. L'ordre de « cols » est celui des
// colonnes, celles qu'il ne nomme pas après les autres ; dans une grille, une colonne reste à son rang.
std::vector<TableColumn> columnsOf(const Types& types, const std::string& type, const JsonValue* value, const JsonValue& props)
{
    std::vector<TableColumn> own;
    const TableKind kind = tableKind(types, type);
    if (kind == TableKind::None) return own;
    const std::string line = lineTypeOf(type);
    const auto add = [&](const std::string& id, const std::string& name, const std::string& of, TableColumn::At at) -> TableColumn& {
        TableColumn col;
        col.id = id;
        col.name = name;
        col.type = of;
        col.at = at;
        col.rank = own.size();
        own.push_back(col);
        return own.back();
    };
    if (kind == TableKind::Dict) add("@", "Clé", splitType(type).key, TableColumn::At::Key);
    if (kind == TableKind::Grid) {
        const std::string cell = makeType(splitType(line).base, 0);
        const std::size_t width = gridWidth(value, props);
        own.reserve(width);
        for (std::size_t k = 0; k < width; ++k) add(std::to_string(k), std::to_string(k), cell, TableColumn::At::Rank);
    } else if (isScalarCluster(types, line)) {
        for (const TypeField& f : typeNamed(types, splitType(line).base)->fields)
            if (onPanel(types, f.type)) add(f.id, f.name, f.type, TableColumn::At::Field).field = &f;
    } else add("0", "Valeur", line, TableColumn::At::Self);
    std::vector<const JsonValue*> said(own.size(), nullptr);
    std::vector<std::size_t> order;
    for (const JsonValue* set : columnSettings(props)) {
        const std::string id = textOf(*set, "id");
        auto found = std::find_if(own.begin(), own.end(), [&](const TableColumn& c) { return c.id == id; });
        if (found == own.end()) found = std::find_if(own.begin(), own.end(), [&](const TableColumn& c) { return c.name == id; });
        if (found == own.end()) continue;
        const std::size_t k = static_cast<std::size_t>(found - own.begin());
        if (!said[k] && kind != TableKind::Grid) order.push_back(k);
        said[k] = set;
    }
    for (std::size_t k = 0; k < own.size(); ++k)
        if (kind == TableKind::Grid || !said[k]) order.push_back(k);
    const int digits = wholeIn(member(props, "digits"), 0, 12);
    std::vector<TableColumn> out;
    out.reserve(own.size());
    for (const std::size_t k : order) {
        TableColumn col = std::move(own[k]);
        static const JsonValue kNothing;
        const JsonValue& set = said[k] ? *said[k] : kNothing;
        col.title = orElse(trimmed(textOf(set, "title")), col.name);
        col.w = wholeIn(member(set, "w"), 20, 2000);
        col.hidden = flagOf(set, "hidden", false);
        const int own_digits = wholeIn(member(set, "digits"), 0, 12);
        col.look.kind = JsonKind::Object;
        if (own_digits >= 0 || digits >= 0) {
            flrt::JsonMember m;
            m.name = "digits";
            m.value.kind = JsonKind::Number;
            m.value.number = own_digits >= 0 ? own_digits : digits;
            col.look.members.push_back(m);
        }
        out.push_back(std::move(col));
    }
    return out;
}

// Les lignes d'une valeur, dans l'ordre où le tableur les montre : les éléments du tableau ; d'un dictionnaire, ses entrées,
// rangées comme le programme les range.
struct TableRows {
    bool dict = false;
    const std::vector<JsonValue>* items = nullptr;
    std::vector<const flrt::JsonMember*> entries;

    void read(const std::string& type, const JsonValue* value)
    {
        const Split s = splitType(type);
        dict = s.base == "dict";
        items = value && value->kind == JsonKind::Array ? &value->items : nullptr;
        entries.clear();
        if (dict) entries = sortedEntries(s.key, value);
    }
    std::size_t size() const { return dict ? entries.size() : items ? items->size() : 0; }
    const JsonValue& line(std::size_t r) const { return dict ? entries[r]->value : (*items)[r]; }
    // Le rang d'une clé, ou -1.
    std::ptrdiff_t rankOf(const std::string& key) const
    {
        for (std::size_t r = 0; r < entries.size(); ++r)
            if (entries[r]->name == key) return static_cast<std::ptrdiff_t>(r);
        return -1;
    }
};

// Ce que vaut la case d'une ligne dans une colonne ; nul : la ligne n'en a pas — une rangée plus courte que les autres. Un
// champ que la ligne ne dit pas a sa valeur de départ. key : de quoi porter une clé, le temps qu'on la lise.
const JsonValue* cellOf(State& st, const TableRows& rows, std::size_t r, const TableColumn& col, JsonValue& key)
{
    if (r >= rows.size()) return nullptr;
    if (col.at == TableColumn::At::Key) {
        key.kind = JsonKind::String;
        key.text = rows.entries[r]->name;
        return &key;
    }
    const JsonValue& line = rows.line(r);
    if (col.at == TableColumn::At::Self) return &line;
    if (col.at == TableColumn::At::Rank) return line.kind == JsonKind::Array && col.rank < line.items.size() ? &line.items[col.rank] : nullptr;
    return fieldValue(st, *col.field, &line);
}

// --- La même valeur, une case ou des lignes changées ---

JsonValue blankOf(const Types& types, const std::string& type) { return jsonOf(defaultWire(types, type)); }

// Une clé telle que le programme l'écrit : une chaîne, un entier en chiffres.
std::string keySaid(const JsonValue& v) { return v.kind == JsonKind::String ? v.text : jsNumber(v.number); }

// Une valeur dont on change des cases à la suite, recopiée une seule fois : une case, un collage, une sélection qu'on vide.
// Une ligne s'y nomme par son rang, celle d'un dictionnaire par sa clé.
struct TableChange {
    const Types& types;
    const std::string type;
    const std::string line;                      // le type d'une ligne
    const bool dict;
    JsonValue v;
    std::map<std::string, std::size_t> keys;     // d'un dictionnaire, où est chaque clé

    TableChange(const Types& t, const std::string& whole, const JsonValue* value) : types(t), type(whole), line(lineTypeOf(whole)), dict(splitType(whole).base == "dict")
    {
        const JsonKind wanted = dict ? JsonKind::Object : JsonKind::Array;
        if (value && value->kind == wanted) v = *value;
        v.kind = wanted;
        for (std::size_t k = 0; k < v.members.size(); ++k) keys[v.members[k].name] = k;
    }

    JsonValue* at(std::ptrdiff_t r) { return r >= 0 && r < static_cast<std::ptrdiff_t>(v.items.size()) ? &v.items[static_cast<std::size_t>(r)] : nullptr; }
    JsonValue* at(const std::string& key)
    {
        const auto found = keys.find(key);
        return found == keys.end() ? nullptr : &v.members[found->second].value;
    }

    // Une ligne neuve ; d'une grille, une rangée de cette largeur.
    JsonValue blank(std::size_t width) const
    {
        if (tableKind(types, type) != TableKind::Grid) return blankOf(types, line);
        JsonValue row;
        row.kind = JsonKind::Array;
        row.items.assign((std::max)(width, std::size_t{1}), blankOf(types, makeType(splitType(line).base, 0)));
        return row;
    }
    JsonValue* add(std::size_t width)
    {
        v.items.push_back(blank(width));
        return &v.items.back();
    }
    JsonValue* add(const std::string& key)
    {
        flrt::JsonMember m;
        m.name = key;
        m.value = blank(1);
        keys[key] = v.members.size();
        v.members.push_back(std::move(m));
        return &v.members.back().value;
    }

    // La case d'une ligne vaut x : une rangée trop courte est complétée jusqu'à elle, un cluster de ses autres champs.
    void put(JsonValue& row, const TableColumn& col, const JsonValue& x) const
    {
        if (col.at == TableColumn::At::Rank) {
            if (row.kind != JsonKind::Array) row = JsonValue();
            row.kind = JsonKind::Array;
            if (row.items.size() <= col.rank) row.items.resize(col.rank + 1, blankOf(types, col.type));
            row.items[col.rank] = x;
        } else if (col.at == TableColumn::At::Field) {
            if (row.kind != JsonKind::Object) row = JsonValue();
            row.kind = JsonKind::Object;
            for (const flrt::JsonMember& m : blankOf(types, line).members)
                if (!member(row, m.name.c_str())) row.members.push_back(m);
            for (flrt::JsonMember& m : row.members)
                if (m.name == col.id) m.value = x;
        } else row = x;
    }

    // Une matrice a toutes ses rangées de la même longueur : les plus courtes se complètent de zéros.
    JsonValue made()
    {
        if (type == "mat") {
            const std::size_t width = longest(&v);
            JsonValue zero;
            zero.kind = JsonKind::Number;
            for (JsonValue& row : v.items) {
                row.kind = JsonKind::Array;
                row.items.resize(width, zero);
            }
        }
        return std::move(v);
    }
};

// Une case qu'un réglage a touchée : sa ligne, par son rang, ou par sa clé dans un dictionnaire ; et le rang de sa colonne.
struct TablePut {
    std::ptrdiff_t r = 0;
    std::string key;
    std::size_t col = 0;
};

// Deux cases valent-elles la même chose ? Aucune des deux n'est nulle ; -0 vaut 0, comme dans la page.
bool sameValue(const JsonValue& a, const JsonValue& b)
{
    if (a.kind != b.kind) return false;
    if (a.kind == JsonKind::Number) return a.number == b.number;
    if (a.kind != JsonKind::Array) return dumped(a) == dumped(b);
    return std::equal(a.items.begin(), a.items.end(), b.items.begin(), b.items.end(), sameValue);
}

// Les cases qu'un réglage a changées, telles qu'on les annonce au programme (« case changée ») : leur ligne, leur colonne, le
// nom de celle-ci, dans l'ordre où elles se lisent. was, now : la valeur d'avant, celle d'après, où les rangs se comptent. put :
// celles que le réglage a touchées ; cols : les colonnes de la valeur d'après. Une case qui vaut ce qu'elle valait n'en est pas
// une ; une case qui n'existait pas, si. Trop nombreuses, elles n'en font qu'une (kEventMany, panel_events.h).
std::vector<Gesture> changedCells(State& st, const std::string& type, const JsonValue* was, const JsonValue& now, const std::vector<TableColumn>& cols, const std::vector<TablePut>& put)
{
    TableRows before;
    TableRows after;
    before.read(type, was);
    after.read(type, &now);
    const auto keysOf = [](const TableRows& rows) {
        std::map<std::string, std::ptrdiff_t> ranks;
        for (std::size_t r = 0; r < rows.entries.size(); ++r) ranks[rows.entries[r]->name] = static_cast<std::ptrdiff_t>(r);
        return ranks;
    };
    const std::map<std::string, std::ptrdiff_t> from = keysOf(before);
    const std::map<std::string, std::ptrdiff_t> to = keysOf(after);
    const auto lineIn = [](const TableRows& rows, const std::map<std::string, std::ptrdiff_t>& ranks, const TablePut& one) {
        const auto found = ranks.find(one.key);
        const std::ptrdiff_t r = !rows.dict ? one.r : found == ranks.end() ? -1 : found->second;
        return r < static_cast<std::ptrdiff_t>(rows.size()) ? r : std::ptrdiff_t{-1};
    };
    std::map<std::pair<std::ptrdiff_t, std::size_t>, const TableColumn*> cells;
    for (const TablePut& one : put) {
        const auto col = std::find_if(cols.begin(), cols.end(), [&](const TableColumn& c) { return c.rank == one.col; });
        const std::ptrdiff_t r = lineIn(after, to, one);
        if (col == cols.end() || r < 0) continue;
        const std::ptrdiff_t r0 = lineIn(before, from, one);
        JsonValue key0;
        JsonValue key1;
        const JsonValue* had = r0 < 0 ? nullptr : cellOf(st, before, static_cast<std::size_t>(r0), *col, key0);
        const JsonValue* has = cellOf(st, after, static_cast<std::size_t>(r), *col, key1);
        if (!has || (had && sameValue(*had, *has))) continue;
        cells[{r, col->rank}] = &*col;
    }
    std::vector<Gesture> out;
    out.reserve(cells.size());
    for (const auto& cell : cells) {
        Gesture one;
        one.kind = kEventCell;
        one.row = static_cast<int>(cell.first.first);
        one.col = static_cast<int>(cell.first.second);
        one.name = cell.second->name;
        out.push_back(std::move(one));
    }
    return out;
}

// Une clé qui ne sert pas encore : l'entier après le plus grand, ou « clé », « clé 2 », « clé 3 »… ; faux : il n'y en a plus.
bool freeKey(const std::string& type, const JsonValue* value, std::string& out)
{
    const std::string of = splitType(type).key;
    std::set<std::string> taken;
    if (value && value->kind == JsonKind::Object)
        for (const flrt::JsonMember& m : value->members) taken.insert(m.name);
    IntKind kind;
    if (intKind(of, kind)) {
        const std::uint64_t most = maskOf(kind.isSigned ? kind.bits - 1 : kind.bits);
        std::uint64_t next = 0;
        for (const std::string& name : taken) {
            JsonValue v;
            v.kind = JsonKind::String;
            v.text = name;
            const Whole n = wholeOf(&v);
            if ((!n.negative || n.magnitude == 0) && n.magnitude >= next) next = n.magnitude >= most ? most : n.magnitude + 1;
        }
        out = std::to_string(next);
        return taken.count(out) == 0;
    }
    for (std::size_t k = 1;; ++k) {
        out = k == 1 ? std::string("clé") : "clé " + std::to_string(k);
        if (taken.count(out) == 0) return true;
    }
}

// La même valeur, les lignes « from » à « to » comprises en moins.
JsonValue withoutLines(const TableRows& rows, const JsonValue& value, std::ptrdiff_t from, std::ptrdiff_t to)
{
    JsonValue next = value;
    if (rows.dict) {
        std::set<std::string> gone;
        for (std::ptrdiff_t r = from; r <= to; ++r) gone.insert(rows.entries[static_cast<std::size_t>(r)]->name);
        next.members.erase(std::remove_if(next.members.begin(), next.members.end(), [&](const flrt::JsonMember& m) { return gone.count(m.name) > 0; }), next.members.end());
    } else next.items.erase(next.items.begin() + from, next.items.begin() + to + 1);
    return next;
}

// Une grille, n colonnes neuves insérées avant la colonne « at » ; sans aucune rangée, elle en a une.
JsonValue withNewColumns(const Types& types, const std::string& type, const JsonValue* value, std::size_t at, std::size_t n)
{
    JsonValue next;
    if (value && value->kind == JsonKind::Array) next = *value;
    next.kind = JsonKind::Array;
    if (next.items.empty()) next.items.resize(1);
    const JsonValue blank = blankOf(types, makeType(splitType(lineTypeOf(type)).base, 0));
    for (JsonValue& row : next.items) {
        if (row.kind != JsonKind::Array) row = JsonValue();
        row.kind = JsonKind::Array;
        if (row.items.size() < at) row.items.resize(at, blank);
        row.items.insert(row.items.begin() + static_cast<std::ptrdiff_t>(at), n, blank);
    }
    return next;
}

// Une grille sans ses colonnes « from » à « to » comprises.
JsonValue withoutColumns(const JsonValue& value, std::size_t from, std::size_t to)
{
    JsonValue next = value;
    for (JsonValue& row : next.items) {
        const std::size_t end = (std::min)(row.items.size(), to + 1);
        if (from < end) row.items.erase(row.items.begin() + static_cast<std::ptrdiff_t>(from), row.items.begin() + static_cast<std::ptrdiff_t>(end));
    }
    return next;
}

// --- Copier, coller : du texte, comme les tableurs l'échangent ---

// Le texte des cases tel qu'Excel ou LibreOffice le mettent au presse-papiers : une tabulation entre deux cases, une fin de
// ligne entre deux rangées. Une case qui en contient, ou qui commence par un guillemet, est entre guillemets, les siens
// doublés.
std::string cellsText(const std::vector<std::vector<std::string>>& rows)
{
    std::string out;
    for (std::size_t r = 0; r < rows.size(); ++r) {
        if (r) out += "\r\n";
        for (std::size_t c = 0; c < rows[r].size(); ++c) {
            const std::string& cell = rows[r][c];
            if (c) out += '\t';
            if (cell.find_first_of("\t\r\n") != std::string::npos || (!cell.empty() && cell[0] == '"')) out += '"' + replaced(cell, '"', "\"\"") + '"';
            else out += cell;
        }
    }
    return out;
}

// Les cases d'un tel texte. Un guillemet qui ne se referme pas est un caractère comme un autre ; la dernière fin de ligne ne
// fait pas une rangée de plus.
std::vector<std::vector<std::string>> parseCells(const std::string& text)
{
    std::string src;
    for (std::size_t k = 0; k < text.size(); ++k) {
        if (text[k] != '\r') src += text[k];
        else if (k + 1 >= text.size() || text[k + 1] != '\n') src += '\n';
    }
    std::vector<std::vector<std::string>> rows(1);
    std::size_t k = 0;
    const auto ends = [&](std::size_t at) { return at >= src.size() || src[at] == '\t' || src[at] == '\n'; };
    const auto cell = [&]() {
        if (k < src.size() && src[k] == '"') {
            std::string said;
            for (std::size_t j = k + 1; j < src.size(); ++j) {
                if (src[j] != '"') said += src[j];
                else if (j + 1 < src.size() && src[j + 1] == '"') said += src[j++];
                else {
                    k = j + 1;
                    while (!ends(k)) said += src[k++];
                    return said;
                }
            }
        }
        const std::size_t from = k;
        while (!ends(k)) ++k;
        return src.substr(from, k - from);
    };
    for (;;) {
        rows.back().push_back(cell());
        if (k >= src.size()) break;
        if (src[k++] == '\n') {
            if (k >= src.size()) break;
            rows.emplace_back();
        }
    }
    return rows;
}

// Une case à copier : sa valeur entière, et non ce que la fiche en montre — un flottant garde toutes ses décimales. comma :
// la virgule décimale de l'ordinateur, celle que le tableur d'à côté attend.
std::string copyOf(const Types& types, const std::string& type, const JsonValue* x, bool comma)
{
    if (!x) return std::string();
    if (isFloatBase(type)) {
        const std::string n = jsNumber(numberOr(x, std::nan("")));
        return comma ? replaced(n, '.', ",") : n;
    }
    if (type == "string") return x->kind == JsonKind::String ? x->text : std::string();
    return isEditable(types, type) ? valueText(types, type, x, std::string()) : lineText(types, type, x, nullptr, std::string());
}

// Un texte sans ses blancs, ceux d'Unicode compris : un nombre peut avoir des espaces entre ses milliers, comme un tableur
// les montre.
std::string withoutBlanks(const std::string& text)
{
    std::string out;
    for (std::size_t k = 0; k < text.size();) {
        const std::size_t n = charBytes(text, k);
        const std::string one = text.substr(k, n);
        k += n;
        static const char* const kBlanks[] = {" ", "\t", "\n", "\v", "\f", "\r", "\xC2\xA0", "\xE1\x9A\x80", "\xE2\x80\xA8", "\xE2\x80\xA9", "\xE2\x80\xAF", "\xE2\x81\x9F", "\xE3\x80\x80", "\xEF\xBB\xBF"};
        const bool spacing = one.size() == 3 && one.compare(0, 2, "\xE2\x80") == 0 && static_cast<unsigned char>(one[2]) <= 0x8A;   // U+2000 à U+200A
        if (!spacing && std::none_of(std::begin(kBlanks), std::end(kBlanks), [&](const char* blank) { return one == blank; })) out += one;
    }
    return out;
}

// Ce qu'un texte saisi ou collé vaut dans une case ; faux : il ne convient pas à son type.
bool readCell(const Types& types, const std::string& type, const std::string& text, JsonValue& out)
{
    std::string wire;
    if (!parseValue(types, type, isRealBase(type) ? withoutBlanks(text) : text, wire)) return false;
    out = jsonOf(wire);
    return true;
}

// Colle des cases (parseCells) dans une valeur, à partir de la ligne r et de la colonne c de celles qu'on voit (cols). grow :
// on peut lui ajouter des lignes — et, à une grille, des colonnes.
struct Pasted {
    bool changed = false;
    JsonValue value;
    std::size_t rows = 0;        // ce que le collage a couvert
    std::size_t cols = 0;
    std::size_t wrong = 0;       // les cases qui n'ont pas pris ce qu'on y collait : elles gardent leur valeur
    std::size_t more = 0;        // des lignes qui n'ont pas trouvé de place
    std::vector<TablePut> put;   // les cases qui ont pris ce qu'on y collait, pour changedCells
};
Pasted pasteCells(const Types& types, const std::string& type, const JsonValue* value, std::size_t r, std::size_t c, const std::vector<std::vector<std::string>>& cells,
                  std::vector<TableColumn> shown, bool grow, const JsonValue& props)
{
    Pasted out;
    const TableKind kind = tableKind(types, type);
    std::size_t wide = 0;
    for (const auto& row : cells) wide = (std::max)(wide, row.size());
    JsonValue wider;
    if (kind == TableKind::Grid && grow && c + wide > shown.size()) {
        const std::size_t had = gridWidth(value, props);
        wider = withNewColumns(types, type, value, had, c + wide - shown.size());
        value = &wider;
        out.changed = true;
        const std::vector<TableColumn> all = columnsOf(types, type, value, props);
        shown.insert(shown.end(), all.begin() + static_cast<std::ptrdiff_t>((std::min)(had, all.size())), all.end());
    }
    TableRows rows;
    rows.read(type, value);
    std::ptrdiff_t keyAt = -1;   // parmi ce qu'on colle, la colonne des clés
    for (std::size_t j = 0; j < wide && c + j < shown.size() && keyAt < 0; ++j)
        if (shown[c + j].at == TableColumn::At::Key) keyAt = static_cast<std::ptrdiff_t>(j);
    const std::size_t width = kind == TableKind::Grid ? gridWidth(value, props) : 1;
    TableChange next(types, type, value);
    for (std::size_t k = 0; k < cells.size(); ++k) {
        const std::vector<std::string>& row = cells[k];
        std::string key;
        JsonValue* line = nullptr;
        if (rows.dict) {
            const bool known = keyAt < 0 && r + k < rows.size();
            if (known) key = rows.entries[r + k]->name;
            if (keyAt >= 0) {
                // Un dictionnaire où l'on colle des clés : une clé qu'il a déjà reçoit les valeurs de sa ligne, une autre s'y ajoute.
                JsonValue said;
                if (!readCell(types, splitType(type).key, static_cast<std::size_t>(keyAt) < row.size() ? row[static_cast<std::size_t>(keyAt)] : std::string(), said)) {
                    ++out.wrong;
                    continue;
                }
                key = keySaid(said);
            }
            if (known || keyAt >= 0) line = next.at(key);
        } else line = next.at(static_cast<std::ptrdiff_t>(r + k));
        if (!line) {
            if (!grow || (rows.dict && keyAt < 0)) {
                ++out.more;
                continue;
            }
            line = rows.dict ? next.add(key) : next.add(width);
            out.changed = true;
        }
        ++out.rows;
        const auto touched = [&](const TableColumn& col) { out.put.push_back({static_cast<std::ptrdiff_t>(r + k), key, col.rank}); };
        if (keyAt >= 0) touched(shown[c + static_cast<std::size_t>(keyAt)]);
        for (std::size_t j = 0; j < row.size() && c + j < shown.size(); ++j) {
            const TableColumn& col = shown[c + j];
            out.cols = (std::max)(out.cols, j + 1);
            if (static_cast<std::ptrdiff_t>(j) == keyAt) continue;
            if (!isEditable(types, col.type)) {
                if (!row[j].empty()) ++out.wrong;
                continue;
            }
            JsonValue x;
            if (readCell(types, col.type, row[j], x)) {
                next.put(*line, col, x);
                touched(col);
                out.changed = true;
            } else ++out.wrong;
        }
    }
    if (out.changed) out.value = next.made();
    return out;
}

// La virgule décimale de l'ordinateur : ce qu'un tableur ouvert à côté attend d'un nombre copié. FILAIRE_BUREAU_VIRGULE, pour
// les essais : « 1 » ou « 0 ».
bool commaHere()
{
    if (const char* said = std::getenv("FILAIRE_BUREAU_VIRGULE"); said && *said) return *said == '1';
#if defined(_WIN32)
    wchar_t mark[8] = {};
    return GetLocaleInfoW(LOCALE_USER_DEFAULT, LOCALE_SDECIMAL, mark, 8) > 0 && mark[0] == L',';
#else
    try {
        return std::use_facet<std::numpunct<char>>(std::locale("")).decimal_point() == ',';
    } catch (const std::exception&) {
        return false;   // la langue du poste n'est pas installée
    }
#endif
}

// --- Où se posent ses colonnes et ses lignes ---

// La hauteur d'une ligne, en pixels du modèle, l'en-tête comprise : celle de ses lettres (« size »), et de quoi les entourer.
float tableRow(const JsonValue& props)
{
    double size = 0;
    if (!saidNumber(member(props, "size"), size) || !(size >= 6 && size <= 400)) size = 12.5;
    return static_cast<float>((std::max)(24.0, jsRound(size * 1.35) + 7));
}

// La largeur d'office d'une colonne : de quoi lire une valeur de son type, et son titre — le nombre de ses caractères, comme
// une page les compte (deux pour un caractère hors du premier plan d'Unicode).
double columnWidth(const Types& types, const TableColumn& col)
{
    const Split s = splitType(col.type);
    const double need = s.rank > 0 || s.base == "dict" || isClusterBase(types, s.base) ? 130 : s.base == "bool" ? 52 : isIntBase(s.base) ? 64 : isFloatBase(s.base) ? 78 : s.base == "string" ? 100 : 90;
    std::size_t letters = 0;
    for (std::size_t k = 0; k < col.title.size(); k += charBytes(col.title, k)) letters += charBytes(col.title, k) == 4 ? 2 : 1;
    return (std::max)(need, (std::min)(220.0, jsRound(static_cast<double>(letters) * 7.4) + 18));
}

// La place de chaque colonne, en pixels entiers du modèle. room : la largeur à remplir — ce qui en reste se partage entre
// les colonnes dont rien ne règle la largeur ; widths : celles qu'on a tirées à la souris (identifiant, pixels), qui passent
// avant celles de la fiche.
struct TablePlace {
    double x = 0;
    double w = 0;
};
std::vector<TablePlace> layoutOf(const Types& types, const std::vector<TableColumn>& cols, double room, const std::map<std::string, double>& widths, double& width)
{
    std::vector<TablePlace> at(cols.size());
    std::vector<bool> set(cols.size(), false);
    double sum = 0;
    double left = 0;
    for (std::size_t k = 0; k < cols.size(); ++k) {
        const auto drawn = widths.find(cols[k].id);
        set[k] = drawn != widths.end() || cols[k].w >= 0;
        at[k].w = drawn != widths.end() ? drawn->second : cols[k].w >= 0 ? cols[k].w : columnWidth(types, cols[k]);
        sum += at[k].w;
        if (!set[k]) left += at[k].w;
    }
    double spare = (std::max)(0.0, std::floor(room) - sum);
    width = 0;
    for (std::size_t k = 0; k < cols.size(); ++k) {
        if (!set[k] && left > 0) {
            const double w = at[k].w;
            const double more = jsRound(spare * w / left);   // la dernière prend ce que les arrondis ont laissé
            spare -= more;
            left -= w;
            at[k].w += more;
        }
        at[k].x = width;
        width += at[k].w;
    }
    return at;
}

// --- Ce qu'on en voit, ce qu'on y fait ---

// Un rectangle de la fenêtre dans une boîte aux coins arrondis (a, b ; radius, en pixels de la fenêtre) : ce qui en dépasse
// ne se dessine pas.
void fillInside(ImDrawList* dl, ImVec2 a, ImVec2 b, float radius, ImVec2 p, ImVec2 q, ImU32 color)
{
    p = {(std::max)(p.x, a.x), (std::max)(p.y, a.y)};
    q = {(std::min)(q.x, b.x), (std::min)(q.y, b.y)};
    if (!(q.x > p.x && q.y > p.y) || !(color >> 24)) return;
    const bool aside = q.x <= b.x - radius && p.x >= a.x + radius;
    const bool between = p.y >= a.y + radius && q.y <= b.y - radius;
    if (radius < 0.5f || aside || between) {
        dl->AddRectFilled(p, q, color);
        return;
    }
    // Il touche un coin : tranche par tranche, ce que l'arrondi laisse de chacune.
    const auto indent = [&](float y) {
        const float d = (std::max)((std::max)(a.y + radius - y, y - (b.y - radius)), 0.0f);
        return radius - std::sqrt((std::max)(0.0f, radius * radius - d * d));
    };
    const float mid0 = (std::max)(p.y, (std::min)(q.y, a.y + std::ceil(radius)));
    const float mid1 = (std::max)(mid0, (std::min)(q.y, b.y - std::ceil(radius)));
    const auto slices = [&](float from, float to) {
        for (float y = from; y < to; y += 1) {
            const float in = indent(y + 0.5f);
            dl->AddRectFilled({(std::max)(p.x, a.x + in), y}, {(std::min)(q.x, b.x - in), (std::min)(to, y + 1)}, color);
        }
    };
    slices(p.y, mid0);
    if (mid1 > mid0) dl->AddRectFilled({p.x, mid0}, {q.x, mid1}, color);
    slices(mid1, q.y);
}

// L'intérieur d'une boîte [x, y, w, h] du modèle, son trait de bw pixels déduit : ses coins, en pixels de la fenêtre, et ce
// qui reste de l'arrondi qu'on lui règle.
struct Inside {
    ImVec2 a, b;
    float radius;
};

Inside insideOf(const Ctx& g, float x, float y, float w, float h, float bw)
{
    const float inset = bw > 0 ? g.T(bw) : 0.0f;
    const ImVec2 a{g.X(x), g.Y(y)};
    const ImVec2 b{g.X(x + w), g.Y(y + h)};
    const float least = (std::min)(b.x - a.x, b.y - a.y) / 2;
    return {{a.x + inset, a.y + inset}, {b.x - inset, b.y - inset}, (std::max)(0.0f, (std::min)(roundOf(g) * g.k, least) - inset)};
}

// Ce qu'une case attendait, quand elle ne prend pas ce qu'on y a saisi (table.js, refusal ; types.js, valueHint).
std::string cellHint(const Types& types, const std::string& type)
{
    const Split s = splitType(type);
    const bool named = isEnumBase(types, s.base);
    if (type == "mat") return "Une rangée par ligne, toutes de même longueur ; dans une rangée, des valeurs séparées par un espace ou un point-virgule.";
    if (s.base == "dict")
        return "Une entrée par ligne : la clé, « = », puis la valeur (U_alim = 5). Une clé, une chaîne, qui contient « = » ou des espaces au bord s'écrit entre guillemets ; de même une valeur chaîne.";
    if (s.rank > 1 && named) return "Une rangée par ligne ; dans une rangée, les noms des valeurs, séparés par un point-virgule.";
    if (s.rank > 1) return "Une rangée par ligne ; dans une rangée, des valeurs séparées par un espace ou un point-virgule.";
    if (s.rank == 1) {
        if (named) return "Les noms des valeurs, séparés par un point-virgule.";
        if (s.base == "string") return "Une chaîne par ligne.";
        if (s.base == "bool") return "V ou F, séparés par un espace ou un point-virgule.";
        if (s.base == "c64") return "Valeurs séparées par un espace ou un point-virgule, sans espace dans un complexe : 1+2i; -0,5i.";
        return "Valeurs séparées par un espace ou un point-virgule.";
    }
    if (s.base == "bool") return "Vrai ou faux.";
    return named ? "Une des valeurs de l'énumération." : "Un nombre.";
}

// Le tableur, le temps d'une image : ses colonnes, ses lignes, leur place, et ce que la souris et le clavier y font. Ce qui
// dure d'une image à l'autre est dans TableView. Les fonctions qui suivent portent les noms qu'elles ont dans table.js.
//
// Une seule chose y prend le clavier, la grille entière : la touche Tab la passe d'un pas, les flèches y mènent d'une case à
// l'autre. Une saisie se pose sur sa case et s'enlève quand on la valide ou qu'on l'abandonne ; ce que le programme écrit
// pendant ce temps se montre autour, et la saisie vaut pour la valeur du moment où on la valide.
struct TableFrame {
    // Ce que le pointeur désigne.
    enum class On { None, Cell, Check, Rank, Title, Edge, Corner, LineCross, ColumnCross, AddLine, AddColumn };
    struct Hit {
        On on = On::None;
        std::ptrdiff_t r = -1;
        std::ptrdiff_t c = -1;
    };

    const Ctx& g;
    State& st;
    const Spec& s;
    const Sink& sink;
    const Types& types;
    const JsonValue& props;
    TableView& t;
    Part& p;
    const JsonValue* value;
    JsonValue own;                          // la valeur que la fenêtre vient de régler
    const TableKind kind;
    const bool live;                        // quelque chose l'atteint : ni grisé, ni caché, ni lié à rien, et le diagramme tourne
    const bool grows;                       // des lignes s'ajoutent et se retirent
    const bool numbered;                    // le rang des lignes devant ; un dictionnaire a ses clés
    const bool titled;
    const float rowH;                       // en pixels du modèle
    const std::string key;                  // la clé de sa saisie, pour le clavier et les essais
    std::vector<TableColumn> cols;          // les colonnes qu'on voit
    TableRows rows;
    std::vector<TablePlace> places;
    double wide = 0;                        // la largeur de toutes les colonnes, en pixels du modèle
    // L'intérieur, en pixels de la fenêtre : ses coins, ce qu'en laissent ses barres de défilement, et la hauteur ou la largeur
    // de ce qui y reste en vue quand il défile.
    ImVec2 a{0, 0};
    ImVec2 b{0, 0};
    float cw = 0;
    float ch = 0;
    float headPx = 0;
    float numPx = 0;
    float delPx = 0;
    float footPx = 0;
    float notePx = 0;
    double tall = 0;                        // la hauteur de tout
    bool barX = false;
    bool barY = false;
    float radius = 0;
    bool scrolled = false;                  // t.sx, t.sy ont changé pendant cette image
    std::vector<std::string> noted;         // la note, ligne par ligne
    Face letters;                           // les polices d'une case, d'un titre, d'un bouton
    Face titles;
    Face buttons;
    float css = 12.5f;

    TableFrame(const Ctx& g_, State& st_, const Spec& s_, const JsonValue* value_, const Sink& sink_)
        : g(g_), st(st_), s(s_), sink(sink_), types(st_.vue.types), props(*s_.props), t(st_.tables[s_.key]), p(st_.parts[s_.key]), value(value_), kind(tableKind(types, s_.type)),
          live(!g_.inert && !g_.leaving), grows(s_.control && flagOf(props, "addRows", true)), numbered(kind != TableKind::Dict && flagOf(props, "rowNums", true)),
          titled(flagOf(props, "head", true)), rowH(tableRow(props)), key(s_.key + "/saisie"), letters(lettered(g_, g_.mono)),
          titles(g_.look.italic ? faceOf(g_.bold.family, 600, true) : g_.bold), buttons(lettered(g_, g_.regular)), css(sizedOr(g_, 12.5f))
    {
    }

    std::ptrdiff_t lineCount() const { return static_cast<std::ptrdiff_t>(rows.size()); }
    std::ptrdiff_t colCount() const { return static_cast<std::ptrdiff_t>(cols.size()); }
    const TableColumn& colAt(std::ptrdiff_t c) const { return cols[static_cast<std::size_t>(c)]; }

    // --- Où tout se pose ---

    float px(double model) const { return static_cast<float>(std::floor(model * g.k + 0.5)); }
    double rowTop(std::ptrdiff_t r) const { return std::floor(static_cast<double>(r) * rowH * g.k + 0.5); }
    float colLeft(std::ptrdiff_t c) const { return px(places[static_cast<std::size_t>(c)].x); }
    float colRight(std::ptrdiff_t c) const { return px(places[static_cast<std::size_t>(c)].x + places[static_cast<std::size_t>(c)].w); }

    // Ce qu'il montre, d'après sa valeur. Ce qu'on avait choisi reste sur ce qui existe encore.
    void refresh()
    {
        rows.read(s.type, value);
        cols = columnsOf(types, s.type, value, props);
        cols.erase(std::remove_if(cols.begin(), cols.end(), [](const TableColumn& c) { return c.hidden; }), cols.end());
        t.r = (std::min)(t.r, lineCount() - 1);
        t.r2 = (std::min)(t.r2, lineCount() - 1);
        t.c = (std::max)(std::ptrdiff_t{0}, (std::min)(t.c, colCount() - 1));
        t.c2 = (std::max)(std::ptrdiff_t{0}, (std::min)(t.c2, colCount() - 1));
    }

    const char* emptyNote() const
    {
        if (!cols.empty()) return rows.size() > 0 ? "" : kind == TableKind::Dict ? "dictionnaire vide" : "tableau vide";
        return kind == TableKind::Grid ? "tableau vide" : "Aucune colonne à montrer.";
    }

    // Les places de tout, et ses barres de défilement : comme dans une page, celle qui paraît retire sa largeur au reste, et
    // peut en appeler une autre.
    void measure()
    {
        const float bar = std::floor(11 * g.k);
        const std::size_t digits = std::to_string((std::max)(std::ptrdiff_t{0}, lineCount() - 1)).size();
        const double numW = numbered ? (std::max)(32.0, static_cast<double>(digits) * 8 + 14) : 0;
        const double delW = grows ? 24 : 0;
        headPx = titled ? px(rowH) : 0;
        numPx = px(numW);
        delPx = px(delW);
        footPx = grows || *emptyNote() ? px(rowH) : 0;
        barX = barY = false;
        for (int pass = 0; pass < 3; ++pass) {
            cw = (std::max)(1.0f, b.x - a.x - (barY ? bar : 0));
            ch = (std::max)(1.0f, b.y - a.y - (barX ? bar : 0));
            places = layoutOf(types, cols, std::floor(cw / g.k + 0.001) - numW - delW, t.widths, wide);
            noted.clear();
            if (!t.note.empty()) noted = wrapped(g, g.regular, 12, t.note, (std::max)(20.0f, cw / g.k - 16));
            notePx = noted.empty() ? 0 : px(6 + normalLine(g.regular, 12) * static_cast<float>(noted.size()));
            tall = headPx + rowTop(lineCount()) + footPx + notePx;
            const bool needX = barX || width() > cw;
            const bool needY = barY || tall > ch;
            if (needX == barX && needY == barY) break;
            barX = needX;
            barY = needY;
        }
        t.sx = (std::max)(0.0f, (std::min)(t.sx, width() - cw));
        t.sy = (std::max)(0.0f, (std::min)(t.sy, static_cast<float>(tall) - ch));
    }
    float width() const { return numPx + px(wide) + delPx; }

    void scrollTo(float sx, float sy)
    {
        sx = std::floor((std::max)(0.0f, (std::min)(sx, width() - cw)) + 0.5f);
        sy = std::floor((std::max)(0.0f, (std::min)(sy, static_cast<float>(tall) - ch)) + 0.5f);
        if (sx == t.sx && sy == t.sy) return;
        t.sx = sx;
        t.sy = sy;
        scrolled = true;
        st.frames = 3;
    }

    // Fait défiler jusqu'à ce qu'on voie une case.
    void reveal(std::ptrdiff_t r, std::ptrdiff_t c)
    {
        if (c < 0 || c >= colCount()) return;
        float sx = t.sx;
        float sy = t.sy;
        if (r >= 0 && r < lineCount()) {
            const float top = static_cast<float>(rowTop(r));
            const float bottom = static_cast<float>(rowTop(r + 1));
            if (top < sy) sy = top;
            else if (bottom > sy + ch - headPx) sy = bottom - (ch - headPx);
        }
        const float room = cw - numPx - delPx;
        if (colLeft(c) < sx) sx = colLeft(c);
        else if (colRight(c) > sx + room) sx = (std::min)(colLeft(c), colRight(c) - room);
        scrollTo(sx, sy);
    }

    // --- Choisir ---

    // Retient où l'utilisateur est allé. Ce n'est plus la même case, la même ligne, la même colonne : le programme l'apprend
    // (« case choisie »), une fois par geste, à la fin de l'image (tellPick).
    void keep() { t.kept = {t.whole, t.whole == 2 ? -1 : t.r, t.whole == 1 ? -1 : t.c}; }
    void tellPick()
    {
        if (t.kept == t.known) return;
        t.known = t.kept;
        Gesture one;
        one.kind = kEventPick;
        one.row = static_cast<int>(t.kept[1]);
        if (t.kept[2] >= 0 && t.kept[2] < colCount()) {
            one.col = static_cast<int>(colAt(t.kept[2]).rank);
            one.name = colAt(t.kept[2]).name;
        }
        noteDoing(st, s, {one});
    }

    struct Range {
        std::ptrdiff_t r1, r2, c1, c2;
    };
    Range range() const
    {
        Range at{(std::min)(t.r, t.r2), (std::max)(t.r, t.r2), (std::min)(t.c, t.c2), (std::max)(t.c, t.c2)};
        if (t.whole == 1) {
            at.c1 = 0;
            at.c2 = colCount() - 1;
        } else if (t.whole == 2) {
            at.r1 = 0;
            at.r2 = lineCount() - 1;
        }
        return at;
    }

    // Choisit une case ; extend : tout ce qui est entre celle qu'on avait et elle. whole : des lignes, des colonnes entières.
    void pick(std::ptrdiff_t r, std::ptrdiff_t c, bool extend = false, int whole = 0)
    {
        if (rows.size() == 0 && whole != 2) return;
        const std::ptrdiff_t row = (std::max)(std::ptrdiff_t{0}, (std::min)(r, lineCount() - 1));
        const std::ptrdiff_t column = (std::max)(std::ptrdiff_t{0}, (std::min)(c, colCount() - 1));
        if (!extend || t.r < 0 || t.whole != whole) {
            t.r = row;
            t.c = column;
            t.whole = whole;
        }
        t.r2 = row;
        t.c2 = column;
        keep();
        reveal(row, column);
        st.frames = 3;
    }

    // … la case où mène une flèche : à côté de celle qu'on a, ou de l'autre coin de ce qu'on étend.
    void step(std::ptrdiff_t dr, std::ptrdiff_t dc, bool extend) { pick((extend ? t.r2 : t.r) + dr, (extend ? t.c2 : t.c) + dc, extend); }

    void selectAll()
    {
        if (rows.size() == 0) return;
        t.r = t.c = 0;
        t.r2 = lineCount() - 1;
        t.c2 = (std::max)(std::ptrdiff_t{0}, colCount() - 1);
        t.whole = 0;
        keep();
        st.frames = 3;
    }

    // --- Régler ---

    // La fiche ne garde rien d'une valeur : c'est la valeur entière qui part, une case ou une ligne changées. put : les cases
    // qu'on y a mises, s'il y en a (changedCells) ; le programme apprend ensuite lesquelles ont changé.
    void say(JsonValue next, const std::vector<TablePut>& put = {})
    {
        std::vector<Gesture> told;
        if (!put.empty() && heard(st, s, kEventCell)) told = changedCells(st, s.type, value, next, columnsOf(types, s.type, &next, props), put);
        own = std::move(next);
        value = &own;
        refresh();
        measure();
        sayTo(st, p, sink, dumped(own));
        noteDoing(st, s, std::move(told));
    }
    // Une case, telle que changedCells la nomme.
    TablePut putAt(std::ptrdiff_t r, const TableColumn& c) const { return {r, rows.dict ? rows.entries[static_cast<std::size_t>(r)]->name : std::string(), c.rank}; }

    // Où est, à présent, la ligne de la saisie : son rang, ou celui de sa clé. -1 : elle n'est plus là.
    std::ptrdiff_t rankNow() const { return kind == TableKind::Dict ? rows.rankOf(t.ekey) : t.er < lineCount() ? t.er : -1; }
    std::ptrdiff_t columnNow() const
    {
        for (std::ptrdiff_t c = 0; c < colCount(); ++c)
            if (colAt(c).id == t.ecol) return c;
        return -1;
    }

    void stop()
    {
        if (!t.list) dropActive();
        t.editing = t.fresh = t.newline = false;
        t.refusal.clear();
        if (st.entry == key) st.entry.clear();
        if (st.focus == key) st.focus.clear();
        st.frames = 3;
    }

    // La valeur, une case changée. Faux : elle ne peut pas le valoir — une clé de dictionnaire qui sert déjà.
    bool withCell(std::ptrdiff_t r, const TableColumn& c, const JsonValue& x, JsonValue& next) const
    {
        TableChange change(types, s.type, value);
        if (c.at == TableColumn::At::Key) {
            const std::string& was = rows.entries[static_cast<std::size_t>(r)]->name;
            const std::string name = keySaid(x);
            if (name != was && change.at(name)) return false;
            change.v.members[change.keys[was]].name = name;
        } else {
            JsonValue* line = rows.dict ? change.at(rows.entries[static_cast<std::size_t>(r)]->name) : change.at(r);
            if (!line) return false;
            change.put(*line, c, x);
        }
        next = change.made();
        return true;
    }

    // Une valeur avec une ligne de plus, à ce rang ; d'un dictionnaire, avec une clé de plus. Rend le rang de cette ligne ; -1 :
    // ce tableur garde ses lignes.
    std::ptrdiff_t grown(const JsonValue* from, std::ptrdiff_t at, JsonValue& next) const
    {
        std::string name;
        if (!grows || (kind == TableKind::Dict && !freeKey(s.type, from, name))) return -1;
        TableChange change(types, s.type, from);
        if (kind == TableKind::Dict) {
            change.add(name);
            next = change.made();
            TableRows made;
            made.read(s.type, &next);
            return made.rankOf(name);
        }
        const std::ptrdiff_t last = static_cast<std::ptrdiff_t>(change.v.items.size());
        const std::ptrdiff_t r = (std::max)(std::ptrdiff_t{0}, (std::min)(at, last));
        change.v.items.insert(change.v.items.begin() + r, change.blank(gridWidth(from, props)));
        next = change.made();
        return r;
    }

    // Prend ce qu'on a saisi. Faux : cela ne convient pas, et la saisie reste, marquée, avec de quoi la corriger. more : le même
    // geste ajoute une ligne au bout ; son rang y est rendu, ou -1. Le programme ne reçoit alors qu'une valeur.
    bool commit(std::ptrdiff_t* more = nullptr)
    {
        const std::ptrdiff_t r = rankNow();
        const std::ptrdiff_t c = columnNow();
        JsonValue next;
        std::vector<TablePut> put;
        bool changed = false;
        if (r >= 0 && c >= 0 && (t.list || t.text != t.before)) {
            JsonValue x;
            bool ok = true;
            if (t.list) {
                const std::vector<TypeValue>& values = typeNamed(types, colAt(c).type)->values;
                x = numberValue(values[static_cast<std::size_t>(t.row)].value);
                JsonValue unused;
                const JsonValue* was = cellOf(st, rows, static_cast<std::size_t>(r), colAt(c), unused);
                changed = !was || numberOr(was, std::nan("")) != x.number;
            } else {
                ok = readCell(types, colAt(c).type, t.text, x);
                changed = ok;
            }
            const bool taken = ok && changed && !withCell(r, colAt(c), x, next);
            if (!ok || taken) {
                t.refusal = taken ? std::string("Cette clé sert déjà.") : cellHint(types, colAt(c).type);
                st.frames = 3;
                return false;
            }
            if (changed) put.push_back(putAt(r, colAt(c)));
            if (changed && colAt(c).at == TableColumn::At::Key) {
                TableRows made;
                made.read(s.type, &next);
                put.back().key = keySaid(x);
                t.r = t.r2 = made.rankOf(keySaid(x));
                keep();
            }
        }
        stop();
        if (more) {
            JsonValue longer;
            *more = grown(changed ? &next : value, lineCount(), longer);
            if (*more >= 0) {
                next = std::move(longer);
                changed = true;
            }
        }
        if (changed) say(std::move(next), put);
        return true;
    }

    // Le clavier revient à la grille ; shown : c'est lui qui l'y a ramené, et son cerne se dessine.
    void focusGrid(bool shown)
    {
        st.focus = s.key;
        st.focusVisible = shown;
        st.focusAsk.clear();
        st.focusAsked.clear();
        st.frames = 3;
    }

    // Ouvre une saisie sur une case. quick : on a commencé à taper, et ce qu'on tape remplace ce qu'elle vaut — les flèches
    // valident alors, au lieu de se déplacer dans le texte. Un booléen change aussitôt.
    bool open(std::ptrdiff_t r, std::ptrdiff_t c, bool quick = false)
    {
        if (!live || !s.control || t.editing || c < 0 || c >= colCount() || r < 0 || r >= lineCount() || !isEditable(types, colAt(c).type)) return false;
        const TableColumn& column = colAt(c);
        JsonValue unused;
        const JsonValue* x = cellOf(st, rows, static_cast<std::size_t>(r), column, unused);
        if (column.type == "bool") {
            JsonValue turned;
            turned.kind = JsonKind::Bool;
            turned.boolean = !(x && truthy(x));
            JsonValue next;
            if (withCell(r, column, turned, next)) say(std::move(next), {putAt(r, column)});
            return true;
        }
        const TypeDef* named = isScalarEnum(types, column.type) ? typeNamed(types, column.type) : nullptr;
        if (named && named->values.empty()) return false;
        reveal(r, c);
        t.editing = t.fresh = true;
        t.er = r;
        t.ekey = rows.dict ? rows.entries[static_cast<std::size_t>(r)]->name : std::string();
        t.ecol = column.id;
        t.quick = quick;
        t.refusal.clear();
        t.list = named != nullptr;
        t.row = 0;
        if (named) {
            const double now = numberOr(x, std::nan(""));
            for (std::size_t k = 0; k < named->values.size(); ++k)
                if (named->values[k].value == now) t.row = static_cast<int>(k);
        } else {
            t.before = !x ? std::string() : column.type == "string" ? (x->kind == JsonKind::String ? x->text : std::string()) : valueText(types, column.type, x, std::string());
            t.text = quick ? std::string() : t.before;
        }
        dropActive();
        focusGrid(true);
        st.focus = st.entry = key;
        return true;
    }

    // Les cases choisies reviennent à la valeur de départ de leur type ; une clé, une case qui ne se règle pas restent.
    void clear()
    {
        const Range at = range();
        if (!live || !s.control || at.r1 < 0) return;
        TableChange change(types, s.type, value);
        std::vector<TablePut> put;
        for (std::ptrdiff_t r = at.r1; r <= at.r2; ++r) {
            JsonValue* line = rows.dict ? change.at(rows.entries[static_cast<std::size_t>(r)]->name) : change.at(r);
            for (std::ptrdiff_t c = at.c1; line && c <= at.c2; ++c) {
                JsonValue unused;
                if (colAt(c).at == TableColumn::At::Key || !isEditable(types, colAt(c).type) || !cellOf(st, rows, static_cast<std::size_t>(r), colAt(c), unused)) continue;
                change.put(*line, colAt(c), blankOf(types, colAt(c).type));
                put.push_back(putAt(r, colAt(c)));
            }
        }
        if (!put.empty()) say(change.made(), put);
    }

    // Le repère va sur la ligne qu'on vient d'ajouter ; d'un dictionnaire, on saisit aussitôt le nom de la clé.
    void land(std::ptrdiff_t r, std::ptrdiff_t c)
    {
        std::ptrdiff_t at = -1;
        for (std::ptrdiff_t k = 0; k < colCount() && at < 0; ++k)
            if (colAt(k).at == TableColumn::At::Key) at = k;
        pick(r, at >= 0 ? at : c);
        if (at >= 0) open(t.r, t.c);
    }

    void addLine(std::ptrdiff_t at, std::ptrdiff_t c)
    {
        JsonValue next;
        const std::ptrdiff_t r = live ? grown(value, at, next) : -1;
        if (r < 0) return;
        say(std::move(next));
        land(r, c);
    }

    void dropLines(std::ptrdiff_t from, std::ptrdiff_t to)
    {
        if (!live || !grows || from < 0 || to >= lineCount() || from > to) return;
        say(withoutLines(rows, *value, from, to));
        pick((std::min)(from, lineCount() - 1), t.c);
    }

    void dropColumns(std::ptrdiff_t from, std::ptrdiff_t to)
    {
        if (!live || !grows || kind != TableKind::Grid || from < 0 || to >= colCount() || from > to || !value || value->kind != JsonKind::Array) return;
        say(withoutColumns(*value, colAt(from).rank, colAt(to).rank));
        pick(t.r, (std::min)(from, colCount() - 1));
    }

    void addColumn()
    {
        if (!live || !grows || kind != TableKind::Grid) return;
        say(withNewColumns(types, s.type, value, gridWidth(value, props), 1));
        pick((std::max)(std::ptrdiff_t{0}, t.r), colCount() - 1);
    }

    // Les lignes choisies, d'un rang vers le haut ou vers le bas : elles restent choisies. Un dictionnaire est rangé par ses clés.
    void moveLines(std::ptrdiff_t by)
    {
        const Range at = range();
        if (!live || !grows || rows.dict || at.r1 < 0 || at.r1 + by < 0 || at.r2 + by >= lineCount()) return;
        JsonValue next = *value;
        const auto line = [&](std::ptrdiff_t r) { return next.items.begin() + r; };
        if (by < 0) std::rotate(line(at.r1 - 1), line(at.r1), line(at.r2 + 1));
        else std::rotate(line(at.r1), line(at.r2 + 1), line(at.r2 + 2));
        t.r += by;
        t.r2 += by;
        keep();
        say(std::move(next));
        reveal(t.r, t.c);
    }

    // --- Copier, coller ---

    void copy()
    {
        const Range at = range();
        if (at.r1 < 0 || cols.empty()) return;
        const bool comma = commaHere();
        std::vector<std::vector<std::string>> said;
        for (std::ptrdiff_t r = at.r1; r <= at.r2; ++r) {
            said.emplace_back();
            for (std::ptrdiff_t c = at.c1; c <= at.c2; ++c) {
                JsonValue unused;
                said.back().push_back(copyOf(types, colAt(c).type, cellOf(st, rows, static_cast<std::size_t>(r), colAt(c), unused), comma));
            }
        }
        ImGui::SetClipboardText(cellsText(said).c_str());
    }

    void paste()
    {
        const char* text = live && s.control ? ImGui::GetClipboardText() : nullptr;
        if (!text || !*text) return;
        const Range at = range();
        const std::ptrdiff_t r = (std::max)(std::ptrdiff_t{0}, at.r1);
        const std::ptrdiff_t c = (std::max)(std::ptrdiff_t{0}, at.c1);
        Pasted done = pasteCells(types, s.type, value, static_cast<std::size_t>(r), static_cast<std::size_t>(c), parseCells(text), cols, grows, props);
        if (done.changed) say(std::move(done.value), done.put);
        // Une clé collée peut avoir changé de rang : dans un dictionnaire, on ne choisit que là où l'on était.
        if (kind != TableKind::Dict && done.rows > 0) {
            pick(r, c);
            pick(t.r + static_cast<std::ptrdiff_t>(done.rows) - 1, t.c + (std::max)(std::ptrdiff_t{1}, static_cast<std::ptrdiff_t>(done.cols)) - 1, true);
        }
        const auto plural = [](std::size_t n, const char* one) { return std::to_string(n) + " " + one + (n > 1 ? "s" : ""); };
        std::string says;
        if (done.wrong > 0) says = plural(done.wrong, "case") + (done.wrong > 1 ? " n'ont" : " n'a") + " pas pris ce qu'on y collait.";
        if (done.more > 0) says += (says.empty() ? "" : " ") + plural(done.more, "ligne") + " de trop : ce tableau garde les siennes.";
        t.note = says;
        t.noteUntil = ImGui::GetTime() + 6;
        measure();
        st.frames = 3;
    }

    // --- Le clavier ---

    // Dans une saisie : Entrée valide et descend, Tab valide et passe à droite, Échap abandonne ; Alt+Entrée fait une ligne de
    // plus dans le texte. Au bout de la dernière ligne, Tab en ajoute une.
    void leave(std::ptrdiff_t dr, std::ptrdiff_t dc)
    {
        std::ptrdiff_t made = -1;
        if (!commit(t.c + dc >= colCount() && t.r + 1 >= lineCount() ? &made : nullptr)) return;
        focusGrid(true);
        if (made >= 0) land(made, 0);
        else if (dc != 0 && t.c + dc >= colCount()) {
            if (t.r + 1 < lineCount()) pick(t.r + 1, 0);
        } else if (dc != 0 && t.c + dc < 0) {
            if (t.r > 0) pick(t.r - 1, colCount() - 1);
        } else pick(t.r + dr, t.c + dc);
    }

    void entryKeys()
    {
        const ImGuiIO& io = ImGui::GetIO();
        const auto pressed = [](ImGuiKey k) { return ImGui::IsKeyPressed(k); };
        const bool enter = pressed(ImGuiKey_Enter) || pressed(ImGuiKey_KeypadEnter);
        const std::ptrdiff_t c = columnNow();
        const bool plain = t.quick && !io.KeyCtrl && !io.KeyShift && !io.KeyAlt;
        if (enter && io.KeyAlt) t.newline = c >= 0 && !isRealBase(colAt(c).type) && colAt(c).type != "c64";
        else if (enter) leave(io.KeyShift ? -1 : 1, 0);
        else if (pressed(ImGuiKey_Tab) && !io.KeyCtrl) leave(0, io.KeyShift ? -1 : 1);
        else if (pressed(ImGuiKey_Escape)) {
            stop();
            focusGrid(true);
        } else if (plain && pressed(ImGuiKey_UpArrow)) leave(-1, 0);
        else if (plain && pressed(ImGuiKey_DownArrow)) leave(1, 0);
        else if (plain && pressed(ImGuiKey_LeftArrow)) leave(0, -1);
        else if (plain && pressed(ImGuiKey_RightArrow)) leave(0, 1);
        // Ces touches sont à la grille : le champ de Dear ImGui, s'il reste, ne les voit pas.
        for (const ImGuiKey k : {ImGuiKey_Enter, ImGuiKey_KeypadEnter, ImGuiKey_Tab, ImGuiKey_Escape}) ImGui::SetKeyOwner(k, ImGui::GetID("##grille"), ImGuiInputFlags_LockThisFrame);
        if (t.editing && t.quick)
            for (const ImGuiKey k : {ImGuiKey_UpArrow, ImGuiKey_DownArrow, ImGuiKey_LeftArrow, ImGuiKey_RightArrow})
                if (plain) ImGui::SetKeyOwner(k, ImGui::GetID("##grille"), ImGuiInputFlags_LockThisFrame);
    }

    void gridKeys()
    {
        const ImGuiIO& io = ImGui::GetIO();
        const auto pressed = [](ImGuiKey k) { return ImGui::IsKeyPressed(k); };
        const bool mod = (io.KeyCtrl && !io.KeyAlt) || io.KeySuper;    // AltGr, sous Windows, dit Ctrl et Alt
        const bool shift = io.KeyShift;
        const std::ptrdiff_t page = (std::max)(std::ptrdiff_t{1}, static_cast<std::ptrdiff_t>((ch - headPx) / (rowH * g.k)) - 1);
        const std::ptrdiff_t last = lineCount() - 1;
        const std::ptrdiff_t end = colCount() - 1;
        const bool up = pressed(ImGuiKey_UpArrow);
        const bool down = pressed(ImGuiKey_DownArrow);
        const bool left = pressed(ImGuiKey_LeftArrow);
        const bool right = pressed(ImGuiKey_RightArrow);
        const bool pageUp = pressed(ImGuiKey_PageUp);
        const bool pageDown = pressed(ImGuiKey_PageDown);
        const bool home = pressed(ImGuiKey_Home);
        const bool endKey = pressed(ImGuiKey_End);
        const bool insert = pressed(ImGuiKey_Insert);
        if (t.r < 0 && lineCount() > 0 && (up || down || left || right || home || endKey || pageUp || pageDown)) pick(0, 0);
        else if (io.KeyAlt && !mod && (up || down)) moveLines(up ? -1 : 1);
        else if (up) step(mod ? -lineCount() : -1, 0, shift);
        else if (down) step(mod ? lineCount() : 1, 0, shift);
        else if (left) step(0, mod ? -colCount() : -1, shift);
        else if (right) step(0, mod ? colCount() : 1, shift);
        else if (pageUp) step(-page, 0, shift);
        else if (pageDown) step(page, 0, shift);
        else if (home) pick(mod ? 0 : shift ? t.r2 : t.r, 0, shift);
        else if (endKey) pick(mod ? last : shift ? t.r2 : t.r, end, shift);
        else if (mod && pressed(ImGuiKey_A)) selectAll();
        else if (mod && (pressed(ImGuiKey_C) || insert)) copy();
        else if (mod && pressed(ImGuiKey_X)) {
            copy();
            clear();
        } else if ((mod && pressed(ImGuiKey_V)) || (insert && shift)) paste();
        else if (pressed(ImGuiKey_Escape) && (t.r != t.r2 || t.c != t.c2 || t.whole != 0)) pick(t.r, t.c);
        else if (!s.control || !live) return;
        else if (pressed(ImGuiKey_Enter) || pressed(ImGuiKey_KeypadEnter) || pressed(ImGuiKey_F2)) open(t.r, t.c);
        else if (!cols.empty() && colAt(t.c).type == "bool" && pressed(ImGuiKey_Space)) open(t.r, t.c);
        else if (insert) addLine((std::max)(std::ptrdiff_t{0}, range().r1), t.c);
        else if (pressed(ImGuiKey_Delete) && mod) {
            const Range at = range();
            if (t.whole == 2) dropColumns(at.c1, at.c2);
            else dropLines(at.r1, at.r2);
        } else if (pressed(ImGuiKey_Delete) || pressed(ImGuiKey_Backspace)) clear();
        else if (!mod && !cols.empty() && colAt(t.c).type != "bool") {
            // Taper remplace : la saisie s'ouvre vide, et Dear ImGui y écrit la touche. Une case à cocher n'a pas de texte.
            for (const ImWchar typed : io.InputQueueCharacters)
                if (typed >= 32 && typed != 127 && !t.editing) open(t.r, t.c, true);
        }
    }

    // --- La souris ---

    // Ce qui est sous le pointeur. Le bord droit d'un titre se tire ; sa croix, celle d'une ligne se cliquent.
    Hit hitAt(ImVec2 mouse) const
    {
        Hit hit;
        const float mx = mouse.x - a.x;
        const float my = mouse.y - a.y;
        const auto columnAt = [&](float x) {
            for (std::ptrdiff_t c = 0; c < colCount(); ++c)
                if (x >= colLeft(c) && x < colRight(c)) return c;
            return std::ptrdiff_t{-1};
        };
        if (my < headPx) {
            const bool wider = grows && kind == TableKind::Grid;
            if (wider && mx >= cw - px(24)) hit.on = On::AddColumn;
            else if (mx < numPx) hit.on = On::Corner;
            else if (hit.c = columnAt(mx - numPx + t.sx); hit.c >= 0) {
                const float x0 = numPx + colLeft(hit.c) - t.sx;
                const float x1 = numPx + colRight(hit.c) - t.sx - g.T(1);
                const bool toRight = sideOf(colAt(hit.c)) == 2;
                const float cross = toRight ? x0 + px(4) : x1 - px(24);
                if (mx >= x1 - px(7) && mx < x1) hit.on = On::Edge;
                else if (wider && mx >= cross && mx < cross + px(18)) hit.on = On::ColumnCross;
                else hit.on = On::Title;
            }
            return hit;
        }
        const double y = static_cast<double>(my) - headPx + t.sy;
        if (y < rowTop(lineCount())) {
            hit.r = (std::min)(lineCount() - 1, static_cast<std::ptrdiff_t>(y / (rowH * g.k)));
            if (y < rowTop(hit.r)) --hit.r;
            else if (y >= rowTop(hit.r + 1)) ++hit.r;
            if (grows && mx >= cw - delPx) hit.on = On::LineCross;
            else if (mx < numPx) hit.on = On::Rank;
            else if (hit.c = columnAt(mx - numPx + t.sx); hit.c >= 0) hit.on = overCheck(hit, mouse) ? On::Check : On::Cell;
            return hit;
        }
        if (grows && y < rowTop(lineCount()) + footPx && mx < addWidth()) hit.on = On::AddLine;
        return hit;
    }
    float addWidth() const { return px(textWidth(g, buttons, css, addText()) + 16); }
    const char* addText() const { return kind == TableKind::Dict ? "+ Clé" : "+ Ligne"; }

    // La case à cocher d'un booléen : où elle se dessine dans sa case, et si le pointeur est dessus.
    ImVec4 checkBox(std::ptrdiff_t r, std::ptrdiff_t c) const
    {
        const float side = px(14);
        const float line = g.T(1);
        const float x0 = a.x + numPx + colLeft(c) - t.sx;
        const float x1 = a.x + numPx + colRight(c) - t.sx - line;
        const float x = std::floor((x0 + x1 - side) / 2);
        // Au milieu des minuscules de sa ligne (vertical-align: middle).
        const float size = g.size(letters, css);
        const float top = lineTop(r);
        const float baseline = std::floor(top + ((rowH - 1) * g.k - size) / 2) + std::floor(letters.rise * size + 0.5f);
        const ImFontGlyph* glyph = letters.font->GetFontBaked(size)->FindGlyph('x');
        const float half = glyph ? (footing(letters, size) - glyph->Y0) / 2 : 0.25f * size;
        const float y = std::floor(baseline - half - side / 2 + 0.5f);
        return {x, y, x + side, y + side};
    }
    float lineTop(std::ptrdiff_t r) const { return a.y + headPx + static_cast<float>(rowTop(r) - t.sy); }
    bool overCheck(const Hit& hit, ImVec2 mouse) const
    {
        JsonValue unused;
        if (colAt(hit.c).type != "bool" || !cellOf(st, rows, static_cast<std::size_t>(hit.r), colAt(hit.c), unused)) return false;
        const ImVec4 at = checkBox(hit.r, hit.c);
        return mouse.x >= at.x && mouse.x < at.z && mouse.y >= at.y && mouse.y < at.w;
    }

    void pressAt(const Hit& hit)
    {
        const ImGuiIO& io = ImGui::GetIO();
        t.drag = TableView::Drag::None;
        t.armed = 0;
        switch (hit.on) {
        case On::LineCross:
        case On::ColumnCross:
        case On::AddLine:
        case On::AddColumn:
            t.armed = static_cast<int>(hit.on);
            break;
        case On::Edge: {
            const std::string& id = colAt(hit.c).id;
            const double now = ImGui::GetTime();
            if (t.edge == id && now - t.edgeAt < 0.5) {
                t.edge.clear();
                t.widths.erase(id);
                measure();
                break;
            }
            t.edge = id;
            t.edgeAt = now;
            t.drag = TableView::Drag::Edge;
            t.dragColumn = id;
            t.dragX = io.MousePos.x;
            t.dragW = places[static_cast<std::size_t>(hit.c)].w;
            break;
        }
        case On::Check:
            t.armed = static_cast<int>(hit.on);
            [[fallthrough]];
        case On::Cell:
            pick(hit.r, hit.c, io.KeyShift);
            t.drag = TableView::Drag::Cell;
            break;
        case On::Rank:
            pick(hit.r, 0, io.KeyShift, 1);
            t.drag = TableView::Drag::Row;
            break;
        case On::Title:
            pick(0, hit.c, io.KeyShift, 2);
            t.drag = TableView::Drag::Column;
            break;
        case On::Corner:
            selectAll();
            break;
        case On::None:
            break;
        }
        t.armedR = hit.r;
        t.armedC = hit.c;
        // Le clavier arrive sur la grille : il y a une case choisie, la première si l'on n'en avait pas.
        if (t.r < 0 && lineCount() > 0 && t.armed == 0) pick(0, 0);
    }

    void dragTo(ImVec2 mouse)
    {
        if (t.drag == TableView::Drag::Edge) {
            t.edge.clear();
            t.widths[t.dragColumn] = jsRound((std::min)(2000.0, (std::max)(24.0, t.dragW + static_cast<double>(mouse.x - t.dragX) / g.k)));
            measure();
            st.frames = 3;
            return;
        }
        if (colCount() == 0) return;
        // La case sous le pointeur, d'après les places : au-delà d'un bord, la grille défile d'elle-même jusqu'à elle.
        const float x = mouse.x - a.x - numPx + t.sx;
        const double y = static_cast<double>(mouse.y - a.y) - headPx + t.sy;
        std::ptrdiff_t c = 0;
        while (c + 1 < colCount() && x >= colRight(c)) ++c;
        const std::ptrdiff_t r = (std::max)(std::ptrdiff_t{0}, (std::min)(static_cast<std::ptrdiff_t>(std::floor(y / (rowH * g.k))), lineCount() - 1));
        const std::ptrdiff_t toR = t.drag == TableView::Drag::Column ? t.r2 : r;
        const std::ptrdiff_t toC = t.drag == TableView::Drag::Row ? t.c2 : c;
        if (toR != t.r2 || toC != t.c2) pick(toR, toC, true, t.whole);
    }

    void releaseAt(const Hit& hit)
    {
        const int armed = t.armed;
        const bool panned = t.drag == TableView::Drag::Pan;
        t.drag = TableView::Drag::None;
        t.armed = 0;
        if (panned) return;
        if (armed != 0 && armed == static_cast<int>(hit.on) && hit.r == t.armedR && hit.c == t.armedC) {
            if (hit.on == On::LineCross) dropLines(hit.r, hit.r);
            else if (hit.on == On::ColumnCross) dropColumns(hit.c, hit.c);
            else if (hit.on == On::AddLine) addLine(lineCount(), 0);
            else if (hit.on == On::AddColumn) addColumn();
            else if (hit.on == On::Check) open(hit.r, hit.c);
            if (!t.editing && t.r < 0 && lineCount() > 0) pick(0, 0);
        } else if (hit.on == On::Cell && ImGui::GetIO().MouseClickedLastCount[0] == 2) open(hit.r, hit.c);
    }

    // --- Le dessin ---

    // Où se range ce qu'une colonne montre : les nombres à droite (2), une case à cocher au milieu (1), le reste à gauche ; son
    // titre fait de même.
    static int sideOf(const TableColumn& c) { return c.type == "bool" ? 1 : isRealBase(c.type) || c.type == "c64" ? 2 : 0; }

    // Un texte dans sa case, à 6 px de ses bords, coupé par trois points.
    void cellText(ImDrawList* dl, const Face& face, const std::string& said, float x0, float x1, float top, int side, ImU32 ink) const
    {
        if (said.empty() || x1 - x0 < 12 * g.k + 1) return;
        const float size = g.size(face, css);
        const std::string shown = fitted(g, face, css, said, (x1 - x0) / g.k - 12);
        const float tw = side == 0 ? 0 : face.font->CalcTextSizeA(size, FLT_MAX, 0.0f, shown.c_str(), shown.c_str() + shown.size()).x;
        const float at = side == 2 ? x1 - 6 * g.k - tw : side == 1 ? (x0 + x1 - tw) / 2 : x0 + 6 * g.k;
        write(dl, face, size, {std::floor(at + 0.5f), textTop(face, size, top, (rowH - 1) * g.k)}, col(ink), shown.c_str(), shown.c_str() + shown.size());
    }

    // Ce qu'une case montre : sa valeur sur une ligne, les fins de ligne d'un texte écrites « ↵ ».
    std::string shownIn(std::ptrdiff_t r, const TableColumn& c, std::size_t most) const
    {
        JsonValue unused;
        const JsonValue* x = cellOf(st, rows, static_cast<std::size_t>(r), c, unused);
        if (!x) return std::string();
        std::string said = lineText(types, c.type, x, &c.look, s.base, most);
        if (said.find('\n') == std::string::npos) return said;
        std::string out;
        for (const char one : said) {
            if (one == '\n') {
                if (!out.empty() && out.back() == '\r') out.pop_back();
                out += letters.font->IsGlyphInFont(0x21B5) ? " ↵ " : " ¶ ";
            } else out += one;
        }
        return out;
    }

    // Un signe au milieu d'une boîte de la fenêtre : une croix, un « + ».
    void sign(ImDrawList* dl, const Face& face, const char* said, float x0, float x1, float top, float height, ImU32 ink) const
    {
        const float size = g.size(face, css);
        const float tw = face.font->CalcTextSizeA(size, FLT_MAX, 0.0f, said).x;
        write(dl, face, size, {std::floor((x0 + x1 - tw) / 2 + 0.5f), textTop(face, size, top, height)}, col(ink), said);
    }

    // Un rectangle de l'intérieur, sans ce que l'arrondi de ses coins en retire.
    void fill(ImDrawList* dl, float x0, float y0, float x1, float y1, ImU32 color) const { fillInside(dl, a, b, radius, {x0, y0}, {x1, y1}, col(color)); }

    // Pour les essais : où est une partie du tableur, et ce qu'on en voit.
    void zone(const std::string& name, float x0, float y0, float x1, float y1) const
    {
        const ImVec4 z((std::max)(x0, a.x), (std::max)(y0, a.y), (std::min)(x1, a.x + cw), (std::min)(y1, a.y + ch));
        if (st.watched && z.z > z.x && z.w > z.y) st.zones[s.key + "/" + name] = z;
    }

    // Les colonnes qu'on voit : de la première à la dernière.
    std::pair<std::ptrdiff_t, std::ptrdiff_t> shownColumns() const
    {
        std::ptrdiff_t from = 0;
        while (from < colCount() && colRight(from) <= t.sx) ++from;
        std::ptrdiff_t to = from;
        while (to < colCount() && colLeft(to) < t.sx + cw - numPx) ++to;
        return {from, to};
    }

    // Les cases, le rang des lignes, les croix, et le pied. hot : ce que le pointeur désigne ; held : le tableur, ou sa saisie, a
    // le clavier.
    void drawCells(ImDrawList* dl, const Hit& hot, bool held) const
    {
        const Palette& on = g.written();
        const ImU32 surface = g.c->surface;
        const ImU32 thin = g.look.onFill ? on.line2 : mix(on.ink, surface, 0.14f);
        const ImU32 odd = mix(on.ink, surface, 0.05f);
        const ImU32 chosen = held ? g.c->selection : mix(on.ink, surface, 0.08f);
        const bool striped = flagOf(props, "stripes", false);
        const bool finger = touched();   // rien ne survole : les croix se voient toujours
        const float line = g.T(1);
        const float left = a.x + numPx - t.sx;
        const float right = a.x + cw;
        const float bottom = a.y + ch;
        const Range at = range();
        const auto seen = shownColumns();
        const std::ptrdiff_t first = (std::max)(std::ptrdiff_t{0}, static_cast<std::ptrdiff_t>(t.sy / (rowH * g.k)) - 1);
        std::ptrdiff_t last = first;
        for (std::ptrdiff_t r = first; r < lineCount() && lineTop(r) < bottom; ++r, last = r) {
            const float y0 = lineTop(r);
            const float y1 = lineTop(r + 1);
            if (y1 <= a.y + headPx) continue;
            if (striped && r % 2 != 0) fill(dl, a.x, y0, right, y1 - line, odd);
            for (std::ptrdiff_t c = seen.first; c < seen.second; ++c) {
                const TableColumn& column = colAt(c);
                const float x0 = left + colLeft(c);
                const float x1 = left + colRight(c);
                if (r >= at.r1 && r <= at.r2 && c >= at.c1 && c <= at.c2) fill(dl, x0, y0, x1, y1 - line, chosen);
                fill(dl, x1 - line, y0, x1, y1 - line, thin);
                if (column.type == "bool") drawCheck(dl, r, c);
                else {
                    const std::size_t most = static_cast<std::size_t>((x1 - x0) / g.k) + 64;   // au moins deux octets et demi par pixel : plus qu'une case n'en montre
                    cellText(dl, letters, shownIn(r, column, most * 2), x0, x1 - line, y0, sideOf(column), s.control && !isEditable(types, column.type) ? on.slate : on.ink);
                }
                if (r == t.r && c == t.c) {
                    const float w = held ? g.T(2) : line;
                    const ImU32 ring = held ? on.ink : g.c->slate2;
                    fill(dl, x0, y0, x1 - line, y0 + w, ring);
                    fill(dl, x0, y1 - line - w, x1 - line, y1 - line, ring);
                    fill(dl, x0, y0 + w, x0 + w, y1 - line - w, ring);
                    fill(dl, x1 - line - w, y0 + w, x1 - line, y1 - line - w, ring);
                }
                zone(std::to_string(r) + "/" + std::to_string(c), (std::max)(x0, a.x + numPx), (std::max)(y0, a.y + headPx), x1 - line, y1 - line);
            }
            if (numbered) {
                fill(dl, a.x, y0, a.x + numPx, y1 - line, mix(on.ink, surface, 0.06f));
                fill(dl, a.x + numPx - line, y0, a.x + numPx, y1 - line, on.line);
                cellText(dl, letters, std::to_string(r), a.x, a.x + numPx - line, y0, 2, on.slate);
                zone("rang/" + std::to_string(r), a.x, (std::max)(y0, a.y + headPx), a.x + numPx, y1 - line);
            }
            if (grows) {
                if (live && (finger || hot.r == r || (held && r == t.r))) {
                    fill(dl, right - delPx, y0, right, y1 - line, striped && r % 2 != 0 ? odd : surface);
                    sign(dl, buttons, "×", right - delPx, right, y0, y1 - line - y0, hot.on == On::LineCross && hot.r == r ? g.c->err : on.slate);
                }
                zone("retirer/" + std::to_string(r), right - delPx, (std::max)(y0, a.y + headPx), right, y1 - line);
            }
            fill(dl, a.x, y1 - line, right, y1, thin);
        }
        // Son pied, qui reste à gauche : de quoi ajouter une ligne ; ce qu'il dit quand il n'a rien à montrer.
        const float foot = lineTop(lineCount());
        float x = a.x;
        if (footPx > 0 && foot < bottom) {
            if (grows) {
                const float size = g.size(buttons, css);
                write(dl, buttons, size, {std::floor(x + 8 * g.k + 0.5f), textTop(buttons, size, foot, footPx)}, col(hot.on == On::AddLine ? on.ink : on.slate), addText());
                zone("ajouter", x, foot, x + addWidth(), foot + footPx);
                x += addWidth();
            }
            if (const char* none = emptyNote(); *none) {
                // Sur la ligne de base du bouton, comme deux mots d'une même ligne.
                const float size = g.size(buttons, 12);
                const float base = std::floor(foot + (footPx - g.size(buttons, css)) / 2) + std::floor(buttons.rise * g.size(buttons, css) + 0.5f);
                write(dl, buttons, size, {std::floor(x + 6 * g.k + 0.5f), base - footing(buttons, size)}, col(on.slate), none);
            }
        }
        if (st.watched) t.drawn = {first, last - 1};
    }

    // Une case à cocher : son carré, et sa coche. Une rangée trop courte n'en a pas.
    void drawCheck(ImDrawList* dl, std::ptrdiff_t r, std::ptrdiff_t c) const
    {
        JsonValue unused;
        const JsonValue* x = cellOf(st, rows, static_cast<std::size_t>(r), colAt(c), unused);
        if (!x) return;
        const ImVec4 at = checkBox(r, c);
        const float line = g.T(1);
        // Son trait à côté de son fond, pas dessous : il se verrait au travers quand le programme a fini, à demi effacé.
        fill(dl, at.x, at.y, at.z, at.y + line, g.c->tBool);
        fill(dl, at.x, at.w - line, at.z, at.w, g.c->tBool);
        fill(dl, at.x, at.y + line, at.x + line, at.w - line, g.c->tBool);
        fill(dl, at.z - line, at.y + line, at.z, at.w - line, g.c->tBool);
        fill(dl, at.x + line, at.y + line, at.z - line, at.w - line, g.c->surface);
        if (!truthy(x)) return;
        const float k = (at.z - at.x) / 14;
        const ImVec2 points[3] = {{at.x + 10.74f * k, at.y + 3.38f * k}, {at.x + 5.09f * k, at.y + 9.04f * k}, {at.x + 2.26f * k, at.y + 6.21f * k}};
        dl->AddPolyline(points, 3, col(g.c->tBool), 2 * k);
    }

    // Les titres des colonnes, qui restent en vue ; la note d'un collage, au bas de ce qu'on voit.
    void drawHead(ImDrawList* dl, const Hit& hot, bool held, ImU32 tc) const
    {
        const Palette& on = g.written();
        const float line = g.T(1);
        const float right = a.x + cw;
        if (titled) {
            const ImU32 surface = g.c->surface;
            const ImU32 thin = g.look.onFill ? on.line2 : mix(on.ink, surface, 0.14f);
            const ImU32 tint = mix(tc, surface, 0.13f);
            const float y0 = a.y;
            const float y1 = a.y + headPx - line;
            const bool wider = grows && kind == TableKind::Grid;
            const Range at = range();
            const auto seen = shownColumns();
            fill(dl, a.x, y0, right, y1, tint);
            for (std::ptrdiff_t c = seen.first; c < seen.second; ++c) {
                const TableColumn& column = colAt(c);
                const float x0 = a.x + numPx - t.sx + colLeft(c);
                const float x1 = a.x + numPx - t.sx + colRight(c);
                const std::string rank = std::to_string(c);
                if (t.whole == 2 && c >= at.c1 && c <= at.c2) fill(dl, x0, y0, x1, y1, held ? g.c->selection : mix(on.ink, surface, 0.08f));
                fill(dl, x1 - line, y0, x1, y1, thin);
                cellText(dl, titles, column.title, x0, x1 - line, y0, sideOf(column), on.ink);
                zone("titre/" + rank, (std::max)(x0, a.x + numPx), y0, x1 - line - px(7), y1);
                zone("bord/" + rank, (std::max)(x1 - line - px(7), a.x + numPx), y0, x1 - line, y1);
                if (!wider) continue;
                const float cross = sideOf(column) == 2 ? x0 + px(4) : x1 - line - px(24);
                if (live && hot.c == c && (hot.on == On::Title || hot.on == On::Edge || hot.on == On::ColumnCross)) {
                    fill(dl, cross, y0, cross + px(18), y1, tint);
                    sign(dl, titles, "×", cross, cross + px(18), y0, y1 - y0, hot.on == On::ColumnCross ? g.c->err : on.slate);
                }
                zone("retirer-colonne/" + rank, (std::max)(cross, a.x + numPx), y0, cross + px(18), y1);
            }
            if (numbered) {
                fill(dl, a.x, y0, a.x + numPx, y1, tint);
                zone("coin", a.x, y0, a.x + numPx, y1);
            }
            if (wider) {
                fill(dl, right - px(24), y0, right, y1, tint);
                sign(dl, titles, "+", right - px(24), right, y0, y1 - y0, hot.on == On::AddColumn ? on.ink : on.slate);
                zone("ajouter-colonne", right - px(24), y0, right, y1);
            }
            fill(dl, a.x, y1, right, y1 + line, tc);
        }
        if (noted.empty()) return;
        const float y0 = noteTop();
        float w = 0;
        for (const std::string& said : noted) w = (std::max)(w, textWidth(g, g.regular, 12, said) * g.k);
        fill(dl, a.x, y0, (std::min)(right, a.x + std::ceil(w + 16 * g.k)), y0 + notePx, on.ink);
        const float size = g.size(g.regular, 12);
        const float lineH = normalLine(g.regular, 12) * g.k;
        for (std::size_t k = 0; k < noted.size(); ++k)
            write(dl, g.regular, size, {std::floor(a.x + 8 * g.k + 0.5f), textTop(g.regular, size, y0 + 3 * g.k + lineH * static_cast<float>(k), lineH)}, col(on.onInk), noted[k].c_str());
        zone("note", a.x, y0, a.x + w + 16 * g.k, y0 + notePx);
    }
    // Où commence cette note : après le pied, ou au bas de ce qu'on voit.
    float noteTop() const { return notePx > 0 ? (std::min)(lineTop(lineCount()) + footPx, a.y + ch - notePx) : a.y + ch; }

    // --- La saisie d'une case ---

    // Sa boîte (x0, y0, x1, y1, en pixels de la fenêtre) : une ombre, son fond, le cerne de ce qui a le clavier.
    void drawEntry(ImDrawList* dl, const ImVec4& at) const
    {
        const bool wrong = !t.refusal.empty();
        // Une ombre de 10 px, 3 px plus bas, au quart de sa couleur : elle s'éteint de deux pixels en deux pixels.
        const ImU32 shade = g.c->dark ? rgb(0x000000) : rgb(0x18222e);
        static constexpr ImU32 kFades[] = {2, 3, 5, 7, 9};
        float d = 10 * g.k;
        for (const ImU32 part : kFades) {
            dl->AddRectFilled({at.x - d, at.y - d + 3 * g.k}, {at.z + d, at.w + d + 3 * g.k}, col((shade & 0x00FFFFFFu) | (part << 24)), d);
            d -= 2 * g.k;
        }
        dl->AddRectFilled({at.x, at.y}, {at.z, at.w}, col(wrong ? g.c->invalid : g.c->surface));
        const float one = g.T(1);
        dl->AddRect({at.x - one, at.y - one}, {at.z + one, at.w + one}, col(wrong ? g.c->err : g.c->hi), 0, g.T(2));
    }

    // Où elle se pose, pour cette taille : sur sa case, le coin en haut à gauche gardé ; ce qui sortirait de la vue la ramène,
    // tant que sa case y est.
    ImVec4 entryBox(std::ptrdiff_t r, std::ptrdiff_t c, float w, float h) const
    {
        const float x0 = a.x + numPx - t.sx + colLeft(c);
        const float cellW = colRight(c) - colLeft(c);
        const float y0 = lineTop(r);
        const float cellH = lineTop(r + 1) - y0;
        w = (std::max)(cellW, (std::min)(w, cw));
        h = (std::max)(cellH, (std::min)(h, noteTop() - a.y - headPx));
        const float dx = (std::max)(0.0f, (std::min)(x0 + w - a.x - cw, w - cellW));
        const float dy = (std::max)(0.0f, (std::min)(y0 + h - noteTop(), h - cellH));
        return {x0 - dx, y0 - dy, x0 - dx + w, y0 - dy + h};
    }

    // La saisie d'un texte, d'un nombre : le champ de Dear ImGui, sur la case, qui grandit avec ce qu'on y écrit.
    void entryText(ImDrawList* dl, std::ptrdiff_t r, std::ptrdiff_t c)
    {
        const TableColumn& column = colAt(c);
        const bool single = isRealBase(column.type) || column.type == "c64";
        const Face own_ = single ? letters : tallOf(letters, (rowH - 1) / css);
        const float size = g.size(own_, css);
        const ImGuiIO& io = ImGui::GetIO();
        // Ce que le champ dira à la fin de cette image, avec ce qu'on vient de taper : sa boîte en a déjà la place, et il n'a pas
        // à défiler.
        std::string soon = t.text;
        for (const ImWchar typed : io.InputQueueCharacters)
            if (typed >= 32 && typed != 127) appendUtf8(soon, typed);
        if (t.newline) soon += '\n';
        const ImVec2 said = own_.font->CalcTextSizeA(size, FLT_MAX, 0.0f, soon.c_str(), soon.c_str() + soon.size());
        const float lines = 1 + static_cast<float>(std::count(soon.begin(), soon.end(), '\n'));
        const float pad = std::floor(6 * g.k + 0.5f);
        const float w = std::ceil(said.x) + 2 * pad;
        const ImVec4 at = entryBox(r, c, (std::min)(w, 420 * g.k), (std::min)(single ? 0.0f : lines * size, 170 * g.k));
        const ImU32 ink = t.refusal.empty() ? g.written().ink : g.c->errText;
        ImGui::PushClipRect({a.x, a.y + headPx}, {a.x + cw, noteTop()}, true);
        dl->ChannelsSetCurrent(1);
        drawEntry(dl, at);
        dl->ChannelsSetCurrent(2);
        const char* const name = "##saisie";
        const ImGuiID id = ImGui::GetID(name);
        if (t.fresh) ImGui::GetCurrentContext()->InputTextReactivateId = id;   // Dear ImGui lui donne le clavier à cette image même
        ImGuiInputTextState* state = ImGui::GetInputTextState(id);
        if (state && w <= at.z - at.x) state->Scroll.x = 0;
        ImGui::PushFont(own_.font, size);
        // Un nombre est à droite, comme dans sa case.
        const float padX = sideOf(column) == 2 ? (std::max)(pad, at.z - at.x - w + pad) : pad;
        const float padY = single ? (std::max)(0.0f, textTop(own_, size, at.y, (rowH - 1) * g.k) - at.y) : linesPad(own_, size, 0);
        pushEditStyle(g, padX, padY, col(ink));
        ImGui::PushStyleVar(ImGuiStyleVar_ScrollbarSize, 1.0f);   // il défile sans barre
        for (const ImGuiCol part : {ImGuiCol_ScrollbarBg, ImGuiCol_ScrollbarGrab, ImGuiCol_ScrollbarGrabHovered, ImGuiCol_ScrollbarGrabActive}) ImGui::PushStyleColor(part, IM_COL32(0, 0, 0, 0));
        ImGui::SetCursorScreenPos({at.x, at.y});
        EditHooks hooks;
        hooks.text = &t.text;
        hooks.newline = t.newline;
        ImGuiInputTextFlags flags = ImGuiInputTextFlags_CallbackResize | pastedTabs() | (t.newline ? ImGuiInputTextFlags_CallbackAlways : 0) | (single ? ImGuiInputTextFlags_AutoSelectAll : 0);
        const std::string was = t.text;
        if (single) {
            ImGui::SetNextItemWidth(at.z - at.x);
            ImGui::InputText(name, t.text.data(), t.text.capacity() + 1, flags, editCallback, &hooks);
        } else ImGui::InputTextMultiline(name, t.text.data(), t.text.capacity() + 1, {at.z - at.x, at.w - at.y}, flags, editCallback, &hooks);
        ImGui::PopStyleColor(4);
        ImGui::PopStyleVar();
        popEditStyle();
        ImGui::PopFont();
        ImGui::PopClipRect();
        over = over || ImGui::IsItemHovered();
        st.zones[key] = at;
        if (t.fresh) {
            // Tout son texte est choisi : ce qu'on tape le remplace.
            state = ImGui::GetInputTextState(id);
            if (!single && !t.quick && state) state->SelectAll();
            t.fresh = false;
            st.frames = 3;
        }
        t.newline = false;
        if (t.text != was) {
            t.refusal.clear();
            st.frames = 3;
        }
        // On a cliqué ailleurs : ce qui convient est pris, le reste abandonné.
        if (ImGui::GetActiveID() != id && !commit()) stop();
    }

    // Celle d'une énumération : sa valeur, et la liste de toutes, dépliée dessous.
    void entryList(ImDrawList* dl, std::ptrdiff_t r, std::ptrdiff_t c)
    {
        const std::vector<TypeValue>& values = typeNamed(types, colAt(c).type)->values;
        const Palette& on = g.written();
        const ImVec4 at = entryBox(r, c, 0, 0);
        ImGui::PushClipRect({a.x, a.y + headPx}, {a.x + cw, noteTop()}, true);
        dl->ChannelsSetCurrent(1);
        drawEntry(dl, at);
        t.text = values[static_cast<std::size_t>(t.row)].name;
        cellText(dl, letters, t.text, at.x + px(4), at.z - px(16), at.y, 0, on.ink);
        const float d = 4 * g.k;
        const ImVec2 tip{at.z - 11 * g.k, (at.y + at.w) / 2};
        dl->AddTriangleFilled({tip.x - d, tip.y - d * 0.5f}, {tip.x + d, tip.y - d * 0.5f}, {tip.x, tip.y + d * 0.7f}, col(on.ink));
        ImGui::PopClipRect();
        st.zones[key] = at;
        float widest = 0;
        for (const TypeValue& v : values) widest = (std::max)(widest, textWidth(g, g.mono, 13, v.name));
        const float listW = (std::max)(at.z - at.x, std::ceil((std::min)(420.0f, widest + 20 + (values.size() > 10 ? 11.0f : 0.0f)) * g.k));
        const Dropped drop = dropList(g, st, s.key + "/choix", at, listW, values, t.row, t.fresh);
        t.fresh = false;
        const bool back = ImGui::GetIO().KeyShift;
        if (drop.chosen >= 0) {
            t.row = drop.chosen;
            if (drop.key == ImGuiKey_Enter || drop.key == ImGuiKey_KeypadEnter) leave(back ? -1 : 1, 0);
            else if (drop.key == ImGuiKey_Tab) leave(0, back ? -1 : 1);
            else {
                commit();
                focusGrid(drop.key != ImGuiKey_None);
            }
        } else if (!drop.open) {
            stop();
            focusGrid(drop.key != ImGuiKey_None);
        }
    }

    // --- Une image ---

    bool over = false;                      // le pointeur est sur la saisie

    // Dans la boîte [x, y, w, h] du modèle : ce que le clavier y fait, la saisie, ce que la souris y fait, puis le dessin.
    void run(float x, float y, float w, float h)
    {
        const ImU32 tc = typeColor(*g.c, types, s.type);
        const float bw = edgeWidth(g, s.control ? 2.0f : 1.0f);
        box(g, x, y, w, h, g.c->surface, p.refusal.empty() ? edgeOf(g, tc) : g.c->err, bw, roundOf(g));
        const Inside in = insideOf(g, x, y, w, h, bw);
        a = in.a;
        b = in.b;
        radius = in.radius;
        refresh();
        const bool first = t.k <= 0;
        if (!first && t.k != g.k) {
            t.sx *= g.k / t.k;
            t.sy *= g.k / t.k;
        }
        t.k = g.k;
        const bool drawable = b.x - a.x >= 4 && b.y - a.y >= 4;
        // Le diagramme a fini, l'écran s'en va, l'élément vient d'être grisé ou caché : ce qu'on saisissait est pris, sauf au bout
        // du programme, qui ne lit plus rien. La ligne ou la colonne de la saisie n'est plus là : elle est abandonnée.
        if (t.editing && (!live || !drawable) && (st.ended || !commit())) stop();
        if (t.editing && (rankNow() < 0 || columnNow() < 0)) {
            const bool held = st.focus == key;
            stop();
            if (held) focusGrid(true);
        } else if (t.editing) t.er = rankNow();
        if (!live && (st.focus == s.key || st.focus == key)) st.focus.clear();
        if (!drawable) return;
        st.zones[s.key] = ImVec4(a.x, a.y, b.x, b.y);
        const double now = ImGui::GetTime();
        if (!t.note.empty() && now >= t.noteUntil) t.note.clear();
        if (!t.note.empty()) redrawIn(st, t.noteUntil - now);
        measure();
        // La dernière ligne reste en vue quand le programme en ajoute (« follow »), tant qu'on n'a pas fait défiler vers le haut.
        if (!first && !t.editing && t.atEnd && t.lines != rows.size() && flagOf(props, "follow", false)) scrollTo(t.sx, static_cast<float>(tall));
        if (int line = 0; takeLine(st, s.key, line)) scrollTo(t.sx, line < 0 || line >= static_cast<int>(rows.size()) ? static_cast<float>(tall) : rowH * g.k * static_cast<float>(line));

        if (live) st.stops.push_back({s.key, s.tab, false});
        // Le clavier arrive sur la grille : il y a une case choisie, la première si l'on n'en avait pas.
        if (live && st.focus == s.key && !t.focused && t.r < 0 && t.armed == 0) pick(0, 0);
        if (live && !st.dialogShown && !st.popup) {
            if (t.editing && !t.list && st.focus == key) entryKeys();
            else if (!t.editing && st.focus == s.key) {
                if (s.control && t.r >= 0 && t.r < lineCount() && !cols.empty()) wantLetters({a.x + numPx - t.sx + colLeft(t.c), lineTop(t.r)}, rowH * g.k);
                gridKeys();
            }
        }

        ImGui::SetCursorScreenPos(a);
        ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
        ImGui::PushStyleVar(ImGuiStyleVar_ChildBorderSize, 0.0f);
        ImGui::PushStyleColor(ImGuiCol_ChildBg, IM_COL32(0, 0, 0, 0));
        pushScrollStyle(g);
        ImGui::SetNextWindowContentSize({width(), static_cast<float>(tall)});
        if (scrolled) ImGui::SetNextWindowScroll({t.sx, t.sy});
        scrolled = false;
        ImGuiWindowFlags flags = ImGuiWindowFlags_NoSavedSettings | (live ? 0 : ImGuiWindowFlags_NoInputs) | (barX || barY ? 0 : ImGuiWindowFlags_NoScrollbar);
        if (barX) flags |= ImGuiWindowFlags_AlwaysHorizontalScrollbar;
        if (barY) flags |= ImGuiWindowFlags_AlwaysVerticalScrollbar;
        if (ImGui::BeginChild(("##tableur/" + s.key).c_str(), {b.x - a.x, b.y - a.y}, ImGuiChildFlags_None, flags)) {
            if (ImGui::IsWindowAppearing()) scrolled = true;   // il se montre, ou se remontre : son défilement est celui qu'il avait
            else {
                t.sx = ImGui::GetScrollX();
                t.sy = ImGui::GetScrollY();
            }
            ImDrawList* dl = ImGui::GetWindowDrawList();
            // Les cases au fond ; la saisie, son fond puis son texte ; les titres et la note par-dessus.
            dl->ChannelsSplit(4);
            if (t.editing) {
                st.entry = key;
                if (t.list) entryList(dl, rankNow(), columnNow());
                else entryText(dl, rankNow(), columnNow());
            }
            const Hit hot = pointer();
            const bool held = live && (st.focus == s.key || (t.editing && st.focus == key));
            dl->ChannelsSetCurrent(0);
            drawCells(dl, hot, held);
            dl->ChannelsSetCurrent(3);
            drawHead(dl, hot, held, tc);
            dl->ChannelsMerge();
            hints(hot);
            if (scrolled) {
                ImGui::SetScrollX(t.sx);
                ImGui::SetScrollY(t.sy);
                st.frames = (std::max)(st.frames, 2);
            }
        }
        ImGui::EndChild();
        popScrollStyle();
        ImGui::PopStyleColor(1);
        ImGui::PopStyleVar(2);
        if (st.focus == s.key && st.focusVisible) focusRing(g, x, y, w, h, 2);
        t.atEnd = t.sy + ch >= static_cast<float>(tall) - rowH * g.k / 2;
        t.lines = rows.size();
        t.focused = st.focus == s.key;
        tellPick();
        p.invalid = t.editing && !t.refusal.empty();
        if (st.watched) tell();
    }

    // La souris, sur ce que la saisie n'a pas pris. Rend ce qu'elle désigne.
    Hit pointer()
    {
        ImGui::SetCursorScreenPos(a);
        ImGui::InvisibleButton("##grille", {cw, ch});
        if (!live) {
            t.drag = TableView::Drag::None;
            t.armed = 0;
            return Hit();
        }
        const ImGuiIO& io = ImGui::GetIO();
        if (ImGui::IsItemActivated()) {
            // Un clic lui donne le clavier sans cerne ; celui qu'elle avait déjà reste, sauf si l'on clique un de ses boutons.
            const Hit hit = hitAt(io.MousePos);
            const bool button = hit.on == On::LineCross || hit.on == On::ColumnCross || hit.on == On::AddLine || hit.on == On::AddColumn;
            st.clickTaken = true;
            st.hintQuiet = named(hit);
            focusGrid(!button && st.focus == s.key && st.focusVisible);
            pressAt(hit);
        } else if (ImGui::IsItemActive() && (io.MouseDelta.x != 0 || io.MouseDelta.y != 0)) {
            if (touched() && t.drag != TableView::Drag::Edge && ImGui::IsMouseDragging(0, 8 * g.k)) {
                t.drag = TableView::Drag::Pan;
                t.armed = 0;
            }
            if (t.drag == TableView::Drag::Pan) scrollTo(t.sx - io.MouseDelta.x, t.sy - io.MouseDelta.y);
            else if (t.drag != TableView::Drag::None) dragTo(io.MousePos);
        }
        if (ImGui::IsItemDeactivated()) releaseAt(ImGui::IsItemHovered() ? hitAt(io.MousePos) : Hit());
        if (t.drag == TableView::Drag::Edge) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeEW);
        const bool on = ImGui::IsItemHovered() && (!ImGui::IsItemActive() || t.armed != 0);
        const Hit hot = on ? hitAt(io.MousePos) : Hit();
        if (hot.on == On::Edge) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeEW);
        if (hot.on == On::LineCross || hot.on == On::ColumnCross || hot.on == On::AddLine || hot.on == On::AddColumn) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
        return hot;
    }

    // Ce que dit de plus ce que le pointeur désigne : un texte coupé, en entier ; ce que fait un bouton ; pourquoi une saisie ne
    // convient pas.
    std::string named(const Hit& hit) const { return s.key + "/" + std::to_string(static_cast<int>(hit.on)) + "/" + std::to_string(hit.r) + "/" + std::to_string(hit.c); }
    void hints(const Hit& hot)
    {
        const std::string on = named(hot);
        if (over && t.editing && !t.refusal.empty()) hint(g, st, key, t.refusal);
        else if (hot.on == On::LineCross) hint(g, st, on, "Retirer cette ligne");
        else if (hot.on == On::ColumnCross) hint(g, st, on, "Retirer cette colonne");
        else if (hot.on == On::AddLine) hint(g, st, on, "Ajouter une ligne à la fin");
        else if (hot.on == On::AddColumn) hint(g, st, on, "Ajouter une colonne à droite");
        else if (hot.on == On::Edge) hint(g, st, on, "Faire glisser pour changer la largeur ; double-clic : celle d'office");
        else if (hot.on == On::Cell || hot.on == On::Title) {
            const TableColumn& column = colAt(hot.c);
            const bool title = hot.on == On::Title;
            const std::string whole = title ? column.title : column.type == "bool" ? std::string() : shownIn(hot.r, column, 4000);
            const float room = (colRight(hot.c) - colLeft(hot.c) - g.T(1)) / g.k - 12;
            if (textWidth(g, title ? titles : letters, css, whole) > room + 0.05f) hint(g, st, on, whole);
        }
    }

    // Pour les essais : ce qu'il montre — ses cases, une tabulation entre deux, 500 lignes au plus —, et où sont ses colonnes.
    void tell()
    {
        std::string said;
        for (std::ptrdiff_t r = 0; r < (std::min)(lineCount(), std::ptrdiff_t{500}); ++r) {
            if (r > 0) said += '\n';
            for (std::ptrdiff_t c = 0; c < colCount(); ++c) said += (c > 0 ? "\t" : "") + shownIn(r, colAt(c), 4000);
        }
        if (rows.size() == 0 || cols.empty()) said = emptyNote();
        st.said[s.key] = said;
        t.told = "[";
        for (std::ptrdiff_t c = 0; c < colCount(); ++c) {
            const TablePlace& at = places[static_cast<std::size_t>(c)];
            t.told += (c > 0 ? "," : "") + ("{\"id\":" + flrt::json_quoted(colAt(c).id)) + ",\"title\":" + flrt::json_quoted(colAt(c).title) + ",\"x\":" + jsNumber(at.x) + ",\"w\":" + jsNumber(at.w) + "}";
        }
        t.told += "]";
    }
};

// Ce qu'un essai lit d'un tableur : ce qu'on y a choisi, ses colonnes, son défilement, les lignes dessinées, sa saisie, sa note.
std::string tableState(const TableView& t)
{
    const auto n = [](auto v) { return std::to_string(v); };
    std::string out = "{\"at\":[" + n(t.r) + "," + n(t.c) + "],\"to\":[" + n(t.r2) + "," + n(t.c2) + "],\"whole\":" + n(t.whole) + ",\"cols\":" + (t.told.empty() ? std::string("[]") : t.told);
    out += ",\"scroll\":[" + jsNumber(std::floor(t.sx)) + "," + jsNumber(std::floor(t.sy)) + "],\"rows\":[" + n(t.drawn.first) + "," + n(t.drawn.second) + "],\"entry\":";
    if (t.editing) {
        out += "{\"row\":" + n(t.er) + ",\"col\":" + flrt::json_quoted(t.ecol) + ",\"list\":" + (t.list ? "true" : "false") + ",\"text\":" + flrt::json_quoted(std::string(t.text.c_str())) +
               ",\"line\":" + n(t.row) + ",\"refusal\":" + flrt::json_quoted(t.refusal) + "}";
    } else out += "null";
    return out + ",\"note\":" + flrt::json_quoted(t.note) + "}";
}

// ----------------------------------------------------------------------------------------------------------------------
// L'arbre (web/js/tree.js) : des branches, chacune avec les siennes, qu'on ouvre et qu'on referme, et dont une est choisie
// ----------------------------------------------------------------------------------------------------------------------

// Les branches dessinées d'un arbre (« nodes ») : celles qui ont un nom, chacun une fois — la première venue, en lisant de
// haut en bas —, sur huit étages au plus. Ce qu'on lit d'une branche : son titre, à défaut son nom.
std::vector<Branch> branchesOf(const JsonValue* nodes, std::set<std::string>& seen, int depth = 1)
{
    std::vector<Branch> out;
    if (!nodes || nodes->kind != JsonKind::Array) return out;
    for (const JsonValue& node : nodes->items) {
        const std::string id = textOf(node, "id");
        if (id.empty() || !seen.insert(id).second) continue;
        Branch b;
        b.id = id;
        b.title = orElse(trimmed(textOf(node, "title")), id);
        b.open = flagOf(node, "open", false);
        b.dimmed = flagOf(node, "dimmed", false);
        if (depth < 8) b.items = branchesOf(member(node, "items"), seen, depth + 1);
        out.push_back(std::move(b));
    }
    return out;
}

// Les branches que donne en marche un tableau de textes : chacun est le chemin d'une branche, ses morceaux séparés par sep,
// sans les blancs qui les entourent — « Moteur/Vitesse » est la branche « Vitesse » de la branche « Moteur ». Le nom d'une
// branche est son texte tel quel ; celle qu'aucun texte ne nomme et qui en contient une a son chemin pour nom. L'ordre est
// celui du tableau, un texte redit ne compte qu'une fois ; un chemin de plus de 64 morceaux garde sa fin dans le dernier.
std::vector<Branch> branchesFrom(const JsonValue* texts, const std::string& sep)
{
    // À plat d'abord : le rang de ce qui la contient (0, le haut de l'arbre), celui de chacune de ses branches.
    struct Said {
        Branch b;
        bool named = false;
        std::vector<std::size_t> items;
    };
    std::vector<Said> all(1);
    std::map<std::pair<std::size_t, std::string>, std::size_t> known;
    static const std::vector<JsonValue> kNone;
    for (const JsonValue& said : texts && texts->kind == JsonKind::Array ? texts->items : kNone) {
        if (said.kind != JsonKind::String) continue;
        std::vector<std::string> parts;
        for (std::size_t from = 0; from <= said.text.size();) {
            const std::size_t to = (std::min)(said.text.find(sep, from), said.text.size());
            const std::string part = trimmed(said.text.substr(from, to - from));
            if (!part.empty()) parts.push_back(part);
            from = to + sep.size();
        }
        while (parts.size() > 64) {
            // Plus loin que 64 morceaux, ce n'est plus un chemin : la fin reste entière.
            std::string end = parts[63];
            for (std::size_t k = 64; k < parts.size(); ++k) end += sep + parts[k];
            parts.resize(63);
            parts.push_back(end);
        }
        std::size_t parent = 0;
        std::string path;
        for (std::size_t k = 0; k < parts.size(); ++k) {
            path += (k ? sep : std::string()) + parts[k];
            const auto made = known.emplace(std::make_pair(parent, parts[k]), all.size());
            if (made.second) {
                Said b;
                b.b.id = path;
                b.b.title = parts[k];
                all[parent].items.push_back(all.size());
                all.push_back(std::move(b));
            }
            parent = made.first->second;
        }
        if (parent != 0 && !all[parent].named) {
            all[parent].named = true;
            all[parent].b.id = said.text;
        }
    }
    // Une branche vient toujours après celle qui la contient : de la dernière à la première, chacune a déjà les siennes.
    for (std::size_t k = all.size(); k-- > 0;)
        for (const std::size_t item : all[k].items) all[k].b.items.push_back(std::move(all[item].b));
    return std::move(all.front().b.items);
}

// Le chemin d'une branche depuis le haut de l'arbre, elle comprise. Faux : aucune ne porte ce nom.
bool chainTo(const std::vector<Branch>& branches, const std::string& id, std::vector<const Branch*>& chain)
{
    for (const Branch& b : branches) {
        chain.push_back(&b);
        if (b.id == id || chainTo(b.items, id, chain)) return true;
        chain.pop_back();
    }
    return false;
}

// Une ligne qu'on en voit : ses branches du haut, et celles de chaque branche ouverte.
struct TreeLine {
    const Branch* b;
    int level;                       // son étage, à partir de 1
    std::ptrdiff_t parent;           // le rang de la ligne qui la contient ; -1 : aucune
    bool open;
};

template <class IsOpen>
void shownLines(const std::vector<Branch>& branches, const IsOpen& isOpen, int level, std::ptrdiff_t parent, std::vector<TreeLine>& out)
{
    for (const Branch& b : branches) {
        const bool open = !b.items.empty() && isOpen(b);
        out.push_back({&b, level, parent, open});
        if (open) shownLines(b.items, isOpen, level + 1, static_cast<std::ptrdiff_t>(out.size()) - 1, out);
    }
}

// Il montre un texte : le nom de la branche choisie. Une commande : on la choisit, et le diagramme en lit le nom ; un
// indicateur : c'est le diagramme qui la nomme, et l'arbre s'ouvre jusqu'à elle — on ne fait qu'y ouvrir et refermer des
// branches. Une seule chose y prend le clavier, l'arbre entier ; une de ses lignes y a le repère du clavier, et dans une
// commande y mener le repère choisit sa branche, sauf une branche grisée.
void bodyTree(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h)
{
    const JsonValue& props = *s.props;
    TreeView& t = st.trees[s.key];
    Part& p = st.parts[s.key];
    const bool live = !g.inert && !g.leaving;
    const float bw = edgeWidth(g, s.control ? 2.0f : 1.0f);
    const ImU32 tc = typeColor(*g.c, st.vue.types, s.type);
    box(g, x, y, w, h, g.c->surface, p.refusal.empty() ? edgeOf(g, tc) : g.c->err, bw, roundOf(g));
    const Inside in = insideOf(g, x, y, w, h, bw);
    const ImVec2 a = in.a;
    const ImVec2 b = in.b;
    if (!live && st.focus == s.key) st.focus.clear();

    // --- Ses branches, les lignes qu'on en voit ---

    const std::vector<const Var*> more = s.item ? moreOf(st.vue, *s.item) : std::vector<const Var*>();
    const std::string sep = orElse(textOf(props, "sep"), "/");
    const std::string from = more.empty() ? std::string("nodes") : more.front()->id + "\n" + std::to_string(st.shown[more.front()->id].turn) + "\n" + sep;
    if (t.from != from) {
        std::set<std::string> seen;
        t.branches = more.empty() ? branchesOf(member(props, "nodes"), seen) : branchesFrom(valueOfVar(st, *more.front()), sep);
        t.from = from;
    }
    std::string chosen = value && value->kind == JsonKind::String ? value->text : std::string();
    const bool unfolded = flagOf(props, "unfolded", false);
    const auto isOpen = [&](const Branch& branch) {
        const auto found = t.turned.find(branch.id);
        return found != t.turned.end() ? found->second : unfolded || branch.open;
    };
    std::vector<TreeLine> lines;
    const auto unfold = [&] {
        lines.clear();
        shownLines(t.branches, isOpen, 1, -1, lines);
    };
    const auto count = [&] { return static_cast<std::ptrdiff_t>(lines.size()); };
    const auto lineAt = [&](std::ptrdiff_t k) -> const TreeLine& { return lines[static_cast<std::size_t>(k)]; };
    const auto lineOf = [&](const std::string& id) {
        for (std::ptrdiff_t k = 0; k < count(); ++k)
            if (lineAt(k).b->id == id) return k;
        return std::ptrdiff_t{-1};
    };
    // La branche que nomme la valeur devient visible : l'arbre s'ouvre jusqu'à elle, une fois par valeur — on peut ensuite la
    // refermer. Tant qu'aucune ne porte ce nom, il l'attend : ses branches peuvent venir plus tard.
    bool found = false;
    if (chosen != t.revealed) {
        std::vector<const Branch*> chain;
        t.revealed.clear();
        if (!chosen.empty() && chainTo(t.branches, chosen, chain)) {
            t.revealed = t.at = chosen;
            for (std::size_t k = 0; k + 1 < chain.size(); ++k)
                if (!isOpen(*chain[k])) t.turned[chain[k]->id] = true;
            found = true;
        }
    }
    unfold();
    if (lineOf(t.at) < 0) t.at = lineOf(chosen) < 0 ? std::string() : chosen;   // sa branche n'est plus là
    if (b.x - a.x < 4 || b.y - a.y < 4) return;
    st.zones[s.key] = ImVec4(a.x, a.y, b.x, b.y);

    // --- Où tout se pose ---

    const Face face = lettered(g, g.regular);
    const float css = sizedOr(g, 13);
    const double rowH = tableRow(props) * g.k;                                       // celle d'un tableur
    const auto top = [&](std::ptrdiff_t k) { return static_cast<float>(std::floor(static_cast<double>(k) * rowH + 0.5)); };
    const auto markX = [&](std::ptrdiff_t k) { return static_cast<float>(4 + 16 * (lineAt(k).level - 1)) * g.k; };
    const auto widthOf = [&](std::ptrdiff_t k) { return markX(k) + (16 + textWidth(g, face, css, lineAt(k).b->title) + 8) * g.k; };
    const bool first = t.k <= 0;
    if (!first && t.k != g.k) {
        t.sx *= g.k / t.k;
        t.sy *= g.k / t.k;
    }
    t.k = g.k;
    float cw = b.x - a.x;
    float ch = b.y - a.y;
    float wide = 0;
    float tall = 0;
    bool barX = false;
    bool barY = false;
    const float noteH = std::floor((4 + normalLine(face, 12)) * g.k + 0.5f);
    // Ses barres de défilement ; sa largeur est celle de la plus longue des lignes qu'il dessine.
    const auto measure = [&] {
        const float bar = std::floor(11 * g.k);
        barX = barY = false;
        tall = lines.empty() ? noteH : top(count());
        for (int pass = 0; pass < 3; ++pass) {
            cw = (std::max)(1.0f, b.x - a.x - (barY ? bar : 0));
            ch = (std::max)(1.0f, b.y - a.y - (barX ? bar : 0));
            const float sy = (std::max)(0.0f, (std::min)(t.sy, tall - ch));
            wide = 0;
            const std::ptrdiff_t last = (std::min)(count() - 1, static_cast<std::ptrdiff_t>(std::ceil((sy + ch) / rowH)) + 1);
            for (std::ptrdiff_t k = (std::max)(std::ptrdiff_t{0}, static_cast<std::ptrdiff_t>(sy / rowH) - 2); k <= last; ++k) wide = (std::max)(wide, std::ceil(widthOf(k)));
            const bool needX = barX || wide > cw;
            const bool needY = barY || tall > ch;
            if (needX == barX && needY == barY) break;
            barX = needX;
            barY = needY;
        }
        t.sx = (std::max)(0.0f, (std::min)(t.sx, wide - cw));
        t.sy = (std::max)(0.0f, (std::min)(t.sy, tall - ch));
    };
    measure();
    bool scrolled = false;
    const auto show = [&](std::ptrdiff_t k) {
        if (k < 0 || k >= count()) return;
        float to = t.sy;
        if (top(k) < to) to = top(k);
        else if (top(k + 1) > to + ch) to = top(k + 1) - ch;
        to = (std::max)(0.0f, (std::min)(to, tall - ch));
        if (to == t.sy) return;
        t.sy = to;
        scrolled = true;
        st.frames = 3;
        measure();
    };
    if (found || first) show(lineOf(chosen));

    // --- Ce qu'on y fait ---

    // Choisit la branche d'une ligne : le repère y va, et une commande la prend, sauf grisée.
    const auto choose = [&](std::ptrdiff_t k) {
        if (k < 0 || k >= count()) return;
        const Branch& branch = *lineAt(k).b;
        t.at = branch.id;
        show(k);
        st.frames = 3;
        if (!s.control || !live || branch.dimmed || branch.id == chosen) return;
        chosen = t.revealed = branch.id;
        sayTo(st, p, sink, flrt::json_quoted(chosen));
    };
    // Le programme apprend qu'une branche s'ouvre ou se referme : son nom, celui qu'elle donne à la valeur.
    const auto named = [](int kind, const Branch& branch) {
        Gesture one;
        one.kind = kind;
        one.name = branch.id;
        return one;
    };
    // Ouvre ou referme la branche d'une ligne. Le repère était dans ce qu'on referme : il vient sur elle.
    const auto turn = [&](std::ptrdiff_t k, bool open) {
        if (k < 0 || k >= count() || lineAt(k).b->items.empty() || lineAt(k).open == open) return;
        const Branch& branch = *lineAt(k).b;
        t.turned[branch.id] = open;
        noteDoing(st, s, {named(open ? kEventOpen : kEventFold, branch)});
        std::vector<const Branch*> chain;
        if (!open && chainTo(branch.items, t.at, chain)) t.at = branch.id;
        unfold();
        measure();
        st.frames = 3;
    };

    if (live) st.stops.push_back({s.key, s.tab, false});
    // Le clavier arrive sur l'arbre : le repère est sur la branche choisie, si on la voit, sinon sur la première.
    const auto arrive = [&] {
        if (lineOf(t.at) < 0 && count() > 0) t.at = lineAt((std::max)(std::ptrdiff_t{0}, lineOf(chosen))).b->id;
    };
    if (live && st.focus == s.key && !t.focused) arrive();
    if (live && st.focus == s.key && !st.dialogShown && !st.popup) {
        wantLetters(a, static_cast<float>(rowH));
        const ImGuiIO& io = ImGui::GetIO();
        const auto pressed = [](ImGuiKey k) { return ImGui::IsKeyPressed(k); };
        const auto go = [&](std::ptrdiff_t k) { choose((std::max)(std::ptrdiff_t{0}, (std::min)(k, count() - 1))); };
        const std::ptrdiff_t at = lineOf(t.at);
        const std::ptrdiff_t page = (std::max)(std::ptrdiff_t{1}, static_cast<std::ptrdiff_t>(ch / rowH) - 1);
        const bool mod = (io.KeyCtrl && !io.KeyAlt) || io.KeySuper || (io.KeyAlt && !io.KeyCtrl);
        if (count() == 0) {
            // il n'a rien à montrer
        } else if (pressed(ImGuiKey_Home)) go(0);
        else if (pressed(ImGuiKey_End)) go(count() - 1);
        else if (mod) {
            // Avec Ctrl ou Alt, les autres touches ne sont pas à lui.
        } else if (pressed(ImGuiKey_DownArrow)) go(at + 1);
        else if (pressed(ImGuiKey_UpArrow)) go(at < 0 ? 0 : at - 1);
        else if (pressed(ImGuiKey_PageDown)) go(at + page);
        else if (pressed(ImGuiKey_PageUp)) go(at - page);
        else if (pressed(ImGuiKey_RightArrow)) {
            if (at < 0) go(0);
            else if (!lineAt(at).b->items.empty() && !lineAt(at).open) turn(at, true);
            else if (lineAt(at).open) go(at + 1);
        } else if (pressed(ImGuiKey_LeftArrow)) {
            if (at >= 0 && lineAt(at).open) turn(at, false);
            else if (at >= 0 && lineAt(at).parent >= 0) go(lineAt(at).parent);
        } else if (pressed(ImGuiKey_Enter) || pressed(ImGuiKey_KeypadEnter) || (pressed(ImGuiKey_Space) && !typing(st))) go(at);
        else {
            if (std::find(io.InputQueueCharacters.begin(), io.InputQueueCharacters.end(), static_cast<ImWchar>('*')) != io.InputQueueCharacters.end()) {
                // Toutes ses voisines, ouvertes.
                const std::ptrdiff_t parent = at >= 0 ? lineAt(at).parent : -1;
                std::vector<Gesture> opened;
                for (const TreeLine& line : lines) {
                    if (line.parent != parent || line.b->items.empty()) continue;
                    if (!line.open) opened.push_back(named(kEventOpen, *line.b));
                    t.turned[line.b->id] = true;
                }
                noteDoing(st, s, std::move(opened));
                unfold();
                measure();
                st.frames = 3;
            }
            // Des lettres : la branche dont le titre commence par elles.
            typeAhead(st, count(), at, [&](std::ptrdiff_t k) { return lineAt(k).b->title; }, choose, '*');
        }
    }

    // --- Une image ---

    ImGui::SetCursorScreenPos(a);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_ChildBorderSize, 0.0f);
    ImGui::PushStyleColor(ImGuiCol_ChildBg, IM_COL32(0, 0, 0, 0));
    pushScrollStyle(g);
    ImGui::SetNextWindowContentSize({(std::max)(wide, cw), tall});
    if (scrolled) ImGui::SetNextWindowScroll({t.sx, t.sy});
    scrolled = false;
    ImGuiWindowFlags flags = ImGuiWindowFlags_NoSavedSettings | (live ? 0 : ImGuiWindowFlags_NoInputs) | (barX || barY ? 0 : ImGuiWindowFlags_NoScrollbar);
    if (barX) flags |= ImGuiWindowFlags_AlwaysHorizontalScrollbar;
    if (barY) flags |= ImGuiWindowFlags_AlwaysVerticalScrollbar;
    if (ImGui::BeginChild(("##arbre/" + s.key).c_str(), {b.x - a.x, b.y - a.y}, ImGuiChildFlags_None, flags)) {
        if (ImGui::IsWindowAppearing()) scrolled = true;   // il se montre, ou se remontre : son défilement est celui qu'il avait
        else {
            t.sx = ImGui::GetScrollX();
            t.sy = ImGui::GetScrollY();
        }
        ImDrawList* dl = ImGui::GetWindowDrawList();
        const ImVec2 mouse = ImGui::GetIO().MousePos;
        // La ligne sous le pointeur, et s'il est sur le repère qui l'ouvre.
        const auto under = [&](bool& mark) {
            const std::ptrdiff_t k = static_cast<std::ptrdiff_t>(std::floor((mouse.y - a.y + t.sy) / rowH));
            mark = false;
            if (k < 0 || k >= count()) return std::ptrdiff_t{-1};
            const float mx = mouse.x - a.x + t.sx - markX(k);
            const float my = mouse.y - a.y + t.sy - top(k) - static_cast<float>(rowH / 2);
            mark = !lineAt(k).b->items.empty() && mx >= 0 && mx < 16 * g.k && std::abs(my) <= 8 * g.k;
            return k;
        };
        ImGui::SetCursorScreenPos(a);
        ImGui::InvisibleButton("##branches", {cw, ch});
        std::ptrdiff_t hot = -1;
        bool mark = false;
        if (live) {
            if (ImGui::IsItemActivated()) {
                st.clickTaken = true;
                if (st.focus != s.key) arrive();
                st.focusVisible = st.focus == s.key && st.focusVisible;
                st.focus = s.key;
                st.focusAsk.clear();
                st.focusAsked.clear();
                const std::ptrdiff_t k = under(mark);
                st.hintQuiet = s.key + "/" + std::to_string(k);
                t.armed = k >= 0 ? lineAt(k).b->id : std::string();
                t.armedMark = mark;
                t.panned = false;
                st.frames = 3;
            } else if (ImGui::IsItemActive() && touched()) {
                // Un doigt qui glisse fait défiler, et ne choisit rien.
                const ImVec2 moved = ImGui::GetIO().MouseDelta;
                t.panned = t.panned || ImGui::IsMouseDragging(0, 8 * g.k);
                if (t.panned && (moved.x != 0 || moved.y != 0)) {
                    t.armed.clear();
                    t.sx = (std::max)(0.0f, (std::min)(t.sx - moved.x, wide - cw));
                    t.sy = (std::max)(0.0f, (std::min)(t.sy - moved.y, tall - ch));
                    scrolled = true;
                    st.frames = 3;
                }
            }
            if (ImGui::IsItemDeactivated()) {
                const std::ptrdiff_t k = ImGui::IsItemHovered() ? under(mark) : -1;
                if (k >= 0 && !t.armed.empty() && lineAt(k).b->id == t.armed) {
                    const bool twice = ImGui::GetIO().MouseClickedLastCount[0] == 2;
                    if (mark && t.armedMark) turn(k, !lineAt(k).open);
                    else {
                        choose(k);
                        if (twice && !mark) turn(k, !lineAt(k).open);
                    }
                }
                t.armed.clear();
            }
            if (ImGui::IsItemHovered()) hot = under(mark);
            if (hot >= 0 && (mark || (s.control && !lineAt(hot).b->dimmed))) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
        }
        const Palette& on = g.written();
        const float size = g.size(face, css);
        const bool held = live && st.focus == s.key && st.focusVisible;
        const std::ptrdiff_t from0 = (std::max)(std::ptrdiff_t{0}, static_cast<std::ptrdiff_t>(t.sy / rowH) - 1);
        for (std::ptrdiff_t k = from0; k < count() && a.y + top(k) - t.sy < b.y; ++k) {
            const TreeLine& line = lineAt(k);
            const float y0 = a.y + top(k) - t.sy;
            const float y1 = a.y + top(k + 1) - t.sy;
            const float right = a.x + cw;
            if (line.b->id == chosen) fillInside(dl, a, b, in.radius, {a.x, y0}, {right, y1}, col(mix(tc, g.c->surface, 0.24f)));
            else if (k == hot) fillInside(dl, a, b, in.radius, {a.x, y0}, {right, y1}, col(mix(on.ink, g.c->surface, 0.06f)));
            const float mx = a.x - t.sx + markX(k);
            if (!line.b->items.empty()) {
                // Deux traits de 7 px, tournés vers la droite ; ouverte, vers le bas.
                const float at = std::floor(y0 + (y1 - y0) / 2 - 8 * g.k + 0.5f);
                const ImVec2 mid = line.open ? ImVec2(7.5f, 5.5f) : ImVec2(6.5f, 7.5f);
                const float turned = line.open ? 0.70710678f : -0.70710678f;
                ImVec2 points[3] = {{2.5f, -3.5f}, {2.5f, 2.5f}, {-3.5f, 2.5f}};
                for (ImVec2& q : points) q = {mx + (mid.x + 0.70710678f * q.x - turned * q.y) * g.k, at + (mid.y + turned * q.x + 0.70710678f * q.y) * g.k};
                dl->AddPolyline(points, 3, col(on.slate), 2 * g.k);
            }
            write(dl, face, size, {std::floor(mx + 16 * g.k + 0.5f), textTop(face, size, y0, y1 - y0)}, col(line.b->dimmed ? g.c->slate2 : on.ink), line.b->title.c_str(), line.b->title.c_str() + line.b->title.size());
            if (held && line.b->id == t.at) {
                const float d = g.T(2);
                const float end = a.x - t.sx + (std::max)(cw, std::ceil(widthOf(k)));
                const float start = a.x - t.sx;
                fillInside(dl, a, b, in.radius, {start, y0}, {end, y0 + d}, col(on.ink));
                fillInside(dl, a, b, in.radius, {start, y1 - d}, {end, y1}, col(on.ink));
                fillInside(dl, a, b, in.radius, {start, y0 + d}, {start + d, y1 - d}, col(on.ink));
                fillInside(dl, a, b, in.radius, {end - d, y0 + d}, {end, y1 - d}, col(on.ink));
            }
            if (st.watched) {
                const auto zone = [&](const std::string& name, ImVec4 z) {
                    z = {(std::max)(z.x, a.x), (std::max)(z.y, a.y), (std::min)(z.z, right), (std::min)(z.w, a.y + ch)};
                    if (z.z > z.x && z.w > z.y) st.zones[s.key + "/" + name] = z;
                };
                const std::string rank = std::to_string(k);
                zone(rank, {mx + 16 * g.k, y0, (std::min)(right, a.x - t.sx + widthOf(k)), y1});
                if (!line.b->items.empty()) zone(rank + "/repere", {mx, (y0 + y1) / 2 - 8 * g.k, mx + 16 * g.k, (y0 + y1) / 2 + 8 * g.k});
            }
        }
        if (lines.empty()) {
            const float noted = g.size(face, 12);
            write(dl, face, noted, {std::floor(a.x + 6 * g.k + 0.5f), textTop(face, noted, a.y + 2 * g.k, noteH - 4 * g.k)}, col(on.slate), "aucune branche");
        }
        // Une ligne plus étroite que son titre le dit en entier au passage de la souris.
        if (hot >= 0 && a.x - t.sx + widthOf(hot) - 8 * g.k > a.x + cw + 0.5f) hint(g, st, s.key + "/" + std::to_string(hot), lineAt(hot).b->title);
        if (scrolled) {
            ImGui::SetScrollX(t.sx);
            ImGui::SetScrollY(t.sy);
            st.frames = (std::max)(st.frames, 2);
        }
    }
    ImGui::EndChild();
    popScrollStyle();
    ImGui::PopStyleColor(1);
    ImGui::PopStyleVar(2);
    if (st.focus == s.key && st.focusVisible) focusRing(g, x, y, w, h, 2);
    t.focused = st.focus == s.key;
    if (!st.watched) return;
    // Pour les essais : ce qu'on lit de ses lignes, 500 au plus.
    std::string said;
    t.told = "[";
    for (std::ptrdiff_t k = 0; k < (std::min)(count(), std::ptrdiff_t{500}); ++k) {
        const TreeLine& line = lineAt(k);
        said += (k > 0 ? "\n" : "") + std::string(static_cast<std::size_t>(line.level - 1) * 2, ' ') + line.b->title;
        t.told += (k > 0 ? "," : "") + ("{\"id\":" + flrt::json_quoted(line.b->id)) + ",\"level\":" + std::to_string(line.level) + ",\"open\":" + (line.b->items.empty() ? "null" : line.open ? "true" : "false") + "}";
    }
    t.told += "]";
    st.said[s.key] = lines.empty() ? "aucune branche" : said;
}

// Ce qu'un essai lit d'un arbre : la branche que désigne le clavier, ses lignes, son défilement.
std::string treeState(const TreeView& t)
{
    return "{\"at\":" + flrt::json_quoted(t.at) + ",\"lines\":" + (t.told.empty() ? std::string("[]") : t.told) + ",\"scroll\":[" + jsNumber(std::floor(t.sx)) + "," + jsNumber(std::floor(t.sy)) + "]}";
}

// ----------------------------------------------------------------------------------------------------------------------
// L'explorateur de fichiers (web/js/files.js) : un dossier du disque, où l'on choisit un fichier, ou un dossier
// ----------------------------------------------------------------------------------------------------------------------
//
// En haut, le chemin du dossier, dont chaque étape se clique ; dessous, ses dossiers, puis ses fichiers, et à droite, si la largeur
// le permet, leur date et leur taille. Un clic choisit : la variable reçoit le chemin complet de la ligne. Un double clic, Entrée
// ouvrent un dossier ; Retour arrière remonte. Le chemin que le diagramme écrit y mène : son dossier s'ouvre, et sa ligne est celle
// qu'on voit choisie. Une seule chose y prend le clavier, la liste. Le dossier est relu toutes les deux secondes : un fichier que le
// programme vient d'écrire y paraît. Les fonctions qui suivent portent les noms qu'elles ont dans files.js.
struct FilesFrame {
    using For = FilesView::For;
    static constexpr double kAgain = 2;      // en secondes, d'une lecture à la suivante
    static constexpr double kLater = 10;     // … d'un dossier qui ne se lit pas

    const Ctx& g;
    State& st;
    const Spec& s;
    const Sink& sink;
    const JsonValue& props;
    FilesView& v;
    Part& p;
    const JsonValue* value;
    const fl::disk::Tools* const disk;
    const char sep;
    const bool live;                         // on peut s'en servir
    const bool folders;                      // on y choisit un dossier : ses fichiers ne se montrent pas
    const bool anywhere;                     // on peut sortir du dossier de départ
    const std::string root;                  // ce dossier, tel qu'on le règle
    const std::vector<fl::disk::Kind> kinds;
    const ImU32 tc;
    const Face face;
    const float css;
    const double rowH;                       // la hauteur d'une ligne, celle d'un tableur, en pixels de la fenêtre
    Inside in{};
    float barH = 0;
    std::ptrdiff_t chosen = -1;              // la ligne que la valeur nomme

    FilesFrame(const Ctx& g_, State& st_, const Spec& s_, const JsonValue* value_, const Sink& sink_)
        : g(g_), st(st_), s(s_), sink(sink_), props(*s_.props), v(st_.files[s_.key]), p(st_.parts[s_.key]), value(value_), disk(st_.desktop ? st_.desktop->disk : nullptr),
          sep(disk ? disk->sep : '/'), live(!g_.inert && !g_.leaving), folders(textOf(props, "pick") == "folder"), anywhere(flagOf(props, "above", true)),
          root(orElse(trimmed(textOf(props, "root")), ".")), kinds(disk ? disk->kindsOf(textOf(props, "files")) : std::vector<fl::disk::Kind>()),
          tc(typeColor(*g_.c, st_.vue.types, s_.type)), face(lettered(g_, g_.regular)), css(sizedOr(g_, 13)), rowH(tableRow(props) * g_.k)
    {
    }

    // --- Le dossier ---

    std::ptrdiff_t count() const { return static_cast<std::ptrdiff_t>(v.rows.size()); }
    const fl::disk::Entry& entry(std::ptrdiff_t k) const { return v.listing.entries[v.rows[static_cast<std::size_t>(k)]]; }
    std::ptrdiff_t rowOf(const std::string& name) const
    {
        for (std::ptrdiff_t k = 0; !name.empty() && k < count(); ++k)
            if (entry(k).name == name) return k;
        return -1;
    }
    std::ptrdiff_t chosenRow() const
    {
        const std::string folder = foldedPath(pathIn(v.listing.path, std::string(), sep), sep);
        const std::string named = foldedPath(v.named, sep);
        if (named.empty() || named.compare(0, folder.size(), folder) != 0) return -1;
        for (std::ptrdiff_t k = 0; k < count(); ++k)
            if (entry(k).folder == folders && foldedPath(entry(k).name, sep) == named.substr(folder.size())) return k;
        return -1;
    }
    bool inside(const std::string& path) const { return anywhere || (!v.home.empty() && !path.empty() && within(path, v.home, sep)); }
    bool canRise() const
    {
        if (!v.seen || v.listing.top || v.listing.path.empty()) return false;
        return anywhere ? !v.listing.parent.empty() || sep == '\\' : !v.home.empty() && !samePath(v.listing.path, v.home, sep);
    }

    // Demande un dossier au disque, qui le lit dans un autre fil.
    void ask(For why, const std::string& path)
    {
        v.waiting = why;
        v.asked = Clock::now();
        const int number = ++v.asks;
        v.errand.ask([mail = v.mail, read = disk->list, path, number] {
            fl::disk::Listing said;
            try {
                said = read(path);
            } catch (const std::exception& e) {
                said.error = std::string("Le disque ne se lit pas : ") + e.what();
            }
            {
                const std::lock_guard<std::mutex> lock(mail->mu);
                mail->listing = std::move(said);
                mail->ask = number;
            }
            told();
        });
    }
    // Va dans un dossier ; row : la ligne où mettre le repère en y arrivant.
    void go(const std::string& path, const std::string& row = std::string())
    {
        v.row = row;
        ask(For::Go, path);
    }
    void rise()
    {
        if (!canRise()) return;
        const std::vector<Step> steps = crumbsOf(v.listing.path, sep);
        go(v.listing.parent, steps.empty() ? std::string() : steps.back().name);
    }

    // Va où mène la valeur : le dossier qui la contient. Un chemin qui ne mène nulle part, ou hors du dossier dont on ne sort pas,
    // laisse l'explorateur où il est. Rend vrai s'il a fallu demander ce dossier au disque.
    bool follow()
    {
        const std::string& said = v.followed;
        v.named = said.empty() ? said : straightPath(isAbsolute(said, sep) ? said : joinPath(disk->here(), said, sep), sep);
        if (v.named.empty()) return false;
        const std::string parent = parentOf(v.named, sep);
        const bool held = !parent.empty() && inside(parent);
        if (!held && !(folders && inside(v.named))) return false;
        const std::string to = held ? parent : v.named;
        if (v.seen && !v.lost && samePath(v.listing.path, to, sep)) {
            v.leads = true;
            return false;
        }
        v.row.clear();
        v.led = held ? baseName(v.named) : std::string();
        ask(For::Follow, to);
        return true;
    }

    // Montre ce dossier. moved : on y arrive ; sinon il est relu, et l'on reste où l'on en était.
    void take(fl::disk::Listing next, bool moved)
    {
        v.listing = std::move(next);
        v.seen = true;
        v.lost = false;
        v.trouble.clear();
        v.rows.clear();
        for (std::size_t k = 0; k < v.listing.entries.size(); ++k) {
            const fl::disk::Entry& e = v.listing.entries[k];
            if (e.folder || (!folders && disk->fits(e.name, kinds))) v.rows.push_back(k);
        }
        if (!moved) return;
        const std::ptrdiff_t k = chosenRow();
        v.at = !v.row.empty() ? v.row : k >= 0 ? entry(k).name : std::string();
        v.sy = 0;
        v.reveal = true;
    }
    void showFirst()
    {
        v.row.clear();
        if (v.first.error.empty()) {
            take(v.first, true);
            return;
        }
        v.trouble = v.first.error;
        v.listing = fl::disk::Listing();
        v.listing.path = root == "." ? std::string() : root;
        v.rows.clear();
        v.seen = v.lost = true;
    }

    // Ce que le disque a répondu à la dernière demande.
    void answer()
    {
        fl::disk::Listing next;
        {
            const std::lock_guard<std::mutex> lock(v.mail->mu);
            if (v.waiting == For::Nothing || v.mail->ask != v.asks) return;
            next = std::move(v.mail->listing);
            v.mail->ask = 0;
        }
        const For why = v.waiting;
        const bool ok = next.error.empty();
        v.waiting = For::Nothing;
        v.again = Clock::now() + std::chrono::milliseconds(static_cast<long long>((ok ? kAgain : kLater) * 1000));
        if (why == For::Start) {
            v.started = true;
            v.home = ok ? next.path : std::string();
            v.first = std::move(next);
            if (follow()) return;
            // Ses réglages viennent de changer : il reste dans le dossier qu'il montrait, s'il le peut encore.
            if (v.seen && !v.lost && inside(v.listing.path)) go(v.listing.path, v.at);
            else if (!v.seen || v.lost || !inside(v.listing.path)) showFirst();
        } else if (why == For::Again) {
            if (!ok || (!v.lost && next.stamp == v.listing.stamp)) return;   // ce qu'on voit reste
            const bool found = v.lost;                                       // le dossier de départ est là, à présent
            if (found) v.home = next.path;
            take(std::move(next), found);
            if (found) follow();
        } else if (ok) {
            if (why == For::Follow && !v.led.empty()) v.named = pathIn(next.path, v.led, sep);   // le disque peut nommer ce dossier autrement : « Mesures. »
            take(std::move(next), true);
        } else if (!v.seen || v.lost) showFirst();
        else if (why == For::Go) v.trouble = next.error;   // on reste où l'on était
    }

    // Ce qui a changé depuis l'image d'avant : ses réglages, la valeur, ce que le disque a dit ; et l'heure de relire.
    void keep()
    {
        const std::string from = root + "\n" + (anywhere ? "1" : "0") + (folders ? "1" : "0") + textOf(props, "files");
        if (v.from != from) {
            v.from = from;
            v.started = false;
            ask(For::Start, root);
        }
        const std::string said = value && value->kind == JsonKind::String ? value->text : std::string();
        if (said != v.followed) {
            v.followed = said;
            v.named.clear();
            if (v.started) follow();
        }
        answer();
        if (v.waiting != For::Nothing) return;
        const double left = std::chrono::duration<double>(v.again - Clock::now()).count();
        if (left > 0) redrawIn(st, left);
        else ask(For::Again, v.lost ? root : v.listing.path);
    }

    // --- Ce qu'on y fait ---

    // Le repère va sur cette ligne, et la valeur en prend le chemin si c'est ce qu'on choisit.
    void choose(std::ptrdiff_t k)
    {
        if (k < 0 || k >= count()) return;
        v.at = entry(k).name;
        v.reveal = true;
        st.frames = 3;
        if (!s.control || !live || entry(k).folder != folders) return;
        const std::string path = pathIn(v.listing.path, v.at, sep);
        if (path == v.followed) return;
        v.followed = v.named = path;
        chosen = k;
        sayTo(st, p, sink, flrt::json_quoted(path));
    }
    void enter(std::ptrdiff_t k)
    {
        if (k >= 0 && k < count() && entry(k).folder) go(pathIn(v.listing.path, entry(k).name, sep));
    }

    // Le clavier arrive sur la liste : le repère est sur la ligne choisie, si on la voit, sinon sur la première.
    void arrive()
    {
        if (count() > 0 && rowOf(v.at) < 0) v.at = entry((std::max)(std::ptrdiff_t{0}, chosen)).name;
    }

    // visible : la hauteur de ce qu'on voit de la liste.
    void keys(float visible)
    {
        const ImGuiIO& io = ImGui::GetIO();
        const auto pressed = [](ImGuiKey k) { return ImGui::IsKeyPressed(k); };
        const std::ptrdiff_t at = rowOf(v.at);
        const std::ptrdiff_t page = (std::max)(std::ptrdiff_t{1}, static_cast<std::ptrdiff_t>(visible / rowH) - 1);
        const auto to = [&](std::ptrdiff_t k) { choose((std::max)(std::ptrdiff_t{0}, (std::min)(k, count() - 1))); };
        const bool alt = io.KeyAlt && !io.KeyCtrl;
        if (pressed(ImGuiKey_Backspace) || (alt && pressed(ImGuiKey_UpArrow))) rise();
        else if ((io.KeyCtrl && !io.KeyAlt) || io.KeySuper || alt) {
            // Avec Ctrl ou Alt, les autres touches ne sont pas à lui.
        } else if (pressed(ImGuiKey_DownArrow)) to(at + 1);
        else if (pressed(ImGuiKey_UpArrow)) to(at < 0 ? 0 : at - 1);
        else if (pressed(ImGuiKey_PageDown)) to(at + page);
        else if (pressed(ImGuiKey_PageUp)) to(at - page);
        else if (pressed(ImGuiKey_Home)) to(0);
        else if (pressed(ImGuiKey_End)) to(count() - 1);
        else if (pressed(ImGuiKey_Enter) || pressed(ImGuiKey_KeypadEnter)) enter(at);
        else typeAhead(st, count(), at, [&](std::ptrdiff_t k) { return entry(k).name; }, [&](std::ptrdiff_t k) { choose(k); });
    }

    // --- Ce qu'on voit ---

    // Le chemin du dossier, en haut : le bouton qui remonte, puis ses étapes. Trop long, il montre sa fin.
    void bar()
    {
        const Palette& on = g.written();
        const float line = g.T(1);
        const ImU32 back = mix(tc, g.c->surface, 0.13f);
        const ImU32 lit = mix(on.ink, back, 0.10f);
        const ImVec2 a = in.a;
        const float right = in.b.x;
        const float bottom = (std::min)(in.b.y, a.y + barH - line);
        fillInside(g.dl, a, in.b, in.radius, a, {right, bottom}, col(back));
        fillInside(g.dl, a, in.b, in.radius, {a.x, bottom}, {right, bottom + line}, col(tc));
        const auto zone = [&](const std::string& name, float x0, float y0, float x1, float y1) {
            return hotZone(g, st, s.key + name, (x0 - g.o.x) / g.k, (y0 - g.o.y) / g.k, (x1 - x0) / g.k, (y1 - y0) / g.k, 0, false);
        };
        const float left = a.x + std::floor(28 * g.k + 0.5f);
        const bool rises = canRise();
        if (rises) {
            const Touch t = zone("/haut", a.x, a.y, left, bottom);
            if (t.hovered) {
                fillInside(g.dl, a, in.b, in.radius, a, {left, bottom}, col(lit));
                hint(g, st, s.key + "/haut", "Dossier parent (Retour arrière)");
            }
            if (t.clicked) rise();
        }
        sign(g.dl, g.k, {std::floor(a.x + (left - a.x) / 2 - 8 * g.k + 0.5f), std::floor((a.y + bottom) / 2 - 8 * g.k + 0.5f)}, Sign::Up, col(rises ? on.ink : mix(on.ink, back, 0.35f)));
        if (!v.seen) return;
        const std::vector<Step> steps = stepsOf(v.listing.path, sep, anywhere ? std::string() : v.home);
        const Face strong = lettered(g, g.bold);
        const std::string cut = "›";
        const float cutW = textWidth(g, face, css, cut) * g.k;
        std::vector<float> wide;
        float whole = 0;
        for (std::size_t k = 0; k < steps.size(); ++k) {
            wide.push_back((textWidth(g, k + 1 == steps.size() ? strong : face, css, steps[k].name) + 8) * g.k);
            whole += wide.back() + (k ? cutW : 0);
        }
        const float end = right - 6 * g.k;
        const float tall = std::floor((normalLine(face, css) + 2) * g.k + 0.5f);
        const float top = std::floor((a.y + bottom - tall) / 2 + 0.5f);
        float x = left - (std::max)(0.0f, whole - (end - left));
        g.dl->PushClipRect({left, a.y}, {end, bottom}, true);
        for (std::size_t k = 0; k < steps.size(); ++k) {
            const auto put = [&](const Face& f, float px, ImU32 ink, const std::string& said) {
                const float size = g.size(f, css);
                write(g.dl, f, size, {std::floor(px + 0.5f), textTop(f, size, top, tall)}, col(ink), said.c_str(), said.c_str() + said.size());
            };
            if (k) {
                put(face, x, on.slate, cut);
                x += cutW;
            }
            const bool here = k + 1 == steps.size();
            const float x0 = (std::max)(x, left);
            const float x1 = (std::min)(x + wide[k], end);
            if (!here && x1 > x0 + 1) {
                const std::string name = "/etape/" + std::to_string(k);
                const Touch t = zone(name, x0, top, x1, top + tall);
                if (t.hovered) {
                    g.dl->AddRectFilled({x0, top}, {x1, top + tall}, col(lit));
                    hint(g, st, s.key + name, orElse(steps[k].path, steps[k].name));
                }
                if (t.clicked) go(steps[k].path, steps[k + 1].name);
            }
            put(here ? strong : face, x + 4 * g.k, on.ink, steps[k].name);
            x += wide[k];
        }
        g.dl->PopClipRect();
    }

    // Ce que dit la liste, quand elle n'a rien à montrer, ou pas tout.
    std::string noteOf() const
    {
        if (!v.trouble.empty()) return v.trouble;
        if (v.listing.truncated) return "Ce dossier est trop grand : tous ses fichiers ne sont pas là.";
        if (!v.seen || count() > 0) return std::string();
        if (folders) return "aucun dossier";
        const bool others = std::any_of(v.listing.entries.begin(), v.listing.entries.end(), [](const fl::disk::Entry& e) { return !e.folder; });
        return !kinds.empty() && others ? "aucun fichier de cette sorte" : "dossier vide";
    }

    void list()
    {
        const Palette& on = g.written();
        const ImVec2 a{in.a.x, in.a.y + barH};
        const ImVec2 b = in.b;
        if (b.x - a.x < 4 || b.y - a.y < 4) return;
        st.zones[s.key] = ImVec4(a.x, a.y, b.x, b.y);
        const float ch = b.y - a.y;
        const float size = g.size(face, css);
        const float noted = g.size(face, 12);
        const float noteLine = std::floor(normalLine(face, 12) * g.k + 0.5f);
        const float line = g.T(1);
        const auto top = [&](std::ptrdiff_t k) { return static_cast<float>(std::floor(static_cast<double>(k) * rowH + 0.5)); };

        // Sa note, sous ses lignes ; un refus du disque reste en vue, au bas de la liste.
        const std::string note = noteOf();
        const bool trouble = !v.trouble.empty();
        std::vector<std::string> said;
        float noteH = 0;
        float tall = 0;
        float cw = b.x - a.x;
        bool barY = false;
        for (int pass = 0; pass < 2; ++pass) {
            cw = (std::max)(1.0f, b.x - a.x - (barY ? std::floor(11 * g.k) : 0.0f));
            said = note.empty() ? std::vector<std::string>() : wrapped(g, face, 12, note, cw / g.k - 12);
            noteH = note.empty() ? 0.0f : std::floor(4 * g.k + 0.5f) + noteLine * static_cast<float>(said.size()) + (trouble ? line : 0.0f);
            tall = top(count()) + noteH;
            if (barY || tall <= ch) break;
            barY = true;
        }
        if (v.k > 0 && v.k != g.k) v.sy *= g.k / v.k;
        v.k = g.k;

        // --- Le clavier ---

        if (live) st.stops.push_back({s.key, s.tab, false});
        if (live && st.focus == s.key && !v.focused) arrive();
        if (live && st.focus == s.key && !st.dialogShown && !st.popup) {
            wantLetters(a, static_cast<float>(rowH));
            keys(ch);
        }
        bool scrolled = false;
        const auto show = [&] {
            const std::ptrdiff_t k = v.leads ? chosen : v.reveal ? rowOf(v.at) : -1;
            const float was = v.sy;
            if (k >= 0 && top(k) < v.sy) v.sy = top(k);
            else if (k >= 0 && top(k + 1) > v.sy + ch) v.sy = top(k + 1) - ch;
            v.sy = (std::max)(0.0f, (std::min)(v.sy, tall - ch));
            scrolled = scrolled || v.reveal || v.leads || v.sy != was;
            v.reveal = v.leads = false;
        };
        show();

        // --- Une image ---

        ImGui::SetCursorScreenPos(a);
        ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
        ImGui::PushStyleVar(ImGuiStyleVar_ChildBorderSize, 0.0f);
        ImGui::PushStyleColor(ImGuiCol_ChildBg, IM_COL32(0, 0, 0, 0));
        pushScrollStyle(g);
        ImGui::SetNextWindowContentSize({cw, tall});
        if (scrolled) ImGui::SetNextWindowScroll({0, v.sy});
        scrolled = false;
        ImGuiWindowFlags flags = ImGuiWindowFlags_NoSavedSettings | (live ? 0 : ImGuiWindowFlags_NoInputs) | (barY ? ImGuiWindowFlags_AlwaysVerticalScrollbar : ImGuiWindowFlags_NoScrollbar);
        if (ImGui::BeginChild(("##fichiers/" + s.key).c_str(), {b.x - a.x, b.y - a.y}, ImGuiChildFlags_None, flags)) {
            if (ImGui::IsWindowAppearing()) scrolled = true;   // il se montre, ou se remontre : son défilement est celui qu'il avait
            else v.sy = ImGui::GetScrollY();
            ImDrawList* dl = ImGui::GetWindowDrawList();
            const auto under = [&] {
                const std::ptrdiff_t k = static_cast<std::ptrdiff_t>(std::floor((ImGui::GetIO().MousePos.y - a.y + v.sy) / rowH));
                return k >= 0 && k < count() ? k : std::ptrdiff_t{-1};
            };
            ImGui::SetCursorScreenPos(a);
            ImGui::InvisibleButton("##lignes", {cw, ch});
            std::ptrdiff_t hot = -1;
            if (live) {
                if (ImGui::IsItemActivated()) {
                    st.clickTaken = true;
                    st.focusVisible = st.focus == s.key && st.focusVisible;
                    st.focus = s.key;
                    st.focusAsk.clear();
                    st.focusAsked.clear();
                    const std::ptrdiff_t k = under();
                    st.hintQuiet = s.key + "/" + std::to_string(k);
                    v.armed = k >= 0 ? entry(k).name : std::string();
                    v.panned = false;
                    st.frames = 3;
                } else if (ImGui::IsItemActive() && touched()) {
                    // Un doigt qui glisse fait défiler, et ne choisit rien.
                    const float moved = ImGui::GetIO().MouseDelta.y;
                    v.panned = v.panned || ImGui::IsMouseDragging(0, 8 * g.k);
                    if (v.panned && moved != 0) {
                        v.armed.clear();
                        v.sy = (std::max)(0.0f, (std::min)(v.sy - moved, tall - ch));
                        scrolled = true;
                        st.frames = 3;
                    }
                }
                if (ImGui::IsItemDeactivated()) {
                    const std::ptrdiff_t k = ImGui::IsItemHovered() ? under() : -1;
                    if (k >= 0 && !v.armed.empty() && entry(k).name == v.armed) {
                        choose(k);
                        if (ImGui::GetIO().MouseClickedLastCount[0] == 2) enter(k);
                    }
                    v.armed.clear();
                }
                if (ImGui::IsItemHovered()) hot = under();
                // Le disque tarde : le pointeur le dit, passé un instant.
                const double waited = v.waiting == For::Nothing || v.waiting == For::Again ? 0 : std::chrono::duration<double>(Clock::now() - v.asked).count();
                if (waited > 0 && waited < 0.2) redrawIn(st, 0.2 - waited);
                if (ImGui::IsItemHovered() && waited >= 0.2) ImGui::SetMouseCursor(ImGuiMouseCursor_Progress);
                else if (hot >= 0 && s.control) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
            }

            // Les colonnes : ce que la largeur laisse voir à droite des noms (files.js, columnsFor).
            const float letters = cw / g.k / css;
            const bool detailed = flagOf(props, "details", true);
            const bool sizes = detailed && letters >= 17;
            const bool dates = detailed && letters >= 25;
            const float sizeRight = a.x + cw - 8 * g.k;
            const float dateRight = sizeRight - (6 * css + 6) * g.k;
            const float nameX = a.x + 28 * g.k;
            const float nameW = ((dates ? dateRight - (9 * css + 6) * g.k : sizes ? dateRight : sizeRight) - nameX) / g.k;
            const auto put = [&](const std::string& what, float x, float y0, float y1, ImU32 ink, bool toRight) {
                if (what.empty()) return;
                const float px = toRight ? x - textWidth(g, face, css, what) * g.k : x;
                write(dl, face, size, {std::floor(px + 0.5f), textTop(face, size, y0, y1 - y0)}, col(ink), what.c_str(), what.c_str() + what.size());
            };
            const bool held = live && st.focus == s.key && st.focusVisible;
            const ImU32 inkSign = col(on.ink);
            const ImU32 fillSign = col((g.c->ledAmber & 0x00FFFFFFu) | 0x73000000u);   // 45 % d'opacité
            for (std::ptrdiff_t k = (std::max)(std::ptrdiff_t{0}, static_cast<std::ptrdiff_t>(v.sy / rowH) - 1); k < count() && a.y + top(k) - v.sy < b.y; ++k) {
                const fl::disk::Entry& e = entry(k);
                const float y0 = a.y + top(k) - v.sy;
                const float y1 = a.y + top(k + 1) - v.sy;
                const float right = a.x + cw;
                if (k == chosen) fillInside(dl, in.a, b, in.radius, {a.x, y0}, {right, y1}, col(mix(tc, g.c->surface, 0.24f)));
                else if (k == hot) fillInside(dl, in.a, b, in.radius, {a.x, y0}, {right, y1}, col(mix(on.ink, g.c->surface, 0.06f)));
                const Sign which = !e.folder ? Sign::File : v.listing.path.empty() ? Sign::Drive : Sign::Folder;
                sign(dl, g.k, {std::floor(a.x + 6 * g.k + 0.5f), std::floor((y0 + y1) / 2 - 8 * g.k + 0.5f)}, which, inkSign, e.folder ? fillSign : 0);
                const std::string shown = fitted(g, face, css, e.name, (std::max)(1.0f, nameW));
                put(shown, nameX, y0, y1, on.ink, false);
                if (dates) put(dateText(e.time), dateRight, y0, y1, on.slate, true);
                if (sizes && !e.folder) put(sizeText(e.size), sizeRight, y0, y1, on.slate, true);
                if (held && e.name == v.at) {
                    const float d = g.T(2);
                    const ImU32 ring = col(on.ink);
                    fillInside(dl, in.a, b, in.radius, {a.x, y0}, {right, y0 + d}, ring);
                    fillInside(dl, in.a, b, in.radius, {a.x, y1 - d}, {right, y1}, ring);
                    fillInside(dl, in.a, b, in.radius, {a.x, y0 + d}, {a.x + d, y1 - d}, ring);
                    fillInside(dl, in.a, b, in.radius, {right - d, y0 + d}, {right, y1 - d}, ring);
                }
                if (k == hot && shown != e.name) hint(g, st, s.key + "/" + std::to_string(k), e.name);   // un nom coupé se lit en entier
                if (st.watched) {
                    const ImVec4 z{a.x, (std::max)(y0, a.y), right, (std::min)(y1, b.y)};
                    if (z.w > z.y) st.zones[s.key + "/" + std::to_string(k)] = z;
                }
            }
            if (!said.empty()) {
                float y = a.y + top(count()) - v.sy;
                if (trouble) {
                    y = (std::min)(y, b.y - noteH);
                    fillInside(dl, in.a, b, in.radius, {a.x, y}, {a.x + cw, y + noteH}, col(g.c->invalid));
                    fillInside(dl, in.a, b, in.radius, {a.x, y}, {a.x + cw, y + line}, col(g.c->err));
                    y += line;
                }
                for (std::size_t k = 0; k < said.size(); ++k)
                    write(dl, face, noted, {std::floor(a.x + 6 * g.k + 0.5f), textTop(face, noted, y + std::floor(2 * g.k + 0.5f) + noteLine * static_cast<float>(k), noteLine)}, col(trouble ? g.c->errText : on.slate),
                          said[k].c_str(), said[k].c_str() + said[k].size());
            }
            if (st.watched) tell(sizes, dates, note);
            if (scrolled) {
                ImGui::SetScrollY(v.sy);
                st.frames = (std::max)(st.frames, 2);
            }
        }
        ImGui::EndChild();
        popScrollStyle();
        ImGui::PopStyleColor(1);
        ImGui::PopStyleVar(2);
    }

    // Pour les essais : ce qu'on lit de lui ; ses lignes, 500 au plus.
    void tell(bool sizes, bool dates, const std::string& note)
    {
        const auto quoted = [](const std::string& text) { return flrt::json_quoted(text); };
        std::string said;
        std::string rows;
        for (std::ptrdiff_t k = 0; k < (std::min)(count(), std::ptrdiff_t{500}); ++k) {
            const fl::disk::Entry& e = entry(k);
            said += (k ? "\n" : "") + e.name;
            rows += (k ? "," : "") + ("[" + quoted(e.name)) + "," + (e.folder ? "true" : "false") + "," + quoted(dates ? dateText(e.time) : std::string()) + "," + quoted(sizes && !e.folder ? sizeText(e.size) : std::string()) + "]";
        }
        std::string steps;
        if (v.seen)
            for (const Step& step : stepsOf(v.listing.path, sep, anywhere ? std::string() : v.home)) steps += (steps.empty() ? "" : ",") + quoted(step.name);
        v.told = "{\"folder\":" + quoted(v.listing.path) + ",\"steps\":[" + steps + "],\"rows\":[" + rows + "],\"at\":" + quoted(v.at) + ",\"chosen\":" + (chosen < 0 ? std::string("null") : quoted(entry(chosen).name)) +
                 ",\"rises\":" + (canRise() ? "true" : "false") + ",\"note\":" + quoted(note) + ",\"trouble\":" + (v.trouble.empty() ? "false" : "true") + ",\"scroll\":" + jsNumber(std::floor(v.sy)) + "}";
        st.said[s.key] = said.empty() ? note : said;
    }

    void run(float x, float y, float w, float h)
    {
        const float bw = edgeWidth(g, s.control ? 2.0f : 1.0f);
        box(g, x, y, w, h, g.c->surface, p.refusal.empty() ? edgeOf(g, tc) : g.c->err, bw, roundOf(g));
        in = insideOf(g, x, y, w, h, bw);
        if (!live && st.focus == s.key) st.focus.clear();
        if (!disk) return;   // l'outil le donne à tout programme qui a cet élément (codegen.cpp)
        keep();
        chosen = chosenRow();
        barH = static_cast<float>(std::floor(rowH + 6 * g.k + 0.5));
        if (in.b.x - in.a.x < 4 || in.b.y - in.a.y < 4) return;
        bar();
        list();
        if (st.focus == s.key && st.focusVisible) focusRing(g, x, y, w, h, 2);
        v.focused = st.focus == s.key;
    }
};

// --- Une image du programme ---------------------------------------------------------------------------------------------

// Ôte ses couleurs à une image de count pixels (filter: grayscale(1)).
void fade(std::uint8_t* rgba, std::size_t count)
{
    for (std::size_t k = 0; k < count; ++k) {
        std::uint8_t* p = rgba + k * 4;
        const float light = 0.2126f * static_cast<float>(p[0]) + 0.7152f * static_cast<float>(p[1]) + 0.0722f * static_cast<float>(p[2]);
        p[0] = p[1] = p[2] = static_cast<std::uint8_t>((std::min)(255.0f, light + 0.5f));
    }
}

// Une texture de cette taille, à ces couleurs ; nulle si la carte graphique la refuse.
SDL_Texture* textureOf(SDL_Renderer* renderer, const std::uint8_t* rgba, int w, int h)
{
    SDL_Texture* texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STATIC, w, h);
    if (!texture) return nullptr;
    SDL_UpdateTexture(texture, nullptr, rgba, w * 4);
    SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND);
    SDL_SetTextureScaleMode(texture, SDL_SCALEMODE_LINEAR);
    return texture;
}

// L'image que montre cet élément, prête à dessiner. enough : de combien on peut la réduire sans que cela se voie ; la carte
// graphique peut en demander plus, qui a sa plus grande taille. Refaite quand elle change ; quand son cadre a grandi.
const Canvas& canvasOf(State& st, const std::string& key, const Picture& picture, int enough)
{
    Canvas& c = st.canvases[key];
    const Sint64 most = SDL_GetNumberProperty(SDL_GetRendererProperties(st.renderer), SDL_PROP_RENDERER_MAX_TEXTURE_SIZE_NUMBER, 0);
    int by = (std::max)(1, enough);
    if (most > 0) by = (std::max)(by, static_cast<int>(((std::max)(picture.width, picture.height) + most - 1) / most));
    const bool grey = drawTone.grey;
    if (c.of == picture.pixels && c.by > 0 && c.by <= by && c.grey == grey) return c;
    Picture shown = reduced(picture, by);
    if (grey) {
        const std::size_t count = static_cast<std::size_t>(shown.width) * static_cast<std::size_t>(shown.height);
        const auto copy = std::make_shared<std::vector<std::uint8_t>>(shown.pixels.get(), shown.pixels.get() + count * 4);
        fade(copy->data(), count);
        shown.pixels = std::shared_ptr<const std::uint8_t>(copy, copy->data());
    }
    if (c.texture && c.w == shown.width && c.h == shown.height) SDL_UpdateTexture(c.texture, nullptr, shown.pixels.get(), shown.width * 4);   // une image de plus, comme la précédente
    else {
        if (c.texture) SDL_DestroyTexture(c.texture);
        c.texture = textureOf(st.renderer, shown.pixels.get(), shown.width, shown.height);
    }
    c.w = shown.width;
    c.h = shown.height;
    c.of = picture.pixels;
    c.by = by;
    c.grey = grey;
    ++c.made;
    return c;
}

// Une texture qui couvre le rectangle [a, b], vue par la fenêtre [from, to], dont les coins sont arrondis.
void drawThrough(ImDrawList* dl, SDL_Texture* texture, ImVec2 a, ImVec2 b, ImVec2 from, ImVec2 to, float round, ImU32 tint)
{
    const ImVec2 lo{(std::max)(a.x, from.x), (std::max)(a.y, from.y)};
    const ImVec2 hi{(std::min)(b.x, to.x), (std::min)(b.y, to.y)};
    if (!(tint >> 24) || lo.x >= hi.x || lo.y >= hi.y) return;
    const ImTextureRef picture(static_cast<ImTextureID>(reinterpret_cast<std::uintptr_t>(texture)));
    const auto part = [&](ImVec2 p) { return ImVec2((p.x - a.x) / (b.x - a.x), (p.y - a.y) / (b.y - a.y)); };
    // Un coin de l'image que les arrondis laissent entier. Quatre : elle se pose telle quelle, ses bords nets.
    const auto whole = [&](float px, float py) {
        const float dx = (std::max)({from.x + round - px, px - (to.x - round), 0.0f});
        const float dy = (std::max)({from.y + round - py, py - (to.y - round), 0.0f});
        return dx * dx + dy * dy <= round * round;
    };
    if (round < 0.5f || (whole(lo.x, lo.y) && whole(hi.x, lo.y) && whole(lo.x, hi.y) && whole(hi.x, hi.y))) {
        dl->AddImage(picture, lo, hi, part(lo), part(hi), tint);
        return;
    }
    // Le contour de la fenêtre, coupé par les quatre bords de l'image.
    dl->PathRect(from, to, round);
    std::vector<ImVec2> outline(dl->_Path.begin(), dl->_Path.end());
    dl->PathClear();
    const auto cut = [&outline](bool across, float at, float side) {
        std::vector<ImVec2> kept;
        for (std::size_t k = 0; k < outline.size(); ++k) {
            const ImVec2 p = outline[k];
            const ImVec2 q = outline[(k + 1) % outline.size()];
            const float dp = ((across ? p.x : p.y) - at) * side;
            const float dq = ((across ? q.x : q.y) - at) * side;
            if (dp >= 0) kept.push_back(p);
            if ((dp > 0 && dq < 0) || (dp < 0 && dq > 0)) kept.push_back({p.x + (q.x - p.x) * dp / (dp - dq), p.y + (q.y - p.y) * dp / (dp - dq)});
        }
        outline = std::move(kept);
    };
    cut(true, a.x, 1);
    cut(true, b.x, -1);
    cut(false, a.y, 1);
    cut(false, b.y, -1);
    if (outline.size() < 3) return;
    dl->PushTexture(picture);
    const int first = dl->VtxBuffer.Size;
    dl->AddConvexPolyFilled(outline.data(), static_cast<int>(outline.size()), tint);
    ImGui::ShadeVertsLinearUV(dl, first, dl->VtxBuffer.Size, a, b, {0, 0}, {1, 1}, true);
    dl->PopTexture();
}

// La teinte d'une image : dans un conteneur grisé à plat, elle ne se pâlit pas couleur par couleur, elle se pose à 45 %.
ImU32 imageTint() { return drawTone.flat && !drawTone.mute ? ImGui::GetColorU32(IM_COL32_WHITE, kDimmed) : col(IM_COL32_WHITE); }

// L'image que porte une variable, dans son cadre (web/js/elements.js, pictureElement) : entière, sans la déformer ; ou comme on le
// demande (« fit »). Tant qu'il n'y en a pas, un dessin en tient la place.
void bodyPicture(const Ctx& g, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h)
{
    const JsonValue& props = *s.props;
    const std::string shown = shownText(st.vue.types, s.type, value, &props, s.base);
    const float bw = edgeWidth(g, 1);
    const float t = bw > 0 ? g.T(bw) : 0.0f;
    st.said[s.key] = shown;
    box(g, x, y, w, h, g.c->surface, 0, 0, roundOf(g));
    const ImVec2 from{g.X(x) + t, g.Y(y) + t};
    const ImVec2 to{g.X(x + w) - t, g.Y(y + h) - t};
    const float cw = to.x - from.x;
    const float ch = to.y - from.y;
    const auto found = s.item && !s.item->loose && s.item->v ? st.shown.find(s.item->v->id) : st.shown.end();
    const Picture none;
    const Picture& picture = found != st.shown.end() ? found->second.picture : none;
    SDL_Texture* texture = nullptr;
    if (cw > 0 && ch > 0 && picture.pixels && picture.width > 0 && picture.height > 0) {
        const std::string fit = textOf(props, "fit");
        const float pw = static_cast<float>(picture.width);
        const float ph = static_cast<float>(picture.height);
        ImVec2 size{cw, ch};
        float enough = 1;
        if (fit == "real") size = {pw * g.k, ph * g.k};
        else {
            const float across = cw / pw;
            const float down = ch / ph;
            const float scale = fit == "cover" ? (std::max)(across, down) : (std::min)(across, down);
            if (fit != "stretch") size = {pw * scale, ph * scale};
            enough = 1 / (fit == "cover" || fit == "stretch" ? (std::max)(across, down) : scale);
        }
        const Canvas& canvas = canvasOf(st, s.key, picture, enough >= 2 ? static_cast<int>((std::min)(enough, 100000.0f)) : 1);
        texture = canvas.texture;
        st.shapes[s.key] = "{\"by\":" + std::to_string(canvas.by) + ",\"made\":" + std::to_string(canvas.made) + "}";
        const ImVec2 a{std::floor(from.x + (cw - size.x) / 2 + 0.5f), std::floor(from.y + (ch - size.y) / 2 + 0.5f)};
        const ImVec2 b{std::floor(from.x + (cw + size.x) / 2 + 0.5f), std::floor(from.y + (ch + size.y) / 2 + 0.5f)};
        // Agrandie, elle se fond ; ou garde ses pixels nets : la façon de lire une texture se demande au rendu, pour elle seule.
        const ImGuiPlatformIO& io = ImGui::GetPlatformIO();
        const bool sharp = flagOf(props, "sharp", false) && io.DrawCallback_SetSamplerNearest && io.DrawCallback_SetSamplerLinear;
        if (sharp) g.dl->AddCallback(io.DrawCallback_SetSamplerNearest, nullptr);
        if (texture && b.x > a.x && b.y > a.y) drawThrough(g.dl, texture, a, b, from, to, (std::min)(roundOf(g, bw) * g.k, (std::min)(cw, ch) / 2), imageTint());
        if (sharp) g.dl->AddCallback(io.DrawCallback_SetSamplerLinear, nullptr);
    }
    if (!texture && cw > 0 && ch > 0) {
        // Un paysage : son cadre, une crête, un soleil ; de 32 × 24, et six dixièmes du cadre au plus.
        const float iw = cw / g.k;
        const float ih = ch / g.k;
        const float dw = (std::min)(32.0f, 0.6f * iw);
        const float dh = (std::min)(24.0f, 0.6f * ih);
        const Fit at = fitIn((from.x - g.o.x) / g.k + (iw - dw) / 2, (from.y - g.o.y) / g.k + (ih - dh) / 2, dw, dh, 32, 24);
        const auto point = [&](float px, float py) { return spot(g, at.x + px * at.u, at.y + py * at.u); };
        const float line = (std::max)(1.0f, 1.6f * at.u * g.k);
        const ImU32 ink = col(g.c->slate2);
        const ImVec2 frame[] = {point(1.5f, 1.5f), point(30.5f, 1.5f), point(30.5f, 22.5f), point(1.5f, 22.5f)};
        const ImVec2 ridge[] = {point(1.5f, 18.5f), point(9.5f, 10.5f), point(15.5f, 16.5f), point(20.5f, 12.5f), point(30.5f, 20.5f)};
        for (const ImVec2& p : frame) g.dl->PathLineTo(p);
        g.dl->PathStroke(ink, line, ImDrawFlags_Closed);
        for (const ImVec2& p : ridge) g.dl->PathLineTo(p);
        g.dl->PathStroke(ink, line);
        ring(g, at.x + 22 * at.u, at.y + 7.5f * at.u, 2.5f * at.u, 1.6f * at.u, g.c->slate2);
    }
    box(g, x, y, w, h, 0, edgeOf(g, typeColor(*g.c, st.vue.types, s.type)), bw, roundOf(g));
    if (!g.ghost && ImGui::IsWindowHovered() && ImGui::IsMouseHoveringRect(from, to)) hint(g, st, s.key, shown);
}

// --- Un cadre web (web/js/webframe.js) --------------------------------------------------------------------------------
//
// Cette fenêtre n'a pas de navigateur : elle ne montre pas la page. Elle la nomme, et l'ouvre dans celui du poste — un site, à
// son adresse ; un fichier, un texte, à celle que leur donne le programme (frame_transport.h), la même que dans une vue web.

// Un texte, une police, des couleurs tels qu'une page les écrit.
std::string cssColor(ImU32 c)
{
    char text[8];
    std::snprintf(text, sizeof text, "#%02x%02x%02x", static_cast<unsigned>((c >> IM_COL32_R_SHIFT) & 0xFFu), static_cast<unsigned>((c >> IM_COL32_G_SHIFT) & 0xFFu),
                  static_cast<unsigned>((c >> IM_COL32_B_SHIFT) & 0xFFu));
    return text;
}
fl::frame::Look pageLook(const Ctx& g, const Spec& s)
{
    const std::string said = trimmed(textOf(*s.props, "font"));
    const bool named = familySaid(said) >= 0 && said != "sans" && said != "mono" && said != "serif";
    fl::frame::Look look;
    look.scheme = (g.look.onFill == 1 ? false : g.look.onFill == 2 ? true : g.c->dark) ? "dark" : "light";
    look.ink = cssColor(g.written().ink);
    look.fill = cssColor(fillOf(g, g.c->surface));
    look.font = std::string(g.look.italic ? "italic " : "") + (g.look.weight > 0 ? "600 " : "") + jsNumber(sizedOr(g, 13)) + "px " +
                (said == "mono" ? "Consolas, 'DejaVu Sans Mono', monospace" : said == "serif" ? "Georgia, 'Times New Roman', serif" : (named ? said + ", " : std::string()) + "'Segoe UI', system-ui, sans-serif");
    return look;
}

void openPage(State& st, const Spec& s, fl::frame::Kind kind, const std::string& what, const std::string& html, const fl::frame::Look& look)
{
    std::string url = what;
    std::string why;
    if (kind != fl::frame::Kind::Site) {
        try {
            const Desktop& desktop = *st.desktop;
            Common& all = st.all;
            if (!all.pages) {
                std::unique_ptr<fl::frame::Server> pages = desktop.frames->open("127.0.0.2");
                all.pagesPlace = pages->place([&desktop](const std::string& name, std::string& bytes) {
                    for (std::size_t k = 0; name != "vue.json" && k < desktop.assetCount; ++k) {
                        if (name != desktop.assets[k].path) continue;
                        bytes.assign(reinterpret_cast<const char*>(desktop.assets[k].data), desktop.assets[k].size);
                        return true;
                    }
                    return false;
                }, ".");
                all.pages = std::move(pages);
            }
            const fl::frame::Page page = kind == fl::frame::Kind::Html ? all.pages->text(all.pagesPlace, s.key, desktop.frames->dressed(html, look)) : all.pages->file(all.pagesPlace, what);
            url = page.url;
            why = page.error;
        } catch (const std::exception& e) {
            why = std::string("les pages des cadres web n'ont pas pu avoir leur adresse : ") + e.what();
        }
    }
    if (why.empty() && !SDL_OpenURL(url.c_str())) why = std::string("le navigateur ne s'ouvre pas : ") + SDL_GetError();
    if (why.empty() && !st.statusError) return;
    st.status = why;
    st.statusError = !why.empty();
    st.frames = (std::max)(st.frames, 3);
}

void bodyWeb(const Ctx& g, State& st, const Spec& s, const JsonValue* value, float x, float y, float w, float h)
{
    // Ce que dit sa variable ; tant qu'elle ne dit rien, la page de sa fiche.
    const fl::frame::Tools* const tools = st.desktop ? st.desktop->frames : nullptr;
    std::string html = value && value->kind == JsonKind::String ? value->text : std::string();
    std::string what;
    fl::frame::Kind kind = tools ? tools->kindOf(html, what) : fl::frame::Kind::Nothing;
    if (tools && kind == fl::frame::Kind::Nothing) {
        html = textOf(*s.props, "url");
        kind = tools->kindOf(html, what);
    }
    const bool none = kind == fl::frame::Kind::Nothing;
    std::string name = none ? std::string("aucune page") : kind == fl::frame::Kind::Html ? std::string("HTML") : what;
    if (kind == fl::frame::Kind::Site) {
        name = name.substr(name.find("//") + 2);
        if (name.size() > 1 && name.back() == '/') name.pop_back();
    }
    const float bw = edgeWidth(g, 1);
    box(g, x, y, w, h, g.c->surface, edgeOf(g, typeColor(*g.c, st.vue.types, s.type)), bw, roundOf(g));
    // Un globe, le nom, le bouton : ce qui ne tient pas s'en va dans cet ordre, le globe d'abord.
    const Palette& on = g.written();
    const Face own = lettered(g, g.regular);
    const Face face = none ? faceOf(own.family, own.weight, true) : own;
    const Face bold = lettered(g, g.bold);
    const float css = sizedOr(g, 13);
    const float line = std::floor(1.4f * css + 0.5f);
    const float room = (std::max)(1.0f, w - 2 * bw - 16);
    const float high = (std::max)(1.0f, h - 2 * bw - 8);
    const float keyH = (std::min)((std::max)(28.0f, line + 8), high);
    const float left = high - keyH - 8 - line;
    const float globe = left - 16 < 14 ? 0.0f : (std::min)(36.0f, left - 16);
    const bool named = left >= 0;
    float at = y + (h - keyH - (named ? line + 8 : 0.0f) - (globe > 0 ? globe + 8 : 0.0f)) / 2;
    if (globe > 0) {
        const float u = globe / 32;
        const ImVec2 mid = spot(g, x + w / 2, at + globe / 2);
        const float thin = (std::max)(1.0f, 1.6f * u * g.k);
        ring(g, x + w / 2, at + globe / 2, 13 * u, 1.6f * u, g.c->slate2);
        g.dl->AddEllipse(mid, {5.6f * u * g.k, 13 * u * g.k}, col(g.c->slate2), 0, 32, thin);
        for (const float up : {-4.0f, 4.0f}) g.dl->AddLine({mid.x - 12.4f * u * g.k, mid.y + up * u * g.k}, {mid.x + 12.4f * u * g.k, mid.y + up * u * g.k}, col(g.c->slate2), thin);
        at += globe + 8;
    }
    if (named) {
        const std::string shown = fitted(g, face, css, name, room);
        text(g, face, css, line, x + bw + 8, at, none ? g.c->slate : on.ink2, shown, 1, room);
        if (shown != name && !g.ghost && ImGui::IsWindowHovered() && ImGui::IsMouseHoveringRect({g.X(x + bw + 8), g.Y(at)}, {g.X(x + bw + 8 + room), g.Y(at + line)})) hint(g, st, s.key + "/nom", name);
        at += line + 8;
    }
    const std::string whole = "Ouvrir dans le navigateur";
    const std::string says = textWidth(g, bold, css, whole) + 24 <= room ? whole : std::string("Ouvrir");
    const float keyW = (std::min)(room, textWidth(g, bold, css, says) + 24);
    const float kx = x + (w - keyW) / 2;
    const Touch t = hotZone(g, st, s.key, kx, at, keyW, keyH, s.tab, true, !none);
    box(g, kx, at, keyW, keyH, t.hovered ? mix(on.ink, g.c->surface, 0.10f) : g.c->surface, none ? g.c->slate2 : on.ink, 1);
    text(g, bold, css, keyH, kx + 8, at, none ? g.c->slate2 : on.ink, fitted(g, bold, css, says, keyW - 16), 1, keyW - 16);
    if (t.ring) focusRing(g, kx, at, keyW, keyH, 2);
    if (t.hovered && says != whole) hint(g, st, s.key, whole);
    st.said[s.key] = name;
    if (t.clicked || (t.pressed && t.byKey)) openPage(st, s, kind, what, html, pageLook(g, s));
}

// --- L'élément : son libellé, son corps -------------------------------------------------------------------------------

// Dessine un élément dans la boîte [x, y, w, h] du modèle ; h nul : il prend la hauteur de son contenu. Rend sa hauteur.
float element(const Ctx& g, State& st, const Spec& s, const JsonValue* value, const Sink& sink, float x, float y, float w, float h, int depth)
{
    const Types& types = st.vue.types;
    const JsonValue& props = *s.props;
    const bool button = isKey(s.style);   // un bouton, un bouton lumineux : il porte son nom
    const bool labelled = !flagOf(props, "hideLabel", false) && !button;
    const std::string name = orElse(textOf(props, "label"), s.name);
    const float natural = bodyNatural(types, s.type, s.style, s.control, props, depth, &g);
    const auto body = [&](float bx, float by, float bw, float bh) {
        if (isPlot(s.style)) bodyPlot(g, st, s, value, bx, by, bw, bh);
        else if (s.style == "table") TableFrame(g, st, s, value, sink).run(bx, by, bw, bh);
        else if (s.style == "tree") bodyTree(g, st, s, value, sink, bx, by, bw, bh);
        else if (s.style == "files") FilesFrame(g, st, s, value, sink).run(bx, by, bw, bh);
        else if (s.style == "picture") bodyPicture(g, st, s, value, bx, by, bw, bh);
        else if (s.style == "web") bodyWeb(g, st, s, value, bx, by, bw, bh);
        else if (s.type == "bool") bodyBool(g, st, s, value, sink, bx, by, bw, bh);
        else if (isNumberType(s.type)) bodyNumber(g, st, s, value, sink, bx, by, bw, bh);
        else if (isScalarEnum(types, s.type)) bodyEnum(g, st, s, value, sink, bx, by, bw, bh);
        else if (isScalarCluster(types, s.type)) bodyCluster(g, st, s, value, sink, bx, by, bw, bh, depth);
        else bodyText(g, st, s, value, sink, bx, by, bw, bh);
    };
    if (s.compact && s.style != "group") {
        // Un champ d'un groupe : son nom à gauche, sur 36 % de la largeur, son corps à droite.
        const float rowH = button ? natural : (std::max)(kLabelLine, natural);
        float bx = x;
        float bw = w;
        if (labelled) {
            const float lw = std::floor(w * 0.36f);
            text(g, g.bold, 12, kLabelLine, x, y + (rowH - kLabelLine) / 2, g.c->ink2, fitted(g, g.bold, 12, name, lw));
            bx = x + lw + 8;
            bw = (std::max)(10.0f, w - lw - 8);
        }
        body(bx, y + (rowH - natural) / 2, bw, natural);
        return rowH;
    }
    float top = y;
    if (labelled) {
        // Le libellé de l'élément est écrit sur la fenêtre, pas sur son fond : il garde l'encre de la fenêtre, ou prend la
        // couleur qu'on lui règle (« labelInk ») ; celui d'un champ d'un groupe est dans le corps du groupe.
        const ImU32 ink = depth > 0 ? g.c->ink2 : g.look.labelInked ? g.look.labelInk : g.window().ink2;
        text(g, g.bold, 12, kLabelLine, x, y, ink, fitted(g, g.bold, 12, name, w));
        top = y + kBodyTop;
    }
    const float bh = h > 0 ? (std::max)(1.0f, y + h - top) : natural;
    body(x, top, w, bh);
    return top - y + bh;
}

// ----------------------------------------------------------------------------------------------------------------------
// Les fenêtres de plus (web/js/windows.js) : lesquelles sont ouvertes, laquelle est devant, à laquelle va le clavier
// ----------------------------------------------------------------------------------------------------------------------

// Ouvre une fenêtre, ou la ferme avec toutes celles qui dépendent d'elle. Rend vrai si cela change quelque chose.
bool putPopup(Common& all, int popup, bool open)
{
    const auto at = [&](int k) -> Pane& { return all.panes[static_cast<std::size_t>(k)]; };
    if (at(popup).open == open) return false;
    if (open) {
        at(popup).open = true;
        all.opened.push_back(popup);
    } else {
        const auto goes = [&](int k) {
            while (k >= 0 && k != popup) k = parentOf(all, k);
            return k == popup;
        };
        for (const int k : all.opened)
            if (goes(k)) at(k).open = false;
        all.opened.erase(std::remove_if(all.opened.begin(), all.opened.end(), goes), all.opened.end());
    }
    all.frames = (std::max)(all.frames, 3);
    return true;
}

// Elle passe devant à l'image suivante, et prend le clavier (arrange). from : la vraie fenêtre d'où l'utilisateur le demande ; celle
// où elle s'affiche passe alors devant les autres du bureau, si c'en est une autre. kAlone : le diagramme le demande — il ne met pas
// la principale devant pour autant, elle a sa méthode.
void bringPopup(Common& all, int popup, int from)
{
    const int host = hostOf(all, popup);
    for (State* const window : all.windows)
        if (window->mine == host) window->bringing.push_back(popup);
    if (host != from && (host >= 0 || from != kAlone)) all.raising = host;
    all.frames = (std::max)(all.frames, 3);
}

// Ses réglages disent-ils où elle s'ouvre, dans sa largeur (« x »), dans sa hauteur (« y ») ?
bool placeSaid(const Item& it, const std::string& key)
{
    const JsonValue* const said = member(it.props, key);
    return said && said->kind == JsonKind::Number;
}

// Le diagramme vient de lui écrire ce réglage. Sa largeur, sa hauteur remplacent celle que l'utilisateur lui avait donnée par ses
// bords ; sa place, celle où il l'avait laissée.
void popupWrote(State& st, int popup, const std::string& key)
{
    const Item& it = itemAt(st, popup);
    Pane& pane = paneAt(st, popup);
    pane.resized = pane.resized || key == "w" || key == "h";
    pane.moved = pane.moved || key == "x" || key == "y";
    if (key == "w") pane.w = 0;
    else if (key == "h") pane.h = 0;
    else if (pane.placed && placeSaid(it, key) && key == "x") pane.x = it.x;
    else if (pane.placed && placeSaid(it, key) && key == "y") pane.y = it.y;
}

// L'utilisateur l'ouvre par un bouton, un article de menu ; il la ferme de même, ou par sa croix : le diagramme l'apprend par sa
// propriété « Ouverte », et, quand elle se ferme, par « fenêtre fermée ». Déjà ouverte, elle passe devant.
void askPopup(State& st, int popup, bool open)
{
    const bool changed = putPopup(st.all, popup, open);
    if (open && popupSeen(st.all, popup)) bringPopup(st.all, popup, st.mine);
    if (!changed) return;
    std::string refusal;
    if (!st.ended) assign("#" + itemAt(st, popup).id + ".shown", open ? "true" : "false", false, false, refusal);
    if (!open) tell(st, popup, {kEventShut, 0, 0, std::string()});
}

// Un bouton, un article mène à une fenêtre (« #Reglages ») ; ou ferme celle où il est (from) : dans la principale, c'est elle, et le
// programme avec.
void goPopup(State& st, const std::string& to, int from)
{
    if (to != kClose) {
        if (const int popup = popupNamed(st.vue, to.substr(1)); popup >= 0) askPopup(st, popup, true);
    } else if (from >= 0) askPopup(st, from, false);
    else {
        st.all.quit = true;
        st.frames = 3;
    }
}

// La modale qui retient tout le reste : de celles qu'on voit, la dernière ouverte ; kAlone : aucune, et plus aucune quand le
// diagramme a fini.
int modalNow(const Common& all)
{
    const auto holds = [&](int k) { return popupSeen(all, k) && flagOf(all.vue.items[static_cast<std::size_t>(k)].props, "modal", false); };
    const auto found = std::find_if(all.opened.rbegin(), all.opened.rend(), holds);
    return all.ended || found == all.opened.rend() ? kAlone : *found;
}

// Une modale retient-elle celle-ci ? Tout, sauf elle et celles qui s'affichent dans elle.
bool isFrozen(const State& st, int popup)
{
    if (st.still || st.path.empty()) return st.still;
    while (popup >= 0 && popup != st.path.front()) popup = parentOf(st.all, popup);
    return popup != st.path.front();
}

// Est-elle grisée, elle ou une de celles où elle est ? Rien ne l'atteint.
bool isDimmed(const State& st, int popup)
{
    while (popup >= 0 && !flagOf(itemAt(st, popup).props, "dimmed", false)) popup = parentOf(st.all, popup);
    return popup >= 0;
}

// Celles qui s'affichent dans celle-ci, du fond vers l'avant : la dernière passée devant est dessus ; celles qui restent devant
// passent devant les autres, et une modale devant tout.
std::vector<int> popupsIn(const State& st, int in)
{
    std::vector<int> all;
    for (const int k : st.vue.popups)
        if (k != st.mine && paneAt(st, k).seen && hostOf(st.all, k) == st.mine && (std::max)(parentOf(st.all, k), kMain) == in) all.push_back(k);
    const auto level = [&](int k) { return among(st.path, k) ? 2 : flagOf(itemAt(st, k).props, "top", false) ? 1 : 0; };
    std::sort(all.begin(), all.end(), [&](int a, int b) { return level(a) != level(b) ? level(a) < level(b) : paneAt(st, a).turn < paneAt(st, b).turn; });
    return all;
}

// Une fenêtre passe devant avec toutes celles où elle est. st.mine : celle que montre celle-ci ; les autres restent dessus, sans
// être devant.
void raise(State& st, int popup)
{
    std::vector<int> chain;
    for (int k = popup; k >= 0 && k != st.mine; k = parentOf(st.all, k)) chain.push_back(k);
    std::for_each(chain.rbegin(), chain.rend(), [&](int k) { paneAt(st, k).turn = ++st.all.turns; });
    if (chain.empty()) st.turn = ++st.all.turns;
    st.front = chain.empty() ? st.mine : popup;
}

// Donne le clavier à une fenêtre : à ce qui l'avait dans elle, sinon au premier de ses arrêts, sinon à elle. La principale le rend
// à ce qui l'avait, s'il y est encore. Comme dans une page, le cerne ne se montre que si le clavier servait déjà, ou dans un
// champ de texte ; et rien ne défile.
void enter(State& st, int popup)
{
    if (popup >= 0 && isInside(st, st.focus, popup)) return;
    const std::string& last = popup >= 0 ? paneAt(st, popup).last : st.last;
    std::vector<Stop> stops;
    for (const Stop& stop : st.order)
        if (popup >= 0 ? isInside(st, stop.key, popup) : windowOf(st, stop.key) < 0) stops.push_back(stop);
    auto to = std::find_if(stops.begin(), stops.end(), [&](const Stop& stop) { return stop.key == last; });
    if (to == stops.end() && popup < 0) return;
    const bool visible = st.focusVisible;
    if (to == stops.end()) to = stops.begin();
    if (to != stops.end()) focusTo(st, *to);
    else {
        blur(st);
        st.focus = itemAt(st, popup).id;
    }
    st.focusVisible = visible || (to != stops.end() && to->text);
    st.reveal = false;
}

// Une autre fenêtre du programme a pris le clavier : ce qui l'avait dans celle-ci ne l'a plus — sa saisie est prise, comme dans une
// page —, et le retrouve quand on y revient, sauf si c'est par un clic : il va alors à ce qu'on vise. Avant de dessiner.
void awayKeys(State& st)
{
    if (st.all.active != st.mine) {
        if (st.focus.empty()) return;
        st.kept = st.focus;
        blur(st);
        st.had.clear();
        return;
    }
    if (st.kept.empty() || st.dialogShown) return;
    const std::string kept = std::exchange(st.kept, {});
    if (!st.focus.empty() || ImGui::IsAnyMouseDown()) return;
    const auto stop = std::find_if(st.order.begin(), st.order.end(), [&](const Stop& one) { return one.key == kept; });
    if (stop == st.order.end()) return;
    const bool visible = st.focusVisible;
    focusTo(st, *stop);
    st.focusVisible = visible;
    st.reveal = false;
}

// Avant de dessiner : ce qui a changé des fenêtres qui s'affichent dans celle-ci. Celles qu'on ouvre passent devant, et la dernière
// prend le clavier ; celles qu'on ferme le rendent à ce qui l'avait quand elles se sont ouvertes, à défaut à celle qui est devant ;
// une modale retient tout le reste. Celle qui se ferme est dessinée une dernière fois : ce qu'on y tenait est relâché, ce qu'on y
// saisissait est pris.
void arrange(State& st)
{
    if (st.vue.popups.empty()) return;
    awayKeys(st);
    const auto give = [&](int popup) {
        st.entering = popup;
        st.enterIn = 1;
        st.giveBack.clear();
        st.frames = (std::max)(st.frames, 3);
    };
    // Le clavier a changé de place : la fenêtre où il est arrivé s'en souvient, et passe devant.
    if (!st.focus.empty() && st.focus != st.had) {
        const int in = windowOf(st, st.focus);
        for (int k = in; k >= 0; k = parentOf(st.all, k)) paneAt(st, k).last = st.focus;
        if (in < 0) st.last = st.focus;
        if (in != st.front) raise(st, in);
    }
    st.had = st.focus;
    // Celle à qui il doit aller a été dessinée. Une boîte de dialogue le garde jusqu'à sa réponse.
    if (st.entering != kAlone && !st.dialogShown && --st.enterIn < 0) {
        const int to = std::exchange(st.entering, kAlone);
        const auto back = std::find_if(st.order.begin(), st.order.end(), [&](const Stop& stop) { return stop.key == st.giveBack; });
        if (back != st.order.end()) {
            const bool visible = st.focusVisible;
            focusTo(st, *back);
            st.focusVisible = visible || back->text;
            st.reveal = false;
        } else if (to < 0 || to == st.mine || paneAt(st, to).seen) enter(st, to);
    }
    const auto here = [&](int k) { return k != st.mine && hostOf(st.all, k) == st.mine; };
    std::vector<int> gone;
    std::vector<int> came;
    for (const int k : st.vue.popups)
        if (here(k) && paneAt(st, k).seen && !popupSeen(st.all, k)) gone.push_back(k);
    for (const int k : st.all.opened)
        if (here(k) && !paneAt(st, k).seen && popupSeen(st.all, k)) came.push_back(k);
    const std::string held = st.focus.empty() ? st.kept : st.focus;
    std::string next = st.focus;
    for (const int k : gone) {
        if (isInside(st, next, k)) next = paneAt(st, k).back;
        paneAt(st, k).leaving = true;
    }
    for (const int k : came) {
        paneAt(st, k).seen = true;
        paneAt(st, k).last.clear();   // elle commence par son premier élément, qui que ce soit qui l'ait fermée
        paneAt(st, k).back = k == came.front() ? held : std::string();
    }
    const int modal = modalNow(st.all);
    st.still = (modal >= 0 && hostOf(st.all, modal) != st.mine) || (st.dialogShown && st.all.dialogHost != st.mine);
    st.path.clear();
    for (int k = st.still ? kAlone : modal; k >= 0 && k != st.mine; k = parentOf(st.all, k)) st.path.push_back(k);
    if (among(gone, st.front)) {
        st.front = st.mine;
        for (const int k : st.vue.popups) {
            const Pane& pane = paneAt(st, k);
            if (here(k) && pane.seen && !pane.leaving && pane.turn > (st.front == st.mine ? st.turn : paneAt(st, st.front).turn)) st.front = k;
        }
    }
    for (const int k : came) raise(st, k);
    // Une modale que le diagramme ouvre ici, pendant que l'utilisateur est dans une autre fenêtre du programme : elle la retient,
    // celle-ci passe donc devant, où il voit pourquoi.
    if (modal >= 0 && among(came, modal) && st.arranged && st.all.here && st.all.active != st.mine) st.all.raising = st.mine;
    const bool lost = next != st.focus;
    if (lost) blur(st);
    // Au départ, le clavier reste à la principale.
    if (!came.empty() && (st.arranged || modal == came.back())) give(came.back());
    else if (lost) {
        give(st.front);
        st.giveBack = next;
    }
    st.arranged = true;
    for (const int k : std::exchange(st.bringing, {})) {
        if (!popupSeen(st.all, k)) continue;
        raise(st, k);
        give(k);
    }
}

// ----------------------------------------------------------------------------------------------------------------------
// Les écrans (web/js/vue.js, startScreens) : la fenêtre en montre un à la fois, le premier au départ
// ----------------------------------------------------------------------------------------------------------------------

std::string screenId(const State& st, std::size_t rank)
{
    return rank < st.vue.screens.size() ? st.vue.screens[rank].id : std::string();
}

std::ptrdiff_t screenRank(const Vue& vue, const std::string& id)
{
    for (std::size_t k = 0; k < vue.screens.size(); ++k)
        if (vue.screens[k].id == id) return static_cast<std::ptrdiff_t>(k);
    return -1;
}

// Où mène un bouton d'écran (« to ») : le nom d'un écran, « +1 » le suivant, « -1 » le précédent, à partir de celui qu'on
// voit. Rend son rang, ou -1 s'il n'y en a pas.
std::ptrdiff_t screenTo(const Vue& vue, std::size_t current, const std::string& to)
{
    if (to == "+1" || to == "-1") {
        const std::ptrdiff_t at = static_cast<std::ptrdiff_t>(current) + (to == "+1" ? 1 : -1);
        return at >= 0 && at < static_cast<std::ptrdiff_t>(vue.screens.size()) ? at : -1;
    }
    return screenRank(vue, to);
}

// Ce qu'un bouton d'écran porte, quand il ne le dit pas : le titre de l'écran, de la fenêtre où il mène.
std::string gotoText(const Vue& vue, const JsonValue& item)
{
    const std::string said = textOf(item, "text");
    if (!said.empty()) return said;
    const std::string to = textOf(item, "to");
    if (to == kClose) return "Fermer";
    if (opensPopup(to)) {
        const int popup = popupNamed(vue, to.substr(1));
        return popup >= 0 ? popupTitle(vue.items[static_cast<std::size_t>(popup)]) : to.substr(1);
    }
    if (to == "+1") return "Suivant";
    if (to == "-1") return "Précédent";
    const std::ptrdiff_t target = screenRank(vue, to);
    return target >= 0 ? orElse(vue.screens[static_cast<std::size_t>(target)].title, vue.screens[static_cast<std::size_t>(target)].id) : std::string("Écran");
}

// L'écran qu'on voit, celui qu'on verra à l'image suivante compris.
std::size_t screenNow(const State& st) { return st.leaving ? st.screenNext : st.screen; }

// Montre cet écran. tell : la fenêtre le dit au diagramme, par la commande que la vue lie à l'écran montré. L'écran change
// à l'image suivante : celle-ci est la dernière de celui qui s'en va — ce qu'on y tient est relâché, ce qu'on y saisit
// est pris, et le clavier n'est plus à rien.
void showScreen(State& st, std::size_t to, bool tell)
{
    if (to >= st.vue.screens.size()) return;
    if (to != screenNow(st)) {
        st.screenNext = to;
        st.leaving = to != st.screen;
        st.frames = 3;
    }
    if (tell && st.screenVar && st.screenVar->control && !st.ended) {
        const std::string wire = st.screenVar->type == "string" ? flrt::json_quoted(st.vue.screens[to].id) : std::to_string(to);
        std::string refusal;
        assign(st.screenVar->id, wire, false, false, refusal);
        st.screenValue = wire;   // si le diagramme dit autre chose ensuite, c'est lui qu'on suit
    }
}

void startScreens(State& st)
{
    if (st.vue.screens.empty()) return;
    for (const Var& v : st.vue.vars)
        if (!st.screenVar && v.id == st.vue.screenVar) st.screenVar = &v;
    st.screenFree = !st.screenVar || st.screenVar->control;
}

// Le rang que dit la valeur d'une variable d'écran, d'onglet : un nombre est ce rang, un texte le nom ; -1 : elle n'en
// désigne aucun. all : les écrans de la vue, les onglets d'un élément.
template <class Named>
std::ptrdiff_t rankSaid(const Var& var, const JsonValue& v, const std::vector<Named>& all)
{
    if (var.type == "string") {
        for (std::size_t k = 0; v.kind == JsonKind::String && k < all.size(); ++k)
            if (all[k].id == v.text) return static_cast<std::ptrdiff_t>(k);
        return -1;
    }
    double n = std::nan("");
    if (v.kind == JsonKind::Number) n = v.number;
    else if (v.kind == JsonKind::String && !trimmed(v.text).empty()) asNumber(v, n);
    return std::isfinite(n) && n == std::floor(n) && n >= 0 && n < static_cast<double>(all.size()) ? static_cast<std::ptrdiff_t>(n) : -1;
}

// La variable de l'écran vient peut-être de changer : un nombre dit le rang de l'écran, un texte son nom.
void followScreen(State& st)
{
    if (!st.screenVar || st.vue.screens.empty()) return;
    const auto found = st.shown.find(st.screenVar->id);
    if (found == st.shown.end() || !found->second.has) return;
    const JsonValue& v = found->second.value;
    const std::string wire = dumped(v);
    if (st.screenTold && wire == st.screenValue) return;
    const bool first = !st.screenTold;
    st.screenTold = true;
    st.screenValue = wire;
    const std::ptrdiff_t target = rankSaid(*st.screenVar, v, st.vue.screens);
    if (target >= 0) {
        showScreen(st, static_cast<std::size_t>(target), false);
    } else if (first && st.screenVar->control) {
        // Au départ, la commande ne désigne aucun écran (un texte vide) : la fenêtre lui dit celui qu'elle montre.
        showScreen(st, screenNow(st), true);
    } else if (!(first && (wire == "\"\"" || wire == "null"))) {
        std::fprintf(stderr, "filaire : « %s » vaut %s, qui ne désigne aucun écran de la vue : la fenêtre reste sur « %s »\n", st.screenVar->name.c_str(), wire.c_str(),
                     screenId(st, screenNow(st)).c_str());
        std::fflush(stderr);
    }
}

// ----------------------------------------------------------------------------------------------------------------------
// Les onglets (web/js/vue.js, startTabs) : des onglets montrent un de leurs contenus à la fois, le premier au départ. Les
// règles sont celles de l'écran montré ; ce qui est sur un onglet caché n'est pas dessiné, et sa variable est lue quand même
// ----------------------------------------------------------------------------------------------------------------------

// L'onglet qu'on voit, celui qu'on verra à l'image suivante compris.
std::size_t pageNow(const Paged& p) { return p.leaving ? p.next : p.page; }

// Montre cet onglet de l'élément « tabs » de ce rang. tell : la fenêtre le dit au diagramme, par la commande que ces
// onglets lient à celui qu'on voit. Comme un écran, il change à l'image suivante : ce qu'on tenait sur celui qui s'en va est
// relâché, ce qu'on y saisissait est pris, et le clavier n'y est plus.
void showPage(State& st, std::size_t tabs, std::size_t to, bool tell)
{
    const Item& it = st.vue.items[tabs];
    Paged& p = st.paged[tabs];
    if (to >= it.pages.size()) return;
    if (to != pageNow(p)) {
        p.next = to;
        p.leaving = to != p.page;
        st.frames = 3;
    }
    if (tell && it.pageVar && it.pageVar->control && !st.ended) {
        const std::string wire = it.pageVar->type == "string" ? flrt::json_quoted(it.pages[to].id) : std::to_string(to);
        std::string refusal;
        assign(it.pageVar->id, wire, false, false, refusal);
        p.value = wire;   // si le diagramme dit autre chose ensuite, c'est lui qu'on suit
    }
}

void startPages(State& st)
{
    st.paged.assign(st.vue.items.size(), Paged());
    for (std::size_t k = 0; k < st.paged.size(); ++k) st.paged[k].open = !st.vue.items[k].pageVar || st.vue.items[k].pageVar->control;
}

// La variable de chacun vient peut-être de changer.
void followPages(State& st)
{
    for (std::size_t k = 0; k < st.paged.size(); ++k) {
        const Item& it = st.vue.items[k];
        if (!it.pageVar || it.pages.empty()) continue;
        const auto found = st.shown.find(it.pageVar->id);
        if (found == st.shown.end() || !found->second.has) continue;
        Paged& p = st.paged[k];
        const std::string wire = dumped(found->second.value);
        if (p.told && wire == p.value) continue;
        const bool first = !p.told;
        p.told = true;
        p.value = wire;
        const std::ptrdiff_t target = rankSaid(*it.pageVar, found->second.value, it.pages);
        if (target >= 0) {
            showPage(st, k, static_cast<std::size_t>(target), false);
        } else if (first && it.pageVar->control) {
            // Au départ, la commande ne désigne aucun onglet (un texte vide) : la fenêtre lui dit celui qu'elle montre.
            showPage(st, k, pageNow(p), true);
        } else if (!(first && (wire == "\"\"" || wire == "null"))) {
            std::fprintf(stderr, "filaire : « %s » vaut %s, qui ne désigne aucun onglet de « %s » : ils restent sur « %s »\n", it.pageVar->name.c_str(), wire.c_str(), it.id.c_str(),
                         it.pages[pageNow(p)].id.c_str());
            std::fflush(stderr);
        }
    }
}

// Cet élément s'en va-t-il à cette image ? Son écran fait place à un autre, ou l'onglet d'un de ses conteneurs ; ou sa fenêtre se
// ferme.
bool goesAway(const State& st, const Item& it)
{
    if (st.leaving && !it.screen.empty() && it.screen != screenId(st, st.screenNext)) return true;
    for (const Item* at = &it; at->in >= 0;) {
        const auto holder = static_cast<std::size_t>(at->in);
        if (st.paged[holder].leaving && at->page != st.paged[holder].next) return true;
        at = &st.vue.items[holder];
    }
    for (int k = it.popup; k >= 0; k = parentOf(st.all, k))
        if (paneAt(st, k).leaving) return true;
    return false;
}

// ----------------------------------------------------------------------------------------------------------------------
// Les barres de menus (web/js/sheet.js, wireMenu ; web/js/vue.js, startMenus) : ce qui déroule un menu, ce qui le referme,
// et l'article qu'on y choisit
// ----------------------------------------------------------------------------------------------------------------------

// Un article ne se choisit pas s'il est grisé ; ni, quand il mène à un écran, à une fenêtre, s'il ne mène nulle part — le
// suivant, sur le dernier écran — ou tant que le diagramme choisit seul l'écran : la règle d'un bouton d'écran. Un menu sans
// article en est un ; celui qui se déroule ne mène à rien.
bool menuOff(const State& st, const MenuLine& line)
{
    if (line.dimmed) return true;
    if (opensPopup(line.to) && !line.unfolds()) return popupNamed(st.vue, line.to.substr(1)) < 0;
    if (line.to.empty() || movesPopup(line.to) || st.vue.screens.empty() || line.unfolds()) return false;
    const std::size_t current = screenNow(st);
    const std::ptrdiff_t target = screenTo(st.vue, current, line.to);
    return target < 0 || (!st.screenFree && target != static_cast<std::ptrdiff_t>(current));
}

// Mène-t-il à l'écran qu'on voit ?
bool menuHere(const State& st, const MenuLine& line)
{
    if (line.dimmed || line.to.empty() || movesPopup(line.to) || st.vue.screens.empty() || line.unfolds()) return false;
    const std::size_t current = screenNow(st);
    return screenTo(st.vue, current, line.to) == static_cast<std::ptrdiff_t>(current);
}

// La ligne qui suit celle de ce rang, en rond, parmi celles qui se choisissent ; by : 1, la suivante ; -1, celle d'avant.
// Sans autre, elle-même.
std::size_t menuStep(const State& st, const std::vector<MenuLine>& lines, std::size_t at, int by)
{
    const std::size_t n = lines.size();
    for (std::size_t k = 1; k < n; ++k) {
        const std::size_t to = (by > 0 ? at + k : at + n - k) % n;
        if (!lines[to].id.empty() && !menuOff(st, lines[to])) return to;
    }
    return at;
}

void closeMenu(State& st)
{
    if (st.menuBar < 0) return;
    const Item& bar = st.vue.items[static_cast<std::size_t>(st.menuBar)];
    const std::string of = bar.id + "/";
    st.menuBar = -1;
    st.frames = 3;
    // Le clavier était à un de ses articles : il s'en va avec la liste, et le clavier n'est plus à rien.
    if (st.focus.compare(0, of.size(), of) != 0 || std::any_of(bar.menus.begin(), bar.menus.end(), [&](const MenuLine& menu) { return of + menu.id == st.focus; })) return;
    blur(st);
    st.menuLeft = of;
}

// Le clavier passe à une ligne de cette barre : à un titre, à un article du menu déroulé.
void menuFocus(State& st, const Item& bar, const MenuLine& line)
{
    st.focus = bar.id + "/" + line.id;
    st.focusAsk.clear();
    st.focusAsked.clear();
    dropActive();
    st.menuReveal = true;
    st.frames = 3;
}

// Déroule le menu de ce rang, dans la barre de ce rang ; ce qui l'était ailleurs se referme. end : 1, son premier article
// prend le clavier ; -1, le dernier ; 0, son titre. Un menu sans article n'a rien à dérouler : son titre prend le clavier.
void unroll(State& st, std::size_t bar, std::size_t at, int end)
{
    const Item& it = st.vue.items[bar];
    const MenuLine& menu = it.menus[at];
    if (menuOff(st, menu) || !menu.unfolds()) {
        closeMenu(st);
        if (!menuOff(st, menu)) menuFocus(st, it, menu);
        return;
    }
    if (st.menuBar != static_cast<std::ptrdiff_t>(bar) || st.menuAt != at) {
        const ImVec2 size = ImGui::GetIO().DisplaySize;
        st.menuBar = static_cast<std::ptrdiff_t>(bar);
        st.menuAt = at;
        st.menuFresh = true;
        st.menuPlace = {size.x, size.y, st.zoneOrigin.x, st.zoneOrigin.y};
    }
    const MenuLine* to = &menu;
    if (end != 0) {
        const std::size_t first = menuStep(st, menu.lines, menu.lines.size() - 1, 1);
        const std::size_t last = menuStep(st, menu.lines, 0, -1);
        const MenuLine& line = menu.lines[end > 0 ? first : last];
        if (!line.id.empty() && !menuOff(st, line)) to = &line;
    }
    menuFocus(st, it, *to);
}

// Un article vient d'être choisi. Son menu se referme, et le titre de ce menu reprend le clavier ; son nom va à la variable
// de la barre — chaque choix est un réglage, même celui du même article deux fois de suite : un diagramme qui attend ses
// événements les reçoit tous — ; et s'il mène à un écran, à une fenêtre, il y mène de plus. Le diagramme fini, plus rien n'est
// réglé.
void pickLine(State& st, std::size_t bar, const MenuLine& line)
{
    const Item& it = st.vue.items[bar];
    if (st.menuBar >= 0) {
        const bool title = std::any_of(it.menus.begin(), it.menus.end(), [&](const MenuLine& menu) { return &menu == &line; });
        if (!title) menuFocus(st, it, it.menus[st.menuAt]);
        closeMenu(st);
    }
    if (it.pickVar && !st.ended) {
        std::string refusal;
        assign(it.pickVar->id, flrt::json_quoted(line.id), false, false, refusal);
    }
    if (movesPopup(line.to)) goPopup(st, line.to, it.popup);
    if (line.to.empty() || movesPopup(line.to) || !st.screenFree) return;
    const std::ptrdiff_t target = screenTo(st.vue, screenNow(st), line.to);
    if (target >= 0) showScreen(st, static_cast<std::size_t>(target), true);
}

// Les touches, quand le clavier est à une barre de menus ; avant de dessiner, et une fois par image : une touche ne fait
// qu'un pas. Le long de la barre, les flèches passent d'un titre à l'autre — un menu déroulé cède la place à celui du titre
// où l'on arrive — ; celle qui pointe vers l'intérieur déroule, Haut et Bas parcourent les articles, Entrée ou Espace
// choisit, Échap referme. Tab est tenue plus haut (tabbing).
void menuKeys(State& st)
{
    const ImGuiIO& io = ImGui::GetIO();
    if (st.dialogShown) closeMenu(st);
    const std::size_t cut = st.focus.find('/');
    if (st.dialogShown || st.popup || cut == std::string::npos || io.KeyCtrl || io.KeyAlt || io.KeySuper) return;
    const std::string id = st.focus.substr(0, cut);
    const std::string on = st.focus.substr(cut + 1);
    const std::vector<Item>& items = st.vue.items;
    std::size_t bar = 0;
    while (bar < items.size() && (items[bar].kind != "menu" || items[bar].id != id)) ++bar;
    if (bar == items.size()) return;
    const Item& it = items[bar];
    const bool lying = it.side < 2;
    const bool down = ImGui::IsKeyPressed(ImGuiKey_DownArrow);
    const bool up = ImGui::IsKeyPressed(ImGuiKey_UpArrow);
    const bool left = ImGui::IsKeyPressed(ImGuiKey_LeftArrow);
    const bool right = ImGui::IsKeyPressed(ImGuiKey_RightArrow);
    const bool next = lying ? right : down;
    const bool previous = lying ? left : up;
    const bool inward = it.side == 0 ? down : it.side == 1 ? up : it.side == 2 ? right : left;
    const bool back = it.side == 2 ? left : it.side == 3 && right;   // le long d'une barre couchée, elle parcourt les articles
    const bool home = ImGui::IsKeyPressed(ImGuiKey_Home, false);
    const bool end = ImGui::IsKeyPressed(ImGuiKey_End, false);
    const bool escape = ImGui::IsKeyPressed(ImGuiKey_Escape, false);
    const bool enter = ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false) || ImGui::IsKeyPressed(ImGuiKey_Space, false);
    if (!down && !up && !left && !right && !home && !end && !escape && !enter) return;
    st.focusVisible = true;
    st.frames = 3;
    const auto rankIn = [&](const std::vector<MenuLine>& lines) {
        return static_cast<std::size_t>(std::find_if(lines.begin(), lines.end(), [&](const MenuLine& line) { return line.id == on; }) - lines.begin());
    };
    const bool open = st.menuBar == static_cast<std::ptrdiff_t>(bar);
    if (const std::size_t at = rankIn(it.menus); at < it.menus.size()) {
        const MenuLine& menu = it.menus[at];
        if (next || previous) {
            const std::size_t to = menuStep(st, it.menus, at, next ? 1 : -1);
            if (open) unroll(st, bar, to, 0);
            else menuFocus(st, it, it.menus[to]);
        } else if (inward && menu.unfolds()) unroll(st, bar, at, it.side == 1 ? -1 : 1);
        else if (home) menuFocus(st, it, it.menus[menuStep(st, it.menus, it.menus.size() - 1, 1)]);
        else if (end) menuFocus(st, it, it.menus[menuStep(st, it.menus, 0, -1)]);
        else if (escape && open) closeMenu(st);
        else if (enter && !menu.unfolds()) pickLine(st, bar, menu);
        else if (enter && open && st.menuAt == at) closeMenu(st);
        else if (enter) unroll(st, bar, at, 1);
    } else if (open) {
        const std::vector<MenuLine>& lines = it.menus[st.menuAt].lines;
        const std::size_t line = rankIn(lines);
        if (line >= lines.size()) return;
        if (down || up) menuFocus(st, it, lines[menuStep(st, lines, line, down ? 1 : -1)]);
        else if (home) menuFocus(st, it, lines[menuStep(st, lines, lines.size() - 1, 1)]);
        else if (end) menuFocus(st, it, lines[menuStep(st, lines, 0, -1)]);
        else if (escape || back) {
            menuFocus(st, it, it.menus[st.menuAt]);
            closeMenu(st);
        } else if (next || previous) unroll(st, bar, menuStep(st, it.menus, st.menuAt, next ? 1 : -1), 1);   // couchée : le menu voisin
        else if (enter) pickLine(st, bar, lines[line]);
    }
}

// ----------------------------------------------------------------------------------------------------------------------
// Les décors : un texte, un cadre, une image, la barre d'écrans, le bouton d'écran, un panneau, des onglets, une barre de menus
// ----------------------------------------------------------------------------------------------------------------------

// L'encre de ce qu'un décor écrit sur le fond qu'on lui règle, quand rien ne dit la couleur de ses lettres (.fl-on-light,
// .fl-on-dark, .fl-on-tint) : celle qui s'y lit ; sinon la sienne.
ImU32 inkOn(const Ctx& g, ImU32 own)
{
    return g.look.onFill == 1 ? kLight.ink : g.look.onFill == 2 ? kDark.ink : g.look.onFill == 3 ? g.c->onColor : own;
}

struct LabelLook {
    std::string content;
    float css = 14;
    Face face;
    ImU32 color = 0;
    int align = 0;
    std::vector<std::string> lines;
    float width = 0;      // la largeur de sa boîte
    float height = 0;     // sa hauteur, quand on ne la règle pas
    float lineH = 0;
    float pad = 0;        // ce que sa boîte garde autour de son texte, de chaque côté : son trait et ses 8 px — 3 px, dessus et dessous (padY)
    float padY = 0;
    float bw = 0;         // l'épaisseur de son trait ; nulle : il n'en a pas
    bool boxed = false;   // il a un fond ou un trait
};

// Un texte, avec ce qu'on lui règle. g : habillé de son apparence (ses polices, « look »). Il n'a de boîte que si on lui
// règle un fond, une bordure ou une épaisseur ; elle garde alors 3 px dessus et dessous, 8 px de chaque côté, en dedans
// de sa largeur (box-sizing: border-box).
LabelLook labelLook(const Ctx& g, const Item& it)
{
    LabelLook look;
    // Un texte sans rien garde de quoi le voir ; celui que le diagramme a écrit se montre tel quel, même vide.
    look.content = wrote(it, "text") ? textOf(it.props, "text") : orElse(textOf(it.props, "text"), "Texte");
    const double size = std::round(numberOf(it.props, "size", 0));
    if (size >= 6 && size <= 400) look.css = static_cast<float>(size);
    look.face = lettered(g, flagOf(it.props, "bold", true) ? g.bold : g.regular);
    look.color = inkOn(g, g.c->ink);
    saidColor(*g.c, textOf(it.props, "color"), look.color);
    const std::string align = textOf(it.props, "align");
    look.align = align == "center" ? 1 : align == "right" ? 2 : 0;
    const bool edged = g.look.edged || g.look.edgeW >= 0;
    look.boxed = g.look.filled || edged;
    look.bw = !edged ? 0.0f : g.look.edgeW >= 0 ? g.look.edgeW : 1.0f;
    look.pad = look.bw + (look.boxed ? 8.0f : 0.0f);
    look.padY = look.bw + (look.boxed ? 3.0f : 0.0f);
    // Sans largeur réglée, il a celle de son texte, et se replie au bord de ce qui le porte.
    const float most = it.w > 0 ? it.w : g.wide - it.x;
    look.lines = wrapped(g, look.face, look.css, look.content, most > 0 ? (std::max)(1.0f, most - 2 * look.pad) : 0.0f);
    look.width = it.w;
    if (it.w <= 0 && look.lines.size() > static_cast<std::size_t>(1 + std::count(look.content.begin(), look.content.end(), '\n'))) look.width = most;
    if (look.align != 0) {
        // Les espaces de la fin d'une ligne repliée ne comptent pas pour la centrer.
        for (std::string& line : look.lines)
            while (!line.empty() && line.back() == ' ') line.pop_back();
    }
    if (look.width <= 0) {
        for (const std::string& line : look.lines) look.width = (std::max)(look.width, textWidth(g, look.face, look.css, line));
        look.width += 2 * look.pad;
    }
    look.lineH = look.css * 1.4f;
    look.height = look.lineH * static_cast<float>(look.lines.size()) + 2 * look.padY;
    return look;
}

// La hauteur d'un onglet de la barre d'écrans, d'un bouton d'écran, au moins : 30 px, ou la ligne de son titre et son trait
// quand on lui règle des lettres plus hautes, un trait plus épais.
float screenTall(const Ctx& g) { return (std::max)(30.0f, 1.4f * sizedOr(g, 13) + 2 * edgeWidth(g, 1)); }

struct NavTab {
    float x = 0;
    float y = 0;
    float w = 0;
    float h = 0;
    std::size_t rank = 0;   // celui de l'écran, de l'onglet où il mène
};

// Les onglets d'une barre d'écrans, dans sa boîte : ils se partagent sa largeur (sa hauteur, si elle est verticale).
std::vector<NavTab> navTabs(const Ctx& g, const Vue& vue, const Item& it, float& W, float& H)
{
    std::vector<NavTab> tabs;
    const std::size_t n = vue.screens.size();
    const bool vertical = textOf(it.props, "dir") == "v";
    std::vector<float> natural;
    float sum = 0;
    float widest = 0;
    // Un onglet : son titre dans ses lettres, 14 px de chaque côté, son trait ; 30 px de haut au moins, et la ligne de son
    // titre quand ses lettres sont plus hautes (screenTall).
    const Face face = lettered(g, g.bold);
    const float css = sizedOr(g, 13);
    const float least = screenTall(g);
    for (const Screen& screen : vue.screens) {
        natural.push_back(textWidth(g, face, css, orElse(screen.title, screen.id)) + 28 + 2 * edgeWidth(g, 1));
        sum += natural.back();
        widest = (std::max)(widest, natural.back());
    }
    const float gaps = 4 * static_cast<float>(n > 0 ? n - 1 : 0);
    if (vertical) {
        W = it.w > 0 ? it.w : widest;
        const float each = it.h > 0 ? (std::max)(least, (it.h - gaps) / static_cast<float>(n)) : least;
        H = each * static_cast<float>(n) + gaps;
        for (std::size_t k = 0; k < n; ++k) tabs.push_back({0, (each + 4) * static_cast<float>(k), W, each, k});
        return tabs;
    }
    W = it.w > 0 ? it.w : sum + gaps;
    H = it.h > 0 ? (std::max)(least, it.h) : least;
    const float spare = W - gaps - sum;
    float at = 0;
    for (std::size_t k = 0; k < n; ++k) {
        // Ce qui reste se partage également ; ce qui manque se retire à chacun selon sa largeur.
        const float w = spare >= 0 ? natural[k] + spare / static_cast<float>(n) : (std::max)(0.0f, natural[k] + spare * natural[k] / sum);
        tabs.push_back({at, 0, w, H, k});
        at += w + 4;
    }
    return tabs;
}

// Où est, dans la boîte d'un conteneur, ce qu'il contient (.fd-hold) : son coin et sa taille ; b, l'épaisseur de sa
// bordure ; bar, celle de sa barre — le titre d'un panneau, celui d'une fenêtre, qui en a toujours une, les boutons d'onglets.
// docs/architecture.md § 4, « Panneau, onglets ».
struct Hold {
    float x = 0;
    float y = 0;
    float w = 0;
    float h = 0;
    float b = 0;
    float bar = 0;
};

// g : habillé de son apparence (« look ») ; w, h : la taille de sa boîte.
Hold holdOf(const Ctx& g, const Item& it, float w, float h)
{
    Hold hold;
    hold.b = edgeWidth(g, 1);
    const bool aside = it.kind == "tabs" && (it.side == 2 || it.side == 3);         // sa barre est sur un côté
    const bool before = it.kind != "tabs" || it.side == 0 || it.side == 2;          // … et avant ce qu'il contient
    if (it.kind != "tabs") hold.bar = it.kind == "panel" && textOf(it.props, "text").empty() ? 0.0f : (std::max)(28.0f, sizedOr(g, 13) + 14);
    else if (it.side != 4) hold.bar = aside ? 120.0f : (std::max)(30.0f, sizedOr(g, 13) + 16);
    hold.x = hold.b + (aside && before ? hold.bar : 0.0f);
    hold.y = hold.b + (!aside && before ? hold.bar : 0.0f);
    hold.w = (std::max)(0.0f, w - 2 * hold.b - (aside ? hold.bar : 0.0f));
    hold.h = (std::max)(0.0f, h - 2 * hold.b - (aside ? 0.0f : hold.bar));
    return hold;
}

// Les boutons d'une barre d'onglets, dans la boîte de l'élément. En haut, en bas : chacun a la largeur de son titre, depuis
// le début de la barre ; trop nombreux, ils se serrent, chacun selon la longueur du sien. Sur un côté, ils s'empilent
// depuis le haut.
std::vector<NavTab> pageTabs(const Ctx& g, const Item& it, const Hold& hold, float w, float h)
{
    std::vector<NavTab> tabs;
    const std::size_t n = it.pages.size();
    if (it.side == 4 || n == 0) return tabs;
    const float css = sizedOr(g, 13);
    if (it.side == 2 || it.side == 3) {
        const float each = (std::max)(30.0f, css + 16);
        for (std::size_t k = 0; k < n; ++k) tabs.push_back({it.side == 2 ? 0.0f : w - hold.bar, (each + 4) * static_cast<float>(k), hold.bar, each, k});
        return tabs;
    }
    const Face face = lettered(g, g.bold);
    const float around = 28 + 2 * hold.b;
    std::vector<float> titles;
    float sum = 0;
    for (const Page& page : it.pages) {
        titles.push_back(textWidth(g, face, css, page.title));
        sum += titles.back();
    }
    const float missing = sum + (around + 4) * static_cast<float>(n) - 4 - w;
    const float kept = missing > 0 && sum > 0 ? (std::max)(0.0f, 1 - missing / sum) : 1.0f;
    float at = 0;
    for (std::size_t k = 0; k < n; ++k) {
        tabs.push_back({at, it.side == 0 ? 0.0f : h - hold.bar, titles[k] * kept + around, hold.bar, k});
        at += tabs.back().w + 4;
    }
    return tabs;
}

const Texture* imageOf(const State& st, const std::string& src)
{
    const auto found = st.images.find(src);
    return found == st.images.end() || !found->second.texture ? nullptr : &found->second;
}

// La boîte d'un élément de la vue, en pixels du modèle : x, y, largeur, hauteur.
ImVec4 itemRect(const Ctx& g, const State& st, const Item& it)
{
    float w = it.w;
    float h = it.h;
    if (!it.decor) {
        if (it.v->type.empty()) h = kBodyTop + 28.8f;
        else if (h <= 0) {
            const bool labelled = !flagOf(it.props, "hideLabel", false) && !isKey(it.style);
            h = (labelled ? kBodyTop : 0.0f) + bodyNatural(st.vue.types, it.v->type, it.style, it.v->control, it.props, 0, &g);
        }
    } else if (it.kind == "label") {
        const LabelLook look = labelLook(g, it);
        w = look.width;
        if (h <= 0) h = look.height;
    } else if (it.kind == "image") {
        const Texture* image = imageOf(st, textOf(it.props, "src"));
        if (!image) {
            w = (std::max)(120.0f, w);
            h = (std::max)(80.0f, h);
        } else if (it.w <= 0 && it.h <= 0) {
            w = image->w;
            h = image->h;
        } else if (it.h <= 0) {
            h = image->w > 0 ? it.w * image->h / image->w : 0.0f;
        } else if (it.w <= 0) {
            w = image->w;
        }
    } else if (it.kind == "nav") {
        if (st.vue.screens.empty()) {
            w = textWidth(g, g.regular, 12, "Barre d'écrans") + 16;
            h = 28.8f;
        } else {
            navTabs(g, st.vue, it, w, h);
        }
    } else if (it.kind == "goto") {
        if (w <= 0) w = textWidth(g, lettered(g, g.bold), sizedOr(g, 13), gotoText(st.vue, it.props)) + 28 + 2 * edgeWidth(g, 1);
        h = (std::max)(screenTall(g), h);
    } else if (it.kind == "menu") {
        // Couchée, 320 sur son épaisseur ; debout, son épaisseur sur 240.
        const bool lying = it.side < 2;
        if (w <= 0) w = lying ? 320.0f : 160.0f;
        if (h <= 0) h = lying ? (std::max)(30.0f, sizedOr(g, 13) + 16) : 240.0f;
    } else if (isPopup(it)) {
        // Où elle est, dans ce qui la porte ; sa taille est celle de son contenu, son cadre s'y ajoute.
        const Pane& pane = paneAt(st, it.popup);
        const Hold hold = holdOf(g, it, 0, 0);
        return ImVec4(pane.x, pane.y, (pane.w > 0 ? pane.w : w) + 2 * hold.b, (pane.h > 0 ? pane.h : h) + 2 * hold.b + hold.bar);
    } else if (!isDecorKind(it.kind)) {
        // Un élément que cette fenêtre ne connaît pas : de quoi voir sa place.
        w = (std::max)(120.0f, w);
        h = (std::max)(80.0f, h);
    }
    return ImVec4(it.x, it.y, w, h);
}

// Un bouton qui mène à un écran : un onglet de la barre, un bouton d'écran. Rend vrai s'il vient d'être actionné.
bool screenButton(const Ctx& g, State& st, const std::string& key, int rank, float x, float y, float w, float h, const std::string& title, bool on, bool disabled)
{
    // Ce qu'on règle à sa barre, à son bouton : son fond, quand il n'est pas l'écran montré ; son trait — sa couleur, sauf
    // éteint, son épaisseur, l'arrondi de ses coins — ; ses lettres, et leur couleur quand il n'est ni montré ni éteint :
    // celle qu'on règle, sinon celle qui se lit sur le fond réglé.
    const Touch t = hotZone(g, st, key, x, y, w, h, rank, true, !disabled);
    const Face face = lettered(g, g.bold);
    const float css = sizedOr(g, 13);
    const float bw = edgeWidth(g, 1);
    const ImU32 plain = on || disabled ? g.c->ink : inkOn(g, g.c->ink);
    box(g, x, y, w, h, on ? g.c->ink : fillOf(g, g.c->surface), disabled && !on ? g.c->slate2 : edgeOf(g, plain), bw, roundOf(g));
    const float room = (std::max)(0.0f, w - 28 - 2 * bw);
    const ImU32 ink = on ? g.c->onInk : disabled ? g.c->slate2 : g.look.inked ? g.look.ink : plain;
    const std::string shown = fitted(g, face, css, title, room);
    text(g, face, css, h, x + bw + 14, y, ink, shown, shown == title ? 1 : 0, room);
    if (t.ring) focusRing(g, x, y, w, h, 2);
    st.said[key] = title + (on ? " (montré)" : disabled ? " (éteint)" : "");
    return t.clicked || (t.pressed && t.byKey);
}

// La case d'un onglet : son trait s'arrête au corps des onglets — il n'en a pas de ce côté-là —, et les coins de l'autre
// côté suivent l'arrondi réglé. side : où est la barre (Item::side).
void tabCase(const Ctx& g, float x, float y, float w, float h, int side, ImU32 fill, ImU32 border, float bw, float round)
{
    static const ImDrawFlags kCorners[] = {ImDrawFlags_RoundTop, ImDrawFlags_RoundBottom, ImDrawFlags_RoundLeft, ImDrawFlags_RoundRight};
    const float x0 = g.X(x);
    const float y0 = g.Y(y);
    const float x1 = g.X(x + w);
    const float y1 = g.Y(y + h);
    const bool aside = side >= 2;
    const float r = round > 0 ? (std::min)(round * g.k, aside ? (std::min)((y1 - y0) / 2, x1 - x0) : (std::min)((x1 - x0) / 2, y1 - y0)) : 0.0f;
    const float t = bw > 0 ? g.T(bw) : 0.0f;
    if (r < 0.5f) {
        if (fill >> 24) g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(fill));
        if (t <= 0) return;
        const ImU32 b = col(border);
        const float left = side == 3 ? 0.0f : t;
        const float right = side == 2 ? 0.0f : t;
        if (side != 1) g.dl->AddRectFilled({x0, y0}, {x1, y0 + t}, b);
        if (side != 0) g.dl->AddRectFilled({x0, y1 - t}, {x1, y1}, b);
        const float top = side == 1 ? y0 : y0 + t;
        const float bottom = side == 0 ? y1 : y1 - t;
        if (left > 0) g.dl->AddRectFilled({x0, top}, {x0 + left, bottom}, b);
        if (right > 0) g.dl->AddRectFilled({x1 - right, top}, {x1, bottom}, b);
        return;
    }
    if (fill >> 24) g.dl->AddRectFilled({x0, y0}, {x1, y1}, col(fill), r, kCorners[side]);
    if (t <= 0) return;
    // Son trait, d'un bout du corps à l'autre, en dedans de sa case.
    const float m = t / 2;
    const float q = (std::max)(r, m);
    const auto corner = [&](float cx, float cy, float from) { g.dl->PathArcTo({cx, cy}, q - m, from * IM_PI, (from + 0.5f) * IM_PI, 8); };
    if (side == 0) {
        g.dl->PathLineTo({x0 + m, y1});
        corner(x0 + q, y0 + q, 1.0f);
        corner(x1 - q, y0 + q, 1.5f);
        g.dl->PathLineTo({x1 - m, y1});
    } else if (side == 1) {
        g.dl->PathLineTo({x1 - m, y0});
        corner(x1 - q, y1 - q, 0.0f);
        corner(x0 + q, y1 - q, 0.5f);
        g.dl->PathLineTo({x0 + m, y0});
    } else if (side == 2) {
        g.dl->PathLineTo({x1, y1 - m});
        corner(x0 + q, y1 - q, 0.5f);
        corner(x0 + q, y0 + q, 1.0f);
        g.dl->PathLineTo({x1, y0 + m});
    } else {
        g.dl->PathLineTo({x0, y0 + m});
        corner(x1 - q, y0 + q, 1.5f);
        corner(x1 - q, y1 - q, 0.0f);
        g.dl->PathLineTo({x0, y1 - m});
    }
    g.dl->PathStroke(col(border), t);
}

// Ce que des onglets dessinent d'eux-mêmes : leur corps, puis la barre de leurs boutons, dont l'un montre son contenu.
void drawTabs(const Ctx& g, State& st, const Item& it, const ImVec4& r, const Hold& hold)
{
    const auto rank = static_cast<std::size_t>(&it - st.vue.items.data());
    Paged& p = st.paged[rank];
    const ImU32 edge = edgeOf(g, g.c->ink);
    box(g, r.x + hold.x - hold.b, r.y + hold.y - hold.b, hold.w + 2 * hold.b, hold.h + 2 * hold.b, fillOf(g, g.c->panel), edge, hold.b, roundOf(g));
    if (it.pages.empty()) {
        // Sans onglet, ils ont un seul contenu ; leur barre dit ce qu'ils sont.
        if (it.side != 4) {
            const float tw = textWidth(g, g.regular, 12, "Onglets") + 16;
            const bool aside = it.side == 2 || it.side == 3;
            const float x = r.x + (it.side == 3 ? r.z - hold.bar : 0.0f) + (aside ? (hold.bar - tw) / 2 : 0.0f);
            const float y = r.y + (it.side == 1 ? r.w - hold.bar : 0.0f) + (aside ? 0.0f : (hold.bar - 28.8f) / 2);
            dashedBox(g, x, y, tw, 28.8f, g.c->slate2);
            text(g, g.regular, 12, 28.8f, x + 8, y, g.c->slate, "Onglets");
        }
        st.said[it.id] = std::string();
        return;
    }
    const Face face = lettered(g, g.bold);
    const float css = sizedOr(g, 13);
    for (const NavTab& tab : pageTabs(g, it, hold, r.z, r.w)) {
        const Page& page = it.pages[tab.rank];
        const std::string key = it.id + "/" + page.id;
        const bool on = tab.rank == pageNow(p);
        const bool disabled = !p.open && !on;
        const float x = r.x + tab.x;
        const float y = r.y + tab.y;
        const Touch t = hotZone(g, st, key, x, y, tab.w, tab.h, it.tab, true, !disabled);
        tabCase(g, x, y, tab.w, tab.h, it.side, on ? g.c->ink : fillOf(g, g.c->surface), disabled ? g.c->slate2 : edge, hold.b, roundOf(g));
        // Son titre, au milieu de ce que laissent son trait et 14 px de chaque côté ; trop long, il commence à gauche.
        const float left = it.side == 3 ? 0.0f : hold.b;
        const float right = it.side == 2 ? 0.0f : hold.b;
        const float top = it.side == 1 ? 0.0f : hold.b;
        const float bottom = it.side == 0 ? 0.0f : hold.b;
        const float room = (std::max)(0.0f, tab.w - 28 - left - right);
        const ImU32 ink = on ? g.c->onInk : disabled ? g.c->slate2 : g.look.inked ? g.look.ink : inkOn(g, g.c->ink);
        const std::string shown = fitted(g, face, css, page.title, room);
        text(g, face, css, tab.h - top - bottom, x + left + 14, y + top, ink, shown, shown == page.title ? 1 : 0, room);
        if (t.ring) focusRing(g, x + 5, y + 5, tab.w - 10, tab.h - 10, 1, false);   // en dedans, de 2 à 4 px de son bord
        st.said[key] = page.title + (on ? " (montré)" : disabled ? " (éteint)" : "");
        if ((t.clicked || (t.pressed && t.byKey)) && p.open) showPage(st, rank, tab.rank, true);
    }
    st.said[it.id] = it.pages[pageNow(p)].id;
}

// Ce qui marque un menu qui se déroule, sur une barre debout : un chevron tourné vers l'intérieur ; « < », « > » pour une
// police qui ne les a pas.
const char* chevronOf(const Face& f, bool right)
{
    if (right) return f.font->IsGlyphInFont(0x203A) ? "›" : ">";
    return f.font->IsGlyphInFont(0x2039) ? "‹" : "<";
}

// Les couleurs d'une barre de menus : ses lettres, son fond, celui de ses listes, son trait et leur bordure (.fd-menu).
struct MenuInks {
    ImU32 ink = 0;
    ImU32 bar = 0;
    ImU32 list = 0;
    ImU32 edge = 0;
};

// Les titres d'une barre de menus, dans sa boîte (bw : l'épaisseur de son trait). Couchée : côte à côte, larges de leur
// texte et de 12 px de chaque côté ; trop nombreux, ils se serrent, chacun selon la longueur du sien. Debout : l'un sous
// l'autre, larges d'elle.
std::vector<NavTab> menuTitles(const Ctx& g, const Item& it, float w, float h, float bw)
{
    std::vector<NavTab> titles;
    const float css = sizedOr(g, 13);
    if (it.side >= 2) {
        const float each = (std::max)(30.0f, css + 16);
        for (std::size_t k = 0; k < it.menus.size(); ++k) titles.push_back({it.side == 3 ? bw : 0.0f, each * static_cast<float>(k), (std::max)(0.0f, w - bw), each, k});
        return titles;
    }
    const Face face = lettered(g, g.regular);
    std::vector<float> texts;
    float sum = 0;
    for (const MenuLine& menu : it.menus) {
        texts.push_back(textWidth(g, face, css, menu.title));
        sum += texts.back();
    }
    const float missing = sum + 24 * static_cast<float>(it.menus.size()) - w;
    const float kept = missing > 0 && sum > 0 ? (std::max)(0.0f, 1 - missing / sum) : 1.0f;
    float at = 0;
    for (std::size_t k = 0; k < it.menus.size(); ++k) {
        titles.push_back({at, it.side == 1 ? bw : 0.0f, texts[k] * kept + 24, (std::max)(0.0f, h - bw), k});
        at += titles.back().w;
    }
    return titles;
}

// La liste du menu déroulé, contre son titre (title : sa case, en pixels de la fenêtre), vers l'intérieur ; retournée si
// elle sortait de la fenêtre, puis ramenée à son bord. C'est une fenêtre à part, devant tout le reste : aucun conteneur ne
// la coupe, et ce qu'elle couvre ne voit pas le pointeur. Trop haute, elle défile. Rend l'article qu'on vient de choisir.
const MenuLine* drawUnrolled(const Ctx& g, State& st, const Item& it, const ImVec4& title, const MenuInks& c)
{
    const MenuLine& menu = it.menus[st.menuAt];
    const ImVec2 screen = ImGui::GetIO().DisplaySize;
    const Face face = lettered(g, g.regular);
    const Face strong = faceOf(g.heavy.family, 700, g.look.italic);   // l'article qui mène à l'écran qu'on voit
    const float css = sizedOr(g, 13);
    const float row = (std::max)(28.0f, css + 14);
    // Un article, un séparateur (un trait d'un pixel, 4 px de part et d'autre) ; deux séparateurs qui se suivent n'ont qu'une
    // marge entre eux.
    const auto heightOf = [&](std::size_t k) { return !menu.lines[k].id.empty() ? row : k > 0 && menu.lines[k - 1].id.empty() ? 5.0f : 9.0f; };
    float wide = 160;
    float tall = 8;
    for (std::size_t k = 0; k < menu.lines.size(); ++k) {
        const MenuLine& line = menu.lines[k];
        tall += heightOf(k);
        if (!line.id.empty()) wide = (std::max)(wide, textWidth(g, menuHere(st, line) ? strong : face, css, line.title) + 30);
    }
    const float border = g.T(1);
    const float whole = std::ceil(tall * g.k) + 2 * border;
    const float W = (std::max)(std::ceil(160 * g.k), std::ceil((std::min)((std::min)(wide, 360.0f) * g.k, 0.9f * screen.x)));
    const float H = (std::min)(whole, std::floor(0.9f * screen.y));
    float x = it.side == 2 ? title.z : it.side == 3 ? title.x - W : title.x;
    float y = it.side == 0 ? title.w : it.side == 1 ? title.y - H : title.y;
    if (it.side == 0 && y + H > screen.y && title.y - H >= 0) y = title.y - H;
    else if (it.side == 1 && y < 0 && title.w + H <= screen.y) y = title.w;
    else if (it.side == 2 && x + W > screen.x && title.x - W >= 0) x = title.x - W;
    else if (it.side == 3 && x < 0 && title.z + W <= screen.x) x = title.z;
    x = std::floor((std::max)(0.0f, (std::min)(x, screen.x - W)) + 0.5f);
    y = std::floor((std::max)(0.0f, (std::min)(y, screen.y - H)) + 0.5f);
    st.menuList = {x, y, x + W, y + H};
    const MenuLine* chosen = nullptr;
    ImGui::SetNextWindowPos({x, y});
    ImGui::SetNextWindowSize({W, H});
    ImGui::SetNextWindowContentSize({0, whole - 2 * border});
    if (st.menuFresh) ImGui::SetNextWindowScroll({0, 0});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(border, border));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, border);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, roundOf(g) * g.k);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowMinSize, ImVec2(1, 1));
    ImGui::PushStyleVar(ImGuiStyleVar_Alpha, 1.0f);
    ImGui::PushStyleColor(ImGuiCol_WindowBg, col(c.list));
    ImGui::PushStyleColor(ImGuiCol_Border, col(c.edge));
    pushScrollStyle(g);
    const ImGuiWindowFlags fixed = H < whole ? ImGuiWindowFlags_None : ImGuiWindowFlags_NoScrollbar;
    if (ImGui::Begin("##menu", nullptr, ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoSavedSettings |
                                            ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoNav | fixed)) {
        ImGuiWindow* const window = ImGui::GetCurrentWindow();
        if (st.menuFresh) ImGui::BringWindowToDisplayFront(window);
        if (ImGui::IsWindowHovered(ImGuiHoveredFlags_AllowWhenBlockedByActiveItem)) {
            st.onView = true;   // ce qu'on fait de sa liste, on le fait d'elle
            st.under = static_cast<int>(st.menuBar);
        }
        Ctx in = g;
        in.dl = window->DrawList;
        // Son ombre (box-shadow: 3px 3px 0) : ce qui en dépasse, à droite et en dessous.
        const float d = g.T(3);
        const ImU32 shade = g.c->dark ? IM_COL32(0, 0, 0, 46) : IM_COL32(24, 34, 46, 46);
        for (const bool aside : {true, false}) {
            if (aside) in.dl->PushClipRect({x + W, y}, {x + W + d, y + H + d}, false);
            else in.dl->PushClipRect({x, y + H}, {x + W, y + H + d}, false);
            in.dl->AddRectFilled({x + d, y + d}, {x + W + d, y + H + d}, col(shade), roundOf(g) * g.k);
            in.dl->PopClipRect();
        }
        ImGui::PushItemFlag(ImGuiItemFlags_NoTabStop, true);
        in.o = ImGui::GetCursorScreenPos();   // suit son défilement
        const float room = ImGui::GetContentRegionAvail().x / g.k;
        float at = 4;
        for (std::size_t k = 0; k < menu.lines.size(); ++k) {
            const MenuLine& line = menu.lines[k];
            if (line.id.empty()) {
                at += heightOf(k);
                const float top = in.Y(at - 5);
                in.dl->AddRectFilled({in.X(0), top}, {in.X(room), top + g.T(1)}, col(mix(c.ink, c.list, 0.30f)));
                continue;
            }
            const std::string key = it.id + "/" + line.id;
            const ImVec2 a{in.X(0), in.Y(at)};
            const ImVec2 b{in.X(room), in.Y(at + row)};
            const bool off = menuOff(st, line);
            const bool here = menuHere(st, line);
            ImGui::SetCursorScreenPos(a);
            const bool clicked = ImGui::InvisibleButton(key.c_str(), {(std::max)(1.0f, b.x - a.x), (std::max)(1.0f, b.y - a.y)});
            const bool hovered = !off && ImGui::IsItemHovered();
            if (!off && ImGui::IsItemActivated()) {
                // Comme un bouton d'une page : l'appui lui donne le clavier, sans le marquer.
                st.focus = key;
                st.focusVisible = false;
            }
            if (hovered) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
            const bool keyed = st.focus == key;
            if (hovered || (keyed && st.focusVisible)) in.dl->AddRectFilled(a, b, col(mix(c.ink, c.list, 0.14f)));
            text(in, here ? strong : face, css, row, 14, at, off ? mix(c.ink, c.list, kDimmed) : c.ink, fitted(g, here ? strong : face, css, line.title, room - 28));
            if (keyed && st.menuReveal) {
                // L'article où passe le clavier vient en vue ; au bout de la liste, sa marge avec lui, comme dans la page.
                const float above = (at - 4) * g.k;
                const float below = (at + row + 4) * g.k - (H - 2 * border);
                if (ImGui::GetScrollY() > above) ImGui::SetScrollY(above);
                else if (ImGui::GetScrollY() < below) ImGui::SetScrollY(below);
            }
            st.zones[key] = ImVec4(a.x, a.y, b.x, b.y);
            st.said[key] = line.title + (here ? " (montré)" : off ? " (éteint)" : "");
            if (clicked && !off) chosen = &line;
            at += row;
        }
        ImGui::PopItemFlag();
    }
    ImGui::End();
    popScrollStyle();
    ImGui::PopStyleColor(2);
    ImGui::PopStyleVar(5);
    st.menuFresh = false;
    st.menuReveal = false;
    return chosen;
}

// Une barre de menus : son fond, son trait du côté de l'intérieur, ses titres, et la liste du menu déroulé. Un clic sur un
// titre déroule son menu, un autre le referme ; un menu déroulé, passer la souris sur un autre titre déroule le sien.
void drawMenu(const Ctx& g, State& st, const Item& it, const ImVec4& r)
{
    const auto bar = static_cast<std::size_t>(&it - st.vue.items.data());
    const bool lying = it.side < 2;
    const float bw = edgeWidth(g, 1);
    const float round = roundOf(g);
    MenuInks c;
    c.ink = g.look.inked ? g.look.ink : inkOn(g, g.c->ink);
    c.bar = fillOf(g, g.c->panel2);
    c.list = fillOf(g, g.c->surface);
    c.edge = edgeOf(g, c.ink);
    const float x = r.x;
    const float y = r.y;
    const float w = r.z;
    const float h = r.w;
    if (bw > 0) {
        // Le trait est ce que le fond, reculé de son épaisseur, laisse voir d'une même boîte à sa couleur : aux coins arrondis,
        // il s'amincit comme dans la page.
        const float t = g.T(bw);
        const ImVec2 a{g.X(x), g.Y(y)};
        const ImVec2 b{g.X(x + w), g.Y(y + h)};
        const float least = (std::max)(0.0f, (std::min)(b.x - a.x, b.y - a.y) / 2);
        const float turn = (std::min)(round * g.k, least);
        const ImVec2 in{it.side == 3 ? a.x + t : a.x, it.side == 1 ? a.y + t : a.y};
        const ImVec2 out{it.side == 2 ? b.x - t : b.x, it.side == 0 ? b.y - t : b.y};
        const float reach = t + std::ceil(turn);   // jusqu'où va le trait : aux deux coins de ce côté, et pas aux autres
        g.dl->PushClipRect({it.side == 2 ? b.x - reach : a.x, it.side == 0 ? b.y - reach : a.y}, {it.side == 3 ? a.x + reach : b.x, it.side == 1 ? a.y + reach : b.y}, true);
        g.dl->AddRectFilled(a, b, col(c.edge), turn);
        g.dl->PopClipRect();
        if (out.x > in.x && out.y > in.y) g.dl->AddRectFilled(in, out, col(c.bar), turn);
    } else box(g, x, y, w, h, c.bar, 0, 0, round);
    const Face face = lettered(g, g.regular);
    const float css = sizedOr(g, 13);
    if (it.menus.empty()) {
        // Sans menu, la barre dit ce qu'elle est.
        const std::string note = "Barre de menus";
        const float tw = textWidth(g, face, 12, note) + 16;
        const float nx = x + (it.side == 3 ? bw : 0.0f) + (lying ? 8.0f : (w - bw - tw) / 2);
        const float ny = y + (it.side == 1 ? bw : 0.0f) + (lying ? (h - bw - 24.8f) / 2 : 0.0f);
        dashedBox(g, nx, ny, tw, 24.8f, g.c->slate2);
        text(g, face, 12, 24.8f, nx + 8, ny, g.c->slate, note);
        st.said[it.id] = std::string();
        return;
    }
    const ImVec2 size = ImGui::GetIO().DisplaySize;
    const bool open = st.menuBar == static_cast<std::ptrdiff_t>(bar);
    if (open && (g.ghost || g.leaving || st.menuPlace.x != size.x || st.menuPlace.y != size.y || st.menuPlace.z != st.zoneOrigin.x || st.menuPlace.w != st.zoneOrigin.y)) {
        // Grisée, cachée, partie avec son écran ; ou la fenêtre a changé de taille, ou défilé.
        closeMenu(st);
        if (g.ghost && st.focus.compare(0, it.id.size() + 1, it.id + "/") == 0) st.focus.clear();
    }
    const std::vector<NavTab> titles = menuTitles(g, it, w, h, bw);
    const MenuLine* chosen = nullptr;
    ImVec4 under{0, 0, 0, 0};
    std::size_t entered = titles.size();
    for (const NavTab& at : titles) {
        const MenuLine& menu = it.menus[at.rank];
        const std::string key = it.id + "/" + menu.id;
        const bool off = menuOff(st, menu);
        const Touch t = hotZone(g, st, key, x + at.x, y + at.y, at.w, at.h, it.tab, true, !off);
        if (t.clicked && !t.byKey) {
            if (!menu.unfolds()) chosen = &menu;
            else if (st.menuBar == static_cast<std::ptrdiff_t>(bar) && st.menuAt == at.rank) closeMenu(st);
            else unroll(st, bar, at.rank, 0);
        }
        // La souris est sur lui, un de ses boutons fût-il tenu ailleurs. Un doigt, lui, ne survole rien.
        if (!off && !g.ghost && !g.inert && !g.leaving && ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenBlockedByActiveItem)) {
            st.menuOverNow = key;
            if (st.menuOver != key && !touched()) entered = at.rank;
        }
    }
    // La souris vient d'entrer sur un autre titre pendant qu'un menu est déroulé.
    if (entered < titles.size() && st.menuBar == static_cast<std::ptrdiff_t>(bar) && st.menuAt != entered) unroll(st, bar, entered, 0);
    for (const NavTab& at : titles) {
        const MenuLine& menu = it.menus[at.rank];
        const std::string key = it.id + "/" + menu.id;
        const float tx = x + at.x;
        const float ty = y + at.y;
        const bool off = menuOff(st, menu);
        const bool here = menuHere(st, menu);
        const bool unrolled = st.menuBar == static_cast<std::ptrdiff_t>(bar) && st.menuAt == at.rank;
        const bool marked = !off && !g.ghost && (st.menuOverNow == key || (st.focus == key && st.focusVisible));
        if (unrolled || here) box(g, tx, ty, at.w, at.h, c.ink, 0, 0);
        else if (marked) box(g, tx, ty, at.w, at.h, mix(c.ink, c.bar, 0.14f), 0, 0);
        const ImU32 ink = unrolled || here ? c.bar : off ? mix(c.ink, c.bar, kDimmed) : c.ink;
        float left = 12;
        float room = at.w - 24;
        if (!lying) {
            const std::string chevron = chevronOf(face, it.side == 2);
            const float cw = textWidth(g, face, css, chevron);
            if (menu.unfolds()) text(g, face, css, at.h, it.side == 2 ? tx + at.w - 12 - cw : tx + 12 + (14 - cw) / 2, ty, ink, chevron);
            if (it.side == 3) {
                left += 14;
                room -= 14;
            } else if (menu.unfolds()) room -= cw + 8;
        }
        if (room > 0) text(g, face, css, at.h, tx + left, ty, ink, fitted(g, face, css, menu.title, room));
        if (unrolled) under = {g.X(tx), g.Y(ty), g.X(tx + at.w), g.Y(ty + at.h)};
        st.said[key] = menu.title + (unrolled ? " (déroulé)" : here ? " (montré)" : off ? " (éteint)" : "");
    }
    if (st.menuBar == static_cast<std::ptrdiff_t>(bar)) {
        st.menuBox = {g.X(x), g.Y(y), g.X(x + w), g.Y(y + h)};
        st.said[it.id] = it.menus[st.menuAt].id;
        if (const MenuLine* line = drawUnrolled(g, st, it, under, c)) chosen = line;
    } else st.said[it.id] = std::string();
    if (chosen) pickLine(st, bar, *chosen);
}

// Ce que le pointeur touche d'une fenêtre de plus : ses bords, qui la retaillent, un peu au-delà de sa boîte (.fw-grip) ; sa
// croix ; sa barre ; son contenu. r : sa boîte ; x, y : le pointeur, compté comme elle. Grisée, elle couvre ce qui est dessous,
// et rien ne l'atteint.
constexpr float kCross = 34;   // la largeur de sa croix
Grip gripAt(const Item& it, const ImVec4& r, const Hold& hold, float x, float y)
{
    x -= r.x;
    y -= r.y;
    const bool dimmed = flagOf(it.props, "dimmed", false);
    if (!dimmed && flagOf(it.props, "resizable", true)) {
        if (x >= r.z - 9 && x < r.z + 5 && y >= r.w - 9 && y < r.w + 5) return Grip::Corner;
        if (x >= 0 && x < r.z && y >= r.w - 4 && y < r.w + 4) return Grip::South;
        if (x >= r.z - 4 && x < r.z + 4 && y >= 0 && y < r.w) return Grip::East;
    }
    if (x < 0 || y < 0 || x >= r.z || y >= r.w) return Grip::None;
    if (dimmed || x < hold.b || x >= r.z - hold.b || y < hold.b || y >= r.w - hold.b) return Grip::Edge;
    if (y >= hold.y) return Grip::Inside;
    return flagOf(it.props, "closable", true) && x >= r.z - hold.b - kCross ? Grip::Cross : Grip::Bar;
}

// Le cadre d'une fenêtre (.fd-popup) : son ombre, son fond, sa barre — son titre, plus pâle quand elle n'est pas devant —, sa
// croix, son trait.
void drawFrame(const Ctx& g, State& st, const Item& it, const ImVec4& r)
{
    const float x = r.x;
    const float y = r.y;
    const float w = r.z;
    const float h = r.w;
    const Hold hold = holdOf(g, it, w, h);
    const float round = roundOf(g);
    const ImU32 edge = edgeOf(g, g.c->ink);
    const ImU32 ink = g.look.inked ? g.look.ink : inkOn(g, st.front == it.popup ? g.c->ink : g.c->slate);
    // Son ombre (box-shadow: 4px 4px 0) : ce qui en dépasse, à droite et en dessous.
    const ImVec2 a{g.X(x), g.Y(y)};
    const ImVec2 b{g.X(x + w), g.Y(y + h)};
    const float d = g.T(4);
    for (const bool aside : {true, false}) {
        g.dl->PushClipRect(aside ? ImVec2(b.x, a.y) : ImVec2(a.x, b.y), aside ? ImVec2(b.x + d, b.y + d) : ImVec2(b.x, b.y + d), true);
        g.dl->AddRectFilled({a.x + d, a.y + d}, {b.x + d, b.y + d}, col(g.c->dark ? IM_COL32(0, 0, 0, 46) : IM_COL32(24, 34, 46, 46)), round * g.k);
        g.dl->PopClipRect();
    }
    box(g, x, y, w, h, fillOf(g, g.c->paper), 0, 0, round);
    const float tall = hold.b + hold.bar;
    const float foot = g.Y(y + tall);
    slab(g, x, y, w, tall, g.look.filled ? mix(g.c->ink, g.look.fill, 0.10f) : g.c->panel2, round, ImDrawFlags_RoundTop);
    const bool closable = flagOf(it.props, "closable", true);
    if (closable) {
        const float cx = x + w - hold.b - kCross;
        const bool here = !st.veiled && !st.over.empty() && st.over.back() == it.popup && st.part == Grip::Cross && (st.drag.rank < 0 || st.drag.by == Grip::Cross);
        if (here) slab(g, cx, y + hold.b, kCross, hold.bar - 1, g.c->err, 0, 0);
        Ctx plain = g;   // sa croix ne prend ni la graisse, ni la pente, ni le corps des lettres du titre
        plain.look.weight = 0;
        plain.look.italic = false;
        text(g, lettered(plain, g.regular), 18, hold.bar - 1, cx, y + hold.b, here ? g.c->onColor : ink, "×", 1, kCross);
        st.zones[it.id + "/#croix"] = ImVec4(g.X(cx), g.Y(y + hold.b), g.X(cx + kCross), foot);
    }
    g.dl->AddRectFilled({a.x, foot - g.T(1)}, {b.x, foot}, col(edge));
    const Face face = lettered(g, g.bold);
    const float css = sizedOr(g, 13);
    const float room = (std::max)(0.0f, hold.w - 20 - (closable ? kCross : 0.0f));
    text(g, face, css, hold.bar - 1, x + hold.b + 10, y + hold.b, ink, fitted(g, face, css, popupTitle(it), room));
    box(g, x, y, w, h, 0, edge, hold.b, round);
    st.said[it.id] = popupTitle(it);
    // Où les essais la prennent : par sa barre, par ses bords ; et son contenu.
    const auto zone = [&](const char* name, float x0, float y0, float x1, float y1) { st.zones[it.id + name] = ImVec4(g.X(x0), g.Y(y0), g.X(x1), g.Y(y1)); };
    zone("", x + hold.x, y + hold.y, x + hold.x + hold.w, y + hold.y + hold.h);
    zone("/#titre", x + hold.b, y + hold.b, x + w - hold.b - (closable ? kCross : 0.0f), y + tall);
    if (!flagOf(it.props, "resizable", true)) return;
    zone("/#droite", x + w - 4, y, x + w + 4, y + h);
    zone("/#bas", x, y + h - 4, x + w, y + h + 4);
    zone("/#coin", x + w - 9, y + h - 9, x + w + 5, y + h + 5);
}

// ----------------------------------------------------------------------------------------------------------------------
// Les traits et les formes : ce qui décore une vue, sans rien montrer d'une variable (web/js/decor.js)
// ----------------------------------------------------------------------------------------------------------------------
//
// Les calculs sont ceux de la page, dans le même ordre et sous les mêmes noms, mais en pixels de la fenêtre : la boîte y est
// posée sur des pixels entiers, une épaisseur y est un nombre entier de pixels. Ce que la page confie au navigateur — un
// dégradé, une ombre portée, des bouts ronds — est refait ici. Qui change l'un change l'autre :
// tests/test_vue_bureau_decors.py compare les deux dessins.

using Points = std::vector<ImVec2>;

// Où pointent un triangle, une flèche (turnOf).
std::string figureOf(const JsonValue& props) { return oneOf(textOf(props, "figure"), {"ellipse", "triangle", "diamond", "hexagon", "arrow"}, "rect"); }
std::string turnOf(const JsonValue& props) { return oneOf(textOf(props, "turn"), {"up", "right", "down", "left"}, figureOf(props) == "arrow" ? "right" : "up"); }

// La bordure d'une forme, d'un cadre, en pixels du modèle (rimOf).
float rimOf(const Ctx& g, const JsonValue& props)
{
    const float said = edgeWidth(g, 1);
    return said > 0 ? (std::max)(leastOf(props), said) : 0.0f;
}

// Chacun des deux filets d'un trait double : le tiers de son épaisseur (thinOf).
float thinOf(float thick) { return (std::max)(1.0f, std::floor(thick / 3 + 0.5f)); }

// Les coins d'une forme dans une boîte de w sur h, dans le sens des aiguilles d'une montre (cornersOf) : un triangle, une
// flèche sont dessinés pointe en haut, puis tournés.
Points cornersOf(const std::string& figure, const std::string& turn, float w, float h)
{
    if (figure == "diamond") return {{w / 2, 0}, {w, h / 2}, {w / 2, h}, {0, h / 2}};
    if (figure == "hexagon") {
        const float q = (std::min)(w / 4, h / 2);
        return {{q, 0}, {w - q, 0}, {w, h / 2}, {w - q, h}, {q, h}, {0, h / 2}};
    }
    if (figure != "triangle" && figure != "arrow") return {{0, 0}, {w, 0}, {w, h}, {0, h}};
    const bool lying = turn == "left" || turn == "right";
    const float a = lying ? h : w;   // sa largeur et sa hauteur, pointe en haut
    const float b = lying ? w : h;
    const float head = 0.6f * (std::min)(a, b);
    Points points{{a / 2, 0}, {a, b}, {0, b}};
    if (figure == "arrow") points = {{a / 2, 0}, {a, head}, {a * 0.74f, head}, {a * 0.74f, b}, {a * 0.26f, b}, {a * 0.26f, head}, {0, head}};
    for (ImVec2& p : points) {
        if (turn == "right") p = {w - p.y, p.x};
        else if (turn == "down") p = {w - p.x, h - p.y};
        else if (turn == "left") p = {p.y, h - p.x};
    }
    return points;
}

// Un contour rentré de d pixels (shrink) : chaque côté avance vers l'intérieur, et deux voisins se rejoignent où ils se
// croisent alors.
Points shrink(const Points& points, float d)
{
    if (d <= 0) return points;
    struct Side {
        float x, y, ux, uy;
    };
    const std::size_t n = points.size();
    const auto side = [&](std::size_t k) {
        const ImVec2 p = points[k % n];
        const ImVec2 q = points[(k + 1) % n];
        const float length = (std::max)(1e-6f, std::hypot(q.x - p.x, q.y - p.y));
        const float ux = (q.x - p.x) / length;
        const float uy = (q.y - p.y) / length;
        return Side{p.x - uy * d, p.y + ux * d, ux, uy};
    };
    Points out;
    for (std::size_t k = 0; k < n; ++k) {
        const Side a = side(k + n - 1);
        const Side b = side(k);
        const float cross = a.ux * b.uy - a.uy * b.ux;
        const float t = std::fabs(cross) < 1e-6f ? 0.0f : ((b.x - a.x) * b.uy - (b.y - a.y) * b.ux) / cross;
        out.push_back(std::fabs(cross) < 1e-6f ? ImVec2(b.x, b.y) : ImVec2(a.x + a.ux * t, a.y + a.uy * t));
    }
    return out;
}

// Un contour fermé, rentré de « inset » (outlineOf) : une ellipse et des coins arrondis sont suivis d'assez près pour que
// leurs cordes ne se voient pas.
Points outlineOf(const std::string& figure, const std::string& turn, float w, float h, float radius, float inset)
{
    constexpr int kArc = 12;
    constexpr int kRound = 96;
    if (figure != "ellipse" && figure != "rect") return shrink(cornersOf(figure, turn, w, h), inset);
    Points points;
    const auto on = [&](float cx, float cy, float a, float b, double angle) {
        points.push_back({cx + a * static_cast<float>(std::cos(angle)), cy + b * static_cast<float>(std::sin(angle))});
    };
    if (figure == "ellipse") {
        for (int k = 0; k < kRound; ++k) on(w / 2, h / 2, (std::max)(0.0f, w / 2 - inset), (std::max)(0.0f, h / 2 - inset), 2 * kPi * k / kRound - kPi / 2);
        return points;
    }
    const float x1 = (std::max)(inset, w - inset);
    const float y1 = (std::max)(inset, h - inset);
    const float r = (std::max)(0.0f, (std::min)(radius, (std::min)(w, h) / 2) - inset);
    if (r < 0.5f) return {{inset, inset}, {x1, inset}, {x1, y1}, {inset, y1}};
    const ImVec2 hubs[] = {{inset + r, inset + r}, {x1 - r, inset + r}, {x1 - r, y1 - r}, {inset + r, y1 - r}};
    for (int corner = 0; corner < 4; ++corner)
        for (int k = 0; k <= kArc; ++k) on(hubs[corner].x, hubs[corner].y, r, r, kPi * (1 + corner / 2.0 + k / (2.0 * kArc)));
    return points;
}

// Les facettes d'un relief, entre deux contours du même nombre de points (facetsOf) : ce que chacune reçoit de la lumière, qui
// vient d'en haut à gauche — 1, un bord du haut ; -1, un bord du bas —, et ses points, l'intérieur au retour.
struct Facet {
    float light = 0;
    Points points;
};
std::vector<Facet> facetsOf(const Points& outer, const Points& inner, bool sunken)
{
    const std::size_t n = outer.size();
    std::vector<float> lights;
    for (std::size_t k = 0; k < n; ++k) {
        const float dx = outer[(k + 1) % n].x - outer[k].x;
        const float dy = outer[(k + 1) % n].y - outer[k].y;
        const float light = std::floor((std::max)(-1.0f, (std::min)(1.0f, (dx - dy) / (std::max)(1e-6f, std::hypot(dx, dy)))) * 8 + 0.5f) / 8;
        lights.push_back(sunken ? -light : light);
    }
    std::size_t start = 0;
    while (start < n && lights[start] == lights[(start + n - 1) % n]) ++start;
    std::vector<Facet> out;
    for (std::size_t first = start; start < n && first < start + n;) {
        std::size_t last = first;
        while (last + 1 < start + n && lights[(last + 1) % n] == lights[first % n]) ++last;
        Facet facet;
        facet.light = lights[first % n];
        for (std::size_t k = first; k <= last + 1; ++k) facet.points.push_back(outer[k % n]);
        for (std::size_t k = last + 2; k-- > first;) facet.points.push_back(inner[k % n]);
        out.push_back(std::move(facet));
        first = last + 1;
    }
    return out;
}

// Ce qui se répète le long d'un trait, pour une épaisseur : ses morceaux, et le pas de l'un au suivant. Un point est un
// morceau sans longueur, que son bout rond dessine.
struct Beat {
    std::vector<std::pair<float, float>> pieces;
    float step = 0;
};
Beat beatOf(const std::string& dash, float thick)
{
    const float u = (std::max)(2.0f, thick);
    if (dash == "dash") return {{{0.0f, 3 * u}}, 5 * u};
    if (dash == "dot") return {{{0.0f, 0.0f}}, 2 * u};
    return {{{0.0f, 3 * u}, {4.5f * u, 5.5f * u}}, 7 * u};
}

// Les morceaux d'un trait de cette longueur (piecesOf) : il commence et finit par un morceau entier, et c'est l'écart qui
// s'étire.
std::vector<std::pair<float, float>> piecesOf(const std::string& dash, float thick, float length)
{
    if (dash != "dash" && dash != "dot" && dash != "dashdot") return {{0.0f, length}};
    const Beat beat = beatOf(dash, thick);
    const float tail = beat.pieces[0].second;
    if (length <= tail) return {{0.0f, length}};
    const float n = (std::max)(1.0f, std::floor((length - tail) / beat.step + 0.5f));
    const float pace = (length - tail) / n;
    std::vector<std::pair<float, float>> out;
    for (float k = 0; k < n; ++k)
        for (const auto& [a, b] : beat.pieces) {
            const float from = k * pace + (a > 0 ? tail + (a - tail) * pace / beat.step : 0.0f);
            out.push_back({from, from + (b - a)});
        }
    out.push_back({length - tail, length});
    return out;
}

// Les mêmes morceaux le long d'un contour fermé (rimPieces) : des lignes brisées ; un point n'en a qu'un.
std::vector<Points> rimPieces(const Points& points, const std::string& dash, float thick)
{
    const std::size_t n = points.size();
    std::vector<float> at{0.0f};
    for (std::size_t k = 0; k < n; ++k) at.push_back(at[k] + std::hypot(points[(k + 1) % n].x - points[k].x, points[(k + 1) % n].y - points[k].y));
    const float length = at[n];
    std::vector<Points> out;
    if (!(length > 0)) return out;
    const Beat beat = beatOf(dash, thick);
    const float count = (std::max)(1.0f, std::floor(length / beat.step + 0.5f));
    const float wide = length / count / beat.step;
    const auto spotAt = [&](float t) {
        std::size_t k = 0;
        while (k < n - 1 && at[k + 1] < t) ++k;
        const float part = at[k + 1] > at[k] ? (t - at[k]) / (at[k + 1] - at[k]) : 0.0f;
        const ImVec2 p = points[k];
        const ImVec2 q = points[(k + 1) % n];
        return ImVec2(p.x + (q.x - p.x) * part, p.y + (q.y - p.y) * part);
    };
    for (float k = 0; k < count; ++k)
        for (const auto& [a, b] : beat.pieces) {
            const float from = (k * beat.step + a) * wide;
            const float to = (k * beat.step + b) * wide;
            Points piece{spotAt(from)};
            for (std::size_t i = 1; i < n; ++i)
                if (at[i] > from && at[i] < to) piece.push_back(points[i]);
            if (b > a) piece.push_back(spotAt((std::min)(to, length)));
            out.push_back(std::move(piece));
        }
    return out;
}

// De quoi peindre un trait, une forme : où elle est, en pixels entiers de la fenêtre, ce qui la décale (l'ombre), et la
// couleur qui remplace alors toutes les siennes.
struct Brush {
    const Ctx& g;
    ImVec2 corner;
    float w = 0;
    float h = 0;
    ImVec2 shift{0, 0};
    ImU32 cast = 0;

    ImU32 tint(ImU32 c) const { return cast ? cast : col(c); }
    Points placed(const Points& points) const
    {
        Points out;
        for (const ImVec2& p : points) out.push_back({corner.x + shift.x + p.x, corner.y + shift.y + p.y});
        return out;
    }
    // Un rectangle droit, peint pour ce qu'il couvre de chaque pixel : un trait, un filet, une plaque restent nets quel que soit
    // le moteur de rendu, quand leurs bords tombent sur des pixels entiers ; et un tiret finit où il finit.
    void bar(ImVec2 a, ImVec2 b, ImU32 c) const
    {
        struct Span {
            float from, to, part;
        };
        const auto spans = [](float from, float to, Span out[3]) {
            const auto near_whole = [](float v) { return std::fabs(v - std::floor(v + 0.5f)) < 0.02f ? std::floor(v + 0.5f) : v; };
            from = near_whole(from);
            to = near_whole(to);
            const float in = std::ceil(from);
            const float end = std::floor(to);
            if (to <= from) return 0;
            if (in > end) {   // tout entier dans un pixel
                out[0] = {end, in, to - from};
                return 1;
            }
            int n = 0;
            if (in > from) out[n++] = {std::floor(from), in, in - from};
            if (end > in) out[n++] = {in, end, 1};
            if (to > end) out[n++] = {end, std::ceil(to), to - end};
            return n;
        };
        Span across[3];
        Span down[3];
        const int columns = spans((std::min)(a.x, b.x), (std::max)(a.x, b.x), across);
        const int rows = spans((std::min)(a.y, b.y), (std::max)(a.y, b.y), down);
        for (int i = 0; i < columns; ++i) {
            for (int j = 0; j < rows; ++j) {
                const float alpha = static_cast<float>(c >> 24) * across[i].part * down[j].part;
                g.dl->AddRectFilled({across[i].from, down[j].from}, {across[i].to, down[j].to}, (c & 0x00FFFFFFu) | (static_cast<ImU32>(alpha + 0.5f) << 24));
            }
        }
    }
    // Quatre coins d'un rectangle droit, dans le sens des aiguilles d'une montre depuis celui du haut à gauche.
    static bool upright(const Points& at)
    {
        const auto same = [](float a, float b) { return std::fabs(a - b) < 0.01f; };
        return at.size() == 4 && same(at[0].y, at[1].y) && same(at[1].x, at[2].x) && same(at[2].y, at[3].y) && same(at[3].x, at[0].x) && at[1].x >= at[0].x && at[2].y >= at[1].y;
    }
    // Une surface : convexe, sauf une flèche et les facettes d'un relief.
    void fill(const Points& points, ImU32 c, bool convex = true) const
    {
        const Points at = placed(points);
        if (at.size() < 3) return;
        if (upright(at)) bar(at[0], at[2], tint(c));
        else if (convex) g.dl->AddConvexPolyFilled(at.data(), static_cast<int>(at.size()), tint(c));
        else g.dl->AddConcavePolyFilled(at.data(), static_cast<int>(at.size()), tint(c));
    }
    // Une ligne brisée, ouverte ou fermée, son trait à cheval sur elle ; un point seul est un disque, un morceau droit un
    // rectangle : ses bouts y sont lissés comme ses côtés, ce qu'une ligne brisée ne fait pas. Le pourtour d'un rectangle est
    // fait de quatre, qui ne se recouvrent pas.
    void stroke(const Points& points, ImU32 c, float thick, bool closed = false) const
    {
        const Points at = placed(points);
        if (at.size() == 1) g.dl->AddCircleFilled(at[0], thick / 2, tint(c), (std::max)(16, g.dl->_CalcCircleAutoSegmentCount(thick / 2)));
        else if (at.size() == 2) {
            const ImVec2 p = at[0];
            const ImVec2 q = at[1];
            const float m = thick / 2;
            if (std::fabs(p.y - q.y) < 0.01f) return bar({p.x, p.y - m}, {q.x, p.y + m}, tint(c));
            if (std::fabs(p.x - q.x) < 0.01f) return bar({p.x - m, p.y}, {p.x + m, q.y}, tint(c));
            const float half = m / (std::max)(1e-6f, std::hypot(q.x - p.x, q.y - p.y));
            const ImVec2 off{(p.y - q.y) * half, (q.x - p.x) * half};
            const ImVec2 slant[] = {{p.x - off.x, p.y - off.y}, {q.x - off.x, q.y - off.y}, {q.x + off.x, q.y + off.y}, {p.x + off.x, p.y + off.y}};
            g.dl->AddConvexPolyFilled(slant, 4, tint(c));
        } else if (closed && upright(at) && at[1].x - at[0].x >= thick && at[2].y - at[1].y >= thick) {
            const float m = thick / 2;
            const ImVec2 p = at[0];
            const ImVec2 q = at[2];
            bar({p.x - m, p.y - m}, {q.x + m, p.y + m}, tint(c));
            bar({p.x - m, q.y - m}, {q.x + m, q.y + m}, tint(c));
            bar({p.x - m, p.y + m}, {p.x + m, q.y - m}, tint(c));
            bar({q.x - m, p.y + m}, {q.x + m, q.y - m}, tint(c));
        } else g.dl->AddPolyline(at.data(), static_cast<int>(at.size()), tint(c), thick, closed ? ImDrawFlags_Closed : ImDrawFlags_None);
    }
};

// Le ton d'une facette (toneOf) : celui de ce qui porte le relief, éclairci ou assombri (--bevel-light, --bevel-dark).
ImU32 facetTone(const Ctx& g, ImU32 tone, float light)
{
    if (light > 0) return mix(rgb(0xffffff), tone, (g.c->dark ? 0.26f : 0.60f) * light);
    return light < 0 ? mix(rgb(0x000000), tone, (g.c->dark ? 0.52f : 0.36f) * -light) : tone;
}

// Une forme, ou le pourtour d'un cadre (figureParts). face, line, tone : son fond, son trait, ce qui porte son relief ; un
// fond à zéro : on voit au travers. fade : la couleur du bas de son fond, ou zéro. gap : ce que le titre d'un cadre prend du
// bord du haut, où rien ne se trace — du premier au second, comptés de sa boîte ; égaux : rien.
void paintFigure(const Brush& b, const JsonValue& props, bool frame, ImU32 face, ImU32 fade, ImU32 line, ImU32 tone, ImVec2 gap = {0, 0})
{
    const Ctx& g = b.g;
    const std::string figure = frame ? "rect" : figureOf(props);
    const std::string turn = turnOf(props);
    const std::string relief = reliefOf(props);
    const std::string dash = dashOf(props);
    const float rim = rimOf(g, props) > 0 ? g.T(rimOf(g, props)) : 0.0f;
    const float radius = roundOf(g) * g.k;
    const auto at = [&](float inset) { return outlineOf(figure, turn, b.w, b.h, radius, inset); };
    if (face >> 24) {
        const float inset = b.cast || (relief == "flat" && dash != "solid") ? 0.0f : rim / 2;
        const int first = g.dl->VtxBuffer.Size;
        b.fill(at(inset), face, figure != "arrow");
        const float top = b.corner.y + inset;
        if ((fade >> 24) && !b.cast) ImGui::ShadeVertsLinearColorGradientKeepAlpha(g.dl, first, g.dl->VtxBuffer.Size, {0, top}, {0, top + b.h - 2 * inset}, col(face), col(fade));
        if (b.cast) return;   // l'ombre d'une forme pleine est celle de sa surface
        // Où le titre interrompt le trait, le fond va jusqu'au bord.
        if (gap.y > gap.x && inset > 0) g.dl->AddRectFilled({b.corner.x + gap.x, b.corner.y}, {b.corner.x + gap.y, b.corner.y + std::ceil(inset)}, col(face));
    }
    if (rim <= 0) return;
    const auto edge = [&] {
        if (relief != "flat" && !b.cast) {
            // Le ton de ce qui porte le relief, sous les facettes : la couture de deux voisines ne laisse pas voir le fond.
            b.stroke(at(rim / 2), tone, rim, true);
            const auto facets = [&](float from, float to, bool sunken) {
                for (const Facet& facet : facetsOf(at(from), at(to), sunken)) b.fill(facet.points, facetTone(g, tone, facet.light), false);
            };
            if (relief == "etched") {
                const float half = std::floor(rim / 2 + 0.5f);   // un sillon : son bord extérieur descend, l'intérieur remonte
                facets(0, half, true);
                facets(half, rim, false);
            } else {
                facets(0, rim, relief == "sunken");
                const float hair = g.T(1);   // un filet autour : le bord que la lumière touche se voit aussi sur un fond clair
                b.stroke(at(hair / 2), g.c->dark ? IM_COL32(0, 0, 0, 56) : IM_COL32(24, 34, 46, 56), hair, true);
            }
        } else if (dash == "double") {
            const float thin = g.T(thinOf(rimOf(g, props)));
            for (const float inset : {thin / 2, rim - thin / 2}) b.stroke(at(inset), line, thin, true);
        } else if (dash != "solid") {
            for (const Points& piece : rimPieces(at(rim / 2), dash, rim)) {
                // Un point que le titre couperait en deux n'y est pas.
                const ImVec2 p = piece.front();
                if (piece.size() > 1 || gap.y <= gap.x || p.y >= rim || p.x <= gap.x - rim || p.x >= gap.y + rim) b.stroke(piece, line, rim);
            }
        } else b.stroke(at(rim / 2), line, rim, true);
    };
    if (gap.y <= gap.x) return edge();
    // Tout sauf le passage du titre, dans l'épaisseur du bord du haut : à sa gauche, à sa droite, au-dessous. Ces découpes ont
    // des bords entiers : SDL tronque leur largeur et leur hauteur.
    const float out = std::ceil(9 * g.k);
    const float x0 = std::floor(b.corner.x + b.shift.x);
    const float y0 = std::floor(b.corner.y + b.shift.y);
    const float foot = y0 + rim + 1;
    const ImVec4 bands[] = {{x0 - out, y0 - out, x0 + gap.x, foot}, {x0 + gap.y, y0 - out, x0 + b.w + out, foot}, {x0 - out, foot, x0 + b.w + out, y0 + b.h + out}};
    for (const ImVec4& band : bands) {
        g.dl->PushClipRect({band.x, band.y}, {band.z, band.w}, true);
        edge();
        g.dl->PopClipRect();
    }
}

// Un trait (lineOf, strokesOf, halvesOf, lineParts). En relief, il a deux moitiés : l'une dans la lumière, l'autre dans l'ombre.
void paintLine(const Brush& b, const JsonValue& props, ImU32 line, ImU32 tone)
{
    const Ctx& g = b.g;
    const std::string way = wayOf(props);
    const std::string dash = dashOf(props);
    const float thick = g.T(thickOf(props));
    const float m = thick / 2;
    // Couché ou debout, au milieu de sa boîte, son bord sur un pixel entier ; en diagonale, d'un coin à l'autre.
    const auto middle = [&](float room) { return std::floor(room / 2 - m + 0.5f) + m; };
    ImVec2 from{0, middle(b.h)};
    ImVec2 to{b.w, from.y};
    if (way == "v") {
        from = {middle(b.w), 0};
        to = {from.x, b.h};
    } else if (way != "h") {
        const float right = (std::max)(m, b.w - m);
        const float bottom = (std::max)(m, b.h - m);
        from = {m, way == "down" ? m : bottom};
        to = {right, way == "down" ? bottom : m};
    }
    const float length = std::hypot(to.x - from.x, to.y - from.y);
    const float ux = length > 0 ? (to.x - from.x) / length : 1.0f;
    const float uy = length > 0 ? (to.y - from.y) / length : 0.0f;
    const auto at = [&](float t, float off) { return ImVec2(from.x + ux * t - uy * off, from.y + uy * t + ux * off); };
    const std::string ends = textOf(props, "ends");
    const bool start = ends == "start" || ends == "both";
    const bool end = ends == "end" || ends == "both";
    const Head tip = headOf(thickOf(props));
    const float room = (std::min)(tip.length * g.k, length / 2);
    const float half = tip.half * room / tip.length;
    const float a = start ? room * 0.8f : 0.0f;
    const float z = length - (end ? room * 0.8f : 0.0f);
    const auto run = [&](float off, float wide, ImU32 c) {
        for (const auto& [p, q] : piecesOf(dash, thick, (std::max)(0.0f, z - a))) {
            if (dash == "dot") b.stroke({at(a + (p + q) / 2, off)}, c, wide);
            else b.stroke({at(a + p, off), at(a + q, off)}, c, wide);
        }
    };
    if (reliefOf(props) != "flat") {
        // Le côté qui regarde la lumière : au-dessus d'un trait couché, à gauche d'un trait debout.
        const float lit = uy - ux <= 0 ? -1.0f : 1.0f;
        const float up = reliefOf(props) == "raised" ? 1.0f : -1.0f;
        const float front = std::ceil(thick / 2);
        const float rest = thick - front;
        run(lit * (thick - front) / 2, front, facetTone(g, tone, up));
        if (rest > 0) run(-lit * (thick - rest) / 2, rest, facetTone(g, tone, -up));
        return;
    }
    if (dash == "double") {
        const float thin = g.T(thinOf(thickOf(props)));
        for (const float off : {-(thick - thin) / 2, (thick - thin) / 2}) run(off, thin, line);
    } else run(0, thick, line);
    const auto head = [&](float t, float back) { b.fill({at(t, 0), at(t + back, back > 0 ? -half : half), at(t + back, back > 0 ? half : -half)}, line); };
    if (start) head(0, room);
    if (end) head(length, -room);
}

// Un cadre qui a un relief, une ombre, un dégradé ou un trait qui n'est pas plein se dessine comme une forme, et son trait
// s'interrompt sous son titre ; de même un cadre titré posé sur une forme (over). Tout autre a derrière son titre le papier de la
// fenêtre (drawnFrame, decor.js).
bool drawnFrame(const Ctx& g, const Item& it)
{
    ImU32 fade = 0;
    return reliefOf(it.props) != "flat" || dashOf(it.props) != "solid" || flagOf(it.props, "shadow", false) || saidColor(*g.c, textOf(it.props, "fade"), fade) ||
           (it.over && !textOf(it.props, "text").empty());
}

// Un trait, une forme, le pourtour d'un cadre, dans la boîte x, y, w, h, avec son ombre portée : un peu plus bas, floue comme
// l'est celle de la page (.fd-cast : drop-shadow(0 2px 2.5px rgba(var(--shade), 0.4))). gap : le passage du titre d'un cadre,
// compté de sa boîte, en pixels du modèle.
void drawArt(const Ctx& g, const Item& it, float x, float y, float w, float h, ImVec2 gap = {0, 0})
{
    const bool frame = it.kind == "frame";
    const bool isLine = it.kind == "line";
    ImU32 fade = 0;
    if (!isLine && !saidColor(*g.c, textOf(it.props, "fade"), fade)) fade = 0;
    const bool bare = isLine || flagOf(it.props, "hollow", false) || (frame && !g.look.filled && !fade);
    const ImU32 face = fillOf(g, g.c->panel);
    ImU32 line = edgeOf(g, g.c->ink);
    ImU32 tone = edgeOf(g, bare ? g.c->paper : face);
    if (ImU32 ink = 0; isLine && saidColor(*g.c, textOf(it.props, "color"), ink)) line = tone = ink;
    Brush b{g, {g.X(x), g.Y(y)}};
    b.w = (std::max)(1.0f, g.X(x + w) - b.corner.x);
    b.h = (std::max)(1.0f, g.Y(y + h) - b.corner.y);
    const auto paint = [&] {
        if (isLine) paintLine(b, it.props, line, tone);
        else paintFigure(b, it.props, frame, bare ? 0 : face, fade, line, tone, {g.X(x + gap.x) - g.X(x), g.X(x + gap.y) - g.X(x)});
    };
    if (flagOf(it.props, "shadow", false)) {
        // Une loi normale, en seize copies décalées et presque transparentes : ensemble, elles ont l'opacité de l'ombre, 0,4. Une
        // carte graphique arrondit chaque couche ; seize, à 8/255, sont celles où ces arrondis ne se voient pas.
        constexpr int kCopies = 16;
        const float blur = 2.5f * g.k;
        const ImU32 shade = g.c->dark ? rgb(0x000000) : rgb(0x18222e);
        const auto copies = [&] {
            for (int k = 0; k < kCopies; ++k) {
                const double reach = blur * std::sqrt(-2 * std::log(1 - (k + 0.5) / kCopies));
                b.shift = {static_cast<float>(reach * std::cos(2.399963 * k)), 2 * g.k + static_cast<float>(reach * std::sin(2.399963 * k))};
                paint();
            }
        };
        b.cast = col((shade & 0x00FFFFFFu) | (8u << 24));
        // Sous une forme pleine, on ne la voit pas : pour un rectangle, seul ce qui l'entoure est dessiné.
        const float out = std::ceil(4 * blur + 2 * g.k);
        const float in = (std::min)(std::ceil((std::min)(b.w, b.h) / 2), std::ceil(roundOf(g) * g.k) + 1);
        if (!bare && (frame || figureOf(it.props) == "rect")) {
            const float x0 = b.corner.x;
            const float y0 = b.corner.y;
            const float x1 = x0 + b.w;
            const float y1 = y0 + b.h;
            const ImVec4 bands[] = {{x0 - out, y0 - out, x1 + out, y0 + in}, {x0 - out, y1 - in, x1 + out, y1 + out}, {x0 - out, y0 + in, x0 + in, y1 - in}, {x1 - in, y0 + in, x1 + out, y1 - in}};
            for (const ImVec4& band : bands) {
                g.dl->PushClipRect({band.x, band.y}, {band.z, band.w}, true);
                copies();
                g.dl->PopClipRect();
            }
        } else copies();
        b.shift = {0, 0};
        b.cast = 0;
    }
    paint();
}

SDL_Texture* greyImage(State& st, const std::string& src);

void drawDecor(const Ctx& g0, State& st, const Item& it, const ImVec4& r, const Look& look)
{
    // Un décor n'a pas de corps dont la palette changerait : chacun de ses réglages porte sur ce que sa règle nomme. Sa
    // police, elle, vaut pour tout ce qu'il écrit.
    Ctx g = g0;
    g.look = look;
    dressFonts(g, look);
    const Vue& vue = st.vue;
    const float x = r.x;
    const float y = r.y;
    const float w = r.z;
    const float h = r.w;
    if (it.kind == "frame") {
        // Ce qu'on lui règle : son fond ; son trait — couleur, épaisseur, arrondi — ; les lettres de son titre et leur
        // couleur ; son relief, le style de son trait, son ombre, un dégradé. Le titre est à cheval sur le bord du haut, sur le
        // papier de la fenêtre ; d'un cadre qui se dessine, il interrompt le trait et ne cache rien de ce qui est derrière lui, sauf
        // sur un fond réglé où il ne se lirait pas.
        const std::string title = textOf(it.props, "text");
        const bool art = drawnFrame(g, it);
        if (!art) box(g, x, y, w, h, g.look.filled ? g.look.fill : 0, edgeOf(g, g.c->ink), edgeWidth(g, 1), roundOf(g));
        else if (title.empty()) drawArt(g, it, x, y, w, h);
        if (!title.empty()) {
            const Face face = lettered(g, g.bold);
            const float css = sizedOr(g, 12);
            const float line = 1.4f * css;
            const float top = y - (g.look.size > 0 ? 0.72f * css : 9.0f);
            const std::string shown = fitted(g, face, css, title, (std::max)(10.0f, w - 30));
            const float tw = textWidth(g, face, css, shown);
            if (art) drawArt(g, it, x, y, w, h, {10, tw + 20});
            const int apart = g.look.onFill;   // l'encre qui se lirait sur son fond : 1, la sombre ; 2, la claire ; 3, celle des couleurs
            if (!art || apart == 3 || apart == (g.c->dark ? 1 : 2)) box(g, x + 10, top, tw + 10, line, g.c->paper, 0, 0);
            text(g, face, css, line, x + 15, top, g.look.inked ? g.look.ink : g.c->ink, shown);
        }
        st.said[it.id] = title;
    } else if (it.kind == "line" || it.kind == "shape") {
        drawArt(g, it, x, y, w, h);
        st.said[it.id] = it.kind == "line" ? wayOf(it.props) : figureOf(it.props);
    } else if (it.kind == "panel") {
        // Son titre, s'il en a un : une barre en dedans de sa bordure, un filet dessous. Avec un fond réglé, elle est ce
        // fond mêlé de 10 % d'encre.
        const Hold hold = holdOf(g, it, w, h);
        const ImU32 edge = edgeOf(g, g.c->ink);
        box(g, x, y, w, h, fillOf(g, g.c->panel), 0, 0, roundOf(g));
        const std::string title = textOf(it.props, "text");
        if (!title.empty()) {
            const float tall = hold.b + hold.bar;
            const float foot = g.Y(y + tall);
            slab(g, x, y, w, tall, g.look.filled ? mix(g.c->ink, g.look.fill, 0.10f) : g.c->panel2, roundOf(g), ImDrawFlags_RoundTop);
            g.dl->AddRectFilled({g.X(x), foot - g.T(1)}, {g.X(x + w), foot}, col(edge));
            const float room = (std::max)(0.0f, hold.w - 20);
            text(g, lettered(g, g.bold), sizedOr(g, 13), hold.bar - 1, x + hold.b + 10, y + hold.b, g.look.inked ? g.look.ink : inkOn(g, g.c->ink), fitted(g, lettered(g, g.bold), sizedOr(g, 13), title, room));
        }
        box(g, x, y, w, h, 0, edge, hold.b, roundOf(g));
        st.said[it.id] = title;
    } else if (isPopup(it)) {
        drawFrame(g, st, it, r);
    } else if (it.kind == "tabs") {
        drawTabs(g, st, it, r, holdOf(g, it, w, h));
    } else if (it.kind == "menu") {
        drawMenu(g, st, it, r);
    } else if (it.kind == "label") {
        // Ce qu'on lui règle en plus de ses lettres : un fond, une bordure, l'arrondi de ses coins.
        const LabelLook label = labelLook(g, it);
        if (label.boxed) box(g, x, y, w, h, g.look.filled ? g.look.fill : 0, label.bw > 0 ? edgeOf(g, inkOn(g, g.c->ink)) : 0, label.bw, roundOf(g));
        for (std::size_t k = 0; k < label.lines.size(); ++k)
            text(g, label.face, label.css, label.lineH, x + label.pad, y + label.padY + label.lineH * static_cast<float>(k), label.color, label.lines[k], label.align, label.width - 2 * label.pad);
        st.said[it.id] = label.content;
    } else if (it.kind == "image") {
        const std::string src = textOf(it.props, "src");
        const Texture* image = imageOf(st, src);
        if (!image) {
            // Sans fichier, ou d'un format que la fenêtre ne lit pas : sa place, et ce qu'elle devait montrer.
            dashedBox(g, x, y, w, h, g.c->slate2);
            const std::string note = src.empty() ? std::string("Image") : orElse(textOf(it.props, "alt"), src);
            text(g, g.regular, 12, h, x, y, g.c->slate, fitted(g, g.regular, 12, note, w - 8), 1, w);
            st.said[it.id] = src.empty() ? std::string() : "? " + src;
            return;
        }
        // Ce qu'on lui règle : une bordure, en dedans de sa boîte, et l'arrondi de ses coins. Dans ce que la bordure laisse
        // d'une boîte dont la largeur et la hauteur sont réglées, l'image garde ses proportions, centrée ; ses coins ne
        // s'arrondissent que si elle remplit sa boîte. Grisée, elle est sans couleur : c'est son double qu'on dessine.
        const bool edged = g.look.edged || g.look.edgeW >= 0;
        const float bw = !edged ? 0.0f : g.look.edgeW >= 0 ? g.look.edgeW : 1.0f;
        const float cw = (std::max)(0.0f, w - 2 * bw);
        const float ch = (std::max)(0.0f, h - 2 * bw);
        float iw = cw;
        float ih = ch;
        if (image->w > 0 && image->h > 0) {
            const float fit = (std::min)(cw / image->w, ch / image->h);
            iw = image->w * fit;
            ih = image->h * fit;
        }
        const float ix = x + bw + (cw - iw) / 2;
        const float iy = y + bw + (ch - ih) / 2;
        SDL_Texture* shown = image->texture;
        if (drawTone.grey)
            if (SDL_Texture* grey = greyImage(st, src)) shown = grey;
        const ImVec2 a{g.X(ix), g.Y(iy)};
        const ImVec2 b{g.X(ix + iw), g.Y(iy + ih)};
        const float inner = cw - iw < 0.5f && ch - ih < 0.5f ? (std::min)(roundOf(g, bw) * g.k, (std::min)(b.x - a.x, b.y - a.y) / 2) : 0.0f;
        if (b.x > a.x && b.y > a.y) {
            const ImU32 tint = imageTint();
            const ImTextureRef picture(static_cast<ImTextureID>(reinterpret_cast<std::uintptr_t>(shown)));
            if (inner >= 0.5f) g.dl->AddImageRounded(picture, a, b, {0, 0}, {1, 1}, tint, inner);
            else g.dl->AddImage(picture, a, b, {0, 0}, {1, 1}, tint);
        }
        if (bw > 0) box(g, x, y, w, h, 0, edgeOf(g, g.c->ink), bw, roundOf(g));
        st.said[it.id] = src;
    } else if (it.kind == "html" || !isDecorKind(it.kind)) {
        // Un bloc de HTML ne se dessine que dans la fenêtre d'un navigateur ; un élément que cette fenêtre ne connaît pas
        // encore, pas davantage : sa place, et ce qu'il est.
        const std::string note = it.kind == "html" ? std::string("Bloc HTML") : "? " + orElse(textOf(it.props, "label"), it.kind);
        dashedBox(g, x, y, w, h, g.c->slate2);
        text(g, g.regular, 12, h, x, y, g.c->slate, fitted(g, g.regular, 12, note, w - 8), 1, w);
        st.said[it.id] = note;
    } else if (it.kind == "nav") {
        if (vue.screens.empty()) {
            dashedBox(g, x, y, w, h, g.c->slate2);
            text(g, g.regular, 12, h, x + 8, y, g.c->slate, "Barre d'écrans");
            return;
        }
        float W = 0;
        float H = 0;
        const std::size_t current = screenNow(st);
        for (const NavTab& tab : navTabs(g, vue, it, W, H)) {
            const bool here = tab.rank == current;
            const Screen& screen = vue.screens[tab.rank];
            if (screenButton(g, st, it.id + "/" + screen.id, it.tab, x + tab.x, y + tab.y, tab.w, tab.h, orElse(screen.title, screen.id), here, !st.screenFree && !here) && st.screenFree) showScreen(st, tab.rank, true);
        }
    } else if (const std::string to = textOf(it.props, "to"); it.kind == "goto" && movesPopup(to)) {
        const bool lost = opensPopup(to) && popupNamed(vue, to.substr(1)) < 0;   // une fenêtre que la vue n'a pas
        if (screenButton(g, st, it.id, it.tab, x, y, w, h, gotoText(vue, it.props), false, lost)) goPopup(st, to, it.popup);
    } else if (it.kind == "goto") {
        const std::size_t current = screenNow(st);
        const std::ptrdiff_t target = screenTo(vue, current, to);
        const bool here = target == static_cast<std::ptrdiff_t>(current);
        if (screenButton(g, st, it.id, it.tab, x, y, w, h, gotoText(vue, it.props), false, target < 0 || (!st.screenFree && !here)) && target >= 0 && st.screenFree) showScreen(st, static_cast<std::size_t>(target), true);
    }
}

// Un élément qui montre une variable ; lié à rien, il se dessine à la façon de sa forme, et rien ne s'y règle.
void drawForm(const Ctx& g0, State& st, const Item& it, const Look& look)
{
    Ctx g = g0;
    if (it.v->type.empty()) {
        // Une liste déroulante, un groupe, sans leur variable : il n'y a rien à dessiner que leur place.
        text(g, g.bold, 12, kLabelLine, it.x, it.y, g.c->ink2, fitted(g, g.bold, 12, it.v->name, it.w));
        dashedBox(g, it.x, it.y + kBodyTop, it.w, 28.8f, g.c->slate2);
        text(g, g.regular, 12, 16.8f, it.x + 8, it.y + kBodyTop + 6, g.c->slate, fitted(g, g.regular, 12, "À lier à une variable", it.w - 16));
        return;
    }
    // Le diagramme a fini : ses commandes ne sont plus lues, et s'estompent.
    const bool faded = st.ended && it.v->control;
    g.inert = faded || (it.loose && it.style != "web") || g.ghost;   // un cadre web n'a pas besoin de variable : sa fiche dit sa page
    if (faded) ImGui::PushStyleVar(ImGuiStyleVar_Alpha, ImGui::GetStyle().Alpha * 0.6f);
    Palette body;
    Palette written;
    dress(g, look, it.style, body, written);
    Spec s;
    s.key = it.id;
    s.type = it.v->type;
    s.style = it.style;
    s.name = it.v->name;
    s.props = &it.props;
    s.base = orElse(textOf(it.props, "base"), it.v->base);
    s.control = it.v->control;
    s.global = it.v->global;
    s.sized = it.h > 0;
    s.tab = it.tab;
    s.item = &it;
    Sink sink;
    if (!it.loose) {
        const std::string id = it.v->id;
        sink.say = [id](const std::string& wire, bool latch, bool held, std::string& refusal) { return assign(id, wire, latch, held, refusal); };
        sink.release = [id] { release(id); };
    }
    element(g, st, s, it.loose ? defaultOf(st, it.v->type) : valueOfVar(st, *it.v), sink, it.x, it.y, it.w, it.h);
    if (faded) ImGui::PopStyleVar();
}

// Ce qu'un élément déjà dessiné a peint, pour dire sur quoi est posé un élément grisé : sa boîte ; « plain », il n'y peint
// que son bord (inset : jusqu'où il va) et un fond uni s'il en a un (filled, fill) ; sinon il la couvre de son dessin.
struct Painted {
    ImVec4 r;
    bool plain = false;
    float inset = 0;
    bool filled = false;
    ImU32 fill = 0;
};

// Le fond uni sur lequel la boîte d'un élément est posée, s'il y en a un : celui de la fenêtre (ce que vaut « under » en
// entrant), ou celui du cadre, du texte à fond réglé au-dedans duquel elle est. Faux dès qu'autre chose a été dessiné sous
// elle : une image, un autre élément, le bord d'un cadre.
bool underOf(const std::vector<Painted>& painted, const ImVec4& r, ImU32& under)
{
    for (const Painted& p : painted) {
        if (r.x >= p.r.x + p.r.z || r.x + r.z <= p.r.x || r.y >= p.r.y + p.r.w || r.y + r.w <= p.r.y) continue;   // à côté
        const bool within = r.x >= p.r.x + p.inset && r.y >= p.r.y + p.inset && r.x + r.z <= p.r.x + p.r.z - p.inset && r.y + r.w <= p.r.y + p.r.w - p.inset;
        if (!p.plain || !within) return false;
        if (p.filled) under = p.fill;
    }
    return true;
}

// Ce que dessine une fenêtre dans la fenêtre — une liste, un texte de plusieurs lignes, qui défilent —, repris à son rang dans
// le dessin de celle qui la porte : Dear ImGui la dessinerait après tout le reste, par-dessus le panneau qui la couvre.
void takeDrawing(ImDrawList& to, ImGuiWindow& part)
{
    if (!part.Active || part.Hidden) return;
    ImDrawList& from = *part.DrawList;
    for (const ImDrawCmd& cmd : from.CmdBuffer) {
        if (cmd.ElemCount == 0) continue;
        const ImDrawIdx* const said = from.IdxBuffer.Data + cmd.IdxOffset;
        const auto ends = std::minmax_element(said, said + cmd.ElemCount);
        const unsigned int first = *ends.first;
        const unsigned int points = *ends.second - first + 1U;
        to.PushClipRect({cmd.ClipRect.x, cmd.ClipRect.y}, {cmd.ClipRect.z, cmd.ClipRect.w}, false);
        to.PushTexture(cmd.TexRef);
        to.PrimReserve(static_cast<int>(cmd.ElemCount), static_cast<int>(points));
        const ImDrawVert* const seen = from.VtxBuffer.Data + cmd.VtxOffset + first;
        std::copy(seen, seen + points, to._VtxWritePtr);
        for (unsigned int k = 0; k < cmd.ElemCount; ++k) to._IdxWritePtr[k] = static_cast<ImDrawIdx>(to._VtxCurrentIdx + said[k] - first);
        to._VtxWritePtr += points;
        to._IdxWritePtr += cmd.ElemCount;
        to._VtxCurrentIdx += points;
        to.PopTexture();
        to.PopClipRect();
    }
    from._ResetForNewFrame();
    for (ImGuiWindow* inner : part.DC.ChildWindows) takeDrawing(to, *inner);
}

void drawLevel(const Ctx& g, State& st, const std::vector<std::size_t>& list, const Item* holder, ImVec2 at, bool covered);
void drawPopups(const Ctx& g, State& st, int in, ImVec2 at);

// Ce que montre un conteneur, coupé à son bord : le contenu d'un panneau, celui de l'onglet qu'on voit ; celui d'une fenêtre de
// plus, puis celles qui s'affichent dans elle. Rien de son apparence n'y passe, mais ce qui s'y dessine est posé sur sa surface :
// c'est elle, là, le fond de la fenêtre (« --paper »). g, r, look : comme pour lui ; at : le coin de ce qui le porte, dans la vue.
void drawHeld(const Ctx& g, State& st, const Item& it, const ImVec4& r, const Look& look, ImVec2 at, bool covered)
{
    Ctx sized = g;
    sized.look = look;
    const Hold hold = holdOf(sized, it, r.z, r.w);
    Palette surface = *g.c;
    surface.paper = look.filled ? look.fill : isPopup(it) ? g.c->paper : g.c->panel;
    Ctx in = g;
    in.c = &surface;
    in.o = {g.o.x + (r.x + hold.x) * g.k, g.o.y + (r.y + hold.y) * g.k};
    in.wide = hold.w;
    in.leaving = g.leaving || st.paged[static_cast<std::size_t>(&it - st.vue.items.data())].leaving;
    // Son bord, en pixels de la fenêtre : jamais sur le trait de la bordure, qu'une échelle arrondit.
    const float t = hold.b > 0 ? g.T(hold.b) : 0.0f;
    const ImVec2 a{(std::max)(in.X(0), g.X(r.x + hold.x - hold.b) + t), (std::max)(in.Y(0), g.Y(r.y + hold.y - hold.b) + t)};
    const ImVec2 b{(std::min)(in.X(hold.w), g.X(r.x + hold.x + hold.w + hold.b) - t), (std::min)(in.Y(hold.h), g.Y(r.y + hold.y + hold.h + hold.b) - t)};
    st.holds[it.id] = ImVec4(at.x + r.x + hold.x, at.y + r.y + hold.y, hold.w, hold.h);
    ImGui::PushClipRect(a, {(std::max)(a.x, b.x), (std::max)(a.y, b.y)}, true);
    drawLevel(in, st, it.held, &it, {at.x + r.x + hold.x, at.y + r.y + hold.y}, covered);
    if (isPopup(it)) drawPopups(in, st, it.popup, {at.x + r.x + hold.x, at.y + r.y + hold.y});
    ImGui::PopClipRect();
}

// Un niveau du dessin — la fenêtre, ou ce que montre un conteneur (holder) — : ses éléments, dans l'ordre du modèle, le
// dernier dessus ; un cadre reste derrière ce qu'il entoure (readHolders les a rangés). Ce qui n'est pas sur l'écran, sur
// l'onglet montré n'est pas dessiné — sa variable est lue quand même, et il se retrouve tel quel quand on y revient — ; ce
// qui est tout entier hors de la zone de la fenêtre non plus, et la touche Tab n'y va pas. at : le coin de ce niveau dans la
// vue, en pixels du modèle ; covered : là où est le pointeur, un conteneur le couvre.
void drawLevel(const Ctx& g, State& st, const std::vector<std::size_t>& list, const Item* holder, ImVec2 at, bool covered)
{
    const Vue& vue = st.vue;
    const std::string current = screenId(st, st.screen);
    const std::string next = screenId(st, screenNow(st));
    const std::size_t page = holder ? st.paged[static_cast<std::size_t>(holder - vue.items.data())].page : 0;
    const auto here = [&](const Item& it) {
        if (holder) return holder->pages.empty() || it.page == page;
        return vue.screens.empty() || it.screen.empty() || it.screen == current;
    };
    // Le conteneur, la barre de menus du dessus sous le pointeur, s'il y en a — ou le texte, le cadre dont le programme attend
    // un clic : ce qu'ils couvrent ne s'atteint pas à travers eux — sauf s'ils sont grisés ou cachés. Une liste dépliée, un
    // menu déroulé, eux, passent devant tout.
    ImGuiContext& ui = *ImGui::GetCurrentContext();
    ImGuiWindow* const window = ImGui::GetCurrentWindow();
    const ImVec2 mouse = ui.IO.MousePos;
    const auto over = [&](const ImVec4& r) { return mouse.x >= g.X(r.x) && mouse.x < g.X(r.x + r.z) && mouse.y >= g.Y(r.y) && mouse.y < g.Y(r.y + r.w); };
    const bool seen = !covered && !g.ghost && ui.HoveredWindow && ui.HoveredWindow->RootWindow == window->RootWindow;
    std::size_t cover = 0;
    for (std::size_t n = 0; seen && n < list.size(); ++n) {
        const Item& it = vue.items[list[n]];
        if (!(coversItems(it.kind) || takesClick(st, it)) || !here(it) || flagOf(it.props, "dimmed", false) || flagOf(it.props, "invisible", false)) continue;
        Ctx sized = g;
        sized.look = lookOf(*g.c, it.props, it.kind);
        const ImVec4 r = itemRect(sized, st, it);
        if (over(r)) cover = n;
    }
    // Le pointeur est dans ce que ce niveau montre : l'élément où il est, le dernier dessiné, reçoit le clic qu'on y fait.
    const bool within = seen && window->ClipRect.Contains(mouse);
    if (within && (!holder || isPopup(*holder))) st.onView = true;
    if (within && holder && isPopup(*holder)) st.under = holder->popup;
    std::vector<Painted> painted;
    for (std::size_t n = 0; n < list.size(); ++n) {
        const Item& it = vue.items[list[n]];
        if (!here(it)) continue;
        // Ce qu'il se règle, d'abord : sa boîte se mesure dans ses lettres.
        const Look look = lookOf(*g.c, it.props, it.decor ? it.kind : it.style);
        Ctx sized = g;
        sized.look = look;
        dressFonts(sized, look);
        const ImVec4 r = itemRect(sized, st, it);
        if (!holder && !(r.x < vue.w && r.y < vue.h && r.x + r.z > 0 && r.y + r.w > 0)) continue;
        st.rects[it.id] = ImVec4(at.x + r.x, at.y + r.y, r.z, r.w);
        Ctx own = g;
        own.leaving = g.leaving || (st.leaving && !holder && !it.screen.empty() && it.screen != next);
        // Son état. Invisible, il ne dessine rien et garde sa place ; grisé, il est sans couleur et pâli — à plat sur le
        // fond uni où il est posé, quand il en a un, sinon par l'opacité. Dans les deux cas rien ne l'atteint, et sa
        // valeur reste tenue à jour. Ce qu'un conteneur grisé ou invisible tient l'est avec lui, et pas deux fois.
        own.ghost = g.ghost || look.dimmed || look.invisible;
        const Tone before = drawTone;
        ImU32 under = g.c->paper;
        const bool fades = look.dimmed && !look.invisible && !before.mute && !before.grey;
        const bool flat = fades && it.kind != "image" && underOf(painted, r, under);
        const bool paled = fades && !flat;
        if (look.invisible) drawTone.mute = true;
        else if (fades) {
            drawTone.grey = true;
            drawTone.flat = flat;
            drawTone.under = under;
            if (paled) ImGui::PushStyleVar(ImGuiStyleVar_Alpha, ImGui::GetStyle().Alpha * kDimmed);
        }
        // Couvert, il ne voit pas le pointeur ; ni, à l'image suivante, ce qui est pour Dear ImGui une fenêtre dans la
        // fenêtre — une liste, un texte de plusieurs lignes —, à qui iraient sinon la molette et les clics.
        const bool below = covered || n < cover;
        if (within && !below && !own.ghost && !own.leaving && over(r) && (!isThin(it) || takesClick(st, it))) st.under = static_cast<int>(list[n]);
        ImGuiWindow* const pointed = ui.HoveredWindow;
        const int parts = window->DC.ChildWindows.Size;
        if (below) ui.HoveredWindow = nullptr;
        if (it.decor) drawDecor(own, st, it, r, look);
        else drawForm(own, st, it, look);
        if (holdsItems(it.kind)) drawHeld(own, st, it, r, look, at, below);
        if (below) ui.HoveredWindow = pointed;
        for (int k = parts; k < window->DC.ChildWindows.Size; ++k) {
            ImGuiWindow& part = *window->DC.ChildWindows[k];
            takeDrawing(*window->DrawList, part);
            if (below) part.Flags |= ImGuiWindowFlags_NoMouseInputs;
        }
        if (paled) ImGui::PopStyleVar();
        drawTone = before;
        if (look.dimmed || look.invisible || look.family >= 0 || look.weight != 0 || look.italic) st.looks[it.id] = lookSeen(own, look, flat);
        if (look.invisible) continue;
        // Ce qu'il vient de peindre, pour qui sera grisé au-dessus de lui : un cadre, un texte, un rectangle ne couvrent que
        // leur bord, et leur fond s'ils en ont un — uni, sans dégradé, et s'il n'est pas lui-même pâli par l'opacité.
        Painted done;
        done.r = r;
        const bool plate = it.kind == "shape" && figureOf(it.props) == "rect";
        if (it.kind == "frame" || plate || (it.kind == "label" && look.filled)) {
            ImU32 fade = 0;
            const ImU32 fill = look.filled ? look.fill : g.c->panel;
            done.plain = !paled && !(it.kind != "label" && saidColor(*g.c, textOf(it.props, "fade"), fade));
            const float rim = look.edgeW >= 0 ? look.edgeW : 1.0f;
            done.inset = (std::max)(rim > 0 && it.kind != "label" ? (std::max)(rim, leastOf(it.props)) : rim, (std::max)(0.0f, look.round));
            done.filled = plate ? !flagOf(it.props, "hollow", false) : look.filled;
            done.fill = !done.filled ? 0 : look.dimmed ? flattened(fill, under) : fill;
        }
        painted.push_back(done);
    }
}

// Le voile d'une modale sur ce qu'elle retient (.fw-veil) : tout ce qu'on voit de ce qui la porte.
void drawVeil(const Ctx& g)
{
    const ImRect seen = ImGui::GetCurrentWindow()->ClipRect;
    g.dl->AddRectFilled(seen.Min, seen.Max, col(g.c->dark ? IM_COL32(0, 0, 0, 41) : IM_COL32(24, 34, 46, 41)));
}

// Celles qui s'affichent dans celle-ci (in), devant ce qu'elle contient ; at : le coin de ce contenu, dans la vue. Ses couleurs
// sont celles de la vue, quel que soit le fond de ce qui la porte ; grisée, elle l'est avec tout ce qu'elle tient ; et ce qu'une
// modale retient ne s'atteint pas.
void drawPopups(const Ctx& g, State& st, int in, ImVec2 at)
{
    ImGuiContext& ui = *ImGui::GetCurrentContext();
    ImGuiWindow* const pointed = ui.HoveredWindow;
    for (const int k : popupsIn(st, in)) {
        if (among(st.path, k)) drawVeil(g);
        const Item& it = itemAt(st, k);
        const Look look = lookOf(*st.colors, it.props, it.kind);
        Ctx own = g;
        own.c = st.colors;
        own.leaving = g.leaving || paneAt(st, k).leaving;
        own.ghost = isFrozen(st, k) || isDimmed(st, k);
        Ctx sized = own;
        sized.look = look;
        const ImVec4 r = itemRect(sized, st, it);
        st.rects[it.id] = ImVec4(at.x + r.x, at.y + r.y, r.z, r.w);
        const Tone before = drawTone;
        const bool fades = look.dimmed && !before.mute && !before.grey;
        if (fades) {
            drawTone.grey = true;
            drawTone.flat = false;
            ImGui::PushStyleVar(ImGuiStyleVar_Alpha, ImGui::GetStyle().Alpha * kDimmed);
        }
        const bool below = st.veiled || st.drag.rank >= 0 || st.part != Grip::Inside || st.over.empty() || st.over.back() != k;
        ui.HoveredWindow = below ? nullptr : st.pointed;
        drawDecor(own, st, it, r, look);
        drawHeld(own, st, it, r, look, at, below);
        if (fades) ImGui::PopStyleVar();
        drawTone = before;
        if (look.dimmed || look.family >= 0 || look.weight != 0 || look.italic) st.looks[it.id] = lookSeen(sized, look, false);
    }
    ui.HoveredWindow = pointed;
}

// Ce qu'il en reste dans ce qui la porte, en pixels du modèle : de quoi la reprendre par sa barre. Et son contenu, au plus petit.
constexpr float kGrasp = 48;
constexpr float kLeastW = 80;
constexpr float kLeastH = 40;

// Où sont celles qui s'affichent dans celle-ci : celle qu'on voit pour la première fois prend la place que disent ses réglages,
// sinon le milieu, tout entière dans ce qui la porte si elle y tient ; les autres gardent la leur, leur barre à portée. room : la
// taille de ce qui les porte ; middle : le milieu de ce qu'on en voit.
void placePopups(const Ctx& g, State& st, int in, ImVec2 room, ImVec2 middle)
{
    const auto within = [](float v, float lo, float hi) { return (std::max)(lo, (std::min)(hi, v)); };
    for (const int k : popupsIn(st, in)) {
        const Item& it = itemAt(st, k);
        Pane& pane = paneAt(st, k);
        Ctx sized = g;
        sized.look = lookOf(*g.c, it.props, it.kind);
        const ImVec4 r = itemRect(sized, st, it);
        const Hold hold = holdOf(sized, it, r.z, r.w);
        if (!pane.placed) {
            pane.placed = true;
            pane.x = within(placeSaid(it, "x") ? it.x : middle.x - r.z / 2, 0, (std::max)(0.0f, room.x - r.z));
            pane.y = within(placeSaid(it, "y") ? it.y : middle.y - r.w / 2, 0, (std::max)(0.0f, room.y - r.w));
        }
        pane.x = std::floor(within(pane.x, kGrasp - r.z, (std::max)(0.0f, room.x - kGrasp)) + 0.5f);
        pane.y = std::floor(within(pane.y, 0, (std::max)(0.0f, room.y - hold.bar)) + 0.5f);
        placePopups(g, st, k, {hold.w, hold.h}, {hold.w / 2, hold.h / 2});
    }
}

// Où est le pointeur parmi elles : celles où il est, de la plus grande à la plus petite, ce qu'il touche de la dernière, et s'il
// est sur ce qu'une modale retient. Rend faux s'il n'est pas sur la vue : un menu déroulé, une boîte de dialogue passent devant.
bool lookUnder(const Ctx& g, State& st)
{
    const ImGuiContext& ui = *ImGui::GetCurrentContext();
    const ImGuiWindow* const window = ImGui::GetCurrentWindow();
    const ImVec2 mouse = ui.IO.MousePos;
    st.pointed = ui.HoveredWindow;
    st.over.clear();
    st.part = Grip::None;
    st.veiled = false;
    if (!st.pointed || st.pointed->RootWindow != window->RootWindow || !window->ClipRect.Contains(mouse)) return false;
    st.veiled = st.still;
    ImVec2 at{(mouse.x - g.o.x) / g.k, (mouse.y - g.o.y) / g.k};
    for (int in = st.mine; !st.veiled;) {
        const std::vector<int> all = popupsIn(st, in);
        const auto kept = std::find_if(all.begin(), all.end(), [&](int k) { return among(st.path, k); });
        int found = kAlone;
        for (auto k = all.rbegin(); k != all.rend() && found == kAlone; ++k) {
            const Item& it = itemAt(st, *k);
            if (paneAt(st, *k).leaving) continue;
            Ctx sized = g;
            sized.look = lookOf(*g.c, it.props, it.kind);
            const ImVec4 r = itemRect(sized, st, it);
            const Hold hold = holdOf(sized, it, r.z, r.w);
            const Grip part = gripAt(it, r, hold, at.x, at.y);
            if (part == Grip::None) continue;
            found = *k;
            st.part = part;
            at = {at.x - r.x - hold.x, at.y - r.y - hold.y};
        }
        // À côté de la modale, ou de celle où elle est ; sur la barre, sur les bords de celle-ci.
        st.veiled = kept != all.end() && (found != *kept || (st.part != Grip::Inside && found != st.path.front()));
        if (found == kAlone) break;
        st.over.push_back(found);
        if (st.part != Grip::Inside) break;
        in = found;
    }
    return true;
}

// Cet appui est servi : aucun élément n'en verra rien, et un champ où l'on écrit garde le clavier.
void swallowPress()
{
    ImGuiIO& io = ImGui::GetIO();
    for (int button = 0; button < 3; ++button) {
        if (!io.MouseClicked[button]) continue;
        io.MouseClicked[button] = false;
        io.MouseDownDuration[button] = FLT_MIN;   // c'est elle que lit IsMouseClicked
    }
}

// Ce que la souris fait d'elles : leur barre les déplace, leurs bords les retaillent, leur croix les ferme ; un appui les met
// devant, ou amène à la modale qui les retient. Avant de dessiner.
void movePopup(const Ctx& g, State& st)
{
    if (st.drag.rank < 0) return;
    ImGuiIO& io = ImGui::GetIO();
    const Dragged& drag = st.drag;
    Pane& pane = paneAt(st, drag.rank);
    const float x = drag.had.x + (io.MousePos.x - drag.from.x) / g.k;
    const float y = drag.had.y + (io.MousePos.y - drag.from.y) / g.k;
    if (drag.by == Grip::Bar) {
        pane.x = x;
        pane.y = y;
    }
    if (drag.by == Grip::East || drag.by == Grip::Corner) pane.w = (std::max)(kLeastW, std::floor(x + 0.5f));
    if (drag.by == Grip::South || drag.by == Grip::Corner) pane.h = (std::max)(kLeastH, std::floor(y + 0.5f));
    io.MouseDelta = {0, 0};   // un champ où l'on écrit ne choisit pas son texte pour autant
}
void pressPopups(State& st, bool onView)
{
    if (st.vue.popups.empty()) return;
    const ImGuiIO& io = ImGui::GetIO();
    if (st.drag.rank >= 0 && (!io.MouseDown[0] || !paneAt(st, st.drag.rank).seen || paneAt(st, st.drag.rank).leaving)) {
        const Dragged drag = std::exchange(st.drag, Dragged());
        if (drag.by == Grip::Cross && st.part == Grip::Cross && !st.veiled && st.over.back() == drag.rank) askPopup(st, drag.rank, false);
    }
    const bool boxed = st.dialogShown && st.all.dialogHost == st.mine;   // la boîte de dialogue est ici, devant tout
    if (st.drag.rank < 0 && onView && !st.popup && !boxed && (ImGui::IsMouseClicked(0) || ImGui::IsMouseClicked(1) || ImGui::IsMouseClicked(2))) {
        const int on = st.over.empty() ? st.mine : st.over.back();
        if (st.veiled) {
            swallowPress();
            if (st.dialogShown) st.all.raising = st.all.dialogHost;
            else if (const int modal = modalNow(st.all); modal >= 0) bringPopup(st.all, modal, st.mine);
        } else {
            raise(st, on);
            if (ImGui::IsMouseClicked(0) && !st.over.empty() && st.part != Grip::Inside && st.part != Grip::Edge) {
                const Pane& pane = paneAt(st, on);
                const Item& it = itemAt(st, on);
                swallowPress();
                closeMenu(st);
                if (st.part == Grip::Cross) {
                    blur(st);
                    st.focus = it.id;
                } else {
                    enter(st, on);
                    if (const int in = windowOf(st, st.focus); in != on) raise(st, in);   // il est resté dans une qu'elle contient
                }
                if (st.part != Grip::Bar) st.drag = {on, st.part, io.MousePos, {pane.w > 0 ? pane.w : it.w, pane.h > 0 ? pane.h : it.h}};
                else if (flagOf(it.props, "movable", true)) st.drag = {on, st.part, io.MousePos, {pane.x, pane.y}};
            }
        }
        st.frames = 3;
    }
    const Grip shape = st.drag.rank >= 0 ? st.drag.by : st.veiled ? Grip::None : st.part;
    if (shape == Grip::East) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeEW);
    if (shape == Grip::South) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeNS);
    if (shape == Grip::Corner) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeNWSE);
}

// Le clavier est-il à un élément qui s'en va ? Il n'est plus à rien, et sa saisie est prise. Un menu déroulé dont la barre
// s'en va se referme.
void leaveBehind(State& st)
{
    if (!st.focus.empty()) {
        const std::string owner = st.focus.substr(0, st.focus.find('/'));
        if (std::any_of(st.vue.items.begin(), st.vue.items.end(), [&](const Item& it) { return it.id == owner && goesAway(st, it); })) blur(st);
    }
    if (st.menuBar >= 0 && goesAway(st, st.vue.items[static_cast<std::size_t>(st.menuBar)])) closeMenu(st);
}

// Ce que montre une vraie fenêtre qui n'est pas la principale (.fw-whole) : son contenu la remplit, sans barre ni bord, sur le fond
// qu'elle se règle, et celles qui s'affichent dans elle par-dessus. Grisée, tout ce qu'elle tient l'est. room : la place qu'elle offre.
void drawWhole(const Ctx& g, State& st, ImVec2 room, bool covered)
{
    const Item& it = itemAt(st, st.mine);
    const Look look = lookOf(*g.c, it.props, it.kind);
    Palette surface = *g.c;
    if (look.filled) surface.paper = look.fill;
    Ctx own = g;
    own.c = &surface;
    own.leaving = paneAt(st, st.mine).leaving;
    own.ghost = isFrozen(st, st.mine) || look.dimmed;
    const Tone before = drawTone;
    if (look.dimmed) {
        drawTone.grey = true;
        drawTone.flat = false;
        ImGui::PushStyleVar(ImGuiStyleVar_Alpha, ImGui::GetStyle().Alpha * kDimmed);
        st.looks[it.id] = lookSeen(own, look, false);
    }
    const ImVec2 size = ImGui::GetIO().DisplaySize;
    if (look.filled) g.dl->AddRectFilled({0, 0}, size, col(look.fill));
    st.rects[it.id] = st.holds[it.id] = ImVec4(0, 0, room.x, room.y);
    st.zones[it.id] = ImVec4(0, 0, size.x, size.y);
    st.said[it.id] = popupTitle(it);
    drawLevel(own, st, it.held, &it, {0, 0}, covered);
    drawPopups(own, st, st.mine, {0, 0});
    if (look.dimmed) ImGui::PopStyleVar();
    drawTone = before;
}

// Un changement d'onglet, une fermeture demandés à l'image qui vient de se dessiner, dans cette vraie fenêtre : c'est fait.
void settlePanes(Common& all, int window)
{
    for (std::size_t k = 0; k < all.paged.size(); ++k) {
        Paged& p = all.paged[k];
        if (!p.leaving || hostOf(all, all.vue.items[k].popup) != window) continue;
        p.page = p.next;
        p.leaving = false;
        all.frames = 3;
    }
    for (const int k : all.vue.popups) {
        Pane& pane = all.panes[static_cast<std::size_t>(k)];
        if (!pane.leaving || k == window || hostOf(all, k) != window) continue;
        pane.leaving = false;
        pane.seen = false;
        all.frames = 3;
    }
}

// Tout ce que montre une fenêtre, d'elle vers le fond de ses conteneurs. room : la place qu'elle offre, en pixels du modèle.
void drawView(const Ctx& g, State& st, ImVec2 room)
{
    leaveBehind(st);
    if (st.menuBar >= 0) {
        // Un menu est déroulé, et le clavier n'est plus à sa barre : il se referme. Le clavier n'est plus à rien — le diagramme
        // vient de finir — : son titre le reprend.
        const Item& bar = st.vue.items[static_cast<std::size_t>(st.menuBar)];
        if (st.focus.empty()) menuFocus(st, bar, bar.menus[st.menuAt]);
        else if (st.focus.compare(0, bar.id.size() + 1, bar.id + "/") != 0) closeMenu(st);
    }
    st.rects.clear();
    st.holds.clear();
    st.looks.clear();
    st.menuOver = st.menuOverNow;
    st.menuOverNow.clear();
    st.onView = false;
    st.under = -1;
    // Les autres fenêtres, d'abord : où elles sont, et ce que la souris en fait. Puis ce qui est posé sur celle-ci, et elles devant.
    const ImVec2 size = ImGui::GetIO().DisplaySize;
    const auto middle = [&](float from, float length, float all) { return (((std::max)(from, 0.0f) + (std::min)(from + length * g.k, all)) / 2 - from) / g.k; };
    movePopup(g, st);
    placePopups(g, st, st.mine, room, {middle(g.o.x, room.x, size.x), middle(g.o.y, room.y, size.y)});
    pressPopups(st, lookUnder(g, st));
    const bool covered = !st.over.empty() || st.veiled || st.drag.rank >= 0;
    if (st.mine >= 0) drawWhole(g, st, room, covered);
    else {
        Ctx base = g;
        base.ghost = isFrozen(st, st.mine);
        drawLevel(base, st, st.vue.roots, nullptr, {0, 0}, covered);
        drawPopups(g, st, st.mine, {0, 0});
    }
    if (st.still) drawVeil(g);
    if (st.menuBar >= 0 && (ImGui::IsMouseClicked(0) || ImGui::IsMouseClicked(1) || ImGui::IsMouseClicked(2))) {
        // Un appui ailleurs que sur la barre du menu déroulé et sur sa liste le referme ; il va aussi à ce qu'il vise. Sur
        // elles, mais ni sur un titre ni sur un article qui se choisit — un séparateur, un article grisé, le reste de la
        // barre —, le clavier revient au titre de ce menu.
        const ImVec2 mouse = ImGui::GetIO().MousePos;
        const auto within = [&](const ImVec4& z) { return mouse.x >= z.x && mouse.x < z.z && mouse.y >= z.y && mouse.y < z.w; };
        if (!within(st.menuBox) && !within(st.menuList)) closeMenu(st);
        else {
            st.clickTaken = true;
            if (!ImGui::IsAnyItemActive()) {
                const Item& bar = st.vue.items[static_cast<std::size_t>(st.menuBar)];
                menuFocus(st, bar, bar.menus[st.menuAt]);
                st.focusVisible = false;
            }
        }
    }
    // Un geste de cette image a pu changer d'écran, d'onglet : le bouton, l'article qui y menait s'en va peut-être avec.
    leaveBehind(st);
    if (st.leaving && st.mine < 0) {
        st.screen = st.screenNext;
        st.leaving = false;
        st.frames = 3;
    }
    settlePanes(st.all, st.mine);
}

// ----------------------------------------------------------------------------------------------------------------------
// Les boîtes de dialogue, les popups, les notifications (web/js/dialogbox.js) et la ligne d'état
// ----------------------------------------------------------------------------------------------------------------------
//
// Une boîte : un titre, un texte, des boutons. Une popup y ajoute une nature, une image, une croix, un délai, et ce qu'on y
// règle : des cases, une réponse parmi plusieurs, un texte, un nombre. Les mesures, les couleurs et les phrases sont celles de
// la page.

// Une boîte d'avant les popups : ni croix, ni nature, et un bouton « OK » quand elle n'en dit aucun.
bool isPlain(const Dialog& d) { return d.kind == "message" || d.kind == "question" || d.kind == "input"; }

std::vector<std::string> buttonsOf(const Dialog& d) { return d.buttons.empty() && isPlain(d) ? std::vector<std::string>{"OK"} : d.buttons; }

// Ce qu'on y règle : des cases ; une réponse, son bouton la donnant aussitôt ou non ; un nombre, par un curseur ; une saisie.
bool hasBoxes(const Dialog& d) { return d.kind == "check" && !d.items.empty(); }
bool hasChoices(const Dialog& d) { return d.kind == "choose" && !d.items.empty(); }
bool isDirect(const Dialog& d) { return hasChoices(d) && d.look == "buttons"; }
bool hasSlider(const Dialog& d) { return d.kind == "number" && d.look == "slider" && std::isfinite(d.low) && std::isfinite(d.high) && d.high > d.low; }
bool hasEntry(const Dialog& d) { return d.kind == "input" || d.kind == "prompt" || (d.kind == "number" && !hasSlider(d)); }

// Ce qui a le clavier quand elle s'ouvre : ce qu'on y règle, sinon son premier bouton, sinon sa croix.
std::string firstStop(const Dialog& d)
{
    if (hasBoxes(d)) {
        const auto unticked = std::find(d.on.begin(), d.on.end(), false);
        return "case" + std::to_string(unticked == d.on.end() ? 0 : unticked - d.on.begin());
    }
    if (hasChoices(d)) return isDirect(d) ? "choix" + std::to_string((std::max)(0, d.pick)) : d.look == "menu" ? "menu" : "choix";
    if (hasSlider(d)) return "curseur";
    if (hasEntry(d)) return "saisie";
    return !buttonsOf(d).empty() ? "0" : d.cancel ? "croix" : "";
}

// L'écart entre deux crans d'un curseur. Il n'en dit pas : cent crans environ, d'un compte rond (1, 2 ou 5, et leurs dixièmes).
double notchOf(const Dialog& d)
{
    double step = d.step;
    if (!(step > 0)) {
        const double usual = (d.high - d.low) / 100;
        const double ten = std::pow(10.0, std::floor(std::log10(usual)));
        char buf[40];
        std::snprintf(buf, sizeof buf, "%.3g", (usual / ten < 2 ? 1 : usual / ten < 5 ? 2 : 5) * ten);
        step = std::strtod(buf, nullptr);
    }
    return d.check == "i32" ? (std::max)(1.0, jsRound(step)) : step;
}

// Une valeur ramenée au cran le plus proche. Ils se comptent depuis le bas, et aucun ne passe le haut.
double notched(const Dialog& d, double x)
{
    const double step = notchOf(d);
    const double last = std::floor((d.high - d.low) / step + 1e-9);
    return twelveDigits(d.low + (std::min)(last, (std::max)(0.0, jsRound((x - d.low) / step))) * step);
}

// La boîte que le programme demande : ce qu'elle montre au départ. until : quand elle se referme d'elle-même ; l'instant zéro,
// jamais.
void openDialog(State& st, const Dialog& d, Clock::time_point until)
{
    Common& all = st.all;
    st.dialog = d;
    st.dialog.on.resize(d.items.size(), false);
    if (d.pick < 0 || static_cast<std::size_t>(d.pick) >= d.items.size()) st.dialog.pick = -1;
    st.dialogText = hasSlider(d) ? jsNumber(notched(d, std::strtod(d.value.c_str(), nullptr))) : d.value;
    st.dialogRefusal.clear();
    st.dialogShown = true;
    st.dialogFocus = true;
    st.dialogKeys = false;
    st.dialogTyping = false;
    all.dialogOn = st.dialog.on;
    all.dialogPick = st.dialog.pick;
    all.dialogUntil = until;
    all.dialogHost = all.active;
    all.dialogAt = firstStop(st.dialog);
    all.dialogStops.clear();
    all.dialogUnrolled = false;
    all.dialogReveal = true;   // au bout d'une longue liste, la réponse du départ se voit
    all.dialogFresh = true;
    for (State* const window : all.windows) {
        window->folds.clear();
        for (const char* const kept : {"boite/texte", "boite/lignes", "boite/reponses"}) window->scrolled.erase(kept);
    }
    st.frames = 3;   // une boîte prend sa taille en deux images
}

void answerDialog(State& st, int button)
{
    Registry& r = registry();
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        if (r.dialogId != st.dialogId || !r.dialogOpen) return;
        r.answer.button = button;
        r.answer.text = st.dialogText;
        r.answer.on = st.all.dialogOn;
        r.answer.pick = st.all.dialogPick;
        r.answered = true;
    }
    st.dialogShown = false;
    st.frames = 3;
}

// Ce qu'une saisie doit être quand le programme attend un nombre : « 12 », « 3,5 », « 1e-3 ».
bool looksNumber(const std::string& s)
{
    std::size_t i = 0;
    const std::size_t n = s.size();
    const auto space = [&](std::size_t k) { return s[k] == ' ' || s[k] == '\t' || s[k] == '\n' || s[k] == '\r'; };
    const auto digit = [&](std::size_t k) { return s[k] >= '0' && s[k] <= '9'; };
    while (i < n && space(i)) ++i;
    if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
    std::size_t whole = 0;
    for (; i < n && digit(i); ++i) ++whole;
    if (i < n && (s[i] == '.' || s[i] == ',')) {
        ++i;
        std::size_t part = 0;
        for (; i < n && digit(i); ++i) ++part;
        if (!whole && !part) return false;
    } else if (!whole) {
        return false;
    }
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        std::size_t exponent = 0;
        for (; i < n && digit(i); ++i) ++exponent;
        if (!exponent) return false;
    }
    while (i < n && space(i)) ++i;
    return i == n;
}

// … quand il attend un entier : « 12 », « -3 », « 0x1F », « 0b1010 », « 1_000 ».
bool looksInteger(const std::string& text)
{
    const std::string s = trimmed(text);
    std::size_t i = 0;
    const std::size_t n = s.size();
    if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
    if (i >= n) return false;
    const auto all = [&](std::size_t from, const char* allowed) { return from < n && s.find_first_not_of(allowed, from) == std::string::npos; };
    if (i + 1 < n && s[i] == '0' && (s[i + 1] == 'x' || s[i + 1] == 'X') && all(i + 2, "0123456789abcdefABCDEF_")) return true;
    if (i + 1 < n && s[i] == '0' && (s[i + 1] == 'b' || s[i + 1] == 'B') && all(i + 2, "01_")) return true;
    return s[i] >= '0' && s[i] <= '9' && s.find_first_not_of("0123456789_", i) == std::string::npos;
}

// La valeur de ce nombre, une fois sa forme vérifiée.
double numberTyped(const std::string& text, bool whole)
{
    std::string s = trimmed(text);
    s.erase(std::remove(s.begin(), s.end(), '_'), s.end());
    std::replace(s.begin(), s.end(), ',', '.');
    if (!whole) return std::strtod(s.c_str(), nullptr);
    const bool minus = s[0] == '-';
    if (minus || s[0] == '+') s.erase(0, 1);
    const int base = s.size() < 3 ? 10 : s[1] == 'x' || s[1] == 'X' ? 16 : s[1] == 'b' || s[1] == 'B' ? 2 : 10;
    const double n = static_cast<double>(std::strtoull(s.c_str() + (base == 10 ? 0 : 2), nullptr, base));
    return minus ? -n : n;
}

// Les bornes du nombre attendu, en toutes lettres : « de 0 à 0,5 » ; vide sans borne.
std::string boundsSaid(const Dialog& d)
{
    const auto written = [](double x) { return replaced(jsNumber(twelveDigits(x)), '.', ","); };
    if (std::isfinite(d.low) && std::isfinite(d.high)) return "de " + written(d.low) + " à " + written(d.high);
    return std::isfinite(d.low) ? "d'au moins " + written(d.low) : std::isfinite(d.high) ? "d'au plus " + written(d.high) : std::string();
}

// Ce qui manque pour que le premier bouton s'active ; vide : rien.
std::string dialogWants(const State& st)
{
    const Dialog& d = st.dialog;
    const std::vector<bool>& on = st.all.dialogOn;
    if (d.need == 0) return {};
    if (hasBoxes(d)) {
        if (d.need == 2) return std::find(on.begin(), on.end(), false) != on.end() ? "Cochez toutes les cases pour continuer." : "";
        return std::find(on.begin(), on.end(), true) == on.end() ? "Cochez au moins une case pour continuer." : "";
    }
    if (hasChoices(d)) return st.all.dialogPick < 0 ? "Choisissez une réponse pour continuer." : "";
    return d.kind == "prompt" && trimmed(st.dialogText).empty() ? "Écrivez quelque chose pour continuer." : "";
}

// Ce qui ne va pas dans ce qu'on y a écrit ; vide : rien.
std::string dialogRefuses(const State& st)
{
    const Dialog& d = st.dialog;
    const bool whole = d.check == "i32";
    if (!hasEntry(d) || (!whole && d.check != "f64")) return {};
    if (!(whole ? looksInteger(st.dialogText) : looksNumber(st.dialogText)))
        return whole ? "Un nombre entier est attendu, par exemple 12, -3 ou 0x1F." : "Un nombre est attendu, par exemple 12 ou 3,5.";
    if (d.kind != "number") return {};
    const double x = numberTyped(st.dialogText, whole);
    if (x < d.low || x > d.high) return "Un nombre " + boundsSaid(d) + " est attendu.";
    return whole && std::fabs(x) > 2147483647.0 ? "Ce nombre est trop grand : un entier de 32 bits est attendu." : "";
}

// Au bout de son temps, une popup se referme d'elle-même : comme par le bouton qu'elle dit — le premier, s'il est actif et que
// rien ne va mal —, sinon sans réponse. Appelée à chaque tour de la boucle : une fenêtre réduite ne dessine rien.
void lateDialog(State& st)
{
    if (!st.dialogShown || st.all.dialogUntil == Clock::time_point{} || Clock::now() < st.all.dialogUntil) return;
    const bool refused = st.dialog.late == 0 && !(dialogWants(st).empty() && dialogRefuses(st).empty());
    answerDialog(st, refused ? -1 : st.dialog.late);
}

// --- Leur dessin --------------------------------------------------------------------------------------------------------

// Ce qu'une nature donne : sa couleur, et celle de ce qui s'écrit dessus. Une popup neutre a celles de l'encre, et pas de logo.
struct Nature {
    ImU32 color = 0;
    ImU32 on = 0;
    bool said = false;
};

Nature natureOf(const Palette& c, const std::string& nature)
{
    const std::pair<const char*, ImU32> known[] = {{"info", c.info}, {"success", c.ok}, {"warning", c.warn}, {"error", c.err}, {"question", c.ask}};
    for (const auto& one : known)
        if (nature == one.first) return {one.second, c.onColor, true};
    return {c.ink, c.onInk, false};
}

// Son logo, sur 24 × 24 : une forme pleine, et un signe au trait par-dessus (NATURES, dialogbox.js).
void drawLogo(const Ctx& g, const std::string& nature, const Nature& is, float x, float y, float size)
{
    const float u = size / 24;
    const auto at = [&](float px, float py) { return spot(g, x + px * u, y + py * u); };
    const auto shape = [&](const std::vector<ImVec2>& corners) {
        for (const ImVec2& p : corners) g.dl->PathLineTo(at(p.x, p.y));
        g.dl->PathFillConvex(col(is.color));
        for (const ImVec2& p : corners) g.dl->PathLineTo(at(p.x, p.y));
        g.dl->PathStroke(col(is.color), (std::max)(1.0f, 1.4f * u * g.k), ImDrawFlags_Closed);
    };
    const auto line = [&](float x0, float y0, float x1, float y1) { stroke(g, x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, 2.4f * u, is.on, true); };
    const auto dot = [&](float px, float py) { disc(g, x + px * u, y + py * u, 1.2f * u, is.on); };
    if (nature == "warning") {
        shape({{12, 3}, {22, 20.5f}, {2, 20.5f}});
        line(12, 9.5f, 12, 14.3f);
        dot(12, 17.4f);
        return;
    }
    if (nature == "error") {
        shape({{8, 2}, {16, 2}, {22, 8}, {22, 16}, {16, 22}, {8, 22}, {2, 16}, {2, 8}});
        line(8.6f, 8.6f, 15.4f, 15.4f);
        line(15.4f, 8.6f, 8.6f, 15.4f);
        return;
    }
    disc(g, x + 12 * u, y + 12 * u, 11.2f * u, is.color);
    if (nature == "info") {
        line(12, 11, 12, 17);
        dot(12, 7);
    } else if (nature == "success") {
        const ImVec2 tick[3] = {at(7.4f, 12.4f), at(10.5f, 15.5f), at(16.7f, 8.7f)};
        g.dl->AddPolyline(tick, 3, col(is.on), (std::max)(1.0f, 2.4f * u * g.k));
        dot(7.4f, 12.4f);
        dot(16.7f, 8.7f);
    } else {
        // Le crochet d'un point d'interrogation : un arc, puis une courbe jusqu'à son pied.
        g.dl->PathArcTo(at(12, 9.363f), 3 * u * g.k, 3.163f, 7.291f, 24);
        g.dl->PathBezierCubicCurveTo(at(12.5f, 12.6f), at(12, 13.1f), at(12, 14.3f), 8);
        g.dl->PathStroke(col(is.on), (std::max)(1.0f, 2.4f * u * g.k));
        dot(9, 9.3f);
        dot(12, 14.3f);
        dot(12, 17.3f);
    }
}

// La même couleur, plus vive (filter: brightness).
ImU32 brighter(ImU32 color, float by)
{
    const auto channel = [&](int shift) { return static_cast<ImU32>((std::min)(255.0f, static_cast<float>((color >> shift) & 0xFFu) * by + 0.5f)) << shift; };
    return channel(0) | channel(8) | channel(16) | (color & 0xFF000000u);
}

// Un texte replié à cette largeur, en pixels du modèle. Il se garde (Folds) : il ne se mesure de nouveau que s'il change.
const std::vector<std::string>& folded(const Ctx& g, State& st, const std::string& key, const Face& f, float css, const std::string& s, float width)
{
    Folds& kept = st.folds[key];
    const float size = g.size(f, css);
    if (kept.of != s || kept.size != size) {
        kept = Folds();
        kept.of = s;
        kept.size = size;
    }
    for (std::size_t n = 0; n < 2; ++n)
        if (kept.width[n] == width) return kept.lines[n];
    kept.last = 1 - kept.last;
    std::string whole = capped(s);
    if (!whole.empty() && whole.back() == '\n') whole.pop_back();   // comme dans une page, une fin de ligne au bout n'en ouvre pas une autre
    kept.width[kept.last] = width;
    kept.lines[kept.last] = wrapped(g, f, css, whole, (std::max)(20.0f, width));
    return kept.lines[kept.last];
}

// Ses lignes, hautes de « line » ; rend leur hauteur.
float writeLines(const Ctx& g, const Face& f, float css, float line, float x, float y, ImU32 color, const std::vector<std::string>& lines)
{
    for (std::size_t n = 0; n < lines.size(); ++n) text(g, f, css, line, x, y + line * static_cast<float>(n), color, lines[n]);
    return line * static_cast<float>(lines.size());
}

// Une boîte pendant qu'on la dessine : ce que ses morceaux se partagent.
constexpr int kWaiting = -2;   // elle attend toujours sa réponse
struct Boxed {
    State& st;
    const Dialog& d;
    Ctx g;
    Nature is;
    float wide = 0;             // la largeur de son contenu, en pixels du modèle
    float tall = 0;             // la hauteur de la fenêtre qui la montre
    bool there = false;         // on la voit : à sa première image, Dear ImGui la mesure sans la montrer, et rien ne s'y clique
    bool fresh = false;         // … c'est celle-là
    bool keys = false;          // le clavier est à elle, et non à sa liste dépliée
    bool wanting = false;       // il manque quelque chose : son premier bouton n'est pas actif
    int press = kWaiting;       // le bouton qu'on vient d'actionner
    int chosen = kWaiting;      // … celui qui y répond ; -1 : refermée sans réponse
    bool entered = false;       // Entrée vient d'être frappée dans sa saisie
    std::vector<std::string> stops;   // par où passe la touche Tab

    Boxed(State& state, const Dialog& dialog, const Ctx& ctx, const Nature& nature) : st(state), d(dialog), g(ctx), is(nature) {}
    bool holds(const std::string& key) const { return st.all.dialogAt == key; }
    bool ringed(const std::string& key) const { return st.dialogKeys && holds(key); }
};

struct Press {
    bool clicked = false;
    bool hovered = false;
    bool held = false;
};

// Une zone qui prend le pointeur, sans rien dessiner ; un appui y mène le clavier. stop : l'arrêt de la touche Tab où elle est ;
// here : c'est elle qu'il montre.
Press pressIn(Boxed& b, const std::string& key, const std::string& stop, float x, float y, float w, float h, bool live = true, bool here = true)
{
    const Ctx& g = b.g;
    const ImVec2 p{g.X(x), g.Y(y)};
    const ImVec2 q{g.X(x + w), g.Y(y + h)};
    const ImRect seen = ImGui::GetCurrentWindow()->ClipRect;   // ce qui a défilé hors de sa place ne se clique pas
    const ImVec4 zone{(std::max)(p.x, seen.Min.x), (std::max)(p.y, seen.Min.y), (std::min)(q.x, seen.Max.x), (std::min)(q.y, seen.Max.y)};
    if (b.there && zone.x < zone.z && zone.y < zone.w) b.st.zones["boite/" + key] = zone;
    ImGui::SetCursorScreenPos(p);
    ImGui::BeginDisabled(!live);
    const bool clicked = ImGui::InvisibleButton(("##" + key).c_str(), {(std::max)(1.0f, q.x - p.x), (std::max)(1.0f, q.y - p.y)});
    ImGui::EndDisabled();
    if (!live) return Press();
    if (b.st.all.dialogReveal && here && b.holds(stop)) {
        const float around = 4 * g.k;   // son cerne avec elle
        ImGui::ScrollToRect(ImGui::GetCurrentWindow(), ImRect({p.x, p.y - around}, {q.x, q.y + around}), b.st.dialogKeys ? ImGuiScrollFlags_KeepVisibleEdgeY : ImGuiScrollFlags_KeepVisibleCenterY);
    }
    if (ImGui::IsItemActivated()) {
        b.st.all.dialogAt = stop;
        b.st.dialogKeys = false;
    }
    const bool hovered = ImGui::IsItemHovered();
    if (hovered) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    return {clicked, hovered, ImGui::IsItemActive()};
}

// Le cerne de ce qui a le clavier : à la couleur de la popup, à un pixel de sa boîte ; à celle de la fenêtre, pour une boîte d'avant elles.
void ringAt(const Boxed& b, float x, float y, float w, float h, float round, float offset = 1)
{
    const Ctx& g = b.g;
    const float t = g.T(2);
    const float out = g.T(offset) + t;
    g.dl->AddRect({g.X(x) - out, g.Y(y) - out}, {g.X(x + w) + out, g.Y(y + h) + out}, col(isPlain(b.d) ? g.c->hi : b.is.color), cornerOf(g, round) + out, t);
}

// Une croix qui ferme, sous le pointeur ou non, dans son carré de 26 px.
void drawCross(const Ctx& g, float x, float y, bool hovered)
{
    if (hovered) box(g, x, y, 26, 26, g.c->hover, 0, 0, 3);
    const ImU32 ink = hovered ? g.c->ink : g.c->slate;
    stroke(g, x + 8.5f, y + 8.5f, x + 17.5f, y + 17.5f, 1.8f, ink, true);
    stroke(g, x + 17.5f, y + 8.5f, x + 8.5f, y + 17.5f, 1.8f, ink, true);
}

// Ce qui est plus haut que sa place (most) y défile, dans un cadre à lui, une barre à sa droite. measure(largeur) rend la hauteur de ce
// qu'il y a à montrer, draw(x, y, largeur) le dessine. Rend la hauteur prise.
template <class Measure, class Draw>
float roomFor(Boxed& b, const char* id, float x, float y, float w, float most, const Measure& measure, const Draw& draw)
{
    const float whole = measure(w);
    if (whole <= most + 0.5f) {
        draw(x, y, w);
        return whole;
    }
    const Ctx outer = b.g;
    Ctx& g = b.g;
    const float inner = w - 14;
    const float content = measure(inner);
    ImGui::SetCursorScreenPos({g.X(x), g.Y(y)});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_ChildBorderSize, 0.0f);
    ImGui::PushStyleColor(ImGuiCol_ChildBg, IM_COL32(0, 0, 0, 0));
    pushScrollStyle(g);
    if (b.fresh) ImGui::SetNextWindowScroll({0, 0});   // Dear ImGui garde le défilement de la boîte d'avant
    if (ImGui::BeginChild(id, {std::floor(w * g.k), std::floor(most * g.k)}, ImGuiChildFlags_None, ImGuiWindowFlags_NoSavedSettings)) {
        const ImVec2 o = ImGui::GetCursorScreenPos();   // suit le défilement
        g.dl = ImGui::GetWindowDrawList();
        g.o = {o.x - x * g.k, o.y - y * g.k};
        draw(x, y, inner);
        ImGui::SetCursorScreenPos(o);
        ImGui::Dummy({std::floor(inner * g.k), std::ceil(content * g.k)});
        b.st.scrolled["boite/" + std::string(id + 2)] = ImGui::GetScrollY();
    }
    ImGui::EndChild();
    popScrollStyle();
    ImGui::PopStyleColor(1);
    ImGui::PopStyleVar(2);
    g = outer;
    return most;
}

// Son titre et son texte, à droite de son logo ; un texte plus haut que la moitié de la fenêtre défile. Rend où finit cet en-tête.
float drawHead(Boxed& b, float y)
{
    const Ctx& g = b.g;
    const Dialog& d = b.d;
    const bool popup = !isPlain(d);
    const float left = b.is.said ? 38.0f : 0.0f;
    const float column = b.wide - left;
    const float cross = popup && d.cancel ? 20.0f : 0.0f;   // ce que sa croix prend au premier de ses textes
    const float top = y;
    if (b.is.said) drawLogo(g, d.nature, b.is, 0, y, 26);
    if (!d.title.empty()) {
        const float css = popup ? 16.0f : 15.0f;
        y += writeLines(g, g.bold, css, popup ? 25.6f : 21.75f, left, y, g.c->ink, folded(g, b.st, "titre", g.bold, css, d.title, column - cross)) + (popup ? 6 : 8);
    }
    if (!d.text.empty() || !popup) {
        const bool first = popup && d.title.empty();
        if (first && b.is.said) y += 3;
        const auto lines = [&](float w) -> const std::vector<std::string>& { return folded(b.g, b.st, "texte", b.g.regular, 14, d.text, w); };
        const auto measure = [&](float w) { return 20.3f * static_cast<float>(lines(w).size()); };
        const auto draw = [&](float x, float at, float w) {
            writeLines(b.g, b.g.regular, 14, 20.3f, x, at, b.g.c->ink, lines(w));
            // Un texte qui défile suit les touches des pages, tant qu'elles ne sont à rien d'autre.
            const std::string& has = b.st.all.dialogAt;
            if (!b.keys || b.st.dialogTyping || has == "curseur" || has == "menu" || ImGui::GetScrollMaxY() <= 0) return;
            const float page = (std::max)(20.0f, ImGui::GetWindowSize().y - 20 * b.g.k);
            if (ImGui::IsKeyPressed(ImGuiKey_PageDown)) ImGui::SetScrollY(ImGui::GetScrollY() + page);
            if (ImGui::IsKeyPressed(ImGuiKey_PageUp)) ImGui::SetScrollY((std::max)(0.0f, ImGui::GetScrollY() - page));
        };
        y += roomFor(b, "##texte", left, y, first ? column - cross : column, (std::max)(20.3f, 0.5f * b.tall), measure, draw) + 12;
    }
    return b.is.said ? (std::max)(y, top + 26) : y;
}

// Son image, à ses proportions, jamais agrandie ; quatre dixièmes de la fenêtre au plus en hauteur.
float drawPopupPicture(Boxed& b, float y)
{
    const Ctx& g = b.g;
    const Picture& picture = b.d.picture;
    if (!picture.pixels || picture.width <= 0 || picture.height <= 0) return y;
    const float pw = static_cast<float>(picture.width);
    const float ph = static_cast<float>(picture.height);
    const float fit = (std::min)(1.0f, (std::min)(b.wide / pw, (std::max)(24.0f, 0.4f * b.tall) / ph));
    const float w = pw * fit;
    const float h = ph * fit;
    const float enough = 1 / (fit * g.k);
    const std::string key = "boite";
    const Canvas& canvas = canvasOf(b.st, key, picture, enough >= 2 ? static_cast<int>((std::min)(enough, 100000.0f)) : 1);
    const float x = (b.wide - w) / 2;
    const ImVec2 p{g.X(x), g.Y(y)};
    const ImVec2 q{g.X(x + w), g.Y(y + h)};
    if (canvas.texture && q.x > p.x && q.y > p.y) drawThrough(g.dl, canvas.texture, p, q, p, q, 0, imageTint());
    if (b.there) b.st.zones["boite/image"] = ImVec4(p.x, p.y, q.x, q.y);
    return y + h + 12;
}

// Le carré d'une case, le rond d'une réponse, de 16 px, vide ou non.
void drawMark(const Boxed& b, float x, float y, bool on, bool round)
{
    const Ctx& g = b.g;
    const Palette& c = *g.c;
    // Sur un pixel entier, comme une page les pose : un trait d'un pixel, entre deux, serait flou.
    x = (g.X(x) - g.o.x) / g.k;
    y = (g.Y(y) - g.o.y) / g.k;
    if (round) {
        disc(g, x + 8, y + 8, 7.5f, c.surface);
        ring(g, x + 8, y + 8, 7.5f, 1, on ? b.is.color : c.slate);
        if (on) disc(g, x + 8, y + 8, 5, b.is.color);
        return;
    }
    box(g, x, y, 16, 16, on ? b.is.color : c.surface, on ? b.is.color : c.slate, 1, 2);
    if (!on) return;
    const ImVec2 tick[3] = {spot(g, x + 3.3f, y + 8.3f), spot(g, x + 6.7f, y + 11.7f), spot(g, x + 12.8f, y + 4.8f)};
    g.dl->AddPolyline(tick, 3, col(b.is.on), 2.3f * g.k);
}

// Les cases à cocher, ou les réponses, une par ligne ; plus hautes que quatre dixièmes de la fenêtre, elles défilent. La touche Tab
// s'arrête à chaque case ; d'une liste de réponses, une seule fois : les flèches y passent de l'une à l'autre.
float drawRows(Boxed& b, float y)
{
    Common& all = b.st.all;
    const std::vector<std::string>& items = b.d.items;
    const bool round = hasChoices(b.d);
    const auto lines = [&](std::size_t n, float w) -> const std::vector<std::string>& { return folded(b.g, b.st, "ligne" + std::to_string(n), b.g.regular, 14, items[n], w - 37); };
    const auto high = [&](std::size_t n, float w) { return 8 + (std::max)(17.0f, 19.6f * static_cast<float>(lines(n, w).size())); };
    const auto measure = [&](float w) {
        float whole = 0;
        for (std::size_t n = 0; n < items.size(); ++n) whole += high(n, w);
        return whole;
    };
    if (round) {
        if (b.keys && b.holds("choix")) {
            const int count = static_cast<int>(items.size());
            int to = all.dialogPick;
            if (ImGui::IsKeyPressed(ImGuiKey_DownArrow) || ImGui::IsKeyPressed(ImGuiKey_RightArrow)) to = (to + 1) % count;
            else if (ImGui::IsKeyPressed(ImGuiKey_UpArrow) || ImGui::IsKeyPressed(ImGuiKey_LeftArrow)) to = to <= 0 ? count - 1 : to - 1;
            else if (ImGui::IsKeyPressed(ImGuiKey_Space, false)) to = (std::max)(0, to);
            if (to != all.dialogPick) {
                all.dialogPick = to;
                all.dialogReveal = b.st.dialogKeys = true;
                b.st.frames = 3;
            }
        }
        b.stops.push_back("choix");
    }
    const auto draw = [&](float x, float at, float w) {
        for (std::size_t n = 0; n < items.size(); ++n) {
            const std::string key = (round ? "choix" : "case") + std::to_string(n);
            const float h = high(n, w);
            // Le clavier d'une liste de réponses est à celle qui est choisie, ou à la première.
            const bool here = !round || static_cast<int>(n) == (std::max)(0, all.dialogPick);
            const std::string stop = round ? "choix" : key;
            const Press p = pressIn(b, key, stop, x, at, w, h, true, here);
            if (!round) b.stops.push_back(key);
            const bool byKey = !round && b.keys && b.holds(key) && ImGui::IsKeyPressed(ImGuiKey_Space, false);
            if (p.clicked || byKey) {
                if (round) all.dialogPick = static_cast<int>(n);
                else all.dialogOn[n] = !all.dialogOn[n];
                if (byKey) b.st.dialogKeys = true;
                b.st.frames = 3;
            }
            const bool on = round ? all.dialogPick == static_cast<int>(n) : static_cast<bool>(all.dialogOn[n]);
            if (p.hovered) box(b.g, x, at, w, h, b.g.c->hover, 0, 0, 3);
            drawMark(b, x + 6, at + 5, on, round);
            if (here && b.ringed(stop)) ringAt(b, x + 6, at + 5, 16, 16, round ? 8.0f : 2.0f);
            writeLines(b.g, b.g.regular, 14, 19.6f, x + 31, at + 4, b.g.c->ink, lines(n, w));
            at += h;
        }
    };
    return y + roomFor(b, "##lignes", -6, y, b.wide + 12, (std::max)(28.0f, 0.4f * b.tall), measure, draw) + 8;
}

// Les réponses, un bouton chacune : il répond aussitôt.
float drawAnswers(Boxed& b, float y)
{
    Common& all = b.st.all;
    const std::vector<std::string>& items = b.d.items;
    const auto lines = [&](std::size_t n, float w) -> const std::vector<std::string>& { return folded(b.g, b.st, "ligne" + std::to_string(n), b.g.regular, 14, items[n], w - 34); };
    const auto high = [&](std::size_t n, float w) { return 18 + 20.3f * static_cast<float>(lines(n, w).size()); };
    const auto measure = [&](float w) {
        float whole = 8;
        for (std::size_t n = 0; n < items.size(); ++n) whole += high(n, w) + (n ? 6 : 0);
        return whole;
    };
    const auto draw = [&](float x, float at, float w) {
        at += 4;
        for (std::size_t n = 0; n < items.size(); ++n) {
            const std::string key = "choix" + std::to_string(n);
            const float h = high(n, w);
            const Press p = pressIn(b, key, key, x + 4, at, w - 8, h);
            b.stops.push_back(key);
            const bool byKey = b.keys && b.holds(key) && (ImGui::IsKeyPressed(ImGuiKey_Space, false) || ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false));
            if (p.clicked || byKey) {
                all.dialogPick = static_cast<int>(n);
                b.chosen = 0;
            }
            const bool lit = p.hovered || all.dialogPick == static_cast<int>(n);
            box(b.g, x + 4, at, w - 8, h, b.g.c->surface, lit ? b.is.color : b.g.c->edge, 1, 3);
            if (lit) box(b.g, x + 5, at + 1, 3, h - 2, b.is.color, 0, 0);
            if (b.ringed(key)) ringAt(b, x + 4, at, w - 8, h, 3);
            writeLines(b.g, b.g.regular, 14, 20.3f, x + 17, at + 9, b.g.c->ink, lines(n, w));
            at += h + 6;
        }
    };
    return y + roomFor(b, "##reponses", -4, y, b.wide + 8, (std::max)(46.0f, 0.5f * b.tall), measure, draw) + 12;
}

// Les réponses dans une liste qui se déplie, à la façon d'une énumération (bodyEnum).
float drawUnrolling(Boxed& b, float y)
{
    Common& all = b.st.all;
    const Ctx& g = b.g;
    // Rien n'est choisi au départ : une ligne de plus le dit, et y ramène.
    const int none = b.d.pick < 0 ? 1 : 0;
    const float h = 32;
    const std::string shown = all.dialogPick < 0 ? "Choisir" + b.st.dots : replaced(b.d.items[static_cast<std::size_t>(all.dialogPick)], '\n', " ");
    const Press p = pressIn(b, "menu", "menu", 0, y, b.wide, h);
    b.stops.push_back("menu");
    const int count = static_cast<int>(b.d.items.size());
    const auto choose = [&](int to) {
        all.dialogPick = (std::max)(-none, (std::min)(to, count - 1));
        b.st.frames = 3;
    };
    bool opening = p.clicked;
    if (b.keys && b.holds("menu")) {
        // Entrée vaut le premier bouton, s'il est actif ; sinon elle déplie, comme Espace.
        if (ImGui::IsKeyPressed(ImGuiKey_Space, false) || (b.wanting && (ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false)))) opening = true;
        else if (ImGui::IsKeyPressed(ImGuiKey_DownArrow)) choose(all.dialogPick + 1);
        else if (ImGui::IsKeyPressed(ImGuiKey_UpArrow)) choose(all.dialogPick - 1);
        else if (ImGui::IsKeyPressed(ImGuiKey_Home, false)) choose(0);
        else if (ImGui::IsKeyPressed(ImGuiKey_End, false)) choose(count - 1);
    }
    if (opening) {
        all.dialogUnrolled = true;
        all.dialogRow = (std::max)(0, all.dialogPick + none);
    }
    box(g, 0, y, b.wide, h, g.c->surface, g.c->edge, 1, 3);
    text(g, g.regular, 14, h, 12, y, g.c->ink, fitted(g, g.regular, 14, shown, b.wide - 12 - 26));
    const ImVec2 arrow = spot(g, b.wide - 14, y + h / 2);
    const float d = 4 * g.k;
    g.dl->AddTriangleFilled({arrow.x - d, arrow.y - d * 0.5f}, {arrow.x + d, arrow.y - d * 0.5f}, {arrow.x, arrow.y + d * 0.7f}, col(g.c->ink));
    if (b.ringed("menu") || all.dialogUnrolled) ringAt(b, 0, y, b.wide, h, 3, -1);
    if (all.dialogUnrolled) {
        std::vector<TypeValue> values(static_cast<std::size_t>(count + none));
        if (none) values[0].name = "Choisir" + b.st.dots;
        for (int n = 0; n < count; ++n) values[static_cast<std::size_t>(n + none)].name = replaced(b.d.items[static_cast<std::size_t>(n)], '\n', " ");
        Ctx plain = g;
        plain.mono = g.regular;   // ses lignes sont des phrases
        const Dropped drop = dropList(plain, b.st, "boite/menu", {g.X(0), g.Y(y), g.X(b.wide), g.Y(y + h)}, g.X(b.wide) - g.X(0), values, all.dialogRow, opening);
        if (drop.chosen >= 0 && drop.key != ImGuiKey_Tab) choose(drop.chosen - none);
        all.dialogUnrolled = drop.open;
    }
    b.st.said["boite/menu"] = shown;
    return y + h + 6;
}

// Une saisie : une ligne, des étoiles à la place des lettres, plusieurs lignes ; l'unité d'un nombre à sa droite.
float drawEntry(Boxed& b, float y)
{
    State& st = b.st;
    const Ctx& g = b.g;
    const Palette& c = *g.c;
    const bool lines = b.d.kind == "prompt" && b.d.look == "lines";
    const std::string unit = b.d.kind == "number" ? b.d.hint : std::string();
    const float w = (std::max)(60.0f, b.wide - (unit.empty() ? 0.0f : 10 + textWidth(g, g.regular, 14, unit)));
    const float h = lines ? 96.0f : 32.0f;
    const ImVec2 p{g.X(0), g.Y(y)};
    const ImVec2 q{g.X(w), g.Y(y + h)};
    const float size = g.size(g.regular, 14);
    const ImVec2 pad{std::floor(8 * g.k), std::floor(lines ? 6 * g.k : (q.y - p.y - size) / 2)};
    g.dl->AddRectFilled(p, q, col(c.surface), cornerOf(g, 3));
    // Ce qu'elle montre tant qu'elle est vide.
    if (b.d.kind == "prompt" && st.dialogText.empty() && !b.d.hint.empty()) {
        g.dl->PushClipRect(p, q, true);
        write(g.dl, g.regular, size, {p.x + pad.x, p.y + pad.y}, col(c.slate2), b.d.hint.c_str(), b.d.hint.c_str() + b.d.hint.size());
        g.dl->PopClipRect();
    }
    ImGui::SetCursorScreenPos(p);
    ImGui::PushFont(g.regular.font, size);
    ImGui::PushStyleVar(ImGuiStyleVar_FramePadding, pad);
    ImGui::PushStyleColor(ImGuiCol_FrameBg, IM_COL32(0, 0, 0, 0));
    ImGui::PushStyleColor(ImGuiCol_TextSelectedBg, c.selection);
    ImGui::PushStyleColor(ImGuiCol_InputTextCursor, c.ink);
    pushScrollStyle(g);
    if (st.dialogFocus) ImGui::SetKeyboardFocusHere();
    EditHooks hooks;
    hooks.text = &st.dialogText;
    hooks.most = b.d.most;
    hooks.toEnd = lines && st.all.dialogFresh;
    const std::string before = st.dialogText;
    ImGuiInputTextFlags flags = ImGuiInputTextFlags_CallbackResize | ImGuiInputTextFlags_EnterReturnsTrue | pastedTabs();
    if (hooks.most > 0) flags |= ImGuiInputTextFlags_CallbackEdit;
    if (hooks.toEnd) flags |= ImGuiInputTextFlags_CallbackAlways;
    if (b.d.kind == "prompt" && b.d.look == "secret") flags |= ImGuiInputTextFlags_Password;
    bool entered = false;
    if (lines) entered = ImGui::InputTextMultiline("##saisie", st.dialogText.data(), st.dialogText.capacity() + 1, {q.x - p.x, q.y - p.y}, flags, editCallback, &hooks);
    else {
        ImGui::SetNextItemWidth(q.x - p.x);
        entered = ImGui::InputText("##saisie", st.dialogText.data(), st.dialogText.capacity() + 1, flags | ImGuiInputTextFlags_AutoSelectAll, editCallback, &hooks);
    }
    const bool active = ImGui::IsItemActive();
    const bool escaped = ImGui::IsItemDeactivated() && ImGui::IsKeyPressed(ImGuiKey_Escape, false);
    popScrollStyle();
    ImGui::PopStyleColor(3);
    ImGui::PopStyleVar();
    ImGui::PopFont();
    st.dialogTyping = active;
    if (active) {
        st.dialogFocus = st.all.dialogFresh = false;
        st.all.dialogAt = "saisie";
    }
    if (escaped && !b.d.cancel) {
        // Dear ImGui rend au champ son texte d'avant : d'une popup qu'Échap ne ferme pas, elle n'efface rien.
        st.dialogText = before;
        st.dialogFocus = st.all.dialogFresh = true;
        st.frames = 3;
    } else if (st.dialogText != before) st.dialogRefusal.clear();
    b.stops.push_back("saisie");
    if (b.there) st.zones["boite/saisie"] = ImVec4(p.x, p.y, q.x, q.y);
    if (isPlain(b.d)) g.dl->AddRect(p, q, active ? c.ink : c.edge, cornerOf(g, 3), active ? g.T(2) : g.T(1));
    else {
        g.dl->AddRect(p, q, col(c.edge), cornerOf(g, 3), g.T(1));
        if (active) ringAt(b, 0, y, w, h, 3, -1);   // sur son bord, comme un champ de l'outil
    }
    if (!unit.empty()) text(g, g.regular, 14, h, w + 10, y, c.ink, unit);
    b.entered = entered;
    return y + h + 6;
}

// Un nombre, par un curseur : la glissière d'un navigateur, comme celle de bodyNumber ; sa valeur et son unité à droite.
float drawNotches(Boxed& b, float y)
{
    State& st = b.st;
    const Ctx& g = b.g;
    const Dialog& d = b.d;
    double now = std::strtod(st.dialogText.c_str(), nullptr);
    const float unitW = d.hint.empty() ? 0.0f : 10 + textWidth(g, g.regular, 14, d.hint);
    const float readW = (std::max)(49.0f, (std::max)(textWidth(g, g.bold, 14, jsNumber(notched(d, d.low))), textWidth(g, g.bold, 14, jsNumber(notched(d, d.high)))));
    const float length = (std::max)(40.0f, b.wide - unitW - readW - 10);
    const Press p = pressIn(b, "curseur", "curseur", 0, y, length, 24);
    b.stops.push_back("curseur");
    double to = now;
    if (p.held) {
        const float along = (ImGui::GetIO().MousePos.x - (g.o.x + 8 * g.k)) / ((length - 16) * g.k);
        to = notched(d, d.low + static_cast<double>((std::min)(1.0f, (std::max)(0.0f, along))) * (d.high - d.low));
    } else if (b.keys && b.holds("curseur")) {
        // Au clavier : les flèches d'un cran, les pages de dix, Début et Fin aux bornes.
        const double step = notchOf(d);
        const double page = (std::max)(step, (d.high - d.low) / 10);
        if (ImGui::IsKeyPressed(ImGuiKey_RightArrow) || ImGui::IsKeyPressed(ImGuiKey_UpArrow)) to = now + step;
        else if (ImGui::IsKeyPressed(ImGuiKey_LeftArrow) || ImGui::IsKeyPressed(ImGuiKey_DownArrow)) to = now - step;
        else if (ImGui::IsKeyPressed(ImGuiKey_PageUp)) to = now + page;
        else if (ImGui::IsKeyPressed(ImGuiKey_PageDown)) to = now - page;
        else if (ImGui::IsKeyPressed(ImGuiKey_Home, false)) to = d.low;
        else if (ImGui::IsKeyPressed(ImGuiKey_End, false)) to = d.high;
        if (to != now) st.dialogKeys = true;
        to = to == now ? now : notched(d, to);
    }
    if (to != now) {
        now = to;
        st.dialogText = jsNumber(now);
        st.frames = 3;
    }
    const float part = static_cast<float>((std::min)(1.0, (std::max)(0.0, (now - d.low) / (d.high - d.low))));
    const float knob = 8 + (length - 16) * part;
    const float cy = y + 12;
    const float one = g.T(1);
    const float r = 4 * g.k;
    g.dl->AddRectFilled({g.X(2), g.Y(cy - 4)}, {g.X(length - 2), g.Y(cy + 4)}, col(g.c->slate2), r);
    g.dl->AddRectFilled({g.X(2) + one, g.Y(cy - 4) + one}, {g.X(length - 2) - one, g.Y(cy + 4) - one}, col(g.c->line2), r);
    g.dl->AddRectFilled({g.X(2) + one, g.Y(cy - 4) + one}, {g.X(knob), g.Y(cy + 4) - one}, col(b.is.color), r);
    disc(g, knob, cy, 8, b.is.color);
    if (b.ringed("curseur")) ringAt(b, 0, cy - 8, length, 16, 2, 3);
    text(g, g.bold, 14, 24, length + 10, y, g.c->ink, st.dialogText, 2, readW);
    if (!d.hint.empty()) text(g, g.regular, 14, 24, length + 10 + readW + 10, y, g.c->ink, d.hint);
    st.said["boite/curseur"] = st.dialogText;
    return y + 30;
}

// La ligne sous ce qu'on règle : ce qui manque, ce que le nombre attendu a de bornes, en gris ; ce qui ne va pas, en rouge. Elle a toujours sa
// place, là où il peut y avoir quelque chose à dire : rien ne bouge quand cela vient.
float drawNote(Boxed& b, float y, const std::string& wants)
{
    const Dialog& d = b.d;
    if (!(d.kind == "input" || (d.kind == "number" && !hasSlider(d)) || d.need != 0)) return y;
    const std::string bounds = d.kind == "number" ? boundsSaid(d) : std::string();
    const std::string note = !b.st.dialogRefusal.empty() ? b.st.dialogRefusal : !wants.empty() ? wants : bounds.empty() ? std::string() : "Un nombre " + bounds + ".";
    b.st.said["boite/note"] = note;
    const float line = 18.1f;
    return y + (std::max)(line, writeLines(b.g, b.g.regular, 12.5f, line, 0, y, b.st.dialogRefusal.empty() ? b.g.c->slate : b.g.c->err, folded(b.g, b.st, "note", b.g.regular, 12.5f, note, b.wide))) + 6;
}

// Ses boutons, à droite ; le premier est le dernier de la rangée. Trop larges pour elle, ils se resserrent, et leur texte passe à la ligne.
// Le temps qu'il reste à une popup qui se referme d'elle-même est sur le bouton qu'elle dit ; à défaut, à gauche des autres.
float drawButtons(Boxed& b, float y)
{
    State& st = b.st;
    const Ctx& g = b.g;
    const Palette& c = *g.c;
    const std::vector<std::string> labels = buttonsOf(b.d);
    const int first = isDirect(b.d) ? 1 : 0;   // les réponses y tiennent lieu de premier bouton
    std::vector<int> shown;
    for (int n = static_cast<int>(labels.size()) - 1; n >= first; --n) shown.push_back(n);
    std::string left;
    int counting = -1;
    std::string seconds;
    if (st.all.dialogUntil != Clock::time_point{}) {
        const double rest = (std::max)(0.0, std::chrono::duration<double>(st.all.dialogUntil - Clock::now()).count());
        const double whole = std::ceil(rest);
        seconds = std::to_string(static_cast<long long>(whole));
        redrawIn(st, rest > 0 ? rest - (whole - 1) : 0);
        if (std::find(shown.begin(), shown.end(), b.d.late) != shown.end()) counting = b.d.late;
        else left = "Se ferme dans " + seconds + " s";
        st.said["boite/reste"] = counting < 0 ? left : labels[static_cast<std::size_t>(counting)] + " (" + seconds + ")";
    }
    if (shown.empty() && left.empty()) return y;
    const auto named = [&](int n) { return labels[static_cast<std::size_t>(n)] + (n == counting ? " (" + seconds + ")" : ""); };
    const float free = b.wide - (left.empty() ? 0.0f : textWidth(g, g.regular, 12.5f, left) + 8);
    std::vector<float> widths;
    float total = 0;
    float apart = 0;
    for (const int n : shown) {
        widths.push_back((std::max)(76.0f, std::ceil(textWidth(g, g.regular, 14, named(n))) + 26));
        apart += total > 0 ? 8 : 0;
        total += widths.back();
    }
    if (total + apart > free) {
        const float fit = (std::max)(0.1f, (free - apart) / total);
        total = 0;
        for (float& w : widths) total += w = (std::max)(40.0f, w * fit);
    }
    std::vector<std::vector<std::string>> lines;
    std::size_t most = 1;
    for (std::size_t k = 0; k < shown.size(); ++k) {
        lines.push_back(wrapped(g, g.regular, 14, named(shown[k]), widths[k] - 25));
        most = (std::max)(most, lines.back().size());
    }
    const float h = shown.empty() ? 18.1f : 12 + 20.3f * static_cast<float>(most);
    if (!left.empty()) text(g, g.regular, 12.5f, h, 0, y, c.slate, left);
    float x = (std::max)(0.0f, b.wide - total - apart);
    for (std::size_t k = 0; k < shown.size(); ++k) {
        const int n = shown[k];
        const std::string key = std::to_string(n);
        const bool main = n == 0;
        const bool live = !main || !b.wanting;
        const float w = widths[k];
        const Press p = pressIn(b, key, key, x, y, w, h, live);
        if (live) b.stops.push_back(key);
        if (p.clicked) b.press = n;
        const bool lit = p.hovered || p.held;
        // Inactif, il est pâli d'un bloc : ses lettres sur son fond pâli, comme dans la page (opacity), non pâlies une seconde fois.
        const auto faded = [&](ImU32 color) { return live ? color : mix(color, c.pop, 0.45f); };
        const ImU32 fill = main ? (!lit ? b.is.color : b.is.said ? brighter(b.is.color, 1.12f) : c.ink2) : !lit ? c.surface : p.held ? c.line : c.hover;
        box(g, x, y, w, h, faded(fill), faded(main ? b.is.color : c.edge), 1, 3);
        const float top = y + (h - 20.3f * static_cast<float>(lines[k].size())) / 2;
        for (std::size_t line = 0; line < lines[k].size(); ++line) text(g, g.regular, 14, 20.3f, x, top + 20.3f * static_cast<float>(line), faded(main ? b.is.on : c.ink), lines[k][line], 1, w);
        if (b.ringed(key)) ringAt(b, x, y, w, h, 3);
        x += w + 8;
    }
    return y + h;
}

// La boîte en cours, au milieu de la fenêtre. g : à l'échelle de l'écran, non à celle de la zone — elle garde sa taille quand la fenêtre
// grandit.
void drawDialog(Ctx g, State& st)
{
    const float k = g.k;
    const Palette& c = *g.c;
    const ImGuiIO& io = ImGui::GetIO();
    Common& all = st.all;
    const Dialog& d = st.dialog;
    const bool popup = !isPlain(d);
    Boxed b(st, d, g, natureOf(c, popup ? d.nature : std::string()));
    ImGui::OpenPopup("##boite");
    const float width = std::floor((std::min)(static_cast<float>(popup && d.width > 0 ? d.width : 430) * k, io.DisplaySize.x - 32 * k));
    ImGui::SetNextWindowPos({std::floor(io.DisplaySize.x / 2), std::floor(io.DisplaySize.y / 2)}, ImGuiCond_Always, {0.5f, 0.5f});
    ImGui::SetNextWindowSize({width, 0});
    ImGui::SetNextWindowSizeConstraints({width, 0}, {width, (std::max)(60 * k, io.DisplaySize.y - 12 * k)});
    const float edge = (std::max)(1.0f, std::floor(k));   // son trait est autour de sa marge, comme dans la page
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(std::floor(18 * k) + edge, std::floor(16 * k) + edge));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, cornerOf(g, 6));
    ImGui::PushStyleVar(ImGuiStyleVar_PopupRounding, cornerOf(g, 6));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, edge);
    ImGui::PushStyleVar(ImGuiStyleVar_PopupBorderSize, edge);
    ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_Alpha, 1.0f);
    ImGui::PushStyleColor(ImGuiCol_PopupBg, c.pop);
    ImGui::PushStyleColor(ImGuiCol_Border, c.edge);
    ImGui::PushStyleColor(ImGuiCol_ModalWindowDimBg, c.backdrop);
    ImGui::PushStyleColor(ImGuiCol_Text, c.ink);
    pushScrollStyle(g);
    if (ImGui::BeginPopupModal("##boite", nullptr, ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_AlwaysAutoResize)) {
        ImGui::PushItemFlag(ImGuiItemFlags_NoTabStop, true);   // la touche Tab est tenue ici
        // À sa première image, Dear ImGui mesure la boîte sans la montrer : rien ne s'y clique encore, et ses zones ne
        // sont dites qu'à l'image suivante — un scénario n'y pointe pas avant qu'elle soit là.
        b.fresh = ImGui::IsWindowAppearing();
        b.there = !b.fresh;
        if (b.fresh) st.frames = (std::max)(st.frames, 3);
        b.keys = !st.popup && !all.dialogUnrolled;
        const ImVec2 origin = ImGui::GetCursorScreenPos();
        b.g.dl = ImGui::GetWindowDrawList();
        b.g.o = origin;
        b.wide = ImGui::GetContentRegionAvail().x / k;
        b.tall = io.DisplaySize.y / k;
        // Le clavier : la touche Tab passe de ce qu'on règle aux boutons, de gauche à droite — le premier bouton, celui de la
        // touche Entrée, est le dernier de la rangée —, puis à la croix, et revient.
        if (b.keys && !all.dialogStops.empty() && ImGui::IsKeyPressed(ImGuiKey_Tab, true) && !io.KeyCtrl && !io.KeyAlt && !io.KeySuper) {
            const std::vector<std::string>& order = all.dialogStops;
            const auto found = std::find(order.begin(), order.end(), all.dialogAt);
            const auto count = static_cast<std::ptrdiff_t>(order.size());
            const std::ptrdiff_t from = found != order.end() ? found - order.begin() : io.KeyShift ? count : -1;
            all.dialogAt = order[static_cast<std::size_t>((from + (io.KeyShift ? count - 1 : 1)) % count)];
            st.dialogKeys = all.dialogReveal = true;
            if (all.dialogAt == "saisie") st.dialogFocus = true;
            else ImGui::ClearActiveID();
        }
        const std::string wants = dialogWants(st);
        b.wanting = !wants.empty();
        float y = b.is.said ? 3.0f : 0.0f;
        y = drawHead(b, y);
        y = drawPopupPicture(b, y);
        if (isDirect(d)) y = drawAnswers(b, y);
        else if (hasChoices(d) && d.look == "menu") y = drawUnrolling(b, y);
        else if (hasBoxes(d) || hasChoices(d)) y = drawRows(b, y);
        else if (hasSlider(d)) y = drawNotches(b, y);
        else if (hasEntry(d)) y = drawEntry(b, y);
        y = drawNote(b, y, wants);
        y = drawButtons(b, y);
        if (popup && d.cancel) {
            const float x = b.wide + 18 - 32;   // à six pixels de ses bords
            const float top = b.is.said ? -7.0f : -10.0f;
            const Press p = pressIn(b, "croix", "croix", x, top, 26, 26);
            b.stops.push_back("croix");
            drawCross(b.g, x, top, p.hovered);
            if (b.ringed("croix")) ringAt(b, x, top, 26, 26, 3);
            if (p.clicked) b.chosen = -1;
        }
        ImGui::SetCursorScreenPos(origin);
        ImGui::Dummy({1, std::ceil(y * k)});
        if (b.is.said) {
            // Sa bande, en haut : à sa couleur, dans l'arrondi de ses coins.
            const ImVec2 p = ImGui::GetWindowPos();
            const ImVec2 q{p.x + ImGui::GetWindowSize().x, p.y + ImGui::GetWindowSize().y};
            b.g.dl->PushClipRect(p, {q.x, p.y + b.g.T(4)}, false);
            b.g.dl->AddRectFilled(p, q, col(b.is.color), cornerOf(g, 6));
            b.g.dl->PopClipRect();
        }
        // Ce qu'on a fait : un bouton cliqué, ou celui que le clavier actionne. Entrée vaut le premier d'où qu'on soit, sauf sur un autre.
        const int count = static_cast<int>(buttonsOf(d).size());
        if (b.chosen == kWaiting && b.press == kWaiting && (b.keys || b.entered)) {
            const bool enter = ImGui::IsKeyPressed(ImGuiKey_Enter, false) || ImGui::IsKeyPressed(ImGuiKey_KeypadEnter, false);
            const bool space = ImGui::IsKeyPressed(ImGuiKey_Space, false);
            const std::string& at = all.dialogAt;
            const bool button = !at.empty() && at[0] >= '0' && at[0] <= '9';
            if (d.cancel && ImGui::IsKeyPressed(ImGuiKey_Escape, false)) b.chosen = -1;
            else if (b.entered) b.press = 0;
            else if (st.dialogTyping) b.press = kWaiting;
            else if (button && (enter || space)) b.press = std::atoi(at.c_str());
            else if (at == "croix" && (enter || space)) b.chosen = -1;
            else if (enter && !button && count > 0 && !isDirect(d)) b.press = 0;
        }
        if (b.press > 0) b.chosen = b.press;
        else if (b.press == 0 && dialogWants(st).empty() && !all.dialogUnrolled) {
            st.dialogRefusal = dialogRefuses(st);
            if (st.dialogRefusal.empty()) b.chosen = 0;
            else {
                st.dialogFocus = true;
                all.dialogAt = "saisie";
                st.frames = 3;
            }
        }
        all.dialogStops = std::move(b.stops);
        const ImVec2 at = ImGui::GetWindowPos();
        const ImVec2 size = ImGui::GetWindowSize();
        all.dialogBox = {at.x, at.y, at.x + size.x, at.y + size.y};
        if (b.there) all.dialogReveal = false;
        ImGui::PopItemFlag();
        if (b.chosen != kWaiting) {
            answerDialog(st, b.chosen);
            ImGui::CloseCurrentPopup();
        }
        ImGui::EndPopup();
    }
    popScrollStyle();
    ImGui::PopStyleColor(4);
    ImGui::PopStyleVar(7);
}

// Les notifications : une pile dans chaque coin, la dernière au plus près du coin. Chacune s'en va d'elle-même, son temps compté depuis
// qu'on la voit ; mais pas sous la souris de qui la lit.
void drawNotices(const Ctx& flat, State& st)
{
    Common& all = st.all;
    const ImGuiIO& io = ImGui::GetIO();
    const Palette& c = *flat.c;
    const float k = flat.k;
    const float wide = (std::min)(340.0f, io.DisplaySize.x / k - 24);
    const float tall = io.DisplaySize.y / k;
    const Clock::time_point now = Clock::now();
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowMinSize, ImVec2(1, 1));
    ImGui::PushStyleVar(ImGuiStyleVar_Alpha, 1.0f);
    for (const char* const corner : {"tr", "tl", "br", "bl"}) {
        const bool low = corner[0] == 'b';
        const float left = corner[1] == 'l' ? 12 : io.DisplaySize.x / k - 12 - wide;
        float next = low ? tall - 40 : 12;
        for (std::size_t n = all.cards.size(); n-- > 0;) {
            Card& card = all.cards[n];
            if (card.host != st.mine || card.of.corner != corner) continue;
            if (!std::exchange(card.seen, true) && card.of.lasts > 0) card.until = now + std::chrono::milliseconds(card.of.lasts);
            const std::string name = "avis" + std::to_string(card.id);
            const std::string heading = name + "/titre";
            Boxed b(st, st.dialog, flat, natureOf(c, card.of.nature));
            Ctx& g = b.g;
            // Son titre et son texte, à droite de son logo ; un texte plus haut que trois dixièmes de la fenêtre défile.
            const float from = b.is.said ? 48.0f : 16.0f;
            const float column = wide - from - 35;
            const auto lines = [&](float w) -> const std::vector<std::string>& { return folded(b.g, st, name, b.g.regular, 13.5f, card.of.text, w); };
            const auto measure = [&](float w) { return card.of.text.empty() ? 0.0f : 18.9f * static_cast<float>(lines(w).size()); };
            const float most = (std::max)(18.9f, 0.3f * tall);
            const std::vector<std::string>& title = folded(g, st, heading, g.bold, 13.5f, card.of.title, column);
            const float titleH = card.of.title.empty() ? 0.0f : 21.6f * static_cast<float>(title.size());
            const float h = 22 + (std::max)(b.is.said ? 22.0f : 0.0f, titleH + (std::min)(most, measure(column)));
            const float top = low ? next - h : next;
            next = low ? top - 8 : top + h + 8;
            const ImVec2 p{std::floor(left * k), std::floor(top * k)};
            const ImVec2 q{std::floor((left + wide) * k), std::floor((top + h) * k)};
            ImGui::SetNextWindowPos(p);
            ImGui::SetNextWindowSize({q.x - p.x, q.y - p.y});
            if (ImGui::Begin(("##" + name).c_str(), nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoBackground | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoNav)) {
                // Une boîte de dialogue est devant elle, comme dans la page, même si elle arrive après.
                if (ImGuiWindow* const modal = ImGui::FindWindowByName("##boite"); modal && modal->Active) ImGui::BringWindowToDisplayBehind(ImGui::GetCurrentWindow(), modal);
                ImGui::PushItemFlag(ImGuiItemFlags_NoTabStop, true);
                g.dl = ImGui::GetWindowDrawList();
                g.o = p;
                box(g, 0, 0, wide, h, c.pop, c.edge, 1, 3);
                g.dl->PushClipRect(p, {p.x + g.T(4), q.y}, false);
                g.dl->AddRectFilled(p, q, col(b.is.color), cornerOf(g, 3));
                g.dl->PopClipRect();
                if (b.is.said) drawLogo(g, card.of.nature, b.is, 16, 11, 22);
                writeLines(g, g.bold, 13.5f, 21.6f, from, 11, c.ink, title);
                if (!card.of.text.empty()) {
                    const auto draw = [&](float x, float y, float w) { writeLines(b.g, b.g.regular, 13.5f, 18.9f, x, y, c.ink, lines(w)); };
                    roomFor(b, "##texte", from, 11 + titleH, column, most, measure, draw);
                }
                ImGui::SetCursorScreenPos({g.X(wide - 33), g.Y(7)});
                if (ImGui::InvisibleButton("##croix", {std::floor(26 * k), std::floor(26 * k)})) card.closed = true;
                const bool aimed = ImGui::IsItemHovered();
                if (aimed) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
                drawCross(g, wide - 33, 7, aimed);
                if (card.until != Clock::time_point{}) {
                    if (ImGui::IsWindowHovered(ImGuiHoveredFlags_ChildWindows)) card.read = true;
                    else {
                        if (std::exchange(card.read, false)) card.until = (std::max)(card.until, now + std::chrono::milliseconds(1500));
                        if (now >= card.until) card.closed = true;
                        else redrawIn(st, std::chrono::duration<double>(card.until - now).count());
                    }
                }
                st.zones[name] = ImVec4(p.x, p.y, q.x, q.y);
                st.zones[name + "/croix"] = ImVec4(g.X(wide - 33), g.Y(7), g.X(wide - 7), g.Y(33));
                ImGui::PopItemFlag();
            }
            ImGui::End();
        }
    }
    ImGui::PopStyleVar(5);
    for (std::size_t n = all.cards.size(); n-- > 0;) {
        if (!all.cards[n].closed) continue;
        const std::string name = "avis" + std::to_string(all.cards[n].id);
        st.folds.erase(name);   // les lignes de son texte
        st.folds.erase(name + "/titre");
        all.cards.erase(all.cards.begin() + static_cast<std::ptrdiff_t>(n));
        st.frames = 3;
    }
}

// Le programme en dit une : elle va à la fenêtre qui a le clavier, comme une boîte de dialogue. Au-delà de cinq, la plus ancienne s'en va.
void showNotice(State& st, std::uint64_t id, const Notice& notice)
{
    Common& all = st.all;
    Card card;
    card.id = id;
    card.of = notice;
    if (notice.corner != "tl" && notice.corner != "br" && notice.corner != "bl") card.of.corner = "tr";
    card.host = all.active;
    all.cards.push_back(std::move(card));
    if (all.cards.size() > kNotices) all.cards.erase(all.cards.begin());
    st.frames = 3;
}

// La ligne d'état, en bas à droite : la fin du diagramme, l'erreur qui l'a arrêté. Un clic l'efface.
void drawStatus(const Ctx& g, State& st)
{
    if (st.status.empty()) return;
    const ImGuiIO& io = ImGui::GetIO();
    const float k = g.k;
    const float size = g.size(g.regular, 12);
    const float wrap = (std::max)(60.0f, io.DisplaySize.x - 36 * k);
    const ImVec2 dim = g.regular.font->CalcTextSizeA(size, FLT_MAX, wrap, st.status.c_str(), st.status.c_str() + st.status.size());
    const ImVec2 b{io.DisplaySize.x - std::floor(8 * k), io.DisplaySize.y - std::floor(8 * k)};
    const ImVec2 a{std::floor(b.x - dim.x - 20 * k), std::floor(b.y - dim.y - 8 * k)};
    const ImU32 fill = st.statusError ? rgb(0xb3261e) : g.c->dark ? rgb(0xe6eaef) : rgb(0x18222e);
    const ImU32 ink = st.statusError ? rgb(0xffffff) : g.c->dark ? rgb(0x101419) : rgb(0xffffff);
    ImGui::SetNextWindowPos(a);
    ImGui::SetNextWindowSize({b.x - a.x, b.y - a.y});
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 3 * k);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowMinSize, ImVec2(1, 1));
    ImGui::PushStyleVar(ImGuiStyleVar_Alpha, 1.0f);
    ImGui::PushStyleColor(ImGuiCol_WindowBg, fill);
    bool erase = false;
    if (ImGui::Begin("##etat", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoNav)) {
        ImGui::PushItemFlag(ImGuiItemFlags_NoTabStop, true);
        ImGui::SetCursorScreenPos(a);
        erase = ImGui::InvisibleButton("##effacer", {b.x - a.x, b.y - a.y});
        if (ImGui::IsItemHovered()) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
        ImGui::PopItemFlag();
        ImGui::GetWindowDrawList()->AddText(g.regular.font, size, {std::floor(a.x + 10 * k), std::floor(a.y + 4 * k)}, ink, st.status.c_str(), st.status.c_str() + st.status.size(), wrap);
        st.zones["etat"] = ImVec4(a.x, a.y, b.x, b.y);
    }
    ImGui::End();
    ImGui::PopStyleColor(1);
    ImGui::PopStyleVar(5);
    if (erase) {
        st.status.clear();
        st.frames = 3;
    }
}

// ----------------------------------------------------------------------------------------------------------------------
// Les images de la vue, l'icône de la fenêtre
// ----------------------------------------------------------------------------------------------------------------------

const Asset* assetNamed(const Desktop& desktop, const std::string& path)
{
    for (std::size_t k = 0; k < desktop.assetCount; ++k)
        if (path == desktop.assets[k].path) return &desktop.assets[k];
    return nullptr;
}

// Les images que nomment les éléments d'une fenêtre : chacune est décodée une fois, et donnée à sa carte graphique. Celle qui
// ne se lit pas, ou que la carte refuse (trop grande), garde sa place : un cadre en tirets, et son nom.
void loadImages(const Desktop& desktop, SDL_Renderer* renderer, State& st)
{
    for (const Item& it : st.vue.items) {
        if (it.kind != "image" || hostOf(st.all, it.popup) != st.mine) continue;
        const std::string src = textOf(it.props, "src");
        if (src.empty() || st.images.count(src)) continue;
        Texture& slot = st.images[src];
        const Asset* asset = assetNamed(desktop, src);
        Decoded picture;
        if (!asset || !desktop.decode || !desktop.decode(asset->data, asset->size, picture) || picture.width <= 0 || picture.height <= 0) continue;
        if (picture.rgba.size() < static_cast<std::size_t>(picture.width) * static_cast<std::size_t>(picture.height) * 4) continue;
        slot.texture = textureOf(renderer, picture.rgba.data(), picture.width, picture.height);
        if (!slot.texture) continue;
        slot.w = static_cast<float>(picture.width);
        slot.h = static_cast<float>(picture.height);
    }
}

// Une image de la vue, sans couleur : ce que montre un élément grisé (filter: grayscale(1)). Elle est décodée une seconde
// fois, la première fois qu'il en faut une — peu de vues grisent une image, et aucune ne paie pour les autres.
SDL_Texture* greyImage(State& st, const std::string& src)
{
    const auto found = st.images.find(src);
    if (found == st.images.end() || !found->second.texture) return nullptr;
    Texture& slot = found->second;
    if (slot.greyTried || !st.desktop || !st.renderer) return slot.grey;
    slot.greyTried = true;
    const Asset* asset = assetNamed(*st.desktop, src);
    Decoded picture;
    if (!asset || !st.desktop->decode || !st.desktop->decode(asset->data, asset->size, picture) || picture.width <= 0 || picture.height <= 0) return nullptr;
    const std::size_t count = static_cast<std::size_t>(picture.width) * static_cast<std::size_t>(picture.height);
    if (picture.rgba.size() < count * 4) return nullptr;
    fade(picture.rgba.data(), count);
    slot.grey = textureOf(st.renderer, picture.rgba.data(), picture.width, picture.height);
    return slot.grey;
}

// Une image d'un fichier .ico qui n'est pas un PNG : un bitmap sans en-tête de fichier, ses lignes de bas en haut, suivi de
// son masque (un bit par pixel : 1, transparent). De 32 ou de 24 bits par pixel ; ou de 8, 4 ou 1 bit, chaque pixel étant
// alors le rang d'une couleur de la palette qui suit l'en-tête (bleu, vert, rouge, un octet libre).
bool iconBitmap(const unsigned char* d, std::size_t size, Decoded& out)
{
    const auto u16 = [&](std::size_t at) { return static_cast<std::uint32_t>(d[at]) | static_cast<std::uint32_t>(d[at + 1]) << 8; };
    const auto u32 = [&](std::size_t at) { return u16(at) | u16(at + 2) << 16; };
    if (size < 40) return false;
    const std::size_t header = u32(0);
    const std::size_t width = u32(4);
    const std::size_t height = u32(8) / 2;   // l'image, puis son masque
    const std::size_t bits = u16(14);
    const bool indexed = bits == 8 || bits == 4 || bits == 1;
    if (header < 40 || header > size || u32(16) != 0 || width == 0 || height == 0 || width > 1024 || height > 1024 || (bits != 32 && bits != 24 && !indexed)) return false;
    const std::size_t most = std::size_t{1} << (indexed ? bits : 0);
    const std::size_t colors = !indexed ? 0 : u32(32) != 0 && u32(32) < most ? u32(32) : most;   // 0 : toutes celles que les bits permettent
    const std::size_t pixels = header + colors * 4;
    const std::size_t stride = ((width * bits + 31) / 32) * 4;
    const std::size_t maskStride = ((width + 31) / 32) * 4;
    if (pixels > size || stride * height > size - pixels) return false;
    const std::size_t mask = pixels + stride * height;
    const bool masked = maskStride * height <= size - mask;
    out.width = static_cast<int>(width);
    out.height = static_cast<int>(height);
    out.rgba.assign(width * height * 4, 0);
    bool translucent = false;
    for (std::size_t y = 0; y < height; ++y) {
        const unsigned char* row = d + pixels + stride * (height - 1 - y);
        for (std::size_t x = 0; x < width; ++x) {
            std::uint8_t* q = &out.rgba[(y * width + x) * 4];
            const unsigned char* p = row + x * (bits / 8);
            if (indexed) {
                const std::size_t index = bits == 8 ? row[x] : bits == 4 ? (row[x / 2] >> (x % 2 ? 0 : 4)) & 15u : (row[x / 8] >> (7 - x % 8)) & 1u;
                if (index >= colors) continue;   // une couleur que la palette n'a pas : le pixel reste noir
                p = d + header + index * 4;
            }
            q[0] = p[2];
            q[1] = p[1];
            q[2] = p[0];
            q[3] = bits == 32 ? p[3] : std::uint8_t{255};
            translucent = translucent || (bits == 32 && p[3] != 0);
        }
    }
    if (translucent) return true;
    // Sans canal alpha qui serve (une palette, 24 bits, ou 32 bits tout à zéro) : le masque dit ce qui est transparent.
    for (std::size_t y = 0; y < height; ++y) {
        for (std::size_t x = 0; x < width; ++x) {
            const bool clear = masked && ((d[mask + maskStride * (height - 1 - y) + x / 8] >> (7 - x % 8)) & 1) != 0;
            out.rgba[(y * width + x) * 4 + 3] = clear ? std::uint8_t{0} : std::uint8_t{255};
        }
    }
    return true;
}

// L'icône de la fenêtre : la plus grande image du fichier .ico de la vue, parmi celles qui se lisent.
bool iconPicture(const Desktop& desktop, const std::string& name, Decoded& out)
{
    const Asset* asset = name.empty() ? nullptr : assetNamed(desktop, name);
    const unsigned char* d = asset ? asset->data : nullptr;
    std::size_t size = asset ? asset->size : 0;
    std::string other;
    if (const char* file = std::getenv("FILAIRE_BUREAU_ICONE"); file && *file) {
        // Pour les essais : un autre fichier d'icône que celui de la vue, sans recompiler.
        if (std::FILE* f = std::fopen(file, "rb")) {
            char buf[4096];
            std::size_t n = 0;
            while ((n = std::fread(buf, 1, sizeof buf, f)) > 0) other.append(buf, n);
            std::fclose(f);
            d = reinterpret_cast<const unsigned char*>(other.data());
            size = other.size();
        }
    }
    if (!d || size < 6) return false;
    const auto u16 = [&](std::size_t at) { return static_cast<std::uint32_t>(d[at]) | static_cast<std::uint32_t>(d[at + 1]) << 8; };
    const auto u32 = [&](std::size_t at) { return u16(at) | u16(at + 2) << 16; };
    // Une image sous un nom d'icône : un navigateur la prend aussi.
    if (u16(0) != 0 || u16(2) != 1) return desktop.decode && desktop.decode(d, size, out) && out.width > 0 && out.height > 0;
    struct Entry {
        std::uint32_t side;
        std::uint32_t bits;
        std::uint32_t bytes;
        std::uint32_t offset;
    };
    std::vector<Entry> entries;
    const std::size_t count = u16(4);
    for (std::size_t k = 0; k < count && 6 + (k + 1) * 16 <= size; ++k) {
        const std::size_t e = 6 + k * 16;
        const Entry entry{d[e] ? static_cast<std::uint32_t>(d[e]) : 256u, u16(e + 6), u32(e + 8), u32(e + 12)};
        if (entry.offset < size && entry.bytes <= size - entry.offset && entry.bytes >= 8) entries.push_back(entry);
    }
    std::stable_sort(entries.begin(), entries.end(), [](const Entry& a, const Entry& b) { return a.side != b.side ? a.side > b.side : a.bits > b.bits; });
    static const unsigned char kPng[] = {0x89, 'P', 'N', 'G'};
    for (const Entry& entry : entries) {
        const unsigned char* image = d + entry.offset;
        const bool read = std::memcmp(image, kPng, 4) == 0 ? desktop.decode && desktop.decode(image, entry.bytes, out) : iconBitmap(image, entry.bytes, out);
        if (read && out.width > 0 && out.height > 0 && out.rgba.size() >= static_cast<std::size_t>(out.width) * static_cast<std::size_t>(out.height) * 4) return true;
    }
    return false;
}

void setIcon(SDL_Window* window, State& st, Decoded& picture)
{
    SDL_Surface* surface = SDL_CreateSurfaceFrom(picture.width, picture.height, SDL_PIXELFORMAT_RGBA32, picture.rgba.data(), picture.width * 4);
    if (!surface) return;
    if (SDL_SetWindowIcon(window, surface)) {
        st.iconW = picture.width;
        st.iconH = picture.height;
    }
    SDL_DestroySurface(surface);
}

// ----------------------------------------------------------------------------------------------------------------------
// L'échelle de l'écran (125 %, 150 %…)
// ----------------------------------------------------------------------------------------------------------------------
//
// La fenêtre s'ouvre à la taille de la vue, dans l'échelle de l'écran. Passée sur un écran d'une autre échelle, ou quand on
// règle celle de l'écran, elle garde sa taille apparente, comme un autre programme : ses pixels suivent l'échelle. Une vue
// « à l'échelle » suit alors sa fenêtre ; une vue à sa taille, les boîtes de dialogue et la ligne d'état suivent l'échelle.

struct Site {
    SDL_Window* window = nullptr;
    float scale = 1;            // les pixels de la fenêtre (ceux où l'on dessine) pour un pixel de la vue à sa taille
    bool forced = false;        // un essai la donne : celle que dit le système ne compte pas
    int w = 0;                  // la taille qu'elle a quand elle n'est ni agrandie, ni en plein écran, ni réduite, …
    int h = 0;
    float made = 1;             // … l'échelle pour laquelle elle l'a, …
    Uint64 back = 0;            // … et depuis quand elle l'a retrouvée ; 0 : elle ne l'a pas en ce moment
#if defined(_WIN32)
    HWND hwnd = nullptr;
    WNDPROC sdl = nullptr;      // la procédure que SDL a donnée à la fenêtre
    bool sizing = false;
#endif
};

// Agrandie ou en plein écran, une fenêtre a la taille de son écran ; réduite, elle n'en a pas.
bool ownSize(SDL_Window* window)
{
    return (SDL_GetWindowFlags(window) & (SDL_WINDOW_MAXIMIZED | SDL_WINDOW_FULLSCREEN | SDL_WINDOW_MINIMIZED)) == 0;
}

void resizeBy(SDL_Window* window, float ratio)
{
    int w = 0;
    int h = 0;
    if (!ownSize(window) || !SDL_GetWindowSize(window, &w, &h)) return;
    SDL_SetWindowSize(window, static_cast<int>(std::lround(static_cast<float>(w) * ratio)), static_cast<int>(std::lround(static_cast<float>(h) * ratio)));
}

// Ce que SDL dit de l'échelle. Là où la fenêtre se mesure en points, et non en pixels, c'est la densité qui la porte.
float systemScale(SDL_Window* window)
{
    const float density = SDL_GetWindowPixelDensity(window);
    const float scale = SDL_GetWindowDisplayScale(window);
    return scale > 0 && density > 0 ? scale / density : 1.0f;
}

#if defined(_WIN32)
HWND nativeWindow(SDL_Window* window)
{
    return static_cast<HWND>(SDL_GetPointerProperty(SDL_GetWindowProperties(window), SDL_PROP_WINDOW_WIN32_HWND_POINTER, nullptr));
}

// Les deux messages par lesquels Windows change l'échelle d'une fenêtre ; tous les en-têtes ne les nomment pas.
constexpr UINT kSizeAtScale = 0x02E4;    // WM_GETDPISCALEDSIZE (Windows 10) : quelle taille aura-t-elle à cette échelle ?
constexpr UINT kScaleChanged = 0x02E0;   // WM_DPICHANGED (Windows 8.1) : l'échelle a changé, voici sa place
constexpr float kPlainDpi = 96.0f;       // les points par pouce d'un écran à 100 %

// Le cadre de la fenêtre à cette échelle, que Windows 10 sait donner : ce qui s'ajoute à ce qu'on y dessine. Faux sinon.
bool frameAt(HWND hwnd, UINT dpi, SIZE& frame)
{
    using Adjust = BOOL(WINAPI*)(LPRECT, DWORD, BOOL, DWORD, UINT);
    static const Adjust adjust = [] {
        const HMODULE user = GetModuleHandleW(L"user32.dll");
        return user ? reinterpret_cast<Adjust>(reinterpret_cast<void (*)()>(GetProcAddress(user, "AdjustWindowRectExForDpi"))) : nullptr;
    }();
    RECT r{0, 0, 0, 0};
    if (!adjust || !adjust(&r, static_cast<DWORD>(GetWindowLongW(hwnd, GWL_STYLE)), FALSE, static_cast<DWORD>(GetWindowLongW(hwnd, GWL_EXSTYLE)), dpi)) return false;
    frame = {r.right - r.left, r.bottom - r.top};
    return true;
}

// Celles du programme : la procédure d'une fenêtre de Windows n'a pas d'autre accès à ce qui la concerne.
std::vector<Site*>& sites()
{
    static std::vector<Site*> all;
    return all;
}

// La procédure d'une fenêtre, avant celle de SDL. Windows demande sa taille à l'échelle de l'écran où elle arrive, puis lui
// donne sa place, le pointeur au même endroit de sa barre de titre. SDL répond pour garder le même nombre de pixels : ce qui
// tient sur un écran à 150 % paraîtrait moitié plus grand sur un autre à 100 %. On répond donc avant elle : ce qu'on dessine
// suit l'échelle, et le cadre est celui de l'autre écran. Agrandie ou en plein écran, c'est à SDL de répondre.
LRESULT CALLBACK siteProc(HWND hwnd, UINT message, WPARAM wParam, LPARAM lParam)
{
    const auto found = std::find_if(sites().begin(), sites().end(), [&](const Site* one) { return one->hwnd == hwnd; });
    if (found == sites().end()) return DefWindowProcW(hwnd, message, wParam, lParam);
    Site& at = **found;
    if (message == kSizeAtScale && lParam != 0 && at.window && ownSize(at.window)) {
        const UINT to = LOWORD(wParam);
        SIZE& size = *reinterpret_cast<SIZE*>(lParam);
        SIZE here{};
        SIZE there{};
        if (to > 0 && frameAt(hwnd, static_cast<UINT>(std::lround(at.scale * kPlainDpi)), here) && frameAt(hwnd, to, there)) {
            const float ratio = static_cast<float>(to) / kPlainDpi / at.scale;
            size.cx = static_cast<LONG>(std::lround(static_cast<float>(size.cx - here.cx) * ratio)) + there.cx;
            size.cy = static_cast<LONG>(std::lround(static_cast<float>(size.cy - here.cy) * ratio)) + there.cy;
            return TRUE;
        }
    }
    if (message == kScaleChanged && at.window && HIWORD(wParam) > 0) {
        const float scale = static_cast<float>(HIWORD(wParam)) / kPlainDpi;
        const float ratio = scale / at.scale;
        if (ownSize(at.window)) at.made = scale;
        at.scale = scale;   // d'abord : SDL change la taille de la fenêtre, et la fait redessiner, avant de rendre la main
        const LRESULT said = CallWindowProcW(at.sdl, hwnd, message, wParam, lParam);
        // SDL donne à une fenêtre qu'on peut étirer la taille que Windows propose ; à une fenêtre de taille fixe, la sienne.
        if (!at.sizing && !(SDL_GetWindowFlags(at.window) & SDL_WINDOW_RESIZABLE)) {
            at.sizing = true;
            resizeBy(at.window, ratio);
            at.sizing = false;
        }
        return said;
    }
    return CallWindowProcW(at.sdl, hwnd, message, wParam, lParam);
}
#else
void rescale(Site& at, float scale)
{
    if (!(scale > 0) || scale == at.scale) return;
    const float ratio = scale / at.scale;
    if (ownSize(at.window)) at.made = scale;
    at.scale = scale;
    resizeBy(at.window, ratio);
}
#endif

// La fenêtre vient de naître : sa taille, son échelle, et, sous Windows, ce qui la fait suivre.
void startSite(Site& at, SDL_Window* window, int w, int h, float scale, bool forced)
{
    at.window = window;
    at.w = w;
    at.h = h;
    at.scale = at.made = scale;
    at.forced = forced;
#if defined(_WIN32)
    at.hwnd = nativeWindow(window);
    if (at.hwnd) at.sdl = reinterpret_cast<WNDPROC>(GetWindowLongPtrW(at.hwnd, GWLP_WNDPROC));
    if (at.sdl) {
        sites().push_back(&at);
        SetWindowLongPtrW(at.hwnd, GWLP_WNDPROC, reinterpret_cast<LONG_PTR>(&siteProc));
    }
#endif
}

void endSite(Site& at)
{
#if defined(_WIN32)
    if (at.hwnd && at.sdl && GetWindowLongPtrW(at.hwnd, GWLP_WNDPROC) == reinterpret_cast<LONG_PTR>(&siteProc)) SetWindowLongPtrW(at.hwnd, GWLP_WNDPROC, reinterpret_cast<LONG_PTR>(at.sdl));
    sites().erase(std::remove(sites().begin(), sites().end(), &at), sites().end());
#endif
    at.window = nullptr;
}

// À chaque tour, une fois les événements passés. Ailleurs que sous Windows, l'échelle se lit ici : entre deux événements, elle
// et la densité peuvent ne pas aller ensemble. Partout, une fenêtre agrandie, en plein écran ou réduite quand l'échelle a changé
// peut reprendre ensuite la taille qu'elle avait pour l'autre : elle suit alors l'échelle à son tour. Le système la lui rend
// parfois en deux fois ; passé une demi-seconde, la taille qu'elle a est celle qu'il a choisie, ou celle qu'on lui a donnée.
void followScale(Site& at)
{
#if !defined(_WIN32)
    if (!at.forced) rescale(at, systemScale(at.window));
#endif
    int w = 0;
    int h = 0;
    if (!ownSize(at.window) || !SDL_GetWindowSize(at.window, &w, &h)) {
        at.back = 0;
        return;
    }
    const Uint64 now = SDL_GetTicks() + 1;
    if (at.back == 0) at.back = now;
    if (at.made != at.scale) {
        if (w == at.w && h == at.h) resizeBy(at.window, at.scale / at.made);
        if (now >= at.back + 500) at.made = at.scale;
        return;
    }
    at.w = w;
    at.h = h;
}

// Pour les essais : la fenêtre passe sur un écran de cette échelle. Sous Windows, par les messages que Windows lui enverrait.
void playScale(Site& at, float scale)
{
#if defined(_WIN32)
    if (const HWND hwnd = nativeWindow(at.window)) {
        const UINT dpi = static_cast<UINT>(std::lround(scale * kPlainDpi));
        RECT r{0, 0, 0, 0};
        GetWindowRect(hwnd, &r);
        SIZE size{r.right - r.left, r.bottom - r.top};
        if (!SendMessageW(hwnd, kSizeAtScale, dpi, reinterpret_cast<LPARAM>(&size))) {
            size.cx = MulDiv(size.cx, static_cast<int>(dpi), static_cast<int>(std::lround(at.scale * kPlainDpi)));
            size.cy = MulDiv(size.cy, static_cast<int>(dpi), static_cast<int>(std::lround(at.scale * kPlainDpi)));
        }
        r.right = r.left + size.cx;
        r.bottom = r.top + size.cy;
        SendMessageW(hwnd, kScaleChanged, MAKEWPARAM(dpi, dpi), reinterpret_cast<LPARAM>(&r));
    }
#else
    at.forced = true;
    rescale(at, scale);
#endif
}

// ----------------------------------------------------------------------------------------------------------------------
// Ce que la vue règle de sa fenêtre et que SDL ne règle pas : sous Windows seulement
// ----------------------------------------------------------------------------------------------------------------------

#if defined(_WIN32)
// Celles que l'utilisateur ne déplace pas.
std::set<HWND>& pinned()
{
    static std::set<HWND> all;
    return all;
}

// SDL montre ici chaque message de la file avant de le traiter : ceux qui commencent un déplacement d'une de ces fenêtres — un
// appui sur sa barre de titre, « Déplacer » dans son menu — n'en sortent pas.
bool SDLCALL keepStill(void*, MSG* message)
{
    if (!pinned().count(message->hwnd)) return true;
    if (message->message == WM_NCLBUTTONDOWN && message->wParam == HTCAPTION) return false;
    if (message->message == WM_SYSCOMMAND && (message->wParam & 0xFFF0) == SC_MOVE) return false;
    return true;
}
#endif

// La croix de la fenêtre, grisée ou non. Ailleurs que sous Windows elle garde son aspect, et ne fait rien quand il le faut.
void greyClose(SDL_Window* window, bool grey)
{
#if defined(_WIN32)
    if (const HWND hwnd = nativeWindow(window)) EnableMenuItem(GetSystemMenu(hwnd, FALSE), SC_CLOSE, static_cast<UINT>(MF_BYCOMMAND | (grey ? MF_GRAYED : MF_ENABLED)));
#else
    (void)window;
    (void)grey;
#endif
}

// La fenêtre ne se déplace plus : ni par sa barre de titre, ni par son menu. Ailleurs que sous Windows, elle se déplace.
void pinWindow(SDL_Window* window)
{
#if defined(_WIN32)
    const HWND hwnd = nativeWindow(window);
    if (!hwnd) return;
    DeleteMenu(GetSystemMenu(hwnd, FALSE), SC_MOVE, MF_BYCOMMAND);
    pinned().insert(hwnd);
    SDL_SetWindowsMessageHook(&keepStill, nullptr);
#else
    (void)window;
#endif
}

// La fenêtre passe devant les autres, rouverte si elle était réduite, et prend le clavier. Windows ne le prend pas à la fenêtre où
// l'on travaille, et fait alors clignoter le bouton de celle-ci dans la barre des tâches ; mais il laisse un programme ranger ses
// fenêtres : un instant au-dessus de toutes, puis de nouveau une fenêtre ordinaire, la première (raiseWindow, ihm_transport.cpp).
// top : la vue la garde au-dessus des autres.
void raiseWindow(SDL_Window* window, bool top)
{
    if (SDL_GetWindowFlags(window) & SDL_WINDOW_MINIMIZED) SDL_RestoreWindow(window);
#if defined(_WIN32)
    if (const HWND hwnd = nativeWindow(window); hwnd && !top) {
        SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
        SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    }
#else
    (void)top;
#endif
    SDL_RaiseWindow(window);
}

// Ce qu'on ne sait dire à personne : sur la sortie d'erreur, et, pour un programme lancé d'un double-clic sous Windows —
// il n'en a pas —, dans une boîte (comme fl::ihm::alert, ihm_transport.cpp).
void alert(const std::string& title, const std::string& message)
{
    std::fflush(stdout);
    std::fprintf(stderr, "%s : %s\n", title.c_str(), message.c_str());
    std::fflush(stderr);
#if defined(_WIN32)
    const HANDLE errors = GetStdHandle(STD_ERROR_HANDLE);
    if (GetConsoleWindow() == nullptr && (errors == nullptr || errors == INVALID_HANDLE_VALUE)) SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, title.c_str(), message.c_str(), nullptr);
#endif
}

// ----------------------------------------------------------------------------------------------------------------------
// Les vraies fenêtres : la principale, et celles qui ne dépendent d'aucune
// ----------------------------------------------------------------------------------------------------------------------

// Une fenêtre du système : ce qu'elle montre, et de quoi le dessiner. Dear ImGui tient la souris, le clavier et les lettres d'une
// seule : chacune a le sien.
struct Window {
    State st;
    SDL_Window* window = nullptr;   // nulle tant qu'elle ne s'est pas ouverte
    ImGuiContext* ui = nullptr;
    FontBook fonts;
    Ctx g;
    Site site;
    std::string title;
    bool shown = false;             // sa première image est dessinée : on la voit
    int from = kMain;               // celle qui avait le clavier quand elle s'est ouverte : elle le reprend
    Window(Common& all, int shows) : st(all, shows) { all.windows.push_back(&st); }
};
using Windows = std::vector<std::unique_ptr<Window>>;

// Ce qui suit s'adresse à cette fenêtre.
void use(Window& w)
{
    ImGui::SetCurrentContext(w.ui);
    fontBook = &w.fonts;
}

// Celle de ce rang, ou de cet ID ; nulle, elle n'est pas une vraie fenêtre.
Window* windowAt(const Windows& windows, int mine)
{
    const auto found = std::find_if(windows.begin(), windows.end(), [&](const auto& w) { return w->st.mine == mine; });
    return found == windows.end() ? nullptr : found->get();
}
Window* windowAt(const Windows& windows, const std::string& id)
{
    const int rank = popupNamed(windows.front()->st.vue, id);
    return rank < 0 ? nullptr : windowAt(windows, rank);
}

// ----------------------------------------------------------------------------------------------------------------------
// Le pilote des essais : FILAIRE_BUREAU_SCRIPT joue des gestes sans souris ni clavier, et écrit ce que la fenêtre montre
// ----------------------------------------------------------------------------------------------------------------------
//
// Une étape par ligne d'un fichier en UTF-8 (« @fichier » ; une ligne qui commence par « # » est un commentaire), ou des
// étapes séparées par « ; » dans la variable :
//   attendre:<ms>            laisse passer ce temps — la fenêtre ne dessine alors que ce qui change
//   retenir:<ms>             la fenêtre ne fait plus rien de ce temps, comme celle qu'on tient par sa barre de titre
//   voir:<quoi>=<texte>      attend que <quoi> soit ce texte (« ~ » au lieu de « = » : le contienne), dix secondes au plus
//   clic:<cible>   double:<cible>   appuyer:<cible>   survol:<cible>   lacher ; du doigt, toucher:<cible>   poser:<cible> ;
//                            « Maj+ » devant la cible d'un clic : la touche Majuscule tenue
//   glisser:<x>,<y>          déplace le pointeur, ou le doigt posé, de tant de pixels
//   molette:<crans>          la molette, là où est le pointeur ; un nombre positif mène vers le bas
//   taper:<texte>            des caractères, comme le clavier les donne
//   touche:<nom>             Entrée, Échap, Tab, Espace, Haut, Bas, Gauche, Droite, Début, Fin, PagePréc, PageSuiv, Inser,
//                            Suppr, Retour, F2, une lettre, un chiffre ; « Maj+ », « Ctrl+ », « Alt+ » devant
//   taille:<l>x<h>           la fenêtre prend cette taille
//   ecran:<échelle>          la fenêtre passe sur un écran de cette échelle (« 1.5 » : 150 %)
//   agrandir   rendre        la fenêtre agrandie, puis rendue à sa taille
//   exposer                  le système demande de la redessiner, comme il le fait pendant qu'on tire son bord
//   systeme:<geste>          sous Windows, un message du système : « deplacer » (son menu), « titre » (sa barre de titre)
//   capture:<fichier.bmp>    l'image de la fenêtre
//   etat:<fichier.json>      ce que la fenêtre montre : ses éléments, ses zones, le clavier, la boîte de dialogue
//   fermer                   comme la croix de la fenêtre
// <cible> : la clé d'une zone (« e3 », « e3/plus », « nav1/accueil », « boite/0 », « etat »), ou « #fenetre », toute la
// fenêtre — pour pointer là où rien ne se règle —, puis, si l'on veut, « @fx,fy » : où y pointer, en parts de sa largeur
// et de sa hauteur (son milieu d'office). D'une fenêtre de plus : « Journal », son contenu ; « Journal/#titre », sa barre ;
// « /#croix », « /#droite », « /#bas », « /#coin ».
// <quoi> : la clé de ce qu'un élément montre, ou « #fin » (0, 1), « #ecran », « #boite » (son texte, à défaut son titre), « #avis » (les
// notifications, une par ligne, la dernière d'abord), « #etat » (la ligne d'état), « #clavier » (l'arrêt qui l'a), « #titre »,
// « #taille » (« 820x500 ») ; « #devant », la fenêtre qui l'est, et « #ouvertes », celles qu'on voit. D'une popup :
// « boite/note », la ligne sous ce qu'on y règle ; « boite/menu », « boite/curseur » ; « boite/reste », son compte à rebours.
// Une vraie fenêtre à part se dit devant : « taille:Journal>300x200 », « capture:Journal>image.bmp », « fermer:Journal »,
// « clic:Journal>#fenetre », « voir:Journal>#titre=… » ; sans rien, c'est la principale — d'une cible, d'une clé, celle qui l'a.
// Les gestes passent par l'entrée de Dear ImGui : ils éprouvent la vue, non le clavier ni la souris du système. Dès le
// premier, ceux du poste ne sont plus écoutés : le pointeur est celui du scénario.

struct Script {
    std::vector<std::pair<std::string, std::string>> steps;
    std::size_t at = 0;
    Clock::time_point due = Clock::now();
    Clock::time_point since = Clock::now();   // depuis quand l'étape attend ce qu'elle doit voir
    bool waiting = false;
    int phase = 0;
    std::string capture;                      // l'image à prendre une fois celle-ci dessinée,
    int shot = kMain;                         // … de cette fenêtre
    bool close = false;
    std::vector<int> closes;                  // celles dont il clique la croix
    int on = kMain;                           // la fenêtre où est son pointeur
    bool drives = false;                      // il a fait un geste : la souris et le clavier du poste ne sont plus écoutés
    bool pointed = false;
    ImVec2 pointer{0, 0};
    std::vector<std::string> missed;          // les étapes qui n'ont pas trouvé ce qu'elles attendaient
    std::function<void()> expose;
    bool active() const { return at < steps.size(); }
};

Script readScript()
{
    Script s;
    const char* text = std::getenv("FILAIRE_BUREAU_SCRIPT");
    if (!text || !*text) return s;
    std::string all = text;
    char separator = ';';
    if (all[0] == '@') {
        // Un fichier en UTF-8. Sous Windows, une variable d'environnement arrive dans la page de codes du poste : les
        // accents d'un scénario n'y survivent pas.
        std::string read;
        if (std::FILE* f = std::fopen(all.c_str() + 1, "rb")) {
            char buf[4096];
            std::size_t n = 0;
            while ((n = std::fread(buf, 1, sizeof buf, f)) > 0) read.append(buf, n);
            std::fclose(f);
        } else {
            std::fprintf(stderr, "filaire : le scénario %s ne se lit pas\n", all.c_str() + 1);
        }
        all = read;
        separator = '\n';
    }
    std::size_t at = 0;
    while (at <= all.size()) {
        const std::size_t end = (std::min)(all.find(separator, at), all.size());
        std::string step = all.substr(at, end - at);
        if (!step.empty() && step.back() == '\r') step.pop_back();
        const std::size_t colon = step.find(':');
        if (!step.empty() && step[0] != '#') s.steps.emplace_back(step.substr(0, colon), colon == std::string::npos ? std::string() : step.substr(colon + 1));
        at = end + 1;
    }
    return s;
}

// Ce que dit une étape d'une vraie fenêtre : « Journal>… » ; sans rien devant, celle-ci. Nulle : elle n'est pas ouverte.
Window* windowSaid(const Windows& windows, std::string& arg, Window* otherwise)
{
    const std::size_t cut = arg.find('>');
    if (cut == std::string::npos) return otherwise;
    Window* const said = windowAt(windows, arg.substr(0, cut));
    arg.erase(0, cut + 1);
    return said && said->shown ? said : nullptr;
}

// Ce qu'une étape « voir » regarde.
std::string seenOf(const Windows& windows, std::string what)
{
    const bool aimed = what.find('>') != std::string::npos;
    const int active = windows.front()->st.all.active;
    const Window* const said = windowSaid(windows, what, nullptr);
    if (aimed && !said) return std::string();
    const Window& w = said ? *said : *windows.front();
    const State& st = w.st;
    if (what == "#fin") return st.ended ? "1" : "0";
    if (what == "#ecran") return screenId(st, st.screen);
    if (what == "#boite") return !st.dialogShown ? std::string() : st.dialog.text.empty() ? st.dialog.title : st.dialog.text;
    if (what == "#avis") {
        std::string all;
        for (std::size_t n = st.all.cards.size(); n-- > 0;) {
            const Notice& of = st.all.cards[n].of;
            all += (all.empty() ? "" : "\n") + of.title + (of.title.empty() || of.text.empty() ? "" : " : ") + of.text;
        }
        return all;
    }
    if (what == "#etat") return st.status;
    if (what == "#clavier") {
        // Dans une boîte de dialogue : sa saisie, quand elle a le clavier ; sinon le bouton que la touche Entrée actionne.
        if (st.dialogShown) return st.all.dialogAt.empty() || (st.all.dialogAt == "saisie" && !st.dialogTyping) ? "boite" : "boite/" + st.all.dialogAt;
        const Window* const has = said ? said : windowAt(windows, active);
        return has ? has->st.focus : std::string();
    }
    if (what == "#devant") {
        const Window* const has = said ? said : windowAt(windows, active);
        return has && has->st.front >= 0 ? itemAt(st, has->st.front).id : std::string();
    }
    if (what == "#ouvertes") {
        std::string ids;
        for (const int k : st.all.opened)
            if (popupSeen(st.all, k)) ids += (ids.empty() ? "" : ",") + itemAt(st, k).id;
        return ids;
    }
    if (what == "#titre") return SDL_GetWindowTitle(w.window);
    if (what == "#taille") {
        int wide = 0;
        int tall = 0;
        SDL_GetWindowSize(w.window, &wide, &tall);
        return std::to_string(wide) + "x" + std::to_string(tall);
    }
    for (const auto& one : windows)
        if (const auto found = one->st.said.find(what); one->shown && found != one->st.said.end()) return found->second;
    return std::string();
}

std::string stateOf(const Windows& windows, const Window& w, const Script& script);

void writeState(const Windows& windows, const Script& script, const std::string& path)
{
    const std::string out = stateOf(windows, *windows.front(), script) + "\n";
    // D'abord sous un autre nom : qui guette le fichier ne le lit jamais à moitié écrit.
    const std::string partial = path + ".partiel";
    if (std::FILE* f = std::fopen(partial.c_str(), "wb")) {
        std::fwrite(out.data(), 1, out.size(), f);
        std::fclose(f);
        std::remove(path.c_str());
        std::rename(partial.c_str(), path.c_str());
    }
}

// Ce que montre une fenêtre, en JSON ; celui de la principale tient ceux des autres (« apart »).
std::string stateOf(const Windows& windows, const Window& of, const Script& script)
{
    const State& st = of.st;
    SDL_Window* const window = of.window;
    const auto number = [](double v) { return flrt::shortest_text(std::round(v * 100) / 100); };
    const auto rect = [&](const ImVec4& r) { return "[" + number(r.x) + "," + number(r.y) + "," + number(r.z) + "," + number(r.w) + "]"; };
    const auto flag = [](bool b) { return std::string(b ? "true" : "false"); };
    const auto quoted = [](const std::string& s) { return flrt::json_quoted(s); };
    std::string out = "{\"ended\":" + flag(st.ended) + ",\"code\":" + std::to_string(st.code) + ",\"error\":" + quoted(st.error);
    out += ",\"frames\":" + std::to_string(st.drawn);
    out += ",\"title\":" + quoted(SDL_GetWindowTitle(window));
    out += ",\"screen\":" + quoted(screenId(st, st.screen));
    out += ",\"focus\":" + quoted(st.focus) + ",\"focusVisible\":" + flag(st.focusVisible && !st.focus.empty());
    out += ",\"status\":" + quoted(st.status) + ",\"statusError\":" + flag(st.statusError && !st.status.empty());
    out += ",\"dialog\":";
    if (st.dialogShown && st.all.dialogHost == st.mine) {
        const Common& all = st.all;
        const bool button = !all.dialogAt.empty() && all.dialogAt[0] >= '0' && all.dialogAt[0] <= '9';
        std::string on;
        for (const bool ticked : all.dialogOn) on += ticked ? '1' : '0';
        out += "{\"kind\":" + quoted(st.dialog.kind) + ",\"title\":" + quoted(st.dialog.title) + ",\"text\":" + quoted(st.dialog.text) + ",\"buttons\":[";
        const std::vector<std::string> buttons = buttonsOf(st.dialog);
        for (std::size_t k = 0; k < buttons.size(); ++k) out += (k ? "," : "") + quoted(buttons[k]);
        out += "],\"value\":" + quoted(std::string(st.dialogText.c_str())) + ",\"refusal\":" + quoted(st.dialogRefusal) + ",\"button\":" + (button ? all.dialogAt : std::string("-1")) + ",\"typing\":" + flag(st.dialogTyping);
        out += ",\"nature\":" + quoted(st.dialog.nature) + ",\"at\":" + quoted(all.dialogAt) + ",\"on\":" + quoted(on) + ",\"pick\":" + std::to_string(all.dialogPick) + ",\"unrolled\":" + flag(all.dialogUnrolled) +
               ",\"box\":" + rect(all.dialogBox) + "}";
    } else {
        out += "null";
    }
    // Les notifications qu'elle montre, de la plus ancienne à la dernière.
    out += ",\"notices\":[";
    std::string notices;
    for (const Card& card : st.all.cards)
        if (card.host == st.mine)
            notices += (notices.empty() ? "" : ",") + ("{\"id\":" + std::to_string(card.id)) + ",\"nature\":" + quoted(card.of.nature) + ",\"title\":" + quoted(card.of.title) + ",\"text\":" +
                       quoted(card.of.text) + ",\"corner\":" + quoted(card.of.corner) + "}";
    out += notices + "]";
    int w = 0;
    int h = 0;
    int x = 0;
    int y = 0;
    int pw = 0;
    int ph = 0;
    SDL_GetWindowSize(window, &w, &h);
    SDL_GetWindowPosition(window, &x, &y);
    SDL_GetWindowSizeInPixels(window, &pw, &ph);
    const SDL_WindowFlags flags = SDL_GetWindowFlags(window);
    out += ",\"window\":{\"w\":" + std::to_string(w) + ",\"h\":" + std::to_string(h) + ",\"x\":" + std::to_string(x) + ",\"y\":" + std::to_string(y) + ",\"pixels\":[" + std::to_string(pw) + "," +
           std::to_string(ph) + "],\"resizable\":" + flag((flags & SDL_WINDOW_RESIZABLE) != 0) + ",\"top\":" + flag((flags & SDL_WINDOW_ALWAYS_ON_TOP) != 0) +
           ",\"fullscreen\":" + flag((flags & SDL_WINDOW_FULLSCREEN) != 0) + ",\"maximized\":" + flag((flags & SDL_WINDOW_MAXIMIZED) != 0) + ",\"icon\":[" + std::to_string(st.iconW) + "," +
           std::to_string(st.iconH) + "]";
#if defined(_WIN32)
    if (const HWND hwnd = nativeWindow(window)) {
        // Ce que Windows en sait : son style, son menu.
        const HMENU menu = GetSystemMenu(hwnd, FALSE);
        const UINT close = GetMenuState(menu, SC_CLOSE, MF_BYCOMMAND);
        const UINT move = GetMenuState(menu, SC_MOVE, MF_BYCOMMAND);
        out += ",\"win32\":{\"style\":" + std::to_string(static_cast<unsigned long>(GetWindowLongW(hwnd, GWL_STYLE))) + ",\"exstyle\":" +
               std::to_string(static_cast<unsigned long>(GetWindowLongW(hwnd, GWL_EXSTYLE))) + ",\"closeGreyed\":" + flag(close != static_cast<UINT>(-1) && (close & MF_GRAYED) != 0) +
               ",\"moveInMenu\":" + flag(move != static_cast<UINT>(-1)) + "}";
    }
#endif
    // L'échelle de la vue, celle de l'écran.
    out += "},\"scale\":" + number(st.zoneK) + ",\"screenScale\":" + number(of.site.scale) + ",\"origin\":[" + number(st.zoneOrigin.x) + "," + number(st.zoneOrigin.y) + "],\"bars\":[" + flag(st.barX) + "," + flag(st.barY) + "]";
    // Le menu déroulé d'une barre de menus : son titre, et la boîte de sa liste.
    out += ",\"menu\":";
    if (st.menuBar >= 0) {
        const Item& bar = st.vue.items[static_cast<std::size_t>(st.menuBar)];
        out += "{\"title\":" + quoted(bar.id + "/" + bar.menus[st.menuAt].id) + ",\"list\":" + rect(st.menuList) + "}";
    } else out += "null";
    // Les fenêtres de plus : ouvertes ou non, leur place, la taille de leur contenu, celle qui est devant, la modale.
    const auto named = [&](int k) { return quoted(k >= 0 ? itemAt(st, k).id : std::string()); };
    bool first = true;
    out += ",\"windows\":{";
    for (const int k : st.vue.popups) {
        const Pane& pane = paneAt(st, k);
        const Item& it = itemAt(st, k);
        out += (first ? "" : ",") + quoted(it.id) + ":{\"open\":" + flag(pane.open) + ",\"seen\":" + flag(popupSeen(st.all, k)) + ",\"x\":" + number(pane.x) + ",\"y\":" + number(pane.y) +
               ",\"w\":" + number(pane.w > 0 ? pane.w : it.w) + ",\"h\":" + number(pane.h > 0 ? pane.h : it.h) + ",\"title\":" + quoted(popupTitle(it)) + "}";
        first = false;
    }
    out += "},\"front\":" + named(st.front) + ",\"modal\":" + named(modalNow(st.all)) + ",\"active\":" + named(st.all.active) + ",\"still\":" + flag(st.still);
    // Les vraies fenêtres à part, celles qu'on voit.
    first = true;
    out += ",\"apart\":{";
    for (std::size_t n = 1; st.mine < 0 && n < windows.size(); ++n) {
        if (!windows[n]->shown) continue;
        out += (first ? "" : ",") + named(windows[n]->st.mine) + ":" + stateOf(windows, *windows[n], script);
        first = false;
    }
    out += "}";
    first = true;
    out += ",\"items\":{";
    for (const auto& entry : st.rects) {
        // Sa place, et la forme sous laquelle il est dessiné : la sienne, celle qui la remplace, ou celle d'office de sa
        // variable ; pour un décor, sa sorte. Puis ce qui le contient, et le rang de son onglet ; d'un conteneur, l'intérieur.
        std::string form;
        std::string in;
        for (const Item& it : st.vue.items) {
            if (it.id != entry.first) continue;
            form = it.decor ? it.kind : it.style;
            if (it.in >= 0) in = ",\"in\":" + quoted(st.vue.items[static_cast<std::size_t>(it.in)].id) + ",\"page\":" + std::to_string(it.page);
        }
        if (const auto hold = st.holds.find(entry.first); hold != st.holds.end()) in += ",\"hold\":" + rect(hold->second);
        out += (first ? "" : ",") + quoted(entry.first) + ":{\"rect\":" + rect(entry.second) + ",\"form\":" + quoted(form) + in + "}";
        first = false;
    }
    out += "},\"said\":{";
    first = true;
    for (const auto& entry : st.said) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + quoted(entry.second);
        first = false;
    }
    // Ce que chaque élément gradué montre de son échelle : ses bornes, ses graduations, ses zones, son repère.
    out += "},\"scales\":{";
    first = true;
    for (const auto& entry : st.scales) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + entry.second;
        first = false;
    }
    // Les cases d'un afficheur 7 segments, d'une horloge qui écrit l'heure ainsi ; les aiguilles d'un cadran ; de combien une image
    // est réduite, et combien de fois sa texture a été refaite.
    out += "},\"shapes\":{";
    first = true;
    for (const auto& entry : st.shapes) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + entry.second;
        first = false;
    }
    // L'état et l'apparence réglés : grisé, invisible, les polices.
    out += "},\"looks\":{";
    first = true;
    for (const auto& entry : st.looks) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + entry.second;
        first = false;
    }
    // Le défilement d'un texte de plusieurs lignes, d'une liste.
    out += "},\"scrolled\":{";
    first = true;
    for (const auto& entry : st.scrolled) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + number(entry.second);
        first = false;
    }
    // Ce qu'un tableur et un arbre ont de choisi, d'ouvert, et leur défilement.
    out += "},\"tables\":{";
    first = true;
    for (const auto& entry : st.tables) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + tableState(entry.second);
        first = false;
    }
    out += "},\"trees\":{";
    first = true;
    for (const auto& entry : st.trees) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + treeState(entry.second);
        first = false;
    }
    out += "},\"files\":{";   // … un explorateur, son dossier et ses lignes
    first = true;
    for (const auto& entry : st.files) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + (entry.second.told.empty() ? std::string("{}") : entry.second.told);
        first = false;
    }
    out += "},\"dots\":" + quoted(st.dots) + ",\"faces\":" + (st.faces.empty() ? std::string("{}") : st.faces) + ",\"zones\":{";
    first = true;
    for (const auto& entry : st.zones) {
        out += (first ? "" : ",") + quoted(entry.first) + ":" + rect(entry.second);
        first = false;
    }
    // Ce que la fenêtre marque en rouge : une saisie qui ne se lit pas (« invalid »), un réglage que le programme refuse.
    out += "},\"invalid\":[";
    first = true;
    for (const auto& entry : st.parts) {
        if (!entry.second.invalid) continue;
        out += (first ? "" : ",") + quoted(entry.first);
        first = false;
    }
    out += "],\"refused\":{";
    first = true;
    for (const auto& entry : st.parts) {
        if (entry.second.refusal.empty()) continue;
        out += (first ? "" : ",") + quoted(entry.first) + ":" + quoted(entry.second.refusal);
        first = false;
    }
    // Ce que le diagramme a écrit à chaque élément (le nœud « Propriétés ») : réglage, valeur — null : retiré.
    out += "},\"written\":{";
    first = true;
    for (const Item& it : st.vue.items) {
        if (it.written.empty()) continue;
        out += (first ? "" : ",") + quoted(it.id) + ":{";
        for (std::size_t k = 0; k < it.written.size(); ++k) out += (k ? "," : "") + quoted(it.written[k].first) + ":" + dumped(it.written[k].second);
        out += "}";
        first = false;
    }
    out += "},\"stops\":[";
    for (std::size_t k = 0; k < st.order.size(); ++k) out += (k ? "," : "") + quoted(st.order[k].key);
    out += "],\"script\":[";
    for (std::size_t k = 0; k < script.missed.size(); ++k) out += (k ? "," : "") + quoted(script.missed[k]);
    return out + "]}";
}

// Où pointer dans une zone : sa clé, puis « @fx,fy ». Rend la fenêtre où elle est ; nulle tant qu'elle n'est pas dessinée.
Window* pointAt(const Windows& windows, std::string target, ImVec2& out)
{
    const bool aimed = target.find('>') != std::string::npos;
    Window* const said = windowSaid(windows, target, nullptr);
    if (aimed && !said) return nullptr;
    std::string key = target;
    float fx = 0.5f;
    float fy = 0.5f;
    if (const std::size_t at = target.rfind('@'); at != std::string::npos) {
        key = target.substr(0, at);
        const std::string where = target.substr(at + 1);
        const std::size_t comma = where.find(',');
        fx = static_cast<float>(std::atof(where.c_str()));
        if (comma != std::string::npos) fy = static_cast<float>(std::atof(where.c_str() + comma + 1));
    }
    const auto has = [&](const Window& w) { return w.shown && (key == "#fenetre" || w.st.zones.count(key)); };
    const auto found = std::find_if(windows.begin(), windows.end(), [&](const auto& w) { return said ? w.get() == said && has(*w) : has(*w); });
    if (found == windows.end()) return nullptr;
    Window& w = **found;
    const ImVec4 z = key == "#fenetre" ? ImVec4(0, 0, w.ui->IO.DisplaySize.x, w.ui->IO.DisplaySize.y) : w.st.zones.at(key);
    out = {std::floor(z.x + (z.z - z.x) * fx), std::floor(z.y + (z.w - z.y) * fy)};
    return &w;
}

// Une touche d'un scénario : pour Dear ImGui, et pour SDL.
struct ScriptKey {
    ImGuiKey key = ImGuiKey_None;
    SDL_Keycode code = SDLK_UNKNOWN;
};
ScriptKey keyNamed(const std::string& name)
{
    static const struct {
        const char* name;
        ImGuiKey key;
        SDL_Keycode code;
    } kKeys[] = {{"Entrée", ImGuiKey_Enter, SDLK_RETURN},     {"Entree", ImGuiKey_Enter, SDLK_RETURN},    {"Échap", ImGuiKey_Escape, SDLK_ESCAPE},   {"Echap", ImGuiKey_Escape, SDLK_ESCAPE},
                 {"Tab", ImGuiKey_Tab, SDLK_TAB},             {"Espace", ImGuiKey_Space, SDLK_SPACE},     {"Haut", ImGuiKey_UpArrow, SDLK_UP},       {"Bas", ImGuiKey_DownArrow, SDLK_DOWN},
                 {"Gauche", ImGuiKey_LeftArrow, SDLK_LEFT},   {"Droite", ImGuiKey_RightArrow, SDLK_RIGHT}, {"Début", ImGuiKey_Home, SDLK_HOME},      {"Debut", ImGuiKey_Home, SDLK_HOME},
                 {"Fin", ImGuiKey_End, SDLK_END},             {"PagePréc", ImGuiKey_PageUp, SDLK_PAGEUP}, {"PagePrec", ImGuiKey_PageUp, SDLK_PAGEUP}, {"PageSuiv", ImGuiKey_PageDown, SDLK_PAGEDOWN},
                 {"Suppr", ImGuiKey_Delete, SDLK_DELETE},     {"Retour", ImGuiKey_Backspace, SDLK_BACKSPACE}, {"Inser", ImGuiKey_Insert, SDLK_INSERT},  {"F2", ImGuiKey_F2, SDLK_F2}};
    for (const auto& entry : kKeys)
        if (name == entry.name) return {entry.key, entry.code};
    if (name.size() != 1) return {};
    if (name[0] >= 'A' && name[0] <= 'Z') return {static_cast<ImGuiKey>(ImGuiKey_A + (name[0] - 'A')), SDLK_A + static_cast<SDL_Keycode>(name[0] - 'A')};
    if (name[0] >= '0' && name[0] <= '9') return {static_cast<ImGuiKey>(ImGuiKey_0 + (name[0] - '0')), SDLK_0 + static_cast<SDL_Keycode>(name[0] - '0')};
    return {};
}

// Joue ce qui est dû du scénario, avant l'image. Rend vrai s'il a fait un geste : il faut des images pour le montrer.
bool playScript(Script& s, const Windows& windows)
{
    if (!s.active()) return false;
    const Clock::time_point now = Clock::now();
    if (now < s.due) return false;
    Common& all = windows.front()->st.all;
    const std::string verb = s.steps[s.at].first;
    std::string arg = s.steps[s.at].second;
    // La souris va à la fenêtre où est le pointeur, le clavier à celle qui l'a.
    const bool keys = verb == "taper" || verb == "touche";
    Window* const aimed = windowAt(windows, keys ? all.active : s.on);
    Window& w = aimed && aimed->shown ? *aimed : *windows.front();
    use(w);
    ImGuiIO& io = ImGui::GetIO();
    const auto pause = [&](int ms) { s.due = Clock::now() + std::chrono::milliseconds(ms); };
    const auto next = [&](int ms) {
        ++s.at;
        s.phase = 0;
        s.waiting = false;
        pause(ms);
    };
    // Ce qu'une étape attend n'arrive pas toujours : au bout de dix secondes elle est dite manquée, et la suivante est jouée.
    const auto patient = [&]() {
        if (!s.waiting) {
            s.waiting = true;
            s.since = now;
        }
        pause(20);
        return now - s.since < std::chrono::seconds(10);
    };
    const auto missed = [&](const std::string& why) {
        s.missed.push_back(verb + ":" + arg + " : " + why);
        std::fprintf(stderr, "filaire : scénario, « %s:%s » : %s\n", verb.c_str(), arg.c_str(), why.c_str());
        std::fflush(stderr);
        next(0);
    };
    const auto button = [&](bool down) {
        s.drives = true;
        if (down) all.active = w.st.mine;   // un appui met une fenêtre devant les autres du bureau, et lui donne le clavier
        io.AddMouseButtonEvent(0, down);
    };
    if (verb == "attendre") {
        next(std::atoi(arg.c_str()));
        return false;
    }
    if (verb == "retenir") {
        std::this_thread::sleep_for(std::chrono::milliseconds(std::atoi(arg.c_str())));
        next(0);
        return false;
    }
    if (verb == "voir") {
        const std::size_t sign = arg.find_first_of("=~");
        const std::string wanted = sign == std::string::npos ? std::string() : arg.substr(sign + 1);
        const std::string seen = seenOf(windows, arg.substr(0, sign));
        if (sign != std::string::npos && arg[sign] == '~' ? seen.find(wanted) != std::string::npos : seen == wanted) next(0);
        else if (!patient()) missed("vu : " + seen);
        return false;
    }
    if (verb == "glisser") {
        float dx = 0;
        float dy = 0;
        if (std::sscanf(arg.c_str(), "%f,%f", &dx, &dy) != 2) {
            missed("un déplacement s'écrit 40,-12");
            return false;
        }
        // En quatre pas, comme une main : ce qui suit le pointeur le voit passer.
        s.pointer = {s.pointer.x + dx / 4, s.pointer.y + dy / 4};
        io.AddMousePosEvent(s.pointer.x, s.pointer.y);
        if (++s.phase == 4) next(60);
        else pause(20);
        return true;
    }
    if (verb == "clic" || verb == "double" || verb == "appuyer" || verb == "survol" || verb == "toucher" || verb == "poser") {
        const bool shift = arg.rfind("Maj+", 0) == 0;
        const ImGuiMouseSource source = verb == "toucher" || verb == "poser" ? ImGuiMouseSource_TouchScreen : ImGuiMouseSource_Mouse;
        io.AddMouseSourceEvent(source);
        if (s.phase == 0) {
            ImVec2 p;
            Window* const to = pointAt(windows, shift ? arg.substr(4) : arg, p);
            if (!to) {
                if (!patient()) missed("la zone n'est pas dessinée");
                return false;
            }
            s.on = to->st.mine;
            ImGuiIO& there = to->ui->IO;
            there.AddMouseSourceEvent(source);
            if (shift) {
                there.AddKeyEvent(ImGuiMod_Shift, true);
                there.AddKeyEvent(ImGuiKey_LeftShift, true);
            }
            s.drives = true;
            s.pointed = true;
            s.pointer = p;
            there.AddMousePosEvent(p.x, p.y);
            if (verb == "survol") {
                next(60);
            } else {
                s.phase = 1;
                s.waiting = false;
                pause(60);
            }
        } else if (s.phase == 1 || s.phase == 3) {
            button(true);
            if (verb == "appuyer" || verb == "poser") {
                next(60);
            } else {
                ++s.phase;
                pause(s.phase == 2 ? 80 : 60);
            }
        } else {
            button(false);
            if (verb == "double" && s.phase == 2) {
                s.phase = 3;
                pause(60);
            } else {
                if (shift) {
                    io.AddKeyEvent(ImGuiKey_LeftShift, false);
                    io.AddKeyEvent(ImGuiMod_Shift, false);
                }
                next(80);
            }
        }
        return true;
    }
    if (verb == "lacher") {
        button(false);
        next(80);
        return true;
    }
    if (verb == "molette") {
        s.drives = true;
        io.AddMouseWheelEvent(0.0f, -static_cast<float>(std::atof(arg.c_str())));
        next(80);
        return true;
    }
    if (verb == "taper") {
        s.drives = true;
        io.AddInputCharactersUTF8(arg.c_str());
        next(80);
        return true;
    }
    if (verb == "touche") {
        std::string name = arg;
        bool shift = false;
        bool ctrl = false;
        bool alt = false;
        for (;;) {
            if (name.rfind("Maj+", 0) == 0) {
                shift = true;
                name.erase(0, 4);
            } else if (name.rfind("Ctrl+", 0) == 0) {
                ctrl = true;
                name.erase(0, 5);
            } else if (name.rfind("Alt+", 0) == 0) {
                alt = true;
                name.erase(0, 4);
            } else {
                break;
            }
        }
        const auto [key, code] = keyNamed(name);
        if (key == ImGuiKey_None) {
            missed("la touche n'a pas ce nom");
            return false;
        }
        s.drives = true;
        const bool down = s.phase == 0;
        if (down) {
            if (shift) io.AddKeyEvent(ImGuiMod_Shift, true);
            if (ctrl) io.AddKeyEvent(ImGuiMod_Ctrl, true);
            if (alt) io.AddKeyEvent(ImGuiMod_Alt, true);
            io.AddKeyEvent(key, true);
            noteKey(w.st, keyName(code, static_cast<SDL_Keymod>((shift ? SDL_KMOD_LSHIFT : 0u) | (ctrl ? SDL_KMOD_LCTRL : 0u) | (alt ? SDL_KMOD_LALT : 0u))));
            s.phase = 1;
            pause(50);
        } else {
            io.AddKeyEvent(key, false);
            if (shift) io.AddKeyEvent(ImGuiMod_Shift, false);
            if (ctrl) io.AddKeyEvent(ImGuiMod_Ctrl, false);
            if (alt) io.AddKeyEvent(ImGuiMod_Alt, false);
            next(80);
        }
        return true;
    }
    Window* const other = windowSaid(windows, arg, windows.front().get());
    if (!other) {
        missed("cette fenêtre n'est pas ouverte");
        return false;
    }
    SDL_Window* const window = other->window;
    if (verb == "taille") {
        int wide = 0;
        int tall = 0;
        if (std::sscanf(arg.c_str(), "%dx%d", &wide, &tall) != 2 || wide <= 0 || tall <= 0) {
            missed("une taille s'écrit 640x480");
            return false;
        }
        SDL_SetWindowSize(window, wide, tall);
        next(120);
        return true;
    }
    if (verb == "ecran") {
        const float scale = static_cast<float>(std::atof(arg.c_str()));
        if (scale < 0.25f || scale > 8.0f) {
            missed("une échelle s'écrit 1.5");
            return false;
        }
        playScale(other->site, scale);
        next(120);
        return true;
    }
    if (verb == "agrandir" || verb == "rendre") {
        const bool grow = verb == "agrandir";
#if defined(_WIN32)
        if (const HWND hwnd = nativeWindow(window)) PostMessageW(hwnd, WM_SYSCOMMAND, grow ? SC_MAXIMIZE : SC_RESTORE, 0);
#else
        if (grow) SDL_MaximizeWindow(window);
        else SDL_RestoreWindow(window);
#endif
        next(150);
        return true;
    }
    if (verb == "exposer") {
        if (s.expose) s.expose();
        next(60);
        return true;
    }
    if (verb == "systeme") {
#if defined(_WIN32)
        if (const HWND hwnd = nativeWindow(window)) {
            if (arg == "deplacer") PostMessageW(hwnd, WM_SYSCOMMAND, SC_MOVE, 0);
            if (arg == "titre") PostMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0);
        }
#endif
        next(150);
        return true;
    }
    if (verb == "capture") {
        s.capture = arg;
        s.shot = other->st.mine;
        next(30);
        return true;
    }
    if (verb == "etat") {
        writeState(windows, s, arg);
        next(0);
        return false;
    }
    if (verb == "fermer") {
        const Window* const said = arg.empty() ? nullptr : windowAt(windows, arg);
        if (arg.empty()) s.close = true;
        else if (said && said->shown) s.closes.push_back(said->st.mine);
        else {
            missed("cette fenêtre n'est pas ouverte");
            return false;
        }
        next(0);
        return false;
    }
    missed("ce geste n'existe pas");
    return false;
}

void saveCapture(SDL_Renderer* renderer, const std::string& path)
{
    if (SDL_Surface* shot = SDL_RenderReadPixels(renderer, nullptr)) {
        SDL_SaveBMP(shot, path.c_str());
        SDL_DestroySurface(shot);
    }
}

// Pendant qu'on tire le bord de la fenêtre ou qu'on la déplace, Windows garde la main : la boucle de la fenêtre ne tourne
// plus. SDL demande alors de la redessiner d'ici, par un événement dont data1 vaut 1 ; un autre fil qui poste un
// événement passe ici aussi, et n'y fait rien.
struct Live {
    std::function<void()> redraw;
};

bool SDLCALL onExpose(void* userdata, SDL_Event* event)
{
    if (event->type == SDL_EVENT_WINDOW_EXPOSED && event->window.data1 == 1) static_cast<Live*>(userdata)->redraw();
    return true;
}

// ----------------------------------------------------------------------------------------------------------------------
// 3. La fenêtre
// ----------------------------------------------------------------------------------------------------------------------

// Les polices d'une fenêtre, dans son Dear ImGui.
void loadFonts(Window& w)
{
    Ctx& g = w.g;
    const std::vector<std::string> signs = fontPaths({"seguisym.ttf"}, {});
    g.regular = loadFace("FILAIRE_BUREAU_POLICE",
                         fontPaths({"segoeui.ttf", "tahoma.ttf", "arial.ttf"},
                                   {"/usr/share/fonts/opentype/inter/Inter-Regular.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"}),
                         signs);
    g.bold = loadFace("FILAIRE_BUREAU_POLICE_GRAS",
                      fontPaths({"seguisb.ttf", "segoeuib.ttf", "tahomabd.ttf", "arialbd.ttf"},
                                {"/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"}),
                      signs);
    // La grasse de la page (font-weight 700) : la première que le poste a ; à défaut, ou quand la demi-grasse est imposée,
    // la demi-grasse en tient lieu.
    g.heavy = g.bold;
    if (const char* said = std::getenv("FILAIRE_BUREAU_POLICE_GRAS"); !(said && *said))
        faceFrom(fontPaths({"segoeuib.ttf", "tahomabd.ttf", "arialbd.ttf"},
                           {"/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"}),
                 signs, g.heavy);
    // Un signe que la police des nombres n'a pas — Cascadia Mono n'a ni « ⁻ », ni l'espace fine insécable — se prend dans une
    // autre à chasse fixe, puis dans celle de la fenêtre : ce que fait une page.
    std::vector<std::string> more{g.regular.path};
    more.insert(more.end(), signs.begin(), signs.end());
    std::vector<std::string> fixedMore = fontPaths({"consola.ttf"}, {});
    fixedMore.insert(fixedMore.end(), more.begin(), more.end());
    g.mono = loadFace("FILAIRE_BUREAU_POLICE_FIXE", fixedPaths(), fixedMore);
    // Ce que chacune vaut pour qui en demandera une autre graisse, une autre pente (faceOf) : sa famille, sa graisse.
    g.regular.weight = 400;
    g.bold.weight = 600;
    g.heavy.weight = 700;
    g.mono.family = 1;
    startFonts(g.regular, g.bold, g.heavy, g.mono, more, fixedMore);
    g.tall = tallOf(g.mono);   // .fe-area : line-height 1,35
}

// Crée une fenêtre du système, cachée jusqu'à sa première image, et de quoi y dessiner. scale : l'échelle de l'écran, qu'un essai
// donne (forced) ; sinon, c'est le système qui la dit. Faux, et pourquoi, s'il n'en veut pas.
bool makeWindow(Window& w, const std::string& title, int wide, int tall, SDL_WindowFlags flags, float scale, bool forced, std::string& why)
{
    w.window = SDL_CreateWindow(title.c_str(), wide, tall, flags | SDL_WINDOW_HIDDEN | SDL_WINDOW_HIGH_PIXEL_DENSITY);
    SDL_Renderer* const renderer = w.window ? SDL_CreateRenderer(w.window, nullptr) : nullptr;
    if (!renderer) {
        why = SDL_GetError();
        if (w.window) SDL_DestroyWindow(w.window);
        w.window = nullptr;
        return false;
    }
    w.st.renderer = renderer;
    w.title = title;
    startSite(w.site, w.window, wide, tall, forced ? scale : systemScale(w.window), forced);

    IMGUI_CHECKVERSION();
    w.ui = ImGui::CreateContext();
    use(w);
    ImGuiIO& io = ImGui::GetIO();
    io.IniFilename = nullptr;   // aucun fichier à côté du programme
    io.LogFilename = nullptr;
    io.ConfigInputTextEnterKeepActive = true;   // Entrée prend la saisie, et le champ garde le clavier
    io.ConfigFlags |= ImGuiConfigFlags_NoMouseCursorChange;   // la forme du pointeur se donne une fois, pour toutes les fenêtres (showCursor)
    // Un double clic : le temps que l'utilisateur a réglé dans Windows, une demi-seconde ailleurs, comme dans une page.
#if defined(_WIN32)
    io.MouseDoubleClickTime = (std::max)(0.1f, static_cast<float>(GetDoubleClickTime()) / 1000.0f);
#else
    io.MouseDoubleClickTime = 0.5f;
#endif
    io.MouseSingleClickDelay = io.MouseDoubleClickTime + 0.05f;
    ImGui::StyleColorsLight();
    ImGui::GetStyle().DisabledAlpha = 1.0f;                              // ce qui ne se règle plus est estompé ici, avec tout son dessin
    ImGui::GetStyle().Colors[ImGuiCol_NavCursor] = ImVec4(0, 0, 0, 0);   // le cerne du clavier est dessiné ici, avec l'élément
    ImGui_ImplSDL3_InitForSDLRenderer(w.window, renderer);
    ImGui_ImplSDLRenderer3_Init(renderer);
    loadFonts(w);
    return true;
}

void dropWindow(Window& w)
{
    if (!w.window) return;
    use(w);
    endSite(w.site);
    for (auto& canvas : w.st.canvases)
        if (canvas.second.texture) SDL_DestroyTexture(canvas.second.texture);
    for (auto& image : w.st.images) {
        if (image.second.texture) SDL_DestroyTexture(image.second.texture);
        if (image.second.grey) SDL_DestroyTexture(image.second.grey);
    }
    ImGui_ImplSDLRenderer3_Shutdown();
    ImGui_ImplSDL3_Shutdown();
    ImGui::DestroyContext(w.ui);
    SDL_DestroyRenderer(w.st.renderer);
    SDL_DestroyWindow(w.window);
    w.window = nullptr;
}

// La souris tenue dans une fenêtre est suivie au-delà de son bord. Dear ImGui le demande au système à chaque image de chaque
// fenêtre, et celles où rien n'est tenu lâcheraient la souris : une seule le demande, celle où l'on a appuyé (by).
void followMouse(const Windows& windows, const Window& by)
{
    const char* const driver = SDL_GetCurrentVideoDriver();
    const std::string name = driver ? driver : "";
    const auto mode = name == "windows" ? ImGui_ImplSDL3_MouseCaptureMode_Enabled : name == "x11" ? ImGui_ImplSDL3_MouseCaptureMode_EnabledAfterDrag : ImGui_ImplSDL3_MouseCaptureMode_Disabled;
    for (const auto& w : windows) {
        if (!w->ui) continue;
        use(*w);
        ImGui_ImplSDL3_SetMouseCaptureMode(w.get() == &by ? mode : ImGui_ImplSDL3_MouseCaptureMode_Disabled);
    }
}

// La forme du pointeur : celle que veut la fenêtre où il est, une fois toutes dessinées.
void showCursor(const Windows& windows)
{
    static const std::map<ImGuiMouseCursor, SDL_SystemCursor> kShapes = {{ImGuiMouseCursor_Arrow, SDL_SYSTEM_CURSOR_DEFAULT},       {ImGuiMouseCursor_TextInput, SDL_SYSTEM_CURSOR_TEXT},
                                                                         {ImGuiMouseCursor_ResizeNS, SDL_SYSTEM_CURSOR_NS_RESIZE},  {ImGuiMouseCursor_ResizeEW, SDL_SYSTEM_CURSOR_EW_RESIZE},
                                                                         {ImGuiMouseCursor_ResizeNWSE, SDL_SYSTEM_CURSOR_NWSE_RESIZE}, {ImGuiMouseCursor_Hand, SDL_SYSTEM_CURSOR_POINTER}};
    static std::map<SDL_SystemCursor, SDL_Cursor*> made;
    static SDL_SystemCursor given = SDL_SYSTEM_CURSOR_DEFAULT;
    SDL_Window* const under = SDL_GetMouseFocus();
    const auto found = std::find_if(windows.begin(), windows.end(), [&](const auto& w) { return under && w->window == under; });
    if (found == windows.end()) return;
    const auto shape = kShapes.find((*found)->ui->MouseCursor);
    const SDL_SystemCursor wanted = shape == kShapes.end() ? SDL_SYSTEM_CURSOR_DEFAULT : shape->second;
    if (wanted == given) return;
    given = wanted;
    SDL_Cursor*& cursor = made[wanted];
    if (!cursor) cursor = SDL_CreateSystemCursor(wanted);
    SDL_SetCursor(cursor);
}

// Dessine une fenêtre : ce qu'elle montre, à l'échelle de la fenêtre ou à sa taille, et par-dessus la boîte de dialogue, la ligne
// d'état. c : les couleurs de la vue ; script : le pointeur d'un scénario y est peut-être.
void drawWindow(Window& w, const Palette& c, const Script& script)
{
    use(w);
    State& st = w.st;
    Ctx& g = w.g;
    const Vue& vue = st.vue;
    const Item* const popup = st.mine >= 0 ? &itemAt(st, st.mine) : nullptr;
    ImGuiIO& io = ImGui::GetIO();
    ImGui_ImplSDLRenderer3_NewFrame();
    ImGui_ImplSDL3_NewFrame();
    // Le pointeur d'un scénario, redit après ce que SDL sait de celui du poste : c'est lui qui compte.
    if (script.active() && script.drives && script.pointed) {
        const bool here = script.on == st.mine;
        io.AddMousePosEvent(here ? script.pointer.x : -FLT_MAX, here ? script.pointer.y : -FLT_MAX);
    }
    const float one = w.site.scale;
    io.MouseDoubleClickMaxDist = (touched() ? 24.0f : 6.0f) * (std::max)(1.0f, one);   // un doigt ne retombe pas au même point
    ImGui::NewFrame();
    st.popup = st.popupNow;
    st.popupNow = false;
    st.clickTaken = false;
    st.said.clear();
    st.scales.clear();
    st.shapes.clear();
    st.zones.clear();
    gather(st);
    arrange(st);
    tabbing(st);
    st.entry.clear();
    menuKeys(st);
    g.c = &c;
    st.colors = &c;
    // La zone : à l'échelle de la fenêtre, ses proportions gardées, et centrée ; ou à sa taille — au centre d'une
    // fenêtre plus grande, et dans une fenêtre plus petite, qui défile alors. Celle d'une fenêtre à part est à sa taille : elle
    // la remplit depuis le coin, quand la fenêtre est plus grande.
    const bool scaled = vue.scale && !popup;
    g.k = scaled ? (std::max)(0.05f * one, (std::min)((std::min)(io.DisplaySize.x / vue.w, io.DisplaySize.y / vue.h), 40.0f * one)) : one;
    ImVec2 room{vue.w, vue.h};
    if (popup) {
        // … moins ce que prend une barre de défilement, s'il en faut une dans l'autre sens.
        ImVec2 free = io.DisplaySize;
        const float bar = std::floor(11 * g.k);
        if (popup->h * g.k > free.y + 2) free.x -= bar;
        if (popup->w * g.k > free.x + 2) free.y -= bar;
        if (free.x == io.DisplaySize.x && popup->h * g.k > free.y + 2) free.x -= bar;
        room = {(std::max)(popup->w, std::floor(free.x / g.k)), (std::max)(popup->h, std::floor(free.y / g.k))};
    }
    g.wide = room.x;
    g.inert = false;
    g.leaving = false;
    const ImVec2 zone{std::ceil(room.x * g.k), std::ceil(room.y * g.k)};
    ImGuiWindowFlags frame = ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings |
                             ImGuiWindowFlags_NoBringToFrontOnFocus | ImGuiWindowFlags_NoBackground;
    frame |= scaled ? ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse : ImGuiWindowFlags_HorizontalScrollbar;
    ImGui::SetNextWindowPos({0, 0});
    ImGui::SetNextWindowSize(io.DisplaySize);
    // Ouverte à la taille de la vue, ou venue d'un écran d'une autre échelle, la fenêtre a cette taille à un pixel ou deux près :
    // elle ne défile pas pour si peu.
    const auto held = [](float wanted, float given) { return wanted > given && wanted <= given + 2 ? given : wanted; };
    ImGui::SetNextWindowContentSize(scaled ? io.DisplaySize : ImVec2(held(zone.x, io.DisplaySize.x), held(zone.y, io.DisplaySize.y)));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, 0.0f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 0.0f);
    pushScrollStyle(g);
    ImGui::Begin("vue", nullptr, frame);
    popScrollStyle();
    ImGui::PushItemFlag(ImGuiItemFlags_NoTabStop, true);   // la touche Tab est tenue ici (tabbing)
    g.dl = ImGui::GetWindowDrawList();
    if (scaled) {
        g.o = {std::floor((std::max)(0.0f, (io.DisplaySize.x - vue.w * g.k) / 2)), std::floor((std::max)(0.0f, (io.DisplaySize.y - vue.h * g.k) / 2))};
    } else {
        const ImVec2 inner = ImGui::GetCurrentWindow()->InnerRect.GetSize();
        const ImVec2 start = ImGui::GetCursorScreenPos();   // suit le défilement
        g.o = {start.x + std::floor((std::max)(0.0f, (inner.x - zone.x) / 2)), start.y + std::floor((std::max)(0.0f, (inner.y - zone.y) / 2))};
    }
    st.zoneK = g.k;
    st.zoneOrigin = g.o;
    st.barX = ImGui::GetCurrentWindow()->ScrollbarX;
    st.barY = ImGui::GetCurrentWindow()->ScrollbarY;
    // Ce qui dépasse de la zone ne se voit pas, et ne se clique pas.
    ImGui::PushClipRect(g.o, {g.o.x + zone.x, g.o.y + zone.y}, true);
    drawView(g, st, room);
    ImGui::PopClipRect();
    // Le clavier vient de passer à un arrêt qu'une vue à sa taille, dans une fenêtre plus petite, ne montre pas : elle
    // défile jusqu'à lui, comme une page.
    if (st.reveal && !scaled) {
        if (const auto found = st.zones.find(st.focus); found != st.zones.end()) {
            const ImVec4& z = found->second;
            const float around = 8 * g.k;
            ImGui::ScrollToRect(ImGui::GetCurrentWindow(), ImRect({z.x - around, z.y - around}, {z.z + around, z.w + around}),
                                ImGuiScrollFlags_KeepVisibleEdgeX | ImGuiScrollFlags_KeepVisibleEdgeY);
            st.frames = (std::max)(st.frames, 3);
        }
    }
    st.reveal = false;
    ImGui::PopItemFlag();
    ImGui::End();
    ImGui::PopStyleVar(3);
    // Une boîte de dialogue et la ligne d'état gardent leur taille quand la zone change d'échelle.
    Ctx flat = g;
    flat.k = one;
    flat.o = {0, 0};
    const bool boxed = st.dialogShown;
    if (!st.all.cards.empty()) drawNotices(flat, st);
    if (boxed && st.all.dialogHost == st.mine) drawDialog(flat, st);
    else if (const auto kept = st.canvases.find("boite"); kept != st.canvases.end()) {
        if (kept->second.texture) SDL_DestroyTexture(kept->second.texture);   // l'image d'une popup refermée
        st.canvases.erase(kept);
    }
    drawStatus(flat, st);
    // Ce qu'on a cliqué se tait jusqu'à ce que le pointeur en parte.
    if (!ImGui::IsMouseDown(0) && !ImGui::IsMouseReleased(0) && st.hintNow != st.hintQuiet) st.hintQuiet.clear();
    st.hint = st.hintNow;
    st.hintNow.clear();
    // Un clic à côté de tout : le clavier n'est plus à rien ; dans une fenêtre de plus, il est à elle.
    if (ImGui::IsMouseClicked(0) && !st.clickTaken && !st.dialogShown && !st.popup && !st.popupNow) {
        st.focus.clear();
        st.focusAsk.clear();
        st.focusAsked.clear();
        st.menuLeft.clear();
        if (const int on = st.over.empty() ? st.mine : st.over.back(); on >= 0 && !isDimmed(st, on)) st.focus = itemAt(st, on).id;
    }
    tellGestures(st, one, boxed);

    ImGui::Render();
    const ImVec4 paper = ImGui::ColorConvertU32ToFloat4(c.paper);
    SDL_SetRenderDrawColorFloat(st.renderer, paper.x, paper.y, paper.z, 1.0f);
    SDL_RenderClear(st.renderer);
    ImGui_ImplSDLRenderer3_RenderDrawData(ImGui::GetDrawData(), st.renderer);
    if (!script.capture.empty() && script.shot == st.mine) saveCapture(st.renderer, script.capture);
    SDL_RenderPresent(st.renderer);
}

}  // namespace

int runDesktop(const Desktop& desktop, const std::function<int(std::string& error)>& diagram)
{
    Registry& r = registry();
    Common all;
    Windows windows;
    windows.push_back(std::make_unique<Window>(all, kMain));
    Window& chief = *windows.front();   // la principale : la fermer finit le programme
    State& st = chief.st;
    const std::string app = desktop.app.empty() ? std::string("Programme") : desktop.app;
    const std::string refused = "La fenêtre du programme ne s'ouvre pas : ";
    const Asset* described = assetNamed(desktop, "vue.json");
    std::string json = described ? std::string(reinterpret_cast<const char*>(described->data), described->size) : std::string();
    if (const char* other = std::getenv("FILAIRE_BUREAU_VUE"); other && *other) {
        // Pour les essais : une autre description de la vue, lue d'un fichier — d'autres réglages de la fenêtre sans
        // recompiler, ou ce que l'outil écrirait d'un élément que ce runtime ne connaît pas encore.
        if (std::FILE* f = std::fopen(other, "rb")) {
            json.clear();
            char buf[4096];
            std::size_t n = 0;
            while ((n = std::fread(buf, 1, sizeof buf, f)) > 0) json.append(buf, n);
            std::fclose(f);
        }
    }
    std::string why = "sa vue n'est pas dans le programme";
    if (json.empty() || !readVue(json, st.vue, why)) {
        alert(app, refused + why + ".");
        return 3;
    }
    const Vue& vue = st.vue;
    const std::string title = vue.title.empty() ? app : vue.title;
    {
        // Les graphes déroulants : leurs variables gardent leurs écritures. Celles qui existent déjà (les entrées et les
        // sorties du VI principal, les variables globales) le reçoivent ici ; les autres à leur création (add).
        const std::lock_guard<std::mutex> lock(r.mu);
        for (const Item& it : vue.items) {
            if (it.decor || it.loose || it.style != "chart") continue;
            std::vector<const Var*> traced = moreOf(vue, it);
            traced.push_back(it.v);
            for (const Var* v : traced) {
                std::size_t& kept = r.traced[v->id];
                kept = (std::max)(kept, historyOf(it));
                st.shown[v->id].trail.limit = kept;
            }
        }
        for (Slot* slot : r.slots)
            if (const auto traced = r.traced.find(slot->id); traced != r.traced.end()) slot->trace(traced->second);
    }
    startScreens(st);
    startPages(st);
    st.desktop = &desktop;
    st.panes.assign(vue.items.size(), Pane());
    // Celles qui ne dépendent d'aucune sont de vraies fenêtres. En plein écran, elles passeraient dessous : elles s'affichent alors
    // dans la principale.
    all.floats = vue.start == 2;
    for (const int k : vue.popups)
        if (hostOf(all, k) == k) windows.push_back(std::make_unique<Window>(all, k));

    const Clock::time_point launched = Clock::now();
    const bool timed = std::getenv("FILAIRE_BUREAU_CHRONO") != nullptr;
    SDL_SetMainReady();
    SDL_SetAppMetadata(app.c_str(), nullptr, nullptr);
    SDL_SetHint(SDL_HINT_QUIT_ON_LAST_WINDOW_CLOSE, "0");   // la croix demande, sans plus : c'est la vue qui dit si elle ferme
    SDL_SetHint(SDL_HINT_VIDEO_ALLOW_SCREENSAVER, "1");     // une fenêtre ouverte n'empêche pas l'écran de se mettre en veille
    SDL_SetHint(SDL_HINT_MOUSE_FOCUS_CLICKTHROUGH, "1");    // le clic qui passe à une autre fenêtre y agit aussi, comme dans une page
    if (!SDL_Init(SDL_INIT_VIDEO)) {
        alert(app, refused + SDL_GetError());
        return 3;
    }
    // L'échelle de l'écran (125 %, 150 %…) : la fenêtre s'ouvre à la taille de la vue, dans cette échelle.
    const SDL_DisplayID screen = SDL_GetPrimaryDisplay();
    float display = SDL_GetDisplayContentScale(screen);
    if (!(display > 0)) display = 1;
    const char* scaleSaid = std::getenv("FILAIRE_BUREAU_ECHELLE");
    const bool scaleForced = scaleSaid && std::atof(scaleSaid) > 0;
    if (scaleForced) display = (std::max)(0.25f, static_cast<float>(std::atof(scaleSaid)));
    float wantedW = vue.w * display;
    float wantedH = vue.h * display;
    // Une fenêtre plus grande que l'écran y tient, sa barre de titre comprise.
    const auto largest = [](const SDL_Rect& room, float scale) { return ImVec2((std::max)(160.0f, static_cast<float>(room.w) - 16 * scale), (std::max)(120.0f, static_cast<float>(room.h) - 48 * scale)); };
    SDL_Rect room;
    if (vue.start == 0 && SDL_GetDisplayUsableBounds(screen, &room) && room.w > 0 && room.h > 0) {
        // Sa zone se met alors à l'échelle, ou défile.
        const ImVec2 most = largest(room, display);
        if (vue.scale) {
            const float fit = (std::min)(1.0f, (std::min)(most.x / wantedW, most.y / wantedH));
            wantedW *= fit;
            wantedH *= fit;
        } else {
            wantedW = (std::min)(wantedW, most.x);
            wantedH = (std::min)(wantedH, most.y);
        }
    }
    SDL_WindowFlags flags = 0;
    // Une fenêtre de taille fixe qui s'ouvre agrandie : elle doit d'abord pouvoir l'être ; sa taille est figée ensuite.
    if (vue.resizable || vue.start == 1) flags |= SDL_WINDOW_RESIZABLE;
    if (vue.start == 1) flags |= SDL_WINDOW_MAXIMIZED;
    if (vue.start == 2) flags |= SDL_WINDOW_FULLSCREEN;
    if (vue.top) flags |= SDL_WINDOW_ALWAYS_ON_TOP;
    if (!makeWindow(chief, title, static_cast<int>(wantedW + 0.5f), static_cast<int>(wantedH + 0.5f), flags, display, scaleForced, why)) {
        SDL_Quit();
        alert(app, refused + why);
        return 3;
    }
    SDL_SetRenderVSync(st.renderer, 1);   // les autres suivent son rythme : attendre l'écran pour chacune les ralentirait toutes
    if (vue.resizable) SDL_SetWindowMinimumSize(chief.window, 160, 120);
    SDL_SetWindowPosition(chief.window, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED);
    Decoded icon;
    const bool iconed = iconPicture(desktop, vue.icon, icon);
    if (iconed) setIcon(chief.window, st, icon);
    loadImages(desktop, st.renderer, st);
    if (!vue.movable) pinWindow(chief.window);
    if (!vue.closable) greyClose(chief.window, true);
    st.dots = dotsOf(chief.g.regular);
    // Le fichier de chaque police, sans son dossier ; rien pour celle d'ImGui.
    const auto fileOf = [](const Face& face) {
        const std::size_t cut = face.path.find_last_of("/\\");
        return flrt::json_quoted(cut == std::string::npos ? face.path : face.path.substr(cut + 1));
    };
    st.faces = "{\"regular\":" + fileOf(chief.g.regular) + ",\"bold\":" + fileOf(chief.g.bold) + ",\"heavy\":" + fileOf(chief.g.heavy) + ",\"mono\":" + fileOf(chief.g.mono) + "}";

    const char* themeSaid = std::getenv("FILAIRE_BUREAU_THEME");
    const std::string theme = themeSaid && *themeSaid ? themeSaid : vue.theme;
    const auto palette = [&]() -> const Palette& {
        const bool dark = theme == "dark" || (theme == "system" && SDL_GetSystemTheme() == SDL_SYSTEM_THEME_DARK);
        return dark ? kDark : kLight;
    };

    long long stopMs = 10000;
    if (const char* ms = std::getenv("FILAIRE_IHM_STOP_MS"); ms && *ms) stopMs = (std::max)(0LL, std::atoll(ms));
    Script script = readScript();
    st.watched = script.active();
    const auto scripted = [&]() { return script.drives && script.active(); };   // un scénario fait les gestes
    const std::uint32_t wakeType = SDL_RegisterEvents(1);
    r.wakeEvent = wakeType;
    r.listening = wakeType != 0;
    r.open = true;
    r.origin = Clock::now();   // l'instant zéro des traces : le départ du diagramme
    windowOpen();              // la fenêtre est là : ses gestes sont des événements (panel_events.h)
    for (const Listened& one : listened()) st.hears.insert({one.id, one.kind});

    // Le diagramme, dans un fil à lui : SDL veut la fenêtre sur le premier. Il est joint avant que la fonction rende la
    // main, sauf si la fenêtre fermée l'a attendu en vain.
    std::thread worker([&]() {
        std::string error;
        const int code = diagram(error);
        {
            const std::lock_guard<std::mutex> lock(r.mu);
            r.error = error;
        }
        r.code = code;
        r.done = true;
        bump(r);
    });

    constexpr long long kFrameMs = 15;        // entre deux images, au moins : soixante par seconde au plus
    const auto msSince = [](Clock::time_point t) { return static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - t).count()); };
    bool closing = false;                     // la principale se ferme, et le programme avec elle
    bool closeAsked = false;                  // sa croix vient d'être cliquée
    std::vector<int> crossed;                 // … et celles-ci, à part
    bool endSeen = false;                     // la fin du diagramme a été dite
    bool busy = true;                         // une image se prépare ou se dessine : pas d'autre par-dessus
    Clock::time_point deadline{};             // ce qu'on laisse au diagramme pour finir quand elle se ferme
    Clock::time_point lastFrame = Clock::now() - std::chrono::seconds(1);
    Clock::time_point active = Clock::now();  // la dernière image due à un geste ou à une valeur
    int caret = 0;                            // les bascules du curseur de saisie montrées depuis
    long long turns = 0;                      // pour les essais : les tours de la boucle

    // Ce qui a changé depuis la dernière fois : les valeurs, l'écran que le diagramme demande, sa fin.
    const auto update = [&]() {
        r.woken = false;   // avant de lire : ce qui change ensuite réveillera de nouveau
        if (r.read.exchange(false)) {
            takeBox(st);
            st.frames = (std::max)(st.frames, 1);   // un explorateur a son dossier
        }
        if (pull(st)) st.frames = (std::max)(st.frames, 1);   // une valeur a changé : une image suffit à la montrer
        lateDialog(st);
        followScreen(st);
        followPages(st);
        if (!st.ended || endSeen) return;
        // Le diagramme a fini : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues. Comme la
        // fenêtre d'un navigateur, celle-ci le dit — sauf si elle se ferme, ou si elle montre l'erreur qui l'a arrêté.
        endSeen = true;
        st.hears.clear();   // plus personne n'attend rien
        for (const auto& w : windows) {
            if (!w->window) continue;
            use(*w);
            blur(w->st);
            greyClose(w->window, false);   // la croix la referme, quoi que la vue ait réglé pour la durée du diagramme
        }
        st.screenFree = true;   // plus rien ne la retient sur un écran, sur un onglet
        for (Paged& p : st.paged) p.open = true;
        SDL_SetWindowTitle(chief.window, (title + " — terminé").c_str());
        if (!st.error.empty()) {
            st.status = "Le programme s'est arrêté sur une erreur.\n" + st.error;
            st.statusError = true;
        } else if (!vue.closeAtEnd) {
            st.status = st.code == 0 ? std::string("Programme terminé") : "Programme terminé (code " + std::to_string(st.code) + ")";
            st.statusError = st.code != 0;
        }
        st.frames = 3;
    };

    // --- Les fenêtres à part ---

    // Où elle s'ouvre : à la place que disent ses réglages, comptée du coin de son cadre ; sinon au centre de l'écran où est la
    // principale. Tout entière à l'écran, si elle y tient.
    const auto stand = [&](const Window& w) {
        const Item& it = itemAt(w.st, w.st.mine);
        const float k = w.site.scale;
        SDL_Rect seen;
        const SDL_Point said{static_cast<int>(it.x * k), static_cast<int>(it.y * k)};
        const bool across = placeSaid(it, "x");
        const bool down = placeSaid(it, "y");
        SDL_DisplayID on = across && down ? SDL_GetDisplayForPoint(&said) : 0;
        if (on == 0) on = SDL_GetDisplayForWindow(chief.window);
        int wide = 0;
        int tall = 0;
        if (!SDL_GetDisplayUsableBounds(on, &seen) || !SDL_GetWindowSize(w.window, &wide, &tall)) return;
        // Menée sur un écran d'une autre échelle, elle en prend la taille : c'est celle-là qu'on centre.
        const float here = SDL_GetDisplayContentScale(SDL_GetDisplayForWindow(w.window));
        const float there = SDL_GetDisplayContentScale(on);
        if (!w.site.forced && here > 0 && there > 0) {
            wide = static_cast<int>(static_cast<float>(wide) * there / here);
            tall = static_cast<int>(static_cast<float>(tall) * there / here);
        }
        int top = 0;
        int left = 0;
        int bottom = 0;
        int right = 0;
        SDL_GetWindowBordersSize(w.window, &top, &left, &bottom, &right);
        const auto spot = [](bool given, int at, int from, int length, int size) { return (std::max)(from, (std::min)(from + length - size, given ? at : from + (length - size) / 2)); };
        SDL_SetWindowPosition(w.window, spot(across, said.x, seen.x, seen.w, wide + left + right) + left, spot(down, said.y, seen.y, seen.h, tall + top + bottom) + top);
    };
    // Sa taille : celle de son contenu, à l'échelle de l'écran.
    const auto sized = [&](const Window& w, float scale) {
        const Item& it = itemAt(w.st, w.st.mine);
        SDL_Rect seen;
        ImVec2 most{FLT_MAX, FLT_MAX};
        if (SDL_GetDisplayUsableBounds(SDL_GetDisplayForWindow(w.window ? w.window : chief.window), &seen) && seen.w > 0 && seen.h > 0) most = largest(seen, scale);
        return SDL_Point{static_cast<int>((std::min)(it.w * scale, most.x) + 0.5f), static_cast<int>((std::min)(it.h * scale, most.y) + 0.5f)};
    };
    // La première fois qu'elle s'ouvre : la fenêtre du système. Faux s'il n'en veut pas.
    const auto build = [&](Window& w) {
        const Item& it = itemAt(w.st, w.st.mine);
        const auto on = [&](const char* key, bool otherwise) { return flagOf(it.props, key, otherwise); };
        const float scale = chief.site.scale;
        const SDL_Point size = sized(w, scale);
        SDL_WindowFlags its = 0;
        if (on("resizable", true)) its |= SDL_WINDOW_RESIZABLE;
        if (on("top", false)) its |= SDL_WINDOW_ALWAYS_ON_TOP;
        std::string refusal;
        if (std::getenv("FILAIRE_BUREAU_SEULE") || !makeWindow(w, popupTitle(it), size.x, size.y, its, scale, chief.site.forced, refusal)) return false;
        followMouse(windows, chief);
        if (w.site.scale != scale) {
            // Née sur un écran d'une autre échelle que celui de la principale : elle en a la taille, et suivra, menée ailleurs.
            const SDL_Point own = sized(w, w.site.scale);
            SDL_SetWindowSize(w.window, own.x, own.y);
        }
        if (on("resizable", true)) SDL_SetWindowMinimumSize(w.window, static_cast<int>(kLeastW * w.site.scale), static_cast<int>(kLeastH * w.site.scale));
        if (!on("movable", true)) pinWindow(w.window);
        if (!on("closable", true) && !st.ended) greyClose(w.window, true);
        if (iconed) setIcon(w.window, w.st, icon);
        loadImages(desktop, w.st.renderer, w.st);
        stand(w);
        return true;
    };
    // Avant une image : elles suivent ce qui est ouvert. Celle qu'on ferme est dessinée une dernière fois (drawView, leaving). Au
    // départ, elles attendent la principale, pour s'ouvrir devant elle.
    std::vector<int> early;                   // celles qui sont ouvertes au départ : la principale garde le clavier
    const auto settle = [&]() {
        if (!chief.shown) {
            early = all.opened;
            return;
        }
        for (std::size_t n = 1; n < windows.size(); ++n) {
            Window& w = *windows[n];
            const int k = w.st.mine;
            if (hostOf(all, k) != k) continue;
            Pane& pane = paneAt(st, k);
            if (!pane.open) {
                pane.leaving = pane.seen;
                continue;
            }
            if (!w.window && !build(w)) {
                all.lifted.insert(k);   // le système n'en veut pas : elle s'affiche dans la principale
                if (const auto first = std::find(early.begin(), early.end(), k); first != early.end()) {
                    early.erase(first);
                    st.arranged = false;   // … sans lui prendre le clavier, au départ
                }
                loadImages(desktop, st.renderer, st);
                st.frames = 3;
                continue;
            }
            if (std::exchange(pane.resized, false)) {
                const SDL_Point size = sized(w, w.site.scale);
                SDL_SetWindowSize(w.window, size.x, size.y);
            }
            if (std::exchange(pane.moved, false)) stand(w);
            if (const std::string said = popupTitle(itemAt(st, k)); said != w.title) {
                w.title = said;
                SDL_SetWindowTitle(w.window, said.c_str());
            }
            if (std::exchange(pane.seen, true)) continue;
            pane.last.clear();
            w.from = all.active;
            w.st.entering = k;
            w.st.enterIn = 1;
            w.st.giveBack.clear();
            st.frames = 3;
        }
    };
    // Une fenêtre passe devant les autres du bureau, et prend le clavier. Un scénario n'écoute pas le système : il le tient pour fait.
    const auto lead = [&](int k) {
        Window* const w = windowAt(windows, k);
        if (!w || !w->shown) return;
        raiseWindow(w->window, k < 0 ? vue.top : flagOf(itemAt(st, k).props, "top", false));
        if (scripted()) all.active = k;
        st.frames = 3;
    };
    // Sa première image est prête : la fenêtre se montre avec elle.
    const auto reveal = [&](Window& w) {
        w.shown = true;
        const int k = w.st.mine;
        if (k < 0) {
            SDL_ShowWindow(w.window);
            if (vue.start == 1 && !vue.resizable) {
                SDL_SyncWindow(w.window);
                SDL_SetWindowResizable(w.window, false);
            }
            script.due = Clock::now();   // le scénario des essais part d'ici : ses attentes ne comptent pas le démarrage
            if (timed) {
                std::fprintf(stderr, "IHM : première image après %lld ms (rendu : %s)\n", msSince(launched), SDL_GetRendererName(st.renderer));
                std::fflush(stderr);
            }
            return;
        }
        const auto first = std::find(early.begin(), early.end(), k);
        const bool quiet = first != early.end();
        if (quiet) {
            // Elle ne prend pas le clavier pour s'être montrée : le temps de le faire, elle n'en veut pas.
            early.erase(first);
            SDL_SetHint(SDL_HINT_WINDOW_ACTIVATE_WHEN_RAISED, "0");
            SDL_SetWindowFocusable(w.window, false);
        }
        SDL_ShowWindow(w.window);
        if (quiet) {
            SDL_RaiseWindow(w.window);
            SDL_SetWindowFocusable(w.window, true);
            SDL_ResetHint(SDL_HINT_WINDOW_ACTIVATE_WHEN_RAISED);
        } else if (scripted()) all.active = k;
    };
    // Elle vient de se fermer : la fenêtre du système se cache, et garde sa place et sa taille. Le clavier revient à celle qui l'avait
    // quand elle s'est ouverte.
    const auto conceal = [&](Window& w) {
        const int k = w.st.mine;
        const bool keyboard = SDL_GetKeyboardFocus() == w.window;
        SDL_HideWindow(w.window);
        w.shown = false;
        w.st.arranged = false;
        w.st.front = k;
        for (std::string* const had : {&w.st.focus, &w.st.focusAsk, &w.st.focusAsked, &w.st.kept, &w.st.had}) had->clear();   // rouverte, elle repart du premier élément
        for (const int in : vue.popups)
            if (hostOf(all, in) == k) paneAt(st, in).seen = paneAt(st, in).leaving = false;
        if (all.dialogHost == k) all.dialogHost = kMain;
        for (Card& card : all.cards)
            if (card.host == k) card.host = kMain;
        if (all.active != k) return;
        const Window* const back = windowAt(windows, w.from);
        all.active = back && back->shown ? w.from : kMain;
        if (keyboard && !(SDL_GetWindowFlags(windowAt(windows, all.active)->window) & SDL_WINDOW_MINIMIZED)) lead(all.active);
    };

    const auto concealed = [&]() {
        for (const auto& w : windows)
            if (w->st.mine >= 0 && w->window && paneAt(st, w->st.mine).leaving) conceal(*w);
    };

    const auto visible = [&](const Window& w) { return w.window && (w.st.mine < 0 || paneAt(st, w.st.mine).seen) && !(SDL_GetWindowFlags(w.window) & SDL_WINDOW_MINIMIZED); };
    // Une image de chacune. Celle qui a le clavier en dernier : ce qu'une autre finit de prendre en le perdant part avant ce que
    // celle-ci reçoit.
    const auto draw = [&]() {
        lastFrame = Clock::now();
        ++st.drawn;
        st.redrawAt = Clock::time_point{};
        std::vector<Window*> due;
        for (const auto& w : windows)
            if (visible(*w)) due.push_back(w.get());
        std::stable_partition(due.begin(), due.end(), [&](const Window* w) { return w->st.mine != all.active; });
        for (Window* const w : due) {
            const bool leaving = w->st.mine >= 0 && paneAt(st, w->st.mine).leaving;
            drawWindow(*w, palette(), script);
            if (!w->shown && !leaving) reveal(*w);
        }
        concealed();
        script.capture.clear();
        showCursor(windows);
        if (st.frames > 0) --st.frames;
    };

    Live live;
    live.redraw = [&]() {
        if (busy || closing || !chief.shown) return;
        busy = true;
        update();
        draw();
        busy = false;
    };
    SDL_AddEventWatch(&onExpose, &live);
    script.expose = [&]() {
        // Comme SDL le fait pendant qu'on tire le bord de la fenêtre : l'événement arrive hors de la boucle.
        SDL_Event event;
        SDL_zero(event);
        event.type = SDL_EVENT_WINDOW_EXPOSED;
        event.window.windowID = SDL_GetWindowID(chief.window);
        event.window.data1 = 1;
        const bool was = busy;
        busy = false;
        SDL_PushEvent(&event);
        busy = was;
    };

    SDL_Keymod held = SDL_KMOD_NONE;   // Ctrl, Maj, Alt et la touche Windows, comme le dernier événement du clavier les a dits
    const auto handle = [&](const SDL_Event& event) {
        if (wakeType != 0 && event.type == wakeType) return;   // une valeur a changé : il suffisait de se réveiller
        switch (event.type) {
        case SDL_EVENT_MOUSE_MOTION:
        case SDL_EVENT_MOUSE_BUTTON_DOWN:
        case SDL_EVENT_MOUSE_BUTTON_UP:
        case SDL_EVENT_MOUSE_WHEEL:
        case SDL_EVENT_KEY_DOWN:
        case SDL_EVENT_KEY_UP:
        case SDL_EVENT_TEXT_INPUT:
        case SDL_EVENT_TEXT_EDITING:
        case SDL_EVENT_WINDOW_MOUSE_ENTER:
        case SDL_EVENT_WINDOW_MOUSE_LEAVE:
        case SDL_EVENT_WINDOW_FOCUS_GAINED:
        case SDL_EVENT_WINDOW_FOCUS_LOST:
            if (scripted()) return;   // un scénario fait les gestes : ceux du poste ne s'en mêlent pas
            break;
        default:
            break;
        }
        // La fenêtre où il arrive.
        SDL_Window* const of = SDL_GetWindowFromEvent(&event);
        const auto found = std::find_if(windows.begin(), windows.end(), [&](const auto& w) { return of && w->window == of; });
        Window& w = found == windows.end() ? chief : **found;
        use(w);
        if (event.type == SDL_EVENT_KEY_DOWN || event.type == SDL_EVENT_KEY_UP) {
            // Une touche se lit avec Ctrl, Maj et Alt tels qu'on les tenait en l'enfonçant. Dear ImGui les lit tels qu'ils sont à la fin
            // de l'image : un Ctrl+C tapé d'un trait, dont on lâche Ctrl aussitôt, s'y perdrait. L'image se fait donc avant.
            const auto now = static_cast<SDL_Keymod>(event.key.mod & (SDL_KMOD_CTRL | SDL_KMOD_SHIFT | SDL_KMOD_ALT | SDL_KMOD_GUI));
            for (int n = 0; n < 8 && now != held && keyWaits(); ++n) {
                live.redraw();
                use(w);
            }
            held = now;
        }
        if (event.type == SDL_EVENT_MOUSE_BUTTON_DOWN && windows.size() > 1) {
            followMouse(windows, w);
            use(w);
        }
        if (event.type == SDL_EVENT_MOUSE_BUTTON_DOWN) {
            // Une fenêtre qui n'a plus le clavier oublie où est le pointeur (Dear ImGui), et ne le réapprend que s'il bouge : un
            // clic qui revient au même endroit, une fois fermée la fenêtre que le premier a ouverte, dit donc où il se fait.
            ImGui::GetIO().AddMouseSourceEvent(event.button.which == SDL_TOUCH_MOUSEID ? ImGuiMouseSource_TouchScreen : ImGuiMouseSource_Mouse);
            ImGui::GetIO().AddMousePosEvent(event.button.x, event.button.y);
        }
        ImGui_ImplSDL3_ProcessEvent(&event);
        if (event.type == SDL_EVENT_KEY_DOWN) noteKey(w.st, strokeName(event.key.scancode, event.key.mod));
        if (event.type == SDL_EVENT_WINDOW_FOCUS_GAINED) all.active = w.st.mine;
        if (event.type == SDL_EVENT_WINDOW_FOCUS_LOST) closeMenu(w.st);
        if (event.type == SDL_EVENT_QUIT) closing = true;   // le système arrête le programme : la croix n'y est pour rien
        if (event.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED && found != windows.end()) {
            if (w.st.mine < 0) closeAsked = true;
            else crossed.push_back(w.st.mine);
        }
        st.frames = 3;
    };

    for (;;) {
        ++turns;
        // Attendre : un événement, une valeur du diagramme (son réveil), le tour de l'image suivante, la suite du scénario.
        const Window* const typing = windowAt(windows, all.active);
        const bool types = typing && typing->ui && typing->ui->IO.WantTextInput;   // une saisie a le clavier
        long long wait = r.listening ? 500 : kFrameMs;
        if (closing) {
            wait = 10;
        } else if (st.frames > 0) {
            wait = (std::max)(0LL, kFrameMs - msSince(lastFrame));   // le scénario, s'il est dû, se joue avec cette image
        } else {
            if (types) wait = (std::min)(wait, 100LL);   // le curseur de saisie clignote
            // … arrondi par excès : une attente de zéro avant l'heure ferait tourner la boucle à vide.
            const auto until = [](Clock::time_point t) { return (std::max)(0LL, static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(t - Clock::now() + std::chrono::microseconds(999)).count())); };
            if (script.active()) wait = (std::min)(wait, until(script.due));
            if (st.redrawAt != Clock::time_point{}) wait = (std::min)(wait, until(st.redrawAt));
            if (st.box) wait = (std::min)(wait, 100LL);   // le portail d'un bureau Linux parle à SDL quand on lit ses événements
        }
#if defined(_WIN32)
        if (wait > 0) ++wait;   // SDL y compte par millièmes de seconde entiers, arrondis par défaut : la fin du dernier se passerait à tourner à vide
#endif
        SDL_Event event;
        busy = false;
        bool got = wait > 0 ? SDL_WaitEventTimeout(&event, static_cast<Sint32>(wait)) : SDL_PollEvent(&event);
        while (got) {
            handle(event);
            got = SDL_PollEvent(&event);
        }
        busy = true;
        for (const auto& w : windows)
            if (w->shown) followScale(w->site);
        all.here = scripted() || SDL_GetKeyboardFocus() != nullptr;
        if (script.close) {
            script.close = false;
            closeAsked = true;
        }
        // La croix d'une fenêtre à part la ferme, si ses réglages le permettent.
        crossed.insert(crossed.end(), script.closes.begin(), script.closes.end());
        script.closes.clear();
        for (const int k : std::exchange(crossed, {}))
            if (flagOf(itemAt(st, k).props, "closable", true) || r.done) askPopup(windowAt(windows, k)->st, k, false);
        // Ce que le diagramme fait faire à la fenêtre (les méthodes, format 52 des VI). Il la ferme même quand la croix est inactive.
        if (r.raising.exchange(false)) lead(kMain);
        if (const int k = std::exchange(all.raising, kAlone); k != kAlone) lead(k);
        if (r.closing.exchange(false)) closing = true;
        if (std::exchange(all.quit, false)) closing = true;   // un bouton « fermer » de la fenêtre principale
        if (closeAsked) {
            // La croix : sans effet tant que le diagramme tourne, si la vue le veut ainsi.
            closeAsked = false;
            if (vue.closable || r.done) closing = true;
        }
        if (closing) {
            if (r.done) break;
            if (deadline == Clock::time_point{}) {
                // La commande d'arrêt, s'il y en a une, passe à vrai — comme si l'utilisateur l'avait pressée : son
                // événement part aussi —, et les structures d'événements qui attendent « fenêtre fermée » la reçoivent :
                // le diagramme a dix secondes pour finir de lui-même. Sans l'une ni l'autre, le programme finit là.
                for (const auto& w : windows)
                    if (w->window) SDL_HideWindow(w->window);
                r.windowGone = true;   // une boîte de dialogue en attente rend la main, sans réponse
                bump(r);
                std::string refusal;
                bool pressed = !vue.stop.empty() && assign(vue.stop, "true", false, false, refusal);
                if (windowClosing()) pressed = true;
                deadline = Clock::now() + std::chrono::milliseconds(pressed ? stopMs : 0);
            }
            if (Clock::now() >= deadline) {
                std::fflush(stdout);
                std::fflush(stderr);
                std::_Exit(0);   // le diagramme ne s'arrête pas : le programme finit là, comme une fenêtre de navigateur fermée
            }
            continue;
        }
        // L'image déjà demandée attend son tour : ce qui change d'ici là se lira avec elle.
        if (st.frames > 0 && msSince(lastFrame) < kFrameMs) continue;
        update();
        if (st.ended && vue.closeAtEnd && st.error.empty() && !script.active()) break;   // la fenêtre se ferme quand le diagramme a fini
        settle();
        if (std::none_of(windows.begin(), windows.end(), [&](const auto& w) { return visible(*w); })) {
            // Toutes sont réduites : rien à dessiner. Leurs valeurs sont lues quand même, sans hâte.
            concealed();
            st.frames = 0;
            st.redrawAt = Clock::time_point{};
            SDL_Delay(static_cast<Uint32>(kFrameMs));
            continue;
        }
        if (chief.shown && playScript(script, windows)) st.frames = (std::max)(st.frames, 3);
        if (st.redrawAt != Clock::time_point{} && Clock::now() >= st.redrawAt) {
            st.redrawAt = Clock::time_point{};
            st.frames = (std::max)(st.frames, 1);
        }
        if (msSince(lastFrame) < kFrameMs) continue;
        // Rien à redessiner : on attend. Un champ qui a le clavier fait clignoter son curseur : une image à chaque bascule
        // suffit. Le rythme est celui de Dear ImGui : après un geste, 0,3 s de sursis, puis 0,8 s montré et 0,4 s caché.
        const auto caretStep = [&]() {
            const double since = std::chrono::duration<double>(Clock::now() - active).count() - 0.33;
            const double cycles = std::floor(since / 1.2);
            return since < 0 ? 0 : static_cast<int>(cycles) * 2 + (since - cycles * 1.2 >= 0.8 ? 1 : 0);
        };
        if (st.frames > 0) {
            active = Clock::now();
            caret = 0;
        } else if (types && caretStep() != caret) {
            caret = caretStep();
        } else {
            continue;
        }
        draw();
    }

    r.windowGone = true;
    bump(r);
    r.listening = false;
    if (timed) {
        std::fprintf(stderr, "IHM : %lld images et %lld tours de boucle en %.1f s\n", st.drawn, turns, std::chrono::duration<double>(Clock::now() - launched).count());
        std::fflush(stderr);
    }
    if (worker.joinable()) worker.join();
    SDL_RemoveEventWatch(&onExpose, &live);
#if defined(_WIN32)
    SDL_SetWindowsMessageHook(nullptr, nullptr);
#endif
    for (const auto& w : windows) dropWindow(*w);
    SDL_Quit();
    return r.code.load();
}

}  // namespace fl::panel
