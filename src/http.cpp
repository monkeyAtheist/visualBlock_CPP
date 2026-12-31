#include "http.h"

#include <atomic>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <functional>
#include <memory>
#include <system_error>
#include <thread>
#include <utility>

#include "json.h"
#include "util.h"

#if FL_WINDOWS
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#ifdef _MSC_VER
#pragma comment(lib, "ws2_32.lib")
#endif
#else
#include <arpa/inet.h>
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>
#endif

namespace fl {

namespace {

#if FL_WINDOWS
using NativeSocket = SOCKET;
const NativeSocket kInvalidSocket = INVALID_SOCKET;
void closeSocket(NativeSocket s) { closesocket(s); }
#else
using NativeSocket = int;
const NativeSocket kInvalidSocket = -1;
void closeSocket(NativeSocket s) { ::close(s); }
#endif

const std::size_t kMaxHeaderBytes = 64 * 1024;
const std::size_t kMaxBodyBytes = 32 * 1024 * 1024;
const std::size_t kMaxReplyBytes = 256 * 1024 * 1024;   // la réponse d'un programme de cette machine : une image de 64 millions de pixels y tient

// Le socket ne doit pas être hérité par les processus lancés par l'outil (compilateur, programme).
void makePrivate(NativeSocket s)
{
#if FL_WINDOWS
    SetHandleInformation(reinterpret_cast<HANDLE>(s), HANDLE_FLAG_INHERIT, 0);
#else
    ::fcntl(s, F_SETFD, FD_CLOEXEC);
#endif
}

void setReceiveTimeout(NativeSocket s, int seconds)
{
#if FL_WINDOWS
    const DWORD ms = static_cast<DWORD>(seconds) * 1000;
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&ms), sizeof(ms));
#else
    struct timeval tv;
    tv.tv_sec = seconds;
    tv.tv_usec = 0;
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
#endif
}

bool sendAll(NativeSocket s, const std::string& data)
{
    std::size_t sent = 0;
    while (sent < data.size()) {
        const std::size_t chunk = data.size() - sent > 65536 ? 65536 : data.size() - sent;
#if FL_WINDOWS
        const int n = send(s, data.data() + sent, static_cast<int>(chunk), 0);
#elif defined(MSG_NOSIGNAL)
        const long n = ::send(s, data.data() + sent, chunk, MSG_NOSIGNAL);
#else
        const long n = ::send(s, data.data() + sent, chunk, 0);
#endif
        if (n <= 0) return false;
        sent += static_cast<std::size_t>(n);
    }
    return true;
}

long receiveSome(NativeSocket s, char* buf, std::size_t size)
{
#if FL_WINDOWS
    return recv(s, buf, static_cast<int>(size), 0);
#else
    for (;;) {
        const long n = ::recv(s, buf, size, 0);
        if (n < 0 && errno == EINTR) continue;
        return n;
    }
#endif
}

const char* reasonPhrase(int status)
{
    switch (status) {
        case 200: return "OK";
        case 400: return "Bad Request";
        case 403: return "Forbidden";
        case 404: return "Not Found";
        case 405: return "Method Not Allowed";
        case 409: return "Conflict";
        case 413: return "Payload Too Large";
        case 431: return "Request Header Fields Too Large";
        case 500: return "Internal Server Error";
        default: return "Status";
    }
}

