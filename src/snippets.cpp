#include "snippets.h"

#include <algorithm>
#include <system_error>
#include <vector>

#include "workspace.h"

namespace fl {

namespace {

const char* const kFormat = "filaire-snippets";
constexpr std::size_t kMostSnippets = 2000;
constexpr std::size_t kLongestCode = 512 * 1024;

fs::path storeFile()
{
    const fs::path config = userConfigPath();
    return config.empty() ? config : config.parent_path() / "extraits.json";
}

std::string trimmed(const std::string& text)
{
    const std::size_t a = text.find_first_not_of(" \t\r\n");
    return a == std::string::npos ? std::string() : text.substr(a, text.find_last_not_of(" \t\r\n") - a + 1);
}

Json emptyStore()
{
    Json store = Json::object();
    store.set("format", kFormat);
    store.set("snippets", Json::array());
    store.set("values", Json::object());
    return store;
}

// Le contenu du fichier ; vide s'il n'existe pas encore.
Json readStore()
{
    const fs::path file = storeFile();
    std::error_code ec;
    if (file.empty() || !fs::exists(file, ec)) return emptyStore();
    const std::string named = "« " + nativePath(file) + " » ";
    std::string text;
    if (!readFile(file, text)) throw JsonError(named + "ne se lit pas");
    Json store;
    try {
        store = Json::parse(text);
    } catch (const JsonError& e) {
        throw JsonError(named + "ne se lit pas : " + e.what());
    }
    if (!store.isObject() || store["format"].asString() != kFormat || !store["snippets"].isArray()) throw JsonError(named + "n'est pas un fichier d'extraits");
    for (const Json& s : store["snippets"].items())
        if (!s.isObject() || trimmed(s["name"].asString()).empty() || !s["code"].isString()) throw JsonError(named + "a un extrait sans nom ou sans code");
    if (!store["values"].isObject()) store.set("values", Json::object());
    return store;
}

void writeStore(const Json& store)
{
    const fs::path file = storeFile();
    if (file.empty()) throw JsonError("aucun dossier où garder vos extraits");
    std::string err;
    if (!writeFile(file, store.dump(2) + "\n", &err)) throw JsonError(err);
}

// Un texte d'une ligne, sans ses blancs autour.
std::string oneLine(const Json& value, const char* what, std::size_t most)
{
    const std::string text = trimmed(value.asString());
    if (text.size() > most) throw JsonError(std::string(what) + " trop long");
    if (std::any_of(text.begin(), text.end(), [](char c) { return static_cast<unsigned char>(c) < 0x20; })) throw JsonError(std::string(what) + " : une seule ligne");
    return text;
}

}  // namespace

Json snippetStore()
{
    Json out = Json::object();
    Json store = emptyStore();
    try {
        store = readStore();
    } catch (const JsonError& e) {
        out.set("error", std::string(e.what()));
    }
    out.set("snippets", store["snippets"]);
    out.set("values", store["values"]);
    out.set("file", nativePath(storeFile()));
    return out;
}

void saveSnippet(const Json& snippet, const std::string& was)
{
    Json kept = Json::object();
    const std::string name = oneLine(snippet["name"], "nom", 200);
    const std::string code = snippet["code"].asString();
    if (name.empty()) throw JsonError("un extrait a un nom");
    if (trimmed(code).empty()) throw JsonError("un extrait a du code");
    if (code.size() > kLongestCode) throw JsonError("cet extrait est trop long : 512 Ko au plus");
    kept.set("name", name);
    kept.set("what", oneLine(snippet["what"], "description", 1000));
    kept.set("code", code);

    Json store = readStore();
    Json list = store["snippets"];
    std::vector<Json>& items = list.items();
    Json* old = nullptr;
    for (Json& s : items) {
        if (!was.empty() && s["name"].asString() == was) old = &s;
        else if (toLowerAscii(s["name"].asString()) == toLowerAscii(name)) throw JsonError("vous avez déjà un extrait « " + s["name"].asString() + " »");
    }
    if (!was.empty() && !old) throw JsonError("« " + was + " » n'est plus dans vos extraits");
    if (old) *old = kept;
    else if (items.size() >= kMostSnippets) throw JsonError("vous avez déjà " + std::to_string(kMostSnippets) + " extraits");
    else list.push(kept);
    store.set("snippets", list);
    writeStore(store);
}

void deleteSnippet(const std::string& name)
{
    Json store = readStore();
    Json list = store["snippets"];
    std::vector<Json>& items = list.items();
    const auto it = std::find_if(items.begin(), items.end(), [&](const Json& s) { return s["name"].asString() == name; });
    if (it == items.end()) throw JsonError("« " + name + " » n'est plus dans vos extraits");
    items.erase(it);
    store.set("snippets", list);
    writeStore(store);
}

void keepSnippetValues(const Json& values)
{
    if (!values.isObject()) throw JsonError("valeurs incorrectes (objet attendu)");
    Json store = readStore();
    Json kept = Json::object();
    for (const Json::Member& m : store["values"].members())
        if (!values.has(m.first)) kept.set(m.first, m.second);
    for (const Json::Member& m : values.members()) {
        const std::string text = m.second.asString();
        if (m.first.empty() || m.first.size() > 80 || text.size() > 4000) throw JsonError("valeur « " + m.first.substr(0, 80) + " » trop longue");
        if (!trimmed(text).empty()) kept.set(m.first, text);
    }
    if (kept.dump() == store["values"].dump()) return;
    store.set("values", kept);
    writeStore(store);
}

}  // namespace fl
