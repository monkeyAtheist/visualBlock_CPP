#include "server.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <atomic>
#include <exception>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <system_error>
#include <thread>

#include "analysis.h"
#include "app.h"
#include "codegen.h"
#include "http.h"
#include "process.h"
#include "resources.h"
#include "toolchain.h"
#include "workspace.h"

#if FL_WINDOWS
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <shellapi.h>
#ifdef _MSC_VER
#pragma comment(lib, "shell32.lib")
#endif
#endif

namespace fl {

namespace {

// Longueur maximale d'une saisie envoyée en une fois au programme en cours.
const std::size_t kMaxInputBytes = 64 * 1024;

// ---------------------------------------------------------------------------------------------
// Tâche de fond : compilation puis, éventuellement, exécution du programme
// ---------------------------------------------------------------------------------------------

std::string seconds(std::chrono::steady_clock::duration d)
{
    const double s = std::chrono::duration_cast<std::chrono::milliseconds>(d).count() / 1000.0;
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.2f", s);
    return replaceAll(buf, ".", ",") + " s";
}

// Retire de la fin de chunk une séquence UTF-8 incomplète et la renvoie (elle sera complétée par
// la lecture suivante) : la sortie est transmise à l'éditeur par morceaux, en JSON.
std::string takeIncompleteUtf8Tail(std::string& chunk)
{
    std::size_t i = chunk.size();
    int continuation = 0;
    while (i > 0 && continuation < 3 && (static_cast<unsigned char>(chunk[i - 1]) & 0xC0) == 0x80) {
        --i;
        ++continuation;
    }
    if (i == 0) return std::string();
    const unsigned char lead = static_cast<unsigned char>(chunk[i - 1]);
    int expected = 0;
    if ((lead & 0xE0) == 0xC0) expected = 1;
    else if ((lead & 0xF0) == 0xE0) expected = 2;
    else if ((lead & 0xF8) == 0xF0) expected = 3;
    if (expected == 0 || continuation >= expected) return std::string();
    const std::string tail = chunk.substr(i - 1);
    chunk.resize(i - 1);
    return tail;
}

// Pages de l'éditeur ouvertes. Quand l'outil s'arrête avec sa fenêtre, il le fait quand la dernière
// s'est fermée : une page se signale en arrivant (« hello »), toutes les 30 secondes et quand elle
// redevient visible, et dit au revoir en partant (« bye ») ; un rechargement dit au revoir puis bonjour,
// d'où un délai de grâce. Filets : une page muette depuis longtemps compte pour fermée (un navigateur
// tué ne dit pas au revoir) ; le navigateur lancé pour la fenêtre s'est arrêté et personne ne s'est
// signalé depuis ; aucune page n'est jamais venue. Les durées se règlent par l'environnement (tests).
class Presence {
public:
    using Clock = std::chrono::steady_clock;

    Presence()
        : grace_(envMillis("FILAIRE_PRESENCE_GRACE_MS", 5000)),
          expiry_(envMillis("FILAIRE_PRESENCE_EXPIRY_MS", 300000)),
          first_(envMillis("FILAIRE_PRESENCE_FIRST_MS", 120000)),
          gone_(envMillis("FILAIRE_PRESENCE_GONE_MS", 40000)),
          handoff_(envMillis("FILAIRE_PRESENCE_HANDOFF_MS", 5000)),
          start_(Clock::now()),
          lastTick_(start_)
    {
    }

    void hello(const std::string& id)
    {
        std::lock_guard<std::mutex> lock(mu_);
        pages_[id] = Clock::now();
        seen_ = true;
        lastHello_ = Clock::now();
    }

    void bye(const std::string& id)
    {
        std::lock_guard<std::mutex> lock(mu_);
        if (pages_.erase(id) && pages_.empty()) emptySince_ = Clock::now();
    }

    // Le navigateur lancé pour la fenêtre s'est arrêté au bout de lifetime ms. Tout de suite après son
    // lancement, ce n'est pas la fenêtre qui s'est fermée : un navigateur déjà ouvert sur le même profil
    // a reçu l'adresse, et le processus lancé s'est retiré.
    void browserExited(long long lifetime)
    {
        std::lock_guard<std::mutex> lock(mu_);
        if (lifetime < handoff_.count()) return;
        browserGone_ = true;
        browserGoneAt_ = Clock::now();
    }

    std::size_t pages()
    {
        std::lock_guard<std::mutex> lock(mu_);
        return pages_.size();
    }

    // Appelée régulièrement (quatre fois par seconde) : faut-il s'arrêter ?
    bool shouldQuit()
    {
        std::lock_guard<std::mutex> lock(mu_);
        const Clock::time_point now = Clock::now();
        // L'ordinateur sort de veille : le temps écoulé ne dit rien des pages, qui dormaient aussi.
        if (now - lastTick_ > std::chrono::seconds(5)) {
            for (auto& p : pages_) p.second = now;
            lastHello_ = now;
            emptySince_ = now;
            browserGoneAt_ = now;
        }
        lastTick_ = now;
        for (auto it = pages_.begin(); it != pages_.end();) {
            if (now - it->second > expiry_) {
                it = pages_.erase(it);
                if (pages_.empty()) emptySince_ = now;
            } else {
                ++it;
            }
        }
        if (!seen_) return now - start_ > first_;
        if (pages_.empty() && now - emptySince_ >= grace_) return true;
        return browserGone_ && lastHello_ <= browserGoneAt_ && now - browserGoneAt_ >= gone_;
    }

private:
    static std::chrono::milliseconds envMillis(const char* name, long long def)
    {
        const std::string v = getEnv(name);
        char* end = nullptr;
        const long long n = v.empty() ? def : std::strtoll(v.c_str(), &end, 10);
        return std::chrono::milliseconds(n > 0 ? n : def);
    }

