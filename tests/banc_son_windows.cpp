// banc_son_windows.cpp — la branche Windows de sound_transport.cpp (la famille Son, 0.52), exécutée sous Linux contre un
// faux WASAPI : des sorties et des entrées (une au nom accentué), chacune mélangeant à son format (flottants 48 kHz
// stéréo, entiers 16 bits 44,1 kHz mono, 24 bits dans 32 à 96 kHz sur six voies en WAVE_FORMAT_EXTENSIBLE) ; une sortie
// qui consomme le son au rythme de son horloge, une entrée qui donne un sinus de 1000 Hz (0,25) à gauche et de 500 Hz
// (0,125) à droite, par paquets de 10 ms ; et ce qui tourne mal : aucun périphérique, l'accès refusé, une sortie prise
// en mode exclusif, débranchée en route, bloquée, une entrée muette, un format que Filaire ne connaît pas, COM absent.
//
// Le temps du faux est le sien : Sleep(ms) l'avance de ms, et n'attend réellement que le dixième ; une sortie joue ce
// qu'on lui donne à mesure de ce temps-là.
//
// Le faux WASAPI surveille la discipline de qui l'appelle : un objet COM jamais rendu ou rendu une fois de trop, un bloc
// de CoTaskMemAlloc jamais libéré (le format du mélange, le nom d'un périphérique), COM jamais refermé, un appel sur un
// fil où COM n'est pas ouvert (ou l'est en STA), un tampon pris deux fois ou jamais rendu, un client démarré et jamais
// arrêté, une bibliothèque chargée sans le chemin du système… autant de fautes qu'il compte, et que le banc veut à zéro.
//
//   g++ -std=c++17 -I resources -I tests/winstub tests/banc_son_windows.cpp resources/sound_codecs.cpp -pthread -o banc
//   ./banc [partie] [arguments]
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#define _WIN32 1
#include "sound_transport.cpp"
#undef _WIN32

