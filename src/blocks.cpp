#include "blocks.h"

#include <algorithm>
#include <cmath>
#include <set>

namespace fl {

Type parseType(const std::string& s)
{
    std::string name = s;
    int rank = 0;
    while (name.size() > 2 && name.compare(name.size() - 2, 2, "[]") == 0 && rank < kMaxRank) {
        name.erase(name.size() - 2);
        ++rank;
    }
    Base base = Base::Unknown;
    if (name == "bool") base = Base::Bool;
    else if (name == "i32") base = Base::I32;
    else if (name == "f64") base = Base::F64;
    else if (name == "string") base = Base::String;
    else if (name == "c64") base = Base::Complex;
    else if (name == "mat") base = Base::Matrix;
    else if (name == "num") base = Base::Num;
    else if (name == "any") base = Base::Any;
    // Une matrice ne forme pas de tableau (0.19) : « mat[] » n'est pas un type.
    if (base == Base::Matrix && rank > 0) return Type::Unknown;
    return base == Base::Unknown ? Type::Unknown : Type(base, rank);
}

std::string typeId(Type t)
{
    std::string s;
    switch (t.base) {
        case Base::Bool: s = "bool"; break;
        case Base::I32: s = "i32"; break;
        case Base::F64: s = "f64"; break;
        case Base::String: s = "string"; break;
        case Base::Complex: s = "c64"; break;
        case Base::Matrix: s = "mat"; break;
        case Base::Num: s = "num"; break;
        case Base::Any: s = "any"; break;
        case Base::Unknown: return "unknown";
    }
    for (int k = 0; k < t.rank; ++k) s += "[]";
    return s;
}

std::string typeLabel(Type t)
{
    if (t.rank == 0) {
        switch (t.base) {
            case Base::Bool: return "booléen";
            case Base::I32: return "entier (I32)";
            case Base::F64: return "flottant (DBL)";
            case Base::String: return "chaîne";
            case Base::Complex: return "complexe (CDB)";
            case Base::Matrix: return "matrice (DBL)";
            case Base::Num: return "numérique";
            case Base::Any: return "quelconque";
            case Base::Unknown: break;
        }
        return "indéterminé";
    }
    std::string s = t.rank == 1 ? "tableau" : "tableau à " + std::to_string(t.rank) + " dimensions";
    switch (t.base) {
        case Base::Bool: return s + " de booléens";
        case Base::I32: return s + " d'entiers (I32)";
        case Base::F64: return s + " de flottants (DBL)";
        case Base::String: return s + " de chaînes";
        case Base::Complex: return s + " de complexes (CDB)";
        case Base::Matrix: return s + " de matrices";
        case Base::Num: return s + " de nombres";
        default: break;
    }
    return s;
}

std::string cppType(Type t)
{
    std::string s = "void";
    switch (t.base) {
        case Base::Bool: s = "bool"; break;
        case Base::I32: s = "int32_t"; break;
        case Base::F64: s = "double"; break;
        case Base::String: s = "std::string"; break;
        case Base::Complex: s = "flrt::Complex"; break;   // std::complex<double> (fl_runtime.h, 0.18)
        case Base::Matrix: s = "flrt::Matrix"; break;     // fl_algebra.h (0.19)
        default: break;
    }
    for (int k = 0; k < t.rank; ++k) s = "std::vector<" + s + ">";
    return s;
}

namespace {
bool numericBase(Type t)
{
    return t.base == Base::I32 || t.base == Base::F64;
}
}  // namespace

Type unify(Type a, Type b)
{
    if (a == b) return a;
    if (a.rank == b.rank && numericBase(a) && numericBase(b)) return Type(Base::F64, a.rank);
    // Un complexe et un réel : un complexe (0.17).
    const bool ca = a.base == Base::Complex, cb = b.base == Base::Complex;
    if (a.rank == b.rank && (ca || numericBase(a)) && (cb || numericBase(b))) return Type(Base::Complex, a.rank);
    // Une matrice et un tableau à deux dimensions de nombres : une matrice (0.19).
    if ((a == Type::Matrix && isTable(b)) || (isTable(a) && b == Type::Matrix)) return Type::Matrix;
    return Type::Unknown;
}

bool convertible(Type from, Type to)
{
    if (from == to) return true;
    if (to == Type::Matrix) return isTable(from);
    if (from == Type::Matrix) return to == Type(Base::F64, 2);
    if (from.rank != to.rank) return false;
    return numericBase(from) && (numericBase(to) || to.base == Base::Complex);
}

bool isValueOf(Type t, const Json& v)
{
    if (t.rank != 0) return false;
    if (t.base == Base::String) return v.isString();
    if (!v.isNumber()) return false;
    const double x = v.asNumber();
    if (t.base == Base::I32) return x == std::floor(x) && x >= -2147483648.0 && x <= 2147483647.0;
    return t.base == Base::F64 || t.base == Base::Num;
}

const PinDef* BlockDef::input(const std::string& pinId) const
{
    for (const PinDef& p : inputs)
        if (p.id == pinId) return &p;
    return nullptr;
}

const PinDef* BlockDef::output(const std::string& pinId) const
{
    for (const PinDef& p : outputs)
        if (p.id == pinId) return &p;
    return nullptr;
}

const ParamDef* BlockDef::param(const std::string& paramId) const
{
    for (const ParamDef& p : params)
        if (p.id == paramId) return &p;
    return nullptr;
}

const char* const kPropRepeat = "repeat";

std::string repeatedPinId(const std::string& id, int k)
{
    return k <= 1 ? id : id + std::to_string(k);
}

std::string repeatedPinName(const std::string& name, int k)
{
    if (k <= 1) return name;
    std::size_t digits = name.size();
    while (digits > 0 && name[digits - 1] >= '0' && name[digits - 1] <= '9') --digits;
    if (digits != name.size() && name.size() - digits <= 6)
        return name.substr(0, digits) + std::to_string(std::stoi(name.substr(digits)) + k - 1);
    // Un nom d'une seule lettre reçoit son rang sans espace (« y2 ») ; un mot, après une espace (« valeur 2 »).
    std::size_t letters = 0;
    for (const char c : name)
        if ((static_cast<unsigned char>(c) & 0xC0) != 0x80) ++letters;     // un octet de suite UTF-8 ne compte pas
    return name + (letters == 1 ? "" : " ") + std::to_string(k);
}

std::size_t BlockDef::fixedInputs() const
{
    std::size_t n = inputs.size();
    while (n > 0 && inputs[n - 1].repeats) --n;
    return n;
}

const PinDef* BlockDef::repeated() const
{
    const std::size_t first = fixedInputs();
    return first < inputs.size() ? &inputs[first] : nullptr;
}

bool BlockDef::repeatsOutputs() const
{
    for (const PinDef& p : outputs)
        if (p.repeats) return true;
    return false;
}

int BlockDef::repeatCount(const Json& props) const
{
    const PinDef* pin = repeated();
    if (!pin) return 1;
    if (!props.has(kPropRepeat) || !props[kPropRepeat].isNumber()) return pin->repeatDefault;
    const double asked = props[kPropRepeat].asNumber();
    if (!(asked >= 1)) return 1;                       // y compris « pas un nombre »
    return asked > pin->repeatMax ? pin->repeatMax : static_cast<int>(asked);
}

namespace {
// Le k-ième exemplaire d'une broche du groupe.
PinDef copyOf(const PinDef& pin, int k)
{
    PinDef copy = pin;
    copy.id = repeatedPinId(pin.id, k);
    copy.name = repeatedPinName(pin.name, k);
    copy.origin = pin.id;
    copy.copy = k;
    return copy;
}
}  // namespace

std::vector<PinDef> BlockDef::inputsFor(const Json& props) const
{
    const std::size_t first = fixedInputs();
    if (first == inputs.size()) return inputs;
    std::vector<PinDef> out(inputs.begin(), inputs.begin() + static_cast<std::ptrdiff_t>(first));
    const int count = repeatCount(props);
    for (int k = 1; k <= count; ++k)
        for (std::size_t i = first; i < inputs.size(); ++i) out.push_back(copyOf(inputs[i], k));
    return out;
}

std::vector<PinDef> BlockDef::outputsFor(const Json& props) const
{
    if (!repeatsOutputs()) return outputs;
    std::vector<PinDef> out;
    for (const PinDef& p : outputs)
        if (!p.repeats) out.push_back(p);
    const int count = repeatCount(props);
    for (int k = 1; k <= count; ++k)
        for (const PinDef& p : outputs)
            if (p.repeats) out.push_back(copyOf(p, k));
    return out;
}

bool expandTemplate(const std::string& tpl, const std::function<bool(const std::string&, std::string&)>& resolve,
                    std::string& out, std::string& unknown)
{
    out.clear();
    std::size_t i = 0;
    while (i < tpl.size()) {
        const char c = tpl[i];
        if (c != '$') {
            out.push_back(c);
            ++i;
            continue;
        }
        if (i + 1 < tpl.size() && tpl[i + 1] == '$') {
            out.push_back('$');
            i += 2;
            continue;
        }
        const bool list = i + 1 < tpl.size() && tpl[i + 1] == '*';
        if (list) ++i;      // « $*nom » : le nom se lit après l'étoile
        std::size_t j = i + 1;
        while (j < tpl.size()) {
            const char d = tpl[j];
            const bool alpha = (d >= 'A' && d <= 'Z') || (d >= 'a' && d <= 'z') || d == '_';
            const bool digit = d >= '0' && d <= '9';
            if (alpha || (digit && j > i + 1)) ++j;
            else break;
        }
        if (j == i + 1) {   // « $ » isolé, ou « $* » que rien ne suit
            out.push_back('$');
            if (list) out.push_back('*');
            ++i;
            continue;
        }
        const std::string name = tpl.substr(i + 1, j - i - 1);
        std::string value;
        if (!resolve(list ? "*" + name : name, value)) {
            unknown = list ? "*" + name : name;
            return false;
        }
        if (list) {
            // Séparateur entre accolades, juste après le nom ; à défaut, une virgule.
            std::string separator = ", ";
            if (j < tpl.size() && tpl[j] == '{') {
                const std::size_t close = tpl.find('}', j);
                if (close != std::string::npos) {
                    separator = tpl.substr(j + 1, close - j - 1);
                    j = close + 1;
                }
            }
            for (const char ch : value) {
                if (ch == kListSeparator) out += separator;
                else out.push_back(ch);
            }
        } else {
            out += value;
        }
        i = j;
    }
    return true;
}

namespace {

bool validIdChars(const std::string& s)
{
    if (s.empty()) return false;
    for (const char c : s) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
        if (!ok) return false;
    }
    return !(s[0] >= '0' && s[0] <= '9');
}

// Lit une liste de broches ; renvoie un message d'erreur ou une chaîne vide.
std::string readPins(const Json& arr, bool isInput, std::vector<PinDef>& out, std::set<std::string>& names)
{
    for (const Json& j : arr.items()) {
        PinDef p;
        p.id = j["id"].asString();
        p.name = j["name"].asString(p.id);
        p.type = parseType(j["type"].asString());
        if (!validIdChars(p.id)) return "identifiant de broche invalide « " + p.id + " »";
        if (p.id == "T") return "« T » est réservé au type générique";
        if (p.type == Type::Unknown) return "type inconnu « " + j["type"].asString() + " » pour la broche « " + p.id + " »";
        if (!names.insert(p.id).second) return "identifiant « " + p.id + " » utilisé deux fois";
        if (isInput && j.has("default")) {
            p.hasDefault = true;
            p.def = j["default"];
        }
        if (j.has("expr")) {
            if (isInput) return "« expr » ne vaut que pour une sortie (« " + p.id + " »)";
            p.expr = j["expr"].asString();
            if (p.expr.empty()) return "« expr » attend l'expression de la sortie (« " + p.id + " »)";
        }
        if (j.has("own")) {
            if (!j["own"].isBool()) return "« own » vaut true ou false (broche « " + p.id + " »)";
            p.own = j["own"].asBool();
            if (p.own && (!isInput || !isGeneric(p.type)))
                return "« own » ne vaut que pour une entrée générique, « any » ou « num » (broche « " + p.id + " »)";
        }
        if (j.has("values")) {
            if (!isInput) return "« values » ne vaut que pour une entrée (« " + p.id + " »)";
            const Json& values = j["values"];
            if (!values.isArray() || values.size() == 0) return "« values » attend une liste de valeurs (broche « " + p.id + " »)";
            for (const Json& v : values.items()) {
                if (!isValueOf(p.type, v))
                    return "« values » : " + v.dumpInline() + " n'est pas une valeur de la broche « " + p.id + " » (" + typeLabel(p.type) + ")";
                const bool seen = std::any_of(p.values.begin(), p.values.end(), [&](const Json& w) { return w.dumpInline() == v.dumpInline(); });
                if (!seen) p.values.push_back(v);
            }
        }
        if (j.has("repeat") && !(j["repeat"].isBool() && !j["repeat"].asBool(false))) {
            p.repeats = true;
            if (!isInput) {
                // Une sortie se répète avec le groupe d'entrées : leur nombre est celui du groupe.
                if (!j["repeat"].isBool()) return "une sortie se répète avec le groupe : « repeat » y vaut true (« " + p.id + " »)";
                if (j.has("next")) return "« next » ne vaut que pour une entrée du groupe répété (« " + p.id + " »)";
                out.push_back(p);
                continue;
            }
            const Json& r = j["repeat"];
            double max = kDefaultMaxRepeat;
            double def = 1;
            if (r.isNumber()) {
                max = r.asNumber();
            } else if (r.isObject()) {
                if (r.has("max")) max = r["max"].asNumber(-1);
                if (r.has("default")) def = r["default"].asNumber(-1);
            } else if (!r.isBool()) {
                return "« repeat » attend true, un nombre maximal d'exemplaires, ou { \"max\", \"default\" } (broche « " + p.id + " »)";
            }
            if (!(max >= 2 && max <= kMaxRepeat) || max != static_cast<int>(max))
                return "« repeat » : le nombre maximal d'exemplaires va de 2 à " + std::to_string(kMaxRepeat) + " (broche « " + p.id + " »)";
            if (!(def >= 1 && def <= max) || def != static_cast<int>(def))
                return "« repeat » : le nombre d'exemplaires par défaut va de 1 au maximum (broche « " + p.id + " »)";
            p.repeatMax = static_cast<int>(max);
            p.repeatDefault = static_cast<int>(def);
        }
        if (j.has("next")) {
            if (!isInput) return "« next » ne vaut que pour une entrée du groupe répété (« " + p.id + " »)";
            // Entrée du groupe non câblée : l'exemplaire précédent plus un pas, ou plus l'exemplaire
            // précédent d'une autre entrée du groupe (vérifié avec le bloc entier, voir readBlock).
            const Json& nx = j["next"];
            if (nx.isNumber() && nx.asNumber() == static_cast<double>(nx.asInt(0)) && nx.asInt(0) >= -1000000 && nx.asInt(0) <= 1000000) {
                p.nextStep = nx.asInt(0);
            } else if (nx.isString() && !nx.asString().empty()) {
                p.nextPin = nx.asString();
            } else {
                return "« next » attend un entier ou l'identifiant d'une entrée du groupe (broche « " + p.id + " »)";
            }
            p.chained = true;
        }
        out.push_back(p);
    }
    return std::string();
}

// Vrai si « id » est l'identifiant d'un exemplaire de la broche répétable « base » : base suivi de chiffres.
bool isRepeatOf(const std::string& id, const std::string& base)
{
    if (id.size() <= base.size() || id.compare(0, base.size(), base) != 0) return false;
    for (std::size_t i = base.size(); i < id.size(); ++i)
        if (id[i] < '0' || id[i] > '9') return false;
    return true;
}

std::string readBlock(const Json& j, const std::string& library, BlockDef& b)
{
    if (!j.isObject()) return "un bloc doit être un objet JSON";
    b.id = j["id"].asString();
    b.name = j["name"].asString(b.id);
    b.category = j["category"].asString("Divers");
    b.library = library;
    b.expr = j["expr"].asString();
    b.isInline = j["inline"].asBool(false);
    b.fold = j["fold"].asString();
    if (j.has("map") && !j["map"].isBool()) return "« map » vaut true ou false";
    b.map = j["map"].asBool(false);
    if (j.has("complex") && !j["complex"].isBool()) return "« complex » vaut true ou false";
    b.complex = j["complex"].asBool(false);
    if (j.has("ordered") && !j["ordered"].isBool()) return "« ordered » vaut true ou false";
    b.ordered = j["ordered"].asBool(false);
    if (j.has("matrix") && !j["matrix"].isBool()) return "« matrix » vaut true ou false";
    b.matrix = j["matrix"].asBool(false);
    if (b.id.empty()) return "bloc sans identifiant";
    for (const char c : b.id) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '.';
        if (!ok) return "identifiant de bloc invalide (lettres, chiffres, « _ » et « . » seulement)";
    }
    // Les types de nœuds qui ne sont pas des blocs, y compris ceux des VI d'avant la 0.4.
    for (const char* reserved :
         {"var", "control", "indicator", "subvi", "comment", "code", "while", "for", "case", "sequence", "disable", "timed", "try",
          "prop", "method"})
        if (b.id == reserved) return "identifiant réservé";

