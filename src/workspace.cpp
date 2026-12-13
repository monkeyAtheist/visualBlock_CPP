#include "workspace.h"

#include <algorithm>
#include <map>
#include <set>

#include "resources.h"

namespace fl {

const char* const kWorkspaceFile = "filaire.workspace.json";

namespace {

const char* const kSettingsFile = kWorkspaceFile;
const char* const kTrashDir = ".corbeille";
const char* const kActiveKey = "activeProject";
const std::size_t kMaxImportedEntries = 2000;   // au-delà, ce n'est sans doute pas un dossier de projet

bool parseJsonFile(const fs::path& path, Json& out, std::string& err)
{
    std::string text;
    if (!readFile(path, text)) {
        err = "lecture impossible : " + nativePath(path);
        return false;
    }
    try {
        out = Json::parse(text);
    } catch (const JsonError& e) {
        err = fromPath(path.filename()) + " : " + e.what();
        return false;
    }
    return true;
}

bool checkName(const std::string& name, const char* what, std::string& err)
{
    std::string why;
    if (!isValidName(name, &why)) {
        err = std::string("Nom de ") + what + " invalide : " + why + ".";
        return false;
    }
    return true;
}

// Deux noms qui ne diffèrent que par la casse désignent le même fichier sous Windows et macOS.
bool sameNameIgnoringCase(const std::string& a, const std::string& b)
{
    return toLowerAscii(a) == toLowerAscii(b);
}

// Copie un dossier de projet sans son dossier build : tout ce qu'il contient se régénère.
bool copyProjectDir(const fs::path& from, const fs::path& to, std::string& err)
{
    std::error_code ec;
    fs::create_directories(to, ec);
    if (!fs::is_directory(to, ec)) {
        err = "Impossible de créer le dossier « " + nativePath(to) + " ».";
        return false;
    }
    for (const auto& entry : fs::directory_iterator(from, ec)) {
        const fs::path name = entry.path().filename();
        if (fromPath(name) == "build") continue;
        std::error_code copyErr;
        fs::copy(entry.path(), to / name, fs::copy_options::recursive, copyErr);
        if (copyErr) {
            err = "Copie impossible : " + nativePath(entry.path());
            return false;
        }
    }
    if (ec) {
        err = "Lecture impossible : " + nativePath(from);
        return false;
    }
    return true;
}

// Vrai si « inner » est le dossier « outer » ou se trouve dedans.
bool isInside(const fs::path& inner, const fs::path& outer)
{
    std::error_code ec;
    const fs::path a = fs::weakly_canonical(outer, ec);
    const fs::path b = fs::weakly_canonical(inner, ec);
    auto ia = a.begin();
    auto ib = b.begin();
    for (; ia != a.end() && ib != b.end(); ++ia, ++ib) {
        if (*ia != *ib) return false;
    }
    return ia == a.end();
}

fs::path userConfigFile()
{
    const std::string forced = getEnv("FILAIRE_CONFIG");
    if (!forced.empty()) return toPath(forced);
#if FL_WINDOWS
    const std::string base = getEnv("APPDATA");
    return base.empty() ? fs::path() : toPath(base) / toPath("Filaire") / toPath("filaire.json");
#else
    const std::string xdg = getEnv("XDG_CONFIG_HOME");
    if (!xdg.empty()) return toPath(xdg) / "filaire" / "filaire.json";
    const std::string home = getEnv("HOME");
    return home.empty() ? fs::path() : toPath(home) / ".config" / "filaire" / "filaire.json";
#endif
}

Json loadUserConfig()
{
    Json cfg;
    std::string ignored;
    const fs::path file = userConfigFile();
    if (file.empty() || !parseJsonFile(file, cfg, ignored) || !cfg.isObject()) cfg = Json::object();
    return cfg;
}

}  // namespace

bool Workspace::ensureExists(std::string& err, bool withExamples)
{
    std::error_code ec;
    fs::create_directories(root_, ec);
    if (!fs::is_directory(root_, ec)) {
        err = "impossible de créer le dossier du workspace : " + nativePath(root_);
        return false;
    }
    if (!withExamples || !fs::is_empty(root_, ec)) return true;

    // Workspace neuf : on y dépose les projets d'exemple.
    for (const std::string& res : listResources("examples/")) {
        std::string data;
        if (!loadResource(res, data)) continue;
        if (!writeFile(root_ / toPath(res.substr(std::string("examples/").size())), data, &err)) return false;
    }
    return true;
}

std::vector<std::string> Workspace::projectNames() const
{
    std::vector<std::string> out;
    std::error_code ec;
    for (const auto& entry : fs::directory_iterator(root_, ec)) {
        if (!entry.is_directory(ec)) continue;
        if (fs::is_regular_file(entry.path() / kProjectFile, ec)) out.push_back(fromPath(entry.path().filename()));
    }
    std::sort(out.begin(), out.end());
    return out;
}

bool Workspace::hasProject(const std::string& project) const
{
    std::string ignored;
    return checkProject(project, ignored);
}

fs::path Workspace::projectDir(const std::string& project) const
{
    return root_ / toPath(project);
}

fs::path Workspace::trashDir() const
{
    return root_ / toPath(kTrashDir);
}

fs::path Workspace::viPath(const std::string& project, const std::string& vi) const
{
    return projectDir(project) / toPath(vi + kViExt);
}

bool Workspace::checkProject(const std::string& project, std::string& err) const
{
    if (!checkName(project, "projet", err)) return false;
    std::error_code ec;
    if (!fs::is_regular_file(projectDir(project) / kProjectFile, ec)) {
        err = "Projet introuvable : « " + project + " ».";
        return false;
    }
    return true;
}

bool Workspace::load(const std::string& project, Project& out, std::string& err) const
{
    if (!checkProject(project, err)) return false;
    if (!loadProject(projectDir(project), out, err)) return false;
    out.name = project;   // le nom du dossier fait foi
    return true;
}

bool Workspace::writeManifest(const std::string& project, const Json& manifest, std::string& err)
{
    return writeFile(projectDir(project) / kProjectFile, manifest.dump(2), &err);
}

bool Workspace::setManifestName(const std::string& project, std::string& err)
{
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    if (manifest["name"].asString() == project) return true;
    manifest.set("name", project);
    return writeManifest(project, manifest, err);
}

bool Workspace::checkFreeName(const std::string& name, std::string& err) const
{
    std::error_code ec;
    for (const auto& entry : fs::directory_iterator(root_, ec)) {
        if (sameNameIgnoringCase(fromPath(entry.path().filename()), name)) {
            err = "Un dossier nommé « " + fromPath(entry.path().filename()) + " » existe déjà dans le workspace.";
            return false;
        }
    }
    return true;
}

// Ce qui est supprimé depuis l'éditeur va dans la corbeille du workspace : « label (date heure) ».
bool Workspace::moveToTrash(const fs::path& what, const std::string& label, const std::string& suffix, std::string& err)
{
    std::error_code ec;
    const fs::path trash = trashDir();
    fs::create_directories(trash, ec);
    const std::string base = label + " (" + fileStamp() + ")";
    fs::path target = trash / toPath(base + suffix);
    for (int k = 2; fs::exists(target, ec) && k < 1000; ++k) target = trash / toPath(base + " " + std::to_string(k) + suffix);
    fs::rename(what, target, ec);
    if (ec) {
        err = "Impossible de déplacer « " + nativePath(what) + " » dans la corbeille du workspace : "
              "un de ses fichiers est peut-être ouvert dans un autre programme.";
        return false;
    }
    return true;
}

bool Workspace::renameProject(const std::string& oldName, const std::string& newName, std::string& err)
{
    if (!checkProject(oldName, err) || !checkName(newName, "projet", err)) return false;
    if (oldName == newName) return true;
    if (!sameNameIgnoringCase(oldName, newName) && !checkFreeName(newName, err)) return false;
    const bool wasActive = settings()[kActiveKey].asString() == oldName;
    std::error_code ec;
    fs::rename(projectDir(oldName), projectDir(newName), ec);
    if (ec) {
        err = "Impossible de renommer le dossier du projet : un de ses fichiers est peut-être ouvert dans un autre programme.";
        return false;
    }
    if (!setManifestName(newName, err)) return false;
    if (!wasActive) return true;
    Json s = settings();
    s.set(kActiveKey, newName);
    return saveSettings(s, err);
}

bool Workspace::duplicateProject(const std::string& project, const std::string& newName, std::string& err)
{
    if (!checkProject(project, err) || !checkName(newName, "projet", err) || !checkFreeName(newName, err)) return false;
    if (!copyProjectDir(projectDir(project), projectDir(newName), err)) {
        std::error_code ec;
        fs::remove_all(projectDir(newName), ec);   // la copie inachevée, que l'on vient de créer
        return false;
    }
    return setManifestName(newName, err);
}

bool Workspace::deleteProject(const std::string& project, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (!moveToTrash(projectDir(project), project, "", err)) return false;
    Json s = settings();
    if (s[kActiveKey].asString() != project) return true;
    s.remove(kActiveKey);
    return saveSettings(s, err);
}

bool Workspace::addExample(const std::string& example, const std::string& name, std::string& err)
{
    if (!checkName(name, "projet", err) || !checkFreeName(name, err)) return false;
    const std::string prefix = "examples/" + example + "/";
    const std::vector<std::string> files = isValidName(example) ? listResources(prefix) : std::vector<std::string>();
    if (files.empty()) {
        err = "Exemple introuvable : « " + example + " ».";
        return false;
    }
    for (const std::string& res : files) {
        std::string data;
        if (!loadResource(res, data)) continue;
        if (!writeFile(projectDir(name) / toPath(res.substr(prefix.size())), data, &err)) return false;
    }
    return setManifestName(name, err);
}

bool Workspace::importProject(const fs::path& source, const std::string& name, std::string& err)
{
    std::error_code ec;
    if (!fs::is_directory(source, ec) || !fs::is_regular_file(source / kProjectFile, ec)) {
        err = "Ce dossier n'est pas celui d'un projet Filaire : il ne contient pas de fichier project.json.";
        return false;
    }
    if (!checkName(name, "projet", err) || !checkFreeName(name, err)) return false;
    if (isInside(projectDir(name), source)) {
        err = "Ce dossier contient le workspace : il ne peut pas y être copié.";
        return false;
    }
    std::size_t count = 0;
    for (auto it = fs::recursive_directory_iterator(source, fs::directory_options::skip_permission_denied, ec);
         !ec && it != fs::recursive_directory_iterator(); it.increment(ec)) {
        if (it.depth() == 0 && fromPath(it->path().filename()) == "build") {
            it.disable_recursion_pending();
            continue;
        }
        if (++count > kMaxImportedEntries) {
            err = "Ce dossier contient plus de " + std::to_string(kMaxImportedEntries) + " fichiers : est-ce bien celui d'un projet ?";
            return false;
        }
    }
    if (!copyProjectDir(source, projectDir(name), err)) {
        fs::remove_all(projectDir(name), ec);   // la copie inachevée, que l'on vient de créer
        return false;
    }
    return setManifestName(name, err);
}

std::string Workspace::activeProject() const
{
    const std::vector<std::string> names = projectNames();
    const std::string wanted = settings()[kActiveKey].asString();
    if (std::find(names.begin(), names.end(), wanted) != names.end()) return wanted;
    return names.empty() ? std::string() : names.front();
}

bool Workspace::setActiveProject(const std::string& project, std::string& err)
{
    if (!checkProject(project, err)) return false;
    Json s = settings();
    if (s[kActiveKey].asString() == project) return true;
    s.set(kActiveKey, project);
    return saveSettings(s, err);
}

bool Workspace::createProject(const std::string& name, std::string& err)
{
    if (!checkName(name, "projet", err) || !checkFreeName(name, err)) return false;
    std::error_code ec;
    fs::create_directories(projectDir(name), ec);
    if (ec) {
        err = "Impossible de créer le dossier du projet.";
        return false;
    }
    Json manifest = Json::object();
    manifest.set("format", 1);
    manifest.set("name", name);
    manifest.set("type", "exe");
    manifest.set("main", "Main");
    if (!writeManifest(name, manifest, err)) return false;
    return writeFile(viPath(name, "Main"), Vi().toText(), &err);
}

bool Workspace::setMainVi(const std::string& project, const std::string& vi, std::string& err)
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err)) return false;
    std::error_code ec;
    if (!fs::is_regular_file(viPath(project, vi), ec)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    manifest.set("main", vi);
    return writeManifest(project, manifest, err);
}

