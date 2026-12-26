// fl_object.h — les objets des classes du projet (0.41) : une référence comptée, flrt::Ref<T>.
//
// Une classe du projet devient une class C++ de l'espace flt, qui hérite de flrt::Object. Son fil porte une
// référence à un objet : ses copies désignent le même objet, comme celles d'une file d'attente ou d'une liaison.
//
// Un objet vit dans une cellule que partagent toutes les références qui le désignent :
//   - « Instancier » crée l'objet et sa cellule (make), puis exécute le diagramme « Constructeur » de la classe s'il en
//     a un ; si ce diagramme lève une erreur, l'objet est perdu, sans que son destructeur s'exécute, comme en C++ ;
//   - se servir de l'objet (use) le tient le temps d'un appel ou d'une lecture : une référence vide, ou à un objet
//     détruit, lève une erreur de code −12 ;
//   - « Détruire » (destroy) exécute le diagramme « Destructeur » de la classe, puis vide la cellule : toutes les
//     références le voient. L'objet lui-même disparaît à la fin du dernier appel en cours, s'il y en a un ;
//   - quand la dernière référence disparaît, l'objet est détruit s'il ne l'a pas été, et son diagramme « Destructeur »
//     s'exécute alors ; une erreur qu'il lève n'a plus personne à qui remonter : elle est écrite sur la sortie
//     d'erreur, et le programme continue.
// Deux objets qui se désignent l'un l'autre par leurs attributs ne disparaissent jamais seuls : « Détruire » rompt
// le cercle.
//
// L'héritage (0.44). Une classe dérivée hérite de sa classe de base, qui hérite de flrt::Object : une référence à
// l'objet dérivé devient d'elle-même une référence à sa base (Ref<Base> se construit d'une Ref<Derivee>), la cellule
// restant la même. Une interface est une classe abstraite qui n'hérite pas de flrt::Object : se servir de l'objet par
// elle passe par dynamic_pointer_cast. « Détruire » et la disparition de l'objet exécutent les destructeurs de toute sa
// chaîne, de la classe de l'objet jusqu'à la base : fl_fermer, virtuelle, que chaque classe qui a un diagramme
// « Destructeur » redéfinit.
//
// Une classe à instance unique (0.47) : son objet, créé au premier appel de Classe::fl_instance() par make_single, est
// gardé jusqu'à la fin du programme ; « Détruire » le refuse. Son diagramme « Destructeur » s'exécute alors, comme celui
// d'un objet qu'une variable globale désigne.
#pragma once

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <type_traits>
#include <utility>
#ifdef FLRT_TASKS
#include <mutex>
#endif

#include "fl_runtime.h"

namespace flrt {

constexpr int32_t kObjectError = -12;   // un objet détruit, ou aucun objet, là où il en faut un

class Object;
template <typename T>
class Ref;

namespace object_detail {

// La cellule d'un objet : elle survit à l'objet tant qu'une référence la désigne.
struct Cell {
    std::shared_ptr<Object> object;   // vide : l'objet est détruit
    const char* cls = "";             // le nom de sa classe, pour les messages
    uint64_t number = 0;              // son numéro dans sa classe, à partir de 1
    bool closing = false;             // « Détruire » a commencé
    bool single = false;              // l'instance unique de sa classe (0.47) : « Détruire » la refuse
#ifdef FLRT_TASKS
    std::mutex lock;                  // ne garde que les trois champs qui précèdent, jamais un appel
#endif
};

inline std::shared_ptr<Object> held(Cell& c)
{
#ifdef FLRT_TASKS
    const std::lock_guard<std::mutex> guard(c.lock);
#endif
    return c.object;
}

// « objet « Capteur » n° 3 »
inline std::string name_of(const Cell& c) { return std::string("objet « ") + c.cls + " » n° " + std::to_string(c.number); }

inline std::string where_of(const char* where) { return where ? std::string(where) : std::string(); }

// Le numéro du prochain objet de la classe T.
template <typename T>
inline uint64_t next_number()
{
    static std::atomic<uint64_t> count{0};
    return ++count;
}

}  // namespace object_detail

// La base de toute classe du projet : la cellule de l'objet, pour « Cet objet », et le destructeur virtuel. Un objet ne
// se copie pas : son fil en porte une référence.
class Object {
public:
    Object() = default;
    Object(const Object&) = delete;
    Object& operator=(const Object&) = delete;
    virtual ~Object() = default;

protected:
    // Le diagramme « Destructeur » a déjà été exécuté, ou ne doit pas l'être : « Détruire » l'a fait, ou le diagramme
    // « Constructeur » a échoué. Le destructeur C++ ne le refait pas.
    bool fl_closed_ = false;

