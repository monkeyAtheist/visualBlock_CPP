// toolchain.h — détection des compilateurs C++ et construction des lignes de compilation.
// Le compilateur est appelé directement (pas de CMake requis) ; un CMakeLists.txt est tout de
// même généré à côté du code pour qui veut reprendre le projet dans un IDE.
#pragma once

#include <string>
#include <vector>

#include "json.h"
#include "process.h"
#include "util.h"

namespace fl {

struct Toolchain {
    std::string id;       // "gcc", "clang" ou "msvc"
    std::string name;     // libellé affiché, ex. "g++ 13.3.0"
    std::string exe;      // compilateur (gcc/clang) ou vcvars64.bat (msvc)
    std::string binDir;   // dossier du compilateur, ajouté au PATH de l'enfant (MinGW hors du PATH)
    std::vector<std::string> extraArgs;   // options placées en tête de chaque appel du compilateur
    std::string hint;     // conseil affiché si la compilation échoue (installation à problème connue)

    Json toJson() const;
};

// Cherche g++, clang++ et, sous Windows, MSVC. L'ordre du résultat est l'ordre de préférence.
std::vector<Toolchain> detectToolchains();

struct BuildRequest {
    fs::path buildDir;                      // <projet>/build : dossier de travail du compilateur
    std::vector<std::string> sources;       // relatifs à buildDir, ex. "gen/main.cpp"
    std::vector<std::string> includeDirs;   // relatifs à buildDir
    std::string exeName;                    // sans extension
    bool debug = false;
};

Command compileCommand(const Toolchain& toolchain, const BuildRequest& request);
fs::path builtExecutable(const BuildRequest& request);   // buildDir/bin/<exe>[.exe]

}  // namespace fl
