// debug_transport.cpp — déboguer un programme de Filaire sur son diagramme (après la 0.62) : l'arrêt, le pas à pas, les
// valeurs rendues en JSON, et le serveur local que l'éditeur interroge. Voir fl_debug.h.
//
// L'outil lance le programme avec FILAIRE_DEBUG : le dossier de l'exécution. Il y a mis init.txt, une donnée par ligne, ses
// champs séparés par des tabulations :
//
//     project <projet>         celui que l'on débogue : le programme est le sien, ou charge sa DLL
//     token <jeton>            ce que chaque demande doit porter
//     pause                    s'arrêter au premier bloc
//     B <VI> <bloc>            un point d'arrêt sur un bloc
//     W <VI> <fil>             un point d'arrêt sur un fil (« n1.out », « n5:i »)
//     P <VI> <fil>             une sonde
//
// Au premier VI de ce projet, le programme prend le dossier (il y crée « pris », un dossier vide : de plusieurs programmes qui
// chargent la même DLL, un seul est débogué), écrit port, le port de son serveur, puis, en finissant, final.json : les dernières
// valeurs de tous ses fils, qu'on lit quand il ne tourne plus.
//
// Le serveur est fait des liaisons (link_transport.h) : une écoute sur 127.0.0.1, un fil qui accepte, quelques fils qui
// servent (une connexion, une demande, une réponse). Il connaît cinq demandes, toutes avec ?t=<jeton> :
//
//     GET  /state?since=<vu>   où en est le programme ; attend que quelque chose change depuis <vu> (le « seen » reçu)
//     POST /do                 continue, pause, into (entrer), over (bloc suivant), out (sortir) ; puis, facultatif, le fil
//                              d'exécution à conduire
//     POST /marks              la liste entière des points d'arrêt et des sondes, telle qu'init.txt l'écrit
//     POST /value              <VI> <fil> [<fil d'exécution> <rang de l'appel>] : la dernière valeur passée là
//     GET  /final              ce que serait final.json s'il finissait maintenant : l'outil le garde avant de l'arrêter
//
// Rien ici ne se détruit : un fil d'exécution peut encore s'en servir quand le programme finit.
#include "fl_debug.h"

#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <exception>
#include <filesystem>
#include <fstream>
#include <ios>
#include <iterator>
#include <limits>
#include <set>
#include <sstream>
#include <system_error>
#include <thread>

#include "link_transport.h"

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#elif defined(__PIC__) && !defined(__PIE__)
#define FL_DEBUG_SHARED 1
#include <dlfcn.h>
#endif

namespace fl::dbg {

using Clock = std::chrono::steady_clock;

namespace {

constexpr std::size_t kMaxHead = 16 * 1024;       // la ligne de demande et les en-têtes
constexpr std::size_t kMaxBody = 4 * 1024 * 1024; // une liste de points d'arrêt
constexpr int kRequestMs = 5000;                  // le temps laissé à une demande pour arriver en entier
constexpr int kPollMs = 10000;                    // l'attente d'un changement, au plus
constexpr int kProbeGapMs = 100;                  // entre deux états rendus parce qu'une sonde a bougé : dix par seconde
constexpr int kServers = 4;                       // les demandes servies à la fois : l'éditeur en fait une ou deux
constexpr std::size_t kIdle = 64;                 // les valeurs d'appels finis que l'on garde, par VI

long long nowMs()
{
    return std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
}

void complain(const std::string& text)
{
    std::fprintf(stderr, "Débogage : %s\n", text.c_str());
    std::fflush(stderr);
}

// ------------------------------------------------------------------------------------------------------------------
// Les valeurs, en JSON
// ------------------------------------------------------------------------------------------------------------------

void quote(std::string& out, const std::string& s)
{
    out += '"';
    for (const char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (ch == '"' || ch == '\\') {
            out += '\\';
            out += ch;
        } else if (c < 0x20u || c == 0x7Fu) {
            char buf[8];
            std::snprintf(buf, sizeof buf, "\\u%04x", static_cast<unsigned>(c));
            out += buf;
        } else {
            out += ch;
        }
    }
    out += '"';
}

// La longueur du plus long début de s qui est de l'UTF-8 bien formé.
std::size_t utf8Length(const std::string& s)
{
    std::size_t i = 0;
    while (i < s.size()) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        std::size_t more = 0;
        unsigned cp = 0;
        unsigned least = 0;
        if (c < 0x80u) {
            ++i;
            continue;
        }
        if (c >= 0xC2u && c <= 0xDFu) {
            more = 1;
            cp = c & 0x1Fu;
            least = 0x80u;
        } else if (c >= 0xE0u && c <= 0xEFu) {
            more = 2;
            cp = c & 0x0Fu;
            least = 0x800u;
        } else if (c >= 0xF0u && c <= 0xF4u) {
            more = 3;
            cp = c & 0x07u;
            least = 0x10000u;
        } else {
            return i;
        }
        if (i + more >= s.size()) return i;
        for (std::size_t k = 1; k <= more; ++k) {
            const unsigned char d = static_cast<unsigned char>(s[i + k]);
            if ((d & 0xC0u) != 0x80u) return i;
            cp = (cp << 6) | (d & 0x3Fu);
        }
        if (cp < least || cp > 0x10FFFFu || (cp >= 0xD800u && cp <= 0xDFFFu)) return i;
        i += more + 1;
    }
    return i;
}

template <typename T>
T readAs(const char* p)
{
    T v;
    std::memcpy(&v, p, sizeof v);
    return v;
}

std::size_t sizeOf(char kind)
{
    switch (kind) {
        case 'b': case 'c': case 'C': return 1;
        case 's': case 'S': return 2;
        case 'i': case 'I': case 'f': return 4;
        default: return 8;
    }
}

void putFloating(std::string& out, double v, int least, int most, bool single)
{
    if (std::isnan(v)) {
        out += "\"NaN\"";
        return;
    }
    if (std::isinf(v)) {
        out += v > 0 ? "\"Infinity\"" : "\"-Infinity\"";
        return;
    }
    char buf[40] = "";
    for (int digits = least; digits <= most; ++digits) {
        std::snprintf(buf, sizeof buf, "%.*g", digits, v);
        if (single ? static_cast<double>(std::strtof(buf, nullptr)) == v : std::strtod(buf, nullptr) == v) break;
    }
    out += buf;
}

// Un nombre : un entier que JavaScript ne porterait pas exactement est une chaîne de chiffres, comme dans fl_panel.h.
void putNumber(std::string& out, char kind, const char* p)
{
    const auto whole = [&](long long v) {
        const bool exact = v >= -9007199254740992LL && v <= 9007199254740992LL;
        out += exact ? std::to_string(v) : "\"" + std::to_string(v) + "\"";
    };
    switch (kind) {
        case 'b': out += *p ? "true" : "false"; break;
        case 'c': whole(readAs<std::int8_t>(p)); break;
        case 'C': whole(readAs<std::uint8_t>(p)); break;
        case 's': whole(readAs<std::int16_t>(p)); break;
        case 'S': whole(readAs<std::uint16_t>(p)); break;
        case 'i': whole(readAs<std::int32_t>(p)); break;
        case 'I': whole(readAs<std::uint32_t>(p)); break;
        case 'l': whole(readAs<std::int64_t>(p)); break;
        case 'L': {
            const std::uint64_t v = readAs<std::uint64_t>(p);
            out += v <= 9007199254740992ULL ? std::to_string(v) : "\"" + std::to_string(v) + "\"";
            break;
        }
        case 'f': putFloating(out, static_cast<double>(readAs<float>(p)), 6, 9, true); break;
        case 'd': putFloating(out, readAs<double>(p), 15, 17, false); break;
        default: out += "null";
    }
}

// Relit les octets d'un Writer et les rend en JSON, « left » éléments au plus. Ce qui a été coupé, en gardant ou en montrant,
// dit sa taille entière : {"~n":1000000,"~":[…]} pour un tableau ou un dictionnaire, {"~n":5000,"~s":"…"} pour un texte. Un
// objet ne donne que son nom : {"~r":"File « mesures » (3)"}.
class Reader {
public:
    Reader(const std::string& bytes, std::size_t left) : b_(bytes), left_(left) {}

