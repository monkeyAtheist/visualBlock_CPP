// banc_web_windows.cpp — la branche Windows de web_transport.cpp (WinHTTP), exécutée sous Linux contre un
// faux WinHTTP : des doublures de ses fonctions, qui en reproduisent le comportement documenté et font les
// requêtes pour de bon, en HTTP, au serveur d'essai (tests/serveur_web.py).
//
// Le faux WinHTTP surveille aussi la discipline de qui l'appelle : une poignée fermée deux fois ou jamais,
// une réponse lue avant d'être reçue, un corps plus long qu'annoncé, une option réglée trop tard, une
// taille de tampon fausse. Autant de fautes qu'il compte, et que le banc veut à zéro.
//
// Ce qu'il ne sait pas faire : le chiffrement. Une adresse https:// y est servie en clair, et c'est le nom
// de l'hôte qui dit ce que WinHTTP penserait de son certificat (auto-signe.test, mauvais-nom.test,
// expire.test ; tout autre hôte est en règle).
//
//   g++ -std=c++17 -pthread -I resources -I tests/winstub tests/banc_web_windows.cpp -o banc && ./banc http://127.0.0.1:PORT
#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include <arpa/inet.h>
#include <cerrno>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

// Les en-têtes standard et ceux du système d'abord, puis _WIN32 : la source prend sa branche Windows, que
// servent les en-têtes factices de tests/winstub, et que les doublures ci-dessous exécutent.
#define _WIN32 1
#include "web_transport.cpp"

// ====================================================================================================
// Le faux WinHTTP
// ====================================================================================================

