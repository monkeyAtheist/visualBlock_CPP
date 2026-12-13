#include "model.h"

#include <algorithm>
#include <cmath>
#include <functional>
#include <set>

#include "resources.h"

namespace fl {

const char* const kViExt = ".vi.json";
const char* const kProjectFile = "project.json";
const char* const kGlobalsFile = "globals.json";
const char* const kMacrosFile = "macros.json";
const char* const kNodeVar = "var";
const char* const kNodeSubVi = "subvi";
const char* const kScopeInOut = "inout";
const char* const kAccessRead = "read";
const char* const kAccessWrite = "write";
const char* const kNodeComment = "comment";
const char* const kNodeCode = "code";
const char* const kNodeProp = "prop";
const char* const kNodeMethod = "method";
const char* const kNodeArgCount = "argcount";
const char* const kNodeArgNext = "argnext";
const char* const kNodeArgWrite = "argwrite";
const char* const kNodeFormat = "format";
const char* const kNodePrintf = "printf";
const char* const kNodeScan = "scan";
const char* const kNodeMacro = "macro";
const char* const kNodeMacroCall = "macrocall";
const char* const kCodeText = "text";
const char* const kCodeInputs = "inputs";
const char* const kCodeOutputs = "outputs";
const char* const kCodeTitle = "title";
const char* const kNodeWhile = "while";
const char* const kNodeFor = "for";
const char* const kNodeCase = "case";
const char* const kNodeSequence = "sequence";
const char* const kNodeDisable = "disable";
const char* const kNodeTimed = "timed";
const char* const kNodeTry = "try";
const char* const kDisableOn = "on";
const char* const kDisableOff = "off";
const char* const kDisableDebug = "debug";
const char* const kDisableMacro = "macro";
const char* const kPinIndex = "i";
const char* const kPinCount = "n";
const char* const kPinStop = "stop";
const char* const kPinSelector = "sel";
const char* const kPinPeriod = "period";
const char* const kPinTurns = "count";
const char* const kPinReset = "reset";
const char* const kPinElapsed = "elapsed";
const char* const kPinLate = "late";
const char* const kPinErrorCode = "code";
const char* const kPinErrorMessage = "message";
const char* const kPinRethrow = "rethrow";

namespace {

// Format des fichiers de VI. Un VI est écrit dans le plus ancien format qui sait le représenter : il
// reste lisible par les versions antérieures tant qu'il n'utilise rien de plus récent qu'elles.
//   1 : blocs et fils ;  2 : structures (boucles, condition) ;  3 : tableaux (tunnels indexés) ;
//   4 : variables (table « variables », nœuds « var »). Jusqu'au format 3, les entrées et sorties
//   d'un VI étaient des nœuds « control » et « indicator » : ils sont convertis à la lecture ;
//   5 : séquence, désactivation, condition à plusieurs cas, boucle While « continuer si vrai » ;
//   6 : passage d'un cadre d'une séquence aux suivants ;  7 : boucle cadencée, gestion d'erreur ;
//   8 : tracé d'un fil choisi à la main (« route ») ;  9 : bloc au nombre d'entrées réglé (« repeat ») ;
//   10 : nœud de code C++ (« code ») ;  11 : variable entière affichée en hexadécimal ou en binaire ;
//   12 : entrée et sortie d'un VI, bloc de base aux exemplaires réglés ;
//   13 : registre à décalage qui travaille sur une variable (« var » sur le tunnel, 0.20) ;
//   14 : sortie répétable (« repeat » sur une variable de portée « out », 0.21) ;
//   15 : forme variadique d'une entrée ou d'une sortie répétable (« form »), nœuds d'arguments (0.22) ;
//   16 : nœuds de format (0.24) ;  17 : macros du VI, désactivation selon une condition, valeur d'une macro (0.25) ;
//   18 : macro-fonction et directive dans les macros du VI, appel d'une macro (0.28).
const int kViFormat = 18;
const std::size_t kMaxRoute = 31;    // cotes du tracé d'un fil : toujours en nombre impair
const double kMaxRouteValue = 100000;
const std::size_t kMaxFrames = 64;   // cas d'une condition, cadres d'une séquence
const char* const kLegacyControl = "control";
const char* const kLegacyIndicator = "indicator";
const int kMaxDepth = 32;          // imbrication maximale des structures
const double kMinStructW = 120;
const double kMinStructH = 80;
const double kMinCodeW = 160;      // nœud de code C++
const double kMinCodeH = 80;

}  // namespace

bool isStructureType(const std::string& type)
{
    return type == kNodeWhile || type == kNodeFor || type == kNodeCase || type == kNodeSequence || type == kNodeDisable ||
           type == kNodeTimed || type == kNodeTry;
}

bool isLoopType(const std::string& type)
{
    return type == kNodeWhile || type == kNodeFor || type == kNodeTimed;
}

bool isReservedPin(const std::string& id)
{
    for (const char* pin : {kPinIndex, kPinCount, kPinStop, kPinSelector, kPinPeriod, kPinTurns, kPinReset, kPinElapsed, kPinLate,
                            kPinErrorCode, kPinErrorMessage, kPinRethrow})
        if (id == pin) return true;
    return false;
}

std::size_t minFrames(const std::string& type)
{
    if (type == kNodeTry) return 3;
    if (type == kNodeCase || type == kNodeDisable) return 2;
    return isStructureType(type) ? 1 : 0;
}

std::size_t maxFrames(const std::string& type)
{
    if (type == kNodeCase || type == kNodeSequence) return kMaxFrames;
    return minFrames(type);
}

std::string disableState(const Node& n)
{
    const std::string state = n.props["state"].asString();
    return state == kDisableOn || state == kDisableDebug || state == kDisableMacro ? state : std::string(kDisableOff);
}

bool continuesWhileTrue(const Node& n)
{
    return n.type == kNodeWhile && n.props["condition"].asString() == "continue";
}

const Tunnel* Node::findTunnel(const std::string& tunnelId) const
{
    for (const Tunnel& t : tunnels)
        if (t.id == tunnelId) return &t;
    return nullptr;
}

const Node* Diagram::findNode(const std::string& id) const
{
    for (const Node& n : nodes)
        if (n.id == id) return &n;
    return nullptr;
}

namespace {

bool readEndpoint(const Json& j, Endpoint& e)
{
    if (!j.isArray() || j.size() != 2 || !j.at(0).isString() || !j.at(1).isString()) return false;
    e.node = j.at(0).asString();
    e.pin = j.at(1).asString();
    return !e.node.empty() && !e.pin.empty();
}

Json endpointJson(const Endpoint& e)
{
    Json a = Json::array();
    a.push(e.node);
    a.push(e.pin);
    return a;
}

struct Reader {
    std::set<std::string> nodeIds;
    std::set<std::string> wireIds;
    int autoId = 0;
    std::string err;

