// fl_web.h — les requêtes web des programmes générés par Filaire (famille Web, 0.36) : lire une adresse,
// envoyer des données, télécharger et envoyer des fichiers, en HTTP et en HTTPS. En-tête copié dans
// build/gen, avec fl_http.h et web_transport.{h,cpp}, quand un VI du projet s'en sert.
//
// Le programme fait ses requêtes lui-même, sans lancer de programme : par WinHTTP sous Windows, par la
// bibliothèque libcurl du système ailleurs (voir web_transport.h).
//
// La session web. Les blocs qui font une requête ont une entrée « session », que l'on peut laisser sans
// fil : ils se servent alors des réglages ordinaires (le certificat du serveur est vérifié, les redirections
// sont suivies, le proxy est celui du système, aucun cookie n'est gardé). Une session (« Session web »)
// porte d'autres réglages, une adresse de base, des en-têtes pour toutes ses requêtes (« Ajouter un
// en-tête », « Identifiants », « Jeton »), et garde les cookies si on le lui demande. C'est une poignée :
// ses copies désignent la même session, et ce que l'un de ses fils lui ajoute vaut pour tous.
//
// La réponse. Une réponse 4xx ou 5xx lève une erreur, sauf si la propriété du bloc dit de la rendre comme
// une autre : sa sortie « code » dit alors ce qu'il en est. Le corps d'une réponse en texte est rendu en
// UTF-8, quel que soit l'encodage annoncé ; tout autre corps est rendu tel quel, octet pour octet. Une
// réponse de plus de 64 Mo ne se lit pas en mémoire : « Télécharger un fichier » l'écrit sur le disque.
//
// Les délais se comptent en millisecondes, pour l'échange entier ; −1 : pas de limite d'ensemble, et la
// requête n'échoue que si le serveur reste deux minutes sans rien envoyer. Dans une tâche priée de
// s'arrêter, la requête tourne court, comme toute attente : elle est abandonnée sans erreur, et le bloc rend
// un corps vide et le code 0 (sous Windows, l'abandon attend que le serveur donne signe de vie).
//
// Les erreurs ont le code −11 (kWebError) : leur message dit la requête (sans ce qui suit le « ? » de
// l'adresse, où se trouvent souvent des clés) et ce qui s'est passé.
#pragma once

#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "fl_files.h"
#include "fl_http.h"
#include "fl_runtime.h"
#include "web_transport.h"

#if defined(FLRT_TASKS)
#include <mutex>
#endif

