// image_transport.cpp — l'écran et la visionneuse d'un programme (Filaire 0.50). Voir image_transport.h.
//
// Sous Windows : user32 et gdi32 (la capture), shell32 (la visionneuse) ; et, cherchées à la demande pour ne rien
// exiger d'un Windows plus ancien, dwmapi (le cadre visible d'une fenêtre, sans ses bordures invisibles) et ole32
// (COM, que ShellExecuteEx demande). Ailleurs : xdg-open (Linux) ou open (macOS) pour la visionneuse ; pas de capture.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "image_transport.h"

#include <cstdint>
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
#include <shellapi.h>
#if defined(_MSC_VER)
// Avec MSVC, les bibliothèques se demandent ici ; MinGW les reçoit en ligne de commande (-lgdi32 -luser32 -lshell32).
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "gdi32.lib")
#pragma comment(lib, "shell32.lib")
#endif
#else
#include <cerrno>
#include <spawn.h>
#include <sys/types.h>
#include <sys/wait.h>
extern char** environ;
#endif

namespace fl::img {

namespace {

[[noreturn]] void fail(const std::string& message) { throw Failure(message); }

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

// Le programme voit les vrais pixels de chaque écran, quelle que soit l'échelle réglée dans Windows (comme la famille
// Système) : une capture a la taille réelle de l'écran.
void dpiAware()
{
    static const bool done = [] {
        using SetContext = BOOL(WINAPI*)(HANDLE);
        const auto set = symbol<SetContext>(GetModuleHandleW(L"user32.dll"), "SetProcessDpiAwarenessContext");
        // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 ; déjà réglé (par la famille Système) : le refus ne gêne pas.
        if (set && set(reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-4)))) return true;
        return SetProcessDPIAware() != 0;
    }();
    (void)done;
}

// Une image de width × height pixels, compatible avec l'écran, où capturer ; rendue au système quoi qu'il arrive.
class Canvas {
public:
    Canvas(int width, int height) : width_(width), height_(height)
    {
        screen_ = GetDC(nullptr);
        if (!screen_) fail("Windows refuse l'accès à l'écran : session verrouillée, ou programme lancé sans bureau (comme un service)");
        dc_ = CreateCompatibleDC(screen_);
        bitmap_ = dc_ ? CreateCompatibleBitmap(screen_, width, height) : nullptr;
        if (!bitmap_) {
            release();
            fail("pas assez de mémoire graphique pour une capture de " + std::to_string(width) + " × " + std::to_string(height) + " pixels");
        }
        old_ = SelectObject(dc_, bitmap_);
    }
    Canvas(const Canvas&) = delete;
    Canvas& operator=(const Canvas&) = delete;
    ~Canvas() { release(); }

    HDC screen() const { return screen_; }
    HDC dc() const { return dc_; }

    // Les pixels, en RVBA opaque. GetDIBits veut l'image hors de tout contexte : elle en sort d'abord.
    Raster pixels()
    {
        if (old_) {
            SelectObject(dc_, old_);
            old_ = nullptr;
        }
        BITMAPINFO info;
        ZeroMemory(&info, sizeof info);
        info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
        info.bmiHeader.biWidth = width_;
        info.bmiHeader.biHeight = -height_;   // de haut en bas
        info.bmiHeader.biPlanes = 1;
        info.bmiHeader.biBitCount = 32;
        info.bmiHeader.biCompression = BI_RGB;
        Raster r;
        r.width = width_;
        r.height = height_;
        r.rgba.resize(static_cast<std::size_t>(width_) * static_cast<std::size_t>(height_) * 4);
        if (GetDIBits(dc_, bitmap_, 0, static_cast<UINT>(height_), r.rgba.data(), &info, DIB_RGB_COLORS) != height_)
            fail("Windows n'a pas rendu les pixels de la capture");
        for (std::size_t i = 0; i < r.rgba.size(); i += 4) {   // BGRX vers RVBA
            const std::uint8_t b = r.rgba[i];
            r.rgba[i] = r.rgba[i + 2];
            r.rgba[i + 2] = b;
            r.rgba[i + 3] = 255;
        }
        return r;
    }

private:
    void release()
    {
        if (old_) SelectObject(dc_, old_);
        if (bitmap_) DeleteObject(bitmap_);
        if (dc_) DeleteDC(dc_);
        if (screen_) ReleaseDC(nullptr, screen_);
        old_ = nullptr;
        bitmap_ = nullptr;
        dc_ = nullptr;
        screen_ = nullptr;
    }

