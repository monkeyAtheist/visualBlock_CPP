// banc_fenetre_windows.cpp — la branche Windows de ihm_transport.cpp (la fenêtre d'un programme à IHM, 0.61), exécutée
// sous Linux contre un faux Windows : son registre (« App Paths », où l'installateur d'un navigateur l'inscrit), ses
// fichiers et ses dossiers, ses variables d'environnement, CreateProcessW et le navigateur lancé, ses fenêtres et celles
// des autres (EnumWindows), ShellExecuteW (le navigateur par défaut), MessageBoxW (l'erreur dite à qui a lancé le programme
// d'un double-clic).
//
// Les doublures reproduisent ce que la documentation de Windows dit de ces fonctions : GetEnvironmentVariableW rend la
// longueur sans le zéro final, ou la taille qu'il faut, zéro compris, quand le tampon est trop court ; CreateDirectoryW
// refuse un dossier qui existe, et un dossier dont le parent n'existe pas ; RegGetValueW compte en octets, zéro compris ;
// ShellExecuteW rend plus de 32 quand il a trouvé à qui confier l'adresse.
//
//   g++ -std=c++17 -pthread -I resources -I tests/winstub tests/banc_fenetre_windows.cpp -o banc && ./banc
//
// Chaque ligne écrite dit un fait, que tests/test_fenetre.py compare à ce qui est attendu.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <list>
#include <map>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#define _WIN32 1
#include "ihm_transport.cpp"
#undef _WIN32

// ----------------------------------------------------------------------------------------------------------------------
// Le faux Windows
// ----------------------------------------------------------------------------------------------------------------------

namespace faux {

std::map<std::wstring, std::wstring> env;
std::map<std::wstring, std::wstring> registry;   // « HKCU\<clé> », « HKLM\<clé> » -> la valeur par défaut de la clé
std::set<std::wstring> files;
std::map<std::wstring, std::string> contents;    // ce que contiennent ceux qu'on a écrits
std::map<void*, std::pair<std::wstring, std::size_t>> reads;   // un fichier ouvert : son nom, et jusqu'où on l'a lu
bool locked = false;                             // un autre programme les tient : aucun ne s'ouvre
std::size_t room = std::string::npos;            // la place qui reste sur le disque
int refusals = 0;                                // combien de fois encore un antivirus refuse de renommer un fichier
DWORD lastError = 0;
std::set<std::wstring> dirs;
std::vector<std::wstring> made;                  // les dossiers demandés à CreateDirectoryW, dans l'ordre
std::vector<std::wstring> lines;                 // les lignes de commande données à CreateProcessW
bool launchFails = false;
std::mutex mu;
std::condition_variable cv;
bool exited = true;                              // le navigateur lancé s'est arrêté
int terminated = 0;
int waiting = 0;
std::mutex openMu;                               // les handles : le fil qui attend le navigateur en referme
std::set<void*> open;                            // ceux qui sont ouverts, que le banc veut voir refermés
int handles = 0;
std::vector<std::wstring> shelled;               // ce que ShellExecuteW a reçu : verbe, puis adresse
long long shellResult = 42;
std::vector<std::pair<std::wstring, std::wstring>> boxes;   // les boîtes de message : titre, texte
bool console = false;
bool errorsHandle = false;
int tags[8];
const DWORD kBrowser = 4242;                     // le numéro du processus du navigateur lancé
// Une fenêtre du système, de la plus proche de l'utilisateur à la plus lointaine.
struct Window {
    int id = 0;
    DWORD process = 0;
    bool visible = true;
    bool owned = false;                          // elle appartient à une autre : une boîte de dialogue, une bulle
    bool iconic = false;
    bool topmost = false;                        // on la garde au-dessus des autres
    std::wstring title = std::wstring();
};
std::list<Window> windows;                       // une liste : la fenêtre que le programme a notée garde sa place quand il en vient d'autres
std::string raised;                              // ce qu'on a fait aux fenêtres, dans l'ordre : « rouverte 4 », « clavier 4 »

HWND handleOf(Window& w) { return reinterpret_cast<HWND>(&w); }
Window& windowOf(HWND h) { return *reinterpret_cast<Window*>(h); }
void did(const char* what, HWND h) { raised += (raised.empty() ? "" : ", ") + std::string(what) + " " + std::to_string(windowOf(h).id); }

void* handle()
{
    const std::lock_guard<std::mutex> lock(openMu);
    void* h = &tags[handles++ % 6];
    open.insert(h);
    return h;
}

std::size_t opened()
{
    const std::lock_guard<std::mutex> lock(openMu);
    return open.size();
}

// UTF-8 <-> les caractères larges de ce système (UTF-32), comme Windows le fait avec UTF-16.
std::wstring wide(const std::string& s)
{
    std::wstring w;
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        const int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
        unsigned cp = n == 1 ? c : c & (0xFFu >> (n + 1));
        for (int k = 1; k < n && i + static_cast<std::size_t>(k) < s.size(); ++k) cp = (cp << 6) | (static_cast<unsigned char>(s[i + static_cast<std::size_t>(k)]) & 0x3Fu);
        w += static_cast<wchar_t>(cp);
        i += static_cast<std::size_t>(n);
    }
    return w;
}

