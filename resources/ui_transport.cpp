// ui_transport.cpp — ce qui fait vivre l'IHM d'un projet textuel : les fonctions de ui.h (ui_api.h), sur le registre de l'IHM
// (panel_transport.h) que partagent la fenêtre d'un navigateur et la fenêtre de bureau. Copié tel quel dans build/gen.
//
// L'outil écrit la table de l'IHM, fl_ui.cpp (ui_transport.h) ; ce fichier ne dépend pas du projet, et se compile une fois pour
// tous ceux du poste, avec les options de l'outil : ni la norme du projet, ni ses définitions n'y entrent.
//
// Chaque élément qui porte une valeur a son emplacement (flrt::PanelValue), créé au premier appel d'une fonction de ui.h et jamais
// détruit : on lit et on écrit avant d'ouvrir la fenêtre, pendant, après, et de n'importe quel fil. Vos fonctions ne sont appelées
// que par le fil qui exécute l'IHM (ui_run, ui_process, ui_wait) — un seul à la fois — et peuvent elles-mêmes l'exécuter : une
// fenêtre modale tourne ainsi dans la fonction qui l'ouvre.
//
// Le programme garde son premier fil : une fenêtre de bureau vit dans un autre, que l'on joint. Quand l'utilisateur ferme la
// fenêtre, ui_run et ui_process le disent ; le programme continue sans elle s'il le veut. S'il ne traite plus ses événements, la
// fenêtre fermée lui laisse dix secondes, comme à un diagramme, puis l'arrête.
#define FLRT_TASKS     // plusieurs fils : le vôtre, ceux de la fenêtre
#define FLRT_COMPLEX   // les points d'un graphe XY

#include "ui_transport.h"

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#if defined(_MSC_VER)
#pragma comment(lib, "user32.lib")   // MessageBoxW ; MinGW la lie de lui-même
#endif
#else
#include <locale.h>
#endif

#include <algorithm>
#include <atomic>
#include <chrono>
#include <clocale>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "fl_panel.h"
#include "panel_events.h"
#include "panel_transport.h"

namespace flrt::ui {
namespace {

using Clock = std::chrono::steady_clock;
using Reals = std::vector<double>;
using Curves = std::vector<Reals>;
using Dots = std::vector<std::vector<Complex>>;
using Words = std::vector<std::string>;
using Cells = std::vector<Words>;

constexpr int kWindow = 0;                      // UI_WINDOW, que nomme chaque ui.h
const Clock::time_point kBorn = Clock::now();   // le départ du programme : UiEvent::time
constexpr long long kSlice = 20;                // une attente se fait par tranches : ui_quit peut venir d'un autre fil
constexpr std::size_t kLog = 1000;              // les lignes que garde ui_append
constexpr std::size_t kPending = 65536;         // ce qui attend l'ouverture de la fenêtre, au plus
constexpr std::size_t kKept = 32;               // les derniers textes rendus à chaque fil
constexpr int kMostRows = 1000000;              // un tableur, au plus : au-delà, c'est un rang qui n'a pas été calculé
constexpr int kMostCols = 10000;
constexpr long long kMostCells = 10000000;

// ------------------------------------------------------------------------------------------------------------------
// Des textes et des nombres
// ------------------------------------------------------------------------------------------------------------------

std::string given(const char* text) { return text ? text : ""; }

// Un nombre en texte, avec un point et le moins de chiffres qui le relisent.
std::string textOf(double x)
{
    if (std::isnan(x)) return "nan";
    if (std::isinf(x)) return x > 0 ? "inf" : "-inf";
    return shortest_text(x == 0 ? 0.0 : x);   // jamais « -0 »
}

// Un texte en nombre : « 3.5 », « 3,5 », « 12 V » ; zéro s'il ne commence pas par un nombre.
double numberOf(const std::string& text)
{
    std::string plain = text;
    if (plain.find('.') == std::string::npos) std::replace(plain.begin(), plain.end(), ',', '.');
    return plain_number(plain);
}

// Un texte en booléen : « 1 », « vrai », « oui ».
bool truthOf(const std::string& text)
{
    for (const char* yes : {"vrai", "true", "oui", "yes", "on"})
        if (text == yes) return true;
    return numberOf(text) != 0;
}

// L'entier le plus proche, dans les bornes d'un entier de 32 bits ; zéro si ce n'est pas un nombre.
std::int32_t wholeOf(double x)
{
    if (std::isnan(x)) return 0;
    if (x >= 2147483647.0) return 2147483647;
    if (x <= -2147483647.0) return -2147483647 - (x <= -2147483648.0 ? 1 : 0);
    return static_cast<std::int32_t>(std::lround(x));
}

std::vector<std::string> linesOf(const std::string& text)
{
    std::vector<std::string> out;
    std::size_t from = 0;
    while (from < text.size()) {
        const std::size_t end = text.find('\n', from);
        std::string line = text.substr(from, end == std::string::npos ? std::string::npos : end - from);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        out.push_back(std::move(line));
        if (end == std::string::npos) break;
        from = end + 1;
    }
    return out;
}

std::string joined(const Words& lines)
{
    std::string out;
    for (std::size_t k = 0; k < lines.size(); ++k) out += (k ? "\n" : "") + lines[k];
    return out;
}

// Le nom d'une touche, que la fenêtre dit en français, tel que ui.h le donne : « Ctrl+Maj+Entrée » est « Ctrl+Shift+Enter ».
std::string keyOf(const std::string& said)
{
    static const struct {
        const char *said, *name;
    } kKeys[] = {{"Entrée", "Enter"}, {"Échap", "Escape"}, {"Retour arrière", "Backspace"}, {"Suppr", "Delete"},      {"Inser", "Insert"},      {"Espace", "Space"}, {"Début", "Home"},
                 {"Fin", "End"},      {"Haut", "Up"},      {"Bas", "Down"},                 {"Page préc.", "PageUp"}, {"Page suiv.", "PageDown"}, {"Gauche", "Left"},  {"Droite", "Right"}};
    std::string out;
    std::size_t from = 0;
    for (std::size_t plus = said.find('+'); plus != std::string::npos && plus + 1 < said.size(); plus = said.find('+', from)) {
        const std::string held = said.substr(from, plus - from);
        if (held != "Ctrl" && held != "Alt" && held != "Maj") break;   // « Ctrl++ » : la dernière est la touche « + »
        out += (held == "Maj" ? std::string("Shift") : held) + "+";
        from = plus + 1;
    }
    const std::string key = said.substr(from);
    for (const auto& known : kKeys)
        if (key == known.said) return out + known.name;
    return out + key;
}

// Les nombres de la fenêtre s'écrivent avec un point, quoi que le programme ait demandé à setlocale : ce fil-ci garde la langue du
// C, sans rien changer aux autres.
void plainLocale()
{
#if defined(_WIN32)
    if (_configthreadlocale(_ENABLE_PER_THREAD_LOCALE) != -1) std::setlocale(LC_ALL, "C");
#else
    static const locale_t plain = newlocale(LC_ALL_MASK, "C", static_cast<locale_t>(nullptr));
    if (plain) uselocale(plain);
#endif
}

// ------------------------------------------------------------------------------------------------------------------
// Ce que le programme sait de son IHM
// ------------------------------------------------------------------------------------------------------------------

// Un élément, et ce qu'il porte.
struct Value {
    const Element* e = nullptr;
    fl::panel::Slot* slot = nullptr;           // sa valeur ; nul : il n'en a pas
    std::vector<PanelValue<double>*> curves;   // un graphe déroulant : toutes ses courbes ; la première est « slot »
    PanelValue<Words>* branches = nullptr;     // un arbre sans branche dessinée : celles que donne le programme
    std::map<std::string, JsonValue> settings; // ses réglages tels qu'il est dessiné

    template <typename T>
    PanelValue<T>& as() const
    {
        return *static_cast<PanelValue<T>*>(slot);
    }
    bool has(const char* key) const { return settings.count(key) > 0; }
    std::string target() const { return "#" + std::string(e->id); }
};

struct Timer {
    int id = 0;
    std::chrono::milliseconds period{};
    Clock::time_point next{};
    UiFunction call = nullptr;
    bool running = false;                      // sa fonction s'exécute : elle ne se rappelle pas elle-même
};

struct Row {
    int element = 0;
    int kind = 0;
};

// La fenêtre du programme : pas encore ouverte, ouverte, refusée.
enum class Opening { None, Open, Refused };

struct State {
    explicit State(const Program& p);
    State(const State&) = delete;
    State& operator=(const State&) = delete;

    const Program& program;
    std::vector<Value> values;                 // l'élément de numéro n, en n − 1
    PanelValue<std::int32_t>* screen = nullptr;   // l'écran montré
    std::vector<Row> rows;                     // ce qu'attend la file, dans l'ordre de ses cadres
    std::unique_ptr<fl::panel::EventPort> port;

