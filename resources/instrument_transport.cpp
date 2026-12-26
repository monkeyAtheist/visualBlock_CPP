// instrument_transport.cpp — la liaison avec un instrument : port série, TCP, VISA (Filaire 0.30).
// Voir instrument_transport.h. Compilé à part : les en-têtes du système et leurs macros restent ici.
//
// Organisation : une liaison (Link) sait envoyer et recevoir des octets, et jeter ce qui attend ;
// trois sortes de liaisons (SerialLink, TcpLink, VisaLink). La session, au-dessus, découpe ce qui
// arrive en réponses : lignes terminées, ou blocs binaires de la norme IEEE 488.2.
//
// Le délai d'une opération mesure un silence : l'échéance recule à chaque octet échangé. Une longue
// trace qui arrive sans interruption ne dépasse donc pas le délai, un instrument muet si.
#include "instrument_transport.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <exception>
#include <stdexcept>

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
#else
#include <cerrno>
#include <dirent.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <termios.h>
#include <unistd.h>
#endif

namespace fl::instrument {

// Ce que la session (Session::Impl) garde d'une liaison. Hors de l'espace anonyme : un membre de
// Session::Impl ne peut pas être d'un type propre à ce fichier.
namespace detail {

using Clock = std::chrono::steady_clock;

// Une échéance qui recule à chaque échange : le délai mesure le plus long silence.
class Deadline {
public:
    explicit Deadline(int ms) : ms_(ms), end_(Clock::now() + std::chrono::milliseconds(ms)) {}

    void extend() { end_ = Clock::now() + std::chrono::milliseconds(ms_); }

