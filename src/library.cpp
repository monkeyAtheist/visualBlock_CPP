// library.cpp — voir library.h.
#include "library.h"

#include <algorithm>
#include <cctype>
#include <set>

#include "blocks.h"
#include "codegen.h"
#include "util.h"

namespace fl {

namespace {

// Ce qu'une valeur devient en C.
enum class Shape { None, Number, Bool, Enum, Text, Array };

Shape shapeOf(Type t)
{
    if (t.rank == 0) {
        if (t.base == Base::Bool) return Shape::Bool;
        if (t.base == Base::Enum) return Shape::Enum;
        if (t.base == Base::String) return Shape::Text;
        return isRealBase(t.base) ? Shape::Number : Shape::None;
    }
    return t.rank == 1 && (t.base == Base::Bool || isRealBase(t.base)) ? Shape::Array : Shape::None;
}

// Le type C d'un nombre, d'un booléen, d'une énumération, ou des éléments d'un tableau. Un booléen est un entier : la
// taille de « bool » n'est pas la même partout.
std::string cType(Type t)
{
    return t.base == Base::Bool || t.base == Base::Enum ? std::string("int32_t") : cppType(Type(t.base));
}

// Un commentaire d'une ligne : un saut de ligne ou une barre oblique inverse finale le prolongeraient sur le code.
std::string oneLine(const std::string& s)
{
    std::string out;
    for (const char c : s) out += c == '\n' || c == '\r' || c == '\t' ? ' ' : c;
    out = trim(out);
    while (!out.empty() && (out.back() == '\\' || out.back() == ' ')) out.pop_back();
    return out;
}

std::string upper(std::string s)
{
    for (char& c : s) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return s;
}

// Une entrée ou une sortie du VI, et les paramètres C qui la portent. Une entrée et sortie est « in » et « out » : un nombre
// y passe par un seul pointeur, une chaîne ou un tableau par une entrée et une sortie.
struct Port {
    const Terminal* t = nullptr;
    Shape shape = Shape::None;
    bool in = false;
    bool out = false;
    std::string name;       // l'entrée, ou le pointeur d'un nombre
    std::string count;      // le nombre d'éléments d'un tableau reçu
    std::string outName;    // la sortie
    std::string outCount;
    std::string local;      // la variable passée au VI
    std::string made;       // la copie d'une chaîne ou d'un tableau rendu
};

struct Param {
    std::string text;   // « const double* mesures »
    std::string note;
};

struct Signature {
    std::vector<Port> ports;    // les entrées, puis les sorties
    std::vector<Param> params;
};

// Les paramètres suivent l'ordre du tableau des variables du VI, les entrées puis les sorties. Celui de la fonction du VI
// (de haut en bas sur la feuille) changerait la fonction exportée dès qu'on y déplace un bloc, sans que le compilateur du
// programme qui l'appelle puisse le voir : deux « double* » échangés se valent pour lui.
std::vector<const Terminal*> inTableOrder(const Vi& vi, const std::vector<Terminal>& side)
{
    const auto rank = [&](const Terminal* t) {
        std::size_t k = 0;
        while (k < vi.variables.size() && vi.variables[k].id != t->id) ++k;
        return k;
    };
    std::vector<const Terminal*> out;
    for (const Terminal& t : side) out.push_back(&t);
    std::stable_sort(out.begin(), out.end(), [&](const Terminal* a, const Terminal* b) { return rank(a) < rank(b); });
    return out;
}

Signature signatureOf(const ProjectAnalysis& analysis, const Vi& vi, const ViInterface& iface)
{
    Signature s;
    // « restrict » est un mot du C, et pas du C++ : l'identifiant du VI ne l'évite pas de lui-même.
    std::set<std::string> taken{"restrict"};
    for (const std::vector<Terminal>* side : {&iface.inputs, &iface.outputs})
        for (const Terminal& t : *side)
            if (t.ident != "restrict") taken.insert(t.ident);
    const auto fresh = [&](const std::string& wanted) {
        std::string name = wanted;
        for (int k = 2; !taken.insert(name).second; ++k) name = wanted + "_" + std::to_string(k);
        return name;
    };
    const auto own = [&](const Terminal& t) { return t.ident == "restrict" ? fresh(t.ident) : t.ident; };
    const auto noteOf = [&](const Terminal& t, const char* way) {
        std::string note = std::string(way) + " « " + oneLine(t.name) + " » : " + typeLabel(t.type);
        if (const TypeInfo* info = t.type.base == Base::Enum ? analysis.findType(t.type) : nullptr) {
            std::vector<std::string> values;
            for (const ValueInfo& v : info->values) values.push_back(std::to_string(v.value) + " " + oneLine(v.name));
            note += " (" + join(values, ", ") + ")";
        }
        return note;
    };
    const auto addOut = [&](Port& p, const std::string& name) {
        const Terminal& t = *p.t;
        const std::string note = noteOf(t, "sortie");
        p.outName = name;
        if (p.shape == Shape::Text) s.params.push_back({"char** " + name, note + ", à libérer"});
        else if (p.shape == Shape::Array) {
            p.outCount = fresh(name + "_count");
            s.params.push_back({cType(t.type) + "** " + name, note + ", à libérer"});
            s.params.push_back({"size_t* " + p.outCount, "son nombre d'éléments"});
        } else s.params.push_back({cType(t.type) + "* " + name, note});
    };
    for (const Terminal* each : inTableOrder(vi, iface.inputs)) {
        const Terminal& t = *each;
        Port p;
        p.t = &t;
        p.shape = shapeOf(t.type);
        p.in = true;
        p.out = t.inout;
        p.name = own(t);
        const std::string note = noteOf(t, "entrée");
        if (p.shape == Shape::Text) s.params.push_back({"const char* " + p.name, note});
        else if (p.shape == Shape::Array) {
            p.count = fresh(p.name + "_count");
            s.params.push_back({"const " + cType(t.type) + "* " + p.name, note});
            s.params.push_back({"size_t " + p.count, "son nombre d'éléments"});
        } else s.params.push_back({cType(t.type) + (t.inout ? "* " : " ") + p.name, t.inout ? noteOf(t, "entrée et sortie") : note});
        s.ports.push_back(p);
    }
    for (Port& p : s.ports)
        if (p.out && (p.shape == Shape::Text || p.shape == Shape::Array)) addOut(p, fresh(p.name + "_out"));
    for (const Terminal* each : inTableOrder(vi, iface.outputs)) {
        const Terminal& t = *each;
        if (t.inout) continue;
        Port p;
        p.t = &t;
        p.shape = shapeOf(t.type);
        p.out = true;
        addOut(p, own(t));
        s.ports.push_back(p);
    }
    for (Port& p : s.ports) {
        p.local = fresh("v_" + p.t->ident);
        if (p.out && (p.shape == Shape::Text || p.shape == Shape::Array)) p.made = fresh("r_" + p.t->ident);
    }
    return s;
}

// Les VI exportés, sans doublon, dans l'ordre de project.json.
std::vector<std::string> exportedVis(const Project& project, const ProjectAnalysis& analysis)
{
    std::vector<std::string> out;
    std::set<std::string> seen;
    for (const std::string& vi : project.exports)
        if (analysis.vis.count(vi) && seen.insert(vi).second) out.push_back(vi);
    return out;
}

std::string banner(const std::string& what)
{
    return "// Généré par Filaire " + std::string(kVersion) + " — " + what + "\n// Ne pas modifier : ce fichier est réécrit à chaque génération.\n";
}

}  // namespace

std::string exportPrefix(const Project& project)
{
    const std::string name = projectIdent(project);
    return name[0] >= '0' && name[0] <= '9' ? "bib" + name : name;
}

std::string exportName(const Project& project, const ProjectAnalysis& analysis, const std::string& vi)
{
    const auto it = analysis.vis.find(vi);
    const std::string func = it == analysis.vis.end() ? std::string("vi_") + asciiIdent(vi) : it->second.iface.funcName;
    return exportPrefix(project) + "_" + (startsWith(func, "vi_") ? func.substr(3) : func);
}

std::string exportRefusal(const Project& project, const ProjectAnalysis& analysis, const std::string& vi)
{
    const auto it = project.vis.find(vi);
    if (it == project.vis.end() || !analysis.vis.count(vi)) return "Le VI « " + vi + " », à exporter, n'existe pas dans le projet.";
    const ViInterface& iface = analysis.vis.at(vi).iface;
    if (it->second.isMember())
        return "« " + it->second.member + " » est un membre de la classe « " + it->second.cls + " » : il ne s'exporte pas. Exportez un VI qui l'appelle.";
    if (iface.generic) return "« " + vi + " » est un VI générique : il ne s'exporte pas, son type T venant de chaque appel. Exportez un VI qui l'appelle.";
    if (!iface.form.empty()) return "« " + vi + " » reçoit ses valeurs sous une forme variadique du C++ : il ne s'exporte pas. Choisissez la forme tableau.";
    const std::string name = exportName(project, analysis, vi);
    const std::string prefix = exportPrefix(project) + "_";
    for (const char* own : {"free", "last_error", "last_error_code"})
        if (name == prefix + own) return "« " + vi + " » prendrait le nom d'une fonction de la bibliothèque, « " + name + " » : renommez-le.";
    for (const std::vector<Terminal>* side : {&iface.inputs, &iface.outputs})
        for (const Terminal& t : *side)
            if (t.type != Type::Unknown && shapeOf(t.type) == Shape::None)
                return "« " + vi + " » ne s'exporte pas : « " + t.name + " » est de type " + typeLabel(t.type) +
                       ". Une fonction exportée ne reçoit et ne rend que des nombres, des booléens, des énumérations, des chaînes, et des tableaux "
                       "à une dimension de nombres ou de booléens.";
    return std::string();
}

std::string libraryFile(const Project& project)
{
    return "lib_" + projectIdent(project);
}

GeneratedFile libraryHeader(const Project& project, const ProjectAnalysis& analysis, const std::string& windowsLibs, const std::string& otherLibs)
{
    const std::string lib = executableName(project);
    const std::string pre = exportPrefix(project);
    const std::string big = upper(pre);
    std::string h = banner("les fonctions de la bibliothèque « " + oneLine(project.name) + " », pour un programme en C ou en C++.");
    h += "//\n";
    h += "// Avec la DLL, " + lib + ".dll va à côté du programme, qui se lie à :\n";
    h += "//   MinGW   lib" + lib + ".dll.a           g++ programme.cpp lib" + lib + ".dll.a\n";
    h += "//   MSVC    " + lib + ".dll.lib            cl programme.cpp " + lib + ".dll.lib\n";
    h += "//           Compilée par MinGW, la DLL n'a pas ce fichier ; il se tire de " + lib + ".def :\n";
    h += "//           lib /def:" + lib + ".def /out:" + lib + ".dll.lib /machine:" + (project.options.bits == "32" ? "x86" : "x64") + "\n";
    h += "//   Linux   lib" + lib + ".so             g++ programme.cpp -L. -l" + lib + " -Wl,-rpath,'$ORIGIN'\n";
    h += "// Avec la bibliothèque statique, le programme se lie par le compilateur C++ qui l'a produite (celle de MinGW ne va\n";
    h += "// pas avec MSVC, ni l'inverse) :\n";
    h += "//   MinGW   g++ -static programme.cpp " + lib + ".lib" + (windowsLibs.empty() ? "" : " " + windowsLibs) + "\n";
    h += "//   MSVC    cl /MD programme.cpp " + lib + ".lib      (/MDd en mode Débogage)\n";
    h += "//   Linux   g++ programme.cpp lib" + lib + ".a" + (otherLibs.empty() ? "" : " " + otherLibs) + "\n";
    h += "//\n";
    h += "// Chaque fonction rend " + big + "_OK, ou un code d'erreur ; " + pre + "_last_error() dit alors ce qui n'a pas été.\n";
    h += "// Les chaînes sont en UTF-8. Une chaîne ou un tableau rendu (« à libérer ») se rend à " + pre + "_free. Une sortie dont on\n";
    h += "// n'a que faire se passe à NULL. Après une erreur, les sorties valent zéro, ou NULL.\n";
    h += "// Deux appels à la fois, depuis deux fils d'exécution, sont à éviter : les VI peuvent partager des variables globales.\n";
    h += "#ifndef FILAIRE_" + big + "_H\n#define FILAIRE_" + big + "_H\n\n";
    h += "#include <stddef.h>\n#include <stdint.h>\n\n";
    h += "#if defined(_WIN32)\n#  define " + big + "_CALL __cdecl\n";
    h += "#  if defined(" + big + "_EXPORTS)   /* la DLL elle-même, quand Filaire la compile */\n";
    h += "#    define " + big + "_API __declspec(dllexport)\n#  else\n#    define " + big + "_API\n#  endif\n";
    h += "#else\n#  define " + big + "_CALL\n#  if defined(__GNUC__)\n#    define " + big + "_API __attribute__((visibility(\"default\")))\n";
    h += "#  else\n#    define " + big + "_API\n#  endif\n#endif\n\n";
    h += "#define " + big + "_OK 0\n";
    h += "#define " + big + "_ERROR 1      /* le VI a levé une erreur : " + pre + "_last_error() et " + pre + "_last_error_code() */\n";
    h += "#define " + big + "_ARGUMENT 2   /* un argument ne convient pas : le VI n'a pas été exécuté */\n\n";
    h += "#ifdef __cplusplus\nextern \"C\" {\n#endif\n\n";
    h += "// Le message de la dernière erreur de ce fil d'exécution ; vide si le dernier appel a réussi. Il reste à la bibliothèque.\n";
    h += big + "_API const char* " + big + "_CALL " + pre + "_last_error(void);\n";
    h += "// Le code de cette erreur, celui que le VI a levé ; 0 s'il n'y en a pas.\n";
    h += big + "_API int32_t " + big + "_CALL " + pre + "_last_error_code(void);\n";
    h += "// Libère une chaîne ou un tableau rendu par la bibliothèque ; sans effet sur NULL.\n";
    h += big + "_API void " + big + "_CALL " + pre + "_free(void* memory);\n";
    for (const std::string& vi : exportedVis(project, analysis)) {
        const Signature s = signatureOf(analysis, project.vis.at(vi), analysis.vis.at(vi).iface);
        h += "\n// VI « " + oneLine(vi) + " »";
        const std::string description = oneLine(project.vis.at(vi).description);
        h += description.empty() ? "\n" : " : " + description + "\n";
        h += big + "_API int32_t " + big + "_CALL " + exportName(project, analysis, vi) + "(";
        if (s.params.empty()) h += "void";
        std::size_t width = 0;
        for (const Param& p : s.params) width = std::max(width, p.text.size() + 1);
        for (std::size_t k = 0; k < s.params.size(); ++k)
            h += "\n    " + s.params[k].text + (k + 1 < s.params.size() ? "," : " ") + std::string(width - s.params[k].text.size(), ' ') + "/* " + replaceAll(s.params[k].note, "*/", "* /") + " */";
        h += s.params.empty() ? ");\n" : "\n);\n";
    }
    h += "\n#ifdef __cplusplus\n}\n#endif\n\n#endif\n";
    return {libraryFile(project) + ".h", h};
}

GeneratedFile librarySource(const Project& project, const ProjectAnalysis& analysis, const std::string& defines)
{
    const std::string lib = executableName(project);
    const std::string pre = exportPrefix(project);
    const std::string big = upper(pre);
    const std::vector<std::string> vis = exportedVis(project, analysis);
    std::string s = banner("les fonctions que la bibliothèque « " + oneLine(project.name) + " » exporte : chacune appelle un VI.");
    s += defines;
    if (project.type == "dll") s += "#define " + big + "_EXPORTS   // les fonctions de l'en-tête sont exportées par la DLL\n";
    s += "#include \"" + libraryFile(project) + ".h\"\n\n#include <string>\n#include <vector>\n\n#include \"fl_runtime.h\"\n#include \"fl_export.h\"\n";
    for (const std::string& vi : vis) s += "#include \"" + analysis.vis.at(vi).iface.funcName + ".h\"\n";
    s += "\nextern \"C\" {\n\n";
    s += big + "_API const char* " + big + "_CALL " + pre + "_last_error(void) { return flrt::export_state().text; }\n";
    s += big + "_API int32_t " + big + "_CALL " + pre + "_last_error_code(void) { return flrt::export_state().code; }\n";
    s += big + "_API void " + big + "_CALL " + pre + "_free(void* memory) { std::free(memory); }\n";
    for (const std::string& vi : vis) {
        const ViInterface& iface = analysis.vis.at(vi).iface;
        const Signature sig = signatureOf(analysis, project.vis.at(vi), iface);
        std::vector<std::string> params;
        for (const Param& p : sig.params) params.push_back(p.text);
        s += "\n// VI « " + oneLine(vi) + " »\n";
        s += big + "_API int32_t " + big + "_CALL " + exportName(project, analysis, vi) + "(" + (params.empty() ? "void" : join(params, ", ")) + ")\n{\n";
        s += "    flrt::export_begin();\n";
        // Les sorties d'abord : après une erreur, le programme qui appelle n'y lit rien d'indéterminé.
        for (const Port& p : sig.ports) {
            if (p.outName.empty()) continue;
            const bool pointer = p.shape == Shape::Text || p.shape == Shape::Array;
            s += "    if (" + p.outName + ") *" + p.outName + " = " + (pointer ? "nullptr" : "0") + ";\n";
            if (!p.outCount.empty()) s += "    if (" + p.outCount + ") *" + p.outCount + " = 0;\n";
        }
        const auto refuse = [&](const std::string& when, const Port& p, const std::string& why) {
            s += "    if (" + when + ") return flrt::export_refuse(" + cppStringLiteral("« " + p.t->name + " » : " + why) + ");\n";
        };
        for (const Port& p : sig.ports) {
            if (!p.in) continue;
            if (p.shape == Shape::Text) refuse("!" + p.name, p, "la chaîne manque (NULL)");
            else if (p.shape == Shape::Array) refuse("!" + p.name + " && " + p.count + " > 0", p, "le tableau manque (NULL)");
            else if (p.out) refuse("!" + p.name, p, "la valeur manque (NULL)");
            if (p.shape != Shape::Enum) continue;
            const std::string value = (p.out ? "*" : "") + p.name;
            std::vector<std::string> tests;
            std::set<long long> values;
            if (const TypeInfo* info = analysis.findType(p.t->type))
                for (const ValueInfo& v : info->values)
                    if (values.insert(v.value).second) tests.push_back(value + " != " + std::to_string(v.value));
            if (!tests.empty()) refuse(join(tests, " && "), p, "ce n'est pas une valeur de l'énumération");
        }
        s += "    try {\n";
        std::vector<std::string> args;
        for (const Port& p : sig.ports) {
            const std::string type = cppType(p.t->type);
            const std::string from = (p.out ? "*" : "") + p.name;   // un nombre reçu
            s += "        " + std::string(p.out ? "" : "const ") + type + " " + p.local;
            if (!p.in) s += "{}";
            else if (p.shape == Shape::Text) s += "(" + p.name + ")";
            else if (p.shape == Shape::Array) s += " = flrt::export_vector<" + cppType(p.t->type.element()) + ">(" + p.name + ", " + p.count + ")";
            else if (p.shape == Shape::Bool) s += " = " + from + " != 0";
            else if (p.shape == Shape::Enum) s += " = static_cast<" + type + ">(" + from + ")";
            else s += " = " + from;
            s += ";\n";
        }
        // La fonction du VI a son ordre à elle.
        const auto pass = [&](const Terminal& t) {
            for (const Port& p : sig.ports)
                if (p.t->id == t.id) args.push_back(p.local);
        };
        for (const Terminal& t : iface.inputs) pass(t);
        for (const Terminal& t : iface.outputs)
            if (!t.inout) pass(t);
        if (iface.callSite) args.push_back("flrt::CallSite{\"\", \"\", __FILE__, __LINE__}");
        for (const Terminal& t : iface.inputs)
            if (t.texted) args.push_back(cppStringLiteral("appel de " + exportName(project, analysis, vi) + " (" + t.ident + ")"));
        s += "        " + (iface.callName.empty() ? iface.funcName : iface.callName) + "(" + join(args, ", ") + ");\n";
        // Tout ce qui peut échouer (la mémoire des copies) d'abord ; les sorties ne sont écrites qu'ensuite.
        for (const Port& p : sig.ports) {
            if (p.made.empty()) continue;
            if (p.shape == Shape::Text) s += "        flrt::ExportCopy<char> " + p.made + "(" + p.outName + " ? flrt::export_text(" + p.local + ") : nullptr);\n";
            else
                s += "        flrt::ExportCopy<" + cType(p.t->type) + "> " + p.made + "(" + p.outName + " ? flrt::export_items<" + cType(p.t->type) + ">(" + p.local +
                     ") : nullptr);\n";
        }
        for (const Port& p : sig.ports) {
            if (!p.out) continue;
            if (!p.made.empty()) {
                s += "        if (" + p.outName + ") *" + p.outName + " = " + p.made + ".release();\n";
                if (!p.outCount.empty()) s += "        if (" + p.outCount + ") *" + p.outCount + " = " + p.local + ".size();\n";
                continue;
            }
            const std::string value = p.shape == Shape::Bool ? p.local + " ? 1 : 0" : p.shape == Shape::Enum ? "static_cast<int32_t>(" + p.local + ")" : p.local;
            const std::string& target = p.in ? p.name : p.outName;
            s += "        " + (p.in ? std::string() : "if (" + target + ") ") + "*" + target + " = " + value + ";\n";
        }
        s += "    } catch (...) {\n        return flrt::export_caught();\n    }\n    return flrt::export_done();\n}\n";
    }
    s += "\n}  // extern \"C\"\n";
    return {libraryFile(project) + ".cpp", s};
}

}  // namespace fl
