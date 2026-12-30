// panel_events.h — les événements de l'IHM (après la 0.62) : ce que l'utilisateur fait dans la fenêtre d'un programme,
// rendu au diagramme par ses structures d'événements.
//
// Sans eux, un diagramme scrute ses commandes. Avec eux, chaque écriture venue de la fenêtre laisse un événement,
// « valeur changée », qui porte la valeur d'avant et celle d'après ; la fermeture de la fenêtre en laisse un autre ; et ce
// qu'on fait d'un élément, un autre encore : un clic, une touche, le clavier qui y vient ou s'en va ; la case d'un tableur
// qu'on change ou qu'on choisit, la branche d'un arbre qu'on ouvre ou qu'on referme ; une fenêtre de l'IHM qu'on ferme.
// Une structure d'événements a sa file (EventPort) : elle y inscrit, pour tout le temps du programme, les événements que
// ses cadres traitent, et y attend le suivant. Deux structures qui attendent le même événement en reçoivent chacune un
// exemplaire ; ce que personne n'attend n'est gardé nulle part.
//
// Seuls les gestes de l'utilisateur font un événement : ni ce que le diagramme écrit lui-même, ni les valeurs de départ.
// C'est donc la fenêtre qui les annonce. Son transport appelle :
//   windowOpen()      quand elle peut envoyer des événements ;
//   userAssign(…)     à la place de Slot::assign, pour une valeur que l'utilisateur règle ;
//   userGesture(…)    pour ce qu'il fait d'un élément, parmi ce que listened() dit attendu ; userGestures(…) quand un seul
//                     geste en vaut plusieurs, comme les cases d'un collage ;
//   windowClosing()   quand il la ferme.
//
// Tout est ici, en en-tête, pour que les deux fenêtres (la page d'un navigateur, panel_transport.cpp ; la fenêtre de
// bureau) s'en servent sans rien récrire, et qu'un programme sans fenêtre compile quand même ses structures
// d'événements : elles y apprennent, à leur première attente, qu'aucune fenêtre n'est là.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_events.h s'en sert. Il n'inclut que la
// bibliothèque standard.
#pragma once

#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "panel_transport.h"

