// system_transport.cpp — le système d'un programme (Filaire 0.48) : ce PC, son écran, son clavier, sa souris, ses
// fenêtres, et le clavier et la souris simulés. Voir system_transport.h.
//
// Sous Windows : user32 (l'écran, le clavier, la souris, les fenêtres, la simulation), kernel32 et advapi32 (ce PC,
// le registre) ; et, cherchées à la demande pour ne rien exiger d'un Windows plus ancien, les fonctions de Windows 10
// (l'échelle des écrans, l'architecture du PC) et celle de dwmapi (les fenêtres que le système garde masquées).
// Ailleurs : ce que POSIX, Linux et macOS disent du PC.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "system_transport.h"

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <cwchar>
#include <string>
#include <utility>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#if defined(_MSC_VER)
// Avec MSVC, les bibliothèques se demandent ici ; MinGW les reçoit en ligne de commande (-luser32 -ladvapi32).
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "advapi32.lib")
#endif
#else
#include <fstream>
#include <pwd.h>
#include <sys/statvfs.h>
#include <sys/utsname.h>
#include <time.h>
#include <unistd.h>
#if defined(__linux__)
#include <dirent.h>
#include <sys/sysinfo.h>
#endif
#if defined(__APPLE__)
#include <sys/sysctl.h>
#include <sys/types.h>
#endif
#endif

namespace fl::sys {

namespace {

// ------------------------------------------------------------------------------------------------------------------
// Les textes
// ------------------------------------------------------------------------------------------------------------------

std::string trim(const std::string& s)
{
    std::size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t' || s[a] == '\r' || s[a] == '\n')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r' || s[b - 1] == '\n')) --b;
    return s.substr(a, b - a);
}

// Les points de code d'un texte UTF-8 ; un octet qui n'en commence pas un donne U+FFFD.
std::vector<char32_t> codePoints(const std::string& s)
{
    std::vector<char32_t> out;
    for (std::size_t i = 0; i < s.size();) {
        const auto c = static_cast<unsigned char>(s[i]);
        int more = 0;
        char32_t cp = c;
        if (c >= 0xF0 && c < 0xF8) cp = c & 0x07u, more = 3;
        else if (c >= 0xE0) cp = c & 0x0Fu, more = 2;
        else if (c >= 0xC0) cp = c & 0x1Fu, more = 1;
        else if (c >= 0x80) more = -1;
        ++i;
        if (more < 0) {
            out.push_back(0xFFFD);
            continue;
        }
        bool good = true;
        for (; more > 0; --more, ++i) {
            if (i >= s.size() || (static_cast<unsigned char>(s[i]) & 0xC0) != 0x80) {
                good = false;
                break;
            }
            cp = (cp << 6) | (static_cast<unsigned char>(s[i]) & 0x3Fu);
        }
        out.push_back(good ? cp : 0xFFFD);
    }
    return out;
}

std::string utf8(char32_t cp)
{
    std::string s;
    if (cp < 0x80) s += static_cast<char>(cp);
    else if (cp < 0x800) {
        s += static_cast<char>(0xC0 | (cp >> 6));
        s += static_cast<char>(0x80 | (cp & 0x3F));
    } else if (cp < 0x10000) {
        s += static_cast<char>(0xE0 | (cp >> 12));
        s += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        s += static_cast<char>(0x80 | (cp & 0x3F));
    } else {
        s += static_cast<char>(0xF0 | (cp >> 18));
        s += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
        s += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        s += static_cast<char>(0x80 | (cp & 0x3F));
    }
    return s;
}

// Une lettre latine en minuscule : l'ASCII, les capitales accentuées du latin-1, Œ et Ÿ.
char32_t lowerLetter(char32_t c)
{
    if (c >= U'A' && c <= U'Z') return c + 32;
    if (c >= 0xC0 && c <= 0xDE && c != 0xD7) return c + 32;
    if (c == 0x152) return 0x153;
    if (c == 0x178) return 0xFF;
    return c;
}

// Le texte en minuscules, pour chercher une fenêtre sans souci de la casse.
std::string lower(const std::string& s)
{
    std::string out;
    for (const char32_t c : codePoints(s)) out += utf8(lowerLetter(c));
    return out;
}

// La lettre sans son accent, pour lire un nom de touche : « échap » comme « echap ».
const char* plainLetter(char32_t c)
{
    switch (c) {
        case 0xE0: case 0xE1: case 0xE2: case 0xE3: case 0xE4: case 0xE5: return "a";
        case 0xE7: return "c";
        case 0xE8: case 0xE9: case 0xEA: case 0xEB: return "e";
        case 0xEC: case 0xED: case 0xEE: case 0xEF: return "i";
        case 0xF1: return "n";
        case 0xF2: case 0xF3: case 0xF4: case 0xF5: case 0xF6: return "o";
        case 0xF9: case 0xFA: case 0xFB: case 0xFC: return "u";
        case 0xFD: case 0xFF: return "y";
        case 0x153: return "oe";
        default: return nullptr;
    }
}