    // Les millisecondes qui restent, au moins une ; Timeout s'il n'en reste plus.
    int left() const
    {
        const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(end_ - Clock::now()).count();
        if (ms <= 0) throw Timeout("délai dépassé (" + std::to_string(ms_) + " ms sans réponse)");
        return static_cast<int>(ms);
    }

private:
    int ms_;
    Clock::time_point end_;
};

// Une liaison ouverte : port série, socket ou session VISA. Se ferme à sa destruction.
class Link {
public:
    virtual ~Link() = default;
    // Envoie une partie des octets, au moins un ; rend leur nombre.
    virtual std::size_t send(const char* data, std::size_t size, const Deadline& deadline) = 0;
    // Reçoit au moins un octet et au plus size ; rend leur nombre. end : VISA signale que le dernier
    // octet reçu termine le message.
    virtual std::size_t receive(char* data, std::size_t size, const Deadline& deadline, bool& end) = 0;
    // Jette ce qui est arrivé et n'a pas été lu, sans attendre.
    virtual void drain() = 0;
    // L'effacement d'appareil : VISA seulement ; ailleurs, drain.
    virtual void clear() { drain(); }
};

}  // namespace detail

namespace {

using detail::Deadline;
using detail::Link;

// Les plus longs messages admis. Une trace d'oscilloscope en texte pèse quelques Mio.
constexpr std::size_t kMaxLine = std::size_t(64) << 20;    // une réponse terminée : 64 Mio
constexpr std::size_t kMaxBlock = std::size_t(64) << 20;   // un bloc binaire : 64 Mio
constexpr std::size_t kMaxBlockPrefix = 64;                 // le texte sauté devant un bloc binaire
constexpr std::size_t kMaxWrite = std::size_t(64) << 20;   // une commande (une forme d'onde envoyée)

std::string lowercase(std::string s)
{
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

bool isTerminator(const std::string& t) { return t.empty() || t == "\n" || t == "\r" || t == "\r\n"; }

// Une ressource VISA de port série : ASRL3::INSTR, COM3 (alias de NI-VISA).
bool isSerialResource(const std::string& address)
{
    const std::string a = lowercase(address);
    return a.rfind("asrl", 0) == 0 || a.rfind("com", 0) == 0;
}

// Les réglages, vérifiés avant d'ouvrir quoi que ce soit.
void check(const Config& c)
{
    const auto refuse = [](const std::string& why) { throw std::runtime_error(why); };
    if (c.type != "serial" && c.type != "tcp" && c.type != "visa")
        refuse("transport inconnu « " + c.type + " » : serial, tcp ou visa");
    if (c.address.empty()) {
        if (c.type == "serial") refuse("port série manquant (COM3, /dev/ttyUSB0…)");
        if (c.type == "tcp") refuse("adresse manquante (192.168.1.20, ou le nom de l'instrument)");
        refuse("ressource VISA manquante (USB0::…::INSTR, GPIB0::12::INSTR…)");
    }
    if (c.address.size() > 255 || c.address.find('\0') != std::string::npos) refuse("adresse incorrecte");
    if (c.timeout < 1 || c.timeout > 600000) refuse("délai hors limites : de 1 ms à 600000 ms (10 minutes)");
    if (!isTerminator(c.tx) || !isTerminator(c.rx)) refuse("terminaison incorrecte : LF, CR, CRLF, ou rien");
    if (c.rx.empty() && c.type != "visa")
        refuse("il faut une terminaison des réponses en série et en TCP : seul VISA connaît la fin d'un message");
    if (c.type == "tcp" && (c.port < 1 || c.port > 65535)) refuse("port TCP hors limites : de 1 à 65535");
    if (c.type == "serial" || (c.type == "visa" && isSerialResource(c.address))) {
        if (c.baud < 50 || c.baud > 4000000) refuse("débit hors limites : de 50 à 4000000 bauds");
        if (c.bits < 5 || c.bits > 8) refuse("bits de données : de 5 à 8");
        if (c.stop != 1 && c.stop != 2) refuse("bits de stop : 1 ou 2");
        if (c.parity != "none" && c.parity != "even" && c.parity != "odd") refuse("parité : none, even ou odd");
        if (c.flow != "none" && c.flow != "rtscts" && c.flow != "xonxoff")
            refuse("contrôle de flux : none, rtscts ou xonxoff");
    }
}

// --------------------------------------------------------------------------------------------
// Sockets
// --------------------------------------------------------------------------------------------

#if defined(_WIN32)
using Socket = SOCKET;
const Socket kNoSocket = INVALID_SOCKET;
int socketError() { return WSAGetLastError(); }
bool wouldBlock(int e) { return e == WSAEWOULDBLOCK || e == WSAEINPROGRESS || e == WSAEINTR; }
void closeSocket(Socket s) { closesocket(s); }

// Winsock démarre une fois, au premier usage ; il s'arrête avec le programme.
void startSockets()
{
    static const bool started = [] {
        WSADATA data{};
        if (WSAStartup(MAKEWORD(2, 2), &data) != 0) throw std::runtime_error("Winsock ne démarre pas");
        return true;
    }();
    (void)started;
}
#else
using Socket = int;
const Socket kNoSocket = -1;
int socketError() { return errno; }
bool wouldBlock(int e) { return e == EAGAIN || e == EWOULDBLOCK || e == EINPROGRESS || e == EINTR; }
void closeSocket(Socket s) { ::close(s); }
void startSockets() {}
#endif

// Attend qu'une socket puisse écrire (writing) ou lire. Timeout à l'échéance ; Broken si le système
// signale une erreur.
void waitSocket(Socket s, bool writing, const Deadline& deadline)
{
    for (;;) {
        const int ms = deadline.left();
#if defined(_WIN32)
        fd_set ready;
        FD_ZERO(&ready);
        FD_SET(s, &ready);
        fd_set failed;   // un échec de connexion, sous Windows, se signale ici
        FD_ZERO(&failed);
        FD_SET(s, &failed);
        timeval tv{};
        tv.tv_sec = ms / 1000;
        tv.tv_usec = (ms % 1000) * 1000;
        const int n = select(0, writing ? nullptr : &ready, writing ? &ready : nullptr, &failed, &tv);
        if (n > 0) return;
        if (n < 0) throw Broken("erreur de la connexion (" + std::to_string(WSAGetLastError()) + ")");
#else
        pollfd p{};
        p.fd = s;
        p.events = static_cast<short>(writing ? POLLOUT : POLLIN);
        const int n = poll(&p, 1, ms);
        if (n > 0) return;   // une erreur ou une fermeture : l'opération qui suit en donnera la cause
        if (n < 0 && errno != EINTR) throw Broken("erreur de la connexion (" + std::string(std::strerror(errno)) + ")");
#endif
        // Rien encore : la boucle laisse deadline.left() lever Timeout à l'échéance.
    }
}

class TcpLink : public Link {
public:
    explicit TcpLink(const Config& c)
    {
        startSockets();
        addrinfo hints{};
        hints.ai_family = AF_UNSPEC;   // IPv4 ou IPv6, selon ce que le nom désigne
        hints.ai_socktype = SOCK_STREAM;
        hints.ai_protocol = IPPROTO_TCP;
        addrinfo* found = nullptr;
        const std::string port = std::to_string(c.port);
        if (getaddrinfo(c.address.c_str(), port.c_str(), &hints, &found) != 0 || !found)
            throw std::runtime_error("adresse inconnue « " + c.address + " » (ni une adresse IP, ni un nom que le réseau connaît)");
        const Deadline deadline(c.timeout);
        std::string why = "connexion refusée (rien n'écoute sur ce port : instrument éteint, ou port faux ?)";
        for (const addrinfo* a = found; a && socket_ == kNoSocket; a = a->ai_next) {
            const Socket s = ::socket(a->ai_family, a->ai_socktype, a->ai_protocol);
            if (s == kNoSocket) continue;
            prepare(s);
            if (connectWithin(s, a, deadline, why))
                socket_ = s;
            else
                closeSocket(s);
        }
        freeaddrinfo(found);
        if (socket_ == kNoSocket) throw std::runtime_error(why);
    }

    ~TcpLink() override
    {
        if (socket_ != kNoSocket) closeSocket(socket_);
    }

    std::size_t send(const char* data, std::size_t size, const Deadline& deadline) override
    {
        const auto chunk = static_cast<int>((std::min)(size, std::size_t(1) << 20));
        for (;;) {
            waitSocket(socket_, true, deadline);
#if defined(MSG_NOSIGNAL)
            const auto n = ::send(socket_, data, static_cast<std::size_t>(chunk), MSG_NOSIGNAL);   // pas de SIGPIPE
#elif defined(_WIN32)
            const auto n = ::send(socket_, data, chunk, 0);
#else
            const auto n = ::send(socket_, data, static_cast<std::size_t>(chunk), 0);
#endif
            if (n > 0) return static_cast<std::size_t>(n);
            if (n < 0 && wouldBlock(socketError())) continue;
            throw Broken("connexion interrompue");
        }
    }

    std::size_t receive(char* data, std::size_t size, const Deadline& deadline, bool&) override
    {
        const auto chunk = static_cast<int>((std::min)(size, std::size_t(1) << 20));
        for (;;) {
            waitSocket(socket_, false, deadline);
#if defined(_WIN32)
            const auto n = ::recv(socket_, data, chunk, 0);
#else
            const auto n = ::recv(socket_, data, static_cast<std::size_t>(chunk), 0);
#endif
            if (n > 0) return static_cast<std::size_t>(n);
            if (n == 0) throw Broken("connexion fermée par l'instrument");
            if (!wouldBlock(socketError())) throw Broken("connexion interrompue");
        }
    }

    void drain() override
    {
        char buffer[4096];
        for (;;) {
#if defined(_WIN32)
            const auto n = ::recv(socket_, buffer, static_cast<int>(sizeof buffer), 0);
#else
            const auto n = ::recv(socket_, buffer, sizeof buffer, 0);
#endif
            if (n > 0) continue;
            if (n == 0) throw Broken("connexion fermée par l'instrument");
            return;   // plus rien qui attende (la socket ne bloque pas)
        }
    }

private:
    // Une socket qui ne bloque pas (les délais sont les nôtres), que les programmes lancés par
    // celui-ci n'héritent pas, et qui envoie chaque commande sans attendre d'en avoir d'autres.
    static void prepare(Socket s)
    {
#if defined(_WIN32)
        u_long on = 1;
        ioctlsocket(s, FIONBIO, &on);
        SetHandleInformation(reinterpret_cast<HANDLE>(s), HANDLE_FLAG_INHERIT, 0);
#else
        fcntl(s, F_SETFL, fcntl(s, F_GETFL) | O_NONBLOCK);
        fcntl(s, F_SETFD, FD_CLOEXEC);
#if defined(SO_NOSIGPIPE)
        int one = 1;
        setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, static_cast<socklen_t>(sizeof one));
#endif
#endif
        int noDelay = 1;   // sans l'algorithme de Nagle : une question courte part aussitôt
        setsockopt(s, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&noDelay), static_cast<socklen_t>(sizeof noDelay));
    }

