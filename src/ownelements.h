// Les éléments d'IHM que l'utilisateur compose et garde : « Mes éléments », dans la palette du designer. Ils sont au workspace,
// comme ses profils d'instruments : ses projets s'en servent tous. Un fichier par élément, <workspace>/.elements/<nom>.json, que
// l'on peut copier ailleurs tel quel :
//
//   { "format": "filaire-element", "view": 14, "key": "k7fq0z2m", "name": "Voie", "what": "Un afficheur et son voyant", "w": 240, "h": 120,
//     "values": [{ "id": "debit", "name": "Débit", "type": "f64", "role": "indicator" }],
//     "items": [{ "id": "afficheur1", "kind": "field", "var": "debit", "role": "indicator", "x": 10, "y": 10 }],
//     "images": { "logo.png": "<base64>" } }
//
// « items » : des éléments d'une vue (view.h), dont la place se compte du coin de celui-ci ; ce que l'un d'eux montre (« var »,
// « more ») est l'une de ses valeurs, qui prend une variable du projet une fois l'élément posé. « view » : le format de vue
// qu'ils demandent. « images » : celles de ses décors, qui le suivent dans le dossier de la vue où on le pose. « key », que
// l'éditeur tire au sort en le créant, le désigne même s'il change de nom : c'est à elle qu'un élément posé retrouve son modèle.
//
// Un fichier qui ne se lit pas est nommé, et n'est jamais récrit. Un refus est une JsonError.
#pragma once

#include <string>

#include "json.h"
#include "util.h"

namespace fl {

// Leur dossier, et le fichier de l'un d'eux.
fs::path ownElementsDir(const fs::path& workspace);
fs::path ownElementFile(const fs::path& workspace, const std::string& name);

// Tous : { "elements": [l'élément, "images" réduites à leurs tailles ({ nom: octets }), "digest": son empreinte], "dir": leur
// dossier, "problems": [pourquoi un fichier ne se lit pas] }.
Json ownElements(const fs::path& workspace);

// L'un d'eux, entier : { "element": …, "digest": … }.
Json ownElement(const fs::path& workspace, const std::string& name);

// Garde un élément, et rend ce qu'ownElement en dirait. was : le nom de celui qu'il remplace ; vide, c'en est un nouveau.
// digest : l'empreinte de ce qu'il remplace, si on la connaît — conflict dit que le fichier a changé depuis.
Json saveOwnElement(const fs::path& workspace, const Json& element, const std::string& was, const std::string& digest, bool& conflict);

}  // namespace fl
