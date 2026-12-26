// banc_bluetooth.cpp — les calculs du Bluetooth (bluetooth_calc.cpp : adresses, annonces, iBeacon, catégories) et le
// protocole D-Bus de bluetooth_transport.cpp (la famille Bluetooth, 0.54), une commande par ligne sur l'entrée.
//
//   adresse T | hex T | annonce HEX | ibeacon T | classe N | apparence N | signature T | chemin T | decode HEX
//   aller-retour            les messages d'essai, encodés en petit et en gros boutisme, relus à l'identique
//   emettre                 les envoie comme signaux sur le bus (DBUS_SYSTEM_BUS_ADDRESS), et écrit leur corps en JSON
//   ecouter S               écrit en JSON le corps des signaux org.essai.X reçus pendant S secondes
//   adaptateurs             les adaptateurs du PC (BlueZ, par DBUS_SYSTEM_BUS_ADDRESS), en JSON
//   recherche A|S|T         les appareils vus par l'adaptateur A pendant S secondes (T : tous, classiques, BLE), en JSON
//   mesure A|D|S            le RSSI de l'appareil D (nom ou adresse) pendant S secondes, en JSON
//   annonces A|S|D          les annonces BLE de S secondes (D : un appareil, ou vide pour tous), en JSON
//   uuid T | proprietes N | cardio HEX | ieee HEX|P|16 ou 32      le GATT, sans système (0.58)
//   connecter A|D|S         se connecte à l'appareil D (nom ou adresse) en S secondes au plus ; ses caractéristiques en JSON
//   lire U|S                la valeur de la caractéristique U (S : son service, ou vide), en hexadécimal
//   ecrire U|S|HEX|R        l'écrit (R : 1 avec réponse, 0 sans)
//   notifier U|S|1 ou 0     active ou arrête ses notifications
//   attendre U|S|MS         la prochaine valeur reçue, attendue MS millisecondes : « ok HEX » ou « ok rien »
//   compter U|S|MS          après MS millisecondes, prend toutes les valeurs reçues : « ok N PREMIÈRE DERNIÈRE »
//   patienter MS            attend MS millisecondes, sans rien demander au système
//   deconnecter             ferme la connexion ; abandonner : quitte sans rien fermer
//
// Chaque réponse est une ligne « ok … » ou « erreur … ».
//   g++ -std=c++17 -I resources tests/banc_bluetooth.cpp resources/bluetooth_calc.cpp -o banc
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include "bluetooth_transport.cpp"

using namespace fl::bt;
using dbus::Message;
using dbus::Value;

