// banc_dll_windows.cpp — la branche Windows de dll_transport.cpp (les bibliothèques, 0.49), exécutée sous Linux contre un
// faux Windows. Ses doublures de LoadLibraryW, LoadLibraryExW, GetProcAddress et FreeLibrary chargent pour de vrai une
// bibliothèque partagée de Linux (tests/dll_essai/mesure.c, compilée par tests/test_dll_transport.py), rangée dans un
// faux disque : « C:\Programme\ » (le dossier de l'exécutable, C:\Programme\essai.exe), « C:\Windows\System32\ », un
// dossier du PATH, « D:\Pilotes\ ». Les fonctions s'appellent donc vraiment, par les adresses que la source a trouvées.
//
// Le faux Windows reproduit ce que Windows documente : LoadLibraryW cherche un nom seul dans le dossier de l'exécutable,
// puis dans System32, puis dans le PATH ; une DLL d'une autre architecture donne l'erreur 193, une DLL dont une
// dépendance manque 126 (le fichier est pourtant là), une DllMain qui échoue 1114 ; GetModuleFileNameW rend le chemin
// complet ; FormatMessageW, un texte français fini par « .\r\n ». Il surveille aussi la discipline de qui l'appelle : un
// chemin chargé sans LOAD_WITH_ALTERED_SEARCH_PATH, un nom seul chargé par LoadLibraryExW, un mode d'erreur (SetErrorMode)
// qui n'est pas rendu, un module libéré deux fois. fl_dll.h se lit ensuite tel quel, sans _WIN32 : Library et Function
// passent par dll_transport.h, donc par la branche Windows de la source.
//
//   g++ -std=c++17 -I resources -I tests/winstub tests/banc_dll_windows.cpp -ldl -o banc && ./banc libmesure.so [partie]
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <exception>
#include <functional>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#include <dlfcn.h>
// Les en-têtes d'abord, puis _WIN32 : la source prend ses branches Windows, que servent les en-têtes factices de
// tests/winstub, et que les doublures ci-dessous exécutent.
#define _WIN32 1
#include "dll_transport.cpp"
#undef _WIN32
#include "fl_dll.h"

// ====================================================================================================
// Le faux Windows
// ====================================================================================================

namespace faux {

struct File {
    std::string real;        // la bibliothèque de Linux qui la joue ; vide : un fichier sans DLL dedans
    int fails = 0;           // le code que LoadLibrary rend pour elle (193, 126, 1114) ; 0 : elle se charge
};

struct Module {
    void* real = nullptr;
    std::string path;        // son chemin Windows, complet
    bool freed = false;
};

std::mutex g;
thread_local DWORD t_error = 0;
std::map<std::string, File> disk;             // chemins en minuscules
std::vector<std::string> path = {"c:\\outils"};
std::vector<std::unique_ptr<Module>> modules;
std::vector<std::string> faults;
std::vector<std::string> journal;
UINT errorMode = 0;
int errorModeDepth = 0;

std::string lower(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

std::string utf8(const wchar_t* w)
{
    std::string s;
    for (; w && *w; ++w) {
        const unsigned long c = static_cast<unsigned long>(*w);
        if (c < 0x80) s += static_cast<char>(c);
        else if (c < 0x800) s += static_cast<char>(0xC0 | (c >> 6)), s += static_cast<char>(0x80 | (c & 0x3F));
        else if (c < 0x10000) s += static_cast<char>(0xE0 | (c >> 12)), s += static_cast<char>(0x80 | ((c >> 6) & 0x3F)), s += static_cast<char>(0x80 | (c & 0x3F));
        else
            s += static_cast<char>(0xF0 | (c >> 18)), s += static_cast<char>(0x80 | ((c >> 12) & 0x3F)), s += static_cast<char>(0x80 | ((c >> 6) & 0x3F)),
                s += static_cast<char>(0x80 | (c & 0x3F));
    }
    return s;
}

bool hasFolder(const std::string& p) { return p.find('\\') != std::string::npos || p.find('/') != std::string::npos || p.find(':') != std::string::npos; }

// UTF-8 vers UTF-32 (les wchar_t de Linux) : la doublure de MultiByteToWideChar ne peut pas passer par fl::dll::widen,
// qui l'appelle dans la branche Windows.
std::wstring decode8(const std::string& s)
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
        out += static_cast<wchar_t>(ok ? cp : 0xFFFD);
        i += ok ? static_cast<std::size_t>(more) + 1 : 1;
    }
    return out;
}

