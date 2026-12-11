#include "codegen.h"

#include <algorithm>
#include <cstdlib>
#include <limits>
#include <map>
#include <set>

#include "resources.h"

namespace fl {

namespace {

// Fonction d'un nœud de code C++ : son nom est ce préfixe suivi de l'identifiant du nœud ; kCodeHead
// ouvre sa définition (voir emitCode, et marksOf qui s'en sert pour retrouver son texte).
const char* const kCodePrefix = "code_";
const char* const kCodeHead = "void ";

std::string banner(const std::string& what)
{
    return "// Généré par Filaire " + std::string(kVersion) + " — " + what + "\n" +
           "// Ne pas modifier : ce fichier est réécrit à chaque génération.\n";
}

// Vrai si ce code C++ nomme l'identifiant ailleurs que dans un commentaire de fin de ligne ou dans une
// chaîne. Une réponse fausse ne coûterait qu'un attribut [[maybe_unused]] de trop ou de moins.
bool namedInCode(const std::string& code, const std::string& ident)
{
    const auto isIdent = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
    char quote = '\0';   // le guillemet ou l'apostrophe qui a ouvert le littéral en cours
    for (std::size_t i = 0; i < code.size();) {
        const char c = code[i];
        if (quote != '\0') {
            if (c == '\\') {
                i += 2;
                continue;
            }
            if (c == quote) quote = '\0';
            ++i;
        } else if (c == '"' || c == '\'') {
            quote = c;
            ++i;
        } else if (c == '/' && i + 1 < code.size() && code[i + 1] == '/') {
            i = code.find('\n', i);   // un commentaire : jusqu'à la fin de la ligne
            if (i == std::string::npos) break;
        } else if (isIdent(c)) {
            std::size_t end = i;
            while (end < code.size() && isIdent(code[end])) ++end;
            if (code.compare(i, end - i, ident) == 0) return true;
            i = end;
        } else {
            ++i;
        }
    }
    return false;
}

// definition : paramètre de la définition de la fonction (et non de sa déclaration dans l'en-tête).
// unnamed : le corps de la fonction ne nomme ce paramètre nulle part.
std::string paramDecl(const Terminal& t, bool output, bool definition, bool unnamed)
{
    const std::string type = cppType(t.type);
    if (output) return type + "& " + t.ident;
    // Une entrée et sortie : la variable de l'appelant, que le VI modifie sur place.
    if (t.inout) return std::string(definition && unnamed ? "[[maybe_unused]] " : "") + type + "& " + t.ident;
    // Ce qui se copie cher passe par référence, sauf si le VI écrit dans cette entrée : il lui faut sa copie.
    const bool byReference = (t.type == Type::String || t.type.isArray()) && !t.written;
    // Une entrée que le VI ne lit pas, ou qu'il ne lit que pour la confier à un tunnel dont rien ne se sert.
    const std::string unused = definition && (!t.read || unnamed) ? "[[maybe_unused]] " : "";
    return unused + (byReference ? "const " + type + "& " : type + " ") + t.ident;
}

// body : pour la définition, le corps de la fonction ; vide pour la déclaration de l'en-tête.
std::string signature(const ViInterface& iface, bool definition, const std::string& body = std::string())
{
    std::vector<std::string> params;
    for (const Terminal& t : iface.inputs) params.push_back(paramDecl(t, false, definition, definition && !namedInCode(body, t.ident)));
    for (const Terminal& t : iface.outputs)
        if (!t.inout) params.push_back(paramDecl(t, true, definition, false));   // une entrée et sortie est déjà parmi les entrées
    return "void " + iface.funcName + "(" + join(params, ", ") + ")";
}

// Entier écrit dans sa base d'affichage, comme l'éditeur et le programme l'affichent : « 0x0FFF » (un
// nombre pair de chiffres hexadécimaux, deux au moins), « 0b0101_1010 » (des groupes de quatre
// chiffres binaires) ; un entier négatif, par son motif de 32 bits. En décimal si la base est vide.
std::string basedIntText(int v, const std::string& base)
{
    if (base != "hex" && base != "bin") return std::to_string(v);
    const unsigned radix = base == "hex" ? 16u : 2u;
    unsigned u = static_cast<unsigned>(v);
    std::string digits;
    do {
        digits += "0123456789ABCDEF"[u % radix];
        u /= radix;
    } while (u != 0u);
    const std::size_t step = radix == 16u ? 2 : 4;
    while (digits.size() % step != 0) digits += '0';
    std::reverse(digits.begin(), digits.end());
    if (radix == 16u) return "0x" + digits;
    std::string grouped = "0b";
    for (std::size_t k = 0; k < digits.size(); ++k) grouped += (k && k % 4 == 0 ? "_" : "") + std::string(1, digits[k]);
    return grouped;
}

// Littéral C++ d'un entier dans sa base d'affichage : 0x0FFF, 0b0101'1010. Un motif négatif est un
// littéral sans signe, qui ne tient pas dans un int32_t : il y est converti, en complément à deux.
std::string cppBasedIntLiteral(int v, const std::string& base)
{
    if (base != "hex" && base != "bin") return cppIntLiteral(v);
    std::string text = basedIntText(v, base);
    std::replace(text.begin(), text.end(), '_', '\'');
    return v < 0 ? "static_cast<int32_t>(" + text + "u)" : text;
}

// Littéral C++ d'une valeur JSON, pour un type donné. base : celle d'un entier (« hex », « bin »).
std::string literal(const Json& v, Type t, const std::string& base = std::string())
{
    if (t.isArray()) {
        std::vector<std::string> items;
        for (const Json& e : v.items()) items.push_back(literal(e, t.element(), base));
        return cppType(t) + "{" + join(items, ", ") + "}";
    }
    switch (t.base) {
        case Base::Bool: return v.asBool(false) ? "true" : "false";
        case Base::I32: return cppBasedIntLiteral(v.asInt(0), base);
        case Base::F64: return cppDoubleLiteral(v.asNumber(0.0));
        case Base::String: return "std::string(" + cppStringLiteral(v.asString()) + ")";
        default: break;
    }
    return "0";
}

// Valeur telle qu'on l'écrit sur la ligne de commande : « 2.5 », « true », « 1,2,3 », « 0x0FFF ».
std::string plainValue(const Json& v, Type t, const std::string& base = std::string())
{
    if (t.isArray()) {
        std::vector<std::string> items;
        for (const Json& e : v.items()) items.push_back(plainValue(e, t.element(), base));
        return join(items, ",");
    }
    switch (t.base) {
        case Base::Bool: return v.asBool(false) ? "true" : "false";
        case Base::I32: return basedIntText(v.asInt(0), base);
        case Base::F64: return Json::numberToString(v.asNumber(0.0));
        default: break;
    }
    return v.asString();
}

// Retire les parenthèses qui entourent toute l'expression : « (-1) » devient « -1 ».
std::string unparenthesized(const std::string& expr)
{
    if (expr.size() < 2 || expr.front() != '(' || expr.back() != ')') return expr;
    int depth = 0;
    for (std::size_t i = 0; i + 1 < expr.size(); ++i) {
        if (expr[i] == '(') ++depth;
        else if (expr[i] == ')' && --depth == 0) return expr;   // la première parenthèse se referme avant la fin
    }
    return expr.substr(1, expr.size() - 2);
}

// Valeur d'un littéral entier décimal : « 8 », « -1 », « (-1) ». Faux pour toute autre expression.
bool integerLiteral(const std::string& text, long long& value)
{
    const std::string s = unparenthesized(text);
    std::size_t i = s.size() > 0 && s[0] == '-' ? 1 : 0;
    if (i >= s.size() || s.size() - i > 12) return false;
    for (std::size_t k = i; k < s.size(); ++k)
        if (s[k] < '0' || s[k] > '9') return false;
    value = std::stoll(s);
    return true;
}

// Déclaration d'une variable et de sa valeur initiale : « double x = 0.5; », « std::vector<double> t{1.0, 2.0}; »,
// et simplement « std::string s; » pour une chaîne ou un tableau vides.
std::string declaration(const std::string& ident, const Json& def, Type t, const std::string& base = std::string())
{
    const std::string type = cppType(t);
    if (t.isArray()) {
        const std::string items = literal(def, t, base).substr(type.size());   // « {1.0, 2.0} »
        return type + " " + ident + (items == "{}" ? std::string() : items) + ";";
    }
    if (t == Type::String) {
        const std::string text = def.asString();
        return type + " " + ident + (text.empty() ? std::string() : " = " + cppStringLiteral(text)) + ";";
    }
    return type + " " + ident + " = " + unparenthesized(literal(def, t, base)) + ";";
}

std::string convert(const std::string& expr, Type from, Type to)
{
    if (from == to || !isConcrete(from) || !isConcrete(to)) return expr;
    if (to.isArray()) return "flrt::converted<" + cppType(to) + ">(" + unparenthesized(expr) + ")";
    if (to == Type::F64 && from == Type::I32) return "static_cast<double>(" + unparenthesized(expr) + ")";
    if (to == Type::I32 && from == Type::F64) return "flrt::to_i32(" + unparenthesized(expr) + ")";
    return expr;
}

bool isSimpleToken(const std::string& s);

// Vrai si le texte contient le mot, entier : « e1 » est dans « e1 + e2 », pas dans « e10 ».
bool citesWord(const std::string& text, const std::string& word)
{
    const auto part = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
    for (std::size_t at = text.find(word); at != std::string::npos; at = text.find(word, at + 1)) {
        const bool before = at > 0 && part(text[at - 1]);
        const bool after = at + word.size() < text.size() && part(text[at + word.size()]);
        if (!before && !after) return true;
    }
    return false;
}

// Négation d'une expression booléenne : « !x », « !(a > b) ».
std::string negated(const std::string& expr)
{
    return isSimpleToken(expr) ? "!" + expr : "!(" + unparenthesized(expr) + ")";
}

bool isSimpleToken(const std::string& s)
{
    if (s.empty()) return false;
    for (const char c : s) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '.' || c == ':';
        if (!ok) return false;
    }
    return true;
}

std::string commentText(const std::string& s)
{
    // Un commentaire « // » ne doit contenir ni retour à la ligne ni barre oblique inverse finale.
    std::string out;
    for (const char c : s) out.push_back((c == '\n' || c == '\r') ? ' ' : c);
    while (!out.empty() && (out.back() == '\\' || out.back() == ' ')) out.pop_back();
    return out;
}

class ViGenerator {
public:
    ViGenerator(const Project& project, const ProjectAnalysis& analysis, const Vi& vi)
        : project_(project), analysis_(analysis), vi_(vi), va_(analysis.vis.at(vi.name))
    {
        for (const auto& kv : va_.vars)
            if (kv.second.scope != "global") used_.insert(kv.second.ident);
        survey(vi_.diagram);
        // Aide à la vérification : FILAIRE_LECTURES=copie fait prendre une copie à chaque lecture de
        // variable. Le programme doit se comporter de même avec et sans (voir changesWhileUsed).
        const char* reads = std::getenv("FILAIRE_LECTURES");
        alwaysCopy_ = reads && std::string(reads) == "copie";
    }

