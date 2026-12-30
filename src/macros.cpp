// macros.cpp — macros et compilation conditionnelle (0.25), macros-fonctions et directives (0.28). Voir macros.h.
#include "macros.h"

#include <algorithm>
#include <cstring>
#include <limits>
#include <stdexcept>

#include "util.h"

namespace fl {

namespace {

bool isUpper(char c) { return c >= 'A' && c <= 'Z'; }
bool isDigit(char c) { return c >= '0' && c <= '9'; }
bool isIdentStart(char c) { return isUpper(c) || (c >= 'a' && c <= 'z') || c == '_'; }
bool isIdentChar(char c) { return isIdentStart(c) || isDigit(c); }

const long long kMax = (std::numeric_limits<long long>::max)();
const long long kMin = (std::numeric_limits<long long>::min)();

// Une faute qui ne tient pas à l'écriture de la valeur où elle se produit : elle remonte telle quelle,
// sans devenir « la valeur de X ne vaut pas un entier ».
struct Fatal : std::runtime_error {
    using std::runtime_error::runtime_error;
};

[[noreturn]] void overflow()
{
    throw Fatal("un calcul dépasse les entiers de 64 bits");
}

// Les quatre opérations, sans débordement : le préprocesseur calcule sur des entiers de 64 bits.
long long add(long long a, long long b)
{
    if ((b > 0 && a > kMax - b) || (b < 0 && a < kMin - b)) overflow();
    return a + b;
}

long long sub(long long a, long long b)
{
    if ((b < 0 && a > kMax + b) || (b > 0 && a < kMin + b)) overflow();
    return a - b;
}

long long mul(long long a, long long b)
{
    if (a > 0 ? (b > 0 ? a > kMax / b : b < kMin / a) : (b > 0 ? a < kMin / b : (a != 0 && b < kMax / a))) overflow();
    return a * b;
}

// Lecture d'une expression du préprocesseur, par descente récursive. Une macro qui en appelle une
// autre est développée, avec une profondeur bornée (une macro qui se cite elle-même s'arrête là).
// strict : la valeur d'une macro lue dans le diagramme, une expression du C++ ; un nom inconnu n'y vaut
// pas 0 comme dans un #if, et defined n'y a pas de sens.
class ConditionParser {
public:
    ConditionParser(const std::string& text, const MacroSet& macros, int depth, bool strict = false)
        : s_(text), macros_(macros), depth_(depth), strict_(strict) {}

    long long parseAll()
    {
        const long long v = orExpr();
        skip();
        if (i_ < s_.size()) throw std::runtime_error("« " + s_.substr(i_) + " » ne se lit pas");
        return v;
    }

private:
    const std::string& s_;
    const MacroSet& macros_;
    int depth_;
    bool strict_;
    std::size_t i_ = 0;
    int nesting_ = 0;

    void skip()
    {
        while (i_ < s_.size() && (s_[i_] == ' ' || s_[i_] == '\t')) ++i_;
    }

    // Le jeton tok, s'il vient maintenant ; « < » ne prend pas le début de « <= », ni « & » celui de « && ».
    bool eat(const char* tok)
    {
        skip();
        const std::size_t n = std::strlen(tok);
        if (s_.compare(i_, n, tok) != 0) return false;
        if (n == 1 && i_ + 1 < s_.size()) {
            const char next = s_[i_ + 1];
            if ((tok[0] == '<' || tok[0] == '>' || tok[0] == '!' || tok[0] == '=') && next == '=') return false;
            if ((tok[0] == '&' && next == '&') || (tok[0] == '|' && next == '|')) return false;
        }
        i_ += n;
        return true;
    }

    long long orExpr()
    {
        long long v = andExpr();
        while (eat("||")) {
            const long long r = andExpr();
            v = (v != 0 || r != 0) ? 1 : 0;
        }
        return v;
    }

    long long andExpr()
    {
        long long v = eqExpr();
        while (eat("&&")) {
            const long long r = eqExpr();
            v = (v != 0 && r != 0) ? 1 : 0;
        }
        return v;
    }