bool Workspace::setStandard(const std::string& project, const std::string& standard, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (standard != "c++17" && standard != "c++20") {
        err = "Norme du C++ inconnue : « " + standard + " » (c++17 ou c++20).";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    // Le C++17 est la norme d'un projet qui n'en dit rien : project.json ne la nomme que pour le C++20.
    if (standard == "c++17") manifest.remove("standard");
    else manifest.set("standard", standard);
    return writeManifest(project, manifest, err);
}

bool Workspace::setMacros(const std::string& project, const Json& macros, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (!macros.isArray()) {
        err = "Liste de macros attendue.";
        return false;
    }
    // Le nom et la valeur se vérifient à l'analyse, qui dit ce qui ne va pas sur la page des macros : la
    // liste s'écrit telle quelle, une macro en cours de saisie comprise.
    std::vector<std::string> warnings;
    const std::vector<Macro> list = readMacros(macros, kMacrosFile, warnings);
    if (!warnings.empty()) {
        // Une directive inconnue (0.28) se nomme ; sinon, c'est une macro sans nom.
        for (const Json& mj : macros.items())
            if (mj.isObject() && mj.has("directive") && !isMacroDirective(mj["directive"].asString())) {
                err = "La directive « #" + mj["directive"].asString() + " » n'existe pas dans une liste de macros.";
                return false;
            }
        err = "Une macro doit avoir un nom.";
        return false;
    }
    const fs::path file = projectDir(project) / kMacrosFile;
    if (list.empty()) {
        std::error_code ec;
        fs::remove(file, ec);
        return true;
    }
    return writeFile(file, macrosText(list), &err);
}

bool Workspace::setGlobals(const std::string& project, const Json& globals, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (!globals.isArray()) {
        err = "Liste de variables globales attendue.";
        return false;
    }
    std::vector<Variable> list;
    std::set<std::string> ids;
    std::set<std::string> names;
    for (const Json& gj : globals.items()) {
        const std::string id = gj["id"].asString();
        const std::string name = trim(gj["name"].asString());
        const std::string type = gj["type"].asString();
        if (id.empty() || !ids.insert(id).second) {
            err = "Variable globale sans identifiant, ou identifiant en double.";
            return false;
        }
        if (name.empty()) {
            err = "Une variable globale doit avoir un nom.";
            return false;
        }
        if (!names.insert(name).second) {
            err = "Une variable globale nommée « " + name + " » existe déjà dans ce projet.";
            return false;
        }
        if (!isConcrete(parseType(type))) {
            err = "Le type de la variable globale « " + name + " » n'est pas valide.";
            return false;
        }
        if (gj.has("const") && !gj["const"].isBool()) {
            err = "La variable globale « " + name + " » : « const » vaut vrai ou faux.";
            return false;
        }
        const std::string base = gj["base"].asString();
        if (gj.has("base") && !gj["base"].isNull() && base != "" && base != "hex" && base != "bin") {
            err = "La variable globale « " + name + " » : « base » vaut hex ou bin.";
            return false;
        }
        Variable g;
        g.id = id;
        g.name = name;
        g.type = type;
        g.scope = "global";
        if (gj.has("default") && !gj["default"].isNull()) g.def = gj["default"];
        g.constant = gj["const"].asBool(false);
        g.description = trim(gj["description"].asString());
        if (!base.empty() && parseType(type).base == Base::I32) g.base = base;   // l'affichage d'un entier
        list.push_back(std::move(g));
    }

    // Une globale encore utilisée ne se retire pas : ses accès ne désigneraient plus rien.
    Project current;
    if (!load(project, current, err)) return false;
    for (const Variable& g : current.globals) {
        if (ids.count(g.id)) continue;
        for (const auto& kv : current.vis) {
            const Vi& vi = kv.second;
            bool used = false;
            forEachNode(vi.diagram, [&](const Node& n) {
                used = used || (n.type == kNodeVar && n.props["var"].asString() == g.id && !vi.findVariable(g.id));
                // Un registre à décalage qui travaille sur elle (0.20) l'utilise aussi.
                for (const Tunnel& t : n.tunnels) used = used || (t.var == g.id && !vi.findVariable(g.id));
            });
            if (used) {
                err = "La variable globale « " + g.name + " » est encore utilisée par le VI « " + vi.name + " ».";
                return false;
            }
        }
    }

    // Le fichier dédié ; il disparaît avec la dernière globale.
    const fs::path file = projectDir(project) / kGlobalsFile;
    if (list.empty()) {
        std::error_code ec;
        fs::remove(file, ec);
    } else if (!writeFile(file, globalsText(list), &err)) {
        return false;
    }
    // Un projet d'avant la 0.5 tenait cette liste dans project.json : elle le quitte à la première écriture.
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    if (!manifest.has("globals")) return true;
    manifest.remove("globals");
    return writeManifest(project, manifest, err);
}

bool Workspace::readVi(const std::string& project, const std::string& vi, std::string& text, std::string& err) const
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err)) return false;
    std::error_code ec;
    if (!fs::is_regular_file(viPath(project, vi), ec)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    Json data;
    Vi parsed;
    if (!parseJsonFile(viPath(project, vi), data, err) || !Vi::fromJson(data, parsed, err)) {
        err = "VI illisible (« " + vi + " ») : " + err;
        return false;
    }
    text = parsed.toText();
    // L'éditeur est prévenu qu'il s'agit d'une conversion : il replace ce qui a changé de taille.
    if (parsed.converted && startsWith(text, "{\n")) text.insert(2, "  \"converted\": true,\n");
    return true;
}

