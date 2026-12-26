// banc_bluetooth_fuzz.cpp — le passage au hasard de ce que la famille Bluetooth (0.54) lit : les messages D-Bus que
// BlueZ envoie (des messages valides abîmés octet par octet, coupés, rallongés, leurs longueurs remplacées par des
// valeurs limites, ou tirés tout à fait au hasard), les annonces BLE et les données d'un iBeacon.
//
// Un message abîmé doit être refusé (Failure) ou relu ; relu, il doit se réécrire et se relire à l'identique. Une
// annonce se lit toujours, et son nom est de l'UTF-8 valide. Sous ASan et UBSan, aucune faute.
//
//   g++ -std=c++17 -I resources tests/banc_bluetooth_fuzz.cpp resources/bluetooth_calc.cpp -o fuzz
//   ./fuzz GRAINE N            (l'entrée en cours est écrite dans $FUZZ_ENCOURS, s'il est donné, pour la rejouer)
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>

#include "bluetooth_transport.h"

using namespace fl::bt;
using dbus::Message;
using dbus::Value;

namespace {

std::mt19937_64 g_rng;
std::uint64_t r(std::uint64_t n) { return n ? g_rng() % n : 0; }

Value v(const Value& x) { return Value::variant(x); }

Message signal(const std::string& path, const std::string& iface, const std::string& member, const std::string& sig, std::vector<Value> body)
{
    Message m;
    m.type = dbus::kSignal;
    m.serial = 7;
    m.path = path;
    m.iface = iface;
    m.member = member;
    m.signature = sig;
    m.sender = ":1.42";
    m.body = std::move(body);
    return m;
}

Value props()
{
    return Value::array("{sv}", {Value::entry(Value::str("Address"), v(Value::str("C0:FF:EE:00:00:01"))), Value::entry(Value::str("RSSI"), v(Value::i16(-61))),
                                 Value::entry(Value::str("Name"), v(Value::str("Balise é"))), Value::entry(Value::str("Class"), v(Value::u32(0x5A020C))),
                                 Value::entry(Value::str("UUIDs"), v(Value::array("s", {Value::str("0000feaa-0000-1000-8000-00805f9b34fb")}))),
                                 Value::entry(Value::str("ManufacturerData"), v(Value::array("{qv}", {Value::entry(Value::u16(76), v(Value::bytes({2, 21, 1, 2, 3})))}))),
                                 Value::entry(Value::str("ServiceData"), v(Value::array("{sv}", {Value::entry(Value::str("0000feaa-0000-1000-8000-00805f9b34fb"), v(Value::bytes({16, 248})))})))});
}

// Des messages comme BlueZ en envoie, en petit et en gros boutisme.
std::vector<std::vector<std::uint8_t>> graines()
{
    std::vector<Message> ms;
    ms.push_back(signal("/org/bluez/hci0/dev_C0_FF_EE_00_00_01", "org.freedesktop.DBus.Properties", "PropertiesChanged", "sa{sv}as",
                        {Value::str("org.bluez.Device1"), props(), Value::array("s", {Value::str("TxPower")})}));
    ms.push_back(signal("/", "org.freedesktop.DBus.ObjectManager", "InterfacesAdded", "oa{sa{sv}}",
                        {Value::obj("/org/bluez/hci0/dev_C0_FF_EE_00_00_01"),
                         Value::array("{sa{sv}}", {Value::entry(Value::str("org.bluez.Device1"), props()), Value::entry(Value::str("org.freedesktop.DBus.Properties"), Value::array("{sv}", {}))})}));
    Message reply;
    reply.type = dbus::kMethodReturn;
    reply.serial = 9;
    reply.replySerial = 3;
    reply.signature = "a{oa{sa{sv}}}";
    reply.body = {Value::array("{oa{sa{sv}}}", {Value::entry(Value::obj("/org/bluez/hci0"), Value::array("{sa{sv}}", {Value::entry(Value::str("org.bluez.Adapter1"), Value::array("{sv}", {Value::entry(Value::str("Powered"), v(Value::flag(true))), Value::entry(Value::str("Address"), v(Value::str("00:1A:7D:DA:71:13")))}))})),
                                                Value::entry(Value::obj("/org/bluez/hci0/dev_C0_FF_EE_00_00_01"), Value::array("{sa{sv}}", {Value::entry(Value::str("org.bluez.Device1"), props())}))})};
    ms.push_back(reply);
    Message err;
    err.type = dbus::kError;
    err.serial = 10;
    err.replySerial = 4;
    err.errorName = "org.bluez.Error.NotReady";
    err.signature = "s";
    err.body = {Value::str("Resource Not Ready")};
    ms.push_back(err);
    ms.push_back(signal("/a", "org.essai.X", "Sig", "(i(sv)ad)yxtdv",
                        {Value::structure({Value::i32(42), Value::structure({Value::str("x"), v(Value::array("d", {Value::f64(0.5)}))}), Value::array("d", {Value::f64(1)})}),
                         Value::u8(1), Value::i64(-4), Value::u64(5), Value::f64(6.25), v(v(Value::u32(7)))}));
    std::vector<std::vector<std::uint8_t>> out;
    for (const Message& m : ms)
        for (bool big : {false, true}) out.push_back(dbus::encode(m, big));
    return out;
}

bool same(const Value& a, const Value& b)
{
    if (a.type != b.type || a.signature != b.signature || a.u != b.u || a.i != b.i || a.s != b.s || a.items.size() != b.items.size()) return false;
    if (a.type == 'd' && std::memcmp(&a.d, &b.d, sizeof a.d) != 0) return false;
    for (std::size_t i = 0; i < a.items.size(); ++i)
        if (!same(a.items[i], b.items[i])) return false;
    return true;
}

bool validUtf8(const std::string& s)
{
    std::size_t i = 0;
    while (i < s.size()) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        std::size_t n = c < 0x80 ? 1 : (c & 0xE0) == 0xC0 ? 2 : (c & 0xF0) == 0xE0 ? 3 : (c & 0xF8) == 0xF0 ? 4 : 0;
        if (n == 0 || i + n > s.size()) return false;
        for (std::size_t k = 1; k < n; ++k)
            if ((static_cast<unsigned char>(s[i + k]) & 0xC0) != 0x80) return false;
        i += n;
    }
    return true;
}

