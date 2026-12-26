// banc_video.cpp — l'AVI de fl::vid (la famille Vidéo, 0.51), en ligne de commande, pour que tests/test_video_transport.py
// le compare à FFmpeg et à OpenCV. Une image s'échange en « brut », comme dans banc_image.cpp : la largeur et la hauteur
// (deux entiers de 32 bits, petit-boutistes), puis les pixels RVBA.
//
//   ecrire <vidéo> <cadence> <qualité> <images> <largeur> <hauteur>   écrit une mire qui bouge (motif() ci-dessous)
//   ajouter <vidéo> <cadence> <qualité> <brut>…                        écrit ces images
//   info <vidéo>                                                       « largeur hauteur cadence images durée codec »
//   lire <vidéo> <rang> <brut>                                         une image (rang −1 : la suivante, depuis 0)
//   tout <vidéo> <dossier>                                             chaque image, dans l'ordre, en <dossier>/<rang>.raw
//   suite <vidéo> <rang>…                                              lit ces rangs à la suite et dit les rangs rendus
//   abandon <vidéo> <cadence> <qualité> <images> <largeur> <hauteur>  comme « ecrire », puis s'arrête net, sans fermer
//                                                                      (le tampon de stdio vidé, comme le noyau le
//                                                                      ferait d'un fichier écrit par write())
//
// Un échec écrit « ECHEC: » et le message (« ECHEC-FICHIER: » pour une erreur de fichier, « NON-AVI » si ce n'est pas un
// AVI que Filaire lit, avec le codec), et rend 1. Compilé avec -DFL_AVI_SEGMENT_LIMIT=n, l'écriture change de segment
// RIFF tous les n octets au lieu d'un gigaoctet : de quoi essayer l'OpenDML sans écrire un gigaoctet.
#include "video_transport.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

using namespace fl::vid;

static std::vector<std::uint8_t> slurp(const char* p)
{
    std::ifstream f(p, std::ios::binary);
    return std::vector<std::uint8_t>((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}
static void spit(const std::string& p, const std::vector<std::uint8_t>& v)
{
    std::ofstream f(p, std::ios::binary);
    f.write(reinterpret_cast<const char*>(v.data()), static_cast<std::streamsize>(v.size()));
}
static Raster readRaw(const char* p)
{
    std::vector<std::uint8_t> v = slurp(p);
    Raster r;
    std::memcpy(&r.width, v.data(), 4);
    std::memcpy(&r.height, v.data() + 4, 4);
    r.rgba.assign(v.begin() + 8, v.end());
    return r;
}
static void writeRaw(const std::string& p, const Raster& r)
{
    std::vector<std::uint8_t> v(8);
    std::memcpy(v.data(), &r.width, 4);
    std::memcpy(v.data() + 4, &r.height, 4);
    v.insert(v.end(), r.rgba.begin(), r.rgba.end());
    spit(p, v);
}

// La mire de l'image k : un dégradé (rouge selon x, vert selon y, bleu selon k) et un carré blanc qui se déplace.
static Raster motif(int w, int h, int k)
{
    Raster r;
    r.width = w;
    r.height = h;
    r.rgba.resize(static_cast<std::size_t>(w) * static_cast<std::size_t>(h) * 4);
    const int s = w / 5 > 0 ? w / 5 : 1;
    const int sx = (k * 7) % (w - s > 0 ? w - s : 1), sy = (k * 3) % (h - s > 0 ? h - s : 1);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            std::uint8_t* p = &r.rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(w) + static_cast<std::size_t>(x)) * 4];
            const bool square = x >= sx && x < sx + s && y >= sy && y < sy + s;
            p[0] = square ? 255 : static_cast<std::uint8_t>(w > 1 ? x * 255 / (w - 1) : 0);
            p[1] = square ? 255 : static_cast<std::uint8_t>(h > 1 ? y * 255 / (h - 1) : 0);
            p[2] = square ? 255 : static_cast<std::uint8_t>((k * 37) % 256);
            p[3] = 255;
        }
    return r;
}

static std::unique_ptr<VideoReader> open(const char* path)
{
    std::string unsupported;
    std::unique_ptr<VideoReader> v = detail::openAvi(path, unsupported);
    if (!v) {
        std::printf("NON-AVI %s\n", unsupported.c_str());
        std::exit(1);
    }
    return v;
}

int main(int argc, char** argv)
{
    if (argc < 3) return 2;
    const std::string cmd = argv[1];
    try {
        if (cmd == "ecrire" && argc >= 8) {
            auto v = createVideo(argv[2], std::atof(argv[3]), std::atoi(argv[4]));
            const int n = std::atoi(argv[5]), w = std::atoi(argv[6]), h = std::atoi(argv[7]);
            for (int k = 0; k < n; ++k) v->add(motif(w, h, k));
            v->close();
            std::printf("%lld\n", static_cast<long long>(v->frames()));
        } else if (cmd == "abandon" && argc >= 8) {
            auto v = createVideo(argv[2], std::atof(argv[3]), std::atoi(argv[4]));
            const int n = std::atoi(argv[5]), w = std::atoi(argv[6]), h = std::atoi(argv[7]);
            for (int k = 0; k < n; ++k) v->add(motif(w, h, k));
            std::fflush(nullptr);
            std::_Exit(0);
        } else if (cmd == "ajouter" && argc >= 5) {
            auto v = createVideo(argv[2], std::atof(argv[3]), std::atoi(argv[4]));
            for (int i = 5; i < argc; ++i) v->add(readRaw(argv[i]));
            v->close();
        } else if (cmd == "info") {
            auto v = open(argv[2]);
            std::printf("%d %d %.6f %lld %.6f %s\n", v->width(), v->height(), v->fps(), static_cast<long long>(v->frames()), v->duration(),
                        v->codec().c_str());
        } else if (cmd == "lire" && argc >= 5) {
            auto v = open(argv[2]);
            Raster r;
            std::int64_t number = -1;
            if (!v->read(std::atoll(argv[3]), r, number)) {
                std::printf("FIN\n");
                return 0;
            }
            writeRaw(argv[4], r);
            std::printf("%lld\n", static_cast<long long>(number));
        } else if (cmd == "tout" && argc >= 4) {
            auto v = open(argv[2]);
            Raster r;
            std::int64_t number = -1, n = 0;
            while (v->read(-1, r, number)) {
                writeRaw(std::string(argv[3]) + "/" + std::to_string(number) + ".raw", r);
                ++n;
            }
            std::printf("%lld\n", static_cast<long long>(n));
        } else if (cmd == "suite") {
            auto v = open(argv[2]);
            Raster r;
            for (int i = 3; i < argc; ++i) {
                std::int64_t number = -1;
                const bool ok = v->read(std::atoll(argv[i]), r, number);
                std::printf("%s%lld", i > 3 ? " " : "", ok ? static_cast<long long>(number) : -1LL);
            }
            std::printf("\n");
        } else {
            return 2;
        }
    } catch (const FileFailure& e) {
        std::printf("ECHEC-FICHIER: %s\n", e.what());
        return 1;
    } catch (const Failure& e) {
        std::printf("ECHEC: %s\n", e.what());
        return 1;
    } catch (const fl::img::Failure& e) {
        std::printf("ECHEC: %s\n", e.what());
        return 1;
    }
    return 0;
}
