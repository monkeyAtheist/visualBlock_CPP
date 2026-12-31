// blocks.h — types de données et bibliothèque de blocs déclarative.
// Un bloc est décrit en JSON : broches typées, paramètres, et un gabarit C++ (« expr » ou « code »).
// Les blocs de base et les blocs d'un projet (dossier « blocs ») passent par le même chemin.
//
// Entrées répétables. Les dernières entrées d'un bloc peuvent être déclarées répétables (« repeat ») :
// elles forment un groupe, dont chaque nœud porte de 1 à N exemplaires, autant que le dit sa
// propriété « repeat ». Le premier exemplaire garde les identifiants des broches, les suivants y
// ajoutent leur rang : y, y2, y3… Les exemplaires se suivent sur le nœud : indice, valeur, indice 2,
// valeur 2… Dans le gabarit, « $*y » donne tous les exemplaires de y séparés par des virgules,
// « $*y{ + } » par ce qui est entre accolades.
//
// Une sortie peut se répéter avec le groupe (« repeat » sur la sortie, bloc à « expr ») : l'expression
// est alors calculée pour chaque exemplaire, où « $y » désigne l'exemplaire de même rang. Un bloc
// peut aussi replier son expression sur le groupe (« fold » : une entrée hors du groupe) : chaque
// exemplaire s'applique au résultat du précédent, comme plusieurs blocs à la suite.
//
// Une entrée du groupe peut porter « next » : non câblée, à partir du deuxième exemplaire, elle vaut
// l'exemplaire précédent plus un pas, un nombre ou l'exemplaire précédent d'une autre entrée du
// groupe (« next »: 1 pour des indices qui se suivent, « next »: "largeur" pour des champs accolés).
#pragma once

#include <functional>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "json.h"

namespace fl {

// Types de données. Un type a une base et un rang : 0 pour une valeur simple, 1 pour un tableau,
// 2 pour un tableau de tableaux… Num et Any sont des bases génériques : elles n'existent que dans
// les définitions de blocs et sont résolues en type concret pour chaque nœud du diagramme. Complex
// (0.17) : un nombre complexe (« c64 », CDB dans LabVIEW), flrt::Complex dans le code généré, autre nom
// de std::complex<double>.
// Matrix : une matrice de flottants (0.19), une valeur à part entière, qui ne forme pas de tableau.
// Instrument : une session d'instrument (0.30), « instrument_session », flrt::InstrumentSession dans le
// code généré : une poignée sur une liaison, que ses copies partagent. Pas de tableau de sessions.
// Queue, Notifier (0.33) : une file d'attente, « queue<f64> », et un notificateur, « notifier<f64> »,
// flrt::Queue<double> et flrt::Notifier<double> : des références, que leurs copies partagent, vers des
// éléments d'un type (item, itemRank), qui n'est ni une référence ni une session. Stop (0.33) : un jeton
// d'arrêt, « stop_token », flrt::StopToken. Mutex, Semaphore, Barrier (0.33) : un verrou, « mutex », un
// sémaphore, « semaphore », une barrière, « barrier » : flrt::Mutex, flrt::Semaphore, flrt::Barrier. RwLock,
// Counter (0.34) : un verrou lecteurs-écrivain, « rwlock », et un compteur atomique, « counter » :
// flrt::RwLock, flrt::Counter. Link, Listener, Udp (0.35) : une liaison, « link », une écoute, « listener »,
// un socket UDP, « udp » : flrt::Link, flrt::Listener, flrt::Udp (fl_link.h). WebSession, WebServer,
// WebRequest (0.36) : une session web, « web_session » (flrt::WebSession, fl_web.h), un serveur HTTP,
// « web_server », et une requête reçue, « web_request » (flrt::WebServer, flrt::WebRequest, fl_serve.h). Ssh
// (0.37) : une connexion SSH, « ssh » (flrt::Ssh, fl_link.h). Pas de tableau de références.
// Cluster (0.38) : un type nommé du projet (types.json), « Mesure », une struct de l'espace flt dans le code
// généré (fl_types.h) : une valeur, qui se copie, se compare, forme des tableaux et se range dans une file.
// Son nom n'est pas dans la base : Type::tag le désigne.
// I8, U8, I16, U16, U32, I64, U64, F32 (0.39) : les entiers de 8 à 64 bits, signés ou non, et le flottant en
// simple précision, « i8 »… « u64 », « f32 » : int8_t… uint64_t et float dans le code généré. Ce sont des
// nombres réels comme I32 et F64 : mêmes blocs, mêmes conversions d'office (isRealBase).
// Enum (0.39) : une énumération du projet (types.json, « kind » : « enum »), « État », un enum class de l'espace
// flt. Son nom passe par Type::tag, comme celui d'un cluster. Seul le projet sait si un nom est celui d'un
// cluster ou d'une énumération : parseType rend un cluster, que l'analyse requalifie (Analyzer::typeOf).
// Object (0.41) : un objet d'une classe du projet (types.json, « kind » : « class »), « Capteur » : une référence à
// cet objet, flrt::Ref<flt::Capteur> (fl_object.h), que ses copies partagent. Son nom passe par Type::tag. Pas de
// tableau d'objets, pas d'objet dans une file ni dans un cluster.
// Window (0.48) : une fenêtre de Windows, « window », flrt::Window (fl_system.h) : une poignée que ses copies
// partagent, vide tant qu'un bloc de la famille Système ne l'a pas trouvée. Une référence comme celles des liaisons :
// pas de tableau de fenêtres, ni de fenêtre dans une file ou un cluster.
// Image (0.50) : une image, « image », flrt::Image (fl_image.h) : une valeur, qui se copie (sans recopier ses pixels
// tant qu'aucune copie ne change), se compare, se range dans une file, un cluster ou un attribut de classe ; vide tant
// qu'un bloc de la famille Image ne l'a pas produite. Elle n'a pas de valeur à écrire (pas de constante d'image) et,
// comme une matrice, ne forme pas de tableau.
// Sound (0.52) : un son, « sound », flrt::Sound (fl_sound.h) : une valeur comme l'image (ses copies partagent ses
// échantillons, que rien ne change en place) ; vide tant qu'un bloc de la famille Son ne l'a pas produit. Pas de
// constante de son, pas de tableau de sons.
// Dict (0.56) : un dictionnaire, « dict<string,f64> », std::map<std::string, double> dans le code généré : une valeur, qui se
// copie et se compare, rangée par clé. Sa clé (Type::key) est une chaîne ou un entier ; ses valeurs (item, itemRank, tag,
// comme les éléments d'une file) sont toutes d'un même type de valeur, ou un tableau de ce type, sauf un dictionnaire. Il va
// dans une variable, un cluster, un attribut de classe ; pas de tableau de dictionnaires, ni de dictionnaire dans une file.
// Key (0.56) : la clé générique des blocs de la famille Dictionnaire, « key » ; seulement dans leurs définitions, comme num et
// any : chaque nœud la résout en chaîne ou en entier.
// Ble (0.58) : un appareil BLE connecté, « ble », flrt::BleDevice dans le code généré : une référence, comme une caméra ; il
// se connecte par « Connecter un appareil BLE », se ferme par « Déconnecter un appareil BLE » ou quand plus rien ne s'en sert.
enum class Base {
    Unknown, Bool, I32, F64, String, Num, Any, Complex, Matrix, Instrument, Queue, Notifier, Stop, Mutex, Semaphore, Barrier, RwLock, Counter,
    Link, Listener, Udp, WebSession, WebServer, WebRequest, Ssh, Cluster,
    I8, U8, I16, U16, U32, I64, U64, F32, Enum, Object, Window, Image, Camera, Video, Sound, Dict, Key, Ble
};

struct Type {
    Base base = Base::Unknown;
    int rank = 0;
    // Les éléments d'une file d'attente ou d'un notificateur (0.33) : leur base et leur rang. Unknown pour
    // tout autre type.
    Base item = Base::Unknown;
    int itemRank = 0;
    // Le type nommé du projet (0.38) : celui d'un cluster ou d'une énumération (0.39), ou des éléments d'une
    // file, d'un notificateur, des valeurs d'un dictionnaire (0.56). C'est le rang de son nom dans la table des noms
    // (typeTag) ; 0 pour tout autre type.
    int tag = 0;
    // La clé d'un dictionnaire (0.56) : String ou un entier, Key dans la définition d'un bloc ; Unknown pour tout autre type.
    Base key = Base::Unknown;

