// En-tête factice (voir windows.h dans ce dossier).
#pragma once
#include "windows.h"
LPWSTR* CommandLineToArgvW(LPCWSTR, int*);
typedef struct HINSTANCE__* HINSTANCE;
#define SW_SHOWNORMAL 1
HINSTANCE ShellExecuteW(HWND, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR, int);
