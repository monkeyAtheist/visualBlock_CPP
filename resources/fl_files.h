// fl_files.h — chemins, fichiers et dossiers des programmes générés par Filaire (famille Fichiers).
// En-tête seul, C++17 : il s'appuie sur <filesystem>. Copié tel quel dans build/gen, inclus par les
// VI qui s'en servent.
//
// Un chemin est une chaîne UTF-8. Il est converti pour le système : sous Windows, ce sont les
// fonctions à caractères larges qui le reçoivent, si bien qu'un nom de fichier peut avoir des
// accents. Une opération qui échoue lève une erreur de code -3 (kFileError), dont le message cite le
// chemin et la cause, en français.
#pragma once

#include <cerrno>
#include <cstring>
#include <filesystem>
#include <initializer_list>
#include <system_error>

#include "fl_runtime.h"
#include "fl_text.h"

#if defined(_WIN32)
struct HINSTANCE__;
extern "C" __declspec(dllimport) unsigned long __stdcall GetModuleFileNameW(HINSTANCE__*, wchar_t*, unsigned long);
#else
#include <unistd.h>
#endif

namespace flrt {

// Code des erreurs de fichier et de dossier.
constexpr int32_t kFileError = -3;

inline std::filesystem::path to_path(const std::string& s) { return std::filesystem::u8path(s); }
inline std::string from_path(const std::filesystem::path& p) { return p.u8string(); }

// Cause d'un échec, en français : le message du système serait dans sa langue et dans sa page de codes.
inline std::string failure_reason(const std::error_code& ec)
{
    if (ec == std::errc::no_such_file_or_directory) return "introuvable";
    if (ec == std::errc::permission_denied || ec == std::errc::operation_not_permitted)
        return "accès refusé (droits insuffisants, ou fichier ouvert par un autre programme)";
    if (ec == std::errc::file_exists) return "il existe déjà";
    if (ec == std::errc::directory_not_empty) return "le dossier n'est pas vide";
    if (ec == std::errc::is_a_directory) return "c'est un dossier";
    if (ec == std::errc::not_a_directory) return "un élément du chemin n'est pas un dossier";
    if (ec == std::errc::no_space_on_device) return "plus de place sur le disque";
    if (ec == std::errc::read_only_file_system) return "le support est en lecture seule";
    if (ec == std::errc::filename_too_long) return "chemin trop long";
    if (ec == std::errc::device_or_resource_busy) return "fichier ou dossier occupé";
    if (ec == std::errc::invalid_argument) return "chemin incorrect";
    return "erreur du système " + std::to_string(ec.value());
}

// La dernière erreur de la bibliothèque C (fopen, fread…).
inline std::error_code last_error() { return std::error_code(errno, std::generic_category()); }

// Lève l'erreur d'une opération : « impossible de lire le fichier « C:\essai.txt » : introuvable ».
[[noreturn]] inline void file_failure(const std::string& what, const std::string& path, const std::error_code& ec, const char* where)
{
    throw Error(kFileError, what + (path.empty() ? std::string() : " « " + path + " »") + " : " + failure_reason(ec), where);
}

inline std::FILE* open_file(const std::filesystem::path& p, const char* mode)
{
#if defined(_WIN32)
    std::wstring wide_mode;
    for (const char* c = mode; *c; ++c) wide_mode += static_cast<wchar_t>(*c);
    return _wfopen(p.wstring().c_str(), wide_mode.c_str());
#else
    return std::fopen(p.c_str(), mode);
#endif
}

// Sans le séparateur final, sauf pour une racine : C:\Temp\ -> C:\Temp.
inline std::filesystem::path without_trailing_separator(const std::filesystem::path& p)
{
    return !p.has_filename() && p.has_relative_path() ? p.parent_path() : p;
}

// ----------------------------------------------------------------------------------------
// Chemins
// ----------------------------------------------------------------------------------------

// « Dossier de l'exécutable ».
inline std::string executable_folder(const char* where)
{
#if defined(_WIN32)
    std::wstring buffer(260, L'\0');
    for (;;) {
        const unsigned long n = GetModuleFileNameW(nullptr, &buffer[0], static_cast<unsigned long>(buffer.size()));
        if (n == 0) file_failure("impossible de trouver le chemin de l'exécutable", "", std::make_error_code(std::errc::no_such_file_or_directory), where);
        if (n < buffer.size()) {
            buffer.resize(n);
            break;
        }
        buffer.resize(buffer.size() * 2);
    }
    return from_path(std::filesystem::path(buffer).parent_path());
#else
    std::string buffer(256, '\0');
    for (;;) {
        const ssize_t n = readlink("/proc/self/exe", &buffer[0], buffer.size());
        if (n < 0) file_failure("impossible de trouver le chemin de l'exécutable", "/proc/self/exe", last_error(), where);
        if (static_cast<std::size_t>(n) < buffer.size()) {
            buffer.resize(static_cast<std::size_t>(n));
            break;
        }
        buffer.resize(buffer.size() * 2);
    }
    return from_path(std::filesystem::path(buffer).parent_path());
#endif
}

// « Dossier du projet » : Filaire range l'exécutable dans <projet>/build/bin ; ailleurs, c'est le
// dossier de l'exécutable.
inline std::string project_folder(const char* where)
{
    const std::filesystem::path folder = to_path(executable_folder(where));
    if (folder.filename() == "bin" && folder.parent_path().filename() == "build") return from_path(folder.parent_path().parent_path());
    return from_path(folder);
}

// « Dossier courant » : celui d'où les chemins relatifs partent.
inline std::string current_folder(const char* where)
{
    std::error_code ec;
    const std::filesystem::path p = std::filesystem::current_path(ec);
    if (ec) file_failure("impossible de lire le dossier courant", "", ec, where);
    return from_path(p);
}

// « Dossier temporaire ».
inline std::string temporary_folder(const char* where)
{
    std::error_code ec;
    const std::filesystem::path p = std::filesystem::temp_directory_path(ec);
    if (ec) file_failure("impossible de trouver le dossier temporaire", "", ec, where);
    return from_path(without_trailing_separator(p));
}

// « Dossier personnel » : USERPROFILE sous Windows, HOME ailleurs.
inline std::string home_folder(const char* where)
{
#if defined(_WIN32)
    const std::string name = "USERPROFILE";
#else
    const std::string name = "HOME";
#endif
    std::string value;
    if (!environment_variable(name, value) || value.empty())
        throw Error(kFileError, "dossier personnel introuvable : la variable d'environnement " + name + " n'est pas définie", where);
    return value;
}

// « Construire un chemin » : les morceaux, réunis par le séparateur du système. Un morceau vide
// est sauté ; un morceau absolu (C:\…, /…) repart de lui-même.
inline std::string path_join(std::initializer_list<std::string> parts)
{
    std::filesystem::path p;
    for (const std::string& part : parts)
        if (!part.empty()) p /= to_path(part);
    return from_path(p.make_preferred());
}

// « Découper un chemin ».
inline void path_split(const std::string& path, std::string& folder, std::string& name, std::string& base, std::string& extension)
{
    const std::filesystem::path p = to_path(path);
    folder = from_path(p.parent_path());
    name = from_path(p.filename());
    base = from_path(p.stem());
    extension = from_path(p.extension());
}

// « Changer l'extension » : avec ou sans le point ; vide, elle est retirée.
inline std::string with_extension(const std::string& path, const std::string& extension)
{
    std::filesystem::path p = to_path(path);
    p.replace_extension(to_path(extension));
    return from_path(p);
}

// « Chemin absolu » : à partir du dossier courant, sans . ni ..
inline std::string absolute_path(const std::string& path, const char* where)
{
    std::error_code ec;
    const std::filesystem::path p = std::filesystem::absolute(to_path(path), ec);
    if (ec) file_failure("impossible de rendre absolu le chemin", path, ec, where);
    return from_path(p.lexically_normal());
}

// ----------------------------------------------------------------------------------------
// Lire et écrire
// ----------------------------------------------------------------------------------------

// Contenu brut d'un fichier.
inline std::string file_bytes(const std::string& path, const char* where)
{
    const std::filesystem::path p = to_path(path);
    std::error_code ec;
    if (std::filesystem::is_directory(p, ec))
        file_failure("impossible de lire le fichier", path, std::make_error_code(std::errc::is_a_directory), where);
    std::FILE* f = open_file(p, "rb");
    if (!f) file_failure("impossible de lire le fichier", path, last_error(), where);
    std::string data;
    char buffer[16384];
    for (std::size_t n; (n = std::fread(buffer, 1, sizeof buffer, f)) > 0;) data.append(buffer, n);
    const bool failed = std::ferror(f) != 0;
    const std::error_code cause = last_error();
    std::fclose(f);
    if (failed) file_failure("erreur de lecture du fichier", path, cause, where);
    return data;
}

// UTF-8 valide : séquences les plus courtes, sans moitié de paire UTF-16, jusqu'à U+10FFFF.
inline bool valid_utf8(const std::string& s)
{
    const auto byte = [&](std::size_t k) { return static_cast<unsigned char>(s[k]); };
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = byte(i);
        if (c < 0x80u) {
            ++i;
            continue;
        }
        std::size_t more = 0;
        unsigned char low = 0x80u;
        unsigned char high = 0xBFu;
        if (c >= 0xC2u && c <= 0xDFu) more = 1;
        else if (c == 0xE0u) more = 2, low = 0xA0u;
        else if (c == 0xEDu) more = 2, high = 0x9Fu;
        else if (c >= 0xE1u && c <= 0xEFu) more = 2;
        else if (c == 0xF0u) more = 3, low = 0x90u;
        else if (c == 0xF4u) more = 3, high = 0x8Fu;
        else if (c >= 0xF1u && c <= 0xF3u) more = 3;
        else return false;
        if (i + more >= s.size()) return false;
        if (byte(i + 1) < low || byte(i + 1) > high) return false;
        for (std::size_t k = 2; k <= more; ++k)
            if ((byte(i + k) & 0xC0u) != 0x80u) return false;
        i += more + 1;
    }
    return true;
}

