#include "toolchain.h"

#include <algorithm>
#include <cstdlib>
#include <set>
#include <system_error>

#include "tiers.h"

#if FL_WINDOWS
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace fl {

Json Toolchain::toJson() const
{
    Json j = Json::object();
    j.set("id", id);
    j.set("name", name);
    j.set("path", exe);
    if (!target.empty()) j.set("target", target);
    if (const int bits = targetBits(target)) j.set("bits", bits);
    if (!hint.empty()) j.set("hint", hint);
    return j;
}

namespace {

std::string firstLine(const std::string& s)
{
    const std::size_t end = s.find_first_of("\r\n");
    return trim(end == std::string::npos ? s : s.substr(0, end));
}

#if FL_WINDOWS
// Les dossiers où MinGW et LLVM s'installent d'ordinaire : ceux d'un compilateur 64 bits, ou 32.
std::vector<std::string> usualDirs(int bits)
{
    std::vector<std::string> dirs = {"C:\\msys64\\ucrt64\\bin", "C:\\msys64\\mingw64\\bin", "C:\\msys64\\clang64\\bin",
                                     "C:\\mingw64\\bin",        "C:\\w64devkit\\bin",       "C:\\TDM-GCC-64\\bin",
                                     "C:\\MinGW\\bin",          "C:\\Program Files\\mingw64\\bin",
                                     "C:\\Program Files\\LLVM\\bin"};
    if (bits == 32) dirs = {"C:\\msys64\\mingw32\\bin", "C:\\mingw32\\bin", "C:\\TDM-GCC-32\\bin", "C:\\Program Files (x86)\\mingw32\\bin", "C:\\MinGW\\bin"};
    const std::string local = getEnv("LOCALAPPDATA");
    if (!local.empty()) dirs.push_back(local + (bits == 32 ? "\\Programs\\mingw32\\bin" : "\\Programs\\w64devkit\\bin"));
    return dirs;
}
#endif

// Cherche un compilateur dans le PATH puis, sous Windows, aux emplacements MinGW habituels.
bool locate(const std::string& program, const std::string& envOverride, std::string& exe, std::string& binDir)
{
    binDir.clear();
    const std::string forced = getEnv(envOverride);
    std::error_code ec;
    if (!forced.empty() && fs::is_regular_file(toPath(forced), ec)) {
        exe = forced;
        binDir = nativePath(toPath(forced).parent_path());
        return true;
    }
    exe = findInPath(program);
    if (!exe.empty()) return true;
#if FL_WINDOWS
    for (const std::string& dir : usualDirs(64)) {
        const fs::path candidate = toPath(dir) / toPath(program + ".exe");
        if (fs::is_regular_file(candidate, ec)) {
            exe = nativePath(candidate);
            binDir = dir;   // hors du PATH : le compilateur a besoin de ce dossier pour ses DLL
            return true;
        }
    }
#endif
    return false;
}

#if FL_WINDOWS
// Nom court 8.3 d'un chemin (C:/PROGRA~1/... avec des barres inverses) ; le chemin d'origine si le
// volume n'en a pas.
std::string shortPath(const std::string& path)
{
    const std::wstring wide = widen(path);
    const DWORD needed = GetShortPathNameW(wide.c_str(), nullptr, 0);   // zéro terminal compris
    if (needed == 0) return path;
    std::wstring buf(static_cast<std::size_t>(needed), L'\0');
    const DWORD written = GetShortPathNameW(wide.c_str(), &buf[0], needed);
    if (written == 0 || written >= needed) return path;
    buf.resize(static_cast<std::size_t>(written));
    return narrow(buf);
}
#endif

// GCC installé dans un dossier dont le chemin contient une espace (« Program Files », par exemple) :
// son pilote coupe en deux le chemin de default-manifest.o et l'édition de liens échoue avec
// « ld.exe: cannot find C:/Program » (bogue GCC driver/98175). Parade : appeler g++ par son nom
// court 8.3, sans espace, et lui interdire de recalculer son chemin réel (-no-canonical-prefixes) ;
// tous ses chemins internes découlent alors de ce nom court. Sans nom court disponible, il ne reste
// qu'à prévenir l'utilisateur.
void avoidSpacesInGccPath(Toolchain& t)
{
#if FL_WINDOWS
    if (t.exe.find(' ') == std::string::npos) return;
    // Seul le dossier est abrégé : « g++.exe » n'a pas de forme 8.3 lisible (le « + » y est interdit).
    const fs::path full = toPath(t.exe);
    const std::string dir = shortPath(nativePath(full.parent_path()));
    const std::string exe = dir + "\\" + fromPath(full.filename());
    if (exe.find(' ') == std::string::npos) {
        t.exe = exe;
        if (!t.binDir.empty()) t.binDir = dir;
        t.extraArgs.push_back("-no-canonical-prefixes");
        return;
    }
    t.hint = "g++ est installé dans un dossier dont le chemin contient une espace (" + t.exe +
             "). GCC échoue alors à l'édition de liens (« cannot find C:/Program »). Déplacez MinGW dans un "
             "dossier sans espace, par exemple C:\\mingw64, puis mettez le PATH à jour.";
#else
    (void)t;
#endif
}

std::string toBackslashes(std::string s)
{
    for (char& c : s)
        if (c == '/') c = '\\';
    return s;
}

// Ce pour quoi g++ ou clang++ compile : « x86_64-w64-mingw32 », « aarch64-linux-gnu »… Un exécutable n'est
// bon que pour sa cible : un dossier de projet partagé entre deux machines (un PC ARM et un PC Intel) se
// recompile sur chacune (voir buildFingerprint). Vide si le compilateur ne le dit pas.
std::string targetOf(const Toolchain& t)
{
    Command c;
    c.exe = t.exe;
    c.args = t.extraArgs;
    c.args.push_back("-dumpmachine");
    c.pathPrepend = t.binDir;
    std::string text;
    return runCapture(c, text) == 0 ? firstLine(text) : std::string();
}

// Un compilateur 32 bits : son nom le dit. Pour un processeur x86, g++ et clang++ calculent sur les nombres à virgule avec les
// instructions SSE2, comme en 64 bits : sans elles, g++ les garde sur les 80 bits de l'ancien coprocesseur, et le dernier
// chiffre d'un résultat n'est plus celui d'un programme 64 bits.
void settle(Toolchain& t)
{
    t.name = t.name.substr(0, t.name.find(','));   // celui d'un compilateur 32 bits qui fait aussi le 64
    if (targetBits(t.target) != 32) return;
    t.name += ", 32 bits";
    if (t.id != "msvc" && startsWith(t.target, "i")) t.extraArgs.insert(t.extraArgs.end(), {"-msse2", "-mfpmath=sse"});
}

// Demande à g++ ou à clang++ sa version et sa cible. Faux s'il ne répond pas.
bool ask(Toolchain& t)
{
    const bool gcc = t.id == "gcc";
    if (gcc) avoidSpacesInGccPath(t);
    Command c;
    c.exe = t.exe;
    c.args = t.extraArgs;
    for (const char* option : {"-dumpfullversion", "-dumpversion"})
        if (gcc) c.args.push_back(option);
    if (!gcc) c.args = {"--version"};
    c.pathPrepend = t.binDir;
    std::string text;
    if (runCapture(c, text) != 0) return false;
    std::string version = firstLine(text);
    if (!gcc) {
        const std::size_t pos = version.find("version ");
        version = pos == std::string::npos ? std::string() : version.substr(pos + 8);
        version = version.substr(0, version.find(' '));
    }
    t.name = gcc ? "g++" : "clang++";
    if (!version.empty()) t.name += " " + version;
    t.target = targetOf(t);
    settle(t);
    return true;
}

// Fait compiler g++ ou clang++ pour l'autre architecture, avec -m32 ou -m64. Il accepte l'option même s'il lui manque les
// bibliothèques de cette taille : interrogé sur celle du C++, il ne la trouve pas, ou nomme celle qu'il a d'ordinaire, parfois
// par un autre chemin (le g++ de WinLibs, sous Windows).
bool switchBits(Toolchain& t, int bits)
{
    const auto library = [&t]() {
        Command c;
        c.exe = t.exe;
        c.args = t.extraArgs;
        c.args.push_back("-print-file-name=libstdc++.a");
        c.pathPrepend = t.binDir;
        std::string text;
        return toPath(runCapture(c, text) == 0 ? firstLine(text) : std::string());
    };
    const fs::path usual = library();
    t.extraArgs.push_back(bits == 32 ? "-m32" : "-m64");
    const fs::path other = library();
    std::error_code ec;
    const std::size_t dash = t.target.find('-');
    if (dash == std::string::npos || !fs::is_regular_file(other, ec) || fs::equivalent(other, usual, ec)) return false;
    t.target = (bits == 32 ? "i686" : "x86_64") + t.target.substr(dash);
    settle(t);
    return true;
}

#if FL_WINDOWS
// Où déplier un second compilateur : dans le dossier qui tient le premier, « C:\outils » pour « C:\outils\mingw64\bin\g++.exe ». Un
// MinGW dont le chemin a une espace ne se lie pas (avoidSpacesInGccPath) : « C:\ », alors.
fs::path unpackHere(const Toolchain& chosen)
{
    const fs::path home = chosen.id == "gcc" ? toPath(chosen.exe).parent_path().parent_path().parent_path() : fs::path();
    return home.empty() || fromPath(home).find(' ') != std::string::npos ? toPath("C:\\") : home;
}
#endif

// Les g++ (ou clang++) de ce poste, du plus proche de celui-ci au plus lointain : dans les dossiers voisins du sien — « mingw32 »
// à côté de « mingw64 », ou une archive dépliée là —, dans le PATH, puis où MinGW s'installe d'ordinaire.
std::vector<std::string> neighbours(const Toolchain& chosen, const std::string& program, int bits)
{
    const std::string prefix = std::string(bits == 32 ? "i686" : "x86_64") + (FL_WINDOWS ? "-w64-mingw32-" : "-linux-gnu-");
    std::vector<std::string> out;
    std::error_code ec;
    const auto look = [&](const fs::path& dir) {
        for (const std::string& name : {program, prefix + program}) {
            const std::string exe = nativePath(dir / toPath(name + exeSuffix()));
            if (exe != chosen.exe && fs::is_regular_file(toPath(exe), ec) && std::find(out.begin(), out.end(), exe) == out.end()) out.push_back(exe);
        }
    };
    const auto children = [&ec](const fs::path& parent) {
        std::vector<fs::path> dirs;
        for (fs::directory_iterator it(parent, fs::directory_options::skip_permission_denied, ec), end; !ec && it != end; it.increment(ec)) dirs.push_back(it->path());
        std::sort(dirs.begin(), dirs.end());
        return dirs;
    };
    std::vector<fs::path> homes{toPath(chosen.exe).parent_path().parent_path().parent_path()};
#if FL_WINDOWS
    homes.push_back(unpackHere(chosen));
#endif
    for (const fs::path& home : homes) {
        for (const fs::path& dir : children(home)) {
            look(dir / "bin");
            look(dir / (bits == 32 ? "mingw32" : "mingw64") / "bin");
        }
    }
    for (const std::string& dir : pathDirs()) look(toPath(dir));
#if FL_WINDOWS
    for (const std::string& dir : usualDirs(bits)) look(toPath(dir));
    for (const fs::path& dir : children(toPath("C:\\Qt\\Tools"))) look(dir / "bin");   // ceux que Qt apporte : mingw1120_64, mingw810_32
#endif
    return out;
}

// La version d'un compilateur, d'après son nom : « g++ 14.2.0, 32 bits » donne 14, 2, 0.
std::vector<int> versionOf(const Toolchain& t)
{
    std::vector<int> out;
    std::size_t i = t.name.find(' ');
    while (i < t.name.size() && t.name[i + 1] >= '0' && t.name[i + 1] <= '9') {
        out.push_back(std::atoi(t.name.c_str() + i + 1));
        i = t.name.find_first_not_of("0123456789", i + 1);
        if (i == std::string::npos || t.name[i] != '.') break;
    }
    return out;
}

}  // namespace

int targetBits(const std::string& target)
{
    const std::string arch = toLowerAscii(target.substr(0, target.find('-')));
    if (arch.find("64") != std::string::npos) return 64;   // x86_64, aarch64, x64
    if (arch == "x86" || startsWith(arch, "arm") || (arch.size() == 4 && arch[0] == 'i' && endsWith(arch, "86"))) return 32;
    return 0;
}

bool toolchainFor(const std::string& bits, const Toolchain& chosen, Toolchain& out, std::string& why)
{
    const int wanted = bits == "32" ? 32 : 64;
    out = chosen;
    if (bits.empty() || targetBits(chosen.target) == wanted) return true;
    std::error_code ec;
    const std::string forced = wanted == 32 ? getEnv("FILAIRE_GXX32") : std::string();
    if (!forced.empty()) {
        Toolchain t;
        t.id = "gcc";
        t.exe = forced;
        t.binDir = nativePath(toPath(forced).parent_path());
        if (fs::is_regular_file(toPath(forced), ec) && ask(t) && targetBits(t.target) == wanted) {
            out = t;
            return true;
        }
        why = "La variable d'environnement FILAIRE_GXX32 nomme « " + forced + " », qui n'est pas un compilateur 32 bits.";
        return false;
    }
    if (chosen.id == "msvc") {
        // Visual Studio a les deux : un autre fichier prépare l'environnement de cl.exe.
        const fs::path other = toPath(chosen.exe).parent_path() / "vcvars32.bat";
        if (wanted == 32 && fs::is_regular_file(other, ec)) {
            out.exe = nativePath(other);
            out.target = "x86";
            settle(out);
            return true;
        }
    } else if (Toolchain same = chosen; switchBits(same, wanted)) {
        out = same;
        return true;
    }
    // Un autre compilateur de la même famille ; à défaut, un g++. Le plus récent de ceux qui conviennent.
    for (const char* id : {"clang", "gcc"}) {
        if (chosen.id != id && std::string(id) != "gcc") continue;
        Toolchain best;
        for (const std::string& exe : neighbours(chosen, std::string(id) == "gcc" ? "g++" : "clang++", wanted)) {
            Toolchain t;
            t.id = id;
            t.exe = exe;
            t.binDir = nativePath(toPath(exe).parent_path());
            if (ask(t) && targetBits(t.target) == wanted && (best.exe.empty() || versionOf(best) < versionOf(t))) best = t;
        }
        if (best.exe.empty()) continue;
        out = best;
        return true;
    }
    const std::string size = std::to_string(wanted);
    why = "Ce poste n'a pas de compilateur " + size + " bits. ";
#if FL_WINDOWS
    why += "Dépliez l'archive d'un MinGW-w64 « " + std::string(wanted == 32 ? "i686" : "x86_64") + " » dans " + nativePath(unpackHere(chosen)) + " : Filaire l'y trouvera.";
#else
    why += "Installez " + std::string(wanted == 32 ? "g++-multilib" : "un g++ 64 bits") + ".";
#endif
    return false;
}

std::vector<Toolchain> detectToolchains()
{
    std::vector<Toolchain> out;

    {
        Toolchain t;
        t.id = "gcc";
        if (locate("g++", "FILAIRE_GXX", t.exe, t.binDir) && ask(t)) out.push_back(t);
    }
    {
        Toolchain t;
        t.id = "clang";
        if (locate("clang++", "FILAIRE_CLANGXX", t.exe, t.binDir) && ask(t)) out.push_back(t);
    }
#if FL_WINDOWS
    {
        // MSVC : vswhere donne le dossier d'installation ; vcvars64.bat prépare l'environnement de cl.exe.
        std::string pf = getEnv("ProgramFiles(x86)");
        if (pf.empty()) pf = "C:\\Program Files (x86)";
        const std::string vswhere = pf + "\\Microsoft Visual Studio\\Installer\\vswhere.exe";
        std::error_code ec;
        if (fs::is_regular_file(toPath(vswhere), ec)) {
            Command c;
            c.exe = vswhere;
            c.args = {"-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                      "-property", "installationPath", "-utf8"};
            std::string text;
            if (runCapture(c, text) == 0) {
                const std::string install = firstLine(text);
                const std::string vcvars = install + "\\VC\\Auxiliary\\Build\\vcvars64.bat";
                if (!install.empty() && fs::is_regular_file(toPath(vcvars), ec)) {
                    Toolchain t;
                    t.id = "msvc";
                    t.exe = vcvars;
                    t.name = "MSVC (Visual Studio)";
                    t.target = "x64";   // vcvars64.bat : le compilateur 64 bits pour processeurs x86
                    for (const char* year : {"2026", "2022", "2019", "2017"})
                        if (install.find(std::string("\\") + year + "\\") != std::string::npos)
                            t.name = std::string("MSVC (Visual Studio ") + year + ")";
                    out.push_back(t);
                }
            }
        }
    }
#endif
    return out;
}

namespace {

std::string builtName(const BuildRequest& request)
{
#if FL_WINDOWS
    if (request.output == "dll") return request.exeName + ".dll";
    if (request.output == "lib") return request.exeName + ".lib";
#else
    if (request.output == "dll") return "lib" + request.exeName + ".so";
    if (request.output == "lib") return "lib" + request.exeName + ".a";
#endif
    return request.exeName + exeSuffix();
}

// Un outil qui accompagne le compilateur : le premier de ces noms dans son dossier ; vide s'il n'y en a aucun.
std::string companion(const Toolchain& toolchain, const std::vector<std::string>& names)
{
    std::vector<fs::path> dirs;
    if (!toolchain.binDir.empty()) dirs.push_back(toPath(toolchain.binDir));
    if (toPath(toolchain.exe).has_parent_path()) dirs.push_back(toPath(toolchain.exe).parent_path());
    std::error_code ec;
    for (const fs::path& dir : dirs)
        for (const std::string& name : names) {
            const fs::path file = dir / toPath(name + exeSuffix());
            if (fs::is_regular_file(file, ec)) return nativePath(file);
        }
    return std::string();
}

// L'archiveur, qui fait une bibliothèque statique des objets de g++ ou de clang++ : celui qui accompagne le compilateur,
// sinon celui du PATH.
std::string archiver(const Toolchain& toolchain)
{
    const std::string own = companion(toolchain, {"ar", "llvm-ar"});
    return own.empty() ? "ar" : own;
}

#if FL_WINDOWS
// windres, qui fait un objet d'un fichier de ressources : celui qui accompagne le compilateur — d'un compilateur croisé,
// celui de son préfixe —, sinon celui du PATH ; vide s'il n'y en a pas.
std::string resourceCompiler(const Toolchain& toolchain)
{
    const std::string own = fromPath(toPath(toolchain.exe).stem());   // « x86_64-w64-mingw32-g++ »
    const std::size_t dash = own.rfind('-');
    std::vector<std::string> names = {"windres", "llvm-windres"};
    if (dash != std::string::npos) names.insert(names.begin(), own.substr(0, dash + 1) + "windres");
    const std::string found = companion(toolchain, names);
    return found.empty() ? findInPath("windres") : found;
}
#endif

// --- Les options du projet (options.h) ---

void addAll(std::vector<std::string>& args, const std::vector<std::string>& more)
{
    args.insert(args.end(), more.begin(), more.end());
}

// Chaque ligne de la liste, coupée en arguments : « -include debut.h » en donne deux.
void addLines(std::vector<std::string>& args, const std::vector<std::string>& lines)
{
    for (const std::string& line : lines) addAll(args, splitArguments(line));
}

// L'optimisation et les informations de débogage : celles du mode, sauf si le projet en dit d'autres.
std::string optimization(const BuildRequest& request)
{
    return request.options.optimize.empty() ? (request.debug ? "0" : "2") : request.options.optimize;
}

std::string symbols(const BuildRequest& request)
{
    return request.options.symbols.empty() ? (request.debug ? "normal" : "") : request.options.symbols;
}

// Un source que Filaire a copié de son runtime : ce qu'un compilateur à venir y trouverait à redire n'est pas à celui qui
// écrit le projet. Les fichiers générés de ses VI, eux, portent ses nœuds de code.
bool ownRuntime(const std::string& source)
{
    if (!startsWith(source, "gen/")) return false;
    for (const char* ending : {"_transport.cpp", "_codecs.cpp", "_calc.cpp", "/video_avi.cpp"})
        if (endsWith(source, ending)) return true;
    return false;
}

// Les avertissements que le projet demande à g++ et à clang++. « strict » ajoute -Wconversion aux seuls fichiers écrits à la
// main : le code généré convertit partout où le diagramme le fait.
void addWarnings(std::vector<std::string>& args, const BuildRequest& request, const std::string& source)
{
    const std::string& level = request.options.warnings;
    const bool written = !startsWith(source, "gen/");
    if (ownRuntime(source)) return;
    if (level == "none") args.push_back("-w");
    if (level == "all" || level == "extra" || level == "strict") args.push_back("-Wall");
    if (level == "extra" || level == "strict") args.push_back("-Wextra");
    if (level == "strict") {
        addAll(args, {"-Wpedantic", "-Wshadow"});
        if (written) args.push_back("-Wconversion");
    }
    if (request.options.werror.value_or(false)) args.push_back("-Werror");
}

// Des options du projet, celles que prend aussi une source de l'outil (BuildRequest::own) : la machine et la bibliothèque du C++
// pour lesquelles il compile. Sans elles, son objet n'irait pas avec les autres.
std::vector<std::string> targetOptions(const BuildRequest& request, bool msvc)
{
    std::vector<std::string> written, kept;
    addLines(written, request.options.flags);
    addLines(written, request.options.cxxflags);
    if (msvc)   // la sorte de ses conteneurs, que l'édition de liens veut la même partout
        for (const std::string& define : request.options.defines) written.push_back("/D" + define);
    for (std::string option : written) {
        if (msvc && startsWith(option, "-")) option[0] = '/';
        const bool taken = msvc ? option == "/MD" || option == "/MDd" || option == "/MT" || option == "/MTd" || startsWith(option, "/D_DEBUG") || startsWith(option, "/D_ITERATOR_DEBUG_LEVEL")
                                : startsWith(option, "-m") || startsWith(option, "-stdlib=") || startsWith(option, "--target=");
        if (taken) kept.push_back(option);
    }
    return kept;
}

bool named(const std::vector<std::string>& sources, const std::string& source)
{
    return std::find(sources.begin(), sources.end(), source) != sources.end();
}

// La norme d'un fichier C, avec les extensions que ses auteurs attendent (M_PI, strdup…) : « c17 » donne « gnu17 ». Le C23
// par son premier nom, que tous les compilateurs connaissent.
std::string gnuStandard(const std::string& cstandard)
{
    return cstandard == "c23" ? "gnu2x" : "gnu" + cstandard.substr(1);
}

// Une bibliothèque nommée par le projet.
struct Library {
    std::string file;   // le fichier trouvé, vu de buildDir ; vide : à l'éditeur de liens de la trouver
    std::string name;   // son nom, sans « lib » ni extension : « user32 »
    std::string dir;    // le dossier où elle est, quand elle y a été trouvée par son nom
};

// Cherche une bibliothèque : un fichier, s'il est nommé par son chemin ou avec son extension ; sinon son nom, dans les
// dossiers de bibliothèques du projet — les systèmes n'écrivent pas tous « foo » de la même façon.
Library findLibrary(const BuildRequest& request, const std::string& text, bool msvc)
{
    Library lib;
    std::error_code ec;
    const auto exists = [&](const std::string& path) { return fs::is_regular_file(request.buildDir / toPath(path), ec); };
    const std::string leaf = fromPath(toPath(text).filename());
    const std::string lower = toLowerAscii(leaf);
    bool file = text.find_first_of("/\\") != std::string::npos;
    std::string stem = leaf;
    for (const char* extension : {".dll.a", ".a", ".lib", ".dll", ".so", ".dylib", ".o", ".obj"})
        if (endsWith(lower, extension)) {
            file = true;
            stem = leaf.substr(0, leaf.size() - std::string(extension).size());
            if (startsWith(stem, "lib") && std::string(extension) != ".lib" && std::string(extension) != ".dll") stem = stem.substr(3);
            break;
        }
    lib.name = stem;
    if (file) {
        // Un chemin est déjà vu de buildDir (prepareBuild) ; un nom de fichier se cherche dans les dossiers du projet.
        if (text != leaf) {
            lib.file = text;
            return lib;
        }
        for (const std::string& dir : request.options.libdirs)
            if (exists(dir + "/" + leaf)) {
                lib.file = dir + "/" + leaf;
                return lib;
            }
        return lib;
    }
#if FL_WINDOWS
    const std::vector<std::string> shapes = msvc ? std::vector<std::string>{".lib", "lib*.lib", "lib*.a"}
                                                 : std::vector<std::string>{"lib*.a", ".lib", "lib*.lib", "lib*.dll.a", ".dll.a", ".a", "lib*.dll", ".dll"};
#else
    (void)msvc;
    const std::vector<std::string> shapes = {"lib*.so", "lib*.dylib", "lib*.a"};
#endif
    for (const std::string& dir : request.options.libdirs)
        for (const std::string& shape : shapes) {
            const std::size_t star = shape.find('*');
            const std::string candidate = dir + "/" + (star == std::string::npos ? text + shape : shape.substr(0, star) + text + shape.substr(star + 1));
            if (!exists(candidate)) continue;
            lib.file = candidate;
            lib.dir = dir;
            return lib;
        }
    return lib;
}

// Un fichier vu de buildDir, en entier : ce que l'empreinte de la compilation lit.
std::string wholePath(const BuildRequest& request, const std::string& path)
{
    std::error_code ec;
    return fromPath(fs::absolute(request.buildDir / toPath(path), ec).lexically_normal());
}

// Le nom de l'objet d'un source : « gen/vi_Main.cpp » donne vi_Main ; « ../blocs/filtre.cpp », blocs_filtre ;
// « ../code/util/a.c », code_util_a. Un bloc C++ du projet peut porter le nom d'un fichier généré, et deux dossiers de code/
// un fichier du même nom. names retient ceux qui sont pris.
std::string objectName(const std::string& source, std::set<std::string>& names)
{
    std::string path = source;
    if (startsWith(path, "gen/")) path = path.substr(4);
    else if (startsWith(path, "../")) path = path.substr(3);
    const std::size_t dot = path.rfind('.');
    if (dot != std::string::npos && dot > path.rfind('/') + 1) path = path.substr(0, dot);
    std::replace(path.begin(), path.end(), '/', '_');
    std::string name = path;
    for (int k = 2; !names.insert(toLowerAscii(name)).second; ++k) name = path + "_" + std::to_string(k);
    return name;
}

bool isC(const std::string& source)
{
    return startsWith(source, "../code/") && endsWith(toLowerAscii(source), ".c");   // un fichier libre du projet, en C
}

}  // namespace

fs::path builtExecutable(const BuildRequest& request)
{
    return request.buildDir / "bin" / toPath(builtName(request));
}

namespace {

// La ligne de MSVC : cl.exe n'est utilisable qu'après vcvars64.bat (vcvars32.bat, en 32 bits), et les deux sont enchaînés dans le même cmd.exe. Une
// seule commande compile tout et lie ; /MP : plusieurs sources à la fois (0.35). Il en faut une par source quand deux
// sources ont le même nom (leurs objets se remplaceraient), ou quand le projet a des options pour un seul langage.
std::string msvcLine(const Toolchain& toolchain, const BuildRequest& request, const std::string& exeRel, std::vector<std::string>& libraries)
{
    const bool dll = request.output == "dll", lib = request.output == "lib";
    const CompileOptions& o = request.options;
    const auto quoted = [](const std::string& text) { return " \"" + text + "\""; };
    const auto lines = [](const std::vector<std::string>& list) {
        std::string out;
        for (const std::string& l : list) out += " " + l;   // telles qu'on les a écrites : cmd les lit comme on les taperait
        return out;
    };

    // Les options communes à tous les sources. Le C++23 n'a pas encore son nom : /std:c++latest ; le C++11, plus de sien.
    const int year = standardYear(request.standard);
    std::string common = std::string(" /std:") + (year >= 23 ? "c++latest" : year < 14 ? "c++14" : request.standard);
    if (request.cstandard != "c11" && standardYear(request.cstandard) < 89) common += std::string(" /std:") + (request.cstandard == "c23" ? "clatest" : request.cstandard);
    common += " /EHsc /utf-8";
    // Le préprocesseur conforme (0.28) : __VA_OPT__, et __VA_ARGS__ transmis comme le font les autres compilateurs.
    if (request.conformingPreprocessor) common += " /Zc:preprocessor";
    const std::string level = optimization(request);
    common += level == "0" || level == "g" ? " /Od" : level == "1" || level == "s" ? " /O1" : level == "fast" ? " /O2 /fp:fast" : " /O2";
    const std::string debugging = symbols(request);
    if (debugging == "normal" || debugging == "full") common += " /Zi";
    if (request.debug && !request.plain) common += " /DFL_DEBUG";
    common += o.warnings == "none" ? " /w" : o.warnings == "all" ? " /W3" : o.warnings == "extra" || o.warnings == "strict" ? " /W4" : "";
    if (o.warnings == "strict") common += " /permissive-";
    if (o.werror.value_or(false)) common += " /WX";
    for (const std::string& define : o.defines) common += " /D" + quoted(replaceAll(define, "\"", "\\\"")).substr(1);
    // Une bibliothèque statique prend la bibliothèque C du programme qui la recevra : /MD, le choix d'office d'un projet
    // de Visual Studio. Un programme et une DLL gardent la leur, comprise dans le fichier (/MT, celui de cl).
    if (lib) common += request.debug ? " /c /MDd" : " /c /MD";
    if (dll) common += " /LD";
    for (const std::string& dir : request.includeDirs) common += " /I\"" + toBackslashes(dir) + "\"";
    common += lines(o.flags);

    // Ce que l'édition de liens reçoit après « /link » : la bibliothèque d'importation de la DLL, <exe>.dll.lib (<exe>.lib est
    // le nom de la bibliothèque statique), puis ce que demande le projet.
    std::string link;
    if (dll) link += " /IMPLIB:\"bin\\" + request.exeName + ".dll.lib\"";
    if (!lib) {
        if (request.windowed) link += request.plain ? " /SUBSYSTEM:WINDOWS" : " /SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup";
        for (const std::string& dir : o.libdirs) link += " /LIBPATH:\"" + toBackslashes(dir) + "\"";
        for (const std::string& name : o.libs) {
            const Library found = findLibrary(request, name, true);
            link += quoted(found.file.empty() ? found.name + ".lib" : toBackslashes(found.file));
            if (!found.file.empty()) libraries.push_back(wholePath(request, found.file));
        }
        link += lines(o.ldflags);
        if (!link.empty()) link = " /link" + link;
    }
    std::string resources, before;
    if (!request.resources.empty() && !lib) {
        before = " && rc /nologo /fo\"obj\\ressources.res\"" + quoted(toBackslashes(request.resources));
        resources = " \"obj\\ressources.res\"";
    }

    std::set<std::string> stems, names;
    bool together = o.cflags.empty() && o.cxxflags.empty();
    for (const std::string& src : request.sources) together = together && stems.insert(toLowerAscii(fromPath(toPath(src).stem()))).second;
    std::string line = "call \"" + toolchain.exe + "\" >nul 2>&1" + before;
    std::string objects;
    // Les sources de l'outil dans un projet textuel, d'abord : leurs options ne sont pas celles du projet.
    std::vector<std::string> sources;
    std::string mine;
    for (const std::string& src : request.sources) {
        if (!named(request.own, src)) {
            sources.push_back(src);
            continue;
        }
        mine += quoted(toBackslashes(src));
        objects += quoted("obj\\" + objectName(src, names) + ".obj");
    }
    if (!mine.empty()) line += " && cl /nologo /MP /c /std:c++17 /EHsc /utf-8 /O2" + lines(targetOptions(request, true)) + " /Fo\"obj\\\\\"" + mine;
    if (together) {
        line += " && cl /nologo /MP" + common + " /Fo\"obj\\\\\" /Fd\"obj\\\\\"";
        if (!lib) line += " /Fe\"" + toBackslashes(exeRel) + "\"";
        if (!lib) line += objects;
        for (const std::string& src : sources) {
            line += quoted(toBackslashes(src));
            objects += " \"obj\\" + fromPath(toPath(src).stem()) + ".obj\"";
        }
        if (!lib) line += resources + link;
    } else {
        for (const std::string& src : sources) {
            const std::string object = "obj\\" + objectName(src, names) + ".obj";
            line += " && cl /nologo" + common + (lib ? "" : " /c") + lines(isC(src) ? o.cflags : o.cxxflags) + " /Fo\"" + object + "\" /Fd\"obj\\\\\"" + quoted(toBackslashes(src));
            objects += quoted(object);
        }
        if (!lib) line += std::string(" && cl /nologo") + (dll ? " /LD" : "") + (debugging.empty() || debugging == "none" ? "" : " /Zi") + " /Fe\"" + toBackslashes(exeRel) + "\"" + objects + resources + link;
    }
    // Les objets se nomment un par un : obj peut en garder d'une compilation précédente.
    if (lib) line += " && lib /nologo /OUT:\"" + toBackslashes(exeRel) + "\"" + objects;
    return line;
}

}  // namespace

CompilePlan compilePlan(const Toolchain& toolchain, const BuildRequest& request)
{
    CompilePlan plan;
    Command base;
    base.cwd = nativePath(request.buildDir);
    const std::string exeRel = "bin/" + builtName(request);
    const bool dll = request.output == "dll", lib = request.output == "lib";

    // La fenêtre de bureau d'une vue : Dear ImGui, compilée avec le programme, et SDL3, liée. Ce qui l'empêche de se
    // compiler ici — le dossier « tiers » manque, ce compilateur n'a pas sa SDL3 — se dit avant toute commande.
    const DesktopKit& desktop = request.desktop;
    std::string sdl;
    if (desktop.wanted) {
        plan.error = desktop.error;
        if (plan.error.empty()) sdl = desktopLibrary(desktop, toolchain, plan.error);
        if (!plan.error.empty()) return plan;
    }

    if (toolchain.id == "msvc") {
        plan.link = base;
        plan.link.shellLine = msvcLine(toolchain, request, exeRel, plan.libraries);
        return plan;
    }

    base.exe = toolchain.exe;
    base.pathPrepend = toolchain.binDir;
    // Les options communes à chaque source.
    const CompileOptions& options = request.options;
    std::vector<std::string> common = toolchain.extraArgs;
    common.push_back("-std=" + request.standard);
    // Un entier signé qui déborde reboucle (0.39), comme le fait déjà un entier sans signe : sans cette option,
    // le C++ laisse ce cas indéfini, et l'optimiseur de g++ ou de clang++ peut en tirer n'importe quoi. cl n'a
    // pas d'option équivalente ; il reboucle de fait. Un projet textuel garde les règles du C++.
    if (!request.plain) common.push_back("-fwrapv");
#if !FL_WINDOWS
    // Les tâches (0.29) : la bibliothèque des fils d'exécution. Sous Windows, MinGW la lie de lui-même
    // quand son modèle de fils l'exige, et cl n'en a pas besoin.
    if (request.threads) common.push_back("-pthread");
#endif
#if !FL_WINDOWS
    // Une bibliothèque : du code qui se place n'importe où, et rien du projet de visible que les fonctions exportées. Deux
    // bibliothèques de Filaire dans un même programme ne se prennent alors pas leurs fonctions l'une à l'autre.
    if (dll || lib) {
        common.push_back("-fPIC");
        // Un projet textuel choisit lui-même ce qu'il montre.
        if (!request.plain) {
            common.push_back("-fvisibility=hidden");
            common.push_back("-fvisibility-inlines-hidden");
        }
    }
#endif
    // Le mode : -g -O0 en Débogage, -O2 sinon, à moins que le projet n'en décide autrement.
    const std::string debugging = symbols(request);
    if (debugging == "normal") common.push_back("-g");
    if (debugging == "full") common.push_back("-g3");
    if (optimization(request) == "fast") addAll(common, {"-O3", "-ffast-math"});   // -Ofast, que clang++ abandonne
    else common.push_back("-O" + optimization(request));
    if (request.debug && !request.plain) common.push_back("-DFL_DEBUG");   // les structures de désactivation liées au mode Débogage
    for (const std::string& define : options.defines) common.push_back("-D" + define);
    for (const std::string& dir : request.includeDirs) {
        common.push_back("-I");
        common.push_back(dir);
    }
    // Un objet par source, dans un dossier par mode et par architecture : passer de Débogage à Release, et retour, ne refait pas tout.
    // Les objets d'une bibliothèque ne sont pas ceux d'un programme : ils ont le leur.
    const bool narrow = targetBits(toolchain.target) == 32;
    const std::string dir = std::string("obj/") + (request.debug ? "debug" : "release") + (dll ? "-dll" : lib ? "-lib" : "") + (narrow ? "-32" : "");
    // Le dossier du cache du poste, un par compilateur et par jeu d'options.
    const auto cached = [&toolchain](const std::string& cache, const std::vector<std::string>& args) {
        const std::string target = thirdPartyTarget(toolchain.target);
        return cache + "/" + toolchain.id + "-" + (target.empty() ? std::string("cible") : target) + "-" +
               thirdPartyKey(toolchain.name + "\n" + toolchain.target + "\n" + toolchain.exe + "\n" + join(args, "\n"));
    };
    // Les sources de l'outil : le runtime du débogage, le même pour tous les projets du poste ; l'IHM d'un projet textuel. -O1 :
    // elles se compilent aussi vite que sans, et chaque bloc passe par celles du débogage.
    std::vector<std::string> own = toolchain.extraArgs;
    for (const char* option : {"-std=c++17", "-fwrapv", "-O1"}) own.push_back(option);
#if !FL_WINDOWS
    own.push_back("-pthread");
#endif
    addAll(own, targetOptions(request, false));
    std::set<std::string> names;
    for (const std::string& src : request.sources) {
        const bool window = desktop.wanted && named(desktop.users, src);   // le runtime de la fenêtre de bureau
        const bool shared = !request.commonCache.empty() && named(request.common, src);
        if (shared || (named(request.own, src) && !(window && !desktop.cache.empty()))) {
            CompileStep step;
            step.source = src;
            step.object = shared ? cached(request.commonCache, own) + "/" + fromPath(toPath(src).stem()) + ".o" : dir + "/" + objectName(src, names) + ".o";
            if (shared) step.shared = request.commonSaid;
            step.command = base;
            step.command.args = own;
            if (window) {
                for (const std::string& define : desktop.defines) step.command.args.push_back("-D" + define);
                for (const std::string& include : desktop.includeDirs) addAll(step.command.args, {"-I", include});
                step.includeDirs = desktop.includeDirs;
            }
            addAll(step.command.args, {"-c", src, "-o", step.object});
            plan.objects.push_back(step);
            continue;
        }
        CompileStep step;
        step.source = src;
        step.object = dir + "/" + objectName(src, names) + ".o";
        step.command = base;
        step.command.args = common;
        addWarnings(step.command.args, request, src);
        // Ses options après celles de Filaire : g++ et clang++ gardent la dernière de deux qui se contredisent.
        addLines(step.command.args, options.flags);
        if (isC(src)) {
            // Un fichier C du projet se compile en C.
            for (std::string& a : step.command.args)
                if (a == "-std=" + request.standard) a = "-std=" + gnuStandard(request.cstandard);
            addLines(step.command.args, options.cflags);
            step.command.args.push_back("-x");
            step.command.args.push_back("c");
        } else {
            addLines(step.command.args, options.cxxflags);
        }
        // Un source du programme qui se sert de Dear ImGui et de SDL3 — le runtime de la fenêtre de bureau : leurs en-têtes,
        // pour lui seul. Les autres ne les voient pas, et passer d'une fenêtre à l'autre ne les fait pas recompiler. Quand le
        // poste a un cache, il est compilé plus bas, avec Dear ImGui : son objet est le même pour tous les projets.
        if (window) {
            if (!desktop.cache.empty()) continue;
            for (const std::string& define : desktop.defines) step.command.args.push_back("-D" + define);
            for (const std::string& include : desktop.includeDirs) {
                step.command.args.push_back("-I");
                step.command.args.push_back(include);
            }
            step.includeDirs = desktop.includeDirs;
        }
        step.command.args.push_back("-c");
        step.command.args.push_back(src);
        step.command.args.push_back("-o");
        step.command.args.push_back(step.object);
        plan.objects.push_back(step);
    }
    if (desktop.wanted) {
        // Dear ImGui : toujours optimisée, sans rien du projet — ni sa norme, ni son mode Débogage. Ses objets sont donc les
        // mêmes pour tous les projets du poste : ils vont dans son cache, un dossier par compilateur et par jeu d'options,
        // et se compilent une fois. Sans cache (le poste ne dit pas où en garder un), avec les objets du projet. Le runtime
        // de la fenêtre (resources/desktop_transport.cpp, copié dans gen/) les y rejoint : il ne dépend pas non plus du
        // projet, et c'est le plus long à compiler de tout le programme. Chaque objet garde l'empreinte de ce que sa
        // compilation a lu (compile.cpp) : une autre version de Filaire, un autre runtime, et il se refait.
        std::vector<std::string> shared = toolchain.extraArgs;
        shared.push_back("-std=c++17");
        shared.push_back("-O2");
        for (const std::string& define : desktop.defines) shared.push_back("-D" + define);
        for (const std::string& include : desktop.includeDirs) {
            shared.push_back("-I");
            shared.push_back(include);
        }
        std::string where = "obj/tiers";
        if (!desktop.cache.empty()) where = cached(desktop.cache, shared);
        const std::string about = "La fenêtre de bureau : ce qu'elle a de commun à tous les projets (Dear ImGui, son runtime)";
        for (const std::string& src : desktop.sources) {
            CompileStep step;
            step.source = src;
            step.object = where + "/" + fromPath(toPath(src).stem()) + ".o";
            step.shared = about;
            step.includeDirs = desktop.includeDirs;
            step.command = base;
            step.command.args = shared;
            step.command.args.push_back("-c");
            step.command.args.push_back(src);
            step.command.args.push_back("-o");
            step.command.args.push_back(step.object);
            plan.objects.push_back(step);
        }
        if (!desktop.cache.empty()) {
            for (const std::string& src : desktop.users) {
                CompileStep step;
                step.source = src;
                step.object = where + "/" + fromPath(toPath(src).stem()) + ".o";
                step.shared = about;
                step.includeDirs = desktop.includeDirs;
                step.command = base;
                step.command.args = shared;
                step.command.args.push_back("-fwrapv");   // comme le reste du programme
#if !FL_WINDOWS
                step.command.args.push_back("-pthread");  // le diagramme a son fil
#endif
                step.command.args.push_back("-c");
                step.command.args.push_back(src);
                step.command.args.push_back("-o");
                step.command.args.push_back(step.object);
                plan.objects.push_back(step);
            }
        }
    }

#if FL_WINDOWS
    // Les ressources du programme ou de la DLL : son icône, sa version. windres en fait un objet comme les autres.
    if (!request.resources.empty() && !lib) {
        const std::string windres = resourceCompiler(toolchain);
        if (windres.empty()) {
            plan.notes.push_back("L'icône et la version ne sont pas posées : windres, qui le fait, n'est pas à côté du compilateur.");
        } else {
            CompileStep step;
            step.source = request.resources;
            step.object = dir + "/" + objectName(request.resources, names) + ".o";
            step.reads = request.resourceFiles;
            step.command = base;
            step.command.exe = windres;
            step.command.args = {"--include-dir", "gen", "-O", "coff"};
            if (narrow) addAll(step.command.args, {"-F", "pe-i386"});   // d'un compilateur des deux architectures, il ferait du 64 bits
            addAll(step.command.args, {request.resources, step.object});
            plan.objects.push_back(step);
        }
    }
#endif

    // Une bibliothèque statique : une archive des objets, sans édition de liens.
    if (lib) {
        plan.link = base;
        plan.link.exe = archiver(toolchain);
        plan.link.args = {"rcs", exeRel};
        for (const CompileStep& step : plan.objects) plan.link.args.push_back(step.object);
        return plan;
    }

    // L'édition de liens.
    plan.link = base;
    plan.link.args = toolchain.extraArgs;
#if !FL_WINDOWS
    if (request.threads) plan.link.args.push_back("-pthread");
#endif
    if (dll) {
        plan.link.args.push_back("-shared");
#if FL_WINDOWS
        // Avec la DLL : sa bibliothèque d'importation pour MinGW, et la liste de ses fonctions, dont MSVC tire la sienne.
        plan.link.args.push_back("-Wl,--out-implib,bin/lib" + request.exeName + ".dll.a");
        plan.link.args.push_back("-Wl,--output-def,bin/" + request.exeName + ".def");
#endif
    }
    plan.link.args.push_back("-o");
    plan.link.args.push_back(exeRel);
    for (const CompileStep& step : plan.objects) plan.link.args.push_back(step.object);
    // SDL3, après les objets qui l'appellent : une bibliothèque statique, dont l'éditeur de liens ne prend que ce qui sert.
    if (desktop.wanted) {
        plan.link.args.push_back(sdl);
        plan.libraries.push_back(sdl);
    }
    // Les bibliothèques du projet, avant celles du système : elles peuvent s'en servir.
    std::set<std::string> searched;
    for (const std::string& name : options.libs) {
        const Library found = findLibrary(request, name, false);
        if (!found.file.empty()) plan.libraries.push_back(wholePath(request, found.file));
#if !FL_WINDOWS
        // Une bibliothèque partagée se donne par son nom : le programme noterait sinon le chemin d'ici.
        const std::string leaf = fromPath(toPath(found.file).filename());
        const bool shared = leaf.find(".so") != std::string::npos || endsWith(leaf, ".dylib");
        const std::string from = shared ? fromPath(toPath(found.file).parent_path()) : std::string();
        if (shared && searched.insert(from).second) addAll(plan.link.args, {"-L", from, "-Wl,-rpath,$ORIGIN"});
        if (shared) {
            plan.link.args.push_back(found.dir.empty() ? "-l:" + leaf : "-l" + found.name);
            continue;
        }
#endif
        plan.link.args.push_back(found.file.empty() ? "-l" + found.name : found.file);
    }
    for (const std::string& where : options.libdirs)
        if (!searched.count(where)) addAll(plan.link.args, {"-L", where});
#if FL_WINDOWS
    // Exécutable autonome : pas de dépendance aux DLL de MinGW (libstdc++, libgcc, winpthread).
    plan.link.args.push_back("-static");
    // Un programme à IHM (0.61) n'a pas de console : sa fenêtre est celle de sa face-avant. Avec cl, c'est son main.cpp
    // qui le demande (#pragma comment(linker, …)).
    if (request.gui) plan.link.args.push_back("-mwindows");
    // Les instruments (0.30), les liaisons (0.35) : les sockets (advapi32, pour la liste des ports, MinGW la
    // lie de lui-même). cl n'a besoin de rien : instrument_transport.cpp et link_transport.cpp demandent leurs
    // bibliothèques par #pragma comment.
    if (request.instruments || request.links) plan.link.args.push_back("-lws2_32");
    // Les requêtes web (0.36) : WinHTTP, la bibliothèque HTTP de Windows (pour cl, web_transport.cpp la
    // demande lui-même).
    if (request.web) plan.link.args.push_back("-lwinhttp");
    // Le système (0.48) : l'écran, le clavier, la souris et les fenêtres (user32), l'utilisateur et le registre
    // (advapi32). MinGW les lie d'ordinaire de lui-même ; les nommer ne coûte rien. cl : system_transport.cpp les demande.
    if (request.system) {
        plan.link.args.push_back("-luser32");
        plan.link.args.push_back("-ladvapi32");
    }
    // La face-avant et la fenêtre d'un programme à IHM (0.61, ihm_transport.cpp) : le registre où trouver Edge ou Chrome
    // (advapi32), le navigateur par défaut (shell32), la boîte de message d'un programme sans console (user32). De même :
    // MinGW les lie de lui-même, et ihm_transport.cpp les demande à cl.
    if (request.panel) {
        plan.link.args.push_back("-luser32");
        plan.link.args.push_back("-ladvapi32");
        plan.link.args.push_back("-lshell32");
    }
    // L'image (0.50) : la capture de l'écran (gdi32, que MinGW ne lie pas de lui-même ; user32) et la visionneuse
    // (shell32). cl : image_transport.cpp les demande.
    if (request.image) {
        plan.link.args.push_back("-lgdi32");
        plan.link.args.push_back("-luser32");
        plan.link.args.push_back("-lshell32");
    }
#else
    // Les instruments (0.30) : VISA se charge à la demande (dlopen ; dans la libc depuis la glibc 2.34). Les
    // requêtes web (0.36), de même : libcurl ; les bibliothèques du projet (0.49), et le débogage sur les diagrammes ; le son
    // (0.52) : ALSA.
    if (request.instruments || request.web || request.dll || request.sound) plan.link.args.push_back("-ldl");
#endif
    if (desktop.wanted) {
        // Ce que SDL3 demande au système, après elle. C'est la cible du compilateur qui le dit : celle de la bibliothèque
        // qu'on vient de lier. Sous Windows : la fenêtre et ses messages (user32, gdi32), l'horloge (winmm), la saisie (imm32),
        // le presse-papiers et les boîtes de fichiers (ole32, oleaut32, uuid, shell32), la version du système (version),
        // le registre (advapi32), les périphériques (setupapi). Ailleurs : les mathématiques, et dlopen — SDL3 charge à la
        // demande les bibliothèques de X11.
        const std::string target = thirdPartyTarget(toolchain.target);
        const bool windows = target.empty() ? FL_WINDOWS != 0 : startsWith(target, "mingw-");
        // … une fois chacune : la face-avant, l'image ou le système du même programme en ont peut-être déjà nommé.
        const auto wanted = [&](const std::string& option) {
            if (std::find(plan.link.args.begin(), plan.link.args.end(), option) == plan.link.args.end()) plan.link.args.push_back(option);
        };
        if (windows) {
            for (const char* option : {"-lkernel32", "-luser32", "-lgdi32", "-lwinmm", "-limm32", "-lole32", "-loleaut32", "-lversion", "-luuid", "-ladvapi32",
                                       "-lsetupapi", "-lshell32"})
                wanted(option);
        } else {
            wanted("-pthread");
            wanted("-lm");
            wanted("-ldl");
        }
    }
    if (debugging == "none") plan.link.args.push_back("-s");   // aucun symbole : le fichier est plus petit
    addLines(plan.link.args, options.ldflags);
    return plan;
}

namespace {

bool allDigits(const std::string& s)
{
    if (s.empty() || s.size() > 7) return false;
    for (const char c : s)
        if (c < '0' || c > '9') return false;
    return true;
}

// « mot: reste » ou « mot : reste » en tête de text : retire le mot et rend vrai.
bool takeWord(std::string& text, const char* word)
{
    const std::string w = word;
    if (text.compare(0, w.size(), w) != 0) return false;
    std::size_t i = w.size();
    if (i < text.size() && text[i] == ' ') ++i;
    if (i >= text.size() || text[i] != ':') return false;
    text = trim(text.substr(i + 1));
    return true;
}

enum class LineKind { None, Error, Warning, Note, Context };

// Nature de ce qui suit l'emplacement, à la façon de g++ et de clang++ ; text ne garde que le message.
// Selon la langue du système, g++ écrit « error » ou « erreur », « warning » ou « attention ».
LineKind classify(std::string& text)
{
    for (const char* w : {"fatal error", "erreur fatale", "error", "erreur"})
        if (takeWord(text, w)) return LineKind::Error;
    for (const char* w : {"warning", "attention", "avertissement"})
        if (takeWord(text, w)) return LineKind::Warning;
    if (takeWord(text, "note")) return LineKind::Note;
    // « fichier:12:5:   required from here » : la ligne du programme d'où vient l'erreur qui suit.
    if (text.find("required from") != std::string::npos || text.find("requis depuis") != std::string::npos ||
        text.find("requis par") != std::string::npos)
        return LineKind::Context;
    return LineKind::None;
}

// « chemin:ligne[:colonne]: reste ». Le chemin peut porter une lettre de lecteur (« C:\... »).
bool gnuLocation(const std::string& line, SourceRef& ref, std::string& rest)
{
    for (std::size_t colon = line.find(':'); colon != std::string::npos; colon = line.find(':', colon + 1)) {
        const std::size_t end = line.find(':', colon + 1);
        if (colon == 0 || end == std::string::npos) return false;
        const std::string number = line.substr(colon + 1, end - colon - 1);
        if (!allDigits(number)) continue;
        ref.file = line.substr(0, colon);
        ref.line = std::atoi(number.c_str());
        ref.column = 0;
        std::size_t after = end + 1;
        const std::size_t end2 = line.find(':', after);
        if (end2 != std::string::npos && allDigits(line.substr(after, end2 - after))) {
            ref.column = std::atoi(line.substr(after, end2 - after).c_str());
            after = end2 + 1;
        }
        rest = trim(line.substr(after));
        return ref.line > 0 && trim(ref.file) == ref.file;
    }
    return false;
}

// « chemin(ligne[,colonne]): error C2065: reste », à la façon de MSVC.
bool msvcLocation(const std::string& line, SourceRef& ref, std::string& rest)
{
    for (std::size_t open = line.find('('); open != std::string::npos; open = line.find('(', open + 1)) {
        const std::size_t close = line.find(')', open + 1);
        if (open == 0 || close == std::string::npos) return false;
        std::string inside = line.substr(open + 1, close - open - 1);
        std::string column;
        const std::size_t comma = inside.find(',');
        if (comma != std::string::npos) {
            column = inside.substr(comma + 1);
            inside = inside.substr(0, comma);
        }
        std::size_t after = close + 1;
        while (after < line.size() && line[after] == ' ') ++after;
        if (!allDigits(inside) || (!column.empty() && !allDigits(column)) || after >= line.size() || line[after] != ':') continue;
        ref.file = line.substr(0, open);
        ref.line = std::atoi(inside.c_str());
        ref.column = column.empty() ? 0 : std::atoi(column.c_str());
        rest = trim(line.substr(after + 1));
        return ref.line > 0;
    }
    return false;
}

// « error C2065: reste », « fatal error LNK1120: reste », « warning C4244: reste », « note: reste ».
LineKind classifyMsvc(std::string& text)
{
    LineKind kind = LineKind::None;
    for (const char* w : {"fatal error", "error", "warning", "note"}) {
        const std::string word = w;
        if (text.compare(0, word.size(), word) != 0) continue;
        kind = word == "warning" ? LineKind::Warning : (word == "note" ? LineKind::Note : LineKind::Error);
        text = text.substr(word.size());
        break;
    }
    if (kind == LineKind::None) return kind;
    const std::size_t colon = text.find(':');
    if (colon == std::string::npos) return LineKind::None;
    // Entre le mot et les deux-points : rien, ou le code du message (« C2065 », « LNK2019 »).
    const std::string code = trim(text.substr(0, colon));
    for (const char c : code)
        if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))) return LineKind::None;
    text = trim(text.substr(colon + 1));
    return kind;
}