    std::recursive_mutex turn;                 // le tour de qui exécute l'IHM ; le même fil peut le reprendre
    int level = 0;                             // combien de fois il l'a pris ; sous « turn »

    std::mutex gate;                           // l'ouverture de la fenêtre, une fois
    std::atomic<Opening> opening{Opening::None};
    std::mutex ending;                         // sa fin, une fois
    bool ended = false;

    std::mutex mu;                             // ce qui suit
    std::condition_variable changed;
    bool quit = false;                         // ui_quit est demandé, et personne ne l'a encore appris
    int code = 0;
    std::atomic<bool> closed{false};           // la fenêtre est fermée
    std::vector<Timer> timers;
    int lastTimer = 0;
    std::vector<std::function<void()>> pending;   // ce qui attend l'ouverture : les points d'un graphe, un ordre
    // La fenêtre de bureau, dans son fil : 1, elle est ouverte ; −1, elle ne l'est pas. « over » : le programme n'en a plus besoin.
    std::thread helper;
    int ready = 0;
    bool over = false;

    std::mutex tellMu;
    std::set<std::string> told;                // ce qui a déjà été dit
};

State& state()
{
    static State* const s = new State(program());   // jamais détruit : la fenêtre et vos fils s'en servent jusqu'au bout
    return *s;
}

// Ce qui ne va pas dans l'emploi d'une fonction de ui.h : dit une fois sur la sortie d'erreur ; l'appel ne fait rien.
void tell(State& s, const std::string& message)
{
    const std::lock_guard<std::mutex> lock(s.tellMu);
    if (!s.told.insert(message).second) return;
    std::fflush(stdout);
    std::fprintf(stderr, "ui.h : %s\n", message.c_str());
    std::fflush(stderr);
}
void misuse(State& s, const char* function, const Value& v, const std::string& why)
{
    tell(s, std::string(function) + "(" + v.e->constant + ") : « " + v.e->id + " », " + v.e->called + ", " + why + ".");
}

// L'élément de ce numéro ; nul s'il n'y en a pas, et c'est dit.
Value* find(State& s, const char* function, int element)
{
    if (element >= 1 && element <= static_cast<int>(s.values.size())) return &s.values[static_cast<std::size_t>(element) - 1];
    if (element == kWindow) tell(s, std::string(function) + "(UI_WINDOW) : cette fonction ne s'applique pas à la fenêtre du programme.");
    else tell(s, std::string(function) + "(" + std::to_string(element) + ") : l'IHM n'a pas d'élément de ce numéro. Nommez-le par sa constante, UI_….");
    return nullptr;
}

template <typename T>
fl::panel::Slot* slotOf(const Element& e)
{
    return new PanelValue<T>(e.id, e.id, e.control, event_value<T>(e.initial));
}

int runtimeKind(const Reaction& r)
{
    switch (r.kind) {
        case UI_EVENT_CHANGE: return fl::panel::kEventValue;
        case UI_EVENT_CLOSE: return fl::panel::kEventShut;
        case UI_EVENT_CLICK: return fl::panel::kEventClick;
        case UI_EVENT_DOUBLE_CLICK: return fl::panel::kEventDouble;
        case UI_EVENT_KEY: return fl::panel::kEventKey;
        case UI_EVENT_FOCUS: return fl::panel::kEventFocus;
        case UI_EVENT_BLUR: return fl::panel::kEventBlur;
        case UI_EVENT_CELL: return fl::panel::kEventCell;
        case UI_EVENT_PICK: return fl::panel::kEventPick;
        case UI_EVENT_OPEN: return fl::panel::kEventOpen;
        case UI_EVENT_FOLD: return fl::panel::kEventFold;
        default: return fl::panel::kEventNone;
    }
}

State::State(const Program& p) : program(p)
{
    for (int k = 0; k < p.elementCount; ++k) {
        const Element& e = p.elements[k];
        Value v;
        v.e = &e;
        try {
            const JsonValue settings = JsonReader(e.settings).document();
            for (const JsonMember& m : settings.members) v.settings[m.name] = m.value;
        } catch (const JsonFault&) {   // l'outil l'a écrit : il se lit
        }
        switch (e.kind) {
            case Kind::None: break;
            case Kind::Bool: v.slot = slotOf<bool>(e); break;
            case Kind::Real: v.slot = slotOf<double>(e); break;
            case Kind::Integer:
            case Kind::Choice:
            case Kind::Page: v.slot = slotOf<std::int32_t>(e); break;
            case Kind::Article:
            case Kind::Branch:
            case Kind::Text: v.slot = slotOf<std::string>(e); break;
            case Kind::Texts: v.slot = slotOf<Words>(e); break;
            case Kind::Reals: v.slot = slotOf<Reals>(e); break;
            case Kind::Curves:
            case Kind::Grid: v.slot = slotOf<Curves>(e); break;
            case Kind::Points: v.slot = slotOf<Dots>(e); break;
            case Kind::Cells: v.slot = slotOf<Cells>(e); break;
            case Kind::Chart:
                v.slot = slotOf<double>(e);
                v.curves.push_back(static_cast<PanelValue<double>*>(v.slot));
                for (int curve = 2; curve <= e.curves; ++curve) {
                    const std::string id = std::string(e.id) + "~" + std::to_string(curve);
                    v.curves.push_back(new PanelValue<double>(id.c_str(), id.c_str(), false, 0.0));
                }
                break;
            case Kind::Picture:
                if (p.pictures) v.slot = p.pictures->make(e.id, e.id);
                break;
        }
        if (e.kind == Kind::Branch && e.count == 0) {
            const std::string id = std::string(e.id) + "~branches";
            v.branches = new PanelValue<Words>(id.c_str(), id.c_str(), false, Words());
        }
        values.push_back(std::move(v));
    }
    if (p.screenCount > 0) screen = new PanelValue<std::int32_t>("filaire-screen", "filaire-screen", true, 0);
    std::vector<PopupWindow> popups;
    for (int k = 0; k < p.popupCount; ++k) popups.push_back({p.popups[k].id, "Ouverte", p.popups[k].parent, p.popups[k].shown});
    panel_popups(popups.data(), popups.size());
    // La file : un cadre par élément et par sorte d'événement, quel que soit le nombre de fonctions qu'il appelle ; puis la
    // fermeture. Inscrite avant que la fenêtre s'ouvre, qui ne lui annonce que ce qu'elle attend.
    std::vector<fl::panel::Wish> wishes;
    for (int k = 0; k < p.reactionCount; ++k) {
        const Reaction& r = p.reactions[k];
        const int kind = runtimeKind(r);
        const std::string id = r.element == kWindow ? std::string() : (r.kind == UI_EVENT_CHANGE ? "" : "#") + std::string(p.elements[r.element - 1].id);
        if (kind == fl::panel::kEventNone || (r.element == kWindow && r.kind == UI_EVENT_CLOSE)) continue;   // la sienne est dite à part
        if (std::any_of(wishes.begin(), wishes.end(), [&](const fl::panel::Wish& w) { return w.kind == kind && w.id == id; })) continue;
        wishes.push_back({static_cast<int>(rows.size()), kind, id, false, id});
        rows.push_back({r.element, r.kind});
    }
    wishes.push_back({static_cast<int>(rows.size()), fl::panel::kEventClosed, "", false, ""});
    port = std::make_unique<fl::panel::EventPort>(std::move(wishes));
}

// ------------------------------------------------------------------------------------------------------------------
// La fenêtre
// ------------------------------------------------------------------------------------------------------------------

// Rend la fenêtre : le programme n'a plus rien à y faire. Attend qu'elle soit fermée ; l'est-elle déjà, revient aussitôt.
void finish(State& s)
{
    const std::lock_guard<std::mutex> one(s.ending);
    if (std::exchange(s.ended, true)) return;
    if (s.program.window.run) {
        {
            const std::lock_guard<std::mutex> lock(s.mu);
            s.over = true;
        }
        s.changed.notify_all();
        if (s.helper.joinable()) s.helper.join();
    } else if (s.program.window.close) {
        s.program.window.close();
    }
}

// Le programme finit : main a rendu la main, ou exit est appelée. Les objets « static » qu'une fonction a créés depuis l'ouverture
// de la fenêtre sont déjà détruits, qu'elle se montre encore ou non : le runtime d'une IHM n'en a donc aucun qui ait un destructeur.
void atEnd()
{
    State& s = state();
    if (s.opening == Opening::Open) finish(s);
}

// Ouvre la fenêtre, une fois. Faux si elle n'a pas pu s'ouvrir.
bool open(State& s)
{
    if (s.opening == Opening::Open) return true;
    const std::lock_guard<std::mutex> one(s.gate);
    if (s.opening != Opening::None) return s.opening == Opening::Open;
    bool opened = false;
    if (s.program.window.run) {
        s.helper = std::thread([&s] {
            plainLocale();
            s.program.window.run([&s](std::string&) {
                std::unique_lock<std::mutex> lock(s.mu);
                s.ready = 1;
                s.changed.notify_all();
                s.changed.wait(lock, [&s] { return s.over; });
                return 0;
            });
            const std::lock_guard<std::mutex> lock(s.mu);
            if (s.ready == 0) s.ready = -1;
            s.changed.notify_all();
        });
        std::unique_lock<std::mutex> lock(s.mu);
        s.changed.wait(lock, [&s] { return s.ready != 0; });
        opened = s.ready > 0;
        lock.unlock();
        if (!opened) s.helper.join();
    } else if (s.program.window.open) {
        opened = s.program.window.open();
    }
    if (!opened) {
        s.opening = Opening::Refused;
        return false;
    }
    std::atexit(atEnd);
    // Ce qui l'attendait, dans l'ordre ; ce qu'un autre fil y ajoute pendant ce temps vient à la suite.
    for (;;) {
        std::vector<std::function<void()>> now;
        {
            const std::lock_guard<std::mutex> lock(s.mu);
            now.swap(s.pending);
            if (now.empty()) {
                s.opening = Opening::Open;
                break;
            }
        }
        for (const std::function<void()>& act : now) act();
    }
    return true;
}

// Ce que seule une fenêtre ouverte reçoit : fait aussitôt, ou quand elle s'ouvrira.
void withWindow(State& s, std::function<void()> act)
{
    if (s.opening != Opening::Open) {
        const std::lock_guard<std::mutex> lock(s.mu);
        if (s.opening != Opening::Open) {
            if (s.pending.size() >= kPending) s.pending.erase(s.pending.begin(), s.pending.begin() + static_cast<std::ptrdiff_t>(kPending / 2));
            s.pending.push_back(std::move(act));
            return;
        }
    }
    act();
}

// La fenêtre se montre-t-elle, pour une boîte de dialogue ? Elle s'ouvre s'il le faut.
bool shows(State& s) { return open(s) && !s.closed; }

// ------------------------------------------------------------------------------------------------------------------
// Ce qui arrive
// ------------------------------------------------------------------------------------------------------------------

// Le rang d'un article, d'une branche, par son nom ; −1 s'il n'y est pas. Des branches que donne le programme : leur rang dans sa liste.
int rankOf(const Value& v, const std::string& name)
{
    if (v.branches)
        return v.branches->peek([&](const Words& all) {
            const auto at = std::find(all.begin(), all.end(), name);
            return at == all.end() ? -1 : static_cast<int>(at - all.begin());
        });
    for (int k = 0; k < v.e->count; ++k)
        if (name == v.e->names[k]) return k;
    return -1;
}
// … et son nom par son rang ; vide hors de la liste.
std::string nameOf(const Value& v, int rank)
{
    if (v.branches)
        return v.branches->peek([&](const Words& all) { return rank >= 0 && static_cast<std::size_t>(rank) < all.size() ? all[static_cast<std::size_t>(rank)] : std::string(); });
    return rank >= 0 && rank < v.e->count ? std::string(v.e->names[rank]) : std::string();
}

// Une valeur telle qu'un événement la porte.
struct Seen {
    double number = 0;
    std::string text;
    int item = -1;
};
Seen seen(const Value& v, const std::string& json)
{
    Seen out;
    switch (v.e->kind) {
        case Kind::Bool:
            out.number = event_value<bool>(json) ? 1 : 0;
            out.text = out.number != 0 ? "1" : "0";
            break;
        case Kind::Real:
        case Kind::Chart:
            out.number = event_value<double>(json);
            out.text = textOf(out.number);
            break;
        case Kind::Integer:
            out.number = event_value<std::int32_t>(json);
            out.text = textOf(out.number);
            break;
        case Kind::Choice:
        case Kind::Page:
            out.item = event_value<std::int32_t>(json);
            out.number = out.item;
            out.text = nameOf(v, out.item);
            break;
        case Kind::Article:
        case Kind::Branch:
            out.text = event_value<std::string>(json);
            out.item = rankOf(v, out.text);
            out.number = out.item;
            break;
        case Kind::Text:
            out.text = event_value<std::string>(json);
            out.number = numberOf(out.text);
            break;
        default: break;   // un tableau, une image : ils se relisent par leurs fonctions
    }
    return out;
}

// Une case d'un tableur, telle qu'elle est à présent.
Seen cellSeen(const Value& v, int row, int col)
{
    Seen out;
    if (row < 0 || col < 0) return out;
    const auto r = static_cast<std::size_t>(row);
    const auto c = static_cast<std::size_t>(col);
    if (v.e->kind == Kind::Grid) {
        out.number = v.as<Curves>().peek([&](const Curves& t) { return r < t.size() && c < t[r].size() ? t[r][c] : 0.0; });
        out.text = textOf(out.number);
    } else if (v.e->kind == Kind::Cells) {
        out.text = v.as<Cells>().peek([&](const Cells& t) { return r < t.size() && c < t[r].size() ? t[r][c] : std::string(); });
        out.number = numberOf(out.text);
    }
    return out;
}

int millisecondsOf(Clock::time_point at) { return static_cast<int>(std::chrono::duration_cast<std::chrono::milliseconds>(at - kBorn).count()); }

UiEvent eventOf(int element, int kind, Clock::time_point at)
{
    UiEvent e = UiEvent();
    e.element = element;
    e.kind = kind;
    e.text = e.old_text = e.key = e.name = "";
    e.item = e.row = e.col = -1;
    e.time = millisecondsOf(at);
    return e;
}

// Appelle les fonctions de cet événement, dans l'ordre de la table : celle d'un article de menu avant celle de sa barre.
void call(State& s, const UiEvent& e)
{
    for (int k = 0; k < s.program.reactionCount; ++k) {
        const Reaction& r = s.program.reactions[k];
        if (r.element != e.element || r.kind != e.kind || (r.item >= 0 && r.item != e.item)) continue;
        if (r.call) r.call(&e);
        else tell(s, std::string("aucune source du projet ne définit la fonction « ") + r.name + " », que votre IHM appelle : écrivez « void " + r.name + "(const UiEvent *event) ».");
    }
}

void dispatch(State& s, const fl::panel::Event& event)
{
    // Quand vos fonctions ont fini, un bouton armé retombe — même si l'une d'elles a levé une exception.
    struct Taken {
        fl::panel::Slot* slot;
        ~Taken()
        {
            if (slot) slot->taken();
        }
    } const taken{event.slot};
    if (event.frame < 0 || static_cast<std::size_t>(event.frame) >= s.rows.size()) return;
    const Row row = s.rows[static_cast<std::size_t>(event.frame)];
    const Value* const v = row.element > 0 ? &s.values[static_cast<std::size_t>(row.element) - 1] : nullptr;
    UiEvent e = eventOf(row.element, row.kind, event.at);
    Seen now;
    Seen before;
    if (v && row.kind == UI_EVENT_CHANGE) {
        now = seen(*v, event.value);
        before = seen(*v, event.before);
    } else if (v && (row.kind == UI_EVENT_CELL || row.kind == UI_EVENT_PICK)) {
        now = cellSeen(*v, event.row, event.col);
    } else if (v && event.shown) {
        now = seen(*v, *event.shown);
    }
    if (v && (row.kind == UI_EVENT_OPEN || row.kind == UI_EVENT_FOLD)) now.item = rankOf(*v, event.name);
    const std::string key = keyOf(event.key);
    e.value = now.number;
    e.text = now.text.c_str();
    e.item = now.item;
    e.old_value = before.number;
    e.old_text = before.text.c_str();
    e.x = event.x;
    e.y = event.y;
    e.row = event.row;
    e.col = event.col;
    e.key = key.c_str();
    e.name = event.name.c_str();
    call(s, e);
}

// Faut-il finir ? La fenêtre est fermée, ou ui_quit est demandé.
bool over(State& s)
{
    if (s.closed) return true;
    const std::lock_guard<std::mutex> lock(s.mu);
    return s.quit;
}
// ui_quit est demandé : il est appris, une fois, avec son code.
bool quits(State& s, int& code)
{
    const std::lock_guard<std::mutex> lock(s.mu);
    if (!s.quit) return false;
    s.quit = false;
    code = s.code;
    return true;
}

// L'utilisateur a fermé la fenêtre. Le programme le sait : elle ne compte plus ses dix secondes.
void shut(State& s, Clock::time_point at)
{
    if (s.closed.exchange(true)) return;
    finish(s);
    call(s, eventOf(kWindow, UI_EVENT_CLOSE, at));
}

// Les minuteries dues, une fois chacune. Une qui a pris du retard ne le rattrape pas.
void fire(State& s)
{
    const Clock::time_point now = Clock::now();
    std::vector<Timer> due;
    {
        const std::lock_guard<std::mutex> lock(s.mu);
        for (Timer& t : s.timers) {
            if (t.running || now < t.next) continue;
            t.next += t.period;
            if (t.next <= now) t.next = now + t.period;
            due.push_back(t);
        }
    }
    const auto running = [&s](int id, bool runs) {
        const std::lock_guard<std::mutex> lock(s.mu);
        for (Timer& t : s.timers) {
            if (t.id != id) continue;
            t.running = runs;
            return true;
        }
        return false;   // arrêtée entre-temps, par une autre
    };
    for (const Timer& t : due) {
        if (over(s)) return;
        if (!running(t.id, true)) continue;
        const std::shared_ptr<void> done(nullptr, [&](void*) { running(t.id, false); });   // même si elle lève une exception
        UiEvent e = eventOf(kWindow, UI_EVENT_TIMER, now);
        e.item = t.id;
        t.call(&e);
    }
}

// Prend l'événement suivant et appelle vos fonctions ; attend au plus ce nombre de millisecondes, et moins si une minuterie est due
// avant. Faux : rien n'est venu.
bool take(State& s, long long milliseconds)
{
    long long wait = (std::min)(milliseconds, kSlice);
    if (wait > 0) {
        const Clock::time_point now = Clock::now();
        const std::lock_guard<std::mutex> lock(s.mu);
        for (const Timer& t : s.timers)
            if (!t.running) wait = (std::min)(wait, (std::max)(0LL, static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(t.next - now + std::chrono::microseconds(999)).count())));
    }
    fl::panel::Event event;
    const int kind = s.port->wait(wait, event);
    if (kind == fl::panel::kEventClosed) shut(s, event.at);
    else if (kind == fl::panel::kEventValue || fl::panel::isGesture(kind)) dispatch(s, event);
    else return false;
    return true;
}

// Le tour de qui exécute l'IHM, et combien de fois il l'a.
class Level {
public:
    explicit Level(State& s) : s_(s) { ++s_.level; }
    ~Level() { --s_.level; }
    Level(const Level&) = delete;
    Level& operator=(const Level&) = delete;

private:
    State& s_;
};

// ui_process, ui_wait : ce qui est arrivé, puis ce qui arrive pendant ce temps. Faux : il faut finir.
bool pump(long long milliseconds)
{
    State& s = state();
    if (!open(s)) return false;
    const Clock::time_point until = Clock::now() + std::chrono::milliseconds(milliseconds);
    const auto left = [&until] { return static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(until - Clock::now() + std::chrono::microseconds(999)).count()); };
    std::unique_lock<std::recursive_mutex> turn(s.turn, std::try_to_lock);
    if (!turn.owns_lock()) {
        // Un autre fil exécute l'IHM : c'est lui qui appelle vos fonctions.
        for (long long rest = left(); rest > 0 && !over(s); rest = left()) std::this_thread::sleep_for(std::chrono::milliseconds((std::min)(rest, kSlice)));
        return !over(s);
    }
    const Level level(s);
    fire(s);
    // Sans attente, ce que la file peut contenir, au plus : vos fonctions finissent par rendre la main même si l'utilisateur ne lâche
    // pas une glissière.
    for (std::size_t most = fl::panel::kEventQueue; !over(s);) {
        const long long rest = left();
        const bool came = take(s, (std::max)(0LL, rest));
        if (rest > 0) fire(s);
        else if (!came || --most == 0) break;
    }
    if (!over(s)) return true;
    // ui_quit est pour celui qui exécute l'IHM le premier : une boucle dans une de vos fonctions finit, puis la sienne.
    int code = 0;
    if (s.level == 1) quits(s, code);
    return false;
}

