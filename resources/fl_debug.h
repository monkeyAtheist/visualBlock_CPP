// fl_debug.h — déboguer un programme de Filaire sur son diagramme (après la 0.62) : les points d'arrêt, le pas à pas, les
// valeurs qui passent dans les fils. C++17, sans rien d'autre que la bibliothèque standard ; l'arrêt lui-même, le rendu des
// valeurs et le serveur local sont dans debug_transport.cpp. Copié tel quel dans build/gen quand le programme est compilé
// avec « Débogage » ; un programme optimisé n'en contient rien.
//
// Le code généré porte alors, sur ses propres lignes, des appels à ces classes :
//
//     static fl::dbg::Unit& fl_unit = fl::dbg::unit("Mesures", "Moyenne", {"n1", "n5"}, {"n1.out", "n5:i"});
//     fl::dbg::Frame fl_dbg(fl_unit);           // un appel du VI « Moyenne » du projet « Mesures »
//     fl_dbg.at(0);                             // avant le bloc n1 : le programme s'y arrête si on le lui a demandé
//     const double somme = a + b;
//     fl_dbg.out(0, somme);                     // ce qui vient de passer dans le fil
//     for (int32_t i = 0; i < n; ++i) {
//         fl::dbg::Turn fl_in_n5(fl_dbg, 1);    // un tour de la boucle n5
//         fl_dbg.out(1, i);
//     …
//     fl_dbg.relay(2); task_n7.join();          // une erreur qui sort d'ici vient du bloc de la tâche n7 qui l'a levée
//
// Rien ne se passe tant que l'éditeur ne le demande pas : la variable d'environnement FILAIRE_DEBUG, qu'il pose en lançant le
// programme, nomme le dossier de l'exécution, et ce dossier le projet que l'on débogue. Le même programme lancé à la main
// tourne sans s'arrêter, sans rien garder et sans ouvrir de port ; celui d'un autre projet aussi, qui appelle une DLL du
// projet débogué : elle seule est suivie.
//
// L'arrêt est général et coopératif : le fil d'exécution qui atteint un point d'arrêt s'arrête, et chacun des autres s'arrête
// à son prochain bloc. Un bloc commencé va jusqu'à son bout : une attente, une lecture. Le temps, lui, ne s'arrête pas.
//
// Une valeur gardée est une copie bornée (kKept éléments, kProbed sous une sonde), prise au passage : ni le tableau d'un
// million de points, ni l'objet que le fil désigne ne sont retenus.
#pragma once

#include <algorithm>
#include <atomic>
#include <complex>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <exception>
#include <initializer_list>
#include <map>
#include <mutex>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

namespace fl::dbg {

constexpr std::size_t kKept = 256;       // ce qu'on garde d'une valeur : autant d'éléments d'un tableau
constexpr std::size_t kProbed = 1000;    // sous une sonde
constexpr std::uint8_t kStop = 1;        // un point d'arrêt sur ce bloc, sur ce fil
constexpr std::uint8_t kProbe = 2;       // une sonde sur ce fil

// ------------------------------------------------------------------------------------------------------------------
// Garder une valeur
// ------------------------------------------------------------------------------------------------------------------

// La lettre d'un nombre : son type, tel que debug_transport.cpp le relit.
template <typename T>
constexpr char kindOf()
{
    if constexpr (std::is_same_v<T, bool>) return 'b';
    else if constexpr (std::is_same_v<T, float>) return 'f';
    else if constexpr (std::is_floating_point_v<T>) return 'd';
    else if constexpr (std::is_signed_v<T>) return sizeof(T) == 1 ? 'c' : sizeof(T) == 2 ? 's' : sizeof(T) == 4 ? 'i' : 'l';
    else return sizeof(T) == 1 ? 'C' : sizeof(T) == 2 ? 'S' : sizeof(T) == 4 ? 'I' : 'L';
}

// Une valeur, en octets, dans l'ordre où on l'écrit. Elle ne devient du JSON que si quelqu'un la lit : la garder ne coûte
// qu'une copie. Chaque élément prend sur ce qui reste (left_) ; quand il ne reste rien, la suite est omise, et la valeur dit
// combien elle avait d'éléments.
class Writer {
public:
    Writer(std::string& bytes, std::size_t room) : bytes_(bytes), left_(room) { bytes_.clear(); }

    bool room() const { return left_ > 0; }

