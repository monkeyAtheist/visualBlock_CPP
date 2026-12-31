// codegen.h — génération du code C++ à partir d'un projet analysé.
//
// Règles :
//   - un VI devient une fonction « void vi_<Nom>(entrées..., sorties&...) », dans vi_<Nom>.h / .cpp ;
//   - une variable d'entrée est un paramètre, une variable de sortie un paramètre par référence, une
//     variable locale une variable déclarée en tête de fonction, une variable globale une variable de
//     l'espace de noms flg (fl_globals.h / .cpp), une constante du projet un « inline constexpr » du
//     même espace de noms ; une lecture en prend la valeur, une écriture l'affecte ;
//   - un sous-VI devient un appel de cette fonction ;
//   - un nœud de code C++ devient une fonction du fichier, « code_<nœud> », dont les paramètres sont
//     ses broches et le corps son texte, et un appel de cette fonction (voir emitCode) ;
//   - chaque bloc devient une variable locale (ou des instructions), dans l'ordre du flot de données ;
//   - une boucle devient un « for », une condition un « if / else » ; un registre à décalage ou un
//     tunnel de sortie devient une variable déclarée juste avant la structure ;
//   - le VI principal reçoit un main.cpp : entrées lues sur la ligne de commande, sorties affichées.
#pragma once

#include <map>
#include <string>
#include <utility>
#include <vector>

#include "analysis.h"
#include "model.h"

namespace fl {

// Repère dans un fichier généré : ce qui commence à cette ligne vient de ce nœud. Les repères d'un
// fichier sont rangés par ligne ; ils servent à rendre au bloc une erreur du compilateur.
struct SourceMark {
    int line = 0;          // à partir de 1
    std::string node;
    // Texte d'un nœud de code C++, recopié à partir de cette ligne : son nombre de lignes, et les
    // espaces ajoutées devant chacune. Zéro pour le commentaire qui précède un bloc.
    int textLines = 0;
    int indent = 0;
};

struct GeneratedFile {
    std::string name;      // relatif au dossier build/gen
    std::string content;
    std::string vi;        // VI dont ce fichier est le code ; vide pour les autres fichiers
    std::vector<SourceMark> marks;