// ------------------------------------------------------------------------------------------------------------------
// Les valeurs
// ------------------------------------------------------------------------------------------------------------------

// Garde un texte rendu au programme : trente-deux par fil, le plus ancien laisse sa place.
const char* keep(std::string text)
{
    struct Kept {
        std::vector<std::string> ring = std::vector<std::string>(kKept);
        std::size_t next = 0;
    };
    Kept& kept = per_thread<Kept>();
    std::string& place = kept.ring[kept.next];
    kept.next = (kept.next + 1) % kKept;
    place = std::move(text);
    return place.c_str();
}

// Le texte d'un décor, d'un bouton : son réglage « text ».
Property<std::string>& caption(const Value& v)
{
    const auto designed = v.settings.find("text");
    return property<std::string>((v.target() + ".text").c_str(), v.e->constant, designed != v.settings.end() && designed->second.kind == JsonKind::String ? designed->second.text : std::string());
}

// Un point de plus d'un graphe déroulant. Avant que la fenêtre s'ouvre, il l'attend : elle le tracera.
void point(State& s, const Value& v, std::size_t curve, double value)
{
    PanelValue<double>* const slot = v.curves[curve];
    if (s.opening != Opening::Open) *slot = value;
    withWindow(s, [slot, value] { *slot = value; });
}

