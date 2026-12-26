// fl_http.h — ce que partagent le client web (fl_web.h) et le serveur HTTP (fl_serve.h) des programmes
// générés par Filaire (famille Web, 0.36) : l'encodage des adresses, le nom des statuts, le type d'un
// contenu d'après le nom d'un fichier, les en-têtes. En-tête seul, qui ne demande rien au système : copié
// tel quel dans build/gen, comme fl_runtime.h.
//
// Les erreurs de la famille Web ont le code -11 (kWebError).
#pragma once

#include <cstdint>
#include <cstring>
#include <ctime>
#include <initializer_list>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"

namespace flrt {

// Code des erreurs de la famille Web : une requête sans réponse, une réponse 4xx ou 5xx qu'un bloc tient
// pour une erreur, un serveur qui ne s'ouvre pas.
constexpr int32_t kWebError = -11;

namespace http_detail {

inline bool is_alnum(unsigned char c) { return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'); }
inline char lower_ascii(char c) { return c >= 'A' && c <= 'Z' ? static_cast<char>(c - 'A' + 'a') : c; }

// En minuscules, pour les lettres sans accent : les noms des en-têtes, des méthodes, des extensions.
inline std::string lowered(std::string s)
{
    for (char& c : s) c = lower_ascii(c);
    return s;
}

inline bool same_name(const std::string& a, const std::string& b)
{
    if (a.size() != b.size()) return false;
    for (std::size_t k = 0; k < a.size(); ++k)
        if (lower_ascii(a[k]) != lower_ascii(b[k])) return false;
    return true;
}

inline bool starts_nocase(const std::string& text, const char* start)
{
    std::size_t k = 0;
    for (; start[k]; ++k)
        if (k >= text.size() || lower_ascii(text[k]) != start[k]) return false;
    return true;
}

// Sans les espaces et tabulations du début et de la fin.
inline std::string stripped(const std::string& s)
{
    std::size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t' || s[a] == '\r' || s[a] == '\n')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r' || s[b - 1] == '\n')) --b;
    return s.substr(a, b - a);
}

inline int hex_digit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

inline void append_escape(std::string& out, unsigned char c)
{
    static const char* const digits = "0123456789ABCDEF";
    out += '%';
    out += digits[c >> 4];
    out += digits[c & 15];
}

// Tout ce qui n'est ni une lettre sans accent, ni un chiffre, ni « - . _ ~ » devient %XX, octet par octet
// (un caractère accentué, en UTF-8, en donne deux) : le texte peut alors être le morceau d'une adresse.
inline std::string percent_encoded(const std::string& text)
{
    std::string out;
    out.reserve(text.size() + text.size() / 4);
    for (const char ch : text) {
        const auto c = static_cast<unsigned char>(ch);
        if (is_alnum(c) || c == '-' || c == '.' || c == '_' || c == '~')
            out += ch;
        else
            append_escape(out, c);
    }
    return out;
}

// L'inverse : %XX redevient un octet ; plus : un « + » vaut une espace (les formulaires). Faux si un « % »
// n'est pas suivi de deux chiffres hexadécimaux.
inline bool percent_decoded(const std::string& text, bool plus, std::string& out)
{
    out.clear();
    out.reserve(text.size());
    for (std::size_t k = 0; k < text.size(); ++k) {
        if (text[k] == '%') {
            if (k + 2 >= text.size()) return false;
            const int hi = hex_digit(text[k + 1]), lo = hex_digit(text[k + 2]);
            if (hi < 0 || lo < 0) return false;
            out += static_cast<char>(hi * 16 + lo);
            k += 2;
        } else {
            out += plus && text[k] == '+' ? ' ' : text[k];
        }
    }
    return true;
}

// « a=1&b=deux+mots » : les couples d'une question d'adresse ou d'un formulaire, décodés. Un morceau mal
// encodé est gardé tel quel.
inline std::vector<std::pair<std::string, std::string>> parsed_pairs(const std::string& text)
{
    std::vector<std::pair<std::string, std::string>> pairs;
    for (std::size_t at = 0; at <= text.size();) {
        const std::size_t end = text.find('&', at);
        const std::string piece = text.substr(at, end == std::string::npos ? std::string::npos : end - at);
        at = end == std::string::npos ? text.size() + 1 : end + 1;
        if (piece.empty()) continue;
        const std::size_t eq = piece.find('=');
        const std::string rawName = piece.substr(0, eq), rawValue = eq == std::string::npos ? std::string() : piece.substr(eq + 1);
        std::string name, value;
        if (!percent_decoded(rawName, true, name)) name = rawName;
        if (!percent_decoded(rawValue, true, value)) value = rawValue;
        pairs.emplace_back(name, value);
    }
    return pairs;
}

// Le nom d'un statut, comme l'écrit la norme : « Not Found ». Vide pour un statut qu'elle ne nomme pas.
inline const char* status_phrase(int code)
{
    switch (code) {
        case 100: return "Continue";
        case 101: return "Switching Protocols";
        case 200: return "OK";
        case 201: return "Created";
        case 202: return "Accepted";
        case 204: return "No Content";
        case 206: return "Partial Content";
        case 301: return "Moved Permanently";
        case 302: return "Found";
        case 303: return "See Other";
        case 304: return "Not Modified";
        case 307: return "Temporary Redirect";
        case 308: return "Permanent Redirect";
        case 400: return "Bad Request";
        case 401: return "Unauthorized";
        case 403: return "Forbidden";
        case 404: return "Not Found";
        case 405: return "Method Not Allowed";
        case 406: return "Not Acceptable";
        case 408: return "Request Timeout";
        case 409: return "Conflict";
        case 410: return "Gone";
        case 411: return "Length Required";
        case 413: return "Content Too Large";
        case 414: return "URI Too Long";
        case 415: return "Unsupported Media Type";
        case 418: return "I'm a teapot";
        case 422: return "Unprocessable Content";
        case 429: return "Too Many Requests";
        case 431: return "Request Header Fields Too Large";
        case 500: return "Internal Server Error";
        case 501: return "Not Implemented";
        case 502: return "Bad Gateway";
        case 503: return "Service Unavailable";
        case 504: return "Gateway Timeout";
        default: break;
    }
    return "";
}

// Le type d'un contenu, d'après l'extension d'un nom de fichier : ce qu'un navigateur veut savoir pour
// l'afficher. Ce qui n'est pas reconnu est une suite d'octets.
inline std::string content_type_of(const std::string& path)
{
    const std::size_t dot = path.find_last_of("./\\");
    const std::string ext = dot == std::string::npos || path[dot] != '.' ? std::string() : lowered(path.substr(dot + 1));
    static const struct {
        const char* ext;
        const char* type;
    } known[] = {
        {"html", "text/html; charset=utf-8"}, {"htm", "text/html; charset=utf-8"}, {"css", "text/css; charset=utf-8"},
        {"js", "text/javascript; charset=utf-8"}, {"mjs", "text/javascript; charset=utf-8"}, {"json", "application/json"},
        {"txt", "text/plain; charset=utf-8"}, {"log", "text/plain; charset=utf-8"}, {"md", "text/plain; charset=utf-8"},
        {"ini", "text/plain; charset=utf-8"}, {"csv", "text/csv; charset=utf-8"}, {"xml", "application/xml"},
        {"svg", "image/svg+xml"}, {"png", "image/png"}, {"jpg", "image/jpeg"}, {"jpeg", "image/jpeg"}, {"gif", "image/gif"},
        {"webp", "image/webp"}, {"bmp", "image/bmp"}, {"ico", "image/x-icon"}, {"pdf", "application/pdf"},
        {"zip", "application/zip"}, {"gz", "application/gzip"}, {"wasm", "application/wasm"}, {"woff", "font/woff"},
        {"woff2", "font/woff2"}, {"ttf", "font/ttf"}, {"mp3", "audio/mpeg"}, {"wav", "audio/wav"}, {"mp4", "video/mp4"},
        {"webm", "video/webm"},
    };
    for (const auto& k : known)
        if (ext == k.ext) return k.type;
    return "application/octet-stream";
}

// Un type de contenu qui se lit comme du texte : text/…, du JSON, du XML, un formulaire.
inline bool textual_type(const std::string& type)
{
    const std::string t = lowered(type);
    return t.compare(0, 5, "text/") == 0 || t.find("json") != std::string::npos || t.find("xml") != std::string::npos ||
           t.find("javascript") != std::string::npos || t.find("x-www-form-urlencoded") != std::string::npos;
}

// Un nom d'en-tête : des lettres sans accent, des chiffres, et quelques signes (la norme dit « token »).
inline bool valid_header_name(const std::string& name)
{
    if (name.empty()) return false;
    for (const char ch : name) {
        const auto c = static_cast<unsigned char>(ch);
        if (!is_alnum(c) && !(c != 0 && std::strchr("!#$%&'*+-.^_`|~", ch))) return false;
    }
    return true;
}

// Une valeur d'en-tête : ni fin de ligne ni caractère de contrôle, qui la feraient déborder sur l'en-tête
// suivant.
inline bool valid_header_value(const std::string& value)
{
    for (const char ch : value) {
        const auto c = static_cast<unsigned char>(ch);
        if ((c < 0x20 && c != '\t') || c == 0x7F) return false;
    }
    return true;
}

// Une chaîne comme l'écrit le JSON : entre guillemets, ce qui doit l'être échappé.
inline std::string json_string(const std::string& s)
{
    static const char* const digits = "0123456789abcdef";
    std::string out = "\"";
    for (const char ch : s) {
        const auto c = static_cast<unsigned char>(ch);
        if (ch == '"') out += "\\\"";
        else if (ch == '\\') out += "\\\\";
        else if (ch == '\n') out += "\\n";
        else if (ch == '\r') out += "\\r";
        else if (ch == '\t') out += "\\t";
        else if (c < 0x20) {
            out += "\\u00";
            out += digits[c >> 4];
            out += digits[c & 15];
        } else {
            out += ch;
        }
    }
    return out + "\"";
}

// Le texte en base 64, pour l'en-tête des identifiants.
inline std::string base64(const std::string& data)
{
    static const char* const table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    out.reserve((data.size() + 2) / 3 * 4);
    for (std::size_t k = 0; k < data.size(); k += 3) {
        const std::size_t left = data.size() - k;
        const unsigned a = static_cast<unsigned char>(data[k]);
        const unsigned b = left > 1 ? static_cast<unsigned char>(data[k + 1]) : 0u;
        const unsigned c = left > 2 ? static_cast<unsigned char>(data[k + 2]) : 0u;
        out += table[a >> 2];
        out += table[((a & 3u) << 4) | (b >> 4)];
        out += left > 1 ? table[((b & 15u) << 2) | (c >> 6)] : '=';
        out += left > 2 ? table[c & 63u] : '=';
    }
    return out;
}

// La date d'un en-tête HTTP, à l'heure universelle : « Tue, 15 Dec 2026 09:00:00 GMT ». Calculée ici, sans
// les fonctions de date du système, dont le résultat est commun à tous les fils d'exécution.
inline std::string http_date(std::time_t t)
{
    static const char* const days[] = {"Thu", "Fri", "Sat", "Sun", "Mon", "Tue", "Wed"};   // le 1er janvier 1970 était un jeudi
    static const char* const months[] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    long long seconds = static_cast<long long>(t);
    if (seconds < 0) seconds = 0;
    const long long day = seconds / 86400;
    const int rest = static_cast<int>(seconds % 86400);
    // Le jour compté depuis 1970, en année, mois et jour du calendrier grégorien (algorithme de H. Hinnant).
    const long long z = day + 719468;
    const long long era = z / 146097;
    const long long doe = z - era * 146097;
    const long long yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    const long long doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const long long mp = (5 * doy + 2) / 153;
    const int d = static_cast<int>(doy - (153 * mp + 2) / 5 + 1);
    const int m = static_cast<int>(mp < 10 ? mp + 3 : mp - 9);
    const long long y = yoe + era * 400 + (m <= 2 ? 1 : 0);
    const auto two = [](int v) { return std::string(v < 10 ? "0" : "") + std::to_string(v); };
    return std::string(days[day % 7]) + ", " + two(d) + " " + months[m - 1] + " " + std::to_string(y) + " " + two(rest / 3600) + ":" + two(rest / 60 % 60) + ":" +
           two(rest % 60) + " GMT";
}

}  // namespace http_detail

