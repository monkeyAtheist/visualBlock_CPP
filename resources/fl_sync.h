// fl_sync.h — synchronisation entre tâches (Filaire 0.33) : files d'attente, notificateurs, verrous,
// sémaphores, barrières, et jetons d'arrêt nommés ; depuis la 0.34, verrous lecteurs-écrivain et compteurs
// atomiques.
//
// Chaque objet est une référence : ses copies (un fil qui se divise, une variable, une entrée de sous-VI)
// désignent le même objet, qui disparaît quand plus rien ne le désigne. Un objet nommé se retrouve par son
// nom n'importe où dans le programme : « Obtenir » le crée, ou rend celui qui porte déjà ce nom. Il vit
// jusqu'à la fin du programme : un sous-VI peut le créer et le remplir, un autre le retrouver ensuite.
//
// Un délai se compte en millisecondes : négatif, l'attente est sans fin ; 0, elle n'attend pas. Dans une
// tâche qui a un jeton d'arrêt, une attente tourne court quand l'arrêt est demandé, et rend « délai
// dépassé » (sauf celle d'une section exclusive : une section s'exécute entière, ou ne commence pas).
//
// Sans tâche (FLRT_TASKS non défini), le programme n'a qu'un fil d'exécution : rien ne peut remplir une
// file vide, ni libérer un sémaphore, pendant qu'il attend. Une attente sans fin qui ne peut pas aboutir
// y lève donc une erreur, au lieu de bloquer le programme ; une attente bornée dure son délai, puis rend
// « délai dépassé ».
//
// Avec des tâches, une attente sans délai est inscrite dans « Qui attend quoi » (fl_runtime.h, 0.34) : si
// elle ferme un interblocage, ou si plus aucun fil du programme ne peut en réveiller un autre, elle lève
// une erreur de code −9 qui dit qui attend quoi, au lieu d'attendre pour toujours.
#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <deque>
#include <iterator>
#include <map>
#include <memory>
#include <string>
#include <typeinfo>
#include <utility>
#include <vector>

#include "fl_runtime.h"

#if defined(FLRT_TASKS)
#include <atomic>
#include <condition_variable>
#include <mutex>
#include <thread>
#endif

