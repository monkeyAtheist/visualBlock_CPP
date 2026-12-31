// fl_panel.h — la face-avant des programmes générés par Filaire (0.59). En-tête seul, C++17, sur fl_json.h ; le
// registre et le serveur local sont dans panel_transport.cpp. Copié tel quel dans build/gen.
//
// Un VI exécuté depuis sa face-avant a pour variables des commandes (flrt::Control<T>) et des indicateurs
// (flrt::Indicator<T>) : le diagramme les lit et les écrit comme des variables ordinaires, et la face-avant les montre.
//
//     flrt::Control<double> gain{"v1", "gain", 1.0};
//     const double g = gain;      // une lecture : la valeur de la commande à cet instant
//     gain = 2.0;                 // une écriture : la face-avant la montre
//
// Chaque lecture prend une copie sous le verrou de la variable, chaque écriture la remplace : un autre fil (la page, une
// tâche du diagramme) peut la lire ou la régler en même temps. Un bouton armé (« armement », l'action mécanique de
// LabVIEW) revient à faux quand le diagramme l'a lu.
//
// Les valeurs voyagent en JSON, comme l'éditeur les garde : un booléen, un nombre (un entier de 64 bits hors de ±2^53,
// une chaîne de chiffres ; un flottant qui n'est pas fini, "NaN", "Infinity" ou "-Infinity"), une chaîne (qui n'est pas
// de l'UTF-8 : {"hex":"0a1b…"}), un complexe [réel, imaginaire], un tableau, un dictionnaire (un objet, les clés entières
// en chiffres), une matrice (ses rangées). Une énumération voyage par son entier, un cluster en objet, un champ par
// identifiant : leurs fonctions sont écrites avec les types du projet (fl_panel_types.h). Une image et un son ne
// donnent que leurs dimensions ; les pixels d'une image, l'élément qui la montre les demande à part (picture).
//
// Les propriétés des éléments (format 47 des VI) : un réglage de la fiche d'un élément, que le diagramme lit et écrit
// pendant que le programme tourne (flrt::Property<T>, flrt::property, plus bas), voyage de même.
#pragma once

#include <cerrno>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <initializer_list>
#include <limits>
#include <map>
#include <mutex>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#include "fl_json.h"
#include "panel_events.h"
#include "panel_transport.h"

#if defined(FLRT_PANEL_MATRIX)
#include "fl_algebra.h"
#endif
#if defined(FLRT_PANEL_IMAGE)
#include "fl_image.h"
#endif
#if defined(FLRT_PANEL_SOUND)
#include "fl_sound.h"
#endif

