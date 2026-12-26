// fl_instrument.h — les instruments dans les programmes générés par Filaire (famille Instruments, 0.30).
// En-tête copié dans build/gen, avec fl_instrument_session.h et instrument_transport.{h,cpp}, quand un
// VI du projet parle à un instrument.
//
// Une session s'ouvre sur un port série, une adresse TCP ou une ressource VISA ; on y écrit des
// commandes, on y lit des réponses. Les réponses sont rendues sans leur terminaison. Un échec lève une
// erreur de code -7 (kInstrumentError), dont le message nomme l'instrument, la commande et la cause.
//
// Ce qu'une erreur fait à la session :
//   - un délai dépassé la laisse ouverte : la commande suivante attend d'abord, au plus le délai de la
//     session, une réponse en retard, et la jette, pour qu'elle ne soit pas prise pour la sienne ;
//   - une liaison rompue (câble débranché, instrument éteint, connexion fermée) la ferme : les
//     opérations suivantes échouent en le rappelant ;
//   - le reste (commande vide, réponse illisible) ne la change pas.
#pragma once

#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

#include "fl_runtime.h"
#include "fl_bytes.h"   // « Octets en nombres », pour les réponses en bloc binaire
#include "fl_instrument_session.h"

namespace flrt {

// Code des erreurs de communication avec un instrument.
constexpr int32_t kInstrumentError = -7;

// Les réglages d'un bloc « Ouvrir l'instrument », pris dans ses propriétés ou sur ses entrées. Une
// ressource câblée, si elle n'est pas vide, remplace celle des propriétés.
inline fl::instrument::Config instrument_config(const std::string& transport, const std::string& resource, const std::string& wired,
                                                int32_t port, int32_t baud, int32_t bits, int32_t stop, const std::string& parity,
                                                const std::string& flow, bool dtr, bool rts, int32_t timeout, const std::string& tx,
                                                const std::string& rx, bool skipEmpty)
{
    fl::instrument::Config c;
    c.type = transport;
    c.address = wired.empty() ? resource : wired;
    c.port = port;
    c.baud = baud;
    c.bits = bits;
    c.stop = stop;
    c.parity = parity;
    c.flow = flow;
    c.dtr = dtr;
    c.rts = rts;
    c.timeout = timeout;
    c.tx = tx;
    c.rx = rx;
    c.skipEmpty = skipEmpty;
    return c;
}

inline InstrumentSession instrument_open(const fl::instrument::Config& config, const char* where)
{
    try {
        return InstrumentSession(config);
    } catch (const std::exception& e) {
        const std::string who = config.address.empty() ? std::string("l'instrument") : "l'instrument « " + fl::instrument::describe(config) + " »";
        throw Error(kInstrumentError, "ouverture de " + who + " impossible : " + e.what(), where);
    }
}

// Ferme la session, et avec elle toutes ses copies. Fermer une session fermée ne fait rien.
inline void instrument_close(const InstrumentSession& session)
{
    if (!session.state) return;
    InstrumentLock lock(session.state->mutex);
    session.state->link.reset();
}

// La commande d'un bloc : celle qui est câblée, ou à défaut celle de ses propriétés.
inline std::string instrument_command(const std::string& wired, const std::string& preset) { return wired.empty() ? preset : wired; }

namespace instrument_detail {

// Ce qu'attend une opération après sa commande.
enum class Reply { Nothing, Line, Ack, Block };

// Une commande dans un message : au plus 60 caractères, les caractères de contrôle rendus visibles.
inline std::string quoted(const std::string& command)
{
    std::string out;
    for (const char c : command) {
        if (out.size() >= 60) {
            out += "…";
            break;
        }
        if (c == '\n')
            out += "\\n";
        else if (c == '\r')
            out += "\\r";
        else if (static_cast<unsigned char>(c) < 32)
            out += '?';
        else
            out += c;
    }
    return out;
}

// Une réponse sans sa terminaison, ni le CR d'un CRLF quand LF termine les réponses.
inline std::string without_terminator(std::string line, const std::string& terminator)
{
    if (!terminator.empty() && line.size() >= terminator.size() &&
        line.compare(line.size() - terminator.size(), terminator.size(), terminator) == 0)
        line.erase(line.size() - terminator.size());
    if (terminator == "\n" && !line.empty() && line.back() == '\r') line.pop_back();
    return line;
}

// Une opération entière, sous le verrou de la session : la commande, puis ce qu'elle attend. append :
// ajouter la terminaison des commandes, si la commande ne la porte pas déjà.
inline std::string exchange(const InstrumentSession& session, const std::string& command, bool send, bool append, Reply reply,
                            const char* where)
{
    const std::shared_ptr<InstrumentState> state = session.state;   // l'état vit jusqu'au bout de l'opération
    if (!state) throw Error(kInstrumentError, "session d'instrument jamais ouverte : câblez la sortie d'un bloc « Ouvrir l'instrument »", where);
    InstrumentLock lock(state->mutex);
    const std::string who = "instrument « " + state->name + " »";
    if (!state->link) throw Error(kInstrumentError, who + " : session fermée" + (state->lost.empty() ? std::string() : " (" + state->lost + ")"), where);
    fl::instrument::Session& link = *state->link;
    const std::string about = send ? who + ", commande « " + quoted(command) + " »" : who;
    try {
        if (send) {
            if (command.empty()) throw std::runtime_error("commande vide");
            const std::string& tx = link.config().tx;
            const bool terminated = !tx.empty() && command.size() >= tx.size() && command.compare(command.size() - tx.size(), tx.size(), tx) == 0;
            link.write(append && !terminated ? command + tx : command);
        }
        switch (reply) {
            case Reply::Nothing:
                return std::string();
            case Reply::Line:
                return without_terminator(link.readLine(false), link.config().rx);
            case Reply::Ack:
                return without_terminator(link.readLine(true), link.config().rx);
            case Reply::Block:
                return link.readBlock();
        }
        return std::string();
    } catch (const fl::instrument::Broken& e) {
        state->lost = e.what();
        state->link.reset();
        throw Error(kInstrumentError, about + " : " + e.what() + " ; la session est fermée", where);
    } catch (const std::exception& e) {
        throw Error(kInstrumentError, about + " : " + e.what(), where);
    }
}

}  // namespace instrument_detail

// Envoie une commande, sans attendre de réponse.
inline void instrument_write(const InstrumentSession& session, const std::string& command, bool append, const char* where)
{
    instrument_detail::exchange(session, command, true, append, instrument_detail::Reply::Nothing, where);
}

// Envoie une question et rend sa réponse ; les lignes vides sont sautées si la session le demande.
inline std::string instrument_query(const InstrumentSession& session, const std::string& command, bool append, const char* where)
{
    return instrument_detail::exchange(session, command, true, append, instrument_detail::Reply::Line, where);
}

// Envoie une commande et lit son acquittement, même vide (le FY6900 répond à chaque écriture).
inline std::string instrument_ack(const InstrumentSession& session, const std::string& command, bool append, const char* where)
{
    return instrument_detail::exchange(session, command, true, append, instrument_detail::Reply::Ack, where);
}

// Lit une réponse, sans rien envoyer : la ligne suivante d'une réponse en plusieurs lignes.
inline std::string instrument_read(const InstrumentSession& session, const char* where)
{
    return instrument_detail::exchange(session, std::string(), false, false, instrument_detail::Reply::Ack, where);
}

// Envoie une question dont la réponse est un bloc binaire IEEE 488.2 (une trace d'oscilloscope), et
// rend ses octets.
inline std::string instrument_query_block(const InstrumentSession& session, const std::string& command, bool append, const char* where)
{
    return instrument_detail::exchange(session, command, true, append, instrument_detail::Reply::Block, where);
}

// Remet la communication à zéro : jette ce qui attend d'être lu ; avec VISA, efface l'appareil.
inline void instrument_clear(const InstrumentSession& session, const char* where)
{
    const std::shared_ptr<InstrumentState> state = session.state;
    if (!state) throw Error(kInstrumentError, "session d'instrument jamais ouverte : câblez la sortie d'un bloc « Ouvrir l'instrument »", where);
    InstrumentLock lock(state->mutex);
    const std::string who = "instrument « " + state->name + " »";
    if (!state->link) throw Error(kInstrumentError, who + " : session fermée" + (state->lost.empty() ? std::string() : " (" + state->lost + ")"), where);
    try {
        state->link->clear();
    } catch (const fl::instrument::Broken& e) {
        state->lost = e.what();
        state->link.reset();
        throw Error(kInstrumentError, who + " : " + e.what() + " ; la session est fermée", where);
    } catch (const std::exception& e) {
        throw Error(kInstrumentError, who + " : " + e.what(), where);
    }
}

inline std::vector<std::string> instrument_serial_ports(const char* where)
{
    try {
        return fl::instrument::serialPorts();
    } catch (const std::exception& e) {
        throw Error(kInstrumentError, std::string("liste des ports série impossible : ") + e.what(), where);
    }
}

inline std::vector<std::string> instrument_visa_resources(const char* where)
{
    try {
        return fl::instrument::visaResources();
    } catch (const std::exception& e) {
        throw Error(kInstrumentError, std::string("liste des ressources VISA impossible : ") + e.what(), where);
    }
}

}  // namespace flrt