    std::mutex mu_;
    std::map<std::string, Clock::time_point> pages_;
    const std::chrono::milliseconds grace_, expiry_, first_, gone_, handoff_;
    const Clock::time_point start_;
    Clock::time_point lastTick_;
    Clock::time_point lastHello_{};
    Clock::time_point emptySince_{};
    Clock::time_point browserGoneAt_{};
    bool seen_ = false;
    bool browserGone_ = false;
};

class JobRunner {
public:
    ~JobRunner()
    {
        stop();
        if (thread_.joinable()) thread_.join();
    }

    bool running()
    {
        std::lock_guard<std::mutex> lock(mu_);
        return running_;
    }

    int start(const PreparedBuild& build, const Toolchain& toolchain, bool run, const std::vector<std::string>& args,
              const std::string& runDir)
    {
        if (thread_.joinable()) thread_.join();   // la tâche précédente est terminée
        int id;
        {
            std::lock_guard<std::mutex> lock(mu_);
            entries_.clear();
            bytes_ = 0;
            truncated_ = false;
            running_ = true;
            cancelled_ = false;
            inputClosed_ = false;
            ok_ = false;
            exitCode_ = 0;
            phase_ = "compile";
            compiled_ = false;
            diagnostics_ = Json::array();
            id = ++id_;
        }
        thread_ = std::thread([this, build, toolchain, run, args, runDir] { work(build, toolchain, run, args, runDir); });
        return id;
    }

    void stop()
    {
        std::lock_guard<std::mutex> lock(mu_);
        if (!running_) return;
        cancelled_ = true;
        if (proc_) proc_->kill();
    }

    // Ce qui a été saisi dans la console de l'éditeur part vers l'entrée standard du programme en
    // cours, et s'inscrit dans la console à sa place, entre ce que le programme a écrit avant et ce
    // qu'il écrira après. eof : la saisie est terminée, le programme lira une fin de fichier.
    // Renvoie false si aucun programme n'attend de saisie.
    bool input(const std::string& text, bool eof)
    {
        std::shared_ptr<Process> proc;
        {
            std::lock_guard<std::mutex> lock(mu_);
            if (!running_ || phase_ != "run" || !proc_ || inputClosed_) return false;
            proc = proc_;
            if (eof) inputClosed_ = true;
        }
        // La saisie s'inscrit dans la console avant de partir : le programme peut y répondre en quelques
        // microsecondes, et sa réponse arriverait sinon avant la ligne à laquelle elle répond.
        // L'écriture se fait hors du verrou : elle peut attendre que le programme lise.
        if (!text.empty()) {
            add("in", text);
            if (!proc->write(text)) {
                add("info", "(saisie non transmise : le programme ne lit plus)");
                return false;
            }
        }
        if (eof) {
            proc->closeInput();
            add("info", "(fin de la saisie)");
        }
        return true;
    }

    Json poll(std::size_t since)
    {
        std::lock_guard<std::mutex> lock(mu_);
        Json entries = Json::array();
        for (std::size_t i = since; i < entries_.size(); ++i) {
            Json e = Json::object();
            e.set("k", entries_[i].first);
            e.set("t", entries_[i].second);
            entries.push(e);
        }
        Json j = Json::object();
        j.set("id", id_);
        j.set("running", running_);
        j.set("phase", phase_);
        j.set("input", running_ && phase_ == "run" && proc_ != nullptr && !inputClosed_);   // une saisie peut être envoyée
        j.set("ok", ok_);
        j.set("exitCode", exitCode_);
        // Une fois la compilation finie, réussie ou non : ce que le compilateur a signalé, rendu aux blocs.
        j.set("compiled", compiled_);
        if (compiled_) j.set("diagnostics", diagnostics_);
        j.set("entries", entries);
        j.set("next", static_cast<int>(entries_.size()));
        return j;
    }

private:
    void add(const std::string& kind, const std::string& text)
    {
        if (text.empty()) return;
        std::lock_guard<std::mutex> lock(mu_);
        if (kind == "out") {
            if (truncated_) return;
            if (bytes_ + text.size() > kMaxOutputBytes) {
                truncated_ = true;
                entries_.emplace_back("info", "(sortie trop longue : la suite n'est pas affichée)");
                return;
            }
            bytes_ += text.size();
        }
        entries_.emplace_back(kind, text);
    }

    void finish(bool ok, int exitCode)
    {
        std::lock_guard<std::mutex> lock(mu_);
        ok_ = ok;
        exitCode_ = exitCode;
        phase_ = "done";
        running_ = false;
    }

    bool cancelled()
    {
        std::lock_guard<std::mutex> lock(mu_);
        return cancelled_;
    }

