#include "blocks.h"

#include <algorithm>
#include <climits>
#include <cmath>
#include <cstdlib>
#include <initializer_list>
#include <mutex>
#include <set>
#include <utility>

#include "util.h"

namespace fl {

const char* numberAbbr(Base b)
{
    switch (b) {
        case Base::I8: return "I8";
        case Base::U8: return "U8";
        case Base::I16: return "I16";
        case Base::U16: return "U16";
        case Base::I32: return "I32";
        case Base::U32: return "U32";
        case Base::I64: return "I64";
        case Base::U64: return "U64";
        case Base::F32: return "SGL";
        case Base::F64: return "DBL";
        default: return "";
    }
}

const char* const kTypeNameRule =
    "un nom de type commence par une majuscule et se compose de lettres, de chiffres, d'espaces et de « _ - ' . » (60 octets au plus)";

bool isTypeName(const std::string& name)
{
    if (name.empty() || name.size() > 60 || name.front() == ' ' || name.back() == ' ') return false;
    const unsigned char first = static_cast<unsigned char>(name.front());
    if (!((first >= 'A' && first <= 'Z') || first >= 0x80)) return false;
    for (const char ch : name) {
        const unsigned char c = static_cast<unsigned char>(ch);
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c >= 0x80 || c == ' ' || c == '_' ||
                        c == '-' || c == '\'' || c == '.';
        if (!ok) return false;
    }
    return true;
}

namespace {
// La table des noms de types : un nom y garde son rang tant que l'outil tourne. Le serveur analyse des projets
// depuis plusieurs fils d'exécution : elle a son verrou.
struct TypeNames {
    std::mutex lock;
    std::vector<std::string> names;
    std::map<std::string, int> ranks;
};
TypeNames& typeNames()
{
    static TypeNames table;
    return table;
}
}  // namespace

int typeTag(const std::string& name)
{
    TypeNames& t = typeNames();
    const std::lock_guard<std::mutex> hold(t.lock);
    const auto it = t.ranks.find(name);
    if (it != t.ranks.end()) return it->second;
    t.names.push_back(name);
    const int tag = static_cast<int>(t.names.size());
    t.ranks[name] = tag;
    return tag;
}

std::string typeTagName(int tag)
{
    TypeNames& t = typeNames();
    const std::lock_guard<std::mutex> hold(t.lock);
    return tag > 0 && static_cast<std::size_t>(tag) <= t.names.size() ? t.names[static_cast<std::size_t>(tag) - 1] : std::string();
}

std::string namedTypeOf(Type t)
{
    return isNamed(t) ? typeTagName(t.tag) : std::string();
}

std::string typeIdent(const std::string& name)
{
    return cppIdent(name, "Type");
}

std::string renamedTypeText(const std::string& text, const std::string& from, const std::string& to)
{
    // Le nom est ce qui reste une fois ôtés les « [] » de la fin et, autour, « queue<…> » ou « notifier<…> ». Dans un
    // dictionnaire (0.56), celui de ses valeurs : « dict<string,Point[]> » donne « dict<string,Sommet[]> ».
    std::size_t end = text.size();
    while (end >= 2 && text.compare(end - 2, 2, "[]") == 0) end -= 2;
    std::size_t begin = 0;
    if (text.compare(0, 5, "dict<") == 0 && end == text.size() && end > 5 && text.back() == '>') {
        const std::string inner = text.substr(5, text.size() - 6);
        const std::size_t comma = inner.find(',');
        if (comma != std::string::npos)
            return "dict<" + inner.substr(0, comma + 1) + renamedTypeText(inner.substr(comma + 1), from, to) + ">";
    }
    for (const char* open : {"queue<", "notifier<"}) {
        const std::string o = open;
        if (text.compare(0, o.size(), o) != 0 || end <= o.size() || text[end - 1] != '>') continue;
        return o + renamedTypeText(text.substr(o.size(), end - 1 - o.size()), from, to) + text.substr(end - 1);
    }
    return text.compare(begin, end - begin, from) == 0 && end - begin == from.size() ? to + text.substr(end) : text;
}

namespace {
// La clé d'un dictionnaire (0.56) d'après son texte : une chaîne, un entier ; « key », la clé générique d'un bloc.
Base keyBase(const std::string& text)
{
    if (text == "key") return Base::Key;
    const Type t = parseType(text);
    return t.rank == 0 && isKeyBase(t.base) ? t.base : Base::Unknown;
}

std::string trimmed(const std::string& s)
{
    std::size_t b = 0, e = s.size();
    while (b < e && s[b] == ' ') ++b;
    while (e > b && s[e - 1] == ' ') --e;
    return s.substr(b, e - b);
}
}  // namespace

Type parseType(const std::string& s)
{
    std::string name = s;
    int rank = 0;
    while (name.size() > 2 && name.compare(name.size() - 2, 2, "[]") == 0 && rank < kMaxRank) {
        name.erase(name.size() - 2);
        ++rank;
    }
    // Une file d'attente, un notificateur (0.33) : « queue<f64[]> », « notifier<any> ». Leurs éléments sont
    // des valeurs, ou génériques, jamais des références ni des sessions ; pas de tableau de références. Ni un
    // dictionnaire (0.56).
    for (const auto& ref : {std::make_pair("queue<", Base::Queue), std::make_pair("notifier<", Base::Notifier)}) {
        const std::string open = ref.first;
        if (name.compare(0, open.size(), open) != 0 || name.size() <= open.size() || name.back() != '>') continue;
        const Type element = parseType(name.substr(open.size(), name.size() - open.size() - 1));
        const bool fits = isDictValueBase(element.base) || isGenericBase(element.base);
        return rank == 0 && fits ? Type(ref.second, element) : Type::Unknown;
    }
    // Un dictionnaire (0.56) : « dict<string,f64> », « dict<i32,Mesure[]> » ; « dict<key,any> » dans un bloc. Sa clé est une
    // chaîne ou un entier, ses valeurs d'un type de valeur, ou génériques ; ni un tableau de dictionnaires, ni un
    // dictionnaire de dictionnaires.
    if (name.compare(0, 5, "dict<") == 0 && name.size() > 6 && name.back() == '>') {
        const std::string inner = name.substr(5, name.size() - 6);
        const std::size_t comma = inner.find(',');
        if (comma == std::string::npos || rank > 0) return Type::Unknown;
        const Base k = keyBase(trimmed(inner.substr(0, comma)));
        const Type value = parseType(trimmed(inner.substr(comma + 1)));
        const bool fits = isDictValueBase(value.base) || isGenericBase(value.base);
        return k != Base::Unknown && fits ? Type::dict(k, value) : Type::Unknown;
    }
    Base base = Base::Unknown;
    if (name == "bool") base = Base::Bool;
    else if (name == "i32") base = Base::I32;
    else if (name == "f64") base = Base::F64;
    else if (name == "i8") base = Base::I8;
    else if (name == "u8") base = Base::U8;
    else if (name == "i16") base = Base::I16;
    else if (name == "u16") base = Base::U16;
    else if (name == "u32") base = Base::U32;
    else if (name == "i64") base = Base::I64;
    else if (name == "u64") base = Base::U64;
    else if (name == "f32") base = Base::F32;
    else if (name == "string") base = Base::String;
    else if (name == "c64") base = Base::Complex;
    else if (name == "mat") base = Base::Matrix;
    else if (name == "instrument_session") base = Base::Instrument;
    else if (name == "stop_token") base = Base::Stop;
    else if (name == "mutex") base = Base::Mutex;
    else if (name == "semaphore") base = Base::Semaphore;
    else if (name == "barrier") base = Base::Barrier;
    else if (name == "rwlock") base = Base::RwLock;
    else if (name == "counter") base = Base::Counter;
    else if (name == "link") base = Base::Link;
    else if (name == "listener") base = Base::Listener;
    else if (name == "udp") base = Base::Udp;
    else if (name == "web_session") base = Base::WebSession;
    else if (name == "web_server") base = Base::WebServer;
    else if (name == "web_request") base = Base::WebRequest;
    else if (name == "ssh") base = Base::Ssh;
    else if (name == "window") base = Base::Window;
    else if (name == "image") base = Base::Image;
    else if (name == "camera") base = Base::Camera;
    else if (name == "video") base = Base::Video;
    else if (name == "ble") base = Base::Ble;
    else if (name == "sound") base = Base::Sound;
    else if (name == "num") base = Base::Num;
    else if (name == "any") base = Base::Any;
    else if (name == "key") base = Base::Key;   // la clé générique des blocs de la famille Dictionnaire (0.56)
    // Une matrice ne forme pas de tableau (0.19), ni une session d'instrument (0.30) : « mat[] » n'est
    // pas un type.
    if (isUnarrayable(base) && rank > 0) return Type::Unknown;
    // Un type nommé du projet (0.38) : un cluster. Que le projet ait un type de ce nom, l'analyse le dit ; si
    // c'est une énumération (0.39), elle le dit aussi (Analyzer::typeOf).
    if (base == Base::Unknown && isTypeName(name)) return Type::cluster(typeTag(name), rank);
    return base == Base::Unknown ? Type::Unknown : Type(base, rank);
}

std::string typeId(Type t)
{
    std::string s;
    switch (t.base) {
        case Base::Bool: s = "bool"; break;
        case Base::I32: s = "i32"; break;
        case Base::F64: s = "f64"; break;
        case Base::I8: s = "i8"; break;
        case Base::U8: s = "u8"; break;
        case Base::I16: s = "i16"; break;
        case Base::U16: s = "u16"; break;
        case Base::U32: s = "u32"; break;
        case Base::I64: s = "i64"; break;
        case Base::U64: s = "u64"; break;
        case Base::F32: s = "f32"; break;
        case Base::String: s = "string"; break;
        case Base::Complex: s = "c64"; break;
        case Base::Matrix: s = "mat"; break;
        case Base::Instrument: s = "instrument_session"; break;
        case Base::Queue: return "queue<" + typeId(t.itemType()) + ">";
        case Base::Notifier: return "notifier<" + typeId(t.itemType()) + ">";
        // Un dictionnaire (0.56) : « dict<string,f64> ». Sa clé générique, dans un bloc : « key ».
        case Base::Dict: {
            if (t.rank > 0) return "unknown";
            return "dict<" + (t.key == Base::Key ? std::string("key") : typeId(Type(t.key))) + "," + typeId(t.itemType()) + ">";
        }
        case Base::Key: s = "key"; break;
        case Base::Stop: s = "stop_token"; break;
        case Base::Mutex: s = "mutex"; break;
        case Base::Semaphore: s = "semaphore"; break;
        case Base::Barrier: s = "barrier"; break;
        case Base::RwLock: s = "rwlock"; break;
        case Base::Counter: s = "counter"; break;
        case Base::Link: s = "link"; break;
        case Base::Listener: s = "listener"; break;
        case Base::Udp: s = "udp"; break;
        case Base::WebSession: s = "web_session"; break;
        case Base::WebServer: s = "web_server"; break;
        case Base::WebRequest: s = "web_request"; break;
        case Base::Ssh: s = "ssh"; break;
        case Base::Window: s = "window"; break;
        case Base::Image: s = "image"; break;
        case Base::Camera: s = "camera"; break;
        case Base::Video: s = "video"; break;
        case Base::Ble: s = "ble"; break;
        case Base::Sound: s = "sound"; break;
        case Base::Num: s = "num"; break;
        case Base::Any: s = "any"; break;
        case Base::Cluster:
        case Base::Enum:
        case Base::Object: s = typeTagName(t.tag); break;
        case Base::Unknown: return "unknown";
    }
    for (int k = 0; k < t.rank; ++k) s += "[]";
    return s;
}

namespace {
// Des éléments de ce type, au pluriel : « de flottants (DBL) », « d'entiers (I32) », « de tableaux de
// chaînes ». Pour les éléments d'une file d'attente ou d'un notificateur (0.33).
std::string itemsLabel(Type t)
{
    if (t.rank > 0) {
        const std::string kind = t.rank == 1 ? "tableaux" : "tableaux à " + std::to_string(t.rank) + " dimensions";
        return "de " + kind + " " + itemsLabel(t.withRank(0));
    }
    if (isIntegerBase(t.base)) return std::string("d'entiers (") + numberAbbr(t.base) + ")";
    if (isFloatBase(t.base)) return std::string("de flottants (") + numberAbbr(t.base) + ")";
    switch (t.base) {
        case Base::Cluster: return "de clusters « " + typeTagName(t.tag) + " »";
        case Base::Enum: return "d'énumérations « " + typeTagName(t.tag) + " »";
        case Base::Bool: return "de booléens";
        case Base::String: return "de chaînes";
        case Base::Complex: return "de complexes (CDB)";
        case Base::Matrix: return "de matrices (DBL)";
        case Base::Image: return "d'images";
        case Base::Sound: return "de sons";
        case Base::Num: return "de nombres";
        default: break;
    }
    return "de valeurs";
}
}  // namespace

std::string referenceNoun(Base b)
{
    switch (b) {
        case Base::Queue: return "file d'attente";
        case Base::Notifier: return "notificateur";
        case Base::Stop: return "jeton d'arrêt";
        case Base::Mutex: return "verrou";
        case Base::Semaphore: return "sémaphore";
        case Base::Barrier: return "barrière";
        case Base::RwLock: return "verrou lecteurs-écrivain";
        case Base::Counter: return "compteur";
        case Base::Link: return "liaison";
        case Base::Listener: return "écoute";
        case Base::Udp: return "socket UDP";
        case Base::WebSession: return "session web";
        case Base::WebServer: return "serveur HTTP";
        case Base::WebRequest: return "requête reçue";
        case Base::Ssh: return "connexion SSH";
        case Base::Window: return "fenêtre";
        case Base::Camera: return "caméra";
        case Base::Video: return "vidéo";
        case Base::Ble: return "appareil BLE";
        default: return "référence";
    }
}

bool referenceFeminine(Base b)
{
    return b == Base::Queue || b == Base::Barrier || b == Base::Link || b == Base::Listener || b == Base::WebSession || b == Base::WebRequest ||
           b == Base::Ssh || b == Base::Window || isVideoBase(b) || !isReference(Type(b));
}

std::string referenceName(Base b, bool capital)
{
    return std::string(referenceFeminine(b) ? (capital ? "Une " : "une ") : (capital ? "Un " : "un ")) + referenceNoun(b);
}

std::string ofReference(Base b)
{
    const std::string noun = referenceNoun(b);
    const bool vowel = !noun.empty() && (std::string("aeiouAEIOU").find(noun[0]) != std::string::npos || noun.compare(0, 2, "\xc3\xa9") == 0);
    return (vowel ? "d'" : "de ") + noun;
}

std::string typeLabel(Type t)
{
    if (t.base == Base::Queue) return "file d'attente " + itemsLabel(t.itemType());
    if (t.base == Base::Notifier) return "notificateur " + itemsLabel(t.itemType());
    // Un dictionnaire (0.56) : « dictionnaire chaîne → flottant (DBL) ».
    if (t.base == Base::Dict) {
        if (t.rank > 0) return "tableau de dictionnaires";
        return "dictionnaire " + (t.key == Base::Key ? std::string("clé") : typeLabel(Type(t.key))) + " → " + typeLabel(t.itemType());
    }
    if (t.rank == 0) {
        if (isIntegerBase(t.base)) return std::string("entier (") + numberAbbr(t.base) + ")";
        if (isFloatBase(t.base)) return std::string("flottant (") + numberAbbr(t.base) + ")";
        switch (t.base) {
            case Base::Bool: return "booléen";
            case Base::String: return "chaîne";
            case Base::Complex: return "complexe (CDB)";
            case Base::Matrix: return "matrice (DBL)";
            case Base::Instrument: return "session d'instrument";
            case Base::Stop: return "jeton d'arrêt";
            case Base::Mutex: return "verrou";
            case Base::Semaphore: return "sémaphore";
            case Base::Barrier: return "barrière";
            case Base::RwLock: return "verrou lecteurs-écrivain";
            case Base::Counter: return "compteur";
            case Base::Link: return "liaison";
            case Base::Listener: return "écoute";
            case Base::Udp: return "socket UDP";
            case Base::WebSession: return "session web";
            case Base::WebServer: return "serveur HTTP";
            case Base::WebRequest: return "requête reçue";
            case Base::Ssh: return "connexion SSH";
            case Base::Window: return "fenêtre";
            case Base::Image: return "image";
            case Base::Camera: return "caméra";
            case Base::Video: return "vidéo";
            case Base::Ble: return "appareil BLE";
            case Base::Sound: return "son";
            case Base::Num: return "numérique";
            case Base::Any: return "quelconque";
            case Base::Key: return "clé";
            case Base::Cluster: return "cluster « " + typeTagName(t.tag) + " »";
            case Base::Enum: return "énumération « " + typeTagName(t.tag) + " »";
            case Base::Object: return "objet « " + typeTagName(t.tag) + " »";
            default: break;
        }
        return "indéterminé";
    }
    std::string s = t.rank == 1 ? "tableau" : "tableau à " + std::to_string(t.rank) + " dimensions";
    if (isIntegerBase(t.base)) return s + " d'entiers (" + numberAbbr(t.base) + ")";
    if (isFloatBase(t.base)) return s + " de flottants (" + numberAbbr(t.base) + ")";
    switch (t.base) {
        case Base::Bool: return s + " de booléens";
        case Base::String: return s + " de chaînes";
        case Base::Complex: return s + " de complexes (CDB)";
        case Base::Matrix: return s + " de matrices";
        case Base::Image: return s + " d'images";
        case Base::Sound: return s + " de sons";
        case Base::Num: return s + " de nombres";
        case Base::Key: return s + " de clés";
        case Base::Cluster: return s + " de clusters « " + typeTagName(t.tag) + " »";
        case Base::Enum: return s + " d'énumérations « " + typeTagName(t.tag) + " »";
        default: break;
    }
    return s;
}

namespace {
thread_local Type gParamBound = Type::Unknown;   // le type que lie le paramètre en place (0.55) ; Unknown : aucun
thread_local const char* gParamName = "T";
}  // namespace

TypeParamScope::TypeParamScope(Type bound, const char* name) : previous_(gParamBound), previousName_(gParamName)
{
    gParamBound = bound;
    gParamName = name;
}

TypeParamScope::~TypeParamScope()
{
    gParamBound = previous_;
    gParamName = previousName_;
}

std::string cppType(Type t)
{
    // Dans le corps du modèle d'un VI générique (0.55) : T, ou un tableau de T.
    if (gParamBound.base != Base::Unknown) {
        if (t == gParamBound) return gParamName;
        if (t.rank > gParamBound.rank && !hasItem(t) && t.withRank(gParamBound.rank) == gParamBound) {
            std::string s = gParamName;
            for (int k = gParamBound.rank; k < t.rank; ++k) s = "std::vector<" + s + ">";
            return s;
        }
    }
    std::string s = "void";
    switch (t.base) {
        case Base::Bool: s = "bool"; break;
        case Base::I32: s = "int32_t"; break;
        case Base::F64: s = "double"; break;
        case Base::I8: s = "int8_t"; break;     // 0.39 : les entiers de <cstdint>, sous leur nom global comme int32_t
        case Base::U8: s = "uint8_t"; break;
        case Base::I16: s = "int16_t"; break;
        case Base::U16: s = "uint16_t"; break;
        case Base::U32: s = "uint32_t"; break;
        case Base::I64: s = "int64_t"; break;
        case Base::U64: s = "uint64_t"; break;
        case Base::F32: s = "float"; break;
        case Base::String: s = "std::string"; break;
        case Base::Complex: s = "flrt::Complex"; break;   // std::complex<double> (fl_runtime.h, 0.18)
        case Base::Matrix: s = "flrt::Matrix"; break;     // fl_algebra.h (0.19)
        case Base::Instrument: s = "flrt::InstrumentSession"; break;   // fl_instrument_session.h (0.30)
        case Base::Queue: return "flrt::Queue<" + cppType(t.itemType()) + ">";         // fl_sync.h (0.33)
        case Base::Notifier: return "flrt::Notifier<" + cppType(t.itemType()) + ">";   // fl_sync.h (0.33)
        // Un dictionnaire (0.56) : la std::map de la bibliothèque standard, rangée par clé.
        case Base::Dict: return "std::map<" + cppType(Type(t.key)) + ", " + cppType(t.itemType()) + ">";
        case Base::Stop: s = "flrt::StopToken"; break;                                 // fl_runtime.h (0.33)
        case Base::Mutex: s = "flrt::Mutex"; break;                                    // fl_sync.h (0.33)
        case Base::Semaphore: s = "flrt::Semaphore"; break;
        case Base::Barrier: s = "flrt::Barrier"; break;
        case Base::RwLock: s = "flrt::RwLock"; break;       // fl_sync.h (0.34)
        case Base::Counter: s = "flrt::Counter"; break;
        case Base::Link: s = "flrt::Link"; break;           // fl_link.h (0.35)
        case Base::Listener: s = "flrt::Listener"; break;
        case Base::Udp: s = "flrt::Udp"; break;
        case Base::WebSession: s = "flrt::WebSession"; break;   // fl_web.h (0.36)
        case Base::WebServer: s = "flrt::WebServer"; break;     // fl_serve.h (0.36)
        case Base::WebRequest: s = "flrt::WebRequest"; break;
        case Base::Ssh: s = "flrt::Ssh"; break;                 // fl_link.h (0.37)
        case Base::Window: s = "flrt::Window"; break;           // fl_system.h (0.48)
        case Base::Image: s = "flrt::Image"; break;             // fl_image.h (0.50)
        case Base::Camera: s = "flrt::Camera"; break;           // fl_video.h (0.51)
        case Base::Video: s = "flrt::Video"; break;
        case Base::Ble: s = "flrt::BleDevice"; break;           // fl_bluetooth.h (0.58)
        case Base::Sound: s = "flrt::Sound"; break;             // fl_sound.h (0.52)
        case Base::Cluster:                                                      // fl_types.h, généré (0.38)
        case Base::Enum: s = "flt::" + typeIdent(typeTagName(t.tag)); break;      // un enum class du même fichier (0.39)
        case Base::Object: return "flrt::Ref<flt::" + typeIdent(typeTagName(t.tag)) + ">";   // fl_object.h (0.41)
        default: break;
    }
    for (int k = 0; k < t.rank; ++k) s = "std::vector<" + s + ">";
    return s;
}

namespace {
bool numericBase(Type t)
{
    return isRealBase(t.base);
}

// Le type commun de deux nombres réels (0.39), voir unify.
Base commonReal(Base a, Base b)
{
    if (a == b) return a;
    if (a == Base::F64 || b == Base::F64) return Base::F64;
    if (a == Base::F32 || b == Base::F32) return Base::F32;
    const bool sa = isSignedBase(a), sb = isSignedBase(b);
    if (sa == sb) return bitsOf(a) >= bitsOf(b) ? a : b;
    const Base s = sa ? a : b, u = sa ? b : a;
    if (bitsOf(s) > bitsOf(u)) return s;
    switch (bitsOf(u)) {
        case 8: return Base::I16;
        case 16: return Base::I32;
        case 32: return Base::I64;
        default: return Base::U64;   // pas de signé plus large que 64 bits : le non signé l'emporte, comme en C
    }
}
}  // namespace

Type unify(Type a, Type b)
{
    if (a == b) return a;
    if (a.rank == b.rank && numericBase(a) && numericBase(b)) return Type(commonReal(a.base, b.base), a.rank);
    // Un complexe et un réel : un complexe (0.17).
    const bool ca = a.base == Base::Complex, cb = b.base == Base::Complex;
    if (a.rank == b.rank && (ca || numericBase(a)) && (cb || numericBase(b))) return Type(Base::Complex, a.rank);
    // Une matrice et un tableau à deux dimensions de nombres : une matrice (0.19).
    if ((a == Type::Matrix && isTable(b)) || (isTable(a) && b == Type::Matrix)) return Type::Matrix;
    return Type::Unknown;
}

bool convertible(Type from, Type to)
{
    if (from == to) return true;
    if (to == Type::Matrix) return isTable(from);
    if (from == Type::Matrix) return to == Type(Base::F64, 2);
    if (from.rank != to.rank) return false;
    // Une énumération (0.39) devient un nombre réel : sa valeur.
    if (from.base == Base::Enum) return numericBase(to);
    return numericBase(from) && (numericBase(to) || to.base == Base::Complex);
}

bool isValueOf(Type t, const Json& v)
{
    if (t.rank != 0) return false;
    if (t.base == Base::String) return v.isString();
    if (isIntegerBase(t.base)) {
        unsigned long long bits = 0;
        return integerBits(t.base, v, bits);
    }
    if (!v.isNumber()) return false;
    return isFloatBase(t.base) || t.base == Base::Num;
}

bool integerBits(Base b, const Json& v, unsigned long long& bits)
{
    if (!isIntegerBase(b)) return false;
    const int width = bitsOf(b);
    bool negative = false;
    unsigned long long magnitude = 0;
    if (v.isNumber()) {
        // Au-delà de 2^53, un nombre JSON n'est plus exact : un entier de 64 bits s'écrit alors en chaîne.
        const double x = v.asNumber();
        if (!(x == std::floor(x)) || std::fabs(x) > 9007199254740992.0) return false;
        negative = x < 0;
        magnitude = static_cast<unsigned long long>(std::fabs(x));
    } else if (v.isString() && width == 64) {
        const std::string s = v.asString();
        std::size_t k = 0;
        if (k < s.size() && s[k] == '-') {
            negative = true;
            ++k;
        }
        if (k == s.size()) return false;
        for (; k < s.size(); ++k) {
            if (s[k] < '0' || s[k] > '9') return false;
            const unsigned long long digit = static_cast<unsigned long long>(s[k] - '0');
            if (magnitude > (ULLONG_MAX - digit) / 10) return false;
            magnitude = magnitude * 10 + digit;
        }
    } else {
        return false;
    }
    if (isSignedBase(b)) {
        const unsigned long long top = (1ULL << (width - 1)) - 1;   // la plus grande valeur positive
        if (magnitude > (negative ? top + 1 : top)) return false;
        bits = negative ? ~magnitude + 1 : magnitude;   // complément à deux, étendu à 64 bits
    } else {
        if (negative && magnitude != 0) return false;
        if (width < 64 && magnitude > (1ULL << width) - 1) return false;
        bits = magnitude;
    }
    return true;
}

bool dictKeyBits(Base k, const std::string& text, unsigned long long& bits)
{
    if (!isIntegerBase(k) || text.empty()) return false;
    const std::size_t first = text[0] == '-' ? 1 : 0;
    if (first == text.size() || text.size() > 21) return false;
    for (std::size_t i = first; i < text.size(); ++i)
        if (text[i] < '0' || text[i] > '9') return false;
    // Un entier de 64 bits se lit de son texte (au-delà de 2^53, un nombre JSON ne le porterait pas) ; un autre, de son nombre.
    if (bitsOf(k) == 64) return integerBits(k, Json(text), bits);
    if (text.size() - first > 12) return false;
    return integerBits(k, Json(std::strtod(text.c_str(), nullptr)), bits);
}

std::string dictEntriesFault(Type t, const Json& v, const std::string& what)
{
    // Vide, il n'y a rien à vérifier : un dictionnaire de n'importe quelles valeurs part vide.
    if (v.isNull() || (v.isObject() && v.members().empty())) return std::string();
    std::string head = what;
    if (!head.empty() && head[0] >= 'a' && head[0] <= 'z') head[0] = static_cast<char>(head[0] - 'a' + 'A');
    if (!isConstantDict(t)) return head + " n'a pas d'entrées à écrire : un " + typeLabel(t) + " part vide.";
    if (!v.isObject()) return head + " n'est pas un dictionnaire (" + v.dumpInline() + ").";
    const Type value = t.itemType();
    std::set<unsigned long long> seen;
    for (const auto& m : v.members()) {
        if (isIntegerBase(t.key)) {
            unsigned long long bits = 0;
            if (!dictKeyBits(t.key, m.first, bits)) return head + " a une clé qui n'est pas un " + typeLabel(Type(t.key)) + " : « " + m.first + " ».";
            if (!seen.insert(bits).second) return head + " a deux fois la clé " + integerText(t.key, bits) + ".";
        }
        const Json& x = m.second;
        const bool fits = value.base == Base::Bool ? x.isBool() : value.base == Base::String ? x.isString() : isValueOf(value, x);
        if (!fits)
            return head + " donne à la clé « " + m.first + " » la valeur " + x.dumpInline() + ", qui n'est pas celle d'un " + typeLabel(value) + ".";
    }
    return std::string();
}

std::string integerText(Base b, unsigned long long bits)
{
    return isSignedBase(b) ? std::to_string(static_cast<long long>(bits)) : std::to_string(bits);
}

Json integerJson(Base b, unsigned long long bits)
{
    const unsigned long long exact = 9007199254740992ULL;   // 2^53
    if (isSignedBase(b)) {
        const long long s = static_cast<long long>(bits);
        if (s >= -static_cast<long long>(exact) && s <= static_cast<long long>(exact)) return Json(static_cast<double>(s));
        return Json(std::to_string(s));
    }
    if (bits <= exact) return Json(static_cast<double>(bits));
    return Json(std::to_string(bits));
}

const PinDef* BlockDef::input(const std::string& pinId) const
{
    for (const PinDef& p : inputs)
        if (p.id == pinId) return &p;
    return nullptr;
}

const PinDef* BlockDef::output(const std::string& pinId) const
{
    for (const PinDef& p : outputs)
        if (p.id == pinId) return &p;
    return nullptr;
}

const ParamDef* BlockDef::param(const std::string& paramId) const
{
    for (const ParamDef& p : params)
        if (p.id == paramId) return &p;
    return nullptr;
}

const char* const kPropRepeat = "repeat";

std::string repeatedPinId(const std::string& id, int k)
{
    return k <= 1 ? id : id + std::to_string(k);
}

std::string repeatedPinName(const std::string& name, int k)
{
    if (k <= 1) return name;
    std::size_t digits = name.size();
    while (digits > 0 && name[digits - 1] >= '0' && name[digits - 1] <= '9') --digits;
    if (digits != name.size() && name.size() - digits <= 6)
        return name.substr(0, digits) + std::to_string(std::stoi(name.substr(digits)) + k - 1);
    // Un nom d'une seule lettre reçoit son rang sans espace (« y2 ») ; un mot, après une espace (« valeur 2 »).
    std::size_t letters = 0;
    for (const char c : name)
        if ((static_cast<unsigned char>(c) & 0xC0) != 0x80) ++letters;     // un octet de suite UTF-8 ne compte pas
    return name + (letters == 1 ? "" : " ") + std::to_string(k);
}

std::size_t BlockDef::fixedInputs() const
{
    std::size_t n = inputs.size();
    while (n > 0 && inputs[n - 1].repeats) --n;
    return n;
}

const PinDef* BlockDef::repeated() const
{
    const std::size_t first = fixedInputs();
    return first < inputs.size() ? &inputs[first] : nullptr;
}

bool BlockDef::repeatsOutputs() const
{
    for (const PinDef& p : outputs)
        if (p.repeats) return true;
    return false;
}

int BlockDef::repeatCount(const Json& props) const
{
    const PinDef* pin = repeated();
    if (!pin) return 1;
    if (!props.has(kPropRepeat) || !props[kPropRepeat].isNumber()) return pin->repeatDefault;
    const double asked = props[kPropRepeat].asNumber();
    if (!(asked >= 1)) return 1;                       // y compris « pas un nombre »
    return asked > pin->repeatMax ? pin->repeatMax : static_cast<int>(asked);
}

namespace {
// Le k-ième exemplaire d'une broche du groupe.
PinDef copyOf(const PinDef& pin, int k)
{
    PinDef copy = pin;
    copy.id = repeatedPinId(pin.id, k);
    copy.name = repeatedPinName(pin.name, k);
    copy.origin = pin.id;
    copy.copy = k;
    return copy;
}
}  // namespace

std::vector<PinDef> BlockDef::inputsFor(const Json& props) const
{
    const std::size_t first = fixedInputs();
    std::vector<PinDef> out(inputs.begin(), inputs.begin() + static_cast<std::ptrdiff_t>(first));
    for (PinDef& p : out)
        if (p.edit && props.has(p.id) && isWrittenValue(p.type, props[p.id])) p.def = props[p.id];
    if (first == inputs.size()) return out;
    const int count = repeatCount(props);
    for (int k = 1; k <= count; ++k)
        for (std::size_t i = first; i < inputs.size(); ++i) out.push_back(copyOf(inputs[i], k));
    return out;
}

std::vector<PinDef> BlockDef::outputsFor(const Json& props) const
{
    if (!repeatsOutputs()) return outputs;
    std::vector<PinDef> out;
    for (const PinDef& p : outputs)
        if (!p.repeats) out.push_back(p);
    const int count = repeatCount(props);
    for (int k = 1; k <= count; ++k)
        for (const PinDef& p : outputs)
            if (p.repeats) out.push_back(copyOf(p, k));
    return out;
}

bool expandTemplate(const std::string& tpl, const std::function<bool(const std::string&, std::string&)>& resolve,
                    std::string& out, std::string& unknown)
{
    out.clear();
    std::size_t i = 0;
    while (i < tpl.size()) {
        const char c = tpl[i];
        if (c != '$') {
            out.push_back(c);
            ++i;
            continue;
        }
        if (i + 1 < tpl.size() && tpl[i + 1] == '$') {
            out.push_back('$');
            i += 2;
            continue;
        }
        const bool list = i + 1 < tpl.size() && tpl[i + 1] == '*';
        if (list) ++i;      // « $*nom » : le nom se lit après l'étoile
        std::size_t j = i + 1;
        while (j < tpl.size()) {
            const char d = tpl[j];
            const bool alpha = (d >= 'A' && d <= 'Z') || (d >= 'a' && d <= 'z') || d == '_';
            const bool digit = d >= '0' && d <= '9';
            if (alpha || (digit && j > i + 1)) ++j;
            else break;
        }
        if (j == i + 1) {   // « $ » isolé, ou « $* » que rien ne suit
            out.push_back('$');
            if (list) out.push_back('*');
            ++i;
            continue;
        }
        const std::string name = tpl.substr(i + 1, j - i - 1);
        std::string value;
        if (!resolve(list ? "*" + name : name, value)) {
            unknown = list ? "*" + name : name;
            return false;
        }
        if (list) {
            // Séparateur entre accolades, juste après le nom ; à défaut, une virgule.
            std::string separator = ", ";
            if (j < tpl.size() && tpl[j] == '{') {
                const std::size_t close = tpl.find('}', j);
                if (close != std::string::npos) {
                    separator = tpl.substr(j + 1, close - j - 1);
                    j = close + 1;
                }
            }
            for (const char ch : value) {
                if (ch == kListSeparator) out += separator;
                else out.push_back(ch);
            }
        } else {
            out += value;
        }
        i = j;
    }
    return true;
}

bool isWritten(Type t)
{
    return isConcrete(t) && t.rank <= 1 && !hasItem(t) && !isDict(t) && (isRealBase(t.base) || t.base == Base::Bool || t.base == Base::String);
}

bool isWrittenValue(Type t, const Json& v)
{
    if (!isWritten(t)) return false;
    if (t.rank == 1) return v.isArray() && std::all_of(v.items().begin(), v.items().end(), [&](const Json& e) { return isWrittenValue(t.element(), e); });
    return t.base == Base::Bool ? v.isBool() : isValueOf(t, v);
}

bool isPathKind(const std::string& kind)
{
    return kind == "open" || kind == "save" || kind == "folder" || kind == "any";
}

std::string mergePathKinds(const std::string& a, const std::string& b)
{
    if (a.empty() || a == b) return b;
    if (b.empty()) return a;
    if (a == "folder" || b == "folder" || a == "any" || b == "any") return "any";
    return "save";   // un fichier à lire ici, à écrire là
}

bool isFileFilter(const std::string& text)
{
    const std::size_t bar = text.find('|');
    if (bar == std::string::npos || text.find('|', bar + 1) != std::string::npos) return false;
    if (trim(text.substr(0, bar)).empty()) return false;
    const std::vector<std::string> patterns = split(text.substr(bar + 1), ';');
    if (patterns.empty()) return false;
    for (const std::string& pattern : patterns)
        if (pattern.empty() || trim(pattern) != pattern) return false;
    return true;
}

namespace {

bool validIdChars(const std::string& s)
{
    if (s.empty()) return false;
    for (const char c : s) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
        if (!ok) return false;
    }
    return !(s[0] >= '0' && s[0] <= '9');
}

// Ce qu'attend un « when » : { un réglage : [ses valeurs] }, ou { un réglage, une entrée : true } — autre chose que ce qu'ils valent
// d'office —, false pour le contraire. Rend ce qui ne va pas.
std::string readConditions(const BlockDef& b, const Json& when, std::vector<LineCondition>& out)
{
    for (const auto& member : when.members()) {
        LineCondition condition;
        condition.id = member.first;
        const bool said = member.second.isBool();
        if (!b.param(condition.id) && !(said && b.input(condition.id) && !b.input(condition.id)->repeats))
            return "« when » : « " + condition.id + " » n'est pas un réglage du bloc" + (said ? ", ni une entrée qui ne se répète pas" : "");
        if (!said && (!member.second.isArray() || member.second.size() == 0))
            return "« when » attend la liste des valeurs de « " + condition.id + " », ou true";
        condition.absent = said && !member.second.asBool();
        if (!said) condition.values = member.second.items();
        out.push_back(std::move(condition));
    }
    return std::string();
}

// Lit une liste de broches ; renvoie un message d'erreur ou une chaîne vide.
std::string readPins(const Json& arr, bool isInput, std::vector<PinDef>& out, std::set<std::string>& names, bool named = false)
{
    for (const Json& j : arr.items()) {
        PinDef p;
        p.id = j["id"].asString();
        p.name = j["name"].asString(p.id);
        p.type = parseType(j["type"].asString());
        {
            // « int », « int[] » (0.39) : un entier de n'importe quel type, la broche générique « num » restreinte aux entiers.
            std::string base = j["type"].asString();
            int rank = 0;
            while (base.size() > 2 && base.compare(base.size() - 2, 2, "[]") == 0 && rank < kMaxRank) {
                base.erase(base.size() - 2);
                ++rank;
            }
            if (base == "int") {
                p.type = Type(Base::Num, rank);
                p.integer = true;
            }
        }
        if (!validIdChars(p.id)) return "identifiant de broche invalide « " + p.id + " »";
        if (p.id == "T") return "« T » est réservé au type générique";
        // « K » (0.56) : la clé d'un dictionnaire, dans un gabarit ; une broche de ce nom la cache, et la clé ne s'y écrit plus.
        if (p.id == "K" && hasKeyVar(p.type)) return "« K » est réservé à la clé d'un dictionnaire";
        // Un type nommé du projet (0.38) n'entre pas dans la définition d'un bloc : il n'existe que dans un projet. Sauf pour
        // les blocs d'une bibliothèque du projet (0.49, « named ») : ses struct et ses enum sont des types du projet.
        if (p.type == Type::Unknown || (isNamed(p.type) && !named))
            return "type inconnu « " + j["type"].asString() + " » pour la broche « " + p.id + " »";
        // Une énumération de la bibliothèque (« enum » : true) : parseType ne sait d'un nom que d'un cluster.
        if (named && p.type.base == Base::Cluster && j["enum"].asBool(false)) p.type.base = Base::Enum;
        if (!names.insert(p.id).second) return "identifiant « " + p.id + " » utilisé deux fois";
        if (isInput && j.has("default")) {
            p.hasDefault = true;
            p.def = j["default"];
        }
        // Une référence facultative (0.36) : sans fil, elle part non créée.
        if (j.has("optional")) {
            if (!j["optional"].isBool()) return "« optional » vaut true ou false (broche « " + p.id + " »)";
            if (j["optional"].asBool()) {
                const bool image = p.type == Type(Base::Image);   // vide, tant que rien n'y est câblé
                if (!isInput || !(isReference(p.type) || image) || hasItem(p.type))
                    return "« optional » ne vaut que pour une entrée qui est une référence, ou une image (« " + p.id + " »)";
                p.hasDefault = true;
            }
        }
        // Une valeur qui s'écrit aussi dans la fiche du bloc.
        if (j.has("edit")) {
            if (!j["edit"].isBool()) return "« edit » vaut true ou false (broche « " + p.id + " »)";
            p.edit = j["edit"].asBool();
            if (p.edit && (!isInput || !j.has("default") || !isWritten(p.type) || !(p.def.isNull() || isWrittenValue(p.type, p.def)) || j.has("repeat")))
                return "« edit » ne vaut que pour une entrée qui a une valeur d'office (« default ») — un nombre, un booléen, une chaîne, un tableau de l'un d'eux, ou null "
                       "pour aucune —, hors d'un groupe répété (« " + p.id + " »)";
        }
        if (j.has("expr")) {
            if (isInput) return "« expr » ne vaut que pour une sortie (« " + p.id + " »)";
            p.expr = j["expr"].asString();
            if (p.expr.empty()) return "« expr » attend l'expression de la sortie (« " + p.id + " »)";
        }
        if (j.has("own")) {
            if (!j["own"].isBool()) return "« own » vaut true ou false (broche « " + p.id + " »)";
            p.own = j["own"].asBool();
            if (p.own && (!isInput || !isGeneric(p.type)))
                return "« own » ne vaut que pour une entrée générique, « any », « num » ou « int » (broche « " + p.id + " »)";
        }
        if (j.has("values")) {
            if (!isInput) return "« values » ne vaut que pour une entrée (« " + p.id + " »)";
            const Json& values = j["values"];
            if (!values.isArray() || values.size() == 0) return "« values » attend une liste de valeurs (broche « " + p.id + " »)";
            for (const Json& v : values.items()) {
                if (!isValueOf(p.type, v))
                    return "« values » : " + v.dumpInline() + " n'est pas une valeur de la broche « " + p.id + " » (" + typeLabel(p.type) + ")";
                const bool seen = std::any_of(p.values.begin(), p.values.end(), [&](const Json& w) { return w.dumpInline() == v.dumpInline(); });
                if (!seen) p.values.push_back(v);
            }
        }
        if (j.has("path")) {
            p.path = j["path"].asString();
            if (!isInput || p.type != Type::String) return "« path » ne vaut que pour une entrée de type chaîne (« " + p.id + " »)";
            if (!isPathKind(p.path)) return "« path » vaut « open », « save », « folder » ou « any » (broche « " + p.id + " »)";
        }
        if (j.has("files")) {
            // Une sorte de fichiers, ou plusieurs : dans l'ordre où la boîte les propose.
            const Json& files = j["files"];
            if (p.path.empty() || p.path == "folder") return "« files » ne vaut qu'avec « path », pour un fichier (broche « " + p.id + " »)";
            const std::vector<Json> one = {files};
            for (const Json& f : files.isArray() ? files.items() : one) {
                if (!f.isString() || !isFileFilter(f.asString()))
                    return "« files » attend des sortes de fichiers écrites « Nom|*.ext;*.ext » (broche « " + p.id + " »)";
                if (std::find(p.files.begin(), p.files.end(), f.asString()) == p.files.end()) p.files.push_back(f.asString());
            }
            if (p.files.empty()) return "« files » attend au moins une sorte de fichiers (broche « " + p.id + " »)";
        }
        if (j.has("repeat") && !(j["repeat"].isBool() && !j["repeat"].asBool(false))) {
            p.repeats = true;
            if (!isInput) {
                // Une sortie se répète avec le groupe d'entrées : leur nombre est celui du groupe.
                if (!j["repeat"].isBool()) return "une sortie se répète avec le groupe : « repeat » y vaut true (« " + p.id + " »)";
                if (j.has("next")) return "« next » ne vaut que pour une entrée du groupe répété (« " + p.id + " »)";
                out.push_back(p);
                continue;
            }
            const Json& r = j["repeat"];
            double max = kDefaultMaxRepeat;
            double def = 1;
            if (r.isNumber()) {
                max = r.asNumber();
            } else if (r.isObject()) {
                if (r.has("max")) max = r["max"].asNumber(-1);
                if (r.has("default")) def = r["default"].asNumber(-1);
            } else if (!r.isBool()) {
                return "« repeat » attend true, un nombre maximal d'exemplaires, ou { \"max\", \"default\" } (broche « " + p.id + " »)";
            }
            if (!(max >= 2 && max <= kMaxRepeat) || max != static_cast<int>(max))
                return "« repeat » : le nombre maximal d'exemplaires va de 2 à " + std::to_string(kMaxRepeat) + " (broche « " + p.id + " »)";
            if (!(def >= 1 && def <= max) || def != static_cast<int>(def))
                return "« repeat » : le nombre d'exemplaires par défaut va de 1 au maximum (broche « " + p.id + " »)";
            p.repeatMax = static_cast<int>(max);
            p.repeatDefault = static_cast<int>(def);
        }
        if (j.has("next")) {
            if (!isInput) return "« next » ne vaut que pour une entrée du groupe répété (« " + p.id + " »)";
            // Entrée du groupe non câblée : l'exemplaire précédent plus un pas, ou plus l'exemplaire
            // précédent d'une autre entrée du groupe (vérifié avec le bloc entier, voir readBlock).
            const Json& nx = j["next"];
            if (nx.isNumber() && nx.asNumber() == static_cast<double>(nx.asInt(0)) && nx.asInt(0) >= -1000000 && nx.asInt(0) <= 1000000) {
                p.nextStep = nx.asInt(0);
            } else if (nx.isString() && !nx.asString().empty()) {
                p.nextPin = nx.asString();
            } else {
                return "« next » attend un entier ou l'identifiant d'une entrée du groupe (broche « " + p.id + " »)";
            }
            p.chained = true;
        }
        out.push_back(p);
    }
    return std::string();
}

// Vrai si « id » est l'identifiant d'un exemplaire de la broche répétable « base » : base suivi de chiffres.
bool isRepeatOf(const std::string& id, const std::string& base)
{
    if (id.size() <= base.size() || id.compare(0, base.size(), base) != 0) return false;
    for (std::size_t i = base.size(); i < id.size(); ++i)
        if (id[i] < '0' || id[i] > '9') return false;
    return true;
}

std::string readBlock(const Json& j, const std::string& library, BlockDef& b, bool named)
{
    if (!j.isObject()) return "un bloc doit être un objet JSON";
    b.id = j["id"].asString();
    b.name = j["name"].asString(b.id);
    b.category = j["category"].asString("Divers");
    b.library = library;
    b.expr = j["expr"].asString();
    b.isInline = j["inline"].asBool(false);
    b.isConstant = j["style"].asString() == "const";
    b.fold = j["fold"].asString();
    if (j.has("map") && !j["map"].isBool()) return "« map » vaut true ou false";
    b.map = j["map"].asBool(false);
    if (j.has("complex") && !j["complex"].isBool()) return "« complex » vaut true ou false";
    b.complex = j["complex"].asBool(false);
    if (j.has("ordered") && !j["ordered"].isBool()) return "« ordered » vaut true ou false";
    b.ordered = j["ordered"].asBool(false);
    if (j.has("matrix") && !j["matrix"].isBool()) return "« matrix » vaut true ou false";
    b.matrix = j["matrix"].asBool(false);
    if (j.has("scalar") && !j["scalar"].isBool()) return "« scalar » vaut true ou false";
    b.scalar = j["scalar"].asBool(false);
    if (j.has("plain") && !j["plain"].isBool()) return "« plain » vaut true ou false";
    b.plain = j["plain"].asBool(false);
    if (j.has("waits") && !j["waits"].isBool()) return "« waits » vaut true ou false";
    b.waits = j["waits"].asBool(false);
    if (j.has("narrow") && !j["narrow"].isBool()) return "« narrow » vaut true ou false";
    b.narrow = j["narrow"].asBool(false);
    if (j.has("exprUnsigned") && !j["exprUnsigned"].isString()) return "« exprUnsigned » attend une expression";
    b.exprUnsigned = j["exprUnsigned"].asString();
    if (b.id.empty()) return "bloc sans identifiant";
    for (const char c : b.id) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '.';
        if (!ok) return "identifiant de bloc invalide (lettres, chiffres, « _ » et « . » seulement)";
    }
    // Les types de nœuds qui ne sont pas des blocs, y compris ceux des VI d'avant la 0.4.
    for (const char* reserved :
         {"var", "control", "indicator", "subvi", "comment", "code", "while", "for", "case", "sequence", "disable", "timed", "try",
          "prop", "method", "task", "exclusive", "bundle", "unbundle"})
        if (b.id == reserved) return "identifiant réservé";

