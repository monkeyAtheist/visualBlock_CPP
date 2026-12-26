// banc_systeme_windows.cpp — la branche Windows de system_transport.cpp (la famille Système, 0.48), exécutée sous
// Linux contre un faux Windows : un bureau de fenêtres, un clavier et une souris, le premier plan et ses refus, le
// registre, la mémoire, la batterie, les disques. Les doublures reproduisent le comportement documenté des fonctions
// de Windows : SetWindowPos et ShowWindowAsync agissent un peu plus tard, SetForegroundWindow refuse au programme
// qui n'a pas reçu la dernière saisie, GetUserNameW compte le zéro final et GetComputerNameExW non, un programme lancé
// en administrateur ne se laisse pas ouvrir, une fenêtre gelée ne répond plus…
//
// fl_system.h se lit ensuite tel quel, sans _WIN32 (il ne parle qu'à system_transport.h ; le runtime garde ses
// fonctions POSIX pour attendre) : les attentes d'une touche, d'une fenêtre, de sa fermeture, et les erreurs −13.
//
// Le faux Windows surveille aussi la discipline de qui l'appelle : un processus ouvert jamais refermé, une file de
// saisie partagée et jamais rendue, une bibliothèque chargée sans le chemin du système, une fenêtre déplacée sans
// avoir retrouvé sa taille normale… autant de fautes qu'il compte, et que le banc veut à zéro.
//
//   g++ -std=c++17 -pthread -I resources -I tests/winstub tests/banc_systeme_windows.cpp -o banc && ./banc [partie] [ancien]
//
// « ancien » : un Windows 7, sans les fonctions de Windows 10 que la source cherche à la demande (l'échelle des écrans,
// l'architecture du PC) ; DwmGetWindowAttribute y refuse DWMWA_CLOAKED, que Windows 7 ne connaît pas.
#include <algorithm>
#include <atomic>
#include <cctype>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <complex>
#include <condition_variable>
#include <cstdarg>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <cwchar>
#include <exception>
#include <fstream>
#include <functional>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <stdexcept>
#include <string>
#include <system_error>
#include <thread>
#include <type_traits>
#include <utility>
#include <vector>
#include <sched.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
// Les en-têtes d'abord, puis _WIN32 : la source prend ses branches Windows, que servent les en-têtes factices de
// tests/winstub, et que les doublures ci-dessous exécutent.
#define _WIN32 1
#include "system_transport.cpp"
#undef _WIN32
#include "fl_system.h"

// ====================================================================================================
// Le faux Windows
// ====================================================================================================

namespace faux {

using Clock = std::chrono::steady_clock;

std::mutex g;   // tout l'état du faux Windows
thread_local DWORD t_error = 0;
bool ancien = false;
std::vector<std::string> g_faults;   // les fautes de discipline
std::vector<std::string> g_log;      // ce que le banc veut pouvoir vérifier

void fault(const std::string& what) { g_faults.push_back(what); }   // g tenu

std::vector<std::string> faults()
{
    const std::lock_guard<std::mutex> lock(g);
    return g_faults;
}

struct Fenetre {
    std::wstring title, kind;
    std::wstring path;   // le programme ; vide : lancé en administrateur, il ne se laisse pas ouvrir
    RECT r{100, 100, 900, 700};
    bool visible = true, iconic = false, zoomed = false, cloaked = false, tool = false;
    bool alive = true;
    bool hung = false;       // gelée : elle ne répond plus aux messages, et ce qu'on lui demande « plus tard » n'arrive pas
    int closeAfter = 40;     // WM_CLOSE : fermée après tant de millisecondes ; −1, elle pose une question et reste
    DWORD pid = 100, thread = 200;
};

struct Later {
    HWND h;
    Clock::time_point due;
    std::function<void(Fenetre&)> apply;
};

std::map<HWND, Fenetre> g_windows;
std::vector<HWND> g_z;          // de la plus en avant à la plus en arrière
std::vector<Later> g_later;     // ce que font, un peu plus tard, les fonctions « Async » et WM_CLOSE
HWND g_foreground = nullptr;
int g_lock = 0;                 // SetForegroundWindow : 0 réussit ; 1 après une saisie de ce programme ; 2 en partageant
                                // la file de la fenêtre au premier plan ; 3 jamais
bool g_lastInputMine = false;   // ce programme a reçu la dernière saisie (la sienne, simulée)
bool g_attached = false;
DWORD g_attachedTo = 0;         // le fil dont la file est partagée
int g_attachCalls = 0, g_flashes = 0;
std::vector<INPUT> g_sent;
int g_sendCalls = 0;
bool g_refuseInput = false, g_refuseCursor = false, g_swapped = false;
std::set<int> g_down;           // les touches et les boutons enfoncés, par leur code
POINT g_cursor{640, 360};
int g_dpiContext = 0, g_dpiOld = 0;
std::set<HANDLE> g_processes;   // les processus ouverts
std::map<std::wstring, std::wstring> g_registry;   // « clé|valeur » -> texte
SYSTEM_POWER_STATUS g_power{};
std::vector<std::wstring> g_disks;   // les chemins que GetDiskFreeSpaceExW a lus

const DWORD kMine = 7777;       // le fil du programme

HWND handle(int n) { return reinterpret_cast<HWND>(static_cast<std::uintptr_t>(0x10000 + n * 0x10)); }

// Ce que les fenêtres ont fait depuis qu'on le leur a demandé (g tenu).
void advance()
{
    const auto now = Clock::now();
    for (std::size_t k = 0; k < g_later.size();) {
        if (g_later[k].due > now) {
            ++k;
            continue;
        }
        const Later l = g_later[k];
        g_later.erase(g_later.begin() + static_cast<std::ptrdiff_t>(k));
        const auto w = g_windows.find(l.h);
        if (w != g_windows.end() && w->second.alive) l.apply(w->second);
    }
}

Fenetre* fen(HWND h)   // g tenu ; nullptr pour une fenêtre fermée ou inconnue
{
    advance();
    const auto it = g_windows.find(h);
    return it == g_windows.end() || !it->second.alive ? nullptr : &it->second;
}

void later(HWND h, int ms, std::function<void(Fenetre&)> apply)   // g tenu
{
    const auto w = g_windows.find(h);
    if (w != g_windows.end() && w->second.hung) return;   // gelée : rien n'arrive
    g_later.push_back({h, Clock::now() + std::chrono::milliseconds(ms), std::move(apply)});
}

void close(HWND h)   // g tenu
{
    Fenetre& f = g_windows.at(h);
    f.alive = false;
    g_z.erase(std::remove(g_z.begin(), g_z.end(), h), g_z.end());
    if (g_foreground == h) g_foreground = g_z.empty() ? nullptr : g_z.front();
}

void front(HWND h)   // g tenu
{
    g_z.erase(std::remove(g_z.begin(), g_z.end(), h), g_z.end());
    g_z.insert(g_z.begin(), h);
}

// Un bureau neuf : ces fenêtres, de la plus en avant à la plus en arrière ; la première au premier plan.
void desktop(const std::vector<std::pair<int, Fenetre>>& list)
{
    const std::lock_guard<std::mutex> lock(g);
    g_windows.clear();
    g_z.clear();
    g_later.clear();
    for (const auto& [n, f] : list) {
        g_windows[handle(n)] = f;
        g_z.push_back(handle(n));
    }
    g_foreground = g_z.empty() ? nullptr : g_z.front();
    g_lock = 0;
    g_lastInputMine = false;
    g_attached = false;
    g_attachCalls = g_flashes = 0;
    g_log.clear();
}

// Une fenêtre qui apparaît, au premier plan, comme celle d'un programme qu'on vient de lancer.
void appear(int n, const Fenetre& f)
{
    const std::lock_guard<std::mutex> lock(g);
    g_windows[handle(n)] = f;
    g_z.insert(g_z.begin(), handle(n));
    g_foreground = handle(n);
}

void press(int vk, bool down)
{
    const std::lock_guard<std::mutex> lock(g);
    if (down) g_down.insert(vk);
    else g_down.erase(vk);
}

void input(bool refuse, bool swapped)
{
    const std::lock_guard<std::mutex> lock(g);
    g_sent.clear();
    g_sendCalls = 0;
    g_refuseInput = refuse;
    g_swapped = swapped;
    g_down.clear();
}

std::vector<INPUT> sent()
{
    const std::lock_guard<std::mutex> lock(g);
    return g_sent;
}

int sendCalls()
{
    const std::lock_guard<std::mutex> lock(g);
    return g_sendCalls;
}

std::vector<std::string> log()
{
    const std::lock_guard<std::mutex> lock(g);
    return g_log;
}

void registry(const std::map<std::wstring, std::wstring>& r)
{
    const std::lock_guard<std::mutex> lock(g);
    g_registry = r;
}

// Les fonctions que la source cherche à la demande, par GetProcAddress.
BOOL WINAPI setDpiContext(HANDLE context)
{
    const std::lock_guard<std::mutex> lock(g);
    ++g_dpiContext;
    if (context != reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-4))) fault("SetProcessDpiAwarenessContext : pas PER_MONITOR_AWARE_V2");
    return TRUE;
}

UINT WINAPI dpiForSystem() { return 144; }   // 150 %

BOOL WINAPI wow64Process2(HANDLE process, USHORT* machine, USHORT* native)
{
    if (process != reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-1))) {
        const std::lock_guard<std::mutex> lock(g);
        fault("IsWow64Process2 : pas le processus courant");
    }
    *machine = 0;        // un programme x64 émulé sur ARM64 n'est pas un processus WOW64
    *native = 0xAA64;    // IMAGE_FILE_MACHINE_ARM64
    return TRUE;
}

LONG WINAPI dwmAttribute(HWND h, DWORD attribute, void* value, DWORD size)
{
    const std::lock_guard<std::mutex> lock(g);
    if (attribute != 14 || size != sizeof(DWORD)) fault("DwmGetWindowAttribute : pas DWMWA_CLOAKED");
    if (ancien) return static_cast<LONG>(0x80070057);   // E_INVALIDARG : Windows 7 ne connaît pas DWMWA_CLOAKED
    const Fenetre* f = fen(h);
    *static_cast<DWORD*>(value) = f && f->cloaked ? 2 : 0;   // DWM_CLOAKED_SHELL
    return 0;
}

