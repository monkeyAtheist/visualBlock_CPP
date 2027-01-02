// banc_wifi_windows.cpp — la branche Windows de wifi_transport.cpp (la famille Wi-Fi, 0.53), exécutée sous Linux contre un
// faux Native Wifi : deux interfaces (l'une au nom accentué), des points d'accès de toutes les sortes (WPA2/WPA3, ouvert,
// WEP, caché, 5 et 6 GHz), une connexion ; et ce qui tourne mal : le service WLAN arrêté, la localisation refusée
// (Windows 11 24H2), la radio coupée, un balayage qui échoue ou ne dit jamais sa fin, une liste plus courte que son
// compte, des éléments d'information hors du tampon, une notification encore en route quand la session se ferme.
//
// Le faux surveille la discipline de qui l'appelle : une session jamais refermée ou refermée deux fois, un bloc rendu
// par Native Wifi jamais libéré (WlanFreeMemory) ou libéré deux fois, un événement refermé avant la session dont une
// notification peut encore le toucher, SetEvent sur un événement refermé, une bibliothèque chargée sans le chemin du
// système… autant de fautes qu'il compte, et que le banc veut à zéro.
//
// Le temps des attentes est accéléré : WaitForSingleObject et Sleep n'attendent réellement que le centième de ce qu'on
// leur demande, et retiennent ce qui leur a été demandé.
//
//   g++ -std=c++17 -I resources -I tests/winstub tests/banc_wifi_windows.cpp resources/wifi_calc.cpp -pthread -o banc
//   ./banc [partie]
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <string>
#include <thread>
#include <vector>

#define _WIN32 1
#include "wifi_transport.cpp"
#undef _WIN32

