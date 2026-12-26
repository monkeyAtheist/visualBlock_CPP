// http.h — serveur HTTP/1.1 minimal, réservé à la boucle locale (127.0.0.1).
// Une connexion = une requête = un thread ; largement suffisant pour une interface locale.
#pragma once

#include <atomic>
#include <functional>
#include <map>
#include <string>

namespace fl {

struct HttpRequest {
    std::string method;                           // "GET", "POST"…
    std::string path;                             // décodé, sans la chaîne de requête
    std::map<std::string, std::string> query;     // paramètres décodés
    std::map<std::string, std::string> headers;   // noms en minuscules
    std::string body;

    std::string header(const std::string& lowerName) const;
    std::string param(const std::string& name) const;
};

struct HttpResponse {
    int status = 200;
    std::string contentType = "application/json; charset=utf-8";
    std::string body;
};

using HttpHandler = std::function<void(const HttpRequest&, HttpResponse&)>;

class HttpServer {
public:
    HttpServer();
    ~HttpServer();
    HttpServer(const HttpServer&) = delete;
    HttpServer& operator=(const HttpServer&) = delete;

    // Écoute sur 127.0.0.1. Si le port est pris, essaie les suivants (jusqu'à port + 20).
    bool listen(int port, std::string& err);
    int port() const { return port_; }
    // Boucle d'acceptation ; rend la main quand stop() a été appelée, ou si l'écoute échoue.
    void serve(const HttpHandler& handler);
    // Arrête la boucle d'acceptation (depuis un autre thread) ; les requêtes en cours finissent.
    void stop() { stopping_ = true; }

private:
    void handleConnection(long long client);

    long long socket_ = -1;
    int port_ = 0;
    std::atomic<bool> stopping_{false};
    HttpHandler handler_;
};

// Lance f dans un fil détaché, qui ne commence qu'une fois détaché (0.62). Sous Windows, les fils de MinGW-w64 (winpthreads,
// jusqu'à son correctif d'octobre 2026) recyclent la fiche d'un fil que l'on détache alors qu'il a déjà fini, pendant que ce
// fil la tient encore : le fil créé juste après peut alors ne jamais exécuter sa fonction, ou planter l'outil. Un fil qui
// n'a pas commencé n'a pas fini : cette porte ne fait rien d'autre. Le serveur lance ainsi le fil de chaque connexion, et
// la fenêtre de l'outil (app.cpp) celui qui attend la fin du navigateur. Si le système refuse un fil de plus,
// std::system_error, comme std::thread.
void launchDetached(std::function<void()> f);

// Un serveur écoute-t-il sur ce port de la boucle locale ? (connexion acceptée en moins d'une seconde)
bool portAnswers(int port);

// Une requête HTTP à un serveur de cette machine (0.59 : celui d'un programme exécuté depuis sa face-avant), qui ferme la
// connexion après sa réponse. Attend la réponse au plus « seconds ». Faux si le serveur ne se joint pas, ou si sa réponse
// n'arrive pas entière ; sinon status et body reçoivent son statut et son corps.
bool localRequest(int port, const std::string& method, const std::string& target, const std::string& body, int seconds, int& status,
                  std::string& response);

}  // namespace fl
