// Filaire — programmation visuelle par flot de données, avec génération de code C++.
// Point d'entrée : sans argument, lance l'éditeur ; les sous-commandes permettent de vérifier,
// générer, compiler et exécuter un projet sans interface (scripts, intégration continue).

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <optional>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "analysis.h"
#include "app.h"
#include "codegen.h"
#include "codeui.h"
#include "compile.h"
#include "launch.h"
#include "model.h"
#include "process.h"
#include "resources.h"
#include "server.h"
#include "textproject.h"
#include "toolchain.h"
#include "util.h"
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
#include <fcntl.h>
#include <io.h>
#ifdef _MSC_VER
#pragma comment(lib, "shell32.lib")
#endif
#endif

using namespace fl;

namespace {

void usage()
{
    std::printf(
        "Filaire %s — programmation visuelle par blocs, génération de code C++\n"
        "\n"
        "Usage :\n"
        "  filaire [serve] [<workspace>] [--port N] [--app | --navigateur | --no-browser]\n"
        "        Lance l'éditeur sur le dossier <workspace>. Par défaut : le dernier workspace ouvert\n"
        "        depuis l'éditeur s'il existe encore, sinon ./workspace.\n"
        "        --app : dans une fenêtre d'application (Edge, Chrome ou Chromium, sans onglets ni\n"
        "        barre d'adresse) ; Filaire s'arrête quand elle se ferme. --navigateur : dans un onglet\n"
        "        du navigateur par défaut. Sous Windows, filaire.exe s'ouvre en fenêtre d'application,\n"
        "        sans console ; filaire-console.exe dans le navigateur, avec sa console.\n"
        "  filaire check <projet>\n"
        "        Vérifie les VI du projet et affiche les erreurs.\n"
        "  filaire gen <projet> [--face <VI>] [--sans-ihm]\n"
        "        Génère le code C++ dans <projet>/build/gen.\n"
        "  filaire build <projet> [--toolchain gcc|clang|msvc] [--debug] [--rebuild] [--face <VI>] [--sans-ihm]\n"
        "        Génère puis compile l'exécutable dans <projet>/build/bin. Rien n'est recompilé si rien n'a\n"
        "        changé depuis la dernière compilation ; --rebuild recompile quand même.\n"
        "  filaire run <projet> [--toolchain ...] [--debug] [--rebuild] [--face <VI>] [--sans-ihm] [-- arguments du programme]\n"
        "        Génère, compile si quelque chose a changé, et exécute.\n"
        "        --face <VI> : le programme de ce VI exécuté seul, comme depuis sa face-avant (build/bin/face_<VI>),\n"
        "        à la place de celui du VI principal ; ses entrées se donnent de même, par --nom=valeur.\n"
        "        --sans-ihm : le programme console, même si la face-avant du VI principal est l'IHM du programme\n"
        "        (il ouvre sinon sa fenêtre, et finit quand elle se ferme).\n"
        "        --sortie exe|dll|lib (gen, build, run) : un programme, une DLL ou une bibliothèque statique, à la\n"
        "        place de ce que dit le projet. Une bibliothèque exporte les VI choisis dans l'éditeur, en\n"
        "        fonctions C ; son en-tête est à côté d'elle, dans build/bin.\n"
        "        --bits 32|64 (gen, build, run) : son architecture, à la place de celle que dit le projet.\n"
        "        Un projet qui produit une bibliothèque lance son programme cible, s'il en nomme un : celui qui la\n"
        "        charge. Les arguments donnés après « -- » remplacent ceux des options du projet.\n"
        "  filaire clean <projet>\n"
        "        Retire de <projet>/build ce que les compilations y ont mis, et rien d'autre.\n"
        "  filaire diagnose <projet> <fichier>\n"
        "        Lit dans <fichier> la sortie d'un compilateur (g++, clang++ ou MSVC) et rend ses erreurs\n"
        "        aux blocs du diagramme : utile quand le code généré est compilé ailleurs.\n"
        "  filaire toolchains\n"
        "        Liste les compilateurs détectés.\n"
        "\n"
        "Options de développement :\n"
        "  --dev <sources>                 relit web/ et resources/ sur disque à chaque accès\n"
        "  filaire embed <sources> <cpp>   régénère src/embedded_assets.cpp\n"
        "\n"
        "<projet> est le dossier d'un projet (celui qui contient project.json).\n",
        kVersion);
}

void printDiagnostics(const ProjectAnalysis& analysis)
{
    for (const Diagnostic& d : analysis.diagnostics) {
        std::string where;
        if (!d.vi.empty())
            where = " [" + d.vi + (d.node.empty() ? "" : " / " + d.node) + (d.line > 0 ? ", ligne " + std::to_string(d.line) : "") + "]";
        std::printf("%s%s : %s\n", d.severity == "error" ? "erreur" : "avertissement", where.c_str(), d.message.c_str());
    }
}

bool anyError(const ProjectAnalysis& analysis)
{
    for (const Diagnostic& d : analysis.diagnostics)
        if (d.severity == "error") return true;
    return false;
}

// Exécute une commande en recopiant sa sortie sur la console ; « capture » en reçoit aussi le texte.
int runStreaming(const Command& cmd, std::string* capture = nullptr)
{
    Process p;
    std::string err;
    if (!startNew(p, cmd, err, [](const std::string& text) { std::fprintf(stderr, "%s\n", text.c_str()); })) {
        std::fprintf(stderr, "Erreur : %s\n", err.c_str());
        return -1;
    }
#if FL_WINDOWS
    // Ce qui est recopié a déjà ses fins de ligne de Windows : la sortie passe telle quelle, le temps de la copie. Sinon
    // elles seraient traduites une seconde fois (« \r\r\n » dans un fichier ou un tube).
    std::fflush(stdout);
    const int mode = _setmode(_fileno(stdout), _O_BINARY);
#endif
    std::string chunk;
    while (p.read(chunk)) {
        std::fwrite(chunk.data(), 1, chunk.size(), stdout);
        std::fflush(stdout);
        if (capture && capture->size() < 2 * 1024 * 1024) *capture += chunk;
    }
#if FL_WINDOWS
    if (mode != -1) _setmode(_fileno(stdout), mode);
#endif
    return p.wait();
}

// Ce que le compilateur a signalé, rendu aux blocs du diagramme : même forme que printDiagnostics,
// avec la ligne du texte pour un nœud de code C++.
void printCompileDiagnostics(const PreparedBuild& build, const std::string& output)
{
    for (const Diagnostic& d : compileDiagnostics(build, output)) {
        std::string where;
        if (!d.vi.empty()) where = " [" + d.vi + " / " + d.node + (d.line > 0 ? ", ligne " + std::to_string(d.line) : "") + "]";
        if (!d.file.empty()) where = " [" + std::string(kCodeDir) + "/" + d.file + ", ligne " + std::to_string(d.line) + "]";
        std::printf("%s de compilation%s : %s\n", d.severity == "error" ? "erreur" : "avertissement", where.c_str(), d.message.c_str());
    }
}

struct Options {
    std::vector<std::string> positional;
    std::optional<std::vector<std::string>> programArgs;   // après « -- » : à la place de la ligne de commande du projet
    std::string toolchain;
    std::string dev;
    int port = 8377;
    bool debug = false;
    bool rebuild = false;   // --rebuild : recompiler même si rien n'a changé (0.34.1)
    std::string face;       // --face <VI> : le programme de ce VI exécuté seul, comme depuis sa face-avant (0.59)
    std::string output;     // --sortie exe|dll|lib : à la place de la sortie du projet
    std::string bits;       // --bits 32|64 : à la place de son architecture
    bool noIhm = false;     // --sans-ihm : le programme console, quoi que dise la face-avant du VI principal (0.61)
    bool noBrowser = false;
    int open = -1;   // OpenMode choisi par --app ou --navigateur ; -1 : selon la console
};

int commandProject(const std::string& command, const Options& opt)
{
    if (opt.positional.empty()) {
        std::fprintf(stderr, "Erreur : dossier de projet manquant. Voir « filaire --help ».\n");
        return 2;
    }
    std::error_code ec;
    const fs::path dir = fs::absolute(toPath(opt.positional[0]), ec);
    Project project;
    std::string err;
    if (!loadProject(dir, project, err, opt.bits)) {
        std::fprintf(stderr, "Erreur : %s\n", err.c_str());
        return 1;
    }
    if (!opt.output.empty()) project.type = opt.output;
    if (command == "clean") {
        int removed = 0;
        std::vector<std::string> kept;
        if (!cleanProject(project, removed, kept, err)) {
            std::fprintf(stderr, "Erreur : %s\n", err.c_str());
            return 1;
        }
        std::printf("%d fichier%s retiré%s de build/.\n", removed, removed > 1 ? "s" : "", removed > 1 ? "s" : "");
        for (const std::string& name : kept) std::printf("Gardé : build/bin/%s\n", name.c_str());
        return 0;
    }
    if (project.text && !opt.face.empty()) {
        std::fprintf(stderr, "Erreur : « %s » est un projet textuel : il n'a pas de VI.\n", project.name.c_str());
        return 1;
    }
    if (command == "run" && project.isLibrary() && opt.face.empty() && project.options.program.empty()) {
        std::fprintf(stderr, "Erreur : ce projet produit une bibliothèque, qui ne s'exécute pas seule. %sn programme cible (« run » : { « program » : … }, dans project.json) la chargerait.\n",
                     project.text ? "U" : "--face <VI> exécute un VI, --sortie exe le VI principal ; u");
        return 1;
    }
    const ProjectAnalysis analysis = analyzeProject(project);
    printDiagnostics(analysis);

    if (command == "check") {
        if (anyError(analysis)) return 1;
        if (project.text) {
            // Rien n'est compilé ici : dire « aucune erreur » serait trop dire.
            const auto sources = std::count_if(project.codeFiles.begin(), project.codeFiles.end(),
                                               [&](const CodeFile& f) { return f.compiled() && !project.isExcluded(f.name); });
            std::printf("Projet textuel « %s » : %d source%s à compiler.\n", project.name.c_str(), static_cast<int>(sources), sources > 1 ? "s" : "");
            return 0;
        }
        std::printf("Projet « %s » : %d VI, aucune erreur.\n", project.name.c_str(), static_cast<int>(project.vis.size()));
        return 0;
    }

    PreparedBuild build;
    if (command == "diagnose") {
        // Rien n'est écrit : le code est généré en mémoire, pour savoir de quel bloc vient chaque ligne.
        std::string said;
        if (opt.positional.size() != 2) {
            std::fprintf(stderr, "Usage : filaire diagnose <projet> <fichier de la sortie du compilateur>\n");
            return 2;
        }
        if (project.text) {
            std::fprintf(stderr, "Erreur : un projet textuel n'a pas de code généré : son compilateur cite déjà ses fichiers.\n");
            return 1;
        }
        if (!generateProject(project, analysis, build.generated, err, opt.face, !opt.noIhm)) {
            std::fprintf(stderr, "Erreur : %s\n", err.c_str());
            return 1;
        }
        if (!readFile(toPath(opt.positional[1]), said)) {
            std::fprintf(stderr, "Erreur : fichier illisible : %s\n", opt.positional[1].c_str());
            return 1;
        }
        printCompileDiagnostics(build, said);
        return 0;
    }
    if (!prepareBuild(project, analysis, opt.debug, build, err, opt.face, !opt.noIhm)) {
        std::fprintf(stderr, "Erreur : %s\n", err.c_str());
        return 1;
    }
    if (command == "gen" && project.text && project.hasView() && !project.isLibrary()) {
        std::printf("L'en-tête de son IHM : %s\n", nativePath(project.dir / kCodeDir / kUiHeader).c_str());
    } else if (command == "gen" && project.text) {
        std::printf("Un projet textuel n'a pas de code à générer : ses sources sont dans %s.\n", nativePath(project.dir / kCodeDir).c_str());
        return 0;
    }
    if (command == "gen") {
        std::printf("Code généré dans %s :\n", nativePath(build.request.buildDir / "gen").c_str());
        for (const GeneratedFile& f : build.generated.files) std::printf("  %s\n", f.name.c_str());
        return 0;
    }

    const std::vector<Toolchain> toolchains = detectToolchains();
    if (toolchains.empty()) {
        std::fprintf(stderr, "Erreur : aucun compilateur C++ trouvé (g++, clang++ ou MSVC).\n");
        return 1;
    }
    const Toolchain* toolchain = &toolchains.front();
    if (!opt.toolchain.empty()) {
        toolchain = nullptr;
        for (const Toolchain& t : toolchains)
            if (t.id == opt.toolchain) toolchain = &t;
        if (!toolchain) {
            std::fprintf(stderr, "Erreur : compilateur « %s » introuvable. Voir « filaire toolchains ».\n", opt.toolchain.c_str());
            return 1;
        }
    }
    Toolchain other;   // celui de l'architecture du projet
    if (!toolchainFor(project.options.bits, *toolchain, other, err)) {
        std::fprintf(stderr, "Erreur : %s\n", err.c_str());
        return 1;
    }
    toolchain = &other;

    // Ce que disent le compilateur et les étapes du projet.
    const auto print = [](const char* before, std::string text) {
#if FL_WINDOWS
        // Le compilateur a écrit ses fins de ligne à la façon de Windows, et la sortie les refait : sans cela, « \r\r\n ».
        text.erase(std::remove(text.begin(), text.end(), '\r'), text.end());
#endif
        std::fputs(before, stdout);
        std::fwrite(text.data(), 1, text.size(), stdout);
        if (*before) std::fputc('\n', stdout);
        std::fflush(stdout);
    };
    CompileSink sink;
    sink.command = [&](const std::string& text) { print("  ", text); };
    sink.note = [&](const std::string& text) { print("  ", text); };
    sink.output = [&](const std::string& text) { print("", text); };
    // Les étapes du projet, avant ou après la compilation. Faux si l'une échoue.
    const auto steps = [&](const std::vector<std::string>& commands, const char* when) {
        if (commands.empty()) return true;
        std::printf("Étapes d'%s la compilation\n", when);
        std::fflush(stdout);
        Compilation compilation;
        const CompileResult result = compilation.steps(commands, *toolchain, build, sink);
        if (!result.started) std::fprintf(stderr, "Erreur : %s\n", result.error.c_str());
        else if (result.code != 0) std::fprintf(stderr, "Une étape d'%s la compilation a échoué (code %d).\n", when, result.code);
        return result.started && result.code == 0;
    };
    if (!build.before.empty()) {
        if (!steps(build.before, "avant")) return 1;
        PreparedBuild again;
        if (!prepareAgain(project, opt.debug, again, err, opt.face, !opt.noIhm)) {
            std::fprintf(stderr, "Erreur : %s\n", err.c_str());
            return 1;
        }
        build = std::move(again);
    }

    const CompilePlan plan = compilePlan(*toolchain, build.request);
    // Rien n'a changé depuis la dernière compilation réussie (0.34.1) : l'exécutable est déjà le bon.
    const std::string fingerprint = buildFingerprint(build, *toolchain, plan);
    std::string said;
    if (!opt.rebuild && buildUpToDate(build, fingerprint, said)) {
        std::printf("Déjà compilé avec %s : rien n'a changé depuis.\n", toolchain->name.c_str());
        printCompileDiagnostics(build, said);
    } else {
        forgetBuild(build);
        std::printf("Compilation avec %s\n", toolchain->name.c_str());
        for (const OptionNote& note : build.notes) std::printf("Attention : %s\n", note.text.c_str());
        for (const std::string& note : plan.notes) std::printf("Attention : %s\n", note.c_str());
        std::fflush(stdout);
        // Chaque source à part, plusieurs à la fois ; un objet que rien n'a touché est repris (0.35).
        Compilation compilation;
        const CompileResult result = compilation.run(*toolchain, build, plan, opt.rebuild, sink);
        if (!result.started) {
            std::fprintf(stderr, "Erreur : %s\n", result.error.c_str());
            return 1;
        }
        said = result.output;
        printCompileDiagnostics(build, said);
        if (result.code != 0) {
            std::fprintf(stderr, "Échec de la compilation (code %d).\n", result.code);
            if (!toolchain->hint.empty()) std::fprintf(stderr, "%s\n", toolchain->hint.c_str());
            return 1;
        }
        // Une étape d'après la compilation peut changer ce qu'elle a produit (le signer) : la marque s'écrit après elles.
        if (!steps(build.after, "après")) return 1;
        recordBuild(build, fingerprint, *toolchain, said);
    }
    std::printf("%s : %s\n", project.isLibrary() && opt.face.empty() ? "Bibliothèque" : "Exécutable", nativePath(build.executable).c_str());
    if (!build.header.empty()) std::printf("En-tête : %s\n", nativePath(build.header).c_str());
    std::string copied;
    if (!deliver(build, copied, err)) {
        std::fprintf(stderr, "Erreur : %s.\n", err.c_str());
        return 1;
    }
    if (!copied.empty()) std::printf("%s\n", copied.c_str());
    if (command == "build") return 0;

    RunPlan launch = planRun(build, opt.programArgs);
    for (const std::string& note : launch.notes) std::printf("%s\n", note.c_str());
    std::fflush(stdout);
    for (const OptionNote& warning : launch.warnings) std::fprintf(stderr, "Attention : %s\n", spoken(warning).c_str());
    if (!launch.error.empty()) {
        std::fprintf(stderr, "Erreur : %s.\n", launch.error.c_str());
        return 1;
    }
    launch.command.input = Command::Input::Inherit;   // ce qui est saisi dans le terminal va au programme
    const int code = runStreaming(launch.command);
    if (const std::string why = explainExit(code); !why.empty()) std::fprintf(stderr, "%s\n", why.c_str());
    return code;
}

}  // namespace