    // Connecte la socket sans attendre au-delà de l'échéance. false, et la cause dans why, sinon.
    static bool connectWithin(Socket s, const addrinfo* a, const Deadline& deadline, std::string& why)
    {
        if (::connect(s, a->ai_addr, static_cast<socklen_t>(a->ai_addrlen)) == 0) return true;
        if (!wouldBlock(socketError())) return false;   // why garde « connexion refusée »
        try {
            waitSocket(s, true, deadline);
        } catch (const Timeout&) {
            why = "pas de réponse dans le délai (adresse ou port faux, instrument éteint ?)";
            return false;
        } catch (const Broken&) {
            return false;
        }
        int status = 0;
        auto size = static_cast<socklen_t>(sizeof status);
        if (getsockopt(s, SOL_SOCKET, SO_ERROR, reinterpret_cast<char*>(&status), &size) != 0 || status != 0) return false;
        return true;
    }

    Socket socket_ = kNoSocket;
};

// --------------------------------------------------------------------------------------------
// Port série
// --------------------------------------------------------------------------------------------

#if defined(_WIN32)
// COM1 à COM256 : le nom que Windows donne aux ports série.
bool isComName(const std::string& name)
{
    if (name.size() < 4 || name.size() > 6 || lowercase(name.substr(0, 3)) != "com") return false;
    for (std::size_t i = 3; i < name.size(); ++i)
        if (!std::isdigit(static_cast<unsigned char>(name[i]))) return false;
    return name[3] != '0';
}

class SerialLink : public Link {
public:
    explicit SerialLink(const Config& c) : name_(c.address)
    {
        if (!isComName(c.address)) throw std::runtime_error("port série attendu : COM1, COM2… (reçu « " + c.address + " »)");
        const std::string path = "\\\\.\\" + c.address;   // \\.\COM10 : la seule forme valable après COM9
        handle_ = CreateFileA(path.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, 0, nullptr);
        if (handle_ == INVALID_HANDLE_VALUE) {
            const DWORD e = GetLastError();
            if (e == ERROR_FILE_NOT_FOUND) throw std::runtime_error("le port « " + name_ + " » n'existe pas (appareil branché ?)");
            if (e == ERROR_ACCESS_DENIED) throw std::runtime_error("le port « " + name_ + " » est déjà ouvert par un autre programme");
            throw std::runtime_error("ouverture du port « " + name_ + " » impossible (erreur " + std::to_string(e) + ")");
        }
        DCB dcb{};
        dcb.DCBlength = sizeof dcb;
        if (!GetCommState(handle_, &dcb)) fail("le port « " + name_ + " » ne se laisse pas régler");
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
        if (!SetCommState(handle_, &dcb))
            fail("le port « " + name_ + " » refuse ces réglages (débit, bits, parité, contrôle de flux)");
        PurgeComm(handle_, PURGE_RXCLEAR | PURGE_TXCLEAR);   // partir de tampons vides
    }

    ~SerialLink() override
    {
        if (handle_ != INVALID_HANDLE_VALUE) CloseHandle(handle_);
    }

    std::size_t send(const char* data, std::size_t size, const Deadline& deadline) override
    {
        setTimeouts(deadline.left());
        DWORD n = 0;
        if (!WriteFile(handle_, data, static_cast<DWORD>((std::min)(size, std::size_t(1) << 16)), &n, nullptr)) throw Broken(lost());
        if (n == 0) throw Timeout("l'instrument n'accepte pas les données (contrôle de flux ?)");
        return n;
    }

    std::size_t receive(char* data, std::size_t size, const Deadline& deadline, bool&) override
    {
        for (;;) {
            setTimeouts(deadline.left());
            DWORD n = 0;
            if (!ReadFile(handle_, data, static_cast<DWORD>((std::min)(size, std::size_t(1) << 16)), &n, nullptr)) throw Broken(lost());
            if (n > 0) return n;
            // Rien dans le délai donné : la boucle laisse deadline.left() lever Timeout.
        }
    }

    void drain() override { PurgeComm(handle_, PURGE_RXCLEAR); }

private:
    // ReadFile rend ce qui est arrivé dès le premier octet, ou rien au bout de ms (la combinaison
    // MAXDWORD, MAXDWORD, ms de la documentation de COMMTIMEOUTS) ; WriteFile abandonne au bout de ms.
    void setTimeouts(int ms)
    {
        COMMTIMEOUTS t{};
        t.ReadIntervalTimeout = MAXDWORD;
        t.ReadTotalTimeoutMultiplier = MAXDWORD;
        t.ReadTotalTimeoutConstant = static_cast<DWORD>(ms);
        t.WriteTotalTimeoutMultiplier = 0;
        t.WriteTotalTimeoutConstant = static_cast<DWORD>(ms);
        if (!SetCommTimeouts(handle_, &t)) throw Broken(lost());
    }

