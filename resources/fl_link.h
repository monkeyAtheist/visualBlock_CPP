// fl_link.h — les liaisons dans les programmes générés par Filaire (famille Liaisons, 0.35) : port série,
// TCP, UDP, pipes nommés, programmes lancés. En-tête copié dans build/gen, avec link_transport.{h,cpp},
// quand un VI du projet s'en sert. Le type d'une connexion SSH (0.37) est déclaré ici ; ses blocs sont
// dans fl_ssh.h.
//
// Trois types de fils : la liaison (des octets dans les deux sens : un port série, une connexion TCP, un
// pipe nommé, un programme lancé dont on tient l'entrée et la sortie), l'écoute (un port TCP ou un pipe
// nommé où des clients se présentent) et le socket UDP. Chacun est une poignée : ses copies (les fils qui
// partent d'un même bloc, une variable, une entrée de sous-VI) désignent le même objet. Fermer l'une ferme
// les autres, et l'objet se ferme de lui-même quand plus rien ne le désigne.
//
// Une liaison porte des octets dans les deux sens ; une chaîne les contient, tels quels. Ce qui arrive
// attend dans la liaison jusqu'à ce qu'un bloc le lise : rien n'est perdu entre deux lectures, ni quand
// une lecture renonce parce que son délai a passé.
//
// Les délais. Un délai se compte en millisecondes : négatif, l'attente est sans fin ; 0, elle n'attend
// pas. Un délai qui passe n'est pas une erreur : le bloc le dit sur sa sortie « délai dépassé ? ». Dans
// une tâche priée de s'arrêter, l'attente tourne court, et le dit de la même façon.
//
// La fin. Quand l'autre bout ferme (le programme lancé a fini, le client s'est déconnecté), ce qui était
// arrivé se lit encore, puis les lectures disent « fermée ? » : plus rien ne viendra. Y écrire est alors
// une erreur.
//
// Les erreurs ont le code -10 (kLinkError), et leur message nomme la liaison et la cause. Une liaison
// rompue (câble débranché, connexion perdue) se ferme : les opérations suivantes échouent en le rappelant.
//
// Les tâches. Un fil d'exécution peut lire une liaison pendant qu'un autre y écrit. Deux lectures, ou
// deux écritures, passent l'une après l'autre, chacune entière. Fermer une liaison depuis une autre tâche
// fait tourner court ce qui s'y attend. En arrière-plan (« Recevoir dans une file », « Émettre depuis une
// file »), un fil de plus fait le travail pendant que le diagramme continue : il compte parmi les fils du
// programme pour « Qui attend quoi », et s'arrête avec la liaison, avec sa file, ou à la fin du programme.
// L'attente d'une liaison (des octets, un client) n'est pas de celles que « Qui attend quoi » surveille :
// ce qui la finit vient du dehors du programme.
#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"
#include "fl_sync.h"
#include "link_transport.h"

#if defined(FLRT_TASKS)
#include <atomic>
#include <condition_variable>
#include <mutex>
#include <system_error>
#include <thread>
#endif

namespace flrt {

// Code des erreurs de liaison.
constexpr int32_t kLinkError = -10;

struct LinkState;
struct ListenerState;
struct UdpState;

class Link {
public:
    std::shared_ptr<LinkState> state;   // nul : jamais ouverte
};

class Listener {
public:
    std::shared_ptr<ListenerState> state;
};

class Udp {
public:
    std::shared_ptr<UdpState> state;
};

// Une connexion SSH (0.37) : l'hôte, le compte, et la façon de s'y présenter. Elle ne tient rien d'ouvert :
// chaque bloc qui la reçoit lance le client ssh du système (fl_ssh.h). Une poignée comme les autres, nulle
// tant que « Connexion SSH » ne l'a pas créée ; ce qu'elle désigne ne change plus.
struct SshTarget {
    std::string host;                     // un nom, ou une adresse
    std::string user;                     // vide : celui que ssh choisit (le compte local, ou celui de ~/.ssh/config)
    int32_t port = 22;
    std::string key;                      // le fichier de la clé privée ; vide : celles que ssh trouve seul
    std::string password;                 // vide : pas de mot de passe (une clé) ; sinon donné à ssh quand il le demande
    std::string hostKey = "accept-new";   // accept-new, yes, no (StrictHostKeyChecking)
    int32_t connectMs = 10000;            // le délai de la connexion
};

class Ssh {
public:
    std::shared_ptr<const SshTarget> target;   // nul : jamais créée
};

namespace link_detail {

// Une liaison ne garde pas plus que cela en attendant une fin de ligne, une marque ou un nombre d'octets.
constexpr std::size_t kMaxUnit = std::size_t(16) << 20;

// Ce qu'il reste d'un délai.
class Deadline {
public:
    explicit Deadline(int32_t ms)
        : forever_(ms < 0), end_(std::chrono::steady_clock::now() + std::chrono::milliseconds(ms < 0 ? 0 : ms))
    {
    }