namespace faux {

using fl::wifi::BssEntry;
using fl::wifi::BssList;
using fl::wifi::Callback;
using fl::wifi::ConnectionAttributes;
using fl::wifi::Failure;
using fl::wifi::Guid;
using fl::wifi::InterfaceList;
using fl::wifi::Network;
using fl::wifi::NotificationData;
using fl::wifi::Ssid;

int g_checks = 0;
bool g_echec = false;

void check(bool ok, const std::string& quoi)
{
    ++g_checks;
    if (!ok) {
        g_echec = true;
        std::printf("ÉCHEC : %s\n", quoi.c_str());
    }
}

std::mutex g_m;
std::vector<std::string> g_fautes;
std::vector<std::string> g_ordre;               // les fermetures, dans l'ordre
std::map<void*, std::string> g_memoire;         // ce que le faux a alloué et attend de voir rendu
std::vector<unsigned long> g_attentes;          // ce que WaitForSingleObject a reçu
std::vector<unsigned long> g_sommes;            // ce que Sleep a reçu
int g_balayages = 0;

void faute(const std::string& f)
{
    std::lock_guard<std::mutex> lock(g_m);
    g_fautes.push_back(f);
}

constexpr std::uint64_t kMaintenant = 133800000000000000ULL;   // un FILETIME de 2025

// --- la scène -------------------------------------------------------------------------------------------------------

struct FauxBss {
    std::string ssid;
    std::uint8_t mac[6];
    std::int32_t rssi;
    std::uint32_t khz;
    std::uint16_t caps;
    std::string ies;
    double age;
};

struct FauxItf {
    Guid guid;
    std::u16string description;
    bool connecte = false;
    std::string ssid;
    std::uint8_t mac[6] = {};
    std::uint32_t qualite = 0;
    std::uint32_t debitKbps = 0;
    std::int32_t auth = 0;
    bool rssiConnu = true;
    std::int32_t rssi = 0;
    std::uint32_t canal = 0;
    std::vector<FauxBss> bss;
};

struct Scene {
    bool sansDll = false;
    std::uint32_t erreurOuverture = 0;
    std::uint32_t erreurBalayage = 0;
    std::uint32_t erreurListe = 0;
    std::uint32_t erreurConnexion = 0;
    bool inscriptionRefusee = false;
    std::string notification = "fini";   // fini, echec, jamais, tardive
    bool listeCourte = false;            // dwTotalSize plus court que le compte
    bool ieHors = false;                 // l'offset des éléments d'information hors du tampon
    std::vector<FauxItf> itfs;
};
Scene g;

std::string octets(std::initializer_list<int> v)
{
    std::string s;
    for (int b : v) s += static_cast<char>(b);
    return s;
}
std::string element(int id, const std::string& corps) { return octets({id, static_cast<int>(corps.size())}) + corps; }
std::string rsn(std::initializer_list<int> akms, int caps)
{
    std::string b = octets({1, 0, 0x00, 0x0F, 0xAC, 4, 1, 0, 0x00, 0x0F, 0xAC, 4});
    b += octets({static_cast<int>(akms.size()), 0});
    for (int a : akms) b += octets({0x00, 0x0F, 0xAC, a});
    b += octets({caps & 0xFF, caps >> 8});
    return element(48, b);
}

void installe()
{
    g = Scene();
    FauxItf a;
    a.guid = {0x11111111, 0x2222, 0x3333, {1, 2, 3, 4, 5, 6, 7, 8}};
    a.description = u"Intel(R) Wi-Fi 6 AX201 160MHz";
    a.connecte = true;
    a.ssid = "Livebox-1234";
    const std::uint8_t box[6] = {0x3c, 0xa6, 0x2f, 0x12, 0x34, 0x56};
    std::memcpy(a.mac, box, 6);
    a.qualite = 92;   // −54 dBm
    a.debitKbps = 866700;
    a.auth = 9;
    a.rssi = -51;
    a.canal = 6;
    a.bss = {
        {"Livebox-1234", {0x3c, 0xa6, 0x2f, 0x12, 0x34, 0x56}, -48, 2437000, 0x0411, element(0, "Livebox-1234") + rsn({2, 8}, 0x0080), 0.25},
        {"Livebox-1234", {0x3c, 0xa6, 0x2f, 0x12, 0x34, 0x57}, -61, 5500000, 0x0011, element(0, "Livebox-1234") + rsn({2, 8}, 0x0080), 1.5},
        {"", {0x02, 0x11, 0x22, 0x33, 0x44, 0x55}, -70, 5180000, 0x0011, element(0, "") + rsn({2}, 0), 3},
        {"Caf\xc3\xa9 du coin", {0xa0, 0xb1, 0xc2, 0xd3, 0xe4, 0xf5}, -80, 2412000, 0x0001, element(0, "Caf\xc3\xa9 du coin"), 4},
        {"Labo", {0x00, 0x1b, 0x2c, 0x3d, 0x4e, 0x5f}, -66, 5955000, 0x0011, element(0, "Labo") + rsn({12}, 0x00C0), 0.5},
        {"Vieux", {0x00, 0x0c, 0x41, 0x01, 0x02, 0x03}, -90, 2462000, 0x0011, std::string(), 10},
    };
    g.itfs.push_back(a);
    FauxItf b;
    b.guid = {0x44444444, 0x5555, 0x6666, {9, 9, 9, 9, 9, 9, 9, 9}};
    b.description = u"R\u00e9seau sans fil USB \U0001F4F6";
    b.connecte = false;
    b.bss = {{"Voisin", {0x00, 0x11, 0x11, 0x11, 0x11, 0x11}, -75, 2412000, 0x0011, element(0, "Voisin") + rsn({2}, 0), 2}};
    g.itfs.push_back(b);
}

FauxItf* interfaceDe(const Guid* guid)
{
    if (!guid) return nullptr;
    for (FauxItf& i : g.itfs)
        if (std::memcmp(&i.guid, guid, sizeof(Guid)) == 0) return &i;
    return nullptr;
}

void* alloue(std::size_t n, const std::string& quoi)
{
    void* p = std::calloc(1, n);
    std::lock_guard<std::mutex> lock(g_m);
    g_memoire[p] = quoi;
    return p;
}

// --- les sessions et leurs notifications ----------------------------------------------------------------------------

struct Session {
    bool ouverte = true;
    std::uint32_t source = 0;
    Callback rappel = nullptr;
    void* contexte = nullptr;
    std::vector<std::thread> fils;   // les notifications en route
};
std::map<void*, Session*> g_sessions;

Session* session(void* h, const char* quoi)
{
    std::lock_guard<std::mutex> lock(g_m);
    auto it = g_sessions.find(h);
    if (it == g_sessions.end() || !it->second->ouverte) {
        g_fautes.push_back(std::string(quoi) + " sur une session inconnue ou refermée");
        return nullptr;
    }
    return it->second;
}

void notifie(Session* s, const Guid& guid, std::uint32_t code)
{
    Callback rappel = nullptr;
    void* contexte = nullptr;
    {
        std::lock_guard<std::mutex> lock(g_m);
        if (s->source != 0x8 || !s->rappel) return;   // désinscrite : rien
        rappel = s->rappel;
        contexte = s->contexte;
    }
    NotificationData d{};
    d.source = 0x8;
    d.code = code;
    d.guid = guid;
    rappel(&d, contexte);
}

std::uint32_t __stdcall fauxOuvre(std::uint32_t version, void* reserve, std::uint32_t* negociee, void** h)
{
    if (version != 2) faute("WlanOpenHandle : version du client " + std::to_string(version) + " (2 attendu)");
    if (reserve) faute("WlanOpenHandle : pReserved non nul");
    if (!negociee || !h) {
        faute("WlanOpenHandle : pointeur nul");
        return 87;
    }
    if (g.erreurOuverture) return g.erreurOuverture;
    auto* s = new Session;
    std::lock_guard<std::mutex> lock(g_m);
    g_sessions[s] = s;
    *negociee = 2;
    *h = s;
    return 0;
}

std::uint32_t __stdcall fauxFerme(void* h, void* reserve)
{
    if (reserve) faute("WlanCloseHandle : pReserved non nul");
    Session* s = session(h, "WlanCloseHandle");
    if (!s) return 6;
    // Comme Windows : la fermeture attend la fin des notifications en cours.
    std::vector<std::thread> fils;
    {
        std::lock_guard<std::mutex> lock(g_m);
        fils.swap(s->fils);
    }
    for (std::thread& t : fils) t.join();
    std::lock_guard<std::mutex> lock(g_m);
    s->ouverte = false;
    s->rappel = nullptr;
    g_ordre.push_back("session");
    return 0;
}

std::uint32_t __stdcall fauxInterfaces(void* h, void* reserve, InterfaceList** sortie)
{
    if (reserve) faute("WlanEnumInterfaces : pReserved non nul");
    if (!session(h, "WlanEnumInterfaces")) return 6;
    const std::size_t n = g.itfs.size();
    const std::size_t taille = std::max(sizeof(InterfaceList), offsetof(InterfaceList, items) + n * sizeof(fl::wifi::InterfaceInfo));
    auto* l = static_cast<InterfaceList*>(alloue(taille, "WlanEnumInterfaces"));
    l->count = static_cast<std::uint32_t>(n);
    for (std::size_t i = 0; i < n; ++i) {
        l->items[i].guid = g.itfs[i].guid;
        std::memcpy(l->items[i].description, g.itfs[i].description.c_str(), (g.itfs[i].description.size() + 1) * sizeof(char16_t));
        l->items[i].state = g.itfs[i].connecte ? 1 : 4;
    }
    *sortie = l;
    return 0;
}

std::uint32_t __stdcall fauxBalaie(void* h, const Guid* guid, const Ssid* ssid, const void* ie, void* reserve)
{
    Session* s = session(h, "WlanScan");
    if (!s) return 6;
    if (ssid || ie || reserve) faute("WlanScan : un SSID, des éléments ou pReserved inattendus");
    if (!interfaceDe(guid)) return 87;
    if (g.erreurBalayage) return g.erreurBalayage;
    ++g_balayages;
    if (g.notification == "jamais") return 0;
    const Guid gd = *guid;
    const std::string mode = g.notification;
    std::lock_guard<std::mutex> lock(g_m);
    s->fils.emplace_back([s, gd, mode] {
        std::this_thread::sleep_for(std::chrono::milliseconds(15));
        // Une seconde notification, partie avant la désinscription et livrée après : la session la verra arriver en se
        // refermant. Sa fonction se lit avant la première notification : celle-ci réveille qui attend, et il se désinscrit
        // aussitôt.
        Callback rappel = nullptr;
        void* contexte = nullptr;
        {
            std::lock_guard<std::mutex> l2(g_m);
            rappel = s->rappel;
            contexte = s->contexte;
        }
        notifie(s, gd, mode == "echec" ? 8 : 7);
        if (mode != "tardive") return;
        std::this_thread::sleep_for(std::chrono::milliseconds(60));
        if (!rappel) return;
        NotificationData d{};
        d.source = 0x8;
        d.code = 7;
        d.guid = gd;
        rappel(&d, contexte);
    });
    return 0;
}

std::uint32_t __stdcall fauxInscrit(void* h, std::uint32_t source, int ignorer, Callback rappel, void* contexte, void* reserve, std::uint32_t* avant)
{
    Session* s = session(h, "WlanRegisterNotification");
    if (!s) return 6;
    if (reserve) faute("WlanRegisterNotification : pReserved non nul");
    if (source != 0 && g.inscriptionRefusee) return 87;
    if (source != 0 && source != 0x8) faute("WlanRegisterNotification : source inattendue " + std::to_string(source));
    if (source != 0 && !rappel) faute("WlanRegisterNotification : pas de fonction de rappel");
    (void)ignorer;
    std::lock_guard<std::mutex> lock(g_m);
    if (avant) *avant = s->source;
    s->source = source;
    s->rappel = source ? rappel : nullptr;
    s->contexte = source ? contexte : nullptr;
    if (!source) g_ordre.push_back("désinscription");
    return 0;
}

std::uint32_t __stdcall fauxListe(void* h, const Guid* guid, const Ssid* ssid, std::int32_t type, int securite, void* reserve, BssList** sortie)
{
    if (!session(h, "WlanGetNetworkBssList")) return 6;
    if (reserve) faute("WlanGetNetworkBssList : pReserved non nul");
    if (ssid && type == 3) faute("WlanGetNetworkBssList : un SSID avec dot11_BSS_type_any");
    (void)securite;
    FauxItf* itf = interfaceDe(guid);
    if (!itf) return 87;
    if (g.erreurListe) return g.erreurListe;
    const std::size_t n = itf->bss.size();
    const std::size_t entete = offsetof(BssList, entries);
    std::size_t ies = 0;
    for (const FauxBss& b : itf->bss) ies += b.ies.size();
    std::size_t total = entete + n * sizeof(BssEntry) + ies;
    if (g.listeCourte) total = entete + (n - 1) * sizeof(BssEntry);   // l'entrée n − 1 et les éléments ne tiennent pas
    // Exactement la taille annoncée : ASan voit ce qui se lirait au-delà.
    auto* l = static_cast<BssList*>(alloue(std::max(total, sizeof(BssList)), "WlanGetNetworkBssList"));
    l->totalSize = static_cast<std::uint32_t>(total);
    l->count = static_cast<std::uint32_t>(n);
    std::size_t blob = entete + n * sizeof(BssEntry);
    for (std::size_t i = 0; i < n && entete + (i + 1) * sizeof(BssEntry) <= std::max(total, sizeof(BssList)); ++i) {
        const FauxBss& b = itf->bss[i];
        BssEntry& e = *reinterpret_cast<BssEntry*>(reinterpret_cast<std::uint8_t*>(l) + entete + i * sizeof(BssEntry));
        e.ssid.length = static_cast<std::uint32_t>(b.ssid.size());
        std::memcpy(e.ssid.bytes, b.ssid.data(), b.ssid.size());
        std::memcpy(e.bssid, b.mac, 6);
        e.bssType = 1;
        e.phyType = 7;
        e.rssi = b.rssi;
        e.linkQuality = static_cast<std::uint32_t>(std::clamp(2 * (b.rssi + 100), 0, 100));
        e.beaconPeriod = 100;
        e.hostTimestamp = kMaintenant - static_cast<std::uint64_t>(b.age * 1e7);
        e.capability = b.caps;
        e.centerFrequency = b.khz;
        const std::size_t debut = entete + i * sizeof(BssEntry);
        if (!g.listeCourte && !b.ies.empty()) {
            std::memcpy(reinterpret_cast<std::uint8_t*>(l) + blob, b.ies.data(), b.ies.size());
            e.ieOffset = static_cast<std::uint32_t>(blob - debut);
            e.ieSize = static_cast<std::uint32_t>(b.ies.size());
            blob += b.ies.size();
        }
        if (g.ieHors && i == 0) {
            e.ieOffset = static_cast<std::uint32_t>(total - debut - 4);   // ses 40 octets dépasseraient la fin
            e.ieSize = 40;
        }
    }
    *sortie = l;
    return 0;
}

std::uint32_t __stdcall fauxDemande(void* h, const Guid* guid, std::int32_t op, void* reserve, std::uint32_t* taille, void** donnees, std::int32_t* type)
{
    if (!session(h, "WlanQueryInterface")) return 6;
    if (reserve) faute("WlanQueryInterface : pReserved non nul");
    FauxItf* itf = interfaceDe(guid);
    if (!itf || !taille || !donnees) return 87;
    if (type) *type = 0;
    if (op == 7) {
        if (g.erreurConnexion) return g.erreurConnexion;
        if (!itf->connecte) return 5023;
        auto* c = static_cast<ConnectionAttributes*>(alloue(sizeof(ConnectionAttributes), "current_connection"));
        c->state = 1;
        const char16_t profil[] = u"Livebox-1234";
        std::memcpy(c->profile, profil, sizeof profil);
        c->association.ssid.length = static_cast<std::uint32_t>(itf->ssid.size());
        std::memcpy(c->association.ssid.bytes, itf->ssid.data(), itf->ssid.size());
        c->association.bssType = 1;
        std::memcpy(c->association.bssid, itf->mac, 6);
        c->association.signalQuality = itf->qualite;
        c->association.rxRate = itf->debitKbps;
        c->association.txRate = itf->debitKbps;
        c->security.enabled = 1;
        c->security.auth = itf->auth;
        *taille = sizeof(ConnectionAttributes);
        *donnees = c;
        return 0;
    }
    if (op == 0x10000102) {
        if (!itf->rssiConnu) return 50;
        auto* v = static_cast<std::int32_t*>(alloue(4, "rssi"));
        *v = itf->rssi;
        *taille = 4;
        *donnees = v;
        return 0;
    }
    if (op == 8) {
        auto* v = static_cast<std::uint32_t*>(alloue(4, "channel_number"));
        *v = itf->canal;
        *taille = 4;
        *donnees = v;
        return 0;
    }
    faute("WlanQueryInterface : opcode inattendu " + std::to_string(op));
    return 87;
}

void __stdcall fauxLibere(void* p)
{
    std::lock_guard<std::mutex> lock(g_m);
    if (!g_memoire.erase(p)) {
        g_fautes.push_back("WlanFreeMemory d'un bloc inconnu ou déjà rendu");
        return;
    }
    std::free(p);
}

// --- les événements -------------------------------------------------------------------------------------------------

struct Evenement {
    std::mutex m;
    std::condition_variable cv;
    bool signale = false;
    bool ferme = false;
};
std::vector<Evenement*> g_evenements;   // jamais détruits : un usage après fermeture se voit

const HMODULE kWlan = reinterpret_cast<HMODULE>(0x5157);

template <typename F>
FARPROC fonction(F f)
{
    return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(f));
}

}  // namespace faux

