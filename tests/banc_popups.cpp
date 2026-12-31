// banc_popups.cpp — banc des popups d'un programme (après la 0.62) : un petit programme écrit à la main, qui ouvre sa fenêtre
// comme un programme construit avec une IHM (flrt::panel_window), puis des popups et des notifications l'une après l'autre
// (flrt::PopupBox et flrt::notification, fl_dialog.h). Il écrit sur une ligne ce que chacune a rendu. Les essais jouent la page.
//
//   banc_popups [--console] scène…
//
// Chaque argument est une scène de play(), dans l'ordre. --console : pas de fenêtre ; les popups passent par la console.
#define FLRT_MAIN
#define FLRT_TASKS
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_dialog.h"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <thread>
#include <vector>

namespace {

const unsigned char kIndex[] = "<!DOCTYPE html>\n<html lang=\"fr\"><title>Banc</title></html>\n";
const fl::panel::Asset kAssets[] = {{"index.html", "text/html; charset=utf-8", kIndex, sizeof kIndex - 1}};

void say(const std::string& line)
{
    std::puts(line.c_str());
    std::fflush(stdout);
}

// Une image de 4 sur 2 : la ligne du haut est rouge, celle du bas bleue. Ce qu'il faut de flrt::Image à une popup.
struct Tile {
    std::shared_ptr<std::uint8_t> data{new std::uint8_t[32], std::default_delete<std::uint8_t[]>()};
    Tile()
    {
        for (int k = 0; k < 8; ++k) {
            const std::uint8_t color[4] = {static_cast<std::uint8_t>(k < 4 ? 255 : 0), 0, static_cast<std::uint8_t>(k < 4 ? 0 : 255), 255};
            for (int c = 0; c < 4; ++c) data.get()[4 * k + c] = color[c];
        }
    }
    int width() const { return 4; }
    int height() const { return 2; }
    std::shared_ptr<const std::uint8_t> pixels() const { return data; }
};

struct Reply {
    bool ok = false;
    std::int32_t button = 9;
    std::string text() const { return std::string(ok ? "validé" : "non validé") + ", bouton " + std::to_string(button); }
};

std::string marks(const std::vector<bool>& on)
{
    std::string out;
    for (const bool one : on) out += one ? '1' : '0';
    return out;
}

const std::vector<std::string> kPoints = {"Le capot est fermé", "L'alimentation est branchée", "Personne n'est à portée"};
const std::vector<std::string> kCycles = {"Court", "Normal", "Long"};

void check(flrt::PopupBox box, const std::string& name)
{
    Reply r;
    std::vector<bool> on;
    bool all = false;
    box.open(r.ok, r.button, on, all);
    say(name + " : " + r.text() + ", cases " + marks(on) + (all ? ", toutes" : ""));
}

void choose(flrt::PopupBox box, const std::string& name)
{
    Reply r;
    std::int32_t rank = 9;
    std::string choice = "?";
    box.open(r.ok, r.button, rank, choice);
    say(name + " : " + r.text() + ", rang " + std::to_string(rank) + ", « " + choice + " »");
}

void prompt(flrt::PopupBox box, const std::string& name)
{
    Reply r;
    std::string text = "?";
    box.open(r.ok, r.button, text);
    say(name + " : " + r.text() + ", « " + text + " »");
}

void number(flrt::PopupBox box, const std::string& name)
{
    Reply r;
    double value = -1;
    box.open(r.ok, r.button, value);
    say(name + " : " + r.text() + ", " + flrt::to_string(value));
}

void show(flrt::PopupBox box, const std::string& name)
{
    Reply r;
    box.open(r.ok, r.button);
    say(name + " : " + r.text());
}

// Une scène. Faux : elle n'existe pas.
bool play(const std::string& s)
{
    using flrt::PopupBox;
    const std::string text = "Un texte.";
    if (s == "simple") show(PopupBox("Banc", "Bonjour \"é\" \\\nligne 2"), s);
    else if (s == "neutre") show(PopupBox("Banc", text).nature("neutral").width(0), s);
    else if (s == "riche") show(PopupBox("Banc", text).nature("warning").buttons({"Oui", "Non", "Plus tard"}).closable().closes_after(60, "b").width(640).picture(Tile()), s);
    else if (s == "sans bouton") show(PopupBox("Banc", text).nature("info").buttons({}), s);
    else if (s == "noms vides") show(PopupBox("Banc", text).buttons({"", "", "", "de trop"}), s);
    else if (s == "cocher") check(PopupBox("Points", text).boxes(kPoints).checked({true}).all_checked().buttons({"Continuer", "Annuler"}), s);
    else if (s == "une case") check(PopupBox("Points", text).boxes(kPoints).checked({false, true, false, true, true}).one_checked().buttons({"Continuer", "Annuler", "Tout refaire"}), s);
    else if (s == "aucune case") check(PopupBox("Points", text).boxes({}).all_checked().buttons({"Continuer", "Annuler"}), s);
    else if (s == "choisir") choose(PopupBox("Cycle", text).choices(kCycles).chosen(1).buttons({"Valider", "Annuler"}), s);
    else if (s == "menu") choose(PopupBox("Cycle", text).choices(kCycles).chosen(7).as_menu().required().buttons({"Valider", "Annuler", "Autre"}), s);
    else if (s == "directs") choose(PopupBox("Cycle", text).choices(kCycles).as_buttons().buttons({"", "Annuler"}), s);
    else if (s == "aucun choix") choose(PopupBox("Cycle", text).choices({}).as_buttons().required().buttons({"Valider", "Annuler"}), s);
    else if (s == "saisir") prompt(PopupBox("Nom", text).entry("Ada").required().example("Prénom").longest(8).buttons({"Valider", "Annuler"}), s);
    else if (s == "secret") prompt(PopupBox("Code", text).entry("1234").secret().buttons({"Valider"}), s);
    else if (s == "lignes") prompt(PopupBox("Notes", text).entry("une\ndeux").lines().buttons({"Valider"}), s);
    else if (s == "nombre") number(PopupBox("Tension", text).number(2.5).at_least(-1).at_most(12).unit("V").buttons({"Valider", "Annuler"}), s);
    else if (s == "à l'envers") number(PopupBox("Tension", text).number(2.5).at_least(12).at_most(-1).buttons({"Valider", "Annuler"}), s);
    else if (s == "entier") number(PopupBox("Voies", text).number(2.6).whole().at_least(0.5).at_most(8.5).buttons({"Valider", "Annuler"}), s);
    else if (s == "curseur") number(PopupBox("Consigne", text).number(200).at_least(0).at_most(100).slider(0.5).unit("°C").buttons({"Valider", "Annuler"}), s);
    else if (s == "curseur ouvert") number(PopupBox("Consigne", text).number(20).at_least(0).slider().buttons({"Valider", "Annuler"}), s);
    else if (s == "seule A") show(PopupBox("Banc", text).buttons({"OK", "Non"}).closes_after(0.3, "a"), s);
    else if (s == "seule B") check(PopupBox("Points", text).boxes(kPoints).checked({true}).buttons({"OK", "Non"}).closes_after(0.3, "b"), s);
    else if (s == "seule") show(PopupBox("Banc", text).buttons({}).closes_after(0.3), s);
    else if (s == "seule A à cocher") check(PopupBox("Points", text).boxes(kPoints).all_checked().buttons({"OK", "Non"}).closes_after(0.3, "a"), s);
    else if (s == "note") flrt::notification("Prêt", "Le banc a fini.", "success");
    else if (s == "note courte") flrt::notification("", "Vite dit.", "neutral", 0.4, "bl");
    else if (s == "note longue") flrt::notification("Reste", "Jusqu'à ce qu'on la ferme.", "error", 0, "tl");
    else if (s == "six notes") for (int k = 1; k <= 6; ++k) flrt::notification("Note " + std::to_string(k), "", "info", 0);
    else if (s == "deux tâches") {
        std::thread other([] { show(PopupBox("Seconde", "Elle attend la première."), "seconde"); });
        show(PopupBox("Première", text), "première");
        other.join();
    } else if (s == "attendre") std::this_thread::sleep_for(std::chrono::milliseconds(1500));
    else return false;
    return true;
}

}  // namespace

int main(int argc, char** argv)
{
    std::vector<std::string> scenes(argv + 1, argv + argc);
    const bool console = !scenes.empty() && scenes[0] == "--console";
    if (console) scenes.erase(scenes.begin());
    flrt::init_console();
    if (!console) {
        fl::panel::Ihm ihm;
        ihm.app = "Banc des popups";
        ihm.width = 320;
        ihm.height = 200;
        ihm.closeAtEnd = true;
        ihm.assets = kAssets;
        ihm.assetCount = sizeof kAssets / sizeof kAssets[0];
        if (!flrt::panel_window(ihm)) return 3;
    }
    for (const std::string& scene : scenes)
        if (!play(scene)) {
            say("pas de scène « " + scene + " »");
            return 4;
        }
    say("fin");
    return console ? 0 : flrt::panel_close(0, std::string());
}