namespace fl::panel {

// Les sortes d'événements, et ce que rend une attente.
constexpr int kEventNone = -1;      // rien ne viendra : le programme n'a pas de fenêtre, et l'attente est sans délai
constexpr int kEventTimeout = 0;    // rien n'est venu dans le délai
constexpr int kEventValue = 1;      // « valeur changée » : l'utilisateur a réglé une commande
constexpr int kEventClosed = 2;     // « fenêtre fermée » : il ferme la fenêtre
// Ce qu'il fait d'un élément de l'IHM (format 51 des VI) — une commande, un indicateur, un décor —, ou de la fenêtre :
constexpr int kEventClick = 3;      // « clic » : un appui et son relâchement, du bouton principal de la souris ou du doigt
constexpr int kEventDouble = 4;     // « double clic » : après les deux clics qui le font
constexpr int kEventKey = 5;        // « touche » : le clavier est à l'élément, ou à ce qu'il contient
constexpr int kEventFocus = 6;      // « focus reçu » : le clavier vient à l'élément, ou à ce qu'il contient
constexpr int kEventBlur = 7;       // « focus perdu » : il s'en va
// … et ce qu'il fait dans un tableur, dans un arbre (format 53 des VI) :
constexpr int kEventCell = 8;       // « case changée » : il a donné une autre valeur à une case ; après « valeur changée »
constexpr int kEventPick = 9;       // « case choisie » : la case où il est n'est plus la même ; une ligne, une colonne entières de même
constexpr int kEventOpen = 10;      // « branche ouverte » : il a ouvert une branche, dont on voit alors les siennes
constexpr int kEventFold = 11;      // « branche refermée »
// … et une fenêtre de l'IHM, en plus de celle du programme (format 56 des VI) :
constexpr int kEventShut = 12;      // « fenêtre fermée » : il l'a fermée par sa croix ; le programme continue

// Ce qu'une file garde au plus : au-delà, le plus ancien événement s'efface (lost() les compte).
constexpr std::size_t kEventQueue = 4096;
// Un seul geste peut changer bien des cases : un collage, une sélection qu'on vide. Chacune fait un événement ; au-delà de ce
// nombre, un seul les dit toutes, sans ligne, sans colonne et sans nom — il n'y a plus qu'à relire la valeur. La file n'en
// déborde pas, et ce qui y attendait ne s'y perd pas.
constexpr std::size_t kEventMany = 1000;

struct Event {
    int kind = kEventTimeout;
    int frame = -1;                 // le cadre qui le traite, tel que sa structure l'a inscrit
    std::string id;                 // « valeur changée » : l'identifiant de la commande,
    std::string source;             //   son nom,
    std::string value;              //   sa valeur, en JSON, telle que la fenêtre l'a donnée,
    std::string before;             //   et celle qu'elle avait juste avant
    // Un geste sur un élément : « id » est sa cible, « source » son ID.
    std::shared_ptr<const std::string> shown;   // ce que vaut la variable qu'il montre, en JSON ; rien s'il n'en montre pas
    int x = 0;                      // « clic », « double clic » : l'endroit, en pixels, depuis le coin haut gauche de l'élément
    int y = 0;
    std::string key;                // « touche » : le caractère, ou le nom de la touche, après ses modificateurs : « Ctrl+S »
    int row = -1;                   // « case changée », « case choisie » : sa ligne, à partir de 0 ; -1 : une colonne entière, ou trop de cases
    int col = -1;                   //   et sa colonne, son rang dans la valeur ; -1 : une ligne entière
    std::string name;               // le nom de cette colonne ; celui de la branche ouverte ou refermée
    std::chrono::steady_clock::time_point at{};   // l'instant du geste
    // La commande elle-même : qui a traité l'événement le lui dit (Slot::taken), et un bouton armé retombe. Elle vit au
    // moins autant que le diagramme qui la lit : une commande du VI d'où part le programme, ou une variable globale.
    Slot* slot = nullptr;
};

// Ce qu'un cadre attend.
struct Wish {
    int frame = 0;
    int kind = kEventValue;
    // « valeur changée » : l'identifiant de la commande. Un geste : celui de la variable que l'élément montre (« v1 »,
    // « g1 »), ou l'élément lui-même (« #Texte1 » d'une vue, « #d1 » d'une face-avant) ; vide : la fenêtre.
    std::string id;
    // Ne garder que le dernier : tant que l'événement d'avant attend dans la file, le suivant le remplace (sa valeur
    // d'avant reste celle du premier). Pour une glissière, dont chaque pas est un événement.
    bool last = false;
    std::string source{};           // un geste : l'ID de l'élément, que l'événement rend
};

// Un geste de l'utilisateur sur un élément, tel que la fenêtre l'annonce.
struct Gesture {
    int kind = kEventClick;
    int x = 0;
    int y = 0;
    std::string key;
    int row = -1;
    int col = -1;
    std::string name{};
};
// Ce que la fenêtre a à annoncer : une cible (Wish::id) et la sorte de geste que quelqu'un en attend.
struct Listened {
    std::string id;
    int kind = kEventClick;
};
constexpr bool isGesture(int kind) { return kind >= kEventClick && kind <= kEventShut; }
// Le mot de chacun entre le programme et sa page ; kEventNone : aucun ne porte ce mot.
inline const char* gestureWord(int kind)
{
    switch (kind) {
        case kEventClick: return "click";
        case kEventDouble: return "double";
        case kEventKey: return "key";
        case kEventFocus: return "focus";
        case kEventBlur: return "blur";
        case kEventCell: return "cell";
        case kEventPick: return "pick";
        case kEventOpen: return "open";
        case kEventFold: return "fold";
        case kEventShut: return "shut";
        default: return "";
    }
}
inline int gestureKind(const std::string& word)
{
    for (int kind = kEventClick; kind <= kEventShut; ++kind)
        if (word == gestureWord(kind)) return kind;
    return kEventNone;
}

class EventPort;

namespace events_detail {

struct Hub {
    std::mutex mu;                      // les files, et ce qui suit ; pris après le verrou du registre d'une fenêtre, jamais avant
    std::vector<EventPort*> ports;
    bool open = false;                  // une fenêtre peut envoyer des événements
};

inline Hub& hub()
{
    static Hub* const h = new Hub;      // jamais détruit : un fil de la fenêtre peut encore s'en servir quand le programme finit
    return *h;
}

}  // namespace events_detail

// La file d'une structure d'événements. Inscrite dès sa création — avant main, pour celle d'un diagramme : rien de ce
// que fait l'utilisateur ne lui échappe, même entre deux appels du VI qui la porte.
class EventPort {
public:
    explicit EventPort(std::vector<Wish> wishes, std::size_t capacity = kEventQueue) : wishes_(std::move(wishes)), capacity_((std::max)(capacity, static_cast<std::size_t>(1)))
    {
        events_detail::Hub& h = events_detail::hub();
        const std::lock_guard<std::mutex> lock(h.mu);
        h.ports.push_back(this);
    }
    ~EventPort()
    {
        events_detail::Hub& h = events_detail::hub();
        const std::lock_guard<std::mutex> lock(h.mu);
        h.ports.erase(std::remove(h.ports.begin(), h.ports.end(), this), h.ports.end());
    }
    EventPort(const EventPort&) = delete;
    EventPort& operator=(const EventPort&) = delete;

