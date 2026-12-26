// bluetooth_calc.cpp — les adresses, les annonces BLE, les catégories d'appareils et le protocole D-Bus du Bluetooth
// d'un programme (Filaire 0.54) ; les UUID, les noms et les mesures standard du GATT (0.58). Voir bluetooth_transport.h.
//
// Rien ici ne parle au système : ces fonctions se vérifient sous tous les systèmes, contre des annonces et des messages
// écrits à la main ou tirés au hasard. Les tables viennent des « Assigned Numbers » du Bluetooth SIG (Class of Device,
// Appearance, Common Data Types, les UUID des services et des caractéristiques, les erreurs ATT), des spécifications
// des services (Heart Rate, Health Thermometer : IEEE 11073-20601 pour les nombres) et de celle de D-Bus (le format des
// messages).
#include "bluetooth_transport.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <utility>
#include <vector>

namespace fl::bt {

namespace {

constexpr double kNaN = std::numeric_limits<double>::quiet_NaN();

[[noreturn]] void fail(const std::string& what) { throw Failure(what); }

int hexDigit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

char lowerAscii(char c) { return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : c; }

bool sameNoCase(const std::string& a, const std::string& b)
{
    if (a.size() != b.size()) return false;
    for (std::size_t i = 0; i < a.size(); ++i)
        if (lowerAscii(a[i]) != lowerAscii(b[i])) return false;
    return true;
}

std::string trimmed(const std::string& s)
{
    std::size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t')) --b;
    return s.substr(a, b - a);
}

// Le texte d'un nom d'appareil : l'UTF-8 tel quel ; un octet qui n'en est pas, ou un caractère de commande, écrit \xNN ;
// les zéros de la fin (certains appareils en complètent leur nom) retirés.
std::string nameText(const std::uint8_t* p, std::size_t n)
{
    while (n > 0 && p[n - 1] == 0) --n;
    std::string out;
    std::size_t i = 0;
    auto escape = [&](std::uint8_t c) {
        char b[5];
        std::snprintf(b, sizeof b, "\\x%02X", static_cast<unsigned>(c));
        out += b;
    };
    while (i < n) {
        const std::uint8_t c = p[i];
        if (c < 0x20 || c == 0x7F) {
            escape(c);
            ++i;
            continue;
        }
        if (c < 0x80) {
            out += static_cast<char>(c);
            ++i;
            continue;
        }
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
        }
        bool good = len != 0 && i + len <= n;
        for (std::size_t k = 1; good && k < len; ++k) {
            if ((p[i + k] & 0xC0) != 0x80) good = false;
            else cp = (cp << 6) | (p[i + k] & 0x3F);
        }
        // ni forme trop longue, ni demi-code UTF-16, ni au-delà de U+10FFFF, ni commande C1
        if (good && ((len == 2 && cp < 0x80) || (len == 3 && cp < 0x800) || (len == 4 && cp < 0x10000) || (cp >= 0xD800 && cp <= 0xDFFF) ||
                     cp > 0x10FFFF || (cp >= 0x80 && cp < 0xA0)))
            good = false;
        if (!good) {
            escape(c);
            ++i;
            continue;
        }
        out.append(reinterpret_cast<const char*>(p + i), len);
        i += len;
    }
    return out;
}

// De l'UTF-8 valide, comme D-Bus le veut de toute chaîne : ni forme trop longue, ni demi-code UTF-16, ni au-delà de
// U+10FFFF.
bool validUtf8(const std::uint8_t* p, std::size_t n)
{
    std::size_t i = 0;
    while (i < n) {
        const std::uint8_t c = p[i];
        if (c < 0x80) {
            ++i;
            continue;
        }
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
            return false;
        }
        if (len > n - i) return false;
        for (std::size_t k = 1; k < len; ++k) {
            if ((p[i + k] & 0xC0) != 0x80) return false;
            cp = (cp << 6) | (p[i + k] & 0x3F);
        }
        if ((len == 2 && cp < 0x80) || (len == 3 && cp < 0x800) || (len == 4 && cp < 0x10000) || (cp >= 0xD800 && cp <= 0xDFFF) || cp > 0x10FFFF)
            return false;
        i += len;
    }
    return true;
}

std::uint16_t le16(const std::uint8_t* p) { return static_cast<std::uint16_t>(p[0] | (p[1] << 8)); }
std::uint32_t le32(const std::uint8_t* p)
{
    return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8) | (static_cast<std::uint32_t>(p[2]) << 16) |
           (static_cast<std::uint32_t>(p[3]) << 24);
}

void addUnique(std::vector<std::string>& list, const std::string& s)
{
    if (std::find(list.begin(), list.end(), s) == list.end()) list.push_back(s);
}

}  // namespace

// ------------------------------------------------------------------------------------------------------------------
// Les adresses
// ------------------------------------------------------------------------------------------------------------------

std::string addressText(std::uint64_t a)
{
    char b[18];
    std::snprintf(b, sizeof b, "%02X:%02X:%02X:%02X:%02X:%02X", static_cast<unsigned>((a >> 40) & 0xFF), static_cast<unsigned>((a >> 32) & 0xFF),
                  static_cast<unsigned>((a >> 24) & 0xFF), static_cast<unsigned>((a >> 16) & 0xFF), static_cast<unsigned>((a >> 8) & 0xFF),
                  static_cast<unsigned>(a & 0xFF));
    return b;
}

std::string normalAddress(const std::string& text)
{
    const std::string t = trimmed(text);
    std::string digits;
    if (t.size() == 12) {
        digits = t;
    } else if (t.size() == 17) {
        const char sep = t[2];
        if (sep != ':' && sep != '-') return std::string();
        for (std::size_t i = 0; i < 17; ++i) {
            if (i % 3 == 2) {
                if (t[i] != sep) return std::string();
            } else {
                digits += t[i];
            }
        }
    } else {
        return std::string();
    }
    std::uint64_t v = 0;
    for (char c : digits) {
        const int d = hexDigit(c);
        if (d < 0) return std::string();
        v = (v << 4) | static_cast<std::uint64_t>(d);
    }
    return addressText(v);
}

std::uint64_t addressValue(const std::string& normal)
{
    std::uint64_t v = 0;
    for (char c : normal) {
        const int d = hexDigit(c);
        if (d >= 0) v = (v << 4) | static_cast<std::uint64_t>(d);
    }
    return v & 0xFFFFFFFFFFFFULL;
}

// ------------------------------------------------------------------------------------------------------------------
// L'hexadécimal et les UUID
// ------------------------------------------------------------------------------------------------------------------

std::string hexText(const std::uint8_t* bytes, std::size_t size)
{
    static const char* const kDigits = "0123456789abcdef";
    std::string out;
    out.reserve(size * 2);
    for (std::size_t i = 0; i < size; ++i) {
        out += kDigits[bytes[i] >> 4];
        out += kDigits[bytes[i] & 0x0F];
    }
    return out;
}

bool hexBytes(const std::string& text, std::vector<std::uint8_t>& bytes)
{
    bytes.clear();
    int high = -1;
    for (char c : text) {
        if (c == ' ' || c == '\t' || c == ':' || c == '-') {
            if (high >= 0) return false;   // un séparateur au milieu d'une paire
            continue;
        }
        const int d = hexDigit(c);
        if (d < 0) return false;
        if (high < 0) {
            high = d;
        } else {
            bytes.push_back(static_cast<std::uint8_t>((high << 4) | d));
            high = -1;
        }
    }
    return high < 0;
}

