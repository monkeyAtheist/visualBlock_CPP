// formats.cpp — formats à la manière de printf et de scanf (0.24). Voir formats.h.
#include "formats.h"

namespace fl {

namespace {

bool isDigit(char c) { return c >= '0' && c <= '9'; }

bool oneOf(char c, const char* set)
{
    for (const char* p = set; *p; ++p)
        if (*p == c) return true;
    return false;
}

// Modificateurs de longueur, les plus longs d'abord.
const char* const kLengths[] = {"hh", "ll", "h", "l", "L", "z", "j", "t"};

}  // namespace

std::string unescapeFormat(const std::string& raw)
{
    std::string out;
    for (std::size_t i = 0; i < raw.size(); ++i) {
        const char c = raw[i];
        if (c != '\\' || i + 1 >= raw.size()) {
            out += c;
            continue;
        }
        const char n = raw[i + 1];
        const char mapped = n == 'n' ? '\n' : n == 't' ? '\t' : n == 'r' ? '\r' : n == '\\' ? '\\' : n == '"' ? '"' : '\0';
        if (mapped) {
            out += mapped;
            ++i;
        } else {
            out += c;
        }
    }
    return out;
}

bool parseFormat(const std::string& raw, bool scan, ParsedFormat& out, std::string& err)
{
    out = ParsedFormat();
    const std::string text = unescapeFormat(raw);
    for (std::size_t i = 0; i < text.size(); ++i) {
        if (text[i] != '%') {
            out.text += text[i];
            continue;
        }
        const std::size_t start = i++;
        if (i < text.size() && text[i] == '%') {
            out.text += "%%";
            continue;
        }
        FormatConv conv;
        std::string written = "%";
        std::string flags;
        bool precision = false;
        if (scan && i < text.size() && text[i] == '*') {
            conv.assign = false;
            written += '*';
            ++i;
        }
        if (!scan)
            while (i < text.size() && oneOf(text[i], "-+ #0")) flags += text[i++];
        written += flags;
        if (i < text.size() && text[i] == '*') {
            err = "une largeur « * » ne se donne pas par une entrée : écrivez-la dans le format (« %8d »)";
            return false;
        }
        while (i < text.size() && isDigit(text[i])) written += text[i++];
        if (!scan && i < text.size() && text[i] == '.') {
            precision = true;
            written += text[i++];
            if (i < text.size() && text[i] == '*') {
                err = "une précision « * » ne se donne pas par une entrée : écrivez-la dans le format (« %.2f »)";
                return false;
            }
            while (i < text.size() && isDigit(text[i])) written += text[i++];
        }
        for (const char* l : kLengths) {
            const std::string length(l);
            if (text.compare(i, length.size(), length) == 0) {
                i += length.size();
                break;
            }
        }
        if (i >= text.size()) {
            err = "le format se termine au milieu d'une conversion (« " + text.substr(start) + " »)";
            return false;
        }
        const char k = text[i];
        conv.letter = k;
        if (k == 'n' || k == 'p') {
            err = std::string("« %") + k + " » n'est pas permis ici";
            return false;
        }
        if (oneOf(k, "diuoxX")) {
            conv.type = Type::I32;
        } else if (oneOf(k, "fFeEgGaA")) {
            conv.type = Type::F64;
        } else if (k == 's' || (scan && (k == 'c' || k == '['))) {
            conv.type = Type::String;
        } else if (k == 'c') {
            conv.type = Type::I32;   // écrire : le code d'un caractère, écrit en UTF-8
        } else {
            err = "« " + text.substr(start, i - start + 1) + " » n'est pas une conversion connue (voir la description du bloc)";
            return false;
        }
        const std::string spec = text.substr(start, i - start + 1);
        if (!scan) {
            // Ce que le C laisse indéfini est refusé plutôt que laissé au hasard du compilateur.
            if (flags.find('#') != std::string::npos && oneOf(k, "diucs")) {
                err = "« " + spec + " » : le drapeau # ne vaut que pour %o, %x, %X et les flottants";
                return false;
            }
            if (flags.find('0') != std::string::npos && oneOf(k, "cs")) {
                err = "« " + spec + " » : le drapeau 0 ne vaut que pour les nombres";
                return false;
            }
            if (precision && k == 'c') {
                err = "« " + spec + " » : un caractère n'a pas de précision";
                return false;
            }
        }
        if (k == '[') {
            std::size_t j = i + 1;
            if (j < text.size() && text[j] == '^') ++j;
            if (j < text.size() && text[j] == ']') ++j;   // un ] juste après [ ou [^ fait partie du jeu
            while (j < text.size() && text[j] != ']') ++j;
            if (j >= text.size()) {
                err = "le jeu « " + text.substr(start) + " » n'est pas refermé par « ] »";
                return false;
            }
            written += text.substr(i, j - i + 1);
            i = j;
        } else {
            written += (!scan && k == 'c') ? 's' : k;   // %c s'écrit par flrt::char_of, en UTF-8
        }
        conv.spec = text.substr(start, i - start + 1);
        conv.written = written;
        out.text += written;
        out.convs.push_back(conv);
    }
    return true;
}

}  // namespace fl
