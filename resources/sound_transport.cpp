// sound_transport.cpp — le micro et la sortie d'un programme (Filaire 0.52). Voir sound_transport.h.
//
// Sous Linux : ALSA, cherché à la demande (libasound.so.2, par dlopen : rien à lier ni à installer pour compiler) ; le
// périphérique « default » est celui du système (PipeWire ou PulseAudio quand ils sont là), qui convertit la fréquence
// et les voies.
// Sous Windows : WASAPI en mode partagé, par COM (ole32.dll cherché à la demande) ; ses interfaces sont déclarées ici,
// dans l'ordre de leurs méthodes, sans les en-têtes du SDK. Windows mélange tous les sons à un format à lui (le « mix
// format », souvent 48 000 Hz en flottants stéréo) : le son y est rééchantillonné avant de partir, et ce qu'on enregistre
// l'est à la fréquence demandée. Chaque enregistrement, chaque son joué a son fil, où COM est ouvert pour lui.
// Ailleurs : pas de périphérique (Unsupported).
//
// Un son joué sans attendre continue sur son fil ; un autre le remplace, « Arrêter le son » l'arrête, et la fin du
// programme aussi.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "sound_transport.h"

// Windows d'abord : un essai de la branche Windows sous Linux définit _WIN32, et __linux__ le reste.
#if defined(_WIN32)
#define FL_SND_WASAPI 1
#elif defined(__linux__)
#define FL_SND_ALSA 1
#endif

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#if defined(FL_SND_WASAPI)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <cwchar>
#elif defined(FL_SND_ALSA)
#include <dlfcn.h>
#endif

