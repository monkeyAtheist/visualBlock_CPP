// sound_codecs.cpp — le WAV et les traitements du son (Filaire 0.52). Voir sound_transport.h.
//
// La seule bibliothèque standard : un programme qui manie un son n'a rien à installer ni à lier pour lire ou écrire un
// WAV, générer un son, le mesurer ou le transformer.
#include "sound_transport.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <random>
#include <string>
#include <utility>
#include <vector>

namespace fl::snd {

namespace {

[[noreturn]] void fail(const std::string& what) { throw Failure(what); }

const double kPi = 3.14159265358979323846;

std::string number(double v)
{
    if (std::isnan(v)) return "NaN";
    if (std::isinf(v)) return v > 0 ? "+∞" : "−∞";
    char b[64];
    std::snprintf(b, sizeof b, "%.10g", v);
    return b;
}

std::uint16_t le16(const std::uint8_t* p) { return static_cast<std::uint16_t>(p[0] | (p[1] << 8)); }
std::uint32_t le32(const std::uint8_t* p)
{
    return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8) | (static_cast<std::uint32_t>(p[2]) << 16) |
           (static_cast<std::uint32_t>(p[3]) << 24);
}
std::uint64_t le64(const std::uint8_t* p) { return static_cast<std::uint64_t>(le32(p)) | (static_cast<std::uint64_t>(le32(p + 4)) << 32); }
bool tag(const std::uint8_t* p, const char* t) { return std::memcmp(p, t, 4) == 0; }

void put16(std::vector<std::uint8_t>& o, std::uint32_t v)
{
    o.push_back(static_cast<std::uint8_t>(v));
    o.push_back(static_cast<std::uint8_t>(v >> 8));
}
void put32(std::vector<std::uint8_t>& o, std::uint32_t v)
{
    put16(o, v & 0xFFFFu);
    put16(o, v >> 16);
}
void putTag(std::vector<std::uint8_t>& o, const char* t) { o.insert(o.end(), t, t + 4); }

// Le GUID de base des sous-formats de WAVE_FORMAT_EXTENSIBLE : {xxxxxxxx-0000-0010-8000-00aa00389b71}, le format dans
// les deux premiers octets.
const std::uint8_t kSubtypeTail[14] = {0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71};

// Un échantillon entier en flottant, et retour : la pleine échelle est 2^(bits − 1), la valeur la plus haute écrêtée.
float fromInt(std::int64_t v, int bits) { return static_cast<float>(static_cast<double>(v) / static_cast<double>(std::int64_t(1) << (bits - 1))); }
std::int64_t toInt(float x, int bits)
{
    const double full = static_cast<double>(std::int64_t(1) << (bits - 1));
    if (!(x == x)) return 0;   // NaN : silence
    const double v = std::nearbyint(static_cast<double>(x) * full);
    return static_cast<std::int64_t>((std::max)(-full, (std::min)(full - 1, v)));
}

// La fonction de Bessel modifiée de première espèce et d'ordre 0 (la fenêtre de Kaiser), par sa série.
double besselI0(double x)
{
    double sum = 1, term = 1;
    const double q = x * x / 4;
    for (int k = 1; k < 200; ++k) {
        term *= q / (static_cast<double>(k) * k);
        sum += term;
        if (term < sum * 1e-17) break;
    }
    return sum;
}

// Le noyau d'interpolation : un sinus cardinal fenêtré par Kaiser, tabulé par 1024 points entre deux de ses zéros. u en
// zéros du sinus cardinal, de 0 à kZeros.
constexpr int kZeros = 32;
constexpr int kSteps = 1024;
constexpr double kBeta = 9.0;

const std::vector<double>& kernelTable()
{
    static const std::vector<double> table = [] {
        std::vector<double> t(static_cast<std::size_t>(kZeros * kSteps + 2), 0.0);
        const double norm = besselI0(kBeta);
        for (int i = 0; i <= kZeros * kSteps; ++i) {
            const double u = static_cast<double>(i) / kSteps;
            const double sinc = i == 0 ? 1.0 : std::sin(kPi * u) / (kPi * u);
            const double r = u / kZeros;
            t[static_cast<std::size_t>(i)] = sinc * besselI0(kBeta * std::sqrt((std::max)(0.0, 1 - r * r))) / norm;
        }
        return t;
    }();
    return table;
}

double kernel(double u)
{
    u = std::fabs(u);
    if (u >= kZeros) return 0;
    const double p = u * kSteps;
    const std::size_t i = static_cast<std::size_t>(p);
    const double f = p - static_cast<double>(i);
    const std::vector<double>& t = kernelTable();
    return t[i] + (t[i + 1] - t[i]) * f;
}

// Les voies d'un son changées en d'autres : d'une à plusieurs, la même partout ; de plusieurs à une, leur moyenne ;
// sinon les premières, et du silence pour celles qui s'ajoutent.
Clip remix(const Clip& c, std::int32_t channels)
{
    if (channels == c.channels) return c;
    Clip out;
    out.rate = c.rate;
    out.channels = channels;
    const std::int64_t n = c.frames();
    out.samples.assign(static_cast<std::size_t>(n) * static_cast<std::size_t>(channels), 0.0f);
    for (std::int64_t k = 0; k < n; ++k) {
        const float* in = &c.samples[static_cast<std::size_t>(k * c.channels)];
        float* o = &out.samples[static_cast<std::size_t>(k * channels)];
        if (c.channels == 1) {
            for (std::int32_t j = 0; j < channels; ++j) o[j] = in[0];
        } else if (channels == 1) {
            double s = 0;
            for (std::int32_t j = 0; j < c.channels; ++j) s += in[j];
            o[0] = static_cast<float>(s / c.channels);
        } else {
            for (std::int32_t j = 0; j < (std::min)(channels, c.channels); ++j) o[j] = in[j];
        }
    }
    return out;
}

}  // namespace

