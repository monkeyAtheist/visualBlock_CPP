#include "codegen.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <initializer_list>
#include <limits>
#include <map>
#include <memory>
#include <set>

#include "dll.h"
#include "library.h"
#include "macros.h"
#include "resources.h"
#include "view.h"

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
    const bool byReference =
        (t.type == Type::String || t.type.isArray() || t.type == Type::Matrix || t.type == Type::Instrument || isReference(t.type) ||
         t.type.base == Base::Cluster || isObject(t.type) || t.type == Type::Image || t.type == Type::Sound || isDict(t.type)) &&
        !t.written;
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

// Les paramètres cachés d'un VI (0.55) : « const flrt::Appel& fl_appel » s'il a « Lieu de l'appel », puis « const char*
// fl_texte_<entrée> » pour chaque entrée dont « Texte de l'argument » lit le texte. Dans sa déclaration (definition faux), avec
// la valeur que prend l'appel d'un nœud de code : flrt::ici(), le fichier et la ligne de cet appel ; nullptr pour un texte.
std::vector<std::string> hiddenParams(const ViInterface& iface, bool definition)
{
    std::vector<std::string> out;
    if (iface.callSite) out.push_back(std::string("const flrt::Appel& fl_appel") + (definition ? "" : " = flrt::ici()"));
    for (const Terminal& t : iface.inputs)
        if (t.texted) out.push_back("const char* fl_texte_" + t.ident + (definition ? "" : " = nullptr"));
    return out;
}

// body : pour la définition, le corps de la fonction ; vide pour la déclaration de l'en-tête. Sous une
// forme variadique, l'entrée répétable passe dans la liste ou le paquet, qui viennent les derniers ; la
// sortie répétable aussi, sous la forme du C, ou quand elle est seule sous le modèle.
std::string signature(const ViInterface& iface, bool definition, const std::string& body = std::string(), const Variadic& vd = Variadic())
{
    // Un opérateur de la classe (0.46) : sa fonction rend sa sortie, et ne prend que son entrée.
    //   flrt::Ref<flt::Vecteur> operator+(const flrt::Ref<flt::Vecteur>& autre)
    if (!iface.op.empty()) {
        std::vector<std::string> params;
        std::string result = "void";
        for (const Terminal& t : iface.inputs)
            if (!t.inout) params.push_back(paramDecl(t, false, definition, definition && !namedInCode(body, t.ident)));
        for (const Terminal& t : iface.outputs)
            if (!t.inout) {
                result = cppType(t.type);
                break;
            }
        return result + " " + (definition ? "flt::" + iface.owner + "::" : std::string()) + iface.member + "(" + join(params, ", ") + ")" +
               (iface.isConst ? " const" : "");   // un opérateur constant (0.47)
    }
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
    // Les arguments cachés (0.55) : le lieu de l'appel, puis le texte des entrées que lit « Texte de l'argument ». La déclaration
    // leur donne une valeur, celle d'un appel venu d'un nœud de code. (Une forme variadique n'en a pas : l'analyse le refuse.)
    for (const std::string& hidden : hiddenParams(iface, definition)) params.push_back(hidden);
    if (list) params.push_back("int32_t " + vd.count + ", ...");
    if (pack && rin) params.push_back(std::string(definition && !namedInCode(body, vd.inPack) ? "[[maybe_unused]] " : "") + "const T&... " + vd.inPack);
    else if (pack && rout) params.push_back("T&... " + vd.outPack);
    // Un membre de classe (0.41) : une fonction membre, déclarée dans la classe, définie sous son nom complet. Un VI : le nom
    // que ses surcharges partagent (0.45), celui de son fichier s'il n'en a pas.
    const std::string name = iface.member.empty() ? (iface.callName.empty() ? iface.funcName : iface.callName)
                             : definition         ? "flt::" + iface.owner + "::" + iface.member
                                                  : iface.member;
    // Membres de classe (0.47) : une méthode de classe est « static » dans sa classe (pas dans sa définition) ; une méthode
    // constante, « const » dans les deux.
    return std::string(pack ? "template <typename... T>\n" : "") + (iface.isStatic && !definition ? "static " : "") + "void " + name + "(" +
           join(params, ", ") + ")" + (iface.isConst ? " const" : "");
}

// Type que va_arg lit pour un élément transmis par la liste variable du C : un booléen y arrive promu en int.
std::string promotedType(Type t)
{
    // Un entier plus étroit que int y arrive en int, un flottant simple en double (0.39).
    if (t == Type::Bool || (t.rank == 0 && isNarrowBase(t.base))) return "int";
    return t == Type::F32 ? "double" : cppType(t);
}

// Entier écrit dans sa base d'affichage, comme l'éditeur et le programme l'affichent : « 0x0FFF » (un
// nombre pair de chiffres hexadécimaux, deux au moins), « 0b0101_1010 » (des groupes de quatre
// chiffres binaires) ; un entier négatif, par son motif de 32 bits. En décimal si la base est vide.
// Depuis la 0.39, pour tout type d'entier : le motif a les bits du type (« bits », étendu à 64 bits selon le signe).
std::string basedIntText(Base type, unsigned long long bits, const std::string& base)
{
    if (base != "hex" && base != "bin") return integerText(type, bits);
    const unsigned long long radix = base == "hex" ? 16u : 2u;
    const int width = bitsOf(type);
    unsigned long long u = width >= 64 ? bits : bits & ((1ULL << width) - 1);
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

std::string basedIntText(int v, const std::string& base)
{
    return basedIntText(Base::I32, static_cast<unsigned long long>(static_cast<long long>(v)), base);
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

// Le nombre seul d'un entier d'un autre type que int32_t (0.39), tel qu'il s'écrit à droite d'une déclaration
// de ce type : « 200 », « 0x0F », « 18446744073709551615u », « (-9223372036854775807 - 1) ». Dans une base, un
// motif : le littéral, sans signe, peut ne pas tenir dans un type signé, où « wrapped » dit de le convertir.
std::string plainIntLiteral(Base type, unsigned long long bits, const std::string& base, bool* wrapped = nullptr)
{
    if (wrapped) *wrapped = false;
    const bool isSigned = isSignedBase(type);
    if (base == "hex" || base == "bin") {
        std::string text = basedIntText(type, bits, base);
        std::replace(text.begin(), text.end(), '_', '\'');
        const int width = bitsOf(type);
        const unsigned long long pattern = width >= 64 ? bits : bits & ((1ULL << width) - 1);
        const bool negative = isSigned && (pattern >> (width - 1)) != 0;
        if (negative && wrapped) *wrapped = true;
        // Un littéral sans suffixe prend le premier type qui le contient, signé d'abord : au-delà de 31 bits, « u ».
        return pattern > 0x7FFFFFFFull ? text + "u" : text;
    }
    if (isSigned) {
        const long long v = static_cast<long long>(bits);
        if (v == (-9223372036854775807LL - 1)) return "(-9223372036854775807 - 1)";
        return v < 0 ? "(" + std::to_string(v) + ")" : std::to_string(v);
    }
    return bits > 0x7FFFFFFFull ? std::to_string(bits) + "u" : std::to_string(bits);
}

// Le littéral C++ d'un entier d'un autre type que int32_t (0.39), d'un seul tenant, du type voulu où qu'il
// soit écrit : « uint8_t{200} », « int64_t{-5} », « 4000000000u » (uint32_t), « static_cast<int8_t>(0xFF) ».
std::string cppIntegerLiteral(Type t, const Json& v, const std::string& base)
{
    unsigned long long bits = 0;
    integerBits(t.base, v, bits);   // une valeur qui ne convient pas vaut 0 : l'analyse l'a dit
    bool wrapped = false;
    const std::string number = unparenthesized(plainIntLiteral(t.base, bits, base, &wrapped));
    if (wrapped) return "static_cast<" + cppType(t) + ">(" + number + ")";
    return cppType(t) + "{" + number + "}";
}

// De même là où le type est déjà dit, à droite d'une déclaration ou parmi les éléments d'un tableau :
// « uint8_t voie = 200; », « std::vector<uint8_t>{1, 2, 3} ».
std::string bareIntegerLiteral(Type t, const Json& v, const std::string& base)
{
    unsigned long long bits = 0;
    integerBits(t.base, v, bits);
    bool wrapped = false;
    const std::string number = unparenthesized(plainIntLiteral(t.base, bits, base, &wrapped));
    return wrapped ? "static_cast<" + cppType(t) + ">(" + number + ")" : number;
}

std::string unparenthesized(const std::string& expr);
std::string literal(const Json& v, Type t, const std::string& base = std::string());
std::string dictEntries(const Json& v, Type t);   // les entrées d'un dictionnaire (0.56), entre accolades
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
        else if (isIntegerBase(element.base) && element.base != Base::I32) items.push_back(bareIntegerLiteral(element, e, base));   // 0.39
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
        // Les autres nombres (0.39) : un entier sous son type, un flottant simple avec son « f ».
        case Base::I8:
        case Base::U8:
        case Base::I16:
        case Base::U16:
        case Base::U32:
        case Base::I64:
        case Base::U64: return cppIntegerLiteral(t, v, base);
        case Base::F32: return cppFloatLiteral(static_cast<float>(v.asNumber(0.0)));
        case Base::String: return "std::string(" + cppStringLiteral(v.asString()) + ")";
        case Base::Complex: {
            // Un complexe s'écrit [réel, imaginaire] ; un nombre seul est un réel.
            const double re = v.isArray() ? v.at(0).asNumber(0.0) : v.asNumber(0.0);
            const double im = v.isArray() && v.size() > 1 ? v.at(1).asNumber(0.0) : 0.0;
            return "flrt::Complex(" + unparenthesized(cppDoubleLiteral(re)) + ", " + unparenthesized(cppDoubleLiteral(im)) + ")";
        }
        // Une matrice s'écrit comme un tableau de tableaux, sous son type : flrt::Matrix{{1.0, 0.0}, {0.0, 1.0}} (0.19).
        case Base::Matrix: return "flrt::Matrix" + arrayItems(v, Type(Base::F64, 2), base);
        // Une session d'instrument (0.30) n'a pas de valeur écrite : elle part fermée.
        case Base::Instrument: return "flrt::InstrumentSession()";
        // Une file d'attente, un notificateur, un jeton d'arrêt (0.33) non plus : ils partent non créés.
        case Base::Queue:
        case Base::Notifier:
        case Base::Stop:
        case Base::Mutex:
        case Base::Semaphore:
        case Base::Barrier:
        case Base::RwLock:
        case Base::Counter:
        // Une liaison, une écoute, un socket UDP (0.35) : ils partent fermés.
        case Base::Link:
        case Base::Listener:
        case Base::Udp:
        // Une session web, un serveur HTTP, une requête reçue (0.36) : non créés. C'est aussi ce que vaut
        // l'entrée « session » d'une requête web laissée sans fil : la session ordinaire.
        case Base::WebSession:
        case Base::WebServer:
        case Base::WebRequest:
        // Une connexion SSH (0.37) : non créée.
        case Base::Ssh:
        // Une fenêtre (0.48) : aucune, tant qu'un bloc de la famille Système ne l'a pas trouvée.
        case Base::Window:
        // Une caméra, une vidéo (0.51) : aucune, tant qu'un bloc de la famille Vidéo ne l'a pas ouverte.
        case Base::Camera:
        case Base::Video:
        // Un appareil BLE (0.58) : aucun, tant que « Connecter un appareil BLE » ne l'a pas connecté.
        case Base::Ble: return cppType(t) + "()";
        // Un cluster (0.38) n'a pas de valeur écrite : il part des valeurs initiales de ses champs.
        case Base::Cluster: return cppType(t) + "{}";
        // Une énumération (0.39) : l'analyse a remplacé l'identifiant de sa valeur par son nom C++ (enumDefault).
        case Base::Enum: return v.isString() ? cppType(t) + "::" + v.asString() : cppType(t) + "{}";
        // Un objet (0.41) : aucun, tant que « Instancier » n'en a pas créé.
        case Base::Object:
        // Une image (0.50) n'a pas de valeur écrite : elle part vide. Un son (0.52) de même.
        case Base::Image:
        case Base::Sound: return cppType(t) + "()";
        // Un dictionnaire (0.56) : ses entrées, sous son type, que std::map range par clé :
        // « std::map<std::string, double>{{"I_repos", 0.18}, {"U_alim", 5.0}} » ; sans entrée, vide.
        case Base::Dict: return cppType(t) + dictEntries(v, t);
        default: break;
    }
    return "0";
}

std::string dictEntries(const Json& v, Type t)
{
    if (!v.isObject() || v.members().empty()) return "{}";
    const Type value = t.itemType();
    std::vector<std::string> entries;
    for (const auto& m : v.members()) {
        std::string key;
        if (t.key == Base::String) {
            key = cppStringLiteral(m.first);
        } else {
            unsigned long long bits = 0;
            dictKeyBits(t.key, m.first, bits);   // une clé qui ne convient pas vaut 0 : l'analyse l'a dit
            bool wrapped = false;
            key = unparenthesized(plainIntLiteral(t.key, bits, std::string(), &wrapped));
        }
        const Json& x = m.second;
        const std::string written = value == Type::String                                         ? cppStringLiteral(x.asString())
                                    : isIntegerBase(value.base) && value.base != Base::I32 ? bareIntegerLiteral(value, x, std::string())
                                                                                           : literal(x, value);
        entries.push_back("{" + key + ", " + unparenthesized(written) + "}");
    }
    return "{" + join(entries, ", ") + "}";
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
        case Base::F64:
        case Base::F32: return Json::numberToString(v.asNumber(0.0));
        case Base::I8:
        case Base::U8:
        case Base::I16:
        case Base::U16:
        case Base::U32:
        case Base::I64:
        case Base::U64: {
            unsigned long long bits = 0;
            integerBits(t.base, v, bits);
            return basedIntText(t.base, bits, base);
        }
        case Base::Complex: {
            const double re = v.isArray() ? v.at(0).asNumber(0.0) : v.asNumber(0.0);
            const double im = v.isArray() && v.size() > 1 ? v.at(1).asNumber(0.0) : 0.0;
            return Json::numberToString(re) + (std::signbit(im) ? "-" : "+") + Json::numberToString(std::fabs(im)) + "i";
        }
        case Base::Instrument: return "session fermée";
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
    // Une session fermée (0.30), une référence non créée (0.33), aucun objet (0.41), une image vide (0.50), un son vide (0.52).
    if (t == Type::Instrument || isReference(t) || isObject(t) || t == Type::Image || t == Type::Sound) return type + " " + ident + ";";
    if (t.base == Base::Cluster) return type + " " + ident + "{};";                  // un cluster (0.38) : les valeurs initiales de ses champs
    if (isDict(t)) {   // un dictionnaire (0.56) : ses entrées, s'il en a
        const std::string entries = dictEntries(def, t);
        return type + " " + ident + (entries == "{}" ? std::string() : entries) + ";";
    }
    // Un entier d'un autre type que int32_t (0.39) : son nombre seul, le type est déjà dit.
    if (isIntegerBase(t.base) && t.base != Base::I32) return type + " " + ident + " = " + bareIntegerLiteral(t, def, base) + ";";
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
    // Un objet d'une classe dérivée vers sa base, ou vers une interface qu'il implémente (0.44) : la même référence, vue par
    // la classe qu'attend l'entrée ; écrite, pour qu'un modèle de fonction ou un « ?: » la voient de ce type.
    if (isObject(from) && isObject(to)) return cppType(to) + "(" + unparenthesized(expr) + ")";
    if (to == Type::F64 && from == Type::I32) return "static_cast<double>(" + unparenthesized(expr) + ")";
    if (to == Type::I32 && from == Type::F64) return "flrt::to_i32(" + unparenthesized(expr) + ")";
    if (to == Type::Complex && from == Type::F64) return "flrt::Complex(" + unparenthesized(expr) + ")";
    if (to == Type::Complex && isRealBase(from.base)) return "flrt::Complex(static_cast<double>(" + unparenthesized(expr) + "))";
    // Entre deux nombres réels (0.39). D'un flottant vers un entier : arrondi et borné, par la bibliothèque
    // d'exécution ; tout le reste est une conversion du C++ : la valeur la plus proche vers un flottant, les bits
    // de poids faible vers un entier plus étroit. Une énumération donne sa valeur de la même façon.
    if (isRealBase(to.base) && (isRealBase(from.base) || from.base == Base::Enum)) {
        if (isIntegerBase(to.base) && isFloatBase(from.base))
            return (to == Type::I32 ? std::string("flrt::to_i32(") : "flrt::to<" + cppType(to) + ">(") + unparenthesized(expr) + ")";
        return "static_cast<" + cppType(to) + ">(" + unparenthesized(expr) + ")";
    }
    return expr;
}

bool isBraceGroup(const std::string& s);

// Un argument d'une fonction surchargée (0.45), du type exact de son paramètre : le C++ choisit la surcharge d'après lui.
// Un entier de 8 ou 16 bits ou un flottant simple calculés sur place, qu'un opérateur du C++ peut rendre en int ou en
// double, sont convertis ; un nom, un littéral déjà typé, ne le sont pas.   vi_Moyenne(static_cast<uint8_t>(a + b));
std::string exactArgument(const std::string& expr, Type t)
{
    if (t.rank != 0 || !(isNarrowBase(t.base) || t.base == Base::F32)) return expr;
    const std::string bare = unparenthesized(expr);
    const std::string type = cppType(t);
    if (isSimpleToken(bare) || (startsWith(bare, type) && isBraceGroup(bare.substr(type.size())))) return expr;
    return "static_cast<" + type + ">(" + bare + ")";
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

}  // namespace

// Le projet a-t-il des tâches (0.29) ? Alors chaque fichier généré définit FLRT_TASKS, qui fait compiler
// par fl_runtime.h les fils d'exécution (<thread>) et les verrous (<mutex>). Un projet sans tâche ne les
// inclut pas : sous MinGW, ils dépendent du modèle de fils avec lequel le compilateur a été construit. Tout
// le projet décide ensemble, comme pour FLRT_COMPLEX, pour que chaque fichier voie le même runtime.
bool usesTasks(const Project& project)
{
    for (const auto& kv : project.vis) {
        if (kv.second.hasTasks()) return true;
        // Une boucle For aux tours parallèles (0.34) a ses fils d'exécution elle aussi ; de même une liaison
        // qui reçoit ou émet en arrière-plan (0.35).
        bool threads = false;
        forEachNode(kv.second.diagram, [&](const Node& n) {
            threads = threads || isParallel(n) || n.type == "link.receive_to_queue" || n.type == "link.receive_to_notifier" ||
                      n.type == "link.send_from_queue" || n.type == "link.background_stop" || n.type == "link.background_wait";
        });
        if (threads) return true;
    }
    return false;
}

