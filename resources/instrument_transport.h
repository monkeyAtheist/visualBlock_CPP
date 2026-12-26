// instrument_transport.h — la liaison avec un instrument (Filaire 0.30).
//
// Trois façons de joindre un instrument :
//   - un port série : COM3 sous Windows, /dev/ttyUSB0 ailleurs (USB-série compris) ;
//   - une connexion TCP : le port 5025 des instruments SCPI en réseau, ou celui d'un module ;
//   - VISA, s'il est installé (NI-VISA, Keysight IO Libraries…) : USB, GPIB, réseau. Sa bibliothèque
//     est chargée à la demande, au premier usage : un programme qui ne s'en sert pas n'en dépend pas.
//
// Ce fichier ne connaît ni les profils d'instruments, ni le JSON, ni l'éditeur : la console de
// l'éditeur (src/instrument_console.cpp) et les programmes générés (fl_instrument.h) s'en servent
// tous deux. Il n'inclut que la bibliothèque standard : les en-têtes du système (<windows.h> et ses
// macros) restent dans instrument_transport.cpp, compilé à part.
//
// Une session n'est pas faite pour servir à deux fils d'exécution à la fois : qui la partage la
// garde par un verrou (fl_instrument_session.h, la console).
#pragma once

#include <cstddef>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace fl::instrument {

// Les réglages d'une liaison. Les valeurs par défaut conviennent à la plupart des instruments.
struct Config {
    std::string type;               // "serial", "tcp" ou "visa"
    std::string address;            // COM3, /dev/ttyUSB0 ; 192.168.1.20 ou un nom ; USB0::0x1AB1::…::INSTR
    int port = 5025;                // TCP : le port
    int baud = 115200;              // série : le débit, en bauds
    int bits = 8;                   // série : les bits de données, de 5 à 8
    int stop = 1;                   // série : les bits de stop, 1 ou 2
    std::string parity = "none";    // série : "none", "even" (paire) ou "odd" (impaire)
    std::string flow = "none";      // série : le contrôle de flux, "none", "rtscts" ou "xonxoff"
    bool dtr = true;                // série : la ligne DTR levée, comme le font la plupart des terminaux
    bool rts = true;                // série : la ligne RTS levée (sans objet en contrôle de flux matériel)
    int timeout = 3000;             // ms : le plus long silence admis au cours d'une opération
    std::string tx = "\n";          // la terminaison des commandes : "\n", "\r", "\r\n" ou rien
    std::string rx = "\n";          // celle des réponses ; rien : la fin de message de VISA
    bool skipEmpty = false;         // une ligne vide n'est pas une réponse (les acquittements du FY6900)
};

// L'instrument, pour les messages : « COM3 », « 192.168.1.20:5025 », « USB0::…::INSTR ».
std::string describe(const Config& config);

// Un délai dépassé : l'instrument ne répond pas, ou pas assez vite. La liaison reste ouverte ; la
// commande suivante attend d'abord, au plus le délai de la session, une réponse en retard, et la jette :
// elle ne passera pas pour la sienne.
struct Timeout : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// La liaison est rompue : câble ou adaptateur débranché, instrument éteint, connexion fermée par
// l'autre bout. La session ne peut plus servir.
struct Broken : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Les autres échecs (réglage refusé, port introuvable, réponse illisible) sont des std::runtime_error.
// Leurs messages, en français, sont faits pour être lus après « … : ».

class Session {
public:
    explicit Session(const Config& config);   // ouvre la liaison, ou lève une erreur
    ~Session();
    Session(const Session&) = delete;
    Session& operator=(const Session&) = delete;

    const Config& config() const;

    // Envoie des octets tels quels : la terminaison, s'il en faut une, en fait déjà partie.
    void write(const std::string& bytes);

    // Lit une réponse, jusqu'à sa terminaison comprise, ou jusqu'à la fin de message de VISA quand la
    // terminaison des réponses est vide. keepEmpty : une ligne vide compte même quand skipEmpty le
    // refuse (l'acquittement d'une écriture, sur un FY6900).
    std::string readLine(bool keepEmpty = false);

    // Lit un bloc binaire de la norme IEEE 488.2 et rend ses octets seuls : « #42048 » annonce
    // 2048 octets (4 chiffres pour dire la longueur) ; « #0 », des octets jusqu'à la terminaison. La
    // terminaison qui suit le bloc est lue et jetée.
    std::string readBlock();

    // Jette ce qui a été reçu et pas encore lu.
    void discardInput();

    // Remet la communication à zéro : effacement d'appareil de VISA (viClear), qui interrompt aussi une
    // réponse en cours ; pour le port série et le TCP, discardInput.
    void clear();

private:
    struct Impl;
    std::unique_ptr<Impl> p_;
};

// Les ports série du système, triés : COM1, COM3… ; /dev/ttyUSB0, /dev/serial/by-id/…
std::vector<std::string> serialPorts();

// Les ressources que voit VISA : USB0::…::INSTR, GPIB0::12::INSTR, ASRL3::INSTR… Lève une erreur si
// VISA n'est pas installé.
std::vector<std::string> visaResources();

}  // namespace fl::instrument
