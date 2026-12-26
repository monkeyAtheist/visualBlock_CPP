// web_transport.cpp — les requêtes HTTP et HTTPS d'un programme, sans programme externe (Filaire 0.36).
// Voir web_transport.h. Compilé à part : les en-têtes du système et leurs macros restent ici.
//
// Deux écritures, une par système. Sous Windows, WinHTTP, en mode synchrone : une requête est une suite
// d'appels qui attendent chacun au plus le temps qu'on leur donne. Ailleurs, libcurl, chargée pendant
// l'exécution (dlopen) : ses fonctions sont déclarées ici, ses options désignées par leur numéro, qui ne
// change pas d'une version à l'autre de la bibliothèque (son interface binaire est la même depuis 2006).

// Avant tout en-tête : les MinGW-w64 anciens visent Windows XP si on ne leur dit rien.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "web_transport.h"

#include <cctype>
#include <chrono>
#include <cstring>
#include <exception>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <winhttp.h>
#if defined(_MSC_VER)
// Avec MSVC, la bibliothèque se demande ici ; MinGW la reçoit en ligne de commande (-lwinhttp).
#pragma comment(lib, "winhttp.lib")
#endif
// Des en-têtes anciens ne connaissent pas ce que Windows 8.1 a ajouté.
#ifndef WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY
#define WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY 4
#endif
#ifndef WINHTTP_OPTION_DECOMPRESSION
#define WINHTTP_OPTION_DECOMPRESSION 118
#endif
#ifndef WINHTTP_DECOMPRESSION_FLAG_ALL
#define WINHTTP_DECOMPRESSION_FLAG_ALL 0x00000003
#endif
#else
#include <dlfcn.h>
#include <mutex>
#endif

