// dll_transport.cpp — ce que les bibliothèques (DLL) des programmes générés demandent au système (Filaire 0.49). Voir
// dll_transport.h.
//
// Sous Windows : LoadLibraryW pour un nom seul (le système le cherche dans son ordre : le dossier du programme, celui
// de Windows, le PATH…), LoadLibraryExW avec LOAD_WITH_ALTERED_SEARCH_PATH pour un chemin (les DLL dont elle dépend se
// cherchent alors d'abord à côté d'elle), le tout sans boîte de dialogue d'erreur (SetErrorMode). Les messages de
// Windows sont dans sa langue : FormatMessageW, converti en UTF-8. Ailleurs : dlopen avec RTLD_NOW (toutes les
// fonctions résolues tout de suite : une dépendance qui manque se dit au chargement, pas au premier appel).
#include "dll_transport.h"

#include <cerrno>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <dlfcn.h>
#include <sys/stat.h>
#include <unistd.h>
#if defined(__linux__)
#include <link.h>
#endif
#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif
#endif

namespace fl {
namespace dll {

namespace {

#if !defined(_WIN32)
// UTF-8 vers UTF-32 (wchar_t de 32 bits) ; une séquence invalide donne U+FFFD.
std::wstring utf8To32(const std::string& s)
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
        // Ni hors d'Unicode, ni une moitié de paire UTF-16, ni une forme trop longue (« / » écrit sur deux octets).
        const unsigned long least = more == 1 ? 0x80ul : more == 2 ? 0x800ul : more == 3 ? 0x10000ul : 0ul;
        if (!ok || cp > 0x10FFFFul || (cp >= 0xD800ul && cp <= 0xDFFFul) || cp < least) {
            out += static_cast<wchar_t>(0xFFFD);
            ++i;
            continue;
        }
        out += static_cast<wchar_t>(cp);
        i += static_cast<std::size_t>(more) + 1;
    }
    return out;
}

std::string utf32To8(const wchar_t* w, std::size_t n)
{
    std::string out;
    for (std::size_t i = 0; i < n; ++i) {
        unsigned long cp = static_cast<unsigned long>(w[i]);
        if (cp > 0x10FFFFul || (cp >= 0xD800ul && cp <= 0xDFFFul)) cp = 0xFFFD;
        if (cp < 0x80) {
            out += static_cast<char>(cp);
        } else if (cp < 0x800) {
            out += static_cast<char>(0xC0 | (cp >> 6));
            out += static_cast<char>(0x80 | (cp & 0x3F));
        } else if (cp < 0x10000) {
            out += static_cast<char>(0xE0 | (cp >> 12));
            out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
            out += static_cast<char>(0x80 | (cp & 0x3F));
        } else {
            out += static_cast<char>(0xF0 | (cp >> 18));
            out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
            out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
            out += static_cast<char>(0x80 | (cp & 0x3F));
        }
    }
    return out;
}
#endif

#if defined(_WIN32)
std::wstring toWide(const std::string& s, UINT page)
{
    if (s.empty()) return std::wstring();
    const int n = MultiByteToWideChar(page, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<std::size_t>(n), L'\0');
    MultiByteToWideChar(page, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

std::string fromWide(const wchar_t* w, std::size_t len, UINT page)
{
    if (!w || len == 0) return std::string();
    const int n = WideCharToMultiByte(page, 0, w, static_cast<int>(len), nullptr, 0, nullptr, nullptr);
    if (n <= 0) return std::string();
    std::string s(static_cast<std::size_t>(n), '\0');
    WideCharToMultiByte(page, 0, w, static_cast<int>(len), &s[0], n, nullptr, nullptr);
    return s;
}

std::string moduleFile(HMODULE h)
{
    std::vector<wchar_t> buffer(512);
    for (int attempt = 0; attempt < 6; ++attempt) {
        const DWORD n = GetModuleFileNameW(h, buffer.data(), static_cast<DWORD>(buffer.size()));
        if (n == 0) return std::string();
        if (n < buffer.size()) return fromWide(buffer.data(), n, CP_UTF8);
        buffer.resize(buffer.size() * 2);
    }
    return std::string();
}
#endif

}  // namespace

std::wstring widen(const std::string& utf8)
{
#if defined(_WIN32)
    return toWide(utf8, CP_UTF8);
#else
    return utf8To32(utf8);
#endif
}

std::string narrow(const wchar_t* text, std::size_t length)
{
#if defined(_WIN32)
    return fromWide(text, length, CP_UTF8);
#else
    return text ? utf32To8(text, length) : std::string();
#endif
}

std::string to_ansi(const std::string& utf8)
{
#if defined(_WIN32)
    const std::wstring w = toWide(utf8, CP_UTF8);
    return fromWide(w.data(), w.size(), CP_ACP);
#else
    return utf8;
#endif
}

std::string from_ansi(const std::string& ansi)
{
#if defined(_WIN32)
    const std::wstring w = toWide(ansi, CP_ACP);
    return fromWide(w.data(), w.size(), CP_UTF8);
#else
    return ansi;
#endif
}

int last_error()
{
#if defined(_WIN32)
    return static_cast<int>(GetLastError());
#else
    return errno;
#endif
}

std::string error_text(int code)
{
#if defined(_WIN32)
    wchar_t buffer[512];
    const DWORD n = FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, static_cast<DWORD>(code), 0, buffer,
                                   static_cast<DWORD>(sizeof buffer / sizeof buffer[0]), nullptr);
    std::string s = n ? fromWide(buffer, n, CP_UTF8) : std::string();
#else
    std::string s = std::strerror(code);
#endif
    while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ' || s.back() == '.')) s.pop_back();
    return s.empty() ? "erreur " + std::to_string(code) : s;
}

const char* architecture()
{
#if defined(_M_ARM64) || defined(__aarch64__)
    return "ARM64";
#elif defined(_M_X64) || defined(__x86_64__)
    return "x64";
#elif defined(_M_IX86) || defined(__i386__)
    return "x86 (32 bits)";
#elif defined(_M_ARM) || defined(__arm__)
    return "ARM (32 bits)";
#else
    return "inconnue";
#endif
}

const char* system_name()
{
#if defined(_WIN32)
    return "Windows";
#elif defined(__APPLE__)
    return "macOS";
#else
    return "Linux";
#endif
}

bool is_absolute(const std::string& path)
{
#if defined(_WIN32)
    if (path.size() >= 2 && path[1] == ':') return true;   // « C:\… »
    return path.size() >= 2 && (path[0] == '\\' || path[0] == '/') && (path[1] == '\\' || path[1] == '/');   // « \\serveur\… »
#else
    return !path.empty() && path[0] == '/';
#endif
}

bool has_folder(const std::string& path)
{
#if defined(_WIN32)
    return path.find('\\') != std::string::npos || path.find('/') != std::string::npos || path.find(':') != std::string::npos;
#else
    return path.find('/') != std::string::npos;
#endif
}

bool exists(const std::string& path)
{
#if defined(_WIN32)
    const std::wstring w = toWide(path, CP_UTF8);
    const DWORD a = GetFileAttributesW(w.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
#else
    struct stat st;
    return ::stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode);
#endif
}

std::string exe_dir()
{
    std::string exe;
#if defined(_WIN32)
    exe = moduleFile(nullptr);
    const std::size_t cut = exe.find_last_of("\\/");
#else
#if defined(__APPLE__)
    char buffer[4096];
    uint32_t size = sizeof buffer;
    if (_NSGetExecutablePath(buffer, &size) == 0) exe = buffer;
#else
    std::vector<char> buffer(4096);
    const ssize_t n = ::readlink("/proc/self/exe", buffer.data(), buffer.size() - 1);
    if (n > 0) exe.assign(buffer.data(), static_cast<std::size_t>(n));
#endif
    const std::size_t cut = exe.find_last_of('/');
#endif
    return cut == std::string::npos ? std::string() : exe.substr(0, cut);
}

Opened open(const std::string& path)
{
    Opened o;
#if defined(_WIN32)
    // Des barres obliques inverses : LoadLibrary n'accepte pas les autres dans un chemin.
    std::string native = path;
    for (char& c : native)
        if (c == '/') c = '\\';
    std::wstring w = toWide(native, CP_UTF8);
    if (has_folder(path)) {
        // Un chemin entier : LOAD_WITH_ALTERED_SEARCH_PATH le veut ainsi (Windows ne dit pas ce qu'il fait d'un chemin
        // relatif). Un chemin relatif part du dossier courant.
        std::vector<wchar_t> full(MAX_PATH);
        DWORD n = GetFullPathNameW(w.c_str(), static_cast<DWORD>(full.size()), full.data(), nullptr);
        if (n >= full.size()) {
            full.resize(static_cast<std::size_t>(n) + 1);
            n = GetFullPathNameW(w.c_str(), static_cast<DWORD>(full.size()), full.data(), nullptr);
        }
        if (n > 0 && n < full.size()) w.assign(full.data(), n);
    }
    // Ni boîte « disque absent », ni « point d'entrée introuvable » : l'échec revient au programme, qui le dit.
    const UINT before = SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX);
    HMODULE h = has_folder(path) ? LoadLibraryExW(w.c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH) : LoadLibraryW(w.c_str());
    const DWORD code = h ? 0 : GetLastError();
    SetErrorMode(before);
    if (h) {
        o.handle = static_cast<void*>(h);
        return o;
    }
    o.code = static_cast<int>(code);
    const bool here = has_folder(path) && exists(path);
    switch (code) {
        case 2:      // ERROR_FILE_NOT_FOUND
        case 3:      // ERROR_PATH_NOT_FOUND
        case 126:    // ERROR_MOD_NOT_FOUND : elle, ou l'une des DLL dont elle dépend
            o.reason = here ? "elle est bien là, mais l'une des DLL dont elle a besoin manque (erreur " + std::to_string(code) + ")" : "introuvable";
            break;
        case 193:    // ERROR_BAD_EXE_FORMAT
        case 216:    // ERROR_EXE_MACHINE_TYPE_MISMATCH
            o.reason = std::string("elle n'est pas faite pour ce programme, qui est en ") + architecture() +
                       " : une DLL 32 bits ne se charge pas dans un programme 64 bits, ni une DLL x64 dans un programme ARM64, et inversement (erreur " +
                       std::to_string(code) + ")";
            break;
        case 1114:   // ERROR_DLL_INIT_FAILED
            o.reason = "son initialisation a échoué (sa fonction DllMain a rendu une erreur, 1114)";
            break;
        case 5:      // ERROR_ACCESS_DENIED
            o.reason = "accès refusé (erreur 5)";
            break;
        default:
            o.reason = error_text(static_cast<int>(code)) + " (erreur " + std::to_string(code) + ")";
            break;
    }
#else
    void* h = ::dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
    if (h) {
        o.handle = h;
        return o;
    }
    const char* e = ::dlerror();
    const std::string text = e ? e : "erreur inconnue";
    o.code = -1;
    const bool here = has_folder(path) && exists(path);
    if (has_folder(path) && !here) o.reason = "introuvable";
    else if (text.find("wrong ELF class") != std::string::npos || text.find("wrong architecture") != std::string::npos ||
             text.find("incompatible architecture") != std::string::npos || text.find("ELF file's machine") != std::string::npos)
        o.reason = std::string("elle n'est pas faite pour ce programme, qui est en ") + architecture() + " (" + text + ")";
    else if (text.find("invalid ELF header") != std::string::npos || text.find("file too short") != std::string::npos ||
             text.find("not a mach-o file") != std::string::npos)
        o.reason = "ce n'est pas une bibliothèque que ce système sait charger (" + text + ")";
    else if (text.find("cannot open shared object file") != std::string::npos || text.find("No such file") != std::string::npos) {
        // Elle-même (un nom seul que le système ne trouve pas : le message commence par ce nom), ou l'une des
        // bibliothèques dont elle dépend.
        const bool itself = !has_folder(path) && text.compare(0, path.size() + 1, path + ":") == 0;
        if (itself) o.reason = "introuvable";
        else o.reason = std::string(here ? "elle est bien là" : "elle est trouvée") + ", mais l'une des bibliothèques dont elle a besoin manque (" + text + ")";
    } else o.reason = text;
#endif
    return o;
}

