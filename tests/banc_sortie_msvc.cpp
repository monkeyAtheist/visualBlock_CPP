// Les lignes de commande de MSVC, écrites par toolchain.cpp compilé comme sous Windows (tests/winstub) : une par sortie du
// projet. Rien n'est lancé : cet essai dit ce que Filaire demanderait à cl, non ce que cl en ferait.
#include <cstdio>

#include "toolchain.h"

int main()
{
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
