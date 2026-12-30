// launch.cpp — voir launch.h.
#include "launch.h"

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <system_error>

#include "options.h"
#include "textproject.h"
#include "util.h"

namespace fl {

namespace {

#if FL_WINDOWS
constexpr char kPathSeparator = ';';
#else
constexpr char kPathSeparator = ':';
#endif

// Un fichier copié : identique (même taille, même date), il n'est pas refait — le programme qui tourne peut le tenir.
bool copyFile(const fs::path& from, const fs::path& to, bool& copied, std::string& err)
{
    std::error_code ec;
    copied = false;
    if (fs::equivalent(from, to, ec)) return true;
    if (fs::is_regular_file(to, ec) && fs::file_size(to, ec) == fs::file_size(from, ec) && fs::last_write_time(to, ec) == fs::last_write_time(from, ec)) return true;
    fs::create_directories(to.parent_path(), ec);
    ec.clear();
    fs::copy_file(from, to, fs::copy_options::overwrite_existing, ec);
    if (ec) {
        err = "« " + fromPath(from.filename()) + " » n'a pas pu être copié dans " + nativePath(to.parent_path()) + " (" + ec.message() + ")";
        if (fs::is_regular_file(to, ec)) err += " : un programme le tient-il encore ? Fermez-le, puis recommencez";
        return false;
    }
    fs::last_write_time(to, fs::last_write_time(from, ec), ec);
    copied = true;
    return true;
}

// Ce que produit la compilation, et ce qui va à côté : le fichier, et son nom là où il se copie.
std::vector<std::pair<fs::path, std::string>> products(const PreparedBuild& build)
{
    std::vector<std::pair<fs::path, std::string>> out{{build.executable, fromPath(build.executable.filename())}};
    if (build.request.output == "lib" && !build.header.empty()) out.push_back({build.header, fromPath(build.header.filename())});
    out.insert(out.end(), build.generated.copies.begin(), build.generated.copies.end());
    return out;
}

std::uint32_t number(const std::string& bytes, std::size_t at, int size)
{
    std::uint32_t value = 0;
    for (int i = 0; i < size; ++i)
        if (at + static_cast<std::size_t>(i) < bytes.size()) value |= static_cast<std::uint32_t>(static_cast<unsigned char>(bytes[at + static_cast<std::size_t>(i)])) << (8 * i);
    return value;
}

// Le programme cible, tel qu'une option le nomme : un chemin, entier ou depuis le dossier du projet ; un nom seul se cherche
// là, puis dans le PATH. inPath : c'est là qu'il était. Vide s'il est introuvable.
fs::path findProgram(const fs::path& projectDir, const std::string& text, bool& inPath)
{
    inPath = false;
    std::error_code ec;
    const fs::path named = optionPath(projectDir, text);
    if (fs::is_regular_file(named, ec)) return named;
    fs::path with = named;
    with += exeSuffix();
    if (fs::is_regular_file(with, ec)) return with;
    if (text.find_first_of("/\\") != std::string::npos) return {};
    std::string bare = text;
    if (*exeSuffix() && endsWith(toLowerAscii(bare), exeSuffix())) bare.resize(bare.size() - std::string(exeSuffix()).size());
    const std::string found = findInPath(bare);
    inPath = !found.empty();
    return toPath(found);
}

// « C:\banc\banc.py » n'est pas un programme que le système sait lancer.
std::string notAProgram(const fs::path& program)
{
#if FL_WINDOWS
    const std::string extension = toLowerAscii(fromPath(program.extension()));
    if (extension == ".exe" || extension == ".com" || extension == ".bat" || extension == ".cmd") return std::string();
#else
    std::error_code ec;
    if ((fs::status(program, ec).permissions() & (fs::perms::owner_exec | fs::perms::group_exec | fs::perms::others_exec)) != fs::perms::none) return std::string();
#endif
    return "« " + fromPath(program.filename()) + " » n'est pas un programme : donnez celui qui l'ouvre (python, par exemple), et ce fichier dans ses arguments";
}

}  // namespace

std::string machineOf(const fs::path& file)
{
    std::ifstream in(file, std::ios::binary);
    std::string head(4096, '\0');
    in.read(&head[0], static_cast<std::streamsize>(head.size()));
    head.resize(static_cast<std::size_t>(in.gcount()));
    // Linux : l'en-tête ELF dit sa classe et son processeur.
    if (head.compare(0, 4, "\x7f" "ELF") == 0) {
        const std::uint32_t machine = number(head, 18, 2);
        return machine == 0xB7 ? "ARM 64 bits" : machine == 0x3E ? "64 bits" : machine == 0x03 ? "32 bits" : "";
    }
    // Windows : l'en-tête PE, dont la place est écrite à 0x3C.
    if (head.compare(0, 2, "MZ") != 0) return std::string();
    const std::size_t pe = number(head, 0x3C, 4);
    if (pe + 24 > head.size() || head.compare(pe, 4, std::string("PE\0\0", 4)) != 0) return std::string();
    const std::uint32_t machine = number(head, pe + 4, 2);
    if (machine == 0xAA64) return "ARM 64 bits";
    if (machine == 0x8664) return "64 bits";
    if (machine != 0x014C) return std::string();
    // Un programme .NET s'écrit toujours comme un programme 32 bits ; il n'en est un que s'il le demande (32BITREQUIRED). Son
    // en-tête à lui est le quinzième des répertoires, à une adresse que la table des sections ramène à une place du fichier.
    const std::size_t optional = pe + 24;
    const std::uint32_t clr = number(head, optional + 96 + 14 * 8, 4);
    if (number(head, optional, 2) != 0x10B || number(head, optional + 92, 4) < 15 || clr == 0) return "32 bits";
    const std::size_t sections = optional + number(head, pe + 20, 2);
    for (std::uint32_t i = 0; i < number(head, pe + 6, 2); ++i) {
        const std::size_t section = sections + 40 * i;
        const std::uint32_t size = number(head, section + 16, 4), address = number(head, section + 12, 4);
        if (clr < address || clr >= address + size) continue;
        std::string flags(4, '\0');
        in.clear();
        in.seekg(static_cast<std::streamoff>(clr - address + number(head, section + 20, 4) + 16));
        in.read(&flags[0], 4);
        return in.gcount() == 4 && !(number(flags, 0, 4) & 2) ? std::string() : std::string("32 bits");
    }
    return "32 bits";
}

bool deliver(const PreparedBuild& build, std::string& said, std::string& err)
{
    said.clear();
    if (build.copyTo.empty()) return true;
    std::error_code ec;
    fs::create_directories(build.copyTo, ec);
    if (!fs::is_directory(build.copyTo, ec)) {
        err = "Le dossier où copier ce qui est produit n'existe pas, et n'a pas pu être créé : " + nativePath(build.copyTo);
        return false;
    }
    std::vector<std::string> names;
    for (const auto& product : products(build)) {
        bool copied = false;
        if (!copyFile(product.first, build.copyTo / toPath(product.second), copied, err)) return false;
        if (copied) names.push_back(product.second);
    }
    if (!names.empty()) said = "Copié dans " + nativePath(build.copyTo) + " : " + join(names, ", ");
    return true;
}

RunPlan planRun(const PreparedBuild& build, const std::optional<std::vector<std::string>>& args)
{
    RunPlan plan;
    const ProjectOptions& options = build.options;
    const fs::path bin = build.executable.parent_path();
    std::vector<std::string> unknown;
    const auto expand = [&](const std::string& text) { return expandVariables(text, build.variables, &unknown); };
    std::error_code ec;

    plan.command.env.push_back({kConsoleVariable, "1"});   // un projet textuel : sa sortie passe par Filaire, et part aussitôt
    fs::path dir = build.projectDir;
    plan.host = build.request.output != "exe";
    if (plan.host) {
        if (options.program.empty()) {
            plan.error = "une bibliothèque ne s'exécute pas seule, et le projet ne nomme pas de programme cible";
            return plan;
        }
        const std::string wanted = expand(options.program);
        bool inPath = false;
        const fs::path program = findProgram(build.projectDir, wanted, inPath);
        if (program.empty()) {
            const bool bare = wanted.find_first_of("/\\") == std::string::npos;
            plan.error = "le programme cible est introuvable : " + (bare ? "« " + wanted + " », ni dans le dossier du projet ni dans le PATH" : nativePath(optionPath(build.projectDir, wanted)));
            return plan;
        }
        plan.error = notAProgram(program);
        if (!plan.error.empty()) return plan;
        plan.command.exe = nativePath(program);
        if (!inPath) dir = program.parent_path();

        // La DLL à côté de lui, si le projet le demande ; sinon, une autre qui s'y trouverait serait prise à sa place.
        const std::string file = fromPath(build.executable.filename());
        const fs::path beside = program.parent_path() / build.executable.filename();
        if (options.besideProgram && build.request.output == "dll") {
            std::vector<std::string> names;
            for (const auto& product : products(build)) {
                bool copied = false;
                if (!copyFile(product.first, program.parent_path() / toPath(product.second), copied, plan.error)) return plan;
                if (copied) names.push_back(product.second);
            }
            if (!names.empty()) plan.notes.push_back("Copié à côté du programme cible : " + join(names, ", "));
        } else if (build.request.output == "dll" && fs::is_regular_file(beside, ec) && !fs::equivalent(beside, build.executable, ec) &&
                   (fs::file_size(beside, ec) != fs::file_size(build.executable, ec) || fs::last_write_time(beside, ec) != fs::last_write_time(build.executable, ec))) {
            plan.warnings.push_back("Une autre « " + file + " » est à côté du programme cible : c'est elle qu'il chargera. Cochez « Copier la DLL à côté du programme », ou retirez-la.");
        }
        const std::string host = machineOf(program), library = machineOf(build.executable);
        if (!host.empty() && !library.empty() && host != library)
            plan.warnings.push_back("Le programme cible est en " + host + ", et « " + file + " » en " + library + " : il ne pourra pas la charger.");
        // FILAIRE_SORTIE : le chemin de la DLL, pour qui la charge par son chemin.
        plan.command.env.insert(plan.command.env.end(), build.variables.begin(), build.variables.end());
    } else {
        plan.command.exe = nativePath(build.executable);
    }

    if (args) {
        plan.command.args = *args;
    } else {
        for (const std::string& a : splitArguments(options.args)) plan.command.args.push_back(expand(a));
    }
    if (!options.dir.empty()) {
        dir = optionPath(build.projectDir, expand(options.dir));
        if (!fs::is_directory(dir, ec)) {
            plan.error = "le dossier de travail n'existe pas : " + nativePath(dir);
            return plan;
        }
    }
    plan.command.cwd = nativePath(dir);
    for (const auto& variable : options.env) plan.command.env.push_back({variable.first, expand(variable.second)});

    // Là où se cherchent les bibliothèques : le dossier de la DLL pour un programme cible, puis ceux que nomme la liaison.
    std::vector<std::string> folders;
    const auto search = [&folders](const fs::path& folder) {
        const std::string text = nativePath(folder.lexically_normal());
        if (std::find(folders.begin(), folders.end(), text) == folders.end()) folders.push_back(text);
    };
    if (plan.host) search(bin);
    for (const std::string& libdir : build.request.options.libdirs) search(build.request.buildDir / toPath(libdir));
    for (const std::string& lib : build.request.options.libs)
        if (lib.find_first_of("/\\") != std::string::npos) search((build.request.buildDir / toPath(lib)).parent_path());
    plan.command.pathPrepend = join(folders, std::string(1, kPathSeparator));
#if !FL_WINDOWS
    // Hors de Windows, elles ne se cherchent pas dans le PATH.
    if (!folders.empty()) {
#if defined(__APPLE__)
        const std::string name = "DYLD_LIBRARY_PATH";
#else
        const std::string name = "LD_LIBRARY_PATH";
#endif
        std::string value = getEnv(name);
        for (const auto& variable : plan.command.env)
            if (variable.first == name) value = variable.second;
        plan.command.env.push_back({name, plan.command.pathPrepend + (value.empty() ? std::string() : kPathSeparator + value)});
    }
#endif
    for (const std::string& name : unknown) plan.warnings.push_back("La variable d'environnement « " + name + " », que nomme la ligne de commande du projet, n'existe pas.");
    return plan;
}

std::string explainExit(int code)
{
    switch (static_cast<std::uint32_t>(code)) {
    case 0xC0000135u: return "Windows ne l'a pas démarré : il lui manque une DLL. Celles d'une bibliothèque se copient à côté du programme par les options du projet.";
    case 0xC000007Bu: return "Windows ne l'a pas démarré : une DLL n'est pas faite pour lui (32 et 64 bits mêlés).";
    case 0xC0000139u: return "Windows ne l'a pas démarré : une de ses DLL n'a pas la fonction attendue. Est-ce la bonne version ?";
    case 0xC0000005u: return "Il a lu ou écrit hors de sa mémoire (0xC0000005).";
    case 0xC0000374u: return "Il a abîmé sa mémoire (0xC0000374).";
    case 0xC00000FDu: return "Sa pile a débordé : une fonction s'appelle sans fin (0xC00000FD).";
    case 0xC0000094u: return "Il a divisé un entier par zéro (0xC0000094).";
    case 0xC0000409u: return "Il s'est arrêté de lui-même sur une erreur grave (0xC0000409).";
#if !FL_WINDOWS
    case 128u + 11u: return "Il a lu ou écrit hors de sa mémoire (SIGSEGV).";
    case 128u + 8u: return "Il a divisé un entier par zéro (SIGFPE).";
    case 128u + 6u: return "Il s'est arrêté de lui-même sur une erreur grave (SIGABRT).";
#endif
    default: return std::string();
    }
}

}  // namespace fl
