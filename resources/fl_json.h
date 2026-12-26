// fl_json.h — JSON des programmes générés par Filaire (famille Fichiers, groupes « Fichiers JSON » et
// « Texte JSON », 0.32). En-tête seul, C++17, sur fl_files.h. Copié tel quel dans build/gen.
//
// Un emplacement désigne une valeur du document : « banc.voies[2].gain », des noms séparés par des
// points et des indices entre crochets, comptés depuis 0 (un nom qui contient un point ou un crochet
// s'écrit entre crochets et guillemets : ["v.1"]), ou la forme normalisée JSON Pointer (RFC 6901),
// « /banc/voies/2/gain », où ~1 vaut « / » et ~0 vaut « ~ ». L'emplacement vide désigne le document.
//
// La lecture rend la valeur du type demandé, ou la valeur par défaut si l'emplacement n'existe pas ou
// vaut null. Un objet qui nomme deux fois un membre garde le dernier, comme JavaScript et Python.
//
// L'écriture change le seul texte de la valeur, ou insère ce qui manque, et garde le reste du document
// tel qu'il est écrit : indentation, ordre des membres, écriture des nombres, fins de ligne, encodage du
// fichier. Ce qui manque sur le chemin est créé : un objet par nom, un tableau par [0].
//
// Le JSON est celui de la norme (RFC 8259) : ni commentaire, ni virgule finale. Un texte qui n'en est
// pas lève −4 (kBadValue), avec sa ligne et sa colonne ; un fichier qu'on ne peut lire ou écrire, −3.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>

#include "fl_files.h"

namespace flrt {

enum class JsonKind { Null, Bool, Number, String, Array, Object };

struct JsonMember;

// Une valeur du document, et la place de son texte.
struct JsonValue {
    JsonKind kind = JsonKind::Null;
    std::size_t begin = 0;              // son texte : [begin, end)
    std::size_t end = 0;
    bool boolean = false;
    double number = 0;
    std::string text;                   // une chaîne, décodée
    std::vector<JsonValue> items;       // un tableau
    std::vector<JsonMember> members;    // un objet, dans l'ordre du texte
};

struct JsonMember {
    std::string name;
    std::size_t start = 0;      // le guillemet ouvrant du nom
    std::size_t name_end = 0;   // juste après son guillemet fermant
    JsonValue value;
};

// Une faute de syntaxe : où le texte cesse d'être du JSON, et pourquoi.
struct JsonFault {
    std::size_t at;
    std::string what;
};

// Une chaîne JSON qui commence en s[i] (le guillemet) : sa valeur, i passé le guillemet fermant.
inline void json_read_string(const std::string& s, std::size_t& i, std::string& out)
{
    const auto hex4 = [&]() {
        uint32_t u = 0;
        for (int k = 0; k < 4; ++k, ++i) {
            const char c = i < s.size() ? s[i] : '\0';
            const int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
            if (d < 0) throw JsonFault{i, "quatre chiffres hexadécimaux sont attendus après \\u"};
            u = u * 16u + static_cast<uint32_t>(d);
        }
        return u;
    };
    ++i;
    for (;;) {
        if (i >= s.size()) throw JsonFault{i, "la chaîne n'a pas son guillemet fermant"};
        const unsigned char c = static_cast<unsigned char>(s[i]);
        if (c == '"') {
            ++i;
            return;
        }
        if (c < 0x20u) throw JsonFault{i, "un caractère de contrôle s'écrit échappé dans une chaîne (\\n, \\t, \\u0001…)"};
        if (c != '\\') {
            out += s[i++];
            continue;
        }
        if (++i >= s.size()) throw JsonFault{i, "la chaîne n'a pas son guillemet fermant"};
        const char e = s[i++];
        switch (e) {
            case '"': out += '"'; break;
            case '\\': out += '\\'; break;
            case '/': out += '/'; break;
            case 'b': out += '\b'; break;
            case 'f': out += '\f'; break;
            case 'n': out += '\n'; break;
            case 'r': out += '\r'; break;
            case 't': out += '\t'; break;
            case 'u': {
                uint32_t cp = hex4();
                // Une paire d'échappements UTF-16 fait un caractère ; une moitié seule donne U+FFFD.
                if (cp >= 0xD800u && cp <= 0xDBFFu && s.compare(i, 2, "\\u") == 0) {
                    const std::size_t keep = i;
                    i += 2;
                    const uint32_t low = hex4();
                    if (low >= 0xDC00u && low <= 0xDFFFu) cp = 0x10000u + ((cp - 0xD800u) << 10) + (low - 0xDC00u);
                    else i = keep;
                }
                append_utf8(out, cp);
                break;
            }
            default:
                throw JsonFault{i - 1, "échappement inconnu dans une chaîne : \\\", \\\\, \\/, \\b, \\f, \\n, \\r, \\t ou \\uXXXX"};
        }
    }
}

class JsonReader {
public:
    explicit JsonReader(const std::string& s) : s_(s) {}

