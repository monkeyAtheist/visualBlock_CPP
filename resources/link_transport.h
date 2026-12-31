// link_transport.h — les liaisons d'un programme (Filaire 0.35, 0.36) : port série, TCP, UDP, pipes nommés,
// programmes lancés.
//
// Quatre sortes d'objets :
//   - un flux (Stream) : des octets dans les deux sens, avec quelqu'un à l'autre bout. Un port série,
//     une connexion TCP, un pipe nommé, un programme lancé dont on tient l'entrée et la sortie (ses
//     pipes anonymes) ;
//   - une écoute (Listener) : un port TCP ou un pipe nommé où des clients se présentent ; chaque
//     connexion acceptée est un flux ;
//   - un socket UDP (Datagrams) : des datagrammes envoyés à une adresse, reçus de n'importe qui.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_link.h s'en sert pour les blocs de
// la famille « Liaisons ». Il n'inclut que la bibliothèque standard : les en-têtes du système (<windows.h>
// et ses macros) restent dans link_transport.cpp, compilé à part.
//
// Les attentes. Chaque opération qui peut attendre reçoit un délai en millisecondes : zéro, elle n'attend
// pas ; négatif, elle attend sans limite. Aucune n'échoue parce que le délai passe : elle rend zéro octet,
// faux, ou un pointeur nul, et rien n'est perdu : l'appel suivant reprend où celui-ci s'est arrêté. Qui
// veut pouvoir renoncer en cours de route (une tâche priée de s'arrêter, une liaison qu'on ferme
// d'ailleurs) attend donc par tranches courtes : c'est ce que fait fl_link.h.
//
// Les fils d'exécution. Un flux sert à deux fils à la fois, pas plus : un qui reçoit, un qui envoie. Fermer
// (détruire) un flux pendant qu'un autre fil s'en sert n'est pas permis : fl_link.h l'empêche.
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit après « … : ».
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace fl::link {

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Le programme à lancer n'existe pas sur cette machine (0.36) : qui l'attrape peut dire comment l'installer.
struct Missing : Failure {
    using Failure::Failure;
};

class Stream {
public:
    virtual ~Stream() = default;

    // Reçoit au plus size octets, en attendant le premier au plus ms. Rend leur nombre. Zéro : rien n'est
    // arrivé dans le délai ; ou bien, closed mis à vrai, l'autre bout a fermé et plus rien ne viendra.
    virtual std::size_t receive(char* data, std::size_t size, int ms, bool& closed) = 0;
    // Confie des octets au système, au plus size, en attendant au plus ms qu'il puisse en prendre. Rend le
    // nombre pris : zéro si rien n'a pu l'être dans le délai. Lève Failure si l'autre bout n'est plus là.
    virtual std::size_t send(const char* data, std::size_t size, int ms) = 0;
    // Attend au plus ms que le système ait pris en charge tout ce que send a rendu : sorti du port série,
    // rangé dans le tampon du pipe ou de la connexion. Faux si le délai passe avant (l'autre bout ne lit
    // pas, le contrôle de flux retient l'émission) : ce qui attend n'est pas perdu, et partira dès que possible.
    virtual bool flush(int ms)
    {
        (void)ms;
        return true;
    }
    // Les octets arrivés que receive n'a pas encore rendus ; zéro si le système ne sait pas le dire.
    virtual std::size_t pending() { return 0; }
    // Jette ce qui est arrivé et n'a pas été lu, sans attendre.
    virtual void discard() {}
    // Finit l'émission : l'autre bout lit la fin du flux, la réception reste ouverte. Faux là où cela
    // n'existe pas : un port série, un pipe nommé de Windows.
    virtual bool finish() { return false; }

    // « COM3 à 115200 bauds », « 192.168.1.20:5025 », « le pipe « mesures » », « le programme « sort » ».
    virtual std::string name() const = 0;
    // Les deux bouts d'une connexion TCP : « 192.168.1.10:51234 ». Vide ailleurs.
    virtual std::string local() const { return std::string(); }
    virtual std::string remote() const { return std::string(); }
    // Le socket du système, que waitAny surveille ; -1 : ce flux n'en a pas.
    virtual std::intptr_t socket() const { return -1; }

    // --- Port série ---
    virtual bool serial() const { return false; }
    // Lève ou baisse les lignes DTR et RTS (RTS reste au système en contrôle de flux matériel).
    virtual void setLines(bool dtr, bool rts);
    // L'état des lignes que tient l'autre bout : CTS, DSR, DCD (porteuse), RI (sonnerie).
    virtual void lines(bool& cts, bool& dsr, bool& dcd, bool& ri);
    // Tient la ligne d'émission à l'état « break » pendant ms millisecondes.
    virtual void sendBreak(int ms);

    // --- Programme lancé ---
    virtual bool process() const { return false; }
    // Attend au plus ms que le programme finisse ; vrai s'il a fini, et code reçoit alors son code de sortie.
    virtual bool exited(int ms, int& code);
    // Arrête le programme, et ce qu'il a lancé là où le système sait le faire (Windows). Ailleurs, il reçoit
    // SIGTERM, qu'un programme peut ignorer : un second appel envoie SIGKILL.
    virtual void terminate();
};

// Les réglages d'un port série. Les valeurs par défaut sont les plus courantes : 115200 bauds, 8N1.
struct SerialSettings {
    std::string port;               // COM3, \\.\COM12 ; /dev/ttyUSB0
    int baud = 115200;
    int bits = 8;                   // de 5 à 8
    int stop = 1;                   // 1 ou 2
    std::string parity = "none";    // "none", "even" (paire), "odd" (impaire)
    std::string flow = "none";      // "none", "rtscts" (matériel), "xonxoff" (logiciel)
    bool dtr = true;                // la ligne DTR levée à l'ouverture, comme le font les terminaux
    bool rts = true;                // la ligne RTS levée (sans objet en contrôle de flux matériel)
};

std::unique_ptr<Stream> openSerial(const SerialSettings& settings);

// Les ports série du système, triés : COM1, COM3… ; /dev/ttyUSB0, /dev/serial/by-id/…
std::vector<std::string> serialPorts();

// Se connecte en TCP, en attendant au plus ms (négatif : aussi longtemps que le système insiste). Lève
// Failure si rien ne répond, ou si la connexion est refusée.
std::unique_ptr<Stream> connectTcp(const std::string& host, int port, int ms);

class Listener {
public:
    virtual ~Listener() = default;
    // Attend au plus ms qu'un client se présente ; nul si aucun n'est venu.
    virtual std::unique_ptr<Stream> accept(int ms) = 0;
    // « le port 5025 », « le pipe « mesures » ».
    virtual std::string name() const = 0;
    // Le port TCP écouté (celui que le système a choisi, s'il a été demandé à zéro) ; zéro pour un pipe.
    virtual int port() const { return 0; }
    // Comme Stream::socket.
    virtual std::intptr_t socket() const { return -1; }
};

// Écoute un port TCP. address vide : sur toutes les interfaces ; « 127.0.0.1 » : cette machine seulement.
// port zéro : un port libre, que le système choisit (voir Listener::port).
std::unique_ptr<Listener> listenTcp(const std::string& address, int port);

// Un pipe nommé : un canal local, dans les deux sens, entre un serveur qui le crée et les clients qui
// l'ouvrent, chacun ayant sa conversation avec le serveur. Sous Windows, \\.\pipe\<nom> ; ailleurs, une
// socket locale (Unix) au chemin <nom> s'il contient un « / », sinon /tmp/<nom> : elle a le même
// comportement, ce qu'une FIFO n'a pas (un seul sens, et les clients mêlés). Le serveur ne sert que sa
// machine, et, sous Windows, que les programmes du même utilisateur.
std::unique_ptr<Listener> listenPipe(const std::string& name);
// Ouvre le pipe d'un serveur, en attendant au plus ms qu'il existe et qu'il soit libre ; nul sinon.
std::unique_ptr<Stream> openPipe(const std::string& name, int ms);

// Lance un programme et tient son entrée et sa sortie standard (ses pipes anonymes) : send écrit sur son
// entrée, receive lit sa sortie, finish ferme son entrée. Détruire le flux ferme les pipes, sans arrêter
// le programme.
//
// Deux façons de dire quoi lancer. Une commande (command) passe par l'interpréteur du système (cmd.exe /c,
// /bin/sh -c), comme « Exécuter une commande » : il y lit les espaces, les guillemets, les redirections.
// Un programme et ses arguments (program, arguments ; 0.36) se lancent sans interpréteur : chaque argument
// arrive au programme tel quel, quoi qu'il contienne. program est un chemin, ou un nom que le système
// cherche comme il cherche une commande (les dossiers de PATH ; sous Windows, d'abord le dossier de
// l'exécutable, le dossier courant et ceux du système). Un fichier .bat ou .cmd ne se lance pas ainsi :
// c'est cmd.exe qui les lit, avec ses propres règles.
struct ProcessSettings {
    std::string command;
    std::string program;
    std::vector<std::string> arguments;
    bool mergeErrors = false;   // sa sortie d'erreur jointe à sa sortie ; sinon elle va où va celle du programme
    std::string errorsPath;     // ou bien (0.36) ajoutée à ce fichier, créé s'il n'existe pas
    std::string directory;      // son dossier de travail ; vide : celui du programme
    // Des variables d'environnement pour lui seul (0.36), en plus de celles du programme : nom, valeur.
    // Une valeur vide retire la variable.
    std::vector<std::pair<std::string, std::string>> environment;
};

// Lève Missing si le programme à lancer est introuvable, Failure pour tout autre échec.
std::unique_ptr<Stream> startProcess(const ProcessSettings& settings);

// Attend au plus ms (négatif : sans limite) qu'un client se présente à l'écoute, ou que l'un de ces flux
// ait de quoi lire : des octets, ou la fermeture de l'autre bout (0.36). ready reçoit, pour chaque flux,
// s'il est prêt ; rend vrai si un client attend. L'attente porte sur une écoute TCP et des connexions TCP ;
// tout autre flux est dit prêt sans attendre, et une écoute d'une autre sorte n'est pas regardée. listener
// peut être nul.
bool waitAny(Listener* listener, const std::vector<Stream*>& streams, std::vector<bool>& ready, int ms);

// Finit l'émission d'une réponse dont l'autre bout sait la longueur ; sent : tout ce qu'on lui a envoyé. Sur certains
// postes Windows, la fin d'un long envoi se perd quand la fermeture la suit de trop près, même entre deux programmes de la
// machine : l'autre bout l'attend, et vingt secondes plus tard sa connexion est coupée. Or il ferme de lui-même quand il a
// tout lu : après plus de 32 Ko, c'est lui qu'on attend d'abord, deux secondes au plus.
void finishOnceRead(Stream& stream, std::size_t sent);

// Un socket UDP (IPv4).
struct UdpSettings {
    int port = 0;               // le port local ; zéro : un port libre, que le système choisit
    std::string address;        // l'interface locale ; vide : toutes
    bool broadcast = false;     // autorise l'envoi à une adresse de diffusion (255.255.255.255, 192.168.1.255)
    bool reuse = false;         // plusieurs programmes sur le même port : les récepteurs d'un même groupe
    int ttl = 1;                // le nombre de routeurs que franchit un envoi à un groupe ; 1 : le réseau local
};

class Datagrams {
public:
    virtual ~Datagrams() = default;
    // Envoie un datagramme. Lève Failure s'il est trop long (65 507 octets au plus) ou si l'adresse est inconnue.
    virtual void sendTo(const std::string& host, int port, const char* data, std::size_t size) = 0;
    // Attend au plus ms un datagramme ; faux si aucun n'est venu. host et port disent d'où il vient.
    virtual bool receive(std::string& data, std::string& host, int& port, int ms) = 0;
    // Rejoint, ou quitte, un groupe de diffusion (multicast) : 239.1.2.3. via : l'adresse de l'interface
    // par où l'écouter ; vide, celle du socket, ou à défaut celle que le système choisit.
    virtual void join(const std::string& group, const std::string& via) = 0;
    virtual void leave(const std::string& group, const std::string& via) = 0;
    virtual int port() const = 0;           // le port local
    virtual std::string name() const = 0;   // « le port UDP 5005 »
};

std::unique_ptr<Datagrams> openUdp(const UdpSettings& settings);

}  // namespace fl::link