void ecrit(const char* chemin, const std::vector<std::uint8_t>& d)
{
    if (!chemin) return;
    if (std::FILE* f = std::fopen(chemin, "wb")) {
        if (!d.empty()) std::fwrite(d.data(), 1, d.size(), f);
        std::fclose(f);
    }
}

std::vector<std::uint8_t> abime(std::vector<std::uint8_t> d)
{
    const int coups = 1 + static_cast<int>(r(4));
    for (int k = 0; k < coups && !d.empty(); ++k) {
        switch (r(7)) {
            case 0: d[r(d.size())] = static_cast<std::uint8_t>(g_rng()); break;
            case 1: d[r(d.size())] ^= static_cast<std::uint8_t>(1u << r(8)); break;
            case 2: {   // un mot de 32 bits remplacé par une valeur limite (une longueur)
                static const std::uint32_t limites[] = {0, 1, 3, 4, 7, 8, 0x7F, 0x80, 0xFF, 0x100, 0xFFFF, 0x10000, 0x3FFFFFF, 0x4000000, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF};
                if (d.size() >= 4) {
                    const std::size_t at = r(d.size() - 3) & ~std::size_t(3);
                    const std::uint32_t x = limites[r(sizeof limites / sizeof limites[0])];
                    std::memcpy(&d[at], &x, 4);
                }
                break;
            }
            case 3: d.resize(r(d.size() + 1)); break;   // coupé
            case 4: d.insert(d.begin() + static_cast<std::ptrdiff_t>(r(d.size() + 1)), static_cast<std::uint8_t>(g_rng())); break;
            case 5: d.erase(d.begin() + static_cast<std::ptrdiff_t>(r(d.size()))); break;
            default: {   // un morceau recopié ailleurs
                const std::size_t a = r(d.size()), b = r(d.size()), n = r(16);
                for (std::size_t i = 0; i < n && a + i < d.size() && b + i < d.size(); ++i) d[b + i] = d[a + i];
                break;
            }
        }
    }
    return d;
}

}  // namespace

