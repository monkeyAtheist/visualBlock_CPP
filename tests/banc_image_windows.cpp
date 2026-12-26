// banc_image_windows.cpp — la branche Windows de image_transport.cpp (la famille Image, 0.50), exécutée sous Linux contre
// un faux Windows : deux écrans (le second à gauche du principal), l'échelle à 125 %, des fenêtres qui se recouvrent, une
// fenêtre que dessine la carte graphique, une autre qui ne sait pas se dessiner ailleurs, une fenêtre réduite, une
// fermée ; la visionneuse et COM.
//
// Les doublures reproduisent le comportement documenté de Windows : tant que le programme n'est pas attentif à
// l'échelle, GetSystemMetrics rend des tailles réduites ; GetDIBits refuse une image encore choisie dans un contexte ;
// PrintWindow dessine la fenêtre entière, bordures invisibles comprises, et ne sait dessiner une fenêtre de la carte
// graphique qu'avec PW_RENDERFULLCONTENT, que Windows 7 ne connaît pas ; ShellExecuteEx dit son échec par GetLastError.
//
// Le faux Windows surveille aussi la discipline de qui l'appelle : un contexte ou une image jamais rendus, une image
// détruite alors qu'elle est encore choisie, une bibliothèque chargée sans le chemin du système, COM ouvert et jamais
// refermé… autant de fautes qu'il compte, et que le banc veut à zéro.
//
//   g++ -std=c++17 -I resources -I tests/winstub tests/banc_image_windows.cpp resources/image_codecs.cpp -o banc && ./banc [partie] [ancien]
//
// « ancien » : un Windows 7, sans SetProcessDpiAwarenessContext ni PW_RENDERFULLCONTENT, et sans dwmapi.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <map>
#include <set>
#include <string>
#include <vector>

#define _WIN32 1
#include "image_transport.cpp"
#undef _WIN32

// ====================================================================================================
// Le faux Windows
// ====================================================================================================

