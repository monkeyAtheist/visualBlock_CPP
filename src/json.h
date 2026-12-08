// json.h — petit JSON autonome (lecture, écriture, valeurs ordonnées).
// Les objets conservent l'ordre d'insertion des clés : les fichiers enregistrés restent
// stables et lisibles dans un gestionnaire de versions.
#pragma once

#include <cstddef>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace fl {

struct JsonError : std::runtime_error {
    using std::runtime_error::runtime_error;
};

class Json {
public:
    enum class Kind { Null, Bool, Number, String, Array, Object };
    using Member = std::pair<std::string, Json>;

    Json() = default;
    Json(std::nullptr_t) {}
    Json(bool v) : kind_(Kind::Bool), b_(v) {}
    Json(int v) : kind_(Kind::Number), n_(v) {}
    Json(long long v) : kind_(Kind::Number), n_(static_cast<double>(v)) {}
    Json(double v) : kind_(Kind::Number), n_(v) {}
    Json(const char* s) : kind_(Kind::String), s_(s ? s : "") {}
    Json(const std::string& s) : kind_(Kind::String), s_(s) {}
    Json(std::string&& s) : kind_(Kind::String), s_(std::move(s)) {}

    static Json array()
    {
        Json j;
        j.kind_ = Kind::Array;
        return j;
    }
    static Json object()
    {
        Json j;
        j.kind_ = Kind::Object;
        return j;
    }

    Kind kind() const { return kind_; }
    bool isNull() const { return kind_ == Kind::Null; }
    bool isBool() const { return kind_ == Kind::Bool; }
    bool isNumber() const { return kind_ == Kind::Number; }
    bool isString() const { return kind_ == Kind::String; }
    bool isArray() const { return kind_ == Kind::Array; }
    bool isObject() const { return kind_ == Kind::Object; }

    // Lectures tolérantes : renvoient la valeur par défaut si le type ne correspond pas.
    bool asBool(bool def = false) const;
    double asNumber(double def = 0.0) const;
    int asInt(int def = 0) const;
    std::string asString(const std::string& def = std::string()) const;

    // Tableaux
    std::size_t size() const;
    const Json& at(std::size_t i) const;
    const std::vector<Json>& items() const { return a_; }
    std::vector<Json>& items() { return a_; }
    Json& push(Json v);

    // Objets
    bool has(const std::string& key) const;
    const Json& operator[](const std::string& key) const;   // null statique si absent
    const Json& operator[](const char* key) const { return (*this)[std::string(key)]; }
    Json& set(const std::string& key, Json v);               // insère ou remplace
    bool remove(const std::string& key);
    const std::vector<Member>& members() const { return o_; }

    // Sérialisation : indent < 0 pour une sortie compacte.
    std::string dump(int indent = -1) const;
    // Sur une seule ligne, avec des espaces après « : » et « , » (une entrée par ligne dans les fichiers VI).
    std::string dumpInline() const;
    // Analyse : lève JsonError en cas d'erreur de syntaxe.
    static Json parse(const std::string& text);

    static std::string quote(const std::string& s);          // chaîne JSON entre guillemets
    static std::string numberToString(double v);

private:
    void dumpTo(std::string& out, int indent, int level) const;

    Kind kind_ = Kind::Null;
    bool b_ = false;
    double n_ = 0.0;
    std::string s_;
    std::vector<Json> a_;
    std::vector<Member> o_;
};

}  // namespace fl
