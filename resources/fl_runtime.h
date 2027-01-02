// fl_runtime.h — bibliothèque d'exécution des programmes générés par Filaire.
// En-tête seul, C++17, sans dépendance externe. Copié tel quel dans build/gen.
//
// Il est inclus par chaque VI : il reste donc léger à compiler. La lecture des options de la
// ligne de commande (classe Args) n'est compilée que dans main.cpp, qui définit FLRT_MAIN.
//
// Un bloc C++ du projet peut inclure <windows.h> avant ce fichier, et <windows.h> fait des macros de
// mots ordinaires. D'où deux règles ici : min et max s'appellent entre parenthèses, (std::min)(a, b),
// ce qui empêche la macro de s'y substituer ; et rien ne s'y nomme far, near, small ni interface.
// tests/winstub/macros_hostiles.h sert à le vérifier.
#pragma once

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <exception>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#if defined(FLRT_DICT)
#include <initializer_list>
#endif
#if defined(FLRT_MAIN) || defined(FLRT_DICT)
#include <map>
#endif
#if defined(FLRT_MAIN)
#include <set>
#endif

// Dictionnaires (0.56) : le code généré définit FLRT_DICT quand le projet en emploie ; comme pour les complexes, un projet
// qui n'en a pas ne paie pas <map> ni leurs fonctions.

// Nombres complexes (0.17) : le code généré définit FLRT_COMPLEX quand le projet en emploie ; un
// projet qui n'en a pas ne paie pas <complex>.
#if defined(FLRT_COMPLEX)
#include <complex>
#endif

// Tâches (0.29) : le code généré définit FLRT_TASKS quand le projet en a. Chaque tâche est un fil
// d'exécution ; la console, la saisie, l'environnement, l'heure locale et le hasard sont alors gardés
// par des verrous. Un projet sans tâche n'inclut ni <thread> ni <mutex> : sous MinGW, ils dépendent du
// modèle de fils avec lequel le compilateur a été construit.
#if defined(FLRT_TASKS)
#include <atomic>
#include <condition_variable>
#include <mutex>
#include <new>
#include <system_error>
#include <thread>
// Un MinGW construit avec le modèle de fils « win32 », avant GCC 13, n'a ni std::thread ni std::mutex.
#if defined(__MINGW32__) && defined(__GLIBCXX__) && !defined(_GLIBCXX_HAS_GTHREADS)
#error "Les tâches demandent std::thread : ce MinGW n'en a pas. Prenez un MinGW-w64 aux fils POSIX (posix), ou GCC 13 et plus."
#endif
#endif

#if defined(_WIN32)
// Déclarations minimales pour éviter d'inclure <windows.h> (et ses macros) dans le code généré.
extern "C" __declspec(dllimport) int __stdcall SetConsoleOutputCP(unsigned int);
extern "C" __declspec(dllimport) int __stdcall SetConsoleCP(unsigned int);
extern "C" __declspec(dllimport) void __stdcall Sleep(unsigned long);
#if defined(FLRT_MAIN)
// La ligne de commande en UTF-16 (voir Args) : argv est dans la page de codes du système.
extern "C" __declspec(dllimport) wchar_t* __stdcall GetCommandLineW(void);
extern "C" __declspec(dllimport) wchar_t** __stdcall CommandLineToArgvW(const wchar_t*, int*);
extern "C" __declspec(dllimport) void* __stdcall LocalFree(void*);
#if defined(_MSC_VER)
#pragma comment(lib, "shell32.lib")   // CommandLineToArgvW ; MinGW lie cette bibliothèque d'office
#endif
#endif
#else
#include <sched.h>
#include <sys/wait.h>
#include <time.h>
#endif

// Le lieu d'un appel de VI (0.55), argument caché d'un VI qui a « Lieu de l'appel » : le VI et le bloc qui appellent, le
// fichier et la ligne du code de l'appel. L'en-tête d'un tel VI le définit aussi, à l'identique, sous la même garde : son
// appelant l'inclut. flrt::call_site(), la valeur que prend l'appel d'un nœud de code : le fichier et la ligne de cet appel, que
// le compilateur donne en valeur par défaut (__builtin_FILE), s'il sait le faire.
#ifndef FLRT_CALL_SITE
#define FLRT_CALL_SITE
namespace flrt {
struct CallSite {
    const char* vi;
    const char* block;
    const char* file;
    int line;
};
#if defined(__clang__) || defined(__GNUC__) || (defined(_MSC_VER) && _MSC_VER >= 1929)
inline CallSite call_site(const char* file = __builtin_FILE(), int line = __builtin_LINE())
#else
inline CallSite call_site(const char* file = "", int line = 0)
#endif
{
    return CallSite{"", "", file, line};
}
}  // namespace flrt
#endif

namespace flrt {

// ----------------------------------------------------------------------------------------
// Console
// ----------------------------------------------------------------------------------------

// À appeler au début de main() : sous Windows, console en UTF-8, pour ce qui s'y écrit comme pour ce
// qui s'y saisit.
inline void init_console()
{
#if defined(_WIN32)
    SetConsoleOutputCP(65001);
    SetConsoleCP(65001);
#endif
}

// ----------------------------------------------------------------------------------------
// Conversions
// ----------------------------------------------------------------------------------------

// Flottant -> entier : arrondi au plus proche (pair en cas d'égalité), saturé, NaN -> 0.
inline int32_t to_i32(double x)
{
    if (std::isnan(x)) return 0;
    const double r = std::nearbyint(x);
    if (r >= 2147483647.0) return (std::numeric_limits<int32_t>::max)();
    if (r <= -2147483648.0) return (std::numeric_limits<int32_t>::min)();
    return static_cast<int32_t>(r);
}
inline int32_t to_i32(int32_t x) { return x; }

// Nombre -> nombre d'un autre type (0.39) : flrt::to<uint8_t>(x). D'un flottant vers un entier, comme to_i32 :
// arrondi au plus proche (pair en cas d'égalité), borné aux limites du type, NaN -> 0. D'un entier vers un
// entier, les bits de poids faible, comme une conversion du C : 300 donne 44 sur 8 bits, -1 donne 255 sans
// signe. Vers un flottant, la valeur la plus proche.
template <typename To, typename From>
inline To to(From x)
{
    if constexpr (std::is_floating_point_v<From> && std::is_integral_v<To>) {
        if (std::isnan(x)) return To(0);
        const From r = std::nearbyint(x);
        const From limit = std::ldexp(From(1), std::numeric_limits<To>::digits);   // 2^31 pour int32_t, 2^8 pour uint8_t
        if (r >= limit) return (std::numeric_limits<To>::max)();
        if constexpr (std::is_signed_v<To>) {
            if (r <= -limit) return (std::numeric_limits<To>::min)();
        } else {
            if (r <= From(0)) return To(0);
        }
        return static_cast<To>(r);
    } else {
        return static_cast<To>(x);
    }
}

// « En entier (I32) » d'un nombre d'un autre type que double et int32_t (0.39).
template <typename T, std::enable_if_t<std::is_arithmetic_v<T> && !std::is_same_v<T, double> && !std::is_same_v<T, int32_t>, int> = 0>
inline int32_t to_i32(T x) { return to<int32_t>(x); }

// Ce d'après quoi « Vers l'énumération » cherche une valeur (0.39) : un entier, porté à 64 bits, ou un nom.
template <typename T, std::enable_if_t<std::is_integral_v<T>, int> = 0>
inline int64_t enum_key(T x) { return static_cast<int64_t>(x); }
inline const std::string& enum_key(const std::string& s) { return s; }

// Conversion numérique d'une valeur ou, élément par élément, d'un tableau :
// flrt::converted<std::vector<double>>(entiers).
template <typename To, typename From>
struct Converter {
    static To run(const From& x)
    {
        if constexpr (std::is_integral_v<To> && std::is_floating_point_v<From>) return to<To>(x);
        else return static_cast<To>(x);
    }
};

template <typename To, typename From>
struct Converter<std::vector<To>, std::vector<From>> {
    static std::vector<To> run(const std::vector<From>& a)
    {
        std::vector<To> out;
        out.reserve(a.size());
        for (const From& x : a) out.push_back(Converter<To, From>::run(x));
        return out;
    }
};

template <typename To, typename From>
inline To converted(const From& x) { return Converter<To, From>::run(x); }

// Numéro de l'itération suivante d'une boucle While : i + 1, bloqué à 2^31 - 1. Une boucle qui
// tourne très longtemps ne fait donc jamais déborder son compteur.
inline int32_t next_index(int32_t i)
{
    return i < (std::numeric_limits<int32_t>::max)() ? i + 1 : i;
}

// Valeur d'une entrée non câblée d'un bloc à exemplaires, quand elle suit la précédente : a + pas…
// (l'indice qui suit, la position du champ suivant). La somme est faite sur 64 bits, puis ramenée
// dans les limites d'un entier 32 bits : un indice démesuré reste hors du tableau, sans débordement.
template <typename... Steps>
inline int32_t after(int32_t a, Steps... steps)
{
    long long sum = a;
    ((sum += static_cast<long long>(steps)), ...);
    if (sum > (std::numeric_limits<int32_t>::max)()) return (std::numeric_limits<int32_t>::max)();
    if (sum < (std::numeric_limits<int32_t>::min)()) return (std::numeric_limits<int32_t>::min)();
    return static_cast<int32_t>(sum);
}

// Pas pris sur une longueur (celle du morceau précédent) : une longueur négative va jusqu'au bout,
// et ce qui suit commence au-delà. 2^40 dépasse tout entier 32 bits, quoi qu'on y ajoute dans after.
inline long long extent(int32_t length)
{
    return length < 0 ? 1LL << 40 : length;
}

inline std::string to_string(double x)
{
    char buf[48];
    std::snprintf(buf, sizeof buf, "%.15g", x);
    return std::string(buf);
}
inline std::string to_string(int32_t x) { return std::to_string(x); }
// Les autres entiers et le flottant simple (0.39). Un entier de 8 bits s'écrit comme un nombre, pas comme un
// caractère ; un flottant simple avec sept chiffres, pour que 0.1f s'écrive 0.1 et non 0.100000001490116.
inline std::string to_string(signed char x) { return std::to_string(static_cast<int>(x)); }
inline std::string to_string(unsigned char x) { return std::to_string(static_cast<unsigned>(x)); }
inline std::string to_string(short x) { return std::to_string(static_cast<int>(x)); }
inline std::string to_string(unsigned short x) { return std::to_string(static_cast<unsigned>(x)); }
inline std::string to_string(unsigned x) { return std::to_string(x); }
inline std::string to_string(long x) { return std::to_string(x); }
inline std::string to_string(unsigned long x) { return std::to_string(x); }
inline std::string to_string(long long x) { return std::to_string(x); }
inline std::string to_string(unsigned long long x) { return std::to_string(x); }
inline std::string to_string(float x)
{
    char buf[48];
    std::snprintf(buf, sizeof buf, "%.7g", static_cast<double>(x));
    return std::string(buf);
}
inline std::string to_string(bool x) { return x ? "true" : "false"; }
inline std::string to_string(const std::string& s) { return s; }

#if defined(FLRT_COMPLEX)
// Un nombre complexe : le std::complex<double> de la bibliothèque standard, sous un nom court (0.18).
using Complex = std::complex<double>;

// Nombre complexe : 1+2i, 0.5-3i ; chaque partie s'écrit comme un flottant.
inline std::string to_string(const Complex& z)
{
    return to_string(z.real()) + (std::signbit(z.imag()) ? "-" : "+") + to_string(std::fabs(z.imag())) + "i";
}
#endif

// Tableau : [1, 2.5, 3] ; les chaînes y sont entre guillemets, les tableaux de tableaux s'emboîtent.
template <typename T>
inline std::string to_string(const std::vector<T>& a);

#if defined(FLRT_DICT)
// Dictionnaire (0.56) : {"I_repos": 0.18, "U_alim": 5}, dans l'ordre de ses clés ; clés et valeurs écrites comme les éléments
// d'un tableau, les chaînes entre guillemets. Déclaré ici, avant les modèles qui l'appellent : un std::map ne mène pas à flrt.
template <typename K, typename V>
inline std::string to_string(const std::map<K, V>& d);
#endif

template <typename T>
inline std::string element_text(const T& x) { return to_string(x); }
inline std::string element_text(const std::string& s) { return "\"" + s + "\""; }

template <typename T>
inline std::string to_string(const std::vector<T>& a)
{
    std::string s = "[";
    for (std::size_t k = 0; k < a.size(); ++k) {
        if (k) s += ", ";
        const T x = a[k];   // copie : un tableau de booléens ne donne pas de vraie référence
        s += element_text(x);
    }
    return s + "]";
}

#if defined(FLRT_DICT)
template <typename K, typename V>
inline std::string to_string(const std::map<K, V>& d)
{
    std::string s = "{";
    for (const auto& entry : d) {
        if (s.size() > 1) s += ", ";
        s += element_text(entry.first) + ": " + element_text(entry.second);
    }
    return s + "}";
}
#endif

// Chaîne -> flottant : 0 si la chaîne ne commence pas par un nombre.
inline double to_f64(const std::string& s)
{
    return std::strtod(s.c_str(), nullptr);
}

// --- Entiers en base 2, 8, 16… ---

// Un entier écrit dans une base de 2 à 36 (chiffres 0-9 puis A-Z). En base 10, avec son signe ;
// dans une autre base, par son motif de 32 bits en complément à deux : -1 s'écrit FFFFFFFF en base
// 16. digits : nombre minimal de chiffres, complété de zéros à gauche (32 au plus).
inline std::string in_base(int32_t x, int32_t base, int32_t digits = 0)
{
    if (base < 2 || base > 36) base = 10;
    const std::size_t width = static_cast<std::size_t>(digits < 0 ? 0 : (digits > 32 ? 32 : digits));
    const bool negative = base == 10 && x < 0;
    uint32_t u = negative ? 0u - static_cast<uint32_t>(x) : static_cast<uint32_t>(x);
    const uint32_t b = static_cast<uint32_t>(base);
    std::string s;
    do {
        const uint32_t d = u % b;
        s += static_cast<char>(d < 10u ? '0' + d : 'A' + (d - 10u));
        u /= b;
    } while (u != 0u);
    while (s.size() < width) s += '0';
    if (negative) s += '-';
    return std::string(s.rbegin(), s.rend());
}

// Un entier tel qu'on l'affiche dans une base : 0x0FFF en hexadécimal (un nombre pair de chiffres,
// deux au moins), 0b0101_1010 en binaire (des groupes de quatre), le décimal sinon. L'éditeur
// l'affiche de même (intText, dans types.js).
// Un entier de tout type (0.39) : son motif a les bits de son type, -1 s'écrit 0xFF sur 8 bits.
template <typename T, std::enable_if_t<std::is_integral_v<T> && !std::is_same_v<T, bool>, int> = 0>
inline std::string shown_int(T x, int32_t base)
{
    if (base != 16 && base != 2) return to_string(x);
    std::string digits;
    {
        uint64_t u = static_cast<uint64_t>(static_cast<std::make_unsigned_t<T>>(x));
        const uint64_t b = static_cast<uint64_t>(base);
        do {
            const uint64_t d = u % b;
            digits.insert(digits.begin(), static_cast<char>(d < 10u ? '0' + d : 'A' + (d - 10u)));
            u /= b;
        } while (u != 0u);
    }
    const std::size_t step = base == 16 ? 2u : 4u;
    while (digits.size() % step != 0u) digits.insert(digits.begin(), '0');
    if (base == 16) return "0x" + digits;
    std::string grouped = "0b";
    for (std::size_t k = 0; k < digits.size(); ++k) {
        if (k != 0u && k % 4u == 0u) grouped += '_';
        grouped += digits[k];
    }
    return grouped;
}

template <typename T, std::enable_if_t<std::is_integral_v<T> && !std::is_same_v<T, bool>, int> = 0>
inline std::string shown_value(T x, int32_t base) { return shown_int(x, base); }

template <typename T>
inline std::string shown_value(const std::vector<T>& a, int32_t base)
{
    std::string s = "[";
    for (std::size_t k = 0; k < a.size(); ++k) s += (k ? ", " : "") + shown_value(a[k], base);
    return s + "]";
}

// Lecture d'un entier. Espaces admis autour, signe facultatif, « _ » admis entre deux chiffres.
// base 0 : décimal, ou hexadécimal avec le préfixe 0x, binaire avec 0b ; de 2 à 36 : cette base,
// dont le préfixe (0x, 0b, 0o) est admis. Hors du décimal, un nombre écrit sans signe est un motif
// de 32 bits : 0xFFFFFFFF vaut -1 ; avec un signe, c'est une valeur : -0x10 vaut -16. Faux si le
// texte n'est pas un entier ou ne tient pas sur 32 bits.
// L'éditeur lit les valeurs saisies de la même façon (parseInteger, dans types.js).
inline bool parse_i32(const std::string& text, int32_t& x, int32_t base = 0)
{
    if (base != 0 && (base < 2 || base > 36)) return false;
    std::size_t i = 0;
    std::size_t n = text.size();
    const auto blank = [](char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; };
    while (i < n && blank(text[i])) ++i;
    while (n > i && blank(text[n - 1])) --n;
    bool negative = false;
    const bool sign = i < n && (text[i] == '+' || text[i] == '-');
    if (sign) negative = text[i++] == '-';
    const auto prefixed = [&](char lower) {
        return n - i > 2 && text[i] == '0' && (text[i + 1] == lower || text[i + 1] == static_cast<char>(lower - 32));
    };
    if ((base == 0 || base == 16) && prefixed('x')) {
        base = 16;
        i += 2;
    } else if ((base == 0 || base == 2) && prefixed('b')) {
        base = 2;
        i += 2;
    } else if (base == 8 && prefixed('o')) {
        i += 2;
    } else if (base == 0) {
        base = 10;
    }
    uint64_t value = 0;
    bool digit = false;        // le dernier caractère lu est un chiffre
    bool separated = false;    // le dernier caractère lu est « _ »
    for (; i < n; ++i) {
        const char c = text[i];
        if (c == '_') {
            if (!digit) return false;
            digit = false;
            separated = true;
            continue;
        }
        const int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'z' ? c - 'a' + 10 : c >= 'A' && c <= 'Z' ? c - 'A' + 10 : 99;
        if (d >= base) return false;
        value = value * static_cast<uint64_t>(base) + static_cast<uint64_t>(d);
        if (value > 0xFFFFFFFFull) return false;
        digit = true;
        separated = false;
    }
    if (!digit || separated) return false;
    if (base == 10 || sign) {
        if (value > (negative ? 0x80000000ull : 0x7FFFFFFFull)) return false;
        x = static_cast<int32_t>(negative ? -static_cast<int64_t>(value) : static_cast<int64_t>(value));
        return true;
    }
    x = static_cast<int32_t>(value <= 0x7FFFFFFFull ? static_cast<int64_t>(value) : static_cast<int64_t>(value) - 4294967296LL);
    return true;
}

// --- UTF-8 ---

// Ajoute à « out » le caractère de code « cp » en UTF-8 ; un code invalide donne U+FFFD.
inline void append_utf8(std::string& out, uint32_t cp)
{
    if (cp > 0x10FFFFu || (cp >= 0xD800u && cp <= 0xDFFFu)) cp = 0xFFFDu;
    if (cp < 0x80u) {
        out += static_cast<char>(cp);
    } else if (cp < 0x800u) {
        out += static_cast<char>(0xC0u | (cp >> 6));
        out += static_cast<char>(0x80u | (cp & 0x3Fu));
    } else if (cp < 0x10000u) {
        out += static_cast<char>(0xE0u | (cp >> 12));
        out += static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu));
        out += static_cast<char>(0x80u | (cp & 0x3Fu));
    } else {
        out += static_cast<char>(0xF0u | (cp >> 18));
        out += static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu));
        out += static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu));
        out += static_cast<char>(0x80u | (cp & 0x3Fu));
    }
}