// --- Windows, tel que le faux le joue ---------------------------------------------------------------------------------

UINT GetSystemDirectoryW(LPWSTR buffer, UINT size)
{
    const std::wstring dir = L"C:\\Windows\\system32";
    if (size <= dir.size()) return static_cast<UINT>(dir.size() + 1);
    std::wmemcpy(buffer, dir.c_str(), dir.size() + 1);
    return static_cast<UINT>(dir.size());
}

HMODULE LoadLibraryW(LPCWSTR path)
{
    const std::wstring p(path);
    if (p.rfind(L"C:\\Windows\\system32\\", 0) != 0) faux::faute("bibliothèque chargée sans le chemin du système");
    if (p == L"C:\\Windows\\system32\\wlanapi.dll") return faux::g.sansDll ? nullptr : faux::kWlan;
    faux::faute("bibliothèque inattendue");
    return nullptr;
}

FARPROC GetProcAddress(HMODULE module, LPCSTR name)
{
    using faux::fonction;
    const std::string n(name);
    if (module != faux::kWlan) faux::faute("GetProcAddress sur une bibliothèque inconnue");
    if (n == "WlanOpenHandle") return fonction(&faux::fauxOuvre);
    if (n == "WlanCloseHandle") return fonction(&faux::fauxFerme);
    if (n == "WlanEnumInterfaces") return fonction(&faux::fauxInterfaces);
    if (n == "WlanScan") return fonction(&faux::fauxBalaie);
    if (n == "WlanRegisterNotification") return fonction(&faux::fauxInscrit);
    if (n == "WlanGetNetworkBssList") return fonction(&faux::fauxListe);
    if (n == "WlanQueryInterface") return fonction(&faux::fauxDemande);
    if (n == "WlanFreeMemory") return fonction(&faux::fauxLibere);
    faux::faute("GetProcAddress inattendu : " + n);
    return nullptr;
}

