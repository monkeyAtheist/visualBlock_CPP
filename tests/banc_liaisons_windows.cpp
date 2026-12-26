// banc_liaisons_windows.cpp — la branche Windows de link_transport.cpp, exécutée sous Linux contre un faux
// Windows : des doublures des fonctions de Windows qui en reproduisent le comportement documenté, pour les
// opérations « overlapped », les pipes nommés, le port série et les programmes lancés ; depuis la 0.36,
// les programmes lancés sans interpréteur : leur ligne de commande, que le faux Windows relit comme le
// fait la bibliothèque C de Microsoft, leur bloc d'environnement, leur sortie d'erreur dans un fichier.
//
// Le faux Windows surveille aussi la discipline de qui l'appelle : deux lectures lancées à la fois sur un
// handle, un handle fermé avec une opération en cours, un handle jamais fermé, un bout de pipe dont le
// programme lancé hérite à tort : autant de fautes qu'il compte, et que le banc veut à zéro.
//
//   g++ -std=c++17 -pthread -I resources -I tests/winstub tests/banc_liaisons_windows.cpp -o banc && ./banc
#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwctype>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
// Les en-têtes standard d'abord, puis _WIN32 : la source prend ses branches Windows, que servent les
// en-têtes factices de tests/winstub, et que les doublures ci-dessous exécutent.
#define _WIN32 1
#include "link_transport.cpp"

// ====================================================================================================
// Le faux Windows
// ====================================================================================================

