// cdecl.cpp — lecture des déclarations C d'un en-tête (0.49). Voir cdecl.h.
//
// Trois étapes. Le découpage : le texte en lignes logiques (une barre oblique inverse en fin de ligne la prolonge),
// chacune en mots ; les commentaires en sont retirés, et gardés pour décrire la déclaration qui les suit. Le
// préprocesseur : les directives, et les macros développées dans le reste ; il rend une suite de mots, où un
// changement de #pragma pack laisse une marque. Puis les déclarations, lues sur cette suite.
//
// Le préprocesseur développe les macros comme le C le veut : chaque mot porte la liste des macros qui l'ont produit
// (son « ensemble caché ») et qu'il ne peut plus redévelopper ; le résultat d'une macro se relit avec ce qui le suit,
// si bien qu'une macro simple qui rend le nom d'une macro à paramètres l'appelle avec les parenthèses d'après.

#include "cdecl.h"

#include <algorithm>
#include <cstdlib>
#include <set>
#include <utility>

namespace fl::cdecl {

const Function* Header::function(const std::string& name) const
{
    for (const Function& f : functions)
        if (f.name == name) return &f;
    return nullptr;
}

namespace {

// --- Mots ------------------------------------------------------------------------------------------------------------

struct Tok {
    enum Kind { Id, Num, Str, Chr, Punct, Pack, End } t = End;
    std::string s;
    int line = 0;
    int file = 0;                    // −1 : les déclarations prédéfinies ; 0 : l'en-tête ; > 0 : un en-tête inclus
    bool space = false;              // précédé d'une espace (« #define F(x) » contre « #define F (x) »)
    std::vector<std::string> hide;   // les macros qui l'ont produit (voir l'en-tête du fichier)
};

bool isP(const Tok& t, const char* s) { return t.t == Tok::Punct && t.s == s; }
bool isI(const Tok& t, const char* s) { return t.t == Tok::Id && t.s == s; }

struct Comment {
    int start = 0;
    int end = 0;
    bool trailing = false;   // du code le précède sur sa première ligne
    std::string text;
};

struct Line {
    std::vector<Tok> toks;
    int line = 0;
};

bool identStart(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_' || c == '$'; }
bool identChar(char c) { return identStart(c) || (c >= '0' && c <= '9'); }
bool digit(char c) { return c >= '0' && c <= '9'; }

// Le texte d'un commentaire, sans ses marques ni ses « * » de début de ligne, sur une ligne.
std::string cleanComment(const std::string& raw)
{
    std::string out;
    std::size_t i = 0;
    while (i < raw.size()) {
        std::size_t e = raw.find('\n', i);
        if (e == std::string::npos) e = raw.size();
        std::string line = raw.substr(i, e - i);
        i = e + 1;
        std::size_t a = 0;
        while (a < line.size() && (line[a] == ' ' || line[a] == '\t' || line[a] == '*' || line[a] == '/' || line[a] == '!')) ++a;
        std::size_t b = line.size();
        while (b > a && (line[b - 1] == ' ' || line[b - 1] == '\t' || line[b - 1] == '*' || line[b - 1] == '/' || line[b - 1] == '\r')) --b;
        line = line.substr(a, b - a);
        // Les balises d'un commentaire de documentation (« <summary> », « </param> ») ; « @brief », « \\brief ».
        for (std::size_t lt = line.find('<'); lt != std::string::npos; lt = line.find('<', lt)) {
            const std::size_t gt = line.find('>', lt);
            const bool tag = gt != std::string::npos && gt - lt <= 40 && lt + 1 < line.size() &&
                             (line[lt + 1] == '/' || (line[lt + 1] >= 'a' && line[lt + 1] <= 'z') || (line[lt + 1] >= 'A' && line[lt + 1] <= 'Z'));
            if (tag) line.erase(lt, gt - lt + 1);
            else ++lt;
        }
        for (const char* cmd : {"@brief ", "\\brief ", "@details ", "\\details "})
            if (line.compare(0, std::char_traits<char>::length(cmd), cmd) == 0) line.erase(0, std::char_traits<char>::length(cmd));
        while (!line.empty() && line.front() == ' ') line.erase(0, 1);
        while (!line.empty() && line.back() == ' ') line.pop_back();
        if (line.empty()) continue;
        if (!out.empty()) out += ' ';
        out += line;
    }
    if (out.size() > 400) {
        std::size_t cut = 400;
        while (cut > 0 && (static_cast<unsigned char>(out[cut]) & 0xC0) == 0x80) --cut;
        out = out.substr(0, cut) + "…";
    }
    return out;
}

// Découpe un texte en lignes logiques de mots. comments reçoit ses commentaires ; plain, le texte de chaque ligne
// physique sans eux (pour redonner une déclaration telle qu'écrite).
void lex(const std::string& text, int file, std::vector<Line>& out, std::vector<Comment>& comments, std::vector<std::string>& plain)
{
    int lineNo = 1;
    Line cur;
    cur.line = 1;
    bool codeOnLine = false;   // un mot depuis le début de la ligne physique
    bool space = true;
    std::string plainLine;
    const auto endPhysical = [&]() {
        plain.push_back(plainLine);
        plainLine.clear();
        ++lineNo;
        codeOnLine = false;
    };
    const auto push = [&](Tok::Kind k, std::string s) {
        Tok t;
        t.t = k;
        t.s = std::move(s);
        t.line = lineNo;
        t.file = file;
        t.space = space;
        if (cur.toks.empty()) cur.line = lineNo;
        cur.toks.push_back(std::move(t));
        space = false;
        codeOnLine = true;
    };
    std::size_t i = 0;
    const std::size_t n = text.size();
    if (n >= 3 && text.compare(0, 3, "\xEF\xBB\xBF") == 0) i = 3;   // la marque d'ordre des octets d'un fichier UTF-8
    while (i < n) {
        const char c = text[i];
        if (c == '\\' && i + 1 < n && (text[i + 1] == '\n' || (text[i + 1] == '\r' && i + 2 < n && text[i + 2] == '\n'))) {
            i += text[i + 1] == '\r' ? 3 : 2;
            endPhysical();
            space = true;
            continue;
        }
        if (c == '\n') {
            ++i;
            if (!cur.toks.empty()) out.push_back(std::move(cur));
            cur = Line();
            endPhysical();
            space = true;
            continue;
        }
        if (c == ' ' || c == '\t' || c == '\r' || c == '\f' || c == '\v') {
            ++i;
            space = true;
            plainLine += ' ';
            continue;
        }
        if (c == '/' && i + 1 < n && text[i + 1] == '/') {
            std::size_t e = text.find('\n', i);
            if (e == std::string::npos) e = n;
            Comment cm;
            cm.start = cm.end = lineNo;
            cm.trailing = codeOnLine;
            cm.text = text.substr(i + 2, e - i - 2);
            // Des « // » sur des lignes qui se suivent font un seul commentaire.
            if (!cm.trailing && !comments.empty() && !comments.back().trailing && comments.back().end == lineNo - 1 &&
                comments.back().start <= comments.back().end) {
                comments.back().end = lineNo;
                comments.back().text += "\n" + cm.text;
            } else {
                comments.push_back(cm);
            }
            i = e;
            space = true;
            continue;
        }
        if (c == '/' && i + 1 < n && text[i + 1] == '*') {
            std::size_t e = text.find("*/", i + 2);
            if (e == std::string::npos) e = n;
            Comment cm;
            cm.start = lineNo;
            cm.trailing = codeOnLine;
            cm.text = text.substr(i + 2, e - i - 2);
            for (std::size_t k = i; k < e && k < n; ++k)
                if (text[k] == '\n') endPhysical();
            cm.end = lineNo;
            comments.push_back(cm);
            i = e == n ? n : e + 2;
            space = true;
            plainLine += ' ';
            continue;
        }
        const std::size_t from = i;
        if (identStart(c)) {
            while (i < n && identChar(text[i])) ++i;
            std::string word = text.substr(from, i - from);
            // Préfixes de chaînes et de caractères : L"…", u8"…", u'…'.
            if (i < n && (text[i] == '"' || text[i] == '\'') && (word == "L" || word == "u" || word == "U" || word == "u8")) {
                const char q = text[i];
                ++i;
                while (i < n && text[i] != q && text[i] != '\n') i += text[i] == '\\' ? 2 : 1;
                if (i < n && text[i] == q) ++i;
                push(q == '"' ? Tok::Str : Tok::Chr, text.substr(from, i - from));
            } else {
                push(Tok::Id, word);
            }
        } else if (digit(c) || (c == '.' && i + 1 < n && digit(text[i + 1]))) {
            ++i;
            while (i < n) {
                const char d = text[i];
                if (identChar(d) || d == '.') {
                    ++i;
                } else if ((d == '+' || d == '-') && (text[i - 1] == 'e' || text[i - 1] == 'E' || text[i - 1] == 'p' || text[i - 1] == 'P') &&
                           !(text[from] == '0' && from + 1 < n && (text[from + 1] == 'x' || text[from + 1] == 'X') && (text[i - 1] == 'e' || text[i - 1] == 'E'))) {
                    ++i;
                } else {
                    break;
                }
            }
            push(Tok::Num, text.substr(from, i - from));
        } else if (c == '"' || c == '\'') {
            ++i;
            while (i < n && text[i] != c && text[i] != '\n') i += text[i] == '\\' ? 2 : 1;
            if (i < n && text[i] == c) ++i;
            push(c == '"' ? Tok::Str : Tok::Chr, text.substr(from, std::min(i, n) - from));
        } else {
            static const char* const three[] = {"...", "<<=", ">>="};
            static const char* const two[] = {"->", "++", "--", "<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "##", "::", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^="};
            std::string p(1, c);
            for (const char* t : three)
                if (text.compare(i, 3, t) == 0) p = t;
            if (p.size() == 1)
                for (const char* t : two)
                    if (text.compare(i, 2, t) == 0) p = t;
            i += p.size();
            push(Tok::Punct, p);
        }
        plainLine += text.substr(from, i - from);
    }
    if (!cur.toks.empty()) out.push_back(std::move(cur));
    plain.push_back(plainLine);
}

// --- Expressions constantes --------------------------------------------------------------------------------------------

// Un littéral entier du C : décimal, hexadécimal, octal ou binaire, suffixes u, l, ll, i64… Faux pour un flottant.
bool parseInt(const std::string& s, long long& v)
{
    std::string t = s;
    while (!t.empty()) {
        const char c = t.back();
        if (c == 'u' || c == 'U' || c == 'l' || c == 'L') {
            t.pop_back();
            continue;
        }
        break;
    }
    for (const char* suffix : {"i64", "I64", "i32", "I32", "i16", "I16", "i8", "I8"}) {
        const std::string x = suffix;
        if (t.size() > x.size() && t.compare(t.size() - x.size(), x.size(), x) == 0) {
            t.erase(t.size() - x.size());
            if (!t.empty() && (t.back() == 'u' || t.back() == 'U')) t.pop_back();
            break;
        }
    }
    if (t.empty()) return false;
    int base = 10;
    std::size_t i = 0;
    if (t.size() > 2 && t[0] == '0' && (t[1] == 'x' || t[1] == 'X')) {
        base = 16;
        i = 2;
    } else if (t.size() > 2 && t[0] == '0' && (t[1] == 'b' || t[1] == 'B')) {
        base = 2;
        i = 2;
    } else if (t.size() > 1 && t[0] == '0') {
        base = 8;
        i = 1;
    }
    unsigned long long acc = 0;
    for (; i < t.size(); ++i) {
        const char c = t[i];
        if (c == '\'') continue;   // séparateur du C++14
        int d;
        if (c >= '0' && c <= '9') d = c - '0';
        else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
        else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
        else return false;
        if (d >= base) return false;
        acc = acc * static_cast<unsigned>(base) + static_cast<unsigned>(d);
    }
    v = static_cast<long long>(acc);
    return true;
}

bool parseFloat(const std::string& s, double& v)
{
    std::string t = s;
    while (!t.empty() && (t.back() == 'f' || t.back() == 'F' || t.back() == 'l' || t.back() == 'L')) t.pop_back();
    if (t.empty()) return false;
    char* end = nullptr;
    v = std::strtod(t.c_str(), &end);
    return end && *end == '\0';
}

// La valeur d'un littéral de caractère : 'a', '\n', '\x41', '\101'.
bool parseChar(const std::string& s, long long& v)
{
    std::size_t q = s.find('\'');
    if (q == std::string::npos || s.size() < q + 3) return false;
    const std::string body = s.substr(q + 1, s.size() - q - 2);
    if (body.empty()) return false;
    if (body[0] != '\\') {
        v = static_cast<unsigned char>(body[0]);
        return true;
    }
    if (body.size() < 2) return false;
    switch (body[1]) {
        case 'n': v = 10; return true;
        case 't': v = 9; return true;
        case 'r': v = 13; return true;
        case '0':
            if (body.size() == 2) {
                v = 0;
                return true;
            }
            break;
        case 'a': v = 7; return true;
        case 'b': v = 8; return true;
        case 'f': v = 12; return true;
        case 'v': v = 11; return true;
        case '\\': v = '\\'; return true;
        case '\'': v = '\''; return true;
        case '"': v = '"'; return true;
        case '?': v = '?'; return true;
        case 'x': {
            long long x = 0;
            if (!parseInt("0x" + body.substr(2), x)) return false;
            v = x;
            return true;
        }
        default: break;
    }
    long long o = 0;
    if (!parseInt("0" + body.substr(1), o)) return false;
    v = o;
    return true;
}

// Évalue une expression constante entière du C, sur des mots. ident(nom, valeur) rend la valeur d'un nom (une
// constante d'énumération) ; castable(rang) dit si « ( » ouvre une conversion de type, que l'on saute.
class Evaluator {
public:
    Evaluator(const std::vector<Tok>& toks, std::size_t from, std::size_t to, std::function<bool(const std::string&, long long&)> ident,
              std::function<std::size_t(std::size_t)> cast)
        : t_(toks), p_(from), end_(to), ident_(std::move(ident)), cast_(std::move(cast))
    {
    }

    bool run(long long& v, std::string& err)
    {
        try {
            v = ternary();
            if (p_ != end_) throw std::string("mot inattendu : « " + t_[p_].s + " »");
            return true;
        } catch (const std::string& e) {
            err = e;
            return false;
        }
    }

private:
    const Tok* peek() const { return p_ < end_ ? &t_[p_] : nullptr; }
    bool punct(const char* s) const { return p_ < end_ && isP(t_[p_], s); }

    long long ternary()
    {
        const long long c = binary(0);
        if (punct("?")) {
            ++p_;
            const long long a = ternary();
            if (!punct(":")) throw std::string("« : » attendu");
            ++p_;
            const long long b = ternary();
            return c ? a : b;
        }
        return c;
    }

    static int precedence(const std::string& op)
    {
        if (op == "||") return 1;
        if (op == "&&") return 2;
        if (op == "|") return 3;
        if (op == "^") return 4;
        if (op == "&") return 5;
        if (op == "==" || op == "!=") return 6;
        if (op == "<" || op == ">" || op == "<=" || op == ">=") return 7;
        if (op == "<<" || op == ">>") return 8;
        if (op == "+" || op == "-") return 9;
        if (op == "*" || op == "/" || op == "%") return 10;
        return -1;
    }

    long long binary(int min)
    {
        long long left = unary();
        for (;;) {
            const Tok* t = peek();
            if (!t || t->t != Tok::Punct) return left;
            const int prec = precedence(t->s);
            if (prec < 0 || prec < min) return left;
            const std::string op = t->s;
            ++p_;
            const long long right = binary(prec + 1);
            left = apply(op, left, right);
        }
    }

    static long long apply(const std::string& op, long long a, long long b)
    {
        const unsigned long long ua = static_cast<unsigned long long>(a), ub = static_cast<unsigned long long>(b);
        if (op == "||") return (a || b) ? 1 : 0;
        if (op == "&&") return (a && b) ? 1 : 0;
        if (op == "|") return static_cast<long long>(ua | ub);
        if (op == "^") return static_cast<long long>(ua ^ ub);
        if (op == "&") return static_cast<long long>(ua & ub);
        if (op == "==") return a == b;
        if (op == "!=") return a != b;
        if (op == "<") return a < b;
        if (op == ">") return a > b;
        if (op == "<=") return a <= b;
        if (op == ">=") return a >= b;
        if (op == "<<") return b >= 0 && b < 64 ? static_cast<long long>(ua << b) : 0;
        if (op == ">>") return b >= 0 && b < 64 ? a >> b : 0;
        if (op == "+") return static_cast<long long>(ua + ub);
        if (op == "-") return static_cast<long long>(ua - ub);
        if (op == "*") return static_cast<long long>(ua * ub);
        if (op == "/" || op == "%") {
            if (b == 0) throw std::string("division par zéro");
            return op == "/" ? a / b : a % b;
        }
        throw std::string("opérateur inconnu : « " + op + " »");
    }

    long long unary()
    {
        const Tok* t = peek();
        if (!t) throw std::string("expression incomplète");
        if (t->t == Tok::Punct) {
            if (t->s == "-") {
                ++p_;
                return static_cast<long long>(0ULL - static_cast<unsigned long long>(unary()));
            }
            if (t->s == "+") {
                ++p_;
                return unary();
            }
            if (t->s == "~") {
                ++p_;
                return static_cast<long long>(~static_cast<unsigned long long>(unary()));
            }
            if (t->s == "!") {
                ++p_;
                return unary() ? 0 : 1;
            }
            if (t->s == "(") {
                if (cast_) {
                    const std::size_t after = cast_(p_);
                    if (after > p_ && after <= end_) {
                        p_ = after;
                        return unary();
                    }
                }
                ++p_;
                const long long v = ternary();
                if (!punct(")")) throw std::string("« ) » attendue");
                ++p_;
                return v;
            }
        }
        return primary();
    }

    long long primary()
    {
        const Tok& t = t_[p_];
        ++p_;
        long long v = 0;
        if (t.t == Tok::Num) {
            if (parseInt(t.s, v)) return v;
            throw std::string("« " + t.s + " » n'est pas un entier");
        }
        if (t.t == Tok::Chr) {
            if (parseChar(t.s, v)) return v;
            throw std::string("caractère illisible : " + t.s);
        }
        if (t.t == Tok::Id) {
            if (t.s == "sizeof") throw std::string("sizeof n'est pas évalué");
            if (t.s == "true") return 1;
            if (t.s == "false") return 0;
            if (ident_ && ident_(t.s, v)) return v;
            throw std::string("« " + t.s + " » n'est pas une constante connue");
        }
        throw std::string("mot inattendu : « " + t.s + " »");
    }

    const std::vector<Tok>& t_;
    std::size_t p_;
    std::size_t end_;
    std::function<bool(const std::string&, long long&)> ident_;
    std::function<std::size_t(std::size_t)> cast_;
};

// --- Préprocesseur ---------------------------------------------------------------------------------------------------

struct Macro {
    bool function = false;
    std::vector<std::string> params;   // « __VA_ARGS__ » pour « ... »
    bool variadic = false;
    std::vector<Tok> body;
    int file = 0;
    int line = 0;
};

struct Cond {
    bool parentActive = true;
    bool active = true;
    bool done = false;
    bool sawElse = false;
    int line = 0;
};

// Les déclarations qu'un en-tête de DLL tient pour acquises : les types entiers de stdint.h, ceux de windows.h et
// ses macros. size_t, intptr_t et leurs semblables sont ajoutés à part, avec la taille d'une adresse.
const char* const kPrelude = R"(
#define _WIN32 1
#define WIN32 1
#define _MSC_VER 1930
#define __STDC__ 1
#define WINAPI __stdcall
#define CALLBACK __stdcall
#define APIENTRY __stdcall
#define APIPRIVATE __stdcall
#define PASCAL __stdcall
#define NTAPI __stdcall
#define STDAPICALLTYPE __stdcall
#define STDMETHODCALLTYPE __stdcall
#define WINAPIV __cdecl
#define CDECL __cdecl
#define CONST const
#define VOID void
#define IN
#define OUT
#define OPTIONAL
#define FAR
#define NEAR
#define far
#define near
#define _far
#define _near
#define __far
#define __near
#define EXTERN_C extern
#define DECLSPEC_IMPORT __declspec(dllimport)
#define DECLSPEC_EXPORT __declspec(dllexport)
#define WINBASEAPI DECLSPEC_IMPORT
#define WINUSERAPI DECLSPEC_IMPORT
#define WINADVAPI DECLSPEC_IMPORT
#define WINGDIAPI DECLSPEC_IMPORT
#define TRUE 1
#define FALSE 0
typedef signed char int8_t; typedef short int16_t; typedef int int32_t; typedef long long int64_t;
typedef unsigned char uint8_t; typedef unsigned short uint16_t; typedef unsigned int uint32_t; typedef unsigned long long uint64_t;
typedef int BOOL; typedef unsigned char BOOLEAN; typedef unsigned char BYTE; typedef char CHAR; typedef unsigned char UCHAR;
typedef wchar_t WCHAR; typedef short SHORT; typedef unsigned short USHORT; typedef unsigned short WORD; typedef int INT;
typedef unsigned int UINT; typedef long LONG; typedef unsigned long ULONG; typedef unsigned long DWORD;
typedef long long LONGLONG; typedef unsigned long long ULONGLONG; typedef unsigned long long DWORDLONG; typedef unsigned long long DWORD64;
typedef unsigned long long QWORD; typedef float FLOAT; typedef double DOUBLE;
typedef signed char INT8; typedef unsigned char UINT8; typedef short INT16; typedef unsigned short UINT16; typedef int INT32;
typedef unsigned int UINT32; typedef long long INT64; typedef unsigned long long UINT64; typedef int LONG32; typedef unsigned int ULONG32;
typedef unsigned int DWORD32; typedef long long LONG64; typedef unsigned long long ULONG64;
typedef intptr_t INT_PTR; typedef uintptr_t UINT_PTR; typedef intptr_t LONG_PTR; typedef uintptr_t ULONG_PTR; typedef uintptr_t DWORD_PTR;
typedef uintptr_t SIZE_T; typedef intptr_t SSIZE_T; typedef uintptr_t WPARAM; typedef intptr_t LPARAM; typedef intptr_t LRESULT;
typedef long HRESULT; typedef unsigned short ATOM; typedef unsigned long COLORREF; typedef unsigned long LCID; typedef unsigned short LANGID;
typedef char TCHAR; typedef unsigned char TBYTE; typedef uintptr_t SOCKET; typedef int HFILE;
typedef void* HANDLE; typedef void* PVOID; typedef void* LPVOID; typedef const void* LPCVOID; typedef void* HWND; typedef void* HINSTANCE;
typedef void* HMODULE; typedef void* HKEY; typedef void* HDC; typedef void* HGLOBAL; typedef void* HLOCAL; typedef void* HMENU; typedef void* HICON;
typedef void* HBRUSH; typedef void* HFONT; typedef void* HBITMAP; typedef void* HCURSOR; typedef void* HRGN; typedef void* HPEN; typedef void* HDEVINFO;
typedef char* LPSTR; typedef char* PSTR; typedef const char* LPCSTR; typedef const char* PCSTR; typedef char* LPTSTR; typedef const char* LPCTSTR;
typedef wchar_t* LPWSTR; typedef wchar_t* PWSTR; typedef const wchar_t* LPCWSTR; typedef const wchar_t* PCWSTR;
typedef BYTE* LPBYTE; typedef BYTE* PBYTE; typedef WORD* LPWORD; typedef WORD* PWORD; typedef DWORD* LPDWORD; typedef DWORD* PDWORD;
typedef LONG* LPLONG; typedef LONG* PLONG; typedef INT* LPINT; typedef INT* PINT; typedef BOOL* LPBOOL; typedef BOOL* PBOOL; typedef ULONG* PULONG;
typedef USHORT* PUSHORT; typedef UCHAR* PUCHAR; typedef CHAR* PCHAR; typedef SHORT* PSHORT; typedef UINT* PUINT; typedef UINT* LPUINT;
typedef FLOAT* PFLOAT; typedef HANDLE* PHANDLE; typedef HANDLE* LPHANDLE; typedef ULONGLONG* PULONGLONG; typedef LONGLONG* PLONGLONG;
typedef DWORD64* PDWORD64; typedef SIZE_T* PSIZE_T; typedef ULONG_PTR* PULONG_PTR; typedef DWORD_PTR* PDWORD_PTR;
)";

bool isSalName(const std::string& s)
{
    // Annotations SAL 2 : « _In_ », « _Out_writes_bytes_ »… (un nom réservé du C, « _ » puis une majuscule, fini par « _ ») ;
    // SAL 1 : « __in », « __out_ecount »…
    if (s.size() >= 3 && s[0] == '_' && s[1] >= 'A' && s[1] <= 'Z' && s.back() == '_') return true;
    static const char* const old[] = {"__in", "__out", "__inout", "__deref", "__reserved", "__callback", "__checkReturn", "__success", "__nullterminated",
                                      "__format_string", "__drv_", "__allowed", "__bcount", "__ecount", "__field_", "__typefix"};
    for (const char* o : old) {
        const std::string x = o;
        if (s == x || (s.compare(0, x.size(), x) == 0 && s.size() > x.size() && s[x.size()] == '_')) return true;
    }
    return false;
}

class Preprocessor {
public:
    Preprocessor(Header& h, const IncludeReader& reader) : h_(h), reader_(reader) {}

    std::map<std::string, Macro> macros;
    std::vector<Tok> out;
    std::vector<std::string> files{std::string()};                 // les noms des en-têtes : 0, l'en-tête lui-même
    std::map<int, std::vector<Comment>> comments;                  // par fichier
    std::map<int, std::vector<std::string>> plain;                 // par fichier : ses lignes sans commentaires

    void run(const std::string& text, int file)
    {
        std::vector<Line> lines;
        lex(text, file, lines, comments[file], plain[file]);
        for (Line& l : lines) {
            if (!l.toks.empty() && isP(l.toks[0], "#")) {
                flush();
                directive(l, file);
            } else if (active()) {
                for (Tok& t : l.toks) pending_.push_back(std::move(t));
            }
        }
        flush();
        if (file == 0 && !conds_.empty()) note(conds_.back().line, 0, "un #if, #ifdef ou #ifndef n'a pas de #endif", true);
    }

    // Développe les macros d'une suite de mots.
    std::vector<Tok> expand(std::vector<Tok> in, int depth = 0)
    {
        std::vector<Tok> result;
        std::vector<Tok> stack(in.rbegin(), in.rend());
        int guard = 0;
        while (!stack.empty()) {
            Tok t = std::move(stack.back());
            stack.pop_back();
            if (t.t != Tok::Id || ++guard > 200000 || depth > 40) {
                result.push_back(std::move(t));
                continue;
            }
            const auto it = macros.find(t.s);
            if (it == macros.end() || std::find(t.hide.begin(), t.hide.end(), t.s) != t.hide.end()) {
                result.push_back(std::move(t));
                continue;
            }
            const Macro& m = it->second;
            std::vector<std::string> hide = t.hide;
            hide.push_back(t.s);
            if (!m.function) {
                for (auto b = m.body.rbegin(); b != m.body.rend(); ++b) {
                    Tok r = *b;
                    r.line = t.line;
                    r.file = t.file;
                    r.hide.insert(r.hide.end(), hide.begin(), hide.end());
                    stack.push_back(std::move(r));
                }
                continue;
            }
            if (stack.empty() || !isP(stack.back(), "(")) {
                result.push_back(std::move(t));
                continue;
            }
            // Les arguments, jusqu'à la parenthèse fermante.
            std::vector<Tok> taken;
            taken.push_back(std::move(stack.back()));
            stack.pop_back();
            std::vector<std::vector<Tok>> args(1);
            int level = 0;
            bool closed = false;
            while (!stack.empty()) {
                Tok a = std::move(stack.back());
                stack.pop_back();
                taken.push_back(a);
                if (isP(a, "(")) {
                    ++level;
                } else if (isP(a, ")")) {
                    if (level == 0) {
                        closed = true;
                        break;
                    }
                    --level;
                } else if (isP(a, ",") && level == 0 && !(m.variadic && args.size() >= m.params.size())) {
                    args.emplace_back();
                    continue;
                }
                args.back().push_back(std::move(a));
            }
            if (!closed) {
                for (auto r = taken.rbegin(); r != taken.rend(); ++r) stack.push_back(*r);
                result.push_back(std::move(t));
                continue;
            }
            if (m.params.empty() && args.size() == 1 && args[0].empty()) args.clear();
            std::vector<Tok> repl = substitute(m, args, t, depth);
            for (auto r = repl.rbegin(); r != repl.rend(); ++r) {
                Tok x = *r;
                x.line = t.line;
                x.file = t.file;
                x.hide.insert(x.hide.end(), hide.begin(), hide.end());
                stack.push_back(std::move(x));
            }
        }
        return result;
    }

    // Évalue une condition de #if.
    bool condition(const std::vector<Tok>& toks, std::size_t from, int line, int file)
    {
        std::vector<Tok> e;
        for (std::size_t i = from; i < toks.size(); ++i) {
            if (isI(toks[i], "defined")) {
                std::string name;
                if (i + 1 < toks.size() && isP(toks[i + 1], "(") && i + 3 < toks.size() && isP(toks[i + 3], ")")) {
                    name = toks[i + 2].s;
                    i += 3;
                } else if (i + 1 < toks.size()) {
                    name = toks[i + 1].s;
                    i += 1;
                }
                Tok v;
                v.t = Tok::Num;
                v.s = macros.count(name) ? "1" : "0";
                v.line = line;
                e.push_back(v);
                continue;
            }
            e.push_back(toks[i]);
        }
        e = expand(e);
        for (Tok& t : e)
            if (t.t == Tok::Id && t.s != "true" && t.s != "false") {
                t.t = Tok::Num;
                t.s = "0";
            }
        long long v = 0;
        std::string err;
        Evaluator ev(e, 0, e.size(), nullptr, nullptr);
        if (!ev.run(v, err)) {
            note(line, file, "condition illisible (" + err + ") : tenue pour fausse", false);
            return false;
        }
        return v != 0;
    }

    void note(int line, int file, const std::string& message, bool error)
    {
        if (file < 0) return;
        if (h_.diagnostics.size() > 200) return;
        Diagnostic d;
        d.line = line;
        d.file = file > 0 && file < static_cast<int>(files.size()) ? files[static_cast<std::size_t>(file)] : std::string();
        d.message = message;
        d.error = error;
        h_.diagnostics.push_back(d);
    }

private:
    bool active() const { return conds_.empty() || conds_.back().active; }

    void flush()
    {
        if (pending_.empty()) return;
        std::vector<Tok> e = expand(std::move(pending_));
        pending_.clear();
        for (Tok& t : e) {
            t.hide.clear();
            out.push_back(std::move(t));
        }
    }

    void packMark(int line, int file)
    {
        Tok t;
        t.t = Tok::Pack;
        t.s = std::to_string(pack_);
        t.line = line;
        t.file = file;
        out.push_back(t);
    }

    void pragmaPack(const std::vector<Tok>& d, int line, int file)
    {
        // #pragma pack(n) | pack() | pack(push[, id][, n]) | pack(pop[, id | n])
        std::size_t i = 2;
        if (i >= d.size() || !isI(d[i], "pack")) return;
        ++i;
        std::vector<std::string> args;
        if (i < d.size() && isP(d[i], "(")) {
            for (++i; i < d.size() && !isP(d[i], ")"); ++i)
                if (!isP(d[i], ",")) args.push_back(d[i].s);
        }
        long long n = 0;
        if (args.empty()) {
            pack_ = 0;
        } else if (args[0] == "push") {
            packStack_.push_back(pack_);
            for (std::size_t k = 1; k < args.size(); ++k)
                if (parseInt(args[k], n)) pack_ = static_cast<int>(n);
        } else if (args[0] == "pop") {
            if (!packStack_.empty()) {
                pack_ = packStack_.back();
                packStack_.pop_back();
            }
            for (std::size_t k = 1; k < args.size(); ++k)
                if (parseInt(args[k], n)) pack_ = static_cast<int>(n);
        } else if (args[0] == "show") {
            return;
        } else if (parseInt(args[0], n)) {
            pack_ = static_cast<int>(n);
        }
        if (pack_ != 0 && pack_ != 1 && pack_ != 2 && pack_ != 4 && pack_ != 8 && pack_ != 16) {
            note(line, file, "#pragma pack(" + std::to_string(pack_) + ") : valeur inattendue, tenue pour 8", false);
            pack_ = 8;
        }
        packMark(line, file);
    }

    void directive(const Line& l, int file)
    {
        const std::vector<Tok>& d = l.toks;
        const int line = l.line;
        const std::string name = d.size() > 1 ? d[1].s : std::string();
        if (name == "if" || name == "ifdef" || name == "ifndef") {
            Cond c;
            c.line = line;
            c.parentActive = active();
            if (!c.parentActive) {
                c.active = false;
                c.done = true;
            } else if (name == "if") {
                c.active = condition(d, 2, line, file);
                c.done = c.active;
            } else {
                const bool def = d.size() > 2 && macros.count(d[2].s) > 0;
                c.active = name == "ifdef" ? def : !def;
                c.done = c.active;
            }
            conds_.push_back(c);
            return;
        }
        if (name == "elif" || name == "elifdef" || name == "elifndef") {
            if (conds_.empty()) return note(line, file, "#" + name + " sans #if", true);
            Cond& c = conds_.back();
            if (!c.parentActive || c.done) {
                c.active = false;
            } else {
                if (name == "elif") c.active = condition(d, 2, line, file);
                else c.active = (d.size() > 2 && macros.count(d[2].s) > 0) == (name == "elifdef");
                c.done = c.active;
            }
            return;
        }
        if (name == "else") {
            if (conds_.empty()) return note(line, file, "#else sans #if", true);
            Cond& c = conds_.back();
            c.active = c.parentActive && !c.done;
            c.done = true;
            c.sawElse = true;
            return;
        }
        if (name == "endif") {
            if (conds_.empty()) return note(line, file, "#endif sans #if", true);
            conds_.pop_back();
            return;
        }
        if (!active()) return;
        if (name == "define" && d.size() > 2 && d[2].t == Tok::Id) {
            Macro m;
            m.file = file;
            m.line = line;
            std::size_t i = 3;
            if (i < d.size() && isP(d[i], "(") && !d[i].space) {
                m.function = true;
                for (++i; i < d.size() && !isP(d[i], ")"); ++i) {
                    if (isP(d[i], ",")) continue;
                    if (isP(d[i], "...")) {
                        m.variadic = true;
                        m.params.push_back("__VA_ARGS__");
                    } else if (d[i].t == Tok::Id) {
                        if (i + 1 < d.size() && isP(d[i + 1], "...")) {   // « args... » (GNU)
                            m.variadic = true;
                            ++i;
                        }
                        m.params.push_back(d[i].s);
                    }
                }
                ++i;
            }
            for (; i < d.size(); ++i) m.body.push_back(d[i]);
            macros[d[2].s] = std::move(m);
            return;
        }
        if (name == "undef" && d.size() > 2) {
            macros.erase(d[2].s);
            return;
        }
        if (name == "pragma") {
            pragmaPack(d, line, file);
            return;
        }
        if (name == "include" || name == "include_next") {
            include(d, line, file);
            return;
        }
        if (name == "error") {
            std::string msg;
            for (std::size_t i = 2; i < d.size(); ++i) msg += (i > 2 ? " " : "") + d[i].s;
            note(line, file, "#error " + msg, true);
            return;
        }
        // #warning, #line, #ident, #import… : sans effet ici.
    }

    void include(const std::vector<Tok>& d, int line, int file)
    {
        std::string target;
        if (d.size() > 2 && d[2].t == Tok::Str) {
            target = d[2].s.substr(1, d[2].s.size() >= 2 ? d[2].s.size() - 2 : 0);
        } else if (d.size() > 2 && isP(d[2], "<")) {
            for (std::size_t i = 3; i < d.size() && !isP(d[i], ">"); ++i) target += d[i].s;
        }
        std::string base = target;
        const std::size_t slash = base.find_last_of("/\\");
        if (slash != std::string::npos) base = base.substr(slash + 1);
        std::string lower = base;
        for (char& c : lower) c = static_cast<char>(c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c);
        // Les en-têtes de Windows qui règlent l'alignement des structures.
        if (lower == "pshpack1.h" || lower == "pshpack2.h" || lower == "pshpack4.h" || lower == "pshpack8.h" || lower == "pshpack16.h") {
            packStack_.push_back(pack_);
            pack_ = std::atoi(lower.c_str() + 7);
            packMark(line, file);
            return;
        }
        if (lower == "poppack.h") {
            if (!packStack_.empty()) {
                pack_ = packStack_.back();
                packStack_.pop_back();
            }
            packMark(line, file);
            return;
        }
        if (!reader_ || target.empty() || depth_ > 8) return;
        if (std::find(included_.begin(), included_.end(), lower) != included_.end()) return;
        std::string text;
        if (!reader_(target, text)) return;
        included_.push_back(lower);
        files.push_back(target);
        const int index = static_cast<int>(files.size()) - 1;
        ++depth_;
        run(text, index);
        --depth_;
    }

    std::vector<Tok> substitute(const Macro& m, const std::vector<std::vector<Tok>>& args, const Tok& at, int depth)
    {
        const auto paramIndex = [&](const Tok& t) -> int {
            if (t.t != Tok::Id) return -1;
            for (std::size_t k = 0; k < m.params.size(); ++k)
                if (m.params[k] == t.s) return static_cast<int>(k);
            return -1;
        };
        const auto argOf = [&](int k) -> std::vector<Tok> {
            return k >= 0 && static_cast<std::size_t>(k) < args.size() ? args[static_cast<std::size_t>(k)] : std::vector<Tok>();
        };
        std::vector<Tok> res;
        const std::vector<Tok>& b = m.body;
        for (std::size_t i = 0; i < b.size(); ++i) {
            // « #param » : le texte de l'argument entre guillemets.
            if (isP(b[i], "#") && i + 1 < b.size() && paramIndex(b[i + 1]) >= 0) {
                std::string s;
                for (const Tok& a : argOf(paramIndex(b[i + 1]))) s += (s.empty() || !a.space ? "" : " ") + a.s;
                Tok t;
                t.t = Tok::Str;
                t.s = "\"" + s + "\"";
                t.line = at.line;
                res.push_back(t);
                ++i;
                continue;
            }
            const bool pasteNext = i + 1 < b.size() && isP(b[i + 1], "##");
            const bool pastePrev = i > 0 && isP(b[i - 1], "##");
            if (isP(b[i], "##")) continue;
            const int k = paramIndex(b[i]);
            std::vector<Tok> piece;
            if (k >= 0) piece = (pasteNext || pastePrev) ? argOf(k) : expand(argOf(k), depth + 1);
            else piece.push_back(b[i]);
            if (pastePrev && !res.empty() && !piece.empty()) {
                // Collage : le dernier mot d'avant et le premier d'ici ne font qu'un.
                Tok& left = res.back();
                left.s += piece.front().s;
                if (left.t != Tok::Id && left.t != Tok::Num) left.t = Tok::Punct;
                if (identStart(left.s[0])) left.t = Tok::Id;
                for (std::size_t q = 1; q < piece.size(); ++q) res.push_back(piece[q]);
                continue;
            }
            for (Tok& p : piece) res.push_back(p);
        }
        return res;
    }

    Header& h_;
    const IncludeReader& reader_;
    std::vector<Tok> pending_;
    std::vector<Cond> conds_;
    std::vector<int> packStack_;
    int pack_ = 0;
    int depth_ = 0;
    std::vector<std::string> included_;
};

// --- Types ---------------------------------------------------------------------------------------------------------

TypeRef make(Kind k, int bytes, bool isSigned, const std::string& spelling)
{
    auto t = std::make_shared<Type>();
    t->kind = k;
    t->bytes = bytes;
    t->isSigned = isSigned;
    t->spelling = spelling;
    return t;
}

TypeRef unknownType(const std::string& what)
{
    auto t = std::make_shared<Type>();
    t->kind = Kind::Unknown;
    t->unknown = what;
    return t;
}

TypeRef withConst(const TypeRef& t, bool c)
{
    if (!c || t->isConst) return t;
    auto x = std::make_shared<Type>(*t);
    x->isConst = true;
    return x;
}

TypeRef alias(const TypeRef& t, const std::string& name)
{
    auto x = std::make_shared<Type>(*t);
    x->names.insert(x->names.begin(), name);
    return x;
}

TypeRef pointerTo(const TypeRef& target, bool isConst)
{
    auto t = std::make_shared<Type>();
    t->kind = Kind::Pointer;
    t->bytes = 8;
    t->target = target;
    t->isConst = isConst;
    return t;
}

TypeRef arrayOf(const TypeRef& element, long long count)
{
    auto t = std::make_shared<Type>();
    t->kind = Kind::Array;
    t->target = element;
    t->count = count;
    return t;
}

// --- Déclarations ----------------------------------------------------------------------------------------------------

bool isBuiltinName(const std::string& s)
{
    static const std::set<std::string> words = {"void", "char", "short", "int", "long", "signed", "unsigned", "float", "double", "bool", "_Bool",
                                                "wchar_t", "__wchar_t", "__int8", "__int16", "__int32", "__int64", "__int128", "char16_t",
                                                "char32_t", "char8_t", "_Complex", "__signed", "__signed__", "const", "volatile"};
    return words.count(s) > 0;
}

// Une conversion de type « (DWORD) », « (unsigned char) » qui commence au rang q : le rang qui la suit, ou q si ce n'en est
// pas une.
std::size_t castEnd(const std::vector<Tok>& t, std::size_t q, const Header& h)
{
    if (q >= t.size() || !isP(t[q], "(")) return q;
    std::size_t r = q + 1;
    bool typed = false;
    while (r < t.size() && !isP(t[r], ")")) {
        const Tok& x = t[r];
        if (x.t == Tok::Id && (isBuiltinName(x.s) || h.typedefs.count(x.s) || x.s == "struct" || x.s == "enum")) typed = true;
        else if (!isP(x, "*")) return q;
        ++r;
    }
    return typed && r < t.size() ? r + 1 : q;
}

struct ParseError {
    int line;
    std::string message;
};

struct Spec {
    bool isTypedef = false;
    bool isConst = false;
    bool isInline = false;
    Call call = Call::Default;
    int nVoid = 0, nChar = 0, nShort = 0, nInt = 0, nLong = 0, nSigned = 0, nUnsigned = 0, nFloat = 0, nDouble = 0, nBool = 0, nWchar = 0;
    int nInt8 = 0, nInt16 = 0, nInt32 = 0, nInt64 = 0, nOther = 0;
    std::string other;          // un type que l'on ne sait pas passer : __int128, _Complex, char8_t…
    TypeRef named;              // un typedef, une struct, une enum
    std::string candidate;      // un nom inconnu, peut-être un type
    std::string sal, salArg;
    bool packed = false;        // __attribute__((packed))
    int builtins() const
    {
        return nVoid + nChar + nShort + nInt + nLong + nSigned + nUnsigned + nFloat + nDouble + nBool + nWchar + nInt8 + nInt16 + nInt32 + nInt64 + nOther;
    }
    bool any() const { return builtins() > 0 || named != nullptr; }
};

struct Pointer {
    bool isConst = false;
};

struct Suffix {
    bool isArray = false;
    long long count = -1;
    std::vector<Param> params;
    bool variadic = false;
};

struct Decl {
    std::vector<Pointer> ptrs;
    std::shared_ptr<Decl> inner;
    std::string name;
    int line = 0;
    std::vector<Suffix> suffixes;
    Call call = Call::Default;
};

class Parser {
public:
    Parser(Header& h, Preprocessor& pre) : h_(h), pre_(pre), t_(pre.out) { end_.t = Tok::End; }

    void run()
    {
        int externDepth = 0;
        while (!atEnd()) {
            const Tok& t = peek();
            if (isP(t, ";")) {
                next();
                continue;
            }
            if (isI(t, "extern") && peek(1).t == Tok::Str) {
                next();
                next();
                if (isP(peek(), "{")) {
                    next();
                    ++externDepth;
                }
                continue;
            }
            if (isP(t, "}")) {
                next();
                if (externDepth > 0) --externDepth;
                else note(t, "accolade fermante inattendue", false);
                continue;
            }
            if (t.t == Tok::Id && (t.s == "namespace" || t.s == "class" || t.s == "template" || t.s == "using" || t.s == "public" ||
                                   t.s == "private" || t.s == "protected")) {
                if (!cppNoted_) note(t, "du C++ (« " + t.s + " ») : ignoré, seules les déclarations C se lisent", false);
                cppNoted_ = true;
                skipDeclaration();
                continue;
            }
            const std::size_t before = p_;
            declaration();
            if (p_ == before) next();   // rien n'a été lu : le mot est sauté, pour avancer quoi qu'il arrive
        }
    }

    // La valeur d'une constante d'énumération déjà lue.
    bool enumerator(const std::string& name, long long& v) const
    {
        const auto it = enumerators_.find(name);
        if (it == enumerators_.end()) return false;
        v = it->second;
        return true;
    }

private:
    // Les mots, sans les marques de #pragma pack, qui règlent l'alignement courant au passage.
    void skipMarks()
    {
        while (p_ < t_.size() && t_[p_].t == Tok::Pack) {
            pack_ = std::atoi(t_[p_].s.c_str());
            ++p_;
        }
    }
    bool atEnd()
    {
        skipMarks();
        return p_ >= t_.size();
    }
    const Tok& peek(std::size_t k = 0)
    {
        skipMarks();
        std::size_t q = p_;
        for (std::size_t seen = 0; q < t_.size(); ++q) {
            if (t_[q].t == Tok::Pack) continue;
            if (seen == k) return t_[q];
            ++seen;
        }
        return end_;
    }
    const Tok& next()
    {
        skipMarks();
        if (p_ >= t_.size()) return end_;
        const Tok& t = t_[p_++];
        return t;
    }
    void expect(const char* p)
    {
        const Tok& t = peek();
        if (!isP(t, p)) throw ParseError{t.line ? t.line : lastLine(), std::string("« ") + p + " » attendu" + (t.t == Tok::End ? "" : " avant « " + t.s + " »")};
        next();
    }
    int lastLine() const { return t_.empty() ? 0 : t_.back().line; }

    void note(const Tok& at, const std::string& message, bool error) { pre_.note(at.line, at.file, message, error); }

    // Saute une déclaration : jusqu'au « ; » de même niveau, ou après un bloc entre accolades.
    void skipDeclaration()
    {
        int level = 0;
        while (!atEnd()) {
            const Tok& t = next();
            if (isP(t, "{") || isP(t, "(") || isP(t, "[")) {
                ++level;
            } else if (isP(t, "}") || isP(t, ")") || isP(t, "]")) {
                if (level == 0) return;
                --level;
                if (level == 0 && isP(t, "}")) {
                    if (isP(peek(), ";")) next();
                    return;
                }
            } else if (isP(t, ";") && level == 0) {
                return;
            }
        }
    }

    void skipBalanced()
    {
        // Le mot courant est « ( », « [ » ou « { » : jusqu'à sa fermeture.
        int level = 0;
        do {
            const Tok& t = next();
            if (isP(t, "(") || isP(t, "[") || isP(t, "{")) ++level;
            else if (isP(t, ")") || isP(t, "]") || isP(t, "}")) --level;
            if (t.t == Tok::End) return;
        } while (level > 0);
    }

    static bool isConvention(const std::string& s, Call& c)
    {
        if (s == "__cdecl" || s == "_cdecl" || s == "cdecl") c = Call::Cdecl;
        else if (s == "__stdcall" || s == "_stdcall" || s == "stdcall" || s == "__pascal" || s == "_pascal") c = Call::Stdcall;
        else if (s == "__fastcall" || s == "_fastcall") c = Call::Fastcall;
        else if (s == "__vectorcall") c = Call::Vectorcall;
        else if (s == "__thiscall") c = Call::Thiscall;
        else return false;
        return true;
    }

    static bool isQualifier(const std::string& s)
    {
        return s == "const" || s == "volatile" || s == "restrict" || s == "__restrict" || s == "__restrict__" || s == "__unaligned" || s == "__ptr32" ||
               s == "__ptr64" || s == "__sptr" || s == "__uptr" || s == "_Nonnull" || s == "_Nullable" || s == "_Null_unspecified" || s == "__const" ||
               s == "__volatile__" || s == "__volatile";
    }

    static bool isStorage(const std::string& s)
    {
        return s == "extern" || s == "static" || s == "inline" || s == "__inline" || s == "__inline__" || s == "__forceinline" || s == "register" ||
               s == "auto" || s == "thread_local" || s == "__thread" || s == "_Thread_local" || s == "constexpr" || s == "_Noreturn" ||
               s == "noreturn" || s == "__extension__" || s == "mutable" || s == "virtual" || s == "explicit" || s == "friend";
    }

    static bool isBuiltinWord(const std::string& s)
    {
        static const std::set<std::string> words = {"void", "char", "short", "int", "long", "signed", "unsigned", "float", "double", "bool", "_Bool",
                                                    "wchar_t", "__wchar_t", "__int8", "__int16", "__int32", "__int64", "__int128", "char16_t",
                                                    "char32_t", "char8_t", "_Complex", "__signed", "__signed__"};
        return words.count(s) > 0;
    }

    // Saute un attribut ; rend vrai s'il en a sauté un. Il note « packed » et les conventions qu'un __attribute__ donne.
    bool attribute(Spec* spec, Decl* decl)
    {
        const Tok& t = peek();
        if (t.t == Tok::Id && (t.s == "__declspec" || t.s == "__attribute__" || t.s == "__attribute" || t.s == "alignas" || t.s == "_Alignas" ||
                               t.s == "__asm__" || t.s == "__asm" || t.s == "asm" || t.s == "__pragma" || t.s == "_Pragma" ||
                               t.s == "__nonnull" || t.s == "__wur" || t.s == "__THROW" || t.s == "_Success_")) {
            const bool gnu = t.s == "__attribute__" || t.s == "__attribute";
            next();
            if (isP(peek(), "(")) {
                const std::size_t from = p_;
                skipBalanced();
                if (gnu) {
                    for (std::size_t q = from; q < p_; ++q) {
                        const std::string& w = t_[q].s;
                        if (t_[q].t != Tok::Id) continue;
                        if ((w == "packed" || w == "__packed__") && spec) spec->packed = true;
                        Call c;
                        if (isConvention(w, c) || isConvention("__" + w, c) || (w.size() > 4 && isConvention(w.substr(2, w.size() - 4), c))) {
                            if (spec) spec->call = c;
                            if (decl) decl->call = c;
                        }
                    }
                }
            }
            return true;
        }
        if (isP(t, "[") && isP(peek(1), "[")) {   // [[nodiscard]]
            skipBalanced();
            return true;
        }
        if (t.t == Tok::Id && isSalName(t.s)) {
            const std::string name = t.s;
            next();
            std::string arg;
            if (isP(peek(), "(")) {
                const std::size_t from = p_;
                skipBalanced();
                // Le premier argument, tel qu'écrit : « dwBytesToRead », « *pcbRead ».
                for (std::size_t q = from + 1; q + 1 < p_; ++q) {
                    if (isP(t_[q], ",")) break;
                    arg += t_[q].s;
                }
            }
            if (spec && spec->sal.empty()) {
                spec->sal = name;
                spec->salArg = arg;
            }
            return true;
        }
        return false;
    }

    // Les spécificateurs d'une déclaration : sa classe de stockage, ses qualificatifs, son type de base.
    void specifiers(Spec& s, bool inParams)
    {
        (void)inParams;
        for (;;) {
            if (attribute(&s, nullptr)) continue;
            const Tok& t = peek();
            if (t.t == Tok::Str) {   // extern "C", venu d'une macro
                next();
                continue;
            }
            if (t.t != Tok::Id) return;
            const std::string w = t.s;
            Call c;
            if (w == "typedef") {
                s.isTypedef = true;
                next();
                continue;
            }
            if (isStorage(w)) {
                if (w.find("inline") != std::string::npos) s.isInline = true;
                next();
                continue;
            }
            if (isQualifier(w)) {
                if (w == "const" || w == "__const") s.isConst = true;
                next();
                continue;
            }
            if (isConvention(w, c)) {
                s.call = c;
                next();
                continue;
            }
            if (isBuiltinWord(w)) {
                next();
                if (w == "void") ++s.nVoid;
                else if (w == "char") ++s.nChar;
                else if (w == "short") ++s.nShort;
                else if (w == "int") ++s.nInt;
                else if (w == "long") ++s.nLong;
                else if (w == "signed" || w == "__signed" || w == "__signed__") ++s.nSigned;
                else if (w == "unsigned") ++s.nUnsigned;
                else if (w == "float") ++s.nFloat;
                else if (w == "double") ++s.nDouble;
                else if (w == "bool" || w == "_Bool") ++s.nBool;
                else if (w == "wchar_t" || w == "__wchar_t") ++s.nWchar;
                else if (w == "__int8") ++s.nInt8;
                else if (w == "__int16") ++s.nInt16;
                else if (w == "__int32") ++s.nInt32;
                else if (w == "__int64") ++s.nInt64;
                else if (w == "char16_t") ++s.nShort, ++s.nUnsigned;
                else if (w == "char32_t") ++s.nInt, ++s.nUnsigned;
                else {
                    ++s.nOther;
                    s.other = w;
                }
                if (!s.candidate.empty()) {
                    dropped(s.candidate, t);
                    s.candidate.clear();
                }
                continue;
            }
            if (w == "struct" || w == "union" || w == "enum") {
                next();
                s.named = w == "enum" ? enumSpec() : recordSpec(w == "union");
                if (!s.candidate.empty()) {
                    dropped(s.candidate, t);
                    s.candidate.clear();
                }
                continue;
            }
            const auto td = h_.typedefs.find(w);
            if (td != h_.typedefs.end()) {
                if (s.any()) return;   // le nom de la déclaration (un typedef redéfini, par exemple)
                if (!s.candidate.empty()) {
                    dropped(s.candidate, t);
                    s.candidate.clear();
                }
                s.named = td->second;
                next();
                continue;
            }
            // Un nom inconnu : une macro qu'on ne connaît pas, le type d'un autre en-tête, ou le nom déclaré.
            const Tok& after = peek(1);
            const bool typeFollows = after.t == Tok::Id || isP(after, "*") || isP(after, "&");
            if (s.any()) {
                if (after.t == Tok::Id) {
                    // « int MACRO f(void) » : un nom suivi d'un autre nom n'est pas celui qu'on déclare.
                    dropped(w, t);
                    next();
                    continue;
                }
                return;
            }
            if (s.candidate.empty() || typeFollows) {
                if (!s.candidate.empty()) dropped(s.candidate, t);
                s.candidate = w;
                next();
                continue;
            }
            return;
        }
    }

    void dropped(const std::string& name, const Tok& at)
    {
        if (droppedNames_.insert(name).second) note(at, "« " + name + " » : nom inconnu, lu comme une macro sans effet", false);
    }

    TypeRef baseType(const Spec& s, const Tok& at)
    {
        TypeRef t;
        if (s.nOther > 0) {
            t = unknownType(s.other);
        } else if (s.builtins() > 0) {
            t = builtin(s, at);
        } else if (s.named) {
            t = s.named;
        } else if (!s.candidate.empty()) {
            t = unknownType(s.candidate);
        } else {
            throw ParseError{at.line, "type attendu" + (at.t == Tok::End ? std::string() : " avant « " + at.s + " »")};
        }
        return withConst(t, s.isConst);
    }

    TypeRef builtin(const Spec& s, const Tok& at)
    {
        const bool u = s.nUnsigned > 0;
        if (s.nVoid) return make(Kind::Void, 0, false, "void");
        if (s.nBool) return make(Kind::Bool, 1, false, "bool");
        if (s.nWchar) return make(Kind::WChar, 2, false, "wchar_t");
        if (s.nFloat) return make(Kind::Float, 4, true, "float");
        if (s.nDouble) {
            if (s.nLong) return unknownType("long double");
            return make(Kind::Float, 8, true, "double");
        }
        if (s.nInt8) return make(Kind::Int, 1, !u, u ? "unsigned char" : "signed char");
        if (s.nInt16) return make(Kind::Int, 2, !u, u ? "unsigned short" : "short");
        if (s.nInt32) return make(Kind::Int, 4, !u, u ? "unsigned int" : "int");
        if (s.nInt64) return make(Kind::Int, 8, !u, u ? "unsigned long long" : "long long");
        if (s.nChar) {
            if (u) return make(Kind::Int, 1, false, "unsigned char");
            if (s.nSigned) return make(Kind::Int, 1, true, "signed char");
            return make(Kind::Char, 1, true, "char");
        }
        if (s.nShort) return make(Kind::Int, 2, !u, u ? "unsigned short" : "short");
        if (s.nLong >= 2) return make(Kind::Int, 8, !u, u ? "unsigned long long" : "long long");
        if (s.nLong == 1) return make(Kind::Int, 4, !u, u ? "unsigned long" : "long");
        if (s.nInt || s.nSigned || s.nUnsigned) return make(Kind::Int, 4, !u, u ? "unsigned int" : "int");
        throw ParseError{at.line, "type illisible"};
    }

    int recordFor(const std::string& tag, bool isUnion)
    {
        if (!tag.empty())
            for (std::size_t i = 0; i < h_.records.size(); ++i)
                if (h_.records[i].tag == tag) return static_cast<int>(i);
        Record r;
        r.tag = tag;
        r.name = tag;
        r.isUnion = isUnion;
        h_.records.push_back(r);
        return static_cast<int>(h_.records.size()) - 1;
    }

    TypeRef recordSpec(bool isUnion)
    {
        Spec attrs;
        while (attribute(&attrs, nullptr)) {
        }
        std::string tag;
        const Tok& at = peek();
        if (peek().t == Tok::Id && !isP(peek(1), "::")) {
            tag = next().s;
        }
        while (attribute(&attrs, nullptr)) {
        }
        int index = recordFor(tag, isUnion);
        if (isP(peek(), "{")) {
            if (h_.records[static_cast<std::size_t>(index)].complete) {
                // Une deuxième définition (sous un autre #if, par exemple) : la première reste.
                skipBalanced();
            } else {
                next();
                Record& r0 = h_.records[static_cast<std::size_t>(index)];
                r0.line = at.line;
                r0.comment = commentBefore(at);
                std::vector<Field> fields;
                while (!isP(peek(), "}") && !atEnd()) member(fields);
                expect("}");
                Spec trailing;
                while (attribute(&trailing, nullptr)) {
                }
                Record& r = h_.records[static_cast<std::size_t>(index)];
                r.fields = std::move(fields);
                r.complete = true;
                r.isUnion = isUnion;
                r.pack = (attrs.packed || trailing.packed) ? 1 : pack_;
            }
        }
        auto t = std::make_shared<Type>();
        t->kind = Kind::Record;
        t->index = index;
        return t;
    }

    void member(std::vector<Field>& fields)
    {
        const Tok& at = peek();
        Spec s;
        specifiers(s, false);
        if (isP(peek(), ";")) {
            // Une struct ou une union sans nom de champ, imbriquée : ses champs sont ceux de la struct (C11).
            next();
            if (s.named && s.named->kind == Kind::Record) {
                Field f;
                f.type = s.named;
                f.line = at.line;
                fields.push_back(f);
            }
            return;
        }
        const TypeRef base = baseType(s, at);
        for (;;) {
            Decl d;
            declarator(d, false);
            Field f;
            f.name = innerName(d);
            f.type = apply(d, base, s.call);
            f.line = d.line ? d.line : at.line;
            if (isP(peek(), ":")) {
                next();
                long long bits = 0;
                const std::size_t from = p_;
                while (!atEnd() && !isP(peek(), ",") && !isP(peek(), ";")) next();
                std::string err;
                Evaluator ev(t_, from, p_, [this](const std::string& n, long long& v) { return enumerator(n, v); }, nullptr);
                f.bits = ev.run(bits, err) ? static_cast<int>(bits) : 1;
            }
            fields.push_back(f);
            if (isP(peek(), ",")) {
                next();
                continue;
            }
            break;
        }
        while (attribute(nullptr, nullptr)) {
        }
        expect(";");
    }

    TypeRef enumSpec()
    {
        if (isI(peek(), "class") || isI(peek(), "struct")) next();
        Spec attrs;
        while (attribute(&attrs, nullptr)) {
        }
        std::string tag;
        const Tok& at = peek();
        if (peek().t == Tok::Id) tag = next().s;
        int bytes = 4;
        bool isSigned = true;
        std::string spelling = "int";
        if (isP(peek(), ":")) {   // enum E : uint8_t (C++11, C23)
            next();
            Spec u;
            specifiers(u, false);
            const TypeRef ut = baseType(u, at);
            if (ut->kind == Kind::Int || ut->kind == Kind::Char) {
                bytes = ut->bytes;
                isSigned = ut->isSigned;
                spelling = ut->spelling;
            }
        }
        int index = -1;
        if (!tag.empty())
            for (std::size_t i = 0; i < h_.enums.size(); ++i)
                if (h_.enums[i].tag == tag) index = static_cast<int>(i);
        if (index < 0) {
            EnumDef e;
            e.tag = tag;
            e.name = tag;
            h_.enums.push_back(e);
            index = static_cast<int>(h_.enums.size()) - 1;
        }
        if (isP(peek(), "{")) {
            next();
            EnumDef& e = h_.enums[static_cast<std::size_t>(index)];
            const bool again = e.complete;
            e.line = at.line;
            e.comment = commentBefore(at);
            long long value = -1;
            std::vector<Enumerator> values;
            while (!isP(peek(), "}") && !atEnd()) {
                const Tok& name = next();
                if (name.t != Tok::Id) throw ParseError{name.line, "nom de constante attendu dans l'énumération"};
                while (attribute(nullptr, nullptr)) {
                }
                if (isP(peek(), "=")) {
                    next();
                    const std::size_t from = p_;
                    int level = 0;
                    while (!atEnd()) {
                        const Tok& x = peek();
                        if (level == 0 && (isP(x, ",") || isP(x, "}"))) break;
                        if (isP(x, "(")) ++level;
                        if (isP(x, ")")) --level;
                        next();
                    }
                    std::string err;
                    Evaluator ev(t_, from, p_, [this](const std::string& n, long long& v) { return enumerator(n, v); },
                                 [this](std::size_t q) { return castEnd(q); });
                    if (!ev.run(value, err)) {
                        note(name, "valeur de « " + name.s + " » illisible (" + err + ")", true);
                        value = value + 1;
                    }
                } else {
                    ++value;
                }
                values.push_back({name.s, value});
                enumerators_[name.s] = value;
                if (isP(peek(), ",")) next();
            }
            expect("}");
            if (!again) {
                EnumDef& e2 = h_.enums[static_cast<std::size_t>(index)];
                e2.values = std::move(values);
                e2.complete = true;
            }
        }
        auto t = std::make_shared<Type>();
        t->kind = Kind::Enum;
        t->index = index;
        t->bytes = bytes;
        t->isSigned = isSigned;
        t->spelling = spelling;
        return t;
    }

    std::size_t castEnd(std::size_t q) const { return cdecl::castEnd(t_, q, h_); }

    // Une parenthèse au rang courant ouvre-t-elle un déclarateur imbriqué (« (*f) », « (WINAPI *f) ») plutôt qu'une liste
    // de paramètres ?
    bool nestedDeclarator()
    {
        std::size_t k = 1;
        for (;;) {
            const Tok& x = peek(k);
            Call c;
            if (x.t == Tok::Id && (isConvention(x.s, c) || x.s == "__declspec" || x.s == "__attribute__" || isSalName(x.s))) {
                ++k;
                if (isP(peek(k), "(")) return false;   // trop compliqué : lu comme des paramètres
                continue;
            }
            if (isP(x, "*") || isP(x, "&") || isP(x, "^")) return true;
            if (isP(x, "(")) return true;
            if (x.t == Tok::Id && !isBuiltinWord(x.s) && !isQualifier(x.s) && !h_.typedefs.count(x.s) && x.s != "struct" && x.s != "union" &&
                x.s != "enum" && x.s != "void") {
                const Tok& y = peek(k + 1);
                if (isP(y, "*")) return true;              // « (MACRO *f) »
                return isP(y, ")") || isP(y, "[") || isP(y, "(");   // « (nom) »
            }
            return false;
        }
    }

    void declarator(Decl& d, bool abstract)
    {
        for (;;) {
            Spec junk;
            if (attribute(&junk, &d)) {
                if (junk.call != Call::Default) d.call = junk.call;
                continue;
            }
            const Tok& t = peek();
            Call c;
            if (t.t == Tok::Id && isConvention(t.s, c)) {
                d.call = c;
                next();
                continue;
            }
            if (isP(t, "*") || isP(t, "&") || isP(t, "^") || isP(t, "&&")) {
                next();
                Pointer ptr;
                for (;;) {
                    const Tok& q = peek();
                    if (q.t == Tok::Id && isQualifier(q.s)) {
                        if (q.s == "const" || q.s == "__const") ptr.isConst = true;
                        next();
                        continue;
                    }
                    if (q.t == Tok::Id && isConvention(q.s, c)) {
                        d.call = c;
                        next();
                        continue;
                    }
                    Spec j2;
                    if (attribute(&j2, &d)) continue;
                    break;
                }
                d.ptrs.push_back(ptr);
                continue;
            }
            // « void FAR *p » sans FAR défini, « int MACRO *p » : un nom inconnu suivi d'une étoile.
            if (t.t == Tok::Id && isP(peek(1), "*") && !h_.typedefs.count(t.s)) {
                dropped(t.s, t);
                next();
                continue;
            }
            break;
        }
        const Tok& t = peek();
        if (isP(t, "(") && nestedDeclarator()) {
            next();
            d.inner = std::make_shared<Decl>();
            declarator(*d.inner, abstract);
            expect(")");
        } else if (t.t == Tok::Id && !isBuiltinWord(t.s) && !isQualifier(t.s)) {
            d.name = t.s;
            d.line = t.line;
            next();
        } else if (!abstract) {
            throw ParseError{t.line ? t.line : lastLine(), "nom attendu" + (t.t == Tok::End ? std::string() : " avant « " + t.s + " »")};
        }
        for (;;) {
            if (isP(peek(), "[")) {
                next();
                Suffix s;
                s.isArray = true;
                if (!isP(peek(), "]")) {
                    const std::size_t from = p_;
                    int level = 0;
                    while (!atEnd() && !(level == 0 && isP(peek(), "]"))) {
                        if (isP(peek(), "[")) ++level;
                        if (isP(peek(), "]")) --level;
                        next();
                    }
                    std::string err;
                    Evaluator ev(t_, from, p_, [this](const std::string& n, long long& v) { return enumerator(n, v); },
                                 [this](std::size_t q) { return castEnd(q); });
                    long long n = 0;
                    if (ev.run(n, err) && n >= 0) s.count = n;
                    else throw ParseError{t_[from].line, "taille de tableau illisible (" + err + ")"};
                }
                expect("]");
                d.suffixes.push_back(s);
                continue;
            }
            if (isP(peek(), "(")) {
                next();
                Suffix s;
                params(s);
                d.suffixes.push_back(s);
                continue;
            }
            break;
        }
        for (;;) {
            Spec junk;
            if (!attribute(&junk, &d)) break;
        }
    }

    void params(Suffix& s)
    {
        // Après « ( ».
        if (isP(peek(), ")")) {
            next();
            return;
        }
        if (isI(peek(), "void") && isP(peek(1), ")")) {
            next();
            next();
            return;
        }
        for (;;) {
            if (isP(peek(), "...")) {
                next();
                s.variadic = true;
                expect(")");
                return;
            }
            const Tok& at = peek();
            Spec sp;
            specifiers(sp, true);
            const TypeRef base = baseType(sp, at);
            Decl d;
            declarator(d, true);
            Param p;
            p.name = innerName(d);   // « int (*rappel)(int) » : le nom est dans le déclarateur imbriqué
            p.type = apply(d, base, sp.call);
            p.sal = sp.sal;
            p.salArg = sp.salArg;
            if (p.type->kind == Kind::Array) {
                p.fromArray = true;
                p.type = pointerTo(p.type->target, false);
            } else if (p.type->kind == Kind::Function) {
                p.type = pointerTo(p.type, false);
            }
            if (isP(peek(), "=")) {   // valeur par défaut (C++)
                int level = 0;
                while (!atEnd() && !(level == 0 && (isP(peek(), ",") || isP(peek(), ")")))) {
                    if (isP(peek(), "(")) ++level;
                    if (isP(peek(), ")")) --level;
                    next();
                }
            }
            s.params.push_back(p);
            if (isP(peek(), ",")) {
                next();
                continue;
            }
            expect(")");
            return;
        }
    }

    static Call callOf(const Decl& d)
    {
        if (d.call != Call::Default) return d.call;
        return d.inner ? callOf(*d.inner) : Call::Default;
    }

    // Le type d'un déclarateur sur ce type de base.
    TypeRef apply(const Decl& d, TypeRef t, Call specCall)
    {
        for (const Pointer& p : d.ptrs) t = pointerTo(t, p.isConst);
        Call call = specCall != Call::Default ? specCall : callOf(d);
        for (auto s = d.suffixes.rbegin(); s != d.suffixes.rend(); ++s) {
            if (s->isArray) {
                t = arrayOf(t, s->count);
            } else {
                auto f = std::make_shared<Type>();
                f->kind = Kind::Function;
                f->target = t;
                f->params = s->params;
                f->variadic = s->variadic;
                f->call = call;
                t = f;
                call = Call::Default;
            }
        }
        if (d.inner) return apply(*d.inner, t, Call::Default);
        return t;
    }

    std::string commentBefore(const Tok& at)
    {
        auto it = pre_.comments.find(at.file);
        if (it == pre_.comments.end()) return std::string();
        for (const Comment& c : it->second)
            if (!c.trailing && (c.end == at.line - 1 || (c.end == at.line && c.start == at.line && false))) return cleanComment(c.text);
        return std::string();
    }

    std::string commentAfter(int file, int line)
    {
        auto it = pre_.comments.find(file);
        if (it == pre_.comments.end()) return std::string();
        for (const Comment& c : it->second)
            if (c.trailing && c.start == line) return cleanComment(c.text);
        return std::string();
    }

    std::string sourceText(int file, int from, int to)
    {
        auto it = pre_.plain.find(file);
        if (it == pre_.plain.end()) return std::string();
        std::string s;
        for (int l = from; l <= to && l >= 1 && l <= static_cast<int>(it->second.size()); ++l) s += it->second[static_cast<std::size_t>(l - 1)] + " ";
        std::string out;
        bool sp = false;
        for (const char c : s) {
            if (c == ' ' || c == '\t') {
                sp = !out.empty();
                continue;
            }
            if (sp) out += ' ';
            sp = false;
            out += c;
        }
        return out;
    }

    void declaration()
    {
        const Tok& first = peek();
        const int startLine = first.line;
        const int file = first.file;
        try {
            Spec s;
            specifiers(s, false);
            if (isP(peek(), ";")) {
                next();
                return;
            }
            const TypeRef base = baseType(s, peek());
            for (;;) {
                Decl d;
                declarator(d, false);
                const TypeRef ty = apply(d, base, s.call);
                if (d.name.empty() && !d.inner) throw ParseError{first.line, "nom attendu"};
                const std::string name = !d.name.empty() ? d.name : innerName(d);
                if (isP(peek(), "{")) {
                    skipBalanced();   // une fonction définie dans l'en-tête : ignorée
                    return;
                }
                if (isP(peek(), "=")) {
                    int level = 0;
                    while (!atEnd() && !(level == 0 && (isP(peek(), ",") || isP(peek(), ";")))) {
                        if (isP(peek(), "(") || isP(peek(), "{")) ++level;
                        if (isP(peek(), ")") || isP(peek(), "}")) --level;
                        next();
                    }
                }
                if (s.isTypedef) {
                    typedefName(name, ty);
                } else if (ty->kind == Kind::Function && !s.isInline) {
                    const Tok& endTok = peek();
                    const int endLine = isP(endTok, ";") ? endTok.line : startLine;
                    Function f;
                    f.name = name;
                    f.result = ty->target;
                    f.params = ty->params;
                    f.variadic = ty->variadic;
                    f.call = ty->call;
                    f.line = startLine;
                    f.file = file > 0 && file < static_cast<int>(pre_.files.size()) ? pre_.files[static_cast<std::size_t>(file)] : std::string();
                    f.comment = commentBefore(first);
                    if (f.comment.empty()) f.comment = commentAfter(file, endLine);
                    f.text = sourceText(file, startLine, endLine);
                    if (file >= 0 && !h_.function(name)) h_.functions.push_back(std::move(f));
                }
                if (isP(peek(), ",")) {
                    next();
                    continue;
                }
                expect(";");
                break;
            }
        } catch (const ParseError& e) {
            pre_.note(e.line, file, e.message + " : déclaration ignorée", true);
            // Reprise : jusqu'au « ; » de même niveau.
            int level = 0;
            while (!atEnd()) {
                const Tok& t = peek();
                if (isP(t, "{") || isP(t, "(") || isP(t, "[")) ++level;
                if (isP(t, "}") || isP(t, ")") || isP(t, "]")) {
                    if (level == 0 && isP(t, "}")) return;   // la fin d'un bloc extern "C" : la boucle principale la prend
                    if (level > 0) --level;
                }
                next();
                if (isP(t, ";") && level == 0) return;
            }
        }
    }

    static std::string innerName(const Decl& d)
    {
        if (!d.name.empty()) return d.name;
        return d.inner ? innerName(*d.inner) : std::string();
    }

    void typedefName(const std::string& name, const TypeRef& ty)
    {
        if (name.empty()) return;
        if (ty->kind == Kind::Record && ty->names.empty() && ty->index >= 0) {
            Record& r = h_.records[static_cast<std::size_t>(ty->index)];
            if (r.name.empty() || r.name == r.tag) r.name = name;
        }
        if (ty->kind == Kind::Enum && ty->names.empty() && ty->index >= 0) {
            EnumDef& e = h_.enums[static_cast<std::size_t>(ty->index)];
            if (e.name.empty() || e.name == e.tag) e.name = name;
        }
        h_.typedefs[name] = alias(ty, name);
    }

    Header& h_;
    Preprocessor& pre_;
    const std::vector<Tok>& t_;
    std::size_t p_ = 0;
    int pack_ = 0;
    Tok end_;
    std::map<std::string, long long> enumerators_;
    std::set<std::string> droppedNames_;
    bool cppNoted_ = false;
};

// Les macros simples de l'en-tête dont la valeur est une constante : un entier, un flottant, une chaîne.
void collectConstants(Header& h, Preprocessor& pre, const Parser& parser)
{
    for (const auto& entry : pre.macros) {
        const Macro& m = entry.second;
        if (m.function || m.file < 0 || m.body.empty()) continue;
        std::vector<Tok> e = pre.expand(m.body);
        if (e.empty()) continue;
        Constant c;
        c.name = entry.first;
        c.line = m.line;
        if (e.size() == 1 && e[0].t == Tok::Str) {
            c.of = Constant::Of::String;
            c.s = e[0].s.substr(1, e[0].s.size() >= 2 ? e[0].s.size() - 2 : 0);
            h.constants.push_back(c);
            continue;
        }
        double f = 0;
        long long dummy = 0;
        if (e.size() == 1 && e[0].t == Tok::Num && !parseInt(e[0].s, dummy) && parseFloat(e[0].s, f)) {
            c.of = Constant::Of::Float;
            c.f = f;
            h.constants.push_back(c);
            continue;
        }
        if (e.size() == 2 && isP(e[0], "-") && e[1].t == Tok::Num && !parseInt(e[1].s, dummy) && parseFloat(e[1].s, f)) {
            c.of = Constant::Of::Float;
            c.f = -f;
            h.constants.push_back(c);
            continue;
        }
        bool plausible = true;
        for (const Tok& t : e)
            if (t.t == Tok::Str || (t.t == Tok::Punct && (t.s == "{" || t.s == ";" || t.s == "["))) plausible = false;
        if (!plausible) continue;
        long long v = 0;
        std::string err;
        Evaluator ev(e, 0, e.size(), [&parser](const std::string& n, long long& x) { return parser.enumerator(n, x); },
                     [&e, &h](std::size_t q) { return castEnd(e, q, h); });
        if (ev.run(v, err)) {
            c.i = v;
            h.constants.push_back(c);
        }
    }
    std::sort(h.constants.begin(), h.constants.end(), [](const Constant& a, const Constant& b) { return a.line < b.line; });
}

}  // namespace

Header parseHeader(const std::string& text, const std::vector<std::string>& defines, const IncludeReader& reader, int bits)
{
    Header h;
    // Les types de la taille d'une adresse, que le code généré écrit sous leur nom.
    for (const char* name : {"size_t", "uintptr_t", "rsize_t"}) {
        auto t = std::make_shared<Type>();
        t->kind = Kind::Int;
        t->bytes = 8;
        t->isSigned = false;
        t->pointerSized = true;
        t->spelling = name == std::string("rsize_t") ? "size_t" : name;
        t->names = {name};
        h.typedefs[name] = t;
    }
    for (const char* name : {"ssize_t", "ptrdiff_t", "intptr_t"}) {
        auto t = std::make_shared<Type>();
        t->kind = Kind::Int;
        t->bytes = 8;
        t->isSigned = true;
        t->pointerSized = true;
        t->spelling = name == std::string("ssize_t") ? "ptrdiff_t" : name;
        t->names = {name};
        h.typedefs[name] = t;
    }
    Preprocessor pre(h, reader);
    pre.run(kPrelude, -1);
    pre.run(bits == 32 ? "#define _M_IX86 600\n" : "#define _WIN64 1\n#define _M_X64 100\n", -1);
    std::string defs;
    for (const std::string& d : defines) {
        const std::string t = d;
        const std::size_t eq = t.find('=');
        defs += "#define " + (eq == std::string::npos ? t + " 1" : t.substr(0, eq) + " " + t.substr(eq + 1)) + "\n";
    }
    if (!defs.empty()) pre.run(defs, -1);
    pre.run(text, 0);
    Parser parser(h, pre);
    parser.run();
    collectConstants(h, pre, parser);
    return h;
}

std::string typeText(const TypeRef& t, const Header& h, const std::string& name)
{
    if (!t) return name;
    const Type& x = *t;
    const std::string cq = x.isConst ? "const " : "";
    const auto join = [&](const std::string& base) { return name.empty() ? base : base + " " + name; };
    if (!x.names.empty()) return join(cq + x.names.front());
    switch (x.kind) {
        case Kind::Pointer: {
            const Type& to = *x.target;
            if (to.kind == Kind::Function) {
                std::string ps;
                for (std::size_t i = 0; i < to.params.size(); ++i) ps += (i ? ", " : "") + typeText(to.params[i].type, h);
                if (to.variadic) ps += to.params.empty() ? "..." : ", ...";
                return typeText(to.target, h) + " (*" + name + ")(" + ps + ")";
            }
            std::string inner = typeText(x.target, h);
            inner += "*";
            if (x.isConst) inner += " const";
            return join(inner);
        }
        case Kind::Array: {
            const std::string n = name + "[" + (x.count >= 0 ? std::to_string(x.count) : std::string()) + "]";
            return typeText(x.target, h, n);
        }
        case Kind::Record: {
            const Record& r = h.records[static_cast<std::size_t>(x.index)];
            const std::string base = !r.name.empty() ? r.name : (r.isUnion ? "union" : "struct") + std::string(" (sans nom)");
            return join(cq + (r.name == r.tag && !r.tag.empty() ? (r.isUnion ? "union " : "struct ") + r.tag : base));
        }
        case Kind::Enum: {
            const EnumDef& e = h.enums[static_cast<std::size_t>(x.index)];
            return join(cq + (e.name.empty() ? std::string("enum (sans nom)") : (e.name == e.tag ? "enum " + e.tag : e.name)));
        }
        case Kind::Function: return typeText(x.target, h) + " " + name + "(…)";
        case Kind::Unknown: return join(cq + x.unknown);
        default: return join(cq + x.spelling);
    }
}

}  // namespace fl::cdecl