// Un nom de touche ramené à sa forme simple : minuscules, sans accents, sans les points d'abréviation (« Verr. maj. »
// comme « verr maj »), les espaces et les soulignés réduits à une espace.
std::string foldName(const std::string& s)
{
    std::string out;
    for (const char32_t raw : codePoints(trim(s))) {
        const char32_t c = lowerLetter(raw);
        if (c == U' ' || c == U'_' || c == U'\t') {
            if (!out.empty() && out.back() != ' ') out += ' ';
            continue;
        }
        if (c == U'.' && !out.empty() && std::isalpha(static_cast<unsigned char>(out.back()))) continue;
        if (const char* plain = plainLetter(c)) out += plain;
        else out += utf8(c);
    }
    while (!out.empty() && out.back() == ' ') out.pop_back();
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// Les noms des touches
// ------------------------------------------------------------------------------------------------------------------

struct KeyDef {
    int vk;
    bool extended;
    const char* name;      // le nom que rend « Touches enfoncées »
    const char* aliases;   // les autres noms, sous leur forme simple, séparés par « | »
};

// Les lettres, les chiffres, F1 à F24 et les chiffres du pavé numérique se reconnaissent sans cette table.
const KeyDef kKeys[] = {
    {0x08, false, "Retour arrière", "retour arriere|backspace|back|effacement arriere|bksp"},
    {0x09, false, "Tab", "tab|tabulation"},
    {0x0D, false, "Entrée", "entree|enter|return|retour chariot"},
    {0x10, false, "Maj", "maj|majuscule|shift"},
    {0x11, false, "Ctrl", "ctrl|control|controle|ctl"},
    {0x12, false, "Alt", "alt"},
    {0x13, false, "Pause", "pause|break|attn"},
    {0x14, false, "Verr. maj.", "verr maj|verrmaj|verrouillage majuscule|verrouillage majuscules|caps lock|capslock|caps"},
    {0x1B, false, "Échap", "echap|echappement|esc|escape"},
    {0x20, false, "Espace", "espace|space|barre espace|spacebar"},
    {0x21, true, "Page préc.", "page prec|page precedente|pgup|page up|pageup|page haut"},
    {0x22, true, "Page suiv.", "page suiv|page suivante|pgdn|page down|pagedown|page bas"},
    {0x23, true, "Fin", "fin|end"},
    {0x24, true, "Début", "debut|home|origine"},
    {0x25, true, "Gauche", "gauche|left|fleche gauche|left arrow"},
    {0x26, true, "Haut", "haut|up|fleche haut|up arrow"},
    {0x27, true, "Droite", "droite|right|fleche droite|right arrow"},
    {0x28, true, "Bas", "bas|down|fleche bas|down arrow"},
    {0x2C, true, "Impr. écran", "impr ecran|imprecran|impression ecran|print screen|printscreen|prtsc|prt sc|impr"},
    {0x2D, true, "Inser", "inser|inserer|insert|ins"},
    {0x2E, true, "Suppr", "suppr|supprimer|suppression|delete|del"},
    {0x5B, true, "Win", "win|windows|win gauche|lwin|super|meta"},
    {0x5C, true, "Win droite", "win droite|win droit|rwin"},
    {0x5D, true, "Menu", "menu|menu contextuel|applications|apps|appskey"},
    {0x6A, false, "Pavé *", "pave *|num *|pave multiplier|multiply"},
    {0x6B, false, "Pavé +", "pave +|num +|pave plus|add"},
    {0x6D, false, "Pavé -", "pave -|num -|pave moins|subtract"},
    {0x6E, false, "Pavé .", "pave .|num .|pave virgule|pave point|decimal"},
    {0x6F, true, "Pavé /", "pave /|num /|pave diviser|divide"},
    {0x90, true, "Verr. num.", "verr num|verrnum|verrouillage numerique|num lock|numlock"},
    {0x91, false, "Arrêt défil.", "arret defil|arret defilement|scroll lock|scrolllock|scroll"},
    {0xA0, false, "Maj gauche", "maj gauche|shift gauche|lshift|left shift"},
    {0xA1, false, "Maj droite", "maj droite|maj droit|shift droit|rshift|right shift"},
    {0xA2, false, "Ctrl gauche", "ctrl gauche|lctrl|lcontrol|left ctrl|left control"},
    {0xA3, true, "Ctrl droit", "ctrl droit|ctrl droite|rctrl|rcontrol|right ctrl|right control"},
    {0xA4, false, "Alt gauche", "alt gauche|lalt|left alt"},
    {0xA5, true, "AltGr", "altgr|alt gr|alt droit|alt droite|ralt|right alt"},
    {0xAD, true, "Muet", "muet|sourdine|mute|volume mute"},
    {0xAE, true, "Volume -", "volume -|volume moins|volume down|vol -"},
    {0xAF, true, "Volume +", "volume +|volume plus|volume up|vol +"},
    {0xB0, true, "Piste suivante", "piste suivante|next track|media next"},
    {0xB1, true, "Piste précédente", "piste precedente|previous track|prev track|media prev|media previous"},
    {0xB2, true, "Arrêt du média", "arret du media|arret media|media stop|stop media"},
    {0xB3, true, "Lecture/Pause", "lecture/pause|lecture pause|play/pause|play pause|media play pause"},
};

bool aliasOf(const KeyDef& d, const std::string& folded)
{
    const std::string list = d.aliases;
    std::size_t at = 0;
    for (;;) {
        const std::size_t bar = list.find('|', at);
        if (list.compare(at, bar == std::string::npos ? std::string::npos : bar - at, folded) == 0) return true;
        if (bar == std::string::npos) return false;
        at = bar + 1;
    }
}

// Un nombre, à la fin d'un nom : « f12 » après « f », « 3 » après « pave ».
int trailingNumber(const std::string& folded, const std::string& prefix)
{
    if (folded.size() <= prefix.size() || folded.compare(0, prefix.size(), prefix) != 0 || folded.size() - prefix.size() > 2) return -1;
    int n = 0;
    for (std::size_t i = prefix.size(); i < folded.size(); ++i) {
        if (folded[i] < '0' || folded[i] > '9') return -1;
        n = n * 10 + (folded[i] - '0');
    }
    return n;
}

[[noreturn]] void unknownKey(const std::string& name)
{
    throw Failure("touche inconnue : « " + name +
                  " » (une lettre, un chiffre, F1 à F24, Entrée, Échap, Espace, Tab, Retour arrière, Suppr, Ctrl, Maj, Alt, Win, Haut, Bas, "
                  "Gauche, Droite, Début, Fin, Page préc., Page suiv., Pavé 0 à Pavé 9…)");
}

#if defined(_WIN32)
// ------------------------------------------------------------------------------------------------------------------
// Windows
// ------------------------------------------------------------------------------------------------------------------

std::string narrow(const wchar_t* w, int size)
{
    if (!w || size <= 0) return std::string();
    const int n = WideCharToMultiByte(CP_UTF8, 0, w, size, nullptr, 0, nullptr, nullptr);
    if (n <= 0) return std::string();
    std::string s(static_cast<std::size_t>(n), '\0');
    WideCharToMultiByte(CP_UTF8, 0, w, size, &s[0], n, nullptr, nullptr);
    return s;
}

std::string narrow(const std::wstring& w) { return narrow(w.data(), static_cast<int>(w.size())); }

HWND hwnd(Handle h) { return reinterpret_cast<HWND>(static_cast<std::uintptr_t>(h)); }
Handle handleOf(HWND w) { return static_cast<Handle>(reinterpret_cast<std::uintptr_t>(w)); }

// Une fonction que GetProcAddress rend, convertie par void (*)() comme le veut GCC.
template <class F>
F symbol(HMODULE module, const char* name)
{
    return module ? reinterpret_cast<F>(reinterpret_cast<void (*)()>(GetProcAddress(module, name))) : nullptr;
}

// Une bibliothèque du dossier système de Windows, chargée par son chemin entier : rien de ce qui traîne ailleurs ne
// prend sa place.
HMODULE systemLibrary(const wchar_t* name)
{
    wchar_t dir[MAX_PATH];
    const UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return nullptr;
    std::wstring path(dir, n);
    path += L"\\";
    path += name;
    return LoadLibraryW(path.c_str());
}

// Le programme voit les vrais pixels de chaque écran (attentif à l'échelle par écran, Windows 10 1703) ; sur un
// Windows plus ancien, ceux de l'écran principal. À faire avant de lire une position, une seule fois : une variable
// statique s'en charge, sans <mutex>, que MinGW n'a pas toujours.
void dpiAware()
{
    static const bool done = [] {
        using SetContext = BOOL(WINAPI*)(HANDLE);
        const auto set = symbol<SetContext>(GetModuleHandleW(L"user32.dll"), "SetProcessDpiAwarenessContext");
        // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        if (set && set(reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-4)))) return true;
        return SetProcessDPIAware() != 0;
    }();
    (void)done;
}

std::string registryText(HKEY root, const wchar_t* key, const wchar_t* value)
{
    wchar_t buffer[512];
    DWORD size = sizeof buffer;
    if (RegGetValueW(root, key, value, RRF_RT_REG_SZ, nullptr, buffer, &size) != ERROR_SUCCESS) return std::string();
    buffer[511] = L'\0';
    return trim(narrow(buffer, static_cast<int>(std::wcslen(buffer))));
}

bool pressed(int vk) { return (GetAsyncKeyState(vk) & 0x8000) != 0; }

// Un caractère seul : la touche qui le donne dans la disposition du clavier en cours, et ce qu'il faut tenir avec.
Key characterKey(char32_t c, const std::string& name)
{
    if (c > 0xFFFF) unknownKey(name);
    const SHORT scan = VkKeyScanW(static_cast<WCHAR>(c));
    if (scan == -1 || (scan & 0xFF) == 0xFF) unknownKey(name);
    Key k;
    k.vk = scan & 0xFF;
    k.shifts = (scan >> 8) & 0x07;
    return k;
}

// Le caractère d'une touche de ponctuation, dans la disposition en cours ; 0 s'il n'y en a pas.
// (Le bit de poids fort d'une touche morte, « ^ » ou « ¨ », tombe avec le masque.)
char32_t keyCharacter(int vk) { return static_cast<char32_t>(MapVirtualKeyW(static_cast<UINT>(vk), MAPVK_VK_TO_CHAR) & 0xFFFFu); }

INPUT keyInput(const Key& k, bool up)
{
    INPUT in{};
    in.type = INPUT_KEYBOARD;
    in.ki.wVk = static_cast<WORD>(k.vk);
    in.ki.wScan = static_cast<WORD>(MapVirtualKeyW(static_cast<UINT>(k.vk), MAPVK_VK_TO_VSC));
    in.ki.dwFlags = static_cast<DWORD>((k.extended ? KEYEVENTF_EXTENDEDKEY : 0) | (up ? KEYEVENTF_KEYUP : 0));
    return in;
}

INPUT unicodeInput(char16_t unit, bool up)
{
    INPUT in{};
    in.type = INPUT_KEYBOARD;
    in.ki.wScan = static_cast<WORD>(unit);
    in.ki.dwFlags = static_cast<DWORD>(KEYEVENTF_UNICODE | (up ? KEYEVENTF_KEYUP : 0));
    return in;
}

INPUT mouseInput(DWORD flags, DWORD data)
{
    INPUT in{};
    in.type = INPUT_MOUSE;
    in.mi.dwFlags = flags;
    in.mi.mouseData = data;
    return in;
}

// Ce qui part, par paquets : ce qui part ensemble ne se mêle pas à la saisie de l'utilisateur.
void send(std::vector<INPUT>& inputs)
{
    for (std::size_t at = 0; at < inputs.size(); at += 512) {
        const UINT n = static_cast<UINT>(std::min<std::size_t>(512, inputs.size() - at));
        if (SendInput(n, &inputs[at], static_cast<int>(sizeof(INPUT))) != n)
            throw Failure("Windows a refusé la saisie simulée : un autre programme la bloque, ou le bureau est verrouillé");
    }
}

// Attend, au plus ms millisecondes, que la fenêtre ait fait ce qu'on lui demande.
template <class Done>
bool settle(Done done, int ms = 1000)
{
    const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms);
    for (;;) {
        if (done()) return true;
        if (std::chrono::steady_clock::now() >= end) return false;
        Sleep(10);
    }
}

