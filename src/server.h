// server.h — serveur local de l'éditeur : fichiers de l'interface web et API JSON du workspace.
//
// Sécurité : écoute sur 127.0.0.1 seulement, refuse tout en-tête Host inattendu (protection contre
// le « DNS rebinding ») et exige sur l'API un jeton aléatoire, propre à chaque lancement, que seule
// la page servie par l'outil connaît (une autre page web ne peut ni le lire ni l'envoyer).
#pragma once

#include "util.h"

namespace fl {

// Lance le serveur sur le workspace indiqué et ne rend la main qu'en cas d'erreur.
int runServer(const fs::path& workspaceRoot, int port, bool openBrowser);

}  // namespace fl