    // Les millisecondes qui restent, arrondies au-dessus : -1 sans fin, 0 une fois le délai passé.
    int left() const
    {
        if (forever_) return -1;
        const auto us = std::chrono::duration_cast<std::chrono::microseconds>(end_ - std::chrono::steady_clock::now()).count();
        return us <= 0 ? 0 : static_cast<int>((us + 999) / 1000);
    }

private:
    bool forever_;
    std::chrono::steady_clock::time_point end_;
};

// La durée d'une attente du système : ce qui reste du délai, par tranches quand quelque chose peut
// l'interrompre. Avec des tâches : 20 ms dans une tâche qui a un jeton d'arrêt, 50 ms sinon (une autre
// tâche peut fermer la liaison).
inline int slice(int left)
{
#if defined(FLRT_TASKS)
    const int most = current_stop().valid() ? 20 : 50;
    return left < 0 || left > most ? most : left;
#else
    return left;
#endif
}

// Les côtés d'un objet : un fil à la fois de chaque côté.
enum Side { kReading = 0, kWriting = 1, kControl = 2 };

#if defined(FLRT_TASKS)
struct Gate {
    std::mutex mutex;                  // protège les tours, la ressource (le pointeur) et la cause de la rupture
    std::condition_variable freed;     // un tour s'est libéré
    bool busy[3] = {false, false, false};
    std::atomic<bool> shut{false};     // fermeture demandée, ou liaison rompue : ce qui attend tourne court
    bool idle() const { return !busy[0] && !busy[1] && !busy[2]; }
};
#else
struct Gate {
    bool shut = false;
};
#endif

// Ce que partagent les copies d'une liaison, d'une écoute, d'un socket UDP.
template <typename Resource>
struct Shared {
    using Kind = Resource;
    std::string name;                     // « COM3 à 115200 bauds (8N1) » : pour les messages
    std::unique_ptr<Resource> resource;   // nul une fois fermé
    std::string lost;                     // rompu : pourquoi
    Gate gate;
};

template <typename State>
inline std::string title(const State& s)
{
    return std::string(State::kWhat) + " (" + s.name + ")";   // « liaison (le programme « sort ») »
}

template <typename State>
inline Error closed_error(const State& s, const char* where)
{
    return Error(kLinkError, title(s) + " : " + State::kClosed + (s.lost.empty() ? std::string() : " (" + s.lost + ")"), where ? where : "");
}

template <typename State>
inline Error failure(const State& s, const std::string& cause, const char* where)
{
    return Error(kLinkError, title(s) + " : " + cause, where ? where : "");
}

// L'objet est rompu : plus rien n'y passera. Rend l'erreur à lever. La ressource est rendue au système dès
// que plus aucun fil ne s'en sert (voir Use).
template <typename State>
inline Error broke(State& s, const std::string& cause, const char* where)
{
    {
#if defined(FLRT_TASKS)
        const std::lock_guard<std::mutex> lock(s.gate.mutex);
#endif
        if (s.lost.empty()) s.lost = cause;
        s.gate.shut = true;
    }
#if defined(FLRT_TASKS)
    s.gate.freed.notify_all();
#endif
    // La cause nomme presque toujours l'objet elle-même (« le programme « sort » ne lit plus son entrée ») : il
    // n'est alors pas nommé deux fois.
    const bool named = !s.name.empty() && cause.find(s.name) != std::string::npos;
    return Error(kLinkError, (named ? cause : title(s) + " : " + cause) + " ; " + State::kNowClosed, where ? where : "");
}

// Le tour d'un fil d'un côté d'un objet, le temps d'une opération. Le prendre attend, au plus le délai,
// que le fil qui l'a le rende ; held() dit s'il est pris. Lève une erreur si l'objet n'a jamais été ouvert,
// ou s'il est fermé.
template <typename State>
class Use {
public:
    Use(const std::shared_ptr<State>& state, int side, const Deadline& d, const char* where) : state_(state), side_(side)
    {
        if (!state_) throw Error(kLinkError, State::kNever, where ? where : "");
#if defined(FLRT_TASKS)
        std::unique_lock<std::mutex> lock(state_->gate.mutex);
        for (;;) {
            if (!state_->resource || state_->gate.shut.load()) throw closed_error(*state_, where);
            if (!state_->gate.busy[side_]) break;
            if (stop_requested()) return;
            const int left = d.left();
            if (left == 0) return;
            state_->gate.freed.wait_for(lock, std::chrono::milliseconds(left < 0 || left > 20 ? 20 : left));
        }
        state_->gate.busy[side_] = true;
#else
        (void)d;
        if (!state_->resource || state_->gate.shut) throw closed_error(*state_, where);
#endif
        resource_ = state_->resource.get();
    }

    ~Use()
    {
        if (!resource_) return;
        std::unique_ptr<typename State::Kind> doomed;   // détruit hors du verrou
#if defined(FLRT_TASKS)
        {
            const std::lock_guard<std::mutex> lock(state_->gate.mutex);
            state_->gate.busy[side_] = false;
            if (!state_->lost.empty() && state_->gate.idle()) doomed = std::move(state_->resource);
        }
        state_->gate.freed.notify_all();
#else
        if (!state_->lost.empty()) doomed = std::move(state_->resource);
#endif
    }

    Use(const Use&) = delete;
    Use& operator=(const Use&) = delete;

