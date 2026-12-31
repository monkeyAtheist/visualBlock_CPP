// codefiles.cpp — voir codefiles.h.
#include "codefiles.h"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <map>
#include <set>
#include <system_error>

namespace fl {

const char* const kCodeDir = "code";
const char* const kCodeCategory = "Fichiers C/C++";

namespace {

bool identStart(char c)
{
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_';
}

bool identChar(char c)
{
    return identStart(c) || (c >= '0' && c <= '9');
}

struct Token {
    enum Kind { Ident, Number, Text, Punct } kind = Punct;
    std::string text;
    int line = 0;
    std::size_t begin = 0, end = 0;
};

struct Comment {
    std::string text;
    int first = 0, last = 0;   // ses lignes
    bool alone = false;        // rien ne le précède sur sa ligne
};

// Le texte d'un commentaire, sans ses marques : « // », « /* */ », « * » en tête de ligne.
std::string commentBody(const std::string& raw)
{
    std::string s = raw;
    if (startsWith(s, "//")) {
        s = s.substr(2);
        while (!s.empty() && (s[0] == '/' || s[0] == '!' || s[0] == '<')) s = s.substr(1);
        return trim(s);
    }
    s = s.substr(2);
    if (endsWith(s, "*/")) s.resize(s.size() - 2);
    std::string out;
    std::size_t at = 0;
    while (at <= s.size()) {
        std::size_t end = s.find('\n', at);
        if (end == std::string::npos) end = s.size();
        std::string line = trim(s.substr(at, end - at));
        while (!line.empty() && (line[0] == '*' || line[0] == '!')) line = trim(line.substr(1));
        if (!line.empty()) out += (out.empty() ? "" : "\n") + line;
        at = end + 1;
    }
    return out;
}

// Découpe un texte C++. Les directives du préprocesseur sont sautées, et ce que « #if 0 » écarte avec elles.
void scan(const std::string& s, std::vector<Token>& tokens, std::vector<Comment>& comments)
{
    std::size_t i = 0;
    int line = 1;
    bool fresh = true;   // rien d'autre que des blancs depuis le début de la ligne
    const auto newline = [&] {
        ++line;
        fresh = true;
    };
    // Jusqu'à la fin de la ligne, suites « \ » comprises.
    const auto restOfLine = [&] {
        const std::size_t from = i;
        while (i < s.size()) {
            if (s[i] == '\n') {
                std::size_t back = i;
                while (back > from && s[back - 1] == '\r') --back;
                if (back == from || s[back - 1] != '\\') break;
                ++line;
            }
            ++i;
        }
        return s.substr(from, i - from);
    };
    while (i < s.size()) {
        const char c = s[i];
        if (c == '\n') {
            newline();
            ++i;
        } else if (c == ' ' || c == '\t' || c == '\r' || c == '\f' || c == '\v') {
            ++i;
        } else if (c == '/' && i + 1 < s.size() && s[i + 1] == '/') {
            Comment k;
            k.first = line;
            k.alone = fresh;
            k.text = commentBody(restOfLine());
            k.last = line;
            comments.push_back(k);
        } else if (c == '/' && i + 1 < s.size() && s[i + 1] == '*') {
            std::size_t end = s.find("*/", i + 2);
            end = end == std::string::npos ? s.size() : end + 2;
            Comment k;
            k.first = line;
            k.alone = fresh;
            k.text = commentBody(s.substr(i, end - i));
            line += static_cast<int>(std::count(s.begin() + static_cast<std::ptrdiff_t>(i), s.begin() + static_cast<std::ptrdiff_t>(end), '\n'));
            k.last = line;
            comments.push_back(k);
            i = end;
        } else if (c == '#' && fresh) {
            std::string directive = trim(restOfLine().substr(1));
            if (startsWith(directive, "if") && trim(directive.substr(2)) == "0") {
                int depth = 1;
                while (i < s.size() && depth > 0) {
                    ++i;   // la fin de ligne
                    ++line;
                    while (i < s.size() && (s[i] == ' ' || s[i] == '\t')) ++i;
                    if (i >= s.size() || s[i] != '#') {
                        restOfLine();
                        continue;
                    }
                    directive = trim(restOfLine().substr(1));
                    if (startsWith(directive, "if")) ++depth;
                    else if (startsWith(directive, "endif")) --depth;
                    else if (startsWith(directive, "el") && depth == 1) depth = 0;   // #else, #elif : la suite compte
                }
            }
        } else {
            fresh = false;
            Token t;
            t.line = line;
            t.begin = i;
            if (c == 'R' && i + 1 < s.size() && s[i + 1] == '"') {
                const std::size_t paren = s.find('(', i);
                const std::string closing = paren == std::string::npos ? std::string() : ")" + s.substr(i + 2, paren - i - 2) + "\"";
                const std::size_t end = closing.empty() ? std::string::npos : s.find(closing, paren);
                const std::size_t stop = end == std::string::npos ? s.size() : end + closing.size();
                line += static_cast<int>(std::count(s.begin() + static_cast<std::ptrdiff_t>(i), s.begin() + static_cast<std::ptrdiff_t>(stop), '\n'));
                i = stop;
                t.kind = Token::Text;
            } else if (identStart(c)) {
                while (i < s.size() && identChar(s[i])) ++i;
                t.kind = Token::Ident;
            } else if (c >= '0' && c <= '9') {
                while (i < s.size() && (identChar(s[i]) || s[i] == '.' || s[i] == '\'' || ((s[i] == '+' || s[i] == '-') && (s[i - 1] == 'e' || s[i - 1] == 'E')))) ++i;
                t.kind = Token::Number;
            } else if (c == '"' || c == '\'') {
                ++i;
                while (i < s.size() && s[i] != c && s[i] != '\n') i += s[i] == '\\' ? 2u : 1u;
                i = (std::min)(s.size(), i + 1);
                t.kind = Token::Text;
            } else {
                const std::string two = s.substr(i, 2);
                i += two == "::" || two == "&&" || two == "->" || two == "[[" || two == "]]" ? 2u : 1u;
            }
            t.end = i;
            t.text = s.substr(t.begin, i - t.begin);
            tokens.push_back(t);
        }
    }
}

using Tokens = std::vector<Token>;

const std::set<std::string>& typeWords()
{
    static const std::set<std::string> words = {"void", "bool", "char", "short", "int", "long", "float", "double", "signed", "unsigned", "wchar_t",
                                                "size_t", "ssize_t", "ptrdiff_t", "intptr_t", "uintptr_t", "int8_t", "uint8_t", "int16_t", "uint16_t",
                                                "int32_t", "uint32_t", "int64_t", "uint64_t", "string", "string_view", "const", "auto"};
    return words;
}

// Un type du C++ et ce qu'il devient sur un bloc.
struct Mapped {
    std::string pin;           // type Filaire ; vide : pas pris en charge
    std::string cast;          // le type C++ vers lequel convertir la valeur, si ce n'est pas exactement celui de la broche
    bool cstring = false;      // const char*
    bool reference = false;    // référence non constante : lue et écrite
    bool isVoid = false;
    std::string why;
};

// « std :: vector < unsigned int > » : les mots séparés d'une espace, le reste collé.
std::string typeText(const Tokens& tokens)
{
    std::string s;
    for (const Token& t : tokens) {
        if (!s.empty() && identChar(s.back()) && identChar(t.text[0])) s += ' ';
        s += t.text;
    }
    return s;
}

// Le type d'une valeur sans référence ni const : « double », « std::vector<std::string> ».
Mapped mapValue(Tokens tokens)
{
    Mapped m;
    tokens.erase(std::remove_if(tokens.begin(), tokens.end(), [](const Token& t) { return t.text == "const" || t.text == "volatile"; }), tokens.end());
    if (tokens.empty()) {
        m.why = "type manquant";
        return m;
    }
    if (tokens[0].text == "::") tokens.erase(tokens.begin());
    bool standard = false;
    if (tokens.size() > 2 && tokens[0].text == "std" && tokens[1].text == "::") {
        tokens.erase(tokens.begin(), tokens.begin() + 2);
        standard = true;
    }
    const std::string text = typeText(tokens);
    if (tokens[0].text == "vector" && tokens.size() > 3 && tokens[1].text == "<" && tokens.back().text == ">") {
        const Mapped item = mapValue(Tokens(tokens.begin() + 2, tokens.end() - 1));
        if (item.pin.empty() || !item.cast.empty() || item.cstring || item.isVoid)
            m.why = "un tableau de « " + typeText(Tokens(tokens.begin() + 2, tokens.end() - 1)) + " » n'a pas d'équivalent dans Filaire";
        else
            m.pin = item.pin + "[]";
        return m;
    }
    if (text == "string") m.pin = "string";
    if (text == "string_view") {
        m.pin = "string";
        m.cast = "std::string";
    }
    static const std::map<std::string, std::string> fixed = {{"int8_t", "i8"},   {"uint8_t", "u8"},   {"int16_t", "i16"}, {"uint16_t", "u16"},
                                                             {"int32_t", "i32"}, {"uint32_t", "u32"}, {"int64_t", "i64"}, {"uint64_t", "u64"}};
    const auto f = fixed.find(text);
    if (f != fixed.end()) m.pin = f->second;
    // Leur taille dépend du système : 64 bits sur le bloc, convertis à l'appel.
    if (text == "size_t" || text == "uintptr_t") {
        m.pin = "u64";
        m.cast = "std::size_t";
    }
    if (text == "ptrdiff_t" || text == "intptr_t" || text == "ssize_t") {
        m.pin = "i64";
        m.cast = "std::ptrdiff_t";
    }
    if (!m.pin.empty()) return m;
    if (!standard) {
        // Les mots du C, dans n'importe quel ordre : « long unsigned int ».
        std::map<std::string, int> n;
        bool basic = true;
        for (const Token& t : tokens) {
            ++n[t.text];
            basic = basic && typeWords().count(t.text) > 0;
        }
        const bool uns = n["unsigned"] > 0;
        if (basic) {
            if (text == "void") m.isVoid = true;
            else if (text == "bool") m.pin = "bool";
            else if (text == "float") m.pin = "f32";
            else if (text == "double") m.pin = "f64";
            else if (n["char"] && uns) m.pin = "u8";
            else if (n["char"] && n["signed"]) m.pin = "i8";
            else if (n["short"]) m.pin = uns ? "u16" : "i16";
            else if (n["double"] || n["char"] || n["wchar_t"] || n["auto"]) m.pin.clear();
            else if (n["long"] >= 2) {
                m.pin = uns ? "u64" : "i64";
                m.cast = uns ? "unsigned long long" : "long long";
            } else if (n["long"] == 1) {
                m.pin = uns ? "u64" : "i64";
                m.cast = uns ? "unsigned long" : "long";
            } else if (n["int"] || uns || n["signed"]) m.pin = uns ? "u32" : "i32";
            if (m.isVoid || !m.pin.empty()) return m;
        }
    }
    m.pin.clear();
    m.why = "le type « " + std::string(standard ? "std::" : "") + text + " » n'a pas d'équivalent dans Filaire";
    return m;
}

Mapped mapType(Tokens tokens, bool result)
{
    Mapped m;
    if (tokens.empty()) {
        m.why = "type manquant";
        return m;
    }
    const std::string whole = typeText(tokens);
    if (tokens.back().text == "const") tokens.pop_back();
    if (!tokens.empty() && tokens.back().text == "*") {
        tokens.pop_back();
        std::string pointed;
        bool constant = false;
        for (const Token& t : tokens) {
            if (t.text == "const") constant = true;
            else pointed += t.text;
        }
        if (constant && pointed == "char") {
            m.pin = "string";
            m.cstring = true;
            return m;
        }
        m.why = "le pointeur « " + whole + " » n'est pas pris en charge" + (result ? "" : " : une référence (« double& ») ou un std::vector le sont");
        return m;
    }
    for (const Token& t : tokens) {
        if (t.text == "*" || t.text == "&&") {
            m.why = "le type « " + whole + " » n'est pas pris en charge";
            return m;
        }
    }
    bool reference = false, constant = false;
    if (!tokens.empty() && tokens.back().text == "&") {
        reference = true;
        tokens.pop_back();
        int angle = 0;
        for (const Token& t : tokens) {
            if (t.text == "<") ++angle;
            else if (t.text == ">") --angle;
            else if (t.text == "const" && angle == 0) constant = true;
        }
    }
    m = mapValue(tokens);
    if (reference && !constant && !result && !m.pin.empty()) {
        if (!m.cast.empty()) {
            m.why = "la référence « " + whole + " » n'est pas prise en charge : la taille de ce type dépend du système (int64_t, uint64_t le sont)";
            m.pin.clear();
        }
        m.reference = true;
    }
    if (m.isVoid && !result) m.why = "un paramètre de type void";
    return m;
}

struct Parameter {
    std::string name;
    Mapped type;
    Json defaultValue;
    bool hasDefault = false;
};

// La valeur par défaut d'un paramètre, quand c'est un littéral que la broche sait porter.
bool literalDefault(const Tokens& tokens, const std::string& pin, Json& out)
{
    std::string sign;
    std::size_t k = 0;
    if (tokens.size() == 2 && tokens[0].text == "-") {
        sign = "-";
        k = 1;
    } else if (tokens.size() != 1) {
        return false;
    }
    const Token& t = tokens[k];
    if (pin == "bool") {
        if (!sign.empty() || (t.text != "true" && t.text != "false")) return false;
        out = Json(t.text == "true");
        return true;
    }
    if (pin == "string") {
        if (!sign.empty() || t.kind != Token::Text || t.text.size() < 2 || t.text[0] != '"' || t.text.find('\\') != std::string::npos) return false;
        out = Json(t.text.substr(1, t.text.size() - 2));
        return true;
    }
    if (t.kind != Token::Number || endsWith(pin, "[]")) return false;
    std::string digits = t.text;
    const bool real = pin[0] == 'f';
    if (real && (digits.back() == 'f' || digits.back() == 'F')) digits.pop_back();
    if (digits.back() == '.') digits += '0';
    if (digits.find_first_not_of(real ? "0123456789.eE+-" : "0123456789") != std::string::npos) return false;
    if (digits.size() > 1 && digits[0] == '0' && digits[1] != '.') return false;   // octal
    try {
        out = Json::parse(sign + digits);
    } catch (const JsonError&) {
        return false;
    }
    return true;
}

Json pinOf(const std::string& id, const std::string& name, const std::string& type)
{
    Json p = Json::object();
    p.set("id", id);
    p.set("name", name);
    p.set("type", type);
    return p;
}

Json emptyValue(const std::string& type)
{
    if (endsWith(type, "[]")) return Json::array();
    if (type == "bool") return Json(false);
    if (type == "string") return Json("");
    return Json(0);
}

Json functionBlock(const CodeFunction& f, const std::string& file, const std::vector<Parameter>& params, const Mapped& result)
{
    Json b = Json::object();
    const std::size_t cut = f.name.rfind("::");
    const std::string name = cut == std::string::npos ? f.name : f.name.substr(cut + 2);
    b.set("id", codeBlockId(f.name));
    b.set("name", name);
    b.set("category", kCodeCategory);
    b.set("group", file);
    b.set("style", "block");
    b.set("keywords", f.name + " fonction fichier code c c++ " + file);
    b.set("description", (f.comment.empty() ? std::string() : f.comment + "\n\n") + f.text + "\n\nFonction du fichier " + kCodeDir + "/" + file + ".");
    std::set<std::string> taken;
    for (const Parameter& p : params) taken.insert(p.name);
    const auto fresh = [&](std::string id) {
        while (!taken.insert(id).second) id += "_";
        return id;
    };
    Json ins = Json::array(), outs = Json::array(), code = Json::array();
    std::string resultPin;
    if (!result.isVoid) {
        resultPin = fresh("result");
        outs.push(pinOf(resultPin, "résultat", result.pin));
    }
    std::string args;
    for (const Parameter& p : params) {
        Json in = pinOf(p.name, p.name, p.type.pin);
        std::string arg = "$" + p.name;
        if (p.type.reference) {
            // Lue et écrite : une entrée facultative, sa valeur de départ, et une sortie.
            in.set("default", emptyValue(p.type.pin));
            const std::string out = fresh(p.name + "_out");
            outs.push(pinOf(out, p.name, p.type.pin));
            code.push("$" + out + " = $" + p.name + ";");
            arg = "$" + out;
        } else {
            if (p.hasDefault) in.set("default", p.defaultValue);
            if (p.type.cstring) arg = "std::string(" + arg + ").c_str()";
            else if (!p.type.cast.empty() && p.type.cast != "std::string") arg = "static_cast<" + p.type.cast + ">(" + arg + ")";
        }
        ins.push(in);
        args += (args.empty() ? "" : ", ") + arg;
    }
    const std::string call = "::" + f.name + "(" + args + ")";
    if (result.isVoid) {
        code.push(call + ";");
    } else if (result.cstring) {
        code.push("if (const char* fl_texte = " + call + ") $" + resultPin + " = fl_texte;");   // une adresse nulle : une chaîne vide
    } else if (!result.cast.empty()) {
        const std::string to = result.pin == "string" ? "std::string" : result.pin == "u64" ? "uint64_t" : "int64_t";
        code.push("$" + resultPin + " = static_cast<" + to + ">(" + call + ");");
    } else {
        code.push("$" + resultPin + " = " + call + ";");
    }
    b.set("inputs", ins);
    b.set("outputs", outs);
    b.set("code", code);
    Json inc = Json::array();
    inc.push("\"" + file + "\"");
    b.set("includes", inc);
    return b;
}

class Reader {
public:
    Reader(const std::string& text, std::string file) : text_(text), file_(std::move(file)) { scan(text_, tokens_, comments_); }

