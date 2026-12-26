/* controle.h : les fonctions d'un fichier C. extern "C" dit au C++ sous quel nom les trouver. */
#ifndef CONTROLE_H
#define CONTROLE_H

#ifdef __cplusplus
extern "C" {
#endif

/* La somme de contrôle d'un texte (Fletcher 16). */
unsigned int fletcher16(const char* texte);

#ifdef __cplusplus
}
#endif

#endif
