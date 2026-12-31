// codefiles.h — les fichiers C et C++ libres d'un projet : ce que contient son dossier code/, et les blocs qu'on en tire.
//
// Sur disque, dans le dossier code/ du projet et dans ses sous-dossiers :
//   code/<nom>.cpp, .cc, .cxx   du C++, compilé et lié avec le code généré
//   code/<nom>.c                du C, compilé en C
//   code/<nom>.h, .hpp, .hxx    un en-tête : chaque fonction qu'il déclare, et dont les types ont leur équivalent dans
//                               Filaire, devient un bloc de la famille « Fichiers C/C++ », d'identifiant « fn.<fonction> » (« fn.geo.aire »)
//
// Un fichier se nomme par son chemin dans code/, « / » entre les dossiers : « capteurs/sonde.cpp ». Le dossier code/ et chaque
// sous-dossier qui contient un en-tête sont des dossiers d'en-têtes de la compilation : #include "sonde.h" le trouve où qu'il soit.
//
// À l'inverse, un fichier de code/ appelle un VI en incluant son en-tête généré : #include "vi_Nom.h".
//
// Un projet purement textuel (textproject.h) n'a que ce dossier : ses fonctions ne deviennent pas des blocs, il a son propre
// main, et les textes qui accompagnent le code (LISEZMOI.md, donnees.csv) y figurent à côté de lui.
//
// La lecture d'un en-tête est ici celle du C++ (espaces de noms, références, std::string, std::vector), ce que cdecl.h, qui lit
// le C des DLL, ne fait pas. Elle ne cherche que des prototypes : le reste (classes, modèles, variables) est sauté. Elle ne
// développe pas les macros, et lit les deux branches d'un #if, sauf « #if 0 ».
#pragma once

#include <map>
#include <set>
#include <string>
#include <vector>

#include "json.h"
#include "util.h"

namespace fl {

extern const char* const kCodeDir;        // "code"
extern const char* const kCodeCategory;   // "Fichiers C/C++" : la famille de leurs blocs
const std::size_t kMaxCodeFile = 2 * 1024 * 1024;   // ce que l'éditeur accepte d'ouvrir et d'enregistrer

enum class CodeKind { None, C, Cpp, Header, Text };
// D'après l'extension ; None : ce n'est pas un fichier que Filaire montre. textual : avec ce qu'un projet textuel y ajoute, les
// morceaux de C++ qu'un en-tête inclut (.inl, .ipp, .tpp, .hh) et les textes qui ne se compilent pas (.md, .txt, .json…).
CodeKind codeKind(const std::string& fileName, bool textual = false);

struct CodeFunction {
    std::string name;       // avec ses espaces de noms : « geo::aire »
    std::string text;       // sa déclaration, sur une ligne
    std::string comment;    // le commentaire qui la précède, ou qui la suit sur sa ligne
    int line = 0;
    bool ok = false;        // elle devient un bloc
    std::string why;        // sinon, pourquoi
    Json block;             // sa définition de bloc
};

struct CodeFile {
    std::string name;                        // « outils.cpp », « capteurs/sonde.cpp »
    CodeKind kind = CodeKind::None;
    std::vector<CodeFunction> functions;     // d'un en-tête
    std::vector<std::string> viHeaders;      // les en-têtes de VI qu'il inclut : « vi_Main.h »
    int entry = 0;                           // la ligne où il définit main (entryLine), dans un projet textuel ; 0 : nulle part
    bool entrySure = false;                  // sans condition : hors de tout #if
    bool compiled() const { return kind == CodeKind::C || kind == CodeKind::Cpp; }
};

// L'identifiant du bloc d'une fonction : « fn.geo.aire » pour geo::aire.
std::string codeBlockId(const std::string& function);

// Les fonctions que déclare le texte d'un en-tête. file : son nom, que les blocs incluent.
std::vector<CodeFunction> readPrototypes(const std::string& text, const std::string& file);

// La ligne où un texte définit le point d'entrée d'un programme (main, wmain, WinMain, wWinMain) ; 0 : il n'en a pas.
// sure, s'il est donné : cette définition ne dépend d'aucun #if.
int entryLine(const std::string& text, bool* sure = nullptr);

// La ligne d'un texte où une fonction est appelée (definition : où elle est définie) ; à défaut la première qui la nomme ; 0 si
// aucune ne le fait. symbol : comme l'éditeur de liens la nomme, « geo::aire(double) ».
int symbolLine(const std::string& text, const std::string& symbol, bool definition = false);

// Ce qu'une source fait d'une fonction que l'IHM d'un projet textuel appelle (codeui.h) : des lignes, à partir de 1 ; 0, nulle part.
struct FunctionSeen {
    int defined = 0;   // elle la définit, à la portée du fichier ou dans un « extern "C" { … } »
    int hidden = 0;    // elle la définit hors d'atteinte des autres : « static », dans un espace de noms, dans une classe
    int named = 0;     // elle la nomme sans l'appeler : l'argument d'une macro, qui la définit peut-être, ou d'une fonction
};
// Ces fonctions dans une source, par leur nom ; celles dont elle ne dit rien n'y sont pas.
std::map<std::string, FunctionSeen> functionsSeen(const std::string& text, const std::set<std::string>& names);

// Les fichiers qu'un texte inclut, tels qu'il les nomme, hors des commentaires : « ui.h », « capteurs/sonde.h ».
std::vector<std::string> includedFiles(const std::string& text);

// Les fichiers du dossier code/ d'un projet et de ses sous-dossiers, dans l'ordre de leurs chemins ; folders reçoit ces
// sous-dossiers, même vides. textual : le projet est purement textuel. Un nom qui commence par un point est laissé de côté.
std::vector<CodeFile> loadCodeFiles(const fs::path& projectDir, std::vector<std::string>& warnings, std::vector<std::string>* folders = nullptr,
                                    bool textual = false);

// Les dossiers d'en-têtes de la compilation, relatifs à code/ : lui-même (""), puis chaque sous-dossier qui contient un en-tête.
std::vector<std::string> codeIncludeDirs(const std::vector<CodeFile>& files);

Json codeBlocks(const std::vector<CodeFile>& files);   // un document de blocs (BlockLibrary::addFromJson)
Json codeFileJson(const CodeFile& file);               // ce que l'éditeur en montre

// Un nom que Filaire donne à un nouveau fichier, avec ses dossiers (« capteurs/sonde.cpp ») : lettres sans accent, chiffres,
// « _ », « - » ou « . », une extension connue ; ni le nom d'un fichier généré, ni celui d'un en-tête du C, que le dossier
// code/ masquerait. textual : dans un projet textuel, où main.cpp est à l'utilisateur et où les autres textes ont leur place.
bool isCodeFileName(const std::string& name, std::string* why = nullptr, bool textual = false);
// De même, un nouveau dossier : « capteurs », « capteurs/usb ».
bool isCodeFolderName(const std::string& name, std::string* why = nullptr);
// Un chemin qui reste dans code/, quel que soit celui qui y a rangé le fichier : aucun « .. », aucun caractère interdit.
bool isCodePath(const std::string& path);

// Ce que contient un fichier tout juste créé.
std::string starterCodeFile(const std::string& name);

// Un texte est-il de l'UTF-8 bien formé, sans octet nul ?
bool isUtf8Text(const std::string& text);
// L'empreinte d'un contenu : l'éditeur la garde pour ne pas écraser ce qu'un autre programme a écrit depuis.
std::string contentDigest(const std::string& content);

}  // namespace fl
