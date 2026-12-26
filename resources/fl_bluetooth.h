// fl_bluetooth.h — le Bluetooth des programmes générés par Filaire (famille Bluetooth, 0.54 ; la connexion GATT, 0.58).
// En-tête seul, C++17. Les calculs, la lecture des annonces et le protocole D-Bus sont dans bluetooth_calc.cpp, le
// système dans bluetooth_transport.cpp (bluetooth_transport.h) : copiés avec lui dans build/gen, et compilés avec le
// programme quand un VI se sert d'un bloc de la famille.
//
// Les appareils se trouvent par le système : BlueZ par le bus système D-Bus sous Linux (sans bibliothèque) ; l'API
// Bluetooth de Windows pour les appareils classiques et WinRT pour le BLE, chargés à la demande ; rien à installer ni à
// lier. Le RSSI est la puissance reçue d'un appareil, en dBm ; ses calculs (lissage, distance, position) sont ceux de la
// famille Wi-Fi (fl_wifi.h).
//
// Les erreurs d'un bloc Bluetooth ont le code −19 (kBluetoothError) : aucun adaptateur, un adaptateur éteint, BlueZ
// absent ou qui refuse, Windows qui refuse l'écoute, une durée hors de ses bornes, un appareil non désigné ; un appareil
// BLE qui ne répond pas, qui n'a pas la caractéristique demandée, qui la refuse, qui demande un appairage, ou qui s'est
// déconnecté.
//
// Un appareil BLE connecté (flrt::BleDevice, 0.58) est une référence, comme une caméra : ses copies désignent la même
// connexion, que « Déconnecter l'appareil BLE » ferme pour toutes, et qui se ferme d'elle-même avec la dernière. Une
// opération à la fois sur une connexion (un verrou) ; une attente de notification le rend toutes les 50 ms. Les valeurs
// sont des octets, dans une chaîne, comme ceux des liaisons (fl_bytes.h).
#pragma once

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <limits>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <vector>

#include "bluetooth_transport.h"
#include "fl_runtime.h"

