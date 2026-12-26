// banc_wifi_fuzz.cpp — le passage au hasard de ce que le Wi-Fi lit (Filaire 0.53) : les éléments d'information des trames
// (ils viennent des ondes, de n'importe quel point d'accès), les datagrammes de nl80211 (un dump de balayage, ses
// attributs emboîtés), et les calculs dont les fenêtres glissent (comparés à un calcul naïf). Sous ASan et UBSan, une
// lecture hors des bornes est une faute ; un lissage qui diffère du calcul naïf aussi.
//
//   g++ -std=c++17 -O1 -g -fsanitize=address,undefined -I resources tests/banc_wifi_fuzz.cpp resources/wifi_calc.cpp
//   ./banc graine nombre [trames|datagrammes|lissage|tout]
//
// L'entrée en cours est écrite dans FUZZ_ENTREE (si cette variable est donnée) avant d'être lue : elle reste après une
// faute, pour la rejouer.
#include <cmath>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>

#include "wifi_transport.cpp"

namespace {

std::mt19937_64 g_hasard;

std::uint64_t tire(std::uint64_t n) { return n ? g_hasard() % n : 0; }

void garde(const std::string& entree)
{
    const char* chemin = std::getenv("FUZZ_ENTREE");
    if (!chemin) return;
    if (FILE* f = std::fopen(chemin, "wb")) {
        std::fwrite(entree.data(), 1, entree.size(), f);
        std::fclose(f);
    }
}

std::string octets(std::initializer_list<int> v)
{
    std::string s;
    for (int b : v) s += static_cast<char>(b);
    return s;
}
std::string element(int id, const std::string& corps) { return octets({id, static_cast<int>(corps.size() & 255)}) + corps; }

// Des éléments d'information plausibles : un SSID, un RSN, un WPA, des éléments du fabricant, d'autres.
std::string trame()
{
    std::string s = element(0, std::string(tire(33), static_cast<char>('a' + tire(26))));
    if (tire(2)) {
        std::string r = octets({1, 0, 0x00, 0x0F, 0xAC, 4});
        const int paires = static_cast<int>(tire(3));
        r += octets({paires, 0});
        for (int i = 0; i < paires; ++i) r += octets({0x00, 0x0F, 0xAC, static_cast<int>(tire(14))});
        const int akms = static_cast<int>(tire(4));
        r += octets({akms, 0});
        for (int i = 0; i < akms; ++i) r += octets({0x00, 0x0F, 0xAC, static_cast<int>(tire(26))});
        r += octets({static_cast<int>(tire(256)), static_cast<int>(tire(256))});
        s += element(48, r);
    }
    if (tire(2)) s += element(221, octets({0x00, 0x50, 0xF2, 1, 1, 0, 0x00, 0x50, 0xF2, 2, 1, 0, 0x00, 0x50, 0xF2, 4, 1, 0, 0x00, 0x50, 0xF2, 2}));
    for (int i = static_cast<int>(tire(4)); i > 0; --i) s += element(static_cast<int>(tire(256)), std::string(tire(40), static_cast<char>(tire(256))));
    return s;
}

// Un octet changé, un mot de 16 bits remplacé (une longueur), un morceau coupé ou recopié.
void abime(std::string& s)
{
    const int n = 1 + static_cast<int>(tire(8));
    for (int k = 0; k < n && !s.empty(); ++k) {
        switch (tire(6)) {
        case 0: s[tire(s.size())] = static_cast<char>(tire(256)); break;
        case 1: s[tire(s.size())] ^= static_cast<char>(1 << tire(8)); break;
        case 2: {
            const std::size_t at = tire(s.size());
            const std::uint16_t v = static_cast<std::uint16_t>(tire(5) == 0 ? 0xFFFF : tire(5) == 0 ? 0 : tire(70000));
            for (std::size_t i = 0; i < 2 && at + i < s.size(); ++i) s[at + i] = static_cast<char>(v >> (8 * i));
            break;
        }
        case 3: s.resize(tire(s.size() + 1)); break;
        case 4: {
            const std::size_t a = tire(s.size()), b = tire(s.size());
            s.insert(b, s.substr(a, tire(64)));
            break;
        }
        default: s.insert(tire(s.size() + 1), std::string(tire(8), static_cast<char>(tire(256)))); break;
        }
    }
}

void passeTrames(std::uint64_t n)
{
    for (std::uint64_t i = 0; i < n; ++i) {
        std::string t = trame();
        abime(t);
        garde(t);
        const auto* p = reinterpret_cast<const std::uint8_t*>(t.data());
        std::string nom;
        fl::wifi::ieSsid(p, t.size(), nom);
        fl::wifi::ieSecurity(p, t.size(), tire(2) == 0);
        fl::wifi::ssidText(p, std::min<std::size_t>(t.size(), 32));
    }
}

// Un attribut netlink ; un datagramme de dump de balayage, comme celui du noyau.
std::string attribut(std::uint16_t type, const std::string& valeur)
{
    std::string a;
    const std::uint16_t len = static_cast<std::uint16_t>(4 + valeur.size());
    a.append(reinterpret_cast<const char*>(&len), 2);
    a.append(reinterpret_cast<const char*>(&type), 2);
    a += valeur;
    a.append(((len + 3) & ~3) - len, '\0');
    return a;
}
template <typename T>
std::string valeur(T v)
{
    return std::string(reinterpret_cast<const char*>(&v), sizeof v);
}

std::string datagramme()
{
    std::string dg;
    for (int m = 1 + static_cast<int>(tire(4)); m > 0; --m) {
        std::string bss = attribut(1, octets({0x02, 0x11, 0x22, 0x33, 0x44, static_cast<int>(tire(256))})) + attribut(2, valeur<std::uint32_t>(2412 + 5 * static_cast<std::uint32_t>(tire(13)))) +
                          attribut(5, valeur<std::uint16_t>(0x0011)) + attribut(6, trame()) + attribut(7, valeur<std::int32_t>(-static_cast<std::int32_t>(tire(10000)))) +
                          attribut(9, valeur<std::uint32_t>(static_cast<std::uint32_t>(tire(3)))) + attribut(10, valeur<std::uint32_t>(static_cast<std::uint32_t>(tire(100000))));
        if (tire(3) == 0) bss += attribut(15, valeur<std::uint64_t>(g_hasard()));
        std::string corps = octets({34, 1, 0, 0}) + attribut(3, valeur<std::uint32_t>(3)) + attribut(47 | 0x8000, bss);
        nlmsghdr h{};
        h.nlmsg_len = static_cast<std::uint32_t>(NLMSG_HDRLEN + corps.size());
        h.nlmsg_type = 0x1c;
        h.nlmsg_flags = NLM_F_MULTI;
        h.nlmsg_seq = 2;
        dg += std::string(reinterpret_cast<const char*>(&h), sizeof h) + corps;
    }
    return dg;
}

void passeDatagrammes(std::uint64_t n)
{
    for (std::uint64_t i = 0; i < n; ++i) {
        std::string s = datagramme();
        abime(s);
        garde(s);
        const std::vector<std::uint8_t> dg(s.begin(), s.end());
        fl::wifi::forEachMessage(dg, [](const fl::wifi::Message& m) {
            if (m.type == NLMSG_ERROR) fl::wifi::errorOf(m);
            if (m.size < GENL_HDRLEN) return;
            fl::wifi::forEachAttr(m.body + GENL_HDRLEN, m.size - GENL_HDRLEN, [](std::uint16_t t, const std::uint8_t* v, std::size_t len) {
                fl::wifi::Bss b;
                if (t == 47) fl::wifi::parseBss(v, len, b);
            });
        });
    }
}

// Le lissage comparé au calcul naïf : la fenêtre des N dernières mesures, les NaN sautés.
bool proches(double a, double b) { return (std::isnan(a) && std::isnan(b)) || a == b || std::fabs(a - b) <= 1e-9 * (1 + std::fabs(b)); }

void passeLissage(std::uint64_t n)
{
    for (std::uint64_t i = 0; i < n; ++i) {
        const std::size_t taille = tire(60);
        const std::int64_t fenetre = 1 + static_cast<std::int64_t>(tire(12));
        std::vector<double> x;
        for (std::size_t k = 0; k < taille; ++k) {
            const auto r = tire(20);
            x.push_back(r == 0 ? std::nan("") : r == 1 ? -INFINITY : -40.0 - static_cast<double>(tire(5000)) / 100.0);
        }
        const auto moyenne = fl::wifi::smooth(x, fl::wifi::Smoothing::Mean, fenetre);
        const auto mediane = fl::wifi::smooth(x, fl::wifi::Smoothing::Median, fenetre);
        const auto expo = fl::wifi::smooth(x, fl::wifi::Smoothing::Exponential, fenetre);
        double s = std::nan("");
        for (std::size_t k = 0; k < taille; ++k) {
            std::vector<double> v;
            for (std::size_t j = k + 1 > static_cast<std::size_t>(fenetre) ? k + 1 - static_cast<std::size_t>(fenetre) : 0; j <= k; ++j)
                if (!std::isnan(x[j])) v.push_back(x[j]);
            double m = std::nan(""), med = std::nan("");
            if (!v.empty()) {
                double somme = 0;
                bool moinsInfini = false;
                for (double e : v) {
                    if (std::isinf(e))
                        moinsInfini = true;
                    else
                        somme += e;
                }
                std::size_t finis = 0;
                for (double e : v) finis += std::isinf(e) ? 0 : 1;
                m = moinsInfini ? -INFINITY : somme / static_cast<double>(finis);
                std::sort(v.begin(), v.end());
                med = v.size() % 2 ? v[v.size() / 2] : v[v.size() / 2 - 1] / 2 + v[v.size() / 2] / 2;
            }
            const double a = 2.0 / (static_cast<double>(fenetre) + 1.0);
            s = std::isnan(s) ? x[k] : std::isnan(x[k]) ? s : (1 - a) * s + a * x[k];
            if (!proches(moyenne[k], m) || !proches(mediane[k], med) || !proches(expo[k], s)) {
                std::printf("FAUTE lissage : graine, tirage %llu, mesure %zu : %g %g %g au lieu de %g %g %g\n", static_cast<unsigned long long>(i), k,
                            moyenne[k], mediane[k], expo[k], m, med, s);
                std::exit(1);
            }
        }
    }
}

}  // namespace

int main(int argc, char** argv)
{
    if (argc < 3) {
        std::fprintf(stderr, "banc graine nombre [trames|datagrammes|lissage|tout]\n");
        return 2;
    }
    g_hasard.seed(std::strtoull(argv[1], nullptr, 10));
    const std::uint64_t n = std::strtoull(argv[2], nullptr, 10);
    const std::string quoi = argc > 3 ? argv[3] : "tout";
    if (quoi == "trames" || quoi == "tout") passeTrames(n);
    if (quoi == "datagrammes" || quoi == "tout") passeDatagrammes(n);
    if (quoi == "lissage" || quoi == "tout") passeLissage(n / 10 + 1);
    std::printf("%llu tirages sans faute\n", static_cast<unsigned long long>(n));
    return 0;
}