// Windows-1252, l'« ANSI » des Windows d'Europe de l'Ouest -> UTF-8. Les cinq octets qu'il n'attribue
// pas donnent le caractère de même code, comme sous Windows.
inline std::string from_windows_1252(const std::string& s)
{
    static const uint16_t high[32] = {0x20AC, 0x0081, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160,
                                      0x2039, 0x0152, 0x008D, 0x017D, 0x008F, 0x0090, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022,
                                      0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0x009D, 0x017E, 0x0178};
    std::string out;
    out.reserve(s.size() + s.size() / 8);
    for (const char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (c < 0x80u) out += ch;
        else append_utf8(out, c < 0xA0u ? static_cast<uint32_t>(high[c - 0x80u]) : static_cast<uint32_t>(c));
    }
    return out;
}

// UTF-16 (little endian si « little ») -> UTF-8. Une moitié de paire isolée donne U+FFFD.
inline std::string from_utf16(const std::string& s, std::size_t begin, bool little)
{
    std::string out;
    const auto unit = [&](std::size_t k) {
        const uint32_t a = static_cast<unsigned char>(s[k]);
        const uint32_t b = static_cast<unsigned char>(s[k + 1]);
        return little ? a | (b << 8) : (a << 8) | b;
    };
    for (std::size_t i = begin; i + 1 < s.size(); i += 2) {
        uint32_t cp = unit(i);
        if (cp >= 0xD800u && cp <= 0xDBFFu && i + 3 < s.size()) {
            const uint32_t next = unit(i + 2);
            if (next >= 0xDC00u && next <= 0xDFFFu) {
                cp = 0x10000u + ((cp - 0xD800u) << 10) + (next - 0xDC00u);
                i += 2;
            }
        }
        append_utf8(out, cp);
    }
    return out;
}