std::string titleOf(HWND h)
{
    const int n = GetWindowTextLengthW(h);
    if (n <= 0) return std::string();
    std::wstring w(static_cast<std::size_t>(n) + 1, L'\0');
    const int got = GetWindowTextW(h, &w[0], n + 1);
    return narrow(w.data(), got);
}

std::string classOf(HWND h)
{
    wchar_t kind[256] = {};
    const int n = GetClassNameW(h, kind, 256);
    return narrow(kind, n);
}

std::string programOf(HWND h)
{
    DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    if (pid == 0) return std::string();
    const HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process) return std::string();
    std::wstring path(1024, L'\0');
    DWORD size = 1024;
    std::string name;
    if (QueryFullProcessImageNameW(process, 0, &path[0], &size)) {
        path.resize(size);
        const std::size_t slash = path.find_last_of(L"\\/");
        name = narrow(slash == std::wstring::npos ? path : path.substr(slash + 1));
    }
    CloseHandle(process);
    return name;
}

// Une fenêtre que Windows tient masquée : celle d'une application du Store suspendue, d'un autre bureau virtuel.
bool cloaked(HWND h)
{
    using Get = LONG(WINAPI*)(HWND, DWORD, void*, DWORD);   // DwmGetWindowAttribute, qui rend un HRESULT
    static const Get get = symbol<Get>(systemLibrary(L"dwmapi.dll"), "DwmGetWindowAttribute");
    DWORD value = 0;
    return get && get(h, 14 /* DWMWA_CLOAKED */, &value, static_cast<DWORD>(sizeof value)) == 0 && value != 0;
}

// Une fenêtre qu'on peut nommer : un titre, pas le bureau lui-même ; visible, ni masquée ni palette d'outils, sauf
// pour qui veut aussi les fenêtres cachées.
bool listed(HWND h, bool hidden)
{
    if (GetWindowTextLengthW(h) <= 0) return false;
    wchar_t kind[64] = {};
    if (GetClassNameW(h, kind, 64) > 0 && std::wcscmp(kind, L"Progman") == 0) return false;
    if (hidden) return true;
    if (!IsWindowVisible(h) || cloaked(h)) return false;
    return (GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOOLWINDOW) == 0;
}