    constexpr Type() = default;
    constexpr Type(Base b, int r = 0) : base(b), rank(r) {}
    // Une file d'attente ou un notificateur de ces éléments : Type(Base::Queue, Type::F64).
    constexpr Type(Base b, Type element) : base(b), rank(0), item(element.base), itemRank(element.rank), tag(element.tag) {}
    // Le cluster de ce nom (typeTag), ou un tableau de ces clusters.
    static constexpr Type cluster(int named, int r = 0)
    {
        Type t(Base::Cluster, r);
        t.tag = named;
        return t;
    }
    // L'énumération de ce nom (0.39), ou un tableau de ses valeurs.
    static constexpr Type enumeration(int named, int r = 0)
    {
        Type t(Base::Enum, r);
        t.tag = named;
        return t;
    }
    // Un objet de la classe de ce nom (0.41).
    static constexpr Type object(int named)
    {
        Type t(Base::Object, 0);
        t.tag = named;
        return t;
    }
    // Un dictionnaire (0.56) de clés k vers des valeurs de ce type : Type::dict(Base::String, Type::F64).
    static constexpr Type dict(Base k, Type value)
    {
        Type t(Base::Dict, value);
        t.key = k;
        return t;
    }

    // Valeurs simples, sous leurs noms d'usage : Type::F64, Type::Bool…
    static const Type Unknown, Bool, I32, F64, String, Num, Any, Complex, Matrix, Instrument, Stop, Mutex, Semaphore, Barrier, RwLock, Counter;
    static const Type I8, U8, I16, U16, U32, I64, U64, F32;
    static const Type Link, Listener, Udp;
    static const Type WebSession, WebServer, WebRequest;
    static const Type Ssh;
    static const Type Window;
    static const Type Image;
    static const Type Camera;   // une caméra (0.51)
    static const Type Video;    // une vidéo (0.51)
    static const Type Ble;      // un appareil BLE connecté (0.58)
    static const Type Sound;    // un son (0.52)

