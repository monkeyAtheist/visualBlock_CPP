// textproject.cpp — voir textproject.h.
#include "textproject.h"

#include <algorithm>
#include <cctype>

#include "codefiles.h"
#include "codeui.h"
#include "util.h"

namespace fl {

const char* const kConsoleVariable = "FILAIRE_CONSOLE";

namespace {

// « Ma mesure » : « MA_MESURE », pour les macros d'un en-tête.
std::string macroName(const std::string& name)
{
    std::string id = cppIdent(name, "projet");
    for (char& c : id) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return id;
}

const char* const kConsoleSource = R"(// fl_console.cpp : ajouté par Filaire au programme d'un projet textuel.
//
// La bibliothèque du C retient ce qu'un programme écrit tant que sa sortie n'est pas un écran. Lancé depuis l'éditeur, il
// poserait sa question après avoir attendu la réponse, et ses derniers messages se perdraient s'il s'arrêtait en faute.
// Quand c'est Filaire qui le lance, sa sortie part donc aussitôt. Lancé autrement, rien ne change.
#define _CRT_SECURE_NO_WARNINGS
#include <cstdio>
#include <cstdlib>

namespace {

struct FilaireConsole {
    FilaireConsole()
    {
        if (std::getenv("FILAIRE_CONSOLE")) std::setvbuf(stdout, nullptr, _IONBF, 0);
    }
};

const FilaireConsole filaireConsole;

}  // namespace
)";

}  // namespace

void checkTextProject(const Project& project, ProjectAnalysis& result)
{
    const auto report = [&](const char* severity, const std::string& message, const CodeFile* file = nullptr) {
        Diagnostic d;
        d.severity = severity;
        d.message = message;
        if (file) {
            d.file = file->name;
            d.line = file->entry;
        }
        result.diagnostics.push_back(d);
    };
    for (const std::string& w : project.warnings) report("warning", w);
    int sources = 0;
    std::vector<const CodeFile*> mains;
    bool maybe = false;
    for (const CodeFile& f : project.codeFiles) {
        if (!f.compiled() || project.isExcluded(f.name)) continue;
        ++sources;
        if (f.entry > 0 && f.entrySure) mains.push_back(&f);
        maybe = maybe || f.entry > 0;
    }
    if (sources == 0) {
        report("error", "Le projet n'a aucune source à compiler : ajoutez-lui un fichier .cpp ou .c.");
        return;
    }
    if (!project.isLibrary()) {
        if (!maybe) report("warning", "Aucune source du projet ne définit main : c'est par elle qu'un programme commence.");
        for (std::size_t k = 1; k < mains.size(); ++k)
            report("warning", "main est déjà définie dans " + mains[0]->name + " : un programme n'en a qu'une. Excluez du programme la source en trop.", mains[k]);
    }
    checkCodeUi(project, result);
}

bool generateTextProject(const Project& project, GeneratedProject& out, std::string& err)
{
    out = GeneratedProject();
    out.output = project.type;
    out.exeName = executableName(project);
    const bool any = std::any_of(project.codeFiles.begin(), project.codeFiles.end(),
                                 [&](const CodeFile& f) { return f.compiled() && !project.isExcluded(f.name); });
    if (!any) {
        err = "Le projet n'a aucune source à compiler : ajoutez-lui un fichier .cpp ou .c.";
        return false;
    }
    if (out.output == "exe") {
        out.files.push_back({"fl_console.cpp", kConsoleSource});
        out.sources.push_back("fl_console.cpp");
        if (project.hasView()) return generateCodeUi(project, out, err);
    }
    return true;
}

std::vector<std::pair<std::string, std::string>> starterTextProject(const std::string& name, const std::string& language, const std::string& output)
{
    const bool c = language == "c";
    if (output == "exe") {
        if (c) return {{"main.c", "/* " + name + " */\n#include <stdio.h>\n\nint main(void)\n{\n    printf(\"Bonjour !\\n\");\n    return 0;\n}\n"}};
        return {{"main.cpp", "// " + name + "\n#include <iostream>\n\nint main()\n{\n    std::cout << \"Bonjour !\\n\";\n    return 0;\n}\n"}};
    }
    // Une bibliothèque : son en-tête, que l'on donne avec elle, et sa source.
    std::string id = cppIdent(name, "projet");
    for (char& ch : id) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    if (!isCodeFileName(id + ".h", nullptr, true)) id += "_lib";   // « Math » ne masque pas math.h
    const std::string macro = macroName(name);
    const bool dll = output == "dll";
    std::string header = "/* " + name + " : ce que la bibliothèque offre à ceux qui l'appellent. */\n#pragma once\n\n";
    if (dll) {
        header += "/* La DLL exporte ses fonctions ; le programme qui inclut cet en-tête les importe. */\n"
                  "#if defined(_WIN32) && defined(" + macro + "_EXPORTS)\n"
                  "#define " + macro + "_API __declspec(dllexport)\n"
                  "#elif defined(_WIN32)\n"
                  "#define " + macro + "_API __declspec(dllimport)\n"
                  "#else\n"
                  "#define " + macro + "_API\n"
                  "#endif\n\n";
    }
    header += "#ifdef __cplusplus\nextern \"C\" {\n#endif\n\n" + (dll ? macro + "_API " : std::string()) + "int " + id +
              "_additionner(int a, int b);\n\n#ifdef __cplusplus\n}\n#endif\n";
    const std::string source = (c ? "/* " + name + " */\n" : "// " + name + "\n") + (dll ? "#define " + macro + "_EXPORTS\n" : std::string()) +
                               "#include \"" + id + ".h\"\n\nint " + id + "_additionner(int a, int b)\n{\n    return a + b;\n}\n";
    return {{id + ".h", header}, {id + (c ? ".c" : ".cpp"), source}};
}

}  // namespace fl
