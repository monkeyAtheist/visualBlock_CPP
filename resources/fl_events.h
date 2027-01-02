// fl_events.h — la structure d'événements d'un diagramme (après la 0.62) : attendre ce que l'utilisateur fait dans la
// fenêtre du programme, au lieu de scruter ses commandes.
//
// Une structure d'événements a un cadre par événement : « valeur changée » d'une commande, « fenêtre fermée », « délai
// écoulé ». Le code généré lui donne une file (flrt::EventPort), inscrite avant main pour que rien ne lui échappe, et
// prend à chaque passage l'événement suivant (flrt::EventTaken), le temps du cadre qui le traite.
//
// Les événements eux-mêmes viennent de la fenêtre (panel_events.h). Un programme sans fenêtre compile ce fichier comme
// un autre : sa structure reçoit « fenêtre fermée » à sa première attente, si un cadre la traite ; une attente sans
// délai qui ne peut plus rien recevoir lève une erreur de code −20, au lieu d'attendre pour toujours.
//
// Dans une tâche qui a un jeton d'arrêt, l'attente tourne court quand l'arrêt est demandé, comme celles de fl_sync.h :
// c'est alors le cadre « délai écoulé » qui s'exécute, ou aucun si la structure n'en a pas.
//
// Les VI de rappel (format 50 des VI) sont l'autre façon de recevoir les mêmes événements : une commande dit le VI à
// appeler quand l'utilisateur la règle, et le diagramme exécute l'IHM (flrt::run_ui, flrt::process_ui, flrt::quit_ui).
// Ils sont au bas de ce fichier.
#pragma once

#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"
#include "panel_events.h"

namespace flrt {

constexpr int32_t kEventError = -20;   // une structure d'événements attend sans délai, et rien ne peut plus venir

// La file d'une structure, et ce qu'un cadre en attend : { cadre, sorte, identifiant de la commande, ne garder que le
// dernier } ; pour un geste sur un élément (formats 51 et 53 des VI) : { cadre, sorte, cible, faux, ID de l'élément }.
using EventPort = fl::panel::EventPort;
using EventWish = fl::panel::Wish;
constexpr int kEventValue = fl::panel::kEventValue;
constexpr int kEventClosed = fl::panel::kEventClosed;
constexpr int kEventClick = fl::panel::kEventClick;
constexpr int kEventDouble = fl::panel::kEventDouble;
constexpr int kEventKey = fl::panel::kEventKey;
constexpr int kEventFocus = fl::panel::kEventFocus;
constexpr int kEventBlur = fl::panel::kEventBlur;
constexpr int kEventCell = fl::panel::kEventCell;
constexpr int kEventPick = fl::panel::kEventPick;
constexpr int kEventOpen = fl::panel::kEventOpen;
constexpr int kEventFold = fl::panel::kEventFold;
constexpr int kEventShut = fl::panel::kEventShut;

namespace events_detail {
// Le départ de « Compteur (ms) », qui compte depuis son premier appel : il est fait ici, avant main, pour que l'instant d'un
// événement se lise sur le même compteur, même si le diagramme ne l'a encore jamais lu.
inline std::chrono::steady_clock::time_point tick_began()
{
    const int32_t elapsed = tick_ms();
    return std::chrono::steady_clock::now() - std::chrono::milliseconds(elapsed);
}
inline const std::chrono::steady_clock::time_point tick_origin = tick_began();
}  // namespace events_detail

// L'événement qu'une structure prend à sa file, le temps du cadre qui le traite.
class EventTaken {
public:
    // Attend le prochain événement, timeout_ms au plus (négatif : sans délai). Le délai passé, le cadre est
    // timeout_frame (−1 : la structure n'a pas de cadre « délai écoulé », et rien ne s'exécute).
    EventTaken(EventPort& port, int32_t timeout_ms, int timeout_frame, const char* where)
    {
        using steady = std::chrono::steady_clock;
        const StopToken stop = current_stop();
        const bool watched = stop.valid();
        const steady::time_point until = steady::now() + std::chrono::milliseconds(timeout_ms > 0 ? timeout_ms : 0);
        for (;;) {
            long long slice = timeout_ms;
            if (timeout_ms > 0) {
                const long long left = std::chrono::duration_cast<std::chrono::milliseconds>(until - steady::now()).count();
                slice = left > 0 ? left : 0;
            }
            // Un jeton d'arrêt ne sait pas sur quoi sa tâche attend : l'attente se fait alors par tranches de 20 ms.
            if (watched && (slice < 0 || slice > 20)) slice = 20;
            const int kind = port.wait(slice, event_);
            if (kind > fl::panel::kEventTimeout) break;
            const bool stopped = watched && stop.requested();
            if (!stopped && timeout_ms < 0 && (kind == fl::panel::kEventNone || port.stranded()))
                throw Error(kEventError,
                            "cette structure d'événements attend sans délai, et le programme n'a pas de fenêtre : aucun événement ne viendra "
                            "plus. Donnez-lui un délai, ou finissez sa boucle dans un cadre « fenêtre fermée »",
                            where ? where : "");
            if (stopped || (timeout_ms >= 0 && steady::now() >= until)) {
                event_ = fl::panel::Event();
                event_.frame = timeout_frame;
                event_.at = steady::now();
                break;
            }
        }
        stamp();
    }
    // Un événement déjà pris à sa file : celui qu'« Exécuter l'IHM » donne aux VI de rappel de sa commande, le temps
    // qu'ils le traitent.
    explicit EventTaken(fl::panel::Event taken) : event_(std::move(taken)) { stamp(); }
    // Le cadre a fini : la commande de l'événement l'apprend (un bouton armé retombe, comme s'il avait été lu).
    ~EventTaken()
    {
        if (event_.slot) event_.slot->taken();
    }
    EventTaken(const EventTaken&) = delete;
    EventTaken& operator=(const EventTaken&) = delete;

