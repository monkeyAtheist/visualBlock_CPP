// frame_transport.cpp — les pages que montrent les cadres web d'une IHM (après la 0.62). Voir frame_transport.h.
//
// Un petit serveur HTTP, fait des liaisons (link_transport.h) : il ne sait que donner. Un fil accepte, un fil sert chaque
// connexion — une page demande d'un coup tous ses fichiers, et un navigateur ouvre des connexions d'avance, où rien ne vient.
// Aucun de ces fils n'est détaché : celui qui accepte rejoint ceux qui ont fini, et la fermeture attend les autres, qui
// regardent cinq fois par seconde s'il faut s'arrêter — deux secondes au plus quand un long fichier vient de partir.

#include "frame_transport.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <fstream>
#include <ios>
#include <list>
#include <map>
#include <mutex>
#include <random>
#include <sstream>
#include <system_error>
#include <thread>
#include <utility>
#include <vector>

#include "link_transport.h"

namespace fl::frame {

namespace {

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

constexpr std::size_t kMaxHead = 32 * 1024;     // la ligne de requête et les en-têtes
constexpr std::size_t kMaxWorkers = 64;         // les connexions servies à la fois
constexpr std::size_t kMaxTexts = 64;           // les textes gardés dans un lieu : un cadre redessiné prend un autre nom
constexpr std::size_t kPiece = 64 * 1024;       // un fichier se lit et part par morceaux
constexpr int kRequestMs = 10000;               // le temps laissé à une requête pour arriver
constexpr int kStillMs = 120000;                // sans que rien ne parte : celui qui lisait n'est plus là
constexpr int kSliceMs = 200;                   // d'une attente à l'autre, on regarde s'il faut s'arrêter

// ------------------------------------------------------------------------------------------------------------------
// Les textes
// ------------------------------------------------------------------------------------------------------------------

std::string lower(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

bool begins(const std::string& s, const std::string& with) { return s.compare(0, with.size(), with) == 0; }

std::string trimmed(const std::string& s)
{
    const char* const kBlank = " \t\r\n\f\v";
    const std::size_t a = s.find_first_not_of(kBlank);
    return a == std::string::npos ? std::string() : s.substr(a, s.find_last_not_of(kBlank) - a + 1);
}

bool isDigit(char c) { return c >= '0' && c <= '9'; }
bool isLetter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }

// Une machine sans « http:// » devant : « localhost:3000 », « 192.168.1.20/mesures ». Un nom de fichier n'a pas cette forme.
bool namesMachine(const std::string& text)
{
    std::size_t at = 0;
    if (begins(text, "localhost")) {
        at = 9;
    } else {
        for (int k = 0; k < 4; ++k) {
            const std::size_t from = at;
            while (at < text.size() && isDigit(text[at])) ++at;
            if (at == from || at - from > 3) return false;
            if (k < 3 && (at >= text.size() || text[at++] != '.')) return false;
        }
    }
    if (at < text.size() && text[at] == ':') {
        const std::size_t from = ++at;
        while (at < text.size() && isDigit(text[at])) ++at;
        if (at == from) return false;
    }
    return at == text.size() || text[at] == '/' || text[at] == '?' || text[at] == '#';
}

int hexDigit(char c) { return isDigit(c) ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; }

// Les octets que dit un morceau d'adresse : « été%20.html ».
std::string decoded(const std::string& s)
{
    std::string out;
    for (std::size_t k = 0; k < s.size(); ++k) {
        const int high = s[k] == '%' && k + 2 < s.size() ? hexDigit(s[k + 1]) : -1;
        const int low = high < 0 ? -1 : hexDigit(s[k + 2]);
        if (low < 0) {
            out += s[k];
            continue;
        }
        out += static_cast<char>(high * 16 + low);
        k += 2;
    }
    return out;
}

// Un chemin tel qu'une adresse le dit. kept : ce qui y reste tel quel, en plus des lettres et des chiffres.
std::string encoded(const std::string& s, const char* kept)
{
    static const char kHex[] = "0123456789ABCDEF";
    const std::string plain = kept;
    std::string out;
    for (const char c : s) {
        if (isLetter(c) || isDigit(c) || plain.find(c) != std::string::npos) {
            out += c;
            continue;
        }
        const unsigned char byte = static_cast<unsigned char>(c);
        out += '%';
        out += kHex[byte >> 4];
        out += kHex[byte & 15];
    }
    return out;
}
std::string pathOf(const std::string& s) { return encoded(s, "-._~/"); }
std::string tailOf(const std::string& s) { return encoded(s, "-._~/#?&=%+:;,@!$'()*"); }

// Une clé, un numéro que rien ne devine : 128 bits.
std::string randomKey()
{
    std::random_device device;
    const auto now = static_cast<std::uint64_t>(Clock::now().time_since_epoch().count());
    std::seed_seq seed{static_cast<std::uint64_t>(device()), static_cast<std::uint64_t>(device()), static_cast<std::uint64_t>(device()), static_cast<std::uint64_t>(device()),
                       static_cast<std::uint64_t>(std::chrono::system_clock::now().time_since_epoch().count()), now};
    std::mt19937_64 engine(seed);
    static const char kHex[] = "0123456789abcdef";
    std::string out;
    for (int k = 0; k < 2; ++k) {
        std::uint64_t v = engine();
        for (int i = 0; i < 16; ++i, v >>= 4) out += kHex[v & 15];
    }
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// Les requêtes
// ------------------------------------------------------------------------------------------------------------------

struct Request {
    std::string method;
    std::string path;                             // tel quel, sans ce qui suit « ? »
    std::map<std::string, std::string> query;
    std::map<std::string, std::string> headers;   // les noms en minuscules
};

// Les morceaux de « a=1&b=2 ».
std::map<std::string, std::string> queryOf(const std::string& text)
{
    std::map<std::string, std::string> out;
    for (std::size_t at = 0; at <= text.size();) {
        const std::size_t end = (std::min)(text.find('&', at), text.size());
        const std::string pair = text.substr(at, end - at);
        const std::size_t eq = pair.find('=');
        if (!pair.empty()) out[pair.substr(0, eq)] = eq == std::string::npos ? std::string() : decoded(pair.substr(eq + 1));
        at = end + 1;
    }
    return out;
}

// Ce que dit « Range: bytes=… » d'un fichier de cette taille : 0, rien, le fichier entier ; 1, ces octets ; −1, des octets qu'il
// n'a pas.
int rangeOf(const std::string& text, std::uint64_t size, std::uint64_t& from, std::uint64_t& count)
{
    if (!begins(text, "bytes=") || text.find(',') != std::string::npos) return 0;
    const std::string span = trimmed(text.substr(6));
    const std::size_t dash = span.find('-');
    if (dash == std::string::npos || span.size() > 40) return 0;
    const std::string first = trimmed(span.substr(0, dash));
    const std::string last = trimmed(span.substr(dash + 1));
    for (const std::string& s : {first, last})
        if (s.size() > 19 || s.find_first_not_of("0123456789") != std::string::npos) return 0;
    if (first.empty() && last.empty()) return 0;
    if (first.empty()) {   // les derniers : « -500 »
        const std::uint64_t wanted = std::strtoull(last.c_str(), nullptr, 10);
        if (wanted == 0 || size == 0) return -1;
        from = wanted >= size ? 0 : size - wanted;
        count = size - from;
        return 1;
    }
    const std::uint64_t at = std::strtoull(first.c_str(), nullptr, 10);
    if (at >= size) return -1;
    const std::uint64_t to = last.empty() ? size - 1 : (std::min)(static_cast<std::uint64_t>(std::strtoull(last.c_str(), nullptr, 10)), size - 1);
    if (to < at) return 0;
    from = at;
    count = to - at + 1;
    return 1;
}

// ------------------------------------------------------------------------------------------------------------------
// Le serveur
// ------------------------------------------------------------------------------------------------------------------

struct Text {
    std::string html;
    unsigned long long version = 0;
};

struct Place {
    Files files;
    fs::path folder;                      // un dossier du disque, en entier ; vide : aucun
    std::map<std::string, Text> texts;    // ce que chaque cadre montre, quand c'est un texte (sous mu_)
};

// Un fichier trouvé : ses octets s'il est de la vue ; sinon où il est, sur le disque.
struct Found {
    bool any = false;
    bool carried = false;                 // le programme l'emporte
    std::string bytes;
    fs::path path;
    std::uint64_t size = 0;
    std::string name;                     // son nom dans le lieu, sans « index.html » sous-entendu
};

// Le chemin relatif que dit une adresse ne monte pas au-dessus de son lieu, et ne nomme rien d'autre qu'un fichier.
bool staysInside(const std::string& name)
{
    if (name.empty() || name.find('\0') != std::string::npos) return false;
    for (std::size_t at = 0; at <= name.size();) {
        const std::size_t end = (std::min)(name.find('/', at), name.size());
        const std::string part = name.substr(at, end - at);
        if (part == "." || part == ".." || (part.empty() && end != name.size())) return false;
#if defined(_WIN32)
        // « C: », un flux de fichier, un autre séparateur ; et « x. », « x  », que Windows lit « x ».
        if (part.find_first_of(":\\") != std::string::npos || (!part.empty() && (part.back() == '.' || part.back() == ' '))) return false;
#endif
        at = end + 1;
    }
    return true;
}

// La taille et la date d'un fichier : ce qui change quand on l'écrit.
std::string stampOf(const fs::path& path)
{
    std::error_code ec;
    const std::uintmax_t size = fs::file_size(path, ec);
    if (ec) return std::string();
    const auto at = fs::last_write_time(path, ec);
    return std::to_string(size) + "-" + (ec ? std::string("0") : std::to_string(at.time_since_epoch().count()));
}

class FrameServer final : public Server {
public:
    explicit FrameServer(const std::string& address)
    {
        std::string host = address;
        try {
            listener_ = link::listenTcp(host, 0);
        } catch (const link::Failure&) {
            // Un système dont la boucle locale n'a que 127.0.0.1 (macOS) : les cadres n'ont plus leur processus à eux, mais
            // un autre port reste une autre adresse, et la page du programme leur reste fermée.
            host = "127.0.0.1";
            listener_ = link::listenTcp(host, 0);
        }
        host_ = host + ":" + std::to_string(listener_->port());
        acceptor_ = std::thread([this] { acceptAll(); });
    }

    ~FrameServer() override
    {
        stopping_ = true;
        if (acceptor_.joinable()) acceptor_.join();
        for (Worker& w : workers_) w.thread.join();
    }

    FrameServer(const FrameServer&) = delete;
    FrameServer& operator=(const FrameServer&) = delete;

    std::string place(const Files& files, const std::string& folder) override
    {
        const auto made = std::make_shared<Place>();
        made->files = files;
        if (!folder.empty()) made->folder = whole(fs::u8path(folder));
        const std::lock_guard<std::mutex> lock(mu_);
        std::string key = randomKey();
        places_[key] = made;
        return key;
    }

    void forget(const std::string& key) override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        places_.erase(key);
    }

    Page file(const std::string& key, const std::string& path) override
    {
        try {
            return seek(key, path);
        } catch (const std::exception&) {
            // Un chemin que le système ne lit pas : trop long, fait d'autre chose que de lettres.
            return {std::string(), std::string(), "« " + trimmed(path) + " » n'est pas le chemin d'une page."};
        }
    }

    Page text(const std::string& key, const std::string& frame, const std::string& html) override
    {
        const std::shared_ptr<Place> at = placeOf(key);
        if (!at) return {std::string(), std::string(), "Il n'y a pas de page à montrer."};
        std::string name;
        for (const char c : frame.substr(0, 64)) name += isLetter(c) || isDigit(c) || c == '-' || c == '_' ? c : '_';
        const std::lock_guard<std::mutex> lock(mu_);
        if (at->texts.count(name) == 0 && at->texts.size() >= kMaxTexts) {
            at->texts.erase((std::min_element)(at->texts.begin(), at->texts.end(), [](const auto& a, const auto& b) { return a.second.version < b.second.version; }));
        }
        Text& kept = at->texts[name];
        if (kept.version == 0 || kept.html != html) {
            kept.html = html;
            kept.version = ++version_;
        }
        return {"http://" + host_ + "/~" + key + "/?cadre=" + name + "&n=" + std::to_string(kept.version), std::string(), std::string()};
    }

private:
    struct Worker {
        std::thread thread;
        std::shared_ptr<std::atomic<bool>> done;
    };

    Page seek(const std::string& key, const std::string& path)
    {
        const std::shared_ptr<Place> at = placeOf(key);
        std::string wanted = trimmed(path);
        if (begins(lower(wanted), "file://")) {
            wanted = decoded(wanted.substr(7));
            // « file:///C:/notes/x.html » : le chemin commence après la barre ; « file://serveur/partage/x.html » : c'est le réseau.
            if (wanted.size() > 2 && wanted[0] == '/' && isLetter(wanted[1]) && wanted[2] == ':') wanted.erase(0, 1);
            else if (!wanted.empty() && wanted[0] != '/') wanted = "//" + wanted;
        }
        if (!at || wanted.empty()) return {std::string(), std::string(), "Il n'y a pas de page à montrer."};
        // Tel quel d'abord : un nom de fichier peut contenir « # ». Sinon, sans ce qui le suit : un endroit de la page, ce qu'on
        // lui demande.
        Page page = locate(key, *at, wanted, std::string());
        for (std::size_t cut = wanted.find_last_of("#?"); !page.error.empty() && cut != std::string::npos && cut > 0; cut = wanted.find_last_of("#?", cut - 1))
            page = locate(key, *at, trimmed(wanted.substr(0, cut)), wanted.substr(cut));
        return page;
    }

    std::shared_ptr<Place> placeOf(const std::string& key)
    {
        const std::lock_guard<std::mutex> lock(mu_);
        const auto found = places_.find(key);
        return found == places_.end() ? nullptr : found->second;
    }

    static fs::path whole(const fs::path& path)
    {
        std::error_code ec;
        fs::path p = fs::absolute(path, ec).lexically_normal();
        if (!p.has_filename() && p.has_relative_path()) p = p.parent_path();
        return p;
    }

    // Le lieu d'un dossier du disque, sans les fichiers de la vue : le même chaque fois qu'on le demande.
    std::string folderPlace(const fs::path& folder)
    {
        {
            const std::lock_guard<std::mutex> lock(mu_);
            for (const auto& known : places_)
                if (!known.second->files && known.second->folder == folder) return known.first;
        }
        return place(Files(), folder.u8string());
    }

    Page locate(const std::string& key, const Place& at, const std::string& wanted, const std::string& tail)
    {
        Page page;
        const auto url = [&](const std::string& root, const std::string& name) { return "http://" + host_ + "/~" + root + "/" + pathOf(name) + tailOf(tail); };
        // Un fichier de la vue : « aide/index.html », « aide\index.html », « ./aide ».
        std::string name = wanted;
        std::replace(name.begin(), name.end(), '\\', '/');
        while (begins(name, "./")) name.erase(0, 2);
        while (!name.empty() && name.back() == '/') name.pop_back();
        if (at.files && staysInside(name)) {
            std::string bytes;
            for (const std::string& candidate : {name, name + "/index.html"}) {
                if (!at.files(candidate, bytes)) continue;
                page.url = url(key, candidate);
                return page;
            }
        }
        // Un fichier du disque. Dans le dossier du lieu, la page peut nommer ce qui y est, au-dessus d'elle aussi ; ailleurs, ce
        // que contient son propre dossier.
        std::error_code ec;
        fs::path p = fs::u8path(wanted);
        if (p.is_relative()) p = at.folder / p;
        p = whole(p);
        if (fs::is_directory(p, ec)) p /= "index.html";
        if (!fs::is_regular_file(p, ec)) {
            const bool own = fs::u8path(wanted).is_relative();
            page.error = "« " + wanted + " » est introuvable" + (own ? (at.files ? " : ni dans la vue, ni dans " : " dans ") + at.folder.u8string() : std::string()) + ".";
            return page;
        }
        const fs::path inside = p.lexically_relative(at.folder);
        const bool under = !at.folder.empty() && !inside.empty() && *inside.begin() != "..";
        page.url = under ? url(folderPlace(at.folder), inside.generic_u8string()) : url(folderPlace(p.parent_path()), p.filename().u8string());
        page.stamp = stampOf(p);
        return page;
    }

    // Ce que ce lieu a sous ce nom.
    static Found find(const Place& at, const std::string& asked)
    {
        Found out;
        out.name = asked.empty() || asked.back() == '/' ? asked + "index.html" : asked;
        if (!staysInside(out.name)) return out;
        if (at.files && at.files(out.name, out.bytes)) {
            out.any = out.carried = true;
            out.size = out.bytes.size();
            return out;
        }
        if (at.folder.empty()) return out;
        std::error_code ec;
        out.path = at.folder / fs::u8path(out.name);
        out.any = fs::is_regular_file(out.path, ec);
        if (out.any) out.size = static_cast<std::uint64_t>(fs::file_size(out.path, ec));
        return out;
    }

    void acceptAll()
    {
        while (!stopping_) {
            for (auto w = workers_.begin(); w != workers_.end();) {
                if (!*w->done) {
                    ++w;
                    continue;
                }
                w->thread.join();
                w = workers_.erase(w);
            }
            std::shared_ptr<link::Stream> stream;
            try {
                stream = listener_->accept(kSliceMs);
            } catch (const link::Failure&) {
                std::this_thread::sleep_for(std::chrono::milliseconds(50));
                continue;
            }
            if (!stream) continue;
            try {
                if (workers_.size() >= kMaxWorkers) {
                    answer(*stream, 503, "text/plain; charset=utf-8", std::string(), "Trop de demandes à la fois.");
                    continue;
                }
                const auto done = std::make_shared<std::atomic<bool>>(false);
                workers_.push_back({std::thread([this, stream, done] {
                                        try {
                                            serve(*stream);
                                        } catch (const std::exception&) {
                                            // La page est partie avant la fin, ou la mémoire manque : cette demande est perdue.
                                        }
                                        *done = true;
                                    }),
                                    done});
            } catch (const std::exception&) {
                // Le système refuse un fil de plus : la connexion se ferme, le navigateur redemandera.
            }
        }
    }

    // Lit une requête, sans son corps : on n'en attend pas. Faux si elle est mal formée, ou n'est pas venue.
    bool read(link::Stream& stream, Request& req) const
    {
        const Clock::time_point until = Clock::now() + std::chrono::milliseconds(kRequestMs);
        std::string data;
        std::size_t end = std::string::npos;
        char buffer[4096];
        while ((end = data.find("\r\n\r\n")) == std::string::npos) {
            if (stopping_ || Clock::now() >= until || data.size() > kMaxHead) return false;
            bool closed = false;
            const std::size_t n = stream.receive(buffer, sizeof buffer, kSliceMs, closed);
            data.append(buffer, n);
            if (n == 0 && closed) return false;
        }
        std::istringstream head(data.substr(0, end));
        std::string line;
        std::getline(head, line);
        line = trimmed(line);
        const std::size_t a = line.find(' ');
        const std::size_t b = line.rfind(' ');
        if (a == std::string::npos || b == a || line.compare(b + 1, 5, "HTTP/") != 0) return false;
        req.method = line.substr(0, a);
        const std::string target = line.substr(a + 1, b - a - 1);
        const std::size_t mark = target.find('?');
        req.path = target.substr(0, mark);
        if (mark != std::string::npos) req.query = queryOf(target.substr(mark + 1));
        while (std::getline(head, line)) {
            const std::size_t colon = line.find(':');
            if (colon != std::string::npos) req.headers[lower(trimmed(line.substr(0, colon)))] = trimmed(line.substr(colon + 1));
        }
        return true;
    }

    // Confie tout cela à la connexion. Faux si l'autre bout ne prend plus rien depuis deux minutes, ou s'il faut s'arrêter ; lève
    // link::Failure s'il est parti. Une page qui montre un film cesse un moment de le lire : l'attente ne compte que ce qui stagne.
    bool give(link::Stream& stream, const char* data, std::size_t size) const
    {
        Clock::time_point last = Clock::now();
        for (std::size_t sent = 0; sent < size;) {
            const std::size_t n = stream.send(data + sent, size - sent, kSliceMs);
            sent += n;
            if (n > 0) last = Clock::now();
            else if (stopping_ || Clock::now() - last > std::chrono::milliseconds(kStillMs)) return false;
        }
        return true;
    }

    static std::string headOf(int status, const char* type, const std::string& more, std::uint64_t size)
    {
        const char* reason = status == 200 ? "OK" : status == 206 ? "Partial Content" : status == 302 ? "Found" : status == 403 ? "Forbidden" : status == 404 ? "Not Found"
                           : status == 405 ? "Method Not Allowed" : status == 416 ? "Range Not Satisfiable" : status == 400 ? "Bad Request" : "Service Unavailable";
        return "HTTP/1.1 " + std::to_string(status) + " " + reason + "\r\nContent-Type: " + type + "\r\nContent-Length: " + std::to_string(size) +
               "\r\nX-Content-Type-Options: nosniff\r\nCache-Control: no-store\r\n" + more + "Connection: close\r\n\r\n";
    }

    // Finit une réponse ; sent : tout ce qu'on en a envoyé. Une longue, il faut que le navigateur l'ait lue (link_transport.h).
    static void finish(link::Stream& stream, std::uint64_t sent)
    {
        stream.flush(1000);
        link::finishOnceRead(stream, static_cast<std::size_t>((std::min)(sent, static_cast<std::uint64_t>(SIZE_MAX))));
    }

    void answer(link::Stream& stream, int status, const char* type, const std::string& more, const std::string& body) const
    {
        const std::string whole = headOf(status, type, more, body.size()) + body;
        if (give(stream, whole.data(), whole.size())) finish(stream, whole.size());
    }

    void refuse(link::Stream& stream, int status, const std::string& why) const { answer(stream, status, "text/plain; charset=utf-8", std::string(), why); }

    // Donne un fichier, ou les octets qu'on en demande : un film se lit par morceaux, et se reprend n'importe où.
    void hand(link::Stream& stream, const Request& req, const Found& found) const
    {
        const char* type = typeOf(found.name);
        // Une page faite d'un texte n'a pas d'origine : le navigateur ne lui laisse lire que ce qu'on ouvre à toutes. Ce que le
        // programme emporte l'est, comme ce dont une page est faite — un style, un script, une police ; un autre fichier du
        // disque se montre — une image —, et ne se lit pas.
        const std::string kind = type;
        const bool part = begins(kind, "text/css") || begins(kind, "text/javascript") || begins(kind, "font/") || kind == "application/wasm";
        std::string more = "Accept-Ranges: bytes\r\n";
        if (found.carried || part) more += "Access-Control-Allow-Origin: *\r\n";
        std::uint64_t from = 0;
        std::uint64_t count = found.size;
        const auto asked = req.headers.find("range");
        const int span = asked == req.headers.end() ? 0 : rangeOf(asked->second, found.size, from, count);
        if (span < 0) {
            answer(stream, 416, "text/plain; charset=utf-8", "Content-Range: bytes */" + std::to_string(found.size) + "\r\n", "Ce fichier n'a pas ces octets.");
            return;
        }
        if (span > 0) more += "Content-Range: bytes " + std::to_string(from) + "-" + std::to_string(from + count - 1) + "/" + std::to_string(found.size) + "\r\n";
        std::ifstream in;
        if (!found.carried) {
            in.open(found.path, std::ios::binary);
            if (in && from > 0) in.seekg(static_cast<std::streamoff>(from));
            if (!in) {
                refuse(stream, 403, "Ce fichier ne se lit pas.");
                return;
            }
        }
        const std::string head = headOf(span > 0 ? 206 : 200, type, more, count);
        if (!give(stream, head.data(), head.size())) return;
        if (found.carried) {
            if (!give(stream, found.bytes.data() + from, static_cast<std::size_t>(count))) return;
        } else {
            std::vector<char> piece(kPiece);
            for (std::uint64_t left = count; left > 0;) {
                in.read(piece.data(), static_cast<std::streamsize>((std::min)(left, static_cast<std::uint64_t>(piece.size()))));
                const auto n = static_cast<std::uint64_t>(in.gcount());
                // Il a raccourci entre-temps : la connexion se ferme trop tôt, et le navigateur sait qu'il en manque.
                if (n == 0 || !give(stream, piece.data(), static_cast<std::size_t>(n))) return;
                left -= n;
            }
        }
        finish(stream, head.size() + count);
    }

    // La clé et le reste d'une adresse, « /~9f…/aide/index.html ». Faux si elle n'en a pas.
    static bool split(const std::string& path, std::string& key, std::string& rest)
    {
        if (!begins(path, "/~")) return false;
        const std::size_t slash = path.find('/', 2);
        if (slash == std::string::npos) return false;
        key = path.substr(2, slash - 2);
        rest = path.substr(slash + 1);
        return true;
    }

    void serve(link::Stream& stream)
    {
        Request req;
        if (!read(stream, req)) return;
        if (lower(req.headers["host"]) != host_) {
            refuse(stream, 403, "Hôte refusé.");
            return;
        }
        if (req.method != "GET") {
            refuse(stream, 405, "Un cadre web ne fait que lire ses fichiers : rien ne s'y envoie.");
            return;
        }
        std::string key;
        std::string rest;
        if (!split(req.path, key, rest)) {
            fromRoot(stream, req);
            return;
        }
        const std::shared_ptr<Place> at = placeOf(key);
        if (!at) {
            refuse(stream, 404, "Cette page n'est plus là.");
            return;
        }
        if (rest.empty() && req.query.count("cadre") > 0) {
            std::string html;
            {
                const std::lock_guard<std::mutex> lock(mu_);
                const auto text = at->texts.find(req.query["cadre"]);
                if (text != at->texts.end()) html = text->second.html;
            }
            answer(stream, 200, "text/html; charset=utf-8", std::string(), html);
            return;
        }
        const Found found = find(*at, decoded(rest));
        if (!found.any) refuse(stream, 404, "« " + decoded(rest) + " » est introuvable.");
        else hand(stream, req, found);
    }

    // « /assets/app.js » : la page est faite pour la racine d'un site. Ce qu'elle nomme ainsi se cherche à partir de son dossier,
    // puis de ceux qui le contiennent, jusqu'à celui de son lieu ; l'adresse où elle est, le navigateur la dit (Referer).
    void fromRoot(link::Stream& stream, const Request& req)
    {
        const auto said = req.headers.find("referer");
        const std::string own = "http://" + host_;
        std::string key;
        std::string page;
        if (said != req.headers.end() && begins(said->second, own + "/") && split(said->second.substr(own.size(), said->second.find_first_of("?#") - own.size()), key, page)) {
            if (const std::shared_ptr<Place> at = placeOf(key)) {
                const std::string name = decoded(req.path.substr(1));
                for (std::string dir = decoded(page);;) {
                    const std::size_t slash = dir.rfind('/');
                    dir.erase(slash == std::string::npos ? 0 : slash);
                    const std::string candidate = dir.empty() ? name : dir + "/" + name;
                    if (find(*at, candidate).any) {
                        answer(stream, 302, "text/plain; charset=utf-8", "Location: /~" + key + "/" + pathOf(candidate) + "\r\nAccess-Control-Allow-Origin: *\r\n", std::string());
                        return;
                    }
                    if (dir.empty()) break;
                }
            }
        }
        refuse(stream, 404, "« " + decoded(req.path) + " » est introuvable.");
    }

    std::unique_ptr<link::Listener> listener_;
    std::string host_;                                        // « 127.0.0.2:50123 »
    std::thread acceptor_;
    std::list<Worker> workers_;                               // au fil qui accepte, puis à la fermeture
    std::atomic<bool> stopping_{false};
    std::mutex mu_;                                           // les lieux et leurs textes
    std::map<std::string, std::shared_ptr<Place>> places_;
    unsigned long long version_ = 0;
};

}  // namespace

Kind kindOf(const std::string& text, std::string& what)
{
    what.clear();
    std::string said = trimmed(text);
    if (said.empty()) return Kind::Nothing;
    // Une balise, ou plusieurs lignes : ni un chemin, ni une adresse n'en ont.
    if (said.find('\n') != std::string::npos) return Kind::Html;
    for (std::size_t k = said.find('<'); k != std::string::npos && k + 1 < said.size(); k = said.find('<', k + 1))
        if (isLetter(said[k + 1]) || said[k + 1] == '!' || said[k + 1] == '/') return Kind::Html;
    // « Copier en tant que chemin », sous Windows, met des guillemets autour.
    if (said.size() >= 2 && said.front() == '"' && said.back() == '"') said = trimmed(said.substr(1, said.size() - 2));
    if (said.empty()) return Kind::Nothing;
    const std::string low = lower(said);
    const bool site = begins(low, "http://") || begins(low, "https://");
    what = site ? said : begins(low, "www.") ? "https://" + said : namesMachine(low) ? "http://" + said : said;
    return site || what.size() != said.size() ? Kind::Site : Kind::File;
}

bool wholePage(const std::string& html)
{
    const std::string low = lower(html);
    for (const char* mark : {"<!doctype", "<html", "<head", "<body"}) {
        const std::size_t size = std::string(mark).size();
        for (std::size_t at = low.find(mark); at != std::string::npos; at = low.find(mark, at + 1)) {
            const char next = at + size < low.size() ? low[at + size] : '>';
            if (next == '>' || next == '/' || next == ' ' || next == '\t' || next == '\r' || next == '\n') return true;   // « <header> » n'en est pas un
        }
    }
    return false;
}

std::string dressed(const std::string& html, const Look& look)
{
    if (wholePage(html)) return html;
    bool tagged = false;
    for (std::size_t k = html.find('<'); !tagged && k != std::string::npos && k + 1 < html.size(); k = html.find('<', k + 1)) tagged = isLetter(html[k + 1]) || html[k + 1] == '!' || html[k + 1] == '/';
    const auto clean = [](const std::string& said) {
        std::string out;
        for (const char c : said)
            if (c != '<' && c != '>' && c != '{' && c != '}' && c != ';') out += c;
        return out;
    };
    std::string body = html;
    if (!tagged) {
        // Un texte sans aucune balise garde ses lignes.
        body.clear();
        for (const char c : html) body += c == '&' ? std::string("&amp;") : c == '<' ? std::string("&lt;") : std::string(1, c);
    }
    return "<!DOCTYPE html>\n<html lang=\"fr\"><head><meta charset=\"utf-8\"><style>:root { color-scheme: " + clean(look.scheme) + "; } body { margin: 8px; color: " + clean(look.ink) +
           "; background: " + clean(look.fill) + "; font: " + clean(look.font) + ";" + (tagged ? "" : " white-space: pre-wrap;") + " }</style></head><body>" + body + "</body></html>\n";
}

const char* typeOf(const std::string& name)
{
    static const std::pair<const char*, const char*> kTypes[] = {
        {".html", "text/html; charset=utf-8"},       {".htm", "text/html; charset=utf-8"},  {".xhtml", "application/xhtml+xml; charset=utf-8"},
        {".css", "text/css; charset=utf-8"},         {".js", "text/javascript; charset=utf-8"}, {".mjs", "text/javascript; charset=utf-8"},
        {".json", "application/json; charset=utf-8"}, {".map", "application/json; charset=utf-8"}, {".webmanifest", "application/manifest+json"},
        {".txt", "text/plain; charset=utf-8"},       {".log", "text/plain; charset=utf-8"}, {".md", "text/plain; charset=utf-8"},
        {".csv", "text/csv; charset=utf-8"},         {".xml", "application/xml; charset=utf-8"}, {".pdf", "application/pdf"},
        {".svg", "image/svg+xml"},                   {".png", "image/png"},                 {".jpg", "image/jpeg"},
        {".jpeg", "image/jpeg"},                     {".gif", "image/gif"},                 {".webp", "image/webp"},
        {".avif", "image/avif"},                     {".ico", "image/x-icon"},              {".bmp", "image/bmp"},
        {".woff2", "font/woff2"},                    {".woff", "font/woff"},                {".ttf", "font/ttf"},
        {".otf", "font/otf"},                        {".mp3", "audio/mpeg"},                {".wav", "audio/wav"},
        {".ogg", "audio/ogg"},                       {".m4a", "audio/mp4"},                 {".flac", "audio/flac"},
        {".mp4", "video/mp4"},                       {".webm", "video/webm"},               {".wasm", "application/wasm"},
        {".glb", "model/gltf-binary"},               {".gltf", "model/gltf+json"},
    };
    const std::string low = lower(name);
    const std::size_t dot = low.rfind('.');
    if (dot != std::string::npos)
        for (const auto& t : kTypes)
            if (low.compare(dot, std::string::npos, t.first) == 0) return t.second;
    return "application/octet-stream";
}

std::unique_ptr<Server> open(const std::string& address) { return std::make_unique<FrameServer>(address); }

const Tools& tools()
{
    static const Tools kTools{&open, &kindOf, &dressed};
    return kTools;
}

}  // namespace fl::frame
