// banc_debogage.cpp — des « VI » écrits à la main comme le générateur les écrit avec « Débogage » : resources/fl_debug.h et
// resources/debug_transport.cpp, essayés par tests/test_debogage_transport.py. L'argument choisit la scène ; ce que le
// programme écrit sur sa sortie dit où il en est vraiment.
#include "fl_debug.h"

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <future>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <thread>

namespace {

void dit(const std::string& s)
{
    static std::mutex mu;
    const std::lock_guard<std::mutex> lock(mu);
    std::printf("%s\n", s.c_str());
    std::fflush(stdout);
}

void dors(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

}  // namespace

enum class Couleur : int32_t { Rouge = 0, Vert = 1, Bleu = 7 };

namespace flt {

struct Point {
    double x = 0;
    std::string nom;
    std::vector<int32_t> mesures;
};

void fl_show(fl::dbg::Writer& w, const Point& v)
{
    w.beginObject(3);
    w.key("f1", 2);
    fl::dbg::show(w, v.x);
    w.key("f2", 2);
    fl::dbg::show(w, v.nom);
    w.key("f3", 2);
    fl::dbg::show(w, v.mesures);
    w.endObject();
}

}  // namespace flt

// Ce que le runtime a de plus : une matrice, une image, un son, un objet que l'on nomme.
struct Matrice {
    int32_t rows() const { return 2; }
    int32_t cols() const { return 3; }
    double operator()(int32_t i, int32_t j) const { return i * 10 + j; }
};
struct Image {
    int32_t width() const { return 640; }
    int32_t height() const { return 480; }
};
struct Son {
    int64_t frames() const { return 44100; }
    int32_t rate() const { return 22050; }
    int32_t channels() const { return 2; }
};
struct File {
    std::string nom = "mesures";
};
std::string to_string(const File& f) { return "File « " + f.nom + " » (3)"; }
struct Inconnu {};

// Un sous-VI : deux blocs.
static double Moyenne(double a, double b)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Moyenne", {"n1", "n2"}, {"n1.out", "n2.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    const double somme = a + b;
    fl_dbg.out(0, somme); fl_dbg.at(1);
    const double moitie = somme / 2;
    fl_dbg.out(1, moitie); return moitie;
}

// Un bloc, un appel, une boucle de trois tours avec deux blocs dedans, un bloc.
static void Sequence()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Séquence", {"n1", "n2", "n3", "n4", "n5", "n6"}, {"n1.out", "n2.out", "n3:i", "n4.out", "n3.total"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0); dit("bloc n1");
    const double x = 3;
    fl_dbg.out(0, x); fl_dbg.at(1); dit("bloc n2");
    const double m = Moyenne(x, 5);
    fl_dbg.out(1, m); fl_dbg.at(2); dit("bloc n3");
    double total = 0;
    for (int32_t i = 0; i < 3; ++i) {
        fl::dbg::Turn fl_in_n3(fl_dbg, 2); fl_dbg.out(2, i); fl_dbg.at(3); dit("bloc n4, tour " + std::to_string(i));
        const double carre = i * i;
        fl_dbg.out(3, carre); fl_dbg.at(4); dit("bloc n5, tour " + std::to_string(i));
        total += carre;
    }
    fl_dbg.out(4, total); fl_dbg.at(5); dit("bloc n6");
}

// Une boucle dans une boucle, une valeur entre les deux ; puis une condition, dont le cadre a son bloc.
static void Imbriquees()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Imbriquées", {"n1", "n2", "n3", "n4", "n5", "n6", "n7"}, {"n1:i", "n2:i", "n4.out", "n2.total"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    for (int32_t i = 0; i < 2; ++i) {
        fl::dbg::Turn fl_in_n1(fl_dbg, 0); fl_dbg.out(0, i); fl_dbg.at(1);
        int32_t total = 0;
        for (int32_t j = 0; j < 3; ++j) {
            fl::dbg::Turn fl_in_n2(fl_dbg, 1); fl_dbg.out(1, j); fl_dbg.at(2);
            total += j;
        }
        fl_dbg.out(3, total); fl_dbg.at(3);
        fl_dbg.out(2, total + i);
    }
    fl_dbg.at(4);
    if (fl_unit.vi.size() > 1) {
        fl::dbg::Scope fl_in_n5(fl_dbg); fl_dbg.at(5); dit("bloc n6");
    }
    fl_dbg.at(6);
}