    std::set<std::string> names;
    std::string err = readPins(j["inputs"], true, b.inputs, names);
    if (err.empty()) err = readPins(j["outputs"], false, b.outputs, names);
    if (!err.empty()) return err;

    for (const Json& pj : j["params"].items()) {
        ParamDef p;
        p.id = pj["id"].asString();
        p.name = pj["name"].asString(p.id);
        p.type = parseType(pj["type"].asString());
        p.def = pj["default"];
        if (!validIdChars(p.id) || p.id == "T") return "identifiant de paramètre invalide « " + p.id + " »";
        if (!isConcrete(p.type)) return "le paramètre « " + p.id + " » doit avoir un type concret (bool, i32, f64, string, ou un tableau : f64[])";
        if (!names.insert(p.id).second) return "identifiant « " + p.id + " » utilisé deux fois";
        b.params.push_back(p);
    }

    if (j["code"].isArray()) {
        for (const Json& line : j["code"].items()) b.code.push_back(line.asString());
    } else if (j["code"].isString()) {
        b.code.push_back(j["code"].asString());
    }
    for (const Json& inc : j["includes"].items()) {
        const std::string s = inc.asString();
        const bool angle = s.size() > 2 && s.front() == '<' && s.back() == '>';
        const bool quoted = s.size() > 2 && s.front() == '"' && s.back() == '"';
        if (!angle && !quoted) return "« includes » attend des en-têtes écrits <ainsi> ou \"ainsi\"";
        b.includes.push_back(s);
    }