    std::set<std::string> names;
    std::string err = readPins(j["inputs"], true, b.inputs, names, named);
    if (err.empty()) err = readPins(j["outputs"], false, b.outputs, names, named);
    if (!err.empty()) return err;

    for (const Json& pj : j["params"].items()) {
        ParamDef p;
        p.id = pj["id"].asString();
        p.name = pj["name"].asString(p.id);
        p.type = parseType(pj["type"].asString());
        p.def = pj["default"];
        if (!validIdChars(p.id) || p.id == "T") return "identifiant de paramètre invalide « " + p.id + " »";
        if (!isConcrete(p.type) || isNamed(p.type))
            return "le paramètre « " + p.id + " » doit avoir un type concret (bool, i32, f64, string, ou un tableau : f64[])";
        if (!names.insert(p.id).second) return "identifiant « " + p.id + " » utilisé deux fois";
        b.params.push_back(p);
    }

    if (j["code"].isArray()) {
        for (const Json& line : j["code"].items()) {
            CodeLine read;
            read.text = line.isObject() ? line["code"].asString() : line.asString();
            if (line.isObject() && (read.text.empty() || !line["when"].isObject() || line["when"].members().empty()))
                return "une ligne de « code » est un texte, ou { \"when\": { … }, \"code\": \"…\" }";
            if (const std::string fault = readConditions(b, line["when"], read.when); !fault.empty()) return fault;
            b.code.push_back(std::move(read));
        }
    } else if (j["code"].isString()) {
        b.code.emplace_back(j["code"].asString());
    }
    for (const Json& one : j["remarks"].items()) {
        Remark read;
        read.text = one["text"].asString();
        if (read.text.empty() || !one["when"].isObject() || one["when"].members().empty()) return "« remarks » attend des { \"when\": { … }, \"text\": \"…\" }";
        if (const std::string fault = readConditions(b, one["when"], read.when); !fault.empty()) return fault;
        b.remarks.push_back(std::move(read));
    }
    for (const Json& inc : j["includes"].items()) {
        const std::string s = inc.asString();
        const bool angle = s.size() > 2 && s.front() == '<' && s.back() == '>';
        const bool quoted = s.size() > 2 && s.front() == '"' && s.back() == '"';
        if (!angle && !quoted) return "« includes » attend des en-têtes écrits <ainsi> ou \"ainsi\"";
        b.includes.push_back(s);
    }