    long long eqExpr()
    {
        long long v = relExpr();
        for (;;) {
            if (eat("==")) v = v == relExpr() ? 1 : 0;
            else if (eat("!=")) v = v != relExpr() ? 1 : 0;
            else return v;
        }
    }

    long long relExpr()
    {
        long long v = addExpr();
        for (;;) {
            if (eat("<=")) v = v <= addExpr() ? 1 : 0;
            else if (eat(">=")) v = v >= addExpr() ? 1 : 0;
            else if (eat("<")) v = v < addExpr() ? 1 : 0;
            else if (eat(">")) v = v > addExpr() ? 1 : 0;
            else return v;
        }
    }

    long long addExpr()
    {
        long long v = mulExpr();
        for (;;) {
            if (eat("+")) v = add(v, mulExpr());
            else if (eat("-")) v = sub(v, mulExpr());
            else return v;
        }
    }

    long long mulExpr()
    {
        long long v = unary();
        for (;;) {
            if (eat("*")) {
                v = mul(v, unary());
            } else if (eat("/") || eat("%")) {
                const bool modulo = s_[i_ - 1] == '%';
                const long long r = unary();
                if (r == 0) throw Fatal("division par zéro");
                if (v == kMin && r == -1) overflow();
                v = modulo ? v % r : v / r;
            } else {
                return v;
            }
        }
    }

    // Les opérateurs préfixes se lisent en boucle : une suite de « ! » ne creuse pas la pile.
    long long unary()
    {
        std::string ops;
        for (;;) {
            if (eat("!")) ops += '!';
            else if (eat("-")) ops += '-';
            else if (eat("+")) continue;
            else break;
        }
        long long v = primary();
        for (auto it = ops.rbegin(); it != ops.rend(); ++it) {
            if (*it == '!') {
                v = v == 0 ? 1 : 0;
            } else {
                if (v == kMin) overflow();
                v = -v;
            }
        }
        return v;
    }

    std::string identifier()
    {
        skip();
        const std::size_t start = i_;
        while (i_ < s_.size() && isIdentChar(s_[i_])) ++i_;
        return s_.substr(start, i_ - start);
    }

    long long primary()
    {
        skip();
        if (i_ >= s_.size()) throw std::runtime_error("la condition s'arrête trop tôt");
        const char c = s_[i_];
        if (c == '(') {
            ++i_;
            if (++nesting_ > 64) throw std::runtime_error("trop de parenthèses imbriquées");
            const long long v = orExpr();
            --nesting_;
            if (!eat(")")) throw std::runtime_error("une parenthèse fermante manque");
            return v;
        }
        if (isDigit(c)) return number();
        if (isIdentStart(c)) {
            const std::string name = identifier();
            if (name == "defined") {
                if (strict_) throw std::runtime_error("defined ne se lit qu'à la compilation, dans une condition");
                const bool paren = eat("(");
                const std::string target = identifier();
                if (target.empty()) throw std::runtime_error("defined attend le nom d'une macro");
                if (paren && !eat(")")) throw std::runtime_error("defined( attend sa parenthèse fermante");
                return macros_.count(target) ? 1 : 0;
            }
            if (name == "true") return 1;
            if (name == "false") return 0;
            const auto it = macros_.find(name);
            if (it == macros_.end() && strict_) throw Fatal("« " + name + " » n'est pas une macro définie");
            if (it == macros_.end()) return 0;   // comme le préprocesseur : ce qui n'est pas défini vaut 0
            // Une macro-fonction (0.28) se développerait selon ses arguments : elle n'a pas de valeur ici.
            if (it->second.function)
                throw Fatal("la macro " + name + " prend des paramètres : elle n'a pas de valeur dans une condition (defined(" + name + ") se teste)");
            const std::string& value = it->second.value;
            if (trim(value).empty())
                throw Fatal("la macro " + name + " n'a pas de valeur : testez-la par defined(" + name + ")");
            if (depth_ > 16) throw Fatal("la macro " + name + " se cite elle-même");
            ConditionParser inner(value, macros_, depth_ + 1, strict_);
            try {
                return inner.parseAll();
            } catch (const Fatal&) {
                throw;
            } catch (const std::runtime_error&) {
                throw Fatal("la valeur de " + name + " (« " + value + " ») ne vaut pas un entier");
            }
        }
        throw std::runtime_error("« " + s_.substr(i_) + " » ne se lit pas");
    }

