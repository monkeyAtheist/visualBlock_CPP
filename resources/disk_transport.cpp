// disk_transport.cpp — le disque, pour les éléments d'une IHM qui font choisir un fichier (après la 0.62). Voir disk_transport.h.
//
// Sous Windows : FindFirstFileExW, qui donne d'un coup le nom, la date, la taille et les attributs de chaque fichier — un dossier
// du réseau de mille fichiers se lit en une fois —, et la boîte des fichiers de Windows (IFileOpenDialog, IFileSaveDialog) par
// COM : ole32.dll et shell32.dll sont cherchées à la demande, et ses interfaces déclarées ici, si bien que rien n'est à lier.
// Ailleurs : std::filesystem, et aucune boîte.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "disk_transport.h"

#include <algorithm>
#include <cstdlib>
#include <system_error>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#if defined(_MSC_VER)
#pragma comment(lib, "user32.lib")   // la fenêtre où l'utilisateur travaille ; MinGW la lie de lui-même
#endif
#else
#include <chrono>
#include <cmath>
#include <filesystem>
#endif

namespace fl::disk {

namespace {

// ------------------------------------------------------------------------------------------------------------------
// Les noms : leur ordre, et les motifs
// ------------------------------------------------------------------------------------------------------------------

// Le caractère qui commence à i, avancé au suivant ; un octet qui n'est pas de l'UTF-8 vaut pour lui-même.
std::uint32_t nextOf(const std::string& s, std::size_t& i)
{
    const unsigned char lead = static_cast<unsigned char>(s[i++]);
    const int more = lead < 0xC2 ? 0 : lead < 0xE0 ? 1 : lead < 0xF0 ? 2 : lead < 0xF5 ? 3 : 0;
    if (more == 0 || i + static_cast<std::size_t>(more) > s.size()) return lead;
    std::uint32_t c = lead & (0x3Fu >> more);
    for (int k = 0; k < more; ++k) {
        const unsigned char next = static_cast<unsigned char>(s[i + static_cast<std::size_t>(k)]);
        if ((next & 0xC0) != 0x80) return lead;
        c = (c << 6) | (next & 0x3Fu);
    }
    i += static_cast<std::size_t>(more);
    return c;
}

// La minuscule d'une lettre latine, accentuée ou non.
std::uint32_t lowerOf(std::uint32_t c)
{
    if ((c >= 'A' && c <= 'Z') || (c >= 0xC0 && c <= 0xDE && c != 0xD7)) return c + 0x20;
    if (c >= 0x100 && c <= 0x17E) {
        const bool odd = (c >= 0x139 && c <= 0x148) || c >= 0x179;   // les capitales y sont les nombres impairs
        if (c == 0x178) return 0xFF;
        if (c != 0x130 && c != 0x131 && c != 0x138 && c != 0x149 && (c % 2 == 1) == odd) return c + 1;
    }
    return c;
}

bool isDigit(std::uint32_t c) { return c >= '0' && c <= '9'; }

// Un nom tel qu'il se range : sans majuscules ni accents, « œ » en deux lettres.
std::vector<std::uint32_t> plainOf(const std::string& name)
{
    // De À (0xC0) à ſ (0x17F) : la lettre nue ; 1 : ae ; 2 : oe ; 3 : ij ; 4 : ss ; 5 : þ.
    static const char kLatin[] =
        "aaaaaa1ceeeeiiiidnooooo*ouuuuy54aaaaaa1ceeeeiiiidnooooo/ouuuuy5y"
        "aaaaaaccccccccddddeeeeeeeeeegggggggghhhhiiiiiiiiii33jjkkqlllllll"
        "lllnnnnnnnnnoooooo22rrrrrrssssssssttttttuuuuuuuuuuuuwwyyyzzzzzzs";
    static const char* const kPairs[] = {"ae", "oe", "ij", "ss"};
    std::vector<std::uint32_t> out;
    out.reserve(name.size());
    for (std::size_t i = 0; i < name.size();) {
        std::uint32_t c = nextOf(name, i);
        if (c >= 'A' && c <= 'Z') c += 0x20;
        else if (c == 0xA0) c = ' ';
        else if (c == 0x2018 || c == 0x2019) c = '\'';
        else if (c >= 0x201C && c <= 0x201E) c = '"';
        else if (c >= 0xC0 && c < 0x180) {
            const char plain = kLatin[c - 0xC0];
            if (plain >= '1' && plain <= '4') {
                out.push_back(static_cast<unsigned char>(kPairs[plain - '1'][0]));
                c = static_cast<unsigned char>(kPairs[plain - '1'][1]);
            } else if (plain >= 'a') {
                c = static_cast<unsigned char>(plain);
            }
        }
        out.push_back(c);
    }
    return out;
}

// La place d'un caractère dans une liste, la même que dans une page (Intl.Collator) : les signes, les chiffres, les lettres.
std::uint32_t rankOf(std::uint32_t c)
{
    static const char32_t kSigns[] =
        U" _-\u2013\u2014,;:!\u00A1?\u00BF.\u2026\u00B7'\u2039\u203A\"\u00AB\u00BB()[]{}\u00A7\u00B6@*/\\&#%\u2030\u2020\u2022`\u00B4^\u00AF\u00A8\u00B8\u00B0\u00A9\u00AE"
        U"+\u00B1\u00F7\u00D7<=>\u00AC|\u00A6~\u2212\u00A4\u00A2$\u00A3\u00A5\u20AC";
    for (std::uint32_t k = 0; kSigns[k] != 0; ++k)
        if (kSigns[k] == c) return k;
    return 0x100 + c;
}

std::string trimmed(const std::string& s)
{
    std::size_t a = 0;
    std::size_t b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r' || s[b - 1] == '\n')) --b;
    return s.substr(a, b - a);
}

std::vector<std::string> cutAt(const std::string& text, char mark)
{
    std::vector<std::string> out;
    std::size_t from = 0;
    for (;;) {
        const std::size_t to = text.find(mark, from);
        out.push_back(trimmed(text.substr(from, to == std::string::npos ? to : to - from)));
        if (to == std::string::npos) return out;
        from = to + 1;
    }
}

bool follows(const std::string& name, const std::string& pattern)
{
    std::size_t i = 0;
    std::size_t j = 0;
    std::size_t star = std::string::npos;
    std::size_t resume = 0;
    while (i < name.size()) {
        std::size_t in = i;
        const std::uint32_t c = lowerOf(nextOf(name, in));
        std::size_t jn = j;
        const std::uint32_t p = j < pattern.size() ? lowerOf(nextOf(pattern, jn)) : 0;
        if (p == '*') {
            star = jn;
            resume = i;
            j = jn;
        } else if (p != 0 && (p == '?' || p == c)) {
            i = in;
            j = jn;
        } else if (star != std::string::npos) {
            nextOf(name, resume);
            i = resume;
            j = star;
        } else {
            return false;
        }
    }
    while (j < pattern.size() && pattern[j] == '*') ++j;
    return j == pattern.size();
}

// Un chemin tapé ou collé : sans les blancs qui l'entourent, ni les guillemets que Windows met autour d'un chemin copié.
std::string cleaned(const std::string& path)
{
    std::string s = trimmed(path);
    if (s.size() >= 2 && s.front() == '"' && s.back() == '"') s = trimmed(s.substr(1, s.size() - 2));
    return s;
}

// Range ce qu'on a trouvé, et le résume.
void finish(Listing& out)
{
    std::sort(out.entries.begin(), out.entries.end(), [](const Entry& a, const Entry& b) { return a.folder != b.folder ? a.folder : before(a.name, b.name); });
    std::uint64_t sum = 14695981039346656037u;   // FNV-1a, sur 64 bits
    const auto eat = [&sum](std::uint64_t value) {
        for (int k = 0; k < 8; ++k) sum = (sum ^ ((value >> (8 * k)) & 0xFF)) * 1099511628211u;
    };
    for (const char c : out.path + '\n' + out.file) sum = (sum ^ static_cast<unsigned char>(c)) * 1099511628211u;
    for (const Entry& e : out.entries) {
        for (const char c : e.name) sum = (sum ^ static_cast<unsigned char>(c)) * 1099511628211u;
        eat(e.folder ? 1 : 2);
        eat(e.size);
        eat(static_cast<std::uint64_t>(e.time));
    }
    out.stamp = sum;
}

#if defined(_WIN32)

// ------------------------------------------------------------------------------------------------------------------
// Windows
// ------------------------------------------------------------------------------------------------------------------

std::wstring widen(const std::string& s)
{
    if (s.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    std::wstring w(static_cast<std::size_t>(n > 0 ? n : 0), L'\0');
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

std::string narrow(const std::wstring& w)
{
    if (w.empty()) return std::string();
    const int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<std::size_t>(n > 0 ? n : 0), '\0');
    if (n > 0) WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()), &s[0], n, nullptr, nullptr);
    return s;
}

// Le chemin complet d'un chemin, sans séparateur à la fin — sauf celui d'un lecteur, « C:\ ». Un lecteur seul, « C: », est sa
// racine : Windows y verrait le dossier où l'on était sur ce lecteur.
std::wstring fullPath(std::wstring path)
{
    if (path.size() == 2 && path[1] == L':') path += L'\\';
    wchar_t local[512];
    DWORD n = GetFullPathNameW(path.c_str(), 512, local, nullptr);
    std::wstring full;
    if (n < 512) {
        full.assign(local, n);
    } else {
        full.resize(n);   // la taille qu'il faut, zéro final compris
        n = GetFullPathNameW(path.c_str(), static_cast<DWORD>(full.size()), &full[0], nullptr);
        full.resize(n < full.size() ? n : 0);
    }
    while (full.size() > 3 && full.back() == L'\\') full.pop_back();
    return full;
}

// Le dossier qui contient ce chemin complet ; vide : il est en haut — un lecteur, un partage du réseau.
std::wstring parentOf(const std::wstring& path)
{
    const std::size_t cut = path.find_last_of(L'\\');
    if (cut == std::wstring::npos || cut + 1 == path.size()) return std::wstring();
    if (path.compare(0, 2, L"\\\\") == 0) {
        const std::size_t share = path.find(L'\\', 2);   // \\serveur\partage
        if (share == std::wstring::npos || cut <= share) return std::wstring();
        return path.substr(0, cut);
    }
    return path.substr(0, cut == 2 ? 3 : cut);
}

// Le même, tel que Windows l'accepte au-delà de 260 caractères.
std::wstring longPath(const std::wstring& path)
{
    if (path.size() < 240 || path.compare(0, 4, L"\\\\?\\") == 0) return path;
    return path.compare(0, 2, L"\\\\") == 0 ? L"\\\\?\\UNC" + path.substr(1) : L"\\\\?\\" + path;
}

bool isFolder(const std::wstring& path)
{
    const DWORD attributes = GetFileAttributesW(longPath(path).c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
}
bool isFile(const std::wstring& path)
{
    const DWORD attributes = GetFileAttributesW(longPath(path).c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

std::vector<std::wstring> drives()
{
    std::vector<std::wstring> out;
    const DWORD mask = GetLogicalDrives();
    for (int k = 0; k < 26; ++k)
        if (mask & (1UL << k)) out.push_back(std::wstring(1, static_cast<wchar_t>(L'A' + k)) + L":");
    return out;
}

}  // namespace

// --- La boîte des fichiers, par COM ---
//
// Ses interfaces, méthode par méthode dans l'ordre de leur table (shobjidl_core.idl). Elles restent hors de l'espace anonyme : le
// compilateur y verrait que rien, dans ce fichier, ne les réalise, et g++ -O2 remplacerait leurs appels par celui d'une méthode
// qui n'existe pas (__cxa_pure_virtual).

using Hr = std::int32_t;

struct Guid {
    std::uint32_t a;
    std::uint16_t b, c;
    std::uint8_t d[8];
};

struct FilterSpec {
    const wchar_t* name;
    const wchar_t* patterns;
};

struct Unknown {
    virtual Hr __stdcall QueryInterface(const Guid& iid, void** out) = 0;
    virtual std::uint32_t __stdcall AddRef() = 0;
    virtual std::uint32_t __stdcall Release() = 0;
};

struct ShellItem : Unknown {
    virtual Hr __stdcall BindToHandler(void*, const Guid&, const Guid&, void**) = 0;
    virtual Hr __stdcall GetParent(ShellItem**) = 0;
    virtual Hr __stdcall GetDisplayName(std::uint32_t form, wchar_t** name) = 0;
    virtual Hr __stdcall GetAttributes(std::uint32_t, std::uint32_t*) = 0;
    virtual Hr __stdcall Compare(ShellItem*, std::uint32_t, int*) = 0;
};

struct FileDialog : Unknown {
    virtual Hr __stdcall Show(HWND owner) = 0;
    virtual Hr __stdcall SetFileTypes(std::uint32_t count, const FilterSpec* types) = 0;
    virtual Hr __stdcall SetFileTypeIndex(std::uint32_t) = 0;
    virtual Hr __stdcall GetFileTypeIndex(std::uint32_t*) = 0;
    virtual Hr __stdcall Advise(void*, std::uint32_t*) = 0;
    virtual Hr __stdcall Unadvise(std::uint32_t) = 0;
    virtual Hr __stdcall SetOptions(std::uint32_t) = 0;
    virtual Hr __stdcall GetOptions(std::uint32_t*) = 0;
    virtual Hr __stdcall SetDefaultFolder(ShellItem*) = 0;
    virtual Hr __stdcall SetFolder(ShellItem*) = 0;
    virtual Hr __stdcall GetFolder(ShellItem**) = 0;
    virtual Hr __stdcall GetCurrentSelection(ShellItem**) = 0;
    virtual Hr __stdcall SetFileName(const wchar_t*) = 0;
    virtual Hr __stdcall GetFileName(wchar_t**) = 0;
    virtual Hr __stdcall SetTitle(const wchar_t*) = 0;
    virtual Hr __stdcall SetOkButtonLabel(const wchar_t*) = 0;
    virtual Hr __stdcall SetFileNameLabel(const wchar_t*) = 0;
    virtual Hr __stdcall GetResult(ShellItem**) = 0;
    virtual Hr __stdcall AddPlace(ShellItem*, int) = 0;
    virtual Hr __stdcall SetDefaultExtension(const wchar_t*) = 0;
    virtual Hr __stdcall Close(Hr) = 0;
    virtual Hr __stdcall SetClientGuid(const Guid&) = 0;
    virtual Hr __stdcall ClearClientData() = 0;
    virtual Hr __stdcall SetFilter(void*) = 0;
};

namespace {

constexpr bool good(Hr h) { return h >= 0; }

// Les GUID (shobjidl_core.h).
constexpr Guid kOpenClass = {0xdc1c5a9c, 0xe88a, 0x4dde, {0xa5, 0xa1, 0x60, 0xf8, 0x2a, 0x20, 0xae, 0xf7}};
constexpr Guid kSaveClass = {0xc0b4e2f3, 0xba21, 0x4773, {0x8d, 0xba, 0x33, 0x5e, 0xc9, 0x46, 0xeb, 0x8b}};
constexpr Guid kIidFileDialog = {0x42f85136, 0xdb7e, 0x439c, {0x85, 0xf1, 0xe4, 0x07, 0x5d, 0x13, 0x5f, 0xc8}};
constexpr Guid kIidShellItem = {0x43826d1e, 0xe718, 0x42ee, {0xbc, 0x55, 0xa1, 0xe2, 0x61, 0xc3, 0x7b, 0xfe}};
// Les dossiers de l'utilisateur (knownfolders.h).
struct Known {
    const char* id;
    Guid folder;
};
constexpr Known kKnown[] = {
    {"home", {0x5e6c858f, 0x0e22, 0x4760, {0x9a, 0xfe, 0xea, 0x33, 0x17, 0xb6, 0x71, 0x73}}},        // FOLDERID_Profile
    {"desktop", {0xb4bfcc3a, 0xdb2c, 0x424c, {0xb0, 0x29, 0x7f, 0xe9, 0x9a, 0x87, 0xc6, 0x41}}},     // FOLDERID_Desktop
    {"documents", {0xfdd39ad0, 0x238f, 0x46af, {0xad, 0xb4, 0x6c, 0x85, 0x48, 0x03, 0x69, 0xc7}}},   // FOLDERID_Documents
    {"downloads", {0x374de290, 0x123f, 0x4565, {0x91, 0x64, 0x39, 0xc4, 0x92, 0x5e, 0x46, 0x7b}}},   // FOLDERID_Downloads
};

constexpr std::uint32_t kOverwritePrompt = 0x2;    // FOS_OVERWRITEPROMPT…
constexpr std::uint32_t kNoChangeDir = 0x8;
constexpr std::uint32_t kPickFolders = 0x20;
constexpr std::uint32_t kForceFileSystem = 0x40;
constexpr std::uint32_t kPathMustExist = 0x800;
constexpr std::uint32_t kFileMustExist = 0x1000;
constexpr std::uint32_t kFileSystemPath = 0x80058000;                          // SIGDN_FILESYSPATH
constexpr Hr kCancelled = static_cast<Hr>(0x800704C7u);                        // HRESULT_FROM_WIN32(ERROR_CANCELLED)

// Un pointeur COM, rendu à sa destruction.
template <class T>
class Com {
public:
    Com() = default;
    Com(const Com&) = delete;
    Com& operator=(const Com&) = delete;
    ~Com()
    {
        if (p_) p_->Release();
    }
    void** put() { return reinterpret_cast<void**>(&p_); }
    T* get() const { return p_; }
    T* operator->() const { return p_; }
    explicit operator bool() const { return p_ != nullptr; }

private:
    T* p_ = nullptr;
};

template <class F>
F symbol(HMODULE module, const char* name)
{
    return module ? reinterpret_cast<F>(reinterpret_cast<void (*)()>(GetProcAddress(module, name))) : nullptr;
}

HMODULE systemLibrary(const wchar_t* name)
{
    wchar_t dir[MAX_PATH];
    const UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return nullptr;
    return LoadLibraryW((std::wstring(dir, n) + L"\\" + name).c_str());
}

// Ce qu'on demande à Windows, cherché une fois pour toutes ; jamais rendu.
struct Api {
    Hr(__stdcall* coInit)(void*, std::uint32_t) = nullptr;
    void(__stdcall* coUninit)() = nullptr;
    Hr(__stdcall* create)(const Guid&, Unknown*, std::uint32_t, const Guid&, void**) = nullptr;
    void(__stdcall* coFree)(void*) = nullptr;
    Hr(__stdcall* itemOf)(const wchar_t*, void*, const Guid&, void**) = nullptr;
    Hr(__stdcall* known)(const Guid&, DWORD, HANDLE, wchar_t**) = nullptr;
    HANDLE(__stdcall* dpi)(HANDLE) = nullptr;   // depuis Windows 10 : la boîte est nette sur un écran agrandi
    bool complete() const { return coInit && coUninit && create && coFree && itemOf; }
};
const Api& api()
{
    static const Api found = [] {
        Api a;
        const HMODULE ole = systemLibrary(L"ole32.dll");
        a.coInit = symbol<decltype(a.coInit)>(ole, "CoInitializeEx");
        a.coUninit = symbol<decltype(a.coUninit)>(ole, "CoUninitialize");
        a.create = symbol<decltype(a.create)>(ole, "CoCreateInstance");
        a.coFree = symbol<decltype(a.coFree)>(ole, "CoTaskMemFree");
        const HMODULE shell = systemLibrary(L"shell32.dll");
        a.itemOf = symbol<decltype(a.itemOf)>(shell, "SHCreateItemFromParsingName");
        a.known = symbol<decltype(a.known)>(shell, "SHGetKnownFolderPath");
        a.dpi = symbol<decltype(a.dpi)>(GetModuleHandleW(L"user32.dll"), "SetThreadDpiAwarenessContext");
        return a;
    }();
    return found;
}

std::string hex(Hr h)
{
    static const char kDigits[] = "0123456789ABCDEF";
    std::string out = "0x";
    for (int shift = 28; shift >= 0; shift -= 4) out += kDigits[(static_cast<std::uint32_t>(h) >> shift) & 0xF];
    return out;
}

// Règle la boîte, l'ouvre et en lit le choix. COM est ouvert sur ce fil.
Picked choose(const Api& a, const Wish& wish, HWND owner, std::string& path, std::string& why)
{
    const bool save = wish.kind == "save";
    const bool folder = wish.kind == "folder";
    Com<FileDialog> box;
    if (const Hr h = a.create(save ? kSaveClass : kOpenClass, nullptr, 1 /* CLSCTX_INPROC_SERVER */, kIidFileDialog, box.put()); !good(h) || !box) {
        why = "la boîte des fichiers de Windows ne s'ouvre pas (" + hex(h) + ")";
        return Picked::Missing;
    }
    std::uint32_t options = 0;
    box->GetOptions(&options);
    options |= kForceFileSystem | kNoChangeDir;   // le dossier courant du programme reste le sien
    if (folder) options |= kPickFolders;
    if (wish.kind == "open") options |= kPathMustExist | kFileMustExist;
    if (wish.kind == "any") options &= ~kFileMustExist;
    if (save) options &= ~kOverwritePrompt;       // choisir un fichier n'y écrit rien : le diagramme y ajoute peut-être
    box->SetOptions(options);
    if (!wish.title.empty()) box->SetTitle(widen(wish.title).c_str());
    std::vector<std::wstring> texts;
    std::vector<FilterSpec> types;
    if (!folder) {
        for (const Kind& kind : wish.kinds) {
            texts.push_back(widen(kind.name.empty() || kind.name == kind.patterns ? kind.patterns : kind.name + " (" + kind.patterns + ")"));
            texts.push_back(widen(kind.patterns));
        }
        texts.push_back(widen("Tous les fichiers (*.*)"));
        texts.push_back(L"*.*");
        for (std::size_t k = 0; k + 1 < texts.size(); k += 2) types.push_back({texts[k].c_str(), texts[k + 1].c_str()});
        box->SetFileTypes(static_cast<std::uint32_t>(types.size()), types.data());
        box->SetFileTypeIndex(1);
        // Un nom saisi sans extension prend celle de la première sorte : « *.csv ».
        const std::string first = wish.kinds.empty() ? std::string() : wish.kinds[0].patterns.substr(0, wish.kinds[0].patterns.find(';'));
        if (first.size() > 2 && first.compare(0, 2, "*.") == 0 && first.find_first_of("*?", 2) == std::string::npos) box->SetDefaultExtension(widen(first.substr(2)).c_str());
    }
    // Elle s'ouvre sur ce qu'on a déjà : son dossier, et son nom. Rien encore : le dossier courant du programme, à défaut du
    // dernier où l'on a choisi.
    const std::string value = cleaned(wish.value);
    std::wstring from = value.empty() ? fullPath(L".") : fullPath(widen(value));
    std::wstring name;
    if (!value.empty() && !isFolder(from)) {
        name = from.substr(from.find_last_of(L'\\') + 1);
        from = parentOf(from);
    } else if (folder && !value.empty() && !parentOf(from).empty()) {
        name = from.substr(from.find_last_of(L'\\') + 1);   // un dossier se choisit dans celui qui le contient
        from = parentOf(from);
    }
    Com<ShellItem> start;
    if (!from.empty() && isFolder(from) && good(a.itemOf(from.c_str(), nullptr, kIidShellItem, start.put())) && start) {
        if (value.empty()) box->SetDefaultFolder(start.get());
        else box->SetFolder(start.get());
    }
    if (!name.empty()) box->SetFileName(name.c_str());
    Hr h = box->Show(owner);
    if (h == kCancelled) return Picked::Closed;
    Com<ShellItem> chosen;
    wchar_t* text = nullptr;
    if (good(h)) h = box->GetResult(reinterpret_cast<ShellItem**>(chosen.put()));
    if (good(h) && chosen) h = chosen->GetDisplayName(kFileSystemPath, &text);
    if (!good(h) || !text) {
        why = "la boîte des fichiers de Windows n'a pas rendu de chemin (" + hex(h) + ")";
        return Picked::Missing;
    }
    path = narrow(text);
    a.coFree(text);
    return Picked::Chosen;
}

Picked pick(const Wish& wish, void* owner, std::string& path, std::string& why)
{
    const Api& a = api();
    if (!a.complete()) {
        why = "ce Windows n'a pas la boîte des fichiers";
        return Picked::Missing;
    }
    // Ce fil n'ouvre que la boîte : la netteté qu'on lui donne ne change rien aux autres fenêtres du programme.
    if (a.dpi) a.dpi(reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-4)));   // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    if (const Hr h = a.coInit(nullptr, 0x6); !good(h)) {   // COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE
        why = "COM ne s'ouvre pas (" + hex(h) + ")";
        return Picked::Missing;
    }
    const Picked picked = choose(a, wish, owner ? static_cast<HWND>(owner) : GetForegroundWindow(), path, why);
    a.coUninit();
    return picked;
}

#else

// ------------------------------------------------------------------------------------------------------------------
// Ailleurs
// ------------------------------------------------------------------------------------------------------------------

std::string env(const char* name)
{
    const char* value = std::getenv(name);
    return value ? std::string(value) : std::string();
}

Picked pick(const Wish&, void*, std::string&, std::string& why)
{
    why = "ce système n'a pas de boîte des fichiers à lui";
    return Picked::Missing;
}

#endif

}  // namespace