namespace faux {

const DWORD kPending = 0x103;         // STATUS_PENDING, dans OVERLAPPED::Internal
const DWORD kIncomplete = 996;        // ERROR_IO_INCOMPLETE
const DWORD kNotFound = 1168;         // ERROR_NOT_FOUND
const DWORD kListening = 536;         // ERROR_PIPE_LISTENING
const DWORD kInvalidParameter = 87;   // ERROR_INVALID_PARAMETER
const DWORD kBadCommand = 22;         // ERROR_BAD_COMMAND : ce que rend un port série arraché

std::mutex g;                    // tout l'état du faux Windows
std::condition_variable g_cv;    // tout changement d'état
thread_local DWORD t_error = 0;
std::vector<std::string> g_faults;   // les fautes de discipline
std::vector<std::string> g_log;      // ce que le banc veut pouvoir vérifier

void fault(const std::string& what) { g_faults.push_back(what); }

// Une opération « overlapped » en cours.
struct Op {
    OVERLAPPED* o = nullptr;
    char* in = nullptr;          // lecture : où ranger
    const char* out = nullptr;   // écriture : d'où prendre
    DWORD size = 0;
    DWORD done = 0;
    bool active = false;
};

// Un sens d'un pipe : des octets d'un bout à l'autre.
struct Pipe {
    std::string data;
    std::size_t quota = 65536;
    bool writerClosed = false;
    bool readerClosed = false;
    bool broken = false;   // port série arraché
    Op read, write;
};

struct Process;

struct H {
    enum Kind { Event, End, Process, Job, Thread, Key, File, Other } kind = Other;
    int refs = 1;              // le nôtre, et ceux des programmes lancés qui en ont hérité
    bool mine = true;          // il est encore dans notre table : nous ne l'avons pas fermé
    bool inheritable = false;
    // Event
    bool set = false;
    // End : un bout de pipe (ou un port série, dont l'autre bout est l'appareil)
    std::shared_ptr<Pipe> in, out;
    bool overlapped = false;
    bool serial = false;
    bool listening = false;        // instance de serveur sans client
    std::wstring name;             // instance de serveur : son pipe nommé
    Op connect;
    DWORD access = 0;              // instance de serveur : PIPE_ACCESS_*
    // File : un fichier ouvert pour y ajouter
    std::string file;
    // Process
    std::shared_ptr<faux::Process> process;
    // Job
    std::vector<std::shared_ptr<faux::Process>> members;
    // port série
    DCB dcb{};
    COMMTIMEOUTS timeouts{};
    bool dtr = false, rts = false, breaking = false;
    int breaks = 0;
};

struct Process {
    std::string command;
    bool direct = false;                        // lancé sans interpréteur : command est son nom, args ses arguments
    std::vector<std::string> args;
    std::map<std::string, std::string> env;     // son environnement, les noms en majuscules
    std::wstring directory;
    H* in = nullptr;    // son entrée standard (un bout de pipe, lecture)
    H* out = nullptr;   // sa sortie
    H* err = nullptr;   // sa sortie d'erreur : sa sortie, un fichier, ou rien (la console)
    std::vector<H*> inherited;
    std::atomic<bool> killed{false};
    bool exited = false;
    bool started = false;
    DWORD code = 0;
};

std::set<H*> g_handles;                              // les handles en vie
std::map<std::wstring, std::vector<H*>> g_named;     // les instances de chaque pipe nommé
std::map<std::string, H*> g_ports;                   // les ports série ouverts
std::map<std::string, std::shared_ptr<Pipe>> g_toPort, g_fromPort;   // l'appareil au bout de chaque port
std::map<std::string, std::string> g_files;          // les fichiers du faux disque, et ce qu'ils contiennent
int g_environments = 0;                              // les blocs d'environnement demandés et pas encore rendus
int g_processes = 0;

H* make(H::Kind kind)
{
    H* h = new H;
    h->kind = kind;
    g_handles.insert(h);
    return h;
}

H* of(HANDLE h)
{
    H* p = static_cast<H*>(h);
    if (!g_handles.count(p) || !p->mine) {
        fault("handle inconnu ou déjà fermé");
        return nullptr;
    }
    return p;
}

void setEvent(HANDLE e)
{
    if (H* h = e ? of(e) : nullptr) h->set = true;
    g_cv.notify_all();
}

void complete(Op& op, DWORD status, DWORD bytes)
{
    op.o->Internal = status;
    op.o->InternalHigh = bytes;
    op.active = false;
    setEvent(op.o->hEvent);
}

// Fait avancer ce qui peut l'être sur un sens de pipe.
void pump(Pipe& p)
{
    for (bool moved = true; moved;) {
        moved = false;
        if (p.write.active && p.readerClosed) {
            complete(p.write, ERROR_NO_DATA, p.write.done);
            moved = true;
        }
        if (p.write.active && p.data.size() < p.quota) {
            const std::size_t k = std::min<std::size_t>(p.quota - p.data.size(), p.write.size - p.write.done);
            p.data.append(p.write.out + p.write.done, k);
            p.write.done += static_cast<DWORD>(k);
            if (p.write.done == p.write.size) complete(p.write, 0, p.write.size);
            moved = true;
        }
        if (p.read.active && !p.data.empty()) {
            const std::size_t k = std::min<std::size_t>(p.read.size, p.data.size());
            std::memcpy(p.read.in, p.data.data(), k);
            p.data.erase(0, k);
            complete(p.read, 0, static_cast<DWORD>(k));
            moved = true;
        }
        if (p.read.active && p.broken) {
            complete(p.read, kBadCommand, 0);
            moved = true;
        }
        if (p.write.active && p.broken) {
            complete(p.write, kBadCommand, p.write.done);
            moved = true;
        }
        if (p.read.active && p.data.empty() && p.writerClosed && !p.write.active) {
            complete(p.read, ERROR_BROKEN_PIPE, 0);
            moved = true;
        }
    }
    g_cv.notify_all();
}

void closeEnd(H* h)
{
    if (h->in && h->in->read.active) fault("handle fermé avec une lecture en cours");
    if (h->out && h->out->write.active) fault("handle fermé avec une écriture en cours");
    if (h->connect.active) fault("handle fermé avec une attente de client en cours");
    if (h->in) {
        h->in->readerClosed = true;
        pump(*h->in);
    }
    if (h->out) {
        h->out->writerClosed = true;
        pump(*h->out);
    }
    if (!h->name.empty()) {
        std::vector<H*>& instances = g_named[h->name];
        instances.erase(std::remove(instances.begin(), instances.end(), h), instances.end());
        if (instances.empty()) g_named.erase(h->name);
    }
    for (auto it = g_ports.begin(); it != g_ports.end();)
        it = it->second == h ? g_ports.erase(it) : std::next(it);
}

void release(H* h)
{
    if (--h->refs > 0) return;
    if (h->kind == H::End) closeEnd(h);
    g_handles.erase(h);
    delete h;
    g_cv.notify_all();
}

// --- Ce que le banc fait du côté de l'appareil, ou regarde -------------------------------------------

// L'appareil au bout du port série envoie des octets, ou prend ceux que le programme a écrits.
void deviceSend(const std::string& port, const std::string& bytes)
{
    const std::lock_guard<std::mutex> lock(g);
    g_toPort[port]->data += bytes;
    pump(*g_toPort[port]);
}

std::string deviceTake(const std::string& port)
{
    const std::lock_guard<std::mutex> lock(g);
    Pipe& p = *g_fromPort[port];
    std::string all;
    for (;;) {
        all += p.data;
        const bool more = p.write.active;
        p.data.clear();
        pump(p);
        if (!more) break;
    }
    return all;
}

void unplug(const std::string& port)
{
    const std::lock_guard<std::mutex> lock(g);
    g_toPort[port]->broken = true;
    g_fromPort[port]->broken = true;
    pump(*g_toPort[port]);
}

int openHandles()
{
    const std::lock_guard<std::mutex> lock(g);
    return static_cast<int>(g_handles.size());
}

std::vector<std::string> faults()
{
    const std::lock_guard<std::mutex> lock(g);
    return g_faults;
}

std::string logged()
{
    const std::lock_guard<std::mutex> lock(g);
    std::string all;
    for (const std::string& s : g_log) all += s + "\n";
    g_log.clear();
    return all;
}

// --- Les programmes que le faux Windows sait « lancer » -----------------------------------------------

// Ce que lit le programme sur son entrée : 0 à la fin, ou s'il est arrêté.
std::size_t childRead(Process& p, char* buffer, std::size_t size)
{
    std::unique_lock<std::mutex> lock(g);
    Pipe& in = *p.in->in;
    g_cv.wait(lock, [&] { return p.killed.load() || !in.data.empty() || (in.writerClosed && !in.write.active); });
    if (p.killed.load() || in.data.empty()) return 0;
    const std::size_t k = std::min(size, in.data.size());
    std::memcpy(buffer, in.data.data(), k);
    in.data.erase(0, k);
    pump(in);
    return k;
}

bool childWrite(Process& p, const char* data, std::size_t size)
{
    std::unique_lock<std::mutex> lock(g);
    Pipe& out = *p.out->out;
    std::size_t done = 0;
    while (done < size) {
        g_cv.wait(lock, [&] { return p.killed.load() || out.readerClosed || out.data.size() < out.quota; });
        if (p.killed.load() || out.readerClosed) return false;
        const std::size_t k = std::min(out.quota - out.data.size(), size - done);
        out.data.append(data + done, k);
        done += k;
        pump(out);
    }
    return true;
}

// Ce que le programme écrit sur sa sortie d'erreur : dans sa sortie si elle y est jointe, dans son fichier,
// ou nulle part (la console).
void childError(Process& p, const std::string& text)
{
    if (p.err && p.err == p.out) {
        childWrite(p, text.data(), text.size());
        return;
    }
    const std::lock_guard<std::mutex> lock(g);
    if (p.err && p.err->kind == H::File) g_files[p.err->file] += text;
}

std::string upper(std::string s)
{
    for (char& c : s) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return s;
}

// Les programmes lancés sans interpréteur.
DWORD runDirect(Process& p)
{
    const std::string& c = p.command;
    if (c == "C:\\outils\\arguments.exe") {
        // Chaque argument reçu, entre crochets.
        std::string text;
        for (const std::string& a : p.args) text += "[" + a + "]\r\n";
        childWrite(p, text.data(), text.size());
        return 0;
    }
    if (c == "environnement.exe") {
        // La valeur de chaque variable nommée en argument.
        std::string text;
        for (const std::string& a : p.args) {
            const auto found = p.env.find(upper(a));
            text += found == p.env.end() ? a + " absente\r\n" : a + "=" + found->second + "\r\n";
        }
        childWrite(p, text.data(), text.size());
        return 0;
    }
    if (c == "grogne.exe") {
        std::string text;
        for (const std::string& a : p.args) text += a + "\r\n";
        childError(p, text);
        return 3;
    }
    return 9009;
}

void run(const std::shared_ptr<Process>& p)
{
    DWORD code = 0;
    const std::string& c = p->command;
    if (p->direct) {
        code = runDirect(*p);
    } else if (c == "cat") {
        char buffer[1000];
        for (std::size_t n; (n = childRead(*p, buffer, sizeof buffer)) > 0;)
            if (!childWrite(*p, buffer, n)) break;
    } else if (c.rfind("exit ", 0) == 0) {
        code = static_cast<DWORD>(std::atoi(c.c_str() + 5));
    } else if (c.rfind("bavard ", 0) == 0) {
        std::string all(static_cast<std::size_t>(std::atoi(c.c_str() + 7)), '.');
        for (std::size_t k = 0; k < all.size(); ++k) all[k] = static_cast<char>('a' + k % 26);
        childWrite(*p, all.data(), all.size());
    } else if (c == "dort" || c == "sourd") {
        std::unique_lock<std::mutex> lock(g);
        g_cv.wait(lock, [&] { return p->killed.load(); });
    } else if (c == "compte") {
        // Compte les octets de son entrée, et en écrit le nombre quand elle finit.
        char buffer[4096];
        std::size_t total = 0;
        for (std::size_t n; (n = childRead(*p, buffer, sizeof buffer)) > 0;) total += n;
        const std::string text = std::to_string(total) + "\r\n";
        childWrite(*p, text.data(), text.size());
    } else {
        childError(*p, "'" + c + "' n'est pas reconnu en tant que commande interne\r\n");
        code = 1;
    }
    const std::lock_guard<std::mutex> lock(g);
    for (H* h : p->inherited) release(h);   // le programme fini, ses handles se ferment
    p->inherited.clear();
    if (!p->killed.load()) p->code = code;
    p->exited = true;
    --g_processes;
    g_cv.notify_all();
}

std::string narrow(const std::wstring& w)
{
    std::string s;
    for (const wchar_t c : w) {
        const auto cp = static_cast<unsigned long>(c);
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

// Une ligne de commande, relue comme le fait la bibliothèque C de Microsoft (« Parsing C++ command-line
// arguments ») : le premier mot est le nom du programme, pris jusqu'au guillemet qui le ferme, ou jusqu'à
// un blanc ; ensuite, 2n « \ » devant un guillemet valent n « \ » et le guillemet ouvre ou ferme, 2n + 1
// valent n « \ » et un guillemet, et des « \ » devant autre chose restent ce qu'ils sont ; entre
// guillemets, deux guillemets à la suite en valent un. Écrit à part de ce que fait le transport : c'est ce
// lecteur qui dit si ses lignes sont justes.
std::vector<std::wstring> argvOf(const std::wstring& line)
{
    std::vector<std::wstring> words;
    std::size_t i = 0;
    std::wstring first;
    if (i < line.size() && line[i] == L'"') {
        for (++i; i < line.size() && line[i] != L'"'; ++i) first += line[i];
        if (i < line.size()) ++i;
    } else {
        for (; i < line.size() && line[i] != L' ' && line[i] != L'\t'; ++i) first += line[i];
    }
    words.push_back(first);
    for (;;) {
        while (i < line.size() && (line[i] == L' ' || line[i] == L'\t')) ++i;
        if (i >= line.size()) break;
        std::wstring word;
        bool quoted = false;
        while (i < line.size()) {
            if (!quoted && (line[i] == L' ' || line[i] == L'\t')) break;
            std::size_t slashes = 0;
            for (; i < line.size() && line[i] == L'\\'; ++i) ++slashes;
            if (i < line.size() && line[i] == L'"') {
                word.append(slashes / 2, L'\\');
                if (slashes % 2 == 1) {
                    word += L'"';
                } else if (quoted && i + 1 < line.size() && line[i + 1] == L'"') {
                    word += L'"';
                    ++i;
                } else {
                    quoted = !quoted;
                }
                ++i;
            } else {
                word.append(slashes, L'\\');
                if (i < line.size() && (quoted || (line[i] != L' ' && line[i] != L'\t'))) word += line[i++];
            }
        }
        words.push_back(word);
    }
    return words;
}

// Ce que contient un fichier du faux disque.
std::string fileText(const std::string& path)
{
    const std::lock_guard<std::mutex> lock(g);
    const auto found = g_files.find(path);
    return found == g_files.end() ? std::string("(pas de fichier)") : found->second;
}

}  // namespace faux

// ====================================================================================================
// Les doublures : les fonctions de Windows, sur le faux Windows
// ====================================================================================================

using faux::H;

DWORD GetLastError() { return faux::t_error; }
void Sleep(DWORD ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
ULONGLONG GetTickCount64()
{
    return static_cast<ULONGLONG>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
}
DWORD GetCurrentProcessId() { return 4242; }

int MultiByteToWideChar(UINT, DWORD, LPCCH text, int size, LPWSTR out, int room)
{
    // UTF-8 vers UTF-32 (le wchar_t de Linux) : assez pour les noms et les commandes du banc.
    std::wstring w;
    for (int i = 0; i < size;) {
        const auto c = static_cast<unsigned char>(text[i]);
        unsigned long cp = c;
        int more = 0;
        if (c >= 0xF0) cp = c & 0x07, more = 3;
        else if (c >= 0xE0) cp = c & 0x0F, more = 2;
        else if (c >= 0xC0) cp = c & 0x1F, more = 1;
        ++i;
        for (; more > 0 && i < size; --more, ++i) cp = (cp << 6) | (static_cast<unsigned char>(text[i]) & 0x3F);
        w += static_cast<wchar_t>(cp);
    }
    if (out && room >= static_cast<int>(w.size())) std::copy(w.begin(), w.end(), out);
    return static_cast<int>(w.size());
}

DWORD GetEnvironmentVariableW(LPCWSTR name, LPWSTR out, DWORD room)
{
    if (std::wstring(name) != L"ComSpec") return 0;
    const std::wstring value = L"C:\\Windows\\system32\\cmd.exe";
    if (room <= value.size()) return static_cast<DWORD>(value.size() + 1);
    std::wcscpy(out, value.c_str());
    return static_cast<DWORD>(value.size());
}

// L'environnement du faux Windows : celui que reçoit un programme lancé sans bloc à lui. Le système le
// tient trié ; les noms qui commencent par « = » gardent le dossier courant de chaque lecteur.
static const wchar_t kEnvironment[] = L"=C:=C:\\projets\0ComSpec=C:\\Windows\\system32\\cmd.exe\0FILAIRE_RETIREE=x\0Path=C:\\Windows\\system32\0TEMP=C:\\Temp\0";

LPWCH GetEnvironmentStringsW()
{
    const std::lock_guard<std::mutex> lock(faux::g);
    ++faux::g_environments;
    wchar_t* const copy = new wchar_t[sizeof kEnvironment / sizeof(wchar_t)];
    std::copy(std::begin(kEnvironment), std::end(kEnvironment), copy);
    return copy;
}

BOOL FreeEnvironmentStringsW(LPWCH block)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    --faux::g_environments;
    delete[] block;
    return TRUE;
}

// Comparaison ordinale, sans la casse : celle des noms de variables d'environnement.
int CompareStringOrdinal(LPCWSTR a, int na, LPCWSTR b, int nb, BOOL ignoreCase)
{
    const std::wstring x(a, static_cast<std::size_t>(na)), y(b, static_cast<std::size_t>(nb));
    for (std::size_t k = 0; k < x.size() && k < y.size(); ++k) {
        const wint_t cx = ignoreCase ? std::towupper(static_cast<wint_t>(x[k])) : static_cast<wint_t>(x[k]);
        const wint_t cy = ignoreCase ? std::towupper(static_cast<wint_t>(y[k])) : static_cast<wint_t>(y[k]);
        if (cx != cy) return cx < cy ? CSTR_LESS_THAN : CSTR_GREATER_THAN;
    }
    return x.size() == y.size() ? CSTR_EQUAL : x.size() < y.size() ? CSTR_LESS_THAN : CSTR_GREATER_THAN;
}

HANDLE GetStdHandle(DWORD) { return reinterpret_cast<HANDLE>(static_cast<long long>(0x57D)); }   // la console : pas un handle du faux Windows

BOOL CloseHandle(HANDLE h)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* p = faux::of(h);
    if (!p) return FALSE;
    p->mine = false;
    faux::release(p);
    return TRUE;
}

BOOL SetHandleInformation(HANDLE h, DWORD mask, DWORD flags)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (H* p = faux::of(h))
        if (mask & HANDLE_FLAG_INHERIT) p->inheritable = (flags & HANDLE_FLAG_INHERIT) != 0;
    return TRUE;
}

