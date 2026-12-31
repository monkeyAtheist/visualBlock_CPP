// link_transport.cpp — les liaisons d'un programme : port série, TCP, UDP, pipes nommés, programmes
// lancés (Filaire 0.35 ; 0.36 : programmes lancés sans interpréteur, attente sur plusieurs connexions).
// Voir link_transport.h. Compilé à part : les en-têtes du système et leurs macros restent ici.
//
// Organisation : les sockets (TCP, UDP) sont écrites une fois pour les deux systèmes, sur quelques
// fonctions qui cachent leurs différences ; le port série, les pipes nommés et les programmes lancés ont
// une écriture par système. Sous Linux et macOS, tout est un descripteur que poll() fait attendre. Sous
// Windows, les trois se lisent et s'écrivent par des opérations « overlapped », que l'on attend sur un
// événement.

// Avant tout en-tête : CancelIoEx et PIPE_REJECT_REMOTE_CLIENTS datent de Windows Vista, et les MinGW-w64
// anciens visent Windows XP si on ne leur dit rien.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "link_transport.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <utility>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#if defined(_MSC_VER)
// Avec MSVC, les bibliothèques se demandent ici ; MinGW les reçoit en ligne de commande (-lws2_32).
#pragma comment(lib, "ws2_32.lib")
#pragma comment(lib, "advapi32.lib")
#endif
#ifndef PIPE_REJECT_REMOTE_CLIENTS
#define PIPE_REJECT_REMOTE_CLIENTS 0x00000008
#endif
#else
#include <arpa/inet.h>
#include <cerrno>
#include <csignal>
#include <dirent.h>
#include <fcntl.h>
#include <mutex>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <termios.h>
#include <thread>
#include <unistd.h>
extern "C" {
extern char** environ;   // <unistd.h> ne le déclare pas partout (macOS)
}
#endif

namespace fl::link {

namespace {

using Clock = std::chrono::steady_clock;

// Une échéance : ce qu'il reste d'un délai. Un délai négatif n'en a pas.
class Until {
public:
    explicit Until(int ms) : forever_(ms < 0), end_(Clock::now() + std::chrono::milliseconds(ms < 0 ? 0 : ms)) {}

    // Les millisecondes qui restent, arrondies au-dessus : −1 sans limite, 0 une fois l'échéance passée.
    int left() const
    {
        if (forever_) return -1;
        const auto us = std::chrono::duration_cast<std::chrono::microseconds>(end_ - Clock::now()).count();
        return us <= 0 ? 0 : static_cast<int>((us + 999) / 1000);
    }

private:
    bool forever_;
    Clock::time_point end_;
};

void checkPort(int port, bool zero)
{
    if (port < (zero ? 0 : 1) || port > 65535)
        throw Failure("le port " + std::to_string(port) + " n'existe pas (de " + (zero ? "0" : "1") + " à 65535)");
}

// Le plus long datagramme UDP sur IPv4 : 65 535 octets, moins les en-têtes IP (20) et UDP (8).
constexpr std::size_t kMaxDatagram = 65507;

std::string tooLong(std::size_t size) { return "datagramme de " + std::to_string(size) + " octets : 65 507 au plus"; }

// « COM3 à 115200 bauds (8N1) ».
std::string describe(const SerialSettings& c)
{
    const char parity = c.parity == "even" ? 'E' : c.parity == "odd" ? 'O' : 'N';
    return c.port + " à " + std::to_string(c.baud) + " bauds (" + std::to_string(c.bits) + parity + std::to_string(c.stop) + ")";
}

void check(const SerialSettings& c)
{
    if (c.port.empty()) throw Failure("le nom du port série est vide (COM3, /dev/ttyUSB0…)");
    if (c.baud <= 0) throw Failure("débit de " + std::to_string(c.baud) + " bauds : un nombre positif est attendu");
    if (c.bits < 5 || c.bits > 8) throw Failure(std::to_string(c.bits) + " bits de données : de 5 à 8");
    if (c.stop != 1 && c.stop != 2) throw Failure(std::to_string(c.stop) + " bits de stop : 1 ou 2");
    if (c.parity != "none" && c.parity != "even" && c.parity != "odd") throw Failure("parité « " + c.parity + " » inconnue (none, even, odd)");
    if (c.flow != "none" && c.flow != "rtscts" && c.flow != "xonxoff") throw Failure("contrôle de flux « " + c.flow + " » inconnu (none, rtscts, xonxoff)");
}

// Trié comme on lit : COM2 avant COM10.
bool naturalLess(const std::string& a, const std::string& b)
{
    std::size_t i = 0, j = 0;
    while (i < a.size() && j < b.size()) {
        const auto ca = static_cast<unsigned char>(a[i]);
        const auto cb = static_cast<unsigned char>(b[j]);
        if (std::isdigit(ca) && std::isdigit(cb)) {
            std::size_t ei = i, ej = j;
            while (ei < a.size() && std::isdigit(static_cast<unsigned char>(a[ei]))) ++ei;
            while (ej < b.size() && std::isdigit(static_cast<unsigned char>(b[ej]))) ++ej;
            const std::string na = a.substr(i, ei - i), nb = b.substr(j, ej - j);
            if (na.size() != nb.size()) return na.size() < nb.size();
            if (na != nb) return na < nb;
            i = ei;
            j = ej;
        } else {
            if (ca != cb) return ca < cb;
            ++i;
            ++j;
        }
    }
    return a.size() - i < b.size() - j;
}

std::string pipeName(const std::string& name) { return "le pipe « " + name + " »"; }

// Ce qu'un lancement ne peut pas transmettre : un caractère nul couperait un argument ou une variable.
void check(const ProcessSettings& c)
{
    const auto whole = [](const std::string& text) { return text.find('\0') == std::string::npos; };
    if (c.program.empty()) {
        if (c.command.empty()) throw Failure("la commande est vide");
        if (!whole(c.command)) throw Failure("la commande contient un caractère nul");
    } else {
        if (!whole(c.program)) throw Failure("le nom du programme contient un caractère nul");
        for (const std::string& a : c.arguments)
            if (!whole(a)) throw Failure("un argument de « " + c.program + " » contient un caractère nul");
    }
    for (const auto& v : c.environment) {
        if (v.first.empty() || v.first.find('=') != std::string::npos || !whole(v.first))
            throw Failure("nom de variable d'environnement incorrect : « " + v.first + " »");
        if (!whole(v.second)) throw Failure("la variable d'environnement « " + v.first + " » contient un caractère nul");
    }
}

// Ce que l'on lance, pour les messages : la commande, ou le programme sans ses arguments.
std::string launched(const ProcessSettings& c) { return "le programme « " + (c.program.empty() ? c.command : c.program) + " »"; }

// --------------------------------------------------------------------------------------------
// Sockets : ce qui diffère d'un système à l'autre
// --------------------------------------------------------------------------------------------

#if defined(_WIN32)

using Socket = SOCKET;
const Socket kNoSocket = INVALID_SOCKET;
using Size = int;   // la taille que prennent send et recv

int socketError() { return WSAGetLastError(); }
void closeSocket(Socket s) { closesocket(s); }
std::string why(int e) { return "erreur " + std::to_string(e); }
std::string why(DWORD e) { return "erreur " + std::to_string(static_cast<unsigned long>(e)); }
bool wouldBlock(int e) { return e == WSAEWOULDBLOCK || e == WSAEINPROGRESS || e == WSAEINTR; }
bool hungUp(int e) { return e == WSAECONNRESET || e == WSAECONNABORTED || e == WSAESHUTDOWN; }
const int kInUse = WSAEADDRINUSE;
const int kDenied = WSAEACCES;
const int kNoSuchAddress = WSAEADDRNOTAVAIL;
const int kRefused = WSAECONNREFUSED;
const int kTooLong = WSAEMSGSIZE;
const int kNoFlags = 0;
const int kStopSending = SD_SEND;

// Winsock démarre une fois, au premier usage ; il s'arrête avec le programme.
void startSockets()
{
    static const bool started = [] {
        WSADATA data{};
        if (WSAStartup(MAKEWORD(2, 2), &data) != 0) throw Failure("Winsock ne démarre pas");
        return true;
    }();
    (void)started;
}

// Attend au plus ms qu'une socket puisse lire (ou écrire, writing). Faux si le délai passe. Un échec de
// connexion rend vrai lui aussi : l'opération qui suit en donne la cause.
bool waitSocket(Socket s, bool writing, int ms)
{
    const Until until(ms);
    for (;;) {
        fd_set ready;
        FD_ZERO(&ready);
        FD_SET(s, &ready);
        fd_set failed;   // un échec de connexion, sous Windows, se signale ici
        FD_ZERO(&failed);
        FD_SET(s, &failed);
        const int left = until.left();
        timeval tv{};
        if (left > 0) {
            tv.tv_sec = left / 1000;
            tv.tv_usec = (left % 1000) * 1000;
        }
        const int n = select(0, writing ? nullptr : &ready, writing ? &ready : nullptr, &failed, left < 0 ? nullptr : &tv);
        if (n > 0) return true;
        if (n < 0) throw Failure("attente impossible (" + why(WSAGetLastError()) + ")");
        if (until.left() == 0) return false;
    }
}

// Une socket qui ne bloque pas (les délais sont les nôtres), et dont les programmes lancés n'héritent pas.
void prepareSocket(Socket s, bool tcp)
{
    u_long on = 1;
    ioctlsocket(s, FIONBIO, &on);
    SetHandleInformation(reinterpret_cast<HANDLE>(s), HANDLE_FLAG_INHERIT, 0);
    if (tcp) {
        int noDelay = 1;   // sans l'algorithme de Nagle : un message court part aussitôt
        setsockopt(s, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&noDelay), static_cast<int>(sizeof noDelay));
    }
}

std::size_t readable(Socket s)
{
    u_long n = 0;
    return ioctlsocket(s, FIONREAD, &n) == 0 ? static_cast<std::size_t>(n) : 0;
}

void setOption(Socket s, int level, int option, int value)
{
    setsockopt(s, level, option, reinterpret_cast<const char*>(&value), static_cast<int>(sizeof value));
}

#else

using Socket = int;
const Socket kNoSocket = -1;
using Size = std::size_t;

int socketError() { return errno; }
void closeSocket(Socket s) { ::close(s); }
std::string why(int e) { return std::strerror(e); }
bool wouldBlock(int e) { return e == EAGAIN || e == EWOULDBLOCK || e == EINPROGRESS || e == EINTR; }
bool hungUp(int e) { return e == ECONNRESET || e == EPIPE; }
const int kInUse = EADDRINUSE;
const int kDenied = EACCES;
const int kNoSuchAddress = EADDRNOTAVAIL;
const int kRefused = ECONNREFUSED;
const int kTooLong = EMSGSIZE;
#if defined(MSG_NOSIGNAL)
const int kNoFlags = MSG_NOSIGNAL;   // pas de signal SIGPIPE quand l'autre bout a fermé : l'envoi échoue, c'est tout
#else
const int kNoFlags = 0;
#endif
const int kStopSending = SHUT_WR;

void startSockets() {}

void prepare(int fd)
{
    ::fcntl(fd, F_SETFL, ::fcntl(fd, F_GETFL) | O_NONBLOCK);   // les délais sont les nôtres
    ::fcntl(fd, F_SETFD, FD_CLOEXEC);                          // les programmes lancés n'en héritent pas
}

// Attend au plus ms qu'un descripteur puisse lire (ou écrire). Rend ce que poll a vu : zéro si le délai passe.
short waitFd(int fd, short events, int ms)
{
    const Until until(ms);
    for (;;) {
        pollfd p{};
        p.fd = fd;
        p.events = events;
        const int n = ::poll(&p, 1, until.left());
        if (n > 0) return p.revents;
        if (n < 0 && errno != EINTR) throw Failure("attente impossible (" + why(errno) + ")");
        if (until.left() == 0) return 0;
    }
}

bool waitSocket(Socket s, bool writing, int ms) { return waitFd(s, static_cast<short>(writing ? POLLOUT : POLLIN), ms) != 0; }

void prepareSocket(Socket s, bool tcp)
{
    prepare(s);
#if defined(SO_NOSIGPIPE)
    int one = 1;
    ::setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, static_cast<socklen_t>(sizeof one));
#endif
    if (tcp) {
        int noDelay = 1;   // sans l'algorithme de Nagle : un message court part aussitôt
        ::setsockopt(s, IPPROTO_TCP, TCP_NODELAY, &noDelay, static_cast<socklen_t>(sizeof noDelay));
    }
}