bool before(const std::string& a, const std::string& b)
{
    const std::vector<std::uint32_t> x = plainOf(a);
    const std::vector<std::uint32_t> y = plainOf(b);
    // Un nombre : ses zéros de tête ne comptent pas. Rend où il finit.
    const auto number = [](const std::vector<std::uint32_t>& in, std::size_t& from) {
        while (from < in.size() && in[from] == '0') ++from;
        std::size_t to = from;
        while (to < in.size() && isDigit(in[to])) ++to;
        return to;
    };
    std::size_t i = 0;
    std::size_t j = 0;
    while (i < x.size() && j < y.size()) {
        if (isDigit(x[i]) && isDigit(y[j])) {
            const std::size_t ie = number(x, i);
            const std::size_t je = number(y, j);
            if (ie - i != je - j) return ie - i < je - j;   // le plus long est le plus grand
            for (; i < ie; ++i, ++j)
                if (x[i] != y[j]) return x[i] < y[j];
            continue;
        }
        if (x[i] != y[j]) return rankOf(x[i]) < rankOf(y[j]);
        ++i;
        ++j;
    }
    if (i < x.size() || j < y.size()) return i >= x.size();
    return a < b;
}

std::vector<Kind> kindsOf(const std::string& files)
{
    std::vector<Kind> out;
    const std::vector<std::string> parts = cutAt(files, '|');
    // Un nom, ses motifs, un nom, ses motifs… Des motifs seuls en font une sorte qui porte leur nom.
    for (std::size_t k = 0; k < parts.size(); k += 2) {
        const bool alone = k + 1 >= parts.size();
        std::string patterns;
        for (const std::string& p : cutAt(alone ? parts[k] : parts[k + 1], ';'))
            if (!p.empty()) patterns += (patterns.empty() ? "" : ";") + p;
        if (!patterns.empty()) out.push_back({alone || parts[k].empty() ? patterns : parts[k], patterns});
    }
    return out;
}

