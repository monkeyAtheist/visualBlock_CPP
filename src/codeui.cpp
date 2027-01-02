// codeui.cpp — voir codeui.h.
#include "codeui.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <map>
#include <set>

#include "codefiles.h"
#include "ihmrules.h"
#include "resources.h"
#include "util.h"

namespace fl {

const char* const kUiHeader = "ui.h";

namespace {

const char* const kUiMark = "/* ui.h, écrit par Filaire";     // sa première ligne : à elle, l'outil reconnaît le sien
const char* const kUiApi = "resources/ui_api.h";               // ce que tout ui.h contient, sous les noms des éléments
const char* const kUiApiGuard = "#ifndef FILAIRE_UI_API";      // où il commence : ce qui précède ne s'adresse qu'à qui modifie l'outil
const char* const kShownScreen = "filaire-screen";             // la variable qui dit l'écran montré (resources/ui_transport.cpp)
const std::size_t kMostCurves = 16;        // les courbes d'un graphe déroulant
const std::size_t kMostChoices = 1000;     // les choix d'une liste déroulante
const std::size_t kLongLiteral = 8000;     // au-delà, un texte se donne par ses octets : MSVC n'en veut pas en un seul morceau
const std::size_t kSaidLetters = 60;       // ce qu'un commentaire de ui.h cite d'un texte, en octets

// Ce qu'un élément porte : le nom d'un flrt::ui::Kind (resources/ui_transport.h).
const char* carriedBy(const std::string& form, const std::string& type)
{
    if (form == "tabs") return "Page";
    if (form == "menu") return "Article";
    if (type == "bool") return "Bool";
    if (type == "f64") return form == "chart" ? "Chart" : "Real";
    if (type == "i32") return "Integer";
    if (type == "enum") return "Choice";
    if (type == "string") return form == "tree" ? "Branch" : "Text";
    if (type == "string[]") return "Texts";
    if (type == "f64[]") return "Reals";
    if (type == "f64[][]") return form == "graph" ? "Curves" : "Grid";
    if (type == "c64[][]") return "Points";
    if (type == "string[][]") return "Cells";
    if (type == "image") return "Picture";
    return "None";
}

// … et comment ui.h le dit.
std::string valueSaid(const CodeUi::Element& e)
{
    static const std::map<std::string, std::string> words = {
        {"Bool", "1 ou 0"}, {"Real", "un nombre"}, {"Integer", "un entier"}, {"Choice", "le rang d'un choix"}, {"Page", "le rang d'un onglet"},
        {"Article", "l'article choisi"}, {"Branch", "la branche choisie"}, {"Text", "un texte"}, {"Texts", "des lignes de texte"}, {"Reals", "des nombres"},
        {"Curves", "des courbes"}, {"Points", "des points"}, {"Grid", "un tableau de nombres"}, {"Cells", "un tableau de textes"}, {"Picture", "une image"}};
    if (e.value == "Chart") return e.curves > 1 ? "un nombre par courbe" : "un nombre";
    const auto at = words.find(e.value);
    return at == words.end() ? std::string() : at->second;
}

// Un texte dans un commentaire du C : sur une ligne, sans rien qui le ferme ni qui en ouvre un autre, et pas trop long.
std::string commented(const std::string& text)
{
    std::string out;
    for (const char c : text) {
        const bool blank = static_cast<unsigned char>(c) < 0x20 || c == 0x7F;
        if (blank && (out.empty() || out.back() == ' ')) continue;
        if ((c == '/' && !out.empty() && out.back() == '*') || (c == '*' && !out.empty() && out.back() == '/')) out += ' ';
        out += blank ? ' ' : c;
    }
    out = trim(out);
    if (out.size() <= kSaidLetters) return out;
    std::size_t cut = kSaidLetters;
    while (cut > 0 && (static_cast<unsigned char>(out[cut]) & 0xC0) == 0x80) --cut;
    return trim(out.substr(0, cut)) + "…";
}

// Le nombre de lettres d'un texte en UTF-8 : pour aligner des colonnes.
std::size_t lettersOf(const std::string& text)
{
    return static_cast<std::size_t>(std::count_if(text.begin(), text.end(), [](char c) { return (static_cast<unsigned char>(c) & 0xC0) != 0x80; }));
}

// Une énumération : ses noms et leurs valeurs, chacun son commentaire, alignés. Pas de virgule après le dernier : le C89 la refuse.
struct EnumLine {
    std::string name;
    int value = 0;
    std::string note;
};
std::string enumText(const std::vector<EnumLine>& lines)
{
    std::size_t width = 0;
    for (const EnumLine& line : lines) width = (std::max)(width, line.name.size() + std::to_string(line.value).size() + 4);
    width = (std::min)(width, std::size_t(48));
    std::string s = "enum {\n";
    for (std::size_t k = 0; k < lines.size(); ++k) {
        std::string line = lines[k].name + " = " + std::to_string(lines[k].value) + (k + 1 < lines.size() ? "," : "");
        if (!lines[k].note.empty()) {
            if (line.size() < width) line += std::string(width - line.size(), ' ');
            line += "  /* " + lines[k].note + " */";
        }
        s += "    " + line + "\n";
    }
    return s + "};\n";
}

// Un titre de partie, sur toute la largeur.
std::string partTitle(const std::string& title)
{
    const std::string head = "/* --- " + title + " ";
    const std::size_t used = lettersOf(head);
    return head + std::string(used < 114 ? 114 - used : 3, '-') + " */\n";
}

// Un réglage de la table des éléments, et sa constante. Son numéro est son rang, à partir de 1.
struct SettingLine {
    IhmKey key;
    std::string type;       // celui de la table : « int », « choice »…
    std::string constant;   // « UI_PROP_WIDTH »
};
std::vector<SettingLine> settingLines()
{
    std::vector<SettingLine> lines;
    const Json& names = ihmTable()["code"]["names"];
    for (const Json::Member& line : ihmTable()["keys"].members()) {
        SettingLine setting;
        if (!ihmKey(line.first, setting.key)) continue;   // une liste, des variables : le programme ne les règle pas
        setting.type = line.second["type"].asString();
        const std::string given = names[line.first].asString();
        setting.constant = "UI_PROP_" + (given.empty() ? uiConstant(line.first) : given);
        lines.push_back(std::move(setting));
    }
    return lines;
}

// Ce que ui.h dit d'un réglage : son nom, et les mots d'un choix.
std::string settingSaid(const SettingLine& line)
{
    std::string said = line.key.name;
    if (line.key.choice) {
        std::string words;
        for (const Json& v : line.key.values)
            if (!v.asString().empty()) words += (words.empty() ? "\"" : ", \"") + v.asString() + "\"";
        said += " : " + words;
    }
    if (!line.key.writable) said += " ; se lit seulement";
    return said;
}

// Les noms que ui.h définit, et d'où vient chacun : deux éléments ne donnent pas la même constante.
class Names {
public:
    explicit Names(const std::string& api)
    {
        // Ceux que ui_api.h prend, et ceux des réglages.
        const auto part = [](char c) { return isPlainIdent(std::string(1, c)) || (c >= '0' && c <= '9'); };
        for (std::size_t at = api.find("UI_"); at != std::string::npos; at = api.find("UI_", at + 1)) {
            if (at > 0 && part(api[at - 1])) continue;
            std::size_t end = at;
            while (end < api.size() && part(api[end])) ++end;
            from_[api.substr(at, end - at)];
        }
        for (const SettingLine& line : settingLines()) from_[line.constant];
        from_["UI_WINDOW"];
    }
    // Prend ce nom pour ce qu'il désigne ; vide, ou pourquoi il ne le peut pas.
    std::string take(const std::string& constant, const std::string& from)
    {
        const auto added = from_.emplace(constant, from);
        if (added.second) return std::string();
        const std::string& first = added.first->second;
        if (first.empty()) return "La constante " + constant + ", que donnerait " + from + ", est déjà prise par ui.h. Changez ce nom.";
        return "Deux noms donnent la même constante, " + constant + " : " + first + ", et " + from + ". Changez l'un des deux.";
    }

private:
    std::map<std::string, std::string> from_;   // vide : ui.h le définit pour tout projet
};

// Une valeur de départ, ramenée à ce que l'élément porte ; nulle, et pourquoi, si elle ne lui va pas.
Json settledDefault(const CodeUi::Element& e, const Json& said, std::string& why)
{
    const auto numbers = [](const Json& list) { return list.isArray() && std::all_of(list.items().begin(), list.items().end(), [](const Json& v) { return v.isNumber() && std::isfinite(v.asNumber()); }); };
    const auto texts = [](const Json& list) { return list.isArray() && std::all_of(list.items().begin(), list.items().end(), [](const Json& v) { return v.isString(); }); };
    const auto rows = [](const Json& list, const auto& each) { return list.isArray() && std::all_of(list.items().begin(), list.items().end(), each); };
    if (e.value == "Bool") {
        if (said.isBool()) return said;
        if (said.isNumber()) return Json(said.asNumber() != 0);
        why = "vrai ou faux";
    } else if (e.value == "Real") {
        if (said.isNumber() && std::isfinite(said.asNumber())) return said;
        why = "un nombre";
    } else if (e.value == "Integer") {
        if (said.isNumber() && std::abs(said.asNumber()) <= 2147483647.0) return Json(static_cast<int>(std::lround(said.asNumber())));
        why = "un entier";
    } else if (e.value == "Choice" || e.value == "Page") {
        if (said.isNumber() && said.asNumber() >= 0 && said.asNumber() < static_cast<double>(e.parts.size())) return Json(said.asInt());
        if (said.isString())
            for (std::size_t k = 0; k < e.parts.size(); ++k)
                if (e.parts[k].name == said.asString() || e.parts[k].code == said.asString()) return Json(static_cast<int>(k));
        why = e.value == "Page" ? "le rang de l'un de ses onglets, à partir de 0" : "le rang de l'un de ses choix, à partir de 0";
    } else if (e.value == "Text" || e.value == "Branch") {
        if (said.isString()) return said;
        why = "un texte";
    } else if (e.value == "Texts") {
        if (texts(said)) return said;
        why = "une liste de textes";
    } else if (e.value == "Reals") {
        if (numbers(said)) return said;
        why = "une liste de nombres";
    } else if (e.value == "Grid" || e.value == "Curves") {
        if (rows(said, numbers)) return said;
        why = "des lignes de nombres";
    } else if (e.value == "Cells") {
        if (rows(said, texts)) return said;
        why = "des lignes de textes";
    }
    return Json();   // sans « why » : c'est le programme qui le remplit, une image ou les courbes d'un graphe
}

// Un nombre que l'utilisateur règle part entre ses bornes : de sa valeur de départ, ou de zéro, ramenée à la plus proche.
Json betweenBounds(const Json& start, const Json& data, bool integer)
{
    const double said = start.isNull() ? 0.0 : start.asNumber();
    double at = said;
    if (data["min"].isNumber()) at = (std::max)(at, data["min"].asNumber());
    if (data["max"].isNumber()) at = (std::min)(at, data["max"].asNumber());
    if (at == said || !std::isfinite(at) || (integer && std::abs(at) > 2147483647.0)) return start;
    return integer ? Json(static_cast<int>(std::lround(at))) : Json(at);
}

// Les choix d'une liste déroulante, les courbes d'un graphe : chacun son nom dans le code et le texte qu'on en montre, ou un texte seul.
std::vector<CodeUi::Part> namedTexts(const Json& list)
{
    std::vector<CodeUi::Part> out;
    for (const Json& one : list.items()) {
        const std::string code = trim(one["id"].asString());
        std::string text = one.isObject() ? one["title"].asString() : one.isNumber() ? Json::numberToString(one.asNumber()) : one.asString();
        if (trim(text).empty()) text = code;
        out.push_back({text, text, std::string(), code});
    }
    return out;
}

// Les fichiers du projet que le programme emporte, et ce qu'ils nomment.
struct Sources {
    std::map<std::string, std::string> texts;           // ceux que le compilateur lit, par leur chemin dans code/ ; ui.h n'en est pas
    std::vector<std::string> compiled;                  // les sources compilées, dans l'ordre du projet
    std::set<std::string> aware;                        // les fichiers qui incluent ui.h, directement ou par un autre du projet