    std::string json()
    {
        std::string out;
        value(out, true);
        return out;
    }

private:
    std::uint64_t count()
    {
        if (at_ + 8 > b_.size()) {
            at_ = b_.size();
            return 0;
        }
        const std::uint64_t v = readAs<std::uint64_t>(b_.data() + at_);
        at_ += 8;
        return v;
    }
    std::string slice(std::uint64_t size)
    {
        const std::size_t n = static_cast<std::size_t>((std::min)(size, static_cast<std::uint64_t>(b_.size() - at_)));
        const std::string s = b_.substr(at_, n);
        at_ += n;
        return s;
    }
    void take(std::size_t n) { left_ -= (std::min)(n, left_); }

    void text(std::string& out, bool shown)
    {
        const std::uint64_t total = count();
        std::string s = slice(count());
        if (!shown) return;
        if (s.size() > left_ * 8) s.resize(left_ * 8);
        take(1 + s.size() / 8);
        const bool cut = s.size() < total;
        const std::size_t good = utf8Length(s);
        // Une coupure peut tomber au milieu d'un caractère : trois octets de trop, au plus.
        const bool readable = good == s.size() || (cut && s.size() - good <= 3);
        std::string body;
        if (readable) {
            s.resize(good);
            quote(body, s);
        } else {
            static const char kHex[] = "0123456789abcdef";
            body += '"';
            for (const char ch : s) {
                const unsigned char c = static_cast<unsigned char>(ch);
                body += kHex[c >> 4];
                body += kHex[c & 15u];
            }
            body += '"';
        }
        if (!cut && readable) out += body;
        else if (!cut) out += "{\"hex\":" + body + "}";
        else out += "{\"~n\":" + std::to_string(total) + (readable ? ",\"~s\":" : ",\"hex\":") + body + "}";
    }

    void numbers(std::string& out, bool shown)
    {
        const char kind = at_ < b_.size() ? b_[at_++] : 'd';
        const std::uint64_t total = count();
        const std::uint64_t kept = count();
        const std::size_t size = sizeOf(kind);
        const std::size_t here = static_cast<std::size_t>((std::min)(kept, static_cast<std::uint64_t>((b_.size() - at_) / size)));
        if (shown) {
            const std::size_t n = (std::min)(here, left_);
            take(1 + n);
            std::string items = "[";
            for (std::size_t k = 0; k < n; ++k) {
                if (k > 0) items += ',';
                putNumber(items, kind, b_.data() + at_ + k * size);
            }
            items += ']';
            wrap(out, items, total, n);
        }
        at_ += here * size;
    }

    static void wrap(std::string& out, const std::string& items, std::uint64_t total, std::uint64_t written)
    {
        out += written < total ? "{\"~n\":" + std::to_string(total) + ",\"~\":" + items + "}" : items;
    }

    void members(std::string& out, bool shown, char close)
    {
        const std::uint64_t total = count();
        if (shown) take(1);
        const bool object = close == '}';
        std::string items(1, object ? '{' : '[');
        std::uint64_t written = 0;
        while (at_ < b_.size() && b_[at_] != close) {
            const bool here = shown && left_ > 0;
            std::string key;
            if (object) {
                ++at_;   // « : »
                key = slice(count());
            }
            if (here) {
                if (written++ > 0) items += ',';
                if (object) {
                    quote(items, key.substr(0, utf8Length(key)));
                    items += ':';
                }
            }
            value(items, here);
        }
        if (at_ < b_.size()) ++at_;
        items += close;
        if (shown) wrap(out, items, total, written);
    }

    void value(std::string& out, bool shown)
    {
        if (at_ >= b_.size()) {
            if (shown) out += "null";
            return;
        }
        const char kind = b_[at_++];
        switch (kind) {
            case '[': members(out, shown, ']'); return;
            case '{': members(out, shown, '}'); return;
            case '(': numbers(out, shown); return;
            case '"': text(out, shown); return;
            case '?':
                if (shown) out += "{\"~r\":\"…\"}";
                return;
            case 'r': {
                std::string s = slice(count());
                if (!shown) return;
                take(1);
                s.resize(utf8Length(s));
                out += "{\"~r\":";
                quote(out, s);
                out += '}';
                return;
            }
            case 'x': {
                if (at_ + 16 > b_.size()) {
                    at_ = b_.size();
                    return;
                }
                if (shown) {
                    take(1);
                    out += '[';
                    putNumber(out, 'd', b_.data() + at_);
                    out += ',';
                    putNumber(out, 'd', b_.data() + at_ + 8);
                    out += ']';
                }
                at_ += 16;
                return;
            }
            default: break;
        }
        const std::size_t size = sizeOf(kind);
        if (at_ + size > b_.size()) {
            at_ = b_.size();
            return;
        }
        if (shown) {
            take(1);
            putNumber(out, kind, b_.data() + at_);
        }
        at_ += size;
    }