// Chaque sorte de valeur.
static void Valeurs()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Valeurs", {"n1"},
        {"bool", "i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64", "grand", "f32", "f64", "nan", "inf", "moins", "enum", "texte", "octets", "long", "coupe",
         "complexe", "tableau", "vrais", "million", "textes", "cluster", "clusters", "dict", "dicten", "matrice", "image", "son", "file", "nom long", "inconnu", "vide", "lignes", "jamais"}); fl::dbg::Frame fl_dbg(fl_unit);
    int k = 0;
    const auto garde = [&](const auto& v) { fl_dbg.out(k++, v); };
    garde(true);
    garde(static_cast<int8_t>(-5));
    garde(static_cast<uint8_t>(200));
    garde(static_cast<int16_t>(-30000));
    garde(static_cast<uint16_t>(60000));
    garde(static_cast<int32_t>(-2000000000));
    garde(static_cast<uint32_t>(4000000000u));
    garde(static_cast<int64_t>(-9007199254740992LL));
    garde(static_cast<uint64_t>(12));
    garde(static_cast<int64_t>(9007199254740993LL));
    garde(0.1f);
    garde(0.1);
    garde(std::nan(""));
    garde(std::numeric_limits<double>::infinity());
    garde(-std::numeric_limits<double>::infinity());
    garde(Couleur::Bleu);
    garde(std::string("été « \"a\\b\"\n»"));
    garde(std::string("\x01\xff\x00z", 4));
    garde(std::string(5000, 'x'));
    std::string accents;
    for (int n = 0; n < 3000; ++n) accents += "é";
    garde("a" + accents);
    garde(std::complex<double>(1.5, -2));
    garde(std::vector<double>{1, 2.5, -3});
    garde(std::vector<bool>{true, false, true});
    std::vector<int32_t> million(1000000);
    for (int32_t n = 0; n < 1000000; ++n) million[static_cast<std::size_t>(n)] = n;
    garde(million);
    garde(std::vector<std::string>{"a", "", "c"});
    garde(flt::Point{1.5, "origine", {1, 2, 3}});
    garde(std::vector<flt::Point>(200, flt::Point{2, "p", {7}}));
    garde(std::map<std::string, double>{{"un", 1}, {"deux", 2}});
    garde(std::map<int32_t, bool>{{-3, true}, {4, false}});
    garde(Matrice());
    garde(Image());
    garde(Son());
    garde(File());
    garde(File{"a" + accents});
    garde(Inconnu());
    garde(std::vector<double>());
    garde(std::vector<std::vector<int32_t>>{{1, 2}, {}, {3}});
    fl_dbg.at(0);
    dit("prêt");
}

// Une boucle qui dure, à qui l'on pose et retire des points d'arrêt en route.
static void Boucle(int tours)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Boucle", {"n1", "n2", "n3"}, {"n1:i", "n2.out", "n3.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    for (int32_t i = 0; i < tours; ++i) {
        fl::dbg::Turn fl_in_n1(fl_dbg, 0); fl_dbg.out(0, i); fl_dbg.at(1);
        const double y = i * 0.5;
        fl_dbg.out(1, y);
        if (i % 2 == 0) {
            fl::dbg::Scope fl_in_n3(fl_dbg); fl_dbg.at(2);
            fl_dbg.out(2, std::vector<double>(4, y));
        }
        dors(2);
    }
}