    JsonValue document()
    {
        JsonValue v;
        skip();
        if (i_ >= s_.size()) throw JsonFault{i_, "le texte est vide"};
        value(v, 0);
        skip();
        if (i_ < s_.size()) throw JsonFault{i_, "du texte suit la valeur"};
        return v;
    }

private:
    const std::string& s_;
    std::size_t i_ = 0;

    void skip()
    {
        while (i_ < s_.size() && (s_[i_] == ' ' || s_[i_] == '\t' || s_[i_] == '\n' || s_[i_] == '\r')) ++i_;
    }
    bool at(char c) const { return i_ < s_.size() && s_[i_] == c; }
    bool digit() const { return i_ < s_.size() && s_[i_] >= '0' && s_[i_] <= '9'; }
    bool word(const char* w)
    {
        const std::size_t n = std::strlen(w);
        if (s_.compare(i_, n, w) != 0) return false;
        i_ += n;
        return true;
    }

    void value(JsonValue& v, int depth)
    {
        if (depth > 512) throw JsonFault{i_, "plus de 512 niveaux imbriqués"};
        v.begin = i_;
        const char c = i_ < s_.size() ? s_[i_] : '\0';
        if (c == '{') {
            object(v, depth);
        } else if (c == '[') {
            array(v, depth);
        } else if (c == '"') {
            v.kind = JsonKind::String;
            json_read_string(s_, i_, v.text);
        } else if (c == '-' || (c >= '0' && c <= '9')) {
            number(v);
        } else if (word("true")) {
            v.kind = JsonKind::Bool;
            v.boolean = true;
        } else if (word("false")) {
            v.kind = JsonKind::Bool;
        } else if (!word("null")) {
            throw JsonFault{i_, "une valeur est attendue : un objet, un tableau, une chaîne, un nombre, true, false ou null"};
        }
        v.end = i_;
    }

    void number(JsonValue& v)
    {
        const std::size_t start = i_;
        if (at('-')) ++i_;
        if (at('0')) {
            ++i_;
        } else if (digit()) {
            while (digit()) ++i_;
        } else {
            throw JsonFault{i_, "un chiffre est attendu"};
        }
        if (at('.')) {
            ++i_;
            if (!digit()) throw JsonFault{i_, "un chiffre est attendu après le point"};
            while (digit()) ++i_;
        }
        if (at('e') || at('E')) {
            ++i_;
            if (at('+') || at('-')) ++i_;
            if (!digit()) throw JsonFault{i_, "un chiffre est attendu dans l'exposant"};
            while (digit()) ++i_;
        }
        v.kind = JsonKind::Number;
        v.number = std::strtod(s_.substr(start, i_ - start).c_str(), nullptr);
    }

    void object(JsonValue& v, int depth)
    {
        v.kind = JsonKind::Object;
        ++i_;
        skip();
        if (at('}')) {
            ++i_;
            return;
        }
        for (;;) {
            if (!at('"')) throw JsonFault{i_, "le nom d'un membre est attendu, entre guillemets"};
            JsonMember m;
            m.start = i_;
            json_read_string(s_, i_, m.name);
            m.name_end = i_;
            skip();
            if (!at(':')) throw JsonFault{i_, "« : » est attendu après le nom d'un membre"};
            ++i_;
            skip();
            value(m.value, depth + 1);
            v.members.push_back(std::move(m));
            skip();
            if (at(',')) {
                ++i_;
                skip();
                continue;
            }
            if (at('}')) {
                ++i_;
                return;
            }
            throw JsonFault{i_, "« , » ou « } » est attendu après un membre"};
        }
    }