std::size_t readable(Socket s)
{
    int n = 0;
    return ::ioctl(s, FIONREAD, &n) == 0 && n > 0 ? static_cast<std::size_t>(n) : 0;
}

void setOption(Socket s, int level, int option, int value) { ::setsockopt(s, level, option, &value, static_cast<socklen_t>(sizeof value)); }

#endif

// --------------------------------------------------------------------------------------------
// Sockets : TCP et UDP, pour les deux systèmes
// --------------------------------------------------------------------------------------------

// « 192.168.1.20:5025 », « [::1]:5025 ».
std::string endpoint(const sockaddr* a, socklen_t size)
{
    char host[NI_MAXHOST];
    char port[NI_MAXSERV];
    if (getnameinfo(a, size, host, sizeof host, port, sizeof port, NI_NUMERICHOST | NI_NUMERICSERV) != 0) return std::string();
    const std::string h = host;
    return (h.find(':') != std::string::npos ? "[" + h + "]" : h) + ":" + port;
}

// Une adresse IPv4 écrite en chiffres : 192.168.1.20.
bool parseIPv4(const std::string& text, in_addr& out)
{
    addrinfo hints{};
    hints.ai_family = AF_INET;
    hints.ai_flags = AI_NUMERICHOST;
    addrinfo* found = nullptr;
    if (text.empty() || getaddrinfo(text.c_str(), nullptr, &hints, &found) != 0 || !found) return false;
    out = reinterpret_cast<const sockaddr_in*>(found->ai_addr)->sin_addr;
    freeaddrinfo(found);
    return true;
}

// Une connexion : TCP, ou, hors de Windows, la socket locale d'un pipe nommé.
class SocketStream : public Stream {
public:
    SocketStream(Socket s, std::string name, bool tcp) : s_(s), name_(std::move(name)), tcp_(tcp) {}
    ~SocketStream() override { closeSocket(s_); }

    std::size_t receive(char* data, std::size_t size, int ms, bool& closed) override
    {
        closed = false;
        const Until until(ms);
        const auto chunk = static_cast<Size>((std::min)(size, std::size_t(1) << 20));
        for (;;) {
            const auto n = ::recv(s_, data, chunk, 0);
            if (n > 0) return static_cast<std::size_t>(n);
            if (n == 0) {
                closed = true;
                return 0;
            }
            const int e = socketError();
            if (hungUp(e)) {   // une connexion coupée net se lit comme une fermeture
                closed = true;
                return 0;
            }
            if (!wouldBlock(e)) throw Failure(name_ + " ne répond plus (" + why(e) + ")");
            const int left = until.left();
            if (left == 0 || !waitSocket(s_, false, left)) return 0;
        }
    }

    std::size_t send(const char* data, std::size_t size, int ms) override
    {
        if (finished_) throw Failure("l'émission est finie sur " + name_);
        const Until until(ms);
        const auto chunk = static_cast<Size>((std::min)(size, std::size_t(1) << 20));
        for (;;) {
            const auto n = ::send(s_, data, chunk, kNoFlags);
            if (n > 0) return static_cast<std::size_t>(n);
            const int e = socketError();
            if (n < 0 && wouldBlock(e)) {
                const int left = until.left();
                if (left == 0 || !waitSocket(s_, true, left)) return 0;
                continue;
            }
            throw Failure(hungUp(e) ? "l'autre bout a fermé " + name_ : name_ + " ne répond plus (" + why(e) + ")");
        }
    }

    std::size_t pending() override { return readable(s_); }

    void discard() override
    {
        char buffer[4096];
        while (::recv(s_, buffer, static_cast<Size>(sizeof buffer), 0) > 0) {
        }
    }

    bool finish() override
    {
        ::shutdown(s_, kStopSending);
        finished_ = true;
        return true;
    }

    std::string name() const override { return name_; }
    std::intptr_t socket() const override { return static_cast<std::intptr_t>(s_); }

    std::string local() const override
    {
        sockaddr_storage a{};
        socklen_t size = sizeof a;
        if (!tcp_ || getsockname(s_, reinterpret_cast<sockaddr*>(&a), &size) != 0) return std::string();
        return endpoint(reinterpret_cast<const sockaddr*>(&a), size);
    }

    std::string remote() const override
    {
        sockaddr_storage a{};
        socklen_t size = sizeof a;
        if (!tcp_ || getpeername(s_, reinterpret_cast<sockaddr*>(&a), &size) != 0) return std::string();
        return endpoint(reinterpret_cast<const sockaddr*>(&a), size);
    }

private:
    Socket s_;
    std::string name_;
    bool tcp_;
    bool finished_ = false;
};

// Le port local d'une socket liée.
int boundPort(Socket s)
{
    sockaddr_storage a{};
    socklen_t size = sizeof a;
    if (getsockname(s, reinterpret_cast<sockaddr*>(&a), &size) != 0) return 0;
    if (a.ss_family == AF_INET) return ntohs(reinterpret_cast<const sockaddr_in*>(&a)->sin_port);
    if (a.ss_family == AF_INET6) return ntohs(reinterpret_cast<const sockaddr_in6*>(&a)->sin6_port);
    return 0;
}

class TcpListener : public Listener {
public:
    TcpListener(const std::string& address, int port)
    {
        checkPort(port, true);
        startSockets();
        addrinfo hints{};
        hints.ai_family = address.empty() ? AF_INET : AF_UNSPEC;
        hints.ai_socktype = SOCK_STREAM;
        hints.ai_protocol = IPPROTO_TCP;
        hints.ai_flags = AI_PASSIVE;
        addrinfo* found = nullptr;
        const std::string service = std::to_string(port);
        if (getaddrinfo(address.empty() ? nullptr : address.c_str(), service.c_str(), &hints, &found) != 0 || !found)
            throw Failure("adresse locale inconnue « " + address + " »");
        int e = 0;
        s_ = ::socket(found->ai_family, found->ai_socktype, found->ai_protocol);
        if (s_ == kNoSocket) {
            e = socketError();
        } else {
            prepareSocket(s_, false);
#if !defined(_WIN32)
            setOption(s_, SOL_SOCKET, SO_REUSEADDR, 1);   // un serveur relancé reprend son port sans attendre
#endif
            if (::bind(s_, found->ai_addr, static_cast<socklen_t>(found->ai_addrlen)) != 0 || ::listen(s_, 16) != 0) {
                e = socketError();
                closeSocket(s_);
                s_ = kNoSocket;
            }
        }
        freeaddrinfo(found);
        if (s_ == kNoSocket) {
            const std::string p = "le port " + std::to_string(port);
            if (e == kInUse) throw Failure(p + " est déjà pris par un autre programme");
            if (e == kDenied) throw Failure(p + " demande les droits d'administrateur, ou le pare-feu le refuse");
            if (e == kNoSuchAddress) throw Failure("cette machine n'a pas l'adresse locale « " + address + " »");
            throw Failure("écoute sur " + p + " impossible (" + why(e) + ")");
        }
        port_ = boundPort(s_);
    }

    ~TcpListener() override { closeSocket(s_); }

    std::unique_ptr<Stream> accept(int ms) override
    {
        const Until until(ms);
        for (;;) {
            sockaddr_storage a{};
            socklen_t size = sizeof a;
            const Socket s = ::accept(s_, reinterpret_cast<sockaddr*>(&a), &size);
            if (s != kNoSocket) {
                prepareSocket(s, true);
                return std::make_unique<SocketStream>(s, endpoint(reinterpret_cast<const sockaddr*>(&a), size), true);
            }
            const int e = socketError();
            if (!wouldBlock(e) && !hungUp(e)) throw Failure("l'écoute sur " + name() + " ne répond plus (" + why(e) + ")");
            const int left = until.left();
            if (left == 0 || !waitSocket(s_, false, left)) return nullptr;
        }
    }

    std::string name() const override { return "le port " + std::to_string(port_); }
    int port() const override { return port_; }
    std::intptr_t socket() const override { return static_cast<std::intptr_t>(s_); }

private:
    Socket s_ = kNoSocket;
    int port_ = 0;
};

std::unique_ptr<Stream> connectTcpNow(const std::string& host, int port, int ms)
{
    checkPort(port, false);
    if (host.empty()) throw Failure("l'adresse est vide");
    startSockets();
    addrinfo hints{};
    hints.ai_family = AF_UNSPEC;   // IPv4 ou IPv6, selon ce que le nom désigne
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_protocol = IPPROTO_TCP;
    addrinfo* found = nullptr;
    const std::string service = std::to_string(port);
    if (getaddrinfo(host.c_str(), service.c_str(), &hints, &found) != 0 || !found)
        throw Failure("adresse inconnue « " + host + " » (ni une adresse IP, ni un nom que le réseau connaît)");
    const std::string where = host + ":" + service;
    const Until until(ms);
    std::string cause = "connexion refusée par " + where + " (rien n'écoute sur ce port)";
    Socket connected = kNoSocket;
    for (const addrinfo* a = found; a && connected == kNoSocket; a = a->ai_next) {
        const Socket s = ::socket(a->ai_family, a->ai_socktype, a->ai_protocol);
        if (s == kNoSocket) continue;
        prepareSocket(s, true);
        bool ok = ::connect(s, a->ai_addr, static_cast<socklen_t>(a->ai_addrlen)) == 0;
        if (!ok && wouldBlock(socketError())) {
            const int left = until.left();
            if ((ms >= 0 && left == 0) || !waitSocket(s, true, left)) {
                cause = "pas de réponse de " + where + " dans le délai (adresse ou port faux, appareil éteint ?)";
            } else {
                int status = 0;
                socklen_t size = sizeof status;
                ok = getsockopt(s, SOL_SOCKET, SO_ERROR, reinterpret_cast<char*>(&status), &size) == 0 && status == 0;
                if (!ok && status != 0 && status != kRefused) cause = where + " ne se laisse pas joindre (" + why(status) + ")";
            }
        }
        if (ok)
            connected = s;
        else
            closeSocket(s);
    }
    freeaddrinfo(found);
    if (connected == kNoSocket) throw Failure(cause);
    return std::make_unique<SocketStream>(connected, where, true);
}

class UdpSocket : public Datagrams {
public:
    explicit UdpSocket(const UdpSettings& c)
    {
        checkPort(c.port, true);
        startSockets();
        sockaddr_in a{};
        a.sin_family = AF_INET;
        a.sin_port = htons(static_cast<uint16_t>(c.port));
        a.sin_addr.s_addr = htonl(INADDR_ANY);
        if (!c.address.empty() && !parseIPv4(c.address, a.sin_addr))
            throw Failure("adresse locale « " + c.address + " » : une adresse IPv4 est attendue (192.168.1.10)");
        s_ = ::socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
        if (s_ == kNoSocket) throw Failure("socket UDP impossible (" + why(socketError()) + ")");
        prepareSocket(s_, false);
        if (c.reuse) {
            setOption(s_, SOL_SOCKET, SO_REUSEADDR, 1);
#if defined(SO_REUSEPORT) && !defined(_WIN32)
            setOption(s_, SOL_SOCKET, SO_REUSEPORT, 1);
#endif
        }
        if (c.broadcast) setOption(s_, SOL_SOCKET, SO_BROADCAST, 1);
        setOption(s_, IPPROTO_IP, IP_MULTICAST_TTL, c.ttl < 0 ? 0 : c.ttl > 255 ? 255 : c.ttl);
        // Une adresse locale choisie : les envois à un groupe sortent par cette interface.
        if (!c.address.empty())
            setsockopt(s_, IPPROTO_IP, IP_MULTICAST_IF, reinterpret_cast<const char*>(&a.sin_addr), static_cast<socklen_t>(sizeof a.sin_addr));
        if (::bind(s_, reinterpret_cast<const sockaddr*>(&a), static_cast<socklen_t>(sizeof a)) != 0) {
            const int e = socketError();
            closeSocket(s_);
            const std::string p = "le port UDP " + std::to_string(c.port);
            if (e == kInUse) throw Failure(p + " est déjà pris par un autre programme");
            if (e == kDenied) throw Failure(p + " demande les droits d'administrateur, ou le pare-feu le refuse");
            if (e == kNoSuchAddress) throw Failure("cette machine n'a pas l'adresse locale « " + c.address + " »");
            throw Failure("ouverture de " + p + " impossible (" + why(e) + ")");
        }
        port_ = boundPort(s_);
        local_ = a.sin_addr;
        buffer_.resize(kMaxDatagram + 1);
    }