    const bool hasExpr = !b.expr.empty();
    const bool hasCode = !b.code.empty();
    // Chaque sortie a sa propre expression (0.19) : à la place de « expr » et de « code ».
    std::size_t outputExprs = 0;
    for (const PinDef& p : b.outputs) outputExprs += p.expr.empty() ? 0 : 1;
    if (outputExprs > 0) {
        if (outputExprs != b.outputs.size()) return "une sortie a son « expr » : chacune doit avoir le sien";
        if (hasExpr || hasCode) return "des sorties qui ont chacune leur « expr » se passent de « expr » et de « code »";
        for (const PinDef& p : b.outputs)
            if (p.repeats) return "une sortie qui se répète prend l'« expr » du bloc (« " + p.id + " »)";
        if (b.isInline || !b.fold.empty() || b.map) return "des sorties qui ont chacune leur « expr » ne vont ni avec « inline », ni avec « fold », ni avec « map »";
    } else if (hasExpr == hasCode) {
        return "un bloc doit définir soit « expr », soit « code »";
    }
    if (hasExpr && b.outputs.size() != 1) return "« expr » exige exactement une sortie";
    if (b.isInline && !hasExpr) return "« inline » exige « expr »";
    if (b.isInline && !b.inputs.empty()) return "un bloc « inline » ne peut pas avoir d'entrée";