std::string utf8(const std::wstring& w)
{
    std::string s;
    for (const wchar_t wc : w) {
        const unsigned cp = static_cast<unsigned>(wc);
        if (cp < 0x80) {
            s += static_cast<char>(cp);
        } else if (cp < 0x800) {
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
    }
    return s;
}

std::wstring parent(const std::wstring& path)
{
    const std::size_t slash = path.find_last_of(L"\\/");
    return slash == std::wstring::npos ? std::wstring() : path.substr(0, slash);
}

bool isRoot(const std::wstring& path)
{
    return path.empty() || path.back() == L':';
}

void reset()
{
    env.clear();
    registry.clear();
    files.clear();
    dirs.clear();
    made.clear();
    lines.clear();
    shelled.clear();
    boxes.clear();
    launchFails = false;
    exited = true;
    terminated = 0;
    shellResult = 42;
    console = false;
    errorsHandle = false;
    windows.clear();
    raised.clear();
}

}  // namespace faux

int MultiByteToWideChar(UINT page, DWORD, LPCCH text, int size, LPWSTR out, int room)
{
    if (page != CP_UTF8) return 0;
    const std::wstring w = faux::wide(std::string(text, static_cast<std::size_t>(size)));
    if (room == 0) return static_cast<int>(w.size());
    if (static_cast<int>(w.size()) > room) return 0;
    std::copy(w.begin(), w.end(), out);
    return static_cast<int>(w.size());
}

int WideCharToMultiByte(UINT page, DWORD, LPCWSTR text, int size, LPSTR out, int room, LPCCH, LPBOOL)
{
    if (page != CP_UTF8) return 0;
    const std::string s = faux::utf8(std::wstring(text, static_cast<std::size_t>(size)));
    if (room == 0) return static_cast<int>(s.size());
    if (static_cast<int>(s.size()) > room) return 0;
    std::copy(s.begin(), s.end(), out);
    return static_cast<int>(s.size());
}

DWORD GetEnvironmentVariableW(LPCWSTR name, LPWSTR buffer, DWORD size)
{
    const auto it = faux::env.find(name);
    if (it == faux::env.end()) return 0;
    const std::wstring& v = it->second;
    if (v.size() + 1 > size) return static_cast<DWORD>(v.size() + 1);   // la taille qu'il faut, zéro compris
    std::copy(v.begin(), v.end(), buffer);
    buffer[v.size()] = L'\0';
    return static_cast<DWORD>(v.size());
}

DWORD GetFileAttributesW(LPCWSTR path)
{
    if (faux::dirs.count(path)) return FILE_ATTRIBUTE_DIRECTORY;
    if (faux::files.count(path)) return FILE_ATTRIBUTE_NORMAL;
    return INVALID_FILE_ATTRIBUTES;
}

BOOL CreateDirectoryW(LPCWSTR path, LPSECURITY_ATTRIBUTES)
{
    const std::wstring p = path;
    faux::made.push_back(p);
    if (faux::dirs.count(p) || faux::files.count(p)) return FALSE;                       // ERROR_ALREADY_EXISTS
    if (!faux::isRoot(faux::parent(p)) && !faux::dirs.count(faux::parent(p))) return FALSE;   // ERROR_PATH_NOT_FOUND
    faux::dirs.insert(p);
    return TRUE;
}

DWORD GetLastError() { return faux::lastError; }

