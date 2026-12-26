// va_et_vient.cpp — aucun faux blocage, le cas extrême (0.34) : à chaque instant un seul fil d'exécution peut
// avancer, tous les autres attendent sans délai. Le contrôle du blocage complet ne doit jamais s'y tromper,
// et aucun réveil ne doit se perdre (il se verrait de la même façon : une erreur −9).
//   1. un jeton passe de file en file entre n tâches, au hasard ;
//   2. deux sémaphores se répondent ;
//   3. un compteur, attendu par chacun à son tour ;
//   4. deux notificateurs se répondent ;
//   5. deux tâches se retrouvent à une barrière ;
//   6. une file d'une place, où le producteur attend une place et le consommateur un élément ;
//   7. un lecteur et un écrivain sur un verrou lecteurs-écrivain, cadencés par deux sémaphores ;
//   8. le jeton encore, dans des tâches à jeton d'arrêt (leurs attentes se font par tranches de 20 ms).
// va_et_vient [tours [n]]
#include "fl_sync.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <random>
#include <vector>

using flrt::Task;

static int fautes = 0;
#define VERIFIE(c) do { if (!(c)) { ++fautes; std::printf("FAUX ligne %d : %s\n", __LINE__, #c); } } while (0)

// Le jeton vaut le nombre de passages qui restent ; qui le reçoit à zéro ferme toutes les files.
static long anneau(int n, int tours, const flrt::StopToken* stop)
{
    std::vector<flrt::Queue<int32_t>> files;
    for (int k = 0; k < n; ++k) files.push_back(flrt::queue_obtain<int32_t>(0, std::string(""), "anneau"));
    long passages = 0;   // écrit par qui tient le jeton : un seul à la fois
    {
        std::vector<std::unique_ptr<Task>> taches;
        for (int k = 0; k < n; ++k) {
            const auto corps = [&, k] {
                std::mt19937 hasard(static_cast<unsigned>(k) * 7919u + 1u);
                for (;;) {
                    int32_t reste = 0;
                    bool fermee = false;
                    flrt::queue_take(files[static_cast<std::size_t>(k)], reste, -1, true, fermee, "anneau");
                    if (fermee) return;
                    ++passages;
                    if (reste == 0) {
                        for (auto& f : files) flrt::queue_close(f, "anneau");
                        return;
                    }
                    flrt::queue_put(files[hasard() % static_cast<unsigned>(n)], reste - 1, -1, false, "anneau");
                }
            };
            if (stop) taches.push_back(std::make_unique<Task>("un fil de l'anneau", *stop, corps));
            else taches.push_back(std::make_unique<Task>("un fil de l'anneau", corps));
        }
        flrt::queue_put(files[0], tours, -1, false, "anneau");
        for (auto& t : taches) t->join();
    }
    return passages;
}

