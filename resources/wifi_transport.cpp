// wifi_transport.cpp — le Wi-Fi du système (Filaire 0.53). Voir wifi_transport.h.
//
// Sous Linux : nl80211, l'interface du noyau pour le Wi-Fi, par une socket netlink générique ; rien à lier ni à
// installer (ni libnl, ni iw). Lire les réseaux que le système a déjà vus est permis à tous ; en lancer un nouveau
// balayage demande les droits d'administrateur (CAP_NET_ADMIN) : sans eux, scan lit ce qui est déjà là.
// Sous Windows : Native Wifi (wlanapi.dll, cherchée à la demande dans le dossier du système : un Windows Server sans le
// service de réseau local sans fil n'en a pas). Ses structures sont déclarées ici, telles que Windows les remplit.
// Depuis Windows 11 24H2, la liste des réseaux et la connexion demandent l'accès à la localisation.
// Ailleurs : pas de Wi-Fi (Unsupported).
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "wifi_transport.h"

// Windows d'abord : un essai de la branche Windows sous Linux définit _WIN32, et __linux__ le reste.
#if defined(_WIN32)
#define FL_WIFI_NATIVE 1
#elif defined(__linux__)
#define FL_WIFI_NL80211 1
#endif

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#if defined(FL_WIFI_NATIVE)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#elif defined(FL_WIFI_NL80211)
#include <linux/genetlink.h>
#include <linux/netlink.h>
#include <poll.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#endif

namespace fl::wifi {

#if defined(FL_WIFI_NL80211)
// ------------------------------------------------------------------------------------------------------------------
// Linux : nl80211
// ------------------------------------------------------------------------------------------------------------------

namespace {

#ifndef SOL_NETLINK
#define SOL_NETLINK 270
#endif

// Les nombres de nl80211.h, que le noyau garde d'une version à l'autre ; déclarés ici pour ne dépendre d'aucun en-tête.
constexpr std::uint8_t kCmdGetInterface = 5, kCmdNewInterface = 7, kCmdGetStation = 17, kCmdNewStation = 19;
constexpr std::uint8_t kCmdGetScan = 32, kCmdTriggerScan = 33, kCmdNewScanResults = 34, kCmdScanAborted = 35;
constexpr std::uint16_t kAttrIfindex = 3, kAttrIfname = 4, kAttrIftype = 5, kAttrMac = 6, kAttrStaInfo = 21, kAttrBss = 47;
constexpr std::uint32_t kIftypeStation = 2, kIftypeP2pClient = 8;
constexpr std::uint16_t kBssBssid = 1, kBssFrequency = 2, kBssCapability = 5, kBssIes = 6, kBssSignalMbm = 7, kBssStatus = 9;
constexpr std::uint16_t kBssSeenMsAgo = 10, kBssBeaconIes = 11, kBssLastSeenBoottime = 15;
constexpr std::uint32_t kBssAssociated = 1;
constexpr std::uint16_t kStaSignal = 7, kStaTxBitrate = 8;
constexpr std::uint16_t kRateBitrate = 1, kRateBitrate32 = 5;

constexpr int kReplyTimeout = 5000;    // ms : le noyau répond aussitôt
constexpr int kScanTimeout = 10000;    // ms : un balayage de toutes les bandes, canaux DFS compris, prend jusqu'à 8 s

std::string errnoText(int e) { return std::strerror(e); }

std::uint16_t u16At(const std::uint8_t* p)
{
    std::uint16_t v;
    std::memcpy(&v, p, 2);
    return v;
}
std::uint32_t u32At(const std::uint8_t* p)
{
    std::uint32_t v;
    std::memcpy(&v, p, 4);
    return v;
}

// Les attributs d'un message (ou d'un attribut emboîté) : type sans ses drapeaux, valeur, taille. Un attribut qui
// déborde arrête la lecture.
template <typename F>
void forEachAttr(const std::uint8_t* p, std::size_t size, F&& f)
{
    std::size_t at = 0;
    while (size - at >= NLA_HDRLEN) {
        const std::size_t len = u16At(p + at);
        if (len < NLA_HDRLEN || len > size - at) return;
        f(static_cast<std::uint16_t>(u16At(p + at + 2) & NLA_TYPE_MASK), p + at + NLA_HDRLEN, len - NLA_HDRLEN);
        const std::size_t next = NLA_ALIGN(len);
        if (next >= size - at) return;
        at += next;
    }
}

void putAttr(std::string& out, std::uint16_t type, const void* data, std::size_t size)
{
    const std::uint16_t len = static_cast<std::uint16_t>(NLA_HDRLEN + size);
    out.append(reinterpret_cast<const char*>(&len), 2);
    out.append(reinterpret_cast<const char*>(&type), 2);
    out.append(static_cast<const char*>(data), size);
    out.append(NLA_ALIGN(len) - len, '\0');
}
std::string u32Attr(std::uint16_t type, std::uint32_t v)
{
    std::string s;
    putAttr(s, type, &v, 4);
    return s;
}

// Un message reçu : son en-tête netlink, et ce qui le suit.
struct Message {
    std::uint16_t type = 0;
    std::uint16_t flags = 0;
    std::uint32_t seq = 0;
    const std::uint8_t* body = nullptr;
    std::size_t size = 0;
};

template <typename F>
void forEachMessage(const std::vector<std::uint8_t>& dg, F&& f)
{
    std::size_t at = 0;
    while (dg.size() - at >= NLMSG_HDRLEN) {
        nlmsghdr h;
        std::memcpy(&h, dg.data() + at, sizeof h);
        if (h.nlmsg_len < NLMSG_HDRLEN || h.nlmsg_len > dg.size() - at) return;
        f(Message{h.nlmsg_type, h.nlmsg_flags, h.nlmsg_seq, dg.data() + at + NLMSG_HDRLEN, h.nlmsg_len - NLMSG_HDRLEN});
        const std::size_t next = NLMSG_ALIGN(h.nlmsg_len);
        if (next >= dg.size() - at) return;
        at += next;
    }
}

// Ce que porte le message d'erreur (ou d'accusé de réception, l'erreur 0) : −errno.
int errorOf(const Message& m)
{
    if (m.size < 4) return -EPROTO;
    std::int32_t e;
    std::memcpy(&e, m.body, 4);
    return e;
}

using Handler = std::function<void(std::uint8_t cmd, const std::uint8_t* attrs, std::size_t size)>;

// Une socket netlink générique, ouverte pour une opération et refermée après.
class Netlink {
public:
    Netlink()
    {
        fd_ = ::socket(AF_NETLINK, SOCK_RAW | SOCK_CLOEXEC, NETLINK_GENERIC);
        if (fd_ < 0) throw Failure("le Wi-Fi du noyau n'est pas joignable : la socket netlink ne s'ouvre pas (" + errnoText(errno) + ")");
        sockaddr_nl self{};
        self.nl_family = AF_NETLINK;
        if (::bind(fd_, reinterpret_cast<const sockaddr*>(&self), sizeof self) < 0) {
            const int e = errno;
            ::close(fd_);
            fd_ = -1;
            throw Failure("le Wi-Fi du noyau n'est pas joignable : la socket netlink refuse de s'attacher (" + errnoText(e) + ")");
        }
    }
    ~Netlink()
    {
        if (fd_ >= 0) ::close(fd_);
    }
    Netlink(const Netlink&) = delete;
    Netlink& operator=(const Netlink&) = delete;