namespace faux {

using fl::snd::AudioClient;
using fl::snd::CaptureClient;
using fl::snd::Device;
using fl::snd::DeviceCollection;
using fl::snd::Enumerator;
using fl::snd::Guid;
using fl::snd::Hr;
using fl::snd::PropertyKey;
using fl::snd::PropertyStore;
using fl::snd::PropVariant;
using fl::snd::RenderClient;
using fl::snd::Unknown;

constexpr Hr kOk = 0, kFalse = 1;
constexpr Hr kNotImpl = static_cast<Hr>(0x80004001u), kNoInterface = static_cast<Hr>(0x80004002u), kPointer = static_cast<Hr>(0x80004003u),
             kInvalidArg = static_cast<Hr>(0x80070057u), kChangedMode = static_cast<Hr>(0x80010106u), kNotFound = static_cast<Hr>(0x80070490u),
             kAccessDenied = static_cast<Hr>(0x80070005u), kClassNotReg = static_cast<Hr>(0x80040154u);
constexpr Hr kInvalidated = static_cast<Hr>(0x88890004u), kInUse = static_cast<Hr>(0x8889000Au), kNotInitialized = static_cast<Hr>(0x88890001u),
             kAlreadyInitialized = static_cast<Hr>(0x88890002u), kBufferTooLarge = static_cast<Hr>(0x88890006u), kOutOfOrder = static_cast<Hr>(0x88890007u),
             kUnsupportedFormat = static_cast<Hr>(0x88890008u), kNotStopped = static_cast<Hr>(0x88890019u);

std::mutex g_m;
std::vector<std::string> g_fautes;
std::atomic<long> g_vivants{0};
std::map<void*, std::string> g_memoire;   // CoTaskMemAlloc
std::map<std::thread::id, std::vector<std::uint32_t>> g_com;
bool g_sansOle = false;
std::atomic<std::int64_t> g_horloge{0};   // le temps du faux, en microsecondes

void faute(const std::string& f)
{
    std::lock_guard<std::mutex> lock(g_m);
    g_fautes.push_back(f);
}

bool memeGuid(const Guid& a, const Guid& b) { return std::memcmp(&a, &b, sizeof a) == 0; }

std::string narrowW(const std::wstring& w)
{
    std::string s;
    for (wchar_t c : w) {
        const std::uint32_t u = static_cast<std::uint32_t>(c);
        if (u < 0x80) {
            s += static_cast<char>(u);
        } else if (u < 0x800) {
            s += static_cast<char>(0xC0 | (u >> 6));
            s += static_cast<char>(0x80 | (u & 0x3F));
        } else {
            s += static_cast<char>(0xE0 | (u >> 12));
            s += static_cast<char>(0x80 | ((u >> 6) & 0x3F));
            s += static_cast<char>(0x80 | (u & 0x3F));
        }
    }
    return s;
}

// Un appel à WASAPI : COM ouvert en MTA sur ce fil.
void appel(const char* quoi)
{
    std::lock_guard<std::mutex> lock(g_m);
    const auto it = g_com.find(std::this_thread::get_id());
    if (it == g_com.end() || it->second.empty()) g_fautes.push_back(std::string(quoi) + " sur un fil où COM n'est pas ouvert");
    else if (it->second.front() != 0) g_fautes.push_back(std::string(quoi) + " sur un fil STA");
}

void* memoire(std::size_t n, const std::string& quoi)
{
    void* p = std::calloc(1, n);
    std::lock_guard<std::mutex> lock(g_m);
    g_memoire[p] = quoi;
    return p;
}

// --- Les objets COM : compte des références ; un objet rendu une fois de trop est une faute, jamais un plantage --------

struct Compte {
    std::atomic<long> refs{1};
    std::atomic<bool> mort{false};
    std::string nom;
    std::function<void()> detruire;
    explicit Compte(std::string n) : nom(std::move(n)) { ++g_vivants; }
    std::uint32_t ajoute()
    {
        if (mort) faute("AddRef d'un objet détruit (" + nom + ")");
        return static_cast<std::uint32_t>(++refs);
    }
    std::uint32_t rend()
    {
        if (mort) {
            faute("Release d'un objet déjà détruit (" + nom + ")");
            return 0;
        }
        const long r = --refs;
        if (r == 0) {
            mort = true;
            --g_vivants;
        }
        return static_cast<std::uint32_t>(r < 0 ? 0 : r);
    }
};

std::vector<std::unique_ptr<Compte>>* g_cimetiere = new std::vector<std::unique_ptr<Compte>>;

#define FAUX_UNKNOWN(Nom)                                                                              \
    std::uint32_t __stdcall AddRef() override { return compte_->ajoute(); }                        \
    std::uint32_t __stdcall Release() override { return compte_->rend(); }                         \
    Hr __stdcall QueryInterface(const Guid&, void** out) override                                    \
    {                                                                                                  \
        if (out) *out = nullptr;                                                                       \
        return kNoInterface;                                                                           \
    }                                                                                                  \
    Compte* compte_ = nullptr;                                                                         \
    void naitre()                                                                                      \
    {                                                                                                  \
        compte_ = new Compte(Nom);                                                                     \
        compte_->detruire = [p = this] { delete p; };                                                  \
        std::lock_guard<std::mutex> lock(g_m);                                                         \
        g_cimetiere->emplace_back(compte_);                                                            \
    }                                                                                                  \
    void vivant(const char* quoi) const                                                                \
    {                                                                                                  \
        if (compte_->mort) faute(std::string(quoi) + " sur un objet détruit (" + compte_->nom + ")"); \
    }

// --- Les périphériques du faux ----------------------------------------------------------------------------------------

struct Peripherique {
    std::wstring nom;
    bool entree = false;
    bool defaut = false;
    // Le format du mélange
    std::uint16_t tag = 3;        // 1 PCM, 3 flottant ; WAVE_FORMAT_EXTENSIBLE si extensible
    bool extensible = false;
    std::uint32_t frequence = 48000;
    std::uint16_t voies = 2;
    std::uint16_t octets = 4;     // par échantillon
    std::uint16_t bits = 32;      // utiles
    // Ce qui tourne mal
    Hr initialisation = kOk;      // Initialize rend ce code
    long debrancheApres = 0;      // ReleaseBuffer rend AUDCLNT_E_DEVICE_INVALIDATED au n-ième
    bool bloquee = false;         // une sortie qui ne joue plus rien
    bool muette = false;          // une entrée qui ne donne rien
    bool silences = false;        // une entrée qui marque un paquet sur deux « silencieux »
    // Ce qui a été joué, en flottants, au format du mélange
    std::vector<float> joue;
    long demarrages = 0, arrets = 0, remises = 0;
};

std::vector<Peripherique> g_peripheriques;
bool g_aucunParDefaut = false;

Peripherique* trouve(const std::wstring& nom)
{
    for (Peripherique& p : g_peripheriques)
        if (p.nom == nom) return &p;
    return nullptr;
}

// Un WAVEFORMATEX (ou WAVEFORMATEXTENSIBLE) écrit octet par octet, dans un bloc de CoTaskMemAlloc.
void* formatDe(const Peripherique& p)
{
    std::uint8_t* f = static_cast<std::uint8_t*>(memoire(p.extensible ? 40 : 18, "le format du mélange"));
    const auto p16 = [&](std::size_t o, std::uint32_t v) {
        f[o] = static_cast<std::uint8_t>(v);
        f[o + 1] = static_cast<std::uint8_t>(v >> 8);
    };
    const auto p32 = [&](std::size_t o, std::uint32_t v) {
        p16(o, v & 0xFFFF);
        p16(o + 2, v >> 16);
    };
    p16(0, p.extensible ? 0xFFFE : p.tag);
    p16(2, p.voies);
    p32(4, p.frequence);
    p32(8, p.frequence * p.voies * p.octets);
    p16(12, static_cast<std::uint32_t>(p.voies * p.octets));
    p16(14, static_cast<std::uint32_t>(p.octets * 8));
    p16(16, p.extensible ? 22 : 0);
    if (p.extensible) {
        p16(18, p.bits);
        p32(20, p.voies == 6 ? 0x3F : 0x3);
        p16(24, p.tag);
        static const std::uint8_t queue[14] = {0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71};
        std::memcpy(f + 26, queue, 14);
    }
    return f;
}

std::int64_t maintenant() { return g_horloge.load(); }

struct FauxRendu;
struct FauxCapture;

struct FauxClient final : AudioClient {
    FAUX_UNKNOWN("IAudioClient")
    Peripherique* p = nullptr;
    void* formatDonne = nullptr;   // le bloc rendu par GetMixFormat
    bool initialise = false, demarre = false;
    std::uint32_t tampon = 0;      // images
    std::int64_t enFile = 0;       // sortie : ce qui attend d'être joué
    std::int64_t depuis = 0;       // l'horloge au dernier calcul
    std::int64_t capturees = 0;    // entrée : les images données
    std::int64_t debutCapture = 0;
    long rendus = 0;
    bool tamponPris = false;
    std::uint32_t pris = 0;

