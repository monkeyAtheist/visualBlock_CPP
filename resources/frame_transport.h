// frame_transport.h — les pages que montrent les cadres web d'une IHM (après la 0.62) : une page HTML entière, avec ses styles
// et ses scripts, prise parmi les fichiers de la vue, sur le disque, ou écrite par le diagramme.
//
// Un cadre web est un « iframe » dans la page du programme. Ce qu'il montre ne doit rien pouvoir sur elle : ni la lire, ni lui
// prendre le jeton qui règle ses commandes. Un navigateur sépare deux pages qui ne viennent pas de la même adresse ; celles des
// cadres ont donc la leur, 127.0.0.2, à un port à elles, ouverte à la première qu'on demande. C'est, pour lui, une autre machine :
// il leur donne un processus à elles, et un script qui tourne sans fin n'y fige pas la fenêtre du programme — à 127.0.0.1, même à
// un autre port, il la figeait.
//
// Rien ne s'y lit sans une clé que rien ne devine : « http://127.0.0.2:50123/~9f…/aide/index.html ». Une clé donne un lieu (place) :
// les fichiers de la vue, puis un dossier du disque et ce qu'il contient, jamais ce qui est au-dessus.
//
// Un programme dont l'IHM n'a pas de cadre web n'emporte pas frame_transport.cpp (codegen.cpp) : ce qui sert les fenêtres
// (panel_transport.cpp, desktop_transport.cpp) ne l'appelle donc que par ses outils (Tools), jamais par un nom.
//
// Une fenêtre de bureau n'a pas de navigateur : elle ouvre la même page, à la même adresse, dans celui du poste.
//
// Les textes et les chemins sont en UTF-8. Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire.
#pragma once

#include <functional>
#include <memory>
#include <string>

namespace fl::frame {

// Ce que dit le texte d'un cadre web : rien ; du HTML ; l'adresse d'un site, que « what » reçoit complétée ; un fichier, dont il
// reçoit le chemin. La page a la même règle (web/js/webframe.js, pageOf).
enum class Kind { Nothing, Html, Site, File };
Kind kindOf(const std::string& text, std::string& what);

// Les lettres et le fond d'un cadre, comme un style les écrit : le thème (« light », « dark »), « #18222e », « #ffffff », « 13px
// sans-serif ».
struct Look {
    std::string scheme, ink, fill, font;
};
// Un morceau de HTML mis en page avec elles ; une page entière, qui se dit telle — « <!doctype », « <html », « <head », « <body » —,
// reste ce qu'elle est. La page a la même règle (webframe.js, dressed).
bool wholePage(const std::string& html);
std::string dressed(const std::string& html, const Look& look);

// Le type d'un fichier, d'après son nom : « text/html; charset=utf-8 ».
const char* typeOf(const std::string& name);

// Un fichier de la vue, que le programme emporte : ses octets ; faux s'il n'en a pas de ce nom (« aide/index.html »).
using Files = std::function<bool(const std::string& name, std::string& bytes)>;

struct Page {
    std::string url;       // l'adresse à donner au cadre
    std::string stamp;     // ce qui change quand le fichier du disque change ; vide : il ne change pas
    std::string error;     // pourquoi elle n'est pas là ; vide : elle y est
};

class Server {
public:
    virtual ~Server() = default;
    // Un lieu : ces fichiers d'abord, puis ce dossier du disque ; il peut n'y avoir que l'un des deux. Rend sa clé.
    virtual std::string place(const Files& files, const std::string& folder) = 0;
    virtual void forget(const std::string& place) = 0;
    // La page que nomme ce chemin : un fichier de ce lieu, ou d'ailleurs sur le disque ; un dossier donne son index.html. Ce qui
    // suit « # » ou « ? » va avec l'adresse : « aide/index.html#réglages ».
    virtual Page file(const std::string& place, const std::string& path) = 0;
    // Un texte HTML, gardé pour ce cadre à la place de son précédent. Ce qu'il nomme se cherche dans ce lieu.
    virtual Page text(const std::string& place, const std::string& frame, const std::string& html) = 0;
};

// Ouvre l'adresse des cadres : celle-ci, ou 127.0.0.1 là où elle ne s'ouvre pas. Lève std::runtime_error.
std::unique_ptr<Server> open(const std::string& address);

// Ce que les fenêtres d'un programme demandent aux cadres : les fonctions ci-dessus.
struct Tools {
    std::unique_ptr<Server> (*open)(const std::string& address);
    Kind (*kindOf)(const std::string& text, std::string& what);
    std::string (*dressed)(const std::string& html, const Look& look);
};
const Tools& tools();

}  // namespace fl::frame
