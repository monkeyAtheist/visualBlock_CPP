// tiers.cpp — voir tiers.h.
#include "tiers.h"

#include <cstdint>
#include <cstdio>
#include <system_error>

#include "resources.h"

namespace fl {

const char* const kDesktopNotice = ".licences.txt";

namespace {

// Les sources de Dear ImGui que le programme compile : le cœur, et les deux liaisons avec SDL3 — sa fenêtre et ses
// événements, son moteur de rendu 2D.
const char* const kImguiSources[] = {
    "imgui/imgui.cpp",
    "imgui/imgui_draw.cpp",
    "imgui/imgui_tables.cpp",
    "imgui/imgui_widgets.cpp",
    "imgui/backends/imgui_impl_sdl3.cpp",
    "imgui/backends/imgui_impl_sdlrenderer3.cpp",
};
const char* const kIncludeDirs[] = {"imgui", "imgui/backends", "sdl3/include"};
// Ce que le programme laisse de Dear ImGui : sa fenêtre de démonstration, ses outils de mise au point, ses anciens noms,
// et ses appels directs à Windows (le presse-papiers et la saisie passent par SDL) ; et ce qu'il y gagne : des caractères
// de 32 bits, sans quoi un émoji ne se dessine pas, et se perd quand on le tape ou qu'on le colle dans un champ. Les mêmes
// pour chaque source qui inclut imgui.h : ils en changent les structures.
const char* const kDefines[] = {"IMGUI_DISABLE_DEMO_WINDOWS", "IMGUI_DISABLE_DEBUG_TOOLS", "IMGUI_DISABLE_OBSOLETE_FUNCTIONS",
                                "IMGUI_DISABLE_WIN32_FUNCTIONS", "IMGUI_USE_WCHAR32"};
const char* const kLibrary = "libSDL3.a";
const char* const kNotice = "NOTICE.txt";

// Le dossier a-t-il de quoi compiler une fenêtre de bureau ?
bool hasKit(const fs::path& dir)
{
    std::error_code ec;
    return !dir.empty() && fs::is_regular_file(dir / "imgui" / "imgui.cpp", ec) && fs::is_regular_file(dir / "sdl3" / "include" / "SDL3" / "SDL.h", ec);
}

}  // namespace

fs::path thirdPartyDir()
{
    std::error_code ec;
    // Nommé : c'est lui, même s'il lui manque quelque chose — l'erreur le dira mieux qu'un autre dossier pris à sa place.
    const std::string forced = getEnv("FILAIRE_TIERS");
    if (!forced.empty()) return fs::absolute(toPath(forced), ec);
    std::vector<fs::path> candidates;
    if (const fs::path dev = resourceDevRoot(); !dev.empty()) candidates.push_back(dev / "tiers");
    if (const fs::path exe = executableDir(); !exe.empty()) {
        candidates.push_back(exe / "tiers");
        candidates.push_back(exe.parent_path() / "tiers");
    }
    for (const fs::path& dir : candidates)
        if (hasKit(dir)) return dir;
    return fs::path();
}

fs::path thirdPartyCache()
{
    const std::string forced = getEnv("FILAIRE_CACHE_TIERS");
    if (!forced.empty()) {
        std::error_code ec;
        return fs::absolute(toPath(forced), ec);
    }
#if FL_WINDOWS
    const std::string base = getEnv("LOCALAPPDATA");
    return base.empty() ? fs::path() : toPath(base) / toPath("Filaire") / toPath("Tiers");
#else
    const std::string xdg = getEnv("XDG_CACHE_HOME");
    if (!xdg.empty()) return toPath(xdg) / "filaire" / "tiers";
    const std::string home = getEnv("HOME");
    return home.empty() ? fs::path() : toPath(home) / ".cache" / "filaire" / "tiers";
#endif
}

std::string thirdPartyTarget(const std::string& triple)
{
    const std::string t = toLowerAscii(triple);
    const std::size_t dash = t.find('-');
    if (dash == std::string::npos) return std::string();   // « x64 » : MSVC
    std::string arch = t.substr(0, dash);
    if (arch == "amd64") arch = "x86_64";
    if (arch == "arm64") arch = "aarch64";
    const auto has = [&](const char* word) { return t.find(word) != std::string::npos; };
    // « x86_64-w64-mingw32 » (g++), « x86_64-w64-windows-gnu » (clang++ de MinGW) ; « x86_64-pc-windows-msvc » n'en est pas.
    if (has("mingw") || (has("windows") && has("gnu"))) return "mingw-" + arch;
    if (has("linux")) return "linux-" + arch;
    if (has("apple") || has("darwin")) return "macos-" + arch;
    return std::string();
}

std::string thirdPartyKey(const std::string& text)
{
    // FNV-1a, 64 bits : un nom de dossier, pas une preuve — chaque objet garde son empreinte à lui (compile.cpp).
    std::uint64_t h = 14695981039346656037ull;
    for (const char c : text) h = (h ^ static_cast<unsigned char>(c)) * 1099511628211ull;
    char out[24];
    std::snprintf(out, sizeof out, "%016llx", static_cast<unsigned long long>(h));
    return out;
}

void fillDesktopKit(DesktopKit& kit)
{
    kit = DesktopKit();
    kit.wanted = true;
    const fs::path root = thirdPartyDir();
    if (!hasKit(root)) {
        const fs::path exe = executableDir();
        kit.error = "La fenêtre de bureau demande Dear ImGui et SDL3, que Filaire garde dans son dossier « tiers » : " +
                    (root.empty() ? "ce dossier n'est pas à côté de l'outil" + (exe.empty() ? std::string() : " (" + nativePath(exe) + ")")
                                  : "celui que nomme FILAIRE_TIERS, " + nativePath(root) + ", ne les contient pas") +
                    ". Laissez l'outil dans le dossier de Filaire, ou nommez ce dossier « tiers » dans la variable d'environnement FILAIRE_TIERS";
        return;
    }
    kit.root = fromPath(root);
    for (const char* source : kImguiSources) kit.sources.push_back(fromPath(root / toPath(source)));
    for (const char* dir : kIncludeDirs) kit.includeDirs.push_back(fromPath(root / toPath(dir)));
    for (const char* define : kDefines) kit.defines.push_back(define);
    if (const fs::path cache = thirdPartyCache(); !cache.empty()) kit.cache = fromPath(cache);
    kit.sdl = getEnv("FILAIRE_SDL");
}

std::string desktopLibrary(const DesktopKit& kit, const Toolchain& toolchain, std::string& why)
{
    std::error_code ec;
    const auto unknown = [&]() {
        why = "La fenêtre de bureau ne se compile pas encore avec " + toolchain.name +
              " : Filaire livre SDL3 compilée pour MinGW-w64 (g++ ou clang++, 64 bits). Choisissez ce compilateur, ou la fenêtre du navigateur dans la fiche de la vue";
        return std::string();
    };
    // MSVC d'abord, quoi que dise FILAIRE_SDL : sa ligne de commande (toolchain.cpp) ne sait pas encore compiler Dear ImGui
    // avec le programme.
    if (toolchain.id == "msvc") return unknown();
    if (!kit.sdl.empty()) {
        const fs::path named = fs::absolute(toPath(kit.sdl), ec);
        if (fs::is_regular_file(named, ec)) return fromPath(named);
        why = "La variable d'environnement FILAIRE_SDL nomme la bibliothèque SDL3 à lier, « " + kit.sdl + " », qui n'existe pas";
        return std::string();
    }
    const std::string target = thirdPartyTarget(toolchain.target);
    if (target.empty()) return unknown();
    for (const std::string& base : {kit.root, kit.cache}) {
        if (base.empty()) continue;
        const fs::path library = toPath(base) / "sdl3" / toPath(target) / kLibrary;
        if (fs::is_regular_file(library, ec)) return fromPath(library);
    }
    if (targetBits(toolchain.target) == 32) {
        why = "La fenêtre de bureau d'une vue n'existe qu'en 64 bits. Mettez le projet en 64 bits (« Architecture », dans ses options), ou choisissez la fenêtre du navigateur dans la fiche de la vue";
        return std::string();
    }
    why = "La fenêtre de bureau demande SDL3 compilée pour ce compilateur (" + toolchain.name + ", « " + target + " ») : Filaire la livre pour « mingw-x86_64 », et ne trouve " +
          "sdl3/" + target + "/" + kLibrary + " ni dans son dossier « tiers » (" + nativePath(toPath(kit.root)) + ")" +
          (kit.cache.empty() ? std::string() : " ni dans le cache du poste (" + nativePath(toPath(kit.cache)) + ")") +
          ". Sous Linux, tools/construire-sdl.sh la construit ; ou nommez-la dans la variable d'environnement FILAIRE_SDL";
    return std::string();
}

bool desktopNotice(const DesktopKit& kit, std::string& text)
{
    return !kit.root.empty() && readFile(toPath(kit.root) / kNotice, text);
}

}  // namespace fl