    // Ce que la sortie a joué depuis la dernière fois, à son rythme.
    void avance()
    {
        const std::int64_t t = maintenant();
        if (demarre && !p->bloquee && !p->entree) {
            const std::int64_t joue = (t - depuis) * p->frequence / 1000000;
            enFile = (std::max<std::int64_t>)(0, enFile - joue);
        }
        depuis = t;
    }
    Hr __stdcall Initialize(int mode, std::uint32_t flags, std::int64_t duree, std::int64_t periode, const void* format, const Guid* session) override
    {
        appel("IAudioClient::Initialize");
        vivant("Initialize");
        if (initialise) return kAlreadyInitialized;
        if (mode != 0) faute("Initialize en mode exclusif");
        if (flags != 0) faute("Initialize avec des drapeaux inattendus");
        if (periode != 0) faute("Initialize : une période en mode partagé");
        if (session) faute("Initialize : une session audio inattendue");
        if (!format) return kPointer;
        // En mode partagé, le format du mélange (ou un égal) : celui que GetMixFormat a rendu.
        void* attendu = formatDe(*p);
        const bool egal = std::memcmp(attendu, format, p->extensible ? 40 : 18) == 0;
        {
            std::lock_guard<std::mutex> lock(g_m);
            g_memoire.erase(attendu);
        }
        std::free(attendu);
        if (!egal) return kUnsupportedFormat;
        if (p->initialisation != kOk) return p->initialisation;
        initialise = true;
        tampon = static_cast<std::uint32_t>((std::max<std::int64_t>)(duree, 100000) * p->frequence / 10000000);
        return kOk;
    }
    Hr __stdcall GetBufferSize(std::uint32_t* n) override
    {
        appel("IAudioClient::GetBufferSize");
        if (!initialise) return kNotInitialized;
        if (!n) return kPointer;
        *n = tampon;
        return kOk;
    }
    Hr __stdcall GetStreamLatency(std::int64_t*) override { return kNotImpl; }
    Hr __stdcall GetCurrentPadding(std::uint32_t* n) override
    {
        appel("IAudioClient::GetCurrentPadding");
        if (!initialise) return kNotInitialized;
        if (!n) return kPointer;
        avance();
        *n = static_cast<std::uint32_t>(enFile);
        return kOk;
    }
    Hr __stdcall IsFormatSupported(int, const void*, void**) override { return kNotImpl; }
    Hr __stdcall GetMixFormat(void** out) override
    {
        appel("IAudioClient::GetMixFormat");
        if (!out) return kPointer;
        *out = formatDe(*p);
        return kOk;
    }
    Hr __stdcall GetDevicePeriod(std::int64_t*, std::int64_t*) override { return kNotImpl; }
    Hr __stdcall Start() override
    {
        appel("IAudioClient::Start");
        if (!initialise) return kNotInitialized;
        if (demarre) return static_cast<Hr>(0x88890003u);   // AUDCLNT_E_NOT_STOPPED
        avance();
        demarre = true;
        debutCapture = maintenant();
        ++p->demarrages;
        return kOk;
    }
    Hr __stdcall Stop() override
    {
        appel("IAudioClient::Stop");
        if (!initialise) return kNotInitialized;
        if (!demarre) return kFalse;
        avance();
        demarre = false;
        ++p->arrets;
        return kOk;
    }
    Hr __stdcall Reset() override
    {
        appel("IAudioClient::Reset");
        if (demarre) return kNotStopped;
        enFile = 0;
        ++p->remises;
        return kOk;
    }
    Hr __stdcall SetEventHandle(void*) override { return kNotImpl; }
    Hr __stdcall GetService(const Guid& iid, void** out) override;
};

struct FauxRendu final : RenderClient {
    FAUX_UNKNOWN("IAudioRenderClient")
    FauxClient* client = nullptr;
    std::vector<std::uint8_t> zone;
    Hr __stdcall GetBuffer(std::uint32_t n, std::uint8_t** data) override
    {
        appel("IAudioRenderClient::GetBuffer");
        vivant("GetBuffer");
        if (!data) return kPointer;
        if (client->tamponPris) {
            faute("GetBuffer d'une sortie dont le tampon n'est pas rendu");
            return kOutOfOrder;
        }
        client->avance();
        if (n > client->tampon - static_cast<std::uint32_t>(client->enFile)) return kBufferTooLarge;
        zone.assign(static_cast<std::size_t>(n) * client->p->voies * client->p->octets, 0xCD);
        *data = zone.data();
        client->tamponPris = true;
        client->pris = n;
        return kOk;
    }
    Hr __stdcall ReleaseBuffer(std::uint32_t n, std::uint32_t flags) override
    {
        appel("IAudioRenderClient::ReleaseBuffer");
        if (!client->tamponPris) {
            faute("ReleaseBuffer d'un tampon jamais pris");
            return kOutOfOrder;
        }
        client->tamponPris = false;
        if (n > client->pris) return kInvalidArg;
        if (flags != 0) faute("ReleaseBuffer avec des drapeaux inattendus");
        Peripherique& p = *client->p;
        if (p.debrancheApres > 0 && ++client->rendus >= p.debrancheApres) return kInvalidated;
        // Ce qui est joué, relu au format du mélange.
        for (std::size_t i = 0; i < static_cast<std::size_t>(n) * p.voies; ++i) {
            const std::uint8_t* b = &zone[i * p.octets];
            float x;
            if (p.tag == 3) {
                std::memcpy(&x, b, 4);
            } else {
                std::uint32_t u = 0;
                for (std::uint16_t k = 0; k < p.octets; ++k) u |= static_cast<std::uint32_t>(b[k]) << (8 * (k + 4 - p.octets));
                x = static_cast<float>(static_cast<double>(static_cast<std::int32_t>(u)) / 2147483648.0);
            }
            p.joue.push_back(x);
        }
        client->enFile += n;
        return kOk;
    }
};

struct FauxCapture final : CaptureClient {
    FAUX_UNKNOWN("IAudioCaptureClient")
    FauxClient* client = nullptr;
    std::vector<std::uint8_t> zone;
    std::uint32_t paquet() const { return client->p->frequence / 100; }
    std::int64_t disponibles() const
    {
        if (!client->demarre || client->p->muette) return 0;
        const std::int64_t produites = (maintenant() - client->debutCapture) * client->p->frequence / 1000000;
        return produites - client->capturees;
    }
    Hr __stdcall GetBuffer(std::uint8_t** data, std::uint32_t* frames, std::uint32_t* flags, std::uint64_t*, std::uint64_t*) override
    {
        appel("IAudioCaptureClient::GetBuffer");
        vivant("GetBuffer");
        if (!data || !frames || !flags) return kPointer;
        if (client->tamponPris) {
            faute("GetBuffer d'une entrée dont le paquet n'est pas rendu");
            return kOutOfOrder;
        }
        if (disponibles() < paquet()) {
            *frames = 0;
            *data = nullptr;
            return static_cast<Hr>(0x08890001);   // AUDCLNT_S_BUFFER_EMPTY
        }
        const Peripherique& p = *client->p;
        const std::uint32_t n = paquet();
        zone.assign(static_cast<std::size_t>(n) * p.voies * p.octets, 0);
        const double pi = 3.14159265358979323846;
        for (std::uint32_t k = 0; k < n; ++k) {
            const double t = static_cast<double>(client->capturees + k) / p.frequence;
            for (std::uint16_t c = 0; c < p.voies; ++c) {
                const double v = c == 0 ? 0.25 * std::sin(2 * pi * 1000 * t) : c == 1 ? 0.125 * std::sin(2 * pi * 500 * t) : 0.0;
                std::uint8_t* b = &zone[(static_cast<std::size_t>(k) * p.voies + c) * p.octets];
                if (p.tag == 3) {
                    const float x = static_cast<float>(v);
                    std::memcpy(b, &x, 4);
                } else {
                    const std::int64_t s = std::llround(v * 2147483647.0);
                    const std::uint32_t u = static_cast<std::uint32_t>(s);
                    for (std::uint16_t i = 0; i < p.octets; ++i) b[i] = static_cast<std::uint8_t>(u >> (8 * (i + 4 - p.octets)));
                }
            }
        }
        *data = zone.data();
        *frames = n;
        const bool silencieux = p.silences && ((client->capturees / n) % 2 == 1);
        *flags = silencieux ? 0x2u : 0u;
        client->tamponPris = true;
        client->pris = n;
        return kOk;
    }
    Hr __stdcall ReleaseBuffer(std::uint32_t n) override
    {
        appel("IAudioCaptureClient::ReleaseBuffer");
        if (!client->tamponPris) {
            faute("ReleaseBuffer d'un paquet jamais pris");
            return kOutOfOrder;
        }
        client->tamponPris = false;
        if (n != client->pris && n != 0) return kInvalidArg;
        client->capturees += n;
        return kOk;
    }
    Hr __stdcall GetNextPacketSize(std::uint32_t* n) override
    {
        appel("IAudioCaptureClient::GetNextPacketSize");
        vivant("GetNextPacketSize");
        if (!n) return kPointer;
        *n = disponibles() >= paquet() ? paquet() : 0;
        return kOk;
    }
};

Hr __stdcall FauxClient::GetService(const Guid& iid, void** out)
{
    appel("IAudioClient::GetService");
    if (!out) return kPointer;
    *out = nullptr;
    if (!initialise) return kNotInitialized;
    if (memeGuid(iid, fl::snd::kIidRenderClient) && !p->entree) {
        FauxRendu* r = new FauxRendu;
        r->naitre();
        r->client = this;
        *out = static_cast<RenderClient*>(r);
        return kOk;
    }
    if (memeGuid(iid, fl::snd::kIidCaptureClient) && p->entree) {
        FauxCapture* r = new FauxCapture;
        r->naitre();
        r->client = this;
        *out = static_cast<CaptureClient*>(r);
        return kOk;
    }
    return kNoInterface;
}

struct FauxProprietes final : PropertyStore {
    FAUX_UNKNOWN("IPropertyStore")
    Peripherique* p = nullptr;
    Hr __stdcall GetCount(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall GetAt(std::uint32_t, PropertyKey*) override { return kNotImpl; }
    Hr __stdcall GetValue(const PropertyKey& k, PropVariant* v) override
    {
        appel("IPropertyStore::GetValue");
        if (!v) return kPointer;
        v->vt = 0;
        if (!memeGuid(k.fmtid, fl::snd::kFriendlyName.fmtid) || k.pid != fl::snd::kFriendlyName.pid) return kOk;   // VT_EMPTY
        wchar_t* s = static_cast<wchar_t*>(memoire((p->nom.size() + 1) * sizeof(wchar_t), "le nom d'un périphérique"));
        std::wmemcpy(s, p->nom.c_str(), p->nom.size() + 1);
        v->vt = fl::snd::kVtString;
        v->v.str = s;
        return kOk;
    }
    Hr __stdcall SetValue(const PropertyKey&, const PropVariant&) override { return kNotImpl; }
    Hr __stdcall Commit() override { return kNotImpl; }
};

struct FauxPeripherique final : Device {
    FAUX_UNKNOWN("IMMDevice")
    Peripherique* p = nullptr;
    Hr __stdcall Activate(const Guid& iid, std::uint32_t contexte, PropVariant* params, void** out) override
    {
        appel("IMMDevice::Activate");
        if (!out) return kPointer;
        *out = nullptr;
        if (params) faute("Activate avec des paramètres");
        if (contexte != 0x17) faute("Activate sans CLSCTX_ALL");
        if (!memeGuid(iid, fl::snd::kIidAudioClient)) return kNoInterface;
        FauxClient* c = new FauxClient;
        c->naitre();
        c->p = p;
        c->depuis = maintenant();
        // Un client rendu démarré : une faute (il faut l'arrêter d'abord).
        c->compte_->detruire = [c] {
            if (c->demarre) faute("un client audio rendu sans avoir été arrêté (" + narrowW(c->p->nom) + ")");
            if (c->tamponPris) faute("un tampon jamais rendu (" + narrowW(c->p->nom) + ")");
            delete c;
        };
        *out = static_cast<AudioClient*>(c);
        return kOk;
    }
    Hr __stdcall OpenPropertyStore(std::uint32_t acces, PropertyStore** out) override
    {
        appel("IMMDevice::OpenPropertyStore");
        if (!out) return kPointer;
        if (acces != 0) faute("OpenPropertyStore autrement qu'en lecture");
        FauxProprietes* s = new FauxProprietes;
        s->naitre();
        s->p = p;
        *out = s;
        return kOk;
    }
    Hr __stdcall GetId(wchar_t**) override { return kNotImpl; }
    Hr __stdcall GetState(std::uint32_t*) override { return kNotImpl; }
};

FauxPeripherique* fabrique(Peripherique* p)
{
    FauxPeripherique* d = new FauxPeripherique;
    d->naitre();
    d->p = p;
    return d;
}

struct FauxCollection final : DeviceCollection {
    FAUX_UNKNOWN("IMMDeviceCollection")
    std::vector<Peripherique*> liste;
    Hr __stdcall GetCount(std::uint32_t* n) override
    {
        appel("IMMDeviceCollection::GetCount");
        if (!n) return kPointer;
        *n = static_cast<std::uint32_t>(liste.size());
        return kOk;
    }
    Hr __stdcall Item(std::uint32_t i, Device** out) override
    {
        appel("IMMDeviceCollection::Item");
        if (!out) return kPointer;
        if (i >= liste.size()) return kInvalidArg;
        *out = fabrique(liste[i]);
        return kOk;
    }
};

struct FauxEnumerateur final : Enumerator {
    FAUX_UNKNOWN("IMMDeviceEnumerator")
    Hr __stdcall EnumAudioEndpoints(int flux, std::uint32_t masque, DeviceCollection** out) override
    {
        appel("IMMDeviceEnumerator::EnumAudioEndpoints");
        if (!out) return kPointer;
        if (masque != 1) faute("EnumAudioEndpoints : d'autres états qu'actif");
        FauxCollection* c = new FauxCollection;
        c->naitre();
        for (Peripherique& p : g_peripheriques)
            if (p.entree == (flux == 1)) c->liste.push_back(&p);
        *out = c;
        return kOk;
    }
    Hr __stdcall GetDefaultAudioEndpoint(int flux, int role, Device** out) override
    {
        appel("IMMDeviceEnumerator::GetDefaultAudioEndpoint");
        if (!out) return kPointer;
        *out = nullptr;
        if (role != 0) faute("GetDefaultAudioEndpoint : un autre rôle que eConsole");
        if (g_aucunParDefaut) return kNotFound;
        for (Peripherique& p : g_peripheriques)
            if (p.entree == (flux == 1) && p.defaut) {
                *out = fabrique(&p);
                return kOk;
            }
        return kNotFound;
    }
    Hr __stdcall GetDevice(const wchar_t*, Device**) override { return kNotImpl; }
    Hr __stdcall RegisterEndpointNotificationCallback(void*) override { return kNotImpl; }
    Hr __stdcall UnregisterEndpointNotificationCallback(void*) override { return kNotImpl; }
};

// --- ole32 ------------------------------------------------------------------------------------------------------------------

Hr __stdcall fauxCoInit(void* reserve, std::uint32_t mode)
{
    if (reserve) faute("CoInitializeEx avec un pointeur réservé");
    std::lock_guard<std::mutex> lock(g_m);
    std::vector<std::uint32_t>& pile = g_com[std::this_thread::get_id()];
    if (!pile.empty() && pile.front() != mode) return kChangedMode;
    pile.push_back(mode);
    return pile.size() == 1 ? kOk : kFalse;
}

void __stdcall fauxCoUninit()
{
    std::lock_guard<std::mutex> lock(g_m);
    std::vector<std::uint32_t>& pile = g_com[std::this_thread::get_id()];
    if (pile.empty()) g_fautes.push_back("CoUninitialize sans CoInitializeEx");
    else pile.pop_back();
}

Hr __stdcall fauxCreate(const Guid& classe, Unknown* dehors, std::uint32_t contexte, const Guid& iid, void** out)
{
    appel("CoCreateInstance");
    if (!out) return kPointer;
    *out = nullptr;
    if (dehors) faute("CoCreateInstance agrégé");
    if (contexte != 0x17) faute("CoCreateInstance sans CLSCTX_ALL");
    if (!memeGuid(classe, fl::snd::kEnumeratorClass)) return kClassNotReg;
    if (!memeGuid(iid, fl::snd::kIidEnumerator)) return kNoInterface;
    FauxEnumerateur* e = new FauxEnumerateur;
    e->naitre();
    *out = static_cast<Enumerator*>(e);
    return kOk;
}

void __stdcall fauxCoFree(void* p)
{
    if (!p) return;
    {
        std::lock_guard<std::mutex> lock(g_m);
        if (!g_memoire.erase(p)) {
            g_fautes.push_back("CoTaskMemFree d'un bloc inconnu");
            return;
        }
    }
    std::free(p);
}

Hr __stdcall fauxClear(PropVariant* v)
{
    if (v->vt == fl::snd::kVtString) fauxCoFree(v->v.str);
    v->vt = 0;
    v->v.hVal = 0;
    return kOk;
}

const HMODULE kOle = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8400));