int main(int argc, char** argv)
{
    std::vector<std::string> args;
#if FL_WINDOWS
    // Arguments en UTF-16 puis UTF-8 : les chemins accentués passent tels quels.
    SetConsoleOutputCP(CP_UTF8);
    int wargc = 0;
    wchar_t** wargv = CommandLineToArgvW(GetCommandLineW(), &wargc);
    for (int i = 1; wargv && i < wargc; ++i) args.push_back(narrow(wargv[i]));
    if (wargv) LocalFree(wargv);
    (void)argc;
    (void)argv;
#else
    for (int i = 1; i < argc; ++i) args.push_back(argv[i]);
#endif

    killChildrenOnExit();

    // Sans console (filaire.exe lancé d'un double-clic, ou depuis un terminal) : l'éditeur écrit dans un
    // journal, et une commande en ligne reprend la console du terminal qui l'a lancée.
    const bool console = hasConsole();
    if (!console) {
        bool commandLine = false;
        for (const std::string& a : args) {
            for (const char* k : {"check", "gen", "build", "run", "clean", "diagnose", "toolchains", "embed", "--help", "-h", "/?", "--version"}) {
                if (a == k) commandLine = true;
            }
        }
        if (!commandLine) {
            logToFile();
        } else if (!attachParentConsole()) {
            showError("Cette commande s'utilise dans un terminal : lancez-la avec filaire-console.exe.");
            return 2;
        }
    }

    std::string command = "serve";
    Options opt;
    std::size_t i = 0;
    if (!args.empty() && !args[0].empty() && args[0][0] != '-') {
        static const char* const known[] = {"serve", "check", "gen", "build", "run", "clean", "diagnose", "toolchains", "embed"};
        for (const char* k : known) {
            if (args[0] == k) {
                command = k;
                i = 1;
            }
        }
    }
    for (; i < args.size(); ++i) {
        const std::string& a = args[i];
        const auto next = [&](const char* name) -> std::string {
            if (i + 1 >= args.size()) {
                std::fprintf(stderr, "Erreur : valeur manquante après %s.\n", name);
                std::exit(2);
            }
            return args[++i];
        };
        if (a == "--help" || a == "-h" || a == "/?") {
            usage();
            return 0;
        } else if (a == "--version") {
            std::printf("filaire %s\n", kVersion);
            return 0;
        } else if (a == "--port") {
            opt.port = std::atoi(next("--port").c_str());
        } else if (a == "--toolchain") {
            opt.toolchain = next("--toolchain");
        } else if (a == "--dev") {
            opt.dev = next("--dev");
        } else if (a == "--debug") {
            opt.debug = true;
        } else if (a == "--rebuild") {
            opt.rebuild = true;
        } else if (a == "--face") {
            opt.face = next("--face");
        } else if (a == "--sortie") {
            opt.output = next("--sortie");
            if (opt.output != "exe" && opt.output != "dll" && opt.output != "lib") {
                std::fprintf(stderr, "Erreur : sortie inconnue « %s » (exe, dll ou lib).\n", opt.output.c_str());
                return 2;
            }
        } else if (a == "--bits") {
            opt.bits = next("--bits");
            if (opt.bits != "32" && opt.bits != "64") {
                std::fprintf(stderr, "Erreur : architecture inconnue « %s » (32 ou 64).\n", opt.bits.c_str());
                return 2;
            }
        } else if (a == "--sans-ihm") {
            opt.noIhm = true;
        } else if (a == "--no-browser") {
            opt.noBrowser = true;
        } else if (a == "--app") {
            opt.open = static_cast<int>(OpenMode::App);
        } else if (a == "--navigateur" || a == "--browser") {
            opt.open = static_cast<int>(OpenMode::Browser);
        } else if (a == "--") {
            opt.programArgs.emplace();
            for (++i; i < args.size(); ++i) opt.programArgs->push_back(args[i]);
        } else if (!a.empty() && a[0] == '-') {
            std::fprintf(stderr, "Erreur : option inconnue « %s ». Voir « filaire --help ».\n", a.c_str());
            return 2;
        } else {
            opt.positional.push_back(a);
        }
    }

    std::error_code ec;
    if (!opt.dev.empty()) setResourceDevRoot(fs::absolute(toPath(opt.dev), ec));

    if (command == "embed") {
        if (opt.positional.size() != 2) {
            std::fprintf(stderr, "Usage : filaire embed <dossier des sources> <fichier.cpp>\n");
            return 2;
        }
        std::string err;
        if (!writeEmbeddedAssets(toPath(opt.positional[0]), toPath(opt.positional[1]), err)) {
            std::fprintf(stderr, "Erreur : %s\n", err.c_str());
            return 1;
        }
        std::printf("Ressources embarquées dans %s\n", opt.positional[1].c_str());
        return 0;
    }
    if (command == "toolchains") {
        const std::vector<Toolchain> toolchains = detectToolchains();
        if (toolchains.empty()) std::printf("Aucun compilateur C++ trouvé (g++, clang++ ou MSVC).\n");
        for (const Toolchain& t : toolchains) {
            std::printf("%-6s %-28s %s\n", t.id.c_str(), t.name.c_str(), t.exe.c_str());
            if (!t.target.empty()) std::printf("       Cible : %s\n", t.target.c_str());
            if (!t.hint.empty()) std::printf("       Attention : %s\n", t.hint.c_str());
        }
        // Celui d'un projet qui dit son architecture, quand ce n'est pas celle du premier.
        for (const char* bits : {"32", "64"}) {
            Toolchain t;
            std::string why;
            if (toolchains.empty() || targetBits(toolchains.front().target) == std::atoi(bits)) continue;
            if (toolchainFor(bits, toolchains.front(), t, why)) std::printf("Pour un projet en %s bits : %s, %s\n", bits, t.name.c_str(), t.exe.c_str());
            else std::printf("Pour un projet en %s bits : aucun compilateur trouvé.\n", bits);
        }
        return toolchains.empty() ? 1 : 0;
    }
    if (command == "serve") {
        if (opt.port <= 0 || opt.port > 65535) {
            std::fprintf(stderr, "Erreur : port invalide.\n");
            return 2;
        }
        // Sans dossier indiqué, l'éditeur reprend le workspace où on l'avait laissé (voir rememberWorkspace).
        std::string wanted = opt.positional.empty() ? lastWorkspace() : opt.positional[0];
        if (opt.positional.empty() && (wanted.empty() || !fs::is_directory(toPath(wanted), ec))) wanted = "workspace";
        const fs::path root = fs::absolute(toPath(wanted), ec);
        ServeOptions serve;
        serve.port = opt.port;
        serve.open = opt.open >= 0 ? static_cast<OpenMode>(opt.open) : console ? OpenMode::Browser : OpenMode::App;
        if (opt.noBrowser) serve.open = OpenMode::None;
        // Sans console, rien d'autre que la fenêtre ne peut arrêter l'outil.
        serve.quitWithWindow = serve.open == OpenMode::App || !console;
        return runServer(root, serve);
    }
    return commandProject(command, opt);
}
