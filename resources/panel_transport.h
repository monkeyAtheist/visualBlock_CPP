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
//   GET /picture?id=v2&k=3&t=jeton   les pixels de l'image que porte cette variable (après la 0.62) : sa largeur et sa hauteur,
//                                 chacune sur quatre octets, celui de poids faible d'abord ; puis quatre octets par pixel —
//                                 rouge, vert, bleu, alpha —, rangée par rangée depuis le haut. k : la montrer k fois plus
//                                 petite. L'état ne dit d'une image que sa taille et son numéro, {"w":640,"h":480,"v":12}.
//                                 id=popup-3 : l'image que montre la popup 3, tant qu'elle est ouverte.
// Le disque (après la 0.62), pour un programme dont l'IHM fait choisir un fichier (disk_transport.h) ; un autre ne les
// connaît pas :
//   POST /files?t=jeton      ce que contient un dossier : {"path":"mesures","stamp":"…"}. Rend {"ok":true,"path":"C:\\mesures",
//                                 "parent":"C:\\","dirs":[{"name":…,"mtime":…}],"files":[{"name":…,"size":…,"mtime":…}],
//                                 "stamp":"…"}, ou {"ok":true,"same":true} si rien n'y a changé depuis ce « stamp ».
//   POST /places?t=jeton     d'où partir : {"ok":true,"places":[{"id":"desktop","path":…}],"sep":"\\","here":…,"box":true} —
//                                 here : le dossier courant du programme ; box : ce système a sa boîte « Ouvrir ».
//   POST /browse?t=jeton     ouvre cette boîte : {"kind":"open","files":"*.csv","title":"…","value":"…"} rend {"ok":true,
//                                 "ticket":3} ; {"ticket":3} attend qu'elle se referme, vingt secondes au plus : {"ok":true,
//                                 "done":true,"path":…} (sans « path » : refermée sans rien choisir), ou "done":false. Une boîte
//                                 à la fois.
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
//   POST /answer?t=jeton     la réponse à une boîte de dialogue : {"id":3,"button":0,"text":"…"} ; à une popup, aussi
//                            « on », ses cases, un signe chacune ("101"), et « pick », le rang de la réponse choisie.
//                            {"notice":4} : l'utilisateur a fermé la notification 4
//   POST /front?t=jeton      une vraie fenêtre que la page a ouverte passe devant les autres : {"title":"…"} (Windows)
// La page donne son identifiant à chaque demande d'état (&page=…). L'état gagne « dialog » (la boîte de dialogue à
// montrer), « notices » (les notifications qui n'ont pas fini leur temps), « error » (l'erreur qui a arrêté le diagramme) et
// « closing » (la fenêtre doit se fermer).
//
// Les boîtes de dialogue d'un VI exécuté depuis sa face-avant (0.61) : quand init.json dit "dialogs":true, qui a lancé le
// VI (l'éditeur) sait les montrer ; l'état porte alors « dialog » et « notices », et POST /answer?t=jeton y répond, comme
// dans une IHM.
//
// Les événements (après la 0.62) : ce que l'utilisateur règle dans la fenêtre, et sa fermeture, sont aussi rendus au
// diagramme comme des événements, par panel_events.h — commun à cette fenêtre et à la fenêtre de bureau.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_panel.h s'en sert. Il n'inclut que la
// bibliothèque standard ; le réseau est celui des liaisons (link_transport.cpp), la fenêtre celle d'ihm_transport.cpp.
#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace fl::disk {
struct Tools;   // disk_transport.h
}
namespace fl::frame {
struct Tools;   // frame_transport.h
}

