// wifi_transport.h — le Wi-Fi d'un programme (Filaire 0.53) : les interfaces, les réseaux visibles, le réseau connecté,
// et les calculs du RSSI (puissance, lissage, distance, position).
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_wifi.h s'en sert pour les blocs de la famille
// « Wi-Fi ». Il n'inclut que la bibliothèque standard : les calculs et la lecture des trames sont dans wifi_calc.cpp, le
// système dans wifi_transport.cpp (Native Wifi sous Windows, nl80211 sous Linux), compilés à part ; <windows.h> et ses
// macros ne sortent pas de ce dernier.
//
// Le RSSI est la puissance reçue d'un point d'accès, en dBm : 0 dBm vaut un milliwatt, −30 dBm un microwatt ; un réseau
// proche donne −30 à −50 dBm, un réseau lointain −80 à −90.
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit tel quel.
#pragma once

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace fl::wifi {

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Ce que ce système n'offre pas : le Wi-Fi ailleurs que sous Windows et Linux.
struct Unsupported : Failure {
    using Failure::Failure;
};

// Un point d'accès vu par un balayage (un BSS). Un même réseau, un même nom, en a souvent plusieurs : une box et ses
// répéteurs, ses bandes de 2,4 et 5 GHz.
struct Network {
    std::string name;             // le SSID, en UTF-8 ; vide pour un réseau caché
    std::string bssid;            // « 3c:a6:2f:12:34:56 »
    double rssi = 0;              // dBm ; NaN si le pilote ne le dit pas
    std::int32_t frequency = 0;   // MHz
    std::int32_t channel = 0;     // 0 si la fréquence n'est d'aucune bande connue
    std::string band;             // « 2,4 GHz », « 5 GHz », « 6 GHz », « 60 GHz » ; vide sinon
    std::string security;         // « ouvert », « WEP », « WPA2 », « WPA2/WPA3 », « WPA3 », « WPA2-Entreprise »…
    double age = 0;               // secondes depuis sa dernière trame reçue
};

// Le réseau auquel une interface est connectée.
struct Connection {
    bool connected = false;
    Network network;   // son point d'accès, quand connected
    double rate = 0;   // le débit d'émission, en Mbit/s ; 0 s'il n'est pas connu
};

// ------------------------------------------------------------------------------------------------------------------
// Le système (wifi_transport.cpp)
// ------------------------------------------------------------------------------------------------------------------

// Les interfaces Wi-Fi, par leur nom : sous Windows, celui du gestionnaire de périphériques (« Intel(R) Wi-Fi 6 AX201
// 160MHz ») ; sous Linux, celui du noyau (« wlan0 », « wlp2s0 »). Vide s'il n'y en a aucune (ni carte, ni pilote, ni
// service), et ailleurs que sous Windows et Linux, où scan et connection lèvent Unsupported.
std::vector<std::string> interfaces();

// Les réseaux visibles de l'interface désignée (vide : la première ; un numéro dans l'ordre d'interfaces() ; son nom ou
// une partie de son nom), du plus fort au plus faible. fresh : un nouveau balayage d'abord, attendu jusqu'à sa fin
// (quelques secondes ; 10 au plus) ; sinon, ce que le système a vu en dernier. Sous Linux, un balayage demande les
// droits d'administrateur : sans eux, les réseaux que le système a vus récemment (leur âge le dit).
std::vector<Network> scan(const std::string& interfaceName, bool fresh);

// Le réseau auquel l'interface désignée est connectée ; connected faux si elle ne l'est à aucun.
Connection connection(const std::string& interfaceName);

// ------------------------------------------------------------------------------------------------------------------
// Les trames et les canaux (wifi_calc.cpp), communs aux deux systèmes
// ------------------------------------------------------------------------------------------------------------------

// Un SSID (32 octets au plus) en texte : l'UTF-8 tel quel, un octet qui n'en est pas, ou un caractère de commande,
// écrit \xNN ; tout à zéro (un réseau caché) : vide.
std::string ssidText(const std::uint8_t* bytes, std::size_t size);
// « 3c:a6:2f:12:34:56 ».
std::string bssidText(const std::uint8_t* mac);
// Un BSSID écrit « 3C-A6-2F-12-34-56 », « 3ca62f123456 » ou « 3c:a6:2f:12:34:56 », ramené à la dernière forme ; vide si
// le texte n'en est pas un.
std::string normalBssid(const std::string& text);
// Le SSID des éléments d'information d'une trame (l'élément 0) ; faux s'il n'y en a pas.
bool ieSsid(const std::uint8_t* ies, std::size_t size, std::string& name);
// La sécurité qu'annoncent les éléments RSN (48) et WPA (221, 00:50:F2:01) ; sans eux, « WEP » si la trame dit le réseau
// protégé (privacy), « ouvert » sinon.
std::string ieSecurity(const std::uint8_t* ies, std::size_t size, bool privacy);
// Le canal et la bande d'une fréquence en MHz : 2412 → 1, « 2,4 GHz » ; 5180 → 36, « 5 GHz » ; 5955 → 1, « 6 GHz ».
std::int32_t channelOf(std::int32_t mhz);
std::string bandOf(std::int32_t mhz);
// L'interface désignée parmi celles-ci (voir scan) ; Failure si aucune ne convient, ou s'il n'y en a pas.
std::size_t pick(const std::vector<std::string>& names, const std::string& wanted);
// Du plus fort au plus faible (un RSSI inconnu à la fin), puis par nom et par BSSID.
void sortNetworks(std::vector<Network>& networks);

// ------------------------------------------------------------------------------------------------------------------
// Les calculs du RSSI (wifi_calc.cpp)
// ------------------------------------------------------------------------------------------------------------------

// 10^(dBm/10) et 10·log₁₀(mW) : −30 dBm vaut 0,001 mW ; 0 mW vaut −∞ dBm.
double dbmToMw(double dbm);
double mwToDbm(double mw);

// Le lissage d'une suite de mesures, en dBm : la moyenne exponentielle (α = 2/(N + 1), comme une moyenne glissante de N
// mesures), la moyenne glissante des N dernières, ou leur médiane, qui ignore les mesures aberrantes. Une mesure NaN (un
// réseau qu'un balayage n'a pas vu) est sautée : le lissé garde sa valeur.
enum class Smoothing { Exponential, Mean, Median };
// « exponentielle », « moyenne glissante », « médiane glissante » ; Failure pour un autre nom.
Smoothing smoothingOfName(const std::string& name);
std::vector<double> smooth(const std::vector<double>& rssi, Smoothing method, std::int64_t window);
// Un pas de la moyenne exponentielle : le lissé précédent (NaN au départ), la nouvelle mesure, la fenêtre N.
double smoothStep(double previous, double measure, std::int64_t window);

// Le modèle log-distance : RSSI(d) = RSSI(1 m) − 10·n·log₁₀(d), d en mètres ; n vaut 2 en espace libre, de 2,5 à 4 dans
// un bâtiment. La distance d'un RSSI, et le RSSI attendu à une distance. Failure si n n'est pas positif.
double distanceOf(double rssi, double rssiAt1m, double exponent);
double rssiAtDistance(double distance, double rssiAt1m, double exponent);

// Le modèle ajusté à des mesures faites à des distances connues (moindres carrés sur log₁₀ d) : le RSSI à 1 m,
// l'exposant, et l'écart type des mesures autour du modèle, en dB. Les paires dont le RSSI est NaN sont sautées.
struct Model {
    double rssiAt1m = 0;
    double exponent = 0;
    double sigma = 0;
    std::size_t used = 0;   // les paires retenues
};
Model calibrate(const std::vector<double>& distances, const std::vector<double>& rssi);

// La position qui s'accorde le mieux aux distances de trois points d'accès ou plus, de positions connues (moindres
// carrés sur les écarts de distance) ; residual : l'écart quadratique moyen entre les distances données et celles de la
// position trouvée. Une distance NaN fait écarter son point d'accès. Failure s'il en reste moins de trois, ou s'ils
// sont alignés (la position aurait deux solutions).
struct Position {
    double x = 0;
    double y = 0;
    double residual = 0;
};
Position trilaterate(const std::vector<double>& x, const std::vector<double>& y, const std::vector<double>& distances);

}  // namespace fl::wifi