template <class F>
FARPROC fonction(F f)
{
    return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(f));
}

}  // namespace faux

using namespace faux;

// --- Les doublures de Windows -----------------------------------------------------------------------------------------------

int WideCharToMultiByte(UINT cp, DWORD, LPCWSTR w, int n, LPSTR out, int size, LPCCH, LPBOOL)
{
    if (cp != CP_UTF8) faute("WideCharToMultiByte sans CP_UTF8");
    const std::string s = narrowW(std::wstring(w, static_cast<std::size_t>(n)));
    if (out && size >= static_cast<int>(s.size())) std::memcpy(out, s.data(), s.size());
    return static_cast<int>(s.size());
}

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
    if (p.rfind(L"C:\\Windows\\system32\\", 0) != 0) faute("bibliothèque chargée sans le chemin du système : " + narrowW(p));
    if (p == L"C:\\Windows\\system32\\ole32.dll") return g_sansOle ? nullptr : kOle;
    faute("bibliothèque inattendue : " + narrowW(p));
    return nullptr;
}

FARPROC GetProcAddress(HMODULE module, LPCSTR name)
{
    const std::string n(name);
    if (module == kOle && n == "CoInitializeEx") return fonction(&fauxCoInit);
    if (module == kOle && n == "CoUninitialize") return fonction(&fauxCoUninit);
    if (module == kOle && n == "CoCreateInstance") return fonction(&fauxCreate);
    if (module == kOle && n == "CoTaskMemFree") return fonction(&fauxCoFree);
    if (module == kOle && n == "PropVariantClear") return fonction(&fauxClear);
    faute("GetProcAddress inattendu : " + n);
    return nullptr;
}

