#pragma once

namespace affichage {

/// Dit à la console de Windows que les textes du programme sont en UTF-8, comme ses sources : sans cela, elle écrit les
/// accents de travers quand on le lance hors de Filaire. Ailleurs, il n'y a rien à dire.
void enUtf8();

}  // namespace affichage
