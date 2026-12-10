// fl_text.h — fonctions de chaînes des programmes générés par Filaire (blocs de la famille Chaîne).
// En-tête seul, C++17, sans dépendance externe. Copié tel quel dans build/gen, inclus par les VI qui
// s'en servent.
//
// Une chaîne est du texte UTF-8. Positions et longueurs s'y comptent en caractères, et non en
// octets : « é » est un caractère, codé sur deux octets. Un octet qui n'appartient à aucun caractère
// UTF-8 valide compte pour un caractère (voir next_char dans fl_runtime.h). La première position
// est 0.
#pragma once

#include "fl_runtime.h"

namespace flrt {

// Octet où commence le caractère numéro « index » ; la taille de la chaîne s'il n'y en a pas tant.
inline std::size_t byte_offset(const std::string& s, int32_t index)
{
    std::size_t i = 0;
    for (int32_t k = 0; k < index && i < s.size(); ++k) next_char(s, i);
    return i;
}

// Nombre de caractères avant l'octet « end ».
inline int32_t char_index(const std::string& s, std::size_t end)
{
    int32_t n = 0;
    for (std::size_t i = 0; i < end && i < s.size(); ++n) next_char(s, i);
    return n;
}

// « Sous-chaîne » : « count » caractères à partir du caractère « start » ; jusqu'au bout si count
// est négatif. Un début négatif vaut 0 ; au-delà de la fin, la sous-chaîne est vide.
inline std::string substring(const std::string& s, int32_t start, int32_t count)
{
    const std::size_t from = byte_offset(s, start < 0 ? 0 : start);
    if (count < 0) return s.substr(from);
    std::size_t to = from;
    for (int32_t k = 0; k < count && to < s.size(); ++k) next_char(s, to);
    return s.substr(from, to - from);
}

// « Rechercher » : position de la première occurrence de « what » à partir du caractère « from »,
// -1 s'il n'y en a pas. Un motif vide se trouve à la position de départ.
inline int32_t find_text(const std::string& s, const std::string& what, int32_t from)
{
    if (from < 0) from = 0;
    if (from > 0 && char_count(s) < from) return -1;
    const std::size_t at = s.find(what, byte_offset(s, from));
    return at == std::string::npos ? -1 : char_index(s, at);
}

inline bool starts_with(const std::string& s, const std::string& what)
{
    return s.size() >= what.size() && s.compare(0, what.size(), what) == 0;
}

inline bool ends_with(const std::string& s, const std::string& what)
{
    return s.size() >= what.size() && s.compare(s.size() - what.size(), what.size(), what) == 0;
}

inline bool contains(const std::string& s, const std::string& what) { return s.find(what) != std::string::npos; }

// « Remplacer » : chaque occurrence de « what », de gauche à droite et sans chevauchement, par « by » ;
// « count » reçoit leur nombre. Un motif vide ne remplace rien.
inline std::string replaced(const std::string& s, const std::string& what, const std::string& by, int32_t& count)
{
    count = 0;
    if (what.empty()) return s;
    std::string out;
    std::size_t i = 0;
    for (std::size_t at; (at = s.find(what, i)) != std::string::npos; i = at + what.size()) {
        out.append(s, i, at - i);
        out += by;
        if (count < (std::numeric_limits<int32_t>::max)()) ++count;
    }
    out.append(s, i, std::string::npos);
    return out;
}

// Espace, tabulation, fin de ligne, saut de page.
inline bool is_blank(char c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

// « Découper » : les morceaux de la chaîne entre les séparateurs. Deux séparateurs de suite
// encadrent un morceau vide, et une chaîne vide donne un morceau vide. Avec un séparateur vide, la
// chaîne se coupe aux blancs (espaces, tabulations, fins de ligne), sans morceau vide : « un  deux »
// donne « un » et « deux ».
inline std::vector<std::string> split_text(const std::string& s, const std::string& sep)
{
    std::vector<std::string> parts;
    if (sep.empty()) {
        for (std::size_t i = 0; i < s.size();) {
            while (i < s.size() && is_blank(s[i])) ++i;
            const std::size_t begin = i;
            while (i < s.size() && !is_blank(s[i])) ++i;
            if (i > begin) parts.push_back(s.substr(begin, i - begin));
        }
        return parts;
    }
    std::size_t i = 0;
    for (std::size_t at; (at = s.find(sep, i)) != std::string::npos; i = at + sep.size()) parts.push_back(s.substr(i, at - i));
    parts.push_back(s.substr(i));
    return parts;
}

// « Joindre » : les éléments du tableau, écrits comme par « Afficher », séparés par « sep ».
template <typename T>
inline std::string joined(const std::vector<T>& a, const std::string& sep)
{
    std::string out;
    for (std::size_t k = 0; k < a.size(); ++k) {
        if (k) out += sep;
        const T x = a[k];   // copie : un tableau de booléens ne donne pas de vraie référence
        out += to_string(x);
    }
    return out;
}

// « Supprimer les espaces » : sans les blancs du début et de la fin.
inline std::string trimmed(const std::string& s)
{
    std::size_t begin = 0;
    std::size_t end = s.size();
    while (begin < end && is_blank(s[begin])) ++begin;
    while (end > begin && is_blank(s[end - 1])) --end;
    return s.substr(begin, end - begin);
}

// --- Majuscules et minuscules ---
// Correspondance simple, caractère pour caractère, des alphabets latin (ASCII, Latin-1, Latin
// étendu A : œ, ÿ, ł, ž…), grec et cyrillique. Ce qui n'a pas de correspondant d'un seul caractère
// ne change pas : ß, ŉ ; le sigma final ς devient Σ, mais Σ devient toujours σ.

inline uint32_t upper_char(uint32_t c)
{
    if (c >= 'a' && c <= 'z') return c - 32u;
    if (c < 0xE0u) return c;
    if (c <= 0xFEu) return c == 0xF7u ? c : c - 32u;           // à … þ, sauf ÷
    if (c == 0xFFu) return 0x178u;                              // ÿ -> Ÿ
    if (c >= 0x100u && c <= 0x17Fu) {
        if (c == 0x131u) return 'I';                            // ı (i sans point)
        if (c == 0x17Fu) return 'S';                            // ſ (s long)
        if (c == 0x138u || c == 0x149u || c == 0x130u || c == 0x178u) return c;
        const bool odd = (c & 1u) != 0u;
        if ((c >= 0x139u && c <= 0x148u) || (c >= 0x179u && c <= 0x17Eu)) return odd ? c : c - 1u;   // paires impaire / paire
        return odd ? c - 1u : c;                                // paires paire / impaire
    }
    if (c >= 0x3B1u && c <= 0x3CBu) return c == 0x3C2u ? 0x3A3u : c - 32u;   // α … ϋ, et ς -> Σ
    if (c == 0x3ACu) return 0x386u;
    if (c >= 0x3ADu && c <= 0x3AFu) return c - 37u;             // έ ή ί
    if (c == 0x3CCu) return 0x38Cu;
    if (c == 0x3CDu || c == 0x3CEu) return c - 63u;             // ύ ώ
    if (c >= 0x430u && c <= 0x44Fu) return c - 32u;             // а … я
    if (c >= 0x450u && c <= 0x45Fu) return c - 80u;             // ѐ … џ
    return c;
}

inline uint32_t lower_char(uint32_t c)
{
    if (c >= 'A' && c <= 'Z') return c + 32u;
    if (c < 0xC0u) return c;
    if (c <= 0xDEu) return c == 0xD7u ? c : c + 32u;           // À … Þ, sauf ×
    if (c >= 0x100u && c <= 0x17Fu) {
        if (c == 0x130u) return 'i';                            // İ (I pointé)
        if (c == 0x178u) return 0xFFu;                          // Ÿ -> ÿ
        if (c == 0x138u || c == 0x149u || c == 0x131u || c == 0x17Fu) return c;
        const bool odd = (c & 1u) != 0u;
        if ((c >= 0x139u && c <= 0x148u) || (c >= 0x179u && c <= 0x17Eu)) return odd ? c + 1u : c;
        return odd ? c : c + 1u;
    }
    if (c >= 0x391u && c <= 0x3ABu) return c == 0x3A2u ? c : c + 32u;   // Α … Ϋ
    if (c == 0x386u) return 0x3ACu;
    if (c >= 0x388u && c <= 0x38Au) return c + 37u;
    if (c == 0x38Cu) return 0x3CCu;
    if (c == 0x38Eu || c == 0x38Fu) return c + 63u;
    if (c >= 0x410u && c <= 0x42Fu) return c + 32u;
    if (c >= 0x400u && c <= 0x40Fu) return c + 80u;
    return c;
}

// Chaque caractère passé par « change » ; les autres octets, y compris ceux d'un UTF-8 invalide,
// restent tels quels.
template <typename Change>
inline std::string mapped_chars(const std::string& s, Change change)
{
    std::string out;
    out.reserve(s.size());
    for (std::size_t i = 0; i < s.size();) {
        const std::size_t begin = i;
        const uint32_t c = next_char(s, i);
        const uint32_t d = change(c);
        if (d == c) out.append(s, begin, i - begin);
        else append_utf8(out, d);
    }
    return out;
}

inline std::string to_upper(const std::string& s) { return mapped_chars(s, upper_char); }
inline std::string to_lower(const std::string& s) { return mapped_chars(s, lower_char); }

// --- Conversions ---

// « Formater un nombre » : x avec « decimals » chiffres après la virgule (0 à 17), arrondi au plus
// proche ; séparateur décimal : la virgule si « comma », le point sinon.
inline std::string fixed_text(double x, int32_t decimals, bool comma)
{
    if (std::isnan(x)) return "nan";
    if (std::isinf(x)) return x > 0 ? "inf" : "-inf";
    const int places = decimals < 0 ? 0 : (decimals > 17 ? 17 : decimals);
    char buffer[400];   // assez pour 1e308 et ses décimales
    std::snprintf(buffer, sizeof buffer, "%.*f", places, x);
    std::string out = buffer;
    if (comma) {
        const std::size_t dot = out.find('.');
        if (dot != std::string::npos) out[dot] = ',';
    }
    return out;
}

// « Entier en chaîne » : x dans la base « base » (voir in_base), précédé de 0x en base 16, 0b en base
// 2 et 0o en base 8 si « prefix ».
inline std::string int_text(int32_t x, int32_t base, int32_t digits, bool prefix)
{
    if (base < 2 || base > 36) base = 10;
    const std::string text = in_base(x, base, digits);
    if (!prefix) return text;
    return (base == 16 ? "0x" : base == 2 ? "0b" : base == 8 ? "0o" : "") + text;
}

// « Chaîne en entier » : vrai si le texte est un entier (voir parse_i32), écrit dans « x » ; faux
// sinon, et x vaut 0.
inline bool text_int(const std::string& text, int32_t base, int32_t& x)
{
    x = 0;
    if (parse_i32(text, x, base)) return true;
    x = 0;
    return false;
}

// « Code d'un caractère » : le code Unicode du caractère à la position donnée, -1 s'il n'y en a pas.
inline int32_t char_code(const std::string& s, int32_t index)
{
    if (index < 0) return -1;
    std::size_t i = byte_offset(s, index);
    if (i >= s.size()) return -1;
    return static_cast<int32_t>(next_char(s, i));
}

// « Caractère d'un code » : le caractère de code Unicode « code » ; U+FFFD pour un code qui n'en est
// pas un.
inline std::string char_of(int32_t code)
{
    std::string out;
    append_utf8(out, code < 0 ? 0xFFFDu : static_cast<uint32_t>(code));
    return out;
}

}  // namespace flrt