    bool diagram(const Json& d, Diagram& out, int depth)
    {
        if (depth > kMaxDepth) {
            err = "structures imbriquées trop profondément";
            return false;
        }
        for (const Json& nj : d["nodes"].items()) {
            Node n;
            n.id = nj["id"].asString();
            n.type = nj["type"].asString();
            n.x = nj["x"].asNumber();
            n.y = nj["y"].asNumber();
            if (nj["props"].isObject()) n.props = nj["props"];
            if (n.id.empty() || n.type.empty()) {
                err = "nœud sans identifiant ou sans type";
                return false;
            }
            if (!nodeIds.insert(n.id).second) {
                err = "identifiant de nœud en double : " + n.id;
                return false;
            }
            if (n.isStructure() && !structure(nj, n, depth)) return false;
            if (n.type == kNodeCode) {
                n.w = std::max(kMinCodeW, nj["w"].asNumber(280));
                n.h = std::max(kMinCodeH, nj["h"].asNumber(140));
            }
            out.nodes.push_back(std::move(n));
        }
        for (const Json& wj : d["wires"].items()) {
            Wire w;
            w.id = wj["id"].asString();
            if (!readEndpoint(wj["from"], w.from) || !readEndpoint(wj["to"], w.to)) {
                err = "fil mal formé (« from » et « to » doivent être des paires [nœud, broche])";
                return false;
            }
            while (w.id.empty() || wireIds.count(w.id)) w.id = "w_auto" + std::to_string(++autoId);
            wireIds.insert(w.id);
            readRoute(wj["route"], w.route);
            out.wires.push_back(std::move(w));
        }
        return true;
    }

    // Tracé d'un fil : un nombre impair de cotes. Ce n'est que du dessin : un tracé qui n'a pas
    // cette forme est laissé de côté, et le fil se trace seul, plutôt que de refuser tout le VI.
    static void readRoute(const Json& rj, std::vector<double>& route)
    {
        route.clear();
        if (!rj.isArray() || rj.size() % 2 == 0 || rj.size() > kMaxRoute) return;
        for (const Json& v : rj.items()) {
            const double c = v.isNumber() ? v.asNumber() : std::nan("");
            if (!(c >= -kMaxRouteValue && c <= kMaxRouteValue)) {
                route.clear();
                return;
            }
            route.push_back(std::round(c));
        }
    }

