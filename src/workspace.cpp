#include "workspace.h"

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <map>
#include <set>
#include <system_error>
#include <thread>

#include "codeui.h"
#include "debugrun.h"
#include "dll.h"
#include "library.h"
#include "resources.h"
#include "textproject.h"
#include "tiers.h"
#include "view.h"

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

// Le nom d'un VI, ou la clé d'un membre de classe (0.41).
bool checkVi(const std::string& vi, std::string& err)
{
    std::string why;
    if (!isViKey(vi, &why)) {
        err = "Nom de VI invalide : " + why + ".";
        return false;
    }
    return true;
}

// Ce qu'un message dit d'un VI ou d'un membre (0.41) : « le VI « Mesure » », « la méthode « lire » de « Capteur » ».
std::string viWords(const Vi& vi)
{
    if (!vi.isMember()) return "le VI « " + vi.name + " »";
    const std::string what = vi.role == kRoleConstructor ? "le constructeur" : vi.role == kRoleDestructor ? "le destructeur" : "la méthode";
    return what + " « " + vi.member + " » de « " + vi.cls + " »";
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
    std::string cls, member;
    if (splitMemberKey(vi, cls, member)) return projectDir(project) / kClassesDir / toPath(cls) / toPath(member + kViExt);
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

// Le format suit ce que le manifeste contient : une version de l'outil qui n'en connaît pas tout le dit alors, plutôt que de
// construire autre chose. Celui d'une version plus récente reste ce qu'il est.
bool Workspace::writeManifest(const std::string& project, const Json& manifest, std::string& err)
{
    Json out = manifest;
    const int before = manifest["format"].asInt(1);
    const int format = hasOptions(manifest) || manifest["kind"].asString() == kProjectText ? 3 : manifest["ihm"]["kind"].asString() == "web" ? 2 : 1;
    if (before <= kProjectFormat && before != format) out.set("format", format);
    return writeFile(projectDir(project) / kProjectFile, out.dump(2), &err);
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
    moveFile(what, target, ec);
    if (ec) {
        err = "Impossible de déplacer « " + nativePath(what) + " » dans la corbeille du workspace : "
              "un de ses fichiers est peut-être ouvert dans un autre programme.";
        return false;
    }
    return true;
}

// --- Les bibliothèques (0.49) ---------------------------------------------------------------------------------------

namespace {

// Un nom de fichier d'en-tête permis : sans dossier, fini par .h ou .hpp.
bool isHeaderName(const std::string& name)
{
    if (name.empty() || name.size() > 80 || name.find_first_of("/\\:*?\"<>|") != std::string::npos || name[0] == '.') return false;
    const std::string l = toLowerAscii(name);
    return endsWith(l, ".h") || endsWith(l, ".hpp") || endsWith(l, ".hxx");
}

}  // namespace

bool Workspace::createLibrary(const std::string& project, const std::string& name, const std::string& file, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (!isLibraryName(name)) {
        err = "« " + name + " » ne convient pas comme nom de bibliothèque : des lettres sans accent, des chiffres, « _ » ou « - », 40 au plus, une lettre d'abord.";
        return false;
    }
    const fs::path dir = projectDir(project) / kDllDir;
    std::error_code ec;
    if (fs::is_directory(dir, ec)) {
        for (const auto& entry : fs::directory_iterator(dir, ec)) {
            const std::string f = fromPath(entry.path().filename());
            if (f.size() <= 5 || toLowerAscii(f.substr(f.size() - 5)) != ".json") continue;
            const std::string other = f.substr(0, f.size() - 5);
            // Le même nom aux majuscules près, ou le même nom en C++ (« a-b » et « a_b » : fldll_a_b).
            if (toLowerAscii(other) == toLowerAscii(name) || toLowerAscii(cppIdent(other, "dll")) == toLowerAscii(cppIdent(name, "dll"))) {
                err = "Le projet a déjà une bibliothèque « " + other + " »" + (toLowerAscii(other) == toLowerAscii(name) ? "" : ", au même nom dans le code C++") + ".";
                return false;
            }
        }
    }
    fs::create_directories(dir, ec);
    DllLibraryDef def;
    def.name = name;
    def.fileWindows = trim(file).empty() ? name + ".dll" : trim(file);
    def.fileLinux = "lib" + name + ".so";
    def.header = name + ".h";
    const fs::path header = dir / toPath(def.header);
    if (!fs::exists(header, ec)) {
        const std::string text =
            "/* " + def.header + " — l'en-tête de la bibliothèque « " + name + " ».\n"
            "   Collez ici celui du fournisseur, tel quel (ou importez-le depuis la page de la bibliothèque), ou écrivez les\n"
            "   déclarations des fonctions à appeler, par exemple :\n"
            "       int ma_fonction(int a, double b);\n"
            "   puis cochez sur la page celles qui deviennent des blocs. */\n";
        if (!writeFile(header, text, &err)) return false;
    }
    return writeFile(dir / toPath(name + ".json"), def.toJson().dump(2) + "\n", &err);
}

bool Workspace::saveLibrary(const std::string& project, const std::string& name, const Json& definition, const std::string* header, std::string& err)
{
    if (!checkProject(project, err)) return false;
    const fs::path dir = projectDir(project) / kDllDir;
    std::error_code ec;
    if (!isLibraryName(name) || !fs::is_regular_file(dir / toPath(name + ".json"), ec)) {
        err = "Le projet n'a pas de bibliothèque « " + name + " ».";
        return false;
    }
    DllLibraryDef def;
    if (!readLibraryDef(definition, name, def, err)) {
        err = "Définition de la bibliothèque illisible : " + err + ".";
        return false;
    }
    if (!isHeaderName(def.header)) {
        err = "« " + def.header + " » ne convient pas comme nom d'en-tête : un nom de fichier fini par « .h », sans dossier.";
        return false;
    }
    for (const DllFunctionDef& f : def.functions) {
        if (!isPlainIdent(f.name)) {
            err = "« " + f.name + " » n'est pas un nom de fonction du C.";
            return false;
        }
    }
    if (header && !writeFile(dir / toPath(def.header), *header, &err)) return false;
    return writeFile(dir / toPath(name + ".json"), def.toJson().dump(2) + "\n", &err);
}

// --- Les fichiers C et C++ libres (code/) ---------------------------------------------------------------------------

bool Workspace::codePath(const std::string& project, const std::string& name, bool exists, fs::path& path, std::string& err) const
{
    if (!checkProject(project, err)) return false;
    // Un fichier rangé là par un autre programme peut porter un nom que Filaire ne donnerait pas : il s'ouvre quand même.
    if (!isCodePath(name) || codeKind(name, isText(project)) == CodeKind::None) {
        err = "« " + name + " » n'est pas le nom d'un fichier C ou C++.";
        return false;
    }
    path = projectDir(project) / kCodeDir / toPath(name);
    std::error_code ec;
    if (exists && !fs::is_regular_file(path, ec)) {
        err = "Le projet n'a pas de fichier « " + std::string(kCodeDir) + "/" + name + " ».";
        return false;
    }
    return true;
}

bool Workspace::readCode(const std::string& project, const std::string& name, std::string& text, std::string& digest, std::string& err) const
{
    fs::path path;
    if (!codePath(project, name, true, path, err)) return false;
    std::string raw;
    if (!readFile(path, raw)) {
        err = "Lecture impossible : " + nativePath(path);
        return false;
    }
    if (raw.size() > kMaxCodeFile) {
        err = "« " + name + " » dépasse 2 Mo : l'éditeur ne l'ouvre pas. Il est compilé avec le projet comme les autres.";
        return false;
    }
    digest = contentDigest(raw);
    if (startsWith(raw, "\xEF\xBB\xBF")) raw.erase(0, 3);
    if (!isUtf8Text(raw)) {
        err = "« " + name + " » n'est pas un texte en UTF-8 : l'éditeur abîmerait ses accents. Convertissez-le d'abord (dans VS Code : « Save with Encoding », UTF-8). "
              "Il est compilé avec le projet comme les autres.";
        return false;
    }
    text.clear();
    for (std::size_t i = 0; i < raw.size(); ++i)
        if (raw[i] != '\r' || i + 1 >= raw.size() || raw[i + 1] != '\n') text += raw[i];
    return true;
}

bool Workspace::saveCode(const std::string& project, const std::string& name, const std::string& text, std::string& digest, bool& conflict, std::string& err)
{
    conflict = false;
    fs::path path;
    if (!codePath(project, name, false, path, err) || isUiFile(project, name, err)) return false;
    if (text.size() > kMaxCodeFile) {
        err = "Ce texte dépasse 2 Mo.";
        return false;
    }
    std::string raw;
    std::error_code ec;
    const bool present = fs::is_regular_file(path, ec);
    if (present && !readFile(path, raw)) {
        err = "Lecture impossible : " + nativePath(path);
        return false;
    }
    if (!digest.empty() && (!present || contentDigest(raw) != digest)) {
        conflict = true;
        err = present ? "« " + name + " » a changé sur le disque depuis son ouverture : un autre programme l'a modifié."
                      : "« " + name + " » n'est plus sur le disque : un autre programme l'a supprimé ou renommé.";
        return false;
    }
    // Il garde ses fins de ligne et sa marque d'ordre : seul ce qui a été tapé change.
    const bool crlf = raw.find("\r\n") != std::string::npos;
    std::string out = startsWith(raw, "\xEF\xBB\xBF") ? "\xEF\xBB\xBF" : "";
    for (const char c : text) {
        if (c == '\n' && crlf) out += '\r';
        out += c;
    }
    fs::create_directories(path.parent_path(), ec);
    if (!writeFile(path, out, &err)) return false;
    digest = contentDigest(out);
    return true;
}

bool Workspace::isText(const std::string& project) const
{
    Json manifest;
    std::string ignored;
    return parseJsonFile(projectDir(project) / kProjectFile, manifest, ignored) && manifest["kind"].asString() == kProjectText;
}

bool Workspace::isUiFile(const std::string& project, const std::string& name, std::string& err) const
{
    if (toLowerAscii(name) != kUiHeader) return false;
    Json manifest;
    std::string ignored, text;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, ignored) || manifest["kind"].asString() != kProjectText || manifest["ihm"]["kind"].asString() != "web")
        return false;
    // Celui que l'utilisateur a écrit sous ce nom reste à lui : l'analyse lui demande de le renommer.
    if (readFile(projectDir(project) / kCodeDir / toPath(name), text) && !isUiHeader(text)) return false;
    err = "« " + name + " » est l'en-tête que Filaire écrit d'après l'IHM du projet : il change avec elle, et ne se modifie pas autrement.";
    return true;
}

// Le nom d'un fichier ou d'un dossier de code/ est-il libre ? Sous Windows, « Sonde.cpp » et « sonde.cpp » sont le même, à
// chaque étage du chemin : un dossier qui existe se nomme comme il s'écrit. except : ce qu'on renomme, qui ne se gêne pas lui-même.
bool Workspace::freeCodeEntry(const std::string& project, const std::string& name, const std::string& except, std::string& err) const
{
    const std::vector<std::string> parts = split(name, '/');
    std::string at;   // le chemin parcouru
    for (std::size_t k = 0; k < parts.size(); ++k) {
        const bool last = k + 1 == parts.size();
        std::error_code ec;
        for (const auto& entry : fs::directory_iterator(projectDir(project) / kCodeDir / toPath(at), ec)) {
            const std::string other = fromPath(entry.path().filename());
            if (toLowerAscii(other) != toLowerAscii(parts[k])) continue;
            const bool folder = entry.is_directory(ec);
            if (at + other == except || (!last && folder && other == parts[k])) continue;
            err = std::string("Le projet a déjà un ") + (folder ? "dossier « " : "fichier « ") + at + other + " ».";
            return false;
        }
        at += parts[k] + "/";
    }
    return true;
}

bool Workspace::freeCodeName(const std::string& project, const std::string& name, const std::string& except, std::string& err) const
{
    std::string why;
    if (!isCodeFileName(name, &why, isText(project))) {
        err = "« " + name + " » ne convient pas : " + why + ".";
        return false;
    }
    return freeCodeEntry(project, name, except, err);
}

bool Workspace::createCode(const std::string& project, const std::string& name, const std::string* text, std::string& err)
{
    if (!checkProject(project, err) || isUiFile(project, name, err) || !freeCodeName(project, name, std::string(), err)) return false;
    if (text && (text->size() > kMaxCodeFile || !isUtf8Text(*text))) {
        err = "« " + name + " » dépasse 2 Mo, ou n'est pas un texte en UTF-8. Copiez-le vous-même dans le dossier " + kCodeDir + "/ du projet.";
        return false;
    }
    const fs::path file = projectDir(project) / kCodeDir / toPath(name);
    std::error_code ec;
    fs::create_directories(file.parent_path(), ec);
    if (text) return writeFile(file, *text, &err);
    if (!isText(project)) return writeFile(file, starterCodeFile(name), &err);
    // Dans un projet textuel : un en-tête commence par sa garde, une source par l'en-tête qui l'accompagne, s'il y est.
    std::string start;
    if (codeKind(name) == CodeKind::Header) start = "#pragma once\n\n";
    else if (codeKind(name) != CodeKind::None) {
        for (const char* ext : {".h", ".hpp", ".hxx"}) {
            fs::path header = file;
            header.replace_extension(ext);
            if (start.empty() && fs::is_regular_file(header, ec)) start = "#include \"" + fromPath(header.filename()) + "\"\n\n";
        }
    }
    return writeFile(file, start, &err);
}

bool Workspace::renameCode(const std::string& project, const std::string& name, const std::string& newName, std::string& err)
{
    fs::path path;
    if (!codePath(project, name, true, path, err) || isUiFile(project, name, err) || isUiFile(project, newName, err) || !freeCodeName(project, newName, name, err)) return false;
    const fs::path target = projectDir(project) / kCodeDir / toPath(newName);
    std::error_code ec;
    fs::create_directories(target.parent_path(), ec);
    moveFile(path, target, ec);
    if (!ec) return followExcluded(project, name, newName, err);
    err = "« " + name + " » n'a pas pu être renommé : il est peut-être ouvert dans un autre programme.";
    return false;
}

bool Workspace::deleteCode(const std::string& project, const std::string& name, std::string& err)
{
    fs::path path;
    if (!codePath(project, name, true, path, err) || isUiFile(project, name, err)) return false;
    return moveToTrash(path, project + " - " + fromPath(path.stem()), fromPath(path.extension()), err) && followExcluded(project, name, std::string(), err);
}

bool Workspace::codeFolderPath(const std::string& project, const std::string& name, fs::path& path, std::string& err) const
{
    if (!checkProject(project, err)) return false;
    path = projectDir(project) / kCodeDir / toPath(name);
    std::error_code ec;
    if (isCodePath(name) && fs::is_directory(path, ec)) return true;
    err = "Le projet n'a pas de dossier « " + std::string(kCodeDir) + "/" + name + " ».";
    return false;
}

bool Workspace::createCodeFolder(const std::string& project, const std::string& name, std::string& err)
{
    if (!checkProject(project, err)) return false;
    std::string why;
    if (!isCodeFolderName(name, &why)) {
        err = "« " + name + " » ne convient pas : " + why + ".";
        return false;
    }
    if (!freeCodeEntry(project, name, std::string(), err)) return false;
    std::error_code ec;
    if (fs::create_directories(projectDir(project) / kCodeDir / toPath(name), ec) && !ec) return true;
    err = "Impossible de créer le dossier « " + name + " ».";
    return false;
}

