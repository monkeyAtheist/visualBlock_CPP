// fl_system.h — le système dans les programmes générés par Filaire (famille Système, 0.48) : ce PC, son écran, son
// clavier, sa souris, ses fenêtres, et le clavier et la souris simulés pour d'autres programmes. En-tête copié dans
// build/gen, avec system_transport.{h,cpp}, quand un VI du projet s'en sert.
//
// Une fenêtre est une poignée, que ses copies partagent : elles désignent la même fenêtre, tant qu'elle existe. Elle
// est vide tant qu'un bloc ne l'a pas trouvée, et se souvient du titre qu'avait la fenêtre quand il l'a trouvée, pour
// la nommer dans un message.
//
// Les erreurs ont le code −13 (kSystemError) : hors de Windows, l'écran, le clavier, la souris, les fenêtres et la
// simulation ; une touche inconnue ; aucune fenêtre, ou une fenêtre fermée, là où il en faut une.
//
// Les attentes (« Attendre une touche », « Attendre une fenêtre », « Fermer la fenêtre », « Taper un texte » avec une
// pause) regardent toutes les 10 ms (les touches) ou les 50 ms (les fenêtres) ; dans une tâche priée de s'arrêter,
// elles tournent court, comme si leur délai avait passé.
#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <string>
#include <vector>

#include "fl_runtime.h"
#include "system_transport.h"

