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
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <limits>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#if defined(FLRT_MAIN)
#include <map>
#include <set>
#endif

#if defined(_WIN32)
// Déclarations minimales pour éviter d'inclure <windows.h> (et ses macros) dans le code généré.
extern "C" __declspec(dllimport) int __stdcall SetConsoleOutputCP(unsigned int);
extern "C" __declspec(dllimport) int __stdcall SetConsoleCP(unsigned int);
extern "C" __declspec(dllimport) void __stdcall Sleep(unsigned long);
#else
#include <sched.h>
#include <sys/wait.h>
#include <time.h>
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

// Conversion numérique d'une valeur ou, élément par élément, d'un tableau :
// flrt::converted<std::vector<double>>(entiers).
template <typename To, typename From>
struct Converter {
    static To run(const From& x)
    {
        if constexpr (std::is_integral_v<To> && std::is_floating_point_v<From>) return static_cast<To>(to_i32(x));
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

inline std::string to_string(double x)
{
    char buf[48];
    std::snprintf(buf, sizeof buf, "%.15g", x);
    return std::string(buf);
}
inline std::string to_string(int32_t x) { return std::to_string(x); }
inline std::string to_string(bool x) { return x ? "true" : "false"; }
inline std::string to_string(const std::string& s) { return s; }

// Tableau : [1, 2.5, 3] ; les chaînes y sont entre guillemets, les tableaux de tableaux s'emboîtent.
template <typename T>
inline std::string to_string(const std::vector<T>& a);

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

// Chaîne -> flottant : 0 si la chaîne ne commence pas par un nombre.
inline double to_f64(const std::string& s)
{
    return std::strtod(s.c_str(), nullptr);
}

// ----------------------------------------------------------------------------------------
// Affichage
// ----------------------------------------------------------------------------------------

inline void write_line(const std::string& s)
{
    std::fwrite(s.data(), 1, s.size(), stdout);
    std::fputc('\n', stdout);
    std::fflush(stdout);   // sortie immédiate, même redirigée vers un tube
}

template <typename T>
inline void print(const T& x) { write_line(to_string(x)); }

// Affichage d'une sortie du VI principal : « nom = valeur ».
template <typename T>
inline void show(const char* label, const T& x)
{
    write_line(std::string(label) + " = " + to_string(x));
}

// ----------------------------------------------------------------------------------------
// Arithmétique
// ----------------------------------------------------------------------------------------

// Quotient arrondi vers -infini ; division par zéro -> 0.
template <typename T>
inline T quotient(T x, T y)
{
    if (y == T(0)) return T(0);
    if constexpr (std::is_integral_v<T>) {
        if (y == T(-1)) return static_cast<T>(0u - static_cast<std::make_unsigned_t<T>>(x));
        T q = static_cast<T>(x / y);
        const T r = static_cast<T>(x % y);
        if (r != 0 && ((r < 0) != (y < 0))) --q;
        return q;
    } else {
        return std::floor(x / y);
    }
}

// Reste associé à quotient() (même signe que y) ; division par zéro -> x.
template <typename T>
inline T remainder(T x, T y)
{
    if (y == T(0)) return x;
    if constexpr (std::is_integral_v<T>) {
        if (y == T(-1)) return T(0);
        T r = static_cast<T>(x % y);
        if (r != 0 && ((r < 0) != (y < 0))) r = static_cast<T>(r + y);
        return r;
    } else {
        return x - y * std::floor(x / y);
    }
}

// Signe : -1, 0 ou 1 (0 aussi pour « pas un nombre »).
template <typename T>
inline T sign(T x)
{
    return static_cast<T>((x > T(0)) - (x < T(0)));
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

// Nombre aléatoire uniforme dans [0, 1[ : générateur splitmix64, graine tirée de l'horloge.
inline double random01()
{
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

template <typename T>
inline T sum(const std::vector<T>& a)
{
    T s{};
    for (const T& x : a) s = static_cast<T>(s + x);
    return s;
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

// ----------------------------------------------------------------------------------------
// Temps
// ----------------------------------------------------------------------------------------

inline void wait_ms(int32_t ms)
{
    if (ms <= 0) return;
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

    // Fin d'un tour : attend l'échéance du suivant.
    void wait(double period_ms)
    {
        clock::time_point due = due_ + span(period_ms);
        const clock::time_point now = clock::now();
        if (now >= due) {
            late_ = period_ms > 0;
            due = now;
        } else {
            late_ = false;
            sleep_until(due);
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

// ----------------------------------------------------------------------------------------
// Saisie au clavier et commandes du système
// ----------------------------------------------------------------------------------------

// Code de l'erreur levée par une demande de saisie quand il n'y a plus rien à lire.
constexpr int32_t kNoInput = -2;

// Écrit un texte sans retour à la ligne : une invite, le début d'une ligne.
inline void write_text(const std::string& s)
{
    std::fwrite(s.data(), 1, s.size(), stdout);
    std::fflush(stdout);
}

// Lit une ligne de l'entrée standard, sans son retour à la ligne. Faux quand il n'y a plus rien à
// lire : l'entrée est vide, ou la saisie a été déclarée terminée.
inline bool next_line(std::string& line)
{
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
    for (;;) {
        double x = 0;
        if (typed_number(ask_text(prompt, where), x)) return x;
        write_line("Un nombre est attendu, par exemple 12 ou 3,5.");
    }
}

// « Demander un entier » : redemande tant que la réponse n'est pas un entier de 32 bits.
inline int32_t ask_i32(const std::string& prompt, const char* where)
{
    for (;;) {
        const std::string text = ask_text(prompt, where);
        const char* begin = text.c_str();
        char* end = nullptr;
        const long long x = std::strtoll(begin, &end, 10);
        while (end != begin && (*end == ' ' || *end == '\t')) ++end;
        if (end != begin && *end == '\0' && x >= (std::numeric_limits<int32_t>::min)() && x <= (std::numeric_limits<int32_t>::max)())
            return static_cast<int32_t>(x);
        write_line("Un nombre entier est attendu, par exemple 12 ou -3.");
    }
}

// « Demander oui ou non » : o, oui, y, yes, 1, v, vrai, true ; n, non, no, 0, f, faux, false.
inline bool ask_bool(const std::string& prompt, const char* where)
{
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

#if defined(FLRT_MAIN)

// ----------------------------------------------------------------------------------------
// Arguments de la ligne de commande : --nom=valeur pour chaque entrée du VI principal
// ----------------------------------------------------------------------------------------

class Args {
public:
    Args(int argc, char** argv)
    {
        for (int i = 1; i < argc; ++i) {
            const std::string a = argv[i];
            if (a == "--help" || a == "-h" || a == "/?") {
                help_ = true;
            } else if (a.size() > 2 && a.compare(0, 2, "--") == 0) {
                const std::size_t eq = a.find('=');
                if (eq == std::string::npos) values_[a.substr(2)] = "true";
                else values_[a.substr(2, eq - 2)] = a.substr(eq + 1);
            } else {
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

    int32_t get_i32(const char* name, int32_t def)
    {
        const std::string* v = find(name);
        if (!v) return def;
        char* end = nullptr;
        const long long x = std::strtoll(v->c_str(), &end, 10);
        if (end == v->c_str() || *end != '\0' || x < (std::numeric_limits<int32_t>::min)() ||
            x > (std::numeric_limits<int32_t>::max)()) {
            bad(name, *v, "entier 32 bits attendu");
            return def;
        }
        return static_cast<int32_t>(x);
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
            char* end = nullptr;
            const long long v = std::strtoll(item.c_str(), &end, 10);
            if (end != item.c_str() && *end == '\0' && v >= (std::numeric_limits<int32_t>::min)() &&
                v <= (std::numeric_limits<int32_t>::max)()) {
                x = static_cast<int32_t>(v);
                return true;
            }
            bad(n, item, "entier 32 bits attendu");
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
            if (!used_.count(kv.first)) errors_.push_back("argument inconnu : --" + kv.first);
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
};

// Une erreur que rien n'a attrapée : à appeler dans le bloc catch de main(). Affiche l'erreur et
// rend le code de sortie du programme, 1.
inline int uncaught_error()
{
    const Error e = current_error();
    std::string text = "Erreur " + std::to_string(e.code);
    if (!e.message.empty()) text += " : " + e.message;
    if (!e.origin.empty()) text += " (" + e.origin + ")";
    std::fflush(stdout);
    std::fprintf(stderr, "%s\n", text.c_str());
    return 1;
}

#endif  // FLRT_MAIN

}  // namespace flrt