int hexValue(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

std::string percentDecode(const std::string& s, bool plusIsSpace)
{
    std::string out;
    out.reserve(s.size());
    for (std::size_t i = 0; i < s.size(); ++i) {
        if (s[i] == '%' && i + 2 < s.size() && hexValue(s[i + 1]) >= 0 && hexValue(s[i + 2]) >= 0) {
            out.push_back(static_cast<char>(hexValue(s[i + 1]) * 16 + hexValue(s[i + 2])));
            i += 2;
        } else if (s[i] == '+' && plusIsSpace) {
            out.push_back(' ');
        } else {
            out.push_back(s[i]);
        }
    }
    return out;
}

void sendResponse(NativeSocket s, const HttpResponse& res)
{
    std::string head = "HTTP/1.1 " + std::to_string(res.status) + " " + reasonPhrase(res.status) + "\r\n";
    head += "Content-Type: " + res.contentType + "\r\n";
    head += "Content-Length: " + std::to_string(res.body.size()) + "\r\n";
    head += "Connection: close\r\n";
    head += "Cache-Control: no-store\r\n";
    head += "X-Content-Type-Options: nosniff\r\n\r\n";
    sendAll(s, head + res.body);
    // Fermeture propre du sens émission : le client reçoit toute la réponse avant la fin de connexion. Derrière une longue
    // réponse, il faut encore qu'il l'ait lue : il ferme alors de lui-même (finishOnceRead, resources/link_transport.h).
    if (res.body.size() > 32768) {
        setReceiveTimeout(s, 2);
        char rest[256];
        for (int k = 0; k < 16 && receiveSome(s, rest, sizeof(rest)) > 0; ++k) {
        }
    }
#if FL_WINDOWS
    shutdown(s, SD_SEND);
#else
    ::shutdown(s, SHUT_WR);
#endif
}

void sendError(NativeSocket s, int status, const std::string& message)
{
    HttpResponse res;
    res.status = status;
    Json j = Json::object();
    j.set("error", message);
    res.body = j.dump();
    sendResponse(s, res);
}

}  // namespace

std::string HttpRequest::header(const std::string& lowerName) const
{
    const auto it = headers.find(lowerName);
    return it == headers.end() ? std::string() : it->second;
}

std::string HttpRequest::param(const std::string& name) const
{
    const auto it = query.find(name);
    return it == query.end() ? std::string() : it->second;
}

HttpServer::HttpServer()
{
#if FL_WINDOWS
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
#else
    std::signal(SIGPIPE, SIG_IGN);   // un client qui ferme trop tôt ne doit pas tuer le serveur
#endif
}

HttpServer::~HttpServer()
{
    for (const long long s : sockets_) closeSocket(static_cast<NativeSocket>(s));
}

bool HttpServer::listen(int port, std::string& err, int first, int count)
{
    for (int p = port; p <= port + 20 && p < 65536; ++p) {
        // Toutes les adresses au même port, ou aucune : la première qui manque fait passer au port suivant.
        std::vector<long long> opened;
        for (int k = 0; k < count; ++k) {
            const NativeSocket s = ::socket(AF_INET, SOCK_STREAM, 0);
            if (s == kInvalidSocket) {
                for (const long long o : opened) closeSocket(static_cast<NativeSocket>(o));
                err = "création du socket impossible";
                return false;
            }
            makePrivate(s);
#if !FL_WINDOWS
            const int yes = 1;
            setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
#endif
            struct sockaddr_in addr;
            std::memset(&addr, 0, sizeof(addr));
            addr.sin_family = AF_INET;
            addr.sin_port = htons(static_cast<unsigned short>(p));
            addr.sin_addr.s_addr = htonl(0x7F000000u | (static_cast<unsigned>(first + k) & 255u));   // boucle locale uniquement
            if (::bind(s, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) != 0 || ::listen(s, 64) != 0) {
                closeSocket(s);
                break;
            }
            opened.push_back(static_cast<long long>(s));
        }
        if (static_cast<int>(opened.size()) == count) {
            sockets_ = opened;
            port_ = p;
            return true;
        }
        for (const long long o : opened) closeSocket(static_cast<NativeSocket>(o));
    }
    err = "aucun port libre entre " + std::to_string(port) + " et " + std::to_string(port + 20);
    return false;
}

