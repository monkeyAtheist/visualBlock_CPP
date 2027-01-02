// fl_elements.h — viser un élément de l'IHM par son ID, reçu sur un fil (format 54 des VI).
//
// Un nœud « Propriétés » ou « Méthode » dont l'élément arrive sur un fil ne sait qu'à l'exécution ce qu'il vise : le même
// sous-VI sert ainsi à plusieurs éléments, et une boucle les règle tour à tour. Le programme généré inscrit, avant main, la
// table de ce que son IHM montre (fl_elements.cpp) : chaque élément par son ID, chaque variable par son nom, avec ce que
// ces nœuds peuvent en lire et lui faire faire.
//
//     const flrt::Aimed& target_n3 = flrt::aimed(texte_n1, "VI « Colorer », bloc n3");
//     const double max_n3 = flrt::aimed_get<double>(target_n3, "max", "Maximum", std::numeric_limits<double>::quiet_NaN());
//     flrt::aimed_set<std::string>(target_n3, "color", "Couleur", flrt::property_color(couleur, {"green", "red"}));
//     flrt::aimed_focus(target_n3);
//
// La suite est celle d'une cible fixe : les propriétés et les méthodes de fl_panel.h, sous l'identifiant que la table donne.
//
//   Un texte vide ne vise rien : rien n'est écrit, une lecture rend le réglage absent. Une « source » vide, un sous-VI qu'on
//   essaie seul n'arrêtent pas le programme.
//   Un élément du projet que l'IHM de ce programme ne montre pas : de même, comme une cible fixe.
//   Un ID que rien ne porte dans le projet : une erreur de code −22, qu'une structure « Intercepter les erreurs » reçoit.
//   Un réglage ou une méthode que cet élément n'a pas : la ligne ne change rien, sa lecture rend le réglage absent.

#pragma once

#include <cmath>
#include <cstdint>
#include <initializer_list>
#include <map>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#include "fl_runtime.h"
#include "fl_panel.h"

namespace flrt {

constexpr int32_t kElementError = -22;   // aucun élément de l'IHM n'a l'ID reçu

// Un réglage d'un élément, tel que sa fiche l'écrit : un nombre, un entier, un booléen (0 ou 1), ou un texte.
struct AimedKey {
    const char* key;                 // « max »
    double number;
    const char* text;                // nul : ce n'est pas un texte
};

// Ce qu'un ID peut viser.
struct Aimed {
    std::string name;                // ce qui arrive sur le fil : « Cadran1 », « consigne »
    std::string slot;                // sa cible dans l'IHM : « #Cadran1 », « v2 » ; vide : elle ne la montre pas
    std::string of;                  // telle qu'on la dit : « de l'élément « Cadran1 » »
    std::vector<AimedKey> keys;      // les réglages qu'il a, parmi ceux dont le programme se sert ainsi
    std::vector<std::string> does;   // les méthodes qu'il a, de même
    std::vector<std::string> traced;     // ce qu'« Effacer le graphe » efface
    std::vector<std::string> restored;   // ce que « Remettre à la valeur initiale » remet
};

namespace elements_detail {

// La table du programme. Jamais détruite, comme le registre des propriétés : un fil peut viser un élément jusqu'à la fin.
inline std::map<std::string, Aimed>& table()
{
    static std::map<std::string, Aimed>* const all = new std::map<std::string, Aimed>;
    return *all;
}

// Le réglage « key » de cet élément ; nul s'il ne l'a pas.
inline const AimedKey* key_of(const Aimed& target, const char* key)
{
    for (const AimedKey& k : target.keys)
        if (std::string(k.key) == key) return &k;
    return nullptr;
}

inline bool does(const Aimed& target, const char* method)
{
    for (const std::string& m : target.does)
        if (m == method) return true;
    return false;
}

// Ce que dit la fiche, dans le type du réglage. Un entier et un nombre absents arrivent déjà ainsi : −1, « pas un nombre ».
template <typename T>
inline T designed(const AimedKey& k)
{
    if constexpr (std::is_same_v<T, std::string>) return std::string(k.text ? k.text : "");
    else if constexpr (std::is_same_v<T, bool>) return k.number != 0;
    else if constexpr (std::is_integral_v<T>) return static_cast<T>(std::isfinite(k.number) ? k.number : -1.0);
    else return static_cast<T>(k.number);
}

template <typename T>
inline Property<T>& property_of(const Aimed& target, const AimedKey& k, const char* said)
{
    return property<T>((target.slot + "." + k.key).c_str(), (std::string(said) + " " + target.of).c_str(), designed<T>(k));
}

}  // namespace elements_detail

// Inscrit la table, avant main (fl_elements.cpp).
class Elements {
public:
    Elements(std::initializer_list<Aimed> rows)
    {
        for (const Aimed& row : rows) elements_detail::table().emplace(row.name, row);
    }
};

// Ce que vise l'ID reçu. where : d'où vient l'erreur, si rien ne le porte.
inline const Aimed& aimed(const std::string& name, const char* where)
{
    static const Aimed none{};
    if (name.empty()) return none;
    const std::map<std::string, Aimed>& all = elements_detail::table();
    const auto found = all.find(name);
    if (found == all.end())
        throw Error(kElementError, "aucun élément de l'IHM n'a pour ID « " + name + " », et aucune variable de ce nom n'y est montrée", where ? where : "");
    return found->second;
}

// Une ligne de « Propriétés » : ce que vaut le réglage, « absent » si l'élément ne l'a pas ; ce qu'on lui écrit. said : le nom
// du réglage, pour les messages.
template <typename T>
inline T aimed_get(const Aimed& target, const char* key, const char* said, const T& absent)
{
    const AimedKey* const k = elements_detail::key_of(target, key);
    return k ? elements_detail::property_of<T>(target, *k, said).get() : absent;
}
template <typename T>
inline void aimed_set(const Aimed& target, const char* key, const char* said, const T& value)
{
    if (const AimedKey* const k = elements_detail::key_of(target, key)) elements_detail::property_of<T>(target, *k, said).set(value);
}

// Les méthodes d'un élément (fl_panel.h, « Les méthodes de l'IHM »).
inline void aimed_focus(const Aimed& target)
{
    if (elements_detail::does(target, "focus")) method_focus(target.slot.c_str());
}
inline void aimed_scroll(const Aimed& target, int32_t line)
{
    if (elements_detail::does(target, "scroll")) method_scroll(target.slot.c_str(), line);
}
inline void aimed_clear(const Aimed& target)
{
    if (elements_detail::does(target, "clear")) method_clear(target.slot.c_str(), target.traced);
}
inline void aimed_reset(const Aimed& target)
{
    if (elements_detail::does(target, "reset") && !target.restored.empty()) method_reset(target.restored);
}
// Celles d'une fenêtre de l'IHM (format 56).
inline void aimed_show(const Aimed& target)
{
    if (elements_detail::does(target, "show")) method_show(target.slot.c_str());
}
inline void aimed_front(const Aimed& target)
{
    if (elements_detail::does(target, "front")) method_front(target.slot.c_str());
}
inline void aimed_close(const Aimed& target)
{
    if (elements_detail::does(target, "close")) method_close(target.slot.c_str());
}

}  // namespace flrt