    void array(JsonValue& v, int depth)
    {
        v.kind = JsonKind::Array;
        ++i_;
        skip();
        if (at(']')) {
            ++i_;
            return;
        }
        for (;;) {
            v.items.emplace_back();
            value(v.items.back(), depth + 1);
            skip();
            if (at(',')) {
                ++i_;
                skip();
                continue;
            }
            if (at(']')) {
                ++i_;
                return;
            }
            throw JsonFault{i_, "« , » ou « ] » est attendu après un élément"};
        }
    }
};

// « ligne 3, colonne 7 » : la place d'un octet du texte, les colonnes comptées en caractères.
inline std::string json_place(const std::string& s, std::size_t at)
{
    std::size_t line = 1;
    std::size_t column = 1;
    for (std::size_t i = 0; i < at && i < s.size();) {
        if (s[i] == '\n') {
            ++line;
            column = 1;
            ++i;
            continue;
        }
        next_char(s, i);
        ++column;
    }
    return "ligne " + std::to_string(line) + ", colonne " + std::to_string(column);
}

// Ce dont on parle dans un message : « le fichier « x.json » », ou « le texte JSON » (file vide).
inline std::string json_subject(const std::string& file) { return file.empty() ? std::string("le texte JSON") : "le fichier « " + file + " »"; }
inline std::string json_of(const std::string& file) { return file.empty() ? std::string("du texte JSON") : "du fichier « " + file + " »"; }

inline bool json_blank(const std::string& text)
{
    for (const char c : text)
        if (c != ' ' && c != '\t' && c != '\n' && c != '\r') return false;
    return true;
}

// Le document, ou −4 qui dit où il cesse d'être du JSON.
inline JsonValue json_parse(const std::string& text, const std::string& file, const char* where)
{
    try {
        return JsonReader(text).document();
    } catch (const JsonFault& f) {
        throw Error(kBadValue, json_subject(file) + " n'est pas du JSON valide (" + json_place(text, f.at) + ") : " + f.what, where);
    }
}

// ----------------------------------------------------------------------------------------
// Emplacements
// ----------------------------------------------------------------------------------------

struct JsonStep {
    std::string name;       // un nom, ou les chiffres d'un indice
    bool bracket = false;   // écrit [n] : un indice, qui crée un tableau
};

// Un indice : « 0 », ou des chiffres sans zéro en tête (neuf au plus).
inline bool json_index(const std::string& s, std::size_t& n)
{
    if (s.empty() || s.size() > 9 || (s.size() > 1 && s[0] == '0')) return false;
    n = 0;
    for (const char c : s) {
        if (c < '0' || c > '9') return false;
        n = n * 10u + static_cast<std::size_t>(c - '0');
    }
    return true;
}

inline std::vector<JsonStep> json_steps(const std::string& at, const char* where)
{
    std::vector<JsonStep> steps;
    const auto bad = [&](const std::string& why) {
        return Error(kBadValue, "emplacement JSON incorrect : « " + at + " » (" + why + ")", where);
    };
    if (at.empty()) return steps;
    if (at[0] == '/') {
        std::size_t i = 1;
        for (;;) {
            JsonStep step;
            while (i < at.size() && at[i] != '/') {
                if (at[i] != '~') {
                    step.name += at[i++];
                    continue;
                }
                const char e = i + 1 < at.size() ? at[i + 1] : '\0';
                if (e != '0' && e != '1') throw bad("dans la forme /a/b, « ~ » s'écrit ~0, et « / » ~1");
                step.name += e == '0' ? '~' : '/';
                i += 2;
            }
            steps.push_back(step);
            if (steps.size() > 512) throw bad("plus de 512 niveaux");
            if (i >= at.size()) return steps;
            ++i;
        }
    }
    std::size_t i = 0;
    while (i < at.size()) {
        JsonStep step;
        if (at[i] == '[') {
            ++i;
            if (i < at.size() && at[i] == '"') {
                try {
                    json_read_string(at, i, step.name);
                } catch (const JsonFault&) {
                    throw bad("le nom entre crochets doit être une chaîne JSON, entre guillemets");
                }
            } else {
                const std::size_t start = i;
                while (i < at.size() && at[i] >= '0' && at[i] <= '9') ++i;
                step.name = at.substr(start, i - start);
                std::size_t n = 0;
                if (!json_index(step.name, n)) throw bad("entre crochets, un indice (0, 1, 2…) ou un nom entre guillemets");
                step.bracket = true;
            }
            if (i >= at.size() || at[i] != ']') throw bad("un crochet n'est pas fermé");
            ++i;
        } else {
            if (!steps.empty()) {
                if (at[i] != '.') throw bad("un point ou un crochet est attendu après « " + at.substr(0, i) + " »");
                ++i;
            }
            const std::size_t start = i;
            while (i < at.size() && at[i] != '.' && at[i] != '[' && at[i] != ']') ++i;
            step.name = at.substr(start, i - start);
            if (step.name.empty()) throw bad("un nom manque");
            if (i < at.size() && at[i] == ']') throw bad("un crochet fermant sans crochet ouvrant");
        }
        steps.push_back(step);
        // Autant que le lecteur en admet : ce qu'on écrit à cet emplacement doit pouvoir se relire.
        if (steps.size() > 512) throw bad("plus de 512 niveaux");
    }
    return steps;
}

// Le membre d'un objet qui porte ce nom : le dernier, comme JSON.parse ; -1 s'il n'y en a pas.
inline long json_member_index(const JsonValue& v, const std::string& name)
{
    long found = -1;
    for (std::size_t k = 0; k < v.members.size(); ++k)
        if (v.members[k].name == name) found = static_cast<long>(k);
    return found;
}

inline const JsonValue* json_child(const JsonValue& v, const JsonStep& step)
{
    if (v.kind == JsonKind::Object) {
        const long k = json_member_index(v, step.name);
        return k < 0 ? nullptr : &v.members[static_cast<std::size_t>(k)].value;
    }
    std::size_t n = 0;
    if (v.kind == JsonKind::Array && json_index(step.name, n) && n < v.items.size()) return &v.items[n];
    return nullptr;
}

inline const JsonValue* json_find(const JsonValue& root, const std::vector<JsonStep>& steps, std::size_t count)
{
    const JsonValue* v = &root;
    for (std::size_t k = 0; k < count && v; ++k) v = json_child(*v, steps[k]);
    return v;
}

// « l'emplacement « banc.gain » », ou « le document » pour l'emplacement vide.
inline std::string json_where(const std::string& at) { return at.empty() ? std::string("le document") : "l'emplacement « " + at + " »"; }

// Le début du texte d'une valeur, pour un message : sur une ligne, 40 caractères au plus.
inline std::string json_excerpt(const std::string& text, const JsonValue& v)
{
    std::string out;
    std::size_t count = 0;
    for (std::size_t i = v.begin; i < v.end;) {
        const std::size_t from = i;
        const uint32_t c = next_char(text, i);
        if (++count > 40) return "« " + out + "… »";
        if (c == '\n' || c == '\r' || c == '\t') {
            if (out.empty() || out.back() != ' ') out += ' ';
        } else {
            out += text.substr(from, i - from);
        }
    }
    return "« " + out + " »";
}

// ----------------------------------------------------------------------------------------
// Valeurs lues et écrites
// ----------------------------------------------------------------------------------------

// « de nombres », « d'entiers », « de tableaux d'entiers » : ce que contient un tableau.
inline std::string json_noun(const double*) { return "de nombres"; }
inline std::string json_noun(const int32_t*) { return "d'entiers"; }
inline std::string json_noun(const bool*) { return "de booléens"; }
inline std::string json_noun(const std::string*) { return "de textes"; }
template <typename T>
inline std::string json_noun(const std::vector<T>*)
{
    return "de tableaux " + json_noun(static_cast<const T*>(nullptr));
}

inline std::string json_expected(const double&) { return "un nombre"; }
inline std::string json_expected(const int32_t&) { return "un entier"; }
inline std::string json_expected(const bool&) { return "un booléen"; }
inline std::string json_expected(const std::string&) { return "un texte"; }
template <typename T>
inline std::string json_expected(const std::vector<T>&)
{
    return "un tableau " + json_noun(static_cast<const T*>(nullptr));
}
#if defined(FLRT_DICT)
// Un dictionnaire de clés chaînes (0.56) : un objet JSON, un membre par entrée.
template <typename T>
inline std::string json_expected(const std::map<std::string, T>&)
{
    return "un objet " + json_noun(static_cast<const T*>(nullptr));
}
#endif

// Une valeur du document dans un type : faux si elle n'en est pas un. Un entier est un nombre sans partie
// décimale, sur 32 bits ; un texte, une chaîne, ou le texte JSON d'une autre valeur, tel qu'il est écrit.
inline bool json_as(const JsonValue& v, const std::string&, double& x)
{
    if (v.kind != JsonKind::Number) return false;
    x = v.number;
    return true;
}
inline bool json_as(const JsonValue& v, const std::string&, int32_t& x)
{
    if (v.kind != JsonKind::Number || std::floor(v.number) != v.number || v.number < -2147483648.0 || v.number > 2147483647.0) return false;
    x = static_cast<int32_t>(v.number);
    return true;
}
inline bool json_as(const JsonValue& v, const std::string&, bool& x)
{
    if (v.kind != JsonKind::Bool) return false;
    x = v.boolean;
    return true;
}
inline bool json_as(const JsonValue& v, const std::string& text, std::string& x)
{
    x = v.kind == JsonKind::String ? v.text : text.substr(v.begin, v.end - v.begin);
    return true;
}
template <typename T>
inline bool json_as(const JsonValue& v, const std::string& text, std::vector<T>& x)
{
    if (v.kind != JsonKind::Array) return false;
    std::vector<T> out;
    out.reserve(v.items.size());
    for (const JsonValue& item : v.items) {
        T e{};
        if (!json_as(item, text, e)) return false;
        out.push_back(e);
    }
    x = std::move(out);
    return true;
}
#if defined(FLRT_DICT)
// Un dictionnaire (0.56) : un objet dont chaque membre est de son type ; un nom répété garde sa dernière valeur.
template <typename T>
inline bool json_as(const JsonValue& v, const std::string& text, std::map<std::string, T>& x)
{
    if (v.kind != JsonKind::Object) return false;
    std::map<std::string, T> out;
    for (const JsonMember& m : v.members) {
        T e{};
        if (!json_as(m.value, text, e)) return false;
        out.insert_or_assign(m.name, std::move(e));
    }
    x = std::move(out);
    return true;
}
#endif

// Une chaîne en JSON : entre guillemets, « " », « \ » et les caractères de contrôle échappés ; le reste
// en UTF-8, tel quel.
inline std::string json_quoted(const std::string& s)
{
    std::string out = "\"";
    for (const char ch : s) {
        switch (ch) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (static_cast<unsigned char>(ch) < 0x20u) {
                    char buf[8];
                    std::snprintf(buf, sizeof buf, "\\u%04x", static_cast<unsigned>(static_cast<unsigned char>(ch)));
                    out += buf;
                } else {
                    out += ch;
                }
        }
    }
    return out + "\"";
}