    // Rejoint un groupe de diffusion (les fins de balayage) ; faux s'il le refuse.
    bool join(std::uint32_t group) { return ::setsockopt(fd_, SOL_NETLINK, NETLINK_ADD_MEMBERSHIP, &group, sizeof group) == 0; }

    // Envoie une requête à une famille ; rend son numéro de séquence.
    std::uint32_t send(std::uint16_t family, std::uint8_t cmd, std::uint8_t version, std::uint16_t flags, const std::string& attrs)
    {
        const std::uint32_t seq = ++seq_;
        std::string msg(NLMSG_HDRLEN + GENL_HDRLEN, '\0');
        msg += attrs;
        nlmsghdr h{};
        h.nlmsg_len = static_cast<std::uint32_t>(msg.size());
        h.nlmsg_type = family;
        h.nlmsg_flags = flags;
        h.nlmsg_seq = seq;
        std::memcpy(&msg[0], &h, sizeof h);
        msg[NLMSG_HDRLEN] = static_cast<char>(cmd);
        msg[NLMSG_HDRLEN + 1] = static_cast<char>(version);
        sockaddr_nl kernel{};
        kernel.nl_family = AF_NETLINK;
        for (;;) {
            const ssize_t n = ::sendto(fd_, msg.data(), msg.size(), 0, reinterpret_cast<const sockaddr*>(&kernel), sizeof kernel);
            if (n == static_cast<ssize_t>(msg.size())) return seq;
            if (n < 0 && errno == EINTR) continue;
            throw Failure("le Wi-Fi du noyau ne reçoit pas la demande (" + errnoText(n < 0 ? errno : EMSGSIZE) + ")");
        }
    }

    // Un datagramme, attendu jusqu'à timeoutMs ; faux au bout de l'attente.
    bool receive(int timeoutMs, std::vector<std::uint8_t>& dg)
    {
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeoutMs);
        for (;;) {
            const auto left = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - std::chrono::steady_clock::now()).count();
            if (left < 0) return false;
            pollfd p{fd_, POLLIN, 0};
            const int r = ::poll(&p, 1, static_cast<int>(left));
            if (r < 0 && errno == EINTR) continue;
            if (r < 0) throw Failure("le Wi-Fi du noyau ne répond plus (" + errnoText(errno) + ")");
            if (r == 0) return false;
            // La taille du datagramme d'abord, pour le lire en entier quelle qu'elle soit.
            const ssize_t size = ::recv(fd_, nullptr, 0, MSG_PEEK | MSG_TRUNC);
            if (size < 0) {
                if (errno == EINTR || errno == EAGAIN) continue;
                if (errno == ENOBUFS) continue;   // des diffusions perdues : la réponse attendue suit
                throw Failure("le Wi-Fi du noyau ne répond plus (" + errnoText(errno) + ")");
            }
            dg.resize(static_cast<std::size_t>(size));
            const ssize_t n = ::recv(fd_, dg.data(), dg.size(), 0);
            if (n < 0) {
                if (errno == EINTR || errno == EAGAIN || errno == ENOBUFS) continue;
                throw Failure("le Wi-Fi du noyau ne répond plus (" + errnoText(errno) + ")");
            }
            dg.resize(static_cast<std::size_t>(n));
            return true;
        }
    }

    // Les réponses à la requête seq, jusqu'à sa fin (l'accusé de réception, la fin d'un dump ou une erreur) : chaque message
    // de la famille passe à onMessage. Rend 0, ou −errno quand le noyau refuse.
    int replies(std::uint32_t seq, const Handler& onMessage)
    {
        std::vector<std::uint8_t> dg;
        for (;;) {
            if (!receive(kReplyTimeout, dg)) throw Failure("le Wi-Fi du noyau (nl80211) ne répond pas");
            bool done = false;
            int result = 0;
            forEachMessage(dg, [&](const Message& m) {
                if (done || m.seq != seq) return;   // une diffusion, ou la réponse d'une requête précédente
                if (m.type == NLMSG_ERROR) {
                    result = errorOf(m);
                    done = true;
                } else if (m.type == NLMSG_DONE) {
                    result = m.size >= 4 ? (std::min)(errorOf(m), 0) : 0;
                    done = true;
                } else if (m.type >= NLMSG_MIN_TYPE && m.size >= GENL_HDRLEN) {
                    onMessage(m.body[0], m.body + GENL_HDRLEN, m.size - GENL_HDRLEN);
                }
            });
            if (done) return result;
        }
    }

private:
    int fd_ = -1;
    std::uint32_t seq_ = 0;
};

const Handler kIgnore = [](std::uint8_t, const std::uint8_t*, std::size_t) {};