// Texte d'un fichier, en UTF-8. Un fichier qui commence par l'indicateur d'ordre des octets (BOM) est
// lu selon lui : UTF-8, ou UTF-16 (ce qu'écrit PowerShell 5). Sans lui, un fichier qui n'est pas en
// UTF-8 valide est lu comme du Windows-1252 (ce qu'enregistrent Excel et l'ancien Bloc-notes).
inline std::string decoded_text(const std::string& data)
{
    if (starts_with(data, "\xEF\xBB\xBF")) return data.substr(3);
    if (starts_with(data, "\xFF\xFE")) return from_utf16(data, 2, true);
    if (starts_with(data, "\xFE\xFF")) return from_utf16(data, 2, false);
    return valid_utf8(data) ? data : from_windows_1252(data);
}

// « Lire un fichier texte ».
inline std::string read_text_file(const std::string& path, const char* where) { return decoded_text(file_bytes(path, where)); }

// Les lignes d'un texte : coupé aux fins de ligne (\n ou \r\n), sans ligne vide après la dernière.
inline std::vector<std::string> text_lines(const std::string& text)
{
    std::vector<std::string> lines;
    std::size_t i = 0;
    while (i < text.size()) {
        std::size_t end = text.find('\n', i);
        if (end == std::string::npos) end = text.size();
        std::size_t stop = end;
        if (stop > i && text[stop - 1] == '\r') --stop;
        lines.push_back(text.substr(i, stop - i));
        i = end + 1;
    }
    return lines;
}

