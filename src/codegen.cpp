#include "codegen.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <limits>
#include <map>
#include <set>

#include "macros.h"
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
    const bool byReference = (t.type == Type::String || t.type.isArray() || t.type == Type::Matrix) && !t.written;
    // Une entrée que le VI ne lit pas, ou qu'il ne lit que pour la confier à un tunnel dont rien ne se sert.
    const std::string unused = definition && (!t.read || unnamed) ? "[[maybe_unused]] " : "";
    return unused + (byReference ? "const " + type + "& " : type + " ") + t.ident;
}

// Ce que la forme variadique d'un VI (0.22) change à sa fonction, sous les noms que le générateur a
// choisis : le nombre et « ... » de la liste variable du C, le paquet de paramètres du modèle variadique.
struct Variadic {
    std::string count;     // liste du C : le paramètre qui porte le nombre d'arguments
    std::string inPack;    // modèle : le paquet de l'entrée répétable
    std::string outPack;   // modèle, sortie répétable seule : le paquet des références de ses sorties
};

// body : pour la définition, le corps de la fonction ; vide pour la déclaration de l'en-tête. Sous une
// forme variadique, l'entrée répétable passe dans la liste ou le paquet, qui viennent les derniers ; la
// sortie répétable aussi, sous la forme du C, ou quand elle est seule sous le modèle.
std::string signature(const ViInterface& iface, bool definition, const std::string& body = std::string(), const Variadic& vd = Variadic())
{
    const bool list = iface.form == "c";
    const bool pack = iface.form == "template";
    const Terminal* rin = iface.repeatedInput();
    const Terminal* rout = iface.repeatedOutput();
    std::vector<std::string> params;
    for (const Terminal& t : iface.inputs) {
        if (t.repeats && (list || pack)) continue;
        params.push_back(paramDecl(t, false, definition, definition && !namedInCode(body, t.ident)));
    }
    for (const Terminal& t : iface.outputs) {
        if (t.inout) continue;   // une entrée et sortie est déjà parmi les entrées
        if (t.repeats && (list || (pack && !rin))) continue;
        params.push_back(paramDecl(t, true, definition, false));
    }
    if (list) params.push_back("int32_t " + vd.count + ", ...");
    if (pack && rin) params.push_back(std::string(definition && !namedInCode(body, vd.inPack) ? "[[maybe_unused]] " : "") + "const T&... " + vd.inPack);
    else if (pack && rout) params.push_back("T&... " + vd.outPack);
    return std::string(pack ? "template <typename... T>\n" : "") + "void " + iface.funcName + "(" + join(params, ", ") + ")";
}