// Lit le caractère qui commence à l'octet i et avance i jusqu'au suivant. Une séquence invalide
// compte pour un caractère d'un octet, U+FFFD.
inline uint32_t next_char(const std::string& s, std::size_t& i)
{
    const unsigned char c = static_cast<unsigned char>(s[i]);
    const int more = c < 0x80u ? 0 : (c >> 5) == 0x6u ? 1 : (c >> 4) == 0xEu ? 2 : (c >> 3) == 0x1Eu ? 3 : -1;
    uint32_t cp = more == 0 ? c : more == 1 ? (c & 0x1Fu) : more == 2 ? (c & 0x0Fu) : (c & 0x07u);
    bool ok = more >= 0 && i + static_cast<std::size_t>(more) < s.size();
    for (int k = 1; ok && k <= more; ++k) {
        const unsigned char t = static_cast<unsigned char>(s[i + static_cast<std::size_t>(k)]);
        if ((t >> 6) != 0x2u) ok = false;
        cp = (cp << 6) | (t & 0x3Fu);
    }
    if (!ok || cp > 0x10FFFFu || (cp >= 0xD800u && cp <= 0xDFFFu)) {
        ++i;
        return 0xFFFDu;
    }
    i += static_cast<std::size_t>(more) + 1u;
    return cp;
}

// Nombre de caractères d'une chaîne UTF-8, comptés comme next_char les lit.
inline int32_t char_count(const std::string& s)
{
    int32_t n = 0;
    for (std::size_t i = 0; i < s.size() && n < (std::numeric_limits<int32_t>::max)(); ++n) next_char(s, i);
    return n;
}

// ----------------------------------------------------------------------------------------
// Verrous (0.29)
// ----------------------------------------------------------------------------------------

// Ce que des tâches se partagent : la console, où chaque ligne s'écrit d'un seul tenant ; l'entrée
// standard, où chaque demande et sa réponse vont ensemble ; le reste du système (environnement, heure
// locale, hasard) ; et les variables partagées (shared_get, shared_set).
enum class Lock { Console, Input, System, Shared };

#if defined(FLRT_TASKS)
// Des verrous récursifs : une demande garde l'entrée standard pendant qu'elle écrit son invite et lit
// la réponse, et une affectation de variable partagée peut appeler du code qui en lit une autre.
inline std::recursive_mutex& mutex_of(Lock which)
{
    static std::recursive_mutex mutexes[3];   // la console, la saisie, le système
    return mutexes[static_cast<int>(which)];
}

// Le verrou des variables partagées est suivi (0.34, « Qui attend quoi », plus bas) : on sait quel fil
// d'exécution le tient et lequel l'attend, ce qui permet de reconnaître un interblocage.
inline void lock_shared(const char* where);
inline void unlock_shared();

class Guard {
public:
    // where : « VI « Main », section exclusive n7 », pour le message d'un interblocage.
    explicit Guard(Lock which, const char* where = nullptr) : which_(which)
    {
        if (which_ == Lock::Shared) lock_shared(where);
        else mutex_of(which_).lock();
    }
    ~Guard()
    {
        if (which_ == Lock::Shared) unlock_shared();
        else mutex_of(which_).unlock();
    }
    Guard(const Guard&) = delete;
    Guard& operator=(const Guard&) = delete;

private:
    Lock which_;
};
#else
// Sans tâche, un seul fil d'exécution : rien à garder.
class Guard {
public:
    explicit Guard(Lock, const char* = nullptr) {}
    ~Guard() {}
    Guard(const Guard&) = delete;
    Guard& operator=(const Guard&) = delete;
};
#endif

// ----------------------------------------------------------------------------------------
// Affichage
// ----------------------------------------------------------------------------------------

inline void write_line(const std::string& s)
{
    const Guard guard(Lock::Console);   // une ligne d'un seul tenant, même écrite par des tâches
    std::fwrite(s.data(), 1, s.size(), stdout);
    std::fputc('\n', stdout);
    std::fflush(stdout);   // sortie immédiate, même redirigée vers un tube
}

template <typename T>
inline void print(const T& x) { write_line(to_string(x)); }

// Le texte d'une valeur de n'importe quel type (0.39, « Valeur en chaîne ») : celui qu'« Afficher » écrit. L'appel
// sans espace de noms trouve aussi le to_string d'un type du projet (fl_types.h) : le nom d'une valeur
// d'énumération, un cluster entre accolades.
template <typename T>
inline std::string text_of(const T& x) { return to_string(x); }

// Plusieurs valeurs, chacune de son type (« Afficher » étiré, 0.23) : à la suite, séparées d'une espace,
// comme le print de Python.
template <typename T, typename U, typename... More>
inline std::string to_string(const T& x, const U& y, const More&... more)
{
    std::string s = to_string(x) + ' ' + to_string(y);
    ((s += ' ', s += to_string(more)), ...);
    return s;
}

template <typename T, typename U, typename... More>
inline void print(const T& x, const U& y, const More&... more) { write_line(to_string(x, y, more...)); }

// Affichage d'une sortie du VI principal : « nom = valeur ».
template <typename T>
inline void show(const char* label, const T& x)
{
    write_line(std::string(label) + " = " + to_string(x));
}

// De même pour une sortie entière affichée dans une base : « masque = 0x0FFF ».
template <typename T>
inline void show_based(const char* label, const T& x, int32_t base)
{
    write_line(std::string(label) + " = " + shown_value(x, base));
}

// Arguments du programme, tels qu'ils ont été donnés, sans le nom du programme, en UTF-8 : main() les
// y range (voir Args), le bloc « Arguments du programme » les lit.
inline std::vector<std::string>& program_arguments()
{
    static std::vector<std::string> arguments;
    return arguments;
}

// Les options que le runtime a déjà prises sur la ligne de commande, par leur début : « --filaire-face= », par laquelle
// l'éditeur donne à un VI exécuté depuis sa face-avant le dossier de son exécution (fl_panel.h, 0.59). Elles ne sont ni
// des options du programme, ni de ses arguments : Args les écarte. Il le faut sous Windows, où Args ne lit pas argv, d'où
// la face-avant les a retirées, mais la ligne de commande entière, telle que Windows l'a reçue (0.60.1).
inline std::vector<std::string>& taken_options()
{
    static std::vector<std::string> prefixes;
    return prefixes;
}

// ----------------------------------------------------------------------------------------
// Arithmétique
// ----------------------------------------------------------------------------------------

// Quotient arrondi vers -infini ; division par zéro -> 0.
template <typename T>
inline T quotient(T x, T y)
{
    if (y == T(0)) return T(0);
    if constexpr (std::is_integral_v<T> && std::is_signed_v<T>) {
        if (y == T(-1)) return static_cast<T>(0u - static_cast<std::make_unsigned_t<T>>(x));
        T q = static_cast<T>(x / y);
        const T r = static_cast<T>(x % y);
        if (r != 0 && ((r < 0) != (y < 0))) --q;
        return q;
    } else if constexpr (std::is_integral_v<T>) {
        return static_cast<T>(x / y);   // sans signe (0.39) : la division entière arrondit déjà vers le bas
    } else {
        return std::floor(x / y);
    }
}

// Reste associé à quotient() (même signe que y) ; division par zéro -> x.
template <typename T>
inline T remainder(T x, T y)
{
    if (y == T(0)) return x;
    if constexpr (std::is_integral_v<T> && std::is_signed_v<T>) {
        if (y == T(-1)) return T(0);
        T r = static_cast<T>(x % y);
        if (r != 0 && ((r < 0) != (y < 0))) r = static_cast<T>(r + y);
        return r;
    } else if constexpr (std::is_integral_v<T>) {
        return static_cast<T>(x % y);
    } else {
        return x - y * std::floor(x / y);
    }
}

// Signe : -1, 0 ou 1 (0 aussi pour « pas un nombre ») ; 0 ou 1 pour un entier sans signe.
template <typename T>
inline T sign(T x)
{
    if constexpr (std::is_unsigned_v<T>) return static_cast<T>(x != T(0));
    else return static_cast<T>((x > T(0)) - (x < T(0)));
}

// Valeur ramenée entre deux limites. Des limites données à l'envers sont remises dans l'ordre.
template <typename T>
inline T clamped(T x, T low, T high)
{
    if (high < low) std::swap(low, high);
    return x < low ? low : (high < x ? high : x);
}

// Racine n-ième. Pour un nombre négatif, elle existe quand n est un entier impair : la racine
// cubique de -8 est -2. Sinon, le résultat n'est pas un nombre.
inline double nth_root(double x, double n)
{
    if (x < 0 && std::fabs(std::fmod(n, 2.0)) == 1.0) return -std::pow(-x, 1.0 / n);
    return std::pow(x, 1.0 / n);
}

#if defined(FLRT_COMPLEX)
// Complexe de module r et d'argument t (en radians) : r·(cos t + i·sin t), un module négatif compris
// (std::polar ne le garantit pas).
inline Complex from_polar(double r, double t)
{
    return Complex(r * std::cos(t), r * std::sin(t));
}
#endif

// --- Élément par élément ---
//
// Un bloc numérique appliqué à des tableaux : f reçoit un élément de chaque tableau, au même indice,
// et une valeur simple telle quelle. Le résultat a la forme des tableaux, et la taille du plus court,
// comme dans LabVIEW ; un tableau de tableaux se parcourt de même, rangée par rangée.
//     flrt::map_n([](double a, double b) -> double { return a + b; }, mesures, 0.5)
template <typename T>
struct is_vector : std::false_type {};
template <typename T, typename A>
struct is_vector<std::vector<T, A>> : std::true_type {};

template <typename T>
inline std::size_t map_size(const T&)
{
    return static_cast<std::size_t>(-1);
}
template <typename T>
inline std::size_t map_size(const std::vector<T>& v)
{
    return v.size();
}

template <typename T>
inline const T& map_item(const T& x, std::size_t)
{
    return x;
}
// Un élément d'un tableau : par référence, sauf pour std::vector<bool>, dont les éléments n'en ont pas.
template <typename T>
inline typename std::vector<T>::const_reference map_item(const std::vector<T>& v, std::size_t k)
{
    return v[k];
}

template <typename F, typename... A>
inline auto map_n(const F& f, const A&... a)
{
    if constexpr ((is_vector<A>::value || ...)) {
        std::size_t n = static_cast<std::size_t>(-1);
        ((n = (std::min)(n, map_size(a))), ...);
        using R = decltype(map_n(f, map_item(a, 0)...));
        std::vector<R> out;
        out.reserve(n);
        for (std::size_t k = 0; k < n; ++k) out.push_back(map_n(f, map_item(a, k)...));
        return out;
    } else {
        return f(a...);
    }
}

// ----------------------------------------------------------------------------------------
// Bits : l'entier vu comme son motif, en complément à deux. Tout se calcule sur des entiers non
// signés : un décalage d'autant de bits que le type en a, ou de signe contraire, reste défini. Le
// bit 0 est celui de poids faible. Depuis la 0.39, pour tout type d'entier, de 8 à 64 bits : le motif
// a les bits du type, et ce qui en sort est perdu.
// ----------------------------------------------------------------------------------------

inline uint32_t pattern_of(int32_t x) { return static_cast<uint32_t>(x); }

inline int32_t from_pattern(uint32_t u)
{
    return static_cast<int32_t>(u <= 0x7FFFFFFFu ? static_cast<int64_t>(u) : static_cast<int64_t>(u) - 4294967296LL);
}

// Le nombre de bits d'un type d'entier.
template <typename T>
constexpr int32_t bit_count() { return static_cast<int32_t>(std::numeric_limits<std::make_unsigned_t<T>>::digits); }

// Le motif d'un entier, complété de zéros jusqu'à 64 bits.
template <typename T>
inline uint64_t bits_of(T x) { return static_cast<uint64_t>(static_cast<std::make_unsigned_t<T>>(x)); }

// La valeur d'un entier portée à 64 bits, son signe étendu : pour le loger dans un entier plus large.
template <typename T>
inline uint64_t wide_bits(T x)
{
    if constexpr (std::is_signed_v<T>) return static_cast<uint64_t>(static_cast<int64_t>(x));
    else return static_cast<uint64_t>(x);
}

