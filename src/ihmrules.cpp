#include "ihmrules.h"

#include <algorithm>
#include <cmath>
#include <cstddef>

#include "view.h"

namespace fl {

namespace {

constexpr std::size_t kMostRules = 32;   // celles d'un élément
constexpr std::size_t kMostLines = 64;   // celles de l'une d'elles

bool isNumber(const Json& v) { return v.isNumber() && std::isfinite(v.asNumber()); }

// Ce que cette ligne donne au réglage lui convient-il ? Rien : celui de la fiche.
bool fits(const Json& to, const IhmKey& key)
{
    if (to.isNull()) return true;
    if (key.type == Type::Bool) return to.isBool();
    if (key.type == Type::String) return to.isString();
    return isNumber(to);
}

}  // namespace

Json readRules(const Json& list, const std::string& kind, const std::string& said, std::vector<std::string>& remarks)
{
    Json out = Json::array();
    for (const Json& rj : list.items()) {
        const std::string id = rj["key"].asString();
        const std::string var = rj["var"].asString();
        IhmKey key;
        if (!rj.isObject() || id.empty() || !rj["map"].isArray()) {
            remarks.push_back(said + " a une règle qui ne dit pas son réglage (« key ») ou ses lignes (« map »). Elle est ignorée.");
            continue;
        }
        // Une fenêtre s'ouvre, se ferme et se retaille par d'autres voies : elle ne suit pas une valeur.
        if (!ihmKey(id, key) || !key.writable || kind == kPopupKind || (!kind.empty() && !ihmHas(kind, id))) {
            remarks.push_back(said + " a une règle sur « " + id + " », un réglage qui ne suit pas une valeur" + (kind.empty() ? "" : " sur cette sorte d'élément (« " + viewKindName(kind) + " »)") + ". Elle est ignorée.");
            continue;
        }
        if (out.size() >= kMostRules) {
            remarks.push_back(said + " a plus de " + std::to_string(kMostRules) + " règles. Les suivantes sont ignorées.");
            break;
        }
        Json map = Json::array();
        for (const Json& line : rj["map"].items()) {
            const bool reads = line.isArray() && line.size() == 2 && (line.at(0).isBool() || line.at(0).isString() || isNumber(line.at(0))) && fits(line.at(1), key);
            if (reads && map.size() < kMostLines) map.push(line);
        }
        if (map.size() < rj["map"].size())
            remarks.push_back(said + " : sa règle sur « " + key.name + " » a des lignes qui ne se lisent pas, ou plus de " + std::to_string(kMostLines) + ". Elles sont ignorées.");
        Json rule = Json::object();
        rule.set("key", Json(id));
        if (!var.empty()) rule.set("var", Json(var));
        if (const std::string value = rj["value"].asString(); !value.empty()) rule.set("value", Json(value));
        rule.set("map", map);
        out.push(rule);
    }
    return out;
}

Json programRules(const Json& rules)
{
    Json out = Json::array();
    for (const Json& rj : rules.items()) {
        if (rj["var"].asString().empty()) continue;
        Json rule = Json::object();
        for (const char* key : {"key", "var", "map"}) rule.set(key, rj[key]);
        out.push(rule);
    }
    return out;
}

bool ruleFollows(Type t)
{
    if (t.rank != 0 || isDict(t)) return false;
    return t.base == Base::Bool || t.base == Base::String || t.base == Base::Enum || isRealBase(t.base);
}

bool ruleSays(const Json& map, Type t)
{
    return std::any_of(map.items().begin(), map.items().end(), [&](const Json& line) {
        const Json& at = line.at(0);
        return t.base == Base::Bool ? at.isBool() : isRealBase(t.base) ? at.isNumber() : at.isString();
    });
}

std::vector<std::string> picturesOf(const Json& item)
{
    std::vector<std::string> out;
    if (item["kind"].asString() != "image") return out;
    const auto note = [&](const std::string& src) {
        if (!src.empty() && std::find(out.begin(), out.end(), src) == out.end()) out.push_back(src);
    };
    note(item["src"].asString());
    for (const Json& rule : item["rules"].items()) {
        if (rule["key"].asString() != "src") continue;
        for (const Json& line : rule["map"].items()) note(line.at(1).asString());
    }
    return out;
}

}  // namespace fl