HANDLE CreateFileW(LPCWSTR path, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD disposition, DWORD, HANDLE)
{
    const std::wstring p = path;
    faux::lastError = !faux::dirs.count(faux::parent(p)) ? ERROR_PATH_NOT_FOUND : disposition == OPEN_EXISTING && !faux::files.count(p) ? ERROR_FILE_NOT_FOUND : faux::locked ? 32 : 0;
    if (faux::lastError) return INVALID_HANDLE_VALUE;   // 32 : ERROR_SHARING_VIOLATION
    faux::files.insert(p);
    if (disposition == CREATE_ALWAYS) faux::contents[p].clear();
    void* h = faux::handle();
    faux::reads[h] = {p, 0};
    return h;
}

// Par morceaux, plus petits que ce qu'on demande.
BOOL ReadFile(HANDLE h, LPVOID buffer, DWORD size, LPDWORD n, OVERLAPPED*)
{
    auto& [path, at] = faux::reads.at(h);
    const std::string& all = faux::contents[path];
    const std::size_t part = (std::min)({static_cast<std::size_t>(size), std::size_t{5000}, all.size() - at});
    std::memcpy(buffer, all.data() + at, part);
    at += part;
    *n = static_cast<DWORD>(part);
    return TRUE;
}

BOOL WriteFile(HANDLE h, const void* data, DWORD size, LPDWORD n, OVERLAPPED*)
{
    const std::size_t part = (std::min)(static_cast<std::size_t>(size), faux::room);
    faux::contents[faux::reads.at(h).first].append(static_cast<const char*>(data), part);
    *n = static_cast<DWORD>(part);
    return part == size ? TRUE : FALSE;
}

BOOL MoveFileExW(LPCWSTR from, LPCWSTR to, DWORD flags)
{
    if (flags != MOVEFILE_REPLACE_EXISTING || !faux::files.count(from) || faux::refusals-- > 0) return FALSE;
    faux::contents[to] = faux::contents[from];
    faux::files.insert(to);
    return DeleteFileW(from);
}

BOOL DeleteFileW(LPCWSTR path)
{
    faux::contents.erase(path);
    return faux::files.erase(path) > 0 ? TRUE : FALSE;
}

BOOL CloseHandle(HANDLE h)
{
    const std::lock_guard<std::mutex> lock(faux::openMu);
    return faux::open.erase(h) > 0 ? TRUE : FALSE;
}

LSTATUS RegGetValueW(HKEY root, LPCWSTR key, LPCWSTR value, DWORD flags, LPDWORD, void* data, LPDWORD size)
{
    if (value != nullptr || flags != RRF_RT_REG_SZ) return 87;   // ERROR_INVALID_PARAMETER : la source ne lit que la valeur par défaut, un texte
    const std::wstring name = (root == HKEY_CURRENT_USER ? L"HKCU\\" : root == HKEY_LOCAL_MACHINE ? L"HKLM\\" : L"?\\") + std::wstring(key);
    const auto it = faux::registry.find(name);
    if (it == faux::registry.end()) return 2;   // ERROR_FILE_NOT_FOUND
    const std::size_t bytes = (it->second.size() + 1) * sizeof(wchar_t);
    if (bytes > *size) return 234;              // ERROR_MORE_DATA
    std::memcpy(data, it->second.c_str(), bytes);
    *size = static_cast<DWORD>(bytes);
    return ERROR_SUCCESS;
}

BOOL CreateProcessW(LPCWSTR application, LPWSTR line, LPSECURITY_ATTRIBUTES, LPSECURITY_ATTRIBUTES, BOOL inherit, DWORD, LPVOID, LPCWSTR, STARTUPINFOW* si,
                    PROCESS_INFORMATION* pi)
{
    faux::lines.push_back(line);
    if (application != nullptr || inherit != FALSE || si->cb != sizeof(STARTUPINFOW) || faux::launchFails) return FALSE;
    const std::lock_guard<std::mutex> lock(faux::mu);
    faux::exited = false;
    pi->hProcess = faux::handle();
    pi->hThread = faux::handle();
    return TRUE;
}

DWORD WaitForSingleObject(HANDLE, DWORD)
{
    std::unique_lock<std::mutex> lock(faux::mu);
    ++faux::waiting;
    faux::cv.notify_all();
    faux::cv.wait(lock, [] { return faux::exited; });
    return 0;
}

BOOL TerminateProcess(HANDLE, UINT)
{
    const std::lock_guard<std::mutex> lock(faux::mu);
    ++faux::terminated;
    faux::exited = true;
    faux::cv.notify_all();
    return TRUE;
}

