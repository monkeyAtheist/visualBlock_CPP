// En-tête factice (voir windows.h dans ce dossier).
#pragma once
#include "windows.h"
LPWSTR* CommandLineToArgvW(LPCWSTR, int*);
typedef struct HINSTANCE__* HINSTANCE;
#define SW_SHOWNORMAL 1
HINSTANCE ShellExecuteW(HWND, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR, int);
// L'image (0.50) : la visionneuse.
#define SEE_MASK_NOASYNC 0x00000100
struct SHELLEXECUTEINFOW {
    DWORD cbSize;
    unsigned long fMask;
    HWND hwnd;
    LPCWSTR lpVerb;
    LPCWSTR lpFile;
    LPCWSTR lpParameters;
    LPCWSTR lpDirectory;
    int nShow;
    HINSTANCE hInstApp;
    void* lpIDList;
    LPCWSTR lpClass;
    void* hkeyClass;
    DWORD dwHotKey;
    HANDLE hIconOrMonitor;
    HANDLE hProcess;
};
BOOL ShellExecuteExW(SHELLEXECUTEINFOW*);