// ------------------------------------------------------------------------------------------------------------------
// Bornes
// ------------------------------------------------------------------------------------------------------------------

std::int32_t checkRate(double rate)
{
    const double r = std::nearbyint(rate);
    if (!(rate >= 1 && rate <= kMaxRate) || std::fabs(rate - r) > 1e-6)
        fail("la fréquence d'échantillonnage d'un son est un nombre entier de hertz, de 1 à 1 000 000 (reçu " + number(rate) + ")");
    return static_cast<std::int32_t>(r);
}

std::int32_t checkChannels(std::int64_t channels)
{
    if (channels < 1 || channels > kMaxChannels)
        fail("un son a de 1 à " + std::to_string(kMaxChannels) + " voies (reçu " + std::to_string(channels) + ")");
    return static_cast<std::int32_t>(channels);
}

void checkSize(std::int64_t frames, std::int32_t channels)
{
    if (frames < 0 || frames > kMaxSamples / (std::max<std::int32_t>)(channels, 1))
        fail("son trop long : " + std::to_string(frames) + " échantillons sur " + std::to_string(channels) +
             (channels > 1 ? " voies" : " voie") + ", quand un son en tient 268 435 456 en tout (un gigaoctet)");
}

// ------------------------------------------------------------------------------------------------------------------
// WAV
// ------------------------------------------------------------------------------------------------------------------

WavFormat wavFormatOfName(const std::string& name)
{
    if (name == "16 bits") return WavFormat::Pcm16;
    if (name == "24 bits") return WavFormat::Pcm24;
    if (name == "32 bits flottants") return WavFormat::Float32;
    fail("format de WAV inconnu : « " + name + " » (« 16 bits », « 24 bits » ou « 32 bits flottants »)");
}

