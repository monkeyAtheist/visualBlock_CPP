// wifi_calc.cpp — les trames et les calculs du Wi-Fi (Filaire 0.53). Voir wifi_transport.h.
//
// Rien ici ne parle au système : la lecture des éléments d'information d'une trame de balise (le nom, la sécurité), les
// canaux, le choix d'une interface, et les calculs du RSSI. Les éléments d'information viennent des ondes : n'importe
// quel point d'accès peut en envoyer d'abîmés, et rien n'est lu hors de leurs bornes.
#include "wifi_transport.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace fl::wifi {

namespace {

constexpr double kNaN = std::numeric_limits<double>::quiet_NaN();

// Un nombre écrit à la française : 2,7 ; 1e+30 ; nan.
std::string number(double v)
{
    char b[64];
    std::snprintf(b, sizeof b, "%.10g", v);
    std::string s(b);
    for (char& c : s)
        if (c == '.') c = ',';
    return s;
}

char lowerAscii(char c) { return c >= 'A' && c <= 'Z' ? static_cast<char>(c - 'A' + 'a') : c; }

std::string lowered(std::string s)
{
    for (char& c : s) c = lowerAscii(c);
    return s;
}

std::string trimmed(const std::string& s)
{
    std::size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t' || s[a] == '\r' || s[a] == '\n')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r' || s[b - 1] == '\n')) --b;
    return s.substr(a, b - a);
}

// La longueur de la séquence UTF-8 valide qui commence en p (de 1 à 4 octets), ou 0 : un octet de suite isolé, une
// séquence coupée, trop longue pour son caractère, une moitié de paire UTF-16, au-delà de U+10FFFF.
std::size_t utf8Length(const std::uint8_t* p, std::size_t n)
{
    const std::uint8_t c = p[0];
    if (c < 0x80) return 1;
    std::size_t len = 0;
    std::uint32_t cp = 0;
    if ((c & 0xE0) == 0xC0) {
        len = 2;
        cp = c & 0x1Fu;
    } else if ((c & 0xF0) == 0xE0) {
        len = 3;
        cp = c & 0x0Fu;
    } else if ((c & 0xF8) == 0xF0) {
        len = 4;
        cp = c & 0x07u;
    } else {
        return 0;
    }
    if (len > n) return 0;
    for (std::size_t i = 1; i < len; ++i) {
        if ((p[i] & 0xC0) != 0x80) return 0;
        cp = (cp << 6) | (p[i] & 0x3Fu);
    }
    if ((len == 2 && cp < 0x80) || (len == 3 && cp < 0x800) || (len == 4 && cp < 0x10000)) return 0;
    if (cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) return 0;
    return len;
}

// Les OUI des suites : celui de l'IEEE (RSN) et celui de Microsoft (WPA, avant 802.11i).
constexpr std::uint8_t kIeee[3] = {0x00, 0x0F, 0xAC};
constexpr std::uint8_t kMicrosoft[3] = {0x00, 0x50, 0xF2};

// Ce qu'annonce un élément RSN ou WPA : les types de ses suites d'authentification (AKM) de l'OUI attendu, et si la
// protection des trames de gestion est exigée (MFPR, RSN seulement).
struct Suites {
    std::set<int> akm;
    bool other = false;         // une suite d'un autre OUI, ou une liste abîmée
    bool mfpRequired = false;
};

