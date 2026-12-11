#include "analysis.h"

#include <algorithm>
#include <set>
#include <tuple>

namespace fl {

Json Diagnostic::toJson() const
{
    Json j = Json::object();
    j.set("severity", severity);
    j.set("vi", vi);
    j.set("node", node);
    j.set("pin", pin);
    j.set("wire", wire);
    j.set("message", message);
    if (line > 0) j.set("line", line);
    if (column > 0) j.set("column", column);
    if (compiler) j.set("compiler", true);
    return j;
}

bool ProjectAnalysis::hasErrors(const std::string& vi) const
{
    for (const Diagnostic& d : diagnostics)
        if (d.severity == "error" && d.vi == vi) return true;
    return false;
}

std::vector<std::string> ProjectAnalysis::closure(const std::string& root) const
{
    std::vector<std::string> out;
    std::set<std::string> seen;
    // Parcours en profondeur, appelés d'abord.
    struct Walker {
        const ProjectAnalysis& a;
        std::vector<std::string>& out;
        std::set<std::string>& seen;
        void visit(const std::string& name)
        {
            const auto it = a.vis.find(name);
            if (it == a.vis.end() || !seen.insert(name).second) return;
            for (const std::string& callee : it->second.liveCallees) visit(callee);
            out.push_back(name);
        }
    } walker{*this, out, seen};
    walker.visit(root);
    return out;
}

namespace {
Json variableJson(const VarInfo& v)
{
    Json j = Json::object();
    j.set("name", v.name);
    j.set("scope", v.scope);
    j.set("type", typeId(v.type));
    j.set("ident", v.ident);
    j.set("reads", v.reads);
    j.set("writes", v.writes);
    if (v.constant) j.set("const", true);
    return j;
}
}  // namespace

Json ProjectAnalysis::toJson() const
{
    Json diags = Json::array();
    for (const Diagnostic& d : diagnostics) diags.push(d.toJson());

    Json visJson = Json::object();
    for (const auto& kv : vis) {
        const ViAnalysis& va = kv.second;
        // Type de chaque broche : « nœud.broche », et « nœud:broche » pour la face intérieure d'une
        // structure (un tunnel indexé n'a pas le même type des deux côtés du bord). Conversions
        // implicites : « nœud.broche » sur une entrée ou sur la face extérieure d'une structure,
        // « nœud.broche@cadre » sur sa face intérieure.
        Json pins = Json::object();
        Json coerced = Json::array();
        for (const auto& nk : va.nodes) {
            const NodeInfo& info = nk.second;
            for (const auto& ik : info.in) {
                pins.set(nk.first + "." + ik.first, typeId(ik.second.type));
                if (ik.second.coerced) coerced.push(nk.first + "." + ik.first);
            }
            for (const auto& sk : info.innerOut) pins.set(nk.first + ":" + sk.first, typeId(sk.second));
            for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
                for (const auto& ik : info.innerIn[f]) {
                    pins.set(nk.first + ":" + ik.first, typeId(ik.second.type));
                    if (ik.second.coerced) coerced.push(nk.first + "." + ik.first + "@" + std::to_string(f));
                }
            }
            for (const auto& ok : info.out) pins.set(nk.first + "." + ok.first, typeId(ok.second));
        }
        const auto terminals = [](const std::vector<Terminal>& list) {
            Json arr = Json::array();
            for (const Terminal& t : list) {
                Json tj = Json::object();
                tj.set("id", t.id);
                tj.set("name", t.name);
                tj.set("ident", t.ident);
                tj.set("type", typeId(t.type));
                tj.set("written", t.written);   // une entrée où le VI écrit est passée par copie
                if (t.inout) tj.set("inout", true);   // entrée et sortie : une broche de chaque côté de l'appel
                if (!t.values.empty()) {
                    Json values = Json::array();
                    for (const Json& v : t.values) values.push(v);
                    tj.set("values", values);
                }
                arr.push(tj);
            }
            return arr;
        };
        Json iface = Json::object();
        iface.set("inputs", terminals(va.iface.inputs));
        iface.set("outputs", terminals(va.iface.outputs));

        Json order = Json::array();
        for (const std::string& id : va.order) order.push(id);

        // Variables : type résolu (utile pour les types automatiques) et nombre d'accès.
        Json vars = Json::object();
        for (const auto& vk : va.vars) vars.set(vk.first, variableJson(vk.second));
        // Rang d'exécution de chaque nœud dans son cadre.
        Json sequence = Json::object();
        for (const auto& sk : va.sequence) sequence.set(sk.first, sk.second);

        Json callees = Json::array();
        for (const std::string& callee : va.callees) callees.push(callee);

        Json vj = Json::object();
        vj.set("ok", va.ok);
        vj.set("funcName", va.iface.funcName);
        vj.set("interface", iface);
        vj.set("callees", callees);
        vj.set("pins", pins);
        vj.set("coerced", coerced);
        vj.set("order", order);
        vj.set("vars", vars);
        vj.set("sequence", sequence);
        visJson.set(kv.first, vj);
    }

    Json globalsJson = Json::object();
    for (const auto& gk : globals) globalsJson.set(gk.first, variableJson(gk.second));

    Json out = Json::object();
    out.set("diagnostics", diags);
    out.set("vis", visJson);
    out.set("globals", globalsJson);
    return out;
}

namespace {

const PinDef* findPin(const std::vector<PinDef>& pins, const std::string& id)
{
    for (const PinDef& p : pins)
        if (p.id == id) return &p;
    return nullptr;
}

PinDef makePin(const std::string& id, const std::string& name, Type type)
{
    PinDef p;
    p.id = id;
    p.name = name;
    p.type = type;
    return p;
}

// Identifiant C++ d'une variable. Le préfixe « vi_ » est réservé aux fonctions générées : une
// variable de ce nom masquerait l'appel d'un sous-VI.
std::string variableIdent(const std::string& name, const char* fallback)
{
    std::string id = cppIdent(name, fallback);
    if (startsWith(id, "vi_")) id = "p_" + id;
    return id;
}

bool isWrite(const Node& n)
{
    return n.props["access"].asString() == kAccessWrite;
}

// « la boucle While », « la boucle For », « la condition » : pour les messages.
std::string structureName(NodeKind kind)
{
    switch (kind) {
        case NodeKind::While: return "la boucle While";
        case NodeKind::For: return "la boucle For";
        case NodeKind::Sequence: return "la séquence";
        case NodeKind::Disable: return "la structure de désactivation";
        case NodeKind::Timed: return "la boucle cadencée";
        case NodeKind::Try: return "la gestion d'erreur";
        default: break;
    }
    return "la condition";
}

// Ce que le texte d'un nœud de code ne peut pas contenir sans défaire le code qui l'entoure : une
// accolade, une parenthèse ou un crochet dépareillés, un commentaire « /* » ou une chaîne brute restés
// ouverts, une dernière ligne finie par « \ ». Le compilateur le dirait aussi, mais en accusant les
// blocs qui suivent. La lecture est lexicale : commentaires, chaînes, caractères et séparateurs de
// chiffres (1'000) sont reconnus. Rend le défaut et sa ligne, ou une chaîne vide.
//
// Un texte qui porte une directive autre que #include n'est pas vérifié : le préprocesseur peut y
// retirer ou y ajouter ce qui ne se voit pas.
std::string codeTextFault(const std::string& text, int& line)
{
    const auto isWord = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
    for (const std::string& raw : split(text, '\n')) {
        std::string s = trim(raw);
        if (s.empty() || s[0] != '#') continue;
        s = trim(s.substr(1));
        if (!startsWith(s, "include")) return std::string();
    }
    const auto nameOf = [](char c) {
        return c == '{' || c == '}' ? "une accolade" : (c == '(' || c == ')' ? "une parenthèse" : "un crochet");
    };
    std::vector<std::pair<char, int>> open;   // ce qui est ouvert, et à quelle ligne
    int ln = 1;
    const std::size_t n = text.size();
    for (std::size_t i = 0; i < n; ++i) {
        const char c = text[i];
        if (c == '\n') {
            ++ln;
        } else if (c == '/' && i + 1 < n && text[i + 1] == '/') {
            while (i + 1 < n && text[i + 1] != '\n') ++i;
        } else if (c == '/' && i + 1 < n && text[i + 1] == '*') {
            const std::size_t end = text.find("*/", i + 2);
            if (end == std::string::npos) {
                line = ln;
                return "Le commentaire ouvert par « /* » n'est pas fermé.";
            }
            for (std::size_t k = i; k < end; ++k) ln += text[k] == '\n' ? 1 : 0;
            i = end + 1;
        } else if (c == '"' && i > 0 && text[i - 1] == 'R') {
            // Chaîne brute : R"repère( ... )repère", sur autant de lignes qu'on veut.
            const std::size_t paren = text.find('(', i + 1);
            const std::string closing = paren == std::string::npos ? std::string() : ")" + text.substr(i + 1, paren - i - 1) + "\"";
            const std::size_t end = closing.empty() || closing.size() > 18 ? std::string::npos : text.find(closing, paren + 1);
            if (end == std::string::npos) {
                line = ln;
                return "La chaîne brute ouverte par « R\" » n'est pas fermée.";
            }
            for (std::size_t k = i; k < end; ++k) ln += text[k] == '\n' ? 1 : 0;
            i = end + closing.size() - 1;
        } else if (c == '"' || c == '\'') {
            // Dans un nombre, une apostrophe sépare des chiffres : 1'000'000, 0xFF'FF. Après un préfixe
            // (L'a', u8'a'), elle ouvre un caractère : on regarde par quoi commence le mot qui la précède.
            if (c == '\'' && i > 0 && isWord(text[i - 1])) {
                std::size_t start = i;
                while (start > 0 && isWord(text[start - 1])) --start;
                if (text[start] >= '0' && text[start] <= '9') continue;
            }
            // Une chaîne ou un caractère : jusqu'à son guillemet, ou à la fin de la ligne s'il manque.
            for (++i; i < n && text[i] != c && text[i] != '\n'; ++i)
                if (text[i] == '\\' && i + 1 < n && text[i + 1] != '\n') ++i;
            if (i < n && text[i] == '\n') ++ln;
        } else if (c == '{' || c == '(' || c == '[') {
            open.push_back({c, ln});
        } else if (c == '}' || c == ')' || c == ']') {
            const char wanted = c == '}' ? '{' : (c == ')' ? '(' : '[');
            line = ln;
            if (open.empty())
                return std::string("« ") + c + " » ferme " + nameOf(c) + " que ce code n'a pas " + (c == ']' ? "ouvert." : "ouverte.");
            if (open.back().first != wanted)
                return std::string("« ") + c + " » arrive avant la fermeture de « " + open.back().first + " », " +
                       (open.back().first == '[' ? "ouvert" : "ouverte") + " ligne " + std::to_string(open.back().second) + ".";
            open.pop_back();
        }
    }
    if (!open.empty()) {
        line = open.back().second;
        return std::string("« ") + open.back().first + " » ouvre " + nameOf(open.back().first) + " que ce code ne ferme pas.";
    }
    std::string last = text;
    while (!last.empty() && (last.back() == '\n' || last.back() == '\r' || last.back() == ' ' || last.back() == '\t')) last.pop_back();
    if (!last.empty() && last.back() == '\\') {
        line = 1 + static_cast<int>(std::count(last.begin(), last.end(), '\n'));
        return "La dernière ligne se termine par « \\ » : elle s'attacherait la suite du programme.";
    }
    return std::string();
}

// Un cadre a un contenu dès qu'il porte un fil, ou un nœud autre qu'un commentaire.
bool hasContent(const Diagram& d)
{
    if (!d.wires.empty()) return true;
    for (const Node& n : d.nodes)
        if (n.type != kNodeComment) return true;
    return false;
}

// Une condition aiguille sur un booléen tant qu'aucun de ses cas ne porte de valeur ni n'est le cas
// par défaut ; sinon sur des entiers ou des chaînes, selon ce que sont ses valeurs.
// Nature du sélecteur d'une condition. Elle est écrite dans props.selector (« bool », « int » ou
// « string ») ; à défaut elle se déduit des cas : sans valeur ni cas par défaut, un booléen ; sinon
// une chaîne dès qu'une valeur en est une, un entier autrement.
CaseKind caseKindOf(const Node& n)
{
    const std::string declared = n.props["selector"].asString();
    if (declared == "bool") return CaseKind::Bool;
    if (declared == "int") return CaseKind::Int;
    if (declared == "string") return CaseKind::String;
    bool valued = false;
    bool strings = false;
    for (const Diagram& frame : n.frames) {
        valued = valued || frame.values.isArray() || frame.isDefault;
        for (const Json& v : frame.values.items()) strings = strings || v.isString();
    }
    if (!valued) return CaseKind::Bool;
    return strings ? CaseKind::String : CaseKind::Int;
}

// Valeur d'un cas telle qu'on la lit dans un message : 3, ou « texte ».
std::string caseValueText(const Json& v)
{
    return v.isString() ? "« " + v.asString() + " »" : v.dumpInline();
}

class Analyzer {
public:
    Analyzer(const Project& project, ProjectAnalysis& result) : project_(project), result_(result) {}

