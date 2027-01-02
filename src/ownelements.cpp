#include "ownelements.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <set>
#include <system_error>
#include <vector>

#include "ihmrules.h"
#include "model.h"
#include "view.h"

namespace fl {

namespace {

const char* const kFormat = "filaire-element";
const char* const kFolder = ".elements";
constexpr std::size_t kMostElements = 1000;
constexpr std::size_t kMostItems = 500;
constexpr std::size_t kMostValues = 100;
constexpr int kLeastSide = 10;       // ses côtés, en pixels : ceux d'un élément d'une vue
constexpr int kMostSide = 10000;

std::string quoted(const std::string& name) { return "« " + name + " »"; }

// Un texte d'une ligne, sans ses blancs autour.
std::string oneLine(const Json& value, const std::string& what, std::size_t most)
{
    const std::string text = trim(value.asString());
    if (text.size() > most) throw JsonError(what + " : le texte est trop long");
    if (std::any_of(text.begin(), text.end(), [](char c) { return static_cast<unsigned char>(c) < 0x20; })) throw JsonError(what + " : une seule ligne est attendue");
    return text;
}

int side(const Json& value, const char* what)
{
    const double v = value.asNumber(0);
    if (!(v >= kLeastSide && v <= kMostSide)) throw JsonError(std::string(what) + " : de 10 à 10 000 pixels");
    return static_cast<int>(std::lround(v));
}

// Les valeurs de l'élément : ce que ses pièces montrent, sous un nom à chacune.
Json cleanValues(const Json& list, std::set<std::string>& ids)
{
    Json out = Json::array();
    if (list.size() > kMostValues) throw JsonError("plus de " + std::to_string(kMostValues) + " valeurs");
    for (const Json& vj : list.items()) {
        const std::string id = vj["id"].asString();
        if (!isItemName(id)) throw JsonError("une valeur n'a pas de nom qui convienne : " + quoted(id));
        if (!ids.insert(id).second) throw JsonError("deux valeurs portent le nom " + quoted(id));
        Json value = Json::object();
        value.set("id", id);
        const std::string name = oneLine(vj["name"], "valeur " + quoted(id), 200);
        value.set("name", name.empty() ? id : name);
        if (const std::string type = oneLine(vj["type"], "valeur " + quoted(id), 200); !type.empty()) value.set("type", type);
        value.set("role", vj["role"].asString() == "control" ? "control" : "indicator");
        out.push(value);
    }
    return out;
}

// Ses pièces, relues comme les éléments d'une vue. Un élément personnel se pose dans n'importe quel projet : il ne garde ni
// l'écran où il a été composé, ni les VI de rappel de ce projet-là ; et ce qui n'a de sens que dans sa vue — ce qui mène à un
// écran, une fenêtre — n'y entre pas.
Json cleanItems(const Json& list, const std::string& name, const std::set<std::string>& values, int& format)
{
    if (list.size() > kMostItems) throw JsonError("plus de " + std::to_string(kMostItems) + " éléments");
    Json bare = Json::array();
    for (const Json& given : list.items()) {
        const std::string kind = given["kind"].asString();
        if (kind == "nav" || kind == "goto" || kind == "popup") throw JsonError(viewKindName(kind) + " n'a de sens que dans son IHM : un élément à vous n'en contient pas");
        Json item = programItem(given);   // sans ce qui en ferait la pièce d'un autre
        item.remove("screen");
        std::vector<std::string> calls;
        forEachCallback(given, [&](const std::string& key, const std::string&) { calls.push_back(key); });
        for (const std::string& key : calls) item.remove(key);
        if (item.has("var") && !values.count(item["var"].asString())) item.remove("var");
        if (item["more"].isArray()) {
            Json more = Json::array();
            for (const Json& said : item["more"].items())
                if (values.count(said.asString())) more.push(said);
            if (more.size() > 0) item.set("more", more);
            else item.remove("more");
        }
        if (item["rules"].isArray()) {
            Json rules = Json::array();
            for (const Json& rule : item["rules"].items())
                if (values.count(rule["var"].asString())) rules.push(rule);
            if (rules.size() > 0) item.set("rules", rules);
            else item.remove("rules");
        }
        bare.push(item);
    }
    Drawing drawing = readDrawing(bare, quoted(name));
    if (!drawing.problems.empty()) throw JsonError(drawing.problems.front());
    if (drawing.items.size() != list.size()) throw JsonError(drawing.remarks.empty() ? std::string("un de ses éléments ne se lit pas") : drawing.remarks.front());
    format = drawing.format;
    return drawing.items;
}

// Combien d'octets porte ce texte en base64 ; rien s'il n'en est pas.
bool base64Size(const std::string& text, std::uintmax_t& bytes)
{
    if (text.empty() || text.size() % 4 != 0) return false;
    const std::size_t pad = text[text.size() - 1] != '=' ? 0 : text[text.size() - 2] == '=' ? 2 : 1;
    for (std::size_t k = 0; k < text.size() - pad; ++k) {
        const char c = text[k];
        if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '+' || c == '/')) return false;
    }
    bytes = static_cast<std::uintmax_t>(text.size() / 4) * 3 - pad;
    return true;
}

