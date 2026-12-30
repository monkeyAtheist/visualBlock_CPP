// panel_transport.h — la face-avant d'un programme (Filaire 0.59) : les commandes et les indicateurs d'un VI exécuté
// depuis sa face-avant, et le petit serveur local par lequel l'éditeur les lit et les règle pendant que le programme
// tourne.
//
// Un emplacement (Slot) est une commande ou un indicateur : une valeur du programme que la face-avant montre. Chacun
// s'inscrit ici à sa création et s'en retire à sa destruction ; sa dernière valeur reste lisible après lui. Le programme
// lit et écrit ses emplacements comme des variables (fl_panel.h) ; la page lit ceux qui ont changé, et règle les
// commandes.
//
// Le serveur n'écoute que cette machine (127.0.0.1), sur un port que le système choisit, et ne répond qu'à qui donne le
// jeton de l'exécution. Deux requêtes :
//   GET /state?since=N&t=jeton   ce qui a changé depuis la version N : {"version":V,"done":false,"code":0,"values":{…}}.
//                                 Rien n'a changé : la réponse attend, vingt secondes au plus.
//   POST /set?t=jeton             règle une commande : {"id":"v1","value":2.5}. Un bouton armé : "latch":true, et
//                                 "held":true tant qu'il est tenu ; {"id":"v3","release":true} quand il est relâché.
//                                 Ou annonce ce que l'utilisateur fait d'un élément (panel_events.h) : {"id":"#Texte1",
//                                 "event":"click","x":12,"y":5}, {"id":"v3","event":"key","key":"Ctrl+S"} ; "shown":"v3",
//                                 la variable que cet élément montre.
//                                 Rend {"ok":true}, ou {"ok":false,"error":"…"}.
// L'état complet (since=0) dit aussi « hears », ce que le programme attend des éléments : {"v3":["click"],"#Texte1":["key"]}.
// Et un état porte « calls », ce que le diagramme fait faire aux éléments, une fois : [{"id":"#Texte1","do":"scroll","line":12},
// {"id":"v1","do":"focus"}, {"id":"v5","do":"clear","trails":{"v5":40},"t":3.2}].
//
// L'IHM d'un programme (0.61). Un programme construit avec une IHM montre la face-avant de son VI principal dans une
// fenêtre à lui : il sert lui-même la page, l'ouvre dans une fenêtre d'application (ihm_transport.h), attend qu'elle s'y
// présente, exécute son diagramme, et s'arrête quand la fenêtre se ferme. Le jeton est alors tiré au sort par le
// programme, et donné à la page dans son adresse. Cinq requêtes de plus :
//   GET  /<fichier>          un fichier de la page (sans jeton : ce ne sont que des fichiers) ; « / » est index.html
//   POST /hello?t=jeton      la page se présente : {"page":"<identifiant>","traced":{"v5":1024},"dialogs":true}
//   POST /bye?t=jeton        la page s'en va : {"page":"<identifiant>"}
//   POST /answer?t=jeton     la réponse à une boîte de dialogue : {"id":3,"button":0,"text":"…"}
//   POST /front?t=jeton      une vraie fenêtre que la page a ouverte passe devant les autres : {"title":"…"} (Windows)
// La page donne son identifiant à chaque demande d'état (&page=…). L'état gagne « dialog » (la boîte de dialogue à
// montrer), « error » (l'erreur qui a arrêté le diagramme) et « closing » (la fenêtre doit se fermer).
//
// Les boîtes de dialogue d'un VI exécuté depuis sa face-avant (0.61) : quand init.json dit "dialogs":true, qui a lancé le
// VI (l'éditeur) sait les montrer ; l'état porte alors « dialog », et POST /answer?t=jeton y répond, comme dans une IHM.
//
// Les événements (après la 0.62) : ce que l'utilisateur règle dans la fenêtre, et sa fermeture, sont aussi rendus au
// diagramme comme des événements, par panel_events.h — commun à cette fenêtre et à la fenêtre de bureau.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_panel.h s'en sert. Il n'inclut que la
// bibliothèque standard ; le réseau est celui des liaisons (link_transport.cpp), la fenêtre celle d'ihm_transport.cpp.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace fl::panel {

// Une écriture tracée (0.60) : sa version, son instant (en secondes depuis l'ouverture de la face-avant), sa valeur.
struct Sample {
    std::uint64_t version = 0;
    double t = 0;
    double v = 0;
};