inline std::string json_text(const std::string& x, const char*) { return json_quoted(x); }
inline std::string json_text(int32_t x, const char*) { return std::to_string(x); }
inline std::string json_text(bool x, const char*) { return x ? "true" : "false"; }
inline std::string json_text(double x, const char* where)
{
    if (!std::isfinite(x)) throw Error(kBadValue, "un flottant infini ou NaN ne s'écrit pas en JSON", where);
    return shortest_text(x);
}
template <typename T>
inline std::string json_text(const std::vector<T>& a, const char* where)
{
    std::string s = "[";
    for (std::size_t k = 0; k < a.size(); ++k) {
        const T x = a[k];   // copie : un tableau de booléens ne donne pas de vraie référence
        if (k > 0) s += ", ";
        s += json_text(x, where);
    }
    return s + "]";
}
#if defined(FLRT_DICT)
// Un dictionnaire (0.56) : un objet sur une ligne, ses membres dans l'ordre des clés.
template <typename T>
inline std::string json_text(const std::map<std::string, T>& d, const char* where)
{
    std::string s = "{";
    for (const auto& entry : d) {
        if (s.size() > 1) s += ", ";
        s += json_quoted(entry.first) + ": " + json_text(entry.second, where);
    }
    return s + "}";
}
#endif