bool Workspace::saveVi(const std::string& project, const std::string& vi, const Json& data, std::string& err)
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err)) return false;
    Vi parsed;
    if (!Vi::fromJson(data, parsed, err)) {
        err = "VI invalide : " + err;
        return false;
    }
    return writeFile(viPath(project, vi), parsed.toText(), &err);
}

bool Workspace::createVi(const std::string& project, const std::string& vi, std::string& err)
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err)) return false;
    std::error_code ec;
    for (const auto& entry : fs::directory_iterator(projectDir(project), ec)) {
        if (sameNameIgnoringCase(fromPath(entry.path().filename()), vi + kViExt)) {
            err = "Un VI nommé « " + vi + " » existe déjà dans ce projet.";
            return false;
        }
    }
    return writeFile(viPath(project, vi), Vi().toText(), &err);
}

bool Workspace::duplicateVi(const std::string& project, const std::string& vi, const std::string& newName, std::string& err)
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err) || !checkName(newName, "VI", err)) return false;
    std::error_code ec;
    std::string text;
    if (!fs::is_regular_file(viPath(project, vi), ec) || !readFile(viPath(project, vi), text)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    for (const auto& entry : fs::directory_iterator(projectDir(project), ec)) {
        if (sameNameIgnoringCase(fromPath(entry.path().filename()), newName + kViExt)) {
            err = "Un VI nommé « " + newName + " » existe déjà dans ce projet.";
            return false;
        }
    }
    return writeFile(viPath(project, newName), text, &err);
}