    std::vector<GeneratedFile> run()
    {
        // Variables locales : déclarées en tête, avec leur valeur initiale.
        for (const std::string& id : va_.locals) {
            const VarInfo& v = va_.vars.at(id);
            if (v.liveReads + v.liveWrites == 0) continue;   // aucun accès câblé : rien ne s'en sert
            if (fresh_) line("// Variables locales");
            // Une variable écrite mais jamais lue ne sert à rien ; le compilateur le signalerait.
            line(std::string(v.liveReads == 0 ? "[[maybe_unused]] " : "") + declaration(v.ident, v.def, v.type, v.base));
        }
        // Sorties : valeur initiale, sauf si une écriture la remplace à coup sûr avant toute lecture.
        bool outputs = false;
        for (const Terminal& t : va_.iface.outputs) {
            if (!t.needsInit) continue;
            if (!outputs) {
                gap();
                line("// Valeur initiale des sorties");
            }
            outputs = true;
            line(t.ident + " = " + unparenthesized(literal(t.def, t.type, t.base)) + ";");
        }
        emitScope(va_.order, std::string());
        markUnused();

        const ViInterface& iface = va_.iface;
        const std::string source = "« " + vi_.name + kViExt + " » (projet « " + project_.name + " »)";

        // --- En-tête ---
        std::string h = banner("déclaration du VI " + source);
        bool arrays = false;
        for (const Terminal& t : iface.inputs) arrays = arrays || t.type.isArray();
        for (const Terminal& t : iface.outputs) arrays = arrays || t.type.isArray();
        h += "#pragma once\n\n#include <cstdint>\n#include <string>\n";
        if (arrays) h += "#include <vector>\n";
        h += "\n";
        h += "// VI « " + vi_.name + " »\n";
        if (!trim(vi_.description).empty()) {
            for (const std::string& line : split(vi_.description, '\n')) h += "//   " + commentText(line) + "\n";
        }
        const auto describe = [](const std::vector<Terminal>& list) {
            std::vector<std::string> parts;
            for (const Terminal& t : list)
                parts.push_back(commentText(t.name) + " (" + cppType(t.type) + (t.inout ? ", entrée et sortie" : "") + ")");
            return parts.empty() ? std::string("aucune") : join(parts, ", ");
        };
        h += "//   Entrées : " + describe(iface.inputs) + "\n";
        h += "//   Sorties : " + describe(iface.outputs) + "\n";
        h += signature(iface, false) + ";\n";

        // --- Source ---
        std::string c = banner("code du VI " + source);
        c += "#include \"" + iface.funcName + ".h\"\n\n";
        std::vector<std::string> system, local;
        for (const std::string& inc : includes_) (inc[0] == '<' ? system : local).push_back(inc);
        for (const std::string& inc : system) c += "#include " + inc + "\n";
        if (!system.empty()) c += "\n";
        c += "#include \"fl_runtime.h\"\n";
        for (const std::string& inc : local) c += "#include " + inc + "\n";
        if (usesGlobals_) c += "#include \"fl_globals.h\"\n";
        for (const std::string& callee : calleeHeaders_) c += "#include \"" + callee + "\"\n";
        c += "\n";
        // Les fonctions des nœuds de code, propres à ce fichier.
        if (!functions_.empty()) c += "namespace {\n\n" + functions_ + "}  // namespace\n\n";
        c += signature(iface, true, body_) + "\n{\n" + body_ + "}\n";

        std::vector<GeneratedFile> files;
        files.push_back({iface.funcName + ".h", h});
        files.push_back({iface.funcName + ".cpp", c});
        files.back().vi = vi_.name;
        files.back().marks = marksOf(c);
        return files;
    }

    // Repères du fichier, relevés sur son texte une fois celui-ci définitif. Le commentaire qui précède
    // chaque bloc se termine par son identifiant entre crochets ; celui de la fonction d'un nœud de code
    // porte cet identifiant suivi de deux-points, et son texte commence deux lignes après sa signature.
    std::vector<SourceMark> marksOf(const std::string& content) const
    {
        std::vector<SourceMark> marks;
        const std::vector<std::string> lines = split(content, '\n');
        for (std::size_t i = 0; i < lines.size(); ++i) {
            const std::string text = trim(lines[i]);
            if (!startsWith(text, "// ")) continue;
            const std::size_t open = text.rfind(" [");
            const std::size_t close = open == std::string::npos ? std::string::npos : text.find(']', open);
            if (close == std::string::npos) continue;
            const std::string id = text.substr(open + 2, close - open - 2);
            if (!va_.nodes.count(id)) continue;
            marks.push_back({static_cast<int>(i) + 1, id, 0, 0});
            // « // Code C++ [n5] : le texte du nœud », puis la signature, l'accolade, et le texte.
            const auto code = codeTexts_.find(id);
            if (close + 1 == text.size() || code == codeTexts_.end() || i + 2 >= lines.size() ||
                !startsWith(lines[i + 1], kCodeHead + std::string(kCodePrefix) + id + "("))
                continue;
            marks.push_back({static_cast<int>(i) + 4, id, code->second.first, code->second.second});
            i += 2 + static_cast<std::size_t>(code->second.first);   // son texte n'est pas lu : il peut contenir n'importe quoi
        }
        return marks;
    }

private:
    // --- Écriture du corps de la fonction ---

    void line(const std::string& text)
    {
        body_ += std::string(static_cast<std::size_t>(depth_) * 4, ' ') + text + "\n";
        fresh_ = false;
    }

    // Ligne vide entre deux groupes d'instructions, sauf en tête de bloc.
    void gap()
    {
        if (!fresh_) body_ += "\n";
        fresh_ = true;
    }

    void heading(const std::string& name, const Node& n)
    {
        gap();
        line("// " + commentText(name) + " [" + n.id + "]");
    }

    void open(const std::string& text)
    {
        line(text);
        ++depth_;
        fresh_ = true;
    }

    void close(const std::string& text)
    {
        --depth_;
        line(text);
    }

    std::string newVar(const std::string& wanted)
    {
        std::string id = cppIdent(wanted, "v");
        if (startsWith(id, "vi_")) id = "v_" + id;
        std::string name = id;
        for (int k = 2; used_.count(name); ++k) name = id + "_" + std::to_string(k);
        used_.insert(name);
        temps_.insert(name);
        return name;
    }

    // Une valeur peut n'être câblée qu'à un tunnel ou à un passage que rien ne lit : elle est calculée,
    // parce que le bloc qui la donne peut avoir un effet, puis ne sert à rien, ce que le compilateur
    // signalerait. Le corps de la fonction terminé, les variables intermédiaires que rien ne lit sont
    // donc marquées [[maybe_unused]] là où elles sont déclarées.
    void markUnused()
    {
        const auto isIdent = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
        // Où chaque variable intermédiaire est nommée dans le corps.
        std::map<std::string, std::vector<std::size_t>> mentions;
        for (std::size_t i = 0; i < body_.size();) {
            if (!isIdent(body_[i])) {
                ++i;
                continue;
            }
            std::size_t end = i;
            while (end < body_.size() && isIdent(body_[end])) ++end;
            const std::string word = body_.substr(i, end - i);
            if (temps_.count(word)) mentions[word].push_back(i);
            i = end;
        }
        const std::string mark = "[[maybe_unused]] ";
        std::vector<std::size_t> marks;   // où insérer la marque
        for (const auto& kv : mentions) {
            const std::string& name = kv.first;
            // Sa déclaration : « type nom… » seul sur sa ligne (l'indice d'un « for » n'en est pas une).
            const std::size_t decl = kv.second.front();
            const std::size_t lineStart = body_.rfind('\n', decl) == std::string::npos ? 0 : body_.rfind('\n', decl) + 1;
            const std::size_t typeStart = body_.find_first_not_of(' ', lineStart);
            if (typeStart >= decl || body_[decl - 1] != ' ') continue;
            bool plain = true;
            for (std::size_t i = typeStart; i < decl; ++i) {
                const char c = body_[i];
                plain = plain && (isIdent(c) || c == ' ' || c == ':' || c == '<' || c == '>' || c == ',');
            }
            if (!plain) continue;   // déjà marquée, ou autre chose qu'une déclaration
            // Ailleurs : une ligne « nom = … ; » lui donne une valeur ; toute autre mention la lit.
            bool read = false;
            for (std::size_t k = 1; k < kv.second.size() && !read; ++k) {
                const std::size_t at = kv.second[k];
                const std::size_t start = body_.rfind('\n', at) + 1;
                const bool assigned = body_.find_first_not_of(' ', start) == at && body_.compare(at + name.size(), 3, " = ") == 0;
                read = !assigned;
            }
            if (!read) marks.push_back(typeStart);
        }
        std::sort(marks.begin(), marks.end());
        for (std::size_t k = marks.size(); k-- > 0;) body_.insert(marks[k], mark);
    }

    // --- Variables ---

    // Ce qu'un diagramme, ou une structure, peut changer pendant son exécution, cadres imbriqués compris.
    struct Effects {
        std::set<std::string> writes;    // variables qu'une écriture câblée y modifie
        std::set<std::string> touches;   // variables qu'un accès câblé y lit ou y modifie
        bool calls = false;              // il appelle un sous-VI, qui peut écrire dans une globale

        void add(const Effects& other)
        {
            writes.insert(other.writes.begin(), other.writes.end());
            touches.insert(other.touches.begin(), other.touches.end());
            calls = calls || other.calls;
        }
    };

    static bool wiredWrite(const NodeInfo& info)
    {
        const auto in = info.in.find("in");
        return info.kind == NodeKind::VarWrite && in != info.in.end() && in->second.connected;
    }

    Effects survey(const Diagram& d)
    {
        Effects all;
        for (const Node& n : d.nodes) {
            frameOf_[n.id] = &d;
            Effects own;
            const auto it = va_.nodes.find(n.id);
            if (it != va_.nodes.end()) {
                const NodeInfo& info = it->second;
                if (wiredWrite(info)) own.writes.insert(info.var);
                if (wiredWrite(info) || (info.kind == NodeKind::VarRead && !info.var.empty() && info.usedOut.count("out"))) own.touches.insert(info.var);
                // Un nœud de code ne voit que ses broches ; mais son texte est libre, et rien n'interdit
                // d'y nommer une globale : il est compté comme un appel, par prudence.
                own.calls = info.kind == NodeKind::SubVi || info.kind == NodeKind::Code;
            }
            // Le cadre écarté d'une structure de désactivation n'est pas généré : il ne change rien.
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const bool live = it == va_.nodes.end() || f >= it->second.frameLive.size() || it->second.frameLive[f];
                if (live) own.add(survey(n.frames[f]));
            }
            all.add(own);
            effects_[n.id] = std::move(own);
        }
        return all;
    }