namespace flrt {

struct WebState {
    std::string base;                                            // l'adresse de base, sans « / » final ; vide : aucune
    bool verify = true;                                          // vérifie le certificat du serveur
    bool follow = true;                                          // suit les redirections
    std::vector<std::pair<std::string, std::string>> headers;    // les en-têtes de toutes ses requêtes
    std::shared_ptr<fl::web::Client> client;                     // nul : la session est fermée
#if defined(FLRT_TASKS)
    std::mutex mutex;   // protège ce qui précède : plusieurs tâches peuvent se servir d'une session
#endif
};

// Une session web : une poignée, nulle pour la session ordinaire (une entrée « session » sans fil).
class WebSession {
public:
    std::shared_ptr<WebState> state;
};

namespace web_detail {

constexpr std::size_t kMaxBody = std::size_t(64) << 20;   // une réponse lue en mémoire ne dépasse pas 64 Mo
constexpr const char* kAgent = "Filaire/0.36";

// Ce que les blocs lisent d'une session, pris d'un coup : une autre tâche peut la modifier pendant ce temps.
struct Settings {
    std::string base;
    bool verify = true;
    bool follow = true;
    std::vector<std::pair<std::string, std::string>> headers;
    std::shared_ptr<fl::web::Client> client;
};

// Le client de la session ordinaire : ouvert à la première requête, il garde ses connexions jusqu'à la
// fin du programme.
inline std::shared_ptr<fl::web::Client> ordinary_client()
{
    static const std::shared_ptr<fl::web::Client> shared = [] {
        fl::web::ClientSettings c;
        c.agent = kAgent;
        return std::shared_ptr<fl::web::Client>(fl::web::openClient(c));
    }();
    return shared;
}

inline Settings settings_of(const WebSession& web, const char* where)
{
    Settings s;
    if (!web.state) {
        try {
            s.client = ordinary_client();
        } catch (const fl::web::Failure& e) {
            throw Error(kWebError, std::string("requête impossible : ") + e.what(), where ? where : "");
        }
        return s;
    }
    WebState& state = *web.state;
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(state.mutex);
#endif
    if (!state.client) throw Error(kWebError, "session web fermée : « Session web » en ouvre une autre", where ? where : "");
    s.base = state.base;
    s.verify = state.verify;
    s.follow = state.follow;
    s.headers = state.headers;
    s.client = state.client;
    return s;
}

// La session d'un bloc qui la règle : elle doit avoir été ouverte, et ne pas être fermée.
inline WebState& opened(const WebSession& web, const char* where)
{
    if (!web.state)
        throw Error(kWebError, "session web jamais ouverte : câblez la sortie de « Session web » (la session ordinaire, celle d'une entrée sans fil, ne se règle pas)",
                    where ? where : "");
    return *web.state;
}

// L'adresse à montrer dans un message : sans ce qui suit son « ? », où se trouvent souvent des clés.
inline std::string shown(const std::string& url)
{
    const std::size_t question = url.find('?');
    return question == std::string::npos ? url : url.substr(0, question) + "?…";
}

// L'adresse complète d'une requête : celle donnée si elle commence par http:// ou https://, sinon l'adresse
// de base de la session suivie d'elle. Ce qui ne peut pas figurer tel quel dans une adresse (une espace, un
// caractère accentué) y est encodé ; ce qui suit un « # » est retiré.
inline std::string address(const std::string& base, const std::string& given, const char* where)
{
    std::string url = http_detail::stripped(given);
    const bool absolute = http_detail::starts_nocase(url, "http://") || http_detail::starts_nocase(url, "https://");
    if (!absolute) {
        if (base.empty()) {
            if (url.empty()) throw Error(kBadValue, "l'adresse de la requête est vide", where ? where : "");
            throw Error(kBadValue, "adresse sans « http:// » ni « https:// » : « " + url + " » (une session avec une adresse de base permet de n'en donner que la suite)",
                        where ? where : "");
        }
        url = base + (url.empty() || url[0] == '/' || url[0] == '?' ? "" : "/") + url;
    }
    const std::size_t hash = url.find('#');
    if (hash != std::string::npos) url.erase(hash);
    std::string clean;
    clean.reserve(url.size());
    for (const char ch : url) {
        const auto c = static_cast<unsigned char>(ch);
        if (c <= 0x20 || c >= 0x7F || ch == '"' || ch == '<' || ch == '>' || ch == '\\' || ch == '^' || ch == '`' || ch == '{' || ch == '|' || ch == '}')
            http_detail::append_escape(clean, c);
        else
            clean += ch;
    }
    // L'hôte, lui, ne s'encode pas ainsi : un nom accentué s'écrit dans sa forme ASCII (« xn--… »).
    const std::size_t start = clean.find("://") + 3;
    const std::size_t end = clean.find_first_of("/?", start);
    const std::string authority = clean.substr(start, end == std::string::npos ? std::string::npos : end - start);
    if (authority.find('@') != std::string::npos)
        throw Error(kBadValue, "adresse avec un nom d'utilisateur (« utilisateur@hôte ») : les identifiants se donnent par le bloc « Identifiants »", where ? where : "");
    if (authority.find('%') != std::string::npos)
        throw Error(kBadValue, "nom d'hôte incorrect dans « " + shown(url) + " » : ni espace ni accent (un nom accentué s'écrit dans sa forme « xn--… »)",
                    where ? where : "");
    fl::web::Address parts;
    if (!fl::web::splitAddress(clean, parts)) throw Error(kBadValue, "adresse incorrecte : « " + shown(url) + " »", where ? where : "");
    return clean;
}

// Le délai d'un bloc : −1, ou un nombre de millisecondes d'au moins 1.
inline void check_timeout(int32_t timeout_ms, const char* where)
{
    if (timeout_ms == -1 || timeout_ms > 0) return;
    throw Error(kBadValue, "délai de " + std::to_string(timeout_ms) + " ms : au moins 1 ms, ou −1 pour ne pas en fixer", where ? where : "");
}

inline std::string method_of(const std::string& given, const char* where)
{
    std::string method;
    for (const char c : http_detail::stripped(given)) method += c >= 'a' && c <= 'z' ? static_cast<char>(c - 'a' + 'A') : c;
    bool letters = !method.empty();
    for (const char c : method) letters = letters && c >= 'A' && c <= 'Z';
    if (!letters) throw Error(kBadValue, "méthode incorrecte : « " + given + " » (GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS)", where ? where : "");
    return method;
}

inline void check_header(const std::string& name, const std::string& value, const char* where)
{
    if (!http_detail::valid_header_name(name))
        throw Error(kBadValue, "nom d'en-tête incorrect : « " + name + " » (des lettres sans accent, des chiffres, des tirets ; ni espace ni « : »)", where ? where : "");
    if (!http_detail::valid_header_value(value))
        throw Error(kBadValue, "valeur incorrecte pour l'en-tête « " + name + " » : elle ne contient ni fin de ligne ni caractère de contrôle", where ? where : "");
}

// Pose un en-tête dans une liste : il remplace celui du même nom ; une valeur vide le retire.
inline void set_header(std::vector<std::pair<std::string, std::string>>& headers, const std::string& name, const std::string& value)
{
    for (auto it = headers.begin(); it != headers.end();)
        it = http_detail::same_name(it->first, name) ? headers.erase(it) : it + 1;
    if (!value.empty()) headers.emplace_back(name, value);
}

inline std::string header_of(const fl::web::Response& response, const char* name)
{
    for (const auto& h : response.headers)
        if (http_detail::same_name(h.first, name)) return h.second;
    return std::string();
}

// Le type de contenu d'un corps envoyé, d'après la propriété du bloc.
inline std::string content_type(const std::string& type)
{
    if (type == "json") return "application/json";
    if (type == "text") return "text/plain; charset=utf-8";
    if (type == "form") return "application/x-www-form-urlencoded";
    if (type == "xml") return "application/xml";
    if (type == "bytes") return "application/octet-stream";
    return std::string();   // « none » : celui des en-têtes de la session, s'il y en a un
}

// Le corps d'une réponse en texte, rendu en UTF-8 : l'encodage annoncé s'il est de ceux que l'on sait lire,
// sinon ce que le texte laisse voir (un indicateur d'ordre des octets, de l'UTF-8 valide, à défaut du
// Windows-1252). Un corps qui n'est pas du texte est rendu tel quel.
inline std::string text_of(std::string body, const fl::web::Response& response)
{
    const std::string type = http_detail::lowered(header_of(response, "content-type"));
    if (!type.empty() && !http_detail::textual_type(type)) return body;
    std::string charset;
    const std::size_t at = type.find("charset=");
    if (at != std::string::npos) {
        const std::size_t end = type.find_first_of("; \t", at + 8);
        charset = type.substr(at + 8, end == std::string::npos ? std::string::npos : end - at - 8);
        while (!charset.empty() && (charset.front() == '"' || charset.front() == '\'')) charset.erase(0, 1);
        while (!charset.empty() && (charset.back() == '"' || charset.back() == '\'')) charset.pop_back();
    }
    if (charset == "iso-8859-1" || charset == "latin1" || charset == "windows-1252" || charset == "cp1252" || charset == "iso-8859-15")
        return from_windows_1252(body);
    return decoded_text(body);
}

// L'erreur d'une requête que le transport n'a pas pu mener à bien.
inline Error failed(const std::string& what, const fl::web::Failure& e, const char* where)
{
    return Error(kWebError, "requête " + what + " : " + e.what(), where ? where : "");
}

// La requête a tourné court : la tâche qui la fait est priée de s'arrêter. Ce n'est pas une erreur, et le
// bloc rend ce qu'il rend quand rien n'est venu : un corps vide, le code 0.
struct Abandoned {};

// Une réponse 4xx ou 5xx, pour un bloc qui la tient pour une erreur : le statut, son nom, et le début de
// ce que le serveur en dit.
inline Error refused(const std::string& what, const fl::web::Response& response, const std::string& body, const char* where)
{
    std::string phrase = response.reason.empty() ? std::string(http_detail::status_phrase(response.status)) : response.reason;
    // Le début de sa réponse, sur une ligne, sans couper un caractère en deux.
    const std::string text = text_of(body.substr(0, 1200), response);
    std::string said;
    for (std::size_t k = 0; k < text.size() && said.size() < 300;) {
        const auto lead = static_cast<unsigned char>(text[k]);
        const std::size_t length = lead < 0x80 ? 1 : lead >= 0xF0 ? 4 : lead >= 0xE0 ? 3 : lead >= 0xC0 ? 2 : 1;
        if (k + length > text.size()) break;
        if (length == 1) said += lead < 0x20 ? ' ' : text[k];
        else said.append(text, k, length);
        k += length;
    }
    said = http_detail::stripped(said);
    return Error(kWebError,
                 "requête " + what + " : le serveur a répondu " + std::to_string(response.status) + (phrase.empty() ? std::string() : " (" + phrase + ")") +
                     (said.empty() ? std::string() : " : « " + said + " »"),
                 where ? where : "");
}

// Qui reçoit une réponse en mémoire.
class Collector : public fl::web::Handler {
public:
    // what : « GET http://… », que l'échange écrit avant de commencer.
    Collector(const std::string& what, const char* where) : what_(what), where_(where ? where : "") {}