namespace flrt {

// Code des erreurs du Bluetooth.
constexpr int32_t kBluetoothError = -19;

namespace bt_detail {
struct BleState;
}

// Un appareil BLE connecté (0.58).
class BleDevice {
public:
    std::shared_ptr<bt_detail::BleState> state;   // nul : jamais connecté
};

namespace bt_detail {

inline std::string origin(const char* where) { return where ? where : ""; }

[[noreturn]] inline void fail(const std::string& what, const char* where) { throw Error(kBluetoothError, what, origin(where)); }

// Ce que refusent le système et les calculs, sous le code −19.
template <typename F>
inline auto guard(const char* where, F&& f) -> decltype(f())
{
    try {
        return f();
    } catch (const fl::bt::Failure& e) {
        fail(e.what(), where);
    } catch (const std::bad_alloc&) {
        fail("pas assez de mémoire", where);
    }
}

constexpr double kNaN = std::numeric_limits<double>::quiet_NaN();

inline fl::bt::Transport transportOf(const std::string& type, const char* where)
{
    if (type == "tous") return fl::bt::Transport::All;
    if (type == "classiques") return fl::bt::Transport::Classic;
    if (type == "BLE") return fl::bt::Transport::Le;
    fail("le type de recherche doit être « tous », « classiques » ou « BLE » (pas « " + type + " »)", where);
}

inline double median(std::vector<double> v)
{
    if (v.empty()) return kNaN;
    std::sort(v.begin(), v.end());
    const std::size_t n = v.size();
    return n % 2 ? v[n / 2] : (v[n / 2 - 1] + v[n / 2]) / 2;
}

struct BleState {
    std::mutex m;
    std::unique_ptr<fl::bt::Gatt> gatt;   // nul une fois déconnecté
    std::string name;                     // son nom, ou son adresse : pour les messages
};

inline constexpr const char* kNoDevice = "aucun appareil BLE sur ce fil : « Connecter un appareil BLE » en connecte un";

inline std::vector<std::uint8_t> bytesOf(const std::string& s) { return std::vector<std::uint8_t>(s.begin(), s.end()); }
inline std::string textOf(const std::vector<std::uint8_t>& v) { return std::string(v.begin(), v.end()); }

// L'appareil d'un fil, connecté, et la caractéristique désignée ; le verrou de son état est tenu par l'appelant.
inline fl::bt::Gatt& live(BleState& s, const char* where)
{
    if (!s.gatt) fail("l'appareil BLE « " + s.name + " » est déconnecté : « Connecter un appareil BLE » le reconnecte", where);
    return *s.gatt;
}

inline BleState& state(const BleDevice& d, const char* where)
{
    if (!d.state) fail(kNoDevice, where);
    return *d.state;
}

}  // namespace bt_detail

// ------------------------------------------------------------------------------------------------------------------
// Appareils
// ------------------------------------------------------------------------------------------------------------------

// « Lister les adaptateurs Bluetooth » : leur nom et leur adresse ; vides s'il n'y en a aucun.
inline void bt_adapters(std::vector<std::string>& names, std::vector<std::string>& addresses, const char* where)
{
    const std::vector<fl::bt::Adapter> list = bt_detail::guard(where, [] { return fl::bt::adapters(); });
    names.clear();
    addresses.clear();
    for (const fl::bt::Adapter& a : list) {
        names.push_back(a.name);
        addresses.push_back(a.address);
    }
}

// « Chercher les appareils Bluetooth » : ceux vus pendant la durée, du plus fort au plus faible, en tableaux parallèles.
inline void bt_scan(const std::string& adapter, double seconds, const std::string& type, std::vector<std::string>& names, std::vector<std::string>& addresses,
                    std::vector<double>& rssi, std::vector<std::string>& kinds, std::vector<std::string>& categories, const char* where)
{
    const fl::bt::Transport t = bt_detail::transportOf(type, where);
    const std::vector<fl::bt::Device> list = bt_detail::guard(where, [&] { return fl::bt::scan(adapter, seconds, t); });
    names.clear();
    addresses.clear();
    rssi.clear();
    kinds.clear();
    categories.clear();
    for (const fl::bt::Device& d : list) {
        names.push_back(d.name);
        addresses.push_back(d.address);
        rssi.push_back(d.rssi);
        kinds.push_back(fl::bt::kindText(d.classic, d.le));
        categories.push_back(fl::bt::categoryOf(d));
    }
}

// « Mesurer le RSSI d'un appareil » : chaque mesure de la durée et son instant ; rend leur médiane (NaN, et
// found faux, si l'appareil n'a pas été vu).
inline double bt_rssi(const std::string& adapter, const std::string& device, double seconds, std::vector<double>& samples, std::vector<double>& times,
                      bool& found, std::string& name, std::string& address, const char* where)
{
    if (fl::bt::normalAddress(device).empty() && device.find_first_not_of(" \t") == std::string::npos)
        bt_detail::fail("l'appareil à mesurer n'est pas désigné : son adresse (« C0:FF:EE:00:00:01 ») ou son nom", where);
    const fl::bt::Measure m = bt_detail::guard(where, [&] { return fl::bt::measure(adapter, device, seconds); });
    samples.clear();
    times.clear();
    for (const fl::bt::Sample& s : m.samples) {
        samples.push_back(s.rssi);
        times.push_back(s.time);
    }
    found = !m.address.empty() && !samples.empty();
    name = m.name;
    address = m.address;
    return bt_detail::median(samples);
}

// ------------------------------------------------------------------------------------------------------------------
// Annonces BLE
// ------------------------------------------------------------------------------------------------------------------

// « Écouter les annonces BLE » : une annonce par élément, dans l'ordre où elles arrivent.
inline void bt_listen(const std::string& adapter, double seconds, const std::string& device, std::vector<double>& times, std::vector<std::string>& addresses,
                      std::vector<std::string>& names, std::vector<double>& rssi, std::vector<double>& txPower, std::vector<std::string>& manufacturer,
                      std::vector<std::string>& serviceData, std::vector<std::string>& services, const char* where)
{
    const std::vector<fl::bt::Advert> list = bt_detail::guard(where, [&] { return fl::bt::listen(adapter, seconds, device); });
    times.clear();
    addresses.clear();
    names.clear();
    rssi.clear();
    txPower.clear();
    manufacturer.clear();
    serviceData.clear();
    services.clear();
    for (const fl::bt::Advert& a : list) {
        times.push_back(a.time);
        addresses.push_back(a.address);
        names.push_back(a.name);
        rssi.push_back(a.rssi);
        txPower.push_back(a.txPower);
        manufacturer.push_back(a.manufacturer);
        serviceData.push_back(a.serviceData);
        services.push_back(a.uuids);
    }
}

// ------------------------------------------------------------------------------------------------------------------
// Connexion GATT (0.58)
// ------------------------------------------------------------------------------------------------------------------

// « Connecter un appareil BLE » : l'appareil connecté, ses services et ses caractéristiques lus ; son nom et son adresse.
inline BleDevice bt_connect(const std::string& adapter, const std::string& device, int32_t timeout, std::string& name, std::string& address,
                            const char* where)
{
    if (timeout == 0 || timeout < -1 || timeout > 3600000)
        bt_detail::fail("le délai de connexion va de 1 à 3600000 ms (une heure), ou −1 pour une heure (pas " + std::to_string(timeout) + ")", where);
    const double seconds = timeout < 0 ? 3600.0 : timeout / 1000.0;
    std::unique_ptr<fl::bt::Gatt> g = bt_detail::guard(where, [&] { return fl::bt::connect(adapter, device, seconds); });
    name = g->name();
    address = g->address();
    BleDevice d;
    d.state = std::make_shared<bt_detail::BleState>();
    d.state->name = name.empty() ? address : name;
    d.state->gatt = std::move(g);
    return d;
}

// « Lister les caractéristiques » : en tableaux parallèles, lues à la connexion.
inline void bt_characteristics(const BleDevice& d, std::vector<std::string>& services, std::vector<std::string>& uuids, std::vector<std::string>& names,
                               std::vector<std::string>& properties, const char* where)
{
    bt_detail::BleState& s = bt_detail::state(d, where);
    std::lock_guard<std::mutex> lock(s.m);
    fl::bt::Gatt& g = bt_detail::live(s, where);
    services.clear();
    uuids.clear();
    names.clear();
    properties.clear();
    for (const fl::bt::Characteristic& c : g.characteristics()) {
        services.push_back(fl::bt::shortUuid(c.service));
        uuids.push_back(fl::bt::shortUuid(c.uuid));
        names.push_back(fl::bt::gattName(c.uuid));
        properties.push_back(fl::bt::propertiesText(c.properties));
    }
}

// « Lire une caractéristique » : sa valeur, lue sur l'appareil.
inline std::string bt_read(const BleDevice& d, const std::string& uuid, const std::string& service, const char* where)
{
    bt_detail::BleState& s = bt_detail::state(d, where);
    std::lock_guard<std::mutex> lock(s.m);
    fl::bt::Gatt& g = bt_detail::live(s, where);
    return bt_detail::guard(where, [&] { return bt_detail::textOf(g.read(fl::bt::findCharacteristic(g.characteristics(), uuid, service, s.name))); });
}

// « Écrire une caractéristique ».
inline void bt_write(const BleDevice& d, const std::string& uuid, const std::string& value, bool withResponse, const std::string& service, const char* where)
{
    bt_detail::BleState& s = bt_detail::state(d, where);
    std::lock_guard<std::mutex> lock(s.m);
    fl::bt::Gatt& g = bt_detail::live(s, where);
    bt_detail::guard(where, [&] { g.write(fl::bt::findCharacteristic(g.characteristics(), uuid, service, s.name), bt_detail::bytesOf(value), withResponse); });
}

// « Activer les notifications » (ou les arrêter).
inline void bt_notify(const BleDevice& d, const std::string& uuid, bool on, const std::string& service, const char* where)
{
    bt_detail::BleState& s = bt_detail::state(d, where);
    std::lock_guard<std::mutex> lock(s.m);
    fl::bt::Gatt& g = bt_detail::live(s, where);
    bt_detail::guard(where, [&] { g.notify(fl::bt::findCharacteristic(g.characteristics(), uuid, service, s.name), on); });
}

// « Attendre une notification » : la plus ancienne valeur reçue, attendue au plus le délai (−1 : sans fin) ; vide, et
// received faux, si aucune n'arrive à temps, ou si la tâche est priée de s'arrêter. Le verrou est rendu toutes les 50 ms.
inline std::string bt_wait(const BleDevice& d, const std::string& uuid, int32_t timeout, const std::string& service, bool& received, const char* where)
{
    bt_detail::BleState& s = bt_detail::state(d, where);
    const auto start = std::chrono::steady_clock::now();
    received = false;
    std::size_t index = 0;
    {
        std::lock_guard<std::mutex> lock(s.m);
        fl::bt::Gatt& g = bt_detail::live(s, where);
        index = bt_detail::guard(where, [&] { return fl::bt::findCharacteristic(g.characteristics(), uuid, service, s.name); });
    }
    for (;;) {
        int slice = 50;
        if (timeout >= 0) {
            const auto spent = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
            slice = static_cast<int>((std::max<long long>)(0, (std::min<long long>)(50, timeout - spent)));
        }
        std::vector<std::uint8_t> v;
        bool got = false;
        {
            std::lock_guard<std::mutex> lock(s.m);
            fl::bt::Gatt& g = bt_detail::live(s, where);
            got = bt_detail::guard(where, [&] { return g.next(index, slice, v); });
        }
        if (got) {
            received = true;
            return bt_detail::textOf(v);
        }
        const auto spent = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
        if ((timeout >= 0 && spent >= timeout) || stop_requested()) return std::string();
    }
}

// « Déconnecter l'appareil BLE » : pour toutes ses copies ; rien s'il ne l'est plus.
inline void bt_disconnect(const BleDevice& d)
{
    if (!d.state) return;
    std::unique_ptr<fl::bt::Gatt> g;
    {
        std::lock_guard<std::mutex> lock(d.state->m);
        g = std::move(d.state->gatt);
    }
    if (!g) return;
    try {
        g->close();
    } catch (...) {
        // déjà perdu : rien à rendre
    }
}

// « Décoder la fréquence cardiaque ».
inline void bt_heart_rate(const std::string& value, int32_t& bpm, bool& contact, bool& supported, int32_t& energy, std::vector<double>& rr, const char* where)
{
    const fl::bt::HeartRate h = bt_detail::guard(where, [&] { return fl::bt::heartRate(bt_detail::bytesOf(value)); });
    bpm = h.bpm;
    contact = h.contact;
    supported = h.contactSupported;
    energy = h.energy;
    rr = h.rr;
}

// « Décoder un nombre IEEE 11073 ».
inline double bt_ieee11073(const std::string& value, int32_t offset, bool sfloat, const char* where)
{
    if (offset < 0) bt_detail::fail("la position d'un nombre IEEE 11073 ne peut pas être négative (" + std::to_string(offset) + ")", where);
    return bt_detail::guard(where, [&] { return fl::bt::ieee11073(bt_detail::bytesOf(value), static_cast<std::size_t>(offset), sfloat); });
}

// « Lire un iBeacon » : l'UUID, le major, le minor et la puissance mesurée à 1 m d'une balise.
inline void bt_ibeacon(const std::string& data, bool& valid, std::string& uuid, int32_t& major, int32_t& minor, double& power, const char* where)
{
    const fl::bt::IBeacon b = bt_detail::guard(where, [&] { return fl::bt::ibeacon(data); });
    valid = b.valid;
    uuid = b.uuid;
    major = b.major;
    minor = b.minor;
    power = b.power;
}

}  // namespace flrt