const HMODULE kUser32 = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x7001));
const HMODULE kDwmapi = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x7002));
const HMODULE kKernel32 = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x7003));

template <class F>
FARPROC proc(F f)
{
    return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(f));
}

std::wstring wide(const std::string& s)   // UTF-8 vers UTF-32 (le wchar_t de Linux)
{
    std::wstring w;
    for (const char32_t c : fl::sys::codePoints(s)) w += static_cast<wchar_t>(c);
    return w;
}

}  // namespace faux

// ---------------------------------------------------------------------------------------------------
// Les doublures, sous les noms et les signatures de Windows
// ---------------------------------------------------------------------------------------------------

DWORD GetLastError() { return faux::t_error; }
void Sleep(DWORD ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
ULONGLONG GetTickCount64() { return 7384500; }   // 2 h 3 min 4,5 s depuis le démarrage

int MultiByteToWideChar(UINT page, DWORD, LPCCH text, int size, LPWSTR out, int room)
{
    if (page != CP_UTF8) {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::fault("MultiByteToWideChar : pas en UTF-8");
    }
    const std::wstring w = faux::wide(std::string(text, static_cast<std::size_t>(size)));
    if (out && room >= static_cast<int>(w.size())) std::copy(w.begin(), w.end(), out);
    return static_cast<int>(w.size());
}

int WideCharToMultiByte(UINT page, DWORD, LPCWSTR w, int size, LPSTR out, int room, LPCCH, LPBOOL)
{
    if (page != CP_UTF8) {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::fault("WideCharToMultiByte : pas en UTF-8");
    }
    std::string s;
    for (int k = 0; k < size; ++k) s += fl::sys::utf8(static_cast<char32_t>(w[k]));
    if (out && room > 0) {
        if (room < static_cast<int>(s.size())) {
            faux::t_error = 122;   // ERROR_INSUFFICIENT_BUFFER
            return 0;
        }
        std::memcpy(out, s.data(), s.size());
    }
    return static_cast<int>(s.size());
}

// --- ce PC ---

BOOL GetComputerNameExW(COMPUTER_NAME_FORMAT format, LPWSTR out, LPDWORD size)
{
    if (format != ComputerNameDnsHostname) {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::fault("GetComputerNameExW : pas le nom DNS de l'hôte");
    }
    const std::wstring name = L"PC-MESURES";
    if (*size <= name.size()) {
        *size = static_cast<DWORD>(name.size() + 1);
        faux::t_error = 234;   // ERROR_MORE_DATA
        return FALSE;
    }
    std::copy(name.begin(), name.end(), out);
    out[name.size()] = L'\0';
    *size = static_cast<DWORD>(name.size());   // sans le zéro final
    return TRUE;
}

BOOL GetUserNameW(LPWSTR out, LPDWORD size)
{
    const std::wstring name = faux::wide("Jérôme");
    if (*size < name.size() + 1) {
        *size = static_cast<DWORD>(name.size() + 1);
        faux::t_error = 122;
        return FALSE;
    }
    std::copy(name.begin(), name.end(), out);
    out[name.size()] = L'\0';
    *size = static_cast<DWORD>(name.size() + 1);   // avec le zéro final
    return TRUE;
}

LSTATUS RegGetValueW(HKEY root, LPCWSTR key, LPCWSTR value, DWORD flags, LPDWORD type, void* data, LPDWORD size)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (root != HKEY_LOCAL_MACHINE) faux::fault("RegGetValueW : pas HKEY_LOCAL_MACHINE");
    if (flags != RRF_RT_REG_SZ) faux::fault("RegGetValueW : pas RRF_RT_REG_SZ");
    if (type) *type = 1;
    const auto it = faux::g_registry.find(std::wstring(key) + L"|" + value);
    if (it == faux::g_registry.end()) return ERROR_FILE_NOT_FOUND;
    const DWORD bytes = static_cast<DWORD>((it->second.size() + 1) * sizeof(wchar_t));
    if (!data || *size < bytes) {
        *size = bytes;
        return data ? 234 : ERROR_SUCCESS;   // ERROR_MORE_DATA
    }
    std::copy(it->second.begin(), it->second.end(), static_cast<wchar_t*>(data));
    static_cast<wchar_t*>(data)[it->second.size()] = L'\0';
    *size = bytes;
    return ERROR_SUCCESS;
}

BOOL GlobalMemoryStatusEx(MEMORYSTATUSEX* s)
{
    if (s->dwLength != sizeof(MEMORYSTATUSEX)) {
        faux::t_error = 87;   // ERROR_INVALID_PARAMETER : dwLength doit être rempli
        return FALSE;
    }
    s->dwMemoryLoad = 62;
    s->ullTotalPhys = 16ull << 30;
    s->ullAvailPhys = 6ull << 30;
    return TRUE;
}

void GetNativeSystemInfo(SYSTEM_INFO* info)
{
    *info = SYSTEM_INFO{};
    info->wProcessorArchitecture = 9;   // PROCESSOR_ARCHITECTURE_AMD64 : ce que voit un programme x64 émulé
    info->dwNumberOfProcessors = 8;
}

HANDLE GetCurrentProcess() { return reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-1)); }

BOOL GetSystemPowerStatus(SYSTEM_POWER_STATUS* s)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    *s = faux::g_power;
    return TRUE;
}

BOOL GetDiskFreeSpaceExW(LPCWSTR path, PULARGE_INTEGER available, PULARGE_INTEGER total, PULARGE_INTEGER free)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const std::wstring p = path;
    faux::g_disks.push_back(p);
    if (p != L"C:\\" && p != L"." && p != faux::wide("D:\\Mesures é")) {
        faux::t_error = p == L"E:\\" ? 21 : p == L"F:\\" ? ERROR_ACCESS_DENIED : p == L"G:\\" ? 1117 : ERROR_PATH_NOT_FOUND;
        return FALSE;
    }
    available->QuadPart = 100ull << 30;
    total->QuadPart = 512ull << 30;
    free->QuadPart = 120ull << 30;   // plus que ce que ce programme peut écrire : des quotas
    return TRUE;
}

// --- les bibliothèques ---

HMODULE GetModuleHandleW(LPCWSTR name)
{
    const std::wstring n = name;
    if (n == L"user32.dll") return faux::kUser32;
    if (n == L"kernel32.dll") return faux::kKernel32;
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::fault("GetModuleHandleW : bibliothèque inattendue");
    return nullptr;
}

UINT GetSystemDirectoryW(LPWSTR out, UINT room)
{
    const std::wstring dir = L"C:\\Windows\\system32";
    if (room <= dir.size()) return static_cast<UINT>(dir.size() + 1);
    std::copy(dir.begin(), dir.end(), out);
    out[dir.size()] = L'\0';
    return static_cast<UINT>(dir.size());
}

HMODULE LoadLibraryW(LPCWSTR path)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (std::wstring(path) == L"C:\\Windows\\system32\\dwmapi.dll") return faux::kDwmapi;
    faux::fault("LoadLibraryW sans le chemin entier du dossier système");
    return nullptr;
}

FARPROC GetProcAddress(HMODULE module, LPCSTR name)
{
    const std::string n = name;
    if (module == faux::kDwmapi && n == "DwmGetWindowAttribute") return faux::proc(&faux::dwmAttribute);
    if (faux::ancien) return nullptr;   // Windows 7 : ni l'échelle par écran, ni IsWow64Process2
    if (module == faux::kUser32 && n == "SetProcessDpiAwarenessContext") return faux::proc(&faux::setDpiContext);
    if (module == faux::kUser32 && n == "GetDpiForSystem") return faux::proc(&faux::dpiForSystem);
    if (module == faux::kKernel32 && n == "IsWow64Process2") return faux::proc(&faux::wow64Process2);
    return nullptr;
}

BOOL SetProcessDPIAware()
{
    const std::lock_guard<std::mutex> lock(faux::g);
    ++faux::g_dpiOld;
    return TRUE;
}

// --- l'écran, le clavier, la souris ---

int GetSystemMetrics(int index)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    switch (index) {
        case SM_CXSCREEN: return 2560;
        case SM_CYSCREEN: return 1440;
        case SM_CMONITORS: return 2;
        case SM_SWAPBUTTON: return faux::g_swapped ? 1 : 0;
        default: faux::fault("GetSystemMetrics : index inattendu " + std::to_string(index)); return 0;
    }
}

BOOL GetCursorPos(LPPOINT p)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    *p = faux::g_cursor;
    return TRUE;
}

BOOL SetCursorPos(int x, int y)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (faux::g_refuseCursor) {
        faux::t_error = 5;
        return FALSE;
    }
    faux::g_cursor = POINT{x, y};
    return TRUE;
}

SHORT GetAsyncKeyState(int vk)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    return faux::g_down.count(vk) ? static_cast<SHORT>(-32768) : static_cast<SHORT>(0);   // le bit de poids fort
}

// Un clavier français (AZERTY) : la touche de chaque caractère, et ce qu'il faut tenir avec (1 Maj, 2 Ctrl, 4 Alt).
SHORT VkKeyScanW(WCHAR c)
{
    switch (static_cast<char32_t>(c)) {
        case U',': return 0x00BC;
        case U'?': return 0x01BC;
        case U';': return 0x00BE;
        case U'.': return 0x01BE;
        case U'=': return 0x00BB;
        case U'+': return 0x01BB;
        case U'*': return 0x00DC;
        case U'!': return 0x00DF;
        case U'é': return 0x0032;
        case U'@': return 0x0630;   // AltGr + à
        case U'€': return 0x0645;   // AltGr + E
        default: return -1;
    }
}

