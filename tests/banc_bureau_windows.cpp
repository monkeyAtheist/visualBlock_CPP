// banc_bureau_windows.cpp — la branche Windows de ce que l'outil demande au compilateur pour un programme à fenêtre de
// bureau (tiers.cpp, toolchain.cpp) : où le poste garde ce qu'il compile de Dear ImGui (%LOCALAPPDATA%\Filaire\Tiers),
// ce que le dossier « tiers » donne, les objets partagés et où ils vont, la SDL3 liée et les bibliothèques de Windows
// qu'elle demande, et ce qui est refusé — MSVC, une cible dont Filaire ne livre pas la SDL3. Exécutée sous Linux contre
// un faux Windows : ses variables d'environnement, le chemin de l'outil.
//
// Rien n'est lancé : ce banc dit ce que Filaire demanderait à g++, non ce que g++ en ferait. Par Wine, c'est
// tests/test_windows.py qui le fait.
//
// Le dossier « tiers » est le vrai, donné en argument : c'est sur le disque que l'outil cherche la SDL3 d'une cible. Les
// chemins écrits sont donnés depuis lui (« <tiers> »).
//
//   g++ -std=c++17 -DFL_FAKE_WINDOWS -I tests/winstub -I src tests/banc_bureau_windows.cpp src/tiers.cpp
//       src/toolchain.cpp src/options.cpp src/json.cpp src/util.cpp -Wl,--unresolved-symbols=ignore-all -o banc && ./banc <tiers>   (sur une seule ligne)
//
// Chaque ligne écrite dit un fait, que tests/test_vue_bureau.py compare à ce qui est attendu.
#include <algorithm>
#include <cstddef>
#include <cstdio>
#include <map>
#include <string>
#include <vector>

#include "tiers.h"
#include "toolchain.h"
#include "util.h"

#include <windows.h>

// ----------------------------------------------------------------------------------------------------------------------
// Le faux Windows
// ----------------------------------------------------------------------------------------------------------------------

