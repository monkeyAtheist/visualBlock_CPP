// En-tête factice : permet de contrôler sous Linux la syntaxe et les types des branches Windows
// de l'outil (g++ -fsyntax-only -DFL_FAKE_WINDOWS -I tests/winstub). Ne sert jamais à produire
// un exécutable. Les signatures reprennent celles de l'API Win32 utilisées par Filaire.
#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <cwchar>

typedef void* HANDLE;
typedef void* HLOCAL;
typedef void* LPVOID;
typedef unsigned long DWORD;
typedef DWORD* LPDWORD;
typedef int BOOL;
typedef BOOL* LPBOOL;
typedef unsigned int UINT;
typedef unsigned short WORD;
typedef unsigned char BYTE;
typedef BYTE* LPBYTE;
typedef wchar_t WCHAR;
typedef wchar_t* LPWSTR;
typedef wchar_t* LPWCH;
typedef const wchar_t* LPCWSTR;
typedef char* LPSTR;
typedef const char* LPCSTR;
typedef const char* LPCCH;

#define TRUE 1
#define FALSE 0
#define INVALID_HANDLE_VALUE (reinterpret_cast<HANDLE>(static_cast<long long>(-1)))
#define CP_UTF8 65001
#define INFINITE 0xFFFFFFFF
#define HANDLE_FLAG_INHERIT 0x00000001
#define GENERIC_READ 0x80000000L
#define FILE_SHARE_READ 0x00000001
#define FILE_SHARE_WRITE 0x00000002
#define OPEN_EXISTING 3
#define STARTF_USESTDHANDLES 0x00000100
#define CREATE_NO_WINDOW 0x08000000
#define CREATE_SUSPENDED 0x00000004
#define CREATE_UNICODE_ENVIRONMENT 0x00000400
#define ZeroMemory(p, n) std::memset((p), 0, (n))

struct SECURITY_ATTRIBUTES {
    DWORD nLength;
    LPVOID lpSecurityDescriptor;
    BOOL bInheritHandle;
};
typedef SECURITY_ATTRIBUTES* LPSECURITY_ATTRIBUTES;

struct STARTUPINFOW {
    DWORD cb;
    LPWSTR lpReserved, lpDesktop, lpTitle;
    DWORD dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags;
    WORD wShowWindow, cbReserved2;
    LPBYTE lpReserved2;
    HANDLE hStdInput, hStdOutput, hStdError;
};
struct PROCESS_INFORMATION {
    HANDLE hProcess, hThread;
    DWORD dwProcessId, dwThreadId;
};
struct OVERLAPPED;

int MultiByteToWideChar(UINT, DWORD, LPCCH, int, LPWSTR, int);
int WideCharToMultiByte(UINT, DWORD, LPCWSTR, int, LPSTR, int, LPCCH, LPBOOL);
DWORD GetEnvironmentVariableW(LPCWSTR, LPWSTR, DWORD);
DWORD GetShortPathNameW(LPCWSTR, LPWSTR, DWORD);
LPWCH GetEnvironmentStringsW();
BOOL FreeEnvironmentStringsW(LPWCH);
BOOL CreatePipe(HANDLE*, HANDLE*, LPSECURITY_ATTRIBUTES, DWORD);
BOOL SetHandleInformation(HANDLE, DWORD, DWORD);
HANDLE CreateFileW(LPCWSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
BOOL CreateProcessW(LPCWSTR, LPWSTR, LPSECURITY_ATTRIBUTES, LPSECURITY_ATTRIBUTES, BOOL, DWORD, LPVOID, LPCWSTR,
                    STARTUPINFOW*, PROCESS_INFORMATION*);
DWORD GetLastError();
BOOL CloseHandle(HANDLE);
HANDLE CreateJobObjectW(LPSECURITY_ATTRIBUTES, LPCWSTR);
BOOL AssignProcessToJobObject(HANDLE, HANDLE);
struct JOBOBJECT_BASIC_LIMIT_INFORMATION { DWORD LimitFlags; };
struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION { JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation; };
enum JOBOBJECTINFOCLASS { JobObjectExtendedLimitInformation = 9 };
#define JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE 0x00002000
BOOL SetInformationJobObject(HANDLE, JOBOBJECTINFOCLASS, void*, DWORD);
BOOL TerminateJobObject(HANDLE, UINT);
BOOL TerminateProcess(HANDLE, UINT);
DWORD ResumeThread(HANDLE);
BOOL ReadFile(HANDLE, LPVOID, DWORD, LPDWORD, OVERLAPPED*);
BOOL WriteFile(HANDLE, const void*, DWORD, LPDWORD, OVERLAPPED*);
DWORD WaitForSingleObject(HANDLE, DWORD);
BOOL GetExitCodeProcess(HANDLE, LPDWORD);
BOOL SetConsoleOutputCP(UINT);
LPWSTR GetCommandLineW();
HLOCAL LocalFree(HLOCAL);
DWORD GetLogicalDrives();

// Fenêtre d'application et console (0.13).
typedef void* HWND;
typedef long LONG;
typedef LONG LSTATUS;
typedef struct HKEY__* HKEY;
#define HKEY_CURRENT_USER (reinterpret_cast<HKEY>(static_cast<long long>(0x80000001)))
#define HKEY_LOCAL_MACHINE (reinterpret_cast<HKEY>(static_cast<long long>(0x80000002)))
#define RRF_RT_REG_SZ 0x00000002
#define ERROR_SUCCESS 0L
#define ATTACH_PARENT_PROCESS (static_cast<DWORD>(-1))
#define MB_OK 0x00000000L
#define MB_ICONERROR 0x00000010L
#define PROCESS_QUERY_LIMITED_INFORMATION 0x1000
#define STILL_ACTIVE 259
LSTATUS RegGetValueW(HKEY, LPCWSTR, LPCWSTR, DWORD, LPDWORD, void*, LPDWORD);
HWND GetConsoleWindow();
BOOL AttachConsole(DWORD);
int MessageBoxW(HWND, LPCWSTR, LPCWSTR, UINT);
HANDLE OpenProcess(DWORD, BOOL, DWORD);
DWORD GetCurrentProcessId();
#include <cstdio>
std::FILE* _wfreopen(const wchar_t*, const wchar_t*, std::FILE*);
std::FILE* _wfopen(const wchar_t*, const wchar_t*);

// Le vrai <windows.h> fait aussi des macros de mots ordinaires (far, near, ERROR, DELETE…) : les sources de
// l'outil sont lus avec elles, pour que rien ne s'y heurte.
#include "macros_hostiles.h"
