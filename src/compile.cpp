// compile.cpp — voir compile.h.
#include "compile.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <set>
#include <system_error>
#include <thread>
#include <vector>

#include "json.h"
#include "process.h"
#include "util.h"

namespace fl {

namespace {

// La marque d'une compilation réussie : <projet>/build/compilation.json.
// La marque d'un objet, à côté de lui : vi_Main.o.filaire.
const char* const kObjectMark = ".filaire";
const std::size_t kMaxStampOutput = 512 * 1024;   // ce qu'on garde de la sortie du compilateur

// Deux hachages de 64 bits qui avancent ensemble (FNV-1a, et un mélange multiplicatif) : 128 bits,
// bien assez pour dire que deux jeux de fichiers sont les mêmes.
struct Digest {
    std::uint64_t a = 1469598103934665603ull;
    std::uint64_t b = 0x9E3779B97F4A7C15ull;

    void add(const std::string& bytes)
    {
        for (const char ch : bytes) {
            const std::uint64_t c = static_cast<unsigned char>(ch);
            a = (a ^ c) * 1099511628211ull;
            b = (b + c + 1) * 0xD6E8FEB86659FD93ull;
            b ^= b >> 32;
        }
    }

    // Un champ et sa longueur : « ab » puis « c » ne se confond pas avec « a » puis « bc ».
    void field(const std::string& bytes)
    {
        add(std::to_string(bytes.size()));
        add(":");
        add(bytes);
    }

    std::string hex() const
    {
        char text[40];
        std::snprintf(text, sizeof text, "%016llx%016llx", static_cast<unsigned long long>(a), static_cast<unsigned long long>(b));
        return text;
    }
};

// L'empreinte d'un fichier ; vide s'il ne se lit pas.
std::string fileDigest(const fs::path& path)
{
    std::string content;
    if (!readFile(path, content)) return std::string();
    Digest d;
    d.field(content);
    return d.hex();
}

// Un fichier tout juste écrit peut être tenu un instant par un antivirus : quelques essais.
std::string freshDigest(const fs::path& path)
{
    std::string digest = fileDigest(path);
    for (int attempt = 0; digest.empty() && attempt < 10; ++attempt) {
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        digest = fileDigest(path);
    }
    return digest;
}

void toolchainFields(Digest& d, const Toolchain& toolchain)
{
    // Le compilateur : le même chemin peut mener, sur deux machines, à deux compilateurs.
    d.field(toolchain.id);
    d.field(toolchain.name);
    d.field(toolchain.target);
    d.field(toolchain.exe);
    d.field(toolchain.binDir);
}

void commandFields(Digest& d, const Command& c)
{
    d.field(c.exe);
    for (const std::string& a : c.args) d.field(a);
    d.field(c.shellLine);
}

// « gen/../blocs/x.h » : sans ses « . » ni ses « .. », pour qu'un fichier n'ait qu'un nom.
std::string normalized(const std::string& path)
{
    return fromPath(toPath(path).lexically_normal());
}

// Les fichiers du projet que lit une compilation, nommés comme le compilateur les voit depuis le dossier de
// build : « gen/vi_Main.h » (le code généré, que l'on a en mémoire), « ../blocs/filtre.h » (les blocs C++,
// sur le disque).
class Inputs {
public:
    explicit Inputs(const PreparedBuild& build) : build_(build)
    {
        for (const GeneratedFile& f : build.generated.files) generated_["gen/" + f.name] = &f.content;
    }

    // Le contenu du fichier ; nul s'il n'existe pas.
    const std::string* content(const std::string& path)
    {
        const auto g = generated_.find(path);
        if (g != generated_.end()) return g->second;
        if (startsWith(path, "gen/")) return nullptr;   // build/gen ne contient que ce qui vient d'être généré
        auto it = disk_.find(path);
        if (it == disk_.end()) {
            Entry e;
            std::error_code ec;
            const fs::path file = build_.request.buildDir / toPath(path);
            e.present = fs::is_regular_file(file, ec) && readFile(file, e.text);
            it = disk_.emplace(path, std::move(e)).first;
        }
        return it->second.present ? &it->second.text : nullptr;
    }

