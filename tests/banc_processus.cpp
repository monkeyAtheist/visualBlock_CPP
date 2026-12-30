// Banc du lancement d'un programme (src/process.cpp), sous Linux et sous Windows : l'environnement de l'enfant. Le banc se
// lance lui-même ; l'enfant (« --dit <nom>… ») écrit chaque variable demandée, ou « (absente) », puis le nombre de fois où
// ce nom est présent dans son environnement, sans tenir compte de la casse sous Windows. Sous Windows, il rend 7 si,
// dans l'environnement que l'outil lui a composé, ces noms ne se suivent pas dans l'ordre (Windows veut un bloc trié ; Wine y
// ajoute les siens à la fin, qu'on ne regarde pas).
//
//   banc_processus            : cinq lancements, et ce que chacun a vu, une ligne par variable ;
//   banc_processus --dit A B  : l'enfant.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "../src/process.h"   // sans -I src : son process.h prendrait la place de celui de Windows
#include "../src/util.h"

#if FL_WINDOWS
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
extern char** environ;
#endif

namespace {

std::string upper(std::string s)
{
#if FL_WINDOWS
    for (char& c : s)
        if (c >= 'a' && c <= 'z') c = static_cast<char>(c - 'a' + 'A');
#endif
    return s;
}

// Les noms de l'environnement de ce programme, dans l'ordre où ils y sont.
std::vector<std::string> names()
{
    std::vector<std::string> out;
#if FL_WINDOWS
    wchar_t* block = GetEnvironmentStringsW();
    for (const wchar_t* p = block; p && *p;) {
        const std::wstring entry(p);
        p += entry.size() + 1;
        out.push_back(upper(fl::narrow(entry.substr(0, entry.find(L'=', 1)))));
    }
    if (block) FreeEnvironmentStringsW(block);
#else
    for (char** e = environ; e && *e; ++e) {
        const std::string entry(*e);
        out.push_back(entry.substr(0, entry.find('=')));
    }
#endif
    return out;
}

int child(const std::vector<std::string>& asked, bool composed)
{
    const std::vector<std::string> all = names();
    std::vector<std::string> seen;   // les noms demandés, dans l'ordre de l'environnement
    for (const std::string& name : all)
        if (std::count(asked.begin(), asked.end(), name)) seen.push_back(name);
    for (const std::string& name : asked) {
        const auto n = std::count(all.begin(), all.end(), upper(name));
        std::printf("%s=%s (%d)\n", name.c_str(), n ? fl::getEnv(name).c_str() : "(absente)", static_cast<int>(n));
    }
    return FL_WINDOWS && composed && !std::is_sorted(seen.begin(), seen.end()) ? 7 : 0;
}

void launch(const char* title, const std::string& self, fl::Command cmd, const std::vector<std::string>& names)
{
    cmd.exe = self;
    cmd.args = {cmd.env.empty() && cmd.pathPrepend.empty() ? "--dit" : "--dit-compose"};
    cmd.args.insert(cmd.args.end(), names.begin(), names.end());
    std::string out;
    const int code = fl::runCapture(cmd, out);
    std::printf("== %s : %d\n%s", title, code, out.c_str());
}

}  // namespace

int main(int argc, char** argv)
{
    std::vector<std::string> args(argv + 1, argv + argc);
    if (!args.empty() && (args[0] == "--dit" || args[0] == "--dit-compose"))
        return child(std::vector<std::string>(args.begin() + 1, args.end()), args[0] == "--dit-compose");
    const std::string self = args.empty() ? std::string(argv[0]) : args[0];
    const std::string sep = FL_WINDOWS ? ";" : ":";

    launch("rien de plus", self, fl::Command(), {"BANC_HERITEE", "BANC_NEUVE"});

    fl::Command more;
    more.env = {{"BANC_NEUVE", "un = deux"}, {"BANC_HERITEE", "remplacée"}, {"BANC_VIDE", ""}, {"", "ignorée"}};
    launch("des variables de plus", self, more, {"BANC_NEUVE", "BANC_HERITEE", "BANC_VIDE", "BANC_AUTRE"});

    fl::Command folders;
    folders.pathPrepend = "premier dossier" + sep + "second";
    launch("des dossiers en tête du PATH", self, folders, {"PATH", "BANC_HERITEE"});

    fl::Command both;
    both.pathPrepend = "devant";
    both.env = {{"PATH", "à la place"}, {"ZZZ_BANC", "la dernière"}, {"AAA_BANC", "la première"}};
    launch("un PATH remplacé, puis un dossier devant", self, both, {"PATH", "AAA_BANC", "ZZZ_BANC"});

    fl::Command twice;
    twice.env = {{"BANC_NEUVE", "un"}, {"BANC_NEUVE", "deux"}};
    launch("deux fois la même", self, twice, {"BANC_NEUVE"});
    return 0;
}