namespace faux {

bool ancien = false;
std::vector<std::string> g_faults;
DWORD g_error = 0;

void fault(const std::string& what) { g_faults.push_back(what); }

// Les écrans : le principal, 1920 × 1080 en (0, 0) ; le second, 1280 × 1024, à sa gauche. L'échelle : 125 %.
bool g_aware = false;
int g_awareCalls = 0;
bool inScreens(long x, long y) { return (x >= 0 && x < 1920 && y >= 0 && y < 1080) || (x >= -1280 && x < 0 && y >= 0 && y < 1024); }

// Les fenêtres : leur cadre entier (GetWindowRect), bordures invisibles de 7 pixels à gauche, à droite et en bas
// comprises ; leur couleur ; leur sorte.
enum class Sorte { Normale, CarteGraphique, Muette };
struct Fenetre {
    RECT outer;
    std::uint8_t r, g, b;
    Sorte sorte = Sorte::Normale;
    bool alive = true, iconic = false;
};
std::map<HWND, Fenetre> g_windows;
std::vector<HWND> g_z;   // de la plus en avant à la plus en arrière

HWND handle(int n) { return reinterpret_cast<HWND>(static_cast<std::uintptr_t>(0x10000 + n * 0x10)); }

// Ce qu'une fenêtre montre en (wx, wy), depuis le coin de son cadre entier ; noir dans ses bordures invisibles.
std::uint32_t windowPixel(const Fenetre& f, long wx, long wy)
{
    const long w = f.outer.right - f.outer.left, h = f.outer.bottom - f.outer.top;
    if (wx < 7 || wx >= w - 7 || wy >= h - 7) return 0;
    return (std::uint32_t(f.r ^ (wx & 0x0F)) << 16) | (std::uint32_t(f.g ^ (wy & 0x0F)) << 8) | f.b;
}

// Ce que l'écran montre en (x, y) : la fenêtre la plus en avant, ou le bureau ; noir hors des écrans. BGRX, le X au hasard.
std::uint32_t screenPixel(long x, long y)
{
    if (!inScreens(x, y)) return 0x5A000000u;
    for (HWND h : g_z) {
        const Fenetre& f = g_windows[h];
        if (!f.alive || f.iconic) continue;
        if (x >= f.outer.left + 7 && x < f.outer.right - 7 && y >= f.outer.top && y < f.outer.bottom - 7)
            return 0x5A000000u | windowPixel(f, x - f.outer.left, y - f.outer.top);
    }
    return 0x5A000000u | (std::uint32_t((x * 3 + y) & 0xFF) << 16) | (std::uint32_t((x + 2 * y) & 0xFF) << 8) | std::uint32_t((x ^ y) & 0xFF);
}

// Les objets de GDI.
struct Bitmap {
    int w = 0, h = 0;
    std::vector<std::uint32_t> px;   // BGRX, de haut en bas
    HDC selectedIn = nullptr;
};
struct Dc {
    bool screen = false;
    HGDIOBJ selected = nullptr;
};
const HGDIOBJ kStock = reinterpret_cast<HGDIOBJ>(static_cast<std::uintptr_t>(0x5700));
std::map<HDC, Dc> g_dcs;
std::map<HBITMAP, Bitmap> g_bitmaps;
std::uintptr_t g_next = 0x100000;
int g_getDc = 0, g_releaseDc = 0, g_bitblts = 0, g_prints = 0;
DWORD g_bltFlags = 0;
std::vector<UINT> g_printFlags;
long g_maxPixels = 40000000;   // au-delà, CreateCompatibleBitmap échoue (la mémoire graphique)

// La visionneuse et COM.
std::vector<std::wstring> g_opened;
int g_comInit = 0, g_comUninit = 0;
LONG g_comResult = 0;   // ce que rend CoInitializeEx
DWORD g_shellError = 0;
std::vector<std::wstring> g_loaded;

std::string narrow(const std::wstring& w)
{
    std::string s;
    for (wchar_t c : w) {
        const std::uint32_t u = static_cast<std::uint32_t>(c);
        if (u < 0x80) s += static_cast<char>(u);
        else if (u < 0x800) {
            s += static_cast<char>(0xC0 | (u >> 6));
            s += static_cast<char>(0x80 | (u & 0x3F));
        } else {
            s += static_cast<char>(0xE0 | (u >> 12));
            s += static_cast<char>(0x80 | ((u >> 6) & 0x3F));
            s += static_cast<char>(0x80 | (u & 0x3F));
        }
    }
    return s;
}

// Ce qu'un scénario laisse au suivant : rien, sauf l'attention à l'échelle, qui vaut pour tout le processus.
void reset()
{
    g_printFlags.clear();
    g_windows.clear();
    g_z.clear();
    g_opened.clear();
    g_comResult = 0;
    g_shellError = 0;
}

}  // namespace faux

using namespace faux;

// --- Les doublures -----------------------------------------------------------------------------------------------------

DWORD GetLastError() { return g_error; }

int MultiByteToWideChar(UINT cp, DWORD, LPCCH s, int n, LPWSTR out, int size)
{
    if (cp != CP_UTF8) fault("MultiByteToWideChar sans CP_UTF8");
    std::wstring w;
    for (int i = 0; i < n;) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        std::uint32_t u = c;
        int len = 1;
        if (c >= 0xF0) {
            len = 4;
            u = c & 0x07;
        } else if (c >= 0xE0) {
            len = 3;
            u = c & 0x0F;
        } else if (c >= 0xC0) {
            len = 2;
            u = c & 0x1F;
        }
        for (int k = 1; k < len && i + k < n; ++k) u = (u << 6) | (static_cast<unsigned char>(s[i + k]) & 0x3F);
        if (u >= 0x10000) {
            u -= 0x10000;
            w += static_cast<wchar_t>(0xD800 + (u >> 10));
            w += static_cast<wchar_t>(0xDC00 + (u & 0x3FF));
        } else w += static_cast<wchar_t>(u);
        i += len;
    }
    if (out && size >= static_cast<int>(w.size())) std::wmemcpy(out, w.data(), w.size());
    return static_cast<int>(w.size());
}