HANDLE CreateEventW(LPSECURITY_ATTRIBUTES, BOOL manuel, BOOL initial, LPCWSTR)
{
    if (!manuel) faux::faute("CreateEventW : un événement à réarmement automatique");
    auto* e = new faux::Evenement;
    e->signale = initial != 0;
    std::lock_guard<std::mutex> lock(faux::g_m);
    faux::g_evenements.push_back(e);
    return e;
}

namespace faux {
Evenement* evenement(HANDLE h, const char* quoi)
{
    std::lock_guard<std::mutex> lock(g_m);
    for (Evenement* e : g_evenements)
        if (e == h) {
            if (e->ferme) g_fautes.push_back(std::string(quoi) + " sur un événement refermé");
            return e->ferme ? nullptr : e;
        }
    g_fautes.push_back(std::string(quoi) + " sur un handle inconnu");
    return nullptr;
}
}  // namespace faux

BOOL SetEvent(HANDLE h)
{
    faux::Evenement* e = faux::evenement(h, "SetEvent");
    if (!e) return FALSE;
    {
        std::lock_guard<std::mutex> lock(e->m);
        e->signale = true;
    }
    e->cv.notify_all();
    return TRUE;
}

DWORD WaitForSingleObject(HANDLE h, DWORD ms)
{
    {
        std::lock_guard<std::mutex> lock(faux::g_m);
        faux::g_attentes.push_back(ms);
    }
    faux::Evenement* e = faux::evenement(h, "WaitForSingleObject");
    if (!e) return 0xFFFFFFFF;
    std::unique_lock<std::mutex> lock(e->m);
    const bool ok = e->cv.wait_for(lock, std::chrono::milliseconds(ms / 100), [e] { return e->signale; });
    return ok ? 0 : 0x102;
}