    std::string lost() const
    {
        return "le port « " + name_ + " » ne répond plus (câble ou adaptateur USB débranché ?) (erreur " +
               std::to_string(GetLastError()) + ")";
    }

    [[noreturn]] void fail(const std::string& why)
    {
        CloseHandle(handle_);
        handle_ = INVALID_HANDLE_VALUE;
        throw std::runtime_error(why);
    }

    std::string name_;
    HANDLE handle_ = INVALID_HANDLE_VALUE;
};
#else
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
    throw std::runtime_error("débit de " + std::to_string(baud) + " bauds inconnu de ce système");
}

// Attend qu'un descripteur puisse écrire (writing) ou lire ; rend les événements que poll a vus.
short waitFd(int fd, bool writing, const Deadline& deadline)
{
    for (;;) {
        pollfd p{};
        p.fd = fd;
        p.events = static_cast<short>(writing ? POLLOUT : POLLIN);
        const int n = poll(&p, 1, deadline.left());
        if (n > 0) return p.revents;
        if (n < 0 && errno != EINTR) throw Broken("erreur du port série (" + std::string(std::strerror(errno)) + ")");
    }
}

class SerialLink : public Link {
public:
    explicit SerialLink(const Config& c) : name_(c.address)
    {
        fd_ = ::open(c.address.c_str(), O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
        if (fd_ < 0) {
            const int e = errno;
            if (e == ENOENT) throw std::runtime_error("le port « " + name_ + " » n'existe pas (appareil branché ?)");
            if (e == EACCES) throw std::runtime_error("accès refusé au port « " + name_ + " » (sous Linux : groupe dialout)");
            if (e == EBUSY) throw std::runtime_error("le port « " + name_ + " » est occupé");
            throw std::runtime_error("ouverture du port « " + name_ + " » impossible (" + std::strerror(e) + ")");
        }
        if (!isatty(fd_)) fail("« " + name_ + " » n'est pas un port série");
        termios t{};
        if (tcgetattr(fd_, &t) != 0) fail("le port « " + name_ + " » ne se laisse pas régler");
        cfmakeraw(&t);   // des octets tels quels : ni écho, ni traduction des fins de ligne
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
        if (c.flow == "rtscts") fail("le contrôle de flux matériel n'est pas pris en charge sur ce système");
#endif
        t.c_iflag &= ~flag(IXON | IXOFF | IXANY);
        if (c.flow == "xonxoff") t.c_iflag |= flag(IXON | IXOFF);
        t.c_cc[VMIN] = 0;   // les attentes passent par poll
        t.c_cc[VTIME] = 0;
        speed_t speed = 0;
        try {
            speed = speedOf(c.baud);
        } catch (const std::exception& e) {
            fail(e.what());
        }
        cfsetispeed(&t, speed);
        cfsetospeed(&t, speed);
        if (tcsetattr(fd_, TCSANOW, &t) != 0)
            fail("le port « " + name_ + " » refuse ces réglages (débit, bits, parité, contrôle de flux)");
        // DTR et RTS : un pseudo-terminal n'en a pas, d'où l'absence de contrôle des retours.
        const auto line = [this](bool up, int which) { ioctl(fd_, static_cast<unsigned long>(up ? TIOCMBIS : TIOCMBIC), &which); };
        line(c.dtr, TIOCM_DTR);
        if (c.flow != "rtscts") line(c.rts, TIOCM_RTS);
        tcflush(fd_, TCIOFLUSH);   // partir de tampons vides
    }

    ~SerialLink() override
    {
        if (fd_ >= 0) ::close(fd_);
    }

    std::size_t send(const char* data, std::size_t size, const Deadline& deadline) override
    {
        for (;;) {
            waitFd(fd_, true, deadline);
            const ssize_t n = ::write(fd_, data, size);
            if (n > 0) return static_cast<std::size_t>(n);
            if (n < 0 && (errno == EAGAIN || errno == EINTR)) continue;
            throw Broken(lost());
        }
    }

    std::size_t receive(char* data, std::size_t size, const Deadline& deadline, bool&) override
    {
        for (;;) {
            const short events = waitFd(fd_, false, deadline);
            const ssize_t n = ::read(fd_, data, size);
            if (n > 0) return static_cast<std::size_t>(n);
            if (n < 0 && errno != EAGAIN && errno != EINTR) throw Broken(lost());
            if (events & (POLLERR | POLLHUP | POLLNVAL)) throw Broken(lost());
        }
    }

    void drain() override { tcflush(fd_, TCIFLUSH); }

private:
    std::string lost() const { return "le port « " + name_ + " » ne répond plus (câble ou adaptateur USB débranché ?)"; }

    [[noreturn]] void fail(const std::string& why)
    {
        ::close(fd_);
        fd_ = -1;
        throw std::runtime_error(why);
    }

    std::string name_;
    int fd_ = -1;
};
#endif

// --------------------------------------------------------------------------------------------
// VISA, chargé à la demande
// --------------------------------------------------------------------------------------------

// Les types de visatype.h : ViSession, ViUInt32 sur 32 bits ; ViStatus signé ; ViAttrState de la
// taille d'un pointeur (64 bits pour un programme 64 bits).
using ViUInt32 = std::uint32_t;
using ViStatus = std::int32_t;
using ViAttrState = std::uintptr_t;

// Les constantes de visa.h dont on se sert.
constexpr ViStatus kViSuccessMaxCount = 0x3FFF0006;                         // VI_SUCCESS_MAX_CNT
constexpr ViStatus kViErrorNotFound = static_cast<ViStatus>(0xBFFF0011u);   // VI_ERROR_RSRC_NFOUND
constexpr ViStatus kViErrorTimeout = static_cast<ViStatus>(0xBFFF0015u);    // VI_ERROR_TMO
constexpr ViStatus kViErrorIo = static_cast<ViStatus>(0xBFFF003Eu);         // VI_ERROR_IO
constexpr ViStatus kViErrorConnLost = static_cast<ViStatus>(0xBFFF00A6u);   // VI_ERROR_CONN_LOST
constexpr ViUInt32 kViAttrTermChar = 0x3FFF0018;      // VI_ATTR_TERMCHAR
constexpr ViUInt32 kViAttrTimeout = 0x3FFF001A;       // VI_ATTR_TMO_VALUE
constexpr ViUInt32 kViAttrTermCharEn = 0x3FFF0038;    // VI_ATTR_TERMCHAR_EN
constexpr ViUInt32 kViAttrAsrlBaud = 0x3FFF0021;      // VI_ATTR_ASRL_BAUD
constexpr ViUInt32 kViAttrAsrlDataBits = 0x3FFF0022;  // VI_ATTR_ASRL_DATA_BITS
constexpr ViUInt32 kViAttrAsrlParity = 0x3FFF0023;    // VI_ATTR_ASRL_PARITY : 0 aucune, 1 impaire, 2 paire
constexpr ViUInt32 kViAttrAsrlStopBits = 0x3FFF0024;  // VI_ATTR_ASRL_STOP_BITS : 10 pour 1, 20 pour 2
constexpr ViUInt32 kViAttrAsrlFlow = 0x3FFF0025;      // VI_ATTR_ASRL_FLOW_CNTRL : 0, 1 XON/XOFF, 2 RTS/CTS
constexpr ViUInt32 kViAttrAsrlDtr = 0x3FFF00B1;       // VI_ATTR_ASRL_DTR_STATE : 1 levée, 0 baissée
constexpr ViUInt32 kViAttrAsrlEndIn = 0x3FFF00B3;     // VI_ATTR_ASRL_END_IN : 0 rien, 2 la terminaison
constexpr ViUInt32 kViAttrAsrlRts = 0x3FFF00C0;       // VI_ATTR_ASRL_RTS_STATE
constexpr unsigned short kViFlushInput = 4 | 64;      // VI_READ_BUF_DISCARD | VI_IO_IN_BUF_DISCARD

#if defined(_WIN32)
#define FL_VISA_CALL __stdcall
using Library = HMODULE;

// La bibliothèque du système, et elle seule : celle que placent NI-VISA, Keysight IO Libraries ou
// R&S VISA dans System32, jamais un fichier du même nom pris dans le dossier courant.
Library openLibrary()
{
    wchar_t dir[MAX_PATH];
    const UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return nullptr;
    for (const wchar_t* name : {L"\\visa64.dll", L"\\visa32.dll"}) {
        const std::wstring path = std::wstring(dir, n) + name;
        if (Library lib = LoadLibraryW(path.c_str())) return lib;
    }
    return nullptr;
}
void closeLibrary(Library lib) { FreeLibrary(lib); }
// Un pointeur de fonction de GetProcAddress, converti par void (*)() comme le veut GCC.
template <class F>
F symbol(Library lib, const char* name)
{
    return reinterpret_cast<F>(reinterpret_cast<void (*)()>(GetProcAddress(lib, name)));
}
#else
#define FL_VISA_CALL
using Library = void*;

Library openLibrary()
{
    for (const char* name : {"libvisa.so", "libvisa.so.0", "libvisa.so.8", "libvisa.so.7", "libiovisa.so", "librsvisa.so",
                             "/Library/Frameworks/VISA.framework/VISA"}) {
        if (Library lib = dlopen(name, RTLD_NOW | RTLD_LOCAL)) return lib;
    }
    return nullptr;
}
void closeLibrary(Library lib) { dlclose(lib); }
template <class F>
F symbol(Library lib, const char* name)
{
    void* p = dlsym(lib, name);
    F f = nullptr;
    static_assert(sizeof f == sizeof p, "pointeur de fonction et pointeur d'objet de tailles différentes");
    std::memcpy(&f, &p, sizeof f);
    return f;
}
#endif

// La bibliothèque VISA ouverte, et une session de son gestionnaire de ressources.
class Visa {
public:
    Visa()
    {
        lib_ = openLibrary();
        if (!lib_)
            throw std::runtime_error(
                "VISA introuvable : installez NI-VISA (ou Keysight IO Libraries, R&S VISA), de la même architecture "
                "que ce programme (64 bits pour un programme 64 bits)");
        try {
            resolve(viOpenDefaultRM, "viOpenDefaultRM");
            resolve(viOpen, "viOpen");
            resolve(viClose, "viClose");
            resolve(viSetAttribute, "viSetAttribute");
            resolve(viWrite, "viWrite");
            resolve(viRead, "viRead");
            resolve(viFindRsrc, "viFindRsrc");
            resolve(viFindNext, "viFindNext");
            viClear = symbol<decltype(viClear)>(lib_, "viClear");   // les trois dernières sont facultatives
            viFlush = symbol<decltype(viFlush)>(lib_, "viFlush");
            viStatusDesc = symbol<decltype(viStatusDesc)>(lib_, "viStatusDesc");
            check(viOpenDefaultRM(&manager), "viOpenDefaultRM");
        } catch (...) {
            closeLibrary(lib_);
            throw;
        }
    }