// --- Événements, attentes ----------------------------------------------------------------------------

HANDLE CreateEventW(LPSECURITY_ATTRIBUTES, BOOL manual, BOOL initial, LPCWSTR)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (!manual) faux::fault("événement à remise automatique");
    H* h = faux::make(H::Event);
    h->set = initial != 0;
    return h;
}

BOOL ResetEvent(HANDLE e)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (H* h = faux::of(e)) h->set = false;
    return TRUE;
}

BOOL SetEvent(HANDLE e)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    faux::setEvent(e);
    return TRUE;
}

DWORD WaitForSingleObject(HANDLE handle, DWORD ms)
{
    std::unique_lock<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    if (!h) return 0xFFFFFFFF;
    const auto ready = [&] {
        if (!faux::g_handles.count(h)) return true;
        return h->kind == H::Process ? h->process->exited : h->set;
    };
    if (ms == INFINITE)
        faux::g_cv.wait(lock, ready);
    else if (!faux::g_cv.wait_for(lock, std::chrono::milliseconds(ms), ready))
        return WAIT_TIMEOUT;
    return WAIT_OBJECT_0;
}

BOOL GetOverlappedResult(HANDLE, OVERLAPPED* o, LPDWORD bytes, BOOL wait)
{
    std::unique_lock<std::mutex> lock(faux::g);
    if (o->Internal == faux::kPending) {
        if (!wait) {
            faux::t_error = faux::kIncomplete;
            return FALSE;
        }
        faux::g_cv.wait(lock, [&] { return o->Internal != faux::kPending; });
    }
    *bytes = static_cast<DWORD>(o->InternalHigh);
    if (o->Internal != 0) {
        faux::t_error = static_cast<DWORD>(o->Internal);
        return FALSE;
    }
    return TRUE;
}

BOOL CancelIoEx(HANDLE handle, OVERLAPPED* o)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    if (!h || h->kind != H::End) return FALSE;
    faux::Op* ops[] = {h->in ? &h->in->read : nullptr, h->out ? &h->out->write : nullptr, &h->connect};
    for (faux::Op* op : ops) {
        if (!op || !op->active || op->o != o) continue;
        faux::complete(*op, ERROR_OPERATION_ABORTED, 0);   // (le vrai ne dit pas toujours ce qui était déjà parti)
        faux::g_log.push_back("annulation");
        return TRUE;
    }
    faux::t_error = faux::kNotFound;
    return FALSE;
}

// --- Lire, écrire ------------------------------------------------------------------------------------

BOOL ReadFile(HANDLE handle, LPVOID buffer, DWORD size, LPDWORD got, OVERLAPPED* o)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    *got = 0;
    if (!h || h->kind != H::End || !h->in) {
        faux::t_error = 6;
        return FALSE;
    }
    if (!h->overlapped || !o) faux::fault("lecture sans OVERLAPPED");
    if (h->listening) {
        faux::t_error = faux::kListening;
        return FALSE;
    }
    faux::Pipe& p = *h->in;
    if (p.read.active) faux::fault("deux lectures lancées à la fois sur un handle");
    faux::pump(p);
    if (H* e = faux::of(o->hEvent)) e->set = false;   // le système remet l'événement à zéro quand l'opération commence
    if (p.broken) {
        faux::t_error = faux::kBadCommand;
        return FALSE;
    }
    if (!p.data.empty()) {
        const std::size_t k = std::min<std::size_t>(size, p.data.size());
        std::memcpy(buffer, p.data.data(), k);
        p.data.erase(0, k);
        o->Internal = 0;
        o->InternalHigh = k;
        faux::setEvent(o->hEvent);
        *got = static_cast<DWORD>(k);
        faux::pump(p);
        return TRUE;
    }
    if (p.writerClosed) {
        faux::t_error = ERROR_BROKEN_PIPE;
        return FALSE;
    }
    p.read = faux::Op{o, static_cast<char*>(buffer), nullptr, size, 0, true};
    o->Internal = faux::kPending;
    faux::t_error = ERROR_IO_PENDING;
    return FALSE;
}

BOOL WriteFile(HANDLE handle, const void* buffer, DWORD size, LPDWORD done, OVERLAPPED* o)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    *done = 0;
    if (!h || h->kind != H::End || !h->out) {
        faux::t_error = 6;
        return FALSE;
    }
    if (!h->overlapped || !o) faux::fault("écriture sans OVERLAPPED");
    if (h->listening) {
        faux::t_error = faux::kListening;
        return FALSE;
    }
    faux::Pipe& p = *h->out;
    if (p.write.active) faux::fault("deux écritures lancées à la fois sur un handle");
    if (H* e = faux::of(o->hEvent)) e->set = false;
    if (p.broken) {
        faux::t_error = faux::kBadCommand;
        return FALSE;
    }
    if (p.readerClosed) {
        faux::t_error = ERROR_NO_DATA;
        return FALSE;
    }
    p.write = faux::Op{o, nullptr, static_cast<const char*>(buffer), size, 0, true};
    o->Internal = faux::kPending;
    faux::pump(p);
    if (p.write.active) {
        faux::t_error = ERROR_IO_PENDING;
        return FALSE;
    }
    *done = static_cast<DWORD>(o->InternalHigh);
    if (o->Internal != 0) {
        faux::t_error = static_cast<DWORD>(o->Internal);
        return FALSE;
    }
    return TRUE;
}

BOOL PeekNamedPipe(HANDLE handle, LPVOID, DWORD, LPDWORD, LPDWORD available, LPDWORD)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    if (!h || h->kind != H::End || !h->in || h->serial) {
        faux::fault("PeekNamedPipe sur autre chose qu'un pipe lisible");
        return FALSE;
    }
    faux::pump(*h->in);
    *available = static_cast<DWORD>(h->in->data.size());
    if (h->in->data.empty() && h->in->writerClosed) {
        faux::t_error = ERROR_BROKEN_PIPE;
        return FALSE;
    }
    return TRUE;
}

// --- Pipes nommés ------------------------------------------------------------------------------------

HANDLE CreateNamedPipeW(LPCWSTR name, DWORD open, DWORD mode, DWORD most, DWORD outSize, DWORD, DWORD, LPSECURITY_ATTRIBUTES sa)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const std::wstring key = name;
    if (key.rfind(L"\\\\.\\pipe\\", 0) != 0 || key.size() <= 9) {
        faux::t_error = 123;   // ERROR_INVALID_NAME
        return INVALID_HANDLE_VALUE;
    }
    if (!(open & FILE_FLAG_OVERLAPPED)) faux::fault("pipe créé sans FILE_FLAG_OVERLAPPED");
    if (!(mode & PIPE_REJECT_REMOTE_CLIENTS)) faux::fault("pipe ouvert aux autres machines");
    if (sa && sa->bInheritHandle) faux::fault("notre bout de pipe est héritable");
    const auto found = faux::g_named.find(key);
    if (found != faux::g_named.end()) {
        if (open & FILE_FLAG_FIRST_PIPE_INSTANCE) {
            faux::t_error = ERROR_ACCESS_DENIED;
            return INVALID_HANDLE_VALUE;
        }
        if (found->second.size() >= most) {
            faux::t_error = ERROR_PIPE_BUSY;
            return INVALID_HANDLE_VALUE;
        }
    }
    H* h = faux::make(H::End);
    h->overlapped = true;
    h->listening = true;
    h->name = key;
    h->access = open & 3;
    // Un sens que l'instance n'a pas reste absent : y lire ou y écrire échoue.
    if (h->access & PIPE_ACCESS_INBOUND) h->in = std::make_shared<faux::Pipe>();
    if (h->access & PIPE_ACCESS_OUTBOUND) {
        h->out = std::make_shared<faux::Pipe>();
        h->out->quota = outSize ? outSize : 4096;
    }
    faux::g_named[key].push_back(h);
    faux::g_cv.notify_all();
    return h;
}

BOOL ConnectNamedPipe(HANDLE handle, OVERLAPPED* o)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    if (!h || h->name.empty() || !o) {
        faux::t_error = 6;
        return FALSE;
    }
    if (H* e = faux::of(o->hEvent)) e->set = false;
    if (!h->listening) {
        // Un client est déjà là ; ou déjà reparti.
        const bool gone = (h->in && h->in->writerClosed) || (h->out && h->out->readerClosed);
        faux::t_error = gone ? ERROR_NO_DATA : ERROR_PIPE_CONNECTED;
        return FALSE;
    }
    if (h->connect.active) faux::fault("deux attentes de client à la fois sur une instance");
    h->connect = faux::Op{o, nullptr, nullptr, 0, 0, true};
    o->Internal = faux::kPending;
    faux::t_error = ERROR_IO_PENDING;
    return FALSE;
}

BOOL WaitNamedPipeW(LPCWSTR name, DWORD ms)
{
    std::unique_lock<std::mutex> lock(faux::g);
    const std::wstring key = name;
    const auto free = [&] {
        const auto found = faux::g_named.find(key);
        if (found == faux::g_named.end()) return false;
        for (const H* h : found->second)
            if (h->listening) return true;
        return false;
    };
    if (faux::g_named.find(key) == faux::g_named.end()) {
        faux::t_error = ERROR_FILE_NOT_FOUND;
        return FALSE;
    }
    return faux::g_cv.wait_for(lock, std::chrono::milliseconds(ms), free) ? TRUE : FALSE;
}