// La famille nl80211 : son numéro, et celui de son groupe « scan ». absent : le noyau ne la connaît pas (pas de pilote
// Wi-Fi chargé).
struct Family {
    bool absent = false;
    std::uint16_t id = 0;
    std::uint32_t scanGroup = 0;
};

Family resolve(Netlink& nl)
{
    std::string attrs;
    putAttr(attrs, CTRL_ATTR_FAMILY_NAME, "nl80211", 8);
    const std::uint32_t seq = nl.send(GENL_ID_CTRL, CTRL_CMD_GETFAMILY, 1, NLM_F_REQUEST | NLM_F_ACK, attrs);
    Family f;
    const int e = nl.replies(seq, [&](std::uint8_t cmd, const std::uint8_t* p, std::size_t n) {
        if (cmd != CTRL_CMD_NEWFAMILY) return;
        forEachAttr(p, n, [&](std::uint16_t type, const std::uint8_t* v, std::size_t len) {
            if (type == CTRL_ATTR_FAMILY_ID && len >= 2) f.id = u16At(v);
            if (type != CTRL_ATTR_MCAST_GROUPS) return;
            forEachAttr(v, len, [&](std::uint16_t, const std::uint8_t* g, std::size_t glen) {
                std::string name;
                std::uint32_t id = 0;
                forEachAttr(g, glen, [&](std::uint16_t t, const std::uint8_t* gv, std::size_t gl) {
                    if (t == CTRL_ATTR_MCAST_GRP_NAME) name.assign(reinterpret_cast<const char*>(gv), strnlen(reinterpret_cast<const char*>(gv), gl));
                    if (t == CTRL_ATTR_MCAST_GRP_ID && gl >= 4) id = u32At(gv);
                });
                if (name == "scan") f.scanGroup = id;
            });
        });
    });
    if (e == -ENOENT) {
        f.absent = true;
        return f;
    }
    if (e < 0) throw Failure("le Wi-Fi du noyau (nl80211) ne se trouve pas : " + errnoText(-e));
    if (f.id == 0) throw Failure("le Wi-Fi du noyau (nl80211) ne donne pas son numéro de famille");
    return f;
}

struct Iface {
    std::uint32_t index = 0;
    std::string name;
};

// Les interfaces en mode station (celles qui se connectent à un point d'accès), dans l'ordre du noyau.
std::vector<Iface> stations(Netlink& nl, const Family& f)
{
    const std::uint32_t seq = nl.send(f.id, kCmdGetInterface, 0, NLM_F_REQUEST | NLM_F_DUMP, std::string());
    std::vector<Iface> list;
    const int e = nl.replies(seq, [&](std::uint8_t cmd, const std::uint8_t* p, std::size_t n) {
        if (cmd != kCmdNewInterface) return;
        Iface i;
        bool indexed = false;
        std::uint32_t type = kIftypeStation;
        forEachAttr(p, n, [&](std::uint16_t t, const std::uint8_t* v, std::size_t len) {
            if (t == kAttrIfindex && len >= 4) {
                i.index = u32At(v);
                indexed = true;
            }
            if (t == kAttrIfname) i.name.assign(reinterpret_cast<const char*>(v), strnlen(reinterpret_cast<const char*>(v), len));
            if (t == kAttrIftype && len >= 4) type = u32At(v);
        });
        if (!indexed || i.name.empty() || (type != kIftypeStation && type != kIftypeP2pClient)) return;
        for (const Iface& seen : list)
            if (seen.index == i.index) return;
        list.push_back(i);
    });
    if (e < 0) throw Failure("le Wi-Fi du noyau (nl80211) ne liste pas ses interfaces : " + errnoText(-e));
    return list;
}

Iface chosen(Netlink& nl, const Family& f, const std::string& wanted)
{
    if (f.absent) throw Failure("aucune interface Wi-Fi : le noyau n'a pas nl80211 (pas de carte Wi-Fi, ou pas de pilote pour elle)");
    const std::vector<Iface> list = stations(nl, f);
    if (list.empty()) throw Failure("aucune interface Wi-Fi : le noyau a nl80211, mais aucune interface en mode station (carte retirée ou désactivée ?)");
    std::vector<std::string> names;
    for (const Iface& i : list) names.push_back(i.name);
    return list[pick(names, wanted)];
}

// Un point d'accès d'un dump de balayage, et ce que seul nl80211 dit de lui.
struct Bss {
    Network network;
    std::uint8_t mac[6] = {};
    bool associated = false;
};

double bootSeconds()
{
    timespec t{};
    if (clock_gettime(CLOCK_BOOTTIME, &t) != 0) return -1;
    return static_cast<double>(t.tv_sec) + static_cast<double>(t.tv_nsec) / 1e9;
}

