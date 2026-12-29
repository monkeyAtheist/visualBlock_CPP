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
#pragma once

#include <chrono>
#include <cstdint>
#include <string>

#include "fl_runtime.h"
#include "panel_events.h"

namespace flrt {

constexpr int32_t kEventError = -20;   // une structure d'événements attend sans délai, et rien ne peut plus venir

// La file d'une structure, et ce qu'un cadre en attend : { cadre, sorte, identifiant de la commande, ne garder que le
// dernier }.
using EventPort = fl::panel::EventPort;
using EventWish = fl::panel::Wish;
constexpr int kEventValue = fl::panel::kEventValue;
constexpr int kEventClosed = fl::panel::kEventClosed;

namespace events_detail {
// « Compteur (ms) » compte depuis son premier appel : il est fait ici, avant main, pour que l'instant d'un événement se
// lise sur le même compteur, même si le diagramme ne l'a encore jamais lu.
inline const int32_t tick_origin = tick_ms();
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
            if (kind == fl::panel::kEventValue || kind == fl::panel::kEventClosed) break;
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
        // L'instant du geste, sur le compteur de « Compteur (ms) » : sa valeur de maintenant, moins l'âge de l'événement.
        const long long age = std::chrono::duration_cast<std::chrono::milliseconds>(steady::now() - event_.at).count();
        time_ = static_cast<int32_t>(static_cast<long long>(tick_ms()) - (age > 0 ? age : 0));
    }
    // Le cadre a fini : la commande de l'événement l'apprend (un bouton armé retombe, comme s'il avait été lu).
    ~EventTaken()
    {
        if (event_.slot) event_.slot->taken();
    }
    EventTaken(const EventTaken&) = delete;
    EventTaken& operator=(const EventTaken&) = delete;

    int frame() const { return event_.frame; }             // le cadre à exécuter ; −1 : aucun
    const std::string& source() const { return event_.source; }   // le nom de la commande ; vide hors de « valeur changée »
    const std::string& value() const { return event_.value; }     // sa valeur et celle d'avant, en JSON (flrt::event_value, fl_panel.h)
    const std::string& before() const { return event_.before; }
    int32_t time() const { return time_; }                 // l'instant du geste, en millisecondes, comme « Compteur (ms) »

private:
    fl::panel::Event event_;
    int32_t time_ = 0;
};

}  // namespace flrt