namespace flrt {

// Code des erreurs du système.
constexpr int32_t kSystemError = -13;

class Window {
public:
    std::uint64_t handle = 0;   // la poignée de Windows ; 0 : aucune fenêtre
    std::string title;          // son titre quand un bloc l'a trouvée
};

inline std::string to_string(const Window& w)
{
    if (w.handle == 0) return "aucune fenêtre";
    return w.title.empty() ? std::string("fenêtre sans titre") : "fenêtre « " + w.title + " »";
}

namespace system_detail {

inline std::string origin(const char* where) { return where ? where : ""; }

[[noreturn]] inline void fail(const std::string& what, const char* where) { throw Error(kSystemError, what, origin(where)); }

// Ce que fait le système, et ce qu'il refuse, sous le code −13.
template <typename F>
inline auto guard(const char* where, F&& f) -> decltype(f())
{
    try {
        return f();
    } catch (const fl::sys::Failure& e) {
        fail(e.what(), where);
    }
}

inline std::string named(const Window& w) { return w.title.empty() ? std::string("la fenêtre") : "la fenêtre « " + w.title + " »"; }

// La fenêtre d'un fil, là où il en faut une qui existe encore.
inline fl::sys::Handle live(const Window& w, const char* where)
{
    if (w.handle == 0) fail("aucune fenêtre sur ce fil : rien n'a été trouvé (« trouvée ? » le dit)", where);
    if (!guard(where, [&w] { return fl::sys::windowExists(w.handle); })) fail(named(w) + " n'existe plus : son programme l'a fermée", where);
    return w.handle;
}

inline Window window_of(fl::sys::Handle h)
{
    Window w;
    w.handle = h;
    if (h != 0) w.title = fl::sys::windowInfo(h).title;
    return w;
}

// Attend que done() réponde, en regardant toutes les every millisecondes, au plus timeout_ms (négatif : sans fin).
// Faux si le délai passe, ou si la tâche est priée de s'arrêter.
template <typename Done>
inline bool poll(int32_t timeout_ms, int32_t every, Done done)
{
    const auto start = std::chrono::steady_clock::now();
    for (;;) {
        if (done()) return true;
        if (stop_requested()) return false;
        const auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
        if (timeout_ms >= 0 && elapsed >= timeout_ms) return false;
        wait_ms(timeout_ms >= 0 ? static_cast<int32_t>(std::min<long long>(every, timeout_ms - elapsed)) : every);
    }
}

// Les caractères d'un texte UTF-8, un par un ; CR LF reste ensemble (une seule touche Entrée).
inline std::vector<std::string> characters(const std::string& text)
{
    std::vector<std::string> out;
    for (std::size_t i = 0; i < text.size();) {
        std::size_t j = i + 1;
        while (j < text.size() && (static_cast<unsigned char>(text[j]) & 0xC0) == 0x80) ++j;
        if (text[i] == '\r' && j < text.size() && text[j] == '\n') ++j;
        out.push_back(text.substr(i, j - i));
        i = j;
    }
    return out;
}

}  // namespace system_detail

// ----------------------------------------------------------------------------------------------------------------
// Ce PC
// ----------------------------------------------------------------------------------------------------------------

inline void system_pc(std::string& name, std::string& user, std::string& os, bool& windows, const char* where)
{
    const fl::sys::Machine m = system_detail::guard(where, [] { return fl::sys::machine(); });
    name = m.name;
    user = m.user;
    os = m.system;
    windows = m.windows;
}

inline void system_memory(double& total, double& available, double& used, const char* where)
{
    const fl::sys::Memory m = system_detail::guard(where, [] { return fl::sys::memory(); });
    total = m.totalMb;
    available = m.freeMb;
    used = m.usedPercent;
}

inline void system_cpu(std::string& name, int32_t& cores, std::string& architecture, const char* where)
{
    const fl::sys::Processor p = system_detail::guard(where, [] { return fl::sys::processor(); });
    name = p.name;
    cores = p.cores;
    architecture = p.architecture;
}

inline void system_battery(bool& present, int32_t& level, bool& plugged, const char* where)
{
    const fl::sys::Battery b = system_detail::guard(where, [] { return fl::sys::battery(); });
    present = b.present;
    level = b.percent;
    plugged = b.plugged;
}

inline double system_uptime(const char* where)
{
    return system_detail::guard(where, [] { return fl::sys::uptimeSeconds(); });
}

inline void system_disk(const std::string& path, double& total, double& available, const char* where)
{
    const fl::sys::Disk d = system_detail::guard(where, [&path] { return fl::sys::disk(path); });
    total = d.totalGb;
    available = d.freeGb;
}

inline void system_screen(int32_t& width, int32_t& height, int32_t& count, int32_t& scale, const char* where)
{
    const fl::sys::Screen s = system_detail::guard(where, [] { return fl::sys::screen(); });
    width = s.width;
    height = s.height;
    count = s.count;
    scale = s.scalePercent;
}

// ----------------------------------------------------------------------------------------------------------------
// Le clavier et la souris
// ----------------------------------------------------------------------------------------------------------------

inline bool system_key_down(const std::string& key, const char* where)
{
    return system_detail::guard(where, [&key] { return fl::sys::keyDown(key); });
}

inline std::vector<std::string> system_keys_down(const char* where)
{
    return system_detail::guard(where, [] { return fl::sys::keysDown(); });
}

// « Attendre une touche » : la première touche enfoncée après le début de l'attente. Une touche déjà enfoncée au
// début ne compte qu'une fois relâchée puis enfoncée de nouveau.
inline std::string system_key_wait(int32_t timeout_ms, bool& timedout, const char* where)
{
    return system_detail::guard(where, [&] {
        std::vector<std::string> before = fl::sys::keysDown();
        std::string found;
        const bool got = system_detail::poll(timeout_ms, 10, [&] {
            const std::vector<std::string> now = fl::sys::keysDown();
            for (const std::string& k : now) {
                if (std::find(before.begin(), before.end(), k) == before.end()) {
                    found = k;
                    return true;
                }
            }
            before = now;
            return false;
        });
        timedout = !got;
        return found;
    });
}

inline void system_mouse(int32_t& x, int32_t& y, bool& left, bool& right, bool& middle, const char* where)
{
    const fl::sys::Mouse m = system_detail::guard(where, [] { return fl::sys::mouse(); });
    x = m.x;
    y = m.y;
    left = m.left;
    right = m.right;
    middle = m.middle;
}

// ----------------------------------------------------------------------------------------------------------------
// Les fenêtres
// ----------------------------------------------------------------------------------------------------------------

inline void system_windows(bool hidden, std::vector<std::string>& titles, std::vector<std::string>& programs, const char* where)
{
    system_detail::guard(where, [&] {
        titles.clear();
        programs.clear();
        for (const fl::sys::Handle h : fl::sys::windows(hidden)) {
            const fl::sys::WindowInfo w = fl::sys::windowInfo(h);
            if (!w.exists) continue;   // fermée entre-temps
            titles.push_back(w.title);
            programs.push_back(w.program);
        }
    });
}

inline bool system_window_find(const std::string& text, int32_t rank, const std::string& by, const std::string& match, bool hidden, Window& out,
                               const char* where)
{
    out = system_detail::guard(where, [&] {
        return system_detail::window_of(fl::sys::findWindow(text, fl::sys::fieldOf(by), fl::sys::matchOf(match), rank, hidden));
    });
    return out.handle != 0;
}

inline Window system_window_wait(const std::string& text, int32_t timeout_ms, const std::string& by, const std::string& match, bool hidden,
                                 bool& timedout, const char* where)
{
    return system_detail::guard(where, [&] {
        fl::sys::Handle h = 0;
        const bool got = system_detail::poll(timeout_ms, 50, [&] {
            h = fl::sys::findWindow(text, fl::sys::fieldOf(by), fl::sys::matchOf(match), 0, hidden);
            return h != 0;
        });
        timedout = !got;
        return system_detail::window_of(got ? h : 0);
    });
}

inline Window system_window_active(const char* where)
{
    return system_detail::guard(where, [] { return system_detail::window_of(fl::sys::foregroundWindow()); });
}

inline void system_window_title(const Window& w, std::string& title, std::string& program, std::string& kind, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    const fl::sys::WindowInfo info = system_detail::guard(where, [h] { return fl::sys::windowInfo(h); });
    title = info.title;
    program = info.program;
    kind = info.kind;
}

inline void system_window_place(const Window& w, int32_t& x, int32_t& y, int32_t& width, int32_t& height, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    const fl::sys::WindowInfo info = system_detail::guard(where, [h] { return fl::sys::windowInfo(h); });
    x = info.x;
    y = info.y;
    width = info.width;
    height = info.height;
}

// « État de la fenêtre » ne lève pas d'erreur pour une fenêtre fermée, ni pour aucune : « existe ? » le dit.
inline void system_window_state(const Window& w, bool& exists, bool& visible, bool& minimized, bool& maximized, bool& active, const char* where)
{
    fl::sys::WindowInfo info;
    if (w.handle != 0) info = system_detail::guard(where, [&w] { return fl::sys::windowInfo(w.handle); });
    exists = info.exists;
    visible = info.visible;
    minimized = info.minimized;
    maximized = info.maximized;
    active = info.active;
}

inline Window system_window_move(const Window& w, int32_t x, int32_t y, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    system_detail::guard(where, [&] { fl::sys::moveWindow(h, x, y); });
    return w;
}

inline Window system_window_resize(const Window& w, int32_t width, int32_t height, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    system_detail::guard(where, [&] { fl::sys::resizeWindow(h, width, height); });
    return w;
}

inline Window system_window_show(const Window& w, const std::string& how, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    system_detail::guard(where, [&] { fl::sys::showWindow(h, fl::sys::showOf(how)); });
    return w;
}

inline bool system_window_front(const Window& w, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    return system_detail::guard(where, [h] { return fl::sys::bringToFront(h); });
}

// La fenêtre rendue garde le nouveau titre, pour les messages qui la nomment.
inline Window system_window_rename(const Window& w, const std::string& title, const char* where)
{
    const fl::sys::Handle h = system_detail::live(w, where);
    system_detail::guard(where, [&] { fl::sys::renameWindow(h, title); });
    Window renamed = w;
    renamed.title = title;
    return renamed;
}

// « Fermer la fenêtre » : la fermer comme le ferait sa croix, puis attendre qu'elle ait disparu, au plus le délai
// (négatif : sans fin). Une fenêtre déjà fermée l'est : ce n'est pas une erreur.
inline bool system_window_close(const Window& w, int32_t timeout_ms, const char* where)
{
    if (w.handle == 0) system_detail::fail("aucune fenêtre sur ce fil : rien n'a été trouvé (« trouvée ? » le dit)", where);
    return system_detail::guard(where, [&] {
        if (!fl::sys::windowExists(w.handle)) return true;
        fl::sys::closeWindow(w.handle);
        return system_detail::poll(timeout_ms, 50, [&w] { return !fl::sys::windowExists(w.handle); });
    });
}

// ----------------------------------------------------------------------------------------------------------------
// La simulation : vers la fenêtre au premier plan
// ----------------------------------------------------------------------------------------------------------------

inline void system_type(const std::string& text, int32_t pause_ms, const char* where)
{
    system_detail::guard(where, [&] {
        if (pause_ms <= 0) {
            fl::sys::typeText(text);
            return;
        }
        const std::vector<std::string> chars = system_detail::characters(text);
        for (std::size_t i = 0; i < chars.size(); ++i) {
            if (i > 0) {
                wait_ms(pause_ms);
                if (stop_requested()) return;
            }
            fl::sys::typeText(chars[i]);
        }
    });
}

inline void system_press(const std::string& keys, const std::string& action, const char* where)
{
    system_detail::guard(where, [&] { fl::sys::pressKeys(keys, fl::sys::pressOf(action)); });
}

inline void system_mouse_move(int32_t x, int32_t y, const char* where)
{
    system_detail::guard(where, [&] { fl::sys::moveMouse(x, y); });
}

inline void system_click(const std::string& choice, const char* where)
{
    system_detail::guard(where, [&] {
        fl::sys::Button button = fl::sys::Button::Left;
        fl::sys::Click how = fl::sys::Click::Single;
        fl::sys::clickOf(choice, button, how);
        fl::sys::click(button, how);
    });
}

inline void system_wheel(int32_t notches, const char* where)
{
    system_detail::guard(where, [&] { fl::sys::wheel(notches); });
}

}  // namespace flrt