// L'entier dont le motif est fait des bits de poids faible de u.
template <typename T>
inline T from_bits(uint64_t u)
{
    using U = std::make_unsigned_t<T>;
    const U v = static_cast<U>(u);
    if constexpr (std::is_signed_v<T>) {
        const U top = static_cast<U>((std::numeric_limits<T>::max)());
        return v <= top ? static_cast<T>(v) : static_cast<T>(-static_cast<T>(static_cast<U>(~v)) - 1);
    } else {
        return v;
    }
}

// Masque des « width » bits de poids faible.
inline uint32_t low_bits(int32_t width)
{
    return width <= 0 ? 0u : width >= 32 ? 0xFFFFFFFFu : (1u << width) - 1u;
}
inline uint64_t low_mask(int32_t width)
{
    return width <= 0 ? uint64_t(0) : width >= 64 ? ~uint64_t(0) : (uint64_t(1) << width) - 1u;
}

// Décalage à gauche de n bits, vers la droite si n est négatif ; des zéros entrent.
template <typename T>
inline T shift_left(T x, int32_t n)
{
    const int32_t w = bit_count<T>();
    if (n <= -w || n >= w) return T(0);
    return from_bits<T>(n >= 0 ? bits_of(x) << n : bits_of(x) >> -n);
}

// Décalage à droite de n bits, vers la gauche si n est négatif. Entrent des zéros, ou des copies du
// bit de signe si keep_sign : -8 décalé de 1 donne alors -4. Un entier sans signe n'a pas de bit de
// signe : des zéros entrent toujours.
template <typename T>
inline T shift_right(T x, int32_t n, bool keep_sign)
{
    const int32_t w = bit_count<T>();
    if (n < 0) return n <= -w ? T(0) : shift_left(x, -n);
    if (n == 0) return x;
    const bool fill = keep_sign && std::is_signed_v<T> && ((bits_of(x) >> (w - 1)) & 1u) != 0u;
    if (n >= w) return fill ? from_bits<T>(~uint64_t(0)) : T(0);
    const uint64_t u = bits_of(x) >> n;
    return from_bits<T>(fill ? u | (~uint64_t(0) << (w - n)) : u);
}

// Rotation de n bits vers la gauche, vers la droite si n est négatif : ce qui sort d'un côté
// rentre de l'autre.
template <typename T>
inline T rotated(T x, int32_t n)
{
    const int32_t w = bit_count<T>();
    const int32_t k = ((n % w) + w) % w;
    if (k == 0) return x;
    return from_bits<T>((bits_of(x) << k) | (bits_of(x) >> (w - k)));
}

// Champ de « width » bits à partir du bit « pos » ; 0 si pos est hors du type.
template <typename T>
inline T bit_field(T x, int32_t pos, int32_t width)
{
    if (pos < 0 || pos >= bit_count<T>()) return T(0);
    return from_bits<T>((bits_of(x) >> pos) & low_mask(width));
}

// x dont le champ de « width » bits à partir du bit « pos » est remplacé par les bits de poids faible
// de « value », un entier de n'importe quel type. Hors du type, ou d'une largeur nulle, x tel quel.
template <typename T, typename V>
inline T with_bit_field(T x, V value, int32_t pos, int32_t width)
{
    if (pos < 0 || pos >= bit_count<T>() || width <= 0) return x;
    const uint64_t mask = low_mask(width) << pos;
    return from_bits<T>((bits_of(x) & ~mask) | ((wide_bits(value) << pos) & mask));
}

template <typename T>
inline bool bit_set(T x, int32_t pos) { return pos >= 0 && pos < bit_count<T>() && ((bits_of(x) >> pos) & 1u) != 0u; }

template <typename T>
inline T with_bit(T x, int32_t pos, bool on)
{
    if (pos < 0 || pos >= bit_count<T>()) return x;
    return from_bits<T>(on ? bits_of(x) | (uint64_t(1) << pos) : bits_of(x) & ~(uint64_t(1) << pos));
}

template <typename T>
inline T toggled_bit(T x, int32_t pos)
{
    return pos < 0 || pos >= bit_count<T>() ? x : from_bits<T>(bits_of(x) ^ (uint64_t(1) << pos));
}

template <typename T>
inline int32_t ones_count(T x)
{
    int32_t n = 0;
    for (uint64_t u = bits_of(x); u != 0u; u &= u - 1u) ++n;
    return n;
}

// Lecture d'un entier de n'importe quel type (0.39), comme parse_i32 lit un entier de 32 bits : espaces admis
// autour, signe facultatif, « _ » entre deux chiffres, 0x et 0b. Hors du décimal, un nombre écrit sans signe
// est un motif, de la largeur du type : 0xFF vaut -1 sur 8 bits signés ; avec un signe, ou en décimal, c'est
// une valeur. Faux si le texte n'est pas un entier ou ne tient pas dans le type.
template <typename T>
inline bool parse_int(const std::string& text, T& x, int32_t base = 0)
{
    if (base != 0 && (base < 2 || base > 36)) return false;
    std::size_t i = 0;
    std::size_t n = text.size();
    const auto blank = [](char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; };
    while (i < n && blank(text[i])) ++i;
    while (n > i && blank(text[n - 1])) --n;
    bool negative = false;
    const bool sign = i < n && (text[i] == '+' || text[i] == '-');
    if (sign) negative = text[i++] == '-';
    const auto prefixed = [&](char lower) {
        return n - i > 2 && text[i] == '0' && (text[i + 1] == lower || text[i + 1] == static_cast<char>(lower - 32));
    };
    if ((base == 0 || base == 16) && prefixed('x')) {
        base = 16;
        i += 2;
    } else if ((base == 0 || base == 2) && prefixed('b')) {
        base = 2;
        i += 2;
    } else if (base == 8 && prefixed('o')) {
        i += 2;
    } else if (base == 0) {
        base = 10;
    }
    uint64_t value = 0;
    bool digit = false;        // le dernier caractère lu est un chiffre
    bool separated = false;    // le dernier caractère lu est « _ »
    for (; i < n; ++i) {
        const char c = text[i];
        if (c == '_') {
            if (!digit) return false;
            digit = false;
            separated = true;
            continue;
        }
        const int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'z' ? c - 'a' + 10 : c >= 'A' && c <= 'Z' ? c - 'A' + 10 : 99;
        if (d >= base) return false;
        if (value > (~uint64_t(0) - static_cast<uint64_t>(d)) / static_cast<uint64_t>(base)) return false;
        value = value * static_cast<uint64_t>(base) + static_cast<uint64_t>(d);
        digit = true;
        separated = false;
    }
    if (!digit || separated) return false;
    const uint64_t all = low_mask(bit_count<T>());   // le plus grand motif du type
    if (value > all) return false;
    if (base == 10 || sign) {
        if constexpr (std::is_signed_v<T>) {
            const uint64_t top = all >> 1;   // la plus grande valeur positive
            if (value > (negative ? top + 1u : top)) return false;
            x = from_bits<T>(negative ? uint64_t(0) - value : value);
        } else {
            if (negative && value != 0u) return false;
            x = from_bits<T>(value);
        }
        return true;
    }
    x = from_bits<T>(value);
    return true;
}

// Octet k (0 : poids faible, 3 : poids fort), de 0 à 255.
inline int32_t byte_of(int32_t x, int32_t k)
{
    return k < 0 || k > 3 ? 0 : static_cast<int32_t>((pattern_of(x) >> (8 * k)) & 0xFFu);
}

// Entier fait de quatre octets, du poids fort au poids faible ; seuls les 8 bits de poids faible de
// chacun comptent.
inline int32_t from_bytes(int32_t b3, int32_t b2, int32_t b1, int32_t b0)
{
    return from_pattern(((pattern_of(b3) & 0xFFu) << 24) | ((pattern_of(b2) & 0xFFu) << 16) | ((pattern_of(b1) & 0xFFu) << 8) |
                        (pattern_of(b0) & 0xFFu));
}

// Nombre aléatoire uniforme dans [0, 1[ : générateur splitmix64, graine tirée de l'horloge.
inline double random01()
{
    const Guard guard(Lock::System);
    static uint64_t state =
        static_cast<uint64_t>(std::chrono::steady_clock::now().time_since_epoch().count()) ^ 0x9E3779B97F4A7C15ull;
    state += 0x9E3779B97F4A7C15ull;
    uint64_t z = state;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    z ^= z >> 31;
    return static_cast<double>(z >> 11) * (1.0 / 9007199254740992.0);
}

// ----------------------------------------------------------------------------------------
// Tableaux : std::vector<T>. Aucun accès hors limites : lire en dehors d'un tableau donne la
// valeur par défaut du type (0, faux, chaîne vide, tableau vide), y écrire ne fait rien.
// ----------------------------------------------------------------------------------------

// Paramètre dont le type suit celui du tableau au lieu d'être déduit de l'argument.
template <typename T>
struct same { using type = T; };

template <typename T>
inline int32_t size(const std::vector<T>& a)
{
    const std::size_t limit = static_cast<std::size_t>((std::numeric_limits<int32_t>::max)());
    return static_cast<int32_t>(a.size() < limit ? a.size() : limit);
}

// Plus petit de plusieurs entiers : nombre d'itérations d'une boucle For qui indexe des tableaux.
template <typename... Rest>
inline int32_t fewest(int32_t first, Rest... rest)
{
    int32_t m = first;
    ((m = static_cast<int32_t>(rest) < m ? static_cast<int32_t>(rest) : m), ...);
    return m;
}

template <typename T>
inline T at(const std::vector<T>& a, int32_t i)
{
    if (i < 0 || static_cast<std::size_t>(i) >= a.size()) return T{};
    return a[static_cast<std::size_t>(i)];
}

// « Écrire l'argument suivant » (0.22), sous la forme tableau ou le modèle variadique : l'élément de rang i
// de la sortie répétable, que le tableau s'allonge pour recevoir s'il le faut.
template <typename T>
inline void put(std::vector<T>& a, int32_t i, const typename same<T>::type& x)
{
    if (i < 0) return;
    if (static_cast<std::size_t>(i) >= a.size()) a.resize(static_cast<std::size_t>(i) + 1);
    a[static_cast<std::size_t>(i)] = x;
}

// Liste variable du C (0.22) : va_end à la sortie du VI, qu'il en sorte normalement ou sur une erreur.
class VaEnd {
public:
    explicit VaEnd(va_list& list) : list_(list) {}
    ~VaEnd() { va_end(list_); }
    VaEnd(const VaEnd&) = delete;
    VaEnd& operator=(const VaEnd&) = delete;

private:
    va_list& list_;
};

template <typename T>
inline std::vector<T> replaced(std::vector<T> a, int32_t i, const typename same<T>::type& x)
{
    if (i >= 0 && static_cast<std::size_t>(i) < a.size()) a[static_cast<std::size_t>(i)] = x;
    return a;
}

template <typename T>
inline std::vector<T> appended(std::vector<T> a, const typename same<T>::type& x)
{
    a.push_back(x);
    return a;
}

template <typename T>
inline std::vector<T> joined(std::vector<T> a, const std::vector<T>& b)
{
    a.insert(a.end(), b.begin(), b.end());
    return a;
}

// Trois tableaux et plus : à la suite, de gauche à droite.
template <typename T, typename... More>
inline std::vector<T> joined(std::vector<T> a, const std::vector<T>& b, const std::vector<T>& c, const More&... more)
{
    a.insert(a.end(), b.begin(), b.end());
    return joined(std::move(a), c, more...);
}

// Sous-tableau de « count » éléments à partir de « start », ramené dans les limites du tableau.
template <typename T>
inline std::vector<T> subset(const std::vector<T>& a, int32_t start, int32_t count)
{
    const std::ptrdiff_t n = static_cast<std::ptrdiff_t>(a.size());
    std::ptrdiff_t first = start < 0 ? 0 : start;
    if (first > n) first = n;
    std::ptrdiff_t len = count < 0 ? 0 : count;
    if (len > n - first) len = n - first;
    return std::vector<T>(a.begin() + first, a.begin() + first + len);
}

template <typename T>
inline std::vector<T> filled(int32_t n, const T& x)
{
    return std::vector<T>(n > 0 ? static_cast<std::size_t>(n) : 0, x);
}

// start, start + step, start + 2 step… : n valeurs.
inline std::vector<double> ramp(double start, double step, int32_t n)
{
    std::vector<double> a;
    for (int32_t k = 0; k < n; ++k) a.push_back(start + step * static_cast<double>(k));
    return a;
}

// Somme ; dans le type des éléments, et pour un entier, qui reboucle comme les autres opérations (0.39). Un
// entier se somme dans le type sans signe de même taille, qui reboucle par définition : rien n'y dépend de -fwrapv.
template <typename T>
inline T sum(const std::vector<T>& a)
{
    if constexpr (std::is_integral_v<T> && !std::is_same_v<T, bool>) {
        using U = std::make_unsigned_t<T>;
        U s = 0;
        for (const T& x : a) s = static_cast<U>(s + static_cast<U>(x));
        return static_cast<T>(s);
    } else {
        T s{};
        for (const T& x : a) s = static_cast<T>(s + x);
        return s;
    }
}

// Moyenne ; 0 pour un tableau vide.
template <typename T>
inline double mean(const std::vector<T>& a)
{
    if (a.empty()) return 0.0;
    double s = 0.0;
    for (const T& x : a) s += static_cast<double>(x);
    return s / static_cast<double>(a.size());
}

#if defined(FLRT_COMPLEX)
// Moyenne de complexes : un complexe ; 0 pour un tableau vide.
inline Complex mean(const std::vector<Complex>& a)
{
    if (a.empty()) return Complex();
    Complex s;
    for (const Complex& x : a) s += x;
    return s / static_cast<double>(a.size());
}
#endif

// Ordre des valeurs, les « pas un nombre » rangés à la fin : un tri reste défini quoi qu'il arrive.
template <typename T>
inline bool before(const T& x, const T& y)
{
    if constexpr (std::is_floating_point_v<T>) return x < y || (std::isnan(y) && !std::isnan(x));
    else return x < y;
}

// Indice du plus grand et du plus petit élément (le premier en cas d'égalité) ; -1 pour un tableau vide.
template <typename T>
inline int32_t index_of_max(const std::vector<T>& a)
{
    if (a.empty()) return -1;
    std::size_t best = 0;
    for (std::size_t k = 1; k < a.size(); ++k)
        if (before(a[best], a[k])) best = k;
    return static_cast<int32_t>(best);
}

template <typename T>
inline int32_t index_of_min(const std::vector<T>& a)
{
    if (a.empty()) return -1;
    std::size_t best = 0;
    for (std::size_t k = 1; k < a.size(); ++k)
        if (before(a[k], a[best])) best = k;
    return static_cast<int32_t>(best);
}

template <typename T>
inline std::vector<T> sorted(std::vector<T> a)
{
    std::sort(a.begin(), a.end(), [](const T& x, const T& y) { return before(x, y); });
    return a;
}

template <typename T>
inline std::vector<T> reversed(std::vector<T> a)
{
    std::reverse(a.begin(), a.end());
    return a;
}

// Indice de la première occurrence de x ; -1 si le tableau ne la contient pas.
template <typename T>
inline int32_t index_of(const std::vector<T>& a, const typename same<T>::type& x)
{
    for (std::size_t k = 0; k < a.size(); ++k)
        if (a[k] == x) return static_cast<int32_t>(k);
    return -1;
}

// Tous les éléments sont-ils vrais ? Vrai pour un tableau vide, comme « Et » sans entrée fausse.
inline bool all_true(const std::vector<bool>& a)
{
    for (const bool x : a)
        if (!x) return false;
    return true;
}

// L'un au moins des éléments est-il vrai ? Faux pour un tableau vide.
inline bool any_true(const std::vector<bool>& a)
{
    for (const bool x : a)
        if (x) return true;
    return false;
}

