#include "util.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <ios>
#include <limits>
#include <set>
#include <sstream>
#include <system_error>

#if FL_WINDOWS
// RegGetValueW date de Windows Vista : des MinGW-w64 anciens visent Windows XP et ne la déclarent pas (voir app.cpp).
#if defined(_WIN32_WINNT) && _WIN32_WINNT < 0x0601
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#ifdef _MSC_VER
#pragma comment(lib, "advapi32.lib")
#endif
#endif

namespace fl {

const char* const kVersion = "0.62.0";

// ---------------------------------------------------------------------------------------------
// Chemins
// ---------------------------------------------------------------------------------------------

fs::path toPath(const std::string& utf8)
{
    return fs::u8path(utf8);
}

std::string fromPath(const fs::path& p)
{
    const auto s = p.generic_u8string();
    return std::string(s.begin(), s.end());
}

std::string nativePath(const fs::path& p)
{
    fs::path q = p;
    q.make_preferred();
    const auto s = q.u8string();
    return std::string(s.begin(), s.end());
}

#if FL_WINDOWS
std::wstring widen(const std::string& utf8)
{
    if (utf8.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), nullptr, 0);
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<std::size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), &w[0], n);
    return w;
}

std::string narrow(const std::wstring& wide)
{
    if (wide.empty()) return std::string();
    const int n = WideCharToMultiByte(CP_UTF8, 0, wide.data(), static_cast<int>(wide.size()), nullptr, 0, nullptr, nullptr);
    if (n <= 0) return std::string();
    std::string s(static_cast<std::size_t>(n), '\0');
    WideCharToMultiByte(CP_UTF8, 0, wide.data(), static_cast<int>(wide.size()), &s[0], n, nullptr, nullptr);
    return s;
}
#endif

// ---------------------------------------------------------------------------------------------
// Fichiers
// ---------------------------------------------------------------------------------------------

bool readFile(const fs::path& path, std::string& out)
{
    // Un dossier s'ouvre sans erreur sous POSIX : on n'accepte que les fichiers ordinaires.
    std::error_code ec;
    if (!fs::is_regular_file(path, ec)) return false;
    std::ifstream f(path, std::ios::binary);
    if (!f) return false;
    std::ostringstream ss;
    ss << f.rdbuf();
    out = ss.str();
    return true;
}

bool writeFile(const fs::path& path, const std::string& data, std::string* err)
{
    std::error_code ec;
    if (path.has_parent_path()) fs::create_directories(path.parent_path(), ec);
    // Écriture dans un fichier temporaire puis renommage : pas de fichier à moitié écrit.
    fs::path tmp = path;
    tmp += ".tmp";
    {
        std::ofstream f(tmp, std::ios::binary | std::ios::trunc);
        if (!f) {
            if (err) *err = "impossible d'écrire « " + nativePath(path) + " »";
            return false;
        }
        f.write(data.data(), static_cast<std::streamsize>(data.size()));
        f.flush();
        if (!f) {
            if (err) *err = "erreur d'écriture dans « " + nativePath(path) + " »";
            return false;
        }
    }
    if (!moveFile(tmp, path, ec)) {
        if (err) *err = "impossible de remplacer « " + nativePath(path) + " » (erreur " + std::to_string(ec.value()) + " du système)";
        fs::remove(tmp, ec);
        return false;
    }
    return true;
}

namespace {

// Un fichier à peine écrit est lu aussitôt par l'antivirus, l'indexation, la synchronisation : Windows refuse de le déplacer, de le
// remplacer ou de l'effacer tant qu'ils le tiennent, quelques millisecondes d'ordinaire. Refait le geste jusqu'à ce qu'il
// réussisse, deux secondes environ ; ailleurs, une seule fois.
template <class F>
bool insist(const F& done)
{
#if FL_WINDOWS
    for (int k = 0; k < 60; ++k) {
        if (done()) return true;
        Sleep(k < 20 ? 5 : 40);
    }
#endif
    return done();
}

}  // namespace