    int width_, height_;
    HDC screen_ = nullptr;
    HDC dc_ = nullptr;
    HBITMAP bitmap_ = nullptr;
    HGDIOBJ old_ = nullptr;
};

// Ce que l'écran montre dans ce rectangle (en coordonnées du bureau virtuel), fenêtres en couches comprises.
Raster screenArea(int x, int y, int width, int height)
{
    Canvas canvas(width, height);
    if (!BitBlt(canvas.dc(), 0, 0, width, height, canvas.screen(), x, y, SRCCOPY | CAPTUREBLT))
        fail("Windows a refusé la capture de l'écran : bureau sécurisé (contrôle de compte, écran de verrouillage) ou session déconnectée");
    return canvas.pixels();
}

#else
// ------------------------------------------------------------------------------------------------------------------
// Hors de Windows
// ------------------------------------------------------------------------------------------------------------------

[[noreturn]] void windowsOnly(const char* what) { throw Unsupported(what); }
#endif

}  // namespace

#if defined(_WIN32)
Raster captureScreen(bool allScreens)
{
    dpiAware();
    int x = 0, y = 0, width = 0, height = 0;
    if (allScreens) {
        x = GetSystemMetrics(SM_XVIRTUALSCREEN);
        y = GetSystemMetrics(SM_YVIRTUALSCREEN);
        width = GetSystemMetrics(SM_CXVIRTUALSCREEN);
        height = GetSystemMetrics(SM_CYVIRTUALSCREEN);
    } else {
        width = GetSystemMetrics(SM_CXSCREEN);
        height = GetSystemMetrics(SM_CYSCREEN);
    }
    if (width <= 0 || height <= 0) fail("Windows ne dit pas la taille de l'écran : programme lancé sans bureau (comme un service) ?");
    return screenArea(x, y, width, height);
}

Raster captureZone(std::int32_t x, std::int32_t y, std::int32_t width, std::int32_t height)
{
    if (width <= 0 || height <= 0) fail("la zone " + std::to_string(width) + " × " + std::to_string(height) + " est vide : largeur et hauteur d'au moins 1 pixel");
    const std::string bad = badSize(width, height);
    if (!bad.empty()) fail(bad);
    dpiAware();
    return screenArea(x, y, width, height);
}

Raster captureWindow(std::uint64_t handle, const std::string& title)
{
    dpiAware();
    const HWND h = reinterpret_cast<HWND>(static_cast<std::uintptr_t>(handle));
    const std::string name = title.empty() ? std::string("la fenêtre") : "la fenêtre « " + title + " »";
    if (!h || !IsWindow(h)) fail(name + " n'existe plus : son programme l'a fermée");
    if (IsIconic(h)) fail(name + " est réduite dans la barre des tâches : rien à capturer (« Réduire ou agrandir la fenêtre » la rend à l'écran)");
    RECT outer;
    if (!GetWindowRect(h, &outer)) fail(name + " n'existe plus : son programme l'a fermée");
    // Le cadre visible : depuis Windows 10, une fenêtre a des bordures invisibles (pour la saisir et la redimensionner),
    // comprises dans GetWindowRect ; dwmapi dit le cadre qu'on voit.
    RECT visible = outer;
    using Get = LONG(WINAPI*)(HWND, DWORD, void*, DWORD);   // DwmGetWindowAttribute, qui rend un HRESULT
    static const Get get = symbol<Get>(systemLibrary(L"dwmapi.dll"), "DwmGetWindowAttribute");
    RECT frame;
    if (get && get(h, 9 /* DWMWA_EXTENDED_FRAME_BOUNDS */, &frame, static_cast<DWORD>(sizeof frame)) == 0 && frame.right > frame.left &&
        frame.bottom > frame.top) {
        visible.left = frame.left > outer.left ? frame.left : outer.left;
        visible.top = frame.top > outer.top ? frame.top : outer.top;
        visible.right = frame.right < outer.right ? frame.right : outer.right;
        visible.bottom = frame.bottom < outer.bottom ? frame.bottom : outer.bottom;
        if (visible.right <= visible.left || visible.bottom <= visible.top) visible = outer;
    }
    const int width = static_cast<int>(outer.right - outer.left), height = static_cast<int>(outer.bottom - outer.top);
    if (width <= 0 || height <= 0) fail(name + " n'a pas de taille à l'écran : rien à capturer");
    const std::string bad = badSize(width, height);
    if (!bad.empty()) fail(name + " est trop grande : " + bad);
    Canvas canvas(width, height);
    // La fenêtre se dessine elle-même, même cachée derrière d'autres : PW_RENDERFULLCONTENT (Windows 8.1) sait le faire
    // pour les fenêtres que dessine la carte graphique (navigateurs, applications du Store) ; sinon, sans.
    bool drawn = PrintWindow(h, canvas.dc(), 2 /* PW_RENDERFULLCONTENT */) != 0;
    if (!drawn) drawn = PrintWindow(h, canvas.dc(), 0) != 0;
    if (!drawn) {   // elle ne sait pas se dessiner ailleurs : ce que l'écran en montre
        if (!BitBlt(canvas.dc(), 0, 0, width, height, canvas.screen(), static_cast<int>(outer.left), static_cast<int>(outer.top), SRCCOPY | CAPTUREBLT))
            fail("Windows a refusé la capture de " + name);
    }
    const Raster full = canvas.pixels();
    if (visible.left == outer.left && visible.top == outer.top && visible.right == outer.right && visible.bottom == outer.bottom) return full;
    return crop(full, static_cast<std::int32_t>(visible.left - outer.left), static_cast<std::int32_t>(visible.top - outer.top),
                static_cast<std::int32_t>(visible.right - visible.left), static_cast<std::int32_t>(visible.bottom - visible.top));
}