Clip decodeWav(const std::uint8_t* data, std::size_t size)
{
    const std::string bad = "le WAV est abîmé : ";
    if (size < 12 || !(tag(data, "RIFF") || tag(data, "RF64")) || !tag(data + 8, "WAVE")) fail("ce n'est pas un fichier WAV");
    const bool rf64 = tag(data, "RF64");
    std::uint64_t dataSize64 = 0;   // RF64 : la taille des données, dans le bloc ds64
    bool haveFormat = false;
    int formatTag = 0, channels = 0, bits = 0, blockAlign = 0, containerBits = 0;
    std::uint32_t rate = 0;
    const std::uint8_t* samples = nullptr;
    std::uint64_t sampleBytes = 0;
    std::size_t at = 12;
    while (at + 8 <= size) {
        const std::uint8_t* chunk = data + at;
        std::uint64_t len = le32(chunk + 4);
        const std::size_t body = at + 8;
        const std::size_t left = size - body;
        if (tag(chunk, "ds64") && len >= 16 && left >= 16) {
            dataSize64 = le64(data + body + 8);
        } else if (tag(chunk, "fmt ")) {
            if (len < 16 || left < 16) fail(bad + "en-tête de format trop court");
            const std::uint8_t* f = data + body;
            formatTag = le16(f);
            channels = le16(f + 2);
            rate = le32(f + 4);
            blockAlign = le16(f + 12);
            bits = le16(f + 14);
            containerBits = bits;
            if (formatTag == 0xFFFE) {   // WAVE_FORMAT_EXTENSIBLE : le format dans le GUID du sous-type
                if (len < 40 || left < 40) fail(bad + "en-tête WAVE_FORMAT_EXTENSIBLE trop court");
                const int valid = le16(f + 18);
                if (std::memcmp(f + 26, kSubtypeTail, sizeof kSubtypeTail) != 0) fail("ce WAV a un sous-type inconnu : Filaire lit le PCM et le flottant");
                formatTag = le16(f + 24);
                if (valid > 0 && valid <= bits) bits = valid;   // des bits utiles dans un contenant plus grand
            }
            haveFormat = true;
        } else if (tag(chunk, "data")) {
            // Une taille nulle ou trop grande (une écriture interrompue, un flux) : jusqu'au bout du fichier ; en RF64,
            // celle du bloc ds64.
            std::uint64_t n = len;
            if (rf64 && len == 0xFFFFFFFFu) n = dataSize64;
            if (n == 0 || n > left) n = left;
            samples = data + body;
            sampleBytes = n;
            break;
        }
        if (len > left) break;   // un bloc coupé avant les données
        at = body + static_cast<std::size_t>(len) + static_cast<std::size_t>(len & 1u);
    }
    if (!haveFormat) fail(bad + "pas d'en-tête de format (« fmt »)");
    if (!samples) fail(bad + "pas de données (« data »)");
    if (formatTag == 6 || formatTag == 7) fail(std::string("ce WAV est en ") + (formatTag == 6 ? "A-law" : "µ-law") + " : Filaire lit le PCM et le flottant");
    if (formatTag != 1 && formatTag != 3) fail("ce WAV est compressé (format " + std::to_string(formatTag) + ") : Filaire lit le PCM et le flottant");
    if (channels < 1 || channels > kMaxChannels) fail(bad + std::to_string(channels) + " voies");
    if (rate < 1 || rate > static_cast<std::uint32_t>(kMaxRate)) fail(bad + "fréquence d'échantillonnage de " + std::to_string(rate) + " Hz");
    if (blockAlign <= 0 || blockAlign % channels != 0) fail(bad + "taille d'échantillon incohérente");
    containerBits = blockAlign / channels * 8;
    const bool isFloat = formatTag == 3;
    if (isFloat ? (containerBits != 32 && containerBits != 64) : (containerBits < 8 || containerBits > 32 || bits < 1 || bits > containerBits))
        fail(isFloat ? "ce WAV a des flottants de " + std::to_string(containerBits) + " bits : Filaire lit ceux de 32 et 64 bits"
                     : "ce WAV a des échantillons de " + std::to_string(containerBits) + " bits : Filaire lit ceux de 8 à 32 bits");
    const std::uint64_t frames = sampleBytes / static_cast<std::uint64_t>(blockAlign);
    checkSize(static_cast<std::int64_t>((std::min<std::uint64_t>)(frames, std::uint64_t(1) << 40)), channels);
    Clip c;
    c.rate = static_cast<std::int32_t>(rate);
    c.channels = channels;
    const std::size_t count = static_cast<std::size_t>(frames) * static_cast<std::size_t>(channels);
    c.samples.resize(count);
    const int bytes = containerBits / 8;
    const std::uint8_t* p = samples;
    for (std::size_t i = 0; i < count; ++i, p += bytes) {
        float v;
        if (isFloat) {
            if (bytes == 4) {
                std::uint32_t u = le32(p);
                float f;
                std::memcpy(&f, &u, 4);
                v = f;
            } else {
                std::uint64_t u = le64(p);
                double d;
                std::memcpy(&d, &u, 8);
                v = static_cast<float>(d);
            }
        } else if (bytes == 1) {
            v = fromInt(static_cast<std::int64_t>(p[0]) - 128, 8);   // 8 bits : sans signe
        } else {
            // L'échantillon, cadré à gauche dans 32 bits (les bits utiles d'un contenant plus grand le sont déjà), puis
            // signé : divisé par 2³¹, il vaut sa valeur sur la pleine échelle, quelle que soit sa largeur.
            std::uint32_t u = 0;
            for (int b = 0; b < bytes; ++b) u |= static_cast<std::uint32_t>(p[b]) << (8 * (b + 4 - bytes));
            const std::int64_t s = static_cast<std::int64_t>(u) - (u & 0x80000000u ? std::int64_t(1) << 32 : 0);
            v = static_cast<float>(static_cast<double>(s) / 2147483648.0);
        }
        c.samples[i] = v;
    }
    return c;
}

