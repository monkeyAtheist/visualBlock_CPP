// « Suit une valeur » : ce qui, dans un élément d'une IHM, dépend de ce que vaut une variable. Le fond d'une vanne est vert quand
// elle est ouverte, son volet tourne avec sa position. Un élément le dit par ses règles (« rules ») :
//
//   { "key": "fill",  "var": "ouverte",  "map": [[false, "red"], [true, "green"]] }
//   { "key": "angle", "var": "position", "map": [[0, 90], [100, 0]] }
//
// « key » : le réglage de sa fiche que la règle écrit, l'un de ceux qu'un nœud « Propriétés » écrirait sur lui (ihmKeys, view.h) ;
// « var » : la variable qu'elle suit — sans elle, la règle attend — ; « map » : ses lignes, [ce que vaut la variable, ce que vaut alors le
// réglage], où null laisse celui de la fiche ; et, sur la pièce d'un élément à soi, « value » : la valeur du modèle qu'elle suit
// (web/js/ownmodel.js), que le programme ne reçoit pas. « x » et « y » s'y disent d'un décalage : de combien l'élément s'écarte de la
// place de sa fiche.
//
// Une IHM dessinée en a, et la face-avant d'un VI. C'est la fenêtre qui les applique, quand elle reçoit ce que valent les variables — la page
// (web/js/rules.js), et la fenêtre de bureau (resources/desktop_transport.cpp) : le programme n'a rien à calculer.
#pragma once

#include <string>
#include <vector>

#include "blocks.h"
#include "json.h"

namespace fl {

// Les règles d'un élément de cette sorte (IhmElement::kind ; rien : celle qu'on ne sait pas encore), telles qu'on les comprend. remarks
// reçoit ce que la lecture en écarte ; said : qui il est, en tête de ces textes.
Json readRules(const Json& list, const std::string& kind, const std::string& said, std::vector<std::string>& remarks);

// Ce que le programme en reçoit : celles qui suivent une variable, avec ce que la fenêtre en lit.
Json programRules(const Json& rules);

// Une règle suit un booléen, un nombre, un texte, une énumération ; pas un tableau, un cluster, une image.
bool ruleFollows(Type t);

// Une de ces lignes dit-elle quelque chose d'une variable de ce type ? Sinon, la règle ne fait rien. Sans ligne, elle n'en dit pas non plus,
// mais c'est qu'on ne l'a pas finie.
bool ruleSays(const Json& map, Type t);

// Les images qu'un élément nomme, une fois chacune : la sienne, et celles que lui donnent ses règles.
std::vector<std::string> picturesOf(const Json& item);

}  // namespace fl