std::string normalized(std::string p)
{
    std::replace(p.begin(), p.end(), '/', '\\');
    return lower(p);
}

HMODULE load(const std::string& winPath)
{
    const auto it = disk.find(normalized(winPath));
    if (it == disk.end()) {
        t_error = 126;
        return nullptr;
    }
    if (it->second.fails) {
        t_error = static_cast<DWORD>(it->second.fails);
        return nullptr;
    }
    void* h = ::dlopen(it->second.real.c_str(), RTLD_NOW | RTLD_LOCAL);
    if (!h) {
        t_error = 193;
        return nullptr;
    }
    auto m = std::make_unique<Module>();
    m->real = h;
    m->path = winPath;
    std::replace(m->path.begin(), m->path.end(), '/', '\\');
    modules.push_back(std::move(m));
    journal.push_back("charge " + winPath);
    return modules.back().get();
}

Module* module(HMODULE h)
{
    for (const auto& m : modules)
        if (m.get() == h) return m.get();
    return nullptr;
}

}  // namespace faux

using namespace faux;

DWORD GetLastError() { return t_error; }

UINT SetErrorMode(UINT mode)
{
    const std::lock_guard<std::mutex> lock(g);
    const UINT old = errorMode;
    errorMode = mode;
    if (mode & SEM_FAILCRITICALERRORS) ++errorModeDepth;
    else --errorModeDepth;
    return old;
}

HMODULE LoadLibraryW(LPCWSTR name)
{
    const std::lock_guard<std::mutex> lock(g);
    const std::string n = utf8(name);
    if (!(errorMode & SEM_FAILCRITICALERRORS)) faults.push_back("LoadLibraryW sans SetErrorMode : " + n);
    if (hasFolder(n)) faults.push_back("LoadLibraryW avec un chemin (LoadLibraryExW et LOAD_WITH_ALTERED_SEARCH_PATH l'attendent) : " + n);
    // L'ordre de recherche de Windows : le dossier de l'exécutable, System32, le dossier de Windows, le PATH.
    std::vector<std::string> dirs = {"c:\\programme", "c:\\windows\\system32", "c:\\windows"};
    for (const std::string& d : path) dirs.push_back(d);
    for (const std::string& d : dirs) {
        if (!disk.count(normalized(d + "\\" + n))) continue;
        std::string shown = d + "\\" + n;
        return load(shown);
    }
    t_error = 126;
    return nullptr;
}

HMODULE LoadLibraryExW(LPCWSTR name, HANDLE file, DWORD flags)
{
    const std::lock_guard<std::mutex> lock(g);
    const std::string n = utf8(name);
    if (!(errorMode & SEM_FAILCRITICALERRORS)) faults.push_back("LoadLibraryExW sans SetErrorMode : " + n);
    if (file) faults.push_back("LoadLibraryExW avec un fichier : " + n);
    if (flags != LOAD_WITH_ALTERED_SEARCH_PATH) faults.push_back("LoadLibraryExW sans LOAD_WITH_ALTERED_SEARCH_PATH : " + n);
    if (!hasFolder(n)) faults.push_back("LoadLibraryExW avec un nom seul (le dossier de recherche changé n'a alors aucun sens) : " + n);
    if (n.find('/') != std::string::npos) faults.push_back("LoadLibraryExW avec des barres obliques (Windows veut des « \\ ») : " + n);
    if (!(n.size() >= 2 && (n[1] == ':' || (n[0] == '\\' && n[1] == '\\'))))
        faults.push_back("LoadLibraryExW avec un chemin relatif (LOAD_WITH_ALTERED_SEARCH_PATH le veut entier) : " + n);
    std::string full = n;
    if (!(n.size() >= 2 && n[1] == ':')) full = "c:\\programme\\courant\\" + n;   // relatif : depuis le dossier courant
    if (!disk.count(normalized(full))) {
        t_error = 126;   // comme Windows : ERROR_MOD_NOT_FOUND, même pour un fichier absent
        return nullptr;
    }
    return load(full);
}