// Le rang d'une courbe, tel qu'on peut le demander : un graphe les fait naître à mesure.
bool curveFits(State& s, const char* function, const Value& v, int curve)
{
    const int most = v.e->kind == Kind::Chart ? v.e->curves : 1000;
    if (curve >= 0 && curve < most) return true;
    misuse(s, function, v, v.e->kind == Kind::Chart ? "a " + std::to_string(most) + (most > 1 ? " courbes" : " courbe") + ", à partir de 0 : il n'a pas la courbe " + std::to_string(curve)
                                                    : "n'a pas de courbe " + std::to_string(curve));
    return false;
}

// Des nombres donnés par le programme ; un pointeur nul n'en donne aucun.
Reals realsOf(const double* values, int count) { return values && count > 0 ? Reals(values, values + count) : Reals(); }

// Range une courbe à sa place ; les courbes vides de la fin s'en vont.
template <typename Curve>
void place(std::vector<Curve>& all, int curve, Curve one)
{
    const auto at = static_cast<std::size_t>(curve);
    if (all.size() <= at) all.resize(at + 1);
    all[at] = std::move(one);
    while (!all.empty() && all.back().empty()) all.pop_back();
}

// Un tableur garde ses lignes à la même longueur, et s'agrandit pour la case qu'on y écrit.
template <typename Cell>
void widen(std::vector<std::vector<Cell>>& table, std::size_t rows, std::size_t cols)
{
    for (const std::vector<Cell>& line : table) cols = (std::max)(cols, line.size());
    if (table.size() < rows) table.resize(rows);
    for (std::vector<Cell>& line : table)
        if (line.size() < cols) line.resize(cols);
}
template <typename Cell>
int longest(const std::vector<std::vector<Cell>>& table)
{
    std::size_t cols = 0;
    for (const std::vector<Cell>& line : table) cols = (std::max)(cols, line.size());
    return static_cast<int>(cols);
}

int rowsOf(const Value& v)
{
    switch (v.e->kind) {
        case Kind::Curves:
        case Kind::Grid: return v.as<Curves>().peek([](const Curves& t) { return static_cast<int>(t.size()); });
        case Kind::Points: return v.as<Dots>().peek([](const Dots& t) { return static_cast<int>(t.size()); });
        case Kind::Cells: return v.as<Cells>().peek([](const Cells& t) { return static_cast<int>(t.size()); });
        case Kind::Texts: return v.as<Words>().peek([](const Words& t) { return static_cast<int>(t.size()); });
        case Kind::Reals: return v.as<Reals>().peek([](const Reals& t) { return static_cast<int>(t.size()); });
        case Kind::Text: return static_cast<int>(linesOf(v.as<std::string>().get()).size());
        default: return -1;
    }
}

bool cellFits(State& s, const char* function, const Value& v, int row, int col)
{
    const bool table = v.e->kind == Kind::Grid || v.e->kind == Kind::Cells;
    const bool list = v.e->kind == Kind::Texts || v.e->kind == Kind::Reals;
    if (!table && !list) {
        misuse(s, function, v, "n'a pas de cases");
        return false;
    }
    if (row < 0 || col < 0 || row >= kMostRows || col >= (list ? 1 : kMostCols) || (static_cast<long long>(row) + 1) * (static_cast<long long>(col) + 1) > kMostCells) {
        misuse(s, function, v, "n'a pas de case (" + std::to_string(row) + ", " + std::to_string(col) + ")");
        return false;
    }
    return true;
}