    std::vector<CodeFunction> read()
    {
        while (i_ < tokens_.size()) {
            const std::string& t = at(i_);
            if (t == ";") {
                ++i_;
            } else if (t == "}") {
                if (!scopes_.empty()) scopes_.pop_back();
                ++i_;
            } else if (t == "extern" && i_ + 1 < tokens_.size() && tokens_[i_ + 1].kind == Token::Text) {
                i_ += 2;
                if (at(i_) == "{") {
                    scopes_.push_back("");
                    ++i_;
                }
            } else if (t == "namespace" || (t == "inline" && at(i_ + 1) == "namespace")) {
                openNamespace();
            } else {
                statement();
            }
        }
        return std::move(out_);
    }

private:
    const std::string& at(std::size_t k) const
    {
        static const std::string none;
        return k < tokens_.size() ? tokens_[k].text : none;
    }

    void openNamespace()
    {
        if (at(i_) == "inline") ++i_;
        ++i_;
        std::string name;
        while (i_ < tokens_.size() && at(i_) != "{" && at(i_) != ";" && at(i_) != "=") name += at(i_++);
        if (at(i_) == "{") {
            scopes_.push_back(name);
            ++i_;
            return;
        }
        while (i_ < tokens_.size() && at(i_) != ";") ++i_;   // un alias : « namespace a = b; »
    }