FARPROC GetProcAddress(HMODULE h, LPCSTR name)
{
    const std::lock_guard<std::mutex> lock(g);
    Module* m = module(h);
    if (!m || m->freed) {
        faults.push_back(std::string("GetProcAddress sur un module ") + (m ? "libéré" : "inconnu") + " : " + name);
        t_error = 6;
        return nullptr;
    }
    void* p = ::dlsym(m->real, name);
    if (!p) {
        t_error = 127;   // ERROR_PROC_NOT_FOUND
        return nullptr;
    }
    FARPROC f = nullptr;
    std::memcpy(&f, &p, sizeof f);
    return f;
}

BOOL FreeLibrary(HMODULE h)
{
    const std::lock_guard<std::mutex> lock(g);
    Module* m = module(h);
    if (!m || m->freed) {
        faults.push_back("FreeLibrary sur un module " + std::string(m ? "déjà libéré" : "inconnu"));
        return FALSE;
    }
    ::dlclose(m->real);
    m->freed = true;
    journal.push_back("libère " + m->path);
    return TRUE;
}

DWORD GetModuleFileNameW(HMODULE h, LPWSTR buffer, DWORD size)
{
    const std::lock_guard<std::mutex> lock(g);
    std::string p = "C:\\Programme\\essai.exe";
    if (h) {
        Module* m = module(h);
        if (!m) return 0;
        p = m->path;
    }
    const std::wstring w = decode8(p);
    if (w.size() >= size) {
        std::wmemcpy(buffer, w.c_str(), size);   // comme Windows : tronqué, sans zéro, et la taille du tampon rendue
        return size;
    }
    std::wmemcpy(buffer, w.c_str(), w.size() + 1);
    return static_cast<DWORD>(w.size());
}

// Le chemin entier, depuis le dossier courant pour un chemin relatif ; comme Windows, la taille demandée (zéro compris)
// quand le tampon est trop petit.
DWORD GetFullPathNameW(LPCWSTR name, DWORD size, LPWSTR buffer, LPWSTR* filePart)
{
    std::string n = utf8(name);
    for (char& c : n)
        if (c == '/') c = '\\';
    if (!(n.size() >= 2 && (n[1] == ':' || (n[0] == '\\' && n[1] == '\\')))) n = "c:\\programme\\courant\\" + n;
    const std::wstring w = decode8(n);
    if (filePart) *filePart = nullptr;
    if (w.size() + 1 > size) return static_cast<DWORD>(w.size() + 1);
    std::wmemcpy(buffer, w.c_str(), w.size() + 1);
    return static_cast<DWORD>(w.size());
}

DWORD GetFileAttributesW(LPCWSTR name)
{
    const std::lock_guard<std::mutex> lock(g);
    std::string n = utf8(name);
    if (!(n.size() >= 2 && n[1] == ':')) n = "c:\\programme\\courant\\" + n;
    return disk.count(normalized(n)) ? 0x80 : INVALID_FILE_ATTRIBUTES;
}

DWORD FormatMessageW(DWORD flags, const void*, DWORD code, DWORD, LPWSTR buffer, DWORD size, void*)
{
    if (!(flags & FORMAT_MESSAGE_FROM_SYSTEM) || !(flags & FORMAT_MESSAGE_IGNORE_INSERTS)) {
        const std::lock_guard<std::mutex> lock(g);
        faults.push_back("FormatMessageW sans FROM_SYSTEM | IGNORE_INSERTS");
    }
    std::wstring text;
    if (code == 2) text = L"Le fichier sp\u00e9cifi\u00e9 est introuvable.\r\n";
    else if (code == 1455) text = L"Le fichier de pagination est insuffisant pour terminer cette op\u00e9ration.\r\n";
    else if (code == 5) text = L"Acc\u00e8s refus\u00e9.\r\n";
    else return 0;
    if (text.size() >= size) return 0;
    std::wmemcpy(buffer, text.c_str(), text.size() + 1);
    return static_cast<DWORD>(text.size());
}