    // Un fil porte la valeur lue à l'instant de la lecture, quoi qu'on écrive ensuite dans la variable.
    // Le plus souvent, la variable ne change pas d'ici au dernier usage de cette valeur : la lecture
    // désigne alors la variable elle-même. Sinon, elle en garde une copie.
    //
    // La valeur sert au plus tard à la fin de l'exécution du diagramme qui contient la lecture (un tour
    // de boucle, un cas, ou le VI entier) : un tunnel de sortie ou un registre en prend copie. Il suffit
    // donc de regarder ce qui s'exécute, dans ce diagramme, entre la lecture et le dernier nœud qui
    // utilise sa valeur : une écriture dans la variable, une structure qui en contient une, ou, pour
    // une globale que le projet modifie, l'appel d'un sous-VI.
    bool changesWhileUsed(const NodeInfo& info, const VarInfo& v) const
    {
        const auto where = frameOf_.find(info.node->id);
        const auto rank = va_.sequence.find(info.node->id);
        if (where == frameOf_.end() || rank == va_.sequence.end()) return true;
        const Diagram& d = *where->second;
        const bool writtenByCalls = v.scope == "global" && analysis_.globals.at(info.var).liveWrites > 0;
        const auto changes = [&](const Effects& e) { return e.writes.count(info.var) > 0 || (writtenByCalls && e.calls); };

        // Dernier nœud à utiliser la valeur. Un bloc « inline » ne calcule rien lui-même : son expression
        // est recopiée chez ceux qui l'utilisent, c'est donc eux qui comptent.
        int last = rank->second;
        bool untilEnd = false;   // la valeur sort par le bord de la structure : elle sert jusqu'à la fin du cadre
        std::vector<std::string> pending{info.node->id};
        std::set<std::string> seen;
        while (!pending.empty()) {
            const std::string from = pending.back();
            pending.pop_back();
            for (const Wire& w : d.wires) {
                if (w.from.node != from || w.from.node == owner_) continue;
                const auto user = va_.nodes.find(w.to.node);
                const auto at = va_.sequence.find(w.to.node);
                if (w.to.node == owner_ || user == va_.nodes.end() || at == va_.sequence.end()) {
                    untilEnd = true;
                } else if (user->second.kind == NodeKind::Block && user->second.block->isInline) {
                    if (seen.insert(w.to.node).second) pending.push_back(w.to.node);
                } else {
                    last = std::max(last, at->second);
                }
            }
        }

        for (const Node& n : d.nodes) {
            const auto at = va_.sequence.find(n.id);
            if (at == va_.sequence.end()) continue;   // un commentaire : il ne s'exécute pas
            if (at->second <= rank->second || (!untilEnd && at->second > last)) continue;
            const auto e = effects_.find(n.id);
            if (e == effects_.end() || !changes(e->second)) continue;
            // Une écriture qui est elle-même le dernier usage (« a = a + 1 ») évalue la valeur avant de l'écraser.
            const auto node = va_.nodes.find(n.id);
            const bool finalWrite = !untilEnd && at->second == last && node != va_.nodes.end() && node->second.kind == NodeKind::VarWrite;
            if (!finalWrite) return true;
        }
        return false;
    }

    // Nom d'une variable sans son espace de noms (« flg::compteur » : « compteur »).
    static std::string localName(const VarInfo& v)
    {
        const std::size_t colon = v.ident.rfind(':');
        return colon == std::string::npos ? v.ident : v.ident.substr(colon + 1);
    }

    // --- Valeurs ---
    // vars_ associe une expression C++ à chaque source de donnée : « nœud.broche » pour la sortie d'un
    // nœud (ou d'une structure vue de l'extérieur), « nœud:broche » pour ce qu'une structure présente
    // à ses cadres (tunnel d'entrée, registre, i, N).

    std::string valueOf(const Endpoint& e) const
    {
        const auto it = vars_.find(e.node + (e.node == owner_ ? ":" : ".") + e.pin);
        return it == vars_.end() ? std::string("0 /* source manquante */") : it->second;
    }

    std::string valueOf(const InputInfo& ii) const
    {
        return convert(valueOf(ii.source), ii.sourceType, ii.type);
    }

    std::string operand(const NodeInfo& info, const PinDef& pin) const
    {
        const auto it = info.in.find(pin.id);
        if (it == info.in.end()) return "0";
        const InputInfo& ii = it->second;
        if (ii.connected) return valueOf(ii);
        return literal(ii.def, ii.type);   // entrée non câblée : valeur par défaut
    }

    // Exemplaire de rang k d'une entrée du groupe répété, parmi les broches du nœud.
    static const PinDef* groupInput(const NodeInfo& info, const std::string& origin, int k)
    {
        for (const PinDef& p : info.inputs)
            if (p.origin == origin && p.copy == k) return &p;
        return nullptr;
    }

    // Opérande d'une entrée du groupe répété. Non câblée, à partir du deuxième exemplaire, une entrée
    // qui porte « next » vaut l'exemplaire précédent plus son pas : des indices qui se suivent, des
    // champs accolés. Un pas pris sur une entrée est une longueur, celle du morceau précédent : négative,
    // elle va jusqu'au bout (une sous-chaîne de longueur −1), et ce qui suit commence au-delà, à la plus
    // grande valeur d'un entier. La somme s'écrit telle quelle quand tout y est connu ; sinon
    // flrt::after la calcule, en la gardant dans les limites d'un entier 32 bits.
    std::string groupOperand(const NodeInfo& info, const PinDef& pin) const
    {
        const auto it = info.in.find(pin.id);
        if (it == info.in.end() || it->second.connected || !pin.chained || pin.copy < 2) return operand(info, pin);
        const std::string beyond = literal(Json(static_cast<double>((std::numeric_limits<int32_t>::max)())), Type::I32);
        long long constant = 0;
        std::vector<std::string> terms;
        std::string base;
        for (int k = pin.copy;; --k) {
            // L'exemplaire k vaut l'exemplaire k − 1, plus le pas pris à l'exemplaire k − 1.
            const PinDef* prev = groupInput(info, pin.origin, k - 1);
            if (!prev) return operand(info, pin);
            constant += pin.nextStep;
            if (!pin.nextPin.empty()) {
                if (const PinDef* step = groupInput(info, pin.nextPin, k - 1)) {
                    const std::string value = groupOperand(info, *step);
                    long long v = 0;
                    if (!integerLiteral(value, v)) terms.push_back("flrt::extent(" + unparenthesized(value) + ")");
                    else if (v < 0) return beyond;    // jusqu'au bout : rien ne vient après
                    else constant += v;
                }
            }
            if (info.in.at(prev->id).connected || prev->copy == 1) {
                base = operand(info, *prev);
                break;
            }
        }
        long long start = 0;
        if (terms.empty() && integerLiteral(base, start)) {
            const long long sum = std::max<long long>(std::numeric_limits<int32_t>::min(),
                                                      std::min<long long>(std::numeric_limits<int32_t>::max(), start + constant));
            return literal(Json(static_cast<double>(sum)), Type::I32);
        }
        std::string call = "flrt::after(" + unparenthesized(base);
        for (const std::string& t : terms) call += ", " + t;
        if (constant != 0) call += ", " + std::to_string(constant);
        return call + ")";
    }

    // --- Nœuds ---

    // Émet les nœuds d'un diagramme dans l'ordre d'exécution. owner : structure dont c'est un cadre.
    void emitScope(const std::vector<std::string>& order, const std::string& owner)
    {
        const std::string outer = owner_;
        owner_ = owner;
        for (const std::string& id : order) emitNode(va_.nodes.at(id));
        owner_ = outer;
    }

    void emitNode(const NodeInfo& info)
    {
        const Node& n = *info.node;
        switch (info.kind) {
            case NodeKind::Invalid:
            case NodeKind::Comment:
                return;

            case NodeKind::VarRead: {
                const VarInfo& v = va_.vars.at(info.var);
                if (!info.usedOut.count("out")) return;   // lecture que rien n'utilise
                if (v.scope == "global") usesGlobals_ = true;
                if (!alwaysCopy_ && !changesWhileUsed(info, v)) {
                    vars_[n.id + ".out"] = v.ident;   // la variable elle-même fait l'affaire
                    return;
                }
                const std::string var = newVar(localName(v) + "_" + n.id);
                heading("Lecture de « " + v.name + " »", n);
                line("const " + cppType(v.type) + " " + var + " = " + v.ident + ";");
                vars_[n.id + ".out"] = var;
                return;
            }

            case NodeKind::VarWrite: {
                const VarInfo& v = va_.vars.at(info.var);
                const InputInfo& ii = info.in.at("in");
                if (!ii.connected) return;   // rien à écrire : la variable garde sa valeur
                const std::string value = unparenthesized(valueOf(ii));
                // Une lecture câblée droit sur l'écriture de la même variable : « x = x; » ne ferait
                // rien, et un compilateur le signale (-Wself-assign).
                if (value == v.ident) return;
                if (v.scope == "global") usesGlobals_ = true;
                heading("Écriture de « " + v.name + " »", n);
                line(v.ident + " = " + value + ";");
                return;
            }

            case NodeKind::SubVi: {
                const ViInterface& ci = analysis_.vis.at(info.callee).iface;
                heading("Sous-VI « " + info.callee + " »", n);
                std::vector<std::string> args;
                const std::string base = asciiIdent(info.callee);
                for (const Terminal& t : ci.inputs) {
                    for (const PinDef& pin : info.inputs) {
                        if (pin.id != t.id) continue;
                        if (!t.inout) {
                            args.push_back(operand(info, pin));
                            continue;
                        }
                        // Entrée et sortie : une variable de l'appel part de ce que reçoit la broche de
                        // gauche ; le VI la modifie, et la broche de droite la donne.
                        const std::string var = newVar(base + "_" + n.id + "_" + t.ident);
                        line(std::string(cppType(t.type)) + " " + var + " = " + unparenthesized(operand(info, pin)) + ";");
                        args.push_back(var);
                        vars_[n.id + "." + t.id] = var;
                    }
                }
                for (const Terminal& t : ci.outputs) {
                    if (t.inout) continue;
                    const std::string var = newVar(base + "_" + n.id + "_" + t.ident);
                    line(std::string(cppType(t.type)) + " " + var + "{};");
                    args.push_back(var);
                    vars_[n.id + "." + t.id] = var;
                }
                line(ci.funcName + "(" + join(args, ", ") + ");");
                calleeHeaders_.insert(ci.funcName + ".h");
                return;
            }

            case NodeKind::Code:
                emitCode(info);
                return;

            case NodeKind::Block:
                emitBlock(info);
                return;

            case NodeKind::While:
            case NodeKind::For:
            case NodeKind::Timed:
                emitStructure(info);
                return;

            case NodeKind::Try:
                emitTry(info);
                return;

            case NodeKind::Case:
                if (info.caseKind == CaseKind::Bool) emitStructure(info);
                else emitCases(info);
                return;

            case NodeKind::Sequence:
                emitSequence(info);
                return;

            case NodeKind::Disable:
                emitDisable(info);
                return;
        }
    }