    // Saute ce qu'ouvre le jeton k ; rend le rang de ce qui suit sa fermeture.
    std::size_t balanced(std::size_t k) const
    {
        int depth = 0;
        for (; k < tokens_.size(); ++k) {
            const std::string& t = at(k);
            if (t == "(" || t == "{" || t == "[") ++depth;
            else if (t == "[[") depth += 2;
            else if (t == ")" || t == "}" || t == "]") --depth;
            else if (t == "]]") depth -= 2;
            if (depth <= 0) return k + 1;
        }
        return k;
    }

    // Une déclaration, jusqu'à son « ; » ou à la fin du corps d'une fonction définie dans l'en-tête.
    void statement()
    {
        const std::size_t first = i_;
        Tokens decl;
        bool called = false, assigned = false;
        std::size_t k = i_;
        while (k < tokens_.size()) {
            const std::string& t = at(k);
            if (t == ";" || t == "}") break;   // « } » : la fin d'un espace de noms, une déclaration tronquée
            if (t == "{") {
                k = balanced(k);
                if (called && !assigned) break;
                continue;
            }
            if (t == "[[" || t == "alignas" || t == "__declspec" || t == "__attribute__" || t == "decltype" || t == "noexcept") {
                const bool argument = t != "[[" && at(k + 1) == "(";
                k = t == "[[" ? balanced(k) : argument ? balanced(k + 1) : k + 1;
                continue;
            }
            if (t == "=") assigned = true;
            if (t == "(") {
                called = called || !assigned;
                const std::size_t end = balanced(k);
                for (; k < end && k < tokens_.size(); ++k) decl.push_back(tokens_[k]);
                continue;
            }
            decl.push_back(tokens_[k]);
            ++k;
        }
        i_ = at(k) == ";" ? k + 1 : (std::max)(k, first + 1);
        if (called) prototype(decl);
    }