    int frame() const { return event_.frame; }             // le cadre à exécuter ; −1 : aucun
    // Le nom de la commande, l'ID de l'élément ; vide pour « fenêtre fermée », « délai écoulé », et un geste dans la fenêtre.
    const std::string& source() const { return event_.source; }
    const std::string& value() const { return event_.value; }     // sa valeur et celle d'avant, en JSON (flrt::event_value, fl_panel.h)
    const std::string& before() const { return event_.before; }
    // Un geste : ce que vaut la variable que montre l'élément, en JSON ; vide s'il n'en montre pas.
    const std::string& shown() const
    {
        static const std::string none;
        return event_.shown ? *event_.shown : none;
    }
    int32_t time() const { return time_; }                 // l'instant du geste, en millisecondes, comme « Compteur (ms) »
    int32_t x() const { return event_.x; }                 // où est le clic, depuis le coin haut gauche de l'élément, en pixels
    int32_t y() const { return event_.y; }
    const std::string& key() const { return event_.key; }  // la touche : « A », « Entrée », « Ctrl+S »
    // La case d'un tableur : sa ligne et sa colonne, à partir de 0 ; −1 : toute la ligne, toute la colonne, ou trop de cases à la fois.
    int32_t row() const { return event_.row; }
    int32_t col() const { return event_.col; }
    const std::string& name() const { return event_.name; }   // le nom de sa colonne ; celui d'une branche ouverte ou refermée
    // Ce qui est arrivé, en un mot : un même VI de rappel, un même cadre en reçoivent de plusieurs sortes.
    std::string what() const
    {
        switch (event_.kind) {
            case fl::panel::kEventValue: return "changement";
            case fl::panel::kEventClosed: return "fenêtre fermée";
            case fl::panel::kEventClick: return "clic";
            case fl::panel::kEventDouble: return "double clic";
            case fl::panel::kEventKey: return "touche";
            case fl::panel::kEventFocus: return "focus reçu";
            case fl::panel::kEventBlur: return "focus perdu";
            case fl::panel::kEventCell: return "case changée";
            case fl::panel::kEventPick: return "case choisie";
            case fl::panel::kEventOpen: return "branche ouverte";
            case fl::panel::kEventFold: return "branche refermée";
            case fl::panel::kEventShut: return "fenêtre fermée";   // une fenêtre de l'IHM : « source » en est l'ID
            default: return "délai écoulé";
        }
    }

private:
    // L'instant du geste, sur le compteur de « Compteur (ms) ». Il se compte depuis le départ de ce compteur, et non depuis
    // maintenant, dont l'arrondi change d'un événement à l'autre : ceux d'un même geste ont exactement le même.
    void stamp()
    {
        time_ = static_cast<int32_t>(std::chrono::duration_cast<std::chrono::milliseconds>(event_.at - events_detail::tick_origin).count());
    }

