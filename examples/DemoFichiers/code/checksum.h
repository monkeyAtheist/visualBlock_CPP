/* checksum.h : les fonctions d'un fichier C. extern "C" dit au C++ sous quel nom les trouver. */
#ifndef CHECKSUM_H
#define CHECKSUM_H

#ifdef __cplusplus
extern "C" {
#endif

/* La somme de contrôle d'un texte (Fletcher 16). */
unsigned int fletcher16(const char* text);

#ifdef __cplusplus
}
#endif

#endif