    template <typename T>
    void number(T v)
    {
        bytes_ += kindOf<T>();
        raw(&v, sizeof v);
        take(1);
    }
    void complex(double re, double im)
    {
        bytes_ += 'x';
        raw(&re, sizeof re);
        raw(&im, sizeof im);
        take(1);
    }
    // Un texte : huit octets comptent pour un élément.
    void text(const char* data, std::size_t size)
    {
        const std::size_t kept = (std::min)(size, left_ * 8);
        bytes_ += '"';
        count(size);
        count(kept);
        raw(data, kept);
        take(1 + kept / 8);
    }
    void text(const std::string& s) { text(s.data(), s.size()); }
    // Des nombres côte à côte en mémoire.
    template <typename T>
    void numbers(const T* data, std::size_t size)
    {
        const std::size_t kept = (std::min)(size, left_);
        bytes_ += '(';
        bytes_ += kindOf<T>();
        count(size);
        count(kept);
        if (kept > 0) raw(data, kept * sizeof(T));
        take(1 + kept);
    }
    // Un tableau : ses éléments suivent, puis endArray. size : combien il en a, écrits ou non.
    void beginArray(std::size_t size)
    {
        bytes_ += '[';
        count(size);
        take(1);
    }
    void endArray() { bytes_ += ']'; }
    // Un objet (un cluster, un dictionnaire) : pour chaque membre, key puis sa valeur ; endObject à la fin.
    void beginObject(std::size_t size)
    {
        bytes_ += '{';
        count(size);
        take(1);
    }
    void key(const char* data, std::size_t size)
    {
        bytes_ += ':';
        count(size);
        raw(data, size);
    }
    void key(const std::string& s) { key(s.data(), s.size()); }
    void endObject() { bytes_ += '}'; }
    // Ce qui ne se montre que par son nom : une file, une liaison, un objet.
    void reference(const std::string& s)
    {
        const std::size_t kept = (std::min)(s.size(), std::size_t{400});
        bytes_ += 'r';
        count(kept);
        raw(s.data(), kept);
        take(1);
    }
    void omitted() { bytes_ += '?'; }

private:
    void raw(const void* data, std::size_t size) { bytes_.append(static_cast<const char*>(data), size); }
    void count(std::size_t n)
    {
        const std::uint64_t v = n;
        raw(&v, sizeof v);
    }
    void take(std::size_t n) { left_ -= (std::min)(n, left_); }