UINT GetSystemDirectoryW(LPWSTR buffer, UINT size)
{
    const std::wstring dir = L"C:\\Windows\\system32";
    if (size <= dir.size()) return static_cast<UINT>(dir.size() + 1);
    std::wmemcpy(buffer, dir.c_str(), dir.size() + 1);
    return static_cast<UINT>(dir.size());
}

static const HMODULE kUser32 = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x7100));
static const HMODULE kDwm = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x7200));
static const HMODULE kOle = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x7300));

HMODULE GetModuleHandleW(LPCWSTR name)
{
    if (std::wstring(name) == L"user32.dll") return kUser32;
    fault("GetModuleHandleW inattendu : " + narrow(name));
    return nullptr;
}

HMODULE LoadLibraryW(LPCWSTR path)
{
    const std::wstring p(path);
    g_loaded.push_back(p);
    if (p.rfind(L"C:\\Windows\\system32\\", 0) != 0) fault("bibliothèque chargée sans le chemin du système : " + narrow(p));
    if (p == L"C:\\Windows\\system32\\dwmapi.dll") return ancien ? nullptr : kDwm;
    if (p == L"C:\\Windows\\system32\\ole32.dll") return kOle;
    return nullptr;
}

static BOOL WINAPI fakeSetContext(HANDLE context)
{
    ++g_awareCalls;
    if (reinterpret_cast<std::intptr_t>(context) != -4) fault("contexte d'échelle inattendu");
    if (g_aware) return FALSE;   // déjà réglé : Windows refuse
    g_aware = true;
    return TRUE;
}

static LONG WINAPI fakeDwmGet(HWND h, DWORD attribute, void* value, DWORD size)
{
    if (attribute != 9 || size != sizeof(RECT)) return -1;
    const auto w = g_windows.find(h);
    if (w == g_windows.end()) return -1;
    RECT r = w->second.outer;
    r.left += 7;
    r.right -= 7;
    r.bottom -= 7;
    std::memcpy(value, &r, sizeof r);
    return 0;
}

static LONG WINAPI fakeCoInit(void* reserved, DWORD flags)
{
    if (reserved) fault("CoInitializeEx : réservé non nul");
    if ((flags & 0x2) == 0) fault("CoInitializeEx sans COINIT_APARTMENTTHREADED");
    ++g_comInit;
    return g_comResult;
}

static void WINAPI fakeCoUninit() { ++g_comUninit; }

FARPROC GetProcAddress(HMODULE module, LPCSTR name)
{
    const std::string n(name);
    if (module == kUser32 && n == "SetProcessDpiAwarenessContext")
        return ancien ? nullptr : reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(&fakeSetContext));
    if (module == kDwm && n == "DwmGetWindowAttribute") return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(&fakeDwmGet));
    if (module == kOle && n == "CoInitializeEx") return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(&fakeCoInit));
    if (module == kOle && n == "CoUninitialize") return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(&fakeCoUninit));
    fault("GetProcAddress inattendu : " + n);
    return nullptr;
}

BOOL SetProcessDPIAware()
{
    ++g_awareCalls;
    if (!ancien) fault("SetProcessDPIAware alors que SetProcessDpiAwarenessContext existe");
    if (g_aware) return FALSE;
    g_aware = true;
    return TRUE;
}

int GetSystemMetrics(int index)
{
    // Tant que le programme n'est pas attentif à l'échelle, Windows lui montre des pixels agrandis de 125 %.
    const auto scaled = [](int v) { return g_aware ? v : v * 4 / 5; };
    switch (index) {
        case 0: return scaled(1920);   // SM_CXSCREEN
        case 1: return scaled(1080);   // SM_CYSCREEN
        case SM_XVIRTUALSCREEN: return scaled(-1280);
        case SM_YVIRTUALSCREEN: return 0;
        case SM_CXVIRTUALSCREEN: return scaled(3200);
        case SM_CYVIRTUALSCREEN: return scaled(1080);
        default: fault("GetSystemMetrics inattendu : " + std::to_string(index)); return 0;
    }
}