    void run()
    {
        for (const std::string& w : project_.warnings) report("warning", "", "", "", "", w);

        if (project_.vis.empty()) {
            report("warning", "", "", "", "", "Le projet ne contient aucun VI.");
        } else if (project_.mainVi.empty()) {
            report("error", "", "", "", "", "Aucun VI principal n'est défini pour ce projet.");
        } else if (!project_.vis.count(project_.mainVi)) {
            report("error", "", "", "", "", "Le VI principal « " + project_.mainVi + " » n'existe pas dans le projet.");
        }

        buildGlobals();
        std::set<std::string> funcNames;
        for (const auto& kv : project_.vis) {
            buildInterface(kv.second);
            std::string base = "vi_" + asciiIdent(kv.first);
            if (base == "vi_") base = "vi_sans_nom";
            std::string name = base;
            for (int k = 2; !funcNames.insert(name).second; ++k) name = base + "_" + std::to_string(k);
            result_.vis[kv.first].iface.funcName = name;
        }
        // Valeurs attendues par les entrées : une fois toutes les interfaces connues, celles des sous-VI
        // servant à leurs appelants.
        for (auto& kv : result_.vis) {
            for (Terminal& t : kv.second.iface.inputs) {
                for (const Json& v : expectedValues(kv.first, t.id))
                    if (isValueOf(t.type, v)) t.values.push_back(v);
            }
        }
        for (const auto& kv : project_.vis) visit(kv.first);
        for (auto& kv : result_.vis) kv.second.ok = !result_.hasErrors(kv.first);
    }

private:
    // Un diagramme en cours d'analyse : celui du VI, ou le cadre d'une structure.
    struct Scope {
        NodeInfo* owner = nullptr;                       // structure dont c'est un cadre ; nul pour le VI
        std::map<std::string, const Wire*> incoming;     // "nœud\nbroche" -> fil qui y arrive

        bool owns(const std::string& nodeId) const { return owner && owner->node->id == nodeId; }
    };

    void report(const std::string& severity, const std::string& vi, const std::string& node, const std::string& pin,
                const std::string& wire, const std::string& message)
    {
        Diagnostic d;
        // Dans le cadre écarté d'une structure de désactivation, rien n'est généré : une erreur n'y
        // empêche pas de compiler. Elle reste signalée, pour le jour où le cadre sera réactivé.
        const bool muted = deadDepth_ > 0 && severity == "error";
        d.severity = muted ? "warning" : severity;
        d.vi = vi;
        d.node = node;
        d.pin = pin;
        d.wire = wire;
        d.message = muted ? "Code désactivé : " + message : message;
        result_.diagnostics.push_back(d);
    }
    void error(const std::string& vi, const std::string& node, const std::string& message, const std::string& pin = "",
               const std::string& wire = "")
    {
        report("error", vi, node, pin, wire, message);
    }

    // Variables globales du projet : nom, type et identifiant C++ (dans l'espace de noms flg).
    void buildGlobals()
    {
        std::set<std::string> names;
        std::set<std::string> idents;
        for (const Variable& g : project_.globals) {
            VarInfo info;
            info.id = g.id;
            info.name = g.name;
            info.scope = "global";
            info.def = g.def;
            info.base = g.base;
            info.constant = g.constant;
            info.type = parseType(g.type);
            if (!isConcrete(info.type)) info.type = Type::F64;
            if (g.name.empty()) error("", "", "Une variable globale du projet n'a pas de nom.");
            else if (!names.insert(g.name).second) error("", "", "Deux variables globales du projet portent le nom « " + g.name + " ».");
            const std::string base = variableIdent(g.name, "globale");
            std::string ident = base;
            for (int k = 2; !idents.insert(ident).second; ++k) ident = base + "_" + std::to_string(k);
            info.ident = "flg::" + ident;
            result_.globals[g.id] = info;
        }
    }

    // Accès à une variable, avec sa position sur la feuille (les coordonnées d'un nœud sont relatives
    // au cadre qui le contient).
    struct Access {
        const Node* node;
        double x;
        double y;
        bool conditional;   // dans une boucle For, une condition ou un cadre lié au mode de build : peut ne pas s'exécuter
    };

    void collectAccesses(const Diagram& d, double ox, double oy, bool conditional, ViAnalysis& va, std::vector<Access>& out)
    {
        for (const Node& n : d.nodes) {
            if (n.type == kNodeVar) out.push_back({&n, ox + n.x, oy + n.y, conditional});
            else if (n.type == kNodeSubVi) {
                const std::string callee = n.props["vi"].asString();
                if (!callee.empty() && std::find(va.callees.begin(), va.callees.end(), callee) == va.callees.end())
                    va.callees.push_back(callee);
            }
            // Une boucle While ou cadencée s'exécute toujours au moins une fois, les cadres d'une séquence
            // aussi, comme le cadre retenu d'une désactivation ; une boucle For ou un cas, pas forcément, ni
            // un cadre qui dépend du mode de build. Dans une gestion d'erreur, seul « Dans tous les cas »
            // s'exécute à coup sûr : une erreur peut interrompre « Essayer », et l'autre cadre l'attend.
            const bool sure = n.type == kNodeWhile || n.type == kNodeTimed || n.type == kNodeSequence ||
                              (n.type == kNodeDisable && disableState(n) != kDisableDebug);
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const bool runs = sure || (n.type == kNodeTry && f == kTryFinally);
                collectAccesses(n.frames[f], ox + n.x, oy + n.y, conditional || !runs, va, out);
            }
        }
    }

