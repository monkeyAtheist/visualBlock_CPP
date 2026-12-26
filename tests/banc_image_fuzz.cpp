// banc_image_fuzz.cpp — des fichiers PNG, BMP et JPEG abîmés au hasard (octets changés, retirés, ajoutés, fichier coupé),
// décodés par fl::img : compilé sous ASan et UBSan par tests/test_image_transport.py, il ne doit jamais rien lire ni
// écrire hors de ses tampons, ni planter. Une image décodée a la taille qu'elle dit ; un fichier refusé lève Failure.
//
//   banc_image_fuzz <essais> <graine> <fichier>…
#include "image_transport.h"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <random>
#include <string>
#include <vector>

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
    long ok = 0, refused = 0;
    for (long it = 0; it < iterations; ++it) {
        std::vector<std::uint8_t> d = seeds[rng() % seeds.size()];
        const int kind = static_cast<int>(rng() % 6);
        const int n = 1 + static_cast<int>(rng() % 8);
        for (int k = 0; k < n && !d.empty(); ++k) {
            const std::size_t at = rng() % d.size();
            if (kind == 0) d[at] = static_cast<std::uint8_t>(rng());
            else if (kind == 1) d[at] ^= static_cast<std::uint8_t>(1u << (rng() % 8));
            else if (kind == 2) d[at] = static_cast<std::uint8_t>(rng() % 2 ? 0xFF : 0x00);
            else if (kind == 3 && at + 4 < d.size()) d.erase(d.begin() + static_cast<long>(at), d.begin() + static_cast<long>(at + 1 + rng() % 4));
            else if (kind == 4) d.insert(d.begin() + static_cast<long>(at), static_cast<std::uint8_t>(rng()));
            else d[at] = static_cast<std::uint8_t>(d[at] + 1);
        }
        if (rng() % 7 == 0 && d.size() > 2) d.resize(rng() % d.size());
        try {
            fl::img::Raster r = fl::img::decode(d.data(), d.size());
            if (r.rgba.size() != static_cast<std::size_t>(r.width) * static_cast<std::size_t>(r.height) * 4) {
                std::printf("taille incohérente\n");
                return 1;
            }
            ++ok;
        } catch (const fl::img::Failure&) {
            ++refused;
        }
    }
    std::printf("%ld lus, %ld refusés\n", ok, refused);
    return 0;
}