namespace {

// Le projet emploie-t-il des nombres complexes (0.17) ? Alors chaque fichier généré définit FLRT_COMPLEX,
// qui fait inclure <complex> et leurs fonctions par fl_runtime.h ; sinon, ils ne coûtent rien à la
// compilation. Tout le projet décide ensemble, pour que chaque fichier voie le même runtime.
bool usesComplex(const ProjectAnalysis& analysis)
{
    // Les valeurs d'un dictionnaire (0.56) comptent aussi.
    const auto complex = [](Type t) { return t.base == Base::Complex || (isDict(t) && t.item == Base::Complex); };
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

// Le projet emploie-t-il des dictionnaires (0.56) ? Alors chaque fichier généré définit FLRT_DICT, qui fait inclure <map> et
// les fonctions des dictionnaires par fl_runtime.h ; sinon, ils ne coûtent rien à la compilation, comme les complexes.
bool usesDicts(const ProjectAnalysis& analysis)
{
    const auto dict = [](Type t) { return isDict(t); };
    for (const auto& kv : analysis.globals)
        if (dict(kv.second.type)) return true;
    for (const TypeInfo& t : analysis.types)
        for (const FieldInfo& f : t.fields)
            if (dict(f.type)) return true;
    for (const auto& vk : analysis.vis) {
        const ViAnalysis& va = vk.second;
        for (const auto& v : va.vars)
            if (dict(v.second.type)) return true;
        for (const std::vector<Terminal>* side : {&va.iface.inputs, &va.iface.outputs})
            for (const Terminal& t : *side)
                if (dict(t.type)) return true;
        for (const auto& nk : va.nodes) {
            const NodeInfo& info = nk.second;
            if (dict(info.generic)) return true;
            for (const auto& o : info.out)
                if (dict(o.second)) return true;
            for (const auto& i : info.in)
                if (dict(i.second.type) || dict(i.second.sourceType)) return true;
            for (const auto& o : info.innerOut)
                if (dict(o.second)) return true;
        }
    }
    // Un VI générique (0.55) dont T est un dictionnaire dans l'une de ses instances.
    for (const auto& kv : analysis.instances)
        for (const ViInstance& instance : kv.second)
            if (dict(instance.param)) return true;
    return false;
}
const char* const kDictDefine = "#define FLRT_DICT   // dictionnaires : <map> et leurs fonctions, dans fl_runtime.h\n";
// Les tâches (0.29) : FLRT_TASKS fait compiler par fl_runtime.h les fils d'exécution et les verrous.
const char* const kTasksDefine = "#define FLRT_TASKS   // tâches : fils d'exécution et verrous, dans fl_runtime.h\n";
// Un en-tête qui n'inclut pas fl_runtime.h nomme le complexe comme lui (redire un alias est permis).
const char* const kComplexAlias = "\nnamespace flrt { using Complex = std::complex<double>; }\n";
// La matrice (0.19) : l'en-tête d'un VI la déclare seulement ; qui s'en sert inclut fl_algebra.h, après
// fl_runtime.h et FLRT_COMPLEX.
const char* const kMatrixDecl = "\nnamespace flrt { class Matrix; }\n";
// Les références (0.33) de même : l'en-tête d'un VI, ou celui des globales, les déclare seulement ; qui s'en
// sert inclut fl_sync.h (files d'attente, notificateurs) ou fl_runtime.h (jeton d'arrêt), après FLRT_TASKS.
const char* const kReferenceDecl =
    "\nnamespace flrt {\ntemplate <typename T> class Queue;\ntemplate <typename T> class Notifier;\nclass StopToken;\nclass Mutex;\nclass Semaphore;\nclass Barrier;\nclass RwLock;\nclass Counter;\n}  // namespace flrt\n";
// Les liaisons, les écoutes, les sockets UDP (0.35) : déclarés de même ; qui s'en sert inclut fl_link.h.
const char* const kLinkDecl = "\nnamespace flrt {\nclass Link;\nclass Listener;\nclass Udp;\nclass Ssh;\n}  // namespace flrt\n";
// Les sessions web, les serveurs HTTP, les requêtes reçues (0.36) : de même ; qui s'en sert inclut fl_web.h
// ou fl_serve.h.
const char* const kWebDecl = "\nnamespace flrt {\nclass WebSession;\nclass WebServer;\nclass WebRequest;\n}  // namespace flrt\n";
// Les fenêtres (0.48) : de même ; qui s'en sert inclut fl_system.h.
const char* const kSystemDecl = "\nnamespace flrt {\nclass Window;\n}  // namespace flrt\n";
// Les images (0.50) : de même ; qui s'en sert inclut fl_image.h.
const char* const kImageDecl = "\nnamespace flrt { class Image; }\n";
// Les caméras et les vidéos (0.51) : de même ; qui s'en sert inclut fl_video.h.
const char* const kVideoDecl = "\nnamespace flrt {\nclass Camera;\nclass Video;\n}  // namespace flrt\n";
// Les sons (0.52) : de même ; qui s'en sert inclut fl_sound.h.
const char* const kSoundDecl = "\nnamespace flrt { class Sound; }\n";
// Les appareils BLE (0.58) : de même ; qui s'en sert inclut fl_bluetooth.h.
const char* const kBleDecl = "\nnamespace flrt { class BleDevice; }\n";
// Le lieu d'un appel (0.55), argument caché d'un VI qui a « Lieu de l'appel » : défini dans l'en-tête du VI, que son appelant
// inclut, à l'identique de fl_runtime.h, sous la même garde. flrt::ici(), la valeur que prend l'appel d'un nœud de code : le
// fichier et la ligne de cet appel, que le compilateur donne en valeur par défaut (__builtin_FILE), s'il sait le faire.
const char* const kAppelDecl =
    "\n// Le lieu d'un appel de VI : le VI et le bloc qui appellent, le fichier et la ligne du code de l'appel.\n"
    "#ifndef FLRT_APPEL\n#define FLRT_APPEL\nnamespace flrt {\n"
    "struct Appel {\n    const char* vi;\n    const char* bloc;\n    const char* fichier;\n    int ligne;\n};\n"
    "#if defined(__clang__) || defined(__GNUC__) || (defined(_MSC_VER) && _MSC_VER >= 1929)\n"
    "inline Appel ici(const char* fichier = __builtin_FILE(), int ligne = __builtin_LINE())\n#else\n"
    "inline Appel ici(const char* fichier = \"\", int ligne = 0)\n#endif\n{\n    return Appel{\"\", \"\", fichier, ligne};\n}\n"
    "}  // namespace flrt\n#endif\n";

// Un type, ou ce qu'emploie un nœud analysé, fait-il appel à cette base : aux matrices, aux sessions
// d'instrument (0.30) ?
bool usesBase(const ViAnalysis& va, Base base)
{
    // Les valeurs d'un dictionnaire (0.56) comptent aussi : une matrice par clé.
    const auto matrix = [base](Type t) { return t.base == base || (isDict(t) && t.item == base); };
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

// Le VI manie-t-il une valeur que needs reconnaît : une image (0.50), un son (0.52), ou une file, un notificateur de
// celles-ci ? Son code inclut alors fl_image.h, fl_sound.h.
bool usesValue(const ViAnalysis& va, bool (*needs)(Type))
{
    for (const auto& v : va.vars)
        if (needs(v.second.type)) return true;
    for (const Terminal& t : va.iface.inputs)
        if (needs(t.type)) return true;
    for (const Terminal& t : va.iface.outputs)
        if (needs(t.type)) return true;
    for (const auto& nk : va.nodes) {
        const NodeInfo& info = nk.second;
        for (const auto& o : info.out)
            if (needs(o.second)) return true;
        // L'image facultative d'un bloc (« optional ») ne compte que câblée : une popup sans image n'amène pas les codecs.
        for (const auto& i : info.in)
            if ((needs(i.second.type) && (i.second.connected || info.kind != NodeKind::Block)) || needs(i.second.sourceType)) return true;
        for (const auto& o : info.innerOut)
            if (needs(o.second)) return true;
    }
    return false;
}

// Le VI manie-t-il une valeur d'un type nommé du projet (0.38) : un cluster, un tableau ou une file de clusters ?
// Son code inclut alors fl_types.h.
bool usesNamed(const ViAnalysis& va)
{
    for (const auto& v : va.vars)
        if (isNamed(v.second.type)) return true;
    for (const Terminal& t : va.iface.inputs)
        if (isNamed(t.type)) return true;
    for (const Terminal& t : va.iface.outputs)
        if (isNamed(t.type)) return true;
    for (const auto& nk : va.nodes) {
        const NodeInfo& info = nk.second;
        // Un nœud d'une classe (0.47) : « Propriétés de la classe » ou une méthode de classe nomment la classe sans objet.
        if (info.node && (info.node->type == kNodeObjProp || info.node->type == kNodeInvoke || info.node->type == kNodeNew)) return true;
        for (const auto& o : info.out)
            if (isNamed(o.second)) return true;
        for (const auto& i : info.in)
            if (isNamed(i.second.type) || isNamed(i.second.sourceType)) return true;
        for (const auto& o : info.innerOut)
            if (isNamed(o.second)) return true;
        for (const PinDef& p : info.inputs)
            if (isNamed(p.type)) return true;
        for (const PinDef& p : info.outputs)
            if (isNamed(p.type)) return true;
    }
    return false;
}

// Le projet emploie-t-il des jetons d'arrêt (0.33) ? Alors ses boucles While et cadencées s'arrêtent aussi
// quand la tâche qui les exécute est priée de s'arrêter : un sous-VI peut être appelé depuis une telle tâche.
// Sans jeton, rien ne change au code généré.
bool usesStopTokens(const ProjectAnalysis& analysis)
{
    for (const auto& kv : analysis.globals)
        if (kv.second.type == Type::Stop) return true;
    for (const auto& vk : analysis.vis) {
        const ViAnalysis& va = vk.second;
        if (usesBase(va, Base::Stop)) return true;
    }
    return false;
}

// La variante « face-avant » d'un VI (0.59) : le nom de ses fichiers, face_<VI> pour vi_<VI>. Sa fonction garde le nom du
// VI, dans l'espace flp : flp::vi_<VI> ne se confond ni avec une variable (aucune ne commence par « vi_ »), ni avec un VI.
std::string faceFile(const ViInterface& iface)
{
    return "face_" + (startsWith(iface.funcName, "vi_") ? iface.funcName.substr(3) : iface.funcName);
}

// Les variables globales que l'IHM du programme montre (LiveGlobals, codegen.h), et ce que fl_panel.h demande à qui s'en
// sert : dans le programme construit, chacune est une flrt::Control<T> ou une flrt::Indicator<T> de l'espace flg, à la place
// d'une variable ordinaire. Elle a son verrou, que prennent les lectures et les écritures de tous les VI comme celles de la
// fenêtre, et chacune de ses écritures est dite à la page. Sans IHM, rien de cela : le code est celui d'avant.
struct GlobalsPanel {
    LiveGlobals bound;      // par identifiant ; vrai : une commande
    bool live = false;      // l'une d'elles n'est pas une constante : fl_globals.h la déclare avec fl_panel.h, qu'il inclut
    std::string defines;    // FLRT_PANEL_MATRIX… : les mêmes dans tous les fichiers qui incluent fl_panel.h
    bool types = false;     // le projet a des types : fl_panel_types.h
};

// Ce que l'IHM du programme montre, pour les nœuds « Propriétés » (format 47 des VI) : les éléments de chaque cible
// (IhmShown, view.h). Là où un nœud vise ce que l'IHM montre, ses réglages sont des propriétés du runtime
// (flrt::property, fl_panel.h), et le source de son VI inclut fl_panel.h avec les définitions de la face-avant. Sans IHM,
// rien de cela : le nœud ne fait rien, et le code est celui d'avant.
struct PanelProps {
    IhmShown shown;
    std::string defines;    // comme GlobalsPanel
    bool types = false;
};

class ViGenerator {
    // Ce que le débogage pose dans le corps (tap, weave), et un morceau du corps mis de côté avec ce qu'il y a posé (take, put).
    struct Tap {
        std::size_t at;       // le début d'une ligne du corps, ou sa fin
        std::string indent;   // devant lui, s'il y est seul
        std::string code;
    };
    struct Piece {
        std::string text;
        std::vector<Tap> taps;
    };

public:
    // instance (0.55) : l'analyse d'une instance d'un VI générique, à la place de celle du VI. panel : les variables
    // globales que l'IHM du programme montre, s'il en a une. props : ce que cette IHM montre, pour les nœuds « Propriétés ».
    ViGenerator(const Project& project, const ProjectAnalysis& analysis, const Vi& vi, const ViAnalysis* instance = nullptr, const GlobalsPanel* panel = nullptr,
                const PanelProps* props = nullptr)
        : project_(project), analysis_(analysis), vi_(vi), va_(instance ? *instance : analysis.vis.at(vi.name)), panel_(panel), props_(props),
          complex_(usesComplex(analysis)), dicts_(usesDicts(analysis)), tasks_(usesTasks(project)), stops_(usesStopTokens(analysis))
    {
        for (const auto& kv : va_.vars)
            if (kv.second.scope != "global") used_.insert(kv.second.ident);
        // Un membre de classe (0.41) : ni ses variables ni celles du code ne prennent le nom d'un attribut ou d'un membre.
        if (const TypeInfo* cls = vi.isMember() ? analysis.findType(vi.cls) : nullptr) {
            used_.insert(cls->ident);
            for (const FieldInfo& f : cls->fields) used_.insert(f.ident);
            for (const std::string& key : cls->members)
                if (analysis.vis.count(key)) used_.insert(analysis.vis.at(key).iface.member);
        }
        if (usesBase(va_, Base::Matrix)) includes_.insert("\"fl_algebra.h\"");
        if (usesValue(va_, needsImage)) includes_.insert("\"fl_image.h\"");   // une image (0.50)
        if (usesValue(va_, needsSound)) includes_.insert("\"fl_sound.h\"");   // un son (0.52)
        if (usesBase(va_, Base::Instrument)) includes_.insert("\"fl_instrument.h\"");
        for (const Base b : {Base::Queue, Base::Notifier, Base::Mutex, Base::Semaphore, Base::Barrier, Base::RwLock, Base::Counter})
            if (usesBase(va_, b)) includes_.insert("\"fl_sync.h\"");
        for (const Base b : {Base::Link, Base::Listener, Base::Udp, Base::Ssh, Base::WebSession, Base::WebServer, Base::WebRequest, Base::Window,
                             Base::Camera, Base::Video, Base::Ble})
            if (usesBase(va_, b)) includes_.insert(std::string("\"") + runtimeHeader(b) + "\"");
        survey(vi_.diagram);
        // Les commandes qu'une structure d'événements écoute (format 46) : une variable locale posée en commande existe
        // alors dans la fonction, même si rien d'autre ne la lit.
        forEachNode(vi_.diagram, [&](const Node& n) {
            for (const std::string& heard : eventVars(n)) listened_.insert(heard);
        });
        // Aide à la vérification : FILAIRE_LECTURES=copie fait prendre une copie à chaque lecture de
        // variable. Le programme doit se comporter de même avec et sans (voir changesWhileUsed).
        const char* reads = std::getenv("FILAIRE_LECTURES");
        alwaysCopy_ = reads && std::string(reads) == "copie";
    }

    // Expression de chaque valeur, une fois run() passé (voir generateVi).
    const std::map<std::string, std::string>& values() const { return vars_; }

    std::vector<GeneratedFile> run()
    {
        writeBody();
        return assemble();
    }

    // Le corps de la fonction (body_), et ce qu'il demande : les fonctions de ses nœuds de code (functions_), ses inclusions,
    // les en-têtes des VI qu'il appelle. Un VI générique (0.55) l'écrit pour chacune de ses instances.
    void writeBody()
    {
        // Forme variadique (0.22) : la liste du C ouverte, ou le paquet du modèle déplié, d'abord.
        prepareVariadic();
        emitVariadicHead();
        if (!fresh_) gap();
        // Variables locales : déclarées en tête, avec leur valeur initiale, dans l'ordre de la table.
        for (const Variable& local : vi_.variables) {
            if (local.scope != "local") continue;
            const VarInfo& v = va_.vars.at(local.id);
            // Aucun accès câblé : rien ne s'en sert — sauf une commande dont une structure d'événements (format 46) ou un VI
            // de rappel (format 50) attend les changements, ou qu'une méthode remet à sa valeur initiale (format 52), ou la
            // variable d'un élément dont on attend un geste (format 51), qui en rend la valeur.
            if (v.liveReads + v.liveWrites == 0 && !(listened_.count(v.id) && live(v) && controlOf(v)) && !(gestured_.count(v.id) && live(v))) continue;
            if (fresh_) line("// Variables locales");
            if (live(v)) {
                // Posée sur la face-avant (0.59) : une commande ou un indicateur, qui s'y inscrit le temps de la fonction.
                line(std::string("flrt::") + (controlOf(v) ? "Control<" : "Indicator<") + cppType(v.type) + "> " + v.ident + "(" + cppStringLiteral(v.id) + ", " +
                     cppStringLiteral(v.name) + ", " + unparenthesized(literal(v.def, v.type, v.base)) + ");");
                continue;
            }
            // Une variable écrite mais jamais lue ne sert à rien ; le compilateur le signalerait.
            line(std::string(v.liveReads == 0 ? "[[maybe_unused]] " : "") + declaration(v.ident, v.def, v.type, v.base));
        }
        // Sorties : valeur initiale, sauf si une écriture la remplace à coup sûr avant toute lecture.
        bool outputs = false;
        const bool list = va_.iface.form == "c";
        const bool pack = va_.iface.form == "template";
        const bool alone = !va_.iface.repeatedInput();
        // Un opérateur (0.46) : sa sortie est une variable de sa fonction, qu'elle rend à la fin.
        const Terminal* returned = nullptr;
        for (const Terminal& t : va_.iface.outputs) {
            if (!va_.iface.op.empty() && !t.inout && !returned) {
                returned = &t;
                gap();
                line("// Son résultat, que rend l'opérateur");
                line(declaration(t.ident, t.def, t.type, t.base));
                continue;
            }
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
        emitScope(va_.order, std::string(), vi_.diagram);
        emitVariadicTail();
        if (returned) {
            gap();
            line("return " + returned->ident + ";");
        }
        markUnused();
    }

    // Les inclusions du source d'un VI, une fois son corps écrit. defines : ce que la face-avant demande de plus (0.59).
    std::string sourceIncludes(bool member, const std::string& defines) const
    {
        std::string includes;
        std::vector<std::string> system, local;
        for (const std::string& inc : includes_) (inc[0] == '<' ? system : local).push_back(inc);
        for (const std::string& inc : system) includes += "#include " + inc + "\n";
        if (!system.empty()) includes += "\n";
        if (complex_) includes += kComplexDefine;
        if (dicts_) includes += kDictDefine;
        if (tasks_) includes += kTasksDefine;
        includes += defines;
        includes += "#include \"fl_runtime.h\"\n";
        // Des variables globales que l'IHM montre : fl_globals.h les déclare avec fl_panel.h, qui passe ici avec le reste de
        // la bibliothèque d'exécution, avant les macros du projet. Une propriété d'un élément de l'IHM (format 47), de même.
        if (panelHeader()) includes += "#include \"fl_panel.h\"\n";
        for (const std::string& inc : local) includes += "#include " + inc + "\n";
        // Les types du projet (0.38), avant ses macros : leurs structs ne les voient pas. Un membre de classe (0.41) y
        // trouve la déclaration de sa classe.
        if (usesNamed(va_) || member || panelTypes()) includes += "#include \"fl_types.h\"\n";
        if (panelTypes()) includes += "#include \"fl_panel_types.h\"\n";
        // Les macros du projet (0.25), après la bibliothèque d'exécution et les en-têtes des blocs, qui ne
        // les voient pas ; avant les globales et les VI appelés, dont l'analyse a vérifié les noms.
        if (!project_.macros.empty()) includes += "#include \"fl_macros.h\"\n";
        if (usesGlobals_) includes += "#include \"fl_globals.h\"\n";
        for (const std::string& callee : calleeHeaders_) includes += "#include \"" + callee + "\"\n";
        return includes;
    }

    // La face-avant (0.59) : ce VI est exécuté seul, depuis elle. bound : ses variables qui y sont posées, par leur
    // identifiant ; vrai pour une commande, faux pour un indicateur. Leurs lectures prennent toujours une copie, et la
    // fonction les reçoit en flrt::Control<T>& ou flrt::Indicator<T>&. callbacks : les VI de rappel de l'IHM, qui attendent
    // les changements de certaines (format 50), ou lisent celle d'un élément (format 51). touched : celles qu'un VI du
    // programme remet à leur valeur initiale (format 52). À dire avant writeBody.
    void setFace(std::map<std::string, bool> bound, const std::vector<IhmCallback>& callbacks, const std::set<std::string>& touched)
    {
        face_ = std::move(bound);
        faced_ = true;
        listened_.insert(touched.begin(), touched.end());
        for (const IhmCallback& row : callbacks)
            if (!row.global) (row.event == kEventValue ? listened_ : gestured_).insert(row.id);
    }

    // L'en-tête et le source de la variante « face-avant » du VI, une fois son corps écrit : face_<VI>.h et face_<VI>.cpp.
    // defines : les définitions que la face-avant demande à la bibliothèque d'exécution (FLRT_PANEL_MATRIX…) ; types : le
    // projet a des types, dont fl_panel_types.h donne l'écriture en JSON.
    std::vector<GeneratedFile> assembleFace(const std::string& defines, bool types)
    {
        const ViInterface& iface = va_.iface;
        const std::string name = faceFile(iface);
        const std::string source = "« " + vi_.name + kViExt + " » (projet « " + project_.name + " »)";
        const auto signatureOf = [&](bool definition) {
            std::vector<std::string> params;
            const auto unused = [&](const Terminal& t) { return std::string(definition && !namedInCode(body_, t.ident) ? "[[maybe_unused]] " : ""); };
            for (const Terminal& t : iface.inputs) {
                if (face_.count(t.id)) params.push_back(unused(t) + "flrt::Control<" + cppType(t.type) + ">& " + t.ident);
                else params.push_back(paramDecl(t, false, definition, definition && !namedInCode(body_, t.ident)));
            }
            for (const Terminal& t : iface.outputs) {
                if (t.inout) continue;   // une entrée et sortie est déjà parmi les entrées
                if (face_.count(t.id)) params.push_back(unused(t) + "flrt::Indicator<" + cppType(t.type) + ">& " + t.ident);
                else params.push_back(paramDecl(t, true, definition, false));
            }
            for (const std::string& hidden : hiddenParams(iface, definition)) params.push_back(hidden);
            return "void " + iface.funcName + "(" + join(params, ", ") + ")";
        };

        // --- En-tête : il n'est inclus que par les deux sources de la variante, après la bibliothèque d'exécution ---
        std::vector<Type> plain;   // les bornes qui ne sont pas sur la face-avant : une référence, un objet
        for (const std::vector<Terminal>* side : {&iface.inputs, &iface.outputs})
            for (const Terminal& t : *side)
                if (!face_.count(t.id)) plain.push_back(t.type);
        std::string h = banner("déclaration du VI " + source + ", exécuté depuis sa face-avant");
        h += headerTypes(plain, iface.callSite);
        h += "\n#include \"fl_panel.h\"\n";
        if (types) h += "#include \"fl_panel_types.h\"\n";
        h += "\n// VI « " + vi_.name + " », exécuté depuis sa face-avant : ses entrées sont des commandes, ses sorties des indicateurs.\n";
        h += "namespace flp {\n" + signatureOf(false) + ";\n}  // namespace flp\n";

        // --- Source ---
        std::string functions;
        if (!functions_.empty()) functions = "namespace {\n\n" + functions_ + "}  // namespace\n\n";
        std::string viMacros = macroLines(vi_.macros, true);
        if (!viMacros.empty()) viMacros = "// Macros du VI.\n" + viMacros + "\n";
        std::string c = banner("code du VI " + source + ", exécuté depuis sa face-avant");
        c += sourceIncludes(false, defines);
        c += "#include \"" + name + ".h\"\n\n";
        c += viMacros + functions;
        c += "// La même fonction que « " + iface.funcName + " », dont les variables posées sur la face-avant sont des commandes et des\n";
        c += "// indicateurs : chaque lecture prend leur valeur du moment, chaque écriture se voit sur la face-avant.\n";
        c += "namespace flp {\n\n" + signatureOf(true) + "\n{\n" + body_ + "}\n\n}  // namespace flp\n";

        std::vector<GeneratedFile> files;
        files.push_back({name + ".h", h});
        files.push_back({name + ".cpp", c});
        files[1].vi = vi_.name;
        files[1].marks = marksOf(files[1].content);
        return files;
    }

    // L'en-tête et le source du VI, une fois son corps écrit (writeBody).
    std::vector<GeneratedFile> assemble()
    {
        const bool list = va_.iface.form == "c";
        const bool pack = va_.iface.form == "template";
        const bool alone = !va_.iface.repeatedInput();
        const ViInterface& iface = va_.iface;
        const bool member = !iface.member.empty();   // un membre de classe (0.41)
        const std::string source = member ? "« " + std::string(kClassesDir) + "/" + vi_.cls + "/" + vi_.member + kViExt + " » (projet « " + project_.name + " »)"
                                          : "« " + vi_.name + kViExt + " » (projet « " + project_.name + " »)";

        // --- En-tête ---
        std::string h = banner("déclaration du VI " + source);
        bool arrays = false, complexes = false, matrices = false;
        bool sessions = false;     // une borne de type session d'instrument (0.30) : l'en-tête a besoin du type
        bool references = false;   // une file d'attente, un notificateur, un jeton d'arrêt (0.33) : déclarés seulement
        bool links = false;        // une liaison, une écoute, un socket UDP (0.35) : de même
        bool webs = false;         // une session web, un serveur HTTP, une requête reçue (0.36) : de même
        bool systems = false;      // une fenêtre (0.48) : de même
        bool images = false;       // une image (0.50), ou une file d'images : de même
        bool videos = false;       // une caméra, une vidéo (0.51) : de même
        bool bles = false;         // un appareil BLE (0.58) : de même
        bool sounds = false;       // un son (0.52), ou une file de sons : de même
        bool named = false;        // un cluster (0.38) : l'en-tête inclut fl_types.h, qui en donne la struct
        bool dicts = false;        // un dictionnaire (0.56) : <map>
        for (const std::vector<Terminal>* side : {&iface.inputs, &iface.outputs}) {
            for (const Terminal& t : *side) {
                named = named || isNamed(t.type);
                dicts = dicts || isDict(t.type);
                // Les éléments d'une file d'attente ou d'un notificateur comptent comme le reste (0.33), les valeurs d'un
                // dictionnaire aussi (0.56).
                const Type value = valuePart(t.type);
                arrays = arrays || value.isArray();
                complexes = complexes || value.base == Base::Complex;
                matrices = matrices || value == Type::Matrix;
                sessions = sessions || t.type == Type::Instrument;
                references = references || (isReference(t.type) && !needsLink(t.type) && !hasOwnHeader(t.type));
                links = links || needsLink(t.type);
                webs = webs || needsWeb(t.type);
                systems = systems || needsSystem(t.type);
                images = images || needsImage(t.type);
                videos = videos || needsVideo(t.type);
                bles = bles || needsBle(t.type);
                sounds = sounds || needsSound(t.type);
            }
        }
        h += "#pragma once\n\n";
        if (complexes) h += "#include <complex>\n";
        h += "#include <cstdint>\n";
        if (dicts) h += "#include <map>\n";
        h += "#include <string>\n";
        if (arrays) h += "#include <vector>\n";
        if (sessions) h += "\n#include \"fl_instrument_session.h\"\n";
        if (named && !pack) h += "\n#include \"fl_types.h\"\n";
        if (complexes) h += kComplexAlias;
        if (matrices) h += kMatrixDecl;
        if (references) h += kReferenceDecl;
        if (links) h += kLinkDecl;
        if (webs) h += kWebDecl;
        if (systems) h += kSystemDecl;
        if (images) h += kImageDecl;
        if (videos) h += kVideoDecl;
        if (bles) h += kBleDecl;
        if (sounds) h += kSoundDecl;
        if (iface.callSite) h += kAppelDecl;   // « Lieu de l'appel » (0.55)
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
        const std::string includes = sourceIncludes(member, panelDefines());
        // Le constructeur d'une classe dérivée (0.44) que le diagramme n'appelle pas par « Méthode parente » : celui de la
        // classe de base s'exécute d'abord, de lui-même, comme en C++.
        if (!va_.baseConstructor.empty()) {
            const ViInterface& bi = analysis_.vis.at(va_.baseConstructor).iface;
            const std::string first = "    // Le constructeur de « " + commentText(project_.vis.at(va_.baseConstructor).cls) + " », sa classe de base, s'exécute d'abord.\n" +
                                      "    flt::" + bi.owner + "::fl_construire();\n" + (body_.empty() ? "" : "\n");
            body_ = first + body_;
            for (Tap& t : taps_) t.at += first.size();
        }
        std::string functions, body = body_;
        if (!functions_.empty() && !pack) functions = "namespace {\n\n" + functions_ + "}  // namespace\n\n";
        if (!functions_.empty() && pack) {
            const std::string ns = iface.funcName + "_code";
            std::string inlined;
            for (const std::string& l : split(functions_, '\n'))
                inlined += (startsWith(l, kCodeHead + std::string(kCodePrefix)) ? "inline " + l : l) + "\n";
            if (!inlined.empty()) inlined.pop_back();
            functions = "namespace " + ns + " {\n\n" + inlined + "}  // namespace " + ns + "\n\n";
            lead_ = "    using namespace " + ns + ";   // les fonctions des nœuds de code\n";
            body = lead_ + body_;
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
        h += "\n// VI « " + vi_.name + " »" + (vi_.function() != vi_.name ? ", une surcharge de « " + vi_.function() + " »" : std::string()) + "\n";
        if (!trim(vi_.description).empty()) {
            for (const std::string& l : split(vi_.description, '\n')) h += "//   " + commentText(l) + "\n";
        }
        h += "//   Entrées : " + describe(iface.inputs) + "\n";
        h += "//   Sorties : " + describe(iface.outputs) + "\n";
        if (pack)
            h += "//   Un modèle variadique : la définition est ici, et chaque appel en fait une fonction.\n\n" + viMacros + functions + definition +
                 (viUndefs.empty() ? "" : "\n" + viUndefs);
        else h += signature(iface, false, std::string(), vd_) + ";\n";

        if (member) {
            // Un membre de classe (0.41) : sa classe le déclare dans fl_types.h ; son fichier n'a que sa définition. Celui
            // du destructeur définit aussi le destructeur C++ de la classe, qui exécute son diagramme quand l'objet
            // disparaît sans « Détruire ».
            const std::string role = vi_.role == kRoleConstructor ? "constructeur" : vi_.role == kRoleDestructor ? "destructeur" : "méthode";
            const TypeInfo* owner = analysis_.findType(vi_.cls);
            if (vi_.isPure || (owner && owner->isInterface)) {
                // Une méthode virtuelle pure (0.44) : sa classe la déclare « = 0 », elle n'a pas de code. Rien à compiler.
                std::string c = banner("méthode virtuelle pure " + source);
                c += "// « " + commentText(vi_.member) + " » de " + (owner && owner->isInterface ? "l'interface « " : "la classe « ") + commentText(vi_.cls) +
                     " » est virtuelle pure : elle n'a pas de code.\n// Ses entrées et ses sorties seules comptent ; les classes qui en dérivent la redéfinissent.\n";
                std::vector<GeneratedFile> files;
                files.push_back({iface.funcName + ".cpp", c});
                files[0].vi = vi_.name;
                return files;
            }
            std::string c = banner((vi_.role == kRoleConstructor || vi_.role == kRoleDestructor ? "code du " : "code de la ") + role + " " + source);
            c += includes + "\n" + viMacros + functions;
            c += "// Membre « " + commentText(vi_.member) + " » de la classe « " + commentText(vi_.cls) + " »\n" + definition;
            if (vi_.role == kRoleDestructor) {
                // Les diagrammes « Destructeur » de l'objet (0.44) : celui-ci, puis ceux de sa classe de base, même s'il lève une
                // erreur ; la première continue son chemin. « Détruire » et le destructeur C++ passent par là.
                std::string base;
                if (owner)
                    for (const std::string& name : owner->ancestors)
                        if (const TypeInfo* b = analysis_.findType(name); b && !b->destructor.empty()) {
                            base = b->ident;
                            break;
                        }
                const std::string cls = "flt::" + iface.owner;
                c += "\n// Les destructeurs de l'objet : celui de sa classe, puis ceux de ses classes de base.\n";
                if (base.empty()) {
                    c += "void " + cls + "::fl_fermer()\n{\n    fl_detruire();\n}\n";
                } else {
                    c += "void " + cls + "::fl_fermer()\n{\n    std::exception_ptr first;\n    try {\n        fl_detruire();\n    } catch (...) {\n" +
                         "        first = std::current_exception();\n    }\n    try {\n        flt::" + base + "::fl_fermer();\n    } catch (...) {\n" +
                         "        if (!first) first = std::current_exception();\n    }\n    if (first) std::rethrow_exception(first);\n}\n";
                }
                c += "\n// L'objet disparaît sans « Détruire » : ses destructeurs s'exécutent ici, et une erreur qu'ils lèvent est seulement signalée.\n";
                c += cls + "::~" + iface.owner + "()\n{\n    if (fl_closed_) return;\n    fl_closed_ = true;\n    try {\n" +
                     "        fl_fermer();\n    } catch (...) {\n        flrt::lost_error(fl_name);\n    }\n}\n";
            }
            std::vector<GeneratedFile> files;
            files.push_back({iface.funcName + ".cpp", c});
            files[0].vi = vi_.name;
            files[0].marks = marksOf(files[0].content);
            return files;
        }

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

    // Deux corps de la même fonction, écrits pour deux instances d'un VI générique (0.55), T écrit « T » : le même texte, et le
    // même texte des fonctions de leurs nœuds de code ?
    bool sameCode(const ViGenerator& other) const { return body_ == other.body_ && functions_ == other.functions_; }

    // Un VI générique (0.55) : un modèle de fonction, template <typename T>, que son en-tête déclare. parts : un générateur par
    // instance que le programme exécute, son corps écrit (writeBody), dans l'ordre de « instances » ; single : un seul corps
    // vaut pour toutes, T écrit « T ». Le source définit alors le modèle, puis une instanciation par type ; sinon, une
    // spécialisation par type, chacune avec son corps. Ce générateur est celui du VI lui-même : son interface, ses nœuds.
    std::vector<GeneratedFile> assembleGeneric(const std::vector<ViGenerator*>& parts, const std::vector<const ViInstance*>& instances, bool single)
    {
        const ViInterface& own = va_.iface;
        const std::string name = own.callName.empty() ? own.funcName : own.callName;
        const std::string source = "« " + vi_.name + kViExt + " » (projet « " + project_.name + " »)";
        // Ce que demandent les corps : leurs inclusions, les en-têtes des VI qu'ils appellent, les globales, les types du projet.
        bool named = false;
        for (const ViGenerator* p : parts) {
            includes_.insert(p->includes_.begin(), p->includes_.end());
            calleeHeaders_.insert(p->calleeHeaders_.begin(), p->calleeHeaders_.end());
            usesGlobals_ = usesGlobals_ || p->usesGlobals_;
            usesProps_ = usesProps_ || p->usesProps_;
            named = named || usesNamed(p->va_);
            codeTexts_.insert(p->codeTexts_.begin(), p->codeTexts_.end());
        }
        std::vector<Type> types;   // les types de ses bornes, dans chaque instance : ce que l'en-tête déclare
        for (const std::vector<Terminal>* side : {&own.inputs, &own.outputs})
            for (const Terminal& t : *side)
                if (isConcrete(t.type)) types.push_back(t.type);
        for (const ViInstance* inst : instances)
            for (const std::vector<Terminal>* side : {&inst->analysis.iface.inputs, &inst->analysis.iface.outputs})
                for (const Terminal& t : *side) types.push_back(t.type);
        for (const Type& t : types) named = named || isNamed(t);

        // --- En-tête ---
        std::string h = banner("déclaration du VI générique " + source) + headerTypes(types, own.callSite);
        h += "\n// VI « " + vi_.name + " » : un VI générique, un modèle de fonction de type T\n";
        if (!trim(vi_.description).empty())
            for (const std::string& l : split(vi_.description, '\n')) h += "//   " + commentText(l) + "\n";
        const auto describe = [&](const std::vector<Terminal>& terminals, bool inputs) {
            std::vector<std::string> pieces;
            for (const Terminal& t : terminals) {
                if (!inputs && t.inout) continue;
                std::string how = genericParamType(t, Type::Unknown);
                if (t.type.base == Base::Num) how += ", un nombre";
                pieces.push_back(commentText(t.name) + " (" + how + (t.inout ? ", entrée et sortie" : "") + ")");
            }
            return pieces.empty() ? std::string("aucune") : join(pieces, ", ");
        };
        h += "//   Entrées : " + describe(own.inputs, true) + "\n";
        h += "//   Sorties : " + describe(own.outputs, false) + "\n";
        std::vector<std::string> kinds;
        for (const ViInstance* inst : instances) kinds.push_back(plainType(inst->param));
        h += "//   Instances : " + (kinds.empty() ? std::string("aucune, le programme ne l'appelle avec aucun type") : "T = " + join(kinds, ", T = ")) + "\n";
        h += "template <typename T>\nvoid " + name + "(" + genericParams(own, Type::Unknown, true, true, nullptr) + ");\n";
        if (!instances.empty() && single) {
            h += "\n// Ses instances, définies dans " + own.funcName + ".cpp : une par type que le programme emploie.\n";
            for (const ViInstance* inst : instances)
                h += "extern template void " + name + "<" + plainType(inst->param) + ">(" + genericParams(own, inst->param, false, false, nullptr) + ");\n";
        } else if (!instances.empty()) {
            h += "\n// Une spécialisation par type, définie dans " + own.funcName + ".cpp : le C++ du VI change d'un type à l'autre.\n";
            for (const ViInstance* inst : instances)
                h += "template <>\nvoid " + name + "<" + plainType(inst->param) + ">(" + genericParams(own, inst->param, true, false, nullptr) + ");\n";
        }

        // --- Source ---
        std::string includes;
        std::vector<std::string> system, local;
        for (const std::string& inc : includes_) (inc[0] == '<' ? system : local).push_back(inc);
        for (const std::string& inc : system) includes += "#include " + inc + "\n";
        if (!system.empty()) includes += "\n";
        if (complex_) includes += kComplexDefine;
        if (dicts_) includes += kDictDefine;
        if (tasks_) includes += kTasksDefine;
        includes += panelDefines();   // des variables globales que l'IHM montre, une propriété de l'IHM : comme sourceIncludes
        includes += "#include \"fl_runtime.h\"\n";
        if (panelHeader()) includes += "#include \"fl_panel.h\"\n";
        for (const std::string& inc : local) includes += "#include " + inc + "\n";
        if (named || panelTypes()) includes += "#include \"fl_types.h\"\n";
        if (panelTypes()) includes += "#include \"fl_panel_types.h\"\n";
        if (!project_.macros.empty()) includes += "#include \"fl_macros.h\"\n";
        if (usesGlobals_) includes += "#include \"fl_globals.h\"\n";
        for (const std::string& callee : calleeHeaders_) includes += "#include \"" + callee + "\"\n";
        std::string viMacros = macroLines(vi_.macros, true);
        if (!viMacros.empty()) viMacros = "// Macros du VI.\n" + viMacros + "\n";
        std::string c = banner("code du VI générique " + source);
        c += "#include \"" + own.funcName + ".h\"\n\n" + includes + "\n" + viMacros;
        if (!parts.empty() && !parts[0]->functions_.empty()) c += "namespace {\n\n" + parts[0]->functions_ + "}  // namespace\n\n";
        if (parts.empty()) {
            c += "// Le VI « " + commentText(vi_.name) + " » est générique, et le programme ne l'appelle avec aucun type : il n'a pas d'instance.\n";
        } else if (single) {
            const std::string& body = parts[0]->body_;
            c += "// VI générique « " + commentText(vi_.name) + " » : le même corps pour tous les types qu'il prend.\n";
            c += "template <typename T>\nvoid " + name + "(" + genericParams(own, Type::Unknown, true, false, &body) + ")\n{\n" + body + "}\n";
            c += "\n// Ses instances : une par type que le programme emploie.\n";
            for (const ViInstance* inst : instances)
                c += "template void " + name + "<" + plainType(inst->param) + ">(" + genericParams(own, inst->param, false, false, nullptr) + ");\n";
        } else {
            // Une structure de spécialisation (0.57) y garde un cadre par type : elle est la raison la plus probable.
            bool specializes = false;
            forEachNode(vi_.diagram, [&](const Node& n) { specializes = specializes || n.type == kNodeSpecialize; });
            c += "// VI générique « " + commentText(vi_.name) + " » : son C++ change d'un type à l'autre (" +
                 (specializes ? "sa structure de spécialisation, des conversions, des littéraux" : "conversions, littéraux") +
                 "), d'où une spécialisation par type.\n";
            for (std::size_t k = 0; k < parts.size(); ++k) {
                const std::string& body = parts[k]->body_;
                c += "\n// Avec T = " + plainType(instances[k]->param) + "\ntemplate <>\nvoid " + name + "<" + plainType(instances[k]->param) + ">(" +
                     genericParams(own, instances[k]->param, true, false, &body) + ")\n{\n" + body + "}\n";
            }
        }
        std::vector<GeneratedFile> files;
        files.push_back({own.funcName + ".h", h});
        files.push_back({own.funcName + ".cpp", c});
        files[1].vi = vi_.name;
        files[1].marks = marksOf(files[1].content);
        return files;
    }

    // Le type C++ de t, hors de tout modèle.
    static std::string plainType(Type t)
    {
        const TypeParamScope none(Type::Unknown);
        return cppType(t);
    }

    // Le type d'une borne d'un VI générique (0.55) dans sa fonction : pour une borne générique, T, ou un tableau de T, et le type
    // de l'instance si bound est connu ; pour une autre, son type.
    static std::string genericParamType(const Terminal& t, Type bound)
    {
        if (!isGenericBase(t.type.base)) return plainType(t.type);
        if (bound.base != Base::Unknown) return plainType(bound.withRank(bound.rank + t.type.rank));
        std::string s = "T";
        for (int k = 0; k < t.type.rank; ++k) s = "std::vector<" + s + ">";
        return s;
    }

    // Les paramètres de la fonction d'un VI générique (0.55), pour T générique (bound Unknown) ou celui d'une instance. Une entrée
    // générique passe par référence constante, ou par copie si le VI y écrit ; une autre entrée comme dans tout VI ; une sortie,
    // une entrée et sortie, par référence ; puis les arguments cachés. names : avec leurs noms ; declaration : avec la valeur
    // des arguments cachés ; body : le corps de la définition, qui dit quels paramètres il n'emploie pas.
    static std::string genericParams(const ViInterface& own, Type bound, bool names, bool declaration, const std::string* body)
    {
        std::vector<std::string> params;
        for (const Terminal& t : own.inputs) {
            const std::string type = genericParamType(t, bound);
            const Type value = isGenericBase(t.type.base) ? Type::F64 : t.type;
            const bool costly = isGenericBase(t.type.base) || value == Type::String || value.isArray() || value == Type::Matrix ||
                                value == Type::Instrument || isReference(value) || value.base == Base::Cluster || isObject(value) ||
                                value == Type::Image || value == Type::Sound || isDict(value);
            std::string p = t.inout ? type + "&" : (costly && !t.written ? "const " + type + "&" : type);
            const bool unused = body && (!namedInCode(*body, t.ident) || (!t.inout && !t.read));
            if (names) p = (unused ? "[[maybe_unused]] " : "") + p + " " + t.ident;
            params.push_back(p);
        }
        for (const Terminal& t : own.outputs)
            if (!t.inout) params.push_back(genericParamType(t, bound) + "&" + (names ? " " + t.ident : std::string()));
        if (own.callSite) params.push_back(std::string("const flrt::Appel&") + (names ? " fl_appel" : "") + (declaration ? " = flrt::ici()" : ""));
        for (const Terminal& t : own.inputs)
            if (t.texted) params.push_back("const char*" + (names ? " fl_texte_" + t.ident : std::string()) + (declaration ? " = nullptr" : ""));
        return join(params, ", ");
    }

    // Ce que l'en-tête d'un VI générique (0.55) déclare pour les types de ses bornes, dans toutes ses instances : <vector>, le
    // nombre complexe, les classes de la bibliothèque d'exécution qu'il nomme seulement, fl_types.h pour un type du projet, le
    // lieu d'un appel.
    static std::string headerTypes(const std::vector<Type>& types, bool callSite)
    {
        bool arrays = false, complexes = false, matrices = false, sessions = false, references = false, links = false, webs = false;
        bool systems = false, images = false, videos = false, bles = false, sounds = false, named = false, dicts = false;
        for (const Type& t : types) {
            named = named || isNamed(t);
            dicts = dicts || isDict(t);   // un dictionnaire (0.56)
            const Type value = valuePart(t);
            arrays = arrays || value.isArray();
            complexes = complexes || value.base == Base::Complex;
            matrices = matrices || value == Type::Matrix;
            sessions = sessions || t == Type::Instrument;
            references = references || (isReference(t) && !needsLink(t) && !hasOwnHeader(t));
            links = links || needsLink(t);
            webs = webs || needsWeb(t);
            systems = systems || needsSystem(t);
            images = images || needsImage(t);
            videos = videos || needsVideo(t);
            bles = bles || needsBle(t);
            sounds = sounds || needsSound(t);
        }
        std::string h = "#pragma once\n\n";
        if (complexes) h += "#include <complex>\n";
        h += "#include <cstdint>\n";
        if (dicts) h += "#include <map>\n";
        h += "#include <string>\n";
        if (arrays) h += "#include <vector>\n";
        if (sessions) h += "\n#include \"fl_instrument_session.h\"\n";
        if (named) h += "\n#include \"fl_types.h\"\n";
        if (complexes) h += kComplexAlias;
        if (matrices) h += kMatrixDecl;
        if (references) h += kReferenceDecl;
        if (links) h += kLinkDecl;
        if (webs) h += kWebDecl;
        if (systems) h += kSystemDecl;
        if (images) h += kImageDecl;
        if (videos) h += kVideoDecl;
        if (bles) h += kBleDecl;
        if (sounds) h += kSoundDecl;
        if (callSite) h += kAppelDecl;
        return h;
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
        // Sur la face-avant (0.59), le tableau est une commande ou un indicateur : sa valeur du moment se prend par get().
        const std::string inAll = rin ? rin->ident + (face_.count(rin->id) ? ".get()" : "") : std::string();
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
                line("const int32_t " + var + " = static_cast<int32_t>(" + inAll + ".size());");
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
                line("const " + type + " " + var + " = flrt::at(" + inAll + ", " + inRank_ + "++);");
            } else if (element == Type::Bool) {
                line("const bool " + var + " = " + inRank_ + "++ < " + vd_.count + " && va_arg(" + rin->ident + ", int) != 0;");
            } else {
                // Au-delà du nombre d'arguments, la liste n'est pas lue : la valeur nulle du type.
                // Un entier étroit y est arrivé en int, un flottant simple en double (0.39) : il revient à son type.
                const std::string promoted = promotedType(element);
                const std::string read = "va_arg(" + rin->ident + ", " + promoted + ")";
                line("const " + type + " " + var + " = " + inRank_ + "++ < " + vd_.count + " ? " +
                     (promoted == type ? read : "static_cast<" + type + ">(" + read + ")") + " : " + unparenthesized(literal(Json(), element)) + ";");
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
        else if (face_.count(rout->id)) {
            // Un indicateur : le tableau se relit, reçoit son élément, puis se réécrit, pour que la face-avant le voie.
            const std::string all = newVar("sorties_" + n.id);
            line(cppType(rout->type) + " " + all + " = " + rout->ident + ".get();");
            line("flrt::put(" + all + ", " + outRank_ + "++, " + value + ");");
            line(rout->ident + " = " + all + ";");
        } else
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
        for (std::size_t k = marks.size(); k-- > 0;) {
            body_.insert(marks[k], mark);
            for (Tap& t : taps_)
                if (t.at > marks[k]) t.at += mark.size();
        }
    }

    // Le corps se retouche par ces fonctions seulement : ce que le débogage y pose (taps_) suit son texte.

    // Retire ce qui a été écrit depuis start.
    void cut(std::size_t start)
    {
        body_.erase(start);
        while (!taps_.empty() && taps_.back().at > start) taps_.pop_back();
    }

    // Remplace un morceau.
    void swap(std::size_t start, std::size_t size, const std::string& text)
    {
        body_.replace(start, size, text);
        std::vector<Tap> kept;
        for (Tap& t : taps_) {
            if (t.at > start && t.at < start + size) continue;
            if (t.at > start) t.at = t.at - size + text.size();
            kept.push_back(std::move(t));
        }
        taps_ = std::move(kept);
    }

    // Met de côté ce qui a été écrit depuis start, pour le remettre plus loin (put).
    Piece take(std::size_t start)
    {
        Piece piece;
        piece.text = body_.substr(start);
        for (const Tap& t : taps_)
            if (t.at > start) piece.taps.push_back({t.at - start, t.indent, t.code});
        cut(start);
        return piece;
    }

    void put(const Piece& piece)
    {
        for (const Tap& t : piece.taps) taps_.push_back({t.at + body_.size(), t.indent, t.code});
        body_ += piece.text;
    }

    // --- Le débogage (docs/debogage.md) ---
    // Avec « Débogage », le code d'un VI s'arrête où on le lui demande et garde la valeur de chaque fil (fl_debug.h). Ce qu'il
    // porte pour cela n'est pas dans body_ : c'est une liste à part (taps_), avec l'endroit où cela va, que weave pose dans le
    // fichier fini, au début de la ligne qui commence là. Le reste du générateur n'a pas à le connaître, le fichier a le même
    // nombre de lignes avec et sans, et ses repères valent pour les deux.

    void tap(const std::string& code) { taps_.push_back({body_.size(), std::string(static_cast<std::size_t>(depth_) * 4, ' '), code}); }

    // Le rang d'un bloc, d'un fil, dans les listes que la fonction donne à fl::dbg::unit.
    static std::string rankOf(std::vector<std::string>& list, std::map<std::string, std::size_t>& ranks, const std::string& name)
    {
        const auto placed = ranks.emplace(name, list.size());
        if (placed.second) list.push_back(name);
        return std::to_string(placed.first->second);
    }
    std::string tapNode(const std::string& id) { return rankOf(tapNodes_, tapNodeRanks_, id); }

    // Les sorties d'un nœud d'où part un fil dans ce diagramme, dans l'ordre des fils.
    const std::vector<std::string>& wiredFrom(const Diagram& d, const std::string& node)
    {
        const auto known = wired_.find(&d);
        std::map<std::string, std::vector<std::string>>& from = known != wired_.end() ? known->second : wired_[&d];
        if (known == wired_.end()) {
            for (const Wire& w : d.wires) {
                std::vector<std::string>& pins = from[w.from.node];
                if (std::find(pins.begin(), pins.end(), w.from.pin) == pins.end()) pins.push_back(w.from.pin);
            }
        }
        return from[node];
    }

    // La valeur d'un fil, là où son expression vient d'être connue.
    void tapValue(const std::string& key)
    {
        const auto value = vars_.find(key);
        if (value == vars_.end() || value->second.find('\n') != std::string::npos) return;
        tap(tapFrames_.back() + ".out(" + rankOf(tapWires_, tapWireRanks_, key) + ", " + unparenthesized(value->second) + ");");
    }

    // À l'entrée d'un cadre : le pas à pas sait qu'on y est, et ce que la structure lui donne est gardé. Un tour de boucle a
    // ses valeurs. Une tâche, un tour d'une boucle parallèle se déroulent dans un autre fil d'exécution, qui a son propre
    // suivi : vrai, et le reste du cadre s'en sert.
    bool tapEntry(const std::string& owner, const Diagram& d)
    {
        if (!debug_ || owner.empty()) return false;
        const NodeInfo& info = va_.nodes.at(owner);
        const std::string here = tapFrames_.back();
        const std::string id = cppIdent(owner, "n");
        const bool loop = info.kind == NodeKind::While || info.kind == NodeKind::For || info.kind == NodeKind::Timed;
        const bool apart = info.kind == NodeKind::Task || (info.kind == NodeKind::For && isParallel(*info.node));
        if (apart) {
            tapFrames_.push_back(here + "_" + id);
            const std::string name = taskName(*info.node);
            const std::string named = info.kind != NodeKind::Task ? "" : name.empty() ? ", nullptr" : ", " + cppStringLiteral(name);
            tap("fl::dbg::Frame " + tapFrames_.back() + "(" + here + ", " + tapNode(owner) + named + ");");
        } else if (loop) {
            tap("fl::dbg::Turn fl_in_" + id + "(" + here + ", " + tapNode(owner) + ");");
        } else {
            tap("fl::dbg::Scope fl_in_" + id + "(" + here + ");");
        }
        for (const std::string& pin : wiredFrom(d, owner)) tapValue(owner + ":" + pin);
        return apart;
    }

    // Avant un nœud : le programme peut s'y arrêter. Une constante n'est pas un pas : elle n'a pas de code. Une lecture de
    // variable non plus, mais on peut y poser un point d'arrêt.
    void tapBefore(const NodeInfo& info)
    {
        if (!debug_ || info.kind == NodeKind::Invalid || info.kind == NodeKind::Comment) return;
        const bool silent = info.kind == NodeKind::VarRead || info.kind == NodeKind::CallSite || info.kind == NodeKind::ArgText || info.kind == NodeKind::ArgCount ||
                            info.node->type == kNodeSelf;
        if (info.kind == NodeKind::Block && info.block && (info.block->isInline || info.block->isConstant)) return;
        tap(tapFrames_.back() + (silent ? ".pass(" : ".at(") + tapNode(info.node->id) + ");");
    }

    // Après lui : ce qui part dans ses fils.
    void tapAfter(const std::string& id)
    {
        const auto where = frameOf_.find(id);
        if (!debug_ || where == frameOf_.end()) return;
        for (const std::string& pin : wiredFrom(*where->second, id)) tapValue(id + "." + pin);
    }

    // Avant ce qui attend une structure, ou relance l'erreur qu'elle a attrapée : une erreur qui sort de là est la sienne (relay).
    // Au début de ce qui l'attrape : d'où elle part est retenu (caught).
    void tapError(const char* what, const std::string& id)
    {
        if (debug_) tap(tapFrames_.back() + "." + what + "(" + tapNode(id) + ");");
    }

    // Le débogage nomme-t-il cet identifiant, depuis ce point du corps ?
    bool tapped(std::size_t from, const std::string& ident) const
    {
        for (const Tap& t : taps_)
            if (t.at >= from && namedInCode(t.code, ident)) return true;
        return false;
    }

public:
    // À dire avant writeBody.
    void setDebug(bool on) { debug_ = on; }

    // Pose dans le fichier fini, celui qui porte le corps de ce VI, ce que le débogage y ajoute. limit : où chercher, au plus
    // loin ; il recule, pour un fichier qui a plusieurs corps (les instances d'un VI générique, de la dernière à la première).
    void weave(std::string& content, std::size_t& limit) const
    {
        if (taps_.empty()) return;   // un VI sans rien à suivre
        const std::string plain = "{\n" + lead_ + body_ + "}\n";
        const std::size_t found = content.rfind(plain, limit);
        if (found == std::string::npos) return;
        const auto listed = [](const std::vector<std::string>& names) {
            std::vector<std::string> quoted;
            for (const std::string& name : names) quoted.push_back(cppStringLiteral(name));
            return "{" + join(quoted, ", ") + "}";
        };
        std::string waiting = "static fl::dbg::Unit& fl_unit = fl::dbg::unit(" + cppStringLiteral(project_.name) + ", " + cppStringLiteral(vi_.name) + ", " +
                              listed(tapNodes_) + ", " + listed(tapWires_) + "); fl::dbg::Frame fl_dbg(fl_unit);";
        std::string woven = "{\n";
        std::size_t next = 0;   // la prochaine de taps_
        const std::string text = lead_ + body_;
        for (std::size_t at = 0; at < text.size();) {
            const std::size_t end = text.find('\n', at);
            std::string indent = "    ";
            for (; next < taps_.size() && taps_[next].at + lead_.size() <= at; ++next) {
                indent = taps_[next].indent;
                waiting += (waiting.empty() ? "" : " ") + taps_[next].code;
            }
            const std::string line = text.substr(at, end - at);
            const std::size_t first = line.find_first_not_of(' ');
            if (waiting.empty()) woven += line;
            else if (first == std::string::npos) woven += indent + waiting;
            else woven += line.substr(0, first) + waiting + " " + line.substr(first);
            woven += '\n';
            waiting.clear();
            at = end + 1;
        }
        for (; next < taps_.size(); ++next) waiting += (waiting.empty() ? "" : " ") + taps_[next].code;
        woven += waiting.empty() ? std::string("}\n") : "    " + waiting + " }\n";
        content.replace(found, plain.size(), woven);
        limit = found == 0 ? 0 : found - 1;
        includeDebug(content);
    }

    // fl_debug.h, avant tout le reste d'un fichier généré : à la place de la seconde ligne de son titre, qui le suit.
    static void includeDebug(std::string& content)
    {
        const std::string line = "#include \"fl_debug.h\"";
        const std::size_t second = content.find('\n') + 1;
        if (content.compare(second, line.size(), line) != 0) content.insert(second, line + "   ");
    }

private:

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
    // Une tâche (0.29) y part à son rang ; elle est attendue juste avant le premier nœud qui lit l'une de
    // ses sorties, et au plus tard à la fin du diagramme, avant ce que la structure propriétaire fait de
    // ses tunnels de sortie et de ses registres.
    void emitScope(const std::vector<std::string>& order, const std::string& owner, const Diagram& d)
    {
        const std::string outer = owner_;
        owner_ = owner;
        pendingTasks_.emplace_back();
        const bool apart = tapEntry(owner, d);
        for (const std::string& id : order) {
            const NodeInfo& info = va_.nodes.at(id);
            std::set<std::string> needed;
            for (const auto& in : info.in)
                if (in.second.connected) needed.insert(in.second.source.node);
            joinTasks(needed);
            tapBefore(info);
            emitNode(info);
            if (info.kind != NodeKind::Task) tapAfter(id);   // ce que donne une tâche n'est là qu'une fois qu'on l'a attendue
        }
        joinTasks(std::set<std::string>(), true);
        if (apart) tapFrames_.pop_back();
        pendingTasks_.pop_back();
        owner_ = outer;
    }

    // Attend les tâches du diagramme en cours dont un nœud de « needed » est la tâche, ou toutes.
    void joinTasks(const std::set<std::string>& needed, bool all = false)
    {
        std::vector<std::pair<std::string, std::string>>& pending = pendingTasks_.back();
        bool first = true;
        for (auto it = pending.begin(); it != pending.end();) {
            if (!all && !needed.count(it->first)) {
                ++it;
                continue;
            }
            if (first) gap();
            first = false;
            tapError("relay", it->first);
            line(it->second + ".join();   // attend la fin de la tâche [" + it->first + "], et relance son erreur");
            tapAfter(it->first);
            it = pending.erase(it);
        }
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
                if (!v.shared && !alwaysCopy_ && !live(v) && !changesWhileUsed(info, v)) {
                    vars_[n.id + ".out"] = v.ident;   // la variable elle-même fait l'affaire
                    return;
                }
                const std::string var = newVar(localName(v) + "_" + n.id);
                if (live(v)) {
                    // Sur la face-avant (0.59) : sa valeur de cet instant, que la page a pu régler ; la variable a son verrou.
                    // Une globale que l'IHM montre, de même ; partagée entre des tâches, elle garde en plus le verrou commun,
                    // celui qu'une section exclusive tient.
                    heading(std::string("Lecture de ") + (controlOf(v) ? "la commande" : "l'indicateur") + " « " + v.name + " »" + liveNote(v), n);
                    line("const " + cppType(v.type) + " " + var + " = " + (liveShared(v) ? "flrt::shared_get(" + v.ident + ")" : v.ident) + ";");
                    vars_[n.id + ".out"] = var;
                    return;
                }
                // Partagée entre des tâches (0.29) : une copie, prise sous son verrou.
                heading("Lecture de « " + v.name + " »" + (v.shared ? ", partagée entre des tâches" : ""), n);
                line("const " + cppType(v.type) + " " + var + " = " + (v.shared ? "flrt::shared_get(" + v.ident + ")" : v.ident) + ";");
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
                if (live(v)) {
                    // Sur la face-avant (0.59) : la page la montre ; la variable a son verrou.
                    heading(std::string("Écriture de ") + (controlOf(v) ? "la commande" : "l'indicateur") + " « " + v.name + " »" + liveNote(v), n);
                    if (liveShared(v)) line("flrt::shared_set(" + v.ident + ", " + value + ");");
                    else line(v.ident + " = " + value + ";");
                    return;
                }
                heading("Écriture de « " + v.name + " »" + (v.shared ? ", partagée entre des tâches" : ""), n);
                if (v.shared) line("flrt::shared_set(" + v.ident + ", " + value + ");");
                else line(v.ident + " = " + value + ";");
                return;
            }

            case NodeKind::SubVi: {
                // Un VI générique (0.55) : l'instance de son type, appelée sous son nom suivi de T entre chevrons.
                const ViInterface& own = analysis_.vis.at(info.callee).iface;
                const ViInstance* instance = own.generic ? analysis_.instance(info.callee, info.instance) : nullptr;
                const ViInterface& ci = instance ? instance->analysis.iface : own;
                heading("Sous-VI « " + info.callee + " »", n);
                std::vector<std::string> args, values, elements;
                const std::string base = asciiIdent(info.callee);
                // Forme variadique du VI appelé (0.22) : sous la liste du C, le nombre d'exemplaires, puis les
                // valeurs, puis l'adresse de chaque sortie ; sous le modèle, les valeurs, ou les sorties
                // seules par référence. Les unes et les autres viennent après tout le reste.
                const bool list = ci.form == "c";
                const bool pack = ci.form == "template";
                const bool exact = ci.overloads.size() > 1;   // une surcharge (0.45) : des arguments du type exact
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
                        else args.push_back((exact ? cppType(t.type) : std::string()) + "{" + join(items, ", ") + "}");
                        continue;
                    }
                    for (const PinDef& pin : info.inputs) {
                        if (pin.id != t.id) continue;
                        if (!t.inout) {
                            args.push_back(exact ? exactArgument(operand(info, pin), t.type) : operand(info, pin));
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
                // Les arguments cachés (0.55) : le lieu de l'appel, et le texte de ce qui est câblé sur les entrées qui le demandent.
                if (own.callSite) args.push_back("flrt::Appel{" + cppStringLiteral(vi_.name) + ", " + cppStringLiteral(n.id) + ", __FILE__, __LINE__}");
                for (const Terminal& t : own.inputs) {
                    if (!t.texted) continue;
                    std::string text;
                    for (const PinDef& pin : info.inputs)
                        if (pin.id == t.id) text = argumentText(info, pin);
                    args.push_back(cppStringLiteral(text));
                }
                if (list) args.push_back(std::to_string(copies));
                args.insert(args.end(), values.begin(), values.end());
                args.insert(args.end(), elements.begin(), elements.end());
                const std::string callee = (ci.callName.empty() ? ci.funcName : ci.callName) + (instance ? "<" + cppType(instance->param) + ">" : "");
                line(callee + "(" + join(args, ", ") + ");");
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

            case NodeKind::CallSite:
            case NodeKind::ArgText:
                emitCallNode(info);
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

            case NodeKind::Specialize:
                emitSpecialize(info);
                return;

            case NodeKind::Event:
                emitEvents(info);
                return;

            case NodeKind::Task:
                emitTask(info);
                return;

            case NodeKind::Exclusive:
                emitExclusive(info);
                return;
        }
    }

    // L'objet d'un nœud d'une classe (0.41) vient-il de « Cet objet », tout droit ou par la sortie « objet » d'autres
    // nœuds d'objet, qui rendent celui qu'ils ont reçu ? Le membre s'en sert alors sans détour, par this : ses attributs
    // et ses fonctions membres se nomment seuls.
    bool fromSelf(const NodeInfo& info, const std::string& pin = "o") const
    {
        const NodeInfo* at = &info;
        for (int depth = 0; depth < 256; ++depth) {
            const auto it = at->in.find(depth == 0 ? pin : std::string("o"));
            if (it == at->in.end() || !it->second.connected) return false;
            const auto source = va_.nodes.find(it->second.source.node);
            if (source == va_.nodes.end() || !source->second.node) return false;
            const std::string& type = source->second.node->type;
            if (type == kNodeSelf) return true;
            const BlockDef* b = source->second.block;
            const bool passes = it->second.source.pin == "out" &&
                                (type == kNodeInvoke || type == kNodeObjProp ||
                                 ((type == kNodeBundle || type == kNodeUnbundle) && b && b->input("o") && isObject(b->input("o")->type)));
            if (!passes) return false;
            at = &source->second;
        }
        return false;
    }

    // Une expression qui a un espace hors de toute parenthèse, accolade, crochet ou chaîne (0.46) : « a + b », que la droite
    // d'un opérateur met entre parenthèses ; pas « flrt::Ref<flt::Base>(objet) » ni « static_cast<double>(x + 1) ».
    static bool spacedOut(const std::string& expr)
    {
        int depth = 0;
        for (std::size_t i = 0; i < expr.size(); ++i) {
            const char c = expr[i];
            if (c == '"' || c == '\'') {
                for (++i; i < expr.size() && expr[i] != c; ++i)
                    if (expr[i] == '\\') ++i;
                continue;
            }
            if (c == '(' || c == '[' || c == '{') ++depth;
            else if (c == ')' || c == ']' || c == '}') --depth;
            else if (c == ' ' && depth == 0) return true;
        }
        return false;
    }

    // Un opérateur d'une classe (0.46), qu'applique « Additionner » ou un autre bloc à des objets : la fonction operator de
    // la classe, appelée sur l'objet de gauche, que l'expression tient le temps de l'appel ; sur « Cet objet », dans un
    // membre, sur this. L'argument a le type exact de l'entrée de l'opérateur s'il est surchargé. « Supérieur ? » et
    // « Inférieur ou égal ? » échangent les entrées, « Différent ? », « Supérieur ou égal ? » et « Inférieur ou égal ? »
    // nient le résultat ; « Additionner » et « Multiplier » à plusieurs entrées appliquent l'opérateur de proche en proche.
    //   const flrt::Ref<flt::Vecteur> add_n3 = (*flrt::use(a_n1, "VI « Main », bloc n3")) + b_n2;
    //   const bool gt_n4 = (*flrt::use(b_n2, "VI « Main », bloc n4")) < a_n1;
    void emitObjectOperator(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        const std::string where = cppStringLiteral(placeName() + ", bloc " + n.id);
        const bool swapped = b.id == "cmp.gt" || b.id == "cmp.le";
        const bool negated = b.id == "cmp.ne" || b.id == "cmp.ge" || b.id == "cmp.le";
        const std::string idPart = b.id.substr(b.id.rfind('.') == std::string::npos ? 0 : b.id.rfind('.') + 1);
        const PinDef& out = info.outputs.front();
        heading(b.name, n);
        const PinDef& first = swapped ? info.inputs[1] : info.inputs[0];
        std::string object = fromSelf(info, first.id) ? std::string() : unparenthesized(operand(info, first));   // vide : this
        Type objectType = info.in.at(first.id).type;
        for (std::size_t k = 0; k < info.operators.size(); ++k) {
            const ViInterface& oi = analysis_.vis.at(info.operators[k]).iface;
            const PinDef& right = swapped ? info.inputs[0] : info.inputs[k + 1];
            const Terminal* input = nullptr;
            const Terminal* result = nullptr;
            for (const Terminal& t : oi.inputs)
                if (!t.inout && !input) input = &t;
            for (const Terminal& t : oi.outputs)
                if (!t.inout && !result) result = &t;
            if (!input || !result) return;   // l'analyse l'a refusé
            const TypeInfo* cls = analysis_.findType(objectType);
            std::string argument = operand(info, right);
            if (cls && cls->overloadedIdents.count(oi.member)) argument = exactArgument(argument, input->type);
            if (spacedOut(argument)) argument = "(" + argument + ")";
            const std::string symbol = oi.member.substr(std::string("operator").size());
            const std::string left = object.empty() ? "(*this)" : "(*flrt::use(" + object + ", " + where + "))";
            std::string expr = left + " " + symbol + " " + argument;
            const bool last = k + 1 == info.operators.size();
            if (last && negated) expr = "!(" + expr + ")";
            const std::string var = newVar(idPart + "_" + n.id + (last ? std::string() : "_" + std::to_string(k + 1)));
            const std::string unused = !last || info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ";
            line(unused + "const " + std::string(cppType(last && (negated || symbol == "==" || symbol == "<") ? Type::Bool : result->type)) + " " + var + " = " +
                 expr + ";");
            object = var;
            objectType = result->type;
            if (last) vars_[n.id + "." + out.id] = var;
        }
    }

    // L'endroit du VI que disent les messages du programme : « VI « Mesure » », ou pour un membre de classe (0.41)
    // « membre « lire » de « Capteur » ».
    // Les deux nœuds de l'appel (0.55), sans instruction : leurs sorties lisent les arguments cachés de la fonction.
    //   Lieu de l'appel :         flrt::lieu(fl_appel), « VI « Main », bloc n7 (vi_Main.cpp, ligne 42) »
    //   Texte de l'argument :     flrt::texte_argument(fl_texte_tension), « variable « tension » »
    void emitCallNode(const NodeInfo& info)
    {
        const Node& n = *info.node;
        if (info.kind == NodeKind::CallSite) {
            vars_[n.id + ".lieu"] = "flrt::lieu(fl_appel)";
            vars_[n.id + ".vi"] = "std::string(fl_appel.vi)";
            vars_[n.id + ".bloc"] = "std::string(fl_appel.bloc)";
            vars_[n.id + ".fichier"] = "flrt::nom_de_fichier(fl_appel.fichier)";
            vars_[n.id + ".ligne"] = "fl_appel.ligne";
            return;
        }
        std::string ident;
        for (const Terminal& t : va_.iface.inputs)
            if (t.id == info.argVar) ident = t.ident;
        vars_[n.id + ".out"] = "flrt::texte_argument(fl_texte_" + ident + ")";
    }

    // Ce qui est câblé sur l'entrée « pin » d'un appel, en mots (0.55), pour « Texte de l'argument » : « constante 2.5 »,
    // « variable « tension » », « sortie « résultat » de « Additionner » ». Ce qui entre dans une structure se suit jusqu'à
    // ce qui l'alimente au-dehors.
    std::string argumentText(const NodeInfo& info, const PinDef& pin) const
    {
        const auto it = info.in.find(pin.id);
        if (it == info.in.end() || !it->second.connected)
            return "entrée non câblée" + (pin.def.isNull() ? std::string() : " (valeur initiale " + pin.def.dumpInline() + ")");
        return sourceText(*info.node, it->second.source, 0);
    }

    // La source « src » d'une valeur que reçoit le nœud « user », en mots.
    std::string sourceText(const Node& user, const Endpoint& src, int depth) const
    {
        const auto found = va_.nodes.find(src.node);
        if (found == va_.nodes.end() || !found->second.node || depth > 32) return "bloc " + src.node;
        const NodeInfo& s = found->second;
        const Node& n = *s.node;
        const auto pinName = [&](const std::vector<PinDef>& pins) {
            for (const PinDef& p : pins)
                if (p.id == src.pin) return p.name;
            return src.pin;
        };
        switch (s.kind) {
            case NodeKind::VarRead: {
                const auto v = va_.vars.find(s.var);
                return "variable « " + (v == va_.vars.end() ? s.var : v->second.name) + " »";
            }
            case NodeKind::SubVi: return "sortie « " + pinName(s.outputs) + " » du VI « " + s.callee + " »";
            case NodeKind::Code: return "sortie « " + pinName(s.outputs) + " » du nœud de code";
            case NodeKind::ArgNext: return "argument suivant du VI";
            case NodeKind::CallSite: return "lieu de l'appel";
            case NodeKind::ArgText: return "texte d'un argument";
            case NodeKind::Block: {
                const BlockDef& b = *s.block;
                if (startsWith(b.id, "const.") && b.param("value")) {
                    const Json& value = n.props.has("value") ? n.props["value"] : b.param("value")->def;
                    return "constante " + (value.isString() ? cppStringLiteral(value.asString()) : value.dumpInline());
                }
                if (n.type == kNodeEnum) return "constante « " + n.props["value"].asString() + " »";
                return (s.outputs.size() > 1 ? "sortie « " + pinName(s.outputs) + " » de « " : "« ") + b.name + " »";
            }
            default: break;
        }
        if (isStructure(s.kind)) {
            // Une source intérieure de la structure qui contient l'appel : un tunnel d'entrée, que l'on suit au-dehors ; l'indice
            // d'une boucle ; un registre.
            if (contains(n, user.id)) {
                if (src.pin == kPinIndex) return "indice i de la boucle";
                if (src.pin == kPinCount) return "nombre de tours N de la boucle";
                const Tunnel* t = n.findTunnel(src.pin);
                if (t && t->kind == "in") {
                    const auto outer = s.in.find(t->id);
                    if (outer == s.in.end() || !outer->second.connected) return "tunnel d'entrée non câblé";
                    const std::string text = sourceText(n, outer->second.source, depth + 1);
                    return t->indexing ? "élément de " + text : text;
                }
                if (t && t->kind == "shift") return "registre à décalage de la boucle";
                if (t && t->kind == "pass") return "passage entre les cadres de la séquence";
                return "bloc " + n.id;
            }
            return "sortie de " + structureWord(s.kind);
        }
        return "bloc " + n.id;
    }

    // Vrai si le nœud « id » est dans l'un des cadres de la structure n, à quelque profondeur que ce soit.
    static bool contains(const Node& n, const std::string& id)
    {
        for (const Diagram& f : n.frames)
            for (const Node& m : f.nodes)
                if (m.id == id || contains(m, id)) return true;
        return false;
    }

    static std::string structureWord(NodeKind kind)
    {
        switch (kind) {
            case NodeKind::While: return "la boucle While";
            case NodeKind::For: return "la boucle For";
            case NodeKind::Timed: return "la boucle cadencée";
            case NodeKind::Case: return "la condition";
            case NodeKind::Sequence: return "la séquence";
            case NodeKind::Disable: return "la désactivation";
            case NodeKind::Try: return "la gestion d'erreur";
            case NodeKind::Task: return "la tâche";
            case NodeKind::Exclusive: return "la section exclusive";
            case NodeKind::Specialize: return "la spécialisation";
            case NodeKind::Event: return "la structure d'événements";
            default: break;
        }
        return "la structure";
    }

    std::string placeName() const
    {
        return vi_.isMember() ? "membre « " + vi_.member + " » de « " + vi_.cls + " »" : "VI « " + vi_.name + " »";
    }

    // Les nœuds d'une classe du projet (0.41). « Cet objet » n'écrit rien : qui s'en sert nomme l'objet, this, ou la
    // référence qui le désigne, flrt::self(this).
    //   Instancier :  const flrt::Ref<flt::Compteur> compteur_n1 = flrt::make<flt::Compteur>([&](flt::Compteur& neuf_n1) { neuf_n1.fl_construire(5); }, "…");
    //   Appeler :     flrt::use(compteur_n1, "…")->incrementer(valeur_n2);     sur cet objet, dans un membre :   incrementer(valeur_n2);
    //   Détruire :    flrt::destroy(compteur_n1, "…");
    //   Méthode parente (0.44), dans un membre :   flt::Compteur::incrementer(valeur_n2);
    // Un constructeur hérité (0.44) se trouve par son nom : la classe qui n'en a pas prend celui de son ancêtre le plus proche.
    void emitClassNode(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        const std::string where = cppStringLiteral(placeName() + ", bloc " + n.id);
        if (n.type == kNodeParent) {
            heading(b.name, n);
            const ViInterface& ci = analysis_.vis.at(info.callee).iface;
            const TypeInfo* owner = analysis_.findType(project_.vis.at(info.callee).cls);
            const bool exact = owner && owner->overloadedIdents.count(ci.member);
            if (!ci.op.empty()) {
                // L'opérateur de la classe de base (0.46) : ce qu'il rend, dans la variable de sa sortie.
                //   const flrt::Ref<flt::Vecteur> parent_p1_resultat = flt::Vecteur::operator+(autre);
                std::vector<std::string> args;
                for (const Terminal& term : ci.inputs)
                    for (const PinDef& pin : info.inputs)
                        if (pin.id == term.id && !term.inout) args.push_back(exact ? exactArgument(operand(info, pin), term.type) : operand(info, pin));
                for (const Terminal& term : ci.outputs) {
                    if (term.inout) continue;
                    const std::string var = newVar("parent_" + n.id + "_" + term.ident);
                    line(std::string(info.usedOut.count(term.id) ? "" : "[[maybe_unused]] ") + "const " + cppType(term.type) + " " + var + " = flt::" + ci.owner +
                         "::" + ci.member + "(" + join(args, ", ") + ");");
                    vars_[n.id + "." + term.id] = var;
                    break;
                }
                return;
            }
            line("flt::" + ci.owner + "::" + ci.member + "(" + join(memberArgs(info, ci, exact), ", ") + ");");
            return;
        }
        const TypeInfo* t = analysis_.findType(n.props["type"].asString());
        const std::string cls = "flt::" + t->ident;
        if (n.type == kNodeSelf) {
            vars_[n.id + ".out"] = "flrt::self(this)";
            return;
        }
        heading(b.name, n);
        if (n.type == kNodeDelete) {
            line("flrt::destroy(" + unparenthesized(operand(info, *b.input("o"))) + ", " + where + ");");
            return;
        }
        if (n.type == kNodeNew && t->isSingleton) {
            // Une classe à instance unique (0.47) : son objet, créé au premier appel.
            //   const flrt::Ref<flt::Journal> journal_n1 = flt::Journal::fl_instance();
            const std::string var = newVar(toLowerAscii(cppIdent(t->name, "objet")) + "_" + n.id);
            line(std::string(info.usedOut.count("out") ? "" : "[[maybe_unused]] ") + "const flrt::Ref<" + cls + "> " + var + " = " + cls + "::fl_instance();");
            vars_[n.id + ".out"] = var;
            return;
        }
        if (n.type == kNodeNew) {
            const std::string var = newVar(toLowerAscii(cppIdent(t->name, "objet")) + "_" + n.id);
            std::string args;
            if (!info.callee.empty()) {
                // Plusieurs constructeurs (0.45) : des arguments du type exact de celui que le nœud choisit.
                const bool exact = t->overloadedIdents.count("fl_construire") > 0;
                std::vector<std::string> values;
                for (const PinDef& p : info.inputs) values.push_back(unparenthesized(exact ? exactArgument(operand(info, p), p.type) : operand(info, p)));
                const std::string fresh = newVar("neuf_" + n.id);
                args = "[&](" + cls + "& " + fresh + ") { " + fresh + ".fl_construire(" + join(values, ", ") + "); }, ";
            }
            line(std::string(info.usedOut.count("out") ? "" : "[[maybe_unused]] ") + "const flrt::Ref<" + cls + "> " + var + " = flrt::make<" + cls + ">(" +
                 args + where + ");");
            vars_[n.id + ".out"] = var;
            return;
        }
        // Appeler : les entrées et les sorties de la méthode, comme celles d'un sous-VI ; l'objet ressort tel quel.
        const ViInterface& ci = analysis_.vis.at(info.callee).iface;
        if (ci.isStatic) {
            // Une méthode de classe (0.47) : sans objet, sous le nom de la classe qui la déclare.
            //   flt::Convertisseur::vers_kelvin(celsius_n2, vers_kelvin_m1_kelvin);
            const TypeInfo* owner = analysis_.findType(project_.vis.at(info.callee).cls);
            const bool exact = owner && owner->overloadedIdents.count(ci.member) > 0;
            std::vector<std::string> args = memberArgs(info, ci, exact);
            for (std::string& a : args) a = unparenthesized(a);
            line("flt::" + ci.owner + "::" + ci.member + "(" + join(args, ", ") + ");");
            return;
        }
        const std::string object = operand(info, *b.input("o"));
        // Une fonction membre surchargée (0.45), dans la classe de l'objet ou dans celle du membre qui l'appelle sur lui-même.
        const TypeInfo* here = vi_.isMember() ? analysis_.findType(vi_.cls) : nullptr;
        const bool exact = t->overloadedIdents.count(ci.member) || (here && fromSelf(info) && here->overloadedIdents.count(ci.member));
        const std::string call = ci.member + "(" + join(memberArgs(info, ci, exact), ", ") + ");";
        line(fromSelf(info) ? call : "flrt::use(" + unparenthesized(object) + ", " + where + ")->" + call);
        vars_[n.id + ".out"] = object;
    }

    // Les arguments d'un appel de méthode (0.41), « Méthode » ou « Méthode parente » (0.44) : ses entrées comme celles
    // d'un sous-VI, une entrée et sortie dans une variable à elle, et une variable pour chaque sortie.
    // exact : une fonction membre surchargée (0.45), dont les entrées reçoivent le type exact de leur paramètre.
    std::vector<std::string> memberArgs(const NodeInfo& info, const ViInterface& ci, bool exact)
    {
        const Node& n = *info.node;
        std::vector<std::string> args;
        for (const Terminal& term : ci.inputs) {
            for (const PinDef& pin : info.inputs) {
                if (pin.id != term.id) continue;
                if (!term.inout) {
                    args.push_back(exact ? exactArgument(operand(info, pin), term.type) : operand(info, pin));
                    continue;
                }
                const std::string var = newVar(ci.member + "_" + n.id + "_" + term.ident);
                line(std::string(cppType(term.type)) + " " + var + " = " + unparenthesized(operand(info, pin)) + ";");
                args.push_back(var);
                vars_[n.id + "." + term.id] = var;
            }
        }
        for (const Terminal& term : ci.outputs) {
            if (term.inout) continue;
            const std::string var = newVar(ci.member + "_" + n.id + "_" + term.ident);
            line(std::string(cppType(term.type)) + " " + var + "{};");
            args.push_back(var);
            vars_[n.id + "." + term.id] = var;
        }
        return args;
    }

    // « Désassembler » et « Assembler » sur un objet (0.41) : ses attributs, lus et changés dans l'objet même, que le nœud
    // tient le temps de ses lectures ou de ses écritures ; sur « Cet objet », dans un membre de sa classe, sans détour.
    // Avec des tâches, chaque accès passe par le verrou des variables partagées, comme celui d'une globale.
    //   const auto objet_u1 = flrt::use(compteur_n1, "…");
    //   const int32_t valeur_u1 = objet_u1->valeur_;
    //   objet_b2->limites_.min_ = mini_n7;      dans un membre, sur cet objet :   valeur_ = add_n3;
    void emitObjectFields(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        const TypeInfo* t = analysis_.findType(b.input("o")->type);
        const std::string object = operand(info, *b.input("o"));
        heading(b.name, n);
        std::string holder;   // vide : this
        if (!fromSelf(info)) {
            holder = newVar("objet_" + n.id);
            line("const auto " + holder + " = flrt::use(" + unparenthesized(object) + ", " + cppStringLiteral(placeName() + ", bloc " + n.id) + ");");
        }
        const auto member = [&](const std::string& path) {
            std::string m;
            for (const FieldInfo* f : analysis_.fieldPath(*t, path)) m += (m.empty() ? "" : ".") + f->ident;
            return holder.empty() ? m : holder + "->" + m;
        };
        if (n.type == kNodeBundle) {
            for (const PinDef& p : b.inputs) {
                if (p.id == "o") continue;
                const std::string value = unparenthesized(operand(info, p));
                line(tasks_ ? "flrt::shared_set(" + member(p.id) + ", " + value + ");" : member(p.id) + " = " + value + ";");
            }
        } else {
            for (const PinDef& out : b.outputs) {
                if (out.id == "out") continue;
                const std::string var = newVar(cppIdent(out.name, out.id) + "_" + n.id);
                const std::string unused = info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ";
                line(unused + "const " + std::string(cppType(info.out.at(out.id))) + " " + var + " = " +
                     (tasks_ ? "flrt::shared_get(" + member(out.id) + ")" : member(out.id)) + ";");
                vars_[n.id + "." + out.id] = var;
            }
        }
        vars_[n.id + ".out"] = object;
    }

    // Le nœud « Propriétés » d'un objet (0.42) : ses lignes dans l'ordre, lues ou écrites dans l'objet même, que le nœud
    // tient le temps de son travail ; sur « Cet objet », sans détour. Hors de sa classe, un attribut privé passe par son
    // getter ou son setter ; avec des tâches, un accès direct par le verrou des variables partagées.
    //   const auto objet_p1 = flrt::use(capteur_n1, "…");
    //   const int32_t lectures_p1 = objet_p1->lectures_;
    //   double gain_p1{};
    //   objet_p1->get_gain(gain_p1);
    //   objet_p1->set_decalage(add_n3);
    void emitObjProp(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        // « Propriétés » de la classe (0.47) : ses attributs et ses constantes de classe, sous le nom de la classe qui les déclare.
        //   const int32_t compteur_p1 = flt::Mesure::compteur_;
        const bool classWide = n.props[kPropStatic].asBool(false);
        const TypeInfo* t = classWide ? analysis_.findType(n.props["type"].asString()) : analysis_.findType(b.input("o")->type);
        const std::string object = classWide ? std::string() : operand(info, *b.input("o"));
        heading(b.name, n);
        std::string holder;   // vide : this
        if (!classWide && !fromSelf(info)) {
            holder = newVar("objet_" + n.id);
            line("const auto " + holder + " = flrt::use(" + unparenthesized(object) + ", " + cppStringLiteral(placeName() + ", bloc " + n.id) + ");");
        }
        const std::string to = holder.empty() ? "" : holder + "->";
        for (const Json& item : n.props["items"].items()) {
            const std::string s = item.asString();
            const bool write = !s.empty() && s[0] == '=';
            const std::string id = write ? s.substr(1) : s;
            const FieldInfo* f = analysis_.classField(*t, id);   // un attribut hérité : « t1/f2 » (0.44)
            if (!f) continue;
            // L'accesseur d'abord, même pour un attribut public (0.43) ; l'attribut lui-même dans un membre de la classe qui le
            // déclare. Hérité (0.44), il se nomme de même : son nom C++ n'est celui d'aucun autre attribut de la chaîne.
            const std::string& via = write ? f->setter : f->getter;
            const bool direct = vi_.cls == f->owner || via.empty() || classWide;
            const TypeInfo* declarer = classWide ? analysis_.findType(f->owner) : nullptr;
            const std::string at = declarer ? "flt::" + declarer->ident + "::" : to;   // un attribut de classe (0.47)
            const auto accessor = [&](const std::string& name) { return analysis_.vis.at(memberKey(f->owner, name)).iface.member; };
            if (write) {
                const std::string value = unparenthesized(operand(info, *b.input(s)));
                // Un setter surchargé (0.45) : la valeur au type exact de l'attribut, pour que le C++ prenne le sien.
                const TypeInfo* owner = analysis_.findType(f->owner);
                const bool exact = !direct && ((owner && owner->overloadedIdents.count(accessor(via))) || t->overloadedIdents.count(accessor(via)));
                if (!direct) line(to + accessor(via) + "(" + (exact ? unparenthesized(exactArgument(value, f->type)) : value) + ");");
                else line(tasks_ ? "flrt::shared_set(" + at + f->ident + ", " + value + ");" : at + f->ident + " = " + value + ";");
                continue;
            }
            const std::string var = newVar(cppIdent(f->name, f->id) + "_" + n.id);
            const std::string unused = info.usedOut.count(id) ? "" : "[[maybe_unused]] ";
            if (direct) {
                // Une constante (0.47) ne change pas : elle se lit sans verrou.
                line(unused + "const " + std::string(cppType(f->type)) + " " + var + " = " +
                     (tasks_ && !f->isConst ? "flrt::shared_get(" + at + f->ident + ")" : at + f->ident) + ";");
            } else {
                line(std::string(cppType(f->type)) + " " + var + "{};");
                line(to + accessor(via) + "(" + var + ");");
            }
            vars_[n.id + "." + id] = var;
        }
        if (!classWide) vars_[n.id + ".out"] = object;
    }

    // La cible d'un nœud « Propriétés » ou « Méthode » de l'IHM, et les éléments de l'IHM du programme qui la montrent. Une
    // variable du VI et un décor de sa face-avant ne se voient que si le programme part de ce VI : dans sa variante
    // « face-avant ». Rien, pour un élément qui arrive sur un fil (format 54) : la table de fl_elements.cpp le dira.
    struct IhmAim {
        std::vector<const IhmElement*> elements;
        std::string slot;   // l'identifiant de la cible, pour le runtime : « v2 », « #e3 »
        std::string of;     // ce que le nœud vise, dans le nom de ses propriétés : « de « pas » »
    };
    IhmAim ihmAim(const Node& n) const
    {
        IhmAim aim;
        if (props_) aim.elements = ihmTargets(n, props_->shown, faced_);
        if (const std::string var = n.props[kIhmPropVar].asString(); !var.empty()) {
            aim.slot = var;
            const Variable* v = vi_.findVariable(var);
            aim.of = "de « " + (v ? v->name : var) + " »";
        } else if (const std::string global = n.props[kIhmPropGlobal].asString(); !global.empty()) {
            aim.slot = global;
            const auto g = analysis_.globals.find(global);
            aim.of = "de « " + (g == analysis_.globals.end() ? global : g->second.name) + " »";
        } else if (const std::string element = n.props[kIhmPropElement].asString(); !element.empty()) {
            aim.slot = "#" + element;
            aim.of = "de l'élément « " + element + " »";
        } else if (const std::string decor = n.props[kIhmPropDecor].asString(); !decor.empty()) {
            aim.slot = "#" + decor;
            aim.of = "du décor « " + faceDecorSaid(vi_, decor) + " »";
        }
        return aim;
    }

    // Le nœud « Propriétés » d'un élément de l'IHM (format 47) : ses lignes, dans l'ordre. Là où l'IHM du programme montre
    // sa cible, chaque réglage est une propriété du runtime (flrt::property, fl_panel.h), que la fenêtre reçoit avec les
    // valeurs des variables une fois que le diagramme l'a écrite ; avant, une lecture rend le réglage de la fiche, celui du
    // premier élément visé qui l'a. Une valeur écrite est ramenée dans les bornes du réglage.
    //   const double max_n3 = flrt::property<double>("v2.max", "Maximum de « pas »", 10.0).get();
    //   flrt::property<int32_t>("v2.digits", "Décimales de « pas »", -1).set(flrt::property_int(add_n4, 0, 12));
    // Ailleurs — un programme sans IHM, une bibliothèque, un VI que le programme appelle et dont la face-avant ne se voit
    // pas —, rien ne voyage : une écriture ne fait rien, une lecture rend le réglage absent.
    //   const double max_n3 = std::numeric_limits<double>::quiet_NaN();
    // Un élément dont l'ID arrive sur un fil (format 54, fl_elements.h) : ce qu'il vise se cherche d'abord dans la table du
    // programme, puis chaque ligne passe par lui.
    //   const flrt::Aimed& vise_n3 = flrt::aimed(voie, "VI « Colorer », bloc n3");
    //   const double max_n3 = flrt::aimed_get<double>(vise_n3, "max", "Maximum", std::numeric_limits<double>::quiet_NaN());
    //   flrt::aimed_set<int32_t>(vise_n3, "digits", "Décimales", flrt::property_int(add_n4, 0, 12));
    void emitIhmProp(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        const bool wired = n.props[kIhmPropWired].asBool(false);
        const IhmAim aim = ihmAim(n);
        const bool shown = wired ? props_ != nullptr : !aim.elements.empty();
        heading(b.name, n);
        if (!shown) line(wired ? "// Ce programme n'a pas d'IHM : rien ne voyage." : "// L'IHM de ce programme ne montre pas sa cible : rien ne voyage.");
        else usesProps_ = true;
        std::string target;   // l'élément reçu
        if (wired) {
            const auto needed = [&](const Json& item) { return startsWith(item.asString(), "=") || info.usedOut.count(item.asString()) > 0; };
            const std::vector<Json>& rows = n.props["items"].items();
            if (!shown) {
                line("(void)(" + ihmWired(info) + ");");
            } else if (std::any_of(rows.begin(), rows.end(), needed)) {
                target = newVar("vise_" + n.id);
                line("const flrt::Aimed& " + target + " = " + ihmWired(info) + ";");
            } else {
                line(ihmWired(info) + ";");   // rien n'en est lu : son ID se vérifie quand même
            }
        }
        for (const Json& item : n.props["items"].items()) {
            const std::string s = item.asString();
            const bool write = !s.empty() && s[0] == '=';
            const std::string id = write ? s.substr(1) : s;
            IhmKey key;
            if (!ihmKey(id, key)) continue;
            if (!write && !info.usedOut.count(id)) continue;   // une lecture que rien n'utilise
            const std::string type = cppType(key.type);
            // Le réglage de la fiche : celui du premier élément visé qui l'a ; sinon le réglage absent.
            Json designed;
            for (const IhmElement* e : aim.elements) {
                if (!ihmHas(e->kind, id)) continue;
                designed = ihmDesigned(*e, key);
                break;
            }
            const std::string initial = key.type == Type::Bool     ? (designed.asBool(false) ? "true" : "false")
                                        : key.type == Type::String ? cppStringLiteral(designed.asString())
                                        : key.type == Type::I32    ? std::to_string(designed.isNumber() ? static_cast<int>(std::lround(designed.asNumber())) : -1)
                                                                   : cppDoubleLiteral(designed.isNumber() ? designed.asNumber() : std::numeric_limits<double>::quiet_NaN());
            const std::string property = "flrt::property<" + type + ">(" + cppStringLiteral(aim.slot + "." + id) + ", " + cppStringLiteral(key.name + " " + aim.of) + ", " + initial + ")";
            const std::string through = "<" + type + ">(" + target + ", " + cppStringLiteral(id) + ", " + cppStringLiteral(key.name) + ", ";
            if (write) {
                const std::string value = unparenthesized(operand(info, *b.input(s)));
                if (!shown) {
                    line("(void)(" + value + ");");
                    continue;
                }
                // Ce que le réglage admet : un entier dans ses bornes, un nombre fini, un choix de la table, une couleur ; le
                // reste devient le réglage absent (fl_panel.h).
                std::string listed = "{";
                for (std::size_t k = 0; k < key.values.size(); ++k) listed += (k ? ", " : "") + cppStringLiteral(key.values[k].asString());
                listed += "}";
                const std::string kept = key.bounded                 ? "flrt::property_int(" + value + ", " + std::to_string(key.low) + ", " + std::to_string(key.high) + ")"
                                         : key.floored               ? "flrt::property_above(" + value + ", " + cppDoubleLiteral(key.floor) + ")"
                                         : key.type == Type::F64     ? "flrt::property_number(" + value + ")"
                                         : key.color                 ? "flrt::property_color(" + value + ", " + listed + ")"
                                         : key.choice                ? "flrt::property_choice(" + value + ", " + listed + ")"
                                                                     : value;
                line(wired ? "flrt::aimed_set" + through + kept + ");" : property + ".set(" + kept + ");");
                continue;
            }
            const std::string var = newVar(cppIdent(id, "reglage") + "_" + n.id);
            const std::string absent = key.type == Type::String ? "std::string()" : initial;   // aucun élément : le réglage absent
            line("const " + type + " " + var + " = " + (!shown ? absent : wired ? "flrt::aimed_get" + through + absent + ")" : property + ".get()") + ";");
            vars_[n.id + "." + id] = var;
        }
    }

    // Ce que vise un nœud dont l'élément arrive sur un fil (format 54) : l'appel qui le cherche dans la table du programme ;
    // l'ID seul, dans un programme sans IHM.
    std::string ihmWired(const NodeInfo& info)
    {
        const std::string id = unparenthesized(operand(info, *info.block->input(kPinIhmId)));
        if (!props_) return id;
        includes_.insert("\"fl_elements.h\"");
        return "flrt::aimed(" + id + ", " + cppStringLiteral(placeName() + ", bloc " + info.node->id) + ")";
    }

    // Le nœud « Méthode » d'un élément de l'IHM (format 52) : un appel du runtime (flrt::method_…, fl_panel.h), là où l'IHM
    // du programme montre sa cible sous une forme qui a cette méthode ; ailleurs, rien ne voyage.
    //   flrt::method_focus("v2");
    //   flrt::method_scroll("#Journal", -1);
    //   flrt::method_clear("v5", {"v5", "v6"});   // un graphe, et ce qu'il trace
    //   flrt::method_reset({"v1", "g2"});         // une commande ; celles d'un panneau, d'onglets, de la fenêtre
    //   flrt::method_show("#Reglages");           // une autre fenêtre de l'IHM (format 56) ; « front », « close » de même
    //   flrt::aimed_focus(flrt::aimed(voie, "VI « Montrer », bloc n3"));   // l'élément dont l'ID arrive sur un fil (format 54)
    void emitIhmCall(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        IhmMethod method;
        if (!ihmMethod(n.props[kIhmCallMethod].asString(), method)) return;
        const bool window = n.props[kIhmCallWindow].asBool(false);
        const IhmAim aim = window ? IhmAim() : ihmAim(n);
        const bool able = window ? props_ != nullptr : std::any_of(aim.elements.begin(), aim.elements.end(), [&](const IhmElement* e) { return ihmDoes(*e, method); });
        heading(b.name, n);
        const auto value = [&](const IhmMethod::Input& input) { return unparenthesized(operand(info, *b.input(input.id))); };
        if (n.props[kIhmPropWired].asBool(false)) {
            const std::string target = ihmWired(info);
            if (!props_) {
                line("// Ce programme n'a pas d'IHM : rien à faire.");
                line("(void)(" + target + ");");
                for (const IhmMethod::Input& input : method.inputs) line("(void)(" + value(input) + ");");
                return;
            }
            std::string call = "flrt::aimed_" + method.id + "(" + target;
            for (const IhmMethod::Input& input : method.inputs) call += ", " + value(input);
            usesProps_ = true;
            line(call + ");");
            return;
        }
        if (!able) {
            line(window ? "// Ce programme n'a pas d'IHM : rien à faire." : "// L'IHM de ce programme ne montre pas sa cible : rien à faire.");
            for (const IhmMethod::Input& input : method.inputs) line("(void)(" + value(input) + ");");
            return;
        }
        std::string call = "flrt::method_" + method.id + "(";
        if (method.id == "clear" || method.id == "reset") {
            const std::vector<std::string> ids = ihmTouched(n, props_->shown, faced_);
            if (ids.empty()) {
                line("// Aucune commande ne s'y trouve : rien à remettre.");
                return;
            }
            if (method.id == "clear") call += cppStringLiteral(aim.slot) + ", ";
            for (std::size_t k = 0; k < ids.size(); ++k) call += (k ? ", " : "{") + cppStringLiteral(ids[k]);
            call += "}";
        } else if (!window) {
            call += cppStringLiteral(aim.slot);
            for (const IhmMethod::Input& input : method.inputs) call += ", " + value(input);
        }
        usesProps_ = true;
        line(call + ");");
    }

    void emitBlock(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const BlockDef& b = *info.block;
        for (const std::string& inc : b.includes) includes_.insert(inc);
        // Un opérateur d'une classe (0.46), sur des objets.
        if (!info.operators.empty()) {
            emitObjectOperator(info);
            return;
        }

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
            if (name == "K" && info.key != Base::Unknown) {   // la clé d'un dictionnaire (0.56)
                value = cppType(Type(info.key));
                return true;
            }
            if (name == "ICI") {   // où se trouve ce bloc : pour dire d'où vient une erreur
                value = cppStringLiteral(placeName() + ", bloc " + n.id);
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
                // Une constante entière s'écrit dans la base où l'éditeur l'affiche (props.base), et dans le type
                // que dit son nœud (0.39).
                const Type type = p->id == "value" && info.represented != Type::Unknown ? info.represented : p->type;
                value = literal(n.props.has(p->id) ? n.props[p->id] : p->def, type, n.props["base"].asString());
                return true;
            }
            return false;
        };
        // L'expression du bloc : celle des entiers non signés s'il en a une et s'il calcule sur eux (0.39 : l'opposé,
        // la valeur absolue).
        const std::string& exprTemplate =
            !b.exprUnsigned.empty() && isIntegerBase(info.generic.base) && !isSignedBase(info.generic.base) ? b.exprUnsigned : b.expr;
        // Un opérateur du C++ calcule en int sur un entier de 8 ou 16 bits (« narrow », 0.39) : le résultat revient
        // à son type, où un débordement reboucle.   static_cast<uint8_t>(x + y)
        const auto narrowed = [&](const std::string& expression, Type result) {
            if (!b.narrow || !isNarrowBase(result.base)) return expression;
            return "static_cast<" + cppType(result.withRank(0)) + ">(" + unparenthesized(expression) + ")";
        };

        const std::string idPart = b.id.substr(b.id.rfind('.') == std::string::npos ? 0 : b.id.rfind('.') + 1);
        std::string expanded, unknown;

        // Les nœuds d'une classe, et « Assembler » ou « Désassembler » sur un objet (0.41).
        if (n.type == kNodeNew || n.type == kNodeInvoke || n.type == kNodeDelete || n.type == kNodeSelf || n.type == kNodeParent) {
            emitClassNode(info);
            return;
        }
        if ((n.type == kNodeBundle || n.type == kNodeUnbundle) && b.input("o") && isObject(b.input("o")->type)) {
            emitObjectFields(info);
            return;
        }
        if (n.type == kNodeObjProp) {
            emitObjProp(info);
            return;
        }
        if (n.type == kNodeIhmProp) {
            emitIhmProp(info);
            return;
        }
        if (n.type == kNodeIhmCall) {
            emitIhmCall(info);
            return;
        }

        if (n.type == kNodeBundle && b.outputs.size() == 1) {
            // « Assembler » (0.38) : le cluster part de celui que reçoit l'entrée « à partir de », ou des valeurs
            // initiales de son type, puis reçoit chaque champ montré.
            //   flt::Mesure bundle_n4{};              ou   flt::Mesure bundle_n4 = base;
            //   bundle_n4.valeur = add_n2;
            //   bundle_n4.limites.min = mini_n7;      le champ d'un champ (0.40)
            const PinDef& out = b.outputs[0];
            const Type type = info.out.at(out.id);
            const TypeInfo* named = analysis_.findType(type);
            const auto from = info.in.find("o");
            const bool based = from != info.in.end() && from->second.connected;
            std::vector<std::string> sets;
            for (const PinDef& p : b.inputs) {
                if (!named || p.id == "o") continue;
                std::string member;
                for (const FieldInfo* f : analysis_.fieldPath(*named, p.id)) member += "." + f->ident;
                if (!member.empty()) sets.push_back(member + " = " + unparenthesized(operand(info, p)) + ";");
            }
            const std::string var = newVar(idPart + "_" + n.id);
            heading(b.name, n);
            line(std::string(info.usedOut.count(out.id) ? "" : "[[maybe_unused]] ") + (sets.empty() ? "const " : "") + cppType(type) + " " + var +
                 (based ? " = " + unparenthesized(operand(info, *b.input("o"))) : std::string("{}")) + ";");
            for (const std::string& set : sets) line(var + set);
            vars_[n.id + "." + out.id] = var;
            return;
        }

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
                const Type item = info.in.at(p.id).type.withRank(0);   // une chaîne, un cluster se passent par référence
                params.push_back((item == Type::String || item.base == Base::Cluster ? "const " + cppType(item) + "&" : std::string(cppType(item))) + " " + name);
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
            expandTemplate(exprTemplate, resolveElement, expanded, unknown);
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
                 cppType(result.withRank(0)) + " { return " + unparenthesized(narrowed(expanded, result)) + "; }, " + join(args, ", ") + ");");
            vars_[n.id + "." + out.id] = var;
            return;
        }

        if (b.expr.empty() && b.code.empty()) {
            // Chaque sortie a sa propre expression (0.19) : une ligne chacune, sous le nom de la sortie.
            //   const int32_t rows_n5 = matrix_n3.rows();
            heading(b.name, n);
            for (const PinDef& out : b.outputs) {
                expandTemplate(out.expr, resolve, expanded, unknown);
                // « Désassembler » (0.38) : la sortie porte l'identifiant de son champ, la variable son nom.
                const std::string var = newVar((n.type == kNodeUnbundle ? cppIdent(out.name, out.id) : out.id) + "_" + n.id);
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
                    expandTemplate(exprTemplate, resolve, expanded, unknown);
                    expanded = narrowed(expanded, info.out.at(copy.id));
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
                    expandTemplate(exprTemplate, resolve, expanded, unknown);
                    expanded = narrowed(expanded, info.out.at(out.id));
                    accumulator = expanded;
                }
            } else {
                expandTemplate(exprTemplate, resolve, expanded, unknown);
                expanded = narrowed(expanded, info.out.at(out.id));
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

        // Les lignes que ses réglages gardent (« when »).
        std::vector<std::string> code;
        for (const CodeLine& one : b.code)
            if (std::all_of(one.when.begin(), one.when.end(), [&](const LineCondition& c) { return holds(info, c); })) code.push_back(one.text);

        // Une sortie que rien ne lit, ni un fil ni le code du bloc lui-même, est tout de même affectée :
        // sans marque, le compilateur signalerait une variable qui ne sert pas.
        std::map<std::string, int> mentions;
        for (const std::string& tpl : code) {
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
        for (const std::string& tpl : code) {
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
        // Les VI que son texte appelle par leur nom (0.55) : leur en-tête, en tête du fichier.
        for (const std::string& callee : info.named) calleeHeaders_.insert(analysis_.vis.at(callee).iface.funcName + ".h");
        std::vector<std::string> params, args;
        // Sa fonction n'est pas un modèle (0.55) : ses paramètres ont leur type, même dans le corps d'un VI générique.
        const auto plain = [](Type t) {
            const TypeParamScope none(Type::Unknown);
            return cppType(t);
        };
        for (const PinDef& pin : info.inputs) {
            const bool byReference =
                pin.type == Type::String || pin.type.isArray() || pin.type == Type::Matrix || pin.type == Type::Instrument || isReference(pin.type) ||
                pin.type.base == Base::Cluster || pin.type == Type::Image || pin.type == Type::Sound || isDict(pin.type);
            params.push_back((byReference ? "const " + plain(pin.type) + "& " : plain(pin.type) + " ") + pin.name);
            args.push_back(unparenthesized(operand(info, pin)));
        }
        for (const PinDef& pin : info.outputs) {
            const std::string var = newVar(pin.name + "_" + n.id);
            line(cppType(pin.type) + " " + var + "{};");
            params.push_back(plain(pin.type) + "& " + pin.name);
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
        if (info.kind == NodeKind::For && isParallel(n)) {
            emitParallelFor(info);
            return;
        }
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
                    if (alwaysCopy_ || live(v) || contentChanges(n, v)) turnCopies.push_back({&t, &v});   // sur la face-avant (0.59) : toujours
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
            emitScope(info.frameOrder[f], n.id, n.frames[f]);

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
                cut(elseStart);
            } else if (elseStart == ifEnd) {
                const std::string indent(static_cast<std::size_t>(depth_ - 1) * 4, ' ');
                swap(ifStart, elseEnd - ifStart, indent + "if (" + negated(selector) + ") {\n");
            }
        }
        close("}");

        // Après la boucle, un registre sur une variable donne la valeur de la variable : la variable
        // elle-même, ou sa copie si elle peut changer avant que cette valeur ait servi.
        for (const auto& rv : onVariables) {
            if (!info.usedOut.count(rv.first->id)) continue;
            const VarInfo& v = *rv.second;
            if (!alwaysCopy_ && !live(v) && !changesWhileUsed(info, v)) {
                vars_[outer(rv.first->id)] = v.ident;
                continue;
            }
            const std::string var = newVar(localName(v) + "_" + n.id);
            line("const " + cppType(v.type) + " " + var + " = " + v.ident + ";   // après la boucle");
            vars_[outer(rv.first->id)] = var;
        }
    }

    // Boucle For aux tours parallèles (0.34). Son cadre devient le corps d'une fonction sans nom, celle d'un
    // tour, que flrt::parallel_for exécute sur plusieurs fils d'exécution avant de les attendre. Un tunnel
    // de sortie indexé a une case par tour (flrt::Slots), que chaque tour remplit sans gêner les autres ; un
    // tunnel de sortie ordinaire garde la valeur du dernier tour, N − 1. Pas de registre : l'analyse les refuse.
    //
    //   // Boucle For aux tours parallèles [n4]
    //   flrt::Slots<double> tours_n4_t2(n_n4);   // tunnel de sortie indexé : une case par tour
    //   flrt::parallel_for(n_n4, 0, "un tour de la boucle For n4 du VI « Main »", [&](const int32_t i_n4) {
    //       const double elem_n4_t1 = flrt::at(voies, i_n4);
    //       ...
    //       tours_n4_t2.put(i_n4, ...);
    //   });
    //   const std::vector<double> tunnel_n4_t2 = tours_n4_t2.take();
    void emitParallelFor(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const auto inner = [&](const std::string& pin) { return n.id + ":" + pin; };
        const auto outer = [&](const std::string& pin) { return n.id + "." + pin; };
        heading("Boucle For aux tours parallèles", n);

        // Ce que la boucle reçoit de l'extérieur : les tours le lisent, aucun ne l'écrit.
        std::vector<Indexed> indexed;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "in") continue;
            const InputInfo& ii = info.in.at(t.id);
            if (!ii.connected) continue;
            if (t.indexing) indexed.push_back({&t, valueOf(ii.source)});
            else vars_[inner(t.id)] = valueOf(ii.source);
        }

        // Nombre de tours : N, limité par la taille des tableaux indexés en entrée.
        const InputInfo& wired = info.in.at(kPinCount);
        std::vector<std::string> limits;
        if (wired.connected) limits.push_back(valueOf(wired));
        for (const Indexed& x : indexed) limits.push_back("flrt::size(" + x.array + ")");
        std::string count = limits.empty() ? std::string("0") : limits[0];
        if (limits.size() > 1) count = "flrt::fewest(" + join(limits, ", ") + ")";
        if (!isSimpleToken(count)) {
            const std::string var = newVar("n_" + n.id);
            line("const int32_t " + var + " = " + count + ";");
            count = var;
        }
        vars_[inner(kPinCount)] = count;

        // Tunnels de sortie lus à l'extérieur.
        struct Output {
            const Tunnel* tunnel;
            std::string var;     // la variable lue après la boucle
            std::string slots;   // tunnel indexé : ses cases, une par tour
        };
        std::vector<Output> outputs;
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "out" || !info.usedOut.count(t.id)) continue;
            const std::string var = newVar("tunnel_" + n.id + "_" + t.id);
            vars_[outer(t.id)] = var;
            if (t.indexing) {
                const std::string slots = newVar("tours_" + n.id + "_" + t.id);
                line("flrt::Slots<" + cppType(info.out.at(t.id).element()) + "> " + slots + "(" + count +
                     ");   // tunnel de sortie indexé : une case par tour");
                outputs.push_back({&t, var, slots});
                continue;
            }
            // Une valeur qui traverse la boucle, d'un tunnel d'entrée à ce tunnel de sortie, se prend à l'entrée.
            const std::string through = throughTunnel(info, t);
            const auto entering = through.empty() ? vars_.end() : vars_.find(inner(through));
            if (entering != vars_.end()) {
                line("const " + std::string(cppType(info.out.at(t.id))) + " " + var + " = " + unparenthesized(entering->second) +
                     ";   // traverse la boucle");
                continue;
            }
            line(cppType(info.out.at(t.id)) + " " + var + "{};   // tunnel de sortie : la valeur du dernier tour");
            outputs.push_back({&t, var, std::string()});
        }

        const std::string index = newVar("i_" + n.id);
        vars_[inner(kPinIndex)] = index;
        const std::string name = cppStringLiteral("un tour de la boucle For " + n.id + " du " + placeName());
        const std::string head = "flrt::parallel_for(" + count + ", " + std::to_string(parallelWorkers(n)) + ", " + name + ", [&](const int32_t";
        tapError("relay", n.id);
        const std::size_t openAt = body_.size();
        open(head + " " + index + ") {");
        const std::size_t inside = body_.size();

        // Élément courant de chaque tableau indexé que le tour lit.
        for (const Indexed& x : indexed) {
            if (!info.innerUsed.count(x.tunnel->id)) continue;
            const std::string var = newVar("elem_" + n.id + "_" + x.tunnel->id);
            line("const " + cppType(info.innerOut.at(x.tunnel->id)) + " " + var + " = flrt::at(" + x.array + ", " + index + ");");
            vars_[inner(x.tunnel->id)] = var;
        }
        emitScope(info.frameOrder[0], n.id, n.frames[0]);

        // Fin du tour : ses lectures se font avec la structure comme propriétaire.
        const std::string outerOwner = owner_;
        owner_ = n.id;
        const std::map<std::string, InputInfo>& sinks = info.innerIn[0];
        if (!outputs.empty()) gap();
        for (const Output& out : outputs) {
            const InputInfo& value = sinks.at(out.tunnel->id);
            if (!out.slots.empty()) line(out.slots + ".put(" + index + ", " + unparenthesized(valueOf(value)) + ");");
            else line("if (" + index + " == " + count + " - 1) " + out.var + " = " + valueOf(value) + ";   // le dernier tour");
        }
        owner_ = outerOwner;
        // Un tour qui ne lit pas son numéro : le paramètre reste sans nom, pour ne pas en être un inutilisé.
        if (!namedInCode(body_.substr(inside), index) && !tapped(inside, index)) {
            const std::string indent(static_cast<std::size_t>(depth_ - 1) * 4, ' ');
            swap(openAt, inside - openAt, indent + head + ") {\n");
        }
        close("});");
        for (const Output& out : outputs)
            if (!out.slots.empty())
                line("const " + std::string(cppType(info.out.at(out.tunnel->id))) + " " + out.var + " = " + out.slots + ".take();");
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
            // Ce qui revient est le registre lui-même : l'objet (0.41) que « Méthode » rend tel qu'il l'a reçu.
            if (unparenthesized(value) == r.var) continue;
            if (crossed) {
                const std::string tmp = newVar((r.stem.empty() ? r.var : r.stem) + "_suivant");
                line("const " + std::string(cppType(info.out.at(r.tunnel->id))) + " " + tmp + " = " + value + ";");
                value = tmp;
            }
            updates.push_back({r.var, value});
        }
        for (const auto& u : updates) line(u.first + " = " + u.second + ";");
        // « Arrêter si vrai », ou « continuer si vrai » : la même borne, lue dans l'autre sens. Une tâche priée
        // de s'arrêter (0.33) arrête aussi la boucle, comme si sa condition le disait.
        if (info.kind == NodeKind::While) {
            std::string condition = continuesWhileTrue(n) ? negated(stop) : stop;
            if (stops_) condition = condition == "false" ? std::string("flrt::stop_requested()")
                                                         : (isSimpleToken(condition) || condition[0] == '!' ? condition : "(" + condition + ")") +
                                                               " || flrt::stop_requested()";
            line("if (" + condition + ") break;");
        }
        if (info.kind == NodeKind::Timed) {
            // Dans cet ordre : s'arrêter ; sinon repartir du tour 0 si on le demande ; sinon s'arrêter au
            // bout de N tours ; sinon attendre l'échéance du tour suivant.
            if (!stop.empty() && stop != "false") line("if (" + stop + ") break;");
            if (!reset.empty() && reset != "false") line((reset == "true" ? std::string() : "if (" + reset + ") ") + pacer + ".restart();");
            if (!turns.empty()) line("if (" + pacer + ".done(" + turns + ")) break;");
            line(pacer + ".wait(" + (period.empty() ? std::string("0.0") : period) + ");");
            // Une tâche priée de s'arrêter (0.33) : l'attente a tourné court, et la boucle s'arrête.
            if (stops_) line("if (flrt::stop_requested()) break;");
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
        emitScope(info.frameOrder[f], n.id, n.frames[f]);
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
        const Piece last = take(lastAt);
        fresh_ = lastFresh;
        const bool always = !last.text.empty();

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
            cut(guardAt);
            depth_ = depth;
            fresh_ = guardFresh;
            if (always) {
                put(last);
                fresh_ = false;
            } else if (body_.size() == before) {
                cut(start);
                fresh_ = wasFresh;
            }
            return;
        }

        if (info.catches) {
            close("} catch (...) {   // en cas d'erreur");
            ++depth_;
            fresh_ = true;
            const std::size_t handler = body_.size();
            tapError("caught", n.id);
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
                if (value != "false") tapError("relay", n.id);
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
            tapError("caught", n.id);
            line(pending + " = std::current_exception();");
            close("}");
            put(last);
            fresh_ = false;
            tapError("relay", n.id);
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
            cut(start);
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
            cut(start);
            fresh_ = wasFresh;
        }
    }

