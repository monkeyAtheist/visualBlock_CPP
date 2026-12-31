// dll.h — les bibliothèques (DLL) d'un projet (0.49) : leur définition, ce que leurs fonctions deviennent.
//
// Sur disque, dans le dossier dll/ du projet :
//   dll/<nom>.json    la définition : le fichier de la DLL pour chaque système, l'en-tête, la convention d'appel par
//                     défaut, les chaînes (UTF-8 ou ANSI), la copie à côté du programme, les macros définies avant
//                     l'en-tête, et les fonctions qui deviennent des blocs, avec leurs réglages
//   dll/<nom>.h       l'en-tête : celui du fournisseur, tel quel, ou quelques déclarations écrites à la main
//   dll/<fichier>     la DLL elle-même, si on l'y range : le build la copie à côté de l'exécutable
//
// L'en-tête se lit à chaque chargement du projet (cdecl.h). Chaque fonction cochée devient un bloc de la famille
// « Bibliothèques », groupe <nom>, d'identifiant « dll.<nom>.<fonction> » ; chaque bibliothèque a aussi ses blocs
// « Charger », « Décharger » et « Chargée ? » (« dlllib.<nom>.load »…). Les struct et les enum que ces fonctions
// emploient deviennent des clusters et des énumérations du projet, ajoutés à ceux de types.json sans y être écrits :
// l'en-tête les tient à jour.
//
// Le C++ d'un bloc appelle une fonction de fl_dll_<nom>.h, en-tête généré : elle convertit les entrées vers les types
// du C (chaînes, tableaux, structures dans la disposition de la DLL), appelle la fonction par son adresse, que
// fl_dll.h trouve au premier appel, puis rend les sorties.
#pragma once

#include <map>
#include <memory>
#include <string>
#include <vector>

#include "cdecl.h"
#include "json.h"
#include "model.h"
#include "util.h"

namespace fl {

struct ProjectAnalysis;

extern const char* const kDllDir;      // "dll"
extern const int kDllFormat;           // le format des fichiers dll/<nom>.json que cette version écrit
extern const char* const kDllCategory; // "Bibliothèques" : la famille de leurs blocs

// Les réglages d'un paramètre, ce que la déclaration ne dit pas. Vide : le choix d'office.
//   dir       "in", "out" ou "inout" : ce que porte un pointeur
//   as        "number", "bool" : un entier ; "value", "array", "address" : un pointeur ; "string", "bytes", "address" :
//             un char*, un void*
//   size      la taille d'un tampon de sortie, en éléments : un nombre (« 256 »), le nom d'un paramètre entier, ou
//             « len:p », la longueur de l'entrée p
//   auto      un entier calculé, sans broche : « len:p », la longueur de l'entrée p ; « size:p », la taille du tampon p
//   encoding  "utf8" ou "ansi" : un char* ; vide, celui de la bibliothèque
struct DllParamOptions {
    std::string dir, as, size, autoValue, encoding;
    bool empty() const { return dir.empty() && as.empty() && size.empty() && autoValue.empty() && encoding.empty(); }
    Json toJson() const;
    static DllParamOptions fromJson(const Json& j);
};

struct DllFunctionDef {
    std::string name;
    std::string check;       // "", "nonzero", "negative", "zero" ou "null" : quand le résultat lève une erreur
    std::string resultAs;    // "", "number", "bool", "string", "address"
    std::map<std::string, DllParamOptions> params;
    Json toJson() const;
};

struct DllLibraryDef {
    std::string name;                     // le nom du fichier : dll/<nom>.json
    std::string description;
    std::string fileWindows;              // « ftd2xx.dll », un chemin absolu, ou relatif au dossier dll/
    std::string fileLinux;                // « libftd2xx.so »
    std::string fileMac;
    std::string header;                   // l'en-tête, dans dll/ : « ftd2xx.h »
    std::string convention = "c";         // "c" ou "stdcall" : celle d'une fonction que l'en-tête ne précise pas
    std::string encoding = "utf8";        // "utf8" ou "ansi" : les chaînes char*
    bool copy = true;                     // la DLL trouvée au build est copiée à côté de l'exécutable
    std::vector<std::string> defines;     // macros définies avant l'en-tête : « UNICODE », « NOM=1 »
    std::vector<DllFunctionDef> functions;

