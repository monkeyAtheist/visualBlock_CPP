// bluetooth_transport.cpp — le Bluetooth d'un programme, côté système (Filaire 0.54 ; la connexion GATT, 0.58). Voir
// bluetooth_transport.h.
//
// Linux : BlueZ, le service Bluetooth du système, par le bus système D-Bus. Le protocole D-Bus est écrit ici (dans
// bluetooth_calc.cpp), sans libdbus : une socket locale vers /run/dbus/system_bus_socket (ou l'adresse de
// DBUS_SYSTEM_BUS_ADDRESS), l'authentification EXTERNAL, puis des messages. Une recherche : GetManagedObjects (les
// adaptateurs et les appareils connus), un filtre (SetDiscoveryFilter : le transport, DuplicateData), StartDiscovery,
// les signaux InterfacesAdded et PropertiesChanged jusqu'à la fin de la durée, StopDiscovery. BlueZ arrête de lui-même
// la recherche d'un programme qui se termine ou perd sa connexion au bus. Une connexion GATT : Device1.Connect, puis
// ServicesResolved, les objets GattService1 et GattCharacteristic1 de l'appareil, et leurs méthodes ReadValue,
// WriteValue, StartNotify, StopNotify ; une valeur reçue arrive en PropertiesChanged (« Value ») ; Device1.Disconnect à
// la fin, que BlueZ ne fait pas de lui-même pour un programme parti.
//
// Windows : les appareils classiques par l'API Bluetooth (BluetoothApis.dll, chargée à la demande : BluetoothFindFirstRadio,
// BluetoothFindFirstDevice avec une recherche de cTimeoutMultiplier × 1,28 s) ; le BLE par WinRT
// (Windows.Devices.Bluetooth.Advertisement.BluetoothLEAdvertisementWatcher, activé par combase.dll), sur un fil à lui
// ouvert en MTA. Windows ne donne pas le RSSI des appareils classiques. Une connexion GATT (0.58) : BluetoothLEDevice
// (FromBluetoothAddressAsync), une GattSession qui maintient la connexion, les services et les caractéristiques lus sans
// le cache de Windows (BluetoothCacheMode.Uncached), ReadValue, WriteValue, le descripteur des notifications et
// l'événement ValueChanged ; tous ces appels sur un fil à elle, en MTA, et leurs opérations asynchrones attendues par
// IAsyncInfo. Les structures et les interfaces sont déclarées ici, d'après bluetoothapis.h et les fichiers IDL de WinRT ;
// leurs tailles sont vérifiées par static_assert.
//
// Ailleurs : pas d'adaptateur, et Unsupported pour le reste.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "bluetooth_transport.h"

#if defined(_WIN32)
#define FL_BT_WINDOWS 1
#elif defined(__linux__)
#define FL_BT_LINUX 1
#endif

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#if defined(FL_BT_LINUX)
#include <cerrno>
#include <cstddef>
#include <fcntl.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#endif
#if defined(FL_BT_WINDOWS)
#include <atomic>
#include <cstddef>
#include <functional>
#include <memory>
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace fl::bt {

namespace {

constexpr double kNaN = std::numeric_limits<double>::quiet_NaN();

[[noreturn]] void fail(const std::string& what) { throw Failure(what); }

// Une durée de recherche acceptable : de 0 à 3 600 s.
double checkedSeconds(double seconds)
{
    if (!(seconds >= 0) || seconds > 3600) fail("la durée doit être de 0 à 3600 secondes");
    return seconds;
}

// Une durée en secondes, pour les messages : « 10 », « 2.5 ».
std::string secondsText(double s)
{
    char b[32];
    std::snprintf(b, sizeof b, "%g", s);
    return b;
}

// La préposition devant une action : « de lire 2a19 », « d'écrire 2a39 », « d'activer les notifications de 2a37 ».
std::string ofAction(const std::string& what)
{
    const bool vowel = !what.empty() && (std::string("aeiouAEIOU").find(what[0]) != std::string::npos || what.compare(0, 2, "\xc3\xa9") == 0);
    return (vowel ? "d'" : "de ") + what;
}

}  // namespace

#if defined(FL_BT_LINUX)
// ------------------------------------------------------------------------------------------------------------------
// Linux : BlueZ, par le bus système D-Bus
// ------------------------------------------------------------------------------------------------------------------

using dbus::Message;
using dbus::Value;
using Clock = std::chrono::steady_clock;

// Une erreur rendue par un appel D-Bus : son nom (« org.bluez.Error.NotReady ») et son texte.
struct CallError : Failure {
    CallError(const std::string& n, const std::string& t) : Failure(n + " : " + t), name(n), text(t) {}
    std::string name;
    std::string text;
};

namespace {

// Les adresses du bus système : celles de DBUS_SYSTEM_BUS_ADDRESS (« unix:path=… », « unix:abstract=… », séparées par
// « ; »), sinon le chemin habituel.
struct BusAddress {
    bool abstract = false;
    std::string path;
};

std::string unescapeAddress(const std::string& v)
{
    auto h = [](char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    };
    std::string out;
    for (std::size_t i = 0; i < v.size(); ++i) {
        if (v[i] == '%' && i + 2 < v.size()) {
            const int a = h(v[i + 1]), b = h(v[i + 2]);
            if (a >= 0 && b >= 0) {
                out += static_cast<char>((a << 4) | b);
                i += 2;
                continue;
            }
        }
        out += v[i];
    }
    return out;
}

std::vector<BusAddress> busAddresses()
{
    std::vector<BusAddress> out;
    const char* env = std::getenv("DBUS_SYSTEM_BUS_ADDRESS");
    if (env && *env) {
        const std::string all = env;
        std::size_t start = 0;
        while (start <= all.size()) {
            std::size_t end = all.find(';', start);
            if (end == std::string::npos) end = all.size();
            const std::string one = all.substr(start, end - start);
            start = end + 1;
            if (one.compare(0, 5, "unix:") != 0) continue;
            std::size_t p = 5;
            while (p <= one.size()) {
                std::size_t q = one.find(',', p);
                if (q == std::string::npos) q = one.size();
                const std::string kv = one.substr(p, q - p);
                p = q + 1;
                if (kv.compare(0, 5, "path=") == 0) out.push_back({false, unescapeAddress(kv.substr(5))});
                else if (kv.compare(0, 9, "abstract=") == 0) out.push_back({true, unescapeAddress(kv.substr(9))});
            }
        }
        return out;
    }
    out.push_back({false, "/run/dbus/system_bus_socket"});
    out.push_back({false, "/var/run/dbus/system_bus_socket"});
    return out;
}

int remainingMs(Clock::time_point deadline)
{
    const auto now = Clock::now();
    if (now >= deadline) return 0;
    const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - now).count() + 1;
    return ms > 3600000 ? 3600000 : static_cast<int>(ms);
}

// Une connexion au bus système.
class Bus {
public:
    Bus()
    {
        const std::vector<BusAddress> addresses = busAddresses();
        if (addresses.empty()) {
            const char* env = std::getenv("DBUS_SYSTEM_BUS_ADDRESS");
            fail("DBUS_SYSTEM_BUS_ADDRESS ne donne aucune adresse « unix: » (« " + std::string(env ? env : "") +
                 " ») : pas de bus système D-Bus, donc pas de BlueZ");
        }
        int lastError = 0;
        std::string tried;
        for (const BusAddress& a : addresses) {
            tried += std::string(tried.empty() ? "" : ", ") + (a.abstract ? "@" : "") + a.path;
            fd_ = connectTo(a, lastError);
            if (fd_ >= 0) break;
        }
        if (fd_ < 0) {
            if (lastError == EACCES || lastError == EPERM) fail("le bus système D-Bus refuse la connexion (" + tried + ") : droits insuffisants");
            fail("pas de bus système D-Bus (" + tried + ") : sans lui, pas de BlueZ, le service Bluetooth de Linux");
        }
        authenticate();
        const Message hello = call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello", "", {}, 5000);
        if (hello.body.empty() || hello.body[0].type != 's') fail("le bus système D-Bus répond mal (Hello)");
    }
    Bus(const Bus&) = delete;
    Bus& operator=(const Bus&) = delete;
    ~Bus()
    {
        if (fd_ >= 0) ::close(fd_);
    }

    // Un appel de méthode et sa réponse ; CallError si c'est une erreur, Failure si elle ne vient pas à temps. Les
    // signaux arrivés entre-temps attendent dans la file.
    Message call(const std::string& destination, const std::string& path, const std::string& iface, const std::string& member,
                 const std::string& signature, std::vector<Value> body, int timeoutMs)
    {
        Message m;
        m.type = dbus::kMethodCall;
        m.serial = nextSerial();
        m.destination = destination;
        m.path = path;
        m.iface = iface;
        m.member = member;
        m.signature = signature;
        m.body = std::move(body);
        sendAll(dbus::encode(m));
        const auto deadline = Clock::now() + std::chrono::milliseconds(timeoutMs);
        for (;;) {
            Message r;
            while (take(r)) {
                if ((r.type == dbus::kMethodReturn || r.type == dbus::kError) && r.replySerial == m.serial) {
                    if (r.type == dbus::kError) {
                        std::string text;
                        if (!r.body.empty() && r.body[0].type == 's') text = r.body[0].s;
                        throw CallError(r.errorName, text);
                    }
                    return r;
                }
                keep(std::move(r));
            }
            if (!receive(deadline)) fail(member == "Hello" ? "le bus système D-Bus ne répond pas" : "BlueZ ne répond pas (" + member + ")");
        }
    }

    // Un message qui n'attend pas de réponse (un signal) ; son numéro de série est donné ici.
    void send(Message m)
    {
        m.serial = nextSerial();
        sendAll(dbus::encode(m));
    }

    // Les signaux arrivés avant la dernière réponse et pas encore rendus, dans l'ordre ; la file est vidée.
    std::deque<Message> takeKept()
    {
        std::deque<Message> out;
        out.swap(signals_);
        return out;
    }

    // Le prochain signal, s'il arrive avant l'échéance.
    bool nextSignal(Message& signal, Clock::time_point deadline)
    {
        for (;;) {
            if (!signals_.empty()) {
                signal = std::move(signals_.front());
                signals_.pop_front();
                return true;
            }
            Message r;
            while (take(r)) keep(std::move(r));
            if (!signals_.empty()) continue;
            if (!receive(deadline)) return false;
        }
    }

private:
    int fd_ = -1;
    std::uint32_t serial_ = 0;
    std::vector<std::uint8_t> in_;
    std::size_t inStart_ = 0;
    std::deque<Message> signals_;

    std::uint32_t nextSerial()
    {
        if (++serial_ == 0) ++serial_;
        return serial_;
    }

    void keep(Message&& r)
    {
        if (r.type == dbus::kSignal && signals_.size() < 200000) signals_.push_back(std::move(r));
    }

    static int connectTo(const BusAddress& a, int& error)
    {
        sockaddr_un addr;
        std::memset(&addr, 0, sizeof addr);
        addr.sun_family = AF_UNIX;
        const std::size_t room = sizeof addr.sun_path - 1;
        if (a.path.empty() || a.path.size() > room) {
            error = ENAMETOOLONG;
            return -1;
        }
        socklen_t len;
        if (a.abstract) {
            std::memcpy(addr.sun_path + 1, a.path.data(), a.path.size());
            len = static_cast<socklen_t>(offsetof(sockaddr_un, sun_path) + 1 + a.path.size());
        } else {
            std::memcpy(addr.sun_path, a.path.c_str(), a.path.size() + 1);
            len = static_cast<socklen_t>(offsetof(sockaddr_un, sun_path) + a.path.size() + 1);
        }
        const int fd = ::socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
        if (fd < 0) {
            error = errno;
            return -1;
        }
        int r;
        do {
            r = ::connect(fd, reinterpret_cast<const sockaddr*>(&addr), len);
        } while (r != 0 && errno == EINTR);
        if (r != 0) {
            error = errno;
            ::close(fd);
            return -1;
        }
        return fd;
    }

    void sendAll(const std::vector<std::uint8_t>& bytes)
    {
        std::size_t done = 0;
        while (done < bytes.size()) {
            const ssize_t n = ::send(fd_, bytes.data() + done, bytes.size() - done, MSG_NOSIGNAL);
            if (n < 0) {
                if (errno == EINTR) continue;
                fail("le bus système D-Bus a coupé la connexion");
            }
            done += static_cast<std::size_t>(n);
        }
    }
    void sendText(const std::string& s) { sendAll(std::vector<std::uint8_t>(s.begin(), s.end())); }

    // Des octets de plus dans in_ ; faux à l'échéance.
    bool receive(Clock::time_point deadline)
    {
        for (;;) {
            pollfd p;
            p.fd = fd_;
            p.events = POLLIN;
            p.revents = 0;
            const int r = ::poll(&p, 1, remainingMs(deadline));
            if (r < 0) {
                if (errno == EINTR) continue;
                fail("le bus système D-Bus ne se lit plus");
            }
            if (r == 0) return false;
            std::uint8_t buf[65536];
            const ssize_t n = ::recv(fd_, buf, sizeof buf, 0);
            if (n < 0) {
                if (errno == EINTR || errno == EAGAIN) continue;
                fail("le bus système D-Bus ne se lit plus");
            }
            if (n == 0) fail("le bus système D-Bus a fermé la connexion");
            if (inStart_ > 0 && inStart_ * 2 >= in_.size()) {
                in_.erase(in_.begin(), in_.begin() + static_cast<std::ptrdiff_t>(inStart_));
                inStart_ = 0;
            }
            in_.insert(in_.end(), buf, buf + n);
            return true;
        }
    }

    // Un message entier de in_, s'il y en a un.
    bool take(Message& m)
    {
        const std::size_t have = in_.size() - inStart_;
        const std::size_t len = dbus::frameLength(in_.data() + inStart_, have);
        if (len == 0 || have < len) return false;
        m = dbus::decode(in_.data() + inStart_, len);
        inStart_ += len;
        return true;
    }

    void authenticate()
    {
        const std::string uid = std::to_string(::getuid());
        char hex[3];
        std::string h;
        for (char c : uid) {
            std::snprintf(hex, sizeof hex, "%02x", static_cast<unsigned>(static_cast<unsigned char>(c)));
            h += hex;
        }
        sendText(std::string(1, '\0') + "AUTH EXTERNAL " + h + "\r\n");
        const auto deadline = Clock::now() + std::chrono::seconds(5);
        std::string line;
        for (;;) {
            const std::size_t have = in_.size() - inStart_;
            const std::string chunk(reinterpret_cast<const char*>(in_.data() + inStart_), have);
            const std::size_t eol = chunk.find("\r\n");
            if (eol != std::string::npos) {
                line = chunk.substr(0, eol);
                inStart_ += eol + 2;
                break;
            }
            if (have > 4096) fail("le bus système D-Bus répond mal à l'authentification");
            if (!receive(deadline)) fail("le bus système D-Bus ne répond pas à l'authentification");
        }
        if (line.compare(0, 2, "OK") == 0) {
            sendText("BEGIN\r\n");
            return;
        }
        if (line.compare(0, 8, "REJECTED") == 0) fail("le bus système D-Bus refuse l'authentification");
        fail("le bus système D-Bus répond mal à l'authentification : « " + line.substr(0, 80) + " »");
    }
};

constexpr const char* kBluez = "org.bluez";
constexpr const char* kAdapter1 = "org.bluez.Adapter1";
constexpr const char* kDevice1 = "org.bluez.Device1";
constexpr const char* kProperties = "org.freedesktop.DBus.Properties";
constexpr const char* kObjectManager = "org.freedesktop.DBus.ObjectManager";

// Les propriétés d'une interface : leur nom et leur valeur (sortie de son variant).
using Props = std::map<std::string, Value>;

Props propsOf(const Value& asv)
{
    Props p;
    if (asv.type != 'a') return p;
    for (const Value& e : asv.items)
        if (e.type == '{' && e.items.size() == 2 && e.items[0].type == 's') p[e.items[0].s] = e.items[1].unwrapped();
    return p;
}

const Value* prop(const Props& p, const char* name)
{
    const auto it = p.find(name);
    return it == p.end() ? nullptr : &it->second;
}

std::string propText(const Props& p, const char* name)
{
    const Value* v = prop(p, name);
    return (v && (v->type == 's' || v->type == 'o')) ? v->s : std::string();
}

bool propBool(const Props& p, const char* name)
{
    const Value* v = prop(p, name);
    return v && v->type == 'b' && v->u != 0;
}

double propDbm(const Props& p, const char* name)
{
    const Value* v = prop(p, name);
    return (v && v->type == 'n') ? static_cast<double>(v->i) : kNaN;
}

// Ce que BlueZ rend d'une erreur, en clair.
[[noreturn]] void bluezFailure(const CallError& e, const std::string& adapter)
{
    const std::string& n = e.name;
    if (n == "org.freedesktop.DBus.Error.ServiceUnknown" || n == "org.freedesktop.DBus.Error.NameHasNoOwner")
        fail("BlueZ, le service Bluetooth de Linux, n'est pas lancé (sudo systemctl start bluetooth)");
    if (n == "org.freedesktop.DBus.Error.AccessDenied")
        fail("le bus système D-Bus refuse l'accès à BlueZ (la règle de /etc/dbus-1/system.d/bluetooth.conf : être du groupe bluetooth ?)");
    if (n == "org.freedesktop.DBus.Error.NoReply" || n == "org.freedesktop.DBus.Error.Timeout") fail("BlueZ ne répond pas");
    if (n == "org.bluez.Error.NotReady") fail("l'adaptateur " + adapter + " n'est pas prêt (éteint ?)");
    if (n == "org.bluez.Error.NotAuthorized") fail("BlueZ refuse la recherche : pas autorisé");
    if (n == "org.bluez.Error.NotSupported") fail("l'adaptateur " + adapter + " ne sait pas faire cette recherche");
    if (n == "org.bluez.Error.Failed") fail("BlueZ : " + (e.text.empty() ? std::string("échec") : e.text));
    fail("BlueZ : " + n + (e.text.empty() ? std::string() : " (" + e.text + ")"));
}

// Une recherche en cours : la connexion, l'adaptateur, les appareils connus sous lui et leurs propriétés.
struct Discovery {
    Bus bus;
    std::string adapterPath;   // « /org/bluez/hci0 »
    std::string adapterName;   // « hci0 »
    std::map<std::string, Props> devices;
    bool wasDiscovering = false;
    bool started = false;
    Clock::time_point t0;

    Discovery() = default;
    Discovery(const Discovery&) = delete;
    Discovery& operator=(const Discovery&) = delete;
    ~Discovery()
    {
        if (!started) return;
        try {
            bus.call(kBluez, adapterPath, kAdapter1, "StopDiscovery", "", {}, 2000);
        } catch (...) {
            // BlueZ l'arrête de toute façon quand la connexion se ferme
        }
    }

    bool under(const std::string& path) const
    {
        return path.size() > adapterPath.size() + 1 && path.compare(0, adapterPath.size(), adapterPath) == 0 && path[adapterPath.size()] == '/';
    }

    double elapsed() const { return std::chrono::duration<double>(Clock::now() - t0).count(); }

    Clock::time_point deadline(double seconds) const { return t0 + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(seconds)); }
};