// L'attribut NL80211_ATTR_BSS d'un résultat de balayage ; faux s'il n'a pas de BSSID.
bool parseBss(const std::uint8_t* p, std::size_t n, Bss& b)
{
    bool hasMac = false, hasMbm = false, hasSeen = false, hasBoot = false;
    std::int32_t mbm = 0;
    std::uint32_t frequency = 0, seenMs = 0, status = ~0u;
    std::uint16_t capability = 0;
    std::uint64_t bootNs = 0;
    const std::uint8_t* ies = nullptr;
    std::size_t iesSize = 0;
    const std::uint8_t* beacon = nullptr;
    std::size_t beaconSize = 0;
    forEachAttr(p, n, [&](std::uint16_t t, const std::uint8_t* v, std::size_t len) {
        if (t == kBssBssid && len >= 6) {
            std::memcpy(b.mac, v, 6);
            hasMac = true;
        } else if (t == kBssFrequency && len >= 4) {
            frequency = u32At(v);
        } else if (t == kBssCapability && len >= 2) {
            capability = u16At(v);
        } else if (t == kBssIes) {
            ies = v;
            iesSize = len;
        } else if (t == kBssBeaconIes) {
            beacon = v;
            beaconSize = len;
        } else if (t == kBssSignalMbm && len >= 4) {
            std::memcpy(&mbm, v, 4);
            hasMbm = true;
        } else if (t == kBssStatus && len >= 4) {
            status = u32At(v);
        } else if (t == kBssSeenMsAgo && len >= 4) {
            seenMs = u32At(v);
            hasSeen = true;
        } else if (t == kBssLastSeenBoottime && len >= 8) {
            std::memcpy(&bootNs, v, 8);
            hasBoot = true;
        }
    });
    if (!hasMac) return false;
    Network& net = b.network;
    net.bssid = bssidText(b.mac);
    net.frequency = frequency <= 1000000 ? static_cast<std::int32_t>(frequency) : 0;
    net.channel = channelOf(net.frequency);
    net.band = bandOf(net.frequency);
    net.rssi = hasMbm ? mbm / 100.0 : std::numeric_limits<double>::quiet_NaN();
    const bool privacy = (capability & 0x0010) != 0;
    const std::uint8_t* frame = ies ? ies : beacon;
    const std::size_t frameSize = ies ? iesSize : beaconSize;
    if (frame) {
        ieSsid(frame, frameSize, net.name);
        net.security = ieSecurity(frame, frameSize, privacy);
    } else {
        net.security = privacy ? "WEP" : "ouvert";
    }
    if (hasSeen) {
        net.age = seenMs / 1000.0;
    } else if (hasBoot) {
        const double now = bootSeconds();
        net.age = now >= 0 ? (std::max)(0.0, now - static_cast<double>(bootNs) / 1e9) : 0.0;
    }
    b.associated = status == kBssAssociated;
    return true;
}

std::vector<Bss> scanDump(Netlink& nl, const Family& f, const Iface& i)
{
    const std::uint32_t seq = nl.send(f.id, kCmdGetScan, 0, NLM_F_REQUEST | NLM_F_DUMP, u32Attr(kAttrIfindex, i.index));
    std::vector<Bss> list;
    const int e = nl.replies(seq, [&](std::uint8_t cmd, const std::uint8_t* p, std::size_t n) {
        if (cmd != kCmdNewScanResults) return;
        forEachAttr(p, n, [&](std::uint16_t t, const std::uint8_t* v, std::size_t len) {
            Bss b;
            if (t == kAttrBss && parseBss(v, len, b)) list.push_back(b);
        });
    });
    if (e == -ENETDOWN) throw Failure("l'interface Wi-Fi « " + i.name + " » est éteinte : allumez le Wi-Fi (ou « ip link set " + i.name + " up »)");
    if (e < 0) throw Failure("les réseaux vus par « " + i.name + " » ne se lisent pas : " + errnoText(-e));
    return list;
}

// Un nouveau balayage, attendu jusqu'à sa fin ; faux s'il n'a pas eu lieu (pas les droits) ou s'il n'a pas fini à temps.
bool freshScan(Netlink& nl, const Family& f, const Iface& i)
{
    // Le groupe « scan » d'abord : sa fin y est diffusée, et il ne faut pas la manquer.
    if (f.scanGroup == 0 || !nl.join(f.scanGroup)) return false;
    const std::uint32_t seq = nl.send(f.id, kCmdTriggerScan, 0, NLM_F_REQUEST | NLM_F_ACK, u32Attr(kAttrIfindex, i.index));
    const int e = nl.replies(seq, kIgnore);
    if (e == -EPERM || e == -EACCES) return false;   // pas les droits : les réseaux que le système a vus
    if (e == -ENETDOWN) throw Failure("l'interface Wi-Fi « " + i.name + " » est éteinte : allumez le Wi-Fi (ou « ip link set " + i.name + " up »)");
#ifdef ERFKILL
    if (e == -ERFKILL) throw Failure("le Wi-Fi est coupé (mode avion, ou un interrupteur : rfkill) : « " + i.name + " » ne peut pas balayer");
#endif
    if (e < 0 && e != -EBUSY) throw Failure("le balayage de « " + i.name + " » a échoué : " + errnoText(-e));
    // EBUSY : un balayage du système est en cours ; sa fin vaut la nôtre.
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(kScanTimeout);
    std::vector<std::uint8_t> dg;
    for (;;) {
        const auto left = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - std::chrono::steady_clock::now()).count();
        if (left <= 0 || !nl.receive(static_cast<int>(left), dg)) return false;
        int outcome = 0;   // 1 : fini ; 2 : interrompu
        forEachMessage(dg, [&](const Message& m) {
            if (outcome || m.type != f.id || m.size < GENL_HDRLEN) return;
            const std::uint8_t cmd = m.body[0];
            if (cmd != kCmdNewScanResults && cmd != kCmdScanAborted) return;
            bool ours = false;
            forEachAttr(m.body + GENL_HDRLEN, m.size - GENL_HDRLEN, [&](std::uint16_t t, const std::uint8_t* v, std::size_t len) {
                if (t == kAttrIfindex && len >= 4 && u32At(v) == i.index) ours = true;
            });
            if (ours) outcome = cmd == kCmdNewScanResults ? 1 : 2;
        });
        if (outcome) return outcome == 1;
    }
}

// Le signal et le débit de la station (le point d'accès, vu de l'interface) ; faux si le noyau ne les dit pas.
bool station(Netlink& nl, const Family& f, const Iface& i, const std::uint8_t* mac, double& signal, double& rate)
{
    std::string attrs = u32Attr(kAttrIfindex, i.index);
    putAttr(attrs, kAttrMac, mac, 6);
    const std::uint32_t seq = nl.send(f.id, kCmdGetStation, 0, NLM_F_REQUEST | NLM_F_ACK, attrs);
    bool got = false;
    double r32 = -1, r16 = -1;
    const int e = nl.replies(seq, [&](std::uint8_t cmd, const std::uint8_t* p, std::size_t n) {
        if (cmd != kCmdNewStation) return;
        forEachAttr(p, n, [&](std::uint16_t t, const std::uint8_t* v, std::size_t len) {
            if (t != kAttrStaInfo) return;
            forEachAttr(v, len, [&](std::uint16_t st, const std::uint8_t* sv, std::size_t sl) {
                if (st == kStaSignal && sl >= 1) {
                    signal = static_cast<std::int8_t>(sv[0]);
                    got = true;
                }
                if (st != kStaTxBitrate) return;
                forEachAttr(sv, sl, [&](std::uint16_t rt, const std::uint8_t* rv, std::size_t rl) {
                    if (rt == kRateBitrate32 && rl >= 4) r32 = u32At(rv) / 10.0;
                    if (rt == kRateBitrate && rl >= 2) r16 = u16At(rv) / 10.0;
                });
            });
        });
    });
    if (e < 0) return false;
    rate = r32 >= 0 ? r32 : (r16 >= 0 ? r16 : 0);
    return got;
}

}  // namespace

