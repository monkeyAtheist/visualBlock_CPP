// system_transport.h — le système d'un programme (Filaire 0.48) : ce PC, son écran, son clavier, sa souris, ses
// fenêtres, et le clavier et la souris simulés pour d'autres programmes.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_system.h s'en sert pour les blocs de la
// famille « Système ». Il n'inclut que la bibliothèque standard : <windows.h> et ses macros restent dans
// system_transport.cpp, compilé à part.
//
// Sous Windows, tout y est. Ailleurs, ce PC se lit (son nom, l'utilisateur, le système, la mémoire, le processeur,
// la batterie, le temps depuis le démarrage) ; l'écran, le clavier, la souris, les fenêtres et la simulation lèvent
// Unsupported.
//
// Les coordonnées sont en pixels de l'écran, comptés depuis le coin en haut à gauche de l'écran principal : le
// programme se déclare attentif à l'échelle de chaque écran (« DPI »), et voit les vrais pixels, quelle que soit
// l'échelle réglée dans Windows.
//
// Les touches se nomment en clair, en français ou en anglais, sans souci de la casse, des accents ni des points
// d'abréviation : « A », « 7 », « F5 », « Entrée », « Échap », « Verr. maj. », « Ctrl », « Page suiv. », « Pavé 3 ».
// Un caractère seul désigne la touche qui le donne dans la disposition du clavier en cours (« , », « ! »), sous
// Windows. Un raccourci les joint par « + » : « Ctrl+S », « Ctrl+Maj+Échap », « Alt+F4 ».
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit tel quel.
#pragma once

#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace fl::sys {

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Ce que ce système n'offre pas : hors de Windows, l'écran, le clavier, la souris, les fenêtres et la simulation.
struct Unsupported : Failure {
    using Failure::Failure;
};

// ------------------------------------------------------------------------------------------------------------------
// Ce PC
// ------------------------------------------------------------------------------------------------------------------

struct Machine {
    std::string name;      // son nom sur le réseau
    std::string user;      // le compte qui exécute le programme
    std::string system;    // « Windows 11 Pro 23H2 (build 22631) », « Ubuntu 24.04.1 LTS »
    bool windows = false;  // vrai sous Windows
};
Machine machine();

struct Memory {
    double totalMb = 0;       // la mémoire vive, en Mo (1 Mo = 1 048 576 octets)
    double freeMb = 0;        // ce qui en est disponible
    double usedPercent = 0;   // la part utilisée, de 0 à 100
};
Memory memory();

struct Processor {
    std::string name;           // « Intel(R) Core(TM) i7-1165G7 @ 2.80GHz » ; vide si le système ne le dit pas
    std::string architecture;   // « x64 », « ARM64 », « x86 », « ARM », ou ce que dit le système
    int32_t cores = 0;          // les processeurs logiques
};
Processor processor();

struct Battery {
    bool present = false;   // le PC en a une
    int32_t percent = -1;   // sa charge, de 0 à 100 ; −1 sans batterie, ou si le système ne la connaît pas
    bool plugged = false;   // le PC est sur secteur
};
Battery battery();

double uptimeSeconds();   // le temps depuis le démarrage du PC, en secondes

struct Disk {
    double totalGb = 0;   // en Go (1 Go = 1 073 741 824 octets)
    double freeGb = 0;    // ce que ce programme peut y écrire
};
// Le disque où se trouve ce chemin (un dossier ou un fichier, « C:\ », « /home ») ; vide : celui du dossier courant.
Disk disk(const std::string& path);

// ------------------------------------------------------------------------------------------------------------------
// L'écran, le clavier, la souris (Windows)
// ------------------------------------------------------------------------------------------------------------------

struct Screen {
    int32_t width = 0, height = 0;   // l'écran principal, en pixels
    int32_t count = 0;               // le nombre d'écrans
    int32_t scalePercent = 100;      // l'échelle réglée dans Windows : 100, 125, 150…
};
Screen screen();

// Une touche : son code de touche virtuelle (VK_RETURN, 'A'…), et ce qu'il faut pour la simuler.
struct Key {
    int vk = 0;
    bool extended = false;   // une touche étendue (les flèches, Inser, Suppr, Ctrl droit…)
    int shifts = 0;          // un caractère seul : 1 Maj, 2 Ctrl, 4 Alt, pour l'obtenir dans la disposition en cours
};
// La touche de ce nom. Lève Failure pour un nom inconnu ; Unsupported pour un caractère seul hors de Windows.
Key key(const std::string& name);
// Le nom d'une touche, tel que « Touches enfoncées » le rend : « Entrée », « A », « F5 », « Pavé 3 ».
std::string keyName(int vk);
// Un raccourci : les touches de « Ctrl+Maj+S », dans l'ordre où elles s'enfoncent. Lève Failure pour un nom inconnu
// ou un raccourci vide.
std::vector<Key> combo(const std::string& text);