    std::string& bytes_;
    std::size_t left_;
};

namespace detail {

template <typename T>
struct IsVector : std::false_type {};
template <typename T, typename A>
struct IsVector<std::vector<T, A>> : std::true_type {};
template <typename T>
struct IsMap : std::false_type {};
template <typename K, typename V, typename C, typename A>
struct IsMap<std::map<K, V, C, A>> : std::true_type {};
template <typename T>
struct IsComplex : std::false_type {};
template <typename T>
struct IsComplex<std::complex<T>> : std::true_type {};

// Un cluster du projet : sa fonction fl_show est écrite avec son type (fl_types.h).
template <typename T, typename = void>
struct HasShow : std::false_type {};
template <typename T>
struct HasShow<T, std::void_t<decltype(fl_show(std::declval<Writer&>(), std::declval<const T&>()))>> : std::true_type {};

// Une matrice, une image, un son : reconnus à ce qu'ils savent dire, sans inclure leurs en-têtes.
template <typename T, typename = void>
struct IsMatrix : std::false_type {};
template <typename T>
struct IsMatrix<T, std::void_t<decltype(std::declval<const T&>().rows()), decltype(std::declval<const T&>().cols()), decltype(std::declval<const T&>()(0, 0))>>
    : std::true_type {};
template <typename T, typename = void>
struct IsImage : std::false_type {};
template <typename T>
struct IsImage<T, std::void_t<decltype(std::declval<const T&>().width()), decltype(std::declval<const T&>().height())>> : std::true_type {};
template <typename T, typename = void>
struct IsSound : std::false_type {};
template <typename T>
struct IsSound<T, std::void_t<decltype(std::declval<const T&>().frames()), decltype(std::declval<const T&>().rate()), decltype(std::declval<const T&>().channels())>>
    : std::true_type {};
template <typename T, typename = void>
struct HasText : std::false_type {};
template <typename T>
struct HasText<T, std::void_t<decltype(std::string(to_string(std::declval<const T&>())))>> : std::true_type {};

template <typename K>
std::string keyText(const K& k)
{
    if constexpr (std::is_enum_v<K>) return std::to_string(static_cast<long long>(k));
    else return std::to_string(k);
}
inline std::string keyText(const std::string& k) { return k; }

}  // namespace detail

template <typename T>
void show(Writer& w, const T& v)
{
    if (!w.room()) {
        w.omitted();
    } else if constexpr (std::is_enum_v<T>) {
        w.number(static_cast<std::underlying_type_t<T>>(v));
    } else if constexpr (std::is_arithmetic_v<T>) {
        w.number(v);
    } else if constexpr (std::is_same_v<T, std::string>) {
        w.text(v);
    } else if constexpr (detail::IsVector<T>::value) {
        using Item = typename T::value_type;
        if constexpr (std::is_arithmetic_v<Item> && !std::is_same_v<Item, bool>) {
            w.numbers(v.data(), v.size());
        } else {
            w.beginArray(v.size());
            for (std::size_t k = 0; k < v.size() && w.room(); ++k) {
                // Un std::vector<bool> ne donne pas de référence à ses éléments : chacun passe par une copie.
                if constexpr (std::is_same_v<Item, bool>) w.number(static_cast<bool>(v[k]));
                else show(w, v[k]);
            }
            w.endArray();
        }
    } else if constexpr (detail::IsMap<T>::value) {
        w.beginObject(v.size());
        for (const auto& entry : v) {
            if (!w.room()) break;
            w.key(detail::keyText(entry.first));
            show(w, entry.second);
        }
        w.endObject();
    } else if constexpr (detail::IsComplex<T>::value) {
        w.complex(static_cast<double>(v.real()), static_cast<double>(v.imag()));
    } else if constexpr (detail::HasShow<T>::value) {
        fl_show(w, v);
    } else if constexpr (detail::IsMatrix<T>::value) {
        w.beginArray(static_cast<std::size_t>(v.rows()));
        for (int32_t i = 0; i < v.rows() && w.room(); ++i) {
            w.beginArray(static_cast<std::size_t>(v.cols()));
            for (int32_t j = 0; j < v.cols() && w.room(); ++j) w.number(v(i, j));
            w.endArray();
        }
        w.endArray();
    } else if constexpr (detail::IsImage<T>::value) {
        w.beginObject(2);
        w.key("w", 1);
        w.number(static_cast<int32_t>(v.width()));
        w.key("h", 1);
        w.number(static_cast<int32_t>(v.height()));
        w.endObject();
    } else if constexpr (detail::IsSound<T>::value) {
        w.beginObject(3);
        w.key("n", 1);
        w.number(static_cast<int64_t>(v.frames()));
        w.key("fe", 2);
        w.number(static_cast<int32_t>(v.rate()));
        w.key("voies", 5);
        w.number(static_cast<int32_t>(v.channels()));
        w.endObject();
    } else if constexpr (detail::HasText<T>::value) {
        w.reference(to_string(v));
    } else {
        w.omitted();
    }
}

// ------------------------------------------------------------------------------------------------------------------
// Un VI, ses appels, leurs valeurs
// ------------------------------------------------------------------------------------------------------------------

// La dernière valeur d'un fil du diagramme. Un nombre tient dans « bits », que le serveur lit sans verrou ; le reste est dans
// « bytes », sous le verrou des valeurs de l'appel.
struct Slot {
    std::atomic<std::uint64_t> bits{0};
    std::atomic<std::uint64_t> passes{0};   // combien de valeurs y sont passées
    std::atomic<std::uint64_t> turn{0};     // le tour de boucle, ou l'appel, où la dernière est passée
    std::atomic<char> kind{0};              // zéro : rien encore ; '*' : voir bytes ; sinon la lettre d'un nombre (kindOf)
    std::string bytes;
};

// Les valeurs d'un appel d'un VI. Après l'appel elles restent, pour qui les lit à la fin ; l'appel suivant les reprend.
// Ce que l'appel lance dans un autre fil d'exécution (une tâche, un tour d'une boucle parallèle) a les siennes : elles
// passent, à la fin, à ce qui l'a lancé.
struct Values {
    explicit Values(std::size_t wires) : slots(new Slot[wires]) {}
    ~Values() { delete[] slots; }
    Values(const Values&) = delete;
    Values& operator=(const Values&) = delete;
    std::mutex mu;
    Slot* const slots;
    const Values* over = nullptr;   // celles de ce qui l'a lancé ; nul : un appel
    std::uint64_t since = 0;        // et alors le numéro de ce corps
};

// Un VI compilé : ses blocs, ses fils — chacun désigné par ce qui le remplit, « n1.out », ou « n5:i » pour ce qu'une
// structure donne à son intérieur —, et ce qu'on y a posé. Jamais détruit : un fil d'exécution peut encore s'en servir quand
// le programme finit.
struct Unit {
    std::string vi;
    std::vector<std::string> nodes;
    std::vector<std::string> wires;
    std::atomic<std::uint8_t>* stops = nullptr;   // un par bloc : kStop. Nul : son projet n'est pas celui que l'on débogue
    std::atomic<std::uint8_t>* taps = nullptr;    // un par fil : kStop, kProbe
    std::atomic<std::uint64_t> last{0};           // le numéro de son dernier appel
    std::mutex mu;                                // ce qui suit
    std::vector<Values*> active;                  // les valeurs des appels et des corps en cours, le plus récent à la fin
    std::vector<Values*> idle;                    // celles des appels finis, le dernier à la fin
    std::vector<std::uint64_t> retired;           // les passages comptés par des valeurs qu'on n'a pas gardées
};

// Le VI que décrit cette fonction, et son projet. Appelée une fois par fonction générée ; un VI générique, ou exécuté depuis
// sa face-avant, en a plusieurs, qui portent le même nom.
Unit& unit(const char* project, const char* vi, std::initializer_list<const char*> nodes, std::initializer_list<const char*> wires);

// ------------------------------------------------------------------------------------------------------------------
// L'exécution
// ------------------------------------------------------------------------------------------------------------------

class Frame;

// Le bloc d'où une erreur est partie. unit nul : aucun.
struct Origin {
    const Unit* unit = nullptr;
    int node = -1;
};

// Un fil d'exécution qui est dans un VI. depth et failed ne sont touchés que par lui.
struct Thread {
    std::mutex mu;               // top
    Frame* top = nullptr;        // le VI où il est ; les appelants suivent (Frame::up_)
    int depth = 0;               // les VI et les structures où il est entré
    int id = 0;
    bool stopped = false;        // il attend qu'on le relance (sous le verrou de la session)
    Origin failed;               // une erreur remonte d'un VI qui vient de finir ; un bloc qui commence l'oublie
};

inline std::atomic<int> gSignal{0};                // non nul : chaque bloc demande s'il doit s'arrêter
inline std::atomic<std::uint64_t> gSerial{0};      // les appels et les tours de boucle, numérotés dans l'ordre

inline std::uint64_t nextSerial() { return gSerial.fetch_add(1, std::memory_order_relaxed) + 1; }

class Turn;

// Un appel d'un VI, ou, dans ce VI, le corps qu'un autre fil d'exécution déroule (une tâche, un tour d'une boucle parallèle).
class Frame {
public:
    explicit Frame(Unit& of) : unit_(of)
    {
        if (of.stops) enter(nullptr, -1);
    }
    // Un tour de la boucle parallèle node.
    Frame(Frame& parent, int node) : unit_(parent.unit_)
    {
        if (parent.thread_) enter(&parent, node);
    }
    // La tâche node, et son nom si elle en a un.
    Frame(Frame& parent, int node, const char* name) : unit_(parent.unit_), name_(name), task_(true)
    {
        if (parent.thread_) enter(&parent, node);
    }
    ~Frame()
    {
        if (thread_) leave();
    }
    Frame(const Frame&) = delete;
    Frame& operator=(const Frame&) = delete;