    // Attend le prochain événement, timeoutMs au plus (négatif : sans délai), et rend sa sorte ; « out » le reçoit.
    // kEventTimeout : rien n'est venu. Sans fenêtre : « fenêtre fermée » une fois, si un cadre l'attend — une boucle
    // qui tourne jusque-là finit ainsi d'elle-même — ; puis kEventNone si l'attente est sans délai, plutôt que
    // d'attendre pour toujours.
    int wait(long long timeoutMs, Event& out)
    {
        events_detail::Hub& h = events_detail::hub();
        const std::chrono::steady_clock::time_point until = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeoutMs > 0 ? timeoutMs : 0);
        std::unique_lock<std::mutex> lock(h.mu);
        for (;;) {
            if (!queue_.empty()) {
                out = std::move(queue_.front());
                queue_.pop_front();
                return out.kind;
            }
            if (!h.open) {
                const Wish* closing = wishOf(kEventClosed);
                if (closing && !told_) {
                    told_ = true;
                    out = Event();
                    out.kind = kEventClosed;
                    out.frame = closing->frame;
                    out.at = std::chrono::steady_clock::now();
                    return kEventClosed;
                }
                if (timeoutMs < 0) return kEventNone;
            }
            if (timeoutMs == 0) return kEventTimeout;
            if (timeoutMs < 0) {
                came_.wait(lock);
            } else if (came_.wait_until(lock, until) == std::cv_status::timeout && queue_.empty()) {
                return kEventTimeout;
            }
        }
    }

    // Rien ne viendra plus : le programme n'a pas de fenêtre, et ce que la file avait à dire est dit.
    bool stranded() const
    {
        events_detail::Hub& h = events_detail::hub();
        const std::lock_guard<std::mutex> lock(h.mu);
        return !h.open && queue_.empty() && (told_ || !wishOf(kEventClosed));
    }

    // Les événements effacés parce que la file était pleine.
    std::uint64_t lost() const
    {
        const std::lock_guard<std::mutex> lock(events_detail::hub().mu);
        return lost_;
    }

    // --- Ce qui suit est appelé sous le verrou, par les fonctions de la fenêtre ---