std::string uuidOf32(std::uint32_t value)
{
    char b[40];
    std::snprintf(b, sizeof b, "%08x-0000-1000-8000-00805f9b34fb", static_cast<unsigned>(value));
    return b;
}

std::string uuidOf16(std::uint16_t value) { return uuidOf32(value); }

std::string uuidOf128(const std::uint8_t* le)
{
    std::uint8_t be[16];
    for (int i = 0; i < 16; ++i) be[i] = le[15 - i];
    const std::string h = hexText(be, 16);
    return h.substr(0, 8) + "-" + h.substr(8, 4) + "-" + h.substr(12, 4) + "-" + h.substr(16, 4) + "-" + h.substr(20, 12);
}

// ------------------------------------------------------------------------------------------------------------------
// Les annonces
// ------------------------------------------------------------------------------------------------------------------

void addSection(AdFields& f, std::uint8_t type, const std::uint8_t* data, std::size_t size)
{
    switch (type) {
        case 0x01:   // les drapeaux
            if (size < 1) break;
            f.hasFlags = true;
            f.flags = data[0];
            return;
        case 0x02:
        case 0x03:   // UUID de 16 bits, liste partielle ou complète
            for (std::size_t i = 0; i + 2 <= size; i += 2) addUnique(f.uuids, uuidOf16(le16(data + i)));
            if (size % 2) ++f.ignored;
            return;
        case 0x04:
        case 0x05:   // UUID de 32 bits
            for (std::size_t i = 0; i + 4 <= size; i += 4) addUnique(f.uuids, uuidOf32(le32(data + i)));
            if (size % 4) ++f.ignored;
            return;
        case 0x06:
        case 0x07:   // UUID de 128 bits
            for (std::size_t i = 0; i + 16 <= size; i += 16) addUnique(f.uuids, uuidOf128(data + i));
            if (size % 16) ++f.ignored;
            return;
        case 0x08:   // le nom abrégé : seulement si le nom complet n'est pas connu
            if (f.name.empty() || f.shortName) {
                f.name = nameText(data, size);
                f.shortName = true;
            }
            return;
        case 0x09:   // le nom complet
            f.name = nameText(data, size);
            f.shortName = false;
            return;
        case 0x0A:   // la puissance d'émission
            if (size < 1) break;
            f.hasTxPower = true;
            f.txPower = static_cast<std::int8_t>(data[0]);
            return;
        case 0x16:   // des données de service, UUID de 16 bits
            if (size < 2) break;
            f.serviceData.emplace_back(uuidOf16(le16(data)), std::vector<std::uint8_t>(data + 2, data + size));
            return;
        case 0x20:   // UUID de 32 bits
            if (size < 4) break;
            f.serviceData.emplace_back(uuidOf32(le32(data)), std::vector<std::uint8_t>(data + 4, data + size));
            return;
        case 0x21:   // UUID de 128 bits
            if (size < 16) break;
            f.serviceData.emplace_back(uuidOf128(data), std::vector<std::uint8_t>(data + 16, data + size));
            return;
        case 0x19:   // l'apparence
            if (size < 2) break;
            f.appearance = le16(data);
            return;
        case 0xFF: {   // les données du fabricant : l'identifiant (2 octets), puis ce qu'il veut
            if (size < 2) break;
            std::vector<std::uint8_t> m(data, data + size);
            if (std::find(f.manufacturer.begin(), f.manufacturer.end(), m) == f.manufacturer.end()) f.manufacturer.push_back(std::move(m));
            return;
        }
        default: break;
    }
    ++f.ignored;
}

AdFields parseAdvertising(const std::uint8_t* data, std::size_t size)
{
    AdFields f;
    std::size_t i = 0;
    while (i < size) {
        const std::size_t len = data[i];
        if (len == 0) break;   // le reste n'est que remplissage
        if (len > size - i - 1) {
            ++f.ignored;
            break;
        }
        addSection(f, data[i + 1], data + i + 2, len - 1);
        i += 1 + len;
    }
    return f;
}

std::string joined(const std::vector<std::string>& parts)
{
    std::string out;
    for (const std::string& p : parts) {
        if (!out.empty()) out += ";";
        out += p;
    }
    return out;
}

std::string manufacturerText(const std::vector<std::vector<std::uint8_t>>& manufacturer)
{
    std::vector<std::string> parts;
    for (const std::vector<std::uint8_t>& m : manufacturer) parts.push_back(hexText(m.data(), m.size()));
    return joined(parts);
}

std::string serviceDataText(const std::vector<std::pair<std::string, std::vector<std::uint8_t>>>& serviceData)
{
    std::vector<std::string> parts;
    for (const auto& s : serviceData) parts.push_back(s.first + "=" + hexText(s.second.data(), s.second.size()));
    return joined(parts);
}

IBeacon ibeacon(const std::string& manufacturer)
{
    IBeacon b;
    b.power = kNaN;
    std::size_t start = 0;
    while (start <= manufacturer.size()) {
        std::size_t end = manufacturer.find(';', start);
        if (end == std::string::npos) end = manufacturer.size();
        const std::string part = trimmed(manufacturer.substr(start, end - start));
        start = end + 1;
        if (part.empty()) continue;
        std::vector<std::uint8_t> v;
        if (!hexBytes(part, v)) fail("les données du fabricant ne sont pas de l'hexadécimal : « " + part + " »");
        // avec l'identifiant d'Apple (4c 00) devant, ou sans lui
        std::size_t at = 0;
        if (v.size() >= 25 && v[0] == 0x4C && v[1] == 0x00 && v[2] == 0x02 && v[3] == 0x15) at = 2;
        else if (v.size() >= 23 && v[0] == 0x02 && v[1] == 0x15) at = 0;
        else continue;
        const std::uint8_t* p = v.data() + at + 2;
        const std::string h = hexText(p, 16);
        b.valid = true;
        b.uuid = h.substr(0, 8) + "-" + h.substr(8, 4) + "-" + h.substr(12, 4) + "-" + h.substr(16, 4) + "-" + h.substr(20, 12);
        b.major = (p[16] << 8) | p[17];
        b.minor = (p[18] << 8) | p[19];
        b.power = static_cast<std::int8_t>(p[20]);
        return b;
    }
    return b;
}

// ------------------------------------------------------------------------------------------------------------------
// Les catégories d'appareils
// ------------------------------------------------------------------------------------------------------------------

std::string kindText(bool classic, bool le)
{
    if (classic && le) return "classique et BLE";
    if (classic) return "classique";
    if (le) return "BLE";
    return std::string();
}