std::vector<std::uint8_t> encodeWav(const Clip& clip, WavFormat format)
{
    const int bits = format == WavFormat::Pcm16 ? 16 : format == WavFormat::Pcm24 ? 24 : 32;
    const bool isFloat = format == WavFormat::Float32;
    const std::int32_t channels = checkChannels(clip.channels);
    const std::int32_t rate = checkRate(clip.rate);
    const std::uint64_t dataBytes = static_cast<std::uint64_t>(clip.samples.size()) * static_cast<std::uint64_t>(bits / 8);
    const bool extensible = channels > 2;
    const std::uint32_t fmtLen = extensible ? 40 : isFloat ? 18 : 16;
    const std::uint64_t total = 4 + (8 + fmtLen) + (isFloat ? 12 : 0) + 8 + dataBytes + (dataBytes & 1u);
    if (total > 0xFFFFFFFFull) fail("un WAV ne dépasse pas 4 Go : ce son en ferait " + std::to_string(total / 1000000) + " Mo");
    std::vector<std::uint8_t> o;
    o.reserve(static_cast<std::size_t>(total + 8));
    putTag(o, "RIFF");
    put32(o, static_cast<std::uint32_t>(total));
    putTag(o, "WAVE");
    putTag(o, "fmt ");
    put32(o, fmtLen);
    put16(o, extensible ? 0xFFFEu : isFloat ? 3u : 1u);
    put16(o, static_cast<std::uint32_t>(channels));
    put32(o, static_cast<std::uint32_t>(rate));
    put32(o, static_cast<std::uint32_t>(rate) * static_cast<std::uint32_t>(channels) * static_cast<std::uint32_t>(bits / 8));
    put16(o, static_cast<std::uint32_t>(channels * bits / 8));
    put16(o, static_cast<std::uint32_t>(bits));
    if (extensible) {
        put16(o, 22);
        put16(o, static_cast<std::uint32_t>(bits));
        // Les positions des voies (ksmedia.h) : les usuelles jusqu'à 8 voies, aucune au-delà.
        static const std::uint32_t masks[9] = {0, 0x4, 0x3, 0x7, 0x33, 0x37, 0x3F, 0x13F, 0x63F};
        put32(o, channels <= 8 ? masks[channels] : 0u);
        put16(o, isFloat ? 3u : 1u);
        o.insert(o.end(), kSubtypeTail, kSubtypeTail + sizeof kSubtypeTail);
    } else if (isFloat) {
        put16(o, 0);
    }
    if (isFloat) {   // un format autre que le PCM a son bloc « fact » : le nombre d'échantillons par voie
        putTag(o, "fact");
        put32(o, 4);
        put32(o, static_cast<std::uint32_t>(clip.frames()));
    }
    putTag(o, "data");
    put32(o, static_cast<std::uint32_t>(dataBytes));
    for (float x : clip.samples) {
        if (isFloat) {
            std::uint32_t u;
            std::memcpy(&u, &x, 4);
            put32(o, u);
        } else {
            const std::uint32_t v = static_cast<std::uint32_t>(toInt(x, bits));
            o.push_back(static_cast<std::uint8_t>(v));
            o.push_back(static_cast<std::uint8_t>(v >> 8));
            if (bits == 24) o.push_back(static_cast<std::uint8_t>(v >> 16));
        }
    }
    if (dataBytes & 1u) o.push_back(0);
    return o;
}