    void emitBlock(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        for (const std::string& inc : b.includes) includes_.insert(inc);

        std::map<std::string, std::string> outVars;
        // Expression calculée exemplaire par exemplaire (sortie répétée, repli) : « $y » désigne
        // l'exemplaire de rang « current », et l'entrée de repli, le résultat du précédent.
        int current = 1;
        std::string accumulator;
        const auto resolve = [&](const std::string& name, std::string& value) {
            if (name == "T") {
                value = cppType(info.generic);
                return true;
            }
            if (name == "ICI") {   // où se trouve ce bloc : pour dire d'où vient une erreur
                value = cppStringLiteral("VI « " + vi_.name + " », bloc " + n.id);
                return true;
            }
            if (!name.empty() && name[0] == '*') {
                // Tous les exemplaires d'une entrée répétable, dans l'ordre des broches du nœud.
                const PinDef* declared = b.input(name.substr(1));
                if (!declared || !declared->repeats) return false;
                value.clear();
                for (const PinDef& p : info.inputs) {
                    if (p.origin != declared->id) continue;
                    if (!value.empty()) value.push_back(kListSeparator);
                    value += groupOperand(info, p);
                }
                return true;
            }
            if (const PinDef* p = b.input(name)) {
                if (p->repeats) {
                    const PinDef* copy = groupInput(info, p->id, current);
                    if (!copy) return false;
                    value = groupOperand(info, *copy);
                } else if (!b.fold.empty() && name == b.fold && current > 1) {
                    value = accumulator;
                } else {
                    value = operand(info, *p);
                }
                return true;
            }
            if (b.output(name)) {
                value = outVars[name];
                return true;
            }
            if (const ParamDef* p = b.param(name)) {
                // Une constante entière s'écrit dans la base où l'éditeur l'affiche (props.base).
                value = literal(n.props.has(p->id) ? n.props[p->id] : p->def, p->type, n.props["base"].asString());
                return true;
            }
            return false;
        };

        const std::string idPart = b.id.substr(b.id.rfind('.') == std::string::npos ? 0 : b.id.rfind('.') + 1);
        std::string expanded, unknown;

        if (!b.expr.empty() && info.mapRank > 0) {
            // Élément par élément (« map ») : l'expression devient le corps d'une fonction des éléments,
            // que flrt::map_n applique aux tableaux reçus ; une valeur simple vaut pour chaque élément.
            //   const std::vector<double> add_n3 = flrt::map_n([](double e0, double e1) -> double { return e0 + e1; }, x, 2.0);
            const PinDef& out = b.outputs[0];
            std::map<std::string, std::string> element;   // broche -> paramètre de la fonction
            std::vector<std::string> params;
            std::vector<std::string> args;
            for (const PinDef& p : info.inputs) {
                const std::string name = "e" + std::to_string(params.size());
                element[p.id] = name;
                params.push_back(std::string(cppType(Type(info.in.at(p.id).type.base, 0))) + " " + name);
                args.push_back(unparenthesized(operand(info, p)));
            }
            const auto resolveElement = [&](const std::string& name, std::string& value) {
                if (!name.empty() && name[0] == '*') {
                    const PinDef* declared = b.input(name.substr(1));
                    if (!declared || !declared->repeats) return false;
                    value.clear();
                    for (const PinDef& p : info.inputs) {
                        if (p.origin != declared->id) continue;
                        if (!value.empty()) value.push_back(kListSeparator);
                        value += element[p.id];
                    }
                    return true;
                }
                if (const PinDef* p = b.input(name)) {
                    const PinDef* copy = p->repeats ? groupInput(info, p->id, 1) : p;
                    if (!copy) return false;
                    value = element[copy->id];
                    return true;
                }
                return resolve(name, value);
            };
            expandTemplate(b.expr, resolveElement, expanded, unknown);
            // Une entrée que l'expression ne cite pas garde son paramètre (elle compte pour la taille du
            // résultat), marqué pour que le compilateur ne le signale pas.
            for (std::size_t k = 0; k < params.size(); ++k) {
                if (!citesWord(expanded, "e" + std::to_string(k))) params[k] = "[[maybe_unused]] " + params[k];
            }
            const Type result = info.out.at(out.id);
            const std::string var = newVar(idPart + "_" + n.id);
            heading(b.name, n);
            const std::string unused = info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ";
            line(unused + "const " + std::string(cppType(result)) + " " + var + " = flrt::map_n([](" + join(params, ", ") + ") -> " +
                 cppType(Type(result.base, 0)) + " { return " + unparenthesized(expanded) + "; }, " + join(args, ", ") + ");");
            vars_[n.id + "." + out.id] = var;
            return;
        }

        if (!b.expr.empty()) {
            const PinDef& out = b.outputs[0];
            if (b.repeatsOutputs()) {
                // Une sortie par exemplaire du groupe, l'expression calculée pour chacun.
                heading(b.name, n);
                for (const PinDef& copy : info.outputs) {
                    current = copy.copy;
                    expandTemplate(b.expr, resolve, expanded, unknown);
                    const std::string var = newVar(idPart + "_" + n.id + (copy.copy > 1 ? "_" + copy.id : std::string()));
                    const std::string unused = info.usedOut.count(copy.id) ? "" : "[[maybe_unused]] ";
                    line(unused + "const " + std::string(cppType(info.out.at(copy.id))) + " " + var + " = " + expanded + ";");
                    vars_[n.id + "." + copy.id] = var;
                }
                return;
            }
            if (!b.fold.empty()) {
                // Repli : chaque exemplaire s'applique au résultat du précédent, comme des blocs à la suite.
                const int count = b.repeatCount(n.props);
                for (current = 1; current <= count; ++current) {
                    expandTemplate(b.expr, resolve, expanded, unknown);
                    accumulator = expanded;
                }
            } else {
                expandTemplate(b.expr, resolve, expanded, unknown);
            }
            if (b.isInline) {
                // Constante : l'expression est recopiée chez les blocs qui l'utilisent.
                const bool isParamOnly = b.expr.size() > 1 && b.expr[0] == '$' && b.param(b.expr.substr(1)) != nullptr;
                vars_[n.id + "." + out.id] = (isParamOnly || isSimpleToken(expanded)) ? expanded : "(" + expanded + ")";
                return;
            }
            const std::string var = newVar(idPart + "_" + n.id);
            heading(b.name, n);
            // Une sortie d'où ne part aucun fil est calculée quand même (le bloc peut avoir un effet), et
            // marquée pour que le compilateur ne signale pas une variable qui ne sert pas.
            const std::string unused = info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ";
            line(unused + "const " + std::string(cppType(info.out.at(out.id))) + " " + var + " = " + expanded + ";");
            vars_[n.id + "." + out.id] = var;
            return;
        }

        // Une sortie que rien ne lit, ni un fil ni le code du bloc lui-même, est tout de même affectée :
        // sans marque, le compilateur signalerait une variable qui ne sert pas.
        std::map<std::string, int> mentions;
        for (const std::string& tpl : b.code) {
            std::string ignored;
            expandTemplate(tpl, [&](const std::string& name, std::string& value) {
                ++mentions[name];
                value.clear();
                return true;
            }, ignored, unknown);
        }

        heading(b.name, n);
        for (const PinDef& out : b.outputs) {
            const std::string var = newVar(idPart + "_" + n.id + "_" + out.id);
            outVars[out.id] = var;
            vars_[n.id + "." + out.id] = var;
            const bool unread = !info.usedOut.count(out.id) && mentions[out.id] <= 1;
            line(std::string(unread ? "[[maybe_unused]] " : "") + cppType(info.out.at(out.id)) + " " + var + "{};");
        }
        for (const std::string& tpl : b.code) {
            expandTemplate(tpl, resolve, expanded, unknown);
            line(expanded);
        }
    }

    // --- Nœud de code C++ ---
    //
    // Le texte du nœud devient le corps d'une fonction du fichier, écrite avant celle du VI :
    //
    //   // Code C++ « Gain » [n5] : le texte du nœud
    //   void code_n5(double x, const std::vector<double>& t, double& y)     une broche, un paramètre
    //   {
    //       ...le texte...
    //   }
    //
    // et le nœud, dans la fonction du VI, une variable par sortie puis l'appel :
    //
    //   // Code C++ « Gain » [n5]
    //   double y_n5{};
    //   code_n5(v_n2, mesures, y_n5);
    //
    // Une vraie fonction, donc : le texte ne voit que ses broches (aucun nom du code généré ne peut le
    // gêner, ni lui en masquer un), « return » ne quitte que le nœud, et un « break » hors d'une boucle
    // du texte est refusé par le compilateur au lieu d'interrompre une boucle du diagramme. Elle porte
    // un nom, que le débogueur et les messages du compilateur reprennent. Une entrée simple est passée
    // par copie : le texte peut s'en servir comme d'une variable ; une chaîne ou un tableau, par
    // référence constante.
    //
    // Une ligne « #include <...> » du texte ne peut pas rester dans une fonction : elle remonte en
    // tête du fichier, et un commentaire la remplace pour que les lignes gardent leur numéro.
    void emitCode(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::string title = trim(n.props[kCodeTitle].asString());
        const std::string what = title.empty() ? "Code C++" : "Code C++ « " + title + " »";
        const std::string function = kCodePrefix + n.id;
        heading(what, n);
        std::vector<std::string> params, args;
        for (const PinDef& pin : info.inputs) {
            const bool byReference = pin.type == Type::String || pin.type.isArray();
            params.push_back((byReference ? "const " + cppType(pin.type) + "& " : cppType(pin.type) + " ") + pin.name);
            args.push_back(unparenthesized(operand(info, pin)));
        }
        for (const PinDef& pin : info.outputs) {
            const std::string var = newVar(pin.name + "_" + n.id);
            line(cppType(pin.type) + " " + var + "{};");
            params.push_back(cppType(pin.type) + "& " + pin.name);
            args.push_back(var);
            vars_[n.id + "." + pin.id] = var;
        }
        line(function + "(" + join(args, ", ") + ");");

        std::string text = n.props[kCodeText].asString();
        text.erase(std::remove(text.begin(), text.end(), '\r'), text.end());
        while (!text.empty() && text.back() == '\n') text.pop_back();
        // Une chaîne brute peut s'étendre sur plusieurs lignes : y ajouter des espaces la changerait.
        const bool verbatim = text.find("R\"") != std::string::npos;
        const std::string pad = verbatim ? std::string() : std::string(4, ' ');
        const std::vector<std::string> lines = text.empty() ? std::vector<std::string>() : split(text, '\n');
        std::string& f = functions_;
        f += "// " + commentText(what) + " [" + n.id + "] : le texte du nœud\n";
        f += kCodeHead + function + "(" + join(params, ", ") + ")\n{\n";
        for (const std::string& raw : lines) {
            std::string include;
            if (includeOf(raw, include)) {
                includes_.insert(include);
                f += pad + "// #include " + include + " : en tête du fichier\n";
            } else {
                f += (trim(raw).empty() ? std::string() : pad + raw) + "\n";
            }
        }
        f += "}\n\n";
        codeTexts_[n.id] = {static_cast<int>(lines.size()), static_cast<int>(pad.size())};
    }

