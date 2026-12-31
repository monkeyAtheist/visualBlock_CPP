// fl_desktop.h — le point d'entrée d'un programme dont l'IHM est une fenêtre de bureau (après la 0.62).
// Ce que fl_panel.h fait pour la fenêtre d'un navigateur (flrt::panel_window, flrt::panel_close), en un seul appel : SDL
// veut sa fenêtre sur le premier fil, le diagramme s'exécute donc dans un autre.
#pragma once

#include <cstddef>
#include <exception>
#include <functional>
#include <string>
#include <utility>

#include "fl_runtime.h"
#include "fl_panel.h"
#include "desktop_transport.h"
#if defined(FLRT_DESKTOP_IMAGES)
#include "image_transport.h"
#endif

namespace flrt {

#if defined(FLRT_DESKTOP_IMAGES)
// De quoi lire les images de la vue et son icône : les codecs du runtime (image_codecs.cpp), que seul un programme qui en
// montre emporte — main.cpp définit alors FLRT_DESKTOP_IMAGES avant d'inclure ce fichier.
inline bool desktop_decode(const unsigned char* data, std::size_t size, fl::panel::Decoded& out)
{
    try {
        fl::img::Raster raster = fl::img::decode(data, size);
        out.width = raster.width;
        out.height = raster.height;
        out.rgba = std::move(raster.rgba);
        return true;
    } catch (const std::exception&) {
        return false;   // ce n'est pas une image que Filaire lit : la fenêtre montre sa place
    }
}
#endif

// Ouvre la fenêtre de bureau du programme, exécute « diagram » et rend le code de sortie du programme quand la fenêtre
// est fermée. « page » rend ce que la fenêtre lit : vue.json, les images de la vue (fl_ihm_page.cpp) ; « disk », de quoi lire
// le disque, si un élément y fait choisir un fichier (disk_transport.h) ; « frames », de quoi donner la page d'un cadre web au
// navigateur, si la vue en a un (frame_transport.h). Une erreur que rien n'a attrapée est montrée dans la fenêtre, qui reste
// ouverte.
inline int panel_desktop(const char* app, const fl::panel::Asset* (*page)(std::size_t&), fl::panel::Decoder decode, const fl::disk::Tools* disk, const fl::frame::Tools* frames,
                         const std::function<void()>& diagram)
{
    fl::panel::Desktop desktop;
    desktop.app = app;
    desktop.assets = page(desktop.assetCount);
    desktop.decode = decode;
    desktop.disk = disk;
    desktop.frames = frames;
    prompt_hook() = &panel_prompt;   // les saisies de la console sont demandées dans la fenêtre
    return fl::panel::runDesktop(desktop, [&](std::string& error) {
        try {
            diagram();
            return 0;
        } catch (...) {
            error = uncaught_text();
            return uncaught_error();
        }
    });
}

}  // namespace flrt