namespace flrt {

// ----------------------------------------------------------------------------------------
// Écrire une valeur en JSON
// ----------------------------------------------------------------------------------------

inline void panel_put(std::string& o, bool v) { o += v ? "true" : "false"; }

// Un entier : un nombre tant qu'un nombre de JavaScript le porte exactement, sinon une chaîne de chiffres.
inline void panel_put_signed(std::string& o, long long v)
{
    const bool exact = v >= -9007199254740992LL && v <= 9007199254740992LL;
    o += exact ? std::to_string(v) : "\"" + std::to_string(v) + "\"";
}
inline void panel_put_unsigned(std::string& o, unsigned long long v)
{
    o += v <= 9007199254740992ULL ? std::to_string(v) : "\"" + std::to_string(v) + "\"";
}
inline void panel_put(std::string& o, int8_t v) { panel_put_signed(o, v); }
inline void panel_put(std::string& o, int16_t v) { panel_put_signed(o, v); }
inline void panel_put(std::string& o, int32_t v) { panel_put_signed(o, v); }
inline void panel_put(std::string& o, int64_t v) { panel_put_signed(o, v); }
inline void panel_put(std::string& o, uint8_t v) { panel_put_unsigned(o, v); }
inline void panel_put(std::string& o, uint16_t v) { panel_put_unsigned(o, v); }
inline void panel_put(std::string& o, uint32_t v) { panel_put_unsigned(o, v); }
inline void panel_put(std::string& o, uint64_t v) { panel_put_unsigned(o, v); }

inline void panel_put(std::string& o, double v)
{
    if (std::isnan(v)) o += "\"NaN\"";
    else if (std::isinf(v)) o += v > 0 ? "\"Infinity\"" : "\"-Infinity\"";
    else o += shortest_text(v);
}

// Un flottant simple : le texte le plus court qui le redonne.
inline void panel_put(std::string& o, float v)
{
    if (!std::isfinite(v)) {
        panel_put(o, static_cast<double>(v));
        return;
    }
    char buf[40];
    for (int digits = 6; digits <= 9; ++digits) {
        std::snprintf(buf, sizeof buf, "%.*g", digits, static_cast<double>(v));
        if (std::strtof(buf, nullptr) == v) break;
    }
    for (char& c : buf)
        if (c == ',') c = '.';   // la virgule du poste, si le programme l'a demandée (plain_number, fl_files.h)
    o += buf;
}

inline void panel_put(std::string& o, const std::string& v)
{
    if (valid_utf8(v)) {
        o += json_quoted(v);
        return;
    }
    // Des octets qui ne sont pas un texte (une trame) : en hexadécimal.
    static const char kHex[] = "0123456789abcdef";
    o += "{\"hex\":\"";
    for (const char ch : v) {
        const unsigned char c = static_cast<unsigned char>(ch);
        o += kHex[c >> 4];
        o += kHex[c & 15u];
    }
    o += "\"}";
}

#if defined(FLRT_COMPLEX)
inline void panel_put(std::string& o, const Complex& v)
{
    o += '[';
    panel_put(o, v.real());
    o += ',';
    panel_put(o, v.imag());
    o += ']';
}
#endif

#if defined(FLRT_PANEL_MATRIX)
inline void panel_put(std::string& o, const Matrix& v)
{
    o += '[';
    for (int32_t i = 0; i < v.rows(); ++i) {
        o += i ? ",[" : "[";
        for (int32_t j = 0; j < v.cols(); ++j) {
            if (j) o += ',';
            panel_put(o, v(i, j));
        }
        o += ']';
    }
    o += ']';
}
#endif

#if defined(FLRT_PANEL_IMAGE)
inline void panel_put(std::string& o, const Image& v)
{
    o += "{\"w\":" + std::to_string(v.width()) + ",\"h\":" + std::to_string(v.height()) + "}";
}
#endif

#if defined(FLRT_PANEL_SOUND)
inline void panel_put(std::string& o, const Sound& v)
{
    o += "{\"n\":" + std::to_string(v.frames()) + ",\"fe\":" + std::to_string(v.rate()) + ",\"voies\":" + std::to_string(v.channels()) + "}";
}
#endif

template <typename T>
inline void panel_put(std::string& o, const std::vector<T>& v);
template <typename K, typename V>
inline void panel_put(std::string& o, const std::map<K, V>& v);

template <typename T>
inline void panel_put(std::string& o, const std::vector<T>& v)
{
    o += '[';
    bool first = true;
    for (const auto& x : v) {
        if (!first) o += ',';
        first = false;
        // Un std::vector<bool> ne donne pas de référence à ses éléments : chacun passe par une copie.
        if constexpr (std::is_same_v<T, bool>) panel_put(o, static_cast<bool>(x));
        else panel_put(o, x);
    }
    o += ']';
}

inline std::string panel_key(const std::string& k) { return k; }
template <typename K>
inline std::string panel_key(const K& k)
{
    return std::to_string(k);
}

template <typename K, typename V>
inline void panel_put(std::string& o, const std::map<K, V>& v)
{
    o += '{';
    bool first = true;
    for (const auto& entry : v) {
        if (!first) o += ',';
        first = false;
        o += json_quoted(panel_key(entry.first));
        o += ':';
        panel_put(o, entry.second);
    }
    o += '}';
}

// ----------------------------------------------------------------------------------------
// Lire une valeur écrite en JSON. Faux, et pourquoi, si elle ne convient pas au type : v n'est alors pas à lire.
// ----------------------------------------------------------------------------------------

inline bool panel_get(const JsonValue& j, bool& v, std::string& why)
{
    if (j.kind != JsonKind::Bool) {
        why = "un booléen est attendu";
        return false;
    }
    v = j.boolean;
    return true;
}

// Un entier de ce type : un nombre entier, ou une chaîne de chiffres, dans ses bornes.
template <typename T>
inline bool panel_get_integer(const JsonValue& j, T& v, std::string& why)
{
    const auto outside = [&]() {
        why = "l'entier sort des bornes de son type (de " + std::to_string((std::numeric_limits<T>::min)()) + " à " +
              std::to_string((std::numeric_limits<T>::max)()) + ")";
        return false;
    };
    if (j.kind == JsonKind::Number) {
        const double d = j.number;
        if (!(d == std::floor(d)) || !std::isfinite(d)) {
            why = "un entier est attendu";
            return false;
        }
        // Les bornes en flottants : celle du haut est exclue, 2^63 et 2^64 n'étant pas dans leurs types.
        const double low = static_cast<double>((std::numeric_limits<T>::min)());
        const double high = std::ldexp(1.0, std::numeric_limits<T>::digits);
        if (d < low || d >= high) return outside();
        v = static_cast<T>(d);
        return true;
    }
    if (j.kind == JsonKind::String) {
        const std::string& s = j.text;
        const bool negative = !s.empty() && s[0] == '-';
        if (s.size() <= (negative ? 1u : 0u) || s.size() > 21 || s.find_first_not_of("0123456789", negative ? 1 : 0) != std::string::npos) {
            why = "un entier est attendu";
            return false;
        }
        errno = 0;
        if (std::is_signed<T>::value) {
            const long long n = std::strtoll(s.c_str(), nullptr, 10);
            if (errno == ERANGE || n < static_cast<long long>((std::numeric_limits<T>::min)()) || n > static_cast<long long>((std::numeric_limits<T>::max)()))
                return outside();
            v = static_cast<T>(n);
        } else {
            if (negative && s != "-0") return outside();
            const unsigned long long n = std::strtoull(s.c_str() + (negative ? 1 : 0), nullptr, 10);
            if (errno == ERANGE || n > static_cast<unsigned long long>((std::numeric_limits<T>::max)())) return outside();
            v = static_cast<T>(n);
        }
        return true;
    }
    why = "un entier est attendu";
    return false;
}
inline bool panel_get(const JsonValue& j, int8_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, int16_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, int32_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, int64_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, uint8_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, uint16_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, uint32_t& v, std::string& why) { return panel_get_integer(j, v, why); }
inline bool panel_get(const JsonValue& j, uint64_t& v, std::string& why) { return panel_get_integer(j, v, why); }

inline bool panel_get(const JsonValue& j, double& v, std::string& why)
{
    if (j.kind == JsonKind::Number) {
        v = j.number;
        return true;
    }
    if (j.kind == JsonKind::String) {
        if (j.text == "NaN") v = std::numeric_limits<double>::quiet_NaN();
        else if (j.text == "Infinity") v = std::numeric_limits<double>::infinity();
        else if (j.text == "-Infinity") v = -std::numeric_limits<double>::infinity();
        else {
            why = "un nombre est attendu";
            return false;
        }
        return true;
    }
    why = "un nombre est attendu";
    return false;
}

inline bool panel_get(const JsonValue& j, float& v, std::string& why)
{
    double d = 0;
    if (!panel_get(j, d, why)) return false;
    v = static_cast<float>(d);   // au-delà de ce que porte un flottant simple : l'infini, comme une conversion du diagramme
    return true;
}

inline bool panel_get(const JsonValue& j, std::string& v, std::string& why)
{
    if (j.kind == JsonKind::String) {
        v = j.text;
        return true;
    }
    // Des octets, en hexadécimal : {"hex":"0a1b"}.
    if (j.kind == JsonKind::Object && j.members.size() == 1 && j.members[0].name == "hex" && j.members[0].value.kind == JsonKind::String) {
        const std::string& hex = j.members[0].value.text;
        const auto digit = [](char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; };
        if (hex.size() % 2 != 0) {
            why = "des octets s'écrivent par deux chiffres hexadécimaux";
            return false;
        }
        v.clear();
        for (std::size_t k = 0; k < hex.size(); k += 2) {
            const int a = digit(hex[k]);
            const int b = digit(hex[k + 1]);
            if (a < 0 || b < 0) {
                why = "des octets s'écrivent par deux chiffres hexadécimaux";
                return false;
            }
            v += static_cast<char>(a * 16 + b);
        }
        return true;
    }
    why = "un texte est attendu";
    return false;
}

#if defined(FLRT_COMPLEX)
inline bool panel_get(const JsonValue& j, Complex& v, std::string& why)
{
    double re = 0;
    double im = 0;
    if (j.kind == JsonKind::Array && j.items.size() == 2 && panel_get(j.items[0], re, why) && panel_get(j.items[1], im, why)) {
        v = Complex(re, im);
        return true;
    }
    if (j.kind != JsonKind::Array && panel_get(j, re, why)) {
        v = Complex(re, 0.0);
        return true;
    }
    why = "un complexe est attendu : [réel, imaginaire]";
    return false;
}
#endif

#if defined(FLRT_PANEL_MATRIX)
inline bool panel_get(const JsonValue& j, Matrix& v, std::string& why)
{
    if (j.kind != JsonKind::Array) {
        why = "une matrice est attendue : ses rangées";
        return false;
    }
    Rows rows;
    for (const JsonValue& line : j.items) {
        if (line.kind != JsonKind::Array || (!rows.empty() && line.items.size() != rows[0].size())) {
            why = "une matrice est attendue : des rangées de même longueur";
            return false;
        }
        std::vector<double> row;
        for (const JsonValue& x : line.items) {
            double d = 0;
            if (!panel_get(x, d, why)) return false;
            row.push_back(d);
        }
        rows.push_back(std::move(row));
    }
    v = Matrix(rows);
    return true;
}
#endif

#if defined(FLRT_PANEL_IMAGE)
inline bool panel_get(const JsonValue&, Image&, std::string& why)
{
    why = "une image ne se règle pas depuis la face-avant";
    return false;
}
#endif

#if defined(FLRT_PANEL_SOUND)
inline bool panel_get(const JsonValue&, Sound&, std::string& why)
{
    why = "un son ne se règle pas depuis la face-avant";
    return false;
}
#endif

template <typename T>
inline bool panel_get(const JsonValue& j, std::vector<T>& v, std::string& why);
template <typename K, typename V>
inline bool panel_get(const JsonValue& j, std::map<K, V>& v, std::string& why);

template <typename T>
inline bool panel_get(const JsonValue& j, std::vector<T>& v, std::string& why)
{
    if (j.kind != JsonKind::Array) {
        why = "un tableau est attendu";
        return false;
    }
    v.clear();
    v.reserve(j.items.size());
    for (std::size_t k = 0; k < j.items.size(); ++k) {
        T item{};
        if (!panel_get(j.items[k], item, why)) {
            why = "élément " + std::to_string(k) + " : " + why;
            return false;
        }
        v.push_back(std::move(item));
    }
    return true;
}

inline bool panel_get_key(const std::string& name, std::string& k, std::string&)
{
    k = name;
    return true;
}
template <typename K>
inline bool panel_get_key(const std::string& name, K& k, std::string& why)
{
    JsonValue text;
    text.kind = JsonKind::String;
    text.text = name;
    return panel_get_integer(text, k, why);
}

template <typename K, typename V>
inline bool panel_get(const JsonValue& j, std::map<K, V>& v, std::string& why)
{
    if (j.kind != JsonKind::Object) {
        why = "un dictionnaire est attendu";
        return false;
    }
    v.clear();
    for (const JsonMember& m : j.members) {
        K key{};
        V value{};
        if (!panel_get_key(m.name, key, why) || !panel_get(m.value, value, why)) {
            why = "clé « " + m.name + " » : " + why;
            return false;
        }
        v[key] = std::move(value);   // une clé donnée deux fois garde sa dernière valeur
    }
    return true;
}

// Le membre d'un objet : celui d'un cluster, par l'identifiant de son champ (fl_panel_types.h).
inline const JsonValue* panel_member(const JsonValue& j, const char* name)
{
    const JsonValue* found = nullptr;
    for (const JsonMember& m : j.members)
        if (m.name == name) found = &m.value;
    return found;
}

// ----------------------------------------------------------------------------------------
// Une variable de la face-avant
// ----------------------------------------------------------------------------------------

// Où vit une variable de la face-avant : dans le VI d'où part le programme, ou dans le projet — une variable globale, que
// tous les VI lisent et écrivent (fl_globals.h), et où un bouton ne s'arme pas.
enum class PanelScope { Vi, Project };

template <typename T>
class PanelValue : public fl::panel::Slot {
public:
    PanelValue(const char* id_, const char* name_, bool control_, T initial, PanelScope scope = PanelScope::Vi) : initial_(std::move(initial)), value_(initial_)
    {
        id = id_;
        name = name_;
        control = control_;
        everyone = scope == PanelScope::Project;
        // L'inscription d'abord, la version ensuite, jamais l'inverse. Prise d'abord, la version pouvait déjà être celle
        // d'un état rassemblé sans cette variable, pas encore dans la liste : la page, qui ne redemande que ce qui a changé
        // depuis l'état qu'elle tient, ne la recevait alors jamais — une commande locale née au départ du diagramme lui
        // restait inconnue. Inscrite sans version, elle n'est dans aucun état ; puis elle est dans le suivant.
        fl::panel::add(*this);   // la valeur de départ que donne l'exécution, s'il y en a une, la remplace
        const std::lock_guard<std::mutex> lock(mu_);
        changed_ = fl::panel::nextVersion();
    }
    ~PanelValue() override { fl::panel::remove(*this); }
    PanelValue(const PanelValue&) = delete;
    PanelValue& operator=(const PanelValue&) = delete;

