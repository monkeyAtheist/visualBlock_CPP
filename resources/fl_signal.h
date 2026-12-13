// fl_signal.h — traitement du signal, pour les blocs de la famille « Signal » (0.27) : signaux de test,
// transformée de Fourier et spectre, fenêtres, filtres, convolution et corrélation.
//
// Un signal est un tableau de flottants échantillonné à la fréquence « fe », en hertz ; un spectre, un
// tableau de complexes. Les résultats suivent ceux de numpy et de scipy : numpy.fft.fft et ifft, les
// fenêtres périodiques de scipy.signal.get_window, les filtres de Butterworth de scipy.signal.butter en
// cellules du second ordre, appliqués comme par scipy.signal.sosfilt, ou sosfiltfilt sans déphasage,
// scipy.signal.detrend, numpy.convolve et numpy.correlate.
//
// Une valeur hors de son domaine (une fréquence de coupure au-delà de fe / 2, un ordre ou une largeur hors
// de leurs bornes, un nom de fenêtre inconnu) lève une erreur de code −4.
//
// En-tête seul, C++17, sans dépendance externe. Copié tel quel dans build/gen.

#pragma once

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"

namespace flrt {

namespace dsp {

using Cplx = std::complex<double>;
using Series = std::vector<double>;
using Spectrum = std::vector<Cplx>;

constexpr double kPi = 3.14159265358979323846;

inline double size_of(std::size_t n)
{
    return static_cast<double>(n);
}

[[noreturn]] inline void bad(const std::string& what, const std::string& where)
{
    throw Error(kBadValue, what, where);
}

// --- Transformée de Fourier -------------------------------------------------------------------------

// e^(sign · 2iπ num / den), exact pour les quarts de tour : la transformée de quatre entiers reste entière.
inline Cplx turn(std::size_t num, std::size_t den, int sign)
{
    if (num == 0) return 1.0;
    if (2 * num == den) return -1.0;
    if (4 * num == den) return Cplx(0.0, sign);
    if (4 * num == 3 * den) return Cplx(0.0, -sign);
    return std::polar(1.0, sign * 2 * kPi * size_of(num) / size_of(den));
}

// En place, pour une taille puissance de 2 : Cooley-Tukey sans récursion. sign vaut −1 pour la
// transformée directe, +1 pour l'inverse (sans la division par n). Les facteurs de rotation sont calculés
// une fois chacun, pour la plus grande étape, et non par récurrence : l'arrondi ne s'accumule pas.
inline void radix2(Spectrum& a, int sign)
{
    const std::size_t n = a.size();
    for (std::size_t i = 1, j = 0; i < n; ++i) {
        std::size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) std::swap(a[i], a[j]);
    }
    Spectrum w(n / 2);
    for (std::size_t k = 0; k < n / 2; ++k) w[k] = turn(k, n, sign);
    for (std::size_t len = 2; len <= n; len <<= 1) {
        const std::size_t half = len / 2, stride = n / len;
        for (std::size_t i = 0; i < n; i += len) {
            for (std::size_t k = 0; k < half; ++k) {
                const Cplx u = a[i + k];
                const Cplx v = a[i + k + half] * w[k * stride];
                a[i + k] = u + v;
                a[i + k + half] = u - v;
            }
        }
    }
}

// Taille quelconque : une puissance de 2 par Cooley-Tukey ; une petite taille par la somme elle-même, qui
// garde exacts le continu et les quarts de tour ; une grande par l'algorithme de Bluestein, qui la ramène
// à une convolution de taille puissance de 2.
inline Spectrum transform(Spectrum x, int sign)
{
    const std::size_t n = x.size();
    if (n <= 1) return x;
    if ((n & (n - 1)) == 0) {
        radix2(x, sign);
        return x;
    }
    if (n <= 64) {
        Spectrum y(n);
        for (std::size_t k = 0; k < n; ++k)
            for (std::size_t j = 0; j < n; ++j) y[k] += x[j] * turn((j * k) % n, n, sign);
        return y;
    }
    std::size_t m = 1;
    while (m < 2 * n - 1) m <<= 1;
    // w[k] = e^(sign · iπ k² / n), k² pris modulo 2n pour garder la précision.
    Spectrum w(n);
    for (std::size_t k = 0; k < n; ++k) w[k] = turn((k * k) % (2 * n), 2 * n, sign);
    Spectrum a(m), b(m);
    for (std::size_t k = 0; k < n; ++k) a[k] = x[k] * w[k];
    b[0] = std::conj(w[0]);
    for (std::size_t k = 1; k < n; ++k) b[k] = b[m - k] = std::conj(w[k]);
    radix2(a, -1);
    radix2(b, -1);
    for (std::size_t k = 0; k < m; ++k) a[k] *= b[k];
    radix2(a, 1);
    for (std::size_t k = 0; k < n; ++k) x[k] = a[k] * w[k] / size_of(m);
    return x;
}

// Convolution complète de deux suites, n + m − 1 valeurs : directe pour de petites suites, par la
// transformée de Fourier pour de grandes (le calcul direct coûte n · m opérations). Une valeur qui n'est
// pas un nombre fini se répandrait par la transformée sur tout le résultat : la convolution reste alors
// directe, et ne touche que les valeurs voisines, comme numpy.convolve.
inline Series convolve(const Series& x, const Series& h)
{
    if (x.empty() || h.empty()) return {};
    const std::size_t n = x.size(), m = h.size(), size = n + m - 1;
    const auto finite = [](const Series& v) { return std::all_of(v.begin(), v.end(), [](double e) { return std::isfinite(e); }); };
    if ((std::min)(n, m) < 32 || size_of(n) * size_of(m) < 2.5e5 || !finite(x) || !finite(h)) {
        Series y(size, 0.0);
        for (std::size_t i = 0; i < n; ++i)
            for (std::size_t j = 0; j < m; ++j) y[i + j] += x[i] * h[j];
        return y;
    }
    std::size_t p = 1;
    while (p < size) p <<= 1;
    Spectrum a(p), b(p);
    for (std::size_t k = 0; k < n; ++k) a[k] = x[k];
    for (std::size_t k = 0; k < m; ++k) b[k] = h[k];
    radix2(a, -1);
    radix2(b, -1);
    for (std::size_t k = 0; k < p; ++k) a[k] *= b[k];
    radix2(a, 1);
    Series y(size);
    for (std::size_t k = 0; k < size; ++k) y[k] = a[k].real() / size_of(p);
    return y;
}

// --- Contrôles -------------------------------------------------------------------------------------

// Une fréquence d'échantillonnage : un nombre fini et positif.
inline void rate_ok(double fe, const char* what, const std::string& where)
{
    if (!std::isfinite(fe) || !(fe > 0))
        bad(std::string(what) + " : la fréquence d'échantillonnage doit être positive (" + to_string(fe) + " reçue)", where);
}

// Une fréquence de coupure : strictement entre 0 et fe / 2.
inline void cutoff_ok(double fc, double fe, const char* what, const char* name, const std::string& where)
{
    if (!(fc > 0 && fc < fe / 2))
        bad(std::string(what) + " : la " + name + " doit être strictement entre 0 et fe / 2 = " + to_string(fe / 2) + " Hz (" + to_string(fc) + " reçue)", where);
}

inline void order_ok(int32_t order, const char* what, const std::string& where)
{
    if (order < 1 || order > 10) bad(std::string(what) + " : l'ordre doit aller de 1 à 10 (" + std::to_string(order) + " reçu)", where);
}

// --- Signaux de test --------------------------------------------------------------------------------

// Où en est l'échantillon k dans sa période, en fraction de période dans [0, 1[ : la phase en degrés s'y
// ajoute, et la fraction se calcule sans que l'angle grandisse avec k.
inline double cycle(double frequency, double phase, double fe, int32_t k)
{
    double u = std::fmod(frequency * k / fe + phase / 360.0, 1.0);
    if (u < 0) u += 1.0;
    return u < 1.0 ? u : 0.0;
}

template <typename Shape>
inline Series wave(double frequency, double phase, double fe, int32_t n, const char* what, const std::string& where, Shape shape)
{
    rate_ok(fe, what, where);
    Series y;
    if (n > 0) y.reserve(static_cast<std::size_t>(n));
    for (int32_t k = 0; k < n; ++k) y.push_back(shape(cycle(frequency, phase, fe, k)));
    return y;
}

// Générateur pseudo-aléatoire xorshift64*, le même sous tous les compilateurs.
struct Random {
    uint64_t state;
    uint64_t bits()
    {
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        return state * 0x2545F4914F6CDD1DULL;
    }
    double next()   // dans ]0, 1[
    {
        return (static_cast<double>(bits() >> 11) + 0.5) / 9007199254740992.0;
    }
};

// La graine du générateur : celle donnée, mélangée par splitmix64 pour que deux graines voisines donnent
// des suites sans rapport ; pour 0, l'horloge et un compteur, une suite nouvelle à chaque appel.
inline Random generator(int32_t seed)
{
    static std::atomic<uint64_t> calls{0};
    uint64_t s = seed != 0 ? static_cast<uint64_t>(static_cast<uint32_t>(seed))
                           : static_cast<uint64_t>(std::chrono::steady_clock::now().time_since_epoch().count()) + 0x9E3779B97F4A7C15ULL * ++calls;
    s += 0x9E3779B97F4A7C15ULL;
    s = (s ^ (s >> 30)) * 0xBF58476D1CE4E5B9ULL;
    s = (s ^ (s >> 27)) * 0x94D049BB133111EBULL;
    s ^= s >> 31;
    return Random{s != 0 ? s : 1};
}

// --- Filtres de Butterworth -------------------------------------------------------------------------

// Une cellule du second ordre : (b0 + b1 z⁻¹ + b2 z⁻²) / (1 + a1 z⁻¹ + a2 z⁻²).
struct Section {
    double b0, b1, b2, a1, a2;
};

// Les facteurs d'un polynôme en z⁻¹ donné par ses racines, 1 + c1 z⁻¹ + c2 z⁻² : une racine complexe avec
// sa conjuguée, les racines réelles deux à deux, la dernière seule s'il en reste une.
inline std::vector<std::array<double, 2>> factors(const std::vector<Cplx>& roots)
{
    std::vector<std::array<double, 2>> out;
    Series reals;
    for (const Cplx& r : roots) {
        if (std::fabs(r.imag()) > 1e-10 * (std::max)(1.0, std::abs(r))) {
            if (r.imag() > 0) out.push_back({-2 * r.real(), std::norm(r)});
        } else {
            reals.push_back(r.real());
        }
    }
    for (std::size_t k = 0; k < reals.size(); k += 2) {
        if (k + 1 < reals.size()) out.push_back({-(reals[k] + reals[k + 1]), reals[k] * reals[k + 1]});
        else out.push_back({-reals[k], 0.0});
    }
    return out;
}

enum class Band { Low, High, Pass, Stop };

// Le filtre d'ordre n en cellules du second ordre, comme scipy.signal.butter(output="sos") : les pôles du
// prototype analogique, sa transposition en passe-bas, passe-haut, passe-bande ou coupe-bande, puis la
// transformation bilinéaire, les fréquences précompensées. Un passe-bande ou un coupe-bande est d'ordre 2n.
inline std::vector<Section> butterworth(int32_t order, double f1, double f2, double fe, Band band)
{
    std::vector<Cplx> prototype;   // −e^(iπ m / 2n), m = −n + 1, −n + 3… n − 1
    for (int32_t m = -order + 1; m < order; m += 2) prototype.push_back(-std::polar(1.0, kPi * m / (2.0 * order)));
    const double fs2 = 2 * fe;
    const double w1 = fs2 * std::tan(kPi * f1 / fe);
    std::vector<Cplx> poles, zeros;   // analogiques ; les zéros à l'infini deviendront −1
    double gain = 1;
    Cplx product = 1;
    for (const Cplx& p : prototype) product *= -p;
    if (band == Band::Low) {
        for (const Cplx& p : prototype) poles.push_back(w1 * p);
        gain = std::pow(w1, order);
    } else if (band == Band::High) {
        for (const Cplx& p : prototype) poles.push_back(w1 / p);
        zeros.assign(static_cast<std::size_t>(order), Cplx(0));
        gain = std::real(1.0 / product);
    } else {
        const double w2 = fs2 * std::tan(kPi * f2 / fe);
        const double bw = w2 - w1, wo = std::sqrt(w1 * w2);
        std::vector<Cplx> plus, minus;
        for (const Cplx& p : prototype) {
            const Cplx q = band == Band::Pass ? p * bw / 2.0 : bw / 2.0 / p;
            const Cplx root = std::sqrt(q * q - wo * wo);
            plus.push_back(q + root);
            minus.push_back(q - root);
        }
        poles = plus;
        poles.insert(poles.end(), minus.begin(), minus.end());
        if (band == Band::Pass) {
            zeros.assign(static_cast<std::size_t>(order), Cplx(0));
            gain = std::pow(bw, order);
        } else {
            zeros.assign(static_cast<std::size_t>(order), Cplx(0, wo));
            zeros.insert(zeros.end(), static_cast<std::size_t>(order), Cplx(0, -wo));
            gain = std::real(1.0 / product);
        }
    }
    // Transformation bilinéaire, s = 2 fe (z − 1) / (z + 1).
    std::vector<Cplx> zd, pd;
    Cplx num = 1, den = 1;
    for (const Cplx& z : zeros) {
        zd.push_back((fs2 + z) / (fs2 - z));
        num *= fs2 - z;
    }
    for (const Cplx& p : poles) {
        pd.push_back((fs2 + p) / (fs2 - p));
        den *= fs2 - p;
    }
    while (zd.size() < pd.size()) zd.push_back(Cplx(-1));
    gain *= std::real(num / den);
    const auto zf = factors(zd), pf = factors(pd);
    std::vector<Section> sections;
    for (std::size_t k = 0; k < pf.size(); ++k) {
        const std::array<double, 2> z = k < zf.size() ? zf[k] : std::array<double, 2>{0.0, 0.0};
        sections.push_back({1, z[0], z[1], pf[k][0], pf[k][1]});
    }
    if (!sections.empty()) {
        sections[0].b0 *= gain;
        sections[0].b1 *= gain;
        sections[0].b2 *= gain;
    }
    return sections;
}

// Filtrage par la suite des cellules, en forme directe II transposée, comme scipy.signal.sosfilt ; l'état
// de chaque cellule part de start[k] · scale (zéro sans start).
inline void run(const std::vector<Section>& sections, Series& x, const std::vector<std::array<double, 2>>* start = nullptr, double scale = 0)
{
    for (std::size_t k = 0; k < sections.size(); ++k) {
        const Section& s = sections[k];
        double z1 = start ? (*start)[k][0] * scale : 0, z2 = start ? (*start)[k][1] * scale : 0;
        for (double& v : x) {
            const double in = v;
            const double out = s.b0 * in + z1;
            z1 = s.b1 * in - s.a1 * out + z2;
            z2 = s.b2 * in - s.a2 * out;
            v = out;
        }
    }
}

// L'état de chaque cellule en régime établi pour une entrée constante égale à 1, comme
// scipy.signal.sosfilt_zi : chaque cellule voit le gain continu de celles qui la précèdent.
inline std::vector<std::array<double, 2>> steady_state(const std::vector<Section>& sections)
{
    std::vector<std::array<double, 2>> zi;
    double scale = 1;
    for (const Section& s : sections) {
        const double c0 = s.b1 - s.a1 * s.b0, c1 = s.b2 - s.a2 * s.b0;
        const double z0 = (c0 + c1) / (1 + s.a1 + s.a2);
        zi.push_back({scale * z0, scale * (c1 - s.a2 * z0)});
        scale *= (s.b0 + s.b1 + s.b2) / (1 + s.a1 + s.a2);
    }
    return zi;
}

// Sans déphasage : le filtre dans un sens puis dans l'autre, comme scipy.signal.sosfiltfilt. Le signal est
// prolongé à chaque bout par symétrie impaire, sur trois fois la longueur du filtre (moins s'il est plus
// court), et chaque passage part du régime établi pour sa première valeur.
inline Series filter_both_ways(const std::vector<Section>& sections, const Series& x)
{
    const std::size_t n = x.size();
    if (n == 0 || sections.empty()) return x;
    std::size_t b2zero = 0, a2zero = 0;
    for (const Section& s : sections) {
        b2zero += s.b2 == 0 ? 1 : 0;
        a2zero += s.a2 == 0 ? 1 : 0;
    }
    const std::size_t taps = 2 * sections.size() + 1 - (std::min)(b2zero, a2zero);
    const std::size_t edge = (std::min)(3 * taps, n - 1);
    Series y;
    y.reserve(n + 2 * edge);
    for (std::size_t k = edge; k >= 1; --k) y.push_back(2 * x[0] - x[k]);
    y.insert(y.end(), x.begin(), x.end());
    for (std::size_t k = 1; k <= edge; ++k) y.push_back(2 * x[n - 1] - x[n - 1 - k]);
    const auto zi = steady_state(sections);
    run(sections, y, &zi, y.front());
    std::reverse(y.begin(), y.end());
    run(sections, y, &zi, y.front());
    std::reverse(y.begin(), y.end());
    return Series(y.begin() + static_cast<std::ptrdiff_t>(edge), y.begin() + static_cast<std::ptrdiff_t>(edge + n));
}

inline Series apply(const std::vector<Section>& sections, Series x, bool zero_phase)
{
    if (zero_phase) return filter_both_ways(sections, x);
    run(sections, x);
    return x;
}

// Les coefficients d'une fenêtre périodique en somme de cosinus : w[k] = Σ (−1)^j a[j] cos(2π jk / n).
// Vide si le nom n'est pas celui d'une fenêtre connue, la casse, les espaces et les tirets mis à part.
inline Series cosine_terms(const std::string& name)
{
    std::string key;
    for (const char c : name) {
        if (c == ' ' || c == '-' || c == '_') continue;
        key += static_cast<char>(c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c);
    }
    if (key == "hann" || key == "hanning") return {0.5, 0.5};
    if (key == "hamming") return {0.54, 0.46};
    if (key == "blackman") return {0.42, 0.5, 0.08};
    if (key == "flattop") return {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};
    if (key == "rectangulaire" || key == "rectangular" || key == "boxcar") return {1.0};
    return {};
}

}  // namespace dsp

