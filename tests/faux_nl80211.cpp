// faux_nl80211.cpp — un faux noyau Wi-Fi (nl80211) pour les essais de la 0.53, sans carte Wi-Fi.
//
// Mis en tête par LD_PRELOAD (libfaux_nl80211.so), ou lié au banc lui-même : il remplace socket, bind, setsockopt,
// sendto, send et close de la bibliothèque C. Une socket netlink générique y devient une paire de sockets locales : le
// programme écrit ses requêtes d'un côté, le faux y répond de l'autre comme le noyau le ferait (familles, interfaces,
// balayages, stations), et le programme lit ses réponses par les recv et poll ordinaires. Les autres sockets passent
// telles quelles.
//
// La scène se règle par l'environnement, relu à chaque requête :
//   FAUX_NL80211_SANS=1             le noyau n'a pas nl80211 (ENOENT)
//   FAUX_NL80211_REFUSE=1           netlink ne s'ouvre pas (EAFNOSUPPORT)
//   FAUX_NL80211_INTERFACES=…       « wlan0,wlp3s0:2,ap0:3 » : nom[:type] (2, station, par défaut) ; « aucune » : aucune
//   FAUX_NL80211_DECLENCHE=…        ok (défaut), eperm, ebusy, enetdown, erfkill, jamais, abort, autre
//   FAUX_NL80211_DELAI_MS=n         la fin du balayage diffusée n ms après l'accusé de réception
//   FAUX_NL80211_SANS_GROUPE=1      la famille n'annonce pas de groupe « scan »
//   FAUX_NL80211_STATION=absente    GET_STATION répond ENOENT
//   FAUX_NL80211_DECONNECTE=1       aucun point d'accès associé
//   FAUX_NL80211_PAQUET=n           messages par datagramme (3 par défaut)
//   FAUX_NL80211_JOURNAL=chemin     ce que le programme a demandé, une ligne par requête ; et les FAUTES
//
// Les fautes (une requête mal formée, une socket jamais fermée, une commande inattendue) vont au journal et sur
// stderr ; celles qui restent à la fin le sont par une fonction de fin de bibliothèque, après le programme.
#include <dlfcn.h>
#include <linux/genetlink.h>
#include <linux/netlink.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace {

constexpr std::uint16_t kFamily = 0x1c;   // le numéro que le faux donne à nl80211
constexpr std::uint32_t kGroupConfig = 5, kGroupScan = 6, kGroupMlme = 8;

using SocketFn = int (*)(int, int, int);
using BindFn = int (*)(int, const sockaddr*, socklen_t);
using SetsockoptFn = int (*)(int, int, int, const void*, socklen_t);
using SendtoFn = ssize_t (*)(int, const void*, size_t, int, const sockaddr*, socklen_t);
using SendFn = ssize_t (*)(int, const void*, size_t, int);
using CloseFn = int (*)(int);

template <typename F>
F real(const char* name)
{
    return reinterpret_cast<F>(dlsym(RTLD_NEXT, name));
}

struct Sock {
    int kernel = -1;   // l'autre bout de la paire : ce que le faux y écrit, le programme le lit
    bool bound = false;
    std::vector<std::uint32_t> groups;
    std::uint32_t lastSeq = 0;
};

std::mutex& lock()
{
    static std::mutex* m = new std::mutex;
    return *m;
}
std::map<int, Sock>& socks()
{
    static auto* s = new std::map<int, Sock>;   // jamais détruite : les fonctions de fin la lisent encore
    return *s;
}

std::string env(const char* name, const char* fallback = "")
{
    const char* v = std::getenv(name);
    return v ? v : fallback;
}

void journal(const std::string& line)
{
    const std::string path = env("FAUX_NL80211_JOURNAL");
    if (path.empty()) return;
    if (FILE* f = std::fopen(path.c_str(), "a")) {
        std::fprintf(f, "%s\n", line.c_str());
        std::fclose(f);
    }
}

void faute(const std::string& what)
{
    journal("FAUTE " + what);
    std::fprintf(stderr, "faux nl80211 : FAUTE %s\n", what.c_str());
}

// --- écrire des messages --------------------------------------------------------------------------------------------