BOOL CloseHandle(HANDLE h)
{
    faux::Evenement* e = faux::evenement(h, "CloseHandle");
    if (!e) return FALSE;
    std::lock_guard<std::mutex> lock(faux::g_m);
    e->ferme = true;
    faux::g_ordre.push_back("événement");
    return TRUE;
}

void Sleep(DWORD ms)
{
    {
        std::lock_guard<std::mutex> lock(faux::g_m);
        faux::g_sommes.push_back(ms);
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(ms / 100));
}

void GetSystemTimeAsFileTime(FILETIME* t)
{
    t->dwLowDateTime = static_cast<DWORD>(faux::kMaintenant & 0xFFFFFFFFu);
    t->dwHighDateTime = static_cast<DWORD>(faux::kMaintenant >> 32);
}

namespace faux {

// La discipline, après chaque partie : tout rendu, tout refermé, rien de fautif.
void bilan(const std::string& partie)
{
    std::vector<Session*> sessions;
    std::vector<Evenement*> evenements;
    {
        std::lock_guard<std::mutex> lock(g_m);
        for (auto& m : g_memoire) {
            check(false, partie + " : un bloc de Native Wifi jamais rendu (" + m.second + ")");
            std::free(m.first);
        }
        g_memoire.clear();
        for (auto& s : g_sessions) {
            if (s.second->ouverte) check(false, partie + " : une session de Native Wifi jamais refermée");
            sessions.push_back(s.second);
        }
        g_sessions.clear();
        for (Evenement* e : g_evenements)
            if (!e->ferme) check(false, partie + " : un événement jamais refermé");
        evenements.swap(g_evenements);
    }
    // Les notifications encore en route d'une session jamais refermée finissent avant que rien ne soit rendu.
    for (Session* s : sessions) {
        for (std::thread& t : s->fils)
            if (t.joinable()) t.join();
        delete s;
    }
    for (Evenement* e : evenements) delete e;
    std::lock_guard<std::mutex> lock(g_m);
    for (const std::string& f : g_fautes) check(false, partie + " : " + f);
    g_fautes.clear();
}

void remise()
{
    std::lock_guard<std::mutex> lock(g_m);
    g_ordre.clear();
    g_attentes.clear();
    g_sommes.clear();
    g_balayages = 0;
}

std::string attrape(const std::function<void()>& f)
{
    try {
        f();
    } catch (const Failure& e) {
        return e.what();
    }
    return "";
}

std::string resume(const Network& n)
{
    char b[64];
    std::snprintf(b, sizeof b, "%g", n.rssi);
    return n.name + "|" + n.bssid + "|" + b + "|" + std::to_string(n.frequency) + "|" + std::to_string(n.channel) + "|" + n.band + "|" + n.security;
}

void partieInterfaces()
{
    installe();
    const std::vector<std::string> v = fl::wifi::interfaces();
    check(v.size() == 2, "interfaces : deux");
    check(v.size() == 2 && v[0] == "Intel(R) Wi-Fi 6 AX201 160MHz", "interfaces : la première");
    check(v.size() == 2 && v[1] == "R\xc3\xa9seau sans fil USB \xf0\x9f\x93\xb6", "interfaces : la seconde, accentuée, et sa paire UTF-16");
    bilan("interfaces");
    installe();
    g.erreurOuverture = 1062;
    check(fl::wifi::interfaces().empty(), "interfaces : service arrêté, aucune");
    bilan("interfaces sans service");
}

void partieBalayage(bool frais)
{
    installe();
    remise();
    const std::vector<Network> v = fl::wifi::scan("", frais);
    const std::vector<std::string> attendu = {
        "Livebox-1234|3c:a6:2f:12:34:56|-48|2437|6|2,4 GHz|WPA2/WPA3", "Livebox-1234|3c:a6:2f:12:34:57|-61|5500|100|5 GHz|WPA2/WPA3",
        "Labo|00:1b:2c:3d:4e:5f|-66|5955|1|6 GHz|WPA3-Entreprise 192 bits", "|02:11:22:33:44:55|-70|5180|36|5 GHz|WPA2",
        "Café du coin|a0:b1:c2:d3:e4:f5|-80|2412|1|2,4 GHz|ouvert", "Vieux|00:0c:41:01:02:03|-90|2462|11|2,4 GHz|WEP"};
    check(v.size() == attendu.size(), "balayage : six réseaux (" + std::to_string(v.size()) + ")");
    for (std::size_t i = 0; i < std::min(v.size(), attendu.size()); ++i) check(resume(v[i]) == attendu[i], "balayage : « " + resume(v[i]) + " »");
    if (v.size() == attendu.size()) {
        check(std::fabs(v[0].age - 0.25) < 1e-9 && std::fabs(v[5].age - 10) < 1e-9, "balayage : les âges");
    }
    std::lock_guard<std::mutex> lock(g_m);
    check(g_balayages == (frais ? 1 : 0), "balayage : WlanScan " + std::string(frais ? "une fois" : "jamais"));
    if (frais) {
        check(g_attentes.size() == 1 && g_attentes[0] == 4500, "balayage : la fin attendue 4,5 s au plus");
        const std::vector<std::string> ordre = {"désinscription", "session", "événement"};
        check(g_ordre == ordre, "balayage : désinscrit, puis la session refermée, puis l'événement");
    }
    g_ordre.clear();
}

void partieChoix()
{
    installe();
    check(fl::wifi::scan("1", false).size() == 1, "choix : le numéro 1");
    check(fl::wifi::scan("usb", false).size() == 1, "choix : une partie du nom, sans casse");
    check(fl::wifi::scan("Intel(R) Wi-Fi 6 AX201 160MHz", false).size() == 6, "choix : le nom entier");
    const std::string e = attrape([] { fl::wifi::scan("2", false); });
    check(e == "il n'y a pas d'interface Wi-Fi numéro 2 : les numéros vont de 0 à 1", "choix : « " + e + " »");
    const std::string f = attrape([] { fl::wifi::scan("Realtek", false); });
    check(f.rfind("l'interface Wi-Fi « Realtek » n'existe pas ; il y a : « Intel(R)", 0) == 0, "choix : « " + f + " »");
    bilan("choix");
}

void partieNotifications()
{
    for (const char* mode : {"echec", "jamais", "tardive"}) {
        installe();
        remise();
        g.notification = mode;
        const std::vector<Network> v = fl::wifi::scan("", true);
        check(v.size() == 6, std::string("notification ") + mode + " : la liste quand même");
        std::lock_guard<std::mutex> lock(g_m);
        check(g_attentes.size() == 1 && g_attentes[0] == 4500, std::string("notification ") + mode + " : une attente de 4,5 s au plus");
        check(!g_ordre.empty() && g_ordre.back() == "événement", std::string("notification ") + mode + " : l'événement refermé en dernier");
    }
    bilan("notifications");
    installe();
    remise();
    g.inscriptionRefusee = true;
    check(fl::wifi::scan("", true).size() == 6, "sans notification : la liste");
    {
        std::lock_guard<std::mutex> lock(g_m);
        check(g_attentes.empty() && g_sommes.size() == 1 && g_sommes[0] == 4500, "sans notification : 4,5 s laissées au balayage");
    }
    bilan("sans notification");
}

void partieRefus()
{
    const std::string localisation = "Windows refuse l'accès aux réseaux Wi-Fi : activez la localisation";
    installe();
    g.erreurBalayage = 5;
    std::string e = attrape([] { fl::wifi::scan("", true); });
    check(e.rfind(localisation, 0) == 0 && e.find("Autoriser les applications de bureau") != std::string::npos, "refus balayage : « " + e + " »");
    bilan("refus balayage");
    installe();
    g.erreurListe = 5;
    e = attrape([] { fl::wifi::scan("", false); });
    check(e.rfind(localisation, 0) == 0, "refus liste : « " + e + " »");
    bilan("refus liste");
    installe();
    g.erreurConnexion = 5;
    e = attrape([] { fl::wifi::connection(""); });
    check(e.rfind(localisation, 0) == 0, "refus connexion : « " + e + " »");
    bilan("refus connexion");
    installe();
    g.erreurBalayage = 0x80342002u;
    e = attrape([] { fl::wifi::scan("", true); });
    check(e == "la radio Wi-Fi est coupée (mode avion, ou le Wi-Fi désactivé dans les réglages)", "radio : « " + e + " »");
    bilan("radio coupée");
    installe();
    g.erreurOuverture = 1062;
    e = attrape([] { fl::wifi::scan("", true); });
    check(e.rfind("le service « Configuration automatique WLAN » (WlanSvc) ne tourne pas", 0) == 0, "service : « " + e + " »");
    bilan("service arrêté");
    installe();
    g.itfs.clear();
    e = attrape([] { fl::wifi::scan("", true); });
    check(e == "aucune interface Wi-Fi : ce PC n'a pas de carte Wi-Fi, ou elle est désactivée", "aucune : « " + e + " »");
    bilan("aucune interface");
    installe();
    g.erreurListe = 0xDEADu;
    e = attrape([] { fl::wifi::scan("", false); });
    check(e == "la liste des réseaux ne se lit pas (Native Wifi, code 0x0000DEAD)", "autre code : « " + e + " »");
    bilan("autre code");
}

void partieListesAbimees()
{
    installe();
    g.listeCourte = true;
    const std::vector<Network> v = fl::wifi::scan("", false);
    check(v.size() == 5, "liste courte : les cinq entrées qui tiennent (" + std::to_string(v.size()) + ")");
    bilan("liste courte");
    installe();
    g.ieHors = true;
    const std::vector<Network> w = fl::wifi::scan("", false);
    check(w.size() == 6 && resume(w[0]) == "Livebox-1234|3c:a6:2f:12:34:56|-48|2437|6|2,4 GHz|WEP", "éléments hors du tampon : ignorés");
    bilan("éléments hors du tampon");
}

void partieConnexion()
{
    installe();
    fl::wifi::Connection c = fl::wifi::connection("");
    check(c.connected, "connexion : connectée");
    check(resume(c.network) == "Livebox-1234|3c:a6:2f:12:34:56|-51|2437|6|2,4 GHz|WPA2/WPA3", "connexion : « " + resume(c.network) + " »");
    check(std::fabs(c.rate - 866.7) < 1e-9, "connexion : le débit");
    bilan("connexion");
    installe();
    g.itfs[0].rssiConnu = false;
    c = fl::wifi::connection("");
    check(c.network.rssi == -54, "connexion : le RSSI de la qualité du signal, sans wlan_intf_opcode_rssi");
    bilan("connexion sans RSSI");
    installe();
    g.itfs[0].bss.erase(g.itfs[0].bss.begin());
    c = fl::wifi::connection("");
    check(c.connected && c.network.channel == 6 && c.network.band.empty() && c.network.security == "WPA3",
          "connexion hors de la liste : le canal et la sécurité de la connexion (« " + resume(c.network) + " »)");
    bilan("connexion hors de la liste");
    installe();
    c = fl::wifi::connection("1");
    check(!c.connected, "connexion : la seconde interface n'est connectée à rien");
    bilan("non connectée");
}

// Des listes de BSS tirées au hasard, de la taille qu'elles annoncent exactement : un compte, une taille, des offsets
// et des tailles d'éléments d'information quelconques ; rien ne doit se lire hors du tampon (ASan le verrait).
void partieHasard()
{
    std::mt19937_64 hasard(53);
    const auto tire = [&](std::uint64_t n) { return n ? hasard() % n : 0; };
    for (int i = 0; i < 20000; ++i) {
        const std::size_t total = tire(4) == 0 ? tire(16) : tire(3 * sizeof(BssEntry) + 400);
        std::vector<std::uint8_t> octets(std::max<std::size_t>(total, 8));
        for (std::uint8_t& o : octets) o = static_cast<std::uint8_t>(tire(256));
        auto* l = reinterpret_cast<BssList*>(octets.data());
        l->totalSize = static_cast<std::uint32_t>(tire(5) == 0 ? hasard() : total);
        l->count = static_cast<std::uint32_t>(tire(5) == 0 ? hasard() : tire(5));
        if (l->totalSize > total) l->totalSize = static_cast<std::uint32_t>(total);   // Windows ne ment pas sur son tampon
        for (std::size_t k = 0; 8 + (k + 1) * sizeof(BssEntry) <= total; ++k) {
            BssEntry& e = *reinterpret_cast<BssEntry*>(octets.data() + 8 + k * sizeof(BssEntry));
            e.ieOffset = static_cast<std::uint32_t>(tire(3) == 0 ? hasard() : tire(total + 10));
            e.ieSize = static_cast<std::uint32_t>(tire(3) == 0 ? hasard() : tire(400));
            e.ssid.length = static_cast<std::uint32_t>(tire(3) == 0 ? hasard() : tire(40));
        }
        // Une copie de la taille exacte : ASan voit le premier octet de trop.
        auto* exacte = static_cast<std::uint8_t*>(std::malloc(std::max<std::size_t>(total, 8)));
        std::memcpy(exacte, octets.data(), std::max<std::size_t>(total, 8));
        fl::wifi::networksOf(*reinterpret_cast<BssList*>(exacte), kMaintenant);
        std::free(exacte);
    }
    check(true, "hasard : 20 000 listes");
}

void partieSansDll()
{
    installe();
    g.sansDll = true;
    check(fl::wifi::interfaces().empty(), "sans wlanapi.dll : aucune interface");
    const std::string e = attrape([] { fl::wifi::scan("", true); });
    check(e.rfind("Native Wifi est absent de ce Windows (wlanapi.dll)", 0) == 0, "sans wlanapi.dll : « " + e + " »");
    bilan("sans wlanapi.dll");
}

}  // namespace faux

