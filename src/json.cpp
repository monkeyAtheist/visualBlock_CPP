#include "json.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>

namespace fl {

namespace {

const Json kNull;

class Parser {
public:
    explicit Parser(const std::string& text) : s_(text) {}

    Json parseDocument()
    {
        // Saute un éventuel BOM UTF-8.
        if (s_.size() >= 3 && static_cast<unsigned char>(s_[0]) == 0xEF && static_cast<unsigned char>(s_[1]) == 0xBB &&
            static_cast<unsigned char>(s_[2]) == 0xBF)
            pos_ = 3;
        Json v = parseValue(0);
        skipWs();
        if (pos_ != s_.size()) fail("caractères inattendus après la fin du document");
        return v;
    }

private:
    [[noreturn]] void fail(const std::string& what) const
    {
        std::size_t line = 1, col = 1;
        for (std::size_t i = 0; i < pos_ && i < s_.size(); ++i) {
            if (s_[i] == '\n') {
                ++line;
                col = 1;
            } else {
                ++col;
            }
        }
        throw JsonError("JSON invalide (ligne " + std::to_string(line) + ", colonne " + std::to_string(col) + ") : " + what);
    }

    void skipWs()
    {
        while (pos_ < s_.size()) {
            const char c = s_[pos_];
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') ++pos_;
            else break;
        }
    }

    bool consume(const char* word)
    {
        std::size_t n = 0;
        while (word[n]) ++n;
        if (s_.compare(pos_, n, word) == 0) {
            pos_ += n;
            return true;
        }
        return false;
    }

    Json parseValue(int depth)
    {
        if (depth > 200) fail("imbrication trop profonde");
        skipWs();
        if (pos_ >= s_.size()) fail("fin de document inattendue");
        const char c = s_[pos_];
        if (c == '{') return parseObject(depth);
        if (c == '[') return parseArray(depth);
        if (c == '"') return Json(parseString());
        if (c == 't') {
            if (consume("true")) return Json(true);
            fail("valeur inconnue");
        }
        if (c == 'f') {
            if (consume("false")) return Json(false);
            fail("valeur inconnue");
        }
        if (c == 'n') {
            if (consume("null")) return Json();
            fail("valeur inconnue");
        }
        if (c == '-' || (c >= '0' && c <= '9')) return parseNumber();
        fail(std::string("caractère inattendu « ") + c + " »");
    }