DWORD GetProcessId(HANDLE h)
{
    const std::lock_guard<std::mutex> lock(faux::openMu);
    return faux::open.count(h) ? faux::kBrowser : 0;   // un handle déjà refermé ne dit plus rien
}

BOOL EnumWindows(WNDENUMPROC proc, LPARAM data)
{
    for (faux::Window& w : faux::windows)
        if (!proc(faux::handleOf(w), data)) return FALSE;
    return TRUE;
}

DWORD GetWindowThreadProcessId(HWND h, LPDWORD process)
{
    if (process) *process = faux::windowOf(h).process;
    return 1;
}

BOOL IsWindow(HWND h)
{
    for (faux::Window& w : faux::windows)
        if (faux::handleOf(w) == h) return TRUE;
    return FALSE;
}
BOOL IsWindowVisible(HWND h) { return faux::windowOf(h).visible ? TRUE : FALSE; }
int GetWindowTextW(HWND h, LPWSTR out, int room)
{
    if (room <= 0) return 0;
    const std::wstring text = faux::windowOf(h).title.substr(0, static_cast<std::size_t>(room - 1));
    std::copy(text.begin(), text.end(), out);
    out[text.size()] = L'\0';
    return static_cast<int>(text.size());
}
BOOL IsIconic(HWND h) { return faux::windowOf(h).iconic ? TRUE : FALSE; }
HWND GetForegroundWindow() { return faux::windows.empty() ? nullptr : faux::handleOf(faux::windows.front()); }
HWND GetWindow(HWND h, UINT which) { return which == GW_OWNER && faux::windowOf(h).owned ? faux::handleOf(faux::windows.front()) : nullptr; }

BOOL ShowWindowAsync(HWND h, int how)
{
    faux::did(how == SW_RESTORE ? "rouverte" : how == SW_MAXIMIZE ? "agrandie" : "?", h);
    faux::windowOf(h).iconic = false;
    return TRUE;
}

LONG GetWindowLongW(HWND h, int what) { return what == GWL_EXSTYLE && faux::windowOf(h).topmost ? WS_EX_TOPMOST : 0; }

BOOL SetWindowPos(HWND h, HWND after, int, int, int, int, UINT how)
{
    // Ni sa place, ni sa taille ne changent, elle ne prend pas le clavier, et le navigateur qui ne répondrait plus n'est pas attendu.
    const bool quiet = how == (SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS);
    faux::did(!quiet ? "?" : after == HWND_TOPMOST ? "au-dessus" : after == HWND_NOTOPMOST ? "ordinaire" : "?", h);
    return TRUE;
}

BOOL SetForegroundWindow(HWND h)
{
    faux::did("clavier", h);
    return TRUE;
}

HINSTANCE ShellExecuteW(HWND, LPCWSTR verb, LPCWSTR file, LPCWSTR, LPCWSTR, int)
{
    faux::shelled.push_back(verb);
    faux::shelled.push_back(file);
    return reinterpret_cast<HINSTANCE>(static_cast<std::intptr_t>(faux::shellResult));
}

HANDLE GetStdHandle(DWORD which)
{
    return which == STD_ERROR_HANDLE && faux::errorsHandle ? static_cast<HANDLE>(&faux::tags[7]) : nullptr;
}

HWND GetConsoleWindow()
{
    return faux::console ? static_cast<HWND>(&faux::tags[6]) : nullptr;
}

int MessageBoxW(HWND, LPCWSTR text, LPCWSTR title, UINT)
{
    faux::boxes.emplace_back(title, text);
    return 1;
}

// ----------------------------------------------------------------------------------------------------------------------
// Le banc
// ----------------------------------------------------------------------------------------------------------------------

namespace {

const wchar_t kAppPaths[] = L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\";

void say(const char* what, const std::string& value)
{
    std::printf("%s=%s\n", what, value.c_str());
}

void browser(const char* what)
{
    const fl::ihm::Browser b = fl::ihm::findBrowser();
    say(what, b.exe.empty() ? "(aucun)" : b.name + " | " + b.exe);
}

// Le navigateur lancé s'arrête : le fil qui l'attend le voit.
void exitBrowser()
{
    {
        const std::lock_guard<std::mutex> lock(faux::mu);
        faux::exited = true;
    }
    faux::cv.notify_all();
}

}  // namespace

