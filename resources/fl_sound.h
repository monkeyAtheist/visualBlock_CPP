// fl_sound.h — le son des programmes générés par Filaire (famille Son, 0.52).
// En-tête seul, C++17. Le WAV et les traitements sont dans sound_codecs.cpp, le micro et la sortie dans
// sound_transport.cpp (sound_transport.h) : copiés avec lui dans build/gen, et compilés avec le programme quand un VI se
// sert d'un son.
//
// Un son est une valeur : il se copie comme un tableau, et ses copies ne partagent rien qui change. Ses échantillons ne
// sont jamais modifiés en place (chaque bloc en produit de nouveaux) : passer un son de bloc en bloc, de fil en fil, ne
// coûte rien.
//
// Les erreurs d'un bloc Son ont le code −17 (kSoundError) : WAV abîmé ou d'un format que Filaire ne lit pas, réglage
// impossible, aucun micro ou aucune sortie, périphérique pris ou débranché, son trop long. Lire ou écrire le fichier
// lui-même (introuvable, accès refusé, disque plein) lève l'erreur des fichiers, −3, comme les autres blocs de fichiers.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <memory>
#include <new>
#include <string>
#include <utility>
#include <vector>

#include "fl_files.h"
#include "fl_runtime.h"
#include "sound_transport.h"

namespace flrt {

// Code des erreurs de son.
constexpr int32_t kSoundError = -17;

class Sound {
public:
    Sound() = default;
    explicit Sound(fl::snd::Clip c)
    {
        if (c.rate > 0 && c.channels > 0) data_ = std::make_shared<const fl::snd::Clip>(std::move(c));
    }