struct ManagedAdapter {
    Adapter adapter;
    std::string path;
    Props props;
};

// Les objets que BlueZ gère : ses adaptateurs (rangés par chemin), et les appareils de chacun.
void managedObjects(Bus& bus, std::vector<ManagedAdapter>& adapters, std::map<std::string, Props>* devices)
{
    Message r;
    try {
        r = bus.call(kBluez, "/", kObjectManager, "GetManagedObjects", "", {}, 5000);
    } catch (const CallError& e) {
        bluezFailure(e, "");
    }
    if (r.signature != "a{oa{sa{sv}}}" || r.body.size() != 1) fail("BlueZ répond mal (GetManagedObjects : « " + r.signature + " »)");
    for (const Value& obj : r.body[0].items) {
        const std::string& path = obj.items[0].s;
        for (const Value& itf : obj.items[1].items) {
            const std::string& name = itf.items[0].s;
            if (name == kAdapter1) {
                ManagedAdapter a;
                a.path = path;
                a.props = propsOf(itf.items[1]);
                a.adapter.name = path.substr(path.rfind('/') + 1);
                a.adapter.address = normalAddress(propText(a.props, "Address"));
                adapters.push_back(std::move(a));
            } else if (name == kDevice1 && devices) {
                (*devices)[path] = propsOf(itf.items[1]);
            }
        }
    }
    std::sort(adapters.begin(), adapters.end(), [](const ManagedAdapter& a, const ManagedAdapter& b) { return a.path < b.path; });
}

const char* transportName(Transport t)
{
    switch (t) {
        case Transport::Classic: return "bredr";
        case Transport::Le: return "le";
        default: return "auto";
    }
}

// Ouvre une recherche sur l'adaptateur désigné.
void start(Discovery& d, const std::string& wanted, Transport transport)
{
    std::vector<ManagedAdapter> adapters;
    std::map<std::string, Props> devices;
    managedObjects(d.bus, adapters, &devices);
    std::vector<Adapter> list;
    for (const ManagedAdapter& a : adapters) list.push_back(a.adapter);
    const ManagedAdapter& a = adapters[pick(list, wanted)];
    d.adapterPath = a.path;
    d.adapterName = a.adapter.name;
    if (propText(a.props, "PowerState") == "off-blocked") fail("l'adaptateur " + d.adapterName + " est bloqué (rfkill : le mode avion ?)");
    if (!propBool(a.props, "Powered")) fail("l'adaptateur " + d.adapterName + " est éteint : allumez-le (bluetoothctl power on)");
    d.wasDiscovering = propBool(a.props, "Discovering");
    for (auto& kv : devices)
        if (d.under(kv.first)) d.devices[kv.first] = std::move(kv.second);

    const std::string rule = "type='signal',sender='org.bluez',";
    const std::string rules[] = {rule + "interface='org.freedesktop.DBus.Properties',member='PropertiesChanged',path_namespace='" + d.adapterPath + "'",
                                 rule + "interface='org.freedesktop.DBus.ObjectManager',member='InterfacesAdded'"};
    for (const std::string& r : rules) {
        try {
            d.bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s", {Value::str(r)}, 5000);
        } catch (const CallError& e) {
            fail("le bus système D-Bus refuse d'abonner aux signaux de BlueZ (" + e.name + ")");
        }
    }

    // Le filtre : le transport, et chaque annonce signalée (DuplicateData) ; un BlueZ plus ancien ne connaît pas
    // DuplicateData (InvalidArguments), un très ancien pas le filtre.
    std::vector<Value> filter = {Value::entry(Value::str("Transport"), Value::variant(Value::str(transportName(transport)))),
                                 Value::entry(Value::str("DuplicateData"), Value::variant(Value::flag(true)))};
    for (int attempt = 0; attempt < 2; ++attempt) {
        try {
            d.bus.call(kBluez, d.adapterPath, kAdapter1, "SetDiscoveryFilter", "a{sv}", {Value::array("{sv}", filter)}, 5000);
            break;
        } catch (const CallError& e) {
            if (e.name == "org.bluez.Error.InvalidArguments" && attempt == 0) {
                filter.pop_back();
                continue;
            }
            if (e.name == "org.freedesktop.DBus.Error.UnknownMethod") break;
            bluezFailure(e, d.adapterName);
        }
    }
    try {
        d.bus.call(kBluez, d.adapterPath, kAdapter1, "StartDiscovery", "", {}, 10000);
        d.started = true;   // la nôtre : à arrêter
    } catch (const CallError& e) {
        // InProgress : une recherche est déjà en cours, qui n'est pas celle de cette connexion ; on en écoute les
        // signaux, sans l'arrêter
        if (e.name != "org.bluez.Error.InProgress") bluezFailure(e, d.adapterName);
    }
    d.t0 = Clock::now();
}

// Applique un signal aux appareils connus ; rend le chemin de l'appareil concerné (vide si le signal n'en concerne
// aucun), et les noms des propriétés changées. isNew : l'appareil vient d'apparaître (InterfacesAdded).
std::string apply(Discovery& d, const Message& s, std::vector<std::string>& changed, bool& isNew)
{
    changed.clear();
    isNew = false;
    if (s.iface == kProperties && s.member == "PropertiesChanged" && s.signature == "sa{sv}as") {
        if (s.body[0].s != kDevice1 || !d.under(s.path)) return std::string();
        Props& p = d.devices[s.path];
        for (const Value& e : s.body[1].items) {
            p[e.items[0].s] = e.items[1].unwrapped();
            changed.push_back(e.items[0].s);
        }
        for (const Value& n : s.body[2].items) {
            p.erase(n.s);
            changed.push_back(n.s);
        }
        return s.path;
    }
    if (s.iface == kObjectManager && s.member == "InterfacesAdded" && s.signature == "oa{sa{sv}}") {
        const std::string& path = s.body[0].s;
        if (!d.under(path)) return std::string();
        for (const Value& itf : s.body[1].items) {
            if (itf.items[0].s != kDevice1) continue;
            Props& p = d.devices[path];
            for (auto& kv : propsOf(itf.items[1])) {
                changed.push_back(kv.first);
                p[kv.first] = std::move(kv.second);
            }
            isNew = true;
            return path;
        }
    }
    return std::string();
}

bool contains(const std::vector<std::string>& list, const char* name) { return std::find(list.begin(), list.end(), name) != list.end(); }

Device deviceOf(const Props& p, Transport transport)
{
    Device dev;
    dev.name = propText(p, "Name");
    dev.address = normalAddress(propText(p, "Address"));
    dev.rssi = propDbm(p, "RSSI");
    dev.txPower = propDbm(p, "TxPower");
    if (const Value* c = prop(p, "Class"); c && c->type == 'u') dev.deviceClass = static_cast<std::uint32_t>(c->u);
    if (const Value* a = prop(p, "Appearance"); a && a->type == 'q') dev.appearance = static_cast<std::int32_t>(a->u);
    dev.classic = transport == Transport::Classic || prop(p, "Class") != nullptr;
    dev.le = transport == Transport::Le || prop(p, "AdvertisingFlags") || prop(p, "ManufacturerData") || prop(p, "ServiceData") || prop(p, "TxPower") ||
             prop(p, "Appearance") || propText(p, "AddressType") == "random";
    return dev;
}

std::string manufacturerOf(const Props& p)
{
    const Value* m = prop(p, "ManufacturerData");
    if (!m || m->type != 'a') return std::string();
    std::vector<std::vector<std::uint8_t>> all;
    for (const Value& e : m->items) {
        if (e.type != '{' || e.items[0].type != 'q') continue;
        const Value& data = e.items[1].unwrapped();
        std::vector<std::uint8_t> v = {static_cast<std::uint8_t>(e.items[0].u & 0xFF), static_cast<std::uint8_t>((e.items[0].u >> 8) & 0xFF)};
        if (data.type == 'a') v.insert(v.end(), data.s.begin(), data.s.end());
        all.push_back(std::move(v));
    }
    return manufacturerText(all);
}

std::string serviceDataOf(const Props& p)
{
    const Value* m = prop(p, "ServiceData");
    if (!m || m->type != 'a') return std::string();
    std::vector<std::pair<std::string, std::vector<std::uint8_t>>> all;
    for (const Value& e : m->items) {
        if (e.type != '{' || e.items[0].type != 's') continue;
        const Value& data = e.items[1].unwrapped();
        all.emplace_back(e.items[0].s, data.type == 'a' ? std::vector<std::uint8_t>(data.s.begin(), data.s.end()) : std::vector<std::uint8_t>());
    }
    return serviceDataText(all);
}

std::string uuidsOf(const Props& p)
{
    const Value* u = prop(p, "UUIDs");
    std::vector<std::string> all;
    if (u && u->type == 'a')
        for (const Value& s : u->items)
            if (s.type == 's') all.push_back(s.s);
    return joined(all);
}

}  // namespace

std::vector<Adapter> adapters()
{
    Bus bus;
    std::vector<ManagedAdapter> found;
    managedObjects(bus, found, nullptr);
    std::vector<Adapter> out;
    for (const ManagedAdapter& a : found) out.push_back(a.adapter);
    return out;
}

std::vector<Device> scan(const std::string& adapter, double seconds, Transport transport)
{
    const double duration = checkedSeconds(seconds);
    Discovery d;
    start(d, adapter, transport);
    std::set<std::string> seen;
    if (d.wasDiscovering)   // un autre programme cherchait déjà : ses RSSI sont frais
        for (const auto& kv : d.devices)
            if (prop(kv.second, "RSSI")) seen.insert(kv.first);
    const auto deadline = d.deadline(duration);
    Message s;
    std::vector<std::string> changed;
    bool isNew = false;
    while (d.bus.nextSignal(s, deadline)) {
        const std::string path = apply(d, s, changed, isNew);
        if (!path.empty() && prop(d.devices[path], "RSSI") && (isNew || contains(changed, "RSSI"))) seen.insert(path);
    }
    std::vector<Device> out;
    for (const auto& kv : d.devices) {
        const bool connected = propBool(kv.second, "Connected");
        if (!seen.count(kv.first) && !connected) continue;
        Device dev = deviceOf(kv.second, transport);
        if (!seen.count(kv.first)) dev.rssi = kNaN;
        out.push_back(std::move(dev));
    }
    sortDevices(out);
    return out;
}

Measure measure(const std::string& adapter, const std::string& device, double seconds)
{
    const double duration = checkedSeconds(seconds);
    Discovery d;
    start(d, adapter, Transport::All);
    // Les mesures de chaque appareil : celui qui est désigné par son nom peut ne le dire qu'au bout d'un moment.
    std::map<std::string, std::vector<Sample>> history;
    if (d.wasDiscovering)
        for (const auto& kv : d.devices)
            if (const double r = propDbm(kv.second, "RSSI"); !std::isnan(r)) history[kv.first].push_back({0.0, r});
    const auto deadline = d.deadline(duration);
    Message s;
    std::vector<std::string> changed;
    bool isNew = false;
    while (d.bus.nextSignal(s, deadline)) {
        const std::string path = apply(d, s, changed, isNew);
        if (path.empty()) continue;
        // une annonce, ou une réponse à la recherche : le RSSI change, ou les données reviennent (DuplicateData)
        if (!(isNew || contains(changed, "RSSI") || contains(changed, "ManufacturerData") || contains(changed, "ServiceData"))) continue;
        const double r = propDbm(d.devices[path], "RSSI");
        if (!std::isnan(r)) history[path].push_back({d.elapsed(), r});
    }
    // L'appareil désigné : de ceux qui conviennent, le premier qui a été mesuré, sinon le premier.
    std::string target;
    for (const auto& kv : d.devices) {
        if (!designates(device, propText(kv.second, "Name"), propText(kv.second, "Address"))) continue;
        if (history.count(kv.first)) {
            target = kv.first;
            break;
        }
        if (target.empty()) target = kv.first;
    }
    Measure m;
    if (!target.empty()) {
        const Props& p = d.devices[target];
        m.name = propText(p, "Name");
        m.address = normalAddress(propText(p, "Address"));
        m.samples = history[target];
    }
    return m;
}

std::vector<Advert> listen(const std::string& adapter, double seconds, const std::string& device)
{
    const double duration = checkedSeconds(seconds);
    Discovery d;
    start(d, adapter, Transport::Le);
    std::vector<std::pair<std::string, Advert>> heard;   // le chemin de l'appareil, l'annonce
    const auto deadline = d.deadline(duration);
    Message s;
    std::vector<std::string> changed;
    bool isNew = false;
    static const char* const kAdvertised[] = {"RSSI", "ManufacturerData", "ServiceData", "TxPower", "UUIDs", "Name", "AdvertisingFlags", "AdvertisingData", "Appearance"};
    while (d.bus.nextSignal(s, deadline)) {
        const std::string path = apply(d, s, changed, isNew);
        if (path.empty()) continue;
        bool advertised = isNew;
        for (const char* k : kAdvertised) advertised = advertised || contains(changed, k);
        if (!advertised) continue;
        const Props& p = d.devices[path];
        Advert a;
        a.time = d.elapsed();
        a.address = normalAddress(propText(p, "Address"));
        a.rssi = propDbm(p, "RSSI");
        a.txPower = propDbm(p, "TxPower");
        a.manufacturer = manufacturerOf(p);
        a.serviceData = serviceDataOf(p);
        a.uuids = uuidsOf(p);
        heard.emplace_back(path, std::move(a));
    }
    // Le nom : le dernier connu de l'appareil (souvent dans une réponse à la recherche, après ses premières annonces).
    std::vector<Advert> out;
    for (auto& h : heard) {
        h.second.name = propText(d.devices[h.first], "Name");
        if (!device.empty() && !designates(device, h.second.name, h.second.address)) continue;
        out.push_back(std::move(h.second));
    }
    return out;
}

// --- la connexion GATT (0.58) -----------------------------------------------------------------------------------------

namespace {

constexpr const char* kGattService1 = "org.bluez.GattService1";
constexpr const char* kGattCharacteristic1 = "org.bluez.GattCharacteristic1";

// Les propriétés d'une caractéristique d'après ses drapeaux BlueZ (« read », « notify »…).
std::uint32_t flagsOf(const Props& p)
{
    static const std::pair<const char*, std::uint32_t> kFlags[] = {
        {"broadcast", kPropBroadcast}, {"read", kPropRead},     {"write-without-response", kPropWriteWithoutResponse}, {"write", kPropWrite},
        {"notify", kPropNotify},       {"indicate", kPropIndicate}, {"authenticated-signed-writes", kPropSignedWrite}, {"extended-properties", kPropExtended}};
    std::uint32_t out = 0;
    const Value* f = prop(p, "Flags");
    if (f && f->type == 'a')
        for (const Value& s : f->items)
            for (const auto& k : kFlags)
                if (s.type == 's' && s.s == k.first) out |= k.second;
    return out;
}

// Le code ATT d'une erreur de BlueZ, quand son texte le dit (« Operation failed with ATT error: 0x05 ») ; −1 sinon.
int attCodeOf(const std::string& text)
{
    const std::size_t p = text.find("ATT error: 0x");
    if (p == std::string::npos || p + 15 > text.size()) return -1;
    int v = 0;
    for (std::size_t i = p + 13; i < p + 15; ++i) {
        const char c = text[i];
        const int d = (c >= '0' && c <= '9') ? c - '0' : (c >= 'a' && c <= 'f') ? c - 'a' + 10 : (c >= 'A' && c <= 'F') ? c - 'A' + 10 : -1;
        if (d < 0) return -1;
        v = v * 16 + d;
    }
    return v;
}

class BluezGatt final : public Gatt {
public:
    BluezGatt(const std::string& adapter, const std::string& device, double seconds);
    ~BluezGatt() override
    {
        try {
            close();
        } catch (...) {
            // la connexion au bus se ferme de toute façon
        }
    }

