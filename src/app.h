// app.h — Filaire en application : l'éditeur dans une fenêtre à lui plutôt que dans un onglet, et sans
// console. La fenêtre est celle du navigateur installé (Edge, Chrome, Chromium), lancé en mode
// application sur l'adresse de l'éditeur avec un profil à lui : ni onglets, ni barre d'adresse. Écrire
// un moteur HTML n'est pas retenu (voir docs/architecture.md, « application sans navigateur »).
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "util.h"

namespace fl {

// Un navigateur capable du mode application : son exécutable, et son nom pour les messages. exe est
// vide quand il n'y en a pas. FILAIRE_APP_BROWSER désigne celui à prendre (tests, préférence).
struct AppBrowser {
    std::string exe;
    std::string name;
};
AppBrowser findAppBrowser();

// Dossier du profil de la fenêtre : %LOCALAPPDATA%\Filaire\Fenetre sous Windows, ~/.cache/filaire/fenetre
// ailleurs, ou celui que désigne FILAIRE_APP_PROFILE.
fs::path appProfileDir();

// Arguments donnés au navigateur pour ouvrir url dans une fenêtre d'application (profil compris).
// firstRun : le profil vient d'être créé ; la fenêtre reçoit alors une taille de départ.
std::vector<std::string> appWindowArgs(const std::string& url, const fs::path& profile, bool firstRun);

// Lance la fenêtre. onExit est appelée depuis un autre thread quand le processus lancé se termine,
// avec sa durée de vie en millisecondes : un navigateur déjà ouvert sur le même profil reçoit l'adresse
// et le processus lancé s'arrête aussitôt, sans que la fenêtre se ferme.
bool openAppWindow(const AppBrowser& browser, const std::string& url, std::function<void(long long)> onExit, std::string& err);

// L'outil a-t-il une console où écrire ? Toujours vrai hors de Windows. Sous Windows, filaire.exe est
// une application fenêtrée : lancé d'un double-clic, il n'en a pas, et rien n'apparaît que la fenêtre de
// l'éditeur ; filaire-console.exe en a une. Vrai aussi quand sa sortie standard va dans un tube ou un fichier
// (0.61) : un script ou un autre programme l'a lancé et le lit, sans console.
bool hasConsole();
// Sans console : reprend celle du terminal qui a lancé l'outil (ligne de commande), si elle existe.
bool attachParentConsole();
// Sans console, ce que l'outil écrit va dans un journal : %LOCALAPPDATA%\Filaire\filaire.log.
void logToFile();
// Une erreur que l'utilisateur doit voir : une boîte de dialogue sans console, la sortie d'erreur sinon.
void showError(const std::string& message);

// Instance de Filaire déjà lancée sur ce workspace (fichier instances.json à côté des réglages de
// l'utilisateur, une entrée par workspace) : son port s'il répond encore, 0 sinon. registerInstance
// inscrit l'outil, unregisterInstance l'efface (si l'inscription est toujours la sienne).
int runningInstance(const fs::path& workspace);
void registerInstance(const fs::path& workspace, int port);
void unregisterInstance(const fs::path& workspace);

}  // namespace fl
