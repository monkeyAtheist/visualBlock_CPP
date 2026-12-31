// panel_transport.cpp — la face-avant d'un programme (Filaire 0.59) : le registre de ses commandes et de ses
// indicateurs, et le serveur local qui les donne à l'éditeur. Voir panel_transport.h.
//
// Le serveur est fait des liaisons (link_transport.h) : une écoute TCP sur 127.0.0.1, un fil qui accepte, un fil par
// requête (une connexion, une requête, une réponse). Le registre ne se détruit jamais : un fil du serveur peut encore
// le lire quand le programme finit.
//
// L'IHM (0.61) : le même serveur donne aussi la page, compilée dans le programme, à la fenêtre qu'il ouvre
// (ihm_transport.h) ; il sait quelles pages sont là, et arrête le programme quand la dernière s'en va.

#include "panel_transport.h"

#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <fstream>
#include <ios>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <sstream>
#include <thread>
#include <utility>
#include <vector>

#include "disk_transport.h"
#include "frame_transport.h"
#include "ihm_transport.h"
#include "link_transport.h"
#include "panel_events.h"

namespace fl::panel {

namespace {

using Clock = std::chrono::steady_clock;

constexpr std::size_t kMaxHead = 16 * 1024;           // la ligne de requête et les en-têtes
constexpr std::size_t kMaxBody = 8 * 1024 * 1024;     // une valeur réglée par la page : un grand tableau y tient
constexpr int kRequestMs = 10000;                     // le temps laissé à une requête pour arriver en entier
constexpr int kPollMs = 20000;                        // l'attente d'un changement, au plus
constexpr int kIhmPollMs = 5000;                      // dans une IHM : la page redit plus souvent qu'elle est là
constexpr long long kHandoffTalkMs = 1000;            // une page qui parle encore si longtemps après le retrait du navigateur lancé vit ailleurs
constexpr int kMinGapMs = 30;                         // entre deux états rendus : trente par seconde au plus
constexpr long long kLateMs = 1500;                   // ce qu'on laisse à la page pour refermer une popup au bout de son temps
constexpr int kMaxWorkers = 48;                       // requêtes servies à la fois : une page demande d'un coup tous ses fichiers
constexpr int kMaxDepth = 64;                         // profondeur d'une valeur JSON

// ------------------------------------------------------------------------------------------------------------------
// Le JSON de l'enveloppe : assez pour découper un objet en ses membres. Les valeurs elles-mêmes sont lues par
// l'emplacement qui les reçoit (fl_panel.h).
// ------------------------------------------------------------------------------------------------------------------

void skipSpace(const std::string& s, std::size_t& i)
{
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) ++i;
}

int hexDigit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

void appendUtf8(std::string& out, unsigned cp)
{
    if (cp < 0x80u) {
        out += static_cast<char>(cp);
    } else if (cp < 0x800u) {
        out += static_cast<char>(0xC0u | (cp >> 6));
        out += static_cast<char>(0x80u | (cp & 0x3Fu));
    } else if (cp < 0x10000u) {
        out += static_cast<char>(0xE0u | (cp >> 12));
        out += static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu));
        out += static_cast<char>(0x80u | (cp & 0x3Fu));
    } else {
        out += static_cast<char>(0xF0u | (cp >> 18));
        out += static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu));
        out += static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu));
        out += static_cast<char>(0x80u | (cp & 0x3Fu));
    }
}

bool hex4(const std::string& s, std::size_t i, unsigned& value)
{
    if (i + 4 > s.size()) return false;
    value = 0;
    for (std::size_t k = 0; k < 4; ++k) {
        const int d = hexDigit(s[i + k]);
        if (d < 0) return false;
        value = value * 16u + static_cast<unsigned>(d);
    }
    return true;
}

// Une chaîne JSON à partir de son guillemet ouvrant : i passe après son guillemet fermant. out, s'il est donné, la reçoit
// décodée.
bool readString(const std::string& s, std::size_t& i, std::string* out)
{
    if (i >= s.size() || s[i] != '"') return false;
    ++i;
    while (i < s.size()) {
        const char c = s[i++];
        if (c == '"') return true;
        if (static_cast<unsigned char>(c) < 0x20u) return false;
        if (c != '\\') {
            if (out) *out += c;
            continue;
        }
        if (i >= s.size()) return false;
        const char e = s[i++];
        char plain = 0;
        switch (e) {
            case '"': plain = '"'; break;
            case '\\': plain = '\\'; break;
            case '/': plain = '/'; break;
            case 'b': plain = '\b'; break;
            case 'f': plain = '\f'; break;
            case 'n': plain = '\n'; break;
            case 'r': plain = '\r'; break;
            case 't': plain = '\t'; break;
            case 'u': {
                unsigned cp = 0;
                if (!hex4(s, i, cp)) return false;
                i += 4;
                // Une paire de substitution : les deux moitiés d'un caractère au-delà de U+FFFF.
                if (cp >= 0xD800u && cp <= 0xDBFFu && i + 6 <= s.size() && s[i] == '\\' && s[i + 1] == 'u') {
                    unsigned low = 0;
                    if (hex4(s, i + 2, low) && low >= 0xDC00u && low <= 0xDFFFu) {
                        cp = 0x10000u + ((cp - 0xD800u) << 10) + (low - 0xDC00u);
                        i += 6;
                    }
                }
                if (cp >= 0xD800u && cp <= 0xDFFFu) cp = 0xFFFDu;   // une moitié seule
                if (out) appendUtf8(*out, cp);
                continue;
            }
            default: return false;
        }
        if (out) *out += plain;
    }
    return false;
}

// Passe une valeur JSON : i va de son premier caractère à celui qui la suit. Ne vérifie que sa forme d'ensemble (les
// chaînes, l'emboîtement) : l'emplacement qui la reçoit la lit pour de bon.
bool skipValue(const std::string& s, std::size_t& i, int depth)
{
    if (depth > kMaxDepth || i >= s.size()) return false;
    const char c = s[i];
    if (c == '"') return readString(s, i, nullptr);
    if (c == '{' || c == '[') {
        const char close = c == '{' ? '}' : ']';
        ++i;
        skipSpace(s, i);
        if (i < s.size() && s[i] == close) {
            ++i;
            return true;
        }
        for (;;) {
            skipSpace(s, i);
            if (c == '{') {
                if (!readString(s, i, nullptr)) return false;
                skipSpace(s, i);
                if (i >= s.size() || s[i] != ':') return false;
                ++i;
                skipSpace(s, i);
            }
            if (!skipValue(s, i, depth + 1)) return false;
            skipSpace(s, i);
            if (i >= s.size()) return false;
            if (s[i] == close) {
                ++i;
                return true;
            }
            if (s[i] != ',') return false;
            ++i;
        }
    }
    // Un nombre, true, false, null : des caractères sans espace ni ponctuation de structure.
    const std::size_t start = i;
    while (i < s.size() && (std::isalnum(static_cast<unsigned char>(s[i])) || s[i] == '-' || s[i] == '+' || s[i] == '.')) ++i;
    return i > start;
}

// Les éléments d'un tableau JSON, chacun tel qu'il est écrit.
bool splitArray(const std::string& text, std::vector<std::string>& items)
{
    items.clear();
    std::size_t i = 0;
    skipSpace(text, i);
    if (i >= text.size() || text[i] != '[') return false;
    ++i;
    skipSpace(text, i);
    if (i < text.size() && text[i] == ']') {
        ++i;
    } else {
        for (;;) {
            skipSpace(text, i);
            const std::size_t start = i;
            if (!skipValue(text, i, 1)) return false;
            items.push_back(text.substr(start, i - start));
            skipSpace(text, i);
            if (i >= text.size()) return false;
            if (text[i] == ']') {
                ++i;
                break;
            }
            if (text[i] != ',') return false;
            ++i;
        }
    }
    skipSpace(text, i);
    return i == text.size();
}

// Le texte d'une chaîne JSON écrite seule : « "abc" ».
bool stringOf(const std::string& raw, std::string& out)
{
    out.clear();
    std::size_t i = 0;
    skipSpace(raw, i);
    if (!readString(raw, i, &out)) return false;
    skipSpace(raw, i);
    return i == raw.size();
}

const std::string* memberOf(const std::vector<Member>& members, const char* name)
{
    for (const Member& m : members)
        if (m.name == name) return &m.value;
    return nullptr;
}

std::string quoted(const std::string& s)
{
    std::string out = "\"";
    for (const char ch : s) {
        switch (ch) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (static_cast<unsigned char>(ch) < 0x20u) {
                    char buf[8];
                    std::snprintf(buf, sizeof buf, "\\u%04x", static_cast<unsigned>(static_cast<unsigned char>(ch)));
                    out += buf;
                } else {
                    out += ch;
                }
        }
    }
    return out + "\"";
}

// ------------------------------------------------------------------------------------------------------------------
// Le registre
// ------------------------------------------------------------------------------------------------------------------

struct Gone {
    std::string json;
    std::uint64_t changed = 0;
    std::vector<Sample> trail;      // ce qu'il avait gardé de ses écritures (0.60) : la page les lira encore
    std::uint64_t before = 0;       // les écritures faites avant la première gardée
    bool drawn = false;             // il portait une image : ses pixels, que la page demandera encore
    Picture picture;
};

struct Registry {
    std::mutex mu;                         // les listes ci-dessous ; pris avant le verrou d'un emplacement, jamais après
    std::vector<Slot*> slots;
    std::map<std::string, Gone> gone;      // la dernière valeur des emplacements détruits
    std::map<std::string, std::string> initial;   // les valeurs de départ des commandes, telles qu'init.json les écrit
    std::set<std::string> latched;         // celles des boutons armés
    std::map<std::string, std::size_t> traced;   // les indicateurs dont chaque écriture est gardée (0.60), et combien
    Clock::time_point origin = Clock::now();   // l'instant zéro des traces : l'ouverture de la face-avant
    std::atomic<long long> gap{kMinGapMs}; // l'attente avant le prochain état, d'après la taille du dernier
    std::string dir;                       // le dossier de l'exécution ; vide : pas de face-avant
    std::string token;
    std::atomic<std::uint64_t> version{1};
    std::atomic<bool> done{false};
    std::atomic<int> code{0};
    std::atomic<bool> stopping{false};
    std::atomic<bool> finalSeen{false};    // la page a reçu un état qui dit « done »
    std::atomic<int> workers{0};
    std::atomic<int> polling{0};           // demandes d'état en attente
    std::atomic<bool> started{false};
    std::atomic<bool> finished{false};
    std::atomic<int> port{0};
    std::atomic<long long> lastPoll{0};    // l'instant de la dernière demande d'état, en ms de l'horloge
    std::atomic<long long> lastState{0};   // celui du dernier état rendu
    std::unique_ptr<link::Listener> listener;
    std::thread acceptor;