    ~Visa()
    {
        if (manager) viClose(manager);   // ferme aussi les sessions ouvertes par ce gestionnaire
        closeLibrary(lib_);
    }

    Visa(const Visa&) = delete;
    Visa& operator=(const Visa&) = delete;

    // Lève une erreur si status en est une : Timeout, Broken, ou std::runtime_error.
    void check(ViStatus status, const char* operation, ViUInt32 session = 0) const
    {
        if (status >= 0) return;
        std::string what = std::string(operation) + " : erreur VISA " + std::to_string(status);
        char text[512] = {};
        if (viStatusDesc && viStatusDesc(session ? session : manager, status, text) >= 0 && text[0]) what += " (" + std::string(text) + ")";
        if (status == kViErrorTimeout) throw Timeout("délai dépassé (" + what + ")");
        if (status == kViErrorConnLost || status == kViErrorIo) throw Broken(what);
        throw std::runtime_error(what);
    }

    // Les fonctions de VISA, sous leurs noms.
    ViUInt32 manager = 0;
    ViStatus(FL_VISA_CALL* viOpenDefaultRM)(ViUInt32*) = nullptr;
    ViStatus(FL_VISA_CALL* viOpen)(ViUInt32, const char*, ViUInt32, ViUInt32, ViUInt32*) = nullptr;
    ViStatus(FL_VISA_CALL* viClose)(ViUInt32) = nullptr;
    ViStatus(FL_VISA_CALL* viSetAttribute)(ViUInt32, ViUInt32, ViAttrState) = nullptr;
    ViStatus(FL_VISA_CALL* viWrite)(ViUInt32, const unsigned char*, ViUInt32, ViUInt32*) = nullptr;
    ViStatus(FL_VISA_CALL* viRead)(ViUInt32, unsigned char*, ViUInt32, ViUInt32*) = nullptr;
    ViStatus(FL_VISA_CALL* viFindRsrc)(ViUInt32, const char*, ViUInt32*, ViUInt32*, char*) = nullptr;
    ViStatus(FL_VISA_CALL* viFindNext)(ViUInt32, char*) = nullptr;
    ViStatus(FL_VISA_CALL* viClear)(ViUInt32) = nullptr;
    ViStatus(FL_VISA_CALL* viFlush)(ViUInt32, unsigned short) = nullptr;
    ViStatus(FL_VISA_CALL* viStatusDesc)(ViUInt32, ViStatus, char*) = nullptr;

private:
    template <class F>
    void resolve(F& f, const char* name)
    {
        f = symbol<F>(lib_, name);
        if (!f) throw std::runtime_error(std::string("la bibliothèque VISA n'a pas la fonction ") + name);
    }