    // Tâche (0.29). Son cadre devient le corps d'une fonction sans nom, que flrt::Task exécute dans un fil
    // à elle dès sa création ; le diagramme continue pendant ce temps. Ce qui entre par un tunnel est
    // pris au départ : une variable intermédiaire ne change plus d'ici à ce que la tâche soit attendue,
    // ni une variable que rien n'écrit ; tout le reste (une variable écrite, une expression) est copié. Un
    // tunnel de sortie est une variable déclarée avant la tâche, qu'elle remplit, et qu'on ne lit qu'après
    // l'avoir attendue (emitScope) ; join() relance l'erreur qui l'aurait arrêtée.
    //
    //   // Tâche [n5]
    //   const int32_t entree_n5_t1 = compteur;   // pris au départ de la tâche
    //   double tunnel_n5_t2{};   // tunnel de sortie
    //   flrt::Task tache_n5("la tâche « Acquisition »", [&] {
    //       ...
    //       tunnel_n5_t2 = ...;
    //   });
    //   ...
    //   tache_n5.join();   // attend la fin de la tâche [n5], et relance son erreur
    void emitTask(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::size_t start = body_.size();
        const bool wasFresh = fresh_;
        heading("Tâche", n);
        for (const Tunnel& t : n.tunnels) {
            if (t.kind != "in") continue;
            const InputInfo& ii = info.in.at(t.id);
            if (!ii.connected) continue;
            const std::string value = valueOf(ii.source);
            if (!info.innerUsed.count(t.id) || isLiteralValue(value) || (isLocalName(value) && temps_.count(value)) || neverWritten(value)) {
                vars_[n.id + ":" + t.id] = value;
                continue;
            }
            const std::string var = newVar("entree_" + n.id + "_" + t.id);
            const std::string type = isConcrete(ii.sourceType) ? cppType(ii.sourceType) : std::string("auto");
            line("const " + type + " " + var + " = " + unparenthesized(value) + ";   // pris au départ de la tâche");
            vars_[n.id + ":" + t.id] = var;
        }
        const std::vector<Register> outputs = declareOutputs(info);
        const std::string task = newVar("tache_" + n.id);
        // Le jeton d'arrêt câblé sur la tâche (0.33) ; sans lui, elle prend celui du fil qui la lance.
        std::string token;
        const auto tokenIn = info.in.find(kPinToken);
        if (tokenIn != info.in.end() && tokenIn->second.connected) token = unparenthesized(valueOf(tokenIn->second.source)) + ", ";
        // Son nom (0.34), pour le message d'un interblocage : celui qu'on lui a donné, sinon son repère.
        const std::string given = taskName(n);
        const std::string name =
            cppStringLiteral(given.empty() ? "la tâche " + n.id + " du " + placeName() : "la tâche « " + given + " »");
        open("flrt::Task " + task + "(" + name + ", " + token + "[&] {");
        const std::size_t inside = body_.size();
        emitFrame(info, 0, outputs);
        if (body_.size() == inside) {   // une tâche vide ne part pas
            cut(start);
            --depth_;
            fresh_ = wasFresh;
            return;
        }
        close("});");
        pendingTasks_.back().push_back({n.id, task});
    }