// Écrit une case : un nombre, ou un texte.
void writeCell(const char* function, int element, int row, int col, const double* number, const std::string& text)
{
    State& s = state();
    const Value* const v = find(s, function, element);
    if (!v || !cellFits(s, function, *v, row, col)) return;
    const auto r = static_cast<std::size_t>(row);
    const auto c = static_cast<std::size_t>(col);
    const double asNumber = number ? *number : numberOf(text);
    const std::string asText = number ? textOf(*number) : text;
    switch (v->e->kind) {
        case Kind::Grid:
            v->as<Curves>().edit([&](Curves& t) {
                widen(t, r + 1, c + 1);
                t[r][c] = asNumber;
            });
            break;
        case Kind::Cells:
            v->as<Cells>().edit([&](Cells& t) {
                widen(t, r + 1, c + 1);
                t[r][c] = asText;
            });
            break;
        case Kind::Reals:
            v->as<Reals>().edit([&](Reals& t) {
                if (t.size() <= r) t.resize(r + 1);
                t[r] = asNumber;
            });
            break;
        default:
            v->as<Words>().edit([&](Words& t) {
                if (t.size() <= r) t.resize(r + 1);
                t[r] = asText;
            });
    }
}

// Lit une case, en nombre et en texte ; hors du tableau : zéro, le texte vide.
Seen readCell(const char* function, int element, int row, int col)
{
    State& s = state();
    const Value* const v = find(s, function, element);
    Seen out;
    if (!v) return out;
    if (v->e->kind == Kind::Grid || v->e->kind == Kind::Cells) return cellSeen(*v, row, col);
    if (v->e->kind != Kind::Reals && v->e->kind != Kind::Texts) {
        misuse(s, function, *v, "n'a pas de cases");
        return out;
    }
    if (row < 0 || col != 0) return out;
    const auto r = static_cast<std::size_t>(row);
    if (v->e->kind == Kind::Reals) {
        out.number = v->as<Reals>().peek([&](const Reals& t) { return r < t.size() ? t[r] : 0.0; });
        out.text = textOf(out.number);
    } else {
        out.text = v->as<Words>().peek([&](const Words& t) { return r < t.size() ? t[r] : std::string(); });
        out.number = numberOf(out.text);
    }
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// Les réglages
// ------------------------------------------------------------------------------------------------------------------

// Le réglage de ce numéro, si cet élément l'a ; nul sinon, et c'est dit.
const Setting* settingOf(State& s, const char* function, const Value& v, int prop)
{
    if (prop < 1 || prop > s.program.settingCount) {
        misuse(s, function, v, "n'a pas de réglage de numéro " + std::to_string(prop) + " : nommez-le par sa constante, UI_PROP_…");
        return nullptr;
    }
    const Setting& setting = s.program.settings[prop - 1];
    if (v.has(setting.key)) return &setting;
    misuse(s, function, v, std::string("n'a pas le réglage ") + setting.constant);
    return nullptr;
}

const JsonValue& designed(const Value& v, const Setting& setting) { return v.settings.at(setting.key); }

Property<std::int32_t>& intSetting(const Value& v, const Setting& setting)
{
    const JsonValue& j = designed(v, setting);
    return property<std::int32_t>((v.target() + "." + setting.key).c_str(), setting.constant, j.kind == JsonKind::Number ? wholeOf(j.number) : -1);
}
Property<double>& numberSetting(const Value& v, const Setting& setting)
{
    const JsonValue& j = designed(v, setting);
    return property<double>((v.target() + "." + setting.key).c_str(), setting.constant, j.kind == JsonKind::Number ? j.number : std::numeric_limits<double>::quiet_NaN());
}
Property<bool>& boolSetting(const Value& v, const Setting& setting)
{
    const JsonValue& j = designed(v, setting);
    return property<bool>((v.target() + "." + setting.key).c_str(), setting.constant, j.kind == JsonKind::Bool && j.boolean);
}
Property<std::string>& textSetting(const Value& v, const Setting& setting)
{
    const JsonValue& j = designed(v, setting);
    return property<std::string>((v.target() + "." + setting.key).c_str(), setting.constant, j.kind == JsonKind::String ? j.text : std::string());
}

bool known(const Setting& setting, const std::string& word)
{
    for (int k = 0; k < setting.count; ++k)
        if (word == setting.values[k]) return true;
    return false;
}

// Écrit un réglage : un nombre, ou un texte ; un texte vide rend à un nombre son réglage automatique.
void writeSetting(const char* function, int element, int prop, const double* number, const std::string& text)
{
    State& s = state();
    const Value* const v = find(s, function, element);
    const Setting* const setting = v ? settingOf(s, function, *v, prop) : nullptr;
    if (!setting) return;
    if (!setting->writable) {
        misuse(s, function, *v, std::string("ne change plus de ") + setting->constant + " une fois la fenêtre dessinée : ce réglage se fait dans l'éditeur");
        return;
    }
    const auto asNumber = [&] { return number ? *number : text.empty() ? std::numeric_limits<double>::quiet_NaN() : numberOf(text); };
    switch (setting->type) {
        case Setting::Type::Int: {
            const double x = asNumber();
            intSetting(*v, *setting).set(property_int(std::isnan(x) ? -1 : wholeOf(x), setting->low, setting->high));
            break;
        }
        case Setting::Type::Number: numberSetting(*v, *setting).set(setting->above ? property_above(asNumber(), setting->floor) : property_number(asNumber())); break;
        case Setting::Type::Bool: boolSetting(*v, *setting).set(number ? *number != 0 : truthOf(text)); break;
        case Setting::Type::Text: textSetting(*v, *setting).set(number ? textOf(*number) : text); break;
        case Setting::Type::Choice:
            if (!number && (text.empty() || known(*setting, text))) {
                textSetting(*v, *setting).set(text);
            } else {
                std::string all;
                for (int k = 0; k < setting->count; ++k) all += std::string(k ? ", " : "") + "\"" + setting->values[k] + "\"";
                misuse(s, function, *v, std::string("attend de ") + setting->constant + " un de ces mots : " + all);
            }
            break;
        case Setting::Type::Color: {
            std::string colour = text;
            if (number) {
                // 0xC00000 : rouge, vert, bleu, comme on l'écrit.
                char buf[16];
                std::snprintf(buf, sizeof buf, "#%06x", static_cast<unsigned>(wholeOf(*number)) & 0xFFFFFFu);
                colour = buf;
            }
            if (!colour.empty() && !known(*setting, colour) && property_color(colour, {}).empty())
                misuse(s, function, *v, std::string("attend de ") + setting->constant + " une couleur, \"#c00000\" ou l'un des noms de l'éditeur : « " + colour + " » n'en est pas une");
            else textSetting(*v, *setting).set(colour);
            break;
        }
    }
}

// Lit un réglage, en nombre ou en texte.
Seen readSetting(const char* function, int element, int prop)
{
    State& s = state();
    const Value* const v = find(s, function, element);
    const Setting* const setting = v ? settingOf(s, function, *v, prop) : nullptr;
    Seen out;
    if (!setting) return out;
    switch (setting->type) {
        case Setting::Type::Int: {
            const std::int32_t x = intSetting(*v, *setting).get();
            out.number = x;
            if (x >= 0) out.text = std::to_string(x);
            break;
        }
        case Setting::Type::Number:
            out.number = numberSetting(*v, *setting).get();
            if (!std::isnan(out.number)) out.text = textOf(out.number);
            break;
        case Setting::Type::Bool:
            out.number = boolSetting(*v, *setting).get() ? 1 : 0;
            out.text = out.number != 0 ? "1" : "0";
            break;
        case Setting::Type::Color:
            out.text = textSetting(*v, *setting).get();
            out.number = -1;
            if (!property_color(out.text, {}).empty()) {
                std::string digits = out.text.substr(1);
                if (digits.size() == 3) digits = {digits[0], digits[0], digits[1], digits[1], digits[2], digits[2]};
                out.number = static_cast<double>(std::strtoul(digits.c_str(), nullptr, 16));
            }
            break;
        default:
            out.text = textSetting(*v, *setting).get();
            out.number = numberOf(out.text);
    }
    return out;
}

// Un réglage booléen que toute sorte d'élément a, ou presque : « dimmed », « invisible ».
void writeFlag(State& s, const char* function, const Value& v, const char* key, bool on)
{
    for (int k = 0; k < s.program.settingCount; ++k) {
        const Setting& setting = s.program.settings[k];
        if (std::string(setting.key) != key) continue;
        if (v.has(key)) boolSetting(v, setting).set(on);
        else misuse(s, function, v, "ne se cache pas et ne se grise pas");
        return;
    }
}

bool isPopup(const Value& v) { return std::string(v.e->form) == "popup"; }

// ------------------------------------------------------------------------------------------------------------------
// Les boîtes de dialogue
// ------------------------------------------------------------------------------------------------------------------

// Sans fenêtre : le message va sur la sortie d'erreur ; un programme Windows sans console le montre dans une boîte du système.
void box(const std::string& title, const std::string& text, bool error)
{
    std::fflush(stdout);
    std::fprintf(stderr, "%s%s%s\n", title.c_str(), title.empty() ? "" : " : ", text.c_str());
    std::fflush(stderr);
#if defined(_WIN32)
    const HANDLE errors = GetStdHandle(STD_ERROR_HANDLE);
    if (GetConsoleWindow() == nullptr && (errors == nullptr || errors == INVALID_HANDLE_VALUE)) {
        const auto wide = [](const std::string& t) {
            std::wstring out(static_cast<std::size_t>((std::max)(0, MultiByteToWideChar(CP_UTF8, 0, t.data(), static_cast<int>(t.size()), nullptr, 0))), L'\0');
            if (!out.empty()) MultiByteToWideChar(CP_UTF8, 0, t.data(), static_cast<int>(t.size()), &out[0], static_cast<int>(out.size()));
            return out;
        };
        MessageBoxW(nullptr, wide(text).c_str(), wide(title).c_str(), MB_OK | (error ? MB_ICONERROR : MB_ICONINFORMATION));
    }
#else
    (void)error;
#endif
}

fl::panel::Dialog dialogOf(const char* kind, const char* title, const char* text)
{
    fl::panel::Dialog d;
    d.kind = kind;
    d.title = given(title);
    d.text = given(text);
    return d;
}

}  // namespace
}  // namespace flrt::ui

