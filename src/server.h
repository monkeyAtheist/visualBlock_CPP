// server.h — serveur local de l'éditeur : fichiers de l'interface web et API JSON du workspace.
//
// Sécurité : écoute sur 127.0.0.1 seulement, refuse tout en-tête Host inattendu (protection contre
// le « DNS rebinding ») et exige sur l'API un jeton aléatoire, propre à chaque lancement, que seule
// la page servie par l'outil connaît (une autre page web ne peut ni le lire ni l'envoyer).
#pragma once

#include "util.h"

namespace fl {

// Où s'ouvre l'éditeur : nulle part, dans un onglet du navigateur par défaut, ou dans une fenêtre
// d'application (le navigateur installé en mode application, voir app.h).
enum class OpenMode { None, Browser, App };

struct ServeOptions {
    int port = 8377;
    OpenMode open = OpenMode::Browser;
    // L'outil s'arrête quand la dernière page de l'éditeur se ferme (fenêtre d'application, ou pas de
    // console pour l'arrêter) ; il s'inscrit (instances.json), et un second lancement de ce genre sur le
    // même workspace ouvre une fenêtre de plus sur lui au lieu d'un second serveur.
    bool quitWithWindow = false;
};

// Lance le serveur sur le workspace indiqué. Rend la main en cas d'erreur, ou quand la dernière page
// de l'éditeur s'est fermée (quitWithWindow).
int runServer(const fs::path& workspaceRoot, const ServeOptions& options);

}  // namespace fl