void put(std::string& out, std::uint16_t type, const void* data, std::size_t size)
{
    const std::uint16_t len = static_cast<std::uint16_t>(NLA_HDRLEN + size);
    out.append(reinterpret_cast<const char*>(&len), 2);
    out.append(reinterpret_cast<const char*>(&type), 2);
    out.append(static_cast<const char*>(data), size);
    out.append(NLA_ALIGN(len) - len, '\0');
}
template <typename T>
void putValue(std::string& out, std::uint16_t type, T v)
{
    put(out, type, &v, sizeof v);
}
void putString(std::string& out, std::uint16_t type, const std::string& s) { put(out, type, s.c_str(), s.size() + 1); }
void putNested(std::string& out, std::uint16_t type, const std::string& inner) { put(out, static_cast<std::uint16_t>(type | NLA_F_NESTED), inner.data(), inner.size()); }

std::string message(std::uint16_t type, std::uint16_t flags, std::uint32_t seq, std::uint32_t pid, const std::string& payload)
{
    nlmsghdr h{};
    h.nlmsg_len = static_cast<std::uint32_t>(NLMSG_HDRLEN + payload.size());
    h.nlmsg_type = type;
    h.nlmsg_flags = flags;
    h.nlmsg_seq = seq;
    h.nlmsg_pid = pid;
    std::string m(reinterpret_cast<const char*>(&h), sizeof h);
    m += payload;
    m.append(NLMSG_ALIGN(m.size()) - m.size(), '\0');
    return m;
}
std::string genl(std::uint8_t cmd, const std::string& attrs)
{
    std::string p(GENL_HDRLEN, '\0');
    p[0] = static_cast<char>(cmd);
    p[1] = 1;
    return p + attrs;
}
std::string error(const nlmsghdr& request, int code)
{
    std::string p(4, '\0');
    std::memcpy(&p[0], &code, 4);
    p.append(reinterpret_cast<const char*>(&request), sizeof request);
    return message(NLMSG_ERROR, code ? 0 : NLM_F_CAPPED, request.nlmsg_seq, 0, p);
}
std::string done(const nlmsghdr& request, int code)
{
    std::string p(4, '\0');
    std::memcpy(&p[0], &code, 4);
    return message(NLMSG_DONE, NLM_F_MULTI, request.nlmsg_seq, 0, p);
}

// Les messages, groupés par datagrammes de FAUX_NL80211_PAQUET, comme le noyau les tasse. Sans attendre : une file pleine
// est une faute (le programme ne lit pas ses réponses), pas un blocage. quiet : le programme a pu refermer sa socket.
void deliver(int kernel, const std::vector<std::string>& messages, bool quiet = false)
{
    static const SendFn realSend = real<SendFn>("send");
    std::size_t per = static_cast<std::size_t>(std::atoi(env("FAUX_NL80211_PAQUET", "3").c_str()));
    if (per < 1) per = 1;
    for (std::size_t i = 0; i < messages.size(); i += per) {
        std::string dg;
        for (std::size_t k = i; k < messages.size() && k < i + per; ++k) dg += messages[k];
        if (realSend(kernel, dg.data(), dg.size(), MSG_NOSIGNAL | MSG_DONTWAIT) < 0 && !quiet)
            faute(std::string("réponse impossible à remettre : ") + std::strerror(errno));
    }
}

// --- la scène -------------------------------------------------------------------------------------------------------

struct Iface {
    std::uint32_t index;
    std::string name;
    std::uint32_t type;
};

std::vector<Iface> ifaces()
{
    std::vector<Iface> list;
    const std::string spec = env("FAUX_NL80211_INTERFACES", "wlan0");
    if (spec == "aucune") return list;
    std::uint32_t index = 3;
    std::size_t at = 0;
    while (at <= spec.size()) {
        const std::size_t comma = spec.find(',', at);
        const std::string item = spec.substr(at, comma == std::string::npos ? std::string::npos : comma - at);
        if (!item.empty()) {
            const std::size_t colon = item.find(':');
            Iface i{index++, item.substr(0, colon), 2};
            if (colon != std::string::npos) i.type = static_cast<std::uint32_t>(std::atoi(item.c_str() + colon + 1));
            list.push_back(i);
        }
        if (comma == std::string::npos) break;
        at = comma + 1;
    }
    return list;
}

