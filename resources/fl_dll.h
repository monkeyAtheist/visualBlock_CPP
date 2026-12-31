// fl_dll.h — les bibliothèques (DLL) des programmes générés par Filaire (0.49). En-tête seul, C++17, copié dans build/gen
// avec dll_transport.h et dll_transport.cpp quand un VI appelle une fonction d'une bibliothèque.
//
// Chaque bibliothèque du projet a son en-tête généré, fl_dll_<nom>.h : un objet Library (son nom, son fichier pour ce
// système), et une fonction par fonction de la DLL, qui convertit et appelle. L'adresse de la fonction se cherche au
// premier appel (Function::get), après le chargement de la DLL s'il le faut, et se garde jusqu'à ce que la bibliothèque
// soit déchargée.
//
// Où la DLL se cherche, quand son fichier est un nom seul (« ftd2xx.dll ») : à côté du programme, puis là où le système
// cherche (sous Windows, ses dossiers et le PATH ; ailleurs, LD_LIBRARY_PATH et les dossiers des bibliothèques). Un chemin
// relatif se lit depuis le dossier du programme, puis depuis le dossier courant ; un chemin absolu, tel quel.
//
// Les erreurs ont le code -14 (kDllError) : DLL introuvable, de la mauvaise architecture, fonction absente, taille de
// tampon impossible. Une fonction dont le résultat dit un échec (selon son réglage) lève une erreur qui porte ce
// résultat, ou le code d'erreur du système.
#pragma once

#include <algorithm>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <type_traits>
#include <vector>
#if defined(FLRT_TASKS)
#include <mutex>
#endif

#include "fl_runtime.h"
#include "dll_transport.h"

// La convention d'appel déclarée : elle ne compte que sous Windows en 32 bits.
#if defined(_WIN32) && !defined(_WIN64) && !defined(_M_ARM)
#define FLRT_DLL_STDCALL __stdcall
#define FLRT_DLL_CDECL __cdecl
#define FLRT_DLL_FASTCALL __fastcall
#else
#define FLRT_DLL_STDCALL
#define FLRT_DLL_CDECL
#define FLRT_DLL_FASTCALL
#endif

// Le fichier de la bibliothèque sur ce système.
#if defined(_WIN32)
#define FLRT_DLL_FILE(windows, linux, macos) windows
#elif defined(__APPLE__)
#define FLRT_DLL_FILE(windows, linux, macos) macos
#else
#define FLRT_DLL_FILE(windows, linux, macos) linux
#endif