    constexpr bool isArray() const { return rank > 0; }
    // La même base à un autre rang : f64 au rang 1 est f64[]. Un cluster reste le même cluster, une énumération
    // la même énumération, un dictionnaire le même dictionnaire (0.56 : un tableau de dictionnaires n'est pas un type, mais
    // l'analyse le nomme pour le refuser).
    constexpr Type withRank(int r) const
    {
        Type t(base, r);
        if (base == Base::Cluster || base == Base::Enum || base == Base::Object) t.tag = tag;
        if (base == Base::Dict) {
            t.key = key;
            t.item = item;
            t.itemRank = itemRank;
            t.tag = tag;
        }
        return t;
    }
    constexpr Type element() const { return withRank(rank > 0 ? rank - 1 : 0); }   // ce que contient un tableau
    constexpr Type arrayOf() const { return withRank(rank + 1); }                  // tableau de ce type
    constexpr Type itemType() const                                                // élément d'une file, d'un notificateur, valeur d'un dictionnaire
    {
        Type t(item, itemRank);
        if (item == Base::Cluster || item == Base::Enum) t.tag = tag;
        return t;
    }
};

inline constexpr Type Type::Unknown{Base::Unknown};
inline constexpr Type Type::Bool{Base::Bool};
inline constexpr Type Type::I32{Base::I32};
inline constexpr Type Type::F64{Base::F64};
inline constexpr Type Type::String{Base::String};
inline constexpr Type Type::Num{Base::Num};
inline constexpr Type Type::Any{Base::Any};
inline constexpr Type Type::Complex{Base::Complex};
inline constexpr Type Type::Matrix{Base::Matrix};
inline constexpr Type Type::Instrument{Base::Instrument};
inline constexpr Type Type::Stop{Base::Stop};
inline constexpr Type Type::Mutex{Base::Mutex};
inline constexpr Type Type::Semaphore{Base::Semaphore};
inline constexpr Type Type::Barrier{Base::Barrier};
inline constexpr Type Type::RwLock{Base::RwLock};
inline constexpr Type Type::Counter{Base::Counter};
inline constexpr Type Type::Link{Base::Link};
inline constexpr Type Type::Listener{Base::Listener};
inline constexpr Type Type::Udp{Base::Udp};
inline constexpr Type Type::WebSession{Base::WebSession};
inline constexpr Type Type::WebServer{Base::WebServer};
inline constexpr Type Type::WebRequest{Base::WebRequest};
inline constexpr Type Type::Ssh{Base::Ssh};
inline constexpr Type Type::Window{Base::Window};
inline constexpr Type Type::Image{Base::Image};
inline constexpr Type Type::Camera{Base::Camera};
inline constexpr Type Type::Video{Base::Video};
inline constexpr Type Type::Ble{Base::Ble};
inline constexpr Type Type::Sound{Base::Sound};
inline constexpr Type Type::I8{Base::I8};
inline constexpr Type Type::U8{Base::U8};
inline constexpr Type Type::I16{Base::I16};
inline constexpr Type Type::U16{Base::U16};
inline constexpr Type Type::U32{Base::U32};
inline constexpr Type Type::I64{Base::I64};
inline constexpr Type Type::U64{Base::U64};
inline constexpr Type Type::F32{Base::F32};

constexpr bool operator==(Type a, Type b)
{
    return a.base == b.base && a.rank == b.rank && a.item == b.item && a.itemRank == b.itemRank && a.tag == b.tag && a.key == b.key;
}
constexpr bool operator!=(Type a, Type b) { return !(a == b); }

const int kMaxRank = 4;   // profondeur maximale d'un tableau de tableaux

// "f64", "i32[]", "any[]"… ; un nom de type du projet donne un cluster de ce nom (« Mesure », « Mesure[] »,
// « queue<Mesure> »), que le projet le connaisse ou non : l'analyse le vérifie. Un dictionnaire (0.56) : « dict<string,f64> »,
// « dict<i32,Mesure[]> », « dict<key,any> » dans un bloc. Unknown pour tout autre texte.
Type parseType(const std::string& s);
std::string typeId(Type t);             // forme inverse de parseType ; "unknown" pour un type indéterminé
std::string typeLabel(Type t);          // libellé lisible en français : « tableau de flottants (DBL) »
// Une référence (0.33) nommée sans ses éléments : « file d'attente », « verrou » ; avec son article,
// « une file d'attente », « Un verrou » en tête de phrase.
std::string referenceNoun(Base b);
std::string referenceName(Base b, bool capital = false);
// Le genre du nom d'une référence (« une liaison », « un verrou »), et ce nom après « de », élidé devant une voyelle
// (« d'appareil BLE », « de verrou ») : pour accorder une phrase (0.58).
bool referenceFeminine(Base b);
std::string ofReference(Base b);
std::string cppType(Type t);            // type C++ correspondant : « std::vector<double> »

// Le paramètre de type d'un VI générique (0.55). Pendant que le générateur écrit le corps de son modèle de fonction pour une
// instance, cppType écrit « T » pour le type auquel l'instance lie ce paramètre, et std::vector<T> pour un tableau de ce
// type : comparé d'une instance à l'autre, le texte obtenu dit si un seul corps vaut pour toutes. Un TypeParamScope le met en
// place pour sa durée, sur le fil d'exécution qui le crée ; avec Type::Unknown, il le suspend (la signature d'une fonction de
// nœud de code, qui n'est pas un modèle).
class TypeParamScope {
public:
    explicit TypeParamScope(Type bound, const char* name = "T");
    ~TypeParamScope();
    TypeParamScope(const TypeParamScope&) = delete;
    TypeParamScope& operator=(const TypeParamScope&) = delete;

private:
    Type previous_;
    const char* previousName_;
};

// Types nommés du projet (0.38). Un type se désigne par son nom, dans les fichiers comme dans les messages ;
// Type n'en garde qu'un rang, celui du nom dans une table propre à l'exécution de l'outil.
// Un nom de type commence par une majuscule (ou une lettre accentuée) : les mots en minuscules restent aux
// types de base, ceux d'aujourd'hui et ceux à venir. Il se compose de lettres, de chiffres, d'espaces et de
// « _ - ' . », sans espace au début ni à la fin, en 60 octets au plus.
bool isTypeName(const std::string& name);
extern const char* const kTypeNameRule;          // la règle, en une phrase, pour les messages
int typeTag(const std::string& name);            // le rang du nom, créé au besoin ; jamais 0
std::string typeTagName(int tag);                // le nom de ce rang ; vide pour 0
// Vrai si le type est un type nommé, ou en contient : un cluster, un tableau de clusters, une file de clusters ;
// de même une énumération (0.39).
constexpr bool isNamedBase(Base b) { return b == Base::Cluster || b == Base::Enum || b == Base::Object; }
// Un objet d'une classe du projet (0.41) : une référence à lui.
constexpr bool isObject(Type t) { return t.base == Base::Object && t.rank == 0; }
constexpr bool isNamed(Type t) { return isNamedBase(t.base) || isNamedBase(t.item); }
std::string namedTypeOf(Type t);                 // le nom de ce type nommé ; vide s'il n'y en a pas
// L'identifiant C++ d'un type nommé, sans son espace de noms : « Mesure », « Point_2D ». Il ne dépend que du nom.
std::string typeIdent(const std::string& name);
// Le texte d'un type où le type nommé « from » devient « to » : « queue<Point[]> » donne « queue<Sommet[]> ».
// Rend le texte tel quel s'il ne désigne pas ce type.
std::string renamedTypeText(const std::string& text, const std::string& from, const std::string& to);

// Les nombres réels (0.39) : les entiers, de 8 à 64 bits, signés ou non, et les flottants, simple et double.
constexpr bool isIntegerBase(Base b)
{
    return b == Base::I8 || b == Base::U8 || b == Base::I16 || b == Base::U16 || b == Base::I32 || b == Base::U32 || b == Base::I64 ||
           b == Base::U64;
}
constexpr bool isFloatBase(Base b) { return b == Base::F32 || b == Base::F64; }
constexpr bool isRealBase(Base b) { return isIntegerBase(b) || isFloatBase(b); }
constexpr bool isSignedBase(Base b) { return b == Base::I8 || b == Base::I16 || b == Base::I32 || b == Base::I64; }
// Le nombre de bits d'un entier ou d'un flottant ; 0 pour toute autre base.
constexpr int bitsOf(Base b)
{
    return b == Base::I8 || b == Base::U8     ? 8
           : b == Base::I16 || b == Base::U16 ? 16
           : b == Base::I32 || b == Base::U32 || b == Base::F32 ? 32
           : b == Base::I64 || b == Base::U64 || b == Base::F64 ? 64
                                                               : 0;
}
// Un entier plus étroit que int : le C++ calcule sur lui en int, et le résultat se ramène à son type.
constexpr bool isNarrowBase(Base b) { return isIntegerBase(b) && bitsOf(b) < 32; }
constexpr bool isNumeric(Type t) { return t.rank == 0 && isRealBase(t.base); }   // un nombre réel
// Un nombre que la 0.38 ne connaît pas (0.39), ou un type qui en contient : un fichier qui en emploie un ne s'y lirait pas.
constexpr bool isLateNumberBase(Base b) { return isRealBase(b) && b != Base::I32 && b != Base::F64; }
constexpr bool hasLateNumber(Type t) { return isLateNumberBase(t.base) || isLateNumberBase(t.item) || isLateNumberBase(t.key); }
constexpr bool isInteger(Type t) { return t.rank == 0 && isIntegerBase(t.base); }
// Le sigle d'un nombre, celui de LabVIEW : « I32 », « U8 », « SGL », « DBL » ; vide pour toute autre base.
const char* numberAbbr(Base b);
// Vrai si v est une valeur simple de type t : une chaîne pour une chaîne, un nombre pour un nombre (un
// entier représentable pour un entier). Jamais pour un booléen ni pour un tableau.
bool isValueOf(Type t, const Json& v);
// La valeur d'un entier telle qu'un fichier la garde (0.39) : un nombre, ou, pour un entier de 64 bits qu'un
// nombre JSON ne porterait pas exactement (au-delà de 2^53), une chaîne de chiffres. Rend faux si v n'est pas
// un entier de ce type ; bits reçoit sinon son motif binaire, étendu à 64 bits selon son signe.
bool integerBits(Base b, const Json& v, unsigned long long& bits);
std::string integerText(Base b, unsigned long long bits);   // ce motif en décimal : « -5 », « 18446744073709551615 »
// La clé entière d'un dictionnaire (0.56), telle qu'un fichier la garde : le texte de ses chiffres, précédés d'un signe moins
// s'il y a lieu (« 12 », « -3 ») ; les clés d'un objet JSON sont des chaînes. Rend faux si ce n'est pas un entier de ce type.
bool dictKeyBits(Base k, const std::string& text, unsigned long long& bits);
// Les entrées d'un dictionnaire qu'une constante, ou une valeur initiale, écrit (0.56) : un objet JSON, une clé de ce type par
// membre, sa valeur du type des valeurs. Rend ce qui ne va pas, en une phrase, ou vide ; « what » nomme la valeur, sans
// majuscule : « cette constante », « la valeur initiale de la variable « x » ». Une valeur nulle, un objet vide sont un
// dictionnaire vide ; seul un dictionnaire de nombres, de booléens ou de chaînes a des entrées à écrire.
std::string dictEntriesFault(Type t, const Json& v, const std::string& what);
Json integerJson(Base b, unsigned long long bits);          // ce motif comme un fichier le garde : un nombre, sinon une chaîne
// Une file d'attente, un notificateur (0.33) : une référence vers des éléments d'un type.
constexpr bool hasItem(Type t) { return t.base == Base::Queue || t.base == Base::Notifier; }
// Un dictionnaire (0.56) ; une clé permise : une chaîne ou un entier.
constexpr bool isDict(Type t) { return t.base == Base::Dict; }
constexpr bool isKeyBase(Base b) { return b == Base::String || isIntegerBase(b); }
// La clé générique d'un bloc de la famille Dictionnaire, sur une broche de clé (« key », « key[] ») ou de dictionnaire.
constexpr bool hasKeyVar(Type t) { return t.base == Base::Key || (t.base == Base::Dict && t.key == Base::Key); }
// Les valeurs que contient un type : les éléments d'une file, d'un notificateur (0.33), les valeurs d'un dictionnaire (0.56) ;
// le type lui-même sinon.
constexpr Type valuePart(Type t) { return hasItem(t) || isDict(t) ? t.itemType() : t; }
// Une liaison, une écoute, un socket UDP (0.35), une connexion SSH (0.37) : les références de la famille
// Liaisons, dont le type vit dans fl_link.h. La 0.34 ne connaît pas les premières, la 0.36 pas la dernière :
// un fichier qui en emploie une ne s'y lirait pas.
constexpr bool isLinkBase(Base b) { return b == Base::Link || b == Base::Listener || b == Base::Udp || b == Base::Ssh; }
constexpr bool needsLink(Type t) { return isLinkBase(t.base); }
// Une session web, un serveur HTTP, une requête reçue (0.36) : les références de la famille Web, dont le
// type vit dans fl_web.h (la session) ou fl_serve.h (le serveur, la requête). La 0.35 ne les connaît pas.
constexpr bool isWebBase(Base b) { return b == Base::WebSession || b == Base::WebServer || b == Base::WebRequest; }
constexpr bool needsWeb(Type t) { return isWebBase(t.base); }
// Une fenêtre (0.48) : la référence de la famille Système, dont le type vit dans fl_system.h. La 0.47 ne la connaît pas.
constexpr bool needsSystem(Type t) { return t.base == Base::Window; }
// Une image (0.50), ou une file, un notificateur d'images, un dictionnaire d'images (0.56) : son type vit dans fl_image.h. La 0.49
// ne la connaît pas.
constexpr bool needsImage(Type t) { return t.base == Base::Image || ((hasItem(t) || isDict(t)) && t.item == Base::Image); }
// Une caméra, une vidéo (0.51) : les références de la famille Vidéo, dont le type vit dans fl_video.h. La 0.50 ne les
// connaît pas.
constexpr bool isVideoBase(Base b) { return b == Base::Camera || b == Base::Video; }
constexpr bool needsVideo(Type t) { return isVideoBase(t.base); }
// Un son (0.52), ou une file, un notificateur de sons, un dictionnaire de sons (0.56) : son type vit dans fl_sound.h. La 0.51 ne
// le connaît pas.
constexpr bool needsSound(Type t) { return t.base == Base::Sound || ((hasItem(t) || isDict(t)) && t.item == Base::Sound); }
// Un appareil BLE connecté (0.58) : la référence de la famille Bluetooth, dont le type vit dans fl_bluetooth.h. La 0.57 ne la
// connaît pas.
constexpr bool needsBle(Type t) { return t.base == Base::Ble; }
// L'en-tête de la bibliothèque d'exécution où vit le type d'une référence des familles Liaisons, Web et Système ;
// nul pour tout autre type.
constexpr const char* runtimeHeader(Base b)
{
    return isLinkBase(b)                                          ? "fl_link.h"
           : b == Base::WebSession                                ? "fl_web.h"
           : (b == Base::WebServer || b == Base::WebRequest)      ? "fl_serve.h"
           : b == Base::Window                                    ? "fl_system.h"
           : isVideoBase(b)                                       ? "fl_video.h"
           : b == Base::Ble                                       ? "fl_bluetooth.h"
                                                                  : nullptr;
}
// Une référence qui a son en-tête à elle dans la bibliothèque d'exécution : celles des familles Web, Système, Vidéo et
// Bluetooth. Qui la déclare dans un en-tête de VI l'annonce seulement ; qui s'en sert inclut son en-tête (runtimeHeader).
constexpr bool hasOwnHeader(Type t) { return needsWeb(t) || needsSystem(t) || needsVideo(t) || needsBle(t); }
// Une référence (0.33) : une file d'attente, un notificateur, un jeton d'arrêt, un verrou, un sémaphore, une
// barrière ; depuis la 0.34, un verrou lecteurs-écrivain, un compteur atomique ; depuis la 0.35, une liaison,
// une écoute, un socket UDP ; depuis la 0.36, une session web, un serveur HTTP, une requête reçue ; depuis la
// 0.37, une connexion SSH ; depuis la 0.48, une fenêtre ; depuis la 0.51, une caméra, une vidéo ; depuis la 0.58, un appareil
// BLE connecté. Ses copies désignent le même objet.
constexpr bool isReference(Type t)
{
    return hasItem(t) || t.base == Base::Stop || t.base == Base::Mutex || t.base == Base::Semaphore || t.base == Base::Barrier ||
           t.base == Base::RwLock || t.base == Base::Counter || isLinkBase(t.base) || isWebBase(t.base) || t.base == Base::Window ||
           isVideoBase(t.base) || t.base == Base::Ble;
}
// Une référence que la 0.33 ne connaît pas (0.34) : un fichier qui en emploie une ne s'y lirait pas.
constexpr bool isLateReference(Type t) { return t.base == Base::RwLock || t.base == Base::Counter; }
// Une référence dont le type vit dans fl_sync.h : celles de la famille Synchronisation, sauf le jeton d'arrêt,
// qui est dans fl_runtime.h.
constexpr bool needsSync(Type t)
{
    return isReference(t) && t.base != Base::Stop && !isLinkBase(t.base) && !isWebBase(t.base) && t.base != Base::Window && !isVideoBase(t.base) &&
           t.base != Base::Ble;
}
constexpr bool isGenericBase(Base b) { return b == Base::Num || b == Base::Any; }
// Une valeur, que l'on peut copier, comparer, ranger dans un tableau ou une file : un booléen, un entier,
// un flottant, une chaîne, un complexe, une matrice ; depuis la 0.38, un cluster ; depuis la 0.39, une énumération ;
// depuis la 0.50, une image ; depuis la 0.52, un son ; depuis la 0.56, un dictionnaire (qui ne se range pourtant ni dans un
// tableau, ni dans une file, ni dans un autre dictionnaire).
constexpr bool isValueBase(Base b)
{
    return b == Base::Bool || isRealBase(b) || b == Base::String || b == Base::Complex || b == Base::Matrix || b == Base::Cluster ||
           b == Base::Enum || b == Base::Image || b == Base::Sound || b == Base::Dict;
}
// Générique : num, any, ou une file d'attente, un notificateur de num ou de any (« queue<any> », 0.33) ; un dictionnaire dont
// la clé ou les valeurs sont génériques (0.56, « dict<key,any> »).
constexpr bool isGeneric(Type t)
{
    return isGenericBase(t.base) || (hasItem(t) && isGenericBase(t.item)) || (isDict(t) && (isGenericBase(t.item) || t.key == Base::Key));
}
// Ce qui porte le type générique : le type lui-même, ou les éléments d'une file, d'un notificateur, les valeurs d'un dictionnaire.
constexpr Type genericPart(Type t) { return hasItem(t) || isDict(t) ? t.itemType() : t; }
// Ce que peuvent être les valeurs d'un dictionnaire (0.56) : une valeur, sauf un dictionnaire.
constexpr bool isDictValueBase(Base b) { return isValueBase(b) && b != Base::Dict; }
constexpr bool isConcrete(Type t)
{
    if (isDict(t)) return t.rank == 0 && isKeyBase(t.key) && isDictValueBase(t.item);
    return isValueBase(t.base) || t.base == Base::Instrument || (isReference(t) && !hasItem(t)) || (hasItem(t) && isDictValueBase(t.item)) ||
           isObject(t);
}
// Une valeur qui ne forme pas de tableau : une matrice (0.19), une session d'instrument (0.30), une
// référence (0.33), une image (0.50), un son (0.52), un dictionnaire (0.56), un appareil BLE (0.58).
constexpr bool isUnarrayable(Base b)
{
    return b == Base::Matrix || b == Base::Instrument || b == Base::Queue || b == Base::Notifier || b == Base::Stop || b == Base::Mutex ||
           b == Base::Semaphore || b == Base::Barrier || b == Base::RwLock || b == Base::Counter || isLinkBase(b) || isWebBase(b) ||
           b == Base::Object || b == Base::Window || b == Base::Image || isVideoBase(b) || b == Base::Sound || b == Base::Dict || b == Base::Ble;
}
// Un tableau à deux dimensions de nombres réels : ce qui devient une matrice (0.19).
constexpr bool isTable(Type t) { return t.rank == 2 && isRealBase(t.base); }
// Un dictionnaire qu'une constante sait écrire (0.56) : ses valeurs sont des nombres, des booléens ou des chaînes.
constexpr bool isConstantDict(Type t)
{
    return isConcrete(t) && isDict(t) && t.itemRank == 0 && (isRealBase(t.item) || t.item == Base::Bool || t.item == Base::String);
}

// Type commun de deux valeurs ; Unknown si elles sont incompatibles. Entier et flottant donnent
// flottant, et de même pour deux tableaux de même rang : i32[] et f64[] donnent f64[]. Un complexe et
// un nombre réel donnent un complexe (0.17).
// Deux nombres réels (0.39) : le double s'il y en a un, sinon le flottant simple s'il y en a un ; entre deux
// entiers, le plus petit type qui contient l'un et l'autre : celui qui a le plus de bits s'ils sont tous deux
// signés ou tous deux non signés, le signé s'il est le plus large, sinon le signé juste au-dessus du non
// signé (u8 et i8 : i16 ; u32 et i32 : i64). Seul u64 n'a pas de signé au-dessus : il l'emporte, comme en C.
Type unify(Type a, Type b);
// Vrai si une valeur de type « from » peut alimenter une broche de type concret « to » : même type,
// ou conversion numérique, élément par élément pour un tableau. Un réel devient un complexe ; un
// complexe ne devient pas un réel sans le dire (« Partie réelle », « Module »). Un tableau à deux
// dimensions de nombres devient une matrice, et une matrice un tableau de flottants (0.19).
// Tout nombre réel devient tout autre nombre réel (0.39) : un flottant s'arrondit et se borne en entier, un
// entier garde ses bits de poids faible dans un entier plus étroit. Une énumération devient un nombre, sa valeur.
bool convertible(Type from, Type to);

struct PinDef {
    std::string id;
    std::string name;
    Type type = Type::Unknown;
    // Entrée facultative : valeur utilisée si rien n'est câblé. Une référence facultative (« optional », 0.36 : la
    // session d'une requête web) part alors non créée, ce que son bloc sait lire ; une image, vide.
    bool hasDefault = false;
    Json def;
    // « edit » : tant que rien n'est câblé, l'entrée prend ce qu'on écrit dans la fiche du bloc (props[id]), à défaut sa valeur
    // d'office — null : aucune, et la ligne qui la cite attend qu'il y en ait une (CodeLine). Le texte d'une popup se tape ainsi sans
    // constante, et se calcule en le câblant.
    bool edit = false;
    int repeatMax = 0;         // entrée répétable : nombre maximal d'exemplaires ; 0 pour une broche ordinaire
    int repeatDefault = 1;     // exemplaires d'un nœud qui n'en dit rien
    bool repeats = false;      // broche du groupe répété : entrée répétable, ou sortie qui se répète avec elles
    std::string nextPin;       // « next » : non câblé, l'exemplaire k vaut l'exemplaire k − 1, plus nextStep,
    int nextStep = 0;          //   plus l'exemplaire k − 1 de l'entrée nextPin (si elle est donnée)
    bool chained = false;      // l'entrée porte « next »
    // Entrée générique qui a son propre type (« own », 0.23) : elle ne partage pas T avec les autres
    // broches génériques du bloc ; chaque exemplaire d'un groupe répété a le sien (« Afficher »).
    bool own = false;
    // Broche « int » (0.39) : la broche générique « num » restreinte aux entiers, de 8 à 64 bits (les blocs de
    // bits). Un flottant qui y arrive est converti en entier de 32 bits, comme il l'était quand elle était « i32 ».
    bool integer = false;
    // Sur un nœud : exemplaire d'une broche du groupe. origin est l'identifiant de la broche déclarée,
    // copy son rang (1 pour celle qui garde l'identifiant) ; 0 pour une broche hors du groupe.
    std::string origin;
    int copy = 0;
    // Entrée qui attend l'une de quelques valeurs (« values ») : l'éditeur les propose à la constante
    // qu'on y câble, sans interdire d'en saisir une autre. Les exemplaires d'un groupe les gardent.
    std::vector<Json> values;
    // Entrée qui attend un chemin du disque (« path ») : « open », un fichier qui existe ; « save », un fichier à
    // écrire ; « folder », un dossier ; « any », un fichier ou un dossier, qu'il existe ou non. L'éditeur offre alors
    // de parcourir le disque à la constante ou à la commande qui la nourrit ; le code n'en dépend pas. « files » :
    // les sortes de fichiers proposées, chacune « Nom|motif;motif » (« Images|*.png;*.jpg »).
    std::string path;
    std::vector<std::string> files;
    // Sortie calculée par sa propre expression (0.19) : « "expr": "$a.rows()" » sur chaque sortie d'un
    // bloc qui en a plusieurs, plutôt que des instructions « code ».
    std::string expr;
};

// Les valeurs de « path », et ce qu'attend la valeur qui nourrit deux entrées à la fois : le chemin qui convient à
// l'une et à l'autre (un fichier à lire et un fichier à écrire : un fichier à écrire, qui peut exister ; un dossier
// et un fichier : l'un ou l'autre). Une chaîne vide ne demande rien.
bool isPathKind(const std::string& kind);
std::string mergePathKinds(const std::string& a, const std::string& b);
// Une sorte de fichiers bien écrite : « Nom|motif;motif », un nom et au moins un motif, sans rien de vide.
bool isFileFilter(const std::string& text);

const int kMaxRepeat = 32;                 // plafond du nombre d'exemplaires d'une entrée répétable
const int kDefaultMaxRepeat = 16;          // « "repeat": true » sans autre précision
extern const char* const kPropRepeat;      // propriété d'un nœud : nombre d'exemplaires de l'entrée répétable

// Identifiant et nom du k-ième exemplaire d'une entrée répétable (k = 1 : la broche telle que déclarée).
// Un nom qui finit par un nombre le voit augmenter (« chaîne 2 », « chaîne 3 ») ; un autre reçoit son
// rang, collé s'il tient en une lettre (« y2 »), après une espace sinon (« valeur 2 »).
std::string repeatedPinId(const std::string& id, int k);
std::string repeatedPinName(const std::string& name, int k);

struct ParamDef {
    std::string id;
    std::string name;
    Type type = Type::Unknown;
    Json def;
};

// Ce qu'on peut écrire dans la fiche d'un bloc : un nombre, un booléen, une chaîne, ou un tableau à une dimension de l'un d'eux ;
// et v est-elle une valeur de ce type ?
bool isWritten(Type t);
bool isWrittenValue(Type t, const Json& v);

// Une ligne d'un bloc « code », et ce qu'il faut pour qu'elle soit écrite dans le code généré (« when ») : rien, d'ordinaire. Un
// réglage qui a l'une de ces valeurs, ou, sans elles, une autre que celle d'office ; une entrée câblée, ou qui a reçu dans la fiche
// une autre valeur que celle d'office ; « absent » : le contraire de ces deux-là. Le code d'un bloc aux nombreux réglages ne dit ainsi
// que ceux qui servent.
struct LineCondition {
    std::string id;
    std::vector<Json> values;
    bool absent = false;
};
struct CodeLine {
    std::string text;
    std::vector<LineCondition> when;   // toutes, à la fois

