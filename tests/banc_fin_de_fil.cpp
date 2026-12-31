// banc_fin_de_fil.cpp — ce que chaque fil d'exécution a à lui (flrt::per_thread : sa fiche, son jeton d'arrêt, les notifications
// qu'il a vues) est détruit une fois, et avant que sa mémoire soit rendue. Compilé pour Windows par tests/test_windows.py, et
// essayé sous Wine.
//
// Lié avec -Wl,--wrap=free : toute mémoire est remplie avant d'être rendue, et le premier accès refusé finit le programme sur le
// code 77. Avec -DBANC_THREAD_LOCAL, un « thread_local » qui a un destructeur : MinGW-w64 rend sa mémoire, puis le détruit.
#define FLRT_TASKS

#include "fl_sync.h"

#include <cstdio>
#include <cstring>
#include <malloc.h>
#include <windows.h>

extern "C" void __real_free(void*);
extern "C" void __wrap_free(void* p)
{
    if (p) std::memset(p, 0xDD, _msize(p));
    __real_free(p);
}

static LONG CALLBACK refused(EXCEPTION_POINTERS* e)
{
    if (e->ExceptionRecord->ExceptionCode == EXCEPTION_ACCESS_VIOLATION) TerminateProcess(GetCurrentProcess(), 77);
    return EXCEPTION_CONTINUE_SEARCH;
}

// Un tour : une tâche à jeton d'arrêt qui attend une notification, une boucle aux tours parallèles, un fil que le runtime ne
// connaît pas, comme celui d'un bloc de code C++.
static void turn()
{
    const flrt::StopToken stop = flrt::StopToken::make("arrêt");
    const flrt::Notifier<int32_t> news = flrt::notifier_obtain<int32_t>("", "banc");
    int32_t got = 0;
    {
        flrt::Task waiting("Attente", stop, [&] { flrt::notifier_wait(news, got, -1, false, "banc"); });
        flrt::notifier_send(news, 7, "banc");
        waiting.join();
    }
    std::atomic<int32_t> sum{0};
    flrt::parallel_for(8, -1, "Boucle", [&](const int32_t i) { sum += i + (flrt::stop_requested() ? 100 : 0); });
    std::thread([&] { sum += static_cast<int32_t>(flrt::watching::self().name.size()) > 0 ? got : 0; }).join();
    if (sum != 28 + 7) std::printf("somme fausse : %d\n", static_cast<int>(sum));
}

int main()
{
    AddVectoredExceptionHandler(1, refused);
#if defined(BANC_THREAD_LOCAL)
    std::thread([] {
        thread_local std::shared_ptr<int> mine;
        mine = std::make_shared<int>(1);
    }).join();
#endif
    for (int k = 0; k < 30; ++k) turn();
    std::printf("fiches restantes : %d\n", static_cast<int>(flrt::watching::watch().parties.size()));   // celle du fil principal
    return 0;
}