class Slot {
public:
    virtual ~Slot() = default;
    // Sa valeur en JSON si elle a changé depuis la version since ; changed reçoit la version de son dernier changement.
    virtual bool snapshot(std::uint64_t since, std::string& json, std::uint64_t& changed) const = 0;
    // Une valeur venue de la page, en JSON. latch : la lecture la remettra à faux (un bouton armé) ; held : pas avant
    // qu'il soit relâché. Faux, et pourquoi, si elle ne convient pas : la commande garde alors sa valeur.
    virtual bool assign(const std::string& json, bool latch, bool held, std::string& error) = 0;
    // Le bouton tenu est relâché.
    virtual void release() = 0;
    // La version de son dernier changement : la page sait ainsi depuis quel état le programme connaît ce qu'elle a réglé.
    virtual std::uint64_t changed() const = 0;
    // La trace (0.60), pour un graphe déroulant : garder les « capacity » dernières écritures d'un nombre, chacune avec son
    // instant. Sans effet sur ce qui n'est pas un nombre.
    virtual void trace(std::size_t capacity) = 0;
    // Les écritures tracées de version v, since < v <= upto, ajoutées à « out » de la plus ancienne à la plus récente.
    // « before » : le nombre d'écritures faites avant la première rendue — la page sait ainsi lesquelles elle a déjà, et
    // combien lui ont échappé. Faux s'il n'y en a pas.
    virtual bool trail(std::uint64_t since, std::uint64_t upto, std::vector<Sample>& out, std::uint64_t& before) const = 0;
    // L'événement de sa dernière écriture venue de la fenêtre a été traité par une structure d'événements
    // (panel_events.h, après la 0.62) : un bouton armé retombe, comme s'il avait été lu. Sans effet sur le reste.
    virtual void taken() {}
    // Reprend sa valeur initiale, comme si le diagramme l'écrivait (une méthode de l'IHM, format 52 des VI).
    virtual void reset() {}
    // Oublie ses écritures tracées. Rend leur nombre depuis le début, gardées ou non : c'est le rang de la prochaine.
    virtual std::uint64_t clearTrail() { return 0; }

    std::string id;         // l'identifiant de sa variable dans le VI : « v1 » ; celui d'une variable globale : « g1 »
    std::string name;       // son nom, pour les messages
    bool control = false;   // une commande : la page peut la régler
    // Une variable globale du projet : tous les VI la lisent. Un bouton ne s'y arme pas — la première lecture le
    // désarmerait pour les autres : il commute.
    bool everyone = false;
};

// La version suivante : chaque changement d'un emplacement en prend une, sous le verrou de l'emplacement.
std::uint64_t nextVersion();
// Ce que la trace d'un indicateur garde : la longueur demandée (init.json), 1 024 écritures si elle ne dit rien, 65 536 au
// plus. Au-delà, les plus anciennes s'effacent.
constexpr std::size_t kTrail = 1024;
constexpr std::size_t kTrailMax = 65536;
// Les secondes écoulées depuis l'ouverture de la face-avant (depuis le premier appel, sans elle).
double elapsed();

// Inscrit un emplacement. Une commande reçoit aussitôt la valeur que l'exécution lui donne au départ (init.json), s'il y
// en a une ; une valeur qui ne convient pas est dite sur la sortie d'erreur, et la commande garde la sienne.
void add(Slot& slot);
// Retire un emplacement : sa dernière valeur reste lisible par la page.
void remove(Slot& slot);

// Lit dans les arguments du programme « --filaire-face=<dossier> », le dossier de l'exécution : son init.json donne le
// jeton et les valeurs de départ des commandes. Sans cet argument, le programme tourne sans serveur, avec les valeurs
// initiales de ses variables. L'argument est retiré de la liste : le programme ne le voit pas parmi les siens. À appeler
// avant de créer les emplacements. Rend vrai si une face-avant est demandée.
bool open(int& argc, char** argv);
// Ouvre le serveur, et écrit son port dans le fichier « port » du dossier de l'exécution. Sans effet sans face-avant.
void start();
// Le VI a fini, avec ce code de sortie : la page le saura. Écrit les dernières valeurs dans le fichier « final.json » du
// dossier de l'exécution, attend, deux secondes au plus, que la page les ait lues si elle écoute, puis ferme le serveur.
void finish(int code);

// Le port du serveur ; zéro s'il n'est pas ouvert.
int port();

// --- Les méthodes de l'IHM (format 52 des VI) : ce que le diagramme fait faire à un élément, ou à la fenêtre ---
//
// Un ordre part avec le prochain état, après les valeurs et les réglages écrits avant lui ; le diagramme n'attend pas qu'il
// soit fait. Sa cible est nommée comme celle d'un geste (panel_events.h) : « v3 », « g1 », tous les éléments qui montrent la
// variable ; « #Texte1 », un élément.

// Un ordre pour la fenêtre.
struct Order {
    std::string id;                 // sa cible
    std::string method;             // « focus », « scroll », « clear », « front »
    std::string args;               // ses paramètres, des membres JSON : « "line":12 » ; vide : aucun
    std::uint64_t version = 0;      // quand il a été donné
};

// Les ordres que la fenêtre n'a pas forcément lus. Le même ordre à la même cible remplace celui d'avant, et passe après les
// autres : une boucle qui le redonne à chaque tour n'en fait pas une file, et c'est toujours le dernier qui compte. À tenir
// sous un verrou.
class Orders {
public:
    void give(Order order)
    {
        for (std::size_t k = 0; k < all_.size(); ++k) {
            if (all_[k].id != order.id || all_[k].method != order.method) continue;
            all_.erase(all_.begin() + static_cast<std::ptrdiff_t>(k));
            break;
        }
        all_.push_back(std::move(order));
    }
    // Ceux des versions since < v <= upto, du plus ancien au plus récent. Une page qui arrive (since : 0) n'a que ceux que
    // personne n'a encore reçus : un ordre se fait une fois.
    std::vector<Order> since(std::uint64_t since, std::uint64_t upto)
    {
        const std::uint64_t from = since == 0 ? given_ : since;
        std::vector<Order> out;
        for (const Order& order : all_)
            if (order.version > from && order.version <= upto) out.push_back(order);
        if (upto > given_) given_ = upto;
        return out;
    }

private:
    std::vector<Order> all_;
    std::uint64_t given_ = 0;       // la version du dernier état rendu
};

