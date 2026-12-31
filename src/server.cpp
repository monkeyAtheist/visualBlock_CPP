#include "server.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <atomic>
#include <exception>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <random>
#include <set>
#include <system_error>
#include <thread>
#include <utility>

#include "analysis.h"
#include "app.h"
#include "codegen.h"
#include "codeui.h"
#include "compile.h"
#include "debugrun.h"
#include "dll.h"
#include "http.h"
#include "instrument_console.h"
#include "instruments.h"
#include "launch.h"
#include "ownelements.h"
#include "process.h"
#include "resources.h"
#include "snippets.h"
#include "textproject.h"
#include "toolchain.h"
#include "view.h"
#include "workspace.h"

#include "../resources/frame_transport.h"   // les pages des cadres web, comme dans un programme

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
// Ce que le navigateur de fichiers montre d'un dossier, au plus : au-delà, la liste est dite tronquée.
const std::size_t kMaxListed = 5000;
// Les textes d'un projet rendus d'un coup à l'éditeur (/api/code/texts), au plus : au-delà, la recherche se dit incomplète.
const std::size_t kMaxTexts = 24 * 1024 * 1024;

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

// Ce qu'on demande à une tâche.
struct JobOrder {
    bool run = false;     // lancer le programme, une fois compilé
    bool force = false;   // recompiler même si rien n'a changé depuis la dernière compilation (0.34.1)
    std::optional<std::vector<std::string>> args;            // la ligne de commande, à la place de celle du projet
    std::vector<std::pair<std::string, std::string>> env;    // des variables d'environnement de plus, pour le programme
    // Relire le projet, après ses étapes d'avant la compilation (prepareAgain).
    std::function<bool(PreparedBuild&, std::string&)> again;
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

    // La tâche en cours, ou la dernière : son numéro, celui que start a rendu.
    int id()
    {
        std::lock_guard<std::mutex> lock(mu_);
        return id_;
    }

