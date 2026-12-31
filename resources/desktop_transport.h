// desktop_transport.h — la fenêtre de bureau d'un programme (après la 0.62) : sa vue, dessinée dans une fenêtre du système.
//
// La fenêtre est ouverte par SDL3 et dessinée par Dear ImGui, d'après le modèle de la vue dessinée dans l'éditeur (vue.json,
// ce que le compilateur fait de vue.ihm.json) : sans navigateur, sans serveur, sans page. Les valeurs sont celles des
// emplacements de fl_panel.h — rien ne change dans le code du diagramme.
//
// desktop_transport.cpp tient la place de panel_transport.cpp, ihm_transport.cpp et link_transport.cpp dans un programme à
// fenêtre de navigateur : il définit ce que panel_transport.h déclare (le registre des emplacements, les boîtes de
// dialogue). C'est le seul fichier du runtime qui demande des bibliothèques tierces : SDL3 et Dear ImGui, que Filaire
// livre dans son dossier tiers/.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "panel_transport.h"

namespace fl::panel {

// Une image décodée : quatre octets par pixel (rouge, vert, bleu, opacité), ligne après ligne.
struct Decoded {
    int width = 0;
    int height = 0;
    std::vector<std::uint8_t> rgba;
};
// De quoi décoder une image (PNG, BMP, JPEG) ; faux si elle ne se lit pas. Le programme le donne s'il en a besoin
// (fl_desktop.h) : les codecs du runtime ne sont pas dans tous les programmes.
using Decoder = bool (*)(const unsigned char* data, std::size_t size, Decoded& out);

struct Desktop {
    std::string app;                 // le nom du programme : le titre de sa fenêtre si la vue n'en dit pas
    const Asset* assets = nullptr;   // vue.json, les images que la vue nomme, son icône (fl_ihm_page.cpp)
    std::size_t assetCount = 0;
    Decoder decode = nullptr;
    const fl::disk::Tools* disk = nullptr;   // de quoi lire le disque (disk_transport.h), quand un élément fait choisir un fichier
    const fl::frame::Tools* frames = nullptr;   // de quoi donner la page d'un cadre web au navigateur (frame_transport.h), quand la vue en a un
};

// Ouvre la fenêtre sur le fil qui appelle (le premier : SDL le demande), lance « diagram » dans un autre fil, et rend la
// main quand le programme doit finir : la fenêtre est fermée, ou le diagramme a fini et la vue demande qu'elle se ferme
// alors. Rend le code de sortie du programme ; 3 si la fenêtre ne s'est pas ouverte — c'est dit, et le diagramme n'a pas
// tourné. « diagram » rend son code, et le texte de l'erreur que rien n'a attrapée, s'il y en a une : la fenêtre la
// montre et reste ouverte.
// Fermée pendant que le diagramme tourne, la fenêtre met à vrai la commande d'arrêt de la vue, s'il y en a une, et lui
// laisse dix secondes pour finir de lui-même (FILAIRE_IHM_STOP_MS) ; sinon, ou passé ce délai, le programme s'arrête là,
// comme avec la fenêtre d'un navigateur.
int runDesktop(const Desktop& desktop, const std::function<int(std::string& error)>& diagram);

}  // namespace fl::panel