UINT MapVirtualKeyW(UINT code, UINT type)
{
    if (type == MAPVK_VK_TO_VSC) {
        switch (code) {
            case 0x0D: return 0x1C;
            case 0x1B: return 0x01;
            case 0x10: return 0x2A;
            case 0x11: return 0x1D;
            case 0x12: return 0x38;
            case 0x26: return 0x48;
            case 0x41: return 0x10;   // la touche A d'un AZERTY est à la place du Q d'un QWERTY
            case 0x53: return 0x1F;
            case 0x73: return 0x3E;
            case 0xBC: return 0x32;
            default: return 0;
        }
    }
    if (type == MAPVK_VK_TO_CHAR) {
        switch (code) {
            case 0xBC: return U',';
            case 0xBE: return U';';
            case 0xC0: return U'Ù';
            case 0xDD: return 0x80000000u | U'^';   // une touche morte : le bit de poids fort
            default: return 0;
        }
    }
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::fault("MapVirtualKeyW : conversion inattendue");
    return 0;
}

UINT SendInput(UINT n, LPINPUT inputs, int size)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    ++faux::g_sendCalls;
    if (size != static_cast<int>(sizeof(INPUT))) faux::fault("SendInput : la taille d'un INPUT");
    if (faux::g_refuseInput) {
        faux::t_error = 5;   // ERROR_ACCESS_DENIED : l'UIPI bloque la saisie, ou le bureau est verrouillé
        return 0;
    }
    for (UINT k = 0; k < n; ++k) {
        const INPUT& in = inputs[k];
        faux::g_sent.push_back(in);
        if (in.type == INPUT_KEYBOARD && (in.ki.dwFlags & KEYEVENTF_UNICODE) == 0) {
            if (in.ki.dwFlags & KEYEVENTF_KEYUP) faux::g_down.erase(in.ki.wVk);
            else faux::g_down.insert(in.ki.wVk);
        } else if (in.type == INPUT_MOUSE) {
            const DWORD f = in.mi.dwFlags;
            if (f & MOUSEEVENTF_LEFTDOWN) faux::g_down.insert(0x01);
            if (f & MOUSEEVENTF_LEFTUP) faux::g_down.erase(0x01);
            if (f & MOUSEEVENTF_RIGHTDOWN) faux::g_down.insert(0x02);
            if (f & MOUSEEVENTF_RIGHTUP) faux::g_down.erase(0x02);
            if (f & MOUSEEVENTF_MIDDLEDOWN) faux::g_down.insert(0x04);
            if (f & MOUSEEVENTF_MIDDLEUP) faux::g_down.erase(0x04);
        }
    }
    faux::g_lastInputMine = true;
    return n;
}

// --- les fenêtres ---

BOOL EnumWindows(WNDENUMPROC proc, LPARAM data)
{
    std::vector<HWND> z;
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::advance();
        z = faux::g_z;
    }
    for (const HWND h : z)   // sans tenir g : la fonction rappelée interroge les fenêtres
        if (!proc(h, data)) break;
    return TRUE;
}

int GetWindowTextLengthW(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    return f ? static_cast<int>(f->title.size()) : 0;
}

static int copyText(const std::wstring& text, LPWSTR out, int room)
{
    if (room <= 0) return 0;
    const int n = std::min(static_cast<int>(text.size()), room - 1);
    std::copy(text.begin(), text.begin() + n, out);
    out[n] = L'\0';
    return n;
}

int GetWindowTextW(HWND h, LPWSTR out, int room)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    return f ? copyText(f->title, out, room) : 0;
}

int GetClassNameW(HWND h, LPWSTR out, int room)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    if (!f) faux::t_error = 1400;   // ERROR_INVALID_WINDOW_HANDLE
    return f ? copyText(f->kind, out, room) : 0;
}

BOOL IsWindow(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    return faux::fen(h) != nullptr;
}

BOOL IsWindowVisible(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    return f && f->visible;
}

BOOL IsIconic(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    return f && f->iconic;
}

BOOL IsZoomed(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    return f && f->zoomed;
}

LONG GetWindowLongW(HWND h, int index)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (index != GWL_EXSTYLE) faux::fault("GetWindowLongW : pas GWL_EXSTYLE");
    const faux::Fenetre* f = faux::fen(h);
    return f && f->tool ? WS_EX_TOOLWINDOW : 0;
}

HWND GetForegroundWindow()
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::advance();
    return faux::g_foreground;
}

BOOL SetForegroundWindow(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::g_log.push_back("SetForegroundWindow");
    if (!faux::fen(h)) return FALSE;
    const bool allowed = faux::g_lock == 0 || (faux::g_lock == 1 && faux::g_lastInputMine) || (faux::g_lock == 2 && faux::g_attached);
    if (!allowed) {
        ++faux::g_flashes;   // Windows fait clignoter son bouton dans la barre des tâches
        return FALSE;
    }
    faux::g_foreground = h;
    faux::front(h);
    return TRUE;
}

BOOL BringWindowToTop(HWND h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::g_log.push_back("BringWindowToTop");
    if (!faux::fen(h)) return FALSE;
    faux::front(h);
    return TRUE;
}

BOOL AttachThreadInput(DWORD mine, DWORD theirs, BOOL attach)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    ++faux::g_attachCalls;
    faux::g_log.push_back(attach ? "AttachThreadInput" : "DetachThreadInput");
    if (mine != faux::kMine) faux::fault("AttachThreadInput : pas le fil du programme");
    if ((attach != 0) == faux::g_attached) faux::fault(attach ? "AttachThreadInput : deux fois" : "AttachThreadInput : rendue sans avoir été prise");
    if (attach) {
        const faux::Fenetre* f = faux::fen(faux::g_foreground);
        if (!f || theirs != f->thread) faux::fault("AttachThreadInput : pas le fil de la fenêtre au premier plan");
        faux::g_attachedTo = theirs;
    } else if (theirs != faux::g_attachedTo) {
        faux::fault("AttachThreadInput : rend la file d'un autre fil");
    }
    faux::g_attached = attach != 0;
    return TRUE;
}

DWORD GetCurrentThreadId() { return faux::kMine; }

DWORD GetWindowThreadProcessId(HWND h, LPDWORD pid)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    if (pid) *pid = f ? f->pid : 0;
    return f ? f->thread : 0;
}

HANDLE OpenProcess(DWORD access, BOOL inherit, DWORD pid)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (access != PROCESS_QUERY_LIMITED_INFORMATION) faux::fault("OpenProcess : plus de droits qu'il n'en faut");
    if (inherit) faux::fault("OpenProcess : handle héritable");
    for (const auto& [h, f] : faux::g_windows) {
        if (f.pid != pid || !f.alive) continue;
        if (f.path.empty()) break;   // un programme lancé en administrateur
        const HANDLE p = reinterpret_cast<HANDLE>(static_cast<std::uintptr_t>(0x50000 + pid));
        if (!faux::g_processes.insert(p).second) faux::fault("OpenProcess : un processus ouvert deux fois sans être refermé");
        return p;
    }
    faux::t_error = ERROR_ACCESS_DENIED;
    return nullptr;
}

BOOL QueryFullProcessImageNameW(HANDLE process, DWORD flags, LPWSTR out, PDWORD size)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (!faux::g_processes.count(process)) faux::fault("QueryFullProcessImageNameW : processus non ouvert");
    if (flags != 0) faux::fault("QueryFullProcessImageNameW : chemin natif demandé");
    const DWORD pid = static_cast<DWORD>(reinterpret_cast<std::uintptr_t>(process) - 0x50000);
    for (const auto& [h, f] : faux::g_windows) {
        if (f.pid != pid) continue;
        if (*size <= f.path.size()) {
            faux::t_error = 122;
            return FALSE;
        }
        std::copy(f.path.begin(), f.path.end(), out);
        out[f.path.size()] = L'\0';
        *size = static_cast<DWORD>(f.path.size());
        return TRUE;
    }
    return FALSE;
}

BOOL CloseHandle(HANDLE h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (faux::g_processes.erase(h) == 0) faux::fault("CloseHandle : handle inconnu");
    return TRUE;
}

BOOL GetWindowRect(HWND h, LPRECT r)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const faux::Fenetre* f = faux::fen(h);
    if (!f) {
        faux::t_error = 1400;
        return FALSE;
    }
    *r = f->r;
    return TRUE;
}

BOOL SetWindowPos(HWND h, HWND after, int x, int y, int cx, int cy, UINT flags)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::Fenetre* f = faux::fen(h);
    if (!f) {
        faux::t_error = 1400;
        return FALSE;
    }
    if (after != nullptr) faux::fault("SetWindowPos : change l'ordre des fenêtres");
    const UINT need = SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS;
    if ((flags & need) != need) faux::fault("SetWindowPos : il manque NOZORDER, NOACTIVATE ou ASYNCWINDOWPOS");
    if (f->iconic || f->zoomed) faux::fault("SetWindowPos sur une fenêtre réduite ou agrandie");
    faux::g_log.push_back("SetWindowPos " + std::to_string(x) + " " + std::to_string(y) + " " + std::to_string(cx) + " " + std::to_string(cy) +
                          ((flags & SWP_NOMOVE) ? " sans déplacer" : "") + ((flags & SWP_NOSIZE) ? " sans redimensionner" : ""));
    faux::later(h, 30, [=](faux::Fenetre& w) {
        if (!(flags & SWP_NOMOVE)) {
            const LONG width = w.r.right - w.r.left, height = w.r.bottom - w.r.top;
            w.r = RECT{x, y, x + width, y + height};
        }
        if (!(flags & SWP_NOSIZE)) {
            w.r.right = w.r.left + cx;
            w.r.bottom = w.r.top + cy;
        }
    });
    return TRUE;
}

BOOL ShowWindowAsync(HWND h, int command)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (!faux::fen(h)) return FALSE;
    faux::g_log.push_back("ShowWindowAsync " + std::to_string(command));
    faux::later(h, 30, [command](faux::Fenetre& w) {
        switch (command) {
            case SW_HIDE: w.visible = false; break;
            case SW_SHOW: w.visible = true; break;
            case SW_MINIMIZE: w.iconic = true, w.zoomed = false; break;
            case SW_MAXIMIZE: w.zoomed = true, w.iconic = false, w.visible = true; break;
            case SW_RESTORE:
            case SW_SHOWNORMAL: w.iconic = false, w.zoomed = false, w.visible = true; break;
            default: break;
        }
    });
    return TRUE;
}