namespace faux {

std::mutex g;                        // les poignées, le journal, les fautes
thread_local DWORD t_error = 0;
std::vector<std::string> g_faults;   // les fautes de discipline
std::vector<std::string> g_log;      // ce que le banc veut pouvoir vérifier
std::atomic<bool> g_old{false};      // un Windows d'avant la 8.1 : ni proxy automatique, ni décompression

void fault(const std::string& what)
{
    const std::lock_guard<std::mutex> lock(g);
    g_faults.push_back(what);
}

void log(const std::string& what)
{
    const std::lock_guard<std::mutex> lock(g);
    g_log.push_back(what);
}

std::string lower(std::string s)
{
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string narrow(const std::wstring& w)
{
    std::string s;
    for (const wchar_t c : w) {
        const auto cp = static_cast<unsigned long>(c);
        if (cp < 0x80) {
            s += static_cast<char>(cp);
        } else if (cp < 0x800) {
            s += static_cast<char>(0xC0 | (cp >> 6));
            s += static_cast<char>(0x80 | (cp & 0x3F));
        } else if (cp < 0x10000) {
            s += static_cast<char>(0xE0 | (cp >> 12));
            s += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
            s += static_cast<char>(0x80 | (cp & 0x3F));
        } else {
            s += static_cast<char>(0xF0 | (cp >> 18));
            s += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
            s += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
            s += static_cast<char>(0x80 | (cp & 0x3F));
        }
    }
    return s;
}

std::wstring widen(const std::string& s)
{
    std::wstring w;
    for (std::size_t i = 0; i < s.size();) {
        const auto c = static_cast<unsigned char>(s[i]);
        unsigned long cp = c;
        int more = 0;
        if (c >= 0xF0) cp = c & 0x07, more = 3;
        else if (c >= 0xE0) cp = c & 0x0F, more = 2;
        else if (c >= 0xC0) cp = c & 0x1F, more = 1;
        ++i;
        for (; more > 0 && i < s.size(); --more, ++i) cp = (cp << 6) | (static_cast<unsigned char>(s[i]) & 0x3F);
        w += static_cast<wchar_t>(cp);
    }
    return w;
}

struct H;

struct Session {
    std::string agent, proxy, bypass;
    DWORD access = 0;
    std::mutex mutex;                             // les cookies : plusieurs fils se servent d'une session
    std::map<std::string, std::string> cookies;
};

struct Exchange {
    H* connection = nullptr;
    std::string verb, object, host;   // ce qui sera demandé, et à qui (une redirection les change)
    int port = 0;
    bool secure = false;
    std::vector<std::pair<std::string, std::string>> headers;
    int connectMs = 60000;
    DWORD sendMs = 30000, receiveMs = 30000, responseMs = 90000;
    DWORD disabled = 0, security = 0, maxRedirects = 10;
    bool direct = false;         // sans proxy, pour cette requête
    WINHTTP_STATUS_CALLBACK callback = nullptr;
    DWORD callbackFlags = 0;
    DWORD_PTR context = 0;
    enum State { Fresh, Sending, Responded, Resend, Failed } state = Fresh;
    int fd = -1;
    std::string optional;        // le corps donné avec la requête, que WinHTTP sait renvoyer de lui-même
    std::uint64_t total = 0;     // la taille annoncée du corps
    std::uint64_t written = 0;   // ce qui en a été écrit
    int redirects = 0;
    // La réponse.
    int status = 0;
    std::string head;            // sa ligne de statut et ses en-têtes, comme WinHTTP les rend (CRLF)
    std::string raw;             // reçu du réseau, pas encore décodé
    std::string ready;           // le corps décodé, pas encore lu
    enum Framing { None, Length, Chunked, UntilClose } framing = None;
    std::uint64_t left = 0;      // Length : ce qu'il reste du corps ; Chunked : du morceau en cours
    bool inChunk = false;
    bool done = false;           // le corps est entièrement décodé
    bool eof = false;            // le serveur a fermé
};

struct H {
    enum Kind { SessionK, ConnectK, RequestK } kind = SessionK;
    H* parent = nullptr;
    int children = 0;
    Session session;
    std::string host;   // ConnectK
    int port = 0;
    Exchange x;         // RequestK
};

std::set<H*> g_handles;

H* make(H::Kind kind, H* parent)
{
    H* h = new H;
    h->kind = kind;
    h->parent = parent;
    const std::lock_guard<std::mutex> lock(g);
    if (parent) ++parent->children;
    g_handles.insert(h);
    return h;
}

// La poignée, si elle est en vie et de la bonne sorte ; sinon une faute, et nul.
H* of(HINTERNET handle, H::Kind kind, const char* what)
{
    H* const h = static_cast<H*>(handle);
    bool known = false;
    {
        const std::lock_guard<std::mutex> lock(g);
        known = g_handles.count(h) != 0;
    }
    if (!known) {
        fault(std::string(what) + " : poignée inconnue ou déjà fermée");
        t_error = 6;   // ERROR_INVALID_HANDLE
        return nullptr;
    }
    if (h->kind != kind) {
        fault(std::string(what) + " : poignée d'une autre sorte");
        t_error = ERROR_WINHTTP_INCORRECT_HANDLE_TYPE;
        return nullptr;
    }
    return h;
}

Session& sessionOf(Exchange& x) { return x.connection->parent->session; }

int openHandles()
{
    const std::lock_guard<std::mutex> lock(g);
    return static_cast<int>(g_handles.size());
}

std::vector<std::string> faults()
{
    const std::lock_guard<std::mutex> lock(g);
    return g_faults;
}

std::string logged()
{
    const std::lock_guard<std::mutex> lock(g);
    std::string all;
    for (const std::string& s : g_log) all += s + "\n";
    g_log.clear();
    return all;
}

// --- Le réseau, pour de bon ---------------------------------------------------------------------------

int waitFd(int fd, short events, long long ms)
{
    pollfd p{};
    p.fd = fd;
    p.events = events;
    for (;;) {
        const int n = ::poll(&p, 1, ms > 2000000000LL ? -1 : static_cast<int>(ms));
        if (n >= 0 || errno != EINTR) return n;
    }
}

// Se connecte à l'interface locale ; -1 et l'erreur de WinHTTP sinon.
int connectTo(int port, int ms)
{
    const int fd = ::socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    ::fcntl(fd, F_SETFL, ::fcntl(fd, F_GETFL) | O_NONBLOCK);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(static_cast<unsigned short>(port));
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (::connect(fd, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0) {
        bool ok = false;
        if (errno == EINPROGRESS) {
            if (waitFd(fd, POLLOUT, ms <= 0 ? 2000000001LL : ms) <= 0) {
                ::close(fd);
                t_error = ERROR_WINHTTP_TIMEOUT;
                return -1;
            }
            int status = 0;
            socklen_t size = sizeof status;
            ok = ::getsockopt(fd, SOL_SOCKET, SO_ERROR, &status, &size) == 0 && status == 0;
        }
        if (!ok) {
            ::close(fd);
            t_error = ERROR_WINHTTP_CANNOT_CONNECT;
            return -1;
        }
    }
    return fd;
}

bool sendAll(int fd, const char* data, std::size_t size, DWORD ms)
{
    std::size_t done = 0;
    while (done < size) {
        const ssize_t n = ::send(fd, data + done, size - done, MSG_NOSIGNAL);
        if (n > 0) {
            done += static_cast<std::size_t>(n);
        } else if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
            if (waitFd(fd, POLLOUT, ms == 0 ? 2000000001LL : static_cast<long long>(ms)) <= 0) {
                t_error = ERROR_WINHTTP_TIMEOUT;
                return false;
            }
        } else if (!(n < 0 && errno == EINTR)) {
            t_error = ERROR_WINHTTP_CONNECTION_ERROR;
            return false;
        }
    }
    return true;
}

// Lit ce qui vient dans x.raw, en l'attendant au plus ms. Faux si le délai passe ; x.eof si le serveur a fermé.
bool pull(Exchange& x, DWORD ms)
{
    char buffer[16384];
    for (;;) {
        const ssize_t n = ::recv(x.fd, buffer, sizeof buffer, 0);
        if (n > 0) {
            x.raw.append(buffer, static_cast<std::size_t>(n));
            return true;
        }
        if (n == 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR)) {
            x.eof = true;
            return true;
        }
        if (n < 0 && errno == EINTR) continue;
        if (waitFd(x.fd, POLLIN, ms == 0 ? 2000000001LL : static_cast<long long>(ms)) <= 0) return false;
    }
}

void hangUp(Exchange& x)
{
    if (x.fd >= 0) ::close(x.fd);
    x.fd = -1;
}

// --- L'échange ---------------------------------------------------------------------------------------

bool hasHeader(const Exchange& x, const char* name)
{
    for (const auto& h : x.headers)
        if (lower(h.first) == name) return true;
    return false;
}

void dropHeader(Exchange& x, const char* name)
{
    x.headers.erase(std::remove_if(x.headers.begin(), x.headers.end(), [&](const std::pair<std::string, std::string>& h) { return lower(h.first) == name; }),
                    x.headers.end());
}

// Ce que WinHTTP penserait du certificat de cet hôte.
DWORD verdict(const std::string& host)
{
    if (host == "auto-signe.test") return WINHTTP_CALLBACK_STATUS_FLAG_INVALID_CA;
    if (host == "mauvais-nom.test") return WINHTTP_CALLBACK_STATUS_FLAG_CERT_CN_INVALID;
    if (host == "expire.test") return WINHTTP_CALLBACK_STATUS_FLAG_CERT_DATE_INVALID;
    if (host == "tout-faux.test") return WINHTTP_CALLBACK_STATUS_FLAG_CERT_DATE_INVALID | WINHTTP_CALLBACK_STATUS_FLAG_CERT_CN_INVALID;
    return 0;
}

// Se connecte et envoie la tête de la requête (et le corps donné avec elle).
bool dispatch(H* h)
{
    Exchange& x = h->x;
    hangUp(x);
    x.raw.clear();
    x.ready.clear();
    x.head.clear();
    x.done = x.eof = x.inChunk = false;
    x.written = 0;
    const bool local = x.host == "127.0.0.1" || x.host == "localhost" || (x.host.size() > 5 && x.host.compare(x.host.size() - 5, 5, ".test") == 0);
    if (!local) {
        t_error = ERROR_WINHTTP_NAME_NOT_RESOLVED;
        return false;
    }
    x.fd = connectTo(x.port, x.connectMs);
    if (x.fd < 0) return false;
    if (x.secure) {
        DWORD flags = verdict(x.host);
        if (x.security & SECURITY_FLAG_IGNORE_UNKNOWN_CA) flags &= ~static_cast<DWORD>(WINHTTP_CALLBACK_STATUS_FLAG_INVALID_CA);
        if (x.security & SECURITY_FLAG_IGNORE_CERT_CN_INVALID) flags &= ~static_cast<DWORD>(WINHTTP_CALLBACK_STATUS_FLAG_CERT_CN_INVALID);
        if (x.security & SECURITY_FLAG_IGNORE_CERT_DATE_INVALID) flags &= ~static_cast<DWORD>(WINHTTP_CALLBACK_STATUS_FLAG_CERT_DATE_INVALID);
        if (flags) {
            if (x.callback && (x.callbackFlags & WINHTTP_CALLBACK_FLAG_SECURE_FAILURE)) x.callback(h, x.context, WINHTTP_CALLBACK_STATUS_SECURE_FAILURE, &flags, sizeof flags);
            hangUp(x);
            t_error = ERROR_WINHTTP_SECURE_FAILURE;
            return false;
        }
    }
    std::string head = x.verb + " " + x.object + " HTTP/1.1\r\nHost: " + x.host + ":" + std::to_string(x.port) + "\r\nConnection: close\r\n";
    Session& session = sessionOf(x);
    if (!hasHeader(x, "user-agent") && !session.agent.empty()) head += "User-Agent: " + session.agent + "\r\n";
    for (const auto& header : x.headers) head += header.first + ": " + header.second + "\r\n";
    if (x.total > 0 || x.verb == "POST" || x.verb == "PUT" || x.verb == "PATCH") head += "Content-Length: " + std::to_string(x.total) + "\r\n";
    if (!(x.disabled & WINHTTP_DISABLE_COOKIES)) {
        const std::lock_guard<std::mutex> lock(session.mutex);
        std::string cookies;
        for (const auto& c : session.cookies) cookies += (cookies.empty() ? "" : "; ") + c.first + "=" + c.second;
        if (!cookies.empty()) head += "Cookie: " + cookies + "\r\n";
    }
    head += "\r\n" + x.optional;
    x.written = x.optional.size();
    return sendAll(x.fd, head.data(), head.size(), x.sendMs);
}

// Décode ce qui peut l'être de x.raw vers x.ready.
void decode(Exchange& x)
{
    for (;;) {
        if (x.done) return;
        if (x.framing == Exchange::None) {
            x.done = true;
        } else if (x.framing == Exchange::UntilClose) {
            x.ready += x.raw;
            x.raw.clear();
            x.done = x.eof;
            return;
        } else if (x.framing == Exchange::Length || x.inChunk) {
            const std::size_t k = static_cast<std::size_t>(std::min<std::uint64_t>(x.left, x.raw.size()));
            x.ready.append(x.raw, 0, k);
            x.raw.erase(0, k);
            x.left -= k;
            if (x.left > 0) return;
            if (x.framing == Exchange::Length) {
                x.done = true;
                return;
            }
            if (x.raw.size() < 2) return;   // la fin de ligne qui suit le morceau
            x.raw.erase(0, 2);
            x.inChunk = false;
        } else {
            const std::size_t end = x.raw.find("\r\n");
            if (end == std::string::npos) return;
            const std::uint64_t size = std::strtoull(x.raw.substr(0, end).c_str(), nullptr, 16);
            if (size == 0) {
                if (x.raw.find("\r\n\r\n", end) == std::string::npos && !x.eof) return;   // les en-têtes de fin
                x.raw.clear();
                x.done = true;
                return;
            }
            x.raw.erase(0, end + 2);
            x.left = size;
            x.inChunk = true;
        }
    }
}

std::string headerOf(const std::string& head, const char* name)
{
    const std::string low = lower(head), mark = std::string("\r\n") + name + ":";
    const std::size_t at = low.find(mark);
    if (at == std::string::npos) return std::string();
    std::size_t a = at + mark.size();
    const std::size_t end = head.find("\r\n", a);
    while (a < end && head[a] == ' ') ++a;
    return head.substr(a, end - a);
}

// Reçoit la tête de la réponse. Rend 0, ou l'erreur de WinHTTP.
DWORD receiveHead(Exchange& x)
{
    for (;;) {
        const std::size_t end = x.raw.find("\r\n\r\n");
        if (end != std::string::npos) {
            if (x.raw.compare(0, 5, "HTTP/") != 0) return ERROR_WINHTTP_INVALID_SERVER_RESPONSE;
            x.head = x.raw.substr(0, end + 2);   // chaque ligne finit par CRLF
            x.raw.erase(0, end + 4);
            x.status = std::atoi(x.head.c_str() + x.head.find(' ') + 1);
            if (x.status >= 100 && x.status < 200) continue;   // « 100 Continue » : la vraie réponse suit
            return 0;
        }
        if (x.eof) return x.raw.empty() ? ERROR_WINHTTP_CONNECTION_ERROR : ERROR_WINHTTP_INVALID_SERVER_RESPONSE;
        if (x.raw.size() >= 5 && x.raw.compare(0, 5, "HTTP/") != 0) return ERROR_WINHTTP_INVALID_SERVER_RESPONSE;
        if (!pull(x, std::min(x.receiveMs, x.responseMs))) return ERROR_WINHTTP_TIMEOUT;
    }
}

}  // namespace faux

