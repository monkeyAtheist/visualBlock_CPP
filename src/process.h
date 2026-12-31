// process.h — lancement d'un processus enfant avec capture de sa sortie (stdout + stderr réunis),
// saisie transmise à son entrée standard, et arrêt forcé. Implémentations POSIX (fork/exec) et Win32
// (CreateProcessW + objet Job). Un enfant ne survit jamais à l'outil : voir killChildrenOnExit.
#pragma once

#include <functional>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace fl {

struct Command {
    std::string exe;                  // programme : chemin, ou nom cherché dans le PATH
    std::vector<std::string> args;
    std::string cwd;                  // dossier de travail (UTF-8) ; vide = dossier courant
    std::string pathPrepend;          // dossier ajouté en tête du PATH de l'enfant (plusieurs : séparés comme le PATH)
    std::vector<std::pair<std::string, std::string>> env;   // variables de plus pour l'enfant : elles remplacent celles du même nom
    std::string shellLine;            // si non vide : ligne passée au shell (cmd.exe /c ou /bin/sh -c)

    // Entrée standard de l'enfant. Empty : vide, il ne reste jamais bloqué en attente d'une saisie
    // (un compilateur). Pipe : ce que write() lui envoie (un programme lancé depuis l'éditeur).
    // Inherit : celle de l'outil (un programme lancé par « filaire run » dans un terminal) ; sous
    // Windows, où l'enfant est lancé sans console, elle reste vide.
    enum class Input { Empty, Pipe, Inherit };
    Input input = Input::Empty;

    std::string display() const;      // forme lisible pour la console
};

class Process {
public:
    Process();
    ~Process();
    Process(const Process&) = delete;
    Process& operator=(const Process&) = delete;

    bool start(const Command& cmd, std::string& err);
    // Lit la sortie disponible ; bloque en attendant. Renvoie false quand le flux est terminé.
    bool read(std::string& chunk);
    // Attend la fin du processus et renvoie son code de sortie (-1 en cas d'anomalie).
    int wait();
    // Tue le processus et ses descendants. Peut être appelée depuis un autre thread que read(), et sans attendre que start()
    // ait fini : un programme que le système n'a pas encore laissé partir n'exécutera rien.
    void kill();
    // Envoie des données à l'entrée standard de l'enfant (lancé avec Input::Pipe). false si elle est
    // fermée ou si l'enfant a fini. Peut être appelée depuis un autre thread que read().
    bool write(const std::string& data);
    // Ferme l'entrée standard de l'enfant : ses lectures rencontrent alors la fin de la saisie.
    void closeInput();

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

// start(), pour un programme que l'on vient de compiler. Un antivirus examine ceux qu'il ne connaît pas avant de les laisser
// partir, et Windows ne nous rend la main qu'après : une seconde pour un programme qui finit vite, vingt-six pour un qui ne
// finit pas (mesuré avec Norton). Passé cinq secondes, « tell » reçoit de quoi le dire, une fois, d'un autre thread.
bool startNew(Process& process, const Command& cmd, std::string& err, const std::function<void(const std::string&)>& tell);

// Exécute une commande jusqu'au bout et renvoie son code de sortie (-1 si elle n'a pas pu démarrer).
int runCapture(const Command& cmd, std::string& output);

// Ouvre un dossier dans l'explorateur de fichiers du système, sans attendre : explorer.exe sous
// Windows, « open » sous macOS, xdg-open ailleurs (ou le programme que désigne FILAIRE_OPENER).
bool openFolder(const std::string& dir, std::string& err);

// À appeler au démarrage : garantit qu'un processus lancé ne survit pas à l'outil (Ctrl+C, fenêtre
// fermée, arrêt du système). Un programme généré peut boucler sans fin ; sans cela il continuerait
// de tourner, invisible, après la fermeture de l'éditeur.
void killChildrenOnExit();

}  // namespace fl