    // Avant le bloc : celui où l'on est, et peut-être l'arrêt.
    void at(int node)
    {
        if (!thread_) return;
        node_.store(node, std::memory_order_relaxed);
        thread_->failed.unit = nullptr;
        if (gSignal.load(std::memory_order_relaxed) != 0 || unit_.stops[static_cast<std::size_t>(node)].load(std::memory_order_relaxed) != 0) halt(node, -1);
    }

    // Avant ce qui n'est pas un pas : la lecture d'une variable. Le programme ne s'y arrête que pour un point d'arrêt.
    void pass(int node)
    {
        if (!thread_) return;
        node_.store(node, std::memory_order_relaxed);
        thread_->failed.unit = nullptr;
        if (unit_.stops[static_cast<std::size_t>(node)].load(std::memory_order_relaxed) != 0) halt(node, -1);
    }

    // Après lui : ce qui vient de passer dans un de ses fils.
    template <typename T>
    void out(int wire, const T& v)
    {
        if (!thread_) return;
        const std::size_t k = static_cast<std::size_t>(wire);
        const std::uint8_t tap = unit_.taps[k].load(std::memory_order_relaxed);
        Slot& slot = values_->slots[k];
        if constexpr (std::is_enum_v<T>) {
            keep(slot, static_cast<std::underlying_type_t<T>>(v));
        } else if constexpr (std::is_arithmetic_v<T>) {
            keep(slot, v);
        } else if constexpr (std::is_same_v<T, std::vector<bool>::reference>) {
            keep(slot, static_cast<bool>(v));   // un élément d'un tableau de booléens
        } else {
            const std::lock_guard<std::mutex> lock(values_->mu);
            Writer w(slot.bytes, (tap & kProbe) != 0 ? kProbed : kKept);
            show(w, v);
            slot.kind.store('*', std::memory_order_relaxed);
        }
        slot.turn.store(turn_, std::memory_order_relaxed);
        slot.passes.fetch_add(1, std::memory_order_release);
        if ((tap & kStop) != 0) halt(-1, wire);
    }