// La lecture d'une variable (n2) n'est pas un pas : le programme ne s'y arrête que pour un point d'arrêt. Ce qu'elle donne ici
// est un élément d'un tableau de booléens, qui n'est pas un bool.
static void Lecture()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Lecture", {"n1", "n2", "n3"}, {"n2.out", "n3.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    std::vector<bool> voyants{false, true, false};
    fl_dbg.at(0); dit("bloc n1");
    fl_dbg.pass(1);
    fl_dbg.out(0, voyants[1]); fl_dbg.at(2); dit("bloc n3");
    fl_dbg.out(1, voyants[2]);
}

static int Factorielle(int n)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Factorielle", {"n1", "n2"}, {"n1.out", "n2.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    fl_dbg.out(0, n);
    if (n <= 1) return 1;
    fl_dbg.at(1);
    const int f = static_cast<int>(static_cast<long long>(n) * Factorielle(n - 1) % 1000003);
    fl_dbg.out(1, f);
    return f;
}

// Un VI générique : une fonction par type, chacune avec son suivi, toutes sous le même nom.
template <typename T>
static T Double(const T& v)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Double", {"n1"}, {"n1.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    const T deux = v + v;
    fl_dbg.out(0, deux);
    return deux;
}
static void Generique()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Générique", {"n1", "n2", "n3"}, {"n1.out", "n2.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    fl_dbg.out(0, Double(int32_t{4})); fl_dbg.at(1);
    fl_dbg.out(1, Double(std::string("ab"))); fl_dbg.at(2);
    dit("bloc n3");
}

// Deux tâches, chacune dans son fil d'exécution, puis une boucle dont les tours se partagent deux fils. La première n'avance
// que quand la seconde est partie, et la seconde a des blocs à exécuter tant que la première n'a pas fini : où que l'on
// arrête l'une, l'autre est là pour s'arrêter aussi, même sur une machine chargée.
static void Taches()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Tâches", {"n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8"}, {"n2.out", "n4.out", "n5:i", "n6.out", "n9.out"}); fl::dbg::Frame fl_dbg(fl_unit);
    std::atomic<bool> premiere{false}, seconde{false}, finie{false};
    fl_dbg.out(4, 12); fl_dbg.at(0);
    std::thread a([&] {
        fl::dbg::Frame fl_dbg_n1(fl_dbg, 0, "Mesure");
        premiere = true;
        while (!seconde) dors(1);
        for (int k = 0; k < 4; ++k) {
            fl::dbg::Turn fl_in_n1(fl_dbg_n1, 0); fl_dbg_n1.at(1);
            fl_dbg_n1.out(0, Moyenne(k, k));
            dors(5);
        }
        finie = true;
    });
    while (!premiere) dors(1);
    fl_dbg.at(2);
    std::thread b([&] {
        fl::dbg::Frame fl_dbg_n3(fl_dbg, 2);
        seconde = true;
        for (int k = 0; k < 4; ++k) {
            fl::dbg::Turn fl_in_n3(fl_dbg_n3, 2); fl_dbg_n3.at(3);
            fl_dbg_n3.out(1, k * 100);
            dors(1);
        }
        while (!finie) {
            fl::dbg::Turn fl_in_n3(fl_dbg_n3, 2); fl_dbg_n3.at(7);
            dors(1);
        }
    });
    a.join();
    b.join();
    fl_dbg.at(4);
    std::atomic<int> suivant{0};
    std::atomic<bool> dernier{false};
    const auto tours = [&] {
        for (int i = suivant++; i < 6; i = suivant++) {
            {
                fl::dbg::Frame fl_dbg_n5(fl_dbg, 4); fl_dbg_n5.out(2, i); fl_dbg_n5.at(5);
                while (i == 4 && !dernier) dors(1);   // l'avant-dernier tour finit après le dernier
                fl_dbg_n5.out(3, std::to_string(i * i));
                dors(1);
            }
            if (i == 5) dernier = true;
        }
    };
    std::thread autre(tours);
    tours();
    autre.join();
    fl_dbg.at(6);
    dit("tâches finies");
}