// --- Signaux de test --------------------------------------------------------------------------------
//
// n échantillons pris à la fréquence fe, de période 1 / fréquence ; la phase, en degrés, décale le signal
// dans sa période. Une fréquence d'échantillonnage qui n'est pas un nombre positif lève une erreur −4.

// A · sin(2π f t + φ).
inline std::vector<double> sine_wave(double amplitude, double frequency, double phase, double fe, int32_t n, const std::string& where = std::string())
{
    return dsp::wave(frequency, phase, fe, n, "sinusoïde", where, [&](double u) { return amplitude * std::sin(2 * dsp::kPi * u); });
}

// +A pendant la première part de chaque période, le rapport cyclique en pour cent, −A ensuite.
inline std::vector<double> square_wave(double amplitude, double frequency, double phase, double duty, double fe, int32_t n,
                                       const std::string& where = std::string())
{
    if (!(duty >= 0 && duty <= 100))
        dsp::bad("signal carré : le rapport cyclique doit aller de 0 à 100 % (" + to_string(duty) + " reçu)", where);
    return dsp::wave(frequency, phase, fe, n, "signal carré", where, [&](double u) { return u < duty / 100 ? amplitude : -amplitude; });
}

// Comme la sinusoïde : 0 au début de la période, A au quart, 0 à la moitié, −A aux trois quarts.
inline std::vector<double> triangle_wave(double amplitude, double frequency, double phase, double fe, int32_t n, const std::string& where = std::string())
{
    return dsp::wave(frequency, phase, fe, n, "signal triangulaire", where, [&](double u) {
        return amplitude * (u < 0.25 ? 4 * u : u < 0.75 ? 2 - 4 * u : 4 * u - 4);
    });
}