int main()
{
    using faux::wide;

    // --- Trouver le navigateur ---
    faux::reset();
    browser("rien");
    // Edge inscrit pour la machine, Chrome pour l'utilisateur : Edge d'abord, où qu'il soit inscrit.
    faux::registry[std::wstring(L"HKLM\\") + kAppPaths + L"msedge.exe"] = L"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
    faux::registry[std::wstring(L"HKCU\\") + kAppPaths + L"chrome.exe"] = wide("C:\\Users\\Jérôme\\AppData\\Local\\Google\\Chrome\\Application\\chrome.exe");
    browser("inscrits_sans_fichier");   // inscrits, mais leurs fichiers n'y sont plus
    faux::files.insert(wide("C:\\Users\\Jérôme\\AppData\\Local\\Google\\Chrome\\Application\\chrome.exe"));
    browser("chrome_seul");
    faux::files.insert(L"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe");
    browser("edge_et_chrome");
    // L'inscription de l'utilisateur passe avant celle de la machine.
    faux::registry[std::wstring(L"HKCU\\") + kAppPaths + L"msedge.exe"] = L"D:\\Edge\\msedge.exe";
    faux::files.insert(L"D:\\Edge\\msedge.exe");
    browser("edge_utilisateur");
    // Sans registre : les dossiers habituels.
    faux::registry.clear();
    faux::files.clear();
    faux::env[L"ProgramFiles"] = L"C:\\Program Files";
    faux::env[L"LOCALAPPDATA"] = wide("C:\\Users\\Jérôme\\AppData\\Local");
    faux::files.insert(L"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe");
    browser("dossier_chrome");
    faux::files.insert(wide("C:\\Users\\Jérôme\\AppData\\Local\\Microsoft\\Edge\\Application\\msedge.exe"));
    browser("dossier_edge");
    // Celui que l'on impose : un chemin, ou un nom que Windows a inscrit.
    faux::env[L"FILAIRE_IHM_BROWSER"] = L"E:\\Outils\\Mon Navigateur\\nav.exe";
    browser("impose_absent");
    faux::files.insert(L"E:\\Outils\\Mon Navigateur\\nav.exe");
    browser("impose");
    faux::env[L"FILAIRE_IHM_BROWSER"] = L"brave";
    browser("nomme_inconnu");
    faux::registry[std::wstring(L"HKLM\\") + kAppPaths + L"brave.exe"] = L"C:\\Brave\\brave.exe";
    faux::files.insert(L"C:\\Brave\\brave.exe");
    browser("nomme");
    // Une variable plus longue que le premier tampon se lit quand même en entier.
    const std::wstring longue = L"E:\\" + std::wstring(700, L'x') + L"\\nav.exe";
    faux::env[L"FILAIRE_IHM_BROWSER"] = longue;
    faux::files.insert(longue);
    say("impose_long", fl::ihm::findBrowser().exe == faux::utf8(longue) ? "entier" : "tronqué");

    // --- Le dossier du profil ---
    faux::reset();
    say("profil_sans_dossier", fl::ihm::profileDir("Banc") .empty() ? "(vide)" : "?");
    faux::env[L"LOCALAPPDATA"] = wide("C:\\Users\\Jérôme\\AppData\\Local");
    say("profil", fl::ihm::profileDir("Banc d'essai / n°2."));
    say("profil_sans_nom", fl::ihm::profileDir("///"));
    faux::env[L"FILAIRE_IHM_PROFILE"] = L"D:\\profils\\essai";
    say("profil_impose", fl::ihm::profileDir("Banc"));

    // --- Ouvrir la fenêtre ---
    faux::reset();
    faux::env[L"LOCALAPPDATA"] = wide("C:\\Users\\Jérôme\\AppData\\Local");
    faux::dirs = {L"C:\\Users", wide("C:\\Users\\Jérôme"), wide("C:\\Users\\Jérôme\\AppData"), wide("C:\\Users\\Jérôme\\AppData\\Local")};
    faux::files.insert(L"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe");
    const fl::ihm::Browser edge{"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe", "Microsoft Edge"};
    fl::ihm::WindowSettings w;
    w.url = "http://127.0.0.1:50123/?t=0123456789abcdef0123456789abcdef";
    w.app = "Mon banc";
    w.width = 656;
    w.height = 519;
    std::atomic<long long> lifetime{-1};
    std::string error;
    const bool opened = fl::ihm::openWindow(edge, w, [&](long long ms) { lifetime = ms; }, error);
    say("ouverte", opened ? "oui" : "non : " + error);
    say("ligne", faux::utf8(faux::lines.empty() ? std::wstring() : faux::lines.back()));
    std::string created;
    for (const std::wstring& d : faux::made) created += (created.empty() ? "" : " ; ") + faux::utf8(d);
    say("dossiers_demandes", created);
    say("profil_cree", faux::dirs.count(wide("C:\\Users\\Jérôme\\AppData\\Local\\Filaire\\IHM\\Mon_banc")) ? "oui" : "non");
    say("temoin", faux::files.count(wide("C:\\Users\\Jérôme\\AppData\\Local\\Filaire\\IHM\\Mon_banc\\First Run")) ? "oui" : "non");
    {
        // Le fil attend le navigateur : il n'a encore rien dit.
        std::unique_lock<std::mutex> lock(faux::mu);
        faux::cv.wait(lock, [] { return faux::waiting > 0; });
    }
    say("avant_arret", lifetime.load() < 0 ? "rien" : "déjà dit");
    // La mettre au premier plan (le nœud « Méthode », format 52 des VI) : sa fenêtre n'est pas encore là ; puis parmi celles
    // d'un autre programme, une cachée, une qui appartient à une autre ; réduite, elle se rouvre d'abord.
    const auto front = [](const char* what) {
        faux::raised.clear();
        const bool found = fl::ihm::raiseWindow();
        say(what, std::string(found ? "trouvée" : "pas trouvée") + (faux::raised.empty() ? "" : " : " + faux::raised));
    };
    // Et celle devant laquelle s'ouvre une boîte du système : celle où l'on travaille, si c'est la sienne ; sinon, la sienne.
    const auto over = [](const char* what) {
        void* const h = fl::ihm::frontWindow();
        say(what, h ? std::to_string(faux::windowOf(static_cast<HWND>(h)).id) : "aucune");
    };
    front("devant_trop_tot");
    over("boite_trop_tot");
    faux::windows = {{1, 77}, {2, faux::kBrowser, false}, {3, faux::kBrowser, true, true}};
    front("devant_sans_la_sienne");
    over("boite_sans_la_sienne");
    faux::windows.push_back({4, faux::kBrowser, true, false, true});
    faux::windows.push_back({5, faux::kBrowser});
    over("boite");
    front("devant_reduite");
    front("devant");
    faux::windows.erase(std::next(faux::windows.begin(), 3));
    faux::windows.back().topmost = true;
    front("devant_epinglee");
    // Sa page s'est présentée : c'est cette fenêtre-là, et pas une autre que le programme a ouverte depuis, devant elle (format 56 des
    // VI, format 12 des vues). Une seconde page n'y change rien. Une fois disparue, on cherche de nouveau.
    fl::ihm::noteWindow();
    faux::windows.push_front({6, faux::kBrowser});
    front("devant_notee");
    fl::ihm::noteWindow();
    front("devant_notee_une_fois");
    // Une autre de ses fenêtres, par son titre : ni la principale, même si elle a ce titre, ni celle d'un autre programme. Un
    // navigateur peut faire suivre le titre de son nom : elle se reconnaît, à moins qu'une autre n'ait que lui.
    const auto other = [](const char* what, const char* title) {
        faux::raised.clear();
        const bool found = fl::ihm::raiseWindow(title);
        say(what, std::string(found ? "trouvée" : "pas trouvée") + (faux::raised.empty() ? "" : " : " + faux::raised));
    };
    faux::windows.back().title = wide("Événements");
    std::next(faux::windows.begin())->title = L"Alarme";   // celle d'un autre programme
    other("autre_la_principale", "Événements");
    other("autre_d_un_autre", "Alarme");
    faux::windows.front().title = wide("Événements - Navigateur");
    other("autre_suivie_de_son_nom", "Événements");
    faux::windows.insert(std::prev(faux::windows.end()), {7, faux::kBrowser, true, false, true, false, wide("Événements")});
    other("autre_par_son_titre", "Événements");
    other("autre_son_debut", "Événement");
    other("autre_sans_titre", "");
    faux::windows.erase(std::prev(faux::windows.end(), 2));
    faux::windows.pop_back();
    front("devant_disparue");
    decltype(faux::windows) others{{6, faux::kBrowser, true, true}, {1, 77}, {5, faux::kBrowser}};
    faux::windows.swap(others);
    over("boite_sur_la_sienne");
    faux::windows.swap(others);
    // Le dernier recours : arrêter le navigateur lancé. Une fois arrêté, plus rien à arrêter.
    fl::ihm::closeWindow();
    for (int k = 0; k < 2000 && lifetime.load() < 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    say("arret_dit", lifetime.load() >= 0 ? "oui" : "non");
    fl::ihm::closeWindow();
    say("arrets", std::to_string(faux::terminated));
    front("devant_arretee");
    over("boite_arretee");
    for (int k = 0; k < 2000 && faux::opened() > 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    say("handles_ouverts", std::to_string(faux::opened()));

    // Une seconde fois : le profil existe, pas de témoin de plus ; le navigateur s'arrête de lui-même.
    faux::files.erase(wide("C:\\Users\\Jérôme\\AppData\\Local\\Filaire\\IHM\\Mon_banc\\First Run"));
    faux::waiting = 0;
    lifetime = -1;
    w.width = 0;   // sans taille : celle que choisit le navigateur
    say("ouverte_2", fl::ihm::openWindow(edge, w, [&](long long ms) { lifetime = ms; }, error) ? "oui" : "non : " + error);
    say("ligne_2", faux::utf8(faux::lines.back()));
    say("temoin_2", faux::files.count(wide("C:\\Users\\Jérôme\\AppData\\Local\\Filaire\\IHM\\Mon_banc\\First Run")) ? "oui" : "non");
    {
        std::unique_lock<std::mutex> lock(faux::mu);
        faux::cv.wait(lock, [] { return faux::waiting > 0; });
    }
    exitBrowser();
    for (int k = 0; k < 2000 && lifetime.load() < 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    say("arret_2", lifetime.load() >= 0 ? "oui" : "non");
    fl::ihm::closeWindow();
    say("arrets_2", std::to_string(faux::terminated));
    for (int k = 0; k < 2000 && faux::opened() > 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    say("handles_ouverts_2", std::to_string(faux::opened()));

    // Le profil ne peut pas être créé (un fichier porte son nom) : la fenêtre s'ouvre sans profil à elle.
    faux::env[L"FILAIRE_IHM_PROFILE"] = L"C:\\Users\\profil";
    faux::files.insert(L"C:\\Users\\profil");
    faux::env[L"FILAIRE_IHM_FLAGS"] = L"  --un  --deux=2 ";
    faux::waiting = 0;
    say("ouverte_3", fl::ihm::openWindow(edge, w, nullptr, error) ? "oui" : "non : " + error);
    say("ligne_3", faux::utf8(faux::lines.back()));
    {
        std::unique_lock<std::mutex> lock(faux::mu);
        faux::cv.wait(lock, [] { return faux::waiting > 0; });
    }
    exitBrowser();
    for (int k = 0; k < 2000 && faux::opened() > 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(1));

    // --- La fenêtre au démarrage (0.62) : agrandie, en plein écran. Edge dit le plein écran à sa façon. ---
    faux::env.erase(L"FILAIRE_IHM_PROFILE");
    faux::env.erase(L"FILAIRE_IHM_FLAGS");
    w.width = 656;
    const fl::ihm::Browser chrome{"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", "Google Chrome"};
    const auto opens = [&](const char* key, const fl::ihm::Browser& b, fl::ihm::Start start) {
        w.start = start;
        faux::waiting = 0;
        say((std::string("ouverte_") + key).c_str(), fl::ihm::openWindow(b, w, nullptr, error) ? "oui" : "non : " + error);
        say((std::string("ligne_") + key).c_str(), faux::utf8(faux::lines.back()));
        {
            std::unique_lock<std::mutex> lock(faux::mu);
            faux::cv.wait(lock, [] { return faux::waiting > 0; });
        }
        faux::raised.clear();
        for (int k = 0; k < 2; ++k) fl::ihm::noteWindow();   // sa page se présente, puis se recharge
        if (start == fl::ihm::Start::Maximized) say((std::string("notee_") + key).c_str(), faux::raised.empty() ? "rien" : faux::raised);
        exitBrowser();
        for (int k = 0; k < 2000 && faux::opened() > 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    };
    opens("agrandie", edge, fl::ihm::Start::Maximized);
    const std::wstring normal = wide("C:\\Users\\Jérôme\\AppData\\Local\\Filaire\\IHM\\Mon_banc\\Default"), prefs = normal + L"\\Preferences";
    say("sans_permission", faux::dirs.count(normal) ? "un dossier" : "rien");
    w.others = true;
    opens("agrandie_seule", edge, fl::ihm::Start::Maximized);
    // Elle en ouvre d'autres : elles iront sur chaque écran. La permission s'écrit dans le profil ; elle s'ajoute à ce qui y est, sans
    // rien perdre si le fichier ne s'ouvre pas, ou si le disque est plein.
    say("permission", faux::contents[prefs]);
    const std::string before = "{\"long\":\"" + std::string(40000, 'x') + "\",\"profile\":{\"name\":\"é\"}}";
    const auto again = [&](const char* what) {
        faux::contents[prefs] = before;
        opens(what, edge, fl::ihm::Start::Maximized);
        const std::string now = faux::contents[prefs];
        say((std::string("permission_") + what).c_str(), (now == before ? "rien de changé" : now.size() > 40011 ? now.substr(40011) : now) + (faux::files.count(prefs + L".filaire") ? ", et un reste" : ""));
    };
    again("ajoutee");
    faux::refusals = 3;
    again("retenue");
    faux::refusals = 1000;
    again("refusee");
    faux::refusals = 0;
    faux::locked = true;
    again("tenue");
    faux::locked = false;
    faux::room = 100;
    again("sans_place");
    faux::room = std::string::npos;
    opens("plein_edge", edge, fl::ihm::Start::Fullscreen);
    opens("plein_chrome", chrome, fl::ihm::Start::Fullscreen);
    w.start = fl::ihm::Start::Sized;
    w.width = 0;
    for (const char* exe : {"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe", "D:\\Edge\\MSEDGE.EXE", "/usr/bin/microsoft-edge-stable",
                            "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", "C:\\Edge\\chrome.exe", ""})
        say("edge", std::string(exe) + " -> " + (fl::ihm::isEdge(fl::ihm::Browser{exe, "x"}) ? "oui" : "non"));

    // Le lancement échoue ; il n'y a pas de navigateur.
    faux::launchFails = true;
    say("echec", fl::ihm::openWindow(edge, w, nullptr, error) ? "ouverte" : error);
    say("aucun", fl::ihm::openWindow(fl::ihm::Browser{}, w, nullptr, error) ? "ouverte" : error);
    say("handles_ouverts_3", std::to_string(faux::opened()));

    // --- Le navigateur par défaut ---
    say("defaut", fl::ihm::openDefault(w.url) ? "oui" : "non");
    say("defaut_recu", faux::utf8(faux::shelled.at(0)) + " | " + faux::utf8(faux::shelled.at(1)));
    faux::shellResult = 31;   // SE_ERR_NOASSOC : rien n'est associé aux adresses
    say("defaut_sans", fl::ihm::openDefault(w.url) ? "oui" : "non");
    faux::shellResult = 2;
    say("defaut_introuvable", fl::ihm::openDefault(w.url) ? "oui" : "non");

    // --- Dire une erreur ---
    // Lancé d'un double-clic : ni console, ni sortie d'erreur. Une boîte de message.
    fl::ihm::alert("Mon banc", "La fenêtre ne s'ouvre pas : é.");
    say("boites", std::to_string(faux::boxes.size()));
    say("boite", faux::utf8(faux::boxes.at(0).first) + " | " + faux::utf8(faux::boxes.at(0).second));
    // Lancé par Filaire : pas de console, mais une sortie d'erreur qu'il lit. Pas de boîte par-dessus.
    faux::errorsHandle = true;
    fl::ihm::alert("Mon banc", "seconde");
    say("boites_avec_sortie", std::to_string(faux::boxes.size()));
    // Dans un terminal : la console.
    faux::errorsHandle = false;
    faux::console = true;
    fl::ihm::alert("Mon banc", "troisième");
    say("boites_avec_console", std::to_string(faux::boxes.size()));

    // --- Les guillemets d'une ligne de commande ---
    for (const wchar_t* a : {L"simple", L"", L"avec espace", L"a\"b", L"fin\\", L"fin espace\\", L"a\\\"b", L"C:\\Program Files\\x\\"})
        say("guillemets", faux::utf8(a) + " -> " + faux::utf8(fl::ihm::quoted(a)));
    for (const char* a : {"Banc", "Mon banc", "a/b\\c:d*e?f\"g<h>i|j", "été à Noël", "nom.", "..", "", "   "})
        say("dossier", std::string(a) + " -> " + fl::ihm::folderName(a));
    return 0;
}
