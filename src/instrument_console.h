// La console des instruments (0.30) : une session ouverte par l'éditeur, pour essayer des commandes
// à la main avant de les mettre dans un VI. Une seule à la fois ; elle reste ouverte tant qu'on ne la
// ferme pas, que le workspace ne change pas et que l'éditeur tourne.
//
// Les requêtes arrivent du serveur (/api/instruments/console/<action>), qui les sérialise : la
// console elle-même n'a pas de verrou. Une opération peut durer le délai de la session ; le serveur
// la fait hors du verrou du workspace, pour que l'éditeur reste servi pendant ce temps.
#pragma once

#include <memory>
#include <string>

#include "instrument_transport.h"
#include "json.h"

namespace fl {

class InstrumentConsole {
public:
    // action : status, discover, open, close ou exchange ; body : la requête. Rend la réponse, ou
    // lève JsonError pour une requête incorrecte. Un échec de communication n'est pas une requête
    // incorrecte : la réponse le dit (ok faux, error), avec l'état de la session.
    Json request(const std::string& action, const Json& body);

    void close() { session_.reset(); }

private:
    Json status() const;
    Json exchange(const Json& body);

    std::unique_ptr<instrument::Session> session_;
    unsigned long long generation_ = 0;   // change à chaque ouverture : une page en retard ne parle pas à la suivante
};

}  // namespace fl
