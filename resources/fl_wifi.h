// fl_wifi.h — le Wi-Fi des programmes générés par Filaire (famille Wi-Fi, 0.53).
// En-tête seul, C++17. Les calculs et la lecture des trames sont dans wifi_calc.cpp, le système dans wifi_transport.cpp
// (wifi_transport.h) : copiés avec lui dans build/gen, et compilés avec le programme quand un VI se sert d'un bloc de la
// famille.
//
// Les réseaux se lisent par l'API du système : Native Wifi sous Windows (wlanapi.dll, chargée à la demande), nl80211
// sous Linux (une socket netlink) ; rien à installer ni à lier. Le RSSI est la puissance reçue d'un point d'accès, en
// dBm.
//
// Les erreurs d'un bloc Wi-Fi ont le code −18 (kWifiError) : aucune interface Wi-Fi, une interface éteinte ou sa radio
// coupée, le service WLAN arrêté, Windows qui refuse l'accès aux réseaux (la localisation, depuis Windows 11 24H2), un
// réglage hors de ses bornes, trop peu de points d'accès pour une position.
#pragma once

#include <cmath>
#include <cstdint>
#include <limits>
#include <new>
#include <string>
#include <vector>

#include "fl_runtime.h"
#include "wifi_transport.h"

namespace flrt {

// Code des erreurs du Wi-Fi.
constexpr int32_t kWifiError = -18;

namespace wifi_detail {

inline std::string origin(const char* where) { return where ? where : ""; }

[[noreturn]] inline void fail(const std::string& what, const char* where) { throw Error(kWifiError, what, origin(where)); }

// Ce que refusent le système et les calculs, sous le code −18.
template <typename F>
inline auto guard(const char* where, F&& f) -> decltype(f())
{
    try {
        return f();
    } catch (const fl::wifi::Failure& e) {
        fail(e.what(), where);
    } catch (const std::bad_alloc&) {
        fail("pas assez de mémoire", where);
    }
}

inline std::string trimmed(const std::string& s)
{
    std::size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t')) --b;
    return s.substr(a, b - a);
}

constexpr double kNaN = std::numeric_limits<double>::quiet_NaN();

}  // namespace wifi_detail

// ------------------------------------------------------------------------------------------------------------------
// Réseaux
// ------------------------------------------------------------------------------------------------------------------

// « Lister les interfaces Wi-Fi » : leur nom ; vide s'il n'y en a aucune.
inline std::vector<std::string> wifi_interfaces(const char* where)
{
    return wifi_detail::guard(where, [] { return fl::wifi::interfaces(); });
}

// « Lister les réseaux Wi-Fi » : les points d'accès visibles, du plus fort au plus faible, en tableaux parallèles.
inline void wifi_scan(const std::string& itf, bool fresh, std::vector<std::string>& names, std::vector<std::string>& bssids, std::vector<double>& rssi,
                      std::vector<int32_t>& channels, std::vector<std::string>& bands, std::vector<std::string>& security, std::vector<double>& ages,
                      const char* where)
{
    const std::vector<fl::wifi::Network> list = wifi_detail::guard(where, [&] { return fl::wifi::scan(itf, fresh); });
    names.clear();
    bssids.clear();
    rssi.clear();
    channels.clear();
    bands.clear();
    security.clear();
    ages.clear();
    for (const fl::wifi::Network& n : list) {
        names.push_back(n.name);
        bssids.push_back(n.bssid);
        rssi.push_back(n.rssi);
        channels.push_back(n.channel);
        bands.push_back(n.band);
        security.push_back(n.security);
        ages.push_back(n.age);
    }
}

// « Réseau Wi-Fi connecté » : connected faux, le reste vide et le RSSI NaN, si l'interface n'est connectée à rien.
inline void wifi_connection(const std::string& itf, bool& connected, std::string& name, std::string& bssid, double& rssi, int32_t& channel,
                            std::string& band, std::string& security, double& rate, const char* where)
{
    const fl::wifi::Connection c = wifi_detail::guard(where, [&] { return fl::wifi::connection(itf); });
    connected = c.connected;
    name = c.network.name;
    bssid = c.network.bssid;
    rssi = c.connected ? c.network.rssi : wifi_detail::kNaN;
    channel = c.network.channel;
    band = c.network.band;
    security = c.network.security;
    rate = c.rate;
}

// « Mesurer le RSSI » : celui d'un point d'accès désigné par son BSSID, ou du plus fort d'un réseau désigné par son nom.
inline double wifi_rssi(const std::string& itf, const std::string& network, bool fresh, bool& found, const char* where)
{
    const std::string wanted = wifi_detail::trimmed(network);
    if (wanted.empty()) wifi_detail::fail("le réseau à mesurer n'est pas désigné : son BSSID (« 3c:a6:2f:12:34:56 ») ou son nom", where);
    const std::string bssid = fl::wifi::normalBssid(wanted);
    const std::vector<fl::wifi::Network> list = wifi_detail::guard(where, [&] { return fl::wifi::scan(itf, fresh); });
    found = true;
    if (!bssid.empty())
        for (const fl::wifi::Network& n : list)
            if (n.bssid == bssid) return n.rssi;
    for (const fl::wifi::Network& n : list)   // du plus fort au plus faible : le premier du nom est le plus fort
        if (n.name == wanted) return n.rssi;
    found = false;
    return wifi_detail::kNaN;
}

// ------------------------------------------------------------------------------------------------------------------
// Puissance et lissage
// ------------------------------------------------------------------------------------------------------------------

// « dBm en mW », « mW en dBm ».
inline double wifi_dbm_to_mw(double dbm) { return fl::wifi::dbmToMw(dbm); }
inline double wifi_mw_to_dbm(double mw) { return fl::wifi::mwToDbm(mw); }

// « Lisser le RSSI » : moyenne glissante, médiane glissante ou moyenne exponentielle, sur une fenêtre de N mesures.
inline std::vector<double> wifi_smooth(const std::vector<double>& rssi, const std::string& method, int32_t window, const char* where)
{
    return wifi_detail::guard(where, [&] { return fl::wifi::smooth(rssi, fl::wifi::smoothingOfName(method), window); });
}

// « Lisser le RSSI pas à pas » : un pas de la moyenne exponentielle ; restart (le premier tour) repart de la mesure.
inline double wifi_smooth_step(double previous, double measure, bool restart, int32_t window, const char* where)
{
    return wifi_detail::guard(where, [&] { return fl::wifi::smoothStep(restart ? wifi_detail::kNaN : previous, measure, window); });
}

// ------------------------------------------------------------------------------------------------------------------
// Distance et position
// ------------------------------------------------------------------------------------------------------------------

// « Distance d'après le RSSI » et « RSSI attendu à une distance » : le modèle log-distance.
inline double wifi_distance(double rssi, double rssiAt1m, double exponent, const char* where)
{
    return wifi_detail::guard(where, [&] { return fl::wifi::distanceOf(rssi, rssiAt1m, exponent); });
}
inline double wifi_rssi_at(double distance, double rssiAt1m, double exponent, const char* where)
{
    return wifi_detail::guard(where, [&] { return fl::wifi::rssiAtDistance(distance, rssiAt1m, exponent); });
}

// « Calibrer le modèle » : le RSSI à 1 m, l'exposant et l'écart type, d'après des mesures.
inline void wifi_calibrate(const std::vector<double>& distances, const std::vector<double>& rssi, double& rssiAt1m, double& exponent, double& sigma,
                           const char* where)
{
    const fl::wifi::Model m = wifi_detail::guard(where, [&] { return fl::wifi::calibrate(distances, rssi); });
    rssiAt1m = m.rssiAt1m;
    exponent = m.exponent;
    sigma = m.sigma;
}

// « Position par trilatération » : la position qui s'accorde le mieux aux distances de trois points d'accès ou plus.
inline void wifi_trilaterate(const std::vector<double>& x, const std::vector<double>& y, const std::vector<double>& distances, double& px, double& py,
                             double& residual, const char* where)
{
    const fl::wifi::Position p = wifi_detail::guard(where, [&] { return fl::wifi::trilaterate(x, y, distances); });
    px = p.x;
    py = p.y;
    residual = p.residual;
}

}  // namespace flrt
