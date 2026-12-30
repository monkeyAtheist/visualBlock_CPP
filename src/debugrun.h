// debugrun.h — le programme que l'on débogue sur ses diagrammes : ses points d'arrêt et ses sondes, le dossier de son
// exécution, et ce qu'il répond. Le programme a pour cela un serveur local (resources/debug_transport.cpp) ; l'éditeur lui
// parle à travers l'outil. Voir docs/debogage.md.
#pragma once

#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "json.h"
#include "util.h"

namespace fl {

// Les points d'arrêt et les sondes d'un projet :
//
//     { "breaks": [ { "vi": "Main", "node": "n3", "label": "Moyenne" }, { "vi": "Main", "wire": "n1.out", "off": true } ],
//       "probes": [ { "vi": "Main", "wire": "n4.out", "label": "tension" } ] }
//
// Un point d'arrêt est sur un bloc ou sur un fil (la broche d'où il part : « n4.out », « n5:i » dans une structure) ; « off »,
// il est gardé sans arrêter le programme ; « label », le nom que l'éditeur en montre quand son VI n'est pas ouvert. Ils sont à
// la personne qui débogue, pas au projet : dans build/debug/reperes.json, que git ne suit pas. L'outil les remet en forme : ce
// qui n'en est pas un, ou y est deux fois, n'y est pas.
Json debugMarks(const Json& given);
Json loadDebugMarks(const fs::path& projectDir);
bool saveDebugMarks(const fs::path& projectDir, const Json& marks, std::string& err);
// Un VI renommé garde les siens, et les membres d'une classe renommée (« Capteur: », « Sonde: »). Sans repères, ou sans rien de
// ce VI, le dossier du projet n'est pas touché.
void renameDebugMarks(const fs::path& projectDir, const std::string& oldVi, const std::string& newVi);

// L'exécution en cours, ou la dernière. Chaque fonction peut s'appeler de plusieurs fils à la fois ; aucune ne garde « mu_ »
// pendant qu'elle parle au programme.
class DebugRun {
public:
    // Prépare le dossier de l'exécution d'un programme, build/debug/<programme> : le projet que l'on débogue, son jeton, ses
    // points d'arrêt et ses sondes, et pause pour qu'il s'arrête au premier bloc. env reçoit la variable qui le dit au
    // programme lancé : le sien ou, pour une DLL, son programme cible.
    bool prepare(const std::string& project, const fs::path& projectDir, const std::string& program, const std::string& token, bool pause,
                 std::vector<std::pair<std::string, std::string>>& env, std::string& err);
    // La tâche qui le compile et le lance (JobRunner). Une autre tâche prend sa place : il n'y a plus rien à déboguer.
    void started(int job);

    // Où il en est depuis « since », le « seen » de l'état précédent : ce que le programme répond (il attend un changement,
    // dix secondes au plus), avec « job » et « project ». job, running : la tâche en cours, ou la dernière.
    //     { "none": true }                 rien n'est débogué
    //     { "waiting": true }              il se compile, ou n'a pas encore ouvert son serveur
    //     { "state": …, … }                voir debug_transport.cpp
    //     { "state": "done", "over": true, "vis": { … }, "error": { "vi", "node" } }   il a fini : les dernières valeurs de ses
    //                                      fils, s'il les a laissées, et le bloc d'où est partie l'erreur qui l'a fini
    Json state(const std::string& since, int job, bool running);
    // Une demande pour lui (« /do », « /value »), et sa réponse. « idle » : il ne tourne pas, ou plus.
    Json ask(const std::string& route, const std::string& body, int job);
    // Les points d'arrêt du projet ont changé : s'il est celui que l'on débogue, le programme les reçoit, tout de suite ou, s'il se
    // compile encore, en partant.
    void marksChanged(const std::string& project, const Json& marks, int job);
    // Garde les dernières valeurs de ses fils, qu'un programme qui ne finit pas de lui-même n'écrit pas : avant de l'arrêter, et
    // à chaque pause.
    void snapshot(int job);

private:
    struct Run {
        std::string project;
        fs::path dir;
        std::string token;
        bool pause = false;     // il s'arrête à son premier bloc
        std::string marks;      // les points d'arrêt et les sondes qu'il doit avoir, comme il les lit
        std::string told;       // les derniers qu'on lui a donnés
        int job = 0;
        int port = 0;
    };
    // Ce que le programme lit au premier VI du projet (init.txt, voir debug_transport.cpp).
    static bool writeInit(const Run& run, std::string* err);
    // Celle de cette tâche, son port lu dans le dossier dès que le programme l'a écrit ; job vaut zéro si ce n'est pas elle.
    Run now(int job);
    // Lui donne ceux qu'il doit avoir, s'il répond et ne les a pas déjà.
    void tellMarks(int job);

    std::mutex telling_;        // un envoi à la fois : le dernier parti est le dernier posé
    std::mutex mu_;
    Run run_;
};

}  // namespace fl