bool Workspace::deleteVi(const std::string& project, const std::string& vi, std::string& err)
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err)) return false;
    std::error_code ec;
    if (!fs::is_regular_file(viPath(project, vi), ec)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    if (!moveToTrash(viPath(project, vi), project + " - " + vi, kViExt, err)) return false;
    Json manifest;
    std::string ignored;
    if (parseJsonFile(projectDir(project) / kProjectFile, manifest, ignored) && manifest["main"].asString() == vi) {
        manifest.set("main", "");
        return writeManifest(project, manifest, err);
    }
    return true;
}

bool Workspace::renameVi(const std::string& project, const std::string& oldName, const std::string& newName, std::string& err)
{
    if (!checkProject(project, err) || !checkName(oldName, "VI", err) || !checkName(newName, "VI", err)) return false;
    if (oldName == newName) return true;
    std::error_code ec;
    if (!fs::is_regular_file(viPath(project, oldName), ec)) {
        err = "VI introuvable : « " + oldName + " ».";
        return false;
    }
    const bool caseOnly = sameNameIgnoringCase(oldName, newName);
    if (!caseOnly) {
        for (const auto& entry : fs::directory_iterator(projectDir(project), ec)) {
            if (sameNameIgnoringCase(fromPath(entry.path().filename()), newName + kViExt)) {
                err = "Un VI nommé « " + newName + " » existe déjà dans ce projet.";
                return false;
            }
        }
    }
    fs::rename(viPath(project, oldName), viPath(project, newName), ec);
    if (ec) {
        err = "Impossible de renommer le fichier du VI.";
        return false;
    }

    // Les appels de sous-VI désignent le VI par son nom : on les met à jour dans tout le projet.
    Project p;
    std::string loadErr;
    if (loadProject(projectDir(project), p, loadErr)) {
        for (auto& kv : p.vis) {
            bool changed = false;
            forEachNode(kv.second.diagram, [&](Node& n) {
                if (n.type == kNodeSubVi && n.props["vi"].asString() == oldName) {
                    n.props.set("vi", newName);
                    changed = true;
                }
            });
            if (changed && !writeFile(viPath(project, kv.first), kv.second.toText(), &err)) return false;
        }
    }
    Json manifest;
    if (parseJsonFile(projectDir(project) / kProjectFile, manifest, loadErr) && manifest["main"].asString() == oldName) {
        manifest.set("main", newName);
        return writeManifest(project, manifest, err);
    }
    return true;
}

