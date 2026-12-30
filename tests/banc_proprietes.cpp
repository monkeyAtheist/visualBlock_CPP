// banc_proprietes.cpp — banc des propriétés des éléments de l'IHM (format 47 des VI) et de leurs méthodes (format 52), d'un
// élément visé par l'ID qui arrive sur un fil aussi (format 54) : un petit programme écrit à la main, fait comme le code
// généré d'un VI dont le diagramme lit et écrit des propriétés (flrt::property, fl_panel.h ; flrt::aimed_…, fl_elements.h),
// et fait faire quelque chose aux éléments (flrt::method_…). Il ouvre sa fenêtre comme un programme construit avec une IHM (flrt::panel_window) — ou, avec --filaire-face=<dossier>, se laisse
// régler par l'éditeur comme un VI exécuté depuis sa face-avant —, et exécute les ordres que la page lui donne par sa
// commande « ordre ». Les essais jouent la page (tests/test_proprietes_transport.py, tests/test_methodes_transport.py).
//
// Ses commandes : « ordre » (v1, texte), « consigne » (v3, flottant : 2,5 au départ), « stop » (v4, booléen). Son indicateur :
// « faits » (v5, entier), le nombre d'ordres exécutés. Un ordre est une ligne ; chacun est pris par une structure
// d'événements, dans l'ordre et sans perte :
//   d <id> <nombre>            écrit un flottant ; « nan » : pas un nombre
//   n <id> <nombre>            écrit un nombre, comme le code généré (flrt::property_number) ; « inf », « -inf » : l'infini
//   a <id> <nombre> <plancher> écrit un flottant qui doit dépasser le plancher (flrt::property_above)
//   i <id> <entier> <bas> <haut>  écrit un entier, borné (flrt::property_int)
//   s <id> <texte…>            écrit un texte (le reste de la ligne ; rien : le texte vide)
//   c <id> <texte…>            écrit un choix parmi « », « h » et « v » (flrt::property_choice)
//   k <id> <texte…>            écrit une couleur ; ses noms : green, red, amber, blue (flrt::property_color)
//   b <id> 0|1                 écrit un booléen
//   D <id> [fiche]  I <id> [fiche]  S <id> [fiche…]  B <id> [0|1]
//                              lit, et écrit « lu <id> <valeur> » sur la sortie ; « fiche » : le réglage de la fiche que
//                              ce nœud-là donne (sans lui : 10, 200, « fiche », faux)
//   rafale <id> <n>            écrit n fois de suite un flottant, de 1 à n
//   fils <id> <n>              quatre tâches écrivent chacune n fois un flottant dans la même propriété, puis une lecture
//   ecrite <id>                écrit « ecrite <id> oui|non » : le diagramme l'a-t-il écrite ? (un flottant)
//   clavier <id>               donne le clavier à un élément (flrt::method_focus)
//   ligne <id> <rang>          en montre une ligne (flrt::method_scroll)
//   efface <id> <v…>           efface un graphe, et les écritures que ces variables ont gardées (flrt::method_clear)
//   remet <v…>                 rend à ces variables leur valeur initiale (flrt::method_reset)
//   devant                     met la fenêtre au premier plan (flrt::method_front)
//   ferme                      ferme la fenêtre (flrt::method_close)
//   mele <id> <n>              quatre tâches donnent chacune n fois un ordre au même élément
//   tard <id> <ms>             laisse passer ce temps sans rien écrire, puis donne le clavier à un élément
// D'un élément visé par l'ID reçu (le premier mot ; « - » : un texte vide), parmi ceux de la table du banc (elements) :
//   vise <ID>                  écrit « vise <ID> <cible>, <ce qu'on en dit> », ou « erreur <code> : <message> »
//   vd <ID> <réglage> <nombre>  vi <ID> <réglage> <entier>  vs <ID> <réglage> <texte…>  vb <ID> <réglage> 0|1
//                              écrit un réglage (flrt::aimed_set)
//   vD, vI, vS, vB <ID> <réglage>  le lit, et écrit « lu <ID>.<réglage> <valeur> » (flrt::aimed_get) ; un réglage que
//                              l'élément n'a pas : « nan », −1, un texte vide, faux
//   vclavier <ID>, vligne <ID> <rang>, vefface <ID>, vremet <ID>  ce que font les ordres du même nom (flrt::aimed_focus…)
// Les réglages de la fiche : un flottant vaut 10, un entier 200, un texte « fiche », un booléen faux.
// Il écrit « banc : départ » quand son diagramme commence, « fait <ordre> » après chaque ordre, et « banc : fin » quand
// « stop » devient vraie ou que la fenêtre se ferme. Options :
//   --ordres=<o1;o2;…>  des ordres exécutés avant la boucle, sans attendre la page
//   --sans-fenetre      n'ouvre aucune fenêtre : exécute --ordres et finit
//   --sourd             n'a pas de structure d'événements : exécute --ordres, puis tourne sans rien attendre ni finir
//   --stop=v4           la commande d'arrêt : la fermeture de la fenêtre la met à vrai
#define FLRT_MAIN
#define FLRT_TASKS
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_elements.h"
#include "fl_events.h"

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace {

const unsigned char kIndex[] = "<!DOCTYPE html>\n<html lang=\"fr\"><title>Banc</title><p>La page du banc.</p></html>\n";

const fl::panel::Asset kAssets[] = {
    {"index.html", "text/html; charset=utf-8", kIndex, sizeof kIndex - 1},
};

void say(const std::string& line)
{
    std::puts(line.c_str());
    std::fflush(stdout);
}

bool has(int argc, char** argv, const char* option)
{
    for (int k = 1; k < argc; ++k)
        if (std::strcmp(argv[k], option) == 0) return true;
    return false;
}

std::string textOf(int argc, char** argv, const char* option)
{
    const std::size_t n = std::strlen(option);
    for (int k = 1; k < argc; ++k)
        if (std::strncmp(argv[k], option, n) == 0) return argv[k] + n;
    return std::string();
}

// Un flottant comme le banc l'écrit : « nan » pour ce qui n'est pas un nombre, sinon au plus court.
std::string shown(double v)
{
    if (std::isnan(v)) return "nan";
    char buffer[64];
    std::snprintf(buffer, sizeof buffer, "%.10g", v);
    return buffer;
}

double numberOf(const std::string& text)
{
    if (text == "nan") return std::numeric_limits<double>::quiet_NaN();
    return std::strtod(text.c_str(), nullptr);
}

// Ce qu'un ID peut viser, comme l'écrit le code généré (fl_elements.cpp) : trois éléments, une commande par son nom, et un
// élément du projet que l'IHM de ce programme ne montre pas. Le second « Cadran » n'est jamais lu : le premier garde son ID.
const flrt::Elements elements({
    {"Cadran", "#Cadran", "de l'élément « Cadran »",
     {{"max", 10.0, nullptr}, {"digits", 2.0, nullptr}, {"unit", 0.0, "V"}, {"hideLabel", 1.0, nullptr}}, {"focus"}, {}, {}},
    {"Courbe", "#Courbe", "de l'élément « Courbe »", {{"min", std::numeric_limits<double>::quiet_NaN(), nullptr}, {"digits", -1.0, nullptr}}, {"clear", "scroll"}, {"v2", "v5"}, {}},
    {"Vide", "#Vide", "du décor « Vide »", {}, {"reset"}, {}, {}},
    {"consigne", "v3", "de « consigne »", {{"max", 5.0, nullptr}}, {"reset", "focus"}, {}, {"v3"}},
    {"Cadran", "v9", "de « Cadran »", {}, {}, {}, {}},
    {"Ailleurs", "", "", {}, {}, {}, {}}
});

// Un ordre à un élément visé par l'ID reçu, comme le code généré d'un nœud dont l'élément arrive sur un fil. Rend faux si ce
// n'en est pas un.
bool obeyAimed(const std::string& verb, const std::string& id, const std::string& key, const std::string& value)
{
    const std::string name = id == "-" ? std::string() : id;
    const char* const where = "banc des propriétés";
    const std::string read = "lu " + id + "." + key + " ";
    if (verb == "vise") {
        try {
            const flrt::Aimed& target = flrt::aimed(name, where);
            say("vise " + id + " " + (target.slot.empty() ? std::string("rien") : target.slot + ", " + target.of));
        } catch (const flrt::Error& e) {
            say("erreur " + std::to_string(e.code) + " : " + e.what());
        }
    } else if (verb == "vd") {
        flrt::aimed_set<double>(flrt::aimed(name, where), key.c_str(), "Nombre", flrt::property_number(numberOf(value)));
    } else if (verb == "vi") {
        flrt::aimed_set<int32_t>(flrt::aimed(name, where), key.c_str(), "Entier", flrt::property_int(std::atoi(value.c_str()), 0, 12));
    } else if (verb == "vs") {
        flrt::aimed_set<std::string>(flrt::aimed(name, where), key.c_str(), "Texte", value);
    } else if (verb == "vb") {
        flrt::aimed_set<bool>(flrt::aimed(name, where), key.c_str(), "Booléen", value == "1");
    } else if (verb == "vD") {
        say(read + shown(flrt::aimed_get<double>(flrt::aimed(name, where), key.c_str(), "Nombre", std::numeric_limits<double>::quiet_NaN())));
    } else if (verb == "vI") {
        say(read + std::to_string(flrt::aimed_get<int32_t>(flrt::aimed(name, where), key.c_str(), "Entier", -1)));
    } else if (verb == "vS") {
        say(read + "« " + flrt::aimed_get<std::string>(flrt::aimed(name, where), key.c_str(), "Texte", std::string()) + " »");
    } else if (verb == "vB") {
        say(read + (flrt::aimed_get<bool>(flrt::aimed(name, where), key.c_str(), "Booléen", false) ? "vrai" : "faux"));
    } else if (verb == "vclavier") {
        flrt::aimed_focus(flrt::aimed(name, where));
    } else if (verb == "vligne") {
        flrt::aimed_scroll(flrt::aimed(name, where), std::atoi(key.c_str()));
    } else if (verb == "vefface") {
        flrt::aimed_clear(flrt::aimed(name, where));
    } else if (verb == "vremet") {
        flrt::aimed_reset(flrt::aimed(name, where));
    } else {
        return false;
    }
    return true;
}

// La file des ordres : chaque réglage de « ordre » par la page, dans l'ordre, sans en perdre. Elle existe avant la fenêtre
// (main), sauf avec --sourd.
flrt::EventPort& orders()
{
    static flrt::EventPort port({{0, flrt::kEventValue, "v1", false}, {1, flrt::kEventValue, "v4", false}, {1, flrt::kEventClosed, "", false}});
    return port;
}

// Un ordre, comme le code généré d'un nœud « Propriétés » : chaque lecture et chaque écriture retrouve la propriété par
// son identifiant, et lui donne le réglage de la fiche.
void obey(const std::string& order)
{
    std::istringstream in(order);
    std::string verb, id;
    in >> verb >> id;
    std::string rest;
    std::getline(in, rest);
    if (!rest.empty() && rest[0] == ' ') rest.erase(0, 1);
    std::istringstream args(rest);
    const std::string name = "propriété « " + id + " »";
    if (!verb.empty() && verb[0] == 'v') {
        std::string key, value;
        args >> key;
        std::getline(args, value);
        if (!value.empty() && value[0] == ' ') value.erase(0, 1);
        if (obeyAimed(verb, id, key, value)) {
            say("fait " + order);
            return;
        }
    }
    if (verb == "d") {
        std::string value;
        args >> value;
        flrt::property<double>(id.c_str(), name.c_str(), 10.0).set(numberOf(value));
    } else if (verb == "n") {
        std::string value;
        args >> value;
        flrt::property<double>(id.c_str(), name.c_str(), 10.0).set(flrt::property_number(numberOf(value)));
    } else if (verb == "c") {
        flrt::property<std::string>(id.c_str(), name.c_str(), std::string("fiche")).set(flrt::property_choice(rest, {"", "h", "v"}));
    } else if (verb == "k") {
        flrt::property<std::string>(id.c_str(), name.c_str(), std::string("fiche")).set(flrt::property_color(rest, {"green", "red", "amber", "blue"}));
    } else if (verb == "a") {
        std::string value;
        double floor = 0;
        args >> value >> floor;
        flrt::property<double>(id.c_str(), name.c_str(), 10.0).set(flrt::property_above(numberOf(value), floor));
    } else if (verb == "i") {
        int value = 0, lowest = 0, highest = 0;
        args >> value >> lowest >> highest;
        flrt::property<int32_t>(id.c_str(), name.c_str(), 200).set(flrt::property_int(value, lowest, highest));
    } else if (verb == "s") {
        flrt::property<std::string>(id.c_str(), name.c_str(), std::string("fiche")).set(rest);
    } else if (verb == "b") {
        flrt::property<bool>(id.c_str(), name.c_str(), false).set(rest == "1");
    } else if (verb == "D") {
        say("lu " + id + " " + shown(flrt::property<double>(id.c_str(), name.c_str(), rest.empty() ? 10.0 : numberOf(rest)).get()));
    } else if (verb == "I") {
        say("lu " + id + " " + std::to_string(flrt::property<int32_t>(id.c_str(), name.c_str(), rest.empty() ? 200 : std::atoi(rest.c_str())).get()));
    } else if (verb == "S") {
        say("lu " + id + " " + flrt::property<std::string>(id.c_str(), name.c_str(), rest.empty() ? std::string("fiche") : rest).get());
    } else if (verb == "B") {
        say("lu " + id + " " + (flrt::property<bool>(id.c_str(), name.c_str(), rest == "1").get() ? "vrai" : "faux"));
    } else if (verb == "rafale") {
        int count = 0;
        args >> count;
        for (int k = 1; k <= count; ++k) flrt::property<double>(id.c_str(), name.c_str(), 10.0).set(k);
    } else if (verb == "fils") {
        int count = 0;
        args >> count;
        std::vector<std::thread> tasks;
        for (int t = 0; t < 4; ++t) {
            tasks.emplace_back([&, t] {
                for (int k = 1; k <= count; ++k) {
                    flrt::property<double>(id.c_str(), name.c_str(), 10.0).set(1000.0 * t + k);
                    (void)flrt::property<double>(id.c_str(), name.c_str(), 10.0).get();
                }
            });
        }
        for (std::thread& t : tasks) t.join();
        say("lu " + id + " " + shown(flrt::property<double>(id.c_str(), name.c_str(), 10.0).get()));
    } else if (verb == "ecrite") {
        say("ecrite " + id + " " + (flrt::property<double>(id.c_str(), name.c_str(), 10.0).written() ? "oui" : "non"));
    } else if (verb == "clavier") {
        flrt::method_focus(id.c_str());
    } else if (verb == "ligne") {
        flrt::method_scroll(id.c_str(), std::atoi(rest.c_str()));
    } else if (verb == "efface" || verb == "remet") {
        std::vector<std::string> variables;
        if (verb == "remet") variables.push_back(id);
        for (std::string v; args >> v;) variables.push_back(v);
        if (verb == "efface") flrt::method_clear(id.c_str(), variables);
        else flrt::method_reset(variables);
    } else if (verb == "tard") {
        std::this_thread::sleep_for(std::chrono::milliseconds(std::atoi(rest.c_str())));
        flrt::method_focus(id.c_str());
    } else if (verb == "devant") {
        flrt::method_front();
    } else if (verb == "ferme") {
        flrt::method_close();
    } else if (verb == "mele") {
        int count = 0;
        args >> count;
        std::vector<std::thread> tasks;
        for (int t = 0; t < 4; ++t) {
            tasks.emplace_back([&, t] {
                for (int k = 0; k < count; ++k) {
                    if (t % 2 == 0) flrt::method_scroll(id.c_str(), t * count + k);
                    else flrt::method_focus(id.c_str());
                }
            });
        }
        for (std::thread& t : tasks) t.join();
    } else {
        say("ordre inconnu : " + order);
        return;
    }
    say("fait " + order);
}

}  // namespace