    // --- L'IHM (0.61) : le programme a sa fenêtre ---
    std::atomic<bool> ihm{false};
    const Asset* assets = nullptr;         // les fichiers de la page
    std::size_t assetCount = 0;
    std::string stop;                      // la commande que la fermeture de la fenêtre met à vrai ; vide : aucune
    bool closeAtEnd = false;               // la fenêtre se ferme quand le diagramme a fini
    bool fullscreen = false;               // elle s'est ouverte en plein écran (0.62)
    long long firstMs = 60000;             // l'attente de la première page
    long long graceMs = 1500;              // après le départ de la dernière page : elle se recharge peut-être
    long long goneMs = 12000;              // après l'arrêt du navigateur, sans nouvelle d'une page : plus que kIhmPollMs
    long long handoffMs = 5000;            // un navigateur qui s'arrête plus tôt a passé l'adresse à un autre, déjà ouvert
    long long stopMs = 10000;              // ce qu'on laisse au diagramme pour finir quand la fenêtre se ferme
    // Les pages présentes, et l'instant de leur dernière demande (sous mu, comme tout ce qui suit jusqu'à « error »).
    std::map<std::string, long long> pages;
    // Le rang du dernier message de chaque page qui numérote les siens, et l'instant où il est arrivé : gardé un moment
    // après son départ, pour reconnaître ses retardataires.
    struct Rank {
        long long last = -1;
        long long at = 0;
    };
    std::map<std::string, Rank> ranks;
    bool seen = false;                     // une page s'est présentée
    long long emptySince = 0;              // l'instant où la dernière page est partie
    long long lastHeard = 0;               // celui de la dernière demande d'une page
    long long lastTick = 0;                // celui du dernier regard sur les pages
    bool browserGone = false;              // le navigateur lancé s'est arrêté
    long long browserGoneAt = 0;
    bool browserEarly = false;             // il s'est arrêté à peine lancé : il a passé la main, ou il est mort
    long long browserEarlyAt = 0;
    bool handedOff = false;                // une page a parlé bien après : un autre navigateur montre la fenêtre
    long long browserExitAt = 0;           // l'instant où le navigateur lancé s'est arrêté ; 0 : il tourne, ou il n'y en a pas
    long long endedAt = 0;                 // celui de la fin du diagramme
    std::uint64_t dialogId = 0;            // la boîte de dialogue en cours, et sa réponse
    std::string dialogJson;                // … telle que la page la lit, son accolade fermante en moins (dialogText)
    bool dialogOpen = false;
    bool answered = false;
    long long dialogUntil = 0;             // l'instant où une popup se referme d'elle-même ; zéro : jamais
    std::size_t dialogItems = 0;           // ses cases, ses réponses
    Picture dialogPicture;                 // son image
    Answer answer;
    // Les notifications que la page n'a pas fini de montrer (Notice), de la plus ancienne à la dernière.
    struct Note {
        std::uint64_t id = 0;
        std::string json;                  // telle que la page la lit, son accolade fermante en moins
        long long lasts = 0;
        long long until = 0;               // l'instant où elle s'en va ; zéro : personne ne l'a encore vue, ou elle reste
    };
    std::vector<Note> notes;
    std::uint64_t noteId = 0;
    std::string error;                     // l'erreur qui a arrêté le diagramme
    Orders orders;                         // ce que le diagramme fait faire aux éléments (sous mu)
    // De quoi lire le disque, quand un élément fait choisir un fichier ; et la boîte du système, une à la fois (sous mu) : son
    // numéro, ce qu'on y a choisi.
    const fl::disk::Tools* disk = nullptr;
    std::uint64_t boxId = 0;
    bool boxOpen = false;
    fl::disk::Picked picked = fl::disk::Picked::Closed;
    std::string pickedPath;                // le chemin choisi ; pourquoi la boîte ne s'est pas ouverte, sinon
    // Les pages des cadres web : de quoi ouvrir leur adresse, quand l'IHM en a un ; ouverte à la première demande, elle, et le
    // lieu de ces pages (sous frameMu).
    const fl::frame::Tools* frames = nullptr;
    std::mutex frameMu;
    std::unique_ptr<fl::frame::Server> frameServer;
    std::string framePlace;
    std::mutex askMu;                      // une boîte de dialogue à la fois ; pris avant mu
    std::atomic<bool> dialogs{false};      // une page sait montrer les boîtes de dialogue
    std::atomic<bool> closing{false};      // la fenêtre doit se fermer
    std::atomic<long long> closingAt{0};   // l'instant où le diagramme l'a demandé (closeWindow) ; zéro : il ne l'a pas fait
    std::atomic<bool> windowGone{false};   // elle est fermée
    std::thread watcher;
};

Registry& registry()
{
    static Registry* r = new Registry;   // jamais détruit : voir l'en-tête du fichier
    return *r;
}

long long nowMs()
{
    return std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count();
}

void complain(const std::string& text)
{
    std::fprintf(stderr, "Face-avant : %s\n", text.c_str());
    std::fflush(stderr);
}

// ------------------------------------------------------------------------------------------------------------------
// HTTP
// ------------------------------------------------------------------------------------------------------------------

struct Request {
    std::string method;
    std::string path;
    std::map<std::string, std::string> query;
    std::map<std::string, std::string> headers;   // les noms en minuscules
    std::string body;
};

