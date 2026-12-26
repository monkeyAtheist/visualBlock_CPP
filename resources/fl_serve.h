// fl_serve.h — un serveur HTTP dans les programmes générés par Filaire (famille Web, 0.36) : le programme
// répond lui-même aux navigateurs et aux autres programmes, sur un port TCP de la machine. En-tête copié
// dans build/gen, avec fl_http.h, fl_link.h et link_transport.{h,cpp}, quand un VI du projet s'en sert.
//
// Deux types de fils. Le serveur (« Servir (HTTP) ») écoute un port et tient les connexions de ses
// clients. La requête (« Attendre une requête ») est ce qu'un client demande : sa méthode, son chemin, ses
// paramètres, ses en-têtes, son corps ; un bloc « Répondre » lui donne sa réponse. Chacun est une poignée :
// ses copies désignent le même objet.
//
// Le serveur ne fait rien de lui-même : c'est « Attendre une requête » qui accepte les clients, lit ce
// qu'ils envoient, et rend la première requête entière, quelle que soit la connexion par où elle arrive.
// Un navigateur ouvre plusieurs connexions à la fois, et certaines d'avance, sans rien y demander : aucune
// ne fait attendre les autres. Entre deux appels, les clients patientent dans la file du système.
//
// Chaque requête reçoit une réponse, et une seule. Une requête que le diagramme laisse sans réponse (un
// chemin qu'il ne traite pas) reçoit « 404 : rien à cette adresse » quand plus rien ne la désigne.
//
// C'est du HTTP en clair, version 1.1, fait pour le réseau local ou pour la machine même : pas de
// chiffrement, pas de mots de passe. Par défaut le serveur n'écoute que sa machine (127.0.0.1). Ses
// limites : 64 connexions à la fois, 64 Ko d'en-têtes et 16 Mo de corps par requête ; une connexion muette
// est fermée après 30 secondes, une requête inachevée après 15.
//
// Les erreurs ont le code −11 (kWebError). Un client qui s'en va sans attendre sa réponse n'en est pas une.
#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <memory>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "fl_files.h"
#include "fl_http.h"
#include "fl_link.h"
#include "fl_runtime.h"
#include "link_transport.h"

#if defined(FLRT_TASKS)
#include <mutex>
#endif

namespace flrt {

struct WebServerState;
struct WebRequestState;

class WebServer {
public:
    std::shared_ptr<WebServerState> state;   // nul : jamais ouvert
};

class WebRequest {
public:
    std::shared_ptr<WebRequestState> state;   // nul : jamais reçue (le délai de l'attente a passé)
};

namespace serve_detail {

constexpr std::size_t kMaxHead = std::size_t(64) << 10;    // la ligne de requête et les en-têtes
constexpr std::size_t kMaxBody = std::size_t(16) << 20;    // le corps d'une requête
constexpr std::size_t kMaxConnections = 64;
// Les patiences du serveur, en millisecondes. (Un banc d'essai peut les raccourcir en les définissant avant
// d'inclure cet en-tête.)
#ifndef FL_SERVE_IDLE_MS
#define FL_SERVE_IDLE_MS 30000
#endif
#ifndef FL_SERVE_PARTIAL_MS
#define FL_SERVE_PARTIAL_MS 15000
#endif
constexpr int kIdleMs = FL_SERVE_IDLE_MS;         // une connexion où rien ne vient
constexpr int kPartialMs = FL_SERVE_PARTIAL_MS;   // une requête commencée, et qui ne finit pas
constexpr int kSendMs = 15000;                    // un client qui ne prend pas sa réponse

using Clock = std::chrono::steady_clock;

// Une connexion d'un client. Tant qu'une de ses requêtes est entre les mains du diagramme (busy), seul
// qui lui répond s'en sert ; le reste du temps, seul le fil qui attend les requêtes (il n'y en a qu'un à la
// fois : il tient le tour du serveur). busy passe de l'un à l'autre sous le verrou du carnet.
struct Connection {
    std::unique_ptr<fl::link::Stream> stream;   // nul une fois fermée
    std::string peer;                           // « 192.168.1.10:51234 »
    std::string input;                          // reçu, pas encore compris
    Clock::time_point since = Clock::now();     // le dernier signe de vie
    bool busy = false;
    bool continued = false;                     // « 100 Continue » déjà dit pour la requête en cours
    bool dead = false;                          // à retirer de la liste
};

}  // namespace serve_detail

struct WebServerState : link_detail::Shared<fl::link::Listener> {
    static constexpr const char* kWhat = "serveur HTTP";
    static constexpr const char* kOpen = "ouvert";
    static constexpr const char* kClosed = "arrêté";
    static constexpr const char* kNowClosed = "le serveur est arrêté";
    static constexpr const char* kNever = "serveur HTTP jamais ouvert : câblez la sortie de « Servir (HTTP) »";