BOOL IsWindow(HWND h)
{
    const auto w = g_windows.find(h);
    return w != g_windows.end() && w->second.alive;
}

BOOL IsIconic(HWND h) { return IsWindow(h) && g_windows[h].iconic; }

BOOL GetWindowRect(HWND h, LPRECT r)
{
    if (!IsWindow(h)) return FALSE;
    *r = g_windows[h].outer;
    if (!g_aware) fault("GetWindowRect avant d'être attentif à l'échelle");
    return TRUE;
}

HDC GetDC(HWND h)
{
    if (h != nullptr) fault("GetDC d'une fenêtre : le banc n'attend que l'écran");
    ++g_getDc;
    const HDC dc = reinterpret_cast<HDC>(g_next++);
    g_dcs[dc].screen = true;
    return dc;
}

int ReleaseDC(HWND, HDC dc)
{
    const auto d = g_dcs.find(dc);
    if (d == g_dcs.end() || !d->second.screen) {
        fault("ReleaseDC d'un contexte qui n'est pas celui de l'écran");
        return 0;
    }
    ++g_releaseDc;
    g_dcs.erase(d);
    return 1;
}

HDC CreateCompatibleDC(HDC dc)
{
    if (!g_dcs.count(dc) || !g_dcs[dc].screen) fault("CreateCompatibleDC d'un contexte inconnu");
    const HDC mem = reinterpret_cast<HDC>(g_next++);
    g_dcs[mem].selected = kStock;
    return mem;
}

HBITMAP CreateCompatibleBitmap(HDC dc, int w, int h)
{
    if (!g_dcs.count(dc) || !g_dcs[dc].screen) fault("CreateCompatibleBitmap d'un contexte qui n'est pas l'écran (il serait monochrome)");
    if (w <= 0 || h <= 0 || static_cast<long>(w) * h > g_maxPixels) return nullptr;
    const HBITMAP b = reinterpret_cast<HBITMAP>(g_next++);
    Bitmap& bm = g_bitmaps[b];
    bm.w = w;
    bm.h = h;
    bm.px.assign(static_cast<std::size_t>(w) * static_cast<std::size_t>(h), 0x77777777u);
    return b;
}

HGDIOBJ SelectObject(HDC dc, HGDIOBJ obj)
{
    const auto d = g_dcs.find(dc);
    if (d == g_dcs.end() || d->second.screen) {
        fault("SelectObject sur un contexte inconnu");
        return nullptr;
    }
    const HGDIOBJ old = d->second.selected;
    if (obj != kStock) {
        const auto b = g_bitmaps.find(reinterpret_cast<HBITMAP>(obj));
        if (b == g_bitmaps.end()) {
            fault("SelectObject d'une image inconnue");
            return nullptr;
        }
        if (b->second.selectedIn && b->second.selectedIn != dc) fault("une image choisie dans deux contextes");
        b->second.selectedIn = dc;
    }
    if (old != kStock && old != obj) g_bitmaps[reinterpret_cast<HBITMAP>(old)].selectedIn = nullptr;
    d->second.selected = obj;
    return old;
}

BOOL DeleteObject(HGDIOBJ obj)
{
    const auto b = g_bitmaps.find(reinterpret_cast<HBITMAP>(obj));
    if (b == g_bitmaps.end()) {
        fault("DeleteObject d'une image inconnue");
        return FALSE;
    }
    if (b->second.selectedIn) fault("DeleteObject d'une image encore choisie dans un contexte");
    g_bitmaps.erase(b);
    return TRUE;
}