struct Enumeration {
    bool hidden = false;
    std::vector<Handle> found;
};

BOOL CALLBACK collect(HWND h, LPARAM data)
{
    Enumeration& e = *reinterpret_cast<Enumeration*>(data);
    if (listed(h, e.hidden)) e.found.push_back(handleOf(h));
    return TRUE;
}

[[noreturn]] void gone()
{
    throw Failure("cette fenêtre n'existe plus : son programme l'a fermée");
}

HWND live(Handle id)
{
    const HWND h = hwnd(id);
    if (!h || !IsWindow(h)) gone();
    return h;
}

// Une fenêtre réduite ou agrandie, rendue à sa taille normale pour être déplacée ou redimensionnée.
void normal(HWND h)
{
    if (!IsIconic(h) && !IsZoomed(h)) return;
    ShowWindowAsync(h, SW_RESTORE);
    settle([h] { return !IsIconic(h) && !IsZoomed(h); });
}

void tapAlt()
{
    Key alt;
    alt.vk = 0x12;
    std::vector<INPUT> inputs{keyInput(alt, false), keyInput(alt, true)};
    SendInput(static_cast<UINT>(inputs.size()), inputs.data(), static_cast<int>(sizeof(INPUT)));
}
#else
// ------------------------------------------------------------------------------------------------------------------
// Hors de Windows
// ------------------------------------------------------------------------------------------------------------------

#if defined(__linux__)
std::string fileLine(const char* path)
{
    std::ifstream in(path);
    std::string line;
    std::getline(in, line);
    return trim(line);
}
#endif

// La valeur d'une clé dans un fichier « clé = valeur » ou « clé: valeur » (/etc/os-release, /proc/cpuinfo).
std::string fileValue(const char* path, const std::string& key, char separator)
{
    std::ifstream in(path);
    std::string line;
    while (std::getline(in, line)) {
        const std::size_t sep = line.find(separator);
        if (sep == std::string::npos || trim(line.substr(0, sep)) != key) continue;
        std::string value = trim(line.substr(sep + 1));
        if (value.size() >= 2 && (value.front() == '"' || value.front() == '\'') && value.back() == value.front())
            value = value.substr(1, value.size() - 2);
        return value;
    }
    return std::string();
}

[[noreturn]] void windowsOnly(const char* what) { throw Unsupported(what); }

std::string architectureName(const std::string& machine)
{
    if (machine == "x86_64" || machine == "amd64") return "x64";
    if (machine == "aarch64" || machine == "arm64") return "ARM64";
    if (machine == "i386" || machine == "i486" || machine == "i586" || machine == "i686") return "x86";
    if (machine.compare(0, 3, "arm") == 0) return "ARM";
    return machine;
}
#endif

}  // namespace

// ==================================================================================================================
// Ce PC
// ==================================================================================================================

#if defined(_WIN32)
Machine machine()
{
    Machine m;
    m.windows = true;
    wchar_t name[256];
    DWORD size = 256;
    if (GetComputerNameExW(ComputerNameDnsHostname, name, &size)) m.name = narrow(name, static_cast<int>(size));
    wchar_t user[257];
    size = 257;
    if (GetUserNameW(user, &size) && size > 0) m.user = narrow(user, static_cast<int>(size) - 1);
    const wchar_t* const nt = L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion";
    std::string product = registryText(HKEY_LOCAL_MACHINE, nt, L"ProductName");
    const std::string display = registryText(HKEY_LOCAL_MACHINE, nt, L"DisplayVersion");
    const std::string build = registryText(HKEY_LOCAL_MACHINE, nt, L"CurrentBuildNumber");
    if (product.empty()) product = "Windows";
    // Windows 11 se dit encore « Windows 10 » dans le registre : son numéro de version le trahit, 22000 et au-delà.
    if (std::atoi(build.c_str()) >= 22000 && product.compare(0, 10, "Windows 10") == 0) product.replace(0, 10, "Windows 11");
    m.system = product;
    if (!display.empty()) m.system += " " + display;
    if (!build.empty()) m.system += " (build " + build + ")";
    return m;
}

Memory memory()
{
    MEMORYSTATUSEX status{};
    status.dwLength = static_cast<DWORD>(sizeof status);
    if (!GlobalMemoryStatusEx(&status)) throw Failure("Windows ne dit pas sa mémoire");
    Memory m;
    m.totalMb = static_cast<double>(status.ullTotalPhys) / 1048576.0;
    m.freeMb = static_cast<double>(status.ullAvailPhys) / 1048576.0;
    m.usedPercent = m.totalMb > 0 ? (m.totalMb - m.freeMb) * 100.0 / m.totalMb : 0;
    return m;
}

Processor processor()
{
    Processor p;
    p.name = registryText(HKEY_LOCAL_MACHINE, L"HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0", L"ProcessorNameString");
    SYSTEM_INFO info{};
    GetNativeSystemInfo(&info);
    p.cores = static_cast<int32_t>(info.dwNumberOfProcessors);
    // L'architecture du PC lui-même, pas celle que ce programme émule : IsWow64Process2 (Windows 10 1709) le dit.
    using Wow = BOOL(WINAPI*)(HANDLE, USHORT*, USHORT*);
    const auto wow = symbol<Wow>(GetModuleHandleW(L"kernel32.dll"), "IsWow64Process2");
    USHORT process = 0, native = 0;
    if (wow && wow(GetCurrentProcess(), &process, &native)) {
        switch (native) {
            case 0x8664: p.architecture = "x64"; break;
            case 0xAA64: p.architecture = "ARM64"; break;
            case 0x014C: p.architecture = "x86"; break;
            case 0x01C4: p.architecture = "ARM"; break;
            default: break;
        }
    }
    if (p.architecture.empty()) {
        switch (info.wProcessorArchitecture) {
            case 9: p.architecture = "x64"; break;
            case 12: p.architecture = "ARM64"; break;
            case 0: p.architecture = "x86"; break;
            case 5: p.architecture = "ARM"; break;
            default: p.architecture = "inconnue"; break;
        }
    }
    return p;
}