    // Un cadre attend-il la valeur de cette commande ?
    bool hears(const std::string& id) const
    {
        for (const Wish& w : wishes_)
            if (w.kind == kEventValue && w.id == id) return true;
        return false;
    }
    // L'utilisateur a réglé cette commande.
    void offerValue(Slot& slot, const std::string& value, const std::string& before, std::chrono::steady_clock::time_point at)
    {
        for (const Wish& w : wishes_) {
            if (w.kind != kEventValue || w.id != slot.id) continue;
            if (w.last) {
                for (Event& e : queue_) {
                    if (e.kind != kEventValue || e.frame != w.frame || e.id != slot.id) continue;
                    e.value = value;
                    e.at = at;
                    e.slot = &slot;
                    return;
                }
            }
            Event e;
            e.kind = kEventValue;
            e.frame = w.frame;
            e.id = slot.id;
            e.source = slot.name;
            e.value = value;
            e.before = before;
            e.at = at;
            e.slot = &slot;
            push(std::move(e));
            return;   // une structure ne traite un événement que dans un cadre
        }
    }
    // Ce que ses cadres attendent des éléments.
    void listenedTo(std::vector<Listened>& out) const
    {
        for (const Wish& w : wishes_) {
            if (!isGesture(w.kind)) continue;
            const bool known = std::any_of(out.begin(), out.end(), [&](const Listened& one) { return one.kind == w.kind && one.id == w.id; });
            if (!known) out.push_back({w.id, w.kind});
        }
    }
    bool hearsGesture(const std::string& id, int kind) const
    {
        return std::any_of(wishes_.begin(), wishes_.end(), [&](const Wish& w) { return w.kind == kind && w.id == id; });
    }
    // L'utilisateur a fait ce geste sur cette cible ; shown : ce que vaut la variable qu'elle montre, si elle en montre une.
    void offerGesture(const std::string& id, const Gesture& gesture, const std::shared_ptr<const std::string>& shown, std::chrono::steady_clock::time_point at)
    {
        for (const Wish& w : wishes_) {
            if (w.kind != gesture.kind || w.id != id) continue;
            Event e;
            e.kind = gesture.kind;
            e.frame = w.frame;
            e.id = id;
            e.source = w.source;
            e.shown = shown;
            e.x = gesture.x;
            e.y = gesture.y;
            e.key = gesture.key;
            e.row = gesture.row;
            e.col = gesture.col;
            e.name = gesture.name;
            e.at = at;
            push(std::move(e));
            return;   // une structure ne traite un événement que dans un cadre
        }
    }
    // Il ferme la fenêtre. Vrai si un cadre l'attend.
    bool offerClosed(std::chrono::steady_clock::time_point at)
    {
        const Wish* closing = wishOf(kEventClosed);
        if (!closing || told_) return closing != nullptr;
        told_ = true;
        Event e;
        e.kind = kEventClosed;
        e.frame = closing->frame;
        e.at = at;
        push(std::move(e));
        return true;
    }
    // Une fenêtre s'ouvre : sa fermeture sera dite.
    void reopen() { told_ = false; }

private:
    const Wish* wishOf(int kind) const
    {
        for (const Wish& w : wishes_)
            if (w.kind == kind) return &w;
        return nullptr;
    }
    void push(Event e)
    {
        if (queue_.size() >= capacity_) {
            queue_.pop_front();
            ++lost_;
        }
        queue_.push_back(std::move(e));
        came_.notify_all();
    }

    std::vector<Wish> wishes_;
    std::size_t capacity_;
    std::deque<Event> queue_;           // sous le verrou du registre des files, comme tout ce qui suit
    std::condition_variable came_;
    bool told_ = false;                 // « fenêtre fermée » est déjà dit
    std::uint64_t lost_ = 0;
};

// Une fenêtre peut envoyer des événements : à appeler quand elle s'ouvre, avant que le diagramme ne parte.
inline void windowOpen()
{
    events_detail::Hub& h = events_detail::hub();
    const std::lock_guard<std::mutex> lock(h.mu);
    h.open = true;
    for (EventPort* p : h.ports) p->reopen();
}