    void prototype(const Tokens& decl)
    {
        static const std::set<std::string> skipped = {"static", "inline", "extern", "constexpr", "consteval", "__inline", "__forceinline", "__cdecl",
                                                      "__stdcall", "__fastcall", "__vectorcall", "WINAPI", "CALLBACK", "APIENTRY"};
        static const std::set<std::string> others = {"template", "class", "struct", "union", "enum", "typedef", "using", "friend", "static_assert", "operator"};
        std::size_t paren = 0;
        while (paren < decl.size() && decl[paren].text != "(") ++paren;
        if (paren == 0 || paren >= decl.size()) return;
        for (std::size_t k = 0; k < paren; ++k)
            if (decl[k].text == "=" || decl[k].text == "operator" || (others.count(decl[k].text) && k == 0 && decl[k].text != "struct" && decl[k].text != "enum" &&
                                                                      decl[k].text != "union" && decl[k].text != "class"))
                return;
        const Token& name = decl[paren - 1];
        if (name.kind != Token::Ident || typeWords().count(name.text)) return;
        if (paren >= 2 && decl[paren - 2].text == "::") return;   // la définition d'une fonction déclarée ailleurs
        Tokens result;
        for (std::size_t k = 0; k + 1 < paren; ++k)
            if (!skipped.count(decl[k].text)) result.push_back(decl[k]);
        // Une macro d'exportation en tête : « MON_API int f(int) ».
        if (result.size() > 1 && result[0].kind == Token::Ident && result[1].kind == Token::Ident && result[0].text.size() > 2 &&
            result[0].text.find_first_of("abcdefghijklmnopqrstuvwxyz") == std::string::npos)
            result.erase(result.begin());
        if (result.empty()) return;   // l'appel d'une macro

        // Ses paramètres.
        int depth = 0;
        std::size_t close = paren;
        for (; close < decl.size(); ++close) {
            if (decl[close].text == "(") ++depth;
            else if (decl[close].text == ")" && --depth == 0) break;
        }
        for (std::size_t k = close + 1; k + 1 < decl.size(); ++k)
            if (decl[k].text == "=" && decl[k + 1].text == "delete") return;

        CodeFunction f;
        for (const std::string& s : scopes_)
            if (!s.empty()) f.name += s + "::";
        f.name += name.text;
        f.line = name.line;
        f.comment = commentOf(decl.front().line, decl.back().line);
        f.text = oneLine(decl.front().begin, decl[(std::min)(close, decl.size() - 1)].end);
        const auto refuse = [&](const std::string& why) {
            if (f.why.empty()) f.why = why;
        };
        const Mapped back = mapType(result, true);
        if (back.pin.empty() && !back.isVoid) refuse("résultat : " + back.why);

        std::vector<Parameter> params;
        std::vector<Tokens> parts(1);
        int nest = 0;
        for (std::size_t k = paren + 1; k < close; ++k) {
            const std::string& t = decl[k].text;
            if (t == "(" || t == "<" || t == "[" || t == "{") ++nest;
            else if (t == ")" || t == ">" || t == "]" || t == "}") --nest;
            if (t == "," && nest == 0) parts.emplace_back();
            else parts.back().push_back(decl[k]);
        }
        if (parts.size() == 1 && (parts[0].empty() || (parts[0].size() == 1 && parts[0][0].text == "void"))) parts.clear();
        std::set<std::string> names;
        for (std::size_t n = 0; n < parts.size(); ++n) {
            Parameter p;
            std::string why;
            if (!parameter(parts[n], p, why)) {
                refuse((p.name.empty() ? "paramètre " + std::to_string(n + 1) : "« " + p.name + " »") + " : " + why);
                continue;
            }
            if (p.name.empty()) p.name = "p" + std::to_string(n + 1);
            while (!names.insert(p.name).second) p.name += "_";
            params.push_back(p);
        }
        // Une déclaration répétée (un #if et son #else) ne compte qu'une fois ; une surcharge ne se distingue pas sur un bloc.
        for (CodeFunction& other : out_) {
            if (other.name != f.name) continue;
            if (other.text == f.text) return;
            refuse("surcharge : seule la première déclaration de « " + f.name + " » devient un bloc");
        }
        f.ok = f.why.empty();
        if (f.ok) f.block = functionBlock(f, file_, params, back);
        out_.push_back(std::move(f));
    }

