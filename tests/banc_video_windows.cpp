// banc_video_windows.cpp — la branche Windows de video_transport.cpp (la famille Vidéo, 0.51), exécutée sous Linux contre
// un faux Media Foundation : des caméras (une au nom accentué, une sans nom), leurs formats natifs, dont un que Windows
// ne sait pas convertir ; des images dans un tampon 2D ou contigu, de haut en bas ou de bas en haut, aux lignes
// complétées ; une caméra qui se tait, une débranchée, une préemptée, une qui change de taille en route ; des vidéos
// (MP4, AVI d'un autre codec) que Windows lit, avec leurs sauts d'une image clé à l'autre.
//
// Les doublures reproduisent le comportement documenté de Media Foundation : SetCurrentMediaType en RGB32 n'est
// accepté que si le lecteur convertit (MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING) ; ReadSample, synchrone, attend
// l'image suivante, et rend MF_E_SHUTDOWN une fois la source éteinte ; SetCurrentPosition place à l'image clé
// d'avant ; un STREAMTICK n'a pas d'échantillon ; CoInitializeEx rend S_FALSE sur un fil déjà ouvert de même sorte, et
// RPC_E_CHANGED_MODE s'il l'est autrement.
//
// Le faux Media Foundation surveille aussi la discipline de qui l'appelle : un objet COM jamais rendu ou rendu une fois
// de trop, une chaîne ou un tableau de CoTaskMemAlloc jamais libéré, COM ou Media Foundation ouverts et jamais refermés,
// un appel sur un fil où COM n'est pas ouvert, un lecteur appelé d'un autre fil que le sien, un tampon verrouillé et
// jamais déverrouillé, une source jamais éteinte, une bibliothèque chargée sans le chemin du système… autant de fautes
// qu'il compte, et que le banc veut à zéro.
//
//   g++ -std=c++17 -I resources -I tests/winstub tests/banc_video_windows.cpp resources/video_avi.cpp
//       resources/image_codecs.cpp -pthread -o banc && ./banc [partie] [arguments]
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <functional>
#include <fstream>
#include <map>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <vector>

#define _WIN32 1
#include "video_transport.cpp"
#undef _WIN32

// ====================================================================================================
// Le faux Media Foundation
// ====================================================================================================

