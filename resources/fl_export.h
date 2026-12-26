// fl_export.h — ce dont se servent les fonctions qu'une bibliothèque exporte (bib_<Projet>.cpp) : l'erreur du dernier
// appel, et les copies rendues au programme qui appelle.
//
// Aucune exception ne sort d'une fonction exportée : le programme peut être écrit en C, dans un autre langage, ou par un
// autre compilateur. Et rien de ce que rend la bibliothèque n'est libéré ailleurs qu'en elle : chacun peut avoir son tas.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <new>
#include <string>
#include <vector>

#include "fl_runtime.h"

namespace flrt {

// L'erreur du dernier appel, une par fil d'exécution. Un tampon fixe : rien à construire ni à détruire quand un fil du
// programme commence ou finit, et de la place même quand la mémoire manque.
struct ExportState {
    int32_t code;
    char text[1024];
};

inline ExportState& export_state()
{
    static thread_local ExportState state{};
    return state;
}

inline void export_begin()
{
    ExportState& state = export_state();
    state.code = 0;
    state.text[0] = '\0';
}

// Garde le message, coupé s'il le faut entre deux caractères de l'UTF-8.
inline void export_keep(int32_t code, const char* text)
{
    ExportState& state = export_state();
    std::size_t n = std::strlen(text);
    if (n >= sizeof state.text) {
        n = sizeof state.text - 1;
        while (n > 0 && (static_cast<unsigned char>(text[n]) & 0xC0) == 0x80) --n;
    }
    std::memcpy(state.text, text, n);
    state.text[n] = '\0';
    state.code = code;
}

// Un argument ne convient pas : le VI n'est pas exécuté.
inline int32_t export_refuse(const char* text)
{
    export_keep(-1, text);
    return 2;
}

// À appeler dans un bloc catch : l'erreur en cours, celle d'un bloc ou une exception du C++.
inline int32_t export_caught()
{
    try {
        const Error e = current_error();
        std::string text = e.message.empty() ? "erreur " + std::to_string(e.code) : e.message;
        if (!e.origin.empty()) text += " (" + e.origin + ")";
        export_keep(e.code, text.c_str());
    } catch (...) {
        export_keep(-1, "mémoire insuffisante");
    }
    std::fflush(stdout);
    return 1;
}

// Ce que les blocs ont affiché part maintenant : la DLL peut avoir sa propre sortie standard, que celle du programme ne vide pas.
inline int32_t export_done()
{
    std::fflush(stdout);
    return 0;
}

struct ExportFree {
    void operator()(void* memory) const { std::free(memory); }
};
template <typename T>
using ExportCopy = std::unique_ptr<T, ExportFree>;

inline void* export_memory(std::size_t bytes)
{
    void* memory = std::malloc(bytes > 0 ? bytes : 1);
    if (!memory) throw std::bad_alloc();
    return memory;
}

inline char* export_text(const std::string& s)
{
    char* out = static_cast<char*>(export_memory(s.size() + 1));
    std::memcpy(out, s.c_str(), s.size() + 1);
    return out;
}

// Un tableau de booléens (std::vector<bool>) devient des entiers, un par élément.
template <typename C, typename T>
inline C* export_items(const std::vector<T>& items)
{
    C* out = static_cast<C*>(export_memory(items.size() * sizeof(C)));
    for (std::size_t k = 0; k < items.size(); ++k) out[k] = static_cast<C>(items[k]);
    return out;
}

template <typename T, typename C>
inline std::vector<T> export_vector(const C* items, std::size_t count)
{
    std::vector<T> out(count);
    for (std::size_t k = 0; k < count; ++k) out[k] = static_cast<T>(items[k]);
    return out;
}

}  // namespace flrt