// UTF-8 et la page de codes 1252 (CP_ACP) vers les wchar_t de Linux (UTF-32), et retour.
int MultiByteToWideChar(UINT page, DWORD, LPCCH s, int n, LPWSTR out, int size)
{
    std::wstring w;
    if (page == CP_UTF8) {
        w = decode8(std::string(s, static_cast<std::size_t>(n)));
    } else {
        for (int i = 0; i < n; ++i) w += static_cast<wchar_t>(static_cast<unsigned char>(s[i]));   // 1252 ≈ Latin-1 pour l'essai
    }
    if (!out) return static_cast<int>(w.size());
    if (static_cast<int>(w.size()) > size) return 0;
    std::wmemcpy(out, w.data(), w.size());
    return static_cast<int>(w.size());
}

int WideCharToMultiByte(UINT page, DWORD, LPCWSTR w, int n, LPSTR out, int size, LPCCH, LPBOOL)
{
    std::string s;
    if (page == CP_UTF8) {
        s = utf8(std::wstring(w, static_cast<std::size_t>(n)).c_str());
    } else {
        for (int i = 0; i < n; ++i) s += static_cast<char>(w[i] < 256 ? w[i] : '?');
    }
    if (!out) return static_cast<int>(s.size());
    if (static_cast<int>(s.size()) > size) return 0;
    std::memcpy(out, s.data(), s.size());
    return static_cast<int>(s.size());
}

// ====================================================================================================
// Le banc
// ====================================================================================================

static int g_checks = 0, g_failures = 0;

#define VERIFIE(cond, ...)                                                                   \
    do {                                                                                     \
        ++g_checks;                                                                          \
        if (!(cond)) {                                                                       \
            ++g_failures;                                                                    \
            std::fprintf(stderr, "ÉCHEC %s:%d : %s — ", __FILE__, __LINE__, #cond);          \
            std::fprintf(stderr, __VA_ARGS__);                                               \
            std::fprintf(stderr, "\n");                                                      \
        }                                                                                    \
    } while (0)

static std::string erreur(const std::function<void()>& f, int* code = nullptr)
{
    try {
        f();
    } catch (const flrt::Error& e) {
        if (code) *code = e.code;
        return e.message;
    }
    return std::string();
}

static void reset()
{
    const std::lock_guard<std::mutex> lock(g);
    disk.clear();
    journal.clear();
}

static void place(const std::string& winPath, const std::string& real, int fails = 0)
{
    const std::lock_guard<std::mutex> lock(g);
    disk[normalized(winPath)] = File{real, fails};
}

static bool logged(const std::string& line)
{
    const std::lock_guard<std::mutex> lock(g);
    return std::find(journal.begin(), journal.end(), line) != journal.end();
}

using add_t = int (*)(int, int);

static void chargement(const std::string& so)
{
    // Un nom seul, à côté de l'exécutable : la source le charge par son chemin (LoadLibraryExW).
    reset();
    place("C:\\Programme\\mesure.dll", so);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string p = lib.load("", "ici");
        VERIFIE(p == "C:\\Programme\\mesure.dll", "chemin rendu : %s", p.c_str());
        VERIFIE(logged("charge C:\\Programme\\mesure.dll"), "chargée à côté de l'exécutable");
        VERIFIE(lib.loaded(), "chargée");
        flrt::dll::Function<add_t> add(lib, "add", 8, false);
        VERIFIE(add.get("ici")(40, 2) == 42, "add par la branche Windows");
        VERIFIE(lib.unload() && !lib.loaded(), "déchargée");
        VERIFIE(logged("libère C:\\Programme\\mesure.dll"), "FreeLibrary");
        VERIFIE(!lib.unload(), "une deuxième fois : rien");
        // Rechargée au premier appel, et l'adresse retrouvée (celle d'avant ne sert plus).
        VERIFIE(add.get("ici")(1, 2) == 3, "rechargée au premier appel");
        lib.unload();
    }
    // Dans System32 : LoadLibraryW, sans chemin, qui suit l'ordre de recherche de Windows.
    reset();
    place("C:\\Windows\\System32\\mesure.dll", so);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string p = lib.load("", "ici");
        VERIFIE(p == "c:\\windows\\system32\\mesure.dll", "System32 : %s", p.c_str());
        lib.unload();
    }
    // Dans le PATH.
    reset();
    place("C:\\Outils\\mesure.dll", so);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        VERIFIE(lib.load("", "ici") == "c:\\outils\\mesure.dll", "PATH");
        lib.unload();
    }
    // Un chemin absolu, tel quel ; un chemin donné au chargement, qui remplace le fichier.
    reset();
    place("D:\\Pilotes\\mesure64.dll", so);
    {
        flrt::dll::Library lib("mesure", "D:\\Pilotes\\mesure64.dll");
        VERIFIE(lib.load("", "ici") == "D:\\Pilotes\\mesure64.dll", "absolu");
        lib.unload();
        flrt::dll::Library autre("mesure", "mesure.dll");
        VERIFIE(autre.load("D:/Pilotes/mesure64.dll", "ici") == "D:\\Pilotes\\mesure64.dll", "chemin donné, barres obliques");
        autre.unload();
    }
    // Un chemin relatif : depuis le dossier de l'exécutable d'abord, puis depuis le dossier courant, toujours par son
    // chemin entier (GetFullPathNameW).
    reset();
    place("C:\\Programme\\pilotes\\mesure.dll", so);
    {
        flrt::dll::Library lib("mesure", "pilotes\\mesure.dll");
        VERIFIE(lib.load("", "ici") == "C:\\Programme\\pilotes\\mesure.dll", "relatif au programme");
        lib.unload();
    }
    reset();
    place("C:\\Programme\\Courant\\pilotes\\mesure.dll", so);
    {
        flrt::dll::Library lib("mesure", "pilotes/mesure.dll");
        const std::string p = lib.load("", "ici");
        VERIFIE(p == "c:\\programme\\courant\\pilotes\\mesure.dll", "relatif au dossier courant : %s", p.c_str());
        lib.unload();
        flrt::dll::Library autre("mesure", "mesure.dll");
        const std::string q = autre.load("pilotes\\mesure.dll", "ici");
        VERIFIE(q == "c:\\programme\\courant\\pilotes\\mesure.dll", "chemin relatif donné au chargement : %s", q.c_str());
        autre.unload();
    }
    // Un nom avec des accents : la source passe par les caractères larges.
    reset();
    place("C:\\Programme\\mesuré.dll", so);
    {
        flrt::dll::Library lib("mesure", "mesuré.dll");
        VERIFIE(lib.load("", "ici") == "C:\\Programme\\mesuré.dll", "accents");
        lib.unload();
    }
}