HANDLE CreateFileW(LPCWSTR name, DWORD access, DWORD share, LPSECURITY_ATTRIBUTES sa, DWORD disposition, DWORD flags, HANDLE)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const std::wstring key = name;
    if (key.rfind(L"\\\\", 0) != 0) {
        // Un fichier du faux disque (« C:\… », et non « \\.\pipe\… » ou « \\poste\… »), ouvert pour y ajouter : la
        // sortie d'erreur d'un programme lancé.
        const std::string path = faux::narrow(key);
        if (path.rfind("C:\\interdit\\", 0) == 0) {
            faux::t_error = ERROR_ACCESS_DENIED;
            return INVALID_HANDLE_VALUE;
        }
        if (access != FILE_APPEND_DATA || disposition != OPEN_ALWAYS) faux::fault("fichier ouvert autrement que pour y ajouter");
        if (!(share & FILE_SHARE_READ)) faux::fault("fichier que personne ne peut lire pendant qu'il s'écrit");
        H* file = faux::make(H::File);
        file->file = path;
        file->inheritable = sa && sa->bInheritHandle;
        faux::g_files[path];
        return file;
    }
    const auto found = faux::g_named.find(key);
    if (found == faux::g_named.end()) {
        faux::t_error = ERROR_FILE_NOT_FOUND;
        return INVALID_HANDLE_VALUE;
    }
    H* server = nullptr;
    for (H* h : found->second)
        if (h->listening && !server) server = h;
    if (!server) {
        faux::t_error = ERROR_PIPE_BUSY;
        return INVALID_HANDLE_VALUE;
    }
    // Le client ne lit que ce que le serveur écrit, et n'écrit que ce que le serveur lit.
    const bool reads = (access & GENERIC_READ) != 0, writes = (access & GENERIC_WRITE) != 0;
    if ((reads && !server->out) || (writes && !server->in) || (!reads && !writes)) {
        faux::t_error = ERROR_ACCESS_DENIED;
        return INVALID_HANDLE_VALUE;
    }
    H* client = faux::make(H::End);
    client->overlapped = (flags & FILE_FLAG_OVERLAPPED) != 0;
    client->inheritable = sa && sa->bInheritHandle;
    if (reads) client->in = server->out;
    if (writes) client->out = server->in;
    // Un sens que le client n'a pas demandé est fermé de son côté.
    if (!reads && server->out) server->out->readerClosed = true;
    if (!writes && server->in) server->in->writerClosed = true;
    server->listening = false;
    if (server->connect.active) faux::complete(server->connect, 0, 0);
    faux::g_log.push_back(std::string("client ") + (client->overlapped ? "overlapped" : "ordinaire") +
                          ((flags & SECURITY_SQOS_PRESENT) && (flags & SECURITY_IDENTIFICATION) ? " identification" : ""));
    faux::g_cv.notify_all();
    return client;
}

// --- Port série --------------------------------------------------------------------------------------

HANDLE CreateFileA(LPCSTR path, DWORD access, DWORD share, LPSECURITY_ATTRIBUTES, DWORD, DWORD flags, HANDLE)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const std::string p = path;
    faux::g_log.push_back("ouvre " + p);
    if (p == "\\\\.\\COM8" || faux::g_ports.count(p)) {
        faux::t_error = ERROR_ACCESS_DENIED;
        return INVALID_HANDLE_VALUE;
    }
    if (p != "\\\\.\\COM7" && p != "\\\\.\\COM12" && p != "\\\\.\\CNCA0" && p != "\\\\.\\NUL") {
        faux::t_error = ERROR_FILE_NOT_FOUND;
        return INVALID_HANDLE_VALUE;
    }
    if (!(flags & FILE_FLAG_OVERLAPPED)) faux::fault("port série ouvert sans FILE_FLAG_OVERLAPPED");
    if (share != 0 || access != (GENERIC_READ | GENERIC_WRITE)) faux::fault("port série ouvert en partage, ou dans un seul sens");
    H* h = faux::make(H::End);
    h->overlapped = true;
    h->serial = p != "\\\\.\\NUL";
    h->in = std::make_shared<faux::Pipe>();
    h->out = std::make_shared<faux::Pipe>();
    faux::g_ports[p] = h;
    const std::string port = p.substr(4);
    faux::g_toPort[port] = h->in;
    faux::g_fromPort[port] = h->out;
    return h;
}

static H* port(HANDLE handle)
{
    H* h = faux::of(handle);
    if (h && h->kind == H::End && h->serial) return h;
    faux::t_error = 1;   // ERROR_INVALID_FUNCTION : pas un port série
    return nullptr;
}

BOOL GetCommState(HANDLE handle, DCB* d)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    std::memset(d, 0, sizeof *d);
    d->DCBlength = sizeof *d;
    d->BaudRate = 9600;
    d->ByteSize = 8;
    d->fAbortOnError = 1;   // un pilote qui l'aurait laissé : à nous de le retirer
    return TRUE;
}

BOOL SetCommState(HANDLE handle, DCB* d)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h || d->BaudRate == 12345) {
        faux::t_error = faux::kInvalidParameter;
        return FALSE;
    }
    h->dcb = *d;
    h->dtr = d->fDtrControl == DTR_CONTROL_ENABLE;
    h->rts = d->fRtsControl == RTS_CONTROL_ENABLE;
    return TRUE;
}

BOOL SetCommTimeouts(HANDLE handle, COMMTIMEOUTS* t)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    h->timeouts = *t;
    // Le faux port lit comme le vrai le fait avec ces délais-là : une lecture finit au premier octet.
    if (t->ReadIntervalTimeout != MAXDWORD || t->ReadTotalTimeoutMultiplier != MAXDWORD || t->ReadTotalTimeoutConstant == 0 ||
        t->ReadTotalTimeoutConstant >= MAXDWORD)
        faux::fault("délais de lecture du port série inattendus");
    if (t->WriteTotalTimeoutMultiplier != 0 || t->WriteTotalTimeoutConstant != 0) faux::fault("délai d'écriture du port série inattendu");
    return TRUE;
}

BOOL SetupComm(HANDLE handle, DWORD, DWORD)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    return port(handle) ? TRUE : FALSE;
}

BOOL PurgeComm(HANDLE handle, DWORD flags)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    if (flags & PURGE_RXCLEAR) h->in->data.clear();
    faux::g_log.push_back("purge " + std::to_string(flags));
    return TRUE;
}

BOOL ClearCommError(HANDLE handle, LPDWORD errors, COMSTAT* status)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    *errors = 0;
    std::memset(status, 0, sizeof *status);
    status->cbInQue = static_cast<DWORD>(h->in->data.size());
    return TRUE;
}

BOOL EscapeCommFunction(HANDLE handle, DWORD what)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    if ((what == SETRTS || what == CLRRTS) && h->dcb.fRtsControl == RTS_CONTROL_HANDSHAKE) {
        faux::t_error = faux::kInvalidParameter;   // RTS est au pilote
        return FALSE;
    }
    if (what == SETDTR) h->dtr = true;
    if (what == CLRDTR) h->dtr = false;
    if (what == SETRTS) h->rts = true;
    if (what == CLRRTS) h->rts = false;
    return TRUE;
}

BOOL GetCommModemStatus(HANDLE handle, LPDWORD status)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    if (!port(handle)) return FALSE;
    *status = MS_CTS_ON | MS_RLSD_ON;
    return TRUE;
}

BOOL SetCommBreak(HANDLE handle)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    h->breaking = true;
    return TRUE;
}

BOOL ClearCommBreak(HANDLE handle)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = port(handle);
    if (!h) return FALSE;
    if (h->breaking) ++h->breaks;
    h->breaking = false;
    return TRUE;
}

LONG RegOpenKeyExA(HKEY, LPCSTR path, DWORD, DWORD, HKEY* key)
{
    *key = reinterpret_cast<HKEY>(static_cast<long long>(0x200));
    return std::string(path) == "HARDWARE\\DEVICEMAP\\SERIALCOMM" ? ERROR_SUCCESS : 2;
}

LONG RegEnumValueA(HKEY, DWORD i, LPSTR name, LPDWORD nameSize, LPDWORD, LPDWORD type, LPBYTE data, LPDWORD dataSize)
{
    static const char* ports[][2] = {{"\\Device\\Serial0", "COM10"}, {"\\Device\\VCP0", "COM3"}, {"\\Device\\com0com10", "CNCA0"}, {"\\Device\\Usb", "COM2"}};
    if (i >= 4) return ERROR_NO_MORE_ITEMS;
    std::strcpy(name, ports[i][0]);
    *nameSize = static_cast<DWORD>(std::strlen(name));
    *type = REG_SZ;
    std::strcpy(reinterpret_cast<char*>(data), ports[i][1]);
    *dataSize = static_cast<DWORD>(std::strlen(ports[i][1]) + 1);
    return ERROR_SUCCESS;
}

LONG RegCloseKey(HKEY) { return ERROR_SUCCESS; }

// --- Programmes --------------------------------------------------------------------------------------

void InitializeCriticalSection(CRITICAL_SECTION* cs) { cs->DebugInfo = new std::recursive_mutex; }
void EnterCriticalSection(CRITICAL_SECTION* cs) { static_cast<std::recursive_mutex*>(cs->DebugInfo)->lock(); }
void LeaveCriticalSection(CRITICAL_SECTION* cs) { static_cast<std::recursive_mutex*>(cs->DebugInfo)->unlock(); }

