// cdecl.h — lecture des déclarations C d'un en-tête (0.49) : ce qu'une DLL offre, tel que son .h le décrit.
//
// L'en-tête est celui du fournisseur, tel quel, ou quelques lignes écrites à la main. Un petit préprocesseur le lit
// d'abord : #define (simples et à paramètres, # et ## compris), #undef, #if / #ifdef / #ifndef / #elif / #else /
// #endif, #include "…" des en-têtes voisins, #pragma pack et ses équivalents de Windows (pshpack1.h, poppack.h).
// Il se place comme le compilateur de Windows : _WIN32, WIN32 et _MSC_VER sont définis, _WIN64 aussi pour un projet en
// 64 bits, et les types et les macros courants de windows.h (DWORD, HANDLE, LPCSTR, WINAPI, CALLBACK, CONST…), qu'un
// en-tête de DLL emploie sans les définir. Puis les déclarations : typedef, struct, union, enum, prototypes de
// fonctions, avec leurs conventions d'appel (__stdcall, __cdecl, WINAPI…), leurs attributs (__declspec,
// __attribute__, alignas), qui sont sautés, et les annotations SAL de Windows (_In_, _Out_writes_(n)…), gardées
// parce qu'elles disent le sens d'un pointeur et la taille d'un tampon. Le reste (variables, fonctions définies
// dans l'en-tête, C++) est sauté, et le plus souvent signalé.
//
// Les tailles sont celles de Windows en 64 bits : long sur 32 bits, une adresse sur 64, même pour un projet en 32 bits,
// où une broche « size_t » reste ainsi du même type. Le code généré n'en garde pas moins l'orthographe du C (« unsigned
// long », « size_t »), que le compilateur de chaque système sait lire.
#pragma once

#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace fl::cdecl {

enum class Kind { Void, Bool, Int, Float, Char, WChar, Enum, Record, Pointer, Array, Function, Unknown };
// Convention d'appel déclarée ; Default : aucune, celle de la bibliothèque.
enum class Call { Default, Cdecl, Stdcall, Fastcall, Vectorcall, Thiscall };

struct Type;
using TypeRef = std::shared_ptr<const Type>;

struct Param {
    std::string name;          // vide si la déclaration n'en donne pas
    TypeRef type;
    std::string sal;           // annotation SAL : « _In_ », « _Out_writes_ »… ; vide s'il n'y en a pas
    std::string salArg;        // son premier argument, tel qu'écrit : « dwBytesToRead »
    bool fromArray = false;    // écrit comme un tableau (« char nom[] »), qui est une adresse
};

struct Type {
    Kind kind = Kind::Unknown;
    int bytes = 0;                    // Bool, Int, Float, Char, WChar, Enum : la taille sous Windows 64 bits
    bool isSigned = true;
    bool pointerSized = false;        // size_t, intptr_t, ULONG_PTR… : la taille d'une adresse
    bool isConst = false;             // const sur ce niveau
    std::string spelling;             // ce que le C++ généré écrit : « unsigned long », « size_t », « double »
    std::vector<std::string> names;   // les typedef par où l'on est passé, du plus extérieur au plus intérieur
    TypeRef target;                   // Pointer : le pointé ; Array : l'élément ; Function : le résultat
    long long count = -1;             // Array : le nombre d'éléments, −1 pour « [] »
    int index = -1;                   // Record : rang dans Header::records ; Enum : dans Header::enums
    std::vector<Param> params;        // Function : ses paramètres
    bool variadic = false;
    Call call = Call::Default;
    std::string unknown;              // Unknown : le nom que rien ne définit, ou ce qui n'est pas pris en charge
};

struct Field {
    std::string name;
    TypeRef type;
    int bits = -1;   // champ de bits : sa largeur
    int line = 0;
};

struct Record {
    std::string tag;            // struct tag { … }
    std::string name;           // le nom du typedef qui la nomme, s'il y en a un ; sinon le tag
    bool isUnion = false;
    bool complete = false;      // sa liste de champs est connue
    int pack = 0;               // 0 : alignement naturel ; 1, 2, 4, 8, 16 : #pragma pack, ou __attribute__((packed)) (1)
    std::vector<Field> fields;
    int line = 0;
    std::string comment;
};

struct Enumerator {
    std::string name;
    long long value = 0;
};

struct EnumDef {
    std::string tag;
    std::string name;
    bool complete = false;
    std::vector<Enumerator> values;
    int line = 0;
    std::string comment;
};

struct Function {
    std::string name;
    TypeRef result;
    std::vector<Param> params;
    bool variadic = false;
    Call call = Call::Default;
    int line = 0;
    std::string file;           // vide : l'en-tête lui-même ; sinon l'en-tête voisin qu'il inclut
    std::string comment;        // le commentaire qui la précède, ou qui suit sa déclaration sur la même ligne
    std::string text;           // la déclaration telle qu'écrite, sur une ligne, macros développées
};

struct Constant {
    std::string name;
    enum class Of { Int, Float, String } of = Of::Int;
    long long i = 0;
    double f = 0;
    std::string s;
    int line = 0;
};

struct Diagnostic {
    int line = 0;
    std::string file;           // vide : l'en-tête lui-même
    std::string message;
    bool error = false;         // une faute qui écarte une déclaration ; sinon une remarque
};

struct Header {
    std::vector<Record> records;
    std::vector<EnumDef> enums;
    std::vector<Function> functions;
    std::vector<Constant> constants;
    std::map<std::string, TypeRef> typedefs;
    std::vector<Diagnostic> diagnostics;

    const Function* function(const std::string& name) const;
};

// Le texte d'un « #include "nom" » : vrai s'il est à portée (un en-tête voisin). Un include qui n'y est pas est ignoré.
using IncludeReader = std::function<bool(const std::string& name, std::string& text)>;

// Lit un en-tête. defines : des macros définies avant lui, « UNICODE » ou « NOM=valeur ». bits : l'architecture du programme.
Header parseHeader(const std::string& text, const std::vector<std::string>& defines = {}, const IncludeReader& reader = nullptr, int bits = 64);

// Le type tel qu'on l'écrit en C, pour l'affichage : « const char* », « DWORD* », « FT_DEVICE_LIST_INFO_NODE ». Avec
// un nom, une déclaration : « char nom[32] ».
std::string typeText(const TypeRef& t, const Header& h, const std::string& name = std::string());

// Le type sans ses typedef : celui que désigne t, au bout de la chaîne (les typedef sont déjà résolus à la lecture ;
// rend t lui-même, pour la symétrie).
inline const Type& resolved(const TypeRef& t) { return *t; }

}  // namespace fl::cdecl