// 0 au début de la période, une montée jusqu'à A à la moitié, où il retombe à −A, puis remonte vers 0.
inline std::vector<double> sawtooth_wave(double amplitude, double frequency, double phase, double fe, int32_t n, const std::string& where = std::string())
{
    return dsp::wave(frequency, phase, fe, n, "dents de scie", where, [&](double u) {
        double v = u + 0.5;
        if (v >= 1) v -= 1;
        return amplitude * (2 * v - 1);
    });
}

// Bruit blanc gaussien de moyenne nulle et d'écart type donné (méthode de Box-Muller), ou uniforme entre
// −A et A. Une graine non nulle donne toujours la même suite, quel que soit le compilateur ; 0, une suite
// nouvelle à chaque appel.
inline std::vector<double> gaussian_noise(double sd, int32_t n, int32_t seed)
{
    dsp::Random rng = dsp::generator(seed);
    std::vector<double> y;
    if (n > 0) y.reserve(static_cast<std::size_t>(n));
    for (int32_t k = 0; k < n; ++k) {
        const double u = rng.next(), v = rng.next();
        y.push_back(sd * std::sqrt(-2 * std::log(u)) * std::cos(2 * dsp::kPi * v));
    }
    return y;
}

inline std::vector<double> uniform_noise(double amplitude, int32_t n, int32_t seed)
{
    dsp::Random rng = dsp::generator(seed);
    std::vector<double> y;
    if (n > 0) y.reserve(static_cast<std::size_t>(n));
    for (int32_t k = 0; k < n; ++k) y.push_back(amplitude * (2 * rng.next() - 1));
    return y;
}

