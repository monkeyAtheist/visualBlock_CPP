// faux_alsa.cpp — un faux libasound.so.2 (la famille Son, 0.52), pour essayer sound_transport.cpp sous Linux sans carte
// son : compilé en bibliothèque partagée (g++ -shared -fPIC -o <dossier>/libasound.so.2), il passe avant le vrai par
// LD_LIBRARY_PATH. Il n'a que les fonctions que Filaire cherche, aux signatures d'ALSA.
//
// Ses périphériques : « default » et « hw:CARD=Faux,DEV=0 » (entrée et sortie), « micro_usb » (entrée), « casque »
// (sortie) ; « occupe » rend EBUSY, « interdit » EACCES, tout autre nom ENOENT. Ce qu'on joue s'écrit, en brut (la
// fréquence, les voies, puis des flottants de 32 bits), dans le fichier FAUX_ALSA_SORTIE ; ce qu'on enregistre est un
// sinus de 1000 Hz d'amplitude 0,25 sur la voie 0, de 500 Hz d'amplitude 0,125 sur la voie 1, de phase continue.
//
// Les variables d'environnement règlent les scènes :
//   FAUX_ALSA_JOURNAL     chaque appel, une ligne par appel (open, set_params, writei, readi, recover, drain, drop,
//                         close, hint, free_hint, error_handler)
//   FAUX_ALSA_SANS_CARTE  « default » rend ENOENT, comme une machine sans carte son
//   FAUX_ALSA_SANS_FLOTTANT  set_params refuse les flottants (EINVAL) : Filaire passe aux entiers de 16 bits
//   FAUX_ALSA_TEMPS       le temps réel : writei et readi attendent la durée de ce qu'ils passent
//   FAUX_ALSA_PANNE=n     le n-ième writei ou readi rend EPIPE (un débordement, que snd_pcm_recover rattrape)
//   FAUX_ALSA_DEBRANCHE=n le n-ième writei ou readi rend ENODEV, que snd_pcm_recover ne rattrape pas
//
// Les fautes de qui l'appelle (un périphérique fermé deux fois, ou jamais ; une indication jamais rendue ; ALSA laissé
// écrire ses messages sur la sortie d'erreur) s'écrivent dans le journal, en lignes « FAUTE ».
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <vector>

namespace {

// Jamais détruits : le bilan se fait après tous les destructeurs du programme (un son qui joue encore, arrêté par la fin
// du programme, ferme alors son périphérique).
std::mutex& g_m = *new std::mutex;
std::set<void*>& g_ouverts = *new std::set<void*>;
std::set<void*>& g_indications = *new std::set<void*>;
bool g_gestionnaire = false;
long g_appels = 0;   // writei et readi

struct Pcm {
    std::string name;
    int stream = 0;
    int format = -1;
    unsigned channels = 0, rate = 0;
    double phase0 = 0, phase1 = 0;
    bool xrun = false;   // après un débordement, comme le vrai : tout transfert rend EPIPE jusqu'à snd_pcm_recover
};

const char* env(const char* n) { return std::getenv(n); }
long envLong(const char* n) { return env(n) ? std::atol(env(n)) : 0; }

void journal(const std::string& line)
{
    const char* p = env("FAUX_ALSA_JOURNAL");
    if (!p) return;
    std::lock_guard<std::mutex> lock(g_m);
    if (std::FILE* f = std::fopen(p, "a")) {
        std::fprintf(f, "%s\n", line.c_str());
        std::fclose(f);
    }
}

void faute(const std::string& f) { journal("FAUTE " + f); }

// Les fautes restées à la fin du programme : un périphérique jamais fermé, des indications jamais rendues, aucun
// gestionnaire de messages. Une fonction de fin de la bibliothèque (.fini_array) : elle passe après les destructeurs
// des objets statiques du programme.
__attribute__((destructor)) void bilan()
{
    if (!g_ouverts.empty()) faute(std::to_string(g_ouverts.size()) + " périphérique(s) jamais fermé(s)");
    if (!g_indications.empty()) faute("des indications jamais rendues (snd_device_name_free_hint)");
    if (g_appels > 0 && !g_gestionnaire) faute("snd_lib_error_set_handler jamais appelé : ALSA écrirait sur la sortie d'erreur");
}

// Une panne programmée : EPIPE ou ENODEV au n-ième transfert ; un débordement dure jusqu'à snd_pcm_recover.
long panne(Pcm* p)
{
    if (p->xrun) return -EPIPE;
    const long n = ++g_appels;
    if (envLong("FAUX_ALSA_PANNE") == n) {
        p->xrun = true;
        return -EPIPE;
    }
    const long d = envLong("FAUX_ALSA_DEBRANCHE");
    if (d > 0 && n >= d) return -ENODEV;
    return 0;
}

void attendre(const Pcm* p, unsigned long frames)
{
    if (env("FAUX_ALSA_TEMPS") && p->rate) std::this_thread::sleep_for(std::chrono::microseconds(static_cast<long long>(frames * 1000000.0 / p->rate)));
}

const char* const kNoms[] = {"default", "hw:CARD=Faux,DEV=0", "micro_usb", "casque", nullptr};
const char* const kDescriptions[] = {"Le périphérique du système\nFaux son", "Faux son, Faux analogique\nPériphérique direct", "Micro USB",
                                     "Casque", nullptr};
const char* const kSens[] = {nullptr, nullptr, "Input", "Output", nullptr};

}  // namespace