    bool held() const { return resource_ != nullptr; }
    typename State::Kind& resource() const { return *resource_; }
    State& state() const { return *state_; }
    // La fermeture est demandée d'ailleurs, ou l'objet vient de se rompre : l'opération tourne court.
    bool interrupted() const
    {
#if defined(FLRT_TASKS)
        return state_->gate.shut.load();
#else
        return state_->gate.shut;
#endif
    }

private:
    std::shared_ptr<State> state_;
    int side_;
    typename State::Kind* resource_ = nullptr;
};

// Ferme l'objet : ce qui s'y attend tourne court, puis la ressource est rendue au système.
template <typename State>
inline void close(const std::shared_ptr<State>& state)
{
    if (!state) return;
    std::unique_ptr<typename State::Kind> doomed;   // détruit hors du verrou
#if defined(FLRT_TASKS)
    {
        std::unique_lock<std::mutex> lock(state->gate.mutex);
        if (!state->resource) return;
        state->gate.shut = true;
        state->gate.freed.notify_all();
        // Les opérations en cours voient la fermeture à leur prochaine tranche d'attente.
        state->gate.freed.wait(lock, [&] { return state->gate.idle(); });
        doomed = std::move(state->resource);
    }
#else
    state->gate.shut = true;
    doomed = std::move(state->resource);
#endif
}

template <typename State>
inline bool is_open(const std::shared_ptr<State>& state)
{
    if (!state) return false;
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(state->gate.mutex);
    return state->resource != nullptr && !state->gate.shut.load();
#else
    return state->resource != nullptr && !state->gate.shut;
#endif
}

template <typename State>
inline std::string described(const std::shared_ptr<State>& state)
{
    if (!state) return std::string(State::kWhat) + " " + State::kClosed;
    return std::string(State::kWhat) + " " + (is_open(state) ? State::kOpen : State::kClosed) + " (" + state->name + ")";
}

#if defined(FLRT_TASKS)

// Un travail en arrière-plan sur une liaison : la réception vers une file, l'émission depuis une file. Son
// fil d'exécution a son propre jeton d'arrêt : le fermer, c'est le lui demander.
struct Worker {
    std::string name;                    // vide : « Qui attend quoi » le nomme par title
    std::string title;                   // « la réception en arrière-plan (COM3 à 115200 bauds (8N1)) »
    std::string of;                      // « de la réception en arrière-plan (…) » : ce dont on attend la fin
    std::mutex mutex;
    std::condition_variable changed;     // il a fini
    int32_t sleepers = 0;                // qui attend sa fin sans délai
    bool done = false;
    std::string error;                   // ce qui l'a arrêté, s'il ne s'est pas arrêté de lui-même
    StopToken stop = StopToken::make();
};

// Les travaux en arrière-plan du programme. Jamais détruit : à la sortie du programme, rien ne dépend de
// l'ordre dans lequel les variables statiques disparaissent.
struct Backstage {
    std::mutex mutex;
    std::vector<std::weak_ptr<Worker>> workers;
    bool hooked = false;
};

inline Backstage& backstage()
{
    static Backstage* const b = new Backstage();
    return *b;
}

// À la sortie du programme : les travaux en arrière-plan sont priés de s'arrêter, et ont deux secondes
// pour le faire. Leurs fils ne trouvent pas le programme à moitié défait.
inline void backstage_shutdown()
{
    std::vector<std::shared_ptr<Worker>> all;
    {
        Backstage& b = backstage();
        const std::lock_guard<std::mutex> lock(b.mutex);
        for (const std::weak_ptr<Worker>& w : b.workers)
            if (std::shared_ptr<Worker> worker = w.lock()) all.push_back(std::move(worker));
    }
    for (const std::shared_ptr<Worker>& w : all) w->stop.request();
    const auto limit = std::chrono::steady_clock::now() + std::chrono::seconds(2);
    for (const std::shared_ptr<Worker>& w : all) {
        std::unique_lock<std::mutex> lock(w->mutex);
        w->changed.wait_until(lock, limit, [&] { return w->done; });
    }
}

// Un travail en arrière-plan, pas encore lancé : what (« la réception en arrière-plan », « l'émission en
// arrière-plan ») sur la liaison link. Son nom est fait ici, avant que qui que ce soit d'autre le voie.
inline std::shared_ptr<Worker> make_worker(const std::string& what, const std::string& link)
{
    const std::shared_ptr<Worker> worker = std::make_shared<Worker>();
    worker->title = what + " (" + link + ")";
    worker->of = "de " + worker->title;
    return worker;
}

// Lance f dans un fil détaché, qui ne commence qu'une fois détaché (0.62). Sous Windows, les fils de MinGW-w64 (winpthreads,
// jusqu'à son correctif d'octobre 2026) recyclent la fiche d'un fil que l'on détache alors qu'il a déjà fini, pendant que ce
// fil la tient encore : le fil créé juste après peut alors ne jamais exécuter sa fonction, ou planter le programme. Un fil
// qui n'a pas commencé n'a pas fini : cette porte ne fait rien d'autre.
template <typename F>
inline void launch_detached(F f)
{
    const auto gate = std::make_shared<std::atomic<bool>>(false);
    std::thread t([gate, run = std::move(f)]() mutable {
        while (!gate->load()) std::this_thread::yield();
        run();
    });
    try {
        t.detach();
    } catch (const std::system_error&) {
        gate->store(true);   // il ne se détache pas : on l'attend, plutôt que de laisser derrière soi un fil à joindre
        t.join();
        return;
    }
    gate->store(true);
}

// Lance un travail en arrière-plan : body() dans un fil à lui, inscrit parmi les fils du programme sous son
// nom.
template <typename Body>
inline void launch(const std::shared_ptr<Worker>& worker, Body body)
{
    {
        Backstage& b = backstage();
        const std::lock_guard<std::mutex> lock(b.mutex);
        b.workers.erase(std::remove_if(b.workers.begin(), b.workers.end(), [](const std::weak_ptr<Worker>& w) { return w.expired(); }),
                        b.workers.end());
        b.workers.push_back(worker);
        if (!b.hooked) {
            b.hooked = true;
            std::atexit(backstage_shutdown);
        }
    }
    const std::shared_ptr<Party> party = watching::admit(worker->title.c_str());
    try {
        launch_detached([worker, party, body]() mutable {
            watching::seat().party = party;
            current_stop() = worker->stop;
            std::string error;
            try {
                body();
            } catch (const Error& e) {
                error = e.message;
            } catch (const std::exception& e) {
                error = e.what();
            } catch (...) {
                error = "erreur inconnue";
            }
            watching::release_held(*party);
            {
                const std::lock_guard<std::mutex> lock(worker->mutex);
                worker->error = error;
                worker->done = true;
                sync_detail::changed(*worker);
            }
            worker->changed.notify_all();
            watching::leave(*party);
        });
    } catch (...) {
        watching::leave(*party);   // le système refuse un fil de plus : sa fiche ne compte plus
        {
            const std::lock_guard<std::mutex> lock(worker->mutex);
            worker->done = true;
        }
        throw;
    }
}

#endif  // FLRT_TASKS

}  // namespace link_detail

// ----------------------------------------------------------------------------------------
// Les états
// ----------------------------------------------------------------------------------------

struct LinkState : link_detail::Shared<fl::link::Stream> {
    static constexpr const char* kWhat = "liaison";
    static constexpr const char* kOpen = "ouverte";
    static constexpr const char* kClosed = "fermée";
    static constexpr const char* kNowClosed = "la liaison est fermée";
    static constexpr const char* kNever =
        "liaison jamais ouverte : câblez la sortie d'un bloc qui en ouvre une (« Ouvrir un port série », « Se connecter »…)";

    std::string kind;            // « port série », « connexion TCP », « pipe nommé », « programme »
    std::string local, remote;   // les deux bouts d'une connexion TCP
    // Le côté lecture : à qui en a le tour.
    std::string input;           // ce qui est arrivé, et qu'aucun bloc n'a encore lu
    std::string scannedFor;      // la marque déjà cherchée dans input…
    std::size_t scanned = 0;     // … et jusqu'où
    bool ended = false;          // l'autre bout a fermé : plus rien ne viendra
    // Le côté écriture.
    bool finished = false;       // l'émission est finie
#if defined(FLRT_TASKS)
    // Sous le verrou des tours.
    std::shared_ptr<link_detail::Worker> receiver, emitter;
#endif
};

struct ListenerState : link_detail::Shared<fl::link::Listener> {
    static constexpr const char* kWhat = "écoute";
    static constexpr const char* kOpen = "ouverte";
    static constexpr const char* kClosed = "fermée";
    static constexpr const char* kNowClosed = "l'écoute est fermée";
    static constexpr const char* kNever = "écoute jamais ouverte : câblez la sortie de « Écouter un port » ou de « Créer un pipe nommé »";

    std::string kind;   // « connexion TCP », « pipe nommé » : ce que sont ses clients
    int32_t port = 0;
};

struct UdpState : link_detail::Shared<fl::link::Datagrams> {
    static constexpr const char* kWhat = "socket UDP";
    static constexpr const char* kOpen = "ouvert";
    static constexpr const char* kClosed = "fermé";
    static constexpr const char* kNowClosed = "le socket est fermé";
    static constexpr const char* kNever = "socket UDP jamais ouvert : câblez la sortie de « Ouvrir un socket UDP »";

