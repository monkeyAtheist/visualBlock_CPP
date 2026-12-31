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
typedef std::size_t SIZE_T;
typedef SIZE_T* PSIZE_T;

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
#define EXTENDED_STARTUPINFO_PRESENT 0x00080000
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
typedef struct PROC_THREAD_ATTRIBUTE_LIST_* LPPROC_THREAD_ATTRIBUTE_LIST;
struct STARTUPINFOEXW {
    STARTUPINFOW StartupInfo;
    LPPROC_THREAD_ATTRIBUTE_LIST lpAttributeList;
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
BOOL IsProcessInJob(HANDLE, HANDLE, BOOL*);
BOOL InitializeProcThreadAttributeList(LPPROC_THREAD_ATTRIBUTE_LIST, DWORD, DWORD, PSIZE_T);
BOOL UpdateProcThreadAttribute(LPPROC_THREAD_ATTRIBUTE_LIST, DWORD, std::uintptr_t, void*, SIZE_T, void*, PSIZE_T);
void DeleteProcThreadAttributeList(LPPROC_THREAD_ATTRIBUTE_LIST);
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
#define RRF_RT_REG_EXPAND_SZ 0x00000004
#define RRF_NOEXPAND 0x10000000
#define ERROR_SUCCESS 0L
#define ATTACH_PARENT_PROCESS (static_cast<DWORD>(-1))
#define MB_OK 0x00000000L
#define MB_ICONERROR 0x00000010L
#define PROCESS_QUERY_LIMITED_INFORMATION 0x1000
#define STILL_ACTIVE 259
LSTATUS RegGetValueW(HKEY, LPCWSTR, LPCWSTR, DWORD, LPDWORD, void*, LPDWORD);
DWORD ExpandEnvironmentStringsW(LPCWSTR, LPWSTR, DWORD);   // les dossiers de l'utilisateur, pour le navigateur de fichiers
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
// Le port série, VISA chargé à la demande, la liste des ports (la liaison des instruments, 0.30).
#define __stdcall
typedef void* HMODULE;
typedef int (*FARPROC)();
#define MAX_PATH 260
#define GENERIC_WRITE 0x40000000L
#define ERROR_FILE_NOT_FOUND 2L
#define ERROR_ACCESS_DENIED 5L
#define ERROR_NO_MORE_ITEMS 259L
#define KEY_READ 0x20019
#define REG_SZ 1
#define MAXDWORD 0xffffffff
#define PURGE_TXCLEAR 0x0004
#define PURGE_RXCLEAR 0x0008
#define ONESTOPBIT 0
#define TWOSTOPBITS 2
#define NOPARITY 0
#define ODDPARITY 1
#define EVENPARITY 2
#define DTR_CONTROL_DISABLE 0x00
#define DTR_CONTROL_ENABLE 0x01
#define RTS_CONTROL_DISABLE 0x00
#define RTS_CONTROL_ENABLE 0x01
#define RTS_CONTROL_HANDSHAKE 0x02
struct DCB {
    DWORD DCBlength;
    DWORD BaudRate;
    DWORD fBinary : 1;
    DWORD fParity : 1;
    DWORD fOutxCtsFlow : 1;
    DWORD fOutxDsrFlow : 1;
    DWORD fDtrControl : 2;
    DWORD fDsrSensitivity : 1;
    DWORD fTXContinueOnXoff : 1;
    DWORD fOutX : 1;
    DWORD fInX : 1;
    DWORD fErrorChar : 1;
    DWORD fNull : 1;
    DWORD fRtsControl : 2;
    DWORD fAbortOnError : 1;
    DWORD fDummy2 : 17;
    WORD wReserved, XonLim, XoffLim;
    BYTE ByteSize, Parity, StopBits;
    char XonChar, XoffChar, ErrorChar, EofChar, EvtChar;
    WORD wReserved1;
};
struct COMMTIMEOUTS {
    DWORD ReadIntervalTimeout, ReadTotalTimeoutMultiplier, ReadTotalTimeoutConstant, WriteTotalTimeoutMultiplier, WriteTotalTimeoutConstant;
};
HANDLE CreateFileA(LPCSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
BOOL GetCommState(HANDLE, DCB*);
BOOL SetCommState(HANDLE, DCB*);
BOOL SetCommTimeouts(HANDLE, COMMTIMEOUTS*);
BOOL PurgeComm(HANDLE, DWORD);
HMODULE LoadLibraryW(LPCWSTR);
FARPROC GetProcAddress(HMODULE, LPCSTR);
BOOL FreeLibrary(HMODULE);
UINT GetSystemDirectoryW(LPWSTR, UINT);
LONG RegOpenKeyExA(HKEY, LPCSTR, DWORD, DWORD, HKEY*);
LONG RegEnumValueA(HKEY, DWORD, LPSTR, LPDWORD, LPDWORD, LPDWORD, LPBYTE, LPDWORD);
LONG RegCloseKey(HKEY);

// La liaison générique (0.35) : opérations « overlapped », pipes nommés, lignes du port série, programmes
// lancés par leurs pipes.
typedef unsigned long long ULONGLONG;
struct OVERLAPPED {
    std::uintptr_t Internal, InternalHigh;
    DWORD Offset, OffsetHigh;
    HANDLE hEvent;
};
struct COMSTAT {
    DWORD fCtsHold : 1;
    DWORD fDsrHold : 1;
    DWORD fRlsdHold : 1;
    DWORD fXoffHold : 1;
    DWORD fXoffSent : 1;
    DWORD fEof : 1;
    DWORD fTxim : 1;
    DWORD fReserved : 25;
    DWORD cbInQue, cbOutQue;
};
struct CRITICAL_SECTION {
    void* DebugInfo;
    LONG LockCount, RecursionCount;
    HANDLE OwningThread, LockSemaphore;
    std::uintptr_t SpinCount;
};
#define ERROR_PATH_NOT_FOUND 3L
#define ERROR_HANDLE_EOF 38L
#define ERROR_BROKEN_PIPE 109L
#define ERROR_PIPE_BUSY 231L
#define ERROR_NO_DATA 232L
#define ERROR_PIPE_NOT_CONNECTED 233L
#define ERROR_DIRECTORY 267L
#define ERROR_PIPE_CONNECTED 535L
#define ERROR_OPERATION_ABORTED 995L
#define ERROR_IO_PENDING 997L
#define WAIT_OBJECT_0 0x00000000L
#define WAIT_TIMEOUT 258L
#define FILE_FLAG_OVERLAPPED 0x40000000
#define FILE_FLAG_FIRST_PIPE_INSTANCE 0x00080000
#define SECURITY_SQOS_PRESENT 0x00100000
#define SECURITY_IDENTIFICATION 0x00010000
#define PIPE_ACCESS_INBOUND 0x00000001
#define PIPE_ACCESS_OUTBOUND 0x00000002
#define PIPE_ACCESS_DUPLEX 0x00000003
#define PIPE_TYPE_BYTE 0x00000000
#define PIPE_READMODE_BYTE 0x00000000
#define PIPE_WAIT 0x00000000
#define PIPE_UNLIMITED_INSTANCES 255
#define STD_OUTPUT_HANDLE (static_cast<DWORD>(-11))
#define STD_ERROR_HANDLE (static_cast<DWORD>(-12))
#define FILE_TYPE_DISK 0x0001
#define FILE_TYPE_PIPE 0x0003
#define SETRTS 3
#define CLRRTS 4
#define SETDTR 5
#define CLRDTR 6
#define MS_CTS_ON 0x0010
#define MS_DSR_ON 0x0020
#define MS_RING_ON 0x0040
#define MS_RLSD_ON 0x0080
ULONGLONG GetTickCount64();
void Sleep(DWORD);
HANDLE GetStdHandle(DWORD);
DWORD GetFileType(HANDLE);
HANDLE CreateEventW(LPSECURITY_ATTRIBUTES, BOOL, BOOL, LPCWSTR);
BOOL ResetEvent(HANDLE);
BOOL SetEvent(HANDLE);
BOOL GetOverlappedResult(HANDLE, OVERLAPPED*, LPDWORD, BOOL);
BOOL CancelIoEx(HANDLE, OVERLAPPED*);
BOOL PeekNamedPipe(HANDLE, LPVOID, DWORD, LPDWORD, LPDWORD, LPDWORD);
HANDLE CreateNamedPipeW(LPCWSTR, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, LPSECURITY_ATTRIBUTES);
BOOL ConnectNamedPipe(HANDLE, OVERLAPPED*);
BOOL WaitNamedPipeW(LPCWSTR, DWORD);
void InitializeCriticalSection(CRITICAL_SECTION*);
void EnterCriticalSection(CRITICAL_SECTION*);
void LeaveCriticalSection(CRITICAL_SECTION*);
BOOL ClearCommError(HANDLE, LPDWORD, COMSTAT*);
BOOL SetupComm(HANDLE, DWORD, DWORD);
BOOL EscapeCommFunction(HANDLE, DWORD);
BOOL GetCommModemStatus(HANDLE, LPDWORD);
BOOL SetCommBreak(HANDLE);
BOOL ClearCommBreak(HANDLE);

// La 0.36 : programmes lancés sans interpréteur (bloc d'environnement trié, sortie d'erreur dans un fichier).
typedef unsigned long ULONG;
#define FILE_APPEND_DATA 0x0004
#define FILE_SHARE_DELETE 0x00000004
#define OPEN_ALWAYS 4
#define CREATE_ALWAYS 2
#define MOVEFILE_REPLACE_EXISTING 1
#define FILE_ATTRIBUTE_NORMAL 0x00000080
#define CSTR_LESS_THAN 1
#define CSTR_EQUAL 2
#define CSTR_GREATER_THAN 3
int CompareStringOrdinal(LPCWSTR, int, LPCWSTR, int, BOOL);

// La famille Système (0.48) : ce PC, l'écran, le clavier, la souris, les fenêtres, la saisie simulée.
#define WINAPI __stdcall
#ifndef CALLBACK
#define CALLBACK __stdcall
#endif
typedef short SHORT;
typedef unsigned short USHORT;
typedef std::uintptr_t DWORD_PTR;
typedef DWORD_PTR* PDWORD_PTR;
typedef std::uintptr_t ULONG_PTR;
typedef std::uintptr_t UINT_PTR;
typedef std::intptr_t LONG_PTR;
typedef UINT_PTR WPARAM;
typedef LONG_PTR LPARAM;
typedef LONG_PTR LRESULT;
typedef DWORD* PDWORD;
typedef unsigned long long DWORDLONG;
struct POINT { LONG x, y; };
typedef POINT* LPPOINT;
struct RECT { LONG left, top, right, bottom; };
typedef RECT* LPRECT;
struct ULARGE_INTEGER { ULONGLONG QuadPart; };   // le vrai est une union ; seul QuadPart sert
typedef ULARGE_INTEGER* PULARGE_INTEGER;
struct MOUSEINPUT {
    LONG dx, dy;
    DWORD mouseData, dwFlags, time;
    ULONG_PTR dwExtraInfo;
};
struct KEYBDINPUT {
    WORD wVk, wScan;
    DWORD dwFlags, time;
    ULONG_PTR dwExtraInfo;
};
struct HARDWAREINPUT {
    DWORD uMsg;
    WORD wParamL, wParamH;
};
struct INPUT {
    DWORD type;
    union {
        MOUSEINPUT mi;
        KEYBDINPUT ki;
        HARDWAREINPUT hi;
    };
};
typedef INPUT* LPINPUT;
struct MEMORYSTATUSEX {
    DWORD dwLength, dwMemoryLoad;
    DWORDLONG ullTotalPhys, ullAvailPhys, ullTotalPageFile, ullAvailPageFile, ullTotalVirtual, ullAvailVirtual, ullAvailExtendedVirtual;
};
struct SYSTEM_POWER_STATUS {
    BYTE ACLineStatus, BatteryFlag, BatteryLifePercent, SystemStatusFlag;
    DWORD BatteryLifeTime, BatteryFullLifeTime;
};
struct SYSTEM_INFO {   // le vrai commence par une union (dwOemId) ; seuls ces champs servent
    WORD wProcessorArchitecture, wReserved;
    DWORD dwPageSize;
    LPVOID lpMinimumApplicationAddress, lpMaximumApplicationAddress;
    DWORD_PTR dwActiveProcessorMask;
    DWORD dwNumberOfProcessors, dwProcessorType, dwAllocationGranularity;
    WORD wProcessorLevel, wProcessorRevision;
};
enum COMPUTER_NAME_FORMAT { ComputerNameNetBIOS, ComputerNameDnsHostname, ComputerNameDnsDomain, ComputerNameDnsFullyQualified };
typedef BOOL(CALLBACK* WNDENUMPROC)(HWND, LPARAM);
#define SM_CXSCREEN 0
#define SM_CYSCREEN 1
#define SM_SWAPBUTTON 23
#define SM_CMONITORS 80
#define INPUT_MOUSE 0
#define INPUT_KEYBOARD 1
#define KEYEVENTF_EXTENDEDKEY 0x0001
#define KEYEVENTF_KEYUP 0x0002
#define KEYEVENTF_UNICODE 0x0004
#define MOUSEEVENTF_LEFTDOWN 0x0002
#define MOUSEEVENTF_LEFTUP 0x0004
#define MOUSEEVENTF_RIGHTDOWN 0x0008
#define MOUSEEVENTF_RIGHTUP 0x0010
#define MOUSEEVENTF_MIDDLEDOWN 0x0020
#define MOUSEEVENTF_MIDDLEUP 0x0040
#define MOUSEEVENTF_WHEEL 0x0800
#define WHEEL_DELTA 120
#define MAPVK_VK_TO_VSC 0
#define MAPVK_VK_TO_CHAR 2
#define SW_HIDE 0
#define SW_SHOWNORMAL 1
#define SW_MAXIMIZE 3
#define SW_SHOW 5
#define SW_MINIMIZE 6
#define SW_RESTORE 9
#define GW_OWNER 4
#define SWP_NOSIZE 0x0001
#define SWP_NOMOVE 0x0002
#define SWP_NOZORDER 0x0004
#define SWP_NOACTIVATE 0x0010
#define SWP_ASYNCWINDOWPOS 0x4000
#define HWND_TOPMOST reinterpret_cast<HWND>(static_cast<LONG_PTR>(-1))
#define HWND_NOTOPMOST reinterpret_cast<HWND>(static_cast<LONG_PTR>(-2))
#define GWL_EXSTYLE (-20)
#define WS_EX_TOPMOST 0x00000008L
#define WS_EX_TOOLWINDOW 0x00000080L
#define WM_SETTEXT 0x000C
#define WM_CLOSE 0x0010
#define SMTO_ABORTIFHUNG 0x0002
int GetSystemMetrics(int);
BOOL GetCursorPos(LPPOINT);
BOOL SetCursorPos(int, int);
SHORT GetAsyncKeyState(int);
UINT SendInput(UINT, LPINPUT, int);
UINT MapVirtualKeyW(UINT, UINT);
SHORT VkKeyScanW(WCHAR);
BOOL EnumWindows(WNDENUMPROC, LPARAM);
int GetWindowTextLengthW(HWND);
int GetWindowTextW(HWND, LPWSTR, int);
int GetClassNameW(HWND, LPWSTR, int);
BOOL IsWindowVisible(HWND);
BOOL IsWindow(HWND);
BOOL IsIconic(HWND);
BOOL IsZoomed(HWND);
LONG GetWindowLongW(HWND, int);
HWND GetForegroundWindow();
BOOL SetForegroundWindow(HWND);
BOOL BringWindowToTop(HWND);
BOOL ShowWindowAsync(HWND, int);
BOOL SetWindowPos(HWND, HWND, int, int, int, int, UINT);
BOOL GetWindowRect(HWND, LPRECT);
BOOL PostMessageW(HWND, UINT, WPARAM, LPARAM);
LRESULT SendMessageTimeoutW(HWND, UINT, WPARAM, LPARAM, UINT, UINT, PDWORD_PTR);
DWORD GetWindowThreadProcessId(HWND, LPDWORD);
DWORD GetProcessId(HANDLE);
HWND GetWindow(HWND, UINT);
BOOL QueryFullProcessImageNameW(HANDLE, DWORD, LPWSTR, PDWORD);
BOOL AttachThreadInput(DWORD, DWORD, BOOL);
DWORD GetCurrentThreadId();
HANDLE GetCurrentProcess();
HMODULE GetModuleHandleW(LPCWSTR);
BOOL SetProcessDPIAware();
BOOL GetComputerNameExW(COMPUTER_NAME_FORMAT, LPWSTR, LPDWORD);
BOOL GetUserNameW(LPWSTR, LPDWORD);
BOOL GlobalMemoryStatusEx(MEMORYSTATUSEX*);
BOOL GetSystemPowerStatus(SYSTEM_POWER_STATUS*);
void GetNativeSystemInfo(SYSTEM_INFO*);
BOOL GetDiskFreeSpaceExW(LPCWSTR, PULARGE_INTEGER, PULARGE_INTEGER, PULARGE_INTEGER);

// Les bibliothèques (0.49) : dll_transport.cpp.
#define CP_ACP 0
#define LOAD_WITH_ALTERED_SEARCH_PATH 0x00000008
#define SEM_FAILCRITICALERRORS 0x0001
#define SEM_NOOPENFILEERRORBOX 0x8000
#define FORMAT_MESSAGE_IGNORE_INSERTS 0x00000200
#define FORMAT_MESSAGE_FROM_SYSTEM 0x00001000
#define INVALID_FILE_ATTRIBUTES (static_cast<DWORD>(-1))
#define FILE_ATTRIBUTE_DIRECTORY 0x00000010
#define FILE_ATTRIBUTE_HIDDEN 0x00000002
#define FILE_ATTRIBUTE_SYSTEM 0x00000004
#define FILE_ATTRIBUTE_REPARSE_POINT 0x00000400
HMODULE LoadLibraryExW(LPCWSTR, HANDLE, DWORD);
UINT SetErrorMode(UINT);
DWORD FormatMessageW(DWORD, const void*, DWORD, DWORD, LPWSTR, DWORD, void*);
DWORD GetModuleFileNameW(HMODULE, LPWSTR, DWORD);
DWORD GetFileAttributesW(LPCWSTR);
BOOL CreateDirectoryW(LPCWSTR, LPSECURITY_ATTRIBUTES);   // la fenêtre d'un programme à IHM (0.61) : le dossier de son profil
BOOL MoveFileExW(LPCWSTR, LPCWSTR, DWORD);               // … et ce qui y est réglé d'avance
BOOL DeleteFileW(LPCWSTR);
DWORD GetFullPathNameW(LPCWSTR, DWORD, LPWSTR, LPWSTR*);

// L'image (0.50) : image_transport.cpp (la capture de l'écran, d'une fenêtre ; gdi32).
typedef struct HDC__* HDC;
typedef struct HBITMAP__* HBITMAP;
typedef void* HGDIOBJ;
#define SM_XVIRTUALSCREEN 76
#define SM_YVIRTUALSCREEN 77
#define SM_CXVIRTUALSCREEN 78
#define SM_CYVIRTUALSCREEN 79
#define SRCCOPY 0x00CC0020
#define CAPTUREBLT 0x40000000
#define BI_RGB 0L
#define DIB_RGB_COLORS 0
#define ERROR_NO_ASSOCIATION 1155L
#define ERROR_CANCELLED 1223L
struct BITMAPINFOHEADER {
    DWORD biSize;
    LONG biWidth;
    LONG biHeight;
    WORD biPlanes;
    WORD biBitCount;
    DWORD biCompression;
    DWORD biSizeImage;
    LONG biXPelsPerMeter;
    LONG biYPelsPerMeter;
    DWORD biClrUsed;
    DWORD biClrImportant;
};
struct RGBQUAD { BYTE rgbBlue, rgbGreen, rgbRed, rgbReserved; };
struct BITMAPINFO {
    BITMAPINFOHEADER bmiHeader;
    RGBQUAD bmiColors[1];
};
typedef BITMAPINFO* LPBITMAPINFO;
HDC GetDC(HWND);
int ReleaseDC(HWND, HDC);
HDC CreateCompatibleDC(HDC);
HBITMAP CreateCompatibleBitmap(HDC, int, int);
HGDIOBJ SelectObject(HDC, HGDIOBJ);
BOOL DeleteObject(HGDIOBJ);
BOOL DeleteDC(HDC);
BOOL BitBlt(HDC, int, int, int, int, HDC, int, int, DWORD);
int GetDIBits(HDC, HBITMAP, UINT, UINT, LPVOID, LPBITMAPINFO, UINT);
BOOL PrintWindow(HWND, HDC, UINT);

// Le Wi-Fi (0.53) : wifi_transport.cpp (l'âge d'un réseau vu, en FILETIME).
struct FILETIME {
    DWORD dwLowDateTime;
    DWORD dwHighDateTime;
};
void GetSystemTimeAsFileTime(FILETIME*);

// Le Bluetooth (0.54) : bluetooth_transport.cpp (l'écoute BLE sur un fil à elle).
typedef DWORD(WINAPI* LPTHREAD_START_ROUTINE)(LPVOID);
HANDLE CreateThread(LPSECURITY_ATTRIBUTES, std::size_t, LPTHREAD_START_ROUTINE, LPVOID, DWORD, LPDWORD);
void DeleteCriticalSection(CRITICAL_SECTION*);

// Le disque d'une IHM (après la 0.62) : disk_transport.cpp (ce que contient un dossier).
#define ERROR_INVALID_NAME 123L
#define FIND_FIRST_EX_LARGE_FETCH 0x00000002
enum FINDEX_INFO_LEVELS { FindExInfoStandard, FindExInfoBasic, FindExInfoMaxInfoLevel };
enum FINDEX_SEARCH_OPS { FindExSearchNameMatch, FindExSearchLimitToDirectories, FindExSearchLimitToDevices, FindExSearchMaxSearchOp };
struct WIN32_FIND_DATAW {
    DWORD dwFileAttributes;
    FILETIME ftCreationTime, ftLastAccessTime, ftLastWriteTime;
    DWORD nFileSizeHigh, nFileSizeLow, dwReserved0, dwReserved1;
    WCHAR cFileName[MAX_PATH];
    WCHAR cAlternateFileName[14];
};
HANDLE FindFirstFileExW(LPCWSTR, FINDEX_INFO_LEVELS, LPVOID, FINDEX_SEARCH_OPS, LPVOID, DWORD);
BOOL FindNextFileW(HANDLE, WIN32_FIND_DATAW*);
BOOL FindClose(HANDLE);

#include "macros_hostiles.h"
