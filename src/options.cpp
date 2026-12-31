// options.cpp — voir options.h.
#include "options.h"

#include <algorithm>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <utility>

namespace fl {

namespace {

// --- Ce que chaque clé reçoit ---------------------------------------------------------------------------------------------------

enum class Kind {
    Text,      // un texte d'une ligne
    Name,      // le nom d'un fichier, sans extension
    Path,      // un chemin
    Number,    // un numéro de version
    Flag,      // un booléen
    Choice,    // un texte parmi « allowed »
    Paths,     // une liste de chemins
    Defines,   // une liste de « NOM » et de « NOM=valeur »
    Libs,      // une liste de bibliothèques
    Lines,     // une liste de textes
    Env,       // un objet : des noms, leur valeur
    Group,     // un objet : les options de « inside »
};

struct Shape {
    const char* key;
    Kind kind;
    std::vector<std::string> allowed;            // d'un choix
    const char* strip = "";                      // l'option du compilateur que l'on tape parfois avec la valeur : « -I », « -L »…
    const std::vector<Shape>* inside = nullptr;  // d'un groupe
};

// Les options d'un mode : dans « build » pour les deux, dans « build.debug » ou « build.release » pour un seul.
std::vector<Shape> modeShapes()
{
    return {
        {"warnings", Kind::Choice, {"none", "default", "all", "extra", "strict"}},
        {"werror", Kind::Flag, {}},
        {"optimize", Kind::Choice, {"0", "g", "1", "2", "3", "s", "fast"}},
        {"symbols", Kind::Choice, {"none", "normal", "full"}},
        {"defines", Kind::Defines, {}, "-D"},
        {"includes", Kind::Paths, {}, "-I"},
        {"libdirs", Kind::Paths, {}, "-L"},
        {"libs", Kind::Libs, {}, "-l"},
        {"flags", Kind::Lines, {}},
        {"cflags", Kind::Lines, {}},
        {"cxxflags", Kind::Lines, {}},
        {"ldflags", Kind::Lines, {}},
    };
}

// Tout le manifeste, dans l'ordre où project.json l'écrit : celui de la page des options.
const std::vector<Shape>& rootShapes()
{
    static const std::vector<Shape> version = {
        {"number", Kind::Number, {}}, {"product", Kind::Text, {}}, {"company", Kind::Text, {}}, {"description", Kind::Text, {}}, {"copyright", Kind::Text, {}},
    };
    static const std::vector<Shape> mode = modeShapes();
    static const std::vector<Shape> build = [] {
        std::vector<Shape> all = {
            {"name", Kind::Name, {}},
            {"bits", Kind::Choice, {"32", "64"}},
            {"window", Kind::Flag, {}},
            {"icon", Kind::Path, {}},
            {"version", Kind::Group, {}, "", &version},
            {"copy", Kind::Path, {}},
            {"files", Kind::Paths, {}},
        };
        for (const Shape& s : mode) all.push_back(s);
        all.push_back({"before", Kind::Lines, {}});
        all.push_back({"after", Kind::Lines, {}});
        all.push_back({"debug", Kind::Group, {}, "", &mode});
        all.push_back({"release", Kind::Group, {}, "", &mode});
        return all;
    }();
    static const std::vector<Shape> run = {
        {"program", Kind::Path, {}}, {"args", Kind::Text, {}}, {"dir", Kind::Path, {}}, {"env", Kind::Env, {}}, {"copy", Kind::Flag, {}},
    };
    static const std::vector<Shape> root = {
        {"cstandard", Kind::Choice, {"c89", "c99", "c11", "c17", "c23"}},
        {"build", Kind::Group, {}, "", &build},
        {"run", Kind::Group, {}, "", &run},
    };
    return root;
}

const Shape* shapeOf(const std::vector<Shape>& shapes, const std::string& key)
{
    for (const Shape& s : shapes)
        if (key == s.key) return &s;
    return nullptr;
}

// --- Les valeurs ----------------------------------------------------------------------------------------------------------------

bool oneLine(const std::string& s)
{
    return s.find_first_of("\r\n") == std::string::npos && s.find('\0') == std::string::npos;
}

// Un chemin qui se suffit : « /usr », « C:\banc », « \\serveur\partage », « %BANC%\dll ».
bool standsAlone(const std::string& path)
{
    if (path.empty()) return false;
    if (path[0] == '/' || path[0] == '\\' || path[0] == '%' || path[0] == '$') return true;
    return path.size() >= 2 && path[1] == ':' && ((path[0] >= 'A' && path[0] <= 'Z') || (path[0] >= 'a' && path[0] <= 'z'));
}

// Un chemin tel qu'on l'a tapé, ou collé : l'explorateur de Windows le met entre guillemets. Relatif, il s'écrit avec des
// « / » : le projet passe d'un système à l'autre.
std::string tidyPath(std::string path)
{
    path = trim(path);
    if (path.size() >= 2 && path.front() == '"' && path.back() == '"') path = trim(path.substr(1, path.size() - 2));
    if (!standsAlone(path)) std::replace(path.begin(), path.end(), '\\', '/');
    // « notices/ » est le dossier « notices » ; « / » et « C:\ » gardent leur barre.
    while (path.size() > 1 && (path.back() == '/' || path.back() == '\\') && path[path.size() - 2] != ':') path.pop_back();
    return path;
}

bool nameChar(char c)
{
    return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_' || (c >= '0' && c <= '9');
}

// « NOM », « NOM=valeur », « NOM(x)=valeur ».
bool isDefine(const std::string& s)
{
    std::size_t i = 0;
    while (i < s.size() && nameChar(s[i])) ++i;
    if (i == 0 || (s[0] >= '0' && s[0] <= '9')) return false;
    if (i < s.size() && s[i] == '(') {
        i = s.find(')', i);
        if (i == std::string::npos) return false;
        ++i;
    }
    return i == s.size() || s[i] == '=';
}

// Une liste : un texte par entrée ; une entrée vide s'écarte, une entrée déjà là aussi, sauf parmi des options et des
// étapes, dont l'ordre compte et où l'une peut revenir.
bool tidyList(const Shape& shape, const Json& in, Json& out, std::string& err)
{
    if (!in.isArray()) {
        err = "une liste de textes est attendue";
        return false;
    }
    Json list = Json::array();
    std::vector<std::string> seen;
    const std::string strip = shape.strip;
    for (const Json& entry : in.items()) {
        if (!entry.isString() || !oneLine(entry.asString())) {
            err = "chaque entrée de la liste est un texte d'une ligne";
            return false;
        }
        std::string s = trim(entry.asString());
        if (!strip.empty() && startsWith(s, strip)) s = trim(s.substr(strip.size()));
        if (shape.kind == Kind::Paths || (shape.kind == Kind::Libs && s.find_first_of("/\\") != std::string::npos)) s = tidyPath(s);
        if (s.empty()) continue;
        if (shape.kind == Kind::Defines && !isDefine(s)) {
            err = "« " + s + " » : une macro s'écrit NOM, ou NOM=valeur";
            return false;
        }
        if (shape.kind != Kind::Lines && std::find(seen.begin(), seen.end(), s) != seen.end()) continue;
        seen.push_back(s);
        list.push(Json(s));
    }
    if (list.size() > 0) out = list;
    return true;
}

bool tidyEnv(const Json& in, Json& out, std::string& err)
{
    if (!in.isObject()) {
        err = "des noms de variables et leur valeur sont attendus";
        return false;
    }
    Json env = Json::object();
    for (const Json::Member& m : in.members()) {
        const std::string name = trim(m.first);
        if (name.empty()) continue;
        if (name.find('=') != std::string::npos || !oneLine(name) || !m.second.isString() || !oneLine(m.second.asString())) {
            err = "« " + name + " » : une variable a un nom sans « = », et un texte d'une ligne pour valeur";
            return false;
        }
        env.set(name, m.second.asString());
    }
    if (!env.members().empty()) out = env;
    return true;
}

// Une valeur remise en forme ; out reste nul si elle est vide. Faux, et pourquoi, si elle ne va pas.
bool tidy(const Shape& shape, const Json& in, Json& out, std::string& err)
{
    out = Json();
    if (in.isNull()) return true;
    if (shape.kind == Kind::Flag) {
        if (!in.isBool()) {
            err = "oui ou non est attendu (true, false)";
            return false;
        }
        out = in;
        return true;
    }
    if (shape.kind == Kind::Env) return tidyEnv(in, out, err);
    if (shape.kind == Kind::Paths || shape.kind == Kind::Defines || shape.kind == Kind::Libs || shape.kind == Kind::Lines) return tidyList(shape, in, out, err);
    // Un choix qui est un nombre, écrit à la main sans guillemets : « "bits": 32 ».
    if (shape.kind == Kind::Choice && in.isNumber()) return tidy(shape, Json(std::to_string(in.asInt())), out, err);
    if (!in.isString() || !oneLine(in.asString())) {
        err = "un texte d'une ligne est attendu";
        return false;
    }
    const std::string s = shape.kind == Kind::Path ? tidyPath(in.asString()) : trim(in.asString());
    if (s.empty()) return true;
    if (shape.kind == Kind::Name && !isOutputName(s, &err)) return false;
    int numbers[4];
    if (shape.kind == Kind::Number && !parseVersion(s, numbers)) {
        err = "un à quatre nombres séparés par des points sont attendus : 1.2.0";
        return false;
    }
    if (shape.kind == Kind::Choice && std::find(shape.allowed.begin(), shape.allowed.end(), s) == shape.allowed.end()) {
        err = "« " + s + " » n'est pas un choix connu (" + join(shape.allowed, ", ") + ")";
        return false;
    }
    out = Json(s);
    return true;
}

// Ce qui vaut d'office ne s'écrit pas. Dans un seul mode, tout s'écrit : « non » y contredit le « oui » des deux.
bool isDefault(const std::string& where, const std::string& key, const Json& value)
{
    if (value.isNull()) return true;
    if (where == "build.debug" || where == "build.release") return false;
    if (key == "cstandard") return value.asString() == "c11";
    if (key == "warnings") return value.asString() == "default";
    return (key == "werror" || key == "copy") && value.isBool() && !value.asBool();
}

// --- Lire et changer un manifeste --------------------------------------------------------------------------------------------------

using Say = std::function<void(const std::string&)>;

// Un objet remis en forme : ses options connues, dans l'ordre des formes, sans ce qui vaut d'office. Le reste s'écarte, et
// say le dit ; sauf ce que l'on garde tel quel (keep : au changement d'une option, ce que cette version ne connaît pas reste).
Json tidyObject(const Json& in, const std::vector<Shape>& shapes, const std::string& where, const Say& say, bool keep)
{
    Json out = Json::object();
    const auto named = [&](const std::string& key) { return "« " + (where.empty() ? std::string() : where + ".") + key + " »"; };
    for (const Shape& shape : shapes) {
        if (!in.has(shape.key)) continue;
        const Json& value = in[shape.key];
        if (shape.kind == Kind::Group) {
            if (!value.isObject()) {
                if (say) say(named(shape.key) + " : un objet est attendu ; rien n'y est lu");
                if (keep) out.set(shape.key, value);
                continue;
            }
            const Json inside = tidyObject(value, *shape.inside, (where.empty() ? std::string() : where + ".") + shape.key, say, keep);
            if (!inside.members().empty()) out.set(shape.key, inside);
            continue;
        }
        Json tidied;
        std::string err;
        if (!tidy(shape, value, tidied, err)) {
            if (say) say(named(shape.key) + " : " + err);
            if (keep) out.set(shape.key, value);
        } else if (!isDefault(where, shape.key, tidied)) {
            out.set(shape.key, tidied);
        }
    }
    if (where.empty()) return out;   // les autres clés de project.json ne sont pas des options
    for (const Json::Member& m : in.members()) {
        if (shapeOf(shapes, m.first)) continue;
        if (say) say(named(m.first) + " n'est pas une option connue : elle est ignorée");
        if (keep) out.set(m.first, m.second);
    }
    return out;
}

std::vector<std::string> texts(const Json& list)
{
    std::vector<std::string> out;
    for (const Json& e : list.items()) out.push_back(e.asString());
    return out;
}

CompileOptions compileOptions(const Json& j)
{
    CompileOptions o;
    o.warnings = j["warnings"].asString();
    if (j.has("werror")) o.werror = j["werror"].asBool();
    o.optimize = j["optimize"].asString();
    o.symbols = j["symbols"].asString();
    o.defines = texts(j["defines"]);
    o.includes = texts(j["includes"]);
    o.libdirs = texts(j["libdirs"]);
    o.libs = texts(j["libs"]);
    o.flags = texts(j["flags"]);
    o.cflags = texts(j["cflags"]);
    o.cxxflags = texts(j["cxxflags"]);
    o.ldflags = texts(j["ldflags"]);
    return o;
}

}  // namespace

CompileOptions ProjectOptions::forMode(bool debugMode) const
{
    CompileOptions o = both;
    const CompileOptions& own = debugMode ? debug : release;
    if (!own.warnings.empty()) o.warnings = own.warnings;
    if (own.werror) o.werror = own.werror;
    if (!own.optimize.empty()) o.optimize = own.optimize;
    if (!own.symbols.empty()) o.symbols = own.symbols;
    const auto add = [](std::vector<std::string>& to, const std::vector<std::string>& from) { to.insert(to.end(), from.begin(), from.end()); };
    add(o.defines, own.defines);
    add(o.includes, own.includes);
    add(o.libdirs, own.libdirs);
    add(o.libs, own.libs);
    add(o.flags, own.flags);
    add(o.cflags, own.cflags);
    add(o.cxxflags, own.cxxflags);
    add(o.ldflags, own.ldflags);
    return o;
}

bool isCppStandard(const std::string& standard, bool text)
{
    if (standard == "c++17" || standard == "c++20" || standard == "c++23") return true;
    return text && (standard == "c++11" || standard == "c++14");
}

int standardYear(const std::string& standard)
{
    const std::size_t digits = standard.find_first_of("0123456789");
    return digits == std::string::npos ? 0 : std::atoi(standard.c_str() + digits);
}

ProjectOptions readOptions(const Json& manifest, std::vector<std::string>& warnings)
{
    ProjectOptions o;
    o.json = tidyObject(manifest, rootShapes(), "", [&warnings](const std::string& what) { warnings.push_back("project.json : " + what); }, false);
    o.cstandard = o.json["cstandard"].asString("c11");
    const Json& build = o.json["build"];
    o.name = build["name"].asString();
    o.bits = build["bits"].asString();
    if (build.has("window")) o.window = build["window"].asBool();
    o.icon = build["icon"].asString();
    const Json& version = build["version"];
    o.version.number = version["number"].asString();
    o.version.product = version["product"].asString();
    o.version.company = version["company"].asString();
    o.version.description = version["description"].asString();
    o.version.copyright = version["copyright"].asString();
    o.copy = build["copy"].asString();
    o.files = texts(build["files"]);
    o.before = texts(build["before"]);
    o.after = texts(build["after"]);
    o.both = compileOptions(build);
    o.debug = compileOptions(build["debug"]);
    o.release = compileOptions(build["release"]);
    const Json& run = o.json["run"];
    o.program = run["program"].asString();
    o.args = run["args"].asString();
    o.dir = run["dir"].asString();
    for (const Json::Member& m : run["env"].members()) o.env.emplace_back(m.first, m.second.asString());
    o.besideProgram = run["copy"].asBool();
    return o;
}

bool setOption(Json& manifest, const std::string& key, const Json& value, std::string& err)
{
    const std::vector<std::string> path = split(key, '.');
    const std::vector<Shape>* shapes = &rootShapes();
    const Shape* shape = nullptr;
    for (std::size_t i = 0; i < path.size(); ++i) {
        shape = shapes ? shapeOf(*shapes, path[i]) : nullptr;
        if (!shape || (shape->kind == Kind::Group) != (i + 1 < path.size())) {
            err = "Option inconnue : « " + key + " ».";
            return false;
        }
        shapes = shape->inside;
    }
    Json tidied;
    std::string why;
    if (!tidy(*shape, value, tidied, why)) {
        err = "Option « " + key + " » : " + why + ".";
        return false;
    }
    // L'objet de chaque étage, changé du plus profond au premier.
    std::vector<Json> levels = {manifest};
    for (std::size_t i = 0; i + 1 < path.size(); ++i) {
        const Json inside = levels.back()[path[i]];   // une copie : la liste va grandir
        levels.push_back(inside.isObject() ? inside : Json::object());
    }
    for (std::size_t i = path.size(); i-- > 0;) {
        const bool leaf = i + 1 == path.size();
        const Json inside = leaf ? tidied : levels[i + 1];
        if (inside.isNull() || (!leaf && inside.members().empty())) levels[i].remove(path[i]);
        else levels[i].set(path[i], inside);
    }
    // project.json garde l'ordre de la page des options, et ce que cette version n'y connaît pas.
    const Json ordered = tidyObject(levels.front(), rootShapes(), "", nullptr, true);
    manifest = levels.front();
    for (const Shape& s : rootShapes()) {
        manifest.remove(s.key);
        if (ordered.has(s.key)) manifest.set(s.key, ordered[s.key]);
    }
    return true;
}

bool hasOptions(const Json& manifest)
{
    for (const Shape& s : rootShapes())
        if (manifest.has(s.key)) return true;
    const std::string standard = manifest["standard"].asString();
    return !standard.empty() && standard != "c++17" && standard != "c++20";
}

// --- Les textes des options -----------------------------------------------------------------------------------------------------

std::vector<std::string> splitArguments(const std::string& line)
{
    std::vector<std::string> out;
    std::string word;
    bool open = false;   // un argument est commencé, vide peut-être : ""
    for (std::size_t i = 0; i < line.size(); ++i) {
        const char c = line[i];
        if (c == ' ' || c == '\t') {
            if (open) out.push_back(word);
            word.clear();
            open = false;
            continue;
        }
        const std::size_t close = c == '"' || c == '\'' ? line.find(c, i + 1) : std::string::npos;
        // Une apostrophe ne garde les espaces qu'au début d'un argument, ou après « = » : « --titre=l'eau » reste entier.
        if (close != std::string::npos && (c == '"' || !open || word.empty() || word.back() == '=')) {
            word += line.substr(i + 1, close - i - 1);
            i = close;
        } else {
            word += c;
        }
        open = true;
    }
    if (open) out.push_back(word);
    return out;
}

namespace {

// Chaque %NOM% et chaque ${NOM} d'un texte, remplacé par ce que rend change(son nom, ce qui est écrit).
std::string eachVariable(const std::string& text, const std::function<std::string(const std::string&, const std::string&)>& change)
{
    std::string out;
    for (std::size_t i = 0; i < text.size(); ++i) {
        const bool percent = text[i] == '%';
        const bool dollar = text[i] == '$' && i + 1 < text.size() && text[i + 1] == '{';
        const std::size_t from = i + (dollar ? 2 : 1);
        std::size_t to = from;
        while ((percent || dollar) && to < text.size() && nameChar(text[to])) ++to;
        if (to == from || to >= text.size() || text[to] != (dollar ? '}' : '%')) {
            out += text[i];
            continue;
        }
        out += change(text.substr(from, to - from), text.substr(i, to + 1 - i));
        i = to;
    }
    return out;
}

// La valeur d'une variable : celle de more, sinon celle de l'environnement. Faux si elle n'existe pas.
bool valueOf(const std::string& name, const Variables& more, std::string& value)
{
    for (const auto& v : more)
        if (v.first == name) {
            value = v.second;
            return true;
        }
    value = getEnv(name);
    return !value.empty();
}

}  // namespace

std::string expandVariables(const std::string& text, const Variables& more, std::vector<std::string>* missing)
{
    return eachVariable(text, [&](const std::string& name, const std::string& written) {
        std::string value;
        if (valueOf(name, more, value)) return value;
        if (missing && std::find(missing->begin(), missing->end(), name) == missing->end()) missing->push_back(name);
        return written;
    });
}

std::string shellVariables(const std::string& line, const Variables& more)
{
    return eachVariable(line, [&](const std::string& name, const std::string& written) {
        std::string value;
        if (!valueOf(name, more, value)) return written;   // « date +%Y%m%d »
#if FL_WINDOWS
        return "%" + name + "%";
#else
        return "${" + name + "}";
#endif
    });
}

fs::path optionPath(const fs::path& projectDir, const std::string& text)
{
    const fs::path path = toPath(text);
    return (path.is_absolute() || path.has_root_directory() ? path : projectDir / path).lexically_normal();
}

std::string buildPath(const std::string& text)
{
    const fs::path path = toPath(text);
    return fromPath((path.is_absolute() || path.has_root_directory() ? path : fs::path("..") / path).lexically_normal());
}

bool isOutputName(const std::string& name, std::string* why)
{
    const auto fail = [&](const char* message) {
        if (why) *why = message;
        return false;
    };
    if (name.size() > 80) return fail("le nom est trop long");
    for (const char c : name)
        if (!nameChar(c) && c != '-' && c != '.' && c != '+') return fail("des lettres sans accent, des chiffres, « _ », « - » et « . » seulement");
    if (name.empty() || !(nameChar(name[0]))) return fail("le nom commence par une lettre, un chiffre ou « _ »");
    for (const char* extension : {".exe", ".dll", ".lib", ".a", ".so"})
        if (endsWith(toLowerAscii(name), extension)) return fail("le nom se donne sans son extension : Filaire l'ajoute");
    return isValidName(name, why);
}

bool parseVersion(const std::string& text, int numbers[4])
{
    const std::vector<std::string> parts = split(text, '.');
    if (parts.empty() || parts.size() > 4) return false;
    for (int k = 0; k < 4; ++k) numbers[k] = 0;
    for (std::size_t k = 0; k < parts.size(); ++k) {
        const std::string& p = parts[k];
        if (p.empty() || p.size() > 5 || p.find_first_not_of("0123456789") != std::string::npos) return false;
        numbers[k] = std::atoi(p.c_str());
        if (numbers[k] > 65535) return false;
    }
    return true;
}

namespace {

// Un texte UTF-8 en littéral large d'un fichier de ressources : L"Mesur\x00e9\x0065". windres lit tous les chiffres
// hexadécimaux qui suivent « \x », rc quatre au plus : un caractère qui en serait un s'écrit de même après un autre.
std::string wideLiteral(const std::string& utf8)
{
    std::string out = "L\"";
    bool hex = false;
    for (std::size_t i = 0; i < utf8.size();) {
        const unsigned char c = static_cast<unsigned char>(utf8[i]);
        unsigned long code = c;
        std::size_t length = 1;
        if (c >= 0xF0) length = 4, code = c & 0x07UL;
        else if (c >= 0xE0) length = 3, code = c & 0x0FUL;
        else if (c >= 0xC0) length = 2, code = c & 0x1FUL;
        for (std::size_t k = 1; k < length && i + k < utf8.size(); ++k) code = (code << 6) | (static_cast<unsigned char>(utf8[i + k]) & 0x3FUL);
        i += length;
        const bool digit = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
        if (length == 1 && !(hex && digit)) {
            hex = false;
            if (c == '"') out += "\"\"";
            else if (c == '\\') out += "\\\\";
            else out += static_cast<char>(c);
            continue;
        }
        const auto unit = [&out](unsigned long value) {
            char text[16];
            std::snprintf(text, sizeof text, "\\x%04lx", value);
            out += text;
        };
        if (code > 0xFFFF) {
            unit(0xD800 + ((code - 0x10000) >> 10));
            unit(0xDC00 + ((code - 0x10000) & 0x3FF));
        } else {
            unit(code);
        }
        hex = true;
    }
    return out + "\"";
}

}  // namespace

bool hasResources(const ProjectOptions& options)
{
    return !options.icon.empty() || !options.version.empty();
}

bool toIcon(std::string& data, std::string& why)
{
    if (data.size() > 22 && data.compare(0, 4, std::string("\0\0\1\0", 4)) == 0) return true;
    if (data.size() < 24 || data.compare(0, 8, "\x89PNG\r\n\x1a\n") != 0) {
        why = "n'est ni une icône (.ico) ni une image PNG";
        return false;
    }
    // Une image PNG va telle quelle dans une icône : un répertoire d'une entrée, puis elle. Sa taille est dans son en-tête.
    const auto side = [&data](std::size_t at) {
        unsigned long n = 0;
        for (std::size_t k = 0; k < 4; ++k) n = (n << 8) | static_cast<unsigned char>(data[at + k]);
        return n;
    };
    const unsigned long w = side(16), h = side(20);
    if (w == 0 || h == 0 || w > 256 || h > 256) {
        why = "fait " + std::to_string(w) + " × " + std::to_string(h) + " points : une icône en a 256 de côté au plus";
        return false;
    }
    std::string head("\0\0\1\0\1\0", 6);
    head += static_cast<char>(w & 0xFF);   // 256 s'écrit 0
    head += static_cast<char>(h & 0xFF);
    head += std::string("\0\0\1\0\x20\0", 6);
    for (const std::size_t n : {data.size(), std::size_t{22}})
        for (int shift = 0; shift < 32; shift += 8) head += static_cast<char>((n >> shift) & 0xFF);
    data = head + data;
    return true;
}

std::string resourceScript(const ProjectOptions& options, const std::string& file, bool dll, const std::string& icon)
{
    std::string s = "// Les ressources de " + file + ", pour Windows : son icône, et ce que montrent ses propriétés (onglet « Détails »).\n";
    s += "// Compilé par windres, ou par rc avec MSVC.\n";
    if (!icon.empty()) s += "1 ICON \"" + icon + "\"\n";
    if (options.version.empty()) return s;
    int n[4] = {0, 0, 0, 0};
    if (!options.version.number.empty()) parseVersion(options.version.number, n);
    std::string commas, points;
    for (int k = 0; k < 4; ++k) {
        commas += (k ? "," : "") + std::to_string(n[k]);
        points += (k ? "." : "") + std::to_string(n[k]);
    }
    s += "\n1 VERSIONINFO\nFILEVERSION " + commas + "\nPRODUCTVERSION " + commas + "\n";
    s += "FILEFLAGSMASK 0x3fL\nFILEFLAGS 0x0L\nFILEOS 0x40004L\nFILETYPE " + std::string(dll ? "0x2L" : "0x1L") + "\nFILESUBTYPE 0x0L\n";
    s += "BEGIN\n  BLOCK \"StringFileInfo\"\n  BEGIN\n    BLOCK \"040c04b0\"\n    BEGIN\n";
    const auto value = [&s](const char* key, const std::string& text) {
        if (!text.empty()) s += std::string("      VALUE \"") + key + "\", " + wideLiteral(text) + "\n";
    };
    value("CompanyName", options.version.company);
    value("FileDescription", options.version.description);
    value("FileVersion", options.version.number.empty() ? points : options.version.number);
    value("LegalCopyright", options.version.copyright);
    value("OriginalFilename", file);
    value("ProductName", options.version.product);
    value("ProductVersion", options.version.number.empty() ? points : options.version.number);
    s += "    END\n  END\n  BLOCK \"VarFileInfo\"\n  BEGIN\n    VALUE \"Translation\", 0x40c, 1200\n  END\nEND\n";
    return s;
}

}  // namespace fl