namespace flrt {
namespace dll {

constexpr int32_t kDllError = -14;

// Une adresse sur un fil (u64), et retour.
template <typename P>
inline P pointer(uint64_t v)
{
    return reinterpret_cast<P>(static_cast<uintptr_t>(v));
}
template <typename P>
inline uint64_t address(P p)
{
    return static_cast<uint64_t>(reinterpret_cast<uintptr_t>(p));
}

// Les octets que les paramètres occupent sur la pile en 32 bits : le « @8 » des noms des fonctions __stdcall.
template <typename... A>
constexpr int stack_bytes()
{
    return (0 + ... + static_cast<int>((sizeof(A) + 3) / 4 * 4));
}

// La taille d'un tampon, lue sur une entrée : de 0 à 2^28 éléments.
template <typename T>
inline std::size_t count(T value, const char* name, const char* where)
{
    long long n = 0;
    std::string shown;
    if constexpr (std::is_floating_point<T>::value) {
        // Un flottant hors de toute taille ne se convertit pas (ce serait indéfini) : il se dit tel quel.
        if (!(value >= 0 && value <= static_cast<T>(1LL << 28))) {
            char text[64];
            std::snprintf(text, sizeof text, "%g", static_cast<double>(value));
            shown = text;
            n = -1;
        } else {
            n = static_cast<long long>(value);
        }
    } else {
        shown = std::to_string(value);
        bool negative = false;
        if constexpr (std::is_signed<T>::value) negative = value < 0;
        if (negative) n = -1;
        else n = static_cast<unsigned long long>(value) > (1ULL << 28) ? (1LL << 28) + 1 : static_cast<long long>(value);
    }
    if (n < 0 || n > (1LL << 28))
        throw Error(kDllError, std::string("la taille « ") + name + " » vaut " + shown + " : un tampon de 0 à 268435456 éléments est attendu",
                    where ? where : "");
    return static_cast<std::size_t>(n);
}

// --- Chaînes -------------------------------------------------------------------------------------------------------------

inline std::string encode(const std::string& utf8, bool ansi) { return ansi ? fl::dll::to_ansi(utf8) : utf8; }

inline std::string decode(const char* p, std::size_t max, bool ansi)
{
    if (!p) return std::string();
    std::size_t n = 0;
    while (n < max && p[n]) ++n;
    const std::string s(p, n);
    return ansi ? fl::dll::from_ansi(s) : s;
}
inline std::string decode(const char* p, bool ansi) { return p ? decode(p, std::strlen(p), ansi) : std::string(); }

inline std::wstring widen(const std::string& utf8) { return fl::dll::widen(utf8); }

inline std::string narrow(const wchar_t* p, std::size_t max)
{
    if (!p) return std::string();
    std::size_t n = 0;
    while (n < max && p[n]) ++n;
    return fl::dll::narrow(p, n);
}
inline std::string narrow(const wchar_t* p)
{
    if (!p) return std::string();
    std::size_t n = 0;
    while (p[n]) ++n;
    return fl::dll::narrow(p, n);
}

// Une chaîne dans un tableau de caractères de taille fixe d'une struct (char nom[16]) : coupée s'il le faut, entre deux
// caractères (en UTF-8, pas au milieu d'un « é »), toujours terminée par un zéro, le reste à zéro.
inline void put_string(const std::string& v, char* dst, std::size_t n, bool ansi)
{
    if (n == 0) return;
    const std::string s = encode(v, ansi);
    std::size_t k = (std::min)(s.size(), n - 1);
    if (!ansi)
        while (k > 0 && k < s.size() && (static_cast<unsigned char>(s[k]) & 0xC0) == 0x80) --k;
    std::memcpy(dst, s.data(), k);
    std::memset(dst + k, 0, n - k);
}
inline std::string get_string(const char* src, std::size_t n, bool ansi) { return decode(src, n, ansi); }

inline void put_wstring(const std::string& v, wchar_t* dst, std::size_t n)
{
    if (n == 0) return;
    const std::wstring w = widen(v);
    std::size_t k = (std::min)(w.size(), n - 1);
    // En UTF-16 (Windows), pas entre les deux moitiés d'un caractère hors du plan de base.
    if (sizeof(wchar_t) == 2 && k > 0 && k < w.size() && static_cast<unsigned>(w[k - 1]) >= 0xD800u && static_cast<unsigned>(w[k - 1]) <= 0xDBFFu) --k;
    for (std::size_t i = 0; i < n; ++i) dst[i] = i < k ? w[i] : L'\0';
}
inline std::string get_wstring(const wchar_t* src, std::size_t n) { return narrow(src, n); }

// --- La bibliothèque ------------------------------------------------------------------------------------------------------

class Library {
public:
    Library(const char* name, const char* file) : name_(name ? name : ""), file_(file ? file : "") {}
    Library(const Library&) = delete;
    Library& operator=(const Library&) = delete;
    // Rien n'est déchargé à la fin du programme : le système s'en charge, et l'ordre de destruction des objets statiques
    // pourrait décharger la DLL avant qu'on en ait fini.

    // Charge la bibliothèque si elle ne l'est pas : depuis path s'il n'est pas vide, sinon depuis son fichier. Rend le
    // chemin de la DLL chargée.
    std::string load(const std::string& path, const char* where)
    {
#if defined(FLRT_TASKS)
        std::lock_guard<std::mutex> lock(mutex_);
#endif
        open(path, where);
        return path_;
    }

