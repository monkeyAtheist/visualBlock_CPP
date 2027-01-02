// banc_rappels.cpp — banc des VI de rappel de l'IHM (format 50 des VI) : un petit programme écrit à la main, fait comme le
// code généré d'un programme dont des commandes disent un VI à appeler « au changement », et dont le diagramme exécute
// l'IHM. Il ouvre sa fenêtre comme un programme construit avec une IHM (flrt::panel_window) — ou, avec
// --filaire-face=<dossier>, se laisse régler par l'éditeur comme un VI exécuté depuis sa face-avant —, et écrit sur sa
// sortie chaque appel d'un VI de rappel. Les essais jouent la page (tests/test_rappels_transport.py).
//
// Ses commandes : « marche » (v1, booléen), « consigne » (v2, nombre), « nom » (v3, texte), « stop » (v4, booléen),
// « muet » (v6, nombre) et la globale « mode » (g1, entier). Son indicateur : « vu » (v5, entier), le nombre d'appels.
// Sa table, comme fl_callbacks.cpp :
//   0  marche     le VI « Note »
//   1  consigne   le VI « Note », puis le VI « Double » : deux éléments d'une vue montrent la même commande
//   2  nom        le VI « Note », qui obéit à ce qu'on y écrit (voir plus bas)
//   3  mode       le VI « Note »
//   4  stop       le VI « Note », avec --rappel-stop seulement
// « muet » n'a pas de VI de rappel, « stop » non plus sans cette option. Chaque appel donne une ligne
// « rappel <ligne> <VI> <source> <valeur> <avant> <instant> » ; la valeur et celle d'avant sont relues dans le type de la
// commande, et l'instant est celui de « Compteur (ms) ».
//
// Ce que « nom » fait faire à son VI de rappel, selon sa valeur :
//   « fin »        « Quitter l'IHM », code 7
//   « erreur »     lève une erreur de code 12
//   « traiter »    « Traiter les événements », dans le VI de rappel : la ligne « imbriqué <vrai|faux> »
//   « executer »   « Exécuter l'IHM », dans le VI de rappel : l'erreur −21
//
// Le diagramme : « Exécuter l'IHM », puis la ligne « rendu <code> <fermée|ouverte> ». Options :
//   --traiter=MS       à la place, une boucle qui appelle « Traiter les événements » toutes les MS, jusqu'à « quitter » ;
//                      elle dit ensuite « tours <n> », le nombre de ses appels
//   --encore           exécute l'IHM une seconde fois quand la première a rendu la main
//   --quitte-avant     « Quitter l'IHM », code 5, avant d'exécuter l'IHM
//   --quitte-apres=MS  une autre tâche demande « Quitter l'IHM », code 3, après MS
//   --second           une autre tâche exécute l'IHM en même temps : elle attend son tour, et dit « second : rendu <code> »
//   --second-arret=MS  de même, et cette tâche est priée de s'arrêter après MS, pendant qu'elle attend son tour
//   --scrute=MS        une autre tâche appelle « Traiter les événements » toutes les MS pendant que le diagramme exécute
//                      l'IHM : « scrute <appels> <vrais> » à la fin
//   --tard=MS          le diagramme attend MS avant d'exécuter l'IHM, et le dit alors : « banc : exécute »
//   --attendu          avant d'exécuter l'IHM, le diagramme fait comme si une tâche attendait son tour pour l'exécuter,
//                      règle « mode » comme le ferait la page, et traite les événements : la ligne « attendu <vrai|faux> » ;
//                      puis de même sans personne qui attende : « libre <vrai|faux> »
//   --tache=MS         le diagramme exécute l'IHM dans une tâche, qu'il prie de s'arrêter après MS
//   --structure        une structure d'événements attend aussi « marche », dans une tâche : la ligne « ev marche <valeur> »
//   --fils             chaque ligne « rappel » dit le fil qui l'a appelé : « fil:principal », « fil:second »
//   --lent=MS          chaque VI de rappel dure MS
//   --lire             le VI de rappel de « marche » lit la commande, comme un diagramme qui y poserait sa variable
//   --ecrit            avant d'exécuter l'IHM, le diagramme écrit lui-même « consigne » : ce n'est pas un événement
//   --file=N           ce que la file de la table garde au plus
//   --sourd            la table n'attend pas la fermeture : le programme n'a ni « Exécuter l'IHM » ni « Traiter… »
//   --sans-table       aucune table : aucune commande n'a de VI de rappel
//   --arret            la fermeture de la fenêtre met « stop » à vrai
//   --rappel-stop      « stop » a un VI de rappel
//   --gestes           trois lignes de plus, 10, 11 et 12, pour ce qu'on fait d'un élément sans rien y régler : un clic sur
//                      « marche », un double clic sur le texte « Texte1 » (#d1), une touche dans « nom ». Chaque appel donne
//                      « geste <ligne> <source> <ce qui est arrivé> <x>,<y> «<touche>» <ce que vaut la variable> »
//   --sans-fenetre     n'ouvre aucune fenêtre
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
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace {

const unsigned char kIndex[] = "<!DOCTYPE html>\n<html lang=\"fr\"><title>Banc</title><p>La page du banc.</p></html>\n";

const fl::panel::Asset kAssets[] = {
    {"index.html", "text/html; charset=utf-8", kIndex, sizeof kIndex - 1},
};

std::mutex sayMutex;

void say(const std::string& line)
{
    const std::lock_guard<std::mutex> lock(sayMutex);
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

// Ce que les options règlent des VI de rappel.
int slow = 0;
bool reads = false;
bool threads = false;
std::atomic<int> seen{0};
flrt::Control<bool>* marcheControl = nullptr;
flrt::Indicator<int32_t>* vuIndicator = nullptr;
thread_local const char* threadName = "principal";

const char* truth(bool b)
{
    return b ? "vrai" : "faux";
}

// Le VI « Note » : il écrit ce qu'il reçoit.
void vi_Note(int row, const std::string& source, const std::string& value, const std::string& before, int32_t time, const std::string& more = std::string())
{
    say("rappel " + std::to_string(row) + " Note " + source + " " + value + " " + before + " " + std::to_string(time) + more + (threads ? std::string(" fil:") + threadName : std::string()));
    if (vuIndicator) *vuIndicator = ++seen;
    if (slow > 0) std::this_thread::sleep_for(std::chrono::milliseconds(slow));
}

// Le VI « Double » : il ne prend que la valeur.
void vi_Double(double value)
{
    say("rappel 1 Double " + flrt::to_string(value * 2));
}

// Les fonctions de la table, une par commande, comme dans fl_callbacks.cpp.
void callback_v1(const flrt::EventTaken& e)
{
    const bool value = flrt::event_value<bool>(e.value());
    const bool before = flrt::event_value<bool>(e.before());
    std::string more;
    if (reads && marcheControl) more = std::string(" lu:") + truth(*marcheControl);
    vi_Note(0, e.source(), truth(value), truth(before), e.time(), more);
}

void callback_v2(const flrt::EventTaken& e)
{
    const double value = flrt::event_value<double>(e.value());
    const double before = flrt::event_value<double>(e.before());
    vi_Note(1, e.source(), flrt::to_string(value), flrt::to_string(before), e.time());
    vi_Double(value);
}

void callback_v3(const flrt::EventTaken& e)
{
    const std::string value = flrt::event_value<std::string>(e.value());
    const std::string before = flrt::event_value<std::string>(e.before());
    vi_Note(2, e.source(), "«" + value + "»", "«" + before + "»", e.time());
    if (value == "fin") flrt::quit_ui(7);
    if (value == "erreur") throw flrt::Error(12, "le VI de rappel a levé une erreur", "banc, VI « Note »");
    if (value == "traiter") {
        int32_t code = 0;
        bool closed = false;
        say(std::string("imbriqué ") + truth(flrt::process_ui(code, closed)));
    }
    if (value == "executer") {
        bool closed = false;
        (void)flrt::run_ui(closed, "banc, VI « Note »");
    }
}

void callback_g1(const flrt::EventTaken& e)
{
    vi_Note(3, e.source(), std::to_string(flrt::event_value<int32_t>(e.value())), std::to_string(flrt::event_value<int32_t>(e.before())), e.time());
}

void callback_v4(const flrt::EventTaken& e)
{
    vi_Note(4, e.source(), truth(flrt::event_value<bool>(e.value())), truth(flrt::event_value<bool>(e.before())), e.time());
}

// Le VI « Geste » : il écrit ce qu'il reçoit d'un clic, d'une touche.
void vi_Geste(int row, const flrt::EventTaken& e)
{
    say("geste " + std::to_string(row) + " " + e.source() + " " + e.what() + " " + std::to_string(e.x()) + "," + std::to_string(e.y()) + " «" + e.key() + "» " + (e.shown().empty() ? std::string("-") : e.shown()));
}
void rappel_clic(const flrt::EventTaken& e) { vi_Geste(10, e); }
void rappel_double(const flrt::EventTaken& e) { vi_Geste(11, e); }
void rappel_touche(const flrt::EventTaken& e) { vi_Geste(12, e); }

// La table, inscrite quand le programme commence — celle du code généré l'est avant main ; ici, les options disent ce
// qu'elle attend.
std::unique_ptr<flrt::Callbacks> makeTable(bool deaf, std::size_t capacity, bool withStop, bool gestures)
{
    std::vector<flrt::Callback> rows = {{"v1", callback_v1}, {"v2", callback_v2}, {"v3", callback_v3}, {"g1", callback_g1}};
    if (withStop) rows.push_back({"v4", callback_v4});
    if (gestures) {
        rows.push_back({"v1", rappel_clic, flrt::kEventClick, "marche"});
        rows.push_back({"#d1", rappel_double, flrt::kEventDouble, "Texte1"});
        rows.push_back({"v3", rappel_touche, flrt::kEventKey, "nom"});
    }
    return std::make_unique<flrt::Callbacks>(std::move(rows), !deaf, capacity);
}

std::string ended(int32_t code, bool closed)
{
    return std::to_string(code) + " " + (closed ? "fermée" : "ouverte");
}

}  // namespace

// La globale du projet que l'IHM montre : inscrite avant main, comme dans fl_globals.cpp.
namespace flg {
flrt::Control<int32_t> mode("g1", "mode", 0, flrt::PanelScope::Project);
}  // namespace flg

int main(int argc, char** argv)
{
    const int polled = numberOf(argc, argv, "--traiter=", -1);
    const int quitAfter = numberOf(argc, argv, "--quitte-apres=", -1);
    const int watch = numberOf(argc, argv, "--scrute=", -1);
    const int taskMs = numberOf(argc, argv, "--tache=", -1);
    const int capacity = numberOf(argc, argv, "--file=", static_cast<int>(fl::panel::kEventQueue));
    const bool windowless = has(argc, argv, "--sans-fenetre");
    const bool again = has(argc, argv, "--encore");
    const bool writes = has(argc, argv, "--ecrit");
    const int late = numberOf(argc, argv, "--tard=", -1);
    const int rivalStop = numberOf(argc, argv, "--second-arret=", -1);
    const bool rival = has(argc, argv, "--second") || rivalStop >= 0;
    const bool structure = has(argc, argv, "--structure");
    slow = numberOf(argc, argv, "--lent=", 0);
    reads = has(argc, argv, "--lire");
    threads = has(argc, argv, "--fils");
    std::unique_ptr<flrt::Callbacks> table;
    if (!has(argc, argv, "--sans-table")) table = makeTable(has(argc, argv, "--sourd"), static_cast<std::size_t>(capacity), has(argc, argv, "--rappel-stop"), has(argc, argv, "--gestes"));
    std::unique_ptr<flrt::EventPort> port;
    if (structure) port = std::make_unique<flrt::EventPort>(std::vector<flrt::EventWish>{{0, flrt::kEventValue, "v1", false}});

    flrt::init_console();
    const bool lab = flrt::panel_open(argc, argv);   // --filaire-face=<dossier> : un VI exécuté depuis sa face-avant
    flrt::Control<bool> marche("v1", "marche", false);
    flrt::Control<double> consigne("v2", "consigne", 1.5);
    flrt::Control<std::string> nom("v3", "nom", "");
    flrt::Control<bool> stop("v4", "stop", false);
    flrt::Indicator<int32_t> vu("v5", "vu", 0);
    flrt::Control<double> muet("v6", "muet", 0.0);
    marcheControl = &marche;
    vuIndicator = &vu;

    if (lab) {
        flrt::panel_start();
    } else if (!windowless) {
        fl::panel::Ihm ihm;
        ihm.app = "Banc des VI de rappel";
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
    std::atomic<bool> over{false};
    std::vector<std::thread> others;
    try {
        if (writes) consigne = 7.25;
        if (has(argc, argv, "--quitte-avant")) flrt::quit_ui(5);
        if (structure) {
            // Une structure d'événements, à côté : sa file a son exemplaire de chaque événement de « marche ».
            others.emplace_back([&] {
                while (!over) {
                    const flrt::EventTaken e(*port, 20, 1, "banc, structure d'événements");
                    if (e.frame() == 0) say(std::string("ev ") + e.source() + " " + truth(flrt::event_value<bool>(e.value())));
                }
            });
        }
        if (quitAfter >= 0) {
            others.emplace_back([&] {
                std::this_thread::sleep_for(std::chrono::milliseconds(quitAfter));
                flrt::quit_ui(3);
            });
        }
        const flrt::StopToken rivalToken = flrt::StopToken::make("second");
        if (rivalStop >= 0) {
            others.emplace_back([&, rivalToken] {
                std::this_thread::sleep_for(std::chrono::milliseconds(rivalStop));
                rivalToken.request();
            });
        }
        if (rival) {
            others.emplace_back([&, rivalToken] {
                threadName = "second";
                if (rivalStop >= 0) flrt::current_stop() = rivalToken;
                // Le diagramme a le tour : celui-ci attend qu'il le rende.
                std::this_thread::sleep_for(std::chrono::milliseconds(150));
                bool closed = false;
                const int32_t ended2 = flrt::run_ui(closed, "banc, seconde tâche");
                say("second : rendu " + ended(ended2, closed));
            });
        }
        if (watch >= 0) {
            others.emplace_back([&] {
                threadName = "second";
                int calls = 0, trues = 0;
                while (!over) {
                    int32_t ignored = 0;
                    bool closed = false;
                    ++calls;
                    if (flrt::process_ui(ignored, closed)) ++trues;
                    std::this_thread::sleep_for(std::chrono::milliseconds(watch));
                }
                say("scrute " + std::string(calls > 0 ? "oui" : "non") + " " + std::to_string(trues));
            });
        }
        if (has(argc, argv, "--attendu")) {
            // Ce que seul le runtime sait d'ordinaire : une tâche attend le tour pour exécuter l'IHM. Aucun fil ne peut
            // tenir cet état assez longtemps pour qu'un essai le voie du dehors ; le banc le pose donc lui-même.
            flrt::events_detail::Ui& u = flrt::events_detail::ui();
            {
                const std::lock_guard<std::mutex> lock(u.mu);
                ++u.waiting;
            }
            std::string refused;
            (void)fl::panel::userAssign(flg::mode, "41", false, false, refused);
            int32_t result = 0;
            bool closed = false;
            say(std::string("attendu ") + truth(flrt::process_ui(result, closed)));
            {
                const std::lock_guard<std::mutex> lock(u.mu);
                --u.waiting;
            }
            say(std::string("libre ") + truth(flrt::process_ui(result, closed)));
        }
        const auto run = [&] {
            if (late >= 0) {
                std::this_thread::sleep_for(std::chrono::milliseconds(late));
                say("banc : exécute");
            }
            bool closed = false;
            const int32_t result = flrt::run_ui(closed, "banc, Exécuter l'IHM");
            say("rendu " + ended(result, closed));
        };
        if (taskMs >= 0) {
            // « Exécuter l'IHM » dans une tâche : il rend la main quand l'arrêt est demandé.
            const flrt::StopToken token = flrt::StopToken::make("banc");
            std::thread task([&] {
                flrt::current_stop() = token;
                run();
                say("banc : la tâche a fini");
            });
            std::this_thread::sleep_for(std::chrono::milliseconds(taskMs));
            token.request();
            task.join();
        } else if (polled >= 0) {
            int turns = 0;
            for (;;) {
                int32_t result = 0;
                bool closed = false;
                ++turns;
                if (flrt::process_ui(result, closed)) {
                    say("rendu " + ended(result, closed));
                    break;
                }
                std::this_thread::sleep_for(std::chrono::milliseconds(polled));
            }
            say(std::string("tours ") + (turns > 1 ? "plusieurs" : "un"));
            if (again) {
                // La fenêtre fermée, ou la demande déjà apprise : ce que le tour suivant en dit.
                int32_t result = 0;
                bool closed = false;
                const bool quit = flrt::process_ui(result, closed);
                say(std::string("ensuite ") + truth(quit) + " " + ended(result, closed));
            }
        } else {
            run();
            if (again) run();
        }
    } catch (...) {
        error = flrt::uncaught_text();
        code = flrt::uncaught_error();
        say("banc : erreur " + std::to_string(code) + " " + error);
        if (again) {
            // Le tour est rendu, même par une erreur : le diagramme peut de nouveau traiter les événements.
            int32_t result = 0;
            bool closed = false;
            const bool quit = flrt::process_ui(result, closed);
            say(std::string("ensuite ") + truth(quit) + " " + ended(result, closed));
        }
    }
    over = true;
    for (std::thread& t : others) t.join();
    say("banc : fin");
    say("perdus " + std::to_string(table ? table->port().lost() : 0));
    if (lab) {
        flrt::panel_finish(code);
        return code;
    }
    if (windowless) return code;
    return flrt::panel_close(code, error);
}
