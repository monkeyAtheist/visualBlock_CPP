// ihm_transport.h — la fenêtre d'un programme à IHM (Filaire 0.61) : trouver sur ce PC un navigateur qui sait montrer une
// page dans une fenêtre d'application (Edge ou Chrome, lancés avec --app), l'y ouvrir, et savoir quand elle se ferme.
//
// La page est celle que sert le programme lui-même (panel_transport.h) : ce fichier ne lance qu'un navigateur, sur une
// adresse. Il ne connaît ni les diagrammes ni le runtime de Filaire, et n'inclut que la bibliothèque standard.
//
// Le navigateur reçoit un profil à lui, un dossier par programme : sa fenêtre ne dépend ni des extensions ni de la
// session du navigateur de tous les jours, et le processus lancé dure autant qu'elle. Un navigateur déjà ouvert sur ce
// profil (le même programme lancé deux fois) reçoit l'adresse à la place du nouveau, qui se retire aussitôt : c'est la
// page elle-même, par ses demandes, qui dit alors qu'elle est là.
#pragma once

#include <functional>
#include <string>
#include <vector>

namespace fl::ihm {

struct Browser {
    std::string exe;    // son exécutable ; vide : aucun
    std::string name;   // « Microsoft Edge », « Google Chrome »…
};

// Le navigateur de la fenêtre : Edge, puis Chrome sous Windows (Edge y est toujours, tenu à jour par Windows) ; Chrome,
// Chromium, Edge, Brave ailleurs. La variable d'environnement FILAIRE_IHM_BROWSER le remplace : un chemin, ou un nom que
// le système cherche comme une commande.
Browser findBrowser();

// La fenêtre au démarrage (0.62) : à la taille qu'on lui donne, agrandie, ou en plein écran — le mode « kiosque » du
// navigateur, sans barre de titre ni croix, dont on ne sort pas par F11 (Alt+F4 la ferme).
enum class Start { Sized = 0, Maximized = 1, Fullscreen = 2 };

struct WindowSettings {
    std::string url;      // l'adresse de la page
    std::string app;      // le nom du programme : le dossier de son profil de navigateur le porte
    int width = 0;        // la taille de la fenêtre, en pixels ; zéro : celle que choisit le navigateur
    int height = 0;
    Start start = Start::Sized;
    bool others = false;  // sa page en ouvrira d'autres : agrandie, elle l'est seule (windowArguments) ; elles vont sur chaque écran (openWindow)
};

// Ce navigateur est-il Microsoft Edge ? Son plein écran se demande autrement que celui de Chrome.
bool isEdge(const Browser& browser);

// Le dossier du profil du navigateur pour ce programme : %LOCALAPPDATA%\Filaire\IHM\<programme> sous Windows,
// $XDG_CACHE_HOME/filaire/ihm/<programme> (ou ~/.cache/…) ailleurs ; FILAIRE_IHM_PROFILE le remplace. Vide si le système
// ne dit pas où le mettre : la fenêtre s'ouvre alors dans le profil de tous les jours.
std::string profileDir(const std::string& app);

// Les arguments donnés au navigateur ; profile : le dossier de son profil, vide s'il n'en a pas à lui. FILAIRE_IHM_FLAGS
// en ajoute, séparés par des espaces. edge : le navigateur est Microsoft Edge (voir isEdge). À sa taille : une fenêtre
// d'application (--app) de la taille donnée. Agrandie : la même, --start-maximized, sauf si elle en ouvre d'autres, que
// l'option agrandirait aussi : elle s'ouvre alors à sa taille, et s'agrandit quand sa page se présente (noteWindow). En plein
// écran : --kiosk, avec l'adresse à la manière d'Edge (« --kiosk <adresse> --edge-kiosk-type=fullscreen », ce que sa
// documentation donne) ou de Chrome (--kiosk --app=<adresse>).
std::vector<std::string> windowArguments(const WindowSettings& settings, const std::string& profile, bool edge = false);

// Ouvre la fenêtre. onExit, s'il est donné, est appelé depuis un autre fil quand le navigateur lancé s'arrête, avec sa
// durée de vie en millisecondes. Rend faux, et dit pourquoi, si rien n'a pu être lancé. Si sa page doit en ouvrir d'autres, le
// profil à elle permet d'avance aux pages du programme (http://127.0.0.1) de les poser sur un autre écran que le leur.
bool openWindow(const Browser& browser, const WindowSettings& settings, std::function<void(long long)> onExit, std::string& error);

// Arrête le navigateur lancé par openWindow, s'il tourne encore : le dernier recours, quand la page n'a pas su fermer sa
// fenêtre elle-même. Sans effet sinon.
void closeWindow();

// Met au premier plan la fenêtre du navigateur lancé par openWindow, réduite ou non. Sous Windows : le système ne l'accorde
// qu'au programme que l'utilisateur vient de servir ; le bouton de la fenêtre clignote sinon dans la barre des tâches. Rend
// faux si la fenêtre n'a pas été trouvée. Ailleurs, sans effet : faux.
bool raiseWindow();
// De même, une autre des fenêtres de ce navigateur : celle qui porte ce titre.
bool raiseWindow(const std::string& title);

// La page de la fenêtre du programme se présente : laquelle c'est, parmi celles du navigateur, se retient maintenant. Le programme
// peut en ouvrir d'autres ensuite, et c'est elle que raiseWindow met au premier plan. Agrandie sans que le navigateur le sache
// (windowArguments), elle l'est à cet instant. Sans effet hors de Windows, où sa page s'agrandit elle-même (windows.js).
void noteWindow();

// La fenêtre où l'utilisateur vient d'agir (un HWND), pour ouvrir devant elle une boîte du système (après la 0.62) : celle du
// navigateur lancé par openWindow qui est au premier plan, à défaut sa première fenêtre ; s'il n'y en a pas, la fenêtre au premier
// plan. Ailleurs que sous Windows : nul.
void* frontWindow();

// Ouvre l'adresse dans le navigateur par défaut du système. Faux s'il n'y a rien pour l'ouvrir.
bool openDefault(const std::string& url);

// Dit une erreur à qui a lancé le programme : sur la sortie d'erreur, et, sous Windows, dans une boîte de message quand le
// programme n'a ni console ni sortie d'erreur où l'écrire (lancé d'un double-clic).
void alert(const std::string& title, const std::string& message);

// Lance f dans un fil détaché, qui ne commence qu'une fois détaché (0.62). Sous Windows, les fils de MinGW-w64 (winpthreads,
// jusqu'à son correctif d'octobre 2026) recyclent la fiche d'un fil que l'on détache alors qu'il a déjà fini, pendant que ce
// fil la tient encore : le fil créé juste après peut alors ne jamais exécuter sa fonction, ou planter le programme. Un fil
// qui n'a pas commencé n'a pas fini : cette porte ne fait rien d'autre. Le serveur de la face-avant (panel_transport.cpp)
// lance ainsi le fil de chaque requête. Si le système refuse un fil de plus, std::system_error, comme std::thread.
void launchDetached(std::function<void()> f);

// --- Ce qui suit sert aux essais ---

// Un argument entre guillemets selon les règles de CommandLineToArgvW (la ligne de commande de Windows).
std::wstring quoted(const std::wstring& argument);
// Le nom d'un dossier fait d'un nom de programme : ses lettres (accentuées comprises), ses chiffres, « - », « _ » et
// « . » ; le reste devient « _ », et les points de la fin s'en vont. « programme » s'il n'en reste rien.
std::string folderName(const std::string& app);

}  // namespace fl::ihm