std::string categoryOfClass(std::uint32_t cod)
{
    const std::uint32_t major = (cod >> 8) & 0x1F;
    const std::uint32_t minor = (cod >> 2) & 0x3F;
    switch (major) {
        case 0x01:   // ordinateur
            switch (minor) {
                case 2: return "serveur";
                case 3: return "ordinateur portable";
                case 4:
                case 5: return "assistant personnel";
                case 6: return "montre";
                case 7: return "tablette";
                default: return "ordinateur";
            }
        case 0x02: return minor == 4 ? "modem" : "téléphone";
        case 0x03: return "point d'accès réseau";
        case 0x04:   // audio et vidéo
            switch (minor) {
                case 1: return "casque micro";
                case 2: return "kit mains libres";
                case 4: return "micro";
                case 5: return "haut-parleur";
                case 6: return "casque";
                case 7: return "baladeur";
                case 8: return "autoradio";
                case 9: return "décodeur";
                case 10: return "chaîne hi-fi";
                case 11: return "magnétoscope";
                case 12: return "caméra";
                case 13: return "caméscope";
                case 14: return "écran";
                case 15: return "téléviseur";
                case 16: return "visioconférence";
                case 18: return "jouet";
                default: return "audio ou vidéo";
            }
        case 0x05: {   // périphérique : clavier, pointage, puis le type
            const std::uint32_t input = (cod >> 6) & 0x3;
            if (input == 1) return "clavier";
            if (input == 2) return "souris";
            if (input == 3) return "clavier et souris";
            switch ((cod >> 2) & 0xF) {
                case 1:
                case 2: return "manette";
                case 3: return "télécommande";
                case 4: return "capteur";
                case 5: return "tablette graphique";
                case 6: return "lecteur de cartes";
                case 7: return "stylet";
                case 8: return "scanner";
                default: return "périphérique";
            }
        }
        case 0x06:   // imagerie : des bits, l'imprimante d'abord
            if (cod & 0x80) return "imprimante";
            if (cod & 0x40) return "scanner";
            if (cod & 0x20) return "appareil photo";
            if (cod & 0x10) return "écran";
            return "imagerie";
        case 0x07:   // objet porté
            switch (minor) {
                case 1: return "montre";
                case 2: return "bipeur";
                case 3: return "veste";
                case 4: return "casque de protection";
                case 5: return "lunettes";
                default: return "objet porté";
            }
        case 0x08: return "jouet";
        case 0x09:   // santé
            switch (minor) {
                case 1: return "tensiomètre";
                case 2: return "thermomètre";
                case 3: return "balance";
                case 4: return "lecteur de glycémie";
                case 5: return "oxymètre";
                case 6: return "cardiofréquencemètre";
                case 8: return "podomètre";
                default: return "appareil de santé";
            }
        default: return std::string();   // divers (0), sans catégorie (31), réservé
    }
}

std::string categoryOfAppearance(std::uint32_t appearance)
{
    const std::uint32_t cat = (appearance >> 6) & 0x3FF;
    const std::uint32_t sub = appearance & 0x3F;
    switch (cat) {
        case 1: return "téléphone";
        case 2:
            if (sub == 3) return "ordinateur portable";
            if (sub == 7) return "tablette";
            return "ordinateur";
        case 3: return "montre";
        case 4: return "horloge";
        case 5: return "écran";
        case 6: return "télécommande";
        case 7: return "lunettes";
        case 8: return "balise";
        case 9: return "porte-clés";
        case 10: return "lecteur multimédia";
        case 11: return "lecteur de codes-barres";
        case 12: return "thermomètre";
        case 13: return "cardiofréquencemètre";
        case 14: return "tensiomètre";
        case 15:   // les périphériques de saisie (HID)
            switch (sub) {
                case 1: return "clavier";
                case 2: return "souris";
                case 3:
                case 4: return "manette";
                case 5: return "tablette graphique";
                case 6: return "lecteur de cartes";
                case 7: return "stylet";
                case 8: return "lecteur de codes-barres";
                case 9: return "pavé tactile";
                case 10: return "télécommande de présentation";
                default: return "périphérique de saisie";
            }
        case 16: return "lecteur de glycémie";
        case 17: return "capteur de course";
        case 18: return "capteur de vélo";
        case 19: return "interrupteur";
        case 20: return "équipement réseau";
        case 21: return "capteur";
        case 22: return "luminaire";
        case 23: return "ventilateur";
        case 24: return "chauffage et climatisation";
        case 25: return "climatiseur";
        case 26: return "humidificateur";
        case 27: return "chauffage";
        case 28: return "contrôle d'accès";
        case 29: return "appareil motorisé";
        case 30: return "prise ou alimentation";
        case 31: return "éclairage";
        case 32: return "store";
        case 33: return sub == 2 ? "barre de son" : "haut-parleur";
        case 34: return "source audio";
        case 35: return "véhicule";
        case 36: return "électroménager";
        case 37:   // audio porté
            switch (sub) {
                case 1: return "écouteurs";
                case 2: return "casque micro";
                case 3: return "casque";
                default: return "écouteurs ou casque";
            }
        case 38: return "aéronef";
        case 39: return "audio ou vidéo";
        case 40: return sub == 1 ? "téléviseur" : "écran";
        case 41: return "aide auditive";
        case 42: return "console de jeu";
        case 43: return "affichage";
        case 49: return "oxymètre";
        case 50: return "balance";
        case 51: return "mobilité personnelle";
        case 52: return "capteur de glucose";
        case 53: return "pompe à insuline";
        case 54: return "dispositif d'administration de médicaments";
        case 55: return "spiromètre";
        case 81: return "sport de plein air";
        default: return std::string();
    }
}

std::string categoryOf(const Device& device)
{
    if (device.deviceClass != 0) {
        const std::string c = categoryOfClass(device.deviceClass);
        if (!c.empty()) return c;
    }
    if (device.appearance >= 0) return categoryOfAppearance(static_cast<std::uint32_t>(device.appearance));
    return std::string();
}

// ------------------------------------------------------------------------------------------------------------------
// Choisir un adaptateur, désigner un appareil, ranger
// ------------------------------------------------------------------------------------------------------------------

std::size_t pick(const std::vector<Adapter>& adapters, const std::string& wanted)
{
    if (adapters.empty()) fail("aucun adaptateur Bluetooth (pas de clé ni de carte Bluetooth, ou pas de pilote)");
    const std::string w = trimmed(wanted);
    if (w.empty()) return 0;
    if (w.find_first_not_of("0123456789") == std::string::npos && w.size() <= 9) {
        const std::size_t n = static_cast<std::size_t>(std::stoul(w));
        if (n < adapters.size()) return n;
        fail("il n'y a pas d'adaptateur Bluetooth numéro " + w + " : les numéros vont de 0 à " + std::to_string(adapters.size() - 1));
    }
    for (std::size_t i = 0; i < adapters.size(); ++i)
        if (adapters[i].name == w) return i;
    const std::string a = normalAddress(w);
    for (std::size_t i = 0; i < adapters.size(); ++i)
        if (!a.empty() && adapters[i].address == a) return i;
    for (std::size_t i = 0; i < adapters.size(); ++i)
        if (sameNoCase(adapters[i].name, w)) return i;
    std::string list;
    for (const Adapter& ad : adapters) list += (list.empty() ? "" : ", ") + ad.name + " (" + ad.address + ")";
    fail("aucun adaptateur Bluetooth ne s'appelle « " + w + " » ; il y a : " + list);
}

bool designates(const std::string& wanted, const std::string& name, const std::string& address)
{
    const std::string w = trimmed(wanted);
    if (w.empty()) return false;
    const std::string a = normalAddress(w);
    if (!a.empty()) return normalAddress(address) == a;
    return name == w || sameNoCase(name, w);
}