// Le temps du faux : avancé de ms, et un dixième réellement attendu.
void Sleep(DWORD ms)
{
    g_horloge += static_cast<std::int64_t>(ms) * 1000;
    std::this_thread::sleep_for(std::chrono::microseconds((std::max)(static_cast<long long>(ms) * 100, 200LL)));
}

// ====================================================================================================
// Les parties
// ====================================================================================================

namespace {

using fl::snd::Clip;
using fl::snd::Failure;

int g_checks = 0;
bool g_echec = false;

void check(bool cond, const std::string& what)
{
    ++g_checks;
    if (!cond) {
        std::printf("ÉCHEC : %s\n", what.c_str());
        g_echec = true;
    }
}

// Les périphériques de toutes les parties : deux sorties, deux entrées.
void installe()
{
    g_peripheriques.clear();
    g_aucunParDefaut = false;
    Peripherique hp;
    hp.nom = L"Haut-parleurs (Réaltek Audio)";
    hp.defaut = true;
    g_peripheriques.push_back(hp);
    Peripherique casque;
    casque.nom = L"Casque (USB)";
    casque.tag = 1;
    casque.frequence = 44100;
    casque.voies = 1;
    casque.octets = 2;
    casque.bits = 16;
    g_peripheriques.push_back(casque);
    Peripherique hdmi;
    hdmi.nom = L"Téléviseur (HDMI 5.1)";
    hdmi.tag = 1;
    hdmi.extensible = true;
    hdmi.frequence = 96000;
    hdmi.voies = 6;
    hdmi.octets = 4;
    hdmi.bits = 24;
    g_peripheriques.push_back(hdmi);
    Peripherique micro;
    micro.nom = L"Microphone (Réaltek Audio)";
    micro.entree = true;
    micro.defaut = true;
    g_peripheriques.push_back(micro);
    Peripherique usb;
    usb.nom = L"Micro USB";
    usb.entree = true;
    usb.tag = 1;
    usb.frequence = 16000;
    usb.voies = 1;
    usb.octets = 2;
    usb.bits = 16;
    g_peripheriques.push_back(usb);
}

// La discipline, après chaque partie : tout rendu, tout refermé, rien de fautif.
void bilan(const std::string& partie)
{
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    std::vector<std::unique_ptr<Compte>> objets;
    {
        std::lock_guard<std::mutex> lock(g_m);
        check(g_vivants == 0, partie + " : tous les objets COM rendus (" + std::to_string(g_vivants.load()) + " encore vivants)");
        for (auto& m : g_memoire) check(false, partie + " : un bloc de CoTaskMemAlloc jamais libéré (" + m.second + ")");
        g_memoire.clear();
        for (auto& f : g_com)
            if (!f.second.empty()) check(false, partie + " : COM jamais refermé sur un fil");
        g_com.clear();
        for (const std::string& f : g_fautes) check(false, partie + " : " + f);
        g_fautes.clear();
        objets.swap(*g_cimetiere);
    }
    for (auto& o : objets)
        if (o->detruire) {
            if (!o->mort) o->mort = true;
            o->detruire();
        }
}

double amplitude(const std::vector<float>& x, std::size_t voies, std::size_t voie, double frequence, double fe, std::size_t debut, std::size_t fin)
{
    // Le produit avec un sinus et un cosinus de la fréquence : l'amplitude de cette composante.
    double s = 0, c = 0;
    const double pi = 3.14159265358979323846;
    std::size_t n = 0;
    for (std::size_t k = debut; k < fin && k * voies + voie < x.size(); ++k, ++n) {
        const double v = x[k * voies + voie];
        s += v * std::sin(2 * pi * frequence * static_cast<double>(k) / fe);
        c += v * std::cos(2 * pi * frequence * static_cast<double>(k) / fe);
    }
    return n ? 2 * std::sqrt(s * s + c * c) / static_cast<double>(n) : 0;
}

Clip sinus(double f, double a, double secondes, int fe, int voies)
{
    return fl::snd::generate(fl::snd::Wave::Sine, f, a, secondes, fe, voies);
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

void partieListe()
{
    installe();
    const fl::snd::Devices d = fl::snd::listDevices();
    check(d.outputs.size() == 3 && d.inputs.size() == 2, "liste : trois sorties et deux entrées");
    if (d.outputs.size() == 3) {
        check(d.outputs[0] == "Haut-parleurs (Réaltek Audio)", "liste : le nom accentué, en UTF-8 (" + d.outputs[0] + ")");
        check(d.outputs[2] == "Téléviseur (HDMI 5.1)", "liste : la troisième sortie");
    }
    if (d.inputs.size() == 2) check(d.inputs[1] == "Micro USB", "liste : la seconde entrée");
    bilan("liste");
}

// Joue un sinus de 1000 Hz sur une sortie, et regarde ce qu'elle a reçu : à son format, de la bonne fréquence et de la
// bonne amplitude sur chaque voie.
void partieJouer(const std::string& qui, int index)
{
    installe();
    const Clip c = sinus(1000, 0.5, 0.5, 44100, 1);
    fl::snd::play(c, qui, true);
    const Peripherique& p = g_peripheriques[static_cast<std::size_t>(index)];
    const std::size_t images = p.joue.size() / p.voies;
    check(std::llabs(static_cast<long long>(images) - static_cast<long long>(p.frequence / 2)) <= 1,
          "jouer " + qui + " : " + std::to_string(images) + " images au format du mélange (" + std::to_string(p.frequence / 2) + " attendues)");
    for (std::size_t v = 0; v < p.voies; ++v) {
        const double a = amplitude(p.joue, p.voies, v, 1000, p.frequence, images / 10, images * 9 / 10);
        check(std::fabs(a - 0.5) < 0.005, "jouer " + qui + " : voie " + std::to_string(v) + ", amplitude " + std::to_string(a));
    }
    check(p.demarrages == 1 && p.arrets == 1, "jouer " + qui + " : démarrée une fois, arrêtée une fois");
    bilan("jouer " + qui);
}

// Enregistre une demi-seconde d'une entrée, à la fréquence et aux voies demandées.
void partieEnregistrer(const std::string& qui, int fe, int voies)
{
    installe();
    const Clip c = fl::snd::record(qui, 0.5, fe, voies);
    check(c.rate == fe && c.channels == voies, "enregistrer : la fréquence et les voies demandées");
    check(c.frames() == fe / 2, "enregistrer : " + std::to_string(c.frames()) + " images");
    const std::size_t n = static_cast<std::size_t>(c.frames());
    // L'entrée donne 0,25 à 1000 Hz à gauche, 0,125 à 500 Hz à droite ; une seule voie : leur moyenne (une entrée mono
    // n'a que la gauche).
    const bool micro = qui.empty() || qui == "0" || qui == "Réaltek";
    if (voies == 1) {
        const double a1 = amplitude(c.samples, 1, 0, 1000, fe, n / 10, n * 9 / 10);
        const double a5 = amplitude(c.samples, 1, 0, 500, fe, n / 10, n * 9 / 10);
        check(std::fabs(a1 - (micro ? 0.125 : 0.25)) < 0.003, "enregistrer : 1000 Hz, amplitude " + std::to_string(a1));
        check(std::fabs(a5 - (micro ? 0.0625 : 0.0)) < 0.003, "enregistrer : 500 Hz, amplitude " + std::to_string(a5));
    } else {
        // En stéréo : chaque voie la sienne ; d'une entrée mono, la même à droite.
        const double g = amplitude(c.samples, 2, 0, 1000, fe, n / 10, n * 9 / 10);
        const double d = amplitude(c.samples, 2, 1, micro ? 500 : 1000, fe, n / 10, n * 9 / 10);
        check(std::fabs(g - 0.25) < 0.003 && std::fabs(d - (micro ? 0.125 : 0.25)) < 0.003,
              "enregistrer en stéréo : " + std::to_string(g) + " à gauche, " + std::to_string(d) + " à droite");
    }
    bilan("enregistrer");
}

// Un son de trente secondes joué sans attendre : il joue encore, puis s'arrête sur demande, vite ; la sortie est
// arrêtée et vidée (Reset).
void partieFond()
{
    installe();
    const Clip c = sinus(440, 0.3, 30, 48000, 2);
    const auto debut = std::chrono::steady_clock::now();
    fl::snd::play(c, "", false);
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
    check(fl::snd::playing(), "fond : il joue encore");
    fl::snd::stopPlayback();
    const double duree = std::chrono::duration<double>(std::chrono::steady_clock::now() - debut).count();
    check(duree < 1.5, "fond : arrêté vite (" + std::to_string(duree) + " s)");
    check(!fl::snd::playing(), "fond : il ne joue plus");
    const Peripherique& p = g_peripheriques[0];
    check(p.joue.size() / 2 < 48000 * 30, "fond : pas joué jusqu'au bout");
    check(p.remises == 1 && p.arrets == 1, "fond : arrêtée et vidée");
    // Un second son sans attendre remplace le premier ; la fin du programme les arrête.
    fl::snd::play(c, "", false);
    fl::snd::play(sinus(880, 0.3, 30, 48000, 2), "", false);
    for (int i = 0; i < 100 && g_peripheriques[0].demarrages < 3; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    check(g_peripheriques[0].demarrages == 3 && g_peripheriques[0].arrets == 2, "fond : le deuxième arrêté, le troisième démarré");
    fl::snd::stopPlayback();
    bilan("fond");
}

void partieRefus(const std::string& cas)
{
    installe();
    const Clip c = sinus(1000, 0.5, 0.2, 44100, 1);
    std::string e, attendu;
    if (cas == "aucun") {
        g_aucunParDefaut = true;
        e = attrape([&] { fl::snd::play(c, "", true); });
        attendu = "aucune sortie audio n'est branchée";
    } else if (cas == "aucunmicro") {
        g_aucunParDefaut = true;
        e = attrape([&] { fl::snd::record("", 0.1, 44100, 1); });
        attendu = "aucun micro n'est branché";
    } else if (cas == "acces") {
        g_peripheriques[3].initialisation = kAccessDenied;
        e = attrape([&] { fl::snd::record("", 0.1, 44100, 1); });
        attendu = "l'entrée « Microphone (Réaltek Audio) » ne s'ouvre pas : Windows en refuse l'accès (Paramètres > Confidentialité > Microphone : "
                  "autoriser les applications de bureau)";
    } else if (cas == "exclusif") {
        g_peripheriques[0].initialisation = kInUse;
        e = attrape([&] { fl::snd::play(c, "", true); });
        attendu = "la sortie « Haut-parleurs (Réaltek Audio) » ne s'ouvre pas : pris en mode exclusif par un autre programme";
    } else if (cas == "debranche") {
        g_peripheriques[0].debrancheApres = 3;
        e = attrape([&] { fl::snd::play(sinus(1000, 0.5, 2, 44100, 1), "", true); });
        attendu = "la sortie « Haut-parleurs (Réaltek Audio) » ne répond plus : débranché ?";
    } else if (cas == "bloquee") {
        g_peripheriques[0].bloquee = true;
        e = attrape([&] { fl::snd::play(c, "", true); });
        attendu = "la sortie « Haut-parleurs (Réaltek Audio) » ne joue plus : bloquée ?";
    } else if (cas == "muette") {
        g_peripheriques[3].muette = true;
        e = attrape([&] { fl::snd::record("", 0.1, 44100, 1); });
        attendu = "l'entrée « Microphone (Réaltek Audio) » ne donne plus rien depuis deux secondes";
    } else if (cas == "format") {
        g_peripheriques[0].tag = 1;
        g_peripheriques[0].octets = 1;
        g_peripheriques[0].bits = 8;
        e = attrape([&] { fl::snd::play(c, "", true); });
        attendu = "Windows mélange les sons à un format que Filaire ne connaît pas (format 1, 8 bits)";
    } else if (cas == "nom") {
        e = attrape([&] { fl::snd::play(c, "enceinte", true); });
        attendu = "aucune sortie ne s'appelle « enceinte » : « Haut-parleurs (Réaltek Audio) », « Casque (USB) », « Téléviseur (HDMI 5.1) »";
    } else if (cas == "numero") {
        e = attrape([&] { fl::snd::record("7", 0.1, 44100, 1); });
        attendu = "il n'y a pas d'entrée numéro 7 : les numéros vont de 0 à 1";
    } else if (cas == "frequence") {
        e = attrape([&] { fl::snd::record("", 0.1, 44100.5, 1); });
        attendu = "la fréquence d'échantillonnage d'un son est un nombre entier de hertz, de 1 à 1 000 000 (reçu 44100.5)";
    }
    check(e == attendu, "refus " + cas + " : « " + e + " »");
    bilan("refus " + cas);
}

// Un son joué sans attendre sur une sortie qu'on débranche en route : l'erreur est dite au son suivant.
void partieFondDebranche()
{
    installe();
    g_peripheriques[0].debrancheApres = 4;
    fl::snd::play(sinus(1000, 0.5, 5, 48000, 2), "", false);
    for (int i = 0; i < 200 && fl::snd::playing(); ++i) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    check(!fl::snd::playing(), "fond débranché : le son s'est arrêté");
    const std::string e = attrape([&] { fl::snd::stopPlayback(); });
    check(e == "le son joué sans attendre s'est interrompu : la sortie « Haut-parleurs (Réaltek Audio) » ne répond plus : débranché ?",
          "fond débranché : « " + e + " »");
    check(attrape([&] { fl::snd::stopPlayback(); }).empty(), "fond débranché : dite une seule fois");
    bilan("fond débranché");
}

// Une entrée qui marque un paquet sur deux « silencieux » : des zéros à leur place.
void partieSilences()
{
    installe();
    g_peripheriques[3].silences = true;
    const Clip c = fl::snd::record("", 0.2, 48000, 2);
    std::size_t zeros = 0;
    for (float x : c.samples) zeros += x == 0.0f;
    check(zeros > c.samples.size() / 3 && zeros < c.samples.size() * 2 / 3, "silences : la moitié des paquets à zéro (" + std::to_string(zeros) + ")");
    bilan("silences");
}

void partieSansOle()
{
    g_sansOle = true;
    installe();
    const std::string e = attrape([&] { fl::snd::listDevices(); });
    check(e == "COM est absent de ce Windows (ole32.dll) : le son en a besoin", "sans ole32 : « " + e + " »");
    bilan("sans ole32");
}

}  // namespace

// Une partie, son exception dite comme un échec, et la discipline faite quand même.
void essaie(const std::string& nom, const std::function<void()>& f)
{
    try {
        f();
    } catch (const std::exception& e) {
        check(false, nom + " : exception : " + e.what());
        bilan(nom);
    }
}

int main(int argc, char** argv)
{
    const std::string partie = argc > 1 ? argv[1] : "tout";
    const bool tout = partie == "tout";
    if (partie == "sansole") essaie("sans ole32", partieSansOle);
    if (partie == "liste" || tout) essaie("liste", partieListe);
    if (partie == "jouer" || tout) {
        essaie("jouer", [] { partieJouer("", 0); });
        essaie("jouer Casque", [] { partieJouer("Casque", 1); });
        essaie("jouer 2", [] { partieJouer("2", 2); });
        essaie("jouer Téléviseur", [] { partieJouer("Téléviseur (HDMI 5.1)", 2); });
    }
    if (partie == "enregistrer" || tout) {
        essaie("enregistrer", [] { partieEnregistrer("", 44100, 1); });
        essaie("enregistrer stéréo", [] { partieEnregistrer("", 22050, 2); });
        essaie("enregistrer USB", [] { partieEnregistrer("USB", 16000, 1); });
        essaie("enregistrer 1", [] { partieEnregistrer("1", 48000, 2); });
    }
    if (partie == "fond" || tout) essaie("fond", partieFond);
    if (partie == "fonddebranche" || tout) essaie("fond débranché", partieFondDebranche);
    if (partie == "silences" || tout) essaie("silences", partieSilences);
    if (partie == "refus") essaie("refus", [&] { partieRefus(argc > 2 ? argv[2] : ""); });
    if (tout)
        for (const char* cas : {"aucun", "aucunmicro", "acces", "exclusif", "debranche", "bloquee", "muette", "format", "nom", "numero", "frequence"})
            essaie(std::string("refus ") + cas, [cas] { partieRefus(cas); });
    std::printf("%d vérifications%s\n", g_checks, g_echec ? ", des échecs" : "");
    return g_echec ? 1 : 0;
}
