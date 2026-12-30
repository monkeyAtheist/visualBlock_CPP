// banc_evenements.cpp — banc des événements de l'IHM (après la 0.62) : un petit programme écrit à la main, fait comme le code
// généré d'un VI dont le diagramme est une boucle autour d'une structure d'événements. Il ouvre sa fenêtre comme un
// programme construit avec une IHM (flrt::panel_window) — ou, avec --filaire-face=<dossier>, se laisse régler par
// l'éditeur comme un VI exécuté depuis sa face-avant —, et écrit sur sa sortie chaque événement qu'il prend. Les essais
// jouent la page (tests/test_evenements_transport.py).
//
// Ses commandes : « marche » (v1, booléen), « consigne » (v2, nombre), « nom » (v3, texte), « stop » (v4, booléen), et la
// globale « mode » (g1, entier). Son indicateur : « vu » (v5, entier), le nombre d'événements pris. Ses cadres :
//   0  valeur changée : marche, stop
//   1  valeur changée : consigne
//   2  valeur changée : nom, mode
//   3  fenêtre fermée
//   4  délai écoulé
// Chaque événement pris donne une ligne « ev <cadre> <source> <valeur> <avant> <instant> » ; la valeur et celle d'avant
// sont relues dans le type de la commande, et l'instant est celui de « Compteur (ms) ». Il finit quand « stop » devient
// vraie, à « fenêtre fermée », ou après --tours=N événements. Options :
//   --delai=MS      le délai de la structure (sans elle : sans délai)
//   --dernier       le cadre de « consigne » ne garde que le dernier
//   --sourd         pas de cadre « fenêtre fermée »
//   --arret         la fermeture de la fenêtre met « stop » à vrai
//   --lent=MS       chaque cadre dure MS : le diagramme est occupé
//   --file=N        ce que la file garde au plus
//   --sans-fenetre  n'ouvre aucune fenêtre
//   --lire          le cadre 0 lit « marche », comme un diagramme qui y poserait sa variable
//   --ecrit         avant sa boucle, le diagramme écrit lui-même « consigne » : ce n'est pas un événement
//   --deux          une seconde structure attend aussi « marche », dans une tâche : chacune en reçoit un exemplaire ; avec
//                   --gestes, elle en attend aussi le clic
//   --tache=MS      la structure tourne dans une tâche, que le diagramme prie de s'arrêter après MS
//   --gestes        trois cadres de plus, pour ce qu'on fait d'un élément sans rien y régler : 5, un clic sur
//                   « marche » ou sur le texte « Texte1 » (#d1), et le double clic de celui-ci ; 6, une touche sur
//                   « marche », dans « nom » ou dans la fenêtre ; 7, le clavier qui vient à « Panneau1 » (#d2), ou qui
//                   s'en va. Une ligne chacun : « geste <cadre> <source> <ce qui est arrivé> <x>,<y> «<touche>» <ce que
//                   vaut la variable> <instant> »
//   --cases         deux cadres de plus, pour ce qu'on fait dans un tableur et dans un arbre : 8, une case de « consigne »
//                   changée ou choisie ; 9, une branche de « nom » ouverte ou refermée. Une ligne chacun : « case <cadre>
//                   <source> <ce qui est arrivé> <ligne>,<colonne> «<nom>» <ce que vaut la variable> <instant> »
// Il écrit « banc : départ » quand son diagramme commence, « banc : fin » quand il a fini, puis « perdus <n> ».
#define FLRT_MAIN
#define FLRT_TASKS
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_events.h"

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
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

int numberOf(int argc, char** argv, const char* option, int fallback)
{
    const std::size_t n = std::strlen(option);
    for (int k = 1; k < argc; ++k)
        if (std::strncmp(argv[k], option, n) == 0) return std::atoi(argv[k] + n);
    return fallback;
}