// Donne un ordre à la fenêtre. Sans effet sans fenêtre.
void order(const std::string& id, const std::string& method, const std::string& args);
// Ces variables reprennent leur valeur initiale.
void resetValues(const std::vector<std::string>& ids);
// Efface les courbes d'un graphe déroulant : ce que ces variables ont gardé de leurs écritures, ici et dans la fenêtre. id : la
// cible.
void clearTrails(const std::string& id, const std::vector<std::string>& traced);
// Met la fenêtre au premier plan, si le système le permet.
void raiseWindow();
// Ferme la fenêtre comme le ferait l'utilisateur : sa commande d'arrêt, son événement, puis la fin du programme.
void closeWindow();

// --- L'IHM d'un programme (0.61) ---

// Un fichier de la page, compilé dans le programme.
struct Asset {
    const char* path;             // « index.html », « js/elements.js »
    const char* type;             // son type MIME
    const unsigned char* data;
    std::size_t size;
};

struct Ihm {
    std::string app;              // le nom du programme : le profil du navigateur de sa fenêtre le porte
    int width = 0;                // la taille de ce que la fenêtre montre, en pixels
    int height = 0;
    bool closeAtEnd = false;      // la fenêtre se ferme quand le diagramme a fini
    int start = 0;                // la fenêtre au démarrage (0.62) : 0, à la taille donnée ; 1, agrandie ; 2, en plein écran
    bool others = false;          // agrandie, elle ouvrira d'autres fenêtres, qui gardent leur taille (format 56 des VI, 12 des vues)
    // La commande booléenne que la fermeture de la fenêtre met à vrai (son identifiant) : le diagramme finit alors de
    // lui-même, dix secondes au plus. Vide : fermer la fenêtre arrête le programme sur-le-champ.
    std::string stop;
    const Asset* assets = nullptr;
    std::size_t assetCount = 0;
};

// Ouvre l'IHM : le serveur, puis la fenêtre ; attend que la page s'y présente (une minute au plus). Rend faux si la fenêtre
// ne s'est pas ouverte ou si la page n'est pas venue : l'erreur est dite (ihm::alert), et le programme n'a plus qu'à
// finir. À appeler une fois, avant d'exécuter le diagramme. La variable d'environnement FILAIRE_IHM_BROWSER=aucun
// n'ouvre aucune fenêtre : l'adresse est écrite sur la sortie d'erreur (« IHM : http://127.0.0.1:port/?t=jeton »), à qui
// veut la montrer.
bool openIhm(const Ihm& ihm);
// Le diagramme a fini, avec ce code de sortie, et ce message s'il s'est arrêté sur une erreur que rien n'a attrapée. La
// page le montre ; l'appel rend la main quand la fenêtre est fermée (aussitôt si elle l'est déjà). Rend le code de sortie
// du programme.
int closeIhm(int code, const std::string& error);

// Une boîte de dialogue, montrée dans la fenêtre.
struct Dialog {
    std::string kind;                   // « message », « question », « input »
    std::string title;
    std::string text;
    std::vector<std::string> buttons;   // les libellés de ses boutons ; le premier est celui de la touche Entrée
    std::string value;                  // « input » : le texte de départ
    std::string check;                  // « input » : « f64 » ou « i32 », la page n'accepte qu'un tel nombre ; vide : un texte
    bool cancel = false;                // elle peut se refermer sans réponse (Échap, le dernier bouton)
};
struct Answer {
    int button = -1;                    // le bouton choisi, à partir de zéro ; −1 : refermée sans réponse
    std::string text;                   // « input » : le texte saisi
};
// Montre la boîte et attend sa réponse. Faux si personne ne sait la montrer (un programme sans IHM, un VI lancé sans
// l'éditeur) : à l'appelant de poser sa question autrement. Une boîte à la fois : un second appel attend la fin du
// premier. Si la fenêtre se ferme avant la réponse, rend vrai avec le bouton −1.
bool ask(const Dialog& dialog, Answer& answer);
// Vrai si une boîte de dialogue serait montrée : le programme a son IHM et sa page s'est présentée, ou il s'exécute
// depuis sa face-avant dans l'éditeur.
bool asks();

// --- Ce qui suit sert aux essais ---

// Découpe un objet JSON en ses membres : le nom, décodé, et le texte de la valeur, tel quel. Faux si le texte n'est pas
// un objet bien formé. Un nom donné deux fois garde sa dernière valeur.
struct Member {
    std::string name;
    std::string value;
};
bool splitObject(const std::string& text, std::vector<Member>& members);

}  // namespace fl::panel