    const std::string& b_;
    std::size_t at_ = 0;
    std::size_t left_;
};

// ------------------------------------------------------------------------------------------------------------------
// Les fichiers du dossier de l'exécution
// ------------------------------------------------------------------------------------------------------------------

// Le dossier que donne FILAIRE_DEBUG ; vide : on ne débogue pas. Sous Windows, demandé au système : _wgetenv le rendrait par la
// page de codes du poste, où un nom de dossier peut ne pas s'écrire.
std::filesystem::path givenFolder()
{
#if defined(_WIN32)
    std::wstring found(GetEnvironmentVariableW(L"FILAIRE_DEBUG", nullptr, 0), L'\0');
    if (!found.empty()) found.resize(GetEnvironmentVariableW(L"FILAIRE_DEBUG", &found[0], static_cast<DWORD>(found.size())));
    return std::filesystem::path(found);
#else
    const char* const found = std::getenv("FILAIRE_DEBUG");
    return found ? std::filesystem::path(found) : std::filesystem::path();
#endif
}

// Le dossier est pris, la variable s'en va : un programme que celui-ci lance n'est pas celui que l'éditeur débogue.
void dropFolder()
{
#if defined(_WIN32)
    _wputenv_s(L"FILAIRE_DEBUG", L"");
#else
    ::unsetenv("FILAIRE_DEBUG");
#endif
}

// Ce que Windows refuse un instant, parce que l'outil remplace ce fichier ou qu'un antivirus le lit, il l'accorde peu après : on
// insiste une seconde. Vrai : c'est fait.
template <class F>
bool insist(F&& done)
{
    for (int k = 0; k < 40; ++k) {
        if (done()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(25));
    }
    return false;
}

// Écrit un fichier d'un seul tenant : sous un autre nom, puis renommé.
bool writeWhole(const std::filesystem::path& path, const std::string& text)
{
    std::filesystem::path beside = path;
    beside += ".tmp";
    {
        std::ofstream file(beside, std::ios::binary | std::ios::trunc);
        file << text;
        if (!file) return false;
    }
    return insist([&] {
        std::error_code ec;
        std::filesystem::rename(beside, path, ec);
        return !ec;
    });
}

// Le code d'une DLL ne doit pas être retiré de la mémoire tant que le serveur y tourne : le programme qui l'a chargée peut la
// décharger avant de finir.
void stayLoaded()
{
#if defined(_WIN32)
    static const int here = 0;
    HMODULE module = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<LPCWSTR>(&here), &module);
#elif defined(FL_DEBUG_SHARED)
    static const int here = 0;
    Dl_info info;
    if (::dladdr(&here, &info) != 0 && info.dli_fname) ::dlopen(info.dli_fname, RTLD_LAZY | RTLD_NOLOAD | RTLD_NODELETE);
#endif
}

std::vector<std::string> fieldsOf(const std::string& line)
{
    std::vector<std::string> fields;
    std::size_t at = 0;
    for (;;) {
        const std::size_t tab = line.find('\t', at);
        fields.push_back(line.substr(at, tab == std::string::npos ? std::string::npos : tab - at));
        if (tab == std::string::npos) return fields;
        at = tab + 1;
    }
}

// Prend un verrou sans s'y perdre : à la fin d'un programme qui a chargé une DLL, Windows arrête les autres fils d'exécution
// là où ils sont, et l'un d'eux peut tenir ce verrou pour toujours.
std::unique_lock<std::mutex> patiently(std::mutex& mu)
{
    std::unique_lock<std::mutex> lock(mu, std::try_to_lock);
    for (int k = 0; k < 200 && !lock.owns_lock(); ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        (void)lock.try_lock();
    }
    return lock;
}

struct Request {
    std::string method;
    std::string path;
    std::string token;
    std::string since;
    std::string host;
    std::string body;
};

}  // namespace

struct Session;
namespace {
Session& session();
}

// ------------------------------------------------------------------------------------------------------------------
// La session : ce que l'éditeur a demandé, où en est le programme
// ------------------------------------------------------------------------------------------------------------------

struct Session {
    // Ce qu'on a posé dans un VI.
    struct Marks {
        std::set<std::string> nodes;
        std::set<std::string> wires;
        std::set<std::string> probes;
    };
    // Le pas à pas : le fil d'exécution conduit, et jusqu'où il va sans s'arrêter.
    enum class Pace { None, Into, Over, Out };

    std::mutex mu;                          // tout ce qui suit ; pris avant le verrou d'un fil d'exécution, d'un VI, de ses valeurs
    std::condition_variable wake;           // relance les fils d'exécution arrêtés
    std::condition_variable news;           // l'état a changé
    std::uint64_t version = 1;
    std::vector<Thread*> threads;
    int threadIds = 0;
    std::vector<Unit*> units;
    std::map<std::string, Marks> marks;
    std::vector<std::pair<std::string, std::string>> probes;   // dans l'ordre où l'éditeur les donne : VI, fil
    bool paused = false;
    bool wanted = false;                    // une pause est demandée : le premier bloc venu s'arrête
    std::uint64_t resumes = 0;
    Thread* current = nullptr;              // le fil d'exécution qui a causé l'arrêt
    std::string why;                        // break, pause, step
    Pace pace = Pace::None;
    Thread* walker = nullptr;               // celui que le pas à pas conduit ; nul : il a fini, son lanceur prend la suite
    Thread* heir = nullptr;
    int walkDepth = 0;
    Origin error;                           // le bloc d'où est partie l'erreur qui a fini le programme, ou le dernier appel d'une DLL
    bool done = false;

    std::filesystem::path dir;
    std::string project;                    // celui que l'on débogue ; vide : aucun
    std::string token;
    bool looked = false;                    // le dossier a été cherché
    bool opened = false;                    // un VI de ce projet a commencé : le serveur répond
    std::atomic<bool> stopping{false};
    std::atomic<int> alive{0};              // les fils du serveur
    std::atomic<int> polling{0};            // les demandes d'état en attente
    long long lastProbes = 0;               // l'instant du dernier état rendu
    std::unique_ptr<link::Listener> listener;
    std::vector<std::thread> servers;
    std::mutex queueMu;
    std::condition_variable queued;
    std::deque<std::unique_ptr<link::Stream>> queue;

    // --- L'arrêt ---

    // À appeler sous mu, après tout changement de ce qui peut arrêter un bloc.
    void signal() { gSignal.store(paused || wanted || pace != Pace::None ? 1 : 0, std::memory_order_relaxed); }

    void tell()
    {
        ++version;
        news.notify_all();
    }

    bool walked(const Thread* t) const
    {
        if (pace == Pace::None) return false;
        if (!walker) return t == heir;      // le fil conduit a fini : celui qui l'avait lancé s'arrête où il en est
        if (t != walker) return false;
        return pace == Pace::Into || t->depth < walkDepth || (pace == Pace::Over && t->depth == walkDepth);
    }