namespace fl::snd {

namespace {

[[noreturn]] void fail(const std::string& what) { throw Failure(what); }

std::string lower(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

bool digits(const std::string& s)
{
    if (s.empty() || s.size() > 6) return false;
    for (char c : s)
        if (c < '0' || c > '9') return false;
    return true;
}

// Le périphérique que désigne which dans une liste : son rang, −1 pour celui du système (which vide), −2 si rien ne
// lui ressemble. Un numéro est un rang ; sinon le nom exact, puis une partie du nom, sans la casse des lettres sans
// accent.
int pick(const std::vector<std::string>& names, const std::string& which, const char* kind)
{
    if (which.empty()) return -1;
    if (digits(which)) {
        const long k = std::strtol(which.c_str(), nullptr, 10);
        if (k >= static_cast<long>(names.size()))
            fail(std::string("il n'y a pas ") + (kind[0] == 'e' ? "d'" : "de ") + kind + " numéro " + which + " : " +
                 (names.empty()       ? std::string("aucune n'est branchée")
                  : names.size() == 1 ? std::string("le seul numéro est 0")
                                      : "les numéros vont de 0 à " + std::to_string(names.size() - 1)));
        return static_cast<int>(k);
    }
    for (std::size_t i = 0; i < names.size(); ++i)
        if (names[i] == which) return static_cast<int>(i);
    const std::string w = lower(which);
    for (std::size_t i = 0; i < names.size(); ++i)
        if (lower(names[i]).find(w) != std::string::npos) return static_cast<int>(i);
    return -2;
}

std::string listed(const std::vector<std::string>& names)
{
    std::string s;
    for (const std::string& n : names) s += (s.empty() ? "« " : ", « ") + n + " »";
    return s.empty() ? std::string("aucune") : s;
}

float clamp1(float x) { return x == x ? (std::max)(-1.0f, (std::min)(1.0f, x)) : 0.0f; }

std::int64_t framesFor(double seconds, std::int32_t rate)
{
    const double n = std::nearbyint(seconds * rate);
    return n > 4e18 ? std::int64_t(1) << 62 : static_cast<std::int64_t>(n);
}

// Le son joué sans attendre : son fil, et ce qui l'arrête. Une erreur sur son fil (une sortie débranchée) attend
// d'être dite au prochain son joué ou arrêté.
struct Background {
    std::mutex m;
    std::thread thread;
    std::shared_ptr<std::atomic<bool>> stop;
    std::shared_ptr<std::atomic<bool>> active;
    std::string error;

    // Arrête le son qui joue, et attend son fil.
    void halt()
    {
        std::thread t;
        {
            std::lock_guard<std::mutex> lock(m);
            if (stop) *stop = true;
            t = std::move(thread);
        }
        if (t.joinable()) t.join();
    }
    // La fin du programme arrête le son.
    ~Background() { halt(); }
};

Background& background()
{
    static Background b;
    return b;
}

// Le message d'une erreur restée sur le fil d'un son joué sans attendre, effacé une fois dit.
void raiseBackgroundError()
{
    std::string e;
    {
        std::lock_guard<std::mutex> lock(background().m);
        e.swap(background().error);
    }
    if (!e.empty()) fail("le son joué sans attendre s'est interrompu : " + e);
}

#if defined(FL_SND_ALSA) || defined(FL_SND_WASAPI)
// Lance un son sans attendre : start ouvre la sortie sur le fil (et lève l'erreur s'il ne peut pas), puis rend la
// fonction qui joue jusqu'au bout ou jusqu'à l'arrêt. play() ne rend la main qu'une fois la sortie ouverte.
using Player = std::function<void(const std::atomic<bool>& stop)>;
void startBackground(std::function<Player()> open)
{
    background().halt();
    auto stop = std::make_shared<std::atomic<bool>>(false);
    auto active = std::make_shared<std::atomic<bool>>(true);
    auto opened = std::make_shared<std::promise<void>>();
    std::future<void> ready = opened->get_future();
    std::thread t([stop, active, opened, open] {
        Player run;
        try {
            run = open();
            opened->set_value();
        } catch (...) {
            *active = false;
            opened->set_exception(std::current_exception());
            return;
        }
        try {
            run(*stop);
        } catch (const std::exception& e) {
            std::lock_guard<std::mutex> lock(background().m);
            background().error = e.what();
        }
        *active = false;
    });
    try {
        ready.get();
    } catch (...) {
        t.join();
        throw;
    }
    std::lock_guard<std::mutex> lock(background().m);
    background().thread = std::move(t);
    background().stop = stop;
    background().active = active;
}
#endif

}  // namespace

#if defined(FL_SND_ALSA)
// ------------------------------------------------------------------------------------------------------------------
// Linux : ALSA, cherché à la demande
// ------------------------------------------------------------------------------------------------------------------

namespace {

// Les constantes de l'ABI d'ALSA (asoundlib.h), stables depuis toujours.
constexpr int kPlayback = 0, kCapture = 1;
constexpr int kInterleaved = 3;   // SND_PCM_ACCESS_RW_INTERLEAVED
constexpr int kS16 = 2, kFloat = 14;   // SND_PCM_FORMAT_S16_LE, SND_PCM_FORMAT_FLOAT_LE
constexpr unsigned kLatency = 100000;   // 100 ms de tampon

using ErrorHandler = void (*)(const char*, int, const char*, int, const char*, ...);

// Un échantillon flottant, écrêté à la pleine échelle, en entier de 16 bits.
std::int16_t toPcm16(float x)
{
    if (!(x == x)) return 0;
    const double v = std::nearbyint(static_cast<double>(x) * 32768.0);
    return static_cast<std::int16_t>((std::max)(-32768.0, (std::min)(32767.0, v)));
}

struct Alsa {
    int (*open)(void**, const char*, int, int) = nullptr;
    int (*close)(void*) = nullptr;
    int (*setParams)(void*, int, int, unsigned, unsigned, int, unsigned) = nullptr;
    long (*writei)(void*, const void*, unsigned long) = nullptr;
    long (*readi)(void*, void*, unsigned long) = nullptr;
    int (*recover)(void*, int, int) = nullptr;
    int (*drain)(void*) = nullptr;
    int (*drop)(void*) = nullptr;
    const char* (*strerror)(int) = nullptr;
    int (*hint)(int, const char*, void***) = nullptr;
    char* (*getHint)(const void*, const char*) = nullptr;
    int (*freeHint)(void**) = nullptr;
    int (*setErrorHandler)(ErrorHandler) = nullptr;
};

// ALSA écrit ses ennuis sur la sortie d'erreur (« cannot find card '0' ») : Filaire les dit lui-même, en français.
void quiet(const char*, int, const char*, int, const char*, ...) {}

template <class F>
void bind(void* lib, F& f, const char* name)
{
    void* const p = dlsym(lib, name);
    static_assert(sizeof f == sizeof p, "pointeur de fonction et pointeur d'objet de tailles différentes");
    std::memcpy(&f, &p, sizeof f);
}

// libasound.so.2, cherché une fois pour toutes ; jamais rendu.
const Alsa& alsa()
{
    static const Alsa* const a = [] {
        void* lib = dlopen("libasound.so.2", RTLD_NOW | RTLD_LOCAL);
        if (!lib) return static_cast<const Alsa*>(nullptr);
        Alsa* r = new Alsa;
        bind(lib, r->open, "snd_pcm_open");
        bind(lib, r->close, "snd_pcm_close");
        bind(lib, r->setParams, "snd_pcm_set_params");
        bind(lib, r->writei, "snd_pcm_writei");
        bind(lib, r->readi, "snd_pcm_readi");
        bind(lib, r->recover, "snd_pcm_recover");
        bind(lib, r->drain, "snd_pcm_drain");
        bind(lib, r->drop, "snd_pcm_drop");
        bind(lib, r->strerror, "snd_strerror");
        bind(lib, r->hint, "snd_device_name_hint");
        bind(lib, r->getHint, "snd_device_name_get_hint");
        bind(lib, r->freeHint, "snd_device_name_free_hint");
        bind(lib, r->setErrorHandler, "snd_lib_error_set_handler");
        if (r->setErrorHandler) r->setErrorHandler(quiet);
        return static_cast<const Alsa*>(r);
    }();
    if (!a) throw Unsupported("ALSA est absent de ce système (libasound.so.2, du paquet libasound2) : le micro et la sortie en ont besoin");
    if (!a->open || !a->close || !a->setParams || !a->writei || !a->readi || !a->recover || !a->drain || !a->drop || !a->strerror || !a->hint ||
        !a->getHint || !a->freeHint)
        throw Unsupported("la bibliothèque ALSA de ce système (libasound.so.2) est incomplète");
    return *a;
}

std::string alsaError(int err)
{
    const char* s = alsa().strerror(err);
    return s ? s : "erreur " + std::to_string(err);
}

// Les périphériques PCM qu'ALSA annonce : leur nom, et s'ils enregistrent (IOID « Input »), jouent (« Output ») ou les
// deux (pas d'IOID).
Devices alsaDevices()
{
    const Alsa& a = alsa();
    Devices d;
    void** hints = nullptr;
    if (a.hint(-1, "pcm", &hints) < 0 || !hints) return d;
    for (void** h = hints; *h; ++h) {
        char* name = a.getHint(*h, "NAME");
        char* io = a.getHint(*h, "IOID");
        if (name) {
            const std::string n = name;
            const std::string dir = io ? io : "";
            if (dir.empty() || dir == "Input") d.inputs.push_back(n);
            if (dir.empty() || dir == "Output") d.outputs.push_back(n);
        }
        std::free(name);
        std::free(io);
    }
    a.freeHint(hints);
    return d;
}

// Le nom ALSA que désigne which : « default » pour celui du système ; sinon pris dans la liste, ou tel quel (un nom
// ALSA que la liste ne donne pas : « hw:1,0 », « plughw:CARD=USB »).
std::string alsaName(const std::string& which, bool input)
{
    if (which.empty()) return "default";
    const Devices d = alsaDevices();
    const std::vector<std::string>& names = input ? d.inputs : d.outputs;
    const int k = pick(names, which, input ? "entrée" : "sortie");
    return k >= 0 ? names[static_cast<std::size_t>(k)] : which;
}

// Un périphérique PCM ouvert, rendu à sa destruction.
class Pcm {
public:
    Pcm(const std::string& name, bool input, std::int32_t rate, std::int32_t channels) : name_(name), input_(input)
    {
        const Alsa& a = alsa();
        const int err = a.open(&h_, name.c_str(), input ? kCapture : kPlayback, 0);
        if (err < 0) {
            h_ = nullptr;
            const std::string what = std::string(input ? "l'entrée" : "la sortie") + " « " + name + " »";
            if (err == -ENOENT || err == -ENODEV || err == -ENXIO) {
                if (name == "default") fail(std::string(input ? "aucun micro" : "aucune sortie audio") + " : ALSA n'ouvre pas « default » (aucune carte son ?)");
                const Devices d = alsaDevices();
                fail(what + " n'existe pas ; ALSA connaît : " + listed(input ? d.inputs : d.outputs));
            }
            if (err == -EBUSY) fail(what + " est prise par un autre programme");
            if (err == -EACCES || err == -EPERM)
                fail("accès refusé à " + what + " : l'utilisateur doit être du groupe « audio » (sudo usermod -aG audio $USER, puis une nouvelle session)");
            fail(what + " ne s'ouvre pas : " + alsaError(err));
        }
        // Des flottants d'abord ; sinon des entiers de 16 bits, que tout périphérique accepte.
        format_ = kFloat;
        int r = a.setParams(h_, kFloat, kInterleaved, static_cast<unsigned>(channels), static_cast<unsigned>(rate), 1, kLatency);
        if (r < 0) {
            format_ = kS16;
            r = a.setParams(h_, kS16, kInterleaved, static_cast<unsigned>(channels), static_cast<unsigned>(rate), 1, kLatency);
        }
        if (r < 0) {
            const std::string why = alsaError(r);
            a.close(h_);
            h_ = nullptr;
            fail(std::string(input ? "l'entrée" : "la sortie") + " « " + name + " » refuse " + std::to_string(rate) + " Hz sur " + std::to_string(channels) +
                 (channels > 1 ? " voies : " : " voie : ") + why);
        }
    }
    Pcm(const Pcm&) = delete;
    Pcm& operator=(const Pcm&) = delete;
    ~Pcm()
    {
        if (h_) alsa().close(h_);
    }
    void* handle() const { return h_; }
    bool floats() const { return format_ == kFloat; }
    // Après une erreur d'écriture ou de lecture : un débordement (EPIPE), une suspension (ESTRPIPE), une interruption
    // (EINTR) se rattrapent ; le reste est dit.
    void recover(long err)
    {
        const int r = alsa().recover(h_, static_cast<int>(err), 1);
        if (r < 0) {
            const std::string what = std::string(input_ ? "l'entrée" : "la sortie") + " « " + name_ + " »";
            if (err == -ENODEV || r == -ENODEV) fail(what + " ne répond plus : débranchée ?");
            fail(what + " ne répond plus : " + alsaError(static_cast<int>(err)));
        }
    }
    // Mille essais de suite sans rien prendre ni donner.
    [[noreturn]] void stalled() const { fail(std::string(input_ ? "l'entrée" : "la sortie") + " « " + name_ + " » ne répond plus : bloquée ?"); }

private:
    void* h_ = nullptr;
    std::string name_;
    bool input_;
    int format_ = kFloat;
};

// Écrit tout le son, sauf arrêt : alors le reste est jeté (drop) ; sinon ALSA joue ce qu'il garde (drain).
void alsaWrite(Pcm& pcm, const Clip& c, const std::atomic<bool>* stop)
{
    const Alsa& a = alsa();
    const std::int64_t total = c.frames();
    const std::size_t ch = static_cast<std::size_t>(c.channels);
    std::vector<float> f;
    std::vector<std::int16_t> s;
    std::int64_t done = 0;
    const std::int64_t chunk = 1024;
    // L'arrêt demandé : ALSA jette ce qu'il garde encore.
    const auto halted = [&] {
        if (stop && *stop) {
            a.drop(pcm.handle());
            return true;
        }
        return false;
    };
    while (done < total) {
        if (halted()) return;
        const std::int64_t n = (std::min)(chunk, total - done);
        const float* in = &c.samples[static_cast<std::size_t>(done) * ch];
        const std::size_t count = static_cast<std::size_t>(n) * ch;
        const void* data;
        if (pcm.floats()) {
            f.assign(in, in + count);
            for (float& x : f) x = clamp1(x);
            data = f.data();
        } else {
            s.resize(count);
            for (std::size_t i = 0; i < count; ++i) s[i] = toPcm16(in[i]);
            data = s.data();
        }
        std::int64_t sent = 0;
        int idle = 0;
        while (sent < n) {
            const std::size_t offset = static_cast<std::size_t>(sent) * ch * (pcm.floats() ? sizeof(float) : sizeof(std::int16_t));
            const long w = a.writei(pcm.handle(), static_cast<const std::uint8_t*>(data) + offset, static_cast<unsigned long>(n - sent));
            if (w < 0) {
                pcm.recover(w);
                if (++idle > 1000) pcm.stalled();
                continue;
            }
            idle = w == 0 ? idle + 1 : 0;
            if (idle > 1000) pcm.stalled();
            sent += w;
            if (halted()) return;
        }
        done += n;
    }
    a.drain(pcm.handle());
}

Clip alsaRecord(const std::string& which, double seconds, std::int32_t rate, std::int32_t channels)
{
    const std::int64_t total = framesFor(seconds, rate);
    checkSize(total, channels);
    Pcm pcm(alsaName(which, true), true, rate, channels);
    const Alsa& a = alsa();
    Clip c;
    c.rate = rate;
    c.channels = channels;
    c.samples.assign(static_cast<std::size_t>(total) * static_cast<std::size_t>(channels), 0.0f);
    std::vector<std::int16_t> s;
    std::int64_t got = 0;
    int idle = 0;
    while (got < total) {
        const std::int64_t n = (std::min<std::int64_t>)(1024, total - got);
        float* out = &c.samples[static_cast<std::size_t>(got) * static_cast<std::size_t>(channels)];
        long r;
        if (pcm.floats()) {
            r = a.readi(pcm.handle(), out, static_cast<unsigned long>(n));
        } else {
            s.resize(static_cast<std::size_t>(n) * static_cast<std::size_t>(channels));
            r = a.readi(pcm.handle(), s.data(), static_cast<unsigned long>(n));
            for (long i = 0; i < r * channels; ++i) out[i] = static_cast<float>(s[static_cast<std::size_t>(i)] / 32768.0);
        }
        if (r < 0) {
            pcm.recover(r);
            if (++idle > 1000) pcm.stalled();
            continue;
        }
        idle = r == 0 ? idle + 1 : 0;
        if (idle > 1000) pcm.stalled();
        got += r;
    }
    return c;
}

}  // namespace

Devices listDevices() { return alsaDevices(); }

Clip record(const std::string& which, double seconds, double rate, std::int64_t channels)
{
    return alsaRecord(which, seconds, checkRate(rate), checkChannels(channels));
}

void play(const Clip& clip, const std::string& which, bool wait)
{
    checkRate(clip.rate);
    checkChannels(clip.channels);
    raiseBackgroundError();
    const std::string name = alsaName(which, false);
    if (wait) {
        background().halt();
        Pcm pcm(name, false, clip.rate, clip.channels);
        alsaWrite(pcm, clip, nullptr);
        return;
    }
    // Sans attendre : la sortie s'ouvre ici, et le son part sur son fil.
    auto shared = std::make_shared<Clip>(clip);
    startBackground([name, shared]() -> Player {
        auto pcm = std::make_shared<Pcm>(name, false, shared->rate, shared->channels);
        return [pcm, shared](const std::atomic<bool>& stop) { alsaWrite(*pcm, *shared, &stop); };
    });
}

#elif defined(FL_SND_WASAPI)
// ------------------------------------------------------------------------------------------------------------------
// Windows : WASAPI, en mode partagé
// ------------------------------------------------------------------------------------------------------------------

// Les types de COM, tels que Windows les passe : un HRESULT, un DWORD, un ULONG ont 32 bits.
using Hr = std::int32_t;

struct Guid {
    std::uint32_t d1;
    std::uint16_t d2, d3;
    std::uint8_t d4[8];
};

struct PropertyKey {
    Guid fmtid;
    std::uint32_t pid;
};

// Un PROPVARIANT : 16 octets en 32 bits, 24 en 64 bits ; une chaîne (VT_LPWSTR) dans son union.
struct PropVariant {
    std::uint16_t vt = 0, r1 = 0, r2 = 0, r3 = 0;
    union {
        wchar_t* str;
        std::int64_t hVal;
        struct {
            void* a;
            void* b;
        } pad;
    } v{};
};
constexpr std::uint16_t kVtString = 31;   // VT_LPWSTR

// Les GUID (mmdeviceapi.h, audioclient.h, functiondiscoverykeys_devpkey.h, ksmedia.h).
constexpr Guid kEnumeratorClass = {0xbcde0395, 0xe52f, 0x467c, {0x8e, 0x3d, 0xc4, 0x57, 0x92, 0x91, 0x69, 0x2e}};
constexpr Guid kIidEnumerator = {0xa95664d2, 0x9614, 0x4f35, {0xa7, 0x46, 0xde, 0x8d, 0xb6, 0x36, 0x17, 0xe6}};
constexpr Guid kIidAudioClient = {0x1cb9ad4c, 0xdbfa, 0x4c32, {0xb1, 0x78, 0xc2, 0xf5, 0x68, 0xa7, 0x03, 0xb2}};
constexpr Guid kIidRenderClient = {0xf294acfc, 0x3146, 0x4483, {0xa7, 0xbf, 0xad, 0xdc, 0xa7, 0xc2, 0x60, 0xe2}};
constexpr Guid kIidCaptureClient = {0xc8adbd64, 0xe71e, 0x48a0, {0xa4, 0xde, 0x18, 0x5c, 0x39, 0x5c, 0xd3, 0x17}};
constexpr PropertyKey kFriendlyName = {{0xa45c254e, 0xdf1c, 0x4efd, {0x80, 0x20, 0x67, 0xd1, 0x46, 0xa8, 0x50, 0xe0}}, 14};

constexpr int kRender = 0, kCaptureFlow = 1;   // EDataFlow : eRender, eCapture
constexpr int kConsole = 0;                    // ERole : eConsole
constexpr std::uint32_t kActive = 0x1;          // DEVICE_STATE_ACTIVE
constexpr std::uint32_t kClsctxAll = 0x17;      // CLSCTX_ALL
constexpr std::uint32_t kStgmRead = 0;
constexpr int kShared = 0;                      // AUDCLNT_SHAREMODE_SHARED
constexpr std::uint32_t kSilent = 0x2;          // AUDCLNT_BUFFERFLAGS_SILENT
constexpr std::int64_t kBufferTime = 2000000;   // 200 ms, en centaines de nanosecondes

// Les interfaces, méthode par méthode dans l'ordre de leur table (mmdeviceapi.idl, propsys.idl, audioclient.idl).
// Elles restent hors de l'espace anonyme : le compilateur y verrait que rien, dans ce fichier, ne les réalise, et g++ -O2
// remplacerait leurs appels par celui d'une méthode qui n'existe pas (__cxa_pure_virtual) : le programme s'arrête au premier.
struct Unknown {
    virtual Hr __stdcall QueryInterface(const Guid& iid, void** out) = 0;
    virtual std::uint32_t __stdcall AddRef() = 0;
    virtual std::uint32_t __stdcall Release() = 0;
};

struct PropertyStore : Unknown {
    virtual Hr __stdcall GetCount(std::uint32_t*) = 0;
    virtual Hr __stdcall GetAt(std::uint32_t, PropertyKey*) = 0;
    virtual Hr __stdcall GetValue(const PropertyKey&, PropVariant*) = 0;
    virtual Hr __stdcall SetValue(const PropertyKey&, const PropVariant&) = 0;
    virtual Hr __stdcall Commit() = 0;
};

struct Device : Unknown {
    virtual Hr __stdcall Activate(const Guid& iid, std::uint32_t context, PropVariant* params, void** out) = 0;
    virtual Hr __stdcall OpenPropertyStore(std::uint32_t access, PropertyStore** out) = 0;
    virtual Hr __stdcall GetId(wchar_t** id) = 0;
    virtual Hr __stdcall GetState(std::uint32_t* state) = 0;
};

struct DeviceCollection : Unknown {
    virtual Hr __stdcall GetCount(std::uint32_t*) = 0;
    virtual Hr __stdcall Item(std::uint32_t, Device**) = 0;
};

struct Enumerator : Unknown {
    virtual Hr __stdcall EnumAudioEndpoints(int flow, std::uint32_t mask, DeviceCollection** out) = 0;
    virtual Hr __stdcall GetDefaultAudioEndpoint(int flow, int role, Device** out) = 0;
    virtual Hr __stdcall GetDevice(const wchar_t* id, Device** out) = 0;
    virtual Hr __stdcall RegisterEndpointNotificationCallback(void*) = 0;
    virtual Hr __stdcall UnregisterEndpointNotificationCallback(void*) = 0;
};

struct AudioClient : Unknown {
    virtual Hr __stdcall Initialize(int mode, std::uint32_t flags, std::int64_t buffer, std::int64_t period, const void* format, const Guid* session) = 0;
    virtual Hr __stdcall GetBufferSize(std::uint32_t*) = 0;
    virtual Hr __stdcall GetStreamLatency(std::int64_t*) = 0;
    virtual Hr __stdcall GetCurrentPadding(std::uint32_t*) = 0;
    virtual Hr __stdcall IsFormatSupported(int, const void*, void**) = 0;
    virtual Hr __stdcall GetMixFormat(void** format) = 0;
    virtual Hr __stdcall GetDevicePeriod(std::int64_t*, std::int64_t*) = 0;
    virtual Hr __stdcall Start() = 0;
    virtual Hr __stdcall Stop() = 0;
    virtual Hr __stdcall Reset() = 0;
    virtual Hr __stdcall SetEventHandle(void*) = 0;
    virtual Hr __stdcall GetService(const Guid& iid, void** out) = 0;
};

struct RenderClient : Unknown {
    virtual Hr __stdcall GetBuffer(std::uint32_t frames, std::uint8_t** data) = 0;
    virtual Hr __stdcall ReleaseBuffer(std::uint32_t frames, std::uint32_t flags) = 0;
};

struct CaptureClient : Unknown {
    virtual Hr __stdcall GetBuffer(std::uint8_t** data, std::uint32_t* frames, std::uint32_t* flags, std::uint64_t* position, std::uint64_t* qpc) = 0;
    virtual Hr __stdcall ReleaseBuffer(std::uint32_t frames) = 0;
    virtual Hr __stdcall GetNextPacketSize(std::uint32_t* frames) = 0;
};

namespace {

inline bool ok(Hr h) { return h >= 0; }

// Un pointeur COM, rendu à sa destruction.
template <class T>
class Com {
public:
    Com() = default;
    Com(const Com&) = delete;
    Com& operator=(const Com&) = delete;
    ~Com() { reset(); }
    T** put()
    {
        reset();
        return &p_;
    }
    void reset()
    {
        if (p_) p_->Release();
        p_ = nullptr;
    }
    T* get() const { return p_; }
    T* operator->() const { return p_; }
    explicit operator bool() const { return p_ != nullptr; }

private:
    T* p_ = nullptr;
};

std::string narrow(const wchar_t* w)
{
    if (!w || !*w) return std::string();
    const int len = static_cast<int>(std::wcslen(w));
    const int n = WideCharToMultiByte(CP_UTF8, 0, w, len, nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<std::size_t>(n > 0 ? n : 0), '\0');
    if (n > 0) WideCharToMultiByte(CP_UTF8, 0, w, len, &s[0], n, nullptr, nullptr);
    return s;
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

// COM, cherché une fois pour toutes dans ole32.dll ; jamais rendu.
struct Api {
    Hr(__stdcall* coInit)(void*, std::uint32_t) = nullptr;
    void(__stdcall* coUninit)() = nullptr;
    Hr(__stdcall* create)(const Guid&, Unknown*, std::uint32_t, const Guid&, void**) = nullptr;
    void(__stdcall* coFree)(void*) = nullptr;
    Hr(__stdcall* clearVariant)(PropVariant*) = nullptr;
};

const Api& api()
{
    static const Api* const a = [] {
        Api* r = new Api;
        const HMODULE ole = systemLibrary(L"ole32.dll");
        r->coInit = symbol<decltype(r->coInit)>(ole, "CoInitializeEx");
        r->coUninit = symbol<decltype(r->coUninit)>(ole, "CoUninitialize");
        r->create = symbol<decltype(r->create)>(ole, "CoCreateInstance");
        r->coFree = symbol<decltype(r->coFree)>(ole, "CoTaskMemFree");
        r->clearVariant = symbol<decltype(r->clearVariant)>(ole, "PropVariantClear");
        return static_cast<const Api*>(r);
    }();
    if (!a->coInit || !a->coUninit || !a->create || !a->coFree || !a->clearVariant) fail("COM est absent de ce Windows (ole32.dll) : le son en a besoin");
    return *a;
}

std::string hex(Hr h)
{
    char b[16];
    std::snprintf(b, sizeof b, "0x%08X", static_cast<unsigned>(h));
    return b;
}

// Ce que dit un code d'erreur de WASAPI (audioclient.h, winerror.h), en clair quand on le connaît.
std::string reason(Hr h, bool input)
{
    switch (static_cast<std::uint32_t>(h)) {
        case 0x80070005u:   // E_ACCESSDENIED
            return input ? "Windows en refuse l'accès (Paramètres > Confidentialité > Microphone : autoriser les applications de bureau)" : "Windows en refuse l'accès";
        case 0x88890004u: return "débranché ?";                                       // AUDCLNT_E_DEVICE_INVALIDATED
        case 0x8889000Au: return "pris en mode exclusif par un autre programme";      // AUDCLNT_E_DEVICE_IN_USE
        case 0x88890010u: return "le service audio de Windows ne tourne pas";         // AUDCLNT_E_SERVICE_NOT_RUNNING
        case 0x88890008u: return "format refusé";                                     // AUDCLNT_E_UNSUPPORTED_FORMAT
        case 0x80070490u: return "introuvable";                                       // E_NOTFOUND
        default: return "erreur " + hex(h);
    }
}

// COM ouvert pour le fil qui l'appelle, puis refermé.
class ComScope {
public:
    ComScope() : api_(api())
    {
        const Hr h = api_.coInit(nullptr, 0x0);   // COINIT_MULTITHREADED
        open_ = ok(h);
        if (!open_) fail("COM ne s'ouvre pas sur ce fil : " + hex(h));
    }
    ComScope(const ComScope&) = delete;
    ComScope& operator=(const ComScope&) = delete;
    ~ComScope()
    {
        if (open_) api_.coUninit();
    }

private:
    const Api& api_;
    bool open_ = false;
};

// Fait f sur un fil à lui, où COM est ouvert ; son erreur revient ici.
template <class F>
auto onComThread(F f) -> decltype(f())
{
    using R = decltype(f());
    std::packaged_task<R()> task([&f] {
        ComScope com;
        return f();
    });
    std::future<R> result = task.get_future();
    std::thread t(std::move(task));
    t.join();
    return result.get();
}

// Le nom d'un périphérique, tel que Windows l'affiche.
std::string friendlyName(Device* d)
{
    Com<PropertyStore> store;
    if (!ok(d->OpenPropertyStore(kStgmRead, store.put())) || !store) return std::string();
    PropVariant v;
    std::string name;
    if (ok(store->GetValue(kFriendlyName, &v)) && v.vt == kVtString) name = narrow(v.v.str);
    api().clearVariant(&v);
    return name;
}

Com<Enumerator>& enumeratorInto(Com<Enumerator>& e)
{
    const Hr h = api().create(kEnumeratorClass, nullptr, kClsctxAll, kIidEnumerator, reinterpret_cast<void**>(e.put()));
    if (!ok(h) || !e) fail("les périphériques audio de Windows ne se listent pas : " + reason(h, false));
    return e;
}

std::vector<std::string> endpointNames(Enumerator* e, int flow)
{
    std::vector<std::string> names;
    Com<DeviceCollection> all;
    if (!ok(e->EnumAudioEndpoints(flow, kActive, all.put())) || !all) return names;
    std::uint32_t n = 0;
    all->GetCount(&n);
    for (std::uint32_t i = 0; i < n; ++i) {
        Com<Device> d;
        if (ok(all->Item(i, d.put())) && d) names.push_back(friendlyName(d.get()));
    }
    return names;
}

// Le périphérique que désigne which, ouvert dans out.
void openEndpoint(Enumerator* e, const std::string& which, bool input, Com<Device>& out)
{
    const int flow = input ? kCaptureFlow : kRender;
    const char* kind = input ? "entrée" : "sortie";
    if (which.empty()) {
        const Hr h = e->GetDefaultAudioEndpoint(flow, kConsole, out.put());
        if (!ok(h) || !out) {
            if (static_cast<std::uint32_t>(h) == 0x80070490u) fail(input ? "aucun micro n'est branché" : "aucune sortie audio n'est branchée");
            fail(std::string(input ? "le micro" : "la sortie") + " du système ne s'ouvre pas : " + reason(h, input));
        }
        return;
    }
    const std::vector<std::string> names = endpointNames(e, flow);
    const int k = pick(names, which, kind);
    if (k < 0) fail("aucune " + std::string(kind) + " ne s'appelle « " + which + " » : " + listed(names));
    Com<DeviceCollection> all;
    if (!ok(e->EnumAudioEndpoints(flow, kActive, all.put())) || !all || !ok(all->Item(static_cast<std::uint32_t>(k), out.put())) || !out)
        fail(std::string("l'") + kind + " « " + names[static_cast<std::size_t>(k)] + " » a disparu");
}

// Le format où Windows mélange les sons d'un périphérique : sa fréquence, ses voies, et ses échantillons (flottants de
// 32 bits, ou entiers de 16, 24 ou 32 bits).
struct MixFormat {
    std::uint32_t rate = 0;
    std::uint32_t channels = 0;
    std::uint32_t block = 0;   // octets par image
    std::uint32_t bytes = 0;   // octets par échantillon
    bool floats = false;
};

MixFormat readMixFormat(const std::uint8_t* f)
{
    // WAVEFORMATEX (mmeapi.h), lu octet par octet : sa disposition est serrée (pack 1).
    const auto u16 = [&](std::size_t o) { return static_cast<std::uint32_t>(f[o] | (f[o + 1] << 8)); };
    const auto u32 = [&](std::size_t o) { return u16(o) | (u16(o + 2) << 16); };
    MixFormat m;
    std::uint32_t tag = u16(0);
    m.channels = u16(2);
    m.rate = u32(4);
    m.block = u16(12);
    const std::uint32_t bits = u16(14);
    if (tag == 0xFFFE && u16(16) >= 22) tag = u16(24);   // WAVE_FORMAT_EXTENSIBLE : le format dans le sous-type
    m.bytes = m.channels ? m.block / m.channels : 0;
    m.floats = tag == 3;
    if (!(tag == 1 || tag == 3) || m.channels == 0 || m.rate == 0 || m.bytes * m.channels != m.block || (m.floats ? m.bytes != 4 : m.bytes < 2 || m.bytes > 4) ||
        bits > m.bytes * 8)
        fail("Windows mélange les sons à un format que Filaire ne connaît pas (format " + std::to_string(tag) + ", " + std::to_string(bits) + " bits)");
    return m;
}

void writeFrames(const MixFormat& m, const float* in, std::uint32_t frames, std::uint8_t* out)
{
    const std::size_t count = static_cast<std::size_t>(frames) * m.channels;
    for (std::size_t i = 0; i < count; ++i) {
        const float x = clamp1(in[i]);
        std::uint8_t* p = out + i * m.bytes;
        if (m.floats) {
            std::memcpy(p, &x, 4);
        } else {
            const double full = static_cast<double>(std::int64_t(1) << (8 * m.bytes - 1));
            const double v = (std::max)(-full, (std::min)(full - 1, std::nearbyint(static_cast<double>(x) * full)));
            const std::uint32_t u = static_cast<std::uint32_t>(static_cast<std::int64_t>(v));
            for (std::uint32_t b = 0; b < m.bytes; ++b) p[b] = static_cast<std::uint8_t>(u >> (8 * b));
        }
    }
}

void readFrames(const MixFormat& m, const std::uint8_t* in, std::uint32_t frames, std::vector<float>& out)
{
    const std::size_t count = static_cast<std::size_t>(frames) * m.channels;
    for (std::size_t i = 0; i < count; ++i) {
        const std::uint8_t* p = in + i * m.bytes;
        if (m.floats) {
            float x;
            std::memcpy(&x, p, 4);
            out.push_back(x);
        } else {
            std::uint32_t u = 0;
            for (std::uint32_t b = 0; b < m.bytes; ++b) u |= static_cast<std::uint32_t>(p[b]) << (8 * (b + 4 - m.bytes));
            const std::int64_t s = static_cast<std::int64_t>(u) - (u & 0x80000000u ? std::int64_t(1) << 32 : 0);
            out.push_back(static_cast<float>(static_cast<double>(s) / 2147483648.0));
        }
    }
}

// Un client audio prêt, sur le périphérique que désigne which : son format, son tampon.
struct Stream {
    Com<Enumerator> enumerator;
    Com<Device> device;
    Com<AudioClient> client;
    MixFormat mix;
    std::uint32_t bufferFrames = 0;
    std::string name;
    bool input = false;
};

void openStream(Stream& s, const std::string& which, bool input)
{
    s.input = input;
    enumeratorInto(s.enumerator);
    openEndpoint(s.enumerator.get(), which, input, s.device);
    s.name = friendlyName(s.device.get());
    const std::string what = std::string(input ? "l'entrée" : "la sortie") + " « " + s.name + " »";
    Hr h = s.device->Activate(kIidAudioClient, kClsctxAll, nullptr, reinterpret_cast<void**>(s.client.put()));
    if (!ok(h) || !s.client) fail(what + " ne s'ouvre pas : " + reason(h, input));
    void* format = nullptr;
    h = s.client->GetMixFormat(&format);
    if (!ok(h) || !format) fail(what + " ne dit pas son format : " + reason(h, input));
    try {
        s.mix = readMixFormat(static_cast<const std::uint8_t*>(format));
    } catch (...) {
        api().coFree(format);
        throw;
    }
    h = s.client->Initialize(kShared, 0, kBufferTime, 0, format, nullptr);
    api().coFree(format);
    if (!ok(h)) fail(what + " ne s'ouvre pas : " + reason(h, input));
    if (!ok(s.client->GetBufferSize(&s.bufferFrames)) || s.bufferFrames == 0) fail(what + " n'a pas de tampon");
}

// Joue le son, déjà au format du mélange : rend la main quand Windows l'a joué jusqu'au bout, ou dès l'arrêt.
void render(Stream& s, const Clip& c, const std::atomic<bool>* stop)
{
    const std::string what = "la sortie « " + s.name + " »";
    Com<RenderClient> out;
    Hr h = s.client->GetService(kIidRenderClient, reinterpret_cast<void**>(out.put()));
    if (!ok(h) || !out) fail(what + " ne s'ouvre pas : " + reason(h, false));
    const std::uint32_t ch = s.mix.channels;
    const std::int64_t total = c.frames();
    std::int64_t done = 0;
    const auto feed = [&]() {
        std::uint32_t padding = 0;
        Hr r = s.client->GetCurrentPadding(&padding);
        if (!ok(r)) fail(what + " ne répond plus : " + reason(r, false));
        const std::uint32_t room = s.bufferFrames > padding ? s.bufferFrames - padding : 0;
        const std::uint32_t n = static_cast<std::uint32_t>((std::min<std::int64_t>)(room, total - done));
        if (n == 0) return;
        std::uint8_t* data = nullptr;
        r = out->GetBuffer(n, &data);
        if (!ok(r) || !data) fail(what + " ne répond plus : " + reason(r, false));
        writeFrames(s.mix, &c.samples[static_cast<std::size_t>(done) * ch], n, data);
        r = out->ReleaseBuffer(n, 0);
        if (!ok(r)) fail(what + " ne répond plus : " + reason(r, false));
        done += n;
    };
    feed();
    h = s.client->Start();
    if (!ok(h)) fail(what + " ne démarre pas : " + reason(h, false));
    // La fin attendue : la durée du son, plus de quoi vider le tampon et une marge ; au-delà, la sortie est bloquée.
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(static_cast<long long>(c.seconds() * 1000) + 3000);
    bool stopped = false;
    try {
        while (true) {
            if (stop && *stop) {
                stopped = true;
                break;
            }
            if (done < total) {
                feed();
            } else {
                std::uint32_t padding = 0;
                const Hr r = s.client->GetCurrentPadding(&padding);
                if (!ok(r)) fail(what + " ne répond plus : " + reason(r, false));
                if (padding == 0) break;
            }
            if (std::chrono::steady_clock::now() > deadline) fail(what + " ne joue plus : bloquée ?");
            Sleep(10);
        }
    } catch (...) {
        s.client->Stop();
        throw;
    }
    s.client->Stop();
    if (stopped) s.client->Reset();
}

// Enregistre frames images au format du mélange.
Clip capture(Stream& s, std::int64_t frames)
{
    const std::string what = "l'entrée « " + s.name + " »";
    Com<CaptureClient> in;
    Hr h = s.client->GetService(kIidCaptureClient, reinterpret_cast<void**>(in.put()));
    if (!ok(h) || !in) fail(what + " ne s'ouvre pas : " + reason(h, true));
    checkSize(frames, static_cast<std::int32_t>(s.mix.channels));
    Clip c;
    c.rate = static_cast<std::int32_t>(s.mix.rate);
    c.channels = static_cast<std::int32_t>(s.mix.channels);
    c.samples.reserve(static_cast<std::size_t>(frames) * s.mix.channels);
    h = s.client->Start();
    if (!ok(h)) fail(what + " ne démarre pas : " + reason(h, true));
    auto last = std::chrono::steady_clock::now();
    try {
        while (c.frames() < frames) {
            std::uint32_t packet = 0;
            Hr r = in->GetNextPacketSize(&packet);
            if (!ok(r)) fail(what + " ne répond plus : " + reason(r, true));
            if (packet == 0) {
                if (std::chrono::steady_clock::now() - last > std::chrono::seconds(2)) fail(what + " ne donne plus rien depuis deux secondes");
                Sleep(5);
                continue;
            }
            std::uint8_t* data = nullptr;
            std::uint32_t got = 0, flags = 0;
            r = in->GetBuffer(&data, &got, &flags, nullptr, nullptr);
            if (!ok(r)) fail(what + " ne répond plus : " + reason(r, true));
            if ((flags & kSilent) || !data) c.samples.insert(c.samples.end(), static_cast<std::size_t>(got) * s.mix.channels, 0.0f);
            else readFrames(s.mix, data, got, c.samples);
            in->ReleaseBuffer(got);
            last = std::chrono::steady_clock::now();
        }
    } catch (...) {
        s.client->Stop();
        throw;
    }
    s.client->Stop();
    c.samples.resize(static_cast<std::size_t>(frames) * s.mix.channels);
    return c;
}

}  // namespace

Devices listDevices()
{
    return onComThread([] {
        Devices d;
        Com<Enumerator> e;
        enumeratorInto(e);
        d.inputs = endpointNames(e.get(), kCaptureFlow);
        d.outputs = endpointNames(e.get(), kRender);
        return d;
    });
}

Clip record(const std::string& which, double seconds, double rate, std::int64_t channels)
{
    const std::int32_t r = checkRate(rate);
    const std::int32_t ch = checkChannels(channels);
    const std::int64_t wanted = framesFor(seconds, r);
    checkSize(wanted, ch);
    Clip raw = onComThread([&] {
        Stream s;
        openStream(s, which, true);
        // Ce qu'il faut au format du mélange, plus une marge pour les bords du filtre.
        const std::int64_t need = static_cast<std::int64_t>(std::ceil(seconds * s.mix.rate)) + 64;
        return capture(s, need);
    });
    Clip c = resample(raw, r, ch);
    c.samples.resize(static_cast<std::size_t>(wanted) * static_cast<std::size_t>(ch), 0.0f);
    return c;
}

void play(const Clip& clip, const std::string& which, bool wait)
{
    checkRate(clip.rate);
    checkChannels(clip.channels);
    raiseBackgroundError();
    if (wait) {
        background().halt();
        onComThread([&] {
            Stream s;
            openStream(s, which, false);
            const Clip mixed = resample(clip, s.mix.rate, s.mix.channels);
            render(s, mixed, nullptr);
            return 0;
        });
        return;
    }
    auto shared = std::make_shared<Clip>(clip);
    startBackground([which, shared]() -> Player {
        // Sur le fil du son : COM ouvert pour lui jusqu'à la fin, le flux rendu avant COM (l'ordre des membres).
        struct Owned {
            ComScope com;
            Stream stream;
            Clip mixed;
        };
        auto o = std::make_shared<Owned>();
        openStream(o->stream, which, false);
        o->mixed = resample(*shared, o->stream.mix.rate, o->stream.mix.channels);
        return [o](const std::atomic<bool>& stop) { render(o->stream, o->mixed, &stop); };
    });
}

#else
// ------------------------------------------------------------------------------------------------------------------
// Ailleurs : pas de périphérique
// ------------------------------------------------------------------------------------------------------------------

Devices listDevices() { return Devices(); }

Clip record(const std::string&, double, double, std::int64_t)
{
    throw Unsupported("le micro ne s'enregistre que sous Windows et sous Linux");
}

void play(const Clip&, const std::string&, bool)
{
    throw Unsupported("le son ne se joue que sous Windows et sous Linux");
}
#endif

void stopPlayback()
{
    background().halt();
    raiseBackgroundError();
}

bool playing()
{
    std::lock_guard<std::mutex> lock(background().m);
    return background().active && *background().active;
}

}  // namespace fl::snd
