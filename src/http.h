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

// Un serveur écoute-t-il sur ce port de la boucle locale ? (connexion acceptée en moins d'une seconde)
bool portAnswers(int port);

}  // namespace fl