std::string bytes(std::initializer_list<int> v)
{
    std::string s;
    for (int b : v) s += static_cast<char>(b);
    return s;
}
std::string element(int id, const std::string& body) { return bytes({id, static_cast<int>(body.size())}) + body; }
std::string ssidElement(const std::string& name) { return element(0, name); }
// Un élément RSN : version 1, groupe CCMP, une suite par paire CCMP, ces suites d'authentification, ces capacités.
std::string rsn(std::initializer_list<int> akms, int caps)
{
    std::string b = bytes({1, 0, 0x00, 0x0F, 0xAC, 4, 1, 0, 0x00, 0x0F, 0xAC, 4});
    b += bytes({static_cast<int>(akms.size()), 0});
    for (int a : akms) b += bytes({0x00, 0x0F, 0xAC, a});
    b += bytes({caps & 0xFF, caps >> 8});
    return element(48, b);
}
std::string wpaElement() { return element(221, bytes({0x00, 0x50, 0xF2, 1, 1, 0, 0x00, 0x50, 0xF2, 2, 1, 0, 0x00, 0x50, 0xF2, 2, 1, 0, 0x00, 0x50, 0xF2, 2})); }

struct Bss {
    bool hasMac = true;
    std::string mac;
    std::uint32_t frequency;
    bool hasSignal = true;
    std::int32_t mbm;
    std::uint16_t capability;
    std::string ies;
    bool associated = false;
    bool seen = true;   // SEEN_MS_AGO ; sinon LAST_SEEN_BOOTTIME
    std::uint32_t seenMs = 0;
};

// Les points d'accès du faux : ce que les essais attendent est écrit à côté de chacun.
std::vector<Bss> networks()
{
    const bool connected = env("FAUX_NL80211_DECONNECTE").empty();
    std::vector<Bss> v;
    // Livebox-1234, 2,4 GHz, canal 6 : WPA2/WPA3 (PSK et SAE), −48 dBm, associé.
    v.push_back({true, bytes({0x3c, 0xa6, 0x2f, 0x12, 0x34, 0x56}), 2437, true, -4800, 0x0411, ssidElement("Livebox-1234") + rsn({2, 8}, 0x0080),
                 connected, true, 120});
    // Livebox-1234, 5 GHz, canal 100 : −61,5 dBm.
    v.push_back({true, bytes({0x3c, 0xa6, 0x2f, 0x12, 0x34, 0x57}), 5500, true, -6150, 0x0011, ssidElement("Livebox-1234") + rsn({2, 8}, 0x0080), false,
                 true, 300});
    // Caché (SSID vide), 5 GHz canal 36 : WPA2, −70,25 dBm.
    v.push_back({true, bytes({0x02, 0x11, 0x22, 0x33, 0x44, 0x55}), 5180, true, -7025, 0x0011, ssidElement("") + rsn({2}, 0), false, true, 1000});
    // « Café du coin », ouvert, canal 1 : −80 dBm.
    v.push_back({true, bytes({0xa0, 0xb1, 0xc2, 0xd3, 0xe4, 0xf5}), 2412, true, -8000, 0x0001, ssidElement("Caf\xc3\xa9 du coin"), false, true, 4000});
    // « Labo », 6 GHz canal 1 : WPA3-Entreprise 192 bits, −66 dBm.
    v.push_back({true, bytes({0x00, 0x1b, 0x2c, 0x3d, 0x4e, 0x5f}), 5955, true, -6600, 0x0011, ssidElement("Labo") + rsn({12}, 0x00C0), false, true, 50});
    // « Vieux\xff », un octet qui n'est pas de l'UTF-8 ; WEP ; canal 11 ; −90 dBm ; vu il y a peu (LAST_SEEN_BOOTTIME).
    v.push_back({true, bytes({0x00, 0x0c, 0x41, 0x01, 0x02, 0x03}), 2462, true, -9000, 0x0011, ssidElement("Vieux\xff"), false, false, 0});
    // « Ancien », WPA et WPA2 (PSK), canal 14 : −85,5 dBm.
    v.push_back({true, bytes({0x00, 0x14, 0x6c, 0xaa, 0xbb, 0xcc}), 2484, true, -8550, 0x0011, ssidElement("Ancien") + wpaElement() + rsn({2}, 0), false,
                 true, 2500});
    // « SansSignal », OWE, canal 149 : le pilote ne dit pas son signal.
    v.push_back({true, bytes({0x00, 0x22, 0x33, 0x44, 0x55, 0x66}), 5745, false, 0, 0x0011, ssidElement("SansSignal") + rsn({18}, 0x00C0), false, true, 700});
    // Sans BSSID : à sauter.
    v.push_back({false, std::string(), 2422, true, -5000, 0x0001, ssidElement("Fantome"), false, true, 10});
    // Des éléments abîmés : le SSID annonce plus d'octets qu'il n'en reste ; canal 3, −75 dBm, protégé.
    v.push_back({true, bytes({0x00, 0x99, 0x88, 0x77, 0x66, 0x55}), 2422, true, -7500, 0x0011, bytes({0, 40, 'A', 'B'}), false, true, 900});
    return v;
}

