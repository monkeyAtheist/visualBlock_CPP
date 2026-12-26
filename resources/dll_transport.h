// dll_transport.h — ce que les bibliothèques (DLL) des programmes générés demandent au système (0.49) : charger une DLL,
// y trouver une fonction, la décharger, et les conversions de chaînes qui vont avec. Sous Windows : LoadLibraryW,
// GetProcAddress, FreeLibrary (kernel32) ; ailleurs : dlopen, dlsym, dlclose (libdl). Écrit dans dll_transport.cpp, qui
// seul inclut <windows.h> ; fl_dll.h s'en sert.
#pragma once

#include <cstddef>
#include <string>

namespace fl {
namespace dll {

// Ce qu'un chargement a donné : la poignée, ou la raison de l'échec en français (code : celui du système).
struct Opened {
    void* handle = nullptr;
    int code = 0;
    std::string reason;
};

// Charge la DLL de ce chemin (UTF-8). Un nom sans dossier se cherche comme le système le fait.
Opened open(const std::string& path);
// L'adresse d'une fonction exportée ; nullptr si la DLL n'en a pas sous ce nom.
void* symbol(void* handle, const char* name);
void close(void* handle);
// Le chemin complet d'une DLL chargée ; vide si le système ne le dit pas.
std::string module_path(void* handle, const std::string& fallback);
// Le dossier de l'exécutable, sans séparateur final ; vide s'il est inconnu.
std::string exe_dir();
bool is_absolute(const std::string& path);
bool has_folder(const std::string& path);   // un séparateur de dossiers
bool exists(const std::string& path);

// Chaînes : UTF-8 vers les caractères larges du système (UTF-16 sous Windows, UTF-32 ailleurs), et retour ; UTF-8 vers
// la page de codes de Windows (ANSI), et retour (ailleurs : rien ne change).
std::wstring widen(const std::string& utf8);
std::string narrow(const wchar_t* text, std::size_t length);
std::string to_ansi(const std::string& utf8);
std::string from_ansi(const std::string& ansi);

int last_error();                       // GetLastError(), ou errno : à lire tout de suite après l'appel
std::string error_text(int code);       // ce que le système en dit, sans point final
const char* architecture();             // « x64 », « ARM64 », « x86 (32 bits) »…
const char* system_name();              // « Windows », « Linux », « macOS »

}  // namespace dll
}  // namespace fl