BOOL PostMessageW(HWND h, UINT message, WPARAM, LPARAM)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::Fenetre* f = faux::fen(h);
    if (!f) {
        faux::t_error = 1400;
        return FALSE;
    }
    if (message != WM_CLOSE) faux::fault("PostMessageW : pas WM_CLOSE");
    faux::g_log.push_back("WM_CLOSE");
    if (f->closeAfter >= 0) faux::later(h, f->closeAfter, [h](faux::Fenetre&) { faux::close(h); });
    return TRUE;
}

LRESULT SendMessageTimeoutW(HWND h, UINT message, WPARAM, LPARAM text, UINT flags, UINT timeout, PDWORD_PTR result)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::Fenetre* f = faux::fen(h);
    if (!f) {
        faux::t_error = 1400;
        return 0;
    }
    if (message != WM_SETTEXT) faux::fault("SendMessageTimeoutW : pas WM_SETTEXT");
    if (!(flags & SMTO_ABORTIFHUNG) || timeout == 0 || timeout > 5000) faux::fault("SendMessageTimeoutW : sans garde contre une fenêtre gelée");
    if (f->hung) {
        faux::t_error = 1460;   // ERROR_TIMEOUT
        return 0;
    }
    f->title = reinterpret_cast<const wchar_t*>(text);
    if (result) *result = TRUE;
    return TRUE;
}

// ====================================================================================================
// Le banc
// ====================================================================================================

static std::atomic<int> g_checks{0};
#define VERIFIE(c)                                                                                \
    do {                                                                                          \
        ++g_checks;                                                                               \
        if (!(c)) {                                                                               \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);                                  \
            for (const std::string& f_ : faux::faults()) std::printf("  faute : %s\n", f_.c_str()); \
            std::fflush(stdout);                                                                  \
            std::_Exit(1);                                                                        \
        }                                                                                         \
    } while (0)

using namespace fl::sys;

template <typename F>
static std::string echoue(F f)
{
    try {
        f();
    } catch (const Failure& e) {
        return e.what();
    }
    return "(rien)";
}

// Une erreur des blocs : « code message ».
template <typename F>
static std::string erreur(F f)
{
    try {
        f();
    } catch (const flrt::Error& e) {
        return std::to_string(e.code) + " " + e.message + " [" + e.origin + "]";
    }
    return "(rien)";
}

static bool contient(const std::string& s, const std::string& part) { return s.find(part) != std::string::npos; }

// Lu dans l'état du faux Windows, puis rendu : VERIFIE ne doit pas tenir g, qu'il reprend pour dire les fautes.
template <typename F>
static auto lu(F f) -> decltype(f())
{
    const std::lock_guard<std::mutex> lock(faux::g);
    return f();
}

static long long ms_depuis(std::chrono::steady_clock::time_point t)
{
    return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t).count();
}

static const std::wstring kNt = L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion|";
static const std::wstring kCpu = L"HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0|ProcessorNameString";

// --- ce PC ---------------------------------------------------------------------------------------------------------

static void pc()
{
    faux::registry({{kNt + L"ProductName", L"Windows 10 Pro"}, {kNt + L"DisplayVersion", L"23H2"}, {kNt + L"CurrentBuildNumber", L"22631"},
                    {kCpu, L"  Intel(R) Core(TM) i7-1165G7 @ 2.80GHz  "}});
    const Machine m = machine();
    VERIFIE(m.windows);
    VERIFIE(m.name == "PC-MESURES");   // GetComputerNameExW compte sans le zéro final
    VERIFIE(m.user == "Jérôme");       // GetUserNameW avec
    VERIFIE(m.system == "Windows 11 Pro 23H2 (build 22631)");   // le registre dit encore « Windows 10 »
    faux::registry({{kNt + L"ProductName", L"Windows 10 Pro"}, {kNt + L"DisplayVersion", L"22H2"}, {kNt + L"CurrentBuildNumber", L"19045"}});
    VERIFIE(machine().system == "Windows 10 Pro 22H2 (build 19045)");
    faux::registry({{kNt + L"ProductName", L"Windows 10 Home"}, {kNt + L"CurrentBuildNumber", L"22000"}});
    VERIFIE(machine().system == "Windows 11 Home (build 22000)");
    faux::registry({{kNt + L"ProductName", L"Windows 7 Professionnel"}, {kNt + L"CurrentBuildNumber", L"7601"}});
    VERIFIE(machine().system == "Windows 7 Professionnel (build 7601)");
    faux::registry({});
    VERIFIE(machine().system == "Windows");

    const Memory mem = memory();
    VERIFIE(mem.totalMb == 16384.0 && mem.freeMb == 6144.0);
    VERIFIE(std::fabs(mem.usedPercent - 62.5) < 1e-9);

    faux::registry({{kCpu, L"  Intel(R) Core(TM) i7-1165G7 @ 2.80GHz  "}});
    Processor p = processor();
    VERIFIE(p.name == "Intel(R) Core(TM) i7-1165G7 @ 2.80GHz");   // sans les espaces que le registre y laisse
    VERIFIE(p.cores == 8);
    // Un programme x64 émulé sur un PC ARM64 : IsWow64Process2 dit le vrai ; sans elle, Windows 7 dit ce que voit le programme.
    VERIFIE(p.architecture == (faux::ancien ? "x64" : "ARM64"));
    faux::registry({});
    p = processor();
    VERIFIE(p.name.empty() && p.cores == 8);

    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::g_power = SYSTEM_POWER_STATUS{0, 1, 57, 0, 3600, 7200};   // un portable sur batterie
    }
    Battery b = battery();
    VERIFIE(b.present && b.percent == 57 && !b.plugged);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::g_power = SYSTEM_POWER_STATUS{1, 8, 80, 0, 0, 0};   // en charge
    }
    b = battery();
    VERIFIE(b.present && b.percent == 80 && b.plugged);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::g_power = SYSTEM_POWER_STATUS{1, 128, 255, 0, 0, 0};   // un PC de bureau : pas de batterie
    }
    b = battery();
    VERIFIE(!b.present && b.percent == -1 && b.plugged);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::g_power = SYSTEM_POWER_STATUS{255, 255, 255, 0, 0, 0};   // Windows ne sait pas
    }
    b = battery();
    VERIFIE(!b.present && b.percent == -1 && b.plugged);

    VERIFIE(uptimeSeconds() == 7384.5);

    Disk d = disk("C:\\");
    VERIFIE(d.totalGb == 512.0 && d.freeGb == 100.0);   // ce que ce programme peut écrire, pas tout l'espace libre
    d = disk("");
    VERIFIE(d.totalGb == 512.0);
    d = disk("  D:\\Mesures é ");
    VERIFIE(d.freeGb == 100.0);
    VERIFIE(lu([] { return faux::g_disks.size() == 3 && faux::g_disks[1] == L"." && faux::g_disks[2] == faux::wide("D:\\Mesures é"); }));
    VERIFIE(echoue([] { disk("Z:\\Absent"); }) == "le chemin « Z:\\Absent » n'existe pas");
    VERIFIE(echoue([] { disk("E:\\"); }) == "le lecteur de « E:\\ » n'est pas prêt : aucun disque dedans");   // un lecteur vide
    VERIFIE(echoue([] { disk("F:\\"); }) == "accès refusé au disque de « F:\\ »");
    VERIFIE(echoue([] { disk("G:\\"); }) == "le disque de « G:\\ » ne se lit pas (erreur 1117)");
}

// --- l'écran, et les vrais pixels -----------------------------------------------------------------------------------

static void ecran()
{
    const Screen s = screen();
    VERIFIE(s.width == 2560 && s.height == 1440 && s.count == 2);
    VERIFIE(s.scalePercent == (faux::ancien ? 100 : 150));
    screen();
    mouse();
    windows(false);
    // Le programme se déclare attentif à l'échelle une seule fois, à la première lecture d'une position.
    VERIFIE(lu([] { return faux::g_dpiContext + faux::g_dpiOld == 1; }));
    VERIFIE(lu([] { return faux::ancien ? faux::g_dpiOld == 1 : faux::g_dpiContext == 1; }));
}

// --- les noms des touches, et le clavier -------------------------------------------------------------------------------

static bool sequence(const std::vector<INPUT>& in, const std::vector<std::pair<int, bool>>& want)
{
    if (in.size() != want.size()) return false;
    for (std::size_t k = 0; k < in.size(); ++k) {
        if (in[k].type != INPUT_KEYBOARD || (in[k].ki.dwFlags & KEYEVENTF_UNICODE)) return false;
        if (in[k].ki.wVk != want[k].first || ((in[k].ki.dwFlags & KEYEVENTF_KEYUP) != 0) != want[k].second) return false;
    }
    return true;
}