    // Reconnaît une ligne « #include <x> » ou « #include "x" » ; rend ce qui suit le mot.
    static bool includeOf(const std::string& rawLine, std::string& target)
    {
        std::string s = trim(rawLine);
        if (s.empty() || s[0] != '#') return false;
        s = trim(s.substr(1));
        if (!startsWith(s, "include")) return false;
        s = trim(s.substr(7));
        if (s.size() < 3) return false;
        const char close = s[0] == '<' ? '>' : (s[0] == '"' ? '"' : '\0');
        const std::size_t end = close == '\0' ? std::string::npos : s.find(close, 1);
        if (end == std::string::npos || end < 2) return false;
        // Rien d'autre sur la ligne qu'un commentaire.
        const std::string rest = trim(s.substr(end + 1));
        if (!rest.empty() && !startsWith(rest, "//")) return false;
        target = s.substr(0, end + 1);
        return true;
    }

    // --- Structures ---
    //
    //   boucle For       for (int32_t i = 0; i < N; ++i) { ... }
    //   boucle While     for (;;) { ... if (arrêt) break; }        (le corps s'exécute au moins une fois)
    //   boucle cadencée  flrt::Pacer cadence;  for (;;) { ... if (arrêt) break;  cadence.wait(période); }
    //   condition        if (sélecteur) { ... } else { ... }
    //
    // Un registre à décalage est une variable déclarée avant la boucle et réaffectée en fin
    // d'itération ; un tunnel de sortie, une variable déclarée avant la structure et affectée dedans.
    // Un tunnel d'entrée ne coûte rien : le cadre lit directement la valeur extérieure.
    //
    // Tunnels indexés d'une boucle : en entrée, l'élément du tableau est lu en tête d'itération
    // (flrt::at) et une boucle For s'arrête à la fin du plus court des tableaux ; en sortie, la valeur
    // de chaque itération est ajoutée à un std::vector déclaré avant la boucle.

    struct Register {
        const Tunnel* tunnel;
        std::string var;
    };

    struct Indexed {
        const Tunnel* tunnel;
        std::string array;   // expression du tableau, à l'extérieur de la boucle
    };

    // Tunnel d'entrée dont le tunnel de sortie « t » d'une boucle reçoit la valeur tout droit, par un fil
    // qui va de l'un à l'autre sans rien traverser ; chaîne vide sinon. Un tunnel d'entrée indexé ne
    // compte pas : il donne un élément différent à chaque tour.
    static std::string throughTunnel(const NodeInfo& info, const Tunnel& t)
    {
        const Node& n = *info.node;
        if (info.innerIn.size() != 1) return std::string();
        const auto sink = info.innerIn[0].find(t.id);
        if (sink == info.innerIn[0].end() || !sink->second.connected || sink->second.source.node != n.id) return std::string();
        if (!(sink->second.sourceType == sink->second.type)) return std::string();
        for (const Tunnel& in : n.tunnels)
            if (in.id == sink->second.source.pin) return in.kind == "in" && !in.indexing ? in.id : std::string();
        return std::string();
    }