    // Section exclusive (0.33) : son cadre s'exécute sous le verrou des variables partagées. Toute autre
    // lecture ou écriture d'une variable partagée, et toute autre section exclusive, attendent qu'il finisse.
    //
    //   // Section exclusive [n7]
    //   {
    //       const flrt::Guard section_n7(flrt::Lock::Shared, "VI « Main », section exclusive n7");
    //       ...
    //   }
    void emitExclusive(const NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::size_t start = body_.size();
        const bool wasFresh = fresh_;
        heading("Section exclusive", n);
        bindInputs(info);
        const std::vector<Register> outputs = declareOutputs(info);
        // Un verrou ou un sémaphore câblé : la section le tient, et n'exclut que les sections du même verrou.
        std::string lock;
        const auto lockIn = info.in.find(kPinLock);
        if (lockIn != info.in.end() && lockIn->second.connected) lock = unparenthesized(valueOf(lockIn->second.source));
        open("{");
        const std::string where = cppStringLiteral(placeName() + ", section exclusive " + n.id);
        // Le garde ne se lit jamais : il agit par sa construction et sa destruction. Ce n'est pas une variable
        // intermédiaire, que markUnused marquerait [[maybe_unused]].
        const std::string guard = newVar("section_" + n.id);
        temps_.erase(guard);
        if (lock.empty())
            line("const flrt::Guard " + guard + "(flrt::Lock::Shared, " + where + ");   // les variables partagées attendent la fin de la section");
        else if (lockIn->second.type == Type::Semaphore)
            line("const flrt::Hold " + guard + "(" + lock + ", " + where + ");   // une place du sémaphore, rendue à la fin de la section");
        else if (lockIn->second.type == Type::RwLock)
            // Un verrou lecteurs-écrivain (0.34) : pour lire, avec les autres lecteurs, ou pour écrire, seule.
            line("const flrt::Hold " + guard + "(" + lock + ", " + (readsOnly(n) ? "true" : "false") + ", " + where + ");   // le verrou, tenu pour " +
                 (readsOnly(n) ? "lire" : "écrire") + ", rendu à la fin de la section");
        else
            line("const flrt::Hold " + guard + "(" + lock + ", " + where + ");   // le verrou, rendu à la fin de la section");
        const std::size_t inside = body_.size();
        emitFrame(info, 0, outputs);
        if (body_.size() == inside) {   // une section vide ne prend pas le verrou
            cut(start);
            --depth_;
            fresh_ = wasFresh;
            return;
        }
        close("}");
    }

    // Une variable du VI, ou une globale, que rien n'écrit : elle ne change pas pendant qu'une tâche la lit.
    bool neverWritten(const std::string& ident) const
    {
        for (const auto& kv : va_.vars) {
            const VarInfo& v = kv.second;
            if (v.ident != ident) continue;
            if (v.scope == "global") return analysis_.globals.count(kv.first) && analysis_.globals.at(kv.first).writes == 0;
            return v.writes == 0;
        }
        return false;
    }

    // Un littéral, nombre ou booléen : rien qu'une tâche aurait à copier.
    static bool isLiteralValue(const std::string& s)
    {
        if (s == "true" || s == "false") return true;
        const std::size_t first = !s.empty() && s[0] == '-' ? 1 : 0;
        if (first >= s.size() || s[first] < '0' || s[first] > '9') return false;
        for (std::size_t k = first; k < s.size(); ++k) {
            const char c = s[k];
            const bool alnum = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
            const bool exponent = (c == '-' || c == '+') && (s[k - 1] == 'e' || s[k - 1] == 'E');
            if (!alnum && c != '.' && !exponent) return false;
        }
        return true;
    }

    // Identifiant local à la fonction (variable, paramètre, résultat d'un bloc), par opposition à un
    // littéral, une globale ou une expression.
    static bool isLocalName(const std::string& expr)
    {
        if (!isSimpleToken(expr) || expr.find(':') != std::string::npos || expr.find('.') != std::string::npos) return false;
        return !(expr[0] >= '0' && expr[0] <= '9') && expr != "true" && expr != "false";
    }