namespace {

std::string json(const std::string& s)
{
    std::string o = "\"";
    for (unsigned char c : s) {
        if (c == '"' || c == '\\') {
            o += '\\';
            o += static_cast<char>(c);
        } else if (c < 0x20) {
            char b[8];
            std::snprintf(b, sizeof b, "\\u%04x", c);
            o += b;
        } else {
            o += static_cast<char>(c);
        }
    }
    return o + "\"";
}

std::string number(double d)
{
    char b[40];
    std::snprintf(b, sizeof b, "%.17g", d);
    return b;
}

// Le JSON d'une valeur, comme busctl --json=short l'écrit : un variant en {"type":…,"data":…}, un dictionnaire en objet
// (ses clés en texte), une structure en tableau.
std::string json(const Value& v)
{
    switch (v.type) {
        case 'b': return v.u ? "true" : "false";
        case 'y': case 'q': case 'u': case 't': case 'h': return std::to_string(v.u);
        case 'n': case 'i': case 'x': return std::to_string(v.i);
        case 'd': return number(v.d);
        case 's': case 'o': case 'g': return json(v.s);
        case 'v': return "{\"type\":" + json(v.items[0].signature) + ",\"data\":" + json(v.items[0]) + "}";
        case '(': {
            std::string o = "[";
            for (std::size_t i = 0; i < v.items.size(); ++i) o += (i ? "," : "") + json(v.items[i]);
            return o + "]";
        }
        case 'a': {
            if (v.signature == "ay") {
                std::string o = "[";
                for (std::size_t i = 0; i < v.s.size(); ++i) o += (i ? "," : "") + std::to_string(static_cast<unsigned char>(v.s[i]));
                return o + "]";
            }
            if (v.signature.size() > 1 && v.signature[1] == '{') {
                std::string o = "{";
                for (std::size_t i = 0; i < v.items.size(); ++i) {
                    const Value& k = v.items[i].items[0];
                    std::string key = json(k);
                    if (key[0] != '"') key = "\"" + key + "\"";
                    o += (i ? "," : "") + key + ":" + json(v.items[i].items[1]);
                }
                return o + "}";
            }
            std::string o = "[";
            for (std::size_t i = 0; i < v.items.size(); ++i) o += (i ? "," : "") + json(v.items[i]);
            return o + "]";
        }
        default: return "null";
    }
}

std::string body(const Message& m)
{
    std::string o = "{\"type\":" + json(m.signature) + ",\"data\":[";
    for (std::size_t i = 0; i < m.body.size(); ++i) o += (i ? "," : "") + json(m.body[i]);
    return o + "]}";
}

Value v(const Value& x) { return Value::variant(x); }

// Les messages d'essai : tous les types, leurs bornes, des conteneurs imbriqués, des tableaux vides.
std::vector<Message> essais()
{
    std::vector<Message> out;
    auto signal = [&](const std::string& sig, std::vector<Value> b) {
        Message m;
        m.type = dbus::kSignal;
        m.serial = 1;
        m.path = "/essai/x_1";
        m.iface = "org.essai.X";
        m.member = "Sig";
        m.signature = sig;
        m.body = std::move(b);
        out.push_back(std::move(m));
    };
    signal("ybnqiuxtd", {Value::u8(255), Value::flag(true), Value::i16(-32768), Value::u16(65535), Value::i32(-2147483647 - 1), Value::u32(4294967295u),
                         Value::i64(std::numeric_limits<std::int64_t>::min()), Value::u64(std::numeric_limits<std::uint64_t>::max()), Value::f64(-1.5e-300)});
    signal("sog", {Value::str("Écouteurs « Pro » \"x\" \\ 😀"), Value::obj("/org/bluez/hci0/dev_AA_BB"), Value::sig("a{oa{sa{sv}}}")});
    signal("yqyxyd", {Value::u8(1), Value::u16(2), Value::u8(3), Value::i64(-4), Value::u8(5), Value::f64(6.25)});
    signal("a{sv}", {Value::array("{sv}", {Value::entry(Value::str("RSSI"), v(Value::i16(-61))), Value::entry(Value::str("Name"), v(Value::str("Balise"))),
                                           Value::entry(Value::str("Paired"), v(Value::flag(false))),
                                           Value::entry(Value::str("UUIDs"), v(Value::array("s", {Value::str("0000180f-0000-1000-8000-00805f9b34fb")}))),
                                           Value::entry(Value::str("V"), v(v(v(Value::u32(7)))))})});
    signal("a{qv}", {Value::array("{qv}", {Value::entry(Value::u16(76), v(Value::bytes({2, 21, 0, 255}))), Value::entry(Value::u16(6), v(Value::bytes({})))})});
    signal("aaiasa(yay)", {Value::array("ai", {Value::array("i", {Value::i32(1), Value::i32(-2)}), Value::array("i", {})}), Value::array("s", {}),
                           Value::array("(yay)", {Value::structure({Value::u8(9), Value::bytes({1, 2, 3})})})});
    signal("(i(sv)ad)", {Value::structure({Value::i32(42), Value::structure({Value::str("x"), v(Value::array("d", {Value::f64(0.5)}))}),
                                           Value::array("d", {Value::f64(1), Value::f64(-2)})})});
    signal("oa{sa{sv}}", {Value::obj("/org/bluez/hci0/dev_C0_FF_EE_00_00_01"),
                          Value::array("{sa{sv}}", {Value::entry(Value::str("org.bluez.Device1"),
                                                                Value::array("{sv}", {Value::entry(Value::str("Address"), v(Value::str("C0:FF:EE:00:00:01")))})),
                                                   Value::entry(Value::str("org.freedesktop.DBus.Properties"), Value::array("{sv}", {}))})});
    signal("", {});
    return out;
}

bool same(const Value& a, const Value& b)
{
    if (a.type != b.type || a.signature != b.signature || a.u != b.u || a.i != b.i || a.s != b.s || a.items.size() != b.items.size()) return false;
    if (a.type == 'd' && !(a.d == b.d || (std::isnan(a.d) && std::isnan(b.d)))) return false;
    for (std::size_t i = 0; i < a.items.size(); ++i)
        if (!same(a.items[i], b.items[i])) return false;
    return true;
}

std::string dbm(double d) { return std::isnan(d) ? "null" : number(d); }

// Les arguments « a|b|c » d'une commande du système.
std::vector<std::string> args(const std::string& s, std::size_t n)
{
    std::vector<std::string> out;
    std::size_t i = 0;
    for (std::size_t k = 0; k + 1 < n; ++k) {
        const std::size_t j = s.find('|', i);
        if (j == std::string::npos) throw Failure("il faut " + std::to_string(n) + " arguments séparés par « | »");
        out.push_back(s.substr(i, j - i));
        i = j + 1;
    }
    out.push_back(s.substr(i));
    return out;
}

Transport transportOf(const std::string& t)
{
    if (t == "tous") return Transport::All;
    if (t == "classiques") return Transport::Classic;
    if (t == "BLE") return Transport::Le;
    throw Failure("transport inconnu : " + t);
}

std::string fields(const AdFields& f)
{
    std::ostringstream o;
    o << "drapeaux=" << (f.hasFlags ? std::to_string(f.flags) : "-") << " nom=" << json(f.name) << (f.shortName ? "(abrégé)" : "") << " uuids=" << joined(f.uuids)
      << " tx=" << (f.hasTxPower ? std::to_string(f.txPower) : "-") << " apparence=" << f.appearance << " fabricant=" << manufacturerText(f.manufacturer)
      << " service=" << serviceDataText(f.serviceData) << " ignorées=" << f.ignored;
    return o.str();
}

std::unique_ptr<Gatt> g_gatt;

Gatt& gatt()
{
    if (!g_gatt) throw Failure("pas de connexion");
    return *g_gatt;
}

std::size_t which(const std::string& u, const std::string& s)
{
    return findCharacteristic(gatt().characteristics(), u, s, gatt().name().empty() ? gatt().address() : gatt().name());
}

std::string characteristicsJson(const Gatt& g)
{
    std::string o = "{\"nom\":" + json(g.name()) + ",\"adresse\":" + json(g.address()) + ",\"caracteristiques\":[";
    bool first = true;
    for (const Characteristic& c : g.characteristics()) {
        o += (first ? "" : ",") + std::string("{\"service\":") + json(shortUuid(c.service)) + ",\"uuid\":" + json(shortUuid(c.uuid)) + ",\"nom\":" +
             json(gattName(c.uuid)) + ",\"proprietes\":" + json(propertiesText(c.properties)) + "}";
        first = false;
    }
    return o + "]}";
}

}  // namespace

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string cmd, arg;
        in >> cmd;
        std::getline(in, arg);
        if (!arg.empty() && arg[0] == ' ') arg.erase(0, 1);
        std::string out;
        try {
            if (cmd == "adresse") {
                const std::string a = normalAddress(arg);
                out = a.empty() ? "erreur pas une adresse" : "ok " + a + " " + std::to_string(addressValue(a));
            } else if (cmd == "hex") {
                std::vector<std::uint8_t> b;
                out = hexBytes(arg, b) ? "ok " + hexText(b.data(), b.size()) : "erreur pas de l'hexadécimal";
            } else if (cmd == "annonce") {
                std::vector<std::uint8_t> b;
                if (!hexBytes(arg, b)) throw Failure("pas de l'hexadécimal");
                out = "ok " + fields(parseAdvertising(b.data(), b.size()));
            } else if (cmd == "ibeacon") {
                const IBeacon b = ibeacon(arg);
                out = "ok " + std::to_string(b.valid) + " " + b.uuid + " " + std::to_string(b.major) + " " + std::to_string(b.minor) + " " + number(b.power);
            } else if (cmd == "classe") {
                out = "ok " + categoryOfClass(static_cast<std::uint32_t>(std::stoul(arg, nullptr, 0)));
            } else if (cmd == "apparence") {
                out = "ok " + categoryOfAppearance(static_cast<std::uint32_t>(std::stoul(arg, nullptr, 0)));
            } else if (cmd == "signature") {
                out = std::string("ok ") + (dbus::validSignature(arg) ? "1" : "0");
            } else if (cmd == "chemin") {
                out = std::string("ok ") + (dbus::validPath(arg) ? "1" : "0");
            } else if (cmd == "decode") {
                std::vector<std::uint8_t> b;
                if (!hexBytes(arg, b)) throw Failure("pas de l'hexadécimal");
                const std::size_t n = dbus::frameLength(b.data(), b.size());
                if (n == 0 || n != b.size()) throw Failure("longueur " + std::to_string(n) + " pour " + std::to_string(b.size()) + " octets");
                const Message m = dbus::decode(b.data(), b.size());
                out = "ok " + std::to_string(m.type) + " " + m.path + " " + m.iface + " " + m.member + " " + body(m);
            } else if (cmd == "aller-retour") {
                int n = 0;
                for (const Message& m : essais())
                    for (bool big : {false, true}) {
                        const std::vector<std::uint8_t> bytes = dbus::encode(m, big);
                        if (dbus::frameLength(bytes.data(), bytes.size()) != bytes.size()) throw Failure("frameLength");
                        const Message r = dbus::decode(bytes.data(), bytes.size());
                        if (r.signature != m.signature || r.body.size() != m.body.size() || r.path != m.path || r.iface != m.iface || r.member != m.member)
                            throw Failure("en-tête relu différent : " + m.signature);
                        for (std::size_t i = 0; i < m.body.size(); ++i)
                            if (!same(r.body[i], m.body[i])) throw Failure("valeur relue différente : " + m.signature + " " + json(r.body[i]) + " " + json(m.body[i]));
                        ++n;
                    }
                out = "ok " + std::to_string(n);
            } else if (cmd == "emettre") {
                Bus bus;
                std::string all;
                for (const Message& m : essais()) {
                    bus.send(m);
                    all += body(m) + "\n";
                }
                // les mêmes, en gros boutisme : le bus les transmet tels quels
                std::cout << all << std::flush;
                out = "ok";
            } else if (cmd == "ecouter") {
                Bus bus;
                bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s",
                         {Value::str("type='signal',interface='org.essai.X'")}, 5000);
                std::cout << "prêt" << std::endl;
                const auto deadline = Clock::now() + std::chrono::milliseconds(static_cast<int>(std::stod(arg) * 1000));
                Message s;
                while (bus.nextSignal(s, deadline))
                    if (s.iface == "org.essai.X") std::cout << body(s) << std::endl;
                out = "ok";
            } else if (cmd == "adaptateurs") {
                std::string o = "[";
                for (const Adapter& a : adapters()) o += (o.size() > 1 ? "," : "") + std::string("{\"nom\":") + json(a.name) + ",\"adresse\":" + json(a.address) + "}";
                out = "ok " + o + "]";
            } else if (cmd == "recherche") {
                const std::vector<std::string> a = args(arg, 3);
                std::string o = "[";
                for (const Device& d : scan(a[0], std::stod(a[1]), transportOf(a[2])))
                    o += (o.size() > 1 ? "," : "") + std::string("{\"nom\":") + json(d.name) + ",\"adresse\":" + json(d.address) + ",\"rssi\":" + dbm(d.rssi) +
                         ",\"type\":" + json(kindText(d.classic, d.le)) + ",\"categorie\":" + json(categoryOf(d)) + ",\"tx\":" + dbm(d.txPower) +
                         ",\"classe\":" + std::to_string(d.deviceClass) + ",\"apparence\":" + std::to_string(d.appearance) + "}";
                out = "ok " + o + "]";
            } else if (cmd == "mesure") {
                const std::vector<std::string> a = args(arg, 3);
                const Measure m = measure(a[0], a[1], std::stod(a[2]));
                std::string o = "{\"nom\":" + json(m.name) + ",\"adresse\":" + json(m.address) + ",\"mesures\":[";
                for (std::size_t i = 0; i < m.samples.size(); ++i) o += (i ? "," : "") + std::string("[") + number(m.samples[i].time) + "," + dbm(m.samples[i].rssi) + "]";
                out = "ok " + o + "]}";
            } else if (cmd == "annonces") {
                const std::vector<std::string> a = args(arg, 3);
                std::string o = "[";
                for (const Advert& ad : listen(a[0], std::stod(a[1]), a[2]))
                    o += (o.size() > 1 ? "," : "") + std::string("{\"instant\":") + number(ad.time) + ",\"adresse\":" + json(ad.address) + ",\"nom\":" + json(ad.name) +
                         ",\"rssi\":" + dbm(ad.rssi) + ",\"tx\":" + dbm(ad.txPower) + ",\"fabricant\":" + json(ad.manufacturer) + ",\"service\":" +
                         json(ad.serviceData) + ",\"uuids\":" + json(ad.uuids) + "}";
                out = "ok " + o + "]";
            } else if (cmd == "uuid") {
                const std::string n = normalUuid(arg);
                out = n.empty() ? "erreur pas un UUID" : "ok " + n + " " + shortUuid(n) + " " + json(gattName(n)) + " " + json(gattLabel(n));
            } else if (cmd == "proprietes") {
                out = "ok " + propertiesText(static_cast<std::uint32_t>(std::stoul(arg, nullptr, 0)));
            } else if (cmd == "cardio") {
                std::vector<std::uint8_t> b;
                if (!hexBytes(arg, b)) throw Failure("pas de l'hexadécimal");
                const HeartRate h = heartRate(b);
                std::string rr;
                for (double r : h.rr) rr += (rr.empty() ? "" : ",") + number(r);
                out = "ok " + std::to_string(h.bpm) + " " + std::to_string(h.contact) + " " + std::to_string(h.contactSupported) + " " + std::to_string(h.energy) +
                      " [" + rr + "]";
            } else if (cmd == "ieee") {
                const std::vector<std::string> a = args(arg, 3);
                std::vector<std::uint8_t> b;
                if (!hexBytes(a[0], b)) throw Failure("pas de l'hexadécimal");
                out = "ok " + number(ieee11073(b, static_cast<std::size_t>(std::stoul(a[1])), a[2] == "16"));
            } else if (cmd == "connecter") {
                const std::vector<std::string> a = args(arg, 3);
                g_gatt.reset();
                g_gatt = connect(a[0], a[1], std::stod(a[2]));
                out = "ok " + characteristicsJson(*g_gatt);
            } else if (cmd == "lire") {
                const std::vector<std::string> a = args(arg, 2);
                const std::vector<std::uint8_t> v = gatt().read(which(a[0], a[1]));
                out = "ok " + hexText(v.data(), v.size());
            } else if (cmd == "ecrire") {
                const std::vector<std::string> a = args(arg, 4);
                std::vector<std::uint8_t> b;
                if (!hexBytes(a[2], b)) throw Failure("pas de l'hexadécimal");
                gatt().write(which(a[0], a[1]), b, a[3] == "1");
                out = "ok";
            } else if (cmd == "notifier") {
                const std::vector<std::string> a = args(arg, 3);
                gatt().notify(which(a[0], a[1]), a[2] == "1");
                out = "ok";
            } else if (cmd == "attendre") {
                const std::vector<std::string> a = args(arg, 3);
                std::vector<std::uint8_t> v;
                out = gatt().next(which(a[0], a[1]), std::stoi(a[2]), v) ? "ok " + hexText(v.data(), v.size()) : "ok rien";
            } else if (cmd == "compter") {
                const std::vector<std::string> a = args(arg, 3);
                const std::size_t i = which(a[0], a[1]);
                std::this_thread::sleep_for(std::chrono::milliseconds(std::stoi(a[2])));
                std::vector<std::uint8_t> v, premier, dernier;
                std::size_t n = 0;
                try {
                    while (gatt().next(i, 0, v)) {
                        if (n == 0) premier = v;
                        dernier = v;
                        ++n;
                    }
                } catch (const Failure&) {
                    // l'appareil perdu, plus rien n'attend
                }
                out = "ok " + std::to_string(n) + " " + hexText(premier.data(), premier.size()) + " " + hexText(dernier.data(), dernier.size());
            } else if (cmd == "patienter") {
                std::this_thread::sleep_for(std::chrono::milliseconds(std::stoi(arg)));
                out = "ok";
            } else if (cmd == "deconnecter") {
                if (g_gatt) g_gatt->close();
                g_gatt.reset();
                out = "ok";
            } else if (cmd == "abandonner") {
                std::cout << "ok" << std::endl;
                std::_Exit(0);
            } else {
                out = "erreur commande inconnue";
            }
        } catch (const std::exception& e) {
            out = std::string("erreur ") + e.what();
        }
        std::cout << out << std::endl;
    }
    return 0;
}