// ====================================================================================================
// Les fonctions de Windows que la branche Windows appelle
// ====================================================================================================

using faux::H;

DWORD GetLastError() { return faux::t_error; }

int MultiByteToWideChar(UINT, DWORD, LPCCH text, int size, LPWSTR out, int room)
{
    const std::wstring w = faux::widen(std::string(text, static_cast<std::size_t>(size)));
    if (out && room >= static_cast<int>(w.size())) std::copy(w.begin(), w.end(), out);
    return static_cast<int>(w.size());
}

int WideCharToMultiByte(UINT, DWORD, LPCWSTR text, int size, LPSTR out, int room, LPCCH, LPBOOL)
{
    const std::string s = faux::narrow(std::wstring(text, static_cast<std::size_t>(size)));
    if (out && room >= static_cast<int>(s.size())) std::copy(s.begin(), s.end(), out);
    return static_cast<int>(s.size());
}

HINTERNET WinHttpOpen(LPCWSTR agent, DWORD access, LPCWSTR proxy, LPCWSTR bypass, DWORD flags)
{
    if (flags != 0) faux::fault("WinHttpOpen : mode asynchrone, que ce transport n'emploie pas");
    faux::log("ouvre accès=" + std::to_string(access) + " proxy=" + (proxy ? faux::narrow(proxy) : "(aucun)") + " sauf=" + (bypass ? faux::narrow(bypass) : "(rien)"));
    if (access == WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY && faux::g_old.load()) {
        faux::t_error = ERROR_INVALID_PARAMETER;
        return nullptr;
    }
    if ((access == WINHTTP_ACCESS_TYPE_NAMED_PROXY) != (proxy != nullptr)) faux::fault("WinHttpOpen : un proxy nommé sans son nom, ou un nom sans le dire");
    H* const h = faux::make(H::SessionK, nullptr);
    h->session.agent = agent ? faux::narrow(agent) : std::string();
    h->session.access = access;
    h->session.proxy = proxy ? faux::narrow(proxy) : std::string();
    h->session.bypass = bypass ? faux::narrow(bypass) : std::string();
    return h;
}