    int start(const PreparedBuild& build, const Toolchain& toolchain, const JobOrder& order)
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
            ran_ = false;
            inputClosed_ = false;
            ok_ = false;
            exitCode_ = 0;
            phase_ = "compile";
            compiled_ = false;
            diagnostics_ = Json::array();
            id = ++id_;
        }
        thread_ = std::thread([this, build, toolchain, order] { work(build, toolchain, order); });
        return id;
    }

    void stop()
    {
        std::lock_guard<std::mutex> lock(mu_);
        if (!running_) return;
        if (!cancelled_ && starting_)
            entries_.emplace_back("info", "Le système ne l'a pas encore laissé partir : dès qu'il le rendra, le programme s'arrêtera sans avoir rien exécuté.");
        cancelled_ = true;
        if (starting_) starting_->kill();
        if (proc_) proc_->kill();
        if (compilation_) compilation_->cancel();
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

    // Comment la tâche a fini : le programme a-t-il été lancé, l'a-t-on arrêté, quel code a-t-il rendu ?
    void outcome(bool& ran, bool& stopped, int& exitCode)
    {
        std::lock_guard<std::mutex> lock(mu_);
        ran = ran_;
        stopped = cancelled_;
        exitCode = exitCode_;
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
        j.set("inputOver", running_ && inputClosed_);                                        // « Fin de saisie » : il n'en lira plus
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
        {
            std::lock_guard<std::mutex> lock(mu_);
            starting_ = proc;
            if (cancelled_) proc->kill();
        }
        std::string err;
        const bool started = startNew(*proc, cmd, err, [this](const std::string& text) {
            if (!cancelled()) add("info", text);
        });
        {
            std::lock_guard<std::mutex> lock(mu_);
            starting_.reset();
            if (started) proc_ = proc;
        }
        if (!started) {
            add("err", "Erreur : " + err + ".");
            return false;
        }
        std::string chunk, carry;
        while (proc->read(chunk)) {
            // Un programme qui écrit lettre par lettre : un court répit laisse les suivantes s'assembler dans le tube, et la
            // console reçoit des mots plutôt que des milliers de morceaux.
            if (chunk.size() < 64) std::this_thread::sleep_for(std::chrono::milliseconds(2));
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

    // Ce que la compilation et les étapes du projet disent, dans la console. carry : la fin d'un morceau peut couper un
    // caractère en deux.
    CompileSink console(std::string& carry)
    {
        CompileSink sink;
        sink.command = [this](const std::string& text) { add("cmd", text); };
        sink.note = [this](const std::string& text) { add("info", text); };
        sink.output = [this, &carry](const std::string& text) {
            std::string chunk = carry + text;
            carry = takeIncompleteUtf8Tail(chunk);
            add("out", chunk);
        };
        return sink;
    }

    // Une compilation que « Arrêter » peut arrêter, le temps qu'elle travaille.
    CompileResult compiling(const std::function<CompileResult(Compilation&, const CompileSink&)>& what)
    {
        const std::shared_ptr<Compilation> compilation = std::make_shared<Compilation>();
        {
            std::lock_guard<std::mutex> lock(mu_);
            compilation_ = compilation;
            if (cancelled_) compilation->cancel();
        }
        std::string carry;
        const CompileResult result = what(*compilation, console(carry));
        add("out", carry);
        std::lock_guard<std::mutex> lock(mu_);
        compilation_.reset();
        return result;
    }

    // Les étapes du projet, avant ou après la compilation. Faux si l'une échoue, ou si on les arrête : la tâche est finie.
    bool steps(const std::vector<std::string>& commands, const std::string& when, const Toolchain& toolchain, const PreparedBuild& build)
    {
        if (commands.empty()) return true;
        add("info", "Étapes d'" + when + " la compilation…");
        const CompileResult result = compiling([&](Compilation& compilation, const CompileSink& sink) { return compilation.steps(commands, toolchain, build, sink); });
        if (cancelled()) {
            add("err", "Compilation arrêtée.");
            finish(false, -1);
        } else if (!result.started) {
            add("err", "Erreur : " + result.error + ".");
            finish(false, -1);
        } else if (result.code != 0) {
            add("err", "Une étape d'" + when + " la compilation a échoué (code " + std::to_string(result.code) + ").");
            finish(false, result.code);
        } else {
            return true;
        }
        return false;
    }

    void work(PreparedBuild build, const Toolchain& toolchain, const JobOrder& order)
    {
        const auto t0 = std::chrono::steady_clock::now();
        if (!build.before.empty()) {
            if (!steps(build.before, "avant", toolchain, build)) return;
            PreparedBuild again;
            std::string err;
            if (order.again && !order.again(again, err)) {
                add("err", "Erreur : " + err);
                finish(false, -1);
                return;
            }
            if (order.again) build = std::move(again);
        }
        const CompilePlan plan = compilePlan(toolchain, build.request);
        int code = 0;
        std::string said;
        // Rien n'a changé depuis la dernière compilation réussie (0.34.1) : l'exécutable est celui qu'elle
        // referait. Ce que le compilateur avait dit alors (ses avertissements) est rendu aux blocs de même.
        const std::string fingerprint = buildFingerprint(build, toolchain, plan);
        const bool fresh = !order.force && buildUpToDate(build, fingerprint, said);
        bool compiled = true;
        if (!fresh) {
            forgetBuild(build);
            add("info", "Compilation avec " + toolchain.name + "…");
            for (const OptionNote& note : build.notes) add("warn", note.text);
            for (const std::string& note : plan.notes) add("warn", note);
            // Chaque source à part, plusieurs à la fois ; un objet que rien n'a touché est repris (0.35).
            const CompileResult result = compiling([&](Compilation& compilation, const CompileSink& sink) { return compilation.run(toolchain, build, plan, order.force, sink); });
            said = result.output;
            code = result.code;
            compiled = result.started;
            if (!result.started) add("err", "Erreur : " + result.error + ".");
        }
        if (cancelled()) {
            add("err", "Compilation arrêtée.");
            finish(false, -1);
            return;
        }
        if (compiled) {
            Json list = Json::array();
            int placed = 0;   // erreurs rendues à un bloc du diagramme
            int lines = 0;    // … à la ligne d'un fichier d'un projet textuel
            for (const Diagnostic& d : compileDiagnostics(build, said)) {
                list.push(d.toJson());
                placed += d.severity == "error" && !d.node.empty() ? 1 : 0;
                lines += build.request.plain && d.severity == "error" && !d.file.empty() ? 1 : 0;
            }
            if (lines > 0) add("info", lines == 1 ? "L'onglet Erreurs mène à la ligne de l'erreur." : "L'onglet Erreurs mène à la ligne de chaque erreur.");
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
        if (fresh) {
            add("ok", "Déjà compilé, rien n'a changé depuis : " + nativePath(build.executable));
            if (!order.run) add("info", "Pour recompiler quand même : « Compiler » en tenant Maj.");
        } else {
            // Une étape d'après la compilation peut changer ce qu'elle a produit (le signer) : la marque s'écrit après elles.
            if (!steps(build.after, "après", toolchain, build)) return;
            recordBuild(build, fingerprint, toolchain, said);
            add("ok", "Compilation réussie en " + seconds(std::chrono::steady_clock::now() - t0) + " : " + nativePath(build.executable));
        }
        if (!build.header.empty()) add("info", "Son en-tête, pour les programmes qui l'appellent : " + nativePath(build.header));
        std::string copied, err;
        if (!deliver(build, copied, err)) {
            add("err", "Erreur : " + err + ".");
            finish(false, -1);
            return;
        }
        add("ok", copied);
        if (!order.run) {
            finish(true, 0);
            return;
        }

        RunPlan launch = planRun(build, order.args);
        if (launch.host && build.options.program.empty()) {
            add("info", std::string("Une bibliothèque ne s'exécute pas seule : donnez-lui un programme cible (Options du projet, Exécution)") +
                            (build.request.plain ? "." : ", ou essayez un VI depuis sa face-avant (Ctrl+E), « Exécuter ce VI »."));
            finish(true, 0);
            return;
        }
        for (const std::string& note : launch.notes) add("info", note);
        for (const OptionNote& warning : launch.warnings) add("warn", spoken(warning));
        if (!launch.error.empty()) {
            add("err", "Erreur : " + launch.error + ".");
            finish(false, -1);
            return;
        }
        {
            std::lock_guard<std::mutex> lock(mu_);
            phase_ = "run";
            ran_ = true;
        }
        Command& program = launch.command;
        program.env.insert(program.env.end(), order.env.begin(), order.env.end());
        program.input = Command::Input::Pipe;   // ce qui est saisi dans la console de l'éditeur
        add("info", "Exécution de " + fromPath(toPath(program.exe).filename()) + (program.args.empty() ? "" : " " + join(program.args, " ")) +
                        (program.cwd == nativePath(build.projectDir) ? "" : ", dans " + program.cwd) + "…");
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
        add("info", explainExit(code));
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
    bool ran_ = false;               // le programme a été lancé (la compilation a réussi)
    bool ok_ = false;
    int exitCode_ = 0;
    std::string phase_ = "idle";
    bool compiled_ = false;      // la compilation de la tâche en cours est finie, réussie ou non
    Json diagnostics_ = Json::array();   // ce qu'elle a signalé, rendu aux blocs (voir compileDiagnostics)
    bool inputClosed_ = false;   // la saisie du programme en cours a été déclarée terminée
    std::shared_ptr<Process> starting_;   // le programme que l'on lance, tant que le système ne l'a pas laissé partir
    std::shared_ptr<Process> proc_;       // celui qui tourne
    std::shared_ptr<Compilation> compilation_;   // la compilation en cours, pour pouvoir l'arrêter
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

    ~App()
    {
        // L'adresse de l'aperçu, si elle a été ouverte : sa boucle rend la main, et son fil finit.
        if (previewServer_) previewServer_->stop();
        if (previewThread_.joinable()) previewThread_.join();
    }
    App(const App&) = delete;
    App& operator=(const App&) = delete;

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

    // ----------------------------------------------------------------------------------------------------------
    // L'aperçu d'une vue web (0.62, troisième étape)
    // ----------------------------------------------------------------------------------------------------------
    //
    // L'onglet « IHM » montre la page de la vue telle que le programme la servirait, sans rien compiler : ce que
    // rend viewAssets — avec le modèle et les textes que l'éditeur n'a pas encore enregistrés — est gardé ici, et servi
    // à la racine d'une autre adresse de la boucle locale, au port qui suit celui de l'éditeur. À la racine, parce que
    // la page demande « /vue.json », et les siennes ce qu'elles veulent ; à une autre adresse, parce que c'est ce qui
    // la sépare de l'éditeur : le navigateur ne lui laisse lire ni sa page, ni son jeton, et l'API le refuse.
    //
    // Cette adresse n'est pas 127.0.0.1 à un autre port, mais une autre machine pour le navigateur : 127.0.0.2,
    // 127.0.0.3… C'est un autre site que l'éditeur, à qui il donne un processus à lui. Un script de la vue qui tourne
    // sans fin n'y fige que la page de l'aperçu ; au même nom de machine, il figeait l'éditeur avec elle, et ce qu'on
    // n'y avait pas enregistré était perdu. Chaque aperçu prend l'adresse suivante, parmi seize : la page qu'il
    // remplace ne répondait peut-être plus, et le navigateur remettrait la nouvelle dans le même processus, figé lui
    // aussi, si elle venait du même site. Là où ces adresses ne s'ouvrent pas (macOS ne donne que 127.0.0.1 à sa
    // boucle locale), l'aperçu se sert à 127.0.0.1 : il marche, sans cette protection.
    // Le programme, lui, est simulé dans l'éditeur (web/js/simulation.js) : filaire.js est servi précédé d'un pont
    // (web/js/previewbridge.js) qui lui passe ce que la page demande au programme.

    struct Preview {
        std::string key;                                                    // ce qui le nomme, dans l'adresse de sa page
        std::string host;                                                   // son adresse : « 127.0.0.5:<port> »
        std::map<std::string, std::pair<std::string, std::string>> files;   // nom -> son type, son contenu
    };

    // Les adresses de l'aperçu : 127.0.0.2 à 127.0.0.17, au même port.
    static constexpr int kPreviewFirst = 2;
    static constexpr int kPreviewSites = 16;

    // Ouvre les adresses de l'aperçu, à la première demande, et rend celle du prochain : « 127.0.0.5:<port> ».
    std::string nextPreviewHost()
    {
        const std::lock_guard<std::mutex> lock(previewMu_);
        if (!previewServer_) {
            auto server = std::make_unique<HttpServer>();
            std::string err;
            previewSites_ = kPreviewSites;
            if (!server->listen(port_ + 1, err, kPreviewFirst, kPreviewSites)) {
                previewSites_ = 0;   // 127.0.0.1 seulement
                if (!server->listen(port_ + 1, err)) fail(500, "L'aperçu n'a pas pu ouvrir son adresse : " + err);
            }
            previewPort_ = server->port();
            previewServer_ = std::move(server);
            HttpServer* opened = previewServer_.get();
            previewThread_ = std::thread([this, opened] { opened->serve([this](const HttpRequest& req, HttpResponse& res) { handlePreview(req, res); }); });
        }
        const int last = previewSites_ > 0 ? kPreviewFirst + static_cast<int>(previewRank_++ % static_cast<unsigned>(previewSites_)) : 1;
        return "127.0.0." + std::to_string(last) + ":" + std::to_string(previewPort_);
    }

    // Vrai si cette adresse est l'une de celles de l'aperçu. previewPort_ et previewSites_ sont écrits avant que le fil
    // qui sert ces adresses existe, et ne changent plus.
    bool isPreviewHost(const std::string& host) const
    {
        const std::string suffix = ":" + std::to_string(previewPort_);
        if (previewSites_ == 0) return host == "127.0.0.1" + suffix;
        for (int k = 0; k < previewSites_; ++k) {
            if (host == "127.0.0." + std::to_string(kPreviewFirst + k) + suffix) return true;
        }
        return false;
    }

    // Une requête à l'une des adresses de l'aperçu : un fichier de ce que le programme servirait, et rien d'autre.
    void handlePreview(const HttpRequest& req, HttpResponse& res)
    {
        const std::string host = req.header("host");
        if (!isPreviewHost(host)) {
            error(res, 403, "hôte refusé");
            return;
        }
        if (req.method != "GET") {
            error(res, 405, "L'aperçu d'une vue ne sert que ses fichiers : sa page parle à un programme simulé, par filaire.js.");
            return;
        }
        std::shared_ptr<const Preview> shown;
        {
            const std::lock_guard<std::mutex> lock(previewMu_);
            shown = preview_;
        }
        // Chaque aperçu a son adresse et sa clé. Une page d'avant — l'adresse d'un aperçu remplacé depuis, par une autre
        // vue ou une seconde fenêtre de l'éditeur, ou cette adresse sous une autre clé — le dit, plutôt que de montrer
        // l'autre ; et rien de l'aperçu en cours n'est servi à l'adresse d'un autre.
        const bool current = shown && host == shown->host;
        if (shown && req.path == "/" && (!current || req.param("apercu") != shown->key)) {
            res.contentType = "text/html; charset=utf-8";
            res.body = "<!DOCTYPE html><html lang=\"fr\"><meta charset=\"utf-8\"><title>Aperçu</title>"
                       "<body style=\"font: 14px system-ui, sans-serif; padding: 24px\">Cet aperçu a été remplacé par un autre : relancez-le depuis l'éditeur.</body></html>";
            return;
        }
        const std::string name = req.path == "/" ? "index.html" : req.path.substr(1);
        const auto file = current ? shown->files.find(name) : std::map<std::string, std::pair<std::string, std::string>>::const_iterator();
        if (!current || file == shown->files.end()) {
            error(res, 404, "introuvable : " + req.path);
            return;
        }
        res.contentType = file->second.first;
        res.body = file->second.second;
    }

    // Prépare l'aperçu de la vue d'un projet : body = { project, overrides, view, texts }. Rend son adresse, et ce que la
    // page saura de la vue (vue.json), dont l'éditeur simule le programme.
    Json startPreview(const Json& body, const std::string& editor)
    {
        Project p;
        loadWithOverrides(body["project"].asString(), body["overrides"], p, body["view"]);
        if (!p.hasView()) fail(400, "Ce projet n'a pas d'IHM à lui.");
        // Les textes que l'éditeur n'a pas enregistrés : à la place de ceux du disque, ou en plus d'eux.
        ViewTexts texts;
        for (const Json::Member& m : body["texts"].members()) {
            if (!isViewTextPath(m.first) || !m.second.isString()) fail(400, "L'aperçu ne prend pas ce texte de la vue : « " + m.first + " ».");
            if (m.second.asString().size() > 2u * 1024u * 1024u) fail(400, "« " + m.first + " » dépasse deux mégaoctets.");
            texts[m.first] = m.second.asString();
            const auto known = std::find_if(p.view.files.begin(), p.view.files.end(), [&](const ViewFile& f) { return f.path == m.first; });
            if (known == p.view.files.end()) {
                ViewFile file;
                file.path = m.first;
                file.size = texts[m.first].size();
                p.view.files.push_back(file);
            }
        }
        std::sort(p.view.files.begin(), p.view.files.end(), [](const ViewFile& a, const ViewFile& b) { return a.path < b.path; });
        ProjectAnalysis analysis;
        ViewLinks links;
        if (p.text) {   // ses éléments portent leur valeur : le projet que codeUi en dérive a leurs variables
            CodeUi ui = codeUi(p);
            for (const Diagnostic& d : ui.remarks)
                if (d.severity == "error") fail(400, d.message);
            p = std::move(ui.project);
            analysis = std::move(ui.analysis);
            links = std::move(ui.links);
        } else {
            analysis = analyzeProject(p);
            links = viewLinks(p, analysis);
        }
        std::vector<ViewAsset> assets;
        std::string err;
        if (!viewAssets(p, analysis, links, assets, err, &texts)) fail(400, err);
        std::string bridge;
        if (!loadResource("web/js/previewbridge.js", bridge)) fail(500, "ressource interne manquante : web/js/previewbridge.js");

        auto made = std::make_shared<Preview>();
        std::random_device rd;
        std::mt19937_64 gen(static_cast<unsigned long long>(rd()) ^ static_cast<unsigned long long>(std::chrono::steady_clock::now().time_since_epoch().count()));
        static const char hex[] = "0123456789abcdef";
        for (int i = 0; i < 16; ++i) made->key.push_back(hex[gen() & 15]);
        bridge = replaceAll(bridge, "__APERCU_CLE__", made->key);
        bridge = replaceAll(bridge, "__APERCU_EDITEUR__", editor);
        std::string known;
        for (ViewAsset& asset : assets) {
            if (asset.name == "vue.json") known = asset.data;
            // filaire.js, précédé du pont : ce que la page demande au programme va à l'éditeur, qui le simule.
            if (asset.name == "filaire.js") asset.data = bridge + "\n" + asset.data;
            if (!asset.alias.empty()) made->files[asset.alias] = {asset.type, asset.data};
            made->files[asset.name] = {asset.type, std::move(asset.data)};
        }
        made->host = nextPreviewHost();
        const std::string origin = "http://" + made->host;
        {
            const std::lock_guard<std::mutex> lock(previewMu_);
            preview_ = made;
        }
        Json out = Json::object();
        out.set("ok", true);
        out.set("key", made->key);
        out.set("origin", origin);
        out.set("url", origin + "/?apercu=" + made->key);
        out.set("vue", Json::parse(known));
        Json errors = Json::array();
        for (const std::string& e : links.errors) errors.push(Json(e));
        out.set("errors", errors);
        Json warnings = Json::array();
        for (const std::string& w : links.warnings) warnings.push(Json(w));
        out.set("warnings", warnings);
        return out;
    }

    // ----------------------------------------------------------------------------------------------------------
    // Les pages des cadres web (après la 0.62)
    // ----------------------------------------------------------------------------------------------------------
    //
    // Un cadre web montre une page de l'utilisateur, avec ses scripts. Dans un programme, elle lui est donnée à une adresse à
    // elle (resources/frame_transport.h) ; ici de même, et par le même code : une face-avant qu'on exécute la demande à l'outil,
    // l'aperçu d'une vue la lui fait demander par l'éditeur. Cette adresse suit celles de l'aperçu : ni l'éditeur, ni l'aperçu
    // n'y partagent leur processus.

    // body = { project, frame, path, stamp } : un fichier ; { project, frame, text } : du HTML. preview : la clé de l'aperçu en
    // cours, dont la page est un fichier ; sans elle, un chemin part du dossier du projet, comme dans un programme que l'outil lance.
    Json openFrame(const Json& body)
    {
        const std::string project = body["project"].asString();
        const fs::path dir = ws_.projectDir(project);
        std::error_code ec;
        if (project.empty() || !fs::is_directory(dir, ec)) fail(404, "projet introuvable : « " + project + " »");
        const std::string wanted = body["path"].asString();
        const std::string key = body["preview"].asString();
        std::shared_ptr<const Preview> shown;
        if (!key.empty()) {
            const std::lock_guard<std::mutex> lock(previewMu_);
            if (!preview_ || preview_->key != key) fail(409, "Cet aperçu a été remplacé par un autre.");
            shown = preview_;
        }
        const std::lock_guard<std::mutex> lock(framesMu_);
        if (!frames_) {
            try {
                frames_ = frame::open("127.0.0." + std::to_string(kPreviewFirst + kPreviewSites));
            } catch (const std::exception& e) {
                fail(500, std::string("Les pages des cadres web n'ont pas pu avoir leur adresse : ") + e.what());
            }
        }
        // Un lieu par projet ; un par aperçu, dont le précédent s'en va avec ses fichiers.
        std::string place;
        if (shown) {
            if (framesPreview_.first != key) {
                if (!framesPreview_.second.empty()) frames_->forget(framesPreview_.second);
                framesPreview_ = {key, frames_->place([shown](const std::string& name, std::string& bytes) {
                                      const auto file = shown->files.find(name);
                                      if (file == shown->files.end() || viewKeepsName(name)) return false;
                                      bytes = file->second.second;
                                      return true;
                                  }, fromPath(dir))};
            }
            place = framesPreview_.second;
        } else {
            std::string& known = framesPlaces_[fromPath(dir)];
            if (known.empty()) known = frames_->place(frame::Files(), fromPath(dir));
            place = known;
        }
        frame::Page page;
        if (body.has("text")) {
            page = frames_->text(place, body["frame"].asString(), body["text"].asString());
        } else if (shown && !staysInProject(wanted)) {
            page.error = "L'aperçu ne montre que les pages de la vue et du projet : le programme montrera celle-ci.";
        } else {
            page = frames_->file(place, wanted);
        }
        Json out = Json::object();
        out.set("ok", page.error.empty());
        if (!page.error.empty()) {
            out.set("error", page.error);
            return out;
        }
        out.set("url", page.url);
        if (!page.stamp.empty()) out.set("stamp", page.stamp);
        return out;
    }

    // Ce chemin reste-t-il dans le dossier d'où il part ? La page d'un aperçu ne lit pas ailleurs : son script peut venir d'un autre.
    static bool staysInProject(const std::string& path)
    {
        const fs::path p = toPath(trim(path));
        if (p.is_absolute() || p.has_root_path() || startsWith(toLowerAscii(trim(path)), "file:")) return false;
        const fs::path plain = p.lexically_normal();
        return plain.empty() || *plain.begin() != "..";
    }

    void serveStatic(const HttpRequest& req, HttpResponse& res)
    {
        if (req.method != "GET") fail(405, "méthode non autorisée");
        const std::string path = req.path == "/" ? "/index.html" : req.path;
        std::string data;
        if (path.find("..") != std::string::npos || !loadResource("web" + path, data)) fail(404, "introuvable : " + path);
        if (path == "/index.html") {
            data = replaceAll(data, "__FILAIRE_TOKEN__", token_);
            // Le thème retenu, dès la page : elle le prend avant de se dessiner, sans passer par le thème clair.
            const Json prefs = userPrefs();
            data = replaceAll(data, "__FILAIRE_THEME__", prefs["theme"].asString("light"));
            data = replaceAll(data, "__FILAIRE_FONT__", prefs["font"].asString("technique"));
        }
        res.contentType = mimeType(path);
        res.body = data;
    }

    // Charge un projet et remplace certains VI par leur version en cours d'édition (non enregistrée).
    // view : le modèle de la vue web que l'éditeur visuel n'a pas encore enregistré, s'il y en a un.
    void loadWithOverrides(const std::string& name, const Json& overrides, Project& project, const Json& view = Json())
    {
        std::string err;
        if (!ws_.load(name, project, err)) fail(404, err);
        for (const Json::Member& m : overrides.members()) {
            Vi vi;
            std::string viErr;
            if (!isViKey(m.first) || !Vi::fromJson(m.second, vi, viErr)) continue;
            vi.setKey(m.first);   // un membre de classe (0.41) : sa classe, son nom de membre
            project.vis[m.first] = vi;
        }
        if (view.isObject() && project.hasView()) project.view = loadView(ws_.projectDir(name), project.ihmView, &view, project.text);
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

    // Contenu d'un dossier, pour le navigateur de fichiers de l'éditeur : ses sous-dossiers et ses fichiers, avec leur
    // date et, pour un fichier, sa taille. marks : dire aussi, de chaque sous-dossier, s'il est un projet (il contient
    // project.json) ou un workspace — ce qui se paie d'un regard dans chacun, et ne sert qu'à choisir l'un ou l'autre.
    // hidden : montrer aussi ce que l'explorateur du système cache. root : le workspace ouvert, d'où l'on part sans chemin.
    // Un chemin qui désigne un fichier donne son dossier, et « file » le nomme : c'est ainsi qu'on retrouve la valeur
    // d'une constante. Un chemin saisi à la main peut ne mener nulle part : ce n'est pas une anomalie, et la réponse le
    // dit ({ ok: false, error }) sans code d'erreur HTTP. Ne touche à rien de ce que le verrou global garde.
    static Json listFolder(const fs::path& root, const std::string& wanted, bool marks, bool hidden)
    {
        std::error_code ec;
        fs::path dir = wanted.empty() ? root.parent_path() : parseDir(wanted);
        Json j = Json::object();
        std::string file;
        if (!dir.empty() && fs::is_regular_file(dir, ec)) {
            try {
                file = fromPath(dir.filename());
            } catch (const std::exception&) {
                file.clear();
            }
            dir = dir.parent_path();
        }
        if (dir.empty() || !fs::is_directory(dir, ec)) {
            j.set("ok", false);
            j.set("error", dir.empty() ? std::string("Indiquez le chemin complet du dossier.") : "Dossier introuvable : " + nativePath(dir));
            return j;
        }
        j.set("ok", true);
        j.set("path", nativePath(dir));
        if (!file.empty()) j.set("file", file);
        const fs::path parent = dir.parent_path();
        j.set("parent", parent.empty() || parent == dir ? std::string() : nativePath(parent));
        j.set("isProject", fs::is_regular_file(dir / kProjectFile, ec));
        j.set("isWorkspace", fs::equivalent(dir, root, ec));

        struct Found {
            std::string name;
            bool dir;
            bool project;     // contient project.json
            bool workspace;   // contient les réglages d'un workspace
            bool hidden;
            double size;      // octets, pour un fichier
            double mtime;     // secondes depuis 1970 ; 0 si le système ne la donne pas
        };
        const auto stamp = [](const fs::directory_entry& e) {
            std::error_code e3;
            const fs::file_time_type t = e.last_write_time(e3);
            return e3 ? 0.0 : unixTime(t);
        };
        std::vector<Found> found;
        bool truncated = false;
        for (auto it = fs::directory_iterator(dir, fs::directory_options::skip_permission_denied, ec);
             !ec && it != fs::directory_iterator(); it.increment(ec)) {
            std::error_code e2;
            const bool isDir = it->is_directory(e2);
            if (!isDir && !it->is_regular_file(e2)) continue;   // ni un tube, ni un périphérique, ni un lien cassé
            std::string name;
            try {
                name = fromPath(it->path().filename());
            } catch (const std::exception&) {
                continue;   // nom qui ne s'écrit pas en UTF-8
            }
            if (name.empty()) continue;
            const bool isHidden = isHiddenEntry(it->path());   // les dossiers cachés et ceux du système
            if (isHidden && !hidden && name != file) continue;   // le fichier que le chemin désigne se montre toujours
            if (found.size() >= kMaxListed) {
                truncated = true;
                break;
            }
            Found f{name, isDir, false, false, isHidden, 0, stamp(*it)};
            if (isDir && marks) {
                f.project = fs::is_regular_file(it->path() / kProjectFile, e2);
                f.workspace = !f.project && looksLikeWorkspace(it->path());
            } else if (!isDir) {
                const std::uintmax_t size = it->file_size(e2);
                f.size = e2 ? 0 : static_cast<double>(size);
            }
            found.push_back(f);
        }
        std::sort(found.begin(), found.end(), [](const Found& a, const Found& b) {
            const std::string la = toLowerAscii(a.name);
            const std::string lb = toLowerAscii(b.name);
            return la != lb ? la < lb : a.name < b.name;
        });
        Json dirs = Json::array();
        Json files = Json::array();
        int projects = 0;
        for (const Found& f : found) {
            Json d = Json::object();
            d.set("name", f.name);
            if (f.dir) {
                d.set("project", f.project);
                d.set("workspace", f.workspace);
            } else {
                d.set("size", f.size);
            }
            d.set("mtime", f.mtime);
            if (f.hidden) d.set("hidden", true);
            (f.dir ? dirs : files).push(d);
            if (f.project) ++projects;
        }
        j.set("dirs", dirs);
        j.set("files", files);
        j.set("projects", projects);
        j.set("truncated", truncated);

        // D'où repartir : les lecteurs sous Windows, la racine ailleurs ; et le dossier personnel.
        Json roots = Json::array();
        for (const std::string& r : fileRoots()) roots.push(Json(r));
        j.set("roots", roots);
        j.set("home", homeDir());
        return j;
    }

    // Les emplacements que le navigateur de fichiers propose d'emblée : le workspace ouvert, le dossier personnel, le
    // Bureau, les Documents et les Téléchargements là où le système les range, puis les lecteurs. Chacun a son
    // identifiant ; c'est l'éditeur qui les nomme. « sep » : le séparateur des chemins de cette machine.
    static Json listPlaces(const fs::path& root)
    {
        Json places = Json::array();
        const auto add = [&places](const std::string& id, const std::string& path) {
            if (path.empty()) return;
            Json p = Json::object();
            p.set("id", id);
            p.set("path", path);
            places.push(p);
        };
        add("workspace", nativePath(root));
        std::error_code ec;
        const std::string home = homeDir();
        if (!home.empty() && fs::is_directory(toPath(home), ec)) add("home", nativePath(toPath(home)));
        for (const UserFolder& f : userFolders()) add(f.id, f.path);
        for (const std::string& r : fileRoots()) add("root", r);
        Json j = Json::object();
        j.set("ok", true);
        j.set("places", places);
        j.set("sep", std::string(1, static_cast<char>(fs::path::preferred_separator)));
        return j;
    }

    // « Nouveau dossier », dans le navigateur de fichiers : un dossier de ce nom dans le dossier montré. Un nom refusé,
    // un nom déjà pris, un dossier qui n'accepte pas d'écriture ne sont pas des anomalies : la réponse le dit
    // ({ ok: false, error }) sans code d'erreur HTTP, comme pour un chemin qui ne mène nulle part.
    static Json makeFolder(const Json& body)
    {
        Json j = Json::object();
        const auto refuse = [&j](const std::string& why) {
            j.set("ok", false);
            j.set("error", why);
            return j;
        };
        const fs::path parent = parseDir(body["path"].asString());
        const std::string name = trim(body["name"].asString());
        std::error_code ec;
        if (parent.empty() || !fs::is_directory(parent, ec)) return refuse("Dossier introuvable : " + body["path"].asString());
        std::string why;
        if (!isValidFolderName(name, &why)) return refuse("Nom de dossier refusé : " + why + ".");
        const fs::path target = parent / toPath(name);
        if (fs::exists(target, ec)) return refuse("« " + name + " » existe déjà dans ce dossier.");
        if (!fs::create_directory(target, ec) || ec)
            return refuse("Impossible de créer « " + name + " » dans " + nativePath(parent) + " : ce dossier n'accepte peut-être pas d'écriture.");
        j.set("ok", true);
        j.set("path", nativePath(target));
        j.set("name", name);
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
        // Les préférences de l'utilisateur (son thème…), qui le suivent d'un workspace à l'autre, et le fichier qui les garde.
        j.set("prefs", userPrefs());
        j.set("prefsFile", nativePath(userConfigPath()));

        Json projects = Json::array();
        for (const std::string& name : ws_.projectNames()) {
            Json pj = Json::object();
            pj.set("name", name);
            Project p;
            std::string err;
            if (ws_.load(name, p, err)) {
                pj.set("main", p.mainVi);
                pj.set("standard", p.standard);   // norme du C++ (0.28)
                pj.set("options", p.options.json);   // ses options de compilation et d'exécution (options.h)
                pj.set("type", p.type);           // ce qu'il produit : exe, dll ou lib
                Json exported = Json::array();    // les VI qu'une bibliothèque exporte
                for (const std::string& vi : p.exports) exported.push(Json(vi));
                pj.set("exports", exported);
                // L'IHM du programme : « web » (la vue web que le projet choisit, « view »), « panel » (la face-avant du
                // VI principal, qui se dit l'IHM du programme) ou « none ».
                const auto mainVi = p.vis.find(p.mainVi);
                pj.set("ihm", !p.ihmKind.empty() ? p.ihmKind : mainVi != p.vis.end() && mainVi->second.ihmOn() ? "panel" : "none");
                if (p.hasView()) pj.set("view", p.ihmView);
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
                Json types = Json::array();    // types nommés du projet (0.38)
                for (const TypeDef& t : p.types) types.push(t.toJson());
                pj.set("types", types);
                Json libraries = Json::array();   // ses bibliothèques (0.49)
                for (const std::shared_ptr<const DllLibrary>& lib : p.libraries) libraries.push(libraryJson(*lib, false));
                pj.set("libraries", libraries);
                Json files = Json::array();   // ses fichiers C et C++ libres
                const bool header = p.text && p.hasView() && hasUiHeader(p.dir);   // ui.h, que l'outil écrit d'après l'IHM (codeui.h)
                for (const CodeFile& file : p.codeFiles) {
                    Json fj = codeFileJson(file);
                    if (p.isExcluded(file.name)) fj.set("excluded", true);
                    if (header && file.name == kUiHeader) fj.set("generated", true);
                    files.push(fj);
                }
                pj.set("files", files);
                Json folders = Json::array();
                for (const std::string& folder : p.codeFolders) {
                    Json fj = Json::object();
                    fj.set("name", folder);
                    if (p.isExcluded(folder)) fj.set("excluded", true);
                    folders.push(fj);
                }
                pj.set("folders", folders);
                if (p.text) pj.set("kind", kProjectText);
                Json vis = Json::array();
                // Qui appelle qui : l'éditeur en tire l'arborescence des sous-VI, et des VI de rappel (format 50).
                Json calls = Json::object();
                Json callbacks = Json::object();
                const auto namesList = [](const std::set<std::string>& names) {
                    Json list = Json::array();
                    for (const std::string& one : names) list.push(Json(one));
                    return list;
                };
                // Les membres des classes (0.41), par classe : leur nom, leur rôle, leur portée, leur description.
                Json members = Json::object();
                Json fns = Json::object();
                for (const auto& kv : p.vis) {
                    if (kv.second.isMember()) {
                        Json mj = Json::object();
                        mj.set("name", kv.second.member);
                        mj.set("role", kv.second.role);
                        if (kv.second.isPrivate) mj.set("private", true);
                        if (kv.second.isProtected) mj.set("protected", true);   // 0.44
                        if (kv.second.isVirtual) mj.set("virtual", true);
                        if (kv.second.isPure) mj.set("pure", true);
                        if (!kv.second.overload.empty()) mj.set("overload", kv.second.overload);   // 0.45
                        if (!kv.second.op.empty()) mj.set("op", kv.second.op);                     // 0.46
                        if (kv.second.isStatic) mj.set("static", true);                            // 0.47
                        if (kv.second.isConst) mj.set("const", true);
                        if (!kv.second.description.empty()) mj.set("description", kv.second.description);
                        Json list = members[kv.second.cls].isArray() ? members[kv.second.cls] : Json::array();
                        list.push(mj);
                        members.set(kv.second.cls, list);
                        continue;
                    }
                    vis.push(kv.first);
                    // La surcharge (0.45) : le nom de fonction des VI qui en portent un autre que le leur.
                    if (kv.second.function() != kv.first) fns.set(kv.first, kv.second.function());
                    std::set<std::string> callees;
                    forEachNode(kv.second.diagram, [&](const Node& n) {
                        if (n.type == kNodeSubVi) callees.insert(n.props["vi"].asString());
                    });
                    if (!callees.empty()) calls.set(kv.first, namesList(callees));
                    // Ses VI de rappel (formats 50 et 51), que sa face-avant appelle.
                    std::set<std::string> rung;
                    for (const PanelItem& item : kv.second.panel) {
                        if (item.data["hidden"].asBool(false)) continue;
                        forEachCallback(item.data, [&](const std::string&, const std::string& called) { rung.insert(called); });
                    }
                    if (!rung.empty()) callbacks.set(kv.first, namesList(rung));
                }
                pj.set("vis", vis);
                pj.set("calls", calls);
                if (callbacks.size() > 0) pj.set("callbacks", callbacks);
                // Ceux de la vue web dessinée du projet (formats 7 et 9 des vues), l'IHM du VI principal : l'élément, la
                // variable qu'il nomme, le VI, et l'événement (« key ») s'il n'est pas le changement de cette variable. L'éditeur
                // garde au VI principal une variable qui ne sert qu'à cela.
                Json rung = Json::array();
                if (p.hasView() && p.view.drawn() && !p.text) {
                    for (const ViewItem& item : p.view.items) {
                        forEachCallback(item.data, [&](const std::string& key, const std::string& called) {
                            Json one = Json::object();
                            one.set("element", Json(item.id));
                            one.set("var", Json(item.var));
                            one.set("on", Json(called));
                            if (key != kPanelOn) one.set("key", Json(key));
                            rung.push(one);
                        });
                    }
                }
                if (rung.size() > 0) pj.set("viewCallbacks", rung);
                pj.set("members", members);
                if (fns.size() > 0) pj.set("fns", fns);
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

    // Le compilateur d'un projet : celui-là, ou celui de l'architecture que disent ses options. Le chercher demande d'en lancer
    // plusieurs : trouvé, il sert jusqu'à ce qu'on cherche à nouveau les compilateurs du poste. missing : reçoit ce qu'il faut
    // installer, s'il n'y en a pas ; sans lui, c'est une erreur.
    Toolchain projectToolchain(const Project& p, const std::string& wanted, std::string* missing = nullptr)
    {
        const std::string& bits = p.options.bits;
        try {
            const Toolchain& chosen = pickToolchain(wanted);
            if (bits.empty()) return chosen;
            Toolchain& known = byBits_[chosen.id + bits];
            std::error_code ec;
            if (!fs::is_regular_file(toPath(known.exe), ec)) {
                Toolchain found;
                std::string why;
                if (!toolchainFor(bits, chosen, found, why))
                    fail(400, (missing ? "" : "Ce projet est en " + bits + " bits (« Architecture », dans ses options). ") + why);
                known = found;
            }
            return known;
        } catch (const ApiError& e) {
            if (!missing) throw;
            *missing = e.message;
            return Toolchain();
        }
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
            if (job_.running()) debug_.snapshot(job_.id());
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

        // La face-avant d'un VI exécuté seul (0.59) : son état et ses réglages passent par l'outil, qui les relaie au
        // serveur local du programme. Hors du verrou global : la demande d'état attend un changement, vingt secondes au plus.
        if (get && path == "/api/face/state") {
            res.body = faceState(req.param("since")).dump();
            return;
        }
        if (post && path == "/api/face/set") {
            res.body = faceSet(req.body).dump();
            return;
        }
        if (get && path == "/api/face/picture") {
            res.body = facePicture(req.param("id"), req.param("k"));
            res.contentType = "application/octet-stream";
            return;
        }
        if (post && path == "/api/face/answer") {
            res.body = faceAnswer(req.body).dump();
            return;
        }

        // Le programme que l'on débogue (debugrun.h) : de même.
        if (startsWith(path, "/api/debug/")) {
            res.body = debugApi(req, path.substr(11)).dump();
            return;
        }

        // La console des instruments (0.30) : une opération peut durer le délai de la session. Elle se fait
        // sous le verrou de la console seule, pour que l'éditeur reste servi pendant ce temps ; une autre
        // opération de la console qui arrive entre-temps est refusée plutôt que mise en attente.
        const std::string consolePrefix = "/api/instruments/console/";
        if (post && startsWith(path, consolePrefix)) {
            const Json body = Json::parse(req.body.empty() ? "{}" : req.body);
            std::unique_lock<std::mutex> workspaceLock(mu_);
            if (body["workspace"].asString() != nativePath(ws_.root())) fail(409, "Le workspace a changé : rouvrez la console.");
            std::unique_lock<std::mutex> consoleLock(consoleMu_, std::try_to_lock);
            if (!consoleLock.owns_lock()) fail(409, "Une opération de la console est déjà en cours.");
            workspaceLock.unlock();
            res.body = console_.request(path.substr(consolePrefix.size()), body).dump();
            return;
        }

        // Une image du dossier de la vue web, pour l'éditeur visuel : il la montre (GET), ou l'ajoute (POST, les octets du
        // fichier tels quels).
        if (path == "/api/view/file") {
            std::lock_guard<std::mutex> lock(mu_);
            std::string err;
            std::string name = req.param("name");
            if (get) {
                if (!ws_.readViewFile(req.param("project"), name, res.body, err)) fail(404, err);
                res.contentType = viewFileType(name);
                return;
            }
            if (!ws_.addViewFile(req.param("project"), name, req.body, err)) fail(400, err);
            Json out = Json::object();
            out.set("ok", true);
            out.set("name", name);
            res.body = out.dump();
            return;
        }

        // Le navigateur de fichiers : un disque peut être lent (un lecteur réseau qui dort, un dossier de dix mille
        // fichiers), et l'éditeur doit rester servi pendant ce temps. Du workspace, seul le dossier compte : il est pris
        // sous le verrou, le disque est lu sans lui.
        if (startsWith(path, "/api/fs/")) {
            fs::path root;
            {
                std::lock_guard<std::mutex> lock(mu_);
                root = ws_.root();
            }
            if (get && path == "/api/fs/list")
                res.body = listFolder(root, req.param("path"), req.param("marks") == "1", req.param("hidden") == "1").dump();
            else if (get && path == "/api/fs/places")
                res.body = listPlaces(root).dump();
            else if (post && path == "/api/fs/mkdir")
                res.body = makeFolder(Json::parse(req.body.empty() ? "{}" : req.body)).dump();
            else
                fail(404, "route inconnue : " + path);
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
        } else if (get && path == "/api/instruments") {
            // La bibliothèque d'instruments (0.30) : profils intégrés et profils de l'utilisateur.
            out = instrumentCatalog(ws_.root());
        } else if (post && (path == "/api/instruments/save" || path == "/api/instruments/delete")) {
            if (body["workspace"].asString() != nativePath(ws_.root())) fail(409, "Le workspace a changé : rouvrez la bibliothèque.");
            if (path == "/api/instruments/save")
                saveInstrumentProfile(ws_.root(), body["profile"], body["replace"].asBool(false));
            else
                deleteInstrumentProfile(ws_.root(), body["id"].asString());
            out = instrumentCatalog(ws_.root());
        } else if (get && path == "/api/snippets") {
            // Les extraits de code de l'utilisateur, et ce que retiennent les champs d'un en-tête de fichier.
            out = snippetStore();
        } else if (post && startsWith(path, "/api/snippets/")) {
            if (path == "/api/snippets/save") saveSnippet(body["snippet"], body["was"].asString());
            else if (path == "/api/snippets/delete") deleteSnippet(body["name"].asString());
            else if (path == "/api/snippets/values") keepSnippetValues(body["values"]);
            else fail(404, "route inconnue : " + path);
            out = snippetStore();
        } else if (get && path == "/api/own") {
            // Les éléments d'IHM que l'utilisateur garde dans ce workspace.
            out = ownElements(ws_.root());
        } else if (get && path == "/api/own/element") {
            out = ownElement(ws_.root(), req.param("name"));
        } else if (post && path == "/api/own/save") {
            bool conflict = false;
            try {
                out = saveOwnElement(ws_.root(), body["element"], body["was"].asString(), body["digest"].asString(), conflict);
            } catch (const JsonError& e) {
                fail(conflict ? 409 : 400, e.what());
            }
        } else if (post && path == "/api/own/delete") {
            if (!ws_.deleteOwnElement(body["name"].asString(), err)) fail(400, err);
        } else if (get && path == "/api/blocks") {
            Project p;
            if (!ws_.load(req.param("project"), p, err)) fail(404, err);
            out = p.blocks.toJson();
            // Les noms qu'une broche de nœud de code ne peut pas porter : l'éditeur les refuse dès la saisie.
            Json reserved = Json::array();
            for (const std::string& word : cppReservedWords()) reserved.push(Json(word));
            out.set("reserved", reserved);
        } else if (get && path == "/api/elements") {
            // La table des éléments d'une IHM, telle qu'elle est écrite : la fiche d'un élément y lit ses réglages.
            const std::string text = elementTableText();
            if (text.empty()) fail(500, "ressource interne manquante : ihm.elements.json");
            res.body = text;
            return;
        } else if (get && path == "/api/vi") {
            std::string text;
            if (!ws_.readVi(req.param("project"), req.param("vi"), text, err)) fail(404, err);
            res.body = text;
            return;
        } else if (post && path == "/api/vi/save") {
            if (!ws_.saveVi(body["project"].asString(), body["vi"].asString(), body["data"], err)) fail(400, err);
        } else if (post && path == "/api/vi/create") {
            if (!ws_.createVi(body["project"].asString(), body["vi"].asString(), err, body["role"].asString("method"))) fail(400, err);
        } else if (post && path == "/api/vi/delete") {
            if (!ws_.deleteVi(body["project"].asString(), body["vi"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/vi/duplicate") {
            if (!ws_.duplicateVi(body["project"].asString(), body["vi"].asString(), body["newName"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/vi/rename") {
            // Une méthode emmène ses redéfinitions (0.44) : leurs anciennes et leurs nouvelles clés, pour les onglets ouverts.
            std::vector<std::pair<std::string, std::string>> moved;
            if (!ws_.renameVi(body["project"].asString(), body["vi"].asString(), body["newName"].asString(), err, &moved)) fail(400, err);
            Json mj = Json::object();
            for (const auto& m : moved) mj.set(m.first, m.second);
            out.set("moved", mj);
        } else if (post && path == "/api/project/create") {
            // Un projet qui arrive dans le workspace devient le projet actif : c'est lui que l'on va essayer.
            // kind : « cpp » ou « c » pour un projet purement textuel, qui peut produire autre chose qu'un programme (output) ; ihm :
            // un programme textuel qui naît avec son IHM.
            const std::string name = body["name"].asString();
            if (!ws_.createProject(name, err, body["kind"].asString(), body["output"].asString("exe"), body["ihm"].asBool(false)) || !ws_.setActiveProject(name, err)) fail(400, err);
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
        } else if (post && path == "/api/reveal") {
            // Montre dans l'explorateur de fichiers le workspace, un de ses projets ou sa corbeille.
            const std::string what = body["what"].asString();
            fs::path dir = ws_.root();
            if (what == "project" || what == "bin" || what == "dll" || what == "code" || what == "view") {
                const std::string name = body["project"].asString();
                if (!ws_.hasProject(name)) fail(404, "Projet introuvable : « " + name + " ».");
                dir = ws_.projectDir(name);
                if (what == "view") {   // le dossier de sa vue web, où sa page s'écrit : celui que le projet a choisi, s'il existe
                    Project p;
                    std::error_code ec;
                    if (!ws_.load(name, p, err) || !p.hasView() || !fs::is_directory(p.view.dir, ec)) fail(404, "Le projet « " + name + " » n'a pas d'IHM à lui.");
                    dir = p.view.dir;
                } else if (what == "bin") {   // ce que sa dernière compilation a produit ; rien encore : le projet
                    std::error_code ec;
                    if (fs::is_directory(dir / "build" / "bin", ec)) dir = dir / "build" / "bin";
                } else if (what != "project") {   // le dossier de ses bibliothèques (0.49) ou de ses fichiers libres, créé au besoin
                    dir /= what == "dll" ? kDllDir : kCodeDir;
                    std::error_code ec;
                    fs::create_directories(dir, ec);
                }
            } else if (what == "trash") {
                dir = ws_.trashDir();
                std::error_code ec;
                fs::create_directories(dir, ec);   // vide, elle s'ouvre quand même
            } else if (what == "own") {   // celui de ses éléments d'IHM
                dir = ownElementsDir(ws_.root());
                std::error_code ec;
                fs::create_directories(dir, ec);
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
            // La session de la console des instruments (0.30) appartient au workspace : elle se ferme avec lui.
            std::unique_lock<std::mutex> consoleLock(consoleMu_, std::try_to_lock);
            if (!consoleLock.owns_lock()) fail(409, "Une opération de la console des instruments est en cours : attendez qu'elle finisse.");
            Workspace next(dir);
            if (!next.ensureExists(err, false)) fail(400, "I" + err.substr(1) + ".");
            const fs::path previous = ws_.root();
            console_.close();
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
        } else if (post && path == "/api/project/types") {
            // Ce que la liste a fait bouger (0.43) : les accesseurs renommés ou réécrits, que l'éditeur rouvre.
            Json moved = Json::object();
            if (!ws_.setTypes(body["project"].asString(), body["types"], err, &moved)) fail(400, err);
            out.set("accessors", moved);
        } else if (get && path == "/api/library") {
            // Une bibliothèque (0.49), pour sa page : sa définition, son en-tête, ce que ses fonctions deviennent.
            Project p;
            if (!ws_.load(req.param("project"), p, err)) fail(404, err);
            const std::string name = req.param("name");
            const DllLibrary* found = nullptr;
            for (const std::shared_ptr<const DllLibrary>& lib : p.libraries)
                if (lib->def.name == name) found = lib.get();
            if (!found) fail(404, "Le projet n'a pas de bibliothèque « " + name + " ».");
            out = libraryJson(*found, true);
        } else if (post && (path == "/api/library/check" || path == "/api/library/save")) {
            // Ce que deviendrait la bibliothèque avec cette définition et cet en-tête (check), ou leur enregistrement (save) :
            // dans les deux cas, ce que la page montre ensuite.
            const std::string project = body["project"].asString();
            const std::string name = body["name"].asString();
            const std::string header = body["header"].asString();
            if (path == "/api/library/save") {
                if (job_.running()) fail(409, "Arrêtez d'abord la compilation ou le programme en cours.");
                if (!ws_.saveLibrary(project, name, body["definition"], body.has("header") ? &header : nullptr, err)) fail(400, err);
            }
            Project p;
            if (!ws_.load(project, p, err)) fail(404, err);
            DllLibraryDef def;
            if (!readLibraryDef(body["definition"], name, def, err)) fail(400, "Définition de la bibliothèque illisible : " + err + ".");
            std::vector<std::string> taken;
            for (const TypeDef& t : p.types)
                if (t.library != name) taken.push_back(t.name);
            std::string text = header;
            bool found = body.has("header");
            if (!found) found = readFile(ws_.projectDir(project) / kDllDir / toPath(def.header), text);
            const std::shared_ptr<DllLibrary> lib = buildLibrary(def, text, found, ws_.projectDir(project) / kDllDir, taken, p.options.bits);
            out = libraryJson(*lib, true);
        } else if (post && path == "/api/library/create") {
            if (!ws_.createLibrary(body["project"].asString(), body["name"].asString(), body["file"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/library/delete") {
            if (job_.running()) fail(409, "Arrêtez d'abord la compilation ou le programme en cours.");
            if (!ws_.deleteLibrary(body["project"].asString(), body["name"].asString(), err)) fail(400, err);
        } else if (get && path == "/api/code") {
            // Un fichier C ou C++ libre : son texte, et l'empreinte à rendre pour l'enregistrer.
            std::string text, digest;
            if (!ws_.readCode(req.param("project"), req.param("name"), text, digest, err)) fail(400, err);
            out.set("text", text);
            out.set("digest", digest);
        } else if (post && path == "/api/code/save") {
            std::string digest = body["digest"].asString();
            bool conflict = false;
            if (!ws_.saveCode(body["project"].asString(), body["name"].asString(), body["text"].asString(), digest, conflict, err)) fail(conflict ? 409 : 400, err);
            out.set("digest", digest);
        } else if (post && path == "/api/code/create") {
            const std::string text = body["text"].asString();
            if (!ws_.createCode(body["project"].asString(), body["name"].asString(), body.has("text") ? &text : nullptr, err)) fail(400, err);
        } else if (post && path == "/api/code/rename") {
            // Un fichier, ou un dossier (folder) ; un autre dossier dans le nouveau nom le déplace.
            const std::string project = body["project"].asString(), name = body["name"].asString(), newName = body["newName"].asString();
            if (!(body["folder"].asBool(false) ? ws_.renameCodeFolder(project, name, newName, err) : ws_.renameCode(project, name, newName, err))) fail(400, err);
        } else if (post && path == "/api/code/delete") {
            const std::string project = body["project"].asString(), name = body["name"].asString();
            if (!(body["folder"].asBool(false) ? ws_.deleteCodeFolder(project, name, err) : ws_.deleteCode(project, name, err))) fail(400, err);
        } else if (post && path == "/api/code/folder") {
            if (!ws_.createCodeFolder(body["project"].asString(), body["name"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/code/exclude") {
            if (!ws_.setExcluded(body["project"].asString(), body["name"].asString(), body["excluded"].asBool(true), err)) fail(400, err);
        } else if (get && path == "/api/code/texts") {
            // Le texte de chaque fichier du projet, pour y chercher et y trouver une définition. Ce que l'éditeur n'ouvrirait pas
            // (trop long, pas en UTF-8) n'y est pas.
            const std::string project = req.param("project");
            Project p;
            if (!ws_.load(project, p, err)) fail(404, err);
            Json files = Json::array();
            std::size_t total = 0;
            for (const CodeFile& file : p.codeFiles) {
                std::string text, digest, ignored;
                if (total > kMaxTexts || !ws_.readCode(project, file.name, text, digest, ignored)) continue;
                total += text.size();
                Json fj = Json::object();
                fj.set("name", file.name);
                fj.set("text", text);
                fj.set("digest", digest);
                files.push(fj);
            }
            out.set("files", files);
            out.set("complete", total <= kMaxTexts);
        } else if (post && path == "/api/class/accessor") {
            // Le getter ou le setter d'un attribut (0.43), créé d'un clic sur la carte de la classe.
            const std::string kind = body["kind"].asString();
            if (kind != "get" && kind != "set") fail(400, "Accesseur inconnu : « " + kind + " » (« get » ou « set »).");
            std::string name;
            if (!ws_.createAccessor(body["project"].asString(), body["cls"].asString(), body["field"].asString(), kind == "set", name, err)) fail(400, err);
            out.set("name", name);
        } else if (post && path == "/api/vi/overload") {
            // Une surcharge du VI ou de la méthode (0.45), ou un autre constructeur : sa clé.
            std::string name;
            if (!ws_.createOverload(body["project"].asString(), body["vi"].asString(), name, err)) fail(400, err);
            out.set("name", name);
        } else if (post && path == "/api/class/operator") {
            // Un opérateur de la classe (0.46), ajouté d'un clic : sa clé.
            std::string name;
            if (!ws_.createOperator(body["project"].asString(), body["cls"].asString(), body["op"].asString(), name, err)) fail(400, err);
            out.set("name", name);
        } else if (post && path == "/api/class/override") {
            // Une méthode héritée, redéfinie d'un clic sur la carte de la classe (0.44).
            if (!ws_.createOverride(body["project"].asString(), body["cls"].asString(), body["method"].asString(), err)) fail(400, err);
            out.set("name", body["method"].asString());
        } else if (post && path == "/api/project/standard") {
            if (!ws_.setStandard(body["project"].asString(), body["standard"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/project/output") {
            if (!ws_.setOutput(body["project"].asString(), body["type"].asString(), err)) fail(400, err);
        } else if (post && path == "/api/project/options") {
            // Une ou plusieurs options du projet (options.h) : { "build.debug.optimize": "g", "run.args": null }.
            if (!ws_.setOptions(body["project"].asString(), body["set"], err)) fail(400, err);
        } else if (get && path == "/api/project/options") {
            // Où en est le projet, pour la page de ses options : ce qu'il produit, ce qu'« Exécuter » lancerait, ce qui manque à
            // ses options et, si on les demande (« commands »), les lignes de commande d'un mode.
            Project p;
            if (!ws_.load(req.param("project"), p, err)) fail(404, err);
            const bool debug = req.param("debug").empty() ? ws_.settings()["debug"].asBool(false) : req.param("debug") == "1";
            std::string missing;
            const Toolchain toolchain = projectToolchain(p, std::string(), &missing);
            out = optionsReport(p, debug, missing.empty() ? &toolchain : nullptr, missing, req.param("commands") == "1");
        } else if (post && path == "/api/project/clean") {
            if (job_.running()) fail(409, "Une compilation ou une exécution est en cours : arrêtez-la d'abord.");
            Project p;
            if (!ws_.load(body["project"].asString(), p, err)) fail(404, err);
            int removed = 0;
            std::vector<std::string> kept;
            if (!cleanProject(p, removed, kept, err)) fail(409, err);
            Json names = Json::array();
            for (const std::string& name : kept) names.push(Json(name));
            out.set("removed", removed);
            out.set("kept", names);
        } else if (post && path == "/api/project/export") {
            if (!ws_.setExported(body["project"].asString(), body["vi"].asString(), body["exported"].asBool(true), err)) fail(400, err);
        } else if (post && path == "/api/project/ihm") {
            // L'IHM du programme : aucune, la face-avant du VI principal, ou la vue web du projet. « rewritten » : le VI
            // principal a été réécrit (sa face-avant dit si elle est l'IHM), l'éditeur le relit.
            bool rewritten = false;
            std::string created;   // le dossier de la vue web, quand il vient d'être créé avec sa page de départ
            if (!ws_.setIhm(body["project"].asString(), body["kind"].asString(), err, &rewritten, &created)) fail(400, err);
            out.set("rewritten", rewritten);
            if (!created.empty()) out.set("created", created);
        } else if (get && path == "/api/view") {
            // La vue web du projet, pour l'éditeur visuel : son modèle, ses fichiers, l'empreinte à rendre pour l'enregistrer.
            if (!ws_.readView(req.param("project"), out, err)) fail(404, err);
        } else if (post && path == "/api/view/save") {
            std::string digest = body["digest"].asString();
            bool conflict = false;
            if (!ws_.saveView(body["project"].asString(), body["model"], digest, conflict, err)) fail(conflict ? 409 : 400, err);
            out.set("digest", digest);
        } else if (post && path == "/api/view/page") {
            // La page de départ d'une vue qu'on choisit d'écrire à la main : index.html, s'il n'y est pas déjà.
            bool created = false;
            if (!ws_.viewPage(body["project"].asString(), created, err)) fail(400, err);
            out.set("created", created);
        } else if (get && path == "/api/view/text") {
            // Un texte du dossier de la vue (sa feuille de style, son script, sa page) : son texte, vide s'il n'est pas encore
            // écrit, et l'empreinte à rendre pour l'enregistrer.
            std::string text, digest;
            bool present = false;
            if (!ws_.readViewText(req.param("project"), req.param("name"), text, digest, present, err)) fail(400, err);
            out.set("text", text);
            out.set("digest", digest);
            out.set("present", present);
        } else if (post && path == "/api/view/text") {
            std::string digest = body["digest"].asString();
            bool conflict = false;
            if (!ws_.saveViewText(body["project"].asString(), body["name"].asString(), body["text"].asString(), digest, body["force"].asBool(), conflict, err))
                fail(conflict ? 409 : 400, err);
            out.set("digest", digest);
        } else if (post && path == "/api/view/preview") {
            // L'aperçu de la vue : ce que le programme servirait, à l'adresse rendue. L'éditeur est celui qui le demande.
            out = startPreview(body, "http://" + req.header("host"));
        } else if (post && path == "/api/frame") {
            out = openFrame(body);   // la page d'un cadre web
        } else if (post && path == "/api/settings") {
            Json s = ws_.settings();
            if (body.has("toolchain")) s.set("toolchain", body["toolchain"].asString());
            if (body.has("debug")) s.set("debug", body["debug"].asBool());
            if (body.has("gates")) s.set("gates", body["gates"].asBool());   // blocs booléens en portes logiques (0.23)
            if (!ws_.saveSettings(s, err)) fail(400, err);
            out.set("settings", s);
        } else if (post && path == "/api/prefs") {
            // Les préférences de l'utilisateur : celles que la requête nomme changent, les autres restent.
            if (!saveUserPrefs(body, err)) fail(400, err);
            out.set("prefs", userPrefs());
        } else if (post && path == "/api/toolchains/refresh") {
            toolchains_ = detectToolchains();
            byBits_.clear();
            Json tcs = Json::array();
            for (const Toolchain& t : toolchains_) tcs.push(t.toJson());
            out.set("toolchains", tcs);
        } else if (post && path == "/api/check") {
            Project p;
            loadWithOverrides(body["project"].asString(), body["overrides"], p, body["view"]);
            // Les sources ouvertes et modifiées sans être enregistrées : une fonction qu'on vient d'y écrire est là.
            for (const Json::Member& m : body["texts"].members()) p.drafts[m.first] = m.second.asString();
            out = analyzeProject(p).toJson();
            // L'IHM d'un projet textuel : les constantes de ses éléments, où sont les fonctions qu'elle appelle.
            if (p.text && p.hasView()) out.set("ui", codeUiJson(codeUi(p)));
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
            if (body["types"].asBool(false)) {
                // Les deux fichiers des types du projet, pour la page qui les déclare (0.38).
                Json files = Json::array();
                for (const GeneratedFile& f : generateTypes(p, analysis)) {
                    Json fj = Json::object();
                    fj.set("name", f.name);
                    fj.set("content", f.content);
                    files.push(fj);
                }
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
                if (vi == p.mainVi && !p.isLibrary()) generated.push_back(generateMain(p, analysis, vi));
                // Un membre de classe (0.41) : sa classe se déclare dans fl_types.h, que l'onglet montre après lui.
                if (p.vis.at(vi).isMember() && analysis.typesOk)
                    for (GeneratedFile& f : generateTypes(p, analysis))
                        if (f.name == "fl_types.h") generated.push_back(std::move(f));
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
                const Toolchain toolchain = projectToolchain(p, body["toolchain"].asString());
                JobOrder order;
                order.run = body["run"].asBool(false);
                order.force = body["force"].asBool(false);
                if (body["args"].isArray()) {
                    order.args.emplace();
                    for (const Json& a : body["args"].items()) order.args->push_back(a.asString());
                }
                order.env = debugEnv(p, build, order.run, body["pause"].asBool(false));
                order.again = [p, debug](PreparedBuild& fresh, std::string& why) { return prepareAgain(p, debug, fresh, why); };
                const int job = job_.start(build, toolchain, order);
                if (!order.env.empty()) debug_.started(job);
                out.set("job", job);
                out.set("toolchain", toolchain.name);
            }
        } else if (post && path == "/api/face/run") {
            // Exécuter un VI seul, depuis sa face-avant (0.59) : son programme (build/bin/face_<VI>) est compilé s'il le
            // faut, puis lancé avec le dossier de l'exécution, où init.json donne le jeton, les valeurs de ses commandes et
            // les indicateurs à tracer.
            if (job_.running()) fail(409, "Une compilation ou une exécution est déjà en cours.");
            Project p;
            if (!ws_.load(body["project"].asString(), p, err)) fail(404, err);
            if (p.text) fail(400, "Un projet textuel n'a pas de VI : il s'exécute tout entier.");
            const std::string vi = body["vi"].asString();
            const ProjectAnalysis analysis = analyzeProject(p);
            const bool debug = body.has("debug") ? body["debug"].asBool() : ws_.settings()["debug"].asBool(false);
            PreparedBuild build;
            if (!prepareBuild(p, analysis, debug, build, err, vi)) {
                out.set("ok", false);
                out.set("error", err);
                out.set("diagnostics", analysis.toJson()["diagnostics"]);
            } else {
                const std::string relative = faceRunDir(build);
                const fs::path dir = p.dir / toPath(relative);
                std::error_code ec;
                fs::create_directories(dir, ec);
                fs::remove(dir / "port", ec);
                fs::remove(dir / "final.json", ec);
                // Les images de l'exécution d'avant (« v2.image ») : elles ne sont pas de celle-ci.
                std::vector<fs::path> pictures;
                for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec))
                    if (it->path().extension() == ".image") pictures.push_back(it->path());
                for (const fs::path& picture : pictures) fs::remove(picture, ec);
                Json init = Json::object();
                const std::string token = freshToken();
                init.set("token", token);
                init.set("values", body["values"].isObject() ? body["values"] : Json::object());
                init.set("latched", body["latched"].isArray() ? body["latched"] : Json::array());
                // Les indicateurs dont le programme garde chaque écriture (0.60, un graphe déroulant) : { identifiant : longueur }.
                init.set("traced", body["traced"].isObject() ? body["traced"] : Json::object());
                // Les boîtes de dialogue du VI (0.61) : la page dit qu'elle sait les montrer ; sinon elles passent par la console.
                if (body["dialogs"].asBool(false)) init.set("dialogs", Json(true));
                if (!writeFile(dir / "init.json", init.dump(), &err)) fail(500, err);
                const Toolchain toolchain = projectToolchain(p, body["toolchain"].asString());
                JobOrder order;
                order.run = true;
                order.force = body["force"].asBool(false);
                order.args = std::vector<std::string>{"--filaire-face=" + relative};
                order.env = debugEnv(p, build, true, body["pause"].asBool(false));
                order.again = [p, debug, vi](PreparedBuild& fresh, std::string& why) { return prepareAgain(p, debug, fresh, why, vi); };
                const int job = job_.start(build, toolchain, order);
                if (!order.env.empty()) debug_.started(job);
                {
                    std::lock_guard<std::mutex> faceLock(faceMu_);
                    face_ = FaceRun();
                    face_.project = p.name;
                    face_.vi = vi;
                    face_.dir = dir;
                    face_.token = token;
                    face_.job = job;
                }
                out.set("job", job);
                out.set("toolchain", toolchain.name);
            }
        } else {
            fail(404, "route inconnue : " + path);
        }
        res.body = out.dump();
    }

    // Un jeton neuf : trente-deux chiffres hexadécimaux.
    static std::string freshToken()
    {
        std::random_device rd;
        std::mt19937_64 gen(static_cast<unsigned long long>(rd()) ^
                            static_cast<unsigned long long>(std::chrono::steady_clock::now().time_since_epoch().count()) ^
                            (static_cast<unsigned long long>(rd()) << 32));
        static const char hex[] = "0123456789abcdef";
        std::string token;
        for (int i = 0; i < 32; ++i) token.push_back(hex[gen() & 15]);
        return token;
    }

    // Un programme compilé avec « Débogage » se débogue sur ses diagrammes : ce qu'il doit trouver dans son environnement — ou
    // celui de son programme cible, pour une bibliothèque. pause : il s'arrête au premier bloc. Rien pour un programme compilé
    // sans, ou que l'on ne lance pas.
    std::vector<std::pair<std::string, std::string>> debugEnv(const Project& p, const PreparedBuild& build, bool run, bool pause)
    {
        std::vector<std::pair<std::string, std::string>> env;
        std::string err;
        const bool launched = run && (build.request.output == "exe" || !build.options.program.empty());
        if (launched && build.generated.debug && !debug_.prepare(p.name, p.dir, build.request.exeName, freshToken(), pause, env, err)) fail(500, err);
        return env;
    }

    // Les demandes de l'éditeur à propos du programme qu'il débogue. L'état attend un changement, dix secondes au plus.
    //     GET  /api/debug/marks?project=…                    ses points d'arrêt et ses sondes
    //     POST /api/debug/marks { project, breaks, probes }  les mêmes, changés : gardés, et dits au programme
    //     GET  /api/debug/state?since=…                      où il en est
    //     POST /api/debug/do { what, thread }                continue, pause, into, over, out
    //     POST /api/debug/value { vi, wire, thread, level }  la dernière valeur passée dans un fil
    Json debugApi(const HttpRequest& req, const std::string& what)
    {
        const bool post = req.method == "POST";
        if (!post && what == "state") {
            const std::string since = req.param("since");
            if (since.size() > 40 || since.find_first_not_of("0123456789.") != std::string::npos) fail(400, "« since » n'est pas un nombre");
            const bool running = job_.running();
            return debug_.state(since, job_.id(), running);
        }
        const Json body = post ? Json::parse(req.body.empty() ? "{}" : req.body) : Json::object();
        // Un champ d'une demande au programme : une ligne de champs séparés par des tabulations.
        const auto field = [&](const char* key) {
            const std::string text = body[key].isNumber() ? std::to_string(body[key].asInt()) : body[key].asString();
            if (text.find_first_of("\t\r\n") != std::string::npos) fail(400, std::string("« ") + key + " » n'est pas un nom");
            return text;
        };
        if (what == "marks") {
            const std::string project = post ? body["project"].asString() : req.param("project");
            Json marks;
            {
                std::lock_guard<std::mutex> lock(mu_);
                std::string err;
                if (!ws_.hasProject(project)) fail(404, "Projet introuvable : « " + project + " ».");
                if (post && !saveDebugMarks(ws_.projectDir(project), body, err)) fail(500, err);
                marks = ws_.debugMarks(project);
            }
            if (post) debug_.marksChanged(project, marks, job_.id());
            return marks;
        }
        if (post && what == "do") return debug_.ask("/do", field("what") + (body.has("thread") ? "\t" + field("thread") : std::string()), job_.id());
        if (post && what == "value") {
            const std::string where = body.has("thread") ? "\t" + field("thread") + "\t" + field("level") : std::string();
            return debug_.ask("/value", field("vi") + "\t" + field("wire") + where, job_.id());
        }
        fail(404, "route inconnue : " + req.path);
    }

    // L'exécution d'un VI depuis sa face-avant (0.59) : la tâche qui le compile et le lance, le dossier de l'exécution, le
    // jeton que le programme attend, et le port de son serveur local, une fois qu'il l'a écrit.
    struct FaceRun {
        std::string project;
        std::string vi;
        fs::path dir;
        std::string token;
        int job = 0;
        int port = 0;
    };

    // L'exécution en cours, son port lu dans le dossier dès que le programme l'a écrit ; job vaut zéro s'il n'y en a pas, ou
    // si une autre tâche (une compilation, le programme du projet) a pris sa place.
    FaceRun faceNow()
    {
        std::lock_guard<std::mutex> lock(faceMu_);
        if (face_.job == 0 || face_.job != job_.id()) return FaceRun();
        if (face_.port == 0) {
            std::string text;
            if (readFile(face_.dir / "port", text)) face_.port = std::atoi(text.c_str());
        }
        return face_;
    }

    // Ce qui a changé sur la face-avant depuis la version « since » : la réponse du programme, telle quelle. Tant qu'il n'a
    // pas ouvert son serveur (il se compile), ou quand il ne répond plus (il a fini, on l'a arrêté) : « waiting », et
    // « active » dit si sa tâche court encore.
    Json faceState(const std::string& since)
    {
        const FaceRun face = faceNow();
        Json out = Json::object();
        out.set("waiting", true);
        out.set("active", face.job != 0 && job_.running());
        if (face.job == 0) return out;
        if (since.size() > 19 || since.find_first_not_of("0123456789") != std::string::npos) fail(400, "« since » n'est pas un nombre");
        int status = 0;
        std::string body;
        if (face.port > 0 && localRequest(face.port, "GET", "/state?since=" + (since.empty() ? std::string("0") : since) + "&t=" + face.token, "", 25, status, body) &&
            status == 200) {
            try {
                return Json::parse(body);
            } catch (const JsonError&) {
                // Une réponse qui n'est pas du JSON : comme pas de réponse.
            }
        }
        // Le programme a fini : ses dernières valeurs sont dans le dossier de l'exécution. Un VI qui ne fait qu'un calcul finit
        // souvent avant que la page ait demandé son état.
        const auto lastState = [&](Json& state) {
            std::string last;
            if (!readFile(face.dir / "final.json", last)) return false;
            try {
                state = Json::parse(last);
                return true;
            } catch (const JsonError&) {
                return false;   // illisible : comme s'il n'y était pas
            }
        };
        Json state;
        if (lastState(state)) return state;
        // Rien à lire pour l'instant : la page redemandera, sans s'emballer.
        std::this_thread::sleep_for(std::chrono::milliseconds(80));
        // Le programme a pu finir pendant cette attente : il a écrit ses dernières valeurs avant de sortir. Les rendre
        // maintenant, plutôt que de dire à la page qu'une tâche finie n'a rien laissé.
        const bool active = job_.running();
        if (!active && lastState(state)) return state;
        out.set("active", active);
        if (!active) {
            // La tâche a fini sans rien laisser. Le programme est-il parti ? L'a-t-on arrêté ? Sinon il s'est arrêté de lui-même
            // avant d'avoir ouvert sa face-avant, et son code de sortie le dit : la page le montrera.
            bool ran = false;
            bool stopped = false;
            int exitCode = 0;
            job_.outcome(ran, stopped, exitCode);
            out.set("ran", ran);
            out.set("stopped", stopped);
            out.set("exitCode", exitCode);
        }
        return out;
    }

    // Règle une commande de la face-avant : la demande de la page, relayée au programme, et sa réponse.
    Json faceSet(const std::string& request)
    {
        return facePost("/set", request, "Le programme ne tourne pas : la valeur sera donnée à la prochaine exécution.");
    }

    // Les pixels de l'image que porte une variable du VI exécuté : sa largeur, sa hauteur, puis quatre octets par pixel (/picture,
    // resources/panel_transport.h). Le programme les donne, k fois plus petite si on le demande ; quand il a fini, ceux qu'il a
    // laissés dans le dossier de l'exécution, entiers. Ni l'un ni l'autre — un VI relancé, qui n'a encore rien écrit — : une image
    // vide, 0 × 0.
    std::string facePicture(const std::string& id, const std::string& k)
    {
        static const char kPlain[] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_";
        if (id.empty() || id.size() > 64 || id.find_first_not_of(kPlain) != std::string::npos) fail(400, "Quelle image ? « id » nomme la variable qui la porte.");
        if (k.size() > 5 || k.find_first_not_of("0123456789") != std::string::npos) fail(400, "« k » n'est pas un nombre");
        const FaceRun face = faceNow();
        int status = 0;
        std::string body;
        if (face.port > 0 && localRequest(face.port, "GET", "/picture?id=" + id + "&k=" + (k.empty() ? std::string("1") : k) + "&t=" + face.token, "", 10, status, body) &&
            status == 200)
            return body;
        if (face.job != 0 && readFile(face.dir / (id + ".image"), body)) return body;
        return std::string(8, '\0');
    }

    // Répond à une boîte de dialogue du VI (0.61) : la réponse de la page, relayée au programme.
    Json faceAnswer(const std::string& request)
    {
        return facePost("/answer", request, "Le programme ne tourne plus : sa boîte de dialogue n'attend plus de réponse.");
    }

    // Une demande de la page pour le programme du VI exécuté, et sa réponse. « idle » : il ne tourne pas.
    Json facePost(const std::string& route, const std::string& request, const char* idle)
    {
        const FaceRun face = faceNow();
        Json out = Json::object();
        out.set("ok", false);
        int status = 0;
        std::string body;
        if (face.job == 0 || face.port == 0 || !localRequest(face.port, "POST", route + "?t=" + face.token, request, 10, status, body)) {
            out.set("error", idle);
            out.set("idle", true);
            return out;
        }
        try {
            return Json::parse(body);
        } catch (const JsonError&) {
            out.set("error", "Le programme a répondu autre chose que du JSON.");
            return out;
        }
    }

    Workspace ws_;
    std::vector<Toolchain> toolchains_;
    std::map<std::string, Toolchain> byBits_;   // ceux des projets qui disent leur architecture (projectToolchain)
    std::shared_ptr<Presence> presence_;   // non nul quand l'outil s'arrête avec la dernière page (voir Presence)
    std::string token_;
    int port_ = 0;
    std::mutex mu_;
    JobRunner job_;
    DebugRun debug_;                 // le programme que l'on débogue ; il a son verrou
    std::mutex faceMu_;              // l'exécution d'un VI depuis sa face-avant (0.59)
    FaceRun face_;
    std::mutex consoleMu_;           // la console des instruments (0.30) : une opération à la fois
    InstrumentConsole console_;
    std::mutex previewMu_;                       // l'aperçu d'une vue web : ce qui est servi, et son adresse
    std::shared_ptr<const Preview> preview_;     // l'aperçu en cours ; le dernier demandé remplace le précédent
    std::unique_ptr<HttpServer> previewServer_;  // son adresse, ouverte à la première demande
    std::thread previewThread_;                  // la boucle qui l'écoute
    int previewPort_ = 0;                        // son port, et le nombre de ses adresses (0 : 127.0.0.1 seulement) :
    int previewSites_ = 0;                       //   écrits une fois, avant que la boucle parte
    unsigned previewRank_ = 0;                   // le rang du prochain aperçu, qui lui donne son adresse (sous previewMu_)
    std::mutex framesMu_;                        // les pages des cadres web : leur adresse, ouverte à la première demande
    std::unique_ptr<frame::Server> frames_;
    std::map<std::string, std::string> framesPlaces_;        // le dossier d'un projet -> son lieu
    std::pair<std::string, std::string> framesPreview_;      // la clé de l'aperçu -> le sien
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
