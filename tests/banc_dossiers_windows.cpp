// banc_dossiers_windows.cpp — la branche Windows de ce que l'outil dit du disque au navigateur de fichiers (util.cpp) :
// les dossiers de l'utilisateur (son Bureau, ses Documents, ses Téléchargements, là où « User Shell Folders » les
// range — dans OneDrive quand OneDrive les sauvegarde), les lecteurs, et ce que l'explorateur cache (les attributs
// « caché » et « système ») ; et un programme cherché dans le PATH, où ceux du Microsoft Store ne sont que des alias.
// Exécutée sous Linux contre un faux Windows : son registre, ses variables d'environnement, les attributs de ses fichiers.
//
// Les doublures reproduisent ce que la documentation de Windows dit de ces fonctions : RegGetValueW compte en octets,
// zéro compris, rend ERROR_MORE_DATA quand le tampon est trop court, refuse RRF_RT_REG_EXPAND_SZ sans RRF_NOEXPAND
// (ERROR_INVALID_PARAMETER) et un type que les drapeaux n'admettent pas (ERROR_UNSUPPORTED_TYPE) ;
// ExpandEnvironmentStringsW rend le nombre de caractères écrits, zéro compris, ou la taille qu'il faut, et laisse telle
// quelle une variable qui n'existe pas ; GetEnvironmentVariableW rend la longueur sans le zéro final, ou la taille qu'il
// faut, zéro compris.
//
// Les dossiers sont de vrais dossiers, créés sous la racine donnée en argument : le registre du banc écrit ses chemins
// avec des « / », que Windows admet, pour que std::filesystem les retrouve sous Linux. Les chemins écrits sont donnés
// depuis cette racine.
//
//   g++ -std=c++17 -DFL_FAKE_WINDOWS -I tests/winstub -I src tests/banc_dossiers_windows.cpp src/util.cpp
//       -Wl,--unresolved-symbols=ignore-all -o banc && ./banc <racine>          (sur une seule ligne)
//
// Chaque ligne écrite dit un fait, que tests/test_api.py compare à ce qui est attendu.
#include <algorithm>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "util.h"

#include <windows.h>

// ----------------------------------------------------------------------------------------------------------------------
// Le faux Windows
// ----------------------------------------------------------------------------------------------------------------------

namespace faux {

const DWORD kSz = 1;         // REG_SZ
const DWORD kExpandSz = 2;   // REG_EXPAND_SZ
const DWORD kDword = 4;      // REG_DWORD
const LSTATUS kInvalidParameter = 87;
const LSTATUS kMoreData = 234;
const LSTATUS kUnsupportedType = 1630;

struct Value {
    DWORD type;
    std::wstring text;
};

std::map<std::wstring, std::wstring> env;
std::map<std::wstring, Value> registry;          // « HKCU\<clé>\<valeur> »
std::map<std::wstring, DWORD> attributes;        // chemin -> attributs
std::vector<std::string> asked;                  // ce qui a été demandé au registre, dans l'ordre
DWORD drives = 0;

// UTF-8 vers les wchar_t de Linux (UTF-32) et retour : les doublures ne peuvent pas passer par ce qu'elles servent.
std::wstring wide(const std::string& s)
{
    std::wstring out;
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        const int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
        unsigned long cp = n == 1 ? c : c & (0xFFu >> (n + 1));
        for (int k = 1; k < n && i + static_cast<std::size_t>(k) < s.size(); ++k) cp = (cp << 6) | (static_cast<unsigned char>(s[i + static_cast<std::size_t>(k)]) & 0x3Fu);
        out.push_back(static_cast<wchar_t>(cp));
        i += static_cast<std::size_t>(n);
    }
    return out;
}