// Le corps d'un élément RSN (48), ou d'un élément WPA sans son OUI ni son type : la version, la suite de groupe, les
// suites par paire, les suites d'authentification, puis (RSN) les capacités. Un champ absent prend la valeur que la
// norme donne par défaut (l'authentification 802.1X) ; une liste plus longue que l'élément le rend illisible.
Suites suites(const std::uint8_t* p, std::size_t n, const std::uint8_t* oui, bool rsn)
{
    Suites s;
    const auto u16 = [&](std::size_t at) { return static_cast<std::size_t>(p[at] | (p[at + 1] << 8)); };
    std::size_t at = 0;
    const auto missing = [&](std::size_t k) { return n - at < k; };
    if (missing(2)) {   // pas même une version : rien de lisible
        s.other = true;
        return s;
    }
    at += 2;
    if (missing(4)) {   // ni suite de groupe ni suites : 802.1X par défaut
        s.akm.insert(1);
        return s;
    }
    at += 4;
    if (missing(2)) {
        s.akm.insert(1);
        return s;
    }
    const std::size_t pairwise = u16(at);
    at += 2;
    if (missing(pairwise * 4)) {
        s.other = true;
        return s;
    }
    at += pairwise * 4;
    if (missing(2)) {
        s.akm.insert(1);
        return s;
    }
    const std::size_t akms = u16(at);
    at += 2;
    if (missing(akms * 4)) {
        s.other = true;
        return s;
    }
    for (std::size_t i = 0; i < akms; ++i, at += 4) {
        if (std::memcmp(p + at, oui, 3) == 0)
            s.akm.insert(p[at + 3]);
        else
            s.other = true;
    }
    if (rsn && !missing(2)) s.mfpRequired = (u16(at) & 0x0040) != 0;
    return s;
}

bool any(const std::set<int>& set, std::initializer_list<int> values)
{
    for (int v : values)
        if (set.count(v)) return true;
    return false;
}

std::string joined(const std::vector<const char*>& parts, const char* separator)
{
    std::string s;
    for (const char* p : parts) s += (s.empty() ? "" : separator) + std::string(p);
    return s;
}

void checkWindow(std::int64_t window)
{
    if (window < 1 || window > 1000000)
        throw Failure("la fenêtre est un nombre de mesures, de 1 à 1 000 000 (ici : " + std::to_string(window) + ")");
}

void checkModel(double rssiAt1m, double exponent)
{
    if (!(exponent > 0) || !std::isfinite(exponent))
        throw Failure("l'exposant n doit être un nombre positif : 2 en espace libre, de 2,5 à 4 dans un bâtiment (ici : " + number(exponent) +
                      ")");
    if (!std::isfinite(rssiAt1m)) throw Failure("le RSSI à 1 m doit être un nombre de dBm, comme −40 (ici : " + number(rssiAt1m) + ")");
}

}  // namespace

// ------------------------------------------------------------------------------------------------------------------
// Les trames et les canaux
// ------------------------------------------------------------------------------------------------------------------

std::string ssidText(const std::uint8_t* bytes, std::size_t size)
{
    bool zero = true;
    for (std::size_t i = 0; i < size; ++i) zero = zero && bytes[i] == 0;
    if (zero) return std::string();
    static const char hex[] = "0123456789abcdef";
    std::string s;
    std::size_t i = 0;
    while (i < size) {
        const std::size_t len = utf8Length(bytes + i, size - i);
        const std::uint8_t c = bytes[i];
        if (len == 0 || (len == 1 && (c < 0x20 || c == 0x7F || c == '\\'))) {
            s += "\\x";
            s += hex[c >> 4];
            s += hex[c & 15];
            ++i;
            continue;
        }
        s.append(reinterpret_cast<const char*>(bytes + i), len);
        i += len;
    }
    return s;
}