std::string lower(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

std::string trimmed(const std::string& s)
{
    std::size_t a = 0;
    std::size_t b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r')) --b;
    return s.substr(a, b - a);
}

// Lit une requête entière. status reste à zéro si elle est bien formée ; sinon c'est le statut à rendre (400, 413), ou −1
// si la connexion s'est fermée ou n'a rien envoyé à temps : il n'y a alors rien à répondre.
bool readRequest(link::Stream& stream, Request& req, int& status)
{
    status = 0;
    const Clock::time_point deadline = Clock::now() + std::chrono::milliseconds(kRequestMs);
    std::string data;
    std::size_t headEnd = std::string::npos;
    char buf[4096];
    const auto more = [&]() {
        const long long left = std::chrono::duration_cast<std::chrono::milliseconds>(deadline - Clock::now()).count();
        if (left <= 0 || registry().stopping) return false;
        bool closed = false;
        const std::size_t n = stream.receive(buf, sizeof buf, static_cast<int>((std::min)(left, 200LL)), closed);
        if (n > 0) data.append(buf, n);
        return n > 0 || !closed;
    };
    while (headEnd == std::string::npos) {
        headEnd = data.find("\r\n\r\n");
        if (headEnd != std::string::npos) break;
        if (data.size() > kMaxHead) {
            status = 400;
            return false;
        }
        if (!more()) {
            status = -1;
            return false;
        }
    }
    if (headEnd > kMaxHead) {   // un en-tête entier, mais trop long : arrivé d'un coup, il a passé le contrôle de la boucle
        status = 400;
        return false;
    }
    std::istringstream head(data.substr(0, headEnd));
    std::string line;
    if (!std::getline(head, line)) {
        status = 400;
        return false;
    }
    line = trimmed(line);
    const std::size_t sp1 = line.find(' ');
    const std::size_t sp2 = line.rfind(' ');
    if (sp1 == std::string::npos || sp2 == sp1 || line.compare(sp2 + 1, 5, "HTTP/") != 0) {
        status = 400;
        return false;
    }
    req.method = line.substr(0, sp1);
    const std::string target = line.substr(sp1 + 1, sp2 - sp1 - 1);
    const std::size_t mark = target.find('?');
    req.path = target.substr(0, mark);
    if (mark != std::string::npos) {
        std::size_t at = mark + 1;
        while (at <= target.size()) {
            const std::size_t amp = (std::min)(target.find('&', at), target.size());
            const std::string pair = target.substr(at, amp - at);
            const std::size_t eq = pair.find('=');
            if (!pair.empty()) req.query[pair.substr(0, eq)] = eq == std::string::npos ? std::string() : pair.substr(eq + 1);
            at = amp + 1;
        }
    }
    while (std::getline(head, line)) {
        const std::size_t colon = line.find(':');
        if (colon == std::string::npos) continue;
        req.headers[lower(trimmed(line.substr(0, colon)))] = trimmed(line.substr(colon + 1));
    }
    std::size_t length = 0;
    const auto found = req.headers.find("content-length");
    if (found != req.headers.end()) {
        const std::string& text = found->second;
        if (text.empty() || text.size() > 9 || text.find_first_not_of("0123456789") != std::string::npos) {
            status = 400;
            return false;
        }
        length = static_cast<std::size_t>(std::strtoul(text.c_str(), nullptr, 10));
    }
    if (length > kMaxBody) {
        status = 413;
        return false;
    }
    req.body = data.substr(headEnd + 4);
    while (req.body.size() < length) {
        const std::size_t before = data.size();
        if (!more()) {
            status = -1;
            return false;
        }
        req.body.append(data, before, std::string::npos);
    }
    req.body.resize(length);
    return true;
}

void respond(link::Stream& stream, int status, const std::string& body, const char* type = "application/json; charset=utf-8")
{
    const char* reason = status == 200 ? "OK" : status == 400 ? "Bad Request" : status == 403 ? "Forbidden" : status == 404 ? "Not Found"
                       : status == 405 ? "Method Not Allowed" : status == 413 ? "Payload Too Large" : "Service Unavailable";
    std::string out = "HTTP/1.1 " + std::to_string(status) + " " + reason + "\r\n";
    out += std::string("Content-Type: ") + type + "\r\n";
    out += "Content-Length: " + std::to_string(body.size()) + "\r\n";
    out += "X-Content-Type-Options: nosniff\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n";
    out += body;
    const Clock::time_point deadline = Clock::now() + std::chrono::milliseconds(kRequestMs);
    std::size_t sent = 0;
    try {
        while (sent < out.size() && Clock::now() < deadline && !registry().finished) sent += stream.send(out.data() + sent, out.size() - sent, 200);
        stream.flush(1000);
        link::finishOnceRead(stream, out.size());
    } catch (const link::Failure&) {
        // La page est partie avant la réponse : rien à faire.
    }
}

std::string failure(const std::string& why)
{
    return "{\"ok\":false,\"error\":" + quoted(why) + "}";
}

// Ce qui a changé depuis la version « since », tel que la page le lit.
// Un nombre fini, par le texte le plus court qui le redonne.
std::string numberText(double v)
{
    char buf[40];
    for (int digits = 15; digits <= 17; ++digits) {
        std::snprintf(buf, sizeof buf, "%.*g", digits, v);
        if (std::strtod(buf, nullptr) == v) break;
    }
    std::string text = buf;
    std::replace(text.begin(), text.end(), ',', '.');   // la virgule du poste, si le programme l'a demandée (setlocale)
    return text;
}

// Des écritures tracées, pour l'état : "id":{"at":N,"p":[instant, valeur, instant, valeur…]}. N est le nombre d'écritures
// faites avant la première ; une valeur qui n'est pas un nombre fini vaut null.
void addTrail(std::string& trails, const std::string& id, const Sample* samples, std::size_t count, std::uint64_t before)
{
    trails += (trails.empty() ? "" : ",") + quoted(id) + ":{\"at\":" + std::to_string(before) + ",\"p\":[";
    for (std::size_t k = 0; k < count; ++k) {
        if (k > 0) trails += ',';
        trails += numberText(samples[k].t);
        trails += ',';
        if (std::isfinite(samples[k].v)) trails += numberText(samples[k].v);
        else trails += "null";
    }
    trails += "]}";
}

// Ce que le programme attend des éléments de son IHM (panel_events.h) : la page n'annonce que cela. Rien n'est attendu : rien
// n'est dit.
std::string hears()
{
    const std::vector<Listened> all = listened();
    std::vector<std::string> done;
    std::string out;
    for (const Listened& one : all) {
        if (std::find(done.begin(), done.end(), one.id) != done.end()) continue;
        done.push_back(one.id);
        std::string words;
        for (const Listened& same : all)
            if (same.id == one.id) words += (words.empty() ? "" : ",") + quoted(gestureWord(same.kind));
        out += (out.empty() ? "" : ",") + quoted(one.id) + ":[" + words + "]";
    }
    return out.empty() ? out : ",\"hears\":{" + out + "}";
}

// Ce que le diagramme a fait faire à ses éléments depuis la version « since » (Orders, panel_transport.h).
std::string calls(Registry& r, std::uint64_t since, std::uint64_t version)
{
    std::string out;
    const std::lock_guard<std::mutex> lock(r.mu);
    for (const Order& order : r.orders.since(since, version))
        out += (out.empty() ? "" : ",") + ("{\"id\":" + quoted(order.id)) + ",\"do\":" + quoted(order.method) + (order.args.empty() ? "" : "," + order.args) + "}";
    return out.empty() ? out : ",\"calls\":[" + out + "]";
}

// La boîte de dialogue qui attend sa réponse, telle que la page la lit ; « left » : le temps qu'il lui reste, en
// millisecondes, si elle se referme d'elle-même. Sous mu.
std::string dialogText(const Registry& r)
{
    return r.dialogJson + (r.dialogUntil == 0 ? "" : ",\"left\":" + std::to_string((std::max)(0LL, r.dialogUntil - nowMs()))) + "}";
}

// Les notifications qui n'ont pas fini leur temps : il court du premier état qui les donne — une fenêtre met un instant à
// s'ouvrir. « left » : ce qu'il leur en reste, en millisecondes ; absent : elles restent jusqu'à ce qu'on les ferme. Sous mu.
std::string noticesText(Registry& r)
{
    const long long now = nowMs();
    std::string out;
    for (auto it = r.notes.begin(); it != r.notes.end();) {
        if (it->until != 0 && now >= it->until) {
            it = r.notes.erase(it);
            continue;
        }
        if (it->lasts > 0 && it->until == 0) it->until = now + it->lasts;
        out += (out.empty() ? "" : ",") + it->json + (it->until == 0 ? "" : ",\"left\":" + std::to_string(it->until - now)) + "}";
        ++it;
    }
    return out.empty() ? out : ",\"notices\":[" + out + "]";
}

std::string collect(std::uint64_t since, bool final)
{
    Registry& r = registry();
    const int code = r.code.load();
    // La version d'abord, les valeurs ensuite : un changement qui arrive entre les deux sera rendu deux fois, jamais perdu.
    const std::uint64_t version = r.version.load();
    std::string values;
    std::string trails;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        std::string json;
        std::vector<Sample> samples;
        for (const Slot* slot : r.slots) {
            // Les points tracés jusqu'à cette version, pas au-delà : ceux qui arrivent pendant qu'on rassemble seront du
            // prochain état, et aucun n'est rendu deux fois.
            samples.clear();
            std::uint64_t before = 0;
            if (slot->trail(since, version, samples, before)) addTrail(trails, slot->id, samples.data(), samples.size(), before);
            std::uint64_t changed = 0;
            json.clear();
            if (!slot->snapshot(since, json, changed)) continue;
            values += (values.empty() ? "" : ",") + quoted(slot->id) + ":" + json;
        }
        for (const auto& entry : r.gone) {
            // Ce qu'un emplacement détruit (une variable locale, à la fin de son VI) avait gardé de ses écritures.
            const std::vector<Sample>& kept = entry.second.trail;
            std::size_t from = kept.size();
            while (from > 0 && kept[from - 1].version > since) --from;
            std::size_t to = from;
            while (to < kept.size() && kept[to].version <= version) ++to;
            if (to > from) addTrail(trails, entry.first, kept.data() + from, to - from, entry.second.before + from);
            if (entry.second.changed <= since) continue;
            values += (values.empty() ? "" : ",") + quoted(entry.first) + ":" + entry.second.json;
        }
    }
    std::string more;
    if (r.ihm || r.dialogs) {
        // La boîte de dialogue qui attend sa réponse (0.61), les notifications ; et, dans une IHM, l'erreur qui a arrêté le
        // diagramme, la fenêtre à fermer.
        const std::lock_guard<std::mutex> lock(r.mu);
        if (r.dialogOpen && !r.answered) more += ",\"dialog\":" + dialogText(r);
        more += noticesText(r);
        if (!r.error.empty()) more += ",\"error\":" + quoted(r.error);
        if (r.closing) more += ",\"closing\":true";
    }
    if (since == 0) more += hears();
    more += calls(r, since, version);
    return "{\"version\":" + std::to_string(version) + ",\"done\":" + (final ? "true" : "false") + ",\"code\":" + std::to_string(code) +
           ",\"values\":{" + values + "}" + (trails.empty() ? "" : ",\"trails\":{" + trails + "}") + more + "}";
}

// Le nom de l'image d'une popup, pour /picture.
std::string popupPicture(std::uint64_t dialog)
{
    return "popup-" + std::to_string(dialog);
}

// L'image que porte cette variable, ou portait (Slot::picture) ; celle de la popup ouverte. Faux : ce n'est pas une image, ou
// cette variable n'existe pas.
bool pictureOf(Registry& r, const std::string& id, Picture& picture)
{
    const std::lock_guard<std::mutex> lock(r.mu);
    if (r.dialogOpen && id == popupPicture(r.dialogId)) {
        picture = r.dialogPicture;
        return true;
    }
    for (const Slot* slot : r.slots)
        if (slot->id == id) return slot->picture(picture);
    const auto gone = r.gone.find(id);
    if (gone == r.gone.end() || !gone->second.drawn) return false;
    picture = gone->second.picture;
    return true;
}

// Une image telle qu'elle voyage : sa largeur, sa hauteur, ses pixels (/picture, panel_transport.h).
std::string pictureBytes(const Picture& picture)
{
    const bool seen = picture.pixels && picture.width > 0 && picture.height > 0;
    const std::size_t size = seen ? static_cast<std::size_t>(picture.width) * static_cast<std::size_t>(picture.height) * 4 : 0;
    std::string out;
    out.reserve(8 + size);
    for (const int side : {seen ? picture.width : 0, seen ? picture.height : 0})
        for (int shift = 0; shift < 32; shift += 8) out += static_cast<char>((static_cast<unsigned>(side) >> shift) & 255u);
    if (seen) out.append(reinterpret_cast<const char*>(picture.pixels.get()), size);
    return out;
}

// Écrit un fichier d'un seul tenant : sous un autre nom, puis renommé.
bool writeWhole(const std::string& path, const std::string& text)
{
    {
        std::ofstream out(path + ".tmp", std::ios::binary | std::ios::trunc);
        out << text;
        if (!out) return false;
    }
    std::remove(path.c_str());
    return std::rename((path + ".tmp").c_str(), path.c_str()) == 0;
}

// Les images que les variables portent à la fin, dans le dossier de l'exécution, chacune à son nom : « v2.image ». Une image
// vide n'en laisse pas.
void leavePictures(Registry& r)
{
    std::vector<std::pair<std::string, Picture>> all;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        for (const Slot* slot : r.slots) {
            Picture picture;
            if (slot->picture(picture)) all.emplace_back(slot->id, std::move(picture));
        }
        for (const auto& entry : r.gone)
            if (entry.second.drawn) all.emplace_back(entry.first, entry.second.picture);
    }
    for (const auto& one : all) {
        // L'identifiant fait un nom de fichier : des lettres, des chiffres, « - » et « _ », rien d'autre.
        const bool plain = !one.first.empty() && std::all_of(one.first.begin(), one.first.end(), [](unsigned char c) { return std::isalnum(c) != 0 || c == '-' || c == '_'; });
        if (plain && one.second.pixels) writeWhole(r.dir + "/" + one.first + ".image", pictureBytes(one.second));
    }
}

// L'état : ce qui a changé depuis « since ». Attend un changement, la fin du VI ou l'arrêt du serveur.
std::string state(std::uint64_t since, bool& final)
{
    Registry& r = registry();
    r.lastPoll = nowMs();
    struct Waiting {
        Waiting() { ++registry().polling; }
        ~Waiting() { --registry().polling; }
    } waiting;
    const Clock::time_point until = Clock::now() + std::chrono::milliseconds(r.ihm ? kIhmPollMs : kPollMs);
    // Une IHM dont le diagramme a fini attend encore : sa page reste là, et saura ainsi quand le programme s'en va.
    while (r.version.load() <= since && (!r.done || r.ihm) && !r.stopping && Clock::now() < until)
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    // Pas plus de trente états par seconde : une boucle qui écrit sans cesse ne noie pas la page.
    // Un état lourd (un grand tableau tracé à chaque tour) espace les suivants : 50 ms de plus par mégaoctet, une demi-seconde au plus.
    for (;;) {
        const long long wait = r.lastState.load() + r.gap.load() - nowMs();
        if (wait <= 0 || r.stopping) break;
        std::this_thread::sleep_for(std::chrono::milliseconds((std::min)(wait, 10LL)));
    }
    final = r.done.load();
    const std::string text = collect(since, final);
    r.lastState = nowMs();
    r.gap = (std::min)(500LL, kMinGapMs + static_cast<long long>(text.size() / 20000));
    return text;
}