    // Une lecture : la valeur de cet instant. Un bouton armé revient alors à faux, sauf s'il est encore tenu : il y
    // reviendra quand il sera relâché.
    operator T() const
    {
        const std::lock_guard<std::mutex> lock(mu_);
        T v = value_;
        if constexpr (std::is_same_v<T, bool>) {
            if (latch_ && v) {
                if (held_) {
                    read_ = true;
                } else {
                    value_ = false;
                    latch_ = false;
                    changed_ = fl::panel::nextVersion();
                }
            }
        }
        return v;
    }

    // Une écriture : la face-avant la montrera. Une valeur qui ne change pas ne lui est pas renvoyée, sauf si elle est
    // tracée : chaque écriture est alors un point de son graphe déroulant.
    PanelValue& operator=(const T& v)
    {
        const std::lock_guard<std::mutex> lock(mu_);
        stamp(v);
        value_ = v;
        settle();
        return *this;
    }
    PanelValue& operator=(T&& v)
    {
        const std::lock_guard<std::mutex> lock(mu_);
        stamp(v);
        value_ = std::move(v);
        settle();
        return *this;
    }

    // Sa valeur, comme une lecture.
    T get() const { return *this; }

    // Une lecture sans copie : f reçoit la valeur, sous le verrou — une case d'un grand tableau, son nombre de lignes.
    template <typename F>
    auto peek(F f) const
    {
        const std::lock_guard<std::mutex> lock(mu_);
        return f(static_cast<const T&>(value_));
    }
    // Une écriture sur place : f change la valeur, sous le verrou — une case d'un grand tableau, une ligne de plus à un
    // journal. La fenêtre reçoit la valeur, changée ou non.
    template <typename F>
    void edit(F f)
    {
        static_assert(!std::is_arithmetic_v<T>, "un nombre s'écrit par « = » : chaque écriture est un point de sa trace");
        const std::lock_guard<std::mutex> lock(mu_);
        f(value_);
        changed_ = fl::panel::nextVersion();
        settle();
    }