    const bool hasExpr = !b.expr.empty();
    const bool hasCode = !b.code.empty();
    // Chaque sortie a sa propre expression (0.19) : à la place de « expr » et de « code ».
    std::size_t outputExprs = 0;
    for (const PinDef& p : b.outputs) outputExprs += p.expr.empty() ? 0 : 1;
    if (outputExprs > 0) {
        if (outputExprs != b.outputs.size()) return "une sortie a son « expr » : chacune doit avoir le sien";
        if (hasExpr || hasCode) return "des sorties qui ont chacune leur « expr » se passent de « expr » et de « code »";
        for (const PinDef& p : b.outputs)
            if (p.repeats) return "une sortie qui se répète prend l'« expr » du bloc (« " + p.id + " »)";
        if (b.isInline || !b.fold.empty() || b.map) return "des sorties qui ont chacune leur « expr » ne vont ni avec « inline », ni avec « fold », ni avec « map »";
    } else if (hasExpr == hasCode) {
        return "un bloc doit définir soit « expr », soit « code »";
    }
    if (hasExpr && b.outputs.size() != 1) return "« expr » exige exactement une sortie";
    if (b.isInline && !hasExpr) return "« inline » exige « expr »";
    if (b.isInline && !b.inputs.empty()) return "un bloc « inline » ne peut pas avoir d'entrée";