namespace fl::panel {

// Une écriture tracée (0.60) : sa version, son instant (en secondes depuis l'ouverture de la face-avant), sa valeur.
struct Sample {
    std::uint64_t version = 0;
    double t = 0;
    double v = 0;
};

// Les pixels d'une image du programme (après la 0.62), pour l'élément qui la montre : quatre octets par pixel — rouge, vert,
// bleu, alpha —, rangée par rangée depuis le haut. Ce sont ceux de l'image, qu'on ne recopie pas : « pixels » les garde tant
// qu'on s'en sert, et le diagramme qui la change en fait une autre. Une image vide n'en a pas.
struct Picture {
    int width = 0;
    int height = 0;
    std::shared_ptr<const std::uint8_t> pixels;
};

// La même, k fois plus petite : de quoi la montrer dans un cadre bien plus petit qu'elle. Chaque pixel fait la moyenne de ceux
// qu'il remplace, pondérée par leur opacité : ce qui ne se voit pas n'a pas de couleur.
inline Picture reduced(const Picture& from, int k)
{
    if (k < 2 || !from.pixels || from.width < 1 || from.height < 1) return from;
    Picture out;
    out.width = (std::max)(1, from.width / k);
    out.height = (std::max)(1, from.height / k);
    const auto data = std::make_shared<std::vector<std::uint8_t>>(static_cast<std::size_t>(out.width) * static_cast<std::size_t>(out.height) * 4);
    // Où commence, dans l'image, ce que remplace la i-ième colonne ou rangée : toute l'image y passe, jusqu'à son bord.
    const auto start = [](int i, int size, int count) { return static_cast<int>(static_cast<long long>(i) * size / count); };
    std::uint8_t* to = data->data();
    for (int y = 0; y < out.height; ++y) {
        const int y0 = start(y, from.height, out.height);
        const int y1 = start(y + 1, from.height, out.height);
        for (int x = 0; x < out.width; ++x, to += 4) {
            const int x0 = start(x, from.width, out.width);
            const int x1 = start(x + 1, from.width, out.width);
            std::uint64_t red = 0;
            std::uint64_t green = 0;
            std::uint64_t blue = 0;
            std::uint64_t alpha = 0;
            for (int row = y0; row < y1; ++row) {
                const std::uint8_t* p = from.pixels.get() + (static_cast<std::size_t>(row) * static_cast<std::size_t>(from.width) + static_cast<std::size_t>(x0)) * 4;
                for (int column = x0; column < x1; ++column, p += 4) {
                    red += static_cast<std::uint64_t>(p[0]) * p[3];
                    green += static_cast<std::uint64_t>(p[1]) * p[3];
                    blue += static_cast<std::uint64_t>(p[2]) * p[3];
                    alpha += p[3];
                }
            }
            if (alpha == 0) continue;   // rien à voir : des zéros
            const std::uint64_t count = static_cast<std::uint64_t>(y1 - y0) * static_cast<std::uint64_t>(x1 - x0);
            to[0] = static_cast<std::uint8_t>((red + alpha / 2) / alpha);
            to[1] = static_cast<std::uint8_t>((green + alpha / 2) / alpha);
            to[2] = static_cast<std::uint8_t>((blue + alpha / 2) / alpha);
            to[3] = static_cast<std::uint8_t>((alpha + count / 2) / count);
        }
    }
    out.pixels = std::shared_ptr<const std::uint8_t>(data, data->data());
    return out;
}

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
    // L'image qu'il porte, telle qu'elle est à présent (après la 0.62). Faux : il ne porte pas d'image.
    virtual bool picture(Picture&) const { return false; }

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
// dossier de l'exécution, et ses dernières images à côté (« v2.image » : ce que rendrait /picture), attend, deux secondes au plus, que la page les ait lues si elle écoute, puis ferme le serveur.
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
    bool others = false;          // sa page en ouvrira d'autres (format 56 des VI, 12 des vues)
    // La commande booléenne que la fermeture de la fenêtre met à vrai (son identifiant) : le diagramme finit alors de
    // lui-même, dix secondes au plus. Vide : fermer la fenêtre arrête le programme sur-le-champ.
    std::string stop;
    const Asset* assets = nullptr;
    std::size_t assetCount = 0;
    // Le disque (disk_transport.h, après la 0.62), quand un élément fait choisir un fichier. Nul : aucun, et la page n'en lit rien.
    const fl::disk::Tools* disk = nullptr;
    // De quoi donner les pages des cadres web (frame_transport.h, après la 0.62), quand l'IHM en a un. Nul : aucun.
    const fl::frame::Tools* frames = nullptr;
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

// Une boîte de dialogue, montrée dans la fenêtre : celle des blocs « Message », « Question », « Saisir une valeur », d'une
// demande de la console ; ou une popup (après la 0.62), que ses blocs règlent davantage.
struct Dialog {
    std::string kind;                   // « message », « question », « input » ; une popup : « popup », « check », « choose », « prompt », « number »
    std::string title;
    std::string text;
    std::vector<std::string> buttons;   // les libellés de ses boutons ; le premier est celui de la touche Entrée. Une popup peut n'en avoir aucun
    std::string value;                  // « input », « prompt », « number » : le texte de départ
    std::string check;                  // « input », « number » : « f64 » ou « i32 », la page n'accepte qu'un tel nombre ; vide : un texte
    bool cancel = false;                // elle peut se refermer sans réponse (Échap ; une popup montre aussi une croix)

