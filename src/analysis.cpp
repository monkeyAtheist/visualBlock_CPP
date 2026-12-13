#include "analysis.h"

#include "formats.h"
#include "macros.h"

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
    if (macro >= 0) j.set("macro", macro);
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

namespace {
// Les lignes d'une liste de macros (0.28) : [sans FL_DEBUG, avec FL_DEBUG] chacune.
Json livesJson(const std::vector<std::pair<bool, bool>>& lives)
{
    Json out = Json::array();
    for (const auto& l : lives) {
        Json pair = Json::array();
        pair.push(l.first);
        pair.push(l.second);
        out.push(pair);
    }
    return out;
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
                if (t.repeats) {
                    // Entrée répétable (0.18) : comme l'entrée répétable d'un bloc, pour l'éditeur (blocks.js).
                    Json r = Json::object();
                    r.set("max", kViRepeatMax);
                    r.set("default", kViRepeatDefault);
                    tj.set("repeat", r);
                }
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
        if (!va.iface.form.empty()) iface.set("form", va.iface.form);   // forme variadique (0.22)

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
        // Désactivations selon une condition (0.25) : [sans FL_DEBUG, avec FL_DEBUG].
        Json conditions = Json::object();
        for (const auto& ck : va.conditions) {
            Json pair = Json::array();
            pair.push(ck.second.first);
            pair.push(ck.second.second);
            conditions.set(ck.first, pair);
        }
        if (!va.conditions.empty()) vj.set("conditions", conditions);
        if (!va.macroLive.empty()) vj.set("macroLive", livesJson(va.macroLive));
        visJson.set(kv.first, vj);
    }

    Json globalsJson = Json::object();
    for (const auto& gk : globals) globalsJson.set(gk.first, variableJson(gk.second));

    Json out = Json::object();
    out.set("diagnostics", diags);
    out.set("vis", visJson);
    out.set("globals", globalsJson);
    if (!macroLive.empty()) out.set("macroLive", livesJson(macroLive));
    return out;
}

const Terminal* ViInterface::repeatedInput() const
{
    for (const Terminal& t : inputs)
        if (t.repeats) return &t;
    return nullptr;
}

const Terminal* ViInterface::repeatedOutput() const
{
    for (const Terminal& t : outputs)
        if (t.repeats) return &t;
    return nullptr;
}