    // Groupe répété : les dernières entrées, à la suite ; la première dit combien d'exemplaires. Leurs
    // exemplaires (y2, y3…), comme ceux des sorties qui se répètent, ne prennent le nom d'aucune
    // autre broche ni d'aucun paramètre.
    const std::size_t first = b.fixedInputs();
    for (std::size_t i = 0; i < first; ++i)
        if (b.inputs[i].repeats)
            return "les entrées répétables d'un bloc sont les dernières, à la suite (« " + b.inputs[i].id + " »)";
    for (std::size_t i = first + 1; i < b.inputs.size(); ++i) {
        const Json& r = j["inputs"].items()[i]["repeat"];
        if (!r.isBool())
            return "les entrées d'un groupe répété ont le même nombre d'exemplaires : seule la première le précise (« " + b.inputs[i].id + " »)";
        b.inputs[i].repeatMax = b.inputs[first].repeatMax;
        b.inputs[i].repeatDefault = b.inputs[first].repeatDefault;
    }
    const PinDef* repeated = b.repeated();
    if (b.repeatsOutputs() && !repeated) return "une sortie ne se répète qu'avec un groupe d'entrées répétables";
    if (b.repeatsOutputs() && b.expr.empty()) return "une sortie qui se répète demande « expr », calculée pour chaque exemplaire";
    std::set<std::string> group;
    for (const PinDef& p : b.inputs)
        if (p.repeats) group.insert(p.id);
    for (const PinDef& p : b.outputs)
        if (p.repeats) group.insert(p.id);
    for (const std::string& base : group)
        for (const std::string& other : names)
            if (isRepeatOf(other, base)) return "« " + other + " » serait pris pour un exemplaire de la broche répétée « " + base + " »";
    if (names.count(kPropRepeat)) return "« repeat » est réservé : c'est, sur un nœud, le nombre d'exemplaires d'une entrée répétable";
    for (const PinDef& p : b.inputs) {
        if (!p.chained) continue;
        if (!p.repeats) return "« next » ne vaut que pour une entrée du groupe répété (« " + p.id + " »)";
        if (p.type != Type::I32) return "« next » ne vaut que pour une entrée entière (« " + p.id + " »)";
        if (p.nextPin.empty()) continue;
        const PinDef* step = b.input(p.nextPin);
        if (!step || !step->repeats || step->type != Type::I32)
            return "« next » de « " + p.id + " » : « " + p.nextPin + " » n'est pas une entrée entière du groupe répété";
    }
    // Repli : l'expression s'applique exemplaire après exemplaire, l'entrée « fold » recevant le
    // résultat du précédent ; la sortie a donc le même type qu'elle.
    if (!b.fold.empty()) {
        const PinDef* acc = b.input(b.fold);
        if (!repeated) return "« fold » demande un groupe d'entrées répétables";
        if (!acc || acc->repeats) return "« fold » désigne une entrée hors du groupe répété (« " + b.fold + " »)";
        if (b.expr.empty() || b.outputs.size() != 1 || b.repeatsOutputs())
            return "« fold » demande « expr » et une seule sortie, qui ne se répète pas";
        if (acc->type != b.outputs[0].type) return "« fold » : la sortie a le type de l'entrée « " + b.fold + " »";
    }