    // Ce source et ce qu'il inclut du projet, de proche en proche : lui d'abord, le reste dans l'ordre des noms. more : des
    // dossiers d'en-têtes de plus, pour ce source-là — ceux d'une bibliothèque tierce, dont les fichiers comptent alors
    // comme ceux du projet.
    std::vector<std::string> closure(const std::string& source, const std::vector<std::string>& more = {})
    {
        std::set<std::string> seen;
        std::vector<std::string> todo{normalized(source)};
        while (!todo.empty()) {
            const std::string file = todo.back();
            todo.pop_back();
            if (!seen.insert(file).second) continue;
            const std::string* text = content(file);
            if (!text) continue;
            for (const std::string& name : includesOf(file, *text, more))
                if (!seen.count(name)) todo.push_back(name);
        }
        std::vector<std::string> out{normalized(source)};
        for (const std::string& f : seen)
            if (f != out[0]) out.push_back(f);
        return out;
    }

private:
    struct Entry {
        bool present = false;
        std::string text;
    };

    // Les fichiers du projet que ce texte inclut par #include "…" : cherchés à côté de lui, puis dans les
    // dossiers d'en-têtes de la compilation. Ce qui est sous #if compte aussi : au pire, on recompile.
    const std::vector<std::string>& includesOf(const std::string& file, const std::string& text, const std::vector<std::string>& more)
    {
        // Les mêmes dossiers en plus, la même réponse : elle se garde par fichier et par jeu de dossiers.
        const std::string key = more.empty() ? file : file + "\n" + join(more, "\n");
        const auto known = includes_.find(key);
        if (known != includes_.end()) return known->second;
        std::vector<std::string> found;
        const std::size_t slash = file.rfind('/');
        const std::string here = slash == std::string::npos ? std::string() : file.substr(0, slash + 1);
        std::size_t at = 0;
        while (at < text.size()) {
            std::size_t end = text.find('\n', at);
            if (end == std::string::npos) end = text.size();
            std::size_t i = at;
            const auto blanks = [&] {
                while (i < end && (text[i] == ' ' || text[i] == '\t')) ++i;
            };
            blanks();
            if (i < end && text[i] == '#') {
                ++i;
                blanks();
                if (text.compare(i, 7, "include") == 0) {
                    i += 7;
                    blanks();
                    // <nom> aussi : un fichier du projet s'y trouve par les dossiers d'en-têtes.
                    const bool angle = i < end && text[i] == '<';
                    const std::size_t close = i < end && (angle || text[i] == '"') ? text.find(angle ? '>' : '"', i + 1) : std::string::npos;
                    if (close != std::string::npos && close < end) {
                        const std::string name = text.substr(i + 1, close - i - 1);
                        std::vector<std::string> candidates;
                        if (!angle) candidates.push_back(normalized(here + name));
                        for (const std::string& dir : build_.request.includeDirs) candidates.push_back(normalized(dir + "/" + name));
                        for (const std::string& dir : more) candidates.push_back(normalized(dir + "/" + name));
                        for (const std::string& c : candidates) {
                            if (!content(c)) continue;
                            found.push_back(c);
                            break;
                        }
                    }
                }
            }
            at = end + 1;
        }
        return includes_.emplace(key, std::move(found)).first->second;
    }