    ~UdpSocket() override { closeSocket(s_); }

    void sendTo(const std::string& host, int port, const char* data, std::size_t size) override
    {
        checkPort(port, false);
        if (size > kMaxDatagram) throw Failure(tooLong(size));
        const sockaddr_in to = resolve(host, port);
        const std::string where = host + ":" + std::to_string(port);
        for (int attempt = 0;; ++attempt) {
            const auto n = ::sendto(s_, data, static_cast<Size>(size), 0, reinterpret_cast<const sockaddr*>(&to), static_cast<socklen_t>(sizeof to));
            if (n >= 0) return;
            const int e = socketError();
            if (wouldBlock(e) && attempt < 100) {   // le tampon d'envoi est plein : il se vide vite
                waitSocket(s_, true, 50);
                continue;
            }
            if (e == kTooLong) throw Failure(tooLong(size));
            if (e == kDenied) throw Failure("envoi à " + where + " refusé : pour une adresse de diffusion, le socket s'ouvre avec « Diffusion »");
            throw Failure("envoi à " + where + " impossible (" + why(e) + ")");
        }
    }

    bool receive(std::string& data, std::string& host, int& port, int ms) override
    {
        const Until until(ms);
        for (;;) {
            sockaddr_in from{};
            socklen_t size = sizeof from;
            const auto n = ::recvfrom(s_, &buffer_[0], static_cast<Size>(buffer_.size()), 0, reinterpret_cast<sockaddr*>(&from), &size);
            if (n >= 0) {
                data.assign(buffer_.data(), static_cast<std::size_t>(n));
                const std::string whole = endpoint(reinterpret_cast<const sockaddr*>(&from), size);
                host = whole.substr(0, whole.rfind(':'));
                port = ntohs(from.sin_port);
                return true;
            }
            const int e = socketError();
            // Un envoi précédent que personne n'écoutait revient ici en erreur (« connexion refusée », ou
            // « réinitialisée » sous Windows) : elle ne dit rien de la réception.
            if (!wouldBlock(e) && e != kRefused && !hungUp(e)) throw Failure("réception UDP impossible (" + why(e) + ")");
            const int left = until.left();
            if (left == 0 || !waitSocket(s_, false, left)) return false;
        }
    }

    void join(const std::string& group, const std::string& via) override { membership(group, via, IP_ADD_MEMBERSHIP, "rejoindre"); }
    void leave(const std::string& group, const std::string& via) override { membership(group, via, IP_DROP_MEMBERSHIP, "quitter"); }
    int port() const override { return port_; }
    std::string name() const override { return "le port UDP " + std::to_string(port_); }

private:
    void membership(const std::string& group, const std::string& via, int option, const char* doing)
    {
        ip_mreq m{};
        if (!parseIPv4(group, m.imr_multiaddr) || (ntohl(m.imr_multiaddr.s_addr) >> 28) != 14)
            throw Failure("« " + group + " » n'est pas une adresse de groupe (de 224.0.0.0 à 239.255.255.255)");
        m.imr_interface = local_;
        if (!via.empty() && !parseIPv4(via, m.imr_interface))
            throw Failure("interface « " + via + " » : l'adresse IPv4 d'une interface de cette machine est attendue (192.168.1.10)");
        if (setsockopt(s_, IPPROTO_IP, option, reinterpret_cast<const char*>(&m), static_cast<socklen_t>(sizeof m)) != 0)
            throw Failure(std::string("impossible de ") + doing + " le groupe " + group + " (" + why(socketError()) + ")");
    }

    // L'adresse d'un destinataire ; la dernière est gardée : on écrit souvent au même.
    sockaddr_in resolve(const std::string& host, int port)
    {
        if (host == lastHost_ && port == lastPort_) return last_;
        sockaddr_in to{};
        to.sin_family = AF_INET;
        to.sin_port = htons(static_cast<uint16_t>(port));
        if (!parseIPv4(host, to.sin_addr)) {
            addrinfo hints{};
            hints.ai_family = AF_INET;
            hints.ai_socktype = SOCK_DGRAM;
            addrinfo* found = nullptr;
            if (host.empty() || getaddrinfo(host.c_str(), nullptr, &hints, &found) != 0 || !found)
                throw Failure("adresse inconnue « " + host + " » (ni une adresse IPv4, ni un nom que le réseau connaît)");
            to.sin_addr = reinterpret_cast<const sockaddr_in*>(found->ai_addr)->sin_addr;
            freeaddrinfo(found);
        }
        lastHost_ = host;
        lastPort_ = port;
        last_ = to;
        return to;
    }

    Socket s_ = kNoSocket;
    int port_ = 0;
    in_addr local_{};
    std::string buffer_;
    std::string lastHost_;
    int lastPort_ = -1;
    sockaddr_in last_{};
};

#if defined(_WIN32)

// --------------------------------------------------------------------------------------------
// Windows : port série, pipes nommés, programmes lancés
// --------------------------------------------------------------------------------------------
//
// Les trois se lisent et s'écrivent de la même façon, par des opérations « overlapped » : lancées, elles
// rendent la main, et un événement dit quand elles ont fini. Lire et écrire ne se gênent donc pas, un
// délai est une attente sur l'événement, et une opération que le délai rattrape reste lancée : l'appel
// suivant la retrouve. Rien n'est annulé en cours de route, donc rien n'est perdu ni envoyé deux fois.

