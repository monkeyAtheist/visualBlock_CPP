// banc_ssh_windows.cpp — les branches Windows de SSH (fl_ssh.h, et fl_files.h pour le chemin de l'exécutable),
// lues comme sous Windows : _WIN32 est défini après les en-têtes standard, et le banc fournit des doublures des
// fonctions que Windows et son environnement C fournissent. Les liaisons, elles, sont celles d'ici
// (link_transport.cpp, compilé à part) : le banc lance le faux client OpenSSH des essais (tests/faux_ssh.py).
//
// Ce que cela vérifie : que ces branches se compilent, qu'elles demandent OpenSSH 8.6 pour un mot de passe, que
// le mot de passe se lit dans l'environnement en UTF-16 et ressort en UTF-8, et que ssh reçoit le chemin de
// l'exécutable tel que Windows le donne. Ce que cela ne vérifie pas : Windows, ni son client OpenSSH.
//
//   banc_ssh_windows <scène> <dossier de travail>      scènes : ancien, recent, absent, ailleurs
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <complex>
#include <condition_variable>
#include <cstdarg>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <deque>
#include <exception>
#include <filesystem>
#include <initializer_list>
#include <iterator>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <stdexcept>
#include <string>
#include <system_error>
#include <thread>
#include <type_traits>
#include <typeinfo>
#include <utility>
#include <vector>
#include <sched.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

// Ce que déclarent <stdio.h> et <stdlib.h> sous Windows.
FILE* _wfopen(const wchar_t* path, const wchar_t* mode);
wchar_t* _wgetenv(const wchar_t* name);
int _wputenv(const wchar_t* assignment);

#include "macros_hostiles.h"
#define _WIN32 1
#define __declspec(x)
#define __stdcall
#include "fl_ssh.h"
#undef _WIN32

using namespace flrt;

// L'environnement et les fichiers d'ici : en UTF-16 (ou UTF-32, ici) d'un côté, en UTF-8 de l'autre.
FILE* _wfopen(const wchar_t* path, const wchar_t* mode) { return std::fopen(narrowed(path).c_str(), narrowed(mode).c_str()); }

wchar_t* _wgetenv(const wchar_t* name)
{
    static std::wstring held[8];
    static int next = 0;
    const char* value = std::getenv(narrowed(name).c_str());
    if (!value) return nullptr;
    std::wstring& slot = held[next++ % 8];
    slot = widened(std::string(value));
    return &slot[0];
}

int _wputenv(const wchar_t* assignment)
{
    const std::string a = narrowed(assignment);
    const std::size_t eq = a.find('=');
    if (eq == std::string::npos || eq == 0) return -1;
    return eq + 1 == a.size() ? unsetenv(a.substr(0, eq).c_str()) : setenv(a.substr(0, eq).c_str(), a.substr(eq + 1).c_str(), 1);
}

// Le chemin de l'exécutable : le vrai, rendu comme Windows le rend (tronqué, et la taille du tampon, s'il est trop court).
static int g_asked = 0;
extern "C" unsigned long GetModuleFileNameW(HINSTANCE__*, wchar_t* buffer, unsigned long size)
{
    ++g_asked;
    char real[4096];
    const ssize_t n = readlink("/proc/self/exe", real, sizeof real - 1);
    const std::wstring module = widened(std::string(real, n > 0 ? static_cast<std::size_t>(n) : 0));
    const std::size_t kept = (std::min)(module.size(), static_cast<std::size_t>(size - 1));
    std::copy(module.begin(), module.begin() + static_cast<std::ptrdiff_t>(kept), buffer);
    buffer[kept] = 0;
    return module.size() < size ? static_cast<unsigned long>(module.size()) : size;
}
extern "C" int SetConsoleOutputCP(unsigned) { return 1; }
extern "C" int SetConsoleCP(unsigned) { return 1; }
extern "C" void Sleep(unsigned long) {}

static int g_checks = 0;
#define VERIFIE(c)                                                 \
    do {                                                           \
        ++g_checks;                                                \
        if (!(c)) {                                                \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);    \
            return 1;                                              \
        }                                                          \
    } while (0)