// Ce que l'éditeur de liens de g++ écrit devant son message : « C:/…/code/main.cpp:5: » ou « …/code/main.cpp:5:(.text+0xe): »
// quand l'objet a ses lignes (Débogage), « main.cpp:(.text+0x9): » sinon — le nom de la source, sans son dossier ni sa ligne.
// Celui de MinGW-w64 met l'objet devant : « ld.exe: obj/release/code_main.o:main.cpp:(.text+0x9): ».
SourceRef linkerLocation(std::string before)
{
    SourceRef ref;
    before = trim(before);
    if (before.empty() || before.back() != ':') return ref;
    before.pop_back();
    const bool section = !before.empty() && before.back() == ')';
    if (section) {
        const std::size_t open = before.rfind(":(");
        if (open == std::string::npos) return ref;
        before.resize(open);
    }
    const std::size_t colon = before.rfind(':');
    if (colon != std::string::npos && allDigits(before.substr(colon + 1))) {
        ref.line = std::atoi(before.c_str() + colon + 1);
        before.resize(colon);
    } else if (!section) {
        return ref;
    }
    // « /usr/bin/ld: main.cpp » : le nom de l'éditeur de liens le précède.
    if (const std::size_t tool = before.rfind(": "); tool != std::string::npos) before = before.substr(tool + 2);
    if (const std::size_t object = before.find(".o:"); object != std::string::npos) before = before.substr(object + 3);
    ref.file = before;
    return ref;
}

}  // namespace