std::string bssAttributes(const Bss& b)
{
    std::string in;
    if (b.hasMac) put(in, 1, b.mac.data(), 6);                 // NL80211_BSS_BSSID
    putValue<std::uint32_t>(in, 2, b.frequency);               // FREQUENCY
    putValue<std::uint64_t>(in, 3, 0x1122334455ULL);           // TSF
    putValue<std::uint16_t>(in, 4, 100);                       // BEACON_INTERVAL
    putValue<std::uint16_t>(in, 5, b.capability);              // CAPABILITY
    put(in, 6, b.ies.data(), b.ies.size());                    // INFORMATION_ELEMENTS
    if (b.hasSignal) putValue<std::int32_t>(in, 7, b.mbm);     // SIGNAL_MBM
    if (b.associated) putValue<std::uint32_t>(in, 9, 1);       // STATUS : associé
    if (b.seen) {
        putValue<std::uint32_t>(in, 10, b.seenMs);             // SEEN_MS_AGO
    } else {
        timespec t{};
        clock_gettime(CLOCK_BOOTTIME, &t);
        const std::uint64_t ns = static_cast<std::uint64_t>(t.tv_sec) * 1000000000ULL + static_cast<std::uint64_t>(t.tv_nsec);
        putValue<std::uint64_t>(in, 15, ns - 1500000000ULL);   // LAST_SEEN_BOOTTIME : 1,5 s
    }
    return in;
}

// --- les requêtes ---------------------------------------------------------------------------------------------------

struct Attr {
    std::uint16_t type;
    std::string value;
};
std::vector<Attr> attributes(const std::uint8_t* p, std::size_t n, bool& broken)
{
    std::vector<Attr> list;
    std::size_t at = 0;
    while (at < n) {
        if (n - at < NLA_HDRLEN) {
            broken = true;
            break;
        }
        std::uint16_t len, type;
        std::memcpy(&len, p + at, 2);
        std::memcpy(&type, p + at + 2, 2);
        if (len < NLA_HDRLEN || len > n - at) {
            broken = true;
            break;
        }
        list.push_back({static_cast<std::uint16_t>(type & NLA_TYPE_MASK), std::string(reinterpret_cast<const char*>(p + at + NLA_HDRLEN), len - NLA_HDRLEN)});
        at += NLA_ALIGN(len);
    }
    return list;
}
const Attr* find(const std::vector<Attr>& list, std::uint16_t type)
{
    for (const Attr& a : list)
        if (a.type == type) return &a;
    return nullptr;
}
std::uint32_t u32(const Attr* a)
{
    std::uint32_t v = 0;
    if (a && a->value.size() >= 4) std::memcpy(&v, a->value.data(), 4);
    return v;
}

const char* commandName(std::uint8_t cmd)
{
    switch (cmd) {
    case 5: return "GET_INTERFACE";
    case 17: return "GET_STATION";
    case 32: return "GET_SCAN";
    case 33: return "TRIGGER_SCAN";
    default: return "AUTRE";
    }
}

std::string event(std::uint8_t cmd, std::uint32_t ifindex)
{
    std::string a;
    putValue<std::uint32_t>(a, 1, 0);         // WIPHY
    putValue<std::uint32_t>(a, 3, ifindex);   // IFINDEX
    return message(kFamily, 0, 0, 0, genl(cmd, a));
}

bool joined(const Sock& s, std::uint32_t group)
{
    for (std::uint32_t g : s.groups)
        if (g == group) return true;
    return false;
}