    GeneratedFile() = default;
    GeneratedFile(std::string fileName, std::string text) : name(std::move(fileName)), content(std::move(text)) {}
};

// D'où vient la ligne d'un fichier généré.
struct SourcePlace {
    std::string vi;        // vide : le fichier n'est pas le code d'un VI
    std::string node;      // vide : la ligne ne vient d'aucun nœud (inclusions, signature)
    int line = 0;          // nœud de code C++ : ligne de son texte, à partir de 1 ; 0 hors de son texte
    int column = 0;
};

struct GeneratedProject {
    std::vector<GeneratedFile> files;
    std::vector<std::string> sources;       // .cpp générés, relatifs à build/gen
    std::string exeName;                    // nom de l'exécutable, sans extension
    bool instruments = false;               // il parle à des instruments (0.30) : sockets, VISA chargé à la demande
    bool links = false;                     // il a des liaisons (0.35) : port série, TCP, UDP, pipes, programmes lancés
    bool web = false;                       // il fait des requêtes web (0.36) : WinHTTP, ou libcurl chargée à la demande
    bool ssh = false;                       // il se sert de SSH (0.37) : son point d'entrée rend le mot de passe à ssh
    bool system = false;                    // il se sert du système (0.48) : user32 et advapi32 sous Windows
    bool image = false;                     // il se sert d'images (0.50) : gdi32, user32 et shell32 sous Windows
    bool video = false;                     // il se sert d'une caméra ou d'une vidéo (0.51) : un fil de capture (-pthread)
    bool sound = false;                     // il se sert d'un son (0.52) : un fil pour le son joué sans attendre, ALSA (-ldl)
    bool wifi = false;                      // il se sert du Wi-Fi (0.53) : Native Wifi chargé à la demande, ou netlink
    bool bluetooth = false;                 // il se sert du Bluetooth (0.54) : WinRT chargé à la demande, ou le bus D-Bus
    bool dll = false;                       // il appelle des bibliothèques (0.49) : dlopen hors de Windows
    bool panel = false;                     // un VI exécuté depuis sa face-avant (0.59) : un serveur local, son fil (-pthread)
    bool events = false;                    // il a une structure d'événements (format 46 des VI) : sa file attend sous un verrou (-pthread)
    bool debug = false;                     // ses VI se déboguent sur leur diagramme (fl_debug.h) : un serveur local, ses fils (-pthread)
    std::string output = "exe";             // ce qu'il produit : « exe », « dll » ou « lib » (Project::type ; un VI exécuté seul : « exe »)
    bool window = false;                    // un programme à IHM (0.61) : sa fenêtre, pas de console sous Windows (-mwindows)
    // La fenêtre de bureau d'une vue (view.h, « window.kind ») : ceux de ses sources qui se servent de Dear ImGui et de
    // SDL3 (« desktop_transport.cpp »), que la compilation prend dans le dossier « tiers » de Filaire (tiers.h). Aucun :
    // le programme n'a pas de fenêtre de bureau.
    std::vector<std::string> desktop;
    // Un projet textuel qui a une IHM (codeui.h) : ceux de ses sources qui sont de l'outil, et se compilent avec ses options à lui
    // plutôt qu'avec celles du projet ; et parmi eux, ceux où rien ne dépend du projet.
    std::vector<std::string> own;
    std::vector<std::string> common;
    std::string uiHeader;                   // … et le texte de code/ui.h, que la compilation écrit avant tout ; vide : aucun
    // Les DLL à copier à côté de l'exécutable (0.49) : leur fichier, et le nom qu'elles y prennent.
    std::vector<std::pair<fs::path, std::string>> copies;
};

// En-tête et source d'un VI. Le VI doit être sans erreur (ViAnalysis::ok).
// values, s'il est donné (0.20, pour la fiche d'un fil dans l'éditeur), reçoit l'expression C++ de
// chaque valeur du VI telle que le code l'écrit : « nœud.broche » pour une sortie (ou ce qui sort d'une
// structure), « nœud:broche » pour ce qu'une structure donne à ses cadres.
std::vector<GeneratedFile> generateVi(const Project& project, const ProjectAnalysis& analysis, const std::string& viName,
                                      std::map<std::string, std::string>* values = nullptr);

// fl_globals.h et fl_globals.cpp : les variables globales et les constantes du projet, telles qu'un programme sans IHM les a.
std::vector<GeneratedFile> generateGlobals(const Project& project, const ProjectAnalysis& analysis);
// fl_types.h et fl_types.cpp : les types nommés du projet (0.38), une struct par cluster.
std::vector<GeneratedFile> generateTypes(const Project& project, const ProjectAnalysis& analysis);
// fl_macros.h : les macros du projet (0.25), incluses par chaque VI quand le projet en a.
GeneratedFile generateMacros(const Project& project);

// Le projet a des tâches (0.29), une boucle For aux tours parallèles (0.34) ou une liaison qui travaille en
// arrière-plan (0.35) : son code se compile avec les fils d'exécution (FLRT_TASKS, -pthread).
bool usesTasks(const Project& project);

// main.cpp exécutant le VI indiqué.
GeneratedFile generateMain(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);

// Tout le nécessaire pour compiler le VI principal du projet. Échoue si le VI principal ou l'un
// des VI qu'il appelle contient des erreurs.
//
// Un projet qui produit une bibliothèque (Project::isLibrary) n'a pas de point d'entrée : son code est celui des VI qu'il
// exporte et de ceux qu'ils appellent, et les fonctions C de library.h. Un VI exécuté seul (face) reste un programme.
//
// face (0.59) : le nom d'un VI à exécuter seul, depuis sa face-avant, à la place du VI principal. Le programme est fait de
// ce VI et de ceux qu'il appelle ; son point d'entrée, face_<VI>_main.cpp, appelle la variante du VI dont les entrées et
// les sorties sont des commandes et des indicateurs (face_<VI>.cpp). Échoue pour un VI qui ne s'exécute pas seul.
//
// ihm (0.61) : le VI principal dont la face-avant est l'IHM du programme (« ihm » de sa face-avant, en service) donne un
// programme à IHM : son point d'entrée, main.cpp, est celui d'un VI exécuté seul, qui sert la page de sa face-avant
// (fl_ihm_page.cpp) et l'ouvre dans sa fenêtre. Faux : le programme console, quoi que dise le VI.
//
// debug : le programme se débogue sur ses diagrammes. Le code de chaque VI s'arrête où on le lui demande et garde la valeur
// de chaque fil (fl_debug.h, debug_transport.cpp) ; il a les mêmes lignes que sans, aux mêmes endroits.
bool generateProject(const Project& project, const ProjectAnalysis& analysis, GeneratedProject& out, std::string& err,
                     const std::string& face = std::string(), bool ihm = true, bool debug = false);

// Pourquoi ce VI ne s'exécute pas seul, depuis sa face-avant (0.59) : un membre de classe, un VI générique, une forme
// variadique. Vide s'il le peut.
std::string faceRefusal(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);
// Les variables d'un VI qui vont sur sa face-avant, par leur identifiant : vrai pour une commande (une entrée, une entrée et
// sortie, une variable locale posée en commande), faux pour un indicateur (une sortie, une variable locale posée). Une
// référence, un objet, une session n'y vont pas.
std::map<std::string, bool> faceBindings(const Vi& vi, const ViAnalysis& va);

// Les variables globales du projet qu'une IHM montre, par leur identifiant : vrai pour une commande, que la fenêtre
// règle ; faux pour un indicateur. Dans le programme construit avec cette IHM, chacune est une flrt::Control<T> ou une
// flrt::Indicator<T> de l'espace flg (fl_panel.h), à la place d'une variable ordinaire : elle a son verrou, que prend
// chaque lecture et chaque écriture de chaque VI comme celles de la fenêtre, et la page voit chacune de ses écritures. Une
// constante reste ce qu'elle est (« inline constexpr ») : un indicateur la montre. Sans IHM — un programme console
// (--sans-ihm), une DLL, une bibliothèque —, rien ne change : les globales sont des variables ordinaires.
using LiveGlobals = std::map<std::string, bool>;

// Les variables globales posées sur la face-avant d'un VI (« global » d'un élément, PanelItem) : celles que le programme
// montre quand il part de ce VI — exécuté seul, ou VI principal dont la face-avant est l'IHM. Une constante est toujours
// un indicateur. Un élément dont la globale n'existe plus, ne se montre pas sur une IHM (une référence, un objet) ou porte
// l'identifiant d'une variable du VI est ignoré, et « warnings » le dit ; il dit aussi qu'une commande est écrite par le
// diagramme.
struct FaceGlobals {
    LiveGlobals bound;
    std::vector<std::string> warnings;
};
FaceGlobals faceGlobals(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);
// Le premier VI, parmi « root » et ceux qu'il appelle, dont le diagramme écrit cette variable globale ; vide : aucun.
std::string globalWriter(const ProjectAnalysis& analysis, const std::string& root, const std::string& globalId);
// Le nom du programme d'un VI exécuté seul, et le début du nom de ses fichiers : face_<VI>.
std::string faceName(const ProjectAnalysis& analysis, const std::string& viName);

// Rend à son nœud la ligne « line » (à partir de 1) du fichier généré « file », nommé comme le
// compilateur le nomme : seul compte le nom, sans les dossiers.
SourcePlace locate(const GeneratedProject& generated, const std::string& file, int line, int column);

// Le nom du projet, tel qu'il s'écrit en C++ : le début du nom des fonctions d'une bibliothèque (library.h).
std::string projectIdent(const Project& project);
// Le nom de ce que le projet produit, sans extension : celui que disent ses options, sinon le même.
std::string executableName(const Project& project);

}  // namespace fl