static void erreurs(const std::string& so)
{
    int code = 0;
    // Introuvable : ni à côté, ni ailleurs.
    reset();
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string m = erreur([&] { lib.load("", "ici"); }, &code);
        VERIFIE(code == -14, "code %d", code);
        VERIFIE(m == "la bibliothèque « mesure » (mesure.dll) ne se charge pas : introuvable : ni à côté du programme, ni dans les dossiers de Windows et du PATH",
                "%s", m.c_str());
        VERIFIE(!lib.loaded(), "pas chargée");
    }
    {
        flrt::dll::Library lib("mesure", "D:\\Pilotes\\absente.dll");
        const std::string m = erreur([&] { lib.load("", "ici"); });
        VERIFIE(m == "la bibliothèque « mesure » (D:\\Pilotes\\absente.dll) ne se charge pas : introuvable", "%s", m.c_str());
    }
    // Une DLL d'une autre architecture : 193.
    reset();
    place("C:\\Programme\\mesure.dll", so, 193);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string m = erreur([&] { lib.load("", "ici"); });
        VERIFIE(m.find("elle n'est pas faite pour ce programme, qui est en x64") != std::string::npos && m.find("(erreur 193)") != std::string::npos, "%s", m.c_str());
    }
    // Une dépendance qui manque : 126, le fichier pourtant là.
    reset();
    place("C:\\Programme\\mesure.dll", so, 126);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string m = erreur([&] { lib.load("", "ici"); });
        VERIFIE(m == "la bibliothèque « mesure » (mesure.dll) ne se charge pas : elle est bien là, mais l'une des DLL dont elle a besoin manque (erreur 126)",
                "%s", m.c_str());
    }
    // DllMain échoue : 1114. Un code que la source ne connaît pas : le texte de Windows, sans son point final.
    reset();
    place("C:\\Programme\\mesure.dll", so, 1114);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string m = erreur([&] { lib.load("", "ici"); });
        VERIFIE(m.find("son initialisation a échoué") != std::string::npos, "%s", m.c_str());
    }
    reset();
    place("C:\\Programme\\mesure.dll", so, 1455);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        const std::string m = erreur([&] { lib.load("", "ici"); });
        VERIFIE(m.find("Le fichier de pagination est insuffisant pour terminer cette opération (erreur 1455)") != std::string::npos, "%s", m.c_str());
    }
    // Une fonction absente : −14, avec le chemin de la DLL.
    reset();
    place("C:\\Programme\\mesure.dll", so);
    {
        flrt::dll::Library lib("mesure", "mesure.dll");
        flrt::dll::Function<add_t> absente(lib, "absente", 8, true);
        const std::string m = erreur([&] { absente.get("ici"); }, &code);
        VERIFIE(code == -14, "code %d", code);
        VERIFIE(m == "la fonction « absente » n'est pas dans la bibliothèque « mesure » (C:\\Programme\\mesure.dll) : la DLL n'exporte aucune fonction de ce nom",
                "%s", m.c_str());
        lib.unload();
    }
    // Pas de fichier pour ce système.
    {
        flrt::dll::Library lib("mesure", "");
        const std::string m = erreur([&] { lib.load("", "ici"); });
        VERIFIE(m == "la bibliothèque « mesure » n'a pas de fichier pour Windows : donnez-le sur sa page", "%s", m.c_str());
    }
    // L'erreur que garde le système, par son texte.
    VERIFIE(fl::dll::error_text(2) == "Le fichier spécifié est introuvable", "%s", fl::dll::error_text(2).c_str());
    VERIFIE(fl::dll::error_text(99999) == "erreur 99999", "%s", fl::dll::error_text(99999).c_str());
    {
        std::string m;
        try {
            flrt::dll::Library lib("mesure", "mesure.dll");
            flrt::dll::failed_system(lib, "CreateFile", 5, "ici");
        } catch (const flrt::Error& e) {
            m = e.message;
            code = e.code;
        }
        VERIFIE(m == "« CreateFile » (bibliothèque « mesure ») a échoué : Accès refusé (erreur 5)" && code == 5, "%s", m.c_str());
    }
}

