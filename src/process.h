// process.h — lancement d'un processus enfant avec capture de sa sortie (stdout + stderr réunis)
// et arrêt forcé. Implémentations POSIX (fork/exec) et Win32 (CreateProcessW + objet Job).
// Un enfant ne survit jamais à l'outil : voir killChildrenOnExit.
#pragma once

#include <memory>
#include <string>
#include <vector>

namespace fl {

struct Command {
    std::string exe;                  // programme : chemin, ou nom cherché dans le PATH
    std::vector<std::string> args;
    std::string cwd;                  // dossier de travail (UTF-8) ; vide = dossier courant
    std::string pathPrepend;          // dossier ajouté en tête du PATH de l'enfant
    std::string shellLine;            // si non vide : ligne passée au shell (cmd.exe /c ou /bin/sh -c)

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
    // Tue le processus et ses descendants. Peut être appelée depuis un autre thread que read().
    void kill();

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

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