#if defined(FLRT_TASKS)
// Ce que chaque fil d'exécution a à lui, un T par fil : construit à son premier usage, détruit quand le fil finit.
//
// C'est le travail d'un « thread_local », mais MinGW-w64 le fait mal : à la fin d'un fil, il rend la mémoire de ces objets, puis
// appelle leurs destructeurs. Un fil qui la reprend entre les deux, et le premier détruit n'importe quoi : un programme à tâches
// ou à boucle parallèle plantait ainsi de temps en temps, ou se bloquait (vu le 31 décembre 2026 sur le PC de l'utilisateur).
// L'objet est donc sur le tas, et une clé de fil à nous le détruit. Un « thread_local » sans destructeur, un nombre ou un
// pointeur, n'a pas ce défaut.
template <typename T>
inline T& per_thread()
{
#if defined(__MINGW32__) && defined(__GLIBCXX__)
    static const __gthread_key_t key = [] {
        __gthread_key_t made{};
        if (__gthread_key_create(&made, [](void* mine) { delete static_cast<T*>(mine); }) != 0) throw std::bad_alloc();
        return made;
    }();
    T* mine = static_cast<T*>(__gthread_getspecific(key));
    if (!mine) {
        mine = new T();
        __gthread_setspecific(key, mine);
    }
    return *mine;
#else
    thread_local T mine;
    return mine;
#endif
}
#endif

// ----------------------------------------------------------------------------------------
// Arrêt des tâches (0.33)
// ----------------------------------------------------------------------------------------

// Un jeton d'arrêt : ce que « Demander l'arrêt » lève, et que lisent, dans la tâche qui l'a reçu, ses
// boucles While et cadencées (elles finissent leur tour, puis s'arrêtent) et ses attentes (elles
// tournent court). Les copies d'un jeton désignent le même. Chaque fil d'exécution a le sien, celui de sa
// tâche, que les sous-VI qu'il appelle voient aussi ; le fil du VI principal n'en a pas.
#if defined(FLRT_TASKS)
struct StopState {
    std::string name;                 // « arrêt général » : pour les messages ; vide s'il n'en a pas
    std::atomic<bool> stopped{false};
    std::mutex mutex;
    std::condition_variable wake;     // réveille les attentes du jeton (wait_ms, cadence)
};
// Les attentes sans délai que ce jeton va faire tourner court ne comptent plus parmi les fils bloqués
// (0.34, « Qui attend quoi », plus bas).
inline void stop_roused(const StopState* stop);
#else
struct StopState {
    std::string name;
    bool stopped = false;
};
#endif

class StopToken {
public:
    StopToken() = default;
    static StopToken make(const std::string& name = std::string())
    {
        StopToken t;
        t.state_ = std::make_shared<StopState>();
        t.state_->name = name;
        return t;
    }
    explicit StopToken(std::shared_ptr<StopState> state) : state_(std::move(state)) {}

    bool valid() const { return state_ != nullptr; }
    const std::shared_ptr<StopState>& state() const { return state_; }
    bool requested() const
    {
#if defined(FLRT_TASKS)
        return state_ && state_->stopped.load();
#else
        return state_ && state_->stopped;
#endif
    }
    void request() const
    {
        if (!state_) return;
#if defined(FLRT_TASKS)
        {
            const std::lock_guard<std::mutex> lock(state_->mutex);
            state_->stopped = true;
        }
        state_->wake.notify_all();
        stop_roused(state_.get());
#else
        state_->stopped = true;
#endif
    }

#if defined(FLRT_TASKS)
    // Attend jusqu'à cet instant, ou jusqu'à l'arrêt : vrai si l'arrêt est demandé.
    bool sleep_until(std::chrono::steady_clock::time_point due) const
    {
        std::unique_lock<std::mutex> lock(state_->mutex);
        return state_->wake.wait_until(lock, due, [this] { return state_->stopped.load(); });
    }
#endif

private:
    std::shared_ptr<StopState> state_;
};

// Le jeton du fil d'exécution en cours : celui de sa tâche ; aucun hors de toute tâche.
inline StopToken& current_stop()
{
#if defined(FLRT_TASKS)
    return per_thread<StopToken>();
#else
    static StopToken token;
    return token;
#endif
}

// La tâche en cours est-elle priée de s'arrêter ? (« Arrêt demandé ? », et les boucles d'un projet qui a
// des jetons d'arrêt.)
inline bool stop_requested() { return current_stop().requested(); }

inline std::string to_string(const StopToken& t)
{
    if (!t.valid()) return "jeton d'arrêt non créé";
    const std::string name = t.state()->name.empty() ? std::string("jeton d'arrêt") : "jeton d'arrêt « " + t.state()->name + " »";
    return name + (t.requested() ? ", arrêt demandé" : "");
}

// ----------------------------------------------------------------------------------------
// Temps
// ----------------------------------------------------------------------------------------

inline void wait_ms(int32_t ms)
{
    if (ms <= 0) return;
#if defined(FLRT_TASKS)
    // Dans une tâche qui a un jeton d'arrêt, l'attente tourne court quand l'arrêt est demandé (0.33).
    const StopToken stop = current_stop();
    if (stop.valid()) {
        stop.sleep_until(std::chrono::steady_clock::now() + std::chrono::milliseconds(ms));
        return;
    }
#endif
#if defined(_WIN32)
    Sleep(static_cast<unsigned long>(ms));
#else
    struct timespec ts;
    ts.tv_sec = ms / 1000;
    ts.tv_nsec = static_cast<long>(ms % 1000) * 1000000L;
    nanosleep(&ts, nullptr);
#endif
}

// Millisecondes écoulées depuis le premier appel.
inline int32_t tick_ms()
{
    static const auto t0 = std::chrono::steady_clock::now();
    const auto dt = std::chrono::steady_clock::now() - t0;
    return static_cast<int32_t>(std::chrono::duration_cast<std::chrono::milliseconds>(dt).count());
}

// Cadence d'une boucle cadencée : elle tient le compte des tours et fait commencer chacun à son
// échéance. Les échéances se comptent depuis le départ et non depuis la fin du tour précédent : la
// durée du contenu ne décale pas la cadence, et rien ne dérive.
//
//   flrt::Pacer cadence;
//   for (;;) {
//       ...                                  // le contenu du tour
//       if (arret) break;
//       if (remise_a_zero) cadence.restart();
//       if (cadence.done(n)) break;          // n tours ont eu lieu
//       cadence.wait(periode_ms);            // jusqu'à l'échéance du tour suivant
//   }
//
// Quand le contenu dure plus que la période, le tour suivant commence aussitôt, late() le signale,
// et la cadence repart de cet instant : les tours manqués ne sont pas rattrapés en rafale.
class Pacer {
    using clock = std::chrono::steady_clock;

public:
    Pacer() : origin_(clock::now()), due_(origin_)
    {
        // Ce qu'on suppose avant d'avoir rien mesuré : sous Windows, un battement d'horloge de 16 ms ;
        // ailleurs, des sommeils qui dépassent l'heure demandée de 0,1 ms.
#if defined(_WIN32)
        reset(std::chrono::milliseconds(16));
#else
        reset(std::chrono::microseconds(100));
#endif
    }

    // Numéro du tour en cours, depuis le départ ou la dernière remise à zéro.
    int32_t turn() const { return turn_; }
    // Instant prévu du début du tour en cours, en millisecondes depuis le tour 0. C'est aussi son
    // instant réel, à la précision de l'attente près, tant que la boucle n'est pas en retard.
    double elapsed_ms() const { return std::chrono::duration<double, std::milli>(due_ - origin_).count(); }
    // Le tour en cours a commencé en retard : le contenu du précédent a dépassé la période.
    bool late() const { return late_; }

    // Le tour suivant sera le tour 0, et le temps écoulé repartira de zéro. La cadence ne change pas.
    void restart() { restart_ = true; }
    // Vrai quand le tour en cours est le dernier de « turns » tours.
    bool done(int32_t turns) const { return !restart_ && next_index(turn_) >= turns; }

    // Fin d'un tour : attend l'échéance du suivant. Dans une tâche priée de s'arrêter (0.33), l'attente
    // tourne court.
    void wait(double period_ms)
    {
        clock::time_point due = due_ + span(period_ms);
        const clock::time_point now = clock::now();
        if (now >= due) {
            late_ = period_ms > 0;
            due = now;
        } else {
            late_ = false;
            if (!pause_until(due)) due = clock::now();
        }
        due_ = due;
        if (restart_) {
            turn_ = 0;
            origin_ = due_;
            restart_ = false;
        } else {
            turn_ = next_index(turn_);
        }
    }

private:
    // Attend l'échéance, sauf si la tâche est priée de s'arrêter : faux alors. Avec un jeton d'arrêt, le gros
    // de l'attente se fait sur le jeton, qui la réveille ; la fin, précise, comme sans jeton.
    bool pause_until(clock::time_point due)
    {
#if defined(FLRT_TASKS)
        const StopToken stop = current_stop();
        if (stop.valid()) {
            const clock::time_point coarse = due - std::chrono::milliseconds(20);
            if (clock::now() < coarse && stop.sleep_until(coarse)) return false;
            if (stop.requested()) return false;
        }
#endif
        sleep_until(due);
        return true;
    }

    // Durée d'une période : rien pour une valeur négative ou qui n'est pas un nombre, trois ans au plus.
    static clock::duration span(double ms)
    {
        if (!(ms > 0)) return clock::duration::zero();
        return std::chrono::duration_cast<clock::duration>(std::chrono::duration<double, std::milli>((std::min)(ms, 1.0e11)));
    }

#if defined(_WIN32)
    // Attend un instant précis. Sous Windows, un fil endormi ne se réveille que sur un battement de
    // l'horloge du système : toutes les 15,6 ms, à moins qu'un programme n'en ait demandé de plus
    // rapprochés. On dort donc tant qu'il reste plus d'un battement, et l'on finit par une attente
    // active, qui rend la main aux autres fils sans dormir. La durée d'un battement se mesure : c'est
    // celle d'un sommeil de 1 ms demandé au réveil d'un autre, donc juste après un battement.
    void sleep_until(clock::time_point due)
    {
        bool measured = false;
        bool on_tick = false;       // on sort d'un sommeil, donc d'un battement
        for (;;) {
            const clock::time_point now = clock::now();
            if (now >= due) break;
            const clock::duration left = due - now;
            if (left <= margin_) {
                Sleep(0);
                on_tick = false;
                continue;
            }
            // Un sommeil peut durer un battement de plus que demandé : un long sommeil garde donc deux
            // marges devant lui, et le plus court, de 1 ms, une seule. Une heure au plus à la fois.
            const long long spare = std::chrono::duration_cast<std::chrono::milliseconds>(left - margin_ - margin_).count();
            const long long ms = (std::min)((std::max)(spare, 1LL), 3600000LL);
            Sleep(static_cast<unsigned long>(ms));
            const clock::duration extra = clock::now() - now - std::chrono::milliseconds(ms - 1);
            if (on_tick && ms == 1) {
                learn(extra);       // une vraie mesure du battement
                measured = true;
            } else if (extra > tick_) {
                learn(extra);       // ce sommeil a débordé davantage : le battement vaut au moins cela
                // Juste après un oubli (voir plus bas), c'est que la marge oubliée était la bonne : on
                // attendra deux fois plus longtemps avant de l'oublier de nouveau.
                if (since_forget_ < 4 && patience_ < (1 << 20)) patience_ *= 2;
            }
            on_tick = true;
        }
        // Un réveil très retardé, une seule fois, suffit à gonfler la marge ; et tant qu'elle dépasse ce
        // qui reste de la période, aucune mesure ne vient la ramener. Après quelques tours sans mesure,
        // une marge plus large que celle du départ est donc oubliée.
        if (since_forget_ < 1000) ++since_forget_;
        if (measured) {
            stale_ = 0;
            patience_ = 32;
        } else {
            if (stale_ < patience_) ++stale_;
            if (stale_ >= patience_ && tick_ > std::chrono::milliseconds(16)) {
                reset(std::chrono::milliseconds(16));
                since_forget_ = 0;
            }
        }
    }

    // Retient la durée d'un battement. La marge suit le plus long des huit derniers, élargi d'un
    // huitième, entre 1 ms et 50 ms : de quoi couvrir un système où le plus court des sommeils
    // durerait deux battements, sans laisser un à-coup isolé occuper le processeur longtemps.
    void learn(clock::duration tick)
    {
        sample_[slot_] = tick;
        slot_ = (slot_ + 1) % 8;
        tick_ = clock::duration::zero();
        for (const clock::duration d : sample_) tick_ = (std::max)(tick_, d);
        const clock::duration least = std::chrono::milliseconds(1);
        const clock::duration most = std::chrono::milliseconds(50);
        margin_ = (std::min)((std::max)(tick_ + tick_ / 8, least), most);
    }

    void reset(clock::duration guess)
    {
        for (clock::duration& d : sample_) d = guess;
        stale_ = 0;
        learn(guess);
    }
#else
    // Attend un instant précis. Un sommeil ne se réveille jamais en avance mais toujours un peu en
    // retard : on dort donc jusqu'un peu avant l'heure, de ce dont les derniers sommeils l'ont dépassée,
    // et l'on finit par une attente active, qui rend la main aux autres fils sans dormir.
    void sleep_until(clock::time_point due)
    {
        bool slept = false;
        for (;;) {
            const clock::time_point now = clock::now();
            if (now >= due) break;
            const clock::time_point asked = due - margin_;
            const auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(asked - now).count();
            if (ns < 1000) {            // trop court pour que le système sache l'attendre
                sched_yield();
                continue;
            }
            struct timespec ts;
            ts.tv_sec = static_cast<time_t>(ns / 1000000000);
            ts.tv_nsec = static_cast<long>(ns % 1000000000);
            nanosleep(&ts, nullptr);
            slept = true;
            const clock::time_point woke = clock::now();
            learn(woke > asked ? woke - asked : clock::duration::zero());
        }
        // Une marge devenue plus longue que la période interdit tout sommeil, donc toute nouvelle mesure.
        // Elle ne peut venir que d'à-coups passagers : on l'oublie au bout de quelques tours sans sommeil.
        if (slept) stale_ = 0;
        else if (++stale_ >= 32) reset(std::chrono::microseconds(100));
    }

    // Retient le dépassement d'un sommeil. La marge suit les huit derniers : le deuxième plus long,
    // pour qu'un à-coup isolé ne compte pas, élargi de moitié, entre 0,1 ms et 20 ms. Assez pour arriver
    // à l'heure, sans occuper le processeur plus qu'il ne faut.
    void learn(clock::duration over)
    {
        sample_[slot_] = over;
        slot_ = (slot_ + 1) % 8;
        clock::duration first = clock::duration::zero();
        clock::duration second = clock::duration::zero();
        for (const clock::duration d : sample_) {
            if (d > first) {
                second = first;
                first = d;
            } else if (d > second) {
                second = d;
            }
        }
        const clock::duration least = std::chrono::microseconds(100);
        const clock::duration most = std::chrono::milliseconds(20);
        margin_ = (std::min)((std::max)(second + second / 2, least), most);
    }

    void reset(clock::duration guess)
    {
        for (clock::duration& d : sample_) d = guess;
        stale_ = 0;
        learn(guess);
    }
#endif

    clock::time_point origin_;      // début du tour 0
    clock::time_point due_;         // échéance du tour en cours
    clock::duration sample_[8];     // dernières mesures : des battements sous Windows, des dépassements ailleurs
    clock::duration margin_{};      // ce qu'on garde devant soi en s'endormant
    std::size_t slot_ = 0;
#if defined(_WIN32)
    clock::duration tick_{};        // durée d'un battement de l'horloge du système
    int patience_ = 32;             // attentes sans mesure au bout desquelles une marge gonflée s'oublie
    int since_forget_ = 1000;       // attentes écoulées depuis le dernier oubli, plafonnées
#endif
    int stale_ = 0;                 // attentes de suite passées sans rien mesurer
    int32_t turn_ = 0;
    bool late_ = false;
    bool restart_ = false;
};

// ----------------------------------------------------------------------------------------
// Erreurs
// ----------------------------------------------------------------------------------------