BOOL DeleteDC(HDC dc)
{
    const auto d = g_dcs.find(dc);
    if (d == g_dcs.end() || d->second.screen) {
        fault("DeleteDC d'un contexte inconnu, ou de l'écran (qui se rend par ReleaseDC)");
        return FALSE;
    }
    if (d->second.selected != kStock) fault("DeleteDC sans avoir remis l'objet d'origine");
    g_dcs.erase(d);
    return TRUE;
}

// L'image choisie dans un contexte de mémoire.
static Bitmap* selectedBitmap(HDC dc)
{
    const auto d = g_dcs.find(dc);
    if (d == g_dcs.end() || d->second.screen || d->second.selected == kStock) return nullptr;
    return &g_bitmaps[reinterpret_cast<HBITMAP>(d->second.selected)];
}

BOOL BitBlt(HDC dst, int x, int y, int w, int h, HDC src, int sx, int sy, DWORD rop)
{
    ++g_bitblts;
    g_bltFlags = rop;
    Bitmap* bm = selectedBitmap(dst);
    if (!bm || !g_dcs.count(src) || !g_dcs[src].screen) {
        fault("BitBlt hors d'une image choisie, ou d'une autre source que l'écran");
        return FALSE;
    }
    if ((rop & 0x00FFFFFF) != SRCCOPY) fault("BitBlt sans SRCCOPY");
    if (!g_aware) fault("BitBlt avant d'être attentif à l'échelle");
    for (int yy = 0; yy < h; ++yy)
        for (int xx = 0; xx < w; ++xx)
            if (x + xx >= 0 && x + xx < bm->w && y + yy >= 0 && y + yy < bm->h)
                bm->px[static_cast<std::size_t>(y + yy) * static_cast<std::size_t>(bm->w) + static_cast<std::size_t>(x + xx)] = screenPixel(sx + xx, sy + yy);
    return TRUE;
}

BOOL PrintWindow(HWND h, HDC dc, UINT flags)
{
    ++g_prints;
    g_printFlags.push_back(flags);
    Bitmap* bm = selectedBitmap(dc);
    if (!bm || !IsWindow(h)) return FALSE;
    const Fenetre& f = g_windows[h];
    if (flags == 2 && ancien) return FALSE;   // Windows 7 ne connaît pas PW_RENDERFULLCONTENT
    if (f.sorte == Sorte::Muette) return FALSE;
    const bool full = flags == 2;
    for (int y = 0; y < bm->h; ++y)
        for (int x = 0; x < bm->w; ++x)
            bm->px[static_cast<std::size_t>(y) * static_cast<std::size_t>(bm->w) + static_cast<std::size_t>(x)] =
                0x5A000000u | (f.sorte == Sorte::CarteGraphique && !full ? 0u : windowPixel(f, x, y));
    return TRUE;
}

int GetDIBits(HDC dc, HBITMAP b, UINT start, UINT lines, LPVOID bits, LPBITMAPINFO info, UINT usage)
{
    const auto bm = g_bitmaps.find(b);
    if (bm == g_bitmaps.end() || !g_dcs.count(dc)) {
        fault("GetDIBits d'une image ou d'un contexte inconnu");
        return 0;
    }
    if (bm->second.selectedIn) {   // « The bitmap … must not be selected into a device context »
        fault("GetDIBits d'une image encore choisie dans un contexte");
        return 0;
    }
    const BITMAPINFOHEADER& hd = info->bmiHeader;
    if (hd.biSize != sizeof(BITMAPINFOHEADER) || hd.biBitCount != 32 || hd.biCompression != BI_RGB || hd.biPlanes != 1 || usage != DIB_RGB_COLORS ||
        hd.biWidth != bm->second.w || hd.biHeight != -bm->second.h || start != 0 || lines != static_cast<UINT>(bm->second.h)) {
        fault("GetDIBits : en-tête inattendu");
        return 0;
    }
    std::memcpy(bits, bm->second.px.data(), bm->second.px.size() * 4);
    return static_cast<int>(lines);
}