bool Workspace::renameCodeFolder(const std::string& project, const std::string& name, const std::string& newName, std::string& err)
{
    fs::path path;
    std::string why;
    if (!codeFolderPath(project, name, path, err)) return false;
    if (!isCodeFolderName(newName, &why)) {
        err = "« " + newName + " » ne convient pas : " + why + ".";
        return false;
    }
    if (startsWith(toLowerAscii(newName) + "/", toLowerAscii(name) + "/") && toLowerAscii(newName) != toLowerAscii(name)) {
        err = "Un dossier ne peut pas entrer dans lui-même.";
        return false;
    }
    if (!freeCodeEntry(project, newName, name, err)) return false;
    const fs::path target = projectDir(project) / kCodeDir / toPath(newName);
    std::error_code ec;
    fs::create_directories(target.parent_path(), ec);
    moveFile(path, target, ec);
    if (!ec) return followExcluded(project, name, newName, err);
    err = "« " + name + " » n'a pas pu être renommé : un de ses fichiers est peut-être ouvert dans un autre programme.";
    return false;
}

bool Workspace::deleteCodeFolder(const std::string& project, const std::string& name, std::string& err)
{
    fs::path path;
    if (!codeFolderPath(project, name, path, err)) return false;
    return moveToTrash(path, project + " - " + fromPath(path.filename()), std::string(), err) && followExcluded(project, name, std::string(), err);
}

bool Workspace::followExcluded(const std::string& project, const std::string& from, const std::string& to, std::string& err)
{
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    if (manifest["exclude"].size() == 0) return true;
    Json list = Json::array();
    bool changed = false;
    for (const Json& e : manifest["exclude"].items()) {
        const std::string name = e.asString();
        const bool inside = startsWith(name, from + "/");
        if (name != from && !inside) {
            list.push(e);
            continue;
        }
        changed = true;
        if (!to.empty()) list.push(Json(to + (inside ? name.substr(from.size()) : std::string())));
    }
    if (!changed) return true;
    if (list.size() > 0) manifest.set("exclude", list);
    else manifest.remove("exclude");
    return writeManifest(project, manifest, err);
}