    bool snapshot(std::uint64_t since, std::string& json, std::uint64_t& changed) const override
    {
        T copy{};
        {
            const std::lock_guard<std::mutex> lock(mu_);
            changed = changed_;
            if (changed <= since) return false;
            copy = value_;
        }
        panel_put(json, copy);   // hors du verrou : un grand tableau prend son temps
#if defined(FLRT_PANEL_IMAGE)
        // Une image de la même taille en est une autre : son numéro le dit à la page, qui en redemande les pixels.
        if constexpr (std::is_same_v<T, Image>) json.insert(json.size() - 1, ",\"v\":" + std::to_string(changed));
#endif
        return true;
    }

#if defined(FLRT_PANEL_IMAGE)
    bool picture(fl::panel::Picture& out) const override
    {
        if constexpr (std::is_same_v<T, Image>) {
            const std::lock_guard<std::mutex> lock(mu_);
            out.width = value_.width();
            out.height = value_.height();
            out.pixels = value_.pixels();
            return true;
        } else {
            return fl::panel::Slot::picture(out);
        }
    }
#endif

    bool assign(const std::string& json, bool latch, bool held, std::string& error) override
    {
        T v{};
        try {
            const JsonValue doc = JsonReader(json).document();
            if (!panel_get(doc, v, error)) return false;
        } catch (const JsonFault& f) {
            error = "la valeur ne se lit pas : " + f.what;
            return false;
        } catch (const std::exception& e) {
            error = e.what();
            return false;
        }
        const std::lock_guard<std::mutex> lock(mu_);
        value_ = std::move(v);
        if constexpr (std::is_same_v<T, bool>) {
            latch_ = latch && value_;
            held_ = latch_ && held;
            read_ = false;
        } else {
            (void)latch;
            (void)held;
        }
        changed_ = fl::panel::nextVersion();
        return true;
    }