int main(int argc, char** argv)
{
    const bool windowless = has(argc, argv, "--sans-fenetre");
    const bool deaf = has(argc, argv, "--sourd");
    const std::string first = textOf(argc, argv, "--ordres=");

    if (!deaf) (void)orders();
    flrt::init_console();
    const bool lab = flrt::panel_open(argc, argv);   // --filaire-face=<dossier> : un VI exécuté depuis sa face-avant
    flrt::Control<std::string> ordre("v1", "ordre", "");
    flrt::Control<double> consigne("v3", "consigne", 2.5);
    flrt::Control<bool> stop("v4", "stop", false);
    flrt::Indicator<int32_t> faits("v5", "faits", 0);

    if (lab) {
        flrt::panel_start();
    } else if (!windowless) {
        fl::panel::Ihm ihm;
        ihm.app = "Banc des propriétés";
        ihm.width = 320;
        ihm.height = 200;
        ihm.stop = textOf(argc, argv, "--stop=");
        ihm.assets = kAssets;
        ihm.assetCount = sizeof kAssets / sizeof kAssets[0];
        if (!flrt::panel_window(ihm)) {
            say("banc : pas de fenêtre");
            return 3;
        }
    }
    say("banc : départ");

    int code = 0;
    std::string error;
    try {
        int done = 0;
        std::istringstream list(first);
        for (std::string order; std::getline(list, order, ';');) {
            if (order.empty()) continue;
            obey(order);
            faits = ++done;
        }
        while (deaf) std::this_thread::sleep_for(std::chrono::milliseconds(20));
        bool running = !windowless;
        while (running) {
            const flrt::EventTaken taken(orders(), -1, 2, "banc des propriétés");
            if (taken.frame() == 0) {
                obey(flrt::event_value<std::string>(taken.value()));
                faits = ++done;
            } else {
                running = false;
            }
        }
    } catch (const flrt::Error& e) {
        code = e.code;
        error = e.what();
    }
    say("banc : fin");
    if (lab) {
        flrt::panel_finish(code);
        return code;
    }
    if (windowless) return code;
    return flrt::panel_close(code, error);
}