std::wstring widen(const std::string& s)
{
    if (s.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<std::size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

DWORD waitTime(int ms) { return ms < 0 ? INFINITE : static_cast<DWORD>(ms); }

// L'autre bout d'un pipe a fermé.
bool pipeEnded(DWORD e) { return e == ERROR_BROKEN_PIPE || e == ERROR_PIPE_NOT_CONNECTED || e == ERROR_NO_DATA || e == ERROR_HANDLE_EOF; }

// Une opération lancée : sa structure, son événement, son tampon. Le système s'en sert jusqu'à ce qu'elle
// finisse ; ils sont donc alloués à part, pour pouvoir lui être abandonnés si elle ne finit jamais.
struct Pending {
    OVERLAPPED o{};
    HANDLE event = nullptr;
    bool active = false;   // lancée, et pas encore relevée
    char buffer[8192];
};

// Un flux sur un handle pour lire et un pour écrire (le même, pour un port série ou un pipe nommé). Tel
// quel, c'est un pipe ; le port série et le programme lancé y changent ce qui leur est propre.
class OverlappedStream : public Stream {
public:
    // Les handles deviennent ceux du flux : il les ferme, même si sa construction échoue.
    OverlappedStream(HANDLE read, HANDLE write, std::string name) : rh_(read), wh_(write), name_(std::move(name))
    {
        try {
            in_.reset(new Pending);
            out_.reset(new Pending);
            in_->event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
            out_->event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
            if (!in_->event || !out_->event) throw Failure("événement impossible (" + why(GetLastError()) + ")");
        } catch (...) {
            release();
            throw;
        }
    }

    ~OverlappedStream() override
    {
        // Une lecture encore lancée est annulée. Une écriture encore lancée a une seconde pour finir (l'autre
        // bout lit peut-être encore), puis elle est annulée aussi.
        conclude(rh_, in_, 0);
        conclude(wh_, out_, 1000);
        release();
    }

    std::size_t receive(char* data, std::size_t size, int ms, bool& closed) override
    {
        closed = false;
        if (taken_ == got_) {
            if (ended_) {
                closed = true;
                return 0;
            }
            if (!in_->active) launchRead();
            if (in_->active && !collectRead(waitTime(ms))) return 0;
            if (taken_ == got_) {   // rien : la fin, ou une écriture vide de l'autre bout
                closed = ended_;
                return 0;
            }
        }
        const std::size_t n = (std::min)(size, static_cast<std::size_t>(got_ - taken_));
        std::memcpy(data, in_->buffer + taken_, n);
        taken_ += static_cast<DWORD>(n);
        return n;
    }

    // Les octets sont copiés dans le tampon du flux, et leur écriture lancée : elle peut ne pas avoir fini
    // quand send rend la main (flush l'attend). Une écriture précédente doit avoir fini d'abord.
    std::size_t send(const char* data, std::size_t size, int ms) override
    {
        if (wh_ == INVALID_HANDLE_VALUE) throw Failure("l'émission est finie sur " + name_);
        if (size == 0 || !settle(ms)) return 0;
        const std::size_t n = (std::min)(size, sizeof out_->buffer);
        std::memcpy(out_->buffer, data, n);
        wdone_ = 0;
        wsize_ = static_cast<DWORD>(n);
        launchWrite();
        return n;
    }

    bool flush(int ms) override { return wh_ == INVALID_HANDLE_VALUE || settle(ms); }

    std::size_t pending() override
    {
        if (in_->active) collectRead(0);
        return static_cast<std::size_t>(got_ - taken_) + (ended_ ? 0 : waiting());
    }

    void discard() override
    {
        if (in_->active) collectRead(0);
        got_ = taken_ = 0;
        drop();
    }

    // Deux handles : celui d'écriture se ferme, et l'autre bout lit la fin. Un seul : il ne se ferme pas à moitié.
    bool finish() override
    {
        if (wh_ == INVALID_HANDLE_VALUE) return true;
        if (wh_ == rh_) return false;
        try {
            settle(2000);   // ce qui attend a deux secondes pour partir
        } catch (const Failure&) {
            // l'autre bout a déjà fermé : il n'y a plus rien à finir
        }
        conclude(wh_, out_, 0);
        CloseHandle(wh_);
        wh_ = INVALID_HANDLE_VALUE;
        return true;
    }

    std::string name() const override { return name_; }

protected:
    // Les octets arrivés que le système garde encore.
    virtual std::size_t waiting()
    {
        DWORD n = 0;
        return PeekNamedPipe(rh_, nullptr, 0, nullptr, &n, nullptr) ? static_cast<std::size_t>(n) : 0;
    }

    // Jette ce que le système garde encore.
    virtual void drop()
    {
        for (int round = 0; round < 4096 && !ended_ && waiting() > 0; ++round) {
            if (!in_->active) launchRead();
            if (in_->active && !collectRead(100)) return;
            got_ = taken_ = 0;
        }
    }

    // Cette erreur de lecture dit-elle que l'autre bout a fermé ?
    virtual bool readEnded(DWORD e) const { return pipeEnded(e); }

    // Le message d'une opération qui échoue.
    virtual std::string gone(DWORD e) const
    {
        if (pipeEnded(e)) return "l'autre bout a fermé " + name_;
        return name_ + " ne répond plus (" + why(e) + ")";
    }

    HANDLE rh_;
    HANDLE wh_;
    std::string name_;

private:
    // Lance une lecture. Elle peut aboutir tout de suite, rester en cours, ou trouver la fin.
    void launchRead()
    {
        ResetEvent(in_->event);
        in_->o = OVERLAPPED{};
        in_->o.hEvent = in_->event;
        got_ = taken_ = 0;
        DWORD n = 0;
        if (ReadFile(rh_, in_->buffer, sizeof in_->buffer, &n, &in_->o)) {
            got_ = n;
            return;
        }
        const DWORD e = GetLastError();
        if (e == ERROR_IO_PENDING)
            in_->active = true;
        else if (readEnded(e))
            ended_ = true;
        else
            throw Failure(gone(e));
    }

    // Attend au plus wait la lecture en cours ; faux si elle n'a pas abouti.
    bool collectRead(DWORD wait)
    {
        if (WaitForSingleObject(in_->event, wait) != WAIT_OBJECT_0) return false;
        DWORD n = 0;
        const BOOL ok = GetOverlappedResult(rh_, &in_->o, &n, FALSE);
        const DWORD e = ok ? 0 : GetLastError();
        in_->active = false;
        if (ok)
            got_ = n;
        else if (readEnded(e))
            ended_ = true;
        else
            throw Failure(gone(e));
        return true;
    }

    // Lance l'écriture de ce qui reste du tampon.
    void launchWrite()
    {
        ResetEvent(out_->event);
        out_->o = OVERLAPPED{};
        out_->o.hEvent = out_->event;
        DWORD n = 0;
        if (WriteFile(wh_, out_->buffer + wdone_, wsize_ - wdone_, &n, &out_->o)) {
            wrote(n);
            return;
        }
        const DWORD e = GetLastError();
        if (e == ERROR_IO_PENDING) {
            out_->active = true;
            return;
        }
        wdone_ = wsize_ = 0;
        throw Failure(gone(e));
    }

    void wrote(DWORD n)
    {
        if (n == 0) {   // une écriture qui finit sans rien prendre : inutile de la relancer sans fin
            wdone_ = wsize_ = 0;
            throw Failure(name_ + " n'accepte plus rien");
        }
        wdone_ = (std::min)(wsize_, wdone_ + n);
    }

    // Attend au plus ms que le tampon soit parti en entier ; faux s'il en reste.
    bool settle(int ms)
    {
        const Until until(ms);
        while (out_->active || wdone_ < wsize_) {
            if (!out_->active) {
                launchWrite();
                continue;
            }
            if (WaitForSingleObject(out_->event, waitTime(until.left())) != WAIT_OBJECT_0) return false;
            DWORD n = 0;
            const BOOL ok = GetOverlappedResult(wh_, &out_->o, &n, FALSE);
            const DWORD e = ok ? 0 : GetLastError();
            out_->active = false;
            if (!ok) {
                wdone_ = wsize_ = 0;
                throw Failure(gone(e));
            }
            wrote(n);
        }
        return true;
    }

    // Avant de fermer un handle : l'opération encore lancée a grace millisecondes pour finir, puis elle est
    // annulée, et attendue. Un pilote qui ne la rend pas en deux secondes garde ce qu'on lui a confié.
    static void conclude(HANDLE h, std::unique_ptr<Pending>& p, DWORD grace)
    {
        if (!p || !p->active) return;
        if (WaitForSingleObject(p->event, grace) != WAIT_OBJECT_0) {
            CancelIoEx(h, &p->o);
            if (WaitForSingleObject(p->event, 2000) != WAIT_OBJECT_0) {
                (void)p.release();   // abandonné : le système y écrit peut-être encore
                return;
            }
        }
        p->active = false;
    }

    void release()
    {
        if (wh_ != INVALID_HANDLE_VALUE && wh_ != rh_) CloseHandle(wh_);
        if (rh_ != INVALID_HANDLE_VALUE) CloseHandle(rh_);
        rh_ = wh_ = INVALID_HANDLE_VALUE;
        if (in_ && in_->event) CloseHandle(in_->event);
        if (out_ && out_->event) CloseHandle(out_->event);
        in_.reset();
        out_.reset();
    }

    std::unique_ptr<Pending> in_;
    std::unique_ptr<Pending> out_;
    bool ended_ = false;   // l'autre bout a fermé : plus rien à lire
    DWORD got_ = 0;        // ce que la dernière lecture a rapporté
    DWORD taken_ = 0;      // ce qui en a déjà été rendu
    DWORD wsize_ = 0;      // ce que le tampon d'écriture contient
    DWORD wdone_ = 0;      // ce qui en est parti
};

// --- Port série ---

// « COM3 », « \\.\COM12 », ou le nom d'un port virtuel (« CNCA0 ») : des lettres, des chiffres, « _ », « - ».
std::string serialDevice(const std::string& port)
{
    std::string name = port;
    if (name.compare(0, 4, "\\\\.\\") == 0) name.erase(0, 4);
    bool plain = !name.empty() && name.size() <= 64;
    for (const char c : name) plain = plain && (std::isalnum(static_cast<unsigned char>(c)) || c == '_' || c == '-');
    if (!plain) throw Failure("port série attendu : COM1, COM2… (reçu « " + port + " »)");
    return "\\\\.\\" + name;   // la seule forme valable après COM9
}

class SerialStream : public OverlappedStream {
public:
    explicit SerialStream(const SerialSettings& c) : SerialStream(c, open(c)) {}

    bool serial() const override { return true; }

    void setLines(bool dtr, bool rts) override
    {
        bool ok = EscapeCommFunction(rh_, dtr ? SETDTR : CLRDTR) != 0;
        if (!hardware_) ok = EscapeCommFunction(rh_, rts ? SETRTS : CLRRTS) != 0 && ok;
        if (!ok) throw Failure("le port « " + port_ + " » ne laisse pas régler DTR et RTS (" + why(GetLastError()) + ")");
    }

    void lines(bool& cts, bool& dsr, bool& dcd, bool& ri) override
    {
        DWORD status = 0;
        if (!GetCommModemStatus(rh_, &status)) throw Failure("le port « " + port_ + " » ne dit pas l'état de ses lignes");
        cts = (status & MS_CTS_ON) != 0;
        dsr = (status & MS_DSR_ON) != 0;
        dcd = (status & MS_RLSD_ON) != 0;
        ri = (status & MS_RING_ON) != 0;
    }

    void sendBreak(int ms) override
    {
        if (!SetCommBreak(rh_)) throw Failure("le port « " + port_ + " » ne sait pas envoyer de break");
        Sleep(static_cast<DWORD>(ms > 0 ? ms : 1));
        ClearCommBreak(rh_);
    }

protected:
    std::size_t waiting() override
    {
        COMSTAT status{};
        DWORD errors = 0;
        return ClearCommError(rh_, &errors, &status) ? static_cast<std::size_t>(status.cbInQue) : 0;
    }

    void drop() override { PurgeComm(rh_, PURGE_RXCLEAR); }

    // Un port série n'a pas de « fin » : une lecture qui échoue, c'est l'adaptateur qu'on a débranché.
    bool readEnded(DWORD) const override { return false; }

    std::string gone(DWORD e) const override
    {
        return "le port « " + port_ + " » ne répond plus (câble ou adaptateur USB débranché ?) (" + why(e) + ")";
    }

private:
    // Le même handle dans les deux sens.
    SerialStream(const SerialSettings& c, HANDLE h) : OverlappedStream(h, h, describe(c)), port_(c.port), hardware_(c.flow == "rtscts") {}

    static HANDLE open(const SerialSettings& c)
    {
        check(c);
        const std::string path = serialDevice(c.port);
        const HANDLE h = CreateFileA(path.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, nullptr);
        if (h == INVALID_HANDLE_VALUE) {
            const DWORD e = GetLastError();
            if (e == ERROR_FILE_NOT_FOUND) throw Failure("le port « " + c.port + " » n'existe pas (appareil branché ?)");
            if (e == ERROR_ACCESS_DENIED) throw Failure("le port « " + c.port + " » est déjà ouvert par un autre programme");
            throw Failure("ouverture du port « " + c.port + " » impossible (" + why(e) + ")");
        }
        try {
            configure(h, c);
        } catch (...) {
            CloseHandle(h);
            throw;
        }
        return h;
    }

    static void configure(HANDLE h, const SerialSettings& c)
    {
        DCB dcb{};
        dcb.DCBlength = sizeof dcb;
        if (!GetCommState(h, &dcb)) throw Failure("« " + c.port + " » n'est pas un port série");
        dcb.BaudRate = static_cast<DWORD>(c.baud);
        dcb.ByteSize = static_cast<BYTE>(c.bits);
        dcb.StopBits = c.stop == 2 ? TWOSTOPBITS : ONESTOPBIT;
        dcb.Parity = c.parity == "even" ? EVENPARITY : c.parity == "odd" ? ODDPARITY : NOPARITY;
        dcb.fBinary = TRUE;
        dcb.fParity = c.parity != "none" ? TRUE : FALSE;
        const bool hardware = c.flow == "rtscts";
        const bool software = c.flow == "xonxoff";
        dcb.fOutxCtsFlow = hardware ? TRUE : FALSE;
        dcb.fRtsControl = hardware ? RTS_CONTROL_HANDSHAKE : c.rts ? RTS_CONTROL_ENABLE : RTS_CONTROL_DISABLE;
        dcb.fOutxDsrFlow = FALSE;
        dcb.fDsrSensitivity = FALSE;
        dcb.fDtrControl = c.dtr ? DTR_CONTROL_ENABLE : DTR_CONTROL_DISABLE;
        dcb.fOutX = software ? TRUE : FALSE;
        dcb.fInX = software ? TRUE : FALSE;
        dcb.XonChar = 0x11;
        dcb.XoffChar = 0x13;
        dcb.fErrorChar = FALSE;
        dcb.fNull = FALSE;
        dcb.fAbortOnError = FALSE;
        if (!SetCommState(h, &dcb)) throw Failure("le port « " + c.port + " » refuse ces réglages (débit, bits, parité, contrôle de flux)");
        // Une lecture finit dès le premier octet arrivé, avec tout ce qui est là, et sinon reste en cours :
        // la combinaison MAXDWORD, MAXDWORD, durée de la documentation de COMMTIMEOUTS, la durée étant la
        // plus longue permise (49 jours). Une écriture n'a de délai que le nôtre.
        COMMTIMEOUTS t{};
        t.ReadIntervalTimeout = MAXDWORD;
        t.ReadTotalTimeoutMultiplier = MAXDWORD;
        t.ReadTotalTimeoutConstant = MAXDWORD - 1;
        t.WriteTotalTimeoutMultiplier = 0;
        t.WriteTotalTimeoutConstant = 0;
        if (!SetCommTimeouts(h, &t)) throw Failure("le port « " + c.port + " » ne se laisse pas régler");
        SetupComm(h, 1 << 16, 1 << 16);                 // des tampons larges : une lecture retardée ne perd rien
        PurgeComm(h, PURGE_RXCLEAR | PURGE_TXCLEAR);    // partir de tampons vides
    }

    std::string port_;
    bool hardware_;
};

std::vector<std::string> serialPortsNow()
{
    // La liste que tient Windows de ses ports série : HKLM\HARDWARE\DEVICEMAP\SERIALCOMM.
    std::vector<std::string> ports;
    HKEY key = nullptr;
    if (RegOpenKeyExA(HKEY_LOCAL_MACHINE, "HARDWARE\\DEVICEMAP\\SERIALCOMM", 0, KEY_READ, &key) != ERROR_SUCCESS) return ports;
    for (DWORD i = 0;; ++i) {
        char name[256];
        DWORD nameSize = sizeof name;
        BYTE data[256];
        DWORD dataSize = sizeof data;
        DWORD type = 0;
        const LONG rc = RegEnumValueA(key, i, name, &nameSize, nullptr, &type, data, &dataSize);
        if (rc == ERROR_NO_MORE_ITEMS) break;
        if (rc != ERROR_SUCCESS || type != REG_SZ) continue;
        const char* text = reinterpret_cast<const char*>(data);
        const std::string port(text, std::find(text, text + dataSize, '\0'));
        if (!port.empty()) ports.push_back(port);
    }
    RegCloseKey(key);
    return ports;
}

// --- Pipes nommés ---

// « mesures » devient \\.\pipe\mesures ; un nom qui commence par \\ est déjà un chemin de pipe, celui
// d'une autre machine compris (\\poste\pipe\mesures), pour qui ouvre le pipe.
std::wstring pipePath(const std::string& name, bool local)
{
    if (name.empty()) throw Failure("un pipe nommé a un nom");
    if (name.compare(0, 2, "\\\\") != 0) {
        if (name.find_first_of("\\/") != std::string::npos) throw Failure("le nom du pipe « " + name + " » ne contient ni « \\ » ni « / »");
        return widen("\\\\.\\pipe\\" + name);
    }
    // \\machine\pipe\nom
    const std::size_t host = name.find('\\', 2);
    std::string kind = host == std::string::npos ? std::string() : name.substr(host + 1, 5);
    for (char& c : kind) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    if (host == std::string::npos || host == 2 || kind != "pipe\\" || name.size() <= host + 6)
        throw Failure("chemin de pipe attendu : \\\\.\\pipe\\nom (reçu « " + name + " »)");
    if (local && name.compare(0, host, "\\\\.") != 0) throw Failure("un pipe se crée sur cette machine : \\\\.\\pipe\\nom (reçu « " + name + " »)");
    return widen(name);
}

// Le serveur d'un pipe nommé : une instance du pipe attend toujours le prochain client.
class PipeListener : public Listener {
public:
    explicit PipeListener(const std::string& name) : name_(name), path_(pipePath(name, true))
    {
        event_ = CreateEventW(nullptr, TRUE, FALSE, nullptr);
        if (!event_) throw Failure("événement impossible (" + why(GetLastError()) + ")");
        instance_ = create(true);
        if (instance_ == INVALID_HANDLE_VALUE) {
            const DWORD e = GetLastError();
            CloseHandle(event_);
            if (e == ERROR_ACCESS_DENIED || e == ERROR_PIPE_BUSY) throw Failure(pipeName(name_) + " est déjà créé par un autre programme");
            throw Failure("création de " + pipeName(name_) + " impossible (" + why(e) + ")");
        }
        try {
            listen();
        } catch (...) {
            CloseHandle(event_);
            throw;
        }
    }

    ~PipeListener() override
    {
        if (instance_ != INVALID_HANDLE_VALUE) {
            if (connecting_) {
                CancelIoEx(instance_, &connect_);
                WaitForSingleObject(event_, 2000);
            }
            CloseHandle(instance_);
        }
        CloseHandle(event_);
    }

    std::unique_ptr<Stream> accept(int ms) override
    {
        if (instance_ == INVALID_HANDLE_VALUE) {
            instance_ = create(false);
            if (instance_ == INVALID_HANDLE_VALUE) throw Failure(pipeName(name_) + " ne répond plus (" + why(GetLastError()) + ")");
            listen();
        }
        if (connecting_) {
            if (WaitForSingleObject(event_, waitTime(ms)) != WAIT_OBJECT_0) return nullptr;
            DWORD n = 0;
            const BOOL ok = GetOverlappedResult(instance_, &connect_, &n, FALSE);
            const DWORD e = ok ? 0 : GetLastError();
            connecting_ = false;
            if (!ok && !pipeEnded(e)) {   // (un client venu puis reparti est un client : son flux dira « fermé »)
                CloseHandle(instance_);
                instance_ = INVALID_HANDLE_VALUE;
                throw Failure(pipeName(name_) + " ne répond plus (" + why(e) + ")");
            }
        }
        const HANDLE connected = instance_;
        // L'instance suivante attend déjà : le prochain client ne trouve pas porte close.
        instance_ = create(false);
        if (instance_ != INVALID_HANDLE_VALUE) {
            try {
                listen();
            } catch (const Failure&) {
                // l'appel suivant la recréera
            }
        }
        return std::make_unique<OverlappedStream>(connected, connected, pipeName(name_));
    }

    std::string name() const override { return pipeName(name_); }

private:
    // Une instance du pipe : dans les deux sens, en octets, pour cette machine seulement. first : la toute
    // première, qui échoue si un autre programme a déjà créé ce pipe.
    HANDLE create(bool first) const
    {
        return CreateNamedPipeW(path_.c_str(), PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED | (first ? FILE_FLAG_FIRST_PIPE_INSTANCE : 0),
                                PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, PIPE_UNLIMITED_INSTANCES,
                                1 << 16, 1 << 16, 0, nullptr);
    }

    // Met l'instance à l'écoute d'un client : il peut être déjà là.
    void listen()
    {
        ResetEvent(event_);
        connect_ = OVERLAPPED{};
        connect_.hEvent = event_;
        connecting_ = false;
        if (ConnectNamedPipe(instance_, &connect_)) return;
        const DWORD e = GetLastError();
        if (e == ERROR_IO_PENDING) {
            connecting_ = true;
            return;
        }
        if (e == ERROR_PIPE_CONNECTED || e == ERROR_NO_DATA) return;   // un client était déjà là (ou déjà reparti)
        CloseHandle(instance_);
        instance_ = INVALID_HANDLE_VALUE;
        throw Failure(pipeName(name_) + " ne répond plus (" + why(e) + ")");
    }

    std::string name_;
    std::wstring path_;
    HANDLE event_ = nullptr;
    HANDLE instance_ = INVALID_HANDLE_VALUE;
    OVERLAPPED connect_{};
    bool connecting_ = false;
};

std::unique_ptr<Listener> listenPipeNow(const std::string& name) { return std::make_unique<PipeListener>(name); }

std::unique_ptr<Stream> openPipeNow(const std::string& name, int ms)
{
    const std::wstring path = pipePath(name, false);
    const Until until(ms);
    for (;;) {
        // SECURITY_IDENTIFICATION : le serveur apprend qui ouvre le pipe, sans pouvoir agir en son nom.
        const HANDLE h = CreateFileW(path.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING,
                                     FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION, nullptr);
        if (h != INVALID_HANDLE_VALUE) return std::make_unique<OverlappedStream>(h, h, pipeName(name));
        const DWORD e = GetLastError();
        // Pas encore créé, ou toutes ses instances occupées : on attend un peu, et on recommence.
        if (e != ERROR_PIPE_BUSY && e != ERROR_FILE_NOT_FOUND) {
            if (e == ERROR_ACCESS_DENIED) throw Failure("accès refusé à " + pipeName(name) + " (créé par un autre utilisateur ?)");
            throw Failure("ouverture de " + pipeName(name) + " impossible (" + why(e) + ")");
        }
        const int left = until.left();
        if (left == 0) return nullptr;
        const DWORD slice = left < 0 || left > 20 ? 20 : static_cast<DWORD>(left);
        if (e == ERROR_PIPE_BUSY)
            WaitNamedPipeW(path.c_str(), slice);
        else
            Sleep(slice);
    }
}

// --- Programme lancé : ses pipes anonymes ---

// Un seul lancement à la fois : entre la création des pipes et le lancement, un autre programme lancé au
// même moment en hériterait, et les garderait ouverts.
class Spawning {
public:
    Spawning() { EnterCriticalSection(section()); }
    ~Spawning() { LeaveCriticalSection(section()); }
    Spawning(const Spawning&) = delete;
    Spawning& operator=(const Spawning&) = delete;

private:
    static CRITICAL_SECTION* section()
    {
        static CRITICAL_SECTION* const cs = [] {
            auto* created = new CRITICAL_SECTION;
            InitializeCriticalSection(created);
            return created;
        }();
        return cs;
    }
};

// Un pipe anonyme dont notre bout est « overlapped » : CreatePipe ne sait faire que des bouts ordinaires.
// C'est donc un pipe nommé à usage unique, d'un nom que personne d'autre ne porte, comme le système en
// fait lui-même. toChild : nous écrivons, le programme lit. theirs : son bout, ordinaire et héritable.
// À appeler sous le verrou des lancements.
void anonymousPipe(bool toChild, HANDLE& ours, HANDLE& theirs)
{
    static unsigned long serial = 0;
    const std::wstring name = widen("\\\\.\\pipe\\filaire-" + std::to_string(static_cast<unsigned long>(GetCurrentProcessId())) + "-" +
                                    std::to_string(++serial) + "-" + std::to_string(static_cast<unsigned long long>(GetTickCount64())));
    ours = CreateNamedPipeW(name.c_str(), (toChild ? PIPE_ACCESS_OUTBOUND : PIPE_ACCESS_INBOUND) | FILE_FLAG_OVERLAPPED | FILE_FLAG_FIRST_PIPE_INSTANCE,
                            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, 1, 1 << 16, 1 << 16, 0, nullptr);
    if (ours == INVALID_HANDLE_VALUE) throw Failure("pipe impossible (" + why(GetLastError()) + ")");
    SECURITY_ATTRIBUTES sa{};
    sa.nLength = sizeof sa;
    sa.bInheritHandle = TRUE;
    theirs = CreateFileW(name.c_str(), toChild ? GENERIC_READ : GENERIC_WRITE, 0, &sa, OPEN_EXISTING, 0, nullptr);
    if (theirs == INVALID_HANDLE_VALUE) {
        const DWORD e = GetLastError();
        CloseHandle(ours);
        throw Failure("pipe impossible (" + why(e) + ")");
    }
}

class ProcessStream : public OverlappedStream {
public:
    ProcessStream(HANDLE out, HANDLE in, const std::string& name, HANDLE process, HANDLE job)
        : OverlappedStream(out, in, name), process_(process), job_(job)
    {
    }

    ~ProcessStream() override
    {
        // Ses pipes se ferment (~OverlappedStream) : un programme qui lit son entrée y trouve la fin. Il
        // n'est pas arrêté.
        if (job_) CloseHandle(job_);
        CloseHandle(process_);
    }

    bool process() const override { return true; }

    bool exited(int ms, int& code) override
    {
        if (WaitForSingleObject(process_, waitTime(ms)) != WAIT_OBJECT_0) return false;
        DWORD value = 0;
        code = GetExitCodeProcess(process_, &value) ? static_cast<int>(value) : -1;
        return true;
    }

    void terminate() override
    {
        if (job_)
            TerminateJobObject(job_, 1);
        else
            TerminateProcess(process_, 1);
    }

protected:
    std::string gone(DWORD e) const override
    {
        if (pipeEnded(e)) return name_ + " ne lit plus son entrée";
        return name_ + " ne répond plus (" + why(e) + ")";
    }

private:
    HANDLE process_;
    HANDLE job_;   // nul si le système n'a pas voulu du Job
};

// Un argument tel que le programme lancé le retrouvera dans argv : les règles de la bibliothèque C de
// Microsoft et de CommandLineToArgvW, que suivent curl.exe et ssh.exe. Entre guillemets s'il le faut ; une
// suite de « \ » n'est doublée que devant un guillemet, ou à la fin d'un argument mis entre guillemets.
std::wstring quotedArgument(const std::wstring& a)
{
    if (!a.empty() && a.find_first_of(L" \t\n\v\"") == std::wstring::npos) return a;
    std::wstring out = L"\"";
    for (std::size_t i = 0;; ++i) {
        std::size_t slashes = 0;
        while (i < a.size() && a[i] == L'\\') {
            ++i;
            ++slashes;
        }
        if (i == a.size()) {
            out.append(slashes * 2, L'\\');
            break;
        }
        out.append(a[i] == L'"' ? slashes * 2 + 1 : slashes, L'\\');
        out += a[i];
    }
    out += L'"';
    return out;
}

// Deux noms de variables d'environnement : Windows ne distingue pas leur casse.
int compareNames(const std::wstring& a, const std::wstring& b)
{
    return CompareStringOrdinal(a.c_str(), static_cast<int>(a.size()), b.c_str(), static_cast<int>(b.size()), TRUE);
}

// Le bloc d'environnement du programme lancé : celui du nôtre, et les variables ajoutées. Trié par nom,
// comme le système le range.
std::vector<wchar_t> environmentBlock(const std::vector<std::pair<std::string, std::string>>& added)
{
    std::vector<std::pair<std::wstring, std::wstring>> all;
    if (wchar_t* const ours = GetEnvironmentStringsW()) {
        for (const wchar_t* p = ours; *p; p += std::wcslen(p) + 1) {
            const std::wstring entry = p;
            const std::size_t eq = entry.find(L'=', 1);   // « =C:=C:\dossier » : un nom qui commence par « = »
            if (eq != std::wstring::npos) all.emplace_back(entry.substr(0, eq), entry.substr(eq + 1));
        }
        FreeEnvironmentStringsW(ours);
    }
    for (const auto& v : added) {
        const std::wstring name = widen(v.first);
        all.erase(std::remove_if(all.begin(), all.end(), [&](const std::pair<std::wstring, std::wstring>& e) { return compareNames(e.first, name) == CSTR_EQUAL; }),
                  all.end());
        if (!v.second.empty()) all.emplace_back(name, widen(v.second));
    }
    std::stable_sort(all.begin(), all.end(), [](const std::pair<std::wstring, std::wstring>& a, const std::pair<std::wstring, std::wstring>& b) {
        return compareNames(a.first, b.first) == CSTR_LESS_THAN;
    });
    std::vector<wchar_t> block;
    for (const auto& e : all) {
        block.insert(block.end(), e.first.begin(), e.first.end());
        block.push_back(L'=');
        block.insert(block.end(), e.second.begin(), e.second.end());
        block.push_back(L'\0');
    }
    if (all.empty()) block.push_back(L'\0');   // un bloc vide finit lui aussi par deux zéros
    block.push_back(L'\0');
    return block;
}

std::unique_ptr<Stream> startProcessNow(const ProcessSettings& c)
{
    check(c);
    const bool direct = !c.program.empty();
    std::wstring line;
    if (direct) {
        // Le programme et ses arguments, sans interpréteur. Le nom du programme, premier mot de la ligne, est
        // lu jusqu'au guillemet qui le ferme, sans autre règle : il ne peut pas en contenir.
        if (c.program.find('"') != std::string::npos) throw Failure("le nom du programme « " + c.program + " » contient un guillemet");
        std::string end = c.program.size() >= 4 ? c.program.substr(c.program.size() - 4) : std::string();
        for (char& ch : end) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        if (end == ".bat" || end == ".cmd")
            throw Failure("« " + c.program + " » est un fichier de commandes : il se lance par une commande, que lit cmd.exe, et non par des arguments");
        line = L"\"" + widen(c.program) + L"\"";
        for (const std::string& a : c.arguments) line += L" " + quotedArgument(widen(a));
    } else {
        // cmd.exe /d /s /c "commande" : /s fait retirer à cmd le premier et le dernier guillemet, et le reste
        // s'exécute tel quel, comme tapé dans une console. chcp 65001 : ce que cmd et la plupart des programmes
        // écrivent est alors de l'UTF-8, comme pour « Exécuter une commande ».
        wchar_t comspec[MAX_PATH] = L"";
        const DWORD found = GetEnvironmentVariableW(L"ComSpec", comspec, MAX_PATH);
        const std::wstring shell = found > 0 && found < MAX_PATH ? std::wstring(comspec) : std::wstring(L"cmd.exe");
        line = L"\"" + shell + L"\" /d /s /c \"chcp 65001 >nul 2>&1 & " + widen(c.command) + L"\"";
    }
    std::vector<wchar_t> buffer(line.begin(), line.end());
    buffer.push_back(L'\0');
    const std::wstring directory = widen(c.directory);
    std::vector<wchar_t> environment;
    if (!c.environment.empty()) environment = environmentBlock(c.environment);
    const std::wstring errorsPath = widen(c.errorsPath);

    HANDLE inWrite = INVALID_HANDLE_VALUE, inRead = INVALID_HANDLE_VALUE;     // notre écriture -> son entrée
    HANDLE outRead = INVALID_HANDLE_VALUE, outWrite = INVALID_HANDLE_VALUE;   // sa sortie -> notre lecture
    HANDLE errors = INVALID_HANDLE_VALUE;                                     // sa sortie d'erreur, si elle va dans un fichier
    PROCESS_INFORMATION pi{};
    HANDLE job = nullptr;
    {
        const Spawning lock;
        anonymousPipe(true, inWrite, inRead);
        try {
            anonymousPipe(false, outRead, outWrite);
        } catch (...) {
            CloseHandle(inWrite);
            CloseHandle(inRead);
            throw;
        }
        if (!errorsPath.empty()) {
            SECURITY_ATTRIBUTES sa{};
            sa.nLength = sizeof sa;
            sa.bInheritHandle = TRUE;
            errors = CreateFileW(errorsPath.c_str(), FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, &sa, OPEN_ALWAYS,
                                 FILE_ATTRIBUTE_NORMAL, nullptr);
            if (errors == INVALID_HANDLE_VALUE) {
                const DWORD e = GetLastError();
                for (const HANDLE h : {inWrite, inRead, outRead, outWrite}) CloseHandle(h);
                throw Failure("le fichier « " + c.errorsPath + " » ne s'ouvre pas (" + why(e) + ")");
            }
        }
        STARTUPINFOW si{};
        si.cb = sizeof si;
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdInput = inRead;
        si.hStdOutput = outWrite;
        si.hStdError = errors != INVALID_HANDLE_VALUE ? errors : c.mergeErrors ? outWrite : GetStdHandle(STD_ERROR_HANDLE);
        // Créé suspendu, pour être rattaché à un Job avant d'exécuter quoi que ce soit : arrêter le Job
        // arrête aussi ce que le programme aura lancé.
        const BOOL ok = CreateProcessW(nullptr, buffer.data(), nullptr, nullptr, TRUE, CREATE_SUSPENDED | (environment.empty() ? 0 : CREATE_UNICODE_ENVIRONMENT),
                                       environment.empty() ? nullptr : environment.data(), directory.empty() ? nullptr : directory.c_str(), &si, &pi);
        const DWORD e = ok ? 0 : GetLastError();
        CloseHandle(inRead);     // ses bouts sont à lui : les garder l'empêcherait de voir la fin de son entrée,
        CloseHandle(outWrite);   // et nous celle de sa sortie
        if (errors != INVALID_HANDLE_VALUE) CloseHandle(errors);
        if (!ok) {
            CloseHandle(inWrite);
            CloseHandle(outRead);
            if (e == ERROR_DIRECTORY || (!direct && e == ERROR_PATH_NOT_FOUND && !c.directory.empty()))
                throw Failure("le dossier « " + c.directory + " » ne s'ouvre pas");
            if (direct && (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND))
                throw Missing("le programme « " + c.program + " » est introuvable sur cette machine" +
                              (c.directory.empty() || e != ERROR_PATH_NOT_FOUND ? std::string() : ", ou son dossier de travail « " + c.directory + " »"));
            throw Failure("lancement impossible (" + why(e) + ")");
        }
        job = CreateJobObjectW(nullptr, nullptr);
        if (job && !AssignProcessToJobObject(job, pi.hProcess)) {
            CloseHandle(job);
            job = nullptr;
        }
        ResumeThread(pi.hThread);
        CloseHandle(pi.hThread);
    }
    try {
        return std::make_unique<ProcessStream>(outRead, inWrite, launched(c), pi.hProcess, job);
    } catch (...) {
        // (les pipes sont déjà fermés : le flux s'en charge, même quand sa construction échoue)
        if (job) CloseHandle(job);
        CloseHandle(pi.hProcess);
        throw;
    }
}

#else

// --------------------------------------------------------------------------------------------
// Linux, macOS : port série, pipes nommés, programmes lancés
// --------------------------------------------------------------------------------------------

// Écrire dans un pipe que personne ne lit plus envoie le signal SIGPIPE, qui arrête le programme : il est
// ignoré une fois pour toutes, et l'écriture échoue alors comme une autre (EPIPE).
void ignoreBrokenPipes()
{
    static const bool done = [] {
        ::signal(SIGPIPE, SIG_IGN);
        return true;
    }();
    (void)done;
}

// Un flux sur un descripteur pour lire et un pour écrire : le même pour un port série, deux pipes pour un
// programme lancé.
class FdStream : public Stream {
public:
    FdStream(int rfd, int wfd, std::string name) : rfd_(rfd), wfd_(wfd), name_(std::move(name)) {}

    ~FdStream() override
    {
        if (wfd_ >= 0 && wfd_ != rfd_) ::close(wfd_);
        if (rfd_ >= 0) ::close(rfd_);
    }

    std::size_t receive(char* data, std::size_t size, int ms, bool& closed) override
    {
        closed = false;
        const Until until(ms);
        for (;;) {
            const ssize_t n = ::read(rfd_, data, size);
            if (n > 0) return static_cast<std::size_t>(n);
            if (n == 0) return ended(closed);
            if (errno == EINTR) continue;
            if (errno != EAGAIN && errno != EWOULDBLOCK) throw Failure(gone(errno));
            const int left = until.left();
            if (left == 0 || waitFd(rfd_, POLLIN, left) == 0) return 0;
        }
    }

    std::size_t send(const char* data, std::size_t size, int ms) override
    {
        if (wfd_ < 0) throw Failure("l'émission est finie sur " + name_);
        const Until until(ms);
        for (;;) {
            const ssize_t n = ::write(wfd_, data, size);
            if (n > 0) return static_cast<std::size_t>(n);
            if (n < 0 && errno == EINTR) continue;
            if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
                const int left = until.left();
                if (left == 0 || waitFd(wfd_, POLLOUT, left) == 0) return 0;
                continue;
            }
            throw Failure(gone(n < 0 ? errno : EIO));
        }
    }

    std::size_t pending() override { return readable(rfd_); }

    void discard() override
    {
        char buffer[4096];
        while (::read(rfd_, buffer, sizeof buffer) > 0) {
        }
    }

    std::string name() const override { return name_; }

protected:
    // La lecture rend zéro : l'autre bout a fermé.
    virtual std::size_t ended(bool& closed)
    {
        closed = true;
        return 0;
    }
    virtual std::string gone(int e) const { return name_ + " ne répond plus (" + why(e) + ")"; }

    int rfd_;
    int wfd_;
    std::string name_;
};

// --- Port série ---

// Le débit, dans les constantes de termios : celles que le système connaît.
speed_t speedOf(int baud)
{
    struct Rate {
        int baud;
        speed_t speed;
    };
    static const Rate rates[] = {
        {50, B50}, {75, B75}, {110, B110}, {134, B134}, {150, B150}, {200, B200}, {300, B300}, {600, B600},
        {1200, B1200}, {1800, B1800}, {2400, B2400}, {4800, B4800}, {9600, B9600}, {19200, B19200},
        {38400, B38400}, {57600, B57600}, {115200, B115200}, {230400, B230400},
#ifdef B460800
        {460800, B460800},
#endif
#ifdef B500000
        {500000, B500000},
#endif
#ifdef B576000
        {576000, B576000},
#endif
#ifdef B921600
        {921600, B921600},
#endif
#ifdef B1000000
        {1000000, B1000000},
#endif
#ifdef B1152000
        {1152000, B1152000},
#endif
#ifdef B1500000
        {1500000, B1500000},
#endif
#ifdef B2000000
        {2000000, B2000000},
#endif
#ifdef B2500000
        {2500000, B2500000},
#endif
#ifdef B3000000
        {3000000, B3000000},
#endif
#ifdef B3500000
        {3500000, B3500000},
#endif
#ifdef B4000000
        {4000000, B4000000},
#endif
    };
    for (const Rate& r : rates)
        if (r.baud == baud) return r.speed;
    throw Failure("débit de " + std::to_string(baud) + " bauds inconnu de ce système");
}

class SerialStream : public FdStream {
public:
    explicit SerialStream(const SerialSettings& c) : FdStream(-1, -1, describe(c)), port_(c.port), hardware_(c.flow == "rtscts")
    {
        check(c);
        const int fd = ::open(c.port.c_str(), O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
        if (fd < 0) {
            const int e = errno;
            if (e == ENOENT) throw Failure("le port « " + port_ + " » n'existe pas (appareil branché ?)");
            if (e == EACCES) throw Failure("accès refusé au port « " + port_ + " » (sous Linux : groupe dialout)");
            if (e == EBUSY) throw Failure("le port « " + port_ + " » est occupé");
            throw Failure("ouverture du port « " + port_ + " » impossible (" + why(e) + ")");
        }
        rfd_ = wfd_ = fd;   // fermé par ~FdStream, même si la suite échoue
        if (!::isatty(fd)) throw Failure("« " + port_ + " » n'est pas un port série");
        // À nous seuls, comme sous Windows : un second programme trouve le port occupé. Le verrou vaut entre
        // les programmes qui le demandent ; TIOCEXCL, lui, vaut pour tous, sauf pour l'administrateur.
        if (::flock(fd, LOCK_EX | LOCK_NB) != 0 && (errno == EWOULDBLOCK || errno == EAGAIN))
            throw Failure("le port « " + port_ + " » est occupé");
        ::ioctl(fd, TIOCEXCL);
        termios t{};
        if (::tcgetattr(fd, &t) != 0) throw Failure("le port « " + port_ + " » ne se laisse pas régler");
        ::cfmakeraw(&t);   // des octets tels quels : ni écho, ni traduction des fins de ligne
        const auto flag = [](auto value) { return static_cast<tcflag_t>(value); };
        t.c_cflag |= flag(CLOCAL | CREAD);
        t.c_cflag &= ~flag(CSIZE | PARENB | PARODD | CSTOPB);
        t.c_cflag |= flag(c.bits == 5 ? CS5 : c.bits == 6 ? CS6 : c.bits == 7 ? CS7 : CS8);
        if (c.stop == 2) t.c_cflag |= flag(CSTOPB);
        if (c.parity != "none") t.c_cflag |= flag(PARENB);
        if (c.parity == "odd") t.c_cflag |= flag(PARODD);
#if defined(CRTSCTS)
        if (c.flow == "rtscts")
            t.c_cflag |= flag(CRTSCTS);
        else
            t.c_cflag &= ~flag(CRTSCTS);
#else
        if (c.flow == "rtscts") throw Failure("le contrôle de flux matériel n'est pas pris en charge sur ce système");
#endif
        t.c_iflag &= ~flag(IXON | IXOFF | IXANY);
        if (c.flow == "xonxoff") t.c_iflag |= flag(IXON | IXOFF);
        t.c_cc[VMIN] = 1;   // une lecture sans rien à lire rend EAGAIN : les attentes passent par poll
        t.c_cc[VTIME] = 0;
        const speed_t speed = speedOf(c.baud);
        ::cfsetispeed(&t, speed);
        ::cfsetospeed(&t, speed);
        if (::tcsetattr(fd, TCSANOW, &t) != 0)
            throw Failure("le port « " + port_ + " » refuse ces réglages (débit, bits, parité, contrôle de flux)");
        // DTR et RTS à l'ouverture : un pseudo-terminal n'en a pas, d'où l'absence de contrôle des retours.
        line(c.dtr, TIOCM_DTR);
        if (!hardware_) line(c.rts, TIOCM_RTS);
        ::tcflush(fd, TCIOFLUSH);   // partir de tampons vides
    }

    bool serial() const override { return true; }

    void discard() override { ::tcflush(rfd_, TCIFLUSH); }

    void setLines(bool dtr, bool rts) override
    {
        bool ok = line(dtr, TIOCM_DTR);
        if (!hardware_) ok = line(rts, TIOCM_RTS) && ok;
        if (!ok) throw Failure("le port « " + port_ + " » ne laisse pas régler DTR et RTS");
    }

    // Ce que write a pris attend dans le tampon du système : flush attend qu'il soit sorti.
    bool flush(int ms) override
    {
        const Until until(ms);
        for (;;) {
            int queued = 0;
            if (::ioctl(wfd_, TIOCOUTQ, &queued) != 0 || queued <= 0) return true;
            const int left = until.left();
            if (left == 0) return false;
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }
    }

    void lines(bool& cts, bool& dsr, bool& dcd, bool& ri) override
    {
        int bits = 0;
        if (::ioctl(rfd_, TIOCMGET, &bits) != 0) throw Failure("le port « " + port_ + " » ne dit pas l'état de ses lignes");
        cts = (bits & TIOCM_CTS) != 0;
        dsr = (bits & TIOCM_DSR) != 0;
        dcd = (bits & TIOCM_CAR) != 0;
        ri = (bits & TIOCM_RNG) != 0;
    }

    void sendBreak(int ms) override
    {
        if (::ioctl(rfd_, TIOCSBRK) != 0) throw Failure("le port « " + port_ + " » ne sait pas envoyer de break");
        std::this_thread::sleep_for(std::chrono::milliseconds(ms > 0 ? ms : 1));
        ::ioctl(rfd_, TIOCCBRK);
    }

protected:
    // Un port série n'a pas de « fin » : une lecture qui rend zéro, c'est l'adaptateur qu'on a débranché.
    std::size_t ended(bool&) override { throw Failure(gone(EIO)); }
    std::string gone(int) const override { return "le port « " + port_ + " » ne répond plus (câble ou adaptateur USB débranché ?)"; }

private:
    bool line(bool up, int which) { return ::ioctl(rfd_, static_cast<unsigned long>(up ? TIOCMBIS : TIOCMBIC), &which) == 0; }

    std::string port_;
    bool hardware_;
};

std::vector<std::string> serialPortsNow()
{
    // Les ports série du système : USB-série (ttyUSB, ttyACM), ceux d'une carte (ttyAMA, ttyS réels),
    // Bluetooth (rfcomm), et sous macOS les cu.* ; puis leurs noms stables, /dev/serial/by-id.
    std::vector<std::string> ports;
    const auto list = [&ports](const std::string& dir, bool all) {
        DIR* d = ::opendir(dir.c_str());
        if (!d) return;
        while (const dirent* e = ::readdir(d)) {
            const std::string name = e->d_name;
            if (name == "." || name == "..") continue;
            const auto starts = [&name](const char* prefix) { return name.rfind(prefix, 0) == 0; };
            bool keep = all || starts("ttyUSB") || starts("ttyACM") || starts("ttyAMA") || starts("rfcomm") || starts("cu.");
            if (!all && starts("ttyS")) {
                // Linux annonce des ttyS sans matériel derrière : leur type vaut 0.
                const std::string typeFile = "/sys/class/tty/" + name + "/type";
                if (FILE* f = std::fopen(typeFile.c_str(), "r")) {
                    int type = 0;
                    keep = std::fscanf(f, "%d", &type) == 1 && type != 0;
                    std::fclose(f);
                }
            }
            if (keep) ports.push_back(dir + "/" + name);
        }
        ::closedir(d);
    };
    list("/dev", false);
    list("/dev/serial/by-id", true);
    return ports;
}

// --- Pipes nommés : des sockets locales ---

// « mesures » devient /tmp/mesures ; un nom qui contient « / » est un chemin.
std::string pipePath(const std::string& name)
{
    if (name.empty()) throw Failure("un pipe nommé a un nom");
    const std::string path = name.find('/') != std::string::npos ? name : "/tmp/" + name;
    if (path.size() >= sizeof(sockaddr_un{}.sun_path)) throw Failure("le nom du pipe « " + name + " » est trop long");
    return path;
}

sockaddr_un pipeAddress(const std::string& path)
{
    sockaddr_un a{};
    a.sun_family = AF_UNIX;
    std::memcpy(a.sun_path, path.c_str(), path.size() + 1);
    return a;
}

// Essaie d'ouvrir le pipe tout de suite : le descripteur, ou −1 si aucun serveur n'y répond.
int tryPipe(const std::string& path)
{
    const int fd = ::socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) throw Failure("socket locale impossible (" + why(errno) + ")");
    const sockaddr_un a = pipeAddress(path);
    // Connexion bloquante : elle est immédiate, le serveur est sur la même machine.
    if (::connect(fd, reinterpret_cast<const sockaddr*>(&a), static_cast<socklen_t>(sizeof a)) == 0) return fd;
    const int e = errno;
    ::close(fd);
    if (e == ENOENT || e == ECONNREFUSED || e == EAGAIN || e == EINTR) return -1;
    if (e == EACCES) throw Failure("accès refusé au pipe « " + path + " »");
    throw Failure("ouverture du pipe « " + path + " » impossible (" + why(e) + ")");
}

class PipeListener : public Listener {
public:
    explicit PipeListener(const std::string& name) : name_(name), path_(pipePath(name))
    {
        // Un fichier laissé par un serveur disparu se remplace ; celui d'un serveur en vie, non.
        struct stat st {};
        if (::lstat(path_.c_str(), &st) == 0) {
            if (!S_ISSOCK(st.st_mode)) throw Failure("« " + path_ + " » existe et n'est pas un pipe");
            const int probe = tryPipe(path_);
            if (probe >= 0) {
                ::close(probe);
                throw Failure(pipeName(name_) + " est déjà créé par un autre programme");
            }
            ::unlink(path_.c_str());
        }
        fd_ = ::socket(AF_UNIX, SOCK_STREAM, 0);
        if (fd_ < 0) throw Failure("socket locale impossible (" + why(errno) + ")");
        prepare(fd_);
        const sockaddr_un a = pipeAddress(path_);
        if (::bind(fd_, reinterpret_cast<const sockaddr*>(&a), static_cast<socklen_t>(sizeof a)) != 0 || ::listen(fd_, 16) != 0) {
            const int e = errno;
            ::close(fd_);
            throw Failure("création de " + pipeName(name_) + " impossible (" + why(e) + ")");
        }
    }

    ~PipeListener() override
    {
        ::close(fd_);
        ::unlink(path_.c_str());
    }

    std::unique_ptr<Stream> accept(int ms) override
    {
        const Until until(ms);
        for (;;) {
            const int fd = ::accept(fd_, nullptr, nullptr);
            if (fd >= 0) {
                prepareSocket(fd, false);
                return std::make_unique<SocketStream>(fd, pipeName(name_), false);
            }
            if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR && errno != ECONNABORTED)
                throw Failure(pipeName(name_) + " ne répond plus (" + why(errno) + ")");
            const int left = until.left();
            if (left == 0 || waitFd(fd_, POLLIN, left) == 0) return nullptr;
        }
    }

    std::string name() const override { return pipeName(name_); }

private:
    std::string name_;
    std::string path_;
    int fd_ = -1;
};