    Json toJson() const;
    const DllFunctionDef* function(const std::string& fname) const;
};

// Lit une définition. Faux, avec la raison, si elle est mal formée.
bool readLibraryDef(const Json& j, const std::string& name, DllLibraryDef& out, std::string& err);

// Ce qu'un paramètre devient. Un élément (ce que désigne un pointeur, ou la valeur elle-même) est un nombre, un booléen,
// une valeur d'énumération, un cluster ou une adresse.
enum class DllElem { Number, Bool, Enum, Cluster, Address };
enum class DllWay {
    Value,        // passé par valeur
    PtrIn,        // un pointeur vers une valeur d'entrée
    PtrOut,       // vers une valeur de sortie
    PtrInOut,     // vers une valeur d'entrée et de sortie
    ArrayIn,      // un tableau d'entrée
    ArrayOut,     // un tableau de sortie
    ArrayInOut,
    StringIn,     // une chaîne d'entrée (char*, wchar_t*)
    StringOut,    // un tampon de caractères rendu en chaîne
    StringInOut,
    Auto,         // un entier calculé : la longueur d'une entrée, la taille d'un tampon
};

struct DllArg {
    std::string cname;            // le nom du paramètre ; « p1 »… s'il n'en a pas
    std::string ctype;            // son type tel que le pointeur de fonction l'écrit : « unsigned long* », « const char* »
    DllWay way = DllWay::Value;
    DllElem elem = DllElem::Number;
    std::string elemC;            // le type C de l'élément : « double », « C_TPCANMsg », « void* », « char »
    std::string pinType;          // le type Filaire de la broche : « f64 », « TPCANMsg », « u8[] », « string »
    std::string inPin, outPin;    // identifiants des broches ; vides s'il n'y en a pas
    bool wide = false;            // une chaîne de wchar_t
    bool ansi = false;            // une chaîne char* dans la page de codes de Windows
    bool constTarget = false;     // le pointé est const
    bool bytes = false;           // un void* lu comme des octets
    std::string size;             // la taille d'un tampon de sortie (voir DllParamOptions)
    std::string autoValue;        // un entier calculé (voir DllParamOptions)
    // Pour la page : les réglages en vigueur et ceux qu'on peut choisir.
    DllParamOptions effective;
    std::vector<std::string> asChoices, dirChoices;
    bool sized = false;           // la taille s'y règle
    bool canAuto = false;         // il peut se calculer seul
    bool encoded = false;         // son codage s'y règle
};

struct DllFunction {
    std::string name;
    bool enabled = false;         // cochée : un bloc
    bool ok = false;              // prise en charge
    std::string why;              // sinon, pourquoi
    std::vector<std::string> notes;
    std::size_t declIndex = 0;    // rang dans header.functions ; size_t(-1) : absente de l'en-tête
    std::vector<DllArg> args;
    bool hasResult = false;
    DllArg result;                // way : Value (elem), StringOut (une chaîne rendue)
    std::vector<std::string> resultChoices;
    std::string call;             // "", "cdecl", "stdcall", "fastcall"
    std::string check;
    std::vector<std::string> checkChoices;
    Json block;                   // la définition du bloc, si elle est cochée et prise en charge
};

struct DllLibrary {
    DllLibraryDef def;
    bool defOk = true;            // la définition s'est lue
    bool headerFound = false;
    std::string headerText;
    cdecl::Header header;
    std::vector<DllFunction> functions;          // celles de l'en-tête, dans son ordre, puis celles cochées qu'il n'a plus
    std::vector<TypeDef> types;                  // les clusters et les énumérations que ses fonctions emploient
    std::map<int, std::string> recordTypes;      // rang d'une struct de l'en-tête → nom du cluster
    std::map<int, std::string> enumTypes;        // rang d'une enum → nom de l'énumération
    std::map<int, std::string> recordIdents;     // rang d'une struct → nom de sa struct C dans l'en-tête généré
    std::vector<int> recordOrder;                // les struct dans l'ordre où l'en-tête généré les écrit
    std::vector<std::string> warnings;
    fs::path dllFile;                            // le fichier de la DLL pour ce système, s'il est trouvé (copie)

    std::string ident() const;                   // le nom C++ : fldll_<nom>
    std::string generatedHeader() const;         // « fl_dll_<nom>.h »
    const DllFunction* function(const std::string& fname) const;
};

// Les bibliothèques du dossier dll/ d'un projet. takenTypes : les noms des types du projet, que celles-ci ne prennent pas ;
// bits : l'architecture du projet (« build.bits », options.h), pour laquelle un en-tête peut avoir d'autres types.
std::vector<std::shared_ptr<DllLibrary>> loadLibraries(const fs::path& projectDir, const std::vector<std::string>& takenTypes,
                                                       const std::string& bits, std::vector<std::string>& warnings);

// Une bibliothèque d'après sa définition et le texte de son en-tête : ce que la page montre pendant qu'on la modifie.
std::shared_ptr<DllLibrary> buildLibrary(const DllLibraryDef& def, const std::string& headerText, bool headerFound, const fs::path& dllDir,
                                         const std::vector<std::string>& takenTypes, const std::string& bits);

// Les blocs de ses fonctions cochées, et ses blocs de chargement : un document de blocs (BlockLibrary::addFromJson).
Json libraryBlocks(const DllLibrary& lib);

// Ce que l'éditeur en montre : la page (full) ou l'arbre du projet.
Json libraryJson(const DllLibrary& lib, bool full);

// fl_dll_<nom>.h. Le projet doit être sans erreur.
bool generateLibraryHeader(const DllLibrary& lib, const ProjectAnalysis& analysis, std::string& out, std::string& err);

// Un nom de bibliothèque permis : des lettres sans accent, des chiffres, « _ » ou « - », 40 au plus, une lettre d'abord.
bool isLibraryName(const std::string& name);

}  // namespace fl
