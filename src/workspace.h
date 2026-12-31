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

    // kind : vide, un projet à diagrammes, avec un VI « Main » ; « cpp » ou « c », un projet purement textuel (textproject.h), avec
    // son main ; output, pour lui : « exe », « dll » ou « lib ».
    // ihm : un programme textuel qui naît avec son IHM (setIhm) et une source qui l'ouvre.
    bool createProject(const std::string& name, std::string& err, const std::string& kind = std::string(), const std::string& output = "exe", bool ihm = false);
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
    // Types nommés du projet (0.38) : la liste entière remplace celle de types.json. Un type garde son
    // identifiant d'un envoi à l'autre : s'il change de nom, tout le projet le suit (variables, globales, champs,
    // nœuds). Un type encore employé ne se retire pas. Un attribut d'une classe qui change de nom ou de type (0.43)
    // emmène ses accesseurs : renommés comme lui, la broche qui porte sa valeur renommée et retypée. report, s'il est
    // donné, reçoit « renamed » (ancienne clé de membre : nouvelle), « changed » (les membres réécrits) et « kept » (les
    // accesseurs dont le nom n'a pas pu suivre celui de leur attribut).
    bool setTypes(const std::string& project, const Json& types, std::string& err, Json* report = nullptr);
    // Crée le getter, ou le setter, de l'attribut fieldId de la classe cls (0.43) : une méthode publique « get_gain »
    // (« set_gain »), dont le diagramme lit (écrit) l'attribut sur « Cet objet ». name reçoit son nom. Refusé si
    // l'attribut en a déjà un, ou si le nom est pris.
    bool createAccessor(const std::string& project, const std::string& cls, const std::string& fieldId, bool setter, std::string& name,
                        std::string& err);
    // Redéfinit dans la classe cls la méthode « method » dont elle hérite (0.44), d'un ancêtre ou d'une interface : une
    // méthode de même nom, aux mêmes entrées et sorties, dont le diagramme exécute celle de la base par « Méthode parente »
    // (rien, pour une méthode virtuelle pure, qu'il reste à écrire). Refusé si cls a déjà ce membre, ou n'en hérite pas.
    bool createOverride(const std::string& project, const std::string& cls, const std::string& method, std::string& err);
    // Une surcharge du VI ou de la méthode vi (0.45) : sa copie, qui en reprend le nom de fonction (« overload »), sous le
    // nom de fichier libre « Fonction (2) », « Fonction (3) »… ; d'un constructeur, un autre constructeur de sa classe.
    // name reçoit sa clé. Ses entrées, celles de l'original, restent à changer : deux surcharges diffèrent par elles.
    bool createOverload(const std::string& project, const std::string& vi, std::string& name, std::string& err);
    // Un opérateur de la classe (0.46) : une méthode qui définit op (« + »… « < »), nommée d'après lui (« Additionner »,
    // « Additionner (2) » si ce nom est pris dans la famille de la classe). Son entrée « autre » et sa sortie « résultat »
    // sont des objets de la classe, la sortie un booléen pour « == » et « < ». name reçoit sa clé.
    bool createOperator(const std::string& project, const std::string& cls, const std::string& op, std::string& name, std::string& err);
    // Norme du C++ des programmes du projet (0.28) : « c++17 », « c++20 » ou « c++23 », dans project.json.
    bool setStandard(const std::string& project, const std::string& standard, std::string& err);
    // Ses options de compilation et d'exécution (options.h), dans project.json. changes nomme celles qui changent :
    // { "build.debug.optimize": "g", "run.args": null }. Si l'une d'elles ne va pas, aucune ne change.
    bool setOptions(const std::string& project, const Json& changes, std::string& err);
    // Ce que le projet produit : « exe », « dll » ou « lib », et les VI qu'une bibliothèque exporte, dans project.json.
    bool setOutput(const std::string& project, const std::string& type, std::string& err);
    bool setExported(const std::string& project, const std::string& vi, bool exported, std::string& err);
    // L'IHM du programme : « none » (aucune), « panel » (la face-avant du VI principal) ou « web » (la vue web du projet,
    // view.h). « web » l'écrit dans project.json (« ihm ») et, si la vue n'a pas encore de modèle, crée son dossier avec le
    // modèle d'une vue dessinée encore vide, sans rien y écraser : created reçoit alors son chemin dans le projet
    // (« ihm/principale »). « panel » et « none » retirent la clé et règlent « panel.ihm.on » dans le VI principal :
    // rewritten dit s'il a été réécrit. Les fichiers de la vue et les réglages de la fenêtre restent sur le disque.
    // Un projet textuel n'a que « web » et « none » ; l'en-tête que son code y gagne, code/ui.h (codeui.h), vient et s'en va avec
    // elle, et se réécrit quand saveView l'enregistre.
    bool setIhm(const std::string& project, const std::string& kind, std::string& err, bool* rewritten = nullptr, std::string* created = nullptr);
    // La vue web du projet, pour l'éditeur visuel. readView rend son nom, son dossier (« ihm/principale »), son modèle tel
    // que l'outil le lit (viewModel), les fichiers du dossier et l'empreinte de vue.ihm.json. saveView écrit le modèle,
    // relu et remis en forme (viewText) ; il refuse (conflict) si le fichier n'a plus cette empreinte, sauf digest vide, et
    // rend la nouvelle. viewPage écrit la page de départ d'une vue écrite à la main, index.html, si le dossier n'en a pas
    // (created). addViewFile range dans le dossier un fichier que l'éditeur y ajoute (une image), sans rien écraser : name,
    // le chemin voulu, reçoit celui qu'il a pris (« images/logo-2.png » si « images/logo.png » est un autre fichier) ;
    // readViewFile rend les octets d'une image du dossier, que l'éditeur montre.
    bool readView(const std::string& project, Json& out, std::string& err) const;
    bool saveView(const std::string& project, const Json& model, std::string& digest, bool& conflict, std::string& err);
    bool viewPage(const std::string& project, bool& created, std::string& err);
    bool addViewFile(const std::string& project, std::string& name, const std::string& data, std::string& err);
    bool readViewFile(const std::string& project, const std::string& name, std::string& data, std::string& err) const;
    // Un texte du dossier de la vue, pour l'éditeur : sa feuille de style et son script (perso.css, perso.js), la page
    // écrite à la main (isViewTextPath, view.h). readViewText rend son texte et son empreinte ; un fichier qui n'existe pas
    // encore se lit vide (present : faux, une empreinte vide). saveViewText l'écrit, et le crée s'il manque ; il refuse
    // (conflict) si le fichier n'a plus l'empreinte reçue à la lecture — changé, supprimé, ou apparu depuis —, sauf
    // « force », et rend la nouvelle.
    bool readViewText(const std::string& project, const std::string& name, std::string& text, std::string& digest, bool& present, std::string& err) const;
    bool saveViewText(const std::string& project, const std::string& name, const std::string& text, std::string& digest, bool force, bool& conflict, std::string& err);

    // Les bibliothèques (0.49), dans dll/ : une définition, <nom>.json, et son en-tête, <nom>.h. Une nouvelle commence
    // sans fonction, avec le fichier de sa DLL sous Windows (« ftd2xx.dll ») et un en-tête qui dit quoi y mettre.
    bool createLibrary(const std::string& project, const std::string& name, const std::string& file, std::string& err);
    // Écrit la définition (relue, et remise en forme) et, s'il est donné, le texte de l'en-tête.
    bool saveLibrary(const std::string& project, const std::string& name, const Json& definition, const std::string* header, std::string& err);
    // Déplace sa définition et son en-tête dans la corbeille du workspace ; sa DLL reste.
    bool deleteLibrary(const std::string& project, const std::string& name, std::string& err);

    // Les fichiers C et C++ libres, dans code/ ; name est un chemin dans ce dossier, « capteurs/sonde.cpp ». readCode rend le
    // texte (UTF-8, fins de ligne « \n ») et l'empreinte du fichier ; saveCode refuse (conflict) si le fichier n'a plus cette
    // empreinte, sauf digest vide, et rend la nouvelle. Il garde les fins de ligne du fichier. createCode : text nul, un
    // modèle ; les dossiers du chemin sont créés avec lui. renameCode déplace aussi, d'un dossier à l'autre.
    bool readCode(const std::string& project, const std::string& name, std::string& text, std::string& digest, std::string& err) const;
    bool saveCode(const std::string& project, const std::string& name, const std::string& text, std::string& digest, bool& conflict, std::string& err);
    bool createCode(const std::string& project, const std::string& name, const std::string* text, std::string& err);
    bool renameCode(const std::string& project, const std::string& name, const std::string& newName, std::string& err);
    bool deleteCode(const std::string& project, const std::string& name, std::string& err);   // dans la corbeille
    // Un sous-dossier de code/ : le créer, le renommer ou le déplacer, le mettre à la corbeille avec ce qu'il contient.
    bool createCodeFolder(const std::string& project, const std::string& name, std::string& err);
    bool renameCodeFolder(const std::string& project, const std::string& name, const std::string& newName, std::string& err);
    bool deleteCodeFolder(const std::string& project, const std::string& name, std::string& err);
    // Laisse une source d'un projet textuel, ou un dossier entier, hors du programme (« exclude » de project.json), ou l'y remet.
    bool setExcluded(const std::string& project, const std::string& name, bool excluded, std::string& err);

    // Texte du VI dans le format courant : un VI d'un format antérieur est converti à la lecture.
    bool readVi(const std::string& project, const std::string& vi, std::string& text, std::string& err) const;
    bool saveVi(const std::string& project, const std::string& vi, const Json& data, std::string& err);
    // Un VI vide ; ou, sous la clé « Classe:membre », un membre de cette classe du projet (0.41), dans le rôle dit
    // (« method », « constructor », « destructor ») : une classe a au plus un destructeur ; depuis la 0.45, plusieurs
    // constructeurs. Un nom de fonction qu'une surcharge porte déjà est refusé : « Ajouter une surcharge » la crée.
    bool createVi(const std::string& project, const std::string& vi, std::string& err, const std::string& role = "method");
    bool duplicateVi(const std::string& project, const std::string& vi, const std::string& newName, std::string& err);
    // Déplace le fichier d'un élément personnel (ownelements.h) dans la corbeille du workspace.
    bool deleteOwnElement(const std::string& name, std::string& err);
    // Déplace le fichier du VI dans la corbeille du workspace.
    bool deleteVi(const std::string& project, const std::string& vi, std::string& err);
    // Renomme le fichier et met à jour les appels de sous-VI et le VI principal du projet. Un membre de classe (0.41)
    // se renomme dans sa classe, et les nœuds qui l'appellent le suivent, y compris sur un objet d'une classe qui en hérite
    // (0.44). Une méthode emmène ses redéfinitions, dans les classes qui en dérivent : moved, s'il est donné, reçoit leurs
    // anciennes et leurs nouvelles clés. Une surcharge (0.45) se renomme seule et devient une fonction à elle, sauf si elle
    // prend le nom de sa fonction ; le nom d'une autre fonction est refusé.
    bool renameVi(const std::string& project, const std::string& oldName, const std::string& newName, std::string& err,
                  std::vector<std::pair<std::string, std::string>>* moved = nullptr);
    // Les points d'arrêt et les sondes d'un projet (debugrun.h), sans ceux d'un VI disparu.
    Json debugMarks(const std::string& project) const;

    Json settings() const;
    bool saveSettings(const Json& settings, std::string& err);