    bool body(const char* data, std::size_t size) override
    {
        if (text.size() + size > kMaxBody)
            throw Error(kWebError, "requête " + what_ + " : la réponse dépasse 64 Mo ; « Télécharger un fichier » l'écrit sur le disque sans la tenir en mémoire", where_);
        text.append(data, size);
        return true;
    }
    bool proceed() override { return !stop_requested(); }

    std::string text;

private:
    const std::string& what_;
    std::string where_;
};

// Le corps d'une requête tenu en mémoire.
class TextBody : public fl::web::Body {
public:
    explicit TextBody(const std::string& text) : text_(text) {}
    std::uint64_t size() const override { return text_.size(); }
    std::size_t read(char* data, std::size_t size) override
    {
        const std::size_t n = (std::min)(size, text_.size() - at_);
        std::memcpy(data, text_.data() + at_, n);
        at_ += n;
        return n;
    }
    bool rewind() override
    {
        at_ = 0;
        return true;
    }
    const char* data() const override { return text_.data(); }

private:
    const std::string& text_;
    std::size_t at_ = 0;
};

// Le corps d'une requête lu dans un fichier, à mesure, entre un début et une fin donnés en mémoire (les
// lignes qui encadrent le fichier dans un formulaire ; vides pour un envoi brut).
class FileBody : public fl::web::Body {
public:
    FileBody(const std::string& path, std::string before, std::string after, const char* where)
        : path_(path), before_(std::move(before)), after_(std::move(after)), where_(where ? where : "")
    {
        const std::filesystem::path p = to_path(path);
        std::error_code ec;
        if (std::filesystem::is_directory(p, ec)) file_failure("impossible d'envoyer le fichier", path, std::make_error_code(std::errc::is_a_directory), where);
        const std::uintmax_t n = std::filesystem::file_size(p, ec);
        if (ec) file_failure("impossible d'envoyer le fichier", path, ec, where);
        file_ = open_file(p, "rb");
        if (!file_) file_failure("impossible d'envoyer le fichier", path, last_error(), where);
        fileSize_ = n;
    }
    ~FileBody() override
    {
        if (file_) std::fclose(file_);
    }
    FileBody(const FileBody&) = delete;
    FileBody& operator=(const FileBody&) = delete;