    void emitStructure(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool isLoop = info.kind != NodeKind::Case;
        const auto inner = [&](const std::string& pin) { return n.id + ":" + pin; };
        const auto outer = [&](const std::string& pin) { return n.id + "." + pin; };

        heading(info.kind == NodeKind::While ? "Boucle While"
                : info.kind == NodeKind::For ? "Boucle For"
                : info.kind == NodeKind::Timed ? "Boucle cadencée"
                : "Condition",
                n);

        // Ce que la structure reçoit de l'extérieur.
        std::vector<Indexed> indexed;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "in") continue;
            const InputInfo& ii = info.in.at(t.id);
            if (!ii.connected) continue;
            if (isLoop && t.indexing) indexed.push_back({&t, valueOf(ii.source)});
            else vars_[inner(t.id)] = valueOf(ii.source);
        }

        std::string count, selector;
        if (info.kind == NodeKind::For) {
            // Nombre d'itérations : N, limité par la taille des tableaux indexés en entrée.
            const InputInfo& wired = info.in.at(kPinCount);
            std::vector<std::string> limits;
            if (wired.connected) limits.push_back(valueOf(wired));
            for (const Indexed& x : indexed) limits.push_back("flrt::size(" + x.array + ")");
            count = limits.empty() ? std::string("0") : limits[0];
            if (limits.size() > 1) count = "flrt::fewest(" + join(limits, ", ") + ")";
            if (!isSimpleToken(count)) {
                const std::string var = newVar("n_" + n.id);
                line("const int32_t " + var + " = " + count + ";");
                count = var;
            }
            vars_[inner(kPinCount)] = count;
        }
        if (info.kind == NodeKind::Case) selector = valueOf(info.in.at(kPinSelector));

        // Registres à décalage. Un registre que personne ne lit n'est pas généré.
        std::vector<Register> registers;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "shift" || !isLoop) continue;
            if (!info.innerUsed.count(t.id) && !info.usedOut.count(t.id)) continue;
            const InputInfo& init = info.in.at(t.id);
            const std::string type = cppType(info.out.at(t.id));
            const std::string var = newVar("reg_" + n.id + "_" + t.id);
            line(type + " " + var + (init.connected ? " = " + valueOf(init) + ";" : "{};") + "   // registre à décalage");
            vars_[inner(t.id)] = var;   // dans la boucle : valeur de l'itération précédente
            vars_[outer(t.id)] = var;   // après la boucle : valeur finale
            registers.push_back({&t, var});
        }

        // Tunnels de sortie lus à l'extérieur.
        std::vector<Register> outputs;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "out" || !info.usedOut.count(t.id)) continue;
            const bool collects = isLoop && t.indexing;
            const std::string var = newVar("tunnel_" + n.id + "_" + t.id);
            // Valeur qui traverse la boucle : un fil tiré tout droit d'un tunnel d'entrée à ce tunnel de
            // sortie. Elle ne dépend d'aucun tour : elle se prend à l'entrée de la boucle, une fois, et
            // vaut donc aussi quand une boucle For ne fait aucun tour.
            const std::string through = isLoop && !collects ? throughTunnel(info, t) : std::string();
            const auto entering = through.empty() ? vars_.end() : vars_.find(inner(through));
            if (entering != vars_.end()) {
                line("const " + std::string(cppType(info.out.at(t.id))) + " " + var + " = " + unparenthesized(entering->second) +
                     ";   // traverse la boucle");
                vars_[outer(t.id)] = var;
                continue;
            }
            line(cppType(info.out.at(t.id)) + " " + var +
                 (collects ? ";   // tunnel de sortie indexé : une valeur par itération" : "{};   // tunnel de sortie"));
            vars_[outer(t.id)] = var;
            outputs.push_back({&t, var});
        }

        // Boucle cadencée : sa cadence tient le compte des tours et des échéances.
        std::string pacer;
        if (info.kind == NodeKind::Timed) {
            pacer = newVar("cadence_" + n.id);
            line("flrt::Pacer " + pacer + ";");
        }

        // Compteur d'itérations : toujours pour une boucle For, et pour une boucle While ou cadencée qui
        // le lit ou qui indexe un tableau.
        bool counted = info.kind == NodeKind::For || info.innerUsed.count(kPinIndex) > 0;
        for (const Indexed& x : indexed)
            if (info.innerUsed.count(x.tunnel->id)) counted = true;
        std::string index;
        if (isLoop && counted) {
            index = newVar("i_" + n.id);
            vars_[inner(kPinIndex)] = index;
        }

        // Condition : où commencent et finissent, dans le texte produit, la ligne « if » et la ligne « else ».
        std::size_t ifStart = 0, ifEnd = 0, elseStart = 0, elseEnd = 0;
        if (info.kind == NodeKind::For) {
            open("for (int32_t " + index + " = 0; " + index + " < " + count + "; ++" + index + ") {");
        } else if (info.kind == NodeKind::While) {
            open(index.empty() ? "for (;;) {" : "for (int32_t " + index + " = 0;; " + index + " = flrt::next_index(" + index + ")) {");
        } else if (info.kind == NodeKind::Timed) {
            // Ce que la boucle donne au début de chaque tour, si le contenu le lit.
            open("for (;;) {");
            if (!index.empty()) line("const int32_t " + index + " = " + pacer + ".turn();");
            if (info.innerUsed.count(kPinElapsed)) {
                const std::string var = newVar("temps_" + n.id);
                line("const double " + var + " = " + pacer + ".elapsed_ms();");
                vars_[inner(kPinElapsed)] = var;
            }
            if (info.innerUsed.count(kPinLate)) {
                const std::string var = newVar("retard_" + n.id);
                line("const bool " + var + " = " + pacer + ".late();");
                vars_[inner(kPinLate)] = var;
            }
        } else {
            ifStart = body_.size();
            open("if (" + selector + ") {");
            ifEnd = body_.size();
        }

        // Élément courant de chaque tableau indexé que la boucle lit.
        for (const Indexed& x : indexed) {
            if (!info.innerUsed.count(x.tunnel->id)) continue;
            const std::string var = newVar("elem_" + n.id + "_" + x.tunnel->id);
            line("const " + cppType(info.innerOut.at(x.tunnel->id)) + " " + var + " = flrt::at(" + x.array + ", " + index + ");");
            vars_[inner(x.tunnel->id)] = var;
        }

        for (std::size_t f = 0; f < n.frames.size(); ++f) {
            if (f > 0) {
                elseStart = body_.size();
                close("} else {");
                ++depth_;
                fresh_ = true;
                elseEnd = body_.size();
            }
            emitScope(info.frameOrder[f], n.id);

            // Fin du cadre : ses lectures se font avec la structure comme propriétaire.
            const std::string outerOwner = owner_;
            owner_ = n.id;
            const std::map<std::string, InputInfo>& sinks = info.innerIn[f];
            if (!outputs.empty() || !registers.empty() || info.kind == NodeKind::While || info.kind == NodeKind::Timed) gap();
            for (const Register& out : outputs) {
                const InputInfo& value = sinks.at(out.tunnel->id);
                if (isLoop && out.tunnel->indexing) line(out.var + ".push_back(" + unparenthesized(valueOf(value)) + ");");
                else line(out.var + " = " + valueOf(value) + ";");
            }
            if (isLoop) emitLoopEnd(info, sinks, registers, pacer);
            owner_ = outerOwner;
        }
        if (info.kind == NodeKind::Case && n.frames.size() == 2) {
            // Un cas qui ne fait rien ne s'écrit pas : pas de « else » vide, et « if (!condition) »
            // quand seul le cas Faux fait quelque chose.
            if (body_.size() == elseEnd) {
                body_.erase(elseStart);
            } else if (elseStart == ifEnd) {
                const std::string indent(static_cast<std::size_t>(depth_ - 1) * 4, ' ');
                body_.replace(ifStart, elseEnd - ifStart, indent + "if (" + negated(selector) + ") {\n");
            }
        }
        close("}");
    }

    // Fin d'itération : condition d'arrêt, puis report des registres. Pour une boucle cadencée
    // (pacer : sa cadence), viennent ensuite la remise à zéro, le nombre de tours et l'attente.
    void emitLoopEnd(const NodeInfo& info, const std::map<std::string, InputInfo>& sinks, const std::vector<Register>& registers,
                     const std::string& pacer)
    {
        const Node& n = *info.node;
        const auto readsRegister = [&](const InputInfo& ii, const std::string& except) {
            if (ii.source.node != n.id || ii.source.pin == except) return false;
            for (const Register& r : registers)
                if (r.tunnel->id == ii.source.pin) return true;
            return false;
        };

        // La condition d'arrêt se lit avant le report des registres : elle peut dépendre de l'un d'eux.
        std::string stop;
        if (info.kind == NodeKind::While) {
            const InputInfo& ii = sinks.at(kPinStop);
            stop = valueOf(ii.source);
            if (readsRegister(ii, std::string())) {
                const std::string var = newVar("stop_" + n.id);
                line("const bool " + var + " = " + stop + ";");
                stop = var;
            }
        }
        // Boucle cadencée : ce qu'elle relit à chaque tour se lit de même avant le report des registres.
        std::string reset, turns, period;
        if (info.kind == NodeKind::Timed) {
            const auto read = [&](const char* pin, const char* type, const std::string& hint) {
                const InputInfo& ii = sinks.at(pin);
                if (!ii.connected) return std::string();
                std::string value = unparenthesized(valueOf(ii));
                if (readsRegister(ii, std::string())) {
                    const std::string var = newVar(hint + "_" + n.id);
                    line(std::string("const ") + type + " " + var + " = " + value + ";");
                    value = var;
                }
                return value;
            };
            stop = read(kPinStop, "bool", "stop");
            reset = read(kPinReset, "bool", "raz");
            turns = read(kPinTurns, "int32_t", "tours");
            period = read(kPinPeriod, "double", "periode");
        }

        // Si un registre reçoit directement la valeur d'un autre (échange, décalage en chaîne), toutes
        // les nouvelles valeurs sont calculées avant la première affectation.
        bool crossed = false;
        for (const Register& r : registers)
            if (readsRegister(sinks.at(r.tunnel->id), r.tunnel->id)) crossed = true;

        std::vector<std::pair<std::string, std::string>> updates;   // variable, nouvelle valeur
        for (const Register& r : registers) {
            const InputInfo& next = sinks.at(r.tunnel->id);
            if (next.source.node == n.id && next.source.pin == r.tunnel->id) continue;   // relié à lui-même : inchangé
            std::string value = valueOf(next);
            if (crossed) {
                const std::string tmp = newVar(r.var + "_suivant");
                line("const " + std::string(cppType(info.out.at(r.tunnel->id))) + " " + tmp + " = " + value + ";");
                value = tmp;
            }
            updates.push_back({r.var, value});
        }
        for (const auto& u : updates) line(u.first + " = " + u.second + ";");
        // « Arrêter si vrai », ou « continuer si vrai » : la même borne, lue dans l'autre sens.
        if (info.kind == NodeKind::While) line("if (" + (continuesWhileTrue(n) ? negated(stop) : stop) + ") break;");
        if (info.kind == NodeKind::Timed) {
            // Dans cet ordre : s'arrêter ; sinon repartir du tour 0 si on le demande ; sinon s'arrêter au
            // bout de N tours ; sinon attendre l'échéance du tour suivant.
            if (!stop.empty() && stop != "false") line("if (" + stop + ") break;");
            if (!reset.empty() && reset != "false") line((reset == "true" ? std::string() : "if (" + reset + ") ") + pacer + ".restart();");
            if (!turns.empty()) line("if (" + pacer + ".done(" + turns + ")) break;");
            line(pacer + ".wait(" + (period.empty() ? std::string("0.0") : period) + ");");
        }
    }

    // --- Structures sans boucle : condition à plusieurs cas, séquence, désactivation ---
    //
    //   condition sur un entier   switch (sélecteur) { case 1: case 2: { ... break; } default: { ... break; } }
    //   condition sur une chaîne  if (s == "a" || s == "b") { ... } else if (s == "c") { ... } else { ... }
    //   séquence                  { ... } { ... }   un bloc par cadre, dans l'ordre ; un passage d'un cadre aux
    //                             suivants est une variable déclarée avant le premier bloc
    //   désactivation             le cadre retenu seul ; ou les deux, entre #if defined(FL_DEBUG) / #else / #endif
    //   gestion d'erreur          try { ... } catch (...) { ... } ; voir emitTry

    // Tunnels d'entrée : les cadres lisent directement la valeur extérieure.
    void bindInputs(const NodeInfo& info)
    {
        const Node& n = *info.node;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "in") continue;
            const InputInfo& ii = info.in.at(t.id);
            if (ii.connected) vars_[n.id + ":" + t.id] = valueOf(ii.source);
        }
    }

    // Tunnels de sortie lus à l'extérieur : une variable déclarée avant la structure.
    std::vector<Register> declareOutputs(const NodeInfo& info)
    {
        const Node& n = *info.node;
        std::vector<Register> outputs;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "out" || !info.usedOut.count(t.id)) continue;
            const std::string var = newVar("tunnel_" + n.id + "_" + t.id);
            line(cppType(info.out.at(t.id)) + " " + var + "{};   // tunnel de sortie");
            vars_[n.id + "." + t.id] = var;
            outputs.push_back({&t, var});
        }
        return outputs;
    }

    // Contenu du cadre f, puis ce qu'il câble sur les tunnels de sortie.
    void emitFrame(const NodeInfo& info, std::size_t f, const std::vector<Register>& outputs)
    {
        const Node& n = *info.node;
        emitScope(info.frameOrder[f], n.id);
        const std::string outerOwner = owner_;
        owner_ = n.id;
        const std::map<std::string, InputInfo>& sinks = info.innerIn[f];
        bool first = true;
        for (const Register& out : outputs) {
            const InputInfo& value = sinks.at(out.tunnel->id);
            if (!value.connected) continue;   // séquence : c'est un autre cadre qui donne sa valeur au tunnel
            if (first) gap();
            first = false;
            line(out.var + " = " + valueOf(value) + ";");
        }
        owner_ = outerOwner;
    }

    // Gestion d'erreur. C++ n'a pas de « finally » : quand le cadre « Dans tous les cas » fait quelque
    // chose, l'erreur qui doit poursuivre son chemin est mise de côté, le cadre s'exécute, puis elle
    // repart.
    //
    //   std::exception_ptr suite;
    //   try {
    //       try {   // essayer
    //       } catch (...) {   // en cas d'erreur
    //           const flrt::Error erreur = flrt::current_error();
    //           if (relancer) throw;
    //       }
    //   } catch (...) {
    //       suite = std::current_exception();
    //   }
    //   {   // dans tous les cas
    //   }
    //   if (suite) std::rethrow_exception(suite);
    //
    // Sans « Dans tous les cas », il reste un try / catch ; sans rien dans « En cas d'erreur », l'erreur
    // n'est pas attrapée ; et si rien ne s'écrit dans « Essayer », aucune erreur ne peut y naître.
    void emitTry(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::size_t start = body_.size();
        const bool wasFresh = fresh_;
        const int depth = depth_;
        heading("Gestion d'erreur", n);
        bindInputs(info);
        const std::size_t before = body_.size();
        const std::vector<Register> outputs = declareOutputs(info);

        // « Dans tous les cas » : écrit à part, pour savoir s'il y a quelque chose à y faire.
        const std::size_t lastAt = body_.size();
        const bool lastFresh = fresh_;
        emitBlockFrame(info, kTryFinally, outputs, "dans tous les cas");
        const std::string last = body_.substr(lastAt);
        body_.erase(lastAt);
        fresh_ = lastFresh;
        const bool always = !last.empty();

        const std::size_t guardAt = body_.size();
        const bool guardFresh = fresh_;
        std::string pending;
        if (always) {
            pending = newVar("suite_" + n.id);
            line("std::exception_ptr " + pending + ";   // l'erreur qui reprendra son chemin après « dans tous les cas »");
        }
        if (info.catches && always) open("try {");
        open(info.catches || always ? "try {   // essayer" : "{   // essayer");
        const std::size_t inside = body_.size();
        emitFrame(info, kTryBody, outputs);
        if (body_.size() == inside) {
            // Rien à essayer : aucune erreur ne peut être levée ici. Reste ce qui se fait dans tous les cas.
            body_.erase(guardAt);
            depth_ = depth;
            fresh_ = guardFresh;
            if (always) {
                body_ += last;
                fresh_ = false;
            } else if (body_.size() == before) {
                body_.erase(start);
                fresh_ = wasFresh;
            }
            return;
        }

        if (info.catches) {
            close("} catch (...) {   // en cas d'erreur");
            ++depth_;
            fresh_ = true;
            const std::size_t handler = body_.size();
            if (info.innerUsed.count(kPinErrorCode) || info.innerUsed.count(kPinErrorMessage)) {
                const std::string caught = newVar("erreur_" + n.id);
                line("const flrt::Error " + caught + " = flrt::current_error();");
                vars_[n.id + ":" + kPinErrorCode] = caught + ".code";
                vars_[n.id + ":" + kPinErrorMessage] = caught + ".message";
            }
            emitFrame(info, kTryCatch, outputs);
            // La borne « relancer » : vraie, l'erreur reprend son chemin une fois ce cadre terminé.
            const auto again = info.innerIn[kTryCatch].find(kPinRethrow);
            if (again != info.innerIn[kTryCatch].end() && again->second.connected) {
                const std::string outerOwner = owner_;
                owner_ = n.id;
                const std::string value = valueOf(again->second.source);
                owner_ = outerOwner;
                if (value != "false" && body_.size() != handler) gap();
                if (value == "true") line("throw;");
                else if (value != "false") line("if (" + value + ") throw;");
            }
            if (body_.size() == handler) line("// rien à faire : l'erreur s'arrête ici");
            close("}");
        }
        if (always) {
            close("} catch (...) {");
            ++depth_;
            fresh_ = true;
            line(pending + " = std::current_exception();");
            close("}");
            body_ += last;
            fresh_ = false;
            line("if (" + pending + ") std::rethrow_exception(" + pending + ");");
        } else if (!info.catches) {
            close("}");
        }
    }

    // Le cadre f entre accolades, avec une note sur la ligne d'ouverture. Un cadre qui ne produit
    // aucune instruction ne s'écrit pas du tout. Renvoie vrai si quelque chose a été écrit.
    bool emitBlockFrame(const NodeInfo& info, std::size_t f, const std::vector<Register>& outputs, const std::string& note)
    {
        const std::size_t start = body_.size();
        const bool wasFresh = fresh_;
        open("{   // " + note);
        const std::size_t inside = body_.size();
        emitFrame(info, f, outputs);
        if (body_.size() == inside) {
            body_.erase(start);
            --depth_;
            fresh_ = wasFresh;
            return false;
        }
        close("}");
        return true;
    }

    void emitSequence(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::size_t start = body_.size();
        const bool wasFresh = fresh_;
        heading("Séquence", n);
        bindInputs(info);
        const std::size_t before = body_.size();
        std::vector<Register> outputs = declareOutputs(info);
        // Passages : ce qu'un cadre y câble va dans une variable qui survit à son bloc, et que les cadres
        // suivants lisent. Un passage que rien ne lit n'est pas généré.
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "pass" || !info.innerUsed.count(t.id)) continue;
            const std::string var = newVar("passage_" + n.id + "_" + t.id);
            line(cppType(info.innerOut.at(t.id)) + " " + var + "{};   // passage vers les cadres suivants");
            vars_[n.id + ":" + t.id] = var;
            outputs.push_back({&t, var});
        }
        for (std::size_t f = 0; f < n.frames.size(); ++f) emitBlockFrame(info, f, outputs, "cadre " + std::to_string(f + 1));
        if (body_.size() == before) {   // des cadres vides : la séquence ne laisse aucune trace
            body_.erase(start);
            fresh_ = wasFresh;
        }
    }

    // Identifiant local à la fonction (variable, paramètre, résultat d'un bloc), par opposition à un
    // littéral, une globale ou une expression.
    static bool isLocalName(const std::string& expr)
    {
        if (!isSimpleToken(expr) || expr.find(':') != std::string::npos || expr.find('.') != std::string::npos) return false;
        return !(expr[0] >= '0' && expr[0] <= '9') && expr != "true" && expr != "false";
    }

    void emitDisable(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::string state = disableState(n);
        const std::string title = "// Structure de désactivation [" + n.id + "] : ";
        bindInputs(info);
        gap();
        if (state != kDisableDebug) {
            const std::size_t f = state == kDisableOn ? 0 : 1;
            const std::size_t titleAt = body_.size();
            line(title + (f == 0 ? "cadre Actif" : "cadre Inactif"));
            const std::vector<Register> outputs = declareOutputs(info);
            if (!emitBlockFrame(info, f, outputs, f == 0 ? "actif" : "inactif") && outputs.empty()) {
                // Rien à exécuter : c'est du code désactivé, et le C++ le dit.
                body_.erase(titleAt);
                line(title + (f == 0 ? "rien à exécuter" : "code désactivé"));
            }
            return;
        }

        line(title + "cadre Actif en mode Débogage (FL_DEBUG), cadre Inactif sinon");
        const std::vector<Register> outputs = declareOutputs(info);
        // Ce qu'un seul des deux cadres utilise passerait pour inutilisé dans l'autre mode de build.
        std::vector<std::string> kept;
        const auto keep = [&](const std::string& name) {
            if (isLocalName(name) && std::find(kept.begin(), kept.end(), name) == kept.end()) kept.push_back(name);
        };
        for (const Tunnel& t : n.tunnels) {
            const auto in = info.in.find(t.id);
            if (t.kind == "in" && in != info.in.end() && in->second.connected && info.innerUsed.count(t.id)) keep(valueOf(in->second.source));
        }
        const auto effects = effects_.find(n.id);
        if (effects != effects_.end()) {
            for (const std::string& id : effects->second.touches) {
                const auto v = va_.vars.find(id);
                if (v != va_.vars.end() && v->second.scope != "global") keep(v->second.ident);
            }
        }
        if (!kept.empty()) {
            std::string uses;
            for (const std::string& name : kept) uses += "(void)" + name + "; ";
            line(uses + (kept.size() == 1 ? "  // utilisé selon le mode : jamais signalé comme inutilisé" : "  // utilisés selon le mode : jamais signalés comme inutilisés"));
        }
        const auto capture = [&](std::size_t f, const char* note) {
            const std::size_t start = body_.size();
            const bool wasFresh = fresh_;
            emitBlockFrame(info, f, outputs, note);
            const std::string text = body_.substr(start);
            body_.erase(start);
            fresh_ = wasFresh;
            return text;
        };
        const std::string active = capture(0, "actif");
        const std::string inactive = capture(1, "inactif");
        if (active.empty() && inactive.empty()) return;
        if (!active.empty() && !inactive.empty()) body_ += "#if defined(FL_DEBUG)\n" + active + "#else\n" + inactive + "#endif\n";
        else if (!active.empty()) body_ += "#if defined(FL_DEBUG)\n" + active + "#endif\n";
        else body_ += "#if !defined(FL_DEBUG)\n" + inactive + "#endif\n";
        fresh_ = false;
    }

    // Condition sur un entier ou une chaîne : un cas par valeur ou groupe de valeurs, et un cas par défaut.
    void emitCases(const NodeInfo& info)
    {
        const Node& n = *info.node;
        heading("Condition", n);
        bindInputs(info);
        const std::vector<Register> outputs = declareOutputs(info);
        std::string selector = valueOf(info.in.at(kPinSelector));

        if (info.caseKind == CaseKind::Int) {
            open("switch (" + unparenthesized(selector) + ") {");
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const Diagram& frame = n.frames[f];
                std::vector<std::string> labels;
                for (const Json& v : frame.values.items()) labels.push_back("case " + unparenthesized(cppIntLiteral(v.asInt(0))) + ":");
                if (frame.isDefault) labels.push_back("default:");
                if (labels.empty()) continue;
                for (std::size_t k = 0; k + 1 < labels.size(); ++k) line(labels[k]);
                open(labels.back() + " {");
                emitFrame(info, f, outputs);
                line("break;");
                close("}");
            }
            close("}");
            return;
        }

        // Chaîne : des comparaisons en chaîne, le cas par défaut en dernier.
        if (!isLocalName(selector) && !isSimpleToken(selector)) {
            const std::string var = newVar("sel_" + n.id);
            line("const std::string " + var + " = " + unparenthesized(selector) + ";");
            selector = var;
        }
        std::size_t fallback = n.frames.size();
        bool first = true;
        for (std::size_t f = 0; f < n.frames.size(); ++f) {
            const Diagram& frame = n.frames[f];
            if (frame.isDefault) {
                fallback = f;
                continue;
            }
            std::vector<std::string> tests;
            for (const Json& v : frame.values.items()) tests.push_back(selector + " == " + cppStringLiteral(v.asString()));
            if (tests.empty()) continue;
            if (first) {
                open("if (" + join(tests, " || ") + ") {");
            } else {
                close("} else if (" + join(tests, " || ") + ") {");
                ++depth_;
                fresh_ = true;
            }
            first = false;
            emitFrame(info, f, outputs);
        }
        if (fallback == n.frames.size()) {
            if (!first) close("}");
            return;
        }
        if (first) {   // que le cas par défaut : il s'exécute toujours
            emitBlockFrame(info, fallback, outputs, "cas par défaut");
            return;
        }
        // Un cas par défaut qui ne fait rien ne s'écrit pas.
        const std::size_t elseStart = body_.size();
        close("} else {");
        ++depth_;
        fresh_ = true;
        const std::size_t elseEnd = body_.size();
        emitFrame(info, fallback, outputs);
        if (body_.size() == elseEnd) body_.erase(elseStart);
        close("}");
    }

    const Project& project_;
    const ProjectAnalysis& analysis_;
    const Vi& vi_;
    const ViAnalysis& va_;
    std::map<std::string, std::string> vars_;   // source de donnée -> expression C++ (voir valueOf)
    std::set<std::string> used_;                // identifiants déjà utilisés dans la fonction
    std::set<std::string> temps_;               // parmi eux, les variables intermédiaires (voir newVar)
    std::set<std::string> includes_;
    std::set<std::string> calleeHeaders_;
    bool usesGlobals_ = false;                  // le VI lit ou écrit une variable globale
    bool alwaysCopy_ = false;                   // chaque lecture de variable prend une copie (vérification)
    std::map<std::string, Effects> effects_;           // par nœud : ce que son exécution peut changer
    std::map<std::string, const Diagram*> frameOf_;   // diagramme qui contient chaque nœud
    std::map<std::string, std::pair<int, int>> codeTexts_;   // par nœud de code : lignes de son texte, espaces ajoutées devant
    std::string functions_;                     // fonctions des nœuds de code, écrites avant celle du VI
    std::string body_;
    std::string owner_;                         // structure dont on émet un cadre ; vide au niveau du VI
    int depth_ = 1;                             // niveau d'indentation
    bool fresh_ = true;                         // rien n'a encore été écrit dans le bloc courant
};