private:
    bool checkProject(const std::string& project, std::string& err) const;
    bool codePath(const std::string& project, const std::string& name, bool exists, fs::path& path, std::string& err) const;
    bool codeFolderPath(const std::string& project, const std::string& name, fs::path& path, std::string& err) const;
    bool freeCodeName(const std::string& project, const std::string& name, const std::string& except, std::string& err) const;
    bool freeCodeEntry(const std::string& project, const std::string& name, const std::string& except, std::string& err) const;
    bool isText(const std::string& project) const;   // un projet purement textuel
    // Ce nom est-il celui de l'en-tête que l'outil écrit d'après l'IHM d'un projet textuel ? Il n'est pas à modifier. err le dit alors.
    bool isUiFile(const std::string& project, const std::string& name, std::string& err) const;
    // Un fichier ou un dossier de code/ a changé de nom (to vide : il a disparu) : « exclude » le suit.
    bool followExcluded(const std::string& project, const std::string& from, const std::string& to, std::string& err);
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
// Les préférences de l'utilisateur pour l'éditeur (son thème, sa police, la grille), sous « prefs » dans ce même fichier :
// elles le suivent d'un workspace à l'autre, quand les réglages d'un workspace (compilateur, débogage) restent avec lui.
// Toujours les trois : ce qui n'est pas retenu, ou ne se lit pas, vaut sa valeur d'office (clair, technique, grille).
Json userPrefs();
// Change celles que « values » nomme, parmi celles que l'éditeur connaît (theme : light, dark ou system ; font : technique
// ou systeme ; grid : un booléen), et enregistre le tout. Faux, et err : une valeur inconnue, ou le fichier ne s'écrit pas.
bool saveUserPrefs(const Json& values, std::string& err);