    fl::panel::Event event_;
    int32_t time_ = 0;
};

// --- Les VI de rappel (format 50 des VI) -------------------------------------------------------------------------------
//
// Une commande de l'IHM peut dire le VI à appeler quand l'utilisateur la règle (« Au changement », dans sa fiche). Le
// code généré en fait une table (flrt::Callbacks, dans fl_callbacks.cpp), inscrite avant main comme la file d'une
// structure : une ligne par commande, avec la fonction qui appelle ses VI de rappel. La table a sa file, une de plus
// parmi celles des structures d'événements : chacune reçoit son exemplaire de ce que fait l'utilisateur.
//
// Rien n'est appelé tant que le diagramme n'exécute pas l'IHM :
//   « Exécuter l'IHM » (run_ui)              attend les gestes et appelle les VI de rappel, l'un après l'autre, dans le fil
//                                            qui l'exécute ; il rend la main quand « Quitter l'IHM » est demandé, ou
//                                            quand la fenêtre est fermée ;
//   « Traiter les événements » (process_ui)  traite ce qui attend, sans attendre, et dit s'il faut finir ;
//   « Quitter l'IHM » (quit_ui)              se pose n'importe où : dans un VI de rappel, dans une autre tâche.
//
// Un seul fil exécute l'IHM à la fois, et un VI de rappel n'est jamais appelé pendant qu'un autre s'exécute : un second
// « Exécuter l'IHM » attend son tour, et « Traiter les événements » laisse faire celui qui l'a — et celui qui l'attend
// pour exécuter l'IHM : une tâche qui scrute sans relâche ne lui passe pas devant. Dans un VI de rappel, « Traiter les
// événements » ne traite rien — les événements attendent qu'il ait fini — et « Exécuter l'IHM » lève une erreur de
// code −21. Un « Quitter l'IHM » demandé quand personne n'exécute l'IHM attend le prochain qui le fera.
//
// Un programme sans fenêtre compile tout cela comme un autre : « Exécuter l'IHM » y rend la main aussitôt, « fenêtre
// fermée » à vrai.

constexpr int32_t kUiError = -21;      // « Exécuter l'IHM » dans un VI de rappel : ce fil exécute déjà l'IHM

// Une ligne de la table : une commande, et ce qui appelle ses VI de rappel, dans l'ordre de leurs éléments. Pour un geste
// sur un élément (formats 51 et 53 des VI) : sa cible (fl::panel::Wish::id), sa sorte, et l'ID de l'élément, que l'événement
// rend.
struct Callback {
    const char* id;
    void (*call)(const EventTaken&);
    int kind = kEventValue;
    const char* source = "";
};

class Callbacks;

namespace events_detail {

// Ce que le programme sait de l'exécution de son IHM. Jamais détruit, comme le moyeu des files.
struct Ui {
    std::mutex mu;                     // ce qui suit ; jamais tenu pendant une attente de la file, ni pendant un VI de rappel
    std::condition_variable freed;     // le tour est libre
    Callbacks* table = nullptr;        // la table du programme
    bool busy = false;                 // un fil a le tour : il exécute l'IHM, ou en traite les événements
    int waiting = 0;                   // les fils qui attendent le tour pour exécuter l'IHM : ils passent avant qui scrute
    bool quit = false;                 // « Quitter l'IHM » est demandé, et personne ne l'a encore appris
    int32_t code = 0;                  // avec ce code
    bool closed = false;               // la fenêtre est fermée, ou le programme n'en a pas : plus rien ne viendra
};

inline Ui& ui()
{
    static Ui* const u = new Ui;
    return *u;
}

// Ce fil a-t-il le tour ? C'est ainsi qu'un VI de rappel se reconnaît. Un programme sans tâche n'a qu'un fil de diagramme.
inline bool& ui_inside()
{
#if defined(FLRT_TASKS)
    thread_local bool inside = false;
#else
    static bool inside = false;
#endif
    return inside;
}

}  // namespace events_detail

// La table des VI de rappel du programme, et sa file. La première créée est celle du programme.
class Callbacks {
public:
    // closes : le diagramme exécute l'IHM (« Exécuter l'IHM », « Traiter les événements ») ; la fermeture de la fenêtre lui
    // est alors dite, et la fenêtre lui laisse le temps de finir. capacity : ce que la file garde au plus.
    Callbacks(std::vector<Callback> rows, bool closes, std::size_t capacity = fl::panel::kEventQueue)
        : rows_(std::move(rows)), port_(wishes(rows_, closes), capacity)
    {
        events_detail::Ui& u = events_detail::ui();
        const std::lock_guard<std::mutex> lock(u.mu);
        if (!u.table) u.table = this;
    }
    ~Callbacks()
    {
        events_detail::Ui& u = events_detail::ui();
        const std::lock_guard<std::mutex> lock(u.mu);
        if (u.table == this) u.table = nullptr;
    }
    Callbacks(const Callbacks&) = delete;
    Callbacks& operator=(const Callbacks&) = delete;

