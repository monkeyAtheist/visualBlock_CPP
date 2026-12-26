#include "instruments.h"

#include <cmath>
#include <initializer_list>
#include <set>
#include <system_error>

#include "resources.h"

namespace fl {

namespace {

const char* const kProfileFormat = "filaire-instrument-profile";
const char* const kUserLibrary = ".instruments.json";   // dans le workspace

[[noreturn]] void refuse(const std::string& where, const std::string& why)
{
    throw JsonError(where + " : " + why);
}

bool isOneOf(const Json& v, std::initializer_list<const char*> options)
{
    if (!v.isString()) return false;
    for (const char* option : options)
        if (v.asString() == option) return true;
    return false;
}

bool isWholeNumber(const Json& v) { return v.isNumber() && std::isfinite(v.asNumber()) && std::floor(v.asNumber()) == v.asNumber(); }

// Un champ texte présent et non vide.
void requireText(const Json& object, const char* key, const std::string& where)
{
    if (!object[key].isString() || object[key].asString().empty()) refuse(where, std::string("champ « ") + key + " » manquant ou vide");
}

// L'identifiant d'un profil : minuscules, chiffres, « . », « _ », « - » (feeltech.fy6900).
bool isProfileId(const std::string& id)
{
    if (id.empty() || id.size() > 128) return false;
    for (const char c : id)
        if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-')) return false;
    return true;
}

// Le nom d'un paramètre de commande : un identifiant à la C (freq, channel_1).
bool isParameterName(const std::string& name)
{
    if (name.empty() || (name[0] >= '0' && name[0] <= '9')) return false;
    for (const char c : name)
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_')) return false;
    return true;
}

void validateParameter(const Json& p, const std::string& where, std::set<std::string>& names)
{
    if (!p.isObject()) refuse(where, "paramètre incorrect (objet attendu)");
    requireText(p, "name", where);
    requireText(p, "type", where);
    const std::string name = p["name"].asString();
    const std::string at = where + ", paramètre « " + name + " »";
    if (!isParameterName(name)) refuse(at, "nom incorrect (lettres, chiffres et _, sans chiffre en tête)");
    if (!names.insert(name).second) refuse(at, "déclaré deux fois");
    if (!isOneOf(p["type"], {"number", "integer", "string", "enum", "boolean"}))
        refuse(at, "type inconnu (number, integer, string, enum ou boolean)");
    if (p.has("values")) {
        if (!p["values"].isArray() || p["values"].size() == 0) refuse(at, "« values » doit être une liste non vide");
        for (const Json& v : p["values"].items())
            if (!v.isString() && !v.isNumber() && !v.isBool()) refuse(at, "une valeur de « values » n'est ni un texte, ni un nombre, ni un booléen");
    } else if (p["type"].asString() == "enum") {
        refuse(at, "une énumération doit donner ses valeurs (« values »)");
    }
    if (p.has("min") && !p["min"].isNumber()) refuse(at, "« min » doit être un nombre");
    if (p.has("max") && !p["max"].isNumber()) refuse(at, "« max » doit être un nombre");
    if (p.has("min") && p.has("max") && p["min"].asNumber() > p["max"].asNumber()) refuse(at, "« min » dépasse « max »");
    if (p.has("pattern") && !p["pattern"].isString()) refuse(at, "« pattern » doit être un texte");
    if (p.has("format") && p["format"].asString() != "zero_pad_14") refuse(at, "format inconnu (seul « zero_pad_14 » existe)");
}

void validateCommand(const Json& c, const std::string& profileWhere, std::set<std::string>& ids)
{
    if (!c.isObject()) refuse(profileWhere, "commande incorrecte (objet attendu)");
    requireText(c, "id", profileWhere + ", une commande");
    const std::string id = c["id"].asString();
    const std::string where = profileWhere + ", commande « " + id + " »";
    if (!ids.insert(id).second) refuse(where, "identifiant déjà pris par une autre commande");
    for (const char* key : {"category", "label", "template", "source"}) requireText(c, key, where);
    if (!isOneOf(c["operation"], {"write", "query"})) refuse(where, "« operation » : write ou query");
    if (!isOneOf(c["effect"], {"read", "state_change"})) refuse(where, "« effect » : read ou state_change");
    if (!isOneOf(c["verification"], {"generic", "documented", "candidate", "tested"}))
        refuse(where, "« verification » : generic, documented, candidate ou tested");
    if (!c["allowExecution"].isBool()) refuse(where, "« allowExecution » : true ou false");
    // Une commande générique ou à vérifier ne se déclare pas sûre : elle peut ne pas exister sur
    // l'instrument, ou y faire autre chose.
    if (isOneOf(c["verification"], {"generic", "candidate"}) && c["allowExecution"].asBool())
        refuse(where, "une commande générique ou à vérifier ne peut pas être déclarée exécutable");
    const Json& response = c["response"];
    if (!response.isObject() || !isOneOf(response["mode"], {"none", "ack", "data"})) refuse(where, "« response.mode » : none, ack ou data");
    if (response.has("type") && !isOneOf(response["type"], {"string", "number", "integer", "bytes", "boolean"}))
        refuse(where, "« response.type » : string, number, integer, bytes ou boolean");
    if (!c["parameters"].isArray()) refuse(where, "« parameters » doit être une liste (vide s'il n'y en a pas)");
    std::set<std::string> declared;
    for (const Json& p : c["parameters"].items()) validateParameter(p, where, declared);
    // Le modèle de la commande : chaque {nom} est un paramètre déclaré, et chaque paramètre y figure.
    const std::string text = c["template"].asString();
    std::set<std::string> used;
    for (std::size_t i = 0; i < text.size(); ++i) {
        if (text[i] == '}') refuse(where, "accolade fermante sans ouvrante dans le modèle");
        if (text[i] != '{') continue;
        const std::size_t end = text.find('}', i + 1);
        if (end == std::string::npos) refuse(where, "accolade non fermée dans le modèle");
        const std::string name = text.substr(i + 1, end - i - 1);
        if (!declared.count(name)) refuse(where, "le modèle cite {" + name + "}, qui n'est pas un paramètre déclaré");
        used.insert(name);
        i = end;
    }
    for (const std::string& name : declared)
        if (!used.count(name)) refuse(where, "le paramètre « " + name + " » n'apparaît pas dans le modèle");
}

// Les profils intégrés, dans l'ordre de leurs fichiers.
Json builtinProfiles()
{
    Json out = Json::array();
    for (const std::string& path : listResources("resources/instruments/")) {
        if (!endsWith(path, ".json") || endsWith(path, ".schema.json")) continue;
        std::string text;
        if (!loadResource(path, text)) throw JsonError("profil intégré illisible : " + path);
        Json profile = Json::parse(text);
        validateInstrumentProfile(profile);
        out.push(std::move(profile));
    }
    return out;
}

fs::path userLibrary(const fs::path& workspace) { return workspace / kUserLibrary; }

// Les profils de l'utilisateur ; aucun si le fichier n'existe pas encore.
Json userProfiles(const fs::path& workspace)
{
    const fs::path path = userLibrary(workspace);
    std::error_code ec;
    if (!fs::exists(path, ec)) return Json::array();
    std::string text;
    if (!readFile(path, text)) throw JsonError("bibliothèque d'instruments illisible : " + nativePath(path));
    Json profiles = Json::parse(text);
    if (!profiles.isArray()) throw JsonError(nativePath(path) + " : une liste de profils est attendue");
    std::set<std::string> ids;
    for (const Json& p : profiles.items()) {
        validateInstrumentProfile(p);
        if (!ids.insert(p["id"].asString()).second) throw JsonError(nativePath(path) + " : deux profils ont l'identifiant « " + p["id"].asString() + " »");
    }
    return profiles;
}

void writeUserProfiles(const fs::path& workspace, const Json& profiles)
{
    std::string err;
    if (!writeFile(userLibrary(workspace), profiles.dump(2) + "\n", &err)) throw JsonError(err);
}

}  // namespace

void validateInstrumentProfile(const Json& p)
{
    if (!p.isObject()) throw JsonError("profil d'instrument : objet attendu");
    const std::string where = p["id"].isString() ? "profil « " + p["id"].asString() + " »" : std::string("profil d'instrument");
    if (p["format"].asString() != kProfileFormat || !isWholeNumber(p["schemaVersion"]) || p["schemaVersion"].asNumber() != 1)
        refuse(where, std::string("format inconnu (« format » : « ") + kProfileFormat + " », « schemaVersion » : 1)");
    for (const char* key : {"id", "name", "kind", "protocol"}) requireText(p, key, where);
    if (!isProfileId(p["id"].asString())) refuse(where, "identifiant incorrect (minuscules, chiffres, « . », « _ », « - » ; 128 au plus)");
    if (!isWholeNumber(p["revision"]) || p["revision"].asNumber() < 1) refuse(where, "« revision » : un entier à partir de 1");
    if (!p["transport"].isObject()) refuse(where, "« transport » doit être un objet");
    if (!p["sources"].isObject()) refuse(where, "« sources » doit être un objet");
    for (const auto& source : p["sources"].members())
        if (!source.second.isString()) refuse(where, "la source « " + source.first + " » doit être un texte");
    if (!p["hardwareTested"].isBool()) refuse(where, "« hardwareTested » : true ou false");
    if (!p["commands"].isArray()) refuse(where, "« commands » doit être une liste");
    std::set<std::string> ids;
    for (const Json& c : p["commands"].items()) validateCommand(c, where, ids);
}

Json instrumentCatalog(const fs::path& workspace)
{
    Json out = Json::object();
    out.set("builtin", builtinProfiles());
    out.set("custom", userProfiles(workspace));
    out.set("workspace", nativePath(workspace));
    return out;
}

void saveInstrumentProfile(const fs::path& workspace, const Json& profile, bool replace)
{
    validateInstrumentProfile(profile);
    const std::string id = profile["id"].asString();
    const Json builtin = builtinProfiles();
    for (const Json& p : builtin.items())
        if (p["id"].asString() == id) throw JsonError("le profil « " + id + " » est intégré, et ne se modifie pas : dupliquez-le");
    Json profiles = userProfiles(workspace);
    for (Json& p : profiles.items()) {
        if (p["id"].asString() != id) continue;
        if (!replace) throw JsonError("un profil porte déjà l'identifiant « " + id + " »");
        p = profile;
        writeUserProfiles(workspace, profiles);
        return;
    }
    if (replace) throw JsonError("pas de profil « " + id + " » à remplacer");
    profiles.push(profile);
    writeUserProfiles(workspace, profiles);
}

void deleteInstrumentProfile(const fs::path& workspace, const std::string& id)
{
    Json profiles = userProfiles(workspace);
    auto& items = profiles.items();
    for (auto it = items.begin(); it != items.end(); ++it) {
        if ((*it)["id"].asString() != id) continue;
        items.erase(it);
        writeUserProfiles(workspace, profiles);
        return;
    }
    throw JsonError("pas de profil personnel « " + id + " » (un profil intégré ne se supprime pas)");
}

}  // namespace fl