std::vector<std::string> interfaces()
{
    Netlink nl;
    const Family f = resolve(nl);
    std::vector<std::string> names;
    if (f.absent) return names;
    for (const Iface& i : stations(nl, f)) names.push_back(i.name);
    return names;
}

std::vector<Network> scan(const std::string& interfaceName, bool fresh)
{
    Netlink nl;
    const Family f = resolve(nl);
    const Iface i = chosen(nl, f, interfaceName);
    if (fresh) freshScan(nl, f, i);
    std::vector<Network> list;
    for (Bss& b : scanDump(nl, f, i)) list.push_back(std::move(b.network));
    sortNetworks(list);
    return list;
}

Connection connection(const std::string& interfaceName)
{
    Netlink nl;
    const Family f = resolve(nl);
    const Iface i = chosen(nl, f, interfaceName);
    Connection c;
    for (Bss& b : scanDump(nl, f, i)) {
        if (!b.associated) continue;
        c.connected = true;
        c.network = b.network;
        double signal = 0, rate = 0;
        if (station(nl, f, i, b.mac, signal, rate)) c.network.rssi = signal;
        c.rate = rate;
        break;
    }
    return c;
}

#elif defined(FL_WIFI_NATIVE)
// ------------------------------------------------------------------------------------------------------------------
// Windows : Native Wifi
// ------------------------------------------------------------------------------------------------------------------

