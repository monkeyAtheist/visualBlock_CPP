#include "app.h"

#include <chrono>
#include <cstdio>
#include <system_error>
#include <thread>
#include <vector>

#include "http.h"
#include "json.h"
#include "workspace.h"

#if FL_WINDOWS
// RegGetValueW et PROCESS_QUERY_LIMITED_INFORMATION datent de Windows Vista. Des MinGW-w64 plus anciens
// visent par défaut Windows XP ou Server 2003, et peuvent ne pas les déclarer : on vise au moins Windows 7.
#if defined(_WIN32_WINNT) && _WIN32_WINNT < 0x0601
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#ifdef _MSC_VER
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "advapi32.lib")
#endif
#else
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace fl {

namespace {

bool isFile(const std::string& path)
{
    std::error_code ec;
    return !path.empty() && fs::is_regular_file(toPath(path), ec);
}

long long millisSince(std::chrono::steady_clock::time_point start)
{
    return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
}

#if FL_WINDOWS

// Chemin inscrit par l'installateur d'un navigateur dans « App Paths » : la clé que consulte Windows
// pour lancer « msedge » ou « chrome » depuis Exécuter.
std::string appPath(HKEY root, const std::wstring& exe)
{
    const std::wstring key = L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\" + exe;
    wchar_t buf[2048];
    DWORD size = sizeof buf;
    if (RegGetValueW(root, key.c_str(), nullptr, RRF_RT_REG_SZ, nullptr, buf, &size) != ERROR_SUCCESS) return std::string();
    return narrow(buf);
}

// Met un argument entre guillemets selon les règles de CommandLineToArgvW.
std::wstring quoted(const std::wstring& a)
{
    if (!a.empty() && a.find_first_of(L" \t\n\v\"") == std::wstring::npos) return a;
    std::wstring out = L"\"";
    std::size_t backslashes = 0;
    for (const wchar_t c : a) {
        if (c == L'\\') {
            ++backslashes;
            continue;
        }
        if (c == L'"') out.append(backslashes * 2 + 1, L'\\');
        else out.append(backslashes, L'\\');
        backslashes = 0;
        out += c;
    }
    out.append(backslashes * 2, L'\\');
    return out + L"\"";
}

bool processAlive(long long pid)
{
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, static_cast<DWORD>(pid));
    if (!h) return false;
    DWORD code = 0;
    const bool alive = GetExitCodeProcess(h, &code) && code == STILL_ACTIVE;
    CloseHandle(h);
    return alive;
}

long long currentPid() { return static_cast<long long>(GetCurrentProcessId()); }

#else

bool processAlive(long long pid)
{
    return pid > 0 && (::kill(static_cast<pid_t>(pid), 0) == 0 || errno == EPERM);
}

long long currentPid() { return static_cast<long long>(::getpid()); }

#endif

bool readJson(const fs::path& path, Json& out)
{
    std::string text;
    if (path.empty() || !readFile(path, text)) return false;
    try {
        out = Json::parse(text);
    } catch (const JsonError&) {
        return false;
    }
    return out.isObject();
}

fs::path instanceFile()
{
    const fs::path config = userConfigPath();
    return config.empty() ? fs::path() : config.parent_path() / "instances.json";
}

// Deux écritures d'un même workspace se comparent après résolution des « .. » et des liens.
std::string sameKey(const fs::path& p)
{
    std::error_code ec;
    fs::path c = fs::weakly_canonical(p, ec);
    if (ec) c = p;
    std::string key = fromPath(c);
    while (key.size() > 1 && key.back() == '/') key.pop_back();
#if FL_WINDOWS
    key = toLowerAscii(key);
#endif
    return key;
}

}  // namespace