namespace faux {

std::map<std::wstring, std::wstring> env;
std::wstring module = L"C:\\Filaire\\filaire.exe";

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

DWORD GetModuleFileNameW(HMODULE, LPWSTR buffer, DWORD size)
{
    const std::size_t n = (std::min)(faux::module.size(), static_cast<std::size_t>(size));
    std::copy(faux::module.begin(), faux::module.begin() + static_cast<std::ptrdiff_t>(n), buffer);
    return static_cast<DWORD>(n);
}

// ----------------------------------------------------------------------------------------------------------------------
// Le banc
// ----------------------------------------------------------------------------------------------------------------------

namespace {

std::string tiers;   // le dossier « tiers », avec des « / »

// Un chemin, ou un texte qui en contient : depuis le dossier « tiers », qu'il soit écrit avec des « / » ou comme
// Windows l'écrit (nativePath).
std::string depuis(std::string text)
{
    std::string native = tiers;
    std::replace(native.begin(), native.end(), '/', '\\');
    for (const std::string& root : {tiers, native})
        for (std::size_t at = text.find(root); at != std::string::npos; at = text.find(root, at)) text.replace(at, root.size(), "<tiers>");
    return text;
}

std::string joined(const std::vector<std::string>& parts)
{
    std::string out;
    for (const std::string& p : parts) out += (out.empty() ? "" : " ") + depuis(p);
    return out;
}

void set(const char* name, const std::string& value)
{
    faux::env[faux::wide(name)] = faux::wide(value);
}

fl::Toolchain compiler(const std::string& id, const std::string& name, const std::string& target)
{
    fl::Toolchain t;
    t.id = id;
    t.name = name;
    t.target = target;
    t.exe = id == "msvc" ? "C:\\VS\\vcvars64.bat" : "C:/mingw64/bin/" + std::string(id == "clang" ? "clang++.exe" : "g++.exe");
    return t;
}

// Le plan d'une compilation : ce qui est refusé, ou chaque objet et l'édition de liens.
void plan(const std::string& title, const fl::Toolchain& toolchain, const fl::DesktopKit& kit)
{
    fl::BuildRequest r;
    r.buildDir = "P";
    r.sources = {"gen/main.cpp", "gen/desktop_transport.cpp"};
    r.includeDirs = {"gen"};
    r.exeName = "Banc";
    r.threads = true;
    r.gui = true;
    r.desktop = kit;
    const fl::CompilePlan p = fl::compilePlan(toolchain, r);
    if (!p.error.empty()) {
        std::printf("%s|refus|%s\n", title.c_str(), depuis(p.error).c_str());
        return;
    }
    for (const fl::CompileStep& step : p.objects)
        std::printf("%s|%s|%s\n", title.c_str(), step.shared.empty() ? "projet" : "partagé", joined(step.command.args).c_str());
    std::printf("%s|lien|%s\n", title.c_str(), joined(p.link.args).c_str());
    std::printf("%s|bibliothèques|%s\n", title.c_str(), joined(p.libraries).c_str());
}

}  // namespace

int main(int argc, char** argv)
{
    if (argc < 2) return 2;
    tiers = argv[1];

    // Où le poste garde ce qu'il compile : %LOCALAPPDATA%\Filaire\Tiers ; FILAIRE_CACHE_TIERS passe devant ; sans l'un ni
    // l'autre, nulle part — les objets vont alors avec ceux du projet.
    std::printf("cache|rien|%s\n", fl::fromPath(fl::thirdPartyCache()).c_str());
    set("LOCALAPPDATA", "C:\\Users\\moi\\AppData\\Local");
    std::printf("cache|LOCALAPPDATA|%s\n", fl::fromPath(fl::thirdPartyCache()).c_str());
    set("FILAIRE_CACHE_TIERS", "/poste/cache");
    std::printf("cache|FILAIRE_CACHE_TIERS|%s\n", fl::fromPath(fl::thirdPartyCache()).c_str());

    // Ce que le dossier « tiers » donne ; et ce qui se dit quand celui qu'on nomme n'a rien.
    set("FILAIRE_TIERS", tiers);
    set("FILAIRE_SDL", "");
    fl::DesktopKit kit;
    fl::fillDesktopKit(kit);
    std::printf("dossier|%d|%s|%s\n", kit.wanted ? 1 : 0, depuis(kit.root).c_str(), depuis(kit.error).c_str());
    std::printf("dossier|sources|%s\n", joined(kit.sources).c_str());
    std::printf("dossier|en-têtes|%s\n", joined(kit.includeDirs).c_str());
    std::printf("dossier|macros|%s\n", joined(kit.defines).c_str());
    std::printf("dossier|cache|%s\n", kit.cache.c_str());
    set("FILAIRE_TIERS", tiers + "/imgui");
    fl::DesktopKit empty;
    fl::fillDesktopKit(empty);
    std::printf("dossier vide|%s\n", depuis(empty.error).c_str());
    set("FILAIRE_TIERS", tiers);

    // Les cibles : le nom du dossier de SDL3, d'après ce que le compilateur dit de lui.
    for (const char* triple : {"x86_64-w64-mingw32", "x86_64-w64-windows-gnu", "aarch64-w64-mingw32", "x86_64-pc-windows-msvc", "x64", "x86_64-linux-gnu", "aarch64-linux-gnu",
                               "AMD64-pc-linux-gnu", "arm64-apple-darwin23", "riscv64-unknown-elf", ""})
        std::printf("cible|%s|%s\n", triple, fl::thirdPartyTarget(triple).c_str());
    // Le nom court d'un jeu d'options : FNV-1a sur 64 bits, dont voici trois valeurs connues.
    std::printf("clé|%s|%s|%s\n", fl::thirdPartyKey("").c_str(), fl::thirdPartyKey("a").c_str(), fl::thirdPartyKey("foobar").c_str());

    // Les plans. Deux sources de Dear ImGui suffisent à dire où vont ses objets.
    kit.sources.resize(2);
    kit.users = {"gen/desktop_transport.cpp"};
    kit.cache = "C:/Users/moi/AppData/Local/Filaire/Tiers";
    const fl::Toolchain gcc = compiler("gcc", "g++ 16.1.0", "x86_64-w64-mingw32");
    plan("g++", gcc, kit);
    fl::Toolchain other = gcc;
    other.name = "g++ 15.2.0";
    plan("un autre g++", other, kit);
    plan("clang++ de MinGW", compiler("clang", "clang++ 20.1.0", "x86_64-w64-windows-gnu"), kit);
    fl::DesktopKit loose = kit;
    loose.cache.clear();
    plan("sans cache", gcc, loose);
    plan("ARM64", compiler("gcc", "g++ 16.1.0", "aarch64-w64-mingw32"), kit);
    plan("MSVC", compiler("msvc", "MSVC 2022", "x64"), kit);
    plan("clang++ de MSVC", compiler("clang", "clang++ 20.1.0", "x86_64-pc-windows-msvc"), kit);
    fl::DesktopKit named = kit;
    named.sdl = tiers + "/sdl3/LICENSE.txt";   // un fichier qui existe : c'est lui qui est lié, tel quel
    plan("FILAIRE_SDL", compiler("gcc", "g++ 16.1.0", "aarch64-w64-mingw32"), named);
    plan("FILAIRE_SDL et MSVC", compiler("msvc", "MSVC 2022", "x64"), named);
    named.sdl = "D:\\absente\\libSDL3.a";
    plan("FILAIRE_SDL absente", gcc, named);
    plan("dossier vide", gcc, empty);
    return 0;
}