void* symbol(void* handle, const char* name)
{
    if (!handle || !name) return nullptr;
#if defined(_WIN32)
    const FARPROC f = GetProcAddress(static_cast<HMODULE>(handle), name);
    void* p = nullptr;
    static_assert(sizeof p == sizeof f, "une adresse de fonction a la taille d'une adresse");
    std::memcpy(&p, &f, sizeof p);
    return p;
#else
    ::dlerror();
    return ::dlsym(handle, name);
#endif
}

void close(void* handle)
{
    if (!handle) return;
#if defined(_WIN32)
    FreeLibrary(static_cast<HMODULE>(handle));
#else
    ::dlclose(handle);
#endif
}

std::string module_path(void* handle, const std::string& fallback)
{
#if defined(_WIN32)
    const std::string p = moduleFile(static_cast<HMODULE>(handle));
    return p.empty() ? fallback : p;
#elif defined(__linux__)
    // Le chemin que le chargeur a trouvé (« /usr/lib/x86_64-linux-gnu/libm.so.6 » pour « libm.so.6 »).
    struct link_map* map = nullptr;
    if (handle && ::dlinfo(handle, RTLD_DI_LINKMAP, &map) == 0 && map && map->l_name && map->l_name[0]) return map->l_name;
    return fallback;
#else
    (void)handle;
    return fallback;
#endif
}

}  // namespace dll
}  // namespace fl