    int32_t port = 0;
};

inline std::string to_string(const Link& link) { return link_detail::described(link.state); }
inline std::string to_string(const Listener& listener) { return link_detail::described(listener.state); }
inline std::string to_string(const Udp& udp) { return link_detail::described(udp.state); }
// Une connexion SSH se dit par son compte et son hôte, jamais par son mot de passe.
inline std::string to_string(const Ssh& ssh)
{
    if (!ssh.target) return "connexion SSH non créée";
    const SshTarget& t = *ssh.target;
    return "connexion SSH vers " + (t.user.empty() ? std::string() : t.user + "@") + t.host + (t.port == 22 ? std::string() : ", port " + std::to_string(t.port));
}

namespace link_detail {

inline Link make_link(std::unique_ptr<fl::link::Stream> stream, const char* kind)
{
    Link link;
    link.state = std::make_shared<LinkState>();
    link.state->name = stream->name();
    link.state->kind = kind;
    link.state->local = stream->local();
    link.state->remote = stream->remote();
    link.state->resource = std::move(stream);
    return link;
}

// La fin de ligne d'un bloc : lf, crlf, cr ; tout autre texte se prend tel quel.
inline std::string eol_text(const std::string& eol, const char* where)
{
    if (eol == "lf") return "\n";
    if (eol == "crlf") return "\r\n";
    if (eol == "cr") return "\r";
    if (eol.empty()) throw Error(kBadValue, "la fin de ligne est vide", where ? where : "");
    return eol;
}

// Retire du tampon d'entrée ses n premiers octets, moins les skip derniers, que l'on jette (une marque).
inline std::string take(LinkState& s, std::size_t n, std::size_t skip = 0)
{
    std::string out = s.input.substr(0, n - skip);
    s.input.erase(0, n);
    s.scanned = 0;
    return out;
}

enum class Outcome { Got, TimedOut, Closed };

// Lit jusqu'à ce que ready(s, out) trouve dans le tampon d'entrée de quoi répondre : il le retire alors du
// tampon, le range dans out et rend vrai. Le tour de lecture est tenu. Closed : l'autre bout a fermé, ou la
// liaison se ferme, et il ne restait rien à rendre.
template <typename Ready>
inline Outcome read_unit(const Use<LinkState>& use, const Deadline& d, Ready ready, std::string& out, const char* where)
{
    LinkState& s = use.state();
    char buffer[8192];
    for (;;) {
        if (ready(s, out)) return Outcome::Got;
        if (s.ended || use.interrupted()) return Outcome::Closed;
        if (s.input.size() > kMaxUnit)
            throw failure(s, "plus de 16 Mo reçus sans la fin de ligne ou la marque attendue : « Vider l'entrée » jette ce qui attend", where);
        const int left = stop_requested() ? 0 : d.left();
        bool closed = false;
        std::size_t n = 0;
        try {
            n = use.resource().receive(buffer, sizeof buffer, slice(left), closed);
        } catch (const fl::link::Failure& e) {
            throw broke(s, e.what(), where);
        }
        if (n > 0)
            s.input.append(buffer, n);
        else if (closed)
            s.ended = true;   // ready a une dernière chance : rendre ce qui reste, même incomplet
        else if (left == 0)
            return Outcome::TimedOut;
    }
}

// Ce que cherchent les lectures.
struct Any {   // ce qui est arrivé, au plus most octets
    std::size_t most;
    bool operator()(LinkState& s, std::string& out) const
    {
        if (s.input.empty()) return false;
        out = take(s, (std::min)(most, s.input.size()));
        return true;
    }
};

struct Exactly {   // count octets ; à la fin du flux, ce qui reste
    std::size_t count;
    bool operator()(LinkState& s, std::string& out) const
    {
        if (s.input.size() < count && !(s.ended && !s.input.empty())) return false;
        out = take(s, (std::min)(count, s.input.size()));
        return true;
    }
};

struct Until {   // jusqu'à la marque, rendue ou non ; à la fin du flux, ce qui reste
    const std::string& mark;
    bool keep;        // la marque fait partie de ce qui est rendu
    bool stripCr;     // un CR devant la marque part avec elle (une fin de ligne LF lit aussi CRLF)
    bool operator()(LinkState& s, std::string& out) const
    {
        if (s.scannedFor != mark) {
            s.scannedFor = mark;
            s.scanned = 0;
        }
        const std::size_t at = s.input.find(mark, s.scanned);
        if (at == std::string::npos) {
            // La marque peut être à cheval sur ce qui est arrivé et ce qui arrivera.
            s.scanned = s.input.size() >= mark.size() ? s.input.size() - mark.size() + 1 : 0;
            if (!s.ended || s.input.empty()) return false;
            out = take(s, s.input.size());
            return true;
        }
        out = take(s, at + mark.size(), keep ? 0 : mark.size());
        if (stripCr && !keep && !out.empty() && out.back() == '\r') out.pop_back();
        return true;
    }
};

// Pendant qu'une réception en arrière-plan lit la liaison, les blocs n'y lisent pas : ils se partageraient
// ce qui arrive. (Le fil de la réception, lui, passe : c'est son jeton d'arrêt qui le fait reconnaître.)
inline void reading_allowed(const Link& link, const char* where)
{
#if defined(FLRT_TASKS)
    if (!link.state) return;
    LinkState& s = *link.state;
    const std::lock_guard<std::mutex> lock(s.gate.mutex);
    const std::shared_ptr<Worker>& w = s.receiver;
    if (!w || current_stop().state() == w->stop.state()) return;
    const std::lock_guard<std::mutex> inner(w->mutex);
    if (!w->done) throw failure(s, "sa réception se fait en arrière-plan : ce qui arrive se lit dans la file, ou le notificateur", where);
#else
    (void)link;
    (void)where;
#endif
}

// Une lecture entière : le tour, puis la lecture. Rend vrai si le délai a passé (ou si la tâche est priée
// de s'arrêter) sans que la lecture aboutisse ; closed : plus rien ne viendra.
template <typename Ready>
inline bool read(const Link& link, int32_t timeout_ms, Ready ready, std::string& out, bool& closed, const char* where)
{
    out.clear();
    closed = false;
    reading_allowed(link, where);
    const Deadline d(timeout_ms);
    const Use<LinkState> use(link.state, kReading, d, where);
    if (!use.held()) return true;
    const Outcome o = read_unit(use, d, ready, out, where);
    closed = o == Outcome::Closed;
    return o == Outcome::TimedOut;
}

// Écrit tout, le tour d'écriture tenu. Rend faux si le délai passe (ou si la tâche est priée de
// s'arrêter, ou si la liaison se ferme) avant que tout soit parti.
inline bool write_all(const Use<LinkState>& use, const std::string& data, const Deadline& d, const char* where)
{
    LinkState& s = use.state();
    if (s.finished) throw failure(s, "l'émission est finie : on n'y écrit plus", where);
    std::size_t done = 0;
    try {
        while (done < data.size()) {
            if (use.interrupted()) return false;
            const int left = stop_requested() ? 0 : d.left();
            const std::size_t n = use.resource().send(data.data() + done, data.size() - done, slice(left));
            done += n;
            if (n == 0 && left == 0) return false;
        }
        for (;;) {
            if (use.interrupted()) return false;
            const int left = stop_requested() ? 0 : d.left();
            if (use.resource().flush(slice(left))) return true;
            if (left == 0) return false;
        }
    } catch (const fl::link::Failure& e) {
        throw broke(s, e.what(), where);
    }
}

inline bool write(const Link& link, const std::string& data, int32_t timeout_ms, const char* where)
{
    const Deadline d(timeout_ms);
    const Use<LinkState> use(link.state, kWriting, d, where);
    if (!use.held()) return true;
    return !write_all(use, data, d, where);
}

}  // namespace link_detail

// ----------------------------------------------------------------------------------------
// Ouvrir, fermer
// ----------------------------------------------------------------------------------------

// « Ouvrir un port série ». Un port câblé, s'il n'est pas vide, remplace celui des propriétés.
inline Link link_serial_open(const std::string& wired, const std::string& preset, int32_t baud, int32_t bits, int32_t stop,
                             const std::string& parity, const std::string& flow, bool dtr, bool rts, const char* where)
{
    fl::link::SerialSettings c;
    c.port = wired.empty() ? preset : wired;
    c.baud = baud;
    c.bits = bits;
    c.stop = stop;
    c.parity = parity;
    c.flow = flow;
    c.dtr = dtr;
    c.rts = rts;
    try {
        return link_detail::make_link(fl::link::openSerial(c), "port série");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, std::string("ouverture du port série impossible : ") + e.what(), where ? where : "");
    }
}