    Library lib_ = nullptr;
};

class VisaLink : public Link {
public:
    explicit VisaLink(const Config& c)
    {
        visa_.check(visa_.viOpen(visa_.manager, c.address.c_str(), 0, static_cast<ViUInt32>(c.timeout), &session_), "viOpen");
        // La terminaison des réponses : VISA s'arrête de lire sur ce caractère. Vide : à la fin de message.
        const auto value = [](unsigned v) { return static_cast<ViAttrState>(v); };
        if (!c.rx.empty()) set(kViAttrTermChar, value(static_cast<unsigned char>(c.rx.back())), "VI_ATTR_TERMCHAR");
        set(kViAttrTermCharEn, value(c.rx.empty() ? 0u : 1u), "VI_ATTR_TERMCHAR_EN");
        if (isSerialResource(c.address)) {
            // Une ressource ASRL : le port série que VISA ouvre, avec les réglages de la session.
            set(kViAttrAsrlBaud, value(static_cast<unsigned>(c.baud)), "VI_ATTR_ASRL_BAUD");
            set(kViAttrAsrlDataBits, value(static_cast<unsigned>(c.bits)), "VI_ATTR_ASRL_DATA_BITS");
            set(kViAttrAsrlParity, value(c.parity == "odd" ? 1u : c.parity == "even" ? 2u : 0u), "VI_ATTR_ASRL_PARITY");
            set(kViAttrAsrlStopBits, value(c.stop == 2 ? 20u : 10u), "VI_ATTR_ASRL_STOP_BITS");
            set(kViAttrAsrlFlow, value(c.flow == "xonxoff" ? 1u : c.flow == "rtscts" ? 2u : 0u), "VI_ATTR_ASRL_FLOW_CNTRL");
            set(kViAttrAsrlEndIn, value(c.rx.empty() ? 0u : 2u), "VI_ATTR_ASRL_END_IN");
            set(kViAttrAsrlDtr, value(c.dtr ? 1u : 0u), "VI_ATTR_ASRL_DTR_STATE");
            if (c.flow != "rtscts") set(kViAttrAsrlRts, value(c.rts ? 1u : 0u), "VI_ATTR_ASRL_RTS_STATE");
        }
    }

    ~VisaLink() override
    {
        if (session_) visa_.viClose(session_);
    }

    std::size_t send(const char* data, std::size_t size, const Deadline& deadline) override
    {
        timeout(deadline);
        ViUInt32 n = 0;
        const auto count = static_cast<ViUInt32>((std::min)(size, std::size_t(1) << 24));
        visa_.check(visa_.viWrite(session_, reinterpret_cast<const unsigned char*>(data), count, &n), "viWrite", session_);
        if (n == 0) throw Timeout("délai dépassé (VISA n'a rien envoyé)");
        return n;
    }

    std::size_t receive(char* data, std::size_t size, const Deadline& deadline, bool& end) override
    {
        timeout(deadline);
        ViUInt32 n = 0;
        const auto count = static_cast<ViUInt32>((std::min)(size, std::size_t(1) << 24));
        const ViStatus status = visa_.viRead(session_, reinterpret_cast<unsigned char*>(data), count, &n);
        // Un délai dépassé après quelques octets : on les garde, l'appel suivant dira la suite.
        if (status == kViErrorTimeout && n > 0) return n;
        visa_.check(status, "viRead", session_);
        if (n == 0) throw Timeout("délai dépassé (VISA n'a rien reçu)");
        end = status != kViSuccessMaxCount;   // le message est fini, sauf si le tampon était plein
        return n;
    }