// Ses images, celles que ses décors nomment, leurs règles comprises : les autres ne le suivent pas.
Json cleanImages(const Json& given, const Json& items)
{
    std::set<std::string> used;
    for (const Json& item : items.items())
        for (const std::string& src : picturesOf(item)) used.insert(src);
    Json out = Json::object();
    std::uintmax_t total = 0;
    for (const Json::Member& m : given.members()) {
        if (!used.count(m.first)) continue;
        std::uintmax_t bytes = 0;
        if (!isViewImage(m.first) || !m.second.isString() || !base64Size(m.second.asString(), bytes)) throw JsonError("l'image " + quoted(m.first) + " ne se lit pas");
        total += bytes;
        if (total > kViewBytes) throw JsonError("ses images dépassent " + std::to_string(kViewBytes / 1024 / 1024) + " Mo, ce qu'une IHM peut emporter");
        out.set(m.first, m.second);
    }
    return out;
}

// L'élément tel qu'il s'écrit, d'après ce qu'on en donne ; JsonError dit ce qui n'y va pas.
Json clean(const Json& given, const std::string& name)
{
    if (!given.isObject() || given["format"].asString() != kFormat) throw JsonError("ce n'est pas un élément de Filaire");
    if (given["view"].asInt(0) > kViewFormat) throw JsonError("il a été fait avec une version plus récente de Filaire");
    std::string why;
    if (!isValidName(name, &why)) throw JsonError(quoted(name) + " ne convient pas : " + why);
    std::set<std::string> ids;
    const Json values = cleanValues(given["values"], ids);
    int format = 0;
    const Json items = cleanItems(given["items"], name, ids, format);
    const Json images = cleanImages(given["images"], items);
    Json out = Json::object();
    out.set("format", kFormat);
    out.set("view", format);
    if (const std::string key = given["key"].asString(); isItemName(key)) out.set("key", key);
    out.set("name", name);
    if (const std::string what = oneLine(given["what"], "description", 1000); !what.empty()) out.set("what", what);
    out.set("w", side(given["w"], "largeur"));
    out.set("h", side(given["h"], "hauteur"));
    out.set("values", values);
    out.set("items", items);
    if (!images.members().empty()) out.set("images", images);
    return out;
}

// Son texte : une valeur, une pièce, une image par ligne.
std::string textOf(const Json& element)
{
    std::string s = "{";
    const char* before = "\n  ";
    for (const Json::Member& m : element.members()) {
        s += before + Json::quote(m.first) + ": ";
        before = ",\n  ";
        const char* line = "\n    ";
        if (m.second.isArray() && m.second.size() > 0) {
            s += "[";
            for (const Json& j : m.second.items()) {
                s += line + j.dumpInline();
                line = ",\n    ";
            }
            s += "\n  ]";
        } else if (m.second.isObject()) {
            s += "{";
            for (const Json::Member& j : m.second.members()) {
                s += line + Json::quote(j.first) + ": " + j.second.dumpInline();
                line = ",\n    ";
            }
            s += "\n  }";
        } else {
            s += m.second.dumpInline();
        }
    }
    return s + "\n}\n";
}

// L'élément d'un fichier, dont le nom fait foi, et son empreinte.
Json readElement(const fs::path& file, const std::string& name, std::string& digest)
{
    std::string text;
    if (!readFile(file, text)) throw JsonError("il ne se lit pas");
    digest = contentDigest(text);
    return clean(Json::parse(text), name);
}

Json told(const Json& element, const std::string& digest)
{
    Json out = Json::object();
    out.set("element", element);
    out.set("digest", digest);
    return out;
}