namespace {

const PinDef* findPin(const std::vector<PinDef>& pins, const std::string& id)
{
    for (const PinDef& p : pins)
        if (p.id == id) return &p;
    return nullptr;
}

// Une valeur de matrice, telle qu'un VI l'enregistre : un tableau de lignes de nombres, toutes de même
// longueur (0.19).
bool isMatrixValue(const Json& v)
{
    if (!v.isArray()) return false;
    std::size_t cols = 0;
    for (std::size_t i = 0; i < v.size(); ++i) {
        const Json& row = v.at(i);
        if (!row.isArray()) return false;
        if (i == 0) cols = row.size();
        else if (row.size() != cols) return false;
        for (const Json& x : row.items())
            if (!x.isNumber()) return false;
    }
    return true;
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
        // Les macros du projet, puis celles de chaque VI à leur suite, lues sans puis avec FL_DEBUG (0.28).
        projectWorlds_ = checkMacros("", project_.macros, predefinedMacros(project_.standard, false), predefinedMacros(project_.standard, true),
                                     result_.macroLive);
        // fl_globals.h, que les VI incluent après fl_macros.h, déclare toutes les globales : aucune ne peut
        // s'écrire comme une macro active du projet, quelle que soit la branche qui la définit.
        const std::set<std::string> projectNames = macroNames(project_.macros);
        for (const auto& gk : result_.globals) {
            const std::string bare = gk.second.ident.substr(gk.second.ident.rfind(':') + 1);
            if (projectNames.count(bare))
                error("", "", "La variable globale « " + gk.second.name + " » s'écrit « " + bare +
                                  " » en C++, comme une macro du projet : le #define la remplacerait dans le code. Renommez l'une ou l'autre.");
        }
        for (const auto& kv : project_.vis)
            viWorlds_[kv.first] = checkMacros(kv.first, kv.second.macros, projectWorlds_.first, projectWorlds_.second, result_.vis[kv.first].macroLive);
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
        for (const auto& kv : project_.vis) checkMacroClashes(kv.second);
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
            if (info.type == Type::Matrix && !isMatrixValue(g.def))
                error("", "", "La valeur initiale de la variable globale « " + g.name + " » n'est pas une matrice : ses lignes doivent avoir la même longueur.");
            if (g.name.empty()) error("", "", "Une variable globale du projet n'a pas de nom.");
            else if (!names.insert(g.name).second) error("", "", "Deux variables globales du projet portent le nom « " + g.name + " ».");
            const std::string base = variableIdent(g.name, "globale");
            std::string ident = base;
            for (int k = 2; !idents.insert(ident).second; ++k) ident = base + "_" + std::to_string(k);
            info.ident = "flg::" + ident;
            result_.globals[g.id] = info;
        }
    }

    // Macros du projet (vi vide) ou d'un VI (0.25) : un nom permis, une valeur d'une ligne. Depuis la 0.28,
    // la liste se lit dans l'ordre, ses directives emboîtées, deux fois : sans FL_DEBUG à partir de plain,
    // avec à partir de debug. Une macro n'est définie qu'une fois sur un même chemin, et une macro d'un VI
    // ne reprend pas le nom d'une macro du projet. Rend ce qui est défini au bout de la liste, dans les deux
    // mondes, et dit dans lives quelles lignes sont compilées.
    std::pair<MacroSet, MacroSet> checkMacros(const std::string& vi, const std::vector<Macro>& macros, const MacroSet& plain,
                                              const MacroSet& debug, std::vector<std::pair<bool, bool>>& lives)
    {
        const bool project = vi.empty();
        const std::string of = project ? "du projet" : "du VI";
        const auto what = [&](std::size_t k) {
            const Macro& m = macros[k];
            if (!m.isDefine()) return "Le #" + m.directive + " (ligne " + std::to_string(k + 1) + " des macros " + of + ")";
            return m.name.empty() ? "Une macro " + of + " (ligne " + std::to_string(k + 1) + ")" : "La macro « " + m.name + " » " + of;
        };
        for (std::size_t k = 0; k < macros.size(); ++k)
            for (const std::string& e : macroEntryErrors(macros[k], project_.standard)) macroDiag("error", vi, k, what(k) + " : " + e + ".");
        for (const auto& e : macroNestingErrors(macros)) macroDiag("error", vi, e.first, what(e.first) + " : " + e.second + ".");

        const MacroRun a = runMacros(macros, plain, project);
        const MacroRun b = runMacros(macros, debug, project);
        lives.clear();
        for (std::size_t k = 0; k < macros.size(); ++k) lives.push_back({a.live[k] != 0, b.live[k] != 0});
        // Une faute des deux lectures se dit une fois ; celle d'une seule, avec son mode.
        std::map<std::pair<std::size_t, std::string>, int> faults;
        for (const auto& f : a.faults) faults[f] |= 1;
        for (const auto& f : b.faults) faults[f] |= 2;
        for (const auto& f : faults) {
            std::string message = f.first.second;
            if (f.second == 1) message += " (sans FL_DEBUG : hors du mode Débogage)";
            if (f.second == 2) message += " (avec FL_DEBUG : en mode Débogage)";
            macroDiag("error", vi, f.first.first, message);
        }
        // #error : la compilation s'y arrêterait. Atteint dans les deux modes, c'est une erreur ; dans un
        // seul, un avertissement, qui laisse compiler dans l'autre.
        std::map<std::size_t, int> reached;
        for (const std::size_t k : a.errors) reached[k] |= 1;
        for (const std::size_t k : b.errors) reached[k] |= 2;
        for (const auto& r : reached) {
            const std::string text = trim(macros[r.first].value);
            const std::string message = "Le #error de la ligne " + std::to_string(r.first + 1) + " des macros " + of + " est atteint" +
                                        (r.second == 2 ? " en mode Débogage" : r.second == 1 ? " hors du mode Débogage" : "") +
                                        " : la compilation s'y arrêterait" + (text.empty() ? "." : " (« " + text + " »).");
            macroDiag(r.second == 3 ? "error" : "warning", vi, r.first, message);
        }
        return {a.defined, b.defined};
    }

    void macroDiag(const std::string& severity, const std::string& vi, std::size_t k, const std::string& message)
    {
        report(severity, vi, "", "", "", message);
        result_.diagnostics.back().macro = static_cast<int>(k);
    }

    // Le #define d'une macro remplace son nom partout dans le code : une variable du VI, ou une globale
    // qu'il emploie, ne peut pas porter le même nom en C++.
    void checkMacroClashes(const Vi& vi)
    {
        // Toutes les branches comptent : la macro que définit l'une ou l'autre remplacerait la variable.
        const std::set<std::string> projectNames = macroNames(project_.macros);
        std::set<std::string> macros = macroNames(vi.macros);
        macros.insert(projectNames.begin(), projectNames.end());
        if (macros.empty()) return;
        const ViAnalysis& va = result_.vis[vi.name];
        std::set<std::string> said;
        for (const auto& vk : va.vars) {
            const std::string& ident = vk.second.ident;
            const std::size_t colon = ident.rfind(':');
            const std::string bare = colon == std::string::npos ? ident : ident.substr(colon + 1);
            if (!macros.count(bare) || !said.insert(bare).second) continue;
            // Une globale qui s'écrit comme une macro du projet : déjà dite, au niveau du projet.
            if (colon != std::string::npos && projectNames.count(bare)) continue;
            error(vi.name, "", "La variable « " + vk.second.name + " » s'écrit « " + bare +
                                   " » en C++, comme une macro : le #define la remplacerait dans le code. Renommez l'une ou l'autre.");
        }
    }

    // Accès à une variable, avec sa position sur la feuille (les coordonnées d'un nœud sont relatives
    // au cadre qui le contient).
    // Un registre qui travaille sur une variable (0.20) compte pour deux accès, une lecture et une
    // écriture, portés par sa boucle à la hauteur du registre.
    struct Access {
        const Node* node;
        double x;
        double y;
        bool conditional;   // dans une boucle For, une condition ou un cadre lié au mode de build : peut ne pas s'exécuter
        std::string var;    // identifiant de la variable
        bool write;
    };

    void collectAccesses(const Diagram& d, double ox, double oy, bool conditional, ViAnalysis& va, std::vector<Access>& out)
    {
        for (const Node& n : d.nodes) {
            if (n.type == kNodeVar) out.push_back({&n, ox + n.x, oy + n.y, conditional, n.props["var"].asString(), isWrite(n)});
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
                              (n.type == kNodeDisable && disableState(n) != kDisableDebug && disableState(n) != kDisableMacro);
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const bool runs = sure || (n.type == kNodeTry && f == kTryFinally);
                collectAccesses(n.frames[f], ox + n.x, oy + n.y, conditional || !runs, va, out);
            }
            for (const Tunnel& t : n.tunnels) {
                if (t.var.empty() || t.kind != "shift") continue;
                const bool inside = conditional || !sure;   // une boucle For peut ne faire aucun tour
                out.push_back({&n, ox + n.x, oy + n.y + t.y, inside, t.var, false});
                out.push_back({&n, ox + n.x, oy + n.y + t.y, inside, t.var, true});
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
            if (declared == Type::Matrix && !isMatrixValue(v.def))
                error(vi.name, "", "La valeur initiale de la variable « " + v.name + " » n'est pas une matrice : ses lignes doivent avoir la même longueur.");
            va.vars[v.id] = info;
        }

        // Accès : décompte, et place de chaque variable (son accès le plus haut, puis le plus à gauche).
        std::map<std::string, std::tuple<double, double, std::string>> place;
        for (const Access& a : accesses) {
            if (a.conditional) conditional.insert(a.node->id);
            const std::string& id = a.var;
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
            ++(a.write ? v.writes : v.reads);
            if (v.scope == "global") ++(a.write ? result_.globals[id].writes : result_.globals[id].reads);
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
        // Une entrée répétable (0.18) et une sortie répétable (0.21) : une de chaque au plus par VI, et
        // des tableaux. Le type d'une sortie automatique n'est connu qu'après l'analyse de son diagramme :
        // c'est alors qu'on vérifie qu'il en est un (analyzeVi, à la mise à jour de l'interface).
        const Variable* repeated = nullptr;
        const Variable* repeatedOut = nullptr;
        for (const Variable& v : vi.variables) {
            if (!v.repeat) continue;
            const std::string& node = va.vars[v.id].firstNode;
            const bool out = v.scope == "out";
            if (v.scope != "in" && !out)
                error(vi.name, node, "« " + v.name + " » ne peut pas être répétable : seules une entrée et une sortie du VI le sont "
                                     "(ni une entrée et sortie, ni une variable locale).");
            else if (!out && !va.vars[v.id].type.isArray())
                error(vi.name, node, "L'entrée répétable « " + v.name + " » doit être un tableau : le VI y lit les valeurs reçues, "
                                     "une par entrée de l'appel.");
            else if (out && isConcrete(va.vars[v.id].type) && !va.vars[v.id].type.isArray())
                error(vi.name, node, notArrayOutput(v.name));
            else if (out && repeatedOut)
                error(vi.name, node, "Un VI n'a qu'une sortie répétable : « " + repeatedOut->name + " » et « " + v.name + " » le sont toutes deux.");
            else if (!out && repeated)
                error(vi.name, node, "Un VI n'a qu'une entrée répétable : « " + repeated->name + " » et « " + v.name + " » le sont toutes deux.");
            else
                (out ? repeatedOut : repeated) = &v;
        }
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
            t.repeats = &v == repeated || &v == repeatedOut;
            if (v.scope != "out") va.iface.inputs.push_back(t);
            if (v.scope != "in") va.iface.outputs.push_back(t);
        }
        // Forme de la fonction (0.22) : celle de l'entrée répétable, ou de la sortie répétable seule. Le
        // VI principal reçoit ses valeurs de la ligne de commande, en un tableau ; la liste variable du C
        // ne transmet que des scalaires que le C sait promouvoir.
        const Variable* carrier = repeated ? repeated : repeatedOut;
        va.iface.form = carrier ? carrier->form : std::string();
        if (!va.iface.form.empty()) {
            const std::string& node = va.vars[carrier->id].firstNode;
            const Type element = va.vars[carrier->id].type.element();
            if (vi.name == project_.mainVi) {
                error(vi.name, node, "Le VI principal reçoit ses valeurs de la ligne de commande, en un tableau : « " + carrier->name +
                                         " » y garde la forme tableau.");
                va.iface.form.clear();
            } else if (va.iface.form == "c" && repeated && element != Type::Bool && element != Type::I32 && element != Type::F64) {
                error(vi.name, node, "La liste variable du C ne transmet que des entiers, des flottants et des booléens : les valeurs de « " +
                                         carrier->name + " » sont de type " + typeLabel(element) +
                                         ". Choisissez la forme tableau ou le modèle variadique.");
                va.iface.form.clear();
            }
        }
        // L'entrée répétable vient la dernière, et la sortie répétable aussi : l'appel s'étire par le bas,
        // comme Additionner.
        std::stable_partition(va.iface.inputs.begin(), va.iface.inputs.end(), [](const Terminal& t) { return !t.repeats; });
        std::stable_partition(va.iface.outputs.begin(), va.iface.outputs.end(), [](const Terminal& t) { return !t.repeats; });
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
            // Registre sur une variable (0.20) : il la lit si sa valeur sert, dedans ou après la boucle, et
            // il y écrit si une autre valeur que la sienne lui revient à droite.
            for (const auto& rv : info.registerVars) {
                const auto var = va.vars.find(rv.second);
                if (var == va.vars.end()) continue;
                ++alive[rv.second];
                if (info.innerUsed.count(rv.first) || info.usedOut.count(rv.first)) ++var->second.liveReads;
                if (info.innerIn.empty()) continue;
                const auto next = info.innerIn[0].find(rv.first);
                if (next != info.innerIn[0].end() && next->second.connected &&
                    !(next->second.source.node == info.node->id && next->second.source.pin == rv.first))
                    ++var->second.liveWrites;
            }
            // Nœuds d'arguments (0.22) : « Argument suivant » et « Nombre d'arguments » lisent l'entrée
            // répétable ; « Écrire l'argument suivant », câblé, écrit dans la sortie répétable.
            if (!info.argVar.empty() && va.vars.count(info.argVar)) {
                ++alive[info.argVar];
                const bool input = va.iface.repeatedInput() && va.iface.repeatedInput()->id == info.argVar;
                if ((info.kind == NodeKind::ArgNext || info.kind == NodeKind::ArgCount) && input) ++va.vars[info.argVar].liveReads;
                if (info.kind == NodeKind::ArgWrite && info.in.count("in") && info.in.at("in").connected) ++va.vars[info.argVar].liveWrites;
            }
            if (info.var.empty()) continue;
            const bool liveRead = info.kind == NodeKind::VarRead && info.usedOut.count("out");
            const bool liveWrite = info.kind == NodeKind::VarWrite && info.in.count("in") && info.in.at("in").connected;
            if (liveRead) ++va.vars[info.var].liveReads;
            if (liveWrite) ++va.vars[info.var].liveWrites;
            // Sous la liste du C (0.22), un accès câblé à l'entrée ou à la sortie répétable la prendrait pour
            // un tableau ; un accès sans fil, qui ne fait rien, reste permis : il donne accès à ses propriétés.
            if (liveRead || liveWrite) refuseListAccess(vi, *info.node, info.var, liveRead ? "out" : "in");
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
            // Sortie répétable (0.21) : un tableau, dont l'appel montre les éléments un par un. Une sortie
            // automatique dont on ne connaît pas le type a déjà son erreur ; une autre qui n'est pas un
            // tableau cesse d'être répétable, pour que ses appels ne disent pas une seconde fois la même chose.
            if (t.repeats && !t.type.isArray()) {
                if (isConcrete(t.type)) error(vi.name, v.firstNode, notArrayOutput(v.name));
                t.repeats = false;
                if (!va.iface.repeatedInput()) va.iface.form.clear();
            }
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
        } else if (n.type == kNodeArgCount || n.type == kNodeArgNext || n.type == kNodeArgWrite) {
            describeArgs(vi, info);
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
                // Un seul nombre d'exemplaires pour l'appel : celui de l'entrée répétable, que suit la sortie
                // répétable, une sortie en face de chaque entrée ; ou celui de la sortie répétable seule.
                const Terminal* carrier = nullptr;
                for (const Terminal& t : ci.inputs)
                    if (t.repeats) carrier = &t;
                const bool paired = carrier != nullptr;
                for (const Terminal& t : ci.outputs)
                    if (t.repeats && !carrier) carrier = &t;
                const int count = carrier ? viRepeatCount(vi, n, *carrier, info.callee, !paired) : 0;
                for (const Terminal& t : ci.inputs) {
                    if (t.repeats) {
                        // Entrée répétable (0.18) : une broche par élément, autant que le nœud en demande ;
                        // non câblée, elle prend l'élément de même rang de la valeur initiale, ou zéro.
                        for (int k = 1; k <= count; ++k) {
                            PinDef p = makePin(repeatedPinId(t.id, k), repeatedPinName(t.name, k), t.type.element());
                            p.hasDefault = true;
                            if (t.def.isArray() && static_cast<std::size_t>(k - 1) < t.def.size()) p.def = t.def.at(static_cast<std::size_t>(k - 1));
                            p.origin = t.id;
                            p.copy = k;
                            p.repeats = true;
                            info.inputs.push_back(p);
                        }
                        continue;
                    }
                    PinDef p = makePin(t.id, t.name, t.type);
                    p.hasDefault = true;   // entrée non câblée : valeur initiale de la variable
                    p.def = t.def;
                    info.inputs.push_back(p);
                }
                for (const Terminal& t : ci.outputs) {
                    if (t.repeats) {
                        // Sortie répétable (0.21) : une broche par élément du tableau que rend le VI, au-delà
                        // de sa taille la valeur nulle du type, comme « Indexer un tableau ».
                        for (int k = 1; k <= count; ++k) {
                            PinDef p = makePin(repeatedPinId(t.id, k), repeatedPinName(t.name, k), t.type.element());
                            p.origin = t.id;
                            p.copy = k;
                            p.repeats = true;
                            info.outputs.push_back(p);
                        }
                        continue;
                    }
                    info.outputs.push_back(makePin(t.id, t.name, t.type));
                }
            }
        } else if (n.type == kNodeCode) {
            info.kind = NodeKind::Code;
            describeCode(vi, info);
        } else if (n.type == kNodeProp || n.type == kNodeMethod) {
            describeMember(vi, info);
        } else if (n.type == kNodeFormat || n.type == kNodePrintf || n.type == kNodeScan) {
            describeFormat(vi, info);
        } else if (n.type == kNodeMacro) {
            describeMacro(vi, info);
        } else if (n.type == kNodeMacroCall) {
            describeMacroCall(vi, info);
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
            for (const ParamDef& p : b->params)
                if (p.type == Type::Matrix && !isMatrixValue(n.props.has(p.id) ? n.props[p.id] : p.def))
                    error(vi.name, n.id, "Les lignes de cette matrice n'ont pas toutes la même longueur.");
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

    // Sous la forme « liste variable du C » (0.22), l'entrée répétable n'est pas un tableau du VI, ni la
    // sortie répétable : le VI lit l'une et écrit l'autre par les nœuds d'arguments.
    bool refuseListAccess(const Vi& vi, const Node& n, const std::string& varId, const std::string& pin = std::string())
    {
        const ViInterface& iface = result_.vis[vi.name].iface;
        if (iface.form != "c") return false;
        const Terminal* in = iface.repeatedInput();
        const Terminal* out = iface.repeatedOutput();
        if (in && in->id == varId)
            error(vi.name, n.id, "Sous la forme « liste variable du C », « " + in->name + " » ne se lit pas comme un tableau : « Argument suivant » "
                                 "donne ses valeurs une à une, et « Nombre d'arguments » leur nombre.", pin);
        else if (out && out->id == varId)
            error(vi.name, n.id, "Sous la forme « liste variable du C », « " + out->name + " » ne s'écrit pas comme un tableau : « Écrire "
                                 "l'argument suivant » en écrit les éléments un à un, à l'adresse que l'appel a donnée.", pin);
        else
            return false;
        return true;
    }

    // Nœuds d'arguments (0.22) : le nombre de valeurs de l'entrée répétable du VI (ou de ses sorties
    // répétables, s'il n'a qu'elles), la valeur suivante, l'écriture de la sortie suivante. Le type de
    // l'élément d'une sortie automatique se lit à chaque passe de l'analyse.
    void describeArgs(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const ViAnalysis& va = result_.vis[vi.name];
        const Terminal* in = va.iface.repeatedInput();
        const Terminal* out = va.iface.repeatedOutput();
        const auto elementOf = [&](const Terminal* t) {
            const auto it = va.vars.find(t->id);
            return it == va.vars.end() ? Type::Unknown : it->second.type.element();
        };
        if (n.type == kNodeArgCount) {
            info.kind = NodeKind::ArgCount;
            info.outputs.push_back(makePin("out", "nombre", Type::I32));
            const Terminal* t = in ? in : out;
            if (!t)
                error(vi.name, n.id, "« Nombre d'arguments » compte les valeurs de l'entrée répétable du VI, ou ses sorties répétables : "
                                     "ce VI n'en a pas.");
            else if (!in && va.iface.form.empty())
                error(vi.name, n.id, "« Nombre d'arguments » ne connaît pas le nombre de sorties de l'appel : sous la forme tableau, le VI "
                                     "rend un tableau sans le savoir. Choisissez la liste variable du C ou le modèle variadique pour « " +
                                     t->name + " ».");
            else
                info.argVar = t->id;
        } else if (n.type == kNodeArgNext) {
            info.kind = NodeKind::ArgNext;
            info.outputs.push_back(makePin("out", "valeur", in ? elementOf(in) : Type::Unknown));
            if (!in) error(vi.name, n.id, "« Argument suivant » lit l'entrée répétable du VI : ce VI n'en a pas.");
            else info.argVar = in->id;
        } else {
            info.kind = NodeKind::ArgWrite;
            info.inputs.push_back(makePin("in", "valeur", out ? elementOf(out) : Type::Unknown));
            if (!out) error(vi.name, n.id, "« Écrire l'argument suivant » écrit la sortie répétable du VI : ce VI n'en a pas.");
            else info.argVar = out->id;
        }
    }

    // Nœud de propriétés ou de méthode (0.19) : un bloc fait pour lui, d'après ce que le type de valeur
    // offre (classes de la bibliothèque). Son entrée « o » reçoit la valeur ; un nœud de propriétés a une
    // sortie par propriété choisie (props.items), calculée par sa propre expression ; un nœud de méthode,
    // les entrées et les sorties de la méthode (props.method). Il passe ensuite pour un bloc ordinaire :
    // typage, conversions, code.
    void describeMember(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool method = n.type == kNodeMethod;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        const std::string asked = n.props["class"].asString();
        const ClassDef* c = project_.blocks.findClass(parseType(asked));
        if (!c) {
            b->id = method ? "method" : "prop";
            b->name = method ? "Méthode" : "Propriétés";
            b->inputs.push_back(makePin("o", "valeur", Type::Any));
            info.inputs = b->inputs;
            error(vi.name, n.id,
                  std::string(method ? "Ce nœud de méthode" : "Ce nœud de propriétés") + " ne désigne aucun type de valeur qui en ait (« " +
                      asked + " ») : une matrice ou un complexe.");
            return;
        }
        b->category = c->category;
        for (const Json& inc : c->raw["includes"].items()) b->includes.push_back(inc.asString());
        b->inputs.push_back(makePin("o", c->noun, c->type));
        if (!method) {
            b->id = "prop";
            b->name = "Propriétés " + c->of;
            std::set<std::string> seen;
            for (const Json& item : n.props["items"].items()) {
                const std::string id = item.asString();
                const MemberDef* m = c->property(id);
                if (!m) {
                    error(vi.name, n.id, "« " + id + " » n'est pas une propriété " + c->of + ".");
                    continue;
                }
                if (!seen.insert(id).second) {
                    error(vi.name, n.id, "La propriété « " + m->name + " » figure deux fois sur ce nœud.");
                    continue;
                }
                PinDef out = m->outputs[0];
                out.id = id;
                out.name = m->name;
                out.expr = m->expr;
                b->outputs.push_back(out);
            }
            if (n.props["items"].size() == 0) error(vi.name, n.id, "Ce nœud de propriétés n'en montre aucune : choisissez-en une.");
        } else {
            const std::string id = n.props["method"].asString();
            const MemberDef* m = c->method(id);
            b->id = "method." + (m ? id : std::string("aucune"));
            b->name = m ? m->name : "Méthode " + c->of;
            if (!m) {
                error(vi.name, n.id,
                      id.empty() ? "Ce nœud de méthode n'en désigne aucune : choisissez-en une."
                                 : "« " + id + " » n'est pas une méthode " + c->of + ".");
            } else {
                for (const PinDef& p : m->inputs) b->inputs.push_back(p);
                b->outputs = m->outputs;
                b->expr = m->expr;
            }
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Nœuds de format (0.24) : un bloc fait d'après leur format, une broche par conversion, du type qu'elle
    // demande. Un format faux est signalé ; les conversions lues avant la faute gardent leurs broches, et
    // leurs fils, le temps de le corriger. Le gabarit appelle le runtime (fl_text.h) : flrt::format,
    // flrt::print_format ou flrt::scan, avec le format en littéral, déjà vérifié.
    void describeFormat(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool scan = n.type == kNodeScan;
        const bool print = n.type == kNodePrintf;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->id = n.type;
        b->name = scan ? "Lire selon un format" : print ? "Afficher selon un format" : "Formater";
        b->category = print ? "Console" : "Chaîne";
        b->includes.push_back("\"fl_text.h\"");
        ParsedFormat f;
        std::string err;
        if (!parseFormat(n.props["format"].asString(), scan, f, err))
            error(vi.name, n.id, "Le format de « " + b->name + " » n'est pas valable : " + err + ".");
        // Une conversion écrite deux fois porte son rang dans le nom de sa broche : « %d (1) », « %d (2) ».
        std::map<std::string, int> seen, total;
        for (const FormatConv& c : f.convs)
            if (c.assign) ++total[c.spec];
        std::vector<std::string> args;
        int k = 0;
        for (const FormatConv& c : f.convs) {
            if (!c.assign) continue;
            ++k;
            const std::string id = "v" + std::to_string(k);
            const std::string name = total[c.spec] > 1 ? c.spec + " (" + std::to_string(++seen[c.spec]) + ")" : c.spec;
            PinDef p = makePin(id, name, c.type);
            if (scan) {
                b->outputs.push_back(p);
                args.push_back("$" + id);
            } else {
                b->inputs.push_back(p);
                // %c reçoit le code d'un caractère, écrit en UTF-8 ; %u, %o, %x et %X attendent un non signé.
                args.push_back(c.letter == 'c' ? "flrt::char_of($" + id + ")"
                               : std::string("uoxX").find(c.letter) != std::string::npos ? "static_cast<uint32_t>($" + id + ")"
                                                                                       : "$" + id);
            }
        }
        // Le littéral passe dans un gabarit, où « $ » s'écrit « $$ ».
        const auto literal = [](const std::string& text) {
            std::string out;
            for (const char ch : cppStringLiteral(text)) {
                if (ch == '$') out += '$';
                out += ch;
            }
            return out;
        };
        std::string plain;   // sans conversion : le texte, « %% » réduit
        for (std::size_t i = 0; i < f.text.size(); ++i) {
            plain += f.text[i];
            if (f.text[i] == '%' && i + 1 < f.text.size() && f.text[i + 1] == '%') ++i;
        }
        std::string tail;
        for (const std::string& a : args) tail += ", " + a;
        if (scan) {
            b->inputs.insert(b->inputs.begin(), makePin("s", "texte", Type::String));
            b->outputs.push_back(makePin("n", "lus", Type::I32));
            b->outputs.push_back(makePin("rest", "reste", Type::String));
            b->code.push_back("$n = flrt::scan($s, " + literal(f.text) + ", $rest" + tail + ");");
        } else if (print) {
            b->code.push_back(args.empty() ? "flrt::write_text(" + literal(plain) + ");"
                                           : "flrt::print_format(" + literal(f.text) + tail + ");");
        } else {
            b->outputs.push_back(makePin("out", "chaîne", Type::String));
            b->expr = args.empty() ? "std::string(" + literal(plain) + ")" : "flrt::format(" + literal(f.text) + tail + ")";
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Valeur d'une macro (0.25) : un bloc fait pour elle, une sortie du type de sa valeur, que le code lit par
    // le nom de la macro, entre parenthèses : une valeur comme « 4 + 4 » reste un tout. La macro est celle du
    // VI, à défaut celle du projet ; désactivée, sans valeur ou d'une valeur qui n'est pas un littéral, elle
    // ne se lit pas.
    void describeMacro(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->id = "macro";
        b->category = "Constantes";
        const std::string name = n.props["name"].asString();
        b->name = name.empty() ? "Valeur d'une macro" : "Valeur de " + name;
        Type type = Type::Unknown;
        const MacroDef* def = name.empty() ? nullptr : macroInBothModes(vi, n, name);
        if (name.empty()) {
            error(vi.name, n.id, "Ce nœud ne désigne aucune macro : choisissez-en une dans ses propriétés.");
        } else if (!def) {
            // Dit par macroInBothModes.
        } else if (def->function) {
            error(vi.name, n.id, "« " + name + " » est une macro-fonction : elle s'appelle, par le bloc « Appeler une macro », elle ne se lit pas.");
        } else if (trim(def->value).empty()) {
            error(vi.name, n.id, "La macro « " + name + " » n'a pas de valeur : elle se teste (defined), elle ne se lit pas.");
        } else {
            // La valeur peut changer avec le mode Débogage, pas son type : le fil qui en part n'en a qu'un.
            const auto& worlds = viWorlds_[vi.name];
            type = macroValueType(worlds.first.at(name).value, worlds.first);
            const Type other = macroValueType(worlds.second.at(name).value, worlds.second);
            if (type == Type::Unknown || other == Type::Unknown) {
                const std::string& bad = type == Type::Unknown ? worlds.first.at(name).value : worlds.second.at(name).value;
                error(vi.name, n.id, "La valeur de la macro « " + name + " » (« " + bad +
                                         " ») n'est ni un nombre, ni une chaîne, ni un booléen : elle ne se lit pas dans le diagramme.");
                type = Type::Unknown;
            } else if (type != other) {
                error(vi.name, n.id, "La macro « " + name + " » n'a pas le même type de valeur avec et sans le mode Débogage (" + typeLabel(type) +
                                         ", " + typeLabel(other) + ") : le fil qui en part n'en a qu'un.");
                type = Type::Unknown;
            }
        }
        b->outputs.push_back(makePin("out", name.empty() ? "valeur" : name, type));
        // Recopiée chez les blocs qui la lisent, comme une constante ; entre parenthèses, pour qu'une
        // valeur comme « 4 + 2 » ne se mêle pas à l'expression qui l'emploie.
        b->isInline = true;
        if (type != Type::Unknown) b->expr = type == Type::String ? "std::string(" + name + ")" : "(" + name + ")";
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // La macro « name », vue par le VI au bout de ses macros (0.28) : définie avec et sans FL_DEBUG, celle
    // de la lecture sans. Sinon nul, et l'erreur est dite : inconnue, désactivée, dans une branche jamais
    // compilée, ou dans un seul des deux modes.
    const MacroDef* macroInBothModes(const Vi& vi, const Node& n, const std::string& name)
    {
        const auto& worlds = viWorlds_[vi.name];
        const auto a = worlds.first.find(name);
        const auto b = worlds.second.find(name);
        const bool inA = a != worlds.first.end() && !a->second.predefined;
        const bool inB = b != worlds.second.end() && !b->second.predefined;
        if (inA && inB) return &a->second;
        if (inA || inB) {
            error(vi.name, n.id, "La macro « " + name + " » n'est définie " + (inA ? "que hors du mode Débogage" : "qu'en mode Débogage") +
                                     " : dans l'autre mode, ce bloc ne compilerait pas. Définissez-la dans les deux branches de sa condition.");
            return nullptr;
        }
        bool inactive = false, written = false;
        for (const std::vector<Macro>* list : {&project_.macros, &vi.macros}) {
            for (const Macro& m : *list) {
                if (!m.isDefine() || m.name != name) continue;
                written = true;
                inactive = inactive || !m.active;
            }
        }
        if (inactive) error(vi.name, n.id, "La macro « " + name + " » est désactivée : elle n'est pas définie, et ne se lit donc pas.");
        else if (written) error(vi.name, n.id, "La macro « " + name + " » n'est définie que dans une branche qui n'est pas compilée (#if, #ifdef…).");
        else error(vi.name, n.id, "La macro « " + name + " » n'existe ni sur la page des macros du projet, ni dans ce VI.");
        return nullptr;
    }

    // Appeler une macro (0.28) : une macro-fonction, vue comme un bloc. Une entrée par paramètre nommé
    // (a1, a2…), autant d'entrées que le nœud en demande pour « ... » (v, v2…, props.repeat, 0 à 16) ;
    // chacune reçoit ce qu'on lui câble. Ce que rend l'appel, la macro le dit (macroResult) : rien, et le
    // bloc est une instruction, « NOM(a, b); » ; le type de la première entrée, ou un type donné, et le
    // bloc a une sortie, « const double v = NOM(a, b); ».
    void describeMacroCall(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Constantes";
        b->macroArgs = true;
        const std::string name = n.props["name"].asString();
        std::string lower = asciiIdent(name);
        for (char& c : lower)
            if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        b->id = lower.empty() ? std::string("macrocall") : "macrocall." + lower;
        b->name = name.empty() ? "Appeler une macro" : name;
        const MacroDef* def = name.empty() ? nullptr : macroInBothModes(vi, n, name);
        if (name.empty()) error(vi.name, n.id, "Ce nœud n'appelle aucune macro : choisissez-en une dans ses propriétés.");
        if (def && !def->function) {
            error(vi.name, n.id, "La macro « " + name + " » ne prend pas de paramètres : elle se lit par le bloc « Valeur d'une macro », elle ne s'appelle pas.");
            def = nullptr;
        }
        if (def) {
            const MacroDef& other = viWorlds_[vi.name].second.at(name);
            if (other.params != def->params || macroResult(other) != macroResult(*def)) {
                error(vi.name, n.id, "La macro « " + name + " » n'a pas les mêmes paramètres, ou ne rend pas la même chose, avec et sans le mode Débogage : un seul bloc ne peut l'appeler dans les deux.");
                def = nullptr;
            }
        }
        if (!def) {
            info.inputs = b->inputs;
            info.outputs = b->outputs;
            return;
        }
        const std::string result = macroResult(*def);
        std::vector<std::string> args;
        for (std::size_t k = 0; k < def->params.size(); ++k) {
            if (def->params[k] == "...") break;
            PinDef pin = makePin("a" + std::to_string(k + 1), def->params[k], Type::Any);
            pin.own = !(k == 0 && result == "first");   // la première entrée donne son type à la sortie
            b->inputs.push_back(pin);
            args.push_back("$" + pin.id);
        }
        if (def->params.size() && def->params.back() == "...") {
            int count = 1;
            if (n.props.has(kPropRepeat)) {
                const Json& asked = n.props[kPropRepeat];
                const bool whole = asked.isNumber() && asked.asNumber() == static_cast<double>(asked.asInt(0));
                if (!whole || asked.asInt(0) < 0 || asked.asInt(0) > kDefaultMaxRepeat)
                    error(vi.name, n.id, "Les arguments de « ... » de « " + name + " » vont de 0 à " + std::to_string(kDefaultMaxRepeat) + ".");
                else count = asked.asInt(0);
            }
            for (int k = 1; k <= count; ++k) {
                PinDef pin = makePin(repeatedPinId("v", k), repeatedPinName("…1", k), Type::Any);
                pin.own = true;
                b->inputs.push_back(pin);
                args.push_back("$" + pin.id);
            }
        }
        const std::string call = name + "(" + join(args, ", ") + ")";
        if (result == "none") {
            b->code.push_back(call + ";");
        } else if (result == "first" && b->inputs.empty()) {
            error(vi.name, n.id, "La macro « " + name + " » rend le type de sa première entrée, mais n'en a aucune.");
        } else {
            b->outputs.push_back(makePin("out", "résultat", result == "first" ? Type::Any : parseType(result)));
            b->expr = call;
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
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
                // Un registre sur une variable garde sa broche de valeur initiale : un fil qui y arrive
                // quand même (fichier écrit à la main) est signalé, plutôt que de disparaître.
                info.inputs.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.innerSources.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.innerSinks.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.outputs.push_back(makePin(t.id, "registre à décalage", Type::Any));
                if (!t.var.empty()) info.registerVars[t.id] = t.var;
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
            // Selon une condition (0.25) : les deux cadres comptent, comme selon le mode Débogage ; la valeur
            // de la condition, avec les macros du projet et du VI, dit à l'éditeur lequel il hachure.
            if (state == kDisableMacro) {
                const std::string condition = n.props["condition"].asString();
                const auto& worlds = viWorlds_[vi.name];
                bool plain = false, debug = false;
                std::string err;
                if (!evalCondition(condition, worlds.first, plain, err)) {
                    error(vi.name, n.id, trim(condition).empty() ? "Cette désactivation « selon une condition » n'a pas de condition : écrivez-la dans ses propriétés (defined(SIMULATION), NB_VOIES > 4…)."
                                                              : "La condition de cette désactivation ne se lit pas : " + err + ".");
                } else if (!evalCondition(condition, worlds.second, debug, err)) {
                    error(vi.name, n.id, "La condition de cette désactivation ne se lit pas en mode Débogage (avec FL_DEBUG) : " + err + ".");
                } else {
                    result_.vis[vi.name].conditions[n.id] = {plain, debug};
                }
            }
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
            case NodeKind::ArgWrite: return "l'entrée « " + pin.name + " » de « Écrire l'argument suivant »";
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

            case NodeKind::ArgCount:
            case NodeKind::ArgNext:
                info.out["out"] = info.outputs[0].type;
                return;

            case NodeKind::ArgWrite: {
                // Écrire l'argument suivant (0.22) : un élément de la sortie répétable. Une sortie au type
                // automatique devient un tableau de ce qu'on y écrit ainsi.
                const PinDef& pin = info.inputs[0];
                InputInfo ii = connectionOf(va, n.id, pin, scope);
                VarInfo* v = info.argVar.empty() ? nullptr : &va.vars[info.argVar];
                ii.type = v && v->type.isArray() ? v->type.element() : Type::Unknown;
                if (!ii.connected) {
                    error(vi.name, n.id, "L'entrée « valeur » de « Écrire l'argument suivant » n'est pas câblée : rien à écrire.", "in");
                } else if (v && isConcrete(ii.sourceType)) {
                    bool clash = false;
                    if (v->automatic && deadDepth_ == 0 && ii.sourceType.rank < 4) {
                        Type& seen = inferred_[info.argVar];
                        const Type written(ii.sourceType.base, ii.sourceType.rank + 1);
                        const Type common = seen == Type::Unknown ? written : unify(seen, written);
                        if (common == Type::Unknown) {
                            clash = true;
                            error(vi.name, n.id,
                                  "Types incompatibles sur la sortie « " + v->name + " » : elle reçoit ailleurs " + typeLabel(seen) +
                                      ", ici des éléments de type " + typeLabel(ii.sourceType) + ".",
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
                info.in["in"] = ii;
                return;
            }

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

    static std::string notArrayOutput(const std::string& name)
    {
        return "La sortie répétable « " + name + " » doit être un tableau : chacun de ses éléments sort par sa propre sortie de l'appel.";
    }

    // Nombre d'exemplaires d'un appel (propriété « repeat » du nœud) : de 1 à kViRepeatMax,
    // kViRepeatDefault si le nœud n'en dit rien. t est l'entrée répétable du VI appelé, ou sa sortie
    // répétable s'il n'a qu'elle (output). Un nombre hors de ces bornes est signalé, dans les mots de
    // l'éditeur (blocks.js, inputRange) : le nombre d'entrées, ou de sorties.
    int viRepeatCount(const Vi& vi, const Node& n, const Terminal& t, const std::string& callee, bool output)
    {
        if (!n.props.has(kPropRepeat)) return kViRepeatDefault;
        const Json& asked = n.props[kPropRepeat];
        const bool whole = asked.isNumber() && asked.asNumber() == static_cast<double>(asked.asInt(0));
        if (!whole || asked.asInt(0) < 1 || asked.asInt(0) > kViRepeatMax) {
            error(vi.name, n.id, std::string(output ? "Le nombre de sorties « " : "Le nombre d'entrées « ") + t.name + " » du sous-VI « " +
                                     callee + " » va de 1 à " + std::to_string(kViRepeatMax) + ".");
            return !whole || asked.asInt(0) < 1 ? 1 : kViRepeatMax;
        }
        return asked.asInt(0);
    }

    // Un tableau câblé sur une entrée d'un bloc « map » se reçoit élément par élément si son élément
    // convient à la broche : un nombre pour une broche numérique, un booléen ou une chaîne pour la
    // leur, toute valeur simple pour « any ». Sinon c'est une erreur de type, qui nomme le tableau.
    // Un complexe convient à une broche flottante ou numérique d'un bloc « complex », à une broche
    // complexe, et à « any » (0.17).
    static bool elementFits(Type pin, Base element, bool complexOk)
    {
        const bool number = element == Base::I32 || element == Base::F64;
        const bool complex = element == Base::Complex;
        switch (pin.base) {
            case Base::I32: return number;
            case Base::F64:
            case Base::Num: return number || (complexOk && complex);
            case Base::Bool: return element == Base::Bool;
            case Base::String: return element == Base::String;
            case Base::Complex: return number || complex;
            case Base::Any: return number || complex || element == Base::Bool || element == Base::String;
            default: return false;
        }
    }

    // Matrices (0.19) : un bloc « matrix » (Additionner, Soustraire, Multiplier, Diviser, Opposé) qui reçoit
    // une matrice calcule par les opérateurs de flrt::Matrix, son expression telle quelle : A + B, A * v,
    // k * A, A + k. Chaque entrée garde ce qu'elle reçoit, un tableau à deux dimensions devenant une
    // matrice, un entier un flottant ; le résultat suit les règles du calcul matriciel, de gauche à droite,
    // et celles de MATLAB pour un nombre ajouté ou retranché : à chaque élément.
    bool receivesMatrix(const ViAnalysis& va, const NodeInfo& info, const Scope& scope) const
    {
        for (const PinDef& pin : info.inputs) {
            const InputInfo ii = connectionOf(va, info.node->id, pin, scope);
            if (ii.connected && ii.sourceType == Type::Matrix) return true;
        }
        return false;
    }

    void typeMatrixOperation(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        const std::string& op = info.block->id;
        const std::string& name = info.block->name;
        enum class Kind { None, Matrix, Number, Vector };
        Kind acc = Kind::None;
        bool failed = false;
        for (std::size_t k = 0; k < info.inputs.size(); ++k) {
            const PinDef& pin = info.inputs[k];
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            if (!ii.connected) {
                error(vi.name, n.id, "L'entrée « " + pin.name + " » de « " + name + " » n'est pas câblée.", pin.id);
                failed = true;
                info.in[pin.id] = ii;
                continue;
            }
            const Type t = ii.sourceType;
            Kind kind = Kind::None;
            if (t == Type::Matrix || isTable(t)) {
                kind = Kind::Matrix;
                ii.type = Type::Matrix;
            } else if (isNumeric(t)) {
                kind = Kind::Number;
                ii.type = Type::F64;
            } else if (t.rank == 1 && (t.base == Base::I32 || t.base == Base::F64)) {
                kind = Kind::Vector;
                ii.type = Type(Base::F64, 1);
            }
            if (isConcrete(t) && kind == Kind::None) {
                error(vi.name, n.id,
                      "« " + name + " » calcule ici sur des matrices : " + inputName(info, pin) + " reçoit " + typeLabel(t) +
                          (t.base == Base::Complex ? ", et il n'y a pas de matrice de complexes." : ", qui ne s'y combine pas."),
                      pin.id, ii.wire);
                failed = true;
            }
            if (kind != Kind::None) ii.coerced = ii.sourceType != ii.type;
            info.in[pin.id] = ii;
            if (failed || kind == Kind::None) continue;
            // Ce que donne l'opération jusqu'à cette entrée.
            const bool matrices = acc == Kind::Matrix && kind == Kind::Matrix;
            std::string refused;
            if (op == "num.add" || op == "num.sub") {
                if (kind == Kind::Vector || acc == Kind::Vector)
                    refused = "« " + name + " » une matrice et un tableau : il faut deux matrices de mêmes dimensions, ou une matrice et un nombre. "
                              "Pour un calcul élément par élément, convertissez la matrice en tableau (« Matrice en tableau »).";
                else if (kind == Kind::Matrix || acc == Kind::Matrix) acc = Kind::Matrix;
                else acc = Kind::Number;
            } else if (op == "num.neg") {
                acc = kind;
            } else if (op == "num.div") {
                if (k == 0 && kind != Kind::Matrix)
                    refused = "« Diviser » ne divise une matrice que par un nombre : x doit être la matrice.";
                else if (k == 1 && kind != Kind::Number)
                    refused = "« Diviser » ne divise une matrice que par un nombre (y reçoit " + typeLabel(t) + ").";
                else acc = Kind::Matrix;
            } else {   // num.mul : de gauche à droite
                if (acc == Kind::None) acc = kind;
                else if (matrices || (acc == Kind::Matrix && kind == Kind::Number) || (acc == Kind::Number && kind == Kind::Matrix)) acc = Kind::Matrix;
                else if (acc == Kind::Number && kind == Kind::Number) acc = Kind::Number;
                else if (acc == Kind::Matrix && kind == Kind::Vector) acc = Kind::Vector;
                else
                    refused = std::string("« Multiplier » : ") + (acc == Kind::Vector ? "un vecteur se multiplie à droite d'une matrice (A × v), pas à gauche." : "un nombre et un tableau ne se multiplient pas ici, où l'on calcule sur des matrices.");
            }
            if (!refused.empty()) {
                error(vi.name, n.id, refused, pin.id, ii.wire);
                failed = true;
            }
        }
        info.generic = Type::Matrix;
        info.mapRank = 0;
        const Type result = failed ? Type::Unknown
                            : acc == Kind::Vector ? Type(Base::F64, 1)
                            : acc == Kind::Number ? Type::F64
                                                  : Type::Matrix;
        for (const PinDef& pin : info.outputs) info.out[pin.id] = result;
    }

    // Une matrice ne forme pas de tableau (0.19) : un bloc qui en ferait un tableau de matrices est refusé.
    void refuseMatrixArrays(const Vi& vi, NodeInfo& info)
    {
        bool found = false;
        for (auto& kv : info.out)
            if (kv.second.base == Base::Matrix && kv.second.rank > 0) found = true;
        for (auto& kv : info.in)
            if (kv.second.type.base == Base::Matrix && kv.second.type.rank > 0) found = true;
        if (!found) return;
        error(vi.name, info.node->id,
              "Une matrice ne forme pas de tableau : « " + info.block->name +
                  " » en ferait un tableau de matrices. Convertissez-la en tableau (« Matrice en tableau ») si besoin.");
        for (auto& kv : info.out) kv.second = Type::Unknown;
    }

    void typeBlock(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        if (info.block->matrix && receivesMatrix(va, info, scope)) {
            typeMatrixOperation(vi, va, info, scope);
            return;
        }
        // Entrées : connexions, puis résolution de T, la variable de type que partagent les broches
        // génériques du bloc. Une broche « any[] » lie T à l'élément du tableau câblé.
        Type generic = Type::Unknown;
        bool hasGeneric = false;
        bool numeric = false;
        bool conflict = false;
        // Élément par élément (« map », 0.15) : une entrée simple reçoit aussi un tableau, dont chaque
        // élément est traité comme la valeur attendue ; la sortie est un tableau de même forme. Les
        // tableaux reçus ont tous le même nombre de dimensions : extra le dit, entrée par entrée. Depuis
        // la 0.16, l'élément peut être un booléen ou une chaîne, quand la broche l'admet (elementFits).
        const bool mapped = info.block->map;
        // Nombres complexes (0.17) : un bloc « complex » qui reçoit un complexe sur une broche flottante
        // ou numérique calcule en complexes ; ses broches flottantes, entrées et sorties, le deviennent.
        const bool complexOk = info.block->complex;
        bool complexArrived = false;
        bool unordered = false;   // un complexe sur un bloc « ordered » : signalé
        std::map<std::string, int> extra;
        std::map<std::string, Type> own;   // entrées qui ont leur propre type (« own », 0.23) : ce qu'elles ont reçu
        std::set<std::string> badRank;   // entrées dont le tableau n'a pas le nombre de dimensions des autres : déjà signalées
        int mapRank = 0;
        // Toutes les entrées génériques attendent-elles la même chose (deux valeurs, deux tableaux) ?
        bool symmetric = true;
        Type genericFrom = Type::Unknown;   // ce qu'a reçu, tel quel, la première entrée qui a fixé T
        int genericRank = -1;
        for (const PinDef& pin : info.inputs) {
            if (!isGeneric(pin.type) || pin.own) continue;
            if (genericRank >= 0 && pin.type.rank != genericRank) symmetric = false;
            genericRank = pin.type.rank;
        }
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            if (!ii.connected && !ii.hasDefault)
                error(vi.name, n.id, "L'entrée « " + pin.name + " » de « " + info.block->name + " » n'est pas câblée.", pin.id);
            Type received = ii.sourceType;   // ce que voit la broche : l'élément d'un tableau reçu élément par élément
            // Une matrice sur une entrée de tableau générique : son tableau à deux dimensions, converti (0.19).
            if (received == Type::Matrix && isGeneric(pin.type) && pin.type.rank >= 1) received = Type(Base::F64, 2);
            // Une matrice sur une entrée de nombre d'un bloc qui ne calcule pas sur des matrices : élément par
            // élément, son tableau, converti, s'il s'applique à des tableaux (« Sinus » d'une matrice) ; de même
            // sur l'entrée quelconque d'un tel bloc (« Égal élément par élément ? »).
            const bool numberPin = pin.type.base == Base::Num || isNumeric(pin.type) || pin.type == Type::Complex;
            if (received == Type::Matrix && ii.connected && (numberPin || (mapped && pin.type == Type::Any))) {
                if (mapped) {
                    received = Type(Base::F64, 2);
                } else {
                    error(vi.name, n.id,
                          "« " + info.block->name + " » ne s'applique pas à une matrice. Pour un calcul sur chacun de ses éléments, convertissez-la en tableau (« Matrice en tableau »).",
                          pin.id, ii.wire);
                    conflict = true;
                    received = Type::Unknown;
                }
            }
            // Seule une entrée déclarée valeur simple s'applique élément par élément ; une entrée déclarée
            // tableau reçoit son tableau entier (0.26).
            if (mapped && pin.type.rank == 0 && ii.connected && isConcrete(received) && received.rank > 0 &&
                elementFits(pin.type, received.base, complexOk)) {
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
            if (complexOk && pin.type.base == Base::F64 && pin.type.rank == 0 && ii.connected && received == Type::Complex)
                complexArrived = true;
            if (pin.own && isGeneric(pin.type)) {
                // Son propre type : ce qu'elle reçoit, sans l'accorder aux autres entrées du bloc.
                if (ii.connected && isConcrete(received)) {
                    const bool fits = received.rank >= pin.type.rank && (pin.type.base != Base::Num || isNumeric(Type(received.base, 0)));
                    if (fits) own[pin.id] = received;
                    else mismatch(vi, info, pin, pin.type, received, ii.wire);
                }
            } else if (isGeneric(pin.type)) {
                hasGeneric = true;
                if (pin.type.base == Base::Num) numeric = true;
                if (ii.connected && isConcrete(received)) {
                    const Type source = received;
                    const Type bound = source.rank >= pin.type.rank ? Type(source.base, source.rank - pin.type.rank) : Type::Unknown;
                    const bool numberOk = isNumeric(bound) || (complexOk && bound == Type::Complex);
                    if (bound == Type::Unknown || (pin.type.base == Base::Num && !numberOk)) {
                        mismatch(vi, info, pin, pin.type, source, ii.wire);
                        conflict = true;
                    } else if (info.block->ordered && bound.base == Base::Complex) {
                        // Un bloc qui range ses valeurs : les complexes n'ont pas d'ordre. Dit une fois par bloc.
                        if (!unordered)
                            error(vi.name, n.id,
                                  "« " + info.block->name + " » ne s'applique pas à des complexes : ils n'ont pas d'ordre.", pin.id, ii.wire);
                        unordered = true;
                        conflict = true;
                    } else if (generic == Type::Unknown) {
                        generic = bound;
                        genericFrom = ii.sourceType;
                    } else {
                        const Type u = unify(generic, bound);
                        if (u == Type::Unknown) {
                            // Ce que cette entrée devrait recevoir pour s'accorder avec les précédentes.
                            const Type expected(generic.base, generic.rank + pin.type.rank);
                            // Un tableau reçu élément par élément se nomme tel qu'il a été câblé.
                            const bool asWired = mapped && genericFrom.rank + ii.sourceType.rank > 0;
                            if (symmetric)
                                error(vi.name, n.id,
                                      std::string("Types incompatibles : les entrées de ce bloc doivent être de même nature (") +
                                          typeLabel(asWired ? genericFrom : expected) + " et " + typeLabel(asWired ? ii.sourceType : source) + " reçus).",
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
        // En complexes : le type générique numérique aussi, quand le complexe est arrivé par une broche flottante.
        const bool complexMode = complexOk && !conflict && (complexArrived || generic.base == Base::Complex);
        if (complexMode && numeric && (generic.base == Base::I32 || generic.base == Base::F64)) generic = Type(Base::Complex, generic.rank);
        info.generic = generic;

        const auto resolved = [&](Type declared) {
            if (complexMode && declared.base == Base::F64) return Type(Base::Complex, declared.rank);
            if (!isGeneric(declared)) return declared;
            return generic == Type::Unknown ? Type::Unknown : Type(generic.base, generic.rank + declared.rank);
        };
        for (const PinDef& pin : info.inputs) {
            InputInfo& ii = info.in[pin.id];
            if (pin.own && isGeneric(pin.type)) {
                const auto it = own.find(pin.id);
                ii.type = it == own.end() ? Type::Unknown : it->second;
            } else {
                ii.type = resolved(pin.type);
            }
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
        refuseMatrixArrays(vi, info);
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
                } else if (type == Type::Matrix) {
                    error(vi.name, n.id,
                          "Un tunnel d'entrée indexé de " + what + " reçoit une matrice : convertissez-la en tableau (« Matrice en tableau ») "
                          "pour en parcourir les lignes, ou désactivez l'indexation du tunnel.",
                          pin.id, info.in[pin.id].wire);
                    type = Type::Unknown;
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
        // Un registre sur une variable a le type de la variable : il ne s'élargit pas avec ce qu'on lui
        // renvoie (une écriture qui ne s'accorde pas est signalée, voir typeVarRegister).
        std::vector<const Tunnel*> shifts;
        if (isLoop) {
            for (const Tunnel& t : n.tunnels) {
                if (t.kind != "shift") continue;
                if (t.var.empty()) {
                    shifts.push_back(&t);
                } else {
                    const auto v = va.vars.find(t.var);
                    info.innerOut[t.id] = v == va.vars.end() ? Type::Unknown : v->second.type;
                }
            }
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
            } else if (isLoop && !t.var.empty()) {
                typeVarRegister(vi, va, info, t, what);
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
            } else if (ii.sourceType == Type::Matrix) {
                error(vi.name, n.id,
                      "Une matrice ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de " + what +
                          ", ou convertissez la matrice en tableau (« Matrice en tableau »).",
                      t.id, ii.wire);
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

    // Registre qui travaille sur une variable (0.20) : il en a le type, et ce qu'on lui câble à droite
    // s'y écrit à la fin de chaque tour, avec les mêmes règles qu'une écriture. Il part de la valeur
    // de la variable : rien ne se câble à sa gauche, dehors.
    void typeVarRegister(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Tunnel& t, const std::string& what)
    {
        const Node& n = *info.node;
        InputInfo& next = info.innerIn[0][t.id];   // valeur à écrire, à droite et à l'intérieur
        InputInfo& init = info.in[t.id];           // sans objet : signalé s'il est câblé
        const auto it = va.vars.find(t.var);
        if (it == va.vars.end()) {
            error(vi.name, n.id,
                  "Un registre à décalage de " + what +
                      " travaille sur une variable qui n'existe plus : choisissez-en une autre, ou faites-le travailler sur une copie.",
                  t.id);
            info.out[t.id] = Type::Unknown;
            return;
        }
        VarInfo& v = it->second;
        const Type type = v.type;
        next.type = type;
        init.type = type;
        info.out[t.id] = type;
        if (refuseListAccess(vi, n, t.var, t.id)) return;
        if (init.connected)
            error(vi.name, n.id,
                  "Le registre sur la variable « " + v.name + " » part de la valeur de la variable : il ne prend pas de valeur initiale à gauche.",
                  t.id, init.wire);
        if (v.constant) {
            error(vi.name, n.id,
                  "« " + v.name + " » est une constante du projet : un registre ne peut pas travailler dessus, puisqu'il y écrit à chaque tour. "
                  "Faites-le travailler sur une copie.",
                  t.id);
            return;
        }
        if (!next.connected) {
            error(vi.name, n.id,
                  "Le registre sur la variable « " + v.name +
                      " » n'est pas câblé à droite : reliez-y la valeur à écrire dans la variable à la fin de chaque tour.",
                  t.id);
            return;
        }
        if (next.source.node == n.id && next.source.pin == t.id) return;   // relié à lui-même : la variable ne change pas
        if (!isConcrete(next.sourceType)) return;
        bool clash = false;
        if (v.automatic && deadDepth_ == 0) {
            // Comme pour une écriture : le type d'une variable automatique se déduit de tout ce qu'on y écrit.
            Type& seen = inferred_[t.var];
            const Type common = seen == Type::Unknown ? next.sourceType : unify(seen, next.sourceType);
            if (common == Type::Unknown) {
                clash = true;
                error(vi.name, n.id,
                      "Types incompatibles sur la variable « " + v.name + " » : elle reçoit ailleurs " + typeLabel(seen) + ", ici " +
                          typeLabel(next.sourceType) + ".",
                      t.id, next.wire);
            } else {
                seen = common;
            }
        }
        if (!clash && isConcrete(type)) {
            if (!convertible(next.sourceType, type))
                error(vi.name, n.id,
                      "Types incompatibles sur le registre de la variable « " + v.name + " » : la variable est " + typeLabel(type) +
                          ", la valeur renvoyée " + typeLabel(next.sourceType) + ".",
                      t.id, next.wire);
            else next.coerced = next.sourceType != type;
        }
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
    // Ce que définissent les macros (0.28), sans puis avec FL_DEBUG : au bout de la liste du projet, et au
    // bout de celle de chaque VI, lue à sa suite.
    std::pair<MacroSet, MacroSet> projectWorlds_;
    std::map<std::string, std::pair<MacroSet, MacroSet>> viWorlds_;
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