BOOL CreateProcessW(LPCWSTR, LPWSTR line, LPSECURITY_ATTRIBUTES, LPSECURITY_ATTRIBUTES, BOOL inherit, DWORD flags, LPVOID environment, LPCWSTR directory,
                    STARTUPINFOW* si, PROCESS_INFORMATION* pi)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    const std::string text = faux::narrow(line);
    faux::g_log.push_back("lance " + text);
    const std::string before = "\"C:\\Windows\\system32\\cmd.exe\" /d /s /c \"chcp 65001 >nul 2>&1 & ";
    const bool shell = text.rfind(before, 0) == 0 && text.back() == '"';
    std::shared_ptr<faux::Process> p = std::make_shared<faux::Process>();
    if (shell) {
        p->command = text.substr(before.size(), text.size() - before.size() - 1);
    } else {
        // Sans interpréteur : le système cherche le programme nommé par le premier mot de la ligne.
        const std::vector<std::wstring> words = faux::argvOf(line);
        p->direct = true;
        p->command = faux::narrow(words[0]);
        for (std::size_t k = 1; k < words.size(); ++k) p->args.push_back(faux::narrow(words[k]));
        if (p->command != "C:\\outils\\arguments.exe" && p->command != "environnement.exe" && p->command != "grogne.exe") {
            faux::t_error = p->command.find('\\') == std::string::npos ? ERROR_FILE_NOT_FOUND : ERROR_PATH_NOT_FOUND;
            return FALSE;
        }
    }
    if (directory && std::wstring(directory) == L"C:\\absent") {
        faux::t_error = ERROR_DIRECTORY;
        return FALSE;
    }
    if (!inherit || !(flags & CREATE_SUSPENDED) || !(si->dwFlags & STARTF_USESTDHANDLES)) faux::fault("lancement sans héritage, non suspendu, ou sans handles standard");
    // Son environnement : le bloc reçu, ou celui du faux Windows. Un bloc doit être annoncé en UTF-16, trié
    // par nom sans la casse, sans nom en double, et fini par deux zéros.
    if ((environment != nullptr) != ((flags & CREATE_UNICODE_ENVIRONMENT) != 0)) faux::fault("bloc d'environnement sans CREATE_UNICODE_ENVIRONMENT, ou l'inverse");
    std::wstring previous;
    for (const wchar_t* e = environment ? static_cast<const wchar_t*>(environment) : kEnvironment; *e; e += std::wcslen(e) + 1) {
        const std::wstring entry = e;
        const std::size_t eq = entry.find(L'=', 1);
        if (eq == std::wstring::npos) {
            faux::fault("entrée d'environnement sans « = »");
            continue;
        }
        const std::wstring name = entry.substr(0, eq);
        if (!previous.empty() && CompareStringOrdinal(previous.c_str(), static_cast<int>(previous.size()), name.c_str(), static_cast<int>(name.size()), TRUE) != CSTR_LESS_THAN)
            faux::fault("bloc d'environnement mal trié, ou un nom en double : " + faux::narrow(name));
        previous = name;
        if (entry.size() == eq + 1) faux::fault("variable d'environnement vide : " + faux::narrow(name));
        p->env[faux::upper(faux::narrow(name))] = faux::narrow(entry.substr(eq + 1));
    }
    if (directory) p->directory = directory;
    p->in = faux::of(si->hStdInput);
    p->out = faux::of(si->hStdOutput);
    if (si->hStdError == si->hStdOutput) {
        p->err = p->out;
    } else if (si->hStdError != GetStdHandle(STD_ERROR_HANDLE)) {
        p->err = faux::of(si->hStdError);
        if (p->err && (p->err->kind != H::File || !p->err->inheritable)) faux::fault("sortie d'erreur du programme : ni un fichier, ni héritable");
    }
    if (!p->in || !p->out) return FALSE;
    if (!p->in->inheritable || !p->out->inheritable) faux::fault("handle standard du programme non héritable");
    if (p->in->overlapped || p->out->overlapped) faux::fault("handle standard du programme « overlapped »");
    // Le programme hérite de tout handle héritable, qu'on le veuille ou non.
    for (H* h : faux::g_handles) {
        if (!h->inheritable || !h->mine) continue;
        if (h != p->in && h != p->out && h != p->err) faux::fault("le programme lancé hérite d'un handle qui n'est pas pour lui");
        ++h->refs;
        p->inherited.push_back(h);
    }
    H* process = faux::make(H::Process);
    process->process = p;
    H* thread = faux::make(H::Thread);
    thread->process = p;
    pi->hProcess = process;
    pi->hThread = thread;
    ++faux::g_processes;
    return TRUE;
}

DWORD ResumeThread(HANDLE handle)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* h = faux::of(handle);
    if (!h || h->kind != H::Thread || h->process->started) return static_cast<DWORD>(-1);
    h->process->started = true;
    std::thread(faux::run, h->process).detach();
    return 1;
}

HANDLE CreateJobObjectW(LPSECURITY_ATTRIBUTES, LPCWSTR)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    return faux::make(H::Job);
}

BOOL AssignProcessToJobObject(HANDLE job, HANDLE process)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* j = faux::of(job);
    H* p = faux::of(process);
    if (!j || !p) return FALSE;
    if (p->process->started) faux::fault("programme rattaché au Job après son départ");
    j->members.push_back(p->process);
    return TRUE;
}

static void stopProcess(const std::shared_ptr<faux::Process>& p, UINT code)
{
    if (p->exited || p->killed.load()) return;
    p->code = code;
    p->killed = true;
    faux::g_cv.notify_all();
}

BOOL TerminateJobObject(HANDLE job, UINT code)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* j = faux::of(job);
    if (!j) return FALSE;
    for (const auto& p : j->members) stopProcess(p, code);
    return TRUE;
}

BOOL TerminateProcess(HANDLE process, UINT code)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* p = faux::of(process);
    if (!p) return FALSE;
    stopProcess(p->process, code);
    return TRUE;
}

BOOL GetExitCodeProcess(HANDLE process, LPDWORD code)
{
    const std::lock_guard<std::mutex> lock(faux::g);
    H* p = faux::of(process);
    if (!p) return FALSE;
    *code = p->process->exited ? p->process->code : STILL_ACTIVE;
    return TRUE;
}

// --- Winsock : absent de ce banc (TCP et UDP ont le même code que sous Linux, où ils sont exécutés) -----

int WSAStartup(WORD, WSADATA*) { return 0; }
int WSAPoll(WSAPOLLFD*, ULONG, int) { return -1; }
int WSAGetLastError() { return 0; }
int getaddrinfo(const char*, const char*, const struct addrinfo*, struct addrinfo**) { return 11001; }   // WSAHOST_NOT_FOUND
void freeaddrinfo(struct addrinfo*) {}
int getnameinfo(const struct sockaddr*, socklen_t, char*, DWORD, char*, DWORD, int) { return 1; }
SOCKET socket(int, int, int) { return INVALID_SOCKET; }
int closesocket(SOCKET) { return 0; }
int ioctlsocket(SOCKET, long, u_long*) { return 0; }
int setsockopt(SOCKET, int, int, const char*, int) { return 0; }
int getsockopt(SOCKET, int, int, char*, socklen_t*) { return 0; }
int getsockname(SOCKET, struct sockaddr*, socklen_t*) { return -1; }
int getpeername(SOCKET, struct sockaddr*, socklen_t*) { return -1; }
int bind(SOCKET, const struct sockaddr*, int) { return -1; }
int listen(SOCKET, int) { return -1; }
SOCKET accept(SOCKET, struct sockaddr*, int*) { return INVALID_SOCKET; }
int connect(SOCKET, const struct sockaddr*, int) { return -1; }
int recv(SOCKET, char*, int, int) { return -1; }
int send(SOCKET, const char*, int, int) { return -1; }
int sendto(SOCKET, const char*, int, int, const struct sockaddr*, int) { return -1; }
int recvfrom(SOCKET, char*, int, int, struct sockaddr*, socklen_t*) { return -1; }
int shutdown(SOCKET, int) { return 0; }
unsigned short htons(unsigned short x) { return static_cast<unsigned short>((x << 8) | (x >> 8)); }
unsigned short ntohs(unsigned short x) { return htons(x); }
unsigned long htonl(unsigned long x) { return x; }
unsigned long ntohl(unsigned long x) { return x; }

// ====================================================================================================
// Le banc
// ====================================================================================================

static std::atomic<int> g_checks{0};
#define VERIFIE(c)                                                       \
    do {                                                                 \
        ++g_checks;                                                      \
        if (!(c)) {                                                      \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);          \
            for (const std::string& f : faux::faults()) std::printf("  faute : %s\n", f.c_str()); \
            std::fflush(stdout);                                         \
            std::_Exit(1);                                               \
        }                                                                \
    } while (0)

using namespace fl::link;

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

static bool contient(const std::string& s, const std::string& what) { return s.find(what) != std::string::npos; }

static double depuis(std::chrono::steady_clock::time_point t0)
{
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}

// Tout ce qui arrive dans le délai, jusqu'à size octets ou la fin.
static std::string lis(Stream& s, std::size_t size, int ms, bool* fin = nullptr)
{
    std::string all;
    char buffer[5000];
    bool closed = false;
    const auto t0 = std::chrono::steady_clock::now();
    while (all.size() < size && !closed) {
        const int left = ms - static_cast<int>(depuis(t0));
        if (left <= 0) break;
        all.append(buffer, s.receive(buffer, std::min(sizeof buffer, size - all.size()), std::min(left, 50), closed));
    }
    if (fin) *fin = closed;
    return all;
}

// Tout écrire, dans le délai ; faux s'il passe.
static bool ecris(Stream& s, const std::string& data, int ms)
{
    std::size_t done = 0;
    const auto t0 = std::chrono::steady_clock::now();
    while (done < data.size()) {
        const int left = ms - static_cast<int>(depuis(t0));
        if (left <= 0) return false;
        done += s.send(data.data() + done, data.size() - done, std::min(left, 50));
    }
    return s.flush(std::max(0, ms - static_cast<int>(depuis(t0))));
}