    // Élément par élément : une expression qui calcule une valeur simple à partir de valeurs simples,
    // que le générateur applique à chaque élément des tableaux reçus (flrt::map_n). Une entrée est
    // un nombre, un booléen, une chaîne, ou générique (num, any). Une entrée déclarée tableau, d'un type
    // précis, passe telle quelle, la même pour chaque élément (0.26) : la courbe d'« Interpoler ».
    if (b.map) {
        if (b.expr.empty() || b.isInline || b.outputs.size() != 1 || b.repeatsOutputs() || !b.fold.empty())
            return "« map » demande « expr » et une seule sortie, qui ne se répète pas, sans « fold » ni « inline »";
        if (b.inputs.empty()) return "« map » demande au moins une entrée";
        bool simple = false;
        for (const PinDef& p : b.inputs) {
            if (p.type.rank != 0 && (isGeneric(p.type) || p.repeats))
                return "« map » : l'entrée tableau « " + p.id + " » doit avoir un type précis, et ne pas se répéter";
            if (p.chained) return "« map » et « next » ne vont pas ensemble (« " + p.id + " »)";
            if (p.type.rank == 0) simple = true;
        }
        if (!simple) return "« map » demande au moins une entrée qui soit une valeur simple";
        if (b.outputs[0].type.rank != 0) return "« map » : la sortie doit être une valeur simple";
    }