BOOL ShellExecuteExW(SHELLEXECUTEINFOW* info)
{
    if (info->cbSize != sizeof(SHELLEXECUTEINFOW)) fault("ShellExecuteExW : cbSize");
    if ((info->fMask & SEE_MASK_NOASYNC) == 0) fault("ShellExecuteExW sans SEE_MASK_NOASYNC : COM serait rendu trop tôt");
    if (g_comInit == g_comUninit) fault("ShellExecuteExW sans COM ouvert sur ce fil");
    if (!info->lpVerb || std::wstring(info->lpVerb) != L"open") fault("ShellExecuteExW : verbe inattendu");
    if (info->nShow != SW_SHOWNORMAL) fault("ShellExecuteExW : nShow inattendu");
    g_opened.push_back(info->lpFile);
    if (g_shellError) {
        g_error = g_shellError;
        return FALSE;
    }
    return TRUE;
}

// ====================================================================================================
// Le banc
// ====================================================================================================

static std::atomic<int> g_checks{0};
#define VERIFIE(c)                                                                     \
    do {                                                                               \
        ++g_checks;                                                                    \
        if (!(c)) {                                                                    \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);                       \
            for (const std::string& f_ : faux::g_faults) std::printf("  faute : %s\n", f_.c_str()); \
            std::fflush(stdout);                                                       \
            std::_Exit(1);                                                             \
        }                                                                              \
    } while (0)

using namespace fl::img;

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

// Le pixel (x, y) d'une capture, en 0xRRGGBB ; l'alpha à part.
static std::uint32_t rgb(const Raster& r, int x, int y)
{
    const std::uint8_t* p = &r.rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(r.width) + static_cast<std::size_t>(x)) * 4];
    return (std::uint32_t(p[0]) << 16) | (std::uint32_t(p[1]) << 8) | p[2];
}
static bool opaque(const Raster& r)
{
    for (std::size_t i = 3; i < r.rgba.size(); i += 4)
        if (r.rgba[i] != 255) return false;
    return true;
}

// Tout ce qui a été pris a été rendu.
static void rendu()
{
    VERIFIE(g_dcs.empty());
    VERIFIE(g_bitmaps.empty());
    VERIFIE(g_getDc == g_releaseDc);
}

static void ecran()
{
    reset();
    const Raster r = captureScreen(false);
    // L'écran principal en vrais pixels : le programme s'est déclaré attentif à l'échelle avant de le mesurer.
    VERIFIE(r.width == 1920 && r.height == 1080 && g_aware && g_awareCalls == 1);
    VERIFIE(rgb(r, 0, 0) == (screenPixel(0, 0) & 0xFFFFFF) && rgb(r, 1919, 1079) == (screenPixel(1919, 1079) & 0xFFFFFF));
    VERIFIE(rgb(r, 1000, 500) == (screenPixel(1000, 500) & 0xFFFFFF));
    VERIFIE(opaque(r));   // l'octet X de GDI n'est pas une transparence
    VERIFIE((g_bltFlags & CAPTUREBLT) != 0);   // les fenêtres en couches (infobulles, menus) comprises
    rendu();
    // Tous les écrans : le bureau virtuel, qui commence à gauche du principal. Le coin du second écran sous le principal :
    // noir (hors des écrans).
    const Raster all = captureScreen(true);
    VERIFIE(all.width == 3200 && all.height == 1080 && g_awareCalls == 1);
    VERIFIE(rgb(all, 0, 0) == (screenPixel(-1280, 0) & 0xFFFFFF) && rgb(all, 1280, 0) == (screenPixel(0, 0) & 0xFFFFFF));
    VERIFIE(rgb(all, 10, 1050) == 0 && opaque(all));
    rendu();
}

