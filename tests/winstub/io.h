// io.h — ce que <io.h> et <fcntl.h> de Windows déclarent et dont l'outil se sert (0.61) : le mode, texte ou binaire, d'un
// flux déjà ouvert. Sert aux contrôles statiques des branches Windows, compilées sous Linux (-DFL_FAKE_WINDOWS).
#pragma once

#include <cstdio>

#ifndef _O_BINARY
#define _O_BINARY 0x8000
#endif

int _setmode(int, int);
int _fileno(std::FILE*);