    // Un type générique en sortie doit pouvoir être déduit des entrées.
    // Les broches génériques d'un bloc partagent une seule variable de type : « any » et « any[] »
    // désignent le même T, l'une directement, l'autre comme élément d'un tableau.
    // Une file d'attente ou un notificateur génériques (« queue<any> », 0.33) partagent ce T par leurs éléments.
    bool genericIn = false;
    Base genericKind = Base::Unknown;
    for (const PinDef& p : b.inputs) {
        if (!isGeneric(p.type)) continue;
        if (genericIn && genericPart(p.type).base != genericKind) return "les broches génériques d'un bloc doivent toutes être « num » ou toutes « any »";
        genericIn = true;
        genericKind = genericPart(p.type).base;
        if (hasItem(p.type) && (p.own || p.repeats || p.chained || b.map))
            return "une file d'attente ou un notificateur génériques (« " + p.id + " ») ne se répètent pas, n'ont pas leur propre type, et ne vont pas avec « map »";
    }
    for (const PinDef& p : b.outputs) {
        if (!isGeneric(p.type)) continue;
        if (!genericIn) return "sortie générique « " + p.id + " » sans entrée générique pour en déduire le type";
        if (genericPart(p.type).base != genericKind) return "les broches génériques d'un bloc doivent toutes être « num » ou toutes « any »";
    }
    // La clé générique d'un dictionnaire (0.56) : une sortie qui en dépend demande une entrée qui la donne.
    bool keyIn = false;
    for (const PinDef& p : b.inputs) keyIn = keyIn || hasKeyVar(p.type);
    for (const PinDef& p : b.outputs)
        if (hasKeyVar(p.type) && !keyIn) return "sortie « " + p.id + " » d'une clé générique sans entrée pour en déduire le type";