    // Exécute une commande en relayant sa sortie, dont « capture » reçoit aussi le texte. Renvoie
    // false si elle n'a pas pu démarrer.
    bool runProcess(const Command& cmd, int& exitCode, std::string* capture = nullptr)
    {
        auto proc = std::make_shared<Process>();
        std::string err;
        if (!proc->start(cmd, err)) {
            add("err", "Erreur : " + err + ".");
            return false;
        }
        {
            std::lock_guard<std::mutex> lock(mu_);
            proc_ = proc;
            if (cancelled_) proc->kill();
        }
        std::string chunk, carry;
        while (proc->read(chunk)) {
            if (capture && capture->size() < kMaxOutputBytes) *capture += chunk;
            chunk = carry + chunk;
            carry = takeIncompleteUtf8Tail(chunk);
            add("out", chunk);
        }
        add("out", carry);
        exitCode = proc->wait();
        {
            std::lock_guard<std::mutex> lock(mu_);
            proc_.reset();
        }
        return true;
    }

    void work(const PreparedBuild& build, const Toolchain& toolchain, bool run, const std::vector<std::string>& args,
              const std::string& runDir)
    {
        const auto t0 = std::chrono::steady_clock::now();
        const Command compile = compileCommand(toolchain, build.request);
        add("info", "Compilation avec " + toolchain.name + "…");
        add("cmd", compile.display());
        int code = 0;
        std::string said;
        const bool compiled = runProcess(compile, code, &said);
        if (cancelled()) {
            add("err", "Compilation arrêtée.");
            finish(false, -1);
            return;
        }
        if (compiled) {
            Json list = Json::array();
            int placed = 0;   // erreurs rendues à un bloc du diagramme
            for (const Diagnostic& d : compileDiagnostics(build, said)) {
                list.push(d.toJson());
                placed += d.severity == "error" && !d.node.empty() ? 1 : 0;
            }
            if (placed > 0)
                add("info", placed == 1 ? "L'erreur du compilateur est signalée sur son bloc : voir l'onglet Erreurs."
                                        : "Les erreurs du compilateur sont signalées sur leurs blocs : voir l'onglet Erreurs.");
            std::lock_guard<std::mutex> lock(mu_);
            diagnostics_ = list;
            compiled_ = true;
        }
        if (!compiled) {
            finish(false, -1);
            return;
        }
        if (code != 0) {
            add("err", "Échec de la compilation (code " + std::to_string(code) + ").");
            add("info", toolchain.hint);
            finish(false, code);
            return;
        }
        add("ok", "Compilation réussie en " + seconds(std::chrono::steady_clock::now() - t0) + " : " + nativePath(build.executable));
        if (!run) {
            finish(true, 0);
            return;
        }

        {
            std::lock_guard<std::mutex> lock(mu_);
            phase_ = "run";
        }
        Command program;
        program.exe = nativePath(build.executable);
        program.args = args;
        program.cwd = runDir;
        program.input = Command::Input::Pipe;   // ce qui est saisi dans la console de l'éditeur
        add("info", "Exécution de " + fromPath(build.executable.filename()) + (args.empty() ? "" : " " + join(args, " ")) + "…");
        const auto t1 = std::chrono::steady_clock::now();
        const bool started = runProcess(program, code);
        if (cancelled()) {
            add("err", "Programme arrêté.");
            finish(false, -1);
            return;
        }
        if (!started) {
            finish(false, -1);
            return;
        }
        add(code == 0 ? "ok" : "err",
            "Programme terminé (code " + std::to_string(code) + ") en " + seconds(std::chrono::steady_clock::now() - t1) + ".");
        finish(code == 0, code);
    }

    static constexpr std::size_t kMaxOutputBytes = 2 * 1024 * 1024;

    std::mutex mu_;
    std::thread thread_;
    std::vector<std::pair<std::string, std::string>> entries_;   // (nature, texte)
    std::size_t bytes_ = 0;
    bool truncated_ = false;
    int id_ = 0;
    bool running_ = false;
    bool cancelled_ = false;
    bool ok_ = false;
    int exitCode_ = 0;
    std::string phase_ = "idle";
    bool compiled_ = false;      // la compilation de la tâche en cours est finie, réussie ou non
    Json diagnostics_ = Json::array();   // ce qu'elle a signalé, rendu aux blocs (voir compileDiagnostics)
    bool inputClosed_ = false;   // la saisie du programme en cours a été déclarée terminée
    std::shared_ptr<Process> proc_;
};

// ---------------------------------------------------------------------------------------------
// Application : routes de l'API et fichiers statiques
// ---------------------------------------------------------------------------------------------

struct ApiError {
    int status;
    std::string message;
};

[[noreturn]] void fail(int status, const std::string& message)
{
    throw ApiError{status, message};
}

const char* mimeType(const std::string& path)
{
    if (endsWith(path, ".html")) return "text/html; charset=utf-8";
    if (endsWith(path, ".css")) return "text/css; charset=utf-8";
    if (endsWith(path, ".js")) return "text/javascript; charset=utf-8";
    if (endsWith(path, ".json")) return "application/json; charset=utf-8";
    if (endsWith(path, ".svg")) return "image/svg+xml";
    if (endsWith(path, ".png")) return "image/png";
    if (endsWith(path, ".ico")) return "image/x-icon";
    return "application/octet-stream";
}

class App {
public:
    void setPresence(std::shared_ptr<Presence> p) { presence_ = std::move(p); }

    explicit App(fs::path root) : ws_(std::move(root)) {}