    // Groupe répété : les dernières entrées, à la suite ; la première dit combien d'exemplaires. Leurs
    // exemplaires (y2, y3…), comme ceux des sorties qui se répètent, ne prennent le nom d'aucune
    // autre broche ni d'aucun paramètre.
    const std::size_t first = b.fixedInputs();
    for (std::size_t i = 0; i < first; ++i)
        if (b.inputs[i].repeats)
            return "les entrées répétables d'un bloc sont les dernières, à la suite (« " + b.inputs[i].id + " »)";
    for (std::size_t i = first + 1; i < b.inputs.size(); ++i) {
        const Json& r = j["inputs"].items()[i]["repeat"];
        if (!r.isBool())
            return "les entrées d'un groupe répété ont le même nombre d'exemplaires : seule la première le précise (« " + b.inputs[i].id + " »)";
        b.inputs[i].repeatMax = b.inputs[first].repeatMax;
        b.inputs[i].repeatDefault = b.inputs[first].repeatDefault;
    }
    const PinDef* repeated = b.repeated();
    if (b.repeatsOutputs() && !repeated) return "une sortie ne se répète qu'avec un groupe d'entrées répétables";
    if (b.repeatsOutputs() && b.expr.empty()) return "une sortie qui se répète demande « expr », calculée pour chaque exemplaire";
    std::set<std::string> group;
    for (const PinDef& p : b.inputs)
        if (p.repeats) group.insert(p.id);
    for (const PinDef& p : b.outputs)
        if (p.repeats) group.insert(p.id);
    for (const std::string& base : group)
        for (const std::string& other : names)
            if (isRepeatOf(other, base)) return "« " + other + " » serait pris pour un exemplaire de la broche répétée « " + base + " »";
    if (names.count(kPropRepeat)) return "« repeat » est réservé : c'est, sur un nœud, le nombre d'exemplaires d'une entrée répétable";
    for (const PinDef& p : b.inputs) {
        if (!p.chained) continue;
        if (!p.repeats) return "« next » ne vaut que pour une entrée du groupe répété (« " + p.id + " »)";
        if (p.type != Type::I32) return "« next » ne vaut que pour une entrée entière (« " + p.id + " »)";
        if (p.nextPin.empty()) continue;
        const PinDef* step = b.input(p.nextPin);
        if (!step || !step->repeats || step->type != Type::I32)
            return "« next » de « " + p.id + " » : « " + p.nextPin + " » n'est pas une entrée entière du groupe répété";
    }
    // Repli : l'expression s'applique exemplaire après exemplaire, l'entrée « fold » recevant le
    // résultat du précédent ; la sortie a donc le même type qu'elle.
    if (!b.fold.empty()) {
        const PinDef* acc = b.input(b.fold);
        if (!repeated) return "« fold » demande un groupe d'entrées répétables";
        if (!acc || acc->repeats) return "« fold » désigne une entrée hors du groupe répété (« " + b.fold + " »)";
        if (b.expr.empty() || b.outputs.size() != 1 || b.repeatsOutputs())
            return "« fold » demande « expr » et une seule sortie, qui ne se répète pas";
        if (acc->type != b.outputs[0].type) return "« fold » : la sortie a le type de l'entrée « " + b.fold + " »";
    }