    bool empty() const { return !data_; }
    int32_t rate() const { return data_ ? data_->rate : 0; }
    int32_t channels() const { return data_ ? data_->channels : 0; }
    int64_t frames() const { return data_ ? data_->frames() : 0; }
    double seconds() const { return data_ ? data_->seconds() : 0.0; }
    const fl::snd::Clip& clip() const
    {
        static const fl::snd::Clip none;
        return data_ ? *data_ : none;
    }
    bool shares(const Sound& other) const { return data_ == other.data_; }

private:
    std::shared_ptr<const fl::snd::Clip> data_;
};

inline bool operator==(const Sound& a, const Sound& b)
{
    return a.shares(b) || (a.empty() == b.empty() && a.rate() == b.rate() && a.channels() == b.channels() && a.clip().samples == b.clip().samples);
}
inline bool operator!=(const Sound& a, const Sound& b) { return !(a == b); }

inline std::string to_string(const Sound& s)
{
    if (s.empty()) return "son vide";
    const int32_t c = s.channels();
    char seconds[32];
    std::snprintf(seconds, sizeof seconds, "%.3g", s.seconds());
    return std::string("son de ") + seconds + " s, " + std::to_string(s.rate()) + " Hz, " +
           (c == 1 ? std::string("mono") : c == 2 ? std::string("stéréo") : std::to_string(c) + " voies");
}

namespace sound_detail {

inline std::string origin(const char* where) { return where ? where : ""; }

[[noreturn]] inline void fail(const std::string& what, const char* where) { throw Error(kSoundError, what, origin(where)); }

// Ce que refusent le WAV, les traitements et les périphériques, sous le code −17 ; un son trop grand pour la mémoire
// aussi.
template <typename F>
inline auto guard(const char* where, F&& f) -> decltype(f())
{
    try {
        return f();
    } catch (const fl::snd::Failure& e) {
        fail(e.what(), where);
    } catch (const std::bad_alloc&) {
        fail("pas assez de mémoire pour ce son", where);
    }
}

// Les échantillons d'un son qui en a.
inline const fl::snd::Clip& samples(const Sound& s, const char* where)
{
    if (s.empty()) fail("le son est vide : aucun bloc ne l'a encore produit (« Lire un son », « Générer un son », « Enregistrer un son »…)", where);
    return s.clip();
}

// 20 log₁₀ : la pleine échelle vaut 0 dBFS, le silence −∞.
inline double decibels(double v) { return v > 0 ? 20 * std::log10(v) : v == 0 ? -std::numeric_limits<double>::infinity() : v; }

}  // namespace sound_detail

// ------------------------------------------------------------------------------------------------------------------
// Fichier
// ------------------------------------------------------------------------------------------------------------------

// « Lire un son » : un WAV, PCM de 8 à 32 bits ou flottant.
inline Sound sound_read(const std::string& path, const char* where)
{
    const std::string bytes = file_bytes(path, where);
    return sound_detail::guard(where, [&] {
        try {
            return Sound(fl::snd::decodeWav(reinterpret_cast<const uint8_t*>(bytes.data()), bytes.size()));
        } catch (const fl::snd::Failure& e) {
            throw fl::snd::Failure("le son « " + path + " » ne se lit pas : " + e.what());
        }
    });
}

// « Écrire un son » : un WAV en PCM 16 ou 24 bits, ou en flottants de 32 bits ; rend le chemin, pour enchaîner.
inline std::string sound_write(const Sound& s, const std::string& path, const std::string& format, const char* where)
{
    const fl::snd::Clip& c = sound_detail::samples(s, where);
    const std::vector<uint8_t> bytes = sound_detail::guard(where, [&] { return fl::snd::encodeWav(c, fl::snd::wavFormatOfName(format)); });
    write_bytes(path, std::string(bytes.begin(), bytes.end()), "wb", "impossible d'écrire le son", where);
    return path;
}

// ------------------------------------------------------------------------------------------------------------------
// Micro et haut-parleur
// ------------------------------------------------------------------------------------------------------------------

// « Lister les périphériques audio » : les entrées (micros) et les sorties (haut-parleurs, casques), par leur nom.
inline void sound_devices(std::vector<std::string>& inputs, std::vector<std::string>& outputs, const char* where)
{
    const fl::snd::Devices d = sound_detail::guard(where, [] { return fl::snd::listDevices(); });
    inputs = d.inputs;
    outputs = d.outputs;
}

// « Enregistrer un son » : durée secondes depuis une entrée (vide : celle du système ; un numéro, ou une partie de son
// nom), à cette fréquence et ce nombre de voies. Rend la main quand c'est fini.
inline Sound sound_record(double seconds, double rate, int32_t channels, const std::string& device, const char* where)
{
    return sound_detail::guard(where, [&] {
        if (!(seconds > 0) || seconds > 3600)
            throw fl::snd::Failure("la durée d'un enregistrement va de plus de 0 à 3600 secondes (reçu " + to_string(seconds) + ")");
        return Sound(fl::snd::record(device, seconds, rate, channels));
    });
}

// « Jouer un son » sur une sortie (vide : celle du système) ; en attendant la fin, ou tout de suite derrière (un autre
// son joué sans attendre le remplace ; « Arrêter le son » l'arrête, la fin du programme aussi).
inline void sound_play(const Sound& s, const std::string& device, bool wait, const char* where)
{
    const fl::snd::Clip& c = sound_detail::samples(s, where);
    sound_detail::guard(where, [&] { fl::snd::play(c, device, wait); });
}

// « Arrêter le son » : celui qui joue encore, joué sans attendre ; rend vrai s'il y en avait un.
inline bool sound_stop(const char* where)
{
    return sound_detail::guard(where, [] {
        const bool was = fl::snd::playing();
        fl::snd::stopPlayback();
        return was;
    });
}

// ------------------------------------------------------------------------------------------------------------------
// Créer et mesurer
// ------------------------------------------------------------------------------------------------------------------

// « Générer un son » : sinus, carré, triangle, dents de scie, bruit blanc ou silence, la même forme sur chaque voie.
inline Sound sound_generate(const std::string& form, double frequency, double amplitude, double seconds, double rate, int32_t channels,
                            const char* where)
{
    return sound_detail::guard(where, [&] {
        return Sound(fl::snd::generate(fl::snd::waveOfName(form), frequency, amplitude, seconds, rate, channels));
    });
}

// « Tableau en son » : un son mono, de ces valeurs prises à la fréquence fe.
inline Sound sound_from_array(const std::vector<double>& values, double rate, const char* where)
{
    return sound_detail::guard(where, [&] { return Sound(fl::snd::fromSamples(values, rate)); });
}

// « Son en tableau » : les valeurs d'une voie (−1 : la moyenne des voies), et la fréquence d'échantillonnage.
inline void sound_to_array(const Sound& s, int32_t channel, std::vector<double>& values, double& rate, const char* where)
{
    const fl::snd::Clip& c = sound_detail::samples(s, where);
    values = sound_detail::guard(where, [&] { return fl::snd::channelValues(c, channel); });
    rate = c.rate;
}

// « Propriétés du son » : 0 partout pour le son vide.
inline void sound_info(const Sound& s, double& rate, int32_t& channels, int32_t& samples, double& seconds)
{
    rate = s.rate();
    channels = s.channels();
    samples = static_cast<int32_t>(s.frames());
    seconds = s.seconds();
}

// « Niveau du son » : la valeur efficace et la crête, sur toutes ses voies, et en dBFS (la pleine échelle à 0 dBFS :
// un sinus qui l'atteint a une valeur efficace de −3,01 dBFS).
inline void sound_level(const Sound& s, double& rms, double& peak, double& rmsDb, double& peakDb, const char* where)
{
    const fl::snd::Level l = fl::snd::level(sound_detail::samples(s, where));
    rms = l.rms;
    peak = l.peak;
    rmsDb = sound_detail::decibels(l.rms);
    peakDb = sound_detail::decibels(l.peak);
}

// ------------------------------------------------------------------------------------------------------------------
// Transformer
// ------------------------------------------------------------------------------------------------------------------

// « Extraire une partie » : depuis début secondes, pendant durée secondes (négative : jusqu'au bout).
inline Sound sound_cut(const Sound& s, double start, double duration, const char* where)
{
    const fl::snd::Clip& c = sound_detail::samples(s, where);
    return sound_detail::guard(where, [&] { return Sound(fl::snd::cut(c, start, duration)); });
}

// « Mettre bout à bout » : le second après le premier. Un son vide laisse l'autre tel quel : un registre à décalage qui
// part de rien amasse les sons d'une boucle.
inline Sound sound_join(const Sound& a, const Sound& b, const char* where)
{
    if (a.empty()) return b;
    if (b.empty()) return a;
    return sound_detail::guard(where, [&] { return Sound(fl::snd::join(a.clip(), b.clip())); });
}

// « Changer le volume » : de tant de décibels (−6 dB : la moitié de l'amplitude).
inline Sound sound_gain(const Sound& s, double decibels, const char* where)
{
    const fl::snd::Clip& c = sound_detail::samples(s, where);
    return sound_detail::guard(where, [&] { return Sound(fl::snd::gain(c, decibels)); });
}

// « Rééchantillonner » : à une autre fréquence, à un autre nombre de voies (0 : les mêmes).
inline Sound sound_resample(const Sound& s, double rate, int32_t channels, const char* where)
{
    const fl::snd::Clip& c = sound_detail::samples(s, where);
    return sound_detail::guard(where, [&] {
        if (rate < 0 || channels < 0) throw fl::snd::Failure("« Rééchantillonner » : 0 garde la fréquence ou les voies ; une valeur négative n'a pas de sens");
        return Sound(fl::snd::resample(c, rate == 0 ? c.rate : rate, channels == 0 ? c.channels : channels));
    });
}

// « Réunir en stéréo » : la gauche et la droite, de deux sons de même fréquence.
inline Sound sound_stereo(const Sound& left, const Sound& right, const char* where)
{
    const fl::snd::Clip& l = sound_detail::samples(left, where);
    const fl::snd::Clip& r = sound_detail::samples(right, where);
    return sound_detail::guard(where, [&] { return Sound(fl::snd::stereo(l, r)); });
}

}  // namespace flrt
