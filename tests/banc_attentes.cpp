// banc_attentes.cpp — le runtime seul (fl_runtime.h, fl_sync.h), pour la 0.34 : « Qui attend quoi »
// (interblocage, blocage complet), verrous lecteurs-écrivain, compteurs atomiques, boucle For aux tours
// parallèles. Compilé avec et sans FLRT_TASKS par tests/test_interblocages.py, sans avertissement, puis
// sous ThreadSanitizer.
#include "fl_sync.h"
#include <cstdio>
#include <string>
#include <vector>
#if defined(FLRT_TASKS)
#include <atomic>
#include <set>
#include <thread>
#endif

static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::printf("ÉCHEC ligne %d : %s\n", __LINE__, #c); ++failures; } } while (0)

template <typename F>
static int code_of(F f, std::string* message = nullptr)
{
    try { f(); } catch (const flrt::Error& e) { if (message) *message = e.message; return e.code; }
    return 0;
}

static bool has(const std::string& text, const char* part) { return text.find(part) != std::string::npos; }

int main()
{
    // Verrou lecteurs-écrivain : il se reprend ; un lecteur ne devient pas écrivain.
    {
        auto l = flrt::rwlock_obtain(std::string("config"), "banc");
        CHECK(!flrt::rwlock_read(l, -1, "banc") && !flrt::rwlock_read(l, 0, "banc"));
        std::string why;
        CHECK(code_of([&] { flrt::rwlock_write(l, -1, "banc"); }, &why) == -8 && has(why, "un lecteur ne devient pas écrivain"));
        flrt::rwlock_unlock(l, "banc");
        flrt::rwlock_unlock(l, "banc");
        CHECK(code_of([&] { flrt::rwlock_unlock(l, "banc"); }) == -8);
        CHECK(!flrt::rwlock_write(l, -1, "banc") && !flrt::rwlock_read(l, 0, "banc") && !flrt::rwlock_write(l, 0, "banc"));
        flrt::rwlock_unlock(l, "banc"); flrt::rwlock_unlock(l, "banc"); flrt::rwlock_unlock(l, "banc");
        {
            const flrt::Hold lecture(l, true, "banc");
            const flrt::Hold encore(l, true, "banc");
        }
        {
            const flrt::Hold ecriture(l, false, "banc");
            const flrt::Hold lecture(l, true, "banc");
        }
        CHECK(code_of([&] { flrt::rwlock_unlock(l, "banc"); }) == -8);   // tout a été rendu
        CHECK(flrt::to_string(l) == "verrou lecteurs-écrivain « config »");
        CHECK(flrt::to_string(flrt::RwLock()) == "verrou lecteurs-écrivain non créé");
        CHECK(code_of([] { flrt::RwLock nul; flrt::rwlock_read(nul, 0, "banc"); }) == -8);
        CHECK(flrt::rwlock_obtain(std::string("config"), "banc").state == l.state);
    }

    // Compteur atomique.
    {
        auto c = flrt::counter_obtain(5, std::string("pièces"), "banc");
        int32_t before = 0, found = 0, now = 0;
        CHECK(flrt::counter_get(c, "banc") == 5);
        CHECK(flrt::counter_add(c, 3, before, "banc") == 8 && before == 5);
        CHECK(flrt::counter_add(c, -10, before, "banc") == -2 && before == 8);
        CHECK(flrt::counter_set(c, 7, "banc") == -2);
        CHECK(!flrt::counter_swap_if(c, 6, 1, found, "banc") && found == 7 && flrt::counter_get(c, "banc") == 7);
        CHECK(flrt::counter_swap_if(c, 7, 1, found, "banc") && found == 7 && flrt::counter_get(c, "banc") == 1);
        CHECK(flrt::counter_keep(c, 9, true, "banc") == 9 && flrt::counter_keep(c, 4, true, "banc") == 9);
        CHECK(flrt::counter_keep(c, 2, false, "banc") == 2 && flrt::counter_keep(c, 3, false, "banc") == 2);
        CHECK(!flrt::counter_wait(c, true, 2, -1, now, "banc") && now == 2);    // déjà atteint
        CHECK(!flrt::counter_wait(c, false, 2, -1, now, "banc") && now == 2);
        CHECK(flrt::counter_wait(c, true, 3, 0, now, "banc") && now == 2);      // sans attendre
        CHECK(flrt::counter_wait(c, true, 3, 20, now, "banc") && now == 2);     // le délai passe
        flrt::counter_set(c, 2147483647, "banc");
        CHECK(flrt::counter_add(c, 1, before, "banc") == (-2147483647 - 1));     // il déborde comme un entier
        CHECK(flrt::to_string(c) == "compteur « pièces » (-2147483648)");
        CHECK(flrt::to_string(flrt::Counter()) == "compteur non créé");
        CHECK(code_of([] { flrt::Counter nul; flrt::counter_get(nul, "banc"); }) == -8);
        CHECK(flrt::counter_obtain(0, std::string("pièces"), "banc").state == c.state);   // le même, qui garde sa valeur
    }

#if defined(FLRT_TASKS)
    using flrt::Task;
    // 1. Deux verrous pris dans des ordres contraires : les deux tâches reçoivent l'erreur −9, qui les nomme.
    {
        auto a = flrt::mutex_obtain(std::string("A"), "banc");
        auto b = flrt::mutex_obtain(std::string("B"), "banc");
        auto depart = flrt::barrier_obtain(2, std::string(""), "banc");
        std::string m1, m2;
        int c1 = 0, c2 = 0;
        {
            Task t1("la tâche « une »", [&] {
                c1 = code_of([&] {
                    const flrt::Hold h(a, "ici 1");
                    bool l = false;
                    flrt::barrier_wait(depart, -1, l, "banc");
                    const flrt::Hold h2(b, "bloc u2");
                }, &m1);
            });
            Task t2("la tâche « deux »", [&] {
                c2 = code_of([&] {
                    const flrt::Hold h(b, "ici 2");
                    bool l = false;
                    flrt::barrier_wait(depart, -1, l, "banc");
                    const flrt::Hold h2(a, "bloc d2");
                }, &m2);
            });
            t1.join();
            t2.join();
        }
        CHECK(c1 == -9 && c2 == -9 && m1 == m2);
        CHECK(has(m1, "interblocage : ") && has(m1, "la tâche « une » attend le verrou « B » (bloc u2), que tient la tâche « deux »"));
        CHECK(has(m1, "la tâche « deux » attend le verrou « A » (bloc d2), que tient la tâche « une »"));
        CHECK(!flrt::mutex_lock(a, 0, "banc") && !flrt::mutex_lock(b, 0, "banc"));   // les sections les ont rendus
        flrt::mutex_unlock(a, "banc"); flrt::mutex_unlock(b, "banc");
    }
    // 2. Le verrou des variables partagées contre un verrou câblé.
    {
        auto v = flrt::mutex_obtain(std::string("V"), "banc");
        auto depart = flrt::barrier_obtain(2, std::string(""), "banc");
        int partagee = 0;
        std::string m1;
        int c1 = 0, c2 = 0;
        {
            Task t1("la tâche « une »", [&] {
                c1 = code_of([&] {
                    const flrt::Guard section(flrt::Lock::Shared, "section s1");
                    bool l = false;
                    flrt::barrier_wait(depart, -1, l, "banc");
                    const flrt::Hold h(v, "bloc u2");
                }, &m1);
            });
            Task t2("la tâche « deux »", [&] {
                c2 = code_of([&] {
                    const flrt::Hold h(v, "banc");
                    bool l = false;
                    flrt::barrier_wait(depart, -1, l, "banc");
                    flrt::shared_set(partagee, 1);
                });
            });
            t1.join();
            t2.join();
        }
        CHECK(c1 == -9 && c2 == -9);
        CHECK(has(m1, "la tâche « deux » attend le verrou des variables partagées, que tient la tâche « une »"));
        flrt::shared_set(partagee, 2);
        CHECK(flrt::shared_get(partagee) == 2);
    }
    // 3. Qui attend la fin d'une tâche en tenant le verrou qu'elle demande : c'est la tâche qui reçoit l'erreur.
    {
        auto m = flrt::mutex_obtain(std::string("M"), "banc");
        std::string why;
        flrt::mutex_lock(m, -1, "banc");
        const int code = code_of([&] {
            Task t("la tâche « bloquée »", [&] { flrt::mutex_lock(m, -1, "bloc t1"); });
            t.join();
        }, &why);
        flrt::mutex_unlock(m, "banc");
        CHECK(code == -9);
        CHECK(has(why, "interblocage : le diagramme principal attend la fin de la tâche « bloquée » ; la tâche « bloquée » attend le verrou « M » (bloc t1), que tient le diagramme principal"));
    }
    // 4. Plus rien ne peut réveiller personne : une file que nul ne remplit.
    {
        auto f = flrt::queue_obtain<double>(0, std::string("mesures"), "banc");
        std::string why;
        const int code = code_of([&] {
            Task t("la tâche « Traitement »", [&] {
                double x = 0; bool fermee = false;
                flrt::queue_take(f, x, -1, true, fermee, "bloc n12");
            });
            t.join();
        }, &why);
        CHECK(code == -9);
        CHECK(has(why, "le programme est bloqué, plus rien ne peut réveiller ses fils d'exécution : "));
        CHECK(has(why, "le diagramme principal attend la fin de la tâche « Traitement »"));
        CHECK(has(why, "la tâche « Traitement » attend un élément de la file d'attente « mesures » (bloc n12)"));
        // Le diagramme principal tout seul, de même.
        CHECK(code_of([&] { double x = 0; bool fermee = false; flrt::queue_take(f, x, -1, true, fermee, "banc"); }, &why) == -9);
        CHECK(has(why, "le diagramme principal attend un élément de la file d'attente « mesures »"));
        // Un sémaphore, une barrière, un compteur, un notificateur : la même chose.
        auto s = flrt::semaphore_obtain(1, 0, std::string("s"), "banc");
        CHECK(code_of([&] { flrt::semaphore_acquire(s, -1, "banc"); }, &why) == -9 && has(why, "attend une place du sémaphore « s »"));
        auto bar = flrt::barrier_obtain(2, std::string("b"), "banc");
        bool last = false;
        CHECK(code_of([&] { flrt::barrier_wait(bar, -1, last, "banc"); }, &why) == -9 && has(why, "attend les autres participants à la barrière « b »"));
        CHECK(!flrt::barrier_wait(flrt::barrier_obtain(1, std::string(""), "banc"), -1, last, "banc"));
        auto c = flrt::counter_obtain(0, std::string("prêts"), "banc");
        int32_t now = 0;
        CHECK(code_of([&] { flrt::counter_wait(c, true, 4, -1, now, "banc"); }, &why) == -9 && has(why, "attend que le compteur « prêts » atteigne 4"));
        auto n = flrt::notifier_obtain<double>(std::string(""), "banc");
        double d = 0;
        CHECK(code_of([&] { flrt::notifier_wait(n, d, -1, false, "ici"); }, &why) == -9 && has(why, "attend une notification du notificateur (ici)"));
        // La barrière a oublié l'arrivée que l'erreur a interrompue : deux participants passent encore.
        {
            Task t([&] { bool l = false; flrt::barrier_wait(bar, -1, l, "banc"); });
            CHECK(!flrt::barrier_wait(bar, -1, last, "banc"));
            t.join();
        }
    }
    // 5. Rien de tel quand tout avance : deux tâches se renvoient la balle par deux files, vingt mille fois.
    {
        auto aller = flrt::queue_obtain<int32_t>(1, std::string(""), "banc");
        auto retour = flrt::queue_obtain<int32_t>(1, std::string(""), "banc");
        long somme = 0;
        const int code = code_of([&] {
            Task ping([&] {
                for (int32_t k = 0; k < 20000; ++k) {
                    flrt::queue_put(aller, k, -1, false, "banc");
                    int32_t x = 0; bool fermee = false;
                    flrt::queue_take(retour, x, -1, true, fermee, "banc");
                    somme += x;
                }
                flrt::queue_close(aller, "banc");
            });
            Task pong([&] {
                for (;;) {
                    int32_t x = 0; bool fermee = false;
                    flrt::queue_take(aller, x, -1, true, fermee, "banc");
                    if (fermee) return;
                    flrt::queue_put(retour, x + 1, -1, false, "banc");
                }
            });
            ping.join();
            pong.join();
        });
        CHECK(code == 0 && somme == 20000L * 20001L / 2L);
    }
    // 6. Une demande d'arrêt, puis l'attente des tâches : leurs attentes tournent court, sans erreur.
    for (int tour = 0; tour < 50; ++tour) {
        auto stop = flrt::stop_token_obtain(std::string(""), "banc");
        auto vide = flrt::queue_obtain<double>(0, std::string(""), "banc");
        auto sem = flrt::semaphore_obtain(1, 0, std::string(""), "banc");
        std::atomic<int> courts{0};
        const int code = code_of([&] {
            Task t1(stop, [&] { double x = 0; bool c = false; if (flrt::queue_take(vide, x, -1, true, c, "banc")) ++courts; });
            Task t2(stop, [&] { if (flrt::semaphore_acquire(sem, -1, "banc")) ++courts; });
            if (tour % 2) std::this_thread::sleep_for(std::chrono::milliseconds(1));
            flrt::stop_token_request(stop, "banc");
            t1.join();
            t2.join();
        });
        CHECK(code == 0 && courts == 2);
    }
    // 7. Verrou lecteurs-écrivain entre des tâches.
    {
        auto l = flrt::rwlock_obtain(std::string(""), "banc");
        // Deux lecteurs y sont ensemble : ils se retrouvent à une barrière, chacun dans sa section de lecture.
        auto ensemble = flrt::barrier_obtain(2, std::string(""), "banc");
        std::atomic<int> passes{0};
        {
            Task r1([&] { const flrt::Hold h(l, true, "banc"); bool x = false; if (!flrt::barrier_wait(ensemble, 5000, x, "banc")) ++passes; });
            Task r2([&] { const flrt::Hold h(l, true, "banc"); bool x = false; if (!flrt::barrier_wait(ensemble, 5000, x, "banc")) ++passes; });
            r1.join();
            r2.join();
        }
        CHECK(passes == 2);
        // Des écrivains seuls : une valeur lue, modifiée, écrite sans rien perdre ; des lecteurs la voient entière.
        long a = 0, b = 0;
        std::atomic<int> incoherences{0};
        {
            std::vector<std::unique_ptr<Task>> taches;
            for (int w = 0; w < 3; ++w)
                taches.push_back(std::make_unique<Task>([&] {
                    for (int k = 0; k < 2000; ++k) {
                        const flrt::Hold h(l, false, "banc");
                        ++a;
                        ++b;
                    }
                }));
            for (int r = 0; r < 3; ++r)
                taches.push_back(std::make_unique<Task>([&] {
                    for (int k = 0; k < 2000; ++k) {
                        const flrt::Hold h(l, true, "banc");
                        if (a != b) ++incoherences;
                    }
                }));
            for (auto& t : taches) t->join();
        }
        CHECK(a == 6000 && b == 6000 && incoherences == 0);
        // Un écrivain qui attend passe avant un lecteur qui arrive.
        {
            CHECK(!flrt::rwlock_read(l, -1, "banc"));
            std::atomic<bool> ecrit{false};
            Task ecrivain([&] { const flrt::Hold h(l, false, "banc"); ecrit = true; });
            std::this_thread::sleep_for(std::chrono::milliseconds(40));
            bool refuse = false;
            { Task lecteur([&] { refuse = flrt::rwlock_read(l, 30, "banc"); if (!refuse) flrt::rwlock_unlock(l, "banc"); }); lecteur.join(); }
            CHECK(refuse && !ecrit);
            CHECK(!flrt::rwlock_read(l, 0, "banc"));   // qui le tient déjà pour lire y revient quand même
            flrt::rwlock_unlock(l, "banc");
            flrt::rwlock_unlock(l, "banc");
            ecrivain.join();
            CHECK(ecrit);
        }
        // Un écrivain qui renonce laisse entrer les lecteurs qu'il retenait.
        {
            CHECK(!flrt::rwlock_read(l, -1, "banc"));
            std::atomic<bool> lu{false};
            Task ecrivain([&] { flrt::rwlock_write(l, 60, "banc"); });
            std::this_thread::sleep_for(std::chrono::milliseconds(20));
            Task lecteur([&] { const flrt::Hold h(l, true, "banc"); lu = true; });
            ecrivain.join();
            lecteur.join();
            CHECK(lu);
            flrt::rwlock_unlock(l, "banc");
        }
        // Une tâche qui finit en le tenant le rend.
        { Task t([&] { flrt::rwlock_write(l, -1, "banc"); }); t.join(); }
        { Task t([&] { flrt::rwlock_read(l, -1, "banc"); flrt::rwlock_read(l, -1, "banc"); }); t.join(); }
        CHECK(!flrt::rwlock_write(l, 0, "banc"));
        flrt::rwlock_unlock(l, "banc");
        // Interblocage : un lecteur qui demande un verrou que tient celui qui attend d'écrire.
        auto m = flrt::mutex_obtain(std::string("M"), "banc");
        auto depart = flrt::barrier_obtain(2, std::string(""), "banc");
        std::string why;
        int c1 = 0, c2 = 0;
        {
            Task t1("la tâche « lectrice »", [&] {
                c1 = code_of([&] {
                    const flrt::Hold h(l, true, "banc");
                    bool x = false;
                    flrt::barrier_wait(depart, -1, x, "banc");
                    const flrt::Hold h2(m, "banc");
                }, &why);
            });
            Task t2("la tâche « écrivain »", [&] {
                c2 = code_of([&] {
                    const flrt::Hold h(m, "banc");
                    bool x = false;
                    flrt::barrier_wait(depart, -1, x, "banc");
                    const flrt::Hold h2(l, false, "banc");
                });
            });
            t1.join();
            t2.join();
        }
        CHECK(c1 == -9 && c2 == -9);
        CHECK(has(why, "la tâche « écrivain » attend, pour écrire, le verrou lecteurs-écrivain (banc), que tient la tâche « lectrice »"));
    }
    // 8. Compteur entre des tâches : rien ne se perd, un seul gagne, une tâche attend sa valeur.
    {
        auto c = flrt::counter_obtain(0, std::string(""), "banc");
        auto premier = flrt::counter_obtain(0, std::string(""), "banc");
        auto plus_haut = flrt::counter_obtain(0, std::string(""), "banc");
        std::atomic<int> gagnants{0};
        {
            std::vector<std::unique_ptr<Task>> taches;
            for (int w = 0; w < 4; ++w)
                taches.push_back(std::make_unique<Task>([&, w] {
                    int32_t avant = 0, vu = 0;
                    for (int k = 0; k < 10000; ++k) flrt::counter_add(c, 1, avant, "banc");
                    if (flrt::counter_swap_if(premier, 0, w + 1, vu, "banc")) ++gagnants;
                    for (int k = 0; k < 500; ++k) flrt::counter_keep(plus_haut, w * 1000 + k, true, "banc");
                }));
            for (auto& t : taches) t->join();
        }
        CHECK(flrt::counter_get(c, "banc") == 40000 && gagnants == 1 && flrt::counter_get(premier, "banc") >= 1);
        CHECK(flrt::counter_get(plus_haut, "banc") == 3499);
        // Attendre qu'il atteigne une valeur, pendant que d'autres l'augmentent ; puis qu'il retombe à 0.
        auto prets = flrt::counter_obtain(0, std::string(""), "banc");
        int32_t vu = 0;
        bool depasse = true, retombe = true;
        {
            std::vector<std::unique_ptr<Task>> taches;
            for (int w = 0; w < 3; ++w)
                taches.push_back(std::make_unique<Task>([&, w] {
                    int32_t avant = 0;
                    std::this_thread::sleep_for(std::chrono::milliseconds(5 * (w + 1)));
                    flrt::counter_add(prets, 1, avant, "banc");
                    std::this_thread::sleep_for(std::chrono::milliseconds(30));
                    flrt::counter_add(prets, -1, avant, "banc");
                }));
            depasse = flrt::counter_wait(prets, true, 3, -1, vu, "banc");
            int32_t apres = 0;
            retombe = flrt::counter_wait(prets, false, 0, -1, apres, "banc");
            for (auto& t : taches) t->join();
        }
        CHECK(!depasse && vu == 3 && !retombe && flrt::counter_get(prets, "banc") == 0);
        // Mille allers et retours entre une tâche qui attend le compteur et une qui le change.
        auto balle = flrt::counter_obtain(0, std::string(""), "banc");
        const int code = code_of([&] {
            Task pair([&] {
                int32_t x = 0, avant = 0;
                for (int k = 0; k < 2000; k += 2) {
                    flrt::counter_wait(balle, true, k, -1, x, "banc");
                    flrt::counter_add(balle, 1, avant, "banc");
                }
            });
            Task impair([&] {
                int32_t x = 0, avant = 0;
                for (int k = 1; k < 2000; k += 2) {
                    flrt::counter_wait(balle, true, k, -1, x, "banc");
                    flrt::counter_add(balle, 1, avant, "banc");
                }
            });
            pair.join();
            impair.join();
        });
        CHECK(code == 0 && flrt::counter_get(balle, "banc") == 2000);
    }
    // 9. Boucle For aux tours parallèles.
    {
        const int32_t n = 1000;
        std::vector<std::atomic<int>> faits(static_cast<std::size_t>(n));
        flrt::Slots<double> carres(n);
        flrt::Slots<bool> pairs(n);
        flrt::Slots<std::string> textes(n);
        std::mutex verrou;
        std::set<std::thread::id> fils;
        flrt::parallel_for(n, 4, "un tour de la boucle", [&](const int32_t i) {
            ++faits[static_cast<std::size_t>(i)];
            carres.put(i, static_cast<double>(i) * i);
            pairs.put(i, i % 2 == 0);
            textes.put(i, std::to_string(i));
            if (i % 50 == 0) std::this_thread::sleep_for(std::chrono::milliseconds(1));
            const std::lock_guard<std::mutex> lock(verrou);
            fils.insert(std::this_thread::get_id());
        });
        bool chacun = true;
        for (auto& f : faits) chacun = chacun && f == 1;
        const std::vector<double> c = carres.take();
        const std::vector<bool> p = pairs.take();
        const std::vector<std::string> txt = textes.take();
        CHECK(chacun && c.size() == 1000 && c[31] == 961.0 && p.size() == 1000 && p[10] && !p[11] && txt[999] == "999");
        CHECK(fils.size() >= 2 && fils.size() <= 4);
        // Aucun tour, un seul fil, un fil par tour.
        int tours = 0;
        flrt::parallel_for(0, 4, "", [&](int32_t) { ++tours; });
        flrt::parallel_for(-3, 4, "", [&](int32_t) { ++tours; });
        CHECK(tours == 0);
        flrt::parallel_for(5, 1, "", [&](int32_t i) { tours += i; });   // l'un après l'autre, dans le fil de la boucle
        CHECK(tours == 10);
        const auto debut = std::chrono::steady_clock::now();
        flrt::parallel_for(8, -1, "", [&](int32_t) { std::this_thread::sleep_for(std::chrono::milliseconds(40)); });
        const auto duree = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - debut).count();
        CHECK(duree < 200);   // huit attentes de 40 ms en même temps, pas 320 ms
        // Une erreur : celle du plus petit tour qui en lève une ; les tours suivants ne commencent pas.
        std::atomic<int> commences{0};
        std::string why;
        const int code = code_of([&] {
            flrt::parallel_for(100000, 4, "", [&](int32_t i) {
                ++commences;
                if (i == 3 || i == 5) throw flrt::Error(12, "tour " + std::to_string(i));
                std::this_thread::sleep_for(std::chrono::milliseconds(2));
            });
        }, &why);
        CHECK(code == 12 && (why == "tour 3" || why == "tour 5") && commences < 1000);
        // Une boucle dans un tour d'une boucle : ses tours se suivent, dans le fil du tour.
        std::atomic<int> ailleurs{0};
        std::atomic<long> total{0};
        flrt::parallel_for(4, 0 + 4, "", [&](int32_t) {
            const std::thread::id ici = std::this_thread::get_id();
            flrt::parallel_for(50, 0, "", [&](int32_t j) {
                if (std::this_thread::get_id() != ici) ++ailleurs;
                total += j;
            });
        });
        CHECK(ailleurs == 0 && total == 4 * 1225);
        // Les fils de la boucle ont le jeton d'arrêt de qui l'exécute, et leurs attentes comptent.
        auto stop = flrt::stop_token_obtain(std::string(""), "banc");
        std::atomic<int> pries{0};
        {
            Task t(stop, [&] {
                flrt::parallel_for(4, 4, "", [&](int32_t) {
                    flrt::wait_ms(60000);
                    if (flrt::stop_requested()) ++pries;
                });
            });
            std::this_thread::sleep_for(std::chrono::milliseconds(30));
            flrt::stop_token_request(stop, "banc");
            t.join();
        }
        CHECK(pries == 4);
        auto jamais = flrt::queue_obtain<double>(0, std::string("jamais"), "banc");
        const int bloque = code_of([&] {
            flrt::parallel_for(3, 3, "un tour de la boucle For n4 du VI « Main »", [&](int32_t) {
                double x = 0; bool f = false;
                flrt::queue_take(jamais, x, -1, true, f, "banc");
            });
        }, &why);
        CHECK(bloque == -9 && has(why, "un tour de la boucle For n4 du VI « Main » attend un élément de la file d'attente « jamais »"));
    }
    // 10. L'erreur attrapée, la tâche continue : l'autre finit son travail.
    {
        auto a = flrt::mutex_obtain(std::string(""), "banc");
        auto b = flrt::mutex_obtain(std::string(""), "banc");
        auto depart = flrt::barrier_obtain(2, std::string(""), "banc");
        std::atomic<int> finis{0}, erreurs{0};
        const auto travail = [&](const flrt::Mutex& premier, const flrt::Mutex& second) {
            bool x = false;
            try {
                const flrt::Hold h(premier, "banc");
                flrt::barrier_wait(depart, -1, x, "banc");
                const flrt::Hold h2(second, "banc");
            } catch (const flrt::Error& e) {
                if (e.code == flrt::kDeadlock) ++erreurs;
            }
            // Chacun son tour, cette fois : dans le même ordre.
            const flrt::Hold h(a, "banc");
            const flrt::Hold h2(b, "banc");
            ++finis;
        };
        {
            Task t1([&] { travail(a, b); });
            Task t2([&] { travail(b, a); });
            t1.join();
            t2.join();
        }
        CHECK(finis == 2 && erreurs == 2);
    }
    // 11. Un fil d'exécution que le programme ne connaît pas : sans rien dire, le programme semble bloqué
    //     pendant qu'il travaille ; flrt::stall_check(false) le dit, et l'attente aboutit.
    for (const bool dit : {false, true}) {
        auto f = flrt::queue_obtain<int32_t>(0, std::string(""), "banc");
        flrt::stall_check(!dit);
        int32_t recu = 0;
        std::thread ailleurs([f] {
            std::this_thread::sleep_for(std::chrono::milliseconds(80));
            flrt::queue_put(f, 7, 0, false, "banc");
        });
        const int code = code_of([&] {
            Task t([&] { bool fermee = false; flrt::queue_take(f, recu, -1, true, fermee, "banc"); });
            t.join();
        });
        ailleurs.join();
        flrt::stall_check(true);
        CHECK(dit ? (code == 0 && recu == 7) : (code == -9 && recu == 0));
    }
#else
    // Sans tâche : une attente du compteur qui ne peut pas aboutir est une erreur, ou dure son délai.
    {
        auto c = flrt::counter_obtain(0, std::string("seul"), "banc");
        int32_t now = 0;
        std::string why;
        CHECK(code_of([&] { flrt::counter_wait(c, true, 1, -1, now, "banc"); }, &why) == -8 && has(why, "le compteur « seul » vaut 0, et rien ne le fera atteindre 1"));
        CHECK(flrt::counter_wait(c, false, -1, 20, now, "banc") && now == 0);
    }
#endif
    std::printf(failures ? "%d échec(s)\n" : "banc : tout est bon\n", failures);
    return failures ? 1 : 0;
}