static void serie()
{
    SerialSettings c;
    c.port = "COM7";
    c.baud = 9600;
    c.bits = 7;
    c.stop = 2;
    c.parity = "even";
    c.flow = "rtscts";
    c.dtr = false;
    {
        const std::unique_ptr<Stream> s = openSerial(c);
        VERIFIE(contient(faux::logged(), "ouvre \\\\.\\COM7\npurge " + std::to_string(PURGE_RXCLEAR | PURGE_TXCLEAR)));
        VERIFIE(s->name() == "COM7 à 9600 bauds (7E2)" && s->serial() && !s->process());
        {
            const std::lock_guard<std::mutex> lock(faux::g);
            const DCB& d = faux::g_ports["\\\\.\\COM7"]->dcb;
            VERIFIE(d.BaudRate == 9600 && d.ByteSize == 7 && d.StopBits == TWOSTOPBITS && d.Parity == EVENPARITY);
            VERIFIE(d.fBinary == 1 && d.fParity == 1 && d.fOutxCtsFlow == 1 && d.fRtsControl == RTS_CONTROL_HANDSHAKE);
            VERIFIE(d.fDtrControl == DTR_CONTROL_DISABLE && d.fOutX == 0 && d.fInX == 0 && d.fAbortOnError == 0);
        }
        // Lire : rien, puis ce que l'appareil envoie ; un délai qui passe ne perd rien.
        char buffer[100];
        bool closed = true;
        auto t0 = std::chrono::steady_clock::now();
        VERIFIE(s->receive(buffer, sizeof buffer, 60, closed) == 0 && !closed);
        VERIFIE(depuis(t0) >= 55 && depuis(t0) < 500);
        VERIFIE(s->receive(buffer, sizeof buffer, 0, closed) == 0 && !closed);
        VERIFIE(s->pending() == 0);
        faux::deviceSend("COM7", "OK\r\n");
        VERIFIE(s->pending() == 4);
        VERIFIE(s->receive(buffer, 2, 1000, closed) == 2 && std::string(buffer, 2) == "OK");
        VERIFIE(s->pending() == 2);
        VERIFIE(s->receive(buffer, sizeof buffer, 0, closed) == 2 && std::string(buffer, 2) == "\r\n");
        // Une lecture lancée est servie dès que l'appareil parle, pendant qu'un autre fil écrit.
        {
            std::string recu;
            std::thread lecteur([&] { recu = lis(*s, 5, 3000); });
            std::this_thread::sleep_for(std::chrono::milliseconds(40));
            VERIFIE(ecris(*s, "MESURE?\n", 1000));
            VERIFIE(faux::deviceTake("COM7") == "MESURE?\n");
            faux::deviceSend("COM7", "1.25\n");
            lecteur.join();
            VERIFIE(recu == "1.25\n");
        }
        // Jeter ce qui attend : dans le tampon du flux comme dans celui du pilote.
        faux::deviceSend("COM7", "abc");
        VERIFIE(s->receive(buffer, 1, 1000, closed) == 1);
        faux::deviceSend("COM7", "def");
        VERIFIE(s->pending() == 5);
        s->discard();
        VERIFIE(s->pending() == 0 && s->receive(buffer, sizeof buffer, 0, closed) == 0);
        // L'appareil ne prend plus rien (contrôle de flux) : l'écriture reste lancée, le délai passe, rien
        // n'est annulé ; l'appareil reprend, tout arrive, dans l'ordre, une fois.
        {
            const std::lock_guard<std::mutex> lock(faux::g);
            faux::g_fromPort["COM7"]->quota = 10;
        }
        std::string gros(20000, '.');
        for (std::size_t k = 0; k < gros.size(); ++k) gros[k] = static_cast<char>('A' + k % 26);
        t0 = std::chrono::steady_clock::now();
        std::size_t pris = 0;
        while (depuis(t0) < 120) pris += s->send(gros.data() + pris, gros.size() - pris, 20);
        VERIFIE(pris == 8192 && depuis(t0) < 1000);   // un tampon du flux, pas plus : l'écriture précédente n'a pas fini
        VERIFIE(!s->flush(0) && !contient(faux::logged(), "annulation"));
        std::string arrive;
        std::thread appareil([&] {
            while (arrive.size() < gros.size()) {
                arrive += faux::deviceTake("COM7");
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
        });
        // (L'écriture reprend où elle en était : on ne renvoie que ce que send n'avait pas pris.)
        VERIFIE(ecris(*s, gros.substr(pris), 5000));
        appareil.join();
        VERIFIE(arrive == gros);
        {
            const std::lock_guard<std::mutex> lock(faux::g);
            faux::g_fromPort["COM7"]->quota = 65536;
        }
        // Les lignes : DTR seule en contrôle de flux matériel ; l'état de celles de l'autre bout ; le break.
        s->setLines(true, true);
        {
            const std::lock_guard<std::mutex> lock(faux::g);
            VERIFIE(faux::g_ports["\\\\.\\COM7"]->dtr && !faux::g_ports["\\\\.\\COM7"]->rts);
        }
        bool cts = false, dsr = true, dcd = false, ri = true;
        s->lines(cts, dsr, dcd, ri);
        VERIFIE(cts && !dsr && dcd && !ri);
        s->sendBreak(5);
        {
            const std::lock_guard<std::mutex> lock(faux::g);
            VERIFIE(faux::g_ports["\\\\.\\COM7"]->breaks == 1);
        }
        VERIFIE(!s->finish());   // un port série ne finit pas son émission à part
        VERIFIE(contient(echoue([&] { int code = 0; s->exited(0, code); }), "n'est pas un programme lancé"));
        // Le port est à nous seuls.
        VERIFIE(echoue([&] { openSerial(c); }) == "le port « COM7 » est déjà ouvert par un autre programme");
        // L'adaptateur arraché pendant qu'une lecture attend.
        std::string cause;
        std::thread lecteur([&] { cause = echoue([&] { lis(*s, 10, 5000); }); });
        std::this_thread::sleep_for(std::chrono::milliseconds(40));
        faux::unplug("COM7");
        lecteur.join();
        VERIFIE(cause == "le port « COM7 » ne répond plus (câble ou adaptateur USB débranché ?) (erreur 22)");
        VERIFIE(contient(echoue([&] { s->send("x", 1, 100); }), "le port « COM7 » ne répond plus"));
    }
    VERIFIE(faux::openHandles() == 0);
    // Fermer avec une lecture lancée : elle est annulée, puis le handle fermé.
    {
        const std::unique_ptr<Stream> s = openSerial(c);
        char buffer[10];
        bool closed = false;
        VERIFIE(s->receive(buffer, sizeof buffer, 10, closed) == 0);
        (void)faux::logged();
    }
    VERIFIE(contient(faux::logged(), "annulation") && faux::openHandles() == 0);
    // Fermer avec une écriture que l'appareil ne prend pas : une seconde de patience, puis elle est annulée.
    {
        std::unique_ptr<Stream> s = openSerial(c);
        {
            const std::lock_guard<std::mutex> lock(faux::g);
            faux::g_fromPort["COM7"]->quota = 1;
        }
        VERIFIE(s->send("bloqué", 7, 100) == 7 && !s->flush(20));
        (void)faux::logged();
        const auto t0 = std::chrono::steady_clock::now();
        s.reset();
        VERIFIE(depuis(t0) >= 950 && depuis(t0) < 2500 && contient(faux::logged(), "annulation"));
    }
    VERIFIE(faux::openHandles() == 0);
    // XON/XOFF, DTR et RTS levées ; les noms : \\.\COM12, un port virtuel.
    c.flow = "xonxoff";
    c.dtr = true;
    c.rts = true;
    c.port = "\\\\.\\COM12";
    {
        const std::unique_ptr<Stream> s = openSerial(c);
        const std::lock_guard<std::mutex> lock(faux::g);
        const H* h = faux::g_ports["\\\\.\\COM12"];
        VERIFIE(h->dcb.fOutX == 1 && h->dcb.fInX == 1 && h->dcb.XonChar == 0x11 && h->dcb.XoffChar == 0x13);
        VERIFIE(h->dcb.fRtsControl == RTS_CONTROL_ENABLE && h->dcb.fDtrControl == DTR_CONTROL_ENABLE && h->dcb.fOutxCtsFlow == 0 && h->dtr && h->rts);
        VERIFIE(h->timeouts.ReadIntervalTimeout == MAXDWORD && h->timeouts.ReadTotalTimeoutMultiplier == MAXDWORD && h->timeouts.ReadTotalTimeoutConstant == MAXDWORD - 1);
    }
    c.port = "CNCA0";
    {
        const std::unique_ptr<Stream> s = openSerial(c);
        s->setLines(false, false);
        const std::lock_guard<std::mutex> lock(faux::g);
        VERIFIE(!faux::g_ports["\\\\.\\CNCA0"]->dtr && !faux::g_ports["\\\\.\\CNCA0"]->rts);
    }
    // Les refus.
    c.port = "COM8";
    VERIFIE(echoue([&] { openSerial(c); }) == "le port « COM8 » est déjà ouvert par un autre programme");
    c.port = "COM9";
    VERIFIE(echoue([&] { openSerial(c); }) == "le port « COM9 » n'existe pas (appareil branché ?)");
    c.port = "/dev/ttyUSB0";
    VERIFIE(contient(echoue([&] { openSerial(c); }), "port série attendu : COM1, COM2… (reçu « /dev/ttyUSB0 »)"));
    c.port = "C:\\fichier";
    VERIFIE(contient(echoue([&] { openSerial(c); }), "port série attendu"));
    c.port = "NUL";
    VERIFIE(echoue([&] { openSerial(c); }) == "« NUL » n'est pas un port série");
    c.port = "COM7";
    c.baud = 12345;
    VERIFIE(contient(echoue([&] { openSerial(c); }), "le port « COM7 » refuse ces réglages"));
    c.baud = 9600;
    c.bits = 4;
    VERIFIE(contient(echoue([&] { openSerial(c); }), "4 bits de données : de 5 à 8"));
    VERIFIE(faux::openHandles() == 0);
    // La liste des ports, triée comme on lit.
    VERIFIE((serialPorts() == std::vector<std::string>{"CNCA0", "COM2", "COM3", "COM10"}));
    std::puts("série : ok");
}

static void pipes()
{
    // Pas de serveur : le délai passe.
    auto t0 = std::chrono::steady_clock::now();
    VERIFIE(openPipe("mesures", 70) == nullptr);
    VERIFIE(depuis(t0) >= 65 && depuis(t0) < 600);
    VERIFIE(openPipe("mesures", 0) == nullptr);
    {
        const std::unique_ptr<Listener> serveur = listenPipe("mesures");
        VERIFIE(serveur->name() == "le pipe « mesures »" && serveur->port() == 0);
        // Personne ne vient : le délai passe, et l'attente reste lancée pour l'appel suivant.
        t0 = std::chrono::steady_clock::now();
        VERIFIE(serveur->accept(60) == nullptr);
        VERIFIE(depuis(t0) >= 55 && depuis(t0) < 500);
        VERIFIE(serveur->accept(0) == nullptr);
        // Un autre programme ne peut pas créer le même pipe.
        VERIFIE(echoue([&] { listenPipe("mesures"); }) == "le pipe « mesures » est déjà créé par un autre programme");
        (void)faux::logged();
        // Un client arrive pendant que le serveur attend.
        std::unique_ptr<Stream> cote;
        std::thread attente([&] { cote = serveur->accept(3000); });
        std::this_thread::sleep_for(std::chrono::milliseconds(40));
        const std::unique_ptr<Stream> client = openPipe("mesures", 1000);
        attente.join();
        VERIFIE(client && cote);
        VERIFIE(contient(faux::logged(), "client overlapped identification"));
        VERIFIE(client->name() == "le pipe « mesures »" && !client->serial() && !client->process() && client->local().empty());
        // Des octets dans les deux sens ; un délai qui passe ; sans attendre.
        char buffer[200];
        bool closed = true;
        VERIFIE(ecris(*client, "du client", 1000));
        VERIFIE(lis(*cote, 9, 1000) == "du client");
        VERIFIE(ecris(*cote, std::string("r\x00p", 3), 1000));
        VERIFIE(client->pending() == 3);
        VERIFIE(lis(*client, 3, 1000) == std::string("r\x00p", 3));
        t0 = std::chrono::steady_clock::now();
        VERIFIE(client->receive(buffer, sizeof buffer, 50, closed) == 0 && !closed);
        VERIFIE(depuis(t0) >= 45 && depuis(t0) < 500);
        VERIFIE(client->receive(buffer, sizeof buffer, 0, closed) == 0 && !closed);
        // La lecture restée lancée reçoit ce qui arrive ensuite ; « pending » la relève.
        VERIFIE(ecris(*cote, "tard", 1000));
        VERIFIE(client->pending() == 4);
        VERIFIE(client->receive(buffer, 2, 0, closed) == 2 && std::string(buffer, 2) == "ta");
        VERIFIE(ecris(*cote, "+suite", 1000));
        VERIFIE(client->pending() == 8);
        VERIFIE(lis(*client, 8, 1000) == "rd+suite");
        // Jeter ce qui attend.
        VERIFIE(ecris(*cote, std::string(30000, 'j'), 1000));
        VERIFIE(client->receive(buffer, 10, 1000, closed) == 10);
        client->discard();
        VERIFIE(client->pending() == 0 && client->receive(buffer, sizeof buffer, 0, closed) == 0);
        // Un second client, pendant que le premier est servi : chacun sa conversation.
        std::unique_ptr<Stream> second = openPipe("\\\\.\\pipe\\mesures", 1000);
        VERIFIE(second);
        const std::unique_ptr<Stream> cote2 = serveur->accept(1000);
        VERIFIE(cote2);
        VERIFIE(ecris(*second, "deux", 1000) && ecris(*client, "un", 1000));
        VERIFIE(lis(*cote2, 4, 1000) == "deux" && lis(*cote, 2, 1000) == "un");
        // Un gros envoi, plus gros que le tampon du pipe, pendant que l'autre bout lit.
        std::string gros(300000, '.');
        for (std::size_t k = 0; k < gros.size(); ++k) gros[k] = static_cast<char>('a' + k % 23);
        {
            std::string recu;
            std::thread lecteur([&] { recu = lis(*cote, gros.size(), 5000); });
            VERIFIE(ecris(*client, gros, 5000));
            lecteur.join();
            VERIFIE(recu == gros);
        }
        // L'autre bout ne lit pas : le délai passe, sans rien annuler ; il lit enfin : tout arrive, une fois.
        t0 = std::chrono::steady_clock::now();
        std::size_t pris = 0;
        while (depuis(t0) < 150) pris += client->send(gros.data() + pris, gros.size() - pris, 20);
        VERIFIE(pris > 60000 && pris < gros.size() && !client->flush(0) && !contient(faux::logged(), "annulation"));
        {
            std::string recu;
            std::thread lecteur([&] { recu = lis(*cote, gros.size(), 5000); });
            VERIFIE(ecris(*client, gros.substr(pris), 5000));
            lecteur.join();
            VERIFIE(recu == gros);
        }
        // Un pipe nommé de Windows ne finit pas son émission à part.
        VERIFIE(!client->finish());
        // Le client ferme : ce qui était parti se lit encore, puis la fin ; y écrire échoue.
        VERIFIE(ecris(*second, "dernier", 1000));
        second.reset();
        VERIFIE(lis(*cote2, 100, 1000, &closed) == "dernier" && closed);
        VERIFIE(cote2->receive(buffer, sizeof buffer, 100, closed) == 0 && closed);
        VERIFIE(cote2->pending() == 0);
        VERIFIE(echoue([&] { ecris(*cote2, "x", 100); }) == "l'autre bout a fermé le pipe « mesures »");
        // Le serveur ferme pendant que le client attend de lire : la fin.
        std::thread lecteur([&] { lis(*client, 10, 3000, &closed); });
        std::this_thread::sleep_for(std::chrono::milliseconds(40));
        cote.reset();
        lecteur.join();
        VERIFIE(closed);
        // Un client venu puis reparti avant que le serveur le prenne : c'est un client, dont le flux dit la fin.
        {
            const std::unique_ptr<Stream> presse = openPipe("mesures", 1000);
            VERIFIE(presse && ecris(*presse, "mot", 1000));
        }
        const std::unique_ptr<Stream> reste = serveur->accept(1000);
        VERIFIE(reste && lis(*reste, 10, 1000, &closed) == "mot" && closed);
    }
    VERIFIE(faux::openHandles() == 0);
    // Le serveur parti, le pipe n'existe plus ; fermer un serveur qui attend annule son attente.
    VERIFIE(openPipe("mesures", 0) == nullptr);
    {
        const std::unique_ptr<Listener> serveur = listenPipe("autre");
        (void)faux::logged();
    }
    VERIFIE(contient(faux::logged(), "annulation") && faux::openHandles() == 0);
    // Les noms.
    VERIFIE(echoue([] { listenPipe(""); }) == "un pipe nommé a un nom");
    VERIFIE(contient(echoue([] { listenPipe("a/b"); }), "ne contient ni « \\ » ni « / »"));
    VERIFIE(contient(echoue([] { listenPipe("\\\\poste\\pipe\\x"); }), "un pipe se crée sur cette machine"));
    VERIFIE(contient(echoue([] { openPipe("\\\\.\\C:\\fichier", 0); }), "chemin de pipe attendu : \\\\.\\pipe\\nom"));
    VERIFIE(contient(echoue([] { openPipe("\\\\.\\pipe\\", 0); }), "chemin de pipe attendu"));
    VERIFIE(openPipe("\\\\poste\\PIPE\\x", 0) == nullptr);   // une autre machine : un chemin valable, que le faux Windows ne connaît pas
    std::puts("pipes : ok");
}

static void programmes()
{
    ProcessSettings c;
    c.command = "cat";
    char buffer[200];
    bool closed = false;
    int code = -1;
    {
        const std::unique_ptr<Stream> cat = startProcess(c);
        const std::string journal = faux::logged();
        VERIFIE(contient(journal, "lance \"C:\\Windows\\system32\\cmd.exe\" /d /s /c \"chcp 65001 >nul 2>&1 & cat\""));
        VERIFIE(contient(journal, "client ordinaire\nclient ordinaire\n"));   // ses deux bouts : des handles ordinaires
        VERIFIE(cat->name() == "le programme « cat »" && cat->process() && !cat->serial());
        VERIFIE(ecris(*cat, "écho ?\n", 1000));
        VERIFIE(lis(*cat, 8, 2000) == "écho ?\n");
        VERIFIE(!cat->exited(40, code));   // il tourne encore
        // Son entrée fermée, cat finit : la fin de sa sortie, puis son code.
        VERIFIE(cat->finish());
        VERIFIE(lis(*cat, 10, 2000, &closed).empty() && closed);
        VERIFIE(cat->exited(2000, code) && code == 0);
        VERIFIE(cat->finish());   // une seconde fois : rien
        VERIFIE(echoue([&] { cat->send("x", 1, 0); }) == "l'émission est finie sur le programme « cat »");
        VERIFIE(contient(echoue([&] { cat->setLines(true, true); }), "n'est pas un port série"));
    }
    VERIFIE(faux::openHandles() == 0);
    {
        // Un programme bavard : plus que le tampon de son pipe, lu à mesure ; son code de sortie.
        c.command = "bavard 250000";
        const std::unique_ptr<Stream> p = startProcess(c);
        const std::string tout = lis(*p, 300000, 5000, &closed);
        VERIFIE(closed && tout.size() == 250000 && tout[0] == 'a' && tout[249999] == static_cast<char>('a' + 249999 % 26));
        VERIFIE(p->exited(2000, code) && code == 0);
        c.command = "exit 3";
        const std::unique_ptr<Stream> q = startProcess(c);
        VERIFIE(q->exited(2000, code) && code == 3);
        VERIFIE(q->receive(buffer, sizeof buffer, 1000, closed) == 0 && closed);
        VERIFIE(contient(echoue([&] { ecris(*q, "x", 500); }), "le programme « exit 3 » ne lit plus son entrée"));
    }
    {
        // Un programme qui lit tout avant de répondre : un gros envoi, la fin de l'émission, la réponse.
        c.command = "compte";
        const std::unique_ptr<Stream> p = startProcess(c);
        VERIFIE(ecris(*p, std::string(500000, 'n'), 5000));
        VERIFIE(p->finish());
        VERIFIE(lis(*p, 100, 3000, &closed) == "500000\r\n" && closed);
    }
    {
        // Un programme qui ne lit pas son entrée : le pipe plein, l'écriture attend, le délai passe ; finir
        // l'émission lui laisse deux secondes, puis renonce ; l'arrêter le fait finir.
        c.command = "sourd";
        const std::unique_ptr<Stream> p = startProcess(c);
        const std::string gros(200000, 's');
        auto t0 = std::chrono::steady_clock::now();
        VERIFIE(!ecris(*p, gros, 150));
        VERIFIE(depuis(t0) >= 140 && depuis(t0) < 1500 && !p->flush(0));
        (void)faux::logged();
        t0 = std::chrono::steady_clock::now();
        VERIFIE(p->finish());
        VERIFIE(depuis(t0) >= 1900 && depuis(t0) < 4000 && contient(faux::logged(), "annulation"));
        VERIFIE(!p->exited(0, code));
        p->terminate();
        VERIFIE(p->exited(2000, code) && code == 1);
        VERIFIE(lis(*p, 10, 1000, &closed).empty() && closed);
    }
    {
        // Arrêter un programme qui dort, pendant qu'un autre fil attend sa sortie.
        c.command = "dort";
        const std::unique_ptr<Stream> p = startProcess(c);
        std::thread lecteur([&] { lis(*p, 10, 5000, &closed); });
        std::this_thread::sleep_for(std::chrono::milliseconds(40));
        const auto t0 = std::chrono::steady_clock::now();
        p->terminate();
        lecteur.join();
        VERIFIE(closed && depuis(t0) < 1000);
        VERIFIE(p->exited(-1, code) && code == 1);
        p->terminate();   // l'arrêter deux fois ne fait rien
    }
    {
        // Sa sortie d'erreur jointe à sa sortie ; son dossier de travail ; les refus.
        c.command = "commande inconnue";
        c.mergeErrors = true;
        c.directory = "C:\\projets";
        const std::unique_ptr<Stream> p = startProcess(c);
        VERIFIE(contient(lis(*p, 200, 2000, &closed), "n'est pas reconnu en tant que commande interne") && closed);
        VERIFIE(p->exited(2000, code) && code == 1);
        c.directory = "C:\\absent";
        VERIFIE(echoue([&] { startProcess(c); }) == "le dossier « C:\\absent » ne s'ouvre pas");
        c.command.clear();
        VERIFIE(echoue([&] { startProcess(c); }) == "la commande est vide");
    }
    // Détruire le flux d'un programme qui tourne ne l'arrête pas : ses pipes se ferment, et cat finit.
    {
        c = ProcessSettings();
        c.command = "cat";
        const std::unique_ptr<Stream> p = startProcess(c);
    }
    for (int k = 0; k < 200 && faux::openHandles() != 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    VERIFIE(faux::openHandles() == 0);
    // Plusieurs fils lancent des programmes en même temps : aucun n'hérite des pipes d'un autre.
    {
        std::vector<std::thread> fils;
        std::atomic<int> bons{0};
        for (int k = 0; k < 8; ++k)
            fils.emplace_back([&bons, k] {
                for (int tour = 0; tour < 10; ++tour) {
                    ProcessSettings s;
                    s.command = "cat";
                    const std::unique_ptr<Stream> p = startProcess(s);
                    const std::string mot = "fil " + std::to_string(k) + " tour " + std::to_string(tour) + "\n";
                    bool fin = false;
                    if (ecris(*p, mot, 2000) && lis(*p, mot.size(), 2000) == mot && p->finish() && lis(*p, 1, 2000, &fin).empty() && fin) ++bons;
                }
            });
        for (std::thread& t : fils) t.join();
        VERIFIE(bons.load() == 80);
    }
    for (int k = 0; k < 400 && faux::openHandles() != 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    VERIFIE(faux::openHandles() == 0);
    std::puts("programmes : ok");
}

template <typename F>
static bool manque(F f)
{
    try {
        f();
    } catch (const Missing&) {
        return true;
    } catch (const Failure&) {
    }
    return false;
}

// Les programmes lancés sans interpréteur (0.36).
static void arguments()
{
    char buffer[200];
    bool closed = false;
    int code = -1;
    ProcessSettings c;
    (void)faux::logged();   // le journal repart d'ici
    {
        // Chaque argument arrive tel quel, quoi qu'il contienne : le faux Windows relit la ligne de commande
        // comme le fait la bibliothèque C de Microsoft, et le programme écrit ce qu'il a reçu.
        const std::vector<std::string> durs = {"simple", "", "deux mots", "gui\"llemet", "fin\\", "C:\\dossier avec espace\\", "a\\\\b", "a\\\"b", "\"",
                                               "\\\\\"", "tab\tici", "é « ç » 𝄞", "%PATH%", "^&|<>", "a\\ b\\", "\"déjà entre guillemets\"",
                                               "--option=valeur avec espace", "\\\\serveur\\partage\\", " ", "a\"\"b"};
        c.program = "C:\\outils\\arguments.exe";
        c.arguments = durs;
        const std::unique_ptr<Stream> p = startProcess(c);
        VERIFIE(p->name() == "le programme « C:\\outils\\arguments.exe »" && p->process());
        std::string attendu;
        for (const std::string& a : durs) attendu += "[" + a + "]\r\n";
        VERIFIE(lis(*p, attendu.size() + 100, 3000, &closed) == attendu && closed);
        VERIFIE(p->exited(2000, code) && code == 0);
        // Et la ligne elle-même, pour les cas que la documentation de Microsoft donne en exemple.
        const std::string journal = faux::logged();
        VERIFIE(contient(journal, "lance \"C:\\outils\\arguments.exe\" simple \"\" \"deux mots\" \"gui\\\"llemet\" fin\\ \"C:\\dossier avec espace\\\\\" a\\\\b "));
        VERIFIE(contient(journal, " %PATH% ^&|<> \"a\\ b\\\\\" "));
        VERIFIE(!contient(journal, "cmd.exe"));
    }
    {
        // Sans variable ajoutée, le programme reçoit l'environnement du nôtre, sans bloc ; avec, un bloc trié,
        // où une variable ajoutée remplace celle du même nom quelle qu'en soit la casse, et où une valeur vide
        // la retire.
        c = ProcessSettings();
        c.program = "environnement.exe";
        c.arguments = {"FILAIRE_ESSAI", "path", "TEMP", "FILAIRE_RETIREE"};
        {
            const std::unique_ptr<Stream> p = startProcess(c);
            VERIFIE(lis(*p, 500, 3000, &closed) == "FILAIRE_ESSAI absente\r\npath=C:\\Windows\\system32\r\nTEMP=C:\\Temp\r\nFILAIRE_RETIREE=x\r\n" && closed);
        }
        c.environment = {{"FILAIRE_ESSAI", "é = 1"}, {"temp", "D:\\Tmp"}, {"filaire_retiree", ""}, {"Zeta", "2"}, {"FILAIRE_ESSAI", "le dernier dit vrai"}};
        {
            const std::unique_ptr<Stream> p = startProcess(c);
            VERIFIE(lis(*p, 500, 3000, &closed) ==
                    "FILAIRE_ESSAI=le dernier dit vrai\r\npath=C:\\Windows\\system32\r\nTEMP=D:\\Tmp\r\nFILAIRE_RETIREE absente\r\n" && closed);
        }
        c.environment = {{"A=B", "x"}};
        VERIFIE(echoue([&] { startProcess(c); }) == "nom de variable d'environnement incorrect : « A=B »");
        c.environment = {{"", "x"}};
        VERIFIE(echoue([&] { startProcess(c); }) == "nom de variable d'environnement incorrect : «  »");
        c.environment = {{"A", std::string("x\0y", 3)}};
        VERIFIE(echoue([&] { startProcess(c); }) == "la variable d'environnement « A » contient un caractère nul");
    }
    {
        // Sa sortie d'erreur dans un fichier, où chaque lancement ajoute ; sa sortie reste la sienne.
        c = ProcessSettings();
        c.program = "grogne.exe";
        c.arguments = {"rien ne va"};
        c.errorsPath = "C:\\Temp\\erreurs é.txt";
        for (int tour = 0; tour < 2; ++tour) {
            const std::unique_ptr<Stream> p = startProcess(c);
            VERIFIE(p->receive(buffer, sizeof buffer, 2000, closed) == 0 && closed);
            VERIFIE(p->exited(2000, code) && code == 3);
        }
        VERIFIE(faux::fileText("C:\\Temp\\erreurs é.txt") == "rien ne va\r\nrien ne va\r\n");
        c.errorsPath = "C:\\interdit\\erreurs.txt";
        VERIFIE(echoue([&] { startProcess(c); }) == "le fichier « C:\\interdit\\erreurs.txt » ne s'ouvre pas (erreur 5)");
        // Jointe à sa sortie, comme pour une commande.
        c.errorsPath.clear();
        c.mergeErrors = true;
        const std::unique_ptr<Stream> p = startProcess(c);
        VERIFIE(lis(*p, 100, 2000, &closed) == "rien ne va\r\n" && closed);
    }
    {
        // Les refus : un programme que le système n'a pas, un fichier de commandes, un nom impossible.
        c = ProcessSettings();
        c.program = "absent.exe";
        VERIFIE(manque([&] { startProcess(c); }));
        VERIFIE(echoue([&] { startProcess(c); }) == "le programme « absent.exe » est introuvable sur cette machine");
        c.program = "C:\\nulle part\\outil.exe";
        c.directory = "C:\\projets";
        VERIFIE(manque([&] { startProcess(c); }));
        VERIFIE(echoue([&] { startProcess(c); }) ==
                "le programme « C:\\nulle part\\outil.exe » est introuvable sur cette machine, ou son dossier de travail « C:\\projets »");
        c.program = "grogne.exe";
        c.directory = "C:\\absent";
        VERIFIE(!manque([&] { startProcess(c); }) && echoue([&] { startProcess(c); }) == "le dossier « C:\\absent » ne s'ouvre pas");
        c.directory.clear();
        for (const char* script : {"outil.bat", "C:\\x\\OUTIL.CMD"}) {
            c.program = script;
            VERIFIE(contient(echoue([&] { startProcess(c); }), "est un fichier de commandes : il se lance par une commande"));
        }
        c.program = "a\"b.exe";
        VERIFIE(echoue([&] { startProcess(c); }) == "le nom du programme « a\"b.exe » contient un guillemet");
        c.program = "grogne.exe";
        c.arguments = {"bon", std::string("cou\0pé", 7)};
        VERIFIE(echoue([&] { startProcess(c); }) == "un argument de « grogne.exe » contient un caractère nul");
        c.program = std::string("gro\0gne.exe", 11);
        VERIFIE(echoue([&] { startProcess(c); }) == "le nom du programme contient un caractère nul");
        ProcessSettings commande;
        commande.command = std::string("di\0r", 4);
        VERIFIE(echoue([&] { startProcess(commande); }) == "la commande contient un caractère nul");
    }
    // Plusieurs fils lancent en même temps, chacun avec son fichier d'erreurs : aucun n'hérite de celui d'un autre.
    {
        std::vector<std::thread> fils;
        std::atomic<int> bons{0};
        for (int k = 0; k < 6; ++k)
            fils.emplace_back([&bons, k] {
                for (int tour = 0; tour < 10; ++tour) {
                    ProcessSettings s;
                    s.program = "grogne.exe";
                    s.arguments = {"fil " + std::to_string(k)};
                    s.errorsPath = "C:\\Temp\\fil" + std::to_string(k) + ".txt";
                    s.environment = {{"TOUR", std::to_string(tour)}};
                    const std::unique_ptr<Stream> p = startProcess(s);
                    int fin = -1;
                    if (p->exited(3000, fin) && fin == 3) ++bons;
                }
            });
        for (std::thread& t : fils) t.join();
        VERIFIE(bons.load() == 60);
        std::string dix;
        for (int tour = 0; tour < 10; ++tour) dix += "fil 4\r\n";
        VERIFIE(faux::fileText("C:\\Temp\\fil4.txt") == dix);
    }
    for (int k = 0; k < 400 && faux::openHandles() != 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    VERIFIE(faux::openHandles() == 0);
    {
        const std::lock_guard<std::mutex> lock(faux::g);
        VERIFIE(faux::g_environments == 0);   // chaque bloc demandé au système lui a été rendu
    }
    std::puts("arguments : ok");
}

int main(int argc, char** argv)
{
    const std::string seul = argc > 1 ? argv[1] : "";
    if (seul.empty() || seul == "serie") serie();
    if (seul.empty() || seul == "pipes") pipes();
    if (seul.empty() || seul == "programmes") programmes();
    if (seul.empty() || seul == "arguments") arguments();
    const std::vector<std::string> fautes = faux::faults();
    for (const std::string& f : fautes) std::printf("faute : %s\n", f.c_str());
    if (!fautes.empty()) return 1;
    std::printf("ok (%d vérifications)\n", g_checks.load());
    return 0;
}