// ------------------------------------------------------------------------------------------------------------------
// Créer et mesurer
// ------------------------------------------------------------------------------------------------------------------

Wave waveOfName(const std::string& name)
{
    if (name == "sinus") return Wave::Sine;
    if (name == "carré") return Wave::Square;
    if (name == "triangle") return Wave::Triangle;
    if (name == "dents de scie") return Wave::Sawtooth;
    if (name == "bruit blanc") return Wave::Noise;
    if (name == "silence") return Wave::Silence;
    fail("forme inconnue : « " + name + " » (sinus, carré, triangle, dents de scie, bruit blanc ou silence)");
}

Clip generate(Wave wave, double frequency, double amplitude, double seconds, double rate, std::int64_t channels)
{
    Clip c;
    c.rate = checkRate(rate);
    c.channels = checkChannels(channels);
    if (!(seconds >= 0) || !std::isfinite(seconds)) fail("la durée d'un son est un nombre de secondes positif ou nul (reçu " + number(seconds) + ")");
    if (!std::isfinite(amplitude)) fail("l'amplitude doit être un nombre fini (reçu " + number(amplitude) + ")");
    if (wave != Wave::Noise && wave != Wave::Silence && !std::isfinite(frequency))
        fail("la fréquence doit être un nombre fini de hertz (reçu " + number(frequency) + ")");
    const double frames = std::nearbyint(seconds * c.rate);
    checkSize(frames > 4e18 ? std::int64_t(1) << 62 : static_cast<std::int64_t>(frames), c.channels);
    const std::int64_t n = static_cast<std::int64_t>(frames);
    c.samples.assign(static_cast<std::size_t>(n) * static_cast<std::size_t>(c.channels), 0.0f);
    std::mt19937_64 rng(std::random_device{}());
    std::uniform_real_distribution<double> uniform(-1.0, 1.0);
    for (std::int64_t k = 0; k < n; ++k) {
        // La phase, en périodes : u dans [0, 1[, comme les signaux de test de la famille Signal.
        double u = frequency * static_cast<double>(k) / c.rate;
        u -= std::floor(u);
        double v = 0;
        switch (wave) {
            case Wave::Sine: v = std::sin(2 * kPi * u); break;
            case Wave::Square: v = u < 0.5 ? 1 : -1; break;
            case Wave::Triangle: v = u < 0.25 ? 4 * u : u < 0.75 ? 2 - 4 * u : 4 * u - 4; break;
            case Wave::Sawtooth: {
                double w = u + 0.5;
                if (w >= 1) w -= 1;
                v = 2 * w - 1;
                break;
            }
            case Wave::Noise: v = uniform(rng); break;
            case Wave::Silence: v = 0; break;
        }
        const float s = wave == Wave::Silence ? 0.0f : static_cast<float>(amplitude * v);
        for (std::int32_t j = 0; j < c.channels; ++j) c.samples[static_cast<std::size_t>(k * c.channels + j)] = s;
    }
    return c;
}