AppBrowser findAppBrowser()
{
    const std::string forced = getEnv("FILAIRE_APP_BROWSER");
    if (!forced.empty()) {
        const std::string exe = forced.find_first_of("/\\") != std::string::npos ? forced : findInPath(forced);
        return AppBrowser{isFile(exe) ? exe : std::string(), fromPath(toPath(forced).filename())};
    }
#if FL_WINDOWS
    // Edge d'abord : Windows 10 et 11 l'ont toujours, et le tiennent à jour.
    struct Candidate {
        const wchar_t* exe;
        const char* name;
        const char* relative;
    };
    const Candidate candidates[] = {
        {L"msedge.exe", "Microsoft Edge", "Microsoft\\Edge\\Application\\msedge.exe"},
        {L"chrome.exe", "Google Chrome", "Google\\Chrome\\Application\\chrome.exe"},
    };
    for (const Candidate& c : candidates) {
        for (HKEY root : {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE}) {
            const std::string path = appPath(root, c.exe);
            if (isFile(path)) return AppBrowser{path, c.name};
        }
        for (const char* base : {"ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"}) {
            const std::string dir = getEnv(base);
            if (dir.empty()) continue;
            const std::string path = dir + "\\" + c.relative;
            if (isFile(path)) return AppBrowser{path, c.name};
        }
    }
#elif defined(__APPLE__)
    const char* const candidates[][2] = {
        {"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "Google Chrome"},
        {"/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Microsoft Edge"},
        {"/Applications/Chromium.app/Contents/MacOS/Chromium", "Chromium"},
    };
    for (const auto& c : candidates) {
        if (isFile(c[0])) return AppBrowser{c[0], c[1]};
    }
#else
    const char* const candidates[][2] = {
        {"google-chrome", "Google Chrome"},     {"google-chrome-stable", "Google Chrome"},
        {"chromium", "Chromium"},               {"chromium-browser", "Chromium"},
        {"microsoft-edge", "Microsoft Edge"},   {"microsoft-edge-stable", "Microsoft Edge"},
        {"brave-browser", "Brave"},
    };
    for (const auto& c : candidates) {
        const std::string path = findInPath(c[0]);
        if (!path.empty()) return AppBrowser{path, c[1]};
    }
#endif
    return AppBrowser{};
}

fs::path appProfileDir()
{
    const std::string forced = getEnv("FILAIRE_APP_PROFILE");
    if (!forced.empty()) return toPath(forced);
#if FL_WINDOWS
    const std::string base = getEnv("LOCALAPPDATA");
    return base.empty() ? fs::path() : toPath(base) / toPath("Filaire") / toPath("Fenetre");
#else
    const std::string xdg = getEnv("XDG_CACHE_HOME");
    if (!xdg.empty()) return toPath(xdg) / "filaire" / "fenetre";
    const std::string home = getEnv("HOME");
    return home.empty() ? fs::path() : toPath(home) / ".cache" / "filaire" / "fenetre";
#endif
}

std::vector<std::string> appWindowArgs(const std::string& url, const fs::path& profile, bool firstRun)
{
    std::vector<std::string> args = {"--app=" + url};
    if (!profile.empty()) args.push_back("--user-data-dir=" + nativePath(profile));
    // Un profil à lui : ni premier lancement, ni question du navigateur par défaut, ni synchronisation,
    // ni proposition de restaurer les pages quand la fenêtre a été fermée de force.
    for (const char* a : {"--no-first-run", "--no-default-browser-check", "--disable-sync", "--hide-crash-restore-bubble",
                          "--class=Filaire"}) {
        args.push_back(a);
    }
    if (firstRun) args.push_back("--window-size=1400,900");
    for (const std::string& extra : split(getEnv("FILAIRE_APP_FLAGS"), ' ')) {
        if (!trim(extra).empty()) args.push_back(trim(extra));
    }
    return args;
}

bool openAppWindow(const AppBrowser& browser, const std::string& url, std::function<void(long long)> onExit, std::string& err)
{
    if (browser.exe.empty()) {
        err = "aucun navigateur capable du mode application (Edge, Chrome ou Chromium)";
        return false;
    }
    const fs::path profile = appProfileDir();
    std::error_code ec;
    bool firstRun = false;
    if (!profile.empty()) {
        firstRun = !fs::exists(profile, ec);
        fs::create_directories(profile, ec);
        // Le témoin « First Run » d'un profil neuf : le navigateur saute ses écrans d'accueil.
        if (firstRun) writeFile(profile / "First Run", std::string());
    }
    const std::vector<std::string> args = appWindowArgs(url, profile, firstRun);
    const auto started = std::chrono::steady_clock::now();
#if FL_WINDOWS
    std::wstring line = quoted(widen(browser.exe));
    for (const std::string& a : args) line += L" " + quoted(widen(a));
    STARTUPINFOW si;
    ZeroMemory(&si, sizeof si);
    si.cb = sizeof si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&pi, sizeof pi);
    // Ni handle hérité, ni objet Job : la fenêtre vit sa vie, et c'est sa fermeture qui arrête l'outil.
    if (!CreateProcessW(nullptr, &line[0], nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi)) {
        err = "impossible de lancer " + browser.name + " (" + browser.exe + ")";
        return false;
    }
    CloseHandle(pi.hThread);
    HANDLE process = pi.hProcess;
    launchDetached([process, started, onExit] {
        WaitForSingleObject(process, INFINITE);
        CloseHandle(process);
        if (onExit) onExit(millisSince(started));
    });
#else
    // Tout est préparé avant fork : l'enfant n'alloue rien avant exec.
    std::vector<std::string> all = {browser.exe};
    all.insert(all.end(), args.begin(), args.end());
    std::vector<char*> argv;
    for (std::string& a : all) argv.push_back(&a[0]);
    argv.push_back(nullptr);
    const pid_t pid = ::fork();
    if (pid < 0) {
        err = "impossible de lancer " + browser.name;
        return false;
    }
    if (pid == 0) {
        ::setsid();
        const int devnull = ::open("/dev/null", O_RDWR);
        if (devnull >= 0) {
            ::dup2(devnull, 0);
            ::dup2(devnull, 1);
            ::dup2(devnull, 2);
        }
        ::execv(argv[0], argv.data());
        ::_exit(127);
    }
    launchDetached([pid, started, onExit] {
        int status = 0;
        while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
        }
        if (onExit) onExit(millisSince(started));
    });