std::unique_ptr<Listener> listenPipeNow(const std::string& name) { return std::make_unique<PipeListener>(name); }

std::unique_ptr<Stream> openPipeNow(const std::string& name, int ms)
{
    const std::string path = pipePath(name);
    const Until until(ms);
    for (;;) {
        const int fd = tryPipe(path);
        if (fd >= 0) {
            prepareSocket(fd, false);
            return std::make_unique<SocketStream>(fd, pipeName(name), false);
        }
        const int left = until.left();
        if (left == 0) return nullptr;
        std::this_thread::sleep_for(std::chrono::milliseconds(left < 0 || left > 10 ? 10 : left));
    }
}

// --- Programme lancé : ses pipes anonymes ---

// Un seul lancement à la fois : entre la création des pipes et le lancement, un autre programme lancé au
// même moment en hériterait, et les garderait ouverts.
std::mutex& spawning()
{
    static std::mutex* const m = new std::mutex();
    return *m;
}

// Les programmes lancés dont le flux a été détruit avant leur fin : relevés au lancement suivant, pour
// qu'ils ne restent pas à l'état de « zombies ». Sous le verrou des lancements.
std::vector<pid_t>& orphans()
{
    static std::vector<pid_t>* const pids = new std::vector<pid_t>();
    return *pids;
}