    // Un fil d'exécution est devant un bloc (node), ou vient de remplir un fil du diagramme (wire).
    void halt(Frame& frame, Thread& t, int node, int wire)
    {
        std::unique_lock<std::mutex> lock(mu);
        bool told = false;                  // cet arrêt-ci a été dit : relancé, il ne se redit pas
        for (;;) {
            if (paused) {
                const std::uint64_t turn = resumes;
                t.stopped = true;
                frame.wire_.store(wire, std::memory_order_relaxed);
                tell();
                wake.wait(lock, [&] { return resumes != turn; });
                t.stopped = false;
                frame.wire_.store(-1, std::memory_order_relaxed);
                continue;
            }
            if (told) return;
            const std::uint8_t mark = node >= 0 ? frame.unit_.stops[node].load(std::memory_order_relaxed) : frame.unit_.taps[wire].load(std::memory_order_relaxed);
            if ((mark & kStop) != 0) why = "break";
            else if (node >= 0 && wanted) why = "pause";
            else if (node >= 0 && walked(&t)) why = "step";
            else return;
            told = true;
            paused = true;
            wanted = false;
            pace = Pace::None;
            walker = nullptr;
            heir = nullptr;
            current = &t;
            signal();
        }
    }

    // Une demande de l'éditeur. Vide : elle est faite ; sinon pourquoi elle ne l'est pas.
    std::string act(const std::string& body)
    {
        const std::vector<std::string> f = fieldsOf(body);
        const std::lock_guard<std::mutex> lock(mu);
        if (f[0] == "pause") {
            if (paused) return std::string();
            wanted = true;
            signal();
            tell();
            return std::string();
        }
        if (f[0] == "continue" && !paused) {   // une pause demandée que rien n'a encore atteinte : on y renonce
            wanted = false;
            pace = Pace::None;
            signal();
            tell();
            return std::string();
        }
        if (!paused) return "le programme n'est pas en pause";
        Thread* led = current;
        if (f.size() > 1 && !f[1].empty()) {
            led = nullptr;
            for (Thread* t : threads)
                if (std::to_string(t->id) == f[1]) led = t;
        }
        if (f[0] != "continue") {
            if (!led || !led->stopped) return "ce fil d'exécution n'est pas arrêté";
            if (f[0] == "into") pace = Pace::Into;
            else if (f[0] == "over") pace = Pace::Over;
            else if (f[0] == "out") pace = Pace::Out;
            else return "demande inconnue";
            walker = led;
            walkDepth = led->depth;
        }
        paused = false;
        current = nullptr;
        why.clear();
        ++resumes;
        signal();
        tell();
        wake.notify_all();
        return std::string();
    }

    // --- Les points d'arrêt et les sondes ---

    void apply(Unit& u)
    {
        const auto found = marks.find(u.vi);
        const Marks none;
        const Marks& m = found == marks.end() ? none : found->second;
        for (std::size_t k = 0; k < u.nodes.size(); ++k) u.stops[k].store(m.nodes.count(u.nodes[k]) > 0 ? kStop : std::uint8_t{0}, std::memory_order_relaxed);
        for (std::size_t k = 0; k < u.wires.size(); ++k) {
            const int tap = (m.wires.count(u.wires[k]) > 0 ? kStop : 0) | (m.probes.count(u.wires[k]) > 0 ? kProbe : 0);
            u.taps[k].store(static_cast<std::uint8_t>(tap), std::memory_order_relaxed);
        }
    }

    // La liste entière : elle remplace la précédente. À appeler sous mu.
    void setMarks(const std::string& text)
    {
        marks.clear();
        probes.clear();
        std::istringstream lines(text);
        std::string line;
        while (std::getline(lines, line)) {
            const std::vector<std::string> f = fieldsOf(line);
            if (f.size() < 3) continue;
            Marks& m = marks[f[1]];
            if (f[0] == "B") m.nodes.insert(f[2]);
            else if (f[0] == "W") m.wires.insert(f[2]);
            else if (f[0] == "P" && m.probes.insert(f[2]).second) probes.emplace_back(f[1], f[2]);
        }
        for (Unit* u : units) apply(*u);
    }

    // --- Les valeurs ---

    // Ce que porte un fil d'un VI, lu dans l'appel que montre l'éditeur (level : son rang dans la pile du fil d'exécution t),
    // sinon dans le plus profond des appels de ce VI où t se trouve, sinon dans le plus récent. À appeler sous mu.
    std::string look(const std::string& vi, const std::string& wire, Thread* t, int level, bool& unknown)
    {
        if (paused && t) {
            const std::lock_guard<std::mutex> lock(t->mu);   // même s'il finit son bloc, il ne quitte pas l'appel qu'on lit
            const std::vector<Call> calls = callsOf(*t);
            for (std::size_t k = calls.size(); k-- > 0;) {
                const Frame& frame = *calls[k].frame;
                if (frame.unit_.vi != vi || (level >= 0 && static_cast<std::size_t>(level) != k)) continue;
                return valueJson(frame.unit_, frame.values_, wire, unknown);
            }
        }
        Unit* unit = nullptr;
        for (Unit* u : units)
            if (u->vi == vi && (!unit || u->last.load() > unit->last.load())) unit = u;
        return unit ? valueJson(*unit, nullptr, wire, unknown) : "{\"n\":0}";   // ce VI n'a pas encore été appelé
    }

    // Les valeurs du dernier appel d'un VI, en cours ou fini. À appeler sous u.mu, comme ce qui suit.
    static Values* lastCall(const Unit& u)
    {
        for (std::size_t k = u.active.size(); k-- > 0;)
            if (!u.active[k]->over) return u.active[k];
        return u.idle.empty() ? nullptr : u.idle.back();
    }

    // Celles qui ont la dernière valeur d'un fil, vue d'un appel ou d'un corps : les siennes, ou celles d'un corps qu'il a lancé
    // et qui tourne encore ; sinon on cherche dans ce qui l'a lancé, et ce qu'on y trouve compte comme d'avant lui, fût-ce la
    // valeur d'un tour voisin, plus récente. turn : le tour où elle y est passée.
    static Values* holding(const Unit& u, Values* from, std::size_t k, std::uint64_t& turn)
    {
        std::uint64_t before = (std::numeric_limits<std::uint64_t>::max)();
        for (const Values* own = from; own; own = own->over) {
            Values* best = nullptr;
            const auto consider = [&](Values* v) {
                if (v->slots[k].passes.load(std::memory_order_acquire) == 0) return;
                if (!best || v->slots[k].turn.load(std::memory_order_relaxed) > best->slots[k].turn.load(std::memory_order_relaxed)) best = v;
            };
            if (own == from) consider(from);
            for (Values* v : u.active)
                for (const Values* up = v; up; up = up->over)
                    if (up == own) consider(v);
            if (best) {
                turn = (std::min)(best->slots[k].turn.load(std::memory_order_relaxed), before);
                return best;
            }
            before = own->since - 1;
        }
        return nullptr;
    }