    // Élément par élément : une expression qui calcule une valeur simple à partir de valeurs simples,
    // que le générateur applique à chaque élément des tableaux reçus (flrt::map_n). Une entrée est
    // un nombre, un booléen, une chaîne, ou générique (num, any). Une entrée déclarée tableau, d'un type
    // précis, passe telle quelle, la même pour chaque élément (0.26) : la courbe d'« Interpoler ».
    if (b.map) {
        if (b.expr.empty() || b.isInline || b.outputs.size() != 1 || b.repeatsOutputs() || !b.fold.empty())
            return "« map » demande « expr » et une seule sortie, qui ne se répète pas, sans « fold » ni « inline »";
        if (b.inputs.empty()) return "« map » demande au moins une entrée";
        bool simple = false;
        for (const PinDef& p : b.inputs) {
            if (p.type.rank != 0 && (isGeneric(p.type) || p.repeats))
                return "« map » : l'entrée tableau « " + p.id + " » doit avoir un type précis, et ne pas se répéter";
            if (p.chained) return "« map » et « next » ne vont pas ensemble (« " + p.id + " »)";
            if (p.type.rank == 0) simple = true;
        }
        if (!simple) return "« map » demande au moins une entrée qui soit une valeur simple";
        if (b.outputs[0].type.rank != 0) return "« map » : la sortie doit être une valeur simple";
    }

