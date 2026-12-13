"""Traitement du signal (0.27) : fl_signal.h et les blocs de la famille Signal. Signaux de test, transformée
de Fourier et spectre, fenêtres, filtres, convolution et corrélation.

Les fonctions du runtime sont comparées à numpy et à scipy sur des signaux tirés au hasard, de 0 à 300
valeurs, dont des fréquences hors de leurs bornes et des noms de fenêtre inconnus ; leurs propriétés de
physicien sont ensuite vérifiées sur des signaux longs (une sinusoïde retrouve son amplitude et sa
fréquence, un filtre atténue de 3 dB à sa fréquence de coupure) ; puis chaque bloc est exécuté dans un
programme généré, et ses erreurs attrapées par une gestion d'erreur du diagramme.

    python3 -m pytest tests/test_signal.py
"""
import cmath
import math
import random

import pytest

from runtime_bench import compile_bench, run_bench
from test_arrays import strict
from test_core import check, node, program_output, run_project, wire
from test_structures import struct
from test_variables import const, show

np = pytest.importorskip("numpy")

# Un programme qui lit des calculs, un par ligne, et écrit leur résultat. Une série s'écrit « V n v… »,
# une suite de complexes « C n re im… ». Le résultat : une suite de valeurs « S x », de séries « V n v… »
# et de suites de complexes « C n re im… » sur une ligne, ou « E code message ».
BENCH = r"""
#include <cstdio>
#include <iostream>
#include <sstream>
#include <string>

#include "fl_signal.h"

using Series = std::vector<double>;
using Spectrum = std::vector<std::complex<double>>;

static std::size_t count(std::istringstream& in)
{
    long n = 0;
    in >> n;
    return n > 0 ? static_cast<std::size_t>(n) : 0;
}

static double num(std::istringstream& in)
{
    std::string s;
    in >> s;
    return std::stod(s);
}

static int32_t whole(std::istringstream& in)
{
    return static_cast<int32_t>(num(in));
}

static Series vec(std::istringstream& in)
{
    std::string tag;
    in >> tag;
    Series v(count(in));
    for (double& x : v) x = num(in);
    return v;
}

static Spectrum cvec(std::istringstream& in)
{
    std::string tag;
    in >> tag;
    Spectrum v(count(in));
    for (auto& z : v) {
        const double re = num(in);
        z = std::complex<double>(re, num(in));
    }
    return v;
}

static std::string out;

static void put(double x)
{
    char b[64];
    std::snprintf(b, sizeof b, " S %.17g", x);
    out += b;
}

static void put(const Series& v)
{
    out += " V " + std::to_string(v.size());
    for (const double x : v) {
        char b[64];
        std::snprintf(b, sizeof b, " %.17g", x);
        out += b;
    }
}

static void put(const Spectrum& v)
{
    out += " C " + std::to_string(v.size());
    for (const auto& z : v) {
        char b[96];
        std::snprintf(b, sizeof b, " %.17g %.17g", z.real(), z.imag());
        out += b;
    }
}

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string op;
        in >> op;
        out.clear();
        try {
            if (op == "sine" || op == "tri" || op == "saw") {
                const double a = num(in), f = num(in), ph = num(in), fe = num(in);
                const int32_t n = whole(in);
                put(op == "sine" ? flrt::sine_wave(a, f, ph, fe, n, "banc") : op == "tri" ? flrt::triangle_wave(a, f, ph, fe, n, "banc")
                                                                                       : flrt::sawtooth_wave(a, f, ph, fe, n, "banc"));
            } else if (op == "square") {
                const double a = num(in), f = num(in), ph = num(in), duty = num(in), fe = num(in);
                put(flrt::square_wave(a, f, ph, duty, fe, whole(in), "banc"));
            } else if (op == "gauss" || op == "unif") {
                const double a = num(in);
                const int32_t n = whole(in);
                const int32_t seed = whole(in);
                put(op == "gauss" ? flrt::gaussian_noise(a, n, seed) : flrt::uniform_noise(a, n, seed));
            } else if (op == "fft") put(flrt::fourier(cvec(in)));
            else if (op == "ifft") put(flrt::inverse_fourier(cvec(in)));
            else if (op == "spec") {
                const Series x = vec(in);
                Series a, f;
                flrt::amplitude_spectrum(x, num(in), a, f, "banc");
                put(a);
                put(f);
            } else if (op == "dom") {
                const Series x = vec(in);
                double f = 0, a = 0;
                flrt::dominant_frequency(x, num(in), f, a, "banc");
                put(f);
                put(a);
            } else if (op == "win") {
                const Series x = vec(in);
                const bool corrected = num(in) != 0;
                std::string name;
                std::getline(in >> std::ws, name);
                put(flrt::windowed(x, name, corrected, "banc"));
            } else if (op == "lp" || op == "hp") {
                const Series x = vec(in);
                const double fe = num(in), fc = num(in);
                const int32_t order = whole(in);
                const bool zp = num(in) != 0;
                put(op == "lp" ? flrt::lowpass(x, fe, fc, order, zp, "banc") : flrt::highpass(x, fe, fc, order, zp, "banc"));
            } else if (op == "bp" || op == "bs") {
                const Series x = vec(in);
                const double fe = num(in), f1 = num(in), f2 = num(in);
                const int32_t order = whole(in);
                const bool zp = num(in) != 0;
                put(op == "bp" ? flrt::bandpass(x, fe, f1, f2, order, zp, "banc") : flrt::bandstop(x, fe, f1, f2, order, zp, "banc"));
            } else if (op == "mavg") { const Series x = vec(in); put(flrt::moving_average(x, whole(in), "banc")); }
            else if (op == "med") { const Series x = vec(in); put(flrt::median_filter(x, whole(in), "banc")); }
            else if (op == "detrend") put(flrt::detrended(vec(in)));
            else if (op == "conv") { const Series x = vec(in); put(flrt::convolution(x, vec(in))); }
            else if (op == "xcorr") {
                const Series x = vec(in);
                const Series y = vec(in);
                Series c;
                int32_t lag = 0;
                flrt::cross_correlation(x, y, c, lag);
                put(c);
                put(static_cast<double>(lag));
            }
        } catch (const flrt::Error& e) {
            std::printf("E %d %s\n", static_cast<int>(e.code), e.message.c_str());
            continue;
        }
        std::printf("%s\n", out.empty() ? "" : out.c_str() + 1);
    }
    return 0;
}
"""