    // Une valeur, en JSON : {"n":passages,"turn":tour,"v":valeur}. Sans « v » : rien n'est encore passé là. unknown : ce VI
    // compilé n'a pas ce fil.
    std::string valueJson(Unit& u, Values* values, const std::string& wire, bool& unknown)
    {
        unknown = true;
        const auto found = std::find(u.wires.begin(), u.wires.end(), wire);
        if (found == u.wires.end()) return std::string();
        unknown = false;
        const std::size_t k = static_cast<std::size_t>(found - u.wires.begin());
        const std::unique_lock<std::mutex> lock = patiently(u.mu);
        if (!lock.owns_lock()) return "{\"n\":0}";
        if (!values) values = lastCall(u);
        std::uint64_t all = u.retired[k];
        for (const Values* v : u.active) all += v->slots[k].passes.load(std::memory_order_relaxed);
        for (const Values* v : u.idle) all += v->slots[k].passes.load(std::memory_order_relaxed);
        std::string out = "{\"n\":" + std::to_string(all);
        std::uint64_t turn = 0;
        Values* const holder = holding(u, values, k, turn);
        if (!holder) return out + "}";
        const Slot& slot = holder->slots[k];
        out += ",\"turn\":" + std::to_string(turn) + ",\"v\":";
        const char kind = slot.kind.load(std::memory_order_relaxed);
        if (kind != '*') {
            const std::uint64_t bits = slot.bits.load(std::memory_order_relaxed);
            char raw[sizeof bits];
            std::memcpy(raw, &bits, sizeof bits);
            putNumber(out, kind, raw);
            return out + "}";
        }
        std::string bytes;
        {
            const std::unique_lock<std::mutex> held = patiently(holder->mu);
            if (held.owns_lock()) bytes = slot.bytes;
        }
        return out + Reader(bytes, kProbed).json() + "}";
    }

    // Combien de valeurs sont passées sous les sondes : ce qui dit qu'il y a du nouveau. À appeler sous mu.
    std::uint64_t probed()
    {
        std::uint64_t all = 0;
        for (const auto& p : probes) {
            for (Unit* u : units) {
                if (u->vi != p.first) continue;
                const auto found = std::find(u->wires.begin(), u->wires.end(), p.second);
                if (found == u->wires.end()) continue;
                const std::size_t k = static_cast<std::size_t>(found - u->wires.begin());
                const std::lock_guard<std::mutex> lock(u->mu);
                all += u->retired[k];
                for (const Values* v : u->active) all += v->slots[k].passes.load(std::memory_order_relaxed);
                for (const Values* v : u->idle) all += v->slots[k].passes.load(std::memory_order_relaxed);
            }
        }
        return all;
    }

    // --- L'état ---

    // Un appel, dans la pile d'un fil d'exécution : le corps le plus intérieur où il est, et le bloc.
    struct Call {
        const Frame* frame;
        int node;
        int wire;
    };

    // La pile des appels, l'appelant d'abord. Le corps qu'un autre fil d'exécution déroule (une tâche, un tour de boucle
    // parallèle) est du même appel que ce qui l'a lancé : la pile continue par les appelants de celui-là.
    static std::vector<Call> callsOf(const Thread& t)
    {
        std::vector<Call> calls;
        for (const Frame* f = t.top; f;) {
            calls.push_back(Call{f, f->place(), f->wire_.load(std::memory_order_relaxed)});
            while (f->parent_) f = f->parent_;
            f = f->up_;
        }
        std::reverse(calls.begin(), calls.end());
        return calls;
    }

    // Les tours en cours là où un appel est arrêté : {"":l'appel,"n5":le tour de la boucle n5…}. Une valeur dont le tour est
    // plus ancien que celui de la boucle qui la contient est d'un tour précédent.
    static void turnsJson(std::string& out, const Frame& frame)
    {
        out += ",\"turns\":{\"\":" + std::to_string(frame.call_);
        const Thread* own = frame.thread_;
        for (const Frame* f = &frame; f && f->thread_ == own; f = f->parent_) {
            for (const Turn* t = f->turns_; t; t = t->up_) {
                out += ',';
                quote(out, f->unit_.nodes[static_cast<std::size_t>(t->node_)]);
                out += ":" + std::to_string(t->serial_);
            }
            if (f->parent_ && f->origin_ >= 0) {
                out += ',';
                quote(out, f->unit_.nodes[static_cast<std::size_t>(f->origin_)]);
                out += ":" + std::to_string(f->base_);
            }
        }
        out += '}';
    }

    void threadJson(std::string& out, Thread& t)
    {
        const std::lock_guard<std::mutex> lock(t.mu);
        out += "{\"id\":" + std::to_string(t.id) + ",\"stopped\":" + (t.stopped ? "true" : "false");
        const Frame* root = t.top;
        while (root && root->up_) root = root->up_;
        if (root && root->parent_ && root->origin_ >= 0) {   // lancé par une structure : une tâche, une boucle parallèle
            Unit& u = root->unit_;
            const std::string& structure = u.nodes[static_cast<std::size_t>(root->origin_)];
            out += ",\"from\":{\"vi\":";
            quote(out, u.vi);
            out += ",\"node\":";
            quote(out, structure);
            bool unknown = false;
            const std::string turn = valueJson(u, root->values_, structure + ":i", unknown);
            if (!unknown) out += ",\"i\":" + turn;
            if (root->name_) {
                out += ",\"name\":";
                quote(out, root->name_);
            }
            out += '}';
        }
        out += ",\"calls\":[";
        bool first = true;
        for (const Call& c : callsOf(t)) {
            if (!first) out += ',';
            first = false;
            const Unit& u = c.frame->unit_;
            out += "{\"vi\":";
            quote(out, u.vi);
            if (c.node >= 0) {
                out += ",\"node\":";
                quote(out, u.nodes[static_cast<std::size_t>(c.node)]);
            }
            if (c.wire >= 0) {
                out += ",\"wire\":";
                quote(out, u.wires[static_cast<std::size_t>(c.wire)]);
            }
            if (t.stopped) turnsJson(out, *c.frame);
            out += '}';
        }
        out += "]}";
    }

    std::string stateJson()
    {
        std::string out = "{\"seen\":\"" + std::to_string(version) + "." + std::to_string(probed()) + "\",\"state\":";
        out += done ? "\"done\"" : paused ? "\"paused\"" : wanted ? "\"pausing\"" : "\"running\"";
        if (paused) {
            out += ",\"why\":\"" + why + "\"";
            if (current) out += ",\"thread\":" + std::to_string(current->id);
        }
        if (paused || wanted) {
            out += ",\"threads\":[";
            for (std::size_t k = 0; k < threads.size(); ++k) {
                if (k > 0) out += ',';
                threadJson(out, *threads[k]);
            }
            out += ']';
        }
        if (error.unit) {
            out += ",\"error\":{\"vi\":";
            quote(out, error.unit->vi);
            out += ",\"node\":";
            quote(out, error.unit->nodes[static_cast<std::size_t>(error.node)]);
            out += '}';
        }
        out += ",\"probes\":[";
        bool first = true;
        for (const auto& p : probes) {
            bool unknown = false;
            const std::string value = look(p.first, p.second, current, -1, unknown);
            if (!first) out += ',';
            first = false;
            out += "{\"vi\":";
            quote(out, p.first);
            out += ",\"wire\":";
            quote(out, p.second);
            if (!unknown) out += ",\"got\":" + value;
            out += '}';
        }
        return out + "]}";
    }