// La file de la structure, inscrite quand le programme commence — celle du code généré l'est avant main ; ici, les
// options disent ce qu'elle attend.
std::unique_ptr<flrt::EventPort> makePort(bool last, bool deaf, bool gestures, bool cells, std::size_t capacity)
{
    std::vector<flrt::EventWish> wishes = {
        {0, flrt::kEventValue, "v1", false}, {0, flrt::kEventValue, "v4", false}, {1, flrt::kEventValue, "v2", last},
        {2, flrt::kEventValue, "v3", false}, {2, flrt::kEventValue, "g1", false},
    };
    if (!deaf) wishes.push_back({3, flrt::kEventClosed, "", false});
    if (gestures) {
        wishes.push_back({5, flrt::kEventClick, "v1", false, "marche"});
        wishes.push_back({5, flrt::kEventClick, "#d1", false, "Texte1"});
        wishes.push_back({5, flrt::kEventDouble, "#d1", false, "Texte1"});
        wishes.push_back({6, flrt::kEventKey, "v1", false, "marche"});
        wishes.push_back({6, flrt::kEventKey, "v3", false, "nom"});
        wishes.push_back({6, flrt::kEventKey, "", false});
        wishes.push_back({7, flrt::kEventFocus, "#d2", false, "Panneau1"});
        wishes.push_back({7, flrt::kEventBlur, "#d2", false, "Panneau1"});
    }
    if (cells) {
        wishes.push_back({8, flrt::kEventCell, "v2", false, "consigne"});
        wishes.push_back({8, flrt::kEventPick, "v2", false, "consigne"});
        wishes.push_back({9, flrt::kEventOpen, "v3", false, "nom"});
        wishes.push_back({9, flrt::kEventFold, "v3", false, "nom"});
    }
    return std::make_unique<flrt::EventPort>(std::move(wishes), capacity);
}

}  // namespace

// La globale du projet que l'IHM montre : inscrite avant main, comme dans fl_globals.cpp.
namespace flg {
flrt::Control<int32_t> mode("g1", "mode", 0, flrt::PanelScope::Project);
}  // namespace flg