    int32_t port = 0;
#if defined(FLRT_TASKS)
    std::mutex book;   // protège la liste des connexions, et ce que chacune dit d'elle (busy, dead, since)
#endif
    std::vector<std::shared_ptr<serve_detail::Connection>> connections;
    std::size_t next = 0;   // par où commencer le tour des connexions : aucune ne passe toujours la première
};

struct WebRequestState {
    std::shared_ptr<WebServerState> server;
    std::shared_ptr<serve_detail::Connection> connection;
    std::string method;    // GET, POST…
    std::string target;    // ce que le client a écrit : « /mesures?voie=A »
    std::string path;      // le chemin, décodé : « /mesures »
    std::string query;     // ce qui suit le « ? », tel quel : « voie=A »
    std::string peer;      // l'adresse du client
    std::vector<std::pair<std::string, std::string>> headers;   // ses en-têtes
    std::vector<std::pair<std::string, std::string>> params;    // les paramètres de l'adresse, puis ceux d'un formulaire
    std::string body;
    std::vector<std::pair<std::string, std::string>> reply;     // les en-têtes que le diagramme ajoute à la réponse
    bool keep = true;         // la connexion reste ouverte après la réponse
    bool answered = false;

    WebRequestState() = default;
    WebRequestState(const WebRequestState&) = delete;
    WebRequestState& operator=(const WebRequestState&) = delete;
    inline ~WebRequestState();
};

namespace serve_detail {

// Le verrou du carnet des connexions ; rien à verrouiller sans les tâches.
struct Book {
#if defined(FLRT_TASKS)
    explicit Book(WebServerState& s) : lock(s.book) {}
    std::lock_guard<std::mutex> lock;
#else
    explicit Book(WebServerState&) {}
#endif
};

// Le tour de qui attend les requêtes d'un serveur : un fil à la fois. Ses refus (un serveur jamais ouvert,
// ou arrêté) sont des erreurs de la famille Web. (Le tour ne se copie pas : il est construit là où il est
// rendu, ce que C++17 garantit.)
inline link_detail::Use<WebServerState> turn(const std::shared_ptr<WebServerState>& state, const link_detail::Deadline& d, const char* where)
{
    try {
        return link_detail::Use<WebServerState>(state, link_detail::kReading, d, where);
    } catch (const Error& e) {
        throw Error(kWebError, e.message, e.origin);
    }
}

inline std::string header_of(const std::vector<std::pair<std::string, std::string>>& headers, const char* name, bool* found = nullptr)
{
    for (const auto& h : headers) {
        if (!http_detail::same_name(h.first, name)) continue;
        if (found) *found = true;
        return h.second;
    }
    if (found) *found = false;
    return std::string();
}

// Écrit tout, en laissant au client le temps de le prendre. Faux s'il n'en veut plus : la connexion est perdue.
inline bool send_all(Connection& c, const char* data, std::size_t size)
{
    if (!c.stream) return false;
    const link_detail::Deadline d(kSendMs);
    try {
        for (std::size_t done = 0; done < size;) {
            const int left = d.left();
            const std::size_t n = c.stream->send(data + done, size - done, left > 100 ? 100 : left);
            done += n;
            if (n == 0 && left == 0) return false;
        }
        return true;
    } catch (const fl::link::Failure&) {
        return false;
    }
}

// La tête d'une réponse : le statut, puis ce que toute réponse dit, puis les en-têtes donnés. Un en-tête
// donné remplace celui du même nom que le serveur aurait mis de lui-même.
inline std::string head_text(int status, const std::vector<std::pair<std::string, std::string>>& headers, const std::string& type, std::uint64_t length, bool sized,
                             bool keep)
{
    const std::string phrase = http_detail::status_phrase(status);
    std::string head = "HTTP/1.1 " + std::to_string(status) + " " + (phrase.empty() ? std::string("Statut ") + std::to_string(status) : phrase) + "\r\n";
    std::vector<std::pair<std::string, std::string>> all = {{"Date", http_detail::http_date(std::time(nullptr))}, {"Server", "Filaire"}};
    if (!type.empty()) all.emplace_back("Content-Type", type);
    all.emplace_back("Cache-Control", "no-cache");
    for (const auto& h : headers) {
        if (http_detail::same_name(h.first, "Content-Length") || http_detail::same_name(h.first, "Connection") || http_detail::same_name(h.first, "Transfer-Encoding"))
            continue;   // ceux-là disent comment la réponse est transportée : c'est l'affaire du serveur
        // Un en-tête qui peut se répéter s'ajoute ; tout autre remplace celui du même nom.
        if (!http_detail::same_name(h.first, "Set-Cookie"))
            all.erase(std::remove_if(all.begin(), all.end(), [&](const std::pair<std::string, std::string>& a) { return http_detail::same_name(a.first, h.first.c_str()); }),
                      all.end());
        all.push_back(h);
    }
    for (const auto& h : all) head += h.first + ": " + h.second + "\r\n";
    if (sized) head += "Content-Length: " + std::to_string(length) + "\r\n";
    head += keep ? "Connection: keep-alive\r\n" : "Connection: close\r\n";
    return head + "\r\n";
}

// Une réponse d'un seul tenant sur une connexion, hors de toute requête : un refus (requête illisible,
// trop longue, serveur complet), après quoi la connexion est fermée.
inline void refuse(Connection& c, int status, const std::string& why)
{
    const std::string body = why + "\n";
    const std::string all = head_text(status, {}, "text/plain; charset=utf-8", body.size(), true, false) + body;
    if (send_all(c, all.data(), all.size())) {
        // Fermer avec, en attente, ce que le client a envoyé et qu'on n'a pas lu lui ferait perdre la réponse
        // (le système coupe alors la connexion net). L'émission est donc finie d'abord, et ce qui arrive encore
        // est lu et jeté, un court instant, jusqu'à ce que le client ferme de son côté.
        try {
            c.stream->finish();
            const link_detail::Deadline d(250);
            char discarded[4096];
            bool closed = false;
            while (!closed && d.left() > 0) c.stream->receive(discarded, sizeof discarded, d.left(), closed);
        } catch (const fl::link::Failure&) {
        }
    }
    c.stream.reset();
    c.dead = true;
}

enum class Parse { Incomplete, Complete, Bad };

// Un texte venu d'un client, pour le diagramme : de l'UTF-8. Ce qui n'en est pas (un vieux client, qui
// écrit ses accents en Windows-1252) est converti.
inline std::string as_text(const std::string& s) { return valid_utf8(s) ? s : from_windows_1252(s); }

// Un corps « par morceaux » (Transfer-Encoding: chunked), décodé depuis raw à partir de at. Complete : out
// le reçoit, et used le nombre d'octets qu'il occupait.
inline Parse dechunked(const std::string& raw, std::size_t at, std::string& out, std::size_t& used)
{
    out.clear();
    const std::size_t start = at;
    for (;;) {
        const std::size_t end = raw.find("\r\n", at);
        if (end == std::string::npos) return raw.size() - at > 64 ? Parse::Bad : Parse::Incomplete;
        std::size_t size = 0;
        std::size_t k = at;
        for (; k < end && http_detail::hex_digit(raw[k]) >= 0; ++k) {
            if (size > kMaxBody) return Parse::Bad;
            size = size * 16 + static_cast<std::size_t>(http_detail::hex_digit(raw[k]));
        }
        if (k == at || (k < end && raw[k] != ';')) return Parse::Bad;   // une taille, puis d'éventuelles extensions
        at = end + 2;
        if (size == 0) {
            // Les en-têtes de fin, s'il y en a, jusqu'à la ligne vide.
            for (;;) {
                const std::size_t line = raw.find("\r\n", at);
                if (line == std::string::npos) return Parse::Incomplete;
                const bool empty = line == at;
                at = line + 2;
                if (empty) break;
            }
            used = at - start;
            return Parse::Complete;
        }
        if (out.size() + size > kMaxBody) return Parse::Bad;
        if (raw.size() < at + size + 2) return Parse::Incomplete;
        out.append(raw, at, size);
        if (raw.compare(at + size, 2, "\r\n") != 0) return Parse::Bad;
        at += size + 2;
    }
}

// Lit une requête entière dans ce que la connexion a reçu. Complete : r la reçoit, et ce qu'elle occupait
// est retiré de l'entrée. Bad : status et why disent le refus à opposer au client.
inline Parse parse_request(Connection& c, WebRequestState& r, int& status, std::string& why)
{
    std::string& in = c.input;
    // Des lignes vides avant la requête sont permises (un client qui en laisse après son corps précédent).
    std::size_t blank = 0;
    while (blank < in.size() && (in[blank] == '\r' || in[blank] == '\n')) ++blank;
    in.erase(0, blank);
    const auto bad = [&](int code, const char* reason) {
        status = code;
        why = reason;
        return Parse::Bad;
    };
    std::size_t end = in.find("\r\n\r\n");
    std::size_t gap = 4;
    const std::size_t bare = in.find("\n\n");   // des fins de ligne nues : une requête tapée à la main
    if (bare != std::string::npos && (end == std::string::npos || bare < end)) {
        end = bare;
        gap = 2;
    }
    if (end == std::string::npos) return in.size() > kMaxHead ? bad(431, "En-têtes de plus de 64 Ko.") : Parse::Incomplete;
    if (end > kMaxHead) return bad(431, "En-têtes de plus de 64 Ko.");

    // La ligne de requête et les en-têtes.
    std::vector<std::string> lines;
    for (std::size_t at = 0; at < end;) {
        std::size_t stop = in.find('\n', at);
        if (stop == std::string::npos || stop > end) stop = end;
        std::string line = in.substr(at, stop - at);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        lines.push_back(line);
        at = stop + 1;
    }
    if (lines.empty()) return bad(400, "Requête vide.");
    const std::size_t first = lines[0].find(' '), last = lines[0].rfind(' ');
    if (first == std::string::npos || last == first) return bad(400, "Ligne de requête incomplète : « MÉTHODE /chemin HTTP/1.1 » est attendu.");
    r.method = lines[0].substr(0, first);
    r.target = lines[0].substr(first + 1, last - first - 1);
    const std::string version = lines[0].substr(last + 1);
    if (version != "HTTP/1.1" && version != "HTTP/1.0") return bad(version.compare(0, 5, "HTTP/") == 0 ? 505 : 400, "Ce serveur parle HTTP/1.1.");
    if (r.method.empty() || r.method.size() > 24 || !http_detail::valid_header_name(r.method)) return bad(400, "Méthode illisible.");
    for (char& ch : r.method) ch = ch >= 'a' && ch <= 'z' ? static_cast<char>(ch - 'a' + 'A') : ch;
    if (r.target.empty() || r.target.size() > 8192) return bad(r.target.empty() ? 400 : 414, r.target.empty() ? "Adresse vide." : "Adresse de plus de 8 Ko.");
    for (const char ch : r.target)
        if (static_cast<unsigned char>(ch) <= 0x20 || ch == 0x7F) return bad(400, "Adresse illisible : une espace ou un caractère de contrôle.");
    r.headers.clear();
    for (std::size_t k = 1; k < lines.size(); ++k) {
        const std::string& line = lines[k];
        const std::size_t colon = line.find(':');
        if (line.empty() || line[0] == ' ' || line[0] == '\t' || colon == std::string::npos) return bad(400, "En-tête illisible.");
        const std::string name = line.substr(0, colon);
        if (!http_detail::valid_header_name(name)) return bad(400, "Nom d'en-tête illisible.");
        r.headers.emplace_back(name, as_text(http_detail::stripped(line.substr(colon + 1))));
    }

    // Le corps : sa taille annoncée, ou des morceaux.
    const std::size_t start = end + gap;
    std::size_t length = 0;
    bool sized = false, chunked = false;
    for (const auto& h : r.headers) {
        if (http_detail::same_name(h.first, "Content-Length")) {
            if (h.second.empty() || h.second.size() > 12) return bad(400, "Taille du corps illisible.");
            std::size_t value = 0;
            for (const char ch : h.second) {
                if (ch < '0' || ch > '9') return bad(400, "Taille du corps illisible.");
                value = value * 10 + static_cast<std::size_t>(ch - '0');
            }
            if (sized && value != length) return bad(400, "Deux tailles différentes pour le même corps.");
            sized = true;
            length = value;
        } else if (http_detail::same_name(h.first, "Transfer-Encoding")) {
            if (http_detail::lowered(h.second) != "chunked") return bad(501, "Ce serveur ne lit qu'un corps entier, ou par morceaux (chunked).");
            chunked = true;
        }
    }
    if (sized && chunked) return bad(400, "Un corps ne peut pas être annoncé de deux façons.");
    if (length > kMaxBody) return bad(413, "Corps de plus de 16 Mo.");
    // Un client qui attend la permission d'envoyer son corps (« Expect: 100-continue ») la reçoit une fois.
    const auto proceed = [&] {
        if (c.continued || !http_detail::same_name(header_of(r.headers, "Expect"), "100-continue")) return;
        c.continued = true;
        static const char kContinue[] = "HTTP/1.1 100 Continue\r\n\r\n";
        send_all(c, kContinue, sizeof kContinue - 1);
    };
    std::size_t used = length;
    if (chunked) {
        // Inutile d'essayer avant la ligne vide qui finit le dernier morceau.
        if (in.size() < start + 5 || in.compare(in.size() - 4, 4, "\r\n\r\n") != 0) {
            if (in.size() - start > kMaxBody + kMaxBody / 8) return bad(413, "Corps de plus de 16 Mo.");
            proceed();
            return Parse::Incomplete;
        }
        const Parse body = dechunked(in, start, r.body, used);
        if (body == Parse::Bad) return bad(400, "Corps par morceaux illisible, ou de plus de 16 Mo.");
        if (body == Parse::Incomplete) return Parse::Incomplete;
    } else {
        if (in.size() < start + length) {
            proceed();
            return Parse::Incomplete;
        }
        r.body = in.substr(start, length);
    }
    in.erase(0, start + used);
    c.continued = false;

    // L'adresse : le chemin, décodé, et la question. (Un client peut l'écrire entière : « http://hôte/chemin ».)
    std::string target = r.target;
    if (http_detail::starts_nocase(target, "http://") || http_detail::starts_nocase(target, "https://")) {
        const std::size_t slash = target.find('/', target.find("://") + 3);
        target = slash == std::string::npos ? std::string("/") : target.substr(slash);
    }
    const std::size_t question = target.find('?');
    r.query = question == std::string::npos ? std::string() : target.substr(question + 1);
    if (!http_detail::percent_decoded(target.substr(0, question), false, r.path) || r.path.find('\0') != std::string::npos) return bad(400, "Adresse mal encodée.");
    r.path = as_text(r.path);
    r.params = http_detail::parsed_pairs(r.query);
    if (http_detail::starts_nocase(header_of(r.headers, "Content-Type"), "application/x-www-form-urlencoded")) {
        const auto form = http_detail::parsed_pairs(r.body);
        r.params.insert(r.params.end(), form.begin(), form.end());
    }
    for (auto& p : r.params) {
        p.first = as_text(p.first);
        p.second = as_text(p.second);
    }
    const std::string connection = http_detail::lowered(header_of(r.headers, "Connection"));
    r.keep = version == "HTTP/1.1" ? connection.find("close") == std::string::npos : connection.find("keep-alive") != std::string::npos;
    return Parse::Complete;
}

// La requête d'un bloc qui s'en sert : elle doit avoir été reçue.
inline WebRequestState& received(const WebRequest& request, const char* where)
{
    if (!request.state)
        throw Error(kWebError, "requête jamais reçue : câblez la sortie « requête » de « Attendre une requête », et ne vous en servez que si son délai n'a pas passé",
                    where ? where : "");
    return *request.state;
}

// Et, pour lui répondre, ne pas avoir déjà reçu sa réponse.
inline WebRequestState& pending(const WebRequest& request, const char* where)
{
    WebRequestState& r = received(request, where);
    if (r.answered) throw Error(kWebError, "cette requête (" + r.method + " " + r.path + ") a déjà reçu sa réponse : une requête, une réponse", where ? where : "");
    return r;
}

// La réponse est partie, ou le client aussi : la connexion retourne au serveur, ou se ferme.
inline void settle(WebRequestState& r, bool sent)
{
    r.answered = true;
    Connection& c = *r.connection;
    const Book book(*r.server);
    if (sent && r.keep && !c.dead) {
        c.busy = false;
        c.since = Clock::now();
    } else {
        c.stream.reset();
        c.dead = true;
    }
}

// Envoie une réponse dont le corps tient en mémoire. Faux si le client ne l'a pas prise.
inline bool respond(WebRequestState& r, int status, const std::string& type, const std::string& body)
{
    const bool bodiless = status < 200 || status == 204 || status == 304;
    const std::string head = head_text(status, r.reply, bodiless ? std::string() : type, body.size(), !bodiless, r.keep);
    const std::string all = r.method == "HEAD" || bodiless ? head : head + body;
    const bool sent = send_all(*r.connection, all.data(), all.size());
    settle(r, sent);
    return sent;
}

// Un nom de fichier que le système réserve à un périphérique (Windows) : CON, NUL, COM1… avec ou sans extension.
inline bool device_name(const std::string& segment)
{
    const std::string base = http_detail::lowered(segment.substr(0, segment.find('.')));
    if (base == "con" || base == "prn" || base == "aux" || base == "nul") return true;
    return base.size() == 4 && (base.compare(0, 3, "com") == 0 || base.compare(0, 3, "lpt") == 0) && base[3] >= '0' && base[3] <= '9';
}

// Envoie un fichier pour réponse, lu à mesure. Faux, et « 404 », s'il n'existe pas ou ne se lit pas.
inline bool respond_file(WebRequestState& r, const std::filesystem::path& p)
{
    std::error_code ec;
    std::FILE* const file = std::filesystem::is_regular_file(p, ec) ? open_file(p, "rb") : nullptr;
    if (!file) {
        respond(r, 404, "text/plain; charset=utf-8", "Rien à cette adresse.\n");
        return false;
    }
    struct Closing {
        std::FILE* f;
        ~Closing() { std::fclose(f); }
    } closing{file};
    const std::uintmax_t size = std::filesystem::file_size(p, ec);
    if (ec) {
        respond(r, 404, "text/plain; charset=utf-8", "Rien à cette adresse.\n");
        return false;
    }
    bool typed = false;
    header_of(r.reply, "Content-Type", &typed);
    const std::string head = head_text(200, r.reply, typed ? std::string() : http_detail::content_type_of(from_path(p.filename())), size, true, r.keep);
    bool sent = send_all(*r.connection, head.data(), head.size());
    if (sent && r.method != "HEAD") {
        char buffer[65536];
        std::uintmax_t left = size;
        while (sent && left > 0) {
            const std::size_t n = std::fread(buffer, 1, static_cast<std::size_t>((std::min<std::uintmax_t>)(left, sizeof buffer)), file);
            if (n == 0) sent = false;   // le fichier a raccourci : la réponse annoncée ne viendra pas, la connexion se ferme
            else sent = send_all(*r.connection, buffer, n);
            left -= n;
        }
    }
    settle(r, sent);
    return true;
}

}  // namespace serve_detail

// Une requête que plus rien ne désigne, et qui n'a pas eu de réponse : le diagramme ne la traite pas.
inline WebRequestState::~WebRequestState()
{
    if (answered || !connection || !server) return;
    try {
        serve_detail::respond(*this, 404, "text/plain; charset=utf-8", "Rien à cette adresse.\n");
    } catch (...) {
        // la connexion est perdue : rien de plus à faire pour ce client
    }
}

inline std::string to_string(const WebServer& server) { return link_detail::described(server.state); }

inline std::string to_string(const WebRequest& request)
{
    if (!request.state) return "requête jamais reçue";
    const WebRequestState& r = *request.state;
    return "requête " + r.method + " " + r.target + " (de " + r.peer + (r.answered ? ", répondue)" : ")");
}

// ----------------------------------------------------------------------------------------
// Servir
// ----------------------------------------------------------------------------------------

// « Servir (HTTP) ». port 0 : un port libre, que rend actual. scope : local (cette machine seulement) ou
// all (tout le réseau).
inline WebServer web_serve(int32_t port, const std::string& scope, int32_t& actual, const char* where)
{
    if (scope != "local" && scope != "all") throw Error(kBadValue, "portée inconnue : « " + scope + " » (local ou all)", where ? where : "");
    WebServer server;
    server.state = std::make_shared<WebServerState>();
    try {
        std::unique_ptr<fl::link::Listener> listener = fl::link::listenTcp(scope == "local" ? "127.0.0.1" : "", port);
        server.state->port = static_cast<int32_t>(listener->port());
        server.state->name = listener->name();
        server.state->resource = std::move(listener);
    } catch (const fl::link::Failure& e) {
        throw Error(kWebError, std::string("le serveur HTTP ne s'ouvre pas : ") + e.what(), where ? where : "");
    }
    actual = server.state->port;
    return server;
}

// « Attendre une requête » : accepte les clients, lit ce qu'ils envoient, et rend la première requête
// entière. Rend vrai si le délai passe (ou si la tâche est priée de s'arrêter, ou si le serveur s'arrête) :
// request reste alors « jamais reçue ».
inline bool web_wait_request(const WebServer& server, int32_t timeout_ms, WebRequest& request, std::string& method, std::string& path, std::string& body,
                             const char* where)
{
    using serve_detail::Connection;
    request = WebRequest();   // la requête d'avant, si elle n'a pas eu de réponse, la reçoit ici
    method.clear();
    path.clear();
    body.clear();
    const link_detail::Deadline d(timeout_ms);
    const link_detail::Use<WebServerState> use = serve_detail::turn(server.state, d, where);
    if (!use.held()) return true;
    WebServerState& s = use.state();
    try {
        for (;;) {
            if (use.interrupted()) return true;
            // Les connexions dont personne ne s'occupe : celles où une requête peut être lue.
            std::vector<std::shared_ptr<Connection>> idle;
            {
                const serve_detail::Book book(s);
                s.connections.erase(std::remove_if(s.connections.begin(), s.connections.end(), [](const std::shared_ptr<Connection>& c) { return c->dead; }),
                                    s.connections.end());
                const std::size_t count = s.connections.size();
                for (std::size_t k = 0; k < count; ++k) {
                    const std::shared_ptr<Connection>& c = s.connections[(s.next + k) % count];
                    if (!c->busy) idle.push_back(c);
                }
                if (count) s.next = (s.next + 1) % count;
            }
            // Une requête entière est-elle déjà là ? Sinon, une connexion muette depuis trop longtemps se ferme.
            const serve_detail::Clock::time_point now = serve_detail::Clock::now();
            for (const std::shared_ptr<Connection>& c : idle) {
                if (!c->input.empty()) {
                    const std::shared_ptr<WebRequestState> r = std::make_shared<WebRequestState>();
                    int status = 400;
                    std::string why;
                    const serve_detail::Parse parsed = serve_detail::parse_request(*c, *r, status, why);
                    if (parsed == serve_detail::Parse::Bad) {
                        serve_detail::refuse(*c, status, why);
                        continue;
                    }
                    if (parsed == serve_detail::Parse::Complete) {
                        {
                            const serve_detail::Book book(s);
                            c->busy = true;
                        }
                        r->server = server.state;
                        r->connection = c;
                        r->peer = c->peer;
                        method = r->method;
                        path = r->path;
                        body = r->body;
                        request.state = r;
                        return false;
                    }
                }
                const long long quiet = std::chrono::duration_cast<std::chrono::milliseconds>(now - c->since).count();
                if (quiet > (c->input.empty() ? serve_detail::kIdleMs : serve_detail::kPartialMs)) {
                    if (c->input.empty()) {
                        c->stream.reset();
                        c->dead = true;
                    } else {
                        serve_detail::refuse(*c, 408, "Requête inachevée.");
                    }
                }
            }
            // Attendre qu'un client se présente, ou que l'une de ces connexions ait quelque chose à dire ; pas
            // plus d'une seconde, pour le ménage ci-dessus.
            const int left = stop_requested() ? 0 : d.left();
            const int slice = link_detail::slice(left);
            std::vector<fl::link::Stream*> streams;
            for (const std::shared_ptr<Connection>& c : idle) streams.push_back(c->dead ? nullptr : c->stream.get());
            std::vector<bool> ready;
            const bool client = fl::link::waitAny(&use.resource(), streams, ready, slice < 0 || slice > 1000 ? 1000 : slice);
            bool moved = client;
            if (client) {
                std::unique_ptr<fl::link::Stream> stream = use.resource().accept(0);
                if (stream) {
                    const std::shared_ptr<Connection> c = std::make_shared<Connection>();
                    c->peer = stream->name();
                    c->stream = std::move(stream);
                    bool full = false;
                    {
                        const serve_detail::Book book(s);
                        full = s.connections.size() >= serve_detail::kMaxConnections;
                        if (!full) s.connections.push_back(c);
                    }
                    if (full) serve_detail::refuse(*c, 503, "Trop de connexions à la fois : réessayez dans un instant.");
                }
            }
            char buffer[16384];
            for (std::size_t k = 0; k < idle.size(); ++k) {
                Connection& c = *idle[k];
                if (!ready[k] || c.dead || !c.stream) continue;
                moved = true;
                bool closed = false;
                try {
                    // Tout ce qui est arrivé, sans attendre la suite.
                    for (std::size_t n; (n = c.stream->receive(buffer, sizeof buffer, 0, closed)) > 0;) {
                        c.input.append(buffer, n);
                        if (c.input.size() > serve_detail::kMaxHead + serve_detail::kMaxBody + serve_detail::kMaxBody / 4) break;
                    }
                } catch (const fl::link::Failure&) {
                    closed = true;
                }
                c.since = serve_detail::Clock::now();
                if (closed) {   // le client est parti : ce qu'il avait commencé à demander part avec lui
                    c.stream.reset();
                    c.dead = true;
                }
            }
            if (!moved && left == 0) return true;
        }
    } catch (const fl::link::Failure& e) {
        const Error broken = link_detail::broke(s, e.what(), where);
        throw Error(kWebError, broken.message, broken.origin);
    }
}

// « Arrêter de servir » : le port est rendu au système, les connexions sont fermées. Une requête en cours
// de traitement garde la sienne jusqu'à sa réponse. Arrêter un serveur arrêté ne fait rien.
inline void web_stop_serving(const WebServer& server)
{
    if (!server.state) return;
    link_detail::close(server.state);
    std::vector<std::shared_ptr<serve_detail::Connection>> doomed;   // fermées hors du verrou
    {
        const serve_detail::Book book(*server.state);
        doomed.swap(server.state->connections);
        for (const std::shared_ptr<serve_detail::Connection>& c : doomed) {
            c->dead = true;
            if (!c->busy) c->stream.reset();
        }
    }
}

inline bool web_is_serving(const WebServer& server) { return link_detail::is_open(server.state); }

// ----------------------------------------------------------------------------------------
// La requête
// ----------------------------------------------------------------------------------------

// « Paramètre de la requête » : celui de ce nom dans l'adresse (après le « ? ») ou, à défaut, dans le
// formulaire envoyé. found dit s'il y était ; sinon la valeur rendue est fallback.
inline std::string web_request_param(const WebRequest& request, const std::string& name, const std::string& fallback, bool& found, const char* where)
{
    const WebRequestState& r = serve_detail::received(request, where);
    for (const auto& p : r.params) {
        if (p.first != name) continue;
        found = true;
        return p.second;
    }
    found = false;
    return fallback;
}

// « En-tête de la requête » : sans égard à la casse de son nom.
inline std::string web_request_header(const WebRequest& request, const std::string& name, bool& found, const char* where)
{
    return serve_detail::header_of(serve_detail::received(request, where).headers, http_detail::stripped(name).c_str(), &found);
}

// « À propos de la requête ».
inline void web_request_info(const WebRequest& request, std::string& method, std::string& target, std::string& client, std::string& host, std::string& type,
                             const char* where)
{
    const WebRequestState& r = serve_detail::received(request, where);
    method = r.method;
    target = r.target;
    client = r.peer;
    host = serve_detail::header_of(r.headers, "Host");
    type = serve_detail::header_of(r.headers, "Content-Type");
}

// ----------------------------------------------------------------------------------------
// Répondre
// ----------------------------------------------------------------------------------------

// « En-tête de la réponse » : ajouté à la réponse que recevra cette requête. Il remplace celui du même nom
// (sauf « Set-Cookie », qui peut se répéter) ; une valeur vide le retire.
inline void web_reply_header(const WebRequest& request, const std::string& name, const std::string& value, const char* where)
{
    WebRequestState& r = serve_detail::pending(request, where);
    const std::string n = http_detail::stripped(name), v = http_detail::stripped(value);
    if (!http_detail::valid_header_name(n))
        throw Error(kBadValue, "nom d'en-tête incorrect : « " + name + " » (des lettres sans accent, des chiffres, des tirets ; ni espace ni « : »)", where ? where : "");
    if (!http_detail::valid_header_value(v))
        throw Error(kBadValue, "valeur incorrecte pour l'en-tête « " + n + " » : elle ne contient ni fin de ligne ni caractère de contrôle", where ? where : "");
    if (!http_detail::same_name(n, "Set-Cookie") || v.empty())
        r.reply.erase(std::remove_if(r.reply.begin(), r.reply.end(), [&](const std::pair<std::string, std::string>& h) { return http_detail::same_name(h.first, n); }),
                      r.reply.end());
    if (!v.empty()) r.reply.emplace_back(n, v);
}

// « Répondre » : le statut, le type du contenu, le corps. type : html, json, text, bytes, ou auto (d'après
// le premier caractère du corps : « < » une page, « { » ou « [ » du JSON, sinon du texte). Rend faux si le
// client était parti.
inline bool web_reply(const WebRequest& request, const std::string& body, int32_t code, const std::string& type, const char* where)
{
    WebRequestState& r = serve_detail::pending(request, where);
    if (code < 100 || code > 599) throw Error(kBadValue, "statut " + std::to_string(code) + " : un statut HTTP va de 100 à 599 (200 : tout va bien, 404 : rien ici)", where ? where : "");
    std::string kind;
    if (type == "html") kind = "text/html; charset=utf-8";
    else if (type == "json") kind = "application/json";
    else if (type == "text") kind = "text/plain; charset=utf-8";
    else if (type == "bytes") kind = "application/octet-stream";
    else if (type == "auto") {
        const std::size_t at = body.find_first_not_of(" \t\r\n");
        const char first = at == std::string::npos ? '\0' : body[at];
        kind = first == '<' ? "text/html; charset=utf-8" : first == '{' || first == '[' ? "application/json" : "text/plain; charset=utf-8";
    } else {
        throw Error(kBadValue, "type de contenu inconnu : « " + type + " » (auto, html, json, text ou bytes)", where ? where : "");
    }
    bool typed = false;
    serve_detail::header_of(r.reply, "Content-Type", &typed);
    return serve_detail::respond(r, code, typed ? std::string() : kind, body);
}

// « Répondre par un fichier » : son contenu, et le type que dit son extension. Rend faux, après avoir
// répondu « 404 », s'il n'existe pas.
inline bool web_reply_file(const WebRequest& request, const std::string& path, const char* where)
{
    WebRequestState& r = serve_detail::pending(request, where);
    if (http_detail::stripped(path).empty()) throw Error(kBadValue, "le chemin du fichier à envoyer est vide", where ? where : "");
    return serve_detail::respond_file(r, to_path(path));
}

// « Répondre depuis un dossier » : le fichier que le chemin de la requête désigne dans ce dossier, ou son
// « index.html » si c'est un dossier. Rien ne sort du dossier : ni « .. », ni fichier caché, ni nom que le
// système réserve. Rend faux, après avoir répondu « 404 » (ou « 405 » pour une autre méthode que GET ou
// HEAD), s'il n'y a rien à ce chemin.
inline bool web_reply_folder(const WebRequest& request, const std::string& folder, const char* where)
{
    WebRequestState& r = serve_detail::pending(request, where);
    std::filesystem::path p = to_path(folder);
    std::error_code ec;
    if (http_detail::stripped(folder).empty() || !std::filesystem::is_directory(p, ec))
        throw Error(kFileError, "le dossier à servir « " + folder + " » n'existe pas", where ? where : "");
    if (r.method != "GET" && r.method != "HEAD") {
        web_reply_header(request, "Allow", "GET, HEAD", where);
        serve_detail::respond(r, 405, "text/plain; charset=utf-8", "Seules les méthodes GET et HEAD lisent un fichier.\n");
        return false;
    }
    for (std::size_t at = 0; at < r.path.size();) {
        const std::size_t end = r.path.find('/', at);
        const std::string segment = r.path.substr(at, end == std::string::npos ? std::string::npos : end - at);
        at = end == std::string::npos ? r.path.size() : end + 1;
        if (segment.empty()) continue;
        bool safe = segment[0] != '.' && segment.back() != '.' && segment.back() != ' ' && !serve_detail::device_name(segment);
        for (const char c : segment) safe = safe && static_cast<unsigned char>(c) >= 0x20 && c != '\\' && c != ':' && c != '*' && c != '?' && c != '"' && c != '<' && c != '>' && c != '|';
        if (!safe) {
            serve_detail::respond(r, 404, "text/plain; charset=utf-8", "Rien à cette adresse.\n");
            return false;
        }
        p /= to_path(segment);
    }
    if (std::filesystem::is_directory(p, ec)) p /= "index.html";
    return serve_detail::respond_file(r, p);
}

}  // namespace flrt