Battery battery()
{
    Battery b;
    SYSTEM_POWER_STATUS s{};
    if (!GetSystemPowerStatus(&s)) return b;
    b.present = s.BatteryFlag != 255 && (s.BatteryFlag & 128) == 0;
    b.percent = b.present && s.BatteryLifePercent <= 100 ? static_cast<int32_t>(s.BatteryLifePercent) : -1;
    b.plugged = s.ACLineStatus == 1 || !b.present;
    return b;
}

double uptimeSeconds() { return static_cast<double>(GetTickCount64()) / 1000.0; }

Disk disk(const std::string& path)
{
    const std::string where = trim(path).empty() ? std::string(".") : trim(path);
    const int n = MultiByteToWideChar(CP_UTF8, 0, where.data(), static_cast<int>(where.size()), nullptr, 0);
    std::wstring w(static_cast<std::size_t>(n > 0 ? n : 0), L'\0');
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, where.data(), static_cast<int>(where.size()), &w[0], n);
    ULARGE_INTEGER available{}, total{}, free{};
    if (!GetDiskFreeSpaceExW(w.c_str(), &available, &total, &free)) {
        const DWORD e = GetLastError();
        if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND || e == 123 /* ERROR_INVALID_NAME */)
            throw Failure("le chemin « " + where + " » n'existe pas");
        if (e == ERROR_ACCESS_DENIED) throw Failure("accès refusé au disque de « " + where + " »");
        if (e == 21 /* ERROR_NOT_READY */) throw Failure("le lecteur de « " + where + " » n'est pas prêt : aucun disque dedans");
        throw Failure("le disque de « " + where + " » ne se lit pas (erreur " + std::to_string(static_cast<unsigned long>(e)) + ")");
    }
    Disk d;
    d.totalGb = static_cast<double>(total.QuadPart) / 1073741824.0;
    d.freeGb = static_cast<double>(available.QuadPart) / 1073741824.0;
    return d;
}
#else
Machine machine()
{
    Machine m;
    char host[256] = {};
    if (gethostname(host, sizeof host - 1) == 0) m.name = host;
    if (const passwd* pw = getpwuid(geteuid())) m.user = pw->pw_name;
    if (m.user.empty())
        if (const char* u = std::getenv("USER")) m.user = u;
    m.system = fileValue("/etc/os-release", "PRETTY_NAME", '=');
    if (m.system.empty()) {
        utsname u{};
        if (uname(&u) == 0) m.system = std::string(u.sysname) + " " + u.release;
    }
    return m;
}

Memory memory()
{
    Memory m;
#if defined(__linux__)
    const auto kb = [](const std::string& key) {
        const std::string v = fileValue("/proc/meminfo", key, ':');
        return v.empty() ? -1.0 : std::atof(v.c_str());
    };
    const double total = kb("MemTotal"), available = kb("MemAvailable");
    if (total > 0) {
        m.totalMb = total / 1024.0;
        m.freeMb = available >= 0 ? available / 1024.0 : 0;
    } else {
        struct sysinfo info{};
        if (sysinfo(&info) == 0) {
            m.totalMb = static_cast<double>(info.totalram) * info.mem_unit / 1048576.0;
            m.freeMb = static_cast<double>(info.freeram) * info.mem_unit / 1048576.0;
        }
    }
#else
    const long pages = sysconf(_SC_PHYS_PAGES), size = sysconf(_SC_PAGESIZE);
    if (pages > 0 && size > 0) m.totalMb = static_cast<double>(pages) * static_cast<double>(size) / 1048576.0;
#if defined(_SC_AVPHYS_PAGES)
    const long free = sysconf(_SC_AVPHYS_PAGES);
    if (free > 0 && size > 0) m.freeMb = static_cast<double>(free) * static_cast<double>(size) / 1048576.0;
#endif
#endif
    m.usedPercent = m.totalMb > 0 ? (m.totalMb - m.freeMb) * 100.0 / m.totalMb : 0;
    return m;
}

Processor processor()
{
    Processor p;
    const long online = sysconf(_SC_NPROCESSORS_ONLN);
    p.cores = online > 0 ? static_cast<int32_t>(online) : 1;
#if defined(__linux__)
    for (const char* key : {"model name", "Model", "Hardware", "cpu model", "Processor"}) {
        p.name = fileValue("/proc/cpuinfo", key, ':');
        if (!p.name.empty()) break;
    }
#elif defined(__APPLE__)
    char brand[256] = {};
    std::size_t size = sizeof brand - 1;
    if (sysctlbyname("machdep.cpu.brand_string", brand, &size, nullptr, 0) == 0) p.name = brand;
#endif
    utsname u{};
    if (uname(&u) == 0) p.architecture = architectureName(u.machine);
    return p;
}

Battery battery()
{
    Battery b;
#if defined(__linux__)
    bool mains = false, charging = false;
    if (DIR* dir = opendir("/sys/class/power_supply")) {
        while (const dirent* e = readdir(dir)) {
            if (e->d_name[0] == '.') continue;
            const std::string base = std::string("/sys/class/power_supply/") + e->d_name + "/";
            const std::string type = fileLine((base + "type").c_str());
            if (type == "Battery") {
                const std::string capacity = fileLine((base + "capacity").c_str());
                if (capacity.empty()) continue;
                b.present = true;
                b.percent = (std::max)(0, (std::min)(100, std::atoi(capacity.c_str())));   // entre parenthèses : les macros de <windows.h>
                const std::string status = fileLine((base + "status").c_str());
                charging = charging || status == "Charging" || status == "Full";
            } else if (fileLine((base + "online").c_str()) == "1") {
                mains = true;
            }
        }
        closedir(dir);
    }
    b.plugged = mains || charging || !b.present;
#else
    b.plugged = true;
#endif
    return b;
}

double uptimeSeconds()
{
#if defined(__linux__)
    std::ifstream in("/proc/uptime");
    double seconds = 0;
    if (in >> seconds) return seconds;
#endif
#if defined(__APPLE__)
    timeval boot{};
    std::size_t size = sizeof boot;
    int mib[2] = {CTL_KERN, KERN_BOOTTIME};
    if (sysctl(mib, 2, &boot, &size, nullptr, 0) == 0) return static_cast<double>(std::time(nullptr) - boot.tv_sec);
#endif
    timespec t{};
    clock_gettime(CLOCK_MONOTONIC, &t);
    return static_cast<double>(t.tv_sec) + static_cast<double>(t.tv_nsec) / 1e9;
}

