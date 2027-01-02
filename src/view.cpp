#include "view.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "ihmrules.h"
#include "resources.h"

#include "../resources/frame_transport.h"   // ce que nomme la page d'un cadre web, le type d'un fichier : la règle du programme

namespace fl {

const char* const kIhmDir = "ihm";
const char* const kViewFile = "vue.ihm.json";
const char* const kViewName = "principale";
// 17 : une vue dont un élément a un réglage qui suit une valeur (« rules ») ;
// 16 : une vue d'un projet textuel (codeui.h) : un élément y dit lui-même le type de sa valeur, sa valeur de départ, ses choix ou
// ses courbes (« type », « default », « choices », « curves »), un article de menu et la fenêtre y nomment une fonction (« on »,
// « onClose »…) ; 15 : un cadre web (« web ») ; 14 : un trait, une forme (« line », « shape ») ; 13 : un explorateur de fichiers
// (« files ») ; 12 : une vue qui a une fenêtre de plus (« popup »), ou un bouton, un article de menu qui referme la
// sienne ; 11 : un afficheur 7 segments, une horloge, l'image d'une variable (« seven », « clock », « picture ») ; 10 : une vue dont un élément a un VI de rappel pour
// ce qu'on fait dans un tableur, dans un arbre (« onCell », « onOpen »…) ; 9 : une vue dont un élément en a un pour un geste
// (« onClick », « onKey »…) ; 8 : un tableur, un arbre (« table », « tree ») ; 7 : une vue dont un élément a un VI de rappel
// (« on ») ; 6 : une barre de menus (« menu ») ; 5 : un panneau, des onglets (« panel », « tabs ») ; 4 : une vue qui se sert
// d'une forme arrivée avec lui — un cadran, un bouton rotatif, un réservoir… (« since », dans la table des éléments) ; 3 :
// une vue qui a des écrans (« screens »), ou de quoi passer de l'un à l'autre (« nav », « goto ») ; 2 : une vue dessinée, qui
// a des éléments (« items ») ; 1 : une page écrite à la main.
const int kViewFormat = 17;
const int kViewCallbacks = 7;   // le format où arrive le VI de rappel d'un élément
const int kViewGestures = 9;    // celui où arrive le VI de rappel d'un geste sur un élément
const int kViewInside = 10;     // … d'un geste dans un tableur, dans un arbre
const int kViewPopups = 12;     // celui où arrivent les fenêtres de plus
const int kViewCode = 16;       // celui où un élément porte lui-même sa valeur : la vue d'un projet textuel
const int kViewRules = 17;      // celui où arrivent les réglages qui suivent une valeur

// La table des éléments d'une IHM : les formes d'un élément lié, les décors, leurs réglages.
const char* const kElementTable = "resources/ihm.elements.json";
// Huit mégaoctets : un tableau d'octets se compile en une seconde et demie par mégaoctet (g++ 13, mesuré le 26 décembre
// 2026), et le programme les garde en mémoire.
const std::uintmax_t kViewBytes = 8u * 1024u * 1024u;

namespace {

const std::size_t kMaxViewFiles = 2000;   // au-delà, ce n'est plus le dossier d'une vue
const std::size_t kMaxViewTitle = 200;    // les octets du titre de la fenêtre, comme pour une face-avant (model.cpp)
const int kMinViewSide = 80;              // les côtés de la fenêtre, en pixels : les bornes de la zone d'une face-avant
const int kMaxViewSide = 10000;
const int kViewWidth = 640;               // la fenêtre d'une vue qui n'en dit rien
const int kViewHeight = 480;
const std::size_t kMaxViewVars = 500;
const std::size_t kMaxViewItems = 2000;   // les éléments d'une vue dessinée
const std::size_t kMaxViewScreens = 100;  // ses écrans
const std::size_t kMaxViewPages = 100;    // les onglets d'un élément « tabs »
const int kMaxHoldDepth = 8;              // les conteneurs autour d'un élément, l'un dans l'autre (HOLD_DEPTH, web/js/viewsheet.js)
const std::size_t kMaxMenuLines = 200;    // les menus d'une barre de menus, leurs articles et leurs séparateurs (MENU_LINES, web/js/sheet.js)
const std::size_t kMaxTreeLines = 500;    // les branches dessinées d'un arbre (TREE_LINES, web/js/tree.js)
const int kMaxTreeDepth = 8;              // ses étages (TREE_DEPTH)
const std::size_t kMaxViewHtml = 65536;   // les octets d'un bloc de HTML
const int kMaxViewPlace = 100000;         // la place d'un élément, en pixels
const int kMinItemSide = 10;              // ses côtés, quand il les dit
const int kMaxItemSide = 10000;

// Les fichiers que le programme sert lui-même sous ces noms, et les adresses de son serveur (panel_transport.h) : un
// fichier du dossier ne peut pas les porter.
const char* const kReserved[] = {"filaire.js", "vue.json", "state", "set", "hello", "bye", "answer", "picture", "files", "places", "browse", "frame"};
// Le dossier où le programme sert la page qui dessine une vue, sa feuille de style et ses modules.
const char* const kDrawnDir = "filaire/";

// La page d'une vue dessinée : ce que le programme sert, la ressource de l'outil, son type. Ce sont les fichiers de
// l'éditeur qui dessinent une vue et ses éléments ; js/vue.js les fait vivre, par filaire.js.
const char* const kDrawnPage[][3] = {
    {"index.html", "web/vue.html", "text/html; charset=utf-8"},
    {"filaire/style.css", "web/style.css", "text/css; charset=utf-8"},
    {"filaire/vue.css", "web/vue.css", "text/css; charset=utf-8"},
    {"filaire/js/vue.js", "web/js/vue.js", "text/javascript; charset=utf-8"},
    {"filaire/js/viewsheet.js", "web/js/viewsheet.js", "text/javascript; charset=utf-8"},
    {"filaire/js/sheet.js", "web/js/sheet.js", "text/javascript; charset=utf-8"},
    {"filaire/js/gestures.js", "web/js/gestures.js", "text/javascript; charset=utf-8"},
    {"filaire/js/windows.js", "web/js/windows.js", "text/javascript; charset=utf-8"},
    {"filaire/js/dialogbox.js", "web/js/dialogbox.js", "text/javascript; charset=utf-8"},
    {"filaire/js/elements.js", "web/js/elements.js", "text/javascript; charset=utf-8"},
    {"filaire/js/table.js", "web/js/table.js", "text/javascript; charset=utf-8"},
    {"filaire/js/tree.js", "web/js/tree.js", "text/javascript; charset=utf-8"},
    {"filaire/js/graph.js", "web/js/graph.js", "text/javascript; charset=utf-8"},
    {"filaire/js/plot.js", "web/js/plot.js", "text/javascript; charset=utf-8"},
    {"filaire/js/scale.js", "web/js/scale.js", "text/javascript; charset=utf-8"},
    {"filaire/js/shapes.js", "web/js/shapes.js", "text/javascript; charset=utf-8"},
    {"filaire/js/types.js", "web/js/types.js", "text/javascript; charset=utf-8"},
    {"filaire/js/files.js", "web/js/files.js", "text/javascript; charset=utf-8"},
    {"filaire/js/decor.js", "web/js/decor.js", "text/javascript; charset=utf-8"},
    {"filaire/js/filebrowser.js", "web/js/filebrowser.js", "text/javascript; charset=utf-8"},
    {"filaire/js/webframe.js", "web/js/webframe.js", "text/javascript; charset=utf-8"},
    {"filaire/js/rules.js", "web/js/rules.js", "text/javascript; charset=utf-8"},
    {"filaire/js/util.js", "web/js/util.js", "text/javascript; charset=utf-8"},
};
// Le module qui dessine une vue, tel qu'une page le nomme : une page écrite à la main qui le charge garde les éléments de
// l'outil, et le programme emporte pour elle ce qui les dessine (tout kDrawnPage, sauf la page).
const char* const kKitModule = "filaire/js/vue.js";
// Ce qui dessine les popups du programme, et que filaire.js charge : toute page les a, même écrite à la main sans rien garder de l'outil.
const char* const kDialogFiles[] = {"filaire/js/dialogbox.js", "filaire/js/util.js"};
// La première balise de cette page (web/vue.html) : le thème de la vue s'y écrit (data-theme-pref), quand il n'est pas clair.
const char* const kPageRoot = "<html lang=\"fr\" translate=\"no\">";
// La feuille de style et le script que l'utilisateur ajoute à une vue dessinée, s'ils sont dans son dossier.
const char* const kOwnStyle = "perso.css";
const char* const kOwnScript = "perso.js";
// L'icône de la fenêtre, si elle est dans le dossier de la vue : celle de la page d'un navigateur, celle d'une fenêtre de
// bureau.
const char* const kIcon = "favicon.ico";
// Ce qu'un élément de la vue d'un projet textuel dit de sa valeur (format 16).
const char* const kCodeKeys[] = {"type", "default", "choices", "curves"};
// Les réglages d'une fenêtre de bureau qui se disent par « false » : elle se ferme par sa croix, se redimensionne et se
// déplace tant qu'on ne dit pas le contraire.
const char* const kDesktopOffs[] = {"closable", "resizable", "movable"};
// Les images qu'une fenêtre de bureau sait lire : celles que décode le runtime (image_codecs.cpp).
const char* const kDesktopImages[] = {".png", ".bmp", ".jpg", ".jpeg"};

// Les formes d'un élément lié — celles des éléments d'une face-avant (web/js/elements.js) —, les décors, leur nom, les
// formes qui conviennent à chaque type et le format de vue.ihm.json où chacun arrive : tout cela est dit une fois, dans la
// table des éléments (resources/ihm.elements.json), que l'éditeur lit aussi. Elle est lue à la première demande ; ce qui
// empêche de la lire est gardé, et une vue dessinée le dit (loadView).
struct ElementTable {
    Json json;
    std::string problem;
};

const ElementTable& elementTable()
{
    static const ElementTable table = [] {
        ElementTable t;
        std::string text;
        if (!loadResource(kElementTable, text)) {
            t.problem = "ressource interne manquante : ihm.elements.json";
            return t;
        }
        try {
            t.json = Json::parse(text);
        } catch (const JsonError& e) {
            t.problem = std::string("ihm.elements.json : ") + e.what();
        }
        if (t.problem.empty() && !(t.json["forms"].isObject() && t.json["decors"].isObject() && t.json["fits"].isObject()))
            t.problem = "ihm.elements.json : « forms », « decors » et « fits » sont attendus.";
        return t;
    }();
    return table;
}

// La ligne d'une sorte d'élément dans la table — une forme, sinon un décor —, ou rien.
const Json& kindLine(const std::string& kind)
{
    const Json& table = elementTable().json;
    const Json& form = table["forms"][kind];
    return form.isObject() ? form : table["decors"][kind];
}

// Le format de vue.ihm.json où cette sorte d'élément arrive : une version d'avant l'écarterait en lisant.
int kindSince(const std::string& kind) { return kindLine(kind)["since"].asInt(2); }

// Ce que la fenêtre de bureau dessine (resources/desktop_transport.cpp, isFormKind et isDecorKind) : aujourd'hui toutes
// les formes du designer, et tous ses décors sauf le bloc de HTML. Une forme que le designer apprend manque ici tant que
// ce runtime ne la dessine pas : la fenêtre de bureau montre à sa place la forme que la table nomme pour la remplacer
// (« fallback »), sinon la forme d'office de sa variable — un cadre vide, sans variable —, et la vérification le dit
// (checkDesktop). tests/test_vue_bureau.py tient d'accord cette liste, la table et le runtime.
const char* const kDesktopKinds[] = {"button", "switch", "check", "led", "rocker", "toggle", "lit", "field", "slider", "knob", "bar", "gauge", "tank", "thermo", "big",
                                     "seven", "clock", "picture", "web", "select", "text", "list", "table", "tree", "files", "group", "chart", "graph", "xy", "label", "frame", "line", "shape",
                                     "image", "nav", "goto", "panel", "tabs", "menu", "popup"};

bool desktopDraws(const std::string& kind)
{
    return std::any_of(std::begin(kDesktopKinds), std::end(kDesktopKinds), [&](const char* known) { return kind == known; });
}

// La forme que la fenêtre de bureau montre à la place d'une forme qu'elle ne dessine pas : celle que la table nomme
// (« fallback »), de proche en proche tant qu'elle ne la dessine pas non plus ; rien quand la table n'en nomme pas.
std::string desktopStandIn(const std::string& kind)
{
    std::string other = kind;
    for (int step = 0; step < 4; ++step) {
        other = kindLine(other)["fallback"].asString();
        if (other.empty() || desktopDraws(other)) return other;
    }
    return std::string();
}

// Une forme remplacée garde ses réglages d'office : là où ceux de la forme qui la remplace sont autres, l'élément les dit
// lui-même — un bouton lumineux commute à l'appui, quand le bouton qui le remplace s'armerait (« defaults », sinon
// « default » de la clé, dans la table). Ce que l'élément règle déjà n'est pas touché.
void standInDefaults(const std::string& kind, const std::string& other, Json& item)
{
    const Json& keys = elementTable().json["keys"];
    const auto usual = [&](const std::string& form, const std::string& key) -> const Json& {
        const Json& own = kindLine(form)["defaults"][key];
        return own.isNull() ? keys[key]["default"] : own;
    };
    for (const Json& said : kindLine(kind)["keys"].items()) {
        const std::string key = said.asString();
        const Json& mine = usual(kind, key);
        if (item[key].isNull() && !mine.isNull() && mine.dump() != usual(other, key).dump()) item.set(key, mine);
    }
}

// Les réglages qu'un élément se donne et que la fenêtre de bureau ne dessine pas encore, pour une forme qu'elle dessine :
// leurs clés, dans l'ordre de la table. Aucun aujourd'hui — elle a d'abord laissé ceux des éléments gradués, puis l'état et
// l'apparence d'un élément ; elle les dessine. Un réglage que le designer apprend et qu'elle ne dessine pas encore se dit
// ici, comme une forme manque à kDesktopKinds : la vérification en avertit alors, sur l'élément (checkDesktop) et sur un
// nœud « Propriétés » qui l'écrit (checkIhmProps).
std::vector<std::string> desktopSkips(const std::string& kind, const Json& data)
{
    (void)kind;
    (void)data;
    return {};
}

// Un cadre web (format 15) : une page entière — un site, un fichier, du HTML — dans un encadré. Le programme la donne, d'une
// adresse à elle (resources/frame_transport.h).
const char* const kWebKind = "web";

bool hasWebFrame(const View& view)
{
    return std::any_of(view.items.begin(), view.items.end(), [](const ViewItem& item) { return item.kind == kWebKind; });
}

// Ce qui mène d'un écran à l'autre : une barre d'écrans (un onglet par écran), un bouton d'écran (« to » : le nom d'un
// écran, « +1 » le suivant, « -1 » le précédent). Ils ne montrent aucune variable.
bool movesScreen(const std::string& kind) { return kind == "nav" || kind == "goto"; }

// Ce que dit « to », d'un bouton ou d'un article de menu : ouvrir une fenêtre (« # » et son nom), refermer celle où il est ;
// sinon, un écran.
bool movesPopup(const std::string& to) { return to == kPopupClose || (!to.empty() && to[0] == '#'); }

// Un décor qui lie une variable (« var ») : des onglets, celle qui dit l'onglet montré ; une barre de menus, celle qui
// reçoit le nom de l'article choisi.
bool decorBinds(const std::string& kind) { return kind == "tabs" || kind == "menu"; }

// La classe d'un type dans la table (« fits ») : ce qui décide des formes qui lui conviennent. Dans l'ordre où
// l'éditeur les éprouve (stylesFor, web/js/elements.js).
const char* fitClass(Type t, bool control)
{
    if (t == Type::Bool) return "bool";
    if (isNumeric(t)) return "number";
    if (t.base == Base::Enum && t.rank == 0) return "enum";
    if (t.base == Base::Cluster && t.rank == 0) return "cluster";
    if (t.base == Base::String && t.rank == 0) return "string";
    if (t.base == Base::Image && t.rank == 0) return "image";
    if (t.rank == 1 && !control) return "list";
    return "other";
}

// Une forme qui ne fait que montrer : la table ne la propose qu'à des indicateurs (« fits »).
bool onlyShows(const std::string& kind)
{
    bool shows = false;
    for (const Json::Member& fit : elementTable().json["fits"].members()) {
        const auto has = [&](const char* role) {
            const std::vector<Json>& lines = fit.second[role].items();
            return std::any_of(lines.begin(), lines.end(), [&](const Json& line) { return line.at(0).asString() == kind; });
        };
        if (has("control")) return false;
        shows = shows || has("indicator");
    }
    return shows;
}

// La forme sous laquelle un élément lié est dessiné, nommée comme dans la palette de l'éditeur : un champ qu'on ne règle
// pas est un afficheur, un texte se saisit ou s'affiche.
std::string drawnKindName(const std::string& kind, bool control)
{
    if (kind == "field" && !control) return "un afficheur";
    if (kind == "text") return control ? "un champ de texte" : "un afficheur de texte";
    return viewKindName(kind);
}

std::string where(const View& view)
{
    return std::string(kIhmDir) + "/" + view.name;
}

std::string label(const View& view)
{
    return "L'IHM « " + view.name + " »";
}

// Un morceau de chemin que la page demande tel quel, sans rien y coder : des lettres sans accent, des chiffres, « - »,
// « _ » et « . ». Le serveur du programme compare les adresses octet pour octet (serveAsset).
bool plainSegment(const std::string& s)
{
    if (s.empty() || s == "." || s == "..") return false;
    for (const char c : s) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.';
        if (!ok) return false;
    }
    return true;
}

// Ce qu'un dossier ramasse sans qu'on l'y mette : un fichier caché, une copie de secours d'un éditeur de texte, les
// vignettes et les réglages de l'Explorateur de Windows. La vue les ignore, sans rien en dire.
bool litter(const std::string& segment)
{
    const std::string lower = toLowerAscii(segment);
    return segment.empty() || segment[0] == '.' || segment.back() == '~' || lower == "thumbs.db" || lower == "desktop.ini";
}

// Le type MIME d'un fichier de la vue, d'après son extension. Le serveur du programme interdit au navigateur de le
// deviner (X-Content-Type-Options: nosniff) : un script, une feuille de style doivent dire ce qu'ils sont.
std::string mimeOf(const std::string& path) { return frame::typeOf(path); }

// « 12,3 Mo ».
std::string megabytes(std::uintmax_t bytes)
{
    const std::uintmax_t tenths = (bytes * 10 + 512 * 1024) / (1024 * 1024);
    return std::to_string(tenths / 10) + "," + std::to_string(tenths % 10) + " Mo";
}

int whole(const Json& v, int low, int high, int def)
{
    if (!v.isNumber()) return def;
    const double n = v.asNumber();
    return n < low ? low : n > high ? high : static_cast<int>(std::floor(n + 0.5));
}

// Un titre — celui de la fenêtre, celui d'un écran : sans blancs autour, et coupé à sa longueur, entre deux caractères,
// jamais au milieu de l'un d'eux.
std::string titleOf(const Json& tj)
{
    std::string title = tj.asString();
    if (title.size() > kMaxViewTitle) {
        std::size_t cut = kMaxViewTitle;
        while (cut > 0 && (static_cast<unsigned char>(title[cut]) & 0xC0) == 0x80) --cut;
        title.resize(cut);
    }
    return trim(title);
}

// La fenêtre : ce qu'on en connaît, et rien d'autre — comme l'IHM d'une face-avant (Vi::fromJson).
Json readWindow(const Json& wj)
{
    Json window = Json::object();
    const std::string title = titleOf(wj["title"]);
    if (!title.empty()) window.set("title", Json(title));
    window.set("w", Json(whole(wj["w"], kMinViewSide, kMaxViewSide, kViewWidth)));
    window.set("h", Json(whole(wj["h"], kMinViewSide, kMaxViewSide, kViewHeight)));
    const std::string start = wj["start"].asString();
    if (start == "maximized" || start == "fullscreen") window.set("start", Json(start));
    if (wj["fit"].asString() == "scale") window.set("fit", Json("scale"));
    if (wj["end"].asString() == "close") window.set("end", Json("close"));
    if (!wj["stop"].asString().empty()) window.set("stop", Json(wj["stop"].asString()));
    // L'aspect de la fenêtre : claire sans rien dire, sombre, ou comme le système de la machine où le programme tourne.
    const std::string theme = wj["theme"].asString();
    if (theme == "dark" || theme == "system") window.set("theme", Json(theme));
    // La variable qui dit l'écran montré : elle ne vaut que pour une vue qui a des écrans (readModel).
    if (!wj["screen"].asString().empty()) window.set("screen", Json(wj["screen"].asString()));
    // La fenêtre de bureau : le programme la crée et la dessine lui-même (SDL3, Dear ImGui), sans navigateur. Sans rien
    // dire, c'est celle du navigateur. Ses réglages à elle — la croix qui ne ferme pas, la taille fixe, la fenêtre qu'on
    // ne déplace pas, le premier plan — se gardent quelle que soit la fenêtre choisie : on y revient sans les refaire.
    if (wj["kind"].asString() == "desktop") window.set("kind", Json("desktop"));
    for (const char* off : kDesktopOffs)
        if (wj[off].isBool() && !wj[off].asBool()) window.set(off, Json(false));
    if (wj["top"].asBool()) window.set("top", Json(true));
    // Les fonctions qu'elle appelle, dans un projet textuel (format 16) : codeui.h dit si leur nom convient.
    for (const std::string& key : windowCallbacks())
        if (const std::string name = trim(wj[key].asString()); !name.empty()) window.set(key, Json(name));
    return window;
}

// Les fichiers du dossier de la vue, triés par leur chemin.
void listFiles(View& view)
{
    std::error_code ec;
    std::vector<std::string> odd;      // ceux dont le nom ne convient pas
    std::uintmax_t total = 0;
    std::size_t seen = 0;
    for (auto it = fs::recursive_directory_iterator(view.dir, fs::directory_options::skip_permission_denied, ec);
         !ec && it != fs::recursive_directory_iterator(); it.increment(ec)) {
        const std::string name = fromPath(it->path().filename());
        if (litter(name)) {
            if (it->is_directory(ec)) it.disable_recursion_pending();
            continue;
        }
        if (!it->is_regular_file(ec)) continue;
        const std::string rel = fromPath(fs::relative(it->path(), view.dir, ec));
        if (rel == kViewFile) continue;
        if (++seen > kMaxViewFiles) {
            view.problems.push_back(label(view) + " : son dossier, " + where(view) + ", contient plus de " + std::to_string(kMaxViewFiles) +
                                    " fichiers. Est-ce bien celui d'une vue ?");
            view.files.clear();
            return;
        }
        bool plain = true;
        for (const std::string& segment : split(rel, '/')) plain = plain && plainSegment(segment);
        if (!plain) {
            odd.push_back(rel);
            continue;
        }
        bool reserved = startsWith(rel, kDrawnDir);
        for (const char* taken : kReserved) reserved = reserved || rel == taken;
        if (reserved) {
            view.remarks.push_back(where(view) + "/" + rel + " : ce nom est celui d'un fichier ou d'une adresse que le programme sert lui-même. Le fichier du dossier est ignoré.");
            continue;
        }
        ViewFile file;
        file.path = rel;
        file.size = it->file_size(ec);
        if (ec) file.size = 0;
        total += file.size;
        view.files.push_back(std::move(file));
    }
    std::sort(view.files.begin(), view.files.end(), [](const ViewFile& a, const ViewFile& b) { return a.path < b.path; });
    std::sort(odd.begin(), odd.end());
    for (std::size_t k = 0; k < odd.size() && k < 5; ++k)
        view.problems.push_back(where(view) + "/" + odd[k] + " : ce nom ne convient pas à un fichier de la vue, que la page demande tel quel. Renommez-le avec des lettres "
                                "sans accent, des chiffres, « - », « _ » et « . ».");
    if (odd.size() > 5) view.problems.push_back(label(view) + " : " + std::to_string(odd.size() - 5) + " autres fichiers ont un nom qui ne convient pas.");
    if (total > kViewBytes)
        view.problems.push_back("Les fichiers de l'IHM « " + view.name + " » pèsent " + megabytes(total) + " : le programme les emporte, et sa compilation devient trop "
                                "longue au-delà de " + megabytes(kViewBytes) + ".");
}

// Ce qui va sur une IHM : une valeur. Une référence, un objet, une session n'y ont pas d'élément (codegen.cpp, onPanel).
bool onPanel(Type t)
{
    return isValueBase(t.base) && !isGeneric(t);
}

// La forme des valeurs d'un type, pour filaire.js : ce qu'il lui faut pour rendre à la page des valeurs de JavaScript, et
// pour écrire celles qu'elle règle comme le programme les lit (fl_panel.h, fl_panel_types.h).
//   "b" un booléen ; "n" un nombre, « NaN » et les infinis voyageant en texte ; "g" un entier de 64 bits, en texte passé 2^53 ;
//   "s" un texte ; "c" un complexe, [réel, imaginaire] ; "m" une matrice, ses lignes ; "i" une image et "a" un son, dont
//   seules les dimensions voyagent ;
//   {"t": forme} un tableau ; {"d": forme} un dictionnaire, un objet ;
//   {"e": [[nom, entier]…]} une énumération, par son entier ; {"o": [[identifiant, nom, forme]…]} un cluster, un objet dont
//   les clés sont les identifiants de ses champs.
Json shapeOf(Type t, const ProjectAnalysis& analysis, int depth = 0)
{
    if (depth > 32) return Json("?");
    if (t.rank > 0) {
        Json j = Json::object();
        j.set("t", shapeOf(t.element(), analysis, depth + 1));
        return j;
    }
    if (isDict(t)) {
        Json j = Json::object();
        j.set("d", shapeOf(t.itemType(), analysis, depth + 1));
        return j;
    }
    switch (t.base) {
        case Base::Bool: return Json("b");
        case Base::I64:
        case Base::U64: return Json("g");
        case Base::String: return Json("s");
        case Base::Complex: return Json("c");
        case Base::Matrix: return Json("m");
        case Base::Image: return Json("i");
        case Base::Sound: return Json("a");
        case Base::Enum: {
            Json values = Json::array();
            if (const TypeInfo* info = analysis.findType(t)) {
                for (const ValueInfo& v : info->values) {
                    Json pair = Json::array();
                    pair.push(Json(v.name));
                    pair.push(Json(v.value));
                    values.push(pair);
                }
            }
            Json j = Json::object();
            j.set("e", values);
            return j;
        }
        case Base::Cluster: {
            Json fields = Json::array();
            if (const TypeInfo* info = analysis.findType(t)) {
                for (const FieldInfo& f : info->fields) {
                    if (!onPanel(f.type)) continue;   // comme fl_panel_types.h : un champ qui n'est pas une valeur ne voyage pas
                    Json field = Json::array();
                    field.push(Json(f.id));
                    field.push(Json(f.name));
                    field.push(shapeOf(f.type, analysis, depth + 1));
                    fields.push(field);
                }
            }
            Json j = Json::object();
            j.set("o", fields);
            return j;
        }
        default: return Json("n");
    }
}

const char* scopeWord(const std::string& scope)
{
    return scope == "in" ? "une entrée" : scope == "out" ? "une sortie" : scope == "inout" ? "une entrée et sortie" : "une variable locale";
}

std::string banner(const std::string& what)
{
    return "// Généré par Filaire " + std::string(kVersion) + " — " + what + "\n" + "// Ne pas modifier : ce fichier est réécrit à chaque génération.\n";
}

// Les octets d'un fichier en décimal, trente-deux par ligne, chacun suivi d'une virgule (codegen.cpp, byteList).
std::string byteList(const std::string& data)
{
    std::string s;
    s.reserve(data.size() * 4 + data.size() / 32 + 8);
    for (std::size_t k = 0; k < data.size(); ++k) {
        if (k % 32 == 0) s += '\n';
        s += std::to_string(static_cast<unsigned>(static_cast<unsigned char>(data[k])));
        s += ',';
    }
    return s;
}

}  // namespace