    std::uint64_t changed() const override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        return changed_;
    }

    void trace(std::size_t capacity) override
    {
        if constexpr (std::is_arithmetic_v<T>) {
            const std::lock_guard<std::mutex> lock(mu_);
            trail_.assign(capacity, fl::panel::Sample{});
            first_ = 0;
            count_ = 0;
            total_ = 0;
        } else {
            (void)capacity;
        }
    }

    bool trail(std::uint64_t since, std::uint64_t upto, std::vector<fl::panel::Sample>& out, std::uint64_t& before) const override
    {
        if constexpr (std::is_arithmetic_v<T>) {
            const std::lock_guard<std::mutex> lock(mu_);
            // Les versions croissent d'une écriture à la suivante : on remonte depuis la plus récente.
            std::size_t from = count_;
            while (from > 0 && at(from - 1).version > since) --from;
            const std::size_t had = out.size();
            for (std::size_t k = from; k < count_ && at(k).version <= upto; ++k) out.push_back(at(k));
            before = total_ - count_ + from;
            return out.size() > had;
        } else {
            (void)since;
            (void)upto;
            (void)out;
            (void)before;
            return false;
        }
    }

    // L'événement de sa dernière écriture venue de la fenêtre est traité (après la 0.62) : comme une lecture, pour un
    // bouton armé.
    void taken() override
    {
        if constexpr (std::is_same_v<T, bool>) (void)static_cast<bool>(*this);
    }

    // Sa valeur initiale, celle de la fiche de sa variable : une écriture du diagramme (une méthode, format 52 des VI).
    void reset() override { *this = initial_; }

    std::uint64_t clearTrail() override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        first_ = 0;
        count_ = 0;
        return total_;
    }

    void release() override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        held_ = false;
        if constexpr (std::is_same_v<T, bool>) {
            if (latch_ && read_) {
                value_ = false;
                latch_ = false;
                changed_ = fl::panel::nextVersion();
            }
        }
        read_ = false;
    }

private:
    // La même valeur qu'avant ? Tout type de valeur se compare (comme par « Égal ? »).
    bool same(const T& v) const { return value_ == v; }
    // Sous le verrou, avant de prendre une valeur écrite : elle prend une version si elle change ; tracée, elle en prend
    // toujours une, et laisse son point (le plus ancien s'efface quand la trace est pleine).
    void stamp(const T& v)
    {
        if constexpr (std::is_arithmetic_v<T>) {
            if (!trail_.empty()) {
                changed_ = fl::panel::nextVersion();
                fl::panel::Sample& s = trail_[(first_ + count_) % trail_.size()];
                s.version = changed_;
                s.t = fl::panel::elapsed();
                s.v = static_cast<double>(v);
                if (count_ < trail_.size()) ++count_;
                else first_ = (first_ + 1) % trail_.size();
                ++total_;
                return;
            }
        }
        if (!same(v)) changed_ = fl::panel::nextVersion();
    }
    // Le k-ième point de la trace, du plus ancien au plus récent.
    const fl::panel::Sample& at(std::size_t k) const { return trail_[(first_ + k) % trail_.size()]; }
    // Une écriture du diagramme défait l'armement : la valeur est désormais la sienne.
    void settle()
    {
        latch_ = false;
        held_ = false;
        read_ = false;
    }

    const T initial_;
    mutable std::mutex mu_;
    mutable T value_;
    mutable std::uint64_t changed_ = 0;
    mutable bool latch_ = false;   // un bouton armé : la prochaine lecture le remet à faux
    mutable bool held_ = false;    // encore tenu : pas avant qu'il soit relâché
    mutable bool read_ = false;    // lu pendant qu'il était tenu
    std::vector<fl::panel::Sample> trail_;   // la trace (0.60) : un anneau, vide tant qu'on ne trace pas
    std::size_t first_ = 0;                  // son plus ancien point
    std::size_t count_ = 0;                  // ce qu'il contient
    std::uint64_t total_ = 0;                // les écritures tracées depuis le début, gardées ou non
};

// Une commande : la face-avant la règle, le diagramme la lit (et peut l'écrire).
template <typename T>
class Control : public PanelValue<T> {
public:
    Control(const char* id_, const char* name_, T initial = T{}, PanelScope scope = PanelScope::Vi) : PanelValue<T>(id_, name_, true, std::move(initial), scope) {}
    using PanelValue<T>::operator=;
};

// Un indicateur : le diagramme l'écrit (et peut le lire), la face-avant le montre.
template <typename T>
class Indicator : public PanelValue<T> {
public:
    Indicator(const char* id_, const char* name_, T initial = T{}, PanelScope scope = PanelScope::Vi) : PanelValue<T>(id_, name_, false, std::move(initial), scope) {}
    using PanelValue<T>::operator=;
};

// La valeur que porte un événement « valeur changée » (après la 0.62), ou celle d'avant : le JSON de la fenêtre, relu
// comme la commande l'a lu (flrt::EventTaken, fl_events.h). Ce qui ne se lit pas rend la valeur d'office du type.
template <typename T>
inline T event_value(const std::string& json)
{
    T v{};
    if (json.empty()) return v;
    try {
        std::string why;
        const JsonValue doc = JsonReader(json).document();
        if (!panel_get(doc, v, why)) return T{};
    } catch (const JsonFault&) {
        return T{};
    } catch (const std::exception&) {
        return T{};
    }
    return v;
}