// L'utilisateur ferme la fenêtre : les structures qui l'attendent reçoivent « fenêtre fermée ». Vrai s'il y en a une —
// le diagramme a alors de quoi finir de lui-même, et la fenêtre lui en laisse le temps.
inline bool windowClosing()
{
    events_detail::Hub& h = events_detail::hub();
    const std::chrono::steady_clock::time_point now = std::chrono::steady_clock::now();
    const std::lock_guard<std::mutex> lock(h.mu);
    bool heard = false;
    for (EventPort* p : h.ports) heard = p->offerClosed(now) || heard;
    return heard;
}

// Une valeur que l'utilisateur règle dans la fenêtre : comme Slot::assign, et l'événement « valeur changée » pour les
// structures qui l'attendent. À n'appeler que pour un geste — pas pour une valeur de départ.
inline bool userAssign(Slot& slot, const std::string& json, bool latch, bool held, std::string& error)
{
    events_detail::Hub& h = events_detail::hub();
    bool heard = false;
    {
        const std::lock_guard<std::mutex> lock(h.mu);
        for (const EventPort* p : h.ports) heard = heard || p->hears(slot.id);
    }
    // La valeur d'avant ne se lit que si quelqu'un l'attend : un grand tableau prend son temps.
    std::string before;
    if (heard) {
        std::uint64_t ignored = 0;
        if (!slot.snapshot(0, before, ignored)) before.clear();
    }
    if (!slot.assign(json, latch, held, error)) return false;
    if (heard) {
        const std::chrono::steady_clock::time_point now = std::chrono::steady_clock::now();
        const std::lock_guard<std::mutex> lock(h.mu);
        for (EventPort* p : h.ports) p->offerValue(slot, json, before, now);
    }
    return true;
}

// Ce que le programme attend des éléments de son IHM : la fenêtre n'annonce que cela. Les files sont inscrites avant main,
// avec tout ce que leurs cadres attendent : la réponse ne change pas pendant que le programme tourne.
inline std::vector<Listened> listened()
{
    events_detail::Hub& h = events_detail::hub();
    const std::lock_guard<std::mutex> lock(h.mu);
    std::vector<Listened> out;
    for (const EventPort* p : h.ports) p->listenedTo(out);
    return out;
}

// L'utilisateur a fait ces gestes sur cette cible (Wish::id), d'un seul coup : ils sont tous de la même sorte. shown : la
// variable que montre l'élément, s'il en montre une et que le programme la connaît ; l'événement porte alors ce qu'elle vaut.
// Vrai si quelqu'un les attendait. Trop nombreux, ils n'en font qu'un (kEventMany).
inline bool userGestures(const std::string& id, const std::vector<Gesture>& gestures, const Slot* shown)
{
    if (gestures.empty()) return false;
    const int kind = gestures.front().kind;
    events_detail::Hub& h = events_detail::hub();
    bool heard = false;
    {
        const std::lock_guard<std::mutex> lock(h.mu);
        for (const EventPort* p : h.ports) heard = heard || p->hearsGesture(id, kind);
    }
    if (!heard) return false;
    // Hors du verrou des files, comme userAssign : la valeur a le sien, et un grand tableau prend son temps. Lue une fois pour
    // tous : une file pleine des cases d'un collage n'en garde qu'un exemplaire.
    std::shared_ptr<const std::string> value;
    std::string json;
    std::uint64_t ignored = 0;
    if (shown && shown->snapshot(0, json, ignored)) value = std::make_shared<const std::string>(std::move(json));
    const std::chrono::steady_clock::time_point now = std::chrono::steady_clock::now();
    const std::lock_guard<std::mutex> lock(h.mu);
    if (gestures.size() > kEventMany) {
        Gesture all;
        all.kind = kind;
        for (EventPort* p : h.ports) p->offerGesture(id, all, value, now);
        return true;
    }
    for (const Gesture& gesture : gestures)
        for (EventPort* p : h.ports) p->offerGesture(id, gesture, value, now);
    return true;
}
inline bool userGesture(const std::string& id, const Gesture& gesture, const Slot* shown) { return userGestures(id, {gesture}, shown); }

}  // namespace fl::panel
