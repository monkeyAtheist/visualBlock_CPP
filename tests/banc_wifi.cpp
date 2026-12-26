// banc_wifi.cpp — le banc des essais du Wi-Fi (Filaire 0.53) : les trames, les calculs du RSSI, et le transport.
//
// Chaque ligne de l'entrée est une commande, chaque ligne de la sortie son résultat : « ok … » ou « erreur MESSAGE ».
// Les textes passent en hexadécimal, à l'aller comme au retour (« - » : vide) ; les nombres en décimal (nan et inf
// compris) ; une liste de nombres, séparés par des virgules (« - » : vide).
//
//   ssid HEX                         ok HEX                     le SSID en texte
//   bssid HEX                        ok HEX                     un BSSID ramené à « aa:bb:… » (vide : pas un BSSID)
//   ie HEX PRIVACY                   ok HEX|- HEX               le SSID des éléments (- : aucun), la sécurité
//   canal MHZ                        ok CANAL HEX               le canal et la bande
//   choisir HEX HEX…                 ok INDICE                  l'interface désignée parmi celles-ci
//   trier RSSI,HEX(nom),HEX(bssid)…  ok HEX(bssid)…             le tri des réseaux
//   dbm X… | mw X…                   ok Y…
//   lisser HEX(méthode) N LISTE      ok LISTE
//   pas PRÉCÉDENT MESURE N           ok Y
//   distance RSSI A N                ok D
//   attendu D A N                    ok RSSI
//   calibrer LISTE LISTE             ok A N SIGMA RETENUES
//   trilaterer LISTE LISTE LISTE     ok X Y ÉCART
//   interfaces                       ok HEX…
//   balayer HEX FRAIS                ok N, puis par réseau : HEX(nom) BSSID RSSI FRÉQUENCE CANAL HEX(bande) HEX(sécurité) ÂGE
//   connexion HEX                    ok CONNECTÉ HEX(nom) BSSID RSSI FRÉQUENCE CANAL HEX(bande) HEX(sécurité) DÉBIT
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "wifi_transport.h"