// --- Fourier et spectre -----------------------------------------------------------------------------

// Transformée de Fourier discrète, X[k] = Σ x[n] e^(−2iπ kn / N), comme numpy.fft.fft.
inline std::vector<std::complex<double>> fourier(const std::vector<std::complex<double>>& x)
{
    return dsp::transform(x, -1);
}

// La transformée inverse, divisée par N, comme numpy.fft.ifft.
inline std::vector<std::complex<double>> inverse_fourier(const std::vector<std::complex<double>>& x)
{
    std::vector<std::complex<double>> y = dsp::transform(x, 1);
    for (auto& v : y) v /= dsp::size_of(y.size());
    return y;
}

// Spectre d'amplitude d'un signal réel, d'un seul côté : N / 2 + 1 raies, de 0 à fe / 2, espacées de
// fe / N. Une sinusoïde d'amplitude A qui tombe sur une raie y donne A.
inline void amplitude_spectrum(const std::vector<double>& x, double fe, std::vector<double>& amplitudes, std::vector<double>& frequencies,
                               const std::string& where = std::string())
{
    dsp::rate_ok(fe, "spectre d'amplitude", where);
    amplitudes.clear();
    frequencies.clear();
    const std::size_t n = x.size();
    if (n == 0) return;
    const dsp::Spectrum X = dsp::transform(dsp::Spectrum(x.begin(), x.end()), -1);
    for (std::size_t k = 0; k <= n / 2; ++k) {
        const bool single = k == 0 || (n % 2 == 0 && k == n / 2);
        amplitudes.push_back(std::abs(X[k]) / dsp::size_of(n) * (single ? 1 : 2));
        frequencies.push_back(dsp::size_of(k) * fe / dsp::size_of(n));
    }
}