    // Tout ce que les fils ont porté en dernier, pour qui le lit quand le programme a fini.
    std::string finalJson()
    {
        std::string out = stateJson();
        out.pop_back();
        out += ",\"vis\":{";
        std::map<std::string, Unit*> latest;
        for (Unit* u : units) {
            Unit*& known = latest[u->vi];
            if (!known || u->last.load() > known->last.load()) known = u;
        }
        bool first = true;
        for (const auto& entry : latest) {
            if (!first) out += ',';
            first = false;
            quote(out, entry.first);
            out += ":{";
            bool firstWire = true;
            for (const std::string& wire : entry.second->wires) {
                bool unknown = false;
                const std::string value = valueJson(*entry.second, nullptr, wire, unknown);
                if (!firstWire) out += ',';
                firstWire = false;
                quote(out, wire);
                out += ":" + value;
            }
            out += '}';
        }
        return out + "}}";
    }

    std::string state(const std::string& since)
    {
        const std::size_t dot = since.find('.');
        const std::uint64_t seen = std::strtoull(since.c_str(), nullptr, 10);
        const std::uint64_t passed = dot == std::string::npos ? 0 : std::strtoull(since.c_str() + dot + 1, nullptr, 10);
        const Clock::time_point until = Clock::now() + std::chrono::milliseconds(kPollMs);
        std::unique_lock<std::mutex> lock(mu);
        while (!stopping && version == seen && Clock::now() < until) {
            if (!probes.empty() && nowMs() - lastProbes >= kProbeGapMs && probed() != passed) break;
            news.wait_for(lock, std::chrono::milliseconds(20));
        }
        lastProbes = nowMs();
        return stateJson();
    }

    std::string value(const std::string& body)
    {
        const std::vector<std::string> f = fieldsOf(body);
        if (f.size() < 2) return "{\"ok\":false,\"error\":\"la demande ne dit ni quel VI, ni quel fil\"}";
        const std::lock_guard<std::mutex> lock(mu);
        Thread* t = current;
        int level = -1;
        if (f.size() > 3 && !f[2].empty()) {
            t = nullptr;
            for (Thread* one : threads)
                if (std::to_string(one->id) == f[2]) t = one;
            level = std::atoi(f[3].c_str());
        }
        bool unknown = false;
        const std::string got = look(f[0], f[1], t, level, unknown);
        if (unknown) return "{\"ok\":false,\"error\":\"le programme compilé n'a pas ce fil\"}";
        return "{\"ok\":true,\"got\":" + got + "}";
    }

    // --- Le serveur ---

    // Lit une demande entière. Faux : la liaison s'est fermée, ou ce n'en est pas une.
    bool read(link::Stream& stream, Request& req)
    {
        const Clock::time_point until = Clock::now() + std::chrono::milliseconds(kRequestMs);
        std::string data;
        const auto more = [&] {
            char buf[4096];
            bool closed = false;
            if (stopping || Clock::now() >= until) return false;
            const std::size_t n = stream.receive(buf, sizeof buf, 100, closed);
            data.append(buf, n);
            return n > 0 || !closed;
        };
        std::size_t end = std::string::npos;
        while ((end = data.find("\r\n\r\n")) == std::string::npos)
            if (data.size() > kMaxHead || !more()) return false;
        std::istringstream head(data.substr(0, end));
        std::string line;
        std::string target;
        std::getline(head, line);
        std::istringstream first(line);
        first >> req.method >> target;
        const std::size_t mark = target.find('?');
        req.path = target.substr(0, mark);
        std::istringstream query(mark == std::string::npos ? std::string() : target.substr(mark + 1));
        while (std::getline(query, line, '&')) {
            if (line.compare(0, 2, "t=") == 0) req.token = line.substr(2);
            else if (line.compare(0, 6, "since=") == 0) req.since = line.substr(6);
        }
        std::size_t length = 0;
        while (std::getline(head, line)) {
            while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
            const std::size_t colon = line.find(':');
            if (colon == std::string::npos) continue;
            std::string name = line.substr(0, colon);
            for (char& c : name)
                if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
            std::size_t from = colon + 1;
            while (from < line.size() && line[from] == ' ') ++from;
            if (name == "host") req.host = line.substr(from);
            else if (name == "content-length") length = static_cast<std::size_t>(std::strtoul(line.c_str() + from, nullptr, 10));
        }
        if (length > kMaxBody) return false;
        while (data.size() < end + 4 + length)
            if (!more()) return false;
        req.body = data.substr(end + 4, length);
        return true;
    }

    void respond(link::Stream& stream, int status, const std::string& body)
    {
        const char* reason = status == 200 ? "OK" : status == 403 ? "Forbidden" : status == 404 ? "Not Found" : "Bad Request";
        const std::string text = "HTTP/1.1 " + std::to_string(status) + " " + reason + "\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: " +
                                 std::to_string(body.size()) + "\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n" + body;
        const Clock::time_point until = Clock::now() + std::chrono::milliseconds(kRequestMs);
        std::size_t sent = 0;
        while (sent < text.size() && Clock::now() < until) sent += stream.send(text.data() + sent, text.size() - sent, 200);
        stream.flush(1000);
        link::finishOnceRead(stream, text.size());
    }

    void serve(link::Stream& stream)
    {
        Request req;
        if (!read(stream, req)) return;
        // Qui parle : cette machine, par l'adresse du serveur, et avec le jeton de l'exécution.
        const std::string own = ":" + std::to_string(listener->port());
        if ((req.host != "127.0.0.1" + own && req.host != "localhost" + own) || req.token != token) {
            respond(stream, 403, "{\"ok\":false,\"error\":\"jeton refusé\"}");
            return;
        }
        const bool post = req.method == "POST";
        if (req.path == "/state" && !post) {
            ++polling;
            const std::string body = state(req.since);
            respond(stream, 200, body);
            --polling;
        } else if (req.path == "/do" && post) {
            const std::string why_ = act(req.body);
            std::string body = why_.empty() ? "{\"ok\":true}" : "{\"ok\":false,\"error\":";
            if (!why_.empty()) {
                quote(body, why_);
                body += '}';
            }
            respond(stream, 200, body);
        } else if (req.path == "/marks" && post) {
            {
                const std::lock_guard<std::mutex> lock(mu);
                setMarks(req.body);
                tell();
            }
            respond(stream, 200, "{\"ok\":true}");
        } else if (req.path == "/value" && post) {
            respond(stream, 200, value(req.body));
        } else if (req.path == "/final" && !post) {
            std::string body;
            {
                const std::lock_guard<std::mutex> lock(mu);
                body = finalJson();
            }
            respond(stream, 200, body);
        } else {
            respond(stream, 404, "{\"ok\":false,\"error\":\"adresse inconnue\"}");
        }
    }