    long long number()
    {
        int base = 10;
        if (s_[i_] == '0' && i_ + 1 < s_.size() && (s_[i_ + 1] == 'x' || s_[i_ + 1] == 'X')) {
            base = 16;
            i_ += 2;
        } else if (s_[i_] == '0' && i_ + 1 < s_.size() && (s_[i_ + 1] == 'b' || s_[i_ + 1] == 'B')) {
            base = 2;
            i_ += 2;
        } else if (s_[i_] == '0') {
            base = 8;
        }
        unsigned long long v = 0;
        std::size_t digits = 0;
        while (i_ < s_.size()) {
            const char c = s_[i_];
            int d = -1;
            if (isDigit(c)) d = c - '0';
            else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
            else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
            if (d < 0 || d >= base) break;
            v = v * static_cast<unsigned long long>(base) + static_cast<unsigned long long>(d);
            if (v > static_cast<unsigned long long>((std::numeric_limits<long long>::max)())) throw std::runtime_error("un nombre est trop grand");
            ++digits;
            ++i_;
        }
        if (digits == 0 && base != 8) throw std::runtime_error("un nombre est incomplet");
        while (i_ < s_.size() && (s_[i_] == 'u' || s_[i_] == 'U' || s_[i_] == 'l' || s_[i_] == 'L')) ++i_;   // suffixes
        if (i_ < s_.size() && (isIdentChar(s_[i_]) || s_[i_] == '.')) throw std::runtime_error("« " + s_.substr(i_) + " » ne se lit pas");
        return static_cast<long long>(v);
    }
};

// --- Corps d'une macro (0.28) ----------------------------------------------------------------------

// Un morceau du corps d'une macro, tel que le découpe le préprocesseur, à grands traits : un nom, « # »,
// « ## », une parenthèse, ou autre chose (nombre, opérateur, chaîne, caractère).
struct Piece {
    enum Kind { Name, Hash, HashHash, Open, Close, Other } kind;
    std::string text;
};

// Découpe un corps ; comment : vrai s'il contient un commentaire « // ». Une chaîne ou un caractère
// mal fermé s'arrête au bout de sa ligne, comme le préprocesseur le dirait.
std::vector<Piece> pieces(const std::string& body, bool& comment)
{
    std::vector<Piece> out;
    comment = false;
    std::size_t i = 0;
    const std::size_t n = body.size();
    while (i < n) {
        const char c = body[i];
        if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
            ++i;
        } else if (c == '/' && i + 1 < n && body[i + 1] == '/') {
            comment = true;
            while (i < n && body[i] != '\n') ++i;
        } else if (c == '/' && i + 1 < n && body[i + 1] == '*') {
            const std::size_t end = body.find("*/", i + 2);
            i = end == std::string::npos ? n : end + 2;
        } else if (c == '"' || c == '\'') {
            // Une chaîne brute R"(…)" : son délimiteur, puis tout jusqu'à « )délimiteur" ».
            if (c == '"' && !out.empty() && out.back().kind == Piece::Name && !out.back().text.empty() && out.back().text.back() == 'R') {
                const std::size_t open = body.find('(', i + 1);
                if (open != std::string::npos) {
                    const std::string close = ")" + body.substr(i + 1, open - i - 1) + "\"";
                    const std::size_t end = body.find(close, open + 1);
                    i = end == std::string::npos ? n : end + close.size();
                    out.push_back({Piece::Other, "R\"…\""});
                    continue;
                }
            }
            std::size_t j = i + 1;
            while (j < n && body[j] != c && body[j] != '\n') j += body[j] == '\\' ? 2 : 1;
            out.push_back({Piece::Other, body.substr(i, std::min(j + 1, n) - i)});
            i = std::min(j + 1, n);
        } else if (isIdentStart(c)) {
            const std::size_t start = i;
            while (i < n && isIdentChar(body[i])) ++i;
            out.push_back({Piece::Name, body.substr(start, i - start)});
        } else if (isDigit(c) || (c == '.' && i + 1 < n && isDigit(body[i + 1]))) {
            const std::size_t start = i;
            while (i < n && (isIdentChar(body[i]) || body[i] == '.' || body[i] == '\'' ||
                             ((body[i] == '+' || body[i] == '-') && (body[i - 1] == 'e' || body[i - 1] == 'E' || body[i - 1] == 'p' || body[i - 1] == 'P'))))
                ++i;
            out.push_back({Piece::Other, body.substr(start, i - start)});
        } else if (c == '#') {
            const bool twice = i + 1 < n && body[i + 1] == '#';
            out.push_back({twice ? Piece::HashHash : Piece::Hash, twice ? "##" : "#"});
            i += twice ? 2 : 1;
        } else {
            out.push_back({c == '(' ? Piece::Open : c == ')' ? Piece::Close : Piece::Other, std::string(1, c)});
            ++i;
        }
    }
    return out;
}

bool isIdentifier(const std::string& s)
{
    if (s.empty() || !isIdentStart(s[0])) return false;
    for (const char c : s)
        if (!isIdentChar(c)) return false;
    return true;
}

// Les noms que le C et le C++ réservent au compilateur : __x, _X.
bool reservedName(const std::string& s)
{
    return s.size() >= 2 && s[0] == '_' && (s[1] == '_' || isUpper(s[1]));
}

// Ce que rend un appel : les mots de la page des macros.
bool validResult(const std::string& r)
{
    if (r.empty() || r == "first" || r == "none") return true;
    const Type t = parseType(r);
    return isConcrete(t) && !isNamed(t);   // un type nommé du projet (0.38) n'est pas le résultat d'une macro
}

// Le nom X de « defined(X) » ou « defined X », toute la condition à elle seule ; vide sinon.
std::string definedName(const std::string& text)
{
    std::string s = trim(text);
    if (s.compare(0, 7, "defined") != 0 || (s.size() > 7 && isIdentChar(s[7]))) return std::string();   // pas « definedX »
    s = trim(s.substr(7));
    if (!s.empty() && s.front() == '(') {
        if (s.back() != ')') return std::string();
        s = trim(s.substr(1, s.size() - 2));
    }
    if (s.empty() || !isIdentStart(s[0])) return std::string();
    for (const char c : s)
        if (!isIdentChar(c)) return std::string();
    return s;
}

}  // namespace