std::string utf8(const std::wstring& w)
{
    std::string out;
    for (const wchar_t ch : w) {
        const unsigned long cp = static_cast<unsigned long>(ch);
        if (cp < 0x80) {
            out.push_back(static_cast<char>(cp));
        } else if (cp < 0x800) {
            out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else if (cp < 0x10000) {
            out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else {
            out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        }
    }
    return out;
}

// « %NOM% » remplacé par la variable ; une variable qui n'existe pas reste telle quelle.
std::wstring expanded(const std::wstring& text)
{
    std::wstring out;
    for (std::size_t i = 0; i < text.size();) {
        const std::size_t end = text[i] == L'%' ? text.find(L'%', i + 1) : std::wstring::npos;
        const auto it = end == std::wstring::npos ? env.end() : env.find(text.substr(i + 1, end - i - 1));
        if (it == env.end()) {
            out.push_back(text[i++]);
            continue;
        }
        out += it->second;
        i = end + 1;
    }
    return out;
}

void reset()
{
    env.clear();
    registry.clear();
    attributes.clear();
    asked.clear();
    drives = 0;
}

}  // namespace faux

int MultiByteToWideChar(UINT page, DWORD, LPCCH text, int size, LPWSTR out, int room)
{
    if (page != CP_UTF8) return 0;
    const std::wstring w = faux::wide(std::string(text, static_cast<std::size_t>(size)));
    if (room == 0) return static_cast<int>(w.size());
    if (static_cast<int>(w.size()) > room) return 0;
    std::copy(w.begin(), w.end(), out);
    return static_cast<int>(w.size());
}

int WideCharToMultiByte(UINT page, DWORD, LPCWSTR text, int size, LPSTR out, int room, LPCCH, LPBOOL)
{
    if (page != CP_UTF8) return 0;
    const std::string s = faux::utf8(std::wstring(text, static_cast<std::size_t>(size)));
    if (room == 0) return static_cast<int>(s.size());
    if (static_cast<int>(s.size()) > room) return 0;
    std::copy(s.begin(), s.end(), out);
    return static_cast<int>(s.size());
}

DWORD GetEnvironmentVariableW(LPCWSTR name, LPWSTR buffer, DWORD size)
{
    const auto it = faux::env.find(name);
    if (it == faux::env.end()) return 0;
    const std::wstring& v = it->second;
    if (v.size() + 1 > size) return static_cast<DWORD>(v.size() + 1);   // la taille qu'il faut, zéro compris
    std::copy(v.begin(), v.end(), buffer);
    buffer[v.size()] = L'\0';
    return static_cast<DWORD>(v.size());
}

DWORD ExpandEnvironmentStringsW(LPCWSTR source, LPWSTR out, DWORD room)
{
    const std::wstring text = faux::expanded(source);
    if (text.size() + 1 > room) return static_cast<DWORD>(text.size() + 1);   // la taille qu'il faut, zéro compris
    std::copy(text.begin(), text.end(), out);
    out[text.size()] = L'\0';
    return static_cast<DWORD>(text.size() + 1);
}

LSTATUS RegGetValueW(HKEY root, LPCWSTR key, LPCWSTR value, DWORD flags, LPDWORD type, void* data, LPDWORD size)
{
    const std::wstring where = (root == HKEY_CURRENT_USER ? L"HKCU\\" : L"?\\") + std::wstring(key ? key : L"");
    std::string said = faux::utf8(where) + "|" + faux::utf8(value ? value : L"(valeur par défaut)") + "|";
    if (flags & RRF_RT_REG_SZ) said += "REG_SZ ";
    if (flags & RRF_RT_REG_EXPAND_SZ) said += "REG_EXPAND_SZ ";
    said += (flags & RRF_NOEXPAND) ? "sans développer" : "développé";
    if (flags & ~static_cast<DWORD>(RRF_RT_REG_SZ | RRF_RT_REG_EXPAND_SZ | RRF_NOEXPAND)) said += " et autre chose";
    faux::asked.push_back(said);
    if ((flags & RRF_RT_REG_EXPAND_SZ) && !(flags & RRF_NOEXPAND)) return faux::kInvalidParameter;
    if (value == nullptr || size == nullptr) return faux::kInvalidParameter;
    const auto it = faux::registry.find(where + L"\\" + value);
    if (it == faux::registry.end()) return ERROR_FILE_NOT_FOUND;
    const faux::Value& v = it->second;
    const bool allowed = (v.type == faux::kSz && (flags & RRF_RT_REG_SZ)) || (v.type == faux::kExpandSz && (flags & (RRF_RT_REG_EXPAND_SZ | RRF_RT_REG_SZ)));
    if (!allowed) return faux::kUnsupportedType;
    // Une valeur à développer, demandée comme un texte ordinaire : Windows la développe ; sinon elle est rendue telle quelle.
    const bool raw = v.type == faux::kSz || (flags & RRF_NOEXPAND);
    const std::wstring text = raw ? v.text : faux::expanded(v.text);
    const std::size_t bytes = (text.size() + 1) * sizeof(wchar_t);
    const DWORD room = *size;
    *size = static_cast<DWORD>(bytes);
    if (type) *type = raw ? v.type : faux::kSz;
    if (data == nullptr) return ERROR_SUCCESS;
    if (bytes > room) return faux::kMoreData;
    std::memcpy(data, text.c_str(), bytes);
    return ERROR_SUCCESS;
}

DWORD GetFileAttributesW(LPCWSTR path)
{
    const auto it = faux::attributes.find(path);
    return it == faux::attributes.end() ? INVALID_FILE_ATTRIBUTES : it->second;
}

DWORD GetLogicalDrives()
{
    return faux::drives;
}

// ----------------------------------------------------------------------------------------------------------------------
// Le banc
// ----------------------------------------------------------------------------------------------------------------------

namespace {

namespace fs = std::filesystem;

std::string root;   // la racine du banc, avec son « / » final

const wchar_t* const kShell = L"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders\\";

// Un chemin tel que l'outil le rend, dit depuis la racine du banc.
std::string seen(const std::string& path)
{
    return path.compare(0, root.size(), root) == 0 ? "<racine>/" + path.substr(root.size()) : path;
}

// Un compte neuf : son dossier personnel, les dossiers qui existent, ce que dit le registre.
void account(const std::vector<std::string>& dirs, const std::vector<std::pair<std::wstring, faux::Value>>& values)
{
    faux::reset();
    fs::remove_all(fs::u8path(root + "Users"));
    for (const std::string& d : dirs) fs::create_directories(fs::u8path(root + "Users/jerry/" + d));
    fs::create_directories(fs::u8path(root + "Users/jerry"));
    faux::env[L"USERPROFILE"] = faux::wide(root + "Users/jerry");
    for (const auto& v : values) faux::registry[std::wstring(kShell) + v.first] = v.second;
}

void say(const char* what)
{
    const std::vector<fl::UserFolder> found = fl::userFolders();
    if (found.empty()) std::printf("%s|aucun\n", what);
    for (const fl::UserFolder& f : found) std::printf("%s|%s=%s\n", what, f.id.c_str(), seen(f.path).c_str());
}

faux::Value expand(const wchar_t* text) { return {faux::kExpandSz, text}; }
faux::Value plain(const std::wstring& text) { return {faux::kSz, text}; }

const wchar_t* const kDownloads = L"{374DE290-123F-4565-9164-39C4925E467B}";

}  // namespace

int main(int argc, char** argv)
{
    if (argc < 2) return 2;
    root = std::string(argv[1]) + "/";

    // Un compte que OneDrive sauvegarde : le Bureau et les Documents sont dans OneDrive, et c'est le registre qui le dit.
    // Les anciens dossiers, restés vides dans le dossier personnel, ne sont pas pris à leur place.
    account({"OneDrive/Bureau", "OneDrive/Documents", "Downloads", "Desktop", "Documents"},
            {{L"Desktop", expand(L"%USERPROFILE%/OneDrive/Bureau")}, {L"Personal", expand(L"%USERPROFILE%/OneDrive/Documents")}, {kDownloads, expand(L"%USERPROFILE%/Downloads")}});
    say("onedrive");
    for (const std::string& line : faux::asked) std::printf("registre|%s\n", line.c_str());

    // Une valeur écrite en toutes lettres (REG_SZ), avec un nom accentué.
    account({"Mes mesures été", "Documents"}, {});
    faux::registry[std::wstring(kShell) + L"Personal"] = plain(faux::wide(root + "Users/jerry/Mes mesures été"));
    say("en clair");

    // Le registre ne dit rien : les noms d'usage, dans le dossier personnel — « Desktop », ou « Bureau ».
    account({"Bureau", "Documents"}, {});
    say("registre muet");

    // Une valeur qui ne mène nulle part, une variable qui n'existe pas, un type qui n'est pas un texte : les noms d'usage.
    account({"Desktop", "Documents", "Downloads"},
            {{L"Desktop", expand(L"%USERPROFILE%/Parti")}, {L"Personal", expand(L"%NULLE_PART%/Documents")}, {kDownloads, {faux::kDword, L"7"}}});
    say("valeurs sans suite");

    // Le dossier personnel n'est pas son propre Bureau.
    account({"Documents"}, {{L"Desktop", expand(L"%USERPROFILE%")}});
    say("le dossier personnel");

    // Une valeur plus longue que ce que l'outil lit : elle est écartée, sans rien écraser.
    account({"Desktop"}, {{L"Desktop", plain(std::wstring(3000, L'x'))}});
    say("valeur trop longue");

    // Sans dossier personnel : rien.
    account({"Desktop"}, {});
    faux::env.clear();
    say("sans dossier personnel");

    // Les lecteurs.
    faux::reset();
    faux::drives = (1UL << 2) | (1UL << 3) | (1UL << 25);
    std::string drives;
    for (const std::string& d : fl::fileRoots()) drives += (drives.empty() ? "" : " ") + d;
    std::printf("lecteurs|%s\n", drives.c_str());

    // Ce que l'explorateur cache : un nom qui commence par un point ou par « $ », l'attribut « caché », l'attribut
    // « système » ; un dossier ordinaire se voit, un fichier dont on ne sait rien aussi.
    faux::reset();
    faux::attributes[L"C:/Users/jerry/AppData"] = FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_HIDDEN;
    faux::attributes[L"C:/Users/jerry/ntuser.dat"] = FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM;
    faux::attributes[L"C:/Users/jerry/Bureau/desktop.ini"] = FILE_ATTRIBUTE_SYSTEM;
    faux::attributes[L"C:/Users/jerry/Documents"] = FILE_ATTRIBUTE_DIRECTORY;
    faux::attributes[L"C:/Users/jerry/Mesures été/relevé.csv"] = FILE_ATTRIBUTE_NORMAL;
    for (const char* path : {"C:/Users/jerry/AppData", "C:/Users/jerry/ntuser.dat", "C:/Users/jerry/Bureau/desktop.ini", "C:/Users/jerry/Documents",
                             "C:/Users/jerry/Mesures été/relevé.csv", "C:/Users/jerry/.gitconfig", "C:/$Recycle.Bin", "C:/Users/jerry/inconnu.txt"})
        std::printf("caché|%s|%s\n", path, fl::isHiddenEntry(fl::toPath(path)) ? "oui" : "non");

    // Un programme cherché dans le PATH. Le dossier WindowsApps vient d'abord ; ses fichiers sont des alias : un point
    // d'analyse, que rien d'autre que ses attributs ne montre (ici, aucun fichier). Un vrai programme passe avant, même d'un
    // dossier plus loin ; un dossier n'en est pas un, qu'il soit une jonction ou non.
    faux::reset();
    faux::env[L"PATH"] = faux::wide(root + "WindowsApps;\"" + root + "mes outils\";;" + root + "absent");
    fs::create_directories(fs::u8path(root + "mes outils/dossier.exe"));
    for (const char* name : {"python.exe", "7z.exe"}) std::fclose(std::fopen((root + "mes outils/" + name).c_str(), "w"));
    const DWORD alias = 0x20 | FILE_ATTRIBUTE_REPARSE_POINT;   // l'attribut « archive » en plus, tel que Windows le rend
    for (const char* name : {"python.exe", "python3.exe"}) faux::attributes[faux::wide(root + "WindowsApps/" + name)] = alias;
    faux::attributes[faux::wide(root + "WindowsApps/jonction.exe")] = alias | FILE_ATTRIBUTE_DIRECTORY;
    faux::attributes[faux::wide(root + "WindowsApps/illisible.exe")] = FILE_ATTRIBUTE_NORMAL;
    for (const char* name : {"python", "python3", "7z", "dossier", "jonction", "illisible", "absent"})
        std::printf("dans le PATH|%s|%s\n", name, seen(fl::findInPath(name)).c_str());
    return 0;
}