    void acceptLoop()
    {
        while (!stopping) {
            try {
                std::unique_ptr<link::Stream> stream = listener->accept(100);
                if (!stream) continue;
                const std::lock_guard<std::mutex> lock(queueMu);
                queue.push_back(std::move(stream));
                queued.notify_one();
            } catch (const std::exception&) {
                std::this_thread::sleep_for(std::chrono::milliseconds(50));
            }
        }
        --alive;
    }

    void serveLoop()
    {
        while (!stopping) {
            std::unique_ptr<link::Stream> stream;
            {
                std::unique_lock<std::mutex> lock(queueMu);
                queued.wait_for(lock, std::chrono::milliseconds(100), [&] { return !queue.empty() || stopping; });
                if (queue.empty()) continue;
                stream = std::move(queue.front());
                queue.pop_front();
            }
            try {
                serve(*stream);
            } catch (const std::exception&) {
                // Une liaison qui casse, la mémoire qui manque pour une demande : elle est perdue, le programme continue.
            }
        }
        --alive;
    }

    // Ce que l'outil a mis dans le dossier. Faux : il ne se lit pas.
    bool readInit()
    {
        const std::filesystem::path given = dir / "init.txt";
        std::ifstream in;
        insist([&] {
            in.open(given, std::ios::binary);
            std::error_code ec;
            return in.is_open() || !std::filesystem::exists(given, ec);
        });
        const std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
        std::istringstream lines(text);
        std::string line;
        project.clear();
        token.clear();
        wanted = false;
        while (std::getline(lines, line)) {
            const std::vector<std::string> f = fieldsOf(line);
            if (f[0] == "project" && f.size() > 1) project = f[1];
            else if (f[0] == "token" && f.size() > 1) token = f[1];
            else if (f[0] == "pause") wanted = true;
        }
        setMarks(text);
        return !project.empty() && !token.empty();
    }

    // Un VI de ce projet commence : le suit-on ? Au premier qui est du projet que l'on débogue, le serveur s'ouvre. À appeler
    // sous mu.
    bool follows(const char* of)
    {
        if (!looked) {
            looked = true;
            dir = givenFolder();
            if (!dir.empty() && !readInit()) {
                complain("le dossier de l'exécution ne se lit pas : le programme tourne sans débogage.");
                dropFolder();
            }
        }
        if (project.empty() || project != of) return false;   // un autre projet : le dossier attend le sien
        if (!opened) {
            opened = open();
            if (!opened) project.clear();
        }
        return opened;
    }

    // Le dossier est à ce programme, et relu : l'éditeur a pu y poser un point d'arrêt depuis. Faux, sans rien dire : un autre
    // programme de cette exécution l'a pris.
    bool take()
    {
        std::error_code ec;
        bool taken = false;
        insist([&] { return (taken = std::filesystem::create_directory(dir / "pris", ec)) || !ec; });
        if (taken && readInit()) return true;
        if (taken || ec) complain("le dossier de l'exécution ne se prend pas (erreur " + std::to_string(ec.value()) + ") : le programme tourne sans débogage.");
        return false;
    }

    bool open()
    {
        if (!take()) return false;
        dropFolder();
        signal();
        try {
            listener = link::listenTcp("127.0.0.1", 0);
            alive = 1 + kServers;
            servers.emplace_back([this] { acceptLoop(); });
            for (int k = 0; k < kServers; ++k) servers.emplace_back([this] { serveLoop(); });
        } catch (const std::exception& e) {
            complain(std::string("le serveur local ne s'ouvre pas (") + e.what() + ") : le programme tourne sans débogage.");
            return false;
        }
        if (!writeWhole(dir / "port", std::to_string(listener->port()) + "\n")) complain("le port ne s'écrit pas dans le dossier de l'exécution : l'éditeur ne verra pas le programme.");
        stayLoaded();
        std::atexit([] { session().finish(); });
        return true;
    }

    // La fin du programme : ses dernières valeurs, puis le serveur s'arrête.
    void finish()
    {
        {
            const std::unique_lock<std::mutex> lock = patiently(mu);
            if (!lock.owns_lock()) return;
            done = true;
            ++version;
            if (!writeWhole(dir / "final.json", finalJson())) complain("les dernières valeurs ne s'écrivent pas dans le dossier de l'exécution.");
        }
        news.notify_all();
        for (int k = 0; k < 60 && polling > 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(5));
        stopping = true;
        news.notify_all();
        queued.notify_all();
        for (int k = 0; k < 100 && alive > 0; ++k) std::this_thread::sleep_for(std::chrono::milliseconds(5));
        if (alive > 0) return;
        for (std::thread& t : servers) t.join();
        servers.clear();
    }
};

namespace {

Session& session()
{
    static Session* s = new Session;   // jamais détruite : voir l'en-tête du fichier
    return *s;
}

// Le fil d'exécution où l'on est, tant qu'il est dans un VI. Un simple pointeur : rien à détruire quand le fil finit.
Thread*& here()
{
    static thread_local Thread* t = nullptr;
    return t;
}

}  // namespace

Unit& unit(const char* project, const char* vi, std::initializer_list<const char*> nodes, std::initializer_list<const char*> wires)
{
    Unit* u = new Unit;
    u->vi = vi;
    Session& s = session();
    const std::lock_guard<std::mutex> lock(s.mu);
    if (!s.follows(project)) return *u;   // rien ne s'y arrêtera, rien ne s'y gardera
    u->nodes.assign(nodes.begin(), nodes.end());
    u->wires.assign(wires.begin(), wires.end());
    u->retired.assign(wires.size(), 0);
    u->stops = new std::atomic<std::uint8_t>[nodes.size() + 1]();
    u->taps = new std::atomic<std::uint8_t>[wires.size() + 1]();
    s.units.push_back(u);
    s.apply(*u);
    return *u;
}

