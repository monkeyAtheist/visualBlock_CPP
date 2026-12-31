// Les lignes de commande de MSVC, écrites par toolchain.cpp compilé comme sous Windows (tests/winstub) : une par sortie du
// projet. Rien n'est lancé : cet essai dit ce que Filaire demanderait à cl, non ce que cl en ferait.
//
// Avec un dossier en argument : les mêmes pour un projet qui a des options (options.h), puis ce que Filaire demanderait à MinGW,
// dont windres.exe est dans ce dossier. Une ligne par commande : « msvc|… », « source|… », « liaison|… », « note|… ».
//
// Avec « ihm » : les mêmes pour un projet textuel qui a une IHM, dont une partie des sources est de l'outil (BuildRequest::own).
#include <cstdio>
#include <string>

#include "toolchain.h"

#include <windows.h>

// Le faux Windows, pour chercher un outil dans le PATH : le texte est en ASCII, et aucune variable d'environnement n'est posée.
int MultiByteToWideChar(UINT, DWORD, LPCCH text, int size, LPWSTR out, int room)
{
    for (int i = 0; i < size && i < room; ++i) out[i] = static_cast<wchar_t>(text[i]);
    return size;
}

DWORD GetEnvironmentVariableW(LPCWSTR, LPWSTR, DWORD) { return 0; }

namespace {

std::string line(const fl::Command& command)
{
    std::string out = command.exe;
    for (const std::string& a : command.args) out += " " + a;
    return out;
}

void options(const std::string& tools)
{
    fl::Toolchain msvc;
    msvc.id = "msvc";
    msvc.exe = "C:\\VS\\vcvars64.bat";
    fl::BuildRequest r;
    r.buildDir = "P";
    r.sources = {"gen/main.cpp", "gen/vi_Main.cpp", "../code/calcul.c"};
    r.includeDirs = {"gen", "../vendor/include"};
    r.exeName = "banc";
    r.standard = "c++23";
    r.cstandard = "c17";
    r.windowed = r.gui = true;
    r.resources = "gen/ressources.rc";
    r.resourceFiles = {"gen/icone.ico"};
    r.options.warnings = "strict";
    r.options.werror = true;
    r.options.optimize = "s";
    r.options.symbols = "normal";
    r.options.defines = {"BANC=1", "NOM=\"un\""};
    r.options.libdirs = {"../vendor/lib"};
    r.options.libs = {"user32", "../vendor/lib/calcul.lib"};
    r.options.flags = {"/bigobj"};
    r.options.ldflags = {"/STACK:8000000"};
    std::printf("msvc|%s\n", fl::compilePlan(msvc, r).link.shellLine.c_str());
    // Des options pour un seul langage : une commande par source.
    r.options.cxxflags = {"/GR-"};
    r.windowed = r.gui = false;
    r.resources.clear();
    std::printf("msvc|%s\n", fl::compilePlan(msvc, r).link.shellLine.c_str());

    fl::Toolchain mingw;
    mingw.id = "gcc";
    mingw.exe = tools + "/g++.exe";
    r.standard = "c++20";
    r.options.flags = {"-fno-common"};
    r.options.cxxflags = {"-fno-rtti"};
    r.options.ldflags = {"-Wl,--stack,8000000"};
    r.resources = "gen/ressources.rc";
    r.windowed = r.gui = true;
    for (const std::string& where : {tools, std::string("nulle part")}) {
        mingw.binDir = where;
        if (where != tools) mingw.exe = "g++";
        const fl::CompilePlan plan = fl::compilePlan(mingw, r);
        for (const fl::CompileStep& step : plan.objects) std::printf("source|%s|%s\n", line(step.command).c_str(), step.reads.empty() ? "" : step.reads.front().c_str());
        std::printf("liaison|%s\n", line(plan.link).c_str());
        for (const std::string& note : plan.notes) std::printf("note|%s\n", note.c_str());
    }
}

void textualIhm()
{
    fl::Toolchain msvc;
    msvc.id = "msvc";
    msvc.exe = "C:\\VS\\vcvars64.bat";
    fl::BuildRequest r;
    r.buildDir = "P";
    r.sources = {"gen/fl_console.cpp", "gen/ui_transport.cpp", "gen/fl_ui.cpp", "../code/main.c", "../code/outils/fl_ui.cpp"};
    r.own = {"gen/ui_transport.cpp", "gen/fl_ui.cpp"};
    r.common = {"gen/ui_transport.cpp"};
    r.includeDirs = {"../code"};
    r.exeName = "Banc";
    r.standard = "c++14";
    r.cstandard = "c89";
    r.options.warnings = "strict";
    r.options.defines = {"BANC=1", "_DEBUG"};
    r.options.flags = {"/MTd", "/bigobj"};
    std::printf("msvc|%s\n", fl::compilePlan(msvc, r).link.shellLine.c_str());
    r.sources.pop_back();
    r.options.defines.pop_back();
    r.options.flags = {"-MD"};
    std::printf("msvc|%s\n", fl::compilePlan(msvc, r).link.shellLine.c_str());

    fl::Toolchain mingw;
    mingw.id = "gcc";
    mingw.exe = "C:/mingw/bin/g++.exe";
    mingw.target = "x86_64-w64-mingw32";
    r.commonCache = "C:/cache";
    r.commonSaid = "Ce que l'outil garde";
    r.options.flags = {"-m64", "-fno-common"};
    r.options.cxxflags = {"-stdlib=libc++", "-fno-rtti"};
    for (const fl::CompileStep& step : fl::compilePlan(mingw, r).objects) std::printf("source|%s|%s\n", line(step.command).c_str(), step.shared.c_str());
}

}  // namespace

int main(int argc, char** argv)
{
    if (argc > 1 && std::string(argv[1]) == "ihm") {
        textualIhm();
        return 0;
    }
    if (argc > 1) {
        options(argv[1]);
        return 0;
    }
    fl::Toolchain msvc;
    msvc.id = "msvc";
    msvc.exe = "C:\\VS\\vcvars64.bat";
    fl::BuildRequest r;
    r.buildDir = "P";
    r.sources = {"gen/bib_Mesures.cpp", "gen/vi_Moyenne.cpp", "../blocs/filtre.cpp"};
    r.includeDirs = {"gen"};
    r.exeName = "Mesures";
    for (const char* output : {"exe", "dll", "lib"})
        for (const bool debug : {false, true}) {
            r.output = output;
            r.debug = debug;
            const fl::CompilePlan plan = fl::compilePlan(msvc, r);
            std::printf("%s|%s|%s\n", output, fl::builtExecutable(r).filename().string().c_str(), plan.link.shellLine.c_str());
        }
    return 0;
}