// Une erreur levée par le diagramme (bloc « Lever une erreur ») ou par un bloc C++ du projet :
//     throw flrt::Error(12, "pas de réponse de l'alimentation");
// Elle interrompt ce qui s'exécutait et remonte, de VI en VI, jusqu'à la première structure de
// gestion d'erreur qui l'attrape. Si aucune ne le fait, le programme s'arrête en l'affichant.
class Error : public std::runtime_error {
public:
    Error(int32_t code_, const std::string& message_, const std::string& origin_ = std::string())
        : std::runtime_error(message_), code(code_), message(message_), origin(origin_)
    {
    }

    int32_t code;          // au choix de qui lève l'erreur
    std::string message;
    std::string origin;    // d'où elle vient : « VI « Mesure », bloc n7 » ; vide si on ne le sait pas
};

// L'erreur en cours de traitement, quelle que soit sa nature : à n'appeler que dans un bloc catch.
// Une exception C++ qui n'est pas une flrt::Error porte le code -1 et son propre message.
inline Error current_error()
{
    try {
        throw;
    } catch (const Error& e) {
        return e;
    } catch (const std::exception& e) {
        return Error(-1, e.what());
    } catch (...) {
        return Error(-1, "erreur inconnue");
    }
}

#if defined(FLRT_DICT)
// ----------------------------------------------------------------------------------------
// Dictionnaires (0.56)
// ----------------------------------------------------------------------------------------

// Un dictionnaire est un std::map : des entrées, une par clé, rangées par clé, une chaîne (dans l'ordre de ses octets) ou un
// entier. Comme un tableau, il passe par valeur : un bloc qui le modifie en rend un autre, et celui qu'il a reçu ne change pas.
// La clé et la valeur reçues se convertissent au type du dictionnaire : elles ne fixent pas ses types (key_type, mapped_type).

constexpr int32_t kDictSizes = -5;   // « Construire un dictionnaire » : pas autant de clés que de valeurs

// « 1 clé », « 3 clés » ; « 0 valeur ».
inline std::string dict_count(std::size_t n, const char* one, const char* many)
{
    return std::to_string(n) + " " + (n > 1 ? many : one);
}

// « Construire un dictionnaire » : la clé de rang k reçoit la valeur de rang k ; une clé répétée garde la dernière.
template <typename K, typename V>
inline std::map<K, V> dict_from(const std::vector<K>& keys, const std::vector<V>& values, const std::string& where = std::string())
{
    if (keys.size() != values.size())
        throw Error(kDictSizes,
                    "construire un dictionnaire : " + dict_count(keys.size(), "clé", "clés") + " pour " + dict_count(values.size(), "valeur", "valeurs") +
                        " (il en faut autant)",
                    where);
    std::map<K, V> d;
    for (std::size_t k = 0; k < keys.size(); ++k) {
        const V x = values[k];   // copie : un tableau de booléens ne donne pas de vraie référence
        d.insert_or_assign(keys[k], x);
    }
    return d;
}

// « Chercher dans le dictionnaire » : la valeur de la clé, et found vrai ; la valeur par défaut, et found faux, si elle n'y est pas.
template <typename K, typename V>
inline V dict_get(const std::map<K, V>& d, const typename std::map<K, V>::key_type& key, const typename std::map<K, V>::mapped_type& fallback,
                  bool& found)
{
    const auto it = d.find(key);
    found = it != d.end();
    return found ? it->second : fallback;
}

// « Contient la clé ? »
template <typename K, typename V>
inline bool dict_has(const std::map<K, V>& d, const typename std::map<K, V>::key_type& key)
{
    return d.find(key) != d.end();
}

// « Taille du dictionnaire » : son nombre d'entrées.
template <typename K, typename V>
inline int32_t dict_size(const std::map<K, V>& d)
{
    return static_cast<int32_t>((std::min)(d.size(), static_cast<std::size_t>((std::numeric_limits<int32_t>::max)())));
}

// « Clés et valeurs » : deux tableaux, dans l'ordre des clés ; la valeur de rang k est celle de la clé de rang k.
template <typename K, typename V>
inline void dict_split(const std::map<K, V>& d, std::vector<K>& keys, std::vector<V>& values)
{
    std::vector<K> ks;
    std::vector<V> vs;
    ks.reserve(d.size());
    vs.reserve(d.size());
    for (const auto& entry : d) {
        ks.push_back(entry.first);
        vs.push_back(entry.second);
    }
    keys = std::move(ks);
    values = std::move(vs);
}

// « Insérer dans le dictionnaire » : le dictionnaire, où la clé a cette valeur ; replaced dit si elle en avait déjà une.
template <typename K, typename V>
inline std::map<K, V> dict_with(std::map<K, V> d, const typename std::map<K, V>::key_type& key, const typename std::map<K, V>::mapped_type& value,
                                bool& replaced)
{
    replaced = !d.insert_or_assign(key, value).second;
    return d;
}

// « Retirer du dictionnaire » : le dictionnaire sans la clé ; removed dit si elle y était, value rend sa valeur (celle du
// type, vide ou nulle, sinon).
template <typename K, typename V>
inline std::map<K, V> dict_without(std::map<K, V> d, const typename std::map<K, V>::key_type& key, bool& removed, V& value)
{
    const auto it = d.find(key);
    removed = it != d.end();
    if (removed) {
        value = std::move(it->second);
        d.erase(it);
    } else {
        value = V{};
    }
    return d;
}

// « Fusionner des dictionnaires » : les entrées de tous ; pour une clé que plusieurs ont, la valeur du dernier.
template <typename K, typename V>
inline std::map<K, V> dict_merged(std::initializer_list<std::map<K, V>> dicts)
{
    std::map<K, V> d;
    for (const std::map<K, V>& one : dicts)
        for (const auto& entry : one) d.insert_or_assign(entry.first, entry.second);
    return d;
}
#endif

// ----------------------------------------------------------------------------------------
// Saisie au clavier et commandes du système
// ----------------------------------------------------------------------------------------

// Code de l'erreur levée par une demande de saisie quand il n'y a plus rien à lire.
constexpr int32_t kNoInput = -2;

// Un programme à IHM (0.61) n'a pas de console : une demande de saisie s'y pose dans sa fenêtre, par ce que fl_panel.h
// inscrit ici. kind : « text », « f64 », « i32 », « bool » (réponse « 1 » ou « 0 »), « enter ». Faux si la fenêtre ne peut
// pas la poser (fermée, ou sans page) : la console s'en charge, comme dans tout autre programme.
// Il est inscrit une fois, avant que le diagramme commence : aucune tâche ne le lit encore.
using PromptHook = bool (*)(const char* kind, const std::string& prompt, std::string& answer);
inline PromptHook& prompt_hook()
{
    static PromptHook hook = nullptr;
    return hook;
}

// Écrit un texte sans retour à la ligne : une invite, le début d'une ligne.
inline void write_text(const std::string& s)
{
    const Guard guard(Lock::Console);
    std::fwrite(s.data(), 1, s.size(), stdout);
    std::fflush(stdout);
}

// Lit une ligne de l'entrée standard, sans son retour à la ligne. Faux quand il n'y a plus rien à
// lire : l'entrée est vide, ou la saisie a été déclarée terminée.
inline bool next_line(std::string& line)
{
    const Guard guard(Lock::Input);
    line.clear();
    char buffer[256];
    bool any = false;
    while (std::fgets(buffer, sizeof buffer, stdin)) {
        any = true;
        line += buffer;
        if (!line.empty() && line.back() == '\n') break;
    }
    while (!line.empty() && (line.back() == '\n' || line.back() == '\r')) line.pop_back();
    return any;
}

// « Demander un texte » : écrit l'invite, puis rend la ligne saisie. S'il n'y a plus rien à lire,
// une erreur est levée : rendre une chaîne vide laisserait tourner sans fin le programme qui
// redemande tant que la réponse ne lui convient pas.
inline std::string ask_text(const std::string& prompt, const char* where)
{
    if (const PromptHook hook = prompt_hook()) {
        std::string typed;
        if (hook("text", prompt, typed)) return typed;
    }
    const Guard guard(Lock::Input);   // l'invite et sa réponse vont ensemble
    write_text(prompt);
    std::string line;
    if (!next_line(line)) {
        write_line("");   // l'invite reste sans réponse : sa ligne se termine quand même
        throw Error(kNoInput, "plus rien à lire au clavier : la saisie est terminée", where);
    }
    return line;
}

// Nombre saisi au clavier : espaces admis autour, virgule décimale admise comme le point.
inline bool typed_number(std::string text, double& x)
{
    for (char& c : text)
        if (c == ',') c = '.';
    const char* begin = text.c_str();
    char* end = nullptr;
    x = std::strtod(begin, &end);
    if (end == begin) return false;
    while (*end == ' ' || *end == '\t') ++end;
    return *end == '\0';
}

// « Demander un nombre » : redemande tant que la réponse n'est pas un nombre.
inline double ask_f64(const std::string& prompt, const char* where)
{
    if (const PromptHook hook = prompt_hook()) {
        std::string typed;
        double x = 0;
        while (hook("f64", prompt, typed))
            if (typed_number(typed, x)) return x;
    }
    const Guard guard(Lock::Input);   // jusqu'à une réponse qui convient
    for (;;) {
        double x = 0;
        if (typed_number(ask_text(prompt, where), x)) return x;
        write_line("Un nombre est attendu, par exemple 12 ou 3,5.");
    }
}

// « Demander un entier » : redemande tant que la réponse n'est pas un entier de 32 bits. Il s'écrit
// en décimal, ou en hexadécimal (0x1F) ou en binaire (0b101), comme les options (parse_i32).
inline int32_t ask_i32(const std::string& prompt, const char* where)
{
    if (const PromptHook hook = prompt_hook()) {
        std::string typed;
        int32_t x = 0;
        while (hook("i32", prompt, typed))
            if (parse_i32(typed, x)) return x;
    }
    const Guard guard(Lock::Input);   // jusqu'à une réponse qui convient
    for (;;) {
        int32_t x = 0;
        if (parse_i32(ask_text(prompt, where), x)) return x;
        write_line("Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.");
    }
}

// « Demander oui ou non » : o, oui, y, yes, 1, v, vrai, true ; n, non, no, 0, f, faux, false.
inline bool ask_bool(const std::string& prompt, const char* where)
{
    if (const PromptHook hook = prompt_hook()) {
        std::string typed;
        if (hook("bool", prompt, typed)) return typed == "1";
    }
    const Guard guard(Lock::Input);   // jusqu'à une réponse qui convient
    for (;;) {
        std::string answer;
        for (const char c : ask_text(prompt, where)) {
            if (c == ' ' || c == '\t') continue;
            answer += c >= 'A' && c <= 'Z' ? static_cast<char>(c - 'A' + 'a') : c;
        }
        for (const char* yes : {"o", "oui", "y", "yes", "1", "v", "vrai", "true"})
            if (answer == yes) return true;
        for (const char* no : {"n", "non", "no", "0", "f", "faux", "false"})
            if (answer == no) return false;
        write_line("Répondez par oui ou par non (o ou n).");
    }
}

// « Attendre la touche Entrée » : écrit l'invite et attend une ligne. S'il n'y a plus rien à lire,
// le programme continue sans attendre.
inline void wait_enter(const std::string& prompt)
{
    if (const PromptHook hook = prompt_hook()) {
        std::string typed;
        if (hook("enter", prompt, typed)) return;
    }
    const Guard guard(Lock::Input);
    write_text(prompt);
    std::string line;
    if (!next_line(line)) write_line("");
}

// Code de sortie d'une commande terminée, tel que le système le rapporte ; -1 si elle n'a pas pu
// être lancée.
inline int32_t exit_code(int status)
{
#if defined(_WIN32)
    return static_cast<int32_t>(status);
#else
    if (status == -1) return -1;
    if (WIFEXITED(status)) return static_cast<int32_t>(WEXITSTATUS(status));
    return WIFSIGNALED(status) ? static_cast<int32_t>(128 + WTERMSIG(status)) : -1;
#endif
}

#if defined(_WIN32)
// UTF-8 -> UTF-16, pour les fonctions de Windows qui prennent des caractères larges : une commande
// peut contenir des accents, que les fonctions à caractères étroits liraient dans la page de codes
// du système. Une séquence invalide donne U+FFFD.
inline std::wstring widened(const std::string& s)
{
    std::wstring out;
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        const int more = c < 0x80 ? 0 : (c >> 5) == 0x6 ? 1 : (c >> 4) == 0xE ? 2 : (c >> 3) == 0x1E ? 3 : -1;
        unsigned long cp = more == 0 ? c : more == 1 ? c & 0x1Fu : more == 2 ? c & 0x0Fu : c & 0x07u;
        bool ok = more >= 0 && i + static_cast<std::size_t>(more) < s.size();
        for (int k = 1; ok && k <= more; ++k) {
            const unsigned char t = static_cast<unsigned char>(s[i + static_cast<std::size_t>(k)]);
            if ((t >> 6) != 0x2) ok = false;
            cp = (cp << 6) | (t & 0x3Fu);
        }
        if (!ok || cp > 0x10FFFFul || (cp >= 0xD800ul && cp <= 0xDFFFul)) {
            out += static_cast<wchar_t>(0xFFFD);
            ++i;
            continue;
        }
        if (cp >= 0x10000ul) {
            cp -= 0x10000ul;
            out += static_cast<wchar_t>(0xD800ul + (cp >> 10));
            out += static_cast<wchar_t>(0xDC00ul + (cp & 0x3FFul));
        } else {
            out += static_cast<wchar_t>(cp);
        }
        i += static_cast<std::size_t>(more) + 1;
    }
    return out;
}

// UTF-16 -> UTF-8, pour ce que rendent les fonctions de Windows à caractères larges. Une moitié de
// paire isolée donne U+FFFD. (Lu sous Linux par les tests, où wchar_t a 32 bits, un caractère hors
// du plan de base y arrive entier : il est pris tel quel.)
inline std::string narrowed(const wchar_t* w)
{
    std::string out;
    for (std::size_t i = 0; w && w[i] != 0; ++i) {
        uint32_t cp = static_cast<uint32_t>(w[i]);
        if (cp >= 0xD800u && cp <= 0xDBFFu) {
            const uint32_t low = static_cast<uint32_t>(w[i + 1]);
            if (low >= 0xDC00u && low <= 0xDFFFu) {
                cp = 0x10000u + ((cp - 0xD800u) << 10) + (low - 0xDC00u);
                ++i;
            }
        }
        append_utf8(out, cp);
    }
    return out;
}

// Sous Windows, une commande passe par cmd.exe. Deux précautions tiennent en un préfixe : la console
// est mise en UTF-8 le temps de la commande, pour que les accents de ce qu'elle écrit soient lus
// tels quels ; et la ligne ne commence plus par un guillemet, que cmd.exe retirerait avec le dernier.
inline std::string command_line(const std::string& command)
{
    return "chcp 65001 >nul 2>&1 & " + command;
}
#endif

// « Lancer une commande » : la confie au système (cmd.exe sous Windows, /bin/sh ailleurs), attend sa
// fin et rend son code de sortie. Ce qu'elle écrit va droit à la console, au fur et à mesure.
//
// Ces deux fonctions sont des modèles pour une seule raison : les fonctions de Windows qu'elles
// appellent ne sont alors recherchées que dans un programme qui s'en sert. Si un compilateur ne les
// déclarait pas, seul ce programme-là ne compilerait pas, et non tous ceux qui incluent ce fichier.
template <typename Text>
inline int32_t run_command(const Text& command)
{
    std::fflush(stdout);
#if defined(_WIN32)
    const auto line = widened(command_line(command));
    return exit_code(_wsystem(line.c_str()));
#else
    return exit_code(std::system(command.c_str()));
#endif
}