    static bool parameter(Tokens part, Parameter& p, std::string& why)
    {
        int nest = 0;
        for (std::size_t k = 0; k < part.size(); ++k) {
            if (part[k].text == "<") ++nest;
            if (part[k].text == ">") --nest;
            if (part[k].text != "=" || nest) continue;
            const Tokens value(part.begin() + static_cast<std::ptrdiff_t>(k) + 1, part.end());
            part.resize(k);
            Parameter bare;
            std::string ignored;
            if (parameter(part, bare, ignored)) p.hasDefault = literalDefault(value, bare.type.pin, p.defaultValue);
            break;
        }
        if (part.empty()) {
            why = "type manquant";
            return false;
        }
        for (const Token& t : part) {
            if (t.text == ".") {
                why = "les arguments variables (« ... ») ne sont pas pris en charge";
                return false;
            }
            if (t.text == "(") {
                why = "un pointeur de fonction n'est pas pris en charge";
                return false;
            }
        }
        std::size_t end = part.size();
        bool array = false;
        for (std::size_t k = 0; k < part.size(); ++k) {
            if (part[k].text != "[") continue;
            array = true;
            end = k;
            break;
        }
        // Le nom : le dernier mot, s'il reste un type devant lui.
        if (end > 1 && part[end - 1].kind == Token::Ident && !typeWords().count(part[end - 1].text) && part[end - 2].text != "::" &&
            !(end == 2 && part[0].text == "const")) {
            p.name = part[end - 1].text;
            --end;
        }
        if (array) {
            why = "un tableau du C n'est pas pris en charge : un std::vector l'est";
            return false;
        }
        part.resize(end);
        p.type = mapType(part, false);
        why = p.type.why;
        return !p.type.pin.empty();
    }

    std::string commentOf(int first, int last) const
    {
        std::string above;
        int next = first;
        for (auto k = comments_.rbegin(); k != comments_.rend(); ++k) {
            if (k->first == last && !k->alone) return k->text;
            if (!k->alone || k->last != next - 1) continue;
            above = above.empty() ? k->text : k->text + "\n" + above;
            next = k->first;
        }
        return above;
    }

    std::string oneLine(std::size_t from, std::size_t to) const
    {
        std::string s;
        for (const Token& t : tokens_) {
            if (t.begin < from || t.end > to) continue;
            const bool glued = s.empty() || t.begin == 0 || text_[t.begin - 1] == '(' || text_[t.begin - 1] == '<' || !(text_[t.begin - 1] == ' ' || text_[t.begin - 1] == '\t' || text_[t.begin - 1] == '\n' || text_[t.begin - 1] == '\r');
            s += (glued ? "" : " ") + t.text;
        }
        return s;
    }