static void zone()
{
    reset();
    // Une zone à cheval sur le bord du bureau : ce qui sort des écrans est noir.
    const Raster r = captureZone(-1290, -5, 30, 20);
    VERIFIE(r.width == 30 && r.height == 20 && g_aware);
    VERIFIE(rgb(r, 0, 0) == 0 && rgb(r, 9, 4) == 0 && rgb(r, 10, 5) == (screenPixel(-1280, 0) & 0xFFFFFF));
    VERIFIE(rgb(r, 29, 19) == (screenPixel(-1261, 14) & 0xFFFFFF) && opaque(r));
    rendu();
    VERIFIE(echoue([] { captureZone(0, 0, 0, 5); }) == "la zone 0 × 5 est vide : largeur et hauteur d'au moins 1 pixel");
    VERIFIE(echoue([] { captureZone(0, 0, 70000, 5); }).find("ne convient pas à une image") != std::string::npos);
    // La mémoire graphique manque : l'erreur le dit, et rien ne reste pris.
    VERIFIE(echoue([] { captureZone(0, 0, 8000, 8000); }) == "pas assez de mémoire graphique pour une capture de 8000 × 8000 pixels");
    rendu();
}

static void fenetres()
{
    reset();
    // A, recouverte en partie par B ; C, que dessine la carte graphique ; D, qui ne sait pas se dessiner ailleurs ; E,
    // réduite ; F, fermée.
    const HWND a = handle(1), b = handle(2), c = handle(3), d = handle(4), e = handle(5), f = handle(6);
    g_windows[a] = {RECT{100, 100, 514, 407}, 0x40, 0x80, 0xC0};
    g_windows[b] = {RECT{300, 200, 714, 607}, 0xA0, 0x20, 0x10};
    g_windows[c] = {RECT{800, 100, 1014, 307}, 0x10, 0xF0, 0x30, Sorte::CarteGraphique};
    g_windows[d] = {RECT{900, 500, 1114, 707}, 0x55, 0x66, 0x77, Sorte::Muette};
    g_windows[e] = {RECT{0, 0, 300, 300}, 1, 2, 3, Sorte::Normale, true, true};
    g_windows[f] = {RECT{0, 0, 300, 300}, 1, 2, 3, Sorte::Normale, false};
    g_z = {b, a, c, d, e, f};
    // A, même là où B la recouvre : son cadre visible (sans les bordures invisibles de 7 pixels), dessiné par elle.
    const Raster ra = captureWindow(reinterpret_cast<std::uintptr_t>(a), "Mesures");
    const bool dwm = !ancien;
    VERIFIE(ra.width == (dwm ? 400 : 414) && ra.height == (dwm ? 300 : 307));
    const int dx = dwm ? 7 : 0;
    VERIFIE(rgb(ra, 0 + (dwm ? 0 : 7), 0) == windowPixel(g_windows[a], 7, 0));
    VERIFIE(rgb(ra, 300 - dx, 200) == windowPixel(g_windows[a], 300, 200));   // sous B, à l'écran
    VERIFIE(screenPixel(100 + 300, 100 + 200) != (0x5A000000u | windowPixel(g_windows[a], 300, 200)));
    VERIFIE(opaque(ra) && g_printFlags.size() == (ancien ? 2u : 1u) && g_printFlags[0] == 2);
    rendu();
    // C : PW_RENDERFULLCONTENT la dessine ; Windows 7 ne sait pas, et elle reste noire (sa limite connue).
    g_printFlags.clear();
    const Raster rc = captureWindow(reinterpret_cast<std::uintptr_t>(c), "Navigateur");
    VERIFIE(rc.width == (dwm ? 200 : 214) && rgb(rc, 20, 20) == (ancien ? 0u : windowPixel(g_windows[c], 20 + dx, 20)));
    rendu();
    // D : PrintWindow échoue ; ce que l'écran en montre, à sa place.
    const int blts = g_bitblts;
    const Raster rd = captureWindow(reinterpret_cast<std::uintptr_t>(d), "Ancienne application");
    VERIFIE(g_bitblts == blts + 1 && rgb(rd, 50, 50) == (screenPixel(900 + 50 + dx, 500 + 50) & 0xFFFFFF));
    rendu();
    // Réduite, fermée : l'erreur le dit.
    VERIFIE(echoue([&] { captureWindow(reinterpret_cast<std::uintptr_t>(e), "Calculatrice"); }) ==
            "la fenêtre « Calculatrice » est réduite dans la barre des tâches : rien à capturer (« Réduire ou agrandir la fenêtre » la rend à l'écran)");
    VERIFIE(echoue([&] { captureWindow(reinterpret_cast<std::uintptr_t>(f), ""); }) == "la fenêtre n'existe plus : son programme l'a fermée");
    VERIFIE(echoue([&] { captureWindow(0x999999, "Fantôme"); }) == "la fenêtre « Fantôme » n'existe plus : son programme l'a fermée");
    rendu();
    for (const std::wstring& l : g_loaded) VERIFIE(l.rfind(L"C:\\Windows\\system32\\", 0) == 0);
}