HINTERNET WinHttpConnect(HINTERNET session, LPCWSTR host, INTERNET_PORT port, DWORD reserved)
{
    H* const s = faux::of(session, H::SessionK, "WinHttpConnect");
    if (!s) return nullptr;
    if (reserved != 0 || !host || !*host) faux::fault("WinHttpConnect : hôte vide, ou paramètre réservé non nul");
    H* const h = faux::make(H::ConnectK, s);
    h->host = faux::narrow(host);
    h->port = port;
    return h;
}

HINTERNET WinHttpOpenRequest(HINTERNET connection, LPCWSTR verb, LPCWSTR object, LPCWSTR version, LPCWSTR referrer, LPCWSTR* accept, DWORD flags)
{
    H* const c = faux::of(connection, H::ConnectK, "WinHttpOpenRequest");
    if (!c) return nullptr;
    if (version || referrer || accept) faux::fault("WinHttpOpenRequest : version, référent ou types acceptés inattendus");
    if (flags & ~static_cast<DWORD>(WINHTTP_FLAG_SECURE)) faux::fault("WinHttpOpenRequest : drapeau inattendu");
    H* const h = faux::make(H::RequestK, c);
    h->x.connection = c;
    h->x.verb = verb ? faux::narrow(verb) : "GET";
    h->x.object = object ? faux::narrow(object) : "/";
    h->x.host = c->host;
    h->x.port = c->port;
    h->x.secure = (flags & WINHTTP_FLAG_SECURE) != 0;
    if (h->x.object.empty() || h->x.object[0] != '/') faux::fault("WinHttpOpenRequest : l'objet ne commence pas par « / »");
    for (const char ch : h->x.object)
        if (static_cast<unsigned char>(ch) <= 0x20 || static_cast<unsigned char>(ch) >= 0x7F) faux::fault("WinHttpOpenRequest : l'objet n'est pas encodé");
    return h;
}

BOOL WinHttpCloseHandle(HINTERNET handle)
{
    H* const h = static_cast<H*>(handle);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        if (!faux::g_handles.count(h)) {
            faux::g_faults.push_back("WinHttpCloseHandle : poignée inconnue ou déjà fermée");
            faux::t_error = 6;
            return FALSE;
        }
        if (h->children > 0) faux::g_faults.push_back("WinHttpCloseHandle : poignée fermée avant celles qui en dépendent");
        if (h->parent) --h->parent->children;
        faux::g_handles.erase(h);
    }
    if (h->kind == H::RequestK) faux::hangUp(h->x);
    delete h;
    return TRUE;
}

BOOL WinHttpSetTimeouts(HINTERNET handle, int resolve, int connect, int send, int receive)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpSetTimeouts");
    if (!h) return FALSE;
    if (resolve < 0 || connect < 0 || send < 0 || receive < 0) faux::fault("WinHttpSetTimeouts : délai négatif");
    h->x.connectMs = connect;
    h->x.sendMs = static_cast<DWORD>(send);
    h->x.receiveMs = static_cast<DWORD>(receive);
    return TRUE;
}