namespace {

// Les structures de wlanapi.h, telles que Windows les remplit : un DWORD, un ULONG, un LONG, une énumération ont 32
// bits ; un WCHAR, 16 (char16_t, pour garder la même disposition dans les essais sous Linux).
struct Guid {
    std::uint32_t d1;
    std::uint16_t d2, d3;
    std::uint8_t d4[8];
};

struct InterfaceInfo {             // WLAN_INTERFACE_INFO
    Guid guid;
    char16_t description[256];
    std::int32_t state;
};
struct InterfaceList {             // WLAN_INTERFACE_INFO_LIST
    std::uint32_t count;
    std::uint32_t index;
    InterfaceInfo items[1];
};
struct Ssid {                      // DOT11_SSID
    std::uint32_t length;
    std::uint8_t bytes[32];
};
struct BssEntry {                  // WLAN_BSS_ENTRY
    Ssid ssid;
    std::uint32_t phyId;
    std::uint8_t bssid[6];
    std::int32_t bssType;
    std::int32_t phyType;
    std::int32_t rssi;             // dBm
    std::uint32_t linkQuality;
    std::uint8_t inRegDomain;
    std::uint16_t beaconPeriod;
    alignas(8) std::uint64_t timestamp;
    alignas(8) std::uint64_t hostTimestamp;   // centaines de nanosecondes depuis 1601, comme un FILETIME
    std::uint16_t capability;
    std::uint32_t centerFrequency;            // kHz
    std::uint32_t rateCount;
    std::uint16_t rates[126];
    std::uint32_t ieOffset;                   // depuis le début de l'entrée
    std::uint32_t ieSize;
};
struct BssList {                   // WLAN_BSS_LIST
    std::uint32_t totalSize;
    std::uint32_t count;
    BssEntry entries[1];
};
struct AssociationAttributes {     // WLAN_ASSOCIATION_ATTRIBUTES
    Ssid ssid;
    std::int32_t bssType;
    std::uint8_t bssid[6];
    std::int32_t phyType;
    std::uint32_t phyIndex;
    std::uint32_t signalQuality;   // 0 à 100 : de −100 à −50 dBm
    std::uint32_t rxRate;          // kbit/s
    std::uint32_t txRate;
};
struct SecurityAttributes {        // WLAN_SECURITY_ATTRIBUTES
    std::int32_t enabled;
    std::int32_t oneX;
    std::int32_t auth;             // DOT11_AUTH_ALGORITHM
    std::int32_t cipher;
};
struct ConnectionAttributes {      // WLAN_CONNECTION_ATTRIBUTES
    std::int32_t state;
    std::int32_t mode;
    char16_t profile[256];
    AssociationAttributes association;
    SecurityAttributes security;
};
struct NotificationData {          // WLAN_NOTIFICATION_DATA (L2_NOTIFICATION_DATA)
    std::uint32_t source;
    std::uint32_t code;
    Guid guid;
    std::uint32_t size;
    void* data;
};
static_assert(sizeof(InterfaceInfo) == 532, "WLAN_INTERFACE_INFO");
static_assert(offsetof(InterfaceList, items) == 8, "WLAN_INTERFACE_INFO_LIST");
static_assert(sizeof(BssEntry) == 360 && offsetof(BssEntry, hostTimestamp) == 80 && offsetof(BssEntry, ieOffset) == 352, "WLAN_BSS_ENTRY");
static_assert(offsetof(BssList, entries) == 8, "WLAN_BSS_LIST");
static_assert(sizeof(AssociationAttributes) == 68 && sizeof(ConnectionAttributes) == 604, "WLAN_CONNECTION_ATTRIBUTES");

constexpr std::uint32_t kClientVersion = 2;              // Windows Vista et après
constexpr std::int32_t kStateConnected = 1;              // wlan_interface_state_connected
constexpr std::int32_t kBssAny = 3;                      // dot11_BSS_type_any
constexpr std::int32_t kOpCurrentConnection = 7;         // wlan_intf_opcode_current_connection
constexpr std::int32_t kOpChannel = 8;                   // wlan_intf_opcode_channel_number
constexpr std::int32_t kOpRssi = 0x10000102;             // wlan_intf_opcode_rssi
constexpr std::uint32_t kSourceNone = 0, kSourceAcm = 0x8;
constexpr std::uint32_t kScanComplete = 7, kScanFail = 8;   // wlan_notification_acm_scan_complete, _scan_fail
constexpr std::uint32_t kScanWait = 4500;                // ms : Windows veut qu'un balayage finisse en 4 s

constexpr std::uint32_t kAccessDenied = 5, kNotSupported = 50, kServiceNotActive = 1062, kNotFound = 1168, kInvalidState = 5023;
constexpr std::uint32_t kRadioOff = 0x80342002;          // ERROR_NDIS_DOT11_POWER_STATE_INVALID

using Callback = void(__stdcall*)(NotificationData*, void*);

template <typename F>
F symbol(HMODULE module, const char* name)
{
    return module ? reinterpret_cast<F>(reinterpret_cast<void (*)()>(GetProcAddress(module, name))) : nullptr;
}

HMODULE systemLibrary(const wchar_t* name)
{
    wchar_t dir[MAX_PATH];
    const UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return nullptr;
    std::wstring path(dir, n);
    path += L"\\";
    path += name;
    return LoadLibraryW(path.c_str());
}

// Native Wifi, cherché une fois pour toutes dans wlanapi.dll ; jamais rendu.
struct Api {
    std::uint32_t(__stdcall* open)(std::uint32_t, void*, std::uint32_t*, void**) = nullptr;
    std::uint32_t(__stdcall* close)(void*, void*) = nullptr;
    std::uint32_t(__stdcall* enumerate)(void*, void*, InterfaceList**) = nullptr;
    std::uint32_t(__stdcall* scan)(void*, const Guid*, const Ssid*, const void*, void*) = nullptr;
    std::uint32_t(__stdcall* notify)(void*, std::uint32_t, int, Callback, void*, void*, std::uint32_t*) = nullptr;
    std::uint32_t(__stdcall* bssList)(void*, const Guid*, const Ssid*, std::int32_t, int, void*, BssList**) = nullptr;
    std::uint32_t(__stdcall* query)(void*, const Guid*, std::int32_t, void*, std::uint32_t*, void**, std::int32_t*) = nullptr;
    void(__stdcall* release)(void*) = nullptr;
    bool complete() const { return open && close && enumerate && scan && notify && bssList && query && release; }
};

const Api* loaded()
{
    static const Api* const a = [] {
        Api* r = new Api;
        const HMODULE wlan = systemLibrary(L"wlanapi.dll");
        r->open = symbol<decltype(r->open)>(wlan, "WlanOpenHandle");
        r->close = symbol<decltype(r->close)>(wlan, "WlanCloseHandle");
        r->enumerate = symbol<decltype(r->enumerate)>(wlan, "WlanEnumInterfaces");
        r->scan = symbol<decltype(r->scan)>(wlan, "WlanScan");
        r->notify = symbol<decltype(r->notify)>(wlan, "WlanRegisterNotification");
        r->bssList = symbol<decltype(r->bssList)>(wlan, "WlanGetNetworkBssList");
        r->query = symbol<decltype(r->query)>(wlan, "WlanQueryInterface");
        r->release = symbol<decltype(r->release)>(wlan, "WlanFreeMemory");
        return static_cast<const Api*>(r);
    }();
    return a->complete() ? a : nullptr;
}

const Api& api()
{
    const Api* a = loaded();
    if (!a)
        throw Failure("Native Wifi est absent de ce Windows (wlanapi.dll) : sur Windows Server, ajoutez la fonctionnalité « Service de réseau "
                      "local sans fil »");
    return *a;
}

std::string hex(std::uint32_t code)
{
    char b[16];
    std::snprintf(b, sizeof b, "0x%08X", static_cast<unsigned>(code));
    return b;
}

// Ce que dit un code d'erreur de Native Wifi.
std::string reason(std::uint32_t code, const std::string& what)
{
    switch (code) {
    case kAccessDenied:
        return "Windows refuse l'accès aux réseaux Wi-Fi : activez la localisation (Paramètres > Confidentialité et sécurité > Localisation : "
               "« Services de localisation », puis « Autoriser les applications de bureau à accéder à votre emplacement »)";
    case kNotSupported:
    case kServiceNotActive:
        return "le service « Configuration automatique WLAN » (WlanSvc) ne tourne pas : ce PC n'a pas de Wi-Fi, ou le service est arrêté "
               "(services.msc)";
    case kRadioOff: return "la radio Wi-Fi est coupée (mode avion, ou le Wi-Fi désactivé dans les réglages)";
    case kNotFound: return "l'interface Wi-Fi a disparu (débranchée, ou désactivée)";
    default: return what + " (Native Wifi, code " + hex(code) + ")";
    }
}

// Un texte UTF-16 de Windows (jusqu'au premier zéro) en UTF-8 ; une moitié de paire isolée devient U+FFFD.
std::string utf8(const char16_t* s, std::size_t max)
{
    std::string out;
    std::size_t i = 0;
    while (i < max && s[i]) {
        std::uint32_t c = s[i++];
        if (c >= 0xD800 && c <= 0xDBFF && i < max && s[i] >= 0xDC00 && s[i] <= 0xDFFF)
            c = 0x10000 + ((c - 0xD800) << 10) + (static_cast<std::uint32_t>(s[i++]) - 0xDC00);
        else if (c >= 0xD800 && c <= 0xDFFF)
            c = 0xFFFD;
        if (c < 0x80) {
            out += static_cast<char>(c);
        } else if (c < 0x800) {
            out += static_cast<char>(0xC0 | (c >> 6));
            out += static_cast<char>(0x80 | (c & 0x3F));
        } else if (c < 0x10000) {
            out += static_cast<char>(0xE0 | (c >> 12));
            out += static_cast<char>(0x80 | ((c >> 6) & 0x3F));
            out += static_cast<char>(0x80 | (c & 0x3F));
        } else {
            out += static_cast<char>(0xF0 | (c >> 18));
            out += static_cast<char>(0x80 | ((c >> 12) & 0x3F));
            out += static_cast<char>(0x80 | ((c >> 6) & 0x3F));
            out += static_cast<char>(0x80 | (c & 0x3F));
        }
    }
    return out;
}

// Ce que Native Wifi alloue, rendu par WlanFreeMemory.
template <typename T>
struct Owned {
    const Api& a;
    T* p = nullptr;
    explicit Owned(const Api& api) : a(api) {}
    ~Owned()
    {
        if (p) a.release(p);
    }
    Owned(const Owned&) = delete;
    Owned& operator=(const Owned&) = delete;
};

// Une session de Native Wifi, ouverte pour une opération et refermée après. WlanCloseHandle attend la fin d'une
// notification en cours : ce qu'elle touche doit lui survivre (déclaré avant la session).
class Session {
public:
    explicit Session(const Api& a) : a_(a)
    {
        std::uint32_t negotiated = 0;
        const std::uint32_t r = a_.open(kClientVersion, nullptr, &negotiated, &h_);
        if (r != 0) {
            h_ = nullptr;
            throw Failure(reason(r, "Native Wifi ne s'ouvre pas"));
        }
    }
    ~Session()
    {
        if (h_) a_.close(h_, nullptr);
    }
    Session(const Session&) = delete;
    Session& operator=(const Session&) = delete;
    void* handle() const { return h_; }

private:
    const Api& a_;
    void* h_ = nullptr;
};

// L'interface désignée, dans la liste que Windows a rendue.
const InterfaceInfo& chosen(const InterfaceList& list, const std::string& wanted)
{
    if (list.count == 0) throw Failure("aucune interface Wi-Fi : ce PC n'a pas de carte Wi-Fi, ou elle est désactivée");
    std::vector<std::string> names;
    for (std::uint32_t i = 0; i < list.count; ++i) names.push_back(utf8(list.items[i].description, 256));
    return list.items[pick(names, wanted)];
}

std::uint64_t fileTimeNow()
{
    FILETIME t;
    GetSystemTimeAsFileTime(&t);
    return (static_cast<std::uint64_t>(t.dwHighDateTime) << 32) | static_cast<std::uint32_t>(t.dwLowDateTime);
}

// Les entrées d'une liste de BSS, chacune lue dans les bornes du tampon que Windows a rendu.
std::vector<Network> networksOf(const BssList& list, std::uint64_t now)
{
    std::vector<Network> out;
    const std::size_t total = list.totalSize;
    const std::size_t header = offsetof(BssList, entries);
    if (total < header) return out;
    const std::size_t room = (total - header) / sizeof(BssEntry);
    const std::size_t count = std::min<std::size_t>(list.count, room);
    const std::uint8_t* base = reinterpret_cast<const std::uint8_t*>(&list);
    for (std::size_t i = 0; i < count; ++i) {
        const std::size_t start = header + i * sizeof(BssEntry);
        const BssEntry& e = *reinterpret_cast<const BssEntry*>(base + start);
        Network n;
        n.name = ssidText(e.ssid.bytes, std::min<std::uint32_t>(e.ssid.length, 32));
        n.bssid = bssidText(e.bssid);
        n.rssi = e.rssi;
        n.frequency = static_cast<std::int32_t>(e.centerFrequency / 1000);
        n.channel = channelOf(n.frequency);
        n.band = bandOf(n.frequency);
        const bool privacy = (e.capability & 0x0010) != 0;
        const std::size_t left = total - start;   // de l'entrée à la fin du tampon
        if (e.ieSize > 0 && e.ieOffset <= left && e.ieSize <= left - e.ieOffset)
            n.security = ieSecurity(base + start + e.ieOffset, e.ieSize, privacy);
        else
            n.security = privacy ? "WEP" : "ouvert";
        n.age = e.hostTimestamp && e.hostTimestamp <= now ? static_cast<double>(now - e.hostTimestamp) / 1e7 : 0.0;
        out.push_back(n);
    }
    return out;
}

// La sécurité que Windows dit d'une connexion (DOT11_AUTH_ALGORITHM), quand son point d'accès manque à la liste.
std::string securityOfAuth(const SecurityAttributes& s)
{
    switch (s.auth) {
    case 1: return s.enabled ? "WEP" : "ouvert";
    case 2: return "WEP";
    case 3: return "WPA-Entreprise";
    case 4:
    case 5: return "WPA";
    case 6: return "WPA2-Entreprise";
    case 7: return "WPA2";
    case 8: return "WPA3-Entreprise 192 bits";
    case 9: return "WPA3";
    case 10: return "OWE";
    case 11: return "WPA3-Entreprise";
    default: return "autre";
    }
}

// L'attente d'un balayage : Windows en dit la fin par une notification, sur un fil à lui.
struct Waiter {
    HANDLE event = nullptr;
    Guid guid{};
    std::atomic<int> outcome{0};   // 1 : fini ; 2 : échoué