    bool structure(const Json& nj, Node& n, int depth)
    {
        n.w = std::max(kMinStructW, nj["w"].asNumber(240));
        n.h = std::max(kMinStructH, nj["h"].asNumber(160));

        std::set<std::string> tunnelIds;
        for (const Json& tj : nj["tunnels"].items()) {
            Tunnel t;
            t.id = tj["id"].asString();
            t.kind = tj["kind"].asString();
            t.y = tj["y"].asNumber();
            t.indexing = tj["mode"].asString() == "index" && t.kind != "shift";
            if (t.id.empty() || (t.kind != "in" && t.kind != "out" && t.kind != "shift" && t.kind != "pass")) {
                err = "tunnel mal formé dans la structure " + n.id + " (« kind » vaut in, out, shift ou pass)";
                return false;
            }
            if (tj.has("var")) {
                // Registre sur une variable (0.20) : seul un registre à décalage en porte une.
                if (t.kind != "shift" || !tj["var"].isString() || tj["var"].asString().empty()) {
                    err = "tunnel mal formé dans la structure " + n.id + " (« var » ne se porte que sur un registre à décalage, et nomme une variable)";
                    return false;
                }
                t.var = tj["var"].asString();
            }
            if (isReservedPin(t.id)) {
                err = "identifiant de tunnel réservé : " + t.id;
                return false;
            }
            if (!tunnelIds.insert(t.id).second) {
                err = "identifiant de tunnel en double dans la structure " + n.id + " : " + t.id;
                return false;
            }
            n.tunnels.push_back(std::move(t));
        }

        const std::size_t given = nj["frames"].size();
        if (given > maxFrames(n.type)) {
            err = "la structure " + n.id + " a trop de cadres";
            return false;
        }
        n.frames.resize(std::max(given, minFrames(n.type)));
        for (std::size_t k = 0; k < given; ++k) {
            const Json& fj = nj["frames"].at(k);
            Diagram& frame = n.frames[k];
            if (!diagram(fj, frame, depth + 1)) return false;
            frame.w = std::max(0.0, fj["w"].asNumber(0));
            if (fj["values"].isArray()) frame.values = fj["values"];
            frame.isDefault = fj["default"].asBool(false);
        }
        return true;
    }
};

// Type déclaré d'une variable : un type concret, ou « auto ».
bool isConcreteTypeName(const std::string& type)
{
    return isConcrete(parseType(type));
}

bool readVariable(const Json& vj, Variable& v)
{
    if (!vj.isObject()) return false;
    v.id = vj["id"].asString();
    v.name = trim(vj["name"].asString());
    v.type = vj["type"].asString("f64");
    v.scope = vj["scope"].asString("local");
    if (vj.has("default")) v.def = vj["default"];
    v.constant = vj["const"].asBool(false);
    v.description = vj["description"].asString();
    const std::string base = vj["base"].asString();
    if ((base == "hex" || base == "bin") && parseType(v.type).base == Base::I32) v.base = base;
    v.repeat = vj["repeat"].asBool(false);
    v.form = vj["form"].asString();
    if (v.form != "c" && v.form != "template") v.form.clear();   // une autre valeur : le tableau
    return !v.id.empty();
}

// Commandes et indicateurs d'avant le format 4 : chacun devient une variable et un accès.
void convertLegacyTerminals(Vi& vi)
{
    std::set<std::string> ids;
    std::set<std::string> names;
    std::set<std::string> inputs;   // noms des commandes converties
    for (const Variable& v : vi.variables) {
        ids.insert(v.id);
        names.insert(v.name);
    }
    const auto freshId = [&](const std::string& wanted) {
        std::string id = wanted;
        for (int k = 2; !ids.insert(id).second; ++k) id = wanted + "_" + std::to_string(k);
        return id;
    };
    const auto convert = [&](Node& n, bool control) {
        Variable v;
        v.id = freshId(n.id);
        v.name = trim(n.props["label"].asString());
        v.scope = control ? "in" : "out";
        v.type = n.props["dataType"].asString();
        if (!isConcreteTypeName(v.type)) v.type = control ? "f64" : "auto";
        if (control && n.props.has("default")) v.def = n.props["default"];
        // Une commande et un indicateur pouvaient porter le même libellé ; deux variables de même
        // nom seraient la même variable. La sortie prend un nom à elle. (Deux commandes, ou deux
        // indicateurs, de même libellé étaient déjà une erreur : ils le restent.)
        if (control) {
            inputs.insert(v.name);
        } else if (!v.name.empty() && inputs.count(v.name)) {
            const std::string base = v.name + " (sortie)";
            v.name = base;
            for (int k = 2; names.count(v.name); ++k) v.name = base + " " + std::to_string(k);
        }
        names.insert(v.name);
        vi.converted = true;
        Json props = Json::object();
        props.set("var", v.id);
        props.set("access", control ? kAccessRead : kAccessWrite);
        n.type = kNodeVar;
        n.props = props;
        vi.variables.push_back(std::move(v));
    };
    // Les commandes d'abord : en cas de libellé partagé, c'est l'entrée qui garde le nom.
    forEachNode(vi.diagram, [&](Node& n) {
        if (n.type == kLegacyControl) convert(n, true);
    });
    forEachNode(vi.diagram, [&](Node& n) {
        if (n.type == kLegacyIndicator) convert(n, false);
    });
}

void writeDiagram(std::string& s, const Diagram& d, int indent);

void writeNode(std::string& s, const Node& n, int indent)
{
    const std::string pad(static_cast<std::size_t>(indent), ' ');
    Json j = Json::object();
    j.set("id", n.id);
    j.set("type", n.type);
    j.set("x", n.x);
    j.set("y", n.y);
    if (n.isStructure() || n.type == kNodeCode) {
        j.set("w", n.w);
        j.set("h", n.h);
    }
    if (n.props.isObject() && n.props.size() > 0) j.set("props", n.props);
    if (!n.isStructure()) {
        s += pad + j.dumpInline();
        return;
    }
    Json tunnels = Json::array();
    for (const Tunnel& t : n.tunnels) {
        Json tj = Json::object();
        tj.set("id", t.id);
        tj.set("kind", t.kind);
        tj.set("y", t.y);
        if (t.indexing) tj.set("mode", "index");
        if (!t.var.empty()) tj.set("var", t.var);
        tunnels.push(tj);
    }
    j.set("tunnels", tunnels);

    // Les cadres s'écrivent sur plusieurs lignes, à la suite de la ligne du nœud.
    std::string head = j.dumpInline();
    head.pop_back();   // accolade fermante
    s += pad + head + ", \"frames\": [";
    for (std::size_t k = 0; k < n.frames.size(); ++k) {
        const Diagram& frame = n.frames[k];
        s += k ? ",\n" : "\n";
        s += pad + "  {\n";
        // Ce qui est propre au cadre : sa largeur (séquence à plat), les valeurs de son cas (condition).
        if (frame.w > 0) s += pad + "    \"w\": " + Json::numberToString(frame.w) + ",\n";
        if (frame.values.isArray()) s += pad + "    \"values\": " + frame.values.dumpInline() + ",\n";
        if (frame.isDefault) s += pad + "    \"default\": true,\n";
        writeDiagram(s, frame, indent + 4);
        s += pad + "  }";
    }
    s += "\n" + pad + "]}";
}

void writeDiagram(std::string& s, const Diagram& d, int indent)
{
    const std::string pad(static_cast<std::size_t>(indent), ' ');
    s += pad + "\"nodes\": [";
    for (std::size_t i = 0; i < d.nodes.size(); ++i) {
        s += i ? ",\n" : "\n";
        writeNode(s, d.nodes[i], indent + 2);
    }
    s += d.nodes.empty() ? "],\n" : "\n" + pad + "],\n";
    s += pad + "\"wires\": [";
    for (std::size_t i = 0; i < d.wires.size(); ++i) {
        const Wire& w = d.wires[i];
        Json j = Json::object();
        j.set("id", w.id);
        j.set("from", endpointJson(w.from));
        j.set("to", endpointJson(w.to));
        if (!w.route.empty()) {
            Json route = Json::array();
            for (const double c : w.route) route.push(Json(c));
            j.set("route", route);
        }
        s += i ? ",\n" : "\n";
        s += pad + "  " + j.dumpInline();
    }
    s += d.wires.empty() ? "]\n" : "\n" + pad + "]\n";
}

}  // namespace

bool Vi::fromJson(const Json& j, Vi& out, std::string& err)
{
    if (!j.isObject()) {
        err = "le fichier ne contient pas un objet JSON";
        return false;
    }
    if (j["format"].asInt(1) > kViFormat) {
        err = "format de VI plus récent que cette version de l'outil";
        return false;
    }
    out.description = j["description"].asString();
    out.converted = false;
    out.variables.clear();
    std::set<std::string> varIds;
    for (const Json& vj : j["variables"].items()) {
        Variable v;
        if (!readVariable(vj, v)) {
            err = "variable sans identifiant";
            return false;
        }
        if (!varIds.insert(v.id).second) {
            err = "identifiant de variable en double : " + v.id;
            return false;
        }
        if (v.scope != "in" && v.scope != "out" && v.scope != kScopeInOut) v.scope = "local";   // les globales vivent dans le projet
        v.constant = false;   // seule une globale peut être constante ou porter une description
        v.description.clear();
        out.variables.push_back(std::move(v));
    }
    std::vector<std::string> ignored;   // une macro mal formée : écartée, l'analyse dit ce qui manque
    out.macros = readMacros(j["macros"], "macros", ignored);
    out.diagram = Diagram();
    Reader reader;
    if (!reader.diagram(j["diagram"], out.diagram, 0)) {
        err = reader.err;
        return false;
    }
    convertLegacyTerminals(out);
    return true;
}

Json Variable::toJson() const
{
    Json j = Json::object();
    j.set("id", id);
    j.set("name", name);
    j.set("type", type);
    j.set("scope", scope);
    if (!def.isNull()) j.set("default", def);
    if (constant) j.set("const", true);
    if (!description.empty()) j.set("description", description);
    if (!base.empty()) j.set("base", base);
    if (repeat) j.set("repeat", true);
    if (!form.empty()) j.set("form", form);
    return j;
}

const Variable* Vi::findVariable(const std::string& id) const
{
    for (const Variable& v : variables)
        if (v.id == id) return &v;
    return nullptr;
}

bool Vi::hasVariables() const
{
    if (!variables.empty()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeVar; });
    return found;
}

