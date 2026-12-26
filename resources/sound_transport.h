// sound_transport.h — le son d'un programme (Filaire 0.52) : ses échantillons, le WAV, les traitements, le micro et la
// sortie du système.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_sound.h s'en sert pour les blocs de la famille
// « Son », et lit ou écrit les fichiers. Il n'inclut que la bibliothèque standard : le WAV et les traitements sont dans
// sound_codecs.cpp, les périphériques dans sound_transport.cpp (WASAPI sous Windows, ALSA sous Linux), compilés à part ;
// <windows.h> et ses macros ne sortent pas de ce dernier.
//
// Un son est rangé en flottants de 32 bits, ses voies entrelacées : l'échantillon k de la voie c est à l'indice
// k × voies + c. La pleine échelle va de −1 à 1 ; une valeur au-delà est gardée telle quelle, et écrêtée seulement quand
// elle part vers un WAV en entiers ou vers une sortie.
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit tel quel.
#pragma once

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace fl::snd {

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Ce que ce système n'offre pas : les périphériques ailleurs que sous Windows et Linux, ou ALSA absent.
struct Unsupported : Failure {
    using Failure::Failure;
};

// Les bornes d'un son : de 1 à 32 voies, de 1 Hz à 1 MHz (un nombre entier de hertz, comme le WAV le range), et 2²⁸
// échantillons en tout (un gigaoctet en flottants).
constexpr std::int32_t kMaxChannels = 32;
constexpr std::int32_t kMaxRate = 1000000;
constexpr std::int64_t kMaxSamples = std::int64_t(1) << 28;

struct Clip {
    std::int32_t rate = 0;       // échantillons par seconde et par voie
    std::int32_t channels = 0;   // 1 : mono ; 2 : stéréo (gauche, droite)…
    std::vector<float> samples;  // entrelacés
    std::int64_t frames() const { return channels > 0 ? static_cast<std::int64_t>(samples.size()) / channels : 0; }
    double seconds() const { return rate > 0 ? static_cast<double>(frames()) / rate : 0.0; }
};

// La fréquence d'échantillonnage en hertz entiers : Failure si elle n'est pas un entier de 1 à 1 000 000 (ou si elle
// n'en est pas à un millionième près).
std::int32_t checkRate(double rate);
// Le nombre de voies : Failure hors de 1 à 32.
std::int32_t checkChannels(std::int64_t channels);
// Un son de ce nombre d'images (échantillons par voie) : Failure si c'est trop.
void checkSize(std::int64_t frames, std::int32_t channels);

// ------------------------------------------------------------------------------------------------------------------
// Le WAV
// ------------------------------------------------------------------------------------------------------------------

// Les formats qu'écrit Filaire : PCM 16 ou 24 bits, flottant 32 bits.
enum class WavFormat { Pcm16, Pcm24, Float32 };
// « 16 bits », « 24 bits », « 32 bits flottants » ; Failure pour un autre nom.
WavFormat wavFormatOfName(const std::string& name);

// Un fichier WAV (RIFF, ou RF64 au-delà de 4 Go) : PCM de 8 à 32 bits, flottant de 32 ou 64 bits, en-tête simple ou
// WAVE_FORMAT_EXTENSIBLE ; un bloc de données dont la taille manque (une écriture interrompue) va jusqu'au bout du
// fichier. Failure dit ce qui ne va pas.
Clip decodeWav(const std::uint8_t* data, std::size_t size);
// Le WAV d'un son (WAVE_FORMAT_EXTENSIBLE au-delà de deux voies) ; écrêté à la pleine échelle en PCM. Failure au-delà
// de 4 Go.
std::vector<std::uint8_t> encodeWav(const Clip& clip, WavFormat format);

// ------------------------------------------------------------------------------------------------------------------
// Créer, mesurer, transformer
// ------------------------------------------------------------------------------------------------------------------

// « sinus », « carré », « triangle », « dents de scie », « bruit blanc », « silence ».
enum class Wave { Sine, Square, Triangle, Sawtooth, Noise, Silence };
Wave waveOfName(const std::string& name);

// Un son de cette forme : la même sur chaque voie, comme les signaux de test de la famille Signal (le carré à 50 %, le
// bruit blanc uniforme entre −A et A).
Clip generate(Wave wave, double frequency, double amplitude, double seconds, double rate, std::int64_t channels);
// Un son mono, d'un tableau de valeurs.
Clip fromSamples(const std::vector<double>& values, double rate);
// Les valeurs d'une voie (depuis 0) ; −1 : la moyenne des voies.
std::vector<double> channelValues(const Clip& clip, std::int32_t channel);

// La valeur efficace et la crête, sur toutes les voies (0 et 0 pour un son sans échantillon).
struct Level {
    double rms = 0;
    double peak = 0;
};
Level level(const Clip& clip);

// La partie qui commence à start secondes et dure duration secondes (jusqu'au bout si duration < 0), arrondies à
// l'échantillon ; une partie qui sort du son est coupée à ses bords.
Clip cut(const Clip& clip, double start, double duration);
// Deux sons à la suite : même fréquence, même nombre de voies.
Clip join(const Clip& a, const Clip& b);
// Le son multiplié par 10^(gain / 20).
Clip gain(const Clip& clip, double decibels);
// À une autre fréquence (un filtre en sinus cardinal fenêtré par Kaiser, qui coupe ce que la nouvelle fréquence ne
// peut pas porter), et à un autre nombre de voies (d'une voie à plusieurs, la même partout ; de plusieurs à une, leur
// moyenne ; sinon les premières, et du silence pour celles qui s'ajoutent).
Clip resample(const Clip& clip, double rate, std::int64_t channels);
// La gauche et la droite d'un son stéréo, de deux sons mono de même fréquence (le plus court complété de silence ; d'un
// son à plusieurs voies, la première).
Clip stereo(const Clip& left, const Clip& right);

// ------------------------------------------------------------------------------------------------------------------
// Les périphériques (sound_transport.cpp)
// ------------------------------------------------------------------------------------------------------------------

struct Devices {
    std::vector<std::string> inputs;    // les micros, les entrées
    std::vector<std::string> outputs;   // les haut-parleurs, les casques, les sorties
};
Devices listDevices();

// Enregistre seconds secondes depuis une entrée : vide, celle du système ; sinon un numéro dans la liste des entrées, ou
// une partie de son nom (sous Linux, aussi un nom ALSA : « hw:1,0 », « plughw:CARD=USB »…). Le son a la fréquence et le
// nombre de voies demandés.
Clip record(const std::string& which, double seconds, double rate, std::int64_t channels);

// Joue un son sur une sortie (désignée comme une entrée) ; wait : rend la main quand il est fini, sinon tout de suite, le
// son continuant derrière (un autre son joué sans attendre le remplace). stopPlayback arrête celui qui joue encore ;
// playing dit s'il y en a un.
void play(const Clip& clip, const std::string& which, bool wait);
void stopPlayback();
bool playing();

}  // namespace fl::snd