// Le VI qui l'appelle : la pile d'une tâche continue par lui.
static void Appelant()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Appelant", {"n1"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    Taches();
}

static void Fautif(int n)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Fautif", {"n1", "n2"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    if (n == 0) throw std::runtime_error("la pompe est vide");
    fl_dbg.at(1);
    Fautif(n - 1);
}

static void Attrape()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Attrape", {"n1", "n2"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    try {
        Fautif(2);
    } catch (const std::exception&) {
    }
    fl_dbg.at(1);
}

// Le destructeur d'un objet est un VI. L'erreur qu'il lève s'arrête à lui : personne ne l'attend.
static void Libere(bool casse)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Libère", {"n1", "n2"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    Moyenne(1, 2);
    fl_dbg.at(1);
    if (casse) throw std::runtime_error("la vanne ne se ferme pas");
}
class Ressource {
public:
    explicit Ressource(bool casse) : casse_(casse) {}
    ~Ressource()
    {
        try {
            Libere(casse_);
        } catch (const std::exception&) {
        }
    }

private:
    bool casse_;
};

// Un objet disparaît pendant qu'une erreur remonte (cas 0, et 1 : il en lève une lui-même) ; ou avant, et l'erreur suivante est
// d'un bloc d'ici (cas 2).
static void Objet(int cas)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Objet", {"n1", "n2", "n3"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    fl_dbg.at(0);
    {
        const Ressource objet(cas > 0);
        fl_dbg.at(1);
        if (cas < 2) Fautif(1);
    }
    fl_dbg.at(2);
    throw std::runtime_error("le réservoir est vide");
}

// Ce qu'un autre programme appelle d'une DLL, un VI après l'autre : le premier échoue, le dernier aussi si on le veut.
static void Hote(bool rate)
{
    for (const int n : {0, 1, rate ? 0 : 1}) {
        try {
            if (n == 0) Fautif(2);
            else Moyenne(n, 3);
        } catch (const std::exception&) {
        }
    }
}

// Une boucle parallèle (n1) dont deux tours échouent, chacun à son bloc : n2 dans un autre fil d'exécution, n3 dans celui qui a
// lancé la boucle. Elle relance l'erreur du tour parti le premier, celui de n2, qu'il finisse le premier (cas 0) ou le dernier
// (cas 1). Cas 2 : cette erreur attrapée, la boucle recommence, et n3 échoue seul.
static void Tours(int cas)
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Tours", {"n1", "n2", "n3", "n4"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    std::atomic<int> pas{0};
    const auto tour = [&](int bloc, int part, int casse) {   // le pas où il part, celui où il échoue ; il en fait un chaque fois
        std::exception_ptr erreur;
        while (pas < part) dors(1);
        try {
            fl::dbg::Frame fl_dbg_n1(fl_dbg, 0); fl_dbg_n1.at(bloc);
            ++pas;
            while (pas < casse) dors(1);
            throw std::runtime_error("le tour a échoué");
        } catch (...) {
            erreur = std::current_exception();
        }
        ++pas;
        return erreur;
    };
    const auto boucle = [&](bool seul, bool dernier) {
        pas = seul ? 1 : 0;
        std::exception_ptr a;
        std::thread autre([&] {
            if (!seul) a = tour(1, 0, dernier ? 3 : 2);
        });
        const std::exception_ptr b = tour(2, 1, dernier ? 2 : 3 - (seul ? 1 : 0));
        autre.join();
        std::rethrow_exception(a ? a : b);
    };
    if (cas == 2) {
        fl_dbg.at(3);
        try {
            fl_dbg.at(0); fl_dbg.relay(0);
            boucle(false, false);
        } catch (const std::exception&) {
            fl_dbg.caught(3);
        }
    }
    fl_dbg.at(0); fl_dbg.relay(0);
    boucle(cas == 2, cas == 1);
}

