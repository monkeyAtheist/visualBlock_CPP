// ihm_transport.cpp — la fenêtre d'un programme à IHM (Filaire 0.61). Voir ihm_transport.h.
//
// Sous Windows : le registre (advapi32) pour trouver Edge ou Chrome là où leur installateur les a inscrits, CreateProcessW
// pour lancer le navigateur, ShellExecuteW (shell32) pour le navigateur par défaut, MessageBoxW (user32) pour dire une
// erreur à qui a lancé le programme d'un double-clic. Ailleurs : PATH, fork et exec, xdg-open ou open.
//
// C'est la même fenêtre que celle de Filaire (son éditeur, depuis la 0.13) : mêmes navigateurs, mêmes options.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "ihm_transport.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <system_error>
#include <thread>
#include <utility>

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
// Avec MSVC, les bibliothèques se demandent ici ; MinGW lie de lui-même user32, advapi32 et shell32.
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "advapi32.lib")
#pragma comment(lib, "shell32.lib")
#endif
#else
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <spawn.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
extern char** environ;
#endif

namespace fl::ihm {

namespace {

using Clock = std::chrono::steady_clock;

long long millisSince(Clock::time_point start)
{
    return std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - start).count();
}

// Le navigateur lancé : de quoi l'arrêter s'il tourne encore. Jamais détruit : le fil qui l'attend peut survivre à main.
struct Launched {
    std::mutex mu;
    bool running = false;
#if defined(_WIN32)
    HANDLE process = nullptr;
    HWND window = nullptr;          // celle du programme, une fois vue (noteWindow)
    bool maximize = false;          // … et à agrandir alors
#else
    pid_t pid = 0;
#endif
};

Launched& launched()
{
    static Launched* l = new Launched;
    return *l;
}

std::vector<std::string> words(const std::string& text)
{
    std::vector<std::string> out;
    std::string word;
    for (const char c : text) {
        if (c == ' ' || c == '\t') {
            if (!word.empty()) out.push_back(word);
            word.clear();
        } else {
            word += c;
        }
    }
    if (!word.empty()) out.push_back(word);
    return out;
}

std::string baseName(const std::string& path)
{
    const std::size_t slash = path.find_last_of("/\\");
    return slash == std::string::npos ? path : path.substr(slash + 1);
}

#if defined(_WIN32)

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

std::string env(const char* name)
{
    const std::wstring wide = widen(name);
    wchar_t local[512];
    const DWORD n = GetEnvironmentVariableW(wide.c_str(), local, 512);
    if (n == 0) return std::string();
    if (n < 512) return narrow(std::wstring(local, n));
    // Plus longue que le tampon : n est la taille qu'il faut, zéro final compris.
    std::wstring big(n, L'\0');
    const DWORD m = GetEnvironmentVariableW(wide.c_str(), &big[0], n);
    if (m == 0 || m >= n) return std::string();
    big.resize(m);
    return narrow(big);
}

bool isFile(const std::string& path)
{
    if (path.empty()) return false;
    const DWORD attributes = GetFileAttributesW(widen(path).c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

// Le chemin inscrit par l'installateur d'un navigateur dans « App Paths » : la clé que consulte Windows pour lancer
// « msedge » ou « chrome » depuis Exécuter.
std::string appPath(HKEY root, const std::wstring& exe)
{
    const std::wstring key = L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\" + exe;
    wchar_t buffer[2048];
    DWORD size = sizeof buffer;
    if (RegGetValueW(root, key.c_str(), nullptr, RRF_RT_REG_SZ, nullptr, buffer, &size) != ERROR_SUCCESS) return std::string();
    buffer[2047] = L'\0';
    return narrow(buffer);
}

// Crée le dossier et ceux qui le précèdent. fresh : c'est cet appel qui l'a créé. Faux s'il n'existe pas à la fin.
bool makeDirs(const std::string& dir, bool& fresh)
{
    fresh = false;
    const std::wstring path = widen(dir);
    for (std::size_t at = 0; at <= path.size(); ++at) {
        if (at < path.size() && path[at] != L'\\' && path[at] != L'/') continue;
        // « C: », le début d'un chemin réseau : rien à créer.
        if (at == 0 || path[at - 1] == L':' || path[at - 1] == L'\\' || path[at - 1] == L'/') continue;
        fresh = CreateDirectoryW(path.substr(0, at).c_str(), nullptr) != 0;
    }
    const DWORD attributes = GetFileAttributesW(path.c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

// Un fichier vide de ce nom, s'il n'y est pas déjà.
void touch(const std::string& file)
{
    const HANDLE h = CreateFileW(widen(file).c_str(), GENERIC_WRITE, 0, nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
}

const char* const kSlash = "\\";

// Lit un fichier entier. absent : il n'y en a pas de ce nom. Faux s'il ne se lit pas.
bool readFile(const std::string& file, std::string& text, bool& absent)
{
    const HANDLE h = CreateFileW(widen(file).c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    const DWORD why = h == INVALID_HANDLE_VALUE ? GetLastError() : 0;
    absent = why == ERROR_FILE_NOT_FOUND || why == ERROR_PATH_NOT_FOUND;
    if (h == INVALID_HANDLE_VALUE) return false;
    text.clear();
    char part[16384];
    DWORD n = 0;
    BOOL ok = ReadFile(h, part, sizeof part, &n, nullptr);
    while (ok && n > 0) {
        text.append(part, n);
        ok = ReadFile(h, part, sizeof part, &n, nullptr);
    }
    CloseHandle(h);
    return ok != 0;
}

// Donne ce contenu à un fichier, d'un coup : écrit à côté, puis mis à sa place. Un antivirus peut tenir un instant celui qu'on vient
// d'écrire : on insiste un peu.
void replaceFile(const std::string& file, const std::string& text)
{
    const std::wstring path = widen(file), beside = path + L".filaire";
    const HANDLE h = CreateFileW(beside.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return;
    DWORD n = 0;
    const bool whole = WriteFile(h, text.data(), static_cast<DWORD>(text.size()), &n, nullptr) && n == text.size();
    CloseHandle(h);
    for (int k = 0; whole && k < 10; ++k) {
        if (k > 0) std::this_thread::sleep_for(std::chrono::milliseconds(20));
        if (MoveFileExW(beside.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING)) return;
    }
    DeleteFileW(beside.c_str());
}

// Un nom donné sans dossier (FILAIRE_IHM_BROWSER=msedge) : là où Windows l'a inscrit.
std::string lookup(const std::string& name)
{
    std::wstring exe = widen(name);
    if (exe.find(L'.') == std::wstring::npos) exe += L".exe";
    for (HKEY root : {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE}) {
        const std::string path = appPath(root, exe);
        if (isFile(path)) return path;
    }
    return std::string();
}

#else

std::string env(const char* name)
{
    const char* value = std::getenv(name);
    return value ? value : "";
}

bool isFile(const std::string& path)
{
    struct stat st;
    return !path.empty() && ::stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode) && ::access(path.c_str(), X_OK) == 0;
}

bool makeDirs(const std::string& dir, bool& fresh)
{
    fresh = false;
    for (std::size_t at = 1; at <= dir.size(); ++at) {
        if (at < dir.size() && dir[at] != '/') continue;
        if (dir[at - 1] == '/') continue;
        fresh = ::mkdir(dir.substr(0, at).c_str(), 0700) == 0;
    }
    struct stat st;
    return ::stat(dir.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

void touch(const std::string& file)
{
    const int fd = ::open(file.c_str(), O_WRONLY | O_CREAT, 0600);
    if (fd >= 0) ::close(fd);
}

const char* const kSlash = "/";

bool readFile(const std::string& file, std::string& text, bool& absent)
{
    std::FILE* f = std::fopen(file.c_str(), "rb");
    absent = !f && errno == ENOENT;
    if (!f) return false;
    text.clear();
    char part[16384];
    while (const std::size_t n = std::fread(part, 1, sizeof part, f)) text.append(part, n);
    const bool ok = std::ferror(f) == 0;
    std::fclose(f);
    return ok;
}

void replaceFile(const std::string& file, const std::string& text)
{
    const std::string beside = file + ".filaire";
    const int fd = ::open(beside.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd < 0) return;
    const bool whole = ::write(fd, text.data(), text.size()) == static_cast<ssize_t>(text.size());
    ::close(fd);
    if (!whole || std::rename(beside.c_str(), file.c_str()) != 0) ::unlink(beside.c_str());
}

// Un nom donné sans dossier : le premier dossier de PATH qui le contient.
std::string lookup(const std::string& name)
{
    const std::string path = env("PATH");
    std::size_t at = 0;
    while (at <= path.size()) {
        const std::size_t end = path.find(':', at);
        const std::string dir = path.substr(at, end == std::string::npos ? std::string::npos : end - at);
        const std::string candidate = (dir.empty() ? std::string(".") : dir) + "/" + name;
        if (isFile(candidate)) return candidate;
        if (end == std::string::npos) break;
        at = end + 1;
    }
    return std::string();
}

#endif

// Dans le texte JSON d'un objet, suit ces clés, de l'objet que nomme l'une à celui que nomme la suivante. Rend le nombre de celles
// qui y sont ; at : juste après le « { » de la dernière, npos si le texte n'est pas fait ainsi.
std::size_t follow(const std::string& json, const std::vector<std::string>& keys, std::size_t& at)
{
    const auto next = [&json](std::size_t from) { return json.find_first_not_of(" \t\r\n", from); };
    std::size_t found = 0;
    std::size_t i = next(0);
    at = std::string::npos;
    if (i == std::string::npos || json[i] != '{') return found;
    std::size_t inside = i + 1;
    int depth = 0;   // sous l'objet où l'on est
    for (++i; i < json.size(); ++i) {
        const char c = json[i];
        if (c == '{' || c == '[') {
            ++depth;
        } else if (c == '}' || c == ']') {
            if (depth-- > 0) continue;
            at = inside;   // il finit sans avoir la clé
            break;
        } else if (c == '"') {
            const std::size_t start = i + 1;
            for (++i; i < json.size() && json[i] != '"'; ++i)
                if (json[i] == '\\') ++i;
            const std::size_t colon = depth == 0 && i < json.size() ? next(i + 1) : std::string::npos;
            if (colon == std::string::npos || json[colon] != ':' || json.compare(start, i - start, keys[found]) != 0) continue;
            i = next(colon + 1);
            if (i == std::string::npos || json[i] != '{') break;
            inside = i + 1;
            if (++found < keys.size()) continue;
            at = inside;
            break;
        }
    }
    return found;
}

// Un navigateur garde les fenêtres d'une page sur l'écran où elles sont, tant que l'utilisateur ne lui a pas permis davantage : celle
// qu'on a laissée sur l'autre écran n'y reviendrait pas. Dans le profil du programme, qui ne montre que ses pages, la permission est
// donnée d'avance, là où le navigateur range la réponse à sa question.
void allowScreens(const std::string& profile)
{
    static const std::vector<std::string> keys = {"profile", "content_settings", "exceptions", "window_placement", "http://127.0.0.1:*,*"};
    const std::string dir = profile + kSlash + "Default", file = dir + kSlash + "Preferences";
    std::string json;
    bool absent = false;
    if (!readFile(file, json, absent)) {
        bool fresh = false;
        if (!absent || !makeDirs(dir, fresh)) return;
        json = "{}";
    }
    std::size_t at = 0;
    const std::size_t found = follow(json, keys, at);
    if (at == std::string::npos || found == keys.size()) return;
    std::string added = "{\"setting\":1}";
    for (std::size_t k = keys.size(); k-- > found;) {
        added = "\"" + keys[k] + "\":" + added;
        if (k > found) added = "{" + added + "}";
    }
    if (json[json.find_first_not_of(" \t\r\n", at)] != '}') added += ",";
    replaceFile(file, json.insert(at, added));
}

}  // namespace

std::wstring quoted(const std::wstring& argument)
{
    if (!argument.empty() && argument.find_first_of(L" \t\n\v\"") == std::wstring::npos) return argument;
    std::wstring out = L"\"";
    std::size_t backslashes = 0;
    for (const wchar_t c : argument) {
        if (c == L'\\') {
            ++backslashes;
            continue;
        }
        // Des « \ » devant un guillemet se doublent, et le guillemet prend le sien ; ailleurs ils restent tels quels.
        if (c == L'"') out.append(backslashes * 2 + 1, L'\\');
        else out.append(backslashes, L'\\');
        backslashes = 0;
        out += c;
    }
    out.append(backslashes * 2, L'\\');   // ceux de la fin précèdent le guillemet fermant
    return out + L"\"";
}

std::string folderName(const std::string& app)
{
    std::string out;
    for (const char c : app) {
        const unsigned char u = static_cast<unsigned char>(c);
        const bool kept = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.' || u >= 0x80;
        out += kept ? c : '_';
    }
    // Windows refuse un nom qui finit par un point ; « . » et « .. » ne nomment pas un dossier à soi.
    while (!out.empty() && out.back() == '.') out.pop_back();
    if (out.find_first_not_of('_') == std::string::npos) return "programme";
    return out;
}

Browser findBrowser()
{
    const std::string forced = env("FILAIRE_IHM_BROWSER");
    if (!forced.empty()) {
        const std::string exe = forced.find_first_of("/\\") != std::string::npos ? forced : lookup(forced);
        return Browser{isFile(exe) ? exe : std::string(), baseName(forced)};
    }
#if defined(_WIN32)
    struct Candidate {
        const wchar_t* exe;
        const char* name;
        const char* relative;
    };
    static const Candidate candidates[] = {
        {L"msedge.exe", "Microsoft Edge", "Microsoft\\Edge\\Application\\msedge.exe"},
        {L"chrome.exe", "Google Chrome", "Google\\Chrome\\Application\\chrome.exe"},
    };
    for (const Candidate& c : candidates) {
        for (HKEY root : {HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE}) {
            const std::string path = appPath(root, c.exe);
            if (isFile(path)) return Browser{path, c.name};
        }
        for (const char* base : {"ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"}) {
            const std::string dir = env(base);
            if (dir.empty()) continue;
            const std::string path = dir + "\\" + c.relative;
            if (isFile(path)) return Browser{path, c.name};
        }
    }
#elif defined(__APPLE__)
    static const char* const candidates[][2] = {
        {"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "Google Chrome"},
        {"/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Microsoft Edge"},
        {"/Applications/Chromium.app/Contents/MacOS/Chromium", "Chromium"},
    };
    for (const auto& c : candidates)
        if (isFile(c[0])) return Browser{c[0], c[1]};
#else
    static const char* const candidates[][2] = {
        {"google-chrome", "Google Chrome"},   {"google-chrome-stable", "Google Chrome"},
        {"chromium", "Chromium"},             {"chromium-browser", "Chromium"},
        {"microsoft-edge", "Microsoft Edge"}, {"microsoft-edge-stable", "Microsoft Edge"},
        {"brave-browser", "Brave"},
    };
    for (const auto& c : candidates) {
        const std::string path = lookup(c[0]);
        if (!path.empty()) return Browser{path, c[1]};
    }
#endif
    return Browser{};
}

std::string profileDir(const std::string& app)
{
    const std::string forced = env("FILAIRE_IHM_PROFILE");
    if (!forced.empty()) return forced;
    const std::string name = folderName(app);
#if defined(_WIN32)
    const std::string base = env("LOCALAPPDATA");
    return base.empty() ? std::string() : base + "\\Filaire\\IHM\\" + name;
#else
    const std::string xdg = env("XDG_CACHE_HOME");
    if (!xdg.empty()) return xdg + "/filaire/ihm/" + name;
    const std::string home = env("HOME");
    return home.empty() ? std::string() : home + "/.cache/filaire/ihm/" + name;
#endif
}

bool isEdge(const Browser& browser)
{
    std::string name = baseName(browser.exe);
    for (char& c : name) c = static_cast<char>(c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c);
    return name.find("msedge") != std::string::npos || name.find("microsoft-edge") != std::string::npos;
}

std::vector<std::string> windowArguments(const WindowSettings& settings, const std::string& profile, bool edge)
{
    std::vector<std::string> args;
    if (settings.start == Start::Fullscreen && edge) {
        // Le mode kiosque d'Edge, tel que sa documentation l'écrit : l'adresse suit --kiosk.
        args = {"--kiosk", settings.url, "--edge-kiosk-type=fullscreen"};
    } else if (settings.start == Start::Fullscreen) {
        args = {"--kiosk", "--app=" + settings.url};
    } else {
        args = {"--app=" + settings.url};
    }
    if (!profile.empty()) args.push_back("--user-data-dir=" + profile);
    // Un profil à lui : ni premier lancement, ni question du navigateur par défaut, ni synchronisation, ni proposition
    // de restaurer les pages quand la fenêtre a été fermée de force. Et le programme ouvre ses autres fenêtres quand il le
    // veut : sans la dernière, le navigateur ne le permettrait qu'à la suite d'un clic.
    for (const char* a : {"--no-first-run", "--no-default-browser-check", "--disable-sync", "--hide-crash-restore-bubble", "--disable-popup-blocking"}) args.push_back(a);
    if (settings.start == Start::Maximized && !settings.others) args.push_back("--start-maximized");
    else if (settings.start != Start::Fullscreen && settings.width > 0 && settings.height > 0)
        args.push_back("--window-size=" + std::to_string(settings.width) + "," + std::to_string(settings.height));
    for (const std::string& extra : words(env("FILAIRE_IHM_FLAGS"))) args.push_back(extra);
    return args;
}

void launchDetached(std::function<void()> f)
{
    // La porte : fermée tant que le fil n'est pas détaché. Il l'attend en cédant son tour, quelques microsecondes.
    const auto gate = std::make_shared<std::atomic<bool>>(false);
    std::thread t([gate, run = std::move(f)] {
        while (!gate->load()) std::this_thread::yield();
        run();
    });
    try {
        t.detach();
    } catch (const std::system_error&) {
        gate->store(true);   // il ne se détache pas : on l'attend, plutôt que de laisser derrière soi un fil à joindre
        t.join();
        return;
    }
    gate->store(true);
}

bool openWindow(const Browser& browser, const WindowSettings& settings, std::function<void(long long)> onExit, std::string& error)
{
    if (browser.exe.empty()) {
        error = "aucun navigateur capable d'une fenêtre d'application (Microsoft Edge, Google Chrome ou Chromium) n'a été trouvé";
        return false;
    }
    std::string profile = profileDir(settings.app);
    if (!profile.empty()) {
        bool fresh = false;
        if (!makeDirs(profile, fresh)) {
            profile.clear();   // pas de dossier à lui : la fenêtre s'ouvre dans le profil de tous les jours
        } else if (fresh) {
            // Le témoin « First Run » d'un profil neuf : le navigateur saute ses écrans d'accueil.
            touch(profile + kSlash + "First Run");
        }
        if (!profile.empty() && settings.others) allowScreens(profile);
    }
    const std::vector<std::string> args = windowArguments(settings, profile, isEdge(browser));
    const Clock::time_point started = Clock::now();
    Launched& l = launched();
#if defined(_WIN32)
    std::wstring line = quoted(widen(browser.exe));
    for (const std::string& a : args) line += L" " + quoted(widen(a));
    STARTUPINFOW si;
    ZeroMemory(&si, sizeof si);
    si.cb = sizeof si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&pi, sizeof pi);
    // Ni handle hérité, ni objet Job : la fenêtre vit sa vie, et c'est sa fermeture qui arrête le programme.
    if (!CreateProcessW(nullptr, &line[0], nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi)) {
        error = "impossible de lancer " + browser.name + " (" + browser.exe + ")";
        return false;
    }
    CloseHandle(pi.hThread);
    const HANDLE process = pi.hProcess;
    {
        const std::lock_guard<std::mutex> lock(l.mu);
        l.process = process;
        l.window = nullptr;
        l.maximize = settings.start == Start::Maximized && settings.others;
        l.running = true;
    }
    launchDetached([process, started, onExit] {
        WaitForSingleObject(process, INFINITE);
        {
            Launched& gone = launched();
            const std::lock_guard<std::mutex> lock(gone.mu);
            if (gone.process == process) {
                gone.running = false;
                gone.process = nullptr;
            }
        }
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
        error = "impossible de lancer " + browser.name + " (" + browser.exe + ")";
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
    {
        const std::lock_guard<std::mutex> lock(l.mu);
        l.pid = pid;
        l.running = true;
    }
    launchDetached([pid, started, onExit] {
        int status = 0;
        while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
        }
        {
            Launched& gone = launched();
            const std::lock_guard<std::mutex> lock(gone.mu);
            if (gone.pid == pid) {
                gone.running = false;
                gone.pid = 0;
            }
        }
        if (onExit) onExit(millisSince(started));
    });
#endif
    return true;
}

void closeWindow()
{
    Launched& l = launched();
    const std::lock_guard<std::mutex> lock(l.mu);
    if (!l.running) return;
#if defined(_WIN32)
    TerminateProcess(l.process, 0);
#else
    ::kill(l.pid, SIGTERM);
#endif
}

#if defined(_WIN32)
namespace {

// La fenêtre d'un processus : la première qui se voit et n'appartient à aucune autre, de la plus proche de l'utilisateur à la
// plus lointaine. Un navigateur a aussi des fenêtres cachées. title : celle qui porte ce titre, si ce n'est pas except.
struct Sought {
    DWORD process = 0;
    HWND except = nullptr;
    std::wstring title;
    HWND found = nullptr;
};
// Porte-t-elle ce titre ? 2 : lui seul ; 1 : suivi de ce qu'un navigateur ajoute parfois, « Journal - Chrome » ; 0 : non.
int titled(HWND h, const std::wstring& title)
{
    std::wstring text(title.size() + 4, L'\0');
    text.resize(static_cast<std::size_t>((std::max)(0, GetWindowTextW(h, &text[0], static_cast<int>(text.size())))));
    return text == title ? 2 : text == title + L" - " ? 1 : 0;
}
BOOL CALLBACK seek(HWND h, LPARAM p)
{
    Sought& s = *reinterpret_cast<Sought*>(p);
    DWORD owner = 0;
    GetWindowThreadProcessId(h, &owner);
    if (owner != s.process || h == s.except || !IsWindowVisible(h) || GetWindow(h, GW_OWNER) != nullptr) return TRUE;
    const int match = s.title.empty() ? 2 : titled(h, s.title);
    if (match == 2 || (match == 1 && s.found == nullptr)) s.found = h;
    return match == 2 ? FALSE : TRUE;
}
HWND windowOf(DWORD process, HWND except = nullptr, const std::wstring& title = std::wstring())
{
    Sought s;
    s.process = process;
    s.except = except;
    s.title = title;
    EnumWindows(seek, reinterpret_cast<LPARAM>(&s));
    return s.found;
}
// Est-elle encore là ? Windows redonne à d'autres le numéro d'une fenêtre disparue.
bool stillOf(HWND window, DWORD process)
{
    DWORD owner = 0;
    return window != nullptr && IsWindow(window) && GetWindowThreadProcessId(window, &owner) != 0 && owner == process;
}
// Elle passe devant les autres, rouverte si elle était réduite.
bool bringForward(HWND window)
{
    if (window == nullptr) return false;
    if (IsIconic(window)) ShowWindowAsync(window, SW_RESTORE);
    // Un programme peut ranger les fenêtres : celle-ci passe un instant au-dessus de toutes, puis redevient une fenêtre
    // ordinaire, la première. Une fenêtre qu'on garde au-dessus des autres y est déjà, et y reste.
    if ((GetWindowLongW(window, GWL_EXSTYLE) & static_cast<LONG>(WS_EX_TOPMOST)) == 0) {
        const UINT how = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS;
        SetWindowPos(window, HWND_TOPMOST, 0, 0, 0, 0, how);
        SetWindowPos(window, HWND_NOTOPMOST, 0, 0, 0, 0, how);
    }
    // Le clavier, lui, est à Windows, qui ne le prend pas à la fenêtre où l'on travaille : refusé, il fait clignoter le bouton de
    // celle-ci dans la barre des tâches.
    SetForegroundWindow(window);
    return true;
}

}  // namespace
#endif

void noteWindow()
{
#if defined(_WIN32)
    Launched& l = launched();
    const std::lock_guard<std::mutex> lock(l.mu);
    if (!l.running || l.window != nullptr) return;
    l.window = windowOf(GetProcessId(l.process));
    if (l.window != nullptr && l.maximize) ShowWindowAsync(l.window, SW_MAXIMIZE);
#endif
}

bool raiseWindow()
{
#if defined(_WIN32)
    HWND window = nullptr;
    {
        Launched& l = launched();
        const std::lock_guard<std::mutex> lock(l.mu);
        if (!l.running) return false;
        const DWORD process = GetProcessId(l.process);
        window = stillOf(l.window, process) ? l.window : windowOf(process);
    }
    return bringForward(window);
#else
    return false;
#endif
}

bool raiseWindow(const std::string& title)
{
#if defined(_WIN32)
    HWND window = nullptr;
    {
        Launched& l = launched();
        const std::lock_guard<std::mutex> lock(l.mu);
        if (!l.running || title.empty()) return false;
        window = windowOf(GetProcessId(l.process), l.window, widen(title));
    }
    return bringForward(window);
#else
    (void)title;
    return false;
#endif
}

void* frontWindow()
{
#if defined(_WIN32)
    const HWND front = GetForegroundWindow();
    DWORD process = 0;
    {
        Launched& l = launched();
        const std::lock_guard<std::mutex> lock(l.mu);
        if (!l.running) return front;
        process = GetProcessId(l.process);
    }
    DWORD owner = 0;
    if (front) GetWindowThreadProcessId(front, &owner);
    if (owner == process) return front;
    const HWND first = windowOf(process);
    return first ? first : front;
#else
    return nullptr;
#endif
}

bool openDefault(const std::string& url)
{
#if defined(_WIN32)
    // ShellExecuteW rend une valeur supérieure à 32 quand l'adresse a trouvé son programme.
    return reinterpret_cast<std::intptr_t>(ShellExecuteW(nullptr, L"open", widen(url).c_str(), nullptr, nullptr, SW_SHOWNORMAL)) > 32;
#else
#if defined(__APPLE__)
    const char* opener = "open";
#else
    const char* opener = "xdg-open";
#endif
    // Le shell lance l'ouvreur en arrière-plan et rend la main aussitôt : le programme n'attend pas le navigateur, et ne
    // laisse pas de processus zombie. L'adresse lui est passée comme argument, jamais dans le texte du script.
    std::string script = "command -v \"$0\" >/dev/null 2>&1 || exit 127; \"$0\" \"$1\" </dev/null >/dev/null 2>&1 &";
    std::string sh = "sh", dashC = "-c", program = opener, address = url;
    char* argv[] = {&sh[0], &dashC[0], &script[0], &program[0], &address[0], nullptr};
    pid_t pid = 0;
    if (posix_spawn(&pid, "/bin/sh", nullptr, nullptr, argv, environ) != 0) return false;
    int status = 0;
    while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
    }
    return WIFEXITED(status) && WEXITSTATUS(status) == 0;
#endif
}

void alert(const std::string& title, const std::string& message)
{
    std::fflush(stdout);
    std::fprintf(stderr, "%s : %s\n", title.c_str(), message.c_str());
    std::fflush(stderr);
#if defined(_WIN32)
    // Lancé d'un double-clic, un programme sans console n'a pas non plus de sortie d'erreur : personne n'a lu la ligne
    // ci-dessus. Lancé par Filaire ou d'un terminal avec une redirection, elle a été lue : pas de boîte par-dessus.
    const HANDLE errors = GetStdHandle(STD_ERROR_HANDLE);
    if (GetConsoleWindow() == nullptr && (errors == nullptr || errors == INVALID_HANDLE_VALUE))
        MessageBoxW(nullptr, widen(message).c_str(), widen(title).c_str(), MB_OK | MB_ICONERROR);
#endif
}

}  // namespace fl::ihm