    // Un type générique en sortie doit pouvoir être déduit des entrées.
    // Les broches génériques d'un bloc partagent une seule variable de type : « any » et « any[] »
    // désignent le même T, l'une directement, l'autre comme élément d'un tableau.
    bool genericIn = false;
    Base genericKind = Base::Unknown;
    for (const PinDef& p : b.inputs) {
        if (!isGeneric(p.type)) continue;
        if (genericIn && p.type.base != genericKind) return "les broches génériques d'un bloc doivent toutes être « num » ou toutes « any »";
        genericIn = true;
        genericKind = p.type.base;
    }
    for (const PinDef& p : b.outputs) {
        if (!isGeneric(p.type)) continue;
        if (!genericIn) return "sortie générique « " + p.id + " » sans entrée générique pour en déduire le type";
        if (p.type.base != genericKind) return "les broches génériques d'un bloc doivent toutes être « num » ou toutes « any »";
    }

    // Tous les « $nom » des gabarits doivent désigner une broche, un paramètre, T, ou ICI : l'endroit
    // où se trouve le bloc (« VI « Mesure », bloc n7 »), pour dire d'où vient une erreur qu'il lève.
    // Une entrée répétable s'y écrit « $*nom », la liste de ses exemplaires. « $nom » ne la désigne
    // que si l'expression est calculée exemplaire par exemplaire (sortie répétée, repli) : sinon le
    // gabarit oublierait les autres exemplaires. Chacune doit y figurer.
    const bool perCopy = b.repeatsOutputs() || !b.fold.empty();
    std::set<std::string> cited;
    const auto resolve = [&](const std::string& name, std::string& value) {
        value.clear();
        if (!name.empty() && name[0] == '*') {
            const PinDef* p = b.input(name.substr(1));
            if (!p || !p->repeats) return false;
            cited.insert(p->id);
            return true;
        }
        if (const PinDef* p = b.input(name); p && p->repeats) {
            cited.insert(p->id);
            return perCopy;
        }
        if (const PinDef* p = b.output(name); p && p->repeats) return false;
        return name == "T" || name == "ICI" || names.count(name) != 0;
    };
    const auto templateError = [&](const std::string& unknown) {
        if (const PinDef* p = b.input(unknown); p && p->repeats)
            return "gabarit : l'entrée répétable « " + unknown + " » s'écrit « $*" + unknown + " », la liste de ses exemplaires";
        if (!unknown.empty() && unknown[0] == '*') return "gabarit : « $" + unknown + " » ne désigne pas une entrée répétable du bloc";
        return "gabarit : nom inconnu « $" + unknown + " »";
    };
    std::string unused, unknown;
    if (hasExpr && !expandTemplate(b.expr, resolve, unused, unknown)) return templateError(unknown);
    for (const std::string& line : b.code)
        if (!expandTemplate(line, resolve, unused, unknown)) return templateError(unknown);
    for (const PinDef& p : b.outputs)
        if (!p.expr.empty() && !expandTemplate(p.expr, resolve, unused, unknown)) return templateError(unknown);
    for (const std::string& id : group) {
        if (b.output(id) || cited.count(id)) continue;
        return perCopy ? "gabarit : l'entrée répétable « " + id + " » n'y figure pas (« $" + id + " »)"
                       : "gabarit : l'entrée répétable « " + id + " » n'y figure pas (« $*" + id + " »)";
    }