// Où un geste s'est fait dans un tableur, dans un arbre (« at ») : [ligne, colonne, nom] par case, ou par branche. done : ce
// qu'ils ont en commun.
bool placesOf(const std::string& text, const Gesture& done, std::vector<Gesture>& gestures)
{
    std::vector<std::string> places;
    std::vector<std::string> parts;
    if (!splitArray(text, places)) return false;
    const auto rank = [](const std::string& s) {
        const double read = std::strtod(s.c_str(), nullptr);
        return read >= 0 && read < 2e9 ? static_cast<int>(read) : -1;
    };
    for (const std::string& place : places) {
        Gesture one = done;
        if (!splitArray(place, parts) || parts.size() != 3 || !stringOf(parts[2], one.name)) return false;
        one.row = rank(parts[0]);
        one.col = rank(parts[1]);
        gestures.push_back(std::move(one));
    }
    return !gestures.empty();
}

// Ce que l'utilisateur a fait d'un élément (panel_events.h) : un clic, une touche, le clavier qui y vient ou s'en va, une case
// changée ou choisie, une branche ouverte ou refermée, une fenêtre fermée. id : la cible, telle que « hears » l'a dite ; « shown » : la variable
// que montre cet élément, s'il en montre une.
std::string gesture(const std::vector<Member>& members, const std::string& id, const std::string& wordText)
{
    std::string word;
    Gesture done;
    if (stringOf(wordText, word)) done.kind = gestureKind(word);
    if (word.empty() || !isGesture(done.kind)) return failure("la demande annonce un geste inconnu");
    const auto number = [&](const char* name) {
        const std::string* v = memberOf(members, name);
        const double read = v ? std::strtod(v->c_str(), nullptr) : 0.0;
        return read > -1e6 && read < 1e6 ? static_cast<int>(read) : 0;
    };
    done.x = number("x");
    done.y = number("y");
    if (const std::string* key = memberOf(members, "key"); key && (!stringOf(*key, done.key) || done.key.size() > 64)) return failure("la demande ne dit pas quelle touche");
    std::vector<Gesture> gestures;
    if (done.kind < kEventCell || done.kind == kEventShut) gestures.push_back(done);
    else if (const std::string* at = memberOf(members, "at"); !at || !placesOf(*at, done, gestures)) return failure("la demande ne dit ni quelle case, ni quelle branche");
    std::string shown = id;
    if (const std::string* other = memberOf(members, "shown"); other && !stringOf(*other, shown)) return failure("la demande ne dit pas quelle variable montre l'élément");
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    const Slot* slot = nullptr;
    for (const Slot* s : r.slots)
        if (s->id == shown) slot = s;
    if (!userGestures(id, gestures, slot)) return failure("rien n'attend ce geste");
    return "{\"ok\":true}";
}

std::string set(const std::string& body)
{
    std::vector<Member> members;
    if (!splitObject(body, members)) return failure("la demande n'est pas un objet JSON");
    const std::string* idText = memberOf(members, "id");
    std::string id;
    if (!idText || !stringOf(*idText, id)) return failure("la demande ne dit pas quelle commande régler");
    if (const std::string* word = memberOf(members, "event")) return gesture(members, id, *word);
    const auto flag = [&](const char* name) {
        const std::string* v = memberOf(members, name);
        return v && *v == "true";
    };
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    Slot* slot = nullptr;
    for (Slot* s : r.slots)
        if (s->id == id) slot = s;
    if (!slot) return failure("cette commande n'existe pas, ou n'existe plus");
    if (!slot->control) return failure("« " + slot->name + " » est un indicateur : il ne se règle pas");
    // La réponse dit la version où la commande a pris sa valeur : un état plus ancien ne la connaît pas encore.
    const auto done = [&]() { return "{\"ok\":true,\"version\":" + std::to_string(slot->changed()) + "}"; };
    if (flag("release")) {
        slot->release();
        return done();
    }
    const std::string* value = memberOf(members, "value");
    if (!value) return failure("la demande ne donne pas de valeur");
    if (slot->everyone && flag("latch"))
        return failure("« " + slot->name + " » est une variable globale : un bouton ne s'y arme pas, plusieurs VI la lisent. Il commute : réglez-la à vrai, puis à faux");
    // Un geste de l'utilisateur : la valeur, et son événement pour les structures qui l'attendent (panel_events.h).
    std::string error;
    if (!userAssign(*slot, *value, flag("latch"), flag("held"), error)) return failure(error);
    return done();
}

// ------------------------------------------------------------------------------------------------------------------
// L'IHM (0.61) : les pages présentes, leurs fichiers, les boîtes de dialogue
// ------------------------------------------------------------------------------------------------------------------

// Un rang donné par une page : un entier sans signe, de seize chiffres au plus. -1 : elle n'en donne pas.
long long rankOf(const std::string& text)
{
    if (text.empty() || text.size() > 16 || text.find_first_not_of("0123456789") != std::string::npos) return -1;
    return std::strtoll(text.c_str(), nullptr, 10);
}

// Ce message d'une page dit-il encore quelque chose d'elle ? La page numérote ce qu'elle dit de sa présence (bonjour,
// demande d'état, au revoir). Chaque message a sa liaison, et son fil ici : parti avant un autre, il peut être traité
// après lui. C'est donc le rang, et non l'ordre d'arrivée, qui dit lequel est son dernier mot : un message d'un rang plus
// petit que le dernier reçu est un retardataire. Sans rang, l'ordre d'arrivée fait foi. À appeler sous le verrou du
// registre.
bool counts(Registry& r, const std::string& page, long long rank)
{
    if (page.empty() || rank < 0) return true;
    Registry::Rank& known = r.ranks[page];
    if (rank < known.last) return false;
    known.last = rank;
    known.at = nowMs();
    return true;
}

// Une page vient de parler. À appeler sous le verrou du registre.
void heard(Registry& r, const std::string& page, long long rank)
{
    const long long now = nowMs();
    r.lastHeard = now;
    // Le navigateur lancé s'est retiré à peine lancé, et une page parle encore bien après : il avait passé la main.
    if (r.browserEarly && now > r.browserEarlyAt + kHandoffTalkMs) r.handedOff = true;
    if (page.empty() || !counts(r, page, rank)) return;
    r.pages[page] = now;
    r.seen = true;
}

// La fenêtre est-elle fermée ? Oui quand la dernière page a dit au revoir et qu'aucune n'est revenue (une page qui se
// recharge part, puis revient), ou quand le navigateur lancé s'est arrêté et que plus aucune page ne parle. Une page
// qui se tait n'est pas une page partie : une fenêtre réduite peut dormir des heures. Le navigateur lancé n'est pas
// toujours celui qui montre la fenêtre (il a pu passer l'adresse à un autre, déjà ouvert) : son arrêt ne compte que si la
// page, qui redemande l'état toutes les cinq secondes au moins, se tait plus longtemps que cela. C'est ce silence qui se
// mesure, depuis la dernière demande reçue : une demande que le navigateur avait envoyée juste avant de s'arrêter arrive
// encore après lui, et ne dit pas qu'une page vit. Un navigateur arrêté à peine lancé a passé la main, ou il est mort (tué,
// planté) : ce qui les distingue, c'est que la page du premier parle encore bien après (handedOff) ; tant que ce n'est pas
// arrivé, le même silence vaut fenêtre fermée. À appeler sous le verrou du registre.
bool windowClosed(Registry& r)
{
    const long long now = nowMs();
    // L'ordinateur sort de veille : le temps écoulé ne dit rien des pages, qui dormaient aussi.
    if (r.lastTick != 0 && now - r.lastTick > 5000) {
        r.emptySince = now;
        r.browserGoneAt = now;
        r.browserEarlyAt = now;
        r.lastHeard = now;
    }
    r.lastTick = now;
    if (!r.seen) return false;
    if (r.pages.empty() && (r.closing || now - r.emptySince >= r.graceMs)) return true;
    // La fenêtre devait se fermer à la fin du diagramme, et le navigateur lancé s'est arrêté depuis : elle est fermée, que
    // l'au revoir de sa page soit arrivé ou non (un navigateur qui s'arrête avec sa dernière fenêtre ne l'envoie pas toujours).
    if (r.closing && r.browserExitAt != 0 && r.browserExitAt >= r.endedAt) return true;
    if (r.browserGone && now - (std::max)(r.browserGoneAt, r.lastHeard) >= r.goneMs) return true;
    return r.browserEarly && !r.handedOff && now - (std::max)(r.browserEarlyAt, r.lastHeard) >= r.goneMs;
}

// Le navigateur lancé pour la fenêtre s'est arrêté au bout de « lifetime » ms. Tout de suite après son lancement, ce n'est
// d'ordinaire pas la fenêtre qui s'est fermée : un navigateur déjà ouvert sur le même profil a reçu l'adresse, et le
// processus lancé s'est retiré. Mais il a pu aussi mourir à peine lancé : windowClosed les départage, par ce que dit la page.
void browserExited(long long lifetime)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    const long long now = nowMs();
    r.browserExitAt = now;
    if (lifetime < r.handoffMs) {
        r.browserEarly = true;
        r.browserEarlyAt = now;
        return;
    }
    r.browserGone = true;
    r.browserGoneAt = now;
}

// Un fichier de la page.
void serveAsset(link::Stream& stream, const std::string& path)
{
    Registry& r = registry();
    const std::string name = path.size() > 1 ? path.substr(1) : std::string("index.html");
    for (std::size_t k = 0; k < r.assetCount; ++k) {
        const Asset& a = r.assets[k];
        if (name != a.path) continue;
        respond(stream, 200, std::string(reinterpret_cast<const char*>(a.data), a.size), a.type);
        return;
    }
    respond(stream, 404, failure("adresse inconnue"));
}

// L'identifiant de la page qui parle, dans le corps de sa demande.
std::string pageOf(const std::vector<Member>& members)
{
    std::string id;
    const std::string* raw = memberOf(members, "page");
    if (!raw || !stringOf(*raw, id) || id.size() > 64) return std::string();
    return id;
}

// Le rang qu'elle donne à ce message (« n »), s'il en a un.
long long rankOf(const std::vector<Member>& members)
{
    const std::string* raw = memberOf(members, "n");
    return raw ? rankOf(*raw) : -1;
}