    std::uint64_t size() const override { return before_.size() + fileSize_ + after_.size(); }
    std::uint64_t file_size() const { return fileSize_; }

    std::size_t read(char* data, std::size_t size) override
    {
        std::size_t done = 0;
        // Le début, le fichier, la fin : chacun son tour, sans dépasser la taille annoncée du fichier.
        if (at_ < before_.size()) {
            done = (std::min)(size, before_.size() - static_cast<std::size_t>(at_));
            std::memcpy(data, before_.data() + at_, done);
        } else if (at_ < before_.size() + fileSize_) {
            const std::uint64_t left = before_.size() + fileSize_ - at_;
            done = std::fread(data, 1, static_cast<std::size_t>((std::min<std::uint64_t>)(size, left)), file_);
            if (done == 0)
                throw Error(kFileError, "le fichier « " + path_ + " » a raccourci, ou ne se lit plus, pendant son envoi", where_);
        } else {
            const std::size_t k = static_cast<std::size_t>(at_ - before_.size() - fileSize_);
            done = (std::min)(size, after_.size() - k);
            std::memcpy(data, after_.data() + k, done);
        }
        at_ += done;
        return done;
    }
    bool rewind() override
    {
        at_ = 0;
        return std::fseek(file_, 0, SEEK_SET) == 0;
    }

private:
    std::string path_;
    std::string before_, after_;
    std::string where_;
    std::FILE* file_ = nullptr;
    std::uint64_t fileSize_ = 0;
    std::uint64_t at_ = 0;
};

// Une requête, de bout en bout : la session, l'adresse, les en-têtes, l'échange. extra : les en-têtes
// propres à cette requête, qui l'emportent sur ceux de la session. what reçoit « GET http://… », pour les
// messages de qui appelle. Lève Abandoned si la tâche est priée de s'arrêter, avant l'échange ou pendant.
inline fl::web::Response exchange(const WebSession& web, const std::string& method, const std::string& url, fl::web::Body* body,
                                  const std::vector<std::pair<std::string, std::string>>& extra, int32_t timeout_ms, fl::web::Handler& handler, std::string& what,
                                  const char* where)
{
    check_timeout(timeout_ms, where);
    const Settings s = settings_of(web, where);
    fl::web::Request request;
    request.method = method;
    request.url = address(s.base, url, where);
    what = method + " " + shown(request.url);
    request.headers = s.headers;
    for (const auto& h : extra) set_header(request.headers, h.first, h.second);
    request.body = body;
    request.verify = s.verify;
    request.follow = s.follow;
    request.totalMs = timeout_ms;
    if (stop_requested()) throw Abandoned{};
    try {
        return s.client->perform(request, handler);
    } catch (const fl::web::Failure& e) {
        if (e.kind == fl::web::Failure::Kind::Aborted && stop_requested()) throw Abandoned{};
        throw failed(what, e, where);
    }
}

// Les en-têtes d'une réponse, en un objet JSON : les noms en minuscules, les valeurs d'un en-tête répété
// réunies par une virgule (par une fin de ligne pour « set-cookie », dont les valeurs en contiennent).
inline std::string headers_json(const fl::web::Response& response)
{
    std::vector<std::pair<std::string, std::string>> merged;
    for (const auto& h : response.headers) {
        const std::string name = http_detail::lowered(h.first);
        bool found = false;
        for (auto& m : merged) {
            if (m.first != name) continue;
            m.second += (name == "set-cookie" ? "\n" : ", ") + h.second;
            found = true;
        }
        if (!found) merged.emplace_back(name, h.second);
    }
    std::string out = "{";
    for (const auto& m : merged) out += (out.size() > 1 ? ", " : "") + http_detail::json_string(m.first) + ": " + http_detail::json_string(m.second);
    return out + "}";
}

}  // namespace web_detail

inline std::string to_string(const WebSession& web)
{
    if (!web.state) return "session web ordinaire";
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(web.state->mutex);
#endif
    return std::string("session web ") + (web.state->client ? "ouverte" : "fermée") + (web.state->base.empty() ? std::string() : " (" + web.state->base + ")");
}

// ----------------------------------------------------------------------------------------
// La session
// ----------------------------------------------------------------------------------------

// « Session web ». base : l'adresse de base, ou rien. cookies : garde ceux que posent les serveurs. proxy :
// « proxy.exemple.fr:8080 » ; vide, celui du système ; « aucun », sans proxy quoi que le système ait réglé
// (un appareil du réseau local, que le proxy de l'entreprise ne sait pas joindre).
inline WebSession web_session(const std::string& base, bool verify, bool follow, bool cookies, const std::string& proxy, const char* where)
{
    WebSession web;
    web.state = std::make_shared<WebState>();
    std::string root = http_detail::stripped(base);
    if (!root.empty()) {
        root = web_detail::address(std::string(), root, where);
        if (root.find('?') != std::string::npos)
            throw Error(kBadValue, "l'adresse de base d'une session ne porte pas de « ? » : « " + web_detail::shown(root) + " »", where ? where : "");
        while (root.back() == '/') root.pop_back();
    }
    const std::string through = http_detail::stripped(proxy);
    for (const char c : through)
        if (static_cast<unsigned char>(c) <= 0x20 || static_cast<unsigned char>(c) >= 0x7F)
            throw Error(kBadValue, "proxy incorrect : « " + proxy + " » (« proxy.exemple.fr:8080 »)", where ? where : "");
    web.state->base = root;
    web.state->verify = verify;
    web.state->follow = follow;
    fl::web::ClientSettings c;
    c.cookies = cookies;
    c.direct = http_detail::same_name(through, "aucun") || http_detail::same_name(through, "direct") || http_detail::same_name(through, "none");
    c.proxy = c.direct ? std::string() : through;
    c.agent = web_detail::kAgent;
    try {
        web.state->client = fl::web::openClient(c);
    } catch (const fl::web::Failure& e) {
        throw Error(kWebError, std::string("session web impossible : ") + e.what(), where ? where : "");
    }
    return web;
}

// « Ajouter un en-tête » : à toutes les requêtes de la session. Il remplace celui du même nom ; une valeur
// vide le retire.
inline void web_header(const WebSession& web, const std::string& name, const std::string& value, const char* where)
{
    WebState& state = web_detail::opened(web, where);
    const std::string n = http_detail::stripped(name);
    web_detail::check_header(n, value, where);
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(state.mutex);
#endif
    if (!state.client) throw Error(kWebError, "session web fermée : « Session web » en ouvre une autre", where ? where : "");
    web_detail::set_header(state.headers, n, http_detail::stripped(value));
}

// « Identifiants » : le nom et le mot de passe que demandent certains serveurs (« Basic »), envoyés avec
// chaque requête de la session.
inline void web_auth_basic(const WebSession& web, const std::string& user, const std::string& password, const char* where)
{
    if (user.find(':') != std::string::npos) throw Error(kBadValue, "un nom d'utilisateur ne contient pas de « : » (« " + user + " »)", where ? where : "");
    web_header(web, "Authorization", user.empty() && password.empty() ? std::string() : "Basic " + http_detail::base64(user + ":" + password), where);
}

// « Jeton » : le jeton d'accès que demandent la plupart des API (« Bearer »).
inline void web_auth_bearer(const WebSession& web, const std::string& token, const char* where)
{
    const std::string t = http_detail::stripped(token);
    for (const char c : t)
        if (static_cast<unsigned char>(c) <= 0x20 || static_cast<unsigned char>(c) >= 0x7F)
            throw Error(kBadValue, "jeton incorrect : il ne contient ni espace ni accent", where ? where : "");
    web_header(web, "Authorization", t.empty() ? std::string() : "Bearer " + t, where);
}

// « Fermer la session » : ses connexions sont rendues au système, ses cookies oubliés. Fermer une session
// fermée, ou la session ordinaire, ne fait rien.
inline void web_close(const WebSession& web)
{
    if (!web.state) return;
    std::shared_ptr<fl::web::Client> doomed;   // rendu hors du verrou ; une requête en cours le garde jusqu'à sa fin
    {
#if defined(FLRT_TASKS)
        const std::lock_guard<std::mutex> lock(web.state->mutex);
#endif
        doomed = std::move(web.state->client);
        web.state->client.reset();
        web.state->headers.clear();
    }
}

inline bool web_is_open(const WebSession& web)
{
    if (!web.state) return true;
#if defined(FLRT_TASKS)
    const std::lock_guard<std::mutex> lock(web.state->mutex);
#endif
    return web.state->client != nullptr;
}

// ----------------------------------------------------------------------------------------
// Les requêtes
// ----------------------------------------------------------------------------------------

// « Requête web » : la méthode, l'adresse, le corps. Rend le corps de la réponse ; code reçoit son statut,
// et headers, s'il est donné, ses en-têtes en JSON. type : le type du corps envoyé (json, text, form, xml,
// bytes ; none : celui des en-têtes de la session). strict : une réponse 4xx ou 5xx lève une erreur. Dans
// une tâche priée de s'arrêter : un corps vide, et code reste à 0.
inline std::string web_request(const WebSession& web, const std::string& method, const std::string& url, const std::string& body, const std::string& type,
                               bool strict, int32_t timeout_ms, int32_t& code, std::string* headers, const char* where)
{
    code = 0;
    if (headers) headers->clear();
    const std::string verb = web_detail::method_of(method, where);
    const bool carries = verb == "POST" || verb == "PUT" || verb == "PATCH" || !body.empty();
    if (carries && (verb == "GET" || verb == "HEAD"))
        throw Error(kBadValue, "une requête " + verb + " n'emporte pas de corps : ce qui est câblé sur « corps » serait perdu", where ? where : "");
    std::vector<std::pair<std::string, std::string>> extra;
    const std::string sent = web_detail::content_type(type);
    if (carries && !sent.empty()) extra.emplace_back("Content-Type", sent);
    web_detail::TextBody text(body);
    std::string what = verb;
    web_detail::Collector collector(what, where);
    fl::web::Response response;
    try {
        response = web_detail::exchange(web, verb, url, carries ? &text : nullptr, extra, timeout_ms, collector, what, where);
    } catch (const web_detail::Abandoned&) {
        return std::string();
    }
    code = static_cast<int32_t>(response.status);
    if (headers) *headers = web_detail::headers_json(response);
    if (strict && response.status >= 400) throw web_detail::refused(what, response, collector.text, where);
    return web_detail::text_of(std::move(collector.text), response);
}

// « Lire une adresse (GET) ».
inline std::string web_get(const WebSession& web, const std::string& url, bool strict, int32_t timeout_ms, int32_t& code, const char* where)
{
    return web_request(web, "GET", url, std::string(), "none", strict, timeout_ms, code, nullptr, where);
}

// « Envoyer des données (POST) ».
inline std::string web_post(const WebSession& web, const std::string& url, const std::string& body, const std::string& type, bool strict, int32_t timeout_ms,
                            int32_t& code, const char* where)
{
    return web_request(web, "POST", url, body, type, strict, timeout_ms, code, nullptr, where);
}

// ----------------------------------------------------------------------------------------
// Les fichiers
// ----------------------------------------------------------------------------------------

namespace web_detail {

// Qui reçoit une réponse dans un fichier : ouvert quand la réponse commence, et seulement si elle n'est pas
// un refus que le bloc tient pour une erreur (ce que le serveur en dit est alors gardé pour le message).
class Downloader : public fl::web::Handler {
public:
    Downloader(std::filesystem::path partial, std::string shownPath, bool strict, const char* where)
        : partial_(std::move(partial)), path_(std::move(shownPath)), strict_(strict), where_(where ? where : "")
    {
    }
    ~Downloader() override { close(); }
    Downloader(const Downloader&) = delete;
    Downloader& operator=(const Downloader&) = delete;