// « Lire les lignes ».
inline std::vector<std::string> read_lines(const std::string& path, const char* where) { return text_lines(read_text_file(path, where)); }

inline void write_bytes(const std::string& path, const std::string& data, const char* mode, const char* what, const char* where)
{
    const std::filesystem::path p = to_path(path);
    std::error_code ec;
    if (std::filesystem::is_directory(p, ec)) file_failure(what, path, std::make_error_code(std::errc::is_a_directory), where);
    std::FILE* f = open_file(p, mode);
    if (!f) file_failure(what, path, last_error(), where);
    const bool written = std::fwrite(data.data(), 1, data.size(), f) == data.size();
    const std::error_code cause = last_error();
    const bool closed = std::fclose(f) == 0;
    if (!written || !closed) file_failure(what, path, written ? last_error() : cause, where);
}

// L'indicateur d'ordre des octets UTF-8 : Excel s'en sert pour reconnaître l'UTF-8 d'un fichier .csv.
inline std::string bom_if(bool bom) { return bom ? std::string("\xEF\xBB\xBF") : std::string(); }

// « Écrire un fichier texte » : crée le fichier, ou remplace son contenu. Le texte est écrit tel quel.
inline void write_text_file(const std::string& path, const std::string& text, bool bom, const char* where)
{
    write_bytes(path, bom_if(bom) + text, "wb", "impossible d'écrire le fichier", where);
}

// « Écrire les lignes » : une ligne par élément, chacune terminée par une fin de ligne \n, que lisent
// aussi bien le Bloc-notes, Excel ou LabVIEW sous Windows.
template <typename T>
inline void write_lines(const std::string& path, const std::vector<T>& lines, bool bom, const char* where)
{
    std::string text = bom_if(bom);
    for (std::size_t k = 0; k < lines.size(); ++k) {
        const T x = lines[k];   // copie : un tableau de booléens ne donne pas de vraie référence
        text += to_string(x);
        text += '\n';
    }
    write_bytes(path, text, "wb", "impossible d'écrire le fichier", where);
}