    // Décharge la bibliothèque ; vrai si elle était chargée. Les adresses déjà trouvées ne servent plus.
    bool unload()
    {
#if defined(FLRT_TASKS)
        std::lock_guard<std::mutex> lock(mutex_);
#endif
        if (!handle_) return false;
        fl::dll::close(handle_);
        handle_ = nullptr;
        path_.clear();
        generation_.fetch_add(1);
        return true;
    }

    bool loaded() const
    {
#if defined(FLRT_TASKS)
        std::lock_guard<std::mutex> lock(mutex_);
#endif
        return handle_ != nullptr;
    }

    // L'adresse d'une fonction, la bibliothèque chargée au besoin. stackBytes et stdcall : pour le nom décoré qu'une DLL
    // de 32 bits peut exporter (« _FT_Open@8 », ou « FT_Open@8 » d'une DLL faite par MinGW).
    void* symbol(const char* fname, int stackBytes, bool stdcall, const char* where)
    {
#if defined(FLRT_TASKS)
        std::lock_guard<std::mutex> lock(mutex_);
#endif
        return find(fname, stackBytes, stdcall, where);
    }

    // De même, et l'adresse se garde dans ce cache (celui d'une Function), avec la génération de la bibliothèque : le
    // tout sous le verrou, pour qu'un cache ne garde jamais l'adresse d'une génération passée avec le numéro d'une autre.
    void* resolve(std::atomic<void*>& cache, std::atomic<unsigned>& cacheGeneration, const char* fname, int stackBytes, bool stdcall,
                  const char* where)
    {
#if defined(FLRT_TASKS)
        std::lock_guard<std::mutex> lock(mutex_);
#endif
        const unsigned g = generation_.load();
        if (cacheGeneration.load(std::memory_order_acquire) == g) {
            void* p = cache.load(std::memory_order_acquire);
            if (p && handle_) return p;   // une autre tâche vient de la trouver
        }
        void* p = find(fname, stackBytes, stdcall, where);   // peut charger : la génération ne change pas
        cache.store(p, std::memory_order_release);
        cacheGeneration.store(g, std::memory_order_release);
        return p;
    }

    unsigned generation() const { return generation_.load(); }
    const std::string& name() const { return name_; }

private:
    // Le verrou tenu.
    void* find(const char* fname, int stackBytes, bool stdcall, const char* where)
    {
        open(std::string(), where);
        void* p = fl::dll::symbol(handle_, fname);
#if defined(_WIN32) && !defined(_WIN64)
        const std::string decorated = "_" + std::string(fname) + "@" + std::to_string(stackBytes);
        if (!p && stdcall) p = fl::dll::symbol(handle_, decorated.c_str());
        if (!p && stdcall) p = fl::dll::symbol(handle_, decorated.c_str() + 1);
#else
        (void)stackBytes;
        (void)stdcall;
#endif
        if (!p)
            throw Error(kDllError,
                        "la fonction « " + std::string(fname) + " » n'est pas dans la bibliothèque « " + name_ + " » (" + path_ +
                            ") : la DLL n'exporte aucune fonction de ce nom",
                        where ? where : "");
        return p;
    }