namespace faux {

using fl::vid::Activate;
using fl::vid::Attributes;
using fl::vid::Buffer2D;
using fl::vid::Guid;
using fl::vid::Hr;
using fl::vid::MediaBuffer;
using fl::vid::MediaSource;
using fl::vid::PropVariant;
using fl::vid::Sample;
using fl::vid::SourceReader;
using fl::vid::Unknown;
using Clock = std::chrono::steady_clock;

constexpr Hr kOk = 0, kFalse = 1;
constexpr Hr kNotImpl = static_cast<Hr>(0x80004001u), kNoInterface = static_cast<Hr>(0x80004002u), kPointer = static_cast<Hr>(0x80004003u),
             kFail = static_cast<Hr>(0x80004005u), kInvalidArg = static_cast<Hr>(0x80070057u), kChangedMode = static_cast<Hr>(0x80010106u);
constexpr Hr kAttributeNotFound = static_cast<Hr>(0xC00D36E6u), kInvalidMediaType = static_cast<Hr>(0xC00D36B4u),
             kShutdown = static_cast<Hr>(0xC00D3E85u), kInvalidStream = static_cast<Hr>(0xC00D36B3u), kInvalidRequest = static_cast<Hr>(0xC00D36B2u);

std::mutex g_m;
std::vector<std::string> g_fautes;
std::atomic<long> g_vivants{0};
std::map<void*, std::string> g_memoire;   // CoTaskMemAlloc
long g_demarre = 0;                       // MFStartup moins MFShutdown
std::map<std::thread::id, std::vector<std::uint32_t>> g_com;   // les ouvertures de COM de chaque fil, de la plus ancienne à la dernière
std::vector<std::wstring> g_charges;
bool g_sansMf = false;
Hr g_startup = 0, g_enum = 0;
long g_shutdowns = 0;

void faute(const std::string& f)
{
    std::lock_guard<std::mutex> lock(g_m);
    g_fautes.push_back(f);
}

std::string narrowW(const std::wstring& w)
{
    std::string s;
    for (wchar_t c : w) {
        const std::uint32_t u = static_cast<std::uint32_t>(c);
        if (u < 0x80) s += static_cast<char>(u);
        else if (u < 0x800) {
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

std::string cle(const Guid& g) { return std::string(reinterpret_cast<const char*>(&g), sizeof g); }
bool memeGuid(const Guid& a, const Guid& b) { return std::memcmp(&a, &b, sizeof a) == 0; }

// Un appel à Media Foundation : COM ouvert sur ce fil, et Media Foundation démarré.
void appel(const char* quoi)
{
    std::lock_guard<std::mutex> lock(g_m);
    const auto it = g_com.find(std::this_thread::get_id());
    if (it == g_com.end() || it->second.empty()) g_fautes.push_back(std::string(quoi) + " sur un fil où COM n'est pas ouvert");
    else if (it->second.front() != 0) g_fautes.push_back(std::string(quoi) + " sur un fil STA");
    if (g_demarre <= 0) g_fautes.push_back(std::string(quoi) + " avant MFStartup");
}

// --- Les objets COM : compte des références ; un objet rendu une fois de trop est une faute, jamais un plantage ------

struct Compte {
    std::atomic<long> refs{1};
    std::atomic<bool> mort{false};
    std::string nom;
    std::function<void()> detruire;   // à la fin de la partie : un objet mort reste lisible jusque-là
    explicit Compte(std::string n) : nom(std::move(n)) { ++g_vivants; }
    std::uint32_t ajoute()
    {
        if (mort) faute("AddRef d'un objet détruit (" + nom + ")");
        return static_cast<std::uint32_t>(++refs);
    }
    // Vrai quand c'était la dernière référence : l'objet est alors « mort » (gardé, pour voir qui le touche encore).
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

std::vector<std::unique_ptr<Compte>>* g_cimetiere = new std::vector<std::unique_ptr<Compte>>;   // les objets de la partie, morts ou vifs

#define FAUX_UNKNOWN(Nom)                                                                         \
    std::uint32_t __stdcall AddRef() override { return compte_->ajoute(); }                   \
    std::uint32_t __stdcall Release() override { return compte_->rend(); }                    \
    Compte* compte_ = nullptr;                                                                    \
    void naitre()                                                                                 \
    {                                                                                             \
        compte_ = new Compte(Nom);                                                                \
        compte_->detruire = [p = this] { delete p; };                                             \
        std::lock_guard<std::mutex> lock(g_m);                                                    \
        g_cimetiere->emplace_back(compte_);                                                       \
    }                                                                                             \
    void vivant(const char* quoi) const                                                           \
    {                                                                                             \
        if (compte_->mort) faute(std::string(quoi) + " sur un objet détruit (" + compte_->nom + ")"); \
    }

// Les attributs : ce que l'on y range, et les 30 méthodes d'IMFAttributes (celles dont le programme se sert, vraies).
struct Valeur {
    int sorte = 0;   // 1 UINT32, 2 UINT64, 3 GUID, 4 chaîne
    std::uint32_t u32 = 0;
    std::uint64_t u64 = 0;
    Guid g{};
    std::wstring s;
};

template <class Base>
struct AvecAttributs : Base {
    std::map<std::string, Valeur> items;
    const Valeur* trouve(const Guid& k, int sorte) const
    {
        const auto it = items.find(cle(k));
        return it != items.end() && it->second.sorte == sorte ? &it->second : nullptr;
    }
    Hr __stdcall GetItem(const Guid&, PropVariant*) override { return kNotImpl; }
    Hr __stdcall GetItemType(const Guid&, std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall CompareItem(const Guid&, const PropVariant&, int*) override { return kNotImpl; }
    Hr __stdcall Compare(Attributes*, std::uint32_t, int*) override { return kNotImpl; }
    Hr __stdcall GetUINT32(const Guid& k, std::uint32_t* v) override
    {
        if (!v) return kPointer;
        const Valeur* x = trouve(k, 1);
        if (!x) return kAttributeNotFound;
        *v = x->u32;
        return kOk;
    }
    Hr __stdcall GetUINT64(const Guid& k, std::uint64_t* v) override
    {
        if (!v) return kPointer;
        const Valeur* x = trouve(k, 2);
        if (!x) return kAttributeNotFound;
        *v = x->u64;
        return kOk;
    }
    Hr __stdcall GetDouble(const Guid&, double*) override { return kNotImpl; }
    Hr __stdcall GetGUID(const Guid& k, Guid* v) override
    {
        if (!v) return kPointer;
        const Valeur* x = trouve(k, 3);
        if (!x) return kAttributeNotFound;
        *v = x->g;
        return kOk;
    }
    Hr __stdcall GetStringLength(const Guid&, std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall GetString(const Guid&, wchar_t*, std::uint32_t, std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall GetAllocatedString(const Guid& k, wchar_t** v, std::uint32_t* n) override;
    Hr __stdcall GetBlobSize(const Guid&, std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall GetBlob(const Guid&, std::uint8_t*, std::uint32_t, std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall GetAllocatedBlob(const Guid&, std::uint8_t**, std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall GetUnknown(const Guid&, const Guid&, void**) override { return kNotImpl; }
    Hr __stdcall SetItem(const Guid&, const PropVariant&) override { return kNotImpl; }
    Hr __stdcall DeleteItem(const Guid& k) override
    {
        items.erase(cle(k));
        return kOk;
    }
    Hr __stdcall DeleteAllItems() override
    {
        items.clear();
        return kOk;
    }
    Hr __stdcall SetUINT32(const Guid& k, std::uint32_t v) override
    {
        Valeur x;
        x.sorte = 1;
        x.u32 = v;
        items[cle(k)] = x;
        return kOk;
    }
    Hr __stdcall SetUINT64(const Guid& k, std::uint64_t v) override
    {
        Valeur x;
        x.sorte = 2;
        x.u64 = v;
        items[cle(k)] = x;
        return kOk;
    }
    Hr __stdcall SetDouble(const Guid&, double) override { return kNotImpl; }
    Hr __stdcall SetGUID(const Guid& k, const Guid& v) override
    {
        Valeur x;
        x.sorte = 3;
        x.g = v;
        items[cle(k)] = x;
        return kOk;
    }
    Hr __stdcall SetString(const Guid& k, const wchar_t* v) override
    {
        Valeur x;
        x.sorte = 4;
        x.s = v ? v : L"";
        items[cle(k)] = x;
        return kOk;
    }
    Hr __stdcall SetBlob(const Guid&, const std::uint8_t*, std::uint32_t) override { return kNotImpl; }
    Hr __stdcall SetUnknown(const Guid&, Unknown*) override { return kNotImpl; }
    Hr __stdcall LockStore() override { return kNotImpl; }
    Hr __stdcall UnlockStore() override { return kNotImpl; }
    Hr __stdcall GetCount(std::uint32_t* n) override
    {
        if (!n) return kPointer;
        *n = static_cast<std::uint32_t>(items.size());
        return kOk;
    }
    Hr __stdcall GetItemByIndex(std::uint32_t, Guid*, PropVariant*) override { return kNotImpl; }
    Hr __stdcall CopyAllItems(Attributes*) override { return kNotImpl; }
};

void* tacheAlloue(std::size_t n, const std::string& quoi)
{
    void* p = std::malloc(n);
    std::lock_guard<std::mutex> lock(g_m);
    g_memoire[p] = quoi;
    return p;
}

template <class Base>
Hr __stdcall AvecAttributs<Base>::GetAllocatedString(const Guid& k, wchar_t** v, std::uint32_t* n)
{
    if (!v || !n) return kPointer;
    const Valeur* x = trouve(k, 4);
    if (!x) return kAttributeNotFound;
    auto* s = static_cast<wchar_t*>(tacheAlloue((x->s.size() + 1) * sizeof(wchar_t), "chaîne " + narrowW(x->s)));
    std::wmemcpy(s, x->s.c_str(), x->s.size() + 1);
    *v = s;
    *n = static_cast<std::uint32_t>(x->s.size());
    return kOk;
}

struct TypeMedia final : AvecAttributs<Attributes> {
    TypeMedia() { naitre(); }
    Hr __stdcall QueryInterface(const Guid&, void** out) override
    {
        if (out) *out = nullptr;
        return kNoInterface;
    }
    FAUX_UNKNOWN("type de média")
};

// --- Les images ---------------------------------------------------------------------------------------------------------

// Le pixel (x, y) de l'image k, en BVRX : de quoi retrouver k et vérifier chaque pixel.
inline void pixel(int x, int y, long k, std::uint8_t* p)
{
    p[0] = static_cast<std::uint8_t>(x * 3 + k);
    p[1] = static_cast<std::uint8_t>(y * 5 + 2 * k);
    p[2] = static_cast<std::uint8_t>(x + y + 7 * k);
    p[3] = 0x5A;   // l'octet X, que le programme ignore
}

struct Disposition {
    std::string mode = "2d";   // « 2d », « 2dinverse » (Lock2D, pas négatif), « contigu », « contiguinverse », « sanspas »
    int marge = 0;             // octets en bout de ligne
};

struct Tampon final : MediaBuffer, Buffer2D {
    std::vector<std::uint8_t> memoire;
    int largeur, hauteur, pas;   // pas : la longueur d'une ligne en mémoire
    bool deuxD, inverse;
    int verrous = 0, verrous2d = 0;
    Tampon(int w, int h, long k, const Disposition& d) : largeur(w), hauteur(h)
    {
        naitre();
        deuxD = d.mode == "2d" || d.mode == "2dinverse";
        inverse = d.mode == "2dinverse" || d.mode == "contiguinverse";
        pas = w * 4 + d.marge;
        memoire.assign(std::size_t(pas) * std::size_t(h), 0xEE);
        for (int y = 0; y < h; ++y) {
            std::uint8_t* ligne = memoire.data() + std::size_t(pas) * std::size_t(inverse ? h - 1 - y : y);
            for (int x = 0; x < w; ++x) pixel(x, y, k, ligne + 4 * x);
        }
    }
    ~Tampon()
    {
        if (verrous || verrous2d) faute("un tampon détruit encore verrouillé");
    }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (!out) return kPointer;
        *out = nullptr;
        if (memeGuid(iid, fl::vid::kIid2DBuffer) && deuxD) {
            *out = static_cast<Buffer2D*>(this);
            AddRef();
            return kOk;
        }
        return kNoInterface;
    }
    Hr __stdcall Lock(std::uint8_t** data, std::uint32_t* max, std::uint32_t* cur) override
    {
        vivant("Lock");
        if (verrous2d) faute("Lock d'un tampon verrouillé par Lock2D");
        ++verrous;
        *data = memoire.data();
        if (max) *max = static_cast<std::uint32_t>(memoire.size());
        if (cur) *cur = static_cast<std::uint32_t>(memoire.size());
        return kOk;
    }
    Hr __stdcall Unlock() override
    {
        if (verrous <= 0) faute("Unlock d'un tampon qui n'est pas verrouillé");
        --verrous;
        return kOk;
    }
    Hr __stdcall GetCurrentLength(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall SetCurrentLength(std::uint32_t) override { return kNotImpl; }
    Hr __stdcall GetMaxLength(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall Lock2D(std::uint8_t** scan, std::int32_t* pitch) override
    {
        vivant("Lock2D");
        if (verrous) faute("Lock2D d'un tampon verrouillé par Lock");
        ++verrous2d;
        // La première ligne de l'image telle qu'on la voit, et le pas, négatif si elle est de bas en haut en mémoire.
        *scan = memoire.data() + (inverse ? std::size_t(pas) * std::size_t(hauteur - 1) : 0);
        *pitch = inverse ? -pas : pas;
        return kOk;
    }
    Hr __stdcall Unlock2D() override
    {
        if (verrous2d <= 0) faute("Unlock2D d'un tampon qui n'est pas verrouillé");
        --verrous2d;
        return kOk;
    }
    Hr __stdcall GetScanline0AndPitch(std::uint8_t**, std::int32_t*) override { return kNotImpl; }
    Hr __stdcall IsContiguousFormat(int*) override { return kNotImpl; }
    Hr __stdcall GetContiguousLength(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall ContiguousCopyTo(std::uint8_t*, std::uint32_t) override { return kNotImpl; }
    Hr __stdcall ContiguousCopyFrom(const std::uint8_t*, std::uint32_t) override { return kNotImpl; }
    FAUX_UNKNOWN("tampon")
};

struct Echantillon final : AvecAttributs<Sample> {
    Tampon* tampon;
    std::int64_t temps;
    Echantillon(Tampon* t, std::int64_t when) : tampon(t), temps(when) { naitre(); }
    ~Echantillon() = default;
    Hr __stdcall QueryInterface(const Guid&, void** out) override
    {
        if (out) *out = nullptr;
        return kNoInterface;
    }
    Hr __stdcall GetSampleFlags(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall SetSampleFlags(std::uint32_t) override { return kNotImpl; }
    Hr __stdcall GetSampleTime(std::int64_t* t) override
    {
        *t = temps;
        return kOk;
    }
    Hr __stdcall SetSampleTime(std::int64_t) override { return kNotImpl; }
    Hr __stdcall GetSampleDuration(std::int64_t*) override { return kNotImpl; }
    Hr __stdcall SetSampleDuration(std::int64_t) override { return kNotImpl; }
    Hr __stdcall GetBufferCount(std::uint32_t* n) override
    {
        *n = 1;
        return kOk;
    }
    Hr __stdcall GetBufferByIndex(std::uint32_t, MediaBuffer**) override { return kNotImpl; }
    Hr __stdcall ConvertToContiguousBuffer(MediaBuffer** out) override
    {
        vivant("ConvertToContiguousBuffer");
        tampon->AddRef();
        *out = static_cast<MediaBuffer*>(tampon);
        return kOk;
    }
    Hr __stdcall AddBuffer(MediaBuffer*) override { return kNotImpl; }
    Hr __stdcall RemoveBufferByIndex(std::uint32_t) override { return kNotImpl; }
    Hr __stdcall RemoveAllBuffers() override { return kNotImpl; }
    Hr __stdcall GetTotalLength(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall CopyToBuffer(MediaBuffer*) override { return kNotImpl; }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = compte_->rend();
        if (r == 0 && compte_->mort) static_cast<MediaBuffer*>(tampon)->Release();
        return r;
    }
    std::uint32_t __stdcall AddRef() override { return compte_->ajoute(); }
    Compte* compte_ = nullptr;
    void naitre()
    {
        compte_ = new Compte("échantillon");
        compte_->detruire = [p = this] { delete p; };
        std::lock_guard<std::mutex> lock(g_m);
        g_cimetiere->emplace_back(compte_);
    }
    void vivant(const char* quoi) const
    {
        if (compte_->mort) faute(std::string(quoi) + " sur un objet détruit (échantillon)");
    }
};

// --- Les caméras -----------------------------------------------------------------------------------------------------------

struct Natif {
    std::uint32_t code;   // le premier champ du GUID : un FOURCC, ou 0x16 (RGB32)
    int w, h;
    std::uint32_t num, den;
    bool convertible = true;
};

struct CameraFausse {
    std::wstring nom, lien;
    std::vector<Natif> natifs;
    Hr activation = 0, lecteur = 0;
    Disposition disposition;
    // La suite des images : combien, puis ce qui arrive.
    long images = -1;
    std::string fin;      // « erreur » (le drapeau), « code » (rendu par ReadSample), « finflux », « silence »
    Hr code = 0;
    int battement = 0;    // une lecture sur n n'est qu'un battement (STREAMTICK)
    long changeApres = -1;
    int nouvelleLargeur = 0, nouvelleHauteur = 0;
    double cadenceForcee = 0;   // la production, si elle diffère du mode choisi
};

std::vector<CameraFausse> g_cameras;

struct Source final : MediaSource {
    CameraFausse cam;
    std::mutex m;
    std::condition_variable cv;
    bool eteinte = false;
    int arrets = 0;
    explicit Source(const CameraFausse& c) : cam(c) { naitre(); }
    Hr __stdcall QueryInterface(const Guid&, void** out) override
    {
        if (out) *out = nullptr;
        return kNoInterface;
    }
    Hr __stdcall GetEvent(std::uint32_t, void**) override { return kNotImpl; }
    Hr __stdcall BeginGetEvent(void*, Unknown*) override { return kNotImpl; }
    Hr __stdcall EndGetEvent(void*, void**) override { return kNotImpl; }
    Hr __stdcall QueueEvent(std::uint32_t, const Guid&, Hr, const PropVariant*) override { return kNotImpl; }
    Hr __stdcall GetCharacteristics(std::uint32_t*) override { return kNotImpl; }
    Hr __stdcall CreatePresentationDescriptor(void**) override { return kNotImpl; }
    Hr __stdcall Start(void*, const Guid*, const PropVariant*) override { return kNotImpl; }
    Hr __stdcall Stop() override { return kNotImpl; }
    Hr __stdcall Pause() override { return kNotImpl; }
    Hr __stdcall Shutdown() override
    {
        vivant("Shutdown");
        appel("IMFMediaSource::Shutdown");
        {
            std::lock_guard<std::mutex> lock(m);
            ++arrets;
            if (eteinte) return kShutdown;
            eteinte = true;
        }
        {
            std::lock_guard<std::mutex> lock(g_m);
            ++g_shutdowns;
        }
        cv.notify_all();
        return kOk;
    }
    std::uint32_t __stdcall AddRef() override { return compte_->ajoute(); }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = compte_->rend();
        if (r == 0 && compte_->mort && !eteinte) faute("une source rendue sans avoir été éteinte (Shutdown)");
        return r;
    }
    Compte* compte_ = nullptr;
    void naitre()
    {
        compte_ = new Compte("source");
        compte_->detruire = [p = this] { delete p; };
        std::lock_guard<std::mutex> lock(g_m);
        g_cimetiere->emplace_back(compte_);
    }
    void vivant(const char* quoi) const
    {
        if (compte_->mort) faute(std::string(quoi) + " sur un objet détruit (source)");
    }
};

struct Activation final : AvecAttributs<Activate> {
    CameraFausse cam;
    explicit Activation(const CameraFausse& c) : cam(c)
    {
        naitre();
        if (!c.nom.empty()) SetString(fl::vid::kFriendlyName, c.nom.c_str());
        SetString(fl::vid::kSymbolicLink, c.lien.c_str());
    }
    Hr __stdcall QueryInterface(const Guid&, void** out) override
    {
        if (out) *out = nullptr;
        return kNoInterface;
    }
    Hr __stdcall ActivateObject(const Guid& iid, void** out) override
    {
        vivant("ActivateObject");
        appel("IMFActivate::ActivateObject");
        if (!memeGuid(iid, fl::vid::kIidMediaSource)) faute("ActivateObject sans IID_IMFMediaSource");
        if (cam.activation) return cam.activation;
        *out = static_cast<MediaSource*>(new Source(cam));
        return kOk;
    }
    Hr __stdcall ShutdownObject() override { return kOk; }
    Hr __stdcall DetachObject() override { return kOk; }
    FAUX_UNKNOWN("activation")
};

// --- Les vidéos que Windows lit --------------------------------------------------------------------------------------------

struct VideoFausse {
    std::uint32_t code;   // le codec, en FOURCC
    int w, h;
    double cadence;
    long images;
    long abimeeA = -1;    // ReadSample échoue à cette image
    Hr ouverture = 0;     // MFCreateSourceReaderFromURL
};
std::map<std::string, VideoFausse> g_videos;   // par nom de fichier (sans dossier)
std::vector<std::string> g_ouvertes;           // les fichiers que Media Foundation a ouverts

// --- Le lecteur ------------------------------------------------------------------------------------------------------------

struct Lecteur final : SourceReader {
    Source* source = nullptr;    // une caméra…
    VideoFausse video{};         // … ou une vidéo
    bool fichier = false, convertit = false;
    std::thread::id fil = std::this_thread::get_id();
    std::atomic<int> dedans{0};
    // L'état.
    int natif = -1;               // le type natif choisi
    bool sortieRvb = false;
    int largeur = 0, hauteur = 0;
    long k = 0;                   // l'image suivante
    long lectures = 0;
    Clock::time_point debut = Clock::now();
    bool selection = false;

    Lecteur() { naitre(); }
    ~Lecteur() = default;

    struct Garde {
        Lecteur* l;
        explicit Garde(Lecteur* x, const char* quoi) : l(x)
        {
            l->vivant(quoi);
            if (std::this_thread::get_id() != l->fil) faute(std::string(quoi) + " d'un autre fil que celui du lecteur");
            if (++l->dedans != 1) faute(std::string(quoi) + " pendant un autre appel au lecteur");
        }
        ~Garde() { --l->dedans; }
    };

    std::vector<Natif> natifs() const
    {
        if (fichier) return {Natif{video.code, video.w, video.h, static_cast<std::uint32_t>(std::lround(video.cadence * 1000)), 1000, true}};
        return source->cam.natifs;
    }

    Hr __stdcall QueryInterface(const Guid&, void** out) override
    {
        if (out) *out = nullptr;
        return kNoInterface;
    }
    Hr __stdcall GetStreamSelection(std::uint32_t, int*) override { return kNotImpl; }
    Hr __stdcall SetStreamSelection(std::uint32_t stream, int on) override
    {
        Garde g(this, "SetStreamSelection");
        if (stream == fl::vid::kAllStreams) {
            selection = on != 0;
            return kOk;
        }
        if (stream != fl::vid::kFirstVideoStream) return kInvalidStream;
        selection = on != 0;
        return kOk;
    }
    Hr __stdcall GetNativeMediaType(std::uint32_t stream, std::uint32_t index, Attributes** out) override
    {
        Garde g(this, "GetNativeMediaType");
        if (stream != fl::vid::kFirstVideoStream) return kInvalidStream;
        const std::vector<Natif> n = natifs();
        if (index >= n.size()) return fl::vid::kNoMoreTypes;
        auto* t = new TypeMedia;
        t->SetGUID(fl::vid::kMajorType, fl::vid::kVideo);
        t->SetGUID(fl::vid::kSubtype, fl::vid::videoFormat(n[index].code));
        t->SetUINT64(fl::vid::kFrameSize, (std::uint64_t(std::uint32_t(n[index].w)) << 32) | std::uint32_t(n[index].h));
        t->SetUINT64(fl::vid::kFrameRate, (std::uint64_t(n[index].num) << 32) | n[index].den);
        t->SetUINT32(fl::vid::kFrameSize, 0xBAD);   // un attribut d'une autre sorte sous la même clé : écrasé, comme dans MF
        t->SetUINT64(fl::vid::kFrameSize, (std::uint64_t(std::uint32_t(n[index].w)) << 32) | std::uint32_t(n[index].h));
        *out = t;
        return kOk;
    }
    Hr __stdcall GetCurrentMediaType(std::uint32_t stream, Attributes** out) override
    {
        Garde g(this, "GetCurrentMediaType");
        if (stream != fl::vid::kFirstVideoStream) return kInvalidStream;
        if (natif < 0) return kInvalidRequest;
        auto* t = new TypeMedia;
        t->SetGUID(fl::vid::kMajorType, fl::vid::kVideo);
        t->SetGUID(fl::vid::kSubtype, fl::vid::videoFormat(sortieRvb ? fl::vid::kRgb32 : natifs()[std::size_t(natif)].code));
        t->SetUINT64(fl::vid::kFrameSize, (std::uint64_t(std::uint32_t(largeur)) << 32) | std::uint32_t(hauteur));
        const Disposition d = fichier ? Disposition{"contiguinverse", 0} : source->cam.disposition;
        const int pas = largeur * 4 + d.marge;
        if (d.mode == "2d" || d.mode == "contigu") t->SetUINT32(fl::vid::kDefaultStride, static_cast<std::uint32_t>(pas));
        if (d.mode == "2dinverse" || d.mode == "contiguinverse") t->SetUINT32(fl::vid::kDefaultStride, static_cast<std::uint32_t>(-pas));
        *out = t;
        return kOk;
    }
    Hr __stdcall SetCurrentMediaType(std::uint32_t stream, std::uint32_t* reserved, Attributes* type) override
    {
        Garde g(this, "SetCurrentMediaType");
        if (stream != fl::vid::kFirstVideoStream) return kInvalidStream;
        if (reserved) faute("SetCurrentMediaType : réservé non nul");
        Guid major{}, sub{};
        if (!fl::vid::ok(type->GetGUID(fl::vid::kMajorType, &major)) || !memeGuid(major, fl::vid::kVideo)) return kInvalidMediaType;
        if (!fl::vid::ok(type->GetGUID(fl::vid::kSubtype, &sub))) return kInvalidMediaType;
        const std::vector<Natif> n = natifs();
        if (sub.d1 == fl::vid::kRgb32 && memeGuid(sub, fl::vid::videoFormat(fl::vid::kRgb32))) {
            if (natif < 0) natif = 0;   // sans type natif choisi, le premier
            const Natif& x = n[std::size_t(natif)];
            if (x.code != fl::vid::kRgb32 && (!convertit || !x.convertible)) return kInvalidMediaType;
            sortieRvb = true;
            largeur = x.w;
            hauteur = x.h;
            return kOk;
        }
        std::uint64_t size = 0, rate = 0;
        (void)type->GetUINT64(fl::vid::kFrameSize, &size);
        (void)type->GetUINT64(fl::vid::kFrameRate, &rate);
        for (std::size_t i = 0; i < n.size(); ++i)
            if (n[i].code == sub.d1 && size == ((std::uint64_t(std::uint32_t(n[i].w)) << 32) | std::uint32_t(n[i].h)) &&
                rate == ((std::uint64_t(n[i].num) << 32) | n[i].den)) {
                natif = static_cast<int>(i);
                sortieRvb = false;
                largeur = n[i].w;
                hauteur = n[i].h;
                return kOk;
            }
        return kInvalidMediaType;
    }
    Hr __stdcall SetCurrentPosition(const Guid& format, const PropVariant& at) override
    {
        Garde g(this, "SetCurrentPosition");
        if (!fichier) return kNotImpl;
        if (!memeGuid(format, fl::vid::kNull) || at.vt != fl::vid::kVtI8) return kInvalidArg;
        // L'image clé d'avant : une sur dix.
        const long voulue = static_cast<long>(std::llround(double(at.v.hVal) / 1e7 * video.cadence));
        k = std::max(0L, std::min(voulue, video.images) / 10 * 10);
        return kOk;
    }
    Hr __stdcall ReadSample(std::uint32_t stream, std::uint32_t control, std::uint32_t* actual, std::uint32_t* flags, std::int64_t* time,
                            Sample** sample) override;
    Hr __stdcall Flush(std::uint32_t) override { return kNotImpl; }
    Hr __stdcall GetServiceForStream(std::uint32_t, const Guid&, const Guid&, void**) override { return kNotImpl; }
    Hr __stdcall GetPresentationAttribute(std::uint32_t stream, const Guid& key, PropVariant* v) override
    {
        Garde g(this, "GetPresentationAttribute");
        if (stream != fl::vid::kMediaSource || !memeGuid(key, fl::vid::kDuration) || !fichier) return kNotImpl;
        v->vt = fl::vid::kVtUi8;
        v->v.uhVal = static_cast<std::uint64_t>(std::llround(double(video.images) / video.cadence * 1e7));
        return kOk;
    }
    std::uint32_t __stdcall AddRef() override { return compte_->ajoute(); }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = compte_->rend();
        if (r == 0 && compte_->mort && source) {
            // Par défaut, un lecteur rendu éteint sa source (MF_SOURCE_READER_DISCONNECT_MEDIASOURCE_ON_SHUTDOWN absent).
            source->Shutdown();
            source->Release();
        }
        return r;
    }
    Compte* compte_ = nullptr;
    void naitre()
    {
        compte_ = new Compte("lecteur");
        compte_->detruire = [p = this] { delete p; };
        std::lock_guard<std::mutex> lock(g_m);
        g_cimetiere->emplace_back(compte_);
    }
    void vivant(const char* quoi) const
    {
        if (compte_->mort) faute(std::string(quoi) + " sur un objet détruit (lecteur)");
    }
};

Hr __stdcall Lecteur::ReadSample(std::uint32_t stream, std::uint32_t control, std::uint32_t* actual, std::uint32_t* flags, std::int64_t* time,
                                 Sample** sample)
{
    Garde g(this, "ReadSample");
    if (stream != fl::vid::kFirstVideoStream) return kInvalidStream;
    if (control != 0) faute("ReadSample avec des drapeaux de contrôle");
    if (!actual || !flags || !time || !sample) return kPointer;
    *flags = 0;
    *sample = nullptr;
    if (!sortieRvb) faute("ReadSample sans type de sortie RGB32");
    ++lectures;
    if (fichier) {
        if (video.abimeeA >= 0 && k >= video.abimeeA) return static_cast<Hr>(0xC00D36C4u + 0x10);
        if (k >= video.images) {
            *flags = fl::vid::kFlagEnd;
            return kOk;
        }
        *time = static_cast<std::int64_t>(std::llround(double(k) / video.cadence * 1e7));
        *sample = new Echantillon(new Tampon(largeur, hauteur, k, Disposition{"contiguinverse", 0}), *time);
        ++k;
        return kOk;
    }
    CameraFausse& c = source->cam;
    const Natif x = natifs()[std::size_t(natif)];
    const double cadence = c.cadenceForcee > 0 ? c.cadenceForcee : double(x.num) / double(x.den);
    std::unique_lock<std::mutex> lock(source->m);
    if (source->eteinte) return kShutdown;
    if (c.images >= 0 && k >= c.images) {
        if (c.fin == "silence") {
            source->cv.wait(lock, [&] { return source->eteinte; });
            return kShutdown;
        }
        if (c.fin == "code") return c.code;
        *flags = c.fin == "finflux" ? fl::vid::kFlagEnd : fl::vid::kFlagError;
        return kOk;
    }
    // L'image k arrive à son heure.
    const auto due = debut + std::chrono::microseconds(static_cast<long long>(double(k) * 1e6 / cadence));
    if (source->cv.wait_until(lock, due, [&] { return source->eteinte; })) return kShutdown;
    lock.unlock();
    if (c.battement && lectures % c.battement == 0) {
        *flags = 0x100;   // MF_SOURCE_READERF_STREAMTICK : un battement, sans échantillon
        return kOk;
    }
    if (c.changeApres >= 0 && k == c.changeApres) {
        // La caméra change de taille : son type natif aussi ; la sortie RGB32 suit, une fois le programme prévenu.
        c.natifs[std::size_t(natif)].w = largeur = c.nouvelleLargeur;
        c.natifs[std::size_t(natif)].h = hauteur = c.nouvelleHauteur;
        *flags |= fl::vid::kFlagTypeChanged;
    }
    *time = static_cast<std::int64_t>(std::llround(double(k) / cadence * 1e7));
    *sample = new Echantillon(new Tampon(largeur, hauteur, k, c.disposition), *time);
    ++k;
    return kOk;
}

// --- Les fonctions de Media Foundation et de COM -----------------------------------------------------------------------------

Hr __stdcall fauxStartup(std::uint32_t version, std::uint32_t flags)
{
    if (version != 0x00020070) faute("MFStartup : version inattendue");
    if (flags != 1) faute("MFStartup sans MFSTARTUP_LITE");
    if (g_startup) return g_startup;
    std::lock_guard<std::mutex> lock(g_m);
    ++g_demarre;
    return kOk;
}
Hr __stdcall fauxShutdown()
{
    std::lock_guard<std::mutex> lock(g_m);
    if (g_demarre <= 0) g_fautes.push_back("MFShutdown sans MFStartup");
    --g_demarre;
    return kOk;
}
Hr __stdcall fauxCreateAttributes(Attributes** out, std::uint32_t)
{
    appel("MFCreateAttributes");
    *out = new TypeMedia;
    return kOk;
}
Hr __stdcall fauxCreateMediaType(Attributes** out)
{
    appel("MFCreateMediaType");
    *out = new TypeMedia;
    return kOk;
}
Hr __stdcall fauxEnumDevices(Attributes* config, Activate*** out, std::uint32_t* count)
{
    appel("MFEnumDeviceSources");
    Guid type{};
    if (!fl::vid::ok(config->GetGUID(fl::vid::kSourceType, &type)) || !memeGuid(type, fl::vid::kVidcap))
        faute("MFEnumDeviceSources sans MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_GUID");
    if (g_enum) return g_enum;
    *count = static_cast<std::uint32_t>(g_cameras.size());
    *out = nullptr;
    if (g_cameras.empty()) return kOk;   // Windows : aucun tableau quand il n'y a rien
    auto** list = static_cast<Activate**>(tacheAlloue(sizeof(Activate*) * g_cameras.size(), "tableau des caméras"));
    for (std::size_t i = 0; i < g_cameras.size(); ++i) list[i] = new Activation(g_cameras[i]);
    *out = list;
    return kOk;
}
Hr __stdcall fauxReaderFromSource(MediaSource* s, Attributes* config, SourceReader** out)
{
    appel("MFCreateSourceReaderFromMediaSource");
    auto* src = static_cast<Source*>(s);
    if (src->cam.lecteur) return src->cam.lecteur;
    auto* l = new Lecteur;
    std::uint32_t processing = 0;
    l->convertit = config && fl::vid::ok(config->GetUINT32(fl::vid::kEnableVideoProcessing, &processing)) && processing == 1;
    s->AddRef();
    l->source = src;
    *out = l;
    return kOk;
}
Hr __stdcall fauxReaderFromUrl(const wchar_t* url, Attributes* config, SourceReader** out)
{
    appel("MFCreateSourceReaderFromURL");
    const std::string chemin = narrowW(url);
    const std::string nom = std::filesystem::path(chemin).filename().string();
    {
        std::lock_guard<std::mutex> lock(g_m);
        g_ouvertes.push_back(nom);
    }
    if (std::filesystem::path(chemin).is_relative()) faute("MFCreateSourceReaderFromURL d'un chemin relatif : " + chemin);
    const auto it = g_videos.find(nom);
    if (it == g_videos.end()) return static_cast<Hr>(0xC00D36C4u);   // MF_E_UNSUPPORTED_BYTESTREAM_TYPE
    if (it->second.ouverture) return it->second.ouverture;
    auto* l = new Lecteur;
    std::uint32_t processing = 0;
    l->convertit = config && fl::vid::ok(config->GetUINT32(fl::vid::kEnableVideoProcessing, &processing)) && processing == 1;
    l->fichier = true;
    l->video = it->second;
    *out = l;
    return kOk;
}
Hr __stdcall fauxCoInit(void* reserved, std::uint32_t mode)
{
    if (reserved) faute("CoInitializeEx : réservé non nul");
    std::lock_guard<std::mutex> lock(g_m);
    std::vector<std::uint32_t>& pile = g_com[std::this_thread::get_id()];
    if (!pile.empty() && pile.front() != mode) return kChangedMode;   // déjà ouvert autrement : rien à refermer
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
    v->vt = 0;
    v->v.uhVal = 0;
    return kOk;
}

const HMODULE kPlat = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8100));
const HMODULE kMf = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8200));
const HMODULE kRw = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8300));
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
    g_charges.push_back(p);
    if (p.rfind(L"C:\\Windows\\system32\\", 0) != 0) faute("bibliothèque chargée sans le chemin du système : " + narrowW(p));
    if (p == L"C:\\Windows\\system32\\mfplat.dll") return g_sansMf ? nullptr : kPlat;
    if (p == L"C:\\Windows\\system32\\mf.dll") return g_sansMf ? nullptr : kMf;
    if (p == L"C:\\Windows\\system32\\mfreadwrite.dll") return g_sansMf ? nullptr : kRw;
    if (p == L"C:\\Windows\\system32\\ole32.dll") return kOle;
    faute("bibliothèque inattendue : " + narrowW(p));
    return nullptr;
}

FARPROC GetProcAddress(HMODULE module, LPCSTR name)
{
    const std::string n(name);
    if (module == kPlat && n == "MFStartup") return fonction(&fauxStartup);
    if (module == kPlat && n == "MFShutdown") return fonction(&fauxShutdown);
    if (module == kPlat && n == "MFCreateAttributes") return fonction(&fauxCreateAttributes);
    if (module == kPlat && n == "MFCreateMediaType") return fonction(&fauxCreateMediaType);
    if (module == kMf && n == "MFEnumDeviceSources") return fonction(&fauxEnumDevices);
    if (module == kRw && n == "MFCreateSourceReaderFromMediaSource") return fonction(&fauxReaderFromSource);
    if (module == kRw && n == "MFCreateSourceReaderFromURL") return fonction(&fauxReaderFromUrl);
    if (module == kOle && n == "CoInitializeEx") return fonction(&fauxCoInit);
    if (module == kOle && n == "CoUninitialize") return fonction(&fauxCoUninit);
    if (module == kOle && n == "CoTaskMemFree") return fonction(&fauxCoFree);
    if (module == kOle && n == "PropVariantClear") return fonction(&fauxClear);
    faute("GetProcAddress inattendu : " + n);
    return nullptr;
}

// ====================================================================================================
// Les parties
// ====================================================================================================

namespace {

using fl::vid::Failure;
using fl::vid::FileFailure;
using fl::vid::Raster;

int g_checks = 0;
bool g_echec = false;
std::string g_dossier;

void check(bool cond, const std::string& what)
{
    ++g_checks;
    if (!cond) {
        std::printf("ÉCHEC : %s\n", what.c_str());
        g_echec = true;
    }
}

// La discipline, après chaque partie : tout rendu, tout refermé, rien de fautif.
void bilan(const std::string& partie)
{
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    std::vector<std::unique_ptr<Compte>> objets;
    {
        std::lock_guard<std::mutex> lock(g_m);
        check(g_vivants == 0, partie + " : tous les objets COM rendus (" + std::to_string(g_vivants.load()) + " encore vivants)");
        check(g_memoire.empty(), partie + " : toute la mémoire de CoTaskMemAlloc libérée (" + std::to_string(g_memoire.size()) + " blocs)");
        check(g_demarre == 0, partie + " : Media Foundation refermé autant de fois qu'ouvert (" + std::to_string(g_demarre) + ")");
        for (const auto& f : g_com) check(f.second.empty() || f.first == std::this_thread::get_id(), partie + " : COM refermé sur chaque fil");
        for (const auto& c : *g_cimetiere) check(c->mort, partie + " : " + c->nom + " jamais rendu");
        objets.swap(*g_cimetiere);
    }
    for (const auto& c : objets) c->detruire();   // leurs destructeurs disent encore leurs fautes (un tampon verrouillé)
    {
        std::lock_guard<std::mutex> lock(g_m);
        for (const std::string& f : g_fautes) check(false, partie + " : discipline : " + f);
        g_fautes.clear();
    }
    g_cameras.clear();
    g_startup = g_enum = 0;
}

CameraFausse camera(const std::wstring& nom, std::vector<Natif> natifs)
{
    static int numero = 0;
    CameraFausse c;
    c.nom = nom;
    c.lien = L"\\\\?\\usb#vid_046d&pid_082d&mi_00#7&" + std::to_wstring(numero++) + L"#{e5323777-f976-4f5b-9b55-b94699c46e44}\\global";
    c.natifs = std::move(natifs);
    return c;
}

std::string decrit(const fl::vid::CameraFormat& f)
{
    char b[96];
    std::snprintf(b, sizeof b, "%s %dx%d %.2f", f.pixel.c_str(), f.width, f.height, f.fps);
    return b;
}

std::string essaie(const std::string& which, int w, int h, double fps)
{
    try {
        auto cam = fl::vid::openCamera(which, w, h, fps);
        const std::string s = cam->info().name + " | " + decrit(cam->format());
        cam->close();
        return s;
    } catch (const Failure& e) {
        return std::string("refus : ") + e.what();
    }
}

constexpr std::uint32_t fcc(const char* s)
{
    return std::uint32_t(std::uint8_t(s[0])) | std::uint32_t(std::uint8_t(s[1])) << 8 | std::uint32_t(std::uint8_t(s[2])) << 16 |
           std::uint32_t(std::uint8_t(s[3])) << 24;
}

// L'image k de la caméra, telle que le programme doit la rendre : RVBA, de haut en bas, opaque.
bool conforme(const Raster& r, long& k)
{
    if (r.width <= 0 || r.height <= 0) return false;
    k = r.rgba[2];   // B(0, 0) = k mod 256 ; le bleu est le troisième octet en RVBA
    for (int y = 0; y < r.height; ++y)
        for (int x = 0; x < r.width; ++x) {
            std::uint8_t p[4];
            pixel(x, y, k, p);
            const std::uint8_t* q = &r.rgba[(std::size_t(y) * std::size_t(r.width) + std::size_t(x)) * 4];
            if (q[0] != p[2] || q[1] != p[1] || q[2] != p[0] || q[3] != 255) return false;
        }
    return true;
}

// --- liste --------------------------------------------------------------------------------------------------------------------

void partieListe()
{
    // Le fil principal a déjà COM, en STA : la liste se fait ailleurs, sans y toucher.
    check(fauxCoInit(nullptr, 2) == kOk, "le programme ouvre COM en STA");
    g_cameras = {camera(L"Integrated Webcam", {}), camera(L"Caméra arrière « 4K »", {}), camera(L"", {})};
    const auto liste = fl::vid::listCameras();
    std::string vu;
    for (const auto& c : liste) vu += c.name + " = " + c.id.substr(0, 26) + ";";
    std::printf("liste : %s\n", vu.c_str());
    check(liste.size() == 3 && liste[0].name == "Integrated Webcam" && liste[1].name == "Caméra arrière « 4K »" && liste[2].name == "caméra 2",
          "les noms, accents compris ; « caméra 2 » pour celle qui n'en a pas");
    check(liste[0].id.rfind("\\\\?\\usb#vid_046d&pid_082d&mi_00#7&", 0) == 0 && liste[0].id != liste[1].id, "le lien symbolique, qui la désigne");
    {
        std::lock_guard<std::mutex> lock(g_m);
        check(g_com[std::this_thread::get_id()] == std::vector<std::uint32_t>{2}, "le COM du programme, intact");
    }
    fauxCoUninit();
    // Le choix d'une caméra parmi elles.
    g_cameras[0].natifs = g_cameras[1].natifs = g_cameras[2].natifs = {Natif{fcc("YUY2"), 640, 480, 30, 1, true}};
    check(essaie("", 0, 0, 0) == "Integrated Webcam | YUY2 640x480 30.00", "la première");
    check(essaie("1", 0, 0, 0).rfind("Caméra arrière « 4K » |", 0) == 0, "le n° 1");
    check(essaie("ARRI", 0, 0, 0).rfind("Caméra arrière", 0) == 0, "une part de son nom, sans la casse");
    check(essaie(liste[2].id, 0, 0, 0).rfind("caméra 2 |", 0) == 0, "par son lien");
    check(essaie("7", 0, 0, 0) == "refus : pas de caméra n° 7 : 3 caméras, numérotées depuis 0", "le n° 7");
    bilan("liste");
    // Aucune caméra ; Windows qui refuse de les dire.
    check(fl::vid::listCameras().empty(), "aucune caméra : une liste vide");
    check(essaie("", 0, 0, 0) == "refus : aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)", "aucune caméra");
    g_enum = kFail;
    try {
        fl::vid::listCameras();
        check(false, "un refus de Windows se dit");
    } catch (const Failure& e) {
        check(std::string(e.what()) == "Windows ne dit pas ses caméras : erreur 0x80004005", e.what());
    }
    bilan("aucune");
}

// --- choix ----------------------------------------------------------------------------------------------------------------------

std::vector<Natif> natifsDe(const std::string& nom)
{
    if (nom == "c920")
        return {Natif{fcc("YUY2"), 640, 480, 30, 1, true}, Natif{fcc("YUY2"), 1280, 720, 10, 1, true}, Natif{fcc("H264"), 1920, 1080, 30, 1, false},
                Natif{fcc("MJPG"), 1280, 720, 30, 1, true}, Natif{fcc("MJPG"), 1920, 1080, 30000, 1001, true}, Natif{fcc("NV12"), 640, 480, 15, 1, true}};
    if (nom == "h264")   // la plus grande ne se convertit pas : la suivante
        return {Natif{fcc("H264"), 3840, 2160, 30, 1, false}, Natif{fcc("YUY2"), 1280, 720, 30, 1, true}};
    if (nom == "rvb") return {Natif{fl::vid::kRgb32, 320, 240, 25, 1, true}};
    return {};
}

void partieChoix(const std::string& nom, int w, int h, double fps)
{
    g_cameras = {camera(L"Caméra", natifsDe(nom))};
    std::printf("%s\n", essaie("", w, h, fps).c_str());
    bilan("choix");
}

// --- images -----------------------------------------------------------------------------------------------------------------------

void partieImages(const std::string& mode, int marge)
{
    CameraFausse c = camera(L"Mire", {Natif{fcc("NV12"), 64, 48, 100, 1, true}});
    c.disposition = Disposition{mode, marge};
    g_cameras = {c};
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    Raster r;
    std::int64_t n = 0, s = 0;
    double t = 0;
    long vus = 0, k = -1, avant = -1;
    for (int i = 0; i < 5; ++i) {
        if (!cam->next(r, n, t, s, 1000)) continue;
        check(r.width == 64 && r.height == 48, mode + " : la taille");
        check(conforme(r, k), mode + " : chaque pixel, à sa place, opaque (image " + std::to_string(n) + ")");
        check(k > avant, mode + " : des images de plus en plus récentes");
        avant = k;
        ++vus;
    }
    std::printf("%s (marge %d) : %ld images conformes, la dernière n° %lld\n", mode.c_str(), marge, vus, (long long)n);
    check(vus == 5, mode + " : cinq images");
    cam->close();
    cam.reset();
    bilan("images " + mode);
}

// --- cadence --------------------------------------------------------------------------------------------------------------------

void partieCadence()
{
    CameraFausse c = camera(L"Rapide", {Natif{fcc("YUY2"), 32, 24, 200, 1, true}});
    c.images = 80;
    c.fin = "silence";
    g_cameras = {c};
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    Raster r;
    std::int64_t n1 = 0, n2 = 0, s1 = 0, s2 = 0;
    double t1 = 0, t2 = 0;
    check(cam->next(r, n1, t1, s1, 1000), "une première image");
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    check(cam->next(r, n2, t2, s2, 1000), "une deuxième");
    std::printf("cadence : n° %lld puis n° %lld, %lld sautées, %.3f s plus tard\n", (long long)n1, (long long)n2, (long long)s2, t2 - t1);
    check(n2 > n1 + 5 && s2 == n2 - n1 - 1, "les images arrivées entre-temps sont sautées, la plus récente rendue");
    check(decrit(cam->format()) == "YUY2 32x24 200.00", decrit(cam->format()));
    // Puis la caméra se tait : rien au bout du délai ; la fermer éteint sa source, que la lecture attend.
    std::this_thread::sleep_for(std::chrono::milliseconds(400));
    std::int64_t n3 = 0;
    check(cam->next(r, n3, t1, s1, 1000) && n3 == 80, "la 80e, la dernière");
    check(!cam->next(r, n3, t1, s1, 200), "puis rien, au bout du délai");
    const auto avant = Clock::now();
    cam->close();
    const double ferme = std::chrono::duration<double>(Clock::now() - avant).count();
    std::printf("silence : fermée en %.2f s\n", ferme);
    check(ferme >= 1.9 && ferme < 8, "fermée : la source éteinte faute d'image, au bout de deux secondes et quelque");
    check(g_shutdowns >= 1, "la source éteinte");
    try {
        cam->next(r, n3, t1, s1, 10);
        check(false, "fermée, elle le dit");
    } catch (const Failure& e) {
        check(std::string(e.what()) == "la caméra « Rapide » est fermée : « Ouvrir une caméra » la rouvre", e.what());
    }
    cam.reset();
    bilan("cadence");
}

// --- panne ------------------------------------------------------------------------------------------------------------------------

void partiePanne(const std::string& cas)
{
    CameraFausse c = camera(L"Fragile", {Natif{fcc("MJPG"), 32, 24, 100, 1, true}});
    c.images = 5;
    c.fin = cas == "drapeau" ? "erreur" : cas == "fin" ? "finflux" : "code";
    if (cas == "debranchee") c.code = static_cast<Hr>(0xC00D3EA2u);
    if (cas == "preemptee") c.code = static_cast<Hr>(0xC00D3EA3u);
    if (cas == "autre") c.code = static_cast<Hr>(0x8007001Fu);
    g_cameras = {c};
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    Raster r;
    std::int64_t n = 0, s = 0, vues = 0;
    double t = 0;
    std::string message;
    try {
        for (int i = 0; i < 50; ++i)
            if (cam->next(r, n, t, s, 1000)) ++vues;
    } catch (const Failure& e) {
        message = e.what();
    }
    std::printf("%s : %lld images, puis « %s »\n", cas.c_str(), (long long)vues, message.c_str());
    const std::string attendu = cas == "fin"          ? "la caméra « Fragile » a cessé d'envoyer des images"
                                : cas == "preemptee"  ? "la caméra « Fragile » ne répond plus : une autre application l'a prise"
                                : cas == "autre"      ? "la caméra « Fragile » ne répond plus : erreur 0x8007001F"
                                                      : "la caméra « Fragile » ne répond plus : débranchée ?";
    check(vues >= 1 && n <= 5 && message == attendu, cas + " : " + message);
    cam->close();
    cam.reset();
    bilan("panne " + cas);
}

// --- battements, changement de taille ---------------------------------------------------------------------------------------------

void partieBattements()
{
    CameraFausse c = camera(L"Battante", {Natif{fcc("YUY2"), 16, 16, 100, 1, true}});
    c.battement = 2;   // une lecture sur deux : un battement sans image
    c.images = 6;
    c.fin = "silence";
    g_cameras = {c};
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    std::this_thread::sleep_for(std::chrono::milliseconds(300));
    Raster r;
    std::int64_t n = 0, s = 0;
    double t = 0;
    long k = -1;
    check(cam->next(r, n, t, s, 1000) && conforme(r, k), "une image, malgré les battements");
    std::printf("battements : %lld images reçues\n", (long long)cam->received());
    check(cam->received() >= 2 && cam->received() <= 6, "les images, sans les battements");
    cam->close();
    cam.reset();
    bilan("battements");
}

void partieChangement()
{
    CameraFausse c = camera(L"Changeante", {Natif{fcc("YUY2"), 32, 24, 100, 1, true}});
    c.changeApres = 3;
    c.nouvelleLargeur = 48;
    c.nouvelleHauteur = 40;
    c.images = 8;
    c.fin = "silence";
    g_cameras = {c};
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    Raster r;
    std::int64_t n = 0, s = 0;
    double t = 0;
    long k = -1;
    check(cam->next(r, n, t, s, 1000) && r.width == 32 && r.height == 24, "d'abord 32 × 24");
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    check(cam->next(r, n, t, s, 1000) && conforme(r, k), "une image après le changement");
    std::printf("changement : %dx%d, format %s\n", r.width, r.height, decrit(cam->format()).c_str());
    check(r.width == 48 && r.height == 40 && decrit(cam->format()) == "YUY2 48x40 100.00", "puis 48 × 40, et son format le dit");
    cam->close();
    cam.reset();
    bilan("changement");
}

// --- refus ------------------------------------------------------------------------------------------------------------------------

void partieRefus(const std::string& cas)
{
    CameraFausse c = camera(L"Rétive", {Natif{fcc("YUY2"), 320, 240, 30, 1, true}});
    if (cas == "acces") c.activation = static_cast<Hr>(0x80070005u);
    if (cas == "prise") c.activation = static_cast<Hr>(0xC00D3704u);
    if (cas == "lecteur") c.lecteur = kFail;
    if (cas == "aucunformat") c.natifs.clear();
    if (cas == "inconvertible") c.natifs = {Natif{fcc("H264"), 1920, 1080, 30, 1, false}, Natif{fcc("HEVC"), 1280, 720, 30, 1, false}};
    if (cas == "demarrage") g_startup = static_cast<Hr>(0xC00D36B0u);
    g_cameras = {c};
    std::printf("%s\n", essaie("", 0, 0, 0).c_str());
    bilan("refus " + cas);
}

std::string touche(const std::string& nom);

// --- sans Media Foundation ----------------------------------------------------------------------------------------------------------

void partieSansMf()
{
    g_sansMf = true;
    try {
        fl::vid::listCameras();
        check(false, "sans Media Foundation, un refus");
    } catch (const Failure& e) {
        std::printf("sansmf : %s\n", e.what());
        check(std::string(e.what()) == "Media Foundation est absent de ce Windows (une édition N sans le « Media Feature Pack ») : la caméra et les vidéos en ont besoin",
              e.what());
    }
    check(essaie("", 0, 0, 0).rfind("refus : Media Foundation est absent", 0) == 0, "ni caméra");
    try {
        fl::vid::openVideo(touche("clip.mp4"));
        check(false, "ni vidéo");
    } catch (const Failure& e) {
        check(std::string(e.what()).rfind("Media Foundation est absent", 0) == 0, e.what());
    }
    bilan("sansmf");
}

// --- les vidéos que Windows lit -------------------------------------------------------------------------------------------------------

std::string touche(const std::string& nom)
{
    const std::string p = g_dossier + "/" + nom;
    std::ofstream(p) << "faux";
    return p;
}

void partieFichier()
{
    g_videos["clip.mp4"] = VideoFausse{fcc("H264"), 64, 48, 25, 50};
    g_videos["autre.avi"] = VideoFausse{fcc("FMP4"), 32, 32, 30, 12};
    g_videos["abime.mp4"] = VideoFausse{fcc("H264"), 16, 16, 25, 20, 3};
    g_videos["refuse.wmv"] = VideoFausse{fcc("WMV3"), 16, 16, 25, 20, -1, static_cast<Hr>(0xC00D5212u)};
    const std::string clip = touche("clip.mp4");
    {
        auto v = fl::vid::openVideo(clip);
        char info[128];
        std::snprintf(info, sizeof info, "%d %d %.2f %lld %.2f %s", v->width(), v->height(), v->fps(), (long long)v->frames(), v->duration(),
                      v->codec().c_str());
        std::printf("clip : %s\n", info);
        check(std::string(info) == "64 48 25.00 50 2.00 H264", std::string("ce que Windows en dit : ") + info);
        Raster r;
        std::int64_t number = -1;
        long k = -1, suite = 0;
        bool justes = true;
        while (v->read(-1, r, number)) {
            justes = justes && conforme(r, k) && k == number && number == suite;
            ++suite;
        }
        check(justes && suite == 50, "les 50 images, dans l'ordre, chacune à sa place (" + std::to_string(suite) + ")");
        check(v->read(37, r, number) && number == 37 && conforme(r, k) && k == 37, "l'image 37, depuis l'image clé 30");
        check(v->read(5, r, number) && number == 5 && conforme(r, k) && k == 5, "puis l'image 5, en arrière");
        check(v->read(-1, r, number) && number == 6, "puis la suivante");
        check(!v->read(50, r, number), "au-delà de la fin : rien");
        v->close();
        try {
            v->read(0, r, number);
            check(false, "fermée, elle le dit");
        } catch (const Failure& e) {
            check(std::string(e.what()) == "la vidéo « " + clip + " » est fermée", e.what());
        }
    }
    bilan("clip");
    // Un AVI en MJPEG : lu par Filaire, sans Media Foundation ; un AVI d'un autre codec : par Media Foundation.
    const std::string mjpeg = g_dossier + "/mjpeg.avi";
    {
        auto w = fl::vid::createVideo(mjpeg, 10, 80);
        w->add(fl::img::blank(16, 16, 0xFF336699u));
        w->close();
    }
    g_ouvertes.clear();
    {
        auto v = fl::vid::openVideo(mjpeg);
        check(v->codec() == "MJPG" && v->frames() == 1, "l'AVI en MJPEG, lu par Filaire");
    }
    check(g_ouvertes.empty(), "sans Media Foundation");
    {
        // Un AVI à l'en-tête valide, mais en MPEG-4 : Filaire ne le lit pas, Windows oui.
        std::vector<std::uint8_t> avi(std::istreambuf_iterator<char>(std::ifstream(mjpeg, std::ios::binary).rdbuf()), {});
        const auto at = std::search(avi.begin() + 160, avi.end(), std::begin("MJPG"), std::begin("MJPG") + 4);
        if (at != avi.end()) std::memcpy(&*at, "FMP4", 4);
        std::ofstream(g_dossier + "/autre.avi", std::ios::binary).write(reinterpret_cast<const char*>(avi.data()), std::streamsize(avi.size()));
        auto v = fl::vid::openVideo(g_dossier + "/autre.avi");
        check(v->codec() == "FMP4" && v->width() == 32 && v->frames() == 12, "un AVI d'un autre codec, lu par Windows : " + v->codec());
    }
    bilan("avi");
    // Les refus.
    const auto refus = [](const std::string& p) {
        try {
            auto v = fl::vid::openVideo(p);
            Raster r;
            std::int64_t number = 0;
            while (v->read(-1, r, number)) {
            }
            return std::string("lue");
        } catch (const FileFailure& e) {
            return std::string("fichier : ") + e.what();
        } catch (const Failure& e) {
            return std::string(e.what());
        }
    };
    const std::string absent = g_dossier + "/absent.mp4", inconnu = touche("inconnu.xyz"), abime = touche("abime.mp4"), wmv = touche("refuse.wmv");
    std::printf("%s\n%s\n%s\n%s\n", refus(absent).c_str(), refus(inconnu).c_str(), refus(abime).c_str(), refus(wmv).c_str());
    check(refus(absent) == "fichier : impossible d'ouvrir la vidéo « " + absent + " » : No such file or directory", "absente");
    check(refus(inconnu) == "la vidéo « " + inconnu + " » ne se lit pas : Windows ne connaît pas ce format de fichier", "d'un format inconnu");
    check(refus(abime) == "la vidéo « " + abime + " » est illisible : erreur 0xC00D36D4", "abîmée en route");
    check(refus(wmv) == "la vidéo « " + wmv + " » ne se lit pas : Windows n'a pas de décodeur pour ce codec", "sans décodeur");
    bilan("refus de vidéo");
}

}  // namespace

int main(int argc, char** argv)
{
    char modele[] = "/tmp/banc_mf_XXXXXX";
    if (!::mkdtemp(modele)) return 2;
    g_dossier = modele;
    const std::string partie = argc > 1 ? argv[1] : "tout";
    const bool tout = partie == "tout";
    if (partie == "sansmf") partieSansMf();
    if (partie == "liste" || tout) partieListe();
    if (partie == "choix") partieChoix(argv[2], std::atoi(argv[3]), std::atoi(argv[4]), std::atof(argv[5]));
    if (partie == "images") partieImages(argv[2], std::atoi(argv[3]));
    if (tout)
        for (const char* m : {"2d", "2dinverse", "contigu", "contiguinverse", "sanspas"}) partieImages(m, std::string(m) == "sanspas" ? 0 : 12);
    if (partie == "cadence" || tout) partieCadence();
    if (partie == "panne") partiePanne(argv[2]);
    if (tout)
        for (const char* c : {"drapeau", "debranchee", "preemptee", "autre", "fin"}) partiePanne(c);
    if (partie == "battements" || tout) partieBattements();
    if (partie == "changement" || tout) partieChangement();
    if (partie == "refus") partieRefus(argv[2]);
    if (tout)
        for (const char* c : {"acces", "prise", "lecteur", "aucunformat", "inconvertible", "demarrage"}) partieRefus(c);
    if (partie == "fichier" || tout) partieFichier();
    std::filesystem::remove_all(modele);
    std::printf("%s (%d contrôles)\n", g_echec ? "ÉCHEC" : "ok", g_checks);
    return g_echec ? 1 : 0;
}