void openViewer(const std::string& path)
{
    // ShellExecuteEx peut confier le fichier à une extension du Shell, qui demande COM sur ce fil.
    using Init = LONG(WINAPI*)(void*, DWORD);   // CoInitializeEx, qui rend un HRESULT
    using Uninit = void(WINAPI*)();
    static const HMODULE ole = systemLibrary(L"ole32.dll");
    static const Init init = symbol<Init>(ole, "CoInitializeEx");
    static const Uninit uninit = symbol<Uninit>(ole, "CoUninitialize");
    const LONG com = init ? init(nullptr, 0x2 /* COINIT_APARTMENTTHREADED */ | 0x4 /* COINIT_DISABLE_OLE1DDE */) : -1;
    const std::wstring file = widen(path);
    SHELLEXECUTEINFOW info;
    ZeroMemory(&info, sizeof info);
    info.cbSize = sizeof info;
    info.fMask = SEE_MASK_NOASYNC;   // fini avant de rendre la main : le fil peut ensuite rendre COM
    info.lpVerb = L"open";
    info.lpFile = file.c_str();
    info.nShow = SW_SHOWNORMAL;
    const BOOL ok = ShellExecuteExW(&info);
    const DWORD error = ok ? 0 : GetLastError();
    if (com >= 0 && uninit) uninit();
    if (!ok) {
        if (error == ERROR_NO_ASSOCIATION)
            fail("aucun programme n'est associé aux images PNG dans Windows : l'image est écrite dans « " + path + " »");
        if (error == ERROR_CANCELLED) fail("l'ouverture de « " + path + " » a été annulée");
        fail("Windows n'a pas pu ouvrir « " + path + " » (erreur " + std::to_string(error) + ")");
    }
}
#else
Raster captureScreen(bool) { windowsOnly("la capture de l'écran ne se fait que sous Windows"); }
Raster captureZone(std::int32_t, std::int32_t, std::int32_t, std::int32_t) { windowsOnly("la capture de l'écran ne se fait que sous Windows"); }
Raster captureWindow(std::uint64_t, const std::string&) { windowsOnly("la capture d'une fenêtre ne se fait que sous Windows"); }

void openViewer(const std::string& path)
{
#if defined(__APPLE__)
    const char* opener = "open";
#else
    const char* opener = "xdg-open";
#endif
    // Le shell lance l'ouvreur en arrière-plan et rend la main aussitôt : le programme n'attend pas la visionneuse, et
    // ne laisse pas de processus zombie. Le chemin lui est passé comme argument, jamais dans le texte du script.
    std::string script = "command -v \"$0\" >/dev/null 2>&1 || exit 127; \"$0\" \"$1\" </dev/null >/dev/null 2>&1 &";
    std::string sh = "sh", dashC = "-c", program = opener, file = path;
    char* argv[] = {&sh[0], &dashC[0], &script[0], &program[0], &file[0], nullptr};
    pid_t pid = 0;
    const int spawned = posix_spawn(&pid, "/bin/sh", nullptr, nullptr, argv, environ);
    if (spawned != 0) fail("impossible de lancer /bin/sh pour ouvrir l'image (erreur " + std::to_string(spawned) + ")");
    int status = 0;
    while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
    }
    if (WIFEXITED(status) && WEXITSTATUS(status) == 127)
        fail(std::string(opener) + " est introuvable : ce système n'a pas de visionneuse à lancer (pas de bureau graphique ?) ; l'image est écrite dans « " + path + " »");
}
#endif

}  // namespace fl::img