    CodeLine() = default;
    explicit CodeLine(std::string line) : text(std::move(line)) {}
};

// Ce que la vérification dit d'un nœud réglé ainsi (« remarks »), sans l'empêcher de compiler : une popup à cocher sans aucune case.
struct Remark {
    std::string text;
    std::vector<LineCondition> when;   // toutes, à la fois
};

struct BlockDef {
    std::string id;
    std::string name;
    std::string category;
    std::string library;
    std::vector<PinDef> inputs;
    std::vector<PinDef> outputs;
    std::vector<ParamDef> params;
    std::string expr;                    // expression C++ (bloc à une seule sortie)
    std::vector<CodeLine> code;          // ou instructions C++
    std::vector<Remark> remarks;         // ce que la vérification en dit, selon ses réglages
    std::vector<std::string> includes;   // en-têtes nécessaires, ex. "<cmath>" ou "\"mon_bloc.h\""
    bool isInline = false;               // l'expression est recopiée chez les consommateurs (constantes)
    bool isConstant = false;             // une valeur écrite sur le diagramme (« style » : « const ») : le débogage ne s'y arrête pas
    std::string fold;                    // entrée qui reçoit le résultat de l'exemplaire précédent du groupe
    bool map = false;                    // « map » : s'applique aussi à des tableaux, élément par élément (0.15)
    bool complex = false;                // « complex » : calcule aussi sur des nombres complexes (0.17)
    bool ordered = false;                // « ordered » : range ses valeurs, ce qui écarte les complexes (0.17)
    bool matrix = false;                 // « matrix » : calcule sur des matrices, par les opérateurs du C++ (0.19)
    bool scalar = false;                 // « scalar » : ses broches génériques ne prennent qu'une valeur simple (0.31)
    bool plain = false;                  // « plain » : une valeur simple, ou un tableau d'une ou deux dimensions de valeurs simples (0.32)
    bool waits = false;                  // « waits » : peut attendre longtemps (une durée, une autre tâche, la saisie), 0.33
    bool macroArgs = false;              // appel d'une macro (0.28) : un argument dont une virgule n'est pas entre parenthèses s'y met
    // « narrow » (0.39) : l'expression est un opérateur du C++ ($x + $y, ~$x), qui calcule en int sur un entier
    // de 8 ou 16 bits : son résultat revient alors au type par un static_cast, et reboucle s'il déborde.
    bool narrow = false;
    std::string exprUnsigned;            // « exprUnsigned » (0.39) : l'expression pour un entier non signé (« 0 - $x » pour l'opposé)
    // « represents » (0.39) : les types que peut prendre la sortie d'une constante, le premier à défaut ; le
    // nœud dit le sien (props.type), et son paramètre « value » est une valeur de ce type.
    std::vector<Type> represents;
    // « represents » : « dict » (0.56) : la constante dictionnaire, de tout type de dictionnaire qu'une constante sait écrire
    // (isConstantDict) ; celui du bloc à défaut.
    bool representsDict = false;
    bool integer = false;                // l'une de ses broches génériques est « int » : son type générique est un entier
    Json raw;                            // description d'origine, transmise à l'éditeur