static void touches()
{
    VERIFIE(key("A").vk == 0x41 && key("a").vk == 0x41 && key(" z ").vk == 0x5A);
    VERIFIE(key("7").vk == 0x37 && key("0").vk == 0x30);
    VERIFIE(key("F5").vk == 0x74 && key("f12").vk == 0x7B && key("F24").vk == 0x87);
    VERIFIE(key("Entrée").vk == 0x0D && key("entree").vk == 0x0D && key("Enter").vk == 0x0D && key("ENTRÉE").vk == 0x0D);
    VERIFIE(key("Échap").vk == 0x1B && key("Esc").vk == 0x1B && key("escape").vk == 0x1B && key("ÉCHAP").vk == 0x1B);
    VERIFIE(key("Ctrl").vk == 0x11 && key("Contrôle").vk == 0x11 && key("Maj").vk == 0x10 && key("shift").vk == 0x10);
    VERIFIE(key("Alt").vk == 0x12 && key("AltGr").vk == 0xA5 && key("Alt Gr").vk == 0xA5);
    VERIFIE(key("Espace").vk == 0x20 && key("Tab").vk == 0x09 && key("Retour arrière").vk == 0x08);
    VERIFIE(key("Verr. maj.").vk == 0x14 && key("verr maj").vk == 0x14 && key("Caps Lock").vk == 0x14);
    VERIFIE(key("Pavé 3").vk == 0x63 && key("pave 0").vk == 0x60 && key("Pavé +").vk == 0x6B && key("Pavé .").vk == 0x6E);
    VERIFIE(key("Page préc.").vk == 0x21 && key("Page suiv.").vk == 0x22 && key("PgUp").vk == 0x21);
    const Key haut = key("Haut");
    VERIFIE(haut.vk == 0x26 && haut.extended);   // les flèches sont des touches étendues
    VERIFIE(key("Suppr").extended && key("Ctrl droit").extended && !key("Ctrl").extended && !key("Entrée").extended);
    VERIFIE(key("Pavé /").extended && !key("Pavé *").extended);
    // Un caractère seul : la touche qui le donne, dans la disposition du clavier (ici AZERTY).
    VERIFIE(key(",").vk == 0xBC && key(",").shifts == 0);
    VERIFIE(key("?").vk == 0xBC && key("?").shifts == 1);
    VERIFIE(key("é").vk == 0x32 && key("é").shifts == 0);
    VERIFIE(key("€").vk == 0x45 && key("€").shifts == 6);   // AltGr : Ctrl et Alt
    VERIFIE(contient(echoue([] { key("☃"); }), "touche inconnue : « ☃ »"));
    VERIFIE(contient(echoue([] { key("Super touche"); }), "touche inconnue : « Super touche »"));
    VERIFIE(contient(echoue([] { key("F25"); }), "touche inconnue"));
    VERIFIE(echoue([] { key("  "); }) == "aucune touche : le nom est vide");

    VERIFIE(keyName(0x41) == "A" && keyName(0x37) == "7" && keyName(0x74) == "F5" && keyName(0x63) == "Pavé 3");
    VERIFIE(keyName(0x0D) == "Entrée" && keyName(0x1B) == "Échap" && keyName(0x11) == "Ctrl" && keyName(0x26) == "Haut");
    VERIFIE(keyName(0xBC) == "," && keyName(0xC0) == "ù" && keyName(0xDD) == "^");   // le caractère de la touche ; une touche morte aussi
    VERIFIE(keyName(0xE9) == "Touche 0xE9");
    // Chaque nom que rend « Touches enfoncées » se relit.
    for (const int vk : {0x08, 0x09, 0x0D, 0x10, 0x11, 0x12, 0x14, 0x1B, 0x20, 0x21, 0x26, 0x2C, 0x2E, 0x5B, 0x6A, 0x6B, 0x6E, 0x6F, 0x90, 0xA5, 0xB3,
                         0x41, 0x5A, 0x30, 0x39, 0x70, 0x87, 0x60, 0x69, 0xBC})
        VERIFIE(key(keyName(vk)).vk == vk);

    // Les raccourcis
    std::vector<Key> c = combo("Ctrl+S");
    VERIFIE(c.size() == 2 && c[0].vk == 0x11 && c[1].vk == 0x53);
    c = combo(" ctrl + maj + échap ");
    VERIFIE(c.size() == 3 && c[0].vk == 0x11 && c[1].vk == 0x10 && c[2].vk == 0x1B);
    c = combo("Alt+F4");
    VERIFIE(c.size() == 2 && c[0].vk == 0x12 && c[1].vk == 0x73);
    c = combo("Ctrl++");   // la touche « + » : Maj et la touche « = » d'un AZERTY
    VERIFIE(c.size() == 3 && c[0].vk == 0x11 && c[1].vk == 0x10 && c[2].vk == 0xBB);
    c = combo("Maj+?");    // Maj est déjà là : pas deux fois
    VERIFIE(c.size() == 2 && c[0].vk == 0x10 && c[1].vk == 0xBC);
    c = combo("Pavé +");
    VERIFIE(c.size() == 1 && c[0].vk == 0x6B);
    c = combo("Ctrl+Pavé +");
    VERIFIE(c.size() == 2 && c[0].vk == 0x11 && c[1].vk == 0x6B);
    c = combo("€");        // AltGr : Ctrl et Alt s'enfoncent d'abord
    VERIFIE(c.size() == 3 && c[0].vk == 0x11 && c[1].vk == 0x12 && c[2].vk == 0x45);
    c = combo("Ctrl+Alt+€");
    VERIFIE(c.size() == 3 && c[0].vk == 0x11 && c[1].vk == 0x12 && c[2].vk == 0x45);
    VERIFIE(echoue([] { combo("Ctrl++S"); }) == "raccourci incomplet : « Ctrl++S » (« Ctrl+S », « Alt+F4 », « Entrée »)");
    VERIFIE(contient(echoue([] { combo("+S"); }), "raccourci incomplet"));
    VERIFIE(contient(echoue([] { combo("Ctrl+Bidule"); }), "touche inconnue : « Bidule »"));

    // Appuyer, enfoncer, relâcher : ce qui part, et dans quel ordre.
    faux::input(false, false);
    pressKeys("Ctrl+S", Press::Tap);
    std::vector<INPUT> in = faux::sent();
    VERIFIE(sequence(in, {{0x11, false}, {0x53, false}, {0x53, true}, {0x11, true}}));
    VERIFIE(in[0].ki.wScan == 0x1D && in[1].ki.wScan == 0x1F);   // le code de la touche, que certains programmes lisent
    VERIFIE(faux::sendCalls() == 1);                              // d'un seul envoi : rien ne s'y mêle
    faux::input(false, false);
    pressKeys("Haut", Press::Tap);
    in = faux::sent();
    VERIFIE(sequence(in, {{0x26, false}, {0x26, true}}));
    VERIFIE((in[0].ki.dwFlags & KEYEVENTF_EXTENDEDKEY) && (in[1].ki.dwFlags & KEYEVENTF_EXTENDEDKEY) && in[0].ki.wScan == 0x48);
    faux::input(false, false);
    pressKeys("Ctrl+Maj", Press::Down);
    VERIFIE(sequence(faux::sent(), {{0x11, false}, {0x10, false}}));
    VERIFIE(keyDown("Ctrl") && keyDown("Maj") && !keyDown("Alt"));   // la saisie simulée se lit comme l'autre
    std::vector<std::string> down = keysDown();
    VERIFIE(down.size() == 2 && down[0] == "Maj" && down[1] == "Ctrl");   // dans l'ordre de leurs codes
    pressKeys("Ctrl+Maj", Press::Up);
    in = faux::sent();
    VERIFIE(in.size() == 4 && in[2].ki.wVk == 0x10 && in[3].ki.wVk == 0x11 && (in[3].ki.dwFlags & KEYEVENTF_KEYUP));
    VERIFIE(!keyDown("Ctrl") && keysDown().empty());
    faux::input(false, false);
    pressKeys("€", Press::Tap);
    VERIFIE(sequence(faux::sent(), {{0x11, false}, {0x12, false}, {0x45, false}, {0x45, true}, {0x12, true}, {0x11, true}}));
    VERIFIE(contient(echoue([] { pressKeys("Ctrl+Bidule", Press::Tap); }), "touche inconnue"));
    VERIFIE(faux::sent().size() == 6);   // rien n'est parti pour un nom inconnu

    // Les touches enfoncées : Maj, Ctrl et Alt une fois, sans leur côté ; pas les boutons de la souris.
    faux::input(false, false);
    for (const int vk : {0x01, 0x02, 0x11, 0xA2, 0x41, 0x0D, 0xBC}) faux::press(vk, true);
    down = keysDown();
    VERIFIE(down.size() == 4 && down[0] == "Entrée" && down[1] == "Ctrl" && down[2] == "A" && down[3] == ",");
    VERIFIE(keyDown("a") && keyDown("Entrée") && keyDown(",") && !keyDown("Échap"));
    VERIFIE(contient(echoue([] { keyDown("Bidule"); }), "touche inconnue"));

    // La saisie refusée (un programme lancé en administrateur, le bureau verrouillé) se dit.
    faux::input(true, false);
    VERIFIE(contient(echoue([] { pressKeys("Entrée", Press::Tap); }), "Windows a refusé la saisie simulée"));
    faux::input(false, false);
}

// --- le texte tapé ----------------------------------------------------------------------------------------------------

static std::u32string tape(const std::vector<INPUT>& in, bool& propre)
{
    // Ce que reçoit la fenêtre : les caractères (les moitiés UTF-16 réunies), Entrée en « \n », Tab en « \t ».
    std::u32string out;
    propre = in.size() % 2 == 0;
    char32_t high = 0;
    for (std::size_t k = 0; k + 1 < in.size(); k += 2) {
        const INPUT& d = in[k];
        const INPUT& u = in[k + 1];
        if (d.type != INPUT_KEYBOARD || u.type != INPUT_KEYBOARD || (d.ki.dwFlags & KEYEVENTF_KEYUP) || !(u.ki.dwFlags & KEYEVENTF_KEYUP) ||
            d.ki.wScan != u.ki.wScan || d.ki.wVk != u.ki.wVk)
            propre = false;
        if (d.ki.dwFlags & KEYEVENTF_UNICODE) {
            if (d.ki.wVk != 0) propre = false;
            const char32_t unit = d.ki.wScan;
            if (unit >= 0xD800 && unit < 0xDC00) high = unit;
            else if (unit >= 0xDC00 && unit < 0xE000) out += 0x10000 + ((high - 0xD800) << 10) + (unit - 0xDC00), high = 0;
            else out += unit;
        } else if (d.ki.wVk == 0x0D) out += U'\n';
        else if (d.ki.wVk == 0x09) out += U'\t';
        else propre = false;
    }
    return out;
}

static void texte()
{
    faux::input(false, false);
    typeText("Été 2026 : 23,5 °C → OK ✓ 😀");
    bool propre = false;
    VERIFIE(tape(faux::sent(), propre) == U"Été 2026 : 23,5 °C → OK ✓ 😀" && propre);   // indépendant de la disposition du clavier
    faux::input(false, false);
    typeText("a\r\nb\nc\rd\te");
    VERIFIE(tape(faux::sent(), propre) == U"a\nb\nc\nd\te" && propre);   // CR LF : une seule touche Entrée
    faux::input(false, false);
    typeText("");
    VERIFIE(faux::sent().empty());
    // Un long texte part par paquets de 512 saisies : 600 caractères, 1 200 saisies, trois envois.
    faux::input(false, false);
    typeText(std::string(600, 'x'));
    VERIFIE(faux::sent().size() == 1200 && faux::sendCalls() == 3);
    VERIFIE(tape(faux::sent(), propre) == std::u32string(600, U'x') && propre);
    faux::input(true, false);
    VERIFIE(contient(echoue([] { typeText("x"); }), "Windows a refusé la saisie simulée"));
    faux::input(false, false);
}