// Une variable globale que l'IHM montre, et que des tâches se partagent : sous le verrou des variables partagées, comme
// toute variable partagée — une section exclusive, qui le tient, la protège de même —, puis sous le sien, que la fenêtre
// prend aussi. La valeur écrite est calculée avant, hors des deux.
template <typename T>
inline T shared_get(const Control<T>& x)
{
    const Guard guard(Lock::Shared);
    return x;
}
template <typename T>
inline T shared_get(const Indicator<T>& x)
{
    const Guard guard(Lock::Shared);
    return x;
}
template <typename T>
inline void shared_set(Control<T>& x, const typename same<T>::type& value)
{
    const Guard guard(Lock::Shared);
    x = value;
}
template <typename T>
inline void shared_set(Indicator<T>& x, const typename same<T>::type& value)
{
    const Guard guard(Lock::Shared);
    x = value;
}

// ----------------------------------------------------------------------------------------
// Les propriétés des éléments de l'IHM (format 47 des VI)
// ----------------------------------------------------------------------------------------
//
// Une propriété est un réglage de la fiche d'un élément — son libellé, ses bornes, sa couleur, sa place — que le
// diagramme lit et écrit pendant que le programme tourne (le nœud « Propriétés »). Elle voyage comme une variable : un
// emplacement de plus, sous l'identifiant « <cible>.<clé> » — « v2.max » pour tous les éléments qui montrent la variable
// v2, « #e3.text » pour l'élément nommé e3 —, que la page reçoit avec l'état et applique à ses éléments.
//
//     const double m = flrt::property<double>("v2.max", "Maximum de « consigne »", 10.0).get();
//     flrt::property<std::string>("v2.unit", "Unité de « consigne »", std::string("V")).set("mV");
//
// Tant que le diagramme ne l'a pas écrite, rien ne part : la page garde le réglage de la fiche, et une lecture rend
// celui que le programme a reçu à sa compilation (le troisième argument). Écrite, elle part avec le prochain état, et
// une page qui arrive plus tard la reçoit aussi. Écrire deux fois la même valeur ne renvoie rien.
//
// Un réglage peut être absent — la largeur d'office, l'échelle automatique, aucune unité. Dans le diagramme, un entier
// absent vaut −1, un nombre « pas un nombre », un texte le texte vide. Sur le fil, un entier ou un nombre absent part
// « null » : la page retire alors ce réglage de ses éléments, qui reprennent leur réglage d'office.

// Deux valeurs d'une propriété sont-elles la même ? Deux « pas un nombre » le sont : c'est ainsi qu'un nombre dit
// « réglage absent », et l'écrire à chaque tour d'une boucle ne doit pas réveiller la page à chaque tour.
template <typename T>
inline bool property_same(const T& a, const T& b)
{
    if constexpr (std::is_floating_point_v<T>) {
        if (std::isnan(a) && std::isnan(b)) return true;
    }
    return a == b;
}

// Ce qui part d'une propriété : sa valeur, ou « null » pour un réglage absent — un entier négatif, un nombre qui n'en est
// pas un. La page n'a pas à connaître le type du réglage pour le savoir.
template <typename T>
inline void property_put(std::string& json, const T& v)
{
    if constexpr (std::is_floating_point_v<T>) {
        if (!std::isfinite(v)) {
            json += "null";
            return;
        }
    } else if constexpr (std::is_integral_v<T> && !std::is_same_v<T, bool>) {
        if (v < 0) {
            json += "null";
            return;
        }
    }
    panel_put(json, v);
}

template <typename T>
class Property : public fl::panel::Slot {
public:
    // settable : la fenêtre la règle aussi (Popup, plus bas) ; d'ordinaire, elle ne fait que la recevoir.
    Property(const char* id_, const char* name_, T initial, bool settable = false) : value_(std::move(initial))
    {
        id = id_;
        name = name_;
        control = settable;
        fl::panel::add(*this);
    }
    Property(const Property&) = delete;
    Property& operator=(const Property&) = delete;

    // Ce que le diagramme a écrit en dernier ; avant toute écriture, le réglage de la fiche.
    T get() const
    {
        const std::lock_guard<std::mutex> lock(mu_);
        return value_;
    }
    // Une écriture : la page l'appliquera à ses éléments. La première part toujours, même égale au réglage de la fiche :
    // plusieurs éléments peuvent montrer la même variable sous des réglages différents, et tous prennent alors celui-ci.
    virtual void set(const T& v)
    {
        const std::lock_guard<std::mutex> lock(mu_);
        if (written_ && property_same(value_, v)) return;
        value_ = v;
        written_ = true;
        changed_ = fl::panel::nextVersion();
    }
    // Le diagramme l'a-t-il écrite ?
    bool written() const
    {
        const std::lock_guard<std::mutex> lock(mu_);
        return written_;
    }

    bool snapshot(std::uint64_t since, std::string& json, std::uint64_t& changed) const override
    {
        T copy{};
        {
            const std::lock_guard<std::mutex> lock(mu_);
            changed = changed_;
            if (!written_ || changed <= since) return false;
            copy = value_;
        }
        property_put(json, copy);
        return true;
    }
    bool assign(const std::string&, bool, bool, std::string& error) override
    {
        error = "une propriété ne se règle pas depuis la fenêtre : c'est le diagramme qui l'écrit";
        return false;
    }
    void release() override {}
    std::uint64_t changed() const override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        return changed_;
    }
    void trace(std::size_t) override {}
    bool trail(std::uint64_t, std::uint64_t, std::vector<fl::panel::Sample>&, std::uint64_t&) const override { return false; }