    const PinDef* input(const std::string& pinId) const;
    const PinDef* output(const std::string& pinId) const;
    const ParamDef* param(const std::string& paramId) const;

    // La première entrée du groupe répété, s'il y en a un : elle en porte le nombre d'exemplaires.
    const PinDef* repeated() const;
    // Nombre d'entrées hors du groupe (celles qui précèdent).
    std::size_t fixedInputs() const;
    // Vrai si une sortie se répète avec le groupe.
    bool repeatsOutputs() const;
    // Nombre d'exemplaires du groupe pour un nœud aux propriétés données (1 si le bloc n'en a pas).
    int repeatCount(const Json& props) const;
    // Entrées d'un nœud : celles du bloc, le groupe en autant d'exemplaires que le nœud en demande ; ce qu'il écrit d'une entrée
    // « edit » en est la valeur d'office.
    std::vector<PinDef> inputsFor(const Json& props) const;
    // Sorties d'un nœud : celles qui se répètent avec le groupe, en autant d'exemplaires.
    std::vector<PinDef> outputsFor(const Json& props) const;
};

// Ce qu'un type de valeur offre aux nœuds de propriétés et de méthodes (0.19) : ses propriétés, une
// sortie chacune, et ses méthodes, avec leurs entrées et leurs sorties. « $o » désigne, dans leurs
// expressions, la valeur câblée sur le nœud.
struct MemberDef {
    std::string id;
    std::string name;
    std::string description;
    std::vector<PinDef> inputs;    // une méthode : ses entrées, après la valeur elle-même
    std::vector<PinDef> outputs;   // une propriété : une seule sortie ; une méthode : les siennes
    std::string expr;              // une sortie : l'expression ; plusieurs : celle de chaque sortie
};

struct ClassDef {
    Type type = Type::Unknown;
    std::string name;              // « Matrice »
    std::string noun;              // la valeur câblée, nom de l'entrée du nœud : « matrice »
    std::string of;                // complément : « d'une matrice »
    std::string category;          // famille et groupe des nœuds dans le menu de pose
    std::string group;
    std::vector<MemberDef> properties;
    std::vector<MemberDef> methods;
    Json raw;