    Waiter() = default;
    Waiter(const Waiter&) = delete;
    Waiter& operator=(const Waiter&) = delete;
    ~Waiter()
    {
        if (event) CloseHandle(event);
    }

    static void __stdcall callback(NotificationData* d, void* context)
    {
        Waiter* w = static_cast<Waiter*>(context);
        if (!d || !w || d->source != kSourceAcm || std::memcmp(&d->guid, &w->guid, sizeof(Guid)) != 0) return;
        if (d->code != kScanComplete && d->code != kScanFail) return;
        w->outcome = d->code == kScanComplete ? 1 : 2;
        SetEvent(w->event);
    }

    // Lance le balayage, et l'attend.
    void scan(const Api& a, void* h, const Guid& g)
    {
        guid = g;
        event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
        std::uint32_t previous = 0;
        const bool listening = event && a.notify(h, kSourceAcm, TRUE, &Waiter::callback, this, nullptr, &previous) == 0;
        const std::uint32_t r = a.scan(h, &g, nullptr, nullptr, nullptr);
        if (r == 0) {
            if (listening)
                WaitForSingleObject(event, kScanWait);
            else
                Sleep(kScanWait);   // sans notification, le temps qu'un balayage se fasse
        }
        if (listening) a.notify(h, kSourceNone, TRUE, nullptr, nullptr, nullptr, &previous);
        if (r != 0) throw Failure(reason(r, "le balayage ne démarre pas"));
    }
};

}  // namespace

