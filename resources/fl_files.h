// fl_files.h — chemins, fichiers et dossiers des programmes générés par Filaire (famille Fichiers).
// En-tête seul, C++17 : il s'appuie sur <filesystem>. Copié tel quel dans build/gen, inclus par les
// VI qui s'en servent.
//
// Un chemin est une chaîne UTF-8. Il est converti pour le système : sous Windows, ce sont les
// fonctions à caractères larges qui le reçoivent, si bien qu'un nom de fichier peut avoir des
// accents. Une opération qui échoue lève une erreur de code -3 (kFileError), dont le message cite le
// chemin et la cause, en français.
#pragma once

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <initializer_list>
#include <string>
#include <system_error>
#include <vector>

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

// Le chemin de l'exécutable en cours (0.37 : SSH le donne à ssh, qui le relance pour lui demander le mot de passe).
inline std::filesystem::path executable_path(const char* where)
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
    return std::filesystem::path(buffer);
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
    return std::filesystem::path(buffer);
#endif
}

// « Dossier de l'exécutable ».
inline std::string executable_folder(const char* where)
{
    return from_path(executable_path(where).parent_path());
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

// Les caractères des octets 0x80 à 0x9F de Windows-1252, l'« ANSI » des Windows d'Europe de l'Ouest ;
// les cinq octets qu'il n'attribue pas gardent leur code, comme sous Windows. De 0xA0 à 0xFF, l'octet
// est le code du caractère.
inline const uint16_t* windows_1252_high()
{
    static const uint16_t high[32] = {0x20AC, 0x0081, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160,
                                      0x2039, 0x0152, 0x008D, 0x017D, 0x008F, 0x0090, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022,
                                      0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0x009D, 0x017E, 0x0178};
    return high;
}

// Windows-1252 -> UTF-8.
inline std::string from_windows_1252(const std::string& s)
{
    const uint16_t* const high = windows_1252_high();
    std::string out;
    out.reserve(s.size() + s.size() / 8);
    for (const char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (c < 0x80u) out += ch;
        else append_utf8(out, c < 0xA0u ? static_cast<uint32_t>(high[c - 0x80u]) : static_cast<uint32_t>(c));
    }
    return out;
}

// UTF-8 -> Windows-1252 (0.31) : un caractère qu'il n'a pas devient « ? », comme sous Windows.
inline std::string to_windows_1252(const std::string& s)
{
    const uint16_t* const high = windows_1252_high();
    std::string out;
    out.reserve(s.size());
    for (std::size_t i = 0; i < s.size();) {
        const uint32_t cp = next_char(s, i);
        if (cp < 0x80u || (cp >= 0xA0u && cp <= 0xFFu)) {
            out += static_cast<char>(cp);
            continue;
        }
        char c = '?';
        for (uint32_t k = 0; k < 32u; ++k)
            if (high[k] == cp) c = static_cast<char>(0x80u + k);
        out += c;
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

// UTF-8 -> UTF-16 (little endian si « little »), sans indicateur d'ordre des octets (0.31).
inline std::string to_utf16(const std::string& s, bool little)
{
    std::string out;
    out.reserve(2 * s.size());
    const auto unit = [&](uint32_t u) {
        const char low = static_cast<char>(u & 0xFFu);
        const char high = static_cast<char>((u >> 8) & 0xFFu);
        out += little ? low : high;
        out += little ? high : low;
    };
    for (std::size_t i = 0; i < s.size();) {
        const uint32_t cp = next_char(s, i);
        if (cp >= 0x10000u) {
            unit(0xD800u + ((cp - 0x10000u) >> 10));
            unit(0xDC00u + ((cp - 0x10000u) & 0x3FFu));
        } else {
            unit(cp);
        }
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

// ----------------------------------------------------------------------------------------
// Fichiers modifiés sur place (0.31, 0.32)
// ----------------------------------------------------------------------------------------
// Un fichier de réglages qu'un programme modifie (INI, JSON) se réécrit dans l'encodage où il a été lu :
// un fichier en Windows-1252, celui de LabVIEW et de TestStand, le reste.

enum class TextEncoding { Utf8, Utf8Bom, Utf16Le, Utf16Be, Ansi };

// L'encodage d'un fichier, d'après son indicateur d'ordre des octets, ou à défaut sa validité en UTF-8.
inline TextEncoding text_encoding(const std::string& data)
{
    if (starts_with(data, "\xEF\xBB\xBF")) return TextEncoding::Utf8Bom;
    if (starts_with(data, "\xFF\xFE")) return TextEncoding::Utf16Le;
    if (starts_with(data, "\xFE\xFF")) return TextEncoding::Utf16Be;
    return valid_utf8(data) ? TextEncoding::Utf8 : TextEncoding::Ansi;
}

// Les octets d'un texte UTF-8 dans un encodage.
inline std::string encoded_text(const std::string& text, TextEncoding encoding)
{
    switch (encoding) {
        case TextEncoding::Utf8Bom: return "\xEF\xBB\xBF" + text;
        case TextEncoding::Utf16Le: return "\xFF\xFE" + to_utf16(text, true);
        case TextEncoding::Utf16Be: return "\xFE\xFF" + to_utf16(text, false);
        case TextEncoding::Ansi: return to_windows_1252(text);
        case TextEncoding::Utf8: break;
    }
    return text;
}

// La fin de ligne d'un fichier nouveau : celle du système.
inline const char* system_newline()
{
#if defined(_WIN32)
    return "\r\n";
#else
    return "\n";
#endif
}

// Un nombre écrit avec un point, tel que Filaire l'écrit partout. Du code C du projet peut avoir donné au programme la langue du
// poste (setlocale) : strtod attend alors une virgule, et s'arrêterait au point.
inline double plain_number(const std::string& text)
{
    char* end = nullptr;
    const double x = std::strtod(text.c_str(), &end);
    if (*end != '.') return x;
    std::string other = text;
    other[static_cast<std::size_t>(end - text.c_str())] = ',';
    return std::strtod(other.c_str(), nullptr);
}

// Un flottant fini, avec un point et le moins de chiffres qui le relisent à l'identique : 0.1, et non
// 0.10000000000000001 (15 chiffres significatifs, 16 ou 17 s'il le faut).
inline std::string shortest_text(double x)
{
    char buf[40];
    for (int digits = 15; digits <= 17; ++digits) {
        std::snprintf(buf, sizeof buf, "%.*g", digits, x);
        if (std::strtod(buf, nullptr) == x) break;
    }
    std::string text = buf;
    std::replace(text.begin(), text.end(), ',', '.');   // de même (plain_number) : snprintf écrit la virgule du poste
    return text;
}

// Vrai si le chemin désigne quelque chose, ou ne se laisse pas examiner : la lecture dira alors pourquoi.
inline bool exists_for_update(const std::string& path)
{
    std::error_code ec;
    return std::filesystem::exists(to_path(path), ec) || ec;
}

// ----------------------------------------------------------------------------------------
// Fichiers INI (0.31)
// ----------------------------------------------------------------------------------------
// Des réglages à la manière de Windows : des sections [nom], des lignes « clé = valeur », des
// commentaires qui commencent par ; ou # en début de ligne. Sections et clés se reconnaissent sans
// distinguer majuscules et minuscules ; la section vide désigne les clés écrites avant la première
// section. Une valeur s'entend sans ses blancs ni la paire de guillemets, doubles ou simples, qui
// l'entoure, comme le fait GetPrivateProfileString. Quand une section revient plus loin dans le fichier,
// ses deux parties n'en font qu'une, et la première ligne d'une clé est la sienne.
//
// Chaque bloc relit le fichier, rien ne reste ouvert : un autre programme peut le modifier entre deux.
// L'écriture change la seule ligne de la clé, ou en ajoute une, et garde le reste tel quel :
// commentaires, ordre, lignes vides, fins de ligne, encodage (UTF-8 avec ou sans BOM, UTF-16,
// Windows-1252). Un fichier nouveau est en UTF-8, avec les fins de ligne du système.

// Le fichier, ligne à ligne.
struct IniText {
    std::vector<std::string> lines;   // en UTF-8, sans leur fin de ligne
    std::string newline = "\n";       // celle du fichier : « \r\n » ou « \n »
    TextEncoding encoding = TextEncoding::Utf8;
    bool final_newline = true;        // la dernière ligne a sa fin de ligne
};

enum class IniKind { Other, Comment, Section, Key };

// Ce qu'est une ligne : vide ou incomprise (Other), un commentaire, l'en-tête d'une section, une clé.
struct IniLine {
    IniKind kind = IniKind::Other;
    std::string name;            // de la section ou de la clé, sans ses blancs
    std::string value;           // de la clé, sans ses blancs
    std::size_t value_at = 0;    // où la valeur commence, après « = » et ses blancs
};

inline IniText ini_parse(const std::string& data)
{
    IniText ini;
    ini.encoding = text_encoding(data);
    const std::string text = decoded_text(data);
    const std::size_t lf = text.find('\n');
    ini.newline = lf == std::string::npos ? system_newline() : lf > 0 && text[lf - 1] == '\r' ? "\r\n" : "\n";
    ini.lines = text_lines(text);
    ini.final_newline = text.empty() || text.back() == '\n';
    return ini;
}

// Le fichier, s'il existe ; vide sinon (« exists » le dit).
inline IniText ini_load(const std::string& path, bool& exists, const char* where)
{
    exists = exists_for_update(path);
    if (exists) return ini_parse(file_bytes(path, where));
    IniText ini;
    ini.newline = system_newline();
    return ini;
}

inline void ini_save(const std::string& path, const IniText& ini, const char* where)
{
    std::string text;
    for (std::size_t k = 0; k < ini.lines.size(); ++k) {
        if (k > 0) text += ini.newline;
        text += ini.lines[k];
    }
    if (ini.final_newline && !ini.lines.empty()) text += ini.newline;
    write_bytes(path, encoded_text(text, ini.encoding), "wb", "impossible d'écrire le fichier", where);
}

inline bool ini_blank(char c) { return c == ' ' || c == '\t'; }

inline IniLine ini_line(const std::string& text)
{
    IniLine line;
    std::size_t i = 0;
    while (i < text.size() && ini_blank(text[i])) ++i;
    if (i == text.size()) return line;
    if (text[i] == ';' || text[i] == '#') {
        line.kind = IniKind::Comment;
        return line;
    }
    if (text[i] == '[') {
        const std::size_t close = text.find(']', i + 1);
        if (close != std::string::npos) {
            line.kind = IniKind::Section;
            line.name = trimmed(text.substr(i + 1, close - i - 1));
        }
        return line;
    }
    const std::size_t eq = text.find('=', i);
    if (eq == std::string::npos) return line;
    line.name = trimmed(text.substr(i, eq - i));
    if (line.name.empty()) return line;
    line.kind = IniKind::Key;
    line.value_at = eq + 1;
    while (line.value_at < text.size() && ini_blank(text[line.value_at])) ++line.value_at;
    line.value = trimmed(text.substr(line.value_at));
    return line;
}

// Le nom tel qu'on le compare : sans ses blancs, en minuscules.
inline std::string ini_folded(const std::string& name) { return to_lower(trimmed(name)); }

// « de la section « mesure » », ou « hors section » pour la section vide.
inline std::string ini_place(const std::string& section)
{
    return trimmed(section).empty() ? std::string("hors section") : "de la section « " + trimmed(section) + " »";
}

// Un nom de section n'a ni « ] » ni retour à la ligne ; une clé n'est pas vide, n'a ni « = » ni retour à
// la ligne, et ne commence ni par « [ », ni par « ; » ou « # », qui en feraient une autre ligne.
inline void ini_check_section(const std::string& section, const char* where)
{
    if (section.find_first_of("]\r\n") != std::string::npos)
        throw Error(kBadValue, "nom de section INI incorrect : « " + section + " » (ni « ] » ni retour à la ligne)", where);
}

inline void ini_check_key(const std::string& section, const std::string& key, const char* where)
{
    ini_check_section(section, where);
    const std::string k = trimmed(key);
    if (k.empty()) throw Error(kBadValue, "la clé INI est vide", where);
    if (k.find_first_of("=\r\n") != std::string::npos || k[0] == '[' || k[0] == ';' || k[0] == '#')
        throw Error(kBadValue, "nom de clé INI incorrect : « " + key + " » (ni « = » ni retour à la ligne, ni « [ », « ; » ou « # » au début)", where);
}

// La valeur, sans la paire de guillemets qui l'entoure.
inline std::string ini_unquoted(const std::string& value)
{
    if (value.size() >= 2 && (value[0] == '"' || value[0] == '\'') && value.back() == value[0]) return value.substr(1, value.size() - 2);
    return value;
}

// Lecture d'une valeur selon le type attendu ; faux si elle n'en est pas un.
inline bool ini_value(const std::string& text, std::string& x)
{
    x = text;
    return true;
}

// Un entier : en décimal, en hexadécimal (0x1F) ou en binaire (0b101), comme « Chaîne en entier ».
inline bool ini_value(const std::string& text, int32_t& x) { return parse_i32(text, x, 0); }

// Un nombre : 2.5, -1e-3 ; avec une virgule s'il n'a pas de point (2,5), comme on l'écrit en France.
// Les blancs qu'une paire de guillemets gardait autour d'un nombre ou d'un booléen ne comptent pas.
inline bool ini_value(const std::string& text, double& x)
{
    std::string t = trimmed(text);
    if (t.find('.') == std::string::npos && count_text(t, ",") == 1) t[t.find(',')] = '.';
    if (t.empty()) return false;
    char* end = nullptr;
    const double v = std::strtod(t.c_str(), &end);
    if (end != t.c_str() + t.size()) return false;
    x = v;
    return true;
}

// Un booléen : true ou false, vrai ou faux, oui ou non, yes ou no, on ou off, 1 ou 0.
inline bool ini_value(const std::string& text, bool& x)
{
    const std::string t = to_lower(trimmed(text));
    for (const char* yes : {"true", "vrai", "oui", "yes", "on", "1"}) {
        if (t == yes) {
            x = true;
            return true;
        }
    }
    for (const char* no : {"false", "faux", "non", "no", "off", "0"}) {
        if (t == no) {
            x = false;
            return true;
        }
    }
    return false;
}

inline const char* ini_expected(const std::string&) { return "un texte"; }
inline const char* ini_expected(int32_t) { return "un entier"; }
inline const char* ini_expected(double) { return "un nombre"; }
inline const char* ini_expected(bool) { return "un booléen"; }

// La valeur telle qu'elle s'écrit. Un nombre s'écrit avec un point, et avec assez de chiffres pour se
// relire à l'identique (0.1, et non 0.10000000000000001).
inline std::string ini_text(const std::string& s, const std::string& key, const char* where)
{
    if (s.find_first_of("\r\n") != std::string::npos)
        throw Error(kBadValue, "une valeur INI tient sur une ligne : celle de la clé « " + trimmed(key) + " » en a plusieurs", where);
    // Entre guillemets si la lecture la changerait : des blancs autour, ou une paire de guillemets.
    if (s != trimmed(s) || ini_unquoted(s) != s) return "\"" + s + "\"";
    return s;
}
inline std::string ini_text(int32_t x, const std::string&, const char*) { return std::to_string(x); }
inline std::string ini_text(bool x, const std::string&, const char*) { return x ? "true" : "false"; }
inline std::string ini_text(double x, const std::string&, const char*)
{
    if (std::isnan(x)) return "nan";
    if (std::isinf(x)) return x < 0 ? "-inf" : "inf";
    return shortest_text(x);
}

// « Lire une clé INI » : la valeur de la clé dans la section, du type de la valeur par défaut ; celle-ci,
// et « found » faux, si la clé n'y est pas. Une valeur qui n'est pas du type attendu lève −4.
template <typename T>
inline T ini_read(const std::string& path, const std::string& section, const std::string& key, const T& fallback, bool& found,
                  const char* where)
{
    ini_check_key(section, key, where);
    const IniText ini = ini_parse(file_bytes(path, where));
    const std::string wanted_section = ini_folded(section);
    const std::string wanted_key = ini_folded(key);
    std::string current;
    for (const std::string& text : ini.lines) {
        const IniLine line = ini_line(text);
        if (line.kind == IniKind::Section) current = to_lower(line.name);
        if (line.kind != IniKind::Key || current != wanted_section || to_lower(line.name) != wanted_key) continue;
        T x{};
        if (!ini_value(ini_unquoted(line.value), x))
            throw Error(kBadValue,
                        "la clé « " + trimmed(key) + " » " + ini_place(section) + " du fichier « " + path + " » vaut « " + line.value +
                            " », qui n'est pas " + ini_expected(fallback),
                        where);
        found = true;
        return x;
    }
    found = false;
    return fallback;
}

// Le séparateur d'une ligne de clé : « = » avec ou sans blancs, pour écrire les nouvelles de même.
inline std::string ini_separator(const std::string& text)
{
    const std::size_t eq = text.find('=');
    const bool before = eq > 0 && ini_blank(text[eq - 1]);
    const bool after = eq + 1 < text.size() && ini_blank(text[eq + 1]);
    return std::string(before ? " " : "") + "=" + (after ? " " : "");
}

// Une ligne de clé, sans blanc final quand la valeur est vide.
inline std::string ini_key_line(const std::string& start, const std::string& value)
{
    return value.empty() ? trimmed_end(start) : start + value;
}

// Le début de ce qui appartient à la section dont l'en-tête est à la ligne « header » : les commentaires
// écrits juste au-dessus de lui, sans ligne vide entre eux, la décrivent.
inline std::size_t ini_region_start(const std::vector<std::string>& lines, std::size_t header)
{
    while (header > 0 && ini_line(lines[header - 1]).kind == IniKind::Comment) --header;
    return header;
}

// « Écrire une clé INI » : remplace la valeur de la clé, ou ajoute la clé après la dernière de sa section,
// ou la section à la fin du fichier, créé s'il n'existe pas. Une clé hors section qui n'a pas de voisine
// se place avant la première section.
template <typename T>
inline void ini_write(const std::string& path, const std::string& section, const std::string& key, const T& value, const char* where)
{
    ini_check_key(section, key, where);
    const std::string text = ini_text(value, key, where);
    bool exists = false;
    IniText ini = ini_load(path, exists, where);
    std::vector<std::string>& lines = ini.lines;
    const std::string wanted_section = ini_folded(section);
    const std::string wanted_key = ini_folded(key);
    std::string current;
    std::string separator;
    // Les clés d'avant la première section sont toujours là ; une autre section, à sa première apparition.
    bool found_section = wanted_section.empty();
    bool in_first = found_section;
    bool keyed = false;                       // une clé de cette section précède la place retenue
    std::size_t insert_at = lines.size();     // sans section, une clé hors section va à la fin
    bool headed = false;
    for (std::size_t k = 0; k < lines.size(); ++k) {
        const IniLine line = ini_line(lines[k]);
        if (line.kind == IniKind::Section) {
            if (!headed && wanted_section.empty()) insert_at = ini_region_start(lines, k);
            headed = true;
            current = to_lower(line.name);
            in_first = current == wanted_section && !found_section;
            if (in_first) {
                found_section = true;
                insert_at = k + 1;
            }
            continue;
        }
        if (line.kind != IniKind::Key) continue;
        if (separator.empty()) separator = ini_separator(lines[k]);
        if (current != wanted_section) continue;
        if (to_lower(line.name) == wanted_key) {
            lines[k] = ini_key_line(lines[k].substr(0, line.value_at), text);
            ini_save(path, ini, where);
            return;
        }
        if (in_first) {
            insert_at = k + 1;
            keyed = true;
        }
    }
    if (separator.empty()) separator = " = ";
    const std::string added = ini_key_line(trimmed(key) + separator, text);
    if (found_section) {
        lines.insert(lines.begin() + static_cast<std::ptrdiff_t>(insert_at), added);
        // Une première clé hors section, posée devant une section, en est séparée par une ligne vide.
        if (wanted_section.empty() && !keyed && insert_at + 1 < lines.size())
            lines.insert(lines.begin() + static_cast<std::ptrdiff_t>(insert_at + 1), std::string());
    } else {
        if (!lines.empty() && !trimmed(lines.back()).empty()) lines.push_back(std::string());
        lines.push_back("[" + trimmed(section) + "]");
        lines.push_back(added);
    }
    ini_save(path, ini, where);
}

// « Sections INI » : leurs noms, dans l'ordre du fichier, chacun une fois ; d'abord la section vide si
// des clés précèdent la première section.
inline std::vector<std::string> ini_sections(const std::string& path, const char* where)
{
    const IniText ini = ini_parse(file_bytes(path, where));
    std::vector<std::string> names;
    std::vector<std::string> folded;
    bool headed = false;
    bool global = false;
    for (const std::string& text : ini.lines) {
        const IniLine line = ini_line(text);
        if (line.kind == IniKind::Key && !headed) global = true;
        if (line.kind != IniKind::Section) continue;
        headed = true;
        const std::string f = to_lower(line.name);
        bool seen = false;
        for (const std::string& g : folded) seen = seen || g == f;
        if (seen) continue;
        folded.push_back(f);
        names.push_back(line.name);
    }
    bool listed = false;   // une section « [] » est déjà la section vide
    for (const std::string& g : folded) listed = listed || g.empty();
    if (global && !listed) names.insert(names.begin(), std::string());
    return names;
}

// « Clés d'une section INI » : les clés de la section, dans l'ordre du fichier, chacune une fois, et leurs
// valeurs en texte. Vides si la section n'y est pas.
inline void ini_keys(const std::string& path, const std::string& section, std::vector<std::string>& keys, std::vector<std::string>& values,
                     const char* where)
{
    ini_check_section(section, where);
    const IniText ini = ini_parse(file_bytes(path, where));
    const std::string wanted_section = ini_folded(section);
    std::vector<std::string> folded;
    keys.clear();
    values.clear();
    std::string current;
    for (const std::string& text : ini.lines) {
        const IniLine line = ini_line(text);
        if (line.kind == IniKind::Section) current = to_lower(line.name);
        if (line.kind != IniKind::Key || current != wanted_section) continue;
        const std::string f = to_lower(line.name);
        bool seen = false;
        for (const std::string& g : folded) seen = seen || g == f;
        if (seen) continue;
        folded.push_back(f);
        keys.push_back(line.name);
        values.push_back(ini_unquoted(line.value));
    }
}

// « Supprimer une clé INI » : toutes ses lignes dans la section. Faux s'il n'y avait rien à supprimer,
// fichier compris.
inline bool ini_remove_key(const std::string& path, const std::string& section, const std::string& key, const char* where)
{
    ini_check_key(section, key, where);
    bool exists = false;
    IniText ini = ini_load(path, exists, where);
    const std::string wanted_section = ini_folded(section);
    const std::string wanted_key = ini_folded(key);
    std::vector<std::string> kept;
    std::string current;
    for (const std::string& text : ini.lines) {
        const IniLine line = ini_line(text);
        if (line.kind == IniKind::Section) current = to_lower(line.name);
        if (line.kind != IniKind::Key || current != wanted_section || to_lower(line.name) != wanted_key) kept.push_back(text);
    }
    if (kept.size() == ini.lines.size()) return false;
    ini.lines = kept;
    ini_save(path, ini, where);
    return true;
}

// « Supprimer une section INI » : à chacune de ses apparitions, son en-tête, les commentaires écrits juste
// au-dessus, et ses lignes jusqu'à la section suivante, sauf les commentaires qui précèdent juste
// celle-ci. La section vide : les clés d'avant la première section. Faux s'il n'y avait rien à supprimer.
inline bool ini_remove_section(const std::string& path, const std::string& section, const char* where)
{
    ini_check_section(section, where);
    bool exists = false;
    IniText ini = ini_load(path, exists, where);
    const std::string wanted_section = ini_folded(section);
    std::vector<std::string>& lines = ini.lines;
    const auto kind = [&](std::size_t k) { return ini_line(lines[k]).kind; };
    const auto blank = [&](std::size_t k) { return trimmed(lines[k]).empty(); };
    bool removed = false;
    if (wanted_section.empty()) {
        for (std::size_t k = 0; k < lines.size() && kind(k) != IniKind::Section;) {
            if (kind(k) == IniKind::Key) {
                lines.erase(lines.begin() + static_cast<std::ptrdiff_t>(k));
                removed = true;
                if (k < lines.size() && blank(k) && (k == 0 || blank(k - 1))) lines.erase(lines.begin() + static_cast<std::ptrdiff_t>(k));
            } else {
                ++k;
            }
        }
    }
    for (std::size_t k = 0; k < lines.size() && !wanted_section.empty();) {
        const IniLine line = ini_line(lines[k]);
        if (line.kind != IniKind::Section || to_lower(line.name) != wanted_section) {
            ++k;
            continue;
        }
        const std::size_t start = ini_region_start(lines, k);
        std::size_t next = k + 1;
        while (next < lines.size() && kind(next) != IniKind::Section) ++next;
        // Les commentaires écrits juste au-dessus de la section suivante sont à elle (jamais l'en-tête k).
        const std::size_t end = next < lines.size() ? ini_region_start(lines, next) : next;
        lines.erase(lines.begin() + static_cast<std::ptrdiff_t>(start), lines.begin() + static_cast<std::ptrdiff_t>(end));
        removed = true;
        k = start;
        // Ni deux lignes vides là où la section était, ni ligne vide au début ou à la fin du fichier.
        if (k < lines.size() && blank(k) && (k == 0 || blank(k - 1))) lines.erase(lines.begin() + static_cast<std::ptrdiff_t>(k));
        if (k >= lines.size())
            while (!lines.empty() && trimmed(lines.back()).empty()) lines.pop_back();
    }
    if (removed) ini_save(path, ini, where);
    return removed;
}

}  // namespace flrt