bool keyDown(const std::string& name);
std::vector<std::string> keysDown();   // les touches enfoncées, dans l'ordre de leurs codes ; sans les boutons de la souris

struct Mouse {
    int32_t x = 0, y = 0;
    bool left = false, right = false, middle = false;   // les boutons tels que les voit l'utilisateur (permutés pour un gaucher)
};
Mouse mouse();

// ------------------------------------------------------------------------------------------------------------------
// Les fenêtres (Windows)
// ------------------------------------------------------------------------------------------------------------------

// Une fenêtre : sa poignée (le HWND de Windows), qui la désigne tant qu'elle existe. 0 : aucune.
using Handle = std::uint64_t;

// Ce que l'on cherche : dans le titre, dans le nom du programme (« notepad.exe »), ou dans la classe de la fenêtre
// (« Notepad », le nom que lui donne son programme) ; le texte entier, un morceau, ou le début ; sans souci de la casse.
enum class Field { Title, Program, Class };
enum class Match { Contains, Exact, Start };
Field fieldOf(const std::string& id);   // « title », « program », « class »
Match matchOf(const std::string& id);   // « contains », « exact », « start »
// Vrai si candidate répond à text. Un texte vide répond à tout, sauf pour « exact », où seul un vide lui répond.
bool matches(const std::string& candidate, const std::string& text, Match how);

// Les fenêtres que montre la barre des tâches, et les boîtes de dialogue, de la plus en avant à la plus en arrière :
// visibles, avec un titre. hidden : aussi celles qui sont cachées.
std::vector<Handle> windows(bool hidden);
// La rank-ième (à partir de 0) de ces fenêtres qui répondent ; 0 s'il n'y en a pas autant.
Handle findWindow(const std::string& text, Field field, Match how, int32_t rank, bool hidden);
Handle foregroundWindow();   // 0 : aucune (pendant un changement de fenêtre, par exemple)

struct WindowInfo {
    bool exists = false;   // faux : elle a été fermée ; le reste vaut alors 0 et faux
    std::string title;
    std::string program;   // « notepad.exe » ; vide si Windows ne le dit pas (un programme lancé en administrateur)
    std::string kind;      // sa classe : « Notepad », « CabinetWClass »
    int32_t x = 0, y = 0, width = 0, height = 0;   // bords compris
    bool visible = false, minimized = false, maximized = false, active = false;
};
WindowInfo windowInfo(Handle h);
bool windowExists(Handle h);

// Ce qui agit sur une fenêtre attend, au plus une seconde, que la fenêtre l'ait fait : un programme qui ne répond plus
// ne bloque pas celui-ci. Une fenêtre réduite ou agrandie est d'abord rendue à sa taille normale pour être déplacée
// ou redimensionnée.
void moveWindow(Handle h, int32_t x, int32_t y);
void resizeWindow(Handle h, int32_t width, int32_t height);
enum class Show { Restore, Minimize, Maximize, Hide, Show };
Show showOf(const std::string& choice);   // « Réduire », « Agrandir », « Taille normale », « Cacher », « Montrer »
void showWindow(Handle h, Show how);
bool bringToFront(Handle h);   // faux : Windows a refusé de la mettre au premier plan
void renameWindow(Handle h, const std::string& title);
void closeWindow(Handle h);    // le lui demande, comme le ferait sa croix ; ne l'attend pas ; rien si elle est déjà fermée

// ------------------------------------------------------------------------------------------------------------------
// La simulation (Windows) : ce qui part vers la fenêtre au premier plan, comme si l'utilisateur le faisait.
// ------------------------------------------------------------------------------------------------------------------

void typeText(const std::string& utf8);   // chaque caractère ; un retour à la ligne est la touche Entrée, une tabulation Tab
enum class Press { Tap, Down, Up };
Press pressOf(const std::string& choice);   // « Appuyer », « Enfoncer », « Relâcher »
void pressKeys(const std::string& text, Press how);
void moveMouse(int32_t x, int32_t y);
enum class Button { Left, Right, Middle };
enum class Click { Single, Double, Down, Up };
// « Clic gauche », « Double-clic », « Clic droit », « Clic du milieu », « Enfoncer le gauche », « Relâcher le gauche »,
// « Enfoncer le droit », « Relâcher le droit ».
void clickOf(const std::string& choice, Button& button, Click& how);
void click(Button button, Click how);
void wheel(int32_t notches);   // positif : vers le haut (en s'éloignant de l'utilisateur)

}  // namespace fl::sys