static const char* const ICI = "banc";

template <typename F>
static std::string echoue(F f, int32_t* code = nullptr)
{
    if (code) *code = 0;
    try {
        f();
    } catch (const Error& e) {
        if (code) *code = e.code;
        return e.message;
    }
    return "(rien)";
}

static bool dit(const std::string& text, const std::string& what) { return text.find(what) != std::string::npos; }

static std::string lance(const Ssh& ssh, const std::string& command)
{
    std::string errors;
    int32_t code = 0;
    return ssh_run(ssh, command, "", false, 30000, errors, code, ICI);
}

int main(int argc, char** argv)
{
    if (const int asked = ssh_askpass(argc, argv); asked >= 0) return asked;
    if (argc != 3) return 2;
    const std::string scene = argv[1], dir = argv[2];
    const std::string secret = "fr\xc3\xa2mboise \xe2\x9c\x93";   // « frâmboise ✓ » : hors de la page de codes d'un Windows français
    const Ssh par_mot_de_passe = ssh_connection("hote.test", "pi", secret, "", 22, "accept-new", 10000, ICI);
    const Ssh par_cle = ssh_connection("hote.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI);
    int32_t code = 0;
    try {
        if (scene == "ancien") {
            // Sous Windows, le mot de passe demande OpenSSH 8.6 : la 8.1 des premiers Windows 10 ne sait pas le demander à un programme.
            std::string version;
            VERIFIE(ssh_available(version) && version == "OpenSSH_for_Windows_8.1p1, LibreSSL 3.0.2");
            const std::string message = echoue([&] { lance(par_mot_de_passe, "echo non"); }, &code);
            VERIFIE(code == kLinkError && dit(message, "un mot de passe demande OpenSSH 8.6 ou plus récent, et cette machine a « OpenSSH_for_Windows_8.1p1, LibreSSL 3.0.2 »"));
            VERIFIE(lance(par_cle, "echo oui") == "oui");
            VERIFIE(g_asked == 0);   // sans mot de passe à rendre, le chemin de l'exécutable n'est pas demandé
        } else if (scene == "recent") {
            // ssh relance ce programme par le chemin que Windows donne, et y lit le mot de passe tel qu'il a été saisi.
            VERIFIE(lance(par_mot_de_passe, "echo entré") == "entré");
            VERIFIE(g_asked == 1);
            const Link l = ssh_open(par_mot_de_passe, "cat", false, ICI);
            std::string line;
            bool closed = false;
            VERIFIE(!link_query(l, "tenue", "lf", 5000, line, closed, ICI) && line == "tenue");
            link_close(l);
        } else if (scene == "absent") {
            std::string version = "(intact)";
            VERIFIE(!ssh_available(version) && version.empty());
            const std::string message = echoue([&] { lance(par_cle, "ls"); }, &code);
            VERIFIE(code == kLinkError && dit(message, "« ssh » est introuvable sur cette machine ; installez le « Client OpenSSH » de Windows (Paramètres, Système, "
                                                       "Fonctionnalités facultatives)"));
        } else if (scene == "ailleurs") {
            // Ni ssh ni scp dans PATH, mais le « Client OpenSSH » est installé : ils sont pris dans son dossier.
            std::string version;
            VERIFIE(ssh_available(version) && version.rfind("OpenSSH_for_Windows_9.5p1", 0) == 0);
            VERIFIE(lance(par_cle, "echo trouvé") == "trouvé");
            ssh_upload(par_cle, dir + "/cle", "cle-envoyee", false, -1, ICI);
            VERIFIE(std::filesystem::exists(std::string(std::getenv("FAUX_SSH_HOME")) + "/cle-envoyee"));
        } else {
            return 2;
        }
    } catch (const Error& e) {
        std::printf("erreur inattendue (%d) : %s\n", e.code, e.message.c_str());
        return 1;
    }
    std::printf("ok (%d vérifications)\n", g_checks);
    return 0;
}