inline std::vector<std::string> link_serial_ports(const char* where)
{
    try {
        return fl::link::serialPorts();
    } catch (const std::exception& e) {
        throw Error(kLinkError, std::string("liste des ports série impossible : ") + e.what(), where ? where : "");
    }
}

// « Se connecter (TCP) ». Le délai est celui de la connexion ; négatif : aussi longtemps que le système insiste.
inline Link link_tcp_connect(const std::string& host, int32_t port, int32_t timeout_ms, const char* where)
{
    try {
        return link_detail::make_link(fl::link::connectTcp(host, port, timeout_ms), "connexion TCP");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, std::string("connexion impossible : ") + e.what(), where ? where : "");
    }
}

// « Ouvrir un pipe nommé » : attend, au plus le délai, que le serveur l'ait créé et qu'il soit libre. Rend
// vrai si le délai passe : la liaison n'est pas ouverte.
inline bool link_pipe_open(const std::string& name, int32_t timeout_ms, Link& link, const char* where)
{
    link = Link();
    const link_detail::Deadline d(timeout_ms);
    try {
        for (;;) {
            const int left = stop_requested() ? 0 : d.left();
            std::unique_ptr<fl::link::Stream> stream = fl::link::openPipe(name, link_detail::slice(left));
            if (stream) {
                link = link_detail::make_link(std::move(stream), "pipe nommé");
                return false;
            }
            if (left == 0) return true;
        }
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, std::string("ouverture du pipe impossible : ") + e.what(), where ? where : "");
    }
}

// « Lancer un programme ».
inline Link link_process_start(const std::string& command, const std::string& directory, bool merge, const char* where)
{
    fl::link::ProcessSettings c;
    c.command = command;
    c.directory = directory;
    c.mergeErrors = merge;
    try {
        const Guard guard(Lock::System);   // le programme lancé reçoit l'environnement : personne ne le modifie pendant ce temps
        return link_detail::make_link(fl::link::startProcess(c), "programme");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, "lancement de « " + command + " » impossible : " + e.what(), where ? where : "");
    }
}

// « Lancer avec des arguments » (0.36) : sans interpréteur. Le programme reçoit chaque argument tel
// quel, quoi qu'il contienne : des espaces, des guillemets, un « & ».
inline Link link_process_start_args(const std::string& program, const std::vector<std::string>& arguments, const std::string& directory, bool merge,
                                    const char* where)
{
    if (program.find_first_not_of(" \t\r\n") == std::string::npos)
        throw Error(kLinkError, "lancement impossible : le nom du programme est vide", where ? where : "");
    fl::link::ProcessSettings c;
    c.program = program;
    c.arguments = arguments;
    c.directory = directory;
    c.mergeErrors = merge;
    try {
        const Guard guard(Lock::System);
        return link_detail::make_link(fl::link::startProcess(c), "programme");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, "lancement de « " + program + " » impossible : " + e.what(), where ? where : "");
    }
}

// Ferme la liaison, et avec elle toutes ses copies. Fermer une liaison fermée ne fait rien. Ce qui s'y
// fait en arrière-plan s'arrête.
inline void link_close(const Link& link)
{
    if (!link.state) return;
#if defined(FLRT_TASKS)
    {
        const std::lock_guard<std::mutex> lock(link.state->gate.mutex);
        if (link.state->receiver) link.state->receiver->stop.request();
        if (link.state->emitter) link.state->emitter->stop.request();
    }
#endif
    link_detail::close(link.state);
}

// Ouverte, c'est-à-dire ni fermée, ni rompue. L'autre bout peut avoir fermé : une lecture le dit.
inline bool link_is_open(const Link& link) { return link_detail::is_open(link.state); }

// « À propos de la liaison ».
inline void link_info(const Link& link, std::string& name, std::string& kind, std::string& local, std::string& remote, const char* where)
{
    if (!link.state) throw Error(kLinkError, LinkState::kNever, where ? where : "");
    name = link.state->name;
    kind = link.state->kind;
    local = link.state->local;
    remote = link.state->remote;
}

// ----------------------------------------------------------------------------------------
// Lire, écrire
// ----------------------------------------------------------------------------------------

// « Lire » : ce qui est arrivé, au plus most octets, en attendant le premier.
inline bool link_read(const Link& link, int32_t most, int32_t timeout_ms, std::string& data, bool& closed, const char* where)
{
    if (most < 1) throw Error(kBadValue, "« au plus » vaut " + std::to_string(most) + " : un nombre d'octets d'au moins 1 est attendu", where ? where : "");
    return link_detail::read(link, timeout_ms, link_detail::Any{static_cast<std::size_t>(most)}, data, closed, where);
}

// « Lire des octets » : count octets exactement ; à la fin du flux, ce qui reste. Un délai qui passe ne
// rend rien : ce qui est arrivé attend la lecture suivante.
inline bool link_read_exact(const Link& link, int32_t count, int32_t timeout_ms, std::string& data, bool& closed, const char* where)
{
    if (count < 1 || static_cast<std::size_t>(count) > link_detail::kMaxUnit)
        throw Error(kBadValue, "« nombre » vaut " + std::to_string(count) + " : de 1 à 16 777 216 octets", where ? where : "");
    return link_detail::read(link, timeout_ms, link_detail::Exactly{static_cast<std::size_t>(count)}, data, closed, where);
}

// « Lire une ligne » : jusqu'à la fin de ligne, rendue sans elle.
inline bool link_read_line(const Link& link, const std::string& eol, int32_t timeout_ms, std::string& line, bool& closed, const char* where)
{
    const std::string mark = link_detail::eol_text(eol, where);
    return link_detail::read(link, timeout_ms, link_detail::Until{mark, false, mark == "\n"}, line, closed, where);
}

// « Lire jusqu'à » : jusqu'à la marque, rendue avec ce qui la précède si keep.
inline bool link_read_until(const Link& link, const std::string& mark, bool keep, int32_t timeout_ms, std::string& data, bool& closed,
                            const char* where)
{
    if (mark.empty()) throw Error(kBadValue, "la marque est vide", where ? where : "");
    return link_detail::read(link, timeout_ms, link_detail::Until{mark, keep, false}, data, closed, where);
}

// « Écrire » : rend vrai si le délai passe avant que tout soit parti.
inline bool link_write(const Link& link, const std::string& data, int32_t timeout_ms, const char* where)
{
    return link_detail::write(link, data, timeout_ms, where);
}

// « Écrire une ligne » : le texte, puis la fin de ligne.
inline bool link_write_line(const Link& link, const std::string& line, const std::string& eol, int32_t timeout_ms, const char* where)
{
    return link_detail::write(link, line + link_detail::eol_text(eol, where), timeout_ms, where);
}