// Ce qui manque à une option, et laquelle : sa clé (« build.debug.includes »), sa place dans sa liste, ce qu'il faut en dire.
struct OptionNote {
    std::string key;
    int index = -1;
    std::string text;   // « Le dossier d'en-têtes « x » n'existe pas. »
    std::string bits{}; // l'architecture qui l'arrangerait, « 32 » ou « 64 »
};

struct PreparedBuild {
    GeneratedProject generated;
    BuildRequest request;
    fs::path executable;   // ce que la compilation produit : le programme, ou la bibliothèque
    fs::path header;       // l'en-tête d'une bibliothèque, à côté d'elle ; vide pour un programme
    // La marque de sa dernière compilation réussie, dans <projet>/build : « compilation.json » pour le programme du projet,
    // « face_<VI>.json » pour un VI exécuté seul (0.59). Chacun garde la sienne.
    std::string stamp = "compilation.json";
    fs::path projectDir;                   // le dossier du projet
    ProjectOptions options;                // ses options (options.h) : ce que « Exécuter » lance s'y lit (launch.h)
    // Ce qu'elles demandent en plus de la compilation.
    std::vector<std::string> before;       // les commandes à lancer avant elle, et après, si elle a produit quelque chose
    std::vector<std::string> after;
    fs::path copyTo;                       // le dossier où copier ce qu'elle produit, en entier ; vide : aucun
    std::vector<OptionNote> notes;         // ce qui y manque, à dire avant de compiler
    // Ce que ses commandes, ses chemins et sa ligne de commande peuvent nommer : FILAIRE_PROJET (le dossier du projet),
    // FILAIRE_SORTIE (le fichier produit), FILAIRE_BIN (son dossier), FILAIRE_MODE (« debug » ou « release »).
    Variables variables;
};