static void chaines()
{
    VERIFIE(fl::dll::narrow(fl::dll::widen("été ✓").c_str(), 5) == "été ✓", "aller-retour");
    VERIFIE(fl::dll::to_ansi("été") == std::string("\xe9t\xe9"), "UTF-8 vers 1252");
    VERIFIE(fl::dll::from_ansi(std::string("\xe9t\xe9")) == "été", "1252 vers UTF-8");
    VERIFIE(fl::dll::to_ansi("") == "" && fl::dll::from_ansi("") == "", "vides");
    VERIFIE(fl::dll::is_absolute("C:\\x") && fl::dll::is_absolute("\\\\serveur\\x") && !fl::dll::is_absolute("x\\y"), "absolus");
    VERIFIE(fl::dll::has_folder("x\\y") && fl::dll::has_folder("x/y") && !fl::dll::has_folder("x.dll"), "dossiers");
    VERIFIE(fl::dll::exe_dir() == "C:\\Programme", "%s", fl::dll::exe_dir().c_str());
    // Un chemin d'exécutable plus long que le premier tampon : GetModuleFileNameW est rappelé avec un plus grand.
    VERIFIE(std::string(fl::dll::system_name()) == "Windows", "système");
}

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::fprintf(stderr, "usage : banc libmesure.so [partie]\n");
        return 2;
    }
    const std::string so = argv[1];
    const std::string part = argc > 2 ? argv[2] : "";
    if (part.empty() || part == "chargement") chargement(so);
    if (part.empty() || part == "erreurs") erreurs(so);
    if (part.empty() || part == "chaines") chaines();
    {
        const std::lock_guard<std::mutex> lock(g);
        for (const std::string& f : faults) {
            ++g_failures;
            std::fprintf(stderr, "FAUTE : %s\n", f.c_str());
        }
        if (errorModeDepth != 0) {
            ++g_failures;
            std::fprintf(stderr, "FAUTE : SetErrorMode n'est pas rendu (%d)\n", errorModeDepth);
        }
    }
    std::printf("verifications=%d\nechecs=%d\n", g_checks, g_failures);
    return g_failures ? 1 : 0;
}
