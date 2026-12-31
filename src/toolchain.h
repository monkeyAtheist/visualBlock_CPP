// toolchain.h — détection des compilateurs C++ et construction des lignes de compilation.
// Le compilateur est appelé directement (pas de CMake requis) ; un CMakeLists.txt est tout de
// même généré à côté du code pour qui veut reprendre le projet dans un IDE.
#pragma once

#include <string>
#include <vector>

#include "json.h"
#include "options.h"
#include "process.h"
#include "util.h"

namespace fl {

struct Toolchain {
    std::string id;       // "gcc", "clang" ou "msvc"
    std::string name;     // libellé affiché, ex. "g++ 13.3.0"
    std::string target;   // ce pour quoi il compile (0.34.1) : « x86_64-w64-mingw32 », « aarch64-linux-gnu », « x64 », « x86 » (MSVC)
    std::string exe;      // compilateur (gcc/clang) ou vcvars64.bat (msvc)
    std::string binDir;   // dossier du compilateur, ajouté au PATH de l'enfant (MinGW hors du PATH)
    std::vector<std::string> extraArgs;   // options placées en tête de chaque appel du compilateur
    std::string hint;     // conseil affiché si la compilation échoue (installation à problème connue)

    Json toJson() const;
};

// Cherche g++, clang++ et, sous Windows, MSVC. L'ordre du résultat est l'ordre de préférence.
std::vector<Toolchain> detectToolchains();

// L'architecture d'une cible : 32 ou 64 bits ; 0 si elle ne le dit pas.
int targetBits(const std::string& target);

// Le compilateur d'un projet qui dit son architecture (options.h, « build.bits » : « 32 » ou « 64 ») : celui qu'on a choisi, s'il
// compile pour elle ; sinon lui-même, avec -m32 ou -m64, s'il a les bibliothèques qu'il faut ; sinon le plus récent de ceux que
// ce poste a à côté de lui, dans le PATH et aux endroits habituels. FILAIRE_GXX32 impose celui des projets en 32 bits. Faux,
// et ce qu'il faut installer, s'il n'y en a pas.
bool toolchainFor(const std::string& bits, const Toolchain& chosen, Toolchain& out, std::string& why);

// Ce qu'il faut à la compilation d'un programme dont la vue demande une fenêtre de bureau : Dear ImGui, compilée avec lui,
// et SDL3, liée — prises dans le dossier « tiers » de Filaire (tiers.h, qui remplit cette fiche).
struct DesktopKit {
    bool wanted = false;                     // le programme a une fenêtre de bureau
    std::string error;                       // ce qui empêche de la compiler ici : le dossier « tiers » manque
    std::string root;                        // le dossier « tiers », en entier ; comme les chemins qui suivent, avec des « / »
    std::string cache;                       // où le poste garde les objets de Dear ImGui et du runtime de la fenêtre ; vide : avec ceux du projet
    std::vector<std::string> sources;        // les sources de Dear ImGui
    std::vector<std::string> includeDirs;    // ses dossiers d'en-têtes, et celui de SDL3
    std::vector<std::string> defines;        // ce que le programme laisse de Dear ImGui : « IMGUI_DISABLE_DEMO_WINDOWS »…
    std::vector<std::string> users;          // les sources du programme qui s'en servent : « gen/desktop_transport.cpp »
    std::string sdl;                         // FILAIRE_SDL : la bibliothèque SDL3 à lier, à la place de celle de la cible
};

struct BuildRequest {
    fs::path buildDir;                      // <projet>/build : dossier de travail du compilateur
    std::vector<std::string> sources;       // relatifs à buildDir, ex. "gen/main.cpp"
    std::vector<std::string> includeDirs;   // relatifs à buildDir
    std::string exeName;                    // sans extension
    std::string output = "exe";             // « exe », « dll » ou « lib » : un programme, une DLL, une bibliothèque statique
    bool debug = false;
    std::string standard = "c++17";         // norme du C++ du projet : « c++17 », « c++20 »… (0.28)
    bool conformingPreprocessor = false;    // MSVC : /Zc:preprocessor, pour les macros variadiques (0.28)
    // Un projet purement textuel (textproject.h) : ses sources se compilent comme partout, sans ce que le code généré attend
    // de sa compilation — ni -fwrapv, ni FL_DEBUG, ni fonctions cachées dans une bibliothèque.
    bool plain = false;
    bool threads = false;                   // le projet a des tâches (0.29) : -pthread, hors de Windows
    bool instruments = false;               // il parle à des instruments (0.30) : -lws2_32 sous Windows, -ldl ailleurs
    bool links = false;                     // il a des liaisons (0.35) : -lws2_32 sous Windows
    bool web = false;                       // il fait des requêtes web (0.36) : -lwinhttp sous Windows, -ldl ailleurs
    bool system = false;                    // il se sert du système (0.48) : -luser32 -ladvapi32 sous Windows
    bool image = false;                     // il se sert d'images (0.50) : -lgdi32 -luser32 -lshell32 sous Windows
    bool sound = false;                     // il se sert d'un son (0.52) : -ldl hors de Windows (ALSA)
    bool dll = false;                       // il appelle des bibliothèques (0.49), ou se débogue sur ses diagrammes : -ldl hors de Windows
    bool gui = false;                       // un programme à IHM (0.61) : sans console sous Windows (-mwindows ; MSVC : son main.cpp)
    bool panel = false;                     // la face-avant et sa fenêtre (0.61) : user32, advapi32, shell32 sous Windows
    DesktopKit desktop;                     // la fenêtre de bureau d'une vue : Dear ImGui et SDL3
    // Des sources du runtime où rien ne dépend du projet (« gen/debug_transport.cpp ») : optimisées même en Débogage, elles se
    // compilent une fois pour tous les projets du poste, dans ce dossier. Vide : avec les autres sources du projet. commonSaid : ce
    // qu'elles sont, pour le message qui l'annonce.
    std::vector<std::string> common;
    std::string commonCache;
    std::string commonSaid;
    // Celles que l'outil écrit dans un projet textuel (son IHM, codeui.h : « gen/fl_ui.cpp ») : elles se compilent avec ses options
    // à lui. La norme, les avertissements, les macros et les dossiers d'en-têtes du projet sont pour les sources du projet.
    std::vector<std::string> own;
    // --- Les options du projet (options.h) : prepareBuild les pose, leurs chemins vus de buildDir ---
    std::string cstandard = "c11";          // la norme de ses fichiers C
    CompileOptions options;                 // ses choix et ses listes pour ce mode
    bool windowed = false;                  // il se dit sans console, sans qu'une IHM le demande (MSVC : /SUBSYSTEM:WINDOWS)
    std::string resources;                  // « gen/ressources.rc », son icône et sa version, sous Windows ; vide : aucune
    std::vector<std::string> resourceFiles; // ce que ce fichier lit : « gen/icone.ico »
};

// Une étape d'une compilation : un source vers son objet.
struct CompileStep {
    Command command;
    std::string source;   // relatif au dossier de build : « gen/vi_Main.cpp », « ../blocs/filtre.cpp »
    std::string object;   // de même : « obj/release/vi_Main.o »
    std::vector<std::string> reads;   // ce qu'elle lit sans l'inclure : l'icône d'un fichier de ressources
    // Un source d'une bibliothèque tierce (Dear ImGui) ou du runtime, le même pour tous les projets : son objet est gardé
    // dans le cache du poste, où « tout recompiler » ne le refait pas — il ne se refait que si ce que lit sa compilation a
    // changé. shared dit alors ce que c'est, pour le message qui l'annonce ; vide : un source du projet.
    std::string shared;
    // Les dossiers d'en-têtes que cette étape ajoute à ceux de la compilation (ceux de Dear ImGui et de SDL3, en entier) :
    // ce que le source y inclut compte dans son empreinte.
    std::vector<std::string> includeDirs;
};

// Le plan d'une compilation (0.35). Avec g++ ou clang++ : un objet par source, que l'on peut compiler à
// plusieurs à la fois et ne refaire que s'il a changé, puis l'édition de liens. Avec MSVC : une seule
// commande, link, qui compile elle-même ses sources en parallèle (/MP) et lie.
struct CompilePlan {
    std::vector<CompileStep> objects;
    Command link;
    // Ce qui empêche de compiler, quand rien ne peut l'être : la fenêtre de bureau avec un compilateur qui n'a pas sa
    // SDL3, ou sans le dossier « tiers ». La compilation le rend sans rien lancer (Compilation::run).
    std::string error;
    // Les fichiers que l'édition de liens lit hors du projet (la bibliothèque SDL3, celles que nomment ses options), en
    // entier : leur contenu compte dans l'empreinte de la compilation.
    std::vector<std::string> libraries;
    std::vector<std::string> notes;   // ce qu'il faut dire avant de compiler : l'icône que rien ici ne sait poser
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
    // Où il est signalé ; fichier vide quand rien ne le dit. L'éditeur de liens, sans les lignes du Débogage, ne donne que le
    // nom de la source (« main.cpp »), ou de l'objet avec MSVC (« main.obj ») : la ligne est alors 0.
    SourceRef at;
    std::string text;                 // le message seul, sans emplacement ni « error: »
    bool link = false;                // il vient de l'éditeur de liens
    // Autres emplacements cités à son propos : d'où le code fautif est appelé ou instancié. Une erreur
    // signalée dans un en-tête se rattache par là à la ligne du programme qui la provoque.
    std::vector<SourceRef> related;
};

// Reconnaît les messages de g++ et de clang++ (« fichier:ligne:colonne: error: … »), de MSVC
// (« fichier(ligne): error C2065: … ») et des éditeurs de liens. Ce qui n'est pas reconnu est ignoré.
std::vector<CompilerMessage> parseCompilerOutput(const std::string& output);

}  // namespace fl