    // --- Ce que règle une popup ---
    std::string nature;                 // son logo et sa couleur : « info », « success », « warning », « error », « question » ; vide : neutre
    int width = 0;                      // sa largeur, en pixels ; 0 : l'ordinaire
    Picture picture;                    // une image, sous son texte ; vide : aucune
    std::vector<std::string> items;     // « check » : ses cases ; « choose » : ses réponses
    std::vector<bool> on;               // « check » : les cases cochées au départ
    int pick = -1;                      // « choose » : la réponse choisie au départ ; −1 : aucune
    // Ce qu'il faut pour que le premier bouton s'active. 1 : une case, une réponse, un texte ; 2 : toutes les cases ; 0 : rien.
    int need = 0;
    // « choose » : « list » (toutes sous les yeux), « menu » (une liste qui se déplie), « buttons » (un bouton chacune, qui répond
    // aussitôt). « prompt » : « line », « secret » (un mot de passe, qu'on ne lit pas), « lines » (plusieurs lignes). « number » :
    // « field », « slider » (un curseur, d'une borne à l'autre).
    std::string look;
    std::string hint;                   // « prompt » : ce que montre la saisie tant qu'elle est vide ; « number » : l'unité
    int most = 0;                       // « prompt » : le plus de caractères qu'on y écrit ; 0 : sans limite
    double low = -std::numeric_limits<double>::infinity();   // « number » : ses bornes, comprises
    double high = std::numeric_limits<double>::infinity();
    double step = 0;                    // « number » : l'écart entre deux valeurs du curseur ; 0 : un centième de sa course
    long long delay = 0;                // elle se referme d'elle-même au bout de ce temps, en millisecondes ; 0 : jamais
    int late = -1;                      // … comme par ce bouton, s'il est actif ; −1 : sans réponse
};
struct Answer {
    int button = -1;                    // le bouton choisi, à partir de zéro ; −1 : refermée sans réponse
    std::string text;                   // « input », « prompt », « number » : le texte saisi
    std::vector<bool> on;               // « check » : ses cases, autant que la popup en a
    int pick = -1;                      // « choose » : le rang de la réponse choisie ; −1 : aucune
};
// Montre la boîte et attend sa réponse. Faux si personne ne sait la montrer (un programme sans IHM, un VI lancé sans
// l'éditeur) : à l'appelant de poser sa question autrement. Une boîte à la fois : un second appel attend la fin du
// premier. Si la fenêtre se ferme avant la réponse, rend vrai avec le bouton −1.
bool ask(const Dialog& dialog, Answer& answer);
// Vrai si une boîte de dialogue serait montrée : le programme a son IHM et sa page s'est présentée, ou il s'exécute
// depuis sa face-avant dans l'éditeur.
bool asks();

// Une notification (après la 0.62) : une information dans un coin de la fenêtre, que le diagramme n'attend pas.
struct Notice {
    std::string nature;                 // comme pour une popup
    std::string title;
    std::string text;
    std::string corner;                 // « tl », « br », « bl » ; vide : en haut à droite
    long long lasts = 5000;             // ce qu'elle dure, en millisecondes, depuis qu'on la voit ; 0 : jusqu'à ce qu'on la ferme
};
// Ce qu'une fenêtre en montre à la fois : une de plus, et la plus ancienne s'en va.
constexpr std::size_t kNotices = 5;
// La montre. Faux si personne ne sait le faire, comme ask : à l'appelant de la dire autrement.
bool notify(const Notice& notice);

// --- Ce qui suit sert aux essais ---

// Découpe un objet JSON en ses membres : le nom, décodé, et le texte de la valeur, tel quel. Faux si le texte n'est pas
// un objet bien formé. Un nom donné deux fois garde sa dernière valeur.
struct Member {
    std::string name;
    std::string value;
};
bool splitObject(const std::string& text, std::vector<Member>& members);

}  // namespace fl::panel