// La page se présente : elle dit les indicateurs dont elle trace chaque écriture, et si elle sait montrer une boîte de
// dialogue.
std::string hello(const std::string& body)
{
    std::vector<Member> members;
    if (!splitObject(body, members)) return failure("la demande n'est pas un objet JSON");
    const std::string page = pageOf(members);
    if (page.empty()) return failure("la page ne dit pas qui elle est");
    Registry& r = registry();
    if (r.ihm) fl::ihm::noteWindow();
    const std::lock_guard<std::mutex> lock(r.mu);
    heard(r, page, rankOf(members));
    if (const std::string* d = memberOf(members, "dialogs"); d && *d == "true") r.dialogs = true;
    std::vector<Member> traced;
    if (const std::string* t = memberOf(members, "traced"); t && splitObject(*t, traced)) {
        for (const Member& m : traced) {
            const unsigned long long wanted = std::strtoull(m.value.c_str(), nullptr, 10);
            const std::size_t capacity = wanted == 0 ? kTrail : static_cast<std::size_t>((std::min)(wanted, static_cast<unsigned long long>(kTrailMax)));
            // Déjà tracé ainsi (la page se recharge) : sa trace reste.
            if (const auto known = r.traced.find(m.name); known != r.traced.end() && known->second == capacity) continue;
            r.traced[m.name] = capacity;
            for (Slot* slot : r.slots)
                if (slot->id == m.name) slot->trace(capacity);
        }
    }
    return "{\"ok\":true}";
}

// La page s'en va.
std::string bye(const std::string& body)
{
    std::vector<Member> members;
    if (!splitObject(body, members)) return failure("la demande n'est pas un objet JSON");
    const std::string page = pageOf(members);
    const long long rank = rankOf(members);
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    // Elle a reparlé depuis cet au revoir, parti avant : elle est là.
    if (!counts(r, page, rank)) return "{\"ok\":true}";
    if (r.pages.erase(page) > 0 && r.pages.empty()) r.emptySince = nowMs();
    // L'au revoir d'une page qu'on n'a pas encore vue : sa fenêtre s'est fermée à peine ouverte, et son bonjour, parti
    // avant, n'est pas encore traité (il ne comptera plus). Elle est venue, et elle est partie.
    if (rank >= 0 && !page.empty() && !r.seen) {
        r.seen = true;
        if (r.pages.empty()) r.emptySince = nowMs();
    }
    // Les rangs des pages parties depuis une minute ne servent plus : leurs retardataires sont arrivés depuis longtemps.
    const long long now = nowMs();
    for (auto it = r.ranks.begin(); it != r.ranks.end();) {
        if (r.pages.count(it->first) == 0 && it->first != page && now - it->second.at > 60000) it = r.ranks.erase(it);
        else ++it;
    }
    return "{\"ok\":true}";
}

// La réponse à la boîte de dialogue en cours ; ou une notification que l'utilisateur a fermée.
std::string answerTo(const std::string& body)
{
    std::vector<Member> members;
    if (!splitObject(body, members)) return failure("la demande n'est pas un objet JSON");
    Registry& r = registry();
    if (const std::string* note = memberOf(members, "notice")) {
        const std::uint64_t which = std::strtoull(note->c_str(), nullptr, 10);
        const std::lock_guard<std::mutex> lock(r.mu);
        r.notes.erase(std::remove_if(r.notes.begin(), r.notes.end(), [&](const Registry::Note& one) { return one.id == which; }), r.notes.end());
        return "{\"ok\":true}";
    }
    const std::string* id = memberOf(members, "id");
    const std::string* button = memberOf(members, "button");
    if (!id || !button) return failure("la réponse ne dit ni à quelle boîte elle répond, ni par quel bouton");
    const std::lock_guard<std::mutex> lock(r.mu);
    if (!r.dialogOpen || r.answered || std::strtoull(id->c_str(), nullptr, 10) != r.dialogId) return failure("cette boîte n'attend plus de réponse");
    r.answer = Answer();
    r.answer.button = static_cast<int>(std::strtol(button->c_str(), nullptr, 10));
    if (const std::string* text = memberOf(members, "text")) stringOf(*text, r.answer.text);
    if (const std::string* on = memberOf(members, "on")) {
        std::string marks;
        stringOf(*on, marks);
        r.answer.on.assign(r.dialogItems, false);
        for (std::size_t k = 0; k < (std::min)(marks.size(), r.dialogItems); ++k) r.answer.on[k] = marks[k] == '1';
    }
    if (const std::string* pick = memberOf(members, "pick")) {
        const long rank = std::strtol(pick->c_str(), nullptr, 10);
        if (rank >= 0 && static_cast<unsigned long>(rank) < r.dialogItems) r.answer.pick = static_cast<int>(rank);
    }
    r.answered = true;
    return "{\"ok\":true}";
}

// Le texte que porte ce membre ; vide s'il n'y est pas, ou n'en est pas un.
std::string textOf(const std::vector<Member>& members, const char* name)
{
    std::string out;
    const std::string* raw = memberOf(members, name);
    return raw && stringOf(*raw, out) ? out : std::string();
}

// Ce que contient un dossier du disque (disk_transport.h, après la 0.62), pour la page.
std::string filesOf(const fl::disk::Tools& disk, const std::vector<Member>& members)
{
    const fl::disk::Listing found = disk.list(textOf(members, "path"));
    if (!found.error.empty()) return failure(found.error);
    const std::string stamp = std::to_string(found.stamp);
    if (stamp == textOf(members, "stamp")) return "{\"ok\":true,\"same\":true}";
    std::string dirs;
    std::string files;
    for (const fl::disk::Entry& e : found.entries) {
        std::string& to = e.folder ? dirs : files;
        to += (to.empty() ? "{\"name\":" : ",{\"name\":") + quoted(e.name) + (e.folder ? std::string() : ",\"size\":" + std::to_string(e.size)) + ",\"mtime\":" + std::to_string(e.time) + "}";
    }
    return "{\"ok\":true,\"path\":" + quoted(found.path) + ",\"parent\":" + quoted(found.parent) + ",\"top\":" + (found.top ? "true" : "false") +
           (found.file.empty() ? std::string() : ",\"file\":" + quoted(found.file)) + ",\"dirs\":[" + dirs + "],\"files\":[" + files + "],\"truncated\":" + (found.truncated ? "true" : "false") +
           ",\"stamp\":\"" + stamp + "\"}";
}

// La page d'un cadre web (frame_transport.h, après la 0.62) : un fichier de la vue, du disque ; du HTML que le diagramme a écrit.
// Elle a son adresse à elle, d'où elle ne peut rien sur celle-ci. Un chemin part du dossier courant, comme dans tout bloc.
std::string frameOf(Registry& r, const std::vector<Member>& members)
{
    fl::frame::Server* pages = nullptr;
    std::string place;
    try {
        const std::lock_guard<std::mutex> lock(r.frameMu);
        if (!r.frameServer) {
            r.frameServer = r.frames->open("127.0.0.2");
            r.framePlace = r.frameServer->place([&r](const std::string& name, std::string& bytes) {
                // Les fichiers de la vue, et non ceux de la page du programme : ils ne vivent que dans sa fenêtre.
                if (name == "index.html" || name == "vue.json" || name == "filaire.js" || name.compare(0, 8, "filaire/") == 0) return false;
                for (std::size_t k = 0; k < r.assetCount; ++k) {
                    if (name != r.assets[k].path) continue;
                    bytes.assign(reinterpret_cast<const char*>(r.assets[k].data), r.assets[k].size);
                    return true;
                }
                return false;
            }, ".");
        }
        pages = r.frameServer.get();
        place = r.framePlace;
    } catch (const std::exception& e) {
        return failure(std::string("les pages des cadres web n'ont pas pu avoir leur adresse : ") + e.what());
    }
    const fl::frame::Page page = memberOf(members, "text") ? pages->text(place, textOf(members, "frame"), textOf(members, "text")) : pages->file(place, textOf(members, "path"));
    if (!page.error.empty()) return failure(page.error);
    return "{\"ok\":true,\"url\":" + quoted(page.url) + (page.stamp.empty() ? std::string() : ",\"stamp\":" + quoted(page.stamp)) + "}";
}

// D'où partir, et ce que ce système sait faire.
std::string startsOf(const fl::disk::Tools& disk)
{
    std::string places;
    for (const fl::disk::Place& p : disk.places()) places += (places.empty() ? "" : ",") + ("{\"id\":" + quoted(p.id) + ",\"path\":" + quoted(p.path) + "}");
    return "{\"ok\":true,\"places\":[" + places + "],\"sep\":" + quoted(std::string(1, disk.sep)) + ",\"here\":" + quoted(disk.here()) + ",\"box\":" + (disk.box ? "true" : "false") + "}";
}

// La boîte des fichiers du système. Elle s'ouvre dans un fil à elle, devant la fenêtre où l'utilisateur vient de cliquer ; la
// page attend ensuite, par ce numéro, qu'il l'ait refermée. « none » : la page a la sienne.
std::string browse(const fl::disk::Tools& disk, const std::vector<Member>& members)
{
    Registry& r = registry();
    const auto none = [](const std::string& why) { return "{\"ok\":false,\"none\":true,\"error\":" + quoted(why) + "}"; };
    if (const std::string* ticket = memberOf(members, "ticket")) {
        const std::uint64_t id = std::strtoull(ticket->c_str(), nullptr, 10);
        for (const Clock::time_point until = Clock::now() + std::chrono::milliseconds(kPollMs);;) {
            {
                const std::lock_guard<std::mutex> lock(r.mu);
                if (id == 0 || id != r.boxId) return failure("cette boîte n'est plus là");
                if (!r.boxOpen) {
                    if (r.picked == fl::disk::Picked::Missing) return none(r.pickedPath);
                    return "{\"ok\":true,\"done\":true" + (r.picked == fl::disk::Picked::Chosen ? ",\"path\":" + quoted(r.pickedPath) : std::string()) + "}";
                }
            }
            if (r.stopping || Clock::now() >= until) return "{\"ok\":true,\"done\":false}";
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
        }
    }
    if (!disk.box) return none("ce système n'a pas de boîte des fichiers à lui");
    fl::disk::Wish wish;
    wish.kind = textOf(members, "kind");
    wish.title = textOf(members, "title");
    wish.kinds = disk.kindsOf(textOf(members, "files"));
    wish.value = textOf(members, "value");
    std::uint64_t id = 0;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        if (r.boxOpen) return failure("une boîte est déjà ouverte : choisissez-y un fichier, ou refermez-la");
        r.boxOpen = true;
        id = ++r.boxId;
    }
    const auto closed = [](fl::disk::Picked picked, const std::string& text) {
        Registry& reg = registry();
        const std::lock_guard<std::mutex> lock(reg.mu);
        reg.boxOpen = false;
        reg.picked = picked;
        reg.pickedPath = text;
    };
    try {
        fl::ihm::launchDetached([wish, closed, pick = disk.pick] {
            std::string path;
            std::string why;
            const fl::disk::Picked picked = pick(wish, fl::ihm::frontWindow(), path, why);
            closed(picked, picked == fl::disk::Picked::Missing ? why : path);
        });
    } catch (const std::exception&) {
        closed(fl::disk::Picked::Missing, "le système refuse un fil de plus");
    }
    return "{\"ok\":true,\"ticket\":" + std::to_string(id) + "}";
}