// --- la souris --------------------------------------------------------------------------------------------------------

static bool boutons(const std::vector<INPUT>& in, const std::vector<DWORD>& want)
{
    if (in.size() != want.size()) return false;
    for (std::size_t k = 0; k < in.size(); ++k)
        if (in[k].type != INPUT_MOUSE || in[k].mi.dwFlags != want[k]) return false;
    return true;
}

static void souris()
{
    faux::input(false, false);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::g_cursor = POINT{-1200, 345};   // sur un écran à gauche du principal
    }
    Mouse m = mouse();
    VERIFIE(m.x == -1200 && m.y == 345 && !m.left && !m.right && !m.middle);
    faux::press(0x01, true);
    m = mouse();
    VERIFIE(m.left && !m.right);
    // Un gaucher a permuté les boutons : le bouton physique de droite est son bouton principal, que le bloc dit « gauche ».
    faux::input(false, true);
    faux::press(0x02, true);
    m = mouse();
    VERIFIE(m.left && !m.right);
    faux::input(false, false);

    moveMouse(1920, -15);
    VERIFIE(lu([] { return faux::g_cursor.x == 1920 && faux::g_cursor.y == -15; }));
    lu([] { return faux::g_refuseCursor = true; });
    VERIFIE(contient(echoue([] { moveMouse(0, 0); }), "Windows a refusé de déplacer la souris"));
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        faux::g_refuseCursor = false;
    }

    faux::input(false, false);
    click(Button::Left, Click::Single);
    VERIFIE(boutons(faux::sent(), {MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP}));
    faux::input(false, false);
    click(Button::Left, Click::Double);
    VERIFIE(boutons(faux::sent(), {MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP}) && faux::sendCalls() == 1);
    faux::input(false, false);
    click(Button::Right, Click::Single);
    click(Button::Middle, Click::Single);
    VERIFIE(boutons(faux::sent(), {MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP}));
    // Glisser : enfoncer, déplacer, relâcher ; le bouton reste enfoncé entre les deux.
    faux::input(false, false);
    click(Button::Left, Click::Down);
    VERIFIE(mouse().left);
    moveMouse(300, 400);
    click(Button::Left, Click::Up);
    VERIFIE(!mouse().left && boutons(faux::sent(), {MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP}));
    // Boutons permutés : le clic « gauche » est le bouton principal, que Windows reçoit comme un clic droit physique.
    faux::input(false, true);
    click(Button::Left, Click::Single);
    click(Button::Right, Click::Single);
    click(Button::Middle, Click::Single);
    VERIFIE(boutons(faux::sent(), {MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, MOUSEEVENTF_MIDDLEDOWN,
                                   MOUSEEVENTF_MIDDLEUP}));
    faux::input(false, true);
    click(Button::Left, Click::Down);
    VERIFIE(mouse().left);   // relu comme il a été donné
    click(Button::Left, Click::Up);
    faux::input(false, false);

    // Les choix du bloc « Cliquer »
    Button b = Button::Middle;
    Click how = Click::Double;
    clickOf("Clic gauche", b, how);
    VERIFIE(b == Button::Left && how == Click::Single);
    clickOf("Double-clic", b, how);
    VERIFIE(b == Button::Left && how == Click::Double);
    clickOf("Clic droit", b, how);
    VERIFIE(b == Button::Right && how == Click::Single);
    clickOf("Clic du milieu", b, how);
    VERIFIE(b == Button::Middle && how == Click::Single);
    clickOf("Enfoncer le gauche", b, how);
    VERIFIE(b == Button::Left && how == Click::Down);
    clickOf("Relâcher le gauche", b, how);
    VERIFIE(b == Button::Left && how == Click::Up);
    clickOf("Enfoncer le droit", b, how);
    VERIFIE(b == Button::Right && how == Click::Down);
    clickOf("Relâcher le droit", b, how);
    VERIFIE(b == Button::Right && how == Click::Up);

    // La molette : 120 par cran ; négatif vers l'utilisateur, pour lire la suite d'une page.
    faux::input(false, false);
    wheel(-3);
    wheel(2);
    std::vector<INPUT> in = faux::sent();
    VERIFIE(in.size() == 2 && in[0].mi.dwFlags == MOUSEEVENTF_WHEEL && static_cast<LONG>(in[0].mi.mouseData) == -360);
    VERIFIE(static_cast<LONG>(in[1].mi.mouseData) == 240);
    faux::input(false, false);
    wheel(0);
    VERIFIE(faux::sendCalls() == 0);
    wheel(1000000);
    VERIFIE(static_cast<LONG>(faux::sent().at(0).mi.mouseData) == 10000 * 120);
    faux::input(true, false);
    VERIFIE(contient(echoue([] { click(Button::Left, Click::Single); }), "Windows a refusé la saisie simulée"));
    faux::input(false, false);
}

// --- les fenêtres --------------------------------------------------------------------------------------------------------

static faux::Fenetre fenetre(const std::string& title, const std::string& kind, const std::string& path, DWORD pid)
{
    faux::Fenetre f;
    f.title = faux::wide(title);
    f.kind = faux::wide(kind);
    f.path = faux::wide(path);
    f.pid = pid;
    f.thread = pid + 1000;
    return f;
}

static void bureau()
{
    faux::Fenetre notepad = fenetre("Sans titre - Bloc-notes", "Notepad", "C:\\Windows\\System32\\notepad.exe", 11);
    notepad.r = RECT{100, 80, 1060, 760};
    faux::Fenetre progman = fenetre("Program Manager", "Progman", "C:\\Windows\\explorer.exe", 12);
    faux::Fenetre untitled = fenetre("", "Shell_TrayWnd", "C:\\Windows\\explorer.exe", 12);
    faux::Fenetre palette = fenetre("Palette", "ToolWin", "C:\\Outils\\outil.exe", 13);
    palette.tool = true;
    faux::Fenetre calc = fenetre("Calculatrice", "ApplicationFrameWindow", "C:\\Windows\\System32\\ApplicationFrameHost.exe", 14);
    calc.cloaked = true;   // une application du Store suspendue
    faux::Fenetre excel = fenetre("Mesures.xlsx - Excel", "XLMAIN", "C:\\Program Files\\Microsoft Office\\root\\Office16\\EXCEL.EXE", 15);
    excel.zoomed = true;
    faux::Fenetre hidden = fenetre("Service caché", "Cache", "C:\\Outils\\service.exe", 16);
    hidden.visible = false;
    faux::Fenetre dialog = fenetre("Bloc-notes : aide", "#32770", "C:\\Windows\\System32\\notepad.exe", 11);
    faux::Fenetre admin = fenetre("Éditeur du Registre", "RegEdit_RegEdit", "", 17);   // lancé en administrateur
    faux::Fenetre banc = fenetre("Banc de test — Filaire", "ConsoleWindowClass", "C:\\Bancs\\Banc.exe", 18);
    banc.iconic = true;
    faux::desktop({{1, notepad}, {2, progman}, {3, untitled}, {4, palette}, {5, calc}, {6, excel}, {7, hidden}, {8, dialog}, {9, admin}, {10, banc}});
}

static Handle H(int n) { return static_cast<Handle>(reinterpret_cast<std::uintptr_t>(faux::handle(n))); }

static void processus_refermes()
{
    VERIFIE(lu([] { return faux::g_processes.empty(); }));   // chaque processus ouvert pour lire son nom est refermé
}

