#include "debugrun.h"

#include <chrono>
#include <cstdlib>
#include <set>
#include <system_error>
#include <thread>

#include "http.h"

namespace fl {

namespace {

const char* const kDebugDir = "build/debug";
const char* const kMarksFile = "reperes.json";
const char* const kPortFile = "port";
const char* const kTaken = "pris";               // un dossier vide : le programme que l'on débogue l'a créé
const char* const kFinalFile = "final.json";     // écrit par le programme, quand il finit
const char* const kPausedFile = "arret.json";    // écrit par l'outil : ses valeurs quand il s'est arrêté, s'il ne finit pas de lui-même

fs::path marksPath(const fs::path& projectDir)
{
    return projectDir / toPath(kDebugDir) / kMarksFile;
}

// Un nom qui tient dans un champ d'une ligne : ce que le programme lit est fait de lignes et de tabulations.
bool plainName(const std::string& s)
{
    return !s.empty() && s.find_first_of("\t\r\n") == std::string::npos;
}

// Un repère : sa nature (« B » un bloc, « W » un fil), son VI, sa cible. Faux : ce n'en est pas un.
bool readMark(const Json& mark, char& kind, std::string& vi, std::string& target)
{
    const bool wire = mark["wire"].isString();
    kind = wire ? 'W' : 'B';
    vi = mark["vi"].asString();
    target = mark[wire ? "wire" : "node"].asString();
    return plainName(vi) && plainName(target);
}

// Les mêmes, comme le programme les lit (init.txt, /marks) : une ligne chacun.
std::string markLines(const Json& marks)
{
    std::string out;
    char kind = 0;
    std::string vi, target;
    for (const Json& mark : marks["breaks"].items())
        if (!mark["off"].asBool() && readMark(mark, kind, vi, target)) out += std::string(1, kind) + "\t" + vi + "\t" + target + "\n";
    for (const Json& mark : marks["probes"].items())
        if (readMark(mark, kind, vi, target)) out += "P\t" + vi + "\t" + target + "\n";
    return out;
}

// Un objet JSON ; faux pour un texte qui n'en est pas un.
bool parseObject(const std::string& text, Json& out)
{
    try {
        out = Json::parse(text);
        return out.isObject();
    } catch (const JsonError&) {
        return false;
    }
}

}  // namespace

// ------------------------------------------------------------------------------------------------------------------
// Les points d'arrêt et les sondes d'un projet
// ------------------------------------------------------------------------------------------------------------------

Json debugMarks(const Json& given)
{
    Json out = Json::object();
    for (const char* list : {"breaks", "probes"}) {
        const bool probes = std::string(list) == "probes";
        Json kept = Json::array();
        std::set<std::string> seen;
        for (const Json& mark : given[list].items()) {
            char kind = 0;
            std::string vi, target;
            if (!readMark(mark, kind, vi, target) || (probes && kind != 'W')) continue;
            if (!seen.insert(std::string(1, kind) + "\t" + vi + "\t" + target).second) continue;
            Json one = Json::object();
            one.set("vi", vi);
            one.set(kind == 'W' ? "wire" : "node", target);
            if (!probes && mark["off"].asBool()) one.set("off", true);
            const std::string label = mark["label"].asString();
            if (!label.empty() && label.size() <= 400) one.set("label", label);
            kept.push(std::move(one));
        }
        out.set(list, std::move(kept));
    }
    return out;
}

Json loadDebugMarks(const fs::path& projectDir)
{
    std::string text;
    Json found;
    if (!readFile(marksPath(projectDir), text) || !parseObject(text, found)) found = Json::object();
    return debugMarks(found);
}

bool saveDebugMarks(const fs::path& projectDir, const Json& marks, std::string& err)
{
    const Json kept = debugMarks(marks);
    if (kept["breaks"].items().empty() && kept["probes"].items().empty()) {   // plus aucun : pas de fichier pour cela
        std::error_code ec;
        fs::remove(marksPath(projectDir), ec);
        if (!fs::exists(marksPath(projectDir), ec)) return true;
    }
    return writeFile(marksPath(projectDir), kept.dump(1), &err);
}

void renameDebugMarks(const fs::path& projectDir, const std::string& oldVi, const std::string& newVi)
{
    const Json marks = loadDebugMarks(projectDir);
    const bool whole = !oldVi.empty() && oldVi.back() == ':';   // tous les membres d'une classe
    Json out = Json::object();
    bool changed = false;
    for (const char* list : {"breaks", "probes"}) {
        Json renamed = Json::array();
        for (Json mark : marks[list].items()) {
            const std::string vi = mark["vi"].asString();
            if (whole ? startsWith(vi, oldVi) : vi == oldVi) {
                mark.set("vi", newVi + vi.substr(oldVi.size()));
                changed = true;
            }
            renamed.push(std::move(mark));
        }
        out.set(list, std::move(renamed));
    }
    std::string ignored;
    if (changed) saveDebugMarks(projectDir, out, ignored);
}

// ------------------------------------------------------------------------------------------------------------------
// Le programme
// ------------------------------------------------------------------------------------------------------------------

bool DebugRun::prepare(const std::string& project, const fs::path& projectDir, const std::string& program, const std::string& token, bool pause,
                       std::vector<std::pair<std::string, std::string>>& env, std::string& err)
{
    Run next;
    next.project = project;
    next.dir = projectDir / toPath(kDebugDir) / toPath(program);
    next.token = token;
    next.pause = pause;
    next.marks = next.told = markLines(loadDebugMarks(projectDir));
    for (const char* file : {kPortFile, kTaken, kFinalFile, kPausedFile}) {   // ce qu'a laissé le précédent
        if (removeFile(next.dir / file)) continue;
        err = "« " + nativePath(next.dir / file) + " » ne s'efface pas : un autre programme le tient. Sans cela, le programme ne peut pas être débogué.";
        return false;
    }
    if (!writeInit(next, &err)) return false;
    env.emplace_back("FILAIRE_DEBUG", nativePath(next.dir));
    const std::lock_guard<std::mutex> lock(mu_);
    run_ = next;
    return true;
}

bool DebugRun::writeInit(const Run& run, std::string* err)
{
    return writeFile(run.dir / "init.txt", "project\t" + run.project + "\ntoken\t" + run.token + "\n" + (run.pause ? "pause\n" : "") + run.marks, err);
}

void DebugRun::started(int job)
{
    const std::lock_guard<std::mutex> lock(mu_);
    run_.job = job;
}

DebugRun::Run DebugRun::now(int job)
{
    const std::lock_guard<std::mutex> lock(mu_);
    if (run_.job == 0 || run_.job != job) return Run();
    std::string text;
    if (run_.port == 0 && readFile(run_.dir / kPortFile, text)) run_.port = std::atoi(text.c_str());
    return run_;
}

Json DebugRun::state(const std::string& since, int job, bool running)
{
    const Run run = now(job);
    Json out = Json::object();
    if (run.job == 0) {
        out.set("none", true);
        return out;
    }
    if (running) tellMarks(job);    // ceux qu'on a posés pendant qu'il démarrait
    const auto named = [&](Json& state) {
        state.set("job", run.job);
        state.set("project", run.project);
        return state;
    };
    int status = 0;
    std::string body;
    if (running && run.port > 0 && localRequest(run.port, "GET", "/state?since=" + (since.empty() ? std::string("0") : since) + "&t=" + run.token, "", 15, status, body) &&
        status == 200 && parseObject(body, out)) {
        const std::string state = out["state"].asString();
        if (state == "paused") snapshot(job);   // sa fenêtre fermée, un plantage : il peut ne plus rien dire
        if (state != "done") return named(out);
    }
    // Il a fini : ses dernières valeurs sont dans le dossier de l'exécution.
    if (!running) {
        Json last = Json::object();
        const auto read = [&](const char* file) { return readFile(run.dir / file, body) && parseObject(body, last); };
        const bool left = read(kFinalFile) || read(kPausedFile);
        out = Json::object();
        for (const char* key : {"vis", "error"})
            if (left && last.has(key)) out.set(key, last[key]);
        out.set("state", "done");
        out.set("over", true);
        return named(out);
    }
    // Il se compile, il démarre, ou il finit : la page redemandera, sans s'emballer.
    std::this_thread::sleep_for(std::chrono::milliseconds(80));
    out = Json::object();
    out.set("waiting", true);
    return named(out);
}

Json DebugRun::ask(const std::string& route, const std::string& body, int job)
{
    const Run run = now(job);
    Json out = Json::object();
    int status = 0;
    std::string answer;
    std::error_code ec;
    if (route == "/do" && run.port > 0) fs::remove(run.dir / kPausedFile, ec);   // il repart : ce ne seront plus ses dernières valeurs
    if (run.port > 0 && localRequest(run.port, "POST", route + "?t=" + run.token, body, 10, status, answer) && parseObject(answer, out)) return out;
    out = Json::object();
    out.set("ok", false);
    out.set("idle", true);
    out.set("error", "Le programme ne tourne pas.");
    return out;
}

void DebugRun::marksChanged(const std::string& project, const Json& marks, int job)
{
    if (now(job).project != project) return;
    {
        const std::lock_guard<std::mutex> lock(mu_);
        if (run_.job != job) return;
        run_.marks = markLines(marks);
        // Il se compile encore : il les lira en partant. Il l'a peut-être déjà fait, sans répondre encore : tellMarks.
        if (run_.port == 0) writeInit(run_, nullptr);
    }
    tellMarks(job);
}

void DebugRun::tellMarks(int job)
{
    const std::lock_guard<std::mutex> turn(telling_);
    const Run run = now(job);
    if (run.port == 0 || run.marks == run.told) return;
    ask("/marks", run.marks, job);
    const std::lock_guard<std::mutex> lock(mu_);
    if (run_.job == job) run_.told = run.marks;
}

void DebugRun::snapshot(int job)
{
    const Run run = now(job);
    int status = 0;
    std::string body;
    Json last;
    if (run.port == 0 || !localRequest(run.port, "GET", "/final?t=" + run.token, "", 2, status, body) || status != 200 || !parseObject(body, last)) return;
    writeFile(run.dir / kPausedFile, body);
}

}  // namespace fl