bool isViewName(const std::string& name)
{
    if (name.empty() || name.size() > 40 || name[0] == '.' || name[0] == '-') return false;
    for (const char c : name) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-' || c == '_';
        if (!ok) return false;
    }
    return true;
}

bool isViewForm(const std::string& kind)
{
    return elementTable().json["forms"][kind].isObject();
}

bool isViewDecor(const std::string& kind)
{
    return elementTable().json["decors"][kind].isObject();
}

std::string viewKindName(const std::string& kind)
{
    return kindLine(kind)["a"].asString("un élément");
}

std::string elementTableText()
{
    std::string text;
    loadResource(kElementTable, text);
    return text;
}

const Json& ihmTable()
{
    return elementTable().json;
}

const Json& ihmKindLine(const std::string& kind)
{
    return kindLine(kind);
}

bool isViewFilePath(const std::string& path)
{
    if (path.empty() || path.size() > 200 || startsWith(path, kDrawnDir)) return false;
    for (const std::string& segment : split(path, '/'))
        if (!plainSegment(segment) || litter(segment)) return false;
    for (const char* taken : kReserved)
        if (path == taken) return false;
    return path != kViewFile;
}

bool isViewImage(const std::string& path)
{
    if (!isViewFilePath(path)) return false;
    const std::string lower = toLowerAscii(path);
    for (const char* ext : {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico"})
        if (endsWith(lower, ext) && lower.size() > std::string(ext).size()) return true;
    return false;
}

bool viewKeepsName(const std::string& name)
{
    if (name == "index.html" || startsWith(name, kDrawnDir)) return true;
    for (const char* taken : kReserved)
        if (name == taken) return true;
    return false;
}

std::string viewFileType(const std::string& path)
{
    return mimeOf(path);
}

bool isViewTextPath(const std::string& path)
{
    if (!isViewFilePath(path)) return false;
    const std::string lower = toLowerAscii(path);
    for (const char* ext : {".css", ".js", ".mjs", ".html", ".htm", ".json", ".txt", ".svg", ".csv", ".xml", ".md"})
        if (endsWith(lower, ext) && lower.size() > std::string(ext).size()) return true;
    return false;
}

bool isItemName(const std::string& id)
{
    const auto letter = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'); };
    if (id.empty() || id.size() > 40 || !letter(id[0]) || startsWith(toLowerAscii(id), "filaire")) return false;
    return std::all_of(id.begin(), id.end(), [&](char c) { return letter(c) || (c >= '0' && c <= '9') || c == '-' || c == '_'; });
}

namespace {

// Les écrans du modèle : ce qu'on y comprend, chacun sous un nom à lui, dans l'ordre où ils sont écrits — le premier est
// celui que la fenêtre montre au départ.
void readScreens(View& view, const Json& list, const std::string& model)
{
    std::set<std::string> names;
    for (const Json& sj : list.items()) {
        const std::string id = sj["id"].asString();
        if (!sj.isObject() || id.empty()) {
            view.remarks.push_back(model + " : une ligne de « screens » ne dit pas le nom de son écran (« id »). Elle est ignorée.");
            continue;
        }
        if (!isItemName(id)) {
            view.remarks.push_back(model + " : « " + id + " » ne convient pas au nom d'un écran (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », "
                                   "quarante au plus, sans commencer par « filaire »). L'écran est ignoré.");
            continue;
        }
        if (!names.insert(id).second) {
            view.remarks.push_back(model + " : deux écrans portent le nom « " + id + " ». Le second est ignoré.");
            continue;
        }
        if (view.screens.size() >= kMaxViewScreens) {
            view.problems.push_back(label(view) + " a plus de " + std::to_string(kMaxViewScreens) + " écrans.");
            break;
        }
        ViewScreen screen;
        screen.id = id;
        screen.title = titleOf(sj["title"]);
        view.screens.push_back(std::move(screen));
    }
}

bool hasScreen(const View& view, const std::string& id)
{
    return std::any_of(view.screens.begin(), view.screens.end(), [&](const ViewScreen& s) { return s.id == id; });
}

// Les fenêtres de plus (format 12) : ce qu'on en comprend. Une fenêtre n'est dans aucun élément, et se voit quel que soit
// l'écran de la principale ; elle dit celle dont elle dépend (« parent »). Les règles sont celles de l'éditeur et de la page
// (parentOf, web/js/sheet.js).
void readPopups(View& view, const std::string& model)
{
    std::vector<std::pair<std::string, Json*>> popups;
    for (ViewItem& item : view.items) {
        if (item.kind != kPopupKind) continue;
        const std::string said = model + " : la fenêtre « " + item.id + " »";
        if (const std::string in = item.data["in"].asString(); !in.empty())
            view.remarks.push_back(said + " se dit dans « " + in + " » (« in ») : une fenêtre n'est contenue dans aucun élément. Celle dont elle dépend se dit par « parent ».");
        if (!item.screen.empty()) view.remarks.push_back(said + " se dit sur l'écran « " + item.screen + " » : une fenêtre se voit quel que soit l'écran. Ce réglage est ignoré.");
        item.screen.clear();
        popups.emplace_back(item.id, &item.data);
    }
    for (const PopupFault& fault : settlePopups(popups)) {
        const std::string said = model + " : la fenêtre « " + fault.id + " »";
        const std::string alone = " Elle ne dépend d'aucune.";
        if (fault.why == PopupFault::Why::Unknown)
            view.remarks.push_back(said + " se dit dépendre de « " + fault.parent + " » (« parent »), qui n'est pas une fenêtre de la vue." + alone);
        else if (fault.why == PopupFault::Why::Loop)
            view.remarks.push_back(said + " se dit dépendre de « " + fault.parent + " » (« parent »), qui dépend déjà d'elle." + alone);
        else
            view.remarks.push_back(said + " dépendrait de plus de huit fenêtres, l'une de l'autre." + alone);
    }
}

// Ce qui contient quoi (format 5). Trois décors contiennent d'autres éléments : le panneau (« panel »), les onglets
// (« tabs », « pages » : [{ id, title }]) et une fenêtre de plus (« popup », format 12). Un élément dit ce qui le contient
// (« in », leur nom) et, dans des onglets, l'onglet où il est (« page » ; sans rien dire, le premier) ; sa place se compte alors depuis le
// coin de leur intérieur, et il est sur leur écran. Ce qui ne tient pas debout est écarté, et dit : l'élément revient
// dans la fenêtre. Les deux règles qui gardent un arbre sont celles de l'éditeur et de la page (holdersOf,
// web/js/viewsheet.js) : dans l'ordre de la liste, l'élément qui fermerait une boucle ; puis, de la fenêtre vers le fond,
// celui qui aurait plus de huit conteneurs autour de lui.
bool holdsItems(const std::string& kind) { return kind == "panel" || kind == "tabs" || kind == kPopupKind; }

void readHolders(View& view, const std::string& model)
{
    std::map<std::string, std::size_t> at;
    for (std::size_t k = 0; k < view.items.size(); ++k) at[view.items[k].id] = k;
    const auto said = [&](const ViewItem& item) { return model + " : l'élément « " + item.id + " »"; };
    // Les onglets de chaque « tabs » : ce qu'on y comprend, chacun sous un nom à lui, dans l'ordre où ils sont écrits — le
    // premier est celui qu'on voit au départ.
    for (ViewItem& item : view.items) {
        if (item.kind != "tabs") continue;
        const std::string tabs = model + " : les onglets « " + item.id + " »";
        Json pages = Json::array();
        std::set<std::string> names;
        for (const Json& pj : item.data["pages"].items()) {
            const std::string id = pj["id"].asString();
            if (!pj.isObject() || id.empty()) {
                view.remarks.push_back(tabs + " : une ligne de « pages » ne dit pas le nom de son onglet (« id »). Elle est ignorée.");
                continue;
            }
            if (!isItemName(id)) {
                view.remarks.push_back(tabs + " : « " + id + " » ne convient pas au nom d'un onglet (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », "
                                       "quarante au plus, sans commencer par « filaire »). L'onglet est ignoré.");
                continue;
            }
            if (!names.insert(id).second) {
                view.remarks.push_back(tabs + " : deux onglets portent le nom « " + id + " ». Le second est ignoré.");
                continue;
            }
            if (pages.size() >= kMaxViewPages) {
                view.problems.push_back(tabs + " ont plus de " + std::to_string(kMaxViewPages) + " onglets.");
                break;
            }
            Json page = Json::object();
            page.set("id", Json(id));
            if (const std::string title = titleOf(pj["title"]); !title.empty()) page.set("title", Json(title));
            pages.push(page);
        }
        if (pages.size() == 0) view.remarks.push_back(tabs + " n'ont aucun onglet (« pages ») : ce qu'ils contiennent est montré sans barre d'onglets.");
        item.data.set("pages", pages);
    }
    // Qui est dans quoi : nom de l'élément -> nom de son conteneur.
    std::map<std::string, std::string> inside;
    const auto leave = [&](ViewItem& item) {
        item.data.remove("in");
        item.data.remove("page");
    };
    for (ViewItem& item : view.items) {
        if (!item.data.has("in")) continue;
        const std::string to = item.data["in"].asString();
        const auto target = at.find(to);
        if (to.empty() || target == at.end() || !holdsItems(view.items[target->second].kind)) {
            view.remarks.push_back(said(item) + " se dit dans « " + to + " » (« in »), qui n'est ni un panneau, ni des onglets, ni une fenêtre de la vue. Il est posé dans la fenêtre principale.");
            leave(item);
            continue;
        }
        bool loop = false;
        for (std::string k = to;;) {
            if (k == item.id) {
                loop = true;
                break;
            }
            const auto up = inside.find(k);
            if (up == inside.end()) break;
            k = up->second;
        }
        if (loop) {
            view.remarks.push_back(said(item) + " se dit dans « " + to + " », qui est déjà dans lui : l'un ne peut pas contenir l'autre. Il est posé dans la fenêtre principale.");
            leave(item);
            continue;
        }
        inside[item.id] = to;
    }
    std::map<std::string, int> depth;
    for (const ViewItem& start : view.items) {
        std::vector<std::string> chain;
        std::string k = start.id;
        while (inside.count(k) && !depth.count(k)) {
            chain.push_back(k);
            k = inside[k];
        }
        int d = depth.count(k) ? depth[k] : 0;
        for (auto it = chain.rbegin(); it != chain.rend(); ++it) {
            ++d;
            if (d > kMaxHoldDepth) {
                ViewItem& deep = view.items[at[*it]];
                view.remarks.push_back(said(deep) + " aurait plus de " + std::to_string(kMaxHoldDepth) + " conteneurs autour de lui, l'un dans l'autre. Il est posé dans la fenêtre principale, avec ce qu'il contient.");
                leave(deep);
                inside.erase(*it);
                d = 0;
            }
            depth[*it] = d;
        }
    }
    for (ViewItem& item : view.items) {
        const auto in = inside.find(item.id);
        if (in == inside.end()) {
            if (item.data.has("page")) {
                view.remarks.push_back(said(item) + " dit un onglet (« page ») sans être dans des onglets. Ce réglage est ignoré.");
                item.data.remove("page");
            }
            continue;
        }
        const ViewItem& holder = view.items[at[in->second]];
        if (item.data.has("page")) {
            const std::string page = item.data["page"].asString();
            const std::vector<Json>& pages = holder.data["pages"].items();
            if (holder.kind != "tabs") {
                view.remarks.push_back(said(item) + " dit un onglet (« page ») dans « " + holder.id + " », qui est " + viewKindName(holder.kind) + ". Ce réglage est ignoré.");
                item.data.remove("page");
            } else if (std::none_of(pages.begin(), pages.end(), [&](const Json& pj) { return pj["id"].asString() == page; })) {
                view.remarks.push_back(said(item) + " est sur l'onglet « " + page + " », que les onglets « " + holder.id + " » n'ont pas. Il est montré sur le premier.");
                item.data.remove("page");
            }
        }
        // Il est sur l'écran de ce qui le contient, au bout de la chaîne : le sien n'a rien à dire.
        std::string root = in->second;
        while (inside.count(root)) root = inside[root];
        item.screen = view.items[at[root]].screen;
        item.data.remove("screen");
    }
}

// Les menus d'une barre de menus (format 6) : ce qu'on y comprend, dans l'ordre où ils sont écrits. Un menu dit son nom
// (« id »), son titre (« title »), ses articles (« items ») — chacun son nom et son titre, ou { "sep": true }, un
// séparateur ; un menu sans article en est un lui-même : on le clique. Un nom ne sert qu'une fois dans la barre : c'est
// lui que la variable de la barre reçoit quand l'article est choisi. « dimmed » : il est grisé, et ne se choisit pas ;
// « to » : l'écran où il mène de plus, comme un bouton d'écran. Les règles sont celles de l'éditeur et de la page
// (menusOf, web/js/sheet.js).
void readMenus(View& view, const std::string& model)
{
    for (ViewItem& item : view.items) {
        if (item.kind != "menu") continue;
        const std::string bar = model + " : la barre de menus « " + item.id + " »";
        std::set<std::string> names;
        std::size_t lines = 0;
        bool full = false;
        // De la place pour une ligne de plus — un menu, un article, un séparateur ? Sinon, la barre le dit une fois.
        const auto room = [&]() {
            if (lines < kMaxMenuLines) {
                ++lines;
                return true;
            }
            if (!full) view.problems.push_back(bar + " a plus de " + std::to_string(kMaxMenuLines) + " menus, articles et séparateurs.");
            full = true;
            return false;
        };
        // Un menu, un article : ce qu'on en garde ; ou rien, et pourquoi.
        const auto entry = [&](const Json& ej, const std::string& what, Json& out) {
            const std::string id = ej["id"].asString();
            if (!ej.isObject() || id.empty()) {
                view.remarks.push_back(bar + " : " + what + " ne dit pas son nom (« id »). Il est ignoré.");
                return false;
            }
            if (!isItemName(id)) {
                view.remarks.push_back(bar + " : « " + id + " » ne convient pas au nom d'" + what + " (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », "
                                       "quarante au plus, sans commencer par « filaire »). Il est ignoré.");
                return false;
            }
            if (names.count(id)) {
                view.remarks.push_back(bar + " : le nom « " + id + " » sert deux fois" + (view.code ? "" : ", et la variable de la barre ne les distinguerait pas") + ". Le second est ignoré.");
                return false;
            }
            if (!room()) return false;
            names.insert(id);
            out = Json::object();
            out.set("id", Json(id));
            if (const std::string title = titleOf(ej["title"]); !title.empty()) out.set("title", Json(title));
            if (ej["dimmed"].asBool()) out.set("dimmed", Json(true));
            if (const std::string to = ej["to"].asString(); !to.empty()) out.set("to", Json(to));
            // La fonction que son choix appelle, dans un projet textuel (format 16).
            if (const std::string on = trim(ej[kPanelOn].asString()); !on.empty()) out.set(kPanelOn, Json(on));
            return true;
        };
        Json menus = Json::array();
        for (const Json& mj : item.data["menus"].items()) {
            Json menu;
            if (!entry(mj, "un menu", menu)) continue;
            Json articles = Json::array();
            for (const Json& aj : mj["items"].items()) {
                if (aj.isObject() && aj["sep"].asBool()) {
                    if (!room()) break;
                    Json sep = Json::object();
                    sep.set("sep", Json(true));
                    articles.push(sep);
                    continue;
                }
                Json article;
                if (!entry(aj, "un article", article)) continue;
                if (aj["items"].size() > 0)
                    view.remarks.push_back(bar + " : l'article « " + article["id"].asString() + " » a ses propres articles (« items »), et un menu n'a pas de sous-menu. Ils sont ignorés.");
                articles.push(article);
            }
            if (articles.size() > 0) {
                menu.set("items", articles);
                menu.remove(kPanelOn);   // un menu qui en déroule d'autres ne se choisit pas
            }
            menus.push(menu);
        }
        if (menus.size() == 0) view.remarks.push_back(bar + " n'a aucun menu (« menus ») : elle ne montre rien.");
        item.data.set("menus", menus);
    }
}

// Les branches dessinées d'un arbre (format 8) : ce qu'on y comprend, dans l'ordre où elles sont écrites. Une branche dit
// son nom (« id »), son titre (« title ») et ses propres branches (« items ») ; « dimmed » : grisée, elle ne se choisit
// pas ; « open » : ouverte au départ. Un nom ne sert qu'une fois dans l'arbre : c'est lui que la variable de l'arbre reçoit
// quand on la choisit. Une branche écartée l'est avec celles qu'elle contient. Les règles sont celles de la page
// (branchesOf, web/js/tree.js).
void readTrees(View& view, const std::string& model)
{
    for (ViewItem& item : view.items) {
        if (item.kind != "tree") continue;
        const std::string tree = model + " : l'arbre « " + item.id + " »";
        std::set<std::string> names;
        bool full = false;
        const std::function<Json(const Json&, int)> read = [&](const Json& list, int level) {
            Json out = Json::array();
            for (const Json& bj : list.items()) {
                const std::string id = bj["id"].asString();
                if (!bj.isObject() || id.empty()) {
                    view.remarks.push_back(tree + " : une branche ne dit pas son nom (« id »). Elle est ignorée, avec celles qu'elle contient.");
                    continue;
                }
                if (!isItemName(id)) {
                    view.remarks.push_back(tree + " : « " + id + " » ne convient pas au nom d'une branche (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », "
                                           "quarante au plus, sans commencer par « filaire »). Elle est ignorée, avec celles qu'elle contient.");
                    continue;
                }
                if (names.count(id)) {
                    view.remarks.push_back(tree + " : le nom « " + id + " » sert deux fois" + (view.code ? "" : ", et la variable de l'arbre ne les distinguerait pas") + ". La seconde branche est ignorée, avec celles qu'elle contient.");
                    continue;
                }
                if (names.size() >= kMaxTreeLines) {
                    if (!full) view.problems.push_back(tree + " a plus de " + std::to_string(kMaxTreeLines) + " branches.");
                    full = true;
                    break;
                }
                names.insert(id);
                Json branch = Json::object();
                branch.set("id", Json(id));
                if (const std::string title = titleOf(bj["title"]); !title.empty()) branch.set("title", Json(title));
                if (bj["dimmed"].asBool()) branch.set("dimmed", Json(true));
                if (bj["open"].asBool()) branch.set("open", Json(true));
                if (bj["items"].size() > 0) {
                    if (level < kMaxTreeDepth) {
                        const Json items = read(bj["items"], level + 1);
                        if (items.size() > 0) branch.set("items", items);
                    } else {
                        view.remarks.push_back(tree + " : la branche « " + id + " » est au dernier des " + std::to_string(kMaxTreeDepth) + " étages qu'un arbre peut avoir. Celles qu'elle contient sont ignorées.");
                    }
                }
                out.push(branch);
            }
            return out;
        };
        const Json nodes = read(item.data["nodes"], 1);
        if (nodes.size() > 0) item.data.set("nodes", nodes);
        else item.data.remove("nodes");
        if (nodes.size() == 0 && item.data["more"].size() == 0 && !view.code)
            view.remarks.push_back(tree + " n'a aucune branche (« nodes »), et aucune variable ne les donne (« more ») : il ne montre rien.");
    }
}

// Les éléments du modèle : ce qu'on y comprend, chacun sous un nom à lui. Ses clés connues d'abord, dans leur ordre ; ses
// réglages ensuite, tels qu'ils sont écrits.
void readItems(View& view, const Json& list, const std::string& model)
{
    static const char* const kHead[] = {"id", "kind", "screen", "in", "page", "var", "role", "x", "y", "w", "h"};
    std::set<std::string> names;
    for (const Json& ij : list.items()) {
        const std::string kind = ij["kind"].asString();
        if (!ij.isObject() || kind.empty()) {
            view.remarks.push_back(model + " : une ligne de « items » ne dit pas ce qu'elle est (« kind »). Elle est ignorée.");
            continue;
        }
        const bool decor = isViewDecor(kind);
        if (!decor && !isViewForm(kind)) {
            view.remarks.push_back(model + " : « " + kind + " » n'est pas une sorte d'élément que cette version de l'outil connaît. L'élément est ignoré.");
            continue;
        }
        ViewItem item;
        item.kind = kind;
        item.id = ij["id"].asString();
        if (!item.id.empty() && !isItemName(item.id)) {
            view.remarks.push_back(model + " : « " + item.id + " » ne convient pas au nom d'un élément (une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », "
                                   "quarante au plus, sans commencer par « filaire »). L'élément est ignoré.");
            continue;
        }
        if (!item.id.empty() && !names.insert(item.id).second) {
            view.remarks.push_back(model + " : deux éléments portent le nom « " + item.id + " ». Le second est ignoré.");
            continue;
        }
        const std::string role = decor ? std::string() : ij["role"].asString();
        if (!role.empty() && role != "control" && role != "indicator") {
            view.problems.push_back(model + " : le rôle « " + role + " » de l'élément « " + item.id + " » n'est pas connu (« control », une commande, ou « indicator », un indicateur).");
            continue;
        }
        if (kind == "html" && ij["html"].asString().size() > kMaxViewHtml) {
            view.problems.push_back(model + " : le bloc de HTML « " + item.id + " » dépasse " + std::to_string(kMaxViewHtml / 1024) + " Ko. Mettez son contenu dans un fichier de la vue.");
            continue;
        }
        if (view.items.size() >= kMaxViewItems) {
            view.problems.push_back(label(view) + " a plus de " + std::to_string(kMaxViewItems) + " éléments.");
            break;
        }
        // La variable qu'il montre ; un décor n'en a pas — sauf des onglets, dont une variable peut dire l'onglet montré,
        // et une barre de menus, dont une variable reçoit le nom de l'article choisi.
        item.var = decor && !decorBinds(kind) ? std::string() : ij["var"].asString();
        // L'écran où il est ; sans rien dire, il est sur tous. Un écran que la vue n'a pas : l'élément ne se verrait jamais,
        // et ne se retrouverait pas dans l'éditeur — il est montré sur tous, et on le dit.
        item.screen = ij["screen"].asString();
        if (!item.screen.empty() && !hasScreen(view, item.screen)) {
            view.remarks.push_back(model + " : l'élément " + (item.id.empty() ? "(" + viewKindName(kind) + ")" : "« " + item.id + " »") + " est sur l'écran « " + item.screen +
                                   " », que la vue n'a pas. Il est montré sur tous les écrans.");
            item.screen.clear();
        }
        Json data = Json::object();
        data.set("id", Json(item.id));
        data.set("kind", Json(kind));
        if (!item.screen.empty()) data.set("screen", Json(item.screen));
        // Ce qui le contient et son onglet, tels qu'ils sont dits : readHolders les contrôle, une fois tous les éléments lus.
        for (const char* key : {"in", "page"})
            if (!ij[key].isNull()) data.set(key, ij[key]);
        if (!item.var.empty()) data.set("var", Json(item.var));
        if (!role.empty()) data.set("role", Json(role));
        // La place d'un décor tourné est celle de sa boîte droite, qui peut dépasser le bord de la fenêtre quand lui ne le dépasse pas.
        const int least = ij["angle"].isNumber() && ij["angle"].asNumber() != 0 ? -kMaxViewPlace : 0;
        data.set("x", Json(whole(ij["x"], least, kMaxViewPlace, 0)));
        data.set("y", Json(whole(ij["y"], least, kMaxViewPlace, 0)));
        for (const char* side : {"w", "h"})
            if (ij[side].isNumber() && ij[side].asNumber() > 0) data.set(side, Json(whole(ij[side], kMinItemSide, kMaxItemSide, kMinItemSide)));
        for (const Json::Member& m : ij.members()) {
            const bool head = std::any_of(std::begin(kHead), std::end(kHead), [&](const char* k) { return m.first == k; });
            if (!head && !m.second.isNull()) data.set(m.first, m.second);
        }
        // Ses VI de rappel (formats 7 et 9) : le nom d'un VI, pour la valeur d'un élément lié — des onglets et une barre de
        // menus compris, que l'on règle en y choisissant —, pour un geste sur n'importe quel élément. Pour la valeur d'un
        // autre décor, ou sous un nom qu'un VI ne peut pas porter, la clé est écartée, et on le dit ; le VI existe-t-il,
        // convient-il : l'analyse le dit. Dans un projet textuel, ce sont des fonctions (codeui.h, qui dit si leur nom convient).
        for (const std::string& name : callbackKeys()) {
            if (!data.has(name)) continue;
            const std::string vi = data[name].isString() ? trim(data[name].asString()) : std::string();
            const bool settles = name != kPanelOn || !decor || decorBinds(kind);
            if (settles && (view.code ? !vi.empty() : isValidName(vi))) {
                data.set(name, Json(vi));
            } else if (view.code) {
                if (!settles) view.remarks.push_back(model + " : l'élément « " + item.id + " », " + viewKindName(kind) + ", ne se règle pas : la fonction « " + vi + " » (« " + name + " ») ne serait jamais appelée. Elle est ignorée.");
                data.remove(name);
            } else {
                view.remarks.push_back(model + " : le VI de rappel de l'élément " + (item.id.empty() ? "(" + viewKindName(kind) + ")" : "« " + item.id + " »") +
                                       " (« " + name + " ») est ignoré : " + (settles ? "ce n'est pas le nom d'un VI." : "ce décor ne règle aucune commande."));
                data.remove(name);
            }
        }
        // Ses réglages qui suivent une valeur (format 17).
        if (data.has("rules")) {
            const Json rules = readRules(data["rules"], kind, model + " : l'élément " + (item.id.empty() ? "(" + viewKindName(kind) + ")" : "« " + item.id + " »"), view.remarks);
            if (rules.size() > 0) data.set("rules", rules);
            else data.remove("rules");
        }
        item.data = std::move(data);
        view.items.push_back(std::move(item));
    }
    // Un élément qui ne dit pas son nom en reçoit un, libre : « e1 », « e2 »…
    int next = 1;
    for (ViewItem& item : view.items) {
        if (!item.id.empty()) continue;
        while (names.count("e" + std::to_string(next))) ++next;
        item.id = "e" + std::to_string(next);
        names.insert(item.id);
        item.data.set("id", Json(item.id));
    }
    readPopups(view, model);
    readHolders(view, model);
    readMenus(view, model);
    readTrees(view, model);
}

// Le modèle, lu dans la vue : la fenêtre, la page, les écrans, les éléments, les variables locales liées.
void readModel(View& view, const Json& j, const std::string& model)
{
    view.window = readWindow(j["window"]);
    readScreens(view, j["screens"], model);
    // Sans écrans, aucune variable n'a d'écran à dire.
    if (view.screens.empty()) view.window.remove("screen");
    view.hasItems = j["items"].isArray();
    view.page = j["page"].asString();
    readItems(view, j["items"], model);
    // « vars » : ce qu'on y comprend, une fois chacune.
    std::set<std::string> named;
    for (const Json& vj : j["vars"].items()) {
        const std::string var = vj["var"].asString();
        const std::string role = vj["role"].asString();
        if (!vj.isObject() || var.empty()) {
            view.remarks.push_back(model + " : une ligne de « vars » ne nomme pas de variable (« var »). Elle est ignorée.");
            continue;
        }
        if (!role.empty() && role != "control" && role != "indicator") {
            view.problems.push_back(model + " : le rôle « " + role + " » de « " + var + " » n'est pas connu (« control », une commande, ou « indicator », un indicateur).");
            continue;
        }
        if (!named.insert(var).second) {
            view.remarks.push_back(model + " : « vars » nomme deux fois « " + var + " ». La seconde ligne est ignorée.");
            continue;
        }
        if (view.vars.size() >= kMaxViewVars) continue;
        view.vars.push_back({var, role});
    }
}

// La page écrite à la main : un fichier du dossier, à sa racine — c'est à « / » que le programme la sert, et ses liens
// partent de là.
void checkPage(View& view, const std::string& model)
{
    if (view.page.empty()) {
        view.problems.push_back(label(view) + " n'a ni éléments ni page : ouvrez-la dans l'éditeur (« IHM », sous le projet) pour la dessiner, ou ajoutez « \"page\": "
                                              "\"index.html\" » à " + model + " pour l'écrire à la main.");
    } else if (view.page.find('/') != std::string::npos || view.page.find('\\') != std::string::npos) {
        view.problems.push_back(label(view) + " : sa page, « " + view.page + " », doit être à la racine de son dossier, " + where(view) +
                                " — le programme la sert à « / », et ses liens partent de là.");
    } else if (std::none_of(view.files.begin(), view.files.end(), [&](const ViewFile& f) { return f.path == view.page; })) {
        // Sous Windows, le disque ne distingue pas « Index.html » de « index.html » ; le programme, qui sert ses fichiers par
        // leur nom exact, si. Le dire épargne de chercher une page qu'on voit bien dans son dossier.
        const auto fold = [](std::string t) {
            for (char& c : t)
                if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
            return t;
        };
        const auto alike = std::find_if(view.files.begin(), view.files.end(), [&](const ViewFile& f) { return fold(f.path) == fold(view.page); });
        view.problems.push_back(label(view) + " : sa page, " + where(view) + "/" + view.page + ", n'existe pas" +
                                (alike != view.files.end() ? " ; le dossier contient « " + alike->path + " », et les noms se comparent à la lettre près, majuscules comprises." : "."));
    } else {
        if (view.page != "index.html" && std::any_of(view.files.begin(), view.files.end(), [](const ViewFile& f) { return f.path == "index.html"; }))
            view.remarks.push_back(where(view) + "/index.html : le programme sert « " + view.page + " », la page de la vue, à cette adresse. Ce fichier-ci n'est pas servi.");
        // Le cœur ne lit pas le HTML ; mais une page qui ne nomme nulle part filaire.js ne se présentera pas au programme, qui
        // l'attendrait en vain.
        std::string html;
        if (readFile(view.dir / toPath(view.page), html) && html.find("filaire.js") == std::string::npos)
            view.remarks.push_back(where(view) + "/" + view.page + " ne charge pas filaire.js (<script src=\"filaire.js\"></script>) : le programme attendrait en vain que sa page "
                                   "se présente, et s'arrêterait au bout d'une minute.");
    }
}

// Une vue dessinée : ce que ses décors nomment se trouve dans son dossier.
void checkDrawn(View& view)
{
    const auto has = [&](const std::string& path) { return std::any_of(view.files.begin(), view.files.end(), [&](const ViewFile& f) { return f.path == path; }); };
    // La page est celle que le programme dessine : un index.html resté dans le dossier n'est pas servi. Une fenêtre de
    // bureau n'a pas de page du tout.
    if (has("index.html"))
        view.remarks.push_back(where(view) + "/index.html : la vue est dessinée, et " +
                               (viewDesktop(view) ? "sa fenêtre de bureau la dessine sans page. Ce fichier-ci ne sert pas."
                                                  : "le programme sert à cette adresse la page qui la dessine. Ce fichier-ci n'est pas servi."));
    for (const ViewItem& item : view.items) {
        if (item.kind != "image") continue;
        const std::vector<std::string> pictures = picturesOf(item.data);
        if (pictures.empty()) view.remarks.push_back(label(view) + " : l'image « " + item.id + " » ne nomme pas son fichier (« src »).");
        for (const std::string& src : pictures)
            if (!has(src)) view.remarks.push_back(label(view) + " : l'image « " + item.id + " » nomme « " + src + " », qui n'est pas dans le dossier de la vue, " + where(view) + ".");
    }
    // La page d'un cadre web : un fichier de la vue, que le programme emporte ; sinon du dossier d'où il part, celui du projet quand
    // Filaire le lance. Un chemin entier est celui du poste où il tournera.
    for (const ViewItem& item : view.items) {
        std::string page;
        if (item.kind != kWebKind || frame::kindOf(item.data["url"].asString(), page) != frame::Kind::File) continue;
        std::replace(page.begin(), page.end(), '\\', '/');
        while (startsWith(page, "./")) page.erase(0, 2);
        if (page.empty() || toPath(page).has_root_path() || startsWith(toLowerAscii(page), "file:")) continue;
        const auto found = [&](std::string name) {
            while (!name.empty() && name.back() == '/') name.pop_back();
            std::error_code ec;
            const fs::path there = view.dir.parent_path().parent_path() / toPath(name);
            return (has(name) && !viewKeepsName(name)) || has(name + "/index.html") || fs::is_regular_file(there, ec) || fs::is_regular_file(there / "index.html", ec);
        };
        // « aide/index.html#réglages » : ce qui suit va avec l'adresse, à moins que le fichier ne s'appelle ainsi.
        bool there = found(page);
        std::string plain = page;
        for (std::size_t cut = page.find_last_of("#?"); !there && cut != std::string::npos && cut > 0; cut = page.find_last_of("#?", cut - 1)) {
            plain = trim(page.substr(0, cut));
            there = found(plain);
        }
        if (there) continue;
        view.remarks.push_back(label(view) + " : le cadre web « " + item.id + " » nomme « " + page + " », " +
                               (has(plain) ? "un nom que la page du programme garde pour elle. Rangez ce fichier dans un sous-dossier de la vue, ou donnez-lui un autre nom."
                                           : "qui n'est ni dans le dossier de la vue, " + where(view) + ", ni dans celui du projet."));
    }
    // Un bouton, un article de menu qui ouvre une fenêtre : la vue l'a-t-elle ?
    const auto opens = [&](const std::string& to) {
        return to == kPopupClose || std::any_of(view.items.begin(), view.items.end(), [&](const ViewItem& item) { return item.kind == kPopupKind && "#" + item.id == to; });
    };
    // Ce qui mène d'un écran à l'autre : il lui faut des écrans, et un bouton dit où il mène.
    for (const ViewItem& item : view.items) {
        if (!movesScreen(item.kind)) continue;
        const std::string said = label(view) + (item.kind == "nav" ? " : la barre d'écrans « " : " : le bouton d'écran « ") + item.id + " »";
        if (const std::string to = item.data["to"].asString(); item.kind == "goto" && movesPopup(to)) {
            if (!opens(to)) view.remarks.push_back(said + " ouvre « " + to.substr(1) + " », une fenêtre que la vue n'a pas : il ne fait rien.");
            continue;
        }
        if (view.screens.empty()) {
            view.remarks.push_back(said + (item.kind == "nav" ? " n'a rien à montrer" : " ne mène nulle part") + " : la vue n'a pas d'écrans. Ajoutez-en dans l'éditeur de la vue.");
            continue;
        }
        if (item.kind != "goto") continue;
        const std::string to = item.data["to"].asString();
        if (to.empty())
            view.remarks.push_back(said + " ne dit pas où il mène (« to ») : le nom d'un écran, « +1 » pour le suivant, « -1 » pour le précédent, « # » et le nom d'une fenêtre pour "
                                          "l'ouvrir, « !close » pour fermer celle où il est.");
        else if (to != "+1" && to != "-1" && !hasScreen(view, to)) view.remarks.push_back(said + " mène à « " + to + " », un écran que la vue n'a pas : il ne fait rien.");
    }
    // Un article de menu qui mène à un écran (« to ») : de même. Dans la fenêtre, il suit la règle d'un bouton d'écran :
    // celui qui ne mène nulle part est grisé (startScreens, web/js/vue.js).
    for (const ViewItem& item : view.items) {
        if (item.kind != "menu") continue;
        const auto check = [&](const Json& ej) {
            const std::string to = ej["to"].asString();
            if (to.empty()) return;
            const std::string said = label(view) + " : l'article « " + ej["id"].asString() + " » de la barre de menus « " + item.id + " »";
            if (movesPopup(to)) {
                if (!opens(to)) view.remarks.push_back(said + " ouvre « " + to.substr(1) + " », une fenêtre que la vue n'a pas : il est grisé, et ne se choisit pas.");
            } else if (view.screens.empty()) view.remarks.push_back(said + " mène à « " + to + " » (« to »), et la vue n'a pas d'écrans : il n'y mène pas.");
            else if (to != "+1" && to != "-1" && !hasScreen(view, to)) view.remarks.push_back(said + " mène à « " + to + " », un écran que la vue n'a pas : il est grisé, et ne se choisit pas.");
        };
        for (const Json& mj : item.data["menus"].items()) {
            check(mj);
            for (const Json& aj : mj["items"].items()) check(aj);
        }
    }
}

// Une image que la fenêtre de bureau sait lire, d'après son nom.
bool desktopReads(const std::string& path)
{
    const std::string lower = toLowerAscii(path);
    return std::any_of(std::begin(kDesktopImages), std::end(kDesktopImages), [&](const char* ext) { return endsWith(lower, ext); });
}

// Une fenêtre de bureau : le programme la dessine lui-même d'après les éléments de la vue. Ce qui ne vit que dans un
// navigateur n'y est pas — une page écrite à la main, la feuille de style et le script de l'utilisateur, un bloc de HTML,
// une image que le runtime ne décode pas. Et, quand il y en a, ce que cette fenêtre ne dessine pas encore : une forme, qu'elle
// remplace (desktopStandIn) ; un réglage d'un élément, qu'elle laisse (desktopSkips).
void checkDesktop(View& view)
{
    if (!view.drawn()) {
        // Sans page ni éléments, checkPage l'a déjà dit.
        if (!view.page.empty())
            view.problems.push_back(label(view) + " demande une fenêtre de bureau, que le programme dessine lui-même d'après les éléments de la vue : sa page écrite à la main, « " +
                                    view.page + " », ne s'y montre pas. Choisissez la fenêtre du navigateur dans la fiche de la vue, ou dessinez la vue.");
        return;
    }
    const auto has = [&](const std::string& path) { return std::any_of(view.files.begin(), view.files.end(), [&](const ViewFile& f) { return f.path == path; }); };
    if (has(kOwnStyle))
        view.remarks.push_back(where(view) + "/" + kOwnStyle + " : la fenêtre de bureau n'a pas de navigateur, cette feuille de style ne s'y applique pas.");
    if (has(kOwnScript))
        view.remarks.push_back(where(view) + "/" + kOwnScript + " : la fenêtre de bureau n'a pas de navigateur, ce script ne s'y exécute pas.");
    for (const ViewItem& item : view.items) {
        if (item.kind == "html")
            view.remarks.push_back(label(view) + " : le bloc de HTML « " + item.id + " » ne se dessine pas dans une fenêtre de bureau, qui n'a pas de navigateur. Un cadre vide tient sa place.");
        else if (item.kind == kWebKind)
            view.remarks.push_back(label(view) + " : le cadre web « " + item.id + " » ne montre pas sa page dans une fenêtre de bureau, qui n'a pas de navigateur. Il montre son nom, et un bouton "
                                   "qui l'ouvre dans celui du poste.");
        else if (!desktopDraws(item.kind)) {
            // La forme qui la remplace, nommée comme dans la palette : un champ qu'on ne règle pas est un afficheur.
            const std::string other = desktopStandIn(item.kind);
            view.remarks.push_back(label(view) + " : « " + item.id + " », " + viewKindName(item.kind) + " : la fenêtre de bureau ne dessine pas encore cette forme. Elle montre à sa "
                                   "place " + (other.empty() ? std::string("la forme d'office de sa variable ; sans variable, un cadre vide.")
                                                             : drawnKindName(other, !onlyShows(item.kind)) + "."));
        } else if (const std::vector<std::string> skips = desktopSkips(item.kind, item.data); !skips.empty()) {
            std::string said;
            for (std::size_t k = 0; k < skips.size(); ++k)
                said += std::string(k == 0 ? "" : k + 1 == skips.size() ? " et " : ", ") + "« " + elementTable().json["keys"][skips[k]]["name"].asString(skips[k]) + " »";
            view.remarks.push_back(label(view) + " : « " + item.id + " », " + viewKindName(item.kind) + " : la fenêtre de bureau ne dessine pas encore " +
                                   (skips.size() == 1 ? "son réglage " + said + ". Elle montre l'élément sans lui." : "ses réglages " + said + ". Elle montre l'élément sans eux."));
        }
        for (const std::string& src : picturesOf(item.data)) {
            if (!has(src) || desktopReads(src)) continue;
            view.remarks.push_back(label(view) + " : l'image « " + item.id + " » (« " + src + " ») ne se dessine pas dans une fenêtre de bureau, qui lit les images PNG, BMP et JPEG. "
                                   "Un cadre vide tient sa place.");
        }
    }
}

}  // namespace

bool viewDesktop(const View& view)
{
    return view.window["kind"].asString() == "desktop";
}

bool viewDesktopImages(const View& view)
{
    const auto has = [&](const std::string& path) { return std::any_of(view.files.begin(), view.files.end(), [&](const ViewFile& f) { return f.path == path; }); };
    if (has(kIcon)) return true;
    for (const ViewItem& item : view.items) {
        const std::vector<std::string> pictures = picturesOf(item.data);
        if (std::any_of(pictures.begin(), pictures.end(), [&](const std::string& src) { return desktopReads(src) && has(src); })) return true;
    }
    return false;
}

const std::vector<std::string>& windowCallbacks()
{
    static const std::vector<std::string> keys = [] {
        std::vector<std::string> list{"onClose"};
        for (const IhmGesture& gesture : ihmGestures())
            if (gesture.window) list.push_back(gesture.key);
        return list;
    }();
    return keys;
}

View loadView(const fs::path& projectDir, const std::string& name, const Json* given, bool code)
{
    View view;
    view.name = name;
    view.code = code;
    view.window = readWindow(Json());
    if (!isViewName(name)) {
        view.problems.push_back("project.json : « " + name + " » ne convient pas au nom d'une vue (des lettres sans accent, des chiffres, « - » et « _ », quarante au plus).");
        return view;
    }
    view.dir = projectDir / kIhmDir / toPath(name);
    std::error_code ec;
    if (!fs::is_directory(view.dir, ec)) {
        view.problems.push_back(label(view) + " : son dossier, " + where(view) + ", n'existe pas dans le projet.");
        return view;
    }
    const std::string model = where(view) + "/" + kViewFile;
    Json j;
    if (given) {
        j = *given;
    } else {
        std::string text;
        if (!readFile(view.dir / kViewFile, text)) {
            view.problems.push_back(label(view) + " : son modèle, " + model + ", n'existe pas ou ne se lit pas.");
            return view;
        }
        view.digest = contentDigest(text);
        try {
            j = Json::parse(text);
        } catch (const JsonError& e) {
            view.problems.push_back(model + " : " + e.what());
            return view;
        }
    }
    if (!j.isObject()) {
        view.problems.push_back(model + " : un objet JSON est attendu.");
        return view;
    }
    view.format = j["format"].asInt(1);
    if (view.format > kViewFormat) {
        view.problems.push_back(model + " : format plus récent que cette version de l'outil.");
        return view;
    }
    // Sans la table des éléments, aucun élément ne se reconnaît : mieux vaut le dire que les écarter tous.
    if (j["items"].isArray() && !elementTable().problem.empty()) {
        view.problems.push_back(model + " : " + elementTable().problem);
        return view;
    }
    readModel(view, j, model);
    listFiles(view);
    if (view.drawn()) checkDrawn(view);
    else checkPage(view, model);
    if (viewDesktop(view)) checkDesktop(view);
    return view;
}

Drawing readDrawing(const Json& items, const std::string& said)
{
    Drawing out;
    View view;
    view.hasItems = true;
    if (!elementTable().problem.empty()) view.problems.push_back(elementTable().problem);
    else readItems(view, items, said);
    const Json model = viewModel(view);
    out.items = model["items"];
    out.format = model["format"].asInt();
    out.remarks = view.remarks;
    out.problems = view.problems;
    return out;
}

Json viewModel(const View& view)
{
    Json j = Json::object();
    // Le plus petit format qui le décrit : celui où arrive ce qu'une version d'avant ne connaît pas, et qu'elle écarterait
    // en lisant — des écrans, ou de quoi passer de l'un à l'autre (3), un cadran, un réservoir (4)…
    int format = view.hasItems ? 2 : 1;
    if (!view.screens.empty()) format = 3;
    for (const ViewItem& item : view.items) format = (std::max)(format, kindSince(item.kind));
    for (const ViewItem& item : view.items) {
        forEachCallback(item.data, [&](const std::string& key, const std::string&) {
            int since = kViewCallbacks;
            for (const IhmGesture& gesture : ihmGestures())
                if (key == gesture.key) since = *gesture.form ? (std::max)(kViewInside, kindSince(gesture.form)) : kViewGestures;
            format = (std::max)(format, since);
        });
        // Un bouton, un article qui ouvre une fenêtre, ou qui referme la sienne : une version d'avant y lirait un écran.
        const auto moves = [&](const Json& said) {
            if (movesPopup(said["to"].asString())) format = (std::max)(format, kViewPopups);
            if (item.kind == "menu" && !said[kPanelOn].isNull()) format = (std::max)(format, kViewCode);
        };
        if (item.data.has("rules")) format = (std::max)(format, kViewRules);
        if (item.kind == "goto") moves(item.data);
        for (const Json& menu : item.kind == "menu" ? item.data["menus"].items() : std::vector<Json>()) {
            moves(menu);
            for (const Json& article : menu["items"].items()) moves(article);
        }
        // La valeur d'un élément, que dit la vue d'un projet textuel.
        for (const char* key : kCodeKeys)
            if (!item.data[key].isNull()) format = (std::max)(format, kViewCode);
    }
    for (const std::string& key : windowCallbacks())
        if (!view.window[key].isNull()) format = (std::max)(format, kViewCode);
    j.set("format", Json(format));
    j.set("window", view.window);
    if (!view.page.empty()) j.set("page", Json(view.page));
    if (!view.screens.empty()) {
        Json list = Json::array();
        for (const ViewScreen& screen : view.screens) {
            Json sj = Json::object();
            sj.set("id", Json(screen.id));
            if (!screen.title.empty()) sj.set("title", Json(screen.title));
            list.push(sj);
        }
        j.set("screens", list);
    }
    if (view.hasItems) {
        Json items = Json::array();
        for (const ViewItem& item : view.items) items.push(item.data);
        j.set("items", items);
    }
    if (!view.vars.empty()) {
        Json vars = Json::array();
        for (const ViewVar& vv : view.vars) {
            Json vj = Json::object();
            vj.set("var", Json(vv.var));
            if (!vv.role.empty()) vj.set("role", Json(vv.role));
            vars.push(vj);
        }
        j.set("vars", vars);
    }
    return j;
}

std::string viewText(const View& view)
{
    const Json j = viewModel(view);
    std::string s = "{\n  \"format\": " + std::to_string(j["format"].asInt(1)) + ",\n  \"window\": " + j["window"].dumpInline();
    if (j.has("page")) s += ",\n  \"page\": " + Json::quote(view.page);
    for (const char* key : {"screens", "items", "vars"}) {
        if (!j.has(key)) continue;
        s += std::string(",\n  \"") + key + "\": [";
        const std::vector<Json>& list = j[key].items();
        for (std::size_t k = 0; k < list.size(); ++k) s += (k ? ",\n    " : "\n    ") + list[k].dumpInline();
        s += list.empty() ? "]" : "\n  ]";
    }
    return s + "\n}\n";
}

namespace {

// Les valeurs d'un type se rangent-elles en lignes et en colonnes (tableKind, web/js/table.js) ? Celles d'un tableau à une
// ou deux dimensions, d'une matrice, d'un dictionnaire.
bool hasLines(Type t) { return isDict(t) || (t.base == Base::Matrix && t.rank == 0) || t.rank == 1 || t.rank == 2; }

// Les graphes qui conviennent à un type, celui d'office en premier (plotStyles et shapeOf, web/js/plot.js). Un cluster se
// trace d'après ses champs : un signal (un seul tableau de nombres, et un pas nommé « dt », « dx » ou « pas »), des
// abscisses et des ordonnées (deux tableaux de nombres), un point (deux nombres).
std::vector<std::string> plotForms(Type t, const ProjectAnalysis& analysis)
{
    if (isDict(t)) return {};
    if (isRealBase(t.base)) {
        if (t.rank == 0) return {"chart"};
        if (t.rank == 1) return {"graph"};
        if (t.rank == 2) return {"graph", "xy"};
        return {};
    }
    if (t.base == Base::Matrix) {
        if (t.rank == 0) return {"graph", "xy"};
        return {};
    }
    if (t.base == Base::Complex) {
        if (t.rank == 1) return {"xy", "graph"};
        if (t.rank == 2) return {"xy"};
        return {};
    }
    const TypeInfo* info = t.base == Base::Cluster ? analysis.findType(t) : nullptr;
    if (!info) return {};
    std::size_t arrays = 0;
    std::size_t numbers = 0;
    bool step = false;
    for (const FieldInfo& f : info->fields) {
        if (!isRealBase(f.type.base) || isDict(f.type)) continue;
        if (f.type.rank == 1) ++arrays;
        if (f.type.rank != 0) continue;
        ++numbers;
        const std::string name = toLowerAscii(trim(f.name));
        step = step || name == "dt" || name == "dx" || name == "pas";
    }
    if (arrays == 1 && step) {
        if (t.rank <= 1) return {"graph"};   // un signal
        return {};
    }
    if (info->fields.size() == 2 && arrays == 2) {
        if (t.rank <= 1) return {"xy"};      // des abscisses et des ordonnées
        return {};
    }
    if (info->fields.size() == 2 && numbers == 2 && t.rank == 1) return {"xy"};   // des points
    return {};
}

}  // namespace

std::vector<std::string> viewForms(Type t, bool control, const ProjectAnalysis& analysis)
{
    // La ligne de la table pour ce type : ses formes selon le rôle, chacune [identifiant, nom] ; s'il peut être un
    // tableur, quand ses valeurs se rangent en lignes ; et si un indicateur de ce type peut être un graphe, quand elles se
    // tracent.
    const Json& fit = elementTable().json["fits"][fitClass(t, control)];
    std::vector<std::string> forms;
    for (const Json& line : fit[control ? "control" : "indicator"].items()) forms.push_back(line.at(0).asString());
    if (fit["tables"].asBool() && hasLines(t)) forms.push_back("table");
    if (!control && fit["plots"].asBool())
        for (const std::string& plot : plotForms(t, analysis)) forms.push_back(plot);
    return forms;
}

ViewLinks viewLinks(const Project& project, const ProjectAnalysis& analysis)
{
    ViewLinks links;
    if (!project.hasView() || project.isLibrary()) return links;
    const View& view = project.view;
    links.errors = view.problems;
    links.warnings = view.remarks;
    const auto vi = analysis.vis.find(project.mainVi);
    if (vi == analysis.vis.end() || !project.vis.count(project.mainVi)) return links;   // pas de VI principal : l'analyse le dit déjà
    const ViAnalysis& va = vi->second;
    const std::string main = "le VI principal « " + project.mainVi + " »";
    const std::string ofMain = "du VI principal « " + project.mainVi + " »";

    // Comme sur une face-avant : une entrée est une commande, une sortie un indicateur.
    for (const auto& kv : va.vars) {
        const VarInfo& v = kv.second;
        if (!onPanel(v.type)) continue;
        if (v.scope == "in" || v.scope == kScopeInOut) links.bound[v.id] = true;
        else if (v.scope == "out") links.bound[v.id] = false;
    }
    // Une variable que la vue nomme : par son identifiant, sinon par son nom ; une variable du VI principal d'abord, sinon
    // une variable globale du projet. (Dans un VI, deux variables ne portent pas le même nom, et aucune celui d'une globale
    // du projet : l'analyse le refuse.)
    const auto find = [&](const std::string& said, std::string& why) -> const VarInfo* {
        if (const auto it = va.vars.find(said); it != va.vars.end() && it->second.scope != "global") return &it->second;
        for (const auto& kv : va.vars)
            if (kv.second.name == said && kv.second.scope != "global") return &kv.second;
        const VarInfo* global = nullptr;
        if (const auto it = analysis.globals.find(said); it != analysis.globals.end()) global = &it->second;
        for (const auto& kv : analysis.globals)
            if (!global && kv.second.name == said) global = &kv.second;
        if (!global) {
            // Un projet sans variable globale : le message est celui d'avant qu'une vue puisse en lier.
            why = main + " n'a pas de variable « " + said + " »" +
                  (analysis.globals.empty() ? " (ni de ce nom, ni de cet identifiant)." : ", et le projet n'a pas de variable globale de ce nom (ni de cet identifiant).");
            return nullptr;
        }
        // Son identifiant est aussi celui d'une variable du VI principal (des fichiers écrits à la main) : la fenêtre ne les
        // distinguerait pas.
        if (project.vis.at(project.mainVi).findVariable(global->id)) {
            why = "l'identifiant de cette variable globale (« " + global->id + " ») est aussi celui d'une variable " + ofMain + " : la fenêtre ne les distinguerait pas.";
            return nullptr;
        }
        return global;
    };
    // Une variable locale, une variable globale : son rôle est celui que la vue lui donne. Une constante ne se règle pas.
    const auto chosen = [](const VarInfo& v) { return v.scope == "local" || v.scope == "global"; };
    const auto bind = [&](const VarInfo& v, bool control) { (v.scope == "global" ? links.globals : links.bound)[v.id] = control; };
    const auto controlOf = [&](const VarInfo& v) {
        const std::map<std::string, bool>& where = v.scope == "global" ? links.globals : links.bound;
        const auto it = where.find(v.id);
        return it != where.end() && it->second;
    };
    std::map<std::string, std::string> roles;   // le rôle que la vue a déjà donné à une variable, par identifiant
    for (const ViewVar& vv : view.vars) {
        std::string why;
        const VarInfo* v = find(vv.var, why);
        if (!v) {
            links.errors.push_back(label(view) + " lie « " + vv.var + " » : " + why);
            continue;
        }
        if (!onPanel(v->type)) {
            links.errors.push_back(label(view) + " lie « " + v->name + " » (" + typeLabel(v->type) + ") : ce type ne se montre pas sur une IHM.");
            continue;
        }
        const bool free = chosen(*v);
        const bool control = free ? vv.role == "control" && !v->constant : v->scope != "out";
        if (!free && !vv.role.empty() && (vv.role == "control") != control) {
            links.errors.push_back(label(view) + " donne à « " + v->name + " » le rôle " + (vv.role == "control" ? "d'une commande (« control »)" : "d'un indicateur (« indicator »)") +
                                   ", mais c'est " + scopeWord(v->scope) + " " + ofMain + " : " +
                                   (control ? "la page la règle, c'est une commande." : "le diagramme l'écrit, c'est un indicateur."));
            continue;
        }
        const std::string role = control ? "control" : "indicator";
        if (const auto known = roles.find(v->id); known != roles.end()) {
            if (known->second != role)
                links.errors.push_back(label(view) + " nomme deux fois « " + v->name + " », une fois en commande et une fois en indicateur.");
            continue;
        }
        roles[v->id] = role;
        bind(*v, control);
    }
    // Les éléments d'une vue dessinée : chacun montre une variable, sous une forme qui convient à son type et à son rôle.
    if (view.drawn()) {
        for (const ViewItem& item : view.items) {
            if (isViewDecor(item.kind)) continue;
            const std::string said = label(view) + " : l'élément « " + item.id + " » (" + viewKindName(item.kind) + ")";
            if (item.var.empty()) {
                // Une horloge vit sans variable : elle montre l'heure du poste. Un cadre web, la page de sa fiche.
                if (item.kind == kWebKind) {
                    if (trim(item.data["url"].asString()).empty()) links.warnings.push_back(said + " ne nomme aucune page, et n'est lié à aucune variable qui en dise une : il reste vide.");
                } else if (!kindLine(item.kind)["alone"].asBool(false)) {
                    links.warnings.push_back(said + " n'est lié à aucune variable : il est dessiné, et ne fait rien.");
                }
                continue;
            }
            std::string why;
            const VarInfo* v = find(item.var, why);
            if (!v) {
                links.errors.push_back(said + " montre « " + item.var + " » : " + why);
                continue;
            }
            if (!onPanel(v->type)) {
                links.errors.push_back(said + " montre « " + v->name + " » (" + typeLabel(v->type) + ") : ce type ne se montre pas sur une IHM.");
                continue;
            }
            const std::string wanted = item.data["role"].asString();
            const bool free = chosen(*v);
            const bool control = free ? wanted == "control" && !v->constant : v->scope != "out";
            if (!free && !wanted.empty() && (wanted == "control") != control) {
                links.errors.push_back(said + " donne à « " + v->name + " » le rôle " + (wanted == "control" ? "d'une commande (« control »)" : "d'un indicateur (« indicator »)") +
                                       ", mais c'est " + scopeWord(v->scope) + " " + ofMain + " : " +
                                       (control ? "la page la règle, c'est une commande." : "le diagramme l'écrit, c'est un indicateur."));
                continue;
            }
            const std::string role = control ? "control" : "indicator";
            if (const auto known = roles.find(v->id); known != roles.end() && known->second != role) {
                links.errors.push_back(label(view) + " montre « " + v->name + " » une fois en commande et une fois en indicateur (l'élément « " + item.id +
                                       " ») : une variable " + (v->scope == "global" ? "globale" : "locale") + " n'a qu'un rôle.");
                continue;
            }
            if (free) roles[v->id] = role;
            bind(*v, control);
            links.shown[item.id] = v->id;
            // Un bouton armé revient à faux à la première lecture : sur une globale, que plusieurs VI lisent, il commute.
            if (const std::string action = item.data["action"].asString(); v->scope == "global" && control && v->type == Type::Bool && startsWith(action, "latch"))
                links.warnings.push_back(said + " arme un bouton (« " + action + " ») sur la variable globale « " + v->name +
                                         " » : sur une globale, un bouton commute — plusieurs VI la lisent, et le premier désarmerait le bouton pour les autres. "
                                         "Choisissez une action de commutation.");
            // Sa forme ne convient plus à la variable (son type a changé, ou son rôle) : la page le dessine sous la forme
            // d'office, comme une face-avant, et on le dit.
            const std::vector<std::string> forms = viewForms(v->type, control, analysis);
            if (!forms.empty() && std::find(forms.begin(), forms.end(), item.kind) == forms.end())
                links.warnings.push_back(said + " ne convient pas à « " + v->name + " » (" + typeLabel(v->type) + (control ? ", une commande" : ", un indicateur") +
                                         ") : il est dessiné comme " + drawnKindName(forms.front(), control) + ". Choisissez sa forme dans l'éditeur de la vue.");
        }
    }
    // Ce qu'un graphe trace en plus de sa variable (« more ») : d'autres indicateurs, du VI principal ou parmi les globales,
    // liés eux aussi. D'un arbre : le tableau de textes qui donne ses branches, un chemin par branche — un seul, et une
    // commande aussi. Les rôles sont connus : tous les éléments sont passés.
    if (view.drawn()) {
        for (const ViewItem& item : view.items) {
            const auto shown = links.shown.find(item.id);
            if (shown == links.shown.end() || !item.data["more"].isArray()) continue;
            const std::string said = label(view) + " : l'élément « " + item.id + " » (" + viewKindName(item.kind) + ")";
            std::vector<std::string>& more = links.more[item.id];
            for (const Json& mj : item.data["more"].items()) {
                const std::string name = mj.asString();
                std::string why;
                const VarInfo* v = name.empty() ? nullptr : find(name, why);
                const bool tree = item.kind == "tree";
                if (!v) {
                    if (!name.empty()) links.errors.push_back(said + (tree ? " prend ses branches de « " : " trace aussi « ") + name + " » : " + why);
                    continue;
                }
                const auto role = roles.find(v->id);
                const bool control = chosen(*v) ? (role != roles.end() && role->second == "control") : v->scope != "out";
                if (tree) {
                    if (v->type.base != Base::String || v->type.rank != 1) {
                        links.warnings.push_back(said + " prend ses branches de « " + v->name + " » (" + typeLabel(v->type) +
                                                 ") : il faut un tableau de textes, un chemin par branche (« Moteur/Vitesse »). Ce réglage est ignoré.");
                        continue;
                    }
                    if (!more.empty()) continue;
                    if (chosen(*v) && role == roles.end()) roles[v->id] = "indicator";
                    bind(*v, control);
                    more.push_back(v->id);
                    continue;
                }
                if (control || !onPanel(v->type) || v->id == shown->second) {
                    if (v->id != shown->second)
                        links.warnings.push_back(said + " trace aussi « " + v->name + " », qui n'est pas un indicateur : un graphe trace ce que le diagramme écrit. Cette courbe est ignorée.");
                    continue;
                }
                if (chosen(*v)) roles[v->id] = "indicator";
                bind(*v, false);
                if (std::find(more.begin(), more.end(), v->id) == more.end()) more.push_back(v->id);
            }
        }
    }
    // L'écran montré : une variable le dit, comme un élément montre la sienne — un nombre, le rang de l'écran à partir de
    // 0, ou un texte, son nom. Une commande : la fenêtre la règle quand on y change d'écran, et le diagramme peut l'écrire ;
    // un indicateur : seul le diagramme change l'écran. Une variable locale, une variable globale a le rôle que la vue lui
    // donne déjà (un élément, « vars ») ; sinon c'est un indicateur.
    const std::string screen = view.screens.empty() ? std::string() : view.window["screen"].asString();
    if (!screen.empty()) {
        std::string why;
        const VarInfo* v = find(screen, why);
        const std::string said = "L'écran montré par l'IHM « " + view.name + " » (« screen » : « " + screen + " »)";
        if (!v) {
            links.errors.push_back(said + " : " + why);
        } else if (!(isNumeric(v->type) || v->type == Type::String)) {
            links.errors.push_back(said + " : « " + v->name + " » (" + typeLabel(v->type) + ") ne dit pas un écran. Il faut un nombre, le rang de l'écran à partir de 0, ou un texte, son nom.");
        } else {
            const auto role = roles.find(v->id);
            const bool control = chosen(*v) ? (role != roles.end() && role->second == "control" && !v->constant) : v->scope != "out";
            bind(*v, control);
            links.screen = v->id;
        }
    }
    // L'onglet montré par des onglets (« tabs », « var ») : une variable le dit de même — un nombre, le rang de l'onglet à
    // partir de 0, ou un texte, son nom —, avec les mêmes rôles.
    if (view.drawn()) {
        for (const ViewItem& item : view.items) {
            if (item.kind != "tabs" || item.var.empty()) continue;
            std::string why;
            const VarInfo* v = find(item.var, why);
            const std::string said = label(view) + " : l'onglet montré par « " + item.id + " » (« var » : « " + item.var + " »)";
            if (!v) {
                links.errors.push_back(said + " : " + why);
            } else if (!(isNumeric(v->type) || v->type == Type::String)) {
                links.errors.push_back(said + " : « " + v->name + " » (" + typeLabel(v->type) + ") ne dit pas un onglet. Il faut un nombre, le rang de l'onglet à partir de 0, ou un texte, son nom.");
            } else {
                const auto role = roles.find(v->id);
                const bool control = chosen(*v) ? (role != roles.end() && role->second == "control" && !v->constant) : v->scope != "out";
                bind(*v, control);
                links.paged[item.id] = v->id;
            }
        }
    }
    // L'article choisi dans une barre de menus (« menu », « var ») : une commande de texte en reçoit le nom. C'est la
    // fenêtre qui l'écrit : une variable locale ou globale est liée en commande (un élément, « vars »).
    if (view.drawn()) {
        for (const ViewItem& item : view.items) {
            if (item.kind != "menu" || item.var.empty()) continue;
            std::string why;
            const VarInfo* v = find(item.var, why);
            const std::string said = label(view) + " : l'article choisi dans la barre de menus « " + item.id + " » (« var » : « " + item.var + " »)";
            if (!v) {
                links.errors.push_back(said + " : " + why);
                continue;
            }
            if (v->type != Type::String) {
                links.errors.push_back(said + " : « " + v->name + " » (" + typeLabel(v->type) + ") ne reçoit pas le nom d'un article. Il faut un texte.");
                continue;
            }
            const auto role = roles.find(v->id);
            const bool control = chosen(*v) ? (role != roles.end() && role->second == "control" && !v->constant) : v->scope != "out";
            if (!control) {
                links.errors.push_back(said + " : « " + v->name + " » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. " +
                                       (chosen(*v) && !v->constant ? "Liez-la en commande (un élément qui la règle, ou « vars »)." : "Il faut une commande."));
                continue;
            }
            bind(*v, true);
            links.picked[item.id] = v->id;
        }
    }
    // Ce qui suit une valeur (« rules », ihmrules.h) : la variable de chaque règle, que la fenêtre reçoit comme si un élément la
    // montrait. Elle garde le rôle qu'elle a déjà ; sinon c'est un indicateur.
    if (view.drawn()) {
        for (const ViewItem& item : view.items) {
            Json rules = Json::array();
            const Json given = programRules(item.data["rules"]);
            for (Json rule : given.items()) {
                IhmKey key;
                ihmKey(rule["key"].asString(), key);
                std::string why;
                const VarInfo* v = find(rule["var"].asString(), why);
                const std::string said = label(view) + " : « " + key.name + " » de l'élément « " + item.id + " » suit « " + (v ? v->name : rule["var"].asString()) + " »";
                if (!v) {
                    links.errors.push_back(said + " : " + why);
                    continue;
                }
                if (!ruleFollows(v->type)) {
                    links.errors.push_back(said + " (" + typeLabel(v->type) + ") : un réglage suit un booléen, un nombre, un texte ou une énumération.");
                    continue;
                }
                if (rule["map"].size() > 0 && !ruleSays(rule["map"], v->type))
                    links.warnings.push_back(said + " (" + typeLabel(v->type) + "), et aucune de ses lignes ne dit une valeur de ce type : il garde le réglage de sa fiche.");
                const std::map<std::string, bool>& where = v->scope == "global" ? links.globals : links.bound;
                if (!where.count(v->id)) bind(*v, !chosen(*v) && v->scope != "out");
                rule.set("var", Json(v->id));
                rules.push(rule);
            }
            if (rules.size() > 0) links.rules[item.id] = rules;
        }
    }
    // Ce qu'une vue ne dit que dans un projet textuel (codeui.h) : la fenêtre, un article de menu n'appellent pas de VI.
    std::string alone;
    for (const std::string& key : windowCallbacks())
        if (alone.empty() && !view.window[key].isNull()) alone = view.window[key].asString();
    for (const ViewItem& item : view.items)
        for (const Json& menu : item.kind == "menu" ? item.data["menus"].items() : std::vector<Json>()) {
            if (alone.empty()) alone = menu[kPanelOn].asString();
            for (const Json& article : menu["items"].items())
                if (alone.empty()) alone = article[kPanelOn].asString();
        }
    if (!alone.empty())
        links.warnings.push_back(label(view) + " nomme « " + alone + " », une fonction que la fenêtre ou un article de menu appellerait dans un projet textuel. Dans un projet à diagrammes, elle ne "
                                 "sert pas : le diagramme attend l'événement, ou l'élément a un VI de rappel.");
    // La commande d'arrêt : une commande booléenne parmi les variables liées.
    const std::string stop = view.window["stop"].asString();
    if (!stop.empty()) {
        std::string why;
        const VarInfo* v = find(stop, why);
        const std::string said = "La commande d'arrêt de l'IHM « " + view.name + " » (« stop » : « " + stop + " »)";
        if (v && controlOf(*v) && v->type == Type::Bool) links.stop = v->id;
        else if (v && v->scope == "global") links.errors.push_back(said + " n'est pas une commande booléenne de la vue : une variable globale se lie en commande par un élément, ou par « vars ».");
        else if (v) links.errors.push_back(said + " n'est pas une commande booléenne " + ofMain + ".");
        else links.errors.push_back(said + " : " + why);
    }
    // Une variable globale que la fenêtre règle, et que le diagramme écrit aussi : l'un défait ce que l'autre vient de faire.
    for (const auto& kv : links.globals) {
        if (!kv.second) continue;
        const std::string writer = globalWriter(analysis, project.mainVi, kv.first);
        if (!writer.empty())
            links.warnings.push_back(label(view) + " règle la variable globale « " + analysis.globals.at(kv.first).name + " », une commande, et le diagramme l'écrit (VI « " +
                                     writer + " ») : une écriture du diagramme remplace ce qu'on vient de régler dans la fenêtre, et un réglage fait entre une "
                                     "lecture et l'écriture qui la suit se perd. Liez-la en indicateur si seul le diagramme doit l'écrire.");
    }
    return links;
}

namespace {

// Ce que l'analyse dit de la vue du projet. Vrai si la vue se lit : « links » a alors ses liaisons.
bool checkViewLinks(const Project& project, ProjectAnalysis& result, ViewLinks& links)
{
    if (project.ihmKind.empty()) return false;
    const auto report = [&](const char* severity, const std::string& message) {
        Diagnostic d;
        d.severity = severity;
        d.message = message;
        result.diagnostics.push_back(d);
    };
    if (!project.hasView()) {
        report("error", "project.json : l'IHM « " + project.ihmKind + " » n'est pas connue de cette version de l'outil (« web », l'IHM du projet).");
        return false;
    }
    if (project.isLibrary()) {
        report("warning", "Le projet produit une bibliothèque, qui n'ouvre pas de fenêtre : son IHM « " + project.view.name + " » ne sert pas.");
        return false;
    }
    links = viewLinks(project, result);
    for (const std::string& e : links.errors) report("error", e);
    for (const std::string& w : links.warnings) report("warning", w);
    for (const auto& kv : links.globals) result.viewed.insert(kv.first);
    return true;
}

// Le script de la vue, ou l'un de ses blocs de HTML, donne-t-il cet ordre à une fenêtre (« open », « close », filaire.js ; before :
// son nom d'avant, « ouvrir », « fermer ») ? On ne sait pas laquelle : ce que fait un script ne se lit pas, et il suffit qu'il nomme
// l'ordre. Une fenêtre de bureau n'a ni l'un ni les autres.
bool pageOrders(const View& view, const char* order, const char* before)
{
    if (viewDesktop(view)) return false;
    // En mot entier : « closest » n'est pas l'ordre « close », ni « !close », où mène une balise (htmlLeads), qui ne ferme que la sienne.
    const auto names = [&](const std::string& text) {
        const std::string said = replaceAll(text, kPopupClose, "");
        return citesWord(said, order) || citesWord(said, before);
    };
    std::string script;
    if (std::any_of(view.files.begin(), view.files.end(), [](const ViewFile& f) { return f.path == kOwnScript; }) && readFile(view.dir / kOwnScript, script) && names(script))
        return true;
    return std::any_of(view.items.begin(), view.items.end(), [&](const ViewItem& item) { return item.kind == "html" && names(item.data["html"].asString()); });
}

// Où mènent les balises d'un bloc de HTML (« data-goto="#Settings" », ou « data-vers », son nom d'avant) : d'un clic, elles ouvrent une
// fenêtre ou ferment la leur.
std::vector<std::string> htmlLeads(const View& view, const ViewItem& item)
{
    std::vector<std::string> leads;
    if (item.kind != "html" || viewDesktop(view)) return leads;
    const std::string html = item.data["html"].asString();
    for (const std::string attribute : {"data-goto", "data-vers"})
        for (std::size_t at = html.find(attribute); at != std::string::npos; at = html.find(attribute, at + 1)) {
            const std::size_t from = html.find_first_not_of(" \t\r\n=\"'", at + attribute.size());
            if (from != std::string::npos) leads.push_back(html.substr(from, html.find_first_of(" \t\r\n\"'>", from) - from));
        }
    return leads;
}

// Les fenêtres de plus que rien n'ouvre : ni ouvertes au départ, ni par un bouton, un menu ou un bloc de HTML, ni par le diagramme
// (un nœud « Méthode » qui l'ouvre, un nœud « Propriétés » qui écrit « Ouverte »). Un nœud dont l'élément arrive sur un fil, le
// script de la vue peuvent ouvrir n'importe laquelle : rien n'est dit alors.
void checkPopups(const Project& project, ProjectAnalysis& result, bool view)
{
    const auto main = project.vis.find(project.mainVi);
    const bool face = !project.hasView() && main != project.vis.end() && main->second.ihm["on"].asBool(false);
    if (!(view && project.view.drawn()) && !face) return;
    std::set<std::string> opened;   // leurs identifiants
    bool any = false;
    for (const auto& kv : project.vis) {
        if (face && kv.first != project.mainVi) continue;   // un décor de la face-avant ne se vise que de son VI
        forEachNode(kv.second.diagram, [&](const Node& n) {
            const std::vector<Json>& items = n.props["items"].items();
            const bool opens = n.type == kNodeIhmCall ? n.props[kIhmCallMethod].asString() == "show"
                                                     : n.type == kNodeIhmProp && std::any_of(items.begin(), items.end(), [](const Json& item) { return item.asString() == "=shown"; });
            if (!opens) return;
            any = any || n.props[kIhmPropWired].asBool(false);
            opened.insert(n.props[face ? kIhmPropDecor : kIhmPropElement].asString());
        });
    }
    if (any) return;
    const auto never = [&](const std::string& id, const Json& data) { return !data["shown"].asBool(false) && !opened.count(id); };
    const auto warn = [&](const std::string& message, const std::string& vi, const std::string& element) {
        Diagnostic d;
        d.severity = "warning";
        d.vi = vi;
        d.message = message;
        d.element = element;
        result.diagnostics.push_back(d);
    };
    if (face) {
        for (const PanelItem& item : main->second.panel)
            if (!item.id.empty() && item.data["kind"].asString() == kPopupKind && never(item.id, item.data))
                warn("Rien n'ouvre la fenêtre « " + item.name + " » de la face-avant : elle n'est pas ouverte au départ, et le diagramme ne l'ouvre pas (nœud « Méthode », « Ouvrir la fenêtre »).",
                     project.mainVi, "d:" + item.id);
        return;
    }
    for (const std::string& id : viewShutPopups(project.view))
        if (!opened.count(id))
            warn(label(project.view) + " : rien n'ouvre la fenêtre « " + id + " ». Elle n'est pas ouverte au départ, et ni un bouton, ni un menu, ni le diagramme ne l'ouvre "
                                       "(nœud « Méthode », « Ouvrir la fenêtre »).",
                 std::string(), std::string());
}

}  // namespace

std::vector<std::string> viewShutPopups(const View& view)
{
    std::set<std::string> opened;
    for (const ViewItem& item : view.items) {
        const auto moves = [&](const Json& said) {
            if (const std::string to = said["to"].asString(); to != kPopupClose && movesPopup(to)) opened.insert(to.substr(1));
        };
        if (item.kind == "goto") moves(item.data);
        for (const Json& menu : item.kind == "menu" ? item.data["menus"].items() : std::vector<Json>()) {
            moves(menu);
            for (const Json& article : menu["items"].items()) moves(article);
        }
        for (const std::string& to : htmlLeads(view, item))
            if (movesPopup(to)) opened.insert(to.substr(1));
    }
    std::vector<std::string> shut;
    if (pageOrders(view, "open", "ouvrir")) return shut;
    for (const ViewItem& item : view.items)
        if (item.kind == kPopupKind && !item.data["shown"].asBool(false) && !opened.count(item.id)) shut.push_back(item.id);
    return shut;
}

void checkView(const Project& project, ProjectAnalysis& result)
{
    ViewLinks links;
    const bool read = checkViewLinks(project, result, links);
    checkIhmProps(project, result, read ? &links : nullptr);
    checkIhmGestures(project, result, read ? &links : nullptr);
    checkIhmCallbacks(project, result, read ? &links : nullptr);
    checkPopups(project, result, read);
}

// --- Les propriétés des éléments de l'IHM (format 47 des VI) ---

std::string faceDecorKind(const PanelItem& item)
{
    const std::string kind = item.data["kind"].asString();
    return kind == "text" || !kindLine(kind).isObject() ? "label" : kind;
}

namespace {

bool among(const std::vector<std::string>& list, const std::string& s)
{
    return std::find(list.begin(), list.end(), s) != list.end();
}

// Un VI vise un élément, ou une variable globale : la liste de ceux qui le font l'a, une fois, à sa place dans l'ordre.
void aimedIn(std::vector<std::string>& list, const std::string& vi)
{
    const auto at = std::lower_bound(list.begin(), list.end(), vi);
    if (at == list.end() || *at != vi) list.insert(at, vi);
}

}  // namespace

bool ihmKey(const std::string& id, IhmKey& out)
{
    const Json& table = elementTable().json;
    const Json& line = table["keys"][id];
    if (!line.isObject()) return false;
    const std::string type = line["type"].asString();
    IhmKey key;
    key.id = id;
    key.name = line["name"].asString(id);
    if (type == "int") key.type = Type::I32;
    else if (type == "number") key.type = Type::F64;
    else if (type == "bool") key.type = Type::Bool;
    else if (type == "string" || type == "text" || type == "choice" || type == "color") key.type = Type::String;
    else return false;   // une liste, des variables : rien qu'un fil porte
    key.writable = line["live"].asBool(true);
    if (key.type == Type::I32 && line["min"].isNumber() && line["max"].isNumber()) {
        key.bounded = true;
        key.low = line["min"].asInt();
        key.high = line["max"].asInt();
    }
    if (key.type == Type::F64 && line["above"].isNumber()) {
        key.floored = true;
        key.floor = line["above"].asNumber();
    }
    key.choice = type == "choice";
    key.color = type == "color";
    if (key.choice)
        for (const Json& v : line["values"].items()) key.values.push_back(v.at(0));
    if (key.color)
        for (const Json& c : table["colors"].items()) key.values.push_back(c.at(0));
    out = std::move(key);
    return true;
}

namespace {

// L'élément prend-il le clavier, lui ou ce qu'il contient ? Une commande, toujours ; un indicateur, un décor, si la table le
// dit (« focus ») : une liste qui défile, un graphe et sa légende, un panneau.
bool typesInto(const IhmElement& e)
{
    return e.control || kindLine(e.kind)["focus"].asBool(false);
}

}  // namespace

std::vector<std::string> ihmKeys(const std::string& kind)
{
    std::vector<std::string> keys;
    const Json& line = kindLine(kind);
    if (!line.isObject()) return keys;
    // Les communs, puis les siens ; « without » : les communs qu'elle n'a pas (une fenêtre n'est dans rien).
    const std::vector<Json>& without = line["without"].items();
    IhmKey read;
    for (const Json* list : {&elementTable().json["common"], &line["keys"]})
        for (const Json& k : list->items())
            if (ihmKey(k.asString(), read) && !among(keys, read.id) && std::none_of(without.begin(), without.end(), [&](const Json& w) { return w.asString() == read.id; }))
                keys.push_back(read.id);
    return keys;
}

bool ihmHas(const std::string& kind, const std::string& key)
{
    return among(ihmKeys(kind), key);
}

Json ihmDesigned(const IhmElement& element, const IhmKey& key)
{
    const auto fits = [&](const Json& v) {
        if (key.type == Type::Bool) return v.isBool();
        if (key.type == Type::String) return v.isString();
        return v.isNumber() && std::isfinite(v.asNumber());
    };
    const Json& table = elementTable().json;
    for (const Json* v : {&element.data[key.id], &kindLine(element.kind)["defaults"][key.id], &table["keys"][key.id]["default"]})
        if (fits(*v)) return *v;
    return Json();
}

bool ihmMethod(const std::string& id, IhmMethod& out)
{
    const Json& line = elementTable().json["methods"][id];
    if (!line.isObject()) return false;
    IhmMethod method;
    method.id = id;
    method.name = line["name"].asString(id);
    for (const Json& of : line["of"].items()) method.of.push_back(of.asString());
    for (const Json::Member& m : line["inputs"].members()) {
        IhmMethod::Input input;
        input.id = m.first;
        input.name = m.second["name"].asString(m.first);
        const std::string type = m.second["type"].asString();
        input.type = type == "int" ? Type(Type::I32) : type == "number" ? Type(Type::F64) : type == "bool" ? Type(Type::Bool) : Type(Type::String);
        input.init = m.second["default"];
        method.inputs.push_back(std::move(input));
    }
    out = std::move(method);
    return true;
}

std::vector<std::string> ihmMethods()
{
    std::vector<std::string> ids;
    for (const Json::Member& m : elementTable().json["methods"].members()) ids.push_back(m.first);
    return ids;
}

bool ihmForWindow(const IhmMethod& method)
{
    return among(method.of, "window");
}

bool ihmDoes(const IhmElement& element, const IhmMethod& method)
{
    return std::any_of(method.of.begin(), method.of.end(), [&](const std::string& of) {
        if (of == "keyboard") return typesInto(element);
        if (of == "value") return !element.shown.empty() || holdsItems(element.kind);
        return of == element.kind;
    });
}

std::vector<const IhmElement*> ihmTargets(const Node& n, const IhmShown& shown, bool root)
{
    std::vector<const IhmElement*> aimed;
    const auto several = [&](const std::map<std::string, std::vector<IhmElement>>& where, const std::string& id) {
        if (const auto it = where.find(id); it != where.end())
            for (const IhmElement& e : it->second) aimed.push_back(&e);
    };
    const auto single = [&](const std::map<std::string, IhmElement>& where, const std::string& id) {
        if (const auto it = where.find(id); it != where.end()) aimed.push_back(&it->second);
    };
    // Une seule cible (normalizeIhmTarget, model.cpp) : les autres clés sont vides, et rien ne s'appelle ainsi.
    if (root) several(shown.vars, n.props[kIhmPropVar].asString());
    several(shown.globals, n.props[kIhmPropGlobal].asString());
    single(shown.elements, n.props[kIhmPropElement].asString());
    if (root) single(shown.decors, n.props[kIhmPropDecor].asString());
    return aimed;
}

std::vector<std::string> ihmTouched(const std::string& id, const std::vector<const IhmElement*>& elements)
{
    std::vector<std::string> ids;
    const bool traced = id == "clear";
    IhmMethod method;
    if (!(traced || id == "reset") || !ihmMethod(id, method)) return ids;
    const auto add = [&](const std::vector<std::string>& more) {
        for (const std::string& one : more)
            if (!among(ids, one)) ids.push_back(one);
    };
    for (const IhmElement* e : elements) {
        if (!ihmDoes(*e, method)) continue;
        if (traced) add(e->shown);
        else if (e->shown.empty()) add(e->holds);
        else add({e->shown.front()});
    }
    return ids;
}

std::vector<std::string> ihmTouched(const Node& n, const IhmShown& shown, bool root)
{
    const std::string method = n.props[kIhmCallMethod].asString();
    if (n.props[kIhmCallWindow].asBool(false)) return method == "reset" ? shown.commands : std::vector<std::string>();
    if (!n.props[kIhmPropWired].asBool(false)) return ihmTouched(method, ihmTargets(n, shown, root));
    std::vector<const IhmElement*> all;   // un panneau, des onglets n'ont que les commandes qu'ils contiennent, et elles en sont
    for (const auto* where : {&shown.vars, &shown.globals})
        for (const auto& kv : *where)
            for (const IhmElement& e : kv.second) all.push_back(&e);
    return ihmTouched(method, all);
}

std::string faceDecorSaid(const Vi& vi, const std::string& id)
{
    for (const PanelItem& item : vi.panel) {
        if (!item.name.empty() && item.id == id) return item.name;
    }
    return id;
}

namespace {

// L'élément que décrit « data » montre cette commande : elle compte parmi celles de la fenêtre, et de chaque conteneur qui
// tient l'élément, du plus proche au plus lointain. holders : les décors, par identifiant. La variable qui dit l'onglet ou
// l'écran montrés, l'article choisi dans une barre de menus n'en sont pas, à moins qu'un élément la montre : ce ne sont pas
// des valeurs qu'on règle, et remettre les réglages à leur valeur initiale ne fait pas changer d'onglet.
void holdCommand(IhmShown& shown, std::map<std::string, IhmElement>& holders, const std::string& id, const Json& data)
{
    if (!among(shown.commands, id)) shown.commands.push_back(id);
    std::string in = data["in"].asString();
    for (int depth = 0; !in.empty() && depth < 100; ++depth) {
        const auto holder = holders.find(in);
        if (holder == holders.end()) break;
        if (!among(holder->second.holds, id)) holder->second.holds.push_back(id);
        in = holder->second.data["in"].asString();
    }
}

}  // namespace

namespace {

// Une variable que l'IHM lie sans qu'un élément la montre (IhmShown::bare).
void showBare(IhmShown& out, const ProjectAnalysis& analysis, const std::string& viName, const std::string& id)
{
    if (id.empty() || out.vars.count(id) || out.globals.count(id)) return;
    const auto vi = analysis.vis.find(viName);
    const auto g = analysis.globals.find(id);
    std::string name = g == analysis.globals.end() ? std::string() : g->second.name;
    if (vi != analysis.vis.end())
        if (const auto v = vi->second.vars.find(id); v != vi->second.vars.end()) name = v->second.name;
    if (!name.empty() && !among(out.bare, name)) out.bare.push_back(name);
}

// Ce qui fait d'un élément un élément personnel posé, ou l'une de ses pièces (web/js/ownmodel.js) : ce qu'était son modèle, ce
// que montre chacune de ses valeurs, ses images, laquelle elle est. Seul le designer s'en sert.
const char* const kOwnKeys[] = {"piece", "from", "links", "images"};

}  // namespace

Json programItem(const Json& data)
{
    const bool popup = data["kind"].asString() == kPopupKind;
    const bool own = std::any_of(std::begin(kOwnKeys), std::end(kOwnKeys), [&](const char* key) { return data.has(key); });
    if (!popup && !own && !data.has("rules")) return data;
    Json item = data;
    for (const char* key : kOwnKeys) item.remove(key);
    if (item.has("rules")) {
        if (const Json rules = programRules(item["rules"]); rules.size() > 0) item.set("rules", rules);
        else item.remove("rules");
    }
    if (!popup) return item;
    const std::vector<Json>& at = data["at"].items();
    for (std::size_t k = 0; k < 2; ++k) {
        const char* const side = k ? "y" : "x";
        if (at.size() == 2) item.set(side, at[k]);
        else item.remove(side);
    }
    item.remove("at");
    return item;
}

IhmShown faceShown(const Project& project, const ProjectAnalysis& analysis, const std::string& viName)
{
    IhmShown out;
    const auto found = project.vis.find(viName);
    const auto analysed = analysis.vis.find(viName);
    if (found == project.vis.end() || analysed == analysis.vis.end()) return out;
    const Vi& vi = found->second;
    const ViAnalysis& va = analysed->second;
    const LiveGlobals globals = vi.hasPanelGlobals() ? faceGlobals(project, analysis, viName).bound : LiveGlobals();
    // La forme d'un élément : celle qu'il demande (« style ») si elle convient à sa variable, sinon celle d'office — comme
    // l'éditeur (styleOf, web/js/elements.js).
    const auto element = [&](const std::string& id, Type type, bool control, const PanelItem* item, IhmElement& e) {
        const std::vector<std::string> forms = viewForms(type, control, analysis);
        if (forms.empty()) return false;
        const std::string wanted = item ? item->data["style"].asString() : std::string();
        e.kind = among(forms, wanted) ? wanted : forms.front();
        e.data = item ? item->data : Json::object();
        e.page = e.kind == kWebKind;
        e.control = control;
        e.type = type;
        e.shown.push_back(id);
        if (e.kind == "chart")
            for (const Json& more : e.data["more"].items())
                if (const std::string other = more.asString(); (va.vars.count(other) || globals.count(other)) && !among(e.shown, other)) e.shown.push_back(other);
        return true;
    };
    const auto hidden = [](const PanelItem* item) { return item && item->data["hidden"].asBool(false); };
    for (const auto& kv : faceBindings(vi, va)) {
        const PanelItem* item = vi.panelItem(kv.first);
        IhmElement e;
        if (!hidden(item) && element(kv.first, va.vars.at(kv.first).type, kv.second, item, e)) out.vars[kv.first].push_back(std::move(e));
    }
    for (const PanelItem& item : vi.panel) {
        if (hidden(&item)) continue;
        if (!item.global.empty()) {
            const auto bound = globals.find(item.global);
            IhmElement e;
            if (bound != globals.end() && !out.globals.count(item.global) && element(item.global, analysis.globals.at(item.global).type, bound->second, &item, e))
                out.globals[item.global].push_back(std::move(e));
        } else if (item.var.empty() && !item.id.empty()) {
            IhmElement e;
            e.kind = faceDecorKind(item);
            e.data = programItem(item.data);
            e.closes = e.kind == kPopupKind && e.data["closable"].asBool(true);
            e.page = e.kind == kWebKind;
            out.decors[item.id] = std::move(e);
        }
    }
    for (const auto* where : {&out.vars, &out.globals})
        for (const auto& kv : *where)
            if (kv.second.front().control) holdCommand(out, out.decors, kv.first, kv.second.front().data);
    for (const PanelItem& item : vi.panel)
        if (const char* const teller = panelTeller(item); teller && !hidden(&item)) showBare(out, analysis, viName, item.data[teller].asString());
    return out;
}

IhmShown viewShown(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links)
{
    IhmShown out;
    if (!project.hasView()) return out;
    const auto main = analysis.vis.find(project.mainVi);
    for (const ViewItem& item : project.view.items) {
        if (!project.view.drawn()) break;
        if (item.id.empty() || !kindLine(item.kind).isObject()) continue;
        IhmElement e;
        e.kind = item.kind;
        e.data = programItem(item.data);
        e.closes = e.kind == kPopupKind && e.data["closable"].asBool(true);
        e.page = e.kind == kWebKind && !viewDesktop(project.view);
        const auto shown = links.shown.find(item.id);
        if (shown == links.shown.end()) {
            out.elements[item.id] = std::move(e);
            continue;
        }
        // Un élément dont la forme ne convient plus à sa variable est dessiné sous la forme d'office (viewLinks le dit).
        const bool local = links.bound.count(shown->second) > 0;
        const auto role = local ? links.bound.find(shown->second) : links.globals.find(shown->second);
        if (role == (local ? links.bound.end() : links.globals.end())) continue;
        Type type = Type::Unknown;
        if (local && main != analysis.vis.end()) {
            if (const auto v = main->second.vars.find(shown->second); v != main->second.vars.end()) type = v->second.type;
        } else if (const auto g = analysis.globals.find(shown->second); g != analysis.globals.end()) {
            type = g->second.type;
        }
        const std::vector<std::string> forms = viewForms(type, role->second, analysis);
        if (!forms.empty() && !among(forms, e.kind)) e.kind = forms.front();
        e.page = e.page && e.kind == kWebKind;
        e.control = role->second;
        e.type = type;
        e.shown.push_back(shown->second);
        if (const auto more = links.more.find(item.id); e.kind == "chart" && more != links.more.end()) e.shown.insert(e.shown.end(), more->second.begin(), more->second.end());
        out.elements[item.id] = e;
        (local ? out.vars : out.globals)[shown->second].push_back(std::move(e));
    }
    for (const ViewItem& item : project.view.items)
        if (const auto e = out.elements.find(item.id); e != out.elements.end() && e->second.control) holdCommand(out, out.elements, e->second.shown.front(), item.data);
    // Un bouton, un article de menu, une balise d'un bloc de HTML qui ferme la fenêtre où il est ; le script, n'importe laquelle.
    const bool scripted = pageOrders(project.view, "close", "fermer");
    for (auto& kv : out.elements) kv.second.closes = kv.second.closes || (scripted && kv.second.kind == kPopupKind);
    for (const ViewItem& item : project.view.items) {
        const std::vector<std::string> leads = htmlLeads(project.view, item);
        bool closes = (item.kind == "goto" && item.data["to"].asString() == kPopupClose) || std::find(leads.begin(), leads.end(), kPopupClose) != leads.end();
        for (const Json& menu : item.kind == "menu" ? item.data["menus"].items() : std::vector<Json>()) {
            closes = closes || menu["to"].asString() == kPopupClose;
            for (const Json& article : menu["items"].items()) closes = closes || article["to"].asString() == kPopupClose;
        }
        for (std::string in = closes ? item.data["in"].asString() : std::string(); !in.empty();) {
            const auto holder = out.elements.find(in);
            if (holder == out.elements.end()) break;
            if (holder->second.kind == kPopupKind) {
                holder->second.closes = true;
                break;
            }
            in = holder->second.data["in"].asString();
        }
    }
    std::vector<std::string> moves{links.screen};
    for (const auto* where : {&links.paged, &links.picked})
        for (const auto& kv : *where) moves.push_back(kv.second);
    for (const std::string& id : moves) showBare(out, analysis, project.mainVi, id);
    if (project.view.drawn()) return out;
    // Une page de l'utilisateur ne dit pas ce qu'elle montre : toutes les commandes liées sont à la fenêtre.
    for (const auto* where : {&links.bound, &links.globals})
        for (const auto& kv : *where) {
            showBare(out, analysis, project.mainVi, kv.first);
            if (kv.second && !among(out.commands, kv.first) && !among(moves, kv.first)) out.commands.push_back(kv.first);
        }
    return out;
}

std::vector<IhmName> ihmNames(const Project& project, const std::string& root, const IhmShown& shown)
{
    std::vector<IhmName> names;
    std::set<std::string> taken;
    const auto add = [&](const std::string& name, const std::string& slot, const std::string& of, std::vector<const IhmElement*> elements) {
        if (!name.empty() && !elements.empty() && taken.insert(name).second) names.push_back({name, slot, of, std::move(elements)});
    };
    const auto all = [](const std::vector<IhmElement>& list) {
        std::vector<const IhmElement*> elements;
        for (const IhmElement& e : list) elements.push_back(&e);
        return elements;
    };
    const auto vi = project.vis.find(root);
    for (const ViewItem& item : project.view.items)
        if (const auto e = shown.elements.find(item.id); e != shown.elements.end()) add(item.id, "#" + item.id, "de l'élément « " + item.id + " »", {&e->second});
    if (vi != project.vis.end()) {
        for (const PanelItem& item : vi->second.panel) {
            const auto e = shown.decors.find(item.id);
            if (!item.var.empty() || !item.global.empty() || e == shown.decors.end()) continue;
            const std::string said = faceDecorSaid(vi->second, item.id);
            add(said, "#" + item.id, "du décor « " + said + " »", {&e->second});
        }
        for (const Variable& v : vi->second.variables)
            if (const auto e = shown.vars.find(v.id); e != shown.vars.end()) add(v.name, v.id, "de « " + v.name + " »", all(e->second));
    }
    for (const Variable& g : project.globals)
        if (const auto e = shown.globals.find(g.id); e != shown.globals.end()) add(g.name, g.id, "de « " + g.name + " »", all(e->second));
    return names;
}

namespace {

// Un élément comme en attend un nœud qui en nomme la sorte (format 54) : une forme montre une variable, que l'utilisateur
// règle peut-être.
IhmElement expectedElement(const std::string& kind)
{
    IhmElement e;
    e.kind = kind;
    e.data = Json::object();
    e.closes = kind == kPopupKind;
    if (elementTable().json["forms"].has(kind)) {
        e.control = true;
        e.shown.push_back(std::string());
    }
    return e;
}

}  // namespace

void checkIhmProps(const Project& project, ProjectAnalysis& result, const ViewLinks* links)
{
    // Ce que montrent les IHM : la face-avant de chaque VI, et la vue du projet si elle est dessinée.
    const IhmShown view = links ? viewShown(project, result, *links) : IhmShown();
    const auto kindsOf = [](const std::vector<IhmElement>& list, std::vector<std::string>& kinds) {
        for (const IhmElement& e : list)
            if (!among(kinds, e.kind)) kinds.push_back(e.kind);
    };
    std::vector<IhmMethod> methods(1);
    for (const std::string& id : ihmMethods())
        if (ihmMethod(id, methods.back())) methods.emplace_back();
    methods.pop_back();
    // Dans l'ordre de la table, quelle que soit l'IHM qui montre l'élément.
    const auto doneBy = [&](const std::vector<IhmElement>& list, std::vector<std::string>& ids) {
        std::vector<std::string> all;
        for (const IhmMethod& method : methods)
            if (among(ids, method.id) || std::any_of(list.begin(), list.end(), [&](const IhmElement& e) { return ihmDoes(e, method); })) all.push_back(method.id);
        ids = std::move(all);
    };
    using Offered = std::map<std::string, std::vector<std::string>>;
    const auto offer = [&](const std::map<std::string, std::vector<IhmElement>>& shown, Offered& kinds, Offered& does) {
        for (const auto& kv : shown) {
            kindsOf(kv.second, kinds[kv.first]);
            doneBy(kv.second, does[kv.first]);
        }
    };
    std::map<std::string, IhmShown> faces;
    for (const auto& kv : project.vis) {
        const auto analysed = result.vis.find(kv.first);
        if (analysed == result.vis.end()) continue;
        ViAnalysis& va = analysed->second;
        IhmShown& face = faces[kv.first];
        face = faceShown(project, result, kv.first);
        offer(face.vars, va.ihmVars, va.ihmMethods);
        if (kv.first == project.mainVi) offer(view.vars, va.ihmVars, va.ihmMethods);
        for (const auto& decor : face.decors) {
            va.ihmDecors[decor.first] = decor.second.kind;
            doneBy({decor.second}, va.ihmMethods["#" + decor.first]);
        }
        offer(face.globals, result.ihmGlobals, result.ihmMethods);
    }
    offer(view.globals, result.ihmGlobals, result.ihmMethods);
    if (links) {
        for (const ViewItem& item : project.view.items) {
            const auto e = view.elements.find(item.id);
            if (e == view.elements.end()) continue;
            const auto shown = links->shown.find(item.id);
            result.ihmElements.push_back({item.id, e->second.kind, shown == links->shown.end() ? std::string() : shown->second, {}});
            doneBy({e->second}, result.ihmMethods["#" + item.id]);
        }
    }

    // Ce qu'un ID reçu sur un fil peut désigner (format 54), si un nœud du projet en attend un : dans l'IHM du programme — la
    // vue dessinée, puis la face-avant du VI principal —, puis dans celle des autres VI qui en ont une.
    if (std::any_of(project.vis.begin(), project.vis.end(), [](const auto& kv) { return kv.second.hasWiredTargets(); })) {
        const auto offerNames = [&](const std::string& root, const IhmShown& shown) {
            for (const IhmName& name : ihmNames(project, root, shown))
                if (!among(result.ihmNames, name.name)) result.ihmNames.push_back(name.name);
        };
        if (links && project.view.drawn()) offerNames(project.mainVi, view);
        if (const auto main = faces.find(project.mainVi); main != faces.end()) offerNames(project.mainVi, main->second);
        for (const auto& face : faces)
            if (face.first != project.mainVi && project.vis.at(face.first).hasPanel()) offerNames(face.first, face.second);
    }

    // Les nœuds « Propriétés » et « Méthode » : ce qu'aucune IHM ne montre, le réglage qu'aucun des éléments visés n'a, la
    // méthode qu'aucun ne connaît. Ce qui met un nœud en erreur — une cible qui n'existe plus, un réglage inconnu — est dit
    // par l'analyse de son VI (describeIhmProp et describeIhmCall, analysis.cpp).
    const bool desk = links && project.view.drawn() && viewDesktop(project.view);
    for (const auto& kv : project.vis) {
        const Vi& vi = kv.second;
        const auto analysed = result.vis.find(kv.first);
        if (analysed == result.vis.end()) continue;
        const auto warnAt = [&](const std::string& node, const std::string& message) {
            Diagnostic d;
            d.severity = "warning";
            d.vi = kv.first;
            d.node = node;
            d.message = message;
            result.diagnostics.push_back(d);
        };
        const auto warn = [&](const Node& n, const std::string& message) { warnAt(n.id, message); };
        // Les constantes qui sont l'ID d'un élément (format 54) : l'éditeur y fait suivre un élément qu'on renomme ; celles que
        // rien ne porte. Un texte vide ne vise rien, et n'est pas une faute.
        for (const auto& id : analysed->second.ihmIds) {
            for (ProjectAnalysis::IhmNamed& e : result.ihmElements)
                if (e.id == id.second) aimedIn(e.aimed, kv.first);
            if (id.second.empty() || among(result.ihmNames, id.second)) continue;
            const std::vector<IhmName> here = ihmNames(project, kv.first, faces[kv.first]);
            if (std::none_of(here.begin(), here.end(), [&](const IhmName& name) { return name.name == id.second; }))
                warnAt(id.first, "Cette constante donne l'ID d'un élément de l'IHM, et rien ne s'appelle « " + id.second + " » dans le projet, ni un élément d'une IHM, ni une "
                                 "variable qu'elle montre : le nœud qui la reçoit ne trouvera pas son élément. Choisissez-y un autre ID.");
        }
        if (!(vi.hasIhmProperties() || vi.hasIhmMethods())) continue;
        const bool main = kv.first == project.mainVi;
        forEachNode(vi.diagram, [&](const Node& n) {
            const bool call = n.type == kNodeIhmCall;
            if (n.type != kNodeIhmProp && !call) return;
            const std::string nothing = call ? " Ce nœud ne fait rien." : " Ce nœud ne change rien, et ses lectures rendent le réglage absent.";
            std::vector<const IhmElement*> aimed;
            IhmElement awaited;                   // celui qu'attend un nœud dont l'élément arrive sur un fil
            std::vector<std::string> onDesktop;   // les sortes de ceux que montre une fenêtre de bureau
            std::string named;   // la cible, telle qu'on la dit
            std::string of;      // et telle qu'on la dit après « un réglage »
            const auto take = [&](const std::map<std::string, std::vector<IhmElement>>& where, const std::string& id, bool inView = false) {
                const auto it = where.find(id);
                if (it == where.end()) return;
                for (const IhmElement& e : it->second) aimed.push_back(&e);
                if (inView && desk) kindsOf(it->second, onDesktop);
            };
            if (const std::string var = n.props[kIhmPropVar].asString(); !var.empty()) {
                const Variable* v = vi.findVariable(var);
                if (!v) return;
                named = "« " + v->name + " »";
                of = "de " + named;
                take(faces[kv.first].vars, var);
                if (main) take(view.vars, var, true);
                if (aimed.empty())
                    warn(n, (main && links && project.view.drawn() ? "Ni la face-avant de ce VI ni l'IHM « " + project.view.name + " » ne montrent "
                                                                   : "La face-avant de ce VI ne montre pas ") +
                                named + "." + nothing + " Posez la variable sur l'IHM, ou retirez ce nœud.");
            } else if (const std::string global = n.props[kIhmPropGlobal].asString(); !global.empty()) {
                const auto g = result.globals.find(global);
                if (g == result.globals.end()) return;
                aimedIn(result.ihmAimed[global], kv.first);   // la page « Variables globales » le dit
                named = "la variable globale « " + g->second.name + " »";
                of = "de " + named;
                for (const auto& face : faces) take(face.second.globals, global);
                take(view.globals, global, true);
                if (aimed.empty())
                    warn(n, "Aucune IHM ne montre " + named + " : ni une face-avant, ni l'IHM du projet." + nothing +
                                " Posez-la sur l'IHM, ou retirez ce nœud.");
            } else if (const std::string element = n.props[kIhmPropElement].asString(); !element.empty()) {
                named = "l'élément « " + element + " »";
                of = "de " + named;
                // Ce VI le vise par son nom : l'éditeur y fera suivre un élément qu'on renomme.
                for (ProjectAnalysis::IhmNamed& e : result.ihmElements)
                    if (e.id == element) aimedIn(e.aimed, kv.first);
                if (const auto it = view.elements.find(element); it != view.elements.end()) {
                    aimed.push_back(&it->second);
                    if (desk) onDesktop.push_back(it->second.kind);
                }
                // Une vue dessinée qui n'a pas cet élément : l'analyse du VI l'a refusé. Ici, le projet sans vue dessinée.
                else if (!(links && project.view.drawn()))
                    warn(n, "Ce nœud vise " + named + " d'une IHM dessinée, et le projet n'en a pas : " +
                                (call ? std::string("il ne fait rien.") : std::string("il ne change rien, et ses lectures rendent le réglage absent.")) +
                                " Choisissez « IHM du projet » dans les propriétés du projet, ou donnez une autre cible à ce nœud.");
            } else if (const std::string decor = n.props[kIhmPropDecor].asString(); !decor.empty()) {
                if (const auto it = faces[kv.first].decors.find(decor); it != faces[kv.first].decors.end()) {
                    aimed.push_back(&it->second);
                    of = "du décor « " + faceDecorSaid(kv.second, decor) + " »";
                }
            } else if (n.props[kIhmPropWired].asBool(false)) {
                // Ce qu'il vise n'est connu qu'à l'exécution. Ses lignes, sa méthode se vérifient d'ici par la sorte d'élément qu'il
                // attend, s'il en nomme une.
                named = "l'élément reçu";
                of = "de " + named;
                if (const std::string kind = n.props[kIhmPropKind].asString(); !ihmKeys(kind).empty()) {
                    awaited = expectedElement(kind);
                    aimed.push_back(&awaited);
                    if (desk) onDesktop.push_back(kind);
                }
            }
            if (aimed.empty()) return;
            // Le réglage qu'aucun des éléments visés n'a : sa ligne ne fait rien.
            std::vector<std::string> kinds;
            for (const IhmElement* e : aimed)
                if (!among(kinds, e->kind)) kinds.push_back(e->kind);
            std::vector<std::string> said;
            const bool decor = !n.props[kIhmPropDecor].asString().empty();
            for (const std::string& kind : kinds) said.push_back(decor ? std::string("un décor de face-avant") : viewKindName(kind));
            if (call) {
                IhmMethod method;
                if (!ihmMethod(n.props[kIhmCallMethod].asString(), method)) return;
                std::vector<const IhmElement*> able;
                for (const IhmElement* e : aimed)
                    if (ihmDoes(*e, method)) able.push_back(e);
                IhmKey lines;
                if (able.empty())
                    warn(n, "« " + method.name + " » n'est pas une méthode " + of + " (" + join(said, ", ") + ")." + nothing + " Choisissez une autre méthode, ou une autre cible.");
                // Un texte d'une ligne n'a rien à faire défiler.
                else if (method.id == "scroll" && ihmKey("lines", lines) &&
                         std::all_of(able.begin(), able.end(), [&](const IhmElement* e) { return e->kind == "text" && ihmDesigned(*e, lines).asInt(1) <= 1; }))
                    warn(n, "Ce qui montre " + named + " est un texte d'une ligne : il n'a rien à faire défiler." + nothing + " Donnez-lui plusieurs lignes dans sa fiche.");
                return;
            }
            std::set<std::string> seen;
            for (const Json& item : n.props["items"].items()) {
                const std::string s = item.asString();
                const bool write = !s.empty() && s[0] == '=';
                const std::string id = write ? s.substr(1) : s;
                IhmKey key;
                if (!ihmKey(id, key)) continue;
                // Un réglage écrit que la fenêtre de bureau ne dessine pas encore (desktopSkips) : elle le reçoit, et l'élément
                // n'en change pas.
                Json one = Json::object();
                one.set(id, Json(true));
                if (write && std::any_of(onDesktop.begin(), onDesktop.end(), [&](const std::string& kind) { return ihmHas(kind, id) && !desktopSkips(kind, one).empty(); }))
                    warn(n, "« " + key.name + " » : la fenêtre de bureau de la vue ne dessine pas encore ce réglage " + of + ", et ce que cette ligne écrit n'y change "
                            "rien. Choisissez la fenêtre du navigateur dans la fiche de la vue, ou retirez cette ligne.");
                if (!seen.insert(id).second) continue;
                bool held = false;
                for (const std::string& kind : kinds) held = held || ihmHas(kind, id);
                if (!held)
                    warn(n, "« " + key.name + " » n'est pas un réglage " + of + " (" + join(said, ", ") + ") : cette ligne ne change rien, et sa lecture rend le "
                            "réglage absent. Retirez-la, ou choisissez un autre réglage.");
            }
        });
    }
}

// --- Ce que l'utilisateur fait d'un élément (formats 51 et 53 des VI, formats 9 et 10 des vues) ---

std::string gestureTarget(const std::string& item)
{
    return "#" + item;
}

namespace {

// Ce geste demande-t-il que l'élément ait le clavier ? Une touche, le clavier qui vient ou s'en va.
bool takesKeys(const std::string& event)
{
    return event == "key" || event == "focus" || event == "blur";
}

// Un clic, une touche dans la page d'un cadre web sont à elle : le programme n'en voit rien. De son libellé, le clic vient encore.
bool keptByPage(const std::string& event, const IhmElement& e)
{
    return e.page && (event == "click" || event == "double" || event == "key");
}

// Pourquoi aucun de ces éléments ne fera jamais ce geste, quand il ne se fait que dans un tableur, que dans un arbre, que sur
// une fenêtre ; vide si l'un d'eux le peut. Un élément qui n'est lié à rien : viewLinks le dit.
std::string outsideOf(const IhmGesture& gesture, const std::vector<const IhmElement*>& aimed)
{
    const std::string form = gesture.form;
    if (form.empty()) return std::string();
    const auto fits = [&](const IhmElement* e) { return e->kind == form; };
    if (form == kPopupKind) {
        if (std::none_of(aimed.begin(), aimed.end(), fits)) return "cet élément n'est pas une fenêtre";
        if (std::none_of(aimed.begin(), aimed.end(), [&](const IhmElement* e) { return fits(e) && e->closes; }))
            return "cette fenêtre n'a pas de croix, et seul le programme la ferme";
        return std::string();
    }
    if (std::none_of(aimed.begin(), aimed.end(), fits)) return "cet élément n'est pas " + kindLine(form)["a"].asString() + ". Donnez-lui cette forme dans sa fiche";
    // L'utilisateur ne change une case que dans une commande.
    if (gesture.event == std::string("cell") && std::none_of(aimed.begin(), aimed.end(), [&](const IhmElement* e) { return fits(e) && (e->control || e->shown.empty()); }))
        return "ce tableur est un indicateur, dont l'utilisateur ne change pas les cases";
    return std::string();
}

}  // namespace

std::string ihmNever(const std::string& event, const IhmElement& element)
{
    if (takesKeys(event)) return typesInto(element) ? std::string() : std::string("cet élément ne prend pas le clavier");
    const IhmGesture* gesture = ihmGesture(event);
    return gesture ? outsideOf(*gesture, {&element}) : std::string();
}

bool ihmKeptByPage(const std::string& event, const IhmElement& element)
{
    return keptByPage(event, element);
}

void checkIhmGestures(const Project& project, ProjectAnalysis& result, const ViewLinks* links)
{
    const auto waits = [](const Vi& vi) {
        bool found = false;
        forEachNode(vi.diagram, [&](const Node& n) {
            if (n.type != kNodeEvent) return;
            for (const Diagram& frame : n.frames)
                for (const Json& e : frame.values.items()) found = found || ihmGesture(e["event"].asString());
        });
        return found;
    };
    if (std::none_of(project.vis.begin(), project.vis.end(), [&](const auto& kv) { return waits(kv.second); })) return;
    const bool drawn = links && project.view.drawn();
    const IhmShown view = links ? viewShown(project, result, *links) : IhmShown();
    std::map<std::string, IhmShown> faces;
    for (const auto& kv : project.vis) faces[kv.first] = faceShown(project, result, kv.first);
    for (const auto& kv : project.vis) {
        const Vi& vi = kv.second;
        const auto analysed = result.vis.find(kv.first);
        if (analysed == result.vis.end() || !waits(vi)) continue;
        const bool main = kv.first == project.mainVi;
        const auto warn = [&](const std::string& node, const std::string& message) {
            Diagnostic d;
            d.severity = "warning";
            d.vi = kv.first;
            d.node = node;
            d.message = message;
            result.diagnostics.push_back(d);
        };
        for (const auto& nk : analysed->second.nodes) {
            if (nk.second.kind != NodeKind::Event) continue;
            for (const std::vector<EventWish>& frame : nk.second.events) {
                for (const EventWish& w : frame) {
                    const IhmGesture* gesture = ihmGesture(w.kind);
                    if (!gesture || (w.var.empty() && w.element.empty() && w.decor.empty())) continue;
                    const std::string awaited = std::string("« ") + gesture->said + " » de « " + w.said + " »";
                    std::vector<const IhmElement*> aimed;
                    const auto take = [&](const std::map<std::string, std::vector<IhmElement>>& where) {
                        if (const auto it = where.find(w.var); it != where.end())
                            for (const IhmElement& e : it->second) aimed.push_back(&e);
                    };
                    std::string nowhere;
                    if (!w.var.empty() && vi.findVariable(w.var)) {
                        take(faces[kv.first].vars);
                        if (main) take(view.vars);
                        nowhere = main && drawn ? "ni la face-avant de ce VI ni l'IHM « " + project.view.name + " » ne montrent cette variable"
                                                : "la face-avant de ce VI ne montre pas cette variable";
                    } else if (!w.var.empty()) {
                        aimedIn(result.ihmAimed[w.var], kv.first);
                        for (const auto& face : faces) take(face.second.globals);
                        take(view.globals);
                        nowhere = "aucune IHM ne montre cette variable globale : ni une face-avant, ni l'IHM du projet";
                    } else if (!w.element.empty()) {
                        for (ProjectAnalysis::IhmNamed& e : result.ihmElements)
                            if (e.id == w.element) aimedIn(e.aimed, kv.first);
                        if (const auto it = view.elements.find(w.element); it != view.elements.end()) aimed.push_back(&it->second);
                        nowhere = "c'est un élément d'une IHM dessinée, et le projet n'en a pas";
                    } else {
                        if (const auto it = faces[kv.first].decors.find(w.decor); it != faces[kv.first].decors.end()) aimed.push_back(&it->second);
                        nowhere = "la face-avant de ce VI ne montre pas ce décor";
                    }
                    if (aimed.empty())
                        warn(nk.first, "Un cadre de la structure d'événements attend " + awaited + ", qui ne viendra jamais : " + nowhere + ".");
                    else if (const std::string why = outsideOf(*gesture, aimed); !why.empty())
                        warn(nk.first, "Un cadre de la structure d'événements attend " + awaited + ", qui ne viendra jamais : " + why + ".");
                    else if (takesKeys(w.kind) && std::none_of(aimed.begin(), aimed.end(), [](const IhmElement* e) { return typesInto(*e); }))
                        warn(nk.first, "Un cadre de la structure d'événements attend " + awaited + ", qui ne viendra jamais : cet élément ne prend pas le clavier. Attendez " +
                                           (gesture->window ? "la touche de la fenêtre, ou celle d'une commande." : "le clavier d'une commande."));
                    else if (std::all_of(aimed.begin(), aimed.end(), [&](const IhmElement* e) { return keptByPage(w.kind, *e); }))
                        warn(nk.first, "Un cadre de la structure d'événements attend " + awaited + ", un cadre web : ce qu'on fait dans sa page est à elle, et ce geste n'en viendra pas.");
                }
            }
        }
    }
}

// --- Les VI de rappel de l'IHM (formats 50, 51 et 53 des VI, formats 7, 9 et 10 des vues) ---

const char* const kBlockIhmRun = "ihm.run";
const char* const kBlockIhmProcess = "ihm.process";

CallbackInput callbackInput(const std::string& name)
{
    // Sans égard aux majuscules sans accent, ni à l'apostrophe qu'on a tapée.
    std::string said = toLowerAscii(trim(name));
    for (std::size_t at = said.find("\xE2\x80\x99"); at != std::string::npos; at = said.find("\xE2\x80\x99", at)) said.replace(at, 3, "'");
    if (said == "source" || said == "source de l'événement") return CallbackInput::Source;
    if (said == "valeur") return CallbackInput::Value;
    if (said == "avant" || said == "valeur d'avant") return CallbackInput::Before;
    if (said == "instant" || said == "instant (ms)") return CallbackInput::Time;
    if (said == "x") return CallbackInput::X;
    if (said == "y") return CallbackInput::Y;
    if (said == "touche") return CallbackInput::Key;
    if (said == "ligne") return CallbackInput::Row;
    if (said == "colonne") return CallbackInput::Col;
    if (said == "nom" || said == "nom de la colonne" || said == "branche") return CallbackInput::Name;
    if (said == "événement" || said == "Événement") return CallbackInput::What;
    return CallbackInput::None;
}

bool callbackGets(const std::string& event, CallbackInput input)
{
    switch (input) {
        case CallbackInput::None: return false;
        case CallbackInput::X:
        case CallbackInput::Y: return event == "click" || event == "double";
        case CallbackInput::Key: return event == "key";
        case CallbackInput::Row:
        case CallbackInput::Col: {
            const IhmGesture* gesture = ihmGesture(event);
            return gesture && gesture->form == std::string("table");
        }
        case CallbackInput::Name: {
            const IhmGesture* gesture = ihmGesture(event);
            return gesture && *gesture->form && gesture->form != std::string(kPopupKind);
        }
        default: return true;
    }
}

bool callbackTakes(Type command, Type input)
{
    return command == input || convertible(command, input) || input == Type::String;
}

namespace {

// Le premier VI, parmi « root » et ceux qu'il appelle, dont le diagramme a ce bloc ; vide : aucun.
std::string blockHolder(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const char* block)
{
    for (const std::string& name : analysis.closure(root)) {
        const auto vi = project.vis.find(name);
        if (vi == project.vis.end()) continue;
        bool found = false;
        forEachNode(vi->second.diagram, [&](const Node& n) { found = found || n.type == block; });
        if (found) return name;
    }
    return std::string();
}

// Pourquoi ce VI ne peut pas être un VI de rappel du programme qui part de « root » pour cet événement, quel que soit
// l'élément ; vide s'il le peut. La phrase suit « nomme le VI de rappel « X » : ».
std::string callbackRefusal(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const std::string& name, const std::string& event)
{
    const Vi& vi = project.vis.at(name);
    const ViInterface& iface = analysis.vis.at(name).iface;
    if (iface.generic) return "c'est un VI générique, dont le type T vient de chaque appel : l'IHM ne lui en donne pas.";
    if (!vi.overload.empty() || iface.overloads.size() > 1)
        return "c'est une surcharge de la fonction « " + (iface.fn.empty() ? name : iface.fn) + " » : l'IHM ne choisit pas entre elles.";
    if (iface.repeatedInput() || iface.repeatedOutput())
        return "il a une entrée ou une sortie répétable : l'IHM ne sait pas combien lui en donner.";
    const bool texted = std::any_of(iface.inputs.begin(), iface.inputs.end(), [](const Terminal& t) { return t.texted; });
    if (iface.callSite || texted)
        return "il lit le lieu de son appel ou le texte de ses arguments (« Lieu de l'appel », « Texte de l'argument ») : l'IHM ne l'appelle d'aucun diagramme.";
    if (name == root) return "c'est le VI d'où part le programme : il s'exécute déjà, et c'est lui qui exécute l'IHM.";
    const std::vector<std::string> called = analysis.closure(name);
    if (std::find(called.begin(), called.end(), root) != called.end()) return "il appelle le VI « " + root + " », d'où part le programme, qui s'exécute déjà.";
    if (const std::string holder = blockHolder(project, analysis, name, kBlockIhmRun); !holder.empty())
        return "il exécute l'IHM (bloc « Exécuter l'IHM »" + (holder == name ? std::string() : ", dans le VI « " + holder + " »") +
               "), et c'est elle qui l'appelle. Dans un VI de rappel, « Quitter l'IHM » rend la main à celui qui l'exécute.";
    const auto value = [](Type t) { return isValueBase(t.base) && !isGeneric(t); };
    for (const Terminal& t : iface.inputs) {
        const std::string said = "son entrée « " + t.name + " » (" + typeLabel(t.type) + ")";
        const CallbackInput role = callbackInput(t.name);
        const bool text = t.type == Type::String, number = convertible(Type::I32, t.type);
        switch (callbackGets(event, role) ? role : CallbackInput::None) {
            case CallbackInput::Source:
                if (!text) return said + " reçoit " + (event == kEventValue ? "le nom de la commande" : "l'ID de l'élément") + " : il lui faut le type texte.";
                break;
            case CallbackInput::Key:
                if (!text) return said + " reçoit la touche frappée : il lui faut le type texte.";
                break;
            case CallbackInput::What:
                if (!text) return said + " reçoit ce qui est arrivé, en un mot : il lui faut le type texte.";
                break;
            case CallbackInput::Name:
                if (!text) return said + " reçoit le nom " + (callbackGets(event, CallbackInput::Row) ? "de la colonne" : "de la branche") + " : il lui faut le type texte.";
                break;
            case CallbackInput::Row:
            case CallbackInput::Col:
                if (!number) return said + " reçoit le rang de la " + (role == CallbackInput::Row ? "ligne" : "colonne") + " : il lui faut un type de nombre.";
                break;
            case CallbackInput::Time:
                if (!number) return said + " reçoit l'instant du geste, en millisecondes : il lui faut un type de nombre.";
                break;
            case CallbackInput::X:
            case CallbackInput::Y:
                if (!number) return said + " reçoit l'endroit du clic, en pixels : il lui faut un type de nombre.";
                break;
            default:
                if (!value(t.type)) return said + " ne reçoit rien de l'IHM : un VI de rappel n'a pour entrées et pour sorties que des valeurs.";
                break;
        }
    }
    for (const Terminal& t : iface.outputs)
        if (!value(t.type))
            return "sa sortie « " + t.name + " » (" + typeLabel(t.type) + ") ne va nulle part : un VI de rappel n'a pour entrées et pour sorties que des valeurs.";
    return std::string();
}

}  // namespace

bool runsIhm(const Project& project, const ProjectAnalysis& analysis, const std::string& root)
{
    return !blockHolder(project, analysis, root, kBlockIhmRun).empty() || !blockHolder(project, analysis, root, kBlockIhmProcess).empty();
}

IhmCallbacks ihmCallbacks(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const ViewLinks* links)
{
    IhmCallbacks out;
    const auto found = project.vis.find(root);
    const auto analysed = analysis.vis.find(root);
    if (found == project.vis.end() || analysed == analysis.vis.end()) return out;
    const Vi& vi = found->second;
    const ViAnalysis& va = analysed->second;
    out.runs = runsIhm(project, analysis, root);

    // Les éléments qui nomment un VI de rappel, dans leur ordre : l'événement, le VI, la variable qu'ils montrent, son rôle,
    // et comment on les dit — sur une face-avant, par le nom de leur variable, ou par l'ID d'un décor ; sur une vue, par leur
    // nom et leur sorte. Pour des onglets, c'est la variable qui dit l'onglet montré ; pour une barre de menus, celle qui
    // reçoit l'article choisi.
    struct Named {
        std::string event;
        std::string on;
        std::string field;     // le champ de sa fiche : « Au changement », « Au clic »
        std::string var;
        bool global = false;
        bool control = false;
        std::string target;    // un geste : l'élément, tel que la fenêtre le nomme, et son ID
        std::string id;
        std::string decor;     //   un décor de face-avant : son identifiant
        std::string said;
        std::string element;   // sa clé pour l'éditeur, sur une face-avant
        std::string teller;    // sur une face-avant, la sorte du décor qui règle la variable : « tabs », « menu »
    };
    std::vector<Named> named;
    // Chaque VI que nomme cet élément : n, et l'événement qui l'appelle.
    const auto take = [&](const Json& data, const Named& n) {
        forEachCallback(data, [&](const std::string& key, const std::string& called) {
            Named one = n;
            one.on = called;
            one.event = kEventValue;
            for (const IhmGesture& g : ihmGestures())
                if (key == g.key) one.event = g.event;
            one.field = elementTable().json["events"][key]["name"].asString();
            named.push_back(std::move(one));
        });
    };
    std::string ihm;   // l'IHM, telle qu'on la dit en tête d'une phrase
    // Des onglets, une barre de menus qui ne sont liés à rien : leur VI ne sera jamais appelé.
    const auto untold = [&](const Named& n, const std::string& on, bool menu) {
        out.warnings.push_back({n.said + " nomme le VI de rappel « " + on + " », qui ne sera jamais appelé : " +
                                    (menu ? "aucune variable ne reçoit l'article choisi. Donnez-lui une commande de texte (« Variable », dans sa fiche)."
                                          : "aucune variable ne dit l'onglet montré. Donnez-leur une commande (« Variable », dans leur fiche)."),
                                n.element});
    };
    if (links) {
        if (!project.hasView()) return out;
        const View& view = project.view;
        ihm = label(view);
        bool any = false;
        for (const ViewItem& item : view.items) forEachCallback(item.data, [&](const std::string&, const std::string&) { any = true; });
        // Une page écrite à la main qui garde des éléments : rien ne dit au programme quelle variable chacun règle.
        if (any && !view.drawn())
            out.warnings.push_back({ihm + " est écrite à la main : les VI de rappel de ses éléments (« on ») ne sont pas appelés. Ils le sont dans une vue dessinée.", {}});
        if (!view.drawn()) return out;
        for (const ViewItem& item : view.items) {
            Named n;
            n.said = ihm + " : l'élément « " + item.id + " » (" + viewKindName(item.kind) + ")";
            n.target = gestureTarget(item.id);
            n.id = item.id;
            const std::map<std::string, std::string>& bound = item.kind == "tabs" ? links->paged : item.kind == "menu" ? links->picked : links->shown;
            if (const auto shown = bound.find(item.id); shown != bound.end()) {
                const auto local = links->bound.find(shown->second);
                const auto global = links->globals.find(shown->second);
                if (local != links->bound.end() || global != links->globals.end()) {
                    n.var = shown->second;
                    n.global = local == links->bound.end();
                    n.control = n.global ? global->second : local->second;
                }
            } else if (const std::string on = item.data[kPanelOn].asString(); !on.empty() && decorBinds(item.kind) && item.var.empty()) {
                // Un élément qui n'est lié à rien : viewLinks le dit. Des onglets, une barre de menus s'en passent d'ordinaire.
                untold(n, on, item.kind == "menu");
            }
            take(item.data, n);
        }
    } else {
        // Un VI qui ne s'exécute pas seul n'a pas de programme qui parte de lui.
        if (!vi.hasCallbacks() || !faceRefusal(project, analysis, root).empty()) return out;
        ihm = "La face-avant";
        const std::map<std::string, bool> bound = faceBindings(vi, va);
        const LiveGlobals globals = vi.hasPanelGlobals() ? faceGlobals(project, analysis, root).bound : LiveGlobals();
        for (const PanelItem& item : vi.panel) {
            if (item.data["hidden"].asBool(false)) continue;   // un élément retiré de la face-avant ne se règle pas
            Named n;
            if (!item.id.empty()) {
                n.said = "Le décor « " + faceDecorSaid(vi, item.id) + " »";
                n.element = "d:" + item.id;
                n.target = gestureTarget(item.id);
                n.id = item.name;
                n.decor = item.id;
                if (const char* teller = panelTeller(item)) {
                    // La variable qu'il règle n'a pas à se voir : la face-avant l'a, montrée ou non.
                    n.teller = item.data["kind"].asString();
                    const std::string set = item.data[teller].asString();
                    n.global = !vi.findVariable(set);
                    const auto role = n.global ? globals.find(set) : bound.find(set);
                    if (role != (n.global ? globals.end() : bound.end())) {
                        n.var = set;
                        n.control = role->second;
                    } else if (const std::string on = item.data[kPanelOn].asString(); !on.empty()) {
                        untold(n, on, n.teller == "menu");
                    }
                }
                take(item.data, n);
                continue;
            }
            n.global = item.var.empty();
            n.var = n.global ? item.global : item.var;
            const auto role = n.global ? globals.find(n.var) : bound.find(n.var);
            if (role == (n.global ? globals.end() : bound.end())) continue;   // rien que la face-avant montre : faceGlobals le dit
            n.control = role->second;
            n.element = (n.global ? "g:" : "v:") + n.var;
            n.target = n.var;
            take(item.data, n);
        }
    }
    if (named.empty()) return out;

    // Ce que l'IHM montre, pour dire d'un élément s'il prend le clavier, si c'est un tableur, un arbre, un cadre web. asked : ce
    // geste le demande ; sinon, on s'en passe.
    const bool pages = links ? hasWebFrame(project.view)
                             : std::any_of(vi.panel.begin(), vi.panel.end(), [](const PanelItem& i) { return i.data["style"].asString() == kWebKind || i.data["kind"].asString() == kWebKind; });
    const auto asked = [pages](const std::string& event) {
        const IhmGesture* gesture = ihmGesture(event);
        return takesKeys(event) || (gesture && *gesture->form) || (pages && event != kEventValue);
    };
    const bool seen = std::any_of(named.begin(), named.end(), [&](const Named& n) { return asked(n.event); });
    const IhmShown ground = !seen ? IhmShown() : links ? viewShown(project, analysis, *links) : faceShown(project, analysis, root);
    const auto elementOf = [&](const Named& n) -> const IhmElement* {
        if (links || !n.decor.empty()) {
            const std::map<std::string, IhmElement>& from = links ? ground.elements : ground.decors;
            const auto it = from.find(links ? n.id : n.decor);
            return it == from.end() ? nullptr : &it->second;
        }
        const std::map<std::string, std::vector<IhmElement>>& from = n.global ? ground.globals : ground.vars;
        const auto it = from.find(n.var);
        return it == from.end() || it->second.empty() ? nullptr : &it->second.front();
    };
    // Pourquoi l'élément n'aura jamais ce geste ; vide s'il le peut.
    const auto never = [&](const Named& n) {
        const IhmElement* e = asked(n.event) ? elementOf(n) : nullptr;
        return e ? ihmNever(n.event, *e) : std::string();
    };
    std::map<std::string, std::string> refusals;   // par VI nommé : pourquoi il ne convient à aucun élément ; vide : il convient
    std::set<std::string> told;                    // ce qui est déjà dit d'un VI
    for (Named& n : named) {
        const bool gesture = n.event != kEventValue;
        const VarInfo* v = nullptr;
        if (n.global) {
            if (const auto g = analysis.globals.find(n.var); g != analysis.globals.end()) v = &g->second;
        } else if (const auto local = va.vars.find(n.var); local != va.vars.end()) {
            v = &local->second;
        }
        if (!v && !gesture) continue;   // un élément qui n'est lié à rien ne se règle pas (viewLinks, faceGlobals le disent) ; un geste s'en passe
        if (n.said.empty() && v) n.said = (n.global ? "La variable globale « " : "« ") + v->name + " »";
        if (n.id.empty() && v) n.id = v->name;
        const std::string names = n.said + " nomme le VI de rappel « " + n.on + " »" + (gesture ? " (« " + n.field + " »)" : std::string());
        if (!project.vis.count(n.on) || !analysis.vis.count(n.on)) {
            out.errors.push_back({names + ", qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche" + (gesture ? std::string() : " (« " + n.field + " »)") +
                                      ", ou retirez-le.",
                                  n.element});
            continue;
        }
        if (!gesture && !n.control) {
            out.warnings.push_back({names + ", qui ne sera jamais appelé : " + (links || !n.teller.empty() ? "il montre" : "c'est") + " un indicateur, que l'utilisateur ne règle pas.",
                                    n.element});
            continue;
        }
        // Sur une vue, viewLinks refuse une variable qui ne convient pas ; sur une face-avant, le décor ne la règle pas.
        if (!gesture && !n.teller.empty() && v->type != Type::String && !(n.teller == "tabs" && isNumeric(v->type))) {
            out.warnings.push_back({names + ", qui ne sera jamais appelé : « " + v->name + " » (" + typeLabel(v->type) + ") " +
                                        (n.teller == "menu" ? "ne reçoit pas le nom d'un article. Il faut un texte." : "ne dit pas un onglet. Il faut un nombre ou un texte."),
                                    n.element});
            continue;
        }
        if (const std::string why = never(n); !why.empty()) {
            out.warnings.push_back({names + ", qui ne sera jamais appelé : " + why + ".", n.element});
            continue;
        }
        if (const IhmElement* e = pages ? elementOf(n) : nullptr; e && keptByPage(n.event, *e))
            out.warnings.push_back({names + ", que sa page n'appellera pas : ce qu'on y fait est à elle.", n.element});
        const std::string call = n.event + "\n" + n.on;
        if (!refusals.count(call)) refusals[call] = callbackRefusal(project, analysis, root, n.on, n.event);
        if (!refusals[call].empty()) {
            // Une fois par VI et par raison : ce qui l'écarte ne tient pas à l'élément.
            if (told.insert("refus\n" + n.on + "\n" + refusals[call]).second) out.errors.push_back({names + " : " + refusals[call], n.element});
            continue;
        }
        // Sa valeur, et celle d'avant : du type de la variable.
        for (const Terminal& t : analysis.vis.at(n.on).iface.inputs) {
            const CallbackInput role = callbackInput(t.name);
            if (!v || (role != CallbackInput::Value && role != CallbackInput::Before) || callbackTakes(v->type, t.type)) continue;
            out.errors.push_back({names + ", dont l'entrée « " + t.name + " » (" + typeLabel(t.type) + ") ne reçoit pas sa valeur (" + typeLabel(v->type) +
                                      ") : donnez à cette entrée ce type, un type où il se convertit, ou le type texte, qui reçoit toute valeur écrite comme par « Afficher ».",
                                  n.element});
        }
        if (const std::string holder = blockHolder(project, analysis, n.on, kBlockIhmProcess); !holder.empty() && told.insert("traite\n" + n.on).second)
            out.warnings.push_back({names + ", qui traite les événements (bloc « Traiter les événements »" + (holder == n.on ? std::string() : ", dans le VI « " + holder + " »") +
                                        ") : dans un VI de rappel, ce bloc ne traite rien — les événements attendent que le VI ait fini.",
                                    n.element});
        auto row = std::find_if(out.rows.begin(), out.rows.end(), [&](const IhmCallback& r) {
            return r.event == n.event && (gesture ? r.target == n.target : r.global == n.global && r.id == n.var);
        });
        if (row == out.rows.end()) {
            IhmCallback fresh;
            fresh.event = n.event;
            if (gesture) {
                fresh.target = n.target;
                fresh.source = n.id;
            }
            if (v) {
                fresh.id = n.var;
                fresh.global = n.global;
                fresh.name = v->name;
                fresh.type = v->type;
            }
            out.rows.push_back(std::move(fresh));
            row = out.rows.end() - 1;
        }
        if (!among(row->vis, n.on)) row->vis.push_back(n.on);
    }
    if (!out.rows.empty() && !out.runs)
        out.warnings.push_back({ihm + " a des VI de rappel, et aucun VI du programme n'exécute l'IHM : aucun ne sera appelé. Posez « Exécuter l'IHM » (famille IHM) dans le "
                                      "diagramme du VI « " + root + " », ou « Traiter les événements » dans sa boucle.",
                                {}});
    return out;
}

void checkIhmCallbacks(const Project& project, ProjectAnalysis& result, const ViewLinks* links)
{
    const auto report = [&](const char* severity, const std::string& vi, const IhmRemark& said) {
        Diagnostic d;
        d.severity = severity;
        d.vi = vi;
        d.message = said.message;
        d.element = said.element;
        result.diagnostics.push_back(d);
    };
    // La face-avant de chaque VI, comme si le programme partait de lui : c'est le cas du VI principal dont elle est l'IHM,
    // et de tout VI qu'on exécute seul.
    for (const auto& kv : project.vis) {
        if (!kv.second.hasCallbacks()) continue;
        const IhmCallbacks face = ihmCallbacks(project, result, kv.first, nullptr);
        for (const IhmRemark& e : face.errors) report("error", kv.first, e);
        for (const IhmRemark& w : face.warnings) report("warning", kv.first, w);
    }
    if (!links) return;
    const IhmCallbacks view = ihmCallbacks(project, result, project.mainVi, links);
    for (const IhmRemark& e : view.errors) report("error", std::string(), e);
    for (const IhmRemark& w : view.warnings) report("warning", std::string(), w);
}

bool viewNames(const Project& project, const Variable& global)
{
    if (!project.hasView()) return false;
    const auto main = project.vis.find(project.mainVi);
    const auto names = [&](const std::string& said) {
        if (said.empty() || (said != global.id && said != global.name)) return false;
        // Une variable du VI principal l'emporte : c'est elle que la vue nomme alors.
        if (main != project.vis.end())
            for (const Variable& v : main->second.variables)
                if (v.id == said || v.name == said) return false;
        return true;
    };
    const View& view = project.view;
    if (names(view.window["stop"].asString()) || names(view.window["screen"].asString())) return true;
    for (const ViewVar& vv : view.vars)
        if (names(vv.var)) return true;
    for (const ViewItem& item : view.items) {
        for (const Json& rule : item.data["rules"].items())   // un de ses réglages suit une variable
            if (names(rule["var"].asString())) return true;
        // Un décor ne nomme pas d'autre variable — sauf des onglets, celle qui dit l'onglet montré, et une barre de menus,
        // celle qui reçoit l'article choisi.
        if (isViewDecor(item.kind) && !decorBinds(item.kind)) continue;
        if (names(item.var)) return true;
        if (item.data["more"].isArray())
            for (const Json& mj : item.data["more"].items())
                if (names(mj.asString())) return true;
    }
    return false;
}

namespace {

// Le thème que la vue donne à la fenêtre du programme : « light », « dark », ou « system ».
std::string viewTheme(const View& view)
{
    const std::string theme = view.window["theme"].asString();
    return theme == "dark" || theme == "system" ? theme : "light";
}

}  // namespace

std::string viewJson(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, bool elements)
{
    const View& view = project.view;
    // La page dessine des éléments de l'outil : ceux du modèle, ou ceux que nomme une page écrite à la main.
    const bool kit = view.drawn() || elements;
    Json j = Json::object();
    j.set("format", Json(1));
    j.set("project", Json(project.name));
    j.set("vi", Json(project.mainVi));
    j.set("view", Json(view.name));
    const std::string title = view.window["title"].asString();
    j.set("title", Json(title.empty() ? project.name : title));
    j.set("w", view.window["w"]);
    j.set("h", view.window["h"]);
    const std::string start = view.window["start"].asString();
    j.set("start", Json(start == "maximized" || start == "fullscreen" ? start : "sized"));
    j.set("fit", Json(view.window["fit"].asString() == "scale" ? "scale" : "fixed"));
    j.set("end", Json(view.window["end"].asString() == "close" ? "close" : "stay"));
    // Le thème de la fenêtre, quand la vue en demande un : une vue claire ne dit rien, et sa page reste celle d'avant.
    if (viewTheme(view) != "light") j.set("theme", Json(viewTheme(view)));
    if (!links.stop.empty()) j.set("stop", Json(links.stop));
    // La variable qui dit l'écran montré, par son identifiant.
    if (!links.screen.empty()) j.set("screen", Json(links.screen));
    // L'icône de la fenêtre, quand la vue en a une sans que sa page la nomme (filaire.js).
    for (const ViewFile& f : view.files)
        if (f.path == kIcon) j.set("icon", Json(f.path));
    // Une fenêtre de bureau, et ses réglages à elle : la page d'un navigateur n'en ferait rien, et ne les reçoit pas.
    if (viewDesktop(view)) {
        j.set("desktop", Json(true));
        for (const char* off : kDesktopOffs)
            if (view.window[off].isBool() && !view.window[off].asBool()) j.set(off, Json(false));
        if (view.window["top"].asBool()) j.set("top", Json(true));
    }
    Json variables = Json::array();
    const auto vi = project.vis.find(project.mainVi);
    const auto va = analysis.vis.find(project.mainVi);
    if (vi != project.vis.end() && va != analysis.vis.end()) {
        // Dans l'ordre où le VI les déclare.
        for (const Variable& v : vi->second.variables) {
            const auto bound = links.bound.find(v.id);
            const auto info = va->second.vars.find(v.id);
            if (bound == links.bound.end() || info == va->second.vars.end()) continue;
            Json vj = Json::object();
            vj.set("id", Json(v.id));
            vj.set("name", Json(v.name));
            vj.set("scope", Json(v.scope));
            vj.set("role", Json(bound->second ? "control" : "indicator"));
            vj.set("type", Json(typeId(info->second.type)));
            vj.set("shape", shapeOf(info->second.type, analysis));
            // Une vue dessinée montre chaque variable avant que le programme ait rien dit : sa valeur initiale, et la base
            // dans laquelle un entier s'écrit.
            if (kit) {
                if (!v.def.isNull()) vj.set("default", v.def);
                if (!v.base.empty()) vj.set("base", Json(v.base));
                if (bound->second) pathJson(info->second, vj);
            }
            variables.push(vj);
        }
    }
    // Les variables globales liées, dans l'ordre où le projet les déclare.
    for (const Variable& g : project.globals) {
        const auto bound = links.globals.find(g.id);
        const auto info = analysis.globals.find(g.id);
        if (bound == links.globals.end() || info == analysis.globals.end()) continue;
        Json vj = Json::object();
        vj.set("id", Json(g.id));
        vj.set("name", Json(g.name));
        vj.set("scope", Json("global"));
        if (g.constant) vj.set("const", Json(true));
        vj.set("role", Json(bound->second ? "control" : "indicator"));
        vj.set("type", Json(typeId(info->second.type)));
        vj.set("shape", shapeOf(info->second.type, analysis));
        if (kit) {
            if (!g.def.isNull()) vj.set("default", g.def);
            if (!g.base.empty()) vj.set("base", Json(g.base));
            if (bound->second) pathJson(info->second, vj);
        }
        variables.push(vj);
    }
    j.set("variables", variables);
    if (view.drawn()) {
        // Ses éléments, chacun avec l'identifiant de la variable qu'il montre ; les types du projet, dont ils dessinent les
        // clusters et les énumérations ; la feuille de style et le script de l'utilisateur, s'ils sont dans le dossier.
        j.set("drawn", Json(true));
        Json items = Json::array();
        for (const ViewItem& item : view.items) {
            Json ij = programItem(item.data);
            const auto shown = links.shown.find(item.id);
            const auto paged = links.paged.find(item.id);
            const auto picked = links.picked.find(item.id);
            if (shown != links.shown.end()) ij.set("var", Json(shown->second));
            else if (paged != links.paged.end()) ij.set("var", Json(paged->second));     // la variable qui dit l'onglet montré
            else if (picked != links.picked.end()) ij.set("var", Json(picked->second));   // celle qui reçoit l'article choisi
            else ij.remove("var");
            ij.remove("more");
            if (const auto more = links.more.find(item.id); more != links.more.end() && !more->second.empty()) {
                Json list = Json::array();
                for (const std::string& id : more->second) list.push(Json(id));
                ij.set("more", list);
            }
            ij.remove("rules");
            if (const auto rules = links.rules.find(item.id); rules != links.rules.end()) ij.set("rules", rules->second);
            // Une fenêtre de bureau ne lit pas la table des éléments : la forme qu'elle ne dessine pas encore lui dit par
            // quoi la remplacer (desktopStandIn). Une page, qui dessine toutes les formes, ne reçoit rien de plus.
            if (viewDesktop(view) && !desktopDraws(item.kind) && item.kind != "html") {
                const std::string other = desktopStandIn(item.kind);
                if (!other.empty()) {
                    ij.set("fallback", Json(other));
                    standInDefaults(item.kind, other, ij);
                }
            }
            items.push(ij);
        }
        j.set("items", items);
    }
    if (kit) {
        // Ses écrans, dans l'ordre, chacun avec son titre (à défaut, son nom) : le premier est montré au départ. Une page
        // écrite à la main qui garde les éléments de l'outil les reçoit aussi : ses boîtes disent leur écran (data-screen).
        if (!view.screens.empty()) {
            Json screens = Json::array();
            for (const ViewScreen& screen : view.screens) {
                Json sj = Json::object();
                sj.set("id", Json(screen.id));
                sj.set("title", Json(screen.title.empty() ? screen.id : screen.title));
                screens.push(sj);
            }
            j.set("screens", screens);
        }
        Json types = Json::array();
        for (const TypeDef& t : project.types) types.push(t.toJson());
        j.set("types", types);
        // La feuille de style et le script de l'utilisateur, que la page charge une fois la vue dessinée. Une fenêtre de
        // bureau ne les lit pas : l'aperçu de sa vue, joué dans un navigateur, ne les charge pas non plus.
        Json own = Json::array();
        for (const char* file : {kOwnStyle, kOwnScript})
            if (!viewDesktop(view) && std::any_of(view.files.begin(), view.files.end(), [&](const ViewFile& f) { return f.path == file; })) own.push(Json(file));
        j.set("own", own);
    }
    return j.dump();
}

namespace {

// Ce fichier du dossier d'une vue est-il une page — et charge-t-elle le module des éléments de l'outil ?
bool isPageName(const std::string& path)
{
    const std::string lower = toLowerAscii(path);
    return endsWith(lower, ".html") || endsWith(lower, ".htm");
}
bool namesKit(const std::string& path, const std::string& data) { return isPageName(path) && data.find(kKitModule) != std::string::npos; }

}  // namespace

bool viewKeepsElements(const View& view)
{
    if (view.drawn()) return false;
    for (const ViewFile& file : view.files) {
        std::string data;
        if (isPageName(file.path) && readFile(view.dir / toPath(file.path), data) && namesKit(file.path, data)) return true;
    }
    return false;
}

bool ihmPicksFiles(const Project& project, const ProjectAnalysis& analysis, const std::string& root, const IhmShown& shown, bool view)
{
    // La valeur de cette variable est-elle un chemin du disque ?
    const auto isPath = [&](const std::string& id, bool global) {
        if (global) {
            const auto g = analysis.globals.find(id);
            return g != analysis.globals.end() && !g->second.path.empty();
        }
        const auto vi = analysis.vis.find(root);
        if (vi == analysis.vis.end()) return false;
        const auto v = vi->second.vars.find(id);
        return v != vi->second.vars.end() && !v->second.path.empty();
    };
    for (const auto* where : {&shown.vars, &shown.globals}) {
        for (const auto& kv : *where) {
            for (const IhmElement& e : kv.second) {
                if (!e.control || e.type != Type::String) continue;
                if (e.kind == "files") return true;
                // Un champ de texte d'une ligne : ce que dit sa fiche, sinon ce qu'attend le diagramme (wishOf, web/js/files.js).
                if (e.kind != "text" || e.data["lines"].asInt(1) > 1) continue;
                const std::string browse = e.data["browse"].asString();
                if (browse != "none" && (!browse.empty() || isPath(kv.first, where == &shown.globals))) return true;
            }
        }
    }
    // Une page écrite à la main qui garde les éléments de l'outil ne dit les siens que dans son texte.
    if (!view || project.view.drawn() || !viewKeepsElements(project.view)) return false;
    for (const std::string& id : shown.commands)
        if (isPath(id, analysis.globals.count(id) > 0)) return true;
    for (const ViewFile& file : project.view.files) {
        std::string data;
        if (isPageName(file.path) && readFile(project.view.dir / toPath(file.path), data) && namesKit(file.path, data) &&
            (data.find("browse") != std::string::npos || data.find("files") != std::string::npos)) return true;
    }
    return false;
}

bool ihmShowsPages(const Project& project, const IhmShown& shown, bool view)
{
    if (view && project.view.drawn()) return hasWebFrame(project.view);
    for (const auto* where : {&shown.vars, &shown.globals})
        for (const auto& kv : *where)
            for (const IhmElement& e : kv.second)
                if (e.kind == kWebKind) return true;
    // Sur la face-avant d'un VI, un cadre sans variable est un décor.
    for (const auto& kv : shown.decors)
        if (kv.second.kind == kWebKind) return true;
    // Une page écrite à la main qui garde les éléments de l'outil ne dit les siens que dans son texte : « "kind":"web" ».
    if (!view || !viewKeepsElements(project.view)) return false;
    for (const ViewFile& file : project.view.files) {
        std::string data;
        if (!isPageName(file.path) || !readFile(project.view.dir / toPath(file.path), data) || !namesKit(file.path, data)) continue;
        for (const char* said : {"\"web\"", "'web'", "&quot;web&quot;"})
            if (data.find(said) != std::string::npos) return true;
    }
    return false;
}

bool viewAssets(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, std::vector<ViewAsset>& out, std::string& err, const ViewTexts* texts)
{
    const View& view = project.view;
    out.clear();
    // Les fichiers du dossier d'abord : c'est eux qui disent si une page écrite à la main garde les éléments de l'outil.
    std::vector<ViewAsset> files;
    bool elements = false;
    for (const ViewFile& file : view.files) {
        ViewAsset asset;
        const auto given = texts ? texts->find(file.path) : ViewTexts::const_iterator();
        if (texts && given != texts->end()) {
            asset.data = given->second;
        } else if (!readFile(view.dir / toPath(file.path), asset.data)) {
            err = "Le fichier " + where(view) + "/" + file.path + " de la vue ne se lit plus.";
            return false;
        }
        if (!view.drawn() && namesKit(file.path, asset.data)) elements = true;
        // La page : c'est « / », que le serveur du programme rend sous le nom index.html. Un index.html qui n'est pas la page
        // n'est pas servi.
        if (file.path == "index.html" && view.page != "index.html") continue;
        asset.name = file.path == view.page ? "index.html" : file.path;
        asset.type = mimeOf(file.path);
        if (file.path == view.page && view.page != "index.html") asset.alias = file.path;
        files.push_back(std::move(asset));
    }
    // Une vue dessinée : la page qui la dessine, sa feuille de style et ses modules, pris dans l'outil. Une page écrite à
    // la main qui garde les éléments de l'outil : les mêmes, sans la page. Une autre : de quoi montrer les popups du programme.
    for (const auto& file : kDrawnPage) {
        const std::string name = file[0];
        const bool page = name == "index.html";
        const bool dialogs = std::any_of(std::begin(kDialogFiles), std::end(kDialogFiles), [&](const char* one) { return name == one; });
        if (!view.drawn() && (page || !(elements || dialogs))) continue;
        ViewAsset asset;
        asset.name = name;
        asset.type = file[2];
        if (!loadResource(file[1], asset.data)) {
            err = std::string("ressource interne manquante : ") + file[1];
            return false;
        }
        // La page dit son thème sur sa première balise : il est là avant que rien ne soit dessiné. Une vue claire
        // garde la page de l'outil, à l'octet près.
        if (page && viewTheme(view) != "light") {
            const std::size_t at = asset.data.find(kPageRoot);
            if (at == std::string::npos || asset.data.find(kPageRoot, at + 1) != std::string::npos) {
                err = std::string("ressource interne inattendue : ") + file[1] + " n'a pas sa balise <html> telle que le thème de la vue l'attend";
                return false;
            }
            asset.data.insert(at + std::string(kPageRoot).size() - 1, " data-theme-pref=\"" + viewTheme(view) + "\"");
        }
        out.push_back(std::move(asset));
    }
    for (ViewAsset& asset : files) out.push_back(std::move(asset));
    ViewAsset library;
    library.name = "filaire.js";
    library.type = "text/javascript; charset=utf-8";
    if (!loadResource("web/js/filaire.js", library.data)) {
        err = "ressource interne manquante : web/js/filaire.js";
        return false;
    }
    out.push_back(std::move(library));
    ViewAsset known;
    known.name = "vue.json";
    known.type = "application/json; charset=utf-8";
    known.data = viewJson(project, analysis, links, elements);
    out.push_back(std::move(known));
    return true;
}

bool viewDesktopAssets(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, std::vector<ViewAsset>& out, std::string& err)
{
    const View& view = project.view;
    out.clear();
    ViewAsset known;
    known.name = "vue.json";
    known.type = "application/json; charset=utf-8";
    known.data = viewJson(project, analysis, links);
    out.push_back(std::move(known));
    // Les images que ses éléments nomment, une fois chacune, et son icône : ce que la fenêtre sait lire, et rien d'autre du
    // dossier — ni page, ni feuille de style, ni script. Avec un cadre web, tout le dossier : la page qu'il ouvre dans le
    // navigateur y est peut-être, avec ce qu'elle nomme.
    const bool whole = hasWebFrame(view);
    std::set<std::string> wanted;
    for (const ViewItem& item : view.items)
        for (const std::string& src : picturesOf(item.data))
            if (desktopReads(src)) wanted.insert(src);
    wanted.insert(kIcon);
    for (const ViewFile& file : view.files) {
        if (whole ? viewKeepsName(file.path) : !wanted.count(file.path)) continue;
        ViewAsset asset;
        if (!readFile(view.dir / toPath(file.path), asset.data)) {
            err = "Le fichier " + where(view) + "/" + file.path + " de la vue ne se lit plus.";
            return false;
        }
        asset.name = file.path;
        asset.type = mimeOf(file.path);
        out.push_back(std::move(asset));
    }
    return true;
}

bool generateViewPage(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, GeneratedFile& out, std::string& err)
{
    const View& view = project.view;
    const bool desktop = viewDesktop(view);
    std::vector<ViewAsset> assets;
    if (!(desktop ? viewDesktopAssets(project, analysis, links, assets, err) : viewAssets(project, analysis, links, assets, err))) return false;
    std::string s = desktop ? banner("vue.json, ce que l'outil sait de l'IHM « " + view.name + " » (" + where(view) +
                                     "), et les images qu'elle nomme. Le programme les lit lui-même pour dessiner sa fenêtre de bureau.")
                            : banner(std::string("la page de l'IHM : ") + (view.drawn() ? "la page qui dessine l'IHM « " : "les fichiers de l'IHM « ") + view.name + " » (" +
                                     where(view) + "), filaire.js et vue.json, que le programme sert lui-même à sa fenêtre.");
    s += "#include <cstddef>\n\n#include \"panel_transport.h\"\n\nnamespace {\n";
    std::string table;
    std::size_t k = 0;
    for (const ViewAsset& asset : assets) {
        // Un zéro de plus à la fin : jamais de tableau vide.
        s += "\n// " + asset.name + "\nconst unsigned char kData" + std::to_string(k) + "[] = {" + byteList(asset.data) + "\n0};\n";
        for (const std::string& name : {asset.name, asset.alias})
            if (!name.empty())
                table += "    {" + cppStringLiteral(name) + ", " + cppStringLiteral(asset.type) + ", kData" + std::to_string(k) + ", " + std::to_string(asset.data.size()) + "},\n";
        ++k;
    }
    s += "\nconst fl::panel::Asset kPage[] = {\n" + table + "};\n\n}  // namespace\n\nnamespace flrt {\n\n";
    s += "const fl::panel::Asset* ihm_page(std::size_t& count)\n{\n    count = sizeof kPage / sizeof kPage[0];\n    return kPage;\n}\n\n}  // namespace flrt\n";
    out = {"fl_ihm_page.cpp", s};
    return true;
}

bool starterView(std::vector<std::pair<std::string, std::string>>& files, std::string& err)
{
    files.clear();
    std::string data;
    if (!loadResource(std::string("resources/vue/") + kViewFile, data)) {
        err = std::string("ressource interne manquante : resources/vue/") + kViewFile;
        return false;
    }
    files.push_back({kViewFile, data});
    return true;
}

bool starterPage(std::string& html, std::string& err)
{
    if (loadResource("resources/vue/index.html", html)) return true;
    err = "ressource interne manquante : resources/vue/index.html";
    return false;
}

}  // namespace fl