std::string macroNameError(const std::string& name)
{
    if (name.empty()) return "elle n'a pas de nom";
    if (!isUpper(name[0])) return "« " + name + " » : un nom de macro commence par une capitale (A à Z)";
    for (const char c : name)
        if (!isUpper(c) && !isDigit(c) && c != '_')
            return "« " + name + " » : un nom de macro ne s'écrit qu'avec des capitales, des chiffres et _";
    if (name.compare(0, 3, "FL_") == 0) return "« " + name + " » : les noms qui commencent par FL_ sont réservés à Filaire (FL_DEBUG…)";
    if (name == "T") return "« T » est le nom du paramètre d'un modèle variadique dans le code généré (template <typename... T>)";
    if (isCppReserved(name)) return "« " + name + " » est déjà un nom du C++ ou de sa bibliothèque";
    return std::string();
}

std::string macroValueError(const std::string& value)
{
    if (value.find('\n') != std::string::npos || value.find('\r') != std::string::npos) return "sa valeur doit tenir sur une ligne";
    const std::string v = trim(value);
    if (!v.empty() && v.back() == '\\') return "sa valeur ne peut pas finir par « \\ », qui la prolongerait sur la ligne suivante";
    return std::string();
}

std::vector<std::string> macroEntryErrors(const Macro& m, const std::string& standard)
{
    std::vector<std::string> out;
    const std::string text = m.directive == "ifdef" || m.directive == "ifndef" || m.directive == "undef" ? m.name : m.value;
    if (!m.directive.empty()) {
        // Une directive : le nom qu'elle teste ou retire, la condition, le message, chacun sur une ligne.
        if (text.find('\n') != std::string::npos || text.find('\r') != std::string::npos) {
            out.push_back("son texte doit tenir sur une ligne");
            return out;
        }
        const std::string t = trim(text);
        if (m.directive == "ifdef" || m.directive == "ifndef" || m.directive == "undef") {
            // #ifdef se pose aussi sur une macro du compilateur ou du système : _WIN32, __linux__.
            if (t.empty()) out.push_back("il ne nomme aucune macro");
            else if (!isIdentifier(t)) out.push_back("« " + t + " » n'est pas un nom de macro (lettres, chiffres et _)");
            else if (m.directive == "undef" && t.compare(0, 3, "FL_") == 0) out.push_back("« " + t + " » est réservé à Filaire : il ne se retire pas");
        } else if (m.directive == "if" || m.directive == "elif") {
            if (t.empty()) out.push_back("il n'a pas de condition");
        } else if (m.directive == "error") {
            if (!t.empty() && t.back() == '\\') out.push_back("son message ne peut pas finir par « \\ »");
        }
        return out;
    }

    if (const std::string e = macroNameError(m.name); !e.empty()) {
        out.push_back(e);
        return out;
    }
    if (!m.function) {
        if (const std::string e = macroValueError(m.value); !e.empty()) {
            out.push_back(e);
            return out;
        }
        bool comment = false;
        const std::vector<Piece> value = pieces(m.value, comment);
        if (!value.empty() && (value.front().kind == Piece::HashHash || value.back().kind == Piece::HashHash))
            out.push_back("« ## » colle deux morceaux : il ne peut ni commencer ni finir sa valeur");
        for (const Piece& pc : value)
            if (pc.kind == Piece::Name && (pc.text == "__VA_ARGS__" || pc.text == "__VA_OPT__")) {
                out.push_back("« " + pc.text + " » ne s'emploie que dans une macro variadique, dont le dernier paramètre est « ... »");
                break;
            }
        return out;
    }

    // Macro-fonction : ses paramètres.
    std::set<std::string> seen;
    for (std::size_t k = 0; k < m.params.size(); ++k) {
        const std::string& p = m.params[k];
        if (p == "...") {
            if (k + 1 != m.params.size()) out.push_back("« ... » ne vient qu'en dernier, après les autres paramètres");
            continue;
        }
        if (p.empty()) out.push_back("un paramètre n'a pas de nom");
        else if (!isIdentifier(p)) out.push_back("« " + p + " » n'est pas un nom de paramètre (lettres, chiffres et _, sans chiffre au début)");
        else if (p == "__VA_ARGS__" || p == "__VA_OPT__") out.push_back("« " + p + " » ne se déclare pas : il désigne, dans le corps, les arguments de « ... »");
        else if (reservedName(p)) out.push_back("« " + p + " » : les noms qui commencent par __ ou par _ et une capitale sont réservés au compilateur");
        else if (!seen.insert(p).second) out.push_back("deux paramètres s'appellent « " + p + " »");
    }

    // Son corps : des lignes sans « \ » au bout, pas de commentaire « // » quand il en a plusieurs.
    const std::vector<std::string> lines = split(m.value, '\n');
    bool comment = false;
    const std::vector<Piece> body = pieces(m.value, comment);
    for (std::string line : lines) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        const std::string t = trim(line);
        if (!t.empty() && t.back() == '\\') {
            out.push_back("une ligne de son corps finit par « \\ » : Filaire prolonge lui-même chaque ligne");
            break;
        }
    }
    if (comment && lines.size() > 1)
        out.push_back("un commentaire « // » emporterait la suite de son corps, qui tient en une seule ligne une fois écrit : employez /* … */");

    const bool variadic = m.variadic();
    bool vaOptSaid = false, vaSaid = false;
    for (std::size_t k = 0; k < body.size(); ++k) {
        const Piece& pc = body[k];
        if (pc.kind == Piece::HashHash && (k == 0 || k + 1 == body.size())) {
            out.push_back("« ## » colle deux morceaux : il ne peut ni commencer ni finir son corps");
        } else if (pc.kind == Piece::Hash) {
            const bool param = k + 1 < body.size() && body[k + 1].kind == Piece::Name &&
                               (seen.count(body[k + 1].text) || (variadic && (body[k + 1].text == "__VA_ARGS__" || body[k + 1].text == "__VA_OPT__")));
            if (!param) out.push_back("« # » change un paramètre en chaîne : il précède le nom d'un paramètre (#x)");
        } else if (pc.kind == Piece::Name && (pc.text == "__VA_ARGS__" || pc.text == "__VA_OPT__")) {
            if (!variadic) {
                if (!vaSaid) out.push_back("« " + pc.text + " » ne s'emploie que dans une macro variadique, dont le dernier paramètre est « ... »");
                vaSaid = true;
            } else if (pc.text == "__VA_OPT__") {
                if (standardYear(standard) < 20 && !vaOptSaid) {
                    out.push_back("« __VA_OPT__ » demande le C++20 : choisissez-le pour le projet (« Norme du C++ », dans ses options ou sur la page des macros)");
                    vaOptSaid = true;
                }
                if (k + 1 >= body.size() || body[k + 1].kind != Piece::Open) out.push_back("« __VA_OPT__ » est suivi de ce qu'il ajoute, entre parenthèses : __VA_OPT__(,)");
            }
        }
    }
    if (m.statement) {
        const std::string t = trim(m.value);
        if (!t.empty() && t.back() != ';' && t.back() != '}') out.push_back("une instruction se termine par « ; » : son corps devient do { … } while (0)");
    }
    if (!validResult(m.result)) out.push_back("« " + m.result + " » n'est pas ce que peut rendre son appel (first, none, ou un type comme f64)");
    else if (m.statement && !m.result.empty() && m.result != "none") out.push_back("une instruction (do { … } while (0)) ne rend rien : son appel n'a pas de sortie");
    else if (m.result == "first" && (m.params.empty() || (m.params.size() == 1 && variadic)))
        out.push_back("« comme la première entrée » demande un paramètre nommé, qui donne cette entrée");
    return out;
}