#endif
    return true;
}

bool hasConsole()
{
#if FL_WINDOWS
    if (GetConsoleWindow() != nullptr) return true;
    // Pas de console, mais la sortie standard va déjà quelque part (un tube, un fichier) : un script, un autre programme
    // a lancé l'outil et le lit. Il a où écrire.
    const HANDLE out = GetStdHandle(STD_OUTPUT_HANDLE);
    if (out == nullptr || out == INVALID_HANDLE_VALUE) return false;
    const DWORD type = GetFileType(out);
    return type == FILE_TYPE_PIPE || type == FILE_TYPE_DISK;
#else
    return true;
#endif
}

bool attachParentConsole()
{
#if FL_WINDOWS
    if (!AttachConsole(ATTACH_PARENT_PROCESS)) return false;
    // L'application fenêtrée n'a pas de flux standard : ils rejoignent ceux du terminal.
    FILE* ignored = std::freopen("CONOUT$", "w", stdout);
    ignored = std::freopen("CONOUT$", "w", stderr);
    ignored = std::freopen("CONIN$", "r", stdin);
    (void)ignored;
    SetConsoleOutputCP(CP_UTF8);
    return true;
#else
    return true;
#endif
}

void logToFile()
{
#if FL_WINDOWS
    const fs::path dir = appProfileDir().parent_path();
    if (dir.empty()) return;
    std::error_code ec;
    fs::create_directories(dir, ec);
    const std::wstring file = widen(nativePath(dir / toPath("filaire.log")));
    // Le journal est vidé à chaque lancement. Les deux flux y ajoutent ensuite, chacun à la fin, sans
    // s'écraser l'un l'autre, et sans tampon : ce qui est écrit y est, même si l'outil s'arrête net.
    if (FILE* f = _wfopen(file.c_str(), L"w")) std::fclose(f);
    FILE* ignored = _wfreopen(file.c_str(), L"a", stdout);
    ignored = _wfreopen(file.c_str(), L"a", stderr);
    (void)ignored;
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    std::setvbuf(stderr, nullptr, _IONBF, 0);
#endif
}

void showError(const std::string& message)
{
#if FL_WINDOWS
    if (!hasConsole()) {
        MessageBoxW(nullptr, widen(message).c_str(), L"Filaire", MB_OK | MB_ICONERROR);
        return;
    }
#endif
    std::fprintf(stderr, "Erreur : %s\n", message.c_str());
}

int runningInstance(const fs::path& workspace)
{
    Json all;
    if (!readJson(instanceFile(), all)) return 0;
    const Json& j = all[sameKey(workspace)];
    const int port = j["port"].asInt(0);
    const long long pid = static_cast<long long>(j["pid"].asNumber());
    if (port <= 0 || pid == currentPid() || !processAlive(pid) || !portAnswers(port)) return 0;
    return port;
}

void registerInstance(const fs::path& workspace, int port)
{
    const fs::path file = instanceFile();
    if (file.empty()) return;
    Json all;
    if (!readJson(file, all)) all = Json::object();
    Json j = Json::object();
    j.set("pid", static_cast<double>(currentPid()));
    j.set("port", port);
    j.set("version", kVersion);
    all.set(sameKey(workspace), j);
    std::error_code ec;
    fs::create_directories(file.parent_path(), ec);
    writeFile(file, all.dump() + "\n");
}

void unregisterInstance(const fs::path& workspace)
{
    const fs::path file = instanceFile();
    Json all;
    if (!readJson(file, all)) return;
    const std::string key = sameKey(workspace);
    // Une autre instance a pu reprendre ce workspace depuis : son inscription reste.
    if (static_cast<long long>(all[key]["pid"].asNumber()) != currentPid()) return;
    all.remove(key);
    std::error_code ec;
    if (all.size() == 0) fs::remove(file, ec);
    else writeFile(file, all.dump() + "\n");
}

}  // namespace fl