std::vector<std::string> interfaces()
{
    const Api* a = loaded();
    std::vector<std::string> names;
    if (!a) return names;   // pas de Native Wifi : pas d'interface
    std::uint32_t negotiated = 0;
    void* h = nullptr;
    const std::uint32_t r = a->open(kClientVersion, nullptr, &negotiated, &h);
    if (r == kServiceNotActive || r == kNotSupported) return names;   // pas de service WLAN : pas de carte
    if (r != 0) throw Failure(reason(r, "Native Wifi ne s'ouvre pas"));
    InterfaceList* list = nullptr;
    const std::uint32_t e = a->enumerate(h, nullptr, &list);
    if (e == 0 && list)
        for (std::uint32_t i = 0; i < list->count; ++i) names.push_back(utf8(list->items[i].description, 256));
    if (list) a->release(list);
    a->close(h, nullptr);
    if (e != 0) throw Failure(reason(e, "la liste des interfaces Wi-Fi ne se lit pas"));
    return names;
}

std::vector<Network> scan(const std::string& interfaceName, bool fresh)
{
    const Api& a = api();
    Waiter waiter;   // avant la session : la refermer attend la fin d'une notification qui la touche
    Session s(a);
    Owned<InterfaceList> list(a);
    const std::uint32_t e = a.enumerate(s.handle(), nullptr, &list.p);
    if (e != 0 || !list.p) throw Failure(reason(e, "la liste des interfaces Wi-Fi ne se lit pas"));
    const InterfaceInfo& itf = chosen(*list.p, interfaceName);
    if (fresh) waiter.scan(a, s.handle(), itf.guid);
    Owned<BssList> bss(a);
    const std::uint32_t r = a.bssList(s.handle(), &itf.guid, nullptr, kBssAny, FALSE, nullptr, &bss.p);
    if (r != 0 || !bss.p) throw Failure(reason(r, "la liste des réseaux ne se lit pas"));
    std::vector<Network> out = networksOf(*bss.p, fileTimeNow());
    sortNetworks(out);
    return out;
}

Connection connection(const std::string& interfaceName)
{
    const Api& a = api();
    Session s(a);
    Owned<InterfaceList> list(a);
    const std::uint32_t e = a.enumerate(s.handle(), nullptr, &list.p);
    if (e != 0 || !list.p) throw Failure(reason(e, "la liste des interfaces Wi-Fi ne se lit pas"));
    const InterfaceInfo& itf = chosen(*list.p, interfaceName);

    Connection c;
    Owned<ConnectionAttributes> attrs(a);
    std::uint32_t size = 0;
    std::int32_t type = 0;
    const std::uint32_t r = a.query(s.handle(), &itf.guid, kOpCurrentConnection, nullptr, &size, reinterpret_cast<void**>(&attrs.p), &type);
    if (r == kInvalidState) return c;   // l'interface n'est connectée à rien
    if (r != 0 || !attrs.p) throw Failure(reason(r, "la connexion ne se lit pas"));
    if (size < sizeof(ConnectionAttributes)) throw Failure("Native Wifi rend une connexion trop courte (" + std::to_string(size) + " octets)");
    if (attrs.p->state != kStateConnected) return c;
    const AssociationAttributes& as = attrs.p->association;
    c.connected = true;
    c.rate = as.txRate / 1000.0;
    Network& n = c.network;
    n.name = ssidText(as.ssid.bytes, std::min<std::uint32_t>(as.ssid.length, 32));
    n.bssid = bssidText(as.bssid);
    n.rssi = as.signalQuality <= 100 ? -100.0 + as.signalQuality / 2.0 : std::numeric_limits<double>::quiet_NaN();
    Owned<std::int32_t> rssi(a);
    if (a.query(s.handle(), &itf.guid, kOpRssi, nullptr, &size, reinterpret_cast<void**>(&rssi.p), &type) == 0 && rssi.p && size >= 4)
        n.rssi = *rssi.p;

    // La fréquence et la sécurité : celles de son point d'accès dans la liste des réseaux.
    Owned<BssList> bss(a);
    bool found = false;
    if (a.bssList(s.handle(), &itf.guid, nullptr, kBssAny, FALSE, nullptr, &bss.p) == 0 && bss.p)
        for (const Network& m : networksOf(*bss.p, fileTimeNow()))
            if (m.bssid == n.bssid) {
                n.frequency = m.frequency;
                n.channel = m.channel;
                n.band = m.band;
                n.security = m.security;
                n.age = m.age;
                found = true;
                break;
            }
    if (!found) {
        Owned<std::uint32_t> channel(a);
        if (a.query(s.handle(), &itf.guid, kOpChannel, nullptr, &size, reinterpret_cast<void**>(&channel.p), &type) == 0 && channel.p && size >= 4)
            n.channel = static_cast<std::int32_t>(*channel.p);
        n.security = securityOfAuth(attrs.p->security);
    }
    return c;
}

#else
// ------------------------------------------------------------------------------------------------------------------
// Ailleurs : pas de Wi-Fi
// ------------------------------------------------------------------------------------------------------------------

std::vector<std::string> interfaces() { return {}; }

std::vector<Network> scan(const std::string&, bool) { throw Unsupported("le Wi-Fi n'est lu que sous Windows et sous Linux"); }

Connection connection(const std::string&) { throw Unsupported("le Wi-Fi n'est lu que sous Windows et sous Linux"); }

#endif

}  // namespace fl::wifi