    void drain() override
    {
        if (visa_.viFlush) visa_.viFlush(session_, kViFlushInput);
    }

    void clear() override
    {
        if (visa_.viClear && visa_.viClear(session_) >= 0) return;
        drain();   // une ressource sans effacement d'appareil (certaines sockets)
    }

private:
    void set(ViUInt32 attribute, ViAttrState value, const char* name)
    {
        visa_.check(visa_.viSetAttribute(session_, attribute, value), name, session_);
    }

    void timeout(const Deadline& deadline) { set(kViAttrTimeout, static_cast<ViAttrState>(deadline.left()), "VI_ATTR_TMO_VALUE"); }

    Visa visa_;
    ViUInt32 session_ = 0;
};

// Une ligne vide : la terminaison seule (ou CR puis LF, quand LF termine les réponses).
bool isEmptyLine(const std::string& line, const std::string& terminator)
{
    return line == terminator || (terminator == "\n" && line == "\r\n");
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

}  // namespace

// --------------------------------------------------------------------------------------------
// Session
// --------------------------------------------------------------------------------------------

struct Session::Impl {
    Config config;
    std::unique_ptr<detail::Link> link;
    std::string pending;         // reçu, pas encore lu
    std::size_t scanned = 0;     // le début de pending, déjà parcouru sans y trouver la terminaison
    bool messageEnd = false;     // VISA a signalé la fin d'un message au dernier octet de pending
    bool stale = false;          // un délai a été dépassé : une réponse en retard peut encore arriver

    // Reçoit d'autres octets. Un délai dépassé rend la suite douteuse : elle sera jetée.
    void receiveMore(detail::Deadline& deadline)
    {
        char buffer[16384];
        bool end = false;
        std::size_t n = 0;
        try {
            n = link->receive(buffer, sizeof buffer, deadline, end);
        } catch (const Timeout&) {
            stale = true;
            throw;
        }
        pending.append(buffer, n);
        messageEnd = end;
        deadline.extend();
    }

    // Attend une réponse en retard, au plus maxMs, et jette ce qui arrive jusqu'à 20 ms de silence.
    void settle(int maxMs)
    {
        const auto end = detail::Clock::now() + std::chrono::milliseconds(maxMs);
        bool received = false;
        char buffer[4096];
        for (;;) {
            const auto left = std::chrono::duration_cast<std::chrono::milliseconds>(end - detail::Clock::now()).count();
            if (left <= 0) return;
            const int wait = received ? 20 : static_cast<int>(left);
            bool last = false;
            try {
                const detail::Deadline quiet(wait);
                link->receive(buffer, sizeof buffer, quiet, last);
                received = true;
            } catch (const Timeout&) {
                return;   // rien n'est venu, ou plus rien après la réponse en retard
            }
        }
    }

