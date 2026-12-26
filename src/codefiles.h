// codefiles.h — les fichiers C et C++ libres d'un projet : ce que contient son dossier code/, et les blocs qu'on en tire.
//
// Sur disque, dans le dossier code/ du projet, sans sous-dossier :
//   code/<nom>.cpp, .cc, .cxx   du C++, compilé et lié avec le code généré
//   code/<nom>.c                du C, compilé en C
//   code/<nom>.h, .hpp, .hxx    un en-tête : chaque fonction qu'il déclare, et dont les types ont leur équivalent dans
//                               Filaire, devient un bloc de la famille « Fichiers C/C++ », d'identifiant « fn.<fonction> » (« fn.geo.aire »)
//
// À l'inverse, un fichier de code/ appelle un VI en incluant son en-tête généré : #include "vi_Nom.h".
//
// La lecture d'un en-tête est ici celle du C++ (espaces de noms, références, std::string, std::vector), ce que cdecl.h, qui lit
// le C des DLL, ne fait pas. Elle ne cherche que des prototypes : le reste (classes, modèles, variables) est sauté. Elle ne
// développe pas les macros, et lit les deux branches d'un #if, sauf « #if 0 ».
#pragma once

#include <string>
#include <vector>

#include "json.h"
#include "util.h"

namespace fl {

extern const char* const kCodeDir;        // "code"
extern const char* const kCodeCategory;   // "Fichiers C/C++" : la famille de leurs blocs
const std::size_t kMaxCodeFile = 2 * 1024 * 1024;   // ce que l'éditeur accepte d'ouvrir et d'enregistrer

enum class CodeKind { None, C, Cpp, Header };
CodeKind codeKind(const std::string& fileName);   // d'après l'extension ; None : ce n'est pas un fichier de code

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
    std::string name;                        // « outils.cpp »
    CodeKind kind = CodeKind::None;
    std::vector<CodeFunction> functions;     // d'un en-tête
    std::vector<std::string> viHeaders;      // les en-têtes de VI qu'il inclut : « vi_Main.h »
};

// L'identifiant du bloc d'une fonction : « fn.geo.aire » pour geo::aire.
std::string codeBlockId(const std::string& function);

// Les fonctions que déclare le texte d'un en-tête. file : son nom, que les blocs incluent.
std::vector<CodeFunction> readPrototypes(const std::string& text, const std::string& file);

// Les fichiers du dossier code/ d'un projet, dans l'ordre de leurs noms.
std::vector<CodeFile> loadCodeFiles(const fs::path& projectDir, std::vector<std::string>& warnings);

Json codeBlocks(const std::vector<CodeFile>& files);   // un document de blocs (BlockLibrary::addFromJson)
Json codeFileJson(const CodeFile& file);               // ce que l'éditeur en montre

// Un nom que Filaire donne à un nouveau fichier : lettres sans accent, chiffres, « _ », « - » ou « . », une extension connue ;
// ni le nom d'un fichier généré, ni celui d'un en-tête du C, que le dossier code/ masquerait.
bool isCodeFileName(const std::string& name, std::string* why = nullptr);

// Ce que contient un fichier tout juste créé.
std::string starterCodeFile(const std::string& name);

// Un texte est-il de l'UTF-8 bien formé, sans octet nul ?
bool isUtf8Text(const std::string& text);
// L'empreinte d'un contenu : l'éditeur la garde pour ne pas écraser ce qu'un autre programme a écrit depuis.
std::string contentDigest(const std::string& content);

}  // namespace fl
