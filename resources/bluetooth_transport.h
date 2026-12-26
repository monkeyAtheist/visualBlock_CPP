// bluetooth_transport.h — le Bluetooth d'un programme (Filaire 0.54) : les adaptateurs, les appareils visibles,
// classiques et BLE, le RSSI d'un appareil mesuré sur une durée, les annonces BLE, et ce qui se lit dans une annonce
// (un iBeacon, la catégorie d'un appareil). Depuis la 0.58, la connexion à un appareil BLE et ses caractéristiques
// (le GATT) : les lire, les écrire, recevoir leurs notifications, et deux mesures standard (la fréquence cardiaque, le
// nombre IEEE 11073).
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_bluetooth.h s'en sert pour les blocs de la
// famille « Bluetooth ». Il n'inclut que la bibliothèque standard : les calculs, la lecture des annonces et le protocole
// D-Bus sont dans bluetooth_calc.cpp, le système dans bluetooth_transport.cpp (BlueZ par le bus système D-Bus sous Linux ;
// l'API Bluetooth de Windows pour les appareils classiques et WinRT pour le BLE), compilés à part ; <windows.h> et ses
// macros ne sortent pas de ce dernier.
//
// Le RSSI est la puissance reçue d'un appareil, en dBm, comme pour le Wi-Fi : −40 dBm tout près, −90 à la limite. Les
// calculs du RSSI (lissage, distance, position) sont ceux du Wi-Fi (wifi_transport.h).
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit tel quel.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace fl::bt {

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Ce que ce système n'offre pas : le Bluetooth ailleurs que sous Windows et Linux.
struct Unsupported : Failure {
    using Failure::Failure;
};

// Un adaptateur Bluetooth du PC.
struct Adapter {
    std::string name;      // sous Linux, celui du noyau (« hci0 ») ; sous Windows, celui de la radio (souvent celui du PC)
    std::string address;   // « 00:1A:7D:DA:71:13 »
};

// Un appareil vu pendant une recherche.
struct Device {
    std::string name;                  // vide si l'appareil ne l'a pas dit
    std::string address;               // « AA:BB:CC:DD:EE:FF »
    double rssi = 0;                   // dBm ; NaN s'il n'a pas été mesuré (connecté, ou classique sous Windows)
    bool classic = false;              // vu en Bluetooth classique (BR/EDR)
    bool le = false;                   // vu en BLE
    std::uint32_t deviceClass = 0;     // la classe d'un appareil classique (24 bits) ; 0 inconnue
    std::int32_t appearance = -1;      // l'apparence d'un appareil BLE (16 bits) ; −1 inconnue
    double txPower = 0;                // dBm ; NaN si l'appareil ne la dit pas
};

// Une annonce BLE reçue (sous Linux, un changement que BlueZ en signale : voir listen).
struct Advert {
    double time = 0;            // secondes depuis le début de l'écoute
    std::string address;        // « AA:BB:CC:DD:EE:FF »
    std::string name;           // le dernier nom connu de l'appareil ; vide s'il ne l'a jamais dit
    double rssi = 0;            // dBm ; NaN inconnu
    double txPower = 0;         // dBm ; NaN si l'annonce ne la dit pas
    std::string manufacturer;   // « 4c000215… » : l'identifiant du fabricant (2 octets, le poids faible d'abord), puis ses
                                // données, en hexadécimal ; plusieurs séparées par « ; » ; vide s'il n'y en a pas
    std::string serviceData;    // « 0000feaa-0000-1000-8000-00805f9b34fb=10f8… » ; plusieurs séparées par « ; »
    std::string uuids;          // les UUID des services annoncés, séparés par « ; »
};

// Une mesure du RSSI d'un appareil.
struct Sample {
    double time = 0;   // secondes depuis le début de la mesure
    double rssi = 0;   // dBm
};

// Ce qu'une recherche écoute : les deux, le Bluetooth classique seul (BR/EDR), le BLE seul.
enum class Transport { All, Classic, Le };

// ------------------------------------------------------------------------------------------------------------------
// Le système (bluetooth_transport.cpp)
// ------------------------------------------------------------------------------------------------------------------

// Les adaptateurs du PC ; vide s'il n'y en a aucun (ou, sous Linux, si BlueZ n'est pas lancé : il le dit plutôt par
// Failure). Ailleurs que sous Windows et Linux, vide ; les autres fonctions y lèvent Unsupported.
std::vector<Adapter> adapters();

// Les appareils vus pendant `seconds` secondes par l'adaptateur désigné (vide : le premier ; un numéro dans l'ordre de
// adapters() ; son nom ou son adresse), du plus fort au plus faible ; un appareil connecté compte, son RSSI NaN.
std::vector<Device> scan(const std::string& adapter, double seconds, Transport transport);

// Le RSSI d'un appareil, désigné par son adresse ou par son nom, mesuré pendant `seconds` secondes : chaque mesure et
// son instant. Vide (et name, address vides) si l'appareil n'a pas été vu.
struct Measure {
    std::string name;
    std::string address;
    std::vector<Sample> samples;
};
Measure measure(const std::string& adapter, const std::string& device, double seconds);

// Les annonces BLE reçues pendant `seconds` secondes, de tous les appareils ou du seul appareil désigné (adresse ou
// nom), dans l'ordre où elles arrivent. Sous Linux, BlueZ ne rapporte pas chaque annonce : une annonce dont rien ne
// change (ni le RSSI, ni les données) n'est pas signalée ; les données du fabricant et de service le sont à chaque
// annonce (le filtre DuplicateData).
std::vector<Advert> listen(const std::string& adapter, double seconds, const std::string& device);

// ------------------------------------------------------------------------------------------------------------------
// La connexion à un appareil BLE et ses caractéristiques (le GATT, 0.58) : le système (bluetooth_transport.cpp)
// ------------------------------------------------------------------------------------------------------------------

// Les propriétés d'une caractéristique : les bits que le GATT leur donne.
enum : std::uint32_t {
    kPropBroadcast = 0x01,
    kPropRead = 0x02,
    kPropWriteWithoutResponse = 0x04,
    kPropWrite = 0x08,
    kPropNotify = 0x10,
    kPropIndicate = 0x20,
    kPropSignedWrite = 0x40,
    kPropExtended = 0x80
};

// Une caractéristique d'un appareil connecté.
struct Characteristic {
    std::string service;            // l'UUID de son service (128 bits, en minuscules)
    std::string uuid;               // le sien
    std::uint32_t properties = 0;   // kProp…
};

// Les valeurs reçues d'une caractéristique (notifications ou indications) attendent au plus ce nombre ; au-delà, la plus
// ancienne se perd.
constexpr std::size_t kMaxWaiting = 10000;

// Le plus long qu'une lecture, une écriture ou un abonnement attend l'appareil, en millisecondes.
constexpr int kGattTimeoutMs = 30000;

// Une connexion à un appareil BLE, ouverte par connect(), fermée par close() ou par sa destruction. Une opération à la
// fois : fl_bluetooth.h les garde d'un verrou. Une fois l'appareil perdu (hors de portée, éteint, ou déconnecté par
// lui-même), chaque opération lève Failure : il faut se reconnecter.
class Gatt {
public:
    Gatt() = default;
    Gatt(const Gatt&) = delete;
    Gatt& operator=(const Gatt&) = delete;
    virtual ~Gatt() = default;

    // Son nom (vide s'il n'en dit pas), son adresse (« AA:BB:CC:DD:EE:FF »).
    const std::string& name() const { return name_; }
    const std::string& address() const { return address_; }
    // Ses caractéristiques, rangées par service puis dans l'ordre de l'appareil.
    const std::vector<Characteristic>& characteristics() const { return chars_; }

    // La valeur d'une caractéristique (son rang dans characteristics()), lue sur l'appareil, jamais dans un cache.
    virtual std::vector<std::uint8_t> read(std::size_t index) = 0;
    // L'écrit, avec la réponse de l'appareil (qui confirme), ou sans (plus rapide, sans confirmation).
    virtual void write(std::size_t index, const std::vector<std::uint8_t>& value, bool withResponse) = 0;
    // Active (ou arrête) ses notifications ; ses indications si elle n'a que celles-ci.
    virtual void notify(std::size_t index, bool on) = 0;
    // La plus ancienne valeur reçue de cette caractéristique et pas encore rendue, attendue au plus `ms` millisecondes
    // (0 : sans attendre) ; faux si aucune n'arrive. Failure si ses notifications ne sont pas activées et qu'aucune
    // valeur n'attend, ou si l'appareil est perdu et qu'aucune valeur n'attend.
    virtual bool next(std::size_t index, int ms, std::vector<std::uint8_t>& value) = 0;
    // Se déconnecte : les notifications s'arrêtent, l'appareil est rendu (rien si c'est déjà fait). Un appareil déjà
    // connecté avant connect() (par le système, par un autre programme) le reste.
    virtual void close() = 0;

protected:
    std::string name_, address_;
    std::vector<Characteristic> chars_;
};

// Se connecte à l'appareil désigné (son adresse, ou son nom : cherché d'abord par une recherche BLE s'il n'est pas
// connu), par l'adaptateur désigné (comme pour scan), en au plus `seconds` secondes, et lit ses services et ses
// caractéristiques. Failure s'il ne répond pas à temps.
std::unique_ptr<Gatt> connect(const std::string& adapter, const std::string& device, double seconds);

// ------------------------------------------------------------------------------------------------------------------
// Les adresses, les annonces, les catégories (bluetooth_calc.cpp), communs aux deux systèmes
// ------------------------------------------------------------------------------------------------------------------

// « AA:BB:CC:DD:EE:FF » des 48 bits de poids faible (l'octet de poids fort d'abord, comme on l'écrit).
std::string addressText(std::uint64_t address);
// Une adresse écrite « aa:bb:cc:dd:ee:ff », « AA-BB-CC-DD-EE-FF » ou « aabbccddeeff », ramenée à la forme
// « AA:BB:CC:DD:EE:FF » ; vide si le texte n'en est pas une.
std::string normalAddress(const std::string& text);
// La valeur d'une adresse normale (normalAddress), ses 48 bits.
std::uint64_t addressValue(const std::string& normal);

// L'hexadécimal en minuscules, et sa relecture (des chiffres par paires, espaces et deux-points permis entre elles) ;
// faux si le texte n'en est pas.
std::string hexText(const std::uint8_t* bytes, std::size_t size);
bool hexBytes(const std::string& text, std::vector<std::uint8_t>& bytes);

// Un UUID de 16 ou 32 bits complété par l'UUID de base du Bluetooth (« 0000180f-0000-1000-8000-00805f9b34fb »), ou de
// 128 bits tel qu'une annonce l'écrit (16 octets, le poids faible d'abord) ; en minuscules, comme BlueZ.
std::string uuidOf16(std::uint16_t value);
std::string uuidOf32(std::uint32_t value);
std::string uuidOf128(const std::uint8_t* littleEndian);

// Ce que disent les structures d'une annonce (le « Advertising Data » du Bluetooth : longueur, type, données).
struct AdFields {
    bool hasFlags = false;
    std::uint8_t flags = 0;
    std::string name;                                             // le nom complet, sinon le nom abrégé
    bool shortName = false;                                       // seul le nom abrégé (type 0x08) a été vu
    std::vector<std::string> uuids;                               // les UUID des services (types 0x02 à 0x07)
    bool hasTxPower = false;
    std::int8_t txPower = 0;                                      // dBm (type 0x0A)
    std::int32_t appearance = -1;                                 // type 0x19 ; −1 absente
    std::vector<std::vector<std::uint8_t>> manufacturer;          // type 0xFF : l'identifiant (2 octets) et les données
    std::vector<std::pair<std::string, std::vector<std::uint8_t>>> serviceData;   // types 0x16, 0x20, 0x21
    std::size_t ignored = 0;                                      // structures d'un autre type, ou trop courtes
};
// Une structure (son type, ses données) ajoutée à ce qu'on sait déjà (Windows donne les structures une à une).
void addSection(AdFields& fields, std::uint8_t type, const std::uint8_t* data, std::size_t size);
// Les structures d'une annonce brute, l'une après l'autre ; une longueur qui dépasse la fin arrête la lecture (le reste
// est compté dans ignored), une longueur nulle termine l'annonce.
AdFields parseAdvertising(const std::uint8_t* data, std::size_t size);

// Ce qu'une annonce dit en texte (les champs de Advert) : les données du fabricant et de service, les UUID.
std::string manufacturerText(const std::vector<std::vector<std::uint8_t>>& manufacturer);
std::string serviceDataText(const std::vector<std::pair<std::string, std::vector<std::uint8_t>>>& serviceData);
std::string joined(const std::vector<std::string>& parts);

// Un iBeacon, lu dans les données du fabricant (le texte de Advert : l'identifiant 0x004C d'Apple, le poids faible
// d'abord, puis 02 15, l'UUID de 16 octets, le major et le minor sur 2 octets chacun, le poids fort d'abord, et la
// puissance mesurée à 1 m, un octet signé). valid faux si ce n'en est pas un ; Failure si le texte n'est pas de
// l'hexadécimal. Plusieurs données séparées par « ; » : la première qui est un iBeacon.
struct IBeacon {
    bool valid = false;
    std::string uuid;           // « f7826da6-4fa2-4e98-8024-bc5b71e0893e »
    std::int32_t major = 0;
    std::int32_t minor = 0;
    double power = 0;           // dBm à 1 m ; NaN si ce n'est pas un iBeacon
};
IBeacon ibeacon(const std::string& manufacturer);

// « classique », « BLE », « classique et BLE » ; vide si ni l'un ni l'autre n'est connu.
std::string kindText(bool classic, bool le);
// La catégorie d'un appareil en clair (« téléphone », « ordinateur portable », « casque », « montre », « clavier »…),
// d'après sa classe (Bluetooth classique) ou son apparence (BLE) ; vide si elle n'est pas connue.
std::string categoryOfClass(std::uint32_t deviceClass);
std::string categoryOfAppearance(std::uint32_t appearance);
std::string categoryOf(const Device& device);

// ------------------------------------------------------------------------------------------------------------------
// Le GATT, commun aux deux systèmes (bluetooth_calc.cpp, 0.58)
// ------------------------------------------------------------------------------------------------------------------

// Un UUID écrit « 2A19 », « 0x2a19 », « 00002a19 » (16 ou 32 bits, complétés par l'UUID de base du Bluetooth), ou sur
// 128 bits, avec ou sans tirets ni accolades, ramené à la forme « 00002a19-0000-1000-8000-00805f9b34fb » ; vide si le
// texte n'en est pas un.
std::string normalUuid(const std::string& text);
// La forme courte d'un UUID de la base du Bluetooth (« 2a19 », « 0001ffe0 » pour 32 bits) ; sinon l'UUID entier.
std::string shortUuid(const std::string& uuid);
// Le nom d'un service ou d'une caractéristique standard (assigné par le Bluetooth SIG), ou d'un service courant
// (le port série BLE de Nordic) : « Niveau de batterie » ; vide s'il n'est pas connu.
std::string gattName(const std::string& uuid);
// « 2a19 (Niveau de batterie) », ou la forme courte seule : pour les messages.
std::string gattLabel(const std::string& uuid);
// Les propriétés en clair : « lecture, écriture, notification » ; « aucune » s'il n'y en a pas.
std::string propertiesText(std::uint32_t properties);
// La caractéristique désignée par son UUID, dans le service désigné (vide : le premier service qui l'a) ; Failure si un
// texte n'est pas un UUID, ou si l'appareil (pour le message : son nom ou son adresse) ne l'a pas.
std::size_t findCharacteristic(const std::vector<Characteristic>& all, const std::string& uuid, const std::string& service, const std::string& device);
// Ce que dit une erreur du protocole (ATT) d'un appareil : « 0x05 » → « authentification insuffisante » ; vide inconnue.
std::string attErrorText(std::uint8_t code);
// Vrai pour une erreur ATT qui demande l'appairage (authentification, chiffrement, autorisation insuffisants).
bool attNeedsPairing(std::uint8_t code);

// Une mesure de fréquence cardiaque (la caractéristique 2a37 du service 180d) : battements par minute, contact avec
// la peau (s'il est mesuré), énergie dépensée (kJ ; −1 si la mesure ne la dit pas), intervalles RR (en secondes).
struct HeartRate {
    std::int32_t bpm = 0;
    bool contact = false;
    bool contactSupported = false;
    std::int32_t energy = -1;
    std::vector<double> rr;
};
// Failure si la valeur est trop courte pour ce que ses drapeaux annoncent.
HeartRate heartRate(const std::vector<std::uint8_t>& value);
// Un nombre IEEE 11073 (celui des thermomètres, tensiomètres, glucomètres…) lu à cette position : FLOAT sur 32 bits
// (mantisse de 24 bits, exposant de 8 bits), ou SFLOAT sur 16 bits (12 et 4) ; le poids faible d'abord. NaN pour « pas un
// nombre », « pas de résolution » et les valeurs réservées ; ±infini pour ±INFINITY. Failure si la valeur est trop courte.
double ieee11073(const std::vector<std::uint8_t>& value, std::size_t offset, bool sfloat);

// L'adaptateur désigné parmi ceux-ci (vide : le premier ; un numéro, depuis 0 ; son nom ; son adresse) ; Failure si
// aucun ne convient, ou s'il n'y en a pas.
std::size_t pick(const std::vector<Adapter>& adapters, const std::string& wanted);
// Vrai si l'appareil (son nom, son adresse) est celui que le texte désigne : une adresse (sous toutes ses formes), ou
// le nom exact, ou le nom sans tenir compte de la casse.
bool designates(const std::string& wanted, const std::string& name, const std::string& address);
// Du plus fort au plus faible (un RSSI inconnu à la fin), puis par nom et par adresse.
void sortDevices(std::vector<Device>& devices);

// ------------------------------------------------------------------------------------------------------------------
// Le protocole D-Bus (bluetooth_calc.cpp) : ce que BlueZ parle sous Linux, sans bibliothèque
// ------------------------------------------------------------------------------------------------------------------

namespace dbus {

// Une valeur D-Bus : son type (le code de sa signature : 'y' 'b' 'n' 'q' 'i' 'u' 'x' 't' 'd' 'h' 's' 'o' 'g', 'a' un
// tableau, '(' une structure, '{' une entrée de dictionnaire, 'v' un variant) et sa signature complète.
struct Value {
    char type = 0;
    std::string signature;
    std::uint64_t u = 0;         // 'y' 'b' 'q' 'u' 't' 'h'
    std::int64_t i = 0;          // 'n' 'i' 'x'
    double d = 0;                // 'd'
    std::string s;               // 's' 'o' 'g' ; les octets d'un tableau 'ay'
    std::vector<Value> items;    // les éléments d'un tableau (sauf 'ay'), les champs d'une structure, la clé et la valeur
                                 // d'une entrée, le contenu d'un variant (un seul)

    static Value u8(std::uint8_t v);
    static Value flag(bool v);
    static Value i16(std::int16_t v);
    static Value u16(std::uint16_t v);
    static Value i32(std::int32_t v);
    static Value u32(std::uint32_t v);
    static Value i64(std::int64_t v);
    static Value u64(std::uint64_t v);
    static Value f64(double v);
    static Value str(const std::string& v);
    static Value obj(const std::string& v);
    static Value sig(const std::string& v);
    static Value bytes(const std::vector<std::uint8_t>& v);
    static Value variant(const Value& inner);
    static Value array(const std::string& elementSignature, std::vector<Value> items);
    static Value structure(std::vector<Value> fields);
    static Value entry(const Value& key, const Value& value);

    // Pour lire : la valeur d'un variant (lui-même s'il n'en est pas un), la valeur d'une clé d'un dictionnaire
    // (nullptr si elle n'y est pas).
    const Value& unwrapped() const;
    const Value* find(const std::string& key) const;
};

// Les types de messages.
enum : std::uint8_t { kMethodCall = 1, kMethodReturn = 2, kError = 3, kSignal = 4 };
// Ses drapeaux.
enum : std::uint8_t { kNoReplyExpected = 0x1, kNoAutoStart = 0x2 };

struct Message {
    std::uint8_t type = 0;
    std::uint8_t flags = 0;
    std::uint32_t serial = 0;
    std::uint32_t replySerial = 0;   // 0 : absent
    std::string path, iface, member, errorName, destination, sender, signature;   // iface : l'interface (« interface » est une macro de <windows.h>)
    std::vector<Value> body;
};

// Un message en octets (petit-boutiste, ou gros-boutiste si big) ; Failure si une valeur ne s'accorde pas à la
// signature, si un nom ou un chemin est invalide.
std::vector<std::uint8_t> encode(const Message& message, bool big = false);
// La longueur du message qui commence ici, d'après ses 16 premiers octets ; 0 s'il en faut plus pour la connaître ;
// Failure si l'en-tête est invalide ou le message trop grand.
std::size_t frameLength(const std::uint8_t* data, std::size_t size);
// Un message entier (exactement frameLength octets) ; Failure s'il est mal formé.
Message decode(const std::uint8_t* data, std::size_t size);
// Vrai pour une signature valide (une suite de types complets), un chemin d'objet valide.
bool validSignature(const std::string& signature);
bool validPath(const std::string& path);

// La plus grande taille de message acceptée, et le plus grand nombre de valeurs d'un message (au-delà : Failure).
constexpr std::size_t kMaxMessage = std::size_t(32) << 20;
constexpr std::size_t kMaxValues = 500000;

}  // namespace dbus

}  // namespace fl::bt