Disk disk(const std::string& path)
{
    const std::string where = trim(path).empty() ? std::string(".") : trim(path);
    struct statvfs s {};
    if (statvfs(where.c_str(), &s) != 0) {
        const int e = errno;
        if (e == ENOENT || e == ENOTDIR) throw Failure("le chemin « " + where + " » n'existe pas");
        if (e == EACCES) throw Failure("accès refusé au disque de « " + where + " »");
        throw Failure("le disque de « " + where + " » ne se lit pas : " + std::strerror(e));
    }
    Disk d;
    d.totalGb = static_cast<double>(s.f_blocks) * static_cast<double>(s.f_frsize) / 1073741824.0;
    d.freeGb = static_cast<double>(s.f_bavail) * static_cast<double>(s.f_frsize) / 1073741824.0;
    return d;
}
#endif

// ==================================================================================================================
// Les touches
// ==================================================================================================================

Key key(const std::string& name)
{
    const std::string text = trim(name);
    if (text.empty()) throw Failure("aucune touche : le nom est vide");
    const std::vector<char32_t> chars = codePoints(text);
    Key k;
    if (chars.size() == 1) {
        const char32_t c = chars[0];
        if ((c >= U'a' && c <= U'z') || (c >= U'A' && c <= U'Z') || (c >= U'0' && c <= U'9')) {
            k.vk = static_cast<int>(c >= U'a' ? c - U'a' + U'A' : c);
            return k;
        }
        // Un caractère seul : la touche qui le donne, dans la disposition du clavier en cours.
#if defined(_WIN32)
        return characterKey(c, text);
#else
        throw Unsupported("la touche « " + text + " » se cherche dans la disposition du clavier, sous Windows seulement");
#endif
    }
    const std::string folded = foldName(text);
    if (const int f = trailingNumber(folded, "f"); f >= 1 && f <= 24) {
        k.vk = 0x70 + f - 1;
        return k;
    }
    for (const char* pad : {"pave ", "pave num ", "num ", "numpad ", "numpad"}) {
        if (const int d = trailingNumber(folded, pad); d >= 0 && d <= 9) {
            k.vk = 0x60 + d;
            return k;
        }
    }
    for (const KeyDef& d : kKeys) {
        if (aliasOf(d, folded) || foldName(d.name) == folded) {
            k.vk = d.vk;
            k.extended = d.extended;
            return k;
        }
    }
    unknownKey(text);
}

std::string keyName(int vk)
{
    if ((vk >= 'A' && vk <= 'Z') || (vk >= '0' && vk <= '9')) return std::string(1, static_cast<char>(vk));
    if (vk >= 0x70 && vk <= 0x87) return "F" + std::to_string(vk - 0x70 + 1);
    if (vk >= 0x60 && vk <= 0x69) return "Pavé " + std::to_string(vk - 0x60);
    for (const KeyDef& d : kKeys)
        if (d.vk == vk) return d.name;
#if defined(_WIN32)
    if (const char32_t c = keyCharacter(vk); c > U' ') return utf8(lowerLetter(c));
#endif
    char code[16];
    std::snprintf(code, sizeof code, "Touche 0x%02X", static_cast<unsigned>(vk & 0xFF));
    return code;
}

std::vector<Key> combo(const std::string& text)
{
    std::vector<std::string> parts;
    std::size_t at = 0;
    for (;;) {
        const std::size_t plus = text.find('+', at);
        parts.push_back(text.substr(at, plus == std::string::npos ? std::string::npos : plus - at));
        if (plus == std::string::npos) break;
        at = plus + 1;
    }
    // « Ctrl++ », « Pavé + », « Ctrl+Pavé + » : un « + » final appartient à la dernière touche.
    if (parts.size() >= 2 && trim(parts.back()).empty()) {
        parts.pop_back();
        parts.back() += "+";
    }
    std::vector<Key> keys;
    for (const std::string& part : parts) {
        if (trim(part).empty()) throw Failure("raccourci incomplet : « " + trim(text) + " » (« Ctrl+S », « Alt+F4 », « Entrée »)");
        keys.push_back(key(part));
    }
    // Un caractère qui demande Maj, ou AltGr (Ctrl et Alt), dans la disposition en cours : elles s'enfoncent d'abord.
    const Key last = keys.back();
    std::vector<Key> needed;
    for (const auto& [bit, vk] : {std::pair<int, int>{1, 0x10}, {2, 0x11}, {4, 0x12}}) {
        if ((last.shifts & bit) == 0) continue;
        const bool there = std::any_of(keys.begin(), keys.end() - 1, [wanted = vk](const Key& k) { return k.vk == wanted; });
        Key modifier;
        modifier.vk = vk;
        if (!there) needed.push_back(modifier);
    }
    keys.insert(keys.end() - 1, needed.begin(), needed.end());
    return keys;
}

#if defined(_WIN32)
bool keyDown(const std::string& name) { return pressed(key(name).vk); }

std::vector<std::string> keysDown()
{
    std::vector<std::string> names;
    for (int vk = 0x08; vk <= 0xFE; ++vk) {
        if (vk >= 0xA0 && vk <= 0xA5) continue;   // Maj, Ctrl et Alt se disent une fois, sans leur côté
        if (pressed(vk)) names.push_back(keyName(vk));
    }
    return names;
}

Mouse mouse()
{
    dpiAware();
    Mouse m;
    POINT p{};
    if (GetCursorPos(&p)) {
        m.x = static_cast<int32_t>(p.x);
        m.y = static_cast<int32_t>(p.y);
    }
    // GetAsyncKeyState voit les boutons tels qu'ils sont ; un gaucher les a permutés.
    const bool swapped = GetSystemMetrics(SM_SWAPBUTTON) != 0;
    const bool first = pressed(0x01), second = pressed(0x02);
    m.left = swapped ? second : first;
    m.right = swapped ? first : second;
    m.middle = pressed(0x04);
    return m;
}

Screen screen()
{
    dpiAware();
    Screen s;
    s.width = static_cast<int32_t>(GetSystemMetrics(SM_CXSCREEN));
    s.height = static_cast<int32_t>(GetSystemMetrics(SM_CYSCREEN));
    s.count = static_cast<int32_t>(GetSystemMetrics(SM_CMONITORS));
    using Dpi = UINT(WINAPI*)();
    const auto dpi = symbol<Dpi>(GetModuleHandleW(L"user32.dll"), "GetDpiForSystem");
    if (const UINT d = dpi ? dpi() : 0) s.scalePercent = static_cast<int32_t>((d * 100 + 48) / 96);
    return s;
}
#else
bool keyDown(const std::string& name)
{
    key(name);   // un nom inconnu se dit d'abord
    windowsOnly("le clavier ne se lit que sous Windows");
}
std::vector<std::string> keysDown() { windowsOnly("le clavier ne se lit que sous Windows"); }
Mouse mouse() { windowsOnly("la souris ne se lit que sous Windows"); }
Screen screen() { windowsOnly("l'écran ne se lit que sous Windows"); }
#endif