bool Vi::hasStructures() const
{
    for (const Node& n : diagram.nodes)
        if (n.isStructure()) return true;
    return false;
}

bool Vi::hasArrays() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        for (const Tunnel& t : n.tunnels) found = found || t.indexing;
    });
    return found;
}

bool Vi::hasExecutionStructures() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        if (n.type == kNodeSequence || n.type == kNodeDisable || continuesWhileTrue(n)) found = true;
        if (n.type != kNodeCase) return;
        if (n.frames.size() != 2 || n.props.has("selector")) found = true;
        for (const Diagram& frame : n.frames) found = found || frame.values.isArray() || frame.isDefault;
    });
    return found;
}

bool Vi::hasPassages() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        for (const Tunnel& t : n.tunnels) found = found || t.kind == "pass";
    });
    return found;
}

bool Vi::hasTimeAndErrors() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeTimed || n.type == kNodeTry; });
    return found;
}

bool Vi::hasRoutes() const
{
    const std::function<bool(const Diagram&)> any = [&](const Diagram& d) {
        for (const Wire& w : d.wires)
            if (!w.route.empty()) return true;
        for (const Node& n : d.nodes)
            for (const Diagram& frame : n.frames)
                if (any(frame)) return true;
        return false;
    };
    return any(diagram);
}