BOOL WinHttpSetOption(HINTERNET handle, DWORD option, LPVOID buffer, DWORD length)
{
    H* const any = static_cast<H*>(handle);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        if (!faux::g_handles.count(any)) {
            faux::g_faults.push_back("WinHttpSetOption : poignée inconnue ou déjà fermée");
            faux::t_error = 6;
            return FALSE;
        }
    }
    if (option == WINHTTP_OPTION_PROXY) {
        // Le proxy d'une requête : la structure entière, avant l'envoi.
        if (any->kind != H::RequestK || !buffer || length != sizeof(WINHTTP_PROXY_INFO) || any->x.state != faux::Exchange::Fresh) {
            faux::fault("WinHttpSetOption : proxy réglé ailleurs que sur une requête neuve, ou par une structure de la mauvaise taille");
            faux::t_error = ERROR_INVALID_PARAMETER;
            return FALSE;
        }
        WINHTTP_PROXY_INFO info{};
        std::memcpy(&info, buffer, sizeof info);
        if (info.dwAccessType != WINHTTP_ACCESS_TYPE_NO_PROXY || info.lpszProxy || info.lpszProxyBypass) faux::fault("WinHttpSetOption : proxy d'une requête inattendu");
        any->x.direct = true;
        return TRUE;
    }
    if (!buffer || length != sizeof(DWORD)) {
        faux::fault("WinHttpSetOption : la valeur n'a pas la taille d'un DWORD");
        faux::t_error = ERROR_INVALID_PARAMETER;
        return FALSE;
    }
    DWORD value = 0;
    std::memcpy(&value, buffer, sizeof value);
    if (any->kind == H::SessionK) {
        if (option == WINHTTP_OPTION_DECOMPRESSION && !faux::g_old.load()) return TRUE;
        faux::t_error = ERROR_WINHTTP_INVALID_OPTION;
        return FALSE;
    }
    if (any->kind != H::RequestK) {
        faux::fault("WinHttpSetOption : option réglée sur une connexion");
        return FALSE;
    }
    faux::Exchange& x = any->x;
    switch (option) {
        case WINHTTP_OPTION_SEND_TIMEOUT: x.sendMs = value; return TRUE;
        case WINHTTP_OPTION_RECEIVE_TIMEOUT: x.receiveMs = value; return TRUE;
        case WINHTTP_OPTION_RECEIVE_RESPONSE_TIMEOUT: x.responseMs = value; return TRUE;
        default: break;
    }
    if (x.state != faux::Exchange::Fresh) faux::fault("WinHttpSetOption : option réglée après l'envoi de la requête");
    switch (option) {
        case WINHTTP_OPTION_DISABLE_FEATURE: x.disabled |= value; return TRUE;
        case WINHTTP_OPTION_SECURITY_FLAGS:
            if (!x.secure) faux::fault("WinHttpSetOption : drapeaux de sécurité sur une requête qui n'est pas sécurisée");
            x.security = value;
            return TRUE;
        case WINHTTP_OPTION_MAX_HTTP_AUTOMATIC_REDIRECTS: x.maxRedirects = value; return TRUE;
        default: break;
    }
    faux::t_error = ERROR_WINHTTP_INVALID_OPTION;
    return FALSE;
}

WINHTTP_STATUS_CALLBACK WinHttpSetStatusCallback(HINTERNET handle, WINHTTP_STATUS_CALLBACK callback, DWORD flags, DWORD_PTR reserved)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpSetStatusCallback");
    if (!h) return nullptr;
    if (reserved != 0) faux::fault("WinHttpSetStatusCallback : paramètre réservé non nul");
    const WINHTTP_STATUS_CALLBACK before = h->x.callback;
    h->x.callback = callback;
    h->x.callbackFlags = flags;
    return before;
}

BOOL WinHttpAddRequestHeaders(HINTERNET handle, LPCWSTR headers, DWORD length, DWORD modifiers)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpAddRequestHeaders");
    if (!h) return FALSE;
    faux::Exchange& x = h->x;
    if (x.state != faux::Exchange::Fresh) faux::fault("WinHttpAddRequestHeaders : en-tête ajouté après l'envoi");
    if (!(modifiers & WINHTTP_ADDREQ_FLAG_ADD)) faux::fault("WinHttpAddRequestHeaders : sans WINHTTP_ADDREQ_FLAG_ADD");
    const std::string all = faux::narrow(length == static_cast<DWORD>(-1) ? std::wstring(headers) : std::wstring(headers, length));
    for (std::size_t at = 0; at < all.size();) {
        const std::size_t end = all.find("\r\n", at);
        const std::string line = all.substr(at, end == std::string::npos ? std::string::npos : end - at);
        at = end == std::string::npos ? all.size() : end + 2;
        if (line.empty()) continue;
        const std::size_t colon = line.find(':');
        if (colon == std::string::npos || colon == 0 || line.find_first_of("\r\n") != std::string::npos) {
            faux::t_error = ERROR_INVALID_PARAMETER;
            return FALSE;
        }
        const std::string name = line.substr(0, colon);
        std::string value = line.substr(colon + 1);
        while (!value.empty() && value[0] == ' ') value.erase(0, 1);
        if (modifiers & WINHTTP_ADDREQ_FLAG_REPLACE) faux::dropHeader(x, faux::lower(name).c_str());
        if (!value.empty()) x.headers.emplace_back(name, value);
    }
    return TRUE;
}

BOOL WinHttpSendRequest(HINTERNET handle, LPCWSTR headers, DWORD headersLength, LPVOID optional, DWORD optionalLength, DWORD totalLength, DWORD_PTR context)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpSendRequest");
    if (!h) return FALSE;
    faux::Exchange& x = h->x;
    if (x.state != faux::Exchange::Fresh && x.state != faux::Exchange::Resend) faux::fault("WinHttpSendRequest : requête déjà envoyée, et que WinHTTP ne redemande pas");
    if (headers || headersLength) faux::fault("WinHttpSendRequest : en-têtes supplémentaires inattendus");
    if (optionalLength > totalLength || (optionalLength > 0 && !optional)) faux::fault("WinHttpSendRequest : corps donné plus long que la taille annoncée");
    x.context = context;
    x.total = totalLength;
    x.optional.assign(optional ? static_cast<const char*>(optional) : "", optionalLength);
    if (x.state == faux::Exchange::Resend && (x.verb == "GET" || x.verb == "HEAD")) {
        x.total = 0;   // la redirection a fait de la requête un GET : son corps ne part plus
        x.optional.clear();
    }
    // Une adresse de la machine même ne doit passer par aucun proxy : le transport l'a dit pour cette requête,
    // ou sa session n'en a pas.
    const bool machine = x.host == "127.0.0.1" || x.host == "localhost" || x.host == "[::1]";
    if (x.redirects == 0 && machine != x.direct && !(machine && faux::sessionOf(x).access == WINHTTP_ACCESS_TYPE_NO_PROXY))
        faux::fault(machine ? "requête à la machine même laissée au proxy du système" : "requête sans proxy vers un autre hôte que la machine même");
    x.state = faux::Exchange::Sending;
    if (!faux::dispatch(h)) {
        x.state = faux::Exchange::Failed;
        return FALSE;
    }
    return TRUE;
}