    EventPort& port() { return port_; }

    // Appelle les VI de rappel de la commande de cet événement. Quand ils ont fini, la commande l'apprend : un bouton armé
    // retombe, même si l'un d'eux a levé une erreur.
    void call(fl::panel::Event event) const
    {
        const int row = event.frame;
        const EventTaken taken(std::move(event));
        if (row < 0 || static_cast<std::size_t>(row) >= rows_.size()) return;
        if (rows_[static_cast<std::size_t>(row)].call) rows_[static_cast<std::size_t>(row)].call(taken);
    }

private:
    // Ce que la file attend : l'événement de chaque ligne de la table, sa ligne pour cadre ; puis la fermeture.
    static std::vector<EventWish> wishes(const std::vector<Callback>& rows, bool closes)
    {
        std::vector<EventWish> out;
        for (std::size_t k = 0; k < rows.size(); ++k)
            out.push_back({static_cast<int>(k), rows[k].kind, rows[k].id ? rows[k].id : "", false, rows[k].source ? rows[k].source : ""});
        if (closes) out.push_back({static_cast<int>(rows.size()), kEventClosed, "", false, ""});
        return out;
    }

    std::vector<Callback> rows_;
    EventPort port_;
};

namespace events_detail {

// La table du programme. Sans elle — aucune commande n'a de VI de rappel, ou le programme est écrit à la main — une table
// vide en tient lieu, qui n'attend que la fermeture de la fenêtre ; elle non plus n'est jamais détruite.
inline Callbacks& ui_table()
{
    Ui& u = ui();
    {
        const std::lock_guard<std::mutex> lock(u.mu);
        if (u.table) return *u.table;
    }
    static Callbacks* const none = new Callbacks({}, true);
    const std::lock_guard<std::mutex> lock(u.mu);
    return u.table ? *u.table : *none;
}

// Le tour d'un fil : tant qu'il l'a, lui seul prend les événements de la table et appelle les VI de rappel.
class UiTurn {
public:
    // wait : attendre que le tour soit libre (« Exécuter l'IHM ») — une tâche priée de s'arrêter y renonce ; sinon, y
    // renoncer dès qu'il est pris, ou que quelqu'un l'attend (« Traiter les événements »).
    UiTurn(bool wait, const StopToken& stop)
    {
        Ui& u = ui();
        std::unique_lock<std::mutex> lock(u.mu);
        if (!wait && (u.busy || u.waiting > 0)) return;
        ++u.waiting;
        while (u.busy && !(stop.valid() && stop.requested())) u.freed.wait_for(lock, std::chrono::milliseconds(20));
        --u.waiting;
        if (u.busy) return;
        u.busy = true;
        taken_ = true;
        ui_inside() = true;
    }
    ~UiTurn()
    {
        if (!taken_) return;
        ui_inside() = false;
        Ui& u = ui();
        {
            const std::lock_guard<std::mutex> lock(u.mu);
            u.busy = false;
        }
        u.freed.notify_one();
    }
    UiTurn(const UiTurn&) = delete;
    UiTurn& operator=(const UiTurn&) = delete;