// La sinusoïde la plus forte du signal : sa fréquence et son amplitude, comme on mesure un son pur. La
// moyenne du signal est retirée et il est fenêtré par Hann (il ne faut pas le fenêtrer avant) ; la raie la plus
// haute, hors du continu, et la plus haute de ses deux voisines donnent la position exacte du pic entre
// elles, pour une fenêtre de Hann : δ = (2α − 1) / (1 + α), α le rapport de leurs hauteurs. Une sinusoïde
// entre deux raies se mesure ainsi au millième de raie près, et son amplitude avec elle. 0 et 0 pour moins
// de deux échantillons ou un signal constant ; NaN et NaN si une valeur n'est pas un nombre fini.
inline void dominant_frequency(const std::vector<double>& x, double fe, double& frequency, double& amplitude, const std::string& where = std::string())
{
    dsp::rate_ok(fe, "fréquence dominante", where);
    frequency = 0;
    amplitude = 0;
    const std::size_t n = x.size();
    double level = 0;
    for (const double v : x) {
        if (!std::isfinite(v)) {
            frequency = amplitude = std::numeric_limits<double>::quiet_NaN();
            return;
        }
        level += v;
    }
    if (n < 2) return;
    level /= dsp::size_of(n);
    dsp::Spectrum y(n);
    for (std::size_t k = 0; k < n; ++k) y[k] = (x[k] - level) * (0.5 - 0.5 * std::cos(2 * dsp::kPi * dsp::size_of(k) / dsp::size_of(n)));
    y = dsp::transform(y, -1);
    std::size_t best = 1;
    for (std::size_t k = 2; k <= n / 2; ++k)
        if (std::abs(y[k]) > std::abs(y[best])) best = k;
    const double c = std::abs(y[best]);
    if (!(c > 0)) return;
    // La voisine la plus haute, du côté où est le pic ; au-delà de n / 2, le spectre n'est que le reflet de
    // ce qui précède, et le pic ne peut s'y trouver.
    const double l = std::abs(y[best - 1]), r = best + 1 <= n / 2 ? std::abs(y[best + 1]) : 0.0;
    const double ratio = (std::min)(1.0, (std::max)(l, r) / c);   // le continu, hors de la recherche, peut dépasser
    const double delta = (r > l ? 1 : -1) * (std::max)(0.0, (2 * ratio - 1) / (1 + ratio));
    frequency = (dsp::size_of(best) + delta) * fe / dsp::size_of(n);
    // La hauteur de la raie, rapportée à celle du pic : sin(πδ) / (πδ (1 − δ²)) pour la fenêtre de Hann.
    const double shape = delta == 0 ? 1.0 : std::sin(dsp::kPi * delta) / (dsp::kPi * delta * (1 - delta * delta));
    amplitude = 4 * c / (dsp::size_of(n) * shape);
}