def wvec(v):
    return "V %d %s" % (len(v), " ".join(repr(float(x)) for x in v))


def wcvec(v):
    return "C %d %s" % (len(v), " ".join("%r %r" % (float(z.real), float(z.imag)) for z in v))


def parse(line):
    """« E code message », ou la liste des valeurs écrites : un nombre, une série, une suite de complexes."""
    if line.startswith("E "):
        _, code, message = line.split(" ", 2)
        return ("E", int(code), message)
    tokens = line.split()
    items, k = [], 0
    while k < len(tokens):
        tag = tokens[k]
        if tag == "S":
            items.append(float(tokens[k + 1]))
            k += 2
        elif tag == "V":
            n = int(tokens[k + 1])
            items.append(np.array([float(x) for x in tokens[k + 2:k + 2 + n]]))
            k += 2 + n
        else:
            n = int(tokens[k + 1])
            vals = [float(x) for x in tokens[k + 2:k + 2 + 2 * n]]
            items.append(np.array([complex(vals[2 * i], vals[2 * i + 1]) for i in range(n)]))
            k += 2 + 2 * n
    return ("OK", items)


def near(got, want, tol):
    """Même taille, et chaque valeur à tol près ; NaN où l'on attend NaN, l'infini où l'on attend l'infini."""
    got, want = np.atleast_1d(np.asarray(got)), np.atleast_1d(np.asarray(want))
    if got.shape != want.shape:
        return False
    if np.iscomplexobj(want) or np.iscomplexobj(got):
        return bool(np.all(np.abs(got - want) <= tol))
    nan = np.isnan(want)
    if not np.array_equal(nan, np.isnan(got)):
        return False
    inf = np.isinf(want)
    if not np.array_equal(got[inf], want[inf]):
        return False
    ok = ~nan & ~inf
    return bool(np.all(np.abs(got[ok] - want[ok]) <= tol))


# --- Ce que le runtime doit rendre, écrit avec numpy ------------------------------------------------

def cycle(f, ph, fe, n):
    k = np.arange(n, dtype=float)
    u = np.fmod(f * k / fe + ph / 360.0, 1.0)
    u = np.where(u < 0, u + 1.0, u)
    return np.where(u < 1.0, u, 0.0)


def wave(op, a, f, ph, fe, n, duty=50.0):
    u = cycle(f, ph, fe, max(n, 0))
    if op == "sine":
        return a * np.sin(2 * np.pi * u)
    if op == "square":
        return np.where(u < duty / 100, a, -a)
    if op == "tri":
        return a * np.where(u < 0.25, 4 * u, np.where(u < 0.75, 2 - 4 * u, 4 * u - 4))
    v = u + 0.5
    v = np.where(v >= 1, v - 1, v)
    return a * (2 * v - 1)


MASK = (1 << 64) - 1


def generator(seed):
    """Le générateur du runtime : splitmix64 sur la graine, puis xorshift64*. Rend la suite de ]0, 1[."""
    s = (seed & 0xFFFFFFFF) + 0x9E3779B97F4A7C15 & MASK
    s = (s ^ (s >> 30)) * 0xBF58476D1CE4E5B9 & MASK
    s = (s ^ (s >> 27)) * 0x94D049BB133111EB & MASK
    s ^= s >> 31
    state = s or 1
    while True:
        state ^= state >> 12
        state ^= (state << 25) & MASK
        state ^= state >> 27
        r = state * 0x2545F4914F6CDD1D & MASK
        yield ((r >> 11) + 0.5) / 9007199254740992.0


def noise(op, a, n, seed):
    g = generator(seed)
    out = []
    for _ in range(max(n, 0)):
        if op == "gauss":
            u, v = next(g), next(g)
            out.append(a * math.sqrt(-2 * math.log(u)) * math.cos(2 * math.pi * v))
        else:
            out.append(a * (2 * next(g) - 1))
    return np.array(out)


def spectrum(x, fe):
    n = len(x)
    if n == 0:
        return np.array([]), np.array([])
    a = np.abs(np.fft.rfft(x)) / n
    a[1:] *= 2
    if n % 2 == 0:
        a[-1] /= 2
    return a, np.arange(len(a)) * fe / n