    bool head(const fl::web::Response& response) override
    {
        refusal_ = strict_ && response.status >= 400;
        if (refusal_) return true;
        file_ = open_file(partial_, "wb");
        if (!file_) file_failure("impossible d'écrire le fichier", path_, last_error(), where_.c_str());
        return true;
    }
    bool body(const char* data, std::size_t size) override
    {
        if (refusal_) {
            if (said.size() < 4096) said.append(data, (std::min)(size, std::size_t(4096) - said.size()));
            return true;
        }
        if (std::fwrite(data, 1, size, file_) != size) file_failure("impossible d'écrire le fichier", path_, last_error(), where_.c_str());
        written += static_cast<double>(size);
        return true;
    }
    bool proceed() override { return !stop_requested(); }

    // Ferme le fichier ; faux si ce qui restait à écrire n'a pas pu l'être.
    bool close()
    {
        if (!file_) return true;
        const bool ok = std::fclose(file_) == 0;
        file_ = nullptr;
        return ok;
    }

    std::string said;       // le début de ce que le serveur dit d'un refus
    double written = 0.0;   // les octets écrits

private:
    std::filesystem::path partial_;
    std::string path_;
    bool strict_;
    std::string where_;
    std::FILE* file_ = nullptr;
    bool refusal_ = false;
};

// Le nom que l'adresse donne à ce qu'elle désigne : le dernier morceau de son chemin, décodé.
inline std::string name_from(const std::string& url)
{
    fl::web::Address a;
    std::string path = fl::web::splitAddress(url, a) ? a.target : std::string();
    const std::size_t question = path.find('?');
    if (question != std::string::npos) path.erase(question);
    const std::size_t slash = path.rfind('/');
    std::string raw = slash == std::string::npos ? path : path.substr(slash + 1), name;
    if (!http_detail::percent_decoded(raw, false, name)) name = raw;
    // Rien qui sorte du dossier, ni qu'un système refuse dans un nom de fichier.
    for (char& c : name)
        if (static_cast<unsigned char>(c) < 0x20 || c == '/' || c == '\\' || c == ':' || c == '*' || c == '?' || c == '"' || c == '<' || c == '>' || c == '|') c = '_';
    while (!name.empty() && (name.back() == '.' || name.back() == ' ')) name.pop_back();
    return name.empty() || name == "." || name == ".." ? std::string("telechargement") : name;
}

}  // namespace web_detail

// « Télécharger un fichier » : écrit le corps de la réponse dans un fichier, à mesure qu'il arrive. path :
// le fichier, ou un dossier existant, où il prend le nom que lui donne l'adresse. Le fichier n'apparaît sous
// son nom qu'une fois entier ; un fichier du même nom est remplacé. Rend son chemin ; size reçoit sa taille.
// Dans une tâche priée de s'arrêter : rien n'est écrit, le chemin rendu est vide, et code reste à 0.
inline std::string web_download(const WebSession& web, const std::string& url, const std::string& path, bool strict, int32_t timeout_ms, double& size,
                                int32_t& code, const char* where)
{
    size = 0.0;
    code = 0;
    if (http_detail::stripped(path).empty()) throw Error(kBadValue, "le chemin du fichier à écrire est vide", where ? where : "");
    web_detail::check_timeout(timeout_ms, where);
    const web_detail::Settings s = web_detail::settings_of(web, where);
    const std::string from = web_detail::address(s.base, url, where);
    std::filesystem::path target = to_path(path);
    std::error_code ec;
    if (std::filesystem::is_directory(target, ec)) target /= to_path(web_detail::name_from(from));
    const std::string shownPath = from_path(target);
    std::filesystem::path partial = target;
    partial += ".partiel";
    std::string what;
    web_detail::Downloader downloader(partial, shownPath, strict, where);
    // Quoi qu'il arrive, le fichier inachevé ne reste pas.
    struct Cleanup {
        web_detail::Downloader& d;
        const std::filesystem::path& p;
        bool keep = false;
        ~Cleanup()
        {
            if (keep) return;
            d.close();
            std::error_code ignored;
            std::filesystem::remove(p, ignored);
        }
    } cleanup{downloader, partial};
    fl::web::Response response;
    try {
        response = web_detail::exchange(web, "GET", from, nullptr, {}, timeout_ms, downloader, what, where);
    } catch (const web_detail::Abandoned&) {
        return std::string();   // le fichier inachevé est retiré en sortant
    }
    code = static_cast<int32_t>(response.status);
    if (strict && response.status >= 400) throw web_detail::refused(what, response, downloader.said, where);
    if (!downloader.close()) file_failure("impossible d'écrire le fichier", shownPath, last_error(), where);
    // Le fichier prend son nom : renommé d'un coup là où le système sait remplacer, sinon l'ancien est retiré d'abord.
    std::filesystem::rename(partial, target, ec);
    if (ec) {
        std::error_code removal;
        std::filesystem::remove(target, removal);
        std::filesystem::rename(partial, target, ec);
    }
    if (ec) file_failure("impossible d'écrire le fichier", shownPath, ec, where);
    cleanup.keep = true;
    size = downloader.written;
    return shownPath;
}

// « Envoyer un fichier » : le contenu du fichier, lu à mesure, est le corps de la requête. how : put (PUT,
// le contenu brut), post (POST, le contenu brut), form (POST, un formulaire « multipart » dont le fichier
// est le champ field, comme l'envoie une page web). Rend le corps de la réponse.
inline std::string web_upload(const WebSession& web, const std::string& url, const std::string& path, const std::string& how, const std::string& field,
                              bool strict, int32_t timeout_ms, int32_t& code, const char* where)
{
    code = 0;
    if (how != "put" && how != "post" && how != "form") throw Error(kBadValue, "manière d'envoyer inconnue : « " + how + " » (put, post ou form)", where ? where : "");
    if (http_detail::stripped(path).empty()) throw Error(kBadValue, "le chemin du fichier à envoyer est vide", where ? where : "");
    const std::string name = from_path(to_path(path).filename());
    const std::string kind = http_detail::content_type_of(name);
    std::string before, after, sent = kind;
    if (how == "form") {
        const std::string part = http_detail::stripped(field);
        if (part.empty() || part.find_first_of("\"\r\n") != std::string::npos)
            throw Error(kBadValue, "nom de champ incorrect : « " + field + " » (ni vide, ni guillemet, ni fin de ligne)", where ? where : "");
        // Une limite que le fichier ne peut pas contenir par hasard : 24 chiffres tirés au sort.
        std::string boundary = "----filaire";
        for (int k = 0; k < 24; ++k) boundary += static_cast<char>('0' + static_cast<int>(random01() * 10.0) % 10);
        std::string shownName;
        for (const char c : name) {
            if (c == '"') shownName += "%22";
            else if (c != '\r' && c != '\n') shownName += c;
        }
        before = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"" + part + "\"; filename=\"" + shownName + "\"\r\nContent-Type: " + kind + "\r\n\r\n";
        after = "\r\n--" + boundary + "--\r\n";
        sent = "multipart/form-data; boundary=" + boundary;
    }
    web_detail::FileBody body(path, before, after, where);
    std::string what = how == "put" ? "PUT" : "POST";
    web_detail::Collector collector(what, where);
    fl::web::Response response;
    try {
        response = web_detail::exchange(web, how == "put" ? "PUT" : "POST", url, &body, {{"Content-Type", sent}}, timeout_ms, collector, what, where);
    } catch (const web_detail::Abandoned&) {
        return std::string();
    }
    code = static_cast<int32_t>(response.status);
    if (strict && response.status >= 400) throw web_detail::refused(what, response, collector.text, where);
    return web_detail::text_of(std::move(collector.text), response);
}

}  // namespace flrt