void Frame::enter(Frame* parent, int node)
{
    Session& s = session();
    Thread*& mine = here();
    if (!mine) {
        mine = new Thread;
        const std::lock_guard<std::mutex> lock(s.mu);
        mine->id = ++s.threadIds;
        s.threads.push_back(mine);
    }
    if (parent) {
        parent_ = parent;
        origin_ = node;
        call_ = parent->call_;
        base_ = nextSerial();
        node_.store(node, std::memory_order_relaxed);
        values_ = new Values(unit_.wires.size());
        values_->over = parent->values_;
        values_->since = base_;
        {
            const std::lock_guard<std::mutex> lock(unit_.mu);
            unit_.active.push_back(values_);
            if (task_) parent->forget(node);   // l'erreur d'une exécution précédente, que personne n'a relancée
        }
        // Le pas à pas suit ce que lance le fil qu'il conduit : on y « entre » par ce corps-ci.
        if (gSignal.load(std::memory_order_relaxed) != 0 && parent->thread_ != mine) {
            const std::lock_guard<std::mutex> lock(s.mu);
            const bool entered = s.pace == Session::Pace::Into && s.walker == parent->thread_;
            if (entered || (s.pace != Session::Pace::None && !s.walker && s.heir == parent->thread_)) {
                s.pace = Session::Pace::Into;
                s.walker = mine;
            }
        }
    } else {
        call_ = nextSerial();
        base_ = call_;
        unit_.last.store(call_, std::memory_order_relaxed);
        const std::lock_guard<std::mutex> lock(unit_.mu);
        if (unit_.idle.empty()) {
            values_ = new Values(unit_.wires.size());
        } else {
            values_ = unit_.idle.back();
            unit_.idle.pop_back();
        }
        unit_.active.push_back(values_);
    }
    turn_ = base_;
    if (failures_ > 0) before_ = mine->failed;
    {
        const std::lock_guard<std::mutex> lock(mine->mu);
        up_ = mine->top;
        mine->top = this;
    }
    ++mine->depth;
    thread_ = mine;
}

void Frame::leave()
{
    Session& s = session();
    Thread* const mine = thread_;
    // Une erreur qui sort d'ici : le bloc d'où elle part, au plus profond, est dit à l'appelant. Celle d'un corps passe à ce qui
    // l'a lancé, par la structure (relay). Un VI exécuté pendant qu'une autre remontait, le destructeur d'un objet, la laisse
    // repartir : ce que lui-même lève n'ira pas plus loin.
    const Origin from = std::uncaught_exceptions() > failures_ ? rising() : Origin();
    mine->failed = failures_ > 0 ? before_ : parent_ ? Origin() : from;
    --mine->depth;
    {
        const std::lock_guard<std::mutex> lock(mine->mu);
        mine->top = up_;
    }
    {
        const std::lock_guard<std::mutex> lock(unit_.mu);
        // Ce qui finit est presque toujours le dernier commencé.
        for (std::size_t k = unit_.active.size(); k-- > 0;) {
            if (unit_.active[k] != values_) continue;
            unit_.active.erase(unit_.active.begin() + static_cast<std::ptrdiff_t>(k));
            break;
        }
        if (parent_) {
            if (from.unit) parent_->remember({origin_, base_, from});
            hand();
            delete values_;
        } else {
            unit_.idle.push_back(values_);
        }
        if (unit_.idle.size() > kIdle) {
            Values* const oldest = unit_.idle.front();
            unit_.idle.erase(unit_.idle.begin());
            for (std::size_t k = 0; k < unit_.wires.size(); ++k) unit_.retired[k] += oldest->slots[k].passes.load(std::memory_order_relaxed);
            delete oldest;
        }
    }
    if (up_) return;
    // Ce fil d'exécution sort de son dernier VI.
    here() = nullptr;
    {
        const std::lock_guard<std::mutex> lock(s.mu);
        s.threads.erase(std::remove(s.threads.begin(), s.threads.end(), mine), s.threads.end());
        if (!parent_) s.error = from;   // le dernier appel fini l'emporte : d'une DLL, le programme en fait plusieurs
        Thread* const launcher = parent_ && parent_->thread_ != mine ? parent_->thread_ : nullptr;
        if (s.walker == mine || (!s.walker && s.heir == mine)) {   // il était conduit : la suite est à qui l'a lancé
            s.walker = nullptr;
            s.heir = launcher;
            if (!launcher) s.pace = Session::Pace::None;
            s.signal();
        }
    }
    delete mine;
}

// Un corps finit : ce qui l'a lancé reçoit ses valeurs, et garde celles du dernier tour, quel que soit l'ordre où ils finissent.
// Sous le verrou du VI.
void Frame::hand()
{
    Values& to = *parent_->values_;
    const std::lock_guard<std::mutex> lock(to.mu);
    for (std::size_t k = 0; k < unit_.wires.size(); ++k) {
        Slot& from = values_->slots[k];
        const std::uint64_t passes = from.passes.load(std::memory_order_relaxed);
        if (passes == 0) continue;
        Slot& slot = to.slots[k];
        const std::uint64_t turn = from.turn.load(std::memory_order_relaxed);
        if (slot.passes.load(std::memory_order_relaxed) == 0 || turn > slot.turn.load(std::memory_order_relaxed)) {
            slot.bits.store(from.bits.load(std::memory_order_relaxed), std::memory_order_relaxed);
            slot.kind.store(from.kind.load(std::memory_order_relaxed), std::memory_order_relaxed);
            slot.bytes.swap(from.bytes);
            slot.turn.store(turn, std::memory_order_relaxed);
        }
        slot.passes.fetch_add(passes, std::memory_order_release);
    }
}

// Le bloc d'où part l'erreur qui remonte jusqu'ici : un bloc d'un VI appelé ; celui qu'une structure a retenu, si on l'attendait ;
// sinon, celui où l'on est.
Origin Frame::rising()
{
    if (thread_->failed.unit) return thread_->failed;
    const int at = place();
    if (at < 0) return Origin();
    if (at != node_.load(std::memory_order_relaxed)) {
        const std::lock_guard<std::mutex> lock(unit_.mu);
        for (const Failure& known : below_) {
            if (known.structure != at) continue;
            const Origin from = known.from;
            forget(at);
            return from;
        }
    }
    return Origin{&unit_, at};
}

void Frame::keepError(int node)
{
    const Origin from = rising();
    thread_->failed = Origin();
    const std::lock_guard<std::mutex> lock(unit_.mu);
    forget(node);
    if (from.unit) remember({node, 0, from});
}

// Retient d'où part l'erreur d'une structure de ce corps. De plusieurs tours d'une boucle parallèle, le premier parti : c'est la
// sienne qui est relancée. Sous le verrou du VI, comme ce qui suit.
void Frame::remember(const Failure& failure)
{
    for (Failure& known : below_) {
        if (known.structure != failure.structure) continue;
        if (failure.since < known.since) known = failure;
        return;
    }
    below_.push_back(failure);
}

void Frame::forget(int structure)
{
    below_.erase(std::remove_if(below_.begin(), below_.end(), [&](const Failure& f) { return f.structure == structure; }), below_.end());
}

void Frame::halt(int node, int wire)
{
    session().halt(*this, *thread_, node, wire);
}

}  // namespace fl::dbg