BOOL WinHttpWriteData(HINTERNET handle, LPCVOID buffer, DWORD count, LPDWORD written)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpWriteData");
    if (!h) return FALSE;
    faux::Exchange& x = h->x;
    if (x.state != faux::Exchange::Sending) {
        faux::fault("WinHttpWriteData : pas de requête en cours d'envoi");
        faux::t_error = ERROR_WINHTTP_INCORRECT_HANDLE_STATE;
        return FALSE;
    }
    if (!written) faux::fault("WinHttpWriteData : en mode synchrone, le nombre d'octets écrits doit pouvoir être rendu");
    if (x.written + count > x.total) faux::fault("WinHttpWriteData : plus d'octets que la taille annoncée");
    if (!faux::sendAll(x.fd, static_cast<const char*>(buffer), count, x.sendMs)) {
        x.state = faux::Exchange::Failed;
        return FALSE;
    }
    x.written += count;
    if (written) *written = count;
    return TRUE;
}

BOOL WinHttpReceiveResponse(HINTERNET handle, LPVOID reserved)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpReceiveResponse");
    if (!h) return FALSE;
    faux::Exchange& x = h->x;
    if (reserved) faux::fault("WinHttpReceiveResponse : paramètre réservé non nul");
    if (x.state != faux::Exchange::Sending) {
        faux::fault("WinHttpReceiveResponse : pas de requête envoyée");
        faux::t_error = ERROR_WINHTTP_INCORRECT_HANDLE_STATE;
        return FALSE;
    }
    if (x.written != x.total) faux::fault("WinHttpReceiveResponse : le corps n'a pas été écrit en entier");
    for (;;) {
        const DWORD e = faux::receiveHead(x);
        if (e != 0) {
            x.state = faux::Exchange::Failed;
            faux::t_error = e;
            return FALSE;
        }
        // Les cookies de la réponse, pour les requêtes suivantes de la session.
        if (!(x.disabled & WINHTTP_DISABLE_COOKIES)) {
            const std::string cookie = faux::headerOf(x.head, "set-cookie");
            const std::size_t eq = cookie.find('=');
            if (eq != std::string::npos) {
                faux::Session& session = faux::sessionOf(x);
                const std::lock_guard<std::mutex> lock(session.mutex);
                session.cookies[cookie.substr(0, eq)] = cookie.substr(eq + 1, cookie.find(';') == std::string::npos ? std::string::npos : cookie.find(';') - eq - 1);
            }
        }
        const std::string location = faux::headerOf(x.head, "location");
        const bool redirect = (x.status == 301 || x.status == 302 || x.status == 303 || x.status == 307 || x.status == 308) && !location.empty();
        if (!redirect || (x.disabled & WINHTTP_DISABLE_REDIRECTS)) break;
        if (static_cast<DWORD>(++x.redirects) > x.maxRedirects) {
            x.state = faux::Exchange::Failed;
            faux::t_error = ERROR_WINHTTP_REDIRECT_FAILED;
            return FALSE;
        }
        // La nouvelle adresse : entière, ou un chemin sur le même hôte.
        if (location.compare(0, 7, "http://") == 0 || location.compare(0, 8, "https://") == 0) {
            fl::web::Address a;
            if (!fl::web::splitAddress(location, a) || (x.secure && !a.secure)) {   // jamais d'une adresse sécurisée vers une qui ne l'est pas
                x.state = faux::Exchange::Failed;
                faux::t_error = ERROR_WINHTTP_REDIRECT_FAILED;
                return FALSE;
            }
            x.host = a.host;
            x.port = a.port;
            x.secure = a.secure;
            x.object = a.target;
        } else {
            x.object = location;
        }
        const bool streamed = x.total > x.optional.size();
        if (x.status == 307 || x.status == 308) {
            if (streamed) {   // le corps écrit à mesure est perdu : à qui appelle de le renvoyer
                x.state = faux::Exchange::Resend;
                faux::t_error = ERROR_WINHTTP_RESEND_REQUEST;
                return FALSE;
            }
        } else if (x.verb != "GET" && x.verb != "HEAD") {
            x.verb = "GET";
            x.total = 0;
            x.optional.clear();
            faux::dropHeader(x, "content-type");
        }
        if (!faux::dispatch(h)) {
            x.state = faux::Exchange::Failed;
            return FALSE;
        }
    }
    // Comment le corps est délimité.
    const std::string length = faux::headerOf(x.head, "content-length");
    if (x.verb == "HEAD" || x.status == 204 || x.status == 304) {
        x.framing = faux::Exchange::None;
    } else if (faux::lower(faux::headerOf(x.head, "transfer-encoding")).find("chunked") != std::string::npos) {
        x.framing = faux::Exchange::Chunked;
    } else if (!length.empty()) {
        x.framing = faux::Exchange::Length;
        x.left = std::strtoull(length.c_str(), nullptr, 10);
    } else {
        x.framing = faux::Exchange::UntilClose;
    }
    x.state = faux::Exchange::Responded;
    return TRUE;
}

// Rend une chaîne large par le protocole des tailles de Windows : sans tampon, ou trop petit, la taille
// qu'il faut (en octets, zéro final compris) et ERROR_INSUFFICIENT_BUFFER ; sinon la chaîne, et sa taille en
// octets, zéro final compris ou non.
static BOOL giveWide(const std::string& text, LPVOID buffer, LPDWORD length, bool countTerminator)
{
    const std::wstring w = faux::widen(text);
    const DWORD needed = static_cast<DWORD>((w.size() + 1) * sizeof(wchar_t));
    if (!length) {
        faux::fault("chaîne demandée sans dire la taille du tampon");
        return FALSE;
    }
    if (!buffer || *length < needed) {
        *length = needed;
        faux::t_error = ERROR_INSUFFICIENT_BUFFER;
        return FALSE;
    }
    std::memcpy(buffer, w.c_str(), needed);
    *length = countTerminator ? needed : static_cast<DWORD>(w.size() * sizeof(wchar_t));
    faux::t_error = 0;
    return TRUE;
}