std::string typeWord(Type t)
{
    if (t.isArray()) return "v1,v2,…";
    switch (t.base) {
        case Base::Bool: return "true|false";
        case Base::I32: return "entier";
        case Base::F64: return "nombre";
        case Base::String: return "texte";
        default: break;
    }
    return "valeur";
}

// Fonction de flrt::Args qui lit une entrée de ce type ; vide si le type ne se lit pas sur la
// ligne de commande (tableau de tableaux).
std::string argReader(Type t)
{
    if (t.rank > 1) return std::string();
    std::string name;
    switch (t.base) {
        case Base::Bool: name = "get_bool"; break;
        case Base::I32: name = "get_i32"; break;
        case Base::F64: name = "get_f64"; break;
        case Base::String: name = "get_string"; break;
        default: return std::string();
    }
    return t.rank == 1 ? name + "_array" : name;
}

std::string cmakeLists(const Project& project, const GeneratedProject& gen)
{
    bool hasC = false;
    for (const fs::path& p : project.userSources)
        if (toLowerAscii(fromPath(p.extension())) == ".c") hasC = true;

    std::string s;
    s += "# Généré par Filaire " + std::string(kVersion) + " — projet « " + project.name + " ».\n";
    s += "# Permet de compiler le code généré sans l'outil :\n";
    s += "#   cmake -S . -B out && cmake --build out\n";
    s += "cmake_minimum_required(VERSION 3.10)\n";
    s += "project(" + gen.exeName + " LANGUAGES " + (hasC ? "C CXX" : "CXX") + ")\n\n";
    s += "set(CMAKE_CXX_STANDARD 17)\nset(CMAKE_CXX_STANDARD_REQUIRED ON)\nset(CMAKE_CXX_EXTENSIONS OFF)\n";
    s += "if(MSVC)\n  add_compile_options(/utf-8)\nendif()\n\n";
    s += "add_executable(" + gen.exeName + "\n";
    for (const std::string& src : gen.sources) s += "  " + src + "\n";
    for (const fs::path& p : project.userSources) s += "  \"../../blocs/" + fromPath(p.filename()) + "\"\n";
    s += ")\n";
    s += "target_include_directories(" + gen.exeName + " PRIVATE .";
    if (project.hasUserBlocksDir) s += " ../../blocs";
    s += ")\n";
    s += "# FL_DEBUG : ce que les structures de désactivation réservent au mode Débogage.\n";
    s += "target_compile_definitions(" + gen.exeName + " PRIVATE $<$<CONFIG:Debug>:FL_DEBUG>)\n";
    return s;
}

}  // namespace