// « Ajouter au fichier » : à la fin du fichier, créé s'il n'existe pas ; suivi d'une fin de ligne si
// « line ».
inline void append_to_file(const std::string& path, const std::string& text, bool line, const char* where)
{
    write_bytes(path, line ? text + "\n" : text, "ab", "impossible d'ajouter au fichier", where);
}

// ----------------------------------------------------------------------------------------
// Dossiers et fichiers
// ----------------------------------------------------------------------------------------

// « Existe ? » : un fichier (tout ce qui n'est pas un dossier), un dossier.
inline void path_exists(const std::string& path, bool& file, bool& folder)
{
    std::error_code ec;
    const std::filesystem::file_status st = std::filesystem::status(to_path(path), ec);
    const bool exists = !ec && std::filesystem::exists(st);
    folder = exists && std::filesystem::is_directory(st);
    file = exists && !folder;
}

// « Créer un dossier » : avec les dossiers qui le contiennent ; rien s'il existe déjà.
inline void make_folder(const std::string& path, const char* where)
{
    const std::filesystem::path p = to_path(path);
    std::error_code ec;
    const std::filesystem::file_status st = std::filesystem::status(p, ec);
    if (std::filesystem::is_directory(st)) return;
    if (std::filesystem::exists(st))
        throw Error(kFileError, "impossible de créer le dossier « " + path + " » : un fichier porte déjà ce nom", where);
    std::filesystem::create_directories(p, ec);
    if (ec) file_failure("impossible de créer le dossier", path, ec, where);
}

// Motif de noms de fichier : * pour un nombre quelconque de caractères, ? pour un caractère, sans
// distinguer majuscules et minuscules.
inline bool wildcard_match(const std::string& name, const std::string& pattern)
{
    std::vector<uint32_t> n, p;
    for (std::size_t i = 0; i < name.size();) n.push_back(lower_char(next_char(name, i)));
    for (std::size_t i = 0; i < pattern.size();) p.push_back(lower_char(next_char(pattern, i)));
    std::size_t i = 0, j = 0, star = std::string::npos, resume = 0;
    while (i < n.size()) {
        if (j < p.size() && p[j] == '*') {
            star = j++;
            resume = i;
        } else if (j < p.size() && (p[j] == '?' || p[j] == n[i])) {
            ++i;
            ++j;
        } else if (star != std::string::npos) {
            j = star + 1;
            i = ++resume;
        } else {
            return false;
        }
    }
    while (j < p.size() && p[j] == '*') ++j;
    return j == p.size();
}

// Ordre d'affichage : sans distinguer majuscules et minuscules, puis octet par octet.
inline bool listed_before(const std::string& a, const std::string& b)
{
    const std::string la = to_lower(a);
    const std::string lb = to_lower(b);
    return la != lb ? la < lb : a < b;
}

// « Lister un dossier » : les noms des fichiers et des sous-dossiers qui suivent l'un des motifs,
// séparés par des points-virgules (« *.csv;*.txt ») ; un motif vide les prend tous. Triés.
inline void list_folder(const std::string& path, const std::string& patterns, std::vector<std::string>& files,
                        std::vector<std::string>& folders, const char* where)
{
    files.clear();
    folders.clear();
    std::vector<std::string> wanted;
    for (const std::string& w : split_text(patterns, ";")) {
        const std::string t = trimmed(w);
        if (!t.empty()) wanted.push_back(t);
    }
    std::error_code ec;
    std::filesystem::directory_iterator it(to_path(path), ec);
    if (ec) file_failure("impossible de lister le dossier", path, ec, where);
    for (const std::filesystem::directory_iterator end; it != end; it.increment(ec)) {
        if (ec) file_failure("impossible de lister le dossier", path, ec, where);
        const std::string name = from_path(it->path().filename());
        bool match = wanted.empty();
        for (const std::string& w : wanted) match = match || wildcard_match(name, w);
        if (!match) continue;
        std::error_code kind;
        (it->is_directory(kind) ? folders : files).push_back(name);
    }
    if (ec) file_failure("impossible de lister le dossier", path, ec, where);
    std::sort(files.begin(), files.end(), listed_before);
    std::sort(folders.begin(), folders.end(), listed_before);
}