Json Workspace::settings() const
{
    Json j;
    std::string ignored;
    if (!parseJsonFile(root_ / kSettingsFile, j, ignored) || !j.isObject()) j = Json::object();
    return j;
}

bool Workspace::saveSettings(const Json& settings, std::string& err)
{
    return writeFile(root_ / kSettingsFile, settings.dump(2), &err);
}

Json exampleList()
{
    const std::string prefix = "examples/";
    std::map<std::string, std::string> found;   // nom -> description de son VI principal
    for (const std::string& res : listResources(prefix)) {
        const std::string rest = res.substr(prefix.size());
        const std::size_t cut = rest.find('/');
        if (cut == std::string::npos) continue;
        const std::string name = rest.substr(0, cut);
        if (found.count(name) || !isValidName(name)) continue;
        std::string description;
        std::string text;
        try {
            if (loadResource(prefix + name + "/" + kProjectFile, text)) {
                const std::string main = Json::parse(text)["main"].asString();
                if (isValidName(main) && loadResource(prefix + name + "/" + main + kViExt, text))
                    description = Json::parse(text)["description"].asString();
            }
        } catch (const JsonError&) {
            description.clear();
        }
        found[name] = description;
    }
    Json list = Json::array();
    for (const auto& kv : found) {
        Json e = Json::object();
        e.set("name", kv.first);
        e.set("description", kv.second);
        list.push(e);
    }
    return list;
}