// ----------------------------------------------------------------------------------------
// Lire
// ----------------------------------------------------------------------------------------

// « Lire dans un texte JSON » : la valeur à l'emplacement, du type de fallback ; celle-ci, et found faux,
// si l'emplacement n'existe pas, vaut null, ou si le texte est vide. file : le fichier lu, pour les messages.
template <typename T>
inline T json_read_in(const std::string& text, const std::string& at, const T& fallback, bool& found, const std::string& file,
                      const char* where)
{
    const std::vector<JsonStep> steps = json_steps(at, where);
    found = false;
    if (json_blank(text)) return fallback;
    const JsonValue root = json_parse(text, file, where);
    const JsonValue* v = json_find(root, steps, steps.size());
    if (!v || v->kind == JsonKind::Null) return fallback;
    T x{};
    if (!json_as(*v, text, x))
        throw Error(kBadValue, json_where(at) + " " + json_of(file) + " vaut " + json_excerpt(text, *v) + ", qui n'est pas " + json_expected(fallback),
                    where);
    found = true;
    return x;
}

template <typename T>
inline T json_read(const std::string& text, const std::string& at, const T& fallback, bool& found, const char* where)
{
    return json_read_in(text, at, fallback, found, std::string(), where);
}

// Les noms d'un objet, dans l'ordre du texte, chacun une fois ; aucun si l'emplacement n'est pas un objet.
inline std::vector<std::string> json_keys_in(const std::string& text, const std::string& at, const std::string& file, const char* where)
{
    const std::vector<JsonStep> steps = json_steps(at, where);
    std::vector<std::string> names;
    if (json_blank(text)) return names;
    const JsonValue root = json_parse(text, file, where);
    const JsonValue* v = json_find(root, steps, steps.size());
    if (!v || v->kind != JsonKind::Object) return names;
    for (const JsonMember& m : v->members) {
        bool seen = false;
        for (const std::string& n : names) seen = seen || n == m.name;
        if (!seen) names.push_back(m.name);
    }
    return names;
}

inline std::vector<std::string> json_keys(const std::string& text, const std::string& at, const char* where)
{
    return json_keys_in(text, at, std::string(), where);
}

// Ce qu'est la valeur à l'emplacement (objet, tableau, chaîne, nombre, booléen, null ; vide si elle n'y
// est pas), et sa taille : les membres d'un objet (chaque nom une fois), les éléments d'un tableau.
inline void json_examine_in(const std::string& text, const std::string& at, std::string& nature, int32_t& size, const std::string& file,
                            const char* where)
{
    const std::vector<JsonStep> steps = json_steps(at, where);
    nature.clear();
    size = 0;
    if (json_blank(text)) return;
    const JsonValue root = json_parse(text, file, where);
    const JsonValue* v = json_find(root, steps, steps.size());
    if (!v) return;
    switch (v->kind) {
        case JsonKind::Null: nature = "null"; break;
        case JsonKind::Bool: nature = "booléen"; break;
        case JsonKind::Number: nature = "nombre"; break;
        case JsonKind::String: nature = "chaîne"; break;
        case JsonKind::Array:
            nature = "tableau";
            size = static_cast<int32_t>(v->items.size());
            break;
        case JsonKind::Object: {
            nature = "objet";
            std::vector<std::string> names;
            for (const JsonMember& m : v->members) {
                bool seen = false;
                for (const std::string& n : names) seen = seen || n == m.name;
                if (!seen) names.push_back(m.name);
            }
            size = static_cast<int32_t>(names.size());
            break;
        }
    }
}

inline void json_examine(const std::string& text, const std::string& at, std::string& nature, int32_t& size, const char* where)
{
    json_examine_in(text, at, nature, size, std::string(), where);
}