    const PreparedBuild& build_;
    std::map<std::string, const std::string*> generated_;
    std::map<std::string, Entry> disk_;
    std::map<std::string, std::vector<std::string>> includes_;
};

// L'empreinte de ce que lit la compilation d'un objet : le compilateur, sa ligne de commande, le source et
// les fichiers du projet qu'il inclut.
std::string objectFingerprint(const Toolchain& toolchain, const CompileStep& step, Inputs& inputs)
{
    Digest d;
    d.field("filaire-objet-1");
    toolchainFields(d, toolchain);
    commandFields(d, step.command);
    std::vector<std::string> files = inputs.closure(step.source, step.includeDirs);
    files.insert(files.end(), step.reads.begin(), step.reads.end());   // l'icône d'un fichier de ressources
    for (const std::string& file : files) {
        const std::string* text = inputs.content(file);
        d.field(file);
        // Un fichier illisible compte pour ce qu'il est : son état change l'empreinte.
        d.field(text ? *text : std::string("\x01illisible"));
    }
    return d.hex();
}

fs::path markOf(const fs::path& object)
{
    fs::path mark = object;
    mark += kObjectMark;
    return mark;
}

// L'objet est-il celui que cette compilation referait ? output reçoit alors ce que le compilateur en avait dit.
bool objectFresh(const fs::path& object, const std::string& fingerprint, std::string& output)
{
    output.clear();
    std::error_code ec;
    if (!fs::is_regular_file(object, ec)) return false;
    std::string text;
    if (!readFile(markOf(object), text)) return false;
    try {
        const Json mark = Json::parse(text);
        if (mark["fingerprint"].asString() != fingerprint) return false;
        // L'objet est bien celui que cette marque décrit : un dossier synchronisé entre deux machines peut
        // recevoir l'un avant l'autre.
        const std::string known = mark["object_digest"].asString();
        if (known.empty() || fileDigest(object) != known) return false;
        output = mark["output"].asString();
        return true;
    } catch (const JsonError&) {
        return false;
    }
}

void markObject(const fs::path& object, const std::string& fingerprint, const std::string& output)
{
    Json mark = Json::object();
    mark.set("format", 1);
    mark.set("fingerprint", fingerprint);
    mark.set("object_digest", freshDigest(object));
    mark.set("output", output.size() > kMaxStampOutput ? output.substr(0, kMaxStampOutput) : output);
    std::string ignored;
    writeFile(markOf(object), mark.dump(1), &ignored);   // sans marque, l'objet sera refait : rien de grave
}

// « 1 fichier », « 3 fichiers ».
std::string files(int n)
{
    return std::to_string(n) + (n > 1 ? " fichiers" : " fichier");
}

}  // namespace

// ----------------------------------------------------------------------------------------------
// Rien n'a changé : ne rien lancer
// ----------------------------------------------------------------------------------------------

std::string buildFingerprint(const PreparedBuild& build, const Toolchain& toolchain, const CompilePlan& plan)
{
    Digest d;
    d.field("filaire-compilation-2");
    toolchainFields(d, toolchain);
    // Les lignes de commande : options, mode Débogage, norme, dossiers d'en-têtes, sources, bibliothèques.
    for (const CompileStep& step : plan.objects) commandFields(d, step.command);
    commandFields(d, plan.link);
    // Ce qui l'empêche (la fenêtre de bureau sans sa bibliothèque) : aucune marque d'avant ne vaut alors.
    d.field(plan.error);
    // Ce qu'elle lit hors du projet. Pour la fenêtre de bureau : les sources de Dear ImGui, ses en-têtes et ceux de SDL3
    // (chacun une fois), et la bibliothèque SDL3 liée. Une autre version des bibliothèques tierces : tout est à refaire. Et,
    // si le projet nomme des dossiers d'en-têtes, ceux que ses sources y prennent.
    Inputs inputs(build);
    std::set<std::string> outside;
    const bool named = !build.request.options.includes.empty();
    for (const CompileStep& step : plan.objects) {
        if (!named && step.shared.empty() && step.includeDirs.empty()) continue;
        for (const std::string& file : inputs.closure(step.source, step.includeDirs))
            if (!startsWith(file, "gen/")) outside.insert(file);
    }
    for (const std::string& file : outside) {
        const std::string* text = inputs.content(file);
        d.field(file);
        d.field(text ? *text : std::string("\x01illisible"));
    }
    for (const std::string& library : plan.libraries) {
        d.field(library);
        d.field(fileDigest(toPath(library)));
    }
    // Les étapes d'après la compilation : une de plus, une autre, et ce qu'elle a produit est à refaire.
    for (const std::string& step : build.after) d.field(step);
    // Ce que le générateur vient de produire (build/gen) : le code des VI et le runtime qu'il copie.
    for (const GeneratedFile& f : build.generated.files) {
        d.field(f.name);
        d.field(f.content);
    }
    // Les blocs C++ du projet (blocs/), ses fichiers libres (code/) : tout, sous-dossiers compris, dans l'ordre des noms.
    std::error_code ec;
    for (const char* folder : {"blocs", "code"}) {
        const fs::path blocks = build.request.buildDir.parent_path() / folder;
        if (!fs::is_directory(blocks, ec)) continue;
        std::vector<fs::path> files;
        for (fs::recursive_directory_iterator it(blocks, fs::directory_options::skip_permission_denied, ec), end; !ec && it != end; it.increment(ec))
            if (it->is_regular_file(ec)) files.push_back(it->path());
        std::sort(files.begin(), files.end());
        for (const fs::path& p : files) {
            std::string content;
            d.field(fromPath(p.lexically_relative(blocks)));
            // Un fichier illisible compte pour ce qu'il est : son état change l'empreinte.
            d.field(readFile(p, content) ? content : std::string("\x01illisible"));
        }
    }
    return d.hex();
}

bool buildUpToDate(const PreparedBuild& build, const std::string& fingerprint, std::string& output)
{
    output.clear();
    std::error_code ec;
    if (!fs::is_regular_file(build.executable, ec)) return false;
    std::string text;
    if (!readFile(build.request.buildDir / toPath(build.stamp), text)) return false;
    try {
        const Json stamp = Json::parse(text);
        if (stamp["fingerprint"].asString() != fingerprint) return false;
        // L'exécutable est bien celui que cette compilation a produit : un dossier synchronisé entre deux
        // machines peut recevoir l'exécutable de l'autre avant sa marque, ou l'inverse.
        // (Une marque sans cette empreinte : l'exécutable ne se laissait pas lire quand elle a été écrite.)
        const std::string known = stamp["executable_digest"].asString();
        if (!known.empty() && fileDigest(build.executable) != known) return false;
        output = stamp["output"].asString();
        return true;
    } catch (const JsonError&) {
        return false;
    }
}

namespace {

// Les anciens noms du programme, que sa marque garde : un projet qui en change laisse le fichier d'avant à côté du nouveau, et
// « Nettoyer » le reconnaît à cela.
Json formerNames(const PreparedBuild& build)
{
    Json names = Json::array();
    std::string text;
    if (!readFile(build.request.buildDir / toPath(build.stamp), text)) return names;
    try {
        const Json stamp = Json::parse(text);
        std::vector<Json> all = stamp["former"].items();
        all.push_back(stamp["executable"]);
        std::set<std::string> known{fromPath(build.executable.filename()), ""};
        for (const Json& name : all)
            if (known.insert(name.asString()).second) names.push(name);
    } catch (const JsonError&) {
        // Une marque illisible : les noms sont perdus, « Nettoyer » nommera ce qu'il laisse.
    }
    return names;
}

}  // namespace

void forgetBuild(const PreparedBuild& build)
{
    const Json former = formerNames(build);
    const fs::path file = build.request.buildDir / toPath(build.stamp);
    std::error_code ec;
    fs::remove(file, ec);
    if (former.items().empty()) return;
    Json stamp = Json::object();
    stamp.set("format", 1);
    stamp.set("former", former);
    std::string ignored;
    writeFile(file, stamp.dump(1), &ignored);
}

void recordBuild(const PreparedBuild& build, const std::string& fingerprint, const Toolchain& toolchain, const std::string& output)
{
    Json stamp = Json::object();
    stamp.set("format", 1);
    stamp.set("fingerprint", fingerprint);
    stamp.set("toolchain", toolchain.name);
    if (!toolchain.target.empty()) stamp.set("target", toolchain.target);
    stamp.set("executable", fromPath(build.executable.filename()));
    if (const Json former = formerNames(build); !former.items().empty()) stamp.set("former", former);
    // L'exécutable tout juste écrit peut être tenu un instant par un antivirus : quelques essais, puis
    // la marque s'en passe (buildUpToDate ne le compare alors pas).
    stamp.set("executable_digest", freshDigest(build.executable));
    stamp.set("output", output.size() > kMaxStampOutput ? output.substr(0, kMaxStampOutput) : output);
    std::string ignored;
    writeFile(build.request.buildDir / toPath(build.stamp), stamp.dump(1), &ignored);   // sans marque, on recompilera : rien de grave
}

// ----------------------------------------------------------------------------------------------
// Quelque chose a changé : ne refaire que cela, à plusieurs à la fois
// ----------------------------------------------------------------------------------------------

int compileJobs()
{
    const std::string wanted = getEnv("FILAIRE_JOBS");
    if (!wanted.empty()) {
        const int n = std::atoi(wanted.c_str());
        if (n >= 1) return std::min(n, 64);
    }
    const unsigned cores = std::thread::hardware_concurrency();
    return static_cast<int>(std::max(1u, std::min(cores, 16u)));
}

struct Compilation::Impl {
    std::mutex mu;
    bool cancelled = false;
    std::vector<std::shared_ptr<Process>> running;