// « Demander » : écrit la question, puis lit la ligne de la réponse, sans qu'une autre tâche puisse lire
// ou écrire entre les deux. Le délai couvre l'ensemble.
inline bool link_query(const Link& link, const std::string& question, const std::string& eol, int32_t timeout_ms, std::string& answer,
                       bool& closed, const char* where)
{
    answer.clear();
    closed = false;
    const std::string mark = link_detail::eol_text(eol, where);
    link_detail::reading_allowed(link, where);
    const link_detail::Deadline d(timeout_ms);
    const link_detail::Use<LinkState> reading(link.state, link_detail::kReading, d, where);
    if (!reading.held()) return true;
    {
        const link_detail::Use<LinkState> writing(link.state, link_detail::kWriting, d, where);
        if (!writing.held() || !link_detail::write_all(writing, question + mark, d, where)) return true;
    }
    const link_detail::Outcome o = link_detail::read_unit(reading, d, link_detail::Until{mark, false, mark == "\n"}, answer, where);
    closed = o == link_detail::Outcome::Closed;
    return o == link_detail::Outcome::TimedOut;
}

// « Octets en attente » : ce qui est arrivé, et qu'aucun bloc n'a encore lu.
inline int32_t link_pending(const Link& link, const char* where)
{
    link_detail::reading_allowed(link, where);
    const link_detail::Use<LinkState> use(link.state, link_detail::kReading, link_detail::Deadline(-1), where);
    if (!use.held()) return 0;
    LinkState& s = use.state();
    std::size_t waiting = 0;
    try {
        waiting = s.ended ? 0 : use.resource().pending();
    } catch (const fl::link::Failure& e) {
        throw link_detail::broke(s, e.what(), where);
    }
    const std::size_t all = s.input.size() + waiting;
    return all > 2147483647u ? 2147483647 : static_cast<int32_t>(all);
}

// « Vider l'entrée » : jette ce qui est arrivé et n'a pas été lu.
inline void link_discard(const Link& link, const char* where)
{
    link_detail::reading_allowed(link, where);
    const link_detail::Use<LinkState> use(link.state, link_detail::kReading, link_detail::Deadline(-1), where);
    if (!use.held()) return;
    LinkState& s = use.state();
    s.input.clear();
    s.scanned = 0;
    try {
        if (!s.ended) use.resource().discard();
    } catch (const fl::link::Failure& e) {
        throw link_detail::broke(s, e.what(), where);
    }
}

// « Finir l'émission » : ce qui reste à partir a le délai pour le faire, puis l'autre bout lit la fin du
// flux ; la réception reste ouverte. Rend vrai si le délai passe : l'émission n'est pas finie.
inline bool link_finish(const Link& link, int32_t timeout_ms, const char* where)
{
    const link_detail::Deadline d(timeout_ms);
    const link_detail::Use<LinkState> use(link.state, link_detail::kWriting, d, where);
    if (!use.held()) return true;
    LinkState& s = use.state();
    if (s.finished) return false;
    if (!link_detail::write_all(use, std::string(), d, where)) return true;
    bool done = false;
    try {
        done = use.resource().finish();
    } catch (const fl::link::Failure& e) {
        throw link_detail::broke(s, e.what(), where);
    }
    if (!done) throw link_detail::failure(s, "l'émission ne se finit pas à part sur un " + s.kind + " : fermez la liaison", where);
    s.finished = true;
    return false;
}

// ----------------------------------------------------------------------------------------
// Port série
// ----------------------------------------------------------------------------------------

namespace link_detail {

// Une opération qui ne lit ni n'écrit : les lignes d'un port série, l'état d'un programme lancé.
template <typename Body>
inline void control(const Link& link, const char* needs, bool (fl::link::Stream::*is)() const, Body body, const char* where)
{
    const Use<LinkState> use(link.state, kControl, Deadline(-1), where);
    if (!use.held()) return;
    if (!(use.resource().*is)()) throw failure(use.state(), std::string("ce bloc demande ") + needs, where);
    try {
        body(use);
    } catch (const fl::link::Failure& e) {
        throw failure(use.state(), e.what(), where);
    }
}

}  // namespace link_detail

// « Régler DTR et RTS ».
inline void link_serial_set_lines(const Link& link, bool dtr, bool rts, const char* where)
{
    link_detail::control(link, "un port série", &fl::link::Stream::serial,
                         [&](const link_detail::Use<LinkState>& use) { use.resource().setLines(dtr, rts); }, where);
}

// « Lignes du port série » : ce que tient l'autre bout.
inline void link_serial_lines(const Link& link, bool& cts, bool& dsr, bool& dcd, bool& ri, const char* where)
{
    cts = dsr = dcd = ri = false;
    link_detail::control(link, "un port série", &fl::link::Stream::serial,
                         [&](const link_detail::Use<LinkState>& use) { use.resource().lines(cts, dsr, dcd, ri); }, where);
}

// « Envoyer un break » : la ligne d'émission tenue à zéro pendant ms millisecondes, de 1 à 5000.
inline void link_serial_break(const Link& link, int32_t ms, const char* where)
{
    if (ms < 1 || ms > 5000) throw Error(kBadValue, "un break dure de 1 à 5000 ms (reçu " + std::to_string(ms) + ")", where ? where : "");
    link_detail::control(link, "un port série", &fl::link::Stream::serial,
                         [&](const link_detail::Use<LinkState>& use) { use.resource().sendBreak(ms); }, where);
}

// ----------------------------------------------------------------------------------------
// Programme lancé
// ----------------------------------------------------------------------------------------

// « Attendre la fin du programme » : rend vrai si le délai passe ; sinon code reçoit son code de sortie.
inline bool link_process_wait(const Link& link, int32_t timeout_ms, int32_t& code, const char* where)
{
    code = 0;
    const link_detail::Deadline d(timeout_ms);
    for (;;) {
        // Le tour est rendu entre deux tranches : une autre tâche peut arrêter le programme pendant l'attente.
        const int left = stop_requested() ? 0 : d.left();
        bool ended = false;
        link_detail::control(link, "un programme lancé", &fl::link::Stream::process,
                             [&](const link_detail::Use<LinkState>& use) {
                                 int value = 0;
                                 ended = use.resource().exited(link_detail::slice(left), value);
                                 if (ended) code = static_cast<int32_t>(value);
                             },
                             where);
        if (ended) return false;
        if (left == 0) return true;
    }
}

// « Arrêter le programme ».
inline void link_process_stop(const Link& link, const char* where)
{
    link_detail::control(link, "un programme lancé", &fl::link::Stream::process,
                         [&](const link_detail::Use<LinkState>& use) { use.resource().terminate(); }, where);
}

// ----------------------------------------------------------------------------------------
// Écouter : TCP, pipes nommés
// ----------------------------------------------------------------------------------------