    bool taken() const { return taken_; }
    // Faut-il finir ? La fenêtre est fermée, ou « Quitter l'IHM » est demandé : il est alors appris, une fois, avec son code.
    static bool over(int32_t& code, bool& closed)
    {
        Ui& u = ui();
        const std::lock_guard<std::mutex> lock(u.mu);
        closed = u.closed;
        if (!u.quit) return closed;
        u.quit = false;
        code = u.code;
        return true;
    }
    // La fenêtre est fermée : plus rien ne viendra.
    static void shut()
    {
        Ui& u = ui();
        const std::lock_guard<std::mutex> lock(u.mu);
        u.closed = true;
    }

private:
    bool taken_ = false;
};

}  // namespace events_detail

// « Exécuter l'IHM » : attend ce que fait l'utilisateur et appelle les VI de rappel, jusqu'à « Quitter l'IHM » — dont il
// rend le code — ou jusqu'à la fermeture de la fenêtre (closed, et le code 0). Dans une tâche priée de s'arrêter, il rend
// la main de même, sans l'un ni l'autre.
inline int32_t run_ui(bool& closed, const char* where)
{
    closed = false;
    if (events_detail::ui_inside())
        throw Error(kUiError,
                    "« Exécuter l'IHM » est appelé depuis un VI de rappel, alors que l'IHM est déjà exécutée : c'est elle qui appelle ce VI. "
                    "Dans un VI de rappel, « Quitter l'IHM » rend la main à celui qui l'exécute",
                    where ? where : "");
    Callbacks& table = events_detail::ui_table();
    const StopToken stop = current_stop();
    const events_detail::UiTurn turn(true, stop);
    if (!turn.taken()) return 0;
    for (;;) {
        int32_t code = 0;
        if (events_detail::UiTurn::over(code, closed)) return code;
        if (stop.valid() && stop.requested()) return 0;
        // Par tranches de 20 ms : « Quitter l'IHM » peut venir d'une autre tâche, et un jeton d'arrêt ne sait pas sur quoi
        // sa tâche attend.
        fl::panel::Event event;
        const int kind = table.port().wait(20, event);
        if (kind == fl::panel::kEventValue || fl::panel::isGesture(kind)) table.call(std::move(event));
        else if (kind == fl::panel::kEventClosed || table.port().stranded()) events_detail::UiTurn::shut();
    }
}

// « Traiter les événements » : appelle les VI de rappel de ce qui attend, sans attendre ce qui n'est pas encore venu. Vrai
// s'il faut finir : « Quitter l'IHM » est demandé (code), ou la fenêtre est fermée (closed). Quand un autre fil exécute
// l'IHM, ou depuis un VI de rappel, il ne traite rien et rend faux ; et il s'arrête entre deux événements, en rendant
// faux, dès qu'un autre fil vient exécuter l'IHM.
inline bool process_ui(int32_t& code, bool& closed)
{
    code = 0;
    closed = false;
    Callbacks& table = events_detail::ui_table();
    for (;;) {
        // Un tour par événement. Pris — par un autre fil, ou par celui-ci, qui est alors dans un VI de rappel —, ou attendu
        // par un fil qui vient exécuter l'IHM : la suite est pour lui, « Quitter l'IHM » compris.
        const events_detail::UiTurn turn(false, StopToken());
        if (!turn.taken()) return false;
        if (events_detail::UiTurn::over(code, closed)) return true;
        fl::panel::Event event;
        const int kind = table.port().wait(0, event);
        if (kind == fl::panel::kEventValue || fl::panel::isGesture(kind)) table.call(std::move(event));
        else if (kind == fl::panel::kEventClosed || table.port().stranded()) events_detail::UiTurn::shut();
        else return false;
    }
}

// « Quitter l'IHM » : celui qui exécute l'IHM rend la main, avec ce code ; le dernier demandé l'emporte. Les événements
// qui attendaient restent dans la file.
inline void quit_ui(int32_t code)
{
    events_detail::Ui& u = events_detail::ui();
    const std::lock_guard<std::mutex> lock(u.mu);
    u.quit = true;
    u.code = code;
}

}  // namespace flrt