// Ce que fera la compilation d'un projet : son code, ses sources, ses options, ce qu'elle produira. Rien n'est écrit.
// L'analyse doit provenir du même projet.
//
// face (0.59) : le nom d'un VI à exécuter seul, depuis sa face-avant. Son programme, build/bin/face_<VI>, partage le dossier
// de génération et les objets du programme du projet : ses fichiers s'ajoutent aux autres, et rien n'est retiré.
//
// ihm (0.61) : faux pour le programme console d'un projet dont le VI principal porte une IHM (voir generateProject).
bool describeBuild(const Project& project, const ProjectAnalysis& analysis, bool debug, PreparedBuild& out, std::string& err,
                   const std::string& face = std::string(), bool ihm = true);
// Ce que ses options en disent à elles seules, sans générer son code : le fichier produit, ce qui manque (notes), de quoi
// dire ce qu'« Exécuter » lancerait (planRun). Un projet qui a des erreurs le dit aussi. walk : parcourir les dossiers à copier
// à côté du programme (out.generated.copies) ; sinon, voir seulement s'ils sont là.
void describeOptions(const Project& project, bool debug, PreparedBuild& out, bool walk = false);

// La prépare : la même, puis le code généré est écrit dans <projet>/build/gen (en retirant les fichiers périmés), avec ce qui
// se copie à côté du programme.
bool prepareBuild(const Project& project, const ProjectAnalysis& analysis, bool debug, PreparedBuild& out, std::string& err,
                  const std::string& face = std::string(), bool ihm = true);

// Relit le projet et le prépare de nouveau, après ses étapes d'avant la compilation : elles ont pu écrire une source, un
// en-tête, une ressource. project : tel qu'il a été préparé — son dossier, son nom et sa sortie restent les siens.
bool prepareAgain(const Project& project, bool debug, PreparedBuild& out, std::string& err, const std::string& face = std::string(), bool ihm = true);

// « Nettoyer » : retire du dossier build/ d'un projet ce que ses compilations y ont mis — le code généré, les objets, les
// programmes et les bibliothèques, les fichiers copiés à côté, leurs marques. Tout le reste est gardé, et kept le nomme : les
// résultats qu'un programme a écrits à côté de lui. Faux, et pourquoi, si un fichier est tenu par un programme qui tourne.
bool cleanProject(const Project& project, int& removed, std::vector<std::string>& kept, std::string& err);

// Le dossier d'une exécution depuis la face-avant (0.59), relatif à celui du projet : « build/face/face_<VI> ». L'outil y
// écrit init.json (le jeton, les valeurs de départ des commandes), le programme son port.
std::string faceRunDir(const PreparedBuild& build);

// Ce que le compilateur a signalé pendant ce build, rendu au diagramme. Une erreur dans le code d'un
// VI va au nœud dont vient la ligne, et pour un nœud de code C++ à la ligne de son texte ; une erreur
// signalée dans un en-tête va au nœud qui la provoque, quand le compilateur dit d'où elle vient ; le
// reste (un bloc C++ du projet, l'édition de liens) est un diagnostic du projet, où le message garde
// le fichier et la ligne. « output » est la sortie complète du compilateur.
std::vector<Diagnostic> compileDiagnostics(const PreparedBuild& build, const std::string& output);

}  // namespace fl