private:
    mutable std::mutex mu_;
    T value_;
    bool written_ = false;
    std::uint64_t changed_ = 0;
};

// Les propriétés du programme, d'un type : jamais détruites, comme le registre où elles s'inscrivent.
template <typename T>
struct Properties {
    std::mutex mu;
    std::map<std::string, Property<T>*> all;
    static Properties& get()
    {
        static Properties* const book = new Properties;
        return *book;
    }
};

// La propriété de cet identifiant : une seule pour tout le programme, que chaque nœud qui la nomme retrouve, dans quelque
// VI et dans quelque fil que ce soit. Créée par le premier qui s'en sert, avec le réglage de la fiche ; jamais détruite :
// la page la lit jusqu'à la fin du programme. name : son nom, pour les messages.
template <typename T>
inline Property<T>& property(const char* id, const char* name, const T& initial)
{
    Properties<T>& book = Properties<T>::get();
    const std::lock_guard<std::mutex> lock(book.mu);
    auto found = book.all.find(id);
    if (found == book.all.end()) found = book.all.emplace(id, new Property<T>(id, name, initial)).first;
    return *found->second;
}

// Ce que vaut un entier écrit dans une propriété : négatif, il dit « réglage absent » (la largeur d'office, la place
// d'office…) et devient −1 ; sinon il est ramené dans les bornes que la table des éléments donne à ce réglage.
inline int32_t property_int(int32_t v, int32_t lowest, int32_t highest)
{
    if (v < 0) return -1;
    return v < lowest ? lowest : v > highest ? highest : v;
}
// Un nombre écrit dans une propriété : l'infini n'est le réglage de rien, et dit « réglage absent » comme « pas un
// nombre ».
inline double property_number(double v)
{
    return std::isfinite(v) ? v : std::numeric_limits<double>::quiet_NaN();
}
// Un nombre qui doit dépasser « floor » (un pas, strictement positif) : sinon « réglage absent », pas un nombre.
inline double property_above(double v, double floor)
{
    return std::isfinite(v) && v > floor ? v : std::numeric_limits<double>::quiet_NaN();
}
// Un choix écrit dans une propriété : l'une des valeurs que la table des éléments donne à ce réglage ; toute autre devient
// le texte vide — le réglage absent —, et l'élément prend son choix d'office. Ce que le diagramme relit est ainsi ce que
// la fenêtre montre.
inline std::string property_choice(const std::string& v, std::initializer_list<const char*> allowed)
{
    for (const char* a : allowed)
        if (v == a) return v;
    return std::string();
}
// Une couleur : l'un des noms de la table (« green », « red »…), ou « #c00 », « #c00000 » ; toute autre devient le texte
// vide, et l'élément prend sa couleur d'office.
inline std::string property_color(const std::string& v, std::initializer_list<const char*> names)
{
    for (const char* a : names)
        if (v == a) return v;
    if ((v.size() != 4 && v.size() != 7) || v[0] != '#') return std::string();
    for (std::size_t k = 1; k < v.size(); ++k) {
        const char c = v[k];
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'))) return std::string();
    }
    return v;
}

// ----------------------------------------------------------------------------------------
// Les fenêtres de l'IHM, en plus de celle du programme (format 56 des VI, format 12 des vues)
// ----------------------------------------------------------------------------------------
//
// Comme un panel de LabWindows/CVI, une telle fenêtre s'ouvre et se ferme pendant que le programme tourne. Ouverte ou
// fermée, c'est une propriété, « #Reglages.shown », que le diagramme lit et écrit comme une autre, à deux différences
// près : la fenêtre du programme la règle aussi — la croix, un bouton qui l'ouvre — ; et refermer une fenêtre referme
// celles qui en dépendent. On ne voit une fenêtre que si celle dont elle dépend est ouverte.
//
//     flrt::panel_popups({{"#Reglages", "Ouverte de la fenêtre « Reglages »", "", false},
//                         {"#Avance", "Ouverte de la fenêtre « Avance »", "#Reglages", false}});
//     flrt::method_show("#Reglages");
//
// Le programme les inscrit avant d'ouvrir la sienne.
struct PopupWindow {
    const char* id;                  // « #Reglages »
    const char* name;                // le nom de sa propriété, pour les messages
    const char* parent;              // celle dont elle dépend, « #… » ; vide : la fenêtre du programme, ou aucune
    bool shown;                      // ouverte au départ
};

class Popup : public Property<bool> {
public:
    Popup(const PopupWindow& w) : Property<bool>((std::string(w.id) + ".shown").c_str(), w.name, w.shown, true) {}
    void set(const bool& v) override
    {
        Property<bool>::set(v);
        if (!v)
            for (Popup* p : with) p->set(false);
    }
    // La fenêtre du programme l'ouvre ou la ferme.
    bool assign(const std::string& json, bool, bool, std::string& error) override
    {
        if (json != "true" && json != "false") {
            error = "un booléen est attendu";
            return false;
        }
        set(json == "true");
        return true;
    }

    std::vector<Popup*> with;        // celles qui dépendent d'elle ; fixées avant l'ouverture de la fenêtre du programme
};