// Deux tâches (n1, n2), attendues l'une après l'autre. Les deux échouent, à n3 : l'erreur de la première sort et est attrapée,
// personne n'apprend celle de la seconde. Relancée, la seconde échoue ailleurs, à n4.
static void Attendues()
{
    static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Attendues", {"n1", "n2", "n3", "n4", "n5"}, {}); fl::dbg::Frame fl_dbg(fl_unit);
    const auto tache = [&](int structure, int bloc) {
        fl_dbg.at(structure);
        return std::async(std::launch::async, [&fl_dbg, structure, bloc] {
            fl::dbg::Frame fl_dbg_t(fl_dbg, structure, nullptr); fl_dbg_t.at(bloc);
            throw std::runtime_error("la tâche a échoué");
        });
    };
    try {
        std::future<void> a = tache(0, 2);
        const std::future<void> b = tache(1, 2);
        b.wait();
        fl_dbg.relay(0); a.get();
    } catch (const std::exception&) {
        fl_dbg.caught(4);
    }
    std::future<void> b = tache(1, 3);
    fl_dbg.relay(1); b.get();
}

// Beaucoup d'appels et de tours, sur plusieurs fils à la fois : ce que coûte le débogage, et les courses (TSan).
static void Cadence(int fils, int tours)
{
    std::vector<std::thread> equipe;
    for (int f = 0; f < fils; ++f) {
        equipe.emplace_back([tours] {
            static fl::dbg::Unit& fl_unit = fl::dbg::unit("Banc", "Cadence", {"n1", "n2", "n3"}, {"n1:i", "n2.out", "n3.out"}); fl::dbg::Frame fl_dbg(fl_unit);
            double somme = 0;
            for (int32_t i = 0; i < tours; ++i) {
                fl::dbg::Turn fl_in_n1(fl_dbg, 0); fl_dbg.out(0, i); fl_dbg.at(1);
                somme += Moyenne(i, 1);
                fl_dbg.out(1, somme); fl_dbg.at(2);
                fl_dbg.out(2, std::to_string(i));
            }
        });
    }
    for (std::thread& t : equipe) t.join();
}

int main(int argc, char** argv)
{
    const std::string scene = argc > 1 ? argv[1] : "";
    const int n = argc > 2 ? std::atoi(argv[2]) : 0;
    if (scene == "sequence") Sequence();
    else if (scene == "imbriquees") Imbriquees();
    else if (scene == "valeurs") Valeurs();
    else if (scene == "boucle") Boucle(n);
    else if (scene == "factorielle") dit(std::to_string(Factorielle(n)));
    else if (scene == "lecture") Lecture();
    else if (scene == "generique") Generique();
    else if (scene == "taches") Taches();
    else if (scene == "appelant") Appelant();
    else if (scene == "attrape") Attrape();
    else if (scene == "hote") Hote(n > 0);
    else if (scene == "cadence") {
        const auto debut = std::chrono::steady_clock::now();
        Cadence(argc > 3 ? std::atoi(argv[3]) : 1, n);
        dit("durée " + std::to_string(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - debut).count()));
    } else if (scene == "erreur" || scene == "objet" || scene == "tours" || scene == "attendues") {
        try {
            if (scene == "objet") Objet(n);
            else if (scene == "tours") Tours(n);
            else if (scene == "attendues") Attendues();
            else Fautif(2);
        } catch (const std::exception& e) {
            dit(std::string("Erreur : ") + e.what());
            return 1;
        }
    } else if (scene == "enfant") {   // ce qu'un programme lancé par celui-ci reçoit de lui
        Moyenne(1, 2);
        const char* v = std::getenv("FILAIRE_DEBUG");
        dit(std::string("FILAIRE_DEBUG=") + (v ? v : "(absente)"));
    }
    dit("fini");
    return 0;
}