namespace link_detail {

inline Listener make_listener(std::unique_ptr<fl::link::Listener> listener, const char* kind)
{
    Listener out;
    out.state = std::make_shared<ListenerState>();
    out.state->name = listener->name();
    out.state->kind = kind;
    out.state->port = static_cast<int32_t>(listener->port());
    out.state->resource = std::move(listener);
    return out;
}

}  // namespace link_detail

// « Écouter un port (TCP) ». address vide : toutes les interfaces ; port 0 : un port libre, que rend port.
inline Listener link_tcp_listen(int32_t port, const std::string& address, int32_t& actual, const char* where)
{
    try {
        Listener listener = link_detail::make_listener(fl::link::listenTcp(address, port), "connexion TCP");
        actual = listener.state->port;
        return listener;
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, std::string("écoute impossible : ") + e.what(), where ? where : "");
    }
}

// « Créer un pipe nommé ».
inline Listener link_pipe_listen(const std::string& name, const char* where)
{
    try {
        return link_detail::make_listener(fl::link::listenPipe(name), "pipe nommé");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, std::string("création du pipe impossible : ") + e.what(), where ? where : "");
    }
}

// « Attendre un client » : rend vrai si le délai passe sans qu'un client se présente.
inline bool link_accept(const Listener& listener, int32_t timeout_ms, Link& client, const char* where)
{
    client = Link();
    const link_detail::Deadline d(timeout_ms);
    const link_detail::Use<ListenerState> use(listener.state, link_detail::kReading, d, where);
    if (!use.held()) return true;
    try {
        for (;;) {
            if (use.interrupted()) return true;
            const int left = stop_requested() ? 0 : d.left();
            std::unique_ptr<fl::link::Stream> stream = use.resource().accept(link_detail::slice(left));
            if (stream) {
                client = link_detail::make_link(std::move(stream), use.state().kind.c_str());
                return false;
            }
            if (left == 0) return true;
        }
    } catch (const fl::link::Failure& e) {
        throw link_detail::broke(use.state(), e.what(), where);
    }
}

inline void link_listener_close(const Listener& listener) { link_detail::close(listener.state); }
inline bool link_listener_is_open(const Listener& listener) { return link_detail::is_open(listener.state); }

// ----------------------------------------------------------------------------------------
// UDP
// ----------------------------------------------------------------------------------------

// « Ouvrir un socket UDP ». port 0 : un port libre, que rend actual.
inline Udp link_udp_open(int32_t port, const std::string& address, bool broadcast, bool reuse, int32_t ttl, int32_t& actual, const char* where)
{
    fl::link::UdpSettings c;
    c.port = port;
    c.address = address;
    c.broadcast = broadcast;
    c.reuse = reuse;
    c.ttl = ttl;
    try {
        std::unique_ptr<fl::link::Datagrams> socket = fl::link::openUdp(c);
        Udp udp;
        udp.state = std::make_shared<UdpState>();
        udp.state->name = socket->name();
        udp.state->port = static_cast<int32_t>(socket->port());
        udp.state->resource = std::move(socket);
        actual = udp.state->port;
        return udp;
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, std::string("ouverture du socket UDP impossible : ") + e.what(), where ? where : "");
    }
}

// « Envoyer un datagramme ».
inline void link_udp_send(const Udp& udp, const std::string& data, const std::string& host, int32_t port, const char* where)
{
    const link_detail::Use<UdpState> use(udp.state, link_detail::kWriting, link_detail::Deadline(-1), where);
    if (!use.held()) return;
    try {
        use.resource().sendTo(host, port, data.data(), data.size());
    } catch (const fl::link::Failure& e) {
        throw link_detail::failure(use.state(), e.what(), where);
    }
}

// « Recevoir un datagramme » : rend vrai si le délai passe sans qu'il en vienne un.
inline bool link_udp_receive(const Udp& udp, int32_t timeout_ms, std::string& data, std::string& host, int32_t& port, const char* where)
{
    data.clear();
    host.clear();
    port = 0;
    const link_detail::Deadline d(timeout_ms);
    const link_detail::Use<UdpState> use(udp.state, link_detail::kReading, d, where);
    if (!use.held()) return true;
    try {
        for (;;) {
            if (use.interrupted()) return true;
            const int left = stop_requested() ? 0 : d.left();
            int from = 0;
            if (use.resource().receive(data, host, from, link_detail::slice(left))) {
                port = static_cast<int32_t>(from);
                return false;
            }
            if (left == 0) return true;
        }
    } catch (const fl::link::Failure& e) {
        throw link_detail::broke(use.state(), e.what(), where);
    }
}

// « Rejoindre un groupe », « Quitter un groupe ».
inline void link_udp_group(const Udp& udp, const std::string& group, const std::string& via, bool join, const char* where)
{
    const link_detail::Use<UdpState> use(udp.state, link_detail::kWriting, link_detail::Deadline(-1), where);
    if (!use.held()) return;
    try {
        if (join)
            use.resource().join(group, via);
        else
            use.resource().leave(group, via);
    } catch (const fl::link::Failure& e) {
        throw link_detail::failure(use.state(), e.what(), where);
    }
}

inline void link_udp_close(const Udp& udp) { link_detail::close(udp.state); }
inline bool link_udp_is_open(const Udp& udp) { return link_detail::is_open(udp.state); }

// ----------------------------------------------------------------------------------------
// En arrière-plan
// ----------------------------------------------------------------------------------------

#if defined(FLRT_TASKS)