// ==================================================================================================================
// Les fenêtres
// ==================================================================================================================

Field fieldOf(const std::string& id) { return id == "program" ? Field::Program : id == "class" ? Field::Class : Field::Title; }

Match matchOf(const std::string& id) { return id == "exact" ? Match::Exact : id == "start" ? Match::Start : Match::Contains; }

Show showOf(const std::string& choice)
{
    if (choice == "Agrandir") return Show::Maximize;
    if (choice == "Taille normale") return Show::Restore;
    if (choice == "Cacher") return Show::Hide;
    if (choice == "Montrer") return Show::Show;
    return Show::Minimize;
}

bool matches(const std::string& candidate, const std::string& text, Match how)
{
    const std::string c = lower(candidate), t = lower(text);
    switch (how) {
        case Match::Exact: return c == t;
        case Match::Start: return c.compare(0, t.size(), t) == 0;
        case Match::Contains: break;
    }
    return t.empty() || c.find(t) != std::string::npos;
}

#if defined(_WIN32)
std::vector<Handle> windows(bool hidden)
{
    dpiAware();
    Enumeration e;
    e.hidden = hidden;
    EnumWindows(collect, reinterpret_cast<LPARAM>(&e));
    return e.found;
}

Handle findWindow(const std::string& text, Field field, Match how, int32_t rank, bool hidden)
{
    if (rank < 0) return 0;
    for (const Handle h : windows(hidden)) {
        const std::string candidate = field == Field::Program ? programOf(hwnd(h)) : field == Field::Class ? classOf(hwnd(h)) : titleOf(hwnd(h));
        if (matches(candidate, text, how) && rank-- == 0) return h;
    }
    return 0;
}

Handle foregroundWindow() { return handleOf(GetForegroundWindow()); }

bool windowExists(Handle h) { return h != 0 && IsWindow(hwnd(h)); }

WindowInfo windowInfo(Handle id)
{
    dpiAware();
    WindowInfo w;
    const HWND h = hwnd(id);
    if (!h || !IsWindow(h)) return w;
    w.exists = true;
    w.title = titleOf(h);
    w.program = programOf(h);
    w.kind = classOf(h);
    RECT r{};
    if (GetWindowRect(h, &r)) {
        w.x = static_cast<int32_t>(r.left);
        w.y = static_cast<int32_t>(r.top);
        w.width = static_cast<int32_t>(r.right - r.left);
        w.height = static_cast<int32_t>(r.bottom - r.top);
    }
    w.visible = IsWindowVisible(h) != 0;
    w.minimized = IsIconic(h) != 0;
    w.maximized = IsZoomed(h) != 0;
    w.active = GetForegroundWindow() == h;
    return w;
}

void moveWindow(Handle id, int32_t x, int32_t y)
{
    dpiAware();
    const HWND h = live(id);
    normal(h);
    SetWindowPos(h, nullptr, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS);
    settle([h, x, y] {
        RECT r{};
        return !IsWindow(h) || (GetWindowRect(h, &r) && r.left == x && r.top == y);
    });
}

void resizeWindow(Handle id, int32_t width, int32_t height)
{
    if (width <= 0 || height <= 0)
        throw Failure("taille impossible : " + std::to_string(width) + " × " + std::to_string(height) + " pixels (plus de 0 dans les deux sens)");
    dpiAware();
    const HWND h = live(id);
    normal(h);
    SetWindowPos(h, nullptr, 0, 0, width, height, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS);
    settle([h, width, height] {
        RECT r{};
        return !IsWindow(h) || (GetWindowRect(h, &r) && r.right - r.left == width && r.bottom - r.top == height);
    });
}

void showWindow(Handle id, Show how)
{
    const HWND h = live(id);
    switch (how) {
        case Show::Minimize:
            ShowWindowAsync(h, SW_MINIMIZE);
            settle([h] { return !IsWindow(h) || IsIconic(h); });
            break;
        case Show::Maximize:
            ShowWindowAsync(h, SW_MAXIMIZE);
            settle([h] { return !IsWindow(h) || IsZoomed(h); });
            break;
        case Show::Hide:
            ShowWindowAsync(h, SW_HIDE);
            settle([h] { return !IsWindow(h) || !IsWindowVisible(h); });
            break;
        case Show::Show:
            ShowWindowAsync(h, SW_SHOW);
            settle([h] { return !IsWindow(h) || IsWindowVisible(h); });
            break;
        case Show::Restore:
            ShowWindowAsync(h, IsWindowVisible(h) ? SW_RESTORE : SW_SHOWNORMAL);
            settle([h] { return !IsWindow(h) || (IsWindowVisible(h) && !IsIconic(h) && !IsZoomed(h)); });
            break;
    }
}

bool bringToFront(Handle id)
{
    const HWND h = live(id);
    if (IsIconic(h)) {
        ShowWindowAsync(h, SW_RESTORE);
        settle([h] { return !IsWindow(h) || !IsIconic(h); });
    }
    const auto front = [h] { return settle([h] { return GetForegroundWindow() == h; }, 300); };
    if (GetForegroundWindow() == h) return true;
    SetForegroundWindow(h);
    if (front()) return true;
    // Windows ne laisse prendre le premier plan qu'au programme qui a reçu la dernière saisie : une touche Alt
    // simulée en fait ce programme-là.
    tapAlt();
    SetForegroundWindow(h);
    if (front()) return true;
    // Dernier recours : partager un instant la file de saisie de la fenêtre au premier plan.
    const HWND current = GetForegroundWindow();
    const DWORD mine = GetCurrentThreadId();
    const DWORD theirs = current ? GetWindowThreadProcessId(current, nullptr) : 0;
    const bool attached = theirs != 0 && theirs != mine && AttachThreadInput(mine, theirs, TRUE);
    BringWindowToTop(h);
    SetForegroundWindow(h);
    if (attached) AttachThreadInput(mine, theirs, FALSE);
    return front();
}