    bool init(std::string& err)
    {
        if (!ws_.ensureExists(err)) return false;
        toolchains_ = detectToolchains();

        // Jeton d'accès à l'API, différent à chaque lancement.
        std::random_device rd;
        std::mt19937_64 gen(static_cast<unsigned long long>(rd()) ^
                            static_cast<unsigned long long>(std::chrono::steady_clock::now().time_since_epoch().count()) ^
                            (static_cast<unsigned long long>(rd()) << 32));
        static const char hex[] = "0123456789abcdef";
        for (int i = 0; i < 32; ++i) token_.push_back(hex[gen() & 15]);
        return true;
    }

    void setPort(int port) { port_ = port; }
    const Workspace& workspace() const { return ws_; }
    const std::vector<Toolchain>& toolchains() const { return toolchains_; }

    void handle(const HttpRequest& req, HttpResponse& res)
    {
        // Seules les requêtes adressées explicitement à la boucle locale sont servies.
        const std::string host = req.header("host");
        const std::string suffix = ":" + std::to_string(port_);
        if (host != "127.0.0.1" + suffix && host != "localhost" + suffix) {
            error(res, 403, "hôte refusé");
            return;
        }
        try {
            if (startsWith(req.path, "/api/")) {
                if (req.header("x-filaire-token") != token_) fail(403, "jeton invalide : rechargez la page");
                api(req, res);
            } else {
                serveStatic(req, res);
            }
        } catch (const ApiError& e) {
            error(res, e.status, e.message);
        } catch (const JsonError& e) {
            error(res, 400, e.what());
        }
    }

private:
    static void error(HttpResponse& res, int status, const std::string& message)
    {
        res = HttpResponse();
        res.status = status;
        Json j = Json::object();
        j.set("error", message);
        res.body = j.dump();
    }

    void serveStatic(const HttpRequest& req, HttpResponse& res)
    {
        if (req.method != "GET") fail(405, "méthode non autorisée");
        const std::string path = req.path == "/" ? "/index.html" : req.path;
        std::string data;
        if (path.find("..") != std::string::npos || !loadResource("web" + path, data)) fail(404, "introuvable : " + path);
        if (path == "/index.html") data = replaceAll(data, "__FILAIRE_TOKEN__", token_);
        res.contentType = mimeType(path);
        res.body = data;
    }

    // Charge un projet et remplace certains VI par leur version en cours d'édition (non enregistrée).
    void loadWithOverrides(const std::string& name, const Json& overrides, Project& project)
    {
        std::string err;
        if (!ws_.load(name, project, err)) fail(404, err);
        for (const Json::Member& m : overrides.members()) {
            Vi vi;
            std::string viErr;
            if (!isValidName(m.first) || !Vi::fromJson(m.second, vi, viErr)) continue;
            vi.name = m.first;
            project.vis[m.first] = vi;
        }
    }

    // Chemin saisi ou choisi par l'utilisateur : absolu, sans guillemets autour ni séparateur final.
    // Renvoie un chemin vide s'il n'est pas absolu.
    static fs::path parseDir(std::string text)
    {
        text = trim(text);
        if (text.size() >= 2 && text.front() == '"' && text.back() == '"') text = trim(text.substr(1, text.size() - 2));
        fs::path dir = toPath(text);
        if (text.empty() || !dir.is_absolute()) return fs::path();
        dir = dir.lexically_normal();
        if (!dir.has_filename() && dir.has_parent_path() && dir.parent_path() != dir) dir = dir.parent_path();
        return dir;
    }

    fs::path cleanDir(const std::string& text)
    {
        const fs::path dir = parseDir(text);
        if (dir.empty()) fail(400, "Indiquez le chemin complet du dossier.");
        return dir;
    }

    // Un dossier a l'air d'un workspace s'il en porte les réglages, ou si l'un de ses premiers
    // sous-dossiers est un projet (un workspace dont on n'a jamais rien réglé n'a pas de fichier).
    static bool looksLikeWorkspace(const fs::path& dir)
    {
        std::error_code ec;
        if (fs::is_regular_file(dir / kWorkspaceFile, ec)) return true;
        int seen = 0;
        for (auto it = fs::directory_iterator(dir, fs::directory_options::skip_permission_denied, ec);
             !ec && it != fs::directory_iterator() && seen < 50; it.increment(ec), ++seen) {
            std::error_code e2;
            if (it->is_directory(e2) && fs::is_regular_file(it->path() / kProjectFile, e2)) return true;
        }
        return false;
    }