def dominant(x, fe):
    """La sinusoïde la plus forte : moyenne retirée, fenêtre de Hann, interpolation exacte entre deux raies."""
    if any(not math.isfinite(v) for v in x):
        return float("nan"), float("nan")
    n = len(x)
    if n < 2:
        return 0.0, 0.0
    level = sum(x) / n
    k = np.arange(n)
    X = np.abs(np.fft.fft((np.array(x) - level) * (0.5 - 0.5 * np.cos(2 * np.pi * k / n))))
    best = 1 + int(np.argmax(X[1:n // 2 + 1]))
    c = X[best]
    if not c > 0:
        return 0.0, 0.0
    l, r = X[best - 1], (X[best + 1] if best + 1 <= n // 2 else 0.0)
    ratio = min(1.0, max(l, r) / c)
    delta = (1 if r > l else -1) * max(0.0, (2 * ratio - 1) / (1 + ratio))
    shape = 1.0 if delta == 0 else math.sin(math.pi * delta) / (math.pi * delta * (1 - delta * delta))
    return (best + delta) * fe / n, 4 * c / (n * shape)


WINDOWS = {"Hann": ("hann", 0.5), "Hamming": ("hamming", 0.54), "Blackman": ("blackman", 0.42), "Flat top": ("flattop", 0.21557895),
           "Rectangulaire": ("boxcar", 1.0), "hann": ("hann", 0.5), "FLAT-TOP": ("flattop", 0.21557895)}


def taps(sos):
    """La longueur que scipy.signal.sosfiltfilt donne au filtre, pour prolonger le signal de trois fois autant."""
    return 2 * len(sos) + 1 - min(int((sos[:, 2] == 0).sum()), int((sos[:, 5] == 0).sum()))


def moving_average(x, w):
    return np.array([np.mean(x[max(0, k - w + 1):k + 1]) for k in range(len(x))])


def median_filter(x, w):
    h = w // 2
    return np.array([np.median(x[max(0, k - h):k + h + 1]) for k in range(len(x))])


def test_banc_contre_numpy_et_scipy(tmp_path):
    sig = pytest.importorskip("scipy.signal")
    exe = compile_bench(tmp_path, BENCH)
    rng = random.Random(27)

    def series(n, special=0.0):
        x = [rng.choice([rng.uniform(-10, 10), float(rng.randint(-5, 5)), rng.gauss(0, 1)]) for _ in range(n)]
        if n and rng.random() < special:
            x[rng.randrange(n)] = rng.choice([float("nan"), float("inf"), -float("inf")])
        return x

    def rate():
        return rng.choice([1000.0, 44100.0, 1.0, rng.uniform(10, 5000)]) if rng.random() < 0.95 else rng.choice([0.0, -100.0])

    cases = []
    for _ in range(1500):
        n = rng.choice([rng.randint(0, 9), rng.randint(10, 300)])
        op = rng.choice(["sine", "square", "tri", "saw", "gauss", "unif", "fft", "ifft", "spec", "dom", "win", "lp", "hp", "bp", "bs",
                         "mavg", "med", "detrend", "conv", "xcorr"])
        if op in ("sine", "square", "tri", "saw"):
            a, f, ph, fe = rng.uniform(-5, 5), rng.choice([rng.uniform(-200, 200), 50.0, 0.0]), rng.choice([0.0, 90.0, rng.uniform(-720, 720)]), rate()
            if op == "square":
                duty = rng.choice([50.0, 0.0, 100.0, rng.uniform(0, 100)]) if rng.random() < 0.9 else rng.choice([-1.0, 150.0])
                cases.append((f"square {a!r} {f!r} {ph!r} {duty!r} {fe!r} {n}", (op, a, f, ph, fe, n, duty)))
            else:
                cases.append((f"{op} {a!r} {f!r} {ph!r} {fe!r} {n}", (op, a, f, ph, fe, n, 50.0)))
        elif op in ("gauss", "unif"):
            a, seed = rng.uniform(0, 3), rng.choice([1, 27, -5, 2147483647, rng.randint(1, 10 ** 6)])
            cases.append((f"{op} {a!r} {n} {seed}", (op, a, n, seed)))
        elif op in ("fft", "ifft"):
            z = [complex(rng.uniform(-5, 5), rng.uniform(-5, 5) if rng.random() < 0.7 else 0.0) for _ in range(n)]
            cases.append((f"{op} {wcvec(z)}", (op, z)))
        elif op in ("spec", "dom"):
            x, fe = series(n, 0.05 if op == "dom" else 0.0), rate()
            cases.append((f"{op} {wvec(x)} {fe!r}", (op, x, fe)))
        elif op == "win":
            name = rng.choice(list(WINDOWS)) if rng.random() < 0.95 else rng.choice(["Kaiser", "Gauss"])
            x, corrected = series(n), rng.random() < 0.5
            cases.append((f"win {wvec(x)} {int(corrected)} {name}", (op, x, name, corrected)))
        elif op in ("lp", "hp", "bp", "bs"):
            x, fe = series(n), rate()
            order = rng.randint(1, 6) if rng.random() < 0.95 else rng.choice([0, 11])
            zp = rng.random() < 0.5
            if op in ("lp", "hp"):
                fc = rng.uniform(0.01, 0.49) * fe if rng.random() < 0.93 else rng.choice([0.0, fe / 2, fe * 0.7, -1.0])
                cases.append((f"{op} {wvec(x)} {fe!r} {fc!r} {order} {int(zp)}", (op, x, fe, (fc,), order, zp)))
            else:
                f1, f2 = sorted([rng.uniform(0.01, 0.49) * fe, rng.uniform(0.01, 0.49) * fe])
                if rng.random() < 0.08:
                    f1, f2 = f2, f1
                if rng.random() < 0.05:
                    f2 = fe
                cases.append((f"{op} {wvec(x)} {fe!r} {f1!r} {f2!r} {order} {int(zp)}", (op, x, fe, (f1, f2), order, zp)))
        elif op in ("mavg", "med"):
            x = series(n, 0.1)
            w = rng.choice([1, 2, 3, 5, 7, 20]) if rng.random() < 0.93 else rng.choice([0, -3, 4])
            if op == "med" and w % 2 == 0 and rng.random() < 0.7:
                w += 1
            cases.append((f"{op} {wvec(x)} {w}", (op, x, w)))
        elif op == "detrend":
            x = series(n)
            cases.append((f"detrend {wvec(x)}", (op, x)))
        else:
            x, y = series(n), series(rng.choice([rng.randint(0, 9), rng.randint(10, 300)]))
            cases.append((f"{op} {wvec(x)} {wvec(y)}", (op, x, y)))

    code, lines = run_bench(exe, stdin="\n".join(c[0] for c in cases) + "\n")
    assert code == 0 and len(lines) == len(cases), lines[-3:]
    seen = {"E-4": 0, "ok": 0}
    for (sent, (op, *args)), line in zip(cases, lines):
        got = parse(line)
        where = f"{sent[:200]} -> {line[:300]}"

        def expect_error(text):
            assert got[0] == "E" and got[1] == -4 and text in got[2], where
            seen["E-4"] += 1

        def expect(*want, tol=1e-9):
            assert got[0] == "OK" and len(got[1]) == len(want), where
            for g, w in zip(got[1], want):
                assert near(g, w, tol), where
            seen["ok"] += 1

        def scale(*seqs):
            finite = [abs(v) for s in seqs for v in s if math.isfinite(v)]
            return max(finite + [1.0])

        if op in ("sine", "square", "tri", "saw"):
            a, f, ph, fe, n, duty = args
            what = {"sine": "sinusoïde", "square": "signal carré", "tri": "signal triangulaire", "saw": "dents de scie"}[op]
            if op == "square" and not 0 <= duty <= 100:
                expect_error("signal carré : le rapport cyclique doit aller de 0 à 100 %")
                continue
            if fe <= 0:
                expect_error(f"{what} : la fréquence d'échantillonnage doit être positive")
                continue
            expect(wave(op, a, f, ph, fe, n, duty), tol=1e-12 * max(1.0, abs(a)))
        elif op in ("gauss", "unif"):
            a, n, seed = args
            expect(noise(op, a, n, seed), tol=1e-12 * max(1.0, a))
        elif op in ("fft", "ifft"):
            z = np.array(args[0], dtype=complex)
            want = (np.fft.fft(z) if op == "fft" else np.fft.ifft(z)) if len(z) else np.array([], dtype=complex)
            got_z = got[1][0] if got[0] == "OK" and got[1] else None
            assert got_z is not None and len(got_z) == len(want), where
            assert np.all(np.abs(got_z - want) <= 1e-9 * max(1.0, float(np.sum(np.abs(z))))), where
            seen["ok"] += 1
        elif op == "spec":
            x, fe = args
            if fe <= 0:
                expect_error("spectre d'amplitude : la fréquence d'échantillonnage doit être positive")
                continue
            a, f = spectrum(np.array(x), fe)
            expect(a, f, tol=1e-9 * scale(x, [fe]))
        elif op == "dom":
            x, fe = args
            if fe <= 0:
                expect_error("fréquence dominante : la fréquence d'échantillonnage doit être positive")
                continue
            f, a = dominant(x, fe)
            expect(f, a, tol=1e-7 * scale(x, [fe]))
        elif op == "win":
            x, name, corrected = args
            if name not in WINDOWS:
                expect_error(f"fenêtrer : « {name} » n'est pas une fenêtre connue (Hann, Hamming, Blackman, Flat top ou Rectangulaire)")
                continue
            kind, gain = WINDOWS[name]
            w = sig.get_window(kind, len(x)) if x else np.array([])
            expect(np.array(x) * w / (gain if corrected else 1.0), tol=1e-12 * scale(x) / gain)
        elif op in ("lp", "hp", "bp", "bs"):
            x, fe, freqs, order, zp = args
            what = {"lp": "filtre passe-bas", "hp": "filtre passe-haut", "bp": "filtre passe-bande", "bs": "filtre coupe-bande"}[op]
            if fe <= 0:
                expect_error(f"{what} : la fréquence d'échantillonnage doit être positive")
                continue
            names = ["fréquence de coupure"] if op in ("lp", "hp") else ["fréquence basse", "fréquence haute"]
            bad = [k for k, fc in enumerate(freqs) if not 0 < fc < fe / 2]
            if bad:
                expect_error(f"{what} : la {names[bad[0]]} doit être strictement entre 0 et fe / 2")
                continue
            if len(freqs) == 2 and not freqs[0] < freqs[1]:
                expect_error(f"{what} : la fréquence basse doit être inférieure à la fréquence haute")
                continue
            if not 1 <= order <= 10:
                expect_error(f"{what} : l'ordre doit aller de 1 à 10 ({order} reçu)")
                continue
            btype = {"lp": "lowpass", "hp": "highpass", "bp": "bandpass", "bs": "bandstop"}[op]
            sos = sig.butter(order, freqs[0] if len(freqs) == 1 else list(freqs), btype=btype, fs=fe, output="sos")
            if not x:
                want = np.array([])
            elif zp:
                want = sig.sosfiltfilt(sos, np.array(x), padlen=min(3 * taps(sos), len(x) - 1))
            else:
                want = sig.sosfilt(sos, np.array(x))
            expect(want, tol=1e-7 * scale(x))
        elif op == "mavg":
            x, w = args
            if w < 1:
                expect_error(f"moyenne glissante : la largeur doit être au moins 1 ({w} reçue)")
                continue
            with np.errstate(invalid="ignore"):
                expect(moving_average(np.array(x), w), tol=1e-9 * scale(x))
        elif op == "med":
            x, w = args
            if w < 1 or w % 2 == 0:
                expect_error(f"filtre médian : la largeur doit être un nombre impair positif ({w} reçue)")
                continue
            expect(median_filter(np.array(x), w), tol=0)
        elif op == "detrend":
            x = args[0]
            expect(sig.detrend(np.array(x)) if x else np.array([]), tol=1e-9 * scale(x))
        else:
            x, y = args
            if op == "conv":
                expect(np.convolve(x, y) if x and y else np.array([]), tol=1e-9 * scale(x) * scale(y) * max(len(x), len(y), 1))
            else:
                c = np.correlate(x, y, "full") if x and y else np.array([])
                assert got[0] == "OK" and near(got[1][0], c, 1e-9 * scale(x) * scale(y) * max(len(x), len(y), 1)), where
                lag = int(np.argmax(c)) - (len(y) - 1) if len(c) else 0
                assert got[1][1] == lag, where
                seen["ok"] += 1
    # La campagne couvre les deux issues.
    assert seen["ok"] > 1100 and seen["E-4"] > 60, seen


def test_proprietes_sur_des_signaux_longs(tmp_path):
    """Ce qu'un physicien attend : une sinusoïde retrouve son amplitude et sa fréquence, un filtre atténue de
    3 dB à sa fréquence de coupure, sans déphasage de 6 dB et sans retard, la corrélation retrouve un retard.
    Les grandes tailles passent par les chemins rapides : transformée de Bluestein, convolution par la
    transformée de Fourier, moyenne glissante recalculée de temps en temps."""
    exe = compile_bench(tmp_path, BENCH)
    sent = []

    def ask(line):
        sent.append(line)
        return len(sent) - 1

    def gain(y, f, rate, start=10000, stop=None):
        """L'amplitude de la sinusoïde de fréquence f dans y, de start à stop, par les moindres carrés."""
        part = y[start:stop]
        t = (start + np.arange(len(part))) / rate
        m = np.column_stack([np.sin(2 * np.pi * f * t), np.cos(2 * np.pi * f * t)])
        coef = np.linalg.lstsq(m, part, rcond=None)[0]
        return float(np.hypot(*coef))

    fe = 1000.0
    on_bin = wave("sine", 2.5, 50.0, 0.0, fe, 1000)
    tone = wave("sine", 1.7, 123.4, 30.0, fe, 1000) + 3.0
    noisy = tone + noise("gauss", 0.1, 1000, 7)
    q = {
        "spec": ask(f"spec {wvec(on_bin)} {fe!r}"),
        "dom": ask(f"dom {wvec(tone)} {fe!r}"),
        "dom_noisy": ask(f"dom {wvec(noisy)} {fe!r}"),
        "flattop": ask(f"win {wvec(tone - 3.0)} 1 Flat top"),
    }
    fe2 = 10000.0
    for f in (100.0, 1000.0):
        x = wave("sine", 1.0, f, 0.0, fe2, 20000)
        q[f"lp{f}"] = ask(f"lp {wvec(x)} {fe2!r} 100 4 0")
        q[f"lpz{f}"] = ask(f"lp {wvec(x)} {fe2!r} 100 4 1")
    for f in (10.0, 100.0):
        q[f"hp{f}"] = ask(f"hp {wvec(wave('sine', 1.0, f, 0.0, fe2, 20000))} {fe2!r} 100 2 0")
    for f in (2.0, 63.25, 2000.0):
        q[f"bp{f}"] = ask(f"bp {wvec(wave('sine', 1.0, f, 0.0, fe2, 20000))} {fe2!r} 20 200 2 0")
    for f in (20.0, 50.0, 100.0):
        q[f"bs{f}"] = ask(f"bs {wvec(wave('sine', 1.0, f, 0.0, fe, 20000))} {fe!r} 49 51 2 0")
    slow = wave("sine", 1.0, 5.0, 0.0, fe, 2000) + noise("gauss", 0.2, 2000, 3)
    q["causal"] = ask(f"lp {wvec(slow)} {fe!r} 20 4 0")
    q["zero"] = ask(f"lp {wvec(slow)} {fe!r} 20 4 1")
    ref = noise("gauss", 1.0, 4000, 5)
    late = np.concatenate([np.zeros(37), ref[:-37]])
    q["xcorr"] = ask(f"xcorr {wvec(late)} {wvec(ref)}")
    long_x, kernel = noise("unif", 4.0, 3000, 8), noise("unif", 1.0, 200, 9)
    q["conv"] = ask(f"conv {wvec(long_x)} {wvec(kernel)}")
    holed = long_x.copy()
    holed[1000] = float("nan")
    q["conv_nan"] = ask(f"conv {wvec(holed)} {wvec(kernel)}")
    spiky = list(noise("gauss", 1.0, 5000, 10))
    spiky[1500], spiky[3000] = float("nan"), float("inf")
    q["mavg"] = ask(f"mavg {wvec(spiky)} 10")
    q["gauss"], q["gauss2"] = ask("gauss 2 200000 11"), ask("gauss 2 200000 11")
    q["unif"] = ask("unif 3 200000 12")
    q["fresh"], q["fresh2"] = ask("gauss 1 50 0"), ask("gauss 1 50 0")
    prime = [complex(v, w) for v, w in zip(noise("gauss", 1.0, 10007, 13), noise("gauss", 1.0, 10007, 14))]
    q["fft"] = ask(f"fft {wcvec(prime)}")
    code, lines = run_bench(exe, stdin="\n".join(sent) + "\n")
    assert code == 0 and len(lines) == len(sent), lines[-3:]
    r = {name: parse(lines[k])[1] for name, k in q.items()}

    # Une sinusoïde qui tombe sur une raie : son amplitude exacte, rien ailleurs.
    a, f = r["spec"]
    assert len(a) == 501 and f[50] == 50.0 and abs(a[50] - 2.5) < 1e-12 and np.max(np.delete(a, 50)) < 1e-12
    # Entre deux raies, avec un décalage : la fréquence et l'amplitude au millième près, au centième dans le bruit.
    freq, amp = r["dom"]
    assert abs(freq - 123.4) < 1e-4 and abs(amp - 1.7) < 1e-4, (freq, amp)
    freq, amp = r["dom_noisy"]
    assert abs(freq - 123.4) < 0.01 and abs(amp - 1.7) < 0.01, (freq, amp)
    # La fenêtre Flat top corrigée mesure l'amplitude d'une sinusoïde entre deux raies à 0,2 % près (ici, mieux).
    amp_ft = float(np.max(spectrum(r["flattop"][0], fe)[0]))
    assert abs(amp_ft - 1.7) < 1.7e-3, amp_ft
    # Butterworth : −3 dB à la coupure, −6 dB sans déphasage ; 80 dB par décade à l'ordre 4.
    assert abs(gain(r["lp100.0"][0], 100, fe2) - 2 ** -0.5) < 1e-4
    assert abs(gain(r["lpz100.0"][0], 100, fe2, 5000, 15000) - 0.5) < 1e-4
    assert gain(r["lp1000.0"][0], 1000, fe2) < 1e-4
    assert abs(gain(r["hp100.0"][0], 100, fe2) - 2 ** -0.5) < 1e-4 and gain(r["hp10.0"][0], 10, fe2) < 0.011
    assert abs(gain(r["bp63.25"][0], 63.25, fe2) - 1) < 1e-3 and gain(r["bp2.0"][0], 2, fe2) < 0.11 and gain(r["bp2000.0"][0], 2000, fe2) < 0.11
    assert gain(r["bs50.0"][0], 50, fe) < 0.01 and gain(r["bs20.0"][0], 20, fe) > 0.999 and gain(r["bs100.0"][0], 100, fe) > 0.999
    # Sans déphasage, pas de retard ; le filtre causal, lui, retarde le signal.
    lag = lambda y: int(np.argmax(np.correlate(y, slow, "full"))) - (len(slow) - 1)
    assert lag(r["zero"][0]) == 0 and lag(r["causal"][0]) > 5
    # La corrélation retrouve un retard de 37 échantillons, par la transformée de Fourier.
    c, found = r["xcorr"]
    assert found == 37 and near(c, np.correlate(late, ref, "full"), 1e-8 * len(ref))
    assert near(r["conv"][0], np.convolve(long_x, kernel), 1e-8 * len(kernel) * 4)
    # Une valeur qui n'est pas un nombre ne gâte que les valeurs qu'elle touche, comme dans numpy.
    with np.errstate(invalid="ignore"):
        assert near(r["conv_nan"][0], np.convolve(holed, kernel), 1e-8 * len(kernel) * 4)
    assert int(np.isnan(r["conv_nan"][0]).sum()) == len(kernel)
    # Moyenne glissante sur 5000 valeurs : NaN et l'infini n'y restent que le temps de la fenêtre.
    with np.errstate(invalid="ignore"):
        assert near(r["mavg"][0], moving_average(np.array(spiky), 10), 1e-12 * 10)
    # Le bruit : sa moyenne, son écart type, la même suite pour la même graine, une autre pour 0.
    g = r["gauss"][0]
    assert abs(np.mean(g)) < 0.02 and abs(np.std(g) - 2) < 0.02 and np.array_equal(g, r["gauss2"][0])
    u = r["unif"][0]
    assert -3 < np.min(u) and np.max(u) < 3 and abs(np.mean(u)) < 0.02 and abs(np.std(u) - 3 / math.sqrt(3)) < 0.02
    assert not np.array_equal(r["fresh"][0], r["fresh2"][0])
    # Une taille première, par l'algorithme de Bluestein.
    X = np.fft.fft(np.array(prime))
    assert near(r["fft"][0], X, 1e-9 * float(np.sum(np.abs(prime))) / 100)


def numbers(line):
    """« [1, 2.5, -3] » ou « 4 » : les nombres écrits par « Afficher »."""
    return [float(v) for v in line.strip("[]").split(",")] if line.startswith("[") else [float(line)]


def test_les_blocs_dans_un_programme(tmp_path):
    """Les vingt blocs de la famille, dans un programme généré, sur des signaux dont le résultat se calcule
    à la main ; le bruit, le passe-bande et le coupe-bande, comparés au calcul de Python. « Transformée de
    Fourier » reçoit un tableau de flottants, converti ; « Fenêtrer » garde sa fenêtre par défaut, Hann."""
    sig = pytest.importorskip("scipy.signal")
    arr = lambda nid, v, y: node(nid, "const.f64_array", 20, y, value=v)
    num = lambda nid, v, y: const(nid, "f64", v, 20, y)
    whole = lambda nid, v, y: const(nid, "i32", v, 20, y)
    impulse = [0, 0, 4, 0, 0]
    bumpy = [0.0, 1.0, -2.0, 3.5, 0.5, 2.0, -1.0, 0.0, 1.5, 2.5, -0.5, 1.0]
    nodes = [
        num("two", 2, 20), num("one", 1, 60), num("zero", 0, 100), num("twelve", 12, 140), num("eight", 8, 180), num("four", 4, 220),
        num("q25", 25, 260), num("fifty", 50, 300), num("thousand", 1000, 340), num("f3", 3, 380),
        whole("n3", 3, 420), whole("n8", 8, 460), whole("n4", 4, 500), whole("n1000", 1000, 540), whole("seed", 27, 580), whole("o1", 1, 620),
        whole("w2", 2, 660), whole("w3", 3, 700), const("no", "bool", False, 20, 740), const("yes", "bool", True, 20, 780),
        arr("ramp", [1, 2, 3, 4], 820), arr("ones", [1, 1, 1, 1], 860), arr("quarter", [0, 1, 0, -1], 900), arr("imp", impulse, 940),
        arr("avg", [1, 2, 3, 4, 5], 980), arr("spiky", [1, 9, 2, 3, 100, 4, 5], 1020), arr("line", [1, 0, 5], 1060),
        arr("cx", [1, 2, 3], 1100), arr("ch", [0, 1, 0.5], 1140), arr("late", [0, 0, 1, 2, 1], 1180), arr("pulse", [1, 2, 1], 1220),
        arr("bumpy", bumpy, 1260), num("fe100", 100, 1300), num("b1", 10, 1340), num("b2", 20, 1380),
    ]
    wires, rows = [], []

    def block(nid, type, inputs, outs=("out",)):
        rows.append((nid, type, inputs, outs))

    block("s1", "sig.sine", {"a": "two", "f": "one", "ph": "zero", "fe": "twelve", "n": "n3"})
    block("s2", "sig.square", {"a": "one", "f": "one", "duty": "q25", "fe": "eight", "n": "n8"})
    block("s3", "sig.triangle", {"a": "one", "f": "one", "fe": "eight", "n": "n8"})
    block("s4", "sig.sawtooth", {"a": "one", "f": "one", "fe": "four", "n": "n4"})
    block("s5", "sig.gauss", {"sd": "two", "n": "n3", "seed": "seed"})
    block("s6", "sig.uniform", {"a": "two", "n": "n3", "seed": "seed"})
    block("s7", "sig.fft", {"x": "ramp"})
    block("s8", "sig.ifft", {})
    block("s9", "sig.window", {"x": "ones", "corr": "no"})
    block("s10", "sig.spectrum", {"x": "quarter", "fe": "four"}, ("amp", "freq"))
    block("s11", "sig.sine", {"a": "f3", "f": "fifty", "fe": "thousand", "n": "n1000"}, ())
    block("s12", "sig.tone", {"fe": "thousand"}, ("f", "a"))
    block("s13", "sig.lowpass", {"x": "imp", "fe": "four", "fc": "one", "order": "o1"})
    block("s14", "sig.highpass", {"x": "imp", "fe": "four", "fc": "one", "order": "o1"})
    block("s15", "sig.bandpass", {"x": "bumpy", "fe": "fe100", "f1": "b1", "f2": "b2"})
    block("s16", "sig.bandstop", {"x": "bumpy", "fe": "fe100", "f1": "b1", "f2": "b2", "zp": "yes"})
    block("s17", "sig.movavg", {"x": "avg", "width": "w2"})
    block("s18", "sig.median", {"x": "spiky", "width": "w3"})
    block("s19", "sig.detrend", {"x": "line"})
    block("s20", "sig.convolve", {"x": "cx", "h": "ch"})
    block("s21", "sig.xcorr", {"x": "late", "y": "pulse"}, ("c", "lag"))
    y, w = 20, 100
    for nid, type, inputs, outs in rows:
        nodes.append(node(nid, type, 300, y))
        for pin, src in inputs.items():
            wires.append(wire(w, (src, "out"), (nid, pin)))
            w += 1
        for k, o in enumerate(outs):
            nodes.append(show(f"{nid}s{k}", 600, y + 30 * k))
            wires.append(wire(w, (nid, o), (f"{nid}s{k}", "x")))
            w += 1
        y += 30 * len(outs) + 20
    wires.append(wire(w, ("s7", "out"), ("s8", "x")))           # la transformée inverse de la transformée
    wires.append(wire(w + 1, ("s11", "out"), ("s12", "x")))     # la fréquence dominante d'une sinusoïde
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    lines = program_output(out)
    assert len(lines) == 23, lines
    exact = {
        0: "[0, 1, 1.73205080756888]", 1: "[1, 1, -1, -1, -1, -1, -1, -1]", 2: "[0, 0.5, 1, 0.5, 0, -0.5, -1, -0.5]", 3: "[0, 0.5, -1, -0.5]",
        6: "[10+0i, -2+2i, -2+0i, -2-2i]", 7: "[1+0i, 2+0i, 3+0i, 4+0i]", 8: "[0, 0.5, 1, 0.5]", 9: "[0, 1, 0]", 10: "[0, 1, 2]",
        11: "50", 12: "3", 17: "[1, 1.5, 2.5, 3.5, 4.5]", 18: "[5, 2, 3, 3, 4, 5, 4.5]",
        19: "[1, -2, 1]", 20: "[0, 1, 2.5, 4, 1.5]", 21: "[0, 0, 1, 4, 6, 4, 1]", 22: "2",
    }
    for k, text in exact.items():
        assert lines[k] == text, (k, lines[k], text)
    # Coupure au quart de fe, ordre 1 : la moyenne des deux dernières valeurs, ou leur demi-différence (la
    # tangente de π / 4 n'étant pas exacte, à l'arrondi près).
    assert np.allclose(numbers(lines[13]), [0, 0, 2, 2, 0], rtol=0, atol=1e-12)
    assert np.allclose(numbers(lines[14]), [0, 0, 2, -2, 0], rtol=0, atol=1e-12)
    # Le bruit : la suite que donne la graine 27, à l'arrondi de l'affichage près.
    assert np.allclose(numbers(lines[4]), noise("gauss", 2.0, 3, 27), rtol=1e-13)
    assert np.allclose(numbers(lines[5]), noise("unif", 2.0, 3, 27), rtol=1e-13)
    bp = sig.sosfilt(sig.butter(2, [10, 20], btype="bandpass", fs=100, output="sos"), bumpy)
    bs_sos = sig.butter(2, [10, 20], btype="bandstop", fs=100, output="sos")
    bs = sig.sosfiltfilt(bs_sos, bumpy, padlen=min(3 * taps(bs_sos), len(bumpy) - 1))
    assert np.allclose(numbers(lines[15]), bp, atol=1e-13) and np.allclose(numbers(lines[16]), bs, atol=1e-13)
    cpp = (tmp_path / "P" / "build" / "gen" / "vi_Main.cpp").read_text(encoding="utf-8")
    assert '#include "fl_signal.h"' in cpp
    assert 'flrt::windowed(f64_array_ones, std::string("Hann"), ' in cpp or 'flrt::windowed(f64_array_ones, "Hann", ' in cpp, cpp
    strict(d)


def test_les_erreurs_attrapees(tmp_path):
    """Une coupure au-delà de fe / 2, une fenêtre inconnue, une largeur paire : trois gestions d'erreur les
    attrapent, avec leur code (−4) et leur message."""
    def guarded(nid, y, body):
        handler = ([show(nid + "c", 60, 20), show(nid + "m", 60, 80)],
                   [wire(nid + "w1", (nid, "code"), (nid + "c", "x")), wire(nid + "w2", (nid, "message"), (nid + "m", "x"))])
        return struct(nid, "try", 20, y, 620, 220, frames=[body, handler, ([], [])])

    t1 = guarded("T1", 20, ([node("x", "const.f64_array", 20, 20, value=[1, 2, 3]), const("fc", "f64", 600, 20, 80), node("f", "sig.lowpass", 180, 20),
                             show("s", 400, 20)],
                            [wire(1, ("x", "out"), ("f", "x")), wire(2, ("fc", "out"), ("f", "fc")), wire(3, ("f", "out"), ("s", "x"))]))
    t2 = guarded("T2", 300, ([node("x2", "const.f64_array", 20, 20, value=[1, 2]), const("w", "string", "Kaiser", 20, 80), node("g", "sig.window", 180, 20),
                              show("s2", 400, 20)],
                             [wire(4, ("x2", "out"), ("g", "x")), wire(5, ("w", "out"), ("g", "w")), wire(6, ("g", "out"), ("s2", "x"))]))
    t3 = guarded("T3", 580, ([node("x3", "const.f64_array", 20, 20, value=[1, 2]), const("k", "i32", 4, 20, 80), node("m", "sig.median", 180, 20),
                              show("s3", 400, 20)],
                             [wire(7, ("x3", "out"), ("m", "x")), wire(8, ("k", "out"), ("m", "width")), wire(9, ("m", "out"), ("s3", "x"))]))
    code, out, d = run_project(tmp_path, {"Main": ([t1, t2, t3], [])})
    assert code == 0, out
    assert program_output(out) == [
        "-4", "filtre passe-bas : la fréquence de coupure doit être strictement entre 0 et fe / 2 = 500 Hz (600 reçue)",
        "-4", "fenêtrer : « Kaiser » n'est pas une fenêtre connue (Hann, Hamming, Blackman, Flat top ou Rectangulaire)",
        "-4", "filtre médian : la largeur doit être un nombre impair positif (4 reçue)",
    ]
    strict(d)


def test_types_dans_le_signal(tmp_path):
    """Un tableau d'entiers se filtre, un tableau de flottants entre dans la transformée de Fourier ; un
    spectre complexe sur un filtre, un nombre sur le signal d'un spectre, sont des erreurs de type."""
    nodes = [node("ints", "const.i32_array", 20, 20, value=[1, 4, 9, 16]), node("lp", "sig.lowpass", 160, 20), show("s1", 320, 20),
             node("v", "const.f64_array", 20, 100, value=[1, 2]), node("ft", "sig.fft", 160, 100), node("lp2", "sig.lowpass", 300, 100), show("s2", 440, 100),
             const("one", "f64", 1, 20, 180), node("sp", "sig.spectrum", 160, 180), show("s3", 320, 180)]
    wires = [wire(1, ("ints", "out"), ("lp", "x")), wire(2, ("lp", "out"), ("s1", "x")),
             wire(3, ("v", "out"), ("ft", "x")), wire(4, ("ft", "out"), ("lp2", "x")), wire(5, ("lp2", "out"), ("s2", "x")),
             wire(6, ("one", "out"), ("sp", "x")), wire(7, ("sp", "amp"), ("s3", "x"))]
    code, out = check(tmp_path, {"Main": (nodes, wires)})
    assert code == 1
    assert "Types incompatibles sur l'entrée « signal » de « Filtre passe-bas » : attendu tableau de flottants (DBL), reçu tableau de complexes (CDB)." in out
    assert "Types incompatibles sur l'entrée « signal » de « Spectre d'amplitude » : attendu tableau de flottants (DBL), reçu flottant (DBL)." in out
    assert "[Main / lp]" not in out         # un tableau d'entiers se filtre
    assert "[Main / ft]" not in out         # un tableau de flottants entre dans la transformée