    // Les diagrammes « Destructeur » de la chaîne de l'objet (0.44) : la classe qui en a un redéfinit cette fonction, qui
    // exécute le sien, puis ceux de sa base. Rien ici : flrt::Object n'a pas de diagramme.
    virtual void fl_fermer() {}

private:
    std::weak_ptr<object_detail::Cell> fl_cell_;

    template <typename T>
    friend class Ref;
    template <typename T, typename Init>
    friend Ref<T> make(Init&& init, const char* where);
    template <typename T, typename Init>
    friend Ref<T> make_single(Init&& init, const char* where);
    template <typename T>
    friend Ref<T> self(const T* object);
    template <typename T>
    friend void destroy(const Ref<T>& r, const char* where);
};

// Une référence à un objet de la classe T ; vide, elle ne désigne rien (une variable de ce type, avant « Instancier »).
// Une référence à un objet d'une classe dérivée de T, ou qui implémente l'interface T (0.44), en devient une, sans rien
// changer : elle désigne le même objet.
template <typename T>
class Ref {
public:
    Ref() = default;
    template <typename U, typename = std::enable_if_t<std::is_base_of<T, U>::value && !std::is_same<T, U>::value>>
    Ref(const Ref<U>& other) : cell(other.cell)
    {
    }
    std::shared_ptr<object_detail::Cell> cell;
};

// Deux références sont égales si elles désignent le même objet, par la même classe ou non (0.44).
template <typename A, typename B>
inline bool operator==(const Ref<A>& a, const Ref<B>& b)
{
    return a.cell == b.cell;
}

template <typename A, typename B>
inline bool operator!=(const Ref<A>& a, const Ref<B>& b)
{
    return a.cell != b.cell;
}

// « Instancier » : un objet neuf, ses attributs à leur valeur initiale, puis init(objet), qui exécute le diagramme
// « Constructeur » de la classe s'il en a un. S'il lève une erreur, l'objet est perdu et l'erreur continue son chemin.
template <typename T, typename Init>
inline Ref<T> make(Init&& init, const char* where)
{
    std::shared_ptr<object_detail::Cell> cell = std::make_shared<object_detail::Cell>();
    std::shared_ptr<T> object = std::make_shared<T>();
    object->fl_cell_ = cell;
    cell->cls = T::fl_name;
    cell->number = object_detail::next_number<T>();
    cell->object = object;
    Ref<T> r;
    r.cell = cell;
    try {
        init(*object);
    } catch (...) {
        object->fl_closed_ = true;
        {
#ifdef FLRT_TASKS
            const std::lock_guard<std::mutex> guard(cell->lock);
#endif
            cell->object.reset();
        }
        throw;
    }
    (void)where;
    return r;
}

// Une classe sans diagramme « Constructeur ».
template <typename T>
inline Ref<T> make(const char* where)
{
    return make<T>([](T&) {}, where);
}

// L'instance unique d'une classe (0.47), que Classe::fl_instance() crée une fois et garde : un objet comme un autre, que
// « Détruire » refuse de libérer.
template <typename T, typename Init>
inline Ref<T> make_single(Init&& init, const char* where)
{
    Ref<T> r = make<T>(std::forward<Init>(init), where);
    r.cell->single = true;
    return r;
}

template <typename T>
inline Ref<T> make_single(const char* where)
{
    return make_single<T>([](T&) {}, where);
}

// Se servir de l'objet : ce que rend use le tient jusqu'à la fin de l'instruction qui s'en sert. Par une interface (0.44),
// qui n'hérite pas de flrt::Object, l'objet se retrouve par dynamic_pointer_cast : il l'implémente, sans quoi la référence
// n'aurait pas pu la désigner.
template <typename T>
inline std::shared_ptr<T> use(const Ref<T>& r, const char* where)
{
    if (!r.cell)
        throw Error(kObjectError, "aucun objet : rien n'a été instancié sur ce fil", object_detail::where_of(where));
    std::shared_ptr<Object> o = object_detail::held(*r.cell);
    if (!o) throw Error(kObjectError, object_detail::name_of(*r.cell) + " détruit : « Détruire » l'a libéré", object_detail::where_of(where));
    if constexpr (std::is_base_of<Object, T>::value) return std::static_pointer_cast<T>(o);
    else return std::dynamic_pointer_cast<T>(o);
}

// « Cet objet » : la référence qui désigne l'objet sur lequel s'exécute un membre de sa classe. Pendant que l'objet
// disparaît sans « Détruire » (son diagramme « Destructeur », quand la dernière référence a disparu), elle est vide.
template <typename T>
inline Ref<T> self(const T* object)
{
    Ref<T> r;
    r.cell = object->fl_cell_.lock();
    return r;
}

// « Détruire » : les diagrammes « Destructeur » de la chaîne de l'objet, de sa classe à sa base (fl_fermer, 0.44), puis
// l'objet est libéré. Même si l'un d'eux lève une erreur, l'objet est détruit ; l'erreur continue son chemin. Par sa
// base ou par une interface, ce sont ceux de la classe de l'objet, qui n'est pas forcément T.
template <typename T>
inline void destroy(const Ref<T>& r, const char* where)
{
    if (!r.cell)
        throw Error(kObjectError, "aucun objet : rien n'a été instancié sur ce fil", object_detail::where_of(where));
    std::shared_ptr<Object> object = object_detail::held(*r.cell);
    if (!object) throw Error(kObjectError, object_detail::name_of(*r.cell) + " détruit : « Détruire » l'a libéré", object_detail::where_of(where));
    {
#ifdef FLRT_TASKS
        const std::lock_guard<std::mutex> guard(r.cell->lock);
#endif
        if (r.cell->closing)
            throw Error(kObjectError, object_detail::name_of(*r.cell) + " déjà en cours de destruction", object_detail::where_of(where));
        if (r.cell->single)   // 0.47
            throw Error(kObjectError, object_detail::name_of(*r.cell) + " : l'instance unique de sa classe ne se détruit pas", object_detail::where_of(where));
        r.cell->closing = true;
    }
    // La cellule se vide quoi qu'il arrive ; l'objet, tenu par « object », disparaît ensuite, à la fin de cette fonction
    // ou du dernier appel en cours sur lui.
    struct Release {
        object_detail::Cell& cell;
        ~Release()
        {
#ifdef FLRT_TASKS
            const std::lock_guard<std::mutex> guard(cell.lock);
#endif
            cell.object.reset();
        }
    } release{*r.cell};
    object->fl_closed_ = true;
    object->fl_fermer();
}

// Une erreur levée par le diagramme « Destructeur » d'un objet qui disparaît sans « Détruire » : personne ne peut plus
// l'attraper. Elle est écrite sur la sortie d'erreur, et le programme continue.
inline void lost_error(const char* cls)
{
    const Error e = current_error();
    std::string text = std::string("Erreur ") + std::to_string(e.code) + " dans le destructeur d'un objet « " + cls + " », ignorée";
    if (!e.message.empty()) text += " : " + e.message;
    if (!e.origin.empty()) text += " (" + e.origin + ")";
    std::fflush(stdout);
    std::fprintf(stderr, "%s\n", text.c_str());
}

// Le texte d'une référence, pour « Afficher » : « Capteur n° 3 », « Capteur n° 3 (détruit) », « aucun objet ».
template <typename T>
inline std::string to_string(const Ref<T>& r)
{
    if (!r.cell) return "aucun objet";
    const bool alive = object_detail::held(*r.cell) != nullptr;
    return std::string(r.cell->cls) + " n° " + std::to_string(r.cell->number) + (alive ? "" : " (détruit)");
}

}  // namespace flrt
