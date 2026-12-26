// banc_image.cpp — les codecs et les traitements de fl::img (la famille Image, 0.50), en ligne de commande, pour que
// tests/test_image_transport.py les compare à zlib, à PIL et à numpy. Une image s'échange en « brut » : la largeur et la
// hauteur (deux entiers de 32 bits, petit-boutistes), puis les pixels RVBA.
//
//   dec <fichier> <brut>                  décode un PNG, un BMP ou un JPEG
//   enc png|bmp|jpg <brut> <fichier> [q]   encode
//   zc <fichier> <sortie>, zd <fichier> <sortie> <taille>   zlib : compresse, décompresse
//   op <traitement> <brut> <brut> …       un traitement (resize, crop, rotate, flip, gray, thr, bc, blur, edges, neg, paste,
//                                         compare, hist, rect, line)
//
// Un échec écrit « ECHEC: » et le message, et rend 1.
#include "image_transport.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

using namespace fl::img;

static std::vector<std::uint8_t> slurp(const char* p)
{
    std::ifstream f(p, std::ios::binary);
    return std::vector<std::uint8_t>((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}
static void spit(const char* p, const std::vector<std::uint8_t>& v)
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
static void writeRaw(const char* p, const Raster& r)
{
    std::vector<std::uint8_t> v(8);
    std::memcpy(v.data(), &r.width, 4);
    std::memcpy(v.data() + 4, &r.height, 4);
    v.insert(v.end(), r.rgba.begin(), r.rgba.end());
    spit(p, v);
}

int main(int argc, char** argv)
{
    if (argc < 2) return 2;
    const std::string cmd = argv[1];
    try {
        if (cmd == "dec") {
            std::vector<std::uint8_t> v = slurp(argv[2]);
            writeRaw(argv[3], decode(v.data(), v.size()));
        } else if (cmd == "enc") {
            const std::string fmt = argv[2];
            Raster r = readRaw(argv[3]);
            if (fmt == "png") spit(argv[4], encodePng(r));
            else if (fmt == "bmp") spit(argv[4], encodeBmp(r));
            else spit(argv[4], encodeJpeg(r, argc > 5 ? std::atoi(argv[5]) : 90));
        } else if (cmd == "zc") {
            std::vector<std::uint8_t> v = slurp(argv[2]);
            spit(argv[3], zlibCompress(v.data(), v.size()));
        } else if (cmd == "zd") {
            std::vector<std::uint8_t> v = slurp(argv[2]);
            spit(argv[3], zlibDecompress(v.data(), v.size(), static_cast<std::size_t>(std::atoll(argv[4]))));
        } else if (cmd == "op") {
            const std::string op = argv[2];
            Raster r = readRaw(argv[3]);
            const char* out = argv[4];
            auto I = [&](int k) { return std::atoi(argv[5 + k]); };
            auto D = [&](int k) { return std::atof(argv[5 + k]); };
            if (op == "resize") writeRaw(out, resize(r, I(0), I(1), I(2) != 0));
            else if (op == "crop") writeRaw(out, crop(r, I(0), I(1), I(2), I(3)));
            else if (op == "rotate") writeRaw(out, rotate(r, I(0)));
            else if (op == "flip") writeRaw(out, flip(r, I(0) != 0));
            else if (op == "gray") writeRaw(out, grayscale(r));
            else if (op == "thr") {
                int used = 0;
                writeRaw(out, threshold(r, I(0), &used));
                std::printf("%d\n", used);
            } else if (op == "bc") writeRaw(out, brightnessContrast(r, D(0), D(1)));
            else if (op == "blur") writeRaw(out, blur(r, D(0)));
            else if (op == "edges") writeRaw(out, edges(r));
            else if (op == "neg") writeRaw(out, negative(r));
            else if (op == "paste") writeRaw(out, paste(r, readRaw(argv[5]), std::atoi(argv[6]), std::atoi(argv[7])));
            else if (op == "compare") {
                Difference d = compare(r, readRaw(argv[5]));
                writeRaw(out, d.image);
                std::printf("%.6f %d %d\n", d.mean, d.maximum, d.pixels);
            } else if (op == "hist") {
                std::vector<std::uint32_t> h = histogram(r, I(0));
                for (std::uint32_t v : h) std::printf("%u ", v);
                std::printf("\n");
            } else if (op == "rect") writeRaw(out, drawRectangle(r, I(0), I(1), I(2), I(3), static_cast<std::uint32_t>(std::strtoul(argv[11], nullptr, 0)), I(4) != 0, I(5)));
            else if (op == "line") writeRaw(out, drawLine(r, I(0), I(1), I(2), I(3), static_cast<std::uint32_t>(std::strtoul(argv[10], nullptr, 0)), I(4)));
            else return 3;
        } else if (cmd == "blank") {
            Raster r = blank(std::atoi(argv[2]), std::atoi(argv[3]), static_cast<std::uint32_t>(std::strtoul(argv[4], nullptr, 0)));
            writeRaw(argv[5], r);
        } else return 2;
    } catch (const Failure& e) {
        std::printf("ECHEC: %s\n", e.what());
        return 1;
    }
    return 0;
}