// Un pipe dont les deux bouts se ferment à l'exec, et ne sont ni 0, ni 1, ni 2 : un programme lancé sans
// entrée ni sortie standard verrait sinon ses pipes prendre leur place.
bool cleanPipe(int fds[2])
{
#if defined(__linux__)
    if (::pipe2(fds, O_CLOEXEC) != 0) return false;
#else
    if (::pipe(fds) != 0) return false;
    ::fcntl(fds[0], F_SETFD, FD_CLOEXEC);
    ::fcntl(fds[1], F_SETFD, FD_CLOEXEC);
#endif
    for (int k = 0; k < 2; ++k) {
        if (fds[k] > 2) continue;
        const int up = ::fcntl(fds[k], F_DUPFD_CLOEXEC, 3);
        const int e = errno;
        ::close(fds[k]);
        fds[k] = up;
        if (up < 0) {
            ::close(fds[1 - k]);
            errno = e;
            return false;
        }
    }
    return true;
}

// Une commande simple peut remplacer l'interpréteur (exec) : ni enchaînement, ni groupe, ni affectation
// en tête. « Arrêter le programme » atteint alors la commande elle-même, et non l'interpréteur.
bool simpleCommand(const std::string& command)
{
    if (command.find_first_of("|&;(){}`\n") != std::string::npos) return false;
    std::size_t i = command.find_first_not_of(" \t");
    if (i == std::string::npos) return false;
    const std::size_t start = i;
    while (i < command.size() && (std::isalnum(static_cast<unsigned char>(command[i])) || command[i] == '_')) ++i;
    return !(i > start && i < command.size() && command[i] == '=');   // « VAR=valeur commande »
}