namespace fl::web {

namespace {

using Clock = std::chrono::steady_clock;

bool startsWith(const std::string& text, const char* start)
{
    const std::size_t n = std::strlen(start);
    if (text.size() < n) return false;
    for (std::size_t k = 0; k < n; ++k)
        if (std::tolower(static_cast<unsigned char>(text[k])) != static_cast<unsigned char>(start[k])) return false;
    return true;
}

std::string trimmed(const std::string& text)
{
    std::size_t a = 0, b = text.size();
    while (a < b && (text[a] == ' ' || text[a] == '\t' || text[a] == '\r' || text[a] == '\n')) ++a;
    while (b > a && (text[b - 1] == ' ' || text[b - 1] == '\t' || text[b - 1] == '\r' || text[b - 1] == '\n')) --b;
    return text.substr(a, b - a);
}

// « exemple.fr:8443 », pour les messages : le port n'est dit que s'il n'est pas celui du protocole.
std::string where(const Request& request)
{
    Address a;
    if (!splitAddress(request.url, a)) return "« " + request.url + " »";
    return a.port == (a.secure ? 443 : 80) ? a.host : a.host + ":" + std::to_string(a.port);
}

std::string seconds(int ms)
{
    const int tenths = (ms + 50) / 100;
    return std::to_string(tenths / 10) + (tenths % 10 ? "," + std::to_string(tenths % 10) : std::string()) + " s";
}

// Le message d'un délai dépassé : lequel, et de combien il était.
std::string lateness(const Request& request)
{
    if (request.totalMs >= 0) return "pas de réponse complète de " + where(request) + " dans le délai (" + seconds(request.totalMs) + ")";
    return where(request) + " n'envoie plus rien depuis " + seconds(request.silenceMs);
}

}  // namespace

bool splitAddress(const std::string& url, Address& out)
{
    out = Address();
    std::size_t at = 0;
    if (startsWith(url, "http://")) {
        at = 7;
    } else if (startsWith(url, "https://")) {
        at = 8;
        out.secure = true;
    } else {
        return false;
    }
    const std::size_t end = url.find_first_of("/?#", at);
    const std::string authority = url.substr(at, end == std::string::npos ? std::string::npos : end - at);
    if (authority.empty() || authority.find('@') != std::string::npos) return false;
    std::string host = authority, port;
    if (authority[0] == '[') {   // une adresse IPv6 : « [::1]:8080 »
        const std::size_t close = authority.find(']');
        if (close == std::string::npos) return false;
        host = authority.substr(0, close + 1);
        const std::string rest = authority.substr(close + 1);
        if (!rest.empty() && rest[0] != ':') return false;
        port = rest.empty() ? std::string() : rest.substr(1);
    } else {
        const std::size_t colon = authority.rfind(':');
        if (colon != std::string::npos) {
            host = authority.substr(0, colon);
            port = authority.substr(colon + 1);
        }
    }
    if (host.empty() || host == "[]") return false;
    out.port = out.secure ? 443 : 80;
    if (!port.empty()) {
        if (port.size() > 5) return false;
        int value = 0;
        for (const char c : port) {
            if (c < '0' || c > '9') return false;
            value = value * 10 + (c - '0');
        }
        if (value < 1 || value > 65535) return false;
        out.port = value;
    }
    out.host = host;
    std::string target = end == std::string::npos ? std::string("/") : url.substr(end);
    const std::size_t hash = target.find('#');
    if (hash != std::string::npos) target.erase(hash);
    if (target.empty() || target[0] != '/') target = "/" + target;   // « http://hôte?x=1 »
    out.target = target;
    return true;
}

void addHeaderLine(Response& response, const std::string& raw)
{
    const std::string line = trimmed(raw);
    if (line.empty()) return;
    if (startsWith(line, "http/")) {
        // « HTTP/1.1 200 OK », « HTTP/2 200 » : une réponse neuve (après une redirection, un « 100 Continue »).
        response.headers.clear();
        response.status = 0;
        response.reason.clear();
        const std::size_t space = line.find(' ');
        if (space == std::string::npos) return;
        std::size_t k = space + 1;
        for (; k < line.size() && line[k] >= '0' && line[k] <= '9' && response.status < 100000; ++k) response.status = response.status * 10 + (line[k] - '0');
        response.reason = trimmed(line.substr(k));
        return;
    }
    const std::size_t colon = line.find(':');
    if (colon == std::string::npos || colon == 0) return;
    response.headers.emplace_back(trimmed(line.substr(0, colon)), trimmed(line.substr(colon + 1)));
}

namespace {

#if defined(_WIN32)

// --------------------------------------------------------------------------------------------
// Windows : WinHTTP
// --------------------------------------------------------------------------------------------

std::wstring widen(const std::string& s)
{
    if (s.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    std::wstring w(static_cast<std::size_t>(n > 0 ? n : 0), L'\0');
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

std::string narrow(const std::wstring& w)
{
    if (w.empty()) return std::string();
    const int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<std::size_t>(n > 0 ? n : 0), '\0');
    if (n > 0) WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()), &s[0], n, nullptr, nullptr);
    return s;
}

// L'hôte est-il la machine même ? Ses requêtes ne passent par aucun proxy.
bool loopback(const std::string& host)
{
    std::string h = host;
    for (char& c : h) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return h == "localhost" || h == "[::1]" || h.compare(0, 4, "127.") == 0;
}

// Une poignée de WinHTTP, fermée à la sortie du bloc.
struct Handle {
    HINTERNET h = nullptr;
    Handle() = default;
    explicit Handle(HINTERNET handle) : h(handle) {}
    ~Handle()
    {
        if (h) WinHttpCloseHandle(h);
    }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
};

// Ce que la connexion sécurisée reproche au certificat du serveur : WinHTTP le dit à cette fonction, pendant
// l'appel qui échoue, et dans le fil qui l'a fait (les requêtes sont synchrones).
void CALLBACK secureFailure(HINTERNET, DWORD_PTR context, DWORD status, LPVOID information, DWORD length)
{
    if (status != WINHTTP_CALLBACK_STATUS_SECURE_FAILURE || !context || !information || length < sizeof(DWORD)) return;
    DWORD flags = 0;
    std::memcpy(&flags, information, sizeof flags);
    *reinterpret_cast<DWORD*>(context) |= flags;
}

std::string certificateFault(DWORD flags)
{
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_INVALID_CA)
        return "il est signé par une autorité que cette machine ne connaît pas (un certificat auto-signé, ou celui d'un équipement du réseau)";
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_CERT_CN_INVALID) return "il n'est pas au nom de cette adresse";
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_CERT_DATE_INVALID) return "il n'est plus valable, ou pas encore (l'horloge de la machine est-elle juste ?)";
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_CERT_REVOKED) return "il a été révoqué";
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_CERT_REV_FAILED) return "sa révocation n'a pas pu être vérifiée";
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_CERT_WRONG_USAGE) return "il n'est pas fait pour un serveur";
    if (flags & WINHTTP_CALLBACK_STATUS_FLAG_INVALID_CERT) return "il est illisible";
    return std::string();
}

// L'échec d'un appel de WinHTTP, d'après GetLastError.
Failure failure(DWORD e, const Request& request, DWORD certificate)
{
    using Kind = Failure::Kind;
    const std::string code = " (WinHTTP, erreur " + std::to_string(static_cast<unsigned long>(e)) + ")";
    const std::string host = where(request);
    switch (e) {
        case ERROR_WINHTTP_TIMEOUT: return Failure(Kind::Timeout, lateness(request) + code);
        case ERROR_WINHTTP_NAME_NOT_RESOLVED:
            return Failure(Kind::Resolve, "hôte introuvable : « " + host + " » n'est ni une adresse IP, ni un nom que le réseau connaît" + code);
        case ERROR_WINHTTP_CANNOT_CONNECT:
            return Failure(Kind::Connect, "connexion impossible à " + host + " : rien n'y écoute, ou un pare-feu la refuse" + code);
        case ERROR_WINHTTP_CONNECTION_ERROR: return Failure(Kind::Protocol, "la connexion à " + host + " a été coupée pendant l'échange" + code);
        case ERROR_WINHTTP_INVALID_SERVER_RESPONSE: return Failure(Kind::Protocol, host + " a répondu autre chose que du HTTP" + code);
        case ERROR_WINHTTP_SECURE_FAILURE: {
            const std::string fault = certificateFault(certificate);
            return Failure(Kind::Certificate, "le certificat de " + host + " n'est pas reconnu" + (fault.empty() ? std::string() : " : " + fault) + code);
        }
        case ERROR_WINHTTP_SECURE_CHANNEL_ERROR:
            return Failure(Kind::Secure, "la connexion sécurisée avec " + host + " ne s'établit pas (le serveur parle-t-il bien HTTPS sur ce port ?)" + code);
        case ERROR_WINHTTP_CLIENT_AUTH_CERT_NEEDED: return Failure(Kind::Secure, host + " demande un certificat client" + code);
        case ERROR_WINHTTP_REDIRECT_FAILED:
            return Failure(Kind::Redirects, "redirection impossible : plus de " + std::to_string(request.maxRedirects) + " à la suite, ou d'une adresse https:// vers une adresse http://" + code);
        case ERROR_WINHTTP_INVALID_URL:
        case ERROR_WINHTTP_UNRECOGNIZED_SCHEME: return Failure(Kind::Address, "adresse incorrecte : « " + request.url + " »" + code);
        case ERROR_WINHTTP_OPERATION_CANCELLED: return Failure(Kind::Aborted, "requête abandonnée" + code);
        default: break;
    }
    return Failure(Kind::Other, "la requête à " + host + " a échoué" + code);
}