    // Retire n octets du début de ce qui attend.
    void consume(std::size_t n)
    {
        pending.erase(0, n);
        scanned = 0;
        if (pending.empty()) messageEnd = false;
    }
};

std::string describe(const Config& c)
{
    if (c.type != "tcp") return c.address;
    const bool ipv6 = c.address.find(':') != std::string::npos;
    return (ipv6 ? "[" + c.address + "]" : c.address) + ":" + std::to_string(c.port);
}

Session::Session(const Config& config) : p_(std::make_unique<Impl>())
{
    check(config);
    p_->config = config;
    if (config.type == "serial")
        p_->link = std::make_unique<SerialLink>(config);
    else if (config.type == "tcp")
        p_->link = std::make_unique<TcpLink>(config);
    else
        p_->link = std::make_unique<VisaLink>(config);
}

Session::~Session() = default;

const Config& Session::config() const { return p_->config; }

void Session::write(const std::string& bytes)
{
    Impl& s = *p_;
    if (bytes.empty()) throw std::runtime_error("commande vide");
    if (bytes.size() > kMaxWrite) throw std::runtime_error("commande trop longue (64 Mio au plus)");
    if (s.stale) {
        // Un délai a été dépassé : la réponse en retard d'une question passée ne doit pas passer pour
        // celle de la suivante. Ce qui attend est jeté ; puis ce qui arrive encore, pendant au plus le
        // délai de la session : une réponse plus tardive encore serait prise pour la suivante.
        discardInput();
        s.settle(s.config.timeout);
        s.stale = false;
    }
    Deadline deadline(s.config.timeout);
    for (std::size_t done = 0; done < bytes.size();) {
        done += s.link->send(bytes.data() + done, bytes.size() - done, deadline);
        deadline.extend();
    }
}

std::string Session::readLine(bool keepEmpty)
{
    Impl& s = *p_;
    const std::string& terminator = s.config.rx;
    Deadline deadline(s.config.timeout);
    for (;;) {
        if (!terminator.empty()) {
            // La terminaison peut chevaucher la fin de ce qui a déjà été parcouru.
            const std::size_t from = s.scanned >= terminator.size() ? s.scanned - terminator.size() + 1 : 0;
            const std::size_t at = s.pending.find(terminator, from);
            if (at != std::string::npos) {
                std::string line = s.pending.substr(0, at + terminator.size());
                s.consume(at + terminator.size());
                if (s.config.skipEmpty && !keepEmpty && isEmptyLine(line, terminator)) continue;
                return line;
            }
            s.scanned = s.pending.size();
        } else if (s.messageEnd) {
            // Sans terminaison (VISA) : le message entier, tel que VISA l'a délimité.
            std::string line;
            line.swap(s.pending);
            s.consume(0);
            return line;
        }
        if (s.pending.size() >= kMaxLine) {
            s.stale = true;
            throw std::runtime_error("réponse trop longue (64 Mio), ou sans la terminaison attendue");
        }
        s.receiveMore(deadline);
    }
}

std::string Session::readBlock()
{
    Impl& s = *p_;
    Deadline deadline(s.config.timeout);
    // L'en-tête : « # » et un chiffre, après d'éventuels blancs (une ligne vide d'acquittement) et
    // un court préfixe de texte sur la même ligne, sauté : « DAT2,#9… », « C1:WF DAT2,#9… », ce
    // que renvoient les oscilloscopes qui répètent la commande en tête de leur réponse.
    std::size_t start = 0;
    for (;;) {
        start = s.pending.find_first_not_of(" \t\r\n");
        if (start == std::string::npos) {
            s.consume(s.pending.size());
            s.receiveMore(deadline);
            continue;
        }
        std::size_t i = start;
        bool refused = false;
        for (; i < s.pending.size(); ++i) {
            const auto c = static_cast<unsigned char>(s.pending[i]);
            if (c == '#') {
                refused = i + 1 < s.pending.size() && !std::isdigit(static_cast<unsigned char>(s.pending[i + 1]));
                break;
            }
            if (c < 32 || i - start >= kMaxBlockPrefix) {
                refused = true;
                break;
            }
        }
        if (!refused && i + 1 < s.pending.size()) {
            start = i;   // « # » et son chiffre
            break;
        }
        if (refused || s.messageEnd) {   // une réponse en texte, pas un bloc
            s.stale = true;
            std::string seen = s.pending.substr(start, 12);
            for (char& c : seen)
                if (static_cast<unsigned char>(c) < 32) c = ' ';
            throw std::runtime_error("bloc binaire attendu (« #… »), reçu « " + seen + " »");
        }
        s.receiveMore(deadline);
    }
    const char digit = s.pending[start + 1];
    const auto digits = static_cast<std::size_t>(digit - '0');
    if (digits == 0) {
        // « #0 » : des octets jusqu'à la terminaison, ou jusqu'à la fin de message de VISA.
        s.consume(start + 2);
        std::string data = readLine(true);
        const std::string& t = s.config.rx;
        if (!t.empty() && data.size() >= t.size() && data.compare(data.size() - t.size(), t.size(), t) == 0)
            data.erase(data.size() - t.size());
        return data;
    }
    while (s.pending.size() < start + 2 + digits) s.receiveMore(deadline);
    std::size_t length = 0;
    for (std::size_t i = 0; i < digits; ++i) {
        const char c = s.pending[start + 2 + i];
        if (!std::isdigit(static_cast<unsigned char>(c))) {
            s.stale = true;
            throw std::runtime_error("en-tête de bloc binaire illisible");
        }
        length = length * 10 + static_cast<std::size_t>(c - '0');
    }
    if (length > kMaxBlock) {
        s.stale = true;
        throw std::runtime_error("bloc binaire trop long (" + std::to_string(length) + " octets ; 64 Mio au plus)");
    }
    const std::size_t begin = start + 2 + digits;
    s.pending.reserve(begin + length + 2);
    while (s.pending.size() < begin + length) s.receiveMore(deadline);
    std::string data = s.pending.substr(begin, length);
    s.consume(begin + length);
    // La terminaison qui suit le bloc : déjà là, ou arrivée dans un court instant. Sans elle, rien
    // de grave : certains instruments n'en mettent pas.
    const std::string& t = s.config.rx;
    if (!t.empty() && !s.messageEnd) {
        try {
            Deadline shortly((std::min)(s.config.timeout, 50));
            while (s.pending.size() < t.size() && s.pending.find('\n') == std::string::npos) {
                bool end = false;
                char buffer[64];
                const std::size_t n = s.link->receive(buffer, sizeof buffer, shortly, end);
                s.pending.append(buffer, n);
                s.messageEnd = end;
            }
        } catch (const Timeout&) {
        }
    }
    if (!t.empty() && s.pending.compare(0, t.size(), t) == 0)
        s.consume(t.size());
    else if (t == "\n" && s.pending.compare(0, 2, "\r\n") == 0)
        s.consume(2);
    return data;
}

void Session::discardInput()
{
    Impl& s = *p_;
    s.consume(s.pending.size());
    s.link->drain();
}

void Session::clear()
{
    Impl& s = *p_;
    s.consume(s.pending.size());
    s.link->clear();
}

// --------------------------------------------------------------------------------------------
// Ressources
// --------------------------------------------------------------------------------------------

std::vector<std::string> serialPorts()
{
    std::vector<std::string> ports;
#if defined(_WIN32)
    // La liste que tient Windows de ses ports série : HKLM\HARDWARE\DEVICEMAP\SERIALCOMM.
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
#else
    // Les ports série du système : USB-série (ttyUSB, ttyACM), ceux d'une carte (ttyAMA, ttyS réels),
    // Bluetooth (rfcomm), et sous macOS les cu.* ; puis leurs noms stables, /dev/serial/by-id.
    const auto list = [&ports](const std::string& dir, bool all) {
        DIR* d = opendir(dir.c_str());
        if (!d) return;
        while (const dirent* e = readdir(d)) {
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
        closedir(d);
    };
    list("/dev", false);
    list("/dev/serial/by-id", true);
#endif
    std::sort(ports.begin(), ports.end(), naturalLess);
    return ports;
}

std::vector<std::string> visaResources()
{
    Visa visa;
    ViUInt32 list = 0, count = 0;
    char name[256] = {};   // VI_FIND_BUFLEN
    const ViStatus status = visa.viFindRsrc(visa.manager, "?*", &list, &count, name);
    if (status == kViErrorNotFound) return {};
    visa.check(status, "viFindRsrc");
    std::vector<std::string> resources;
    if (count > 0) resources.emplace_back(name);
    for (ViUInt32 i = 1; i < count && i < 1024; ++i) {
        visa.check(visa.viFindNext(list, name), "viFindNext");
        resources.emplace_back(name);
    }
    if (list) visa.viClose(list);
    return resources;
}

}  // namespace fl::instrument