fs::path userConfigPath()
{
    return userConfigFile();
}

std::string lastWorkspace()
{
    return loadUserConfig()["workspace"].asString();
}

std::vector<std::string> recentWorkspaces(const fs::path& current)
{
    std::vector<std::string> out;
    const Json cfg = loadUserConfig();
    std::error_code ec;
    for (const Json& j : cfg["recent"].items()) {
        const std::string p = j.asString();
        if (p.empty()) continue;
        const fs::path dir = toPath(p);
        if (!fs::is_directory(dir, ec) || fs::equivalent(dir, current, ec)) continue;
        out.push_back(nativePath(dir));
    }
    return out;
}

void rememberWorkspace(const fs::path& current, const fs::path& previous)
{
    const fs::path file = userConfigFile();
    if (file.empty()) return;
    Json cfg = loadUserConfig();
    const std::string cur = nativePath(current);
    const std::string prev = nativePath(previous);
    std::vector<std::string> recent;
    if (prev != cur) recent.push_back(prev);
    for (const Json& j : cfg["recent"].items()) {
        const std::string p = j.asString();
        if (p.empty() || p == cur || std::find(recent.begin(), recent.end(), p) != recent.end()) continue;
        if (recent.size() < 8) recent.push_back(p);
    }
    Json list = Json::array();
    for (const std::string& p : recent) list.push(Json(p));
    cfg.set("workspace", cur);
    cfg.set("recent", list);
    std::error_code ec;
    fs::create_directories(file.parent_path(), ec);
    std::string ignored;
    writeFile(file, cfg.dump(2), &ignored);
}