Clip fromSamples(const std::vector<double>& values, double rate)
{
    Clip c;
    c.rate = checkRate(rate);
    c.channels = 1;
    checkSize(static_cast<std::int64_t>(values.size()), 1);
    c.samples.reserve(values.size());
    for (double v : values) c.samples.push_back(static_cast<float>(v));
    return c;
}

std::vector<double> channelValues(const Clip& clip, std::int32_t channel)
{
    if (channel < -1 || channel >= clip.channels)
        fail("la voie " + std::to_string(channel) + " n'existe pas : ce son a " + std::to_string(clip.channels) +
             (clip.channels > 1 ? " voies, de 0 à " + std::to_string(clip.channels - 1) + " (−1 : leur moyenne)" : " voie, la voie 0"));
    const std::int64_t n = clip.frames();
    std::vector<double> out(static_cast<std::size_t>(n));
    for (std::int64_t k = 0; k < n; ++k) {
        const float* in = &clip.samples[static_cast<std::size_t>(k * clip.channels)];
        if (channel >= 0) {
            out[static_cast<std::size_t>(k)] = in[channel];
        } else {
            double s = 0;
            for (std::int32_t j = 0; j < clip.channels; ++j) s += in[j];
            out[static_cast<std::size_t>(k)] = s / clip.channels;
        }
    }
    return out;
}

Level level(const Clip& clip)
{
    Level l;
    if (clip.samples.empty()) return l;
    double sum = 0, peak = 0;
    for (float x : clip.samples) {
        const double v = x;
        sum += v * v;
        peak = (std::max)(peak, std::fabs(v));
        if (v != v) peak = v;   // un NaN se voit
    }
    l.rms = std::sqrt(sum / static_cast<double>(clip.samples.size()));
    l.peak = peak;
    return l;
}

// ------------------------------------------------------------------------------------------------------------------
// Transformer
// ------------------------------------------------------------------------------------------------------------------

Clip cut(const Clip& clip, double start, double duration)
{
    if (!(start >= 0) || !std::isfinite(start)) fail("le début d'une partie est un nombre de secondes positif ou nul (reçu " + number(start) + ")");
    if (std::isnan(duration)) fail("la durée d'une partie est un nombre de secondes (reçu NaN)");
    const std::int64_t n = clip.frames();
    const double first = (std::min)(static_cast<double>(n), std::nearbyint(start * clip.rate));
    const double count = duration < 0 || std::isinf(duration) ? static_cast<double>(n) : std::nearbyint(duration * clip.rate);
    const std::int64_t a = static_cast<std::int64_t>(first);
    const std::int64_t b = static_cast<std::int64_t>((std::min)(static_cast<double>(n), first + count));
    Clip out;
    out.rate = clip.rate;
    out.channels = clip.channels;
    out.samples.assign(clip.samples.begin() + static_cast<std::ptrdiff_t>(a * clip.channels), clip.samples.begin() + static_cast<std::ptrdiff_t>(b * clip.channels));
    return out;
}

Clip join(const Clip& a, const Clip& b)
{
    if (a.rate != b.rate)
        fail("deux sons bout à bout ont la même fréquence d'échantillonnage : " + std::to_string(a.rate) + " Hz et " + std::to_string(b.rate) +
             " Hz (« Rééchantillonner » accorde l'un à l'autre)");
    if (a.channels != b.channels)
        fail("deux sons bout à bout ont le même nombre de voies : " + std::to_string(a.channels) + " et " + std::to_string(b.channels) +
             " (« Rééchantillonner » accorde l'un à l'autre)");
    checkSize(a.frames() + b.frames(), a.channels);
    Clip out = a;
    out.samples.insert(out.samples.end(), b.samples.begin(), b.samples.end());
    return out;
}