class WinClient : public Client {
public:
    explicit WinClient(const ClientSettings& settings) : cookies_(settings.cookies)
    {
        const std::wstring agent = widen(settings.agent);
        if (settings.direct) {
            session_.h = WinHttpOpen(agent.c_str(), WINHTTP_ACCESS_TYPE_NO_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
        } else if (settings.proxy.empty()) {
            // Le proxy réglé sur la machine (y compris sa détection automatique), depuis Windows 8.1 ; avant,
            // celui des réglages de WinHTTP (netsh winhttp).
            session_.h = WinHttpOpen(agent.c_str(), WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
            if (!session_.h) session_.h = WinHttpOpen(agent.c_str(), WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
        } else {
            std::string proxy = settings.proxy;
            if (startsWith(proxy, "http://")) proxy.erase(0, 7);
            while (!proxy.empty() && proxy.back() == '/') proxy.pop_back();
            const std::wstring name = widen(proxy);
            session_.h = WinHttpOpen(agent.c_str(), WINHTTP_ACCESS_TYPE_NAMED_PROXY, name.c_str(), L"<local>", 0);
        }
        if (!session_.h)
            throw Failure(Failure::Kind::Unavailable, "WinHTTP ne s'ouvre pas (erreur " + std::to_string(static_cast<unsigned long>(GetLastError())) + ")");
        // Les réponses compressées (gzip, deflate) sont décompressées par WinHTTP, là où il sait le faire.
        DWORD decompression = WINHTTP_DECOMPRESSION_FLAG_ALL;
        WinHttpSetOption(session_.h, WINHTTP_OPTION_DECOMPRESSION, &decompression, sizeof decompression);
    }

    std::string engine() const override { return "WinHTTP"; }

    Response perform(const Request& request, Handler& handler) override
    {
        using Kind = Failure::Kind;
        Address address;
        if (!splitAddress(request.url, address)) throw Failure(Kind::Address, "adresse incorrecte : « " + request.url + " »");
        const Clock::time_point start = Clock::now();
        DWORD certificate = 0;   // ce que WinHTTP reproche au certificat, s'il le refuse
        const auto fail = [&](DWORD e) { return failure(e, request, certificate); };
        // Avant chaque appel qui peut attendre : ce qu'il reste du délai d'ensemble ou, sans lui, le temps
        // que le serveur peut rester muet. Faux : la requête est abandonnée par qui la reçoit.
        const auto allow = [&](HINTERNET h) {
            if (!handler.proceed()) throw Failure(Kind::Aborted, "requête abandonnée");
            DWORD most = static_cast<DWORD>(request.silenceMs > 0 ? request.silenceMs : 1);
            if (request.totalMs >= 0) {
                const long long spent = std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - start).count();
                if (spent >= request.totalMs) throw Failure(Kind::Timeout, lateness(request));
                most = static_cast<DWORD>(request.totalMs - spent);
            }
            WinHttpSetOption(h, WINHTTP_OPTION_SEND_TIMEOUT, &most, sizeof most);
            WinHttpSetOption(h, WINHTTP_OPTION_RECEIVE_TIMEOUT, &most, sizeof most);
            WinHttpSetOption(h, WINHTTP_OPTION_RECEIVE_RESPONSE_TIMEOUT, &most, sizeof most);
        };

        const Handle connection(WinHttpConnect(session_.h, widen(address.host).c_str(), static_cast<INTERNET_PORT>(address.port), 0));
        if (!connection.h) throw fail(GetLastError());
        const Handle exchange(WinHttpOpenRequest(connection.h, widen(request.method).c_str(), widen(address.target).c_str(), nullptr, WINHTTP_NO_REFERER,
                                                 WINHTTP_DEFAULT_ACCEPT_TYPES, address.secure ? WINHTTP_FLAG_SECURE : 0));
        if (!exchange.h) throw fail(GetLastError());
        const HINTERNET h = exchange.h;

        if (loopback(address.host)) {
            // La machine même : sans proxy, quoi que le système ait réglé pour le reste.
            WINHTTP_PROXY_INFO none{};
            none.dwAccessType = WINHTTP_ACCESS_TYPE_NO_PROXY;
            WinHttpSetOption(h, WINHTTP_OPTION_PROXY, &none, sizeof none);
        }
        const int connectMs = request.connectMs > 0 ? request.connectMs : 15000;
        const int wholeMs = request.totalMs >= 0 ? (request.totalMs > 0 ? request.totalMs : 1) : request.silenceMs;
        const int joinMs = request.totalMs >= 0 && wholeMs < connectMs ? wholeMs : connectMs;
        if (!WinHttpSetTimeouts(h, joinMs, joinMs, wholeMs, wholeMs)) throw fail(GetLastError());
        DWORD disabled = 0;
        if (!cookies_) disabled |= WINHTTP_DISABLE_COOKIES;
        if (!request.follow) disabled |= WINHTTP_DISABLE_REDIRECTS;
        if (disabled && !WinHttpSetOption(h, WINHTTP_OPTION_DISABLE_FEATURE, &disabled, sizeof disabled)) throw fail(GetLastError());
        DWORD redirects = static_cast<DWORD>(request.maxRedirects > 0 ? request.maxRedirects : 1);
        WinHttpSetOption(h, WINHTTP_OPTION_MAX_HTTP_AUTOMATIC_REDIRECTS, &redirects, sizeof redirects);
        if (address.secure && !request.verify) {
            DWORD ignored = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID | SECURITY_FLAG_IGNORE_CERT_CN_INVALID |
                            SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
            if (!WinHttpSetOption(h, WINHTTP_OPTION_SECURITY_FLAGS, &ignored, sizeof ignored)) throw fail(GetLastError());
        }
        if (address.secure) WinHttpSetStatusCallback(h, secureFailure, WINHTTP_CALLBACK_FLAG_SECURE_FAILURE, 0);
        for (const auto& header : request.headers) {
            const std::wstring line = widen(header.first + ": " + header.second);
            if (!WinHttpAddRequestHeaders(h, line.c_str(), static_cast<DWORD>(-1), WINHTTP_ADDREQ_FLAG_ADD | WINHTTP_ADDREQ_FLAG_REPLACE)) throw fail(GetLastError());
        }

        // L'envoi. Un corps en mémoire part avec la requête : WinHTTP sait le renvoyer de lui-même après une
        // redirection. Un corps lu à mesure (un fichier) est écrit ensuite ; s'il faut le renvoyer, WinHTTP
        // le demande (ERROR_WINHTTP_RESEND_REQUEST), et l'on reprend depuis son début.
        const std::uint64_t size = request.body ? request.body->size() : 0;
        if (size > 0xFFFFFFF0ull) throw Failure(Kind::Body, "le corps de la requête dépasse 4 Go");
        const char* const whole = request.body ? request.body->data() : nullptr;
        for (int attempt = 0;; ++attempt) {
            allow(h);
            BOOL ok = WinHttpSendRequest(h, WINHTTP_NO_ADDITIONAL_HEADERS, 0, whole ? const_cast<char*>(whole) : WINHTTP_NO_REQUEST_DATA,
                                         whole ? static_cast<DWORD>(size) : 0, static_cast<DWORD>(size), reinterpret_cast<DWORD_PTR>(&certificate));
            DWORD e = ok ? 0 : GetLastError();
            if (ok && request.body && !whole) {
                char buffer[16384];
                std::uint64_t sent = 0;
                while (ok && sent < size) {
                    const std::size_t n = request.body->read(buffer, sizeof buffer);
                    if (n == 0) throw Failure(Kind::Body, "le corps de la requête est plus court qu'annoncé");
                    for (std::size_t done = 0; ok && done < n;) {
                        allow(h);
                        DWORD written = 0;
                        ok = WinHttpWriteData(h, buffer + done, static_cast<DWORD>(n - done), &written);
                        if (!ok) e = GetLastError();
                        else if (written == 0) throw Failure(Kind::Protocol, "la connexion à " + where(request) + " n'accepte plus rien");
                        done += written;
                    }
                    sent += n;
                }
            }
            if (ok) {
                allow(h);
                ok = WinHttpReceiveResponse(h, nullptr);
                if (!ok) e = GetLastError();
            }
            if (ok) break;
            if (e != ERROR_WINHTTP_RESEND_REQUEST || attempt >= 5) throw fail(e);
            if (request.body && !request.body->rewind()) throw Failure(Kind::Body, "le corps de la requête ne se laisse pas relire, et " + where(request) + " le redemande");
        }

        // La réponse : son statut, ses en-têtes, l'adresse qui a répondu. (Pendant l'attente de la réponse,
        // rien ne pouvait l'abandonner : c'est le moment de le faire.)
        if (!handler.proceed()) throw Failure(Kind::Aborted, "requête abandonnée");
        Response response;
        DWORD bytes = 0;
        WinHttpQueryHeaders(h, WINHTTP_QUERY_RAW_HEADERS_CRLF, WINHTTP_HEADER_NAME_BY_INDEX, WINHTTP_NO_OUTPUT_BUFFER, &bytes, WINHTTP_NO_HEADER_INDEX);
        if (GetLastError() == ERROR_INSUFFICIENT_BUFFER && bytes > 0) {
            std::wstring raw(bytes / sizeof(wchar_t) + 1, L'\0');
            if (!WinHttpQueryHeaders(h, WINHTTP_QUERY_RAW_HEADERS_CRLF, WINHTTP_HEADER_NAME_BY_INDEX, &raw[0], &bytes, WINHTTP_NO_HEADER_INDEX)) throw fail(GetLastError());
            raw.resize(bytes / sizeof(wchar_t));
            const std::string text = narrow(raw);
            for (std::size_t at = 0; at < text.size();) {
                const std::size_t end = text.find("\r\n", at);
                addHeaderLine(response, text.substr(at, end == std::string::npos ? std::string::npos : end - at));
                if (end == std::string::npos) break;
                at = end + 2;
            }
        }
        DWORD status = 0;
        DWORD statusSize = sizeof status;
        if (!WinHttpQueryHeaders(h, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX, &status, &statusSize, WINHTTP_NO_HEADER_INDEX))
            throw fail(GetLastError());
        response.status = static_cast<int>(status);
        response.url = request.url;
        bytes = 0;
        WinHttpQueryOption(h, WINHTTP_OPTION_URL, nullptr, &bytes);
        if (GetLastError() == ERROR_INSUFFICIENT_BUFFER && bytes > 0) {
            std::wstring last(bytes / sizeof(wchar_t) + 1, L'\0');
            if (WinHttpQueryOption(h, WINHTTP_OPTION_URL, &last[0], &bytes)) {
                last.resize(bytes / sizeof(wchar_t));
                while (!last.empty() && last.back() == L'\0') last.pop_back();
                if (!last.empty()) response.url = narrow(last);
            }
        }
        if (!handler.head(response)) throw Failure(Kind::Aborted, "requête abandonnée");

        // Son corps, morceau par morceau, jusqu'à ce que WinHTTP n'ait plus rien.
        char buffer[16384];
        for (;;) {
            allow(h);
            DWORD got = 0;
            if (!WinHttpReadData(h, buffer, static_cast<DWORD>(sizeof buffer), &got)) throw fail(GetLastError());
            if (got == 0) break;
            if (!handler.body(buffer, got)) throw Failure(Kind::Aborted, "requête abandonnée");
        }
        return response;
    }

private:
    Handle session_;
    bool cookies_;
};

std::unique_ptr<Client> openClientNow(const ClientSettings& settings) { return std::make_unique<WinClient>(settings); }

#else

// --------------------------------------------------------------------------------------------
// Linux, macOS : libcurl, chargée pendant l'exécution
// --------------------------------------------------------------------------------------------

// Les options de curl_easy_setopt et de curl_easy_getinfo dont on se sert, par leur numéro (curl/curl.h).
// Un numéro dit aussi ce que l'option attend : jusqu'à 9 999 un long, à partir de 10 000 un pointeur, de
// 20 000 une fonction, de 30 000 un entier de 64 bits.
enum : int {
    kWriteData = 10001,
    kUrl = 10002,
    kProxy = 10004,
    kReadData = 10009,
    kErrorBuffer = 10010,
    kWriteFunction = 20011,
    kReadFunction = 20012,
    kUserAgent = 10018,
    kLowSpeedLimit = 19,
    kLowSpeedTime = 20,
    kHttpHeader = 10023,
    kHeaderData = 10029,
    kCookieFile = 10031,
    kCustomRequest = 10036,
    kNoProgress = 43,
    kNoBody = 44,
    kPost = 47,
    kFollowLocation = 52,
    kXferInfoData = 10057,
    kSslVerifyPeer = 64,
    kMaxRedirs = 68,
    kHeaderFunction = 20079,
    kHttpGet = 80,
    kSslVerifyHost = 81,
    kNoSignal = 99,
    kAcceptEncoding = 10102,
    kPostFieldSizeLarge = 30120,
    kTimeoutMs = 155,
    kConnectTimeoutMs = 156,
    kSeekFunction = 20167,
    kSeekData = 10168,
    kProtocols = 181,
    kRedirProtocols = 182,
    kNoProxy = 10177,
    kXferInfoFunction = 20219,
    kInfoEffectiveUrl = 0x100000 + 1,
    kInfoResponseCode = 0x200000 + 2,
};
constexpr long kHttpAndHttps = 1L | 2L;   // CURLPROTO_HTTP | CURLPROTO_HTTPS
constexpr std::size_t kErrorSize = 256;   // CURL_ERROR_SIZE

// La bibliothèque, chargée une fois, et jamais rendue : ses poignées vivent autant que le programme.
struct Library {
    void* (*easyInit)() = nullptr;
    int (*easySetopt)(void*, int, ...) = nullptr;
    int (*easyPerform)(void*) = nullptr;
    void (*easyCleanup)(void*) = nullptr;
    void (*easyReset)(void*) = nullptr;
    int (*easyGetinfo)(void*, int, ...) = nullptr;
    void* (*slistAppend)(void*, const char*) = nullptr;
    void (*slistFreeAll)(void*) = nullptr;
    const char* (*easyStrerror)(int) = nullptr;
    char* (*version)() = nullptr;
    int (*globalInit)(long) = nullptr;
    std::string name;      // « libcurl/8.5.0 OpenSSL/3.0.13 »
    std::string missing;   // pourquoi l'on ne peut pas s'en servir ; vide si tout va bien
};

template <class F>
void symbol(void* library, const char* name, F& f, std::string& missing)
{
    void* const p = ::dlsym(library, name);
    static_assert(sizeof f == sizeof p, "pointeur de fonction et pointeur d'objet de tailles différentes");
    std::memcpy(&f, &p, sizeof f);
    if (!p && missing.empty()) missing = std::string("la bibliothèque libcurl de cette machine n'a pas la fonction ") + name;
}

const Library& library()
{
    static const Library* const loaded = [] {
        Library* const l = new Library();
        void* handle = nullptr;
        for (const char* file : {"libcurl.so.4", "libcurl-gnutls.so.4", "libcurl-nss.so.4", "libcurl.4.dylib", "libcurl.so", "libcurl.dylib"}) {
            handle = ::dlopen(file, RTLD_NOW | RTLD_LOCAL);
            if (handle) break;
        }
        if (!handle) {
            l->missing = "la bibliothèque libcurl est introuvable sur cette machine (libcurl.so.4) : installez le paquet « libcurl4 » (Debian, Ubuntu) ou « libcurl » (Fedora, Arch)";
            return l;
        }
        symbol(handle, "curl_easy_init", l->easyInit, l->missing);
        symbol(handle, "curl_easy_setopt", l->easySetopt, l->missing);
        symbol(handle, "curl_easy_perform", l->easyPerform, l->missing);
        symbol(handle, "curl_easy_cleanup", l->easyCleanup, l->missing);
        symbol(handle, "curl_easy_reset", l->easyReset, l->missing);
        symbol(handle, "curl_easy_getinfo", l->easyGetinfo, l->missing);
        symbol(handle, "curl_slist_append", l->slistAppend, l->missing);
        symbol(handle, "curl_slist_free_all", l->slistFreeAll, l->missing);
        symbol(handle, "curl_easy_strerror", l->easyStrerror, l->missing);
        symbol(handle, "curl_version", l->version, l->missing);
        symbol(handle, "curl_global_init", l->globalInit, l->missing);
        if (l->missing.empty() && l->globalInit(3L) != 0) l->missing = "la bibliothèque libcurl de cette machine ne démarre pas";
        if (l->missing.empty()) {
            // « libcurl/8.5.0 OpenSSL/3.0.13 zlib/1.3 … » : les deux premiers mots disent l'essentiel.
            const std::string all = l->version();
            const std::size_t first = all.find(' ');
            const std::size_t second = first == std::string::npos ? first : all.find(' ', first + 1);
            l->name = all.substr(0, second);
        }
        return l;
    }();
    return *loaded;
}

// L'échange en cours, vu des fonctions que libcurl appelle.
struct Exchange {
    const Library& library;
    void* handle;
    const Request& request;
    Handler& handler;
    Response response;
    bool headed = false;             // handler.head a été appelé
    bool aborted = false;            // handler a rendu faux
    bool unreadable = false;         // le corps de la requête n'a pas pu être relu
    bool shortBody = false;          // il s'est fini avant la taille annoncée
    std::uint64_t sent = 0;          // ce qui en a été lu depuis son début
    std::exception_ptr thrown;       // ce que handler, ou le corps, a levé : repris après curl_easy_perform

    // La réponse finale est là : son statut vient de libcurl, ses en-têtes de ce que l'on a recueilli.
    bool head()
    {
        if (headed) return true;
        headed = true;
        long code = 0;
        library.easyGetinfo(handle, kInfoResponseCode, &code);
        if (code > 0) response.status = static_cast<int>(code);
        const bool on = handler.head(response);
        aborted = aborted || !on;
        return on;
    }
};

extern "C" {

std::size_t flWebWrite(char* data, std::size_t size, std::size_t count, void* user)
{
    Exchange& x = *static_cast<Exchange*>(user);
    const std::size_t n = size * count;
    try {
        if (!x.head()) return n ? 0 : 1;
        if (n > 0 && !x.handler.body(data, n)) {
            x.aborted = true;
            return 0;
        }
    } catch (...) {
        x.thrown = std::current_exception();
        return n ? 0 : 1;
    }
    return n;
}

std::size_t flWebHeader(char* data, std::size_t size, std::size_t count, void* user)
{
    Exchange& x = *static_cast<Exchange*>(user);
    const std::size_t n = size * count;
    try {
        addHeaderLine(x.response, std::string(data, n));
    } catch (...) {
        x.thrown = std::current_exception();
        return n ? 0 : 1;
    }
    return n;
}

std::size_t flWebRead(char* data, std::size_t size, std::size_t count, void* user)
{
    Exchange& x = *static_cast<Exchange*>(user);
    try {
        const std::size_t n = x.request.body->read(data, size * count);
        x.sent += n;
        if (n > 0 || x.sent >= x.request.body->size()) return n;
        x.shortBody = true;   // fini avant la taille annoncée : le serveur attendrait la suite pour toujours
    } catch (...) {
        x.thrown = std::current_exception();
    }
    return 0x10000000;   // CURL_READFUNC_ABORT
}

int flWebSeek(void* user, long long offset, int origin)
{
    Exchange& x = *static_cast<Exchange*>(user);
    try {
        if (offset == 0 && origin == 0 && x.request.body->rewind()) {
            x.sent = 0;
            return 0;   // CURL_SEEKFUNC_OK
        }
    } catch (...) {
        x.thrown = std::current_exception();
    }
    x.unreadable = true;
    return 1;   // CURL_SEEKFUNC_FAIL
}

int flWebProgress(void* user, long long, long long, long long, long long)
{
    Exchange& x = *static_cast<Exchange*>(user);
    try {
        if (x.handler.proceed()) return 0;
        x.aborted = true;
    } catch (...) {
        x.thrown = std::current_exception();
    }
    return 1;
}

}  // extern "C"

// L'échec de curl_easy_perform, d'après son code (CURLcode) et ce qu'en dit libcurl.
Failure failure(int code, const std::string& detail, const Request& request)
{
    using Kind = Failure::Kind;
    const std::string said = " (libcurl " + std::to_string(code) + (detail.empty() ? std::string() : " : " + detail) + ")";
    const std::string host = where(request);
    switch (code) {
        case 1:   // l'adresse est déjà reconnue http ou https : c'est la réponse, ou la redirection, qui ne l'est pas
            return Failure(Kind::Protocol, host + " a répondu autre chose que du HTTP, ou redirige vers une adresse qui n'est ni http:// ni https://" + said);
        case 3: return Failure(Kind::Address, "adresse incorrecte : « " + request.url + " »" + said);
        case 5: return Failure(Kind::Resolve, "proxy introuvable" + said);
        case 6: return Failure(Kind::Resolve, "hôte introuvable : « " + host + " » n'est ni une adresse IP, ni un nom que le réseau connaît" + said);
        case 7: return Failure(Kind::Connect, "connexion impossible à " + host + " : rien n'y écoute, ou un pare-feu la refuse" + said);
        case 28: return Failure(Kind::Timeout, lateness(request) + said);
        case 35: return Failure(Kind::Secure, "la connexion sécurisée avec " + host + " ne s'établit pas (le serveur parle-t-il bien HTTPS sur ce port ?)" + said);
        case 51:
        case 60:
            return Failure(Kind::Certificate, "le certificat de " + host + " n'est pas reconnu : une autorité que cette machine ne connaît pas (un certificat auto-signé ?), un autre nom que celui de l'adresse, ou une date dépassée" + said);
        case 58:
        case 77: return Failure(Kind::Secure, "les certificats de cette machine ne se lisent pas" + said);
        case 47: return Failure(Kind::Redirects, "redirection impossible : plus de " + std::to_string(request.maxRedirects) + " à la suite" + said);
        case 52: return Failure(Kind::Protocol, host + " a fermé la connexion sans répondre" + said);
        case 18:
        case 55:
        case 56: return Failure(Kind::Protocol, "la connexion à " + host + " a été coupée pendant l'échange" + said);
        case 8:
        case 43: break;
        case 26:
        case 65: return Failure(Kind::Body, "le corps de la requête ne se laisse pas relire, et " + host + " le redemande" + said);
        case 23:
        case 42: return Failure(Kind::Aborted, "requête abandonnée" + said);
        default: break;
    }
    return Failure(Kind::Other, "la requête à " + host + " a échoué" + said);
}

class CurlClient : public Client {
public:
    explicit CurlClient(const ClientSettings& settings) : settings_(settings)
    {
        const Library& l = library();
        if (!l.missing.empty()) throw Failure(Failure::Kind::Unavailable, l.missing);
    }

    ~CurlClient() override
    {
        for (void* const h : idle_) library().easyCleanup(h);
    }

    std::string engine() const override { return library().name; }

    Response perform(const Request& request, Handler& handler) override
    {
        using Kind = Failure::Kind;
        const Library& l = library();
        Address address;
        if (!splitAddress(request.url, address)) throw Failure(Kind::Address, "adresse incorrecte : « " + request.url + " »");
        // Avec les cookies, une requête à la fois : ils vivent dans la poignée, qui ne sert qu'à un fil.
        std::unique_lock<std::mutex> turn(turn_, std::defer_lock);
        if (settings_.cookies) turn.lock();
        const Lease lease(*this);
        void* const h = lease.handle;
        l.easyReset(h);   // garde les connexions ouvertes et les cookies, oublie les options

        Exchange x{l, h, request, handler, Response(), false, false, false, false, 0, nullptr};
        char detail[kErrorSize] = "";
        const auto set = [&](int option, long value) { l.easySetopt(h, option, value); };
        const auto point = [&](int option, const void* value) { l.easySetopt(h, option, value); };
        point(kUrl, request.url.c_str());
        point(kErrorBuffer, detail);
        set(kNoSignal, 1L);   // pas de signaux : le programme a peut-être plusieurs fils d'exécution
        set(kProtocols, kHttpAndHttps);
        set(kRedirProtocols, kHttpAndHttps);
        set(kFollowLocation, request.follow ? 1L : 0L);
        set(kMaxRedirs, static_cast<long>(request.maxRedirects));
        set(kConnectTimeoutMs, static_cast<long>(request.connectMs > 0 ? request.connectMs : 15000));
        if (request.totalMs >= 0) {
            set(kTimeoutMs, static_cast<long>(request.totalMs > 0 ? request.totalMs : 1));
        } else {
            set(kLowSpeedLimit, 1L);   // moins d'un octet par seconde, pendant ce temps : le serveur est muet
            set(kLowSpeedTime, static_cast<long>(request.silenceMs >= 1000 ? request.silenceMs / 1000 : 1));
        }
        set(kSslVerifyPeer, request.verify ? 1L : 0L);
        set(kSslVerifyHost, request.verify ? 2L : 0L);
        point(kAcceptEncoding, "");   // les réponses compressées sont décompressées par libcurl
        if (!settings_.agent.empty()) point(kUserAgent, settings_.agent.c_str());
        if (settings_.direct)
            point(kProxy, "");   // une chaîne vide : aucun proxy, quoi que dise l'environnement
        else if (!settings_.proxy.empty())
            point(kProxy, settings_.proxy.c_str());
        point(kNoProxy, "localhost,127.0.0.1,::1");   // la machine même : jamais par un proxy
        if (settings_.cookies) point(kCookieFile, "");   // les cookies, en mémoire, d'une requête à l'autre

        // La méthode et le corps. Avec un corps, libcurl envoie un POST de la taille annoncée, qu'il lit à
        // mesure ; une autre méthode s'y écrit par son nom. Un POST garde son nom à lui : libcurl sait alors
        // le changer en GET après une redirection 301, 302 ou 303, comme le fait un navigateur.
        if (request.body) {
            set(kPost, 1L);
            l.easySetopt(h, kPostFieldSizeLarge, static_cast<long long>(request.body->size()));
            l.easySetopt(h, kReadFunction, &flWebRead);
            point(kReadData, &x);
            l.easySetopt(h, kSeekFunction, &flWebSeek);
            point(kSeekData, &x);
            if (request.method != "POST") point(kCustomRequest, request.method.c_str());
        } else if (request.method == "HEAD") {
            set(kNoBody, 1L);
        } else {
            set(kHttpGet, 1L);
            if (request.method != "GET") point(kCustomRequest, request.method.c_str());
        }

        // Les en-têtes. « Expect: » sans valeur retire celui que libcurl ajoute devant un corps volumineux,
        // et qui fait attendre une seconde les serveurs qui n'y répondent pas.
        Headers headers(l);
        for (const auto& header : request.headers) headers.add(header.first + ": " + header.second);
        if (request.body) headers.add("Expect:");
        if (headers.list) point(kHttpHeader, headers.list);

        l.easySetopt(h, kWriteFunction, &flWebWrite);
        point(kWriteData, &x);
        l.easySetopt(h, kHeaderFunction, &flWebHeader);
        point(kHeaderData, &x);
        l.easySetopt(h, kXferInfoFunction, &flWebProgress);
        point(kXferInfoData, &x);
        set(kNoProgress, 0L);

        if (!handler.proceed()) throw Failure(Kind::Aborted, "requête abandonnée");
        const int code = l.easyPerform(h);
        if (x.thrown) std::rethrow_exception(x.thrown);
        if (x.aborted) throw Failure(Kind::Aborted, "requête abandonnée");
        if (x.shortBody) throw Failure(Kind::Body, "le corps de la requête est plus court qu'annoncé");
        if (code != 0) {
            if (x.unreadable) throw failure(65, detail, request);
            throw failure(code, detail[0] ? std::string(detail) : std::string(l.easyStrerror(code)), request);
        }
        // Une réponse sans corps : handler n'a pas encore vu son statut.
        if (!x.head()) throw Failure(Kind::Aborted, "requête abandonnée");
        char* last = nullptr;
        l.easyGetinfo(h, kInfoEffectiveUrl, &last);
        x.response.url = last && *last ? std::string(last) : request.url;
        return x.response;
    }

private:
    // La liste des en-têtes d'une requête, rendue à libcurl à la sortie du bloc.
    struct Headers {
        explicit Headers(const Library& l) : library(l) {}
        ~Headers()
        {
            if (list) library.slistFreeAll(list);
        }
        void add(const std::string& line)
        {
            void* const longer = library.slistAppend(list, line.c_str());
            if (!longer) throw Failure(Failure::Kind::Other, "plus de mémoire pour les en-têtes de la requête");
            list = longer;
        }
        const Library& library;
        void* list = nullptr;
    };

    // Une poignée de libcurl, prise parmi celles au repos, et rendue à la sortie du bloc : ses connexions
    // restées ouvertes servent à la requête suivante.
    struct Lease {
        explicit Lease(CurlClient& c) : client(c)
        {
            {
                const std::lock_guard<std::mutex> lock(client.mutex_);
                if (!client.idle_.empty()) {
                    handle = client.idle_.back();
                    client.idle_.pop_back();
                }
            }
            if (!handle) handle = library().easyInit();
            if (!handle) throw Failure(Failure::Kind::Other, "libcurl n'a pas pu préparer la requête");
        }
        ~Lease()
        {
            {
                const std::lock_guard<std::mutex> lock(client.mutex_);
                if (client.idle_.size() < 8) {
                    client.idle_.push_back(handle);
                    return;
                }
            }
            library().easyCleanup(handle);
        }
        CurlClient& client;
        void* handle = nullptr;
    };

    ClientSettings settings_;
    std::mutex turn_;            // les requêtes d'un client à cookies passent une à une
    std::mutex mutex_;           // protège les poignées au repos
    std::vector<void*> idle_;
};

std::unique_ptr<Client> openClientNow(const ClientSettings& settings) { return std::make_unique<CurlClient>(settings); }

#endif

}  // namespace

std::unique_ptr<Client> openClient(const ClientSettings& settings) { return openClientNow(settings); }

}  // namespace fl::web
