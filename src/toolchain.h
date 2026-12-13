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
    std::string standard = "c++17";         // norme du C++ du projet : « c++17 » ou « c++20 » (0.28)
    bool conformingPreprocessor = false;    // MSVC : /Zc:preprocessor, pour les macros variadiques (0.28)
};

Command compileCommand(const Toolchain& toolchain, const BuildRequest& request);
fs::path builtExecutable(const BuildRequest& request);   // buildDir/bin/<exe>[.exe]

// --- Lecture de la sortie du compilateur ---

// Emplacement cité par le compilateur : un fichier, nommé comme il le nomme, et une ligne.
struct SourceRef {
    std::string file;
    int line = 0;
    int column = 0;   // 0 : il ne la donne pas
};

// Une erreur ou un avertissement relevé dans la sortie du compilateur ou de l'éditeur de liens.
struct CompilerMessage {
    bool error = true;                // faux : un avertissement
    SourceRef at;                     // où il est signalé ; fichier vide quand rien ne le dit (édition de liens)
    std::string text;                 // le message seul, sans emplacement ni « error: »
    // Autres emplacements cités à son propos : d'où le code fautif est appelé ou instancié. Une erreur
    // signalée dans un en-tête se rattache par là à la ligne du programme qui la provoque.
    std::vector<SourceRef> related;
};

// Reconnaît les messages de g++ et de clang++ (« fichier:ligne:colonne: error: … »), de MSVC
// (« fichier(ligne): error C2065: … ») et des éditeurs de liens. Ce qui n'est pas reconnu est ignoré.
std::vector<CompilerMessage> parseCompilerOutput(const std::string& output);

}  // namespace fl