static void fenetres()
{
    bureau();
    // Celles de la barre des tâches et les boîtes de dialogue, de la plus en avant à la plus en arrière : sans le bureau
    // lui-même, ni celle sans titre, ni la palette d'outils, ni l'application suspendue (sauf sous Windows 7, qui ne
    // le dit pas), ni la cachée.
    std::vector<Handle> list = windows(false);
    if (faux::ancien) VERIFIE((list == std::vector<Handle>{H(1), H(5), H(6), H(8), H(9), H(10)}));
    else VERIFIE((list == std::vector<Handle>{H(1), H(6), H(8), H(9), H(10)}));
    list = windows(true);   // avec les cachées : jamais le bureau ni celle sans titre
    VERIFIE((list == std::vector<Handle>{H(1), H(4), H(5), H(6), H(7), H(8), H(9), H(10)}));

    // Trouver : un morceau du titre, sans souci de la casse ni des accents en capitales ; le rang ; le programme ; la classe.
    VERIFIE(findWindow("bloc-notes", Field::Title, Match::Contains, 0, false) == H(1));
    VERIFIE(findWindow("BLOC-NOTES", Field::Title, Match::Contains, 1, false) == H(8));
    VERIFIE(findWindow("Bloc-notes", Field::Title, Match::Contains, 2, false) == 0);
    VERIFIE(findWindow("Bloc-notes", Field::Title, Match::Contains, -1, false) == 0);
    VERIFIE(findWindow("sans titre - bloc-notes", Field::Title, Match::Exact, 0, false) == H(1));
    VERIFIE(findWindow("Bloc-notes", Field::Title, Match::Exact, 0, false) == 0);
    VERIFIE(findWindow("bloc-notes :", Field::Title, Match::Start, 0, false) == H(8));
    VERIFIE(findWindow("ÉDITEUR", Field::Title, Match::Start, 0, false) == H(9));
    VERIFIE(findWindow("éditeur du registre", Field::Title, Match::Exact, 0, false) == H(9));
    VERIFIE(findWindow("", Field::Title, Match::Contains, 0, false) == H(1));   // un texte vide : la plus en avant
    VERIFIE(findWindow("notepad.exe", Field::Program, Match::Exact, 0, false) == H(1));
    VERIFIE(findWindow("NOTEPAD.EXE", Field::Program, Match::Exact, 1, false) == H(8));
    VERIFIE(findWindow("excel", Field::Program, Match::Start, 0, false) == H(6));
    VERIFIE(findWindow("XLMAIN", Field::Class, Match::Exact, 0, false) == H(6));
    VERIFIE(findWindow("#32770", Field::Class, Match::Exact, 0, false) == H(8));
    VERIFIE(findWindow("Calculatrice", Field::Title, Match::Exact, 0, false) == (faux::ancien ? H(5) : 0));
    VERIFIE(findWindow("Calculatrice", Field::Title, Match::Exact, 0, true) == H(5));
    VERIFIE(findWindow("Service", Field::Title, Match::Start, 0, false) == 0);
    VERIFIE(findWindow("Service", Field::Title, Match::Start, 0, true) == H(7));
    VERIFIE(findWindow("Program Manager", Field::Title, Match::Exact, 0, true) == 0);
    processus_refermes();

    VERIFIE(foregroundWindow() == H(1));
    WindowInfo w = windowInfo(H(1));
    VERIFIE(w.exists && w.title == "Sans titre - Bloc-notes" && w.program == "notepad.exe" && w.kind == "Notepad");
    VERIFIE(w.x == 100 && w.y == 80 && w.width == 960 && w.height == 680);
    VERIFIE(w.visible && !w.minimized && !w.maximized && w.active);
    w = windowInfo(H(6));
    VERIFIE(w.program == "EXCEL.EXE" && w.maximized && !w.active);
    w = windowInfo(H(9));
    VERIFIE(w.exists && w.program.empty() && w.title == "Éditeur du Registre");   // un programme d'administrateur ne dit pas son nom
    w = windowInfo(H(10));
    VERIFIE(w.minimized);
    VERIFIE(!windowInfo(0).exists && !windowInfo(H(99)).exists);
    VERIFIE(windowExists(H(1)) && !windowExists(0) && !windowExists(H(99)));
    processus_refermes();

    // Déplacer, redimensionner : Windows le fait un peu plus tard ; le bloc l'attend.
    moveWindow(H(1), -1500, 20);
    w = windowInfo(H(1));
    VERIFIE(w.x == -1500 && w.y == 20 && w.width == 960 && w.height == 680);
    resizeWindow(H(1), 800, 600);
    w = windowInfo(H(1));
    VERIFIE(w.x == -1500 && w.y == 20 && w.width == 800 && w.height == 600);
    std::vector<std::string> journal = faux::log();
    VERIFIE(journal.size() == 2 && journal[0] == "SetWindowPos -1500 20 0 0 sans redimensionner" &&
            journal[1] == "SetWindowPos 0 0 800 600 sans déplacer");
    VERIFIE(echoue([] { resizeWindow(H(1), 0, 600); }) == "taille impossible : 0 × 600 pixels (plus de 0 dans les deux sens)");
    VERIFIE(contient(echoue([] { resizeWindow(H(1), 800, -1); }), "taille impossible"));
    // Une fenêtre agrandie ou réduite retrouve d'abord sa taille normale (le faux Windows compterait une faute).
    moveWindow(H(6), 10, 10);
    w = windowInfo(H(6));
    VERIFIE(!w.maximized && w.x == 10 && w.y == 10);
    resizeWindow(H(10), 640, 480);
    w = windowInfo(H(10));
    VERIFIE(!w.minimized && w.width == 640);
    VERIFIE(echoue([] { moveWindow(H(99), 0, 0); }) == "cette fenêtre n'existe plus : son programme l'a fermée");

    // Réduire, agrandir, taille normale, cacher, montrer
    showWindow(H(1), Show::Minimize);
    VERIFIE(windowInfo(H(1)).minimized);
    showWindow(H(1), Show::Maximize);
    w = windowInfo(H(1));
    VERIFIE(w.maximized && !w.minimized);
    showWindow(H(1), Show::Restore);
    w = windowInfo(H(1));
    VERIFIE(!w.maximized && !w.minimized && w.visible);
    showWindow(H(1), Show::Hide);
    VERIFIE(!windowInfo(H(1)).visible);
    VERIFIE(findWindow("Bloc-notes", Field::Title, Match::Contains, 0, false) == H(8));   // cachée : plus dans la barre des tâches
    showWindow(H(1), Show::Restore);   // une fenêtre cachée se montre aussi
    VERIFIE(windowInfo(H(1)).visible);
    showWindow(H(1), Show::Hide);
    showWindow(H(1), Show::Show);
    VERIFIE(windowInfo(H(1)).visible);
    journal = faux::log();
    VERIFIE(std::count(journal.begin(), journal.end(), "ShowWindowAsync 1") == 1);   // SW_SHOWNORMAL pour la cachée
    VERIFIE(showOf("Réduire") == Show::Minimize && showOf("Agrandir") == Show::Maximize && showOf("Taille normale") == Show::Restore);
    VERIFIE(showOf("Cacher") == Show::Hide && showOf("Montrer") == Show::Show);
    // Une fenêtre gelée : rien n'arrive, et le bloc n'attend qu'une seconde.
    lu([] { return faux::g_windows.at(faux::handle(8)).hung = true; });
    auto t = std::chrono::steady_clock::now();
    showWindow(H(8), Show::Minimize);
    VERIFIE(ms_depuis(t) >= 900 && ms_depuis(t) < 3000 && !windowInfo(H(8)).minimized);

    // Renommer
    renameWindow(H(1), "Nouveau titre ✓ 😀");
    VERIFIE(windowInfo(H(1)).title == "Nouveau titre ✓ 😀");
    VERIFIE(echoue([] { renameWindow(H(8), "x"); }) == "la fenêtre n'a pas pris son nouveau titre : son programme ne répond pas");

    // Fermer : la demande part, sans l'attendre ; la fenêtre s'en va un peu plus tard ; une fenêtre déjà fermée ne
    // demande rien.
    closeWindow(H(1));
    Sleep(80);
    VERIFIE(!windowExists(H(1)) && !windowInfo(H(1)).exists);
    closeWindow(H(1));
    closeWindow(0);
    journal = faux::log();
    VERIFIE(std::count(journal.begin(), journal.end(), "WM_CLOSE") == 1);
    VERIFIE(echoue([] { showWindow(H(1), Show::Minimize); }) == "cette fenêtre n'existe plus : son programme l'a fermée");
    processus_refermes();
}

// --- le premier plan --------------------------------------------------------------------------------------------------------

static void premier_plan()
{
    // Sans verrou : SetForegroundWindow suffit, sans saisie simulée.
    bureau();
    faux::input(false, false);
    VERIFIE(bringToFront(H(6)));
    VERIFIE(foregroundWindow() == H(6) && windowInfo(H(6)).active && faux::sendCalls() == 0);
    VERIFIE(bringToFront(H(6)));   // déjà au premier plan
    // Windows ne laisse le premier plan qu'au programme qui a reçu la dernière saisie : une touche Alt simulée en fait celui-ci.
    bureau();
    faux::input(false, false);
    lu([] { return faux::g_lock = 1; });
    VERIFIE(bringToFront(H(6)) && foregroundWindow() == H(6));
    VERIFIE(sequence(faux::sent(), {{0x12, false}, {0x12, true}}));
    // Plus verrouillé : partager un instant la file de saisie de la fenêtre au premier plan, puis la rendre.
    bureau();
    faux::input(false, false);
    lu([] { return faux::g_lock = 2; });
    VERIFIE(bringToFront(H(6)) && foregroundWindow() == H(6));
    VERIFIE(lu([] { return faux::g_attachCalls == 2 && !faux::g_attached; }));
    VERIFIE(lu([] { return std::count(faux::g_log.begin(), faux::g_log.end(), "BringWindowToTop") == 1; }));
    // Refusé : le bloc le dit, sans attendre plus d'une seconde ; la barre des tâches fait clignoter son bouton.
    bureau();
    faux::input(false, false);
    lu([] { return faux::g_lock = 3; });
    const auto t = std::chrono::steady_clock::now();
    VERIFIE(!bringToFront(H(6)));
    VERIFIE(ms_depuis(t) < 2500 && foregroundWindow() == H(1));
    VERIFIE(lu([] { return faux::g_flashes == 3 && !faux::g_attached; }));
    // Une fenêtre réduite retrouve sa place.
    bureau();
    VERIFIE(bringToFront(H(10)));
    const WindowInfo w = windowInfo(H(10));
    VERIFIE(w.active && !w.minimized);
    VERIFIE(echoue([] { bringToFront(H(99)); }) == "cette fenêtre n'existe plus : son programme l'a fermée");
    processus_refermes();
}

// --- les blocs (fl_system.h) : leurs attentes, leurs erreurs ------------------------------------------------------------------