static void visionneuse()
{
    reset();
    const int init = g_comInit;
    openViewer("C:\\Users\\Jérôme\\AppData\\Local\\Temp\\filaire-Mire n°1-1.png");
    VERIFIE(g_opened.size() == 1 && g_opened[0] == L"C:\\Users\\J\u00e9r\u00f4me\\AppData\\Local\\Temp\\filaire-Mire n\u00b01-1.png");
    VERIFIE(g_comInit == init + 1 && g_comUninit == g_comInit);   // COM ouvert puis refermé sur ce fil
    // COM déjà ouvert autrement sur ce fil (RPC_E_CHANGED_MODE) : ShellExecuteEx s'en contente, et rien n'est refermé.
    g_comResult = static_cast<LONG>(static_cast<std::int32_t>(0x80010106u));   // un HRESULT : 32 bits, négatif
    const int uninit = g_comUninit;
    openViewer("C:\\x.png");
    VERIFIE(g_comUninit == uninit);
    g_comUninit = g_comInit;   // le banc rééquilibre son propre compte
    g_comResult = 1;           // S_FALSE : déjà ouvert de même ; à refermer quand même
    openViewer("C:\\y.png");
    VERIFIE(g_comUninit == g_comInit);
    // Les échecs, dits par GetLastError.
    g_comResult = 0;
    g_shellError = ERROR_NO_ASSOCIATION;
    VERIFIE(echoue([] { openViewer("C:\\Temp\\a.png"); }) == "aucun programme n'est associé aux images PNG dans Windows : l'image est écrite dans « C:\\Temp\\a.png »");
    g_shellError = ERROR_CANCELLED;
    VERIFIE(echoue([] { openViewer("C:\\Temp\\a.png"); }) == "l'ouverture de « C:\\Temp\\a.png » a été annulée");
    g_shellError = 5;
    VERIFIE(echoue([] { openViewer("C:\\Temp\\a.png"); }) == "Windows n'a pas pu ouvrir « C:\\Temp\\a.png » (erreur 5)");
    VERIFIE(g_comUninit == g_comInit);
}

int main(int argc, char** argv)
{
    const std::string seul = argc > 1 ? argv[1] : "";
    faux::ancien = argc > 2 && std::string(argv[2]) == "ancien";
    try {
        if (seul.empty() || seul == "tout" || seul == "ecran") ecran();
        if (seul.empty() || seul == "tout" || seul == "zone") zone();
        if (seul.empty() || seul == "tout" || seul == "fenetres") fenetres();
        if (seul.empty() || seul == "tout" || seul == "visionneuse") visionneuse();
    } catch (const Failure& e) {   // une erreur qu'aucun scénario n'attendait : les fautes la précèdent souvent
        std::printf("échec : erreur inattendue : %s\n", e.what());
        for (const std::string& f : faux::g_faults) std::printf("faute : %s\n", f.c_str());
        return 1;
    }
    for (const std::string& f : faux::g_faults) std::printf("faute : %s\n", f.c_str());
    if (!faux::g_faults.empty()) return 1;
    std::printf("ok (%d vérifications)\n", g_checks.load());
    return 0;
}
