// view.h — la vue web d'un projet : la page que le programme sert à sa fenêtre à la place de la face-avant de son VI
// principal, et qui lit et règle ses variables. Elle est dessinée dans l'éditeur visuel (l'onglet « IHM »), ou écrite
// à la main.
//
// Le projet la choisit dans project.json : "ihm": {"kind": "web", "view": "principale"}. Sans cette clé, rien ne change :
// l'IHM du programme est la face-avant de son VI principal si elle se dit telle (panel.ihm.on), sinon il n'en a pas.
//
// Une vue est un dossier du projet, ihm/<nom>/ :
//   vue.ihm.json        son modèle : la fenêtre, ses éléments ou sa page, les variables locales liées
//   images/…, …         ses fichiers : des images, perso.css et perso.js, la page écrite à la main et les siens
//
// Une vue dessinée — le modèle a des éléments (« items ») et ne nomme pas de page :
//
//   {
//     "format": 2,
//     "window": {"title": "Banc de mesure", "w": 800, "h": 480, "fit": "scale"},
//     "items": [
//       {"id": "e1", "kind": "slider", "var": "v1", "x": 40, "y": 60, "w": 240, "min": 0, "max": 10, "unit": "V"},
//       {"id": "e2", "kind": "chart", "var": "v2", "x": 320, "y": 40, "w": 420, "h": 260},
//       {"id": "e3", "kind": "label", "x": 40, "y": 20, "text": "Banc de mesure"}
//     ]
//   }
//
// Un élément montre une variable du VI principal (« var » : son identifiant, ou son nom) sous une forme (« kind »), celles
// des éléments d'une face-avant (web/js/elements.js) ; ou c'est un décor : un texte (« label »), un cadre (« frame »), une
// image du dossier (« image », « src ») ou un bloc de HTML (« html »). Plusieurs éléments peuvent montrer la même variable.
// Le programme dessine ces éléments lui-même (web/vue.html, web/js/vue.js) : aucun HTML n'est écrit dans le dossier. S'ils
// s'y trouvent, perso.css et perso.js sont chargés après le dessin : la feuille de style et le script de l'utilisateur.
//
// Une vue à plusieurs écrans — la fenêtre en montre un à la fois, le premier au départ. Le modèle les nomme (« screens »,
// dans l'ordre), et passe au format 3 ; ses éléments restent dans une seule liste, et chacun dit son écran (« screen ») :
//
//   {
//     "format": 3,
//     "window": {"title": "Banc de mesure", "w": 800, "h": 480, "screen": "ecran"},
//     "screens": [{"id": "accueil", "title": "Accueil"}, {"id": "mesures", "title": "Mesures"}],
//     "items": [
//       {"id": "barre", "kind": "nav", "x": 20, "y": 10},
//       {"id": "vers", "kind": "goto", "screen": "accueil", "x": 40, "y": 80, "to": "mesures", "text": "Voir les mesures"},
//       {"id": "courbe", "kind": "chart", "screen": "mesures", "var": "v2", "x": 40, "y": 60, "w": 420, "h": 260}
//     ]
//   }
//
// Un élément sans « screen » est sur tous les écrans : un titre, une barre d'écrans. Un élément caché garde sa valeur et
// continue de la recevoir (un graphe déroulant garde ses points) : seul ce qu'on voit change. On passe d'un écran à
// l'autre par une barre d'écrans (« nav » : un onglet par écran ; « dir » : « v », en colonne) ou par un bouton d'écran
// (« goto » ; « to » : le nom d'un écran, « +1 » le suivant, « -1 » le précédent ; « text » : ce qu'il porte). Et une
// variable peut dire l'écran montré (« window.screen », par son nom ou son identifiant) : un nombre, le rang de l'écran à
// partir de 0, ou un texte, son nom. Une commande : la fenêtre la règle quand on y change d'écran, et le diagramme peut
// l'écrire ; un indicateur : seul le diagramme change l'écran, et la barre ne se clique pas. Une valeur qui ne désigne
// aucun écran — un rang hors de la liste, un nom inconnu — laisse la fenêtre sur l'écran qu'elle montre.
//
// Deux décors contiennent d'autres éléments, et font passer le modèle au format 5 : le panneau (« panel » ; « text » : son
// titre) et les onglets (« tabs »), qui montrent un de leurs contenus à la fois :
//
//   {"id": "reglages", "kind": "panel", "x": 20, "y": 60, "w": 260, "h": 200, "text": "Réglages"},
//   {"id": "gain", "kind": "field", "var": "v1", "in": "reglages", "x": 12, "y": 12},
//   {"id": "vues", "kind": "tabs", "x": 300, "y": 60, "w": 420, "h": 300, "side": "top", "var": "onglet",
//    "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "courbes", "title": "Courbes"}]},
//   {"id": "courbe", "kind": "chart", "var": "v2", "in": "vues", "page": "courbes", "x": 10, "y": 10, "w": 390, "h": 240}
//
// Un élément dit ce qui le contient (« in », le nom d'un panneau ou d'onglets) et, dans des onglets, l'onglet où il est
// (« page » ; sans rien dire, le premier). Sa place se compte alors depuis le coin de l'intérieur de son conteneur, qui le
// coupe à son bord ; il est sur son écran, se grise et se cache avec lui, et se dessine avec lui, à son rang. Un
// conteneur peut en contenir un autre, huit au plus l'un dans l'autre. La barre d'onglets est en haut, en bas, sur un
// côté, ou cachée (« side » : « top », « bottom », « left », « right », « none »). Une variable peut dire l'onglet montré
// (« var »), comme pour l'écran : un nombre, le rang de l'onglet à partir de 0, ou un texte, son nom ; une commande, la
// fenêtre la règle quand on change d'onglet ; un indicateur, seul le diagramme en change.
//
// Un troisième, la barre de menus (« menu »), fait passer le modèle au format 6 ; chaque menu déroule ses articles :
//
//   {"id": "barre", "kind": "menu", "var": "commande", "x": 0, "y": 0, "w": 800, "h": 30, "menus": [
//     {"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…"}, {"sep": true},
//                                                     {"id": "quitter", "title": "Quitter"}]},
//     {"id": "aide", "title": "Aide", "to": "ecran-aide"}]}
//
// L'article choisi écrit son nom (« id ») dans la variable de la barre (« var »), une commande de texte. Un menu sans
// article en est un lui-même ; « dimmed » en grise un ; « to » le fait mener de plus à un écran, comme un bouton d'écran.
// « dock » dit le bord vers lequel la barre est tournée (« top » d'office, « bottom », « left », « right ») ; sa place est
// écrite comme celle de tout élément : c'est l'éditeur qui la colle à ce bord.
//
// Deux formes, le tableur (« table ») et l'arbre (« tree »), font passer le modèle au format 8 :
//
//   {"id": "voies", "kind": "table", "var": "mesures", "x": 20, "y": 60, "w": 420, "h": 220,
//    "cols": [{"id": "f1", "title": "Voie", "w": 90}, {"id": "f3", "hidden": true}]},
//   {"id": "plan", "kind": "tree", "var": "choix", "x": 460, "y": 60, "w": 220, "h": 220, "nodes": [
//     {"id": "moteur", "title": "Moteur", "open": true, "items": [{"id": "vitesse", "title": "Vitesse"}]},
//     {"id": "journal", "title": "Journal", "dimmed": true}]}
//
// Un tableur montre un tableau à une ou deux dimensions, une matrice ou un dictionnaire, une valeur par case ; « cols »
// règle ses colonnes, dans l'ordre où il les montre (columnsOf, web/js/table.js). Un arbre montre un texte, le nom de la
// branche choisie : ses branches sont dessinées (« nodes », chacune avec les siennes), ou données en marche par un tableau
// de textes, un chemin par branche (« more » : ["branches"] ; « sep » : ce qui les sépare, « / » d'office).
//
// Une fenêtre de plus (« popup ») fait passer le modèle au format 12. Elle contient des éléments comme un panneau (« in »),
// et le programme l'ouvre et la ferme, comme un panel de LabWindows/CVI :
//
//   {"id": "Reglages", "kind": "popup", "parent": "!main", "x": 0, "y": 560, "w": 320, "h": 200, "text": "Réglages", "modal": true},
//   {"id": "gain", "kind": "field", "var": "v1", "in": "Reglages", "x": 12, "y": 12},
//   {"id": "Valider", "kind": "goto", "in": "Reglages", "x": 12, "y": 150, "to": "!close", "text": "Fermer"},
//   {"id": "Regler", "kind": "goto", "x": 20, "y": 20, "to": "#Reglages", "text": "Régler…"},
//   {"id": "Journal", "kind": "popup", "x": 360, "y": 560, "w": 480, "h": 300, "text": "Journal", "shown": true, "at": [900, 80]}
//
// « parent » dit celle dont elle dépend : une autre fenêtre, par son nom, ou « !main », la principale. Elle s'affiche alors
// dans elle, s'y déplace par son titre, et se ferme avec elle ; sans parent, c'est une vraie fenêtre, à part. « w » et « h »
// sont la taille de son intérieur ; « at », sa place à l'ouverture, dans son parent ou à l'écran (absente : au centre) ;
// « x » et « y », sa place sur la planche de l'éditeur, que le programme ne reçoit pas (programItem). « shown » : ouverte au
// départ ; « modal » : les autres ne répondent plus tant qu'elle est ouverte ; « closable », « movable », « resizable » :
// false, sans croix, fixe, à taille fixe ; « top » : toujours devant. Un bouton d'écran, un article de menu l'ouvre
// (« to » : « # » et son nom) ou referme celle où il est (« !close ») ; le diagramme, par le nœud « Méthode ».
//
// Les mesures de l'intérieur d'un conteneur, d'une barre de menus, d'un tableur et d'un arbre sont dans
// docs/architecture.md (§ 4). La page d'un navigateur et une fenêtre de bureau les suivent.
//
// La fenêtre d'une vue dessinée est celle d'un navigateur (Edge ou Chrome, sans barre d'adresse), ou une fenêtre de
// bureau (« window.kind » : « desktop ») : le programme la crée et la dessine alors lui-même, avec SDL3 et Dear ImGui,
// sans navigateur ni serveur local. Le modèle, les éléments et les liaisons sont les mêmes ; seul change ce que le
// programme emporte (vue.json et les images, au lieu de la page et de ses modules) et ce qui le dessine
// (resources/desktop_transport.cpp). Ce qui ne vit que dans un navigateur n'y est pas : perso.css, perso.js, un bloc de
// HTML. Elle a ses réglages à elle, que la fenêtre d'un navigateur ne sait pas tenir :
//
//   "window": {"title": "Banc de mesure", "w": 800, "h": 480, "kind": "desktop",
//              "closable": false,     la croix ne ferme pas la fenêtre (ni Alt+F4) : le programme finit par son diagramme
//              "resizable": false,    sa taille est fixe : ni bordure à tirer, ni bouton pour l'agrandir
//              "movable": false,      elle reste où elle s'ouvre
//              "top": true}           elle reste au-dessus des autres fenêtres
//
// Son icône est le fichier favicon.ico du dossier de la vue, comme pour la page d'un navigateur.
//
// Une vue écrite à la main — le modèle nomme sa page (« page ») ; ses éléments, s'il en a, ne sont pas dessinés :
//
//   {
//     "format": 1,
//     "window": {"title": "Banc de mesure", "w": 800, "h": 480, "end": "close", "stop": "arrêter"},
//     "page": "index.html",
//     "vars": [{"var": "évolution", "role": "indicator"}]
//   }
//
// Les liaisons sont celles d'une face-avant (faceBindings, codegen.h) : une entrée du VI principal, une entrée et sortie,
// est une commande, que la page règle ; une sortie, un indicateur, qu'elle lit. Une variable locale ne se lie que si un
// élément la montre (son « role » : « control », sinon un indicateur) ou si « vars » la nomme, par son identifiant ou par
// son nom, avec son rôle. Le diagramme les lit et les écrit comme toujours.
//
// Une variable globale du projet se lie comme une variable locale : un élément la montre, ou « vars » la nomme, avec son
// rôle. Une constante est toujours un indicateur. Tous les VI du programme la lisent et l'écrivent alors à travers la
// vue (LiveGlobals, codegen.h) : un sous-VI y montre une valeur, ou y lit un réglage, sans passer par le VI principal.
//
// Le programme emporte les fichiers du dossier (fl_ihm_page.cpp), avec ceux que l'outil y ajoute : filaire.js, par lequel
// la page lit, règle et écoute les variables (web/js/filaire.js) ; vue.json, ce que l'outil sait de la vue à la
// compilation — la fenêtre, chaque variable liée avec son rôle, son type et la forme de ses valeurs, et pour une vue
// dessinée ses éléments et les types du projet ; et, pour une vue dessinée, la page qui la dessine et ses modules, sous
// « filaire/ ».
//
// Une page écrite à la main peut garder les éléments de l'outil — c'est ce qu'écrit « Reprendre la page à la main », dans
// l'éditeur : chaque élément y est une balise à sa place, qui porte ses réglages (« data-filaire », ceux du modèle), et
// filaire/js/vue.js l'habille comme il dessine une vue. Le programme emporte alors aussi ces modules : il suffit qu'une
// page du dossier (un fichier .html ou .htm) nomme « filaire/js/vue.js ».
#pragma once