void launchDetached(std::function<void()> f)
{
    // La porte : fermée tant que le fil n'est pas détaché. Il l'attend en cédant son tour, quelques microsecondes.
    const auto gate = std::make_shared<std::atomic<bool>>(false);
    std::thread t([gate, run = std::move(f)] {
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

void HttpServer::serve(const HttpHandler& handler)
{
    handler_ = handler;
    int failures = 0;
    while (failures < 100 && !stopping_) {
        // L'attente d'une connexion est découpée en quarts de seconde : stop() est vue aussitôt.
        fd_set ready;
        FD_ZERO(&ready);
        long long highest = 0;
        for (const long long s : sockets_) {
            FD_SET(static_cast<NativeSocket>(s), &ready);
            if (s > highest) highest = s;
        }
        struct timeval tick;
        tick.tv_sec = 0;
        tick.tv_usec = 250000;
        const int n = ::select(static_cast<int>(highest) + 1, &ready, nullptr, nullptr, &tick);
        if (n == 0) continue;
        if (n < 0) {
            ++failures;
            continue;
        }
        // Chaque adresse où quelqu'un attend.
        for (const long long s : sockets_) {
            if (!FD_ISSET(static_cast<NativeSocket>(s), &ready)) continue;
            const NativeSocket client = ::accept(static_cast<NativeSocket>(s), nullptr, nullptr);
            if (client == kInvalidSocket) {
                ++failures;
                continue;
            }
            failures = 0;
            makePrivate(client);
            setReceiveTimeout(client, 15);
            // Un fil par connexion, qui ne commence qu'une fois détaché (launchDetached, http.h).
            launchDetached([this, client] { handleConnection(static_cast<long long>(client)); });
        }
    }
}

bool portAnswers(int port)
{
    if (port <= 0 || port > 65535) return false;
#if FL_WINDOWS
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
#endif
    const NativeSocket s = ::socket(AF_INET, SOCK_STREAM, 0);
    if (s == kInvalidSocket) return false;
    makePrivate(s);
    struct sockaddr_in addr;
    std::memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<unsigned short>(port));
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    // La boucle locale répond tout de suite : une connexion acceptée ou refusée, sans attente.
    const bool ok = ::connect(s, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) == 0;
    closeSocket(s);
    return ok;
}

bool localRequest(int port, const std::string& method, const std::string& target, const std::string& body, int seconds, int& status,
                  std::string& response)
{
    status = 0;
    response.clear();
    if (port <= 0 || port > 65535) return false;
#if FL_WINDOWS
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
#endif
    const NativeSocket s = ::socket(AF_INET, SOCK_STREAM, 0);
    if (s == kInvalidSocket) return false;
    makePrivate(s);
    struct sockaddr_in addr;
    std::memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<unsigned short>(port));
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (::connect(s, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) != 0) {
        closeSocket(s);
        return false;
    }
    setReceiveTimeout(s, seconds);
    std::string head = method + " " + target + " HTTP/1.1\r\nHost: 127.0.0.1:" + std::to_string(port) + "\r\nConnection: close\r\n";
    if (method != "GET") head += "Content-Type: application/json\r\nContent-Length: " + std::to_string(body.size()) + "\r\n";
    if (!sendAll(s, head + "\r\n" + (method != "GET" ? body : std::string()))) {
        closeSocket(s);
        return false;
    }
    // La réponse entière, jusqu'à la longueur qu'elle annonce : le serveur attend peut-être qu'on l'ait lue pour fermer. Sans
    // longueur, jusqu'à ce qu'il ferme.
    std::string data;
    char buf[8192];
    std::size_t headerEnd = std::string::npos;
    std::size_t length = std::string::npos;
    while (length == std::string::npos || data.size() - headerEnd - 4 < length) {
        const long n = receiveSome(s, buf, sizeof(buf));
        if (n <= 0) break;
        data.append(buf, static_cast<std::size_t>(n));
        if (data.size() > kMaxReplyBytes) break;
        if (headerEnd != std::string::npos) continue;
        headerEnd = data.find("\r\n\r\n");
        if (headerEnd == std::string::npos) continue;
        for (const std::string& line : split(data.substr(0, headerEnd), '\n')) {
            const std::size_t colon = line.find(':');
            if (colon != std::string::npos && toLowerAscii(trim(line.substr(0, colon))) == "content-length")
                length = static_cast<std::size_t>(std::strtoull(trim(line.substr(colon + 1)).c_str(), nullptr, 10));
        }
    }
    closeSocket(s);
    if (headerEnd == std::string::npos || data.compare(0, 5, "HTTP/") != 0) return false;
    const std::size_t space = data.find(' ');
    if (space == std::string::npos || space > headerEnd) return false;
    status = std::atoi(data.c_str() + space + 1);
    // Une réponse coupée en route n'est pas une réponse.
    response = data.substr(headerEnd + 4);
    if (length != std::string::npos && response.size() < length) return false;
    if (length != std::string::npos) response.resize(length);
    return status > 0;
}

void HttpServer::handleConnection(long long clientValue)
{
    const NativeSocket client = static_cast<NativeSocket>(clientValue);
    std::string data;
    char buf[8192];

    // En-têtes.
    std::size_t headerEnd;
    while ((headerEnd = data.find("\r\n\r\n")) == std::string::npos) {
        if (data.size() > kMaxHeaderBytes) {
            sendError(client, 431, "en-têtes trop volumineux");
            closeSocket(client);
            return;
        }
        const long n = receiveSome(client, buf, sizeof(buf));
        if (n <= 0) {
            closeSocket(client);
            return;
        }
        data.append(buf, static_cast<std::size_t>(n));
    }

    HttpRequest req;
    const std::vector<std::string> lines = split(data.substr(0, headerEnd), '\n');
    const std::vector<std::string> first = split(trim(lines.empty() ? std::string() : lines[0]), ' ');
    if (first.size() != 3 || first[2].compare(0, 5, "HTTP/") != 0) {
        sendError(client, 400, "requête mal formée");
        closeSocket(client);
        return;
    }
    req.method = first[0];
    const std::string target = first[1];
    const std::size_t q = target.find('?');
    req.path = percentDecode(target.substr(0, q), false);
    if (q != std::string::npos) {
        for (const std::string& pair : split(target.substr(q + 1), '&')) {
            if (pair.empty()) continue;
            const std::size_t eq = pair.find('=');
            const std::string key = percentDecode(pair.substr(0, eq), true);
            const std::string value = eq == std::string::npos ? std::string() : percentDecode(pair.substr(eq + 1), true);
            req.query[key] = value;
        }
    }
    for (std::size_t i = 1; i < lines.size(); ++i) {
        const std::size_t colon = lines[i].find(':');
        if (colon == std::string::npos) continue;
        req.headers[toLowerAscii(trim(lines[i].substr(0, colon)))] = trim(lines[i].substr(colon + 1));
    }

    // Corps.
    std::size_t length = 0;
    const std::string lengthText = req.header("content-length");
    if (!lengthText.empty()) {
        char* end = nullptr;
        const unsigned long long v = std::strtoull(lengthText.c_str(), &end, 10);
        if (end == lengthText.c_str() || *end != '\0' || v > kMaxBodyBytes) {
            sendError(client, 413, "corps de requête trop volumineux");
            closeSocket(client);
            return;
        }
        length = static_cast<std::size_t>(v);
    }
    req.body = data.substr(headerEnd + 4);
    while (req.body.size() < length) {
        const long n = receiveSome(client, buf, sizeof(buf));
        if (n <= 0) {
            closeSocket(client);
            return;
        }
        req.body.append(buf, static_cast<std::size_t>(n));
    }
    if (req.body.size() > length) req.body.resize(length);

    HttpResponse res;
    try {
        handler_(req, res);
    } catch (const std::exception& e) {
        res = HttpResponse();
        res.status = 500;
        Json j = Json::object();
        j.set("error", std::string("erreur interne : ") + e.what());
        res.body = j.dump();
    }
    sendResponse(client, res);
    closeSocket(client);
}

}  // namespace fl