    // Le verrou tenu.
    void open(const std::string& path, const char* where)
    {
        if (handle_) return;
        std::vector<std::string> tries;
        std::string shown;
        if (!path.empty()) {
            tries.push_back(path);
            shown = path;
        } else {
            if (file_.empty())
                throw Error(kDllError,
                            "la bibliothèque « " + name_ + " » n'a pas de fichier pour " + fl::dll::system_name() + " : donnez-le sur sa page",
                            where ? where : "");
            shown = file_;
            const std::string dir = fl::dll::exe_dir();
            if (fl::dll::is_absolute(file_)) {
                tries.push_back(file_);
            } else if (fl::dll::has_folder(file_)) {
                if (!dir.empty()) tries.push_back(dir + "/" + file_);
                tries.push_back(file_);
            } else {
                if (!dir.empty() && fl::dll::exists(dir + "/" + file_)) tries.push_back(dir + "/" + file_);
                tries.push_back(file_);   // là où le système cherche
            }
        }
        std::string reason;
        for (const std::string& t : tries) {
            const fl::dll::Opened o = fl::dll::open(t);
            if (o.handle) {
                handle_ = o.handle;
                path_ = fl::dll::module_path(o.handle, t);
                return;
            }
            // La première raison qui dit autre chose que « introuvable » est la plus utile.
            if (reason.empty() || reason == "introuvable") reason = o.reason;
        }
        if (reason == "introuvable") {
            if (!path.empty() || fl::dll::is_absolute(file_)) reason = "introuvable";
            else if (fl::dll::has_folder(file_)) reason = "introuvable : ni depuis le dossier du programme, ni depuis le dossier courant";
            else
                reason = std::string("introuvable : ni à côté du programme, ni ") +
                         (std::string(fl::dll::system_name()) == "Windows" ? "dans les dossiers de Windows et du PATH" : "dans les dossiers des bibliothèques du système");
        }
        throw Error(kDllError, "la bibliothèque « " + name_ + " » (" + shown + ") ne se charge pas : " + reason, where ? where : "");
    }

    std::string name_;
    std::string file_;
    std::string path_;
    void* handle_ = nullptr;
    std::atomic<unsigned> generation_{1};
#if defined(FLRT_TASKS)
    mutable std::mutex mutex_;
#endif
};

// Une fonction d'une bibliothèque, de type F (un pointeur de fonction) : son adresse, trouvée au premier appel.
template <typename F>
class Function {
    static_assert(sizeof(F) == sizeof(void*), "une adresse de fonction a la taille d'une adresse");

public:
    Function(Library& lib, const char* name, int stackBytes, bool stdcall) : lib_(lib), name_(name), stack_(stackBytes), stdcall_(stdcall) {}

    F get(const char* where)
    {
        // Sans verrou quand l'adresse est connue pour la génération en cours : la génération se lit d'abord, l'adresse
        // ensuite (elle a été écrite avant la génération, sous le verrou de la bibliothèque).
        void* p = nullptr;
        if (gen_.load(std::memory_order_acquire) == lib_.generation()) p = ptr_.load(std::memory_order_acquire);
        if (!p) p = lib_.resolve(ptr_, gen_, name_, stack_, stdcall_, where);
        F f;
        std::memcpy(&f, &p, sizeof f);
        return f;
    }

private:
    Library& lib_;
    const char* name_;
    int stack_;
    bool stdcall_;
    std::atomic<void*> ptr_{nullptr};
    std::atomic<unsigned> gen_{0};
};

// --- Les échecs -----------------------------------------------------------------------------------------------------------

inline int last_error() { return fl::dll::last_error(); }

// Le résultat dit un échec : l'erreur porte ce résultat.
[[noreturn]] inline void failed(const Library& lib, const char* fname, long long value, const char* where)
{
    const int32_t code = value == 0 ? kDllError : static_cast<int32_t>(value);
    throw Error(code, "« " + std::string(fname) + " » (bibliothèque « " + lib.name() + " ») a échoué : elle rend " + std::to_string(value),
                where ? where : "");
}

// Le résultat dit un échec dont le système garde la cause (GetLastError, errno) : l'erreur porte son code.
[[noreturn]] inline void failed_system(const Library& lib, const char* fname, int error, const char* where)
{
    std::string message = "« " + std::string(fname) + " » (bibliothèque « " + lib.name() + " ») a échoué";
    if (error != 0) message += " : " + fl::dll::error_text(error) + " (erreur " + std::to_string(error) + ")";
    throw Error(error != 0 ? static_cast<int32_t>(error) : kDllError, message, where ? where : "");
}

}  // namespace dll
}  // namespace flrt