// Le programme à lancer sans interpréteur, cherché comme l'interpréteur cherche une commande : tel quel s'il
// contient un « / », sinon dans les dossiers de PATH.
std::string findProgram(const std::string& program)
{
    if (program.find('/') != std::string::npos) return program;
    const char* const path = ::getenv("PATH");
    const std::string dirs = path ? path : "/usr/local/bin:/usr/bin:/bin";
    for (std::size_t start = 0;;) {
        const std::size_t end = dirs.find(':', start);
        const std::string dir = dirs.substr(start, end == std::string::npos ? std::string::npos : end - start);
        const std::string candidate = (dir.empty() ? std::string(".") : dir) + "/" + program;
        struct stat st {};
        if (::stat(candidate.c_str(), &st) == 0 && S_ISREG(st.st_mode) && ::access(candidate.c_str(), X_OK) == 0) return candidate;
        if (end == std::string::npos) break;
        start = end + 1;
    }
    throw Missing("le programme « " + program + " » est introuvable sur cette machine");
}

// L'environnement du programme lancé : celui du nôtre, et les variables ajoutées.
std::vector<std::string> environmentOf(const std::vector<std::pair<std::string, std::string>>& added)
{
    std::vector<std::string> all;
    for (char** e = environ; e && *e; ++e) all.emplace_back(*e);
    for (const auto& v : added) {
        const std::string start = v.first + "=";
        all.erase(std::remove_if(all.begin(), all.end(), [&](const std::string& e) { return e.compare(0, start.size(), start) == 0; }), all.end());
        if (!v.second.empty()) all.push_back(start + v.second);
    }
    return all;
}