// La page demande qu'une des vraies fenêtres qu'elle a ouvertes passe devant : un navigateur ne le lui accorde qu'après un clic.
std::string front(const std::string& body)
{
    std::vector<Member> members;
    const std::string* const raw = splitObject(body, members) ? memberOf(members, "title") : nullptr;
    std::string title;
    if (!raw || !stringOf(*raw, title)) return failure("la demande ne dit pas quelle fenêtre mettre devant");
    return fl::ihm::raiseWindow(title) ? "{\"ok\":true}" : failure("le programme ne peut pas la mettre devant");
}

// Des textes, en tableau JSON.
std::string quotedList(const std::vector<std::string>& texts)
{
    std::string out;
    for (const std::string& text : texts) out += (out.empty() ? "" : ",") + quoted(text);
    return "[" + out + "]";
}

// Une boîte de dialogue telle que la page la lit, son accolade fermante en moins (dialogText l'ajoute). Une popup dit en plus ce
// qu'elle règle, et rien de ce qui a sa valeur d'office.
std::string dialogJson(const Dialog& d, std::uint64_t id)
{
    std::string out = "{\"id\":" + std::to_string(id) + ",\"kind\":" + quoted(d.kind) + ",\"title\":" + quoted(d.title) + ",\"text\":" + quoted(d.text) +
                      ",\"buttons\":" + quotedList(d.buttons) + ",\"value\":" + quoted(d.value) + ",\"check\":" + quoted(d.check) + ",\"cancel\":" + (d.cancel ? "true" : "false");
    const Dialog plain;
    const auto word = [&](const char* name, const std::string& value) {
        if (!value.empty()) out += ",\"" + std::string(name) + "\":" + quoted(value);
    };
    const auto number = [&](const char* name, double value, double usual) {
        if (value != usual && std::isfinite(value)) out += ",\"" + std::string(name) + "\":" + numberText(value);
    };
    word("nature", d.nature);
    number("width", d.width, plain.width);
    if (d.picture.pixels && d.picture.width > 0 && d.picture.height > 0)
        out += ",\"picture\":{\"id\":" + quoted(popupPicture(id)) + ",\"w\":" + std::to_string(d.picture.width) + ",\"h\":" + std::to_string(d.picture.height) + "}";
    if (!d.items.empty()) out += ",\"items\":" + quotedList(d.items);
    if (std::find(d.on.begin(), d.on.end(), true) != d.on.end()) {
        std::string marks;
        for (const bool on : d.on) marks += on ? '1' : '0';
        word("on", marks);
    }
    number("pick", d.pick, plain.pick);
    number("need", d.need, plain.need);
    word("look", d.look);
    word("hint", d.hint);
    number("most", d.most, plain.most);
    number("low", d.low, plain.low);
    number("high", d.high, plain.high);
    number("step", d.step, plain.step);
    number("late", d.late, plain.late);
    return out;
}

// Arrête le serveur : plus de requête acceptée, celles qui sont servies finissent.
void shutServer(Registry& r)
{
    r.stopping = true;
    if (r.acceptor.joinable()) r.acceptor.join();
    const Clock::time_point drained = Clock::now() + std::chrono::milliseconds(1500);
    while (r.workers.load() > 0 && Clock::now() < drained) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    r.finished = true;
    if (r.workers.load() != 0) return;   // un fil encore là s'en sert peut-être : l'écoute se fermera avec le programme
    r.listener.reset();
    r.frameServer.reset();   // les pages des cadres web, de même
}

// La fenêtre se ferme, le diagramme tourne encore : la commande d'arrêt, s'il y en a une, passe à vrai — comme si
// l'utilisateur l'avait pressée : son événement part aussi —, les structures d'événements qui l'attendent reçoivent
// « fenêtre fermée » (après la 0.62), et le diagramme a dix secondes pour finir de lui-même. Rend faux s'il ne l'a pas fait :
// sans commande d'arrêt ni structure qui l'attende, ou passé ce délai.
bool endsByItself(Registry& r)
{
    bool pressed = false;
    if (!r.stop.empty()) {
        const std::lock_guard<std::mutex> lock(r.mu);
        for (Slot* slot : r.slots) {
            if (slot->id != r.stop || !slot->control) continue;
            std::string ignored;
            pressed = userAssign(*slot, "true", false, false, ignored);
        }
    }
    if (windowClosing()) pressed = true;
    if (!pressed) return false;
    const Clock::time_point until = Clock::now() + std::chrono::milliseconds(r.stopMs);
    while (!r.done && Clock::now() < until) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    return r.done;
}

// Le programme s'arrête là, sans attendre son diagramme.
[[noreturn]] void quitNow()
{
    std::fflush(stdout);
    std::fflush(stderr);
    std::_Exit(0);
}

// Le fil qui surveille la fenêtre pendant que le diagramme tourne. Quand elle se ferme, le programme finit (endsByItself), ou
// s'arrête là — comme le fait la fermeture de la face-avant d'un VI qui tourne. Le diagramme peut aussi l'avoir demandé
// (closeWindow) : la page se ferme alors d'elle-même ; au bout de trois secondes, son navigateur est arrêté ; au bout de cinq,
// la fenêtre est tenue pour fermée, comme à la fin d'un programme (closeIhm) : une page qu'on a ouverte à la main, dans un
// onglet de son navigateur, ne se laisse pas fermer.
void watchWindow()
{
    Registry& r = registry();
    bool forced = false;
    for (;;) {
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
        if (r.stopping) return;
        const long long waited = r.closingAt == 0 ? 0 : nowMs() - r.closingAt;
        if (!forced && waited > (r.fullscreen ? 1000 : 3000)) {
            forced = true;
            fl::ihm::closeWindow();
        }
        {
            const std::lock_guard<std::mutex> lock(r.mu);
            if (!windowClosed(r) && waited <= 5000) continue;
        }
        r.windowGone = true;
        ++r.version;   // ce qui attend un changement le voit
        if (r.done || endsByItself(r)) return;   // le diagramme a fini : closeIhm rend la main
        quitNow();
    }
}

// Un jeton que rien ne devine : 128 bits.
std::string randomToken()
{
    std::random_device device;
    int here = 0;
    std::seed_seq seed{static_cast<std::uint64_t>(device()), static_cast<std::uint64_t>(device()), static_cast<std::uint64_t>(device()),
                       static_cast<std::uint64_t>(std::chrono::system_clock::now().time_since_epoch().count()),
                       static_cast<std::uint64_t>(Clock::now().time_since_epoch().count()),
                       static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(&here)),
                       static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(&registry()))};
    std::mt19937_64 engine(seed);
    static const char kHex[] = "0123456789abcdef";
    std::string out;
    for (int k = 0; k < 2; ++k) {
        std::uint64_t v = engine();
        for (int i = 0; i < 16; ++i, v >>= 4) out += kHex[v & 15];
    }
    return out;
}

long long envMs(const char* name, long long fallback)
{
    const char* text = std::getenv(name);
    if (!text || !*text) return fallback;
    char* end = nullptr;
    const long long value = std::strtoll(text, &end, 10);
    return end && *end == '\0' && value >= 0 ? value : fallback;
}

void serve(std::unique_ptr<link::Stream> stream)
{
    Registry& r = registry();
    Request req;
    int status = 0;
    bool final = false;
    try {
        if (!readRequest(*stream, req, status)) {
            if (status > 0) respond(*stream, status, failure(status == 413 ? "la valeur est trop longue" : "la requête est mal formée"));
            return;
        }
        // Qui parle : cette machine, par l'adresse du serveur, et avec le jeton de l'exécution.
        const std::string host = lower(req.headers["host"]);
        const std::string own = ":" + std::to_string(r.port.load());
        if (host != "127.0.0.1" + own && host != "localhost" + own) {
            respond(*stream, 403, failure("hôte refusé"));
            return;
        }
        // L'IHM (0.61) : les fichiers de la page se donnent sans jeton, ce ne sont que des fichiers.
        const bool files = r.disk && (req.path == "/files" || req.path == "/places" || req.path == "/browse");
        const bool frames = r.frames && req.path == "/frame";
        const bool api = req.path == "/state" || req.path == "/set" || req.path == "/picture" || req.path == "/hello" || req.path == "/bye" || req.path == "/answer" || req.path == "/front" || files || frames;
        if (r.ihm && !api) {
            if (req.method == "GET") serveAsset(*stream, req.path);
            else respond(*stream, 405, failure("méthode non permise"));
            return;
        }
        if (r.token.empty() || req.query["t"] != r.token) {
            respond(*stream, 403, failure("jeton refusé"));
            return;
        }
        // La réponse à une boîte de dialogue : de la fenêtre d'une IHM, ou de l'éditeur pour un VI exécuté depuis sa face-avant.
        if ((r.ihm && (req.path == "/hello" || req.path == "/bye" || req.path == "/front")) || ((r.ihm || r.dialogs) && req.path == "/answer")) {
            if (req.method != "POST") {
                respond(*stream, 405, failure("méthode non permise"));
                return;
            }
            respond(*stream, 200, req.path == "/hello" ? hello(req.body) : req.path == "/bye" ? bye(req.body) : req.path == "/front" ? front(req.body) : answerTo(req.body));
            if (req.path == "/answer") ++r.version;   // la boîte se referme : la page qui attend l'état le voit
            return;
        }
        if (files || frames) {
            std::vector<Member> members;
            if (req.method != "POST") respond(*stream, 405, failure("méthode non permise"));
            else if (!splitObject(req.body, members)) respond(*stream, 200, failure("la demande n'est pas un objet JSON"));
            else if (frames) respond(*stream, 200, frameOf(r, members));
            else respond(*stream, 200, req.path == "/files" ? filesOf(*r.disk, members) : req.path == "/places" ? startsOf(*r.disk) : browse(*r.disk, members));
            return;
        }
        if (req.path == "/state") {
            if (req.method != "GET") {
                respond(*stream, 405, failure("méthode non permise"));
                return;
            }
            const std::string& text = req.query["since"];
            if (text.size() > 19 || text.find_first_not_of("0123456789") != std::string::npos) {
                respond(*stream, 400, failure("« since » n'est pas un nombre"));
                return;
            }
            const std::uint64_t since = text.empty() ? 0 : std::strtoull(text.c_str(), nullptr, 10);
            if (r.ihm) {
                // La page qui demande l'état est là, même si elle a dit au revoir un peu vite : à moins que cette
                // demande ne soit partie avant son au revoir (son rang le dit).
                const std::string& page = req.query["page"];
                const long long rank = rankOf(req.query["n"]);
                const std::lock_guard<std::mutex> lock(r.mu);
                heard(r, page.size() <= 64 ? page : std::string(), rank);
            }
            respond(*stream, 200, state(since, final));
            if (final) r.finalSeen = true;
        } else if (req.path == "/set") {
            if (req.method != "POST") {
                respond(*stream, 405, failure("méthode non permise"));
                return;
            }
            respond(*stream, 200, set(req.body));
        } else if (req.path == "/picture") {
            if (req.method != "GET") {
                respond(*stream, 405, failure("méthode non permise"));
                return;
            }
            Picture picture;
            if (!pictureOf(r, req.query["id"], picture)) {
                respond(*stream, 404, failure("cette variable ne porte pas d'image"));
                return;
            }
            const long long times = rankOf(req.query["k"]);
            picture = reduced(picture, times > 1 && times < 100000 ? static_cast<int>(times) : 1);
            respond(*stream, 200, pictureBytes(picture), "application/octet-stream");
        } else {
            respond(*stream, 404, failure("adresse inconnue"));
        }
    } catch (const std::exception&) {
        // Une liaison qui casse, la mémoire qui manque pour une requête : cette requête est perdue, le programme continue.
    }
}