inline void panel_popups(const PopupWindow* windows, std::size_t count)
{
    Properties<bool>& book = Properties<bool>::get();
    const std::lock_guard<std::mutex> lock(book.mu);
    std::map<std::string, Popup*> made;
    for (std::size_t k = 0; k < count; ++k) {
        Popup* const popup = new Popup(windows[k]);
        book.all[popup->id] = popup;
        made[windows[k].id] = popup;
    }
    for (std::size_t k = 0; k < count; ++k) {
        const PopupWindow& w = windows[k];
        if (const auto parent = made.find(w.parent); parent != made.end()) parent->second->with.push_back(made[w.id]);
        if (w.shown) made[w.id]->set(true);   // une propriété ne se dit à la page qu'une fois écrite
    }
}
inline void panel_popups(std::initializer_list<PopupWindow> windows) { panel_popups(windows.begin(), windows.size()); }

// ----------------------------------------------------------------------------------------
// Les méthodes de l'IHM (format 52 des VI)
// ----------------------------------------------------------------------------------------
//
// Ce que le nœud « Méthode » fait faire à un élément, ou à la fenêtre (panel_transport.h, « Les méthodes de l'IHM ») :
//
//     flrt::method_focus("v2");              // donner le clavier à l'élément qui montre la variable v2
//     flrt::method_scroll("#Journal", -1);   // montrer la dernière ligne de l'élément « Journal »
//     flrt::method_clear("v5", {"v5", "v6"});   // effacer le graphe de v5, où v6 se trace aussi
//     flrt::method_reset({"v1", "g2"});      // rendre à ces variables leur valeur initiale
//     flrt::method_show("#Reglages");        // ouvrir une fenêtre de l'IHM, devant les autres ; method_close la referme
//
// Rien n'attend que ce soit fait : un ordre part avec le prochain état de la fenêtre.

inline void method_focus(const char* id) { fl::panel::order(id, "focus", std::string()); }
// Un rang négatif montre la dernière ligne.
inline void method_scroll(const char* id, int32_t line)
{
    fl::panel::order(id, "scroll", "\"line\":" + std::to_string(line < 0 ? -1 : line));
}
inline void method_clear(const char* id, const std::vector<std::string>& traced) { fl::panel::clearTrails(id, traced); }
inline void method_reset(const std::vector<std::string>& ids) { fl::panel::resetValues(ids); }
// La fenêtre du programme.
inline void method_front() { fl::panel::raiseWindow(); }
inline void method_close() { fl::panel::closeWindow(); }
// Une autre fenêtre de l'IHM (format 56) : l'ouvrir, la mettre au premier plan, la fermer. Celle qui s'ouvre passe devant ;
// l'ordre part après son état, que la page applique d'abord.
inline Property<bool>& popup_state(const char* id) { return property<bool>((std::string(id) + ".shown").c_str(), "Ouverte", false); }
inline void method_front(const char* id) { fl::panel::order(id, "front", std::string()); }
inline void method_show(const char* id)
{
    popup_state(id).set(true);
    method_front(id);
}
inline void method_close(const char* id) { popup_state(id).set(false); }

// Le point d'entrée d'un VI exécuté depuis sa face-avant : avant de créer ses commandes ; avant de l'appeler ; après lui.
inline bool panel_open(int& argc, char** argv)
{
    // L'option est retirée d'argv ; flrt::Args, qui sous Windows relit la ligne de commande entière, doit l'écarter aussi.
    taken_options().push_back("--filaire-face=");
    return fl::panel::open(argc, argv);
}
inline void panel_start() { fl::panel::start(); }
inline void panel_finish(int code) { fl::panel::finish(code); }

// --- L'IHM d'un programme (0.61) ---

// Une demande de saisie de la console (« Demander un texte », « Demander un nombre », « Demander oui ou non », « Attendre la
// touche Entrée ») posée dans la fenêtre du programme, qui n'a pas de console. Faux si la fenêtre est fermée.
inline bool panel_prompt(const char* kind, const std::string& prompt, std::string& answer)
{
    const std::string k = kind;
    fl::panel::Dialog d;
    d.text = prompt;
    if (k == "bool") {
        d.kind = "question";
        d.buttons = {"Oui", "Non"};
    } else if (k == "enter") {
        d.kind = "message";
        d.buttons = {"Continuer"};
    } else {
        d.kind = "input";
        d.buttons = {"Valider"};
        if (k != "text") d.check = k;   // la page n'accepte qu'un nombre de cette sorte
    }
    fl::panel::Answer a;
    if (!fl::panel::ask(d, a) || a.button < 0) return false;
    answer = k == "bool" ? std::string(a.button == 0 ? "1" : "0") : a.text;
    return true;
}

// Le point d'entrée d'un programme à IHM. Avant d'exécuter le diagramme : ouvre la fenêtre, et attend que sa page s'y
// présente ; faux si elle ne s'ouvre pas (l'erreur est dite : le programme n'a plus qu'à finir). Après lui : la page
// montre qu'il a fini, ou l'erreur qui l'a arrêté, et l'appel rend la main quand la fenêtre est fermée.
inline bool panel_window(const fl::panel::Ihm& ihm)
{
    if (!fl::panel::openIhm(ihm)) return false;
    prompt_hook() = &panel_prompt;
    return true;
}
inline int panel_close(int code, const std::string& error = std::string()) { return fl::panel::closeIhm(code, error); }

}  // namespace flrt
