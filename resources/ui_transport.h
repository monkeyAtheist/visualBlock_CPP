// ui_transport.h — l'IHM d'un projet textuel : la table que l'outil en écrit (fl_ui.cpp), lue par ce qui la fait vivre
// (ui_transport.cpp). Copié tel quel dans build/gen.
//
// Un projet textuel n'a pas de diagramme : son code appelle les fonctions de ui.h (ui_api.h) et nomme les éléments de son IHM par
// leurs constantes. fl_ui.cpp dit au runtime ce que sont ces éléments : leur numéro, la valeur qu'ils portent, leurs réglages, vos
// fonctions qu'ils appellent, la fenêtre. Il ne contient que des données : il se recompile en un instant quand l'IHM change.
// ui_transport.cpp, lui, ne dépend pas du projet : il se compile une fois pour tous ceux du poste.
//
// Ce fichier n'inclut que la bibliothèque standard et ui_api.h.
#pragma once

#include <functional>
#include <string>

#include "ui_api.h"

namespace fl::panel {
class Slot;   // panel_transport.h
}

namespace flrt::ui {

// Ce que vaut un élément.
enum class Kind {
    None,       // rien : un décor, un cadre web qui n'a que la page de sa fiche
    Bool,       // un bouton, un voyant
    Real,       // un nombre
    Integer,    // un entier
    Choice,     // une liste déroulante : le rang de son choix
    Page,       // des onglets : le rang de celui qu'ils montrent
    Article,    // une barre de menus : le dernier article choisi
    Branch,     // un arbre : la branche choisie, par son nom ou par son chemin
    Text,       // un texte
    Texts,      // une liste de textes
    Reals,      // une liste de nombres
    Chart,      // un graphe déroulant : un nombre par courbe
    Curves,     // un graphe : des ordonnées, une ligne par courbe
    Points,     // un graphe XY : des points, une ligne par courbe
    Grid,       // un tableur de nombres
    Cells,      // un tableur de textes
    Picture     // une image
};

// Un élément de l'IHM, dans l'ordre de la vue : le premier porte le numéro 1.
struct Element {
    const char* id;                 // « Moteur », son ID dans l'éditeur
    const char* constant;           // « UI_MOTEUR »
    const char* form;               // « slider », sa forme dans la table des éléments ; « popup », une fenêtre
    const char* called;             // « une glissière », pour les messages
    Kind kind;
    bool control;                   // l'utilisateur le règle
    const char* initial;            // sa valeur de départ, en JSON ; vide : celle d'office
    const char* const* names;       // ses choix, ses onglets, ses articles ou ses branches, dans l'ordre de leurs constantes
    int count;
    int curves;                     // un graphe déroulant : ses courbes ; un autre élément : 0
    const char* settings;           // ses réglages tels qu'il est dessiné, un objet JSON ; null : le réglage absent
    const int* holds;               // ce qu'il contient, à toute profondeur, par numéro : un panneau, des onglets, une fenêtre ; finit par 0
};

// Un réglage d'élément, UI_PROP_… : son numéro est son rang dans la table, à partir de 1.
struct Setting {
    enum class Type { Int, Number, Bool, Text, Choice, Color };
    const char* key;                // « max »
    const char* constant;           // « UI_PROP_MAX »
    Type type;
    bool writable;                  // faux : il se lit, et ne se change plus une fois la fenêtre dessinée
    int low, high;                  // un entier : ses bornes
    bool above;                     // un nombre qui doit dépasser « floor »
    double floor;
    const char* const* values;      // un choix : ses valeurs ; une couleur : les noms que l'outil connaît
    int count;
};

// Une de vos fonctions, et ce qui l'appelle. element : 0, la fenêtre ; item : un article de menu, sinon −1.
struct Reaction {
    int element;
    int kind;                       // UI_EVENT_…
    int item;
    UiFunction call;                // nul : aucune source du projet ne la définit
    const char* name;
};

// Une fenêtre de plus (« popup »), telle que flrt::panel_popups la veut.
struct Popup {
    const char* id;                 // « #Reglages »
    const char* parent;             // « #… » ; vide : celle du programme, ou aucune
    bool shown;
};

// De quoi garder et lire une image (ui_picture.cpp), quand un élément en montre une.
struct Pictures {
    fl::panel::Slot* (*make)(const char* id, const char* name);
    void (*set)(fl::panel::Slot& slot, const unsigned char* pixels, int width, int height);   // sans pixels : l'image vide
    bool (*load)(fl::panel::Slot& slot, const char* path, std::string& why);
};
const Pictures& pictures();

// La fenêtre du programme : celle d'un navigateur a « open » et « close », celle de bureau a « run ».
struct Window {
    bool (*open)();                 // l'ouvre, et attend que sa page se présente
    void (*close)();                // le programme n'a plus rien à y faire : rend la main quand elle est fermée
    // L'ouvre, exécute « inside » dans un fil à elle, et rend la main quand elle est fermée ; 3 si elle ne s'est pas ouverte.
    int (*run)(const std::function<int(std::string&)>& inside);
};

struct Program {
    const char* name;               // le nom du programme
    const Element* elements;
    int elementCount;
    const Setting* settings;
    int settingCount;
    const Reaction* reactions;
    int reactionCount;
    const Popup* popups;
    int popupCount;
    const char* const* screens;     // les écrans, dans l'ordre de leurs constantes
    int screenCount;
    const Pictures* pictures;       // nul : aucun élément ne montre d'image
    Window window;
};
const Program& program();           // fl_ui.cpp

}  // namespace flrt::ui