// Un bloc dont on a réglé le nombre d'entrées porte la propriété « repeat ». Le modèle ne connaît pas
// les bibliothèques de blocs : il s'en tient à ce que dit le nœud, et « repeat » est réservé à cet
// usage dans toute définition de bloc.
bool Vi::hasRepeats() const
{
    const std::function<bool(const Diagram&)> any = [&](const Diagram& d) {
        for (const Node& n : d.nodes) {
            if (n.frames.empty() && n.type != kNodeVar && n.type != kNodeSubVi && n.type != kNodeComment && n.type != kNodeCode &&
                n.props.has("repeat"))
                return true;
            for (const Diagram& frame : n.frames)
                if (any(frame)) return true;
        }
        return false;
    };
    return any(diagram);
}

bool Vi::hasCode() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeCode; });
    return found;
}

bool Vi::hasBases() const
{
    for (const Variable& v : variables)
        if (!v.base.empty()) return true;
    return false;
}

// Blocs de base dont les exemplaires datent de la 0.12 : un nœud qui en règle le nombre aurait, lu
// par une version antérieure, des fils vers des broches qu'elle ne connaît pas.
bool Vi::hasGroupRepeats() const
{
    static const std::set<std::string> grouped = {"arr.index",  "arr.replace", "arr.subset",  "arr.append", "arr.search",
                                                  "str.sub",    "str.code",    "bits.test",   "bits.set",   "bits.toggle",
                                                  "bits.field", "bits.set_field"};
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        if (grouped.count(n.type) && n.props.has(kPropRepeat)) found = true;
    });
    return found;
}

bool Vi::hasInOut() const
{
    for (const Variable& v : variables)
        if (v.scope == kScopeInOut) return true;
    return false;
}

// Un registre qui travaille sur une variable serait lu par une version antérieure comme un registre
// sans valeur initiale : le VI changerait de sens sans rien dire.
bool Vi::hasVarRegisters() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        for (const Tunnel& t : n.tunnels) found = found || !t.var.empty();
    });
    return found;
}