    b.raw = j;
    b.raw.set("library", library);
    return std::string();
}

// Propriétés et méthodes d'un type de valeur (0.19). Une propriété : une sortie, et son expression ;
// une méthode : ses entrées, ses sorties, une expression (une sortie) ou celle de chaque sortie. « $o »
// désigne la valeur câblée, « $ICI » l'endroit du nœud.
std::string readClass(const Json& j, ClassDef& c)
{
    if (!j.isObject()) return "une classe doit être un objet JSON";
    c.type = parseType(j["type"].asString());
    c.name = j["name"].asString();
    c.noun = j["noun"].asString();
    c.of = j["of"].asString();
    c.category = j["category"].asString("Divers");
    c.group = j["group"].asString();
    if (!isConcrete(c.type) || c.type.rank != 0) return "« type » attend un type de valeur simple (« mat », « c64 »…)";
    if (c.name.empty() || c.noun.empty() || c.of.empty()) return "« name », « noun » et « of » sont obligatoires";
    for (const Json& inc : j["includes"].items()) {
        const std::string s = inc.asString();
        const bool angle = s.size() > 2 && s.front() == '<' && s.back() == '>';
        const bool quoted = s.size() > 2 && s.front() == '"' && s.back() == '"';
        if (!angle && !quoted) return "« includes » attend des en-têtes écrits <ainsi> ou \"ainsi\"";
    }
    const auto member = [&](const Json& m, bool method, MemberDef& out) -> std::string {
        out.id = m["id"].asString();
        out.name = m["name"].asString(out.id);
        out.description = m["description"].asString();
        if (!validIdChars(out.id)) return "identifiant de membre invalide « " + out.id + " »";
        std::set<std::string> names{"o"};
        if (method) {
            std::string err = readPins(m["inputs"], true, out.inputs, names);
            if (err.empty()) err = readPins(m["outputs"], false, out.outputs, names);
            if (!err.empty()) return err + " (« " + out.id + " »)";
            if (out.outputs.empty()) return "la méthode « " + out.id + " » n'a pas de sortie";
        } else {
            PinDef p;
            p.id = out.id;
            p.name = out.name;
            p.type = parseType(m["type"].asString());
            if (!isConcrete(p.type)) return "la propriété « " + out.id + " » a un type inconnu";
            out.outputs.push_back(p);
        }
        for (const PinDef& p : out.inputs)
            if (isGeneric(p.type) || p.repeats || p.chained) return "une entrée de méthode a un type concret, sans exemplaires (« " + p.id + " »)";
        for (const PinDef& p : out.outputs)
            if (isGeneric(p.type) || p.repeats) return "une sortie de membre a un type concret, sans exemplaires (« " + p.id + " »)";
        out.expr = m["expr"].asString();
        std::size_t own = 0;
        for (const PinDef& p : out.outputs) own += p.expr.empty() ? 0 : 1;
        if (own > 0 && (own != out.outputs.size() || !out.expr.empty()))
            return "« " + out.id + " » : une expression pour le membre, ou une pour chacune de ses sorties";
        if (own == 0 && (out.expr.empty() || out.outputs.size() != 1))
            return "« " + out.id + " » : une expression, pour une seule sortie";
        const auto resolve = [&](const std::string& name, std::string& value) {
            value.clear();
            return name == "ICI" || names.count(name) != 0 || (!method && name == "o");
        };
        std::string unused, unknown;
        if (!out.expr.empty() && !expandTemplate(out.expr, resolve, unused, unknown)) return "gabarit : nom inconnu « $" + unknown + " »";
        for (const PinDef& p : out.outputs)
            if (!p.expr.empty() && !expandTemplate(p.expr, resolve, unused, unknown)) return "gabarit : nom inconnu « $" + unknown + " »";
        return std::string();
    };
    std::set<std::string> ids;
    for (const Json& m : j["properties"].items()) {
        MemberDef d;
        const std::string err = member(m, false, d);
        if (!err.empty()) return err;
        if (!ids.insert("p:" + d.id).second) return "propriété « " + d.id + " » décrite deux fois";
        c.properties.push_back(d);
    }
    for (const Json& m : j["methods"].items()) {
        MemberDef d;
        const std::string err = member(m, true, d);
        if (!err.empty()) return err;
        if (!ids.insert("m:" + d.id).second) return "méthode « " + d.id + " » décrite deux fois";
        c.methods.push_back(d);
    }
    if (c.properties.empty() && c.methods.empty()) return "une classe sans propriété ni méthode";
    c.raw = j;
    return std::string();
}

}  // namespace