    bool isCancelled()
    {
        const std::lock_guard<std::mutex> lock(mu);
        return cancelled;
    }

    // Exécute une commande jusqu'au bout. Rend son code de sortie ; faux par started si elle n'a pas pu être
    // lancée. chunk, s'il est donné, reçoit sa sortie à mesure ; elle est toujours rendue entière dans output.
    int runOne(const Command& command, std::string& output, bool& started, std::string& error,
               const std::function<void(const std::string&)>* chunk = nullptr)
    {
        started = true;
        const std::shared_ptr<Process> process = std::make_shared<Process>();
        {
            const std::lock_guard<std::mutex> lock(mu);
            if (cancelled) return -1;
        }
        if (!process->start(command, error)) {
            started = false;
            return -1;
        }
        {
            const std::lock_guard<std::mutex> lock(mu);
            running.push_back(process);
            if (cancelled) process->kill();
        }
        std::string piece;
        while (process->read(piece)) {
            if (output.size() < 2 * 1024 * 1024) output += piece;
            if (chunk && *chunk) (*chunk)(piece);
        }
        const int code = process->wait();
        {
            const std::lock_guard<std::mutex> lock(mu);
            running.erase(std::remove(running.begin(), running.end(), process), running.end());
        }
        return code;
    }
};

Compilation::Compilation() : impl_(new Impl) {}
Compilation::~Compilation() = default;

void Compilation::cancel()
{
    const std::lock_guard<std::mutex> lock(impl_->mu);
    impl_->cancelled = true;
    for (const std::shared_ptr<Process>& p : impl_->running) p->kill();
}

CompileResult Compilation::steps(const std::vector<std::string>& commands, const Toolchain& toolchain, const PreparedBuild& build, const CompileSink& sink)
{
    CompileResult result;
    for (const std::string& step : commands) {
        const std::string line = trim(step);
        if (line.empty() || line[0] == '#') continue;
        Command command;
        command.shellLine = shellVariables(line, build.variables);
        // Les outils de MSVC (cl, lib, dumpbin) ne sont à portée qu'après son propre script.
        if (toolchain.id == "msvc") command.shellLine = "call \"" + toolchain.exe + "\" >nul 2>&1 && " + command.shellLine;
        command.cwd = nativePath(build.projectDir);
        command.pathPrepend = toolchain.binDir;
        command.env = build.variables;
        if (sink.command) sink.command(line);
        result.code = impl_->runOne(command, result.output, result.started, result.error, &sink.output);
        if (!result.started || result.code != 0) break;
    }
    return result;
}

CompileResult Compilation::run(const Toolchain& toolchain, const PreparedBuild& build, const CompilePlan& plan, bool force, const CompileSink& sink)
{
    CompileResult result;
    const auto say = [](const std::function<void(const std::string&)>& f, const std::string& text) {
        if (f && !text.empty()) f(text);
    };
    // Rien ne peut être compilé (toolchain.h, CompilePlan::error) : c'est dit, et rien n'est lancé.
    if (!plan.error.empty()) {
        result.started = false;
        result.error = plan.error;
        result.code = -1;
        return result;
    }

    // Une seule commande fait tout (MSVC) : sa sortie est relayée à mesure.
    const auto linkOrAll = [&] {
        // L'ancien programme est ôté d'abord, en insistant : sous Windows, un antivirus qui vient de le lire le tient encore un
        // moment, et l'éditeur de liens n'attend pas. Une archive, de plus, garderait les objets qui n'en sont plus.
        if (!removeFile(build.executable))
            say(sink.note, "« " + fromPath(build.executable.filename()) + " » est tenu par un autre programme : un antivirus, celui qui le charge, "
                           "ou lui-même s'il tourne encore. Il ne peut pas être remplacé.");
        say(sink.command, plan.link.display());
        std::string output;
        result.code = impl_->runOne(plan.link, output, result.started, result.error, &sink.output);
        result.output += output;
    };
    if (plan.whole()) {
        linkOrAll();
        result.compiled = static_cast<int>(build.request.sources.size());
        return result;
    }

    // 1. Ce qui est à refaire : un objet se reprend si rien de ce que lit sa compilation n'a changé.
    struct Slot {
        enum State { Reused, Pending, Running, Done } state = Pending;
        std::string fingerprint;
        std::string output;
        int code = 0;
        bool started = true;
        std::string error;
    };
    const std::size_t count = plan.objects.size();
    std::vector<Slot> slots(count);
    Inputs inputs(build);
    std::set<fs::path> kept;
    std::set<std::string> sharedPending;
    for (std::size_t i = 0; i < count; ++i) {
        const CompileStep& step = plan.objects[i];
        const fs::path object = build.request.buildDir / toPath(step.object);
        slots[i].fingerprint = objectFingerprint(toolchain, step, inputs);
        // « Tout recompiler » refait ce qui est du projet. Un objet d'une bibliothèque tierce est le même pour tous les
        // projets : il ne se refait que si son empreinte a changé.
        if (!(force && step.shared.empty()) && objectFresh(object, slots[i].fingerprint, slots[i].output)) slots[i].state = Slot::Reused;
        kept.insert(object.filename());
        kept.insert(markOf(object).filename());
        result.reused += slots[i].state == Slot::Reused ? 1 : 0;
        if (!step.shared.empty() && slots[i].state != Slot::Reused) sharedPending.insert(step.shared);
    }
    const int pending = static_cast<int>(count) - result.reused;

    // 2. Le dossier des objets : créé, et débarrassé de ceux des sources qui n'existent plus.
    // Le dossier des objets d'une bibliothèque tierce est créé, et rien n'en est retiré : il n'est pas à ce projet.
    std::error_code ec;
    std::set<fs::path> dirs;
    for (const CompileStep& step : plan.objects) {
        const fs::path dir = (build.request.buildDir / toPath(step.object)).parent_path();
        if (!step.shared.empty()) fs::create_directories(dir, ec);
        else dirs.insert(dir);
    }
    for (const fs::path& dir : dirs) {
        fs::create_directories(dir, ec);
        std::vector<fs::path> stale;
        for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec))
            if (it->is_regular_file(ec) && !kept.count(it->path().filename())) stale.push_back(it->path());
        for (const fs::path& p : stale) fs::remove(p, ec);
    }

    if (result.reused > 0 && pending > 0)
        say(sink.note, files(pending) + " à compiler sur " + std::to_string(count) + " : " +
                           (result.reused > 1 ? "les autres n'ont pas changé." : "l'autre n'a pas changé."));
    else if (result.reused > 0)
        say(sink.note, "Aucun fichier n'a changé : seule l'édition de liens est refaite.");
    for (const std::string& what : sharedPending)
        say(sink.note, what + " est compilé pour ce poste, une fois, puis gardé.");

    // 3. Les compilations, plusieurs à la fois ; ce qu'elles disent est rendu dans l'ordre des sources.
    std::mutex mu;
    std::size_t next = 0;      // le prochain source à prendre
    std::size_t flushed = 0;   // le prochain à rendre
    bool failed = false;
    const auto flush = [&] {   // sous mu
        while (flushed < count && (slots[flushed].state == Slot::Reused || slots[flushed].state == Slot::Done)) {
            const Slot& s = slots[flushed];
            if (s.state == Slot::Done) {
                say(sink.command, plan.objects[flushed].command.display());
                say(sink.output, s.output);
            }
            result.output += s.output;
            if (!s.output.empty() && s.output.back() != '\n') result.output += '\n';
            ++flushed;
        }
    };
    const auto work = [&] {
        for (;;) {
            std::size_t i = 0;
            {
                const std::lock_guard<std::mutex> lock(mu);
                while (next < count && slots[next].state != Slot::Pending) ++next;
                // Une source du code généré en faute suffit : les autres diraient la même chose. Celles d'un projet textuel ont
                // chacune les leurs, que l'on corrige ensemble.
                if (next >= count || (failed && !build.request.plain) || impl_->isCancelled()) return;
                i = next++;
                slots[i].state = Slot::Running;
            }
            const CompileStep& step = plan.objects[i];
            const fs::path object = build.request.buildDir / toPath(step.object);
            std::error_code ignored;
            fs::remove(markOf(object), ignored);   // une compilation ratée ne laisse pas croire l'objet à jour
            std::string output, error;
            bool started = true;
            const int code = impl_->runOne(step.command, output, started, error);
            if (started && code == 0) markObject(object, slots[i].fingerprint, output);
            const std::lock_guard<std::mutex> lock(mu);
            slots[i].output = std::move(output);
            slots[i].code = code;
            slots[i].started = started;
            slots[i].error = std::move(error);
            slots[i].state = Slot::Done;
            if (!started || code != 0) failed = true;
            flush();
        }
    };
    {
        const std::lock_guard<std::mutex> lock(mu);
        flush();   // les objets repris en tête
    }
    const int jobs = std::max(1, std::min(compileJobs(), pending));
    std::vector<std::thread> threads;
    for (int k = 1; k < jobs && pending > 0; ++k) threads.emplace_back(work);
    if (pending > 0) work();
    for (std::thread& t : threads) t.join();
    {
        const std::lock_guard<std::mutex> lock(mu);
        flush();
    }
    for (const Slot& s : slots) {
        if (s.state != Slot::Done) continue;
        ++result.compiled;
        if (!s.started && result.started) {
            result.started = false;
            result.error = s.error;
        }
        if (s.code != 0 && result.code == 0) result.code = s.code;
    }
    if (!result.started || result.code != 0 || impl_->isCancelled()) {
        if (result.code == 0) result.code = -1;
        return result;
    }

    // 4. L'édition de liens.
    linkOrAll();
    return result;
}

}  // namespace fl
