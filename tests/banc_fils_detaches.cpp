// Banc des fils détachés (0.62) : deux cents fils très courts, lancés à la suite par ce que Filaire emploie pour lancer un
// fil détaché, comme le fait la boucle d'accueil d'un serveur. Tous doivent avoir tourné.
//
// Sous Windows, les fils de MinGW-w64 (winpthreads, jusqu'à son correctif d'octobre 2026) recyclent la fiche d'un fil que
// l'on détache alors qu'il a déjà fini ; le fil créé juste après peut alors ne jamais exécuter sa fonction, ou planter le
// programme. Les trois fonctions essayées ici ne détachent un fil qu'avant qu'il ait commencé :
//   -DBANC_FENETRE : fl::ihm::launchDetached (resources/ihm_transport.cpp), celle du serveur de la face-avant ;
//   -DBANC_LIAISON : flrt::link_detail::launch_detached (resources/fl_link.h), celle des travaux en arrière-plan ;
//   -DBANC_OUTIL   : fl::launchDetached (src/http.cpp), celle du serveur et de la fenêtre de l'outil ;
//   sans aucune    : std::thread(f).detach(), ce que Filaire faisait jusqu'à la 0.61 — pour voir le défaut, là où il est.
//
// Écrit « <fils lancés> <fils qui ont tourné> » et rend 0 si les deux nombres sont égaux, 3 sinon.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>

#if defined(BANC_FENETRE)
#include "ihm_transport.h"
#elif defined(BANC_LIAISON)
#define FLRT_TASKS
#include "fl_link.h"
#elif defined(BANC_OUTIL)
#include "../src/http.h"   // sans -I src : son process.h prendrait la place de celui de Windows
#endif

namespace {

std::atomic<int> ran{0};

void once()
{
    ++ran;
}

void launch()
{
#if defined(BANC_FENETRE)
    fl::ihm::launchDetached(once);
#elif defined(BANC_LIAISON)
    flrt::link_detail::launch_detached(once);
#elif defined(BANC_OUTIL)
    fl::launchDetached(once);
#else
    std::thread(once).detach();
#endif
}

}  // namespace

int main(int argc, char** argv)
{
    const int count = argc > 1 ? std::atoi(argv[1]) : 200;
    for (int k = 0; k < count; ++k) launch();
    // Le temps, pour le dernier, de tourner : une seconde au plus.
    const auto until = std::chrono::steady_clock::now() + std::chrono::milliseconds(1000);
    while (ran.load() < count && std::chrono::steady_clock::now() < until) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    std::printf("%d %d\n", count, ran.load());
    std::fflush(stdout);
    std::_Exit(ran.load() == count ? 0 : 3);
}