bool prepareBuild(const Project& project, const ProjectAnalysis& analysis, bool debug, PreparedBuild& out, std::string& err)
{
    out = PreparedBuild();
    if (!generateProject(project, analysis, out.generated, err)) return false;

    const fs::path buildDir = project.dir / "build";
    const fs::path genDir = buildDir / "gen";
    std::error_code ec;
    fs::create_directories(genDir, ec);
    fs::create_directories(buildDir / "bin", ec);
    fs::create_directories(buildDir / "obj", ec);
    if (!fs::is_directory(genDir, ec)) {
        err = "Impossible de créer le dossier de génération : " + nativePath(genDir);
        return false;
    }

    // Retire les fichiers d'une génération précédente qui ne sont plus produits (VI supprimé ou renommé).
    std::set<std::string> wanted;
    for (const GeneratedFile& f : out.generated.files) wanted.insert(f.name);
    std::vector<fs::path> stale;
    for (const auto& entry : fs::directory_iterator(genDir, ec)) {
        if (entry.is_regular_file(ec) && !wanted.count(fromPath(entry.path().filename()))) stale.push_back(entry.path());
    }
    for (const fs::path& p : stale) fs::remove(p, ec);

    // N'écrit que ce qui a changé : les dates des fichiers restent utiles aux outils externes.
    for (const GeneratedFile& f : out.generated.files) {
        const fs::path path = genDir / toPath(f.name);
        std::string current;
        if (readFile(path, current) && current == f.content) continue;
        if (!writeFile(path, f.content, &err)) return false;
    }

    out.request.buildDir = buildDir;
    out.request.exeName = out.generated.exeName;
    out.request.debug = debug;
    // La norme du projet (0.28) ; le préprocesseur conforme de MSVC dès qu'une macro est variadique, ou en C++20.
    out.request.standard = project.standard;
    bool variadic = project.standard == "c++20";
    for (const Macro& m : project.macros) variadic = variadic || m.variadic();
    for (const auto& kv : project.vis)
        for (const Macro& m : kv.second.macros) variadic = variadic || m.variadic();
    out.request.conformingPreprocessor = variadic;
    out.request.includeDirs.push_back("gen");
    if (project.hasUserBlocksDir) out.request.includeDirs.push_back("../blocs");
    for (const std::string& src : out.generated.sources) out.request.sources.push_back("gen/" + src);
    for (const fs::path& src : project.userSources) out.request.sources.push_back("../blocs/" + fromPath(src.filename()));
    out.executable = builtExecutable(out.request);
    return true;
}

std::vector<Diagnostic> compileDiagnostics(const PreparedBuild& build, const std::string& output)
{
    const std::size_t kMax = 40;   // au-delà, une erreur en entraîne surtout d'autres
    std::vector<Diagnostic> out;
    std::set<std::string> seen;
    for (const CompilerMessage& m : parseCompilerOutput(output)) {
        SourcePlace place = locate(build.generated, m.at.file, m.at.line, m.at.column);
        bool elsewhere = false;   // signalé ailleurs que dans le code du nœud : le message garde son emplacement
        if (place.node.empty()) {
            elsewhere = !m.at.file.empty();
            for (const SourceRef& ref : m.related) {
                const SourcePlace other = locate(build.generated, ref.file, ref.line, ref.column);
                if (other.node.empty()) continue;
                place = other;
                break;
            }
        }
        Diagnostic d;
        d.compiler = true;
        d.severity = m.error ? "error" : "warning";
        d.message = m.text;
        if (elsewhere) {
            std::string file = m.at.file;
            std::replace(file.begin(), file.end(), '\\', '/');
            d.message = file + ":" + std::to_string(m.at.line) + " : " + m.text;
        }
        if (!place.node.empty()) {
            d.vi = place.vi;
            d.node = place.node;
            d.line = place.line;
            d.column = place.column;
        }
        const std::string key = d.severity + "\n" + d.vi + "\n" + d.node + "\n" + std::to_string(d.line) + "\n" + d.message;
        if (!seen.insert(key).second) continue;
        out.push_back(d);
        if (out.size() >= kMax) break;
    }
    return out;
}

}  // namespace fl