    std::vector<std::uint8_t> read(std::size_t i) override
    {
        alive();
        need(i, kPropRead, "ne se lit pas");
        pump(Clock::now());
        const Message r = call(i, "ReadValue", "a{sv}", {Value::array("{sv}", {})}, "lire");
        if (r.signature != "ay" || r.body.size() != 1) fail("BlueZ répond mal (ReadValue : « " + r.signature + " »)");
        std::vector<std::uint8_t> v(r.body[0].s.begin(), r.body[0].s.end());
        // BlueZ signale la valeur lue comme un changement de « Value », juste avant sa réponse : ce n'est pas une
        // notification, et elle ne va pas dans la file.
        std::deque<Message> before = bus_.takeKept();
        std::size_t echo = before.size();
        for (std::size_t k = 0; k < before.size(); ++k)
            if (valueOf(before[k], paths_[i]) == std::make_pair(true, v)) echo = k;
        for (std::size_t k = 0; k < before.size(); ++k)
            if (k != echo) route(before[k]);
        return v;
    }

    void write(std::size_t i, const std::vector<std::uint8_t>& value, bool withResponse) override
    {
        alive();
        const std::uint32_t p = chars_[i].properties;
        const std::uint32_t wanted = withResponse ? kPropWrite : kPropWriteWithoutResponse;
        if (!(p & wanted)) {
            if (p & (kPropWrite | kPropWriteWithoutResponse))
                fail("la caractéristique " + gattLabel(chars_[i].uuid) + (withResponse ? " ne s'écrit que sans réponse : mettez « avec réponse ? » à faux"
                                                                                     : " ne s'écrit qu'avec réponse : mettez « avec réponse ? » à vrai"));
            need(i, wanted, "ne s'écrit pas");
        }
        pump(Clock::now());
        const std::vector<Value> options = {Value::entry(Value::str("type"), Value::variant(Value::str(withResponse ? "request" : "command")))};
        call(i, "WriteValue", "aya{sv}", {Value::bytes(value), Value::array("{sv}", options)}, "écrire");
    }

    void notify(std::size_t i, bool on) override
    {
        alive();
        if (on == notifying_[i]) return;
        if (on) need(i, kPropNotify | kPropIndicate, "n'envoie ni notifications ni indications");
        pump(Clock::now());
        call(i, on ? "StartNotify" : "StopNotify", "", {}, on ? "activer les notifications de" : "arrêter les notifications de");
        notifying_[i] = on;
    }

    bool next(std::size_t i, int ms, std::vector<std::uint8_t>& value) override
    {
        if (closed_) alive();
        pump(Clock::now());
        if (pop(i, value)) return true;
        if (lost_) alive();
        if (!notifying_[i])
            fail("les notifications de " + gattLabel(chars_[i].uuid) + " ne sont pas activées : « Activer les notifications » d'abord");
        const auto deadline = Clock::now() + std::chrono::milliseconds(ms < 0 ? 0 : ms);
        Message s;
        while (bus_.nextSignal(s, deadline)) {
            route(s);
            if (pop(i, value)) return true;
            if (lost_) alive();
        }
        return false;
    }

    void close() override
    {
        if (closed_) return;
        closed_ = true;
        for (std::size_t i = 0; i < paths_.size(); ++i) {
            if (!notifying_[i] || lost_) continue;
            notifying_[i] = false;
            try {
                bus_.call(kBluez, paths_[i], kGattCharacteristic1, "StopNotify", "", {}, 2000);
            } catch (...) {
                // BlueZ les arrête aussi quand la connexion au bus se ferme
            }
        }
        if (own_) {   // même perdu : un Disconnect de trop est sans effet, une connexion oubliée resterait
            try {
                bus_.call(kBluez, devicePath_, kDevice1, "Disconnect", "", {}, 5000);
            } catch (...) {
                // déjà perdu
            }
        }
    }

private:
    Bus bus_;
    std::string adapterName_, devicePath_;
    bool own_ = false;      // la connexion est la nôtre : Disconnect à la fin
    bool lost_ = false;     // l'appareil s'est déconnecté
    bool closed_ = false;
    std::vector<std::string> paths_;   // le chemin de chaque caractéristique
    std::vector<bool> notifying_;
    std::vector<std::deque<std::vector<std::uint8_t>>> waiting_;
    std::map<std::string, std::size_t> byPath_;

    std::string who() const { return name_.empty() ? address_ : name_; }

    void alive() const
    {
        if (closed_) fail("l'appareil BLE « " + who() + " » est déconnecté : « Connecter un appareil BLE » le reconnecte");
        if (lost_) fail("l'appareil BLE « " + who() + " » s'est déconnecté (hors de portée, éteint ?) : « Connecter un appareil BLE » le reconnecte");
    }

    void need(std::size_t i, std::uint32_t bits, const char* what) const
    {
        if (!(chars_[i].properties & bits))
            fail("la caractéristique " + gattLabel(chars_[i].uuid) + " " + what + " : ses propriétés sont « " + propertiesText(chars_[i].properties) + " »");
    }

    bool pop(std::size_t i, std::vector<std::uint8_t>& value)
    {
        if (waiting_[i].empty()) return false;
        value = std::move(waiting_[i].front());
        waiting_[i].pop_front();
        return true;
    }

    // La valeur d'un signal « Value a changé » de cette caractéristique, s'il en est un.
    static std::pair<bool, std::vector<std::uint8_t>> valueOf(const Message& s, const std::string& path)
    {
        if (s.path != path || s.iface != kProperties || s.member != "PropertiesChanged" || s.signature != "sa{sv}as" || s.body[0].s != kGattCharacteristic1)
            return {false, {}};
        for (const Value& e : s.body[1].items)
            if (e.items[0].s == "Value") {
                const Value& v = e.items[1].unwrapped();
                if (v.type == 'a' && v.signature == "ay") return {true, std::vector<std::uint8_t>(v.s.begin(), v.s.end())};
            }
        return {false, {}};
    }

    // Range un signal : une valeur reçue d'une caractéristique dont les notifications sont activées, l'appareil perdu.
    void route(const Message& s)
    {
        if (s.iface == kProperties && s.member == "PropertiesChanged" && s.signature == "sa{sv}as") {
            if (s.body[0].s == kGattCharacteristic1) {
                const auto it = byPath_.find(s.path);
                if (it == byPath_.end() || !notifying_[it->second]) return;
                const auto v = valueOf(s, s.path);
                if (!v.first) return;
                std::deque<std::vector<std::uint8_t>>& q = waiting_[it->second];
                if (q.size() >= kMaxWaiting) q.pop_front();
                q.push_back(v.second);
            } else if (s.body[0].s == kDevice1 && s.path == devicePath_) {
                for (const Value& e : s.body[1].items) {
                    const Value& v = e.items[1].unwrapped();
                    if (e.items[0].s == "Connected" && v.type == 'b' && v.u == 0) lost_ = true;
                }
            }
        } else if (s.iface == kObjectManager && s.member == "InterfacesRemoved" && s.signature == "oas" && s.body[0].s == devicePath_) {
            for (const Value& n : s.body[1].items)
                if (n.s == kDevice1) lost_ = true;
        }
    }

    // Les signaux arrivés jusqu'à l'échéance (maintenant : ceux déjà là), rangés.
    void pump(Clock::time_point deadline)
    {
        std::deque<Message> kept = bus_.takeKept();
        for (const Message& s : kept) route(s);
        Message s;
        while (bus_.nextSignal(s, deadline)) route(s);
    }

    Props getAll(const std::string& path, const char* iface)
    {
        Message r;
        try {
            r = bus_.call(kBluez, path, kProperties, "GetAll", "s", {Value::str(iface)}, 5000);
        } catch (const CallError& e) {
            if (e.name == "org.freedesktop.DBus.Error.UnknownObject" || e.name == "org.freedesktop.DBus.Error.UnknownInterface")
                fail("l'appareil BLE « " + who() + " » a disparu de BlueZ pendant la connexion");
            bluezFailure(e, adapterName_);
        }
        if (r.signature != "a{sv}" || r.body.size() != 1) fail("BlueZ répond mal (GetAll : « " + r.signature + " »)");
        return propsOf(r.body[0]);
    }

    Message call(std::size_t i, const char* member, const std::string& signature, std::vector<Value> body, const std::string& action)
    {
        const std::string what = action + " " + gattLabel(chars_[i].uuid);
        try {
            return bus_.call(kBluez, paths_[i], kGattCharacteristic1, member, signature, std::move(body), kGattTimeoutMs);
        } catch (const CallError& e) {
            const int att = attCodeOf(e.text);
            char code[16];
            std::snprintf(code, sizeof code, "0x%02x", static_cast<unsigned>(att < 0 ? 0 : att) & 0xFFu);
            if ((att >= 0 && attNeedsPairing(static_cast<std::uint8_t>(att))) || e.name == "org.bluez.Error.NotAuthorized" ||
                e.name == "org.bluez.Error.AuthenticationRequired")
                fail("l'appareil BLE « " + who() + " » demande un appairage pour " + what + " : appairez-le d'abord (bluetoothctl pair " + address_ +
                     "), puis reconnectez-le");
            if (att >= 0) {
                const std::string t = attErrorText(static_cast<std::uint8_t>(att));
                fail("l'appareil BLE « " + who() + " » refuse " + ofAction(what) + " : " + (t.empty() ? std::string("erreur") : t) + " (erreur ATT " + code + ")");
            }
            if (e.name == "org.bluez.Error.NotPermitted") fail("l'appareil BLE « " + who() + " » ne permet pas " + ofAction(what) + (e.text.empty() ? std::string() : " (" + e.text + ")"));
            if (e.name == "org.bluez.Error.NotSupported") fail("l'appareil BLE « " + who() + " » ne sait pas " + what);
            if (e.name == "org.bluez.Error.InProgress") fail("une autre opération est déjà en cours sur " + gattLabel(chars_[i].uuid) + " (" + action + ")");
            if (e.name == "org.bluez.Error.InvalidValueLength") fail("l'appareil BLE « " + who() + " » refuse la taille de la valeur (" + what + ")");
            if (e.name == "org.freedesktop.DBus.Error.UnknownObject" || (e.name == "org.bluez.Error.Failed" && e.text.find("Not connected") != std::string::npos)) {
                lost_ = true;
                alive();
            }
            if (e.name == "org.bluez.Error.Failed") fail("impossible " + ofAction(what) + " (BlueZ : " + (e.text.empty() ? std::string("échec") : e.text) + ")");
            bluezFailure(e, adapterName_);
        } catch (const Failure&) {
            pump(Clock::now());
            alive();
            fail("l'appareil BLE « " + who() + " » ne répond pas en " + std::to_string(kGattTimeoutMs / 1000) + " s (" + what + ")");
        }
    }

    // L'appareil désigné, cherché par une recherche BLE jusqu'à l'échéance ; son chemin.
    std::string search(const std::string& adapter, const std::string& device, Clock::time_point deadline, double seconds)
    {
        Discovery d;
        start(d, adapter, Transport::Le);
        for (const auto& kv : d.devices)
            if (designates(device, propText(kv.second, "Name"), propText(kv.second, "Address"))) return kv.first;
        Message s;
        std::vector<std::string> changed;
        bool isNew = false;
        while (d.bus.nextSignal(s, deadline)) {
            const std::string path = apply(d, s, changed, isNew);
            if (!path.empty() && designates(device, propText(d.devices[path], "Name"), propText(d.devices[path], "Address"))) return path;
        }
        fail("aucun appareil BLE « " + device + " » vu en " + secondsText(seconds) +
             " s : est-il allumé, à portée, et libre ? (un appareil BLE connecté à un téléphone ne s'annonce souvent plus)");
    }

    void connectDevice(Clock::time_point deadline, double seconds)
    {
        const std::string late = "l'appareil BLE « " + who() + " » ne répond pas en " + secondsText(seconds) +
                                 " s : hors de portée, éteint, ou déjà connecté à un autre appareil ?";
        try {
            bus_.call(kBluez, devicePath_, kDevice1, "Connect", "", {}, remainingMs(deadline));
            return;
        } catch (const CallError& e) {
            if (e.name == "org.bluez.Error.AlreadyConnected") {
                own_ = false;
                return;
            }
            if (e.name == "org.bluez.Error.InProgress") {   // une connexion déjà en cours : l'attendre
                while (!propBool(getAll(devicePath_, kDevice1), "Connected")) {
                    if (Clock::now() >= deadline) fail(late);
                    pump((std::min)(deadline, Clock::now() + std::chrono::milliseconds(100)));
                }
                own_ = false;
                return;
            }
            if (e.name == "org.bluez.Error.Failed" || e.name == "org.bluez.Error.NotAvailable")
                fail("l'appareil BLE « " + who() + " » ne répond pas : hors de portée, éteint, ou déjà connecté à un autre appareil ? (BlueZ : " +
                     (e.text.empty() ? std::string("échec") : e.text) + ")");
            if (e.name == "org.freedesktop.DBus.Error.UnknownObject") fail("l'appareil BLE « " + who() + " » a disparu de BlueZ pendant la connexion");
            if (e.name == "org.bluez.Error.NotReady") fail("l'adaptateur " + adapterName_ + " n'est pas prêt (éteint ?)");
            bluezFailure(e, adapterName_);
        } catch (const Failure&) {
            if (Clock::now() < deadline) throw;
            try {   // abandonne la connexion en cours
                bus_.call(kBluez, devicePath_, kDevice1, "Disconnect", "", {}, 2000);
            } catch (...) {
            }
            fail(late);
        }
    }

    // Attend que BlueZ ait lu les services de l'appareil.
    void waitResolved(Clock::time_point deadline, double seconds)
    {
        for (;;) {
            const Props p = getAll(devicePath_, kDevice1);
            if (!propBool(p, "Connected")) fail("l'appareil BLE « " + who() + " » s'est déconnecté pendant la lecture de ses services");
            if (propBool(p, "ServicesResolved")) return;
            if (Clock::now() >= deadline) {
                if (own_) {
                    try {
                        bus_.call(kBluez, devicePath_, kDevice1, "Disconnect", "", {}, 2000);
                    } catch (...) {
                    }
                }
                fail("les services de l'appareil BLE « " + who() + " » ne se lisent pas en " + secondsText(seconds) + " s");
            }
            pump((std::min)(deadline, Clock::now() + std::chrono::milliseconds(100)));
        }
    }

    // Les services et les caractéristiques de l'appareil, rangés par chemin (l'ordre des poignées).
    void readGatt()
    {
        Message r;
        try {
            r = bus_.call(kBluez, "/", kObjectManager, "GetManagedObjects", "", {}, 5000);
        } catch (const CallError& e) {
            bluezFailure(e, adapterName_);
        }
        if (r.signature != "a{oa{sa{sv}}}" || r.body.size() != 1) fail("BlueZ répond mal (GetManagedObjects : « " + r.signature + " »)");
        std::map<std::string, std::string> services;                       // chemin → UUID
        std::map<std::string, std::pair<Props, std::string>> characteristics;   // chemin → propriétés
        const std::string prefix = devicePath_ + "/";
        for (const Value& obj : r.body[0].items) {
            const std::string& path = obj.items[0].s;
            if (path.compare(0, prefix.size(), prefix) != 0) continue;
            for (const Value& itf : obj.items[1].items) {
                const std::string& name = itf.items[0].s;
                if (name == kGattService1) services[path] = normalUuid(propText(propsOf(itf.items[1]), "UUID"));
                else if (name == kGattCharacteristic1) characteristics[path].first = propsOf(itf.items[1]);
            }
        }
        for (const auto& kv : characteristics) {
            const Props& p = kv.second.first;
            const std::string uuid = normalUuid(propText(p, "UUID"));
            if (uuid.empty()) continue;
            const auto svc = services.find(propText(p, "Service"));
            Characteristic c;
            c.service = svc != services.end() ? svc->second : std::string();
            c.uuid = uuid;
            c.properties = flagsOf(p);
            byPath_[kv.first] = chars_.size();
            paths_.push_back(kv.first);
            chars_.push_back(std::move(c));
        }
        notifying_.assign(chars_.size(), false);
        waiting_.resize(chars_.size());
    }
};

// Ce que connect() vérifie avant de parler au système : le délai, l'appareil désigné.
void connectArguments(const std::string& device, double seconds)
{
    if (!(seconds > 0) || seconds > 3600) fail("le délai de connexion doit être de 0 à 3600 secondes (pas 0)");
    if (normalAddress(device).empty() && device.find_first_not_of(" \t") == std::string::npos)
        fail("l'appareil à connecter n'est pas désigné : son adresse (« C0:FF:EE:00:00:01 ») ou son nom");
}

BluezGatt::BluezGatt(const std::string& adapter, const std::string& device, double seconds)
{
    const auto deadline = Clock::now() + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(seconds));
    std::vector<ManagedAdapter> adapters;
    std::map<std::string, Props> devices;
    managedObjects(bus_, adapters, &devices);
    std::vector<Adapter> list;
    for (const ManagedAdapter& a : adapters) list.push_back(a.adapter);
    const ManagedAdapter& a = adapters[pick(list, adapter)];
    adapterName_ = a.adapter.name;
    if (propText(a.props, "PowerState") == "off-blocked") fail("l'adaptateur " + adapterName_ + " est bloqué (rfkill : le mode avion ?)");
    if (!propBool(a.props, "Powered")) fail("l'adaptateur " + adapterName_ + " est éteint : allumez-le (bluetoothctl power on)");
    // l'appareil : connu de BlueZ (une adresse exacte d'abord), sinon cherché
    const std::string under = a.path + "/";
    for (const auto& kv : devices)
        if (kv.first.compare(0, under.size(), under) == 0 && designates(device, propText(kv.second, "Name"), propText(kv.second, "Address"))) {
            devicePath_ = kv.first;
            break;
        }
    if (devicePath_.empty()) devicePath_ = search(adapter, device, deadline, seconds);

