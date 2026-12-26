// banc_son.cpp — le son de fl::snd (la famille Son, 0.52), en ligne de commande, pour que tests/test_son_transport.py le
// compare à scipy, à numpy, à FFmpeg et au module wave de Python. Un son s'échange en « brut » : la fréquence et le nombre
// de voies (deux entiers de 32 bits, petit-boutistes), puis les échantillons entrelacés en flottants de 32 bits.
//
//   lire <wav> <brut>                                        un WAV ; écrit « fréquence voies images »
//   ecrire <brut> <format> <wav>                             « 16 bits », « 24 bits » ou « 32 bits flottants »
//   generer <forme> <fréquence> <amplitude> <durée> <fe> <voies> <brut>
//   niveau <brut>                                            « efficace crête »
//   voie <brut> <voie> <valeurs>                             les valeurs d'une voie, en flottants de 64 bits
//   tableau <valeurs> <fe> <brut>                            un son mono, de valeurs en flottants de 64 bits
//   extraire <brut> <début> <durée> <brut>
//   bout <brut> <brut> <brut>
//   volume <brut> <gain dB> <brut>
//   reechantillonner <brut> <fe> <voies> <brut>
//   stereo <brut> <brut> <brut>
//   peripheriques                                            « entrée : nom » et « sortie : nom », une ligne chacune
//   enregistrer <qui> <durée> <fe> <voies> <brut>
//   jouer <brut> <qui> <attendre 0|1> [<attente ms> <arrêter 0|1>]   sans attendre : attend, puis arrête ou non, et dit
//                                                            « jouait » ou « fini »
//
// Un échec écrit « ECHEC: » et le message (« NON-PRIS: » pour ce que le système n'offre pas), et rend 1.
#include "sound_transport.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>

using namespace fl::snd;

static std::vector<std::uint8_t> slurp(const char* p)
{
    std::ifstream f(p, std::ios::binary);
    return std::vector<std::uint8_t>((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}
static void spit(const std::string& p, const void* data, std::size_t size)
{
    std::ofstream f(p, std::ios::binary);
    f.write(static_cast<const char*>(data), static_cast<std::streamsize>(size));
}
static Clip readRaw(const char* p)
{
    const std::vector<std::uint8_t> d = slurp(p);
    Clip c;
    if (d.size() < 8) return c;
    std::memcpy(&c.rate, d.data(), 4);
    std::memcpy(&c.channels, d.data() + 4, 4);
    c.samples.resize((d.size() - 8) / 4);
    if (!c.samples.empty()) std::memcpy(c.samples.data(), d.data() + 8, c.samples.size() * 4);
    return c;
}
static void writeRaw(const char* p, const Clip& c)
{
    std::vector<std::uint8_t> d(8 + c.samples.size() * 4);
    std::memcpy(d.data(), &c.rate, 4);
    std::memcpy(d.data() + 4, &c.channels, 4);
    if (!c.samples.empty()) std::memcpy(d.data() + 8, c.samples.data(), c.samples.size() * 4);
    spit(p, d.data(), d.size());
}
static double num(const char* s) { return std::strtod(s, nullptr); }

int main(int argc, char** argv)
{
    if (argc < 2) return 2;
    const std::string cmd = argv[1];
    try {
        if (cmd == "lire" && argc >= 4) {
            const std::vector<std::uint8_t> d = slurp(argv[2]);
            const Clip c = decodeWav(d.data(), d.size());
            writeRaw(argv[3], c);
            std::printf("%d %d %lld\n", c.rate, c.channels, static_cast<long long>(c.frames()));
        } else if (cmd == "ecrire" && argc >= 5) {
            const std::vector<std::uint8_t> w = encodeWav(readRaw(argv[2]), wavFormatOfName(argv[3]));
            spit(argv[4], w.data(), w.size());
        } else if (cmd == "generer" && argc >= 9) {
            writeRaw(argv[8], generate(waveOfName(argv[2]), num(argv[3]), num(argv[4]), num(argv[5]), num(argv[6]), std::atoll(argv[7])));
        } else if (cmd == "niveau" && argc >= 3) {
            const Level l = level(readRaw(argv[2]));
            std::printf("%.9g %.9g\n", l.rms, l.peak);
        } else if (cmd == "voie" && argc >= 5) {
            const std::vector<double> v = channelValues(readRaw(argv[2]), std::atoi(argv[3]));
            spit(argv[4], v.data(), v.size() * sizeof(double));
        } else if (cmd == "tableau" && argc >= 5) {
            const std::vector<std::uint8_t> d = slurp(argv[2]);
            std::vector<double> v(d.size() / sizeof(double));
            if (!v.empty()) std::memcpy(v.data(), d.data(), v.size() * sizeof(double));
            writeRaw(argv[4], fromSamples(v, num(argv[3])));
        } else if (cmd == "extraire" && argc >= 6) {
            writeRaw(argv[5], cut(readRaw(argv[2]), num(argv[3]), num(argv[4])));
        } else if (cmd == "bout" && argc >= 5) {
            writeRaw(argv[4], join(readRaw(argv[2]), readRaw(argv[3])));
        } else if (cmd == "volume" && argc >= 5) {
            writeRaw(argv[4], gain(readRaw(argv[2]), num(argv[3])));
        } else if (cmd == "reechantillonner" && argc >= 6) {
            writeRaw(argv[5], resample(readRaw(argv[2]), num(argv[3]), std::atoll(argv[4])));
        } else if (cmd == "stereo" && argc >= 5) {
            writeRaw(argv[4], stereo(readRaw(argv[2]), readRaw(argv[3])));
        } else if (cmd == "peripheriques") {
            const Devices d = listDevices();
            for (const std::string& n : d.inputs) std::printf("entrée : %s\n", n.c_str());
            for (const std::string& n : d.outputs) std::printf("sortie : %s\n", n.c_str());
        } else if (cmd == "enregistrer" && argc >= 7) {
            writeRaw(argv[6], record(argv[2], num(argv[3]), num(argv[4]), std::atoll(argv[5])));
        } else if (cmd == "jouer" && argc >= 5) {
            const bool wait = std::atoi(argv[4]) != 0;
            play(readRaw(argv[2]), argv[3], wait);
            if (!wait) {
                if (argc >= 6) std::this_thread::sleep_for(std::chrono::milliseconds(std::atoi(argv[5])));
                const bool was = playing();
                if (argc >= 7 && std::atoi(argv[6]) != 0) stopPlayback();
                std::printf("%s\n", was ? "jouait" : "fini");
            }
        } else {
            std::fprintf(stderr, "commande inconnue\n");
            return 2;
        }
    } catch (const Unsupported& e) {
        std::printf("NON-PRIS: %s\n", e.what());
        return 1;
    } catch (const Failure& e) {
        std::printf("ECHEC: %s\n", e.what());
        return 1;
    }
    return 0;
}