BOOL WinHttpQueryHeaders(HINTERNET handle, DWORD level, LPCWSTR name, LPVOID buffer, LPDWORD length, LPDWORD index)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpQueryHeaders");
    if (!h) return FALSE;
    faux::Exchange& x = h->x;
    if (x.state != faux::Exchange::Responded) {
        faux::fault("WinHttpQueryHeaders : la réponse n'a pas été reçue");
        faux::t_error = ERROR_WINHTTP_INCORRECT_HANDLE_STATE;
        return FALSE;
    }
    if (name || index) faux::fault("WinHttpQueryHeaders : nom ou rang d'en-tête inattendu");
    if (level == (WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER)) {
        if (!buffer || !length || *length < sizeof(DWORD)) {
            if (length) *length = sizeof(DWORD);
            faux::t_error = ERROR_INSUFFICIENT_BUFFER;
            return FALSE;
        }
        const DWORD status = static_cast<DWORD>(x.status);
        std::memcpy(buffer, &status, sizeof status);
        *length = sizeof status;
        return TRUE;
    }
    if (level == WINHTTP_QUERY_RAW_HEADERS_CRLF) return giveWide(x.head + "\r\n", buffer, length, false);
    faux::fault("WinHttpQueryHeaders : information inattendue");
    return FALSE;
}

BOOL WinHttpQueryOption(HINTERNET handle, DWORD option, LPVOID buffer, LPDWORD length)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpQueryOption");
    if (!h) return FALSE;
    if (option != WINHTTP_OPTION_URL) {
        faux::fault("WinHttpQueryOption : option inattendue");
        return FALSE;
    }
    const faux::Exchange& x = h->x;
    return giveWide(std::string(x.secure ? "https" : "http") + "://" + x.host + ":" + std::to_string(x.port) + x.object, buffer, length, true);
}

BOOL WinHttpQueryDataAvailable(HINTERNET, LPDWORD)
{
    faux::fault("WinHttpQueryDataAvailable : ce transport lit sans demander");
    return FALSE;
}

BOOL WinHttpReadData(HINTERNET handle, LPVOID buffer, DWORD count, LPDWORD read)
{
    H* const h = faux::of(handle, H::RequestK, "WinHttpReadData");
    if (!h) return FALSE;
    faux::Exchange& x = h->x;
    if (x.state != faux::Exchange::Responded) {
        faux::fault("WinHttpReadData : la réponse n'a pas été reçue");
        faux::t_error = ERROR_WINHTTP_INCORRECT_HANDLE_STATE;
        return FALSE;
    }
    if (!read || !buffer || count == 0) faux::fault("WinHttpReadData : tampon vide, ou nombre d'octets lus impossible à rendre");
    for (;;) {
        faux::decode(x);
        if (!x.ready.empty() || x.done) break;
        if (x.eof) {   // fermé avant la fin annoncée
            x.state = faux::Exchange::Failed;
            faux::t_error = ERROR_WINHTTP_CONNECTION_ERROR;
            return FALSE;
        }
        if (!faux::pull(x, x.receiveMs)) {
            x.state = faux::Exchange::Failed;
            faux::t_error = ERROR_WINHTTP_TIMEOUT;
            return FALSE;
        }
    }
    const std::size_t k = std::min<std::size_t>(count, x.ready.size());
    std::memcpy(buffer, x.ready.data(), k);
    x.ready.erase(0, k);
    if (read) *read = static_cast<DWORD>(k);
    return TRUE;
}

// ====================================================================================================
// Le banc
// ====================================================================================================

#include "banc_web_scenes.h"

static void scene_echec()
{
    for (const std::string& f : faux::faults()) std::printf("  faute : %s\n", f.c_str());
}

using scenes::contient;
using scenes::fais;
using scenes::Issue;
using scenes::Recueil;
using scenes::vers;

