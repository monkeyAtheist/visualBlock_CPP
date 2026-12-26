#include "view.h"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <map>
#include <set>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "resources.h"

namespace fl {

const char* const kIhmDir = "ihm";
const char* const kViewFile = "vue.ihm.json";
const char* const kViewName = "principale";
const int kViewFormat = 1;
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

// Les fichiers que le programme sert lui-même sous ces noms, et les adresses de son serveur (panel_transport.h) : un
// fichier du dossier ne peut pas les porter.
const char* const kReserved[] = {"filaire.js", "vue.json", "state", "set", "hello", "bye", "answer"};

std::string where(const View& view)
{
    return std::string(kIhmDir) + "/" + view.name;
}

std::string label(const View& view)
{
    return "La vue web « " + view.name + " »";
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
std::string mimeOf(const std::string& path)
{
    static const std::pair<const char*, const char*> kTypes[] = {
        {".html", "text/html; charset=utf-8"},       {".htm", "text/html; charset=utf-8"},  {".css", "text/css; charset=utf-8"},
        {".js", "text/javascript; charset=utf-8"},   {".mjs", "text/javascript; charset=utf-8"},
        {".json", "application/json; charset=utf-8"}, {".txt", "text/plain; charset=utf-8"}, {".csv", "text/csv; charset=utf-8"},
        {".svg", "image/svg+xml"},                   {".png", "image/png"},                 {".jpg", "image/jpeg"},
        {".jpeg", "image/jpeg"},                     {".gif", "image/gif"},                 {".webp", "image/webp"},
        {".ico", "image/x-icon"},                    {".bmp", "image/bmp"},                 {".woff2", "font/woff2"},
        {".woff", "font/woff"},                      {".ttf", "font/ttf"},                  {".otf", "font/otf"},
        {".mp3", "audio/mpeg"},                      {".wav", "audio/wav"},                 {".ogg", "audio/ogg"},
        {".mp4", "video/mp4"},                       {".webm", "video/webm"},               {".wasm", "application/wasm"},
        {".pdf", "application/pdf"},                 {".xml", "application/xml; charset=utf-8"},
    };
    const std::string lower = toLowerAscii(path);
    for (const auto& t : kTypes)
        if (endsWith(lower, t.first)) return t.second;
    return "application/octet-stream";
}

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
    return n < low ? low : n > high ? high : static_cast<int>(n + 0.5);
}

// La fenêtre : ce qu'on en connaît, et rien d'autre — comme l'IHM d'une face-avant (Vi::fromJson).
Json readWindow(const Json& wj)
{
    Json window = Json::object();
    std::string title = wj["title"].asString();
    if (title.size() > kMaxViewTitle) {
        // Coupé entre deux caractères, jamais au milieu de l'un d'eux.
        std::size_t cut = kMaxViewTitle;
        while (cut > 0 && (static_cast<unsigned char>(title[cut]) & 0xC0) == 0x80) --cut;
        title.resize(cut);
    }
    if (!trim(title).empty()) window.set("title", Json(trim(title)));
    window.set("w", Json(whole(wj["w"], kMinViewSide, kMaxViewSide, kViewWidth)));
    window.set("h", Json(whole(wj["h"], kMinViewSide, kMaxViewSide, kViewHeight)));
    const std::string start = wj["start"].asString();
    if (start == "maximized" || start == "fullscreen") window.set("start", Json(start));
    if (wj["fit"].asString() == "scale") window.set("fit", Json("scale"));
    if (wj["end"].asString() == "close") window.set("end", Json("close"));
    if (!wj["stop"].asString().empty()) window.set("stop", Json(wj["stop"].asString()));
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
        bool reserved = false;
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
        view.problems.push_back("Les fichiers de la vue web « " + view.name + " » pèsent " + megabytes(total) + " : le programme les emporte, et sa compilation devient trop "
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

View loadView(const fs::path& projectDir, const std::string& name)
{
    View view;
    view.name = name;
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
    std::string text;
    if (!readFile(view.dir / kViewFile, text)) {
        view.problems.push_back(label(view) + " : son modèle, " + model + ", n'existe pas ou ne se lit pas.");
        return view;
    }
    Json j;
    try {
        j = Json::parse(text);
    } catch (const JsonError& e) {
        view.problems.push_back(model + " : " + e.what());
        return view;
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
    view.window = readWindow(j["window"]);
    view.hasItems = j["items"].isArray();
    view.page = j["page"].asString();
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
    listFiles(view);
    // La page : un fichier du dossier, à sa racine — c'est à « / » que le programme la sert, et ses liens partent de là.
    if (view.page.empty()) {
        view.problems.push_back(view.hasItems ? label(view) + " décrit des éléments (« items »), que seul l'éditeur visuel saura dessiner : cette version de l'outil ne sert "
                                                                "qu'une page écrite à la main (« page »)."
                                              : label(view) + " ne nomme pas sa page : ajoutez « \"page\": \"index.html\" » à " + model + ".");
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
    return view;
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
    // Une variable que la vue nomme : par son identifiant, sinon par son nom. (Dans un VI, deux variables ne portent pas le
    // même nom, et aucune celui d'une globale du projet : l'analyse le refuse.)
    const auto find = [&](const std::string& said, std::string& why) -> const VarInfo* {
        if (const auto it = va.vars.find(said); it != va.vars.end() && it->second.scope != "global") return &it->second;
        for (const auto& kv : va.vars)
            if (kv.second.name == said && kv.second.scope != "global") return &kv.second;
        const bool global = std::any_of(project.globals.begin(), project.globals.end(), [&](const Variable& g) { return g.id == said || g.name == said; });
        why = global ? "c'est une variable globale du projet, et seules les variables " + ofMain + " se lient à une vue."
                     : main + " n'a pas de variable « " + said + " » (ni de ce nom, ni de cet identifiant).";
        return nullptr;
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
        const bool local = v->scope == "local";
        const bool control = local ? vv.role == "control" : v->scope != "out";
        if (!local && !vv.role.empty() && (vv.role == "control") != control) {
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
        links.bound[v->id] = control;
    }
    // La commande d'arrêt : une commande booléenne parmi les variables liées.
    const std::string stop = view.window["stop"].asString();
    if (!stop.empty()) {
        std::string why;
        const VarInfo* v = find(stop, why);
        const auto bound = v ? links.bound.find(v->id) : links.bound.end();
        const std::string said = "La commande d'arrêt de la vue web « " + view.name + " » (« stop » : « " + stop + " »)";
        if (v && bound != links.bound.end() && bound->second && v->type == Type::Bool) links.stop = v->id;
        else if (v) links.errors.push_back(said + " n'est pas une commande booléenne " + ofMain + ".");
        else links.errors.push_back(said + " : " + why);
    }
    return links;
}

void checkView(const Project& project, ProjectAnalysis& result)
{
    if (project.ihmKind.empty()) return;
    const auto report = [&](const char* severity, const std::string& message) {
        Diagnostic d;
        d.severity = severity;
        d.message = message;
        result.diagnostics.push_back(d);
    };
    if (!project.hasView()) {
        report("error", "project.json : l'IHM « " + project.ihmKind + " » n'est pas connue de cette version de l'outil (« web », une vue web).");
        return;
    }
    if (project.isLibrary()) {
        report("warning", "Le projet produit une bibliothèque, qui n'a pas d'IHM : sa vue web « " + project.view.name + " » ne sert pas.");
        return;
    }
    const ViewLinks links = viewLinks(project, result);
    for (const std::string& e : links.errors) report("error", e);
    for (const std::string& w : links.warnings) report("warning", w);
}

std::string viewJson(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links)
{
    const View& view = project.view;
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
    if (!links.stop.empty()) j.set("stop", Json(links.stop));
    // L'icône de la fenêtre, quand la vue en a une sans que sa page la nomme (filaire.js).
    for (const ViewFile& f : view.files)
        if (f.path == "favicon.ico") j.set("icon", Json(f.path));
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
            variables.push(vj);
        }
    }
    j.set("variables", variables);
    return j.dump();
}

bool generateViewPage(const Project& project, const ProjectAnalysis& analysis, const ViewLinks& links, GeneratedFile& out, std::string& err)
{
    const View& view = project.view;
    std::string s = banner("la page de l'IHM : les fichiers de la vue web « " + view.name + " » (" + where(view) +
                           "), filaire.js et vue.json, que le programme sert lui-même à sa fenêtre.");
    s += "#include <cstddef>\n\n#include \"panel_transport.h\"\n\nnamespace {\n";
    std::string table;
    std::size_t k = 0;
    const auto add = [&](const std::string& name, const std::string& type, const std::string& data) {
        // Un zéro de plus à la fin : jamais de tableau vide.
        s += "\n// " + name + "\nconst unsigned char kData" + std::to_string(k) + "[] = {" + byteList(data) + "\n0};\n";
        table += "    {" + cppStringLiteral(name) + ", " + cppStringLiteral(type) + ", kData" + std::to_string(k) + ", " + std::to_string(data.size()) + "},\n";
        ++k;
    };
    for (const ViewFile& file : view.files) {
        std::string data;
        if (!readFile(view.dir / toPath(file.path), data)) {
            err = "Le fichier " + where(view) + "/" + file.path + " de la vue ne se lit plus.";
            return false;
        }
        // La page : c'est « / », que le serveur du programme rend sous le nom index.html. Un index.html qui n'est pas la page
        // n'est pas servi.
        if (file.path == "index.html" && view.page != "index.html") continue;
        add(file.path == view.page ? "index.html" : file.path, mimeOf(file.path), data);
        if (file.path == view.page && view.page != "index.html")
            table += "    {" + cppStringLiteral(file.path) + ", " + cppStringLiteral(mimeOf(file.path)) + ", kData" + std::to_string(k - 1) + ", " + std::to_string(data.size()) + "},\n";
    }
    std::string library;
    if (!loadResource("web/js/filaire.js", library)) {
        err = "ressource interne manquante : web/js/filaire.js";
        return false;
    }
    add("filaire.js", "text/javascript; charset=utf-8", library);
    add("vue.json", "application/json; charset=utf-8", viewJson(project, analysis, links));
    s += "\nconst fl::panel::Asset kPage[] = {\n" + table + "};\n\n}  // namespace\n\nnamespace flrt {\n\n";
    s += "const fl::panel::Asset* ihm_page(std::size_t& count)\n{\n    count = sizeof kPage / sizeof kPage[0];\n    return kPage;\n}\n\n}  // namespace flrt\n";
    out = {"fl_ihm_page.cpp", s};
    return true;
}

bool starterView(std::vector<std::pair<std::string, std::string>>& files, std::string& err)
{
    files.clear();
    const std::string prefix = "resources/vue/";
    for (const std::string& res : listResources(prefix)) {
        std::string data;
        if (!loadResource(res, data)) {
            err = "ressource interne manquante : " + res;
            return false;
        }
        files.push_back({res.substr(prefix.size()), data});
    }
    if (files.empty()) {
        err = "ressource interne manquante : resources/vue";
        return false;
    }
    return true;
}

}  // namespace fl