const MemberDef* ClassDef::property(const std::string& id) const
{
    for (const MemberDef& m : properties)
        if (m.id == id) return &m;
    return nullptr;
}

const MemberDef* ClassDef::method(const std::string& id) const
{
    for (const MemberDef& m : methods)
        if (m.id == id) return &m;
    return nullptr;
}

void BlockLibrary::addFromJson(const Json& doc, const std::string& origin, std::vector<std::string>& errors)
{
    if (!doc.isObject() || !doc["blocks"].isArray()) {
        errors.push_back(origin + " : document de blocs invalide (tableau « blocks » attendu)");
        return;
    }
    const std::string library = doc["library"].asString(origin);
    for (const Json& c : doc["categories"].items()) {
        const std::string name = c.asString();
        if (!name.empty() && std::find(categories_.begin(), categories_.end(), name) == categories_.end())
            categories_.push_back(name);
    }
    for (const Json& j : doc["blocks"].items()) {
        BlockDef b;
        const std::string err = readBlock(j, library, b);
        if (!err.empty()) {
            errors.push_back(origin + " : bloc « " + j["id"].asString("?") + " » ignoré — " + err);
            continue;
        }
        if (index_.count(b.id)) {
            errors.push_back(origin + " : bloc « " + b.id + " » ignoré — identifiant déjà utilisé");
            continue;
        }
        if (std::find(categories_.begin(), categories_.end(), b.category) == categories_.end())
            categories_.push_back(b.category);
        index_[b.id] = blocks_.size();
        blocks_.push_back(std::move(b));
    }
    for (const Json& j : doc["classes"].items()) {
        ClassDef c;
        const std::string err = readClass(j, c);
        if (!err.empty()) {
            errors.push_back(origin + " : classe « " + j["type"].asString("?") + " » ignorée — " + err);
            continue;
        }
        if (findClass(c.type)) {
            errors.push_back(origin + " : classe « " + j["type"].asString("?") + " » ignorée — type déjà décrit");
            continue;
        }
        classes_.push_back(std::move(c));
    }
}

const ClassDef* BlockLibrary::findClass(Type t) const
{
    for (const ClassDef& c : classes_)
        if (c.type == t) return &c;
    return nullptr;
}

const BlockDef* BlockLibrary::find(const std::string& id) const
{
    const auto it = index_.find(id);
    return it == index_.end() ? nullptr : &blocks_[it->second];
}

Json BlockLibrary::toJson() const
{
    Json cats = Json::array();
    for (const std::string& c : categories_) cats.push(c);
    Json arr = Json::array();
    for (const BlockDef& b : blocks_) arr.push(b.raw);
    Json classes = Json::array();
    for (const ClassDef& c : classes_) classes.push(c.raw);
    Json out = Json::object();
    out.set("categories", cats);
    out.set("blocks", arr);
    out.set("classes", classes);
    return out;
}

}  // namespace fl