// « Exécuter une commande » : de même, mais ce que la commande écrit sur sa sortie standard est
// rendu dans « output », sans les retours à la ligne de la fin. Ce qu'elle écrit sur sa sortie
// d'erreur va à la console ; « 2>&1 » à la fin de la commande le joint à sa sortie.
template <typename Text>
inline int32_t capture_command(const Text& command, std::string& output)
{
    output.clear();
    std::fflush(stdout);
#if defined(_WIN32)
    const auto line = widened(command_line(command));
    auto* stream = _wpopen(line.c_str(), L"r");
#else
    auto* stream = popen(command.c_str(), "r");
#endif
    if (!stream) return -1;
    char buffer[4096];
    for (std::size_t n; (n = std::fread(buffer, 1, sizeof buffer, stream)) > 0;) output.append(buffer, n);
#if defined(_WIN32)
    const int status = _pclose(stream);
#else
    const int status = pclose(stream);
#endif
    while (!output.empty() && (output.back() == '\n' || output.back() == '\r')) output.pop_back();
    return exit_code(status);
}

// ----------------------------------------------------------------------------------------
// Variables d'environnement
// ----------------------------------------------------------------------------------------

// Code des erreurs de valeur : date hors limites, nom de variable d'environnement incorrect.
constexpr int32_t kBadValue = -4;

// « Variable d'environnement » : vrai si elle existe ; sa valeur dans « value », vide sinon. Sous
// Windows, lue en UTF-16 : getenv la rendrait dans la page de codes du système. Ces deux fonctions
// sont des modèles pour la même raison que run_command.
template <typename Name>
inline bool environment_variable(const Name& name, std::string& value)
{
    value.clear();
    if (name.empty() || name.find('=') != std::string::npos) return false;
    const Guard guard(Lock::System);
#if defined(_WIN32)
    const wchar_t* found = _wgetenv(widened(name).c_str());
    if (found) value = narrowed(found);
#else
    const char* found = std::getenv(name.c_str());
    if (found) value = found;
#endif
    return found != nullptr;
}

// « Modifier l'environnement » : la variable change pour le programme et pour les commandes qu'il lance
// ensuite. Une valeur vide la supprime : Windows ne connaît pas de variable vide.
template <typename Name, typename Value>
inline void set_environment_variable(const Name& name, const Value& value, const char* where)
{
    if (name.empty() || name.find('=') != std::string::npos)
        throw Error(kBadValue, "nom de variable d'environnement incorrect : « " + name + " »", where);
    const Guard guard(Lock::System);
#if defined(_WIN32)
    const int failed = _wputenv(widened(name + "=" + value).c_str());
#else
    const int failed = value.empty() ? unsetenv(name.c_str()) : setenv(name.c_str(), value.c_str(), 1);
#endif
    if (failed != 0) throw Error(kBadValue, "la variable d'environnement « " + name + " » n'a pas pu être définie", where);
}

// ----------------------------------------------------------------------------------------
// Date et heure. Un instant est un horodatage : des secondes depuis le 1er janvier 1970 à 0 h UTC,
// fractions comprises. Il se décompose et se compose à l'heure locale de la machine.
// ----------------------------------------------------------------------------------------

// « Horodatage » : l'instant présent.
inline double timestamp_now()
{
    return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
}

// Un instant à l'heure locale, à la milliseconde près.
struct LocalDate {
    std::tm fields{};          // tm_year : année - 1900, tm_mon : 0 à 11, tm_wday : 0 dimanche … 6 samedi
    int32_t millisecond = 0;
};

// Instant -> heure locale, arrondi à la milliseconde. Hors des années 1 à 5000 environ, ou de ce
// que le système sait convertir (rien avant 1970 sous Windows), lève une erreur de code -4.
inline LocalDate local_date(double t, const char* where)
{
    const auto refuse = [&]() { return Error(kBadValue, "date hors limites : " + to_string(t), where); };
    if (!(t > -6.3e10 && t < 1e11)) throw refuse();
    const double ms = std::nearbyint(t * 1000.0);
    const double whole = std::floor(ms / 1000.0);
    if (whole < static_cast<double>((std::numeric_limits<std::time_t>::min)()) ||
        whole > static_cast<double>((std::numeric_limits<std::time_t>::max)()))
        throw refuse();
    LocalDate d;
    d.millisecond = static_cast<int32_t>(ms - whole * 1000.0);
    const std::time_t seconds = static_cast<std::time_t>(whole);
#if defined(_MSC_VER)
    const bool ok = localtime_s(&d.fields, &seconds) == 0;
#else
    const Guard guard(Lock::System);   // std::localtime rend un résultat commun à tout le programme
    const std::tm* converted = std::localtime(&seconds);
    if (converted) d.fields = *converted;
    const bool ok = converted != nullptr;
#endif
    if (!ok) throw refuse();
    return d;
}

// Entier écrit en décimal sur « width » chiffres au moins, complété de zéros à gauche.
inline std::string zero_padded(long long x, std::size_t width)
{
    std::string digits = std::to_string(x < 0 ? -x : x);
    if (digits.size() < width) digits.insert(0, width - digits.size(), '0');
    return x < 0 ? "-" + digits : digits;
}

// « Date et heure en texte ». Les codes du format sont ceux de strftime, en français, sans passer
// par la bibliothèque C : selon la version de Windows, elle ignore une partie des codes, voire
// arrête le programme sur un code qu'elle ne connaît pas.
//   %Y année   %y année sur deux chiffres   %m mois   %d jour   %H heure   %M minute   %S seconde
//   %L milliseconde   %j jour de l'année   %u jour de la semaine (1 lundi … 7 dimanche)
//   %A nom du jour   %B nom du mois   %F pour %Y-%m-%d   %T pour %H:%M:%S   %% pour %
// Un autre code est recopié tel quel.
inline std::string date_text(double t, const std::string& format, const char* where)
{
    static const char* const days[] = {"dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"};
    static const char* const months[] = {"janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"};
    const LocalDate d = local_date(t, where);
    const std::tm& f = d.fields;
    const long long year = static_cast<long long>(f.tm_year) + 1900;
    std::string out;
    for (std::size_t i = 0; i < format.size(); ++i) {
        if (format[i] != '%' || i + 1 == format.size()) {
            out += format[i];
            continue;
        }
        switch (format[++i]) {
        case 'Y': out += zero_padded(year, 4); break;
        case 'y': out += zero_padded(((year % 100) + 100) % 100, 2); break;
        case 'm': out += zero_padded(f.tm_mon + 1, 2); break;
        case 'd': out += zero_padded(f.tm_mday, 2); break;
        case 'H': out += zero_padded(f.tm_hour, 2); break;
        case 'M': out += zero_padded(f.tm_min, 2); break;
        case 'S': out += zero_padded(f.tm_sec, 2); break;
        case 'L': out += zero_padded(d.millisecond, 3); break;
        case 'j': out += zero_padded(f.tm_yday + 1, 3); break;
        case 'u': out += std::to_string(f.tm_wday == 0 ? 7 : f.tm_wday); break;
        case 'A': out += days[((f.tm_wday % 7) + 7) % 7]; break;
        case 'B': out += months[((f.tm_mon % 12) + 12) % 12]; break;
        case 'F': out += zero_padded(year, 4) + "-" + zero_padded(f.tm_mon + 1, 2) + "-" + zero_padded(f.tm_mday, 2); break;
        case 'T': out += zero_padded(f.tm_hour, 2) + ":" + zero_padded(f.tm_min, 2) + ":" + zero_padded(f.tm_sec, 2); break;
        case '%': out += '%'; break;
        default:
            out += '%';
            out += format[i];
        }
    }
    return out;
}

// « Décomposer une date » : l'instant à l'heure locale. weekday : 1 lundi … 7 dimanche.
inline void split_date(double t, int32_t& year, int32_t& month, int32_t& day, int32_t& hour, int32_t& minute, double& second,
                       int32_t& weekday, const char* where)
{
    const LocalDate d = local_date(t, where);
    year = d.fields.tm_year + 1900;
    month = d.fields.tm_mon + 1;
    day = d.fields.tm_mday;
    hour = d.fields.tm_hour;
    minute = d.fields.tm_min;
    second = d.fields.tm_sec + d.millisecond / 1000.0;
    weekday = d.fields.tm_wday == 0 ? 7 : d.fields.tm_wday;
}

// « Composer une date » : l'instant d'une date et d'une heure locales. Une valeur hors de sa plage
// déborde sur la suivante, comme sur un calendrier : le mois 13 est janvier de l'année d'après, la
// minute 90 une heure et demie.
inline double make_date(int32_t year, int32_t month, int32_t day, int32_t hour, int32_t minute, double second, const char* where)
{
    const auto refuse = [&]() {
        return Error(kBadValue, "date hors limites : " + std::to_string(year) + "-" + std::to_string(month) + "-" + std::to_string(day), where);
    };
    const auto reasonable = [](int32_t x) { return x > -100000000 && x < 100000000; };
    if (!reasonable(year) || !reasonable(month) || !reasonable(day) || !reasonable(hour) || !reasonable(minute) ||
        !(second > -1e9 && second < 1e9))
        throw refuse();
    const double whole = std::floor(second);
    std::tm f{};
    f.tm_year = year - 1900;
    f.tm_mon = month - 1;
    f.tm_mday = day;
    f.tm_hour = hour;
    f.tm_min = minute;
    f.tm_sec = static_cast<int>(whole);
    f.tm_isdst = -1;   // heure d'été ou non : au système d'en juger
    std::time_t t = 0;
    {
        const Guard guard(Lock::System);   // le fuseau horaire se lit dans l'environnement
        t = std::mktime(&f);
    }
    if (t == static_cast<std::time_t>(-1)) throw refuse();
    return static_cast<double>(t) + (second - whole);
}

#if defined(FLRT_TASKS)

// ----------------------------------------------------------------------------------------
// Qui attend quoi (0.34)
// ----------------------------------------------------------------------------------------
//
// Chaque fil d'exécution du programme (le diagramme principal, chaque tâche, chaque fil d'une boucle For
// aux tours parallèles) a une fiche : les verrous qu'il tient, et ce qu'il attend quand il attend sans
// délai. Deux contrôles s'en servent, au moment où une attente commence, ou quand un fil finit :
//   - l'interblocage : le fil attend un verrou que tient un fil qui, de proche en proche, l'attend lui ;
//   - le blocage complet : tous les fils du programme attendent sans délai, et rien ne peut plus en
//     réveiller un seul.
// Les attentes en cause lèvent alors une erreur de code −9, dont le message dit qui attend quoi, au lieu
// d'attendre pour toujours. Une attente bornée par un délai n'est jamais en cause : elle finit seule.
//
// Le blocage complet ne connaît que les fils du programme. Un nœud de code C++ qui crée ses propres fils
// d'exécution, et compte sur eux pour réveiller le diagramme, appelle flrt::stall_check(false) : seul
// l'interblocage reste alors cherché.

constexpr int32_t kDeadlock = -9;

// Un verrou que tient un fil d'exécution : ceux de fl_sync.h, et celui des variables partagées.
struct HeldLock {
    const void* lock = nullptr;               // son identité
    std::shared_ptr<void> keep;               // le garde en vie
    void (*release)(const HeldLock&) = nullptr;   // le rend en entier, quand la tâche finit en le tenant
    bool reading = false;                     // verrou lecteurs-écrivain tenu pour lire
    int32_t depth = 1;                        // nombre de prises
};

// Ce qu'un fil attend sans délai.
struct Awaited {
    enum Kind { Nothing, Lock, Thread, Event };
    Kind kind = Nothing;
    const void* object = nullptr;             // Lock, Event : l'objet attendu ; Thread : la fiche du fil dont on attend la fin
    bool reading = false;                     // Lock : demandé pour lire
    const char* doing = "";                   // « attend », « attend un élément de »…
    const char* noun = "";                    // « le verrou », « la file d'attente »…
    const std::string* name = nullptr;        // le nom de l'objet, s'il en a un
    std::string detail;                       // ce qui s'y ajoute : « (au moins 4) »
    const char* where = nullptr;              // « VI « Main », bloc n7 »
    int32_t* sleepers = nullptr;              // les attentes sans délai de l'objet, comptées sous son verrou
    const StopState* stop = nullptr;          // le jeton d'arrêt qui peut la faire tourner court
    std::mutex* mutex = nullptr;              // ce sur quoi le fil dort, pour le réveiller
    std::condition_variable* wake = nullptr;
    std::shared_ptr<void> keep;               // garde l'objet en vie le temps de réveiller le fil
};

// La fiche d'un fil d'exécution.
struct Party {
    std::string name;                         // « la tâche « Acquisition » » ; vide : le diagramme principal
    std::vector<HeldLock> held;               // ce qu'il tient : à lui seul, sauf pendant qu'il attend
    Awaited awaited;                          // sous le verrou du registre
    std::atomic<bool> counted{false};         // il compte parmi les fils bloqués
    std::atomic<bool> doomed{false};          // un interblocage le concerne : son attente lève l'erreur
    std::string verdict;                      // le message de l'erreur, sous le verrou du registre
    bool done = false;                        // le fil a fini, sous le verrou du registre
    int32_t loops = 0;                        // boucles For aux tours parallèles dont il exécute un tour
};