// ----------------------------------------------------------------------------------------
// Écrire et retirer
// ----------------------------------------------------------------------------------------

// La manière du document, pour écrire ce qu'on y ajoute comme le reste.
struct JsonStyle {
    std::string newline = "\n";   // sa fin de ligne
    std::string unit = "  ";      // un niveau d'indentation
    std::string colon = ": ";     // entre un nom et sa valeur
    bool flat = false;            // le document tient sur une ligne
};

// Les blancs en tête de la ligne où se trouve l'octet at.
inline std::string json_line_indent(const std::string& text, std::size_t at)
{
    std::size_t start = at;
    while (start > 0 && text[start - 1] != '\n') --start;
    std::size_t end = start;
    while (end < text.size() && (text[end] == ' ' || text[end] == '\t')) ++end;
    return text.substr(start, end - start);
}

inline const JsonMember* json_first_member(const JsonValue& v)
{
    if (v.kind == JsonKind::Object && !v.members.empty()) return &v.members.front();
    for (const JsonValue& item : v.items)
        if (const JsonMember* m = json_first_member(item)) return m;
    for (const JsonMember& m : v.members)
        if (const JsonMember* found = json_first_member(m.value)) return found;
    return nullptr;
}

inline JsonStyle json_style(const std::string& text, const JsonValue& root)
{
    JsonStyle st;
    if (text.find("\r\n") != std::string::npos) st.newline = "\r\n";
    const std::size_t lf = text.find('\n', root.begin);
    st.flat = lf == std::string::npos || lf >= root.end;
    if (!st.flat) {
        // Le premier retrait sous la ligne d'ouverture, moins celui de cette ligne.
        const std::string outer = json_line_indent(text, root.begin);
        std::size_t k = lf + 1;
        while (k < text.size() && (text[k] == ' ' || text[k] == '\t')) ++k;
        const std::string inner = text.substr(lf + 1, k - lf - 1);
        if (inner.size() > outer.size() && inner.compare(0, outer.size(), outer) == 0) st.unit = inner.substr(outer.size());
    }
    if (const JsonMember* m = json_first_member(root)) st.colon = text.substr(m->name_end, m->value.begin - m->name_end);
    return st;
}

// Ce qui reste du chemin, steps[k] et la suite, autour de la valeur : des objets, et un tableau par [0].
// indent : le retrait de la ligne où cette écriture commence.
inline std::string json_nested(const std::vector<JsonStep>& steps, std::size_t k, const std::string& value, bool flat, const std::string& indent,
                               const JsonStyle& st, const std::string& at, const char* where)
{
    if (k == steps.size()) return value;
    const std::string inner = indent + st.unit;
    const std::string child = json_nested(steps, k + 1, value, flat, inner, st, at, where);
    if (steps[k].bracket) {
        if (steps[k].name != "0")
            throw Error(kBadValue, json_where(at) + " ne peut pas être créé : un tableau nouveau commence par son élément [0]", where);
        return flat ? "[" + child + "]" : "[" + st.newline + inner + child + st.newline + indent + "]";
    }
    const std::string named = json_quoted(steps[k].name) + st.colon + child;
    return flat ? "{" + named + "}" : "{" + st.newline + inner + named + st.newline + indent + "}";
}

// Le début d'un membre ou d'un élément, la fin de sa valeur.
inline std::size_t json_start(const JsonValue& container, std::size_t k)
{
    return container.kind == JsonKind::Object ? container.members[k].start : container.items[k].begin;
}
inline std::size_t json_end(const JsonValue& container, std::size_t k)
{
    return container.kind == JsonKind::Object ? container.members[k].value.end : container.items[k].end;
}
inline std::size_t json_count(const JsonValue& container)
{
    return container.kind == JsonKind::Object ? container.members.size() : container.items.size();
}

// Ajoute un membre (named, déjà écrit « "nom": valeur ») ou un élément à la fin d'un objet ou d'un tableau.
// make(flat, indent) écrit ce qu'on ajoute, selon la manière du conteneur.
template <typename Make>
inline std::string json_appended(const std::string& text, const JsonValue& c, const JsonStyle& st, Make make)
{
    const std::size_t n = json_count(c);
    if (n == 0) {
        const bool flat = st.flat || c.kind == JsonKind::Array;
        const std::string indent = json_line_indent(text, c.begin);
        const std::string added = flat ? make(true, indent) : st.newline + indent + st.unit + make(false, indent + st.unit) + st.newline + indent;
        return text.substr(0, c.begin + 1) + added + text.substr(c.end - 1);
    }
    // Les blancs qui précèdent le dernier enfant, après la virgule ou l'ouvrant : ceux du nouveau.
    std::size_t from = c.begin + 1;
    if (n >= 2) {
        from = json_end(c, n - 2);
        while (text[from] != ',') ++from;
        ++from;
    }
    std::string gap = text.substr(from, json_start(c, n - 1) - from);
    // Un seul enfant, collé à l'ouvrant : une espace après la virgule, si le document en met après « : ».
    if (n == 1 && gap.empty() && st.colon.find(' ') != std::string::npos) gap = " ";
    const std::size_t lf = gap.rfind('\n');
    const bool flat = lf == std::string::npos;
    const std::string indent = flat ? json_line_indent(text, c.begin) : gap.substr(lf + 1);
    const std::size_t at = json_end(c, n - 1);
    return text.substr(0, at) + "," + gap + make(flat, indent) + text.substr(at);
}