    // Contenu d'un dossier, pour choisir un workspace ou un projet à importer : ses sous-dossiers,
    // et ce qui permet de reconnaître un projet (il contient project.json) ou un workspace.
    // Un chemin saisi à la main peut ne mener nulle part : ce n'est pas une anomalie, et la réponse
    // le dit ({ ok: false, error }) sans code d'erreur HTTP.
    Json listFolder(const std::string& wanted)
    {
        std::error_code ec;
        const fs::path dir = wanted.empty() ? ws_.root().parent_path() : parseDir(wanted);
        Json j = Json::object();
        if (dir.empty() || !fs::is_directory(dir, ec)) {
            j.set("ok", false);
            j.set("error", dir.empty() ? std::string("Indiquez le chemin complet du dossier.") : "Dossier introuvable : " + nativePath(dir));
            return j;
        }
        j.set("ok", true);
        j.set("path", nativePath(dir));
        const fs::path parent = dir.parent_path();
        j.set("parent", parent.empty() || parent == dir ? std::string() : nativePath(parent));
        j.set("isProject", fs::is_regular_file(dir / kProjectFile, ec));
        j.set("isWorkspace", fs::equivalent(dir, ws_.root(), ec));

        struct Found {
            std::string name;
            bool project;     // contient project.json
            bool workspace;   // contient les réglages d'un workspace
        };
        std::vector<Found> found;
        bool truncated = false;
        for (auto it = fs::directory_iterator(dir, fs::directory_options::skip_permission_denied, ec);
             !ec && it != fs::directory_iterator(); it.increment(ec)) {
            std::error_code e2;
            if (!it->is_directory(e2)) continue;
            std::string name;
            try {
                name = fromPath(it->path().filename());
            } catch (const std::exception&) {
                continue;   // nom qui ne s'écrit pas en UTF-8
            }
            if (name.empty() || name[0] == '.' || name[0] == '$') continue;   // dossiers cachés et du système
            if (found.size() >= 1000) {
                truncated = true;
                break;
            }
            const bool project = fs::is_regular_file(it->path() / kProjectFile, e2);
            found.push_back({name, project, !project && looksLikeWorkspace(it->path())});
        }
        std::sort(found.begin(), found.end(), [](const Found& a, const Found& b) {
            const std::string la = toLowerAscii(a.name);
            const std::string lb = toLowerAscii(b.name);
            return la != lb ? la < lb : a.name < b.name;
        });
        Json dirs = Json::array();
        int projects = 0;
        for (const Found& f : found) {
            Json d = Json::object();
            d.set("name", f.name);
            d.set("project", f.project);
            d.set("workspace", f.workspace);
            dirs.push(d);
            if (f.project) ++projects;
        }
        j.set("dirs", dirs);
        j.set("projects", projects);
        j.set("truncated", truncated);

        // D'où repartir : les lecteurs sous Windows, la racine ailleurs ; et le dossier personnel.
        Json roots = Json::array();
        for (const std::string& r : fileRoots()) roots.push(Json(r));
        j.set("roots", roots);
        j.set("home", homeDir());
        return j;
    }

    Json stateJson()
    {
        Json j = Json::object();
        j.set("version", kVersion);
        j.set("workspace", nativePath(ws_.root()));
        j.set("active", ws_.activeProject());
        Json recent = Json::array();
        for (const std::string& p : recentWorkspaces(ws_.root())) recent.push(Json(p));
        j.set("recentWorkspaces", recent);
        j.set("platform", platformName());
        // L'outil s'arrête quand la dernière page se ferme : l'aide le dit.
        j.set("quitWithWindow", presence_ != nullptr);
        Json tcs = Json::array();
        for (const Toolchain& t : toolchains_) tcs.push(t.toJson());
        j.set("toolchains", tcs);
        j.set("settings", ws_.settings());

        Json projects = Json::array();
        for (const std::string& name : ws_.projectNames()) {
            Json pj = Json::object();
            pj.set("name", name);
            Project p;
            std::string err;
            if (ws_.load(name, p, err)) {
                pj.set("main", p.mainVi);
                pj.set("standard", p.standard);   // norme du C++ (0.28)
                Json globals = Json::array();
                for (const Variable& g : p.globals) {
                    Json gj = g.toJson();
                    gj.remove("scope");
                    globals.push(gj);
                }
                pj.set("globals", globals);
                Json macros = Json::array();   // macros du projet (0.25)
                for (const Macro& m : p.macros) macros.push(m.toJson());
                pj.set("macros", macros);
                Json vis = Json::array();
                // Qui appelle qui : l'éditeur en tire l'arborescence des sous-VI.
                Json calls = Json::object();
                for (const auto& kv : p.vis) {
                    vis.push(kv.first);
                    std::set<std::string> callees;
                    forEachNode(kv.second.diagram, [&](const Node& n) {
                        if (n.type == kNodeSubVi) callees.insert(n.props["vi"].asString());
                    });
                    if (callees.empty()) continue;
                    Json list = Json::array();
                    for (const std::string& c : callees) list.push(Json(c));
                    calls.set(kv.first, list);
                }
                pj.set("vis", vis);
                pj.set("calls", calls);
            } else {
                pj.set("error", err);
                pj.set("vis", Json::array());
            }
            projects.push(pj);
        }
        j.set("projects", projects);
        return j;
    }

    const Toolchain& pickToolchain(const std::string& wanted)
    {
        if (toolchains_.empty()) toolchains_ = detectToolchains();
        if (toolchains_.empty())
            fail(400, "Aucun compilateur C++ trouvé. Installez MinGW-w64 (g++), LLVM (clang++) ou Visual Studio, "
                      "ajoutez-le au PATH puis relancez l'outil.");
        std::string id = wanted;
        if (id.empty()) id = ws_.settings()["toolchain"].asString();
        for (const Toolchain& t : toolchains_)
            if (t.id == id) return t;
        return toolchains_.front();
    }