bool sameName(const std::string& a, const std::string& b) { return toLowerAscii(a) == toLowerAscii(b); }

// Le nom, sur le disque, de l'élément qui porte celui-ci, à la casse près ; vide s'il n'y en a pas.
std::string taken(const fs::path& workspace, const std::string& name)
{
    std::error_code ec;
    for (const auto& entry : fs::directory_iterator(ownElementsDir(workspace), ec)) {
        const std::string there = fromPath(entry.path().stem());
        if (fromPath(entry.path().extension()) == ".json" && sameName(there, name)) return there;
    }
    return fs::exists(ownElementFile(workspace, name), ec) ? name : std::string();   // un accent en capitale : Windows n'y voit pas deux noms
}

}  // namespace

fs::path ownElementsDir(const fs::path& workspace) { return workspace / kFolder; }

fs::path ownElementFile(const fs::path& workspace, const std::string& name) { return ownElementsDir(workspace) / toPath(name + ".json"); }

Json ownElements(const fs::path& workspace)
{
    std::vector<std::string> names;
    std::error_code ec;
    for (const auto& entry : fs::directory_iterator(ownElementsDir(workspace), ec)) {
        std::error_code ignored;
        if (entry.is_regular_file(ignored) && fromPath(entry.path().extension()) == ".json") names.push_back(fromPath(entry.path().stem()));
    }
    std::sort(names.begin(), names.end());
    Json list = Json::array();
    Json problems = Json::array();
    for (const std::string& name : names) {
        try {
            std::string digest;
            Json element = readElement(ownElementFile(workspace, name), name, digest);
            if (element.has("images")) {
                Json sizes = Json::object();
                for (const Json::Member& m : element["images"].members()) {
                    std::uintmax_t bytes = 0;
                    base64Size(m.second.asString(), bytes);
                    sizes.set(m.first, static_cast<double>(bytes));
                }
                element.set("images", sizes);
            }
            element.set("digest", digest);
            list.push(element);
        } catch (const JsonError& e) {
            problems.push(quoted(name) + " : " + e.what());
        }
    }
    Json out = Json::object();
    out.set("elements", list);
    out.set("dir", nativePath(ownElementsDir(workspace)));
    out.set("problems", problems);
    return out;
}

Json ownElement(const fs::path& workspace, const std::string& name)
{
    std::error_code ec;
    if (!isValidName(name) || !fs::is_regular_file(ownElementFile(workspace, name), ec)) throw JsonError(quoted(name) + " n'est plus dans vos éléments");
    std::string digest;
    const Json element = readElement(ownElementFile(workspace, name), name, digest);
    return told(element, digest);
}

Json saveOwnElement(const fs::path& workspace, const Json& element, const std::string& was, const std::string& digest, bool& conflict)
{
    conflict = false;
    const std::string name = trim(element["name"].asString());
    const Json kept = clean(element, name);
    const fs::path file = ownElementFile(workspace, name);
    const std::string there = taken(workspace, name);
    if (!there.empty() && (was.empty() || !sameName(was, there))) throw JsonError("vous avez déjà un élément " + quoted(there));
    if (was.empty()) {
        std::size_t count = 0;
        std::error_code ec;
        for (const auto& entry : fs::directory_iterator(ownElementsDir(workspace), ec)) count += entry.path().has_filename() ? 1 : 0;
        if (count >= kMostElements) throw JsonError("vous avez déjà " + std::to_string(kMostElements) + " éléments");
    } else {
        std::string text;
        const std::string old = taken(workspace, was);
        const bool present = !old.empty() && readFile(ownElementFile(workspace, old), text);
        if (!digest.empty() && (!present || contentDigest(text) != digest)) {
            conflict = true;
            throw JsonError(quoted(was) + (present ? " a changé sur le disque depuis son ouverture : un autre programme l'a modifié." : " n'est plus sur le disque."));
        }
        // Un nouveau nom : le fichier le prend, puis reçoit son texte.
        if (present && old != name) {
            std::error_code ec;
            if (!moveFile(ownElementFile(workspace, old), file, ec)) throw JsonError("impossible de renommer " + quoted(old) + " : son fichier est peut-être ouvert ailleurs");
        }
    }
    const std::string text = textOf(kept);
    std::string err;
    if (!writeFile(file, text, &err)) throw JsonError(err);
    return told(kept, contentDigest(text));
}

}  // namespace fl