    // Tous les « $nom » des gabarits doivent désigner une broche, un paramètre, T, ou HERE : l'endroit
    // où se trouve le bloc (« VI « Mesure », bloc n7 »), pour dire d'où vient une erreur qu'il lève.
    // ICI, son nom d'avant (jusqu'au 31 décembre), vaut toujours : des blocs de l'utilisateur le portent.
    // Une entrée répétable s'y écrit « $*nom », la liste de ses exemplaires. « $nom » ne la désigne
    // que si l'expression est calculée exemplaire par exemplaire (sortie répétée, repli) : sinon le
    // gabarit oublierait les autres exemplaires. Chacune doit y figurer.
    const bool perCopy = b.repeatsOutputs() || !b.fold.empty();
    std::set<std::string> cited;
    const auto resolve = [&](const std::string& name, std::string& value) {
        value.clear();
        if (!name.empty() && name[0] == '*') {
            const PinDef* p = b.input(name.substr(1));
            if (!p || !p->repeats) return false;
            cited.insert(p->id);
            return true;
        }
        if (const PinDef* p = b.input(name); p && p->repeats) {
            cited.insert(p->id);
            return perCopy;
        }
        if (const PinDef* p = b.output(name); p && p->repeats) return false;
        return name == "T" || name == "K" || name == "HERE" || name == "ICI" || names.count(name) != 0;   // K : la clé d'un dictionnaire (0.56)
    };
    const auto templateError = [&](const std::string& unknown) {
        if (const PinDef* p = b.input(unknown); p && p->repeats)
            return "gabarit : l'entrée répétable « " + unknown + " » s'écrit « $*" + unknown + " », la liste de ses exemplaires";
        if (!unknown.empty() && unknown[0] == '*') return "gabarit : « $" + unknown + " » ne désigne pas une entrée répétable du bloc";
        return "gabarit : nom inconnu « $" + unknown + " »";
    };
    std::string unused, unknown;
    if (hasExpr && !expandTemplate(b.expr, resolve, unused, unknown)) return templateError(unknown);
    for (const CodeLine& line : b.code)
        if (!expandTemplate(line.text, resolve, unused, unknown)) return templateError(unknown);
    for (const PinDef& p : b.outputs)
        if (!p.expr.empty() && !expandTemplate(p.expr, resolve, unused, unknown)) return templateError(unknown);
    for (const std::string& id : group) {
        if (b.output(id) || cited.count(id)) continue;
        return perCopy ? "gabarit : l'entrée répétable « " + id + " » n'y figure pas (« $" + id + " »)"
                       : "gabarit : l'entrée répétable « " + id + " » n'y figure pas (« $*" + id + " »)";
    }

    // « int » (0.39) : toutes les broches génériques du bloc, ou aucune ; son type générique est alors un entier.
    {
        std::size_t generics = 0, integers = 0;
        for (const std::vector<PinDef>* pins : {&b.inputs, &b.outputs}) {
            for (const PinDef& p : *pins) {
                if (!isGeneric(p.type)) continue;
                ++generics;
                if (p.integer) ++integers;
            }
        }
        if (integers != 0 && integers != generics) return "les broches génériques d'un bloc sont toutes « int », ou aucune ne l'est";
        b.integer = integers != 0;
    }
    if (b.narrow && !hasExpr) return "« narrow » ne vaut que pour un bloc à « expr »";
    if (!b.exprUnsigned.empty()) {
        if (!hasExpr) return "« exprUnsigned » accompagne « expr »";
        if (!expandTemplate(b.exprUnsigned, resolve, unused, unknown)) return templateError(unknown);
    }
    if (j.has("represents") && j["represents"].isString()) {
        // La constante dictionnaire (0.56) : « "represents": "dict" ».
        if (j["represents"].asString() != "dict") return "« represents » attend la liste des types que peut prendre la constante, ou « dict »";
        const ParamDef* value = b.param("value");
        if (b.outputs.size() != 1 || !isConstantDict(b.outputs[0].type) || !value || value->type != b.outputs[0].type)
            return "« represents » : « dict » : la sortie du bloc et son paramètre « value » sont d'un même type de dictionnaire";
        b.representsDict = true;
    } else if (j.has("represents")) {
        const Json& list = j["represents"];
        if (!list.isArray() || list.size() == 0) return "« represents » attend la liste des types que peut prendre la constante";
        for (const Json& t : list.items()) {
            // Un nombre, ou un tableau de nombres à une dimension ; tous de la forme du premier.
            const Type type = parseType(t.asString());
            if (!isRealBase(type.base) || type.rank > 1) return "« represents » : « " + t.asString() + " » n'est ni un type de nombre ni un tableau de nombres";
            if (!b.represents.empty() && type.rank != b.represents[0].rank) return "« represents » : des nombres, ou des tableaux, pas les deux";
            b.represents.push_back(type);
        }
        const ParamDef* value = b.param("value");
        if (b.outputs.size() != 1 || b.outputs[0].type != b.represents[0] || !value || value->type != b.represents[0])
            return "« represents » : la sortie du bloc et son paramètre « value » ont le premier type de la liste";
    }