void renameWindow(Handle id, const std::string& title)
{
    const HWND h = live(id);
    const int n = MultiByteToWideChar(CP_UTF8, 0, title.data(), static_cast<int>(title.size()), nullptr, 0);
    std::wstring w(static_cast<std::size_t>(n > 0 ? n : 0), L'\0');
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, title.data(), static_cast<int>(title.size()), &w[0], n);
    // WM_SETTEXT, que Windows porte jusqu'à l'autre programme ; une seconde au plus s'il ne répond plus.
    DWORD_PTR result = 0;
    if (!SendMessageTimeoutW(h, WM_SETTEXT, 0, reinterpret_cast<LPARAM>(w.c_str()), SMTO_ABORTIFHUNG, 1000, &result))
        throw Failure("la fenêtre n'a pas pris son nouveau titre : son programme ne répond pas");
}

void closeWindow(Handle id)
{
    const HWND h = hwnd(id);
    if (h && IsWindow(h)) PostMessageW(h, WM_CLOSE, 0, 0);   // déjà fermée : rien à faire
}
#else
std::vector<Handle> windows(bool) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
Handle findWindow(const std::string&, Field, Match, int32_t, bool) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
Handle foregroundWindow() { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
bool windowExists(Handle) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
WindowInfo windowInfo(Handle) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
void moveWindow(Handle, int32_t, int32_t) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
void resizeWindow(Handle, int32_t, int32_t) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
void showWindow(Handle, Show) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
bool bringToFront(Handle) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
void renameWindow(Handle, const std::string&) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
void closeWindow(Handle) { windowsOnly("les fenêtres ne se gèrent que sous Windows"); }
#endif

// ==================================================================================================================
// La simulation
// ==================================================================================================================

Press pressOf(const std::string& choice) { return choice == "Enfoncer" ? Press::Down : choice == "Relâcher" ? Press::Up : Press::Tap; }

void clickOf(const std::string& choice, Button& button, Click& how)
{
    button = Button::Left;
    how = Click::Single;
    if (choice == "Double-clic") how = Click::Double;
    else if (choice == "Clic droit") button = Button::Right;
    else if (choice == "Clic du milieu") button = Button::Middle;
    else if (choice == "Enfoncer le gauche") how = Click::Down;
    else if (choice == "Relâcher le gauche") how = Click::Up;
    else if (choice == "Enfoncer le droit") button = Button::Right, how = Click::Down;
    else if (choice == "Relâcher le droit") button = Button::Right, how = Click::Up;
}

#if defined(_WIN32)
void typeText(const std::string& text)
{
    std::vector<INPUT> inputs;
    const auto tap = [&inputs](int vk) {
        Key k;
        k.vk = vk;
        inputs.push_back(keyInput(k, false));
        inputs.push_back(keyInput(k, true));
    };
    const std::vector<char32_t> chars = codePoints(text);
    for (std::size_t i = 0; i < chars.size(); ++i) {
        const char32_t c = chars[i];
        if (c == U'\r') {
            if (i + 1 < chars.size() && chars[i + 1] == U'\n') continue;   // CR LF : une seule touche Entrée
            tap(0x0D);
        } else if (c == U'\n') {
            tap(0x0D);
        } else if (c == U'\t') {
            tap(0x09);
        } else if (c > 0xFFFF) {   // hors du plan de base : ses deux moitiés UTF-16, l'une après l'autre
            const char32_t v = c - 0x10000;
            for (const char16_t unit : {static_cast<char16_t>(0xD800 + (v >> 10)), static_cast<char16_t>(0xDC00 + (v & 0x3FF))}) {
                inputs.push_back(unicodeInput(unit, false));
                inputs.push_back(unicodeInput(unit, true));
            }
        } else {
            inputs.push_back(unicodeInput(static_cast<char16_t>(c), false));
            inputs.push_back(unicodeInput(static_cast<char16_t>(c), true));
        }
    }
    send(inputs);
}

void pressKeys(const std::string& text, Press how)
{
    const std::vector<Key> keys = combo(text);
    std::vector<INPUT> inputs;
    if (how != Press::Up)
        for (const Key& k : keys) inputs.push_back(keyInput(k, false));
    if (how != Press::Down)
        for (auto k = keys.rbegin(); k != keys.rend(); ++k) inputs.push_back(keyInput(*k, true));
    send(inputs);
}

void moveMouse(int32_t x, int32_t y)
{
    dpiAware();
    if (!SetCursorPos(x, y)) throw Failure("Windows a refusé de déplacer la souris : le bureau est verrouillé, ou une autre session l'occupe");
}

void click(Button button, Click how)
{
    // « Gauche » est le bouton principal : celui de droite pour un gaucher qui les a permutés.
    const bool swapped = GetSystemMetrics(SM_SWAPBUTTON) != 0;
    if (swapped && button != Button::Middle) button = button == Button::Left ? Button::Right : Button::Left;
    const DWORD down = button == Button::Left ? MOUSEEVENTF_LEFTDOWN : button == Button::Right ? MOUSEEVENTF_RIGHTDOWN : MOUSEEVENTF_MIDDLEDOWN;
    const DWORD up = button == Button::Left ? MOUSEEVENTF_LEFTUP : button == Button::Right ? MOUSEEVENTF_RIGHTUP : MOUSEEVENTF_MIDDLEUP;
    std::vector<INPUT> inputs;
    const int clicks = how == Click::Double ? 2 : 1;
    for (int i = 0; i < clicks; ++i) {
        if (how != Click::Up) inputs.push_back(mouseInput(down, 0));
        if (how != Click::Down) inputs.push_back(mouseInput(up, 0));
    }
    send(inputs);
}

void wheel(int32_t notches)
{
    notches = (std::max)(-10000, (std::min)(10000, notches));
    if (notches == 0) return;
    std::vector<INPUT> inputs{mouseInput(MOUSEEVENTF_WHEEL, static_cast<DWORD>(static_cast<LONG>(notches) * WHEEL_DELTA))};
    send(inputs);
}
#else
void typeText(const std::string&) { windowsOnly("le clavier et la souris ne se simulent que sous Windows"); }
void pressKeys(const std::string& text, Press)
{
    combo(text);   // un nom inconnu se dit d'abord
    windowsOnly("le clavier et la souris ne se simulent que sous Windows");
}
void moveMouse(int32_t, int32_t) { windowsOnly("le clavier et la souris ne se simulent que sous Windows"); }
void click(Button, Click) { windowsOnly("le clavier et la souris ne se simulent que sous Windows"); }
void wheel(int32_t) { windowsOnly("le clavier et la souris ne se simulent que sous Windows"); }
#endif

}  // namespace fl::sys