    const MemberDef* property(const std::string& id) const;
    const MemberDef* method(const std::string& id) const;
};

class BlockLibrary {
public:
    BlockLibrary() = default;
    // Part des blocs d'une bibliothèque déjà lue, sans les recopier : ceux de base, les mêmes pour tous les projets.
    explicit BlockLibrary(std::shared_ptr<const BlockLibrary> base);

    // Ajoute les blocs d'un document JSON. Les blocs invalides sont ignorés et signalés dans errors.
    void addFromJson(const Json& doc, const std::string& origin, std::vector<std::string>& errors);
    const BlockDef* find(const std::string& id) const;
    const ClassDef* findClass(Type t) const;   // propriétés et méthodes d'un type de valeur (0.19)
    Json toJson() const;   // { "categories": [...], "blocks": [...], "classes": [...] } pour l'éditeur

private:
    std::shared_ptr<const BlockLibrary> base_;   // partagée ; blocks_ et classes_ n'ont que ce qui s'y ajoute
    std::vector<BlockDef> blocks_;
    std::vector<ClassDef> classes_;
    std::map<std::string, std::size_t> index_;
    std::vector<std::string> categories_;        // toutes, celles de la base comprises
};

// Remplace les « $nom » d'un gabarit ($$ donne un $ littéral). resolve renvoie false pour un nom
// inconnu ; la fonction échoue alors et place ce nom dans unknown.
// « $*nom » et « $*nom{séparateur} » désignent une liste : resolve est appelée avec « *nom » et rend
// les éléments séparés par kListSeparator, que la fonction remplace par le séparateur demandé
// (une virgule et une espace à défaut).
const char kListSeparator = '\x1f';
bool expandTemplate(const std::string& tpl, const std::function<bool(const std::string&, std::string&)>& resolve,
                    std::string& out, std::string& unknown);

}  // namespace fl