    // La gestion d'erreur node vient d'attraper une erreur : d'où elle part est retenu, pour le cas où elle la relancerait.
    void caught(int node)
    {
        if (thread_) keepError(node);
    }

    // Ce qui suit attend la structure node, ou relance ce qu'elle a retenu : une erreur qui sort de là est la sienne. Celle d'une
    // tâche, d'un tour d'une boucle parallèle, née dans un autre fil d'exécution ; celle que la gestion d'erreur a attrapée.
    void relay(int node)
    {
        if (!thread_) return;
        node_.store(-2 - node, std::memory_order_relaxed);
        thread_->failed.unit = nullptr;
    }

private:
    friend class Turn;
    friend class Scope;
    friend struct Session;

    template <typename T>
    static void keep(Slot& slot, T v)
    {
        std::uint64_t bits = 0;
        std::memcpy(&bits, &v, sizeof v);
        slot.bits.store(bits, std::memory_order_relaxed);
        slot.kind.store(kindOf<T>(), std::memory_order_relaxed);
    }
    // Une erreur passée par une structure : le bloc d'où elle est partie.
    struct Failure {
        int structure;
        std::uint64_t since;               // le numéro du corps qui l'a levée
        Origin from;
    };
    void enter(Frame* parent, int node);
    void leave();
    void hand();
    void halt(int node, int wire);
    void keepError(int node);
    Origin rising();
    void remember(const Failure& failure);
    void forget(int structure);
    // Le bloc où l'on est, ou la structure que l'on attend (relay).
    int place() const
    {
        const int at = node_.load(std::memory_order_relaxed);
        return at < -1 ? -2 - at : at;
    }

    Unit& unit_;
    const char* const name_ = nullptr;     // celui d'une tâche, si elle en a un
    const bool task_ = false;
    Thread* thread_ = nullptr;             // nul : on ne débogue pas
    Values* values_ = nullptr;
    Frame* up_ = nullptr;                  // l'appelant, dans le même fil d'exécution
    Frame* parent_ = nullptr;              // l'appel qui a lancé ce corps, dans un autre
    int origin_ = -1;                      // et la structure d'où il l'a lancé
    const int failures_ = std::uncaught_exceptions();   // les erreurs qui remontaient déjà en entrant (le destructeur d'un objet)
    Origin before_;                        // et le bloc d'où partait la dernière
    std::vector<Failure> below_;           // les erreurs des structures de ce corps (sous le verrou du VI)
    std::uint64_t call_ = 0;               // le numéro de cet appel
    std::uint64_t base_ = 0;               // celui de ce corps : l'appel, ou ce qu'un autre fil d'exécution en déroule
    std::uint64_t turn_ = 0;               // celui du tour en cours, ou de ce corps hors d'une boucle
    const Turn* turns_ = nullptr;          // les tours en cours, le plus intérieur d'abord
    std::atomic<int> node_{-1};            // le bloc où l'on est ; -2 - n : ce qui suit attend la structure n (relay)
    std::atomic<int> wire_{-1};            // le fil où l'on s'est arrêté, s'il en est la cause
};

// Un cadre d'une structure : le pas à pas sait ainsi qu'on y est entré.
class Scope {
public:
    explicit Scope(Frame& frame) : thread_(frame.thread_)
    {
        if (thread_) ++thread_->depth;
    }
    ~Scope()
    {
        if (thread_) --thread_->depth;
    }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;

private:
    Thread* thread_;
};

// Un tour d'une boucle : un cadre dont les valeurs ne sont pas celles du tour d'avant.
class Turn {
public:
    Turn(Frame& frame, int node) : frame_(frame), node_(node)
    {
        if (!frame.thread_) return;
        up_ = frame.turns_;
        serial_ = nextSerial();
        frame.turns_ = this;
        frame.turn_ = serial_;
        ++frame.thread_->depth;
    }
    ~Turn()
    {
        if (!frame_.thread_) return;
        frame_.turns_ = up_;
        frame_.turn_ = up_ ? up_->serial_ : frame_.base_;
        --frame_.thread_->depth;
    }
    Turn(const Turn&) = delete;
    Turn& operator=(const Turn&) = delete;

private:
    friend struct Session;
    Frame& frame_;
    const Turn* up_ = nullptr;
    int node_;
    std::uint64_t serial_ = 0;
};

}  // namespace fl::dbg
