// Ce que <windows.h> définit de plus gênant, pour vérifier que le runtime et le code généré y résistent.
//
// Un bloc C++ d'un projet peut inclure <windows.h> (liaison série, carte d'acquisition…), et cette
// inclusion précède alors celle de fl_runtime.h dans le fichier généré. Or <windows.h> définit comme
// des macros des mots tout à fait ordinaires : écrire std::min(a, b) ou nommer une variable « far »
// après lui ne compile plus. Les tests incluent donc ce fichier avant notre code (strict(), dans
// test_arrays.py, et le banc cadence_sim.cpp) : tout ce qui s'y heurterait se voit ici, sous Linux.
//
// La bibliothèque standard de MSVC résiste à ces macros ; celle de g++ non, mais elle s'en protège
// sous MinGW (NOMINMAX). Ce fichier se lit donc après les en-têtes standard, jamais avant.
#pragma once

#ifndef NOMINMAX   // comme le vrai : qui définit NOMINMAX avant l'inclusion échappe à ces deux-là
#define min(a, b) (((a) < (b)) ? (a) : (b))
#define max(a, b) (((a) > (b)) ? (a) : (b))
#endif
#define far
#define near
#define FAR
#define NEAR
#define pascal
#define cdecl
#define small char
#define hyper long long
#define interface struct
#define IN
#define OUT
#define OPTIONAL
#define CONST const
#define VOID void
#ifndef TRUE
#define TRUE 1
#endif
#ifndef FALSE
#define FALSE 0
#endif
#define ERROR 0
#define NO_ERROR 0L
#define DELETE (0x00010000L)
#define STRICT 1
#define THIS void
#ifndef INFINITE
#define INFINITE 0xFFFFFFFF
#endif
#define Yield()
#define GetObject GetObjectA
#define GetMessage GetMessageA
#define SendMessage SendMessageA
#define CreateFile CreateFileA
#define DeleteFile DeleteFileA
#define CopyFile CopyFileA
#define MoveFile MoveFileA
#define LoadString LoadStringA
#define DrawText DrawTextA
#define GetCurrentTime() GetTickCount()