int main(int argc, char** argv)
{
    const int tours = argc > 1 ? std::atoi(argv[1]) : 2000;
    const int n = argc > 2 ? std::atoi(argv[2]) : 6;
    try {
        // 1. L'anneau.
        VERIFIE(anneau(n, tours, nullptr) == tours + 1);

        // 2. Deux sémaphores qui se répondent.
        {
            auto ping = flrt::semaphore_obtain(1, 0, std::string(""), "ping");
            auto pong = flrt::semaphore_obtain(1, 0, std::string(""), "pong");
            long echanges = 0;
            {
                Task a("ping", [&] { for (int k = 0; k < tours; ++k) { flrt::semaphore_release(ping, "ping"); flrt::semaphore_acquire(pong, -1, "ping"); ++echanges; } });
                Task b("pong", [&] { for (int k = 0; k < tours; ++k) { flrt::semaphore_acquire(ping, -1, "pong"); flrt::semaphore_release(pong, "pong"); } });
                a.join();
                b.join();
            }
            VERIFIE(echanges == tours);
        }

        // 3. Un compteur, attendu par chacun à son tour : il vaut 2k − 1 après « impair », 2k après « pair ».
        {
            auto c = flrt::counter_obtain(0, std::string(""), "compteur");
            {
                Task a("impair", [&] { int32_t v = 0, p = 0; for (int k = 1; k <= tours; ++k) { flrt::counter_add(c, 1, p, "impair"); flrt::counter_wait(c, true, 2 * k, -1, v, "impair"); } });
                Task b("pair", [&] { int32_t v = 0, p = 0; for (int k = 1; k <= tours; ++k) { flrt::counter_wait(c, true, 2 * k - 1, -1, v, "pair"); flrt::counter_add(c, 1, p, "pair"); } });
                a.join();
                b.join();
            }
            VERIFIE(flrt::counter_get(c, "compteur") == 2 * tours);
        }

        // 4. Deux notificateurs qui se répondent : chaque notification est reçue, une fois.
        {
            auto aller = flrt::notifier_obtain<int32_t>(std::string(""), "aller");
            auto retour = flrt::notifier_obtain<int32_t>(std::string(""), "retour");
            long recus = 0;
            {
                Task a("aller", [&] { int32_t x = 0; for (int k = 1; k <= tours; ++k) { flrt::notifier_send(aller, k, "aller"); flrt::notifier_wait(retour, x, -1, false, "aller"); if (x == k) ++recus; } });
                Task b("retour", [&] { int32_t x = 0; for (int k = 1; k <= tours; ++k) { flrt::notifier_wait(aller, x, -1, false, "retour"); flrt::notifier_send(retour, x, "retour"); } });
                a.join();
                b.join();
            }
            VERIFIE(recus == tours);
        }

        // 5. Deux tâches se retrouvent à une barrière, tours fois : une seule est « la dernière » à chaque passage.
        {
            auto rendez_vous = flrt::barrier_obtain(2, std::string(""), "barrière");
            std::atomic<long> dernieres{0};
            {
                const auto corps = [&] { for (int k = 0; k < tours; ++k) { bool derniere = false; if (!flrt::barrier_wait(rendez_vous, -1, derniere, "barrière") && derniere) ++dernieres; } };
                Task a("une", corps);
                Task b("deux", corps);
                a.join();
                b.join();
            }
            VERIFIE(dernieres == tours);
        }

        // 6. Une file d'une place : le producteur attend une place, le consommateur un élément.
        {
            auto file = flrt::queue_obtain<int32_t>(1, std::string(""), "file");
            long somme = 0;
            {
                Task p("le producteur", [&] { for (int32_t k = 1; k <= tours; ++k) flrt::queue_put(file, k, -1, false, "producteur"); flrt::queue_close(file, "producteur"); });
                Task c("le consommateur", [&] { for (;;) { int32_t x = 0; bool fermee = false; flrt::queue_take(file, x, -1, true, fermee, "consommateur"); if (fermee) break; somme += x; } });
                p.join();
                c.join();
            }
            VERIFIE(somme == static_cast<long>(tours) * (tours + 1) / 2);
        }

        // 7. Un lecteur et un écrivain : le lecteur tient le verrou quand l'écrivain le demande.
        {
            auto rw = flrt::rwlock_obtain(std::string(""), "rw");
            auto va = flrt::semaphore_obtain(1, 0, std::string(""), "va");
            auto fait = flrt::semaphore_obtain(1, 0, std::string(""), "fait");
            long ecrit = 0, lu = 0;
            {
                Task l("le lecteur", [&] {
                    for (int k = 0; k < tours; ++k) {
                        flrt::rwlock_read(rw, -1, "lecteur");
                        flrt::semaphore_release(va, "lecteur");
                        if (ecrit == k) ++lu;
                        flrt::rwlock_unlock(rw, "lecteur");
                        flrt::semaphore_acquire(fait, -1, "lecteur");
                    }
                });
                Task e("l'écrivain", [&] {
                    for (int k = 0; k < tours; ++k) {
                        flrt::semaphore_acquire(va, -1, "écrivain");
                        flrt::rwlock_write(rw, -1, "écrivain");
                        ++ecrit;
                        flrt::rwlock_unlock(rw, "écrivain");
                        flrt::semaphore_release(fait, "écrivain");
                    }
                });
                l.join();
                e.join();
            }
            VERIFIE(ecrit == tours && lu == tours);
        }

        // 8. L'anneau, dans des tâches à jeton d'arrêt : que personne ne demande.
        {
            const flrt::StopToken stop = flrt::stop_token_obtain(std::string(""), "anneau");
            VERIFIE(anneau(n, tours / 4 + 1, &stop) == tours / 4 + 2);
        }
    } catch (const flrt::Error& e) {
        std::printf("va-et-vient : erreur %d : %s (%s)\n", e.code, e.message.c_str(), e.origin.c_str());
        return 2;
    }
    std::printf(fautes ? "va-et-vient : %d fautes\n" : "va-et-vient : tout est bon\n", fautes);
    return fautes ? 1 : 0;
}
