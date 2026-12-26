// stdio_win.h — ce que le <stdio.h> de Windows déclare en plus de celui de Linux : l'ouverture d'un chemin large et les
// positions de 64 bits. Inclus (-include) quand video_avi.cpp se compile pour Windows sous Linux (0.51).
#pragma once

#include <cstdio>

std::FILE* _wfopen(const wchar_t*, const wchar_t*);
int _fseeki64(std::FILE*, long long, int);
long long _ftelli64(std::FILE*);