void acceptLoop()
{
    Registry& r = registry();
    while (!r.stopping) {
        std::unique_ptr<link::Stream> stream;
        try {
            stream = r.listener->accept(100);
        } catch (const link::Failure&) {
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
            continue;
        }
        if (!stream) continue;
        if (r.workers.load() >= kMaxWorkers) {
            respond(*stream, 503, failure("trop de requêtes à la fois"));
            continue;
        }
        ++r.workers;
        // Le fil est détaché : finish attend que leur compte revienne à zéro. Il ne commence qu'une fois détaché
        // (launchDetached, ihm_transport.h) : sous Windows avec MinGW-w64, un fil détaché alors qu'il avait déjà fini pouvait
        // empêcher le suivant de démarrer, et sa requête restait sans réponse, la liaison ouverte.
        try {
            // La liaison est à qui sert la requête : dans un pointeur partagé, que la fonction lancée peut copier.
            const auto job = std::make_shared<std::unique_ptr<link::Stream>>(std::move(stream));
            fl::ihm::launchDetached([job] {
                serve(std::move(*job));
                --registry().workers;
            });
        } catch (const std::exception&) {
            --r.workers;   // le système refuse un fil de plus, ou la mémoire manque : la liaison se ferme
        }
    }
}

}  // namespace

// ------------------------------------------------------------------------------------------------------------------
// Ce que voit fl_panel.h
// ------------------------------------------------------------------------------------------------------------------

bool splitObject(const std::string& text, std::vector<Member>& members)
{
    members.clear();
    std::size_t i = 0;
    skipSpace(text, i);
    if (i >= text.size() || text[i] != '{') return false;
    ++i;
    skipSpace(text, i);
    if (i < text.size() && text[i] == '}') {
        ++i;
    } else {
        for (;;) {
            skipSpace(text, i);
            Member m;
            if (!readString(text, i, &m.name)) return false;
            skipSpace(text, i);
            if (i >= text.size() || text[i] != ':') return false;
            ++i;
            skipSpace(text, i);
            const std::size_t start = i;
            if (!skipValue(text, i, 1)) return false;
            m.value = text.substr(start, i - start);
            bool replaced = false;
            for (Member& known : members) {
                if (known.name != m.name) continue;
                known.value = m.value;
                replaced = true;
            }
            if (!replaced) members.push_back(std::move(m));
            skipSpace(text, i);
            if (i >= text.size()) return false;
            if (text[i] == '}') {
                ++i;
                break;
            }
            if (text[i] != ',') return false;
            ++i;
        }
    }
    skipSpace(text, i);
    return i == text.size();
}

std::uint64_t nextVersion()
{
    return ++registry().version;
}

double elapsed()
{
    return std::chrono::duration<double>(Clock::now() - registry().origin).count();
}

// Ce que l'exécution donne à un emplacement, sous le verrou des listes : sa trace s'il est tracé, et pour une commande sa
// valeur de départ.
static void applyInit(Registry& r, Slot& slot)
{
    if (const auto traced = r.traced.find(slot.id); traced != r.traced.end()) slot.trace(traced->second);
    if (!slot.control) return;
    const auto found = r.initial.find(slot.id);
    if (found == r.initial.end()) return;
    std::string error;
    if (!slot.assign(found->second, !slot.everyone && r.latched.count(slot.id) > 0, false, error))
        complain("la valeur donnée à « " + slot.name + " » ne convient pas (" + error + ") : elle garde sa valeur initiale.");
}

void add(Slot& slot)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    r.slots.push_back(&slot);
    r.gone.erase(slot.id);
    applyInit(r, slot);
}

void remove(Slot& slot)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    const auto at = std::find(r.slots.begin(), r.slots.end(), &slot);
    if (at == r.slots.end()) return;
    r.slots.erase(at);
    if (r.dir.empty() && !r.ihm) return;   // sans face-avant, personne ne la lira
    Gone last;
    slot.trail(0, ~std::uint64_t{0}, last.trail, last.before);   // toute sa trace : elle reste lisible jusqu'au dernier état
    last.drawn = slot.picture(last.picture);
    if (slot.snapshot(0, last.json, last.changed)) {
        last.changed = ++r.version;   // la page la relit une dernière fois : elle ne changera plus
        r.gone[slot.id] = std::move(last);
    }
}

bool open(int& argc, char** argv)
{
    Registry& r = registry();
    static const char kOption[] = "--filaire-face=";
    std::string dir;
    int kept = 1;
    for (int k = 1; k < argc; ++k) {
        if (argv[k] && std::strncmp(argv[k], kOption, sizeof kOption - 1) == 0) dir = argv[k] + sizeof kOption - 1;
        else argv[kept++] = argv[k];
    }
    if (kept < argc) argv[kept] = nullptr;
    argc = kept;
    if (dir.empty()) return false;
    std::ifstream in(dir + "/init.json", std::ios::binary);
    std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    std::vector<Member> members;
    if (!in || !splitObject(text, members)) {
        complain("le fichier « " + dir + "/init.json » ne se lit pas : le programme tourne sans face-avant.");
        return false;
    }
    std::string token;
    const std::string* t = memberOf(members, "token");
    if (!t || !stringOf(*t, token) || token.empty()) {
        complain("le fichier « " + dir + "/init.json » ne donne pas de jeton : le programme tourne sans face-avant.");
        return false;
    }
    const std::lock_guard<std::mutex> lock(r.mu);
    r.dir = dir;
    r.token = token;
    std::vector<Member> values;
    if (const std::string* v = memberOf(members, "values"); v && splitObject(*v, values))
        for (Member& m : values) r.initial[m.name] = std::move(m.value);
    std::vector<std::string> ids;
    if (const std::string* l = memberOf(members, "latched"); l && splitArray(*l, ids)) {
        std::string id;
        for (const std::string& raw : ids)
            if (stringOf(raw, id)) r.latched.insert(id);
    }
    // Les indicateurs à tracer : { identifiant : longueur de la trace }.
    std::vector<Member> traced;
    if (const std::string* tr = memberOf(members, "traced"); tr && splitObject(*tr, traced)) {
        for (const Member& m : traced) {
            const unsigned long long wanted = std::strtoull(m.value.c_str(), nullptr, 10);
            r.traced[m.name] = wanted == 0 ? kTrail : static_cast<std::size_t>((std::min)(wanted, static_cast<unsigned long long>(kTrailMax)));
        }
    }
    // Qui a lancé le VI sait montrer une boîte de dialogue (0.61) : l'éditeur, sur la face-avant.
    if (const std::string* shown = memberOf(members, "dialogs"); shown && *shown == "true") r.dialogs = true;
    r.origin = Clock::now();
    // Les emplacements déjà inscrits : une variable globale que la face-avant montre existe avant main, donc avant que ce
    // fichier soit lu. Elle reçoit ici ce que add() donne aux autres.
    for (Slot* slot : r.slots) applyInit(r, *slot);
    return true;
}

void start()
{
    Registry& r = registry();
    if (r.dir.empty() || r.started.exchange(true)) return;
    try {
        r.listener = link::listenTcp("127.0.0.1", 0);
    } catch (const link::Failure& e) {
        complain(std::string("le serveur local ne s'ouvre pas (") + e.what() + ") : le programme tourne sans elle.");
        return;
    }
    r.port = r.listener->port();
    r.acceptor = std::thread(acceptLoop);
    windowOpen();   // la face-avant de l'éditeur règle des commandes : ses gestes sont des événements (panel_events.h)
    // Le port : l'éditeur lit ce fichier pour savoir où joindre le programme.
    if (!writeWhole(r.dir + "/port", std::to_string(r.port.load()) + "\n"))
        complain("le fichier « " + r.dir + "/port » ne s'écrit pas : l'éditeur ne verra pas la face-avant.");
}

void finish(int code)
{
    Registry& r = registry();
    if (!r.listener || r.finished) return;
    r.code = code;
    r.done = true;
    ++r.version;
    // Les dernières valeurs, dans le dossier de l'exécution : un VI qui finit avant que la page ait demandé son état (la
    // plupart : un calcul) les lui laisse là, où l'éditeur les lit quand le programme ne répond plus. Les images d'abord : quand
    // final.json est là, elles y sont.
    leavePictures(r);
    writeWhole(r.dir + "/final.json", collect(0, true));
    // La page attend l'état, ou vient de le demander : on lui laisse le temps de lire le dernier. Sinon personne n'écoute.
    const Clock::time_point until = Clock::now() + std::chrono::milliseconds(2000);
    const auto listening = [&]() { return r.polling.load() > 0 || (r.lastPoll.load() != 0 && nowMs() - r.lastPoll.load() < 3000); };
    while (!r.finalSeen && listening() && Clock::now() < until) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    r.stopping = true;
    if (r.acceptor.joinable()) r.acceptor.join();
    const Clock::time_point drained = Clock::now() + std::chrono::milliseconds(1500);
    while (r.workers.load() > 0 && Clock::now() < drained) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    r.finished = true;
    if (r.workers.load() == 0) r.listener.reset();   // un fil encore là s'en sert peut-être : l'écoute se fermera avec le programme
    std::remove((r.dir + "/port").c_str());
}