    // Structure de spécialisation (0.57) : l'instance du VI générique n'en génère que le cadre que T choisit ; le choix est
    // fait à la compilation, rien ne se décide à l'exécution.
    void emitSpecialize(const NodeInfo& info)
    {
        const Node& n = *info.node;
        if (info.chosen < 0 || static_cast<std::size_t>(info.chosen) >= n.frames.size()) return;   // l'analyse l'a dit
        const std::size_t f = static_cast<std::size_t>(info.chosen);
        const std::string title = "// Structure de spécialisation [" + n.id + "] : cadre « " + commentText(specializeFrameLabel(n.frames[f])) + " »";
        bindInputs(info);
        gap();
        const std::size_t titleAt = body_.size();
        line(title);
        const std::vector<Register> outputs = declareOutputs(info);
        if (!emitBlockFrame(info, f, outputs, "spécialisation") && outputs.empty()) {
            cut(titleAt);
            line(title + ", rien à exécuter");
        }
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
                cut(titleAt);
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
            const Piece piece = take(start);
            fresh_ = wasFresh;
            return piece;
        };
        const Piece active = capture(0, "actif");
        const Piece inactive = capture(1, "inactif");
        if (active.text.empty() && inactive.text.empty()) return;
        // Selon le mode Débogage, les directives de toujours ; selon une condition, #ifdef X, #ifndef X ou #if.
        const std::string open = state == kDisableMacro ? conditionDirective(condition, false) : std::string("#if defined(FL_DEBUG)");
        const std::string openNot = state == kDisableMacro ? conditionDirective(condition, true) : std::string("#if !defined(FL_DEBUG)");
        body_ += (active.text.empty() ? openNot : open) + "\n";
        put(active);
        if (!active.text.empty() && !inactive.text.empty()) body_ += "#else\n";
        put(inactive);
        body_ += "#endif\n";
        fresh_ = false;
    }

    // L'élément dont ce cadre attend un geste (format 51) est-il sur l'IHM de ce programme ? target : le nom qu'il a pour elle
    // (gestureTarget, view.h) ; vide : la fenêtre, que tout programme à IHM a.
    bool gestureHere(const EventWish& w, std::string& target) const
    {
        if (!props_) return false;
        const IhmShown& shown = props_->shown;
        const std::string item = w.element.empty() ? w.decor : w.element;
        target = item.empty() ? w.var : gestureTarget(item);
        // Une globale dont ce VI ne lit pas la valeur n'est pas parmi ses variables.
        const auto v = va_.vars.find(w.var);
        if (!w.var.empty()) return v == va_.vars.end() || v->second.scope == "global" ? shown.globals.count(w.var) > 0 : faced_ && shown.vars.count(w.var) > 0;
        if (!w.element.empty()) return shown.elements.count(w.element) > 0;
        return w.decor.empty() || (faced_ && shown.decors.count(w.decor) > 0);
    }

    // Structure d'événements (format 46). Sa file est déclarée une fois, à côté de la fonction du VI : inscrite avant main,
    // elle reçoit ce que fait l'utilisateur même entre deux passages. À chaque passage, la structure y prend l'événement
    // suivant, le temps du cadre qui le traite.
    //
    //   namespace {
    //   flrt::EventPort evenements_n12({
    //       {0, flrt::kEventValue, "v1", false},   // « marche » : valeur changée
    //       {1, flrt::kEventClosed, "", false}     // fenêtre fermée
    //   });
    //   }
    //   …
    //   {
    //       const flrt::EventTaken evenement_n12(evenements_n12, 100, 2, "VI « Main », bloc n12");
    //       switch (evenement_n12.frame()) {
    //           case 0: {   // « marche » : valeur changée
    //               const bool valeur_n12 = flrt::event_value<bool>(evenement_n12.value());
    //               …
    //               break;
    //           }
    //           case 2: break;   // délai écoulé : rien à faire
    //           default: break;
    //       }
    //   }
    //
    // Une commande qui n'en est pas une dans ce programme — une variable que son IHM ne règle pas, ou toute variable d'un
    // VI appelé comme un sous-VI — n'est pas dans la file : son événement ne viendrait jamais, et son cadre reste là, sans
    // rien pour l'exécuter. De même un geste (format 51) sur un élément que son IHM ne montre pas.
    //
    //       {2, flrt::kEventClick, "#Texte1", false, "Texte1"}   // « Texte1 » : clic
    void emitEvents(const NodeInfo& info)
    {
        const Node& n = *info.node;
        includes_.insert("\"fl_events.h\"");
        heading("Structure d'événements", n);
        bindInputs(info);
        const std::vector<Register> outputs = declareOutputs(info);

        // Ce que ses cadres attendent ; et, par cadre, si l'une de ses commandes en est une ici.
        const std::string port = reserve("evenements_" + n.id);
        std::vector<std::pair<std::string, std::string>> wishes;   // la ligne, son commentaire
        std::vector<char> heard(n.frames.size(), 0);
        bool gestures = false;   // l'un d'eux attend un geste sur un élément (format 51)
        std::vector<std::string> labels(n.frames.size());
        for (std::size_t f = 0; f < n.frames.size() && f < info.events.size(); ++f) {
            std::vector<std::string> values, others;
            for (const EventWish& w : info.events[f]) {
                if (w.kind == kEventClosed) {
                    wishes.push_back({"{" + std::to_string(f) + ", flrt::kEventClosed, \"\", false}", "fenêtre fermée"});
                    others.push_back("fenêtre fermée");
                } else if (w.kind == kEventTimeout) {
                    others.push_back("délai écoulé");
                } else if (const IhmGesture* gesture = ihmGesture(w.kind)) {
                    const std::string comment = (w.said.empty() ? "la fenêtre" : "« " + commentText(w.said) + " »") + " : " + gesture->said;
                    others.push_back(comment);
                    gestures = true;
                    std::string target;
                    if (!gestureHere(w, target)) continue;
                    wishes.push_back({"{" + std::to_string(f) + ", flrt::" + gesture->constant + ", " + cppStringLiteral(target) + ", false, " + cppStringLiteral(w.said) + "}",
                                      comment});
                } else if (const auto found = va_.vars.find(w.var); found != va_.vars.end()) {
                    const VarInfo& v = found->second;
                    values.push_back("« " + commentText(v.name) + " »");
                    if (!live(v) || !controlOf(v)) continue;
                    heard[f] = 1;
                    if (v.scope == "global") usesGlobals_ = true;   // fl_globals.h, et fl_panel.h avec lui
                    wishes.push_back({"{" + std::to_string(f) + ", flrt::kEventValue, " + cppStringLiteral(v.id) + ", " + (w.last ? "true" : "false") + "}",
                                      "« " + commentText(v.name) + " » : valeur changée" + (w.last ? ", le dernier seulement" : "")});
                }
            }
            std::vector<std::string> parts;
            if (!values.empty()) parts.push_back(join(values, ", ") + " : valeur changée");
            for (const std::string& o : others) parts.push_back(o);
            labels[f] = parts.empty() ? std::string("aucun événement") : join(parts, " ; ");
        }
        std::string& f = functions_;
        f += "// La file de la structure d'événements [" + n.id + "] : ce que ses cadres attendent. Inscrite avant main, elle reçoit ce que\n";
        f += "// fait l'utilisateur même entre deux passages.\n";
        if (wishes.empty()) {
            f += "flrt::EventPort " + port + "({});   // " + (gestures ? "rien de ce qu'elle attend" : "aucune de ses commandes") + " n'est sur l'IHM de ce programme\n\n";
        } else {
            std::size_t width = 0;
            for (std::size_t k = 0; k < wishes.size(); ++k) width = (std::max)(width, wishes[k].first.size() + (k + 1 < wishes.size() ? 1 : 0));
            f += "flrt::EventPort " + port + "({\n";
            for (std::size_t k = 0; k < wishes.size(); ++k) {
                const std::string text = wishes[k].first + (k + 1 < wishes.size() ? "," : "");
                f += "    " + text + std::string(width - text.size(), ' ') + "   // " + wishes[k].second + "\n";
            }
            f += "});\n\n";
        }

        // Le délai : des millisecondes ; non câblé, la structure attend sans délai.
        const auto timeout = info.in.find(kPinTimeout);
        const std::string delay = timeout != info.in.end() && timeout->second.connected ? unparenthesized(valueOf(timeout->second)) : std::string("-1");
        open("{");
        const std::string taken = newVar("evenement_" + n.id);
        line("const flrt::EventTaken " + taken + "(" + port + ", " + delay + ", " + std::to_string(info.timeoutFrame) + ", " +
             cppStringLiteral(placeName() + ", bloc " + n.id) + ");");
        open("switch (" + taken + ".frame()) {");
        for (std::size_t k = 0; k < n.frames.size(); ++k) {
            const std::size_t start = body_.size();
            const bool wasFresh = fresh_;
            open("case " + std::to_string(k) + ": {   // " + labels[k]);
            // Ce que le cadre lit de son événement.
            vars_[n.id + ":" + kPinEventSource] = taken + ".source()";
            vars_[n.id + ":" + kPinEventTime] = taken + ".time()";
            vars_[n.id + ":" + kPinEventWhat] = taken + ".what()";
            vars_[n.id + ":" + kPinEventX] = taken + ".x()";
            vars_[n.id + ":" + kPinEventY] = taken + ".y()";
            vars_[n.id + ":" + kPinEventKey] = taken + ".key()";
            vars_[n.id + ":" + kPinEventRow] = taken + ".row()";
            vars_[n.id + ":" + kPinEventCol] = taken + ".col()";
            vars_[n.id + ":" + kPinEventName] = taken + ".name()";
            const Type type = k < info.eventValue.size() ? info.eventValue[k] : Type::Unknown;
            for (const char* pin : {kPinEventValue, kPinEventBefore}) {
                vars_.erase(n.id + ":" + pin);
                if (k >= info.innerReads.size() || !info.innerReads[k].count(pin) || !isConcrete(type)) continue;
                const bool before = pin == std::string(kPinEventBefore);
                const std::string var = newVar((before ? "avant_" : "valeur_") + n.id);
                // Un cadre dont aucune commande n'est sur l'IHM de ce programme ne s'exécute pas : sa valeur n'est là que
                // pour que son code compile, sans rien demander à la face-avant.
                if (heard[k]) line("const " + cppType(type) + " " + var + " = flrt::event_value<" + cppType(type) + ">(" + taken + (before ? ".before()" : ".value()") + ");");
                else line("const " + cppType(type) + " " + var + "{};   // aucune commande de ce cadre n'est sur l'IHM de ce programme");
                vars_[n.id + ":" + pin] = var;
            }
            const std::size_t declared = body_.size();
            emitFrame(info, k, outputs);
            if (body_.size() == declared) {
                // Rien à exécuter : une ligne, qui dit quand même ce que le cadre attend.
                cut(start);
                --depth_;
                fresh_ = wasFresh;
                line("case " + std::to_string(k) + ": break;   // " + labels[k] + " : rien à faire");
                continue;
            }
            line("break;");
            close("}");
        }
        line("default: break;");
        close("}");
        close("}");
    }

    // Condition sur un entier ou une chaîne : un cas par valeur ou groupe de valeurs, et un cas par défaut.
    void emitCases(const NodeInfo& info)
    {
        const Node& n = *info.node;
        heading("Condition", n);
        bindInputs(info);
        const std::vector<Register> outputs = declareOutputs(info);
        std::string selector = valueOf(info.in.at(kPinSelector));

        if (info.caseKind == CaseKind::Int || info.caseKind == CaseKind::Enum) {
            // Sur une énumération (0.39), les cas portent ses noms :   case flt::Etat::Marche:
            const TypeInfo* named = info.caseKind == CaseKind::Enum ? analysis_.findType(n.props["type"].asString()) : nullptr;
            open("switch (" + unparenthesized(selector) + ") {");
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const Diagram& frame = n.frames[f];
                std::vector<std::string> labels;
                for (const Json& v : frame.values.items()) {
                    if (named) {
                        if (const ValueInfo* value = named->value(v.asString())) labels.push_back("case flt::" + named->ident + "::" + value->ident + ":");
                    } else {
                        labels.push_back("case " + unparenthesized(cppIntLiteral(v.asInt(0))) + ":");
                    }
                }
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
        if (body_.size() == elseEnd) cut(elseStart);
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
    std::map<std::string, bool> face_;          // exécuté depuis sa face-avant (0.59) : ses variables posées ; vrai : une commande
    std::set<std::string> listened_;            // celles dont une structure d'événements, un VI de rappel attend les changements, ou qu'une méthode remet
    std::set<std::string> gestured_;            // celles que montre un élément dont un VI de rappel attend un geste
    const GlobalsPanel* panel_ = nullptr;       // les variables globales que l'IHM du programme montre ; nul : aucune
    // Ce VI se sert des globales, et fl_globals.h inclut fl_panel.h : son source prend les définitions de la face-avant.
    bool panelGlobals() const { return usesGlobals_ && panel_ && panel_->live; }
    // Les nœuds « Propriétés » (format 47) : ce que l'IHM du programme montre ; nul : il n'en a pas. faced_ : ce générateur
    // écrit la variante « face-avant » du VI d'où part le programme (setFace). usesProps_ : l'un de ses nœuds vise ce que
    // l'IHM montre, et son source inclut fl_panel.h, avec les définitions de la face-avant.
    const PanelProps* props_ = nullptr;
    bool faced_ = false;
    bool usesProps_ = false;
    bool panelHeader() const { return panelGlobals() || usesProps_; }
    bool panelTypes() const { return (panelGlobals() && panel_->types) || (usesProps_ && props_->types); }
    std::string panelDefines() const { return panelGlobals() ? panel_->defines : usesProps_ ? props_->defines : std::string(); }
    // Une variable que la fenêtre lit ou règle pendant que le diagramme tourne : posée sur la face-avant, ou une globale
    // que l'IHM montre. Une constante n'en est pas : rien ne l'écrit, elle reste ce qu'elle est.
    bool live(const VarInfo& v) const
    {
        if (v.scope != "global") return face_.count(v.id) > 0;
        return panel_ && !v.constant && panel_->bound.count(v.id) > 0;
    }
    bool controlOf(const VarInfo& v) const { return v.scope == "global" ? panel_->bound.at(v.id) : face_.at(v.id); }
    // Une globale que l'IHM montre et que des tâches se partagent : ses accès prennent aussi le verrou commun.
    bool liveShared(const VarInfo& v) const { return v.scope == "global" && v.shared; }
    std::string liveNote(const VarInfo& v) const
    {
        if (v.scope != "global") return std::string();
        return v.shared ? ", une variable globale que l'IHM montre, partagée entre des tâches" : ", une variable globale que l'IHM montre";
    }
    std::map<std::string, Effects> effects_;           // par nœud : ce que son exécution peut changer
    std::map<std::string, const Diagram*> frameOf_;   // diagramme qui contient chaque nœud
    std::map<std::string, std::pair<int, int>> codeTexts_;   // par nœud de code : lignes de son texte, espaces ajoutées devant
    std::string functions_;                     // fonctions des nœuds de code, écrites avant celle du VI
    std::string body_;
    std::string owner_;                         // structure dont on émet un cadre ; vide au niveau du VI
    bool complex_ = false;                      // le projet emploie des nombres complexes : FLRT_COMPLEX
    bool dicts_ = false;                        // le projet emploie des dictionnaires : FLRT_DICT (0.56)
    bool tasks_ = false;                        // le projet a des tâches : FLRT_TASKS (0.29)
    bool stops_ = false;                        // le projet a des jetons d'arrêt : les boucles s'en enquièrent (0.33)
    // Le débogage (tap, weave) : ce qu'il pose, dans l'ordre du corps ; les blocs et les fils du VI, dans l'ordre où il les nomme.
    bool debug_ = false;
    std::vector<Tap> taps_;
    std::vector<std::string> tapNodes_, tapWires_;
    std::map<std::string, std::size_t> tapNodeRanks_, tapWireRanks_;
    std::vector<std::string> tapFrames_{"fl_dbg"};   // le suivi de chaque fil d'exécution, du VI au corps le plus profond
    std::map<const Diagram*, std::map<std::string, std::vector<std::string>>> wired_;   // voir wiredFrom
    std::string lead_;                          // ce que l'assemblage met devant le corps (un modèle variadique)
    // Tâches parties dans chaque diagramme en cours d'émission, du VI au cadre le plus profond, et pas
    // encore attendues : leur nœud, et le nom de leur flrt::Task.
    std::vector<std::vector<std::pair<std::string, std::string>>> pendingTasks_;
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
    if (isIntegerBase(t.base)) return "entier";
    if (isFloatBase(t.base)) return "nombre";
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
        case Base::F32: name = "get_f32"; break;   // 0.39
        default:
            // Un entier d'un autre type (0.39) : args.get_int<uint8_t>(…), args.get_int_array<uint8_t>(…).
            if (isIntegerBase(t.base)) return std::string(t.rank == 1 ? "get_int_array<" : "get_int<") + cppType(t.withRank(0)) + ">";
            return std::string();
    }
    return t.rank == 1 ? name + "_array" : name;
}

// Un texte des options du projet, pour CMakeLists.txt : ses variables d'environnement s'y écrivent $ENV{NOM}.
std::string cmakeText(const std::string& text)
{
    std::string out;
    for (std::size_t i = 0; i < text.size(); ++i) {
        const bool dollar = text.compare(i, 2, "${") == 0;
        const std::size_t from = i + (dollar ? 2 : 1);
        const std::size_t to = dollar || text[i] == '%' ? text.find(dollar ? '}' : '%', from) : std::string::npos;
        if (to != std::string::npos && isPlainIdent(text.substr(from, to - from))) {
            out += "$ENV{" + text.substr(from, to - from) + "}";
            i = to;
        } else {
            if (text[i] == '"' || text[i] == '\\') out += '\\';
            out += text[i];
        }
    }
    return out;
}

// Un chemin des options du projet : entier, ou depuis son dossier, à deux pas de build/gen.
std::string cmakePath(const std::string& text)
{
    const bool whole = !text.empty() && (text.find_first_of("/\\%$") == 0 || (text.size() > 1 && text[1] == ':'));
    return (whole ? "" : "${CMAKE_CURRENT_SOURCE_DIR}/../../") + cmakeText(replaceAll(text, "\\", "/"));
}

// Les choix d'un mode, en options de g++ et de clang++, ou de MSVC (toolchain.cpp fait de même).
std::string cmakeFlags(const CompileOptions& o, bool msvc)
{
    std::vector<std::string> flags;
    const auto add = [&](const char* gnu, const char* cl) { flags.push_back(msvc ? cl : gnu); };
    if (o.warnings == "none") add("-w", "/w");
    if (o.warnings == "all") add("-Wall", "/W3");
    if (o.warnings == "extra") add("-Wall;-Wextra", "/W4");
    if (o.warnings == "strict") add("-Wall;-Wextra;-Wpedantic;-Wshadow", "/W4;/permissive-");
    if (o.werror.value_or(false)) add("-Werror", "/WX");
    if (o.optimize == "fast") add("-O3;-ffast-math", "/fp:fast");
    else if (!o.optimize.empty() && !msvc) flags.push_back("-O" + o.optimize);   // MSVC : CMake a déjà les siennes
    if (!o.symbols.empty() && !msvc) flags.push_back(o.symbols == "none" ? "-g0" : o.symbols == "full" ? "-g3" : "-g");
    return join(flags, ";");
}

// Les options du projet (options.h), pour qui compile sans Filaire : les mêmes drapeaux, dossiers et bibliothèques, et
// l'icône. Ce qui ne vaut que pour un mode est sous $<CONFIG:Debug>. Vide pour un projet qui n'en a pas.
std::string cmakeOptions(const Project& project, const GeneratedProject& gen)
{
    const ProjectOptions& o = project.options;
    const std::string target = "(" + gen.exeName + " PRIVATE";
    const std::string onlyDebug = "$<CONFIG:Debug>", onlyRelease = "$<NOT:$<CONFIG:Debug>>";
    std::string s;
    using List = std::vector<std::string> CompileOptions::*;
    using Write = std::function<std::string(const std::string&)>;
    const auto same = [](const std::string& value) { return value; };
    // Une commande de CMake et ses valeurs : celles des deux modes, puis celles d'un seul.
    const auto command = [&](const char* name, List list, const Write& write, const Write& around) {
        std::string values;
        for (const auto& mode : {std::make_pair(&o.both, std::string()), std::make_pair(&o.debug, onlyDebug), std::make_pair(&o.release, onlyRelease)})
            for (const std::string& text : mode.first->*list) {
                const std::string value = around(write(text));
                values += " \"" + (mode.second.empty() ? value : "$<" + mode.second + ":" + value + ">") + "\"";
            }
        if (!values.empty()) s += name + target + values + ")\n";
    };
    const auto line = [](const std::string& text) {
        std::vector<std::string> args;
        for (const std::string& a : splitArguments(text)) args.push_back(cmakeText(a));
        return join(args, ";");
    };
    const auto language = [](const char* name) { return [name](const std::string& value) { return "$<$<COMPILE_LANGUAGE:" + std::string(name) + ">:" + value + ">"; }; };

    for (const bool msvc : {true, false}) {
        const std::string debug = cmakeFlags(o.forMode(true), msvc), release = cmakeFlags(o.forMode(false), msvc);
        if (debug.empty() && release.empty()) continue;
        s += msvc ? "if(MSVC)\n" : "if(NOT MSVC)\n";
        if (debug == release) s += "  target_compile_options" + target + " \"" + debug + "\")\n";
        if (debug != release && !debug.empty()) s += "  target_compile_options" + target + " \"$<" + onlyDebug + ":" + debug + ">\")\n";
        if (debug != release && !release.empty()) s += "  target_compile_options" + target + " \"$<" + onlyRelease + ":" + release + ">\")\n";
        s += "endif()\n";
    }
    command("target_compile_definitions", &CompileOptions::defines, cmakeText, same);
    command("target_include_directories", &CompileOptions::includes, cmakePath, same);
    command("target_compile_options", &CompileOptions::flags, line, same);
    command("target_compile_options", &CompileOptions::cflags, line, language("C"));
    command("target_compile_options", &CompileOptions::cxxflags, line, language("CXX"));
    if (gen.output != "lib") {
        command("target_link_directories", &CompileOptions::libdirs, cmakePath, same);
        command("target_link_libraries", &CompileOptions::libs, [](const std::string& lib) { return lib.find_first_of("/\\") == std::string::npos ? cmakeText(lib) : cmakePath(lib); }, same);
        command("target_link_options", &CompileOptions::ldflags, line, same);
        if (hasResources(o)) s += "if(WIN32)\n  target_sources" + target + " ressources.rc)\nendif()\n";
    }
    for (const std::string& file : o.files)
        s += "file(GLOB FILAIRE_COPIES \"" + cmakePath(file) + "\")\nfile(COPY ${FILAIRE_COPIES} DESTINATION \"${CMAKE_CURRENT_BINARY_DIR}\")\n";
    if (!o.copy.empty())
        s += "add_custom_command(TARGET " + gen.exeName + " POST_BUILD COMMAND ${CMAKE_COMMAND} -E make_directory \"" + cmakePath(o.copy) + "\"\n" +
             "  COMMAND ${CMAKE_COMMAND} -E copy_if_different \"$<TARGET_FILE:" + gen.exeName + ">\" \"" + cmakePath(o.copy) + "\")\n";
    const std::pair<const std::vector<std::string>*, const char*> all[] = {{&o.before, "avant"}, {&o.after, "après"}};
    for (const auto& steps : all)
        for (const std::string& step : *steps.first)
            if (step[0] != '#') s += "# À lancer " + std::string(steps.second) + " la compilation, dans le dossier du projet : " + step + "\n";
    return s.empty() ? s : "# Les options du projet (project.json, « build »).\n" + s;
}

