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
    std::string target;   // ce pour quoi il compile (0.34.1) : « x86_64-w64-mingw32 », « aarch64-linux-gnu », « x64 » (MSVC)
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
    std::string output = "exe";             // « exe », « dll » ou « lib » : un programme, une DLL, une bibliothèque statique
    bool debug = false;
    std::string standard = "c++17";         // norme du C++ du projet : « c++17 » ou « c++20 » (0.28)
    bool conformingPreprocessor = false;    // MSVC : /Zc:preprocessor, pour les macros variadiques (0.28)
    bool threads = false;                   // le projet a des tâches (0.29) : -pthread, hors de Windows
    bool instruments = false;               // il parle à des instruments (0.30) : -lws2_32 sous Windows, -ldl ailleurs
    bool links = false;                     // il a des liaisons (0.35) : -lws2_32 sous Windows
    bool web = false;                       // il fait des requêtes web (0.36) : -lwinhttp sous Windows, -ldl ailleurs
    bool system = false;                    // il se sert du système (0.48) : -luser32 -ladvapi32 sous Windows
    bool image = false;                     // il se sert d'images (0.50) : -lgdi32 -luser32 -lshell32 sous Windows
    bool sound = false;                     // il se sert d'un son (0.52) : -ldl hors de Windows (ALSA)
    bool dll = false;                       // il appelle des bibliothèques (0.49) : -ldl hors de Windows
    bool gui = false;                       // un programme à IHM (0.61) : sans console sous Windows (-mwindows ; MSVC : son main.cpp)
    bool panel = false;                     // la face-avant et sa fenêtre (0.61) : user32, advapi32, shell32 sous Windows
};

// Une étape d'une compilation : un source vers son objet.
struct CompileStep {
    Command command;
    std::string source;   // relatif au dossier de build : « gen/vi_Main.cpp », « ../blocs/filtre.cpp »
    std::string object;   // de même : « obj/release/vi_Main.o »
};

// Le plan d'une compilation (0.35). Avec g++ ou clang++ : un objet par source, que l'on peut compiler à
// plusieurs à la fois et ne refaire que s'il a changé, puis l'édition de liens. Avec MSVC : une seule
// commande, link, qui compile elle-même ses sources en parallèle (/MP) et lie.
struct CompilePlan {
    std::vector<CompileStep> objects;
    Command link;
    bool whole() const { return objects.empty(); }
};

CompilePlan compilePlan(const Toolchain& toolchain, const BuildRequest& request);
// Ce que la compilation produit, dans buildDir/bin : <exe>[.exe] ; une DLL, <exe>.dll (lib<exe>.so hors de Windows) ; une
// bibliothèque statique, <exe>.lib (lib<exe>.a).
fs::path builtExecutable(const BuildRequest& request);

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
