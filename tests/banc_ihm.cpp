// banc_ihm.cpp — banc de l'IHM d'un programme (0.61) : un petit programme écrit à la main, qui ouvre sa fenêtre comme le
// fait un programme construit avec une IHM (flrt::panel_window), tourne, puis attend qu'elle se ferme
// (flrt::panel_close). Les essais jouent la page : ils s'y présentent, lisent l'état, règlent les commandes, répondent
// aux boîtes de dialogue, et s'en vont.
//
// Chaque tour (5 ms) : « tours » compte, « onde » vaut gain × tour. Le banc tourne jusqu'à ce que la commande « stop »
// soit vraie, ou le nombre de tours donné par --tours=N. Options :
//   --code=N        son code de sortie
//   --ferme         la fenêtre se ferme quand le diagramme a fini
//   --agrandie      la fenêtre s'ouvre agrandie (0.62)
//   --plein         la fenêtre s'ouvre en plein écran (0.62)
//   --arret         la fermeture de la fenêtre met « stop » à vrai, et le diagramme finit de lui-même
//   --menage=MS     ce qu'il lui faut alors pour finir (son « ménage »)
//   --erreur        il finit sur une erreur que rien n'attrape
//   --dialogues     il commence par un message, une question et une saisie (fl_dialog.h)
//   --console       il commence par les demandes de la console : un texte, un nombre, un entier, oui ou non, Entrée
// Il écrit « banc : départ » quand son diagramme commence, « banc : fin » quand il a fini.
#define FLRT_MAIN
#define FLRT_TASKS
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_dialog.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>

namespace {

const unsigned char kIndex[] = "<!DOCTYPE html>\n<html lang=\"fr\"><title>Banc</title><p>La page du banc.</p></html>\n";
const unsigned char kScript[] = "export const un = 1;\n";
const unsigned char kStyle[] = "body { margin: 0; }\n";
const unsigned char kPanel[] = "{\"title\":\"Banc\",\"zone\":{\"x\":0,\"y\":0,\"w\":320,\"h\":200}}\n";
const unsigned char kImage[] = {0x89, 'P', 'N', 'G', 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0xff};

const fl::panel::Asset kAssets[] = {
    {"index.html", "text/html; charset=utf-8", kIndex, sizeof kIndex - 1},
    {"js/un.js", "text/javascript; charset=utf-8", kScript, sizeof kScript - 1},
    {"style.css", "text/css; charset=utf-8", kStyle, sizeof kStyle - 1},
    {"panel.json", "application/json; charset=utf-8", kPanel, sizeof kPanel - 1},
    {"image.png", "image/png", kImage, sizeof kImage},
};

void say(const char* line)
{
    std::puts(line);
    std::fflush(stdout);
}

}  // namespace

int main(int argc, char** argv)
{
    int turns = -1;
    int wanted = 0;
    int cleanup = 0;
    int start = 0;
    bool closes = false, stops = false, fails = false, dialogs = false, console = false;
    for (int k = 1; k < argc; ++k) {
        if (std::strncmp(argv[k], "--tours=", 8) == 0) turns = std::atoi(argv[k] + 8);
        if (std::strncmp(argv[k], "--code=", 7) == 0) wanted = std::atoi(argv[k] + 7);
        if (std::strncmp(argv[k], "--menage=", 9) == 0) cleanup = std::atoi(argv[k] + 9);
        if (std::strcmp(argv[k], "--ferme") == 0) closes = true;
        if (std::strcmp(argv[k], "--agrandie") == 0) start = 1;
        if (std::strcmp(argv[k], "--plein") == 0) start = 2;
        if (std::strcmp(argv[k], "--arret") == 0) stops = true;
        if (std::strcmp(argv[k], "--erreur") == 0) fails = true;
        if (std::strcmp(argv[k], "--dialogues") == 0) dialogs = true;
        if (std::strcmp(argv[k], "--console") == 0) console = true;
    }
    flrt::init_console();
    flrt::Control<double> gain("gain", "gain", 1.0);
    flrt::Control<bool> stop("stop", "stop", false);
    flrt::Indicator<int32_t> tours("tours", "tours", 0);
    flrt::Indicator<double> onde("onde", "onde", 0.0);
    flrt::Indicator<std::string> dit("dit", "dit", "");

    fl::panel::Ihm ihm;
    ihm.app = "Banc d'IHM";
    ihm.width = 320;
    ihm.height = 200;
    ihm.closeAtEnd = closes;
    ihm.start = start;
    if (stops) ihm.stop = "stop";
    ihm.assets = kAssets;
    ihm.assetCount = sizeof kAssets / sizeof kAssets[0];
    if (!flrt::panel_window(ihm)) {
        say("banc : pas de fenêtre");
        return 3;
    }
    say("banc : départ");

    int code = wanted;
    std::string error;
    try {
        if (dialogs) {
            flrt::dialog_message("Bonjour.\nLe banc commence.", "Banc");
            dit = "message lu";
            const bool yes = flrt::dialog_question("Continuer ?", "Banc", "Continuer", "", "banc");
            dit = yes ? "oui" : "non";
            bool validated = false;
            const std::string name = flrt::dialog_input("Votre nom", "", "Ada", validated);
            dit = std::string(validated ? "validé:" : "annulé:") + name;
        }
        if (console) {
            dit = "texte:" + flrt::ask_text("Nom : ", "banc");
            dit = "nombre:" + flrt::to_string(flrt::ask_f64("Gain : ", "banc"));
            dit = "entier:" + std::to_string(flrt::ask_i32("Voies : ", "banc"));
            dit = std::string("bool:") + (flrt::ask_bool("Prêt ? ", "banc") ? "oui" : "non");
            flrt::wait_enter("Appuyez sur Entrée… ");
            dit = "entrée";
        }
        for (int t = 1; (turns < 0 || t <= turns) && !stop; ++t) {
            tours = t;
            onde = gain * t;
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        }
        if (stop) {
            say("banc : arrêt demandé");
            std::this_thread::sleep_for(std::chrono::milliseconds(cleanup));
        }
        if (fails) throw flrt::Error(7, "la mesure a échoué", "banc");
    } catch (...) {
        error = flrt::uncaught_text();
        code = flrt::uncaught_error();
    }
    say("banc : fin");
    return flrt::panel_close(code, error);
}