// « Encoder pour une adresse ».
inline std::string web_encode(const std::string& text) { return http_detail::percent_encoded(text); }

// « Décoder d'une adresse » : %XX redevient un octet, « + » une espace.
inline std::string web_decode(const std::string& text, const char* where)
{
    std::string out;
    if (!http_detail::percent_decoded(text, true, out))
        throw Error(kBadValue, "texte mal encodé : un « % » doit être suivi de deux chiffres hexadécimaux (« %20 ») dans « " + text + " »", where ? where : "");
    return out;
}

// « Paramètres d'adresse » : ajoute à l'adresse des couples nom = valeur, encodés, après un « ? », ou après
// un « & » si elle a déjà une question. Un nom vide est passé ; une adresse vide rend les couples seuls, ce
// qu'attend le corps d'un formulaire.
inline std::string web_query(const std::string& url, std::initializer_list<std::string> names, std::initializer_list<std::string> values)
{
    std::string pairs;
    auto value = values.begin();
    for (const std::string& name : names) {
        const std::string v = value != values.end() ? *value++ : std::string();
        if (name.empty()) continue;
        if (!pairs.empty()) pairs += '&';
        pairs += http_detail::percent_encoded(name) + "=" + http_detail::percent_encoded(v);
    }
    if (url.empty() || pairs.empty()) return url + pairs;
    // Ce qui suit un « # » n'est pas envoyé au serveur : les paramètres passent avant.
    const std::size_t hash = url.find('#');
    const std::string head = url.substr(0, hash), tail = hash == std::string::npos ? std::string() : url.substr(hash);
    const char last = head.empty() ? '\0' : head.back();
    const char* const joint = head.find('?') == std::string::npos ? "?" : (last == '?' || last == '&') ? "" : "&";
    return head + joint + pairs + tail;
}

}  // namespace flrt
