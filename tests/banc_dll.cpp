// banc_dll.cpp — les bibliothèques (DLL) des programmes générés (0.49) hors de Windows : fl_dll.h et dll_transport.cpp
// contre le chargeur du système (dlopen), sans Filaire autour. tests/test_dll_transport.py prépare le dossier : le banc
// dans bin/, une copie de la bibliothèque d'essai à côté de lui (libpres.so) et dans bin/sous/ (libsous.so), une autre
// ailleurs (chemin absolu, en argument), un fichier qui n'est pas une bibliothèque (libfaux.so), une bibliothèque dont
// une dépendance manque (libdep.so).
//
//   ./banc /chemin/absolu/libmesure.so [partie]      (parties : chargement, erreurs, chaines, taches)
//
// Le banc écrit « verifications=N » et « echecs=M » ; chaque échec, sur la sortie d'erreur.
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "fl_dll.h"

static int g_checks = 0;
static int g_failures = 0;

#define VERIFIE(cond, ...)                                                   \
    do {                                                                     \
        ++g_checks;                                                          \
        if (!(cond)) {                                                       \
            ++g_failures;                                                    \
            std::fprintf(stderr, "ÉCHEC ligne %d : %s — ", __LINE__, #cond); \
            std::fprintf(stderr, __VA_ARGS__);                               \
            std::fprintf(stderr, "\n");                                      \
        }                                                                    \
    } while (0)

using add_t = int (*)(int, int);
using cos_t = double (*)(double);

static std::string ends(const std::string& s, std::size_t n) { return s.size() <= n ? s : s.substr(s.size() - n); }

// Exécute f, qui doit lever une erreur : rend son message, et son code dans *code.
template <typename F>
static std::string erreur(F f, int* code = nullptr, std::string* origin = nullptr)
{
    try {
        f();
    } catch (const flrt::Error& e) {
        if (code) *code = e.code;
        if (origin) *origin = e.origin;
        return e.message;
    }
    if (code) *code = 0;
    return "(aucune erreur)";
}

static void chargement(const std::string& absolu)
{
    const std::string dir = fl::dll::exe_dir();
    VERIFIE(ends(dir, 4) == "/bin", "%s", dir.c_str());
    VERIFIE(std::string(fl::dll::system_name()) == "Linux", "%s", fl::dll::system_name());

    // Un nom seul, à côté du programme : trouvé là, chargé au premier appel.
    {
        flrt::dll::Library lib("pres", "libpres.so");
        VERIFIE(!lib.loaded(), "pas chargée avant le premier appel");
        flrt::dll::Function<add_t> add(lib, "add", 8, false);
        VERIFIE(add.get("ici")(40, 2) == 42, "add");
        VERIFIE(lib.loaded(), "chargée au premier appel");
        const std::string p = lib.load("", "ici");
        VERIFIE(p == dir + "/libpres.so", "%s", p.c_str());
        VERIFIE(lib.unload(), "déchargée");
        VERIFIE(!lib.loaded() && !lib.unload(), "déchargée deux fois : la seconde ne fait rien");
        VERIFIE(add.get("ici")(1, 2) == 3, "rechargée au premier appel suivant");
        VERIFIE(lib.loaded(), "rechargée");
        lib.unload();
    }
    // Un chemin absolu, tel quel.
    {
        flrt::dll::Library lib("abs", absolu.c_str());
        VERIFIE(lib.load("", "ici") == absolu, "%s", lib.load("", "ici").c_str());
        flrt::dll::Function<add_t> add(lib, "add", 8, false);
        VERIFIE(add.get("ici")(-5, 5) == 0, "add, chemin absolu");
        lib.unload();
    }
    // Un chemin relatif, depuis le dossier du programme (le dossier courant n'est pas celui-là).
    {
        flrt::dll::Library lib("rel", "sous/libsous.so");
        const std::string p = lib.load("", "ici");
        VERIFIE(p == dir + "/sous/libsous.so", "%s", p.c_str());
        lib.unload();
    }
    // Un nom seul que le système trouve : la bibliothèque mathématique, et le chemin où le chargeur l'a prise.
    {
        flrt::dll::Library lib("m", "libm.so.6");
        flrt::dll::Function<cos_t> c(lib, "cos", 8, false);
        VERIFIE(c.get("ici")(0.0) == 1.0, "cos(0)");
        const std::string p = lib.load("", "ici");
        VERIFIE(!p.empty() && p[0] == '/' && p.find("libm") != std::string::npos, "%s", p.c_str());
        lib.unload();
    }
    // « Charger » depuis un chemin choisi pendant l'exécution, quel que soit le fichier déclaré ; déjà chargée, elle le
    // reste (le chemin donné ne sert pas).
    {
        flrt::dll::Library lib("chemin", "libnexistepas.so");
        VERIFIE(lib.load(absolu, "ici") == absolu, "chargée depuis le chemin donné");
        VERIFIE(lib.load(dir + "/libpres.so", "ici") == absolu, "déjà chargée : le chemin donné ne sert pas");
        lib.unload();
    }
    // Deux bibliothèques du projet sur le même fichier : deux poignées, que le système compte.
    {
        flrt::dll::Library a("a", "libpres.so"), b("b", "libpres.so");
        flrt::dll::Function<add_t> fa(a, "add", 8, false), fb(b, "add", 8, false);
        VERIFIE(fa.get("ici")(1, 1) == 2 && fb.get("ici")(2, 2) == 4, "deux bibliothèques sur un fichier");
        a.unload();
        VERIFIE(fb.get("ici")(3, 3) == 6, "l'une déchargée, l'autre sert encore");
        b.unload();
    }
    // Adresses et octets de pile.
    {
        int x = 7;
        VERIFIE(flrt::dll::pointer<int*>(flrt::dll::address(&x)) == &x, "adresse aller-retour");
        VERIFIE(flrt::dll::address(static_cast<void*>(nullptr)) == 0, "adresse nulle");
        VERIFIE((flrt::dll::stack_bytes<int, double, char>() == 16), "octets de pile");
        VERIFIE(flrt::dll::stack_bytes<>() == 0, "aucun paramètre");
    }
}

static void erreurs(const std::string& absolu)
{
    int code = 0;
    std::string origin;
    {
        flrt::dll::Library lib("absente", "libabsente.so");
        const std::string m = erreur([&] { lib.load("", "VI « Main », bloc n3"); }, &code, &origin);
        VERIFIE(m == "la bibliothèque « absente » (libabsente.so) ne se charge pas : introuvable : ni à côté du programme, ni dans les dossiers des bibliothèques du système",
                "%s", m.c_str());
        VERIFIE(code == -14 && origin == "VI « Main », bloc n3", "%d %s", code, origin.c_str());
        VERIFIE(!lib.loaded(), "pas chargée");
    }
    {
        flrt::dll::Library lib("rel", "sous/libnon.so");
        const std::string m = erreur([&] { lib.load("", "ici"); }, &code);
        VERIFIE(m == "la bibliothèque « rel » (sous/libnon.so) ne se charge pas : introuvable : ni depuis le dossier du programme, ni depuis le dossier courant",
                "%s", m.c_str());
    }
    {
        flrt::dll::Library lib("abs", "/nulle/part/libx.so");
        const std::string m = erreur([&] { lib.load("", "ici"); }, &code);
        VERIFIE(m == "la bibliothèque « abs » (/nulle/part/libx.so) ne se charge pas : introuvable", "%s", m.c_str());
        flrt::dll::Library lib2("chemin", "libpres.so");
        const std::string m2 = erreur([&] { lib2.load("/nulle/part/liby.so", "ici"); }, &code);
        VERIFIE(m2 == "la bibliothèque « chemin » (/nulle/part/liby.so) ne se charge pas : introuvable", "%s", m2.c_str());
        VERIFIE(!lib2.loaded(), "le chemin donné ne se charge pas : son fichier déclaré n'est pas essayé à la place");
    }
    {
        flrt::dll::Library lib("vide", "");
        const std::string m = erreur([&] { lib.load("", "ici"); }, &code);
        VERIFIE(m == "la bibliothèque « vide » n'a pas de fichier pour Linux : donnez-le sur sa page" && code == -14, "%s", m.c_str());
        VERIFIE(lib.load(absolu, "ici") == absolu, "sans fichier, un chemin donné la charge");
        lib.unload();
    }
    {
        flrt::dll::Library lib("faux", "libfaux.so");
        const std::string m = erreur([&] { lib.load("", "ici"); }, &code);
        VERIFIE(m.find("la bibliothèque « faux » (libfaux.so) ne se charge pas : ce n'est pas une bibliothèque que ce système sait charger (") == 0 &&
                    m.find("libfaux.so: ") != std::string::npos,
                "%s", m.c_str());
    }
    {
        flrt::dll::Library lib("dep", "libdep.so");
        const std::string m = erreur([&] { lib.load("", "ici"); }, &code);
        VERIFIE(m == "la bibliothèque « dep » (libdep.so) ne se charge pas : elle est bien là, mais l'une des bibliothèques dont elle a besoin manque "
                     "(libmanque.so: cannot open shared object file: No such file or directory)",
                "%s", m.c_str());
    }
    {
        flrt::dll::Library lib("pres", "libpres.so");
        flrt::dll::Function<add_t> absente(lib, "absente", 8, true);
        const std::string m = erreur([&] { absente.get("ici"); }, &code);
        VERIFIE(m == "la fonction « absente » n'est pas dans la bibliothèque « pres » (" + fl::dll::exe_dir() + "/libpres.so) : la DLL n'exporte aucune fonction de ce nom" &&
                    code == -14,
                "%s", m.c_str());
        VERIFIE(lib.loaded(), "la bibliothèque reste chargée");
        // L'échec ne se garde pas : l'appel suivant cherche encore (et la trouve si la DLL a changé entre-temps).
        const std::string m2 = erreur([&] { absente.get("ici"); }, &code);
        VERIFIE(m2 == m, "%s", m2.c_str());

        // Les tailles de tampons.
        VERIFIE(flrt::dll::count(0, "n", "ici") == 0 && flrt::dll::count(1 << 28, "n", "ici") == (std::size_t(1) << 28), "tailles extrêmes");
        const std::string t = erreur([&] { flrt::dll::count(-1, "n", "ici"); }, &code);
        VERIFIE(t == "la taille « n » vaut -1 : un tampon de 0 à 268435456 éléments est attendu" && code == -14, "%s", t.c_str());
        const std::string t2 = erreur([&] { flrt::dll::count((1LL << 28) + 1, "cch", "ici"); }, &code);
        VERIFIE(t2 == "la taille « cch » vaut 268435457 : un tampon de 0 à 268435456 éléments est attendu", "%s", t2.c_str());
        const std::string t3 = erreur([&] { flrt::dll::count(1e30, "x", "ici"); }, &code);
        VERIFIE(code == -14, "%s", t3.c_str());

        // Un résultat qui dit l'échec, et le code du système.
        const std::string f1 = erreur([&] { flrt::dll::failed(lib, "f", -3, "ici"); }, &code, &origin);
        VERIFIE(f1 == "« f » (bibliothèque « pres ») a échoué : elle rend -3" && code == -3 && origin == "ici", "%s", f1.c_str());
        erreur([&] { flrt::dll::failed(lib, "f", 0, "ici"); }, &code);
        VERIFIE(code == -14, "un échec qui rend 0 : le code des bibliothèques (%d)", code);
        const std::string f2 = erreur([&] { flrt::dll::failed_system(lib, "g", ENOENT, "ici"); }, &code);
        VERIFIE(f2 == "« g » (bibliothèque « pres ») a échoué : No such file or directory (erreur 2)" && code == 2, "%s", f2.c_str());
        const std::string f3 = erreur([&] { flrt::dll::failed_system(lib, "g", 0, "ici"); }, &code);
        VERIFIE(f3 == "« g » (bibliothèque « pres ») a échoué" && code == -14, "%s", f3.c_str());
        errno = EACCES;
        VERIFIE(flrt::dll::last_error() == EACCES, "errno");
        VERIFIE(fl::dll::error_text(EACCES) == "Permission denied", "%s", fl::dll::error_text(EACCES).c_str());
        lib.unload();
    }
}

static void chaines()
{
    // UTF-8 et caractères larges (UTF-32 hors de Windows), aller-retour, hors du plan de base compris.
    const std::string s = "été ✓ \xF0\x9F\x98\x80";
    const std::wstring w = flrt::dll::widen(s);
    VERIFIE(w.size() == 7 && w[0] == 0xE9 && w[4] == 0x2713 && static_cast<unsigned long>(w[6]) == 0x1F600ul, "%zu", w.size());
    VERIFIE(flrt::dll::narrow(w.c_str()) == s, "retour");
    VERIFIE(flrt::dll::narrow(w.c_str(), 2) == "ét", "%s", flrt::dll::narrow(w.c_str(), 2).c_str());
    VERIFIE(flrt::dll::narrow(static_cast<const wchar_t*>(nullptr)) == "", "nul");
    // Ce qui n'est pas de l'UTF-8 valide : U+FFFD, un par octet fautif.
    const std::wstring bad = flrt::dll::widen("a\xFF" "b\xC0\xAF" "c\xE2\x9C" "d\xED\xA0\x80");
    VERIFIE(bad == L"a\uFFFDb\uFFFD\uFFFDc\uFFFD\uFFFDd\uFFFD\uFFFD\uFFFD", "invalide : %zu", bad.size());
    const wchar_t lone[] = {L'x', static_cast<wchar_t>(0xD800), static_cast<wchar_t>(0x110000), L'y', 0};
    VERIFIE(flrt::dll::narrow(lone) == "x\xEF\xBF\xBD\xEF\xBF\xBDy", "%s", flrt::dll::narrow(lone).c_str());
    // Hors de Windows, l'ANSI est l'UTF-8.
    VERIFIE(flrt::dll::encode("été", true) == "été" && flrt::dll::decode("été", true) == "été", "ANSI");

    // Les tableaux de caractères d'une struct : coupés entre deux caractères, terminés par un zéro, le reste à zéro.
    char buf[8];
    std::memset(buf, 'X', sizeof buf);
    flrt::dll::put_string("Bonjour été", buf, 5, false);
    VERIFIE(std::memcmp(buf, "Bonj\0XXX", 8) == 0, "coupé à 4");
    flrt::dll::put_string("été", buf, 2, false);
    VERIFIE(buf[0] == 0 && buf[1] == 0, "« é » ne se coupe pas en deux : rien");
    flrt::dll::put_string("été", buf, 4, false);
    VERIFIE(std::memcmp(buf, "\xC3\xA9t\0", 4) == 0, "« ét »");
    flrt::dll::put_string("ab", buf, 8, false);
    VERIFIE(std::memcmp(buf, "ab\0\0\0\0\0\0", 8) == 0, "le reste à zéro");
    flrt::dll::put_string("abc", buf, 0, false);
    VERIFIE(buf[0] == 'a', "taille 0 : rien d'écrit");
    VERIFIE(flrt::dll::get_string("abc\0def", 7, false) == "abc", "jusqu'au zéro");
    VERIFIE(flrt::dll::get_string("abcdefgh", 4, false) == "abcd", "sans zéro : la taille");
    VERIFIE(flrt::dll::decode(static_cast<const char*>(nullptr), false) == "", "nul");

    wchar_t wb[4];
    flrt::dll::put_wstring("été ✓", wb, 3);
    VERIFIE(wb[0] == 0xE9 && wb[1] == L't' && wb[2] == 0, "large, coupé");
    flrt::dll::put_wstring("\xF0\x9F\x98\x80", wb, 4);
    VERIFIE(static_cast<unsigned long>(wb[0]) == 0x1F600ul && wb[1] == 0 && wb[3] == 0, "hors du plan de base : un seul wchar_t de 32 bits");
    VERIFIE(flrt::dll::get_wstring(wb, 4) == "\xF0\x9F\x98\x80", "relu");
}

// Plusieurs tâches au premier appel, en même temps ; puis d'autres pendant qu'une tâche décharge et recharge.
static void taches()
{
    flrt::dll::Library lib("pres", "libpres.so");
    flrt::dll::Function<add_t> add(lib, "add", 8, false);
    std::atomic<int> ready{0};
    std::atomic<int> wrong{0};
    std::vector<std::thread> threads;
    for (int t = 0; t < 8; ++t)
        threads.emplace_back([&, t] {
            ready.fetch_add(1);
            while (ready.load() < 8) {
            }
            for (int i = 0; i < 2000; ++i)
                if (add.get("ici")(t, i) != t + i) wrong.fetch_add(1);
        });
    for (auto& th : threads) th.join();
    VERIFIE(wrong.load() == 0, "%d mauvais résultats", wrong.load());
    VERIFIE(lib.loaded(), "chargée une fois");

    // Charger, décharger et demander si elle est chargée, de plusieurs tâches à la fois (sans appeler pendant ce temps :
    // décharger une DLL qu'une autre tâche appelle est la faute de qui le fait, comme partout).
    threads.clear();
    std::atomic<int> errors{0};
    for (int t = 0; t < 4; ++t)
        threads.emplace_back([&, t] {
            for (int i = 0; i < 300; ++i) {
                try {
                    if ((i + t) % 3 == 0) lib.unload();
                    else if ((i + t) % 3 == 1) lib.load("", "ici");
                    else (void)lib.loaded();
                } catch (const flrt::Error&) {
                    errors.fetch_add(1);
                }
            }
        });
    for (auto& th : threads) th.join();
    VERIFIE(errors.load() == 0, "%d erreurs", errors.load());
    VERIFIE(add.get("ici")(20, 22) == 42, "après les chargements et déchargements");
    lib.unload();
}

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::fprintf(stderr, "usage : banc /chemin/absolu/libmesure.so [partie]\n");
        return 2;
    }
    const std::string absolu = argv[1];
    const std::string part = argc > 2 ? argv[2] : "";
    if (part.empty() || part == "chargement") chargement(absolu);
    if (part.empty() || part == "erreurs") erreurs(absolu);
    if (part.empty() || part == "chaines") chaines();
    if (part.empty() || part == "taches") taches();
    std::printf("verifications=%d\nechecs=%d\n", g_checks, g_failures);
    return g_failures ? 1 : 0;
}