// ------------------------------------------------------------------------------------------------------------------
// Les fonctions de ui.h
// ------------------------------------------------------------------------------------------------------------------

using namespace flrt::ui;

int ui_open(void)
{
    State& s = state();
    return open(s) && !s.closed ? 1 : 0;
}

int ui_run(void)
{
    State& s = state();
    if (!open(s)) return 3;
    const std::lock_guard<std::recursive_mutex> turn(s.turn);
    const Level level(s);
    for (;;) {
        int code = 0;
        if (quits(s, code)) return code;
        if (s.closed) return 0;
        fire(s);
        if (!over(s)) take(s, kSlice);
    }
}

void ui_quit(int code)
{
    State& s = state();
    const std::lock_guard<std::mutex> lock(s.mu);
    s.quit = true;
    s.code = code;
}

int ui_process(void) { return pump(0) ? 1 : 0; }
int ui_wait(int milliseconds) { return pump((std::max)(0, milliseconds)) ? 1 : 0; }

void ui_close(void)
{
    State& s = state();
    if (s.opening != Opening::Open || s.closed.exchange(true)) return;
    fl::panel::closeWindow();
    finish(s);
}

int ui_every(int milliseconds, UiFunction function)
{
    State& s = state();
    if (!function) {
        tell(s, "ui_every : la fonction à appeler est nulle.");
        return 0;
    }
    const std::lock_guard<std::mutex> lock(s.mu);
    Timer t;
    t.id = ++s.lastTimer;
    t.period = std::chrono::milliseconds((std::max)(1, milliseconds));
    t.next = Clock::now() + t.period;
    t.call = function;
    s.timers.push_back(t);
    return t.id;
}

void ui_stop_timer(int timer)
{
    State& s = state();
    const std::lock_guard<std::mutex> lock(s.mu);
    s.timers.erase(std::remove_if(s.timers.begin(), s.timers.end(), [&](const Timer& t) { return t.id == timer; }), s.timers.end());
}

double ui_get(int element)
{
    State& s = state();
    const Value* const v = find(s, "ui_get", element);
    if (!v) return 0;
    switch (v->e->kind) {
        case Kind::Bool: return v->as<bool>().get() ? 1 : 0;
        case Kind::Real:
        case Kind::Chart: return v->as<double>().get();
        case Kind::Integer:
        case Kind::Choice:
        case Kind::Page: return v->as<std::int32_t>().get();
        case Kind::Article:
        case Kind::Branch: return rankOf(*v, v->as<std::string>().get());
        case Kind::Text: return numberOf(v->as<std::string>().get());
        case Kind::None:
            if (v->has("text")) return numberOf(caption(*v).get());
            misuse(s, "ui_get", *v, "n'a pas de valeur");
            return 0;
        default: misuse(s, "ui_get", *v, "porte plusieurs valeurs : lisez-les par ui_get_array, ou ui_get_cell"); return 0;
    }
}

int ui_get_int(int element) { return wholeOf(ui_get(element)); }

const char* ui_get_text(int element)
{
    State& s = state();
    const Value* const v = find(s, "ui_get_text", element);
    if (!v) return "";
    switch (v->e->kind) {
        case Kind::Bool: return keep(v->has("text") ? caption(*v).get() : v->as<bool>().get() ? std::string("1") : std::string("0"));
        case Kind::Real:
        case Kind::Chart:
        case Kind::Integer: return keep(textOf(ui_get(element)));
        case Kind::Choice:
        case Kind::Page: return keep(nameOf(*v, v->as<std::int32_t>().get()));
        case Kind::Article:
        case Kind::Branch:
        case Kind::Text: return keep(v->as<std::string>().get());
        case Kind::Texts: return keep(joined(v->as<Words>().get()));
        case Kind::None:
            if (v->has("text")) return keep(caption(*v).get());
            misuse(s, "ui_get_text", *v, "n'a pas de texte");
            return "";
        default: misuse(s, "ui_get_text", *v, "porte plusieurs valeurs : lisez-les par ui_get_array, ou ui_get_cell_text"); return "";
    }
}

void ui_set(int element, double value)
{
    State& s = state();
    const Value* const v = find(s, "ui_set", element);
    if (!v) return;
    const std::int32_t whole = wholeOf(value);
    switch (v->e->kind) {
        case Kind::Bool: v->as<bool>() = value != 0; break;
        case Kind::Real: v->as<double>() = value; break;
        case Kind::Chart: point(s, *v, 0, value); break;
        case Kind::Integer: v->as<std::int32_t>() = whole; break;
        case Kind::Choice:
        case Kind::Page:
            if (whole >= 0 && whole < v->e->count) v->as<std::int32_t>() = whole;
            else misuse(s, "ui_set", *v, "n'a pas de rang " + std::to_string(whole) + (v->e->count ? " : ils vont de 0 à " + std::to_string(v->e->count - 1) : " : sa liste est vide"));
            break;
        case Kind::Article:
        case Kind::Branch: v->as<std::string>() = nameOf(*v, whole); break;
        case Kind::Text: v->as<std::string>() = textOf(value); break;
        case Kind::None:
            if (v->has("text")) caption(*v).set(textOf(value));
            else misuse(s, "ui_set", *v, "n'a pas de valeur");
            break;
        default: misuse(s, "ui_set", *v, "porte plusieurs valeurs : écrivez-les par ui_set_array, ui_set_curve ou ui_set_cell");
    }
}

void ui_set_text(int element, const char* text)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_text", element);
    if (!v) return;
    const std::string said = given(text);
    switch (v->e->kind) {
        case Kind::Bool:
            if (v->has("text")) caption(*v).set(said);
            else v->as<bool>() = truthOf(said);
            break;
        case Kind::Real:
        case Kind::Chart:
        case Kind::Integer: ui_set(element, numberOf(said)); break;
        case Kind::Choice:
        case Kind::Page:
            if (const int rank = rankOf(*v, said); rank >= 0) v->as<std::int32_t>() = rank;
            else misuse(s, "ui_set_text", *v, "n'a pas « " + said + " » parmi " + (v->e->kind == Kind::Page ? "ses onglets" : "ses choix"));
            break;
        case Kind::Article:
        case Kind::Branch:
        case Kind::Text: v->as<std::string>() = said; break;
        case Kind::Texts: v->as<Words>() = linesOf(said); break;
        case Kind::None:
            if (v->has("text")) caption(*v).set(said);
            else misuse(s, "ui_set_text", *v, "n'a pas de texte");
            break;
        default: misuse(s, "ui_set_text", *v, "porte plusieurs valeurs : écrivez-les par ui_set_array, ui_set_curve ou ui_set_cell_text");
    }
}

void ui_set_array(int element, const double* values, int count)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_array", element);
    if (!v) return;
    const Reals given = realsOf(values, count);
    switch (v->e->kind) {
        case Kind::Reals: v->as<Reals>() = given; break;
        case Kind::Texts: {
            Words lines;
            for (const double x : given) lines.push_back(textOf(x));
            v->as<Words>() = std::move(lines);
            break;
        }
        case Kind::Curves: v->as<Curves>() = given.empty() ? Curves() : Curves{given}; break;
        case Kind::Chart:
            for (std::size_t k = 0; k < given.size() && k < v->curves.size(); ++k) point(s, *v, k, given[k]);
            if (given.size() > v->curves.size()) curveFits(s, "ui_set_array", *v, static_cast<int>(v->curves.size()));
            break;
        case Kind::Points: misuse(s, "ui_set_array", *v, "attend des abscisses et des ordonnées : ui_set_xy"); break;
        case Kind::Grid:
        case Kind::Cells: misuse(s, "ui_set_array", *v, "attend des lignes et des colonnes : ui_set_table"); break;
        default: misuse(s, "ui_set_array", *v, "ne porte pas un tableau");
    }
}