// La réponse du faux noyau à une requête.
void answer(Sock& s, const std::uint8_t* data, std::size_t size)
{
    if (size < NLMSG_HDRLEN + GENL_HDRLEN) {
        faute("requête trop courte (" + std::to_string(size) + " octets)");
        return;
    }
    nlmsghdr h;
    std::memcpy(&h, data, sizeof h);
    if (h.nlmsg_len != size) faute("nlmsg_len (" + std::to_string(h.nlmsg_len) + ") n'est pas la taille envoyée (" + std::to_string(size) + ")");
    if (!(h.nlmsg_flags & NLM_F_REQUEST)) faute("requête sans NLM_F_REQUEST");
    if (h.nlmsg_seq <= s.lastSeq) faute("numéro de séquence qui ne croît pas");
    s.lastSeq = h.nlmsg_seq;
    const std::uint8_t cmd = data[NLMSG_HDRLEN];
    bool broken = false;
    const std::vector<Attr> attrs = attributes(data + NLMSG_HDRLEN + GENL_HDRLEN, std::min<std::size_t>(h.nlmsg_len, size) - NLMSG_HDRLEN - GENL_HDRLEN, broken);
    if (broken) faute("attributs mal formés");
    const bool dump = (h.nlmsg_flags & NLM_F_DUMP) == NLM_F_DUMP;
    std::vector<std::string> out;

    if (h.nlmsg_type == GENL_ID_CTRL) {
        const Attr* name = find(attrs, CTRL_ATTR_FAMILY_NAME);
        const std::string wanted = name ? std::string(name->value.c_str()) : std::string();
        journal("requete GETFAMILY " + wanted);
        if (cmd != CTRL_CMD_GETFAMILY || wanted != "nl80211" || !env("FAUX_NL80211_SANS").empty()) {
            out.push_back(error(h, -ENOENT));
        } else {
            std::string a;
            putValue<std::uint16_t>(a, CTRL_ATTR_FAMILY_ID, kFamily);
            putString(a, CTRL_ATTR_FAMILY_NAME, "nl80211");
            std::string groups;
            const auto group = [&](std::uint16_t index, const char* n, std::uint32_t id) {
                std::string g;
                putValue<std::uint32_t>(g, CTRL_ATTR_MCAST_GRP_ID, id);
                putString(g, CTRL_ATTR_MCAST_GRP_NAME, n);
                putNested(groups, index, g);
            };
            group(1, "config", kGroupConfig);
            if (env("FAUX_NL80211_SANS_GROUPE").empty()) group(2, "scan", kGroupScan);
            group(3, "mlme", kGroupMlme);
            putNested(a, CTRL_ATTR_MCAST_GROUPS, groups);
            out.push_back(message(GENL_ID_CTRL, 0, h.nlmsg_seq, 0, genl(CTRL_CMD_NEWFAMILY, a)));
            if (h.nlmsg_flags & NLM_F_ACK) out.push_back(error(h, 0));
        }
        deliver(s.kernel, out);
        return;
    }
    if (h.nlmsg_type != kFamily) {
        faute("requête à une famille inconnue (" + std::to_string(h.nlmsg_type) + ")");
        out.push_back(error(h, -EINVAL));
        deliver(s.kernel, out);
        return;
    }
    const std::uint32_t ifindex = u32(find(attrs, 3));
    journal(std::string("requete ") + commandName(cmd) + (dump ? " dump" : "") + (find(attrs, 3) ? " ifindex=" + std::to_string(ifindex) : ""));
    const std::vector<Iface> list = ifaces();
    const auto known = [&](std::uint32_t i) {
        for (const Iface& x : list)
            if (x.index == i) return true;
        return false;
    };

    if (cmd == 5) {   // GET_INTERFACE
        if (!dump) faute("GET_INTERFACE sans NLM_F_DUMP");
        for (const Iface& i : list) {
            std::string a;
            putValue<std::uint32_t>(a, 3, i.index);
            putString(a, 4, i.name);
            putValue<std::uint32_t>(a, 5, i.type);
            putValue<std::uint32_t>(a, 1, 0);
            out.push_back(message(kFamily, NLM_F_MULTI, h.nlmsg_seq, 0, genl(7, a)));
        }
        out.push_back(done(h, 0));
    } else if (cmd == 32) {   // GET_SCAN
        if (!dump) faute("GET_SCAN sans NLM_F_DUMP");
        if (!known(ifindex)) {
            out.push_back(done(h, -ENODEV));
        } else {
            for (const Bss& b : networks()) {
                std::string a;
                putValue<std::uint32_t>(a, 46, 7);   // GENERATION
                putValue<std::uint32_t>(a, 3, ifindex);
                putNested(a, 47, bssAttributes(b));
                out.push_back(message(kFamily, NLM_F_MULTI, h.nlmsg_seq, 0, genl(34, a)));
            }
            out.push_back(done(h, 0));
        }
    } else if (cmd == 33) {   // TRIGGER_SCAN
        const std::string mode = env("FAUX_NL80211_DECLENCHE", "ok");
        if (!(h.nlmsg_flags & NLM_F_ACK)) faute("TRIGGER_SCAN sans NLM_F_ACK : son refus ne se verrait pas");
        if (!known(ifindex)) {
            out.push_back(error(h, -ENODEV));
            deliver(s.kernel, out);
            return;
        }
        const int code = mode == "eperm" ? -EPERM : mode == "enetdown" ? -ENETDOWN : mode == "erfkill" ? -ERFKILL : mode == "ebusy" ? -EBUSY : 0;
        out.push_back(error(h, code));
        if (code != 0 && code != -EBUSY) {
            deliver(s.kernel, out);
            return;
        }
        if (!joined(s, kGroupScan)) faute("balayage déclenché sans le groupe « scan » : sa fin passerait inaperçue");
        if (code == 0) out.push_back(event(33, ifindex));   // le début, diffusé aussi : à ignorer
        std::vector<std::string> later;
        if (mode == "abort") later.push_back(event(35, ifindex));
        if (mode == "autre") later.push_back(event(34, ifindex + 100));   // la fin d'une autre interface : à ignorer
        if (mode != "jamais" && mode != "abort") later.push_back(event(34, ifindex));
        const int delay = std::atoi(env("FAUX_NL80211_DELAI_MS", "0").c_str());
        if (delay <= 0 || !joined(s, kGroupScan)) {
            if (joined(s, kGroupScan)) out.insert(out.end(), later.begin(), later.end());
        } else {
            // Un double de l'autre bout : fermé par le fil, il ne peut pas écrire dans un descripteur réutilisé.
            const int copy = ::dup(s.kernel);
            std::thread([copy, later, delay] {
                std::this_thread::sleep_for(std::chrono::milliseconds(delay));
                deliver(copy, later, true);
                static const CloseFn realClose = real<CloseFn>("close");
                realClose(copy);
            }).detach();
        }
    } else if (cmd == 17) {   // GET_STATION
        const Attr* mac = find(attrs, 6);
        if (!mac || mac->value.size() != 6) faute("GET_STATION sans adresse MAC");
        if (!(h.nlmsg_flags & NLM_F_ACK)) faute("GET_STATION sans NLM_F_ACK");
        if (env("FAUX_NL80211_STATION") == "absente" || !known(ifindex)) {
            out.push_back(error(h, -ENOENT));
        } else {
            std::string rate;
            putValue<std::uint16_t>(rate, 1, 8667);          // BITRATE : 866,7 Mbit/s
            putValue<std::uint32_t>(rate, 5, 8667);          // BITRATE32
            std::string info;
            putValue<std::uint8_t>(info, 7, static_cast<std::uint8_t>(-52));   // SIGNAL : −52 dBm
            putValue<std::uint8_t>(info, 13, static_cast<std::uint8_t>(-50));  // SIGNAL_AVG
            putNested(info, 8, rate);                          // TX_BITRATE
            std::string a;
            putValue<std::uint32_t>(a, 3, ifindex);
            put(a, 6, mac ? mac->value.data() : "\0\0\0\0\0\0", 6);
            putNested(a, 21, info);                            // STA_INFO
            out.push_back(message(kFamily, 0, h.nlmsg_seq, 0, genl(19, a)));
            out.push_back(error(h, 0));
        }
    } else {
        faute(std::string("commande inattendue ") + std::to_string(cmd));
        out.push_back(error(h, -EOPNOTSUPP));
    }
    deliver(s.kernel, out);
}