void sortDevices(std::vector<Device>& devices)
{
    std::stable_sort(devices.begin(), devices.end(), [](const Device& a, const Device& b) {
        const bool ka = !std::isnan(a.rssi), kb = !std::isnan(b.rssi);
        if (ka != kb) return ka;
        if (ka && a.rssi != b.rssi) return a.rssi > b.rssi;
        if (a.name != b.name) return a.name < b.name;
        return a.address < b.address;
    });
}

// ------------------------------------------------------------------------------------------------------------------
// Le GATT (0.58)
// ------------------------------------------------------------------------------------------------------------------

namespace {

constexpr const char* kBaseSuffix = "-0000-1000-8000-00805f9b34fb";

// Les noms des services et des caractéristiques standard (les UUID de 16 bits du Bluetooth SIG), et des services
// courants qui n'en ont pas (le port série BLE de Nordic, que suivent beaucoup d'appareils faits main).
struct Named {
    const char* uuid;
    const char* name;
};
const Named kGattNames[] = {
    // services
    {"1800", "Accès générique"},
    {"1801", "Attributs génériques"},
    {"1802", "Alerte immédiate"},
    {"1803", "Perte de liaison"},
    {"1804", "Puissance d'émission"},
    {"1805", "Heure courante"},
    {"1808", "Glycémie"},
    {"1809", "Thermomètre médical"},
    {"180a", "Informations sur l'appareil"},
    {"180d", "Fréquence cardiaque"},
    {"180f", "Batterie"},
    {"1810", "Tension artérielle"},
    {"1812", "Clavier, souris (HID)"},
    {"1814", "Vitesse et cadence de course"},
    {"1816", "Vitesse et cadence de pédalage"},
    {"1818", "Puissance de pédalage"},
    {"1819", "Position et navigation"},
    {"181a", "Mesures de l'environnement"},
    {"181c", "Données de l'utilisateur"},
    {"181d", "Balance"},
    {"1826", "Appareil de sport"},
    // caractéristiques
    {"2a00", "Nom de l'appareil"},
    {"2a01", "Apparence"},
    {"2a04", "Paramètres de connexion préférés"},
    {"2a05", "Services modifiés"},
    {"2a06", "Niveau d'alerte"},
    {"2a07", "Puissance d'émission"},
    {"2a18", "Mesure de glycémie"},
    {"2a19", "Niveau de batterie"},
    {"2a1c", "Mesure de température"},
    {"2a1d", "Type de température"},
    {"2a1e", "Température intermédiaire"},
    {"2a21", "Intervalle de mesure"},
    {"2a23", "Identifiant du système"},
    {"2a24", "Modèle"},
    {"2a25", "Numéro de série"},
    {"2a26", "Version du micrologiciel"},
    {"2a27", "Version du matériel"},
    {"2a28", "Version du logiciel"},
    {"2a29", "Fabricant"},
    {"2a2b", "Heure courante"},
    {"2a35", "Mesure de tension artérielle"},
    {"2a37", "Mesure de fréquence cardiaque"},
    {"2a38", "Position du capteur cardiaque"},
    {"2a39", "Commande du cardiofréquencemètre"},
    {"2a49", "Fonctions du tensiomètre"},
    {"2a4d", "Rapport HID"},
    {"2a50", "Identifiant PnP"},
    {"2a53", "Mesure de course"},
    {"2a5b", "Mesure de vitesse et de cadence"},
    {"2a5d", "Position du capteur"},
    {"2a63", "Mesure de puissance"},
    {"2a6d", "Pression"},
    {"2a6e", "Température"},
    {"2a6f", "Humidité"},
    {"2a9d", "Mesure de poids"},
    {"2a9e", "Fonctions de la balance"},
    // port série BLE de Nordic (NUS)
    {"6e400001-b5a3-f393-e0a9-e50e24dcca9e", "Port série BLE (Nordic UART)"},
    {"6e400002-b5a3-f393-e0a9-e50e24dcca9e", "Réception du port série (y écrire)"},
    {"6e400003-b5a3-f393-e0a9-e50e24dcca9e", "Émission du port série (notifications)"},
};

bool hexOnly(const std::string& s)
{
    for (char c : s)
        if (hexDigit(c) < 0) return false;
    return !s.empty();
}

std::string lowered(std::string s)
{
    for (char& c : s) c = lowerAscii(c);
    return s;
}

double scaled(std::int32_t mantissa, int exponent)
{
    // une division pour les exposants négatifs : 365 × 10⁻¹ donne 36,5 exactement
    return exponent >= 0 ? static_cast<double>(mantissa) * std::pow(10.0, exponent) : static_cast<double>(mantissa) / std::pow(10.0, -exponent);
}

}  // namespace

std::string normalUuid(const std::string& text)
{
    std::string t = trimmed(text);
    if (t.size() >= 2 && t.front() == '{' && t.back() == '}') t = trimmed(t.substr(1, t.size() - 2));
    if (t.size() > 2 && t[0] == '0' && (t[1] == 'x' || t[1] == 'X')) t = t.substr(2);
    if ((t.size() == 4 || t.size() == 8) && hexOnly(t)) return lowered(std::string(8 - t.size(), '0') + t) + kBaseSuffix;
    std::string digits;
    if (t.size() == 36) {
        for (std::size_t i = 0; i < 36; ++i) {
            if (i == 8 || i == 13 || i == 18 || i == 23) {
                if (t[i] != '-') return std::string();
            } else {
                digits += t[i];
            }
        }
    } else if (t.size() == 32) {
        digits = t;
    } else {
        return std::string();
    }
    if (!hexOnly(digits)) return std::string();
    digits = lowered(digits);
    return digits.substr(0, 8) + "-" + digits.substr(8, 4) + "-" + digits.substr(12, 4) + "-" + digits.substr(16, 4) + "-" + digits.substr(20, 12);
}

std::string shortUuid(const std::string& uuid)
{
    const std::string u = lowered(uuid);
    if (u.size() == 36 && u.compare(8, 28, kBaseSuffix) == 0) return u.compare(0, 4, "0000") == 0 ? u.substr(4, 4) : u.substr(0, 8);
    return u;
}

std::string gattName(const std::string& uuid)
{
    const std::string n = normalUuid(uuid);
    if (n.empty()) return std::string();
    const std::string s = shortUuid(n);
    for (const Named& x : kGattNames)
        if (s == x.uuid) return x.name;
    return std::string();
}

std::string gattLabel(const std::string& uuid)
{
    const std::string name = gattName(uuid);
    const std::string n = normalUuid(uuid);
    const std::string s = n.empty() ? uuid : shortUuid(n);
    return name.empty() ? s : s + " (" + name + ")";
}

std::string propertiesText(std::uint32_t p)
{
    static const std::pair<std::uint32_t, const char*> kNames[] = {
        {kPropRead, "lecture"},           {kPropWrite, "écriture"},         {kPropWriteWithoutResponse, "écriture sans réponse"},
        {kPropNotify, "notification"},    {kPropIndicate, "indication"},    {kPropBroadcast, "diffusion"},
        {kPropSignedWrite, "écriture signée"}, {kPropExtended, "propriétés étendues"}};
    std::string out;
    for (const auto& n : kNames)
        if (p & n.first) out += (out.empty() ? "" : ", ") + std::string(n.second);
    return out.empty() ? std::string("aucune") : out;
}

