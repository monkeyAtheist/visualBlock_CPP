// g++.exe de substitution, pour les essais sous Wine : passe sa ligne de commande au compilateur croisé de Linux
// (x86_64-w64-mingw32-g++), que Wine sait lancer depuis un programme Windows. Les chemins « Z:\a\b » deviennent « /a/b »,
// ceux du disque C: (« C:\users\… », le cache du poste sous %LOCALAPPDATA%) le dossier qui le tient
// (WINEPREFIX/drive_c/users/…), les « \ » des « / » ; les chemins relatifs valent pour les deux mondes (le dossier
// courant est le même). Posé dans un dossier « mingw32 », il est le compilateur 32 bits (i686-w64-mingw32-g++).
#include <windows.h>
#include <cstdlib>
#include <string>
#include <utility>
#include <vector>

static std::wstring unixArg(std::wstring a, const std::wstring& driveC)
{
    // Chaque « Z:\ » ou « z:/ » de l'argument (même après -I, -o, =) : la racine d'Unix. Chaque « C:\ » : le dossier
    // d'Unix qui tient ce disque.
    for (std::size_t i = 0; i + 2 < a.size(); ++i) {
        if (a[i + 1] != L':' || (a[i + 2] != L'\\' && a[i + 2] != L'/')) continue;
        if (a[i] == L'Z' || a[i] == L'z') {
            a.erase(i, 2);
        } else if ((a[i] == L'C' || a[i] == L'c') && !driveC.empty()) {
            a.replace(i, 2, driveC);
            i += driveC.size() - 1;
        }
    }
    for (wchar_t& c : a)
        if (c == L'\\') c = L'/';
    return a;
}

static std::wstring quoted(const std::wstring& a)
{
    if (!a.empty() && a.find_first_of(L" \t\"") == std::wstring::npos) return a;
    std::wstring q = L"\"";
    for (const wchar_t c : a) {
        if (c == L'"') q += L'\\';
        q += c;
    }
    return q + L"\"";
}

int main()
{
    int argc = 0;
    wchar_t** argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    // Où sont le script et les fichiers d'état : GXX_SHIM_DIR, un dossier d'Unix (« /tmp/… »).
    wchar_t dir[400];
    if (!GetEnvironmentVariableW(L"GXX_SHIM_DIR", dir, 400)) return 126;
    const std::wstring unixDir = dir;
    std::wstring winDir = L"Z:" + unixDir;
    for (wchar_t& c : winDir)
        if (c == L'/') c = L'\\';
    wchar_t name[64];
    wsprintfW(name, L"st\\%lu_%lu", GetCurrentProcessId(), GetTickCount());
    const std::wstring statusWin = winDir + L"\\" + name;
    std::wstring statusUnix = unixDir + L"/" + name;
    for (wchar_t& c : statusUnix)
        if (c == L'\\') c = L'/';
    wchar_t own[400];
    const bool narrow = GetModuleFileNameW(nullptr, own, 400) && std::wstring(own).find(L"\\mingw32\\") != std::wstring::npos;
    const std::wstring script = winDir + (narrow ? L"\\run32.sh" : L"\\run.sh");
    std::wstring line = quoted(script) + L" " + quoted(statusUnix);
    // Le disque C: de ce Windows : WINEPREFIX/drive_c, que Wine laisse lire à ses programmes.
    wchar_t prefix[400];
    const std::wstring driveC = GetEnvironmentVariableW(L"WINEPREFIX", prefix, 400) ? std::wstring(prefix) + L"/drive_c" : std::wstring();
    for (int i = 1; i < argc; ++i) line += L" " + quoted(unixArg(argv[i], driveC));
    STARTUPINFOW si;
    ZeroMemory(&si, sizeof si);
    si.cb = sizeof si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&pi, sizeof pi);
    if (!CreateProcessW(script.c_str(), &line[0], nullptr, nullptr, TRUE, 0, nullptr, nullptr, &si, &pi)) return 127;
    // Le code de sortie, quand le script l'a écrit.
    for (;;) {
        const HANDLE f = CreateFileW(statusWin.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
        if (f != INVALID_HANDLE_VALUE) {
            char text[32] = {0};
            DWORD got = 0;
            ReadFile(f, text, 31, &got, nullptr);
            CloseHandle(f);
            DeleteFileW(statusWin.c_str());
            // Ce que le compilateur a écrit : recopié sur la sortie et la sortie d'erreur de ce programme.
            const std::pair<const wchar_t*, DWORD> flux[] = {{L".out", STD_OUTPUT_HANDLE}, {L".err", STD_ERROR_HANDLE}};
            for (const auto& fl : flux) {
                const std::wstring path = statusWin + fl.first;
                const HANDLE in = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
                if (in == INVALID_HANDLE_VALUE) continue;
                const HANDLE out = GetStdHandle(fl.second);
                char buffer[4096];
                DWORD n = 0;
                while (ReadFile(in, buffer, sizeof buffer, &n, nullptr) && n > 0) {
                    DWORD written = 0;
                    if (out && out != INVALID_HANDLE_VALUE) WriteFile(out, buffer, n, &written, nullptr);
                }
                CloseHandle(in);
                DeleteFileW(path.c_str());
            }
            return atoi(text);
        }
        Sleep(5);
    }
}