bool Workspace::setExcluded(const std::string& project, const std::string& name, bool excluded, std::string& err)
{
    if (!checkProject(project, err)) return false;
    const fs::path path = projectDir(project) / kCodeDir / toPath(name);
    std::error_code ec;
    if (!isCodePath(name) || !fs::exists(path, ec)) {
        err = "Le projet n'a pas de « " + std::string(kCodeDir) + "/" + name + " ».";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    if (manifest["kind"].asString() != kProjectText) {
        err = "Seul un projet textuel laisse une source hors du programme.";
        return false;
    }
    if (excluded && isUiFile(project, name, err)) return false;
    std::vector<std::string> list;
    for (const Json& e : manifest["exclude"].items()) {
        const std::string one = e.asString();
        // Un dossier exclu emporte ce qu'il contient : ce qui y est nommé à part ne compte plus.
        if (one == name || (excluded && startsWith(one, name + "/"))) continue;
        if (!excluded && startsWith(name, one + "/")) {
            err = "« " + name + " » est dans « " + one + " », un dossier laissé hors du programme : c'est lui qu'il faut y remettre.";
            return false;
        }
        list.push_back(one);
    }
    if (excluded) list.push_back(name);
    std::sort(list.begin(), list.end());
    Json out = Json::array();
    for (const std::string& one : list) out.push(Json(one));
    if (list.empty()) manifest.remove("exclude");
    else manifest.set("exclude", out);
    return writeManifest(project, manifest, err);
}

bool Workspace::deleteLibrary(const std::string& project, const std::string& name, std::string& err)
{
    if (!checkProject(project, err)) return false;
    const fs::path dir = projectDir(project) / kDllDir;
    const fs::path file = dir / toPath(name + ".json");
    std::error_code ec;
    if (!isLibraryName(name) || !fs::is_regular_file(file, ec)) {
        err = "Le projet n'a pas de bibliothèque « " + name + " ».";
        return false;
    }
    std::string text;
    DllLibraryDef def;
    std::string ignored;
    bool known = false;
    if (readFile(file, text)) {
        try {
            known = readLibraryDef(Json::parse(text), name, def, ignored);
        } catch (const JsonError&) {
        }
    }
    if (!moveToTrash(file, project + " - " + name, ".json", err)) return false;
    if (known && isHeaderName(def.header) && fs::is_regular_file(dir / toPath(def.header), ec)) {
        // Un autre fichier de bibliothèque qui se sert du même en-tête le garde.
        bool shared = false;
        for (const auto& entry : fs::directory_iterator(dir, ec)) {
            if (!endsWith(toLowerAscii(fromPath(entry.path().filename())), ".json")) continue;
            std::string other;
            DllLibraryDef od;
            if (!readFile(entry.path(), other)) continue;
            try {
                const std::string stem = fromPath(entry.path().stem());
                if (readLibraryDef(Json::parse(other), stem, od, ignored) && od.header == def.header) shared = true;
            } catch (const JsonError&) {
            }
        }
        if (!shared && !moveToTrash(dir / toPath(def.header), project + " - " + def.header, "", err)) return false;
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
    moveFile(projectDir(oldName), projectDir(newName), ec);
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

bool Workspace::createProject(const std::string& name, std::string& err, const std::string& kind, const std::string& output, bool ihm)
{
    const bool text = kind == "c" || kind == "cpp";
    if (!text && !kind.empty() && kind != "diagram") {
        err = "Sorte de projet inconnue : « " + kind + " » (diagram, cpp ou c).";
        return false;
    }
    if (output != "exe" && output != "dll" && output != "lib") {
        err = "Sortie inconnue : « " + output + " » (exe, dll ou lib).";
        return false;
    }
    if (ihm && (!text || output != "exe")) {
        err = "Seul un programme textuel naît avec son IHM.";
        return false;
    }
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
    if (text) {
        manifest.set("kind", kProjectText);
        manifest.set("type", output);
        Json build = Json::object();
        build.set("warnings", "extra");   // du code écrit à la main : ce que le compilateur y trouve de louche se dit
        manifest.set("build", build);
        if (!writeManifest(name, manifest, err)) return false;
        for (const auto& file : ihm ? std::vector<std::pair<std::string, std::string>>{starterUiSource(name, kind)} : starterTextProject(name, kind, output)) {
            const fs::path path = projectDir(name) / kCodeDir / toPath(file.first);
            fs::create_directories(path.parent_path(), ec);
            if (!writeFile(path, file.second, &err)) return false;
        }
        return !ihm || setIhm(name, "web", err);
    }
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
    if (!isCppStandard(standard, false)) {
        err = "Norme du C++ inconnue : « " + standard + " » (c++17, c++20 ou c++23).";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    // Le C++17 est la norme d'un projet qui n'en dit rien : project.json ne nomme que les autres.
    if (standard == "c++17") manifest.remove("standard");
    else manifest.set("standard", standard);
    return writeManifest(project, manifest, err);
}

bool Workspace::setOutput(const std::string& project, const std::string& type, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (type != "exe" && type != "dll" && type != "lib") {
        err = "Sortie inconnue : « " + type + " » (exe, dll ou lib).";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    manifest.set("type", type);   // les VI exportés restent notés : revenir à une bibliothèque les retrouve
    return writeManifest(project, manifest, err);
}

bool Workspace::setOptions(const std::string& project, const Json& changes, std::string& err)
{
    if (!checkProject(project, err)) return false;
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    for (const Json::Member& m : changes.members())
        if (!setOption(manifest, m.first, m.second, err)) return false;   // rien n'est écrit si l'une d'elles ne va pas
    return writeManifest(project, manifest, err);
}

bool Workspace::setIhm(const std::string& project, const std::string& kind, std::string& err, bool* rewritten, std::string* created)
{
    if (rewritten) *rewritten = false;
    if (created) created->clear();
    if (!checkProject(project, err)) return false;
    if (kind != "none" && kind != "panel" && kind != "web") {
        err = "IHM inconnue : « " + kind + " » (none, panel ou web).";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    std::error_code ec;
    const bool text = manifest["kind"].asString() == kProjectText;
    if (text && kind == "panel") {
        err = "Un projet textuel n'a pas de VI, dont la face-avant serait l'IHM : choisissez « web », l'IHM du projet.";
        return false;
    }
    if (kind == "web") {
        // La vue que le projet nomme déjà ; sinon la seule que son dossier ihm/ contient ; sinon « principale ».
        std::string view = manifest["ihm"]["view"].asString();
        if (!isViewName(view)) {
            std::vector<std::string> found;
            for (const auto& entry : fs::directory_iterator(projectDir(project) / kIhmDir, ec)) {
                const std::string name = fromPath(entry.path().filename());
                if (isViewName(name) && fs::is_regular_file(entry.path() / kViewFile, ec)) found.push_back(name);
            }
            view = found.size() == 1 ? found.front() : std::string(kViewName);
        }
        // Une vue sans modèle : celui d'une vue dessinée encore vide, sans toucher à ce qui s'y trouve déjà. Un dossier où
        // l'on a déjà écrit une page (index.html) garde sa page : son modèle la nomme, et la vue reste écrite à la main.
        const fs::path dir = projectDir(project) / kIhmDir / toPath(view);
        if (!fs::is_regular_file(dir / kViewFile, ec)) {
            std::vector<std::pair<std::string, std::string>> files;
            if (!starterView(files, err)) return false;
            fs::create_directories(dir, ec);
            if (ec) {
                err = "Impossible de créer le dossier de l'IHM du projet, " + std::string(kIhmDir) + "/" + view + ".";
                return false;
            }
            if (fs::is_regular_file(dir / "index.html", ec) && !text) {
                Json model = Json::object();
                model.set("page", "index.html");
                files = {{kViewFile, viewText(loadView(projectDir(project), view, &model))}};
            } else if (text) {
                // Un programme écrit à la main qui se termine ferme sa fenêtre : elle ne garde pas ses dernières valeurs.
                Json model = Json::parse(files.front().second);
                Json window = model["window"];
                window.set("end", "close");
                model.set("window", window);
                files = {{kViewFile, viewText(loadView(projectDir(project), view, &model, true))}};
            }
            for (const auto& file : files) {
                const fs::path target = dir / toPath(file.first);
                if (fs::exists(target, ec)) continue;
                fs::create_directories(target.parent_path(), ec);
                if (!writeFile(target, file.second, &err)) return false;
            }
            if (created) *created = std::string(kIhmDir) + "/" + view;
        }
        Json ihm = Json::object();
        ihm.set("kind", "web");
        ihm.set("view", view);
        manifest.set("ihm", ihm);
        if (!writeManifest(project, manifest, err)) return false;
        Project chosen;
        std::string ignored;   // ce qui empêche d'écrire ui.h, l'analyse le dit
        if (text && load(project, chosen, ignored)) refreshUiHeader(chosen, ignored);
        return true;
    }
    if (text) {
        removeUiHeader(projectDir(project));
        if (!manifest.has("ihm")) return true;
        manifest.remove("ihm");
        return writeManifest(project, manifest, err);
    }
    // La face-avant du VI principal, ou rien : c'est ce VI qui le dit (« panel.ihm.on »).
    const std::string main = manifest["main"].asString("Main");
    const bool on = kind == "panel";
    if (isValidName(main) && fs::is_regular_file(viPath(project, main), ec)) {
        Vi vi;
        if (!readViFile(viPath(project, main), vi, err)) {
            err = "Le VI principal du projet, « " + main + " », ne se lit pas : " + err;
            return false;
        }
        if (vi.ihmOn() != on) {
            // Où rien n'était posé ni réglé, l'éditeur montrait ses entrées et ses sorties dans la famille de design des éléments
            // neufs, « Moderne » : elles la gardent (web/js/doc.js, settleDesigns).
            if (!vi.hasPanel() && !vi.hasIhm()) {
                for (const Variable& v : vi.variables) {
                    if (v.scope == "local") continue;
                    PanelItem item;
                    item.var = v.id;
                    item.data = Json::object();
                    item.data.set("var", v.id);
                    item.data.set("design", "soft");
                    vi.panel.push_back(std::move(item));
                }
            }
            if (!vi.hasIhm()) vi.ihm = Json::object();
            vi.ihm.set("on", on);
            // Relu avant d'être écrit : une IHM qui ne disait rien de sa zone prend celle d'office, et le fichier est celui
            // que l'éditeur aurait enregistré.
            Vi written;
            try {
                if (!Vi::fromJson(Json::parse(vi.toText()), written, err)) return false;
            } catch (const JsonError& e) {
                err = e.what();
                return false;
            }
            if (!writeFile(viPath(project, main), written.toText(), &err)) return false;
            if (rewritten) *rewritten = true;
        }
    } else if (on) {
        err = "Le VI principal du projet, « " + main + " », est introuvable : sa face-avant ne peut pas être l'IHM du programme.";
        return false;
    }
    if (manifest.has("ihm")) {
        manifest.remove("ihm");
        return writeManifest(project, manifest, err);
    }
    return true;
}

// --- La vue web, pour l'éditeur visuel ------------------------------------------------------------------------------

namespace {

// Le dossier de la vue web que le projet a choisie ; faux, et pourquoi, s'il n'en a pas.
bool viewOf(const Workspace& ws, const std::string& project, Project& p, std::string& err)
{
    if (!ws.load(project, p, err)) return false;
    std::error_code ec;
    if (!p.hasView() || !isViewName(p.ihmView) || !fs::is_directory(p.view.dir, ec)) {
        err = "Le projet « " + project + " » n'a pas d'IHM à lui : choisissez « IHM du projet » dans « IHM du programme », au menu du projet.";
        return false;
    }
    return true;
}

// Les images qu'une vue montre : ce que l'éditeur accepte d'y ajouter.
bool isImageName(const std::string& name)
{
    const std::string lower = toLowerAscii(name);
    for (const char* ext : {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico"})
        if (endsWith(lower, ext) && lower.size() > std::string(ext).size()) return true;
    return false;
}

}  // namespace

bool Workspace::readView(const std::string& project, Json& out, std::string& err) const
{
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    const View& view = p.view;
    out = Json::object();
    out.set("name", Json(view.name));
    out.set("dir", Json(std::string(kIhmDir) + "/" + view.name));
    out.set("model", viewModel(view));
    Json files = Json::array();
    for (const ViewFile& f : view.files) {
        Json fj = Json::object();
        fj.set("path", Json(f.path));
        fj.set("size", Json(static_cast<double>(f.size)));
        files.push(fj);
    }
    out.set("files", files);
    // Sa page écrite à la main garde les éléments de l'outil : l'éditeur montre alors les réglages qui valent pour eux.
    out.set("kit", Json(viewKeepsElements(view)));
    // L'empreinte est celle du texte d'où vient ce modèle, et non du fichier lu une seconde fois : un autre programme a pu
    // l'écrire entre les deux, et l'éditeur garderait l'ancien modèle en croyant avoir le nouveau.
    out.set("digest", Json(view.digest));
    return true;
}

bool Workspace::saveView(const std::string& project, const Json& model, std::string& digest, bool& conflict, std::string& err)
{
    conflict = false;
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    if (!model.isObject() || model["format"].asInt(1) > kViewFormat) {
        err = "Le modèle de la vue ne se lit pas.";
        return false;
    }
    const fs::path path = p.view.dir / kViewFile;
    std::string raw;
    std::error_code ec;
    const bool present = fs::is_regular_file(path, ec) && readFile(path, raw);
    if (!digest.empty() && (!present || contentDigest(raw) != digest)) {
        conflict = true;
        err = std::string(present ? "Le modèle de la vue, " : "Le modèle de la vue n'est plus sur le disque : ") + kIhmDir + "/" + p.ihmView + "/" + kViewFile +
              (present ? ", a changé sur le disque depuis son ouverture : un autre programme l'a modifié." : ".");
        return false;
    }
    p.view = loadView(projectDir(project), p.ihmView, &model, p.text);
    const std::string text = viewText(p.view);
    if (!writeFile(path, text, &err)) return false;
    digest = contentDigest(text);
    std::string ignored;   // ce qui empêche d'écrire ui.h, l'analyse le dit
    refreshUiHeader(p, ignored);
    return true;
}

bool Workspace::viewPage(const std::string& project, bool& created, std::string& err)
{
    created = false;
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    if (p.text) {
        err = "Un projet textuel dessine son IHM : une page écrite à la main n'aurait pas d'éléments à donner à son code.";
        return false;
    }
    const fs::path page = p.view.dir / "index.html";
    std::error_code ec;
    if (fs::exists(page, ec)) return true;
    std::string html;
    if (!starterPage(html, err) || !writeFile(page, html, &err)) return false;
    created = true;
    return true;
}

bool Workspace::readViewFile(const std::string& project, const std::string& name, std::string& data, std::string& err) const
{
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    std::error_code ec;
    // Les images seulement : c'est ce que l'éditeur montre d'un dossier dont il ne connaît pas le contenu.
    if (!isViewFilePath(name) || !isImageName(name) || !fs::is_regular_file(p.view.dir / toPath(name), ec) || !readFile(p.view.dir / toPath(name), data)) {
        err = "La vue n'a pas d'image « " + name + " ».";
        return false;
    }
    return true;
}

bool Workspace::addViewFile(const std::string& project, std::string& name, const std::string& data, std::string& err)
{
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    if (!isViewFilePath(name) || !isImageName(name)) {
        err = "« " + name + " » ne convient pas : une image (png, jpg, gif, svg, webp, bmp, ico), au nom fait de lettres sans accent, de chiffres, de « - », « _ » et « . ».";
        return false;
    }
    if (data.empty() || data.size() > kViewBytes) {
        err = data.empty() ? "« " + name + " » est vide." : "« " + name + " » est trop lourd pour une vue, que le programme emporte.";
        return false;
    }
    // Le même fichier, déjà là : rien à faire. Un autre sous ce nom : celui-ci en prend un libre.
    const std::size_t dot = name.rfind('.');
    const std::string stem = name.substr(0, dot);
    const std::string ext = name.substr(dot);
    std::error_code ec;
    for (int k = 1; k < 1000; ++k) {
        const std::string candidate = k == 1 ? name : stem + "-" + std::to_string(k) + ext;
        const fs::path target = p.view.dir / toPath(candidate);
        std::string present;
        if (fs::exists(target, ec)) {
            if (!readFile(target, present) || present != data) continue;
            name = candidate;
            return true;
        }
        fs::create_directories(target.parent_path(), ec);
        if (!writeFile(target, data, &err)) return false;
        name = candidate;
        return true;
    }
    err = "Trop de fichiers portent déjà ce nom dans le dossier de la vue.";
    return false;
}

bool Workspace::readViewText(const std::string& project, const std::string& name, std::string& text, std::string& digest, bool& present, std::string& err) const
{
    text.clear();
    digest.clear();
    present = false;
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    if (!isViewTextPath(name)) {
        err = "« " + name + " » n'est pas un texte de la vue que l'éditeur ouvre : une feuille de style, un script, une page, au nom fait de lettres sans accent, de chiffres, "
              "de « - », « _ » et « . ».";
        return false;
    }
    const fs::path path = p.view.dir / toPath(name);
    std::error_code ec;
    if (!fs::exists(path, ec)) return true;   // pas encore écrit : il se lit vide
    std::string raw;
    if (!fs::is_regular_file(path, ec) || !readFile(path, raw)) {
        err = "Lecture impossible : " + nativePath(path);
        return false;
    }
    if (raw.size() > kMaxCodeFile) {
        err = "« " + name + " » dépasse 2 Mo : l'éditeur ne l'ouvre pas. Le programme l'emporte comme les autres fichiers de la vue.";
        return false;
    }
    digest = contentDigest(raw);
    if (startsWith(raw, "\xEF\xBB\xBF")) raw.erase(0, 3);
    if (!isUtf8Text(raw)) {
        err = "« " + name + " » n'est pas un texte en UTF-8 : l'éditeur abîmerait ses accents. Convertissez-le d'abord (dans VS Code : « Save with Encoding », UTF-8).";
        return false;
    }
    for (std::size_t i = 0; i < raw.size(); ++i)
        if (raw[i] != '\r' || i + 1 >= raw.size() || raw[i + 1] != '\n') text += raw[i];
    present = true;
    return true;
}

bool Workspace::saveViewText(const std::string& project, const std::string& name, const std::string& text, std::string& digest, bool force, bool& conflict,
                             std::string& err)
{
    conflict = false;
    Project p;
    if (!viewOf(*this, project, p, err)) return false;
    if (!isViewTextPath(name)) {
        err = "« " + name + " » n'est pas un texte de la vue que l'éditeur enregistre : une feuille de style, un script, une page.";
        return false;
    }
    if (text.size() > kMaxCodeFile || !isUtf8Text(text)) {
        err = text.size() > kMaxCodeFile ? "Ce texte dépasse 2 Mo." : "Ce texte n'est pas en UTF-8.";
        return false;
    }
    const fs::path path = p.view.dir / toPath(name);
    const std::string shown = std::string(kIhmDir) + "/" + p.ihmView + "/" + name;
    std::string raw;
    std::error_code ec;
    const bool present = fs::is_regular_file(path, ec);
    if (present && !readFile(path, raw)) {
        err = "Lecture impossible : " + nativePath(path);
        return false;
    }
    if (!present && fs::exists(path, ec)) {
        err = shown + " n'est pas un fichier.";
        return false;
    }
    // L'empreinte d'un fichier qui n'existait pas à la lecture est vide : un fichier apparu depuis est un conflit aussi.
    if (!force && (present ? contentDigest(raw) != digest : !digest.empty())) {
        conflict = true;
        err = present ? (digest.empty() ? shown + " a été créé sur le disque depuis son ouverture : un autre programme l'a écrit."
                                        : shown + " a changé sur le disque depuis son ouverture : un autre programme l'a modifié.")
                      : shown + " n'est plus sur le disque : un autre programme l'a supprimé ou renommé.";
        return false;
    }
    // Il garde ses fins de ligne et sa marque d'ordre : seul ce qui a été tapé change.
    const bool crlf = raw.find("\r\n") != std::string::npos;
    std::string out = startsWith(raw, "\xEF\xBB\xBF") ? "\xEF\xBB\xBF" : "";
    for (const char c : text) {
        if (c == '\n' && crlf) out += '\r';
        out += c;
    }
    fs::create_directories(path.parent_path(), ec);
    if (!writeFile(path, out, &err)) return false;
    digest = contentDigest(out);
    return true;
}

namespace {

// Un VI est renommé : l'élément d'une IHM qui en fait un de ses VI de rappel nomme désormais le nouveau. Vrai s'il en change.
bool followCallbacks(Json& element, const std::string& from, const std::string& to)
{
    bool changed = false;
    for (const std::string& key : callbackKeys()) {
        if (element[key].asString() != from) continue;
        element.set(key, Json(to));
        changed = true;
    }
    return changed;
}

// La liste « exports » de project.json, où « from » devient « to » (vide : il en sort). Rend vrai si elle a changé.
bool changeExports(Json& manifest, const std::string& from, const std::string& to)
{
    Json list = Json::array();
    bool changed = false;
    for (const Json& e : manifest["exports"].items()) {
        if (e.asString() != from) {
            list.push(e);
            continue;
        }
        changed = true;
        if (!to.empty()) list.push(Json(to));
    }
    if (!changed) return false;
    if (list.size() > 0) manifest.set("exports", list);
    else manifest.remove("exports");
    return true;
}

}  // namespace

bool Workspace::setExported(const std::string& project, const std::string& vi, bool exported, std::string& err)
{
    if (!checkProject(project, err) || !checkName(vi, "VI", err)) return false;
    std::error_code ec;
    if (exported && !fs::is_regular_file(viPath(project, vi), ec)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    Json manifest;
    if (!parseJsonFile(projectDir(project) / kProjectFile, manifest, err)) return false;
    if (!exported) return !changeExports(manifest, vi, std::string()) || writeManifest(project, manifest, err);
    Json list = Json::array();
    for (const Json& e : manifest["exports"].items()) {
        if (e.asString() == vi) return true;
        list.push(e);
    }
    list.push(Json(vi));
    manifest.set("exports", list);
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
    // Les types nommés du projet (0.38) : une globale peut être un cluster, s'il existe.
    Project known;
    if (!load(project, known, err)) return false;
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
        if (!isConcrete(parseType(type)) || !known.missingType(type).empty()) {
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
        if (!base.empty() && isIntegerBase(parseType(type).base)) g.base = base;   // l'affichage d'un entier
        list.push_back(std::move(g));
    }

    // Une globale encore utilisée ne se retire pas : ses accès ne désigneraient plus rien.
    const Project& current = known;
    for (const Variable& g : current.globals) {
        if (ids.count(g.id)) continue;
        for (const auto& kv : current.vis) {
            const Vi& vi = kv.second;
            bool used = false;
            forEachNode(vi.diagram, [&](const Node& n) {
                used = used || (n.type == kNodeVar && n.props["var"].asString() == g.id && !vi.findVariable(g.id));
                // Un registre à décalage qui travaille sur elle (0.20) l'utilise aussi.
                for (const Tunnel& t : n.tunnels) used = used || (t.var == g.id && !vi.findVariable(g.id));
                // Une structure d'événements qui l'écoute (format 46), de même.
                for (const std::string& heard : eventVars(n)) used = used || (heard == g.id && !vi.findVariable(g.id));
                for (const std::string& heard : gestureVars(n)) used = used || (heard == g.id && !vi.findVariable(g.id));
                // Un nœud « Propriétés » ou « Méthode » de l'IHM qui la vise (formats 47 et 52) aussi : il ne viserait plus rien.
                used = used || ((n.type == kNodeIhmProp || n.type == kNodeIhmCall) && n.props[kIhmPropGlobal].asString() == g.id);
            });
            if (used) {
                err = "La variable globale « " + g.name + " » est encore utilisée par le VI « " + vi.name + " ».";
                return false;
            }
            // Posée sur une face-avant (format 45), elle y a son élément : on le retire d'abord, de là.
            if (vi.globalItem(g.id) && !vi.findVariable(g.id)) {
                err = "La variable globale « " + g.name + " » est encore posée sur la face-avant du VI « " + vi.name + " » : retirez-en d'abord son élément.";
                return false;
            }
        }
        // De même pour la vue web du projet, qui la lie.
        if (viewNames(current, g)) {
            err = "La variable globale « " + g.name + " » est encore liée par l'IHM « " + current.view.name + " » : retirez-en d'abord ses éléments.";
            return false;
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

bool Workspace::setTypes(const std::string& project, const Json& typesIn, std::string& err, Json* report)
{
    if (!checkProject(project, err)) return false;
    if (!typesIn.isArray()) {
        err = "Liste de types attendue.";
        return false;
    }
    // Les types des bibliothèques (0.49) viennent de leurs en-têtes : ils ne s'écrivent pas dans types.json, et ce
    // qu'on envoie d'eux est ignoré.
    Json types = Json::array();
    for (const Json& tj : typesIn.items())
        if (!(tj.isObject() && (tj.has("library") || startsWith(tj["id"].asString(), "dll:")))) types.push(tj);
    Project current;
    if (!load(project, current, err)) return false;
    std::vector<TypeDef> libraryTypes;
    for (auto it = current.types.begin(); it != current.types.end();) {
        if (it->library.empty()) {
            ++it;
            continue;
        }
        libraryTypes.push_back(*it);
        it = current.types.erase(it);
    }

    std::vector<std::string> warnings;
    std::vector<TypeDef> list;
    std::set<std::string> ids;
    for (const Json& tj : types.items()) {
        const std::string id = tj["id"].asString();
        if (!tj.isObject() || id.empty() || !ids.insert(id).second) {
            err = "Type sans identifiant, ou identifiant en double.";
            return false;
        }
        if (tj.has("kind") && tj["kind"].asString() != "cluster" && tj["kind"].asString() != "enum" && tj["kind"].asString() != "class") {
            err = "Cette version connaît trois sortes de types : le cluster, l'énumération et la classe.";
            return false;
        }
        // Un type garde sa sorte : ce qui le désigne en dépend.
        for (const TypeDef& old : current.types) {
            if (old.id == id && old.kind != tj["kind"].asString("cluster")) {
                err = "Le type « " + old.name + " » ne change pas de sorte : créez-en un autre.";
                return false;
            }
        }
    }
    list = readTypes(types, "types", warnings);
    if (!warnings.empty()) {
        err = "Un champ ou une valeur n'a pas d'identifiant, ou deux d'un même type ont le même.";
        return false;
    }

    // Les noms : permis, tous différents, et qui ne donnent pas deux fois le même nom C++.
    std::map<std::string, std::string> idents;
    for (const TypeDef& t : list) {
        if (t.name.empty()) {
            err = "Un type doit avoir un nom.";
            return false;
        }
        if (!isTypeName(t.name)) {
            err = "« " + t.name + " » ne convient pas : " + kTypeNameRule + ".";
            return false;
        }
        // Une classe (0.41) donne son nom au dossier de ses membres.
        std::string why;
        if (t.isClass() && !isValidName(t.name, &why)) {
            err = "« " + t.name + " » ne convient pas comme nom de classe, qui est aussi celui d'un dossier : " + why + ".";
            return false;
        }
        for (const TypeDef& other : list) {
            if (&other == &t) break;
            if (other.name == t.name) {
                err = "Un type nommé « " + t.name + " » existe déjà dans ce projet.";
                return false;
            }
        }
        for (const TypeDef& other : libraryTypes) {
            if (other.name == t.name) {
                err = "« " + t.name + " » est le nom d'un type de la bibliothèque « " + other.library + " » : choisissez-en un autre.";
                return false;
            }
        }
        const auto clash = idents.insert({typeIdent(t.name), t.name});
        if (!clash.second) {
            err = "Les types « " + clash.first->second + " » et « " + t.name + " » porteraient le même nom dans le code C++ (" +
                  clash.first->first + ") : donnez-leur des noms plus différents.";
            return false;
        }
    }

    // Un type qui change de nom : son identifiant reste, son nom n'est plus celui du fichier. Les champs des
    // autres types le suivent ici ; les VI et les globales, plus bas, une fois la liste reconnue bonne.
    std::vector<std::pair<std::string, std::string>> renames;
    for (const TypeDef& old : current.types)
        for (const TypeDef& t : list)
            if (t.id == old.id && t.name != old.name) renames.push_back({old.name, t.name});
    for (const auto& r : renames) {
        for (const auto& other : renames) {
            if (r.second == other.first) {
                err = "« " + r.second + " » est le nom d'un type que vous renommez aussi : faites-le en deux temps.";
                return false;
            }
        }
        for (TypeDef& t : list) {
            for (TypeField& f : t.fields) f.type = renamedTypeText(f.type, r.first, r.second);
            // La classe de base et les interfaces d'une classe (0.44) suivent leur nom.
            if (t.base == r.first) t.base = r.second;
            for (std::string& i : t.interfaces)
                if (i == r.first) i = r.second;
        }
    }

    // Les champs : un nom chacun, différent de ceux des autres champs du type ; un type de valeur. Un champ peut être d'un
    // type d'une bibliothèque (0.49).
    Project next;
    next.types = list;
    for (const TypeDef& t : libraryTypes) next.types.push_back(t);
    for (const TypeDef& t : list) {
        if (t.isEnum()) {
            // Une énumération (0.39) : des valeurs nommées, chacune avec son entier, qui n'est celui d'aucune autre.
            if (t.values.empty()) {
                err = "L'énumération « " + t.name + " » n'a aucune valeur : il lui en faut au moins une.";
                return false;
            }
            std::set<std::string> names;
            std::map<std::string, std::string> written;
            std::map<long long, std::string> numbers;
            for (const TypeValue& v : t.values) {
                if (v.name.empty()) {
                    err = "Une valeur de l'énumération « " + t.name + " » n'a pas de nom.";
                    return false;
                }
                if (!names.insert(v.name).second) {
                    err = "Deux valeurs de l'énumération « " + t.name + " » portent le nom « " + v.name + " ».";
                    return false;
                }
                if (!v.valid || v.value < -2147483648LL || v.value > 2147483647LL) {
                    err = "« " + v.name + " » (énumération « " + t.name + " ») doit valoir un entier de 32 bits.";
                    return false;
                }
                const auto number = numbers.insert({v.value, v.name});
                if (!number.second) {
                    err = "« " + number.first->second + " » et « " + v.name + " » (énumération « " + t.name + " ») valent tous deux " +
                          std::to_string(v.value) + " : chaque valeur a son entier.";
                    return false;
                }
                const auto ident = written.insert({cppIdent(v.name, "valeur"), v.name});
                if (!ident.second) {
                    err = "« " + ident.first->second + " » et « " + v.name + " » (énumération « " + t.name +
                          " ») porteraient le même nom dans le code C++ (" + ident.first->first + ") : donnez-leur des noms plus différents.";
                    return false;
                }
            }
            continue;
        }
        if (t.fields.empty() && !t.isClass()) {
            err = "Le type « " + t.name + " » n'a aucun champ : un cluster en a au moins un.";
            return false;
        }
        // Les attributs d'une classe (0.41) sont ses champs : des valeurs, ou des objets d'une classe du projet.
        const char* field = t.isClass() ? "attribut" : "champ";
        std::set<std::string> names;
        for (const TypeField& f : t.fields) {
            if (f.name.empty()) {
                err = std::string(t.isClass() ? "Un attribut de la classe « " : "Un champ du type « ") + t.name + " » n'a pas de nom.";
                return false;
            }
            if (!names.insert(f.name).second) {
                err = std::string("Deux ") + field + "s " + (t.isClass() ? "de la classe « " : "du type « ") + t.name + " » portent le nom « " +
                      f.name + " ».";
                return false;
            }
            const Type type = parseType(f.type);
            if (!isConcrete(type) || !next.missingType(f.type).empty()) {
                err = std::string("Le type du ") + field + " « " + f.name + " » (« " + t.name + " ») n'est pas valide.";
                return false;
            }
            const TypeDef* named = next.findType(namedTypeOf(type));
            if (named && named->isClass()) {
                if (!t.isClass() || type.rank > 0 || type.base != Base::Cluster) {
                    err = std::string("Le ") + field + " « " + f.name + " » (« " + t.name + " ») : " +
                          (t.isClass() ? "un tableau d'objets n'est pas encore permis." : "un objet ne se range pas dans un cluster, dont les champs sont des valeurs.");
                    return false;
                }
                continue;
            }
            if (!isValueBase(type.base)) {
                err = std::string("Le ") + field + " « " + f.name + " » (« " + t.name + " ») : " + referenceName(type.base) +
                      (t.isClass() ? (referenceFeminine(type.base) ? " n'est pas encore permise" : " n'est pas encore permis") +
                                         std::string(" comme attribut, qui est une valeur ou un objet.")
                                   : std::string(" ne se range pas dans un cluster, dont les champs sont des valeurs."));
                return false;
            }
        }
    }
    // Pas de type qui se contienne lui-même, directement ou par un autre.
    for (const TypeDef& t : list) {
        std::set<std::string> seen;
        std::vector<std::string> todo{t.name};
        while (!todo.empty()) {
            const std::string name = todo.back();
            todo.pop_back();
            const TypeDef* def = next.findType(name);
            if (!def) continue;
            for (const TypeField& f : def->fields) {
                const std::string inner = namedTypeOf(parseType(f.type));
                if (inner.empty()) continue;
                // Un objet (0.41) n'est qu'une référence : une classe peut en désigner une autre, et elle-même.
                if (const TypeDef* innerDef = next.findType(inner); innerDef && innerDef->isClass()) continue;
                if (inner == t.name) {
                    err = "Le type « " + t.name + " » se contiendrait lui-même, par le champ « " + f.name + " »" +
                          (name == t.name ? "" : " du type « " + name + " »") + ".";
                    return false;
                }
                if (seen.insert(inner).second) todo.push_back(inner);
            }
        }
    }

    // Un type encore employé ne se retire pas : ce qui le désigne ne désignerait plus rien.
    for (const TypeDef& old : current.types) {
        if (ids.count(old.id)) continue;
        for (const Variable& g : current.globals) {
            if (namedTypeOf(parseType(g.type)) == old.name) {
                err = "Le type « " + old.name + " » est encore employé par la variable globale « " + g.name + " ».";
                return false;
            }
        }
        for (const auto& kv : current.vis) {
            if (kv.second.cls == old.name) continue;   // ses propres membres partent avec elle
            Vi probe = kv.second;
            if (renameTypeInVi(probe, old.name, old.name + " ")) {
                err = "Le type « " + old.name + " » est encore employé par " + viWords(kv.second) + ".";
                return false;
            }
        }
    }

    // Les accesseurs d'un attribut qui change de nom ou de type (0.43) le suivent : renommés comme lui (« get_gain »
    // devient « get_pente »), la broche qui porte sa valeur renommée et retypée. Rien quand un type change de nom dans le
    // même envoi (les VI le suivent plus bas), ni pour une classe renommée en même temps : l'éditeur fait une chose à la
    // fois. Un accesseur dont le nom ne finit pas par celui de l'attribut ne peut pas suivre : il est laissé, et dit.
    struct AccessorFix {
        std::string key;       // le membre
        std::string newKey;    // son nom après, le même s'il ne change pas
        bool setter = false;
        std::string oldName;   // le nom de l'attribut, avant et après ; vides s'il ne change pas
        std::string newName;
        std::string oldType;   // son type, de même
        std::string newType;
    };
    std::vector<AccessorFix> fixes;
    std::vector<std::string> stuck;   // les accesseurs qui ne peuvent pas suivre le nom de leur attribut
    if (renames.empty()) {
        for (const TypeDef& t : list) {
            const TypeDef* old = t.isClass() ? current.findType(t.name) : nullptr;
            if (!old || old->id != t.id) continue;
            for (const TypeField& f : t.fields) {
                const TypeField* was = old->field(f.id);
                if (!was || (was->name == f.name && was->type == f.type)) continue;
                const FieldAccessors a = findFieldAccessors(current, t.name, was->name, was->type == "bool", was->type);
                for (const bool setter : {false, true}) {
                    const std::string& member = setter ? a.setter : a.getter;
                    if (member.empty()) continue;
                    AccessorFix fix;
                    fix.key = memberKey(t.name, member);
                    fix.newKey = fix.key;
                    fix.setter = setter;
                    if (was->name != f.name) {
                        const std::string renamed = renamedAccessor(member, was->name, f.name);
                        if (renamed.empty()) {
                            stuck.push_back(member);
                            continue;
                        }
                        fix.newKey = memberKey(t.name, renamed);
                        fix.oldName = was->name;
                        fix.newName = f.name;
                    }
                    if (was->type != f.type) {
                        fix.oldType = was->type;
                        fix.newType = f.type;
                    }
                    fixes.push_back(fix);
                }
            }
        }
        // Un nom permis, et libre : aucun autre membre de la classe ne le porte, ni ne le prend dans ce même envoi.
        for (const AccessorFix& fix : fixes) {
            if (fix.newKey == fix.key) continue;
            std::string cls, member, oldCls, oldMember, why;
            splitMemberKey(fix.newKey, cls, member);
            splitMemberKey(fix.key, oldCls, oldMember);
            const std::string what = std::string(fix.setter ? "Le setter « " : "Le getter « ") + oldMember + " »";
            if (!isViKey(fix.newKey, &why)) {
                err = what + " prendrait le nom « " + member + " », qui ne convient pas : " + why + ".";
                return false;
            }
            for (const auto& kv : current.vis) {
                if (kv.first == fix.key || kv.second.cls != cls || !sameNameIgnoringCase(kv.second.member, member)) continue;
                err = what + " ne peut pas prendre le nom « " + member + " » : la classe « " + cls + " » a déjà un membre « " + kv.second.member +
                      " ». Renommez-le d'abord.";
                return false;
            }
            for (const AccessorFix& other : fixes) {
                if (&other == &fix || !sameNameIgnoringCase(other.newKey, fix.newKey)) continue;
                err = what + " et un autre accesseur prendraient le même nom, « " + member + " ».";
                return false;
            }
        }
    }

    // Le fichier dédié ; il disparaît avec le dernier type.
    const fs::path file = projectDir(project) / kTypesFile;
    if (list.empty()) {
        std::error_code ec;
        fs::remove(file, ec);
    } else if (!writeFile(file, typesText(list), &err)) {
        return false;
    }

    // Les dossiers des classes (0.41) : celui d'une classe retirée va dans la corbeille, celui d'une classe renommée
    // prend son nouveau nom.
    std::error_code ec;
    for (const TypeDef& old : current.types) {
        if (!old.isClass() || ids.count(old.id)) continue;
        const fs::path folder = projectDir(project) / kClassesDir / toPath(old.name);
        if (fs::is_directory(folder, ec) && !moveToTrash(folder, project + " - classe " + old.name, "", err)) return false;
    }
    for (const auto& r : renames) {
        const TypeDef* old = current.findType(r.first);
        if (!old || !old->isClass()) continue;
        const fs::path from = projectDir(project) / kClassesDir / toPath(r.first);
        const fs::path to = projectDir(project) / kClassesDir / toPath(r.second);
        if (!fs::is_directory(from, ec)) continue;
        if (sameNameIgnoringCase(r.first, r.second)) {
            // Un changement de casse seul : en deux temps, le système pouvant tenir les deux noms pour un seul.
            const fs::path step = projectDir(project) / kClassesDir / toPath(r.second + " (renommage)");
            moveFile(from, step, ec);
            if (!ec) moveFile(step, to, ec);
        } else {
            moveFile(from, to, ec);
        }
        if (ec) {
            err = "Impossible de renommer le dossier de la classe « " + r.first + " » : un de ses fichiers est peut-être ouvert dans un autre programme.";
            return false;
        }
        renameDebugMarks(projectDir(project), memberKey(r.first, ""), memberKey(r.second, ""));
    }

    // Les accesseurs suivent leur attribut (0.43) : le membre renommé comme par renameVi, les nœuds « Méthode » qui
    // l'appellent avec lui ; puis la broche qui porte la valeur de l'attribut, si elle portait son nom ou son type.
    Json renamedVis = Json::object();
    Json changedVis = Json::array();
    for (const AccessorFix& fix : fixes) {
        if (fix.newKey != fix.key) {
            if (!renameVi(project, fix.key, fix.newKey, err)) return false;
            renamedVis.set(fix.key, fix.newKey);
        }
        Vi vi;
        if (!readViFile(viPath(project, fix.newKey), vi, err)) return false;
        bool changed = false;
        for (Variable& v : vi.variables) {
            const bool pin = fix.setter ? v.scope == "in" || v.scope == kScopeInOut : v.scope == "out" || v.scope == kScopeInOut;
            if (!pin) continue;
            if (!fix.newName.empty() && v.name == fix.oldName) {
                v.name = fix.newName;
                changed = true;
            }
            if (!fix.newType.empty() && v.type == fix.oldType) {
                v.type = fix.newType;
                v.def = Json();   // la valeur initiale d'avant n'est peut-être pas une valeur du nouveau type
                changed = true;
            }
        }
        if (changed) {
            if (!writeFile(viPath(project, fix.newKey), vi.toText(), &err)) return false;
            changedVis.push(fix.newKey);
        }
    }
    if (report) {
        Json keptJson = Json::array();
        for (const std::string& k : stuck) keptJson.push(k);
        report->set("renamed", renamedVis);
        report->set("changed", changedVis);
        report->set("kept", keptJson);
    }
    if (renames.empty()) return true;

    // Les VI et les globales suivent les nouveaux noms ; un membre, sous le nouveau nom de sa classe.
    for (auto& kv : current.vis) {
        if (kv.second.isMember() && !current.findType(kv.second.cls)) continue;
        std::string key = kv.first;
        if (kv.second.isMember()) {
            const TypeDef* def = current.findType(kv.second.cls);
            bool kept = false;
            for (const TypeDef& t : list) {
                if (t.id != def->id) continue;
                key = memberKey(t.name, kv.second.member);
                kv.second.setKey(key);
                kept = true;
            }
            if (!kept) continue;   // sa classe est retirée
        }
        bool changed = false;
        for (const auto& r : renames) changed = renameTypeInVi(kv.second, r.first, r.second) || changed;
        if (changed && !writeFile(viPath(project, key), kv.second.toText(), &err)) return false;
    }
    bool globalsChanged = false;
    for (Variable& g : current.globals) {
        for (const auto& r : renames) {
            const std::string fresh = renamedTypeText(g.type, r.first, r.second);
            if (fresh == g.type) continue;
            g.type = fresh;
            globalsChanged = true;
        }
    }
    if (globalsChanged && !writeFile(projectDir(project) / kGlobalsFile, globalsText(current.globals), &err)) return false;
    return true;
}

bool Workspace::readVi(const std::string& project, const std::string& vi, std::string& text, std::string& err) const
{
    if (!checkProject(project, err) || !checkVi(vi, err)) return false;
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
    parsed.setKey(vi);
    text = parsed.toText();
    // L'éditeur est prévenu qu'il s'agit d'une conversion : il replace ce qui a changé de taille.
    if (parsed.converted && startsWith(text, "{\n")) text.insert(2, "  \"converted\": true,\n");
    return true;
}

// Un membre de classe (0.41) n'a de place que dans une classe du projet, qui n'a qu'un destructeur ; depuis la 0.45, autant
// de constructeurs qu'elle veut, aux entrées différentes. « self » : la clé du membre lui-même, qui peut déjà tenir ce rôle.
static bool checkMemberRole(const Project& p, const std::string& cls, const std::string& role, const std::string& self, std::string& err)
{
    const TypeDef* def = p.findType(cls);
    if (!def || !def->isClass()) {
        err = "Le projet n'a pas de classe « " + cls + " ».";
        return false;
    }
    if (role != kRoleDestructor) return true;
    for (const auto& kv : p.vis) {
        if (kv.second.cls != cls || kv.second.role != role || kv.first == self) continue;
        err = "La classe « " + cls + " » a déjà un destructeur : « " + kv.second.member + " ». Elle n'en a qu'un.";
        return false;
    }
    return true;
}

// Le nom de fonction name, porté par une surcharge (0.45) dans le même espace que le VI self : les VI du projet, ou les
// méthodes de la classe cls. Le VI qui la porte ; vide si aucun.
static std::string overloadedNamed(const Project& p, const std::string& cls, const std::string& name, const std::string& self)
{
    for (const auto& kv : p.vis) {
        const Vi& vi = kv.second;
        if (kv.first == self || vi.cls != cls || (vi.isMember() && vi.role != kRoleMethod) || vi.overload.empty()) continue;
        if (sameNameIgnoringCase(vi.function(), name)) return kv.first;
    }
    return std::string();
}

static std::string overloadHint(const std::string& name)
{
    return "« " + name + " » est le nom d'une fonction surchargée : pour lui ajouter une surcharge, choisissez « Ajouter une surcharge » sur l'une "
           "des siennes.";
}

bool Workspace::saveVi(const std::string& project, const std::string& vi, const Json& data, std::string& err)
{
    if (!checkProject(project, err) || !checkVi(vi, err)) return false;
    Vi parsed;
    if (!Vi::fromJson(data, parsed, err)) {
        err = "VI invalide : " + err;
        return false;
    }
    parsed.setKey(vi);
    if (parsed.isMember()) {
        Project p;
        if (!load(project, p, err) || !checkMemberRole(p, parsed.cls, parsed.role, vi, err)) return false;
    }
    return writeFile(viPath(project, vi), parsed.toText(), &err);
}

bool Workspace::createVi(const std::string& project, const std::string& vi, std::string& err, const std::string& role)
{
    if (!checkProject(project, err) || !checkVi(vi, err)) return false;
    if (isText(project)) {
        err = "« " + project + " » est un projet textuel : il n'a pas de VI.";
        return false;
    }
    Vi fresh;
    fresh.setKey(vi);
    if (role != kRoleMethod && role != kRoleConstructor && role != kRoleDestructor) {
        err = "Rôle inconnu : « " + role + " ».";
        return false;
    }
    if (!fresh.isMember() && role != kRoleMethod) {
        err = "Seul un membre de classe est un constructeur ou un destructeur.";
        return false;
    }
    Project p;
    if (fresh.isMember()) {
        if (!load(project, p, err) || !checkMemberRole(p, fresh.cls, role, vi, err)) return false;
        fresh.role = role;
    }
    std::string ignored;
    if (role == kRoleMethod && (fresh.isMember() || load(project, p, ignored)) &&
        !overloadedNamed(p, fresh.cls, fresh.isMember() ? fresh.member : vi, vi).empty()) {
        err = overloadHint(fresh.isMember() ? fresh.member : vi);
        return false;
    }
    const fs::path path = viPath(project, vi);
    std::error_code ec;
    for (const auto& entry : fs::directory_iterator(path.parent_path(), ec)) {
        if (sameNameIgnoringCase(fromPath(entry.path().filename()), fromPath(path.filename()))) {
            err = fresh.isMember() ? "La classe « " + fresh.cls + " » a déjà un membre nommé « " + fresh.member + " »."
                                   : "Un VI nommé « " + vi + " » existe déjà dans ce projet.";
            return false;
        }
    }
    return writeFile(path, fresh.toText(), &err);
}

bool Workspace::createAccessor(const std::string& project, const std::string& cls, const std::string& fieldId, bool setter, std::string& name,
                               std::string& err)
{
    if (!checkProject(project, err)) return false;
    Project p;
    if (!load(project, p, err)) return false;
    const TypeDef* t = p.findType(cls);
    if (!t || !t->isClass()) {
        err = "Le projet n'a pas de classe « " + cls + " ».";
        return false;
    }
    const TypeField* f = t->field(fieldId);
    if (!f) {
        err = "La classe « " + cls + " » n'a pas cet attribut (« " + fieldId + " »).";
        return false;
    }
    if (f->isStatic || f->isConst) {   // 0.47
        err = "« " + f->name + " » est " + (f->isConst ? "une constante" : "un attribut") + " de la classe : « Propriétés » de la classe s'en sert, sans accesseur.";
        return false;
    }
    const char* word = setter ? "setter" : "getter";
    const FieldAccessors present = findFieldAccessors(p, cls, f->name, f->type == "bool", f->type);
    if (!(setter ? present.setter : present.getter).empty()) {
        err = "L'attribut « " + f->name + " » a déjà un " + word + " : « " + (setter ? present.setter : present.getter) + " ».";
        return false;
    }
    name = accessorName(f->name, setter);
    const std::string key = memberKey(cls, name);
    if (!createVi(project, key, err)) return false;   // un nom permis et libre, une méthode publique

    // Son diagramme : « Cet objet », un nœud « Propriétés » qui lit (écrit) l'attribut, et la variable qui en sort (y entre).
    const auto node = [](const std::string& id, const std::string& type, int x, int y, Json props) {
        Json n = Json::object();
        n.set("id", id);
        n.set("type", type);
        n.set("x", x);
        n.set("y", y);
        n.set("props", props);
        return n;
    };
    const auto wire = [](const std::string& id, const std::string& fromNode, const std::string& fromPin, const std::string& toNode, const std::string& toPin) {
        Json w = Json::object();
        Json from = Json::array();
        from.push(fromNode);
        from.push(fromPin);
        Json to = Json::array();
        to.push(toNode);
        to.push(toPin);
        w.set("id", id);
        w.set("from", from);
        w.set("to", to);
        return w;
    };
    Json self = Json::object();
    self.set("type", cls);
    Json items = Json::array();
    items.push(setter ? "=" + f->id : f->id);
    Json prop = Json::object();
    prop.set("type", cls);
    prop.set("items", items);
    Json access = Json::object();
    access.set("var", "v1");
    access.set("access", setter ? "read" : "write");
    Json nodes = Json::array();
    Json wires = Json::array();
    nodes.push(node("s1", kNodeSelf, 40, 50, self));
    if (setter) {
        nodes.push(node("i1", "var", 40, 130, access));
        nodes.push(node("p1", kNodeObjProp, 220, 60, prop));
        wires.push(wire("w1", "s1", "out", "p1", "o"));
        wires.push(wire("w2", "i1", "out", "p1", "=" + f->id));
    } else {
        nodes.push(node("p1", kNodeObjProp, 170, 50, prop));
        nodes.push(node("o1", "var", 400, 90, access));
        wires.push(wire("w1", "s1", "out", "p1", "o"));
        wires.push(wire("w2", "p1", f->id, "o1", "in"));
    }
    Json variable = Json::object();
    variable.set("id", "v1");
    variable.set("name", f->name);
    variable.set("type", f->type);
    variable.set("scope", setter ? "in" : "out");
    Json variables = Json::array();
    variables.push(variable);
    Json diagram = Json::object();
    diagram.set("nodes", nodes);
    diagram.set("wires", wires);
    Json data = Json::object();
    data.set("format", kViFormat);
    data.set("description",
             setter ? "Change « " + f->name + " ». Setter créé par la case « Setter » de la carte de la classe : vous pouvez y vérifier ou borner la valeur "
                      "reçue. Il reste le setter de « " + f->name + " » tant qu'il garde son nom, une seule entrée et aucune sortie."
                    : "Rend « " + f->name + " ». Getter créé par la case « Getter » de la carte de la classe : vous pouvez le compléter. Il reste le "
                      "getter de « " + f->name + " » tant qu'il garde son nom, aucune entrée et une seule sortie.");
    // Un getter est une méthode constante (0.47) : il lit l'attribut sans changer l'objet.
    if (!setter) data.set("const", true);
    data.set("variables", variables);
    data.set("diagram", diagram);
    return saveVi(project, key, data, err);
}

namespace {

// La chaîne d'une classe (0.44) : elle, puis ses ancêtres, de sa base à la racine ; sans boucle.
std::vector<const TypeDef*> classChain(const Project& p, const std::string& cls)
{
    std::vector<const TypeDef*> chain;
    std::set<std::string> seen;
    for (const TypeDef* t = p.findType(cls); t && t->isClass() && seen.insert(t->name).second; t = t->base.empty() ? nullptr : p.findType(t->base))
        chain.push_back(t);
    return chain;
}

// Les classes dont les objets trouvent la méthode « member » de « cls » par héritage (0.44) : cls elle-même, et celles qui
// en dérivent ou implémentent l'interface cls, sauf si elles, ou un ancêtre placé plus bas, ont la leur.
std::set<std::string> heirsOf(const Project& p, const std::string& cls, const std::string& member)
{
    std::set<std::string> out{cls};
    for (const TypeDef& t : p.types) {
        if (!t.isClass() || t.name == cls) continue;
        for (const TypeDef* at : classChain(p, t.name)) {
            if (at->name == cls || std::find(at->interfaces.begin(), at->interfaces.end(), cls) != at->interfaces.end()) {
                if (at->name == cls || !p.vis.count(memberKey(at->name, member))) out.insert(t.name);
                break;
            }
            if (p.vis.count(memberKey(at->name, member))) break;
        }
    }
    return out;
}

}  // namespace

bool Workspace::createOverride(const std::string& project, const std::string& cls, const std::string& method, std::string& err)
{
    if (!checkProject(project, err)) return false;
    Project p;
    if (!load(project, p, err)) return false;
    const TypeDef* t = p.findType(cls);
    if (!t || !t->isClass() || t->isInterface) {
        err = "Le projet n'a pas de classe « " + cls + " ».";
        return false;
    }
    if (p.vis.count(memberKey(cls, method))) {
        err = "La classe « " + cls + " » a déjà un membre « " + method + " ».";
        return false;
    }
    // La méthode héritée : celle de l'ancêtre le plus proche qui en a une, sinon celle d'une interface.
    std::vector<std::string> parents;
    const std::vector<const TypeDef*> chain = classChain(p, cls);
    for (std::size_t k = 1; k < chain.size(); ++k) parents.push_back(chain[k]->name);
    for (const TypeDef* at : chain)
        for (const std::string& i : at->interfaces) parents.push_back(i);
    const Vi* base = nullptr;
    for (const std::string& parent : parents) {
        const auto it = p.vis.find(memberKey(parent, method));
        if (it != p.vis.end() && it->second.role == kRoleMethod) {
            base = &it->second;
            break;
        }
    }
    if (!base) {
        err = "« " + cls + " » n'hérite d'aucune méthode « " + method + " » à redéfinir.";
        return false;
    }
    const TypeDef* owner = p.findType(base->cls);
    const bool code = !base->isPure && !(owner && owner->isInterface);
    const std::string key = memberKey(cls, method);
    if (!createVi(project, key, err)) return false;

    // Son diagramme : une lecture par entrée, une écriture par sortie, et entre elles « Méthode parente », câblé, quand la
    // méthode de la base a du code.
    const auto node = [](const std::string& id, const std::string& type, int x, int y, Json props) {
        Json n = Json::object();
        n.set("id", id);
        n.set("type", type);
        n.set("x", x);
        n.set("y", y);
        if (props.isObject()) n.set("props", props);
        return n;
    };
    const auto wire = [](int k, const std::string& fromNode, const std::string& fromPin, const std::string& toNode, const std::string& toPin) {
        Json w = Json::object();
        Json from = Json::array();
        from.push(fromNode);
        from.push(fromPin);
        Json to = Json::array();
        to.push(toNode);
        to.push(toPin);
        w.set("id", "w" + std::to_string(k));
        w.set("from", from);
        w.set("to", to);
        return w;
    };
    const auto access = [](const std::string& var, bool write) {
        Json a = Json::object();
        a.set("var", var);
        a.set("access", write ? "write" : "read");
        return a;
    };
    Json nodes = Json::array();
    Json wires = Json::array();
    Json variables = Json::array();
    int ins = 0, outs = 0, wiresMade = 0;
    if (code) nodes.push(node("p1", kNodeParent, 220, 60, Json()));
    for (const Variable& v : base->variables) {
        variables.push(v.toJson());
        const bool input = v.scope == "in" || v.scope == kScopeInOut;
        const bool output = v.scope == "out" || v.scope == kScopeInOut;
        if (input) {
            const std::string id = "r" + std::to_string(++ins);
            nodes.push(node(id, "var", 40, 50 + 50 * ins, access(v.id, false)));
            if (code) wires.push(wire(++wiresMade, id, "out", "p1", v.id));
        }
        if (output) {
            const std::string id = "o" + std::to_string(++outs);
            nodes.push(node(id, "var", 480, 50 + 50 * outs, access(v.id, true)));
            if (code) wires.push(wire(++wiresMade, "p1", v.id, id, "in"));
        }
    }
    Json diagram = Json::object();
    diagram.set("nodes", nodes);
    diagram.set("wires", wires);
    Json data = Json::object();
    data.set("format", kViFormat);
    data.set("description", code ? "Redéfinit « " + method + " » de « " + base->cls + " » : pour l'instant, elle exécute celle-ci par « Méthode parente ». "
                                   "Complétez-la, ou remplacez-la."
                                 : "Redéfinit « " + method + " », virtuelle pure dans « " + base->cls + " » : écrivez ce qu'elle fait pour « " + cls + " ».");
    if (base->isPrivate) data.set("access", "private");
    else if (base->isProtected) data.set("access", "protected");
    if (!base->overload.empty()) data.set("overload", base->overload);   // une surcharge (0.45) : la redéfinition l'est aussi
    if (!base->op.empty()) data.set("operator", base->op);               // un opérateur (0.46) aussi
    if (base->isConst) data.set("const", true);                          // une méthode constante (0.47) aussi
    data.set("variables", variables);
    data.set("diagram", diagram);
    return saveVi(project, key, data, err);
}

// Le nom d'un constructeur sans son rang (0.45) : « Constructeur (2) » donne « Constructeur ».
static std::string withoutRank(const std::string& name)
{
    const std::size_t open = name.rfind(" (");
    if (open == std::string::npos || name.size() < open + 4 || name.back() != ')') return name;
    for (std::size_t i = open + 2; i + 1 < name.size(); ++i)
        if (name[i] < '0' || name[i] > '9') return name;
    return name.substr(0, open);
}

bool Workspace::createOverload(const std::string& project, const std::string& vi, std::string& name, std::string& err)
{
    if (!checkProject(project, err) || !checkVi(vi, err)) return false;
    Project p;
    if (!load(project, p, err)) return false;
    const auto it = p.vis.find(vi);
    if (it == p.vis.end()) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    Vi copy = it->second;
    if (copy.role == kRoleDestructor) {
        err = "La classe « " + copy.cls + " » n'a qu'un destructeur : il ne se surcharge pas.";
        return false;
    }
    const bool ctor = copy.role == kRoleConstructor;
    // Un opérateur (0.46) : ses surcharges se nomment d'après lui, « Additionner (2) » ; son symbole les réunit.
    const std::string fn = ctor ? withoutRank(copy.member) : copy.isOperator() ? operatorMemberName(copy.op) : copy.function();
    // Son nom de fichier, libre parmi les VI du projet ; pour une méthode, parmi les membres de toutes les classes : une
    // méthode qui porterait le nom de fichier d'une méthode héritée la redéfinirait ; pour un constructeur, dans sa classe.
    const auto taken = [&](const std::string& stem) {
        for (const auto& kv : p.vis) {
            const Vi& o = kv.second;
            if (copy.isMember() != o.isMember() || (ctor && o.cls != copy.cls)) continue;
            if (sameNameIgnoringCase(copy.isMember() ? o.member : o.name, stem)) return true;
        }
        const fs::path path = viPath(project, copy.isMember() ? memberKey(copy.cls, stem) : stem);
        std::error_code ec;
        for (const auto& entry : fs::directory_iterator(path.parent_path(), ec))
            if (sameNameIgnoringCase(fromPath(entry.path().filename()), fromPath(path.filename()))) return true;
        return false;
    };
    std::string stem;
    for (int k = 2; k < 1000 && stem.empty(); ++k) {
        const std::string candidate = fn + " (" + std::to_string(k) + ")";
        if (isValidName(candidate) && !taken(candidate)) stem = candidate;
    }
    if (stem.empty()) {
        err = "Pas de nom de fichier libre pour une nouvelle surcharge de « " + fn + " » : raccourcissez son nom.";
        return false;
    }
    name = copy.isMember() ? memberKey(copy.cls, stem) : stem;
    copy.overload = ctor || copy.isOperator() ? std::string() : fn;
    copy.setKey(name);
    return writeFile(viPath(project, name), copy.toText(), &err);
}

bool Workspace::createOperator(const std::string& project, const std::string& cls, const std::string& op, std::string& name, std::string& err)
{
    if (!checkProject(project, err)) return false;
    if (!isOperatorSymbol(op)) {
        err = "Opérateur inconnu : « " + op + " » (+, -, *, /, == ou <).";
        return false;
    }
    Project p;
    if (!load(project, p, err)) return false;
    const TypeDef* t = p.findType(cls);
    if (!t || !t->isClass()) {
        err = "Le projet n'a pas de classe « " + cls + " ».";
        return false;
    }
    // Sa famille : la classe, ses ancêtres et leurs interfaces, et les classes qui en dérivent ou l'implémentent. Un membre
    // de même nom de fichier y redéfinirait l'opérateur, ou serait redéfini par lui : son nom est libre dans toute la famille.
    std::set<std::string> family;
    for (const TypeDef* at : classChain(p, cls)) {
        family.insert(at->name);
        family.insert(at->interfaces.begin(), at->interfaces.end());
    }
    for (const TypeDef& other : p.types) {
        if (!other.isClass()) continue;
        for (const TypeDef* at : classChain(p, other.name))
            if (at->name == cls || std::find(at->interfaces.begin(), at->interfaces.end(), cls) != at->interfaces.end()) family.insert(other.name);
    }
    const std::string word = operatorMemberName(op);
    const auto taken = [&](const std::string& stem) {
        for (const auto& kv : p.vis)
            if (kv.second.isMember() && family.count(kv.second.cls) && sameNameIgnoringCase(kv.second.member, stem)) return true;
        std::error_code ec;
        const fs::path path = viPath(project, memberKey(cls, stem));
        for (const auto& entry : fs::directory_iterator(path.parent_path(), ec))
            if (sameNameIgnoringCase(fromPath(entry.path().filename()), fromPath(path.filename()))) return true;
        return false;
    };
    std::string stem = taken(word) ? std::string() : word;
    for (int k = 2; k < 1000 && stem.empty(); ++k)
        if (!taken(word + " (" + std::to_string(k) + ")")) stem = word + " (" + std::to_string(k) + ")";
    if (stem.empty()) {
        err = "Pas de nom de fichier libre pour un nouvel opérateur " + op + " dans la classe « " + cls + " ».";
        return false;
    }
    name = memberKey(cls, stem);
    if (!createVi(project, name, err)) return false;

    // Son diagramme : « Cet objet », à gauche de l'opérateur, « autre », à sa droite, et l'écriture de son résultat. Une
    // interface n'en a pas : l'opérateur y est virtuel pur.
    const bool comparison = op == "==" || op == "<";
    const auto node = [](const std::string& id, const std::string& type, int x, int y, Json props) {
        Json n = Json::object();
        n.set("id", id);
        n.set("type", type);
        n.set("x", x);
        n.set("y", y);
        n.set("props", props);
        return n;
    };
    const auto access = [](const std::string& var, bool write) {
        Json a = Json::object();
        a.set("var", var);
        a.set("access", write ? "write" : "read");
        return a;
    };
    Json self = Json::object();
    self.set("type", cls);
    Json nodes = Json::array();
    if (!t->isInterface) {
        nodes.push(node("s1", kNodeSelf, 40, 50, self));
        nodes.push(node("r1", "var", 40, 130, access("v1", false)));
        nodes.push(node("o1", "var", 400, 90, access("v2", true)));
    }
    Json in = Json::object();
    in.set("id", "v1");
    in.set("name", "autre");
    in.set("type", cls);
    in.set("scope", "in");
    Json out = Json::object();
    out.set("id", "v2");
    out.set("name", "résultat");
    out.set("type", comparison ? "bool" : cls);
    out.set("scope", "out");
    if (comparison) out.set("default", false);
    Json variables = Json::array();
    variables.push(in);
    variables.push(out);
    Json diagram = Json::object();
    diagram.set("nodes", nodes);
    diagram.set("wires", Json::array());
    Json data = Json::object();
    data.set("format", kViFormat);
    data.set("description", std::string(comparison ? "Vrai si" : "Le résultat de") + " x " + op + " y, pour deux objets « " + cls +
                                " » : x est cet objet, y « autre ».");
    data.set("operator", op);
    if (t->isInterface) data.set("pure", true);
    data.set("variables", variables);
    data.set("diagram", diagram);
    return saveVi(project, name, data, err);
}

bool Workspace::duplicateVi(const std::string& project, const std::string& vi, const std::string& newName, std::string& err)
{
    if (!checkProject(project, err) || !checkVi(vi, err) || !checkVi(newName, err)) return false;
    std::error_code ec;
    std::string text;
    if (!fs::is_regular_file(viPath(project, vi), ec) || !readFile(viPath(project, vi), text)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    // Un membre (0.41) se duplique dans sa classe ; une classe n'a qu'un destructeur (depuis la 0.45, plusieurs constructeurs).
    std::string cls, member, newCls, newMember;
    const bool fromMember = splitMemberKey(vi, cls, member);
    const bool toMember = splitMemberKey(newName, newCls, newMember);
    if (fromMember != toMember || (fromMember && cls != newCls)) {
        err = fromMember ? "Un membre se duplique dans sa classe." : "Un VI se duplique en VI.";
        return false;
    }
    Vi copy;
    if (!readViFile(viPath(project, vi), copy, err)) return false;
    if (fromMember && copy.role == kRoleDestructor) {
        err = "La classe « " + cls + " » n'a qu'un destructeur : dupliquez plutôt une méthode.";
        return false;
    }
    // La copie d'une surcharge (0.45) est une fonction à elle, du nom de son fichier ; qui ne doit pas être celui d'une
    // fonction surchargée.
    Project p;
    std::string ignored;
    if (copy.role == kRoleMethod && load(project, p, ignored) && !overloadedNamed(p, newCls, toMember ? newMember : newName, newName).empty()) {
        err = overloadHint(toMember ? newMember : newName);
        return false;
    }
    if (!copy.overload.empty() || !copy.op.empty()) {
        copy.overload.clear();
        copy.op.clear();   // celle d'un opérateur (0.46), une méthode ordinaire
        copy.setKey(newName);
        text = copy.toText();
    }
    const fs::path path = viPath(project, newName);
    for (const auto& entry : fs::directory_iterator(path.parent_path(), ec)) {
        if (sameNameIgnoringCase(fromPath(entry.path().filename()), fromPath(path.filename()))) {
            err = toMember ? "La classe « " + cls + " » a déjà un membre nommé « " + newMember + " »."
                           : "Un VI nommé « " + newName + " » existe déjà dans ce projet.";
            return false;
        }
    }
    return writeFile(path, text, &err);
}

bool Workspace::deleteVi(const std::string& project, const std::string& vi, std::string& err)
{
    if (!checkProject(project, err) || !checkVi(vi, err)) return false;
    std::error_code ec;
    if (!fs::is_regular_file(viPath(project, vi), ec)) {
        err = "VI introuvable : « " + vi + " ».";
        return false;
    }
    // Un membre (0.41) : sa clé porte un deux-points, qu'un nom de fichier n'admet pas.
    std::string cls, member;
    const std::string label = splitMemberKey(vi, cls, member) ? project + " - " + cls + " - " + member : project + " - " + vi;
    if (!moveToTrash(viPath(project, vi), label, kViExt, err)) return false;
    Json manifest;
    std::string ignored;
    if (parseJsonFile(projectDir(project) / kProjectFile, manifest, ignored)) {
        bool changed = changeExports(manifest, vi, std::string());
        if (manifest["main"].asString() == vi) {
            manifest.set("main", "");
            changed = true;
        }
        if (changed) return writeManifest(project, manifest, err);
    }
    return true;
}

bool Workspace::renameVi(const std::string& project, const std::string& oldName, const std::string& newName, std::string& err,
                         std::vector<std::pair<std::string, std::string>>* moved)
{
    if (!checkProject(project, err) || !checkVi(oldName, err) || !checkVi(newName, err)) return false;
    if (oldName == newName) return true;
    std::error_code ec;
    if (!fs::is_regular_file(viPath(project, oldName), ec)) {
        err = "VI introuvable : « " + oldName + " ».";
        return false;
    }
    // Un membre (0.41) se renomme dans sa classe.
    std::string cls, member, newCls, newMember;
    const bool isMember = splitMemberKey(oldName, cls, member);
    if (isMember != splitMemberKey(newName, newCls, newMember) || (isMember && cls != newCls)) {
        err = isMember ? "Un membre se renomme dans sa classe." : "Un VI reste un VI.";
        return false;
    }
    const fs::path from = viPath(project, oldName);
    const fs::path to = viPath(project, newName);
    const bool caseOnly = sameNameIgnoringCase(oldName, newName);
    const auto taken = [&](const fs::path& target, const std::string& owner) {
        for (const auto& entry : fs::directory_iterator(target.parent_path(), ec)) {
            if (sameNameIgnoringCase(fromPath(entry.path().filename()), fromPath(target.filename()))) {
                err = isMember ? "La classe « " + owner + " » a déjà un membre nommé « " + newMember + " »."
                               : "Un VI nommé « " + newName + " » existe déjà dans ce projet.";
                return true;
            }
        }
        return false;
    };
    if (!caseOnly && taken(to, cls)) return false;

    // Une surcharge (0.45) : son nouveau nom ne peut être celui d'une autre fonction surchargée, sauf de la sienne.
    Project current;
    std::string ignore;
    if (loadProject(projectDir(project), current, ignore)) {
        const auto self = current.vis.find(oldName);
        const std::string own = self == current.vis.end() ? std::string() : self->second.function();
        const std::string wanted = isMember ? newMember : newName;
        if ((self == current.vis.end() || self->second.role == kRoleMethod) && !sameNameIgnoringCase(own, wanted) &&
            !overloadedNamed(current, cls, wanted, oldName).empty()) {
            err = overloadHint(wanted);
            return false;
        }
    }

    // Une méthode (0.44) : ses redéfinitions dans les classes qui en dérivent la suivent, et les nœuds qui l'appellent sur un
    // objet d'une classe qui en hérite. Tout se vérifie avant le premier fichier renommé.
    Project before;
    std::string loadErr;
    const bool known = loadProject(projectDir(project), before, loadErr);
    std::vector<std::string> overriders;   // les classes qui ont leur propre « member »
    std::map<std::string, std::set<std::string>> heirs;   // par classe qui a la méthode : celles qui la trouvent chez elle
    if (isMember && known) {
        const auto it = before.vis.find(oldName);
        if (it != before.vis.end() && it->second.role == kRoleMethod) {
            heirs[cls] = heirsOf(before, cls, member);
            for (const TypeDef& t : before.types) {
                if (!t.isClass() || t.name == cls || !before.vis.count(memberKey(t.name, member))) continue;
                bool derived = false;
                for (const TypeDef* at : classChain(before, t.name))
                    derived = derived || at->name == cls || std::find(at->interfaces.begin(), at->interfaces.end(), cls) != at->interfaces.end();
                if (!derived) continue;
                overriders.push_back(t.name);
                heirs[t.name] = heirsOf(before, t.name, member);
                if (!caseOnly && taken(viPath(project, memberKey(t.name, newMember)), t.name)) return false;
            }
        }
    }
    moveFile(from, to, ec);
    if (ec) {
        err = "Impossible de renommer le fichier du VI.";
        return false;
    }
    renameDebugMarks(projectDir(project), oldName, newName);   // ses points d'arrêt et ses sondes le suivent
    for (const std::string& owner : overriders) {
        moveFile(viPath(project, memberKey(owner, member)), viPath(project, memberKey(owner, newMember)), ec);
        if (ec) {
            err = "Impossible de renommer « " + member + " » de la classe « " + owner + " », qui redéfinit celle de « " + cls + " ».";
            return false;
        }
        renameDebugMarks(projectDir(project), memberKey(owner, member), memberKey(owner, newMember));
        if (moved) moved->push_back({memberKey(owner, member), memberKey(owner, newMember)});
    }

    // Les appels de sous-VI désignent le VI par son nom : on les met à jour dans tout le projet. Ceux d'une méthode
    // (0.41), par sa classe et son nom de membre ; depuis la 0.44, sur un objet de toute classe qui la trouve par héritage.
    Project p;
    if (loadProject(projectDir(project), p, loadErr)) {
        if (isMember && heirs.empty()) heirs[cls] = {cls};
        std::set<std::string> renamed{newName};
        if (moved)
            for (const auto& m : *moved) renamed.insert(m.second);
        for (const std::string& owner : overriders) renamed.insert(memberKey(owner, newMember));
        for (auto& kv : p.vis) {
            bool changed = false;
            // Renommée, une surcharge (0.45) devient une fonction à elle, du nom de son fichier ; ses redéfinitions la suivent.
            if (renamed.count(kv.first) && !kv.second.overload.empty()) {
                kv.second.overload.clear();
                changed = true;
            }
            forEachNode(kv.second.diagram, [&](Node& n) {
                if (!isMember && n.type == kNodeSubVi && n.props["vi"].asString() == oldName) {
                    n.props.set("vi", newName);
                    changed = true;
                }
                if (!isMember || n.type != kNodeInvoke || n.props["method"].asString() != member) return;
                for (const auto& hk : heirs)
                    if (hk.second.count(n.props["type"].asString())) {
                        n.props.set("method", newMember);
                        changed = true;
                        break;
                    }
            });
            // Un VI de rappel (formats 50 et 51) : l'élément de face-avant qui le nomme le suit.
            for (PanelItem& item : kv.second.panel) changed = followCallbacks(item.data, oldName, newName) || changed;
            if (changed && !writeFile(viPath(project, kv.first), kv.second.toText(), &err)) return false;
        }
        // Et l'élément de la vue web du projet (formats 7 et 9 des vues), de même.
        if (p.hasView() && p.view.problems.empty()) {
            bool changed = false;
            for (ViewItem& item : p.view.items) changed = followCallbacks(item.data, oldName, newName) || changed;
            if (changed && !writeFile(p.view.dir / kViewFile, viewText(p.view), &err)) return false;
        }
    }
    Json manifest;
    if (parseJsonFile(projectDir(project) / kProjectFile, manifest, loadErr)) {
        bool changed = changeExports(manifest, oldName, newName);
        if (manifest["main"].asString() == oldName) {
            manifest.set("main", newName);
            changed = true;
        }
        if (changed) return writeManifest(project, manifest, err);
    }
    return true;
}

Json Workspace::debugMarks(const std::string& project) const
{
    const Json known = loadDebugMarks(projectDir(project));
    Json marks = Json::object();
    for (const char* list : {"breaks", "probes"}) {
        Json kept = Json::array();
        std::error_code ec;
        for (const Json& mark : known[list].items())
            if (fs::is_regular_file(viPath(project, mark["vi"].asString()), ec)) kept.push(mark);
        marks.set(list, std::move(kept));
    }
    return marks;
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
    std::map<std::string, std::string> found;   // nom -> description de son VI principal, ou celle de project.json (un projet textuel)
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
                const Json manifest = Json::parse(text);
                const std::string main = manifest["main"].asString();
                description = manifest["description"].asString();
                if (description.empty() && isValidName(main) && loadResource(prefix + name + "/" + main + kViExt, text))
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

namespace {

// Une préférence de l'utilisateur : ce qu'elle admet (rien : un booléen) et ce qu'elle vaut tant que rien n'est retenu.
struct PrefKind {
    const char* key;
    std::vector<std::string> allowed;
    Json fallback;
};

const std::vector<PrefKind>& prefKinds()
{
    static const std::vector<PrefKind> kinds = {
        {"theme", {"light", "dark", "system"}, Json("light")},
        {"font", {"technique", "systeme"}, Json("technique")},
        {"grid", {}, Json(true)},
    };
    return kinds;
}

bool prefAdmits(const PrefKind& kind, const Json& v)
{
    if (kind.allowed.empty()) return v.isBool();
    return v.isString() && std::find(kind.allowed.begin(), kind.allowed.end(), v.asString()) != kind.allowed.end();
}

}  // namespace

Json userPrefs()
{
    const Json cfg = loadUserConfig();
    const Json& stored = cfg["prefs"];
    Json prefs = Json::object();
    // Le fichier s'écrit aussi à la main : une valeur qu'on ne connaît pas vaut celle d'office, et ne va pas dans la page.
    for (const PrefKind& kind : prefKinds()) {
        const bool kept = stored.isObject() && stored.has(kind.key) && prefAdmits(kind, stored[kind.key]);
        prefs.set(kind.key, kept ? stored[kind.key] : kind.fallback);
    }
    return prefs;
}

bool saveUserPrefs(const Json& values, std::string& err)
{
    Json prefs = userPrefs();
    for (const PrefKind& kind : prefKinds()) {
        if (!values.has(kind.key)) continue;
        if (!prefAdmits(kind, values[kind.key])) {
            err = std::string("préférence « ") + kind.key + (kind.allowed.empty() ? " » : un booléen est attendu" : " » : valeur inconnue");
            return false;
        }
        prefs.set(kind.key, values[kind.key]);
    }
    const fs::path file = userConfigFile();
    if (file.empty()) {
        err = "aucun dossier où retenir les préférences";
        return false;
    }
    Json cfg = loadUserConfig();
    cfg.set("prefs", prefs);
    return writeFile(file, cfg.dump(2), &err);   // crée le dossier s'il manque
}

std::string faceRunDir(const PreparedBuild& build)
{
    return "build/face/" + build.request.exeName;
}

namespace {

// L'icône que nomme le projet, telle que Windows la lit ; faux, et pourquoi, si elle manque ou n'en est pas une.
bool readIcon(const Project& project, std::string& data, std::string& err)
{
    const fs::path file = optionPath(project.dir, expandVariables(project.options.icon, {}));
    std::string why;
    if (!readFile(file, data)) err = "L'icône du projet est introuvable : " + nativePath(file);
    else if (!toIcon(data, why)) err = "L'icône du projet, « " + project.options.icon + " », " + why + ".";
    else return true;
    return false;
}

// Les ressources de Windows que le projet demande (son icône, sa version), parmi les fichiers générés. Elles s'écrivent sur
// tous les systèmes : le code généré ne dépend pas de celui où l'on compile.
bool addResources(const Project& project, GeneratedProject& generated, std::string& err)
{
    const ProjectOptions& options = project.options;
    if (generated.output == "lib" || !hasResources(options)) return true;
    std::string icon;
    if (!options.icon.empty()) {
        std::string data;
        if (!readIcon(project, data, err)) return false;
        icon = "icone.ico";
        generated.files.push_back({icon, data});
    }
    const bool dll = generated.output == "dll";
    generated.files.push_back({"ressources.rc", resourceScript(options, generated.exeName + (dll ? ".dll" : ".exe"), dll, icon)});
    return true;
}

// « *.dll » : une étoile vaut n'importe quelle suite de caractères, un point d'interrogation un seul ; à la casse près.
bool matches(const std::string& pattern, const std::string& name, std::size_t p = 0, std::size_t n = 0)
{
    for (; p < pattern.size(); ++p, ++n) {
        if (pattern[p] == '*') {
            for (std::size_t k = n; k <= name.size(); ++k)
                if (matches(pattern, name, p + 1, k)) return true;
            return false;
        }
        if (n >= name.size() || (pattern[p] != '?' && pattern[p] != name[n])) return false;
    }
    return n == name.size();
}

// Les fichiers qu'une option demande de copier à côté du programme : un fichier, un dossier et tout ce qu'il contient, ou un
// motif dans un dossier (« lib/*.dll »). Rend ce qui l'empêche, ou rien. outputs : les dossiers où la compilation écrit. Ils ne
// se copient pas dans eux-mêmes : le dossier du projet, qui les contient, y grossirait à chaque compilation. walk : faux pour
// savoir seulement si l'option va, sans parcourir un dossier.
std::string addCopies(const fs::path& named, const std::vector<fs::path>& outputs, bool walk, std::vector<std::pair<fs::path, std::string>>& copies)
{
    const fs::path path = named.has_filename() ? named : named.parent_path();   // « notices/ » : le dossier « notices »
    const std::string leaf = fromPath(path.filename()), wanted = "À copier à côté du programme, mais ";
    const auto written = [&outputs](const fs::path& folder) {
        std::error_code ignored;
        return std::any_of(outputs.begin(), outputs.end(), [&](const fs::path& output) { return fs::equivalent(folder, output, ignored); });
    };
    std::error_code ec;
    if (fs::is_regular_file(path, ec)) {
        copies.push_back({path, leaf});
    } else if (fs::is_directory(path, ec)) {
        if (leaf.empty()) return wanted + "c'est un disque entier : " + nativePath(path);
        if (written(path)) return wanted + "c'est là que la compilation écrit : " + nativePath(path);
        if (!walk) return std::string();
        for (fs::recursive_directory_iterator it(path, fs::directory_options::skip_permission_denied, ec), end; !ec && it != end; it.increment(ec)) {
            std::error_code entry;
            if (it->is_directory(entry) && written(it->path())) it.disable_recursion_pending();
            else if (it->is_regular_file(entry)) copies.push_back({it->path(), leaf + "/" + fromPath(it->path().lexically_relative(path))});
        }
    } else {
        std::vector<fs::path> found;
        if (leaf.find_first_of("*?") != std::string::npos)
            for (const auto& entry : fs::directory_iterator(path.parent_path(), ec))
                if (entry.is_regular_file(ec) && matches(toLowerAscii(leaf), toLowerAscii(fromPath(entry.path().filename())))) found.push_back(entry.path());
        if (found.empty()) return wanted + "introuvable : " + nativePath(path);
        std::sort(found.begin(), found.end());
        for (const fs::path& file : found) copies.push_back({file, fromPath(file.filename())});
    }
    return std::string();
}

// Ce que les options du projet ajoutent à sa compilation : ses drapeaux, ses dossiers et ses bibliothèques, vus du dossier de
// compilation ; ce qu'il faut copier, ses étapes. whole : le programme du projet, et non un VI exécuté seul. walk : parcourir
// les dossiers à copier, ou voir seulement s'ils sont là.
void applyOptions(const Project& project, bool whole, bool walk, PreparedBuild& out)
{
    const ProjectOptions& options = project.options;
    BuildRequest& request = out.request;
    out.projectDir = project.dir;
    out.options = options;
    if (!whole) {
        // Un VI exécuté seul reste dans le dossier du projet, d'où se lit celui de son exécution (faceRunDir) ; la ligne de
        // commande du projet n'est pas la sienne.
        out.options.dir.clear();
        out.options.args.clear();
    }
    out.executable = builtExecutable(request);
    if (request.output != "exe" && !project.text) {
        // L'en-tête d'une bibliothèque, à côté d'elle : c'est lui que l'on donne avec elle. Il garde le nom du projet, comme les
        // fonctions qu'il déclare, quel que soit celui que les options donnent au fichier produit. Un projet textuel a les siens.
        out.header = out.executable.parent_path() / toPath(projectIdent(project) + ".h");
    }
    out.variables = {{"FILAIRE_PROJET", nativePath(project.dir)},
                     {"FILAIRE_SORTIE", nativePath(out.executable)},
                     {"FILAIRE_BIN", nativePath(out.executable.parent_path())},
                     {"FILAIRE_MODE", request.debug ? "debug" : "release"}};
    // Le texte d'une option, ses variables remplacées ; une variable qui n'existe pas se dit de cette option-là.
    OptionNote at;
    const auto note = [&](const std::string& text) { out.notes.push_back({at.key, at.index, text}); };
    const auto expand = [&](const std::string& text) {
        std::vector<std::string> unknown;
        const std::string value = expandVariables(text, out.variables, &unknown);
        for (const std::string& name : unknown) note("La variable d'environnement « " + name + " » n'existe pas.");
        return value;
    };
    std::error_code ec;

    request.cstandard = options.cstandard;
    request.options = options.forMode(request.debug);
    CompileOptions& own = request.options;
    // Une liste de ce mode : celle que le projet dit pour les deux, puis la sienne.
    const auto each = [&](const char* name, std::vector<std::string> CompileOptions::*list, const auto& change) {
        const std::size_t common = (options.both.*list).size();
        for (std::size_t k = 0; k < (own.*list).size(); ++k) {
            at.key = k < common ? "build." + std::string(name) : std::string(request.debug ? "build.debug." : "build.release.") + name;
            at.index = static_cast<int>(k < common ? k : k - common);
            std::string& entry = (own.*list)[k];
            entry = change(expand(entry));
        }
    };
    each("includes", &CompileOptions::includes, [&](const std::string& text) {
        if (!fs::is_directory(optionPath(project.dir, text), ec)) note("Le dossier d'en-têtes « " + text + " » n'existe pas.");
        request.includeDirs.push_back(buildPath(text));
        return buildPath(text);
    });
    each("libdirs", &CompileOptions::libdirs, [&](const std::string& text) {
        if (!fs::is_directory(optionPath(project.dir, text), ec)) note("Le dossier de bibliothèques « " + text + " » n'existe pas.");
        return buildPath(text);
    });
    each("libs", &CompileOptions::libs, [&](const std::string& text) {
        if (text.find_first_of("/\\") == std::string::npos) return text;   // un nom : l'éditeur de liens la cherche
        if (!fs::is_regular_file(optionPath(project.dir, text), ec)) note("La bibliothèque « " + text + " » n'existe pas.");
        return buildPath(text);
    });
    const auto same = [](const std::string& text) { return text; };
    each("flags", &CompileOptions::flags, same);
    each("cflags", &CompileOptions::cflags, same);
    each("cxxflags", &CompileOptions::cxxflags, same);
    each("ldflags", &CompileOptions::ldflags, same);
    std::vector<fs::path> outputs{request.buildDir, out.executable.parent_path()};
    if (!options.copy.empty()) outputs.push_back(optionPath(project.dir, expandVariables(options.copy, out.variables)));
    // Ce que le projet produit ne cède sa place à rien : une ancienne version, prise avec « lib/*.dll », partirait à la sienne.
    const auto product = [&out](const std::pair<fs::path, std::string>& copy) {
        const std::string top = copy.second.substr(0, copy.second.find('/'));
        const std::string made = fromPath(out.executable.filename());
        return (*exeSuffix() ? toLowerAscii(top) == toLowerAscii(made) : top == made) || (!out.header.empty() && top == fromPath(out.header.filename()));
    };
    std::vector<std::pair<fs::path, std::string>>& copies = out.generated.copies;
    at.key = "build.files";
    for (at.index = 0; at.index < static_cast<int>(options.files.size()); ++at.index) {
        const std::size_t known = copies.size();
        const std::string why = addCopies(optionPath(project.dir, expand(options.files[static_cast<std::size_t>(at.index)])), outputs, walk, copies);
        if (!why.empty()) note(why);
        const auto taken = std::find_if(copies.begin() + static_cast<std::ptrdiff_t>(known), copies.end(), product);
        if (taken == copies.end()) continue;
        note("Pas copié à côté du programme : « " + taken->second.substr(0, taken->second.find('/')) + " » est le nom de ce que le projet produit.");
        copies.erase(std::remove_if(copies.begin() + static_cast<std::ptrdiff_t>(known), copies.end(), product), copies.end());
    }
    at.index = -1;
    out.before = options.before;
    if (whole) {
        if (options.window) request.windowed = *options.window && !request.gui;
        if (options.window) request.gui = *options.window;
        if (request.output != "lib" && hasResources(options)) {
            request.resources = "gen/ressources.rc";
            if (!options.icon.empty()) request.resourceFiles = {"gen/icone.ico"};
        }
        at.key = "build.copy";
        if (!options.copy.empty()) out.copyTo = optionPath(project.dir, expand(options.copy));
        out.after = options.after;
    }
}

}  // namespace

bool describeBuild(const Project& project, const ProjectAnalysis& analysis, bool debug, PreparedBuild& out, std::string& err, const std::string& face, bool ihm)
{
    out = PreparedBuild();
    if (project.text ? !generateTextProject(project, out.generated, err) : !generateProject(project, analysis, out.generated, err, face, ihm, debug)) return false;
    if (face.empty() && !addResources(project, out.generated, err)) return false;
    if (!face.empty()) out.stamp = out.generated.exeName + ".json";
    else if (out.generated.output != "exe") out.stamp = "compilation_" + out.generated.output + ".json";   // chaque sortie a la sienne

    out.request.buildDir = project.dir / "build";
    out.request.exeName = out.generated.exeName;
    out.request.output = out.generated.output;
    out.request.debug = debug;
    // La norme du projet (0.28) ; le préprocesseur conforme de MSVC dès qu'une macro est variadique, ou en C++20.
    out.request.standard = project.standard;
    bool variadic = standardYear(project.standard) >= 20 && standardYear(project.standard) < 89;
    for (const Macro& m : project.macros) variadic = variadic || m.variadic();
    for (const auto& kv : project.vis)
        for (const Macro& m : kv.second.macros) variadic = variadic || m.variadic();
    out.request.conformingPreprocessor = variadic;
    // Les tâches (0.29) ; le fil d'une caméra (0.51), celui du son joué sans attendre (0.52) ; le serveur de la face-avant
    // (0.59) ; la file d'une structure d'événements, qui attend sous un verrou (format 46 des VI) ; le débogage, qui répond
    // à l'éditeur pendant que le programme avance ou attend.
    out.request.threads = usesTasks(project) || out.generated.video || out.generated.sound || out.generated.panel || out.generated.events || out.generated.debug;
    // La fenêtre de bureau d'une vue : le diagramme a son fil, la fenêtre garde le premier. Dear ImGui et SDL3 se prennent
    // dans le dossier « tiers » de l'outil ; s'il manque, c'est la compilation qui le dira — le code, lui, est généré.
    if (!out.generated.desktop.empty()) {
        out.request.threads = true;
        fillDesktopKit(out.request.desktop);
        for (const std::string& src : out.generated.desktop) out.request.desktop.users.push_back("gen/" + src);
    }
    out.request.instruments = out.generated.instruments;   // les instruments (0.30)
    out.request.links = out.generated.links;               // les liaisons (0.35)
    out.request.web = out.generated.web;                   // les requêtes web (0.36)
    out.request.system = out.generated.system;             // le système (0.48)
    out.request.image = out.generated.image;               // l'image (0.50)
    out.request.gui = out.generated.window;                // l'IHM (0.61) : pas de console sous Windows
    out.request.panel = out.generated.panel;               // la face-avant, les boîtes de dialogue : leur serveur sait ouvrir une fenêtre
    out.request.sound = out.generated.sound;               // le son (0.52)
    out.request.dll = out.generated.dll || out.generated.debug;   // les bibliothèques (0.49) ; le débogage, qui se retient en mémoire (dladdr)
    // Un projet textuel : la compilation de tout le monde, sans ce que le code généré attend d'elle. Ses sources peuvent se
    // servir des fils d'exécution : on ne sait pas lesquelles.
    out.request.plain = project.text;
    if (project.text) out.request.threads = true;
    if (!project.text) out.request.includeDirs.push_back("gen");
    if (project.hasUserBlocksDir) out.request.includeDirs.push_back("../blocs");
    for (const std::string& src : out.generated.sources) out.request.sources.push_back("gen/" + src);
    for (const fs::path& src : project.userSources) out.request.sources.push_back("../blocs/" + fromPath(src.filename()));
    // Les fichiers libres du projet, ou d'un projet textuel, toutes ses sources. Ce qu'il laisse hors du programme ne lui donne
    // pas ses en-têtes non plus : celui d'une ancienne version passerait devant le bon.
    std::vector<CodeFile> taken = project.codeFiles;
    taken.erase(std::remove_if(taken.begin(), taken.end(), [&](const CodeFile& f) { return project.isExcluded(f.name); }), taken.end());
    if (!project.codeFiles.empty())
        for (const std::string& folder : codeIncludeDirs(taken))
            out.request.includeDirs.push_back("../" + std::string(kCodeDir) + (folder.empty() ? "" : "/" + folder));
    for (const CodeFile& f : taken)
        if (f.compiled()) out.request.sources.push_back("../" + std::string(kCodeDir) + "/" + f.name);
    applyOptions(project, face.empty(), true, out);
    // Le runtime du débogage ne dépend pas du projet : il se compile une fois pour tous ceux du poste. Sauf celui d'une
    // bibliothèque, qui a les options de la sienne (-fPIC), et celui d'un projet qui en donne au compilateur : avec
    // « -D_GLIBCXX_DEBUG » ou « -m32 », un objet compilé sans elles n'irait pas avec les autres.
    const CompileOptions& own = out.request.options;
    if (out.generated.debug && out.generated.output == "exe" && own.defines.empty() && own.flags.empty() && own.cxxflags.empty()) {
        out.request.common = {"gen/debug_transport.cpp", "gen/link_transport.cpp"};
        out.request.commonSaid = "Le débogage : ce qu'il a de commun à tous les projets";
    }
    // L'IHM d'un projet textuel : ses sources sont de l'outil, et ce qui la fait vivre est le même pour tous.
    for (const std::string& src : out.generated.own) out.request.own.push_back("gen/" + src);
    for (const std::string& src : out.generated.common) out.request.common.push_back("gen/" + src);
    if (!out.generated.common.empty()) out.request.commonSaid = "L'IHM : ce qu'elle a de commun à tous les projets";
    if (const fs::path cache = thirdPartyCache(); !cache.empty() && !out.request.common.empty()) out.request.commonCache = fromPath(cache);
    return true;
}

void describeOptions(const Project& project, bool debug, PreparedBuild& out, bool walk)
{
    out = PreparedBuild();
    out.generated.output = out.request.output = project.type;
    out.generated.exeName = out.request.exeName = executableName(project);
    out.request.buildDir = project.dir / "build";
    out.request.debug = debug;
    out.request.standard = project.standard;
    applyOptions(project, true, walk, out);
    std::string icon, why;
    if (project.type != "lib" && !project.options.icon.empty() && !readIcon(project, icon, why)) out.notes.push_back({"build.icon", -1, why});
}

bool prepareBuild(const Project& project, const ProjectAnalysis& analysis, bool debug, PreparedBuild& out, std::string& err, const std::string& face, bool ihm)
{
    if (!describeBuild(project, analysis, debug, out, err, face, ihm)) return false;
    if (!out.generated.uiHeader.empty() && !writeUiHeader(project.dir, out.generated.uiHeader, err)) return false;
    const fs::path& buildDir = out.request.buildDir;
    const fs::path genDir = buildDir / "gen";
    std::error_code ec;
    fs::create_directories(genDir, ec);
    fs::create_directories(buildDir / "bin", ec);
    fs::create_directories(buildDir / "obj", ec);
    if (!fs::is_directory(genDir, ec)) {
        err = "Impossible de créer le dossier de génération : " + nativePath(genDir);
        return false;
    }

    // Retire les fichiers d'une génération précédente qui ne sont plus produits (VI supprimé ou renommé). Le programme d'un VI
    // exécuté seul (0.59) partage ce dossier : il n'y retire rien, et le programme du projet y laisse ce qui est à lui.
    std::set<std::string> wanted;
    for (const GeneratedFile& f : out.generated.files) wanted.insert(f.name);
    std::vector<fs::path> stale;
    for (const auto& entry : fs::directory_iterator(genDir, ec)) {
        const std::string name = fromPath(entry.path().filename());
        const bool faces = startsWith(name, "face_") || startsWith(name, "fl_panel") || startsWith(name, "panel_transport.") ||
                           startsWith(name, "ihm_transport.") || startsWith(name, "fl_dialog.");
        if (face.empty() && !faces && entry.is_regular_file(ec) && !wanted.count(name)) stale.push_back(entry.path());
    }
    for (const fs::path& p : stale) fs::remove(p, ec);

    // N'écrit que ce qui a changé : les dates des fichiers restent utiles aux outils externes.
    for (const GeneratedFile& f : out.generated.files) {
        const fs::path path = genDir / toPath(f.name);
        std::string current;
        if (readFile(path, current) && current == f.content) continue;
        if (!writeFile(path, f.content, &err)) return false;
    }
    // Les licences de Dear ImGui et de SDL3, à côté du programme qui les contient : c'est avec lui qu'elles se donnent.
    if (std::string notice; !out.generated.desktop.empty() && desktopNotice(out.request.desktop, notice)) {
        const fs::path file = out.executable.parent_path() / toPath(out.generated.exeName + kDesktopNotice);
        std::string current;
        if (!(readFile(file, current) && current == notice) && !writeFile(file, notice, &err)) return false;
    }
    if (!out.header.empty()) {
        for (const GeneratedFile& f : out.generated.files) {
            if (f.name != libraryFile(project) + ".h") continue;
            std::string current;
            if (readFile(out.header, current) && current == f.content) break;
            if (!writeFile(out.header, f.content, &err)) return false;
        }
    }
    // Les DLL du dossier dll/ (0.49) : à côté de l'exécutable, où le programme les cherche d'abord. Une copie déjà
    // identique (même taille, même date) n'est pas refaite : elle peut être tenue par le programme qui tourne.
    for (const auto& copy : out.generated.copies) {
        const fs::path target = out.executable.parent_path() / toPath(copy.second);
        std::error_code cec;
        fs::create_directories(target.parent_path(), cec);
        if (fs::is_regular_file(target, cec) && fs::file_size(target, cec) == fs::file_size(copy.first, cec) &&
            fs::last_write_time(target, cec) == fs::last_write_time(copy.first, cec))
            continue;
        fs::copy_file(copy.first, target, fs::copy_options::overwrite_existing, cec);
        if (cec) {
            const bool dll = endsWith(toLowerAscii(copy.second), ".dll");
            err = std::string(dll ? "La DLL" : "Le fichier") + " « " + copy.second + " » n'a pas pu être " + (dll ? "copiée" : "copié") + " à côté du programme (" +
                  cec.message() + ") : le programme " + (dll ? "la" : "le") + " tient-il encore ? Fermez-le, puis recommencez.";
            return false;
        }
        fs::last_write_time(target, fs::last_write_time(copy.first, cec), cec);
    }
    return true;
}

bool prepareAgain(const Project& project, bool debug, PreparedBuild& out, std::string& err, const std::string& face, bool ihm)
{
    Project fresh;
    if (!loadProject(project.dir, fresh, err, project.options.bits)) return false;
    fresh.name = project.name;
    fresh.type = project.type;
    return prepareBuild(fresh, analyzeProject(fresh), debug, out, err, face, ihm);
}

bool cleanProject(const Project& project, int& removed, std::vector<std::string>& kept, std::string& err)
{
    const fs::path build = project.dir / "build", bin = build / "bin";
    removed = 0;
    kept.clear();
    std::error_code ec;
    // Les noms de ce qu'il produit, et de ce qu'il a produit : un projet qui a changé de nom laisse l'ancien.
    std::set<std::string> names{toLowerAscii(executableName(project)), toLowerAscii(projectIdent(project))};
    std::vector<fs::path> gone;
    for (const auto& entry : fs::directory_iterator(build, ec)) {
        const std::string name = fromPath(entry.path().filename());
        if (!endsWith(name, ".json") || !(startsWith(name, "compilation") || startsWith(name, "face_"))) continue;
        Json stamp;
        std::string ignored;
        if (parseJsonFile(entry.path(), stamp, ignored)) {
            std::vector<Json> produced = stamp["former"].items();
            produced.push_back(stamp["executable"]);
            for (const Json& file : produced) {
                const std::string known = toLowerAscii(fromPath(toPath(file.asString()).stem()));
                names.insert(known);
                if (startsWith(known, "lib")) names.insert(known.substr(3));
            }
        }
        gone.push_back(entry.path());
    }
    // Les fichiers copiés à côté du programme, dans un mode ou dans l'autre : retirés s'ils sont restés ceux d'origine.
    std::vector<std::pair<fs::path, std::string>> copies;
    for (const bool debug : {false, true}) {
        PreparedBuild described;
        describeOptions(project, debug, described, true);
        copies.insert(copies.end(), described.generated.copies.begin(), described.generated.copies.end());
    }
    for (const auto& entry : fs::directory_iterator(project.dir / kDllDir, ec))
        if (entry.is_regular_file(ec)) copies.push_back({entry.path(), fromPath(entry.path().filename())});
    std::set<std::string> copied;
    for (const auto& copy : copies) {
        const fs::path target = bin / toPath(copy.second);
        if (fs::is_regular_file(target, ec) && fs::file_size(target, ec) == fs::file_size(copy.first, ec) && fs::last_write_time(target, ec) == fs::last_write_time(copy.first, ec) &&
            !fs::equivalent(target, copy.first, ec))   // l'original, posé là par l'utilisateur, n'est pas une copie
            copied.insert(copy.second);
    }
    const auto produced = [&names](const std::string& file) {
        const std::string name = toLowerAscii(file);
        for (const char* suffix : {"", ".exe", ".dll", ".so", ".dylib", ".dll.a", ".def", ".dll.lib", ".dll.exp", ".lib", ".a", ".h", ".pdb", ".ilk", ".exp", kDesktopNotice}) {
            if (!endsWith(name, suffix)) continue;
            const std::string stem = name.substr(0, name.size() - std::string(suffix).size());
            if (names.count(stem) || (startsWith(stem, "lib") && names.count(stem.substr(3))) || startsWith(stem, "face_")) return true;
        }
        return false;
    };
    std::vector<fs::path> folders{bin};
    for (fs::recursive_directory_iterator it(bin, fs::directory_options::skip_permission_denied, ec), end; !ec && it != end; it.increment(ec)) {
        const std::string name = fromPath(it->path().lexically_relative(bin));
        if (it->is_directory(ec) && !it->is_symlink(ec)) folders.push_back(it->path());
        else if (copied.count(name) || (it.depth() == 0 && produced(name))) gone.push_back(it->path());
        else kept.push_back(name);
    }
    // De build/debug, ce que les programmes débogués ont laissé, un dossier chacun : les points d'arrêt et les sondes, à côté, restent.
    const std::vector<std::string> written{"gen", "obj", "face", "debug"};
    for (const std::string& folder : written)
        for (fs::recursive_directory_iterator it(build / folder, ec), end; !ec && it != end; it.increment(ec)) {
            if (it->is_directory(ec)) folders.push_back(it->path());
            else if (it.depth() > 0 || folder != "debug") gone.push_back(it->path());
        }
    for (const fs::path& path : gone) {
        fs::remove(path, ec);
        if (fs::exists(path, ec)) {
            err = "« " + fromPath(path.filename()) + " » ne se laisse pas retirer : un programme le tient-il encore ? Fermez-le, puis recommencez.";
            return false;
        }
        ++removed;
    }
    for (const std::string& folder : written) folders.push_back(build / folder);
    folders.push_back(build);
    // Les plus profonds d'abord ; un dossier où il reste quelque chose ne se laisse pas retirer, et c'est bien ainsi.
    std::sort(folders.begin(), folders.end(), [](const fs::path& a, const fs::path& b) { return a.native().size() > b.native().size(); });
    for (const fs::path& folder : folders) fs::remove(folder, ec);
    std::sort(kept.begin(), kept.end());
    return true;
}

// « ../code/outils.cpp », ou son chemin entier : « outils.cpp » ; vide si ce n'est pas un fichier libre du projet.
static std::string freeFile(const PreparedBuild& build, std::string path)
{
    std::replace(path.begin(), path.end(), '\\', '/');
    // Un en-tête pris d'un dossier voisin : « ../code/capteurs/../outils.h ».
    if (path.find("/../") != std::string::npos) path = fromPath(toPath(path).lexically_normal());
    const std::string relative = "../" + std::string(kCodeDir) + "/";
    if (startsWith(path, relative)) return path.substr(relative.size());
    const std::string absolute = fromPath(build.request.buildDir.parent_path() / kCodeDir) + "/";
    return startsWith(toLowerAscii(path), toLowerAscii(absolute)) ? path.substr(absolute.size()) : std::string();
}

// La source libre que désigne l'éditeur de liens : son chemin, ou, sans les lignes du Débogage, son seul nom (« sonde.cpp »,
// « sonde.obj » avec MSVC), s'il n'y en a qu'une de ce nom ; vide sinon.
static std::string linkedFile(const PreparedBuild& build, const SourceRef& at)
{
    if (at.file.empty()) return std::string();
    if (const std::string known = freeFile(build, at.file); !known.empty()) return known;
    const std::string relative = "../" + std::string(kCodeDir) + "/";
    const fs::path wanted = toPath(at.file).filename();
    const bool object = toLowerAscii(fromPath(wanted.extension())) == ".obj";
    std::string found;
    for (const std::string& src : build.request.sources) {
        const fs::path path = toPath(src);
        if (!startsWith(src, relative) || (object ? path.stem() != wanted.stem() : path.filename() != wanted)) continue;
        if (!found.empty()) return std::string();
        found = src.substr(relative.size());
    }
    return found;
}

// Le nom que cite un message de l'éditeur de liens : « undefined reference to `geo::aire(double)' » donne geo::aire(double).
static std::string quotedSymbol(const std::string& text)
{
    const std::size_t open = text.find_first_of("`\"'");
    if (open == std::string::npos) return std::string();
    const std::size_t close = text.find_first_of("\"'", open + 1);
    return close == std::string::npos ? std::string() : text.substr(open + 1, close - open - 1);
}

std::vector<Diagnostic> compileDiagnostics(const PreparedBuild& build, const std::string& output)
{
    const std::size_t kMax = 40;   // au-delà, une erreur en entraîne surtout d'autres
    std::vector<Diagnostic> out;
    std::set<std::string> seen;
    for (const CompilerMessage& m : parseCompilerOutput(output)) {
        if (m.link) {
            // Une fonction que personne ne définit, ou que deux sources définissent : à la ligne de la source fautive quand on
            // la trouve. Pour main, le message de l'éditeur de liens parle du démarrage du système : il est dit autrement.
            Diagnostic d;
            d.compiler = true;
            d.severity = "error";
            d.message = m.text;
            const std::string symbol = quotedSymbol(m.text);
            const bool absent = startsWith(m.text, "undefined reference") || startsWith(m.text, "référence indéfinie") || startsWith(m.text, "unresolved external");
            if (build.request.plain && absent && (symbol == "main" || startsWith(symbol, "WinMain") || startsWith(symbol, "wWinMain"))) {
                d.message = "Aucune source du projet ne définit main : c'est par elle qu'un programme commence.";
            } else if (d.file = linkedFile(build, m.at); !d.file.empty()) {
                d.line = m.at.line;
                std::string text;
                if (d.line == 0 && readFile(build.request.buildDir.parent_path() / kCodeDir / toPath(d.file), text)) d.line = symbolLine(text, symbol, !absent);
                if (d.line == 0) d.line = 1;
            }
            if (!seen.insert("\n" + d.file + "\n" + std::to_string(d.line) + "\n" + d.message).second) continue;
            out.push_back(d);
            if (out.size() >= kMax) break;
            continue;
        }
        // Un fichier libre du projet : l'erreur y est, ou elle est signalée dans un en-tête du système à cause de lui.
        SourceRef own = m.at;
        std::string file = freeFile(build, own.file);
        SourcePlace place;
        if (file.empty()) place = locate(build.generated, m.at.file, m.at.line, m.at.column);
        for (std::size_t k = 0; file.empty() && place.node.empty() && k < m.related.size(); ++k) {
            if (!locate(build.generated, m.related[k].file, m.related[k].line, m.related[k].column).node.empty()) break;
            own = m.related[k];
            file = freeFile(build, own.file);
        }
        if (!file.empty() && own.line > 0) {
            Diagnostic d;
            d.compiler = true;
            d.severity = m.error ? "error" : "warning";
            d.message = m.text;
            d.file = file;
            d.line = own.line;
            d.column = own.column;
            if (!seen.insert(d.severity + "\n" + d.file + "\n" + std::to_string(d.line) + "\n" + d.message).second) continue;
            out.push_back(d);
            if (out.size() >= kMax) break;
            continue;
        }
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
            std::string path = m.at.file;
            std::replace(path.begin(), path.end(), '\\', '/');
            d.message = path + ":" + std::to_string(m.at.line) + " : " + m.text;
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