std::size_t findCharacteristic(const std::vector<Characteristic>& all, const std::string& uuid, const std::string& service, const std::string& device)
{
    const char* const kExample = " : son UUID, court (« 2A19 ») ou entier (« 00002a19-0000-1000-8000-00805f9b34fb »)";
    const std::string u = normalUuid(uuid);
    if (u.empty()) {
        if (trimmed(uuid).empty()) fail(std::string("la caractéristique n'est pas désignée") + kExample);
        fail("« " + uuid + " » n'est pas un UUID de caractéristique" + kExample);
    }
    std::string s;
    if (!trimmed(service).empty()) {
        s = normalUuid(service);
        if (s.empty()) fail("« " + service + " » n'est pas un UUID de service : court (« 180F ») ou entier, ou vide pour le premier service qui a la caractéristique");
    }
    for (std::size_t i = 0; i < all.size(); ++i)
        if (all[i].uuid == u && (s.empty() || all[i].service == s)) return i;
    fail("l'appareil « " + device + " » n'a pas de caractéristique " + gattLabel(u) + (s.empty() ? std::string() : " dans le service " + gattLabel(s)) +
         " : « Lister les caractéristiques » donne les siennes");
}

std::string attErrorText(std::uint8_t code)
{
    switch (code) {
        case 0x01: return "poignée invalide";
        case 0x02: return "lecture non permise";
        case 0x03: return "écriture non permise";
        case 0x04: return "requête mal formée";
        case 0x05: return "authentification insuffisante";
        case 0x06: return "requête non prise en charge";
        case 0x07: return "position invalide";
        case 0x08: return "autorisation insuffisante";
        case 0x09: return "file d'écriture pleine";
        case 0x0A: return "attribut introuvable";
        case 0x0B: return "attribut trop court pour une lecture longue";
        case 0x0C: return "clé de chiffrement trop courte";
        case 0x0D: return "taille de valeur refusée";
        case 0x0E: return "erreur improbable";
        case 0x0F: return "chiffrement insuffisant";
        case 0x10: return "type de groupe non pris en charge";
        case 0x11: return "ressources insuffisantes";
        case 0x12: return "base d'attributs désynchronisée";
        case 0x13: return "valeur non permise";
        case 0xFC: return "écriture refusée";
        case 0xFD: return "descripteur des notifications mal configuré";
        case 0xFE: return "opération déjà en cours";
        case 0xFF: return "valeur hors des bornes";
        default: break;
    }
    if (code >= 0x80 && code <= 0x9F) return "erreur de l'application de l'appareil";
    return std::string();
}

bool attNeedsPairing(std::uint8_t code) { return code == 0x05 || code == 0x08 || code == 0x0C || code == 0x0F; }

HeartRate heartRate(const std::vector<std::uint8_t>& v)
{
    if (v.empty()) fail("la mesure de fréquence cardiaque est vide : au moins 2 octets (les drapeaux, puis les battements par minute)");
    const std::uint8_t flags = v[0];
    std::size_t need = 1 + ((flags & 0x01) ? 2 : 1) + ((flags & 0x08) ? 2 : 0);
    if (v.size() < need) {
        char b[8];
        std::snprintf(b, sizeof b, "0x%02x", static_cast<unsigned>(flags));
        fail("la mesure de fréquence cardiaque est trop courte : " + std::to_string(v.size()) + " octet" + (v.size() > 1 ? "s" : "") + ", il en faut " +
             std::to_string(need) + " d'après ses drapeaux (" + b + ")");
    }
    HeartRate h;
    std::size_t p = 1;
    if (flags & 0x01) {
        h.bpm = le16(&v[p]);
        p += 2;
    } else {
        h.bpm = v[p];
        p += 1;
    }
    h.contactSupported = (flags & 0x04) != 0;
    h.contact = h.contactSupported && (flags & 0x02) != 0;
    if (flags & 0x08) {
        h.energy = le16(&v[p]);
        p += 2;
    }
    if (flags & 0x10)
        for (; p + 1 < v.size(); p += 2) h.rr.push_back(le16(&v[p]) / 1024.0);   // en 1/1024 s
    return h;
}

double ieee11073(const std::vector<std::uint8_t>& v, std::size_t offset, bool sfloat)
{
    const std::size_t n = sfloat ? 2 : 4;
    if (offset > v.size() || v.size() - offset < n)
        fail("pas assez d'octets pour un nombre IEEE 11073 sur " + std::to_string(n * 8) + " bits à la position " + std::to_string(offset) + " : la valeur en a " +
             std::to_string(v.size()));
    if (sfloat) {
        const std::uint16_t raw = le16(&v[offset]);
        switch (raw) {
            case 0x07FE: return std::numeric_limits<double>::infinity();
            case 0x0802: return -std::numeric_limits<double>::infinity();
            case 0x07FF: case 0x0800: case 0x0801: return kNaN;
            default: break;
        }
        std::int32_t m = raw & 0x0FFF;
        if (m >= 0x0800) m -= 0x1000;
        int e = raw >> 12;
        if (e >= 8) e -= 16;
        return scaled(m, e);
    }
    const std::uint32_t raw = le32(&v[offset]);
    switch (raw) {
        case 0x007FFFFEu: return std::numeric_limits<double>::infinity();
        case 0x00800002u: return -std::numeric_limits<double>::infinity();
        case 0x007FFFFFu: case 0x00800000u: case 0x00800001u: return kNaN;
        default: break;
    }
    std::int32_t m = static_cast<std::int32_t>(raw & 0x00FFFFFFu);
    if (m >= 0x00800000) m -= 0x01000000;
    const int e = static_cast<std::int8_t>(raw >> 24);
    return scaled(m, e);
}

// ------------------------------------------------------------------------------------------------------------------
// D-Bus
// ------------------------------------------------------------------------------------------------------------------

namespace dbus {

namespace {

[[noreturn]] void bad(const std::string& what) { throw Failure("message D-Bus invalide : " + what); }

bool basicType(char c)
{
    switch (c) {
        case 'y': case 'b': case 'n': case 'q': case 'i': case 'u': case 'x': case 't': case 'd': case 'h': case 's': case 'o': case 'g':
            return true;
        default: return false;
    }
}

// Un type complet de la signature, à partir de pos ; faux s'il est invalide. arrays, structs : la profondeur atteinte.
bool completeType(const std::string& s, std::size_t& pos, int arrays, int structs)
{
    if (pos >= s.size()) return false;
    const char c = s[pos];
    if (basicType(c) || c == 'v') {
        ++pos;
        return true;
    }
    if (c == 'a') {
        if (arrays >= 32) return false;
        ++pos;
        if (pos < s.size() && s[pos] == '{') {   // une entrée de dictionnaire : seulement ici
            if (structs >= 32) return false;
            ++pos;
            if (pos >= s.size() || !basicType(s[pos])) return false;
            ++pos;
            if (!completeType(s, pos, arrays + 1, structs + 1)) return false;
            if (pos >= s.size() || s[pos] != '}') return false;
            ++pos;
            return true;
        }
        return completeType(s, pos, arrays + 1, structs);
    }
    if (c == '(') {
        if (structs >= 32) return false;
        ++pos;
        if (pos < s.size() && s[pos] == ')') return false;   // une structure vide
        while (pos < s.size() && s[pos] != ')')
            if (!completeType(s, pos, arrays, structs + 1)) return false;
        if (pos >= s.size()) return false;
        ++pos;
        return true;
    }
    return false;
}

bool singleType(const std::string& s)
{
    if (s.empty() || s.size() > 255) return false;
    std::size_t pos = 0;
    return completeType(s, pos, 0, 0) && pos == s.size();
}

std::size_t alignOf(char c)
{
    switch (c) {
        case 'n': case 'q': return 2;
        case 'b': case 'i': case 'u': case 'h': case 's': case 'o': case 'a': return 4;
        case 'x': case 't': case 'd': case '(': case '{': return 8;
        default: return 1;   // y, g, v
    }
}

// La fin du type complet qui commence à pos (la signature est déjà vérifiée).
std::size_t typeEnd(const std::string& s, std::size_t pos)
{
    std::size_t p = pos;
    if (!completeType(s, p, 0, 0)) bad("signature");
    return p;
}

class Writer {
public:
    explicit Writer(bool big) : big_(big) {}
    std::vector<std::uint8_t> out;