int ui_get_array(int element, double* values, int count)
{
    State& s = state();
    const Value* const v = find(s, "ui_get_array", element);
    if (!v) return 0;
    Reals all;
    switch (v->e->kind) {
        case Kind::Reals: all = v->as<Reals>().get(); break;
        case Kind::Texts:
            for (const std::string& line : v->as<Words>().get()) all.push_back(numberOf(line));
            break;
        case Kind::Curves: all = v->as<Curves>().peek([](const Curves& t) { return t.empty() ? Reals() : t.front(); }); break;
        case Kind::Chart:
            for (const flrt::PanelValue<double>* curve : v->curves) all.push_back(curve->get());
            break;
        case Kind::Grid:
        case Kind::Cells: misuse(s, "ui_get_array", *v, "a des lignes et des colonnes : lisez-les par ui_get_cell"); break;
        default: misuse(s, "ui_get_array", *v, "ne porte pas un tableau");
    }
    if (values)
        for (std::size_t k = 0; k < all.size() && static_cast<long long>(k) < count; ++k) values[k] = all[k];
    return static_cast<int>(all.size());
}

void ui_set_curve(int element, int curve, const double* y, int count)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_curve", element);
    if (!v) return;
    if (v->e->kind == Kind::Chart) {
        if (!curveFits(s, "ui_set_curve", *v, curve)) return;
        for (const double x : realsOf(y, count)) point(s, *v, static_cast<std::size_t>(curve), x);
    } else if (v->e->kind == Kind::Curves) {
        if (!curveFits(s, "ui_set_curve", *v, curve)) return;
        v->as<Curves>().edit([&](Curves& all) { place(all, curve, realsOf(y, count)); });
    } else {
        misuse(s, "ui_set_curve", *v, v->e->kind == Kind::Points ? "attend des abscisses et des ordonnées : ui_set_xy" : "ne trace pas de courbe");
    }
}

void ui_set_xy(int element, int curve, const double* x, const double* y, int count)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_xy", element);
    if (!v) return;
    if (v->e->kind != Kind::Points) {
        misuse(s, "ui_set_xy", *v, v->e->kind == Kind::Curves ? "n'attend que des ordonnées : ui_set_curve. Un graphe XY prend des abscisses" : "n'est pas un graphe XY");
        return;
    }
    if (!curveFits(s, "ui_set_xy", *v, curve)) return;
    std::vector<flrt::Complex> dots;
    for (int k = 0; x && y && k < count; ++k) dots.emplace_back(x[k], y[k]);
    v->as<Dots>().edit([&](Dots& all) { place(all, curve, std::move(dots)); });
}

void ui_set_items(int element, const char* const* texts, int count)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_items", element);
    if (!v) return;
    Words lines;
    for (int k = 0; texts && k < count; ++k) lines.push_back(given(texts[k]));
    switch (v->e->kind) {
        case Kind::Texts: v->as<Words>() = std::move(lines); break;
        case Kind::Text: v->as<std::string>() = joined(lines); break;
        case Kind::Reals: {
            Reals values;
            for (const std::string& line : lines) values.push_back(numberOf(line));
            v->as<Reals>() = std::move(values);
            break;
        }
        case Kind::Branch:
            if (v->branches) *v->branches = std::move(lines);
            else misuse(s, "ui_set_items", *v, "a ses branches dessinées dans l'éditeur : retirez-les pour les donner d'ici");
            break;
        default: misuse(s, "ui_set_items", *v, "ne montre pas de lignes de texte");
    }
}

void ui_append(int element, const char* text)
{
    State& s = state();
    const Value* const v = find(s, "ui_append", element);
    if (!v) return;
    const std::string line = given(text);
    if (v->e->kind == Kind::Texts) {
        v->as<Words>().edit([&](Words& all) {
            all.push_back(line);
            if (all.size() > kLog) all.erase(all.begin(), all.end() - static_cast<std::ptrdiff_t>(kLog));
        });
    } else if (v->e->kind == Kind::Text) {
        v->as<std::string>().edit([&](std::string& all) {
            if (!all.empty()) all += '\n';
            all += line;
            // Les mille dernières lignes : on compte les fins de ligne depuis la fin.
            std::size_t lines = 1;
            for (std::size_t k = all.size(); k-- > 0;) {
                if (all[k] != '\n' || ++lines <= kLog) continue;
                all.erase(0, k + 1);
                break;
            }
        });
    } else if (v->e->kind == Kind::Reals) {
        v->as<Reals>().edit([&](Reals& all) {
            all.push_back(numberOf(line));
            if (all.size() > kLog) all.erase(all.begin(), all.end() - static_cast<std::ptrdiff_t>(kLog));
        });
    } else {
        misuse(s, "ui_append", *v, "ne montre pas de lignes de texte");
        return;
    }
    withWindow(s, [target = v->target()] { flrt::method_scroll(target.c_str(), -1); });
}

double ui_get_cell(int element, int row, int col) { return readCell("ui_get_cell", element, row, col).number; }
const char* ui_get_cell_text(int element, int row, int col) { return keep(readCell("ui_get_cell_text", element, row, col).text); }
void ui_set_cell(int element, int row, int col, double value) { writeCell("ui_set_cell", element, row, col, &value, std::string()); }
void ui_set_cell_text(int element, int row, int col, const char* text) { writeCell("ui_set_cell_text", element, row, col, nullptr, given(text)); }

void ui_set_table(int element, const double* values, int rows, int cols)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_table", element);
    if (!v) return;
    if (v->e->kind != Kind::Grid && v->e->kind != Kind::Cells) {
        misuse(s, "ui_set_table", *v, "n'est pas un tableur");
        return;
    }
    const bool any = values && rows > 0 && cols > 0;
    if (any && !cellFits(s, "ui_set_table", *v, rows - 1, cols - 1)) return;
    Curves table;
    for (int r = 0; any && r < rows; ++r) table.emplace_back(values + static_cast<std::ptrdiff_t>(r) * cols, values + static_cast<std::ptrdiff_t>(r + 1) * cols);
    if (v->e->kind == Kind::Grid) {
        v->as<Curves>() = std::move(table);
        return;
    }
    Cells texts;
    for (const Reals& line : table) {
        texts.emplace_back();
        for (const double x : line) texts.back().push_back(textOf(x));
    }
    v->as<Cells>() = std::move(texts);
}

int ui_rows(int element)
{
    State& s = state();
    const Value* const v = find(s, "ui_rows", element);
    if (!v) return 0;
    const int rows = rowsOf(*v);
    if (rows < 0) misuse(s, "ui_rows", *v, "n'a pas de lignes");
    return (std::max)(0, rows);
}

int ui_cols(int element)
{
    State& s = state();
    const Value* const v = find(s, "ui_cols", element);
    if (!v) return 0;
    if (v->e->kind == Kind::Grid || v->e->kind == Kind::Curves) return v->as<Curves>().peek([](const Curves& t) { return longest(t); });
    if (v->e->kind == Kind::Cells) return v->as<Cells>().peek([](const Cells& t) { return longest(t); });
    if (rowsOf(*v) >= 0) return 1;
    misuse(s, "ui_cols", *v, "n'a pas de colonnes");
    return 0;
}

void ui_resize(int element, int rows, int cols)
{
    State& s = state();
    const Value* const v = find(s, "ui_resize", element);
    if (!v) return;
    rows = (std::max)(0, rows);
    cols = (std::max)(0, cols);
    const bool list = v->e->kind == Kind::Texts || v->e->kind == Kind::Reals;
    if (!cellFits(s, "ui_resize", *v, (std::max)(0, rows - 1), list ? 0 : (std::max)(0, cols - 1))) return;
    const auto r = static_cast<std::size_t>(rows);
    const auto c = static_cast<std::size_t>(cols);
    const auto resize = [&](auto& table) {
        table.resize(r);
        for (auto& line : table) line.resize(c);
    };
    if (v->e->kind == Kind::Grid) v->as<Curves>().edit(resize);
    else if (v->e->kind == Kind::Cells) v->as<Cells>().edit(resize);
    else if (v->e->kind == Kind::Texts) v->as<Words>().edit([&](Words& all) { all.resize(r); });
    else v->as<Reals>().edit([&](Reals& all) { all.resize(r); });
}

