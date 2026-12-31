// util.h — chaînes, chemins UTF-8, fichiers, identifiants C++.
#pragma once

#include <filesystem>
#include <string>
#include <system_error>
#include <vector>

// FL_WINDOWS vaut 1 sous Windows. FL_FAKE_WINDOWS permet de contrôler la syntaxe des branches
// Windows sous Linux avec des en-têtes factices (voir tests/winstub).
#if defined(_WIN32) || defined(FL_FAKE_WINDOWS)
#define FL_WINDOWS 1
#else
#define FL_WINDOWS 0
#endif

namespace fl {

namespace fs = std::filesystem;

extern const char* const kVersion;

// --- Chemins : toutes les chaînes de l'outil sont en UTF-8, y compris sous Windows. ---
fs::path toPath(const std::string& utf8);
std::string fromPath(const fs::path& p);       // UTF-8, séparateurs « / »
std::string nativePath(const fs::path& p);     // UTF-8, séparateurs natifs (affichage, lignes de commande)

#if FL_WINDOWS
std::wstring widen(const std::string& utf8);
std::string narrow(const std::wstring& wide);
#endif

// --- Fichiers ---
bool readFile(const fs::path& path, std::string& out);
bool writeFile(const fs::path& path, const std::string& data, std::string* err = nullptr);
// Déplace un fichier ou un dossier, à la place de celui qui y est si c'est un fichier. Sous Windows, il insiste deux secondes
// environ quand un autre programme — un antivirus, OneDrive — tient le fichier à cet instant.
bool moveFile(const fs::path& from, const fs::path& to, std::error_code& ec);
// Efface un fichier, ou un dossier vide, avec la même insistance. Vrai : il n'y est plus.
bool removeFile(const fs::path& path);

// --- Environnement ---
std::string getEnv(const std::string& name);
// Dossier personnel de l'utilisateur, ou une chaîne vide.
std::string homeDir();
// Points de départ pour parcourir le disque : les lecteurs sous Windows (« C:\\ »…), « / » ailleurs.
std::vector<std::string> fileRoots();
// Les dossiers que l'utilisateur connaît, pour le navigateur de fichiers : son Bureau (« desktop »), ses Documents
// (« documents »), ses Téléchargements (« downloads »), là où le système dit qu'ils sont — le Bureau d'un compte que
// OneDrive sauvegarde est dans OneDrive, celui d'un Linux en français s'appelle « Bureau ». Seuls ceux qui existent.
struct UserFolder {
    std::string id;
    std::string path;   // UTF-8, séparateurs natifs
};
std::vector<UserFolder> userFolders();
// Un fichier ou un dossier que l'explorateur du système ne montre pas : son nom commence par un point ou par « $ » ;
// sous Windows, il porte aussi l'attribut « caché » ou « système » (AppData, ntuser.dat, desktop.ini).
bool isHiddenEntry(const fs::path& p);
// L'heure d'un fichier (fs::last_write_time), en secondes depuis 1970.
double unixTime(fs::file_time_type time);
// Date et heure locales sous une forme qui convient à un nom de fichier : « 2026-12-08 18.45.12 ».
std::string fileStamp();
// Cherche un exécutable dans le PATH ; renvoie son chemin complet ou une chaîne vide. Un alias (isProgramAlias) ne vaut que
// si aucun dossier n'a de vrai fichier de ce nom.
std::string findInPath(const std::string& program);
// Les dossiers du PATH, dans leur ordre.
std::vector<std::string> pathDirs();
// Sous Windows, un programme du Microsoft Store (Python) ne se voit que par un alias, dans un dossier du PATH : un fichier
// que le système lance, mais que rien ne peut lire ni examiner — la bibliothèque standard le dit absent. Faux ailleurs.
bool isProgramAlias(const fs::path& p);
// Le dossier où se trouve l'outil lui-même (filaire.exe) ; vide là où le système ne le dit pas.
fs::path executableDir();
const char* platformName();                    // "windows", "linux" ou "macos"
const char* exeSuffix();                       // ".exe" sous Windows, "" ailleurs

// --- Chaînes ---
std::string trim(const std::string& s);
bool startsWith(const std::string& s, const std::string& prefix);
bool endsWith(const std::string& s, const std::string& suffix);
std::vector<std::string> split(const std::string& s, char sep);
std::string join(const std::vector<std::string>& parts, const std::string& sep);
std::string replaceAll(std::string s, const std::string& from, const std::string& to);
std::string toLowerAscii(std::string s);
// Vrai si le texte contient le mot, entier : « e1 » est dans « e1 + e2 », pas dans « e10 ».
bool citesWord(const std::string& text, const std::string& word);

// --- Noms et identifiants ---
// Translittère une chaîne UTF-8 en [A-Za-z0-9_]* (« Température (°C) » -> « Temperature_degC »).
// Peut commencer par un chiffre et peut être vide.
std::string asciiIdent(const std::string& utf8);
// Identifiant C++ valide et non réservé, dérivé d'un libellé quelconque.
std::string cppIdent(const std::string& label, const std::string& fallback = "x");
bool isCppReserved(const std::string& ident);
// Vrai si « s » a la forme d'un nom C++ : des lettres sans accent, des chiffres ou « _ », sans chiffre en tête.
bool isPlainIdent(const std::string& s);
// Les noms que isCppReserved refuse, triés : l'éditeur s'en sert pour refuser un nom de broche dès sa saisie.
const std::vector<std::string>& cppReservedWords();
// Nom de projet ou de VI acceptable comme nom de fichier sur tous les systèmes.
bool isValidName(const std::string& name, std::string* why = nullptr);
// Nom acceptable pour un dossier que l'on crée, sur tous les systèmes : ce que isValidName exige d'un nom de fichier,
// sans ce qu'elle exige d'un nom de projet (une lettre ou un chiffre sans accent, pas de point en tête).
bool isValidFolderName(const std::string& name, std::string* why = nullptr);

// --- Littéraux C++ ---
std::string cppStringLiteral(const std::string& s);   // "..." avec échappements
std::string cppDoubleLiteral(double v);
std::string cppIntLiteral(int v);
std::string cppFloatLiteral(float v);   // un littéral float du C++ (0.39) : « 2.5f », « 1.0f »

}  // namespace fl