int port()
{
    return registry().port.load();
}

// ------------------------------------------------------------------------------------------------------------------
// L'IHM d'un programme (0.61)
// ------------------------------------------------------------------------------------------------------------------

bool openIhm(const Ihm& ihm)
{
    Registry& r = registry();
    if (r.started.exchange(true)) return false;
    // Ce qu'une fenêtre d'application ajoute autour de sa page : ses bords et sa barre de titre. La page corrige ensuite
    // la taille au pixel près, là où le navigateur le lui permet.
    constexpr int kFrameWidth = 16;
    constexpr int kFrameHeight = 39;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        r.assets = ihm.assets;
        r.assetCount = ihm.assetCount;
        r.disk = ihm.disk;
        r.frames = ihm.frames;
        r.stop = ihm.stop;
        r.closeAtEnd = ihm.closeAtEnd;
        r.fullscreen = ihm.start == 2;
        r.token = randomToken();
        r.firstMs = envMs("FILAIRE_IHM_FIRST_MS", r.firstMs);
        r.graceMs = envMs("FILAIRE_IHM_GRACE_MS", r.graceMs);
        r.goneMs = envMs("FILAIRE_IHM_GONE_MS", r.goneMs);
        r.handoffMs = envMs("FILAIRE_IHM_HANDOFF_MS", r.handoffMs);
        r.stopMs = envMs("FILAIRE_IHM_STOP_MS", r.stopMs);
        r.lastTick = nowMs();
    }
    r.ihm = true;
    const std::string app = ihm.app.empty() ? std::string("Programme") : ihm.app;
    try {
        r.listener = link::listenTcp("127.0.0.1", 0);
    } catch (const link::Failure& e) {
        fl::ihm::alert(app, std::string("Le serveur local de la fenêtre ne s'ouvre pas (") + e.what() + ") : le programme ne peut pas montrer son IHM.");
        return false;
    }
    r.port = r.listener->port();
    r.acceptor = std::thread(acceptLoop);
    const std::string url = "http://127.0.0.1:" + std::to_string(r.port.load()) + "/?t=" + r.token;
    const char* wanted = std::getenv("FILAIRE_IHM_BROWSER");
    const std::string browser = wanted ? wanted : "";
    if (browser == "aucun" || browser == "none") {
        // Aucune fenêtre : l'adresse est dite, à qui veut montrer la page.
        std::fprintf(stderr, "IHM : %s\n", url.c_str());
        std::fflush(stderr);
    } else {
        fl::ihm::WindowSettings window;
        window.url = url;
        window.app = app;
        window.width = ihm.width > 0 && ihm.height > 0 ? ihm.width + kFrameWidth : 0;
        window.height = ihm.width > 0 && ihm.height > 0 ? ihm.height + kFrameHeight : 0;
        window.start = ihm.start == 2 ? fl::ihm::Start::Fullscreen : ihm.start == 1 ? fl::ihm::Start::Maximized : fl::ihm::Start::Sized;
        window.others = ihm.others;
        std::string why;
        if (!fl::ihm::openWindow(fl::ihm::findBrowser(), window, browserExited, why) && !fl::ihm::openDefault(url)) {
            fl::ihm::alert(app, "La fenêtre du programme ne s'ouvre pas : " + why + ". Installez Microsoft Edge ou Google Chrome, puis relancez le programme.");
            shutServer(r);
            return false;
        }
    }
    // La page : une minute pour se présenter.
    const Clock::time_point until = Clock::now() + std::chrono::milliseconds(r.firstMs);
    for (;;) {
        {
            const std::lock_guard<std::mutex> lock(r.mu);
            if (r.seen) break;
        }
        if (Clock::now() >= until) {
            fl::ihm::alert(app, "La fenêtre du programme s'est ouverte, mais sa page ne s'est pas présentée : le programme s'arrête.");
            fl::ihm::closeWindow();
            shutServer(r);
            return false;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        r.origin = Clock::now();   // l'instant zéro des traces : le départ du diagramme
    }
    windowOpen();   // la fenêtre est là : ses gestes sont des événements (panel_events.h)
    r.watcher = std::thread(watchWindow);
    return true;
}

int closeIhm(int code, const std::string& error)
{
    Registry& r = registry();
    if (!r.ihm || !r.listener || r.finished) return code;
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        r.error = error;
        r.endedAt = nowMs();
    }
    r.code = code;
    // Sur une erreur, la fenêtre reste : c'est là qu'on lit pourquoi le programme s'est arrêté.
    if (r.closeAtEnd && error.empty()) r.closing = true;
    r.done = true;
    ++r.version;
    const Clock::time_point start = Clock::now();
    bool forced = false;
    while (!r.windowGone) {
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
        if (!r.closing) continue;
        // La fenêtre devait se fermer d'elle-même. Elle ne l'a pas fait en trois secondes : le navigateur lancé est arrêté ;
        // en cinq : le programme finit quand même. En plein écran, une seconde suffit : le mode kiosque d'un navigateur
        // peut refuser à sa page de se fermer, et personne n'a de croix sous la main.
        const long long waited = std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - start).count();
        if (waited > (r.fullscreen ? 1000 : 3000) && !forced) {
            forced = true;
            fl::ihm::closeWindow();
        }
        if (waited > 5000) break;
    }
    shutServer(r);
    if (r.watcher.joinable()) r.watcher.join();
    return code;
}

bool asks()
{
    Registry& r = registry();
    return r.dialogs && r.port.load() != 0 && !r.finished;
}

bool ask(const Dialog& dialog, Answer& answer)
{
    Registry& r = registry();
    if (!asks()) return false;
    answer = Answer();
    const std::lock_guard<std::mutex> one(r.askMu);
    if (r.windowGone || r.done) return true;   // plus personne pour répondre
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        r.dialogJson = dialogJson(dialog, ++r.dialogId);
        r.dialogUntil = dialog.delay > 0 ? nowMs() + dialog.delay : 0;
        r.dialogItems = dialog.items.size();
        r.dialogPicture = dialog.picture;
        r.dialogOpen = true;
        r.answered = false;
    }
    ++r.version;
    for (;;) {
        {
            const std::lock_guard<std::mutex> lock(r.mu);
            // Au bout de son temps, la page referme la popup, et répond : elle seule sait ce qu'on y a coché ou écrit. Une page
            // qui ne le fait pas — sa fenêtre est réduite, le navigateur l'endort — ne retient pas le diagramme.
            const bool late = !r.answered && r.dialogUntil != 0 && nowMs() > r.dialogUntil + kLateMs;
            if (r.answered || r.windowGone || r.stopping || late) {
                if (r.answered) answer = r.answer;
                else if (late && !r.windowGone && !r.stopping && (dialog.kind == "popup" || dialog.late > 0)) answer.button = dialog.late;
                r.dialogOpen = false;
                r.dialogJson.clear();
                r.dialogPicture = Picture();
                break;
            }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    ++r.version;
    return true;
}

bool notify(const Notice& notice)
{
    Registry& r = registry();
    if (!asks()) return false;
    if (r.windowGone || r.done) return true;   // plus personne pour la lire
    {
        const std::lock_guard<std::mutex> lock(r.mu);
        Registry::Note note;
        note.id = ++r.noteId;
        note.json = "{\"id\":" + std::to_string(note.id) + ",\"nature\":" + quoted(notice.nature) + ",\"title\":" + quoted(notice.title) + ",\"text\":" + quoted(notice.text) +
                    ",\"corner\":" + quoted(notice.corner);
        note.lasts = (std::max)(0LL, notice.lasts);
        r.notes.push_back(std::move(note));
        if (r.notes.size() > kNotices) r.notes.erase(r.notes.begin());
    }
    ++r.version;
    return true;
}

// ------------------------------------------------------------------------------------------------------------------
// Les méthodes de l'IHM (format 52 des VI)
// ------------------------------------------------------------------------------------------------------------------

namespace {

// Donne un ordre, sous le verrou du registre.
void give(Registry& r, const std::string& id, const std::string& method, const std::string& args)
{
    Order order;
    order.id = id;
    order.method = method;
    order.args = args;
    order.version = ++r.version;
    r.orders.give(std::move(order));
}

}  // namespace

void order(const std::string& id, const std::string& method, const std::string& args)
{
    Registry& r = registry();
    if (!r.listener) return;   // sans fenêtre, personne ne le lira
    const std::lock_guard<std::mutex> lock(r.mu);
    give(r, id, method, args);
}

void resetValues(const std::vector<std::string>& ids)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    for (Slot* slot : r.slots)
        if (std::find(ids.begin(), ids.end(), slot->id) != ids.end()) slot->reset();
}

void clearTrails(const std::string& id, const std::vector<std::string>& traced)
{
    Registry& r = registry();
    const std::lock_guard<std::mutex> lock(r.mu);
    // Le rang de la prochaine écriture de chacune, et l'instant : la page oublie ce qui est d'avant, et repart de zéro.
    std::string ranks;
    for (const std::string& name : traced) {
        std::uint64_t next = 0;
        for (Slot* slot : r.slots)
            if (slot->id == name) next = slot->clearTrail();
        ranks += (ranks.empty() ? "" : ",") + quoted(name) + ":" + std::to_string(next);
    }
    if (r.listener) give(r, id, "clear", "\"trails\":{" + ranks + "},\"t\":" + numberText(elapsed()));
}

void raiseWindow()
{
    Registry& r = registry();
    if (r.ihm && !r.windowGone) fl::ihm::raiseWindow();
}

void closeWindow()
{
    Registry& r = registry();
    if (!r.listener || r.done || r.closing.exchange(true)) return;
    if (r.ihm) {
        r.closingAt = nowMs();
        ++r.version;   // la page le lit, et se ferme ; watchWindow fait le reste
        return;
    }
    // La face-avant d'un VI exécuté dans l'éditeur n'a pas de fenêtre à elle : le programme finit comme si elle se fermait.
    fl::ihm::launchDetached([] {
        Registry& reg = registry();
        if (endsByItself(reg)) return;
        reg.done = true;
        ++reg.version;
        writeWhole(reg.dir + "/final.json", collect(0, true));
        quitNow();
    });
}

}  // namespace fl::panel
