// chaine_de_taches.cpp — aucun faux blocage (0.34) : une chaîne de quatre étages reliés par des files d'une
// place, un sémaphore, un verrou, un verrou lecteurs-écrivain, un compteur attendu, des notifications. Tout
// avance, et à chaque instant presque tout le monde attend : le contrôle du blocage complet ne doit jamais
// s'y tromper. Lancé un grand nombre de fois par tests/test_interblocages.py.
#include "fl_sync.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <vector>

int main(int argc, char** argv)
{
    const int items = argc > 1 ? std::atoi(argv[1]) : 5000;
    try {
        std::vector<flrt::Queue<int32_t>> files;
        for (int k = 0; k < 5; ++k) files.push_back(flrt::queue_obtain<int32_t>(1, std::string(""), "stress"));
        auto sem = flrt::semaphore_obtain(2, -1, std::string(""), "stress");
        auto verrou = flrt::mutex_obtain(std::string(""), "stress");
        auto rw = flrt::rwlock_obtain(std::string(""), "stress");
        auto faits = flrt::counter_obtain(0, std::string(""), "stress");
        auto notif = flrt::notifier_obtain<int32_t>(std::string(""), "stress");
        long somme = 0, sous_verrou = 0, sous_ecriture = 0;
        int partagee = 0;
        {
            std::vector<std::unique_ptr<flrt::Task>> taches;
            taches.push_back(std::make_unique<flrt::Task>("la source", [&] {
                for (int32_t k = 1; k <= items; ++k) flrt::queue_put(files[0], k, -1, false, "source");
                flrt::queue_close(files[0], "source");
            }));
            for (int e = 0; e < 4; ++e)
                taches.push_back(std::make_unique<flrt::Task>("un étage", [&, e] {
                    for (;;) {
                        int32_t x = 0; bool fermee = false;
                        flrt::queue_take(files[static_cast<std::size_t>(e)], x, -1, true, fermee, "étage");
                        if (fermee) break;
                        {
                            const flrt::Hold place(sem, "étage");
                            if (e % 2) { const flrt::Hold h(verrou, "étage"); ++sous_verrou; }
                            else { const flrt::Hold h(rw, x % 7 != 0, "étage"); if (x % 7 == 0) ++sous_ecriture; }
                            { const flrt::Guard section(flrt::Lock::Shared, "étage"); flrt::shared_set(partagee, flrt::shared_get(partagee) + 1); }
                        }
                        flrt::queue_put(files[static_cast<std::size_t>(e) + 1], x, -1, false, "étage");
                    }
                    flrt::queue_close(files[static_cast<std::size_t>(e) + 1], "étage");
                }));
            taches.push_back(std::make_unique<flrt::Task>("le puits", [&] {
                for (;;) {
                    int32_t x = 0, avant = 0; bool fermee = false;
                    flrt::queue_take(files[4], x, -1, true, fermee, "puits");
                    if (fermee) break;
                    somme += x;
                    flrt::counter_add(faits, 1, avant, "puits");
                    if (x % 100 == 0) flrt::notifier_send(notif, x, "puits");
                }
                flrt::notifier_send(notif, -1, "puits");
            }));
            taches.push_back(std::make_unique<flrt::Task>("le témoin", [&] {
                for (;;) {
                    int32_t x = 0;
                    flrt::notifier_wait(notif, x, -1, false, "témoin");
                    if (x < 0) break;
                }
            }));
            int32_t vu = 0;
            flrt::counter_wait(faits, true, items / 2, -1, vu, "principal");
            flrt::counter_wait(faits, true, items, -1, vu, "principal");
            for (auto& t : taches) t->join();
        }
        const bool bon = somme == static_cast<long>(items) * (items + 1) / 2 && flrt::counter_get(faits, "stress") == items &&
                         sous_verrou == 2L * items && sous_ecriture == 2L * (items / 7) && partagee == 4 * items;
        std::printf(bon ? "stress : tout est bon\n" : "stress : somme fausse\n");
        return bon ? 0 : 1;
    } catch (const flrt::Error& e) {
        std::printf("stress : erreur %d : %s (%s)\n", e.code, e.message.c_str(), e.origin.c_str());
        return 2;
    }
}
