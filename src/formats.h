// formats.h — formats à la manière de printf et de scanf (0.24), ceux des nœuds « Formater »,
// « Afficher selon un format » et « Lire selon un format ». Le format est une propriété du nœud : ses
// conversions en font les broches, chacune de son type, et l'analyse refuse ce que le C ne garantit pas.
//
//   Formater (printf) : %[drapeaux][largeur][.précision]conversion
//     drapeaux - + espace # 0 ; conversions d i u o x X (entier), f F e E g G a A (flottant),
//     s (chaîne), c (un caractère, d'après son code), %% (le signe %).
//   Lire (scanf) : %[*][largeur]conversion
//     * lit sans ranger ; conversions d i u o x X (entier), f F e E g G a A (flottant),
//     s (un mot), c (des caractères, un par défaut), [jeu] et [^jeu] (des caractères du jeu, ou hors
//     du jeu), %% (le signe %). Une espace du format saute toutes les espaces du texte.
//
// Les modificateurs de longueur (h, hh, l, ll, L, z, j, t) sont admis et retirés : un entier est un
// int32_t, un flottant un double. Refusés : %n, %p, la largeur ou la précision « * ». Le texte saisi
// peut écrire \n, \t, \r, \\ et \" : ils deviennent le caractère qu'ils désignent.
#pragma once

#include <string>
#include <vector>

#include "blocks.h"

namespace fl {

struct FormatConv {
    std::string spec;      // la conversion telle qu'écrite : « %.2f », « %5d », « %[^,] »
    std::string written;   // telle que le runtime la reçoit : sans modificateur de longueur ; %c y devient %s
    char letter = 0;       // la lettre de conversion : d, f, s, c, [ …
    Type type = Type::Unknown;   // le type de la broche : entier, flottant ou chaîne
    bool assign = true;    // lecture : « %*d » se lit sans être rangé, et n'a pas de broche
};

struct ParsedFormat {
    std::string text;              // le format tel que le runtime le reçoit, échappements traduits
    std::vector<FormatConv> convs; // ses conversions, dans l'ordre
};

// Le texte saisi, ses séquences d'échappement (\n, \t, \r, \\, \") traduites ; une autre garde sa barre.
std::string unescapeFormat(const std::string& raw);

// Analyse un format d'écriture (scan faux) ou de lecture (scan vrai). Faux, avec la raison dans err,
// s'il n'est pas valable.
bool parseFormat(const std::string& raw, bool scan, ParsedFormat& out, std::string& err);

}  // namespace fl