namespace {

std::string hex(const std::string& s)
{
    if (s.empty()) return "-";
    static const char digits[] = "0123456789abcdef";
    std::string out;
    for (unsigned char c : s) {
        out += digits[c >> 4];
        out += digits[c & 15];
    }
    return out;
}

std::string unhex(const std::string& h)
{
    if (h == "-") return std::string();
    std::string out;
    for (std::size_t i = 0; i + 1 < h.size(); i += 2) out += static_cast<char>(std::strtol(h.substr(i, 2).c_str(), nullptr, 16));
    return out;
}

std::string num(double v)
{
    char b[64];
    std::snprintf(b, sizeof b, "%.17g", v);
    return b;
}

double parse(const std::string& t) { return std::strtod(t.c_str(), nullptr); }

std::vector<double> list(const std::string& t)
{
    std::vector<double> v;
    if (t == "-") return v;
    std::stringstream ss(t);
    std::string item;
    while (std::getline(ss, item, ',')) v.push_back(parse(item));
    return v;
}

std::string joined(const std::vector<double>& v)
{
    if (v.empty()) return "-";
    std::string s;
    for (double x : v) s += (s.empty() ? "" : ",") + num(x);
    return s;
}

std::string networkText(const fl::wifi::Network& n)
{
    return hex(n.name) + " " + (n.bssid.empty() ? "-" : n.bssid) + " " + num(n.rssi) + " " + std::to_string(n.frequency) + " " +
           std::to_string(n.channel) + " " + hex(n.band) + " " + hex(n.security);
}

std::string run(const std::vector<std::string>& a)
{
    namespace w = fl::wifi;
    const std::string& c = a[0];
    const auto bytes = [](const std::string& s) { return reinterpret_cast<const std::uint8_t*>(s.data()); };
    if (c == "ssid") {
        const std::string b = unhex(a.at(1));
        return hex(w::ssidText(bytes(b), b.size()));
    }
    if (c == "bssid") return hex(w::normalBssid(unhex(a.at(1))));
    if (c == "ie") {
        const std::string b = unhex(a.at(1));
        std::string name;
        const bool has = w::ieSsid(bytes(b), b.size(), name);
        return (has ? (name.empty() ? std::string("vide") : hex(name)) : std::string("-")) + " " + hex(w::ieSecurity(bytes(b), b.size(), a.at(2) == "1"));
    }
    if (c == "canal") {
        const auto f = static_cast<std::int32_t>(std::atol(a.at(1).c_str()));
        return std::to_string(w::channelOf(f)) + " " + hex(w::bandOf(f));
    }
    if (c == "choisir") {
        std::vector<std::string> names;
        for (std::size_t i = 2; i < a.size(); ++i) names.push_back(unhex(a[i]));
        return std::to_string(w::pick(names, unhex(a.at(1))));
    }
    if (c == "trier") {
        std::vector<w::Network> v;
        for (std::size_t i = 1; i < a.size(); ++i) {
            std::stringstream ss(a[i]);
            std::string rssi, name, bssid;
            std::getline(ss, rssi, ',');
            std::getline(ss, name, ',');
            std::getline(ss, bssid, ',');
            w::Network n;
            n.rssi = parse(rssi);
            n.name = unhex(name);
            n.bssid = unhex(bssid);
            v.push_back(n);
        }
        w::sortNetworks(v);
        std::string s;
        for (const w::Network& n : v) s += (s.empty() ? "" : " ") + hex(n.bssid);
        return s;
    }
    if (c == "dbm" || c == "mw") {
        std::string s;
        for (std::size_t i = 1; i < a.size(); ++i) s += (s.empty() ? "" : " ") + num(c == "dbm" ? w::dbmToMw(parse(a[i])) : w::mwToDbm(parse(a[i])));
        return s;
    }
    if (c == "lisser") return joined(w::smooth(list(a.at(3)), w::smoothingOfName(unhex(a.at(1))), std::atoll(a.at(2).c_str())));
    if (c == "pas") return num(w::smoothStep(parse(a.at(1)), parse(a.at(2)), std::atoll(a.at(3).c_str())));
    if (c == "distance") return num(w::distanceOf(parse(a.at(1)), parse(a.at(2)), parse(a.at(3))));
    if (c == "attendu") return num(w::rssiAtDistance(parse(a.at(1)), parse(a.at(2)), parse(a.at(3))));
    if (c == "calibrer") {
        const w::Model m = w::calibrate(list(a.at(1)), list(a.at(2)));
        return num(m.rssiAt1m) + " " + num(m.exponent) + " " + num(m.sigma) + " " + std::to_string(m.used);
    }
    if (c == "trilaterer") {
        const w::Position p = w::trilaterate(list(a.at(1)), list(a.at(2)), list(a.at(3)));
        return num(p.x) + " " + num(p.y) + " " + num(p.residual);
    }
    if (c == "interfaces") {
        std::string s;
        for (const std::string& n : w::interfaces()) s += (s.empty() ? "" : " ") + hex(n);
        return s.empty() ? "-" : s;
    }
    if (c == "balayer") {
        const std::vector<w::Network> v = w::scan(unhex(a.at(1)), a.at(2) == "1");
        std::string s = std::to_string(v.size());
        for (const w::Network& n : v) s += " " + networkText(n) + " " + num(n.age);
        return s;
    }
    if (c == "connexion") {
        const w::Connection k = w::connection(unhex(a.at(1)));
        return std::string(k.connected ? "1" : "0") + " " + networkText(k.network) + " " + num(k.rate);
    }
    throw std::runtime_error("commande inconnue : " + c);
}

}  // namespace

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        std::vector<std::string> a;
        std::stringstream ss(line);
        std::string t;
        while (ss >> t) a.push_back(t);
        if (a.empty()) continue;
        try {
            const std::string r = run(a);
            std::cout << "ok " << r << "\n";
        } catch (const fl::wifi::Unsupported& e) {
            std::cout << "erreur " << e.what() << "\n";
        } catch (const std::exception& e) {
            std::cout << "erreur " << e.what() << "\n";
        }
        std::cout.flush();
    }
    return 0;
}
