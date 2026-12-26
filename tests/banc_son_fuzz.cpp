// banc_son_fuzz.cpp — des fichiers WAV abîmés au hasard (octets changés, retirés, ajoutés, mots de 16 et 32 bits remplacés
// par des valeurs limites, morceaux d'un autre fichier recopiés, fichier coupé), lus par fl::snd (0.52) : compilé sous ASan
// et UBSan par tests/test_son_transport.py, il ne doit jamais rien lire ni écrire hors de ses tampons, ni planter, ni
// s'attarder (une alarme de dix secondes par fichier). Un son lu a une fréquence, des voies et des échantillons possibles,
// et se réécrit ; un fichier refusé lève Failure.
//
//   banc_son_fuzz <essais> <graine> <wav>…
#include "sound_transport.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <iterator>
#include <random>
#include <string>
#include <vector>
#include <unistd.h>

int main(int argc, char** argv)
{
    if (argc < 4) return 2;
    const long iterations = std::atol(argv[1]);
    std::mt19937 rng(static_cast<unsigned>(std::atoi(argv[2])));
    std::vector<std::vector<std::uint8_t>> seeds;
    for (int i = 3; i < argc; ++i) {
        std::ifstream f(argv[i], std::ios::binary);
        seeds.emplace_back((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    }
    static const std::uint32_t limits[] = {0u, 1u, 2u, 3u, 4u, 6u, 7u, 8u, 16u, 18u, 22u, 24u, 32u, 40u, 64u, 0x7Fu, 0xFFu, 0x100u, 0x7FFFu, 0xFFFEu,
                                           0xFFFFu, 0x10000u, 0x7FFFFFFFu, 0x80000000u, 0xFFFFFFFFu, 0xFFFFFFFEu};
    long read = 0, refused = 0;
    double slowest = 0;
    for (long it = 0; it < iterations; ++it) {
        std::vector<std::uint8_t> d = seeds[rng() % seeds.size()];
        const int n = 1 + static_cast<int>(rng() % 6);
        for (int k = 0; k < n && d.size() > 8; ++k) {
            const int kind = static_cast<int>(rng() % 10);
            const std::size_t at = rng() % d.size();
            if (kind == 0) {
                d[at] = static_cast<std::uint8_t>(rng());
            } else if (kind == 1) {
                d[at] ^= static_cast<std::uint8_t>(1u << (rng() % 8));
            } else if (kind == 2 && at + 4 < d.size()) {
                d.erase(d.begin() + static_cast<long>(at), d.begin() + static_cast<long>(at + 1 + rng() % 4));
            } else if (kind == 3) {
                d.insert(d.begin() + static_cast<long>(at), static_cast<std::uint8_t>(rng()));
            } else if (kind >= 4 && kind <= 6) {
                // Un mot de 32 bits, ou de 16 (les champs d'un en-tête WAV ont l'un ou l'autre), dans les 80 premiers
                // octets le plus souvent : une valeur limite, un peu plus ou un peu moins, ou une taille vers la fin.
                const std::size_t p0 = rng() % 3 ? rng() % (std::min<std::size_t>)(d.size(), 80) : at;
                const std::size_t p = (std::min)(p0 & ~std::size_t(1), d.size() - 4);
                const bool word16 = rng() % 2;
                std::uint32_t v = word16 ? std::uint32_t(d[p]) | std::uint32_t(d[p + 1]) << 8
                                         : std::uint32_t(d[p]) | std::uint32_t(d[p + 1]) << 8 | std::uint32_t(d[p + 2]) << 16 | std::uint32_t(d[p + 3]) << 24;
                if (kind == 4) v = limits[rng() % (sizeof limits / sizeof limits[0])];
                else if (kind == 5) v = v + static_cast<std::uint32_t>(static_cast<int>(rng() % 33) - 16);
                else v = static_cast<std::uint32_t>(rng() % 2 ? d.size() - p : rng() % (d.size() + 64));
                for (std::size_t b = 0; b < (word16 ? 2u : 4u); ++b) d[p + b] = static_cast<std::uint8_t>(v >> (8 * b));
            } else if (kind == 7) {
                const std::vector<std::uint8_t>& o = seeds[rng() % seeds.size()];
                const std::size_t from = rng() % o.size(), len = 1 + rng() % 64;
                for (std::size_t j = 0; j < len && from + j < o.size() && at + j < d.size(); ++j) d[at + j] = o[from + j];
            } else {
                d[at] = static_cast<std::uint8_t>(d[at] + 1);
            }
        }
        if (rng() % 9 == 0 && d.size() > 2) d.resize(rng() % d.size());
        alarm(10);
        const auto start = std::chrono::steady_clock::now();
        try {
            const fl::snd::Clip c = fl::snd::decodeWav(d.data(), d.size());
            if (c.rate < 1 || c.rate > fl::snd::kMaxRate || c.channels < 1 || c.channels > fl::snd::kMaxChannels ||
                c.samples.size() % static_cast<std::size_t>(c.channels) != 0) {
                std::printf("essai %ld : son impossible : %d Hz, %d voies, %zu échantillons\n", it, c.rate, c.channels, c.samples.size());
                return 1;
            }
            // Un son lu se réécrit, et se relit à l'identique en flottants.
            const std::vector<std::uint8_t> w = fl::snd::encodeWav(c, fl::snd::WavFormat::Float32);
            const fl::snd::Clip back = fl::snd::decodeWav(w.data(), w.size());
            if (back.rate != c.rate || back.channels != c.channels || back.samples.size() != c.samples.size()) {
                std::printf("essai %ld : réécrit, il ne se relit pas pareil\n", it);
                return 1;
            }
            ++read;
        } catch (const fl::snd::Failure&) {
            ++refused;
        } catch (const std::exception& e) {
            std::printf("essai %ld : exception imprévue : %s\n", it, e.what());
            return 1;
        }
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        if (s > slowest) slowest = s;
    }
    alarm(0);
    std::printf("%ld lus, %ld refus ; le plus long : %.2f s\n", read, refused, slowest);
    return 0;
}