bool fits(const std::string& name, const std::vector<Kind>& kinds)
{
    if (kinds.empty()) return true;
    for (const Kind& kind : kinds)
        for (const std::string& pattern : cutAt(kind.patterns, ';'))
            if (pattern == "*.*" || (!pattern.empty() && follows(name, pattern))) return true;
    return false;
}

#if defined(_WIN32)

char separator() { return '\\'; }

std::string here() { return narrow(fullPath(L".")); }

Listing list(const std::string& asked)
{
    Listing out;
    const std::string wanted = cleaned(asked);
    if (wanted.empty()) {
        out.top = true;
        for (const std::wstring& drive : drives()) out.entries.push_back({narrow(drive), true, 0, 0});
        finish(out);
        return out;
    }
    std::wstring dir = fullPath(widen(wanted));
    if (isFile(dir)) {
        out.file = narrow(dir.substr(dir.find_last_of(L'\\') + 1));
        dir = parentOf(dir);
    }
    out.path = narrow(dir);
    out.parent = narrow(parentOf(dir));
    WIN32_FIND_DATAW found;
    // FindExInfoBasic : sans le nom court ; FIND_FIRST_EX_LARGE_FETCH : par grands paquets, ce que le réseau aime mieux.
    const HANDLE h = FindFirstFileExW((longPath(dir) + (!dir.empty() && dir.back() == L'\\' ? L"*" : L"\\*")).c_str(), FindExInfoBasic, &found, FindExSearchNameMatch, nullptr, FIND_FIRST_EX_LARGE_FETCH);
    if (h == INVALID_HANDLE_VALUE) {
        const DWORD error = GetLastError();
        if (error == ERROR_FILE_NOT_FOUND && isFolder(dir)) {   // la racine d'un lecteur vide
            finish(out);
            return out;
        }
        constexpr DWORD kNotReady = 21;                        // ERROR_NOT_READY : un lecteur de disques vide, une carte retirée
        out.error = error == ERROR_ACCESS_DENIED ? "Accès refusé : " + out.path
                  : error == kNotReady           ? "Ce lecteur est vide : " + out.path
                  : error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND || error == ERROR_INVALID_NAME ? "Dossier introuvable : " + out.path
                                                                                                                   : "Ce dossier ne se lit pas (erreur " + std::to_string(error) + ") : " + out.path;
        return out;
    }
    do {
        const std::wstring name = found.cFileName;
        if (name == L"." || name == L".." || (found.dwFileAttributes & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)) != 0) continue;
        if (out.entries.size() >= kMaxEntries) {
            out.truncated = true;
            break;
        }
        Entry e;
        e.name = narrow(name);
        e.folder = (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
        if (!e.folder) e.size = (static_cast<std::uint64_t>(found.nFileSizeHigh) << 32) | found.nFileSizeLow;
        // Un FILETIME : des centaines de nanosecondes, depuis 1601.
        const std::uint64_t ticks = (static_cast<std::uint64_t>(found.ftLastWriteTime.dwHighDateTime) << 32) | found.ftLastWriteTime.dwLowDateTime;
        if (ticks > 116444736000000000u) e.time = static_cast<long long>((ticks - 116444736000000000u) / 10000000u);
        out.entries.push_back(std::move(e));
    } while (FindNextFileW(h, &found));
    FindClose(h);
    finish(out);
    return out;
}

