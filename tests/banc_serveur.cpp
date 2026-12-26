// banc_serveur.cpp — le serveur HTTP des programmes générés (fl_serve.h), seul, sans Filaire autour : un
// petit programme qui sert, et que le test interroge de l'extérieur (tests/test_web_serveur.py).
//
//   g++ -std=c++17 -pthread -I resources tests/banc_serveur.cpp resources/link_transport.cpp -o banc
//   ./banc <dossier à servir> <fichier à envoyer>     # écrit « port N », puis sert jusqu'à GET /arret
#include "fl_serve.h"

#include <cstdio>

using namespace flrt;

static const char* const ICI = "banc";

int main(int argc, char** argv)
{
    init_console();
    const std::string dossier = argc > 1 ? argv[1] : ".";
    const std::string fichier = argc > 2 ? argv[2] : "";
    int32_t port = 0;
    const WebServer serveur = web_serve(0, "local", port, ICI);
    std::printf("port %d\n%s\n", port, to_string(serveur).c_str());
    std::fflush(stdout);
    int attentes = 0;
    for (bool encore = true; encore;) {
        WebRequest requete;
        std::string methode, chemin, corps;
        try {
            if (web_wait_request(serveur, 200, requete, methode, chemin, corps, ICI)) {
                ++attentes;   // le délai a passé : personne n'a rien demandé
                continue;
            }
            if (chemin == "/bonjour") {
                web_reply(requete, "bonjour, été comme hiver", 200, "auto", ICI);
            } else if (chemin == "/page") {
                web_reply(requete, "  <html><body><h1>Banc</h1></body></html>", 200, "auto", ICI);
            } else if (chemin == "/json") {
                web_reply(requete, "{\"tension\": 12.4, \"unite\": \"V\"}", 200, "auto", ICI);
            } else if (chemin == "/echo") {
                std::string m, cible, client, hote, type;
                web_request_info(requete, m, cible, client, hote, type, ICI);
                bool a = false, b = false, c = false;
                const std::string voie = web_request_param(requete, "voie", "(aucune)", a, ICI);
                const std::string nom = web_request_param(requete, "nom", "(aucun)", b, ICI);
                const std::string essai = web_request_header(requete, "x-essai", c, ICI);
                const std::string json = "{\"methode\": " + http_detail::json_string(m) + ", \"cible\": " + http_detail::json_string(cible) +
                                         ", \"chemin\": " + http_detail::json_string(chemin) + ", \"hote\": " + http_detail::json_string(hote) +
                                         ", \"type\": " + http_detail::json_string(type) + ", \"voie\": " + http_detail::json_string(voie) +
                                         ", \"voie_presente\": " + (a ? "true" : "false") + ", \"nom\": " + http_detail::json_string(nom) +
                                         ", \"essai\": " + http_detail::json_string(essai) + ", \"essai_present\": " + (c ? "true" : "false") +
                                         ", \"client_local\": " + (client.rfind("127.0.0.1:", 0) == 0 ? "true" : "false") +
                                         ", \"taille\": " + std::to_string(corps.size()) + ", \"corps\": " + http_detail::json_string(corps.substr(0, 200)) + "}";
                web_reply(requete, json, 200, "json", ICI);
            } else if (chemin == "/cree") {
                web_reply_header(requete, "Location", "/mesures/42", ICI);
                web_reply_header(requete, "X-Banc", "un", ICI);
                web_reply_header(requete, "X-Banc", "deux", ICI);        // remplace le précédent
                web_reply_header(requete, "Set-Cookie", "a=1", ICI);
                web_reply_header(requete, "Set-Cookie", "b=2", ICI);     // celui-là se répète
                web_reply_header(requete, "X-Retire", "oui", ICI);
                web_reply_header(requete, "X-Retire", "", ICI);          // une valeur vide le retire
                web_reply(requete, "créé", 201, "text", ICI);
            } else if (chemin == "/vide") {
                web_reply(requete, "ce corps ne part pas", 204, "auto", ICI);
            } else if (chemin == "/type") {
                web_reply_header(requete, "Content-Type", "text/csv; charset=utf-8", ICI);
                web_reply(requete, "a;b\n1;2\n", 200, "auto", ICI);
            } else if (chemin == "/fichier") {
                web_reply_file(requete, fichier, ICI);
            } else if (chemin == "/absent") {
                const bool trouve = web_reply_file(requete, fichier + ".absent", ICI);
                if (trouve) std::puts("faute : fichier absent trouvé");
            } else if (chemin == "/oubli") {
                // pas de réponse : la requête la reçoit quand plus rien ne la désigne
            } else if (chemin == "/deux") {
                web_reply(requete, "une", 200, "text", ICI);
                web_reply(requete, "deux", 200, "text", ICI);   // lève une erreur
            } else if (chemin == "/statut") {
                bool la = false;
                web_reply(requete, "statut demandé", std::atoi(web_request_param(requete, "code", "200", la, ICI).c_str()), "text", ICI);
            } else if (chemin == "/lent") {
                wait_ms(300);
                web_reply(requete, "enfin", 200, "text", ICI);
            } else if (chemin == "/gros") {
                std::string tout(3000000, '\0');
                for (std::size_t i = 0; i < tout.size(); ++i) tout[i] = static_cast<char>(i % 251);
                web_reply(requete, tout, 200, "bytes", ICI);
            } else if (chemin == "/attentes") {
                web_reply(requete, std::to_string(attentes), 200, "text", ICI);
            } else if (chemin == "/arret") {
                web_reply(requete, "au revoir", 200, "text", ICI);
                encore = false;
            } else {
                web_reply_folder(requete, dossier, ICI);
            }
        } catch (const Error& e) {
            std::printf("erreur %d : %s\n", e.code, e.message.c_str());
            std::fflush(stdout);
        }
    }
    web_stop_serving(serveur);
    std::printf("%s\n", to_string(serveur).c_str());
    WebRequest jamais;
    std::string m, c, b;
    try {
        web_wait_request(serveur, 0, jamais, m, c, b, ICI);
    } catch (const Error& e) {
        std::printf("erreur %d : %s\n", e.code, e.message.c_str());
    }
    try {
        web_reply(jamais, "x", 200, "auto", ICI);
    } catch (const Error& e) {
        std::printf("erreur %d : %s\n", e.code, e.message.c_str());
    }
    std::puts("fin");
    return 0;
}