int main(int argc, char** argv)
{
    const int delay = numberOf(argc, argv, "--delai=", -1);
    const int turns = numberOf(argc, argv, "--tours=", -1);
    const int slow = numberOf(argc, argv, "--lent=", 0);
    const int capacity = numberOf(argc, argv, "--file=", static_cast<int>(fl::panel::kEventQueue));
    const int taskMs = numberOf(argc, argv, "--tache=", -1);
    const bool windowless = has(argc, argv, "--sans-fenetre");
    const bool reads = has(argc, argv, "--lire");
    const bool writes = has(argc, argv, "--ecrit");
    const bool twice = has(argc, argv, "--deux");
    const std::unique_ptr<flrt::EventPort> port = makePort(has(argc, argv, "--dernier"), has(argc, argv, "--sourd"), has(argc, argv, "--gestes"), has(argc, argv, "--cases"),
                                                                 static_cast<std::size_t>(capacity));
    std::unique_ptr<flrt::EventPort> second;
    if (twice) {
        std::vector<flrt::EventWish> wishes = {{0, flrt::kEventValue, "v1", false}};
        if (has(argc, argv, "--gestes")) wishes.push_back({1, flrt::kEventClick, "v1", false, "marche"});
        second = std::make_unique<flrt::EventPort>(std::move(wishes));
    }

    flrt::init_console();
    const bool lab = flrt::panel_open(argc, argv);   // --filaire-face=<dossier> : un VI exécuté depuis sa face-avant
    flrt::Control<bool> marche("v1", "marche", false);
    flrt::Control<double> consigne("v2", "consigne", 1.5);
    flrt::Control<std::string> nom("v3", "nom", "");
    flrt::Control<bool> stop("v4", "stop", false);
    flrt::Indicator<int32_t> vu("v5", "vu", 0);

    if (lab) {
        flrt::panel_start();
    } else if (!windowless) {
        fl::panel::Ihm ihm;
        ihm.app = "Banc des événements";
        ihm.width = 320;
        ihm.height = 200;
        if (has(argc, argv, "--arret")) ihm.stop = "v4";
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
        if (writes) consigne = 7.25;
        std::atomic<bool> over{false};
        std::thread other;
        if (twice) {
            // La seconde structure : sa file a son exemplaire de chaque événement de « marche ».
            other = std::thread([&] {
                while (!over) {
                    const flrt::EventTaken e(*second, 20, 2, "banc, seconde structure");
                    if (e.frame() == 0) say("ev2 " + e.source() + " " + (flrt::event_value<bool>(e.value()) ? "vrai" : "faux"));
                    if (e.frame() == 1) say("geste2 " + e.source() + " " + e.what() + " " + e.shown());
                }
            });
        }
        int seen = 0;
        bool running = true;
        const auto structure = [&](int32_t timeout) {
            const flrt::EventTaken e(*port, timeout, delay >= 0 || taskMs >= 0 ? 4 : -1, "banc, structure d'événements");
            const std::string head = "ev " + std::to_string(e.frame()) + " " + (e.source().empty() ? std::string("-") : e.source()) + " ";
            const std::string tail = " " + std::to_string(e.time());
            switch (e.frame()) {
            case 0: {   // valeur changée : marche, stop
                const bool value = flrt::event_value<bool>(e.value());
                const bool before = flrt::event_value<bool>(e.before());
                std::string line = head + (value ? "vrai" : "faux") + " " + (before ? "vrai" : "faux") + tail;
                if (reads && e.source() == "marche") line += std::string(" lu:") + (marche ? "vrai" : "faux");
                say(line);
                if (e.source() == "stop" && value) running = false;
                break;
            }
            case 1: {   // valeur changée : consigne
                say(head + flrt::to_string(flrt::event_value<double>(e.value())) + " " + flrt::to_string(flrt::event_value<double>(e.before())) + tail);
                break;
            }
            case 2: {   // valeur changée : nom, mode
                if (e.source() == "nom") say(head + "«" + flrt::event_value<std::string>(e.value()) + "» «" + flrt::event_value<std::string>(e.before()) + "»" + tail);
                else say(head + std::to_string(flrt::event_value<int32_t>(e.value())) + " " + std::to_string(flrt::event_value<int32_t>(e.before())) + tail);
                break;
            }
            case 3:   // fenêtre fermée
                say(head + "fermée" + tail);
                running = false;
                break;
            case 4:   // délai écoulé
                say(head + "délai" + tail);
                break;
            case 5:   // clic, double clic
            case 6:   // touche
            case 7:   // focus reçu, focus perdu
                say("geste " + std::to_string(e.frame()) + " " + (e.source().empty() ? std::string("-") : e.source()) + " " + e.what() + " " + std::to_string(e.x()) + "," + std::to_string(e.y()) + " «" +
                    e.key() + "» " + (e.shown().empty() ? std::string("-") : e.shown()) + tail);
                break;
            case 8:   // case changée, case choisie
            case 9:   // branche ouverte, branche refermée
                say("case " + std::to_string(e.frame()) + " " + e.source() + " " + e.what() + " " + std::to_string(e.row()) + "," + std::to_string(e.col()) + " «" + e.name() + "» " + e.shown() + tail);
                break;
            default:   // la tâche est priée de s'arrêter, et la structure n'a pas de cadre « délai écoulé »
                say("ev aucune");
                break;
            }
            if (e.frame() >= 0 && e.frame() != 4) vu = ++seen;
            if (slow > 0) std::this_thread::sleep_for(std::chrono::milliseconds(slow));
            if (turns >= 0 && seen >= turns) running = false;
        };
        if (taskMs >= 0) {
            // La structure dans une tâche : son attente sans délai tourne court quand l'arrêt est demandé.
            const flrt::StopToken token = flrt::StopToken::make("banc");
            std::thread task([&] {
                flrt::current_stop() = token;
                structure(-1);
                say("banc : la tâche a fini");
            });
            std::this_thread::sleep_for(std::chrono::milliseconds(taskMs));
            token.request();
            task.join();
        } else {
            while (running) structure(static_cast<int32_t>(delay));
        }
        over = true;
        if (other.joinable()) other.join();
    } catch (...) {
        error = flrt::uncaught_text();
        code = flrt::uncaught_error();
        say("banc : erreur " + std::to_string(code) + " " + error);
    }
    say("banc : fin");
    say("perdus " + std::to_string(port->lost()));
    if (lab) {
        flrt::panel_finish(code);
        return code;
    }
    if (windowless) return code;
    return flrt::panel_close(code, error);
}
