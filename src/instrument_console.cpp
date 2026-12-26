#include "instrument_console.h"

#include <cmath>
#include <exception>
#include <stdexcept>

namespace fl {

namespace {

std::string text(const Json& body, const char* key, const std::string& fallback = std::string())
{
    if (!body.has(key)) return fallback;
    if (!body[key].isString()) throw JsonError(std::string("« ") + key + " » : un texte est attendu");
    return body[key].asString();
}

int integer(const Json& body, const char* key, int fallback)
{
    if (!body.has(key)) return fallback;
    const double v = body[key].asNumber(NAN);
    if (!body[key].isNumber() || !std::isfinite(v) || std::floor(v) != v || std::fabs(v) > 1e9)
        throw JsonError(std::string("« ") + key + " » : un entier est attendu");
    return static_cast<int>(v);
}

bool boolean(const Json& body, const char* key, bool fallback)
{
    if (!body.has(key)) return fallback;
    if (!body[key].isBool()) throw JsonError(std::string("« ") + key + " » : true ou false");
    return body[key].asBool();
}

// Les réglages venus de la page ; le transport les vérifie à l'ouverture.
instrument::Config configFrom(const Json& j)
{
    if (!j.isObject()) throw JsonError("« config » : les réglages de la session sont attendus");
    instrument::Config c;
    c.type = text(j, "type");
    c.address = text(j, "address");
    c.port = integer(j, "port", c.port);
    c.baud = integer(j, "baudRate", c.baud);
    c.bits = integer(j, "dataBits", c.bits);
    c.stop = integer(j, "stopBits", c.stop);
    c.parity = text(j, "parity", c.parity);
    c.flow = text(j, "flowControl", c.flow);
    c.dtr = boolean(j, "dtr", c.dtr);
    c.rts = boolean(j, "rts", c.rts);
    c.timeout = integer(j, "timeoutMs", c.timeout);
    c.tx = text(j, "txTerminator", c.tx);
    c.rx = text(j, "rxTerminator", c.rx);
    c.skipEmpty = boolean(j, "skipEmpty", c.skipEmpty);
    return c;
}

Json configJson(const instrument::Config& c)
{
    Json j = Json::object();
    j.set("type", c.type);
    j.set("address", c.address);
    j.set("port", c.port);
    j.set("baudRate", c.baud);
    j.set("dataBits", c.bits);
    j.set("stopBits", c.stop);
    j.set("parity", c.parity);
    j.set("flowControl", c.flow);
    j.set("dtr", c.dtr);
    j.set("rts", c.rts);
    j.set("timeoutMs", c.timeout);
    j.set("txTerminator", c.tx);
    j.set("rxTerminator", c.rx);
    j.set("skipEmpty", c.skipEmpty);
    return j;
}

// La longueur de la suite UTF-8 valable qui commence à bytes[i] (un « µ » : 2), ou 0.
std::size_t utf8Length(const std::string& bytes, std::size_t i)
{
    const auto c = static_cast<unsigned char>(bytes[i]);
    std::size_t n = 0;
    if (c >= 0xC2 && c <= 0xDF) n = 2;
    else if (c >= 0xE0 && c <= 0xEF) n = 3;
    else if (c >= 0xF0 && c <= 0xF4) n = 4;
    if (n == 0 || i + n > bytes.size()) return 0;
    for (std::size_t k = 1; k < n; ++k)
        if ((static_cast<unsigned char>(bytes[i + k]) & 0xC0) != 0x80) return 0;
    return n;
}

// Des octets pour le journal de la console : en hexadécimal, et en texte lisible où les caractères de
// contrôle s'écrivent \r, \n, \t ou \xHH, comme les octets qui ne forment pas de l'UTF-8 (un bloc
// binaire) : la réponse de l'API reste de l'UTF-8 valable.
Json bytesJson(const std::string& bytes)
{
    static const char digits[] = "0123456789ABCDEF";
    std::string hex, shown;
    const auto escape = [&](unsigned char c) {
        shown += "\\x";
        shown += digits[c >> 4];
        shown += digits[c & 15];
    };
    for (std::size_t i = 0; i < bytes.size();) {
        const auto c = static_cast<unsigned char>(bytes[i]);
        if (c < 128) {
            if (c == '\r') shown += "\\r";
            else if (c == '\n') shown += "\\n";
            else if (c == '\t') shown += "\\t";
            else if (c < 32 || c == 127) escape(c);
            else shown += static_cast<char>(c);
            ++i;
        } else if (const std::size_t n = utf8Length(bytes, i)) {
            shown.append(bytes, i, n);   // un « µ » reste lisible
            i += n;
        } else {
            escape(c);
            ++i;
        }
    }
    for (const char ch : bytes) {
        const auto c = static_cast<unsigned char>(ch);
        hex += digits[c >> 4];
        hex += digits[c & 15];
    }
    Json j = Json::object();
    j.set("hex", hex);
    j.set("text", shown);
    j.set("count", static_cast<int>(bytes.size()));
    return j;
}

// Une commande tapée dans la console : du texte d'une ligne. La terminaison s'ajoute à part.
void checkCommand(const std::string& command)
{
    if (command.empty()) throw JsonError("commande vide");
    if (command.size() > 65536) throw JsonError("commande trop longue (65536 octets au plus)");
    for (const char ch : command) {
        const auto c = static_cast<unsigned char>(ch);
        if ((c < 32 && c != '\t') || c == 127)
            throw JsonError("la commande contient un caractère de contrôle : la terminaison s'ajoute d'elle-même (case « ajouter la terminaison »)");
    }
}

}  // namespace

Json InstrumentConsole::status() const
{
    Json j = Json::object();
    j.set("ok", true);
    j.set("connected", session_ != nullptr);
    if (session_) {
        j.set("session", std::to_string(generation_));
        j.set("config", configJson(session_->config()));
    }
    return j;
}

Json InstrumentConsole::request(const std::string& action, const Json& body)
{
    if (action == "status") return status();
    if (action == "discover") {
        const std::string type = text(body, "type");
        if (type != "serial" && type != "visa") throw JsonError("la recherche ne vaut que pour les ports série et VISA");
        Json j = status();
        try {
            Json found = Json::array();
            for (const std::string& r : type == "serial" ? instrument::serialPorts() : instrument::visaResources()) found.push(r);
            j.set("resources", found);
        } catch (const std::exception& e) {
            j.set("ok", false);
            j.set("error", e.what());
        }
        return j;
    }
    if (action == "open") {
        if (session_) throw JsonError("une session est déjà ouverte : fermez-la avant d'en ouvrir une autre");
        const instrument::Config config = configFrom(body["config"]);
        try {
            session_ = std::make_unique<instrument::Session>(config);
            ++generation_;
            return status();
        } catch (const std::exception& e) {
            Json j = status();
            j.set("ok", false);
            j.set("error", std::string("ouverture impossible : ") + e.what());
            return j;
        }
    }
    if (action != "close" && action != "exchange") throw JsonError("opération inconnue de la console : « " + action + " »");
    if (!session_ || text(body, "session") != std::to_string(generation_))
        throw JsonError("cette session n'existe plus : actualisez la console");
    if (action == "close") {
        close();
        return status();
    }
    return exchange(body);
}

// Une opération : write (la commande seule), query (la commande, puis une réponse), ack (la commande,
// puis une réponse même vide), read (une réponse), block (la commande, puis un bloc binaire), clear
// (jeter ce qui attend ; avec VISA, effacer l'appareil).
Json InstrumentConsole::exchange(const Json& body)
{
    const std::string mode = text(body, "mode");
    if (mode != "write" && mode != "query" && mode != "ack" && mode != "read" && mode != "block" && mode != "clear")
        throw JsonError("mode inconnu : « " + mode + " »");
    std::string tx;
    if (mode != "read" && mode != "clear") {
        const std::string command = text(body, "command");
        checkCommand(command);
        tx = command;
        const std::string& end = session_->config().tx;
        const bool terminated = !end.empty() && tx.size() >= end.size() && tx.compare(tx.size() - end.size(), end.size(), end) == 0;
        if (boolean(body, "appendTerminator", true) && !terminated) tx += end;
    }
    Json j = status();
    if (!tx.empty()) j.set("tx", bytesJson(tx));
    bool sent = false;
    try {
        if (mode == "clear") {
            session_->clear();
        } else {
            if (!tx.empty()) {
                session_->write(tx);
                sent = true;
            }
            if (mode == "block")
                j.set("rx", bytesJson(session_->readBlock()));
            else if (mode != "write")
                j.set("rx", bytesJson(session_->readLine(mode != "query")));
        }
    } catch (const instrument::Broken& e) {
        close();
        j = status();
        j.set("ok", false);
        j.set("error", std::string(e.what()) + " : la session est fermée");
    } catch (const instrument::Timeout& e) {
        j.set("ok", false);
        j.set("error", std::string(e.what()) + " ; la session reste ouverte : la commande suivante attendra d'abord une réponse en retard, et la jettera");
    } catch (const std::exception& e) {
        j.set("ok", false);
        j.set("error", e.what());
    }
    if (!tx.empty()) {
        j.set("tx", bytesJson(tx));
        j.set("txComplete", sent);
    }
    return j;
}

}  // namespace fl
