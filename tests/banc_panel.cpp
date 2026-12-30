// banc_panel.cpp — banc de la face-avant d'un programme (0.59) : un petit « VI » écrit à la main, dont les variables sont
// des commandes et des indicateurs (fl_panel.h), que les essais règlent et lisent par le serveur local.
//
// Chaque tour (5 ms) recopie chaque commande dans l'indicateur « e_<nom> » ; « tours » compte les tours, « armes » les
// lectures où le bouton « go » était vrai. Le banc finit quand la commande « stop » est vraie, ou après le nombre de
// tours donné par --tours=N ; il rend le code donné par --code=N. Avec --local, une commande et un indicateur de plus
// vivent le temps d'une fonction, puis disparaissent. Avec --boites, il ouvre d'abord trois boîtes de dialogue (0.61) : un
// message, une question, une saisie, et écrit ce qu'on y a répondu. Avec --images, trois indicateurs portent une image
// (après la 0.62) : « photo », celle que la commande « motif » demande ; « film », que chaque tour remplit d'un autre gris ;
// « passage », avec --local aussi, le temps d'une fonction.
#define FLRT_COMPLEX
#define FLRT_DICT
#define FLRT_TASKS
#define FLRT_PANEL_MATRIX
#define FLRT_PANEL_IMAGE
#include "fl_runtime.h"
#include "fl_panel.h"
#include "fl_dialog.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <memory>
#include <thread>

namespace flt {

enum class Etat : int32_t { Arret = 0, Marche = 1, Defaut = 7 };

inline void panel_put(std::string& o, const Etat& v) { flrt::panel_put(o, static_cast<int32_t>(v)); }
inline bool panel_get(const flrt::JsonValue& j, Etat& v, std::string& why)
{
    int32_t n = 0;
    if (!flrt::panel_get(j, n, why)) return false;
    if (n != 0 && n != 1 && n != 7) {
        why = "ce n'est pas une valeur de « État »";
        return false;
    }
    v = static_cast<Etat>(n);
    return true;
}

struct Mesure {
    std::string voie;
    double valeur = 0;
    std::vector<int32_t> points;
    Etat etat = Etat::Arret;
};
inline bool operator==(const Mesure& a, const Mesure& b) { return a.voie == b.voie && a.valeur == b.valeur && a.points == b.points && a.etat == b.etat; }

inline void panel_put(std::string& o, const Mesure& v)
{
    o += "{\"f1\":";
    flrt::panel_put(o, v.voie);
    o += ",\"f2\":";
    flrt::panel_put(o, v.valeur);
    o += ",\"f3\":";
    flrt::panel_put(o, v.points);
    o += ",\"f4\":";
    panel_put(o, v.etat);
    o += "}";
}
inline bool panel_get(const flrt::JsonValue& j, Mesure& v, std::string& why)
{
    if (j.kind != flrt::JsonKind::Object) {
        why = "un cluster est attendu";
        return false;
    }
    if (const flrt::JsonValue* f = flrt::panel_member(j, "f1"); f && !flrt::panel_get(*f, v.voie, why)) return false;
    if (const flrt::JsonValue* f = flrt::panel_member(j, "f2"); f && !flrt::panel_get(*f, v.valeur, why)) return false;
    if (const flrt::JsonValue* f = flrt::panel_member(j, "f3"); f && !flrt::panel_get(*f, v.points, why)) return false;
    if (const flrt::JsonValue* f = flrt::panel_member(j, "f4"); f && !panel_get(*f, v.etat, why)) return false;
    return true;
}

}  // namespace flt