std::vector<std::pair<std::size_t, std::string>> macroNestingErrors(const std::vector<Macro>& list)
{
    std::vector<std::pair<std::size_t, std::string>> out;
    struct Open {
        std::size_t at;
        bool sawElse;
    };
    std::vector<Open> stack;
    for (std::size_t k = 0; k < list.size(); ++k) {
        const std::string& d = list[k].directive;
        if (d == "ifdef" || d == "ifndef" || d == "if") {
            if (stack.size() >= 32) out.push_back({k, "il ouvrirait une 33e condition dans les précédentes : 32 au plus s'emboîtent"});
            stack.push_back({k, false});
        } else if (d == "elif" || d == "else") {
            if (stack.empty()) out.push_back({k, "il ne suit aucun #if, #ifdef ou #ifndef"});
            else if (stack.back().sawElse) out.push_back({k, "il vient après le #else de sa condition"});
            else if (d == "else") stack.back().sawElse = true;
        } else if (d == "endif") {
            if (stack.empty()) out.push_back({k, "il ne ferme aucun #if, #ifdef ou #ifndef"});
            else stack.pop_back();
        }
    }
    for (const Open& o : stack) out.push_back({o.at, "il n'a pas son #endif"});
    std::sort(out.begin(), out.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    return out;
}

MacroRun runMacros(const std::vector<Macro>& list, const MacroSet& start, bool project)
{
    MacroRun run;
    run.defined = start;
    run.live.assign(list.size(), 0);
    struct Frame {
        bool parentLive;
        bool taken;
    };
    std::vector<Frame> stack;
    bool live = true;
    const std::string of = project ? "du projet" : "du VI";
    // Où chaque macro a été définie dans cette liste : pour dire laquelle en redéfinit une autre.
    std::map<std::string, std::size_t> where;
    for (std::size_t k = 0; k < list.size(); ++k) {
        const Macro& m = list[k];
        const std::string& d = m.directive;
        if (d.empty()) {
            run.live[k] = live;
            if (!live || !m.active || !macroNameError(m.name).empty()) continue;
            const auto it = run.defined.find(m.name);
            if (it != run.defined.end() && !it->second.predefined) {
                if (!project && it->second.project)
                    run.faults.push_back({k, "La macro « " + m.name + " » du VI porte le nom d'une macro du projet : le #define du VI la redéfinirait. Donnez-lui un autre nom."});
                else
                    run.faults.push_back({k, "Deux macros " + of + " portent le nom « " + m.name + " » : la seconde redéfinirait la première. "
                                             "Placez-les dans deux branches d'un #if, ou retirez la première par un #undef."});
            }
            MacroDef def;
            def.value = m.value;
            def.function = m.function;
            def.params = m.params;
            def.statement = m.statement;
            def.result = m.result;
            def.project = project;
            run.defined[m.name] = def;
            where[m.name] = k;
        } else if (d == "undef") {
            run.live[k] = live;
            if (!live || !m.active) continue;
            const std::string name = trim(m.name);
            const auto it = run.defined.find(name);
            if (it != run.defined.end() && !project && it->second.project && !it->second.predefined) {
                run.faults.push_back({k, "Le #undef de « " + name + " » retirerait une macro du projet : un VI ne retire que ses propres macros."});
                continue;
            }
            if (it != run.defined.end()) run.defined.erase(it);
        } else if (d == "error") {
            run.live[k] = live;
            if (live && m.active) run.errors.push_back(k);
        } else if (d == "ifdef" || d == "ifndef") {
            run.live[k] = live;
            const bool there = run.defined.count(trim(m.name)) > 0;
            const bool value = live && (d == "ifdef" ? there : !there);
            stack.push_back({live, value});
            live = value;
        } else if (d == "if") {
            run.live[k] = live;
            bool value = false;
            if (live) {
                std::string err;
                if (!evalCondition(m.value, run.defined, value, err)) {
                    if (!trim(m.value).empty()) run.faults.push_back({k, "La condition du #if « " + trim(m.value) + " » des macros " + of + " ne se lit pas : " + err + "."});
                    value = false;
                }
            }
            stack.push_back({live, value});
            live = live && value;
        } else if (d == "elif") {
            if (stack.empty()) continue;   // dit par macroNestingErrors
            Frame& f = stack.back();
            run.live[k] = f.parentLive;
            if (!f.parentLive || f.taken) {
                live = false;
                continue;
            }
            bool value = false;
            std::string err;
            if (!evalCondition(m.value, run.defined, value, err)) {
                if (!trim(m.value).empty()) run.faults.push_back({k, "La condition du #elif « " + trim(m.value) + " » des macros " + of + " ne se lit pas : " + err + "."});
                value = false;
            }
            f.taken = value;
            live = value;
        } else if (d == "else") {
            if (stack.empty()) continue;
            Frame& f = stack.back();
            run.live[k] = f.parentLive;
            live = f.parentLive && !f.taken;
            f.taken = true;
        } else if (d == "endif") {
            if (stack.empty()) continue;
            run.live[k] = stack.back().parentLive;
            live = stack.back().parentLive;
            stack.pop_back();
        }
    }
    return run;
}

MacroSet predefinedMacros(const std::string& standard, bool debug)
{
    MacroSet out;
    const auto define = [&](const std::string& name, const std::string& value) {
        MacroDef def;
        def.value = value;
        def.predefined = true;
        out[name] = def;
    };
    const int year = standardYear(standard);
    define("__cplusplus", year >= 23 ? "202302L" : year >= 20 ? "202002L" : "201703L");
#if defined(_WIN32)
    define("_WIN32", "1");
#if defined(_WIN64)
    define("_WIN64", "1");
#endif
#elif defined(__APPLE__)
    define("__APPLE__", "1");
#elif defined(__linux__)
    define("__linux__", "1");
#endif
#if defined(__unix__)
    define("__unix__", "1");
#endif
    if (debug) define("FL_DEBUG", "1");
    return out;
}

MacroSet startMacros(const Project& project, bool debug)
{
    MacroSet out = predefinedMacros(project.standard, debug);
    for (const std::string& define : project.options.forMode(debug).defines) {
        const std::size_t equal = define.find('=');
        const std::string name = define.substr(0, equal);
        const std::size_t open = name.find('(');
        MacroDef def;
        def.value = equal == std::string::npos ? "1" : define.substr(equal + 1);
        def.predefined = true;
        if (open != std::string::npos) {
            def.function = true;
            for (const std::string& p : split(name.substr(open + 1, name.find(')', open) - open - 1), ','))
                if (!trim(p).empty()) def.params.push_back(trim(p));
        }
        out[name.substr(0, open)] = def;
    }
    return out;
}

std::set<std::string> macroNames(const std::vector<Macro>& list)
{
    std::set<std::string> out;
    for (const Macro& m : list)
        if (m.isDefine() && m.active && !m.name.empty()) out.insert(m.name);
    return out;
}

std::set<std::string> optionMacroNames(const Project& project)
{
    std::set<std::string> out;
    for (const std::vector<std::string>* list : {&project.options.both.defines, &project.options.debug.defines, &project.options.release.defines})
        for (const std::string& define : *list) out.insert(define.substr(0, define.find_first_of("(=")));
    return out;
}

std::set<std::string> projectMacroNames(const Project& project)
{
    std::set<std::string> out = macroNames(project.macros);
    for (const std::string& name : optionMacroNames(project)) out.insert(name);
    return out;
}

std::string macroResult(const MacroDef& m)
{
    if (m.statement) return "none";
    if (!m.result.empty()) return m.result;
    const bool named = !m.params.empty() && !(m.params.size() == 1 && m.params[0] == "...");
    return named ? "first" : "none";
}

bool evalCondition(const std::string& condition, const MacroSet& macros, bool& value, std::string& err)
{
    if (trim(condition).empty()) {
        err = "la condition est vide";
        return false;
    }
    try {
        ConditionParser p(condition, macros, 0);
        value = p.parseAll() != 0;
        return true;
    } catch (const std::runtime_error& e) {
        err = e.what();
        return false;
    }
}

std::string conditionDirective(const std::string& condition, bool negate)
{
    const std::string c = trim(condition);
    if (const std::string name = definedName(c); !name.empty()) return (negate ? "#ifndef " : "#ifdef ") + name;
    if (!c.empty() && c[0] == '!')
        if (const std::string name = definedName(c.substr(1)); !name.empty()) return (negate ? "#ifdef " : "#ifndef ") + name;
    return negate ? "#if !(" + c + ")" : "#if " + c;
}

Type macroValueType(const std::string& value, const MacroSet& macros)
{
    const std::string v = trim(value);
    if (v.empty()) return Type::Unknown;
    if (v == "true" || v == "false") return Type::Bool;
    if (v.size() >= 2 && v.front() == '"' && v.back() == '"') {
        for (std::size_t i = 1; i + 1 < v.size(); ++i) {
            if (v[i] == '\\') ++i;
            else if (v[i] == '"') return Type::Unknown;   // deux chaînes, ou une chaîne et autre chose
        }
        return Type::String;
    }
    // Un flottant : des chiffres et un point, ou un exposant, un suffixe f ou l facultatif.
    std::size_t i = (v[0] == '+' || v[0] == '-') ? 1u : 0u;
    std::size_t digits = 0;
    bool point = false, exponent = false;
    for (; i < v.size() && (isDigit(v[i]) || v[i] == '.'); ++i) {
        if (v[i] == '.') {
            if (point) break;
            point = true;
        } else {
            ++digits;
        }
    }
    if (digits > 0 && i < v.size() && (v[i] == 'e' || v[i] == 'E')) {
        std::size_t j = i + 1;
        if (j < v.size() && (v[j] == '+' || v[j] == '-')) ++j;
        if (j < v.size() && isDigit(v[j])) {
            exponent = true;
            i = j;
            while (i < v.size() && isDigit(v[i])) ++i;
        }
    }
    if (digits > 0 && (point || exponent)) {
        if (i < v.size() && (v[i] == 'f' || v[i] == 'F' || v[i] == 'l' || v[i] == 'L')) ++i;
        if (i == v.size()) return Type::F64;
    }
    // Un entier, ou une expression entière (qui peut citer d'autres macros), dans les bornes d'un int32_t.
    try {
        ConditionParser p(v, macros, 0, true);
        const long long n = p.parseAll();
        if (n >= (std::numeric_limits<int32_t>::min)() && n <= (std::numeric_limits<int32_t>::max)()) return Type::I32;
    } catch (const std::runtime_error&) {
    }
    return Type::Unknown;
}

}  // namespace fl