bool moveFile(const fs::path& from, const fs::path& to, std::error_code& ec)
{
    insist([&] {
        fs::rename(from, to, ec);
        std::error_code ignored;
        return !ec || !fs::exists(from, ignored);   // ce qui n'y est pas ne se déplacera pas mieux tout à l'heure
    });
    return !ec;
}

bool removeFile(const fs::path& path)
{
    return insist([&] {
        std::error_code ec;
        fs::remove(path, ec);
        return !fs::exists(path, ec) && !ec;   // effacé, mais encore tenu : Windows le dit inaccessible, et non absent
    });
}

// ---------------------------------------------------------------------------------------------
// Environnement
// ---------------------------------------------------------------------------------------------

std::string getEnv(const std::string& name)
{
#if FL_WINDOWS
    const std::wstring wname = widen(name);
    const DWORD n = GetEnvironmentVariableW(wname.c_str(), nullptr, 0);
    if (n == 0) return std::string();
    std::wstring buf(static_cast<std::size_t>(n), L'\0');
    const DWORD got = GetEnvironmentVariableW(wname.c_str(), &buf[0], n);
    buf.resize(static_cast<std::size_t>(got));
    return narrow(buf);
#else
    const char* v = std::getenv(name.c_str());
    return v ? std::string(v) : std::string();
#endif
}

std::string homeDir()
{
#if FL_WINDOWS
    return getEnv("USERPROFILE");
#else
    return getEnv("HOME");
#endif
}

std::vector<std::string> fileRoots()
{
    std::vector<std::string> roots;
#if FL_WINDOWS
    const DWORD drives = GetLogicalDrives();
    for (int k = 0; k < 26; ++k) {
        if (drives & (1UL << k)) roots.push_back(std::string(1, static_cast<char>('A' + k)) + ":\\");
    }
#else
    roots.push_back("/");
#endif
    return roots;
}

#if FL_WINDOWS
namespace {
// Un dossier de l'utilisateur, tel que « User Shell Folders » le range : c'est là que Windows écrit où sont le Bureau
// et les Documents, y compris quand OneDrive les a déplacés. La valeur est le plus souvent à développer
// (« %USERPROFILE%\Documents ») : elle est lue telle quelle, puis développée ici — demander les deux à RegGetValueW,
// le type REG_EXPAND_SZ et son développement, est refusé.
std::string shellFolder(const wchar_t* value)
{
    wchar_t raw[1024];
    DWORD size = sizeof raw;
    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders", value,
                     RRF_RT_REG_SZ | RRF_RT_REG_EXPAND_SZ | RRF_NOEXPAND, nullptr, raw, &size) != ERROR_SUCCESS)
        return std::string();
    wchar_t full[2048];
    const DWORD n = ExpandEnvironmentStringsW(raw, full, static_cast<DWORD>(sizeof full / sizeof full[0]));
    if (n == 0 || n > sizeof full / sizeof full[0]) return std::string();
    return narrow(full);
}
}  // namespace
#else
namespace {
// Les dossiers de l'utilisateur d'un bureau Linux : « user-dirs.dirs », où chaque ligne dit l'un d'eux
// (XDG_DESKTOP_DIR="$HOME/Bureau"). Rend le chemin de la clé, ou une chaîne vide.
std::string xdgFolder(const std::string& text, const std::string& key, const std::string& home)
{
    for (const std::string& raw : split(text, '\n')) {
        const std::string line = trim(raw);
        if (!startsWith(line, key + "=")) continue;
        std::string v = trim(line.substr(key.size() + 1));
        if (v.size() >= 2 && v.front() == '"' && v.back() == '"') v = v.substr(1, v.size() - 2);
        if (startsWith(v, "$HOME")) v = home + v.substr(5);
        return v.empty() || v[0] != '/' ? std::string() : v;
    }
    return std::string();
}
}  // namespace
#endif

