// banc_web.cpp — les requêtes web (web_transport.cpp) contre un vrai serveur HTTP, celui de
// tests/serveur_web.py, sur l'interface locale : la bibliothèque libcurl du système, chargée pour de bon.
// Linux et macOS ; la branche Windows (WinHTTP) a son banc, contre un faux Windows.
//
//   g++ -std=c++17 -pthread -I resources tests/banc_web.cpp resources/web_transport.cpp -ldl -o banc
//   ./banc http://127.0.0.1:PORT [https://127.0.0.1:PORT]
#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "web_transport.h"

#include "banc_web_scenes.h"

static void scene_echec() {}

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::puts("usage : banc http://127.0.0.1:PORT [https://127.0.0.1:PORT]");
        return 2;
    }
    scenes::Moteur moteur;
    moteur.tls = argc > 2;
    moteur.connexions = true;
    moteur.compression = true;
    moteur.lenteur = 1500;   // libcurl regarde s'il doit abandonner une fois par seconde quand rien ne se passe
    scenes::outils();
    scenes::toutes(argv[1], argc > 2 ? argv[2] : "", moteur);
    {
        // Un proxy réglé dans l'environnement, et qui ne répond pas : une adresse de la machine même n'y passe
        // pas ; un client « sans proxy » non plus, quoi que dise l'environnement.
        ::setenv("http_proxy", "http://127.0.0.1:1", 1);
        ::setenv("HTTP_PROXY", "http://127.0.0.1:1", 1);
        ::setenv("no_proxy", "", 1);
        fl::web::ClientSettings reglages;
        reglages.agent = "Filaire-banc/0.36";
        const std::unique_ptr<fl::web::Client> ordinaire = fl::web::openClient(reglages);
        scenes::Recueil r;
        VERIFIE(!scenes::fais(*ordinaire, scenes::vers(std::string(argv[1]) + "/texte"), r).echec && r.tete.status == 200);
        reglages.direct = true;
        reglages.proxy = "127.0.0.1:1";
        const std::unique_ptr<fl::web::Client> direct = fl::web::openClient(reglages);
        scenes::Recueil s;
        VERIFIE(!scenes::fais(*direct, scenes::vers(std::string(argv[1]) + "/texte"), s).echec && s.tete.status == 200);
        // Un proxy donné au client, et qui ne répond pas : la machine même n'y passe toujours pas.
        reglages.direct = false;
        const std::unique_ptr<fl::web::Client> mandate = fl::web::openClient(reglages);
        scenes::Recueil t;
        VERIFIE(!scenes::fais(*mandate, scenes::vers(std::string(argv[1]) + "/texte"), t).echec && t.tete.status == 200);
        std::puts("proxy : ok");
    }
    std::printf("ok (%d vérifications)\n", g_checks.load());
    return 0;
}