// Le signal multiplié par une fenêtre périodique, comme scipy.signal.get_window : « Hann », « Hamming »,
// « Blackman », « Flat top » ou « Rectangulaire ». Corrigé, il est divisé par le gain cohérent de la
// fenêtre, sa valeur moyenne, pour qu'une sinusoïde garde son amplitude dans le spectre.
inline std::vector<double> windowed(std::vector<double> x, const std::string& name, bool corrected, const std::string& where = std::string())
{
    const std::vector<double> a = dsp::cosine_terms(name);
    if (a.empty()) dsp::bad("fenêtrer : « " + name + " » n'est pas une fenêtre connue (Hann, Hamming, Blackman, Flat top ou Rectangulaire)", where);
    const std::size_t n = x.size();
    for (std::size_t k = 0; k < n; ++k) {
        double w = n == 1 ? 1.0 : 0.0;   // une fenêtre d'une seule valeur vaut 1, comme dans scipy
        for (std::size_t j = 0; j < a.size() && n > 1; ++j)
            w += (j % 2 == 0 ? 1 : -1) * a[j] * std::cos(2 * dsp::kPi * dsp::size_of((j * k) % n) / dsp::size_of(n));
        x[k] *= corrected ? w / a[0] : w;
    }
    return x;
}

// --- Filtres ----------------------------------------------------------------------------------------