namespace {

template <typename T>
struct Pair {
    Pair(const char* name, T initial = T{}) : echo_name(std::string("e_") + name), in(name, name, initial), out(echo_name.c_str(), echo_name.c_str(), initial) {}
    void turn()
    {
        const T v = in;
        out = v;
    }
    std::string echo_name;
    flrt::Control<T> in;
    flrt::Indicator<T> out;
};

void local_part(int turns)
{
    flrt::Control<double> gain("l_gain", "gain local", 2.0);
    flrt::Indicator<double> produit("l_produit", "produit local", 0.0);
    for (int k = 0; k < turns; ++k) {
        const double g = gain;
        produit = g * k;
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
}

// L'image d'un motif : vide pour zéro ; sinon des pixels qu'un calcul donne, que les essais refont (tests/test_panel_transport.py).
flrt::Image drawn(int motif)
{
    if (motif <= 0) return flrt::Image();
    fl::img::Raster r;
    r.width = 3 * motif + 2;
    r.height = 2 * motif + 1;
    for (int y = 0; y < r.height; ++y)
        for (int x = 0; x < r.width; ++x)
            for (const int v : {x * 37 + y * 11 + motif * 5, x * 7 + y * 53 + motif * 3, x * y + motif, (x + y) % 4 == 0 ? 0 : x * 29 + y * 17 + motif * 41}) r.rgba.push_back(static_cast<std::uint8_t>(v & 255));
    return flrt::Image(std::move(r));
}

struct Pictures {
    void turn(int t)
    {
        photo = drawn(motif);
        film = flrt::Image();   // personne d'autre ne voit plus ces pixels, sauf la page qui les lirait : ils se changent sur place
        fl::img::Raster& r = frame.edit();
        r.width = 160;
        r.height = 120;
        r.rgba.assign(160u * 120u * 4u, static_cast<std::uint8_t>(t & 255));
        film = frame;
    }
    flrt::Control<int32_t> motif{"motif", "motif", 0};
    flrt::Indicator<flrt::Image> photo{"photo", "photo"};
    flrt::Indicator<flrt::Image> film{"film", "film"};
    flrt::Image frame;
};

}  // namespace

int main(int argc, char** argv)
{
    int turns = -1;
    int code = 0;
    bool local = false;
    bool fast = false;
    bool trace = false;
    bool boxes = false;
    bool images = false;
    for (int k = 1; k < argc; ++k) {
        if (std::strncmp(argv[k], "--tours=", 8) == 0) turns = std::atoi(argv[k] + 8);
        if (std::strncmp(argv[k], "--code=", 7) == 0) code = std::atoi(argv[k] + 7);
        if (std::strcmp(argv[k], "--local") == 0) local = true;
        if (std::strcmp(argv[k], "--vite") == 0) fast = true;
        if (std::strcmp(argv[k], "--trace") == 0) trace = true;
        if (std::strcmp(argv[k], "--boites") == 0) boxes = true;
        if (std::strcmp(argv[k], "--images") == 0) images = true;
    }
    const bool panel = fl::panel::open(argc, argv);
    Pair<bool> b("b");
    Pair<int8_t> i8("i8");
    Pair<uint8_t> u8("u8");
    Pair<int16_t> i16("i16");
    Pair<uint16_t> u16("u16");
    Pair<int32_t> i32("i32", 42);
    Pair<uint32_t> u32("u32");
    Pair<int64_t> i64("i64");
    Pair<uint64_t> u64("u64");
    Pair<float> f32("f32");
    Pair<double> f64("f64", 1.5);
    Pair<std::string> s("s", "départ");
    Pair<flrt::Complex> c("c");
    Pair<flt::Etat> e("e", flt::Etat::Marche);
    Pair<flt::Mesure> m("m");
    Pair<flrt::Matrix> mat("mat");
    Pair<std::vector<double>> af("af", {1.0, 2.5});
    Pair<std::vector<bool>> ab("ab");
    Pair<std::vector<std::string>> as("as");
    Pair<std::vector<std::vector<int32_t>>> a2("a2");
    Pair<std::vector<flt::Mesure>> am("am");
    Pair<std::map<std::string, double>> ds("ds");
    Pair<std::map<int32_t, std::string>> di("di");
    flrt::Control<bool> go("go", "go", false);
    flrt::Control<bool> stop("stop", "stop", false);
    flrt::Indicator<int32_t> tours("tours", "tours", 0);
    flrt::Indicator<int32_t> armes("armes", "armes", 0);
    // Pour la trace (0.60), avec --trace : « onde » vaut la moitié du tour, sauf un tour sur sept où elle n'est pas un
    // nombre ; « fixe » reçoit 3 à chaque tour. Tracées (init.json, « traced »), chacune de leurs écritures est un point.
    flrt::Indicator<double> onde("onde", "onde", 0.0);
    flrt::Indicator<int32_t> fixe("fixe", "fixe", 0);
    std::unique_ptr<Pictures> pictures;
    if (images) pictures = std::make_unique<Pictures>();
    fl::panel::start();
    std::printf("banc : %s, port %d\n", panel ? "face-avant" : "sans face-avant", fl::panel::port());
    std::fflush(stdout);

    if (boxes) {
        flrt::dialog_message("Prêt ?", "Banc");
        const bool yes = flrt::dialog_question("Continuer ?", "", "", "Plus tard", "banc");
        bool validated = false;
        const std::string typed = flrt::dialog_input("Votre nom", "Saisie", "personne", validated);
        std::printf("banc : boîtes : %s, « %s »%s\n", yes ? "oui" : "non", typed.c_str(), validated ? "" : " (annulée)");
        std::fflush(stdout);
    }
    if (local) local_part(40);
    if (local && images) {
        flrt::Indicator<flrt::Image> passage("passage", "passage");
        passage = drawn(3);
    }
    int armed = 0;
    for (int t = 1; turns < 0 || t <= turns; ++t) {
        b.turn(); i8.turn(); u8.turn(); i16.turn(); u16.turn(); i32.turn(); u32.turn(); i64.turn(); u64.turn(); f32.turn(); f64.turn();
        s.turn(); c.turn(); e.turn(); m.turn(); mat.turn(); af.turn(); ab.turn(); as.turn(); a2.turn(); am.turn(); ds.turn(); di.turn();
        if (go) armes = ++armed;
        if (pictures) pictures->turn(t);
        tours = t;
        if (trace) {
            onde = t % 7 == 0 ? std::nan("") : t * 0.5;
            fixe = 3;
        }
        if (stop) break;
        if (!fast) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    const int32_t done = tours;
    std::printf("banc : fini après %d tours, %d lectures armées\n", done, armed);
    std::fflush(stdout);
    fl::panel::finish(code);
    return code;
}