std::string bssidText(const std::uint8_t* mac)
{
    char b[18];
    std::snprintf(b, sizeof b, "%02x:%02x:%02x:%02x:%02x:%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    return b;
}

std::string normalBssid(const std::string& text)
{
    std::string digits;
    for (char c : trimmed(text)) {
        if (c == ':' || c == '-' || c == '.') continue;
        const char l = lowerAscii(c);
        if (!((l >= '0' && l <= '9') || (l >= 'a' && l <= 'f'))) return std::string();
        digits += l;
    }
    if (digits.size() != 12) return std::string();
    std::string s;
    for (std::size_t i = 0; i < 12; i += 2) s += (i ? ":" : "") + digits.substr(i, 2);
    return s;
}

bool ieSsid(const std::uint8_t* ies, std::size_t size, std::string& name)
{
    std::size_t i = 0;
    while (size - i >= 2) {
        const std::size_t len = ies[i + 1];
        if (size - i - 2 < len) break;
        if (ies[i] == 0) {
            name = ssidText(ies + i + 2, len);
            return true;
        }
        i += 2 + len;
    }
    return false;
}

std::string ieSecurity(const std::uint8_t* ies, std::size_t size, bool privacy)
{
    bool rsn = false, wpa = false;
    Suites r, w;
    std::size_t i = 0;
    while (size - i >= 2) {
        const std::uint8_t id = ies[i];
        const std::size_t len = ies[i + 1];
        if (size - i - 2 < len) break;
        const std::uint8_t* body = ies + i + 2;
        if (id == 48 && !rsn) {
            rsn = true;
            r = suites(body, len, kIeee, true);
        } else if (id == 221 && !wpa && len >= 4 && std::memcmp(body, kMicrosoft, 3) == 0 && body[3] == 1) {
            wpa = true;
            w = suites(body + 4, len - 4, kMicrosoft, false);
        }
        i += 2 + len;
    }
    if (!rsn && !wpa) return privacy ? "WEP" : "ouvert";

    // Personnel : un mot de passe (PSK, et SAE pour WPA3) ; entreprise : 802.1X, un serveur d'authentification.
    std::vector<const char*> personal, enterprise;
    if (w.akm.count(2)) personal.push_back("WPA");
    if (any(r.akm, {2, 4, 6})) personal.push_back("WPA2");
    if (any(r.akm, {8, 9, 24, 25})) personal.push_back("WPA3");
    if (w.akm.count(1)) enterprise.push_back("WPA");
    if (any(r.akm, {1, 3, 14, 15, 16, 17}) || (r.akm.count(5) && !r.mfpRequired)) enterprise.push_back("WPA2");
    const bool suiteB = any(r.akm, {12, 13});
    if (r.akm.count(11) || suiteB || (r.akm.count(5) && (r.mfpRequired || r.akm.count(1)))) enterprise.push_back("WPA3");

    std::vector<std::string> parts;
    if (!personal.empty()) parts.push_back(joined(personal, "/"));
    if (!enterprise.empty()) parts.push_back(joined(enterprise, "/") + "-Entreprise" + (suiteB ? " 192 bits" : ""));
    if (r.akm.count(18)) parts.push_back("OWE");
    if (parts.empty()) return "autre";
    std::string s;
    for (const std::string& p : parts) s += (s.empty() ? "" : ", ") + p;
    return s;
}

std::int32_t channelOf(std::int32_t mhz)
{
    if (mhz == 2484) return 14;
    if (mhz > 2407 && mhz < 2484) return (mhz - 2407) / 5;
    if (mhz >= 4910 && mhz <= 4980) return (mhz - 4000) / 5;
    if (mhz > 5000 && mhz <= 5895) return (mhz - 5000) / 5;
    if (mhz == 5935) return 2;
    if (mhz > 5950 && mhz <= 7115) return (mhz - 5950) / 5;
    if (mhz >= 58320 && mhz <= 70200) return (mhz - 56160) / 2160;
    return 0;
}

std::string bandOf(std::int32_t mhz)
{
    if (mhz > 2407 && mhz <= 2484) return "2,4 GHz";
    if ((mhz >= 4910 && mhz <= 4980) || (mhz > 5000 && mhz <= 5895)) return "5 GHz";
    if (mhz == 5935 || (mhz > 5950 && mhz <= 7115)) return "6 GHz";
    if (mhz >= 58320 && mhz <= 70200) return "60 GHz";
    return std::string();
}

std::size_t pick(const std::vector<std::string>& names, const std::string& wanted)
{
    if (names.empty()) throw Failure("aucune interface Wi-Fi");
    const std::string w = trimmed(wanted);
    if (w.empty()) return 0;
    if (w.size() <= 9 && std::all_of(w.begin(), w.end(), [](char c) { return c >= '0' && c <= '9'; })) {
        const std::size_t k = static_cast<std::size_t>(std::stoul(w));
        if (k < names.size()) return k;
        throw Failure("il n'y a pas d'interface Wi-Fi numéro " + w + " : " +
                      (names.size() == 1 ? std::string("la seule porte le numéro 0") : "les numéros vont de 0 à " + std::to_string(names.size() - 1)));
    }
    const std::string lw = lowered(w);
    for (std::size_t i = 0; i < names.size(); ++i)
        if (lowered(names[i]) == lw) return i;
    for (std::size_t i = 0; i < names.size(); ++i)
        if (lowered(names[i]).find(lw) != std::string::npos) return i;
    std::string list;
    for (const std::string& n : names) list += (list.empty() ? "« " : ", « ") + n + " »";
    throw Failure("l'interface Wi-Fi « " + w + " » n'existe pas ; il y a : " + list);
}

void sortNetworks(std::vector<Network>& networks)
{
    std::stable_sort(networks.begin(), networks.end(), [](const Network& a, const Network& b) {
        const bool na = std::isnan(a.rssi), nb = std::isnan(b.rssi);
        if (na != nb) return nb;
        if (!na && a.rssi != b.rssi) return a.rssi > b.rssi;
        if (a.name != b.name) return a.name < b.name;
        return a.bssid < b.bssid;
    });
}

// ------------------------------------------------------------------------------------------------------------------
// Les calculs du RSSI
// ------------------------------------------------------------------------------------------------------------------

double dbmToMw(double dbm) { return std::pow(10.0, dbm / 10.0); }

double mwToDbm(double mw) { return 10.0 * std::log10(mw); }

Smoothing smoothingOfName(const std::string& name)
{
    const std::string n = trimmed(name);
    if (n == "exponentielle") return Smoothing::Exponential;
    if (n == "moyenne glissante") return Smoothing::Mean;
    if (n == "médiane glissante") return Smoothing::Median;
    throw Failure("méthode de lissage inconnue : « " + name + " » (exponentielle, moyenne glissante, médiane glissante)");
}

std::vector<double> smooth(const std::vector<double>& rssi, Smoothing method, std::int64_t window)
{
    checkWindow(window);
    const std::size_t n = rssi.size();
    const std::size_t width = static_cast<std::size_t>(window);
    std::vector<double> out;
    out.reserve(n);
    if (method == Smoothing::Exponential) {
        double s = kNaN;
        for (double x : rssi) {
            s = smoothStep(s, x, window);
            out.push_back(s);
        }
        return out;
    }
    if (method == Smoothing::Mean) {
        // Les valeurs finies s'additionnent ; les infinies se comptent, pour qu'une −∞ sortie de la fenêtre ne laisse pas
        // de NaN derrière elle.
        double sum = 0;
        std::size_t finite = 0, plus = 0, minus = 0;
        const auto account = [&](double v, int sign) {
            if (std::isnan(v)) return;
            if (v == std::numeric_limits<double>::infinity())
                plus = sign > 0 ? plus + 1 : plus - 1;
            else if (v == -std::numeric_limits<double>::infinity())
                minus = sign > 0 ? minus + 1 : minus - 1;
            else {
                sum += sign * v;
                finite = sign > 0 ? finite + 1 : finite - 1;
            }
        };
        for (std::size_t k = 0; k < n; ++k) {
            account(rssi[k], +1);
            if (k >= width) account(rssi[k - width], -1);
            if ((k + 1) % width == 0) {
                // Une somme glissante accumule les arrondis : refaite d'un coup une fois par fenêtre, elle n'en garde pas.
                sum = 0;
                for (std::size_t j = k + 1 - width; j <= k; ++j)
                    if (std::isfinite(rssi[j])) sum += rssi[j];
            }
            if (plus && minus)
                out.push_back(kNaN);
            else if (plus)
                out.push_back(std::numeric_limits<double>::infinity());
            else if (minus)
                out.push_back(-std::numeric_limits<double>::infinity());
            else
                out.push_back(finite ? sum / static_cast<double>(finite) : kNaN);
        }
        return out;
    }
    // La médiane : les valeurs de la fenêtre, gardées triées.
    std::vector<double> sorted;
    for (std::size_t k = 0; k < n; ++k) {
        if (!std::isnan(rssi[k])) sorted.insert(std::lower_bound(sorted.begin(), sorted.end(), rssi[k]), rssi[k]);
        if (k >= width && !std::isnan(rssi[k - width])) sorted.erase(std::lower_bound(sorted.begin(), sorted.end(), rssi[k - width]));
        const std::size_t m = sorted.size();
        if (m == 0)
            out.push_back(kNaN);
        else if (m % 2)
            out.push_back(sorted[m / 2]);
        else
            out.push_back(sorted[m / 2 - 1] / 2 + sorted[m / 2] / 2);
    }
    return out;
}

double smoothStep(double previous, double measure, std::int64_t window)
{
    checkWindow(window);
    if (std::isnan(previous)) return measure;
    if (std::isnan(measure)) return previous;
    const double alpha = 2.0 / (static_cast<double>(window) + 1.0);
    return (1.0 - alpha) * previous + alpha * measure;   // sous cette forme, une valeur infinie reste infinie, sans NaN
}

double distanceOf(double rssi, double rssiAt1m, double exponent)
{
    checkModel(rssiAt1m, exponent);
    if (std::isnan(rssi)) return kNaN;
    return std::pow(10.0, (rssiAt1m - rssi) / (10.0 * exponent));
}

double rssiAtDistance(double distance, double rssiAt1m, double exponent)
{
    checkModel(rssiAt1m, exponent);
    if (std::isnan(distance)) return kNaN;
    if (!(distance > 0)) throw Failure("la distance doit être positive, en mètres (ici : " + number(distance) + ")");
    return rssiAt1m - 10.0 * exponent * std::log10(distance);
}

Model calibrate(const std::vector<double>& distances, const std::vector<double>& rssi)
{
    if (distances.size() != rssi.size())
        throw Failure("il faut autant de distances que de RSSI (ici : " + std::to_string(distances.size()) + " distances et " +
                      std::to_string(rssi.size()) + " RSSI)");
    std::vector<std::pair<double, double>> pairs;   // log₁₀ d, RSSI
    std::set<double> distinct;
    for (std::size_t i = 0; i < distances.size(); ++i) {
        if (std::isnan(rssi[i]) || std::isnan(distances[i])) continue;
        if (!(distances[i] > 0) || !std::isfinite(distances[i]))
            throw Failure("la distance n° " + std::to_string(i) + " doit être positive, en mètres (ici : " + number(distances[i]) + ")");
        if (!std::isfinite(rssi[i])) throw Failure("le RSSI n° " + std::to_string(i) + " n'est pas un nombre fini (" + number(rssi[i]) + ")");
        pairs.emplace_back(std::log10(distances[i]), rssi[i]);
        distinct.insert(distances[i]);
    }
    if (distinct.size() < 2)
        throw Failure("il faut des mesures à au moins deux distances différentes (ici : " + std::to_string(distinct.size()) + ")");
    const double m = static_cast<double>(pairs.size());
    double mx = 0, my = 0;
    for (const auto& p : pairs) {
        mx += p.first;
        my += p.second;
    }
    mx /= m;
    my /= m;
    double sxx = 0, sxy = 0;
    for (const auto& p : pairs) {
        sxx += (p.first - mx) * (p.first - mx);
        sxy += (p.first - mx) * (p.second - my);
    }
    const double slope = sxy / sxx;
    Model model;
    model.rssiAt1m = my - slope * mx;
    model.exponent = -slope / 10.0;
    model.used = pairs.size();
    if (pairs.size() > 2) {
        double ss = 0;
        for (const auto& p : pairs) {
            const double e = p.second - (model.rssiAt1m + slope * p.first);
            ss += e * e;
        }
        model.sigma = std::sqrt(ss / (m - 2));
    }
    return model;
}

Position trilaterate(const std::vector<double>& x, const std::vector<double>& y, const std::vector<double>& distances)
{
    if (x.size() != y.size() || x.size() != distances.size())
        throw Failure("il faut autant d'abscisses, d'ordonnées et de distances (ici : " + std::to_string(x.size()) + ", " +
                      std::to_string(y.size()) + " et " + std::to_string(distances.size()) + ")");
    struct Anchor {
        double x, y, d;
    };
    std::vector<Anchor> a;
    for (std::size_t i = 0; i < x.size(); ++i) {
        if (!std::isfinite(x[i]) || !std::isfinite(y[i]))
            throw Failure("la position du point d'accès n° " + std::to_string(i) + " n'est pas un nombre fini (" + number(x[i]) + " ; " +
                          number(y[i]) + ")");
        if (std::isnan(distances[i])) continue;
        if (!(distances[i] >= 0) || !std::isfinite(distances[i]))
            throw Failure("la distance n° " + std::to_string(i) + " doit être positive ou nulle, en mètres (ici : " + number(distances[i]) + ")");
        a.push_back({x[i], y[i], distances[i]});
    }
    if (a.size() < 3)
        throw Failure("il faut au moins trois points d'accès dont la distance est connue (ici : " + std::to_string(a.size()) + ")");

    // La dispersion des points d'accès autour de leur centre : nulle s'ils sont confondus, de rang 1 s'ils sont alignés.
    const double m = static_cast<double>(a.size());
    double cx = 0, cy = 0, cd = 0;
    for (const Anchor& p : a) {
        cx += p.x;
        cy += p.y;
        cd += p.x * p.x + p.y * p.y - p.d * p.d;
    }
    cx /= m;
    cy /= m;
    cd /= m;
    double sxx = 0, sxy = 0, syy = 0, bx = 0, by = 0;
    for (const Anchor& p : a) {
        const double dx = p.x - cx, dy = p.y - cy;
        const double b = (p.x * p.x + p.y * p.y - p.d * p.d) - cd;   // 2(xᵢ − x̄)·x + 2(yᵢ − ȳ)·y = b
        sxx += dx * dx;
        sxy += dx * dy;
        syy += dy * dy;
        bx += dx * b;
        by += dy * b;
    }
    const double trace = sxx + syy;
    const double det = sxx * syy - sxy * sxy;
    if (!(trace > 0)) throw Failure("les points d'accès sont tous au même endroit : la position n'est pas déterminée");
    const double half = trace / 2, gap = std::sqrt((std::max)(0.0, half * half - det));
    const double smallest = half - gap, largest = half + gap;
    if (!(smallest > 1e-10 * largest))
        throw Failure("les points d'accès sont alignés : la position aurait deux solutions, de part et d'autre de leur droite ; il en faut "
                      "un hors de la ligne");

    // Le point de départ : les cercles soustraits deux à deux deviennent des droites, résolues aux moindres carrés.
    double px = (syy * bx - sxy * by) / (2 * det);
    double py = (sxx * by - sxy * bx) / (2 * det);

    // Puis Levenberg-Marquardt sur les écarts ‖p − aᵢ‖ − dᵢ.
    const auto cost = [&](double qx, double qy) {
        double c = 0;
        for (const Anchor& p : a) {
            const double r = std::hypot(qx - p.x, qy - p.y) - p.d;
            c += r * r;
        }
        return c;
    };
    double c = cost(px, py);
    double lambda = 1e-3;
    for (int it = 0; it < 200 && c > 0; ++it) {
        double jxx = 0, jxy = 0, jyy = 0, gx = 0, gy = 0;
        for (const Anchor& p : a) {
            const double dist = std::hypot(px - p.x, py - p.y);
            if (dist < 1e-12) continue;
            const double ux = (px - p.x) / dist, uy = (py - p.y) / dist, r = dist - p.d;
            jxx += ux * ux;
            jxy += ux * uy;
            jyy += uy * uy;
            gx += ux * r;
            gy += uy * r;
        }
        bool moved = false;
        double step = 0;
        while (lambda < 1e16) {
            const double axx = jxx + lambda * (jxx + 1e-12), ayy = jyy + lambda * (jyy + 1e-12);
            const double d2 = axx * ayy - jxy * jxy;
            if (!(d2 > 0)) {
                lambda *= 10;
                continue;
            }
            const double sx = -(ayy * gx - jxy * gy) / d2, sy = -(axx * gy - jxy * gx) / d2;
            const double c2 = cost(px + sx, py + sy);
            if (c2 < c) {
                px += sx;
                py += sy;
                c = c2;
                step = std::hypot(sx, sy);
                lambda = (std::max)(lambda / 10, 1e-12);
                moved = true;
                break;
            }
            lambda *= 10;
        }
        if (!moved || step <= 1e-14 * (1 + std::hypot(px, py))) break;
    }
    return {px, py, std::sqrt(c / m)};
}

}  // namespace fl::wifi
