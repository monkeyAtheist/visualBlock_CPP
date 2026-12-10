#include "http.h"

#include <cstdlib>
#include <cstring>
#include <exception>
#include <thread>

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
    // Fermeture propre du sens émission : le client reçoit toute la réponse avant la fin de connexion.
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
    if (socket_ >= 0) closeSocket(static_cast<NativeSocket>(socket_));
}

bool HttpServer::listen(int port, std::string& err)
{
    for (int p = port; p <= port + 20 && p < 65536; ++p) {
        const NativeSocket s = ::socket(AF_INET, SOCK_STREAM, 0);
        if (s == kInvalidSocket) {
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
        addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);   // boucle locale uniquement
        if (::bind(s, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) == 0 && ::listen(s, 64) == 0) {
            socket_ = static_cast<long long>(s);
            port_ = p;
            return true;
        }
        closeSocket(s);
    }
    err = "aucun port libre entre " + std::to_string(port) + " et " + std::to_string(port + 20);
    return false;
}

void HttpServer::serve(const HttpHandler& handler)
{
    handler_ = handler;
    int failures = 0;
    while (failures < 100 && !stopping_) {
        // L'attente d'une connexion est découpée en quarts de seconde : stop() est vue aussitôt.
        fd_set ready;
        FD_ZERO(&ready);
        FD_SET(static_cast<NativeSocket>(socket_), &ready);
        struct timeval tick;
        tick.tv_sec = 0;
        tick.tv_usec = 250000;
        const int n = ::select(static_cast<int>(socket_) + 1, &ready, nullptr, nullptr, &tick);
        if (n == 0) continue;
        if (n < 0) {
            ++failures;
            continue;
        }
        const NativeSocket client = ::accept(static_cast<NativeSocket>(socket_), nullptr, nullptr);
        if (client == kInvalidSocket) {
            ++failures;
            continue;
        }
        failures = 0;
        makePrivate(client);
        setReceiveTimeout(client, 15);
        std::thread([this, client] { handleConnection(static_cast<long long>(client)); }).detach();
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