namespace link_detail {

// Le découpage de ce qui arrive : des lignes, des blocs de size octets, ou ce qui vient comme il vient.
inline bool receive_unit(const Link& link, const std::string& mode, int32_t size, const std::string& mark, std::string& out, bool& closed,
                         const char* where)
{
    if (mode == "lines") return read(link, -1, Until{mark, false, mark == "\n"}, out, closed, where);
    if (mode == "blocks") return read(link, -1, Exactly{static_cast<std::size_t>(size)}, out, closed, where);
    return read(link, -1, Any{65536}, out, closed, where);
}

// La liaison est-elle rompue ? (Fermée par le programme, elle ne l'est pas.)
inline bool is_lost(const Link& link)
{
    const std::lock_guard<std::mutex> lock(link.state->gate.mutex);
    return !link.state->lost.empty();
}

// Lance la réception en arrière-plan : chaque morceau reçu passe à sink, qui rend faux pour arrêter ;
// end() est appelé quand la réception finit, quelle qu'en soit la raison.
template <typename Sink, typename End>
inline void start_receiver(const Link& link, const std::string& mode, int32_t size, const std::string& eol, Sink sink, End end, const char* where)
{
    if (!link.state) throw Error(kLinkError, LinkState::kNever, where ? where : "");
    LinkState& s = *link.state;
    if (mode != "lines" && mode != "blocks" && mode != "chunks")
        throw Error(kBadValue, "découpage « " + mode + " » inconnu : lines, blocks ou chunks", where ? where : "");
    if (mode == "blocks" && (size < 1 || static_cast<std::size_t>(size) > kMaxUnit))
        throw Error(kBadValue, "« taille » vaut " + std::to_string(size) + " : de 1 à 16 777 216 octets", where ? where : "");
    const std::string mark = mode == "lines" ? eol_text(eol, where) : std::string();
    const std::shared_ptr<Worker> worker = make_worker("la réception en arrière-plan", s.name);
    {
        const std::lock_guard<std::mutex> lock(s.gate.mutex);
        if (!s.resource || s.gate.shut.load()) throw closed_error(s, where);
        if (s.receiver) {
            const std::lock_guard<std::mutex> inner(s.receiver->mutex);
            if (!s.receiver->done) throw failure(s, "une réception en arrière-plan est déjà en cours", where);
        }
        s.receiver = worker;
    }
    const std::string origin = where ? where : "";
    launch(worker, [link, mode, size, mark, sink, end, origin]() mutable {
        struct AtEnd {
            End& end;
            ~AtEnd() { end(); }
        } atEnd{end};
        for (;;) {
            std::string chunk;
            bool closed = false;
            bool nothing = false;
            try {
                nothing = receive_unit(link, mode, size, mark, chunk, closed, origin.c_str());
            } catch (const Error&) {
                if (is_lost(link)) throw;
                return;   // la liaison a été fermée par le programme : la réception finit avec elle
            }
            if (closed || stop_requested()) return;
            if (nothing) continue;
            if (!sink(std::move(chunk))) return;
        }
    });
}

inline std::shared_ptr<Worker> worker_of(const Link& link, bool emitter, const char* where)
{
    if (!link.state) throw Error(kLinkError, LinkState::kNever, where ? where : "");
    const std::lock_guard<std::mutex> lock(link.state->gate.mutex);
    return emitter ? link.state->emitter : link.state->receiver;
}

}  // namespace link_detail

// « Recevoir dans une file » : ce qui arrive est déposé dans la file, morceau par morceau, pendant que le
// diagramme continue. Une file pleine fait attendre la réception. La réception finit avec la liaison, ou
// quand la file est fermée ; closing : elle ferme alors la file, ce qui prévient qui la lit.
inline void link_receive_to_queue(const Link& link, const Queue<std::string>& queue, const std::string& mode, int32_t size,
                                  const std::string& eol, bool closing, const char* where)
{
    sync_detail::queue_of(queue, where);
    const std::string origin = where ? where : "";
    link_detail::start_receiver(
        link, mode, size, eol,
        [queue, origin](std::string&& chunk) {
            try {
                return !queue_put(queue, chunk, -1, false, origin.c_str());   // vrai : arrêt demandé pendant l'attente d'une place
            } catch (const Error& e) {
                if (e.code != kSyncError) throw;
                return false;   // la file a été fermée : plus personne n'attend ce qui arrive
            }
        },
        [queue, closing] {
            if (closing) queue_close(queue, nullptr);
        },
        where);
}

// « Recevoir dans un notificateur » : chaque morceau reçu remplace le précédent, pour qui ne veut que le
// dernier.
inline void link_receive_to_notifier(const Link& link, const Notifier<std::string>& notifier, const std::string& mode, int32_t size,
                                     const std::string& eol, const char* where)
{
    sync_detail::notifier_of(notifier, where);
    const std::string origin = where ? where : "";
    link_detail::start_receiver(
        link, mode, size, eol,
        [notifier, origin](std::string&& chunk) {
            notifier_send(notifier, chunk, origin.c_str());
            return true;
        },
        [] {}, where);
}

// « Émettre depuis une file » : chaque élément déposé dans la file est écrit sur la liaison, suivi de la
// fin de ligne (append ; vide : rien), pendant que le diagramme continue. L'émission finit quand la file
// est fermée et vide, ou avec la liaison ; closing : elle ferme alors la file, et qui y dépose l'apprend.
inline void link_send_from_queue(const Link& link, const Queue<std::string>& queue, const std::string& append, bool closing, const char* where)
{
    if (!link.state) throw Error(kLinkError, LinkState::kNever, where ? where : "");
    LinkState& s = *link.state;
    sync_detail::queue_of(queue, where);
    const std::string tail = append.empty() || append == "none" ? std::string() : link_detail::eol_text(append, where);
    const std::shared_ptr<link_detail::Worker> worker = link_detail::make_worker("l'émission en arrière-plan", s.name);
    {
        const std::lock_guard<std::mutex> lock(s.gate.mutex);
        if (!s.resource || s.gate.shut.load()) throw link_detail::closed_error(s, where);
        if (s.emitter) {
            const std::lock_guard<std::mutex> inner(s.emitter->mutex);
            if (!s.emitter->done) throw link_detail::failure(s, "une émission en arrière-plan est déjà en cours", where);
        }
        s.emitter = worker;
    }
    const std::string origin = where ? where : "";
    link_detail::launch(worker, [link, queue, tail, closing, origin] {
        struct AtEnd {
            const Queue<std::string>& queue;
            bool closing;
            ~AtEnd()
            {
                if (closing) queue_close(queue, nullptr);
            }
        } atEnd{queue, closing};
        for (;;) {
            std::string message;
            bool closed = false;
            const bool nothing = queue_take(queue, message, -1, true, closed, origin.c_str());
            if (nothing) {
                if (closed || stop_requested()) return;
                continue;
            }
            try {
                if (link_detail::write(link, message + tail, -1, origin.c_str())) return;   // arrêt demandé, ou liaison qui se ferme
            } catch (const Error&) {
                if (link_detail::is_lost(link)) throw;
                return;   // la liaison a été fermée par le programme : l'émission finit avec elle
            }
        }
    });
}

// « Arrêter l'arrière-plan » : which vaut receive, send ou both. N'attend pas que le travail ait fini.
inline void link_background_stop(const Link& link, const std::string& which, const char* where)
{
    if (which != "send") {
        if (const std::shared_ptr<link_detail::Worker> w = link_detail::worker_of(link, false, where)) w->stop.request();
    }
    if (which != "receive") {
        if (const std::shared_ptr<link_detail::Worker> w = link_detail::worker_of(link, true, where)) w->stop.request();
    }
}

// « Attendre l'arrière-plan » : attend, au plus le délai, que la réception (which vaut receive) ou
// l'émission (send) ait fini. Rend vrai si le délai passe. error reçoit ce qui l'a arrêtée, vide si elle a
// fini d'elle-même ; un travail jamais lancé a fini.
inline bool link_background_wait(const Link& link, const std::string& which, int32_t timeout_ms, std::string& error, const char* where)
{
    error.clear();
    const bool emitter = which == "send";
    const std::shared_ptr<link_detail::Worker> w = link_detail::worker_of(link, emitter, where);
    if (!w) return false;
    std::unique_lock<std::mutex> lock(w->mutex);
    const bool came = watching::wait_until_ready(
        lock, w->changed, timeout_ms, true, [&] { return w->done; },
        sync_detail::awaiting(w, "attend la fin", w->of.c_str(), where, w->changed));
    if (!came) return true;
    error = w->error;
    return false;
}

#endif  // FLRT_TASKS

}  // namespace flrt