namespace watching {

// Le registre : les fils en vie, et combien attendent sans délai sans que rien ne les ait réveillés. Jamais
// détruit : à la sortie du programme, rien ne dépend de l'ordre où les variables statiques disparaissent.
struct Watch {
    std::mutex mutex;
    std::vector<Party*> parties;
    int32_t blocked = 0;
    bool main_seen = false;
    bool stalls = true;   // le blocage complet est cherché (stall_check)
};

inline Watch& watch()
{
    static Watch* const w = new Watch();
    return *w;
}

// Un fil à réveiller parce qu'un interblocage le concerne : ce sur quoi il dort.
struct Rouse {
    std::shared_ptr<void> keep;
    std::mutex* mutex;
    std::condition_variable* wake;
};

inline void wake_all(const std::vector<Rouse>& rouse)
{
    for (const Rouse& r : rouse) {
        if (!r.mutex || !r.wake) continue;
        {
            const std::lock_guard<std::mutex> lock(*r.mutex);   // il dort, ou n'a pas encore relu sa fiche
        }
        r.wake->notify_all();
    }
}

inline std::string who(const Party& p)
{
    return p.name.empty() ? std::string("le diagramme principal") : p.name;
}

// « attend le verrou « x » (VI « Main », bloc n7) »
inline std::string what(const Party& p)
{
    const Awaited& a = p.awaited;
    std::string text = a.doing;
    if (a.kind == Awaited::Thread) {
        text += " " + who(*static_cast<const Party*>(a.object));
    } else {
        if (*a.noun) text += std::string(" ") + a.noun;
        if (a.name && !a.name->empty()) text += " « " + *a.name + " »";
    }
    if (!a.detail.empty()) text += " " + a.detail;
    if (a.where && *a.where) text += std::string(" (") + a.where + ")";
    return text;
}

// q tient-il le verrou que p attend ? (Deux lecteurs ne se gênent pas.)
inline bool holds(const Party& q, const Party& p)
{
    for (const HeldLock& h : q.held)
        if (h.lock == p.awaited.object && !(h.reading && p.awaited.reading)) return true;
    return false;
}

// q empêche-t-il p d'obtenir ce qu'il attend ? q attend lui-même : ce qu'il tient ne change pas.
inline bool blocks(const Party& q, const Party& p)
{
    const Awaited& a = p.awaited;
    if (a.kind == Awaited::Thread) return a.object == &q;
    if (a.kind != Awaited::Lock) return false;
    if (holds(q, p)) return true;
    // Un écrivain qui attend passe avant les nouveaux lecteurs.
    return a.reading && q.awaited.kind == Awaited::Lock && q.awaited.object == a.object && !q.awaited.reading;
}

// De from, qui attend, à start : la chaîne des fils qui s'attendent l'un l'autre, si elle se referme.
inline bool closes(const Watch& w, const Party& from, const Party& start, std::vector<Party*>& chain, std::vector<const Party*>& seen)
{
    for (Party* q : w.parties) {
        if (q == &from || q->doomed.load()) continue;
        if (q->awaited.kind != Awaited::Lock && q->awaited.kind != Awaited::Thread) continue;   // il n'attend ni verrou ni fil
        if (!blocks(*q, from)) continue;
        if (q == &start) return true;
        if (std::find(seen.begin(), seen.end(), q) != seen.end()) continue;
        seen.push_back(q);
        chain.push_back(q);
        if (closes(w, *q, start, chain, seen)) return true;
        chain.pop_back();
    }
    return false;
}

// Sous le verrou du registre. p vient de commencer d'attendre (nul : un fil vient de finir). Cherche
// l'interblocage que cette attente referme, sinon le blocage complet ; marque les fils dont l'attente doit
// lever l'erreur, et donne dans rouse ceux qu'il faut réveiller pour cela.
inline void detect(Watch& w, Party* p, std::vector<Rouse>& rouse)
{
    std::vector<Party*> chain;
    if (p && (p->awaited.kind == Awaited::Lock || p->awaited.kind == Awaited::Thread)) {
        std::vector<const Party*> seen;
        chain.push_back(p);
        if (!closes(w, *p, *p, chain, seen)) chain.clear();
    }
    std::string verdict;
    std::vector<Party*> victims;
    if (!chain.empty()) {
        // Le message commence par le plus ancien des fils en cause : il ne dépend pas de qui a attendu le dernier.
        const auto rank = [&w](const Party* q) { return std::find(w.parties.begin(), w.parties.end(), q) - w.parties.begin(); };
        std::rotate(chain.begin(), std::min_element(chain.begin(), chain.end(), [&](const Party* x, const Party* y) { return rank(x) < rank(y); }),
                    chain.end());
        verdict = "interblocage : ";
        for (std::size_t k = 0; k < chain.size(); ++k) {
            const Party& a = *chain[k];
            const Party& b = *chain[(k + 1) % chain.size()];
            if (k > 0) verdict += " ; ";
            verdict += who(a) + " " + what(a);
            if (a.awaited.kind != Awaited::Lock) continue;
            verdict += holds(b, a) ? ", que tient " + who(b) : ", derrière " + who(b) + " qui attend d'y écrire";
            victims.push_back(chain[k]);
        }
    } else {
        if (!w.stalls || w.parties.empty() || w.blocked != static_cast<int32_t>(w.parties.size())) return;
        verdict = "le programme est bloqué, plus rien ne peut réveiller ses fils d'exécution : ";
        bool first = true;
        for (Party* q : w.parties) {
            if (!first) verdict += " ; ";
            first = false;
            verdict += who(*q) + " " + what(*q);
            if (q->awaited.kind != Awaited::Thread) victims.push_back(q);
        }
    }
    for (Party* v : victims) {
        v->verdict = verdict;
        v->doomed = true;
        if (v->counted.exchange(false)) --w.blocked;
        if (v != p) rouse.push_back({v->awaited.keep, v->awaited.mutex, v->awaited.wake});
    }
}

// La fiche du fil d'exécution en cours. Une tâche reçoit la sienne de flrt::Task ; un autre fil (le
// diagramme principal) s'en donne une à son premier besoin, et la rend en finissant.
inline void leave(Party& p);

struct Seat {
    std::shared_ptr<Party> party;
    bool own = false;
    Seat() = default;
    Seat(const Seat&) = delete;
    Seat& operator=(const Seat&) = delete;
    ~Seat()
    {
        if (own && party) leave(*party);
    }
};

inline Seat& seat() { return per_thread<Seat>(); }

inline Party& self()
{
    Seat& s = seat();
    if (!s.party) {
        s.party = std::make_shared<Party>();
        s.own = true;
        Watch& w = watch();
        const std::lock_guard<std::mutex> lock(w.mutex);
        if (w.main_seen) s.party->name = "un autre fil d'exécution du programme";
        w.main_seen = true;
        w.parties.push_back(s.party.get());
    }
    return *s.party;
}

// La fiche d'un fil qui va naître, inscrite par celui qui le lance : il compte dès maintenant.
inline std::shared_ptr<Party> admit(const char* name)
{
    self();   // qui lance un fil a sa fiche : le diagramme principal est connu avant sa première tâche
    std::shared_ptr<Party> p = std::make_shared<Party>();
    p->name = name && *name ? name : "une tâche";
    Watch& w = watch();
    const std::lock_guard<std::mutex> lock(w.mutex);
    w.parties.push_back(p.get());
    return p;
}

// Le fil finit : qui attendait sa fin ne l'attend plus, et ceux qui restent sont peut-être tous bloqués.
inline void leave(Party& p)
{
    Watch& w = watch();
    std::vector<Rouse> rouse;
    {
        const std::lock_guard<std::mutex> lock(w.mutex);
        p.done = true;
        if (p.counted.exchange(false)) --w.blocked;
        w.parties.erase(std::remove(w.parties.begin(), w.parties.end(), &p), w.parties.end());
        for (Party* q : w.parties)
            if (q->awaited.kind == Awaited::Thread && q->awaited.object == &p && q->counted.exchange(false)) --w.blocked;
        detect(w, nullptr, rouse);
    }
    wake_all(rouse);
}

// Compte le fil parmi ceux qui attendent sans délai, et cherche ce que cela bloque. lock : le verrou de
// l'objet attendu, tenu ; il est lâché le temps de réveiller d'autres fils. what : l'attente à inscrire.
inline void count_in(Party& me, std::unique_lock<std::mutex>* lock, Awaited* what = nullptr)
{
    Watch& w = watch();
    std::vector<Rouse> rouse;
    {
        const std::lock_guard<std::mutex> guard(w.mutex);
        if (what) {
            me.awaited = std::move(*what);
            if (me.awaited.sleepers) ++*me.awaited.sleepers;
        }
        if (me.counted.load() || me.doomed.load()) return;
        // L'arrêt est déjà demandé : l'attente va tourner court, elle ne bloque rien.
        if (me.awaited.stop && me.awaited.stop->stopped.load()) return;
        me.counted = true;
        ++w.blocked;
        detect(w, &me, rouse);
    }
    if (rouse.empty()) return;
    if (lock) lock->unlock();
    wake_all(rouse);
    if (lock) lock->lock();
}

// Fin de l'attente. Vrai si un interblocage la concernait : verdict en reçoit le message.
inline bool delist(Party& me, std::string& verdict)
{
    Watch& w = watch();
    const std::lock_guard<std::mutex> guard(w.mutex);
    if (me.counted.exchange(false)) --w.blocked;
    if (me.awaited.sleepers) --*me.awaited.sleepers;
    me.awaited = Awaited();
    if (!me.doomed.exchange(false)) return false;
    verdict = std::move(me.verdict);
    me.verdict.clear();
    return true;
}

// L'état de l'objet vient de changer, sous son verrou : les fils qui l'attendaient sans délai vont se
// réveiller, ils ne comptent plus parmi les fils bloqués. Ceux que le changement ne sert pas se recomptent.
inline void roused(const void* object)
{
    Watch& w = watch();
    const std::lock_guard<std::mutex> guard(w.mutex);
    for (Party* q : w.parties)
        if (q->awaited.object == object && q->counted.exchange(false)) --w.blocked;
}

// Attend que ready() soit vrai, au plus timeout_ms (négatif : sans délai), verrou tenu ; cv réveille
// l'attente. Rend faux si le délai passe, ou si la tâche est priée de s'arrêter (interruptible) : un jeton
// d'arrêt ne sait pas sur quoi la tâche attend, l'attente se fait alors par tranches de 20 ms. Une attente
// sans délai s'inscrit, décrite par describe(Awaited&) : elle lève l'erreur −9 si elle ferme un
// interblocage, ou si plus rien ne peut réveiller le programme.
template <typename Ready, typename Describe>
inline bool wait_until_ready(std::unique_lock<std::mutex>& lock, std::condition_variable& cv, int32_t timeout_ms, bool interruptible,
                             Ready ready, Describe describe)
{
    if (ready()) return true;
    if (timeout_ms == 0) return false;
    using clock = std::chrono::steady_clock;
    const StopToken stop = interruptible ? current_stop() : StopToken();
    const bool watched = stop.valid();
    if (timeout_ms > 0) {
        const clock::time_point deadline = clock::now() + std::chrono::milliseconds(timeout_ms);
        for (;;) {
            if (watched && stop.requested()) return ready();
            clock::time_point until = deadline;
            if (watched) until = (std::min)(until, clock::now() + std::chrono::milliseconds(20));
            if (cv.wait_until(lock, until, ready)) return true;
            if (clock::now() >= deadline) return false;
        }
    }
    Party& me = self();
    Awaited awaited;
    describe(awaited);
    awaited.stop = watched ? stop.state().get() : nullptr;
    count_in(me, &lock, &awaited);
    bool came = false;
    std::string verdict;
    try {
        for (;;) {
            if (me.doomed.load()) break;
            if (ready()) {
                came = true;
                break;
            }
            if (watched && stop.requested()) break;
            if (!me.counted.load()) {
                // Réveillé sans que ce soit pour lui : il attend de nouveau, et cela peut tout bloquer. Le
                // verrou a pu être lâché entre-temps : tout est à relire.
                count_in(me, &lock);
                continue;
            }
            if (watched) cv.wait_for(lock, std::chrono::milliseconds(20));
            else cv.wait(lock);
        }
    } catch (...) {
        delist(me, verdict);   // quoi qu'il arrive, le fil n'attend plus
        throw;
    }
    // Le message dit déjà où chacun attend : l'erreur n'a pas d'autre origine à donner.
    if (delist(me, verdict)) throw Error(kDeadlock, verdict);
    return came;
}

// Un verrou qu'un seul fil tient à la fois, et qu'il peut reprendre : le cœur d'un verrou de fl_sync.h, et
// du verrou des variables partagées.
struct Core {
    std::mutex mutex;
    std::condition_variable freed;
    bool taken = false;
    int32_t sleepers = 0;
};

inline void free_core(Core& c)
{
    {
        const std::lock_guard<std::mutex> lock(c.mutex);
        c.taken = false;
        if (c.sleepers > 0) roused(&c);
    }
    c.freed.notify_all();
}

inline void free_held_core(const HeldLock& h)
{
    free_core(*static_cast<Core*>(const_cast<void*>(h.lock)));
}

// Prend le verrou, au plus timeout_ms ; qui le tient le reprend sans attendre. Faux si le délai passe, ou
// si la tâche est priée de s'arrêter (interruptible).
inline bool take_core(Core& c, const std::shared_ptr<void>& keep, int32_t timeout_ms, bool interruptible, const char* noun,
                      const std::string* name, const char* where)
{
    Party& me = self();
    for (HeldLock& h : me.held) {
        if (h.lock != &c) continue;
        ++h.depth;
        return true;
    }
    {
        std::unique_lock<std::mutex> lock(c.mutex);
        const auto describe = [&](Awaited& a) {
            a.kind = Awaited::Lock;
            a.object = &c;
            a.doing = "attend";
            a.noun = noun;
            a.name = name;
            a.where = where;
            a.sleepers = &c.sleepers;
            a.mutex = &c.mutex;
            a.wake = &c.freed;
            a.keep = keep;
        };
        if (!wait_until_ready(lock, c.freed, timeout_ms, interruptible, [&] { return !c.taken; }, describe)) return false;
        c.taken = true;
    }
    HeldLock h;
    h.lock = &c;
    h.keep = keep;
    h.release = &free_held_core;
    me.held.push_back(std::move(h));
    return true;
}

// Rend une prise du verrou ; faux si le fil en cours ne le tient pas.
inline bool drop_core(Core& c)
{
    Party& me = self();
    for (auto it = me.held.end(); it != me.held.begin();) {
        --it;
        if (it->lock != &c) continue;
        if (--it->depth > 0) return true;
        const HeldLock h = std::move(*it);   // garde le verrou en vie jusqu'à ce qu'il soit rendu
        me.held.erase(it);
        free_core(c);
        return true;
    }
    return false;
}

// Ce qu'un fil tient encore quand il finit : il le rend, qu'il finisse normalement ou sur une erreur.
inline void release_held(Party& p)
{
    while (!p.held.empty()) {
        const HeldLock h = std::move(p.held.back());
        p.held.pop_back();
        if (h.release) h.release(h);
    }
}

// Le verrou des variables partagées.
inline Core& shared_core()
{
    static Core* const c = new Core();
    return *c;
}

// Le fil en cours commence d'attendre la fin de task ; faux s'il a déjà fini.
inline bool join_begins(Party& me, Party& task)
{
    Watch& w = watch();
    std::vector<Rouse> rouse;
    {
        const std::lock_guard<std::mutex> lock(w.mutex);
        if (task.done) return false;
        me.awaited = Awaited();
        me.awaited.kind = Awaited::Thread;
        me.awaited.object = &task;
        me.awaited.doing = "attend la fin de";
        me.counted = true;
        ++w.blocked;
        detect(w, &me, rouse);
    }
    wake_all(rouse);
    return true;
}

inline void join_ends(Party& me)
{
    Watch& w = watch();
    const std::lock_guard<std::mutex> lock(w.mutex);
    if (me.counted.exchange(false)) --w.blocked;
    me.awaited = Awaited();
}

}  // namespace watching

inline void stop_roused(const StopState* stop)
{
    watching::Watch& w = watching::watch();
    const std::lock_guard<std::mutex> lock(w.mutex);
    for (Party* q : w.parties)
        if (q->awaited.stop == stop && q->counted.exchange(false)) --w.blocked;
}

// Cherche, ou non, le blocage complet du programme. À désactiver dans un programme dont du code C++ crée
// ses propres fils d'exécution et compte sur eux pour réveiller le diagramme : ces fils-là ne sont pas
// connus, et le programme semblerait bloqué pendant qu'ils travaillent. L'interblocage reste cherché.
inline void stall_check(bool on)
{
    watching::Watch& w = watching::watch();
    const std::lock_guard<std::mutex> lock(w.mutex);
    w.stalls = on;
}

inline void lock_shared(const char* where)
{
    watching::take_core(watching::shared_core(), nullptr, -1, false, "le verrou des variables partagées", nullptr, where);
}

inline void unlock_shared()
{
    watching::drop_core(watching::shared_core());
}

// ----------------------------------------------------------------------------------------
// Tâches (0.29)
// ----------------------------------------------------------------------------------------

// Une tâche : son cadre s'exécute dans un fil à lui, dès la création de l'objet. join() attend qu'il
// finisse, et relance l'erreur qui l'aurait arrêté. Le destructeur attend aussi, sans rien relancer :
// quand il s'exécute sans join(), une erreur quitte déjà le cadre qui contient la tâche, et c'est elle
// qui poursuit son chemin. Elle prend le jeton d'arrêt qu'on lui donne (0.33), sinon celui du fil qui la
// lance : une tâche lancée par une tâche s'arrête avec elle. Son nom (0.34), « la tâche « Acquisition » »,
// la désigne dans le message d'un interblocage. Les verrous qu'elle tient encore en finissant sont rendus.
class Task {
public:
    template <typename Body>
    explicit Task(Body body) : Task(nullptr, current_stop(), std::move(body))
    {
    }
    template <typename Body>
    Task(const StopToken& stop, Body body) : Task(nullptr, stop, std::move(body))
    {
    }
    template <typename Body>
    Task(const char* name, Body body) : Task(name, current_stop(), std::move(body))
    {
    }
    template <typename Body>
    Task(const char* name, const StopToken& stop, Body body) : party_(watching::admit(name))
    {
        try {
            thread_ = std::thread([this, stop, body]() mutable {
                watching::seat().party = party_;
                current_stop() = stop;
                try {
                    body();
                } catch (...) {
                    error_ = std::current_exception();
                }
                watching::release_held(*party_);
                watching::leave(*party_);
            });
        } catch (...) {
            watching::leave(*party_);   // le système refuse un fil de plus : sa fiche ne compte plus
            throw;
        }
    }
    Task(const Task&) = delete;
    Task& operator=(const Task&) = delete;
    ~Task()
    {
        wait_end();
    }

    void join()
    {
        wait_end();
        if (error_) {
            const std::exception_ptr e = error_;
            error_ = nullptr;
            std::rethrow_exception(e);
        }
    }

private:
    // Attend la fin du fil ; cette attente compte dans « Qui attend quoi ».
    void wait_end()
    {
        if (!thread_.joinable()) return;
        Party& me = watching::self();
        const bool waits = watching::join_begins(me, *party_);
        thread_.join();
        if (waits) watching::join_ends(me);
    }

