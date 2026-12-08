// Banc d'essai de la boucle cadencée telle qu'elle attend sous Windows.
//
// La classe flrt::Pacer du runtime est compilée ici dans sa variante Windows, sans une retouche :
// test_cadence.py l'extrait de resources/fl_runtime.h et n'y remplace que le nom de l'horloge. Elle
// tourne contre une horloge et un Sleep() simulés, en temps virtuel : pas de bruit de mesure, et des
// dizaines de milliers de tours en une seconde.
//
// Ce que le banc reproduit de Windows : un fil endormi ne se réveille que sur un battement de
// l'horloge du système, un peu après lui ; l'attente active, elle, consomme du temps de processeur.
//
// Usage : cadence_sim <modèle> <battement ms> <à-coups> <contenu ms> <dispersion ms> [<bascule> [<panne>]]
//   modèle    0 : l'échéance d'un sommeil se compte depuis le dernier battement (Sleep historique)
//             1 : depuis l'instant de l'appel (un sommeil dure au moins ce qu'on a demandé)
//             2 : comme 1, et le réveil attend encore un battement (le plus court des sommeils en dure deux)
//   à-coups   probabilité qu'un réveil soit retardé de 1 à 5 ms
//   contenu   durée du contenu de chaque tour, plus une part au hasard jusqu'à « dispersion »
//   bascule   après ce nombre de sommeils, le battement passe à 15,625 ms (-1 : jamais)
//   panne     le sommeil qui porte ce numéro dans chaque départ se réveille 40 ms trop tard, une fois
// Sortie, une ligne par période :
//   période  pire écart (ms)  tours à plus de 0,5 ms  tours  part du temps éveillé (%)  sommeils par tour
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <random>
#include <vector>

namespace sim {
int64_t t_ns = 0;            // le temps virtuel
int64_t busy_ns = 0;         // temps passé éveillé dans l'attente
int64_t tick_ns = 15625000;  // battement de l'horloge
int model = 0;
double hiccup = 0.0;
long sleeps = 0;
long switch_after = -1;
long stall_at = -1;
long sleeps_at_start = 0;    // sommeils déjà faits au début du départ en cours
std::mt19937_64 rng(1);

struct vclock {
    using duration = std::chrono::nanoseconds;
    using rep = duration::rep;
    using period = duration::period;
    using time_point = std::chrono::time_point<vclock>;
    static constexpr bool is_steady = true;
    static time_point now()
    {
        t_ns += 60;              // lire l'horloge prend un peu de temps
        busy_ns += 60;
        return time_point(duration(t_ns));
    }
};

double uniform() { return std::uniform_real_distribution<double>(0.0, 1.0)(rng); }
}

static void Sleep(unsigned long ms)
{
    if (ms == 0) {               // rendre la main : un appel système, sans dormir
        sim::t_ns += 300;
        sim::busy_ns += 300;
        return;
    }
    if (sim::switch_after >= 0 && sim::sleeps >= sim::switch_after) sim::tick_ns = 15625000;
    ++sim::sleeps;
    const int64_t base = sim::model == 0 ? sim::t_ns / sim::tick_ns * sim::tick_ns : sim::t_ns;
    const int64_t due = base + static_cast<int64_t>(ms) * 1000000;
    int64_t wake = (due + sim::tick_ns - 1) / sim::tick_ns * sim::tick_ns;
    while (wake <= sim::t_ns) wake += sim::tick_ns;
    if (sim::model == 2) wake += sim::tick_ns;
    double late_ms = 0.01 + sim::uniform() * 0.15;
    if (sim::uniform() < sim::hiccup) late_ms += 1.0 + 4.0 * sim::uniform();
    if (sim::stall_at >= 0 && sim::sleeps - sim::sleeps_at_start == sim::stall_at) late_ms += 40.0;
    sim::t_ns = wake + static_cast<int64_t>(late_ms * 1e6);
}

// La classe est lue après les macros de <windows.h>, comme dans un projet dont un bloc C++ l'inclut.
#include "winstub/macros_hostiles.h"

#define _WIN32 1
namespace flrt {
inline int32_t next_index(int32_t i)
{
    return i < (std::numeric_limits<int32_t>::max)() ? i + 1 : i;
}
#include "pacer.inc"
}
#undef _WIN32

struct Result {
    double worst = 0, awake = 0;
    int late = 0, turns = 0;
    long sleeps = 0;
};

static Result run(double period, int turns, double work_ms, double work_spread)
{
    sim::t_ns += static_cast<int64_t>(sim::uniform() * 40e6);      // une phase quelconque par rapport aux battements
    const long sleeps0 = sim::sleeps;
    sim::sleeps_at_start = sim::sleeps;
    flrt::Pacer pacer;
    const int64_t t0 = sim::t_ns;
    const int64_t b0 = sim::busy_ns;
    int64_t work_total = 0;
    Result r;
    r.turns = turns;
    for (;;) {
        const double off = static_cast<double>(sim::t_ns - t0) / 1e6 - pacer.elapsed_ms();
        r.worst = (std::max)(r.worst, off);
        r.late += off > 0.5 ? 1 : 0;
        const int64_t work = static_cast<int64_t>((work_ms + work_spread * sim::uniform()) * 1e6);
        sim::t_ns += work;
        work_total += work;
        if (pacer.done(turns)) break;
        pacer.wait(period);
    }
    r.awake = 100.0 * static_cast<double>(sim::busy_ns - b0) / static_cast<double>(sim::t_ns - t0 - work_total);
    r.sleeps = sim::sleeps - sleeps0;
    return r;
}

int main(int argc, char** argv)
{
    sim::model = argc > 1 ? std::atoi(argv[1]) : 0;
    sim::tick_ns = static_cast<int64_t>((argc > 2 ? std::atof(argv[2]) : 15.625) * 1e6);
    sim::hiccup = argc > 3 ? std::atof(argv[3]) : 0.0;
    const double work_ms = argc > 4 ? std::atof(argv[4]) : 0.0;
    const double work_spread = argc > 5 ? std::atof(argv[5]) : 0.0;
    sim::switch_after = argc > 6 ? std::atol(argv[6]) : -1;
    sim::stall_at = argc > 7 ? std::atol(argv[7]) : -1;
    const int64_t first_tick = sim::tick_ns;

    // Des périodes plus courtes qu'un battement, d'autres qui en sont des multiples exacts, où un
    // sommeil se réveille toujours au même endroit, et d'autres quelconques.
    std::vector<double> periods = {1, 2, 5, 10, 15.625, 16, 18, 20, 25, 31.25, 33, 40, 46.875, 50, 62.5, 75, 100, 125, 200, 250, 500, 1000};
    for (int k = 0; k < 18; ++k) periods.push_back(std::round((1.0 + 299.0 * sim::uniform()) * 100) / 100);
    for (const double period : periods) {
        Result total;
        for (int start = 0; start < 3; ++start) {       // trois départs, à des phases différentes
            sim::tick_ns = first_tick;
            if (sim::switch_after >= 0) sim::sleeps = 0;
            const Result r = run(period, 250, work_ms, work_spread);
            total.worst = (std::max)(total.worst, r.worst);
            total.awake += r.awake / 3;
            total.late += r.late;
            total.turns += r.turns;
            total.sleeps += r.sleeps;
        }
        std::printf("%.3f %.3f %d %d %.2f %.2f\n", period, total.worst, total.late, total.turns, total.awake,
                    static_cast<double>(total.sleeps) / total.turns);
    }
    return 0;
}