    void pad(std::size_t a)
    {
        while (out.size() % a) out.push_back(0);
    }
    void put8(std::uint8_t v) { out.push_back(v); }
    void put16(std::uint16_t v)
    {
        if (big_) {
            put8(static_cast<std::uint8_t>(v >> 8));
            put8(static_cast<std::uint8_t>(v));
        } else {
            put8(static_cast<std::uint8_t>(v));
            put8(static_cast<std::uint8_t>(v >> 8));
        }
    }
    void put32(std::uint32_t v)
    {
        for (int k = 0; k < 4; ++k) put8(static_cast<std::uint8_t>(v >> (big_ ? 24 - 8 * k : 8 * k)));
    }
    void put64(std::uint64_t v)
    {
        for (int k = 0; k < 8; ++k) put8(static_cast<std::uint8_t>(v >> (big_ ? 56 - 8 * k : 8 * k)));
    }
    void set32(std::size_t at, std::uint32_t v)
    {
        for (int k = 0; k < 4; ++k) out[at + static_cast<std::size_t>(k)] = static_cast<std::uint8_t>(v >> (big_ ? 24 - 8 * k : 8 * k));
    }

    void text32(const std::string& s)
    {
        if (s.find('\0') != std::string::npos) fail("une chaîne D-Bus ne peut pas contenir de caractère nul");
        pad(4);
        put32(static_cast<std::uint32_t>(s.size()));
        out.insert(out.end(), s.begin(), s.end());
        put8(0);
    }
    void text8(const std::string& s)
    {
        put8(static_cast<std::uint8_t>(s.size()));
        out.insert(out.end(), s.begin(), s.end());
        put8(0);
    }

    void value(const std::string& sig, std::size_t& pos, const Value& v, int depth)
    {
        if (depth > 64) fail("valeur D-Bus trop imbriquée");
        const char t = sig[pos];
        if (v.type != t) fail(std::string("une valeur D-Bus ne s'accorde pas à sa signature (« ") + t + " » attendu)");
        switch (t) {
            case 'y': put8(static_cast<std::uint8_t>(v.u)); break;
            case 'b': pad(4); put32(v.u ? 1u : 0u); break;
            case 'n': pad(2); put16(static_cast<std::uint16_t>(static_cast<std::int16_t>(v.i))); break;
            case 'q': pad(2); put16(static_cast<std::uint16_t>(v.u)); break;
            case 'i': pad(4); put32(static_cast<std::uint32_t>(static_cast<std::int32_t>(v.i))); break;
            case 'u':
            case 'h': pad(4); put32(static_cast<std::uint32_t>(v.u)); break;
            case 'x': pad(8); put64(static_cast<std::uint64_t>(v.i)); break;
            case 't': pad(8); put64(v.u); break;
            case 'd': {
                pad(8);
                std::uint64_t b;
                std::memcpy(&b, &v.d, 8);
                put64(b);
                break;
            }
            case 's': text32(v.s); break;
            case 'o':
                if (!validPath(v.s)) fail("chemin d'objet D-Bus invalide : « " + v.s + " »");
                text32(v.s);
                break;
            case 'g':
                if (!validSignature(v.s)) fail("signature D-Bus invalide : « " + v.s + " »");
                text8(v.s);
                break;
            case 'v': {
                if (v.items.size() != 1 || !singleType(v.items[0].signature)) fail("variant D-Bus sans valeur, ou à la signature invalide");
                text8(v.items[0].signature);
                std::size_t p = 0;
                value(v.items[0].signature, p, v.items[0], depth + 1);
                break;
            }
            case 'a': {
                const std::size_t elem = pos + 1;
                const std::size_t elemEnd = typeEnd(sig, pos);   // la fin du tableau est celle de son élément
                pad(4);
                const std::size_t lenAt = out.size();
                put32(0);
                pad(alignOf(sig[elem]));
                const std::size_t start = out.size();
                if (sig[elem] == 'y' && v.items.empty()) {
                    out.insert(out.end(), v.s.begin(), v.s.end());
                } else {
                    for (const Value& item : v.items) {
                        std::size_t p = elem;
                        value(sig, p, item, depth + 1);
                    }
                }
                const std::size_t len = out.size() - start;
                if (len > (std::size_t(1) << 26)) fail("tableau D-Bus trop long");
                set32(lenAt, static_cast<std::uint32_t>(len));
                pos = elemEnd;
                return;
            }
            case '(': {
                pad(8);
                ++pos;
                for (const Value& f : v.items) {
                    if (sig[pos] == ')') fail("structure D-Bus : trop de champs");
                    value(sig, pos, f, depth + 1);
                }
                if (sig[pos] != ')') fail("structure D-Bus : trop peu de champs");
                ++pos;
                return;
            }
            case '{': {
                if (v.items.size() != 2) fail("entrée de dictionnaire D-Bus sans clé ou sans valeur");
                pad(8);
                ++pos;
                value(sig, pos, v.items[0], depth + 1);
                value(sig, pos, v.items[1], depth + 1);
                if (sig[pos] != '}') fail("entrée de dictionnaire D-Bus mal formée");
                ++pos;
                return;
            }
            default: fail(std::string("type D-Bus inconnu : « ") + t + " »");
        }
        ++pos;
    }

private:
    bool big_;
};

class Reader {
public:
    Reader(const std::uint8_t* d, std::size_t n, bool big) : d_(d), n_(n), big_(big) {}
    std::size_t pos = 0;

    void align(std::size_t a)
    {
        const std::size_t p = (pos + a - 1) / a * a;
        if (p > n_) bad("tronqué");
        for (std::size_t i = pos; i < p; ++i)
            if (d_[i] != 0) bad("bourrage non nul");
        pos = p;
    }
    void need(std::size_t k)
    {
        if (k > n_ - pos) bad("tronqué");
    }
    std::uint8_t get8()
    {
        need(1);
        return d_[pos++];
    }
    std::uint16_t get16()
    {
        need(2);
        const std::uint16_t v = big_ ? static_cast<std::uint16_t>((d_[pos] << 8) | d_[pos + 1]) : static_cast<std::uint16_t>(d_[pos] | (d_[pos + 1] << 8));
        pos += 2;
        return v;
    }
    std::uint32_t get32()
    {
        need(4);
        std::uint32_t v = 0;
        for (int k = 0; k < 4; ++k) v |= static_cast<std::uint32_t>(d_[pos + static_cast<std::size_t>(k)]) << (big_ ? 24 - 8 * k : 8 * k);
        pos += 4;
        return v;
    }
    std::uint64_t get64()
    {
        need(8);
        std::uint64_t v = 0;
        for (int k = 0; k < 8; ++k) v |= static_cast<std::uint64_t>(d_[pos + static_cast<std::size_t>(k)]) << (big_ ? 56 - 8 * k : 8 * k);
        pos += 8;
        return v;
    }
    std::string text(std::size_t len)
    {
        if (len > n_ - pos || n_ - pos - len < 1) bad("chaîne tronquée");
        std::string s(reinterpret_cast<const char*>(d_ + pos), len);
        if (s.find('\0') != std::string::npos) bad("caractère nul dans une chaîne");
        if (d_[pos + len] != 0) bad("chaîne non terminée");
        if (!validUtf8(d_ + pos, len)) bad("chaîne qui n'est pas de l'UTF-8");
        pos += len + 1;
        return s;
    }