    // Le premier de ces textes qui nomme l'un de ces mots.
    bool names(const std::vector<std::string>& words) const
    {
        const auto part = [](char c) { return isPlainIdent(std::string(1, c)) || (c >= '0' && c <= '9'); };
        for (const auto& kv : texts)
            for (const std::string& word : words)
                for (std::size_t at = kv.second.find(word); at != std::string::npos; at = kv.second.find(word, at + 1))
                    if ((at == 0 || !part(kv.second[at - 1])) && (at + word.size() == kv.second.size() || !part(kv.second[at + word.size()]))) return true;
        return false;
    }
};
Sources readSources(const Project& project)
{
    Sources out;
    const auto leaf = [](const std::string& path) { return path.substr(path.find_last_of("/\\") + 1); };
    std::map<std::string, std::vector<std::string>> named;   // les fichiers du projet, par leur nom sans dossier
    std::map<std::string, std::string> all;
    for (const CodeFile& f : project.codeFiles) {
        if (project.isExcluded(f.name) || f.name == kUiHeader || (!f.compiled() && f.kind != CodeKind::Header)) continue;
        const auto draft = project.drafts.find(f.name);
        std::string text = draft == project.drafts.end() ? std::string() : draft->second;
        if (draft == project.drafts.end() && !readFile(project.dir / kCodeDir / toPath(f.name), text)) continue;
        named[leaf(f.name)].push_back(f.name);
        if (f.compiled()) out.compiled.push_back(f.name);
        all[f.name] = std::move(text);
    }
    // Ce que chaque source inclut, de proche en proche : un en-tête que rien n'inclut n'est pas du programme.
    std::map<std::string, std::vector<std::string>> includes;
    std::vector<std::string> left = out.compiled;
    std::set<std::string> seen(left.begin(), left.end());
    while (!left.empty()) {
        const std::string file = left.back();
        left.pop_back();
        for (const std::string& path : includedFiles(all[file])) {
            const std::string name = leaf(path);
            if (name == kUiHeader) out.aware.insert(file);
            const auto at = named.find(name);
            if (at == named.end()) continue;
            for (const std::string& other : at->second) {
                includes[file].push_back(other);
                if (seen.insert(other).second) left.push_back(other);
            }
        }
        out.texts[file] = all[file];
    }
    for (bool more = true; more;) {
        more = false;
        for (const auto& kv : includes)
            for (const std::string& other : kv.second)
                if (out.aware.count(other) && out.aware.insert(kv.first).second) more = true;
    }
    return out;
}

// « Au clic » : « au clic ».
std::string lowered(const std::string& said)
{
    if (startsWith(said, "À")) return "à" + said.substr(std::string("À").size());
    std::string out = said;
    if (!out.empty() && out[0] >= 'A' && out[0] <= 'Z') out[0] = static_cast<char>(out[0] - 'A' + 'a');
    return out;
}

// Ce qui appelle une fonction : « « Start », au clic », « « Open » de « Menu » », « la fenêtre, à la fermeture ».
std::string reactionSaid(const CodeUi& ui, const CodeUi::Reaction& r)
{
    const std::string when = lowered(ihmTable()["events"][r.key]["name"].asString(r.key));
    if (r.element == 0) return "la fenêtre, " + when;
    const CodeUi::Element& e = ui.elements[static_cast<std::size_t>(r.element) - 1];
    if (r.article >= 0) {
        const CodeUi::Part& article = e.parts[static_cast<std::size_t>(r.article)];
        return "« " + (article.said.empty() ? article.name : article.said) + " » de « " + e.item.id + " »";
    }
    return "« " + e.item.id + " », " + when;
}
std::string callersOf(const CodeUi& ui, const std::string& function)
{
    std::string said;
    int more = 0;
    for (const CodeUi::Reaction& r : ui.reactions) {
        if (r.function != function) continue;
        if (said.size() > 80) ++more;
        else said += (said.empty() ? "" : " ; ") + reactionSaid(ui, r);
    }
    return said + (more ? " ; et " + std::to_string(more) + (more > 1 ? " autres" : " autre") : std::string());
}

// Où est cette vue : « l'IHM « principale » ».
std::string viewSaid(const View& view) { return "l'IHM « " + view.name + " »"; }

// Un élément qui en contient d'autres (view.cpp, holdsItems).
bool holds(const std::string& kind) { return kind == "panel" || kind == "tabs" || kind == kPopupKind; }

}  // namespace

std::string uiConstant(const std::string& name)
{
    const auto upper = [](char c) { return c >= 'A' && c <= 'Z'; };
    const auto lower = [](char c) { return c >= 'a' && c <= 'z'; };
    const auto digit = [](char c) { return c >= '0' && c <= '9'; };
    const std::string plain = asciiIdent(name);
    const auto at = [&](std::size_t k) { return k < plain.size() ? plain[k] : '_'; };
    std::string out;
    for (std::size_t k = 0; k < plain.size(); ++k) {
        const char c = plain[k];
        // Un mot commence à une majuscule : après une minuscule ; après un chiffre, si une minuscule la suit (« Led1Color », mais
        // « View3D ») ; après une majuscule, de même (« XYGraph »), hors le « s » d'un pluriel (« LEDs »).
        const char before = k ? plain[k - 1] : '_';
        const bool plural = at(k + 1) == 's' && !lower(at(k + 2));
        const bool word = upper(c) && (lower(before) || ((digit(before) || (upper(before) && !plural)) && lower(at(k + 1))));
        if ((word || c == '_') && !out.empty() && out.back() != '_') out += '_';
        if (c != '_') out += lower(c) ? static_cast<char>(c - 'a' + 'A') : c;
    }
    while (!out.empty() && out.back() == '_') out.pop_back();
    return out;
}

bool isUiFunction(const std::string& name, std::string* why)
{
    // Ce que la bibliothèque du C, et celle de chaque système, définissent déjà : une fonction du projet qui en prendrait le nom
    // passerait devant elle dans tout le programme, ou ne se compilerait pas.
    static const std::set<std::string> taken = {
        "abort", "abs", "accept", "access", "alarm", "atexit", "atof", "atoi", "bind", "bsearch", "calloc", "ceil", "chdir", "clock", "close", "connect", "cos", "div",
        "dup", "exit", "exp", "fclose", "fflush", "fgets", "floor", "fopen", "fork", "fprintf", "fputs", "fread", "free", "fscanf", "fseek", "ftell", "fwrite", "getc",
        "getchar", "getenv", "getpid", "gets", "index", "isatty", "kill", "labs", "link", "listen", "localtime", "log", "longjmp", "malloc", "memcmp", "memcpy", "memmove",
        "memset", "mkdir", "open", "pause", "perror", "pipe", "poll", "pow", "printf", "putc", "putchar", "puts", "qsort", "raise", "rand", "read", "realloc", "recv",
        "remove", "rename", "rewind", "rmdir", "round", "scanf", "select", "send", "setlocale", "shutdown", "signal", "sin", "sleep", "socket", "sprintf", "sqrt", "srand",
        "sscanf", "stat", "strcat", "strchr", "strcmp", "strcpy", "strlen", "strtod", "strtol", "system", "tan", "time", "tmpfile", "tolower", "toupper", "umask", "ungetc",
        "unlink", "wait", "write"};
    std::string said;
    if (name.empty()) said = "il est vide";
    else if (!isPlainIdent(name)) said = "un nom de fonction n'a que des lettres sans accent, des chiffres et « _ », et ne commence pas par un chiffre";
    else if (name == "main") said = "main est la fonction par laquelle le programme commence";
    else if (startsWith(toLowerAscii(name), "ui_") || name == "UiEvent" || name == "UiFunction") said = "ui.h garde pour lui les noms qui commencent par « ui_ », UiEvent et UiFunction";
    else if (isCppReserved(name)) said = "c'est un mot du C ou du C++, ou un nom que leurs bibliothèques prennent";
    else if (taken.count(name)) said = "la bibliothèque du C a déjà une fonction de ce nom";
    if (!said.empty() && why) *why = said;
    return said.empty();
}

bool CodeUi::ok() const
{
    return std::none_of(remarks.begin(), remarks.end(), [](const Diagnostic& d) { return d.severity == "error"; });
}

const CodeUi::Function* CodeUi::function(const std::string& name) const
{
    const auto at = std::find_if(functions.begin(), functions.end(), [&](const Function& f) { return f.name == name; });
    return at == functions.end() ? nullptr : &*at;
}

CodeUi codeUi(const Project& project)
{
    CodeUi ui;
    const View& view = project.view;
    const auto report = [&](const char* severity, const std::string& message, const std::string& file = std::string(), int line = 0, const std::string& element = std::string()) {
        Diagnostic d;
        d.severity = severity;
        d.message = message;
        d.file = file;
        d.line = line;
        d.element = element;
        ui.remarks.push_back(d);
    };
    std::string api;
    loadResource(kUiApi, api);
    Names names(api);
    const auto take = [&](const std::string& constant, const std::string& from) {
        if (const std::string why = names.take(constant, from); !why.empty()) report("error", why);
    };
    // Les rangs d'une liste, chacun sa constante : un nom vide, ou qui y sert deux fois, prend son rang. word : le mot que le préfixe
    // dit déjà — l'écran « Screen2 » est UI_SCREEN_2.
    const auto parts = [&](std::vector<CodeUi::Part>& list, const std::string& prefix, const std::function<std::string(const CodeUi::Part&)>& from, const std::string& word = std::string()) {
        std::set<std::string> used;
        for (std::size_t k = 0; k < list.size(); ++k) {
            std::string end = uiConstant(list[k].code.empty() ? list[k].name : list[k].code);
            if (!word.empty() && end.size() > word.size() && startsWith(end, word)) {
                const char next = end[word.size()];
                if (next == '_') end.erase(0, word.size() + 1);
                else if (next >= '0' && next <= '9') end.erase(0, word.size());
            }
            if (end.empty()) end = std::to_string(k);
            if (!used.insert(end).second) {
                end += "_" + std::to_string(k);
                used.insert(end);
            }
            list[k].constant = prefix + "_" + end;
            take(list[k].constant, from(list[k]));
        }
    };

    // Le projet dérivé : le VI principal que le reste de l'outil attend, sans nom et sans diagramme.
    Project& derived = ui.project;
    derived.name = project.name;
    derived.dir = project.dir;
    derived.ihmKind = project.ihmKind;
    derived.ihmView = project.ihmView;
    derived.options = project.options;
    derived.view = view;
    derived.view.code = false;
    derived.view.vars.clear();
    derived.view.window.remove("stop");      // rien à mettre à vrai : la fermeture se dit au programme (ui_run, « onClose »)
    derived.view.window.remove("screen");
    for (const std::string& key : windowCallbacks()) derived.view.window.remove(key);
    Vi& vi = derived.vis[derived.mainVi];
    ViAnalysis& va = ui.analysis.vis[derived.mainVi];
    const auto variable = [&](const std::string& id, Type type, const Json& def, bool control) {
        Variable v;
        v.id = v.name = id;
        v.type = typeId(type);
        v.def = def;
        vi.variables.push_back(v);
        VarInfo info;
        info.id = info.name = info.ident = id;
        info.scope = v.scope;
        info.type = type;
        info.def = def;
        va.vars[id] = info;
        derived.view.vars.push_back({id, control ? "control" : "indicator"});
    };

    if (!view.page.empty())
        report("error", "Un projet textuel dessine son IHM : une page écrite à la main (« " + view.page + " ») n'a pas d'éléments à donner à son code. Retirez-la dans la fiche de " + viewSaid(view) + ".");
    const Json& values = ihmTable()["code"]["values"];
    for (std::size_t k = 0; k < view.items.size(); ++k) {
        CodeUi::Element e;
        e.item = view.items[k];
        const Json& data = e.item.data;
        const std::string& id = e.item.id;
        const std::string& kind = e.item.kind;
        const std::string said = "L'élément « " + id + " », " + viewKindName(kind);
        e.constant = "UI_" + uiConstant(id);
        take(e.constant, "l'élément « " + id + " »");

        // Ce qu'il porte : ce que sa fiche dit, parmi ce que sa forme admet.
        std::string type;
        if (kind == "tabs") type = "i32";
        else if (kind == "menu") type = "string";
        else if (!isViewDecor(kind)) {
            const std::vector<Json>& list = values[kind].items();
            if (list.empty()) report("error", said + " : dans un projet textuel, cette forme ne montre rien. Retirez-la.");
            else type = list.front().asString();
            if (const std::string wanted = data["type"].asString(); !data["type"].isNull() && wanted != type) {
                if (std::any_of(list.begin(), list.end(), [&](const Json& t) { return t.asString() == wanted; })) type = wanted;
                else if (!list.empty()) report("warning", said + " : sa forme n'admet pas une valeur de type « " + wanted + " ». Il garde celui d'office.");
            }
        }
        e.value = carriedBy(kind, type);

        // Ses rangs.
        std::string rank = "la courbe";
        if (e.value == "Choice") {
            rank = "le choix";
            e.parts = namedTexts(data["choices"]);
            if (e.parts.size() > kMostChoices) e.parts.resize(kMostChoices);
            if (e.parts.empty()) report("warning", said + ", n'a aucun choix : écrivez-les dans sa fiche.");
        } else if (e.value == "Page") {
            rank = "l'onglet";
            for (const Json& page : data["pages"].items()) e.parts.push_back({page["id"].asString(), page["title"].asString(), std::string(), std::string()});
        } else if (e.value == "Article") {
            rank = "l'article";
            for (const Json& menu : data["menus"].items()) {
                if (menu["items"].size() == 0) e.parts.push_back({menu["id"].asString(), menu["title"].asString(), std::string(), std::string()});
                for (const Json& article : menu["items"].items())
                    if (!article["sep"].asBool()) e.parts.push_back({article["id"].asString(), article["title"].asString(), std::string(), std::string()});
            }
        } else if (e.value == "Branch") {
            rank = "la branche";
            const std::function<void(const Json&)> walk = [&](const Json& nodes) {
                for (const Json& node : nodes.items()) {
                    e.parts.push_back({node["id"].asString(), node["title"].asString(), std::string(), std::string()});
                    walk(node["items"]);
                }
            };
            walk(data["nodes"]);
        }
        // Les courbes d'un graphe. Sans rien en dire, un graphe déroulant en a une, que rien ne nomme.
        const bool draws = e.value == "Chart" || e.value == "Curves" || e.value == "Points";
        if (draws) e.parts = namedTexts(data["curves"]);
        if (e.value == "Chart") {
            if (e.parts.size() > kMostCurves) {
                report("warning", said + ", trace " + std::to_string(kMostCurves) + " courbes au plus.");
                e.parts.resize(kMostCurves);
            }
            e.curves = (std::max)(1, static_cast<int>(e.parts.size()));
        }
        parts(e.parts, e.constant, [&](const CodeUi::Part& p) { return rank + " « " + p.name + " » de « " + id + " »"; });

        // Sa valeur : une variable de son nom, dans le projet dérivé.
        ViewItem& shown = derived.view.items[k];
        shown.var.clear();
        for (const char* key : {"type", "default", "choices", "curves", "more", "var", "role"}) shown.data.remove(key);
        for (const std::string& key : callbackKeys()) shown.data.remove(key);
        if (draws && !e.parts.empty()) {
            // La fenêtre lit leurs noms dans un réglage, un par ligne.
            std::string all;
            for (std::size_t c = 0; c < e.parts.size(); ++c) all += (c ? "\n" : "") + e.parts[c].name;
            shown.data.set("names", Json(all));
        }
        if (kind == "menu") {
            Json menus = Json::array();
            for (Json menu : data["menus"].items()) {
                menu.remove(kPanelOn);
                if (menu["items"].size() > 0) {
                    Json articles = Json::array();
                    for (Json article : menu["items"].items()) {
                        article.remove(kPanelOn);
                        articles.push(article);
                    }
                    menu.set("items", articles);
                }
                menus.push(menu);
            }
            shown.data.set("menus", menus);
        }
        if (e.value != "None") {
            if (e.value == "Choice") {
                // Une énumération à lui : un choix y vaut son rang.
                TypeDef def;
                TypeInfo info;
                def.id = info.id = "t-" + id;
                def.kind = "enum";
                def.name = info.name = "Choix " + id;
                info.isEnum = true;
                for (std::size_t c = 0; c < e.parts.size(); ++c) {
                    TypeValue value;
                    ValueInfo known;
                    value.id = known.id = "v" + std::to_string(c);
                    value.name = known.name = e.parts[c].name;
                    value.value = known.value = static_cast<long long>(c);
                    def.values.push_back(value);
                    info.values.push_back(known);
                }
                e.type = Type::enumeration(typeTag(def.name));
                derived.types.push_back(def);
                ui.analysis.types.push_back(info);
            } else {
                e.type = parseType(type);
            }
            // Son rôle : celui que sa forme impose ; là où elle admet les deux, celui de sa fiche, un indicateur sans rien dire.
            const auto fits = [&](bool control) {
                const std::vector<std::string> forms = viewForms(e.type, control, ui.analysis);
                return std::find(forms.begin(), forms.end(), kind) != forms.end();
            };
            const bool settles = isViewDecor(kind) || fits(true);
            e.control = settles && (isViewDecor(kind) || !fits(false) || data["role"].asString() == "control");
            if (!settles && data["role"].asString() == "control") report("warning", said + ", ne fait que montrer sa valeur : l'utilisateur ne le règle pas.");
            if (!data["default"].isNull()) {
                std::string why;
                e.initial = settledDefault(e, data["default"], why);
                if (e.initial.isNull()) report("warning", said + " : sa valeur de départ ne " + (why.empty() ? "sert pas. C'est le programme qui le remplit." : "lui convient pas. Il y faut " + why + "."));
            }
            if (e.control && (e.value == "Real" || e.value == "Integer")) e.initial = betweenBounds(e.initial, data, e.value == "Integer");
            // Dans le modèle, la valeur d'une énumération est l'identifiant de l'une des siennes.
            Json start = e.initial;
            if (e.value == "Choice" && !start.isNull()) start = Json("v" + std::to_string(start.asInt()));
            variable(id, e.type, start, e.control);
            shown.var = id;
            shown.data.set("var", Json(id));
            if (!isViewDecor(kind)) shown.data.set("role", Json(e.control ? "control" : "indicator"));
            Json more = Json::array();
            for (int curve = 2; curve <= e.curves; ++curve) {
                const std::string other = id + "~" + std::to_string(curve);
                variable(other, e.type, Json(), false);
                va.vars[other].name = vi.variables.back().name = id + " " + std::to_string(curve);
                more.push(Json(other));
            }
            if (e.value == "Branch" && e.parts.empty()) {
                variable(id + "~branches", Type(Base::String, 1), Json(), false);
                more.push(Json(id + "~branches"));
            }
            if (more.size() > 0) shown.data.set("more", more);
        }
        ui.elements.push_back(std::move(e));
    }
    for (const ViewScreen& screen : view.screens) ui.screens.push_back({screen.id, screen.title, std::string(), std::string()});
    parts(ui.screens, "UI_SCREEN", [](const CodeUi::Part& p) { return "l'écran « " + p.name + " »"; }, "SCREEN");
    if (!view.screens.empty()) {
        variable(kShownScreen, Type::I32, Json(), true);
        derived.view.window.set("screen", Json(kShownScreen));
    }
    // Un réglage qui suit une valeur (« rules », ihmrules.h) suit celle d'un élément, que désigne son ID : c'est celui de sa variable.
    for (ViewItem& item : derived.view.items) {
        Json rules = Json::array();
        const Json given = item.data["rules"];
        for (const Json& rule : given.items()) {
            const std::string from = rule["var"].asString();
            if (from.empty()) continue;   // elle attend
            const auto at = std::find_if(ui.elements.begin(), ui.elements.end(), [&](const CodeUi::Element& e) { return e.item.id == from; });
            if (at != ui.elements.end() && at->value != "None" && ruleFollows(at->type)) {
                rules.push(rule);
                continue;
            }
            IhmKey key;
            ihmKey(rule["key"].asString(), key);
            report("warning", "« " + key.name + " » de l'élément « " + item.id + " » suit « " + from + " » : " +
                                  (at == ui.elements.end() ? "aucun élément n'a cet ID" : "un réglage suit un élément qui vaut vrai ou faux, un nombre, un texte ou un choix") +
                                  ". Il garde celui de sa fiche.", std::string(), 0, item.id);
        }
        item.data.remove("rules");
        if (rules.size() > 0) item.data.set("rules", rules);
    }
    ui.links = viewLinks(derived, ui.analysis);
    ui.shown = viewShown(derived, ui.analysis, ui.links);
    for (const std::string& e : ui.links.errors) report("error", e);
    for (const std::string& w : ui.links.warnings) report("warning", w);

    // Les fonctions que l'IHM appelle, et ce qui les appelle : un article de menu avant sa barre.
    const Json& events = ihmTable()["code"]["events"];
    const auto reaction = [&](int element, const std::string& key, int article, const Json& name) {
        if (name.asString().empty()) return;
        CodeUi::Reaction r;
        r.element = element;
        r.key = key;
        r.event = events[key].asString();
        r.article = article;
        r.function = name.asString();
        const std::string by = reactionSaid(ui, r);
        std::string why;
        if (!isUiFunction(r.function, &why)) {
            report("error", "« " + r.function + " », que l'IHM appelle (" + by + "), ne convient pas au nom d'une fonction : " + why + ".", std::string(), 0,
                   element == 0 ? std::string() : ui.elements[static_cast<std::size_t>(element) - 1].item.id);
            return;
        }
        if (r.event.empty()) return;
        if (!ui.function(r.function)) ui.functions.push_back({r.function, std::string(), 0, false});
        ui.reactions.push_back(r);
        // Celle que rien n'appellera jamais.
        if (element == 0) return;
        const CodeUi::Element& e = ui.elements[static_cast<std::size_t>(element) - 1];
        const Json& line = ihmTable()["events"][key];
        std::string never;
        if (key == kPanelOn) {
            if (!e.control) never = "l'utilisateur ne règle pas cet élément, qui ne fait que montrer sa valeur";
        } else if (const auto at = ui.shown.elements.find(e.item.id); at != ui.shown.elements.end()) {
            never = ihmNever(line["event"].asString(), at->second);
            if (never.empty() && ihmKeptByPage(line["event"].asString(), at->second)) never = "la page que montre un cadre web garde pour elle ce qu'on y fait";
        }
        if (!never.empty()) report("warning", "« " + r.function + " » ne sera jamais appelée (" + by + ") : " + never + ".", std::string(), 0, e.item.id);
    };
    for (std::size_t k = 0; k < ui.elements.size(); ++k) {
        const Json data = ui.elements[k].item.data;
        const int number = static_cast<int>(k) + 1;
        if (ui.elements[k].value == "Article") {
            int article = 0;
            for (const Json& menu : data["menus"].items()) {
                if (menu["items"].size() == 0) reaction(number, kPanelOn, article++, menu[kPanelOn]);
                for (const Json& one : menu["items"].items())
                    if (!one["sep"].asBool()) reaction(number, kPanelOn, article++, one[kPanelOn]);
            }
        }
        for (const std::string& key : callbackKeys()) reaction(number, key, -1, data[key]);
    }
    for (const std::string& key : windowCallbacks()) reaction(0, key, -1, view.window[key]);

    // Ce que les sources du projet en font.
    const Sources sources = readSources(project);
    std::set<std::string> wanted{"main", "wmain"};
    for (const CodeUi::Function& f : ui.functions) wanted.insert(f.name);
    std::map<std::string, std::pair<std::string, int>> hidden;
    std::pair<std::string, int> start;   // où commence le programme : la source de main, et sa ligne
    for (const auto& kv : sources.texts) {
        for (const auto& seen : functionsSeen(kv.second, wanted)) {
            if (seen.first == "main" || seen.first == "wmain") {
                if (seen.second.defined > 0 && !ui.hasMain) start = {kv.first, seen.second.defined};
                ui.hasMain = ui.hasMain || seen.second.defined > 0;
                continue;
            }
            CodeUi::Function& f = *std::find_if(ui.functions.begin(), ui.functions.end(), [&](const CodeUi::Function& one) { return one.name == seen.first; });
            f.called = f.called || seen.second.defined > 0 || seen.second.named > 0;
            if (seen.second.hidden > 0) hidden.emplace(f.name, std::make_pair(kv.first, seen.second.hidden));
            if (seen.second.defined == 0 || !f.file.empty()) continue;
            f.file = kv.first;
            f.line = seen.second.defined;
            // En C++, un nom porte aussi le type de ses paramètres : sans son prototype, celle de la source n'est pas celle que l'IHM appelle.
            if (codeKind(f.file) == CodeKind::Cpp && !sources.aware.count(f.file))
                report("warning", "« " + f.name + " », que l'IHM appelle, est définie sans que " + f.file + " inclue ui.h : l'édition de liens ne la trouvera pas. Ajoutez #include \"ui.h\" en tête.",
                       f.file, f.line);
        }
    }
    // L'élément qui appelle cette fonction : l'onglet « Erreurs » y mène. Rien pour la fenêtre.
    const auto callerOf = [&](const std::string& function) {
        for (const CodeUi::Reaction& r : ui.reactions)
            if (r.function == function && r.element > 0) return ui.elements[static_cast<std::size_t>(r.element) - 1].item.id;
        return std::string();
    };
    for (const CodeUi::Function& f : ui.functions) {
        if (f.called) continue;
        if (const auto at = hidden.find(f.name); at != hidden.end())
            report("warning", "« " + f.name + " », que l'IHM appelle (" + callersOf(ui, f.name) + "), n'est vue que de " + at->second.first +
                                  " : elle y est « static », ou dans un espace de noms ou une classe. L'IHM ne peut pas l'appeler.",
                   at->second.first, at->second.second);
        else
            report("warning", "Aucune source du projet ne définit « " + f.name + " », que l'IHM appelle (" + callersOf(ui, f.name) + ") : void " + f.name + "(const UiEvent *event)", std::string(), 0,
                   callerOf(f.name));
    }
    if (!sources.compiled.empty()) {
        const std::string then = "Dans main : return ui_run();";
        if (std::none_of(sources.compiled.begin(), sources.compiled.end(), [&](const std::string& f) { return sources.aware.count(f) > 0; }))
            report("warning", "Aucune source n'inclut ui.h : le programme n'ouvrira pas " + viewSaid(view) + ". Ajoutez #include \"ui.h\" en tête de l'une d'elles. " + then, start.first, start.second);
        else if (!sources.names({"ui_run", "ui_open", "ui_process", "ui_wait"}))
            report("warning", "Aucune source n'appelle ui_run : le programme n'ouvrira pas " + viewSaid(view) + ". " + then, start.first, start.second);
    }
    for (const std::string& id : viewShutPopups(derived.view)) {
        const std::string constant = "UI_" + uiConstant(id);
        if (!sources.names({constant}))
            report("warning", "Rien n'ouvre la fenêtre « " + id + " » : elle n'est pas ouverte au départ, aucun bouton, aucun menu n'y mène, et aucune source ne nomme " + constant +
                                  ". Pour l'ouvrir : ui_show(" + constant + ");", std::string(), 0, id);
    }
    return ui;
}

// --- ui.h ---------------------------------------------------------------------------------------------------------------------

bool uiHeader(const CodeUi& ui, std::string& text, std::string& err)
{
    std::string api;
    const bool read = loadResource(kUiApi, api);
    const std::size_t from = read ? api.find(kUiApiGuard) : std::string::npos;
    if (from == std::string::npos) {
        err = std::string("ressource interne manquante : ") + kUiApi;
        return false;
    }
    const View& view = ui.project.view;
    std::string& s = text;
    s = std::string(kUiMark) + " d'après " + viewSaid(view) + " du projet « " + commented(ui.project.name) + " ». Ne le modifiez pas : il est réécrit\n";
    s += "   chaque fois qu'elle change. Vos sources l'incluent : #include \"ui.h\" */\n";
    s += "#ifndef FILAIRE_UI_H\n#define FILAIRE_UI_H\n\n";

    s += partTitle("Les éléments de l'IHM");
    std::vector<EnumLine> lines;
    const std::string title = view.window["title"].asString();
    lines.push_back({"UI_WINDOW", 0, "la fenêtre" + (title.empty() ? std::string() : ", « " + commented(title) + " »")});
    for (std::size_t k = 0; k < ui.elements.size(); ++k) {
        const CodeUi::Element& e = ui.elements[k];
        const std::string label = e.item.data["label"].asString(e.item.data["text"].asString());
        std::string note = viewKindName(e.item.kind);
        if (const std::string shown = commented(label); !shown.empty()) note += ", « " + shown + " »";
        if (const std::string carried = valueSaid(e); !carried.empty()) note += " : " + carried;
        if (e.value == "Choice" || e.value == "Page" || e.value == "Article" || (e.value == "Branch" && !e.parts.empty())) note += ", " + e.constant + "_...";
        lines.push_back({e.constant, static_cast<int>(k) + 1, note});
    }
    s += enumText(lines);
    const auto list = [&](const std::string& what, const std::vector<CodeUi::Part>& parts) {
        if (parts.empty()) return;
        std::vector<EnumLine> own;
        for (std::size_t k = 0; k < parts.size(); ++k) own.push_back({parts[k].constant, static_cast<int>(k), commented(parts[k].said.empty() ? parts[k].name : parts[k].said)});
        s += "\n/* " + what + " */\n" + enumText(own);
    };
    list("Les écrans : ui_show_screen, ui_get_screen", ui.screens);
    static const std::map<std::string, std::string> whats = {{"Choice", "Les choix de "}, {"Page", "Les onglets de "}, {"Article", "Les articles de "}, {"Branch", "Les branches de "},
                                                             {"Chart", "Les courbes de "}, {"Curves", "Les courbes de "}, {"Points", "Les courbes de "}};
    for (const CodeUi::Element& e : ui.elements)
        if (const auto what = whats.find(e.value); what != whats.end()) list(what->second + e.constant, e.parts);

    if (!ui.functions.empty()) {
        s += "\n" + partTitle("Vos fonctions");
        s += "/* L'IHM les appelle ; une source du projet les définit :\n   void " + ui.functions.front().name + "(const UiEvent *event) { ... } */\n";
        s += "#ifdef __cplusplus\nextern \"C\" {\n#endif\nstruct UiEvent;\n";
        std::size_t width = 0;
        for (const CodeUi::Function& f : ui.functions) width = (std::max)(width, f.name.size());
        width = (std::min)(width, std::size_t(32));
        for (const CodeUi::Function& f : ui.functions)
            s += "void " + f.name + "(const struct UiEvent *event);" + std::string(f.name.size() < width ? width - f.name.size() : 0, ' ') + "  /* " + callersOf(ui, f.name) + " */\n";
        s += "#ifdef __cplusplus\n}\n#endif\n";
    }
    s += "\n" + api.substr(from);
    if (s.back() != '\n') s += "\n";

    s += "\n" + partTitle("Les réglages d'un élément : ui_set_prop, ui_get_prop");
    lines.clear();
    for (const SettingLine& line : settingLines()) lines.push_back({line.constant, static_cast<int>(lines.size()) + 1, commented(settingSaid(line))});
    s += enumText(lines);
    s += "\n#endif /* FILAIRE_UI_H */\n";
    return true;
}

bool isUiHeader(const std::string& text)
{
    return startsWith(text, kUiMark) || startsWith(text, std::string("\xEF\xBB\xBF") + kUiMark);
}

bool writeUiHeader(const fs::path& projectDir, const std::string& text, std::string& err)
{
    const fs::path file = projectDir / kCodeDir / kUiHeader;
    std::string current;
    if (readFile(file, current)) {
        if (!isUiHeader(current)) {
            err = std::string(kCodeDir) + "/" + kUiHeader + " est à vous, et c'est sous ce nom que l'IHM du projet donne ses constantes à vos sources. Renommez le vôtre.";
            return false;
        }
        // Git, sous Windows, change peut-être ses fins de ligne : ce n'est pas un autre texte.
        current.erase(std::remove(current.begin(), current.end(), '\r'), current.end());
        if (current == text) return true;
    }
    return writeFile(file, text, &err);
}

bool refreshUiHeader(const Project& project, std::string& err)
{
    if (!project.text || !project.hasView()) return true;
    const CodeUi ui = codeUi(project);
    if (!ui.ok()) return true;
    std::string text;
    return uiHeader(ui, text, err) && writeUiHeader(project.dir, text, err);
}

bool hasUiHeader(const fs::path& projectDir)
{
    std::string current;
    return readFile(projectDir / kCodeDir / kUiHeader, current) && isUiHeader(current);
}

void removeUiHeader(const fs::path& projectDir)
{
    if (hasUiHeader(projectDir)) removeFile(projectDir / kCodeDir / kUiHeader);
}

// --- L'analyse ----------------------------------------------------------------------------------------------------------------

void checkCodeUi(const Project& project, ProjectAnalysis& result)
{
    if (project.ihmKind.empty()) return;
    const auto report = [&](const char* severity, const std::string& message) {
        Diagnostic d;
        d.severity = severity;
        d.message = message;
        result.diagnostics.push_back(d);
    };
    if (!project.hasView()) {
        report("error", "project.json : un projet textuel n'a pas d'IHM « " + project.ihmKind + " » : c'est « web », l'IHM du projet, ou aucune.");
        return;
    }
    if (project.isLibrary()) {
        report("warning", "Le projet produit une bibliothèque, qui n'ouvre pas de fenêtre : " + viewSaid(project.view) + " ne sert pas.");
        return;
    }
    const CodeUi ui = codeUi(project);
    result.diagnostics.insert(result.diagnostics.end(), ui.remarks.begin(), ui.remarks.end());
    std::string current;
    if (readFile(project.dir / kCodeDir / kUiHeader, current) && !isUiHeader(current))
        report("error", std::string(kCodeDir) + "/" + kUiHeader + " est à vous, et c'est sous ce nom que l'IHM du projet donne ses constantes à vos sources. Renommez le vôtre.");
}

// --- Le code généré -------------------------------------------------------------------------------------------------------------

namespace {

// Du JSON, tel que fl_ui.cpp l'écrit : une chaîne brute, qui se lit ; trop longue pour MSVC, un tableau de ses octets, posé avant.
std::string jsonLiteral(const std::string& text, const std::string& name, std::string& before)
{
    if (text.empty()) return "\"\"";
    if (text.size() <= kLongLiteral) return text.find(")j\"") == std::string::npos ? "R\"j(" + text + ")j\"" : cppStringLiteral(text);
    before += "const char " + name + "[] = {";
    for (std::size_t k = 0; k < text.size(); ++k) {
        const unsigned char c = static_cast<unsigned char>(text[k]);
        if (k % 32 == 0) before += "\n    ";
        if (c < 128) {
            before += std::to_string(static_cast<int>(c)) + ",";
        } else {
            before += "'\\";
            for (const int shift : {6, 3, 0}) before += static_cast<char>('0' + ((c >> shift) & 7));
            before += "',";
        }
    }
    before += "\n    0};\n";
    return name;
}

// Un tableau de textes, et sa taille ; aucun : un pointeur nul.
std::string textList(const std::vector<std::string>& texts, const std::string& name, std::string& before)
{
    if (texts.empty()) return "nullptr, 0";
    before += "const char* const " + name + "[] = {";
    for (std::size_t k = 0; k < texts.size(); ++k) before += (k ? ", " : "") + cppStringLiteral(texts[k]);
    before += "};\n";
    return name + ", " + std::to_string(texts.size());
}

std::vector<std::string> namesOf(const std::vector<CodeUi::Part>& parts)
{
    std::vector<std::string> names;
    for (const CodeUi::Part& p : parts) names.push_back(p.name);
    return names;
}

// Ce que contient chaque élément, à toute profondeur, par numéro.
std::vector<std::vector<int>> contents(const CodeUi& ui)
{
    std::map<std::string, std::size_t> at;
    for (std::size_t k = 0; k < ui.elements.size(); ++k) at[ui.elements[k].item.id] = k;
    std::vector<std::vector<int>> out(ui.elements.size());
    for (std::size_t k = 0; k < ui.elements.size(); ++k) {
        std::string in = ui.elements[k].item.data["in"].asString();
        for (int depth = 0; !in.empty() && depth < 100; ++depth) {
            const auto holder = at.find(in);
            if (holder == at.end()) break;
            out[holder->second].push_back(static_cast<int>(k) + 1);
            in = ui.elements[holder->second].item.data["in"].asString();
        }
    }
    return out;
}

// Ce que la fenêtre demande au programme : de quoi lire le disque, donner la page d'un cadre web, décoder des images.
struct Needs {
    bool desktop = false;
    bool images = false;     // celles d'une fenêtre de bureau : ses décors, son icône
    bool pictures = false;   // celles que le code donne à un élément
    bool disk = false;
    bool frames = false;
};
Needs needsOf(const CodeUi& ui)
{
    Needs n;
    n.desktop = viewDesktop(ui.project.view);
    n.images = n.desktop && viewDesktopImages(ui.project.view);
    n.pictures = std::any_of(ui.elements.begin(), ui.elements.end(), [](const CodeUi::Element& e) { return e.value == "Picture"; });
    n.disk = ihmPicksFiles(ui.project, ui.analysis, ui.project.mainVi, ui.shown, true);
    n.frames = ihmShowsPages(ui.project, ui.shown, true);
    return n;
}

std::string uiSource(const CodeUi& ui, const Needs& needs, const std::string& app)
{
    const View& view = ui.project.view;
    std::string s = "// Généré par Filaire " + std::string(kVersion) + " — " + viewSaid(view) + " du projet textuel « " + ui.project.name + " », telle que ui_transport.cpp la lit : ses\n" +
                    "// éléments, leurs réglages, vos fonctions, sa fenêtre.\n// Ne pas modifier : ce fichier est réécrit à chaque génération.\n";
    s += "#include \"ui_transport.h\"\n\n#include <cstddef>\n";
    if (needs.images) s += "#include <exception>\n";
    if (needs.desktop) s += "#include <functional>\n";
    s += "#include <string>\n";
    if (needs.images) s += "#include <utility>\n";
    s += std::string("\n#include \"") + (needs.desktop ? "desktop_transport.h" : "panel_transport.h") + "\"\n";
    if (needs.disk) s += "#include \"disk_transport.h\"\n";
    if (needs.frames) s += "#include \"frame_transport.h\"\n";
    if (needs.images) s += "#include \"image_transport.h\"\n";
    if (ui.project.options.window.value_or(true)) {   // le projet peut garder sa console (options.h)
        s += "\n#if defined(_MSC_VER)\n// Un programme à IHM n'a pas de console. (MinGW : -mwindows, à l'édition de liens.)\n#pragma comment(linker, \"/SUBSYSTEM:WINDOWS";
        s += std::string(ui.hasMain ? " /ENTRY:mainCRTStartup" : "") + "\")\n#endif\n";
    }
    const auto called = [&](const std::string& name) { return ui.function(name) && ui.function(name)->called; };
    if (std::any_of(ui.functions.begin(), ui.functions.end(), [](const CodeUi::Function& f) { return f.called; })) {
        s += "\n// Vos fonctions, que vos sources définissent.\nextern \"C\" {\n";
        for (const CodeUi::Function& f : ui.functions)
            if (f.called) s += "void " + f.name + "(const UiEvent* event);\n";
        s += "}\n";
    }
    s += "\nnamespace flrt {\nconst fl::panel::Asset* ihm_page(std::size_t& count);   // fl_ihm_page.cpp : ";
    s += std::string(needs.desktop ? "vue.json, et les images que l'IHM nomme" : "la page de la fenêtre") + "\n}\n\nnamespace {\n\n";

    // Les éléments. Leurs réglages : ceux de leur forme, tels qu'ils sont dessinés ; nul, le réglage absent.
    std::string before, table;
    const std::vector<std::vector<int>> inside = contents(ui);
    for (std::size_t k = 0; k < ui.elements.size(); ++k) {
        const CodeUi::Element& e = ui.elements[k];
        const std::string number = std::to_string(k + 1);
        IhmElement drawn;
        drawn.kind = e.item.kind;
        drawn.data = programItem(e.item.data);
        Json settings = Json::object();
        for (const std::string& id : ihmKeys(e.item.kind)) {
            IhmKey key;
            if (ihmKey(id, key)) settings.set(id, ihmDesigned(drawn, key));
        }
        std::string held = "nullptr";
        if (holds(e.item.kind) && !inside[k].empty()) {
            held = "kInside" + number;
            before += "const int " + held + "[] = {";
            for (const int one : inside[k]) before += std::to_string(one) + ", ";
            before += "0};\n";
        }
        const bool curves = e.value == "Chart" || e.value == "Curves" || e.value == "Points";
        const std::string names = textList(curves ? std::vector<std::string>() : namesOf(e.parts), "kNames" + number, before);
        const std::string initial = jsonLiteral(e.initial.isNull() ? std::string() : e.initial.dump(), "kInitial" + number, before);
        const std::string set = jsonLiteral(settings.dump(), "kSettings" + number, before);
        table += "    {" + cppStringLiteral(e.item.id) + ", " + cppStringLiteral(e.constant) + ", " + cppStringLiteral(e.item.kind) + ", " + cppStringLiteral(viewKindName(e.item.kind)) +
                 ", flrt::ui::Kind::" + e.value + ", " + (e.control ? "true" : "false") + ", " + initial + ", " + names + ", " + std::to_string(e.curves) + ",\n     " + set + ", " + held + "},\n";
    }
    const std::string screens = textList(namesOf(ui.screens), "kScreens", before);
    s += before + (before.empty() ? "" : "\n");
    if (!table.empty()) s += "const flrt::ui::Element kElements[] = {\n" + table + "};\n\n";

    // Les réglages de la table des éléments, dans l'ordre des UI_PROP_….
    std::string settings;
    before.clear();
    const std::vector<SettingLine> known = settingLines();
    std::string colors;
    for (const SettingLine& line : known) {
        static const std::map<std::string, std::string> types = {{"int", "Int"}, {"number", "Number"}, {"bool", "Bool"}, {"choice", "Choice"}, {"color", "Color"}};
        const auto type = types.find(line.type);
        std::vector<std::string> words;
        for (const Json& v : line.key.values) words.push_back(v.asString());
        std::string list;
        if (line.key.color) {
            if (colors.empty()) colors = textList(words, "kColors", before);
            list = colors;
        } else {
            list = textList(words, "kWords_" + line.key.id, before);
        }
        settings += "    {" + cppStringLiteral(line.key.id) + ", " + cppStringLiteral(line.constant) + ", flrt::ui::Setting::Type::" + (type == types.end() ? "Text" : type->second) + ", " +
                    (line.key.writable ? "true" : "false") + ", " + std::to_string(line.key.bounded ? line.key.low : -2147483647) + ", " + std::to_string(line.key.bounded ? line.key.high : 2147483647) +
                    ", " + (line.key.floored ? "true" : "false") + ", " + cppDoubleLiteral(line.key.floor) + ", " + list + "},\n";
    }
    s += before + "\nconst flrt::ui::Setting kSettings[] = {\n" + settings + "};\n\n";

    if (!ui.reactions.empty()) {
        s += "const flrt::ui::Reaction kReactions[] = {\n";
        for (const CodeUi::Reaction& r : ui.reactions)
            s += "    {" + std::to_string(r.element) + ", UI_EVENT_" + r.event + ", " + std::to_string(r.article) + ", " + (called(r.function) ? r.function : "nullptr") + ", " +
                 cppStringLiteral(r.function) + "},\n";
        s += "};\n\n";
    }

    // Les fenêtres de plus.
    std::string popups;
    std::size_t popupCount = 0;
    bool apart = false;
    for (const CodeUi::Element& e : ui.elements) {
        if (e.item.kind != kPopupKind) continue;
        const std::string parent = e.item.data["parent"].asString();
        apart = apart || parent.empty();
        popups += "    {" + cppStringLiteral(gestureTarget(e.item.id)) + ", " + cppStringLiteral(parent.empty() || parent == kPopupMain ? std::string() : gestureTarget(parent)) + ", " +
                  (e.item.data["shown"].asBool(false) ? "true" : "false") + "},\n";
        ++popupCount;
    }
    if (popupCount > 0) s += "const flrt::ui::Popup kPopups[] = {\n" + popups + "};\n\n";

    // La fenêtre.
    if (needs.desktop) {
        if (needs.images) {
            s += "// Les images de l'IHM, et son icône.\nbool decode(const unsigned char* data, std::size_t size, fl::panel::Decoded& out)\n{\n    try {\n";
            s += "        fl::img::Raster raster = fl::img::decode(data, size);\n        out.width = raster.width;\n        out.height = raster.height;\n";
            s += "        out.rgba = std::move(raster.rgba);\n        return true;\n    } catch (const std::exception&) {\n";
            s += "        return false;   // ce n'est pas une image que Filaire lit : la fenêtre montre sa place\n    }\n}\n\n";
        }
        s += "// Une fenêtre de bureau, dans un fil à elle : le programme garde le premier.\nint runWindow(const std::function<int(std::string&)>& inside)\n{\n    fl::panel::Desktop desktop;\n";
        s += "    desktop.app = " + cppStringLiteral(app) + ";\n    desktop.assets = flrt::ihm_page(desktop.assetCount);\n";
        if (needs.images) s += "    desktop.decode = decode;\n";
        if (needs.disk) s += "    desktop.disk = &fl::disk::tools();\n";
        if (needs.frames) s += "    desktop.frames = &fl::frame::tools();\n";
        s += "    return fl::panel::runDesktop(desktop, inside);\n}\n\n";
    } else {
        const std::string start = view.window["start"].asString();
        s += "// La fenêtre d'un navigateur, qui montre la page que le programme lui sert.\nbool openWindow()\n{\n    fl::panel::Ihm ihm;\n";
        s += "    ihm.app = " + cppStringLiteral(app) + ";\n    ihm.width = " + std::to_string(view.window["w"].asInt()) + ";\n    ihm.height = " + std::to_string(view.window["h"].asInt()) + ";\n";
        if (view.window["end"].asString() == "close") s += "    ihm.closeAtEnd = true;   // la fenêtre se ferme quand le programme a fini\n";
        if (start == "maximized" || start == "fullscreen") s += std::string("    ihm.start = ") + (start == "maximized" ? "1;   // agrandie" : "2;   // en plein écran") + "\n";
        if (apart && start != "fullscreen") s += "    ihm.others = true;   // sa page en ouvrira d'autres\n";
        s += "    ihm.assets = flrt::ihm_page(ihm.assetCount);\n";
        if (needs.disk) s += "    ihm.disk = &fl::disk::tools();\n";
        if (needs.frames) s += "    ihm.frames = &fl::frame::tools();\n";
        s += "    return fl::panel::openIhm(ihm);\n}\nvoid closeWindow() { fl::panel::closeIhm(0, std::string()); }\n\n";
    }
    s += "}  // namespace\n\nnamespace flrt::ui {\n\nconst Program& program()\n{\n    static const Program all = {\n";
    const auto counted = [](bool any, const char* name, std::size_t count) { return "        " + (any ? std::string(name) + ", " + std::to_string(count) : std::string("nullptr, 0")) + ",\n"; };
    s += "        " + cppStringLiteral(app) + ",\n";
    s += counted(!ui.elements.empty(), "kElements", ui.elements.size());
    s += counted(true, "kSettings", known.size());
    s += counted(!ui.reactions.empty(), "kReactions", ui.reactions.size());
    s += counted(popupCount > 0, "kPopups", popupCount);
    s += "        " + screens + ",\n";
    s += std::string("        ") + (needs.pictures ? "&pictures()" : "nullptr") + ",\n";
    s += std::string("        ") + (needs.desktop ? "{nullptr, nullptr, runWindow}" : "{openWindow, closeWindow, nullptr}") + ",\n    };\n    return all;\n}\n\n}  // namespace flrt::ui\n";
    return s;
}

}  // namespace

bool generateCodeUi(const Project& project, GeneratedProject& out, std::string& err)
{
    const CodeUi ui = codeUi(project);
    if (!ui.ok()) {
        for (const Diagnostic& d : ui.remarks)
            if (d.severity == "error") err += (err.empty() ? "" : "\n") + d.message;
        return false;
    }
    if (!uiHeader(ui, out.uiHeader, err)) return false;
    const Needs needs = needsOf(ui);
    GeneratedFile page;
    if (!generateViewPage(ui.project, ui.analysis, ui.links, page, err)) return false;

    // Ce que le programme emporte pour elle : ce qui la fait vivre, et sa fenêtre. Rien n'y dépend du projet ; chaque source est de
    // l'outil, et se compile avec ses options à lui (GeneratedProject::own).
    std::vector<std::string> sources{"ui_transport.cpp"};
    std::vector<std::string> headers{"ui_api.h", "ui_transport.h", "fl_panel.h", "panel_events.h", "panel_transport.h", "fl_json.h", "fl_algebra.h", "fl_image.h", "fl_sound.h", "fl_files.h",
                                     "fl_runtime.h", "fl_text.h", "image_transport.h", "sound_transport.h", "disk_transport.h", "frame_transport.h"};
    bool links = needs.frames;
    if (needs.desktop) {
        headers.push_back("desktop_transport.h");
        sources.push_back("desktop_transport.cpp");
        out.desktop.push_back("desktop_transport.cpp");
    } else {
        headers.push_back("ihm_transport.h");
        sources.push_back("panel_transport.cpp");
        sources.push_back("ihm_transport.cpp");
        out.panel = links = true;
    }
    if (needs.disk) sources.push_back("disk_transport.cpp");
    if (needs.frames) sources.push_back("frame_transport.cpp");
    if (links) {
        headers.push_back("link_transport.h");
        sources.push_back("link_transport.cpp");
        out.links = true;
    }
    if (needs.pictures) sources.push_back("ui_picture.cpp");
    if (needs.pictures || needs.images) sources.push_back("image_codecs.cpp");
    for (const std::vector<std::string>* names : {&headers, &sources})
        for (const std::string& name : *names) {
            std::string text;
            if (!loadResource("resources/" + name, text)) {
                err = "ressource interne manquante : " + name;
                return false;
            }
            out.files.push_back({name, text});
        }
    for (const std::string& name : sources) {
        out.sources.push_back(name);
        out.own.push_back(name);
        if (std::find(out.desktop.begin(), out.desktop.end(), name) == out.desktop.end()) out.common.push_back(name);   // celui-là se partage avec Dear ImGui
    }
    out.files.push_back({"fl_ui.cpp", uiSource(ui, needs, out.exeName)});
    out.files.push_back(page);
    for (const char* name : {"fl_ui.cpp", "fl_ihm_page.cpp"}) {
        out.sources.push_back(name);
        out.own.push_back(name);
    }
    out.window = true;
    return true;
}

// --- L'éditeur ------------------------------------------------------------------------------------------------------------------

Json codeUiJson(const CodeUi& ui)
{
    const auto parts = [](const std::vector<CodeUi::Part>& list) {
        Json out = Json::array();
        for (const CodeUi::Part& p : list) {
            Json one = Json::object();
            one.set("name", Json(p.name));
            one.set("constant", Json(p.constant));
            out.push(one);
        }
        return out;
    };
    Json j = Json::object();
    j.set("header", Json(kUiHeader));
    Json elements = Json::object();
    for (const CodeUi::Element& e : ui.elements) {
        Json one = Json::object();
        one.set("constant", Json(e.constant));
        if (e.value != "None") {
            one.set("type", Json(e.value == "Choice" ? "enum" : typeId(e.type)));
            one.set("control", Json(e.control));
        }
        if (!e.parts.empty()) one.set("parts", parts(e.parts));
        elements.set(e.item.id, one);
    }
    j.set("elements", elements);
    if (!ui.screens.empty()) j.set("screens", parts(ui.screens));
    Json functions = Json::array();
    for (const CodeUi::Function& f : ui.functions) {
        Json one = Json::object();
        one.set("name", Json(f.name));
        if (!f.file.empty()) {
            one.set("file", Json(f.file));
            one.set("line", Json(f.line));
        }
        one.set("callers", Json(callersOf(ui, f.name)));
        functions.push(one);
    }
    j.set("functions", functions);
    return j;
}

std::pair<std::string, std::string> starterUiSource(const std::string& name, const std::string& language)
{
    if (language == "c") return {"main.c", "/* " + name + " */\n#include \"ui.h\"\n\nint main(void)\n{\n    return ui_run();\n}\n"};
    return {"main.cpp", "// " + name + "\n#include \"ui.h\"\n\nint main()\n{\n    return ui_run();\n}\n"};
}

}  // namespace fl