Clip gain(const Clip& clip, double decibels)
{
    if (std::isnan(decibels) || decibels == std::numeric_limits<double>::infinity()) fail("le gain est un nombre de décibels (reçu " + number(decibels) + ")");
    const double g = std::pow(10.0, decibels / 20);
    Clip out = clip;
    for (float& x : out.samples) x = static_cast<float>(x * g);
    return out;
}

Clip resample(const Clip& clip, double rate, std::int64_t channels)
{
    const std::int32_t to = checkRate(rate);
    const std::int32_t ch = checkChannels(channels);
    Clip mixed = remix(clip, ch);
    if (to == clip.rate) return mixed;
    const std::int64_t n = mixed.frames();
    const double ratio = static_cast<double>(to) / clip.rate;
    const double outFrames = std::nearbyint(static_cast<double>(n) * ratio);
    checkSize(outFrames > 4e18 ? std::int64_t(1) << 62 : static_cast<std::int64_t>(outFrames), ch);
    const std::int64_t m = static_cast<std::int64_t>(outFrames);
    // La coupure, en cycles par échantillon d'entrée : la moitié de la plus basse des deux fréquences, moins une marge
    // de 6 % où le filtre descend.
    const double fc = 0.5 * (std::min)(1.0, ratio) * 0.94;
    const double half = kZeros / (2 * fc);   // la demi-largeur du noyau, en échantillons d'entrée
    Clip out;
    out.rate = to;
    out.channels = ch;
    out.samples.assign(static_cast<std::size_t>(m) * static_cast<std::size_t>(ch), 0.0f);
    std::vector<double> weights;
    std::vector<double> acc(static_cast<std::size_t>(ch));
    for (std::int64_t j = 0; j < m; ++j) {
        const double center = static_cast<double>(j) / ratio;
        const std::int64_t lo = static_cast<std::int64_t>(std::ceil(center - half));
        const std::int64_t hi = static_cast<std::int64_t>(std::floor(center + half));
        weights.clear();
        double sum = 0;
        for (std::int64_t k = lo; k <= hi; ++k) {
            const double w = kernel((center - static_cast<double>(k)) * 2 * fc);
            weights.push_back(w);
            sum += w;
        }
        if (sum == 0) sum = 1;
        std::fill(acc.begin(), acc.end(), 0.0);
        const std::int64_t first = (std::max<std::int64_t>)(lo, 0), last = (std::min<std::int64_t>)(hi, n - 1);
        for (std::int64_t k = first; k <= last; ++k) {
            const double w = weights[static_cast<std::size_t>(k - lo)];
            const float* in = &mixed.samples[static_cast<std::size_t>(k * ch)];
            for (std::int32_t c = 0; c < ch; ++c) acc[static_cast<std::size_t>(c)] += w * in[c];
        }
        for (std::int32_t c = 0; c < ch; ++c) out.samples[static_cast<std::size_t>(j * ch + c)] = static_cast<float>(acc[static_cast<std::size_t>(c)] / sum);
    }
    return out;
}

Clip stereo(const Clip& left, const Clip& right)
{
    if (left.rate != right.rate)
        fail("la gauche et la droite ont la même fréquence d'échantillonnage : " + std::to_string(left.rate) + " Hz et " + std::to_string(right.rate) +
             " Hz (« Rééchantillonner » accorde l'une à l'autre)");
    const std::int64_t n = (std::max)(left.frames(), right.frames());
    checkSize(n, 2);
    Clip out;
    out.rate = left.rate;
    out.channels = 2;
    out.samples.assign(static_cast<std::size_t>(n) * 2, 0.0f);
    for (std::int64_t k = 0; k < left.frames(); ++k) out.samples[static_cast<std::size_t>(2 * k)] = left.samples[static_cast<std::size_t>(k * left.channels)];
    for (std::int64_t k = 0; k < right.frames(); ++k) out.samples[static_cast<std::size_t>(2 * k + 1)] = right.samples[static_cast<std::size_t>(k * right.channels)];
    return out;
}

}  // namespace fl::snd
