// web_transport.h — les requêtes HTTP et HTTPS d'un programme (Filaire 0.36), sans programme externe.
//
// Le programme fait ses requêtes lui-même, par la bibliothèque HTTP du système :
//   - sous Windows, WinHTTP (winhttp.dll, qui fait partie de Windows) : ses connexions sécurisées, le proxy
//     et les certificats réglés sur la machine, les correctifs de Windows Update ;
//   - ailleurs, libcurl, la bibliothèque du système (libcurl.so.4), chargée pendant l'exécution : rien
//     n'est demandé à la compilation, et un programme qui ne fait pas de requête ne la charge pas.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_web.h s'en sert pour les blocs de
// la famille « Web ». Il n'inclut que la bibliothèque standard : les en-têtes du système (<windows.h>,
// <winhttp.h>) restent dans web_transport.cpp, compilé à part.
//
// Un client (Client) garde ce qui sert d'une requête à l'autre : les connexions restées ouvertes et, s'il
// le faut, les cookies. Plusieurs fils d'exécution peuvent s'en servir à la fois. Une requête dont le
// serveur répond 404 ou 500 a réussi : c'est sa réponse. Un échec (Failure) est une requête sans réponse :
// son message, en français, dit pourquoi, et finit par ce qu'en dit le système, entre parenthèses.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace fl::web {

struct Failure : std::runtime_error {
    enum class Kind {
        Other,
        Unavailable,   // la bibliothèque du système manque
        Address,       // l'adresse n'est pas une adresse http:// ou https:// correcte
        Resolve,       // le nom de l'hôte, ou du proxy, est inconnu
        Connect,       // rien ne répond à cette adresse
        Timeout,       // le délai a passé
        Certificate,   // le certificat du serveur n'est pas reconnu
        Secure,        // la connexion sécurisée ne s'établit pas
        Protocol,      // la réponse n'est pas du HTTP, ou la connexion a été coupée
        Redirects,     // trop de redirections, ou une redirection refusée
        Aborted,       // abandonnée à la demande de qui reçoit (Handler)
        Body,          // le corps de la requête ne se laisse pas lire, ou relire
    };
    Failure(Kind kind_, const std::string& message) : std::runtime_error(message), kind(kind_) {}
    Kind kind;
};

// Le corps d'une requête. Sa taille est connue d'avance, et il se relit depuis le début : une redirection
// peut le redemander.
class Body {
public:
    virtual ~Body() = default;
    virtual std::uint64_t size() const = 0;
    // Range au plus size octets dans data, et rend leur nombre ; zéro à la fin.
    virtual std::size_t read(char* data, std::size_t size) = 0;
    // Repart du début ; faux si ce n'est pas possible.
    virtual bool rewind() = 0;
    // S'il tient en mémoire d'un seul tenant : son premier octet ; nul sinon (un fichier, lu à mesure).
    virtual const char* data() const { return nullptr; }
};

struct Request {
    std::string method = "GET";
    // Absolue, http:// ou https://, déjà encodée : des caractères ASCII, ni espace ni caractère de contrôle.
    std::string url;
    std::vector<std::pair<std::string, std::string>> headers;
    Body* body = nullptr;      // nul : pas de corps
    bool verify = true;        // vérifie le certificat du serveur (https)
    bool follow = true;        // suit les redirections
    int maxRedirects = 10;
    int connectMs = 15000;     // le temps de joindre le serveur
    int totalMs = 30000;       // le temps de l'échange entier ; négatif : pas de limite d'ensemble, et alors…
    int silenceMs = 120000;    // … le temps que le serveur peut rester sans rien envoyer
};

struct Response {
    int status = 0;        // 200, 404…
    std::string reason;    // « OK », « Not Found » ; vide si le serveur n'en dit rien (HTTP/2)
    // Les en-têtes de la réponse finale, dans l'ordre reçu, les noms comme le serveur les écrit.
    std::vector<std::pair<std::string, std::string>> headers;
    std::string url;       // l'adresse qui a répondu, après les redirections
};

// Qui reçoit la réponse. Chacune de ses fonctions peut rendre faux, ou lever une exception, pour abandonner
// l'échange : perform lève alors Failure (Aborted), ou laisse passer l'exception.
class Handler {
public:
    virtual ~Handler() = default;
    // La réponse finale est là : son statut, ses en-têtes. Son corps suit. Appelée une fois, avant body.
    virtual bool head(const Response& response)
    {
        (void)response;
        return true;
    }
    // Un morceau du corps de la réponse, déjà décompressé.
    virtual bool body(const char* data, std::size_t size) = 0;
    // Appelée de temps à autre pendant l'échange : faux pour l'abandonner (une tâche priée de s'arrêter).
    virtual bool proceed() { return true; }
};

// Le proxy. Sans rien dire, c'est celui que le système a réglé (sous Windows, ses réglages de proxy ;
// ailleurs, les variables d'environnement http_proxy, https_proxy et no_proxy). Une adresse de la machine
// même (localhost, 127.0.0.1, [::1]) n'y passe jamais : un proxy ne saurait pas la joindre.
struct ClientSettings {
    bool cookies = false;   // garde les cookies que posent les serveurs, et les leur renvoie
    std::string proxy;      // « proxy.exemple.fr:8080 » ; vide : celui que le système a réglé
    bool direct = false;    // sans proxy du tout, quoi que le système ait réglé (proxy est alors ignoré)
    std::string agent;      // l'en-tête User-Agent des requêtes qui n'en donnent pas
};

class Client {
public:
    virtual ~Client() = default;
    // Fait la requête, et rend la réponse une fois son corps entièrement passé à handler.
    virtual Response perform(const Request& request, Handler& handler) = 0;
    // Ce qui fait les requêtes : « WinHTTP », « libcurl/8.5.0 OpenSSL/3.0.13 ».
    virtual std::string engine() const = 0;
};

// Lève Failure (Unavailable) si la bibliothèque du système manque.
std::unique_ptr<Client> openClient(const ClientSettings& settings);

// Les morceaux d'une adresse : « https://exemple.fr:8443/a/b?x=1 » donne secure, « exemple.fr », 8443 et
// « /a/b?x=1 ». Le port vaut 80 ou 443 s'il n'est pas écrit ; une adresse IPv6 garde ses crochets ; ce qui
// suit un « # » est retiré. Faux si ce n'est pas une adresse http:// ou https:// avec un hôte, ou si elle
// porte un nom d'utilisateur (« utilisateur@hôte »).
struct Address {
    bool secure = false;
    std::string host;
    int port = 0;
    std::string target;
};
bool splitAddress(const std::string& url, Address& out);

// Range une ligne d'en-tête dans une réponse : « HTTP/1.1 200 OK » commence une réponse neuve (son statut,
// sa raison, plus aucun en-tête), « Nom: valeur » lui ajoute un en-tête. Une ligne vide n'ajoute rien.
void addHeaderLine(Response& response, const std::string& line);

}  // namespace fl::web