// Une sortie répétable : une version antérieure refuserait la variable, et les appels du VI auraient
// des fils partant de sorties qu'elle ne connaît pas.
bool Vi::hasRepeatOutputs() const
{
    for (const Variable& v : variables)
        if (v.repeat && v.scope == "out") return true;
    return false;
}

// Une forme variadique changerait, lue par une version antérieure, la fonction que le VI devient ; les
// nœuds d'arguments y seraient des blocs inconnus.
bool Vi::hasVariadic() const
{
    for (const Variable& v : variables)
        if (!v.form.empty()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeArgCount || n.type == kNodeArgNext || n.type == kNodeArgWrite; });
    return found;
}

// Un nœud de format serait, pour une version antérieure, un bloc inconnu.
bool Vi::hasFormats() const
{
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeFormat || n.type == kNodePrintf || n.type == kNodeScan; });
    return found;
}

// Une macro du VI, une désactivation selon une condition ou une valeur de macro : une version antérieure
// ne les connaîtrait pas.
bool Vi::hasMacros() const
{
    if (!macros.empty()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) {
        found = found || n.type == kNodeMacro || (n.type == kNodeDisable && disableState(n) == kDisableMacro);
    });
    return found;
}

// Une macro-fonction ou une directive du VI, un appel de macro : la 0.25 ne les lirait pas.
bool Vi::hasModernMacros() const
{
    for (const Macro& m : macros)
        if (m.modern()) return true;
    bool found = false;
    forEachNode(diagram, [&](const Node& n) { found = found || n.type == kNodeMacroCall; });
    return found;
}

int Vi::format() const
{
    if (hasModernMacros()) return 18;
    if (hasMacros()) return 17;
    if (hasFormats()) return 16;
    if (hasVariadic()) return 15;
    if (hasRepeatOutputs()) return 14;
    if (hasVarRegisters()) return 13;
    if (hasInOut() || hasGroupRepeats()) return 12;
    if (hasBases()) return 11;
    if (hasCode()) return 10;
    if (hasRepeats()) return 9;
    if (hasRoutes()) return 8;
    if (hasTimeAndErrors()) return 7;
    if (hasPassages()) return 6;
    if (hasExecutionStructures()) return 5;
    if (hasVariables()) return 4;
    return hasArrays() ? 3 : (hasStructures() ? 2 : 1);
}

std::string Vi::toText() const
{
    std::string s = "{\n  \"format\": " + std::to_string(format()) + ",\n  \"description\": " + Json::quote(description) + ",\n";
    if (!variables.empty()) {
        s += "  \"variables\": [";
        for (std::size_t i = 0; i < variables.size(); ++i) s += (i ? ",\n    " : "\n    ") + variables[i].toJson().dumpInline();
        s += "\n  ],\n";
    }
    if (!macros.empty()) {
        s += "  \"macros\": [";
        for (std::size_t i = 0; i < macros.size(); ++i) s += (i ? ",\n    " : "\n    ") + macros[i].toJson().dumpInline();
        s += "\n  ],\n";
    }
    s += "  \"diagram\": {\n";
    writeDiagram(s, diagram, 4);
    s += "  }\n}\n";
    return s;
}

const Variable* Project::findGlobal(const std::string& id) const
{
    for (const Variable& g : globals)
        if (g.id == id) return &g;
    return nullptr;
}

std::vector<Variable> readGlobals(const Json& list, const std::string& origin, std::vector<std::string>& warnings)
{
    std::vector<Variable> out;
    std::set<std::string> ids;
    for (const Json& gj : list.items()) {
        Variable g;
        if (!readVariable(gj, g) || !ids.insert(g.id).second) {
            warnings.push_back(origin + " : variable globale sans identifiant, ou identifiant en double");
            continue;
        }
        g.scope = "global";
        if (!isConcreteTypeName(g.type)) g.type = "f64";   // une globale a toujours un type déclaré
        out.push_back(std::move(g));
    }
    return out;
}

bool isMacroDirective(const std::string& directive)
{
    static const char* const known[] = {"ifdef", "ifndef", "if", "elif", "else", "endif", "undef", "error"};
    for (const char* k : known)
        if (directive == k) return true;
    return false;
}

namespace {
// La clé du texte d'une directive : le nom (#ifdef X), la condition (#if …), le message (#error …).
const char* directiveKey(const std::string& directive)
{
    if (directive == "ifdef" || directive == "ifndef" || directive == "undef") return "name";
    if (directive == "if" || directive == "elif") return "condition";
    if (directive == "error") return "message";
    return nullptr;
}
}  // namespace