std::string cmakeLists(const Project& project, const GeneratedProject& gen)
{
    bool hasC = false;
    for (const fs::path& p : project.userSources)
        if (toLowerAscii(fromPath(p.extension())) == ".c") hasC = true;
    for (const CodeFile& f : project.codeFiles) hasC = hasC || f.kind == CodeKind::C;

    std::string s;
    s += "# Généré par Filaire " + std::string(kVersion) + " — projet « " + project.name + " ».\n";
    s += "# Permet de compiler le code généré sans l'outil :\n";
    s += "#   cmake -S . -B out && cmake --build out\n";
    // La norme du projet (0.28) : le C++20 demande CMake 3.12, le C++23 et les options du projet davantage ; MSVC, son
    // préprocesseur conforme pour les macros variadiques, comme la compilation par Filaire (toolchain.cpp).
    const int year = standardYear(project.standard);
    const std::string options = cmakeOptions(project, gen);
    bool variadic = year >= 20;
    for (const Macro& m : project.macros) variadic = variadic || m.variadic();
    for (const auto& kv : project.vis)
        for (const Macro& m : kv.second.macros) variadic = variadic || m.variadic();
    const bool cstandard = hasC && project.options.cstandard != "c11";
    s += std::string("cmake_minimum_required(VERSION ") + (cstandard ? "3.21" : year >= 23 ? "3.20" : !options.empty() ? "3.13" : year >= 20 ? "3.12" : "3.10") + ")\n";
    s += "project(" + gen.exeName + " LANGUAGES " + (hasC ? "C CXX" : "CXX") + ")\n\n";
    s += "set(CMAKE_CXX_STANDARD " + std::to_string(year) + ")\nset(CMAKE_CXX_STANDARD_REQUIRED ON)\nset(CMAKE_CXX_EXTENSIONS OFF)\n";
    if (cstandard) s += "set(CMAKE_C_STANDARD " + (project.options.cstandard == "c89" ? "90" : project.options.cstandard.substr(1)) + ")\n";
    // -fwrapv (0.39) : un entier signé qui déborde reboucle, comme la compilation par Filaire le demande (toolchain.cpp).
    s += std::string("if(MSVC)\n  add_compile_options(/utf-8") + (variadic ? " /Zc:preprocessor" : "") + ")\nelse()\n  add_compile_options(-fwrapv)\nendif()\n\n";
    if (const std::string& bits = project.options.bits; !bits.empty()) {
        // L'architecture se choisit en lançant CMake, pas ici : ce fichier refuse l'autre. En 32 bits, SSE2 comme la compilation par
        // Filaire (toolchain.cpp).
        const bool narrow = bits == "32";
        s += "# Le projet est en " + bits + " bits : « -A " + (narrow ? "Win32" : "x64") + " » avec Visual Studio ; ailleurs, un compilateur " + bits + " bits, ou CXXFLAGS=-m" + bits + ".\n";
        s += std::string("if(NOT CMAKE_SIZEOF_VOID_P EQUAL ") + (narrow ? "4" : "8") + ")\n  message(FATAL_ERROR \"Ce projet est en " + bits + " bits, et ce compilateur non : -A " +
             (narrow ? "Win32" : "x64") + " avec Visual Studio, CXXFLAGS=-m" + bits + " ailleurs\")\nendif()\n";
        if (narrow) s += "if(NOT MSVC)\n  add_compile_options(-msse2 -mfpmath=sse)\nendif()\n";
        s += "\n";
    }
    // Une bibliothèque : CMake nomme lui-même ses fichiers ; sous Windows, la DLL prend le nom que lui donne Filaire, sans « lib ».
    s += gen.output == "dll"   ? "add_library(" + gen.exeName + " SHARED\n"
         : gen.output == "lib" ? "add_library(" + gen.exeName + " STATIC\n"
                               : "add_executable(" + gen.exeName + "\n";
    for (const std::string& src : gen.sources) s += "  " + src + "\n";
    for (const fs::path& p : project.userSources) s += "  \"../../blocs/" + fromPath(p.filename()) + "\"\n";
    for (const CodeFile& f : project.codeFiles)
        if (f.compiled()) s += "  \"../../" + std::string(kCodeDir) + "/" + f.name + "\"\n";
    s += ")\n";
    s += "target_include_directories(" + gen.exeName + " PRIVATE .";
    if (project.hasUserBlocksDir) s += " ../../blocs";
    if (!project.codeFiles.empty())
        for (const std::string& folder : codeIncludeDirs(project.codeFiles)) s += " \"../../" + std::string(kCodeDir) + (folder.empty() ? "" : "/" + folder) + "\"";
    s += ")\n" + options;
    if (gen.output != "exe") {
        s += "set_target_properties(" + gen.exeName + " PROPERTIES POSITION_INDEPENDENT_CODE ON CXX_VISIBILITY_PRESET hidden VISIBILITY_INLINES_HIDDEN ON)\n";
        s += "if(WIN32)\n  set_target_properties(" + gen.exeName + " PROPERTIES PREFIX \"\")\nendif()\n";
        if (gen.output == "dll") s += "if(MINGW)\n  target_link_options(" + gen.exeName + " PRIVATE -static)\nendif()\n";
    }
    s += "# FL_DEBUG : ce que les structures de désactivation réservent au mode Débogage.\n";
    s += "target_compile_definitions(" + gen.exeName + " PRIVATE $<$<CONFIG:Debug>:FL_DEBUG>)\n";
    const bool desktop = !gen.desktop.empty();
    if (usesTasks(project) || gen.video || gen.sound || gen.panel || gen.events || gen.debug || desktop) {
        // Les tâches (0.29) : la bibliothèque des fils d'exécution du système (-pthread, ou rien sous Windows). Une caméra
        // (0.51) a aussi son fil, qui reçoit ses images ; le son (0.52), le sien, qui joue sans qu'on l'attende ; l'IHM et
        // les boîtes de dialogue (0.61), celui du serveur de la fenêtre ; une fenêtre de bureau garde le premier fil, et le
        // diagramme a le sien. Une structure d'événements (format 46 des VI) attend sous un verrou, même sans fenêtre. Le
        // débogage a un serveur local, lui aussi.
        s += usesTasks(project) ? "# Les tâches du projet s'exécutent dans des fils à elles.\n"
             : gen.video        ? "# La caméra reçoit ses images dans un fil à elle.\n"
             : gen.sound        ? "# Le son joué sans attendre a son fil à lui.\n"
             : desktop          ? "# La fenêtre de bureau garde le premier fil : le diagramme s'exécute dans le sien.\n"
             : gen.panel        ? "# La fenêtre du programme est servie par un fil à elle.\n"
             : gen.events       ? "# Les structures d'événements attendent sous un verrou.\n"
                                : "# Le débogage sur les diagrammes : un serveur local, dans un fil à lui.\n";
        s += "find_package(Threads REQUIRED)\n";
        s += "target_link_libraries(" + gen.exeName + " PRIVATE Threads::Threads)\n";
    }
    if (gen.panel) {
        // La face-avant et sa fenêtre (0.61) : le registre, le navigateur par défaut, une boîte de message. Avec MSVC,
        // ihm_transport.cpp les demande lui-même.
        s += "# La face-avant : sa fenêtre cherche Edge ou Chrome dans le registre, et sait ouvrir le navigateur par défaut.\n";
        s += "if(WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE user32 advapi32 shell32)\nendif()\n";
    }
    if (gen.window && project.options.window.value_or(true)) {
        // L'IHM (0.61) : sous Windows, un programme sans console. Avec MSVC, main.cpp demande lui-même son point d'entrée.
        s += "# L'IHM : la face-avant du VI principal dans la fenêtre du programme, sans console sous Windows.\n";
        s += "set_target_properties(" + gen.exeName + " PROPERTIES WIN32_EXECUTABLE ON)\n";
    } else if (project.options.window.value_or(false) && gen.output == "exe") {
        s += "# Le projet le veut sans console sous Windows.\n";
        s += "set_target_properties(" + gen.exeName + " PROPERTIES WIN32_EXECUTABLE ON)\n";
        s += "if(MSVC)\n  target_link_options(" + gen.exeName + " PRIVATE /ENTRY:mainCRTStartup)\nendif()\n";
    }
    if (desktop) {
        // La fenêtre de bureau : Dear ImGui se compile avec le programme, SDL3 se lie. Les deux sont dans le dossier « tiers »
        // de Filaire, que ce fichier ne peut pas nommer — il ne sait pas où l'outil est installé : on le donne à CMake.
        s += "# La fenêtre de bureau : Dear ImGui, compilée avec le programme, et SDL3, une bibliothèque statique. Les deux sont dans le\n";
        s += "# dossier « tiers » de Filaire, à nommer à CMake :\n";
        s += "#   cmake -S . -B out -DFILAIRE_TIERS=<dossier de Filaire>/tiers\n";
        s += "set(FILAIRE_TIERS \"\" CACHE PATH \"Le dossier tiers de Filaire : Dear ImGui et SDL3\")\n";
        s += "if(NOT EXISTS \"${FILAIRE_TIERS}/imgui/imgui.cpp\")\n";
        s += "  message(FATAL_ERROR \"La fenetre de bureau demande Dear ImGui et SDL3 : -DFILAIRE_TIERS=<dossier de Filaire>/tiers\")\n";
        s += "endif()\n";
        s += "target_sources(" + gen.exeName + " PRIVATE\n";
        for (const char* source : {"imgui.cpp", "imgui_draw.cpp", "imgui_tables.cpp", "imgui_widgets.cpp", "backends/imgui_impl_sdl3.cpp", "backends/imgui_impl_sdlrenderer3.cpp"})
            s += std::string("  \"${FILAIRE_TIERS}/imgui/") + source + "\"\n";
        s += ")\n";
        s += "target_include_directories(" + gen.exeName + " PRIVATE \"${FILAIRE_TIERS}/imgui\" \"${FILAIRE_TIERS}/imgui/backends\" \"${FILAIRE_TIERS}/sdl3/include\")\n";
        s += "target_compile_definitions(" + gen.exeName +
             " PRIVATE IMGUI_DISABLE_DEMO_WINDOWS IMGUI_DISABLE_DEBUG_TOOLS IMGUI_DISABLE_OBSOLETE_FUNCTIONS IMGUI_DISABLE_WIN32_FUNCTIONS IMGUI_USE_WCHAR32)\n";
        s += "# SDL3 : celle que nomme FILAIRE_SDL ; sinon celle que Filaire livre pour MinGW-w64 ; ailleurs, celle du dossier si elle y\n";
        s += "# est, sinon celle du système. Ce qu'une SDL3 statique demande au système la suit.\n";
        s += "#   cmake -S . -B out -DFILAIRE_TIERS=… -DFILAIRE_SDL=<chemin>/libSDL3.a\n";
        s += "set(FILAIRE_SDL \"\" CACHE FILEPATH \"La bibliotheque SDL3 a lier, a la place de celle du dossier tiers\")\n";
        s += "if(WIN32)\n";
        s += "  set(FILAIRE_SDL_SYSTEME kernel32 user32 gdi32 winmm imm32 ole32 oleaut32 version uuid advapi32 setupapi shell32)\n";
        s += "else()\n";
        s += "  set(FILAIRE_SDL_SYSTEME m ${CMAKE_DL_LIBS})\n";
        s += "endif()\n";
        s += "if(FILAIRE_SDL)\n";
        s += "  target_link_libraries(" + gen.exeName + " PRIVATE \"${FILAIRE_SDL}\" ${FILAIRE_SDL_SYSTEME})\n";
        s += "elseif(MINGW)\n";
        s += "  target_link_libraries(" + gen.exeName + " PRIVATE \"${FILAIRE_TIERS}/sdl3/mingw-x86_64/libSDL3.a\" ${FILAIRE_SDL_SYSTEME})\n";
        s += "elseif(EXISTS \"${FILAIRE_TIERS}/sdl3/linux-${CMAKE_SYSTEM_PROCESSOR}/libSDL3.a\")\n";
        s += "  target_link_libraries(" + gen.exeName + " PRIVATE \"${FILAIRE_TIERS}/sdl3/linux-${CMAKE_SYSTEM_PROCESSOR}/libSDL3.a\" ${FILAIRE_SDL_SYSTEME})\n";
        s += "else()\n";
        s += "  find_package(SDL3 REQUIRED CONFIG)\n";
        s += "  target_link_libraries(" + gen.exeName + " PRIVATE SDL3::SDL3)\n";
        s += "endif()\n";
        s += "if(MINGW)\n";
        s += "  target_link_options(" + gen.exeName + " PRIVATE -static)\n";
        s += "endif()\n";
    }
    if (gen.instruments) {
        // Les instruments (0.30) : les sockets de Windows, et le chargement de VISA à la demande ailleurs
        // (dlopen). Avec MSVC, instrument_transport.cpp demande lui-même ses bibliothèques.
        s += "# Les instruments : TCP, port série, et VISA chargé à la demande.\n";
        s += "if(WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE ws2_32 advapi32)\nelse()\n";
        s += "  target_link_libraries(" + gen.exeName + " PRIVATE ${CMAKE_DL_LIBS})\nendif()\n";
    }
    if (gen.links) {
        // Les liaisons (0.35) : les sockets de Windows, et son registre pour la liste des ports série. Avec
        // MSVC, link_transport.cpp demande lui-même ses bibliothèques.
        s += "# Les liaisons : port série, TCP, UDP, pipes nommés, programmes lancés.\n";
        s += "if(WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE ws2_32 advapi32)\nendif()\n";
    }
    if (gen.web) {
        // Le web (0.36) : WinHTTP, qui fait partie de Windows ; ailleurs, libcurl chargée à la demande (dlopen).
        s += "# Les requêtes web : WinHTTP sous Windows, libcurl chargée à la demande ailleurs.\n";
        s += "if(WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE winhttp)\nelse()\n";
        s += "  target_link_libraries(" + gen.exeName + " PRIVATE ${CMAKE_DL_LIBS})\nendif()\n";
    }
    if (gen.system) {
        // Le système (0.48) : user32 (l'écran, le clavier, la souris, les fenêtres) et advapi32 (l'utilisateur, le
        // registre). Avec MSVC, system_transport.cpp les demande lui-même.
        s += "# Le système : l'écran, le clavier, la souris et les fenêtres de Windows.\n";
        s += "if(WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE user32 advapi32)\nendif()\n";
    }
    if (gen.image) {
        // L'image (0.50) : gdi32 et user32 (la capture), shell32 (la visionneuse). Avec MSVC, image_transport.cpp les
        // demande lui-même.
        s += "# L'image : la capture de l'écran et la visionneuse de Windows.\n";
        s += "if(WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE gdi32 user32 shell32)\nendif()\n";
    }
    if (gen.sound) {
        // Le son (0.52) : WASAPI, par COM, que sound_transport.cpp charge lui-même sous Windows ; ailleurs, ALSA chargée à
        // la demande (dlopen).
        s += "# Le son : WASAPI sous Windows, ALSA chargée à la demande ailleurs.\n";
        s += "if(NOT WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE ${CMAKE_DL_LIBS})\nendif()\n";
    }
    if (gen.debug) {
        // Le débogage (debug_transport.cpp) reste en mémoire jusqu'à la fin du programme : dladdr et dlopen (libdl).
        s += "# Le débogage sur les diagrammes : une bibliothèque qui le porte reste chargée.\n";
        s += "if(NOT WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE ${CMAKE_DL_LIBS})\nendif()\n";
    }
    if (gen.dll) {
        // Les bibliothèques (0.49) : LoadLibrary fait partie de kernel32 ; ailleurs, dlopen (libdl). Les DLL à copier le
        // sont à côté de l'exécutable, après chaque compilation.
        s += "# Les bibliothèques (DLL) du projet : chargées pendant l'exécution.\n";
        s += "if(NOT WIN32)\n  target_link_libraries(" + gen.exeName + " PRIVATE ${CMAKE_DL_LIBS})\nendif()\n";
        for (const auto& copy : gen.copies) {
            std::string from = fromPath(copy.first);
            s += "add_custom_command(TARGET " + gen.exeName + " POST_BUILD COMMAND ${CMAKE_COMMAND} -E copy_if_different \"" + from +
                 "\" $<TARGET_FILE_DIR:" + gen.exeName + ">)\n";
        }
    }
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
//
// panel : les variables globales que l'IHM du programme montre, s'il en a une. Chacune est alors une flrt::Control<T> ou
// une flrt::Indicator<T> (fl_panel.h), inscrite sous son identifiant dès avant main ; fl_globals.h apporte avec lui ce
// que fl_panel.h demande, pour qui l'inclurait le premier (un fichier libre du dossier code/).
static std::vector<GeneratedFile> generateGlobalsWith(const Project& project, const ProjectAnalysis& analysis, const GlobalsPanel* panel)
{
    bool arrays = false, complexes = false, matrices = false;
    bool sessions = false;     // une variable globale de type session d'instrument (0.30)
    bool references = false;   // une file d'attente, un notificateur, un jeton d'arrêt (0.33)
    bool links = false;        // une liaison, une écoute, un socket UDP (0.35)
    bool named = false;        // un cluster (0.38)
    // Les en-têtes des sessions web, serveurs HTTP et requêtes reçues (0.36), et des fenêtres (0.48).
    std::set<std::string> webs;
    bool systems = false;   // une fenêtre (0.48)
    bool images = false;    // une image (0.50), ou une file d'images
    bool videos = false;    // une caméra, une vidéo (0.51)
    bool bles = false;      // un appareil BLE (0.58)
    bool sounds = false;    // un son (0.52), ou une file de sons
    bool dicts = false;     // un dictionnaire (0.56)
    for (const auto& kv : analysis.globals) {
        const Type t = kv.second.type;
        dicts = dicts || isDict(t);
        const Type value = valuePart(t);   // les éléments d'une file d'attente comptent aussi, les valeurs d'un dictionnaire (0.56)
        arrays = arrays || value.isArray();
        complexes = complexes || value.base == Base::Complex;
        matrices = matrices || value == Type::Matrix;
        sessions = sessions || t == Type::Instrument;
        references = references || (isReference(t) && !needsLink(t) && !hasOwnHeader(t));
        links = links || needsLink(t);
        if (hasOwnHeader(t)) webs.insert(runtimeHeader(t.base));
        systems = systems || needsSystem(t);
        images = images || needsImage(t);
        videos = videos || needsVideo(t);
        bles = bles || needsBle(t);
        sounds = sounds || needsSound(t);
        named = named || isNamed(t);
    }

    std::string constants, declared, defined;
    std::string shown, shownDefined;   // celles que l'IHM montre
    std::string kept;                  // les constantes qu'elle montre : un indicateur chacune
    int keptCount = 0;
    for (const Variable& g : project.globals) {
        const VarInfo& v = analysis.globals.at(g.id);
        const std::string name = v.ident.substr(v.ident.rfind(':') + 1);
        std::string note = "   // « " + commentText(v.name) + " »";
        if (!trim(g.description).empty()) note += " : " + commentText(g.description);
        const auto live = panel ? panel->bound.find(g.id) : LiveGlobals::const_iterator();
        if (v.constant) {
            const bool scalar = !v.type.isArray() && !(v.type == Type::String) && !(v.type == Type::Matrix) && !(v.type == Type::Instrument) &&
                                !isReference(v.type) && v.type.base != Base::Cluster && !isDict(v.type);
            constants += std::string("inline ") + (scalar ? "constexpr " : "const ") + declaration(name, v.def, v.type, v.base) + note + "\n";
            if (panel && live != panel->bound.end())
                kept += "flrt::Indicator<" + std::string(cppType(v.type)) + "> montre_" + std::to_string(++keptCount) + "(" + cppStringLiteral(v.id) + ", " +
                        cppStringLiteral(v.name) + ", flg::" + name + ", flrt::PanelScope::Project);\n";
        } else if (panel && live != panel->bound.end()) {
            const std::string type = std::string("flrt::") + (live->second ? "Control<" : "Indicator<") + cppType(v.type) + ">";
            shown += "extern " + type + " " + name + ";" + note + "\n";
            shownDefined += type + " " + name + "(" + cppStringLiteral(v.id) + ", " + cppStringLiteral(v.name) + ", " + literal(v.def, v.type, v.base) +
                            ", flrt::PanelScope::Project);\n";
        } else {
            declared += "extern " + cppType(v.type) + " " + name + ";" + note + "\n";
            defined += declaration(name, v.def, v.type, v.base) + "\n";
        }
    }

    std::string h = banner("variables globales du projet « " + project.name + " »");
    h += "#pragma once\n\n";
    if (complexes) h += "#include <complex>\n";
    h += "#include <cstdint>\n";
    if (dicts) h += "#include <map>\n";
    h += "#include <string>\n";
    if (arrays) h += "#include <vector>\n";
    if (matrices) h += "\n#include \"fl_algebra.h\"\n";
    if (sessions) h += "\n#include \"fl_instrument_session.h\"\n";
    if (named) h += "\n#include \"fl_types.h\"\n";
    if (!shown.empty()) {
        // fl_panel.h, qui inclut fl_runtime.h : sous les réglages des fichiers des VI, que cet en-tête peut précéder.
        h += "\n";
        if (usesComplex(analysis)) h += std::string("#ifndef FLRT_COMPLEX\n") + kComplexDefine + "#endif\n";
        if (usesDicts(analysis)) h += std::string("#ifndef FLRT_DICT\n") + kDictDefine + "#endif\n";
        if (usesTasks(project)) h += std::string("#ifndef FLRT_TASKS\n") + kTasksDefine + "#endif\n";
        for (const std::string& line : split(panel->defines, '\n'))
            if (startsWith(line, "#define ")) h += "#ifndef " + line.substr(8, line.find(' ', 8) - 8) + "\n" + line + "\n#endif\n";
        h += "#include \"fl_panel.h\"\n";
        if (panel->types) h += "#include \"fl_panel_types.h\"\n";
    }
    if (complexes) h += kComplexAlias;
    if (references) h += kReferenceDecl;
    if (links) h += kLinkDecl;
    if (webs.size() > (systems ? 1u : 0u) + (videos ? 1u : 0u) + (bles ? 1u : 0u)) h += kWebDecl;
    if (systems) h += kSystemDecl;
    if (images) h += kImageDecl;
    if (videos) h += kVideoDecl;
    if (bles) h += kBleDecl;
    if (sounds) h += kSoundDecl;
    h += "\nnamespace flg {\n";
    if (!constants.empty()) h += "\n// Constantes du projet.\n" + constants;
    if (!declared.empty())
        h += "\n// Communes à tous les VI du projet ; chacune part de sa valeur initiale au lancement du programme.\n" + declared;
    if (!shown.empty())
        h += "\n// Sur l'IHM du programme : une commande, que la fenêtre règle, ou un indicateur, qu'elle montre. Chacune a son verrou :\n"
             "// une lecture en prend la valeur du moment, une écriture la remplace et la fenêtre la voit.\n" + shown;
    h += "\n}  // namespace flg\n";

    std::string c = banner("valeur initiale des variables globales du projet « " + project.name + " »");
    const bool panelHere = !shown.empty() || !kept.empty();   // ce fichier inclut fl_panel.h
    const bool runtime = matrices || references || links || !webs.empty() || images || sounds || panelHere;
    if (runtime && usesComplex(analysis)) c += kComplexDefine;
    if (runtime && usesDicts(analysis)) c += kDictDefine;
    if (runtime && usesTasks(project)) c += kTasksDefine;   // fl_algebra.h, fl_sync.h, fl_link.h, fl_panel.h… incluent fl_runtime.h
    if (panelHere) c += panel->defines;
    // Une référence (0.33) se définit avec son type complet : fl_sync.h, qui inclut fl_runtime.h (jeton d'arrêt) ;
    // fl_link.h pour une liaison, une écoute, un socket UDP (0.35).
    if (references) c += "#include \"fl_sync.h\"\n";
    if (links) c += "#include \"fl_link.h\"\n";
    for (const std::string& header : webs) c += "#include \"" + header + "\"\n";   // fl_serve.h, fl_web.h (0.36), fl_system.h (0.48), fl_video.h (0.51)
    if (images) c += "#include \"fl_image.h\"\n";   // une image (0.50) se définit avec son type complet
    if (sounds) c += "#include \"fl_sound.h\"\n";   // un son (0.52) de même
    if (!kept.empty() && shown.empty()) {
        // Seules des constantes sont montrées : fl_globals.h n'a pas changé, et n'inclut pas fl_panel.h.
        c += "#include \"fl_panel.h\"\n";
        if (panel->types) c += "#include \"fl_panel_types.h\"\n";
    }
    c += "#include \"fl_globals.h\"\n\nnamespace flg {\n\n";
    c += defined.empty() && shownDefined.empty() ? std::string("// Ce projet n'a que des constantes : elles sont tout entières dans fl_globals.h.\n") : defined;
    if (!shownDefined.empty())
        c += std::string(defined.empty() ? "" : "\n") + "// Sur l'IHM du programme : chacune s'y inscrit sous son identifiant, avant que main commence.\n" + shownDefined;
    c += "\n}  // namespace flg\n";
    if (!kept.empty())
        c += "\nnamespace {\n\n// Les constantes que l'IHM montre : un indicateur chacune, qui garde sa valeur.\n" + kept + "\n}  // namespace\n";
    return {{"fl_globals.h", h}, {"fl_globals.cpp", c}};
}

std::vector<GeneratedFile> generateGlobals(const Project& project, const ProjectAnalysis& analysis)
{
    return generateGlobalsWith(project, analysis, nullptr);
}

// Les types nommés du projet (0.38) : fl_types.h, une struct par cluster dans l'espace flt, un type après ceux
// qu'il contient ; fl_types.cpp, leur comparaison et leur texte.
//
//   struct Mesure {
//       double valeur = 0.0;
//       std::string unite = "V";   // « unité »
//   };
//
// La struct n'a ni constructeur ni méthode : elle se copie, s'initialise par ses valeurs initiales
// (« flt::Mesure m{}; ») et se lit membre par membre, comme on l'écrirait à la main. « == » compare ses
// champs un à un ; to_string en donne le texte, « {valeur: 1.5, unité: "V"} », que le runtime trouve pour
// « Afficher » et pour le texte d'un tableau de clusters.
// Ce que le débogage montre d'un cluster : ses champs, par leur identifiant (fl_show, que fl_debug.h appelle). À la fin des
// deux fichiers des types : leurs lignes ne bougent pas.
static void showTypes(const ProjectAnalysis& analysis, std::vector<GeneratedFile>& files)
{
    std::string h, c;
    for (const TypeInfo& t : analysis.types) {
        if (t.isClass || t.isEnum) continue;
        h += "void fl_show(fl::dbg::Writer& w, const " + t.ident + "& v);\n";
        c += "\nvoid fl_show(fl::dbg::Writer& w, const " + t.ident + "&" + (t.fields.empty() ? "" : " v") + ")\n{\n    w.beginObject(" + std::to_string(t.fields.size()) + ");\n";
        for (const FieldInfo& f : t.fields) c += "    w.key(" + cppStringLiteral(f.id) + ", " + std::to_string(f.id.size()) + ");\n    fl::dbg::show(w, v." + f.ident + ");\n";
        c += "    w.endObject();\n}\n";
    }
    if (h.empty()) return;
    for (GeneratedFile& f : files) {
        const std::string& more = f.name == "fl_types.h" ? h : c;
        f.content += "\n// Le débogage : ce que montre un fil d'un type du projet (fl_debug.h).\nnamespace flt {\n" + more + "\n}  // namespace flt\n";
        ViGenerator::includeDebug(f.content);
    }
}

std::vector<GeneratedFile> generateTypes(const Project& project, const ProjectAnalysis& analysis)
{
    bool complexes = false, matrices = false, classes = false, images = false, sounds = false, dicts = false;
    for (const TypeInfo& t : analysis.types) {
        classes = classes || t.isClass;
        for (const FieldInfo& f : t.fields) {
            dicts = dicts || isDict(f.type);   // un dictionnaire (0.56) : <map>
            complexes = complexes || valuePart(f.type).base == Base::Complex;
            matrices = matrices || valuePart(f.type) == Type::Matrix;   // depuis la 0.56, celles d'un dictionnaire
            images = images || needsImage(f.type);
            sounds = sounds || needsSound(f.type);
        }
    }
    const bool complexRuntime = complexes || usesComplex(analysis);
    const bool dictRuntime = dicts || usesDicts(analysis);

    std::string h = banner("types du projet « " + project.name + " »");
    h += "#pragma once\n\n";
    if (complexes) h += "#include <complex>\n";
    h += "#include <cstdint>\n";
    if (dicts) h += "#include <map>\n";
    h += "#include <string>\n#include <vector>\n";
    if (matrices || classes || images || sounds) {
        // Une matrice se range entière dans la struct : fl_algebra.h, qui inclut fl_runtime.h, sous les
        // réglages des fichiers des VI, que cet en-tête peut précéder. Une classe (0.41) hérite de flrt::Object, et
        // ses objets sont des flrt::Ref : fl_object.h, de même. Une image (0.50) aussi : fl_image.h ; un son (0.52),
        // fl_sound.h.
        h += "\n";
        if (complexRuntime) h += std::string("#ifndef FLRT_COMPLEX\n") + kComplexDefine + "#endif\n";
        if (dictRuntime) h += std::string("#ifndef FLRT_DICT\n") + kDictDefine + "#endif\n";
        if (usesTasks(project)) h += std::string("#ifndef FLRT_TASKS\n") + kTasksDefine + "#endif\n";
        if (matrices) h += "#include \"fl_algebra.h\"\n";
        if (images) h += "#include \"fl_image.h\"\n";
        if (sounds) h += "#include \"fl_sound.h\"\n";
        if (classes) h += "#include \"fl_object.h\"\n";
    }
    if (complexes) h += kComplexAlias;
    h += "\nnamespace flt {\n";
    // Les classes (0.41), déclarées d'avance : un attribut, un paramètre peut désigner un objet de n'importe laquelle.
    if (classes) {
        h += "\n";
        for (const TypeInfo& t : analysis.types)
            if (t.isClass) h += "class " + t.ident + ";\n";
    }
    std::string c = banner("comparaison et texte des types du projet « " + project.name + " »");
    if (complexRuntime) c += kComplexDefine;
    if (dictRuntime) c += kDictDefine;
    if (usesTasks(project)) c += kTasksDefine;
    c += "#include \"fl_runtime.h\"\n#include \"fl_types.h\"\n\nnamespace flt {\n";
    for (const TypeInfo& t : analysis.types) {
        h += "\n// " + commentText(t.name);
        if (!trim(t.description).empty()) h += " : " + commentText(t.description);
        if (t.isClass) {
            // Une classe (0.41) : ses membres, ses fonctions membres définies dans leurs propres fichiers ; ses attributs,
            // publics ou privés. Un membre qui a une erreur n'est pas déclaré : rien ne l'appelle dans le programme.
            //   class Compteur : public flrt::Object {
            //   public:
            //       static constexpr const char* fl_name = "Compteur";
            //       void fl_construire(int32_t pas);   // « Constructeur »
            //       void incrementer(int32_t& valeur);
            //       int32_t valeur_ = 0;   // « valeur »
            //   private:
            //       int32_t pas_ = 1;      // « pas »
            //   };
            const auto note = [](const std::string& name, const std::string& ident, const std::string& description) {
                std::string s;
                if (name != ident || !trim(description).empty()) {
                    s = "   // « " + commentText(name) + " »";
                    if (!trim(description).empty()) s += " : " + commentText(description);
                }
                return s;
            };
            // Depuis la 0.44 : sa classe de base et ses interfaces, ses membres protégés, ses méthodes virtuelles (« virtual »,
            // « override » pour une redéfinition, « = 0 » pour une virtuelle pure). Une interface n'hérite pas de
            // flrt::Object : elle n'a que son destructeur virtuel et ses méthodes virtuelles pures.
            //   class Thermocouple : public Capteur, public Etalonnable {
            //   public:
            //       static constexpr const char* fl_name = "Thermocouple";
            //       void mesurer(double brut, double& mesure) override;
            //   protected:
            //       int32_t type_ = 0;
            //   };
            std::string open, kept, hidden;
            const auto section = [&](bool isPrivate, bool isProtected) -> std::string& { return isPrivate ? hidden : isProtected ? kept : open; };
            for (const std::string& key : t.members) {
                const auto va = analysis.vis.find(key);
                const auto vi = project.vis.find(key);
                if (va == analysis.vis.end() || vi == project.vis.end()) continue;
                const Vi& m = vi->second;
                const std::string role = m.role == kRoleConstructor ? "constructeur" : m.role == kRoleDestructor ? "destructeur" : "";
                if (!va->second.ok) {
                    section(m.isPrivate, m.isProtected) += "    // « " + commentText(m.member) + " » : non déclaré, il a une erreur.\n";
                    continue;
                }
                const bool method = m.role == kRoleMethod;
                const bool redefines = method && t.overrides.count(m.member) > 0;
                // Une méthode de classe (0.47) : « static » (signature), jamais virtuelle.
                const bool pure = method && (m.isPure || t.isInterface);
                std::string decl = "    " + std::string(method && !redefines && (m.isVirtual || pure) ? "virtual " : "") + signature(va->second.iface, false) +
                                   (redefines ? " override" : "") + (pure ? " = 0" : "") + ";";
                const std::string described = role.empty() ? m.description : role + (trim(m.description).empty() ? "" : " ; " + m.description);
                decl += note(m.member, va->second.iface.member, described);
                section(m.isPrivate, m.isProtected) += decl + "\n";
                if (m.role == kRoleDestructor) open = "    ~" + t.ident + "() override;\n    void fl_fermer() override;\n" + open;
            }
            // Les surcharges héritées que la classe garde visibles à côté des siennes (0.45).
            //   using Capteur::mesurer;   // les surcharges de « mesurer » héritées de « Capteur »
            std::string usedOpen, usedKept;
            for (const TypeInfo::Using& u : t.usings) {
                const TypeInfo* parent = analysis.findType(u.parent);
                if (!parent) continue;
                std::string fn = u.ident;
                std::vector<std::string> chain{parent->name};
                chain.insert(chain.end(), parent->ancestors.begin(), parent->ancestors.end());
                chain.insert(chain.end(), parent->allInterfaces.begin(), parent->allInterfaces.end());
                for (auto level = chain.rbegin(); level != chain.rend(); ++level)
                    if (const TypeInfo* ct = analysis.findType(*level))
                        for (const std::string& key : ct->members)
                            if (const auto pa = analysis.vis.find(key); pa != analysis.vis.end() && pa->second.iface.member == u.ident) fn = pa->second.iface.fn;
                (u.isProtected ? usedKept : usedOpen) += "    using " + parent->ident + "::" + u.ident + ";   // les surcharges de « " + commentText(fn) +
                                                         " » héritées de « " + commentText(parent->name) + " »\n";
            }
            open = usedOpen + open;
            kept = usedKept + kept;
            // Une classe à instance unique (0.47) : son objet, que rend fl_instance, défini plus bas, en ligne, dans cet en-tête.
            if (t.isSingleton) open = "    static flrt::Ref<flt::" + t.ident + "> fl_instance();   // son instance unique, créée au premier appel\n" + open;
            // Les attributs de classe (0.47), « static inline », un seul pour toute la classe ; les constantes de classe, « static
            // constexpr » pour un nombre, un booléen ou une énumération, « static inline const » sinon.
            //   static inline int32_t compteur_ = 0;   // « compteur »
            //   static constexpr double zero_absolu_ = -273.15;   // « zéro absolu »
            for (const FieldInfo& f : t.fields) {
                const bool literal = f.type.rank == 0 && (isRealBase(f.type.base) || f.type == Type::Bool || f.type.base == Base::Enum);
                const std::string kind = f.isConst ? (literal ? "static constexpr " : "static inline const ") : f.isStatic ? "static inline " : "";
                section(!f.isPublic && !f.isProtected, f.isProtected) += "    " + kind + declaration(f.ident, f.def, f.type) + note(f.name, f.ident, f.description) + "\n";
            }
            std::vector<std::string> parents;
            if (!t.isInterface) {
                const TypeInfo* base = t.base.empty() ? nullptr : analysis.findType(t.base);
                parents.push_back(base ? "public " + base->ident : std::string("public flrt::Object"));
            }
            for (const std::string& name : t.interfaces)
                if (const TypeInfo* i = analysis.findType(name)) parents.push_back("public " + i->ident);
            // Une classe finale, ou à instance unique (0.47) : aucune classe n'en dérive.
            h += "\nclass " + t.ident + (t.isFinal || t.isSingleton ? " final" : "") + (parents.empty() ? std::string() : " : " + join(parents, ", ")) +
                 " {\npublic:\n";
            if (t.isInterface) h += "    virtual ~" + t.ident + "() = default;\n";
            else h += "    static constexpr const char* fl_name = " + cppStringLiteral(t.name) + ";\n";
            h += open;
            if (!kept.empty()) h += "\nprotected:\n" + kept;
            if (!hidden.empty()) h += "\nprivate:\n" + hidden;
            h += "};\n";
            if (t.isSingleton) {
                // Son instance unique (0.47) : créée au premier appel, par son constructeur s'il en a un, et gardée jusqu'à la fin du
                // programme ; le C++ la crée une seule fois, même si des tâches la demandent ensemble. Une fonction « inline » de
                // l'en-tête : un programme qui ne s'en sert pas ne compile pas les membres de la classe, et ne la voit pas.
                //   inline flrt::Ref<Journal> Journal::fl_instance()
                //   {
                //       static const flrt::Ref<Journal> unique = flrt::make_single<Journal>([](Journal& o) { o.fl_construire(); }, "…");
                //       return unique;
                //   }
                std::string ctor;
                for (const TypeInfo* at = &t; at && ctor.empty();) {
                    if (!at->constructor.empty()) ctor = at->constructor;
                    at = at->base.empty() ? nullptr : analysis.findType(at->base);
                }
                const auto ca = ctor.empty() ? analysis.vis.end() : analysis.vis.find(ctor);
                const std::string init = ca != analysis.vis.end() && ca->second.ok ? "[](" + t.ident + "& objet) { objet.fl_construire(); }, " : "";
                h += "\n// " + commentText(t.name) + " : son instance unique, créée au premier appel\n";
                h += "inline flrt::Ref<" + t.ident + "> " + t.ident + "::fl_instance()\n{\n    static const flrt::Ref<" + t.ident + "> unique = flrt::make_single<" + t.ident +
                     ">(" + init + cppStringLiteral("instance unique de « " + t.name + " »") + ");\n    return unique;\n}\n";
            }
            continue;
        }
        if (t.isEnum) {
            // Une énumération (0.39) : un enum class sur 32 bits, son texte (le nom de la valeur), et de quoi la
            // retrouver d'après un entier ou d'après un nom (« Vers l'énumération »).
            //   enum class Etat : int32_t {
            //       Arret = 0,   // « Arrêt »
            //       Marche = 1,
            //   };
            h += "\nenum class " + t.ident + " : int32_t {\n";
            std::string names, byValue, byName;
            for (const ValueInfo& v : t.values) {
                std::string note;
                if (v.name != v.ident || !trim(v.description).empty()) {
                    note = "   // « " + commentText(v.name) + " »";
                    if (!trim(v.description).empty()) note += " : " + commentText(v.description);
                }
                h += "    " + v.ident + " = " + unparenthesized(cppIntLiteral(static_cast<int>(v.value))) + "," + note + "\n";
                names += "        case " + t.ident + "::" + v.ident + ": return " + cppStringLiteral(v.name) + ";\n";
                byValue += "        case " + unparenthesized(cppIntLiteral(static_cast<int>(v.value))) + ": return " + t.ident + "::" + v.ident + ";\n";
                byName += "    if (name == " + cppStringLiteral(v.name) + ") return " + t.ident + "::" + v.ident + ";\n";
            }
            h += "};\n";
            h += "std::string to_string(" + t.ident + " v);\n";
            h += t.ident + " from_value(int64_t value, " + t.ident + " fallback, bool& found);\n";
            h += t.ident + " from_value(const std::string& name, " + t.ident + " fallback, bool& found);\n";

            c += "\n// " + commentText(t.name) + "\n";
            c += "std::string to_string(" + t.ident + " v)\n{\n    switch (v) {\n" + names + "    }\n";
            c += "    return std::to_string(static_cast<int32_t>(v));   // un entier converti qui n'est la valeur d'aucun nom\n}\n";
            c += "\n" + t.ident + " from_value(int64_t value, " + t.ident + " fallback, bool& found)\n{\n    found = true;\n    switch (value) {\n" +
                 byValue + "        default: break;\n    }\n    found = false;\n    return fallback;\n}\n";
            c += "\n" + t.ident + " from_value(const std::string& name, " + t.ident + " fallback, bool& found)\n{\n    found = true;\n" + byName +
                 "    found = false;\n    return fallback;\n}\n";
            continue;
        }
        h += "\nstruct " + t.ident + " {\n";
        std::vector<std::string> same, shown;
        for (const FieldInfo& f : t.fields) {
            std::string note;
            if (f.name != f.ident || !trim(f.description).empty()) {
                note = "   // « " + commentText(f.name) + " »";
                if (!trim(f.description).empty()) note += " : " + commentText(f.description);
            }
            h += "    " + declaration(f.ident, f.def, f.type) + note + "\n";
            same.push_back("a." + f.ident + " == b." + f.ident);
            shown.push_back(cppStringLiteral(std::string(shown.empty() ? "{" : ", ") + f.name + ": ") + " + flrt::element_text(v." + f.ident + ")");
        }
        h += "};\n";
        h += "bool operator==(const " + t.ident + "& a, const " + t.ident + "& b);\n";
        h += "bool operator!=(const " + t.ident + "& a, const " + t.ident + "& b);\n";
        h += "std::string to_string(const " + t.ident + "& v);\n";

        c += "\n// " + commentText(t.name) + "\n";
        if (t.fields.empty()) {
            c += "bool operator==(const " + t.ident + "&, const " + t.ident + "&)\n{\n    return true;\n}\n";
        } else {
            c += "bool operator==(const " + t.ident + "& a, const " + t.ident + "& b)\n{\n    return " + join(same, " && ") + ";\n}\n";
        }
        c += "\nbool operator!=(const " + t.ident + "& a, const " + t.ident + "& b)\n{\n    return !(a == b);\n}\n";
        if (t.fields.empty()) {
            c += "\nstd::string to_string(const " + t.ident + "&)\n{\n    return \"{}\";\n}\n";
        } else {
            c += "\nstd::string to_string(const " + t.ident + "& v)\n{\n    return std::string(" + shown[0].substr(0, shown[0].find(" + flrt::")) + ")" +
                 shown[0].substr(shown[0].find(" + flrt::"));
            for (std::size_t k = 1; k < shown.size(); ++k) c += " + " + shown[k];
            c += " + \"}\";\n}\n";
        }
    }
    h += "\n}  // namespace flt\n";
    c += "\n}  // namespace flt\n";
    return {{"fl_types.h", h}, {"fl_types.cpp", c}};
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

std::string projectIdent(const Project& project)
{
    const std::string id = asciiIdent(project.name);
    return id.empty() ? std::string("programme") : id;
}

std::string executableName(const Project& project)
{
    return project.options.name.empty() ? projectIdent(project) : project.options.name;
}

// Un VI générique (0.55) : le corps de chaque instance que le programme exécute, T écrit « T » là où l'instance a son type.
// Le même texte pour toutes : un seul modèle ; sinon, une spécialisation par type, chaque corps écrit avec ses types.
static std::vector<GeneratedFile> generateGeneric(const Project& project, const ProjectAnalysis& analysis, const Vi& vi,
                                                  std::map<std::string, std::string>* values, const GlobalsPanel* panel, const PanelProps* props, bool debug)
{
    std::vector<const ViInstance*> live;
    if (const auto it = analysis.instances.find(vi.name); it != analysis.instances.end())
        for (const ViInstance& inst : it->second)
            if (inst.live) live.push_back(&inst);
    std::vector<std::unique_ptr<ViGenerator>> parts;
    for (const ViInstance* inst : live) {
        parts.push_back(std::make_unique<ViGenerator>(project, analysis, vi, &inst->analysis, panel, props));
        parts.back()->setDebug(debug);
        const TypeParamScope param(inst->param);
        parts.back()->writeBody();
    }
    bool single = true;
    for (std::size_t k = 1; k < parts.size(); ++k) single = single && parts[k]->sameCode(*parts[0]);
    if (!single) {
        parts.clear();
        for (const ViInstance* inst : live) {
            parts.push_back(std::make_unique<ViGenerator>(project, analysis, vi, &inst->analysis, panel, props));
            parts.back()->setDebug(debug);
            parts.back()->writeBody();
        }
    }
    std::vector<ViGenerator*> bodies;
    for (const auto& p : parts) bodies.push_back(p.get());
    ViGenerator own(project, analysis, vi, nullptr, panel, props);
    std::vector<GeneratedFile> files = own.assembleGeneric(bodies, live, single);
    std::size_t limit = std::string::npos;
    for (std::size_t k = single && !parts.empty() ? 1 : parts.size(); debug && k-- > 0;) parts[k]->weave(files[1].content, limit);
    if (values && !parts.empty()) *values = parts[0]->values();
    return files;
}

// Le fichier qui porte le code du VI reçoit ce que le débogage y pose.
static void weaveInto(const ViGenerator& gen, std::vector<GeneratedFile>& files)
{
    for (GeneratedFile& f : files) {
        std::size_t limit = std::string::npos;
        if (!f.vi.empty()) gen.weave(f.content, limit);
    }
}

// panel : les variables globales que l'IHM du programme montre, s'il en a une (generateProject) ; props : ce qu'elle
// montre, pour les nœuds « Propriétés ». debug : le code s'arrête où on le lui demande et garde la valeur de chaque fil
// (fl_debug.h).
static std::vector<GeneratedFile> generateViWith(const Project& project, const ProjectAnalysis& analysis, const std::string& viName,
                                                 std::map<std::string, std::string>* values, const GlobalsPanel* panel, const PanelProps* props = nullptr,
                                                 bool debug = false)
{
    if (analysis.vis.at(viName).iface.generic) return generateGeneric(project, analysis, project.vis.at(viName), values, panel, props, debug);
    ViGenerator gen(project, analysis, project.vis.at(viName), nullptr, panel, props);
    gen.setDebug(debug);
    std::vector<GeneratedFile> files = gen.run();
    if (debug) weaveInto(gen, files);
    if (values) *values = gen.values();
    return files;
}

std::vector<GeneratedFile> generateVi(const Project& project, const ProjectAnalysis& analysis, const std::string& viName,
                                      std::map<std::string, std::string>* values)
{
    return generateViWith(project, analysis, viName, values, nullptr);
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

// Un fichier généré qui se sert de SSH (0.37) : il inclut fl_ssh.h.
static bool usesSsh(const GeneratedFile& f) { return f.content.find("#include \"fl_ssh.h\"") != std::string::npos; }

// ssh : un VI du projet se sert de SSH (0.37). Le programme commence alors par répondre à ssh, qui le relance
// pour lui demander le mot de passe d'une connexion (fl_ssh.h).
//
// face (0.59) : le VI est exécuté seul, depuis sa face-avant. Ses entrées et ses sorties posées sur elle sont des commandes
// et des indicateurs (fl_panel.h), que l'éditeur lit et règle pendant l'exécution par un serveur local ; la fonction
// appelée est la variante du VI qui les reçoit, flp::vi_<VI>.
//
// window (0.61) : ce VI est le VI principal d'un programme à IHM. Le programme est celui du projet (main.cpp, le nom du
// projet) ; il sert lui-même la page de sa face-avant (fl_ihm_page.cpp, et panel.json compilé ici), l'ouvre dans sa
// fenêtre, exécute le diagramme quand elle s'est présentée, et finit quand elle se ferme.
//
// view : le projet a choisi une vue web (view.h). Le programme est le même, à ceci près : sa fenêtre montre la page de la
// vue, dont les fichiers sont tous dans fl_ihm_page.cpp, et ses commandes et ses indicateurs sont les variables que la
// vue lie.
struct FaceMain {
    std::map<std::string, bool> bound;   // les variables posées, par leur identifiant ; vrai : une commande
    std::set<std::string> graphed;       // les sorties qu'un graphe montre (0.60) : la console ne les écrit pas
    std::string defines;                 // ce que la face-avant demande à la bibliothèque d'exécution
    bool types = false;                  // le projet a des types : fl_panel_types.h
    bool window = false;                 // l'IHM du programme (0.61)
    std::string app;                     // le nom du programme : le profil du navigateur de sa fenêtre le porte
    int width = 0;                       // la zone que la fenêtre montre
    int height = 0;
    bool closeAtEnd = false;             // la fenêtre se ferme quand le diagramme a fini
    int start = 0;                       // la fenêtre au démarrage (0.62) : 0, à sa taille ; 1, agrandie ; 2, en plein écran
    std::string stop;                    // la commande que la fermeture de la fenêtre met à vrai
    std::string panelJson;               // la face-avant telle que la page la lit (panel.json)
    std::string view;                    // une vue web (view.h) : son nom ; la fenêtre montre sa page, pas la face-avant
    bool desktop = false;                // cette vue demande une fenêtre de bureau : le programme la dessine lui-même
    bool images = false;                 // et elle a des images, ou une icône : le programme emporte de quoi les décoder
    bool disk = false;                   // un élément de cette fenêtre fait choisir un fichier : de quoi lire le disque (disk_transport.h)
    bool frames = false;                 // un cadre web y montre une page : de quoi la donner (frame_transport.h)
    // Les fenêtres de l'IHM en plus de celle du programme (format 56), une ligne de flrt::panel_popups (fl_panel.h) chacune.
    std::vector<std::string> popups;
    bool apart = false;                  // l'une d'elles ne dépend d'aucune : c'est une vraie fenêtre de plus
};

// Ces lignes : la fenêtre, telle que le runtime la nomme, le nom de sa propriété « Ouverte », celle dont elle dépend, et si
// elle est ouverte au départ. apart : l'une d'elles ne dépend d'aucune.
static std::vector<std::string> popupLines(const Project& project, const std::string& root, bool view, bool& apart)
{
    std::vector<std::string> lines;
    IhmKey shown;
    ihmKey("shown", shown);
    const auto add = [&](const std::string& id, const std::string& of, const Json& data) {
        if (data["kind"].asString() != kPopupKind) return;
        const std::string parent = data["parent"].asString();
        apart = apart || parent.empty();
        lines.push_back("{" + cppStringLiteral(gestureTarget(id)) + ", " + cppStringLiteral(shown.name + " " + of) + ", " +
                        cppStringLiteral(parent.empty() || parent == kPopupMain ? std::string() : gestureTarget(parent)) + ", " + (data["shown"].asBool(false) ? "true" : "false") + "}");
    };
    if (view) {
        for (const ViewItem& item : project.view.items)
            if (project.view.drawn()) add(item.id, "de l'élément « " + item.id + " »", item.data);
        return lines;
    }
    for (const PanelItem& item : project.vis.at(root).panel)
        if (!item.id.empty() && !item.data["hidden"].asBool(false)) add(item.id, "du décor « " + item.name + " »", item.data);
    return lines;
}

// Les octets d'un texte en décimal, trente-deux par ligne, chacun suivi d'une virgule : un tableau d'octets est accepté
// par tous les compilateurs, quelle que soit sa taille (une chaîne littérale ne l'est pas, passé 64 Ko, par MSVC).
static std::string byteList(const std::string& data)
{
    std::string s;
    s.reserve(data.size() * 4 + data.size() / 32 + 8);
    for (std::size_t k = 0; k < data.size(); ++k) {
        if (k % 32 == 0) s += '\n';
        s += std::to_string(static_cast<unsigned>(static_cast<unsigned char>(data[k])));
        s += ',';
    }
    return s;
}

static GeneratedFile mainFile(const Project& project, const ProjectAnalysis& analysis, const std::string& viName, bool ssh, const FaceMain* face = nullptr)
{
    const ViInterface& iface = analysis.vis.at(viName).iface;
    const bool window = face && face->window;
    const std::string exe = face && !window ? faceFile(iface) : executableName(project);
    const bool ownArguments = readsOwnArguments(project, analysis, viName);
    const auto bound = [&](const Terminal& t) { return face && face->bound.count(t.id) > 0; };
    // Les noms de main() à elle (« page », « ihm », « code »…). Une entrée ou une sortie du VI qui en porte un le garde :
    // c'est celui de main() qui prend un numéro.
    const auto own = [&](const std::string& name) {
        const auto taken = [&](const std::string& id) {
            for (const std::vector<Terminal>* side : {&iface.inputs, &iface.outputs})
                for (const Terminal& t : *side)
                    if (t.ident == id) return true;
            return false;
        };
        std::string id = name;
        for (int k = 2; taken(id); ++k) id = name + std::to_string(k);
        return id;
    };
    const std::string panel = own("kPanel");   // la face-avant du VI, à côté de main()

    const bool view = window && !face->view.empty();
    const bool desktop = view && face->desktop;
    std::string s = banner(view ? "point d'entrée du projet « " + project.name + " » : exécute le VI principal « " + viName + " », dont l'IHM « " + face->view +
                                      (desktop ? " » est l'IHM du programme, dans une fenêtre de bureau." : " » est l'IHM du programme.")
                           : window ? "point d'entrée du projet « " + project.name + " » : exécute le VI principal « " + viName + " », dont la face-avant est l'IHM du programme."
                           : face ? "point d'entrée du VI « " + viName + " » du projet « " + project.name + " », exécuté seul depuis sa face-avant."
                                  : "point d'entrée du projet « " + project.name + " » : exécute le VI principal « " + viName + " ».");
    s += window ? "#include <cstddef>\n#include <cstdio>\n#include <string>\n#include <vector>\n\n" : "#include <cstdio>\n#include <string>\n\n";
    s += "#define FLRT_MAIN   // active la lecture des options (flrt::Args) dans fl_runtime.h\n";
    if (usesComplex(analysis)) s += kComplexDefine;
    if (usesDicts(analysis)) s += kDictDefine;
    if (usesTasks(project)) s += kTasksDefine;
    if (face) s += face->defines;
    bool matrices = false, references = false, links = false, images = false, sounds = false;
    std::set<std::string> webs;   // les en-têtes des sessions web, serveurs HTTP et requêtes reçues (0.36), des fenêtres (0.48)
    for (const std::vector<Terminal>* side : {&iface.inputs, &iface.outputs}) {
        for (const Terminal& t : *side) {
            matrices = matrices || t.type == Type::Matrix || ((hasItem(t.type) || isDict(t.type)) && t.type.item == Base::Matrix);
            images = images || needsImage(t.type);   // une image (0.50)
            sounds = sounds || needsSound(t.type);   // un son (0.52)
            references = references || needsSync(t.type);   // une file d'attente, un verrou… (0.33)
            links = links || needsLink(t.type);             // une liaison, une écoute, un socket UDP (0.35)
            if (hasOwnHeader(t.type)) webs.insert(runtimeHeader(t.type.base));
        }
    }
    s += "#include \"fl_runtime.h\"\n";
    if (matrices) s += "#include \"fl_algebra.h\"\n";
    if (images) s += "#include \"fl_image.h\"\n";
    if (sounds) s += "#include \"fl_sound.h\"\n";
    if (references) s += "#include \"fl_sync.h\"\n";
    if (links) s += "#include \"fl_link.h\"\n";
    for (const std::string& header : webs) s += "#include \"" + header + "\"\n";
    if (ssh) s += "#include \"fl_ssh.h\"\n";
    s += "#include \"" + (face ? faceFile(iface) : iface.funcName) + ".h\"\n";
    if (desktop) {
        // La fenêtre de bureau (fl_desktop.h) ; avec des images, de quoi les décoder (image_codecs.cpp).
        if (face->images) s += "#define FLRT_DESKTOP_IMAGES   // la vue a des images, ou une icône : fl_desktop.h amène de quoi les décoder\n";
        s += "#include \"fl_desktop.h\"\n";
    }
    if (window && face->disk) s += "#include \"disk_transport.h\"\n";
    if (window && face->frames) s += "#include \"frame_transport.h\"\n";
    s += "\n";
    if (window && project.options.window.value_or(true)) {   // le projet peut garder sa console (options.h)
        s += "#if defined(_MSC_VER)\n";
        s += view ? "// Un programme à IHM n'a pas de console : sa fenêtre est celle de son IHM. (MinGW : -mwindows, à l'édition de liens.)\n"
                  : "// Un programme à IHM n'a pas de console : sa fenêtre est celle de sa face-avant. (MinGW : -mwindows, à l'édition de liens.)\n";
        s += "#pragma comment(linker, \"/SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup\")\n#endif\n\n";
    }
    if (window) {
        if (desktop) {
            s += "namespace flrt {\nconst fl::panel::Asset* ihm_page(std::size_t& count);   // fl_ihm_page.cpp : vue.json, et les images que la vue nomme\n}\n\n";
        } else if (view) {
            s += "namespace flrt {\nconst fl::panel::Asset* ihm_page(std::size_t& count);   // fl_ihm_page.cpp : les fichiers de l'IHM du projet, filaire.js et vue.json\n}\n\n";
        } else {
            s += "namespace flrt {\nconst fl::panel::Asset* ihm_page(std::size_t& count);   // fl_ihm_page.cpp : la page de l'IHM, la même pour tous les programmes\n}\n\n";
            s += "namespace {\n// La face-avant du VI principal, telle que la page la lit (panel.json) ; un zéro la termine.\nconst unsigned char " + panel + "[] = {" +
                 byteList(face->panelJson) + "\n0};\n}  // namespace\n\n";
        }
    }
    s += "int main(int argc, char** argv)\n{\n";
    if (ssh) {
        s += "    // SSH : pour une connexion par mot de passe, ssh relance ce programme et lui pose sa question. Il\n";
        s += "    // lui rend alors le mot de passe, et finit là.\n";
        s += "    if (const int asked = flrt::ssh_askpass(argc, argv); asked >= 0) return asked;\n";
    }
    s += "    flrt::init_console();\n";
    if (face && !window) {
        s += "    // La face-avant : le dossier de l'exécution, que l'éditeur donne par « --filaire-face= » (retiré des arguments).\n";
        s += "    flrt::panel_open(argc, argv);\n";
    }
    if (ownArguments) {
        s += "    // Le programme lit ses arguments (bloc « Arguments du programme ») : ce qui n'est pas une\n";
        s += "    // entrée du VI principal lui revient, --help compris.\n";
        s += "    flrt::Args args(argc, argv, true);\n";
    } else {
        s += "    flrt::Args args(argc, argv);\n";
    }

    // Une entrée d'une énumération du projet (0.39) se donne par le nom de l'une de ses valeurs : --etat=Marche.
    const auto enumOf = [&](const Terminal& t) -> const TypeInfo* {
        if (t.type.base != Base::Enum || t.type.rank != 0) return nullptr;
        const TypeInfo* info = analysis.findType(t.type);
        return info && info->isEnum && !info->values.empty() ? info : nullptr;
    };
    const auto enumNames = [](const TypeInfo& info) {
        std::vector<std::string> names;
        for (const ValueInfo& v : info.values) names.push_back(v.name);
        return join(names, ", ");
    };

    // Aide : une ligne par entrée.
    std::string usage = "Usage : " + exe;
    for (const Terminal& t : iface.inputs) {
        if (enumOf(t)) usage += " [--" + t.ident + "=<valeur>]";
        else if (!argReader(t.type).empty()) usage += " [--" + t.ident + "=<" + typeWord(t.type) + ">]";
    }
    s += "    if (args.help()) {\n";
    s += "        std::puts(" + cppStringLiteral(usage) + ");\n";
    for (const Terminal& t : iface.inputs) {
        if (const TypeInfo* info = enumOf(t)) {
            // Sa valeur initiale par son nom, puis les valeurs qu'elle peut prendre.
            std::string def = info->values[0].name;
            for (const ValueInfo& v : info->values)
                if (t.def.isString() && v.ident == t.def.asString()) def = v.name;
            s += "        std::puts(" + cppStringLiteral("  --" + t.ident + "   " + t.name + " (" + typeLabel(t.type) + ", défaut : " + def + " ; valeurs : " +
                                                   enumNames(*info) + ")") + ");\n";
            continue;
        }
        if (argReader(t.type).empty()) continue;
        std::string def = plainValue(t.def, t.type, t.base);
        if (t.type == Type::String) def = "\"" + def + "\"";
        else if (t.type.isArray() && def.empty()) def = "tableau vide";
        s += "        std::puts(" + cppStringLiteral("  --" + t.ident + "   " + t.name + " (" + typeLabel(t.type) + ", défaut : " + def + ")") + ");\n";
    }
    s += "        return 0;\n    }\n";

    if (!iface.inputs.empty()) {
        s += window ? "\n    // Entrées du VI principal : des commandes de l'IHM. Valeur initiale, modifiable par --nom=valeur, puis réglée dans la fenêtre.\n"
             : face ? "\n    // Entrées du VI : des commandes de sa face-avant. Valeur initiale, modifiable par --nom=valeur, puis celle que donne l'éditeur.\n"
                    : "\n    // Entrées du VI principal : valeur initiale, modifiable par --nom=valeur.\n";
        for (const Terminal& t : iface.inputs) {
            const std::string reader = argReader(t.type);
            const std::string value = literal(t.def, t.type, t.base);
            if (bound(t)) {
                // Une commande (0.59) : la même valeur de départ, que la face-avant remplace par la sienne.
                std::string init = reader.empty() ? value : "args." + reader + "(" + cppStringLiteral(t.ident) + ", " + value + ")";
                if (const TypeInfo* info = enumOf(t))
                    init = "args.get_enum(" + cppStringLiteral(t.ident) + ", " + value + ", " + cppStringLiteral(enumNames(*info)) + ")";
                s += "    flrt::Control<" + std::string(cppType(t.type)) + "> " + t.ident + "(" + cppStringLiteral(t.id) + ", " + cppStringLiteral(t.name) + ", " + init +
                     ");\n";
                continue;
            }
            // Une entrée et sortie est modifiée par le VI, puis affichée avec les sorties. Un tableau qui ne se
            // lit pas sur la ligne de commande s'écrit avec son type une seule fois (0.18).
            const std::string type = cppType(t.type);
            if (isReference(t.type))   // une référence (0.33) ne se lit pas sur la ligne de commande : non créée
                s += "    " + std::string(t.inout ? "" : "const ") + type + " " + t.ident + "{};\n";
            else if (const TypeInfo* info = enumOf(t))   // une énumération (0.39) : par le nom de sa valeur
                s += "    " + std::string(t.inout ? "" : "const ") + type + " " + t.ident + " = args.get_enum(" + cppStringLiteral(t.ident) + ", " + value + ", " +
                     cppStringLiteral(enumNames(*info)) + ");\n";
            else if (reader.empty() && (t.type.isArray() || t.type == Type::Matrix || t.type.base == Base::Cluster || isDict(t.type)))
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
        if (!declared)
            s += window ? "\n    // Sorties du VI principal : des indicateurs de l'IHM.\n"
                 : face ? "\n    // Sorties du VI : des indicateurs de sa face-avant.\n" : "\n    // Sorties du VI principal.\n";
        declared = true;
        // Un indicateur (0.59) part de la valeur initiale de sa sortie : la face-avant la montre tant que le diagramme n'y a
        // rien écrit, et elle y reste si une erreur l'en empêche.
        if (bound(t))
            s += "    flrt::Indicator<" + std::string(cppType(t.type)) + "> " + t.ident + "(" + cppStringLiteral(t.id) + ", " + cppStringLiteral(t.name) + ", " +
                 literal(t.def, t.type, t.base) + ");\n";
        else s += "    " + std::string(cppType(t.type)) + " " + t.ident + "{};\n";
        callArgs.push_back(t.ident);
    }
    // Les arguments cachés (0.55) : le programme appelle le VI principal, dont les entrées viennent de la ligne de commande.
    if (iface.callSite) callArgs.push_back("flrt::Appel{\"\", \"\", __FILE__, __LINE__}");
    for (const Terminal& t : iface.inputs)
        if (t.texted) callArgs.push_back(cppStringLiteral("ligne de commande (" + t.ident + ")"));
    // Ce que le programme écrit de ses sorties, une fois le diagramme fini.
    const auto shows = [&](const std::string& indent) {
        std::string text;
        for (const Terminal& t : iface.outputs) {
            // Sur un graphe de la face-avant (0.60), une sortie n'est pas réécrite ici : un tableau de mille points noierait
            // la console, à chaque exécution d'un VI lancé en continu.
            if (face && face->graphed.count(t.id) > 0) continue;
            // Une sortie entière s'affiche dans sa base : « masque = 0x0FFF ».
            const std::string shown = t.ident + (bound(t) ? ".get()" : "");
            if (!t.base.empty() && isIntegerBase(t.type.base))
                text += indent + "flrt::show_based(" + cppStringLiteral(t.name) + ", " + shown + ", " + (t.base == "hex" ? "16" : "2") + ");\n";
            else
                text += indent + "flrt::show(" + cppStringLiteral(t.name) + ", " + shown + ");\n";
        }
        return text;
    };
    if (face && !face->popups.empty()) {
        // Un appel, et aucune variable : elle porterait peut-être le nom d'une variable du VI. Exécuté depuis sa face-avant, le VI a les
        // siennes sur la feuille : elles s'y ouvrent et s'y ferment de même.
        s += "\n    // Les fenêtres de l'IHM en plus de celle du programme : chacune, celle dont elle dépend, et si elle est ouverte au départ.\n";
        s += "    flrt::panel_popups({\n";
        for (std::size_t k = 0; k < face->popups.size(); ++k) s += "        " + face->popups[k] + (k + 1 < face->popups.size() ? ",\n" : "\n");
        s += "    });\n";
    }
    if (desktop) {
        // Une fenêtre de bureau : SDL veut sa fenêtre sur le premier fil, le diagramme s'exécute donc dans un autre, et tout
        // tient en un appel. Aucune variable de plus ici : elle porterait peut-être le nom d'une variable du VI.
        s += "\n    // La fenêtre de bureau du programme : ce fil, le premier, la crée et la dessine d'après sa vue, compilée dans le\n";
        s += "    // programme (vue.json) ; le diagramme s'exécute dans un fil à lui. Une erreur que rien n'y a attrapée est montrée\n";
        s += "    // dans la fenêtre, qui reste ouverte tant qu'on ne l'a pas fermée.\n";
        s += "    return flrt::panel_desktop(" + cppStringLiteral(face->app) + ", &flrt::ihm_page, " + (face->images ? "&flrt::desktop_decode" : "nullptr") + ", " + (face->disk ? "&fl::disk::tools()" : "nullptr") +
             ", " + (face->frames ? "&fl::frame::tools()" : "nullptr") + ", [&]() {\n";
        s += "        flp::" + iface.funcName + "(" + join(callArgs, ", ") + ");\n";
        if (const std::string written = shows("        "); !written.empty()) s += "\n" + written;
        s += "    });\n}\n";
        return {std::string("main.cpp"), s};
    }
    if (window) {
        s += "\n    // La fenêtre du programme : sa page, compilée dans le programme. Le diagramme part quand elle s'est ouverte.\n";
        const std::string page = own("page"), count = own("pageCount"), assets = own("assets"), ihm = own("ihm"), error = own("error");
        s += "    std::size_t " + count + " = 0;\n";
        s += "    const fl::panel::Asset* " + page + " = flrt::ihm_page(" + count + ");\n";
        s += "    std::vector<fl::panel::Asset> " + assets + "(" + page + ", " + page + " + " + count + ");\n";
        if (!view) s += "    " + assets + ".push_back({\"panel.json\", \"application/json; charset=utf-8\", " + panel + ", sizeof " + panel + " - 1});\n";
        s += "    fl::panel::Ihm " + ihm + ";\n";
        s += "    " + ihm + ".app = " + cppStringLiteral(face->app) + ";\n";
        s += "    " + ihm + ".width = " + std::to_string(face->width) + ";\n";
        s += "    " + ihm + ".height = " + std::to_string(face->height) + ";\n";
        if (face->closeAtEnd) s += "    " + ihm + ".closeAtEnd = true;   // la fenêtre se ferme quand le diagramme a fini\n";
        if (face->start == 1) s += "    " + ihm + ".start = 1;   // la fenêtre s'ouvre agrandie\n";
        if (face->start != 2 && face->apart) s += "    " + ihm + ".others = true;   // sa page en ouvrira d'autres\n";
        if (face->start == 2) s += "    " + ihm + ".start = 2;   // la fenêtre s'ouvre en plein écran, sans barre de titre ni croix\n";
        if (!face->stop.empty()) s += "    " + ihm + ".stop = " + cppStringLiteral(face->stop) + ";   // la commande que la fermeture de la fenêtre met à vrai\n";
        s += "    " + ihm + ".assets = " + assets + ".data();\n";
        s += "    " + ihm + ".assetCount = " + assets + ".size();\n";
        if (face->disk) s += "    " + ihm + ".disk = &fl::disk::tools();   // un élément y fait choisir un fichier : la page lit le disque par le programme\n";
        if (face->frames) s += "    " + ihm + ".frames = &fl::frame::tools();   // un cadre web y montre une page : le programme la donne, d'une adresse à elle\n";
        s += "    if (!flrt::panel_window(" + ihm + ")) return 3;   // la fenêtre ne s'est pas ouverte : c'est dit, et le programme finit\n";
        s += "    try {\n        flp::" + iface.funcName + "(" + join(callArgs, ", ") + ");\n";
        s += "    } catch (...) {\n";
        s += "        // Une erreur que rien n'a attrapée : la fenêtre la montre, et reste ouverte tant qu'on ne l'a pas fermée.\n";
        s += "        const std::string " + error + " = flrt::uncaught_text();\n";
        s += "        return flrt::panel_close(flrt::uncaught_error(), " + error + ");\n";
        s += "    }\n";
    } else if (face) {
        const std::string code = own("code");
        s += "\n    flrt::panel_start();   // le serveur local de la face-avant : l'éditeur y lit les indicateurs et y règle les commandes\n";
        s += "    try {\n        flp::" + iface.funcName + "(" + join(callArgs, ", ") + ");\n";
        s += "    } catch (...) {\n";
        s += "        const int " + code + " = flrt::uncaught_error();   // une erreur que rien n'a attrapée : son message, puis un code de sortie non nul\n";
        s += "        flrt::panel_finish(" + code + ");\n";
        s += "        return " + code + ";\n";
        s += "    }\n";
        s += "    flrt::panel_finish(0);   // la face-avant sait que le VI a fini, et lit ses dernières valeurs\n";
    } else {
        s += "\n    try {\n        " + (iface.callName.empty() ? iface.funcName : iface.callName) + "(" + join(callArgs, ", ") + ");\n";
        s += "    } catch (...) {\n";
        s += "        return flrt::uncaught_error();   // une erreur que rien n'a attrapée : son message, puis un code de sortie non nul\n";
        s += "    }\n";
    }
    if (!iface.outputs.empty()) s += "\n" + shows("    ");
    s += window ? "    return flrt::panel_close(0);   // la fenêtre reste sur les résultats, ou se ferme : le programme finit avec elle\n}\n" : "    return 0;\n}\n";
    return {face && !window ? faceFile(iface) + "_main.cpp" : std::string("main.cpp"), s};
}

// Le point d'entrée tel que la génération du projet l'écrit : il dépend de ce qu'emploient ce VI et ceux qu'il
// appelle (SSH, 0.37).
GeneratedFile generateMain(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    bool ssh = false;
    for (const std::string& vi : analysis.closure(viName)) {
        const auto it = analysis.vis.find(vi);
        if (ssh || it == analysis.vis.end() || !it->second.ok) continue;
        for (const GeneratedFile& f : generateVi(project, analysis, vi)) ssh = ssh || usesSsh(f);
    }
    return mainFile(project, analysis, viName, ssh);
}

// fl_ihm_page.cpp (0.61) : la page de l'IHM d'un programme, compilée dans le programme, qui la sert lui-même à sa
// fenêtre. Ce sont les fichiers de l'éditeur : la page qui tient lieu de fenêtre (web/ihm.html), sa feuille de style, et
// les modules qui dessinent une face-avant et la font vivre. Chacun : le nom sous lequel le programme le sert, la
// ressource de l'outil, son type.
static const char* const kIhmPage[][3] = {
    {"index.html", "web/ihm.html", "text/html; charset=utf-8"},
    {"style.css", "web/style.css", "text/css; charset=utf-8"},
    {"js/ihm.js", "web/js/ihm.js", "text/javascript; charset=utf-8"},
    {"js/sheet.js", "web/js/sheet.js", "text/javascript; charset=utf-8"},
    {"js/dialogbox.js", "web/js/dialogbox.js", "text/javascript; charset=utf-8"},
    {"js/gestures.js", "web/js/gestures.js", "text/javascript; charset=utf-8"},
    {"js/windows.js", "web/js/windows.js", "text/javascript; charset=utf-8"},
    {"js/elements.js", "web/js/elements.js", "text/javascript; charset=utf-8"},
    {"js/table.js", "web/js/table.js", "text/javascript; charset=utf-8"},
    {"js/tree.js", "web/js/tree.js", "text/javascript; charset=utf-8"},
    {"js/graph.js", "web/js/graph.js", "text/javascript; charset=utf-8"},
    {"js/plot.js", "web/js/plot.js", "text/javascript; charset=utf-8"},
    {"js/scale.js", "web/js/scale.js", "text/javascript; charset=utf-8"},
    {"js/shapes.js", "web/js/shapes.js", "text/javascript; charset=utf-8"},
    {"js/types.js", "web/js/types.js", "text/javascript; charset=utf-8"},
    {"js/files.js", "web/js/files.js", "text/javascript; charset=utf-8"},
    {"js/decor.js", "web/js/decor.js", "text/javascript; charset=utf-8"},
    {"js/filebrowser.js", "web/js/filebrowser.js", "text/javascript; charset=utf-8"},
    {"js/webframe.js", "web/js/webframe.js", "text/javascript; charset=utf-8"},
    {"js/util.js", "web/js/util.js", "text/javascript; charset=utf-8"},
};

static bool generateIhmPage(GeneratedFile& out, std::string& err)
{
    std::string s = banner("la page de l'IHM : les fichiers de l'éditeur qui dessinent une face-avant, que le programme sert lui-même à sa fenêtre.");
    s += "#include <cstddef>\n\n#include \"panel_transport.h\"\n\nnamespace {\n";
    std::string table;
    std::size_t k = 0;
    for (const auto& file : kIhmPage) {
        std::string data;
        if (!loadResource(file[1], data)) {
            err = std::string("ressource interne manquante : ") + file[1];
            return false;
        }
        // Un zéro de plus à la fin : jamais de tableau vide.
        s += std::string("\n// ") + file[0] + "\nconst unsigned char kData" + std::to_string(k) + "[] = {" + byteList(data) + "\n0};\n";
        table += std::string("    {\"") + file[0] + "\", \"" + file[2] + "\", kData" + std::to_string(k) + ", " + std::to_string(data.size()) + "},\n";
        ++k;
    }
    s += "\nconst fl::panel::Asset kPage[] = {\n" + table + "};\n\n}  // namespace\n\nnamespace flrt {\n\n";
    s += "const fl::panel::Asset* ihm_page(std::size_t& count)\n{\n    count = sizeof kPage / sizeof kPage[0];\n    return kPage;\n}\n\n}  // namespace flrt\n";
    out = {"fl_ihm_page.cpp", s};
    return true;
}

// panel.json (0.61) : la face-avant du VI principal telle que la page de l'IHM la lit — ce que l'éditeur sait de ce VI
// quand il dessine sa face-avant : ses variables, leur type tel que l'analyse l'a résolu (une sortie « auto » y a le
// sien), les éléments posés ou réglés, les types du projet ; et la fenêtre : son titre, sa zone, ce qu'elle fait à la fin.
//
// globals : les variables globales du projet posées sur cette face-avant (faceGlobals), chacune avec son type résolu ;
// l'élément d'une globale que la face-avant ne peut pas montrer n'y est pas.
static std::string ihmPanel(const Project& project, const ProjectAnalysis& analysis, const std::string& viName, const LiveGlobals& globals)
{
    const Vi& vi = project.vis.at(viName);
    const ViAnalysis& va = analysis.vis.at(viName);
    Json j = Json::object();
    j.set("format", Json(1));
    j.set("project", Json(project.name));
    j.set("vi", Json(viName));
    const std::string title = vi.ihm["title"].asString();
    j.set("title", Json(title.empty() ? project.name : title));
    j.set("zone", vi.ihm["zone"]);
    j.set("end", Json(vi.ihm["end"].asString() == "close" ? "close" : "stay"));
    // La fenêtre au démarrage et son contenu (0.62) : la page ne remet pas à la taille de la zone une fenêtre agrandie ou
    // en plein écran, et met la zone à l'échelle de la fenêtre si on le lui demande.
    const std::string start = vi.ihm["start"].asString();
    j.set("start", Json(start == "maximized" || start == "fullscreen" ? start : "sized"));
    j.set("fit", Json(vi.ihm["fit"].asString() == "scale" ? "scale" : "fixed"));
    Json variables = Json::array();
    for (const Variable& v : vi.variables) {
        Json vj = v.toJson();
        if (const auto it = va.vars.find(v.id); it != va.vars.end()) {
            vj.set("type", Json(typeId(it->second.type)));
            pathJson(it->second, vj);
        }
        variables.push(vj);
    }
    j.set("variables", variables);
    Json shown = Json::array();
    for (const Variable& g : project.globals) {
        const auto info = analysis.globals.find(g.id);
        if (!globals.count(g.id) || info == analysis.globals.end()) continue;
        Json gj = g.toJson();
        gj.set("type", Json(typeId(info->second.type)));
        pathJson(info->second, gj);
        shown.push(gj);
    }
    if (shown.size() > 0) j.set("globals", shown);
    Json items = Json::array();
    for (const PanelItem& item : vi.panel)
        if (item.global.empty() || globals.count(item.global)) items.push(programItem(item.data));
    j.set("items", items);
    Json types = Json::array();
    for (const TypeDef& t : project.types) types.push(t.toJson());
    j.set("types", types);
    return j.dump();
}

// Ce qui va sur une face-avant (0.59) : une valeur. Une référence, un objet, une session n'y ont pas d'élément.
static bool onPanel(Type t)
{
    return isValueBase(t.base) && !isGeneric(t);
}

std::map<std::string, bool> faceBindings(const Vi& vi, const ViAnalysis& va)
{
    std::map<std::string, bool> bound;
    for (const auto& kv : va.vars) {
        const VarInfo& v = kv.second;
        if (!onPanel(v.type)) continue;
        if (v.scope == "in" || v.scope == kScopeInOut) bound[v.id] = true;
        else if (v.scope == "out") bound[v.id] = false;
        else if (const PanelItem* item = v.scope == "local" ? vi.panelItem(v.id) : nullptr) bound[v.id] = item->isControl();
    }
    return bound;
}

std::string globalWriter(const ProjectAnalysis& analysis, const std::string& root, const std::string& globalId)
{
    for (const std::string& name : analysis.closure(root)) {
        const auto va = analysis.vis.find(name);
        if (va == analysis.vis.end()) continue;
        const auto v = va->second.vars.find(globalId);
        if (v != va->second.vars.end() && v->second.scope == "global" && v->second.liveWrites > 0) return name;
    }
    return std::string();
}

FaceGlobals faceGlobals(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    FaceGlobals out;
    const auto found = project.vis.find(viName);
    if (found == project.vis.end()) return out;
    const Vi& vi = found->second;
    const std::string face = "La face-avant montre ";
    for (const PanelItem& item : vi.panel) {
        if (item.global.empty()) continue;
        const auto g = analysis.globals.find(item.global);
        if (g == analysis.globals.end()) {
            out.warnings.push_back(face + "une variable globale qui n'existe plus (« " + item.global +
                                   " ») : son élément est ignoré. Ouvrez le VI dans l'éditeur et enregistrez-le : l'élément en est retiré.");
            continue;
        }
        const VarInfo& v = g->second;
        if (!onPanel(v.type)) {
            out.warnings.push_back(face + "la variable globale « " + v.name + " » (" + typeLabel(v.type) + ") : ce type ne se montre pas sur une IHM. Son élément est ignoré.");
            continue;
        }
        if (vi.findVariable(v.id)) {
            out.warnings.push_back(face + "la variable globale « " + v.name + " », dont l'identifiant (« " + v.id +
                                   " ») est aussi celui d'une variable du VI : la fenêtre ne les distinguerait pas. Son élément est ignoré.");
            continue;
        }
        // Une constante ne se règle pas : toujours un indicateur.
        const bool control = item.isControl() && !v.constant;
        out.bound[v.id] = control;
        if (!control) continue;
        // Un bouton armé revient à faux à la première lecture : sur une globale, que plusieurs VI lisent, il commute.
        if (const std::string action = item.data["action"].asString(); v.type == Type::Bool && startsWith(action, "latch"))
            out.warnings.push_back(face + "la variable globale « " + v.name + " » sous un bouton armé (« " + action +
                                   " ») : sur une globale, un bouton commute — plusieurs VI la lisent, et le premier désarmerait le bouton pour les autres. "
                                   "Choisissez une action de commutation.");
        const std::string writer = globalWriter(analysis, viName, v.id);
        if (!writer.empty())
            out.warnings.push_back(face + "la variable globale « " + v.name + " » en commande, et le diagramme l'écrit" +
                                   (writer == viName ? std::string() : " (VI « " + writer + " »)") +
                                   " : une écriture du diagramme remplace ce qu'on vient de régler dans la fenêtre, et un réglage fait entre une lecture et "
                                   "l'écriture qui la suit se perd. Posez-la en indicateur si seul le diagramme doit l'écrire.");
    }
    return out;
}

std::string faceName(const ProjectAnalysis& analysis, const std::string& viName)
{
    const auto it = analysis.vis.find(viName);
    return it == analysis.vis.end() ? std::string("face") : faceFile(it->second.iface);
}

std::string faceRefusal(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    const auto it = project.vis.find(viName);
    if (it == project.vis.end() || !analysis.vis.count(viName)) return "Le VI « " + viName + " » n'existe pas dans ce projet.";
    const Vi& vi = it->second;
    const ViInterface& iface = analysis.vis.at(viName).iface;
    if (vi.isMember())
        return "« " + vi.member + " » est un membre de la classe « " + vi.cls + " » : il lui faut un objet, et ne s'exécute pas seul. Appelez-le depuis un VI.";
    if (iface.generic) return "« " + viName + " » est un VI générique : il ne s'exécute pas seul, son type T venant de chaque appel. Appelez-le depuis un VI.";
    if (!iface.form.empty())
        return "« " + viName + " » reçoit ses valeurs sous une forme variadique du C++ : il ne s'exécute pas seul. Appelez-le depuis un VI.";
    return std::string();
}

// Les définitions que la face-avant demande à fl_panel.h : les valeurs qui ont leur en-tête (une matrice, une image, un
// son), parmi les variables posées et les champs des clusters du projet.
// globals : les variables globales que l'IHM montre.
static std::string panelDefines(const ProjectAnalysis& analysis, const std::map<std::string, bool>& bound, const ViAnalysis& va, const LiveGlobals& globals)
{
    bool matrices = false, images = false, sounds = false;
    const auto see = [&](Type t) {
        const Base b = isDict(t) ? t.item : t.base;
        matrices = matrices || b == Base::Matrix;
        images = images || b == Base::Image;
        sounds = sounds || b == Base::Sound;
    };
    for (const auto& kv : bound) see(va.vars.at(kv.first).type);
    for (const auto& kv : globals) see(analysis.globals.at(kv.first).type);
    for (const TypeInfo& t : analysis.types)
        if (!t.isClass && !t.isEnum)
            for (const FieldInfo& fi : t.fields)
                if (onPanel(fi.type)) see(fi.type);
    std::string s;
    if (matrices) s += "#define FLRT_PANEL_MATRIX   // face-avant : une matrice y est posée (fl_panel.h)\n";
    if (images) s += "#define FLRT_PANEL_IMAGE   // face-avant : une image y est posée (fl_panel.h)\n";
    if (sounds) s += "#define FLRT_PANEL_SOUND   // face-avant : un son y est posé (fl_panel.h)\n";
    return s;
}

// Le projet a-t-il des types dont la face-avant écrit et lit les valeurs : un cluster, une énumération ?
static bool hasPanelTypes(const ProjectAnalysis& analysis)
{
    for (const TypeInfo& t : analysis.types)
        if (!t.isClass) return true;
    return false;
}

// fl_panel_types.h (0.59) : les valeurs des types du projet écrites et lues en JSON, pour la face-avant. Une énumération
// voyage par son entier, un cluster en objet, un champ par identifiant ; un champ qui n'est pas une valeur (une référence,
// un objet) n'y est pas.
static GeneratedFile generatePanelTypes(const Project& project, const ProjectAnalysis& analysis)
{
    std::string h = banner("les types du projet « " + project.name + " » sur une face-avant : leurs valeurs écrites et lues en JSON (fl_panel.h).");
    h += "#pragma once\n\n#include \"fl_types.h\"\n#include \"fl_panel.h\"\n\nnamespace flt {\n\n";
    for (const TypeInfo& t : analysis.types) {
        if (t.isClass) continue;
        h += "inline void panel_put(std::string& o, const " + t.ident + "& v);\n";
        h += "inline bool panel_get(const flrt::JsonValue& j, " + t.ident + "& v, std::string& why);\n";
    }
    // Une valeur d'un type du projet s'écrit par sa fonction d'ici ; toute autre, par celle de la bibliothèque d'exécution.
    const auto space = [](Type t) { return (t.base == Base::Cluster || t.base == Base::Enum) && t.rank == 0 ? std::string() : std::string("flrt::"); };
    for (const TypeInfo& t : analysis.types) {
        if (t.isClass) continue;
        if (t.isEnum) {
            std::set<long long> values;
            for (const ValueInfo& v : t.values) values.insert(v.value);
            std::string cases;
            for (const long long v : values) cases += "        case " + std::to_string(v) + ":\n";
            h += "\n// « " + commentText(t.name) + " », une énumération : par son entier.\n";
            h += "inline void panel_put(std::string& o, const " + t.ident + "& v)\n{\n    flrt::panel_put(o, static_cast<int32_t>(v));\n}\n";
            h += "inline bool panel_get(const flrt::JsonValue& j, " + t.ident + "& v, std::string& why)\n{\n";
            h += "    int32_t n = 0;\n    if (!flrt::panel_get(j, n, why)) return false;\n    switch (n) {\n" + cases;
            if (!values.empty()) h += "            break;\n";
            h += "        default:\n            why = " + cppStringLiteral("ce n'est pas une valeur de « " + t.name + " »") + ";\n            return false;\n    }\n";
            h += "    v = static_cast<" + t.ident + ">(n);\n    return true;\n}\n";
            continue;
        }
        std::vector<const FieldInfo*> fields;
        for (const FieldInfo& fi : t.fields)
            if (onPanel(fi.type)) fields.push_back(&fi);
        h += "\n// « " + commentText(t.name) + " », un cluster : un objet, un champ par identifiant.\n";
        h += "inline void panel_put(std::string& o, const " + t.ident + "& v)\n{\n";
        if (fields.empty()) h += "    (void)v;\n    o += \"{}\";\n";
        for (std::size_t k = 0; k < fields.size(); ++k) {
            const FieldInfo& fi = *fields[k];
            h += "    o += " + cppStringLiteral(std::string(k ? "," : "{") + Json::quote(fi.id) + ":") + ";\n";
            h += "    " + space(fi.type) + "panel_put(o, v." + fi.ident + ");\n";
        }
        if (!fields.empty()) h += "    o += \"}\";\n";
        h += "}\n";
        h += "inline bool panel_get(const flrt::JsonValue& j, " + t.ident + "& v, std::string& why)\n{\n";
        h += "    if (j.kind != flrt::JsonKind::Object) {\n        why = \"un cluster est attendu : un objet, un champ par identifiant\";\n        return false;\n    }\n";
        if (fields.empty()) h += "    (void)v;\n";
        for (const FieldInfo* fp : fields) {
            const FieldInfo& fi = *fp;
            h += "    if (const flrt::JsonValue* f = flrt::panel_member(j, " + cppStringLiteral(fi.id) + "); f && !" + space(fi.type) + "panel_get(*f, v." + fi.ident +
                 ", why)) {\n";
            h += "        why = " + cppStringLiteral("champ « " + fi.name + " » : ") + " + why;\n        return false;\n    }\n";
        }
        h += "    return true;\n}\n";
    }
    h += "\n}  // namespace flt\n";
    return {"fl_panel_types.h", h};
}

// Les en-têtes de la bibliothèque d'exécution que demande une valeur de ce type : une matrice, une image, un son.
static void valueHeaders(Type t, std::set<std::string>& headers)
{
    if (t.base == Base::Matrix || ((hasItem(t) || isDict(t)) && t.item == Base::Matrix)) headers.insert("fl_algebra.h");
    if (needsImage(t)) headers.insert("fl_image.h");
    if (needsSound(t)) headers.insert("fl_sound.h");
}

// fl_rappels.cpp (formats 50 et 51 des VI) : les VI de rappel de l'IHM. Une fonction par commande, qui appelle ses VI de
// rappel dans l'ordre de ses éléments, une par geste sur un élément, et la table qui les donne à la bibliothèque d'exécution
// (flrt::Callbacks, fl_events.h) :
//
//   namespace {
//
//   // « consigne » : valeur changée. VI de rappel : « Noter », « Doubler ».
//   void rappel_1(const flrt::EventTaken& evenement)
//   {
//       const double valeur = flrt::event_value<double>(evenement.value());
//       vi_Noter(evenement.source(), flrt::text_of(valeur), evenement.time());
//       vi_Doubler(valeur);
//   }
//
//   // « Texte1 » : clic. VI de rappel : « Ouvrir ».
//   void rappel_2(const flrt::EventTaken& evenement)
//   {
//       vi_Ouvrir(evenement.x(), evenement.y());
//   }
//
//   flrt::Callbacks rappels({
//       {"v2", rappel_1},                                     // « consigne »
//       {"#Texte1", rappel_2, flrt::kEventClick, "Texte1"}    // « Texte1 » : clic
//   }, true);
//
//   }  // namespace
//
// Un VI de rappel est appelé comme un sous-VI dont rien ne serait câblé : celles de ses entrées qui portent un nom convenu
// (callbackInput, view.h) reçoivent l'événement, les autres leur valeur initiale, et ses sorties une variable que rien ne
// lit. La table est inscrite avant main, comme la file d'une structure d'événements. callbacks.runs : un VI du programme
// exécute l'IHM ; la table attend alors aussi « fenêtre fermée », qui finit « Exécuter l'IHM ». face : ce que l'IHM
// demande à fl_panel.h, qui lit la valeur d'un événement comme sa commande l'a lue.
static GeneratedFile callbacksFile(const Project& project, const ProjectAnalysis& analysis, const IhmCallbacks& callbacks, const FaceMain& face)
{
    std::set<std::string> headers, callees;
    std::string functions;
    std::vector<std::pair<std::string, std::string>> lines;   // une ligne de la table, son commentaire
    for (std::size_t k = 0; k < callbacks.rows.size(); ++k) {
        const IhmCallback& row = callbacks.rows[k];
        const IhmGesture* gesture = ihmGesture(row.event);
        const std::string function = "rappel_" + std::to_string(k + 1);
        const bool typed = isConcrete(row.type);   // faux : un geste sur un élément qui ne montre aucune variable
        const std::string type = typed ? cppType(row.type) : std::string();
        if (typed) valueHeaders(row.type, headers);
        bool value = false, before = false, read = false;   // ce que ses VI lisent de l'événement
        std::string body;
        std::vector<std::string> said;
        for (std::size_t c = 0; c < row.vis.size(); ++c) {
            const ViInterface& ci = analysis.vis.at(row.vis[c]).iface;
            callees.insert(ci.funcName + ".h");
            said.push_back("« " + commentText(row.vis[c]) + " »");
            const std::string prefix = "a" + std::to_string(c + 1) + "_";
            std::vector<std::string> args;
            for (const Terminal& t : ci.inputs) {
                valueHeaders(t.type, headers);
                std::string given;
                CallbackInput role = callbackInput(t.name);
                // Ce que cet événement-là n'apprend pas : l'entrée garde sa valeur initiale.
                if (!callbackGets(row.event, role) || (!typed && (role == CallbackInput::Value || role == CallbackInput::Before))) role = CallbackInput::None;
                read = read || role != CallbackInput::None;
                switch (role) {
                    case CallbackInput::Source: given = "evenement.source()"; break;
                    case CallbackInput::What: given = "evenement.what()"; break;
                    case CallbackInput::Key: given = "evenement.key()"; break;
                    case CallbackInput::Time: given = convert("evenement.time()", Type::I32, t.type); break;
                    case CallbackInput::X: given = convert("evenement.x()", Type::I32, t.type); break;
                    case CallbackInput::Y: given = convert("evenement.y()", Type::I32, t.type); break;
                    case CallbackInput::Row: given = convert("evenement.row()", Type::I32, t.type); break;
                    case CallbackInput::Col: given = convert("evenement.col()", Type::I32, t.type); break;
                    case CallbackInput::Name: given = "evenement.name()"; break;
                    case CallbackInput::Value:
                    case CallbackInput::Before: {
                        // Du type de la commande : tel quel, converti comme sur un fil, ou écrit en texte comme par « Afficher ».
                        // Un geste ne change pas la valeur : celle d'avant est la même.
                        const bool old = role == CallbackInput::Before && !gesture;
                        const std::string taken = old ? "avant" : "valeur";
                        (old ? before : value) = true;
                        given = row.type == t.type || convertible(row.type, t.type) ? convert(taken, row.type, t.type) : "flrt::text_of(" + taken + ")";
                        break;
                    }
                    case CallbackInput::None: given = unparenthesized(literal(t.def, t.type, t.base)); break;
                }
                if (!t.inout) {
                    args.push_back(given);
                    continue;
                }
                // Une entrée et sortie : le VI la reçoit par référence.
                body += "    " + std::string(cppType(t.type)) + " " + prefix + t.ident + " = " + unparenthesized(given) + ";\n";
                args.push_back(prefix + t.ident);
            }
            for (const Terminal& t : ci.outputs) {
                if (t.inout) continue;
                valueHeaders(t.type, headers);
                body += "    " + std::string(cppType(t.type)) + " " + prefix + t.ident + "{};   // sa sortie « " + commentText(t.name) + " », que rien ne lit\n";
                args.push_back(prefix + t.ident);
            }
            body += "    " + (ci.callName.empty() ? ci.funcName : ci.callName) + "(" + join(args, ", ") + ");\n";
        }
        const std::string named = "« " + commentText(gesture ? row.source : row.name) + " »" + (row.global ? ", une variable globale" : "");
        functions += "// " + named + " : " + (gesture ? gesture->said : "valeur changée") + ". VI de rappel : " + join(said, ", ") + ".\n";
        functions += "void " + function + "(const flrt::EventTaken&" + (read ? " evenement" : "") + ")\n{\n";
        if (value) functions += "    const " + type + " valeur = flrt::event_value<" + type + ">(evenement." + (gesture ? "shown" : "value") + "());\n";
        if (before) functions += "    const " + type + " avant = flrt::event_value<" + type + ">(evenement.before());\n";
        functions += body + "}\n\n";
        if (gesture)
            lines.push_back({"{" + cppStringLiteral(row.target) + ", " + function + ", flrt::" + gesture->constant + ", " + cppStringLiteral(row.source) + "}",
                             named + " : " + gesture->said});
        else lines.push_back({"{" + cppStringLiteral(row.id) + ", " + function + "}", named});
    }

    std::string s = banner("les VI de rappel de l'IHM du projet « " + project.name + " » : ce que l'utilisateur règle dans la fenêtre appelle un VI.");
    if (usesComplex(analysis)) s += kComplexDefine;
    if (usesDicts(analysis)) s += kDictDefine;
    if (usesTasks(project)) s += kTasksDefine;
    s += face.defines;
    s += "#include \"fl_runtime.h\"\n#include \"fl_panel.h\"\n";
    for (const std::string& header : headers) s += "#include \"" + header + "\"\n";
    s += "#include \"fl_events.h\"\n";
    // Comme le source d'un VI : les types du projet, ses macros, puis les VI appelés.
    if (!analysis.types.empty()) s += "#include \"fl_types.h\"\n";
    if (face.types) s += "#include \"fl_panel_types.h\"\n";
    if (!project.macros.empty()) s += "#include \"fl_macros.h\"\n";
    for (const std::string& callee : callees) s += "#include \"" + callee + "\"\n";
    s += "\nnamespace {\n\n" + functions;
    const std::string closes = callbacks.runs ? "true" : "false";
    if (lines.empty()) {
        s += "// Aucune commande de l'IHM n'a de VI de rappel : la table n'attend que « fenêtre fermée », qui finit « Exécuter l'IHM ».\n";
        s += "// Inscrite avant main, elle l'apprend même si la fenêtre est fermée avant que le diagramme n'exécute l'IHM.\n";
        s += "flrt::Callbacks rappels({}, " + closes + ");\n";
    } else {
        const bool gestures = std::any_of(callbacks.rows.begin(), callbacks.rows.end(), [](const IhmCallback& row) { return row.event != kEventValue; });
        s += std::string("// La table des VI de rappel : une ligne par ") + (gestures ? "événement" : "commande") + ". Inscrite avant main, elle reçoit ce que fait l'utilisateur dès\n";
        s += "// que la fenêtre est ouverte ; rien n'est appelé tant que le diagramme n'exécute pas l'IHM.\n";
        std::size_t width = 0;
        for (std::size_t k = 0; k < lines.size(); ++k) width = (std::max)(width, lines[k].first.size() + (k + 1 < lines.size() ? 1 : 0));
        s += "flrt::Callbacks rappels({\n";
        for (std::size_t k = 0; k < lines.size(); ++k) {
            const std::string text = lines[k].first + (k + 1 < lines.size() ? "," : "");
            s += "    " + text + std::string(width - text.size(), ' ') + "   // " + lines[k].second + "\n";
        }
        s += "}, " + closes + ");" + (callbacks.runs ? "   // et « fenêtre fermée », qui finit « Exécuter l'IHM »" : "   // rien n'exécute l'IHM : aucun VI n'est appelé") + "\n";
    }
    s += "\n}  // namespace\n";
    return {"fl_rappels.cpp", s};
}

// fl_elements.cpp (format 54 des VI) : ce qu'un ID reçu sur un fil peut viser dans l'IHM du programme (ihmNames, view.h),
// quand l'un de ses VI a un nœud « Propriétés » ou « Méthode » dont l'élément arrive ainsi.
//
//   namespace {
//
//   const flrt::Elements elements({
//       {"Cadran1", "#Cadran1", "de l'élément « Cadran1 »", {{"max", 10.0, nullptr}, {"unit", 0.0, "V"}}, {"focus"}, {}, {}},
//       {"consigne", "v2", "de « consigne »", {{"max", 5.0, nullptr}}, {"focus"}, {}, {}},
//       {"Voie9", "", "", {}, {}, {}, {}}
//   });
//
//   }  // namespace
//
// Une ligne par nom : la cible, ce qu'on en dit, les réglages et les méthodes qu'elle a parmi ceux dont ces nœuds se servent
// — un réglage avec ce que vaut la fiche, comme pour une cible fixe : celle du premier élément qui l'a —, ce qu'« Effacer le
// graphe » et « Remettre à la valeur initiale » touchent. Puis, sans cible, ce qui porte un nom et n'a ici aucun élément : les
// variables qui changent dans la fenêtre sans qu'un élément les montre (IhmShown::bare), et les éléments du projet que cette
// IHM ne montre pas. Rien si aucun nœud n'en a besoin : le programme est celui d'avant.
static bool elementsFile(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const std::vector<std::string>& vis, const IhmShown& shown,
                         const FaceMain& face, GeneratedFile& out)
{
    std::set<std::string> keys, methods;
    bool wired = false;
    for (const std::string& vi : vis)
        forEachNode(project.vis.at(vi).diagram, [&](const Node& n) {
            if (!(n.type == kNodeIhmProp || n.type == kNodeIhmCall) || !n.props[kIhmPropWired].asBool(false)) return;
            wired = true;
            if (n.type == kNodeIhmCall) methods.insert(n.props[kIhmCallMethod].asString());
            for (const Json& item : n.props["items"].items()) {
                const std::string s = item.asString();
                keys.insert(startsWith(s, "=") ? s.substr(1) : s);
            }
        });
    if (!wired) return false;
    const auto listed = [](const std::vector<std::string>& list) {
        std::string s = "{";
        for (std::size_t k = 0; k < list.size(); ++k) s += (k ? ", " : "") + cppStringLiteral(list[k]);
        return s + "}";
    };
    std::vector<std::string> rows;
    std::set<std::string> here;
    for (const IhmName& name : ihmNames(project, root, shown)) {
        here.insert(name.name);
        std::vector<std::string> has;
        for (const std::string& id : keys) {
            IhmKey key;
            if (!ihmKey(id, key)) continue;
            const auto e = std::find_if(name.elements.begin(), name.elements.end(), [&](const IhmElement* one) { return ihmHas(one->kind, id); });
            if (e == name.elements.end()) continue;
            const Json designed = ihmDesigned(**e, key);
            const double number = key.type == Type::Bool  ? (designed.asBool(false) ? 1.0 : 0.0)
                                  : key.type == Type::I32 ? (designed.isNumber() ? static_cast<double>(std::lround(designed.asNumber())) : -1.0)
                                  : key.type == Type::F64 ? (designed.isNumber() ? designed.asNumber() : std::numeric_limits<double>::quiet_NaN())
                                                          : 0.0;
            has.push_back("{" + cppStringLiteral(id) + ", " + cppDoubleLiteral(number) + ", " + (key.type == Type::String ? cppStringLiteral(designed.asString()) : "nullptr") + "}");
        }
        std::vector<std::string> does;
        for (const std::string& id : methods) {
            IhmMethod method;
            if (ihmMethod(id, method) && std::any_of(name.elements.begin(), name.elements.end(), [&](const IhmElement* e) { return ihmDoes(*e, method); })) does.push_back(id);
        }
        const auto touched = [&](const char* method) { return listed(methods.count(method) ? ihmTouched(method, name.elements) : std::vector<std::string>()); };
        rows.push_back("{" + cppStringLiteral(name.name) + ", " + cppStringLiteral(name.slot) + ", " + cppStringLiteral(name.of) + ", {" + join(has, ", ") + "}, " + listed(does) +
                       ", " + touched("clear") + ", " + touched("reset") + "}");
    }
    for (const auto* where : {&shown.bare, &analysis.ihmNames})
        for (const std::string& name : *where)
            if (here.insert(name).second) rows.push_back("{" + cppStringLiteral(name) + ", \"\", \"\", {}, {}, {}, {}}");
    if (rows.empty()) return false;
    std::string s = banner("ce qu'un ID reçu sur un fil peut viser dans l'IHM du projet « " + project.name + " » (fl_elements.h).");
    if (usesComplex(analysis)) s += kComplexDefine;
    if (usesDicts(analysis)) s += kDictDefine;
    if (usesTasks(project)) s += kTasksDefine;
    s += face.defines;
    s += "#include \"fl_runtime.h\"\n#include \"fl_panel.h\"\n#include \"fl_elements.h\"\n\nnamespace {\n\n";
    s += "// Un nom, sa cible, ce qu'on en dit ; ses réglages et ses méthodes ; les graphes qu'il efface, les commandes qu'il remet à leur\n// valeur initiale.\n";
    s += "const flrt::Elements elements({\n";
    for (std::size_t k = 0; k < rows.size(); ++k) s += "    " + rows[k] + (k + 1 < rows.size() ? ",\n" : "\n");
    s += "});\n\n}  // namespace\n";
    out = {"fl_elements.cpp", s};
    return true;
}

bool generateProject(const Project& project, const ProjectAnalysis& analysis, GeneratedProject& out, std::string& err, const std::string& face, bool ihm, bool debug)
{
    out = GeneratedProject();
    // Le VI d'où part le programme : le VI principal, ou celui qu'on exécute seul depuis sa face-avant (0.59).
    const std::string root = face.empty() ? project.mainVi : face;
    const bool library = face.empty() && project.isLibrary();
    if (!face.empty()) {
        err = faceRefusal(project, analysis, face);
        if (!err.empty()) return false;
    } else if (library) {
        if (project.exports.empty()) {
            err = "Le projet produit une bibliothèque, et n'exporte aucun VI.";
            return false;
        }
        for (const std::string& vi : project.exports) {
            err = exportRefusal(project, analysis, vi);
            if (!err.empty()) return false;
        }
    } else if (project.mainVi.empty() || !project.vis.count(project.mainVi)) {
        err = "Le projet n'a pas de VI principal valide.";
        return false;
    }
    if (!analysis.typesOk) {
        err = "Les types du projet contiennent des erreurs : corrigez-les avant de générer le code.";
        return false;
    }
    std::vector<std::string> needed;
    if (library) {
        std::set<std::string> seen;
        for (const std::string& vi : project.exports)
            for (const std::string& callee : analysis.closure(vi))
                if (seen.insert(callee).second) needed.push_back(callee);
        out.output = project.type;
    } else {
        needed = analysis.closure(root);
    }
    // Les VI qu'un fichier libre (code/) inclut par leur en-tête, vi_Nom.h : il les appelle, le programme les contient.
    std::set<std::string> fromCode;
    for (const CodeFile& f : project.codeFiles)
        for (const std::string& header : f.viHeaders)
            for (const auto& kv : analysis.vis)
                if (kv.second.iface.funcName + ".h" == header) fromCode.insert(kv.first);
    for (const std::string& vi : fromCode)
        for (const std::string& name : analysis.closure(vi))
            if (std::find(needed.begin(), needed.end(), name) == needed.end()) needed.push_back(name);
    const auto sound = [&](const std::string& vi) {
        if (analysis.vis.at(vi).ok) return true;
        const Vi& v = project.vis.at(vi);
        err = (v.isMember() ? "Le membre « " + v.member + " » de la classe « " + v.cls + " »" : "Le VI « " + vi + " »") +
              " contient des erreurs : corrigez-les avant de générer le code.";
        return false;
    };
    for (const std::string& vi : needed)
        if (!sound(vi)) return false;

    // L'IHM du programme (0.61) : la face-avant du VI principal, dans la fenêtre du programme. Son point d'entrée est celui
    // d'un VI exécuté seul, qui ouvre lui-même sa fenêtre. Une vue web, si le projet en choisit une (view.h), passe avant
    // elle : c'est l'une ou l'autre.
    const bool view = face.empty() && !library && ihm && !project.ihmKind.empty();
    const bool window = face.empty() && !library && ihm && (view || project.vis.at(root).ihmOn());
    // Une fenêtre de bureau, si la vue en demande une : le programme la dessine lui-même, sans navigateur ni serveur.
    const bool desktop = view && viewDesktop(project.view);
    if (window) {
        const std::string refusal = faceRefusal(project, analysis, root);
        if (!refusal.empty()) {
            err = (view ? "L'IHM du programme est celle du projet, liée aux variables de son VI principal, qui ne s'y prête pas. "
                        : "L'IHM du programme est la face-avant de son VI principal, qui ne s'y prête pas. ") + refusal;
            return false;
        }
    }
    ViewLinks links;
    if (view) {
        if (!project.hasView()) {
            err = "project.json : l'IHM « " + project.ihmKind + " » n'est pas connue de cette version de l'outil.";
            return false;
        }
        links = viewLinks(project, analysis);
        if (!links.errors.empty()) {
            err = links.errors.front();
            return false;
        }
    }
    const bool faced = !face.empty() || window;
    out.exeName = face.empty() ? executableName(project) : faceFile(analysis.vis.at(root).iface);
    // Les VI de rappel de l'IHM (format 50 des VI) : ceux de la vue web, sinon ceux de la face-avant du VI d'où part le
    // programme. Ils entrent dans le programme avec les VI qu'ils appellent, après les autres. Sans IHM, aucun.
    IhmCallbacks callbacks;
    if (faced) {
        callbacks = ihmCallbacks(project, analysis, root, view ? &links : nullptr);
        if (!callbacks.errors.empty()) {
            err = (view ? std::string() : "Sur la face-avant du VI « " + root + " », ") + callbacks.errors.front().message;
            return false;
        }
        for (const IhmCallback& row : callbacks.rows) {
            for (const std::string& vi : row.vis) {
                for (const std::string& name : analysis.closure(vi)) {
                    if (std::find(needed.begin(), needed.end(), name) != needed.end()) continue;
                    if (!sound(name)) return false;
                    needed.push_back(name);
                }
            }
        }
    }
    // Ce que l'IHM lie : les variables du VI d'où part le programme, et les variables globales du projet qu'elle montre —
    // celles que la vue web nomme, ou celles posées sur la face-avant de ce VI. Tous les VI du programme lisent et écrivent
    // alors ces globales à travers elle (GlobalsPanel). Sans IHM, aucune : le code est celui d'un programme console.
    FaceMain faceMain;
    GlobalsPanel shown;
    if (faced) {
        const ViAnalysis& va = analysis.vis.at(root);
        faceMain.bound = view ? links.bound : faceBindings(project.vis.at(root), va);
        shown.bound = view ? links.globals : faceGlobals(project, analysis, root).bound;
        for (const auto& kv : shown.bound) shown.live = shown.live || !analysis.globals.at(kv.first).constant;
        faceMain.defines = panelDefines(analysis, faceMain.bound, va, shown.bound);
        faceMain.types = hasPanelTypes(analysis);
        shown.defines = faceMain.defines;
        shown.types = faceMain.types;
    }
    const GlobalsPanel* globalsPanel = shown.bound.empty() ? nullptr : &shown;
    // Ce que l'IHM montre, pour les nœuds « Propriétés » (format 47) : les éléments de la vue web si elle est dessinée,
    // sinon ceux de la face-avant du VI d'où part le programme.
    PanelProps props;
    if (faced) {
        props.shown = view ? viewShown(project, analysis, links) : faceShown(project, analysis, root);
        props.defines = faceMain.defines;
        props.types = faceMain.types;
    }
    const PanelProps* panelProps = faced ? &props : nullptr;
    // Les variables que ses VI remettent à leur valeur initiale (format 52) : la commande que l'utilisateur règle existe dans le
    // programme, que le diagramme la lise ou non.
    std::set<std::string> touched;
    if (faced)
        for (const std::string& vi : needed)
            forEachNode(project.vis.at(vi).diagram, [&](const Node& n) {
                if (n.type != kNodeIhmCall) return;
                for (const std::string& id : ihmTouched(n, props.shown, vi == root)) touched.insert(id);
            });
    // Les VI d'abord : le point d'entrée dépend de ce qu'ils emploient (SSH, 0.37). Il reste le premier fichier.
    std::vector<GeneratedFile> viFiles;
    for (const std::string& vi : needed) {
        // Exécuté seul, le VI n'est appelé par personne (un appel en rond est refusé) : sa fonction ordinaire ne sert pas.
        // Sauf pour un fichier libre qui inclut son en-tête.
        if (faced && vi == root && !fromCode.count(vi)) continue;
        for (GeneratedFile& f : generateViWith(project, analysis, vi, nullptr, globalsPanel, panelProps, debug)) viFiles.push_back(std::move(f));
    }
    // La variante du VI exécuté depuis sa face-avant (0.59), à la place de sa fonction ordinaire.
    if (faced) {
        for (const PanelItem& item : project.vis.at(root).panel)
            if (!view && !item.var.empty() && item.isGraph()) faceMain.graphed.insert(item.var);
        ViGenerator gen(project, analysis, project.vis.at(root), nullptr, globalsPanel, panelProps);
        gen.setFace(faceMain.bound, callbacks.rows, touched);
        gen.setDebug(debug);
        gen.writeBody();
        std::vector<GeneratedFile> files = gen.assembleFace(faceMain.defines, faceMain.types);
        if (debug) weaveInto(gen, files);
        for (GeneratedFile& f : files) viFiles.push_back(std::move(f));
    }
    if (view) {
        // La fenêtre d'une vue web : ses réglages sont dans le modèle de la vue, pas dans le VI.
        const Json& w = project.view.window;
        faceMain.window = true;
        faceMain.view = project.view.name;
        faceMain.app = project.name;
        faceMain.width = w["w"].asInt(0);
        faceMain.height = w["h"].asInt(0);
        faceMain.closeAtEnd = w["end"].asString() == "close";
        faceMain.start = w["start"].asString() == "fullscreen" ? 2 : w["start"].asString() == "maximized" ? 1 : 0;
        faceMain.stop = links.stop;
        faceMain.desktop = desktop;
        faceMain.images = desktop && viewDesktopImages(project.view);
    } else if (window) {
        const Vi& main = project.vis.at(root);
        faceMain.window = true;
        faceMain.app = project.name;
        faceMain.width = main.ihm["zone"]["w"].asInt(0);
        faceMain.height = main.ihm["zone"]["h"].asInt(0);
        faceMain.closeAtEnd = main.ihm["end"].asString() == "close";
        faceMain.start = main.ihm["start"].asString() == "fullscreen" ? 2 : main.ihm["start"].asString() == "maximized" ? 1 : 0;
        // La commande d'arrêt : une commande booléenne de cette face-avant — une variable du VI, ou une variable globale
        // qui y est posée —, sinon rien.
        const std::string stop = main.ihm["stop"].asString();
        const auto found = faceMain.bound.find(stop);
        const auto info = analysis.vis.at(root).vars.find(stop);
        const auto global = shown.bound.find(stop);
        if (found != faceMain.bound.end() && found->second && info != analysis.vis.at(root).vars.end() && info->second.type == Type::Bool) faceMain.stop = stop;
        else if (found == faceMain.bound.end() && global != shown.bound.end() && global->second && analysis.globals.at(stop).type == Type::Bool) faceMain.stop = stop;
        faceMain.panelJson = ihmPanel(project, analysis, root, shown.bound);
    }
    faceMain.disk = faceMain.window && ihmPicksFiles(project, analysis, root, props.shown, view);
    faceMain.frames = faceMain.window && ihmShowsPages(project, props.shown, view);
    if (faced) faceMain.popups = popupLines(project, root, view, faceMain.apart);
    for (const GeneratedFile& f : viFiles) out.ssh = out.ssh || usesSsh(f);
    if (library && out.ssh) {
        err = "Une bibliothèque ne peut pas se servir de SSH : pour donner un mot de passe à ssh, Filaire relance le programme lui-même, "
              "et celui qui appelle la bibliothèque n'est pas à lui.";
        return false;
    }
    if (library) {
        std::string defines;
        if (usesComplex(analysis)) defines += kComplexDefine;
        if (usesDicts(analysis)) defines += kDictDefine;
        if (usesTasks(project)) defines += kTasksDefine;
        out.files.push_back(librarySource(project, analysis, defines));
    } else {
        out.files.push_back(mainFile(project, analysis, root, out.ssh, faced ? &faceMain : nullptr));
    }
    out.sources.push_back(out.files.back().name);
    for (GeneratedFile& f : viFiles) {
        if (endsWith(f.name, ".cpp")) out.sources.push_back(f.name);
        out.files.push_back(std::move(f));
    }
    // La table des VI de rappel (format 50 des VI), dès que l'IHM en a, ou qu'un VI du programme l'exécute.
    if (faced && (!callbacks.rows.empty() || callbacks.runs)) {
        out.files.push_back(callbacksFile(project, analysis, callbacks, faceMain));
        out.sources.push_back(out.files.back().name);
    }
    // Ce qu'un ID reçu sur un fil peut viser (format 54), si un VI du programme en attend un.
    if (GeneratedFile elements; faced && elementsFile(project, analysis, root, needed, props.shown, faceMain, elements)) {
        out.sources.push_back(elements.name);
        out.files.push_back(std::move(elements));
    }

    if (!project.macros.empty()) out.files.push_back(generateMacros(project));
    // Les types du projet (0.38), dès qu'il en a : fl_types.h et fl_types.cpp.
    if (!analysis.types.empty()) {
        std::vector<GeneratedFile> files = generateTypes(project, analysis);
        if (debug) showTypes(analysis, files);
        for (GeneratedFile& f : files) {
            if (endsWith(f.name, ".cpp")) out.sources.push_back(f.name);
            out.files.push_back(std::move(f));
        }
    }
    if (!project.globals.empty()) {
        for (GeneratedFile& f : generateGlobalsWith(project, analysis, globalsPanel)) {
            if (endsWith(f.name, ".cpp")) out.sources.push_back(f.name);
            out.files.push_back(std::move(f));
        }
    }
    if (faced && faceMain.types) out.files.push_back(generatePanelTypes(project, analysis));
    if (window) {
        // La page de l'IHM (0.61), compilée dans le programme : celle de la face-avant, ou les fichiers de la vue web.
        GeneratedFile page;
        if (!(view ? generateViewPage(project, analysis, links, page, err) : generateIhmPage(page, err))) return false;
        out.sources.push_back(page.name);
        out.files.push_back(std::move(page));
        out.window = true;
    }

    // La bibliothèque d'exécution : fl_runtime.h, inclus partout ; fl_text.h, fl_files.h, fl_algebra.h,
    // fl_analysis.h (0.26), fl_signal.h (0.27) et fl_json.h (0.32), par les blocs de chaînes, de fichiers,
    // d'algèbre, d'analyse, de signal et de JSON qui s'en servent.
    for (const char* header :
         {"fl_runtime.h", "fl_text.h", "fl_files.h", "fl_algebra.h", "fl_analysis.h", "fl_signal.h", "fl_json.h", "fl_sync.h", "fl_bytes.h", "fl_http.h"}) {
        std::string text;
        if (!loadResource(std::string("resources/") + header, text)) {
            err = std::string("ressource interne manquante : ") + header;
            return false;
        }
        out.files.push_back({header, text});
    }
    // Les classes (0.41) : fl_object.h, que fl_types.h inclut.
    for (const TypeInfo& t : analysis.types) {
        if (!t.isClass) continue;
        std::string text;
        if (!loadResource("resources/fl_object.h", text)) {
            err = "ressource interne manquante : fl_object.h";
            return false;
        }
        out.files.push_back({"fl_object.h", text});
        break;
    }
    // Les instruments (0.30) : un fichier qui inclut fl_instrument.h ou fl_instrument_session.h (un bloc de
    // la famille, une borne ou une variable de type session, ou un nœud de code qui s'en sert) amène la
    // liaison, compilée avec le reste.
    for (const GeneratedFile& f : out.files)
        out.instruments = out.instruments || f.content.find("#include \"fl_instrument") != std::string::npos;
    if (out.instruments) {
        for (const char* name : {"fl_instrument.h", "fl_instrument_session.h", "instrument_transport.h", "instrument_transport.cpp"}) {
            std::string text;
            if (!loadResource(std::string("resources/") + name, text)) {
                err = std::string("ressource interne manquante : ") + name;
                return false;
            }
            out.files.push_back({name, text});
        }
        out.sources.push_back("instrument_transport.cpp");
    }
    // Le web (0.36). Un fichier qui inclut fl_web.h (une requête, une session) amène le client, compilé avec le
    // reste : web_transport.cpp, qui parle à WinHTTP ou charge libcurl. Un fichier qui inclut fl_serve.h (le
    // serveur HTTP) amène cet en-tête, qui inclut fl_link.h : les liaisons suivent, juste après.
    const auto includes = [&](const char* header) {
        const std::string line = std::string("#include \"") + header + "\"";
        for (const GeneratedFile& f : out.files)
            if (f.content.find(line) != std::string::npos) return true;
        return false;
    };
    const auto bring = [&](std::initializer_list<const char*> names) {
        for (const char* name : names) {
            std::string text;
            if (!loadResource(std::string("resources/") + name, text)) {
                err = std::string("ressource interne manquante : ") + name;
                return false;
            }
            out.files.push_back({name, text});
        }
        return true;
    };
    out.web = includes("fl_web.h");
    if (out.web) {
        if (!bring({"fl_web.h", "web_transport.h", "web_transport.cpp"})) return false;
        out.sources.push_back("web_transport.cpp");
    }
    if (includes("fl_serve.h") && !bring({"fl_serve.h"})) return false;
    // SSH (0.37) : fl_ssh.h, qui lance le client ssh du système par les liaisons (il inclut fl_link.h).
    if (out.ssh && !bring({"fl_ssh.h"})) return false;
    // Le système (0.48) : un fichier qui inclut fl_system.h amène system_transport.cpp, qui parle à Windows (user32,
    // advapi32), ou lit ce que les autres systèmes disent du PC.
    out.system = includes("fl_system.h");
    if (out.system) {
        if (!bring({"fl_system.h", "system_transport.h", "system_transport.cpp"})) return false;
        out.sources.push_back("system_transport.cpp");
    }
    // La vidéo (0.51) : un fichier qui inclut fl_video.h amène la caméra (video_transport.cpp : V4L2 sous Linux, Media
    // Foundation cherché à la demande sous Windows) et l'AVI (video_avi.cpp). fl_video.h inclut fl_image.h : l'image suit.
    out.video = includes("fl_video.h");
    if (out.video) {
        if (!bring({"fl_video.h", "video_transport.h", "video_transport.cpp", "video_avi.cpp"})) return false;
        out.sources.push_back("video_transport.cpp");
        out.sources.push_back("video_avi.cpp");
    }
    // L'image (0.50) : un fichier qui inclut fl_image.h amène les codecs et les traitements (image_codecs.cpp), la
    // capture de l'écran et la visionneuse (image_transport.cpp, qui parle à user32, gdi32 et shell32 sous Windows).
    out.image = includes("fl_image.h");
    if (out.image) {
        if (!bring({"fl_image.h", "image_transport.h", "image_codecs.cpp", "image_transport.cpp"})) return false;
        out.sources.push_back("image_codecs.cpp");
        out.sources.push_back("image_transport.cpp");
    }
    // Le son (0.52) : un fichier qui inclut fl_sound.h amène le WAV et les traitements (sound_codecs.cpp), le micro et la
    // sortie (sound_transport.cpp : WASAPI par COM sous Windows, ALSA chargée à la demande sous Linux).
    out.sound = includes("fl_sound.h");
    if (out.sound) {
        if (!bring({"fl_sound.h", "sound_transport.h", "sound_codecs.cpp", "sound_transport.cpp"})) return false;
        out.sources.push_back("sound_codecs.cpp");
        out.sources.push_back("sound_transport.cpp");
    }
    // Le Wi-Fi (0.53) : un fichier qui inclut fl_wifi.h amène les calculs du RSSI et la lecture des trames
    // (wifi_calc.cpp), et le système (wifi_transport.cpp : Native Wifi chargé à la demande sous Windows, nl80211 par une
    // socket netlink sous Linux). Rien de plus à lier.
    out.wifi = includes("fl_wifi.h");
    if (out.wifi) {
        if (!bring({"fl_wifi.h", "wifi_transport.h", "wifi_calc.cpp", "wifi_transport.cpp"})) return false;
        out.sources.push_back("wifi_calc.cpp");
        out.sources.push_back("wifi_transport.cpp");
    }
    // Le Bluetooth (0.54) : un fichier qui inclut fl_bluetooth.h amène la lecture des annonces et le protocole D-Bus
    // (bluetooth_calc.cpp), et le système (bluetooth_transport.cpp : l'API Bluetooth et WinRT chargés à la demande sous
    // Windows, BlueZ par le bus système D-Bus sous Linux). Rien de plus à lier ; les calculs du RSSI restent ceux du Wi-Fi.
    out.bluetooth = includes("fl_bluetooth.h");
    if (out.bluetooth) {
        if (!bring({"fl_bluetooth.h", "bluetooth_transport.h", "bluetooth_calc.cpp", "bluetooth_transport.cpp"})) return false;
        out.sources.push_back("bluetooth_calc.cpp");
        out.sources.push_back("bluetooth_transport.cpp");
    }
    // Les bibliothèques (0.49) : un fichier qui inclut l'en-tête généré d'une bibliothèque (fl_dll_<nom>.h, que ses blocs
    // demandent) amène cet en-tête, écrit d'après l'en-tête C de la bibliothèque, puis fl_dll.h et dll_transport.cpp, qui
    // chargent la DLL. Celles qu'on a trouvées pour ce système, et que la bibliothèque demande de copier, vont à côté de
    // l'exécutable.
    for (const std::shared_ptr<const DllLibrary>& lib : project.libraries) {
        if (!includes(lib->generatedHeader().c_str())) continue;
        std::string text;
        if (!generateLibraryHeader(*lib, analysis, text, err)) return false;
        out.files.push_back({lib->generatedHeader(), text});
        out.dll = true;
        if (lib->def.copy && !lib->dllFile.empty()) out.copies.push_back({lib->dllFile, fromPath(lib->dllFile.filename())});
    }
    if (out.dll) {
        if (!bring({"fl_dll.h", "dll_transport.h", "dll_transport.cpp"})) return false;
        out.sources.push_back("dll_transport.cpp");
    }
    // La face-avant (0.59) : un fichier qui inclut fl_panel.h amène le registre des commandes et des indicateurs et son serveur
    // local (panel_transport.cpp), qui écoute par les liaisons : elles suivent.
    // Les boîtes de dialogue (0.61, fl_dialog.h) s'ouvrent dans la fenêtre d'un programme à IHM : elles amènent le même
    // serveur. Et lui sait ouvrir cette fenêtre (ihm_transport.cpp).
    const bool dialogs = includes("fl_dialog.h");
    out.panel = includes("fl_panel.h");
    if (dialogs && !bring({"fl_dialog.h"})) return false;
    if (out.panel && !bring({"fl_panel.h"})) return false;
    if (includes("fl_elements.h") && !bring({"fl_elements.h"})) return false;   // un élément reçu sur un fil (format 54)
    if (desktop) {
        // La fenêtre de bureau d'une vue : desktop_transport.cpp tient le registre des commandes et des indicateurs et les
        // boîtes de dialogue (ce que panel_transport.h déclare) dans le programme même, et dessine la fenêtre avec Dear ImGui
        // sur SDL3. Ni serveur local, ni navigateur à chercher, ni liaisons : rien de panel_transport.cpp ni
        // d'ihm_transport.cpp. La compilation prend les deux bibliothèques dans le dossier « tiers » de Filaire (tiers.h).
        // panel_events.h : comme la fenêtre servie, elle annonce ce que l'utilisateur y fait (format 46 des VI).
        if (!bring({"panel_transport.h", "panel_events.h", "fl_desktop.h", "desktop_transport.h", "desktop_transport.cpp"})) return false;
        out.sources.push_back("desktop_transport.cpp");
        out.desktop.push_back("desktop_transport.cpp");
        // Ses images et son icône se décodent par les codecs de l'image (0.50), sans le reste : ni capture, ni visionneuse.
        if (faceMain.images && !out.image) {
            if (!bring({"image_transport.h", "image_codecs.cpp"})) return false;
            out.sources.push_back("image_codecs.cpp");
        }
        if (!bring({"disk_transport.h", "frame_transport.h"})) return false;   // ce qu'elle demande au disque, d'une page ; de quoi les donner : plus bas
        out.panel = false;   // aucun serveur
    } else if (out.panel || dialogs) {
        // panel_events.h : ce que l'utilisateur fait dans la fenêtre laisse un événement (format 46 des VI), que le
        // transport annonce, qu'une structure l'attende ou non.
        if (!bring({"panel_transport.h", "panel_events.h", "panel_transport.cpp", "disk_transport.h", "frame_transport.h", "ihm_transport.h", "ihm_transport.cpp"})) return false;
        out.sources.push_back("panel_transport.cpp");
        out.sources.push_back("ihm_transport.cpp");
        out.panel = true;   // son fil : -pthread
        out.links = true;
    }
    // Le disque (après la 0.62) : seul le programme dont la fenêtre fait choisir un fichier emporte de quoi le lire.
    if (faceMain.disk) {
        if (!bring({"disk_transport.cpp"})) return false;
        out.sources.push_back("disk_transport.cpp");
    }
    // Les pages des cadres web, de même : une adresse à elles, qui écoute par les liaisons — d'une fenêtre de bureau aussi, dont
    // le navigateur les ouvre.
    if (faceMain.frames) {
        if (!bring({"frame_transport.cpp"})) return false;
        out.sources.push_back("frame_transport.cpp");
        out.links = true;
    }
    // Les événements de l'IHM (format 46 des VI) : un fichier qui inclut fl_events.h — une structure d'événements — amène la
    // file d'événements (panel_events.h, tout en en-tête) et ce qu'elle sait d'une commande (panel_transport.h). Un
    // programme sans fenêtre n'amène rien de plus : ses structures apprennent, en attendant, qu'aucune fenêtre n'est là.
    // Une fenêtre de bureau les a déjà amenés, plus haut.
    out.events = includes("fl_events.h");
    if (out.events && !bring({"fl_events.h"})) return false;
    if (out.events && !out.panel && !desktop && !bring({"panel_transport.h", "panel_events.h"})) return false;
    // Le débogage : un fichier qui inclut fl_debug.h (tous ceux des VI, avec « Débogage ») amène l'arrêt et le serveur local
    // que l'éditeur interroge (debug_transport.cpp), qui écoute par les liaisons.
    out.debug = includes("fl_debug.h");
    if (out.debug) {
        if (!bring({"fl_debug.h", "debug_transport.cpp"})) return false;
        out.sources.push_back("debug_transport.cpp");
        out.links = true;
    }
    // Les liaisons (0.35), de même : un fichier qui inclut fl_link.h amène link_transport.cpp.
    for (const GeneratedFile& f : out.files) out.links = out.links || f.content.find("#include \"fl_link.h\"") != std::string::npos;
    if (out.links) {
        for (const char* name : {"fl_link.h", "link_transport.h", "link_transport.cpp"}) {
            std::string text;
            if (!loadResource(std::string("resources/") + name, text)) {
                err = std::string("ressource interne manquante : ") + name;
                return false;
            }
            out.files.push_back({name, text});
        }
        out.sources.push_back("link_transport.cpp");
    }
    if (library) {
        // Ce que la bibliothèque statique demande au programme qui la prend : les mêmes bibliothèques que l'édition de liens
        // d'un programme de Filaire (toolchain.cpp).
        std::vector<std::string> windows, other;
        if (out.instruments || out.links) windows.push_back("-lws2_32");
        if (out.web) windows.push_back("-lwinhttp");
        if (out.image) windows.push_back("-lgdi32");
        if (out.system || out.panel || out.image) windows.push_back("-luser32");
        if (out.system || out.panel) windows.push_back("-ladvapi32");
        if (out.panel || out.image) windows.push_back("-lshell32");
        if (usesTasks(project) || out.video || out.sound || out.panel || out.events || out.debug) other.push_back("-pthread");
        if (out.instruments || out.web || out.dll || out.sound || out.debug) other.push_back("-ldl");
        if (!bring({"fl_export.h"})) return false;
        out.files.push_back(libraryHeader(project, analysis, join(windows, " "), join(other, " ")));
    }
    out.files.push_back({"CMakeLists.txt", cmakeLists(project, out)});
    return true;
}

}  // namespace fl