std::vector<UserFolder> userFolders()
{
    std::vector<UserFolder> out;
    const std::string home = homeDir();
    if (home.empty()) return out;
    // Pour chacun : ce que dit le système, puis les noms d'usage dans le dossier personnel.
    struct Wanted {
        const char* id;
        std::string known;
        std::vector<std::string> names;
    };
#if FL_WINDOWS
    const std::vector<Wanted> wanted = {
        {"desktop", shellFolder(L"Desktop"), {"Desktop", "Bureau"}},
        {"documents", shellFolder(L"Personal"), {"Documents"}},
        {"downloads", shellFolder(L"{374DE290-123F-4565-9164-39C4925E467B}"), {"Downloads"}},
    };
#else
    std::string dirs;
    const std::string config = getEnv("XDG_CONFIG_HOME");
    readFile(toPath(config.empty() ? home + "/.config" : config) / "user-dirs.dirs", dirs);
    const std::vector<Wanted> wanted = {
        {"desktop", xdgFolder(dirs, "XDG_DESKTOP_DIR", home), {"Desktop", "Bureau"}},
        {"documents", xdgFolder(dirs, "XDG_DOCUMENTS_DIR", home), {"Documents"}},
        {"downloads", xdgFolder(dirs, "XDG_DOWNLOAD_DIR", home), {"Downloads", "Téléchargements"}},
    };
#endif
    for (const Wanted& w : wanted) {
        std::vector<fs::path> tries;
        if (!w.known.empty()) tries.push_back(toPath(w.known));
        for (const std::string& name : w.names) tries.push_back(toPath(home) / toPath(name));
        for (const fs::path& dir : tries) {
            std::error_code ec;
            // Le dossier personnel lui-même n'est pas son Bureau : un système sans bureau le dit ainsi (XDG).
            if (!fs::is_directory(dir, ec) || fs::equivalent(dir, toPath(home), ec)) continue;
            out.push_back({w.id, nativePath(dir.lexically_normal())});
            break;
        }
    }
    return out;
}

double unixTime(fs::file_time_type time)
{
    // Le C++17 n'a pas de conversion entre l'horloge des fichiers et celle du système : leur écart, pris une fois.
    static const auto skew = std::chrono::system_clock::now().time_since_epoch() -
                             std::chrono::duration_cast<std::chrono::system_clock::duration>(fs::file_time_type::clock::now().time_since_epoch());
    const auto sys = std::chrono::duration_cast<std::chrono::system_clock::duration>(time.time_since_epoch()) + skew;
    return static_cast<double>(std::chrono::duration_cast<std::chrono::seconds>(sys).count());
}

bool isHiddenEntry(const fs::path& p)
{
    const fs::path name = p.filename();
    if (!name.empty()) {
        const auto first = name.native()[0];
        if (first == '.' || first == '$') return true;
    }
#if FL_WINDOWS
    const DWORD attrs = GetFileAttributesW(widen(nativePath(p)).c_str());
    if (attrs != INVALID_FILE_ATTRIBUTES && (attrs & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)) != 0) return true;
#endif
    return false;
}

std::string fileStamp()
{
    const std::time_t now = std::time(nullptr);
    char buf[32] = "";
    // localtime n'est pas réentrante : ses appelants (le serveur) se suivent sous un même verrou.
    if (const std::tm* tm = std::localtime(&now)) std::strftime(buf, sizeof buf, "%Y-%m-%d %H.%M.%S", tm);
    return buf;
}

const char* platformName()
{
#if FL_WINDOWS
    return "windows";
#elif defined(__APPLE__)
    return "macos";
#else
    return "linux";
#endif
}

const char* exeSuffix()
{
#if FL_WINDOWS
    return ".exe";
#else
    return "";
#endif
}