// Variables globales du projet : déclarées dans fl_globals.h, définies une fois dans fl_globals.cpp.
// Une constante tient tout entière dans l'en-tête (« inline constexpr », ou « inline const » pour une
// chaîne ou un tableau) : le compilateur la voit partout, et rien ne peut l'affecter.
std::vector<GeneratedFile> generateGlobals(const Project& project, const ProjectAnalysis& analysis)
{
    bool arrays = false;
    for (const auto& kv : analysis.globals) arrays = arrays || kv.second.type.isArray();

    std::string constants, declared, defined;
    for (const Variable& g : project.globals) {
        const VarInfo& v = analysis.globals.at(g.id);
        const std::string name = v.ident.substr(v.ident.rfind(':') + 1);
        std::string note = "   // « " + commentText(v.name) + " »";
        if (!trim(g.description).empty()) note += " : " + commentText(g.description);
        if (v.constant) {
            const bool scalar = !v.type.isArray() && !(v.type == Type::String);
            constants += std::string("inline ") + (scalar ? "constexpr " : "const ") + declaration(name, v.def, v.type, v.base) + note + "\n";
        } else {
            declared += "extern " + cppType(v.type) + " " + name + ";" + note + "\n";
            defined += declaration(name, v.def, v.type, v.base) + "\n";
        }
    }

    std::string h = banner("variables globales du projet « " + project.name + " »");
    h += "#pragma once\n\n#include <cstdint>\n#include <string>\n";
    if (arrays) h += "#include <vector>\n";
    h += "\nnamespace flg {\n";
    if (!constants.empty()) h += "\n// Constantes du projet.\n" + constants;
    if (!declared.empty())
        h += "\n// Communes à tous les VI du projet ; chacune part de sa valeur initiale au lancement du programme.\n" + declared;
    h += "\n}  // namespace flg\n";

    std::string c = banner("valeur initiale des variables globales du projet « " + project.name + " »");
    c += "#include \"fl_globals.h\"\n\nnamespace flg {\n\n";
    c += defined.empty() ? std::string("// Ce projet n'a que des constantes : elles sont tout entières dans fl_globals.h.\n") : defined;
    c += "\n}  // namespace flg\n";
    return {{"fl_globals.h", h}, {"fl_globals.cpp", c}};
}

SourcePlace locate(const GeneratedProject& generated, const std::string& file, int line, int column)
{
    SourcePlace place;
    std::string name = file;
    const std::size_t slash = name.find_last_of("/\\");
    if (slash != std::string::npos) name = name.substr(slash + 1);
    for (const GeneratedFile& f : generated.files) {
        // Sous Windows, le compilateur peut rendre le nom dans une autre casse que celle du fichier.
        if (f.vi.empty() || toLowerAscii(f.name) != toLowerAscii(name)) continue;
        place.vi = f.vi;
        const SourceMark* found = nullptr;
        for (const SourceMark& m : f.marks) {
            if (m.line > line) break;
            found = &m;
        }
        if (!found) return place;
        place.node = found->node;
        if (found->textLines > 0 && line < found->line + found->textLines) {
            place.line = line - found->line + 1;
            place.column = std::max(0, column - found->indent);
        }
        return place;
    }
    return place;
}

std::string executableName(const Project& project)
{
    const std::string id = asciiIdent(project.name);
    return id.empty() ? std::string("programme") : id;
}

std::vector<GeneratedFile> generateVi(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    ViGenerator gen(project, analysis, project.vis.at(viName));
    return gen.run();
}

// Vrai si le programme lit lui-même ses arguments : un VI qu'il exécute contient le bloc « Arguments
// du programme ».
static bool readsOwnArguments(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    for (const std::string& vi : analysis.closure(viName)) {
        bool found = false;
        forEachNode(project.vis.at(vi).diagram, [&](const Node& n) {
            if (n.type == "sys.args") found = true;
        });
        if (found) return true;
    }
    return false;
}

GeneratedFile generateMain(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    const ViInterface& iface = analysis.vis.at(viName).iface;
    const std::string exe = executableName(project);
    const bool ownArguments = readsOwnArguments(project, analysis, viName);

    std::string s = banner("point d'entrée du projet « " + project.name + " » : exécute le VI principal « " + viName + " ».");
    s += "#include <cstdio>\n#include <string>\n\n";
    s += "#define FLRT_MAIN   // active la lecture des options (flrt::Args) dans fl_runtime.h\n";
    s += "#include \"fl_runtime.h\"\n#include \"" + iface.funcName + ".h\"\n\n";
    s += "int main(int argc, char** argv)\n{\n";
    s += "    flrt::init_console();\n";
    if (ownArguments) {
        s += "    // Le programme lit ses arguments (bloc « Arguments du programme ») : ce qui n'est pas une\n";
        s += "    // entrée du VI principal lui revient, --help compris.\n";
        s += "    flrt::Args args(argc, argv, true);\n";
    } else {
        s += "    flrt::Args args(argc, argv);\n";
    }

    // Aide : une ligne par entrée.
    std::string usage = "Usage : " + exe;
    for (const Terminal& t : iface.inputs)
        if (!argReader(t.type).empty()) usage += " [--" + t.ident + "=<" + typeWord(t.type) + ">]";
    s += "    if (args.help()) {\n";
    s += "        std::puts(" + cppStringLiteral(usage) + ");\n";
    for (const Terminal& t : iface.inputs) {
        if (argReader(t.type).empty()) continue;
        std::string def = plainValue(t.def, t.type, t.base);
        if (t.type == Type::String) def = "\"" + def + "\"";
        else if (t.type.isArray() && def.empty()) def = "tableau vide";
        s += "        std::puts(" + cppStringLiteral("  --" + t.ident + "   " + t.name + " (" + typeLabel(t.type) + ", défaut : " + def + ")") + ");\n";
    }
    s += "        return 0;\n    }\n";

    if (!iface.inputs.empty()) {
        s += "\n    // Entrées du VI principal : valeur initiale, modifiable par --nom=valeur.\n";
        for (const Terminal& t : iface.inputs) {
            const std::string reader = argReader(t.type);
            const std::string value = literal(t.def, t.type, t.base);
            // Une entrée et sortie est modifiée par le VI, puis affichée avec les sorties.
            s += "    " + std::string(t.inout ? "" : "const ") + cppType(t.type) + " " + t.ident + " = " +
                 (reader.empty() ? value : "args." + reader + "(" + cppStringLiteral(t.ident) + ", " + value + ")") + ";\n";
        }
    }
    s += "    if (!args.ok()) return 2;\n";

    std::vector<std::string> callArgs;
    for (const Terminal& t : iface.inputs) callArgs.push_back(t.ident);
    bool declared = false;
    for (const Terminal& t : iface.outputs) {
        if (t.inout) continue;
        if (!declared) s += "\n    // Sorties du VI principal.\n";
        declared = true;
        s += "    " + std::string(cppType(t.type)) + " " + t.ident + "{};\n";
        callArgs.push_back(t.ident);
    }
    s += "\n    try {\n        " + iface.funcName + "(" + join(callArgs, ", ") + ");\n";
    s += "    } catch (...) {\n";
    s += "        return flrt::uncaught_error();   // une erreur que rien n'a attrapée : son message, puis un code de sortie non nul\n";
    s += "    }\n";
    if (!iface.outputs.empty()) {
        s += "\n";
        for (const Terminal& t : iface.outputs) {
            // Une sortie entière s'affiche dans sa base : « masque = 0x0FFF ».
            if (!t.base.empty() && t.type.base == Base::I32)
                s += "    flrt::show_based(" + cppStringLiteral(t.name) + ", " + t.ident + ", " + (t.base == "hex" ? "16" : "2") + ");\n";
            else
                s += "    flrt::show(" + cppStringLiteral(t.name) + ", " + t.ident + ");\n";
        }
    }
    s += "    return 0;\n}\n";
    return {"main.cpp", s};
}

bool generateProject(const Project& project, const ProjectAnalysis& analysis, GeneratedProject& out, std::string& err)
{
    out = GeneratedProject();
    if (project.mainVi.empty() || !project.vis.count(project.mainVi)) {
        err = "Le projet n'a pas de VI principal valide.";
        return false;
    }
    const std::vector<std::string> needed = analysis.closure(project.mainVi);
    for (const std::string& vi : needed) {
        if (!analysis.vis.at(vi).ok) {
            err = "Le VI « " + vi + " » contient des erreurs : corrigez-les avant de générer le code.";
            return false;
        }
    }

    out.exeName = executableName(project);
    out.files.push_back(generateMain(project, analysis, project.mainVi));
    out.sources.push_back("main.cpp");
    for (const std::string& vi : needed) {
        for (GeneratedFile& f : generateVi(project, analysis, vi)) {
            if (endsWith(f.name, ".cpp")) out.sources.push_back(f.name);
            out.files.push_back(std::move(f));
        }
    }

    if (!project.globals.empty()) {
        for (GeneratedFile& f : generateGlobals(project, analysis)) {
            if (endsWith(f.name, ".cpp")) out.sources.push_back(f.name);
            out.files.push_back(std::move(f));
        }
    }

    // La bibliothèque d'exécution : fl_runtime.h, inclus partout ; fl_text.h, fl_files.h et fl_algebra.h,
    // par les blocs de chaînes, de fichiers et d'algèbre qui s'en servent.
    for (const char* header : {"fl_runtime.h", "fl_text.h", "fl_files.h", "fl_algebra.h"}) {
        std::string text;
        if (!loadResource(std::string("resources/") + header, text)) {
            err = std::string("ressource interne manquante : ") + header;
            return false;
        }
        out.files.push_back({header, text});
    }
    out.files.push_back({"CMakeLists.txt", cmakeLists(project, out)});
    return true;
}

}  // namespace fl
