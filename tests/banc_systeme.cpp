// banc_systeme.cpp — la famille Système (0.48) hors de Windows : fl_system.h et system_transport.cpp contre le
// système lui-même. Ce PC (son nom, le compte, le système, la mémoire, le processeur, la batterie, le temps depuis le
// démarrage, les disques) s'écrit en « clé=valeur », que tests/test_systeme_transport.py compare à ce qu'en disent
// Python, /proc et /etc/os-release ; l'écran, le clavier, la souris, les fenêtres et la simulation, réservés à Windows,
// lèvent l'erreur −13, que le banc écrit aussi.
//
//   g++ -std=c++17 -I resources tests/banc_systeme.cpp resources/system_transport.cpp -o banc && ./banc
#include <cstdio>
#include <string>
#include <vector>

#include "fl_system.h"

static const char* const kIci = "banc";

static void put(const std::string& key, const std::string& value) { std::printf("%s=%s\n", key.c_str(), value.c_str()); }
static void put(const std::string& key, double value) { std::printf("%s=%.17g\n", key.c_str(), value); }

template <typename F>
static void erreur(const std::string& key, F f)
{
    try {
        f();
        put(key, std::string("(rien)"));
    } catch (const flrt::Error& e) {
        put(key, std::to_string(e.code) + " " + e.message + " [" + e.origin + "]");
    }
}

int main(int argc, char** argv)
{
    std::string name, user, os;
    bool windows = true;
    flrt::system_pc(name, user, os, windows, kIci);
    put("nom", name);
    put("utilisateur", user);
    put("systeme", os);
    put("windows", windows ? "vrai" : "faux");

    double total = 0, available = 0, used = 0;
    flrt::system_memory(total, available, used, kIci);
    put("memoire", total);
    put("disponible", available);
    put("utilisee", used);

    std::string cpu, architecture;
    int32_t cores = 0;
    flrt::system_cpu(cpu, cores, architecture, kIci);
    put("processeur", cpu);
    put("coeurs", static_cast<double>(cores));
    put("architecture", architecture);

    bool present = true, plugged = false;
    int32_t level = 0;
    flrt::system_battery(present, level, plugged, kIci);
    put("batterie", present ? "vrai" : "faux");
    put("niveau", static_cast<double>(level));
    put("secteur", plugged ? "vrai" : "faux");

    put("demarrage", flrt::system_uptime(kIci));

    const std::string disk = argc > 1 ? argv[1] : "/";
    flrt::system_disk(disk, total, available, kIci);
    put("disque", total);
    put("libre", available);
    flrt::system_disk("", total, available, kIci);
    put("disque_courant", total);
    erreur("disque_absent", [&] { flrt::system_disk("/n'existe/pas", total, available, kIci); });

    // Réservé à Windows : l'erreur −13.
    int32_t a = 0, b = 0, c = 0, d = 0;
    bool x = false, y = false, z = false;
    erreur("ecran", [&] { flrt::system_screen(a, b, c, d, kIci); });
    erreur("souris", [&] { flrt::system_mouse(a, b, x, y, z, kIci); });
    erreur("touche", [&] { flrt::system_key_down("Échap", kIci); });
    erreur("touches", [&] { flrt::system_keys_down(kIci); });
    erreur("attendre_touche", [&] { flrt::system_key_wait(100, x, kIci); });
    erreur("touche_inconnue", [&] { flrt::system_key_down("Bidule", kIci); });   // le nom se lit d'abord
    erreur("touche_caractere", [&] { flrt::system_key_down(",", kIci); });
    erreur("touche_vide", [&] { flrt::system_key_down(" ", kIci); });
    std::vector<std::string> titles, programs;
    erreur("fenetres", [&] { flrt::system_windows(false, titles, programs, kIci); });
    flrt::Window w;
    erreur("trouver", [&] { flrt::system_window_find("Bloc-notes", 0, "title", "contains", false, w, kIci); });
    erreur("attendre_fenetre", [&] { flrt::system_window_wait("Bloc-notes", 100, "title", "contains", false, x, kIci); });
    erreur("premier_plan", [&] { flrt::system_window_active(kIci); });
    std::string s1, s2, s3;
    erreur("titre_sans_fenetre", [&] { flrt::system_window_title(w, s1, s2, s3, kIci); });
    erreur("fermer_sans_fenetre", [&] { flrt::system_window_close(w, 100, kIci); });
    bool e1 = true, e2 = true, e3 = true, e4 = true, e5 = true;
    erreur("etat_sans_fenetre", [&] { flrt::system_window_state(w, e1, e2, e3, e4, e5, kIci); });
    put("etat", std::string(e1 || e2 || e3 || e4 || e5 ? "vrai" : "faux"));
    put("aucune", flrt::to_string(w));
    erreur("taper", [&] { flrt::system_type("Bonjour", 0, kIci); });
    erreur("appuyer", [&] { flrt::system_press("Ctrl+S", "Appuyer", kIci); });
    erreur("appuyer_inconnue", [&] { flrt::system_press("Ctrl+Bidule", "Appuyer", kIci); });
    erreur("raccourci_incomplet", [&] { flrt::system_press("Ctrl++S", "Appuyer", kIci); });
    erreur("deplacer_souris", [&] { flrt::system_mouse_move(10, 10, kIci); });
    erreur("cliquer", [&] { flrt::system_click("Double-clic", kIci); });
    erreur("molette", [&] { flrt::system_wheel(-1, kIci); });
    return 0;
}
