// banc_disque.cpp — banc de ce qu'un programme lit du disque pour les éléments de son IHM (disk_transport.cpp, après la 0.62) :
// le contenu d'un dossier, d'où partir, les sortes de fichiers, l'ordre des noms ; et ce que la page en demande au programme
// (panel_transport.cpp : /files, /places, /browse), avec une boîte des fichiers que l'essai joue.
//
// Sans argument, le banc lit des demandes, une par ligne, et répond à chacune par une ligne de JSON. Les champs d'une demande
// sont séparés par des tabulations :
//   liste <chemin>              ce que contient ce dossier
//   ici                         le dossier courant, ce qui sépare les morceaux d'un chemin, et si ce système a sa boîte
//   places                      d'où partir
//   sortes <texte>              les sortes de fichiers que dit un réglage
//   convient <texte> <nom>      ce nom est-il de l'une de ces sortes ?
//   range <nom> <nom>…          ces noms, dans l'ordre d'une liste
//   boite [<sorte> <titre> <fichiers> <valeur>]
//                               ce que répond la boîte de ce système
//
// Avec --page, il ouvre une IHM (une page vide) qui lit le vrai disque ; --sans-disque : elle ne le lit pas ; --boite : ce système
// a sa boîte des fichiers, que l'essai joue par deux fichiers du dossier courant. Le banc écrit dans « demande.json » ce qu'on lui
// demande de choisir, et attend que « reponse.txt » lui dise quoi : « choisi <chemin> », « ferme » ou « manque <pourquoi> ».
#define FLRT_MAIN
#define FLRT_TASKS
#include "fl_runtime.h"
#include "fl_panel.h"
#include "disk_transport.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace {

std::string json(const std::string& s) { return flrt::json_quoted(s); }
std::string boolean(bool b) { return b ? "true" : "false"; }

std::string kindsSaid(const std::vector<fl::disk::Kind>& kinds)
{
    std::string out;
    for (const fl::disk::Kind& k : kinds) out += (out.empty() ? "[" : ",[") + json(k.name) + "," + json(k.patterns) + "]";
    return "[" + out + "]";
}

std::string answer(const std::vector<std::string>& asked)
{
    const std::string& what = asked[0];
    if (what == "liste") {
        const fl::disk::Listing l = fl::disk::list(asked[1]);
        std::string entries;
        for (const fl::disk::Entry& e : l.entries) entries += (entries.empty() ? "[" : ",[") + json(e.name) + "," + boolean(e.folder) + "," + std::to_string(e.size) + "," + std::to_string(e.time) + "]";
        return "{\"error\":" + json(l.error) + ",\"path\":" + json(l.path) + ",\"parent\":" + json(l.parent) + ",\"top\":" + boolean(l.top) + ",\"file\":" + json(l.file) + ",\"entries\":[" + entries +
               "],\"truncated\":" + boolean(l.truncated) + ",\"stamp\":" + json(std::to_string(l.stamp)) + "}";
    }
    if (what == "ici") return "{\"here\":" + json(fl::disk::here()) + ",\"sep\":" + json(std::string(1, fl::disk::separator())) + ",\"box\":" + boolean(fl::disk::tools().box) + "}";
    if (what == "places") {
        std::string places;
        for (const fl::disk::Place& p : fl::disk::places()) places += (places.empty() ? "[" : ",[") + json(p.id) + "," + json(p.path) + "]";
        return "[" + places + "]";
    }
    if (what == "sortes") return kindsSaid(fl::disk::kindsOf(asked[1]));
    if (what == "convient") return boolean(fl::disk::fits(asked[2], fl::disk::kindsOf(asked[1])));
    if (what == "range") {
        std::vector<std::string> names(asked.begin() + 1, asked.end());
        std::sort(names.begin(), names.end(), &fl::disk::before);
        std::string out;
        for (const std::string& name : names) out += (out.empty() ? "" : ",") + json(name);
        return "[" + out + "]";
    }
    if (what == "boite") {
        std::string path;
        std::string why;
        fl::disk::Wish wish;
        if (asked.size() > 4) wish = {asked[1], asked[2], fl::disk::kindsOf(asked[3]), asked[4]};
        const fl::disk::Picked how = fl::disk::tools().pick(wish, nullptr, path, why);
        return "[" + std::to_string(static_cast<int>(how)) + "," + json(path) + "," + json(why) + "]";
    }
    return "null";
}

// La boîte que joue l'essai.
fl::disk::Picked playedBox(const fl::disk::Wish& wish, void* owner, std::string& path, std::string& why)
{
    {
        std::ofstream out("demande.tmp");
        out << "{\"kind\":" << json(wish.kind) << ",\"title\":" << json(wish.title) << ",\"kinds\":" << kindsSaid(wish.kinds) << ",\"value\":" << json(wish.value) << ",\"owner\":" << boolean(owner != nullptr) << "}";
    }
    std::filesystem::rename("demande.tmp", "demande.json");
    for (;; std::this_thread::sleep_for(std::chrono::milliseconds(5))) {
        std::ifstream in("reponse.txt");
        std::string line;
        if (!in || !std::getline(in, line) || line.empty()) continue;
        in.close();
        std::filesystem::remove("reponse.txt");
        if (line.compare(0, 7, "choisi ") == 0) {
            path = line.substr(7);
            return fl::disk::Picked::Chosen;
        }
        if (line.compare(0, 7, "manque ") == 0) {
            why = line.substr(7);
            return fl::disk::Picked::Missing;
        }
        return fl::disk::Picked::Closed;
    }
}

const unsigned char kIndex[] = "<!DOCTYPE html>\n<html lang=\"fr\"><title>Banc</title></html>\n";
const fl::panel::Asset kAssets[] = {{"index.html", "text/html; charset=utf-8", kIndex, sizeof kIndex - 1}};

}  // namespace

int main(int argc, char** argv)
{
    bool page = false;
    bool box = false;
    bool blind = false;
    for (int k = 1; k < argc; ++k) {
        page = page || std::strcmp(argv[k], "--page") == 0;
        box = box || std::strcmp(argv[k], "--boite") == 0;
        blind = blind || std::strcmp(argv[k], "--sans-disque") == 0;
    }
    if (!page) {
        for (std::string line; std::getline(std::cin, line);) {
            std::vector<std::string> asked;
            std::istringstream cut(line);
            for (std::string field; std::getline(cut, field, '\t');) asked.push_back(field);
            if (!line.empty() && line.back() == '\t') asked.emplace_back();
            std::cout << answer(asked) << std::endl;
        }
        return 0;
    }
    flrt::init_console();
    flrt::Control<bool> stop("stop", "stop", false);
    fl::disk::Tools tools = fl::disk::tools();
    if (box) {
        tools.box = true;
        tools.pick = &playedBox;
    }
    fl::panel::Ihm ihm;
    ihm.app = "Banc du disque";
    ihm.width = 320;
    ihm.height = 200;
    ihm.stop = "stop";
    ihm.closeAtEnd = true;
    ihm.assets = kAssets;
    ihm.assetCount = 1;
    ihm.disk = blind ? nullptr : &tools;
    if (!flrt::panel_window(ihm)) return 3;
    while (!stop) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    return flrt::panel_close(0, "");
}