// Le texte avec la valeur écrite à l'emplacement.
inline std::string json_with(const std::string& text, const std::string& at, const std::string& value, const std::string& file, const char* where)
{
    const std::vector<JsonStep> steps = json_steps(at, where);
    if (json_blank(text)) return json_nested(steps, 0, value, false, std::string(), JsonStyle(), at, where);
    const JsonValue root = json_parse(text, file, where);
    const JsonStyle st = json_style(text, root);
    const JsonValue* v = &root;
    for (std::size_t k = 0; k < steps.size(); ++k) {
        const JsonValue* next = json_child(*v, steps[k]);
        if (next) {
            v = next;
            continue;
        }
        const std::string place = json_where(at) + " ne peut pas être écrit : ";
        if (v->kind == JsonKind::Object) {
            const JsonStep& step = steps[k];
            return json_appended(text, *v, st, [&](bool flat, const std::string& indent) {
                return json_quoted(step.name) + st.colon + json_nested(steps, k + 1, value, flat, indent, st, at, where);
            });
        }
        if (v->kind == JsonKind::Array) {
            std::size_t n = 0;
            if (!json_index(steps[k].name, n))
                throw Error(kBadValue, place + "un tableau se désigne par un indice, pas par « " + steps[k].name + " »", where);
            if (n != v->items.size())
                throw Error(kBadValue,
                            place + "le tableau a " + std::to_string(v->items.size()) + " élément" + (v->items.size() > 1 ? "s" : "") +
                                " ; on en ajoute un par l'indice " + std::to_string(v->items.size()),
                            where);
            return json_appended(text, *v, st, [&](bool flat, const std::string& indent) {
                return json_nested(steps, k + 1, value, flat, indent, st, at, where);
            });
        }
        std::string before;
        for (std::size_t j = 0; j < k; ++j) before += (steps[j].bracket ? "[" + steps[j].name + "]" : (j ? "." : "") + steps[j].name);
        throw Error(kBadValue, place + (k ? "« " + before + " »" : std::string("le document")) + " n'est ni un objet ni un tableau", where);
    }
    return text.substr(0, v->begin) + value + text.substr(v->end);
}

// « Écrire dans un texte JSON » : le texte, avec la valeur à l'emplacement. Un texte vide devient un
// document neuf, indenté de deux espaces.
template <typename T>
inline std::string json_written(const std::string& text, const std::string& at, const T& value, const char* where)
{
    return json_with(text, at, json_text(value, where), std::string(), where);
}

// Retire une fois ce que désigne l'emplacement : le dernier membre de ce nom, ou l'élément. Faux s'il
// n'y est pas. object : le conteneur est un objet.
inline bool json_remove_once(std::string& text, const std::vector<JsonStep>& steps, bool& object, const std::string& file, const char* where)
{
    const JsonValue root = json_parse(text, file, where);
    const JsonValue* c = json_find(root, steps, steps.size() - 1);
    if (!c) return false;
    object = c->kind == JsonKind::Object;
    std::size_t k = 0;
    if (object) {
        const long j = json_member_index(*c, steps.back().name);
        if (j < 0) return false;
        k = static_cast<std::size_t>(j);
    } else if (c->kind != JsonKind::Array || !json_index(steps.back().name, k) || k >= c->items.size()) {
        return false;
    }
    const std::size_t n = json_count(*c);
    std::size_t from = 0;
    std::size_t to = 0;
    if (n == 1) {
        from = c->begin + 1;
        to = c->end - 1;
    } else if (k + 1 < n) {
        from = json_start(*c, k);
        to = json_start(*c, k + 1);
    } else {
        from = json_end(*c, k - 1);
        to = json_end(*c, k);
    }
    text.erase(from, to - from);
    return true;
}

inline std::string json_without(const std::string& text, const std::string& at, bool& removed, const std::string& file, const char* where)
{
    const std::vector<JsonStep> steps = json_steps(at, where);
    if (steps.empty()) throw Error(kBadValue, "l'emplacement est vide : on ne retire pas le document entier", where);
    removed = false;
    std::string out = text;
    if (json_blank(out)) return out;
    bool object = false;
    removed = json_remove_once(out, steps, object, file, where);
    // Un nom présent plusieurs fois dans un objet : chaque fois, pour que la lecture ne trouve plus rien.
    while (removed && object && json_remove_once(out, steps, object, file, where)) {
    }
    return out;
}

