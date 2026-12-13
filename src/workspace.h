// workspace.h — le workspace est un dossier qui contient un sous-dossier par projet.
// Ce module regroupe les opérations sur les fichiers (projets, VI) et la préparation d'un build.
//
// Rien de ce que l'éditeur supprime n'est effacé : un projet ou un VI supprimé est déplacé dans la
// corbeille du workspace, le dossier « .corbeille », sous un nom qui porte la date et l'heure.
#pragma once

#include <string>
#include <vector>

#include "analysis.h"
#include "codegen.h"
#include "model.h"
#include "toolchain.h"

namespace fl {

extern const char* const kWorkspaceFile;   // "filaire.workspace.json" : les réglages d'un workspace

class Workspace {
public:
    explicit Workspace(fs::path root) : root_(std::move(root)) {}

    const fs::path& root() const { return root_; }

    // Crée le dossier s'il n'existe pas et, s'il est vide, y installe les projets d'exemple
    // (withExamples : un workspace créé depuis l'éditeur commence vide).
    bool ensureExists(std::string& err, bool withExamples = true);

    std::vector<std::string> projectNames() const;
    bool hasProject(const std::string& project) const;
    fs::path projectDir(const std::string& project) const;
    fs::path trashDir() const;
    bool load(const std::string& project, Project& out, std::string& err) const;

    bool createProject(const std::string& name, std::string& err);
    // Renomme le dossier du projet ; le projet actif suit s'il s'agit de lui.
    bool renameProject(const std::string& oldName, const std::string& newName, std::string& err);
    // Copie un projet sous un autre nom, sans son dossier build (tout s'y régénère).
    bool duplicateProject(const std::string& project, const std::string& newName, std::string& err);
    // Déplace le projet dans la corbeille du workspace.
    bool deleteProject(const std::string& project, std::string& err);
    // Ajoute un des projets d'exemple fournis avec l'outil, sous le nom voulu.
    bool addExample(const std::string& example, const std::string& name, std::string& err);
    // Copie dans le workspace un projet rangé ailleurs (le dossier qui contient son project.json).
    bool importProject(const fs::path& source, const std::string& name, std::string& err);
    bool setMainVi(const std::string& project, const std::string& vi, std::string& err);

    // Projet actif : celui que l'éditeur compile et exécute. C'est le réglage « activeProject » du
    // workspace tant qu'il désigne un projet existant, sinon le premier projet par ordre de nom.
    std::string activeProject() const;
    bool setActiveProject(const std::string& project, std::string& err);
    // Remplace la liste des variables globales du projet, écrite dans globals.json :
    // [{id, name, type, default, const, description}]. Refuse une liste incohérente, ou le retrait
    // d'une globale qu'un VI enregistré utilise encore.
    bool setGlobals(const std::string& project, const Json& globals, std::string& err);
    // Macros du projet (0.25), écrites dans macros.json ; le fichier disparaît avec la dernière.
    bool setMacros(const std::string& project, const Json& macros, std::string& err);
    // Norme du C++ des programmes du projet (0.28) : « c++17 » ou « c++20 », dans project.json.
    bool setStandard(const std::string& project, const std::string& standard, std::string& err);

    // Texte du VI dans le format courant : un VI d'un format antérieur est converti à la lecture.
    bool readVi(const std::string& project, const std::string& vi, std::string& text, std::string& err) const;
    bool saveVi(const std::string& project, const std::string& vi, const Json& data, std::string& err);
    bool createVi(const std::string& project, const std::string& vi, std::string& err);
    bool duplicateVi(const std::string& project, const std::string& vi, const std::string& newName, std::string& err);
    // Déplace le fichier du VI dans la corbeille du workspace.
    bool deleteVi(const std::string& project, const std::string& vi, std::string& err);
    // Renomme le fichier et met à jour les appels de sous-VI et le VI principal du projet.
    bool renameVi(const std::string& project, const std::string& oldName, const std::string& newName, std::string& err);

    Json settings() const;
    bool saveSettings(const Json& settings, std::string& err);

private:
    bool checkProject(const std::string& project, std::string& err) const;
    // Un nouveau projet ne prend pas le nom d'un dossier déjà présent, à la casse près.
    bool checkFreeName(const std::string& name, std::string& err) const;
    fs::path viPath(const std::string& project, const std::string& vi) const;
    bool writeManifest(const std::string& project, const Json& manifest, std::string& err);
    bool setManifestName(const std::string& project, std::string& err);
    bool moveToTrash(const fs::path& what, const std::string& label, const std::string& suffix, std::string& err);

    fs::path root_;
};

// Projets d'exemple fournis avec l'outil : [{ name, description }], la description étant celle de
// leur VI principal.
Json exampleList();

// --- Réglages de l'utilisateur, hors de tout workspace ------------------------------------------
// Un petit fichier retient le workspace ouvert en dernier depuis l'éditeur, et les précédents :
// FILAIRE_CONFIG s'il est défini, sinon %APPDATA%\Filaire\filaire.json sous Windows et
// ~/.config/filaire/filaire.json ailleurs. Sans endroit où l'écrire, rien n'est retenu.

// Dernier workspace ouvert depuis l'éditeur, ou une chaîne vide.
std::string lastWorkspace();

// Fichier des réglages de l'utilisateur (FILAIRE_CONFIG, sinon %APPDATA%\Filaire\filaire.json ou
// ~/.config/filaire/filaire.json) ; chemin vide si l'environnement ne permet pas d'en avoir un.
fs::path userConfigPath();
// Les autres workspaces connus qui existent encore, du plus récent au plus ancien.
std::vector<std::string> recentWorkspaces(const fs::path& current);
// Note que l'éditeur vient de passer du workspace « previous » au workspace « current ».
void rememberWorkspace(const fs::path& current, const fs::path& previous);

struct PreparedBuild {
    GeneratedProject generated;
    BuildRequest request;
    fs::path executable;
};

// Écrit le code généré dans <projet>/build/gen (en retirant les fichiers périmés) et prépare la
// compilation. L'analyse doit provenir du même projet.
bool prepareBuild(const Project& project, const ProjectAnalysis& analysis, bool debug, PreparedBuild& out, std::string& err);

// Ce que le compilateur a signalé pendant ce build, rendu au diagramme. Une erreur dans le code d'un
// VI va au nœud dont vient la ligne, et pour un nœud de code C++ à la ligne de son texte ; une erreur
// signalée dans un en-tête va au nœud qui la provoque, quand le compilateur dit d'où elle vient ; le
// reste (un bloc C++ du projet, l'édition de liens) est un diagnostic du projet, où le message garde
// le fichier et la ligne. « output » est la sortie complète du compilateur.
std::vector<Diagnostic> compileDiagnostics(const PreparedBuild& build, const std::string& output);

}  // namespace fl