int main(int argc, char** argv)
{
    const std::uint64_t graine = argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1;
    const long n = argc > 2 ? std::strtol(argv[2], nullptr, 10) : 10000;
    const char* encours = std::getenv("FUZZ_ENCOURS");
    g_rng.seed(graine);
    const std::vector<std::vector<std::uint8_t>> base = graines();
    long relus = 0, refuses = 0, annonces = 0, beacons = 0;
    for (long i = 0; i < n; ++i) {
        // un message D-Bus
        std::vector<std::uint8_t> d = r(10) == 0 ? std::vector<std::uint8_t>(r(64)) : abime(base[r(base.size())]);
        if (d.size() > 0 && r(10) == 0)
            for (auto& b : d) b = static_cast<std::uint8_t>(g_rng());
        ecrit(encours, d);
        try {
            const std::size_t len = dbus::frameLength(d.data(), d.size());
            if (len > 0 && len <= d.size()) {
                const Message m = dbus::decode(d.data(), len);
                if (m.type >= dbus::kMethodCall && m.type <= dbus::kSignal) {
                    const std::vector<std::uint8_t> e = dbus::encode(m, r(2) == 1);
                    const Message m2 = dbus::decode(e.data(), e.size());
                    bool ok = m2.signature == m.signature && m2.body.size() == m.body.size() && m2.path == m.path && m2.member == m.member;
                    for (std::size_t k = 0; ok && k < m.body.size(); ++k) ok = same(m.body[k], m2.body[k]);
                    if (!ok) {
                        std::printf("FAUTE graine %llu tirage %ld : un message relu ne se réécrit pas à l'identique\n", static_cast<unsigned long long>(graine), i);
                        return 1;
                    }
                }
                ++relus;
            } else {
                ++refuses;
            }
        } catch (const Failure&) {
            ++refuses;
        }
        // une annonce
        std::vector<std::uint8_t> a(r(64));
        for (auto& b : a) b = static_cast<std::uint8_t>(r(4) == 0 ? r(0x22) : g_rng());
        if (r(3) == 0 && a.size() > 2) {   // une structure de nom bien formée, au contenu tiré au hasard
            a[0] = static_cast<std::uint8_t>(a.size() - 1);
            a[1] = 0x09;
        }
        ecrit(encours, a);
        const AdFields f = parseAdvertising(a.data(), a.size());
        if (!validUtf8(f.name)) {
            std::printf("FAUTE graine %llu tirage %ld : un nom qui n'est pas de l'UTF-8\n", static_cast<unsigned long long>(graine), i);
            return 1;
        }
        ++annonces;
        // des données d'iBeacon, en hexadécimal, abîmées
        std::string hex = "4c000215f7826da64fa24e988024bc5b71e0893e0001000ac5";
        for (int k = 0, m = static_cast<int>(r(4)); k < m; ++k) hex[r(hex.size())] = "0123456789abcdefg; :x"[r(21)];
        if (r(5) == 0) hex.resize(r(hex.size()));
        try {
            const IBeacon b = ibeacon(hex);
            if (b.valid && (b.major < 0 || b.major > 65535 || b.minor < 0 || b.minor > 65535 || b.power < -128 || b.power > 127 || b.uuid.size() != 36)) {
                std::printf("FAUTE graine %llu tirage %ld : un iBeacon hors de ses bornes\n", static_cast<unsigned long long>(graine), i);
                return 1;
            }
            ++beacons;
        } catch (const Failure&) {
        }
    }
    std::printf("graine %llu : %ld tirages, %ld messages relus, %ld refusés, %ld annonces, %ld iBeacon lus\n", static_cast<unsigned long long>(graine), n, relus, refuses, annonces, beacons);
    return 0;
}