// « Retirer d'un texte JSON ».
inline std::string json_removed(const std::string& text, const std::string& at, bool& removed, const char* where)
{
    return json_without(text, at, removed, std::string(), where);
}

// ----------------------------------------------------------------------------------------
// Mettre en forme
// ----------------------------------------------------------------------------------------

inline void json_emit(const std::string& text, const JsonValue& v, int32_t indent, std::size_t depth, std::string& out)
{
    const auto line = [&](std::size_t level) {
        if (indent > 0) out += "\n" + std::string(level * static_cast<std::size_t>(indent), ' ');
    };
    if (v.kind == JsonKind::Object || v.kind == JsonKind::Array) {
        const bool object = v.kind == JsonKind::Object;
        const std::size_t n = json_count(v);
        out += object ? '{' : '[';
        for (std::size_t k = 0; k < n; ++k) {
            if (k > 0) out += indent > 0 ? "," : ", ";
            line(depth + 1);
            if (object) {
                const JsonMember& m = v.members[k];
                out += text.substr(m.start, m.name_end - m.start) + ": ";
                json_emit(text, m.value, indent, depth + 1, out);
            } else {
                json_emit(text, v.items[k], indent, depth + 1, out);
            }
        }
        if (n > 0) line(depth);
        out += object ? '}' : ']';
        return;
    }
    out += text.substr(v.begin, v.end - v.begin);
}

// « Mettre en forme un texte JSON » : indent espaces par niveau, une valeur par ligne ; 0 : sur une ligne.
// Les nombres et les chaînes gardent leur écriture.
inline std::string json_formatted(const std::string& text, int32_t indent, const char* where)
{
    if (indent < 0 || indent > 16) throw Error(kBadValue, "indentation JSON hors de 0 à 16 : " + std::to_string(indent), where);
    if (json_blank(text)) return std::string();
    const JsonValue root = json_parse(text, std::string(), where);
    std::string out;
    json_emit(text, root, indent, 0, out);
    return out;
}

// ----------------------------------------------------------------------------------------
// Fichiers JSON
// ----------------------------------------------------------------------------------------

// Un fichier JSON : son texte, et l'encodage où il sera réécrit. Un fichier qui n'existe pas encore est vide.
struct JsonDocument {
    std::string text;
    TextEncoding encoding = TextEncoding::Utf8;
    bool exists = false;
};

inline JsonDocument json_load(const std::string& path, bool must_exist, const char* where)
{
    JsonDocument d;
    d.exists = exists_for_update(path);
    if (!d.exists && !must_exist) return d;
    const std::string data = file_bytes(path, where);   // un fichier absent lève ici −3
    d.encoding = text_encoding(data);
    d.text = decoded_text(data);
    return d;
}

inline void json_save(const std::string& path, const JsonDocument& d, const char* where)
{
    write_bytes(path, encoded_text(d.text, d.encoding), "wb", "impossible d'écrire le fichier", where);
}

// « Lire une valeur JSON ».
template <typename T>
inline T json_file_read(const std::string& path, const std::string& at, const T& fallback, bool& found, const char* where)
{
    json_steps(at, where);
    return json_read_in(json_load(path, true, where).text, at, fallback, found, path, where);
}

// « Écrire une valeur JSON » : le fichier est créé s'il n'existe pas, et finit alors par une fin de ligne.
template <typename T>
inline void json_file_write(const std::string& path, const std::string& at, const T& value, const char* where)
{
    const std::string written = json_text(value, where);
    JsonDocument d = json_load(path, false, where);
    if (json_blank(d.text)) {
        // Un document neuf : indenté de deux espaces, avec les fins de ligne du système, et une à la fin.
        std::string lines;
        for (const char c : json_with(std::string(), at, written, path, where)) lines += c == '\n' ? std::string(system_newline()) : std::string(1, c);
        d.text = lines + system_newline();
    } else {
        d.text = json_with(d.text, at, written, path, where);
    }
    json_save(path, d, where);
}

inline std::vector<std::string> json_file_keys(const std::string& path, const std::string& at, const char* where)
{
    json_steps(at, where);
    return json_keys_in(json_load(path, true, where).text, at, path, where);
}

inline void json_file_examine(const std::string& path, const std::string& at, std::string& nature, int32_t& size, const char* where)
{
    json_steps(at, where);
    json_examine_in(json_load(path, true, where).text, at, nature, size, path, where);
}

// « Supprimer une valeur JSON » : faux s'il n'y avait rien à supprimer, fichier absent compris.
inline bool json_file_remove(const std::string& path, const std::string& at, const char* where)
{
    json_steps(at, where);
    if (at.empty()) throw Error(kBadValue, "l'emplacement est vide : on ne retire pas le document entier", where);
    JsonDocument d = json_load(path, false, where);
    if (!d.exists) return false;
    bool removed = false;
    d.text = json_without(d.text, at, removed, path, where);
    if (removed) json_save(path, d, where);
    return removed;
}

}  // namespace flrt