    Json parseObject(int depth)
    {
        Json obj = Json::object();
        ++pos_;   // {
        skipWs();
        if (pos_ < s_.size() && s_[pos_] == '}') {
            ++pos_;
            return obj;
        }
        for (;;) {
            skipWs();
            if (pos_ >= s_.size() || s_[pos_] != '"') fail("nom de clé attendu");
            std::string key = parseString();
            skipWs();
            if (pos_ >= s_.size() || s_[pos_] != ':') fail("« : » attendu");
            ++pos_;
            obj.set(key, parseValue(depth + 1));
            skipWs();
            if (pos_ >= s_.size()) fail("objet non terminé");
            if (s_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (s_[pos_] == '}') {
                ++pos_;
                return obj;
            }
            fail("« , » ou « } » attendu");
        }
    }

    Json parseArray(int depth)
    {
        Json arr = Json::array();
        ++pos_;   // [
        skipWs();
        if (pos_ < s_.size() && s_[pos_] == ']') {
            ++pos_;
            return arr;
        }
        for (;;) {
            arr.push(parseValue(depth + 1));
            skipWs();
            if (pos_ >= s_.size()) fail("tableau non terminé");
            if (s_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (s_[pos_] == ']') {
                ++pos_;
                return arr;
            }
            fail("« , » ou « ] » attendu");
        }
    }

    Json parseNumber()
    {
        const std::size_t start = pos_;
        if (s_[pos_] == '-') ++pos_;
        while (pos_ < s_.size()) {
            const char c = s_[pos_];
            if ((c >= '0' && c <= '9') || c == '.' || c == 'e' || c == 'E' || c == '+' || c == '-') ++pos_;
            else break;
        }
        const std::string tok = s_.substr(start, pos_ - start);
        char* end = nullptr;
        const double v = std::strtod(tok.c_str(), &end);
        if (end == tok.c_str() || *end != '\0') {
            pos_ = start;
            fail("nombre invalide");
        }
        return Json(v);
    }

    unsigned parseHex4()
    {
        if (pos_ + 4 > s_.size()) fail("séquence \\u incomplète");
        unsigned v = 0;
        for (int i = 0; i < 4; ++i) {
            const char c = s_[pos_++];
            v <<= 4;
            if (c >= '0' && c <= '9') v |= static_cast<unsigned>(c - '0');
            else if (c >= 'a' && c <= 'f') v |= static_cast<unsigned>(c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') v |= static_cast<unsigned>(c - 'A' + 10);
            else fail("séquence \\u invalide");
        }
        return v;
    }

    static void appendUtf8(std::string& out, unsigned cp)
    {
        if (cp < 0x80) {
            out.push_back(static_cast<char>(cp));
        } else if (cp < 0x800) {
            out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else if (cp < 0x10000) {
            out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else {
            out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        }
    }

    std::string parseString()
    {
        std::string out;
        ++pos_;   // "
        for (;;) {
            if (pos_ >= s_.size()) fail("chaîne non terminée");
            const char c = s_[pos_++];
            if (c == '"') return out;
            if (static_cast<unsigned char>(c) < 0x20) fail("caractère de contrôle dans une chaîne");
            if (c != '\\') {
                out.push_back(c);
                continue;
            }
            if (pos_ >= s_.size()) fail("séquence d'échappement incomplète");
            const char e = s_[pos_++];
            switch (e) {
                case '"': out.push_back('"'); break;
                case '\\': out.push_back('\\'); break;
                case '/': out.push_back('/'); break;
                case 'b': out.push_back('\b'); break;
                case 'f': out.push_back('\f'); break;
                case 'n': out.push_back('\n'); break;
                case 'r': out.push_back('\r'); break;
                case 't': out.push_back('\t'); break;
                case 'u': {
                    unsigned cp = parseHex4();
                    if (cp >= 0xD800 && cp <= 0xDBFF) {
                        // Paire de substitution UTF-16.
                        if (pos_ + 1 < s_.size() && s_[pos_] == '\\' && s_[pos_ + 1] == 'u') {
                            pos_ += 2;
                            const unsigned lo = parseHex4();
                            if (lo >= 0xDC00 && lo <= 0xDFFF) cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                            else cp = 0xFFFD;
                        } else {
                            cp = 0xFFFD;
                        }
                    } else if (cp >= 0xDC00 && cp <= 0xDFFF) {
                        cp = 0xFFFD;
                    }
                    appendUtf8(out, cp);
                    break;
                }
                default: fail("séquence d'échappement inconnue");
            }
        }
    }

    const std::string& s_;
    std::size_t pos_ = 0;
};

}  // namespace

bool Json::asBool(bool def) const
{
    if (kind_ == Kind::Bool) return b_;
    if (kind_ == Kind::Number) return n_ != 0.0;
    if (kind_ == Kind::String) {
        if (s_ == "true") return true;
        if (s_ == "false") return false;
    }
    return def;
}

double Json::asNumber(double def) const
{
    if (kind_ == Kind::Number) return n_;
    if (kind_ == Kind::Bool) return b_ ? 1.0 : 0.0;
    if (kind_ == Kind::String) {
        char* end = nullptr;
        const double v = std::strtod(s_.c_str(), &end);
        if (end != s_.c_str() && *end == '\0') return v;
    }
    return def;
}

int Json::asInt(int def) const
{
    if (kind_ != Kind::Number && kind_ != Kind::Bool && kind_ != Kind::String) return def;
    const double v = asNumber(static_cast<double>(def));
    if (std::isnan(v)) return def;
    if (v >= 2147483647.0) return 2147483647;
    if (v <= -2147483648.0) return (-2147483647 - 1);
    return static_cast<int>(std::nearbyint(v));
}

std::string Json::asString(const std::string& def) const
{
    if (kind_ == Kind::String) return s_;
    if (kind_ == Kind::Number) return numberToString(n_);
    if (kind_ == Kind::Bool) return b_ ? "true" : "false";
    return def;
}

std::size_t Json::size() const
{
    if (kind_ == Kind::Array) return a_.size();
    if (kind_ == Kind::Object) return o_.size();
    return 0;
}

const Json& Json::at(std::size_t i) const
{
    if (kind_ != Kind::Array || i >= a_.size()) return kNull;
    return a_[i];
}

Json& Json::push(Json v)
{
    if (kind_ != Kind::Array) {
        *this = Json::array();
    }
    a_.push_back(std::move(v));
    return *this;
}

bool Json::has(const std::string& key) const
{
    if (kind_ != Kind::Object) return false;
    for (const Member& m : o_)
        if (m.first == key) return true;
    return false;
}

const Json& Json::operator[](const std::string& key) const
{
    if (kind_ == Kind::Object) {
        for (const Member& m : o_)
            if (m.first == key) return m.second;
    }
    return kNull;
}

Json& Json::set(const std::string& key, Json v)
{
    if (kind_ != Kind::Object) {
        *this = Json::object();
    }
    for (Member& m : o_) {
        if (m.first == key) {
            m.second = std::move(v);
            return *this;
        }
    }
    o_.emplace_back(key, std::move(v));
    return *this;
}

bool Json::remove(const std::string& key)
{
    if (kind_ != Kind::Object) return false;
    for (std::size_t i = 0; i < o_.size(); ++i) {
        if (o_[i].first == key) {
            o_.erase(o_.begin() + static_cast<std::ptrdiff_t>(i));
            return true;
        }
    }
    return false;
}

std::string Json::quote(const std::string& s)
{
    std::string out;
    out.reserve(s.size() + 2);
    out.push_back('"');
    for (const char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof buf, "\\u%04x", c);
                    out += buf;
                } else {
                    out.push_back(ch);
                }
        }
    }
    out.push_back('"');
    return out;
}

std::string Json::numberToString(double v)
{
    if (std::isnan(v) || std::isinf(v)) return "null";
    if (v == std::floor(v) && std::fabs(v) < 9007199254740992.0) {
        char buf[32];
        std::snprintf(buf, sizeof buf, "%lld", static_cast<long long>(v));
        return buf;
    }
    char buf[40];
    for (int prec = 15; prec <= 17; ++prec) {
        std::snprintf(buf, sizeof buf, "%.*g", prec, v);
        if (std::strtod(buf, nullptr) == v) break;
    }
    return buf;
}

void Json::dumpTo(std::string& out, int indent, int level) const
{
    const auto newline = [&](int lvl) {
        if (indent < 0) return;
        out.push_back('\n');
        out.append(static_cast<std::size_t>(indent * lvl), ' ');
    };
    switch (kind_) {
        case Kind::Null: out += "null"; break;
        case Kind::Bool: out += b_ ? "true" : "false"; break;
        case Kind::Number: out += numberToString(n_); break;
        case Kind::String: out += quote(s_); break;
        case Kind::Array: {
            if (a_.empty()) {
                out += "[]";
                break;
            }
            // Les tableaux de scalaires restent sur une ligne (extrémités de fils, listes courtes).
            bool flat = true;
            for (const Json& v : a_)
                if (v.isArray() || v.isObject()) flat = false;
            out.push_back('[');
            for (std::size_t i = 0; i < a_.size(); ++i) {
                if (i) out += (indent == -2 || (indent >= 0 && flat)) ? ", " : ",";
                if (!flat) newline(level + 1);
                a_[i].dumpTo(out, indent, level + 1);
            }
            if (!flat) newline(level);
            out.push_back(']');
            break;
        }
        case Kind::Object: {
            if (o_.empty()) {
                out += "{}";
                break;
            }
            out.push_back('{');
            for (std::size_t i = 0; i < o_.size(); ++i) {
                if (i) out += indent == -2 ? ", " : ",";
                newline(level + 1);
                out += quote(o_[i].first);
                out += indent != -1 ? ": " : ":";
                o_[i].second.dumpTo(out, indent, level + 1);
            }
            newline(level);
            out.push_back('}');
            break;
        }
    }
}

std::string Json::dump(int indent) const
{
    std::string out;
    dumpTo(out, indent, 0);
    if (indent >= 0) out.push_back('\n');
    return out;
}

std::string Json::dumpInline() const
{
    std::string out;
    dumpTo(out, -2, 0);
    return out;
}

Json Json::parse(const std::string& text)
{
    Parser p(text);
    return p.parseDocument();
}

}  // namespace fl