fs::path executableDir()
{
#if FL_WINDOWS
    // Le chemin peut dépasser MAX_PATH : le tampon grandit tant qu'il est rempli.
    std::wstring buf(260, L'\0');
    for (;;) {
        const DWORD got = GetModuleFileNameW(nullptr, &buf[0], static_cast<DWORD>(buf.size()));
        if (got == 0) return fs::path();
        if (got < buf.size()) {
            buf.resize(static_cast<std::size_t>(got));
            break;
        }
        if (buf.size() >= 32768) return fs::path();
        buf.resize(buf.size() * 2);
    }
    return toPath(narrow(buf)).parent_path();
#elif defined(__linux__)
    std::error_code ec;
    const fs::path self = fs::read_symlink("/proc/self/exe", ec);
    return ec ? fs::path() : self.parent_path();
#else
    return fs::path();
#endif
}

bool isProgramAlias(const fs::path& p)
{
#if FL_WINDOWS
    const DWORD attrs = GetFileAttributesW(widen(nativePath(p)).c_str());
    return attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_REPARSE_POINT) != 0 && (attrs & FILE_ATTRIBUTE_DIRECTORY) == 0;
#else
    (void)p;
    return false;
#endif
}

std::vector<std::string> pathDirs()
{
#if FL_WINDOWS
    const char sep = ';';
#else
    const char sep = ':';
#endif
    std::vector<std::string> out;
    for (const std::string& dir : split(getEnv("PATH"), sep)) {
        std::string d = trim(dir);
        if (d.size() >= 2 && d.front() == '"' && d.back() == '"') d = d.substr(1, d.size() - 2);
        if (!d.empty()) out.push_back(d);
    }
    return out;
}

std::string findInPath(const std::string& program)
{
    const std::string file = program + exeSuffix();
    std::string alias;
    for (const std::string& d : pathDirs()) {
        std::error_code ec;
        const fs::path candidate = toPath(d) / toPath(file);
        if (fs::is_regular_file(candidate, ec)) return nativePath(candidate);
        if (alias.empty() && isProgramAlias(candidate)) alias = nativePath(candidate);
    }
    return alias;   // Windows en pose un pour Python même quand il n'est pas installé : un vrai passe toujours avant
}

// ---------------------------------------------------------------------------------------------
// Chaînes
// ---------------------------------------------------------------------------------------------

std::string trim(const std::string& s)
{
    std::size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t' || s[a] == '\r' || s[a] == '\n')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r' || s[b - 1] == '\n')) --b;
    return s.substr(a, b - a);
}

bool startsWith(const std::string& s, const std::string& prefix)
{
    return s.size() >= prefix.size() && s.compare(0, prefix.size(), prefix) == 0;
}

bool endsWith(const std::string& s, const std::string& suffix)
{
    return s.size() >= suffix.size() && s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0;
}

std::vector<std::string> split(const std::string& s, char sep)
{
    std::vector<std::string> out;
    std::size_t start = 0;
    for (;;) {
        const std::size_t pos = s.find(sep, start);
        if (pos == std::string::npos) {
            out.push_back(s.substr(start));
            break;
        }
        out.push_back(s.substr(start, pos - start));
        start = pos + 1;
    }
    return out;
}

std::string join(const std::vector<std::string>& parts, const std::string& sep)
{
    std::string out;
    for (std::size_t i = 0; i < parts.size(); ++i) {
        if (i) out += sep;
        out += parts[i];
    }
    return out;
}

std::string replaceAll(std::string s, const std::string& from, const std::string& to)
{
    if (from.empty()) return s;
    std::size_t pos = 0;
    while ((pos = s.find(from, pos)) != std::string::npos) {
        s.replace(pos, from.size(), to);
        pos += to.size();
    }
    return s;
}