    void api(const HttpRequest& req, HttpResponse& res)
    {
        const std::string& path = req.path;
        const bool get = req.method == "GET";
        const bool post = req.method == "POST";
        if (!get && !post) fail(405, "méthode non autorisée");

        // Suivi de la tâche de fond : sans le verrou global, pour rester réactif pendant un build.
        if (get && path == "/api/job") {
            const long long since = std::atoll(req.param("since").c_str());
            res.body = job_.poll(since < 0 ? 0 : static_cast<std::size_t>(since)).dump();
            return;
        }
        if (post && path == "/api/job/stop") {
            job_.stop();
            res.body = "{\"ok\":true}";
            return;
        }
        // Saisie destinée au programme en cours : elle part telle quelle vers son entrée standard.
        if (post && path == "/api/job/input") {
            const Json body = Json::parse(req.body.empty() ? "{}" : req.body);
            const std::string text = body["text"].asString();
            const bool eof = body["eof"].asBool(false);
            if (text.size() > kMaxInputBytes) fail(400, "Saisie trop longue.");
            if (text.empty() && !eof) fail(400, "Rien à envoyer.");
            if (!job_.input(text, eof)) fail(409, "Aucun programme en cours n'attend de saisie.");
            res.body = "{\"ok\":true}";
            return;
        }

        const Json body = post ? Json::parse(req.body.empty() ? "{}" : req.body) : Json::object();
        std::lock_guard<std::mutex> lock(mu_);
        std::string err;
        Json out = Json::object();
        out.set("ok", true);

        if (get && path == "/api/state") {
            out = stateJson();
        } else if (post && path == "/api/presence") {
            if (presence_) {
                const std::string id = body["id"].asString();
                if (body["event"].asString() == "bye") presence_->bye(id);
                else presence_->hello(id);
            }
        } else if (get && path == "/api/presence") {
            out.set("watching", presence_ != nullptr);
            out.set("pages", static_cast<int>(presence_ ? presence_->pages() : 0));
        } else if (get && path == "/api/blocks") {
            Project p;
            if (!ws_.load(req.param("project"), p, err)) fail(404, err);
            out = p.blocks.toJson();
            // Les noms qu'une broche de nœud de code ne peut pas porter : l'éditeur les refuse dès la saisie.
            Json reserved = Json::array();
            for (const std::string& word : cppReservedWords()) reserved.push(Json(word));
            out.set("reserved", reserved);
        } else if (get && path == "/api/vi") {
            std::string text;
            if (!ws_.readVi(req.param("project"), req.param("vi"), text, err)) fail(404, err);
            res.body = text;
            return;
        } else if (post && path == "/api/vi/save") {
            if (!ws_.saveVi(body["project"].asString(), body["vi"].asString(), body["data"], err)) fail(400, err);
        } else if (post && path == "/api/vi/create") {
            if (!ws_.createVi(body["project"].asString(), body["vi"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/vi/delete") {
            if (!ws_.deleteVi(body["project"].asString(), body["vi"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/vi/duplicate") {
            if (!ws_.duplicateVi(body["project"].asString(), body["vi"].asString(), body["newName"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/vi/rename") {
            if (!ws_.renameVi(body["project"].asString(), body["vi"].asString(), body["newName"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/project/create") {
            // Un projet qui arrive dans le workspace devient le projet actif : c'est lui que l'on va essayer.
            const std::string name = body["name"].asString();
            if (!ws_.createProject(name, err) || !ws_.setActiveProject(name, err)) fail(400, err);
        } else if (post && path == "/api/project/example") {
            const std::string example = body["example"].asString();
            const std::string name = body.has("name") ? body["name"].asString() : example;
            if (!ws_.addExample(example, name, err) || !ws_.setActiveProject(name, err)) fail(400, err);
        } else if (post && path == "/api/project/import") {
            const fs::path source = cleanDir(body["path"].asString());
            const std::string name = body.has("name") ? body["name"].asString() : fromPath(source.filename());
            if (!ws_.importProject(source, name, err) || !ws_.setActiveProject(name, err)) fail(400, err);
            out.set("name", name);
        } else if (post && path == "/api/project/duplicate") {
            const std::string name = body["newName"].asString();
            if (!ws_.duplicateProject(body["project"].asString(), name, err) || !ws_.setActiveProject(name, err)) fail(400, err);
        } else if (post && path == "/api/project/rename") {
            if (job_.running()) fail(409, "Arrêtez d'abord la compilation ou le programme en cours.");
            if (!ws_.renameProject(body["project"].asString(), body["newName"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/project/delete") {
            if (job_.running()) fail(409, "Arrêtez d'abord la compilation ou le programme en cours.");
            if (!ws_.deleteProject(body["project"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/project/active") {
            if (!ws_.setActiveProject(body["project"].asString(), err)) fail(400, err);
        } else if (get && path == "/api/examples") {
            out.set("examples", exampleList());
        } else if (get && path == "/api/fs/list") {
            out = listFolder(req.param("path"));
        } else if (post && path == "/api/reveal") {
            // Montre dans l'explorateur de fichiers le workspace, un de ses projets ou sa corbeille.
            const std::string what = body["what"].asString();
            fs::path dir = ws_.root();
            if (what == "project") {
                const std::string name = body["project"].asString();
                if (!ws_.hasProject(name)) fail(404, "Projet introuvable : « " + name + " ».");
                dir = ws_.projectDir(name);
            } else if (what == "trash") {
                dir = ws_.trashDir();
                std::error_code ec;
                fs::create_directories(dir, ec);   // vide, elle s'ouvre quand même
            } else if (!what.empty() && what != "workspace") {
                fail(400, "dossier inconnu : " + what);
            }
            if (!openFolder(nativePath(dir), err)) fail(500, err);
            out.set("path", nativePath(dir));
        } else if (post && path == "/api/workspace/open") {
            // Change de workspace : un dossier existant, ou un nouveau (create) qui commence vide.
            if (job_.running()) fail(409, "Arrêtez d'abord la compilation ou le programme en cours.");
            const fs::path dir = cleanDir(body["path"].asString());
            const bool create = body["create"].asBool(false);
            std::error_code ec;
            if (create) {
                if (fs::exists(dir, ec) && !(fs::is_directory(dir, ec) && fs::is_empty(dir, ec)))
                    fail(400, "Ce dossier existe déjà et n'est pas vide : ouvrez-le comme workspace, ou choisissez un autre nom.");
            } else if (!fs::is_directory(dir, ec)) {
                fail(404, "Dossier introuvable : " + nativePath(dir));
            }
            if (fs::is_regular_file(dir / kProjectFile, ec))
                fail(400, "Ce dossier est celui d'un projet. Le workspace est le dossier qui contient les projets : " + nativePath(dir.parent_path()));
            Workspace next(dir);
            if (!next.ensureExists(err, false)) fail(400, "I" + err.substr(1) + ".");
            const fs::path previous = ws_.root();
            ws_ = next;
            rememberWorkspace(ws_.root(), previous);
            // L'inscription de l'application suit le workspace : un lancement sur l'ancien n'aboutit plus ici.
            if (presence_) {
                unregisterInstance(previous);
                registerInstance(ws_.root(), port_);
            }
            out = stateJson();
        } else if (post && path == "/api/project/main") {
            if (!ws_.setMainVi(body["project"].asString(), body["vi"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/project/globals") {
            if (!ws_.setGlobals(body["project"].asString(), body["globals"], err)) fail(400, err);
        } else if (post && path == "/api/project/macros") {
            if (!ws_.setMacros(body["project"].asString(), body["macros"], err)) fail(400, err);
        } else if (post && path == "/api/project/standard") {
            if (!ws_.setStandard(body["project"].asString(), body["standard"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/settings") {
            Json s = ws_.settings();
            if (body.has("toolchain")) s.set("toolchain", body["toolchain"].asString());
            if (body.has("debug")) s.set("debug", body["debug"].asBool());
            if (body.has("gates")) s.set("gates", body["gates"].asBool());   // blocs booléens en portes logiques (0.23)
            if (!ws_.saveSettings(s, err)) fail(400, err);
            out.set("settings", s);
        } else if (post && path == "/api/toolchains/refresh") {
            toolchains_ = detectToolchains();
            Json tcs = Json::array();
            for (const Toolchain& t : toolchains_) tcs.push(t.toJson());
            out.set("toolchains", tcs);
        } else if (post && path == "/api/check") {
            Project p;
            loadWithOverrides(body["project"].asString(), body["overrides"], p);
            out = analyzeProject(p).toJson();
        } else if (post && path == "/api/codegen") {
            // Aperçu du code d'un VI, sans rien écrire sur disque.
            Project p;
            loadWithOverrides(body["project"].asString(), body["overrides"], p);
            const std::string vi = body["vi"].asString();
            const ProjectAnalysis analysis = analyzeProject(p);
            if (body["macros"].asBool(false)) {
                // fl_macros.h, pour la page des macros (0.25).
                Json files = Json::array();
                const GeneratedFile f = generateMacros(p);
                Json fj = Json::object();
                fj.set("name", f.name);
                fj.set("content", f.content);
                files.push(fj);
                out.set("files", files);
                res.body = out.dump();
                return;
            }
            if (body["globals"].asBool(false)) {
                // Les deux fichiers des variables globales, pour la page qui les déclare.
                Json files = Json::array();
                for (const GeneratedFile& f : generateGlobals(p, analysis)) {
                    Json fj = Json::object();
                    fj.set("name", f.name);
                    fj.set("content", f.content);
                    files.push(fj);
                }
                out.set("files", files);
                res.body = out.dump();
                return;
            }
            const auto it = analysis.vis.find(vi);
            if (it == analysis.vis.end()) fail(404, "VI introuvable : « " + vi + " ».");
            Json files = Json::array();
            if (it->second.ok) {
                // values (0.20) : l'expression C++ de chaque valeur, pour la fiche d'un fil.
                std::map<std::string, std::string> values;
                const bool wantValues = body["values"].asBool(false);
                std::vector<GeneratedFile> generated = generateVi(p, analysis, vi, wantValues ? &values : nullptr);
                if (vi == p.mainVi) generated.push_back(generateMain(p, analysis, vi));
                for (const GeneratedFile& f : generated) {
                    Json fj = Json::object();
                    fj.set("name", f.name);
                    fj.set("content", f.content);
                    if (!f.vi.empty()) fj.set("code", true);   // le fichier qui porte le code du VI : son en-tête pour un modèle variadique (0.22)
                    files.push(fj);
                }
                if (wantValues) {
                    Json vj = Json::object();
                    for (const auto& kv : values) vj.set(kv.first, kv.second);
                    out.set("values", vj);
                }
            } else {
                out.set("ok", false);
                out.set("error", "Ce VI contient des erreurs : le code ne peut pas être généré.");
            }
            out.set("files", files);
        } else if (post && path == "/api/build") {
            if (job_.running()) fail(409, "Une compilation ou une exécution est déjà en cours.");
            Project p;
            if (!ws_.load(body["project"].asString(), p, err)) fail(404, err);
            const ProjectAnalysis analysis = analyzeProject(p);
            const bool debug = body.has("debug") ? body["debug"].asBool() : ws_.settings()["debug"].asBool(false);
            PreparedBuild build;
            if (!prepareBuild(p, analysis, debug, build, err)) {
                out.set("ok", false);
                out.set("error", err);
                out.set("diagnostics", analysis.toJson()["diagnostics"]);
            } else {
                const Toolchain toolchain = pickToolchain(body["toolchain"].asString());
                std::vector<std::string> args;
                for (const Json& a : body["args"].items()) args.push_back(a.asString());
                out.set("job", job_.start(build, toolchain, body["run"].asBool(false), args, nativePath(p.dir)));
                out.set("toolchain", toolchain.name);
            }
        } else {
            fail(404, "route inconnue : " + path);
        }
        res.body = out.dump();
    }

    Workspace ws_;
    std::vector<Toolchain> toolchains_;
    std::shared_ptr<Presence> presence_;   // non nul quand l'outil s'arrête avec la dernière page (voir Presence)
    std::string token_;
    int port_ = 0;
    std::mutex mu_;
    JobRunner job_;
};

void openInBrowser(const std::string& url)
{
#if FL_WINDOWS
    ShellExecuteW(nullptr, L"open", widen(url).c_str(), nullptr, nullptr, SW_SHOWNORMAL);
#else
#if defined(__APPLE__)
    const std::string cmd = "open '" + url + "' >/dev/null 2>&1 &";
#else
    const std::string cmd = "xdg-open '" + url + "' >/dev/null 2>&1 &";
#endif
    const int ignored = std::system(cmd.c_str());
    (void)ignored;
#endif
}

// Ouvre l'éditeur à cette adresse : dans une fenêtre d'application si on le demande et qu'un navigateur
// le permet, sinon dans un onglet du navigateur par défaut. onExit : voir openAppWindow.
void openEditor(const std::string& url, OpenMode mode, std::function<void(long long)> onExit)
{
    if (mode == OpenMode::None) return;
    if (mode == OpenMode::App) {
        std::string err;
        if (openAppWindow(findAppBrowser(), url, std::move(onExit), err)) return;
        std::printf("Fenêtre d'application impossible (%s) : l'éditeur s'ouvre dans le navigateur.\n", err.c_str());
        std::fflush(stdout);
    }
    openInBrowser(url);
}

}  // namespace

int runServer(const fs::path& workspaceRoot, const ServeOptions& options)
{
    // Filaire tourne déjà sur ce workspace : une fenêtre de plus sur lui, plutôt qu'un second serveur
    // qui écrirait les mêmes fichiers.
    if (options.quitWithWindow) {
        const int running = runningInstance(workspaceRoot);
        if (running > 0) {
            const std::string url = "http://127.0.0.1:" + std::to_string(running) + "/";
            std::printf("Filaire tourne déjà sur ce workspace : %s\n", url.c_str());
            std::fflush(stdout);
            openEditor(url, options.open, nullptr);
            return 0;
        }
    }

    App app(workspaceRoot);
    std::string err;
    if (!app.init(err)) {
        showError(err);
        return 1;
    }
    HttpServer server;
    if (!server.listen(options.port, err)) {
        showError(err);
        return 1;
    }
    app.setPort(server.port());
    const std::string url = "http://127.0.0.1:" + std::to_string(server.port()) + "/";

    std::printf("Filaire %s\n", kVersion);
    std::printf("  Workspace    : %s\n", nativePath(app.workspace().root()).c_str());
    if (app.toolchains().empty()) {
        std::printf("  Compilateurs : aucun trouvé (g++, clang++ ou MSVC nécessaire pour compiler)\n");
    } else {
        std::vector<std::string> names;
        for (const Toolchain& t : app.toolchains()) names.push_back(t.name);
        std::printf("  Compilateurs : %s\n", join(names, ", ").c_str());
    }
    std::printf("  Éditeur      : %s\n", url.c_str());
    if (options.quitWithWindow) std::printf("Filaire s'arrête quand la fenêtre de l'éditeur se ferme.\n");
    else std::printf("Laissez cette fenêtre ouverte ; Ctrl+C pour quitter.\n");
    std::fflush(stdout);

    // La présence est partagée : le thread qui attend la fin du navigateur peut survivre à l'outil.
    std::shared_ptr<Presence> presence;
    std::atomic<bool> served{false};
    std::thread watcher;
    if (options.quitWithWindow) {
        // Inscrite : un second lancement de l'application sur ce workspace ouvre sa fenêtre ici.
        registerInstance(workspaceRoot, server.port());
        presence = std::make_shared<Presence>();
        app.setPresence(presence);
        watcher = std::thread([presence, &server, &served] {
            while (!served && !presence->shouldQuit()) std::this_thread::sleep_for(std::chrono::milliseconds(250));
            server.stop();
        });
    }
    openEditor(url, options.open, [presence](long long lifetime) {
        if (presence) presence->browserExited(lifetime);
    });
    server.serve([&app](const HttpRequest& req, HttpResponse& res) { app.handle(req, res); });
    served = true;
    if (watcher.joinable()) {
        unregisterInstance(app.workspace().root());
        // serve() rend la main après stop() : le programme en cours s'arrête avec l'outil (~App).
        watcher.join();
        std::printf("Fenêtre de l'éditeur fermée : Filaire s'arrête.\n");
        std::fflush(stdout);
    }
    return 0;
}

}  // namespace fl