std::vector<Place> places()
{
    std::vector<Place> out;
    // Là où Windows les range : dans OneDrive, si OneDrive les sauvegarde.
    const Api& a = api();
    for (const Known& known : kKnown) {
        wchar_t* text = nullptr;
        if (a.known && a.coFree && good(a.known(known.folder, 0, nullptr, &text)) && text) out.push_back({known.id, narrow(text)});
        if (text) a.coFree(text);
    }
    for (const std::wstring& drive : drives()) out.push_back({"root", narrow(drive) + "\\"});
    return out;
}

#else

namespace {
namespace fs = std::filesystem;

// Le chemin complet d'un chemin, sans « . », sans « .. », sans séparateur à la fin.
fs::path fullPath(const std::string& path)
{
    std::error_code ec;
    fs::path p = fs::absolute(fs::u8path(path), ec).lexically_normal();
    if (!p.has_filename() && p.has_relative_path()) p = p.parent_path();
    return p;
}

}  // namespace

char separator() { return '/'; }

std::string here() { return fullPath(".").u8string(); }

Listing list(const std::string& asked)
{
    Listing out;
    const std::string wanted = cleaned(asked);
    std::error_code ec;
    fs::path dir = fullPath(wanted.empty() ? "/" : wanted);
    if (fs::is_regular_file(dir, ec)) {
        out.file = dir.filename().u8string();
        dir = dir.parent_path();
    }
    out.path = dir.u8string();
    out.top = !dir.has_relative_path();
    if (!out.top) out.parent = dir.parent_path().u8string();
    fs::directory_iterator it(dir, ec);
    if (ec) {
        out.error = (ec == std::errc::permission_denied ? "Accès refusé : " : ec == std::errc::no_such_file_or_directory || ec == std::errc::not_a_directory ? "Dossier introuvable : " : "Ce dossier ne se lit pas : ") + out.path;
        return out;
    }
    // C++17 n'a pas de conversion entre l'horloge des fichiers et celle du système. Leur écart est un nombre entier de secondes : ce
    // qui passe entre les deux lectures n'en est pas.
    const auto apart = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()) - std::chrono::duration<double>(fs::file_time_type::clock::now().time_since_epoch());
    const long long skew = std::llround(apart.count());
    for (const fs::directory_iterator end; it != end; it.increment(ec)) {
        if (ec) break;
        std::error_code no;
        Entry e;
        e.name = it->path().filename().u8string();
        if (e.name.empty() || e.name[0] == '.') continue;
        e.folder = it->is_directory(no);
        if (!e.folder && !it->is_regular_file(no)) continue;   // ni un tube, ni un périphérique, ni un lien cassé
        if (out.entries.size() >= kMaxEntries) {
            out.truncated = true;
            break;
        }
        if (!e.folder) {
            const std::uintmax_t size = it->file_size(no);
            if (!no) e.size = static_cast<std::uint64_t>(size);
        }
        const fs::file_time_type at = it->last_write_time(no);
        // La seconde entamée ne compte pas : l'horloge des fichiers de libstdc++ part de 2174, un « duration_cast » l'y ajouterait.
        if (!no) e.time = std::chrono::floor<std::chrono::seconds>(at.time_since_epoch()).count() + skew;
        out.entries.push_back(std::move(e));
    }
    finish(out);
    return out;
}

std::vector<Place> places()
{
    std::vector<Place> out;
    const std::string home = env("HOME");
    std::error_code ec;
    if (!home.empty() && fs::is_directory(fs::u8path(home), ec)) {
        out.push_back({"home", home});
        for (const auto& known : {std::pair<const char*, const char*>{"desktop", "Desktop"}, {"desktop", "Bureau"}, {"documents", "Documents"}, {"downloads", "Downloads"}, {"downloads", "Téléchargements"}}) {
            const fs::path dir = fs::u8path(home) / fs::u8path(known.second);
            if (fs::is_directory(dir, ec)) out.push_back({known.first, dir.u8string()});
        }
    }
    out.push_back({"root", "/"});
    return out;
}

#endif

const Tools& tools()
{
#if defined(_WIN32)
    constexpr bool kBox = true;
#else
    constexpr bool kBox = false;
#endif
    static const Tools all = {&list, &places, &here, separator(), &kindsOf, &fits, kBox, &pick};
    return all;
}

}  // namespace fl::disk