    // Variables d'un VI et interface qu'elles lui donnent : ses entrées et ses sorties, de haut en
    // bas sur la feuille. Le type d'une variable « automatique » est complété pendant l'analyse.
    void buildInterface(const Vi& vi)
    {
        ViAnalysis& va = result_.vis[vi.name];
        std::vector<Access> accesses;
        collectAccesses(vi.diagram, 0, 0, false, va, accesses);
        std::set<std::string>& conditional = conditionalNodes_[vi.name];

        for (const Variable& v : vi.variables) {
            VarInfo info;
            info.id = v.id;
            info.name = v.name;
            info.scope = v.scope;
            info.def = v.def;
            info.base = v.base;
            const Type declared = parseType(v.type);
            if (isConcrete(declared)) info.type = declared;
            else if (v.scope == "in" || v.scope == kScopeInOut) info.type = Type::F64;    // une entrée a toujours un type déclaré
            else info.automatic = true;
            va.vars[v.id] = info;
        }

        // Accès : décompte, et place de chaque variable (son accès le plus haut, puis le plus à gauche).
        std::map<std::string, std::tuple<double, double, std::string>> place;
        for (const Access& a : accesses) {
            if (a.conditional) conditional.insert(a.node->id);
            const std::string id = a.node->props["var"].asString();
            auto it = va.vars.find(id);
            if (it == va.vars.end()) {
                const auto git = result_.globals.find(id);
                if (git == result_.globals.end()) continue;   // variable disparue : signalée par describe
                VarInfo info = git->second;
                info.reads = 0;
                info.writes = 0;
                it = va.vars.insert({id, info}).first;
            }
            VarInfo& v = it->second;
            ++(isWrite(*a.node) ? v.writes : v.reads);
            if (v.scope == "global") ++(isWrite(*a.node) ? result_.globals[id].writes : result_.globals[id].reads);
            const auto key = std::make_tuple(a.y, a.x, a.node->id);
            const auto pit = place.find(id);
            if (pit == place.end() || key < pit->second) {
                place[id] = key;
                v.firstNode = a.node->id;
            }
        }

        // Noms : uniques parmi les variables du VI, et distincts de ceux des globales du projet.
        std::set<std::string> globalNames;
        for (const auto& gk : result_.globals) globalNames.insert(gk.second.name);
        std::set<std::string> names;
        for (const Variable& v : vi.variables) {
            const std::string& node = va.vars[v.id].firstNode;
            if (v.name.empty()) error(vi.name, node, "Cette variable n'a pas de nom.");
            else if (!names.insert(v.name).second) error(vi.name, node, "Deux variables portent le nom « " + v.name + " ».");
            else if (globalNames.count(v.name))
                error(vi.name, node, "La variable « " + v.name + " » porte le nom d'une variable globale du projet.");
        }

        // Identifiants C++ : les entrées, puis les sorties, puis les locales.
        std::set<std::string> idents;
        const auto uniqueIdent = [&](const std::string& base, const std::string& altSuffix) {
            std::string id = base;
            if (idents.count(id) && !altSuffix.empty()) id = base + altSuffix;
            for (int k = 2; idents.count(id); ++k) id = base + "_" + std::to_string(k);
            idents.insert(id);
            return id;
        };
        for (const char* scope : {"in", "inout", "out", "local"}) {
            for (const Variable& v : vi.variables) {
                if (v.scope != scope) continue;
                const bool out = v.scope == "out";
                const char* fallback = v.scope == "in" ? "entree" : v.scope == kScopeInOut ? "entree_sortie" : (out ? "sortie" : "variable");
                va.vars[v.id].ident = uniqueIdent(variableIdent(v.name, fallback), out ? "_out" : "");
            }
        }

        // Interface : entrées et sorties, rangées selon leur place sur la feuille ; une variable sans
        // accès vient après les autres, dans l'ordre de la table.
        std::vector<std::pair<std::tuple<int, double, double, std::size_t>, const Variable*>> ranked;
        for (std::size_t k = 0; k < vi.variables.size(); ++k) {
            const Variable& v = vi.variables[k];
            const auto pit = place.find(v.id);
            if (pit == place.end()) ranked.push_back({std::make_tuple(1, 0.0, 0.0, k), &v});
            else ranked.push_back({std::make_tuple(0, std::get<0>(pit->second), std::get<1>(pit->second), k), &v});
        }
        std::sort(ranked.begin(), ranked.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
        for (const auto& r : ranked) {
            const Variable& v = *r.second;
            if (v.scope == "local") continue;
            const VarInfo& info = va.vars[v.id];
            Terminal t;
            t.id = v.id;
            t.name = v.name;
            t.ident = info.ident;
            t.type = info.type;
            t.def = v.def;
            t.base = v.base;
            t.inout = v.scope == kScopeInOut;
            if (v.scope != "out") va.iface.inputs.push_back(t);
            if (v.scope != "in") va.iface.outputs.push_back(t);
        }
        for (const Variable& v : vi.variables)
            if (v.scope == "local" && va.vars[v.id].reads + va.vars[v.id].writes > 0) va.locals.push_back(v.id);
    }

    // Valeurs attendues par l'entrée varId d'un VI : où que la variable soit lue, ce que sa valeur va
    // piloter. Le sélecteur d'une condition attend les valeurs de ses cas ; l'entrée d'un sous-VI, celles
    // que ce sous-VI attend ; l'entrée d'un bloc, celles que sa définition déclare (« values »). La valeur
    // se suit à travers les tunnels d'entrée des structures, pas à travers un calcul : ce qu'un bloc en
    // fait n'est plus elle. Dans l'ordre où on les rencontre, sans doublon. Un VI qui s'appelle lui-même
    // ne s'attend pas : un appel déjà en cours de parcours ne rend rien.
    std::vector<Json> expectedValues(const std::string& viName, const std::string& varId)
    {
        const std::string key = viName + '\n' + varId;
        const auto done = expected_.find(key);
        if (done != expected_.end()) return done->second;
        std::vector<Json> out;
        const auto vit = project_.vis.find(viName);
        if (vit == project_.vis.end() || !expecting_.insert(key).second) return out;
        collectExpected(vit->second.diagram, varId, out);
        expecting_.erase(key);
        expected_[key] = out;
        return out;
    }

    // Les lectures de la variable, à toutes les profondeurs.
    void collectExpected(const Diagram& d, const std::string& varId, std::vector<Json>& out)
    {
        for (const Node& n : d.nodes) {
            if (n.type == kNodeVar && !isWrite(n) && n.props["var"].asString() == varId) followExpected(d, n.id, "out", out);
            for (const Diagram& f : n.frames) collectExpected(f, varId, out);
        }
    }

    // Les broches qu'alimente la sortie pin du nœud node, dans le diagramme d (la face intérieure d'une
    // structure quand node est la structure dont d est un cadre).
    void followExpected(const Diagram& d, const std::string& node, const std::string& pin, std::vector<Json>& out)
    {
        const auto add = [&out](const Json& v) {
            const std::string text = v.dumpInline();
            if (std::none_of(out.begin(), out.end(), [&](const Json& w) { return w.dumpInline() == text; })) out.push_back(v);
        };
        for (const Wire& w : d.wires) {
            if (w.from.node != node || w.from.pin != pin) continue;
            const Node* target = d.findNode(w.to.node);
            if (!target) continue;   // la face intérieure de la structure qui contient d : un tunnel de sortie
            if (target->type == kNodeCase && w.to.pin == kPinSelector) {
                for (const Diagram& f : target->frames) {
                    if (!f.values.isArray()) continue;
                    for (const Json& v : f.values.items()) add(v);
                }
            } else if (target->type == kNodeSubVi) {
                for (const Json& v : expectedValues(target->props["vi"].asString(), w.to.pin)) add(v);
            } else if (target->isStructure()) {
                const Tunnel* t = target->findTunnel(w.to.pin);
                if (!t || t->kind != "in" || t->indexing) continue;
                for (const Diagram& f : target->frames) followExpected(f, target->id, t->id, out);
            } else if (const BlockDef* b = project_.blocks.find(target->type)) {
                for (const PinDef& p : b->inputsFor(target->props)) {
                    if (p.id != w.to.pin) continue;
                    for (const Json& v : p.values) add(v);
                }
            }
        }
    }

    // Parcours en profondeur : un VI est analysé après les sous-VI qu'il appelle.
    void visit(const std::string& name)
    {
        int& st = state_[name];
        if (st != 0) return;
        st = 1;
        const Vi& vi = project_.vis.at(name);
        for (const std::string& callee : result_.vis[name].callees) {
            if (!project_.vis.count(callee)) continue;
            const int cs = state_[callee];
            if (cs == 1) {
                recursiveCalls_.insert({name, callee});   // callee est en cours d'analyse : récursion
                continue;
            }
            visit(callee);
        }
        analyzeVi(vi);
        state_[name] = 2;
    }

    void analyzeVi(const Vi& vi)
    {
        ViAnalysis& va = result_.vis[vi.name];
        viNodeIds_.clear();
        forEachNode(vi.diagram, [&](const Node& n) { viNodeIds_.insert(n.id); });
        conditional_ = &conditionalNodes_[vi.name];

        // Le type d'une variable « automatique » est le type commun de ce qu'on y écrit. Or ce qu'on
        // y écrit peut dépendre de ce qu'on y lit : on analyse, on élargit, et on recommence tant
        // qu'un type change. Un type ne peut que s'élargir (inconnu, puis entier, puis flottant) :
        // le nombre de passes est borné.
        std::size_t automatic = 0;
        for (const auto& kv : va.vars) automatic += kv.second.automatic ? 1 : 0;
        const std::size_t mark = result_.diagnostics.size();
        for (std::size_t pass = 0;; ++pass) {
            inferred_.clear();
            va.sequence.clear();
            for (auto& kv : va.vars) kv.second.surelyWritten = false;
            va.order = analyzeDiagram(vi, va, vi.diagram, nullptr, 0);
            bool widened = false;
            for (auto& kv : va.vars) {
                VarInfo& v = kv.second;
                const Type seen = v.automatic ? inferred_[kv.first] : Type::Unknown;
                if (seen == Type::Unknown) continue;
                const Type wider = isConcrete(v.type) ? unify(v.type, seen) : seen;
                if (wider != Type::Unknown && wider != v.type) {
                    v.type = wider;
                    widened = true;
                }
            }
            if (!widened || pass > 2 * automatic) break;
            result_.diagnostics.erase(result_.diagnostics.begin() + static_cast<std::ptrdiff_t>(mark), result_.diagnostics.end());
        }

        // Accès câblés : une lecture d'où ne part aucun fil ne lit rien, une écriture sans fil n'écrit rien.
        // Ce qui se trouve dans un cadre désactivé n'est pas généré : ni ses accès ni ses appels ne comptent.
        va.liveCallees.clear();
        std::map<std::string, int> alive;   // par variable : accès situés hors de tout cadre désactivé
        for (const auto& kv : va.nodes) {
            const NodeInfo& info = kv.second;
            if (info.dead) continue;
            if (!info.var.empty()) ++alive[info.var];
            if (info.kind == NodeKind::SubVi && !info.callee.empty() &&
                std::find(va.liveCallees.begin(), va.liveCallees.end(), info.callee) == va.liveCallees.end())
                va.liveCallees.push_back(info.callee);
            if (info.var.empty()) continue;
            if (info.kind == NodeKind::VarRead && info.usedOut.count("out")) ++va.vars[info.var].liveReads;
            if (info.kind == NodeKind::VarWrite && info.in.count("in") && info.in.at("in").connected) ++va.vars[info.var].liveWrites;
        }
        for (const auto& kv : va.vars) {
            if (kv.second.scope != "global") continue;
            result_.globals[kv.first].liveReads += kv.second.liveReads;
            result_.globals[kv.first].liveWrites += kv.second.liveWrites;
        }
        // Variable automatique restée sans type. Si une écriture y est câblée, c'est le plus souvent la
        // conséquence d'une erreur déjà signalée en amont ; sinon il faut le dire.
        bool errors = false;
        for (std::size_t k = mark; k < result_.diagnostics.size(); ++k)
            errors = errors || (result_.diagnostics[k].severity == "error" && result_.diagnostics[k].vi == vi.name);
        for (const auto& kv : va.vars) {
            const VarInfo& v = kv.second;
            if (!v.automatic || isConcrete(v.type)) continue;
            // Une variable locale sans aucun accès, ou dont tous les accès sont dans du code désactivé, ne
            // produit rien ; une sortie, elle, est dans la signature du VI : il lui faut un type.
            if (alive[kv.first] == 0 && v.scope != "out") continue;
            if (v.liveWrites == 0)
                error(vi.name, v.firstNode,
                      "Le type de la variable « " + v.name + " » est indéterminé : câblez une écriture, ou précisez son type dans ses propriétés.");
            else if (!errors)
                error(vi.name, v.firstNode,
                      "Le type de la variable « " + v.name + " » ne se déduit pas de ce qu'on y écrit, qui dépend d'elle-même : précisez-le dans ses propriétés.");
        }
        for (Terminal& t : va.iface.inputs) {
            const VarInfo& v = va.vars[t.id];
            t.read = v.liveReads > 0;
            t.written = v.liveWrites > 0;
        }
        for (Terminal& t : va.iface.outputs) {
            const VarInfo& v = va.vars[t.id];
            t.type = v.type;
            t.read = v.liveReads > 0;
            t.written = v.liveWrites > 0;
            // Une sortie qu'on lit, ou qu'aucune écriture ne remplace à coup sûr, part de sa valeur
            // initiale. Une entrée et sortie part de ce que l'appelant lui donne.
            t.needsInit = !t.inout && (v.liveReads > 0 || !v.surelyWritten);
        }
    }

    // Nature et broches d'un nœud.
    NodeInfo describe(const Vi& vi, const Node& n)
    {
        NodeInfo info;
        info.node = &n;
        if (n.type == kNodeVar) {
            const std::string id = n.props["var"].asString();
            const auto& vars = result_.vis[vi.name].vars;
            const auto it = vars.find(id);
            // Variable introuvable : le nœud garde sa broche (les fils qui y arrivent ne sont pas en
            // cause), mais info.var reste vide.
            const std::string name = it == vars.end() ? std::string() : it->second.name;
            if (it == vars.end()) error(vi.name, n.id, "Cette variable n'existe plus : choisissez-en une autre.");
            else info.var = id;
            if (isWrite(n)) {
                info.kind = NodeKind::VarWrite;
                info.inputs.push_back(makePin("in", name, Type::Any));
            } else {
                info.kind = NodeKind::VarRead;
                info.outputs.push_back(makePin("out", name, Type::Any));
            }
        } else if (n.type == kNodeComment) {
            info.kind = NodeKind::Comment;
        } else if (n.type == kNodeSubVi) {
            info.kind = NodeKind::SubVi;
            info.callee = n.props["vi"].asString();
            if (info.callee.empty()) {
                error(vi.name, n.id, "Ce sous-VI ne désigne aucun VI.");
            } else if (!project_.vis.count(info.callee)) {
                error(vi.name, n.id, "Sous-VI introuvable : « " + info.callee + " » n'existe pas dans le projet.");
            } else {
                if (info.callee == vi.name || recursiveCalls_.count({vi.name, info.callee}))
                    error(vi.name, n.id, "Appel récursif : un VI ne peut pas s'appeler lui-même, directement ou non (« " +
                                             info.callee + " »).");
                const ViInterface& ci = result_.vis[info.callee].iface;
                for (const Terminal& t : ci.inputs) {
                    PinDef p = makePin(t.id, t.name, t.type);
                    p.hasDefault = true;   // entrée non câblée : valeur initiale de la variable
                    p.def = t.def;
                    info.inputs.push_back(p);
                }
                for (const Terminal& t : ci.outputs) info.outputs.push_back(makePin(t.id, t.name, t.type));
            }
        } else if (n.type == kNodeCode) {
            info.kind = NodeKind::Code;
            describeCode(vi, info);
        } else if (n.isStructure()) {
            info.kind = n.type == kNodeWhile ? NodeKind::While
                        : n.type == kNodeFor ? NodeKind::For
                        : n.type == kNodeSequence ? NodeKind::Sequence
                        : n.type == kNodeDisable ? NodeKind::Disable
                        : n.type == kNodeTimed ? NodeKind::Timed
                        : n.type == kNodeTry ? NodeKind::Try
                        : NodeKind::Case;
            describeStructure(vi, info);
        } else if (const BlockDef* b = project_.blocks.find(n.type)) {
            info.kind = NodeKind::Block;
            info.block = b;
            info.inputs = b->inputsFor(n.props);     // le groupe répété, en autant d'exemplaires que le nœud en demande
            info.outputs = b->outputsFor(n.props);
            if (const PinDef* repeated = b->repeated()) {
                if (n.props.has(kPropRepeat)) {
                    const Json& asked = n.props[kPropRepeat];
                    const bool whole = asked.isNumber() && asked.asNumber() == static_cast<double>(asked.asInt(0));
                    if (!whole || asked.asInt(0) < 1 || asked.asInt(0) > repeated->repeatMax) {
                        // Les mots de l'éditeur (blocks.js, inputRange) : un bloc qui nomme ses exemplaires,
                        // ou dont le groupe a plusieurs entrées ou des sorties, parle de son groupe.
                        const int fixed = static_cast<int>(b->fixedInputs());
                        if (fixed + 1 == static_cast<int>(b->inputs.size()) && !b->repeatsOutputs() && !b->raw.has("repeatName"))
                            error(vi.name, n.id, "Le nombre d'entrées de « " + b->name + " » va de " + std::to_string(fixed + 1) + " à " +
                                                     std::to_string(fixed + repeated->repeatMax) + ".");
                        else
                            error(vi.name, n.id, "Le groupe d'entrées de « " + b->name + " » se répète de 1 à " +
                                                     std::to_string(repeated->repeatMax) + " fois.");
                    }
                }
            }
        } else {
            error(vi.name, n.id, "Bloc inconnu : « " + n.type + " ».");
        }
        return info;
    }

    // Broches d'un nœud de code C++ : celles qu'il déclare. Le nom d'une broche est celui de la variable
    // que le texte emploie : il lui faut la forme d'un nom C++, et ne ressembler à aucun autre du nœud.
    void describeCode(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        std::set<std::string> ids, names;
        const auto read = [&](const char* key, std::vector<PinDef>& list) {
            for (const Json& pj : n.props[key].items()) {
                const std::string id = pj["id"].asString();
                const std::string name = pj["name"].asString();
                if (id.empty() || !ids.insert(id).second) {
                    error(vi.name, n.id, "Une broche de ce nœud de code n'a pas d'identifiant qui lui soit propre.");
                    continue;
                }
                const Type type = parseType(pj["type"].asString());
                list.push_back(makePin(id, name, isConcrete(type) ? type : Type::Unknown));
                if (!isConcrete(type))
                    error(vi.name, n.id, "La broche « " + name + " » de ce nœud de code n'a pas de type de donnée.", id);
                if (!isPlainIdent(name))
                    error(vi.name, n.id,
                          "« " + name + " » ne peut pas nommer une broche de code C++ : il faut des lettres sans accent, des "
                          "chiffres ou « _ », sans chiffre en tête.",
                          id);
                else if (isCppReserved(name))
                    error(vi.name, n.id,
                          "« " + name + " » ne peut pas nommer une broche de code C++ : c'est un mot du langage, ou un nom que des "
                          "en-têtes courants redéfinissent.",
                          id);
                else if (!names.insert(name).second)
                    error(vi.name, n.id, "Deux broches de ce nœud de code portent le nom « " + name + " ».", id);
            }
        };
        read(kCodeInputs, info.inputs);
        read(kCodeOutputs, info.outputs);

        std::string text = n.props[kCodeText].asString();
        text.erase(std::remove(text.begin(), text.end(), '\r'), text.end());
        int line = 0;
        const std::string fault = codeTextFault(text, line);
        if (!fault.empty()) {
            error(vi.name, n.id, fault);
            result_.diagnostics.back().line = line;
        }
    }

    // Broches d'une structure, sur ses deux faces. Le type d'un tunnel se détermine à l'analyse.
    void describeStructure(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool isLoop = fl::isLoop(info.kind);
        const std::string what = structureName(info.kind);
        if (info.kind == NodeKind::For) {
            info.inputs.push_back(makePin(kPinCount, "N", Type::I32));
            info.innerSources.push_back(makePin(kPinCount, "N", Type::I32));
        }
        if (info.kind == NodeKind::Case) {
            info.caseKind = caseKindOf(n);
            const Type selector = info.caseKind == CaseKind::Bool ? Type::Bool : (info.caseKind == CaseKind::Int ? Type::I32 : Type::String);
            info.inputs.push_back(makePin(kPinSelector, "sélecteur", selector));
        }
        if (isLoop) info.innerSources.push_back(makePin(kPinIndex, "i", Type::I32));
        if (info.kind == NodeKind::While) info.innerSinks.push_back(makePin(kPinStop, "condition d'arrêt", Type::Bool));
        if (info.kind == NodeKind::Timed) {
            // Tout se câble à l'intérieur : ce que la boucle donne au début de chaque tour, et ce qu'elle
            // relit à la fin de chacun, pour que la période ou le nombre de tours puissent changer en route.
            info.innerSources.push_back(makePin(kPinElapsed, "temps écoulé (ms)", Type::F64));
            info.innerSources.push_back(makePin(kPinLate, "en retard", Type::Bool));
            info.innerSinks.push_back(makePin(kPinPeriod, "période (ms)", Type::F64));
            info.innerSinks.push_back(makePin(kPinTurns, "nombre de tours (N)", Type::I32));
            info.innerSinks.push_back(makePin(kPinReset, "remise à zéro", Type::Bool));
            info.innerSinks.push_back(makePin(kPinStop, "condition d'arrêt", Type::Bool));
        }
        if (info.kind == NodeKind::Try) {
            info.innerSources.push_back(makePin(kPinErrorCode, "code de l'erreur", Type::I32));
            info.innerSources.push_back(makePin(kPinErrorMessage, "message de l'erreur", Type::String));
            info.innerSinks.push_back(makePin(kPinRethrow, "relancer", Type::Bool));
            // Un cadre « En cas d'erreur » vide n'attrape rien : l'erreur poursuit son chemin.
            info.catches = n.frames.size() > kTryCatch && hasContent(n.frames[kTryCatch]);
        }

        bool misplaced = false;
        for (const Tunnel& t : n.tunnels) {
            if (t.indexing && !isLoop && !misplaced) {
                error(vi.name, n.id, "Un tunnel de " + what + " est indexé : l'indexation n'a de sens que sur une boucle.", t.id);
                misplaced = true;
            }
            if (t.kind == "in") {
                info.inputs.push_back(makePin(t.id, "tunnel d'entrée", Type::Any));
                info.innerSources.push_back(makePin(t.id, "tunnel d'entrée", Type::Any));
            } else if (t.kind == "out") {
                info.innerSinks.push_back(makePin(t.id, "tunnel de sortie", Type::Any));
                info.outputs.push_back(makePin(t.id, "tunnel de sortie", Type::Any));
            } else if (t.kind == "pass") {
                // Passage : un cadre d'une séquence y câble une valeur, les cadres suivants la lisent.
                // Il n'a pas de face extérieure.
                if (info.kind != NodeKind::Sequence) {
                    error(vi.name, n.id, "Un passage d'un cadre à l'autre n'a de sens que sur une séquence.", t.id);
                } else {
                    info.innerSinks.push_back(makePin(t.id, "passage entre cadres", Type::Any));
                    info.innerSources.push_back(makePin(t.id, "passage entre cadres", Type::Any));
                }
            } else if (!isLoop) {
                error(vi.name, n.id, "Un registre à décalage n'a de sens que sur une boucle.", t.id);
            } else {
                info.inputs.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.innerSources.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.innerSinks.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.outputs.push_back(makePin(t.id, "registre à décalage", Type::Any));
            }
        }
        info.innerIn.assign(n.frames.size(), {});
        info.innerReads.assign(n.frames.size(), {});
        info.frameOrder.assign(n.frames.size(), {});
        // Désactivation : le cadre Actif (0) ou le cadre Inactif (1) ; les deux quand le mode de build en décide.
        info.frameLive.assign(n.frames.size(), 1);
        if (info.kind == NodeKind::Disable && n.frames.size() == 2) {
            const std::string state = disableState(n);
            if (state == kDisableOn) info.frameLive[1] = 0;
            else if (state == kDisableOff) info.frameLive[0] = 0;
        }
    }

    // Analyse un diagramme : celui du VI (owner nul) ou le cadre « frame » de la structure « owner ».
    // Renvoie ses nœuds dans l'ordre d'exécution.
    std::vector<std::string> analyzeDiagram(const Vi& vi, ViAnalysis& va, const Diagram& d, NodeInfo* owner, std::size_t frame)
    {
        Scope scope;
        scope.owner = owner;
        const std::string ownerId = owner ? owner->node->id : std::string();

        // 1. Nature et broches de chaque nœud.
        std::map<std::string, const Node*> local;
        for (const Node& n : d.nodes) {
            va.nodes[n.id] = describe(vi, n);
            va.nodes[n.id].dead = deadDepth_ > 0;
            local[n.id] = &n;
        }

        // 2. Fils : extrémités dans ce diagramme, broches existantes, une seule source par destination.
        //    Dans un cadre, l'identifiant de la structure propriétaire désigne sa face intérieure.
        std::vector<const Wire*> edges;   // fils entre deux nœuds du diagramme : ils ordonnent l'exécution
        for (const Wire& w : d.wires) {
            const bool fromOwner = scope.owns(w.from.node);
            const bool toOwner = scope.owns(w.to.node);
            const bool fromHere = fromOwner || local.count(w.from.node);
            const bool toHere = toOwner || local.count(w.to.node);
            if (!fromHere || !toHere) {
                const std::string& lost = fromHere ? w.to.node : w.from.node;
                const std::string where = toHere ? w.to.node : (fromHere ? w.from.node : ownerId);
                error(vi.name, where,
                      viNodeIds_.count(lost)
                          ? "Fil relié à un bloc situé dans un autre cadre : pour traverser le bord d'une structure, un fil passe par un tunnel."
                          : "Fil relié à un bloc qui n'existe plus.",
                      "", w.id);
                continue;
            }
            NodeInfo& src = fromOwner ? *owner : va.nodes[w.from.node];
            NodeInfo& dst = toOwner ? *owner : va.nodes[w.to.node];
            const PinDef* op = findPin(fromOwner ? src.innerSources : src.outputs, w.from.pin);
            const PinDef* ip = findPin(toOwner ? dst.innerSinks : dst.inputs, w.to.pin);
            if (!op) {
                error(vi.name, w.from.node, "Fil relié à une sortie qui n'existe pas (ou plus) sur ce bloc.", w.from.pin, w.id);
                continue;
            }
            if (!ip) {
                error(vi.name, w.to.node, "Fil relié à une entrée qui n'existe pas (ou plus) sur ce bloc.", w.to.pin, w.id);
                continue;
            }
            const std::string key = w.to.node + "\n" + w.to.pin;
            if (scope.incoming.count(key)) {
                error(vi.name, w.to.node, "Plusieurs fils arrivent sur l'entrée « " + ip->name + " ».", w.to.pin, w.id);
                continue;
            }
            scope.incoming[key] = &w;
            (fromOwner ? src.innerUsed : src.usedOut).insert(w.from.pin);
            if (fromOwner && frame < src.innerReads.size()) src.innerReads[frame].insert(w.from.pin);
            if (!fromOwner && !toOwner) edges.push_back(&w);
        }

        // 3. Ordre d'exécution : tri topologique, de gauche à droite puis de haut en bas à égalité.
        std::vector<std::string> order;
        std::map<std::string, int> indegree;
        std::map<std::string, std::vector<std::string>> successors;
        for (const Node& n : d.nodes) indegree[n.id] = 0;
        for (const Wire* w : edges) {
            successors[w->from.node].push_back(w->to.node);
            ++indegree[w->to.node];
        }
        std::set<std::tuple<double, double, std::string>> ready;
        for (const Node& n : d.nodes)
            if (indegree[n.id] == 0) ready.insert(std::make_tuple(n.x, n.y, n.id));
        while (!ready.empty()) {
            const std::string id = std::get<2>(*ready.begin());
            ready.erase(ready.begin());
            order.push_back(id);
            for (const std::string& next : successors[id]) {
                if (--indegree[next] == 0) {
                    const Node* nn = local[next];
                    ready.insert(std::make_tuple(nn->x, nn->y, nn->id));
                }
            }
        }
        if (order.size() != d.nodes.size()) reportCycles(vi, d, order, edges);
        // Rang d'exécution, pour l'éditeur et pour le générateur. Un commentaire ne s'exécute pas : il n'en a pas.
        int rank = 0;
        for (const std::string& id : order)
            if (va.nodes[id].kind != NodeKind::Comment) va.sequence[id] = ++rank;

        // 4. Types, dans l'ordre d'exécution. Une structure analyse ses cadres à ce moment-là.
        for (const std::string& id : order) typeNode(vi, va, va.nodes[id], scope);

        // 5. Ce qui arrive sur la face intérieure de la structure propriétaire, pour ce cadre.
        if (owner) {
            std::map<std::string, InputInfo>& sinks = owner->innerIn[frame];
            for (const PinDef& pin : owner->innerSinks) sinks[pin.id] = connectionOf(va, ownerId, pin, scope);
        }
        return order;
    }

    // Signale les nœuds réellement pris dans une boucle (et non ceux qui en dépendent seulement).
    void reportCycles(const Vi& vi, const Diagram& d, const std::vector<std::string>& order, const std::vector<const Wire*>& edges)
    {
        std::set<std::string> rest;
        for (const Node& n : d.nodes) rest.insert(n.id);
        for (const std::string& id : order) rest.erase(id);
        bool changed = true;
        while (changed) {
            changed = false;
            for (auto it = rest.begin(); it != rest.end();) {
                bool feedsRest = false;
                for (const Wire* w : edges)
                    if (w->from.node == *it && rest.count(w->to.node)) feedsRest = true;
                if (!feedsRest) {
                    it = rest.erase(it);
                    changed = true;
                } else {
                    ++it;
                }
            }
        }
        for (const std::string& id : rest)
            error(vi.name, id, "Boucle de câblage : ce bloc dépend de son propre résultat. Le flot de données ne peut pas reboucler.");
    }

    Type sourceTypeOf(const ViAnalysis& va, const Endpoint& e, const Scope& scope) const
    {
        if (scope.owns(e.node)) {
            const auto it = scope.owner->innerOut.find(e.pin);
            return it == scope.owner->innerOut.end() ? Type::Unknown : it->second;
        }
        const auto nit = va.nodes.find(e.node);
        if (nit == va.nodes.end()) return Type::Unknown;
        const auto oit = nit->second.out.find(e.pin);
        return oit == nit->second.out.end() ? Type::Unknown : oit->second;
    }

    InputInfo connectionOf(const ViAnalysis& va, const std::string& nodeId, const PinDef& pin, const Scope& scope) const
    {
        InputInfo ii;
        ii.hasDefault = pin.hasDefault;
        ii.def = pin.def;
        const auto it = scope.incoming.find(nodeId + "\n" + pin.id);
        if (it != scope.incoming.end()) {
            ii.connected = true;
            ii.source = it->second->from;
            ii.sourceType = sourceTypeOf(va, ii.source, scope);
            ii.wire = it->second->id;
        }
        return ii;
    }

    // Désigne une entrée dans un message : « l'entrée « x » de « Racine carrée » ».
    static std::string inputName(const NodeInfo& info, const PinDef& pin)
    {
        switch (info.kind) {
            case NodeKind::VarWrite: return "la variable « " + pin.name + " »";
            case NodeKind::SubVi: return "l'entrée « " + pin.name + " » du sous-VI « " + info.callee + " »";
            case NodeKind::Block: return "l'entrée « " + pin.name + " » de « " + info.block->name + " »";
            case NodeKind::Code: return "l'entrée « " + pin.name + " » du nœud de code";
            default: break;
        }
        return "l'entrée « " + pin.name + " »";
    }

    void mismatch(const Vi& vi, const NodeInfo& info, const PinDef& pin, Type expected, Type got, const std::string& wireId)
    {
        error(vi.name, info.node->id,
              "Types incompatibles sur " + inputName(info, pin) + " : attendu " + typeLabel(expected) + ", reçu " +
                  typeLabel(got) + ".",
              pin.id, wireId);
    }

    void typeNode(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        switch (info.kind) {
            case NodeKind::Invalid:
            case NodeKind::Comment:
                return;

            case NodeKind::VarRead:
                info.out["out"] = info.var.empty() ? Type::Unknown : va.vars[info.var].type;
                return;

            case NodeKind::VarWrite: {
                const PinDef& pin = info.inputs[0];
                if (info.var.empty()) {
                    info.in["in"] = connectionOf(va, n.id, pin, scope);
                    return;
                }
                VarInfo& v = va.vars[info.var];
                InputInfo ii = connectionOf(va, n.id, pin, scope);
                ii.type = v.type;
                if (v.constant) {
                    error(vi.name, n.id, "« " + v.name + " » est une constante du projet : elle se lit, elle ne s'écrit pas.", "in", ii.wire);
                    info.in["in"] = ii;
                    return;
                }
                if (!ii.connected) {
                    report("warning", vi.name, n.id, "in", "",
                           "Rien n'est câblé sur cette écriture de « " + v.name + " » : elle ne change pas la variable.");
                } else {
                    if (!conditional_->count(n.id) && deadDepth_ == 0) v.surelyWritten = true;
                    if (isConcrete(ii.sourceType)) {
                        bool clash = false;
                        if (v.automatic && deadDepth_ == 0) {
                            // Le type se déduit de toutes les écritures : elles doivent s'accorder. Celles
                            // d'un cadre désactivé n'y participent pas : du code mis de côté ne change
                            // pas le type de ce qui s'exécute.
                            Type& seen = inferred_[info.var];
                            const Type common = seen == Type::Unknown ? ii.sourceType : unify(seen, ii.sourceType);
                            if (common == Type::Unknown) {
                                clash = true;
                                error(vi.name, n.id,
                                      "Types incompatibles sur la variable « " + v.name + " » : elle reçoit ailleurs " + typeLabel(seen) +
                                          ", ici " + typeLabel(ii.sourceType) + ".",
                                      "in", ii.wire);
                            } else {
                                seen = common;
                            }
                        }
                        if (!clash && isConcrete(ii.type)) {
                            if (!convertible(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                            else ii.coerced = ii.sourceType != ii.type;
                        }
                    }
                }
                info.in["in"] = ii;
                return;
            }

            case NodeKind::SubVi: {
                for (const PinDef& pin : info.inputs) {
                    InputInfo ii = connectionOf(va, n.id, pin, scope);
                    ii.type = pin.type;
                    if (ii.connected && isConcrete(ii.sourceType) && isConcrete(ii.type)) {
                        if (!convertible(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                        else ii.coerced = ii.sourceType != ii.type;
                    }
                    info.in[pin.id] = ii;
                }
                for (const PinDef& pin : info.outputs) info.out[pin.id] = pin.type;
                if (project_.vis.count(info.callee) && info.callee != vi.name && result_.hasErrors(info.callee))
                    error(vi.name, n.id, "Le sous-VI « " + info.callee + " » contient des erreurs.");
                return;
            }

            case NodeKind::Code: {
                for (const PinDef& pin : info.inputs) {
                    InputInfo ii = connectionOf(va, n.id, pin, scope);
                    ii.type = pin.type;
                    if (!ii.connected) {
                        error(vi.name, n.id, "L'entrée « " + pin.name + " » de ce nœud de code n'est pas câblée.", pin.id);
                    } else if (isConcrete(ii.sourceType) && isConcrete(ii.type)) {
                        if (!convertible(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                        else ii.coerced = ii.sourceType != ii.type;
                    }
                    info.in[pin.id] = ii;
                }
                for (const PinDef& pin : info.outputs) info.out[pin.id] = pin.type;
                return;
            }

            case NodeKind::Block:
                typeBlock(vi, va, info, scope);
                return;

            case NodeKind::While:
            case NodeKind::For:
            case NodeKind::Case:
            case NodeKind::Sequence:
            case NodeKind::Disable:
            case NodeKind::Timed:
            case NodeKind::Try:
                typeStructure(vi, va, info, scope);
                return;
        }
    }

    void typeBlock(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        // Entrées : connexions, puis résolution de T, la variable de type que partagent les broches
        // génériques du bloc. Une broche « any[] » lie T à l'élément du tableau câblé.
        Type generic = Type::Unknown;
        bool hasGeneric = false;
        bool numeric = false;
        bool conflict = false;
        // Élément par élément (« map », 0.15) : une entrée simple reçoit aussi un tableau de nombres, dont
        // chaque élément est traité comme la valeur attendue ; la sortie est un tableau de même forme. Les
        // tableaux reçus ont tous le même nombre de dimensions : extra le dit, entrée par entrée.
        const bool mapped = info.block->map;
        std::map<std::string, int> extra;
        std::set<std::string> badRank;   // entrées dont le tableau n'a pas le nombre de dimensions des autres : déjà signalées
        int mapRank = 0;
        // Toutes les entrées génériques attendent-elles la même chose (deux valeurs, deux tableaux) ?
        bool symmetric = true;
        int genericRank = -1;
        for (const PinDef& pin : info.inputs) {
            if (!isGeneric(pin.type)) continue;
            if (genericRank >= 0 && pin.type.rank != genericRank) symmetric = false;
            genericRank = pin.type.rank;
        }
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            if (!ii.connected && !ii.hasDefault)
                error(vi.name, n.id, "L'entrée « " + pin.name + " » de « " + info.block->name + " » n'est pas câblée.", pin.id);
            Type received = ii.sourceType;   // ce que voit la broche : l'élément d'un tableau reçu élément par élément
            if (mapped && ii.connected && isConcrete(received) && received.rank > 0 &&
                (received.base == Base::I32 || received.base == Base::F64)) {
                if (mapRank == 0) mapRank = received.rank;
                if (received.rank != mapRank) {
                    error(vi.name, n.id,
                          "Les tableaux câblés sur « " + info.block->name + " » doivent avoir le même nombre de dimensions (" +
                              std::to_string(mapRank) + " et " + std::to_string(received.rank) + " reçus).",
                          pin.id, ii.wire);
                    conflict = true;
                    badRank.insert(pin.id);
                    received = Type::Unknown;
                } else {
                    extra[pin.id] = received.rank;
                    received = Type(received.base, 0);
                }
            }
            if (isGeneric(pin.type)) {
                hasGeneric = true;
                if (pin.type.base == Base::Num) numeric = true;
                if (ii.connected && isConcrete(received)) {
                    const Type source = received;
                    const Type bound = source.rank >= pin.type.rank ? Type(source.base, source.rank - pin.type.rank) : Type::Unknown;
                    if (bound == Type::Unknown || (pin.type.base == Base::Num && !isNumeric(bound))) {
                        mismatch(vi, info, pin, pin.type, source, ii.wire);
                        conflict = true;
                    } else if (generic == Type::Unknown) {
                        generic = bound;
                    } else {
                        const Type u = unify(generic, bound);
                        if (u == Type::Unknown) {
                            // Ce que cette entrée devrait recevoir pour s'accorder avec les précédentes.
                            const Type expected(generic.base, generic.rank + pin.type.rank);
                            if (symmetric)
                                error(vi.name, n.id,
                                      std::string("Types incompatibles : les entrées de ce bloc doivent être de même nature (") +
                                          typeLabel(expected) + " et " + typeLabel(source) + " reçus).",
                                      pin.id, ii.wire);
                            else mismatch(vi, info, pin, expected, source, ii.wire);
                            conflict = true;
                        } else {
                            generic = u;
                        }
                    }
                }
            }
            info.in[pin.id] = ii;
        }
        if (conflict) generic = Type::Unknown;
        else if (hasGeneric && generic == Type::Unknown && numeric) generic = Type::F64;   // un bloc numérique travaille en flottant par défaut
        info.generic = generic;

        const auto resolved = [&](Type declared) {
            if (!isGeneric(declared)) return declared;
            return generic == Type::Unknown ? Type::Unknown : Type(generic.base, generic.rank + declared.rank);
        };
        for (const PinDef& pin : info.inputs) {
            InputInfo& ii = info.in[pin.id];
            ii.type = resolved(pin.type);
            // Un tableau reçu élément par élément : la broche en attend un de même forme, de son type.
            if (const auto it = extra.find(pin.id); it != extra.end() && isConcrete(ii.type)) ii.type = Type(ii.type.base, it->second);
            if (badRank.count(pin.id) || !ii.connected || !isConcrete(ii.sourceType) || !isConcrete(ii.type)) continue;
            if (!convertible(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
            else ii.coerced = ii.sourceType != ii.type;
        }
        info.mapRank = conflict ? 0 : mapRank;
        for (const PinDef& pin : info.outputs) {
            const Type t = resolved(pin.type);
            info.out[pin.id] = info.mapRank > 0 && isConcrete(t) ? Type(t.base, t.rank + info.mapRank) : t;
        }
    }

    // Cas d'une condition sur un entier ou une chaîne : chacun a ses valeurs, un seul est le cas par
    // défaut, et aucune valeur ne mène à deux cas.
    void checkCases(const Vi& vi, const NodeInfo& info)
    {
        const Node& n = *info.node;
        if (n.props.has("selector")) {
            const std::string declared = n.props["selector"].asString();
            if (declared != "bool" && declared != "int" && declared != "string")
                error(vi.name, n.id, "Le sélecteur de la condition (« selector ») est « bool », « int » ou « string ».");
        }
        if (info.caseKind == CaseKind::Bool) {
            bool valued = false;
            for (const Diagram& frame : n.frames) valued = valued || frame.values.size() > 0 || frame.isDefault;
            if (n.frames.size() != 2 || valued) error(vi.name, n.id, "Une condition sur un booléen a deux cas, Vrai et Faux.");
            return;
        }
        std::size_t defaults = 0;
        bool mixed = false;
        std::set<std::string> seen;
        for (std::size_t f = 0; f < n.frames.size(); ++f) {
            const Diagram& frame = n.frames[f];
            defaults += frame.isDefault ? 1 : 0;
            if (frame.values.size() == 0 && !frame.isDefault)
                error(vi.name, n.id, "Le cas n° " + std::to_string(f + 1) + " de la condition n'a aucune valeur.");
            for (const Json& v : frame.values.items()) {
                const bool ok = info.caseKind == CaseKind::String ? v.isString() : (v.isNumber() && v.asNumber() == static_cast<double>(v.asInt(0)));
                if (!ok) {
                    if (v.isString() || v.isNumber()) {
                        if (v.isNumber() && info.caseKind == CaseKind::Int)
                            error(vi.name, n.id, "La valeur " + caseValueText(v) + " d'un cas de la condition n'est pas un entier (32 bits).");
                        else mixed = true;
                    } else {
                        error(vi.name, n.id, "Une valeur d'un cas de la condition n'est ni un entier ni une chaîne.");
                    }
                    continue;
                }
                if (!seen.insert(v.dumpInline()).second)
                    error(vi.name, n.id, "La valeur " + caseValueText(v) + " mène à deux cas de la condition.");
            }
        }
        if (mixed) error(vi.name, n.id, "Les cas de la condition mêlent des entiers et des chaînes : le sélecteur est l'un ou l'autre.");
        if (defaults == 0)
            error(vi.name, n.id, "La condition n'a pas de cas par défaut : il en faut un quand le sélecteur est un entier ou une chaîne.");
        else if (defaults > 1) error(vi.name, n.id, "La condition a plusieurs cas par défaut : un seul peut l'être.");
    }

    void typeStructure(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        const std::string what = structureName(info.kind);

        // Sur une boucle, un tunnel peut indexer : un élément du tableau par itération en entrée, un
        // tableau de toutes les valeurs en sortie.
        const bool isLoop = fl::isLoop(info.kind);
        bool indexedInput = false;   // un tableau indexé fixe à lui seul le nombre d'itérations d'une boucle For
        for (const Tunnel& t : n.tunnels)
            if (isLoop && t.indexing && t.kind == "in" && scope.incoming.count(n.id + "\n" + t.id)) indexedInput = true;
        if (info.kind == NodeKind::Case) checkCases(vi, info);

        // a. Face extérieure : ce qui arrive sur le bord gauche.
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            const bool isCount = pin.id == kPinCount;
            if (isCount || pin.id == kPinSelector) {
                const std::string name = isCount ? "le nombre d'itérations (N) de la boucle For" : "le sélecteur de la condition";
                ii.type = pin.type;
                if (!ii.connected) {
                    if (isCount && indexedInput) {
                        // N non câblé : la boucle s'arrête à la fin du plus court des tableaux indexés.
                    } else {
                        error(vi.name, n.id,
                              isCount ? "Le nombre d'itérations (N) de la boucle For n'est pas câblé." : "Le sélecteur de la condition n'est pas câblé.",
                              pin.id);
                    }
                } else if (isConcrete(ii.sourceType)) {
                    if (!convertible(ii.sourceType, ii.type)) {
                        // Le sélecteur dit la nature des cas : un booléen pour Vrai et Faux, sinon des valeurs.
                        const bool selectable = !isCount && (ii.sourceType == Type::Bool || ii.sourceType == Type::I32 ||
                                                             ii.sourceType == Type::F64 || ii.sourceType == Type::String);
                        error(vi.name, n.id,
                              "Types incompatibles sur " + name + " : attendu " + typeLabel(ii.type) + ", reçu " + typeLabel(ii.sourceType) + "." +
                                  (selectable ? " Les cas de cette condition sont faits pour un autre type de sélecteur : changez-le dans ses propriétés." : ""),
                              pin.id, ii.wire);
                    } else {
                        ii.coerced = ii.sourceType != ii.type;
                    }
                }
            } else {
                ii.type = ii.sourceType;   // un tunnel prend le type de ce qu'il reçoit ; un registre est affiné plus bas
            }
            info.in[pin.id] = ii;
        }

        // b. Face intérieure : ce que les cadres peuvent lire.
        std::vector<const Tunnel*> passes;
        for (const PinDef& pin : info.innerSources) {
            const Tunnel* t = n.findTunnel(pin.id);
            const bool builtin = t == nullptr;   // borne propre à la structure : i, N, temps écoulé, code d'une erreur…
            if (!builtin && t && t->kind == "pass") {
                // Passage : son type est celui de ce qu'un cadre y câble, connu une fois ce cadre analysé (c.).
                info.innerOut[pin.id] = Type::Unknown;
                passes.push_back(t);
                continue;
            }
            Type type = builtin ? pin.type : info.in[pin.id].sourceType;
            if (!builtin && isLoop && t && t->indexing && t->kind == "in" && isConcrete(type)) {
                if (type.isArray()) {
                    type = type.element();
                } else {
                    error(vi.name, n.id,
                          "Un tunnel d'entrée indexé de " + what + " doit recevoir un tableau (reçu " + typeLabel(type) +
                              "). Pour passer la valeur telle quelle, désactivez l'indexation du tunnel.",
                          pin.id, info.in[pin.id].wire);
                    type = Type::Unknown;
                }
            }
            info.innerOut[pin.id] = type;
        }
        std::vector<const Tunnel*> shifts;
        if (isLoop) {
            for (const Tunnel& t : n.tunnels)
                if (t.kind == "shift") shifts.push_back(&t);
        }

        // c. Cadres. Le type d'un registre à décalage est le type commun de sa valeur initiale et de la
        //    valeur qu'on lui renvoie à droite, laquelle dépend du contenu de la boucle : on analyse, on
        //    élargit, et on recommence tant qu'un type change. Un type ne peut que s'élargir (inconnu,
        //    puis entier, puis flottant) : le nombre de passes est borné.
        //    Le cadre écarté d'une désactivation est analysé comme les autres, pour que l'éditeur en
        //    montre les types ; ses erreurs ne bloquent rien.
        const std::size_t mark = result_.diagnostics.size();
        for (std::size_t pass = 0;; ++pass) {
            info.innerUsed.clear();
            info.innerReads.assign(n.frames.size(), {});
            std::set<std::string> given;   // passages auxquels un cadre déjà analysé a donné leur valeur
            for (const Tunnel* t : passes) info.innerOut[t->id] = Type::Unknown;
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                info.innerIn[f].clear();
                const bool dead = !info.frameLive[f];
                deadDepth_ += dead ? 1 : 0;
                info.frameOrder[f] = analyzeDiagram(vi, va, n.frames[f], &info, f);
                deadDepth_ -= dead ? 1 : 0;
                // Les cadres d'une séquence s'analysent dans l'ordre où ils s'exécutent : ce que celui-ci
                // câble sur un passage se lit, avec son type, dans les cadres qui le suivent.
                for (const Tunnel* t : passes) {
                    const InputInfo& value = info.innerIn[f][t->id];
                    if (value.connected && given.insert(t->id).second) info.innerOut[t->id] = value.sourceType;
                }
            }
            bool widened = false;
            for (const Tunnel* t : shifts) {
                const InputInfo& next = info.innerIn[0][t->id];
                Type& current = info.innerOut[t->id];
                if (!next.connected || !isConcrete(next.sourceType)) continue;
                const Type wider = isConcrete(current) ? unify(current, next.sourceType) : next.sourceType;
                if (wider != Type::Unknown && wider != current) {
                    current = wider;
                    widened = true;
                }
            }
            if (!widened || pass > 2 * shifts.size()) break;
            result_.diagnostics.erase(result_.diagnostics.begin() + static_cast<std::ptrdiff_t>(mark), result_.diagnostics.end());
        }

        // d. Contrôles propres à chaque broche, et types visibles de l'extérieur.
        if (info.kind == NodeKind::While) {
            InputInfo& stop = info.innerIn[0][kPinStop];
            stop.type = Type::Bool;
            const bool keepGoing = continuesWhileTrue(n);
            if (!stop.connected) {
                error(vi.name, n.id,
                      keepGoing ? "La condition de la boucle While n'est pas câblée : la boucle continue tant qu'elle est vraie."
                                : "La condition d'arrêt de la boucle While n'est pas câblée.",
                      kPinStop);
            } else if (isConcrete(stop.sourceType) && stop.sourceType != Type::Bool) {
                error(vi.name, n.id,
                      std::string(keepGoing ? "La condition de la boucle While" : "La condition d'arrêt de la boucle While") +
                          " doit être un booléen (reçu " + typeLabel(stop.sourceType) + ").",
                      kPinStop, stop.wire);
            }
        }
        if (info.kind == NodeKind::Timed) typeTimed(vi, info);
        if (info.kind == NodeKind::Try) typeTry(vi, info);
        for (const Tunnel& t : n.tunnels) {
            if (t.kind == "in") {
                if (!info.in[t.id].connected && info.innerUsed.count(t.id))
                    error(vi.name, n.id, "Un tunnel d'entrée de " + what + " n'est pas câblé à l'extérieur.", t.id);
            } else if (t.kind == "out") {
                typeOutputTunnel(vi, info, t, what);
            } else if (t.kind == "pass") {
                if (info.kind == NodeKind::Sequence) typePassage(vi, info, t);
            } else if (isLoop) {
                typeShiftRegister(vi, info, t, what);
            }
        }
    }

    // Boucle cadencée : ce qu'elle relit à la fin de chaque tour. Seule la période est obligatoire ;
    // sans nombre de tours ni condition d'arrêt, la boucle tourne sans fin.
    void typeTimed(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const auto sink = [&](const char* pin, Type type, const std::string& name) {
            InputInfo& ii = info.innerIn[0][pin];
            ii.type = type;
            if (!ii.connected || !isConcrete(ii.sourceType)) return;
            if (!convertible(ii.sourceType, type))
                error(vi.name, n.id,
                      "Types incompatibles sur " + name + " de la boucle cadencée : attendu " + typeLabel(type) + ", reçu " +
                          typeLabel(ii.sourceType) + ".",
                      pin, ii.wire);
            else ii.coerced = ii.sourceType != type;
        };
        sink(kPinPeriod, Type::F64, "la période");
        sink(kPinTurns, Type::I32, "le nombre de tours (N)");
        sink(kPinReset, Type::Bool, "la remise à zéro");
        sink(kPinStop, Type::Bool, "la condition d'arrêt");
        if (!info.innerIn[0][kPinPeriod].connected)
            error(vi.name, n.id, "La période de la boucle cadencée n'est pas câblée : reliez-y une durée en millisecondes.", kPinPeriod);
    }

    // Gestion d'erreur : le code et le message de l'erreur, comme la borne « relancer », n'existent
    // que dans le cadre « En cas d'erreur ».
    void typeTry(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
            InputInfo& again = info.innerIn[f][kPinRethrow];
            again.type = Type::Bool;
            if (f == kTryCatch) {
                if (again.connected && isConcrete(again.sourceType) && again.sourceType != Type::Bool)
                    error(vi.name, n.id,
                          "La borne « relancer » de la gestion d'erreur doit recevoir un booléen (reçu " + typeLabel(again.sourceType) + ").",
                          kPinRethrow, again.wire);
                continue;
            }
            if (again.connected)
                error(vi.name, n.id, "La borne « relancer » de la gestion d'erreur ne se câble que dans le cadre « En cas d'erreur ».",
                      kPinRethrow, again.wire);
            for (const char* pin : {kPinErrorCode, kPinErrorMessage}) {
                if (f >= info.innerReads.size() || !info.innerReads[f].count(pin)) continue;
                error(vi.name, n.id, "Le code et le message d'une erreur ne se lisent que dans le cadre « En cas d'erreur » de la gestion d'erreur.", pin);
                break;
            }
        }
        if (n.frames.size() <= kTryFinally) return;
        if (!hasContent(n.frames[kTryBody]))
            report("warning", vi.name, n.id, "", "", "Le cadre « Essayer » de cette gestion d'erreur est vide : aucune erreur ne peut y être levée.");
        else if (!info.catches && !hasContent(n.frames[kTryFinally]))
            report("warning", vi.name, n.id, "", "",
                   "Cette gestion d'erreur n'attrape rien : ses cadres « En cas d'erreur » et « Dans tous les cas » sont vides.");
    }

    // Passage d'une séquence : la valeur qu'un cadre y câble, lue dans les cadres qui le suivent. Un
    // seul cadre la donne, et aucun cadre ne la lit avant qu'elle existe.
    void typePassage(const Vi& vi, NodeInfo& info, const Tunnel& t)
    {
        const Node& n = *info.node;
        std::size_t writers = 0;
        std::size_t writer = 0;
        const Type type = info.innerOut[t.id];   // celui de ce que lui câble le premier cadre qui le fait
        for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
            InputInfo& value = info.innerIn[f][t.id];
            value.type = type;   // le passage prend le type de ce qu'il reçoit, sans conversion
            if (value.connected && writers++ == 0) writer = f;
        }
        if (writers > 1)
            error(vi.name, n.id, "Un passage de la séquence est câblé dans plusieurs cadres : un seul lui donne sa valeur.", t.id);
        for (std::size_t f = 0; f < info.innerReads.size(); ++f) {
            if (!info.innerReads[f].count(t.id)) continue;
            if (writers == 0) {
                error(vi.name, n.id, "Un passage de la séquence est lu sans qu'aucun cadre lui donne sa valeur.", t.id);
            } else if (f < writer) {
                error(vi.name, n.id,
                      "Un passage de la séquence est lu dans le cadre " + std::to_string(f + 1) + ", avant le cadre " + std::to_string(writer + 1) +
                          " qui lui donne sa valeur : un fil ne remonte pas vers un cadre précédent.",
                      t.id);
            } else if (f == writer) {
                error(vi.name, n.id,
                      "Un passage de la séquence est lu dans le cadre " + std::to_string(f + 1) +
                          ", celui-là même qui lui donne sa valeur : il ne se lit que dans les cadres suivants.",
                      t.id);
            } else {
                continue;
            }
            break;   // une erreur par passage suffit
        }
    }

    // Tunnel de sortie : dernière valeur produite par une boucle, valeur du cas exécuté d'une
    // condition, valeur donnée par l'un des cadres d'une séquence, ou par le cadre retenu d'une
    // désactivation.
    void typeOutputTunnel(const Vi& vi, NodeInfo& info, const Tunnel& t, const std::string& what)
    {
        const Node& n = *info.node;
        if (info.kind == NodeKind::Try && info.innerIn.size() > kTryFinally) {
            typeTryOutput(vi, info, t);
            return;
        }
        const bool isLoop = fl::isLoop(info.kind);
        std::size_t wired = 0;       // cadres générés où le tunnel est câblé
        std::size_t live = 0;        // cadres générés
        Type common = Type::Unknown;
        Type first = Type::Unknown;
        Type clash = Type::Unknown;
        bool conflict = false;
        for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
            if (!info.frameLive[f]) continue;
            ++live;
            const InputInfo& ii = info.innerIn[f][t.id];
            if (!ii.connected) continue;
            ++wired;
            if (!isConcrete(ii.sourceType)) continue;
            if (common == Type::Unknown) {
                common = ii.sourceType;
                first = ii.sourceType;
            } else {
                const Type u = unify(common, ii.sourceType);
                if (u == Type::Unknown) {
                    conflict = true;
                    clash = ii.sourceType;
                } else {
                    common = u;
                }
            }
        }
        const bool used = info.usedOut.count(t.id) > 0;
        if (t.indexing && isLoop) {
            // Tunnel indexé : un tableau de la valeur de chaque itération.
            InputInfo& ii = info.innerIn[0][t.id];
            ii.type = ii.sourceType;
            Type result = Type::Unknown;
            if (!ii.connected) {
                if (used) error(vi.name, n.id, "Un tunnel de sortie de " + what + " n'est pas câblé à l'intérieur.", t.id);
            } else if (isConcrete(ii.sourceType)) {
                if (ii.sourceType.rank >= kMaxRank)
                    error(vi.name, n.id, "Un tunnel de sortie indexé de " + what + " produirait un tableau à trop de dimensions.", t.id, ii.wire);
                else result = ii.sourceType.arrayOf();
            }
            info.out[t.id] = result;
            return;
        }
        if (info.kind == NodeKind::Case) {
            const bool boolean = info.caseKind == CaseKind::Bool && n.frames.size() == 2;
            if (wired < live && (wired > 0 || used))
                error(vi.name, n.id,
                      boolean ? "Un tunnel de sortie de la condition doit être câblé dans les deux cas, Vrai et Faux."
                              : "Un tunnel de sortie de la condition doit être câblé dans tous ses cas.",
                      t.id);
            if (conflict)
                error(vi.name, n.id,
                      boolean ? std::string("Types incompatibles sur un tunnel de sortie de la condition : ") +
                                    typeLabel(info.innerIn[0][t.id].sourceType) + " dans le cas Vrai, " +
                                    typeLabel(info.innerIn[1][t.id].sourceType) + " dans le cas Faux."
                              : std::string("Types incompatibles sur un tunnel de sortie de la condition : ses cas y câblent ") +
                                    typeLabel(first) + " et " + typeLabel(clash) + ".",
                      t.id);
        } else if (info.kind == NodeKind::Sequence) {
            // Les cadres s'exécutent tous : un seul peut donner sa valeur au tunnel.
            if (wired > 1) error(vi.name, n.id, "Un tunnel de sortie de la séquence est câblé dans plusieurs cadres : un seul lui donne sa valeur.", t.id);
            else if (wired == 0 && used) error(vi.name, n.id, "Un tunnel de sortie de " + what + " n'est pas câblé à l'intérieur.", t.id);
        } else if (info.kind == NodeKind::Disable) {
            // Selon l'état, c'est l'un ou l'autre cadre qui s'exécute : chacun de ceux qui peuvent l'être doit le câbler.
            if (wired < live && (wired > 0 || used))
                error(vi.name, n.id,
                      live > 1 ? "Un tunnel de sortie de la structure de désactivation doit être câblé dans ses deux cadres, Actif et Inactif."
                               : std::string("Un tunnel de sortie de la structure de désactivation n'est pas câblé dans le cadre ") +
                                     (info.frameLive[0] ? "Actif" : "Inactif") + ", celui qui s'exécute.",
                      t.id);
            if (conflict)
                error(vi.name, n.id,
                      std::string("Types incompatibles sur un tunnel de sortie de la structure de désactivation : ") + typeLabel(first) +
                          " dans le cadre Actif, " + typeLabel(clash) + " dans le cadre Inactif.",
                      t.id);
        } else if (wired == 0 && used) {
            error(vi.name, n.id, "Un tunnel de sortie de " + what + " n'est pas câblé à l'intérieur.", t.id);
        }
        if (conflict) common = Type::Unknown;
        for (auto& sinks : info.innerIn) {
            InputInfo& ii = sinks[t.id];
            ii.type = common;
            ii.coerced = ii.connected && isConcrete(ii.sourceType) && isConcrete(common) && ii.sourceType != common;
        }
        info.out[t.id] = common;
    }

    // Tunnel de sortie d'une gestion d'erreur : « Essayer » lui donne sa valeur quand tout se passe
    // bien, « En cas d'erreur » quand ce cadre attrape une erreur. « Dans tous les cas » ne lui en
    // donne jamais : il s'exécute après l'un comme après l'autre.
    void typeTryOutput(const Vi& vi, NodeInfo& info, const Tunnel& t)
    {
        const Node& n = *info.node;
        const InputInfo& body = info.innerIn[kTryBody][t.id];
        const InputInfo& handler = info.innerIn[kTryCatch][t.id];
        const InputInfo& last = info.innerIn[kTryFinally][t.id];
        const bool used = info.usedOut.count(t.id) > 0;
        if (last.connected)
            error(vi.name, n.id,
                  "Un tunnel de sortie de la gestion d'erreur ne se câble pas dans le cadre « Dans tous les cas » : c'est « Essayer » "
                  "qui lui donne sa valeur, ou « En cas d'erreur » quand une erreur est attrapée.",
                  t.id, last.wire);
        if (!body.connected) {
            if (used || handler.connected)
                error(vi.name, n.id, "Un tunnel de sortie de la gestion d'erreur doit être câblé dans le cadre « Essayer ».", t.id);
        } else if (info.catches && !handler.connected) {
            error(vi.name, n.id,
                  "Un tunnel de sortie de la gestion d'erreur doit être câblé aussi dans le cadre « En cas d'erreur » : c'est la valeur "
                  "qu'il donne quand une erreur est attrapée.",
                  t.id);
        }
        Type common = Type::Unknown;
        bool conflict = false;
        for (const InputInfo* ii : {&body, &handler}) {
            if (!ii->connected || !isConcrete(ii->sourceType)) continue;
            const Type u = common == Type::Unknown ? ii->sourceType : unify(common, ii->sourceType);
            if (u == Type::Unknown) conflict = true;
            else common = u;
        }
        if (conflict) {
            error(vi.name, n.id,
                  "Types incompatibles sur un tunnel de sortie de la gestion d'erreur : " + typeLabel(body.sourceType) +
                      " dans le cadre « Essayer », " + typeLabel(handler.sourceType) + " dans le cadre « En cas d'erreur ».",
                  t.id);
            common = Type::Unknown;
        }
        for (auto& sinks : info.innerIn) {
            InputInfo& ii = sinks[t.id];
            ii.type = common;
            ii.coerced = ii.connected && isConcrete(ii.sourceType) && isConcrete(common) && ii.sourceType != common;
        }
        info.out[t.id] = common;
    }

    void typeShiftRegister(const Vi& vi, NodeInfo& info, const Tunnel& t, const std::string& what)
    {
        const Node& n = *info.node;
        const Type type = info.innerOut[t.id];
        InputInfo& next = info.innerIn[0][t.id];   // valeur renvoyée, à droite et à l'intérieur
        InputInfo& init = info.in[t.id];           // valeur initiale, à gauche et à l'extérieur
        next.type = type;
        init.type = type;
        if (!next.connected) {
            error(vi.name, n.id,
                  "Un registre à décalage de " + what + " n'est pas câblé à droite : reliez-y la valeur à reporter à l'itération suivante.",
                  t.id);
        } else if (!isConcrete(type)) {
            error(vi.name, n.id, "Le type d'un registre à décalage de " + what + " est indéterminé : câblez sa valeur initiale, à gauche.",
                  t.id);
        } else if (isConcrete(next.sourceType)) {
            if (!convertible(next.sourceType, type))
                error(vi.name, n.id,
                      "Types incompatibles sur un registre à décalage de " + what + " : valeur initiale " + typeLabel(type) +
                          ", valeur renvoyée " + typeLabel(next.sourceType) + ".",
                      t.id, next.wire);
            else next.coerced = next.sourceType != type;
        }
        if (init.connected && isConcrete(init.sourceType) && isConcrete(type)) init.coerced = init.sourceType != type;
        info.out[t.id] = type;
    }

    const Project& project_;
    ProjectAnalysis& result_;
    std::map<std::string, int> state_;   // 0 : à faire, 1 : en cours, 2 : fait
    std::set<std::pair<std::string, std::string>> recursiveCalls_;
    std::set<std::string> viNodeIds_;    // tous les nœuds du VI en cours d'analyse
    std::map<std::string, std::set<std::string>> conditionalNodes_;   // par VI : accès placés dans une boucle For ou une condition
    const std::set<std::string>* conditional_ = nullptr;              // ceux du VI en cours d'analyse
    std::map<std::string, Type> inferred_;   // passe en cours : type commun de ce qu'on écrit dans chaque variable automatique
    int deadDepth_ = 0;                      // > 0 : on analyse le cadre écarté d'une structure de désactivation
    std::map<std::string, std::vector<Json>> expected_;   // « VI\nvariable » : valeurs attendues par cette entrée
    std::set<std::string> expecting_;                     // celles dont le parcours est en cours
};

}  // namespace

ProjectAnalysis analyzeProject(const Project& project)
{
    ProjectAnalysis result;
    Analyzer analyzer(project, result);
    analyzer.run();
    return result;
}

}  // namespace fl