Json Macro::toJson() const
{
    Json j = Json::object();
    if (!directive.empty()) {
        j.set("directive", directive);
        if (const char* key = directiveKey(directive)) j.set(key, std::string(key) == "name" ? name : value);
        if (!description.empty()) j.set("description", description);
        if (!active && (directive == "undef" || directive == "error")) j.set("active", false);
        return j;
    }
    j.set("name", name);
    if (function) {
        Json ps = Json::array();
        for (const std::string& p : params) ps.push(Json(p));
        j.set("params", ps);
    }
    if (!value.empty()) j.set("value", value);
    if (statement) j.set("statement", true);
    if (!result.empty()) j.set("result", result);
    if (!description.empty()) j.set("description", description);
    if (!active) j.set("active", false);
    return j;
}

std::vector<Macro> readMacros(const Json& list, const std::string& origin, std::vector<std::string>& warnings)
{
    std::vector<Macro> out;
    for (const Json& mj : list.items()) {
        if (mj.isObject() && mj.has("directive")) {
            // Une directive (0.28) : son texte, s'il en a un, peut être vide le temps de la saisie.
            const std::string directive = mj["directive"].asString();
            if (!isMacroDirective(directive)) {
                warnings.push_back(origin + " : la directive « " + directive + " » n'existe pas, elle est écartée");
                continue;
            }
            Macro m;
            m.directive = directive;
            if (const char* key = directiveKey(directive)) (std::string(key) == "name" ? m.name : m.value) = mj[key].asString();
            m.description = mj["description"].asString();
            m.active = (directive == "undef" || directive == "error") ? mj["active"].asBool(true) : true;
            out.push_back(std::move(m));
            continue;
        }
        if (!mj.isObject() || !mj["name"].isString()) {
            warnings.push_back(origin + " : une macro sans nom est écartée");
            continue;
        }
        Macro m;
        m.name = mj["name"].asString();
        m.value = mj["value"].asString();
        m.description = mj["description"].asString();
        m.active = mj["active"].asBool(true);
        if (mj.has("params")) {
            // Macro-fonction (0.28) : ses paramètres, un texte chacun, vérifiés à l'analyse.
            m.function = true;
            for (const Json& p : mj["params"].items()) m.params.push_back(p.asString());
            m.statement = mj["statement"].asBool(false);
            m.result = mj["result"].asString();
        }
        out.push_back(std::move(m));
    }
    return out;
}

std::string macrosText(const std::vector<Macro>& macros)
{
    // Format 2 (0.28) : une macro-fonction ou une directive, que la 0.25 ne lirait pas.
    bool modern = false;
    for (const Macro& m : macros) modern = modern || m.modern();
    std::string s = std::string("{\n  \"format\": ") + (modern ? "2" : "1") + ",\n  \"macros\": [";
    for (std::size_t i = 0; i < macros.size(); ++i) s += (i ? ",\n    " : "\n    ") + macros[i].toJson().dumpInline();
    s += macros.empty() ? "]\n}\n" : "\n  ]\n}\n";
    return s;
}

std::string globalsText(const std::vector<Variable>& globals)
{
    // Format 2 : une variable entière s'y affiche dans une base (0.11) ; la 0.10 ne la lirait pas.
    bool bases = false;
    for (const Variable& g : globals) bases = bases || !g.base.empty();
    std::string s = std::string("{\n  \"format\": ") + (bases ? "2" : "1") + ",\n  \"variables\": [";
    for (std::size_t i = 0; i < globals.size(); ++i) {
        Json gj = globals[i].toJson();
        gj.remove("scope");
        s += (i ? ",\n    " : "\n    ") + gj.dumpInline();
    }
    s += globals.empty() ? "]\n}\n" : "\n  ]\n}\n";
    return s;
}

