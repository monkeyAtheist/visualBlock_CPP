// banc_cadres.cpp — banc des pages que montrent les cadres web d'une IHM (frame_transport.cpp, après la 0.62) : ce que dit un
// texte, un morceau de HTML mis en page, et le petit serveur qui donne ces pages.
//
// Il lit des demandes, une par ligne, et répond à chacune par une ligne de JSON. Les champs d'une demande sont séparés par des
// tabulations ; un saut de ligne s'y écrit \1, une tabulation \2.
//   dit <texte>                                    ce qu'il dit : « », « html », « site », « file » ; quoi ; est-ce une page entière ?
//   met <html> <thème> <lettres> <fond> <police>   ce morceau de HTML, mis en page
//   type <nom>                                     le type d'un fichier
//   ouvre <adresse>                                ouvre le serveur
//   porte <nom> <fichier>                          un fichier de la vue, qu'un programme emporterait : ses octets sont ceux de celui-ci
//   lieu <1 : avec ces fichiers> <dossier>         un lieu ; rend sa clé
//   oublie <clé>
//   fichier <clé> <chemin>                         la page que nomme ce chemin
//   texte <clé> <cadre> <html>                     ce texte, pour ce cadre
//   ferme                                          ferme le serveur ; rend le temps qu'il y a mis, en millisecondes
#include "frame_transport.h"
#include "fl_json.h"

#include <chrono>
#include <exception>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace {

std::string json(const std::string& s) { return flrt::json_quoted(s); }

std::string pageSaid(const fl::frame::Page& page) { return "{\"url\":" + json(page.url) + ",\"stamp\":" + json(page.stamp) + ",\"error\":" + json(page.error) + "}"; }

std::map<std::string, std::string> carried;
std::unique_ptr<fl::frame::Server> server;

std::string answer(const std::vector<std::string>& asked)
{
    const std::string& what = asked[0];
    const fl::frame::Tools& tools = fl::frame::tools();
    if (what == "dit") {
        std::string found;
        const fl::frame::Kind kind = tools.kindOf(asked[1], found);
        const char* const names[] = {"", "html", "site", "file"};
        return "[" + json(names[static_cast<int>(kind)]) + "," + json(found) + "," + (fl::frame::wholePage(asked[1]) ? "true" : "false") + "]";
    }
    if (what == "met") return json(tools.dressed(asked[1], {asked[2], asked[3], asked[4], asked[5]}));
    if (what == "type") return json(fl::frame::typeOf(asked[1]));
    if (what == "ouvre") {
        server = tools.open(asked[1]);
        return "true";
    }
    if (what == "porte") {
        std::ifstream in(asked[2], std::ios::binary);
        carried[asked[1]].assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
        return std::to_string(carried[asked[1]].size());
    }
    if (what == "lieu") {
        fl::frame::Files files;
        if (asked[1] == "1") {
            files = [](const std::string& name, std::string& bytes) {
                const auto found = carried.find(name);
                if (found == carried.end()) return false;
                bytes = found->second;
                return true;
            };
        }
        return json(server->place(files, asked[2]));
    }
    if (what == "oublie") {
        server->forget(asked[1]);
        return "true";
    }
    if (what == "fichier") return pageSaid(server->file(asked[1], asked[2]));
    if (what == "texte") return pageSaid(server->text(asked[1], asked[2], asked[3]));
    if (what == "ferme") {
        const auto start = std::chrono::steady_clock::now();
        server.reset();
        return std::to_string(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count());
    }
    return "null";
}

}  // namespace

int main()
{
    for (std::string line; std::getline(std::cin, line);) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        std::vector<std::string> asked(1);
        for (const char c : line) {
            if (c == '\t') asked.emplace_back();
            else asked.back() += c == '\1' ? '\n' : c == '\2' ? '\t' : c;
        }
        asked.resize(6);
        try {
            std::cout << answer(asked) << std::endl;
        } catch (const std::exception& e) {
            std::cout << "{\"raised\":" << json(e.what()) << "}" << std::endl;
        }
    }
    return 0;
}
