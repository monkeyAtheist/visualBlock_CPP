// blocks.h — types de données et bibliothèque de blocs déclarative.
// Un bloc est décrit en JSON : broches typées, paramètres, et un gabarit C++ (« expr » ou « code »).
// Les blocs de base et les blocs d'un projet (dossier « blocs ») passent par le même chemin.
//
// Entrée répétable. La dernière entrée d'un bloc peut être déclarée répétable (« repeat ») : chaque
// nœud en porte alors de 1 à N exemplaires, autant que le dit sa propriété « repeat ». Le premier
// exemplaire garde l'identifiant de la broche, les suivants y ajoutent leur rang : y, y2, y3… Dans
// le gabarit, « $*y » donne tous les exemplaires séparés par des virgules, « $*y{ + } » par ce qui
// est entre accolades.
#pragma once

#include <functional>
#include <map>
#include <string>
#include <vector>

#include "json.h"

namespace fl {

// Types de données. Un type a une base et un rang : 0 pour une valeur simple, 1 pour un tableau,
// 2 pour un tableau de tableaux… Num et Any sont des bases génériques : elles n'existent que dans
// les définitions de blocs et sont résolues en type concret pour chaque nœud du diagramme.
enum class Base { Unknown, Bool, I32, F64, String, Num, Any };

struct Type {
    Base base = Base::Unknown;
    int rank = 0;

    constexpr Type() = default;
    constexpr Type(Base b, int r = 0) : base(b), rank(r) {}

    // Valeurs simples, sous leurs noms d'usage : Type::F64, Type::Bool…
    static const Type Unknown, Bool, I32, F64, String, Num, Any;

    constexpr bool isArray() const { return rank > 0; }
    constexpr Type element() const { return Type(base, rank > 0 ? rank - 1 : 0); }   // ce que contient un tableau
    constexpr Type arrayOf() const { return Type(base, rank + 1); }                  // tableau de ce type
};

inline constexpr Type Type::Unknown{Base::Unknown};
inline constexpr Type Type::Bool{Base::Bool};
inline constexpr Type Type::I32{Base::I32};
inline constexpr Type Type::F64{Base::F64};
inline constexpr Type Type::String{Base::String};
inline constexpr Type Type::Num{Base::Num};
inline constexpr Type Type::Any{Base::Any};

constexpr bool operator==(Type a, Type b) { return a.base == b.base && a.rank == b.rank; }
constexpr bool operator!=(Type a, Type b) { return !(a == b); }

const int kMaxRank = 4;   // profondeur maximale d'un tableau de tableaux

Type parseType(const std::string& s);   // "f64", "i32[]", "any[]"… ; Unknown si le nom n'est pas reconnu
std::string typeId(Type t);             // forme inverse de parseType ; "unknown" pour un type indéterminé
std::string typeLabel(Type t);          // libellé lisible en français : « tableau de flottants (DBL) »
std::string cppType(Type t);            // type C++ correspondant : « std::vector<double> »

constexpr bool isNumeric(Type t) { return t.rank == 0 && (t.base == Base::I32 || t.base == Base::F64); }
constexpr bool isGeneric(Type t) { return t.base == Base::Num || t.base == Base::Any; }
constexpr bool isConcrete(Type t)
{
    return t.base == Base::Bool || t.base == Base::I32 || t.base == Base::F64 || t.base == Base::String;
}

// Type commun de deux valeurs ; Unknown si elles sont incompatibles. Entier et flottant donnent
// flottant, et de même pour deux tableaux de même rang : i32[] et f64[] donnent f64[].
Type unify(Type a, Type b);
// Vrai si une valeur de type « from » peut alimenter une broche de type concret « to » : même type,
// ou conversion numérique, élément par élément pour un tableau.
bool convertible(Type from, Type to);

struct PinDef {
    std::string id;
    std::string name;
    Type type = Type::Unknown;
    bool hasDefault = false;   // entrée facultative : valeur utilisée si rien n'est câblé
    Json def;
    int repeatMax = 0;         // entrée répétable : nombre maximal d'exemplaires ; 0 pour une broche ordinaire
    int repeatDefault = 1;     // exemplaires d'un nœud qui n'en dit rien
};

const int kMaxRepeat = 32;                 // plafond du nombre d'exemplaires d'une entrée répétable
const int kDefaultMaxRepeat = 16;          // « "repeat": true » sans autre précision
extern const char* const kPropRepeat;      // propriété d'un nœud : nombre d'exemplaires de l'entrée répétable

// Identifiant et nom du k-ième exemplaire d'une entrée répétable (k = 1 : la broche telle que déclarée).
// Un nom qui finit par un nombre le voit augmenter (« chaîne 2 », « chaîne 3 ») ; un autre reçoit son
// rang, collé s'il tient en une lettre (« y2 »), après une espace sinon (« valeur 2 »).
std::string repeatedPinId(const std::string& id, int k);
std::string repeatedPinName(const std::string& name, int k);

struct ParamDef {
    std::string id;
    std::string name;
    Type type = Type::Unknown;
    Json def;
};

struct BlockDef {
    std::string id;
    std::string name;
    std::string category;
    std::string library;
    std::vector<PinDef> inputs;
    std::vector<PinDef> outputs;
    std::vector<ParamDef> params;
    std::string expr;                    // expression C++ (bloc à une seule sortie)
    std::vector<std::string> code;       // ou instructions C++
    std::vector<std::string> includes;   // en-têtes nécessaires, ex. "<cmath>" ou "\"mon_bloc.h\""
    bool isInline = false;               // l'expression est recopiée chez les consommateurs (constantes)
    Json raw;                            // description d'origine, transmise à l'éditeur

    const PinDef* input(const std::string& pinId) const;
    const PinDef* output(const std::string& pinId) const;
    const ParamDef* param(const std::string& paramId) const;

    // L'entrée répétable du bloc, s'il en a une : c'est alors la dernière.
    const PinDef* repeated() const;
    // Nombre d'exemplaires de cette entrée pour un nœud aux propriétés données (1 si le bloc n'en a pas).
    int repeatCount(const Json& props) const;
    // Entrées d'un nœud : celles du bloc, l'entrée répétable en autant d'exemplaires que le nœud en demande.
    std::vector<PinDef> inputsFor(const Json& props) const;
};

class BlockLibrary {
public:
    // Ajoute les blocs d'un document JSON. Les blocs invalides sont ignorés et signalés dans errors.
    void addFromJson(const Json& doc, const std::string& origin, std::vector<std::string>& errors);
    const BlockDef* find(const std::string& id) const;
    const std::vector<BlockDef>& all() const { return blocks_; }
    Json toJson() const;   // { "categories": [...], "blocks": [...] } pour l'éditeur

private:
    std::vector<BlockDef> blocks_;
    std::map<std::string, std::size_t> index_;
    std::vector<std::string> categories_;
};

// Remplace les « $nom » d'un gabarit ($$ donne un $ littéral). resolve renvoie false pour un nom
// inconnu ; la fonction échoue alors et place ce nom dans unknown.
// « $*nom » et « $*nom{séparateur} » désignent une liste : resolve est appelée avec « *nom » et rend
// les éléments séparés par kListSeparator, que la fonction remplace par le séparateur demandé
// (une virgule et une espace à défaut).
const char kListSeparator = '\x1f';
bool expandTemplate(const std::string& tpl, const std::function<bool(const std::string&, std::string&)>& resolve,
                    std::string& out, std::string& unknown);

}  // namespace fl
