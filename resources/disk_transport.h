// disk_transport.h — le disque, pour les éléments d'une IHM qui font choisir un fichier (après la 0.62) : ce que contient un
// dossier, d'où partir, et la boîte « Ouvrir » ou « Enregistrer sous » de Windows.
//
// Deux éléments s'en servent : le petit dossier au bout d'un champ de texte, et l'explorateur de fichiers. Un programme dont
// l'IHM n'en a pas n'emporte pas disk_transport.cpp, et sa fenêtre ne peut rien lire du disque (codegen.cpp) : ce qui sert les
// fenêtres (panel_transport.cpp, desktop_transport.cpp) ne l'appelle donc que par les pointeurs de Tools, jamais par son nom.
//
// Les chemins sont en UTF-8. Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire, et n'inclut que la
// bibliothèque standard ; <windows.h> reste dans disk_transport.cpp.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace fl::disk {

// Ce que contient un dossier : ses dossiers, puis ses fichiers, chacun dans l'ordre de l'explorateur de Windows (« mesure 2 »
// avant « mesure 10 »). Ce que le système cache n'y est pas.
struct Entry {
    std::string name;
    bool folder = false;
    std::uint64_t size = 0;        // ses octets, pour un fichier
    long long time = 0;            // sa dernière écriture, en secondes depuis 1970 ; 0 si le système ne la donne pas
};
struct Listing {
    std::string error;             // pourquoi il ne se lit pas ; vide : il se lit
    std::string path;              // son chemin complet ; vide : l'ordinateur, dont les dossiers sont les lecteurs (Windows)
    std::string parent;            // celui qui le contient, s'il y en a un
    bool top = false;              // rien ne le contient
    std::string file;              // on a demandé un fichier : son nom ; c'est alors son dossier qui est montré
    std::vector<Entry> entries;
    bool truncated = false;        // il en a davantage que kMaxEntries
    std::uint64_t stamp = 0;       // le même tant que rien n'y change : ni un nom, ni une date, ni une taille
};
constexpr std::size_t kMaxEntries = 5000;

// Le contenu d'un dossier, ou du dossier d'un fichier. Un chemin relatif part du dossier courant du programme (« . » : ce
// dossier même) ; vide : l'ordinateur sous Windows, la racine ailleurs.
Listing list(const std::string& path);

// Le dossier courant du programme, et ce qui sépare les morceaux d'un chemin.
std::string here();
char separator();

// D'où partir : { « home », « desktop », « documents », « downloads », « root » (un lecteur, la racine) ; son chemin }.
struct Place {
    std::string id;
    std::string path;
};
std::vector<Place> places();

// Une sorte de fichiers : son nom, et ses motifs (« *.csv;*.txt »).
struct Kind {
    std::string name;
    std::string patterns;
};
// Celles que dit un réglage : « *.csv;*.txt », ou avec leur nom, « Mesures|*.csv;*.txt|Images|*.png ». Vide : aucune.
std::vector<Kind> kindsOf(const std::string& files);
// Ce nom de fichier suit-il l'un de ces motifs ? « * » : une suite de caractères ; « ? » : un seul ; sans distinguer majuscules
// et minuscules. Sans sorte de fichiers, tous conviennent.
bool fits(const std::string& name, const std::vector<Kind>& kinds);
// L'ordre d'une liste : sans regarder les majuscules ni les accents, un nombre par sa valeur.
bool before(const std::string& a, const std::string& b);

// Ce qu'on fait choisir par la boîte du système.
struct Wish {
    std::string kind;              // « open », un fichier à lire ; « save », un fichier à écrire ; « folder » ; « any », un fichier, qu'il existe ou non
    std::string title;
    std::vector<Kind> kinds;       // « Tous les fichiers » s'y ajoute
    std::string value;             // le chemin qu'on a déjà : la boîte s'ouvre sur lui
};
enum class Picked { Chosen, Closed, Missing };

// Ce que les fenêtres d'un programme demandent au disque : les fonctions ci-dessus, sep étant separator(). box : ce système a sa
// boîte ; pick l'ouvre devant « owner » (un HWND ; nul : la fenêtre où l'utilisateur travaille) et attend qu'il la referme — dans
// un fil où rien d'autre ne tourne. Missing : elle ne s'est pas ouverte, et « why » dit pourquoi.
struct Tools {
    Listing (*list)(const std::string& path);
    std::vector<Place> (*places)();
    std::string (*here)();
    char sep;
    std::vector<Kind> (*kindsOf)(const std::string& files);
    bool (*fits)(const std::string& name, const std::vector<Kind>& kinds);
    bool box;
    Picked (*pick)(const Wish& wish, void* owner, std::string& path, std::string& why);
};
const Tools& tools();

}  // namespace fl::disk