// Type que va_arg lit pour un élément transmis par la liste variable du C : un booléen y arrive promu en int.
std::string promotedType(Type t)
{
    return t == Type::Bool ? "int" : cppType(t);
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

std::string unparenthesized(const std::string& expr);
std::string literal(const Json& v, Type t, const std::string& base = std::string());
bool isSimpleToken(const std::string& s);

// Éléments d'un tableau, entre accolades : le type n'est écrit qu'une fois, devant le tableau entier
// (0.18) : « {{1.0, 0.0}, {0.0, 1.0}} », « {"a", "b"} » pour des chaînes.
std::string arrayItems(const Json& v, Type t, const std::string& base)
{
    std::vector<std::string> items;
    for (const Json& e : v.items()) {
        const Type element = t.element();
        if (element.isArray()) items.push_back(arrayItems(e, element, base));
        else if (element == Type::String) items.push_back(cppStringLiteral(e.asString()));
        else items.push_back(literal(e, element, base));
    }
    return "{" + join(items, ", ") + "}";
}

// Littéral C++ d'une valeur JSON, pour un type donné. base : celle d'un entier (« hex », « bin »).
std::string literal(const Json& v, Type t, const std::string& base)
{
    if (t.isArray()) return cppType(t) + arrayItems(v, t, base);
    switch (t.base) {
        case Base::Bool: return v.asBool(false) ? "true" : "false";
        case Base::I32: return cppBasedIntLiteral(v.asInt(0), base);
        case Base::F64: return cppDoubleLiteral(v.asNumber(0.0));
        case Base::String: return "std::string(" + cppStringLiteral(v.asString()) + ")";
        case Base::Complex: {
            // Un complexe s'écrit [réel, imaginaire] ; un nombre seul est un réel.
            const double re = v.isArray() ? v.at(0).asNumber(0.0) : v.asNumber(0.0);
            const double im = v.isArray() && v.size() > 1 ? v.at(1).asNumber(0.0) : 0.0;
            return "flrt::Complex(" + unparenthesized(cppDoubleLiteral(re)) + ", " + unparenthesized(cppDoubleLiteral(im)) + ")";
        }
        // Une matrice s'écrit comme un tableau de tableaux, sous son type : flrt::Matrix{{1.0, 0.0}, {0.0, 1.0}} (0.19).
        case Base::Matrix: return "flrt::Matrix" + arrayItems(v, Type(Base::F64, 2), base);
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
        case Base::Complex: {
            const double re = v.isArray() ? v.at(0).asNumber(0.0) : v.asNumber(0.0);
            const double im = v.isArray() && v.size() > 1 ? v.at(1).asNumber(0.0) : 0.0;
            return Json::numberToString(re) + (std::signbit(im) ? "-" : "+") + Json::numberToString(std::fabs(im)) + "i";
        }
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

// Une virgule hors de toute parenthèse (0.28) : dans l'argument d'une macro, elle le couperait en deux.
// Les chaînes et les caractères littéraux sont sautés.
bool hasBareComma(const std::string& expr)
{
    int depth = 0;
    for (std::size_t k = 0; k < expr.size(); ++k) {
        const char c = expr[k];
        if (c == '"' || c == '\'') {
            for (++k; k < expr.size() && expr[k] != c; ++k)
                if (expr[k] == '\\') ++k;
        } else if (c == '(') {
            ++depth;
        } else if (c == ')') {
            --depth;
        } else if (c == ',' && depth == 0) {
            return true;
        }
    }
    return false;
}

// Un appel ou une construction d'un seul tenant : « std::string(NOM) », « flrt::Complex(0.0, 1.0) ». Comme
// un nom, il n'a jamais besoin de parenthèses autour de lui (0.25). Les chaînes littérales y sont sautées.
bool isCallExpression(const std::string& expr)
{
    std::size_t i = 0;
    while (i < expr.size() && (std::isalnum(static_cast<unsigned char>(expr[i])) || expr[i] == '_' || expr[i] == ':')) ++i;
    if (i == 0 || i >= expr.size() || expr[i] != '(' || expr.back() != ')') return false;
    if (std::isdigit(static_cast<unsigned char>(expr[0])) || expr[0] == ':') return false;
    int depth = 0;
    for (std::size_t k = i; k < expr.size(); ++k) {
        const char c = expr[k];
        if (c == '"' || c == '\'') {
            for (++k; k < expr.size() && expr[k] != c; ++k)
                if (expr[k] == '\\') ++k;
            if (k >= expr.size()) return false;
        } else if (c == '(') {
            ++depth;
        } else if (c == ')' && --depth == 0) {
            return k + 1 == expr.size();   // la parenthèse de l'appel se referme à la fin, et pas avant
        }
    }
    return false;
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
    if (t.isArray() || t == Type::Matrix) {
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
    // Un tableau à deux dimensions devient une matrice, une matrice un tableau (0.19).
    if (to == Type::Matrix) {
        const Type rows(Base::F64, 2);
        return "flrt::Matrix(" + unparenthesized(from == rows ? expr : convert(expr, from, rows)) + ")";
    }
    if (from == Type::Matrix) return (isSimpleToken(expr) ? expr : "(" + unparenthesized(expr) + ")") + ".to_array()";
    if (to.isArray()) return "flrt::converted<" + cppType(to) + ">(" + unparenthesized(expr) + ")";
    if (to == Type::F64 && from == Type::I32) return "static_cast<double>(" + unparenthesized(expr) + ")";
    if (to == Type::I32 && from == Type::F64) return "flrt::to_i32(" + unparenthesized(expr) + ")";
    if (to == Type::Complex && from == Type::F64) return "flrt::Complex(" + unparenthesized(expr) + ")";
    if (to == Type::Complex && from == Type::I32) return "flrt::Complex(static_cast<double>(" + unparenthesized(expr) + "))";
    return expr;
}

// Vrai si s est un seul groupe d'accolades, du premier caractère au dernier : « {1.0, {2}} », pas
// « {1}.size() » ni « {1} + {2} ». Les accolades d'une chaîne ou d'un caractère ne comptent pas.
bool isBraceGroup(const std::string& s)
{
    if (s.size() < 2 || s.front() != '{' || s.back() != '}') return false;
    int depth = 0;
    for (std::size_t i = 0; i < s.size(); ++i) {
        const char c = s[i];
        if (c == '"' || c == '\'') {
            for (++i; i < s.size() && s[i] != c; ++i)
                if (s[i] == '\\') ++i;
            continue;
        }
        if (c == '{') ++depth;
        else if (c == '}' && --depth == 0) return i + 1 == s.size();
    }
    return false;
}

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

// Les lignes du corps d'une macro (0.28) : sans retour chariot ni espaces au bout, sans lignes vides
// au début ni à la fin, et sans le retrait qu'elles ont toutes.
std::vector<std::string> macroBody(const std::string& value)
{
    std::vector<std::string> lines;
    for (std::string l : split(value, '\n')) {
        while (!l.empty() && (l.back() == '\r' || l.back() == ' ' || l.back() == '\t')) l.pop_back();
        lines.push_back(l);
    }
    while (!lines.empty() && lines.back().empty()) lines.pop_back();
    while (!lines.empty() && lines.front().empty()) lines.erase(lines.begin());
    std::size_t common = std::string::npos;
    for (const std::string& l : lines)
        if (!l.empty()) common = std::min(common, l.find_first_not_of(" \t"));
    if (common != std::string::npos && common > 0)
        for (std::string& l : lines) l = l.size() > common ? l.substr(common) : std::string();
    return lines;
}

// Les lignes C++ d'une liste de macros (0.25, 0.28) : un #define par macro, en commentaire quand elle est
// désactivée, et les directives, ce qu'elles entourent décalé de deux espaces après le « # » (« #  define »).
// Le corps d'une macro-fonction sur plusieurs lignes se prolonge par « \ », dans do { … } while (0) pour
// une instruction. notes : la description d'une macro d'une ligne s'écrit en bout de ligne (les macros
// d'un VI) ; sinon, et toujours pour un corps de plusieurs lignes, au-dessus.
std::string macroLines(const std::vector<Macro>& list, bool notes)
{
    std::string out;
    int depth = 0;
    for (const Macro& m : list) {
        const std::string& d = m.directive;
        if (d == "elif" || d == "else" || d == "endif") depth = std::max(0, depth - 1);
        const std::string hash = "#" + std::string(static_cast<std::size_t>(2 * depth), ' ');
        const std::string note = trim(m.description).empty() ? std::string() : commentText(m.description);
        if (!d.empty()) {
            if (!note.empty()) out += "// " + note + "\n";
            const std::string text = trim(d == "ifdef" || d == "ifndef" || d == "undef" ? m.name : m.value);
            const std::string line = hash + d + (text.empty() ? "" : " " + commentText(text));
            out += m.active ? line + "\n" : "// " + line + "   (désactivée)\n";
            if (d == "ifdef" || d == "ifndef" || d == "if" || d == "elif" || d == "else") ++depth;
            continue;
        }
        const std::string head = hash + "define " + m.name + (m.function ? "(" + join(m.params, ", ") + ")" : std::string());
        const std::vector<std::string> body = m.function ? macroBody(m.value) : std::vector<std::string>{trim(m.value)};
        const bool oneLine = body.size() <= 1;
        const std::string first = body.empty() ? std::string() : body[0];
        if (!note.empty() && (!notes || !oneLine)) out += "// " + note + "\n";
        if (oneLine) {
            std::string line = head;
            if (m.statement) line += " do { " + first + (first.empty() ? "" : " ") + "} while (0)";
            else if (!first.empty()) line += " " + first;
            if (!m.active) out += "// " + line + "   (désactivée)\n";
            else out += line + (notes && !note.empty() ? "   // " + note : std::string()) + "\n";
            continue;
        }
        // Plusieurs lignes : chacune prolongée par « \ », sauf la dernière. Désactivée, la macro reste
        // lisible en commentaire, sans « \ », qui prolongerait le commentaire lui-même.
        std::vector<std::string> lines;
        if (m.statement) lines.push_back("    do {");
        for (const std::string& l : body) lines.push_back((m.statement ? "        " : "    ") + l);
        if (m.statement) lines.push_back("    } while (0)");
        if (!m.active) {
            out += "// " + head + "   (désactivée)\n";
            for (const std::string& l : lines) out += "// " + l + "\n";
            continue;
        }
        out += head + " \\\n";
        for (std::size_t k = 0; k < lines.size(); ++k) out += lines[k] + (k + 1 < lines.size() ? " \\\n" : "\n");
    }
    return out;
}

// Le projet emploie-t-il des nombres complexes (0.17) ? Alors chaque fichier généré définit FLRT_COMPLEX,
// qui fait inclure <complex> et leurs fonctions par fl_runtime.h ; sinon, ils ne coûtent rien à la
// compilation. Tout le projet décide ensemble, pour que chaque fichier voie le même runtime.
bool usesComplex(const ProjectAnalysis& analysis)
{
    const auto complex = [](Type t) { return t.base == Base::Complex; };
    for (const auto& kv : analysis.globals)
        if (complex(kv.second.type)) return true;
    for (const auto& vk : analysis.vis) {
        const ViAnalysis& va = vk.second;
        for (const auto& v : va.vars)
            if (complex(v.second.type)) return true;
        for (const Terminal& t : va.iface.inputs)
            if (complex(t.type)) return true;
        for (const Terminal& t : va.iface.outputs)
            if (complex(t.type)) return true;
        for (const auto& nk : va.nodes) {
            const NodeInfo& info = nk.second;
            if (complex(info.generic)) return true;
            for (const auto& o : info.out)
                if (complex(o.second)) return true;
            for (const auto& i : info.in)
                if (complex(i.second.type) || complex(i.second.sourceType)) return true;
            for (const auto& o : info.innerOut)
                if (complex(o.second)) return true;
            for (const PinDef& pin : info.inputs)
                if (complex(pin.type)) return true;
        }
    }
    return false;
}

const char* const kComplexDefine = "#define FLRT_COMPLEX   // nombres complexes : <complex> et leurs fonctions, dans fl_runtime.h\n";
// Un en-tête qui n'inclut pas fl_runtime.h nomme le complexe comme lui (redire un alias est permis).
const char* const kComplexAlias = "\nnamespace flrt { using Complex = std::complex<double>; }\n";
// La matrice (0.19) : l'en-tête d'un VI la déclare seulement ; qui s'en sert inclut fl_algebra.h, après
// fl_runtime.h et FLRT_COMPLEX.
const char* const kMatrixDecl = "\nnamespace flrt { class Matrix; }\n";

// Un type, ou ce qu'emploie un nœud analysé, fait-il appel aux matrices ?
bool usesMatrix(const ViAnalysis& va)
{
    const auto matrix = [](Type t) { return t.base == Base::Matrix; };
    for (const auto& v : va.vars)
        if (matrix(v.second.type)) return true;
    for (const Terminal& t : va.iface.inputs)
        if (matrix(t.type)) return true;
    for (const Terminal& t : va.iface.outputs)
        if (matrix(t.type)) return true;
    for (const auto& nk : va.nodes) {
        const NodeInfo& info = nk.second;
        for (const auto& o : info.out)
            if (matrix(o.second)) return true;
        for (const auto& i : info.in)
            if (matrix(i.second.type) || matrix(i.second.sourceType)) return true;
        for (const auto& o : info.innerOut)
            if (matrix(o.second)) return true;
    }
    return false;
}

class ViGenerator {
public:
    ViGenerator(const Project& project, const ProjectAnalysis& analysis, const Vi& vi)
        : project_(project), analysis_(analysis), vi_(vi), va_(analysis.vis.at(vi.name)), complex_(usesComplex(analysis))
    {
        for (const auto& kv : va_.vars)
            if (kv.second.scope != "global") used_.insert(kv.second.ident);
        if (usesMatrix(va_)) includes_.insert("\"fl_algebra.h\"");
        survey(vi_.diagram);
        // Aide à la vérification : FILAIRE_LECTURES=copie fait prendre une copie à chaque lecture de
        // variable. Le programme doit se comporter de même avec et sans (voir changesWhileUsed).
        const char* reads = std::getenv("FILAIRE_LECTURES");
        alwaysCopy_ = reads && std::string(reads) == "copie";
    }

    // Expression de chaque valeur, une fois run() passé (voir generateVi).
    const std::map<std::string, std::string>& values() const { return vars_; }

    std::vector<GeneratedFile> run()
    {
        // Forme variadique (0.22) : la liste du C ouverte, ou le paquet du modèle déplié, d'abord.
        prepareVariadic();
        emitVariadicHead();
        if (!fresh_) gap();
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
        const bool list = va_.iface.form == "c";
        const bool pack = va_.iface.form == "template";
        const bool alone = !va_.iface.repeatedInput();
        for (const Terminal& t : va_.iface.outputs) {
            if (!t.needsInit) continue;
            // Sous la liste du C, la sortie répétable n'est que des adresses ; seule sous le modèle, elle
            // est déclarée en tête (emitVariadicHead).
            if (t.repeats && (list || (pack && alone))) continue;
            if (!outputs) {
                gap();
                line("// Valeur initiale des sorties");
            }
            outputs = true;
            line(t.ident + " = " + unparenthesized(literal(t.def, t.type, t.base)) + ";");
        }
        emitScope(va_.order, std::string());
        emitVariadicTail();
        markUnused();

        const ViInterface& iface = va_.iface;
        const std::string source = "« " + vi_.name + kViExt + " » (projet « " + project_.name + " »)";

        // --- En-tête ---
        std::string h = banner("déclaration du VI " + source);
        bool arrays = false, complexes = false, matrices = false;
        for (const Terminal& t : iface.inputs) arrays = arrays || t.type.isArray();
        for (const Terminal& t : iface.outputs) arrays = arrays || t.type.isArray();
        for (const Terminal& t : iface.inputs) complexes = complexes || t.type.base == Base::Complex;
        for (const Terminal& t : iface.outputs) complexes = complexes || t.type.base == Base::Complex;
        for (const Terminal& t : iface.inputs) matrices = matrices || t.type == Type::Matrix;
        for (const Terminal& t : iface.outputs) matrices = matrices || t.type == Type::Matrix;
        h += "#pragma once\n\n";
        if (complexes) h += "#include <complex>\n";
        h += "#include <cstdint>\n#include <string>\n";
        if (arrays) h += "#include <vector>\n";
        if (complexes) h += kComplexAlias;
        if (matrices) h += kMatrixDecl;
        const auto describe = [&](const std::vector<Terminal>& terminals) {
            std::vector<std::string> parts;
            for (const Terminal& t : terminals) {
                // La forme variadique (0.22) de ce qui se répète : ce que la fonction en reçoit.
                std::string how = cppType(t.type);
                if (t.repeats && list) how = "liste variable du C, des " + promotedType(t.type.element()) + (&t == va_.iface.repeatedInput() ? "" : "*");
                else if (t.repeats && pack && (&t == va_.iface.repeatedInput() || alone)) how = "modèle variadique, des " + cppType(t.type.element());
                parts.push_back(commentText(t.name) + " (" + how + (t.inout ? ", entrée et sortie" : "") + ")");
            }
            return parts.empty() ? std::string("aucune") : join(parts, ", ");
        };
        // Les inclusions du code, et les fonctions des nœuds de code, propres à ce fichier. Sous le modèle
        // variadique (0.22), la définition vit dans l'en-tête, que chaque appelant inclut : ses fonctions de
        // nœuds de code y sont « inline », dans un espace de noms à elle.
        std::string includes;
        std::vector<std::string> system, local;
        for (const std::string& inc : includes_) (inc[0] == '<' ? system : local).push_back(inc);
        for (const std::string& inc : system) includes += "#include " + inc + "\n";
        if (!system.empty()) includes += "\n";
        if (complex_) includes += kComplexDefine;
        includes += "#include \"fl_runtime.h\"\n";
        for (const std::string& inc : local) includes += "#include " + inc + "\n";
        // Les macros du projet (0.25), après la bibliothèque d'exécution et les en-têtes des blocs, qui ne
        // les voient pas ; avant les globales et les VI appelés, dont l'analyse a vérifié les noms.
        if (!project_.macros.empty()) includes += "#include \"fl_macros.h\"\n";
        if (usesGlobals_) includes += "#include \"fl_globals.h\"\n";
        for (const std::string& callee : calleeHeaders_) includes += "#include \"" + callee + "\"\n";
        std::string functions, body = body_;
        if (!functions_.empty() && !pack) functions = "namespace {\n\n" + functions_ + "}  // namespace\n\n";
        if (!functions_.empty() && pack) {
            const std::string ns = iface.funcName + "_code";
            std::string inlined;
            for (const std::string& l : split(functions_, '\n'))
                inlined += (startsWith(l, kCodeHead + std::string(kCodePrefix)) ? "inline " + l : l) + "\n";
            if (!inlined.empty()) inlined.pop_back();
            functions = "namespace " + ns + " {\n\n" + inlined + "}  // namespace " + ns + "\n\n";
            body = "    using namespace " + ns + ";   // les fonctions des nœuds de code\n" + body_;
        }
        const std::string definition = signature(iface, true, body, vd_) + "\n{\n" + body + "}\n";
        // Macros du VI (0.25) : définies après les inclusions, si bien que les en-têtes ne les voient pas.
        // Sous le modèle variadique, elles précèdent la définition dans l'en-tête et en sont retirées après :
        // toutes celles que le VI définit, dans quelque branche que ce soit (0.28).
        std::string viMacros = macroLines(vi_.macros, true), viUndefs;
        std::set<std::string> undone;
        for (const Macro& m : vi_.macros)
            if (m.isDefine() && m.active && undone.insert(m.name).second) viUndefs += "#undef " + m.name + "\n";
        if (!viMacros.empty()) viMacros = "// Macros du VI.\n" + viMacros + "\n";

        if (pack) h += includes;
        h += "\n// VI « " + vi_.name + " »\n";
        if (!trim(vi_.description).empty()) {
            for (const std::string& l : split(vi_.description, '\n')) h += "//   " + commentText(l) + "\n";
        }
        h += "//   Entrées : " + describe(iface.inputs) + "\n";
        h += "//   Sorties : " + describe(iface.outputs) + "\n";
        if (pack)
            h += "//   Un modèle variadique : la définition est ici, et chaque appel en fait une fonction.\n\n" + viMacros + functions + definition +
                 (viUndefs.empty() ? "" : "\n" + viUndefs);
        else h += signature(iface, false, std::string(), vd_) + ";\n";

        // --- Source ---
        std::string c = banner("code du VI " + source);
        c += "#include \"" + iface.funcName + ".h\"\n\n";
        if (pack) c += "// Le VI « " + commentText(vi_.name) + " » est un modèle variadique : sa définition est dans son en-tête.\n";
        else c += includes + "\n" + viMacros + functions + definition;

        std::vector<GeneratedFile> files;
        files.push_back({iface.funcName + ".h", h});
        files.push_back({iface.funcName + ".cpp", c});
        GeneratedFile& code = files[pack ? 0 : 1];   // le fichier qui porte le code du VI
        code.vi = vi_.name;
        code.marks = marksOf(code.content);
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

    // Un nom de la fonction qui n'est pas une variable intermédiaire : paramètre, compteur.
    std::string reserve(const std::string& wanted)
    {
        const std::string id = cppIdent(wanted, "v");
        std::string name = id;
        for (int k = 2; used_.count(name); ++k) name = id + "_" + std::to_string(k);
        used_.insert(name);
        return name;
    }

    // Forme variadique (0.22) : les noms de la signature et des rangs, avant le corps.
    void prepareVariadic()
    {
        const ViInterface& iface = va_.iface;
        const Terminal* rin = iface.repeatedInput();
        const Terminal* rout = iface.repeatedOutput();
        bool next = false, write = false;
        for (const auto& nk : va_.nodes) {
            if (nk.second.dead || nk.second.argVar.empty()) continue;
            next = next || nk.second.kind == NodeKind::ArgNext;
            write = write || nk.second.kind == NodeKind::ArgWrite;
        }
        if (iface.form == "c") vd_.count = reserve("nombre_" + (rin ? rin : rout)->ident);
        if (iface.form == "template" && rin) vd_.inPack = reserve("liste_" + rin->ident);
        if (iface.form == "template" && !rin && rout) vd_.outPack = reserve("liste_" + rout->ident);
        if (next && rin) inRank_ = reserve("rang_" + rin->ident);
        if (write && rout) outRank_ = reserve("rang_" + rout->ident);
    }

    // L'entrée répétable sert-elle comme un tableau : lue, écrite, prise par un registre, ou parcourue
    // par « Argument suivant » ?
    bool inputUsedAsArray(const Terminal& rin) const
    {
        for (const auto& nk : va_.nodes) {
            const NodeInfo& info = nk.second;
            if (info.dead) continue;
            if ((info.kind == NodeKind::VarRead || info.kind == NodeKind::VarWrite) && info.var == rin.id) return true;
            if (info.kind == NodeKind::ArgNext) return true;
            for (const auto& rv : info.registerVars)
                if (rv.second == rin.id) return true;
        }
        return false;
    }

    void emitVariadicHead()
    {
        const ViInterface& iface = va_.iface;
        const Terminal* rin = iface.repeatedInput();
        const Terminal* rout = iface.repeatedOutput();
        if (iface.form == "c") {
            includes_.insert("<cstdarg>");
            if (rin) {
                line("// Liste variable du C : les valeurs reçues, l'une après l'autre (va_arg)");
                line("va_list " + rin->ident + ";");
                line("va_start(" + rin->ident + ", " + vd_.count + ");");
                line("flrt::VaEnd " + reserve("fin_" + rin->ident) + "(" + rin->ident + ");   // va_end à la sortie du VI, même sur une erreur");
            }
            if (rout) {
                line("va_list " + rout->ident + ";");
                if (rin) {
                    // Les adresses des sorties suivent les valeurs : une seconde lecture de la liste les atteint.
                    line("va_copy(" + rout->ident + ", " + rin->ident + ");   // puis l'adresse de chaque sortie « " + commentText(rout->name) +
                         " », après les valeurs");
                    const std::string k = reserve("k");
                    line("for (int32_t " + k + " = 0; " + k + " < " + vd_.count + "; ++" + k + ") (void)va_arg(" + rout->ident + ", " +
                         promotedType(rin->type.element()) + ");");
                } else {
                    line("va_start(" + rout->ident + ", " + vd_.count + ");   // l'adresse de chaque sortie « " + commentText(rout->name) +
                         " », l'une après l'autre");
                }
                line("flrt::VaEnd " + reserve("fin_" + rout->ident) + "(" + rout->ident + ");");
            }
        } else if (iface.form == "template") {
            if (rin && inputUsedAsArray(*rin)) {
                line("// Modèle variadique : la liste reçue, dépliée une fois ; le VI la lit comme un tableau");
                line(std::string(rin->written ? "" : "const ") + cppType(rin->type) + " " + rin->ident + "{static_cast<" +
                     cppType(rin->type.element()) + ">(" + vd_.inPack + ")...};");
            }
            if (!rin && rout) {
                line("// Modèle variadique : les éléments des sorties, rendus à la fin du VI");
                line(declaration(rout->ident, rout->def, rout->type, rout->base));
            }
        }
        if (!inRank_.empty()) line("int32_t " + inRank_ + " = 0;   // rang de la prochaine valeur de « " + commentText(rin->name) + " »");
        if (!outRank_.empty()) line("int32_t " + outRank_ + " = 0;   // rang de la prochaine sortie « " + commentText(rout->name) + " »");
    }

    void emitVariadicTail()
    {
        const ViInterface& iface = va_.iface;
        const Terminal* rout = iface.repeatedOutput();
        if (iface.form != "template" || iface.repeatedInput() || !rout) return;
        gap();
        line("// Modèle variadique : chaque sortie de l'appel reçoit l'élément de son rang");
        const std::string k = reserve("rang");
        line("int32_t " + k + " = 0;");
        line("((" + vd_.outPack + " = flrt::at(" + rout->ident + ", " + k + "++)), ...);");
    }

    // Nœuds d'arguments (0.22), selon la forme : un tableau, la liste variable du C, le modèle variadique.
    void emitArg(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const ViInterface& iface = va_.iface;
        const Terminal* rin = iface.repeatedInput();
        const Terminal* rout = iface.repeatedOutput();
        const bool list = iface.form == "c";
        const bool pack = iface.form == "template";
        if (info.argVar.empty()) return;
        if (info.kind == NodeKind::ArgCount) {
            const bool input = rin && rin->id == info.argVar;
            if (list) {
                vars_[n.id + ".out"] = vd_.count;
            } else if (pack) {
                vars_[n.id + ".out"] = "static_cast<int32_t>(sizeof...(" + (input ? vd_.inPack : vd_.outPack) + "))";
            } else {
                // Le tableau peut changer, si le VI écrit dans son entrée : le nombre se prend ici.
                const std::string var = newVar("nombre_" + n.id);
                heading("Nombre d'arguments", n);
                line("const int32_t " + var + " = static_cast<int32_t>(" + rin->ident + ".size());");
                vars_[n.id + ".out"] = var;
            }
            return;
        }
        if (info.kind == NodeKind::ArgNext) {
            const Type element = rin->type.element();
            const std::string type = cppType(element);
            const std::string var = newVar("suivant_" + n.id);
            heading("Argument suivant", n);
            if (!list) {
                line("const " + type + " " + var + " = flrt::at(" + rin->ident + ", " + inRank_ + "++);");
            } else if (element == Type::Bool) {
                line("const bool " + var + " = " + inRank_ + "++ < " + vd_.count + " && va_arg(" + rin->ident + ", int) != 0;");
            } else {
                // Au-delà du nombre d'arguments, la liste n'est pas lue : la valeur nulle du type.
                line("const " + type + " " + var + " = " + inRank_ + "++ < " + vd_.count + " ? va_arg(" + rin->ident + ", " + type + ") : " +
                     unparenthesized(literal(Json(), element)) + ";");
            }
            vars_[n.id + ".out"] = var;
            return;
        }
        // Écrire l'argument suivant : l'élément de rang suivant de la sortie répétable.
        const InputInfo& ii = info.in.at("in");
        if (!ii.connected) return;
        const std::string value = unparenthesized(operand(info, info.inputs[0]));
        heading("Écrire l'argument suivant", n);
        if (list)
            line("if (" + outRank_ + "++ < " + vd_.count + ") *va_arg(" + rout->ident + ", " + cppType(rout->type.element()) + "*) = " + value + ";");
        else
            line("flrt::put(" + rout->ident + ", " + outRank_ + "++, " + value + ");");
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
                // Registre sur une variable (0.20) : la boucle la lit, et y écrit à chaque tour.
                for (const auto& rv : info.registerVars) {
                    own.touches.insert(rv.second);
                    if (writesThrough(info, rv.first)) own.writes.insert(rv.second);
                }
                // Un nœud de code ne voit que ses broches ; mais son texte est libre, et rien n'interdit
                // d'y nommer une globale : il est compté comme un appel, par prudence.
                own.calls = info.kind == NodeKind::SubVi || info.kind == NodeKind::Code;
                // « Écrire l'argument suivant » (0.22) change un élément de la sortie répétable.
                if (info.kind == NodeKind::ArgWrite && !info.argVar.empty()) {
                    own.writes.insert(info.argVar);
                    own.touches.insert(info.argVar);
                }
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
        // La variable se prend dans v : info peut être celle d'une boucle dont un registre travaille sur v (0.20).
        const bool writtenByCalls = v.scope == "global" && analysis_.globals.count(v.id) && analysis_.globals.at(v.id).liveWrites > 0;
        const auto changes = [&](const Effects& e) { return e.writes.count(v.id) > 0 || (writtenByCalls && e.calls); };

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
                std::vector<std::string> args, values, elements;
                const std::string base = asciiIdent(info.callee);
                // Forme variadique du VI appelé (0.22) : sous la liste du C, le nombre d'exemplaires, puis les
                // valeurs, puis l'adresse de chaque sortie ; sous le modèle, les valeurs, ou les sorties
                // seules par référence. Les unes et les autres viennent après tout le reste.
                const bool list = ci.form == "c";
                const bool pack = ci.form == "template";
                const Terminal* rin = ci.repeatedInput();
                int copies = 0;
                for (const PinDef& pin : rin ? info.inputs : info.outputs)
                    if (pin.repeats) ++copies;
                for (const Terminal& t : ci.inputs) {
                    if (t.repeats) {
                        // Entrée répétable (0.18) : les valeurs de ses entrées, en un tableau écrit sur place,
                        // « vi_Moyenne({a, b, 3.0}) ».
                        std::vector<std::string> items;
                        for (const PinDef& pin : info.inputs)
                            if (pin.origin == t.id) items.push_back(unparenthesized(operand(info, pin)));
                        if (list || pack) values = items;
                        else args.push_back("{" + join(items, ", ") + "}");
                        continue;
                    }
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
                const Terminal* repeated = nullptr;
                std::string repeatedVar;
                for (const Terminal& t : ci.outputs) {
                    if (t.inout) continue;
                    if (t.repeats && (list || (pack && !rin))) {
                        // Une variable par sortie de l'appel, que le VI écrit à son adresse (liste du C) ou
                        // par sa référence (modèle).
                        for (const PinDef& pin : info.outputs) {
                            if (pin.origin != t.id) continue;
                            const std::string var = newVar(base + "_" + n.id + "_" + t.ident + "_" + std::to_string(pin.copy));
                            line(std::string(cppType(info.out.at(pin.id))) + " " + var + "{};");
                            elements.push_back(list ? "&" + var : var);
                            vars_[n.id + "." + pin.id] = var;
                        }
                        continue;
                    }
                    const std::string var = newVar(base + "_" + n.id + "_" + t.ident);
                    line(std::string(cppType(t.type)) + " " + var + "{};");
                    args.push_back(var);
                    if (t.repeats) {
                        repeated = &t;
                        repeatedVar = var;
                    } else {
                        vars_[n.id + "." + t.id] = var;
                    }
                }
                if (list) args.push_back(std::to_string(copies));
                args.insert(args.end(), values.begin(), values.end());
                args.insert(args.end(), elements.begin(), elements.end());
                line(ci.funcName + "(" + join(args, ", ") + ");");
                calleeHeaders_.insert(ci.funcName + ".h");
                if (repeated) {
                    // Sortie répétable (0.21) : le VI rend un tableau, dont chaque sortie de l'appel prend
                    // l'élément de son rang, la valeur nulle du type au-delà de sa taille, comme « Indexer un
                    // tableau ». Une sortie d'où ne part aucun fil ne s'écrit pas.
                    for (const PinDef& pin : info.outputs) {
                        if (pin.origin != repeated->id) continue;
                        const std::string element = "flrt::at(" + repeatedVar + ", " + std::to_string(pin.copy - 1) + ")";
                        if (!info.usedOut.count(pin.id)) {
                            vars_[n.id + "." + pin.id] = element;
                            continue;
                        }
                        const std::string var = newVar(repeatedVar + "_" + std::to_string(pin.copy));
                        line("const " + std::string(cppType(info.out.at(pin.id))) + " " + var + " = " + element + ";");
                        vars_[n.id + "." + pin.id] = var;
                    }
                }
                return;
            }

            case NodeKind::Code:
                emitCode(info);
                return;

            case NodeKind::ArgCount:
            case NodeKind::ArgNext:
            case NodeKind::ArgWrite:
                emitArg(info);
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
                // Argument d'une macro (0.28) : seules les parenthèses protègent une virgule, pas les accolades
                // ni les chevrons (std::vector<double>{1.0, 2.0}).
                if (b.macroArgs && hasBareComma(value)) value = "(" + value + ")";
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
            // Une entrée déclarée tableau (0.26) est la même pour chaque élément : la fonction la lit telle
            // quelle, par référence.
            //   const std::vector<double> interp_n4 = flrt::map_n([&](double e0) -> double { return flrt::interpolate(xs, ys, e0, "…"); }, x);
            const PinDef& out = b.outputs[0];
            std::map<std::string, std::string> element;   // broche -> paramètre de la fonction
            std::vector<std::string> params;
            std::vector<std::string> args;
            bool captures = false;
            for (const PinDef& p : info.inputs) {
                if (p.type.rank > 0) {
                    element[p.id] = operand(info, p);
                    captures = true;
                    continue;
                }
                const std::string name = "e" + std::to_string(params.size());
                element[p.id] = name;
                const Type item(info.in.at(p.id).type.base, 0);   // une chaîne se passe par référence
                params.push_back((item == Type::String ? std::string("const std::string&") : std::string(cppType(item))) + " " + name);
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
            line(unused + "const " + std::string(cppType(result)) + " " + var + " = flrt::map_n([" + (captures ? "&" : "") + "](" + join(params, ", ") + ") -> " +
                 cppType(Type(result.base, 0)) + " { return " + unparenthesized(expanded) + "; }, " + join(args, ", ") + ");");
            vars_[n.id + "." + out.id] = var;
            return;
        }

        if (b.expr.empty() && b.code.empty()) {
            // Chaque sortie a sa propre expression (0.19) : une ligne chacune, sous le nom de la sortie.
            //   const int32_t rows_n5 = matrix_n3.rows();
            heading(b.name, n);
            for (const PinDef& out : b.outputs) {
                expandTemplate(out.expr, resolve, expanded, unknown);
                const std::string var = newVar(out.id + "_" + n.id);
                const std::string unused = info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ";
                line(unused + "const " + std::string(cppType(info.out.at(out.id))) + " " + var + " = " + unparenthesized(expanded) + ";");
                vars_[n.id + "." + out.id] = var;
            }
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
                // Déjà d'un seul tenant (0.25) : « (NB_VOIES) », une valeur de macro ; « std::string(NOM) », un appel.
                const bool whole = unparenthesized(expanded) != expanded || isCallExpression(expanded);
                vars_[n.id + "." + out.id] = (isParamOnly || whole || isSimpleToken(expanded)) ? expanded : "(" + expanded + ")";
                return;
            }
            const std::string var = newVar(idPart + "_" + n.id);
            heading(b.name, n);
            // Une sortie d'où ne part aucun fil est calculée quand même (le bloc peut avoir un effet), et
            // marquée pour que le compilateur ne signale pas une variable qui ne sert pas.
            const std::string unused = info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ";
            const std::string type = cppType(info.out.at(out.id));
            // Une valeur écrite d'un seul tenant (constante tableau, matrice, tableau construit) : le type
            // une seule fois, « const std::vector<double> t{1.0, 2.0}; » (0.18).
            if (startsWith(expanded, type) && isBraceGroup(expanded.substr(type.size())))
                line(unused + "const " + type + " " + var + expanded.substr(type.size()) + ";");
            else
                line(unused + "const " + type + " " + var + " = " + expanded + ";");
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
            const bool byReference = pin.type == Type::String || pin.type.isArray() || pin.type == Type::Matrix;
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

    // Registre à décalage, ou tunnel de sortie : la variable C++ qui reçoit sa valeur à la fin de chaque
    // tour. Pour un registre sur une variable (0.20), c'est la variable elle-même ; stem donne alors le
    // nom d'où tirer celui d'une valeur temporaire (« flg::total » n'en est pas un).
    struct Register {
        const Tunnel* tunnel;
        std::string var;
        std::string stem;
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
        // Un registre sur une variable (0.20) n'a pas de copie : la boucle lit et écrit la variable. Il
        // lui faut seulement une copie au début de chaque tour si le contenu de la boucle peut lui-même
        // y écrire, puisque le registre donne la valeur du début du tour.
        std::vector<Register> registers;
        std::vector<std::pair<const Tunnel*, const VarInfo*>> onVariables;   // ceux-là, dans l'ordre
        std::vector<std::pair<const Tunnel*, const VarInfo*>> turnCopies;    // ceux qu'on copie au début du tour
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "shift" || !isLoop) continue;
            const auto onVar = info.registerVars.find(t.id);
            if (onVar != info.registerVars.end()) {
                const VarInfo& v = va_.vars.at(onVar->second);
                const bool writes = writesThrough(info, t.id);
                if (!writes && !info.innerUsed.count(t.id) && !info.usedOut.count(t.id)) continue;   // il ne sert à rien
                if (v.scope == "global") usesGlobals_ = true;
                line("// Registre sur « " + v.name + " » : la boucle la lit au début de chaque tour, et l'écrit à la fin");
                onVariables.push_back({&t, &v});
                if (info.innerUsed.count(t.id)) {
                    if (alwaysCopy_ || contentChanges(n, v)) turnCopies.push_back({&t, &v});
                    else vars_[inner(t.id)] = v.ident;
                }
                if (writes) registers.push_back({&t, v.ident, localName(v)});
                continue;
            }
            if (!info.innerUsed.count(t.id) && !info.usedOut.count(t.id)) continue;
            const InputInfo& init = info.in.at(t.id);
            const std::string type = cppType(info.out.at(t.id));
            const std::string var = newVar("reg_" + n.id + "_" + t.id);
            line(type + " " + var + (init.connected ? " = " + valueOf(init) + ";" : "{};") + "   // registre à décalage");
            vars_[inner(t.id)] = var;   // dans la boucle : valeur de l'itération précédente
            vars_[outer(t.id)] = var;   // après la boucle : valeur finale
            registers.push_back({&t, var, var});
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
            outputs.push_back({&t, var, var});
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
        // Registres sur une variable que le contenu de la boucle peut changer : leur valeur du début du tour.
        for (const auto& rc : turnCopies) {
            const std::string var = newVar(localName(*rc.second) + "_" + n.id);
            line("const " + cppType(rc.second->type) + " " + var + " = " + rc.second->ident + ";   // valeur au début du tour");
            vars_[inner(rc.first->id)] = var;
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

        // Après la boucle, un registre sur une variable donne la valeur de la variable : la variable
        // elle-même, ou sa copie si elle peut changer avant que cette valeur ait servi.
        for (const auto& rv : onVariables) {
            if (!info.usedOut.count(rv.first->id)) continue;
            const VarInfo& v = *rv.second;
            if (!alwaysCopy_ && !changesWhileUsed(info, v)) {
                vars_[outer(rv.first->id)] = v.ident;
                continue;
            }
            const std::string var = newVar(localName(v) + "_" + n.id);
            line("const " + cppType(v.type) + " " + var + " = " + v.ident + ";   // après la boucle");
            vars_[outer(rv.first->id)] = var;
        }
    }

    // Le registre « pin » d'une boucle écrit-il dans sa variable ? Oui si une autre valeur que la sienne
    // lui revient à droite.
    static bool writesThrough(const NodeInfo& info, const std::string& pin)
    {
        if (info.innerIn.empty()) return false;
        const auto next = info.innerIn[0].find(pin);
        return next != info.innerIn[0].end() && next->second.connected &&
               !(next->second.source.node == info.node->id && next->second.source.pin == pin);
    }

    // Le contenu de la structure n (ses cadres, sans ce que fait la structure elle-même) peut-il changer
    // la variable v ? Pour une globale que le projet modifie, un appel de sous-VI le peut.
    bool contentChanges(const Node& n, const VarInfo& v) const
    {
        const bool writtenByCalls = v.scope == "global" && analysis_.globals.count(v.id) && analysis_.globals.at(v.id).liveWrites > 0;
        for (const Diagram& frame : n.frames) {
            for (const Node& c : frame.nodes) {
                const auto e = effects_.find(c.id);
                if (e == effects_.end()) continue;
                if (e->second.writes.count(v.id) || (writtenByCalls && e->second.calls)) return true;
            }
        }
        return false;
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
                const std::string tmp = newVar((r.stem.empty() ? r.var : r.stem) + "_suivant");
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
            outputs.push_back({&t, var, var});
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
            outputs.push_back({&t, var, var});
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
        if (state != kDisableDebug && state != kDisableMacro) {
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

        // Selon le mode Débogage : FL_DEBUG ; selon une condition (0.25) : la sienne.
        const std::string condition = state == kDisableMacro ? trim(n.props["condition"].asString()) : std::string("defined(FL_DEBUG)");
        line(title + (state == kDisableMacro ? "cadre Actif si « " + commentText(condition) + " » à la compilation, cadre Inactif sinon"
                                             : std::string("cadre Actif en mode Débogage (FL_DEBUG), cadre Inactif sinon")));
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
            const std::string by = state == kDisableMacro ? "la condition" : "le mode";
            line(uses + (kept.size() == 1 ? "  // utilisé selon " + by + " : jamais signalé comme inutilisé"
                                          : "  // utilisés selon " + by + " : jamais signalés comme inutilisés"));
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
        // Selon le mode Débogage, les directives de toujours ; selon une condition, #ifdef X, #ifndef X ou #if.
        const std::string open = state == kDisableMacro ? conditionDirective(condition, false) : std::string("#if defined(FL_DEBUG)");
        const std::string openNot = state == kDisableMacro ? conditionDirective(condition, true) : std::string("#if !defined(FL_DEBUG)");
        if (!active.empty() && !inactive.empty()) body_ += open + "\n" + active + "#else\n" + inactive + "#endif\n";
        else if (!active.empty()) body_ += open + "\n" + active + "#endif\n";
        else body_ += openNot + "\n" + inactive + "#endif\n";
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
    bool complex_ = false;                      // le projet emploie des nombres complexes : FLRT_COMPLEX
    // Forme variadique (0.22) : les noms de la signature, et les rangs de la prochaine valeur lue et de
    // la prochaine sortie écrite par les nœuds d'arguments (vides s'il n'y en a pas).
    Variadic vd_;
    std::string inRank_, outRank_;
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
        case Base::Complex: return "complexe";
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
    // La norme du projet (0.28) : le C++20 demande CMake 3.12 ; MSVC, son préprocesseur conforme pour les
    // macros variadiques, comme la compilation par Filaire (toolchain.cpp).
    const bool cxx20 = project.standard == "c++20";
    bool variadic = cxx20;
    for (const Macro& m : project.macros) variadic = variadic || m.variadic();
    for (const auto& kv : project.vis)
        for (const Macro& m : kv.second.macros) variadic = variadic || m.variadic();
    s += std::string("cmake_minimum_required(VERSION ") + (cxx20 ? "3.12" : "3.10") + ")\n";
    s += "project(" + gen.exeName + " LANGUAGES " + (hasC ? "C CXX" : "CXX") + ")\n\n";
    s += std::string("set(CMAKE_CXX_STANDARD ") + (cxx20 ? "20" : "17") + ")\nset(CMAKE_CXX_STANDARD_REQUIRED ON)\nset(CMAKE_CXX_EXTENSIONS OFF)\n";
    s += std::string("if(MSVC)\n  add_compile_options(/utf-8") + (variadic ? " /Zc:preprocessor" : "") + ")\nendif()\n\n";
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

// Macros du projet (0.25) : un #define par macro active, une macro désactivée en commentaire ; leurs
// directives, et leurs macros-fonctions (0.28).
GeneratedFile generateMacros(const Project& project)
{
    std::string h = banner("macros du projet « " + project.name + " »");
    h += "#pragma once\n\n";
    h += macroLines(project.macros, false);
    return {"fl_macros.h", h};
}

// Variables globales du projet : déclarées dans fl_globals.h, définies une fois dans fl_globals.cpp.
// Une constante tient tout entière dans l'en-tête (« inline constexpr », ou « inline const » pour une
// chaîne ou un tableau) : le compilateur la voit partout, et rien ne peut l'affecter.
std::vector<GeneratedFile> generateGlobals(const Project& project, const ProjectAnalysis& analysis)
{
    bool arrays = false, complexes = false, matrices = false;
    for (const auto& kv : analysis.globals) arrays = arrays || kv.second.type.isArray();
    for (const auto& kv : analysis.globals) complexes = complexes || kv.second.type.base == Base::Complex;
    for (const auto& kv : analysis.globals) matrices = matrices || kv.second.type == Type::Matrix;

    std::string constants, declared, defined;
    for (const Variable& g : project.globals) {
        const VarInfo& v = analysis.globals.at(g.id);
        const std::string name = v.ident.substr(v.ident.rfind(':') + 1);
        std::string note = "   // « " + commentText(v.name) + " »";
        if (!trim(g.description).empty()) note += " : " + commentText(g.description);
        if (v.constant) {
            const bool scalar = !v.type.isArray() && !(v.type == Type::String) && !(v.type == Type::Matrix);
            constants += std::string("inline ") + (scalar ? "constexpr " : "const ") + declaration(name, v.def, v.type, v.base) + note + "\n";
        } else {
            declared += "extern " + cppType(v.type) + " " + name + ";" + note + "\n";
            defined += declaration(name, v.def, v.type, v.base) + "\n";
        }
    }

    std::string h = banner("variables globales du projet « " + project.name + " »");
    h += "#pragma once\n\n";
    if (complexes) h += "#include <complex>\n";
    h += "#include <cstdint>\n#include <string>\n";
    if (arrays) h += "#include <vector>\n";
    if (matrices) h += "\n#include \"fl_algebra.h\"\n";
    if (complexes) h += kComplexAlias;
    h += "\nnamespace flg {\n";
    if (!constants.empty()) h += "\n// Constantes du projet.\n" + constants;
    if (!declared.empty())
        h += "\n// Communes à tous les VI du projet ; chacune part de sa valeur initiale au lancement du programme.\n" + declared;
    h += "\n}  // namespace flg\n";

    std::string c = banner("valeur initiale des variables globales du projet « " + project.name + " »");
    if (matrices && usesComplex(analysis)) c += kComplexDefine;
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

std::vector<GeneratedFile> generateVi(const Project& project, const ProjectAnalysis& analysis, const std::string& viName,
                                      std::map<std::string, std::string>* values)
{
    ViGenerator gen(project, analysis, project.vis.at(viName));
    std::vector<GeneratedFile> files = gen.run();
    if (values) *values = gen.values();
    return files;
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
    if (usesComplex(analysis)) s += kComplexDefine;
    bool matrices = false;
    for (const Terminal& t : iface.inputs) matrices = matrices || t.type == Type::Matrix;
    for (const Terminal& t : iface.outputs) matrices = matrices || t.type == Type::Matrix;
    s += "#include \"fl_runtime.h\"\n";
    if (matrices) s += "#include \"fl_algebra.h\"\n";
    s += "#include \"" + iface.funcName + ".h\"\n\n";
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
            // Une entrée et sortie est modifiée par le VI, puis affichée avec les sorties. Un tableau qui ne se
            // lit pas sur la ligne de commande s'écrit avec son type une seule fois (0.18).
            const std::string type = cppType(t.type);
            if (reader.empty() && (t.type.isArray() || t.type == Type::Matrix))
                s += "    " + std::string(t.inout ? "" : "const ") + type + " " + t.ident + value.substr(type.size()) + ";\n";
            else
                s += "    " + std::string(t.inout ? "" : "const ") + type + " " + t.ident + " = " +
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

    if (!project.macros.empty()) out.files.push_back(generateMacros(project));
    if (!project.globals.empty()) {
        for (GeneratedFile& f : generateGlobals(project, analysis)) {
            if (endsWith(f.name, ".cpp")) out.sources.push_back(f.name);
            out.files.push_back(std::move(f));
        }
    }

    // La bibliothèque d'exécution : fl_runtime.h, inclus partout ; fl_text.h, fl_files.h, fl_algebra.h,
    // fl_analysis.h (0.26) et fl_signal.h (0.27), par les blocs de chaînes, de fichiers, d'algèbre,
    // d'analyse et de signal qui s'en servent.
    for (const char* header : {"fl_runtime.h", "fl_text.h", "fl_files.h", "fl_algebra.h", "fl_analysis.h", "fl_signal.h"}) {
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
