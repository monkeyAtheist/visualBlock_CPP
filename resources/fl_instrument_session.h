// fl_instrument_session.h — le type des fils « session d'instrument » (Filaire 0.30).
//
// Une session est une poignée : ses copies (les fils qui partent d'un même bloc « Ouvrir », une
// variable, une entrée de sous-VI) désignent la même liaison. Fermer l'une ferme les autres, et la
// liaison se ferme d'elle-même quand plus rien ne la désigne.
//
// Séparé de fl_instrument.h : l'en-tête d'un VI dont une borne est une session n'a besoin que du type.
#pragma once

#include <memory>
#include <string>

#include "instrument_transport.h"

// Le verrou d'une session : une opération à la fois, l'écriture d'une question et la lecture de sa
// réponse ensemble, quelles que soient les tâches qui s'en servent. Un MinGW construit avec le modèle
// de fils « win32 », avant GCC 13, n'a pas std::mutex ; il n'a pas non plus de tâches (fl_runtime.h) :
// une session n'y sert qu'à un fil, et un verrou qui ne fait rien suffit.
#if defined(__MINGW32__) && defined(__GLIBCXX__) && !defined(_GLIBCXX_HAS_GTHREADS)
namespace flrt {
struct InstrumentMutex {
    void lock() {}
    void unlock() {}
};
}  // namespace flrt
#else
#include <mutex>
namespace flrt {
using InstrumentMutex = std::mutex;
}  // namespace flrt
#endif

namespace flrt {

// Ce que partagent les copies d'une session.
struct InstrumentState {
    explicit InstrumentState(const fl::instrument::Config& config)
        : name(fl::instrument::describe(config)), link(std::make_unique<fl::instrument::Session>(config))
    {
    }

    InstrumentMutex mutex;
    std::string name;                                // « COM3 », « 192.168.1.20:5025 » : pour les messages
    std::unique_ptr<fl::instrument::Session> link;   // vide une fois la session fermée
    std::string lost;                                // la liaison rompue, s'il y a lieu : pourquoi
};

// Garde le verrou d'une session le temps d'une opération.
class InstrumentLock {
public:
    explicit InstrumentLock(InstrumentMutex& m) : m_(m) { m_.lock(); }
    ~InstrumentLock() { m_.unlock(); }
    InstrumentLock(const InstrumentLock&) = delete;
    InstrumentLock& operator=(const InstrumentLock&) = delete;

private:
    InstrumentMutex& m_;
};

class InstrumentSession {
public:
    InstrumentSession() = default;   // une session fermée : la valeur de départ d'un fil, d'une variable
    explicit InstrumentSession(const fl::instrument::Config& config) : state(std::make_shared<InstrumentState>(config)) {}

    std::shared_ptr<InstrumentState> state;   // nul : jamais ouverte
};

// Ouverte, c'est-à-dire ni fermée, ni rompue. Ne dit rien de l'instrument lui-même.
inline bool instrument_is_open(const InstrumentSession& session)
{
    if (!session.state) return false;
    InstrumentLock lock(session.state->mutex);
    return session.state->link != nullptr;
}

// Une session sous forme de texte : « session ouverte (COM3) », « session fermée ».
inline std::string to_string(const InstrumentSession& session)
{
    if (!session.state) return "session fermée";
    InstrumentLock lock(session.state->mutex);
    return std::string(session.state->link ? "session ouverte (" : "session fermée (") + session.state->name + ")";
}

}  // namespace flrt