bool fake(int fd, Sock** s)
{
    auto it = socks().find(fd);
    if (it == socks().end()) return false;
    *s = &it->second;
    return true;
}

__attribute__((destructor)) void bilan()
{
    std::lock_guard<std::mutex> g(lock());
    for (const auto& kv : socks()) faute("socket netlink jamais fermée (descripteur " + std::to_string(kv.first) + ")");
}

}  // namespace

extern "C" {

int socket(int domain, int type, int protocol)
{
    static const SocketFn realSocket = real<SocketFn>("socket");
    if (domain != AF_NETLINK || protocol != NETLINK_GENERIC) return realSocket(domain, type, protocol);
    if (!env("FAUX_NL80211_REFUSE").empty()) {
        errno = EAFNOSUPPORT;
        return -1;
    }
    if ((type & ~(SOCK_CLOEXEC | SOCK_NONBLOCK)) != SOCK_RAW && (type & ~(SOCK_CLOEXEC | SOCK_NONBLOCK)) != SOCK_DGRAM) faute("socket netlink d'un type inattendu");
    int sv[2];
    if (socketpair(AF_UNIX, SOCK_DGRAM | (type & (SOCK_CLOEXEC | SOCK_NONBLOCK)), 0, sv) != 0) return -1;
    std::lock_guard<std::mutex> g(lock());
    Sock s;
    s.kernel = sv[1];
    socks()[sv[0]] = s;
    journal("socket");
    return sv[0];
}

int bind(int fd, const sockaddr* addr, socklen_t len)
{
    static const BindFn realBind = real<BindFn>("bind");
    std::lock_guard<std::mutex> g(lock());
    Sock* s = nullptr;
    if (!fake(fd, &s)) return realBind(fd, addr, len);
    if (!addr || len < sizeof(sockaddr_nl) || addr->sa_family != AF_NETLINK) faute("bind d'une socket netlink sans sockaddr_nl");
    s->bound = true;
    return 0;
}

int setsockopt(int fd, int level, int name, const void* value, socklen_t len)
{
    static const SetsockoptFn realSetsockopt = real<SetsockoptFn>("setsockopt");
    std::lock_guard<std::mutex> g(lock());
    Sock* s = nullptr;
    if (!fake(fd, &s)) return realSetsockopt(fd, level, name, value, len);
    if (level == 270 && name == NETLINK_ADD_MEMBERSHIP && value && len >= 4) {
        std::uint32_t group;
        std::memcpy(&group, value, 4);
        s->groups.push_back(group);
        journal("groupe " + std::to_string(group));
    }
    return 0;
}

ssize_t sendto(int fd, const void* buf, size_t len, int flags, const sockaddr* dest, socklen_t destLen)
{
    static const SendtoFn realSendto = real<SendtoFn>("sendto");
    std::lock_guard<std::mutex> g(lock());
    Sock* s = nullptr;
    if (!fake(fd, &s)) return realSendto(fd, buf, len, flags, dest, destLen);
    if (!s->bound) faute("requête avant bind");
    if (dest && (destLen < sizeof(sockaddr_nl) || dest->sa_family != AF_NETLINK || reinterpret_cast<const sockaddr_nl*>(dest)->nl_pid != 0))
        faute("requête adressée ailleurs qu'au noyau");
    answer(*s, static_cast<const std::uint8_t*>(buf), len);
    return static_cast<ssize_t>(len);
}

ssize_t send(int fd, const void* buf, size_t len, int flags)
{
    static const SendFn realSend = real<SendFn>("send");
    std::lock_guard<std::mutex> g(lock());
    Sock* s = nullptr;
    if (!fake(fd, &s)) return realSend(fd, buf, len, flags);
    if (!s->bound) faute("requête avant bind");
    answer(*s, static_cast<const std::uint8_t*>(buf), len);
    return static_cast<ssize_t>(len);
}

int close(int fd)
{
    static const CloseFn realClose = real<CloseFn>("close");
    {
        std::lock_guard<std::mutex> g(lock());
        auto it = socks().find(fd);
        if (it != socks().end()) {
            realClose(it->second.kernel);
            socks().erase(it);
            journal("close");
        }
    }
    return realClose(fd);
}

}  // extern "C"