namespace flrt {

// Code des erreurs de synchronisation : objet non créé, file fermée, verrou rendu par qui ne le tient pas,
// sémaphore libéré au-delà de ses places, attente sans fin impossible dans un programme sans tâche.
const int32_t kSyncError = -8;

namespace sync_detail {

// « la file d'attente « mesures » », « le verrou » : pour les messages.
inline std::string named(const char* what, const std::string& name)
{
    return name.empty() ? std::string(what) : std::string(what) + " « " + name + " »";
}

inline Error fault(const std::string& message, const char* where)
{
    return Error(kSyncError, message, where ? where : "");
}

// Un délai, borné : au-delà de trois ans, une attente est sans fin.
inline std::chrono::milliseconds span(int32_t ms)
{
    return std::chrono::milliseconds(ms);
}

#if defined(FLRT_TASKS)

// Décrit l'attente sans délai d'un objet, pour « Qui attend quoi » : « attend un élément » « de la file
// d'attente » « mesures ». state : son état, qui a un nom, un verrou et le compte de ses attentes.
template <typename State>
inline auto awaiting(const std::shared_ptr<State>& state, const char* doing, const char* noun, const char* where,
                     std::condition_variable& wake, Awaited::Kind kind = Awaited::Event)
{
    return [&state, doing, noun, where, &wake, kind](Awaited& a) {
        a.kind = kind;
        a.object = state.get();
        a.doing = doing;
        a.noun = noun;
        a.name = &state->name;
        a.where = where;
        a.sleepers = &state->sleepers;
        a.mutex = &state->mutex;
        a.wake = &wake;
        a.keep = state;
    };
}

// L'état de l'objet vient de changer, sous son verrou : les fils qui l'attendaient sans délai ne comptent
// plus parmi les fils bloqués. À faire suivre d'un notify_all, pour que ceux que le changement ne sert pas
// se recomptent.
template <typename State>
inline void changed(State& s)
{
    if (s.sleepers > 0) watching::roused(&s);
}

#else

// Sans tâche : rien ne peut changer pendant qu'on attend. Une attente bornée dure son délai ; une attente
// sans fin lève l'erreur dite par why.
inline void wait_in_vain(int32_t timeout_ms, const std::string& why, const char* where)
{
    if (timeout_ms < 0) throw fault(why + " : le programme n'a pas de tâche, et l'attente ne finirait jamais", where);
    wait_ms(timeout_ms);
}

#endif

// Objets nommés : le nom, et la nature de l'objet (file d'attente de flottants, verrou…), désignent au
// plus un objet. L'entrée le fait vivre jusqu'à la fin du programme. La table n'est jamais détruite : à la
// sortie du programme, rien ne dépend de l'ordre dans lequel les variables statiques disparaissent.
struct NamedEntry {
    std::shared_ptr<void> object;
    const std::type_info* type = nullptr;
};

inline std::map<std::string, NamedEntry>& named_objects()
{
    static std::map<std::string, NamedEntry>* const objects = new std::map<std::string, NamedEntry>();
    return *objects;
}

// L'objet de cette nature et de ce nom, créé par make() s'il n'existe pas. kind : « file d'attente »,
// « verrou »… ; State, le type de son état, distingue les files d'attente de types d'éléments différents.
template <typename State, typename Make>
inline std::shared_ptr<State> obtain(const char* kind, const std::string& name, Make make, const char* where)
{
    if (name.empty()) return make();
    const Guard guard(Lock::System);
    NamedEntry& entry = named_objects()[std::string(kind) + '\n' + name];
    if (entry.object) {
        if (entry.type != &typeid(State) && *entry.type != typeid(State))
            throw fault(named(kind, name) + " existe déjà, avec des éléments d'un autre type", where);
        return std::static_pointer_cast<State>(entry.object);
    }
    std::shared_ptr<State> made = make();
    entry.object = made;
    entry.type = &typeid(State);
    return made;
}

}  // namespace sync_detail

// ----------------------------------------------------------------------------------------
// Jetons d'arrêt nommés
// ----------------------------------------------------------------------------------------

// Un jeton d'arrêt (fl_runtime.h) : anonyme, ou retrouvé par son nom (« arrêt général »).
inline StopToken stop_token_obtain(const std::string& name, const char* where)
{
    return StopToken(sync_detail::obtain<StopState>(
        "jeton d'arrêt", name,
        [&name] {
            std::shared_ptr<StopState> state = std::make_shared<StopState>();
            state->name = name;
            return state;
        },
        where));
}

inline void stop_token_request(const StopToken& token, const char* where)
{
    if (!token.valid()) throw sync_detail::fault("jeton d'arrêt non créé : « Obtenir un jeton d'arrêt » le crée", where);
    token.request();
}

// ----------------------------------------------------------------------------------------
// Files d'attente
// ----------------------------------------------------------------------------------------

template <typename T>
struct QueueState {
    std::string name;
    int32_t capacity = 0;   // nombre d'éléments au plus ; 0 : sans limite
    std::deque<T> items;
    bool closed = false;
#if defined(FLRT_TASKS)
    std::mutex mutex;
    std::condition_variable changed;   // un élément arrivé ou parti, la file fermée
    int32_t sleepers = 0;              // attentes sans délai, pour « Qui attend quoi »
#endif
};

// Une file d'attente : ce qu'on y dépose en sort dans l'ordre, une fois. Plusieurs tâches peuvent y déposer
// et y retirer. Fermée, elle ne prend plus rien ; ce qui y reste se retire encore.
template <typename T>
class Queue {
public:
    std::shared_ptr<QueueState<T>> state;
};

namespace sync_detail {

template <typename T>
inline QueueState<T>& queue_of(const Queue<T>& q, const char* where)
{
    if (!q.state) throw fault("file d'attente non créée : « Obtenir une file d'attente » la crée", where);
    return *q.state;
}

}  // namespace sync_detail

// La file d'attente de ce nom, ou une nouvelle si le nom est vide. capacity : nombre d'éléments au plus
// (0 ou moins : sans limite) ; une file qui existe déjà garde la sienne.
template <typename T>
inline Queue<T> queue_obtain(int32_t capacity, const std::string& name, const char* where)
{
    Queue<T> q;
    q.state = sync_detail::obtain<QueueState<T>>(
        "file d'attente", name,
        [&] {
            std::shared_ptr<QueueState<T>> state = std::make_shared<QueueState<T>>();
            state->name = name;
            state->capacity = capacity > 0 ? capacity : 0;
            return state;
        },
        where);
    return q;
}

// Dépose une valeur : à la fin de la file, ou en tête (front). Une file pleine fait attendre une place, au
// plus timeout_ms : vrai si le délai a passé sans qu'elle se libère, la valeur n'étant pas déposée. Une
// file fermée lève une erreur.
template <typename T>
inline bool queue_put(const Queue<T>& q, const typename same<T>::type& value, int32_t timeout_ms, bool front, const char* where)
{
    QueueState<T>& s = sync_detail::queue_of(q, where);
    const auto closed = [&] { return sync_detail::fault(sync_detail::named("la file d'attente", s.name) + " est fermée : on n'y dépose plus rien", where); };
#if defined(FLRT_TASKS)
    std::unique_lock<std::mutex> lock(s.mutex);
    if (s.closed) throw closed();
    const auto room = [&] { return s.closed || s.capacity == 0 || static_cast<int32_t>(s.items.size()) < s.capacity; };
    if (!watching::wait_until_ready(lock, s.changed, timeout_ms, true, room,
                                    sync_detail::awaiting(q.state, "attend une place", "dans la file d'attente", where, s.changed)))
        return true;
    if (s.closed) throw closed();
    if (front) s.items.push_front(value);
    else s.items.push_back(value);
    sync_detail::changed(s);
    lock.unlock();
    s.changed.notify_all();
#else
    if (s.closed) throw closed();
    if (s.capacity > 0 && static_cast<int32_t>(s.items.size()) >= s.capacity) {
        sync_detail::wait_in_vain(timeout_ms, sync_detail::named("la file d'attente", s.name) + " est pleine", where);
        return true;
    }
    if (front) s.items.push_front(value);
    else s.items.push_back(value);
#endif
    return false;
}

// Retire (remove) ou consulte l'élément en tête, en attendant qu'il y en ait un, au plus timeout_ms. Rend
// vrai si rien n'a été retiré : le délai a passé, la tâche est priée de s'arrêter, ou la file est fermée
// et vide (closed le dit : plus rien n'y viendra). out vaut alors la valeur par défaut de son type.
template <typename T>
inline bool queue_take(const Queue<T>& q, T& out, int32_t timeout_ms, bool remove, bool& closed, const char* where)
{
    QueueState<T>& s = sync_detail::queue_of(q, where);
    out = T{};
#if defined(FLRT_TASKS)
    std::unique_lock<std::mutex> lock(s.mutex);
    const auto ready = [&] { return !s.items.empty() || s.closed; };
    const bool came = watching::wait_until_ready(lock, s.changed, timeout_ms, true, ready,
                                                 sync_detail::awaiting(q.state, "attend un élément", "de la file d'attente", where, s.changed));
    closed = s.closed && s.items.empty();
    if (!came || s.items.empty()) return true;
    if (!remove) {
        out = s.items.front();
        return false;
    }
    out = std::move(s.items.front());
    s.items.pop_front();
    sync_detail::changed(s);
    lock.unlock();
    s.changed.notify_all();
#else
    closed = s.closed && s.items.empty();
    if (s.items.empty()) {
        if (!s.closed) sync_detail::wait_in_vain(timeout_ms, sync_detail::named("la file d'attente", s.name) + " est vide", where);
        return true;
    }
    if (!remove) {
        out = s.items.front();
        return false;
    }
    out = std::move(s.items.front());
    s.items.pop_front();
#endif
    return false;
}

template <typename T>
inline void queue_status(const Queue<T>& q, int32_t& count, bool& closed, const char* where)
{
    QueueState<T>& s = sync_detail::queue_of(q, where);
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(s.mutex);
#endif
    count = static_cast<int32_t>(s.items.size());
    closed = s.closed;
}

// Retire d'un coup tout ce que contient la file, dans l'ordre.
template <typename T>
inline std::vector<T> queue_flush(const Queue<T>& q, const char* where)
{
    QueueState<T>& s = sync_detail::queue_of(q, where);
    std::vector<T> all;
    {
#if defined(FLRT_TASKS)
        const std::lock_guard<std::mutex> lock(s.mutex);
#endif
        all.assign(std::make_move_iterator(s.items.begin()), std::make_move_iterator(s.items.end()));
        s.items.clear();
#if defined(FLRT_TASKS)
        sync_detail::changed(s);
#endif
    }
#if defined(FLRT_TASKS)
    s.changed.notify_all();
#endif
    return all;
}

// Ferme la file : on n'y dépose plus rien ; ce qui y reste se retire encore, puis « fermée ? » est vrai.
// Ceux qui attendent une place ou un élément sont réveillés.
template <typename T>
inline void queue_close(const Queue<T>& q, const char* where)
{
    QueueState<T>& s = sync_detail::queue_of(q, where);
    {
#if defined(FLRT_TASKS)
        const std::lock_guard<std::mutex> lock(s.mutex);
#endif
        s.closed = true;
#if defined(FLRT_TASKS)
        sync_detail::changed(s);
#endif
    }
#if defined(FLRT_TASKS)
    s.changed.notify_all();
#endif
}

template <typename T>
inline std::string to_string(const Queue<T>& q)
{
    if (!q.state) return "file d'attente non créée";
    int32_t count = 0;
    bool closed = false;
    queue_status(q, count, closed, nullptr);
    return sync_detail::named("file d'attente", q.state->name) + " (" + std::to_string(count) + (count > 1 ? " éléments" : " élément") +
           (closed ? ", fermée)" : ")");
}

// ----------------------------------------------------------------------------------------
// Notificateurs
// ----------------------------------------------------------------------------------------

template <typename T>
struct NotifierState {
    std::string name;
    uint64_t serial = 0;   // propre à ce notificateur, dans tout le programme
    T value{};
    uint64_t count = 0;    // notifications envoyées
#if defined(FLRT_TASKS)
    std::mutex mutex;
    std::condition_variable sent;
    int32_t sleepers = 0;
#endif
};

namespace sync_detail {

// Par fil d'exécution, et par notificateur (son numéro) : la dernière notification qu'il a reçue. Le fil
// l'emporte en finissant ; un numéro ne sert qu'à un notificateur, même si sa mémoire est réutilisée.
struct NotificationsSeen {
    std::map<uint64_t, uint64_t> last;
};

inline std::map<uint64_t, uint64_t>& notifications_seen()
{
#if defined(FLRT_TASKS)
    return per_thread<NotificationsSeen>().last;
#else
    static NotificationsSeen seen;
    return seen.last;
#endif
}

inline uint64_t next_serial()
{
#if defined(FLRT_TASKS)
    static std::atomic<uint64_t> next{1};
    return next++;
#else
    static uint64_t next = 1;
    return next++;
#endif
}

}  // namespace sync_detail

// Un notificateur : il garde la dernière valeur envoyée, et réveille toutes les tâches qui l'attendent.
// Chacune reçoit la dernière notification, une fois : une notification envoyée pendant qu'elle ne l'attend
// pas l'attend, à moins qu'elle ne demande à l'ignorer ; une seconde la remplace.
template <typename T>
class Notifier {
public:
    std::shared_ptr<NotifierState<T>> state;
};

namespace sync_detail {

template <typename T>
inline NotifierState<T>& notifier_of(const Notifier<T>& n, const char* where)
{
    if (!n.state) throw fault("notificateur non créé : « Obtenir un notificateur » le crée", where);
    return *n.state;
}

}  // namespace sync_detail

template <typename T>
inline Notifier<T> notifier_obtain(const std::string& name, const char* where)
{
    Notifier<T> n;
    n.state = sync_detail::obtain<NotifierState<T>>(
        "notificateur", name,
        [&] {
            std::shared_ptr<NotifierState<T>> state = std::make_shared<NotifierState<T>>();
            state->name = name;
            state->serial = sync_detail::next_serial();
            return state;
        },
        where);
    return n;
}

template <typename T>
inline void notifier_send(const Notifier<T>& n, const typename same<T>::type& value, const char* where)
{
    NotifierState<T>& s = sync_detail::notifier_of(n, where);
    {
#if defined(FLRT_TASKS)
        const std::lock_guard<std::mutex> lock(s.mutex);
#endif
        s.value = value;
        ++s.count;
#if defined(FLRT_TASKS)
        sync_detail::changed(s);
#endif
    }
#if defined(FLRT_TASKS)
    s.sent.notify_all();
#endif
}

// Attend une notification, au plus timeout_ms : celle qui est arrivée depuis la dernière que ce fil
// d'exécution a reçue, sinon la prochaine ; avec fresh, seulement une notification envoyée après le début
// de l'attente. Rend vrai si aucune n'est arrivée ; out vaut alors la valeur par défaut.
template <typename T>
inline bool notifier_wait(const Notifier<T>& n, T& out, int32_t timeout_ms, bool fresh, const char* where)
{
    NotifierState<T>& s = sync_detail::notifier_of(n, where);
    out = T{};
    uint64_t& seen = sync_detail::notifications_seen()[s.serial];
#if defined(FLRT_TASKS)
    std::unique_lock<std::mutex> lock(s.mutex);
    const uint64_t from = fresh || s.count <= seen ? s.count : seen;
    const auto arrived = [&] { return s.count > from; };
    if (!watching::wait_until_ready(lock, s.sent, timeout_ms, true, arrived,
                                    sync_detail::awaiting(n.state, "attend une notification", "du notificateur", where, s.sent)))
        return true;
#else
    const uint64_t from = fresh || s.count <= seen ? s.count : seen;
    if (s.count <= from) {
        sync_detail::wait_in_vain(timeout_ms, sync_detail::named("le notificateur", s.name) + " n'a rien de nouveau", where);
        return true;
    }
#endif
    out = s.value;
    seen = s.count;
    return false;
}

// La dernière notification, sans attendre ; vrai si une notification a déjà été envoyée.
template <typename T>
inline bool notifier_latest(const Notifier<T>& n, T& out, const char* where)
{
    NotifierState<T>& s = sync_detail::notifier_of(n, where);
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(s.mutex);
#endif
    out = s.value;
    return s.count > 0;
}

template <typename T>
inline std::string to_string(const Notifier<T>& n)
{
    if (!n.state) return "notificateur non créé";
    T value{};
    const bool sent = notifier_latest(n, value, nullptr);
    return sync_detail::named("notificateur", n.state->name) + (sent ? ", dernière notification : " + to_string(value) : ", rien d'envoyé");
}

// ----------------------------------------------------------------------------------------
// Verrous
// ----------------------------------------------------------------------------------------

struct MutexState {
    std::string name;
#if defined(FLRT_TASKS)
    watching::Core core;   // qui le tient est écrit dans la fiche du fil d'exécution (fl_runtime.h)
#else
    int32_t depth = 0;     // combien de fois le seul fil d'exécution le tient
#endif
};

// Un verrou (mutex) : une seule tâche le tient à la fois, et seule elle peut le rendre. Il est récursif :
// la tâche qui le tient peut le reprendre, et le rend autant de fois. Une tâche qui finit en le tenant le
// rend d'elle-même.
class Mutex {
public:
    std::shared_ptr<MutexState> state;
};

namespace sync_detail {

inline MutexState& mutex_of(const Mutex& m, const char* where)
{
    if (!m.state) throw fault("verrou non créé : « Obtenir un verrou » le crée", where);
    return *m.state;
}

// Prend le verrou, au plus timeout_ms : faux si le délai passe (ou, interruptible, si la tâche est priée
// de s'arrêter).
#if defined(FLRT_TASKS)
inline bool lock_mutex(const Mutex& m, int32_t timeout_ms, bool interruptible, const char* where)
{
    MutexState& s = mutex_of(m, where);
    return watching::take_core(s.core, m.state, timeout_ms, interruptible, "le verrou", &s.name, where);
}
#else
inline bool lock_mutex(const Mutex& m, int32_t, bool, const char* where)
{
    ++mutex_of(m, where).depth;   // un seul fil d'exécution : le verrou est toujours à lui
    return true;
}
#endif

}  // namespace sync_detail

inline Mutex mutex_obtain(const std::string& name, const char* where)
{
    Mutex m;
    m.state = sync_detail::obtain<MutexState>(
        "verrou", name,
        [&] {
            std::shared_ptr<MutexState> state = std::make_shared<MutexState>();
            state->name = name;
            return state;
        },
        where);
    return m;
}

// Prend le verrou, au plus timeout_ms : vrai si le délai a passé sans qu'il se libère.
inline bool mutex_lock(const Mutex& m, int32_t timeout_ms, const char* where)
{
    return !sync_detail::lock_mutex(m, timeout_ms, true, where);
}

// Rend le verrou : une fois par prise. Seul qui le tient peut le rendre.
inline void mutex_unlock(const Mutex& m, const char* where)
{
    MutexState& s = sync_detail::mutex_of(m, where);
    const auto stranger = [&] {
        return sync_detail::fault(sync_detail::named("le verrou", s.name) + " n'est pas tenu par qui le rend : seule la tâche qui l'a pris peut le rendre", where);
    };
#if defined(FLRT_TASKS)
    if (!watching::drop_core(s.core)) throw stranger();
#else
    if (s.depth == 0) throw stranger();
    --s.depth;
#endif
}

inline std::string to_string(const Mutex& m)
{
    if (!m.state) return "verrou non créé";
    return sync_detail::named("verrou", m.state->name);
}

// ----------------------------------------------------------------------------------------
// Verrous lecteurs-écrivain (0.34)
// ----------------------------------------------------------------------------------------

struct RwLockState {
    std::string name;
#if defined(FLRT_TASKS)
    std::mutex mutex;
    std::condition_variable changed;   // un lecteur ou l'écrivain est parti, un écrivain n'attend plus
    bool writing = false;              // un écrivain le tient
    int32_t readers = 0;               // lecteurs qui le tiennent
    int32_t writers_waiting = 0;       // écrivains qui l'attendent : ils passent avant les nouveaux lecteurs
    int32_t sleepers = 0;              // attentes sans délai, pour « Qui attend quoi »
#else
    int32_t depth = 0;                 // prises du seul fil d'exécution
    bool reading = false;              // la première était une lecture
#endif
};

// Un verrou lecteurs-écrivain : plusieurs tâches peuvent le tenir en même temps pour lire, une seule pour
// écrire, et alors sans aucun lecteur. Un écrivain qui attend passe avant les lecteurs qui arrivent : une
// suite de lectures ne le fait pas attendre sans fin. La tâche qui le tient peut le reprendre (un écrivain
// pour lire ou pour écrire, un lecteur pour lire) ; un lecteur ne devient pas écrivain. Une tâche qui finit
// en le tenant le rend d'elle-même.
class RwLock {
public:
    std::shared_ptr<RwLockState> state;
};

namespace sync_detail {

inline RwLockState& rwlock_of(const RwLock& l, const char* where)
{
    if (!l.state) throw fault("verrou lecteurs-écrivain non créé : le bloc « Verrou lecteurs-écrivain » le crée", where);
    return *l.state;
}

// Deux lecteurs qui voudraient écrire s'attendraient l'un l'autre : la demande est refusée tout de suite.
inline Error no_upgrade(const RwLockState& s, const char* where)
{
    return fault(named("le verrou lecteurs-écrivain", s.name) +
                     " est déjà tenu pour lire par cette tâche : un lecteur ne devient pas écrivain. Rendez la lecture avant de le demander pour écrire",
                 where);
}

#if defined(FLRT_TASKS)

// Rend la lecture ou l'écriture, quelle que soit la profondeur à laquelle elle est tenue.
inline void free_held_rwlock(const HeldLock& h)
{
    RwLockState& s = *static_cast<RwLockState*>(const_cast<void*>(h.lock));
    {
        const std::lock_guard<std::mutex> lock(s.mutex);
        if (h.reading) --s.readers;
        else s.writing = false;
        changed(s);
    }
    s.changed.notify_all();
}

// Un écrivain qui renonce (délai passé, arrêt, erreur) : les lecteurs qu'il retenait peuvent entrer.
struct WriterWaiting {
    RwLockState& s;
    bool came = false;
    explicit WriterWaiting(RwLockState& state) : s(state) { ++s.writers_waiting; }
    WriterWaiting(const WriterWaiting&) = delete;
    WriterWaiting& operator=(const WriterWaiting&) = delete;
    ~WriterWaiting()   // sous le verrou de l'état
    {
        --s.writers_waiting;
        if (came || s.writers_waiting > 0) return;
        changed(s);
        s.changed.notify_all();
    }
};

// Prend le verrou pour écrire (write) ou pour lire, au plus timeout_ms : faux si le délai passe (ou,
// interruptible, si la tâche est priée de s'arrêter).
inline bool lock_rwlock(const RwLock& l, bool write, int32_t timeout_ms, bool interruptible, const char* where)
{
    RwLockState& s = rwlock_of(l, where);
    Party& me = watching::self();
    for (HeldLock& h : me.held) {
        if (h.lock != &s) continue;
        if (write && h.reading) throw no_upgrade(s, where);
        ++h.depth;
        return true;
    }
    {
        std::unique_lock<std::mutex> lock(s.mutex);
        const auto describe = [&](Awaited& a) {
            awaiting(l.state, write ? "attend, pour écrire," : "attend, pour lire,", "le verrou lecteurs-écrivain", where, s.changed, Awaited::Lock)(a);
            a.reading = !write;
        };
        if (write) {
            WriterWaiting waiting(s);
            if (!watching::wait_until_ready(lock, s.changed, timeout_ms, interruptible, [&] { return !s.writing && s.readers == 0; }, describe))
                return false;
            waiting.came = true;
            s.writing = true;
        } else {
            if (!watching::wait_until_ready(lock, s.changed, timeout_ms, interruptible, [&] { return !s.writing && s.writers_waiting == 0; },
                                            describe))
                return false;
            ++s.readers;
        }
    }
    HeldLock h;
    h.lock = &s;
    h.keep = l.state;
    h.release = &free_held_rwlock;
    h.reading = !write;
    me.held.push_back(std::move(h));
    return true;
}

#else

inline bool lock_rwlock(const RwLock& l, bool write, int32_t, bool, const char* where)
{
    RwLockState& s = rwlock_of(l, where);
    if (s.depth > 0 && write && s.reading) throw no_upgrade(s, where);
    if (s.depth == 0) s.reading = !write;
    ++s.depth;   // un seul fil d'exécution : le verrou est toujours à lui
    return true;
}

#endif

}  // namespace sync_detail

inline RwLock rwlock_obtain(const std::string& name, const char* where)
{
    RwLock l;
    l.state = sync_detail::obtain<RwLockState>(
        "verrou lecteurs-écrivain", name,
        [&] {
            std::shared_ptr<RwLockState> state = std::make_shared<RwLockState>();
            state->name = name;
            return state;
        },
        where);
    return l;
}

// Prend le verrou pour lire, avec les autres lecteurs, au plus timeout_ms : vrai si le délai a passé.
inline bool rwlock_read(const RwLock& l, int32_t timeout_ms, const char* where)
{
    return !sync_detail::lock_rwlock(l, false, timeout_ms, true, where);
}

// Prend le verrou pour écrire, seul, au plus timeout_ms : vrai si le délai a passé.
inline bool rwlock_write(const RwLock& l, int32_t timeout_ms, const char* where)
{
    return !sync_detail::lock_rwlock(l, true, timeout_ms, true, where);
}

// Rend la lecture ou l'écriture : une fois par prise. Seul qui le tient peut le rendre.
inline void rwlock_unlock(const RwLock& l, const char* where)
{
    RwLockState& s = sync_detail::rwlock_of(l, where);
    const auto stranger = [&] {
        return sync_detail::fault(sync_detail::named("le verrou lecteurs-écrivain", s.name) +
                                      " n'est pas tenu par qui le rend : seule la tâche qui l'a pris peut le rendre",
                                  where);
    };
#if defined(FLRT_TASKS)
    Party& me = watching::self();
    for (auto it = me.held.end(); it != me.held.begin();) {
        --it;
        if (it->lock != &s) continue;
        if (--it->depth > 0) return;
        const HeldLock h = std::move(*it);   // garde le verrou en vie jusqu'à ce qu'il soit rendu
        me.held.erase(it);
        sync_detail::free_held_rwlock(h);
        return;
    }
    throw stranger();
#else
    if (s.depth == 0) throw stranger();
    --s.depth;
#endif
}

inline std::string to_string(const RwLock& l)
{
    if (!l.state) return "verrou lecteurs-écrivain non créé";
    return sync_detail::named("verrou lecteurs-écrivain", l.state->name);
}

// ----------------------------------------------------------------------------------------
// Sémaphores
// ----------------------------------------------------------------------------------------

struct SemaphoreState {
    std::string name;
    int32_t places = 1;   // nombre de places en tout
    int32_t free = 1;     // places libres
#if defined(FLRT_TASKS)
    std::mutex mutex;
    std::condition_variable released;
    int32_t sleepers = 0;
#endif
};

// Un sémaphore : un nombre de places, que les tâches prennent et rendent. Une tâche qui n'en trouve pas
// de libre attend. Il n'a pas de propriétaire : n'importe quelle tâche peut libérer une place, ce qui en
// fait aussi un signal d'une tâche à l'autre.
class Semaphore {
public:
    std::shared_ptr<SemaphoreState> state;
};

namespace sync_detail {

inline SemaphoreState& semaphore_of(const Semaphore& s, const char* where)
{
    if (!s.state) throw fault("sémaphore non créé : « Obtenir un sémaphore » le crée", where);
    return *s.state;
}

inline bool acquire_place(const Semaphore& sem, int32_t timeout_ms, bool interruptible, const char* where)
{
    SemaphoreState& s = semaphore_of(sem, where);
#if defined(FLRT_TASKS)
    std::unique_lock<std::mutex> lock(s.mutex);
    if (!watching::wait_until_ready(lock, s.released, timeout_ms, interruptible, [&] { return s.free > 0; },
                                    awaiting(sem.state, "attend une place", "du sémaphore", where, s.released)))
        return false;
#else
    (void)interruptible;
    if (s.free <= 0) {
        wait_in_vain(timeout_ms, named("le sémaphore", s.name) + " n'a pas de place libre", where);
        return false;
    }
#endif
    --s.free;
    return true;
}

}  // namespace sync_detail

// Le sémaphore de ce nom, ou un nouveau : places en tout (au moins 1), dont free libres au départ (toutes
// si free est négatif). Un sémaphore qui existe déjà garde les siennes.
inline Semaphore semaphore_obtain(int32_t places, int32_t free, const std::string& name, const char* where)
{
    if (places < 1) throw sync_detail::fault("un sémaphore a au moins une place (" + std::to_string(places) + " demandées)", where);
    if (free > places) throw sync_detail::fault("un sémaphore de " + std::to_string(places) + " places n'en a pas " + std::to_string(free) + " de libres", where);
    Semaphore sem;
    sem.state = sync_detail::obtain<SemaphoreState>(
        "sémaphore", name,
        [&] {
            std::shared_ptr<SemaphoreState> state = std::make_shared<SemaphoreState>();
            state->name = name;
            state->places = places;
            state->free = free < 0 ? places : free;
            return state;
        },
        where);
    return sem;
}

// Prend une place, au plus timeout_ms : vrai si le délai a passé sans qu'une place se libère.
inline bool semaphore_acquire(const Semaphore& sem, int32_t timeout_ms, const char* where)
{
    return !sync_detail::acquire_place(sem, timeout_ms, true, where);
}

// Rend une place. N'importe quelle tâche le peut ; au-delà des places du sémaphore, c'est une erreur.
inline void semaphore_release(const Semaphore& sem, const char* where)
{
    SemaphoreState& s = sync_detail::semaphore_of(sem, where);
    {
#if defined(FLRT_TASKS)
        const std::lock_guard<std::mutex> lock(s.mutex);
#endif
        if (s.free >= s.places)
            throw sync_detail::fault(sync_detail::named("le sémaphore", s.name) + " a toutes ses places libres (" + std::to_string(s.places) +
                                         ") : on ne libère que ce qu'on a pris",
                                     where);
        ++s.free;
#if defined(FLRT_TASKS)
        sync_detail::changed(s);
#endif
    }
#if defined(FLRT_TASKS)
    s.released.notify_all();
#endif
}

inline int32_t semaphore_free(const Semaphore& sem, const char* where)
{
    SemaphoreState& s = sync_detail::semaphore_of(sem, where);
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(s.mutex);
#endif
    return s.free;
}

inline std::string to_string(const Semaphore& sem)
{
    if (!sem.state) return "sémaphore non créé";
    return sync_detail::named("sémaphore", sem.state->name) + " (" + std::to_string(semaphore_free(sem, nullptr)) + " places libres sur " +
           std::to_string(sem.state->places) + ")";
}

// ----------------------------------------------------------------------------------------
// Barrières
// ----------------------------------------------------------------------------------------

struct BarrierState {
    std::string name;
    int32_t parties = 2;   // participants à chaque passage
    int32_t waiting = 0;   // arrivés au passage en cours
    uint64_t phase = 0;    // passages accomplis
#if defined(FLRT_TASKS)
    std::mutex mutex;
    std::condition_variable passed;
    int32_t sleepers = 0;
#endif
};

// Une barrière (rendez-vous) : N tâches s'y attendent, et repartent ensemble quand la dernière arrive. Elle
// sert ensuite au passage suivant.
class Barrier {
public:
    std::shared_ptr<BarrierState> state;
};

namespace sync_detail {

inline BarrierState& barrier_of(const Barrier& b, const char* where)
{
    if (!b.state) throw fault("barrière non créée : « Obtenir une barrière » la crée", where);
    return *b.state;
}

}  // namespace sync_detail

inline Barrier barrier_obtain(int32_t parties, const std::string& name, const char* where)
{
    if (parties < 1) throw sync_detail::fault("une barrière a au moins un participant (" + std::to_string(parties) + " demandés)", where);
    Barrier b;
    b.state = sync_detail::obtain<BarrierState>(
        "barrière", name,
        [&] {
            std::shared_ptr<BarrierState> state = std::make_shared<BarrierState>();
            state->name = name;
            state->parties = parties;
            return state;
        },
        where);
    return b;
}

// Arrive à la barrière, et attend les autres participants, au plus timeout_ms. last est vrai pour celui
// qui arrive le dernier, et fait repartir les autres. Rend vrai si le délai a passé avant que tous soient
// là : on quitte alors la barrière, qui ne compte plus cette arrivée.
inline bool barrier_wait(const Barrier& b, int32_t timeout_ms, bool& last, const char* where)
{
    BarrierState& s = sync_detail::barrier_of(b, where);
    last = false;
#if defined(FLRT_TASKS)
    std::unique_lock<std::mutex> lock(s.mutex);
    const uint64_t phase = s.phase;
    if (++s.waiting >= s.parties) {
        s.waiting = 0;
        ++s.phase;
        last = true;
        sync_detail::changed(s);
        lock.unlock();
        s.passed.notify_all();
        return false;
    }
    // Une erreur (un interblocage) quitte la barrière comme un délai dépassé : l'arrivée ne compte plus.
    struct Arrival {
        BarrierState& s;
        const uint64_t phase;
        ~Arrival()
        {
            if (s.phase == phase) --s.waiting;
        }
    } arrival{s, phase};
    return !watching::wait_until_ready(lock, s.passed, timeout_ms, true, [&] { return s.phase != phase; },
                                       sync_detail::awaiting(b.state, "attend les autres participants", "à la barrière", where, s.passed));
#else
    if (s.parties <= 1) {
        ++s.phase;
        last = true;
        return false;
    }
    sync_detail::wait_in_vain(timeout_ms, sync_detail::named("la barrière", s.name) + " attend " + std::to_string(s.parties) + " participants", where);
    return true;
#endif
}

inline std::string to_string(const Barrier& b)
{
    if (!b.state) return "barrière non créée";
    return sync_detail::named("barrière", b.state->name) + " (" + std::to_string(b.state->parties) + " participants)";
}

// ----------------------------------------------------------------------------------------
// Compteurs atomiques (0.34)
// ----------------------------------------------------------------------------------------

struct CounterState {
    std::string name;
#if defined(FLRT_TASKS)
    std::atomic<int32_t> value{0};
    std::atomic<int32_t> watchers{0};   // tâches qui attendent une valeur : sans elles, un changement ne prend aucun verrou
    std::mutex mutex;
    std::condition_variable changed;
    int32_t sleepers = 0;               // attentes sans délai, pour « Qui attend quoi »
#else
    int32_t value = 0;
#endif
};

// Un compteur atomique : un entier que plusieurs tâches changent sans verrou et sans rien perdre. Chaque
// opération (ajouter, écrire, remplacer si égal, garder le plus grand) se fait d'un seul tenant. Une tâche
// peut attendre qu'il atteigne une valeur, ou qu'il y retombe. Il déborde comme un entier : après
// 2147483647 vient −2147483648.
class Counter {
public:
    std::shared_ptr<CounterState> state;
};

namespace sync_detail {

inline CounterState& counter_of(const Counter& c, const char* where)
{
    if (!c.state) throw fault("compteur non créé : « Obtenir un compteur » le crée", where);
    return *c.state;
}

#if defined(FLRT_TASKS)
// La valeur vient de changer : réveille les tâches qui l'attendent, s'il y en a. (Qui attend s'annonce
// dans watchers avant de lire la valeur ; qui la change lit watchers après l'avoir changée : l'un des deux
// voit l'autre.)
inline void counter_changed(CounterState& s)
{
    if (s.watchers.load() == 0) return;
    {
        const std::lock_guard<std::mutex> lock(s.mutex);
        changed(s);
    }
    s.changed.notify_all();
}
#endif

// x + y, comme le fait le processeur : sans débordement indéfini.
inline int32_t wrapped_sum(int32_t x, int32_t y)
{
    return static_cast<int32_t>(static_cast<uint32_t>(x) + static_cast<uint32_t>(y));
}

}  // namespace sync_detail

// Le compteur de ce nom, ou un nouveau, qui part de initial. Un compteur qui existe déjà garde sa valeur.
inline Counter counter_obtain(int32_t initial, const std::string& name, const char* where)
{
    Counter c;
    c.state = sync_detail::obtain<CounterState>(
        "compteur", name,
        [&] {
            std::shared_ptr<CounterState> state = std::make_shared<CounterState>();
            state->name = name;
            state->value = initial;
            return state;
        },
        where);
    return c;
}

inline int32_t counter_get(const Counter& c, const char* where)
{
    CounterState& s = sync_detail::counter_of(c, where);
#if defined(FLRT_TASKS)
    return s.value.load();
#else
    return s.value;
#endif
}

// Ajoute step (négatif : retranche) et rend la nouvelle valeur ; previous reçoit celle d'avant.
inline int32_t counter_add(const Counter& c, int32_t step, int32_t& previous, const char* where)
{
    CounterState& s = sync_detail::counter_of(c, where);
#if defined(FLRT_TASKS)
    previous = s.value.fetch_add(step);
    sync_detail::counter_changed(s);
#else
    previous = s.value;
    s.value = sync_detail::wrapped_sum(s.value, step);
#endif
    return sync_detail::wrapped_sum(previous, step);
}

// Écrit value et rend la valeur d'avant.
inline int32_t counter_set(const Counter& c, int32_t value, const char* where)
{
    CounterState& s = sync_detail::counter_of(c, where);
#if defined(FLRT_TASKS)
    const int32_t previous = s.value.exchange(value);
    sync_detail::counter_changed(s);
#else
    const int32_t previous = s.value;
    s.value = value;
#endif
    return previous;
}

// Écrit desired si le compteur vaut expected, d'un seul tenant : vrai s'il a été remplacé. found reçoit la
// valeur trouvée. De quoi n'agir qu'une fois entre plusieurs tâches (0 devient 1 pour la première seulement).
inline bool counter_swap_if(const Counter& c, int32_t expected, int32_t desired, int32_t& found, const char* where)
{
    CounterState& s = sync_detail::counter_of(c, where);
    found = expected;
#if defined(FLRT_TASKS)
    if (!s.value.compare_exchange_strong(found, desired)) return false;
    sync_detail::counter_changed(s);
    return true;
#else
    found = s.value;
    if (s.value != expected) return false;
    s.value = desired;
    return true;
#endif
}

// Garde le plus grand (highest) ou le plus petit du compteur et de value, et rend ce que vaut alors le compteur.
inline int32_t counter_keep(const Counter& c, int32_t value, bool highest, const char* where)
{
    CounterState& s = sync_detail::counter_of(c, where);
    const auto better = [&](int32_t now) { return highest ? value > now : value < now; };
#if defined(FLRT_TASKS)
    int32_t now = s.value.load();
    while (better(now)) {
        if (!s.value.compare_exchange_weak(now, value)) continue;
        sync_detail::counter_changed(s);
        return value;
    }
    return now;
#else
    if (better(s.value)) s.value = value;
    return s.value;
#endif
}

// Attend que le compteur vaille au moins threshold (at_least), ou au plus threshold, au plus timeout_ms.
// Rend vrai si le délai a passé ; value reçoit ce que vaut le compteur à la fin de l'attente.
inline bool counter_wait(const Counter& c, bool at_least, int32_t threshold, int32_t timeout_ms, int32_t& value, const char* where)
{
    CounterState& s = sync_detail::counter_of(c, where);
#if defined(FLRT_TASKS)
    std::unique_lock<std::mutex> lock(s.mutex);
    struct Watching {
        CounterState& s;
        explicit Watching(CounterState& state) : s(state) { ++s.watchers; }
        Watching(const Watching&) = delete;
        Watching& operator=(const Watching&) = delete;
        ~Watching() { --s.watchers; }
    } watching_it(s);
    const auto reached = [&] {
        const int32_t now = s.value.load();
        return at_least ? now >= threshold : now <= threshold;
    };
    const auto describe = [&](Awaited& a) {
        sync_detail::awaiting(c.state, "attend que", "le compteur", where, s.changed)(a);
        a.detail = (at_least ? "atteigne " : "retombe à ") + std::to_string(threshold);
    };
    const bool came = watching::wait_until_ready(lock, s.changed, timeout_ms, true, reached, describe);
    value = s.value.load();
    return !came;
#else
    value = s.value;
    if (at_least ? s.value >= threshold : s.value <= threshold) return false;
    sync_detail::wait_in_vain(timeout_ms,
                              sync_detail::named("le compteur", s.name) + " vaut " + std::to_string(s.value) + ", et rien ne le fera " +
                                  (at_least ? "atteindre " : "retomber à ") + std::to_string(threshold),
                              where);
    return true;
#endif
}

inline std::string to_string(const Counter& c)
{
    if (!c.state) return "compteur non créé";
    return sync_detail::named("compteur", c.state->name) + " (" + std::to_string(counter_get(c, nullptr)) + ")";
}

// ----------------------------------------------------------------------------------------
// Section exclusive sur un verrou, un verrou lecteurs-écrivain ou un sémaphore
// ----------------------------------------------------------------------------------------

// Tient un verrou, ou une place d'un sémaphore, le temps d'une section exclusive, et le rend à la fin,
// même si une erreur l'interrompt. L'attente n'a pas de délai et ne tourne pas court : une section
// s'exécute entière, ou ne commence pas. Un verrou lecteurs-écrivain se tient pour écrire, ou pour lire
// (reading) : plusieurs sections de lecture s'exécutent alors en même temps.
class Hold {
public:
    Hold(const Mutex& m, const char* where) : mutex_(m)
    {
        sync_detail::lock_mutex(m, -1, false, where);
    }
    Hold(const RwLock& l, bool reading, const char* where) : rwlock_(l)
    {
        sync_detail::lock_rwlock(l, !reading, -1, false, where);
    }
    Hold(const Semaphore& s, const char* where) : semaphore_(s)
    {
#if defined(FLRT_TASKS)
        sync_detail::acquire_place(s, -1, false, where);
#else
        // Un seul fil d'exécution : une section qui ne trouve pas de place ne l'aura jamais.
        SemaphoreState& state = sync_detail::semaphore_of(s, where);
        if (state.free <= 0)
            throw sync_detail::fault(sync_detail::named("le sémaphore", state.name) + " n'a pas de place libre pour la section, et le programme n'a pas de tâche", where);
        --state.free;
#endif
    }
    Hold(const Hold&) = delete;
    Hold& operator=(const Hold&) = delete;
    ~Hold()
    {
        try {
            if (mutex_.state) mutex_unlock(mutex_, nullptr);
            if (rwlock_.state) rwlock_unlock(rwlock_, nullptr);
            if (semaphore_.state) semaphore_release(semaphore_, nullptr);
        } catch (...) {
            // Rendu par une autre voie (« Déverrouiller », « Libérer » dans la section) : rien de plus à rendre.
        }
    }

private:
    Mutex mutex_;
    RwLock rwlock_;
    Semaphore semaphore_;
};

}  // namespace flrt