// Filtres de Butterworth, causaux comme une chaîne d'acquisition, ou sans déphasage (le signal filtré dans
// les deux sens, ce qui élève le gain au carré). L'ordre va de 1 à 10 ; il double pour un passe-bande et
// un coupe-bande.
inline std::vector<double> lowpass(const std::vector<double>& x, double fe, double fc, int32_t order, bool zero_phase,
                                   const std::string& where = std::string())
{
    dsp::rate_ok(fe, "filtre passe-bas", where);
    dsp::cutoff_ok(fc, fe, "filtre passe-bas", "fréquence de coupure", where);
    dsp::order_ok(order, "filtre passe-bas", where);
    return dsp::apply(dsp::butterworth(order, fc, 0, fe, dsp::Band::Low), x, zero_phase);
}

inline std::vector<double> highpass(const std::vector<double>& x, double fe, double fc, int32_t order, bool zero_phase,
                                    const std::string& where = std::string())
{
    dsp::rate_ok(fe, "filtre passe-haut", where);
    dsp::cutoff_ok(fc, fe, "filtre passe-haut", "fréquence de coupure", where);
    dsp::order_ok(order, "filtre passe-haut", where);
    return dsp::apply(dsp::butterworth(order, fc, 0, fe, dsp::Band::High), x, zero_phase);
}

inline std::vector<double> band_filter(const std::vector<double>& x, double fe, double f1, double f2, int32_t order, bool zero_phase, bool stop,
                                       const std::string& where)
{
    const char* what = stop ? "filtre coupe-bande" : "filtre passe-bande";
    dsp::rate_ok(fe, what, where);
    dsp::cutoff_ok(f1, fe, what, "fréquence basse", where);
    dsp::cutoff_ok(f2, fe, what, "fréquence haute", where);
    if (!(f1 < f2))
        dsp::bad(std::string(what) + " : la fréquence basse doit être inférieure à la fréquence haute (" + to_string(f1) + " et " + to_string(f2) + " reçues)",
                 where);
    dsp::order_ok(order, what, where);
    return dsp::apply(dsp::butterworth(order, f1, f2, fe, stop ? dsp::Band::Stop : dsp::Band::Pass), x, zero_phase);
}

inline std::vector<double> bandpass(const std::vector<double>& x, double fe, double f1, double f2, int32_t order, bool zero_phase,
                                    const std::string& where = std::string())
{
    return band_filter(x, fe, f1, f2, order, zero_phase, false, where);
}

inline std::vector<double> bandstop(const std::vector<double>& x, double fe, double f1, double f2, int32_t order, bool zero_phase,
                                    const std::string& where = std::string())
{
    return band_filter(x, fe, f1, f2, order, zero_phase, true, where);
}

// Moyenne glissante sur les « largeur » dernières valeurs, moins au début du signal : un filtre causal.
// Une valeur qui n'est pas un nombre fini compte comme dans une moyenne : NaN donne NaN, l'infini l'infini.
inline std::vector<double> moving_average(const std::vector<double>& x, int32_t width, const std::string& where = std::string())
{
    if (width < 1) dsp::bad("moyenne glissante : la largeur doit être au moins 1 (" + std::to_string(width) + " reçue)", where);
    const std::size_t w = static_cast<std::size_t>(width), n = x.size();
    std::vector<double> y(n);
    double sum = 0;
    std::size_t nans = 0, ups = 0, downs = 0;   // les valeurs NaN, +∞ et −∞ de la fenêtre
    const auto count = [&](double v, bool in) {
        std::size_t* special = std::isnan(v) ? &nans : std::isinf(v) ? (v > 0 ? &ups : &downs) : nullptr;
        if (special) *special = in ? *special + 1 : *special - 1;
        else sum += in ? v : -v;
    };
    for (std::size_t k = 0; k < n; ++k) {
        count(x[k], true);
        if (k >= w) count(x[k - w], false);
        // La somme courante se recalcule de temps en temps, pour que l'arrondi ne s'accumule pas.
        if (k % 1024 == 1023) {
            sum = 0;
            for (std::size_t j = k + 1 - (std::min)(w, k + 1); j <= k; ++j)
                if (std::isfinite(x[j])) sum += x[j];
        }
        const double size = dsp::size_of((std::min)(w, k + 1));
        if (nans > 0 || (ups > 0 && downs > 0)) y[k] = std::numeric_limits<double>::quiet_NaN();
        else if (ups > 0) y[k] = std::numeric_limits<double>::infinity();
        else if (downs > 0) y[k] = -std::numeric_limits<double>::infinity();
        else y[k] = sum / size;
    }
    return y;
}