    const std::string rule = "type='signal',sender='org.bluez',";
    const std::string rules[] = {rule + "interface='org.freedesktop.DBus.Properties',member='PropertiesChanged',path_namespace='" + devicePath_ + "'",
                                 rule + "interface='org.freedesktop.DBus.ObjectManager',member='InterfacesRemoved'"};
    for (const std::string& r : rules) {
        try {
            bus_.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s", {Value::str(r)}, 5000);
        } catch (const CallError& e) {
            fail("le bus système D-Bus refuse d'abonner aux signaux de BlueZ (" + e.name + ")");
        }
    }
    const Props p = getAll(devicePath_, kDevice1);
    name_ = propText(p, "Name");
    address_ = normalAddress(propText(p, "Address"));
    if (!propBool(p, "Connected")) {
        own_ = true;
        connectDevice(deadline, seconds);
    }
    waitResolved(deadline, seconds);
    readGatt();
}

}  // namespace

std::unique_ptr<Gatt> connect(const std::string& adapter, const std::string& device, double seconds)
{
    connectArguments(device, seconds);
    return std::unique_ptr<Gatt>(new BluezGatt(adapter, device, seconds));
}

#elif defined(FL_BT_WINDOWS)
// ------------------------------------------------------------------------------------------------------------------
// Windows : l'API Bluetooth (les appareils classiques) et WinRT (le BLE)
// ------------------------------------------------------------------------------------------------------------------

// Les types de COM et de WinRT, tels que Windows les passe : un HRESULT a 32 bits, un BOOL aussi.
using Hr = std::int32_t;

struct Guid {
    std::uint32_t d1;
    std::uint16_t d2, d3;
    std::uint8_t d4[8];
};
inline bool sameGuid(const Guid& a, const Guid& b) { return std::memcmp(&a, &b, sizeof a) == 0; }

// --- l'API Bluetooth (bluetoothapis.h, BluetoothApis.dll) ----------------------------------------------------------

struct alignas(8) BtAddress {   // BLUETOOTH_ADDRESS : une union de 8 octets, l'adresse dans les 48 bits de poids faible
    std::uint64_t value;
};
struct RadioParams {   // BLUETOOTH_FIND_RADIO_PARAMS
    std::uint32_t size;
};
struct RadioInfo {   // BLUETOOTH_RADIO_INFO
    std::uint32_t size;
    BtAddress address;
    char16_t name[248];
    std::uint32_t deviceClass;
    std::uint16_t lmpSubversion;
    std::uint16_t manufacturer;
};
struct SystemTime {   // SYSTEMTIME
    std::uint16_t year, month, dayOfWeek, day, hour, minute, second, milliseconds;
};
struct DeviceInfo {   // BLUETOOTH_DEVICE_INFO
    std::uint32_t size;
    BtAddress address;
    std::uint32_t deviceClass;
    std::int32_t connected, remembered, authenticated;
    SystemTime lastSeen, lastUsed;
    char16_t name[248];
};
struct SearchParams {   // BLUETOOTH_DEVICE_SEARCH_PARAMS
    std::uint32_t size;
    std::int32_t returnAuthenticated, returnRemembered, returnUnknown, returnConnected, issueInquiry;
    std::uint8_t timeoutMultiplier;
    void* radio;
};
static_assert(sizeof(RadioInfo) == 520, "BLUETOOTH_RADIO_INFO : 520 octets");
static_assert(offsetof(RadioInfo, name) == 16 && offsetof(RadioInfo, deviceClass) == 512, "BLUETOOTH_RADIO_INFO : ses champs");
static_assert(sizeof(DeviceInfo) == 560, "BLUETOOTH_DEVICE_INFO : 560 octets");
static_assert(offsetof(DeviceInfo, deviceClass) == 16 && offsetof(DeviceInfo, lastSeen) == 32 && offsetof(DeviceInfo, name) == 64,
              "BLUETOOTH_DEVICE_INFO : ses champs");
static_assert(sizeof(SearchParams) == (sizeof(void*) == 8 ? 40 : 32), "BLUETOOTH_DEVICE_SEARCH_PARAMS");

// --- WinRT : les interfaces, méthode par méthode dans l'ordre de leur table (windows.devices.bluetooth.advertisement.idl,
// windows.storage.streams.idl, windows.foundation.collections.idl, robuffer.h) -----------------------------------------

struct Unknown {
    virtual Hr __stdcall QueryInterface(const Guid& iid, void** out) = 0;
    virtual std::uint32_t __stdcall AddRef() = 0;
    virtual std::uint32_t __stdcall Release() = 0;
};

struct Inspectable : Unknown {
    virtual Hr __stdcall GetIids(std::uint32_t* count, Guid** iids) = 0;
    virtual Hr __stdcall GetRuntimeClassName(void** name) = 0;
    virtual Hr __stdcall GetTrustLevel(std::int32_t* level) = 0;
};

struct WinBuffer : Inspectable {   // Windows.Storage.Streams.IBuffer
    virtual Hr __stdcall get_Capacity(std::uint32_t* value) = 0;
    virtual Hr __stdcall get_Length(std::uint32_t* value) = 0;
    virtual Hr __stdcall put_Length(std::uint32_t value) = 0;
};

struct BufferByteAccess : Unknown {   // IBufferByteAccess
    virtual Hr __stdcall Buffer(std::uint8_t** bytes) = 0;
};

struct DataSection : Inspectable {   // IBluetoothLEAdvertisementDataSection
    virtual Hr __stdcall get_DataType(std::uint8_t* value) = 0;
    virtual Hr __stdcall put_DataType(std::uint8_t value) = 0;
    virtual Hr __stdcall get_Data(WinBuffer** value) = 0;
    virtual Hr __stdcall put_Data(WinBuffer* value) = 0;
};

struct SectionVector : Inspectable {   // IVector<BluetoothLEAdvertisementDataSection> : les deux premières méthodes
    virtual Hr __stdcall GetAt(std::uint32_t index, DataSection** item) = 0;
    virtual Hr __stdcall get_Size(std::uint32_t* size) = 0;
};

struct Advertisement : Inspectable {   // IBluetoothLEAdvertisement : jusqu'à DataSections
    virtual Hr __stdcall get_Flags(void** value) = 0;
    virtual Hr __stdcall put_Flags(void* value) = 0;
    virtual Hr __stdcall get_LocalName(void** value) = 0;
    virtual Hr __stdcall put_LocalName(void* value) = 0;
    virtual Hr __stdcall get_ServiceUuids(void** value) = 0;
    virtual Hr __stdcall get_ManufacturerData(void** value) = 0;
    virtual Hr __stdcall get_DataSections(SectionVector** value) = 0;
};

struct ReferenceInt16 : Inspectable {   // IReference<INT16>
    virtual Hr __stdcall get_Value(std::int16_t* value) = 0;
};

struct ReceivedArgs : Inspectable {   // IBluetoothLEAdvertisementReceivedEventArgs
    virtual Hr __stdcall get_RawSignalStrengthInDBm(std::int16_t* value) = 0;
    virtual Hr __stdcall get_BluetoothAddress(std::uint64_t* value) = 0;
    virtual Hr __stdcall get_AdvertisementType(std::int32_t* value) = 0;
    virtual Hr __stdcall get_Timestamp(std::int64_t* value) = 0;
    virtual Hr __stdcall get_Advertisement(Advertisement** value) = 0;
};

struct ReceivedArgs2 : Inspectable {   // IBluetoothLEAdvertisementReceivedEventArgs2 (Windows 10 2004) : les deux premières
    virtual Hr __stdcall get_BluetoothAddressType(std::int32_t* value) = 0;
    virtual Hr __stdcall get_TransmitPowerLevelInDBm(ReferenceInt16** value) = 0;
};

struct StoppedArgs : Inspectable {   // IBluetoothLEAdvertisementWatcherStoppedEventArgs
    virtual Hr __stdcall get_Error(std::int32_t* value) = 0;
};

struct Token {   // EventRegistrationToken
    std::int64_t value;
};

struct Handler : Unknown {   // TypedEventHandler<BluetoothLEAdvertisementWatcher, …>
    virtual Hr __stdcall Invoke(void* sender, void* args) = 0;
};

struct Watcher : Inspectable {   // IBluetoothLEAdvertisementWatcher
    virtual Hr __stdcall get_MinSamplingInterval(std::int64_t* value) = 0;
    virtual Hr __stdcall get_MaxSamplingInterval(std::int64_t* value) = 0;
    virtual Hr __stdcall get_MinOutOfRangeTimeout(std::int64_t* value) = 0;
    virtual Hr __stdcall get_MaxOutOfRangeTimeout(std::int64_t* value) = 0;
    virtual Hr __stdcall get_Status(std::int32_t* value) = 0;
    virtual Hr __stdcall get_ScanningMode(std::int32_t* value) = 0;
    virtual Hr __stdcall put_ScanningMode(std::int32_t value) = 0;
    virtual Hr __stdcall get_SignalStrengthFilter(void** value) = 0;
    virtual Hr __stdcall put_SignalStrengthFilter(void* value) = 0;
    virtual Hr __stdcall get_AdvertisementFilter(void** value) = 0;
    virtual Hr __stdcall put_AdvertisementFilter(void* value) = 0;
    virtual Hr __stdcall Start() = 0;
    virtual Hr __stdcall Stop() = 0;
    virtual Hr __stdcall add_Received(Handler* handler, Token* token) = 0;
    virtual Hr __stdcall remove_Received(Token token) = 0;
    virtual Hr __stdcall add_Stopped(Handler* handler, Token* token) = 0;
    virtual Hr __stdcall remove_Stopped(Token token) = 0;
};