#include <map>
#include <string>
#include <vector>

#include "analysis.h"
#include "codegen.h"
#include "model.h"

namespace fl {

extern const char* const kIhmDir;         // "ihm" : les vues du projet, un dossier chacune
extern const char* const kViewFile;       // "vue.ihm.json" : le modèle d'une vue
extern const char* const kViewName;       // "principale" : la vue d'un projet qui choisit une vue web sans la nommer
extern const int kViewFormat;             // le plus récent format de vue.ihm.json que cette version lit : 17 (un réglage qui suit une valeur)
extern const std::uintmax_t kViewBytes;   // ce que pèsent au plus les fichiers d'une vue : le programme les emporte

// Un nom de vue : celui d'un dossier, que tous les systèmes acceptent ; des lettres sans accent, des chiffres, « - » et
// « _ », quarante caractères au plus.
bool isViewName(const std::string& name);

// Lit la vue « name » du projet de ce dossier : son modèle, et la liste de ses fichiers. Ce qui empêche de s'en servir
// est dans View::problems ; ce que la lecture a écarté, dans View::remarks. model : le modèle à lire à la place de celui
// du dossier — celui que l'éditeur visuel n'a pas encore enregistré. code : c'est celle d'un projet textuel (codeui.h).
View loadView(const fs::path& projectDir, const std::string& name, const Json* model = nullptr, bool code = false);
// Les clés sous lesquelles la fenêtre d'un projet textuel nomme ses fonctions : « onClose », puis les gestes qu'elle reçoit.
const std::vector<std::string>& windowCallbacks();

// Le modèle d'une vue tel que l'outil l'a lu, pour l'éditeur visuel : { format, window, page, screens, items, vars }.
Json viewModel(const View& view);
// Le texte de vue.ihm.json pour ce modèle : ce que l'outil en connaît, un élément par ligne, au plus petit format qui le
// décrit (16 si ses éléments portent eux-mêmes leur valeur, dans un projet textuel, 12 s'il a une fenêtre de plus, 11 s'il a un afficheur 7 segments, une horloge ou l'image d'une variable, 10 si l'un
// de ses éléments a un VI de rappel pour une case ou une branche, 9 si l'un d'eux en a un pour un geste, 8 s'il a un tableur
// ou un arbre, 7 si l'un de ses éléments a un VI de rappel pour sa valeur, 6 s'il a une barre de menus, 5 s'il a un panneau
// ou des onglets, 4 s'il se sert d'une forme arrivée avec lui, 3 s'il a des écrans ou de quoi en changer, 2 s'il a des
// éléments, 1 sinon).
std::string viewText(const View& view);

// Des éléments composés hors d'une vue (un élément personnel, ownelements.h), relus comme ceux d'une vue sans écran : items,
// tels qu'une vue les écrirait ; format, celui qu'elle prendrait ; remarks, ce que la lecture a écarté ; problems, ce qui
// empêche de s'en servir. said : qui ils sont, en tête de ces textes.
struct Drawing {
    Json items;
    int format = 0;
    std::vector<std::string> remarks;
    std::vector<std::string> problems;
};
Drawing readDrawing(const Json& items, const std::string& said);

// Les sortes d'éléments d'une vue dessinée : les formes d'un élément lié, les décors. Et leur nom, avec son article :
// « une glissière ». Elles sont dites dans la table des éléments, resources/ihm.elements.json.
bool isViewForm(const std::string& kind);
bool isViewDecor(const std::string& kind);
// L'ID d'un élément, celui que l'utilisateur voit et règle — le nom d'un élément d'une vue, le « name » d'un décor de
// face-avant — : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ » ; quarante au plus. Dans une vue
// c'est aussi son identifiant dans la page (« #e3 »), que la feuille de style et le script de l'utilisateur nomment : il ne
// commence pas par « filaire », le nom de ce que la page du programme pose elle-même.
bool isItemName(const std::string& id);
std::string viewKindName(const std::string& kind);
// Les formes qui conviennent à une variable de ce type, selon son rôle, celle d'office en premier : celles de la table des
// éléments (« fits »), puis les graphes que ses valeurs permettent. L'éditeur a les mêmes (stylesFor, web/js/elements.js ;
// plotStyles, web/js/plot.js) : tests/test_vue_dessinee.py et tests/test_elements.py les tiennent d'accord.
std::vector<std::string> viewForms(Type type, bool control, const ProjectAnalysis& analysis);
// Le texte de la table des éléments, tel qu'il est écrit : l'éditeur le demande (/api/elements). Vide s'il manque.
std::string elementTableText();
// Cette table, lue ; et la ligne d'une sorte d'élément, sa forme ou son décor, ou rien.
const Json& ihmTable();
const Json& ihmKindLine(const std::string& kind);

// Les liaisons de la vue du projet avec son VI principal, et avec les variables globales du projet.
struct ViewLinks {
    std::map<std::string, bool> bound;   // les variables du VI principal liées, par identifiant ; vrai : une commande
    LiveGlobals globals;                 // les variables globales liées, de même
    std::string stop;                    // la commande booléenne que la fermeture de la fenêtre met à vrai ; vide : aucune
    std::string screen;                  // la variable qui dit l'écran montré (un nombre, ou un texte) ; vide : aucune
    // Une vue dessinée : pour chaque élément lié (son identifiant), l'identifiant de la variable qu'il montre ; et, pour un
    // graphe, ceux des autres indicateurs qu'il trace avec elle (« more »).
    std::map<std::string, std::string> shown;
    std::map<std::string, std::vector<std::string>> more;
    // Pour des onglets (« tabs », leur identifiant) : la variable qui dit l'onglet montré, s'ils en lient une.
    std::map<std::string, std::string> paged;
    // Pour une barre de menus (« menu ») : la commande de texte qui reçoit le nom de l'article choisi, si elle en lie une.
    std::map<std::string, std::string> picked;
    // Pour un élément dont un réglage suit une valeur : ses règles (ihmrules.h), chacune avec l'identifiant de sa variable.
    std::map<std::string, Json> rules;
    std::vector<std::string> errors;     // ce qui empêche de construire le programme
    std::vector<std::string> warnings;
};
ViewLinks viewLinks(const Project& project, const ProjectAnalysis& analysis);

// Ce que l'analyse dit de la vue : ses erreurs et ses avertissements, parmi les diagnostics du projet. Et ce qu'elle dit
// des nœuds « Propriétés » du projet (checkIhmProps, plus bas) et de ses VI de rappel (checkIhmCallbacks), que le projet
// ait une vue ou non.
void checkView(const Project& project, ProjectAnalysis& result);

// --- Les propriétés des éléments de l'IHM (format 47 des VI) -----------------------------------------------------------
//
// Un nœud « Propriétés » (kNodeIhmProp, model.h) lit et écrit, pendant que le programme tourne, les réglages de la fiche
// d'un élément. Ces réglages sont ceux de la table des éléments (resources/ihm.elements.json) : les réglages communs
// (« common » : sa place, sa taille) et ceux de sa forme, ou de son décor (« keys »). Un réglage de plus dans la table est
// une propriété de plus, sans rien écrire ici.

// Un réglage de la table, tel qu'un diagramme le lit et l'écrit. Son type sur un fil : un entier (« int » : I32), un
// nombre (« number » : F64), un booléen, ou un texte (« string », « text », « choice », « color »). Une liste (les zones
// de couleur) et des variables (« Tracer aussi ») ne se lisent pas depuis un diagramme : ihmKey les refuse.
//
// Le réglage absent d'une fiche — « automatique », « celui d'office » — se lit et s'écrit lui aussi : −1 pour un entier,
// « pas un nombre » pour un nombre, le texte vide. Ce qu'un diagramme écrit est ramené à ce que le réglage admet, et le
// reste devient le réglage absent : un entier hors de ses bornes y est ramené, un nombre infini, un choix que la table
// n'a pas, une couleur qui n'en est pas une sont absents. Ce que le diagramme relit est ainsi ce que la fenêtre montre.
struct IhmKey {
    std::string id;                 // « max »
    std::string name;               // « Maximum »
    Type type = Type::Unknown;
    bool writable = true;           // faux (« live » : false) : fixé quand la fenêtre se dessine ; il se lit, sans s'écrire
    bool bounded = false;           // un entier : ses bornes (« min », « max »), où une valeur écrite est ramenée
    int low = 0;
    int high = 0;
    bool floored = false;           // un nombre qui doit dépasser un plancher (« above ») : sinon, c'est le réglage absent
    double floor = 0;
    bool choice = false;            // un choix : l'une de ses valeurs (« values »), sinon c'est le réglage absent
    bool color = false;             // une couleur : l'un des noms de la table (« values »), ou « #c00 », « #c00000 »
    std::vector<Json> values;       // un choix : ses valeurs ; une couleur : les noms de la table
};
// Le réglage « id » de la table ; faux s'il n'y est pas, ou ne se lit pas depuis un diagramme.
bool ihmKey(const std::string& id, IhmKey& out);

// Un élément d'une IHM, pour ce nœud : sa sorte dans la table — sa forme, ou son décor — et ses réglages tels qu'ils
// sont écrits (l'élément d'une face-avant, PanelItem::data ; celui d'une vue, ViewItem::data). Le décor d'une face-avant a
// sa sorte de la table — « frame », « panel », « tabs » — ; un texte est ici un « label ».
struct IhmElement {
    std::string kind;
    Json data;
    bool control = false;           // lié à une commande : l'utilisateur le règle, et il prend le clavier
    // Pour le nœud « Méthode » (plus bas) : le type de sa variable ; les variables qu'il montre, la sienne puis celles qu'un
    // graphe déroulant trace avec elle — aucune d'un décor ; d'un panneau, d'onglets, les commandes que montrent les éléments
    // qu'ils tiennent, à toute profondeur.
    Type type = Type::Unknown;
    std::vector<std::string> shown;
    std::vector<std::string> holds;
    // Une fenêtre (format 56) que l'utilisateur ferme : par sa croix, ou par un bouton, un article de menu posés dans elle.
    bool closes = false;
    // Un cadre web qui montre sa page (après la 0.62) : ce qu'on y fait est à elle. Celui d'une fenêtre de bureau n'a qu'une carte.
    bool page = false;
};
// La sorte du décor d'une face-avant dans la table : « kind » le dit, et un texte (« text ») y est un « label », dont il a
// les réglages.
std::string faceDecorKind(const PanelItem& item);
// Les réglages d'une sorte d'élément qu'un diagramme sait lire, dans l'ordre de la table : les communs, puis les siens.
std::vector<std::string> ihmKeys(const std::string& kind);
// La sorte a-t-elle ce réglage ?
bool ihmHas(const std::string& kind, const std::string& key);
// La valeur d'un réglage tel que l'élément est dessiné : celle de sa fiche ; sinon celle d'office de sa forme
// (« defaults »), puis celle du réglage (« default ») ; sinon rien (nul) : le réglage absent.
Json ihmDesigned(const IhmElement& element, const IhmKey& key);

// Ce qu'une IHM montre, pour ce nœud : les éléments qui montrent chaque variable — un seul sur une face-avant, autant
// qu'on en a posé sur une vue dessinée —, et ceux qu'on désigne par leur nom.
struct IhmShown {
    std::map<std::string, std::vector<IhmElement>> vars;      // les variables du VI d'où part le programme, par identifiant
    std::map<std::string, std::vector<IhmElement>> globals;   // les variables globales du projet, de même
    std::map<std::string, IhmElement> elements;               // les éléments d'une vue dessinée, par leur nom
    std::map<std::string, IhmElement> decors;                 // les décors d'une face-avant, par leur identifiant
    std::vector<std::string> commands;                        // les commandes qu'on y règle, par identifiant
    // Les variables qui changent dans la fenêtre sans qu'un élément les montre, par leur nom : celles d'une page écrite à la
    // main, qui n'a pas d'élément ; celle qui reçoit l'écran montré, un onglet, l'article d'un menu. « source » les nomme.
    std::vector<std::string> bare;
};
// Le nom sous lequel on dit le décor « id » de la face-avant d'un VI — sur le nœud qui le vise, dans les messages, dans
// le nom de ses propriétés : son ID (PanelItem::name). Son texte ne le nomme pas : c'est ce que le nœud change.
std::string faceDecorSaid(const Vi& vi, const std::string& id);
// Ce que montre la face-avant d'un VI : celle du VI principal quand elle est l'IHM du programme, celle d'un VI exécuté
// seul. Un élément retiré de la face-avant (« hidden ») n'y est pas.
IhmShown faceShown(const Project& project, const ProjectAnalysis& analysis, const std::string& viName);
// Ce que montre la vue web du projet, si elle est dessinée. links : ses liaisons (viewLinks).
IhmShown viewShown(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links);
// Cette IHM fait-elle choisir un fichier ou un dossier sur le disque (après la 0.62) : par un explorateur, par un champ de texte
// au bout duquel un petit dossier ouvre la boîte « Ouvrir » ? Le programme emporte alors de quoi le lire
// (resources/disk_transport.h), et sa page de quoi le demander. root : le VI d'où il part ; view : c'est la vue du projet.
bool ihmPicksFiles(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const IhmShown& shown, bool view);
// Cette IHM a-t-elle un cadre web (après la 0.62) ? Le programme emporte alors de quoi donner la page qu'il montre
// (resources/frame_transport.h). view : c'est la vue du projet.
bool ihmShowsPages(const Project& project, const IhmShown& shown, bool view);
// Les fenêtres de plus d'une vue (« popup ») que rien n'y ouvre : elles ne le sont pas au départ, et ni un bouton, ni un article de
// menu, ni un bloc de HTML n'y mène. Aucune si son script en ouvre une : on ne sait pas laquelle.
std::vector<std::string> viewShutPopups(const View& view);
// Un élément — d'une vue, d'une face-avant — tel que le programme le reçoit. Celui d'une fenêtre de plus (« popup ») dit où
// elle s'ouvre (« at ») dans « x » et « y », ou ne les dit pas : elle s'ouvre au centre. Dans le modèle, « x » et « y » sont sa
// place sur la planche de l'éditeur, dont le programme n'a que faire. Celui qui vient d'un élément personnel (ownelements.h)
// n'y dit plus son modèle ; de ses règles (ihmrules.h), il a celles qui suivent une variable. Tout autre est rendu tel quel.
Json programItem(const Json& data);

// Ce qu'un ID reçu sur un fil désigne dans une IHM (format 54 des VI) : un élément de la vue par son ID, un décor de la
// face-avant par le sien ; puis, par son nom, une variable que l'IHM montre — tous ses éléments à la fois. C'est ce que
// rendent « source » dans un cadre d'une structure d'événements, et l'entrée « source » d'un VI de rappel. Le premier qui
// porte un nom le garde : un élément passe devant une variable.
struct IhmName {
    std::string name;                          // ce qui arrive sur le fil
    std::string slot;                          // la cible, pour le runtime : « #Cadran1 », « v2 »
    std::string of;                            // telle qu'on la dit : « de l'élément « Cadran1 » », « de « consigne » »
    std::vector<const IhmElement*> elements;   // ceux de « shown », jamais vide
};
// root : le VI d'où part le programme, dont la face-avant ou la vue montre les variables.
std::vector<IhmName> ihmNames(const Project& project, const std::string& root, const IhmShown& shown);

// Ce que l'analyse dit des nœuds « Propriétés » et « Méthode » du projet, une fois les VI analysés : des avertissements — la
// cible qu'aucune IHM ne montre, le réglage ou la méthode qu'aucun de ses éléments n'a —, et, pour l'éditeur, les sortes des
// éléments qui montrent chaque cible possible (ViAnalysis::ihmVars…, ProjectAnalysis::ihmGlobals…). links : les liaisons
// de la vue du projet, s'il en a une qui se lit.
void checkIhmProps(const Project& project, ProjectAnalysis& result, const ViewLinks* links);

// --- Ce que le diagramme fait faire à un élément (format 52 des VI) -----------------------------------------------------
//
// Un nœud « Méthode » (kNodeIhmCall, model.h) fait faire quelque chose à un élément de l'IHM, ou à sa fenêtre : lui donner le
// clavier, effacer un graphe, fermer la fenêtre. Les méthodes sont celles de la table des éléments (« methods »), qui dit à
// qui chacune s'adresse et ses entrées, les broches du nœud ; ce que chacune fait est écrit dans le runtime (fl_panel.h, « Les
// méthodes de l'IHM ») et dans le générateur, qui l'appelle (emitIhmCall).
struct IhmMethod {
    struct Input {
        std::string id;             // « line »
        std::string name;           // « ligne »
        Type type = Type::Unknown;
        Json init;                  // ce que vaut la broche que rien ne câble
    };
    std::string id;                 // « scroll »
    std::string name;               // « Montrer une ligne »
    // À qui : « keyboard », ce qui prend le clavier ; « value », ce qui montre une variable, et ce qui contient des commandes ;
    // « window », la fenêtre ; ou l'une des formes de la table.
    std::vector<std::string> of;
    std::vector<Input> inputs;
};
// La méthode « id » de la table ; faux si elle n'y est pas.
bool ihmMethod(const std::string& id, IhmMethod& out);
// Toutes, dans l'ordre de la table.
std::vector<std::string> ihmMethods();
// Cette méthode s'adresse-t-elle à la fenêtre du programme ; à cet élément ? « Remettre à la valeur initiale » s'adresse à
// l'une et aux autres.
bool ihmForWindow(const IhmMethod& method);
bool ihmDoes(const IhmElement& element, const IhmMethod& method);
// Les éléments que vise un nœud « Propriétés » ou « Méthode », parmi ceux que montre l'IHM du programme. root : son VI est
// celui d'où part le programme, le seul dont les variables et les décors s'y voient. Aucun si l'élément arrive sur un fil
// (format 54) : c'est l'ID reçu qui le dit, à l'exécution (ihmNames).
std::vector<const IhmElement*> ihmTargets(const Node& n, const IhmShown& shown, bool root);
// Les variables qu'un nœud « Méthode » remet à leur valeur initiale ou dont il efface la trace, chacune une fois : celle de
// l'élément visé ; celles qu'un graphe trace ; les commandes d'un panneau, d'onglets, de la fenêtre. Une autre méthode n'en a
// aucune. Pour un nœud dont l'élément arrive sur un fil (format 54), celles de tous les éléments qu'il pourrait viser.
std::vector<std::string> ihmTouched(const Node& n, const IhmShown& shown, bool root);
// De même pour la méthode « method », « clear » ou « reset », et ces éléments.
std::vector<std::string> ihmTouched(const std::string& method, const std::vector<const IhmElement*>& elements);

// --- Ce que l'utilisateur fait d'un élément (formats 51 et 53 des VI, formats 9 et 10 des vues) --------------------------
//
// Un clic, une touche, la case d'un tableur qu'on change ou qu'on choisit, la branche d'un arbre qu'on ouvre ou qu'on referme
// (IhmGesture, model.h) : un cadre d'une structure d'événements l'attend, ou l'élément nomme pour lui un VI de rappel (plus
// bas). Entre le programme et sa fenêtre, un élément se nomme par la variable qu'il montre (« v1 », « g1 »), ou par
// lui-même : « # » suivi de l'ID d'un élément d'une vue (« #Texte1 »), de l'identifiant d'un décor d'une face-avant
// (« #d1 ») ; la fenêtre, par rien (resources/panel_events.h, Wish::id).
std::string gestureTarget(const std::string& item);
// Ce que l'analyse dit des gestes qu'attendent les cadres des structures d'événements du projet, une fois les VI analysés :
// un élément qu'aucune IHM ne montre, qui ne prend jamais le clavier, ou qui n'est ni un tableur, ni un arbre. Ce qui met une
// structure en erreur — un élément qui n'existe plus — est dit par l'analyse de son VI (checkEvents, analysis.cpp).
void checkIhmGestures(const Project& project, ProjectAnalysis& result, const ViewLinks* links);

// --- Les VI de rappel de l'IHM (formats 50, 51 et 53 des VI, formats 7, 9 et 10 des vues) -------------------------------
//
// Un élément lié à une commande peut nommer un VI du projet (« on », kPanelOn) : le programme l'appelle quand
// l'utilisateur règle la commande, pendant que le diagramme exécute l'IHM (« Exécuter l'IHM », « Traiter les
// événements » : flrt::run_ui, flrt::process_ui, resources/fl_events.h). C'est la fonction de rappel d'un contrôle de
// LabWindows/CVI. Des onglets et une barre de menus en nomment un de même, par la variable qui dit l'onglet montré ou
// qui reçoit l'article choisi. Un même VI sert autant de commandes qu'on veut ; une commande que plusieurs éléments
// règlent appelle le VI de chacun, dans leur ordre, une fois par geste. Un élément, quel qu'il soit, en nomme aussi un pour
// chaque geste qu'on y fait (« onClick », « onKey », « onCell »…, IhmGesture) : celui-là n'est que pour lui.
//
// Le VI reçoit l'événement par celles de ses entrées qui portent un nom convenu (callbackInput), sans égard aux
// majuscules : « source » (ou « source de l'événement »), le nom de la commande, l'ID de l'élément ; « valeur » et
// « avant » (ou « valeur d'avant »), sa valeur et celle d'avant le geste — pour un clic, une touche, celle que montre
// l'élément, les deux fois — ; « instant » (ou « instant (ms) »), l'instant du geste, sur le compteur de « Compteur (ms) » ;
// « x », « y », l'endroit d'un clic ; « touche », celle qu'on a frappée ; « ligne », « colonne », la case d'un tableur ;
// « nom », celui de sa colonne (ou « nom de la colonne »), ou d'une branche d'un arbre (ou « branche ») ; « événement », ce qui
// est arrivé, en un mot — les noms des bornes d'un cadre de la structure d'événements. Ses autres entrées, et celles que cet
// événement-là n'a pas à dire, prennent leur valeur initiale, et ses sorties ne vont nulle part : il agit par les variables
// globales du projet, que l'IHM montre, et par les nœuds « Propriétés ».
enum class CallbackInput { None, Source, Value, Before, Time, X, Y, Key, Row, Col, Name, What };
CallbackInput callbackInput(const std::string& name);
// Une entrée « valeur » ou « avant » de ce type reçoit-elle la valeur d'une commande de celui-là ? Le même type ; un
// type où elle se convertit comme sur un fil (convertible, blocks.h) ; ou un texte, qui reçoit toute valeur écrite
// comme par « Afficher » (flrt::text_of).
bool callbackTakes(Type command, Type input);

// Un événement apprend-il cela à son VI de rappel ? event : kEventValue, ou le mot d'un geste.
bool callbackGets(const std::string& event, CallbackInput input);

// Les VI de rappel d'une commande, ou d'un geste sur un élément, dans le programme.
struct IhmCallback {
    std::string event = kEventValue;   // la commande a été réglée ; ou un geste : « click »… (IhmGesture)
    std::string target;             // un geste : l'élément, comme la fenêtre le nomme (gestureTarget)
    std::string source;             //   et l'ID que l'événement en rend
    // La commande : une variable du VI d'où part le programme, ou une variable globale du projet. Un geste : celle que
    // montre l'élément ; vide s'il n'en montre pas, et le type est alors inconnu.
    std::string id;
    bool global = false;
    std::string name;
    Type type = Type::Unknown;
    std::vector<std::string> vis;   // ses VI de rappel, dans l'ordre de ses éléments, une fois chacun
};
// Ce que l'analyse en dit : la phrase, et l'élément de face-avant qu'elle nomme, sous sa clé (Diagnostic::element).
struct IhmRemark {
    std::string message;
    std::string element;
};
struct IhmCallbacks {
    std::vector<IhmCallback> rows;      // une ligne par commande, par geste sur un élément, dans l'ordre des éléments
    bool runs = false;                  // un VI du programme exécute l'IHM (« Exécuter l'IHM », « Traiter les événements »)
    std::vector<IhmRemark> errors;      // ce qui empêche de construire le programme
    std::vector<IhmRemark> warnings;
};
// Pourquoi cet élément n'aura jamais ce geste (le mot d'un IhmGesture) ; vide s'il le peut. Et : la page d'un cadre web le garde-t-elle
// pour elle ? Le programme n'en voit alors rien.
std::string ihmNever(const std::string& event, const IhmElement& element);
bool ihmKeptByPage(const std::string& event, const IhmElement& element);
// Les VI de rappel de l'IHM du programme qui part du VI « root » : ceux de la vue web du projet (links : ses liaisons,
// viewLinks ; root est alors le VI principal), sinon ceux de la face-avant de ce VI — l'IHM du programme, ou celle du
// VI exécuté seul.
IhmCallbacks ihmCallbacks(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const ViewLinks* links);
// Les blocs qui exécutent l'IHM (resources/core.blocks.json), et ce qu'en ont les VI du programme qui part de « root ».
extern const char* const kBlockIhmRun;       // "ihm.run"
extern const char* const kBlockIhmProcess;   // "ihm.process"
bool runsIhm(const Project& project, const ProjectAnalysis& analysis, const std::string& root);
// Ce que l'analyse dit des VI de rappel du projet, une fois les VI analysés : ceux de la face-avant de chaque VI, comme
// si le programme partait de lui, et ceux de la vue web. links : les liaisons de la vue, s'il en a une qui se lit.
void checkIhmCallbacks(const Project& project, ProjectAnalysis& result, const ViewLinks* links);

// La vue web du projet nomme-t-elle cette variable globale — par un élément, par ce qu'un graphe trace en plus, par
// « vars », par sa commande d'arrêt ? Par son identifiant ou par son nom, sans qu'une variable du VI principal les porte.
// Une globale que la vue nomme ne se retire pas du projet (Workspace::setGlobals).
bool viewNames(const Project& project, const Variable& global);

// Un fichier que le programme sert à sa fenêtre : le nom sous lequel la page le demande, son type, son contenu. alias :
// un second nom sous lequel il est servi tel quel — la page d'une vue écrite à la main qui ne s'appelle pas index.html
// est servie sous « index.html », et sous son propre nom.
struct ViewAsset {
    std::string name;
    std::string type;
    std::string data;
    std::string alias;
};
// Les textes du dossier d'une vue que l'éditeur n'a pas encore enregistrés : leur chemin dans le dossier, leur contenu.
using ViewTexts = std::map<std::string, std::string>;

// La page écrite à la main de cette vue garde-t-elle les éléments de l'outil ? Elle charge alors le module qui les
// dessine (« filaire/js/vue.js ») : c'est à ce nom, dans un fichier HTML de son dossier, qu'on la reconnaît. Le programme
// lui sert ce module et ce qu'il lui faut, et vue.json lui donne les types du projet ; une vue dessinée ne dit rien ici.
bool viewKeepsElements(const View& view);

// La vue demande-t-elle une fenêtre de bureau (« window.kind » : « desktop ») ? Le programme la crée et la dessine alors
// lui-même, d'après les éléments de la vue, sans navigateur ni serveur (resources/desktop_transport.cpp).
bool viewDesktop(const View& view);
// Sa fenêtre de bureau aura-t-elle une image à décoder — un élément « image » qu'elle sait lire, ou son icône ?
bool viewDesktopImages(const View& view);
// Ce qu'un programme à fenêtre de bureau emporte de sa vue : vue.json d'abord, puis les images que ses éléments nomment
// et qu'il sait lire (PNG, BMP, JPEG), et son icône (favicon.ico). Faux, et pourquoi, si l'un d'eux ne se lit plus.
bool viewDesktopAssets(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, std::vector<ViewAsset>& out, std::string& err);

// Ce que le programme sert à sa fenêtre, dans l'ordre : pour une vue dessinée, la page qui la dessine et ses modules ; les
// fichiers du dossier de la vue ; filaire.js ; vue.json. Une page écrite à la main qui nomme « filaire/js/vue.js » reçoit
// aussi ces modules. texts : des textes à servir à la place de ceux du disque (l'aperçu de l'éditeur) — chacun doit être
// dans View::files. Faux, et pourquoi, si une ressource de l'outil manque ou si un fichier de la vue ne se lit plus.
bool viewAssets(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, std::vector<ViewAsset>& out, std::string& err,
                const ViewTexts* texts = nullptr);

// fl_ihm_page.cpp pour un programme à vue web : ce que rend viewAssets, compilé dans le programme, qui le sert lui-même à
// sa fenêtre — ou, pour une fenêtre de bureau, ce que rend viewDesktopAssets, qu'il lit lui-même. Faux, et pourquoi, de même.
bool generateViewPage(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, GeneratedFile& out, std::string& err);

// vue.json : ce que la page sait de la vue — la fenêtre, et chaque variable liée (identifiant, nom, rôle, type, forme) ;
// pour une vue dessinée, ses éléments, la valeur initiale de ses variables et les types du projet. elements : la page est
// écrite à la main et garde les éléments de l'outil ; vue.json lui dit alors aussi la valeur initiale des variables, les
// types du projet, et lesquels de perso.css et perso.js sont dans le dossier.
std::string viewJson(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, bool elements = false);

// Les fichiers d'une vue neuve, pris dans les ressources de l'outil (resources/vue) : leur chemin dans le dossier de la
// vue, et leur contenu — son modèle, celui d'une vue dessinée encore vide. Faux si une ressource manque.
bool starterView(std::vector<std::pair<std::string, std::string>>& files, std::string& err);
// La page de départ d'une vue écrite à la main (resources/vue/index.html) : pour qui préfère l'écrire.
bool starterPage(std::string& html, std::string& err);

// Un fichier que l'éditeur ajoute au dossier d'une vue : une image. Son chemin dans le dossier, tel que la page le
// demandera : des lettres sans accent, des chiffres, « - », « _ » et « . », dans des sous-dossiers au besoin.
bool isViewFilePath(const std::string& path);
// Un tel fichier, à l'extension d'une image : celles que l'éditeur ajoute, et montre.
bool isViewImage(const std::string& path);
// Ce nom est-il l'un de ceux que le programme sert lui-même, à côté des fichiers de la vue : sa page, ses modules, vue.json ? Un
// cadre web ne les montre pas : ils ne vivent que dans la fenêtre.
bool viewKeepsName(const std::string& name);
// Le type MIME d'un fichier d'une vue, d'après son extension : celui sous lequel le programme le sert.
std::string viewFileType(const std::string& path);
// Un texte du dossier d'une vue, que l'éditeur ouvre et enregistre : sa feuille de style et son script (perso.css,
// perso.js), la page écrite à la main, ce qu'elle charge. Un chemin de fichier de la vue, à l'extension d'un texte.
bool isViewTextPath(const std::string& path);

}  // namespace fl