// Destination d'une copie ou d'un déplacement : dans un dossier existant, sous le nom de la source.
inline std::filesystem::path destination_of(const std::filesystem::path& source, const std::filesystem::path& destination)
{
    std::error_code ec;
    return std::filesystem::is_directory(destination, ec) ? destination / source.filename() : destination;
}

// Copie octet par octet : copy_file n'est pas sûre partout (MinGW).
inline void copy_bytes(const std::string& source, const std::string& destination, const char* where)
{
    write_bytes(destination, file_bytes(source, where), "wb", "impossible de copier vers", where);
}

// « Copier un fichier » : la destination est le chemin de la copie, ou le dossier où la mettre. Si
// elle existe déjà, elle n'est remplacée que si « replace ». Rend le chemin de la copie.
inline std::string copy_file(const std::string& source, const std::string& destination, bool replace, const char* where)
{
    const std::filesystem::path from = to_path(source);
    const std::filesystem::path to = destination_of(from, to_path(destination));
    std::error_code ec;
    if (!std::filesystem::exists(from, ec)) file_failure("impossible de copier le fichier", source, std::make_error_code(std::errc::no_such_file_or_directory), where);
    if (std::filesystem::is_directory(from, ec)) file_failure("impossible de copier le fichier", source, std::make_error_code(std::errc::is_a_directory), where);
    if (std::filesystem::exists(to, ec)) {
        if (!replace) file_failure("impossible de copier vers", from_path(to), std::make_error_code(std::errc::file_exists), where);
        if (std::filesystem::equivalent(from, to, ec))
            throw Error(kFileError, "copie impossible : « " + source + " » est déjà ce fichier", where);
    }
    copy_bytes(source, from_path(to), where);
    return from_path(to);
}

// « Renommer ou déplacer » : un fichier ou un dossier. La destination est le nouveau chemin, ou le
// dossier où le mettre ; elle ne doit pas exister. Rend le nouveau chemin.
inline std::string move_path(const std::string& source, const std::string& destination, const char* where)
{
    const std::filesystem::path from = to_path(source);
    const std::filesystem::path to = destination_of(from, to_path(destination));
    std::error_code ec;
    if (!std::filesystem::exists(from, ec))
        file_failure("impossible de déplacer", source, std::make_error_code(std::errc::no_such_file_or_directory), where);
    if (std::filesystem::exists(to, ec)) file_failure("impossible de déplacer vers", from_path(to), std::make_error_code(std::errc::file_exists), where);
    std::filesystem::rename(from, to, ec);
    std::error_code kind;
    if (ec == std::errc::cross_device_link && std::filesystem::is_regular_file(from, kind)) {
        // Vers un autre disque : copie, puis suppression de la source.
        copy_bytes(source, from_path(to), where);
        std::filesystem::remove(from, ec);
    }
    if (ec) file_failure("impossible de déplacer", source, ec, where);
    return from_path(to);
}

// « Supprimer un fichier » : un fichier, ou un dossier vide. Faux s'il n'y avait rien à supprimer.
inline bool remove_path(const std::string& path, const char* where)
{
    std::error_code ec;
    const bool removed = std::filesystem::remove(to_path(path), ec);
    if (ec) file_failure("impossible de supprimer", path, ec, where);
    return removed;
}

// « Taille d'un fichier », en octets.
inline double file_size(const std::string& path, const char* where)
{
    const std::filesystem::path p = to_path(path);
    std::error_code ec;
    if (std::filesystem::is_directory(p, ec))
        file_failure("impossible de lire la taille de", path, std::make_error_code(std::errc::is_a_directory), where);
    const std::uintmax_t n = std::filesystem::file_size(p, ec);
    if (ec) file_failure("impossible de lire la taille de", path, ec, where);
    return static_cast<double>(n);
}

}  // namespace flrt