// Filtre médian : chaque valeur remplacée par la médiane des « largeur » valeurs centrées sur elle, moins
// aux deux bouts, où la fenêtre est tronquée. Il efface les pics isolés sans adoucir les fronts.
inline std::vector<double> median_filter(const std::vector<double>& x, int32_t width, const std::string& where = std::string())
{
    if (width < 1 || width % 2 == 0)
        dsp::bad("filtre médian : la largeur doit être un nombre impair positif (" + std::to_string(width) + " reçue)", where);
    const std::size_t half = static_cast<std::size_t>(width / 2), n = x.size();
    std::vector<double> y(n), win;
    for (std::size_t k = 0; k < n; ++k) {
        const std::size_t lo = k >= half ? k - half : 0, hi = (std::min)(n - 1, k + half);
        win.assign(x.begin() + static_cast<std::ptrdiff_t>(lo), x.begin() + static_cast<std::ptrdiff_t>(hi) + 1);
        if (std::any_of(win.begin(), win.end(), [](double v) { return std::isnan(v); })) {
            y[k] = std::numeric_limits<double>::quiet_NaN();
            continue;
        }
        const std::size_t m = win.size(), mid = m / 2;
        std::nth_element(win.begin(), win.begin() + static_cast<std::ptrdiff_t>(mid), win.end());
        const double upper = win[mid];
        y[k] = m % 2 == 1 ? upper : (*std::max_element(win.begin(), win.begin() + static_cast<std::ptrdiff_t>(mid)) + upper) / 2;
    }
    return y;
}

// Le signal moins sa droite des moindres carrés, comme scipy.signal.detrend : une dérive retirée.
inline std::vector<double> detrended(std::vector<double> x)
{
    const std::size_t n = x.size();
    if (n == 0) return x;
    const double mid = (dsp::size_of(n) - 1) / 2;
    double level = 0;
    for (const double v : x) level += v;
    level /= dsp::size_of(n);
    double stt = 0, sty = 0;
    for (std::size_t k = 0; k < n; ++k) {
        const double t = dsp::size_of(k) - mid;
        stt += t * t;
        sty += t * (x[k] - level);
    }
    const double slope = stt > 0 ? sty / stt : 0;
    for (std::size_t k = 0; k < n; ++k) x[k] -= level + slope * (dsp::size_of(k) - mid);
    return x;
}

// --- Convolution et corrélation ---------------------------------------------------------------------

// Convolution complète, y[k] = Σ x[j] · h[k − j] : n + m − 1 valeurs, comme numpy.convolve ; vide si l'une
// des deux suites l'est.
inline std::vector<double> convolution(const std::vector<double>& x, const std::vector<double>& h)
{
    return dsp::convolve(x, h);
}

// Corrélation croisée complète, c[k] = Σ x[j + k] · y[j] pour k de −(m − 1) à n − 1, comme numpy.correlate
// en mode « full », et le décalage du plus haut de ses pics (le premier, s'il y en a plusieurs) : de
// combien d'échantillons x est en retard sur y, négatif s'il est en avance.
inline void cross_correlation(const std::vector<double>& x, const std::vector<double>& y, std::vector<double>& c, int32_t& lag)
{
    c = dsp::convolve(x, std::vector<double>(y.rbegin(), y.rend()));
    lag = 0;
    if (c.empty()) return;
    std::size_t best = 0;
    for (std::size_t k = 1; k < c.size(); ++k)
        if (c[k] > c[best]) best = k;
    lag = static_cast<int32_t>(best) - static_cast<int32_t>(y.size() - 1);
}

}  // namespace flrt