std::vector<CompilerMessage> parseCompilerOutput(const std::string& output)
{
    std::vector<CompilerMessage> messages;
    std::vector<SourceRef> pending;   // emplacements cités avant le message qu'ils concernent (g++)
    const auto add = [&](LineKind kind, const SourceRef& at, const std::string& text) {
        CompilerMessage m;
        m.error = kind == LineKind::Error;
        m.at = at;
        m.text = text;
        m.related = pending;
        pending.clear();
        messages.push_back(m);
    };
    for (std::string line : split(output, '\n')) {
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
        if (line.empty()) continue;
        SourceRef ref;
        std::string rest;
        LineKind kind = LineKind::None;
        if (gnuLocation(line, ref, rest)) kind = classify(rest);
        if (kind == LineKind::None && msvcLocation(line, ref, rest)) kind = classifyMsvc(rest);
        if (kind == LineKind::Error || kind == LineKind::Warning) {
            add(kind, ref, rest);
        } else if (kind == LineKind::Note) {
            if (!messages.empty()) messages.back().related.push_back(ref);
        } else if (kind == LineKind::Context) {
            pending.push_back(ref);
        } else {
            // Éditeur de liens : pas de ligne à citer, mais un message à garder.
            std::size_t at = std::string::npos;
            for (const char* key : {"undefined reference to ", "multiple definition of ", "référence indéfinie vers ", "définitions multiples de "})
                if (at == std::string::npos) at = line.find(key);
            if (at != std::string::npos) {
                add(LineKind::Error, linkerLocation(line.substr(0, at)), line.substr(at));
                messages.back().link = true;
                continue;
            }
            for (const char* key : {" : fatal error LNK", " : error LNK"}) {
                const std::size_t pos = line.find(key);
                if (pos == std::string::npos) continue;
                std::string text = line.substr(pos + 3);
                SourceRef from;
                from.file = line.substr(0, pos);   // « sonde.obj » : l'objet fautif
                if (classifyMsvc(text) != LineKind::Error) break;
                add(LineKind::Error, from, text);
                messages.back().link = true;
                break;
            }
        }
    }
    return messages;
}

}  // namespace fl