    Value value(const std::string& sig, std::size_t& spos, int depth)
    {
        if (++count_ > kMaxValues) bad("trop de valeurs");
        if (depth > 64) bad("trop imbriqué");
        const char t = sig[spos];
        Value v;
        v.type = t;
        switch (t) {
            case 'y': v.u = get8(); break;
            case 'b':
                align(4);
                v.u = get32();
                if (v.u > 1) bad("booléen qui n'est ni 0 ni 1");
                break;
            case 'n': align(2); v.i = static_cast<std::int16_t>(get16()); break;
            case 'q': align(2); v.u = get16(); break;
            case 'i': align(4); v.i = static_cast<std::int32_t>(get32()); break;
            case 'u':
            case 'h': align(4); v.u = get32(); break;
            case 'x': align(8); v.i = static_cast<std::int64_t>(get64()); break;
            case 't': align(8); v.u = get64(); break;
            case 'd': {
                align(8);
                const std::uint64_t b = get64();
                std::memcpy(&v.d, &b, 8);
                break;
            }
            case 's':
            case 'o': {
                align(4);
                const std::uint32_t len = get32();
                v.s = text(len);
                if (t == 'o' && !validPath(v.s)) bad("chemin d'objet invalide");
                break;
            }
            case 'g': {
                const std::uint8_t len = get8();
                v.s = text(len);
                if (!validSignature(v.s)) bad("signature invalide");
                break;
            }
            case 'v': {
                const std::uint8_t len = get8();
                const std::string inner = text(len);
                if (!singleType(inner)) bad("variant à la signature invalide");
                std::size_t p = 0;
                v.items.push_back(value(inner, p, depth + 1));
                break;
            }
            case 'a': {
                align(4);
                const std::uint32_t len = get32();
                if (len > (1u << 26)) bad("tableau trop long");
                const std::size_t elem = spos + 1;
                const std::size_t elemEnd = typeEnd(sig, spos);   // la fin du tableau est celle de son élément
                align(alignOf(sig[elem]));
                if (len > n_ - pos) bad("tableau tronqué");
                const std::size_t end = pos + len;
                v.signature = sig.substr(spos, elemEnd - spos);
                if (sig[elem] == 'y') {
                    v.s.assign(reinterpret_cast<const char*>(d_ + pos), len);
                    pos = end;
                } else {
                    while (pos < end) {
                        std::size_t p = elem;
                        v.items.push_back(value(sig, p, depth + 1));
                        if (pos > end) bad("élément de tableau qui déborde");
                    }
                }
                spos = elemEnd;
                return v;
            }
            case '(': {
                align(8);
                const std::size_t start = spos;
                ++spos;
                while (sig[spos] != ')') v.items.push_back(value(sig, spos, depth + 1));
                ++spos;
                v.signature = sig.substr(start, spos - start);
                return v;
            }
            case '{': {
                align(8);
                const std::size_t start = spos;
                ++spos;
                v.items.push_back(value(sig, spos, depth + 1));
                v.items.push_back(value(sig, spos, depth + 1));
                ++spos;   // '}'
                v.signature = sig.substr(start, spos - start);
                return v;
            }
            default: bad(std::string("type inconnu « ") + t + " »");
        }
        v.signature = std::string(1, t);
        ++spos;
        return v;
    }

private:
    const std::uint8_t* d_;
    std::size_t n_;
    bool big_;
    std::size_t count_ = 0;
};

const std::string kFieldsSignature = "a(yv)";

}  // namespace

Value Value::u8(std::uint8_t v)
{
    Value x;
    x.type = 'y';
    x.signature = "y";
    x.u = v;
    return x;
}
Value Value::flag(bool v)
{
    Value x;
    x.type = 'b';
    x.signature = "b";
    x.u = v ? 1 : 0;
    return x;
}
Value Value::i16(std::int16_t v)
{
    Value x;
    x.type = 'n';
    x.signature = "n";
    x.i = v;
    return x;
}
Value Value::u16(std::uint16_t v)
{
    Value x;
    x.type = 'q';
    x.signature = "q";
    x.u = v;
    return x;
}
Value Value::i32(std::int32_t v)
{
    Value x;
    x.type = 'i';
    x.signature = "i";
    x.i = v;
    return x;
}
Value Value::u32(std::uint32_t v)
{
    Value x;
    x.type = 'u';
    x.signature = "u";
    x.u = v;
    return x;
}
Value Value::i64(std::int64_t v)
{
    Value x;
    x.type = 'x';
    x.signature = "x";
    x.i = v;
    return x;
}
Value Value::u64(std::uint64_t v)
{
    Value x;
    x.type = 't';
    x.signature = "t";
    x.u = v;
    return x;
}
Value Value::f64(double v)
{
    Value x;
    x.type = 'd';
    x.signature = "d";
    x.d = v;
    return x;
}
Value Value::str(const std::string& v)
{
    Value x;
    x.type = 's';
    x.signature = "s";
    x.s = v;
    return x;
}
Value Value::obj(const std::string& v)
{
    Value x;
    x.type = 'o';
    x.signature = "o";
    x.s = v;
    return x;
}
Value Value::sig(const std::string& v)
{
    Value x;
    x.type = 'g';
    x.signature = "g";
    x.s = v;
    return x;
}
Value Value::bytes(const std::vector<std::uint8_t>& v)
{
    Value x;
    x.type = 'a';
    x.signature = "ay";
    x.s.assign(v.begin(), v.end());
    return x;
}
Value Value::variant(const Value& inner)
{
    Value x;
    x.type = 'v';
    x.signature = "v";
    x.items.push_back(inner);
    return x;
}
Value Value::array(const std::string& elementSignature, std::vector<Value> items)
{
    Value x;
    x.type = 'a';
    x.signature = "a" + elementSignature;
    if (elementSignature == "y") {
        for (const Value& b : items) x.s += static_cast<char>(b.u);
    } else {
        x.items = std::move(items);
    }
    return x;
}
Value Value::structure(std::vector<Value> fields)
{
    Value x;
    x.type = '(';
    x.signature = "(";
    for (const Value& f : fields) x.signature += f.signature;
    x.signature += ")";
    x.items = std::move(fields);
    return x;
}
Value Value::entry(const Value& key, const Value& value)
{
    Value x;
    x.type = '{';
    x.signature = "{" + key.signature + value.signature + "}";
    x.items.push_back(key);
    x.items.push_back(value);
    return x;
}

const Value& Value::unwrapped() const
{
    const Value* v = this;
    while (v->type == 'v' && !v->items.empty()) v = &v->items[0];
    return *v;
}

const Value* Value::find(const std::string& key) const
{
    if (type != 'a') return nullptr;
    for (const Value& e : items)
        if (e.type == '{' && e.items.size() == 2 && (e.items[0].type == 's' || e.items[0].type == 'o') && e.items[0].s == key) return &e.items[1];
    return nullptr;
}

bool validSignature(const std::string& signature)
{
    if (signature.size() > 255) return false;
    std::size_t pos = 0;
    while (pos < signature.size())
        if (!completeType(signature, pos, 0, 0)) return false;
    return true;
}

bool validPath(const std::string& path)
{
    if (path.empty() || path[0] != '/') return false;
    if (path.size() == 1) return true;
    if (path.back() == '/') return false;
    char prev = '/';
    for (std::size_t i = 1; i < path.size(); ++i) {
        const char c = path[i];
        if (c == '/') {
            if (prev == '/') return false;
        } else if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) {
            return false;
        }
        prev = c;
    }
    return true;
}