// Ce qui est propre à WinHTTP : le choix du proxy, les certificats, les redirections qu'il refuse, la
// taille de ce qu'il sait envoyer, et les poignées qu'il faut lui rendre.
static void windows(const std::string& base)
{
    const std::string port = base.substr(base.rfind(':') + 1);
    (void)faux::logged();
    fl::web::ClientSettings reglages;
    reglages.agent = "Filaire-banc/0.36";
    {
        // Sans proxy donné : celui que le système a réglé, détection automatique comprise.
        const std::unique_ptr<fl::web::Client> client = fl::web::openClient(reglages);
        VERIFIE(client->engine() == "WinHTTP");
        VERIFIE(faux::logged() == "ouvre accès=4 proxy=(aucun) sauf=(rien)\n");
        Recueil r;
        VERIFIE(!fais(*client, vers(base + "/texte"), r).echec && r.corps == "bonjour, été comme hiver\n");
    }
    VERIFIE(faux::openHandles() == 0);
    {
        // Un Windows d'avant la 8.1 refuse le proxy automatique, et ne sait pas décompresser : le client
        // s'ouvre avec le proxy des réglages de WinHTTP, et sert de même.
        faux::g_old = true;
        const std::unique_ptr<fl::web::Client> client = fl::web::openClient(reglages);
        VERIFIE(faux::logged() == "ouvre accès=4 proxy=(aucun) sauf=(rien)\nouvre accès=0 proxy=(aucun) sauf=(rien)\n");
        Recueil r;
        VERIFIE(!fais(*client, vers(base + "/json"), r).echec && r.tete.status == 200);
        faux::g_old = false;
    }
    {
        // Un proxy donné : son nom, sans « http:// » ni « / » final ; les adresses locales n'y passent pas.
        fl::web::ClientSettings avec = reglages;
        avec.proxy = "http://proxy.exemple.fr:8080/";
        const std::unique_ptr<fl::web::Client> client = fl::web::openClient(avec);
        VERIFIE(faux::logged() == "ouvre accès=3 proxy=proxy.exemple.fr:8080 sauf=<local>\n");
    }
    {
        // Sans proxy du tout : la session s'ouvre ainsi, et le proxy donné avec n'est pas regardé.
        fl::web::ClientSettings sans = reglages;
        sans.direct = true;
        sans.proxy = "proxy.exemple.fr:8080";
        const std::unique_ptr<fl::web::Client> client = fl::web::openClient(sans);
        VERIFIE(faux::logged() == "ouvre accès=1 proxy=(aucun) sauf=(rien)\n");
        Recueil r;
        VERIFIE(!fais(*client, vers(base + "/texte"), r).echec && r.tete.status == 200);
    }
    const std::unique_ptr<fl::web::Client> client = fl::web::openClient(reglages);
    {
        // Les certificats : WinHTTP dit ce qu'il leur reproche, et le message le redit en français ; ne pas
        // vérifier les fait accepter.
        const struct {
            const char* hote;
            const char* reproche;
        } cas[] = {{"auto-signe.test", "il est signé par une autorité que cette machine ne connaît pas"},
                   {"mauvais-nom.test", "il n'est pas au nom de cette adresse"},
                   {"expire.test", "il n'est plus valable, ou pas encore"},
                   {"tout-faux.test", "il n'est pas au nom de cette adresse"}};
        for (const auto& c : cas) {
            Recueil r;
            const std::string adresse = std::string("https://") + c.hote + ":" + port + "/texte";
            const Issue refuse = fais(*client, vers(adresse), r);
            VERIFIE(refuse.echec && refuse.genre == scenes::Kind::Certificate && r.tetes == 0);
            VERIFIE(contient(refuse.message, std::string("le certificat de ") + c.hote + ":" + port + " n'est pas reconnu : " + c.reproche));
            VERIFIE(contient(refuse.message, "(WinHTTP, erreur 12175)"));
            Recueil s;
            fl::web::Request q = vers(adresse);
            q.verify = false;
            VERIFIE(!fais(*client, q, s).echec && s.tete.status == 200 && s.corps == "bonjour, été comme hiver\n");
            VERIFIE(contient(s.tete.url, std::string("https://") + c.hote));
        }
        // Un certificat en règle : rien à dire, que l'on vérifie ou non.
        Recueil r;
        VERIFIE(!fais(*client, vers("https://localhost:" + port + "/texte"), r).echec && r.tete.status == 200);
    }
    {
        // Une redirection d'une adresse sécurisée vers une qui ne l'est pas : WinHTTP la refuse.
        Recueil r;
        const Issue refuse = fais(*client, vers("https://localhost:" + port + "/redirige-vers?vers=http://127.0.0.1:" + port + "/texte"), r);
        VERIFIE(refuse.echec && refuse.genre == scenes::Kind::Redirects && contient(refuse.message, "d'une adresse https:// vers une adresse http://"));
        // Dans l'autre sens, elle est suivie.
        Recueil s;
        VERIFIE(!fais(*client, vers(base + "/redirige-vers?vers=https://localhost:" + port + "/texte"), s).echec && s.corps == "bonjour, été comme hiver\n");
        VERIFIE(s.tete.url == "https://localhost:" + port + "/texte");
    }
    {
        // Un corps de plus de 4 Go : WinHTTP ne sait en annoncer la taille, et le client le dit sans rien envoyer.
        struct Enorme : fl::web::Body {
            std::uint64_t size() const override { return 5000000000ull; }
            std::size_t read(char*, std::size_t) override { return 0; }
            bool rewind() override { return true; }
        } enorme;
        Recueil r;
        fl::web::Request q = vers(base + "/depot", "PUT");
        q.body = &enorme;
        const Issue trop = fais(*client, q, r);
        VERIFIE(trop.echec && trop.genre == scenes::Kind::Body && contient(trop.message, "dépasse 4 Go"));
    }
    {
        // Les délais donnés à WinHTTP : celui de la connexion ne dépasse pas celui de l'échange.
        Recueil r;
        fl::web::Request q = vers(base + "/lent?ms=1500");
        q.totalMs = 300;
        q.connectMs = 15000;
        const auto t0 = std::chrono::steady_clock::now();
        const Issue tard = fais(*client, q, r);
        VERIFIE(tard.echec && tard.genre == scenes::Kind::Timeout && contient(tard.message, "(WinHTTP, erreur 12002)"));
        VERIFIE(scenes::depuis(t0) >= 250 && scenes::depuis(t0) < 1200);
    }
    std::puts("windows : ok");
}

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::puts("usage : banc http://127.0.0.1:PORT");
        return 2;
    }
    const std::string seul = argc > 2 ? argv[2] : "";
    scenes::Moteur moteur;
    moteur.tls = false;           // le faux WinHTTP ne chiffre pas
    moteur.connexions = false;    // il ouvre une connexion par requête
    moteur.compression = false;   // il ne décompresse pas
    moteur.attente = false;       // WinHTTP, en mode synchrone, n'interrompt pas l'attente d'une réponse
    if (seul.empty() || seul == "outils") scenes::outils();
    if (seul.empty() || seul == "scenes") scenes::toutes(argv[1], "", moteur);
    if (seul.empty() || seul == "windows") windows(argv[1]);
    for (int k = 0; k < 200 && faux::openHandles() != 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    VERIFIE(faux::openHandles() == 0);   // toutes les poignées ont été rendues
    const std::vector<std::string> fautes = faux::faults();
    for (const std::string& f : fautes) std::printf("faute : %s\n", f.c_str());
    if (!fautes.empty()) return 1;
    std::printf("ok (%d vérifications)\n", g_checks.load());
    return 0;
}