    b.raw = j;
    b.raw.set("library", library);
    return std::string();
}

// Propriétés et méthodes d'un type de valeur (0.19). Une propriété : une sortie, et son expression ;
// une méthode : ses entrées, ses sorties, une expression (une sortie) ou celle de chaque sortie. « $o »
// désigne la valeur câblée, « $HERE » l'endroit du nœud (« $ICI », son nom d'avant).
std::string readClass(const Json& j, ClassDef& c)
{
    if (!j.isObject()) return "une classe doit être un objet JSON";
    c.type = parseType(j["type"].asString());
    c.name = j["name"].asString();
    c.noun = j["noun"].asString();
    c.of = j["of"].asString();
    c.category = j["category"].asString("Divers");
    c.group = j["group"].asString();
    if (!isConcrete(c.type) || c.type.rank != 0 || isNamed(c.type)) return "« type » attend un type de valeur simple (« mat », « c64 »…)";
    if (c.name.empty() || c.noun.empty() || c.of.empty()) return "« name », « noun » et « of » sont obligatoires";
    for (const Json& inc : j["includes"].items()) {
        const std::string s = inc.asString();
        const bool angle = s.size() > 2 && s.front() == '<' && s.back() == '>';
        const bool quoted = s.size() > 2 && s.front() == '"' && s.back() == '"';
        if (!angle && !quoted) return "« includes » attend des en-têtes écrits <ainsi> ou \"ainsi\"";
    }
    const auto member = [&](const Json& m, bool method, MemberDef& out) -> std::string {
        out.id = m["id"].asString();
        out.name = m["name"].asString(out.id);
        out.description = m["description"].asString();
        if (!validIdChars(out.id)) return "identifiant de membre invalide « " + out.id + " »";
        std::set<std::string> names{"o"};
        if (method) {
            std::string err = readPins(m["inputs"], true, out.inputs, names);
            if (err.empty()) err = readPins(m["outputs"], false, out.outputs, names);
            if (!err.empty()) return err + " (« " + out.id + " »)";
            if (out.outputs.empty()) return "la méthode « " + out.id + " » n'a pas de sortie";
        } else {
            PinDef p;
            p.id = out.id;
            p.name = out.name;
            p.type = parseType(m["type"].asString());
            if (!isConcrete(p.type) || isNamed(p.type)) return "la propriété « " + out.id + " » a un type inconnu";
            out.outputs.push_back(p);
        }
        for (const PinDef& p : out.inputs)
            if (isGeneric(p.type) || p.repeats || p.chained) return "une entrée de méthode a un type concret, sans exemplaires (« " + p.id + " »)";
        for (const PinDef& p : out.outputs)
            if (isGeneric(p.type) || p.repeats) return "une sortie de membre a un type concret, sans exemplaires (« " + p.id + " »)";
        out.expr = m["expr"].asString();
        std::size_t own = 0;
        for (const PinDef& p : out.outputs) own += p.expr.empty() ? 0 : 1;
        if (own > 0 && (own != out.outputs.size() || !out.expr.empty()))
            return "« " + out.id + " » : une expression pour le membre, ou une pour chacune de ses sorties";
        if (own == 0 && (out.expr.empty() || out.outputs.size() != 1))
            return "« " + out.id + " » : une expression, pour une seule sortie";
        const auto resolve = [&](const std::string& name, std::string& value) {
            value.clear();
            return name == "HERE" || name == "ICI" || names.count(name) != 0 || (!method && name == "o");
        };
        std::string unused, unknown;
        if (!out.expr.empty() && !expandTemplate(out.expr, resolve, unused, unknown)) return "gabarit : nom inconnu « $" + unknown + " »";
        for (const PinDef& p : out.outputs)
            if (!p.expr.empty() && !expandTemplate(p.expr, resolve, unused, unknown)) return "gabarit : nom inconnu « $" + unknown + " »";
        return std::string();
    };
    std::set<std::string> ids;
    for (const Json& m : j["properties"].items()) {
        MemberDef d;
        const std::string err = member(m, false, d);
        if (!err.empty()) return err;
        if (!ids.insert("p:" + d.id).second) return "propriété « " + d.id + " » décrite deux fois";
        c.properties.push_back(d);
    }
    for (const Json& m : j["methods"].items()) {
        MemberDef d;
        const std::string err = member(m, true, d);
        if (!err.empty()) return err;
        if (!ids.insert("m:" + d.id).second) return "méthode « " + d.id + " » décrite deux fois";
        c.methods.push_back(d);
    }
    if (c.properties.empty() && c.methods.empty()) return "une classe sans propriété ni méthode";
    c.raw = j;
    return std::string();
}

}  // namespace

const MemberDef* ClassDef::property(const std::string& id) const
{
    for (const MemberDef& m : properties)
        if (m.id == id) return &m;
    return nullptr;
}

const MemberDef* ClassDef::method(const std::string& id) const
{
    for (const MemberDef& m : methods)
        if (m.id == id) return &m;
    return nullptr;
}

BlockLibrary::BlockLibrary(std::shared_ptr<const BlockLibrary> base) : base_(std::move(base)), categories_(base_->categories_) {}

void BlockLibrary::addFromJson(const Json& doc, const std::string& origin, std::vector<std::string>& errors)
{
    if (!doc.isObject() || !doc["blocks"].isArray()) {
        errors.push_back(origin + " : document de blocs invalide (tableau « blocks » attendu)");
        return;
    }
    const std::string library = doc["library"].asString(origin);
    const bool named = doc["named"].asBool(false);   // les blocs d'une bibliothèque du projet (0.49) : ses types nommés
    for (const Json& c : doc["categories"].items()) {
        const std::string name = c.asString();
        if (!name.empty() && std::find(categories_.begin(), categories_.end(), name) == categories_.end())
            categories_.push_back(name);
    }
    for (const Json& j : doc["blocks"].items()) {
        BlockDef b;
        const std::string err = readBlock(j, library, b, named);
        if (!err.empty()) {
            errors.push_back(origin + " : bloc « " + j["id"].asString("?") + " » ignoré — " + err);
            continue;
        }
        if (find(b.id)) {
            errors.push_back(origin + " : bloc « " + b.id + " » ignoré — identifiant déjà utilisé");
            continue;
        }
        if (std::find(categories_.begin(), categories_.end(), b.category) == categories_.end())
            categories_.push_back(b.category);
        index_[b.id] = blocks_.size();
        blocks_.push_back(std::move(b));
    }
    for (const Json& j : doc["classes"].items()) {
        ClassDef c;
        const std::string err = readClass(j, c);
        if (!err.empty()) {
            errors.push_back(origin + " : classe « " + j["type"].asString("?") + " » ignorée — " + err);
            continue;
        }
        if (findClass(c.type)) {
            errors.push_back(origin + " : classe « " + j["type"].asString("?") + " » ignorée — type déjà décrit");
            continue;
        }
        classes_.push_back(std::move(c));
    }
}

const ClassDef* BlockLibrary::findClass(Type t) const
{
    for (const ClassDef& c : classes_)
        if (c.type == t) return &c;
    return base_ ? base_->findClass(t) : nullptr;
}

const BlockDef* BlockLibrary::find(const std::string& id) const
{
    const auto it = index_.find(id);
    if (it != index_.end()) return &blocks_[it->second];
    return base_ ? base_->find(id) : nullptr;
}

Json BlockLibrary::toJson() const
{
    Json cats = Json::array();
    for (const std::string& c : categories_) cats.push(c);
    Json arr = Json::array();
    Json classes = Json::array();
    for (const BlockLibrary* lib : {base_.get(), this}) {   // les blocs de base d'abord
        if (!lib) continue;
        for (const BlockDef& b : lib->blocks_) arr.push(b.raw);
        for (const ClassDef& c : lib->classes_) classes.push(c.raw);
    }
    Json out = Json::object();
    out.set("categories", cats);
    out.set("blocks", arr);
    out.set("classes", classes);
    return out;
}

}  // namespace fl
