#include "toolchain.h"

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
    if (!hint.empty()) j.set("hint", hint);
    return j;
}

namespace {

std::string firstLine(const std::string& s)
{
    const std::size_t end = s.find_first_of("\r\n");
    return trim(end == std::string::npos ? s : s.substr(0, end));
}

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
    std::vector<std::string> dirs = {"C:\\msys64\\ucrt64\\bin", "C:\\msys64\\mingw64\\bin", "C:\\msys64\\clang64\\bin",
                                     "C:\\mingw64\\bin",        "C:\\w64devkit\\bin",       "C:\\TDM-GCC-64\\bin",
                                     "C:\\MinGW\\bin",          "C:\\Program Files\\mingw64\\bin",
                                     "C:\\Program Files\\LLVM\\bin"};
    const std::string local = getEnv("LOCALAPPDATA");
    if (!local.empty()) dirs.push_back(local + "\\Programs\\w64devkit\\bin");
    for (const std::string& dir : dirs) {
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

}  // namespace

std::vector<Toolchain> detectToolchains()
{
    std::vector<Toolchain> out;

    {
        Toolchain t;
        t.id = "gcc";
        if (locate("g++", "FILAIRE_GXX", t.exe, t.binDir)) {
            avoidSpacesInGccPath(t);
            Command c;
            c.exe = t.exe;
            c.args = t.extraArgs;
            c.args.push_back("-dumpfullversion");
            c.args.push_back("-dumpversion");
            c.pathPrepend = t.binDir;
            std::string text;
            const int code = runCapture(c, text);
            const std::string version = firstLine(text);
            t.name = (code == 0 && !version.empty()) ? "g++ " + version : "g++";
            if (code == 0) out.push_back(t);
        }
    }
    {
        Toolchain t;
        t.id = "clang";
        if (locate("clang++", "FILAIRE_CLANGXX", t.exe, t.binDir)) {
            Command c;
            c.exe = t.exe;
            c.args = {"--version"};
            c.pathPrepend = t.binDir;
            std::string text;
            const int code = runCapture(c, text);
            std::string version;
            const std::string line = firstLine(text);
            const std::size_t pos = line.find("version ");
            if (pos != std::string::npos) {
                version = line.substr(pos + 8);
                version = version.substr(0, version.find(' '));
            }
            t.name = version.empty() ? "clang++" : "clang++ " + version;
            if (code == 0) out.push_back(t);
        }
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

fs::path builtExecutable(const BuildRequest& request)
{
    return request.buildDir / "bin" / toPath(request.exeName + exeSuffix());
}

Command compileCommand(const Toolchain& toolchain, const BuildRequest& request)
{
    Command c;
    c.cwd = nativePath(request.buildDir);
    const std::string exeRel = "bin/" + request.exeName + exeSuffix();

    if (toolchain.id == "msvc") {
        // cl.exe n'est utilisable qu'après vcvars64.bat : les deux sont enchaînés dans le même cmd.exe.
        std::string line = "call \"" + toolchain.exe + "\" >nul 2>&1 && cl /nologo /std:c++17 /EHsc /utf-8";
        line += request.debug ? " /Od /Zi /DFL_DEBUG" : " /O2";
        for (const std::string& dir : request.includeDirs) line += " /I\"" + toBackslashes(dir) + "\"";
        line += " /Fo\"obj\\\\\" /Fd\"obj\\\\\" /Fe\"" + toBackslashes(exeRel) + "\"";
        for (const std::string& src : request.sources) line += " \"" + toBackslashes(src) + "\"";
        c.shellLine = line;
        return c;
    }

    c.exe = toolchain.exe;
    c.pathPrepend = toolchain.binDir;
    c.args = toolchain.extraArgs;
    c.args.push_back("-std=c++17");
    if (request.debug) {
        c.args.push_back("-g");
        c.args.push_back("-O0");
        c.args.push_back("-DFL_DEBUG");   // les structures de désactivation liées au mode Débogage
    } else {
        c.args.push_back("-O2");
    }
    for (const std::string& dir : request.includeDirs) {
        c.args.push_back("-I");
        c.args.push_back(dir);
    }
    c.args.push_back("-o");
    c.args.push_back(exeRel);
    for (const std::string& src : request.sources) c.args.push_back(src);
#if FL_WINDOWS
    // Exécutable autonome : pas de dépendance aux DLL de MinGW (libstdc++, libgcc, winpthread).
    c.args.push_back("-static");
#endif
    return c;
}

}  // namespace fl