    const std::string& text_;
    std::string file_;
    Tokens tokens_;
    std::vector<Comment> comments_;
    std::vector<std::string> scopes_;
    std::vector<CodeFunction> out_;
    std::size_t i_ = 0;
};

const char* kindName(CodeKind k)
{
    return k == CodeKind::C ? "c" : k == CodeKind::Cpp ? "cpp" : k == CodeKind::Text ? "text" : "header";
}

// Au-delà, ce n'est plus le code d'un projet : un dossier entier y a été copié par mégarde.
const std::size_t kMaxCodeFiles = 5000;
const int kMaxCodeDepth = 12;

// « capteurs/sonde.cpp » : « sonde.cpp » ; et ses dossiers, « capteurs ».
std::string lastPart(const std::string& path)
{
    return path.substr(path.rfind('/') + 1);
}
std::string folderOf(const std::string& path)
{
    const std::size_t cut = path.rfind('/');
    return cut == std::string::npos ? std::string() : path.substr(0, cut);
}

// Le nom d'un dossier ou d'un fichier nouveau, sans son extension connue : ce qu'un #include, une ligne de commande et un
// système de fichiers acceptent tous. digit : il peut commencer par un chiffre.
bool plainName(const std::string& name, bool digit, std::string& why)
{
    if (name.empty()) why = "un nom est vide";
    else if (name.size() > 80) why = "ce nom est trop long";
    else if (!identStart(name[0]) && !(digit && name[0] >= '0' && name[0] <= '9')) why = "le nom commence par une lettre sans accent";
    else {
        for (const char c : name)
            if (!identChar(c) && c != '-' && c != '.') {
                why = "des lettres sans accent, des chiffres, « _ », « - » ou « . »";
                return false;
            }
        return isValidName(name, &why);
    }
    return false;
}

}  // namespace

std::string codeBlockId(const std::string& function)
{
    std::string id = "fn.";
    for (std::size_t i = 0; i < function.size(); ++i) {
        if (function[i] != ':') id += function[i];
        else if (i + 1 < function.size() && function[i + 1] == ':') id += '.';
    }
    return id;
}

CodeKind codeKind(const std::string& fileName, bool textual)
{
    const std::string l = toLowerAscii(lastPart(fileName));
    if (endsWith(l, ".c")) return CodeKind::C;
    for (const char* e : {".cpp", ".cc", ".cxx"})
        if (endsWith(l, e)) return CodeKind::Cpp;
    for (const char* e : {".h", ".hpp", ".hxx"})
        if (endsWith(l, e)) return CodeKind::Header;
    if (!textual) return CodeKind::None;
    for (const char* e : {".hh", ".inl", ".ipp", ".tpp", ".inc"})
        if (endsWith(l, e)) return CodeKind::Header;
    for (const char* e : {".txt", ".md", ".json", ".csv", ".tsv", ".ini", ".cfg", ".conf", ".toml", ".yaml", ".yml", ".xml", ".html", ".css", ".js",
                          ".py", ".lua", ".sh", ".bat", ".cmake", ".def", ".rc", ".glsl", ".vert", ".frag", ".sql", ".log"})
        if (endsWith(l, e)) return CodeKind::Text;
    for (const char* e : {"makefile", "readme", "license", "lisezmoi", "licence"})
        if (l == e) return CodeKind::Text;
    return CodeKind::None;
}

std::vector<CodeFunction> readPrototypes(const std::string& text, const std::string& file)
{
    return Reader(text, file).read();
}

std::vector<std::string> includedFiles(const std::string& text)
{
    std::vector<std::string> out;
    std::size_t at = 0;
    bool comment = false;
    while (at < text.size()) {
        std::size_t end = text.find('\n', at);
        if (end == std::string::npos) end = text.size();
        const std::string line = trim(text.substr(at, end - at));
        at = end + 1;
        const bool inside = comment;
        for (std::size_t k = 0; k + 1 < line.size(); ++k) {
            if (!comment && line[k] == '/' && line[k + 1] == '/') break;
            if (!comment && line[k] == '/' && line[k + 1] == '*') {
                comment = true;
                ++k;
            } else if (comment && line[k] == '*' && line[k + 1] == '/') {
                comment = false;
                ++k;
            }
        }
        if (inside || line.empty() || line[0] != '#') continue;
        std::string rest = trim(line.substr(1));
        if (!startsWith(rest, "include")) continue;
        rest = trim(rest.substr(7));
        if (rest.empty() || (rest[0] != '"' && rest[0] != '<')) continue;
        const std::size_t close = rest.find(rest[0] == '"' ? '"' : '>', 1);
        if (close == std::string::npos) continue;
        out.push_back(rest.substr(1, close - 1));
    }
    return out;
}

// Une ligne est-elle sous un #if, un #ifdef, un #ifndef ?
static bool underCondition(const std::string& text, int line)
{
    int depth = 0, at = 1;
    for (const std::string& raw : split(text, '\n')) {
        if (at++ >= line) break;
        const std::string l = trim(raw);
        if (l.empty() || l[0] != '#') continue;
        const std::string directive = trim(l.substr(1));
        if (startsWith(directive, "if")) ++depth;
        else if (startsWith(directive, "endif") && depth > 0) --depth;
    }
    return depth > 0;
}

int entryLine(const std::string& text, bool* sure)
{
    if (sure) *sure = false;
    std::vector<Token> tokens;
    std::vector<Comment> comments;
    scan(text, tokens, comments);
    int depth = 0;
    std::vector<bool> open;   // chaque accolade ouverte : compte-t-elle ? Celle de extern "C" { … } n'enferme rien
    const auto is = [&](std::size_t k, const char* what) { return k < tokens.size() && tokens[k].text == what; };
    for (std::size_t k = 0; k < tokens.size(); ++k) {
        const std::string& t = tokens[k].text;
        if (t == "{") {
            const bool real = !(k >= 2 && tokens[k - 1].text == "\"C\"" && tokens[k - 2].text == "extern");
            open.push_back(real);
            depth += real ? 1 : 0;
        } else if (t == "}" && !open.empty()) {
            depth -= open.back() ? 1 : 0;
            open.pop_back();
        } else if (depth == 0 && (t == "main" || t == "wmain" || t == "WinMain" || t == "wWinMain") && is(k + 1, "(") &&
                   !(k > 0 && (tokens[k - 1].text == "::" || tokens[k - 1].text == "." || tokens[k - 1].text == "->"))) {
            std::size_t close = k + 1;
            for (int nest = 0; close < tokens.size(); ++close) {
                if (is(close, "(")) ++nest;
                else if (is(close, ")") && --nest == 0) break;
            }
            // Une déclaration finit par « ; » ; une définition a son corps, ou ce qui le précède (noexcept, try, -> int).
            if (close + 1 < tokens.size() && !is(close + 1, ";") && !is(close + 1, ",") && !is(close + 1, ")")) {
                if (sure) *sure = !underCondition(text, tokens[k].line);
                return tokens[k].line;
            }
        }
    }
    return 0;
}

int symbolLine(const std::string& text, const std::string& symbol, bool definition)
{
    // Le dernier nom avant la parenthèse : « geo::aire(double) » et « int __cdecl aire(int) » donnent « aire ».
    std::string name = symbol.substr(0, symbol.find('('));
    while (!name.empty() && !identChar(name.back())) name.pop_back();
    std::size_t from = name.size();
    while (from > 0 && identChar(name[from - 1])) --from;
    name = name.substr(from);
    if (name.empty()) return 0;
    std::vector<Token> tokens;
    std::vector<Comment> comments;
    scan(text, tokens, comments);
    int first = 0;
    for (std::size_t k = 0; k + 1 < tokens.size(); ++k) {
        if (tokens[k].text != name || tokens[k + 1].text != "(") continue;
        if (first == 0) first = tokens[k].line;
        std::size_t before = k;   // ce qui précède le nom, ses espaces de noms compris
        while (before >= 2 && tokens[before - 1].text == "::") before -= tokens[before - 2].kind == Token::Ident ? 2u : 1u;
        const bool typed = before > 0 && ((tokens[before - 1].kind == Token::Ident && tokens[before - 1].text != "return" && tokens[before - 1].text != "else" &&
                                           tokens[before - 1].text != "do" && tokens[before - 1].text != "case") ||
                                          tokens[before - 1].text == ">");
        if (!definition) {
            if (!typed && before > 0) return tokens[k].line;   // sans type devant lui : un appel
            continue;
        }
        std::size_t close = k + 1;
        for (int nest = 0; close < tokens.size(); ++close) {
            if (tokens[close].text == "(") ++nest;
            else if (tokens[close].text == ")" && --nest == 0) break;
        }
        while (close + 1 < tokens.size() && (tokens[close + 1].text == "const" || tokens[close + 1].text == "noexcept" || tokens[close + 1].text == "override")) ++close;
        if (typed && close + 1 < tokens.size() && tokens[close + 1].text == "{") return tokens[k].line;
    }
    return first;
}

std::map<std::string, FunctionSeen> functionsSeen(const std::string& text, const std::set<std::string>& names)
{
    std::map<std::string, FunctionSeen> seen;
    if (std::none_of(names.begin(), names.end(), [&](const std::string& name) { return text.find(name) != std::string::npos; })) return seen;
    std::vector<Token> tokens;
    std::vector<Comment> comments;
    scan(text, tokens, comments);
    int depth = 0;
    std::vector<bool> open;    // chaque accolade ouverte : compte-t-elle ? Comme dans entryLine
    std::size_t start = 0;     // le premier mot de ce qui est en cours : « static void OnStart »
    const auto is = [&](std::size_t k, const char* what) { return k < tokens.size() && tokens[k].text == what; };
    for (std::size_t k = 0; k < tokens.size(); ++k) {
        const Token& t = tokens[k];
        if (t.text == "{") {
            const bool real = !(k >= 2 && is(k - 1, "\"C\"") && is(k - 2, "extern"));
            open.push_back(real);
            depth += real ? 1 : 0;
            start = k + 1;
        } else if (t.text == "}") {
            if (!open.empty()) {
                depth -= open.back() ? 1 : 0;
                open.pop_back();
            }
            start = k + 1;
        } else if (t.text == ";") {
            start = k + 1;
        } else if (t.kind == Token::Ident && names.count(t.text)) {
            const bool member = k > 0 && (is(k - 1, ".") || is(k - 1, "->") || is(k - 1, "::"));
            if (!is(k + 1, "(")) {
                if (!member && seen[t.text].named == 0) seen[t.text].named = t.line;
                continue;
            }
            std::size_t close = k + 1;
            for (int nest = 0; close < tokens.size(); ++close) {
                if (is(close, "(")) ++nest;
                else if (is(close, ")") && --nest == 0) break;
            }
            const std::size_t next = close + 1;
            // Une déclaration finit par « ; » ; une définition a son corps, ou ce qui le précède (noexcept, try, les paramètres du
            // vieux C). Dans un bloc, seul un corps en fait une : le reste est un appel.
            const bool outside = depth == 0 && !is(k - 1, "::");
            const bool body = depth == 0 ? next < tokens.size() && !is(next, ";") && !is(next, ",") && !is(next, ")")
                                         : is(next, "{") || ((is(next, "noexcept") || is(next, "const") || is(next, "override")) && is(next + 1, "{"));
            if (!body || is(k - 1, ".") || is(k - 1, "->")) continue;
            const bool own = std::any_of(tokens.begin() + static_cast<std::ptrdiff_t>(start), tokens.begin() + static_cast<std::ptrdiff_t>(k),
                                         [](const Token& before) { return before.text == "static"; });
            int& line = outside && !own ? seen[t.text].defined : seen[t.text].hidden;
            if (line == 0) line = t.line;
        }
    }
    return seen;
}

std::vector<std::string> codeIncludeDirs(const std::vector<CodeFile>& files)
{
    std::set<std::string> dirs;
    for (const CodeFile& f : files)
        if (f.kind == CodeKind::Header) dirs.insert(folderOf(f.name));
    dirs.erase(std::string());
    std::vector<std::string> out{std::string()};
    out.insert(out.end(), dirs.begin(), dirs.end());
    return out;
}

std::vector<CodeFile> loadCodeFiles(const fs::path& projectDir, std::vector<std::string>& warnings, std::vector<std::string>* folders, bool textual)
{
    std::vector<CodeFile> out;
    const fs::path dir = projectDir / kCodeDir;
    std::error_code ec;
    if (!fs::is_directory(dir, ec)) return out;
    // Le dossier et ses sous-dossiers. Un lien vers un dossier n'est pas suivi : il pourrait ramener au même endroit.
    std::vector<std::string> paths, dirs;
    bool more = false;
    const std::function<void(const fs::path&, const std::string&, int)> walk = [&](const fs::path& at, const std::string& prefix, int depth) {
        for (const auto& entry : fs::directory_iterator(at, ec)) {
            const std::string name = fromPath(entry.path().filename());
            std::error_code one;
            if (name.empty() || name[0] == '.') continue;
            if (entry.is_directory(one)) {
                if (depth >= kMaxCodeDepth || fs::is_symlink(entry.symlink_status(one))) continue;
                dirs.push_back(prefix + name);
                walk(entry.path(), prefix + name + "/", depth + 1);
            } else if (entry.is_regular_file(one) && codeKind(name, textual) != CodeKind::None) {
                if (paths.size() < kMaxCodeFiles) paths.push_back(prefix + name);
                else more = true;
            }
        }
    };
    walk(dir, std::string(), 0);
    if (more) warnings.push_back(std::string(kCodeDir) + "/ contient plus de " + std::to_string(kMaxCodeFiles) + " fichiers : les suivants sont ignorés");
    std::sort(paths.begin(), paths.end());
    std::sort(dirs.begin(), dirs.end());
    if (folders) *folders = dirs;
    const auto stem = [](const std::string& path) { return path.substr(0, path.rfind('.')); };
    std::map<std::string, std::string> owner;   // fonction → l'en-tête dont elle est un bloc
    std::set<std::string> cStems;
    for (const std::string& p : paths)
        if (codeKind(p, textual) == CodeKind::C) cStems.insert(stem(p));
    for (const std::string& p : paths) {
        CodeFile f;
        f.name = p;
        f.kind = codeKind(p, textual);
        // Un projet textuel n'a pas de blocs : de ses fichiers, on ne cherche que celui qui définit main.
        if (textual && !f.compiled()) {
            out.push_back(std::move(f));
            continue;
        }
        std::string text;
        if (!readFile(dir / toPath(p), text)) {
            warnings.push_back(std::string(kCodeDir) + "/" + f.name + " : lecture impossible");
        } else if (textual) {
            f.entry = entryLine(text, &f.entrySure);
        } else {
            if (startsWith(text, "\xEF\xBB\xBF")) text.erase(0, 3);
            for (const std::string& header : includedFiles(text))
                if (startsWith(header, "vi_") && endsWith(header, ".h")) f.viHeaders.push_back(header);
            if (f.kind == CodeKind::Header) {
                f.functions = readPrototypes(text, f.name);
                for (CodeFunction& fn : f.functions) {
                    if (!fn.ok) continue;
                    const auto known = owner.emplace(fn.name, f.name);
                    if (known.second) continue;
                    fn.ok = false;
                    fn.why = "déjà un bloc, d'après " + known.first->second;
                }
                if (cStems.count(stem(p)) && !f.functions.empty() && text.find("extern \"C\"") == std::string::npos)
                    warnings.push_back(std::string(kCodeDir) + "/" + f.name + " : cet en-tête accompagne un fichier C, mais ne porte pas « extern \"C\" » : "
                                       "l'édition de liens ne trouvera pas ses fonctions. Entourez ses déclarations de #ifdef __cplusplus, extern \"C\" {, #endif.");
            }
        }
        out.push_back(std::move(f));
    }
    return out;
}

Json codeBlocks(const std::vector<CodeFile>& files)
{
    Json doc = Json::object();
    doc.set("format", 1);
    doc.set("library", "code");
    Json cats = Json::array(), blocks = Json::array();
    for (const CodeFile& f : files)
        for (const CodeFunction& fn : f.functions)
            if (fn.ok) blocks.push(fn.block);
    if (blocks.size() > 0) cats.push(kCodeCategory);
    doc.set("categories", cats);
    doc.set("blocks", blocks);
    return doc;
}

Json codeFileJson(const CodeFile& file)
{
    Json j = Json::object();
    j.set("name", file.name);
    j.set("kind", kindName(file.kind));
    if (file.entry > 0) j.set("entry", file.entry);   // il définit main
    Json fns = Json::array();
    for (const CodeFunction& f : file.functions) {
        Json k = Json::object();
        k.set("name", f.name);
        k.set("text", f.text);
        k.set("line", f.line);
        if (f.ok) k.set("block", codeBlockId(f.name));
        else k.set("why", f.why);
        fns.push(k);
    }
    j.set("functions", fns);
    return j;
}

bool isCodeFolderName(const std::string& name, std::string* why)
{
    std::string reason;
    const std::vector<std::string> parts = split(name, '/');
    if (parts.size() > static_cast<std::size_t>(kMaxCodeDepth) || name.size() > 200) reason = "ces dossiers sont trop nombreux";
    for (const std::string& part : parts)
        if (reason.empty()) plainName(part, true, reason);
    if (reason.empty()) return true;
    if (why) *why = reason;
    return false;
}

bool isCodePath(const std::string& path)
{
    const std::vector<std::string> parts = split(path, '/');
    return path.size() <= 400 && parts.size() <= static_cast<std::size_t>(kMaxCodeDepth) + 1 &&
           std::all_of(parts.begin(), parts.end(), [](const std::string& part) { return isValidName(part); });
}

bool isCodeFileName(const std::string& path, std::string* why, bool textual)
{
    const auto fail = [&](const std::string& text) {
        if (why) *why = text;
        return false;
    };
    std::string reason;
    if (const std::string folder = folderOf(path); path.find('/') != std::string::npos && !isCodeFolderName(folder, &reason)) return fail(reason);
    const std::string name = lastPart(path);
    if (codeKind(name, textual) == CodeKind::None)
        return fail(textual ? "il faut une extension : .cpp, .c, .h, .hpp, ou celle d'un texte (.txt, .md, .json, .csv…)"
                        : "il faut une extension : .cpp, .c ou .h (ou .cc, .cxx, .hpp, .hxx)");
    if (!plainName(name, textual, reason)) return fail(reason);
    const std::string low = toLowerAscii(name);
    const std::string stem = low.substr(0, low.rfind('.'));
    if (!textual) {
        for (const char* p : {"vi_", "fl_", "face_"})
            if (startsWith(low, p)) return fail("les noms en « " + std::string(p) + " » sont ceux des fichiers que Filaire génère");
        if (stem == "main") return fail("« main » est le fichier du point d'entrée, que Filaire génère d'après le VI principal");
    }
    static const std::set<std::string> standard = {"assert", "complex", "ctype", "errno", "fcntl", "float", "io", "limits", "locale", "malloc", "math", "memory",
                                                   "process", "setjmp", "signal", "stdarg", "stdbool", "stddef", "stdint", "stdio", "stdlib", "string", "strings",
                                                   "time", "unistd", "wchar", "windows", "winsock2"};
    if (codeKind(name, textual) == CodeKind::Header && standard.count(stem)) return fail("« " + name + " » masquerait l'en-tête du même nom du C ou du système");
    return true;
}

std::string starterCodeFile(const std::string& path)
{
    const std::string name = lastPart(path);
    switch (codeKind(name)) {
        case CodeKind::Header:
            return "// " + name + " : chaque fonction déclarée ici devient un bloc du projet.\n"
                   "// Exemple :  double moyenne(const std::vector<double>& valeurs);\n"
                   "#pragma once\n\n";
        case CodeKind::C:
            return "/* " + name + " : compilé en C. Son en-tête entoure ses déclarations de extern \"C\", pour le C++ :\n\n"
                   "   #ifdef __cplusplus\n   extern \"C\" {\n   #endif\n"
                   "   int ma_fonction(int x);\n"
                   "   #ifdef __cplusplus\n   }\n   #endif\n*/\n";
        default:
            return "// " + name + " : compilé avec le projet. Pour appeler un VI d'ici : #include \"vi_Nom.h\".\n\n";
    }
}

bool isUtf8Text(const std::string& s)
{
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        if (c == 0) return false;
        const std::size_t n = c < 0x80 ? 1 : c >= 0xC2 && c < 0xE0 ? 2 : c >= 0xE0 && c < 0xF0 ? 3 : c >= 0xF0 && c < 0xF5 ? 4 : 0;
        if (n == 0 || i + n > s.size()) return false;
        std::uint32_t point = n == 1 ? c : c & (0xFFu >> (n + 1));
        for (std::size_t k = 1; k < n; ++k) {
            const unsigned char d = static_cast<unsigned char>(s[i + k]);
            if ((d & 0xC0) != 0x80) return false;
            point = (point << 6) | (d & 0x3Fu);
        }
        if ((n == 3 && point < 0x800) || (n == 4 && (point < 0x10000 || point > 0x10FFFF)) || (point >= 0xD800 && point < 0xE000)) return false;
        i += n;
    }
    return true;
}

std::string contentDigest(const std::string& content)
{
    std::uint64_t h = 1469598103934665603ull;
    for (const char c : content) h = (h ^ static_cast<unsigned char>(c)) * 1099511628211ull;
    char text[48];
    std::snprintf(text, sizeof text, "%016llx-%llu", static_cast<unsigned long long>(h), static_cast<unsigned long long>(content.size()));
    return text;
}

}  // namespace fl