// Les GUID. Ceux des deux délégués sont des IID paramétrés : le SHA-1 de leur signature, comme WinRT les calcule
// (« pinterface({9de1c534-6ae1-11e0-84e1-18a905bcc53f};rc(…BluetoothLEAdvertisementWatcher;{a6ac336f-…});rc(…)) »).
constexpr Guid kIidUnknown = {0x00000000, 0x0000, 0x0000, {0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
constexpr Guid kIidAgile = {0x94ea2b94, 0xe9cc, 0x49e0, {0xc0, 0xff, 0xee, 0x64, 0xca, 0x8f, 0x5b, 0x90}};
constexpr Guid kIidWatcher = {0xa6ac336f, 0xf3d3, 0x4297, {0x8d, 0x6c, 0xc8, 0x1e, 0xa6, 0x62, 0x3f, 0x40}};
constexpr Guid kIidReceivedArgs2 = {0x12d9c87b, 0x0399, 0x5f0e, {0xa3, 0x48, 0x53, 0xb0, 0x2b, 0x6b, 0x16, 0x2e}};
constexpr Guid kIidByteAccess = {0x905a0fef, 0xbc53, 0x11df, {0x8c, 0x49, 0x00, 0x1e, 0x4f, 0xc6, 0x86, 0xda}};
constexpr Guid kIidReceivedHandler = {0x90eb4eca, 0xd465, 0x5ea0, {0xa6, 0x1c, 0x03, 0x3c, 0x8c, 0x5e, 0xce, 0xf2}};
constexpr Guid kIidStoppedHandler = {0x9936a4db, 0xdc99, 0x55c3, {0x9e, 0x9b, 0xbf, 0x48, 0x54, 0xbd, 0x9e, 0xab}};

// --- WinRT : le GATT (0.58) : windows.foundation.idl (IAsyncInfo, IAsyncOperation, IClosable), windows.storage.streams.idl
// (IBufferFactory), windows.devices.bluetooth.idl, windows.devices.bluetooth.genericattributeprofile.idl. Le booléen de
// WinRT a un octet ; une énumération, 32 bits ; un GUID passé par valeur ne change pas le rang des méthodes suivantes.

struct AsyncInfo : Inspectable {   // IAsyncInfo
    virtual Hr __stdcall get_Id(std::uint32_t* value) = 0;
    virtual Hr __stdcall get_Status(std::int32_t* value) = 0;
    virtual Hr __stdcall get_ErrorCode(Hr* value) = 0;
    virtual Hr __stdcall Cancel() = 0;
    virtual Hr __stdcall Close() = 0;
};

struct AsyncOp : Inspectable {   // IAsyncOperation<T>, quel que soit T : GetResults range le résultat
    virtual Hr __stdcall put_Completed(void* handler) = 0;
    virtual Hr __stdcall get_Completed(void** handler) = 0;
    virtual Hr __stdcall GetResults(void* results) = 0;
};

struct Closable : Inspectable {   // IClosable
    virtual Hr __stdcall Close() = 0;
};

struct BufferFactory : Inspectable {   // IBufferFactory
    virtual Hr __stdcall Create(std::uint32_t capacity, WinBuffer** value) = 0;
};

struct ReferenceU8 : Inspectable {   // IReference<UINT8>
    virtual Hr __stdcall get_Value(std::uint8_t* value) = 0;
};

struct VectorView : Inspectable {   // IVectorView<T> : les deux premières
    virtual Hr __stdcall GetAt(std::uint32_t index, void** item) = 0;
    virtual Hr __stdcall get_Size(std::uint32_t* size) = 0;
};

struct RtLeDeviceStatics : Inspectable {   // IBluetoothLEDeviceStatics
    virtual Hr __stdcall FromIdAsync(void* id, AsyncOp** op) = 0;
    virtual Hr __stdcall FromBluetoothAddressAsync(std::uint64_t address, AsyncOp** op) = 0;
    virtual Hr __stdcall GetDeviceSelector(void** value) = 0;
};

struct RtLeDevice : Inspectable {   // IBluetoothLEDevice
    virtual Hr __stdcall get_DeviceId(void** value) = 0;
    virtual Hr __stdcall get_Name(void** value) = 0;
    virtual Hr __stdcall get_GattServices(void** value) = 0;
    virtual Hr __stdcall get_ConnectionStatus(std::int32_t* value) = 0;
    virtual Hr __stdcall get_BluetoothAddress(std::uint64_t* value) = 0;
    virtual Hr __stdcall GetGattService(Guid uuid, void** service) = 0;
    virtual Hr __stdcall add_NameChanged(void* handler, Token* token) = 0;
    virtual Hr __stdcall remove_NameChanged(Token token) = 0;
    virtual Hr __stdcall add_GattServicesChanged(void* handler, Token* token) = 0;
    virtual Hr __stdcall remove_GattServicesChanged(Token token) = 0;
    virtual Hr __stdcall add_ConnectionStatusChanged(Handler* handler, Token* token) = 0;
    virtual Hr __stdcall remove_ConnectionStatusChanged(Token token) = 0;
};

struct RtLeDevice3 : Inspectable {   // IBluetoothLEDevice3 (Windows 10 1703)
    virtual Hr __stdcall get_DeviceAccessInformation(void** value) = 0;
    virtual Hr __stdcall RequestAccessAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall GetGattServicesAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall GetGattServicesWithCacheModeAsync(std::int32_t cacheMode, AsyncOp** op) = 0;
};

struct RtLeDevice4 : Inspectable {   // IBluetoothLEDevice4
    virtual Hr __stdcall get_BluetoothDeviceId(Inspectable** value) = 0;
};

struct RtSessionStatics : Inspectable {   // IGattSessionStatics
    virtual Hr __stdcall FromDeviceIdAsync(Inspectable* deviceId, AsyncOp** op) = 0;
};

struct RtSession : Inspectable {   // IGattSession : jusqu'à MaintainConnection (sa propriété s'écrit avant de se lire)
    virtual Hr __stdcall get_DeviceId(Inspectable** value) = 0;
    virtual Hr __stdcall get_CanMaintainConnection(std::uint8_t* value) = 0;
    virtual Hr __stdcall put_MaintainConnection(std::uint8_t value) = 0;
    virtual Hr __stdcall get_MaintainConnection(std::uint8_t* value) = 0;
};

struct RtServicesResult : Inspectable {   // IGattDeviceServicesResult
    virtual Hr __stdcall get_Status(std::int32_t* value) = 0;
    virtual Hr __stdcall get_ProtocolError(ReferenceU8** value) = 0;
    virtual Hr __stdcall get_Services(VectorView** value) = 0;
};

struct RtService : Inspectable {   // IGattDeviceService
    virtual Hr __stdcall GetCharacteristics(Guid uuid, void** value) = 0;
    virtual Hr __stdcall GetIncludedServices(Guid uuid, void** value) = 0;
    virtual Hr __stdcall get_DeviceId(void** value) = 0;
    virtual Hr __stdcall get_Uuid(Guid* value) = 0;
    virtual Hr __stdcall get_AttributeHandle(std::uint16_t* value) = 0;
};

struct RtService3 : Inspectable {   // IGattDeviceService3 : jusqu'à GetCharacteristicsWithCacheModeAsync
    virtual Hr __stdcall get_DeviceAccessInformation(void** value) = 0;
    virtual Hr __stdcall get_Session(Inspectable** value) = 0;
    virtual Hr __stdcall get_SharingMode(std::int32_t* value) = 0;
    virtual Hr __stdcall RequestAccessAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall OpenAsync(std::int32_t sharingMode, AsyncOp** op) = 0;
    virtual Hr __stdcall GetCharacteristicsAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall GetCharacteristicsWithCacheModeAsync(std::int32_t cacheMode, AsyncOp** op) = 0;
};

struct RtCharacteristicsResult : Inspectable {   // IGattCharacteristicsResult
    virtual Hr __stdcall get_Status(std::int32_t* value) = 0;
    virtual Hr __stdcall get_ProtocolError(ReferenceU8** value) = 0;
    virtual Hr __stdcall get_Characteristics(VectorView** value) = 0;
};

struct RtCharacteristic : Inspectable {   // IGattCharacteristic
    virtual Hr __stdcall GetDescriptors(Guid uuid, void** value) = 0;
    virtual Hr __stdcall get_CharacteristicProperties(std::uint32_t* value) = 0;
    virtual Hr __stdcall get_ProtectionLevel(std::int32_t* value) = 0;
    virtual Hr __stdcall put_ProtectionLevel(std::int32_t value) = 0;
    virtual Hr __stdcall get_UserDescription(void** value) = 0;
    virtual Hr __stdcall get_Uuid(Guid* value) = 0;
    virtual Hr __stdcall get_AttributeHandle(std::uint16_t* value) = 0;
    virtual Hr __stdcall get_PresentationFormats(void** value) = 0;
    virtual Hr __stdcall ReadValueAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall ReadValueWithCacheModeAsync(std::int32_t cacheMode, AsyncOp** op) = 0;
    virtual Hr __stdcall WriteValueAsync(WinBuffer* value, AsyncOp** op) = 0;
    virtual Hr __stdcall WriteValueWithOptionAsync(WinBuffer* value, std::int32_t option, AsyncOp** op) = 0;
    virtual Hr __stdcall ReadClientCharacteristicConfigurationDescriptorAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall WriteClientCharacteristicConfigurationDescriptorAsync(std::int32_t value, AsyncOp** op) = 0;
    virtual Hr __stdcall add_ValueChanged(Handler* handler, Token* token) = 0;
    virtual Hr __stdcall remove_ValueChanged(Token token) = 0;
};

struct RtCharacteristic3 : Inspectable {   // IGattCharacteristic3
    virtual Hr __stdcall GetDescriptorsAsync(AsyncOp** op) = 0;
    virtual Hr __stdcall GetDescriptorsWithCacheModeAsync(std::int32_t cacheMode, AsyncOp** op) = 0;
    virtual Hr __stdcall GetDescriptorsForUuidAsync(Guid uuid, AsyncOp** op) = 0;
    virtual Hr __stdcall GetDescriptorsForUuidWithCacheModeAsync(Guid uuid, std::int32_t cacheMode, AsyncOp** op) = 0;
    virtual Hr __stdcall WriteValueWithResultAsync(WinBuffer* value, AsyncOp** op) = 0;
    virtual Hr __stdcall WriteValueWithResultAndOptionAsync(WinBuffer* value, std::int32_t option, AsyncOp** op) = 0;
    virtual Hr __stdcall WriteClientCharacteristicConfigurationDescriptorWithResultAsync(std::int32_t value, AsyncOp** op) = 0;
};

struct RtReadResult : Inspectable {   // IGattReadResult
    virtual Hr __stdcall get_Status(std::int32_t* value) = 0;
    virtual Hr __stdcall get_Value(WinBuffer** value) = 0;
};

struct RtReadResult2 : Inspectable {   // IGattReadResult2
    virtual Hr __stdcall get_ProtocolError(ReferenceU8** value) = 0;
};

struct RtWriteResult : Inspectable {   // IGattWriteResult
    virtual Hr __stdcall get_Status(std::int32_t* value) = 0;
    virtual Hr __stdcall get_ProtocolError(ReferenceU8** value) = 0;
};

struct RtValueChangedArgs : Inspectable {   // IGattValueChangedEventArgs
    virtual Hr __stdcall get_CharacteristicValue(WinBuffer** value) = 0;
    virtual Hr __stdcall get_Timestamp(std::int64_t* value) = 0;
};

// Les IID du GATT. Ceux des deux délégués sont paramétrés (le SHA-1 de leur signature) :
// TypedEventHandler<GattCharacteristic, GattValueChangedEventArgs> et TypedEventHandler<BluetoothLEDevice, Object>.
constexpr Guid kIidAsyncInfo = {0x00000036, 0x0000, 0x0000, {0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
constexpr Guid kIidClosable = {0x30d5a829, 0x7fa4, 0x4026, {0x83, 0xbb, 0xd7, 0x5b, 0xae, 0x4e, 0xa9, 0x9e}};
constexpr Guid kIidBufferFactory = {0x71af914d, 0xc10f, 0x484b, {0xbc, 0x50, 0x14, 0xbc, 0x62, 0x3b, 0x3a, 0x27}};
constexpr Guid kIidLeDeviceStatics = {0xc8cf1a19, 0xf0b6, 0x4bf0, {0x86, 0x89, 0x41, 0x30, 0x3d, 0xe2, 0xd9, 0xf4}};
constexpr Guid kIidLeDevice3 = {0xaee9e493, 0x44ac, 0x40dc, {0xaf, 0x33, 0xb2, 0xc1, 0x3c, 0x01, 0xca, 0x46}};
constexpr Guid kIidLeDevice4 = {0x2b605031, 0x2248, 0x4b2f, {0xac, 0xf0, 0x7c, 0xee, 0x36, 0xfc, 0x58, 0x70}};
constexpr Guid kIidSessionStatics = {0x2e65b95c, 0x539f, 0x4db7, {0x82, 0xa8, 0x73, 0xbd, 0xbb, 0xf7, 0x3e, 0xbf}};
constexpr Guid kIidService3 = {0xb293a950, 0x0c53, 0x437c, {0xa9, 0xb3, 0x5c, 0x32, 0x10, 0xc6, 0xe5, 0x69}};
constexpr Guid kIidCharacteristic3 = {0x3f3c663e, 0x93d4, 0x406b, {0xb8, 0x17, 0xdb, 0x81, 0xf8, 0xed, 0x53, 0xb3}};
constexpr Guid kIidReadResult2 = {0xa10f50a0, 0xfb43, 0x48af, {0xba, 0xaa, 0x63, 0x8a, 0x5c, 0x63, 0x29, 0xfe}};
constexpr Guid kIidValueChangedHandler = {0xc1f420f6, 0x6292, 0x5760, {0xa2, 0xc9, 0x9d, 0xdf, 0x98, 0x68, 0x3c, 0xfc}};
constexpr Guid kIidStatusChangedHandler = {0xa90661e2, 0x372e, 0x5d1e, {0xbb, 0xbb, 0xb8, 0xa2, 0xce, 0x0e, 0x7c, 0x4d}};

constexpr std::int32_t kUncached = 1;                      // BluetoothCacheMode.Uncached
constexpr std::int32_t kAsyncStarted = 0, kAsyncCompleted = 1, kAsyncError = 3;   // AsyncStatus
constexpr std::int32_t kGattSuccess = 0, kGattUnreachable = 1, kGattProtocolError = 2, kGattAccessDenied = 3;   // GattCommunicationStatus

constexpr Hr kNoInterface = static_cast<Hr>(0x80004002);   // E_NOINTERFACE
constexpr Hr kPointer = static_cast<Hr>(0x80004003);       // E_POINTER
constexpr std::int32_t kActiveScanning = 1;                // BluetoothLEScanningMode.Active
constexpr std::int32_t kMultithreaded = 1;                 // RO_INIT_MULTITHREADED

namespace {

std::string hexCode(std::uint32_t h)
{
    char b[16];
    std::snprintf(b, sizeof b, "0x%08X", static_cast<unsigned>(h));
    return b;
}

// L'UTF-16 de Windows en UTF-8 (une paire de substitution en un caractère ; une moitié seule en U+FFFD).
std::string utf8(const char16_t* w, std::size_t max)
{
    std::string out;
    for (std::size_t i = 0; i < max && w[i]; ++i) {
        std::uint32_t c = w[i];
        if (c >= 0xD800 && c <= 0xDBFF && i + 1 < max && w[i + 1] >= 0xDC00 && w[i + 1] <= 0xDFFF) {
            c = 0x10000 + ((c - 0xD800) << 10) + (static_cast<std::uint32_t>(w[i + 1]) - 0xDC00);
            ++i;
        } else if (c >= 0xD800 && c <= 0xDFFF) {
            c = 0xFFFD;
        }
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

template <class F>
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

// L'API Bluetooth, cherchée une fois pour toutes ; jamais rendue.
struct BtApi {
    void*(__stdcall* findFirstRadio)(const RadioParams*, void** radio) = nullptr;
    std::int32_t(__stdcall* findNextRadio)(void* find, void** radio) = nullptr;
    std::int32_t(__stdcall* findRadioClose)(void* find) = nullptr;
    std::uint32_t(__stdcall* radioInfo)(void* radio, RadioInfo* info) = nullptr;
    void*(__stdcall* findFirstDevice)(const SearchParams*, DeviceInfo*) = nullptr;
    std::int32_t(__stdcall* findNextDevice)(void* find, DeviceInfo*) = nullptr;
    std::int32_t(__stdcall* findDeviceClose)(void* find) = nullptr;
};

const BtApi& btApi()
{
    static const BtApi* const a = [] {
        BtApi* r = new BtApi;
        HMODULE m = systemLibrary(L"BluetoothApis.dll");
        if (!m) m = systemLibrary(L"bthprops.cpl");
        r->findFirstRadio = symbol<decltype(r->findFirstRadio)>(m, "BluetoothFindFirstRadio");
        r->findNextRadio = symbol<decltype(r->findNextRadio)>(m, "BluetoothFindNextRadio");
        r->findRadioClose = symbol<decltype(r->findRadioClose)>(m, "BluetoothFindRadioClose");
        r->radioInfo = symbol<decltype(r->radioInfo)>(m, "BluetoothGetRadioInfo");
        r->findFirstDevice = symbol<decltype(r->findFirstDevice)>(m, "BluetoothFindFirstDevice");
        r->findNextDevice = symbol<decltype(r->findNextDevice)>(m, "BluetoothFindNextDevice");
        r->findDeviceClose = symbol<decltype(r->findDeviceClose)>(m, "BluetoothFindDeviceClose");
        return static_cast<const BtApi*>(r);
    }();
    if (!a->findFirstRadio || !a->findNextRadio || !a->findRadioClose || !a->radioInfo || !a->findFirstDevice || !a->findNextDevice || !a->findDeviceClose)
        fail("l'API Bluetooth est absente de ce Windows (BluetoothApis.dll)");
    return *a;
}

// Les radios : leur description, et leur poignée (à refermer).
struct Radio {
    Adapter adapter;
    void* handle = nullptr;
};

class Radios {
public:
    Radios()
    {
        const BtApi& api = btApi();
        RadioParams p;
        p.size = sizeof p;
        void* radio = nullptr;
        void* find = api.findFirstRadio(&p, &radio);
        if (!find) return;   // ERROR_NO_MORE_ITEMS : aucune radio
        for (;;) {
            Radio r;
            r.handle = radio;
            RadioInfo info;
            std::memset(&info, 0, sizeof info);
            info.size = sizeof info;
            if (api.radioInfo(radio, &info) == 0) {
                r.adapter.name = utf8(info.name, 248);
                r.adapter.address = addressText(info.address.value);
            }
            list.push_back(std::move(r));
            radio = nullptr;
            if (!api.findNextRadio(find, &radio)) break;
        }
        api.findRadioClose(find);
    }
    Radios(const Radios&) = delete;
    Radios& operator=(const Radios&) = delete;
    ~Radios()
    {
        for (Radio& r : list)
            if (r.handle) CloseHandle(r.handle);
    }
    std::vector<Adapter> adapters() const
    {
        std::vector<Adapter> out;
        for (const Radio& r : list) out.push_back(r.adapter);
        return out;
    }
    std::vector<Radio> list;
};

// Les appareils classiques que Windows connaît (sans recherche), ou ceux d'une recherche de `multiplier` × 1,28 s.
std::vector<DeviceInfo> classicDevices(void* radio, std::uint8_t multiplier)
{
    const BtApi& api = btApi();
    SearchParams p;
    std::memset(&p, 0, sizeof p);
    p.size = sizeof p;
    p.returnAuthenticated = 1;
    p.returnRemembered = 1;
    p.returnUnknown = 1;
    p.returnConnected = 1;
    p.issueInquiry = multiplier > 0 ? 1 : 0;
    p.timeoutMultiplier = multiplier;
    p.radio = radio;
    std::vector<DeviceInfo> out;
    DeviceInfo info;
    std::memset(&info, 0, sizeof info);
    info.size = sizeof info;
    void* find = api.findFirstDevice(&p, &info);
    if (!find) {
        const DWORD e = GetLastError();
        if (e == ERROR_NO_MORE_ITEMS) return out;
        fail("la recherche Bluetooth classique échoue (erreur " + std::to_string(static_cast<unsigned long>(e)) + ")");
    }
    for (;;) {
        out.push_back(info);
        std::memset(&info, 0, sizeof info);
        info.size = sizeof info;
        if (!api.findNextDevice(find, &info)) break;
    }
    api.findDeviceClose(find);
    return out;
}

// --- le BLE ---------------------------------------------------------------------------------------------------------

// combase.dll : WinRT, cherché une fois pour toutes ; jamais rendu. Les deux dernières servent au GATT (0.58).
struct RtApi {
    Hr(__stdcall* roInitialize)(std::int32_t type) = nullptr;
    void(__stdcall* roUninitialize)() = nullptr;
    Hr(__stdcall* activate)(void* classId, Inspectable** instance) = nullptr;
    Hr(__stdcall* createString)(const char16_t* text, std::uint32_t length, void** string) = nullptr;
    Hr(__stdcall* deleteString)(void* string) = nullptr;
    Hr(__stdcall* getFactory)(void* classId, const Guid& iid, void** factory) = nullptr;
    const char16_t*(__stdcall* stringBuffer)(void* string, std::uint32_t* length) = nullptr;
};

const RtApi* rtApi()
{
    static const RtApi* const a = [] {
        RtApi* r = new RtApi;
        const HMODULE m = systemLibrary(L"combase.dll");
        r->roInitialize = symbol<decltype(r->roInitialize)>(m, "RoInitialize");
        r->roUninitialize = symbol<decltype(r->roUninitialize)>(m, "RoUninitialize");
        r->activate = symbol<decltype(r->activate)>(m, "RoActivateInstance");
        r->createString = symbol<decltype(r->createString)>(m, "WindowsCreateString");
        r->deleteString = symbol<decltype(r->deleteString)>(m, "WindowsDeleteString");
        r->getFactory = symbol<decltype(r->getFactory)>(m, "RoGetActivationFactory");
        r->stringBuffer = symbol<decltype(r->stringBuffer)>(m, "WindowsGetStringRawBuffer");
        return static_cast<const RtApi*>(r);
    }();
    return (a->roInitialize && a->roUninitialize && a->activate && a->createString && a->deleteString) ? a : nullptr;
}

// Une annonce reçue, telle que le fil du BLE la garde.
struct Heard {
    double time = 0;
    std::uint64_t address = 0;
    double rssi = 0;
    double txPower = 0;
    AdFields fields;
};

// Ce que partagent le fil du BLE et ses deux gestionnaires d'événements. WinRT garde une référence à un gestionnaire
// tant qu'un événement est en cours, même après remove_Received : chacun garde donc une référence à cet état, qui ne
// disparaît qu'avec la dernière.
class Shared {
public:
    Shared()
    {
        InitializeCriticalSection(&lock_);
        stopped = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    }
    Shared(const Shared&) = delete;
    Shared& operator=(const Shared&) = delete;

    void retain() { ++refs_; }
    void release()
    {
        if (--refs_ == 0) delete this;
    }

    // Une annonce (sur un fil de Windows) : jamais d'exception vers WinRT.
    void received(ReceivedArgs* args)
    {
        try {
            Heard h;
            h.time = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            std::int16_t rssi = 0;
            h.rssi = (args->get_RawSignalStrengthInDBm(&rssi) >= 0) ? static_cast<double>(rssi) : kNaN;
            if (args->get_BluetoothAddress(&h.address) < 0) h.address = 0;
            h.txPower = kNaN;
            ReceivedArgs2* args2 = nullptr;
            if (args->QueryInterface(kIidReceivedArgs2, reinterpret_cast<void**>(&args2)) >= 0 && args2) {
                ReferenceInt16* ref = nullptr;
                if (args2->get_TransmitPowerLevelInDBm(&ref) >= 0 && ref) {
                    std::int16_t tx = 0;
                    if (ref->get_Value(&tx) >= 0) h.txPower = tx;
                    ref->Release();
                }
                args2->Release();
            }
            Advertisement* ad = nullptr;
            if (args->get_Advertisement(&ad) >= 0 && ad) {
                SectionVector* sections = nullptr;
                if (ad->get_DataSections(&sections) >= 0 && sections) {
                    std::uint32_t n = 0;
                    if (sections->get_Size(&n) < 0) n = 0;
                    for (std::uint32_t i = 0; i < n && i < 256; ++i) {
                        DataSection* section = nullptr;
                        if (sections->GetAt(i, &section) < 0 || !section) continue;
                        std::uint8_t type = 0;
                        WinBuffer* buffer = nullptr;
                        if (section->get_DataType(&type) >= 0 && section->get_Data(&buffer) >= 0 && buffer) {
                            std::uint32_t length = 0;
                            BufferByteAccess* access = nullptr;
                            std::uint8_t* bytes = nullptr;
                            if (buffer->get_Length(&length) >= 0 && buffer->QueryInterface(kIidByteAccess, reinterpret_cast<void**>(&access)) >= 0 && access) {
                                if (access->Buffer(&bytes) >= 0 && (bytes || length == 0) && length <= 1650) addSection(h.fields, type, bytes, length);
                                access->Release();
                            }
                            buffer->Release();
                        }
                        section->Release();
                    }
                    sections->Release();
                }
                ad->Release();
            }
            EnterCriticalSection(&lock_);
            if (!closed_) heard_.push_back(std::move(h));
            LeaveCriticalSection(&lock_);
        } catch (...) {
            EnterCriticalSection(&lock_);
            memory_ = true;
            LeaveCriticalSection(&lock_);
        }
    }

    // La fin de l'écoute (sur un fil de Windows) : l'erreur qui l'a arrêtée, 0 si c'est Stop.
    void stoppedWith(std::int32_t error)
    {
        EnterCriticalSection(&lock_);
        if (stopError_ < 0) stopError_ = error;
        LeaveCriticalSection(&lock_);
        SetEvent(stopped);
    }

    // Ce qui a été entendu ; les annonces qui arrivent ensuite sont ignorées.
    std::vector<Heard> close(std::int32_t& stopError, bool& memory)
    {
        EnterCriticalSection(&lock_);
        closed_ = true;
        std::vector<Heard> out = std::move(heard_);
        heard_.clear();
        stopError = stopError_;
        memory = memory_;
        LeaveCriticalSection(&lock_);
        return out;
    }

    HANDLE stopped = nullptr;
    std::chrono::steady_clock::time_point t0 = std::chrono::steady_clock::now();

private:
    ~Shared()
    {
        if (stopped) CloseHandle(stopped);
        DeleteCriticalSection(&lock_);
    }
    std::atomic<long> refs_{1};
    CRITICAL_SECTION lock_;
    bool closed_ = false;
    bool memory_ = false;
    std::int32_t stopError_ = -1;
    std::vector<Heard> heard_;
};

// Les deux gestionnaires d'événements : des objets COM agiles (IAgileObject), appelés sur un fil de Windows.
template <bool kReceived>
class EventHandler final : public Handler {
public:
    explicit EventHandler(Shared* s) : shared_(s) { shared_->retain(); }
    EventHandler(const EventHandler&) = delete;
    EventHandler& operator=(const EventHandler&) = delete;

    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (!out) return kPointer;
        if (sameGuid(iid, kIidUnknown) || sameGuid(iid, kIidAgile) || sameGuid(iid, kReceived ? kIidReceivedHandler : kIidStoppedHandler)) {
            *out = static_cast<Handler*>(this);
            AddRef();
            return 0;
        }
        *out = nullptr;
        return kNoInterface;
    }
    std::uint32_t __stdcall AddRef() override { return ++refs_; }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = --refs_;
        if (r == 0) delete this;
        return r;
    }
    Hr __stdcall Invoke(void*, void* args) override
    {
        if (kReceived) {
            if (args) shared_->received(static_cast<ReceivedArgs*>(args));
        } else {
            std::int32_t error = 4;   // OtherError
            if (args && static_cast<StoppedArgs*>(args)->get_Error(&error) < 0) error = 4;
            shared_->stoppedWith(error);
        }
        return 0;
    }

private:
    ~EventHandler() { shared_->release(); }
    std::atomic<std::uint32_t> refs_{1};
    Shared* shared_;
};

// Ce que dit une erreur de BluetoothError (Windows.Devices.Bluetooth), en clair.
std::string bluetoothError(std::int32_t e)
{
    switch (e) {
        case 1: return "le Bluetooth est éteint, ou il n'y a pas de radio Bluetooth (Paramètres > Bluetooth et appareils)";
        case 2: return "la radio Bluetooth est occupée par un autre programme";
        case 3: return "l'appareil n'est pas connecté";
        case 5: return "le Bluetooth est désactivé par une stratégie de Windows";
        case 6: return "la radio Bluetooth ne sait pas écouter les annonces BLE";
        case 7: return "le Bluetooth est désactivé (Paramètres > Bluetooth et appareils)";
        case 8: return "Windows demande votre accord pour le Bluetooth (Paramètres > Confidentialité et sécurité)";
        case 9: return "cette radio Bluetooth ne fait pas de BLE";
        default: return "l'écoute BLE s'est arrêtée (erreur " + std::to_string(e) + ")";
    }
}

std::string winrtError(Hr h)
{
    switch (static_cast<std::uint32_t>(h)) {
        case 0x80040154u: return "le BLE demande Windows 10 ou plus récent (la classe WinRT n'est pas enregistrée)";
        case 0x80070005u: return "Windows refuse l'accès au Bluetooth";
        case 0x8007048Fu:
        case 0x800710DFu: return "pas de radio Bluetooth";
        case 0x80070015u: return "la radio Bluetooth n'est pas prête";
        default: return "erreur WinRT " + hexCode(static_cast<std::uint32_t>(h));
    }
}

// L'écoute BLE, sur un fil à elle (MTA) : le fil la démarre, attend la durée (ou son arrêt), l'arrête, et range tout.
struct WatchJob {
    double seconds = 0;
    Shared* shared = nullptr;
    std::string error;   // ce qui l'a empêchée

    void run()
    {
        const RtApi* rt = rtApi();
        if (!rt) {
            error = "le BLE demande Windows 8 ou plus récent (combase.dll, WinRT)";
            return;
        }
        const Hr init = rt->roInitialize(kMultithreaded);
        if (init < 0) {
            error = "WinRT ne s'ouvre pas sur ce fil : " + hexCode(static_cast<std::uint32_t>(init));
            return;
        }
        watch(*rt);
        rt->roUninitialize();
    }

    void watch(const RtApi& rt)
    {
        static const char16_t kClass[] = u"Windows.Devices.Bluetooth.Advertisement.BluetoothLEAdvertisementWatcher";
        void* name = nullptr;
        Hr h = rt.createString(kClass, static_cast<std::uint32_t>(sizeof kClass / sizeof kClass[0] - 1), &name);
        if (h < 0) {
            error = winrtError(h);
            return;
        }
        Inspectable* instance = nullptr;
        h = rt.activate(name, &instance);
        rt.deleteString(name);
        if (h < 0 || !instance) {
            error = winrtError(h);
            return;
        }
        Watcher* w = nullptr;
        h = instance->QueryInterface(kIidWatcher, reinterpret_cast<void**>(&w));
        instance->Release();
        if (h < 0 || !w) {
            error = winrtError(h);
            return;
        }
        w->put_ScanningMode(kActiveScanning);   // les réponses aux recherches aussi : souvent le nom
        auto* received = new EventHandler<true>(shared);
        auto* stopped = new EventHandler<false>(shared);
        Token receivedToken{0}, stoppedToken{0};
        const Hr r1 = w->add_Received(received, &receivedToken);
        const Hr r2 = w->add_Stopped(stopped, &stoppedToken);
        received->Release();   // le watcher garde les siennes
        stopped->Release();
        if (r1 < 0 || r2 < 0) {
            error = winrtError(r1 < 0 ? r1 : r2);
        } else {
            shared->t0 = std::chrono::steady_clock::now();
            h = w->Start();
            if (h < 0) {
                error = winrtError(h);
            } else {
                const double ms = seconds * 1000.0;
                WaitForSingleObject(shared->stopped, static_cast<DWORD>(ms < 4.0e9 ? ms : 4.0e9));   // jusqu'à la fin, ou un arrêt
                w->Stop();
                WaitForSingleObject(shared->stopped, 2000);
            }
        }
        if (r1 >= 0) w->remove_Received(receivedToken);
        if (r2 >= 0) w->remove_Stopped(stoppedToken);
        w->Release();
    }
};

DWORD WINAPI watchThread(LPVOID p)
{
    static_cast<WatchJob*>(p)->run();
    return 0;
}

// Une écoute BLE en cours : lancée à la construction, attendue par finish().
class BleWatch {
public:
    explicit BleWatch(double seconds)
    {
        job_ = new WatchJob;
        job_->seconds = seconds;
        job_->shared = new Shared;
        job_->shared->retain();   // une pour le fil, une pour nous
        thread_ = CreateThread(nullptr, 0, watchThread, job_, 0, nullptr);
        if (!thread_) {
            job_->shared->release();
            job_->shared->release();
            delete job_;
            job_ = nullptr;
            fail("le fil de l'écoute BLE ne démarre pas");
        }
    }
    BleWatch(const BleWatch&) = delete;
    BleWatch& operator=(const BleWatch&) = delete;
    ~BleWatch()
    {
        if (job_) finish(nullptr);
    }

    // Les annonces ; Failure si l'écoute n'a pas pu se faire. Le fil qui ne finit pas garde son état (jamais rendu).
    std::vector<Heard> finish(std::string* error)
    {
        const double ms = job_->seconds * 1000.0 + 10000.0;
        const bool ended = WaitForSingleObject(thread_, static_cast<DWORD>(ms < 4.0e9 ? ms : 4.0e9)) == WAIT_OBJECT_0;
        CloseHandle(thread_);
        thread_ = nullptr;
        std::int32_t stopError = -1;
        bool memory = false;
        std::vector<Heard> heard = job_->shared->close(stopError, memory);
        std::string e;
        if (!ended) e = "l'écoute BLE ne s'arrête pas";
        else if (!job_->error.empty()) e = job_->error;
        else if (stopError > 0) e = bluetoothError(stopError);
        else if (memory) e = "pas assez de mémoire pour les annonces BLE";
        if (ended) {
            job_->shared->release();
            job_->shared->release();
            delete job_;
        }
        job_ = nullptr;
        if (error) *error = e;
        return heard;
    }

private:
    WatchJob* job_ = nullptr;
    HANDLE thread_ = nullptr;
};

// Ce qu'on sait d'un appareil BLE d'après ses annonces.
struct LeDevice {
    std::string name;
    double rssi = kNaN;
    double txPower = kNaN;
    std::int32_t appearance = -1;
};

std::map<std::uint64_t, LeDevice> leDevices(const std::vector<Heard>& heard)
{
    std::map<std::uint64_t, LeDevice> out;
    for (const Heard& h : heard) {
        if (h.address == 0) continue;   // une annonce anonyme
        LeDevice& d = out[h.address];
        if (!h.fields.name.empty() && (d.name.empty() || !h.fields.shortName)) d.name = h.fields.name;
        if (!std::isnan(h.rssi)) d.rssi = h.rssi;
        if (!std::isnan(h.txPower)) d.txPower = h.txPower;
        else if (h.fields.hasTxPower) d.txPower = h.fields.txPower;
        if (h.fields.appearance >= 0) d.appearance = h.fields.appearance;
    }
    return out;
}

std::uint8_t multiplierOf(double seconds)
{
    const double m = std::ceil(seconds / 1.28);
    return static_cast<std::uint8_t>(m < 1 ? 1 : (m > 48 ? 48 : m));
}

bool sameTime(const SystemTime& a, const SystemTime& b) { return std::memcmp(&a, &b, sizeof a) == 0; }

}  // namespace

std::vector<Adapter> adapters()
{
    const Radios radios;
    return radios.adapters();
}

std::vector<Device> scan(const std::string& adapter, double seconds, Transport transport)
{
    const double duration = checkedSeconds(seconds);
    const Radios radios;
    const std::size_t index = pick(radios.adapters(), adapter);
    void* radio = adapter.empty() ? nullptr : radios.list[index].handle;   // vide : toutes les radios
    std::map<std::string, Device> found;   // par adresse

    std::unique_ptr<BleWatch> ble;
    if (transport != Transport::Classic) ble.reset(new BleWatch(duration));

    if (transport != Transport::Le) {
        // Les appareils déjà connus et leur dernière apparition, puis une recherche : ceux qu'elle a vus ont changé
        // d'apparition, ou sont nouveaux. Windows ne dit pas leur RSSI.
        std::map<std::uint64_t, SystemTime> before;
        std::vector<DeviceInfo> known;
        try {
            known = classicDevices(radio, 0);
            for (const DeviceInfo& i : known) before[i.address.value] = i.lastSeen;
            const std::vector<DeviceInfo> now = classicDevices(radio, multiplierOf(duration));
            for (const DeviceInfo& i : now) {
                const auto it = before.find(i.address.value);
                const bool seen = it == before.end() || !sameTime(it->second, i.lastSeen);
                if (!seen && !i.connected) continue;
                Device d;
                d.name = utf8(i.name, 248);
                d.address = addressText(i.address.value);
                d.rssi = kNaN;
                d.txPower = kNaN;
                d.classic = true;
                d.deviceClass = i.deviceClass;
                found[d.address] = d;
            }
        } catch (...) {
            if (ble) ble->finish(nullptr);
            throw;
        }
    }

    if (ble) {
        std::string error;
        const std::vector<Heard> heard = ble->finish(&error);
        if (!error.empty()) fail(error);
        for (const auto& kv : leDevices(heard)) {
            const std::string address = addressText(kv.first);
            Device& d = found[address];
            if (d.address.empty()) {
                d.address = address;
                d.rssi = kNaN;
                d.txPower = kNaN;
            }
            if (d.name.empty()) d.name = kv.second.name;
            d.le = true;
            d.rssi = kv.second.rssi;
            if (!std::isnan(kv.second.txPower)) d.txPower = kv.second.txPower;
            d.appearance = kv.second.appearance;
        }
    }
    std::vector<Device> out;
    for (auto& kv : found) out.push_back(std::move(kv.second));
    sortDevices(out);
    return out;
}

Measure measure(const std::string& adapter, const std::string& device, double seconds)
{
    const double duration = checkedSeconds(seconds);
    {
        const Radios radios;
        pick(radios.adapters(), adapter);
    }
    BleWatch ble(duration);
    std::string error;
    const std::vector<Heard> heard = ble.finish(&error);
    if (!error.empty()) fail(error);
    const std::map<std::uint64_t, LeDevice> devices = leDevices(heard);
    Measure m;
    for (const auto& kv : devices) {
        if (!designates(device, kv.second.name, addressText(kv.first))) continue;
        m.name = kv.second.name;
        m.address = addressText(kv.first);
        for (const Heard& h : heard)
            if (h.address == kv.first && !std::isnan(h.rssi)) m.samples.push_back({h.time, h.rssi});
        return m;
    }
    // Pas vu en BLE : un appareil classique connu de Windows n'a pas de RSSI ici.
    for (const DeviceInfo& i : classicDevices(nullptr, 0)) {
        const std::string name = utf8(i.name, 248);
        if (designates(device, name, addressText(i.address.value)))
            fail("« " + (name.empty() ? addressText(i.address.value) : name) +
                 " » est un appareil Bluetooth classique : Windows n'en donne pas le RSSI, seulement celui des appareils BLE");
    }
    return m;
}

std::vector<Advert> listen(const std::string& adapter, double seconds, const std::string& device)
{
    const double duration = checkedSeconds(seconds);
    {
        const Radios radios;
        pick(radios.adapters(), adapter);
    }
    BleWatch ble(duration);
    std::string error;
    const std::vector<Heard> heard = ble.finish(&error);
    if (!error.empty()) fail(error);
    const std::map<std::uint64_t, LeDevice> devices = leDevices(heard);
    std::vector<Advert> out;
    for (const Heard& h : heard) {
        if (h.address == 0) continue;
        Advert a;
        a.time = h.time;
        a.address = addressText(h.address);
        const auto it = devices.find(h.address);
        a.name = it != devices.end() ? it->second.name : std::string();
        if (!device.empty() && !designates(device, a.name, a.address)) continue;
        a.rssi = h.rssi;
        a.txPower = !std::isnan(h.txPower) ? h.txPower : (h.fields.hasTxPower ? static_cast<double>(h.fields.txPower) : kNaN);
        a.manufacturer = manufacturerText(h.fields.manufacturer);
        a.serviceData = serviceDataText(h.fields.serviceData);
        a.uuids = joined(h.fields.uuids);
        out.push_back(std::move(a));
    }
    return out;
}

// --- la connexion GATT (0.58) -----------------------------------------------------------------------------------------

namespace {

// Un pointeur COM rendu à la fin de sa portée.
template <class T>
class Held {
public:
    Held() = default;
    explicit Held(T* p) : p_(p) {}
    Held(const Held&) = delete;
    Held& operator=(const Held&) = delete;
    ~Held()
    {
        if (p_) p_->Release();
    }
    T* get() const { return p_; }
    T* operator->() const { return p_; }
    explicit operator bool() const { return p_ != nullptr; }
    T** out()
    {
        if (p_) p_->Release();
        p_ = nullptr;
        return &p_;
    }
    void** outVoid() { return reinterpret_cast<void**>(out()); }
    T* release()
    {
        T* p = p_;
        p_ = nullptr;
        return p;
    }

private:
    T* p_ = nullptr;
};

// L'interface demandée d'un objet ; nulle s'il ne l'a pas.
template <class T>
T* asA(Unknown* o, const Guid& iid)
{
    void* p = nullptr;
    if (!o || o->QueryInterface(iid, &p) < 0) return nullptr;
    return static_cast<T*>(p);
}

std::string guidText(const Guid& g)
{
    char b[40];
    std::snprintf(b, sizeof b, "%08x-%04x-%04x-%02x%02x-%02x%02x%02x%02x%02x%02x", static_cast<unsigned>(g.d1), static_cast<unsigned>(g.d2),
                  static_cast<unsigned>(g.d3), g.d4[0], g.d4[1], g.d4[2], g.d4[3], g.d4[4], g.d4[5], g.d4[6], g.d4[7]);
    return b;
}

std::string hstringText(const RtApi& rt, void* s)
{
    if (!s) return std::string();
    std::uint32_t n = 0;
    const char16_t* p = rt.stringBuffer(s, &n);
    std::string out = p ? utf8(p, n) : std::string();
    rt.deleteString(s);
    return out;
}

// Les octets d'un IBuffer de WinRT.
std::vector<std::uint8_t> bufferBytes(WinBuffer* b)
{
    std::vector<std::uint8_t> out;
    if (!b) return out;
    std::uint32_t length = 0;
    Held<BufferByteAccess> access(asA<BufferByteAccess>(b, kIidByteAccess));
    std::uint8_t* bytes = nullptr;
    if (b->get_Length(&length) < 0 || !access || access->Buffer(&bytes) < 0 || (!bytes && length > 0)) fail("Windows rend une valeur illisible");
    out.assign(bytes, bytes + length);
    return out;
}

// Une erreur de WinRT dans une opération du GATT, en clair.
std::string gattHr(Hr h)
{
    const std::uint32_t u = static_cast<std::uint32_t>(h);
    if ((u & 0xFFFF0000u) == 0x80650000u) {   // E_BLUETOOTH_ATT_… : l'erreur ATT de l'appareil
        const std::uint8_t att = static_cast<std::uint8_t>(u & 0xFF);
        const std::string t = attErrorText(att);
        char code[16];
        std::snprintf(code, sizeof code, "0x%02x", static_cast<unsigned>(att));
        return "l'appareil refuse : " + (t.empty() ? std::string("erreur") : t) + " (erreur ATT " + code + ")";
    }
    switch (u) {
        case 0x80070005u: return "Windows refuse l'accès à l'appareil (Paramètres > Confidentialité et sécurité > Bluetooth ?)";
        case 0x800704C7u: return "opération annulée";
        case 0x8007048Fu: return "l'appareil n'est pas connecté";
        case 0x80070490u: return "l'appareil est introuvable";
        case 0x80000013u: return "la connexion est fermée";
        default: return winrtError(h);
    }
}

// Ce qui s'attend trop longtemps.
struct Late : Failure {
    using Failure::Failure;
};

// Attend une opération asynchrone (au plus ms millisecondes) et range son résultat ; l'opération est rendue dans tous
// les cas. Late si elle ne finit pas à temps (elle est alors annulée).
void await(AsyncOp* op, void* result, long long ms, const std::string& what)
{
    Held<AsyncOp> held(op);
    if (!op) fail(what + " : Windows ne rend pas d'opération");
    Held<AsyncInfo> info(asA<AsyncInfo>(op, kIidAsyncInfo));
    if (!info) fail(what + " : Windows rend une opération illisible");
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms < 0 ? 0 : ms);
    std::int32_t status = kAsyncStarted;
    for (;;) {
        if (info->get_Status(&status) < 0) status = kAsyncError;
        if (status != kAsyncStarted || std::chrono::steady_clock::now() >= deadline) break;
        Sleep(5);
    }
    if (status == kAsyncStarted) {
        info->Cancel();
        for (int k = 0; k < 400 && info->get_Status(&status) >= 0 && status == kAsyncStarted; ++k) Sleep(5);
        if (status != kAsyncStarted) info->Close();
        throw Late(what);
    }
    Hr code = 0;
    if (status == kAsyncCompleted) {
        code = op->GetResults(result);
    } else if (status == kAsyncError) {
        if (info->get_ErrorCode(&code) < 0 || code >= 0) code = static_cast<Hr>(0x80004005);   // E_FAIL
    } else {
        code = static_cast<Hr>(0x800704C7);   // annulée
    }
    info->Close();
    if (code < 0) fail(what + " : " + gattHr(code));
}

template <class T>
T* rtFactory(const RtApi& rt, const char16_t* name, std::size_t length, const Guid& iid)
{
    void* s = nullptr;
    Hr h = rt.createString(name, static_cast<std::uint32_t>(length), &s);
    if (h < 0) fail(winrtError(h));
    void* f = nullptr;
    h = rt.getFactory(s, iid, &f);
    rt.deleteString(s);
    if (h < 0 || !f) fail(winrtError(h));
    return static_cast<T*>(f);
}

// Les valeurs reçues des caractéristiques, partagées avec les gestionnaires d'événements (sur les fils de Windows), qui
// peuvent être appelés encore après leur désinscription : chacun en garde une référence.
class GattShared {
public:
    GattShared()
    {
        InitializeCriticalSection(&lock_);
        arrived = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    }
    GattShared(const GattShared&) = delete;
    GattShared& operator=(const GattShared&) = delete;

    void retain() { ++refs_; }
    void release()
    {
        if (--refs_ == 0) delete this;
    }

    void resize(std::size_t n)
    {
        EnterCriticalSection(&lock_);
        queues_.resize(n);
        LeaveCriticalSection(&lock_);
    }
    void push(std::size_t i, std::vector<std::uint8_t>&& v)
    {
        EnterCriticalSection(&lock_);
        if (!closed_ && i < queues_.size()) {
            std::deque<std::vector<std::uint8_t>>& q = queues_[i];
            if (q.size() >= kMaxWaiting) q.pop_front();
            q.push_back(std::move(v));
        }
        LeaveCriticalSection(&lock_);
        if (arrived) SetEvent(arrived);
    }
    bool pop(std::size_t i, std::vector<std::uint8_t>& v)
    {
        EnterCriticalSection(&lock_);
        const bool got = i < queues_.size() && !queues_[i].empty();
        if (got) {
            v = std::move(queues_[i].front());
            queues_[i].pop_front();
        }
        LeaveCriticalSection(&lock_);
        return got;
    }
    void lose()
    {
        EnterCriticalSection(&lock_);
        lost_ = true;
        LeaveCriticalSection(&lock_);
        if (arrived) SetEvent(arrived);
    }
    bool lost()
    {
        EnterCriticalSection(&lock_);
        const bool l = lost_;
        LeaveCriticalSection(&lock_);
        return l;
    }
    void close()
    {
        EnterCriticalSection(&lock_);
        closed_ = true;
        LeaveCriticalSection(&lock_);
    }

    HANDLE arrived = nullptr;

private:
    ~GattShared()
    {
        if (arrived) CloseHandle(arrived);
        DeleteCriticalSection(&lock_);
    }
    std::atomic<long> refs_{1};
    CRITICAL_SECTION lock_;
    bool lost_ = false;
    bool closed_ = false;
    std::vector<std::deque<std::vector<std::uint8_t>>> queues_;
};

// Les gestionnaires de ValueChanged (une caractéristique) et de ConnectionStatusChanged (l'appareil) : des objets COM
// agiles, appelés sur un fil de Windows ; jamais d'exception vers WinRT.
class GattHandler final : public Handler {
public:
    GattHandler(GattShared* s, std::size_t index, bool status) : shared_(s), index_(index), status_(status) { shared_->retain(); }
    GattHandler(const GattHandler&) = delete;
    GattHandler& operator=(const GattHandler&) = delete;

    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (!out) return kPointer;
        const bool own = sameGuid(iid, status_ ? kIidStatusChangedHandler : kIidValueChangedHandler);
        if (own || sameGuid(iid, kIidAgile) || sameGuid(iid, kIidUnknown)) {
            *out = static_cast<Handler*>(this);
            AddRef();
            return 0;
        }
        *out = nullptr;
        return kNoInterface;
    }
    std::uint32_t __stdcall AddRef() override { return ++refs_; }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = --refs_;
        if (r == 0) delete this;
        return r;
    }
    Hr __stdcall Invoke(void* sender, void* args) override
    {
        try {
            if (status_) {
                std::int32_t s = 1;
                if (sender && static_cast<RtLeDevice*>(sender)->get_ConnectionStatus(&s) >= 0 && s == 0) shared_->lose();
            } else if (args) {
                WinBuffer* b = nullptr;
                if (static_cast<RtValueChangedArgs*>(args)->get_CharacteristicValue(&b) >= 0 && b) {
                    Held<WinBuffer> held(b);
                    shared_->push(index_, bufferBytes(b));
                }
            }
        } catch (...) {
            // une valeur illisible, ou la mémoire : la valeur se perd
        }
        return 0;
    }

private:
    ~GattHandler() { shared_->release(); }
    std::atomic<std::uint32_t> refs_{1};
    GattShared* shared_;
    std::size_t index_;
    bool status_;
};

// Le fil d'une connexion GATT, ouvert en MTA : tous ses appels WinRT s'y font, un travail à la fois.
class Worker {
public:
    explicit Worker(const RtApi& rt) : rt_(rt)
    {
        wake_ = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        done_ = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (wake_ && done_) thread_ = CreateThread(nullptr, 0, entry, this, 0, nullptr);
        if (!thread_) {
            if (wake_) CloseHandle(wake_);
            if (done_) CloseHandle(done_);
            fail("le fil de la connexion BLE ne démarre pas");
        }
        WaitForSingleObject(done_, INFINITE);   // WinRT ouvert, ou son échec
        if (!error_.empty()) {
            const std::string e = error_;
            WaitForSingleObject(thread_, INFINITE);
            CloseHandle(thread_);
            CloseHandle(wake_);
            CloseHandle(done_);
            fail(e);
        }
    }
    Worker(const Worker&) = delete;
    Worker& operator=(const Worker&) = delete;
    ~Worker()
    {
        quit_ = true;
        SetEvent(wake_);
        WaitForSingleObject(thread_, INFINITE);
        CloseHandle(thread_);
        CloseHandle(wake_);
        CloseHandle(done_);
    }

    // Fait ce travail sur le fil, et lève ce qu'il a levé.
    void run(const std::function<void()>& job)
    {
        job_ = &job;
        error_.clear();
        late_ = false;
        SetEvent(wake_);
        WaitForSingleObject(done_, INFINITE);
        job_ = nullptr;
        if (late_) throw Late(error_);
        if (!error_.empty()) fail(error_);
    }

private:
    static DWORD WINAPI entry(LPVOID p)
    {
        static_cast<Worker*>(p)->loop();
        return 0;
    }
    void loop()
    {
        const Hr init = rt_.roInitialize(kMultithreaded);
        if (init < 0) {
            error_ = "WinRT ne s'ouvre pas sur ce fil : " + hexCode(static_cast<std::uint32_t>(init));
            SetEvent(done_);
            return;
        }
        SetEvent(done_);
        for (;;) {
            WaitForSingleObject(wake_, INFINITE);
            if (quit_) break;
            try {
                (*job_)();
            } catch (const Late& e) {
                late_ = true;
                error_ = e.what();
            } catch (const Failure& e) {
                error_ = e.what();
            } catch (const std::bad_alloc&) {
                error_ = "pas assez de mémoire";
            } catch (...) {
                error_ = "erreur inattendue de WinRT";
            }
            SetEvent(done_);
        }
        rt_.roUninitialize();
    }

    const RtApi& rt_;
    HANDLE thread_ = nullptr, wake_ = nullptr, done_ = nullptr;
    const std::function<void()>* job_ = nullptr;
    std::string error_;
    bool late_ = false;
    bool quit_ = false;
};

// L'adresse d'un appareil BLE désigné (par son nom, ou par son adresse), cherché par une écoute BLE jusqu'à l'échéance ;
// 0 s'il n'est pas entendu.
std::uint64_t heardAddress(const std::string& device, std::chrono::steady_clock::time_point deadline)
{
    while (std::chrono::steady_clock::now() < deadline) {
        const double left = std::chrono::duration<double>(deadline - std::chrono::steady_clock::now()).count();
        BleWatch ble(left < 1.0 ? left : 1.0);
        std::string error;
        const std::vector<Heard> heard = ble.finish(&error);
        if (!error.empty()) fail(error);
        for (const auto& kv : leDevices(heard))
            if (designates(device, kv.second.name, addressText(kv.first))) return kv.first;
    }
    return 0;
}

class WinGatt final : public Gatt {
public:
    WinGatt(const RtApi& rt, const std::string& device, std::uint64_t address, std::chrono::steady_clock::time_point deadline, double seconds)
        : rt_(rt), worker_(rt)
    {
        shared_ = new GattShared;
        address_ = addressText(address);
        try {
            worker_.run([&] { open(device, address, deadline, seconds); });
        } catch (...) {
            try {
                worker_.run([&] { release(false); });
            } catch (...) {
            }
            shared_->release();
            shared_ = nullptr;
            throw;
        }
    }
    ~WinGatt() override
    {
        try {
            close();
        } catch (...) {
        }
        if (shared_) shared_->release();
    }

    std::vector<std::uint8_t> read(std::size_t i) override
    {
        alive();
        need(i, kPropRead, "ne se lit pas");
        std::vector<std::uint8_t> out;
        const std::string what = "lire " + gattLabel(chars_[i].uuid);
        run([&] {
            AsyncOp* op = nullptr;
            const Hr h = rtChars_[i]->ReadValueWithCacheModeAsync(kUncached, &op);
            if (h < 0) fail(what + " : " + gattHr(h));
            Held<RtReadResult> r;
            await(op, r.out(), kGattTimeoutMs, what);
            if (!r) fail(what + " : Windows ne rend pas de résultat");
            std::int32_t st = kGattProtocolError;
            if (r->get_Status(&st) < 0) st = kGattProtocolError;
            if (st == kGattSuccess) {
                Held<WinBuffer> b;
                if (r->get_Value(b.out()) < 0) fail(what + " : Windows rend une valeur illisible");
                out = bufferBytes(b.get());
                return;
            }
            Held<ReferenceU8> pe;
            Held<RtReadResult2> r2(asA<RtReadResult2>(r.get(), kIidReadResult2));
            if (r2) r2->get_ProtocolError(pe.out());
            status(st, pe.get(), what);
        });
        return out;
    }

    void write(std::size_t i, const std::vector<std::uint8_t>& value, bool withResponse) override
    {
        alive();
        const std::uint32_t p = chars_[i].properties;
        const std::uint32_t wanted = withResponse ? kPropWrite : kPropWriteWithoutResponse;
        if (!(p & wanted)) {
            if (p & (kPropWrite | kPropWriteWithoutResponse))
                fail("la caractéristique " + gattLabel(chars_[i].uuid) + (withResponse ? " ne s'écrit que sans réponse : mettez « avec réponse ? » à faux"
                                                                                     : " ne s'écrit qu'avec réponse : mettez « avec réponse ? » à vrai"));
            need(i, wanted, "ne s'écrit pas");
        }
        const std::string what = "écrire " + gattLabel(chars_[i].uuid);
        run([&] {
            Held<WinBuffer> buffer(makeBuffer(value));
            const std::int32_t option = withResponse ? 0 : 1;   // GattWriteOption
            Held<RtCharacteristic3> c3(asA<RtCharacteristic3>(rtChars_[i], kIidCharacteristic3));
            AsyncOp* op = nullptr;
            if (c3) {
                const Hr h = c3->WriteValueWithResultAndOptionAsync(buffer.get(), option, &op);
                if (h < 0) fail(what + " : " + gattHr(h));
                writeResult(op, what);
            } else {
                const Hr h = rtChars_[i]->WriteValueWithOptionAsync(buffer.get(), option, &op);
                if (h < 0) fail(what + " : " + gattHr(h));
                std::int32_t st = kGattProtocolError;
                await(op, &st, kGattTimeoutMs, what);
                status(st, nullptr, what);
            }
        });
    }

    void notify(std::size_t i, bool on) override
    {
        alive();
        if (on == notifying_[i]) return;
        if (on) need(i, kPropNotify | kPropIndicate, "n'envoie ni notifications ni indications");
        const std::string what = std::string(on ? "activer" : "arrêter") + " les notifications de " + gattLabel(chars_[i].uuid);
        run([&] {
            if (on) {
                subscribe(i);
                try {
                    descriptor(i, (chars_[i].properties & kPropNotify) ? 1 : 2, what, kGattTimeoutMs);
                } catch (...) {
                    unsubscribe(i);
                    throw;
                }
            } else {
                try {
                    descriptor(i, 0, what, kGattTimeoutMs);
                } catch (...) {
                    unsubscribe(i);
                    throw;
                }
                unsubscribe(i);
            }
        });
        notifying_[i] = on;
    }

    bool next(std::size_t i, int ms, std::vector<std::uint8_t>& value) override
    {
        if (closed_) alive();
        if (shared_->pop(i, value)) return true;
        if (shared_->lost()) alive();
        if (!notifying_[i])
            fail("les notifications de " + gattLabel(chars_[i].uuid) + " ne sont pas activées : « Activer les notifications » d'abord");
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms < 0 ? 0 : ms);
        for (;;) {
            const auto now = std::chrono::steady_clock::now();
            if (now >= deadline) return shared_->pop(i, value);
            const long long left = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - now).count() + 1;
            WaitForSingleObject(shared_->arrived, static_cast<DWORD>(left < 50 ? left : 50));
            if (shared_->pop(i, value)) return true;
            if (shared_->lost()) alive();
        }
    }

    void close() override
    {
        if (closed_) return;
        closed_ = true;
        if (shared_) shared_->close();
        worker_.run([&] { release(true); });
    }

private:
    const RtApi& rt_;
    Worker worker_;
    GattShared* shared_ = nullptr;
    RtLeDevice* device_ = nullptr;
    RtSession* session_ = nullptr;
    BufferFactory* buffers_ = nullptr;
    std::vector<RtService*> services_;
    std::vector<RtCharacteristic*> rtChars_;
    std::vector<Token> tokens_;
    std::vector<bool> subscribed_, notifying_;
    Token statusToken_{0};
    bool statusRegistered_ = false;
    bool closed_ = false;

    std::string who() const { return name_.empty() ? address_ : name_; }

    void alive() const
    {
        if (closed_) fail("l'appareil BLE « " + who() + " » est déconnecté : « Connecter un appareil BLE » le reconnecte");
        if (shared_->lost()) fail("l'appareil BLE « " + who() + " » s'est déconnecté (hors de portée, éteint ?) : « Connecter un appareil BLE » le reconnecte");
    }

    void need(std::size_t i, std::uint32_t bits, const char* what) const
    {
        if (!(chars_[i].properties & bits))
            fail("la caractéristique " + gattLabel(chars_[i].uuid) + " " + what + " : ses propriétés sont « " + propertiesText(chars_[i].properties) + " »");
    }

    // Un travail sur le fil ; une opération qui ne finit pas à temps le dit.
    void run(const std::function<void()>& job)
    {
        try {
            worker_.run(job);
        } catch (const Late& e) {
            fail("l'appareil BLE « " + who() + " » ne répond pas en " + std::to_string(kGattTimeoutMs / 1000) + " s (" + e.what() + ")");
        }
    }

    // Ce que dit un statut de communication GATT, et l'erreur ATT qui l'accompagne.
    void status(std::int32_t st, ReferenceU8* protocolError, const std::string& what)
    {
        if (st == kGattSuccess) return;
        if (st == kGattUnreachable) {
            shared_->lose();
            fail("l'appareil BLE « " + who() + " » ne répond plus (" + what + ") : hors de portée, éteint ? « Connecter un appareil BLE » le reconnecte");
        }
        if (st == kGattAccessDenied)
            fail("Windows refuse " + ofAction(what) + " : un service que Windows se réserve (claviers, souris), ou l'accord de Paramètres > Confidentialité et sécurité");
        std::uint8_t att = 0;
        const bool known = protocolError && protocolError->get_Value(&att) >= 0;
        if (known && attNeedsPairing(att))
            fail("l'appareil BLE « " + who() + " » demande un appairage pour " + what + " : appairez-le d'abord (Paramètres > Bluetooth et appareils), puis reconnectez-le");
        if (known) {
            char code[16];
            std::snprintf(code, sizeof code, "0x%02x", static_cast<unsigned>(att));
            const std::string t = attErrorText(att);
            fail("l'appareil BLE « " + who() + " » refuse " + ofAction(what) + " : " + (t.empty() ? std::string("erreur") : t) + " (erreur ATT " + code + ")");
        }
        fail("l'appareil BLE « " + who() + " » refuse " + ofAction(what) + " (erreur du protocole GATT)");
    }

    void writeResult(AsyncOp* op, const std::string& what)
    {
        Held<RtWriteResult> w;
        await(op, w.out(), kGattTimeoutMs, what);
        if (!w) fail(what + " : Windows ne rend pas de résultat");
        std::int32_t st = kGattProtocolError;
        if (w->get_Status(&st) < 0) st = kGattProtocolError;
        Held<ReferenceU8> pe;
        if (st != kGattSuccess) w->get_ProtocolError(pe.out());
        status(st, pe.get(), what);
    }

    // Écrit le descripteur des notifications (0 : rien, 1 : notifications, 2 : indications).
    void descriptor(std::size_t i, std::int32_t value, const std::string& what, long long ms)
    {
        Held<RtCharacteristic3> c3(asA<RtCharacteristic3>(rtChars_[i], kIidCharacteristic3));
        AsyncOp* op = nullptr;
        if (c3) {
            const Hr h = c3->WriteClientCharacteristicConfigurationDescriptorWithResultAsync(value, &op);
            if (h < 0) fail(what + " : " + gattHr(h));
            Held<RtWriteResult> w;
            await(op, w.out(), ms, what);
            if (!w) fail(what + " : Windows ne rend pas de résultat");
            std::int32_t st = kGattProtocolError;
            if (w->get_Status(&st) < 0) st = kGattProtocolError;
            Held<ReferenceU8> pe;
            if (st != kGattSuccess) w->get_ProtocolError(pe.out());
            status(st, pe.get(), what);
            return;
        }
        const Hr h = rtChars_[i]->WriteClientCharacteristicConfigurationDescriptorAsync(value, &op);
        if (h < 0) fail(what + " : " + gattHr(h));
        std::int32_t st = kGattProtocolError;
        await(op, &st, ms, what);
        status(st, nullptr, what);
    }

    void subscribe(std::size_t i)
    {
        if (subscribed_[i]) return;
        auto* h = new GattHandler(shared_, i, false);
        const Hr r = rtChars_[i]->add_ValueChanged(h, &tokens_[i]);
        h->Release();   // la caractéristique garde la sienne
        if (r < 0) fail("Windows refuse l'abonnement aux notifications : " + gattHr(r));
        subscribed_[i] = true;
    }

    void unsubscribe(std::size_t i)
    {
        if (!subscribed_[i]) return;
        rtChars_[i]->remove_ValueChanged(tokens_[i]);
        subscribed_[i] = false;
    }

    WinBuffer* makeBuffer(const std::vector<std::uint8_t>& value)
    {
        static const char16_t kBuffer[] = u"Windows.Storage.Streams.Buffer";
        if (!buffers_) buffers_ = rtFactory<BufferFactory>(rt_, kBuffer, sizeof kBuffer / sizeof kBuffer[0] - 1, kIidBufferFactory);
        Held<WinBuffer> b;
        const Hr h = buffers_->Create(static_cast<std::uint32_t>(value.size()), b.out());
        if (h < 0 || !b) fail("Windows refuse un tampon de " + std::to_string(value.size()) + " octets : " + gattHr(h));
        Held<BufferByteAccess> access(asA<BufferByteAccess>(b.get(), kIidByteAccess));
        std::uint8_t* bytes = nullptr;
        if (!access || access->Buffer(&bytes) < 0 || (!bytes && !value.empty())) fail("Windows rend un tampon illisible");
        if (!value.empty()) std::memcpy(bytes, value.data(), value.size());
        if (b->put_Length(static_cast<std::uint32_t>(value.size())) < 0) fail("Windows refuse la taille d'un tampon");
        return b.release();
    }

    // Sur le fil : trouve l'appareil, maintient sa connexion, lit ses services et ses caractéristiques.
    void open(const std::string& device, std::uint64_t address, std::chrono::steady_clock::time_point deadline, double seconds)
    {
        static const char16_t kDevice[] = u"Windows.Devices.Bluetooth.BluetoothLEDevice";
        static const char16_t kSession[] = u"Windows.Devices.Bluetooth.GenericAttributeProfile.GattSession";
        const std::string late = "l'appareil BLE « " + device + " » ne répond pas en " + secondsText(seconds) +
                                 " s : hors de portée, éteint, ou déjà connecté à un autre appareil ?";
        auto left = [&] {
            const long long ms = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - std::chrono::steady_clock::now()).count();
            return ms < 1 ? 1LL : ms;
        };
        Held<RtLeDeviceStatics> statics(rtFactory<RtLeDeviceStatics>(rt_, kDevice, sizeof kDevice / sizeof kDevice[0] - 1, kIidLeDeviceStatics));
        for (int attempt = 0; !device_; ++attempt) {
            AsyncOp* op = nullptr;
            const Hr h = statics->FromBluetoothAddressAsync(address, &op);
            if (h < 0) fail(gattHr(h));
            try {
                await(op, &device_, left(), "trouver l'appareil BLE « " + device + " »");
            } catch (const Late&) {
                fail(late);
            }
            if (device_) break;
            // inconnu de Windows : il faut l'avoir entendu s'annoncer
            if (attempt > 0 || std::chrono::steady_clock::now() >= deadline || heardAddress(addressText(address), deadline) == 0)
                fail("aucun appareil BLE « " + device + " » vu en " + secondsText(seconds) +
                     " s : est-il allumé, à portée, et libre ? (un appareil BLE connecté à un téléphone ne s'annonce souvent plus)");
        }
        void* name = nullptr;
        if (device_->get_Name(&name) >= 0) name_ = hstringText(rt_, name);
        Held<RtLeDevice3> dev3(asA<RtLeDevice3>(device_, kIidLeDevice3));
        if (!dev3) fail("la connexion BLE demande Windows 10 (version 1703) ou plus récent");

        // la session maintient la connexion entre les opérations ; sans elle, Windows la rouvre à chacune
        Held<RtLeDevice4> dev4(asA<RtLeDevice4>(device_, kIidLeDevice4));
        Held<Inspectable> id;
        if (dev4 && dev4->get_BluetoothDeviceId(id.out()) >= 0 && id) {
            try {
                Held<RtSessionStatics> ss(rtFactory<RtSessionStatics>(rt_, kSession, sizeof kSession / sizeof kSession[0] - 1, kIidSessionStatics));
                AsyncOp* op = nullptr;
                if (ss->FromDeviceIdAsync(id.get(), &op) >= 0) {
                    await(op, &session_, left(), "ouvrir la session GATT");
                    std::uint8_t can = 0;
                    if (session_ && session_->get_CanMaintainConnection(&can) >= 0 && can) session_->put_MaintainConnection(1);
                }
            } catch (const Late&) {
                fail(late);
            } catch (const Failure&) {
                // sans session : la connexion se rouvre à chaque opération
            }
        }

        // les services, sans le cache : c'est ce qui connecte l'appareil
        Held<RtServicesResult> result;
        for (;;) {
            AsyncOp* op = nullptr;
            const Hr h = dev3->GetGattServicesWithCacheModeAsync(kUncached, &op);
            if (h < 0) fail(gattHr(h));
            try {
                await(op, result.out(), left(), "lire les services de l'appareil BLE « " + device + " »");
            } catch (const Late&) {
                fail(late);
            }
            if (!result) fail("Windows ne rend pas les services de l'appareil BLE « " + device + " »");
            std::int32_t st = kGattProtocolError;
            if (result->get_Status(&st) < 0) st = kGattProtocolError;
            if (st == kGattSuccess) break;
            if (st == kGattUnreachable) {
                if (std::chrono::steady_clock::now() >= deadline) fail(late);
                Sleep(250);
                continue;
            }
            Held<ReferenceU8> pe;
            result->get_ProtocolError(pe.out());
            status(st, pe.get(), "lire les services");
        }
        Held<VectorView> list;
        if (result->get_Services(list.out()) < 0 || !list) fail("Windows ne rend pas les services de l'appareil BLE « " + device + " »");
        std::uint32_t n = 0;
        if (list->get_Size(&n) < 0) n = 0;
        struct Found {
            std::uint16_t handle;
            Characteristic c;
            RtCharacteristic* rt;
        };
        std::vector<Found> found;
        for (std::uint32_t k = 0; k < n && k < 512; ++k) {
            RtService* s = nullptr;
            if (list->GetAt(k, reinterpret_cast<void**>(&s)) < 0 || !s) continue;
            services_.push_back(s);
            Guid g{};
            if (s->get_Uuid(&g) < 0) continue;
            const std::string service = guidText(g);
            Held<RtService3> s3(asA<RtService3>(s, kIidService3));
            if (!s3) continue;
            AsyncOp* op = nullptr;
            if (s3->GetCharacteristicsWithCacheModeAsync(kUncached, &op) < 0) continue;
            Held<RtCharacteristicsResult> cr;
            try {
                await(op, cr.out(), left(), "lire les caractéristiques du service " + gattLabel(service));
            } catch (const Late&) {
                fail(late);
            }
            std::int32_t st = kGattProtocolError;
            if (!cr || cr->get_Status(&st) < 0) continue;
            if (st == kGattUnreachable) fail(late);
            if (st != kGattSuccess) continue;   // un service que Windows se réserve (HID), ou refusé
            Held<VectorView> chars;
            if (cr->get_Characteristics(chars.out()) < 0 || !chars) continue;
            std::uint32_t m = 0;
            if (chars->get_Size(&m) < 0) m = 0;
            for (std::uint32_t j = 0; j < m && j < 512; ++j) {
                RtCharacteristic* c = nullptr;
                if (chars->GetAt(j, reinterpret_cast<void**>(&c)) < 0 || !c) continue;
                Found f;
                f.rt = c;
                f.handle = 0;
                c->get_AttributeHandle(&f.handle);
                Guid cg{};
                std::uint32_t props = 0;
                c->get_Uuid(&cg);
                c->get_CharacteristicProperties(&props);
                f.c.service = service;
                f.c.uuid = guidText(cg);
                f.c.properties = props & 0xFF;
                found.push_back(std::move(f));
            }
        }
        std::stable_sort(found.begin(), found.end(), [](const Found& a, const Found& b) { return a.handle < b.handle; });
        for (Found& f : found) {
            chars_.push_back(std::move(f.c));
            rtChars_.push_back(f.rt);
        }
        tokens_.assign(chars_.size(), Token{0});
        subscribed_.assign(chars_.size(), false);
        notifying_.assign(chars_.size(), false);
        shared_->resize(chars_.size());
        auto* h = new GattHandler(shared_, 0, true);
        statusRegistered_ = device_->add_ConnectionStatusChanged(h, &statusToken_) >= 0;
        h->Release();
    }

    // Sur le fil : arrête les notifications (si polite), et rend tout.
    void release(bool polite)
    {
        for (std::size_t i = 0; i < rtChars_.size(); ++i) {
            if (polite && notifying_[i] && !shared_->lost()) {
                try {
                    descriptor(i, 0, "arrêter les notifications", 2000);
                } catch (...) {
                }
            }
            if (i < subscribed_.size()) unsubscribe(i);
            notifying_[i] = false;
        }
        if (statusRegistered_ && device_) device_->remove_ConnectionStatusChanged(statusToken_);
        statusRegistered_ = false;
        for (RtCharacteristic* c : rtChars_) c->Release();
        rtChars_.clear();
        for (RtService* s : services_) {
            Held<Closable> c(asA<Closable>(s, kIidClosable));
            if (c) c->Close();
            s->Release();
        }
        services_.clear();
        if (session_) {
            session_->put_MaintainConnection(0);
            Held<Closable> c(asA<Closable>(session_, kIidClosable));
            if (c) c->Close();
            session_->Release();
            session_ = nullptr;
        }
        if (device_) {
            Held<Closable> c(asA<Closable>(device_, kIidClosable));
            if (c) c->Close();
            device_->Release();
            device_ = nullptr;
        }
        if (buffers_) {
            buffers_->Release();
            buffers_ = nullptr;
        }
    }
};

}  // namespace