bool loadProject(const fs::path& dir, Project& out, std::string& err)
{
    out = Project();
    out.dir = dir;
    std::error_code ec;
    if (!fs::is_directory(dir, ec)) {
        err = "dossier de projet introuvable : " + nativePath(dir);
        return false;
    }

    std::string text;
    if (!readFile(dir / kProjectFile, text)) {
        err = "ce dossier n'est pas un projet (fichier project.json absent) : " + nativePath(dir);
        return false;
    }
    Json manifest;
    try {
        manifest = Json::parse(text);
    } catch (const JsonError& e) {
        err = std::string("project.json : ") + e.what();
        return false;
    }
    out.name = manifest["name"].asString(fromPath(dir.filename()));
    out.type = manifest["type"].asString("exe");
    out.mainVi = manifest["main"].asString();
    // Norme du C++ des programmes (0.28) : le C++17 à défaut.
    out.standard = manifest["standard"].asString("c++17");
    if (out.standard != "c++17" && out.standard != "c++20") {
        out.warnings.push_back("project.json : la norme « " + out.standard + " » n'est pas connue (c++17 ou c++20) : le C++17 est retenu");
        out.standard = "c++17";
    }

    // Variables globales : le fichier dédié, ou à défaut la liste d'un project.json d'avant la 0.5.
    std::string globalsRaw;
    if (readFile(dir / kGlobalsFile, globalsRaw)) {
        try {
            const Json gj = Json::parse(globalsRaw);
            if (gj["format"].asInt(1) > 2) out.warnings.push_back(std::string(kGlobalsFile) + " : format plus récent que cette version de l'outil");
            else out.globals = readGlobals(gj["variables"], kGlobalsFile, out.warnings);
        } catch (const JsonError& e) {
            out.warnings.push_back(std::string(kGlobalsFile) + " : " + e.what());
        }
        if (manifest["globals"].size() > 0)
            out.warnings.push_back("project.json : sa liste « globals » est ignorée, les variables globales sont dans globals.json");
    } else {
        out.globals = readGlobals(manifest["globals"], kProjectFile, out.warnings);
    }

    // Macros du projet (0.25).
    std::string macrosRaw;
    if (readFile(dir / kMacrosFile, macrosRaw)) {
        try {
            const Json mj = Json::parse(macrosRaw);
            if (mj["format"].asInt(1) > 2) out.warnings.push_back(std::string(kMacrosFile) + " : format plus récent que cette version de l'outil");
            else out.macros = readMacros(mj["macros"], kMacrosFile, out.warnings);
        } catch (const JsonError& e) {
            out.warnings.push_back(std::string(kMacrosFile) + " : " + e.what());
        }
    }

    // Blocs de base, puis blocs du projet.
    std::string coreText;
    if (!loadResource("resources/core.blocks.json", coreText)) {
        err = "ressource interne manquante : core.blocks.json";
        return false;
    }
    try {
        out.blocks.addFromJson(Json::parse(coreText), "core.blocks.json", out.warnings);
    } catch (const JsonError& e) {
        err = std::string("core.blocks.json : ") + e.what();
        return false;
    }

    const fs::path blocsDir = dir / "blocs";
    if (fs::is_directory(blocsDir, ec)) {
        out.hasUserBlocksDir = true;
        std::vector<fs::path> libs;
        for (const auto& entry : fs::directory_iterator(blocsDir, ec)) {
            if (!entry.is_regular_file(ec)) continue;
            const std::string file = fromPath(entry.path().filename());
            const std::string lower = toLowerAscii(file);
            if (endsWith(lower, ".blocks.json")) libs.push_back(entry.path());
            else if (endsWith(lower, ".cpp") || endsWith(lower, ".cc") || endsWith(lower, ".cxx") || endsWith(lower, ".c"))
                out.userSources.push_back(entry.path());
        }
        std::sort(libs.begin(), libs.end());
        std::sort(out.userSources.begin(), out.userSources.end());
        for (const fs::path& lib : libs) {
            const std::string origin = "blocs/" + fromPath(lib.filename());
            std::string libText;
            if (!readFile(lib, libText)) {
                out.warnings.push_back(origin + " : lecture impossible");
                continue;
            }
            try {
                out.blocks.addFromJson(Json::parse(libText), origin, out.warnings);
            } catch (const JsonError& e) {
                out.warnings.push_back(origin + " : " + e.what());
            }
        }
    }

    // VI : tous les fichiers *.vi.json du dossier du projet.
    std::vector<fs::path> files;
    for (const auto& entry : fs::directory_iterator(dir, ec)) {
        if (!entry.is_regular_file(ec)) continue;
        if (endsWith(fromPath(entry.path().filename()), kViExt)) files.push_back(entry.path());
    }
    std::sort(files.begin(), files.end());
    for (const fs::path& file : files) {
        const std::string fileName = fromPath(file.filename());
        const std::string viName = fileName.substr(0, fileName.size() - std::string(kViExt).size());
        std::string viText;
        if (!readFile(file, viText)) {
            out.warnings.push_back(fileName + " : lecture impossible");
            continue;
        }
        Vi vi;
        std::string viErr;
        try {
            if (!Vi::fromJson(Json::parse(viText), vi, viErr)) {
                out.warnings.push_back(fileName + " : " + viErr);
                continue;
            }
        } catch (const JsonError& e) {
            out.warnings.push_back(fileName + " : " + e.what());
            continue;
        }
        vi.name = viName;
        out.vis[viName] = std::move(vi);
    }
    return true;
}

}  // namespace fl