static void attentes()
{
    const char* const ici = "VI « Main », bloc n4";
    bureau();
    faux::input(false, false);

    // Trouver une fenêtre : la fenêtre se souvient de son titre, pour les messages.
    flrt::Window w;
    VERIFIE(flrt::to_string(w) == "aucune fenêtre");
    VERIFIE(flrt::system_window_find("bloc-notes", 0, "title", "contains", false, w, ici) && w.handle == H(1));
    VERIFIE(w.title == "Sans titre - Bloc-notes" && flrt::to_string(w) == "fenêtre « Sans titre - Bloc-notes »");
    flrt::Window none;
    VERIFIE(!flrt::system_window_find("Inexistante", 0, "title", "contains", false, none, ici) && none.handle == 0);
    VERIFIE(flrt::system_window_find("excel.exe", 0, "program", "exact", false, none, ici) && none.handle == H(6));
    std::vector<std::string> titles, programs;
    flrt::system_windows(false, titles, programs, ici);
    VERIFIE(titles.size() == (faux::ancien ? 6u : 5u) && titles[0] == "Sans titre - Bloc-notes" && programs[0] == "notepad.exe");
    VERIFIE(programs.size() == titles.size() && programs[titles.size() - 2] == "");   // l'administrateur
    VERIFIE(flrt::system_window_active(ici).handle == H(1));

    // Ce qu'on demande à une fenêtre absente, ou fermée.
    VERIFIE(erreur([&] {
                std::string a, b, c;
                flrt::system_window_title(flrt::Window(), a, b, c, ici);
            }) == "-13 aucune fenêtre sur ce fil : rien n'a été trouvé (« trouvée ? » le dit) [VI « Main », bloc n4]");
    bool exists = true, visible = true, minimized = true, maximized = true, active = true;
    flrt::system_window_state(flrt::Window(), exists, visible, minimized, maximized, active, ici);   // pas d'erreur : « existe ? » le dit
    VERIFIE(!exists && !visible && !minimized && !maximized && !active);
    flrt::system_window_state(w, exists, visible, minimized, maximized, active, ici);
    VERIFIE(exists && visible && !minimized && active);

    // Fermer la fenêtre : elle s'en va après 40 ms ; le bloc l'attend.
    auto t = std::chrono::steady_clock::now();
    VERIFIE(flrt::system_window_close(w, 2000, ici));
    VERIFIE(ms_depuis(t) < 1000);
    flrt::system_window_state(w, exists, visible, minimized, maximized, active, ici);
    VERIFIE(!exists);
    VERIFIE(erreur([&] { flrt::system_window_move(w, 0, 0, ici); }) ==
            "-13 la fenêtre « Sans titre - Bloc-notes » n'existe plus : son programme l'a fermée [VI « Main », bloc n4]");
    VERIFIE(flrt::system_window_close(w, 2000, ici));   // déjà fermée : rien à faire
    VERIFIE(contient(erreur([&] { flrt::system_window_close(flrt::Window(), 2000, ici); }), "-13 aucune fenêtre sur ce fil"));
    // Une fenêtre qui pose une question (« Enregistrer les modifications ? ») reste : « fermée ? » faux, après le délai.
    lu([] { return faux::g_windows.at(faux::handle(6)).closeAfter = -1; });
    flrt::Window excel;
    flrt::system_window_find("Excel", 0, "title", "contains", false, excel, ici);
    t = std::chrono::steady_clock::now();
    VERIFIE(!flrt::system_window_close(excel, 300, ici));
    VERIFIE(ms_depuis(t) >= 290 && ms_depuis(t) < 1500);
    VERIFIE(!flrt::system_window_close(excel, 0, ici));   // sans attendre

    // Renommer : la fenêtre rendue porte le nouveau titre.
    const flrt::Window renamed = flrt::system_window_rename(excel, "Résultats", ici);
    VERIFIE(renamed.handle == excel.handle && renamed.title == "Résultats");
    std::string title, program, kind;
    flrt::system_window_title(renamed, title, program, kind, ici);
    VERIFIE(title == "Résultats" && program == "EXCEL.EXE" && kind == "XLMAIN");
    int32_t x = 0, y = 0, width = 0, height = 0;
    flrt::system_window_place(flrt::system_window_resize(flrt::system_window_move(renamed, 5, 6, ici), 700, 500, ici), x, y, width, height, ici);
    VERIFIE(x == 5 && y == 6 && width == 700 && height == 500);
    VERIFIE(contient(erreur([&] { flrt::system_window_resize(renamed, 0, 1, ici); }), "-13 taille impossible"));
    VERIFIE(flrt::system_window_show(renamed, "Agrandir", ici).handle == renamed.handle);
    flrt::system_window_state(renamed, exists, visible, minimized, maximized, active, ici);
    VERIFIE(maximized && !active);
    VERIFIE(flrt::system_window_front(renamed, ici));
    flrt::system_window_state(renamed, exists, visible, minimized, maximized, active, ici);
    VERIFIE(active);

    // Attendre une fenêtre : celle d'un programme qu'on vient de lancer, qui apparaît 150 ms plus tard.
    t = std::chrono::steady_clock::now();
    std::thread lance([] {
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
        faux::appear(30, fenetre("Rapport.pdf - Lecteur", "AcrobatSDIWindow", "C:\\Lecteur\\lecteur.exe", 30));
    });
    bool timedout = true;
    const flrt::Window pdf = flrt::system_window_wait("lecteur.exe", 5000, "program", "exact", false, timedout, ici);
    const long long waited = ms_depuis(t);
    lance.join();
    VERIFIE(!timedout && pdf.handle == H(30) && pdf.title == "Rapport.pdf - Lecteur");
    VERIFIE(waited >= 140 && waited < 1500);
    t = std::chrono::steady_clock::now();
    const flrt::Window absent = flrt::system_window_wait("Jamais", 200, "title", "contains", false, timedout, ici);
    VERIFIE(timedout && absent.handle == 0 && ms_depuis(t) >= 190 && ms_depuis(t) < 1200);
    VERIFIE(flrt::system_window_wait("Rapport", 0, "title", "start", false, timedout, ici).handle == H(30) && !timedout);

    // Attendre une touche : la première enfoncée après le début ; une touche déjà enfoncée ne compte qu'une fois
    // relâchée et enfoncée de nouveau.
    faux::input(false, false);
    faux::press(0x11, true);   // Ctrl, tenu depuis le début
    t = std::chrono::steady_clock::now();
    std::thread clavier([] {
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
        faux::press(0x11, false);
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
        faux::press(0x11, true);
    });
    std::string touche = flrt::system_key_wait(5000, timedout, ici);
    clavier.join();
    VERIFIE(touche == "Ctrl" && !timedout && ms_depuis(t) >= 290);
    faux::input(false, false);
    faux::press(0x41, true);   // A, tenu
    std::thread autre([] {
        std::this_thread::sleep_for(std::chrono::milliseconds(300));
        faux::press(0x0D, true);
    });
    touche = flrt::system_key_wait(-1, timedout, ici);   // sans fin
    autre.join();
    VERIFIE(touche == "Entrée" && !timedout);
    t = std::chrono::steady_clock::now();
    touche = flrt::system_key_wait(150, timedout, ici);   // rien de neuf : A et Entrée sont tenues
    VERIFIE(touche.empty() && timedout && ms_depuis(t) >= 140 && ms_depuis(t) < 1200);
    faux::input(false, false);
    VERIFIE(flrt::system_key_down("Échap", ici) == false);
    faux::press(0x1B, true);
    VERIFIE(flrt::system_key_down("Esc", ici));
    VERIFIE(erreur([&] { flrt::system_key_down("Bidule", ici); }) ==
            "-13 touche inconnue : « Bidule » (une lettre, un chiffre, F1 à F24, Entrée, Échap, Espace, Tab, Retour arrière, Suppr, Ctrl, Maj, "
            "Alt, Win, Haut, Bas, Gauche, Droite, Début, Fin, Page préc., Page suiv., Pavé 0 à Pavé 9…) [VI « Main », bloc n4]");

    // Taper un texte, avec une pause entre les caractères : chacun part seul ; CR LF reste ensemble.
    faux::input(false, false);
    t = std::chrono::steady_clock::now();
    flrt::system_type("é\r\n😀", 40, ici);
    VERIFIE(ms_depuis(t) >= 75 && faux::sendCalls() == 3);
    bool propre = false;
    VERIFIE(tape(faux::sent(), propre) == U"é\n😀" && propre);
    faux::input(false, false);
    flrt::system_type("abc", 0, ici);
    VERIFIE(faux::sendCalls() == 1);
    faux::input(false, false);
    flrt::system_press("Ctrl+Maj+Échap", "Appuyer", ici);
    VERIFIE(faux::sent().size() == 6);
    flrt::system_press("Alt", "Enfoncer", ici);
    VERIFIE(flrt::system_key_down("Alt", ici));
    flrt::system_press("Alt", "Relâcher", ici);
    VERIFIE(!flrt::system_key_down("Alt", ici));
    faux::input(false, false);
    flrt::system_click("Double-clic", ici);
    VERIFIE(faux::sent().size() == 4);
    flrt::system_mouse_move(12, 34, ici);
    int32_t mx = 0, my = 0;
    bool left = true, right = true, middle = true;
    flrt::system_mouse(mx, my, left, right, middle, ici);
    VERIFIE(mx == 12 && my == 34 && !left && !right && !middle);
    flrt::system_wheel(-2, ici);
    VERIFIE(faux::sent().size() == 5);
    faux::input(true, false);
    VERIFIE(contient(erreur([&] { flrt::system_type("x", 0, ici); }), "-13 Windows a refusé la saisie simulée"));
    faux::input(false, false);

    // Ce PC, par les blocs
    std::string name, user, os;
    bool sousWindows = false;
    flrt::system_pc(name, user, os, sousWindows, ici);
    VERIFIE(name == "PC-MESURES" && user == "Jérôme" && sousWindows);
    int32_t sw = 0, sh = 0, count = 0, scale = 0;
    flrt::system_screen(sw, sh, count, scale, ici);
    VERIFIE(sw == 2560 && sh == 1440 && count == 2);
    double total = 0, available = 0;
    VERIFIE(erreur([&] { flrt::system_disk("Q:\\", total, available, ici); }) == "-13 le chemin « Q:\\ » n'existe pas [VI « Main », bloc n4]");
    processus_refermes();
}

int main(int argc, char** argv)
{
    const std::string seul = argc > 1 ? argv[1] : "";
    faux::ancien = argc > 2 && std::string(argv[2]) == "ancien";
    if (seul.empty() || seul == "tout" || seul == "pc") pc();
    if (seul.empty() || seul == "tout" || seul == "ecran") ecran();
    if (seul.empty() || seul == "tout" || seul == "touches") touches();
    if (seul.empty() || seul == "tout" || seul == "texte") texte();
    if (seul.empty() || seul == "tout" || seul == "souris") souris();
    if (seul.empty() || seul == "tout" || seul == "fenetres") fenetres();
    if (seul.empty() || seul == "tout" || seul == "premier_plan") premier_plan();
    if (seul.empty() || seul == "tout" || seul == "attentes") attentes();
    const std::vector<std::string> fautes = faux::faults();
    for (const std::string& f : fautes) std::printf("faute : %s\n", f.c_str());
    if (!fautes.empty()) return 1;
    std::printf("ok (%d vérifications)\n", g_checks.load());
    return 0;
}