std::unique_ptr<Gatt> connect(const std::string& adapter, const std::string& device, double seconds)
{
    if (!(seconds > 0) || seconds > 3600) fail("le délai de connexion doit être de 0 à 3600 secondes (pas 0)");
    if (normalAddress(device).empty() && device.find_first_not_of(" \t") == std::string::npos)
        fail("l'appareil à connecter n'est pas désigné : son adresse (« C0:FF:EE:00:00:01 ») ou son nom");
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(seconds));
    {
        const Radios radios;
        pick(radios.adapters(), adapter);
    }
    const RtApi* rt = rtApi();
    if (!rt) fail("le BLE demande Windows 8 ou plus récent (combase.dll, WinRT)");
    if (!rt->getFactory || !rt->stringBuffer) fail("la connexion BLE demande Windows 10 ou plus récent (combase.dll)");
    std::uint64_t address = 0;
    const std::string normal = normalAddress(device);
    if (!normal.empty()) {
        address = addressValue(normal);
    } else {
        address = heardAddress(device, deadline);
        if (address == 0)
            fail("aucun appareil BLE « " + device + " » vu en " + secondsText(seconds) +
                 " s : est-il allumé, à portée, et libre ? (un appareil BLE connecté à un téléphone ne s'annonce souvent plus)");
    }
    return std::unique_ptr<Gatt>(new WinGatt(*rt, device, address, deadline, seconds));
}

#else
// ------------------------------------------------------------------------------------------------------------------
// Ailleurs : pas de Bluetooth
// ------------------------------------------------------------------------------------------------------------------

std::vector<Adapter> adapters() { return {}; }

std::vector<Device> scan(const std::string&, double, Transport) { throw Unsupported("le Bluetooth n'est pris en charge que sous Windows et Linux"); }

Measure measure(const std::string&, const std::string&, double) { throw Unsupported("le Bluetooth n'est pris en charge que sous Windows et Linux"); }

std::vector<Advert> listen(const std::string&, double, const std::string&) { throw Unsupported("le Bluetooth n'est pris en charge que sous Windows et Linux"); }

std::unique_ptr<Gatt> connect(const std::string&, const std::string&, double) { throw Unsupported("le Bluetooth n'est pris en charge que sous Windows et Linux"); }
#endif

}  // namespace fl::bt