    std::exception_ptr error_;        // avant le fil : il existe quand le fil commence
    std::shared_ptr<Party> party_;    // la fiche du fil de la tâche
    std::thread thread_;
};

// Variable partagée entre des tâches : chaque lecture en prend une copie, chaque écriture la remplace,
// sous le verrou des variables partagées. La valeur écrite est calculée avant, hors du verrou.
template <typename T>
inline T shared_get(const T& x)
{
    const Guard guard(Lock::Shared);
    return x;
}

template <typename T>
inline void shared_set(T& x, const typename same<T>::type& value)
{
    const Guard guard(Lock::Shared);
    x = value;
}

template <typename T>
inline void shared_set(T& x, typename same<T>::type&& value)
{
    const Guard guard(Lock::Shared);
    x = std::move(value);
}

// ----------------------------------------------------------------------------------------
// Boucle For aux tours parallèles (0.34)
// ----------------------------------------------------------------------------------------

// Les valeurs d'un tunnel de sortie indexé d'une boucle aux tours parallèles : une case par tour, que
// chaque tour remplit sans gêner les autres, puis le tableau. (Un std::vector<bool> range ses éléments
// par paquets de bits : deux tours ne peuvent pas y écrire en même temps.)
template <typename T>
class Slots {
public:
    explicit Slots(int32_t n) : items_(static_cast<std::size_t>(n > 0 ? n : 0)) {}
    void put(int32_t i, const typename same<T>::type& value) { items_[static_cast<std::size_t>(i)] = value; }
    void put(int32_t i, typename same<T>::type&& value) { items_[static_cast<std::size_t>(i)] = std::move(value); }
    std::vector<T> take() { return std::move(items_); }

private:
    std::vector<T> items_;
};

template <>
class Slots<bool> {
public:
    explicit Slots(int32_t n) : items_(static_cast<std::size_t>(n > 0 ? n : 0)) {}
    void put(int32_t i, bool value) { items_[static_cast<std::size_t>(i)] = value ? 1 : 0; }
    std::vector<bool> take() const
    {
        std::vector<bool> out(items_.size());
        for (std::size_t k = 0; k < items_.size(); ++k) out[k] = items_[k] != 0;
        return out;
    }

private:
    std::vector<unsigned char> items_;
};

// Le plus de fils d'exécution qu'une boucle emploie à la fois.
constexpr int32_t kMaxLoopThreads = 64;

// Exécute body(i) pour i de 0 à n − 1, les tours répartis sur plusieurs fils : celui qui exécute la boucle,
// et d'autres le temps de la boucle. workers : le nombre de fils demandé ; 0, autant que le processeur a de
// cœurs (un seul si la boucle est elle-même dans un tour d'une boucle parallèle) ; négatif, un par tour ;
// jamais plus de kMaxLoopThreads. Chaque fil prend le premier tour qui n'est pas commencé. Une erreur levée
// par un tour empêche d'en commencer d'autres ; une fois tous les fils arrêtés, celle du tour de plus petit
// numéro est relancée. Les fils de la boucle ont le jeton d'arrêt de qui l'exécute.
template <typename Body>
inline void parallel_for(int32_t n, int32_t workers, const char* name, Body body)
{
    if (n <= 0) return;
    Party& me = watching::self();
    int32_t threads = workers > 0 ? workers : workers < 0 ? n : me.loops > 0 ? 1 : static_cast<int32_t>(std::thread::hardware_concurrency());
    threads = (std::max)(1, (std::min)((std::min)(threads, n), kMaxLoopThreads));
    if (threads == 1) {
        for (int32_t i = 0; i < n; ++i) body(i);
        return;
    }
    std::atomic<int32_t> next{0};
    std::atomic<bool> failed{false};
    std::mutex mutex;
    std::exception_ptr error;
    int32_t error_turn = 0;
    const auto run = [&] {
        Party& p = watching::self();
        ++p.loops;
        for (;;) {
            if (failed.load()) break;
            int32_t i = next.load();
            while (i < n && !next.compare_exchange_weak(i, i + 1)) {
            }
            if (i >= n) break;
            try {
                body(i);
            } catch (...) {
                const std::lock_guard<std::mutex> lock(mutex);
                if (!error || i < error_turn) {
                    error = std::current_exception();
                    error_turn = i;
                }
                failed = true;
            }
        }
        --p.loops;
    };
    {
        std::vector<std::unique_ptr<Task>> team;
        team.reserve(static_cast<std::size_t>(threads - 1));
        for (int32_t k = 1; k < threads; ++k) {
            try {
                team.push_back(std::make_unique<Task>(name, run));
            } catch (const std::system_error&) {
                break;   // le système refuse un fil de plus : la boucle fait avec ceux qu'elle a
            }
        }
        run();
        for (const std::unique_ptr<Task>& t : team) t->join();
    }
    if (error) std::rethrow_exception(error);
}

#endif  // FLRT_TASKS

// ----------------------------------------------------------------------------------------
// Les deux nœuds de l'appel (0.55) : ce que le VI apprend de l'appel qui l'exécute
// ----------------------------------------------------------------------------------------

// Le nom d'un fichier, sans son dossier : __FILE__ donne parfois un chemin complet.
inline std::string file_name(const char* path)
{
    if (path == nullptr) return std::string();
    const std::string s(path);
    const std::size_t slash = s.find_last_of("/\\");
    return slash == std::string::npos ? s : s.substr(slash + 1);
}

// « Lieu de l'appel » : « VI « Main », bloc n7 (vi_Main.cpp, ligne 42) ». Un appel écrit en C++ (un nœud de code) n'a ni
// VI ni bloc : son fichier et sa ligne, si le compilateur les dit.
inline std::string site_text(const CallSite& site)
{
    const std::string file = file_name(site.file);
    const std::string where = file.empty() ? std::string() : file + ", ligne " + std::to_string(site.line);
    if (site.vi != nullptr && *site.vi != '\0')
        return std::string("VI « ") + site.vi + " », bloc " + (site.block != nullptr ? site.block : "") + (where.empty() ? std::string() : " (" + where + ")");
    return where.empty() ? std::string("lieu inconnu (un appel écrit en C++)") : where;
}

// « Texte de l'argument » : ce que l'appel a câblé sur l'entrée, en mots. Un appel écrit en C++ ne le dit pas.
inline std::string argument_text(const char* text)
{
    return text != nullptr ? std::string(text) : std::string("(argument d'un appel écrit en C++)");
}

#if defined(FLRT_MAIN)

// ----------------------------------------------------------------------------------------
// Arguments de la ligne de commande : --nom=valeur pour chaque entrée du VI principal
// ----------------------------------------------------------------------------------------

// own : le programme lit lui-même ses arguments (bloc « Arguments du programme »). Ce qui n'est pas
// une entrée du VI principal est alors à lui : ni « argument inattendu », ni « argument inconnu », et
// --help ne lui est pas pris.
class Args {
public:
    Args(int argc, char** argv, bool own = false) : own_(own)
    {
        std::vector<std::string> all;
#if defined(_WIN32)
        // La ligne de commande telle que Windows l'a reçue, en UTF-16 : argv, lui, est dans la page
        // de codes du système, où un caractère qui n'y figure pas est perdu.
        int count = 0;
        wchar_t** wide = CommandLineToArgvW(GetCommandLineW(), &count);
        if (wide) {
            for (int i = 1; i < count; ++i) all.push_back(narrowed(wide[i]));
            LocalFree(wide);
        } else {
            for (int i = 1; i < argc; ++i) all.push_back(argv[i]);
        }
#else
        for (int i = 1; i < argc; ++i) all.push_back(argv[i]);
#endif
        // Ce que le runtime a déjà pris (taken_options) : ni une option du programme, ni l'un de ses arguments.
        all.erase(std::remove_if(all.begin(), all.end(),
                                 [](const std::string& a) {
                                     for (const std::string& prefix : taken_options())
                                         if (a.compare(0, prefix.size(), prefix) == 0) return true;
                                     return false;
                                 }),
                  all.end());
        program_arguments() = all;
        for (const std::string& a : all) {
            if (!own_ && (a == "--help" || a == "-h" || a == "/?")) {
                help_ = true;
            } else if (a.size() > 2 && a.compare(0, 2, "--") == 0) {
                const std::size_t eq = a.find('=');
                if (eq == std::string::npos) values_[a.substr(2)] = "true";
                else values_[a.substr(2, eq - 2)] = a.substr(eq + 1);
            } else if (!own_) {
                errors_.push_back("argument inattendu : " + a);
            }
        }
    }

    bool help() const { return help_; }

    double get_f64(const char* name, double def)
    {
        const std::string* v = find(name);
        if (!v) return def;
        char* end = nullptr;
        const double x = std::strtod(v->c_str(), &end);
        if (end == v->c_str() || *end != '\0') { bad(name, *v, "nombre attendu"); return def; }
        return x;
    }

    // Entier : décimal, 0x pour l'hexadécimal, 0b pour le binaire, « _ » entre les chiffres (parse_i32).
    int32_t get_i32(const char* name, int32_t def)
    {
        const std::string* v = find(name);
        if (!v) return def;
        int32_t x = 0;
        if (!parse_i32(*v, x)) {
            bad(name, *v, "entier 32 bits attendu");
            return def;
        }
        return x;
    }

    // Un entier d'un autre type (0.39) : args.get_int<uint8_t>("voie", 3). Écrit comme get_i32 le lit.
    template <typename T>
    T get_int(const char* name, T def)
    {
        const std::string* v = find(name);
        if (!v) return def;
        T x = 0;
        if (!parse_int(*v, x)) {
            bad(name, *v, int_expected<T>().c_str());
            return def;
        }
        return x;
    }

    // Un flottant simple (0.39).
    float get_f32(const char* name, float def)
    {
        const std::string* v = find(name);
        if (!v) return def;
        char* end = nullptr;
        const double x = std::strtod(v->c_str(), &end);
        if (end == v->c_str() || *end != '\0') { bad(name, *v, "nombre attendu"); return def; }
        return static_cast<float>(x);
    }

    bool get_bool(const char* name, bool def)
    {
        const std::string* v = find(name);
        if (!v) return def;
        if (*v == "true" || *v == "1" || *v == "vrai" || *v == "oui") return true;
        if (*v == "false" || *v == "0" || *v == "faux" || *v == "non") return false;
        bad(name, *v, "true ou false attendu");
        return def;
    }

    std::string get_string(const char* name, const std::string& def)
    {
        const std::string* v = find(name);
        return v ? *v : def;
    }

    // Une énumération du projet (0.39) : --etat=Marche, par le nom de l'une de ses valeurs, ou par l'entier qu'elle
    // vaut. names : ses noms, pour les dire à qui en donne un autre. from_value est celle que fl_types.h déclare
    // pour cette énumération : le type de « def » la désigne.
    template <typename E>
    E get_enum(const char* name, E def, const char* names)
    {
        const std::string* v = find(name);
        if (!v) return def;
        bool found = false;
        E x = from_value(*v, def, found);
        int64_t number = 0;
        if (!found && parse_int(*v, number)) x = from_value(number, def, found);
        if (!found) {
            bad(name, *v, (std::string("l'une de ces valeurs attendue : ") + names).c_str());
            return def;
        }
        return x;
    }

    // Tableaux : valeurs séparées par des virgules, --mesures=1.5,2,3 ; --mesures= donne un tableau vide.
    std::vector<double> get_f64_array(const char* name, const std::vector<double>& def)
    {
        return array<double>(name, def, [this](const char* n, const std::string& item, double& x) {
            char* end = nullptr;
            x = std::strtod(item.c_str(), &end);
            if (end != item.c_str() && *end == '\0') return true;
            bad(n, item, "nombre attendu");
            return false;
        });
    }

    std::vector<int32_t> get_i32_array(const char* name, const std::vector<int32_t>& def)
    {
        return array<int32_t>(name, def, [this](const char* n, const std::string& item, int32_t& x) {
            if (parse_i32(item, x)) return true;
            bad(n, item, "entier 32 bits attendu");
            return false;
        });
    }

    template <typename T>
    std::vector<T> get_int_array(const char* name, const std::vector<T>& def)
    {
        return array<T>(name, def, [this](const char* n, const std::string& item, T& x) {
            if (parse_int(item, x)) return true;
            bad(n, item, int_expected<T>().c_str());
            return false;
        });
    }

    std::vector<float> get_f32_array(const char* name, const std::vector<float>& def)
    {
        return array<float>(name, def, [this](const char* n, const std::string& item, float& x) {
            char* end = nullptr;
            const double d = std::strtod(item.c_str(), &end);
            x = static_cast<float>(d);
            if (end != item.c_str() && *end == '\0') return true;
            bad(n, item, "nombre attendu");
            return false;
        });
    }

    std::vector<bool> get_bool_array(const char* name, const std::vector<bool>& def)
    {
        return array<bool>(name, def, [this](const char* n, const std::string& item, bool& x) {
            if (item == "true" || item == "1" || item == "vrai" || item == "oui") { x = true; return true; }
            if (item == "false" || item == "0" || item == "faux" || item == "non") { x = false; return true; }
            bad(n, item, "true ou false attendu");
            return false;
        });
    }

    std::vector<std::string> get_string_array(const char* name, const std::vector<std::string>& def)
    {
        return array<std::string>(name, def, [](const char*, const std::string& item, std::string& x) {
            x = item;
            return true;
        });
    }

    // À appeler après avoir lu toutes les entrées : signale les erreurs et les arguments inconnus.
    bool ok()
    {
        for (const auto& kv : values_)
            if (!own_ && !used_.count(kv.first)) errors_.push_back("argument inconnu : --" + kv.first);
        for (const std::string& e : errors_) std::fprintf(stderr, "Erreur : %s\n", e.c_str());
        return errors_.empty();
    }

private:
    const std::string* find(const char* name)
    {
        used_.insert(name);
        const auto it = values_.find(name);
        return it == values_.end() ? nullptr : &it->second;
    }
    void bad(const char* name, const std::string& value, const char* why)
    {
        errors_.push_back(std::string("--") + name + "=" + value + " : " + why);
    }

    // « entier 8 bits sans signe attendu », « entier 64 bits attendu ».
    template <typename T>
    static std::string int_expected()
    {
        return "entier " + std::to_string(bit_count<T>()) + " bits" + (std::is_signed_v<T> ? "" : " sans signe") + " attendu";
    }

    // Découpe la valeur d'une option aux virgules et convertit chaque élément.
    template <typename T, typename Parse>
    std::vector<T> array(const char* name, const std::vector<T>& def, Parse parse)
    {
        const std::string* v = find(name);
        if (!v) return def;
        std::vector<T> out;
        if (v->empty()) return out;
        std::size_t start = 0;
        for (;;) {
            const std::size_t comma = v->find(',', start);
            std::string item = v->substr(start, comma == std::string::npos ? std::string::npos : comma - start);
            while (!item.empty() && item.front() == ' ') item.erase(item.begin());
            while (!item.empty() && item.back() == ' ') item.pop_back();
            T x{};
            if (!parse(name, item, x)) return def;
            out.push_back(x);
            if (comma == std::string::npos) break;
            start = comma + 1;
        }
        return out;
    }

    std::map<std::string, std::string> values_;
    std::set<std::string> used_;
    std::vector<std::string> errors_;
    bool help_ = false;
    bool own_ = false;
};

// Une erreur que rien n'a attrapée : à appeler dans le bloc catch de main(). Affiche l'erreur et
// rend le code de sortie du programme, 1.
// Le texte de cette erreur, tel qu'il s'affiche : « Erreur 5 : le fichier n'existe pas (Lire un fichier) ».
inline std::string uncaught_text()
{
    const Error e = current_error();
    std::string text = "Erreur " + std::to_string(e.code);
    if (!e.message.empty()) text += " : " + e.message;
    if (!e.origin.empty()) text += " (" + e.origin + ")";
    return text;
}

inline int uncaught_error()
{
    const std::string text = uncaught_text();
    std::fflush(stdout);
    std::fprintf(stderr, "%s\n", text.c_str());
    return 1;
}

#endif  // FLRT_MAIN

}  // namespace flrt