std::string toLowerAscii(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

bool citesWord(const std::string& text, const std::string& word)
{
    const auto part = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
    for (std::size_t at = text.find(word); at != std::string::npos; at = text.find(word, at + 1)) {
        const bool before = at > 0 && part(text[at - 1]);
        const bool after = at + word.size() < text.size() && part(text[at + word.size()]);
        if (!before && !after) return true;
    }
    return false;
}

// ---------------------------------------------------------------------------------------------
// Noms et identifiants
// ---------------------------------------------------------------------------------------------

namespace {

// Décode un point de code UTF-8 ; avance i. Renvoie 0xFFFD si la séquence est invalide.
unsigned nextCodepoint(const std::string& s, std::size_t& i)
{
    const unsigned char c = static_cast<unsigned char>(s[i]);
    int extra = 0;
    unsigned cp = 0;
    if (c < 0x80) {
        ++i;
        return c;
    } else if ((c & 0xE0) == 0xC0) {
        extra = 1;
        cp = c & 0x1Fu;
    } else if ((c & 0xF0) == 0xE0) {
        extra = 2;
        cp = c & 0x0Fu;
    } else if ((c & 0xF8) == 0xF0) {
        extra = 3;
        cp = c & 0x07u;
    } else {
        ++i;
        return 0xFFFD;
    }
    ++i;
    for (int k = 0; k < extra; ++k) {
        if (i >= s.size() || (static_cast<unsigned char>(s[i]) & 0xC0) != 0x80) return 0xFFFD;
        cp = (cp << 6) | (static_cast<unsigned char>(s[i]) & 0x3Fu);
        ++i;
    }
    return cp;
}

const char* translit(unsigned cp)
{
    if (cp >= 0xC0 && cp <= 0xC5) return "A";
    if (cp == 0xC6) return "AE";
    if (cp == 0xC7) return "C";
    if (cp >= 0xC8 && cp <= 0xCB) return "E";
    if (cp >= 0xCC && cp <= 0xCF) return "I";
    if (cp == 0xD0) return "D";
    if (cp == 0xD1) return "N";
    if ((cp >= 0xD2 && cp <= 0xD6) || cp == 0xD8) return "O";
    if (cp >= 0xD9 && cp <= 0xDC) return "U";
    if (cp == 0xDD || cp == 0x178) return "Y";
    if (cp == 0xDF) return "ss";
    if (cp >= 0xE0 && cp <= 0xE5) return "a";
    if (cp == 0xE6) return "ae";
    if (cp == 0xE7) return "c";
    if (cp >= 0xE8 && cp <= 0xEB) return "e";
    if (cp >= 0xEC && cp <= 0xEF) return "i";
    if (cp == 0xF0) return "d";
    if (cp == 0xF1) return "n";
    if ((cp >= 0xF2 && cp <= 0xF6) || cp == 0xF8) return "o";
    if (cp >= 0xF9 && cp <= 0xFC) return "u";
    if (cp == 0xFD || cp == 0xFF) return "y";
    if (cp == 0x152) return "OE";
    if (cp == 0x153) return "oe";
    if (cp == 0xB5 || cp == 0x3BC) return "u";    // micro
    if (cp == 0xB0) return "deg";
    if (cp == 0x3C0) return "pi";
    if (cp == 0x394) return "delta";
    if (cp == 0x3A9) return "ohm";
    return nullptr;
}

}  // namespace

std::string asciiIdent(const std::string& utf8)
{
    std::string out;
    bool pendingSep = false;
    std::size_t i = 0;
    while (i < utf8.size()) {
        const unsigned cp = nextCodepoint(utf8, i);
        std::string piece;
        if ((cp >= '0' && cp <= '9') || (cp >= 'A' && cp <= 'Z') || (cp >= 'a' && cp <= 'z')) {
            piece.push_back(static_cast<char>(cp));
        } else if (const char* t = translit(cp)) {
            piece = t;
        }
        if (piece.empty()) {
            pendingSep = true;   // tout autre caractère devient un séparateur
            continue;
        }
        if (pendingSep && !out.empty()) out.push_back('_');
        pendingSep = false;
        out += piece;
    }
    return out;
}

namespace {

const std::set<std::string>& reservedWords()
{
    static const std::set<std::string> words = {
        "alignas", "alignof", "and", "and_eq", "asm", "auto", "bitand", "bitor", "bool", "break", "case", "catch",
        "char", "char8_t", "char16_t", "char32_t", "class", "compl", "concept", "const", "consteval", "constexpr",
        "constinit", "const_cast", "continue", "co_await", "co_return", "co_yield", "decltype", "default", "delete",
        "do", "double", "dynamic_cast", "else", "enum", "explicit", "export", "extern", "false", "float", "for",
        "friend", "goto", "if", "inline", "int", "long", "mutable", "namespace", "new", "noexcept", "not", "not_eq",
        "nullptr", "operator", "or", "or_eq", "private", "protected", "public", "register", "reinterpret_cast",
        "requires", "return", "short", "signed", "sizeof", "static", "static_assert", "static_cast", "struct",
        "switch", "template", "this", "thread_local", "throw", "true", "try", "typedef", "typeid", "typename",
        "union", "unsigned", "using", "virtual", "void", "volatile", "wchar_t", "while", "xor", "xor_eq",
        // Noms à éviter dans le code généré.
        "main", "std", "flrt", "flg", "flt", "args", "argc", "argv", "NULL", "EOF", "errno", "stdin", "stdout", "stderr",
        "int8_t", "int16_t", "int32_t", "int64_t", "uint8_t", "uint16_t", "uint32_t", "uint64_t", "size_t",
        // Macros de <windows.h>, qu'un bloc C++ du projet peut inclure avant le code du VI…
        "min", "max", "near", "far", "small", "hyper", "interface", "pascal", "cdecl", "IN", "OUT", "OPTIONAL",
        "CONST", "VOID", "ERROR", "NO_ERROR", "TRUE", "FALSE", "NEAR", "FAR", "DELETE", "STRICT", "THIS", "INFINITE",
        // … et de la bibliothèque C, que le runtime inclut toujours.
        "NAN", "INFINITY", "HUGE_VAL", "M_PI", "M_E", "assert", "RAND_MAX", "INT_MAX", "INT_MIN", "EXIT_SUCCESS",
        "EXIT_FAILURE"};
    return words;
}

}  // namespace

bool isCppReserved(const std::string& ident)
{
    return reservedWords().count(ident) != 0;
}

const std::vector<std::string>& cppReservedWords()
{
    static const std::vector<std::string> list(reservedWords().begin(), reservedWords().end());
    return list;
}

bool isPlainIdent(const std::string& s)
{
    if (s.empty() || (s[0] >= '0' && s[0] <= '9')) return false;
    for (const char c : s) {
        const bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
        if (!ok) return false;
    }
    return true;
}

std::string cppIdent(const std::string& label, const std::string& fallback)
{
    std::string id = asciiIdent(label);
    if (id.empty()) id = fallback;
    if (id[0] >= '0' && id[0] <= '9') id = "v" + id;
    if (isCppReserved(id)) id += "_";
    return id;
}

namespace {
// Ce qu'un nom de fichier ne peut pas contenir, sous Windows comme ailleurs. why : la raison du refus.
bool nameCharsOk(const std::string& name, std::string* why)
{
    for (const char ch : name) {
        const unsigned char c = static_cast<unsigned char>(ch);
        const char* msg = nullptr;
        if (c < 0x20 || c == 0x7F) msg = "le nom contient un caractère de contrôle";
        else if (ch == '<' || ch == '>' || ch == ':' || ch == '"' || ch == '/' || ch == '\\' || ch == '|' || ch == '?' || ch == '*')
            msg = "caractères interdits dans un nom : < > : \" / \\ | ? *";
        if (!msg) continue;
        if (why) *why = msg;
        return false;
    }
    return true;
}

// Noms de périphériques réservés par Windows (avec ou sans extension).
bool isDeviceName(const std::string& name)
{
    std::string stem = toLowerAscii(name.substr(0, name.find('.')));
    stem = trim(stem);
    static const std::set<std::string> devices = {"con", "prn", "aux", "nul", "com1", "com2", "com3", "com4", "com5",
                                                  "com6", "com7", "com8", "com9", "lpt1", "lpt2", "lpt3", "lpt4",
                                                  "lpt5", "lpt6", "lpt7", "lpt8", "lpt9"};
    return devices.count(stem) != 0;
}
}  // namespace

bool isValidName(const std::string& name, std::string* why)
{
    const auto fail = [&](const char* msg) {
        if (why) *why = msg;
        return false;
    };
    if (name.empty()) return fail("le nom est vide");
    if (name.size() > 96) return fail("le nom est trop long");
    if (name.front() == ' ' || name.back() == ' ') return fail("le nom ne doit pas commencer ni finir par une espace");
    if (name.front() == '.' || name.back() == '.') return fail("le nom ne doit pas commencer ni finir par un point");
    if (!nameCharsOk(name, why)) return false;
    if (asciiIdent(name).empty()) return fail("le nom doit contenir au moins une lettre ou un chiffre");
    if (isDeviceName(name)) return fail("ce nom est réservé par Windows");
    return true;
}

bool isValidFolderName(const std::string& name, std::string* why)
{
    const auto fail = [&](const char* msg) {
        if (why) *why = msg;
        return false;
    };
    if (name.empty()) return fail("le nom est vide");
    if (name.size() > 200) return fail("le nom est trop long");
    if (name.front() == ' ' || name.back() == ' ') return fail("le nom ne doit pas commencer ni finir par une espace");
    if (name.back() == '.') return fail("le nom ne doit pas finir par un point");
    if (!nameCharsOk(name, why)) return false;
    if (isDeviceName(name)) return fail("ce nom est réservé par Windows");
    return true;
}

// ---------------------------------------------------------------------------------------------
// Littéraux C++
// ---------------------------------------------------------------------------------------------

std::string cppStringLiteral(const std::string& s)
{
    std::string out = "\"";
    for (const char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20 || c == 0x7F) {
                    char buf[8];
                    std::snprintf(buf, sizeof buf, "\\%03o", c);   // octal : 3 chiffres, sans ambiguïté
                    out += buf;
                } else {
                    out.push_back(ch);   // UTF-8 conservé tel quel
                }
        }
    }
    out.push_back('"');
    return out;
}