void ui_set_image(int element, const unsigned char* pixels, int width, int height)
{
    State& s = state();
    const Value* const v = find(s, "ui_set_image", element);
    if (!v) return;
    if (v->e->kind != Kind::Picture || !v->slot) {
        misuse(s, "ui_set_image", *v, "ne montre pas d'image que le programme lui donne : posez un afficheur d'image");
        return;
    }
    const bool any = pixels && width > 0 && height > 0;
    if (any && static_cast<long long>(width) * height > 100000000LL) {
        misuse(s, "ui_set_image", *v, "ne montre pas une image de " + std::to_string(width) + " × " + std::to_string(height));
        return;
    }
    s.program.pictures->set(*v->slot, any ? pixels : nullptr, any ? width : 0, any ? height : 0);
}

int ui_load_image(int element, const char* path)
{
    State& s = state();
    const Value* const v = find(s, "ui_load_image", element);
    if (!v) return 0;
    if (v->e->kind != Kind::Picture || !v->slot) {
        misuse(s, "ui_load_image", *v, "ne montre pas d'image que le programme lui donne : posez un afficheur d'image");
        return 0;
    }
    std::string why;
    if (s.program.pictures->load(*v->slot, given(path).c_str(), why)) return 1;
    misuse(s, "ui_load_image", *v, "ne montre pas « " + given(path) + " » : " + why);
    return 0;
}

void ui_set_prop(int element, int prop, double value) { writeSetting("ui_set_prop", element, prop, &value, std::string()); }
void ui_set_prop_text(int element, int prop, const char* text) { writeSetting("ui_set_prop_text", element, prop, nullptr, given(text)); }
double ui_get_prop(int element, int prop) { return readSetting("ui_get_prop", element, prop).number; }
const char* ui_get_prop_text(int element, int prop) { return keep(readSetting("ui_get_prop_text", element, prop).text); }

void ui_show(int element)
{
    State& s = state();
    if (element == kWindow) {
        if (open(s) && !s.closed) fl::panel::raiseWindow();
        return;
    }
    const Value* const v = find(s, "ui_show", element);
    if (!v) return;
    if (isPopup(*v)) {
        flrt::popup_state(v->target().c_str()).set(true);
        withWindow(s, [target = v->target()] { flrt::method_front(target.c_str()); });
    } else {
        writeFlag(s, "ui_show", *v, "invisible", false);
    }
}

void ui_hide(int element)
{
    State& s = state();
    if (element == kWindow) {
        ui_close();
        return;
    }
    const Value* const v = find(s, "ui_hide", element);
    if (!v) return;
    if (isPopup(*v)) flrt::method_close(v->target().c_str());
    else writeFlag(s, "ui_hide", *v, "invisible", true);
}

void ui_enable(int element, int enabled)
{
    State& s = state();
    if (const Value* const v = find(s, "ui_enable", element)) writeFlag(s, "ui_enable", *v, "dimmed", enabled == 0);
}

void ui_focus(int element)
{
    State& s = state();
    if (const Value* const v = find(s, "ui_focus", element)) withWindow(s, [target = v->target()] { flrt::method_focus(target.c_str()); });
}

void ui_front(int element)
{
    State& s = state();
    if (element == kWindow) {
        withWindow(s, [] { flrt::method_front(); });
        return;
    }
    const Value* const v = find(s, "ui_front", element);
    if (!v) return;
    if (isPopup(*v)) withWindow(s, [target = v->target()] { flrt::method_front(target.c_str()); });
    else misuse(s, "ui_front", *v, "n'est pas une fenêtre");
}

void ui_scroll(int element, int line)
{
    State& s = state();
    const Value* const v = find(s, "ui_scroll", element);
    if (!v) return;
    if (rowsOf(*v) < 0 || v->e->kind == Kind::Curves || v->e->kind == Kind::Points) misuse(s, "ui_scroll", *v, "n'a pas de lignes à montrer");
    else withWindow(s, [target = v->target(), line] { flrt::method_scroll(target.c_str(), line); });
}

void ui_clear(int element)
{
    State& s = state();
    const Value* const v = find(s, "ui_clear", element);
    if (!v) return;
    switch (v->e->kind) {
        case Kind::Chart: {
            std::vector<std::string> traced;
            for (const flrt::PanelValue<double>* curve : v->curves) traced.push_back(curve->id);
            withWindow(s, [target = v->target(), traced] { flrt::method_clear(target.c_str(), traced); });
            break;
        }
        case Kind::Curves:
        case Kind::Grid: v->as<Curves>() = Curves(); break;
        case Kind::Points: v->as<Dots>() = Dots(); break;
        case Kind::Cells: v->as<Cells>() = Cells(); break;
        case Kind::Texts: v->as<Words>() = Words(); break;
        case Kind::Reals: v->as<Reals>() = Reals(); break;
        case Kind::Text: v->as<std::string>() = std::string(); break;
        case Kind::Picture: ui_set_image(element, nullptr, 0, 0); break;
        case Kind::Branch:
            if (v->branches) *v->branches = Words();
            else v->as<std::string>() = std::string();
            break;
        default: misuse(s, "ui_clear", *v, "n'a rien à effacer");
    }
}

void ui_reset(int element)
{
    State& s = state();
    std::vector<std::string> ids;
    const auto add = [&ids](const Value& v) {
        if (v.slot) ids.push_back(v.slot->id);
    };
    if (element == kWindow) {
        for (const Value& v : s.values)
            if (v.e->control && v.e->kind != Kind::Page) add(v);
    } else {
        const Value* const v = find(s, "ui_reset", element);
        if (!v) return;
        if (v->e->holds) {
            for (const int* k = v->e->holds; *k > 0; ++k) add(s.values[static_cast<std::size_t>(*k) - 1]);
        } else if (v->slot) {
            add(*v);
        } else {
            misuse(s, "ui_reset", *v, "n'a pas de valeur");
            return;
        }
    }
    fl::panel::resetValues(ids);
}

void ui_show_screen(int screen)
{
    State& s = state();
    if (!s.screen) tell(s, "ui_show_screen : l'IHM n'a pas d'écrans.");
    else if (screen < 0 || screen >= s.program.screenCount) tell(s, "ui_show_screen(" + std::to_string(screen) + ") : l'IHM n'a pas cet écran. Nommez-le par sa constante, UI_SCREEN_….");
    else *s.screen = static_cast<std::int32_t>(screen);
}

int ui_get_screen(void)
{
    State& s = state();
    return s.screen ? s.screen->get() : 0;
}

void ui_message(const char* title, const char* text)
{
    State& s = state();
    fl::panel::Dialog d = dialogOf("message", title, text);
    d.buttons = {"OK"};
    fl::panel::Answer a;
    if (!shows(s) || !fl::panel::ask(d, a)) box(d.title, d.text, false);
}

void ui_error(const char* title, const char* text)
{
    State& s = state();
    fl::panel::Dialog d = dialogOf("popup", title, text);
    d.nature = "error";
    d.buttons = {"OK"};
    d.cancel = true;
    fl::panel::Answer a;
    if (!shows(s) || !fl::panel::ask(d, a)) box(d.title, d.text, true);
}

int ui_confirm(const char* title, const char* text)
{
    State& s = state();
    fl::panel::Dialog d = dialogOf("question", title, text);
    d.buttons = {"Oui", "Non"};
    fl::panel::Answer a;
    return shows(s) && fl::panel::ask(d, a) && a.button == 0 ? 1 : 0;
}

int ui_prompt(const char* title, const char* text, char* buffer, int size)
{
    State& s = state();
    if (!buffer || size < 1) {
        tell(s, "ui_prompt : il lui faut un tampon où écrire la réponse, et sa taille.");
        return 0;
    }
    fl::panel::Dialog d = dialogOf("input", title, text);
    buffer[size - 1] = '\0';
    d.value = buffer;
    d.buttons = {"Valider", "Annuler"};
    d.cancel = true;
    fl::panel::Answer a;
    if (!shows(s) || !fl::panel::ask(d, a) || a.button != 0) return 0;
    // Ce qui tient dans le tampon, sans couper un caractère en deux.
    std::size_t n = (std::min)(a.text.size(), static_cast<std::size_t>(size) - 1);
    while (n > 0 && n < a.text.size() && (static_cast<unsigned char>(a.text[n]) & 0xC0u) == 0x80u) --n;
    a.text.copy(buffer, n);
    buffer[n] = '\0';
    return 1;
}

void ui_notify(const char* title, const char* text)
{
    State& s = state();
    fl::panel::Notice notice;
    notice.nature = "info";
    notice.title = given(title);
    notice.text = given(text);
    if (s.closed) return;
    withWindow(s, [notice] { fl::panel::notify(notice); });
}