// Une partie, son exception dite comme un échec, et la discipline faite quand même.
void essaie(const std::string& nom, const std::function<void()>& f)
{
    try {
        f();
    } catch (const std::exception& e) {
        faux::check(false, nom + " : exception : " + e.what());
    }
    faux::bilan(nom);
}

int main(int argc, char** argv)
{
    const std::string partie = argc > 1 ? argv[1] : "tout";
    const bool tout = partie == "tout";
    if (partie == "sansdll") essaie("sans wlanapi.dll", faux::partieSansDll);
    if (partie == "interfaces" || tout) essaie("interfaces", faux::partieInterfaces);
    if (partie == "balayage" || tout) {
        essaie("balayage", [] { faux::partieBalayage(true); });
        essaie("liste", [] { faux::partieBalayage(false); });
    }
    if (partie == "choix" || tout) essaie("choix", faux::partieChoix);
    if (partie == "notifications" || tout) essaie("notifications", faux::partieNotifications);
    if (partie == "refus" || tout) essaie("refus", faux::partieRefus);
    if (partie == "abimees" || tout) essaie("listes abîmées", faux::partieListesAbimees);
    if (partie == "connexion" || tout) essaie("connexion", faux::partieConnexion);
    if (partie == "hasard") essaie("hasard", faux::partieHasard);
    std::printf("%d vérifications%s\n", faux::g_checks, faux::g_echec ? ", des échecs" : "");
    return faux::g_echec ? 1 : 0;
}