// Un descripteur fermé à la sortie du bloc.
struct Closing {
    int fd = -1;
    ~Closing()
    {
        if (fd >= 0) ::close(fd);
    }
};

class ProcessStream : public FdStream {
public:
    explicit ProcessStream(const ProcessSettings& c) : FdStream(-1, -1, launched(c))
    {
        check(c);
        ignoreBrokenPipes();
        // Tout ce qui alloue est prêt avant fork() : l'enfant d'un programme à plusieurs fils d'exécution ne
        // doit appeler, jusqu'à exec, que des fonctions sûres vis-à-vis des signaux.
        const bool direct = !c.program.empty();
        std::vector<std::string> words;
        std::string target = "/bin/sh";
        if (direct) {
            target = findProgram(c.program);
            words.push_back(c.program);
            words.insert(words.end(), c.arguments.begin(), c.arguments.end());
        } else {
            words = {"sh", "-c", simpleCommand(c.command) ? "exec " + c.command : c.command};
        }
        std::vector<char*> argv;
        for (std::string& w : words) argv.push_back(&w[0]);
        argv.push_back(nullptr);
        std::vector<std::string> variables;
        std::vector<char*> envp;
        if (!c.environment.empty()) {
            variables = environmentOf(c.environment);
            for (std::string& v : variables) envp.push_back(&v[0]);
            envp.push_back(nullptr);
        }
        const char* const directory = c.directory.empty() ? nullptr : c.directory.c_str();
        const bool merge = c.mergeErrors;
        Closing errors;   // sa sortie d'erreur, si elle va dans un fichier
        if (!c.errorsPath.empty()) {
            errors.fd = ::open(c.errorsPath.c_str(), O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600);
            if (errors.fd >= 0 && errors.fd <= 2) {   // jamais à la place d'une entrée ou d'une sortie standard
                const int up = ::fcntl(errors.fd, F_DUPFD_CLOEXEC, 3);
                const int e = errno;
                ::close(errors.fd);
                errors.fd = up;
                errno = e;
            }
            if (errors.fd < 0) throw Failure("le fichier « " + c.errorsPath + " » ne s'ouvre pas (" + why(errno) + ")");
        }

        const std::lock_guard<std::mutex> lock(spawning());
        std::vector<pid_t>& left = orphans();
        left.erase(std::remove_if(left.begin(), left.end(), [](pid_t p) { return ::waitpid(p, nullptr, WNOHANG) != 0; }), left.end());
        int in[2];       // notre écriture -> son entrée
        int out[2];      // sa sortie -> notre lecture
        int status[2];   // reçoit errno si le lancement échoue ; fermé par l'exec s'il réussit
        if (!cleanPipe(in)) throw Failure("pipe impossible (" + why(errno) + ")");
        if (!cleanPipe(out)) {
            const int e = errno;
            ::close(in[0]);
            ::close(in[1]);
            throw Failure("pipe impossible (" + why(e) + ")");
        }
        if (!cleanPipe(status)) {
            const int e = errno;
            for (const int fd : {in[0], in[1], out[0], out[1]}) ::close(fd);
            throw Failure("pipe impossible (" + why(e) + ")");
        }
        const pid_t pid = ::fork();
        if (pid < 0) {
            const int e = errno;
            for (const int fd : {in[0], in[1], out[0], out[1], status[0], status[1]}) ::close(fd);
            throw Failure("lancement impossible (" + why(e) + ")");
        }
        if (pid == 0) {
            ::signal(SIGPIPE, SIG_DFL);   // le programme lancé retrouve le comportement habituel
            int report[2] = {0, 0};       // où le lancement a échoué (1 : son dossier, 2 : le programme), et errno
            if (directory && ::chdir(directory) != 0) {
                report[0] = 1;
                report[1] = errno;
            } else {
                // dup2 fait des copies qui, elles, passent l'exec ; les originaux s'y ferment d'eux-mêmes.
                ::dup2(in[0], 0);
                ::dup2(out[1], 1);
                if (errors.fd >= 0)
                    ::dup2(errors.fd, 2);
                else if (merge)
                    ::dup2(out[1], 2);
                ::execve(target.c_str(), argv.data(), envp.empty() ? environ : envp.data());
                report[0] = 2;
                report[1] = errno;
            }
            const ssize_t ignored = ::write(status[1], report, sizeof report);
            (void)ignored;
            ::_exit(127);
        }
        ::close(in[0]);
        ::close(out[1]);
        ::close(status[1]);
        int report[2] = {0, 0};
        ssize_t n;
        do {
            n = ::read(status[0], report, sizeof report);
        } while (n < 0 && errno == EINTR);
        ::close(status[0]);
        if (n > 0) {
            ::close(in[1]);
            ::close(out[0]);
            ::waitpid(pid, nullptr, 0);
            const int e = report[1];
            if (report[0] == 1) throw Failure("le dossier « " + c.directory + " » ne s'ouvre pas (" + why(e) + ")");
            if (direct && e == ENOENT) throw Missing("le programme « " + c.program + " » est introuvable sur cette machine");
            if (direct && e == EACCES) throw Failure("« " + c.program + " » ne se laisse pas exécuter (ses droits, ou ce n'est pas un programme)");
            if (direct && e == ENOEXEC) throw Failure("« " + c.program + " » n'est pas un programme (un script sans sa première ligne « #! » ?)");
            throw Failure("lancement impossible (" + why(e) + ")");
        }
        prepare(in[1]);
        prepare(out[0]);
        rfd_ = out[0];
        wfd_ = in[1];
        pid_ = pid;
    }

    ~ProcessStream() override
    {
        // Ses pipes se ferment (~FdStream) : un programme qui lit son entrée y trouve la fin. Il n'est pas
        // arrêté : s'il a déjà fini, il est relevé ; sinon il continue sans nous, et sera relevé plus tard.
        if (pid_ <= 0 || reaped_ || ::waitpid(pid_, nullptr, WNOHANG) != 0) return;
        try {
            const std::lock_guard<std::mutex> lock(spawning());
            orphans().push_back(pid_);
        } catch (...) {
            // faute de mémoire, il restera un « zombie » jusqu'à la fin du programme
        }
    }

    bool process() const override { return true; }

    bool finish() override
    {
        if (wfd_ >= 0) ::close(wfd_);
        wfd_ = -1;
        return true;
    }

    bool exited(int ms, int& code) override
    {
        const Until until(ms);
        for (;;) {
            if (!reaped_) {
                int status = 0;
                const pid_t r = ::waitpid(pid_, &status, WNOHANG);
                if (r == pid_) {
                    reaped_ = true;
                    code_ = WIFEXITED(status) ? WEXITSTATUS(status) : WIFSIGNALED(status) ? 128 + WTERMSIG(status) : -1;
                } else if (r < 0 && errno != EINTR) {
                    reaped_ = true;   // relevé par quelqu'un d'autre : son code est perdu
                    code_ = -1;
                }
            }
            if (reaped_) {
                code = code_;
                return true;
            }
            const int left = until.left();
            if (left == 0) return false;
            std::this_thread::sleep_for(std::chrono::milliseconds(left < 0 || left > 5 ? 5 : left));
        }
    }

    void terminate() override
    {
        if (pid_ <= 0 || reaped_) return;
        ::kill(pid_, asked_ ? SIGKILL : SIGTERM);
        asked_ = true;
    }

protected:
    std::string gone(int e) const override
    {
        if (e == EPIPE) return name_ + " ne lit plus son entrée";
        return FdStream::gone(e);
    }

private:
    pid_t pid_ = -1;
    bool reaped_ = false;
    bool asked_ = false;   // SIGTERM déjà envoyé
    int code_ = -1;
};

std::unique_ptr<Stream> startProcessNow(const ProcessSettings& settings) { return std::make_unique<ProcessStream>(settings); }

#endif

}  // namespace

// --------------------------------------------------------------------------------------------
// Ce que le reste du programme voit
// --------------------------------------------------------------------------------------------

void Stream::setLines(bool, bool) { throw Failure(name() + " n'est pas un port série"); }
void Stream::lines(bool&, bool&, bool&, bool&) { throw Failure(name() + " n'est pas un port série"); }
void Stream::sendBreak(int) { throw Failure(name() + " n'est pas un port série"); }
bool Stream::exited(int, int&) { throw Failure(name() + " n'est pas un programme lancé"); }
void Stream::terminate() { throw Failure(name() + " n'est pas un programme lancé"); }

std::unique_ptr<Stream> openSerial(const SerialSettings& settings) { return std::make_unique<SerialStream>(settings); }

std::vector<std::string> serialPorts()
{
    std::vector<std::string> ports = serialPortsNow();
    std::sort(ports.begin(), ports.end(), naturalLess);
    return ports;
}

std::unique_ptr<Stream> connectTcp(const std::string& host, int port, int ms) { return connectTcpNow(host, port, ms); }
std::unique_ptr<Listener> listenTcp(const std::string& address, int port) { return std::make_unique<TcpListener>(address, port); }
std::unique_ptr<Listener> listenPipe(const std::string& name) { return listenPipeNow(name); }
std::unique_ptr<Stream> openPipe(const std::string& name, int ms) { return openPipeNow(name, ms); }
std::unique_ptr<Stream> startProcess(const ProcessSettings& settings) { return startProcessNow(settings); }
std::unique_ptr<Datagrams> openUdp(const UdpSettings& settings) { return std::make_unique<UdpSocket>(settings); }

void finishOnceRead(Stream& stream, std::size_t sent)
{
    if (sent > 32768) {
        const Until until(2000);
        char rest[256];
        bool closed = false;
        while (!closed && until.left() > 0) stream.receive(rest, sizeof rest, until.left(), closed);
    }
    stream.finish();
}

bool waitAny(Listener* listener, const std::vector<Stream*>& streams, std::vector<bool>& ready, int ms)
{
#if defined(_WIN32)
    using Entry = WSAPOLLFD;
    const short wanted = POLLRDNORM;
#else
    using Entry = pollfd;
    const short wanted = POLLIN;
#endif
    ready.assign(streams.size(), false);
    std::vector<Entry> entries;
    std::vector<std::size_t> which;   // le flux de chaque entrée ; le nombre de flux pour l'écoute
    const auto watch = [&](Socket s, std::size_t k) {
        Entry e{};
        e.fd = s;
        e.events = wanted;
        entries.push_back(e);
        which.push_back(k);
    };
    if (listener && listener->socket() != -1) watch(static_cast<Socket>(listener->socket()), streams.size());
    bool sure = false;   // un flux qui n'est pas une connexion : dit prêt, et l'on n'attend pas
    for (std::size_t k = 0; k < streams.size(); ++k) {
        if (!streams[k]) continue;
        if (streams[k]->socket() != -1) {
            watch(static_cast<Socket>(streams[k]->socket()), k);
        } else {
            ready[k] = true;
            sure = true;
        }
    }
    if (entries.empty()) return false;
    const Until until(sure ? 0 : ms);
    for (;;) {
#if defined(_WIN32)
        const int n = WSAPoll(entries.data(), static_cast<ULONG>(entries.size()), until.left());
        if (n < 0) throw Failure("attente impossible (" + why(WSAGetLastError()) + ")");
#else
        const int n = ::poll(entries.data(), static_cast<nfds_t>(entries.size()), until.left());
        if (n < 0 && errno != EINTR) throw Failure("attente impossible (" + why(errno) + ")");
#endif
        if (n > 0) break;
        if (until.left() == 0) return false;
    }
    bool client = false;
    for (std::size_t i = 0; i < entries.size(); ++i) {
        if (entries[i].revents == 0) continue;   // prêt à lire, fermé, ou en échec : la lecture dira lequel
        if (which[i] == streams.size())
            client = true;
        else
            ready[which[i]] = true;
    }
    return client;
}

}  // namespace fl::link