std::vector<std::uint8_t> encode(const Message& m, bool big)
{
    if (m.type < kMethodCall || m.type > kSignal) fail("type de message D-Bus inconnu");
    if (m.serial == 0) fail("un message D-Bus a un numéro de série non nul");
    switch (m.type) {
        case kMethodCall:
            if (m.path.empty() || m.member.empty()) fail("un appel D-Bus a un chemin et une méthode");
            break;
        case kSignal:
            if (m.path.empty() || m.iface.empty() || m.member.empty()) fail("un signal D-Bus a un chemin, une interface et un nom");
            break;
        case kError:
            if (m.errorName.empty() || m.replySerial == 0) fail("une erreur D-Bus a un nom et répond à un message");
            break;
        default:
            if (m.replySerial == 0) fail("une réponse D-Bus répond à un message");
            break;
    }
    if (!validSignature(m.signature)) fail("signature D-Bus invalide : « " + m.signature + " »");
    Writer body(big);
    std::size_t pos = 0;
    for (const Value& v : m.body) {
        if (pos >= m.signature.size()) fail("le corps D-Bus a plus de valeurs que sa signature");
        body.value(m.signature, pos, v, 0);
    }
    if (pos != m.signature.size()) fail("le corps D-Bus a moins de valeurs que sa signature");

    std::vector<Value> fields;
    auto field = [&](std::uint8_t code, const Value& v) { fields.push_back(Value::structure({Value::u8(code), Value::variant(v)})); };
    if (!m.path.empty()) field(1, Value::obj(m.path));
    if (!m.iface.empty()) field(2, Value::str(m.iface));
    if (!m.member.empty()) field(3, Value::str(m.member));
    if (!m.errorName.empty()) field(4, Value::str(m.errorName));
    if (m.replySerial != 0) field(5, Value::u32(m.replySerial));
    if (!m.destination.empty()) field(6, Value::str(m.destination));
    if (!m.sender.empty()) field(7, Value::str(m.sender));
    if (!m.signature.empty()) field(8, Value::sig(m.signature));

    Writer w(big);
    w.put8(big ? 'B' : 'l');
    w.put8(m.type);
    w.put8(m.flags);
    w.put8(1);
    w.put32(static_cast<std::uint32_t>(body.out.size()));
    w.put32(m.serial);
    std::size_t p = 0;
    w.value(kFieldsSignature, p, Value::array("(yv)", std::move(fields)), 0);
    w.pad(8);
    w.out.insert(w.out.end(), body.out.begin(), body.out.end());
    if (w.out.size() > kMaxMessage) fail("message D-Bus trop grand");
    return w.out;
}

std::size_t frameLength(const std::uint8_t* data, std::size_t size)
{
    if (size < 16) return 0;
    if (data[0] != 'l' && data[0] != 'B') bad("boutisme inconnu");
    if (data[3] != 1) bad("version du protocole inconnue");
    const bool big = data[0] == 'B';
    auto at32 = [&](std::size_t at) {
        std::uint32_t v = 0;
        for (int k = 0; k < 4; ++k) v |= static_cast<std::uint32_t>(data[at + static_cast<std::size_t>(k)]) << (big ? 24 - 8 * k : 8 * k);
        return v;
    };
    const std::size_t body = at32(4);
    const std::size_t fields = at32(12);
    if (fields > (std::size_t(1) << 26) || body > kMaxMessage) bad("trop grand");
    const std::size_t header = (16 + fields + 7) / 8 * 8;
    if (header + body > kMaxMessage) bad("trop grand");
    return header + body;
}

Message decode(const std::uint8_t* data, std::size_t size)
{
    const std::size_t frame = frameLength(data, size);
    if (frame == 0 || frame != size) bad("longueur inattendue");
    const bool big = data[0] == 'B';
    Message m;
    m.type = data[1];
    m.flags = data[2];
    if (m.type == 0) bad("type de message nul");
    Reader r(data, size, big);
    r.pos = 4;
    const std::uint32_t bodyLength = r.get32();
    m.serial = r.get32();
    if (m.serial == 0) bad("numéro de série nul");
    std::size_t sp = 0;
    const Value fields = r.value(kFieldsSignature, sp, 0);
    r.align(8);
    if (r.pos + bodyLength != size) bad("corps de longueur inattendue");
    for (const Value& f : fields.items) {
        const std::uint64_t code = f.items[0].u;
        const Value& v = f.items[1].items[0];
        auto expect = [&](char t) {
            if (v.type != t) bad("champ d'en-tête " + std::to_string(code) + " du mauvais type");
        };
        switch (code) {
            case 1: expect('o'); m.path = v.s; break;
            case 2: expect('s'); m.iface = v.s; break;
            case 3: expect('s'); m.member = v.s; break;
            case 4: expect('s'); m.errorName = v.s; break;
            case 5: expect('u'); m.replySerial = static_cast<std::uint32_t>(v.u); break;
            case 6: expect('s'); m.destination = v.s; break;
            case 7: expect('s'); m.sender = v.s; break;
            case 8: expect('g'); m.signature = v.s; break;
            case 9: expect('u'); break;   // des descripteurs de fichiers : jamais négociés, jamais lus
            default: break;               // un champ inconnu s'ignore
        }
    }
    switch (m.type) {
        case kMethodCall:
            if (m.path.empty() || m.member.empty()) bad("appel sans chemin ou sans méthode");
            break;
        case kSignal:
            if (m.path.empty() || m.iface.empty() || m.member.empty()) bad("signal sans chemin, interface ou nom");
            break;
        case kError:
            if (m.errorName.empty() || m.replySerial == 0) bad("erreur sans nom ou sans réponse");
            break;
        case kMethodReturn:
            if (m.replySerial == 0) bad("réponse qui ne répond à rien");
            break;
        default: break;   // un type inconnu s'ignore : son corps n'est pas lu
    }
    if (m.type < kMethodCall || m.type > kSignal) return m;
    if (bodyLength > 0 && m.signature.empty()) bad("corps sans signature");
    std::size_t spos = 0;
    while (spos < m.signature.size()) m.body.push_back(r.value(m.signature, spos, 0));
    if (r.pos != size) bad("corps plus long que sa signature");
    return m;
}

}  // namespace dbus

}  // namespace fl::bt