extern "C" {

typedef void (*snd_lib_error_handler_t)(const char*, int, const char*, int, const char*, ...);

int snd_lib_error_set_handler(snd_lib_error_handler_t h)
{
    g_gestionnaire = h != nullptr;
    journal(std::string("error_handler ") + (h ? "1" : "0"));
    return 0;
}

const char* snd_strerror(int err)
{
    if (err == -EINVAL) return "Invalid argument";
    if (err == -EPIPE) return "Broken pipe";
    if (err == -ENODEV) return "No such device";
    return std::strerror(-err);
}

int snd_pcm_open(void** out, const char* name, int stream, int mode)
{
    journal(std::string("open ") + name + " " + std::to_string(stream) + " " + std::to_string(mode));
    const std::string n = name;
    if (n == "occupe") return -EBUSY;
    if (n == "interdit") return -EACCES;
    if (n == "default" && env("FAUX_ALSA_SANS_CARTE")) return -ENOENT;
    const bool known = n == "default" || n == "hw:CARD=Faux,DEV=0" || (n == "micro_usb" && stream == 1) || (n == "casque" && stream == 0);
    if (!known) return -ENOENT;
    Pcm* p = new Pcm;
    p->name = n;
    p->stream = stream;
    std::lock_guard<std::mutex> lock(g_m);
    g_ouverts.insert(p);
    *out = p;
    return 0;
}

int snd_pcm_close(void* h)
{
    Pcm* p = static_cast<Pcm*>(h);
    {
        std::lock_guard<std::mutex> lock(g_m);
        if (!g_ouverts.erase(p)) {
            journal("FAUTE close d'un périphérique déjà fermé ou inconnu");
            return -EBADFD;
        }
    }
    journal("close " + p->name);
    delete p;
    return 0;
}

int snd_pcm_set_params(void* h, int format, int access, unsigned channels, unsigned rate, int soft_resample, unsigned latency)
{
    Pcm* p = static_cast<Pcm*>(h);
    journal("set_params " + std::to_string(format) + " " + std::to_string(access) + " " + std::to_string(channels) + " " + std::to_string(rate) + " " +
            std::to_string(soft_resample) + " " + std::to_string(latency));
    if (format == 14 && env("FAUX_ALSA_SANS_FLOTTANT")) return -EINVAL;
    if ((format != 14 && format != 2) || access != 3 || channels < 1 || channels > 8 || rate < 1000 || rate > 384000) return -EINVAL;
    p->format = format;
    p->channels = channels;
    p->rate = rate;
    // Ce qu'on joue : l'en-tête du brut, à l'ouverture d'une sortie.
    if (p->stream == 0)
        if (const char* path = env("FAUX_ALSA_SORTIE"))
            if (std::FILE* f = std::fopen(path, "wb")) {
                const std::int32_t r = static_cast<std::int32_t>(rate), c = static_cast<std::int32_t>(channels);
                std::fwrite(&r, 4, 1, f);
                std::fwrite(&c, 4, 1, f);
                std::fclose(f);
            }
    return 0;
}

long snd_pcm_writei(void* h, const void* data, unsigned long frames)
{
    Pcm* p = static_cast<Pcm*>(h);
    if (p->format < 0) faute("writei avant set_params");
    if (p->stream != 0) faute("writei sur une entrée");
    const long e = panne(p);
    journal("writei " + std::to_string(frames) + (e ? " " + std::to_string(e) : ""));
    if (e) return e;
    attendre(p, frames);
    if (const char* path = env("FAUX_ALSA_SORTIE"))
        if (std::FILE* f = std::fopen(path, "ab")) {
            const std::size_t n = frames * p->channels;
            if (p->format == 14) {
                std::fwrite(data, 4, n, f);
            } else {
                const std::int16_t* s = static_cast<const std::int16_t*>(data);
                for (std::size_t i = 0; i < n; ++i) {
                    const float x = static_cast<float>(s[i] / 32768.0);
                    std::fwrite(&x, 4, 1, f);
                }
            }
            std::fclose(f);
        }
    return static_cast<long>(frames);
}

long snd_pcm_readi(void* h, void* data, unsigned long frames)
{
    Pcm* p = static_cast<Pcm*>(h);
    if (p->format < 0) faute("readi avant set_params");
    if (p->stream != 1) faute("readi sur une sortie");
    const long e = panne(p);
    journal("readi " + std::to_string(frames) + (e ? " " + std::to_string(e) : ""));
    if (e) return e;
    attendre(p, frames);
    const double pi = 3.14159265358979323846;
    for (unsigned long k = 0; k < frames; ++k) {
        for (unsigned c = 0; c < p->channels; ++c) {
            const double v = c == 0 ? 0.25 * std::sin(p->phase0) : c == 1 ? 0.125 * std::sin(p->phase1) : 0.0;
            if (p->format == 14) static_cast<float*>(data)[k * p->channels + c] = static_cast<float>(v);
            else static_cast<std::int16_t*>(data)[k * p->channels + c] = static_cast<std::int16_t>(std::lround(v * 32767));
        }
        p->phase0 += 2 * pi * 1000 / p->rate;
        p->phase1 += 2 * pi * 500 / p->rate;
    }
    return static_cast<long>(frames);
}

int snd_pcm_recover(void* h, int err, int silent)
{
    journal("recover " + std::to_string(err) + " " + std::to_string(silent));
    if (err == -EPIPE || err == -ESTRPIPE || err == -EINTR) {
        static_cast<Pcm*>(h)->xrun = false;
        return 0;
    }
    return err;
}

int snd_pcm_drain(void* h)
{
    journal("drain " + static_cast<Pcm*>(h)->name);
    return 0;
}

int snd_pcm_drop(void* h)
{
    journal("drop " + static_cast<Pcm*>(h)->name);
    return 0;
}

int snd_device_name_hint(int card, const char* iface, void*** hints)
{
    journal("hint " + std::to_string(card) + " " + iface);
    void** list = static_cast<void**>(std::calloc(5, sizeof(void*)));
    for (int i = 0; i < 4; ++i) list[i] = reinterpret_cast<void*>(static_cast<std::intptr_t>(i + 1));
    std::lock_guard<std::mutex> lock(g_m);
    g_indications.insert(list);
    *hints = list;
    return 0;
}

char* snd_device_name_get_hint(const void* hint, const char* id)
{
    const long i = static_cast<long>(reinterpret_cast<std::intptr_t>(hint)) - 1;
    if (i < 0 || i > 3) return nullptr;
    const std::string k = id;
    const char* v = k == "NAME" ? kNoms[i] : k == "DESC" ? kDescriptions[i] : k == "IOID" ? kSens[i] : nullptr;
    return v ? strdup(v) : nullptr;   // à libérer par free(), comme le vrai
}

int snd_device_name_free_hint(void** hints)
{
    journal("free_hint");
    std::lock_guard<std::mutex> lock(g_m);
    if (!g_indications.erase(hints)) {
        journal("FAUTE free_hint d'indications inconnues");
        return -EINVAL;
    }
    std::free(hints);
    return 0;
}

}  // extern "C"