std::string cppDoubleLiteral(double v)
{
    if (std::isnan(v)) return "std::numeric_limits<double>::quiet_NaN()";
    if (std::isinf(v)) return v > 0 ? "std::numeric_limits<double>::infinity()" : "(-std::numeric_limits<double>::infinity())";
    char buf[40];
    for (int prec = 15; prec <= 17; ++prec) {
        std::snprintf(buf, sizeof buf, "%.*g", prec, v);
        if (std::strtod(buf, nullptr) == v) break;
    }
    std::string s = buf;
    if (s.find_first_of(".eE") == std::string::npos) s += ".0";
    if (std::signbit(v)) s = "(" + s + ")";
    return s;
}

std::string cppFloatLiteral(float v)
{
    if (std::isnan(v)) return "std::numeric_limits<float>::quiet_NaN()";
    if (std::isinf(v)) return v > 0 ? "std::numeric_limits<float>::infinity()" : "(-std::numeric_limits<float>::infinity())";
    char buf[40];
    for (int prec = 6; prec <= 9; ++prec) {
        std::snprintf(buf, sizeof buf, "%.*g", prec, static_cast<double>(v));
        if (std::strtof(buf, nullptr) == v) break;
    }
    std::string s = buf;
    if (s.find_first_of(".eE") == std::string::npos) s += ".0";
    s += "f";
    if (std::signbit(v)) s = "(" + s + ")";
    return s;
}

std::string cppIntLiteral(int v)
{
    if (v == (-2147483647 - 1)) return "(-2147483647 - 1)";
    if (v < 0) return "(" + std::to_string(v) + ")";
    return std::to_string(v);
}

}  // namespace fl
