// banc_video_fuzz.cpp — des fichiers AVI abîmés au hasard (octets changés, retirés, ajoutés, mots de 32 bits remplacés
// par des valeurs limites, morceaux d'un autre fichier recopiés, fichier coupé), ouverts et lus par fl::vid (0.51) :
// compilé sous ASan et UBSan par tests/test_video_transport.py, il ne doit jamais rien lire ni écrire hors de ses tampons,
// ni planter, ni s'attarder (une alarme de dix secondes par fichier). Une vidéo ouverte dit une taille, une cadence, une
// durée et un codec possibles ; chaque image lue a la taille qu'elle dit ; un fichier refusé lève Failure.
//
//   banc_video_fuzz <essais> <graine> <fichier de travail> <avi>…
#include "video_transport.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <iterator>
#include <memory>
#include <new>
#include <random>
#include <string>
#include <vector>
#include <unistd.h>

int main(int argc, char** argv)
{
    if (argc < 5) return 2;
    const long iterations = std::atol(argv[1]);
    std::mt19937 rng(static_cast<unsigned>(std::atoi(argv[2])));
    const std::string work = argv[3];
    std::vector<std::vector<std::uint8_t>> seeds;
    for (int i = 4; i < argc; ++i) {
        std::ifstream f(argv[i], std::ios::binary);
        seeds.emplace_back((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    }
    static const std::uint32_t limits[] = {0u, 1u, 2u, 3u, 4u, 7u, 8u, 0x7Fu, 0xFFu, 0x100u, 0x7FFFu, 0xFFFFu, 0x10000u,
                                           0x7FFFFFFFu, 0x80000000u, 0xFFFFFFFFu, 0xFFFFFFFEu, 0xFFFFFFF8u, 0x40000000u};
    long opened = 0, refused = 0, unsupported = 0, frames = 0, otherSize = 0;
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
            } else if (kind == 2) {
                d[at] = static_cast<std::uint8_t>(rng() % 2 ? 0xFF : 0x00);
            } else if (kind == 3 && at + 4 < d.size()) {
                d.erase(d.begin() + static_cast<long>(at), d.begin() + static_cast<long>(at + 1 + rng() % 4));
            } else if (kind == 4) {
                d.insert(d.begin() + static_cast<long>(at), static_cast<std::uint8_t>(rng()));
            } else if (kind >= 5 && kind <= 7) {
                // Un mot de 32 bits (à une adresse paire, comme les champs d'un AVI) : une valeur limite, un peu plus ou un
                // peu moins, ou une taille qui mène vers la fin du fichier ou au-delà.
                const std::size_t p = (std::min)(at & ~std::size_t(1), d.size() - 4);
                std::uint32_t v = std::uint32_t(d[p]) | std::uint32_t(d[p + 1]) << 8 | std::uint32_t(d[p + 2]) << 16 |
                                  std::uint32_t(d[p + 3]) << 24;
                if (kind == 5) v = limits[rng() % (sizeof limits / sizeof limits[0])];
                else if (kind == 6) v = v + static_cast<std::uint32_t>(static_cast<int>(rng() % 33) - 16);
                else v = static_cast<std::uint32_t>(rng() % 2 ? d.size() - p : rng() % (d.size() + 64));
                for (std::size_t b = 0; b < 4; ++b) d[p + b] = static_cast<std::uint8_t>(v >> (8 * b));
            } else if (kind == 8) {
                const std::vector<std::uint8_t>& o = seeds[rng() % seeds.size()];
                const std::size_t from = rng() % o.size(), len = 1 + rng() % 64;
                for (std::size_t j = 0; j < len && from + j < o.size() && at + j < d.size(); ++j) d[at + j] = o[from + j];
            } else {
                d[at] = static_cast<std::uint8_t>(d[at] + 1);
            }
        }
        if (rng() % 9 == 0 && d.size() > 2) d.resize(rng() % d.size());
        {
            std::ofstream f(work, std::ios::binary | std::ios::trunc);
            f.write(reinterpret_cast<const char*>(d.data()), static_cast<std::streamsize>(d.size()));
        }
        alarm(10);
        const auto start = std::chrono::steady_clock::now();
        try {
            std::unique_ptr<fl::vid::VideoReader> r = fl::vid::openVideo(work);
            ++opened;
            const int w = r->width(), h = r->height();
            const double fps = r->fps(), seconds = r->duration();
            const std::int64_t count = r->frames();
            const std::string codec = r->codec();
            if (w <= 0 || h <= 0 || !(fps > 0) || count < 0 || !(seconds >= 0) || codec.empty()) {
                std::printf("essai %ld : vidéo impossible : %d × %d, %g i/s, %lld images, %g s, « %s »\n", it, w, h, fps,
                            static_cast<long long>(count), seconds, codec.c_str());
                return 1;
            }
            fl::vid::Raster image;
            std::int64_t number = -1, last = -1;
            for (int k = 0; k < 40; ++k) {
                try {
                    if (!r->read(-1, image, number)) break;
                } catch (const fl::vid::Failure&) {
                    ++refused;
                    break;
                } catch (const fl::img::Failure&) {
                    std::printf("essai %ld : une fl::img::Failure n'est pas traduite\n", it);
                    return 1;
                }
                if (image.width <= 0 || image.height <= 0 ||
                    image.rgba.size() != std::size_t(image.width) * std::size_t(image.height) * 4) {
                    std::printf("essai %ld : image impossible : %d × %d, %zu octets\n", it, image.width, image.height, image.rgba.size());
                    return 1;
                }
                if (image.width != w || image.height != h) ++otherSize;
                if (number <= last) {
                    std::printf("essai %ld : le rang recule (%lld après %lld)\n", it, static_cast<long long>(number), static_cast<long long>(last));
                    return 1;
                }
                last = number;
                ++frames;
            }
            // Quelques images au hasard, dans la vidéo et un peu au-delà.
            for (int k = 0; k < 4; ++k) {
                const std::int64_t index = static_cast<std::int64_t>(rng() % static_cast<unsigned>(count + 4)) - 1;
                try {
                    r->read(index, image, number);
                } catch (const fl::vid::Failure&) {
                    ++refused;
                }
            }
            r->close();
            r->close();
        } catch (const fl::vid::Unsupported&) {
            ++unsupported;
        } catch (const fl::vid::Failure&) {
            ++refused;
        } catch (const std::exception& e) {
            std::printf("essai %ld : exception imprévue : %s\n", it, e.what());
            return 1;
        }
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        if (s > slowest) slowest = s;
    }
    alarm(0);
    std::printf("%ld ouverts, %ld refus, %ld non pris en charge, %ld images, %ld d'une autre taille ; le plus long : %.2f s\n",
                opened, refused, unsupported, frames, otherSize, slowest);
    return 0;
}
