// blocks.h — types de données et bibliothèque de blocs déclarative.
// Un bloc est décrit en JSON : broches typées, paramètres, et un gabarit C++ (« expr » ou « code »).
// Les blocs de base et les blocs d'un projet (dossier « blocs ») passent par le même chemin.
//
// Entrées répétables. Les dernières entrées d'un bloc peuvent être déclarées répétables (« repeat ») :
// elles forment un groupe, dont chaque nœud porte de 1 à N exemplaires, autant que le dit sa
// propriété « repeat ». Le premier exemplaire garde les identifiants des broches, les suivants y
// ajoutent leur rang : y, y2, y3… Les exemplaires se suivent sur le nœud : indice, valeur, indice 2,
// valeur 2… Dans le gabarit, « $*y » donne tous les exemplaires de y séparés par des virgules,
// « $*y{ + } » par ce qui est entre accolades.
//
// Une sortie peut se répéter avec le groupe (« repeat » sur la sortie, bloc à « expr ») : l'expression
// est alors calculée pour chaque exemplaire, où « $y » désigne l'exemplaire de même rang. Un bloc
// peut aussi replier son expression sur le groupe (« fold » : une entrée hors du groupe) : chaque
// exemplaire s'applique au résultat du précédent, comme plusieurs blocs à la suite.
//
// Une entrée du groupe peut porter « next » : non câblée, à partir du deuxième exemplaire, elle vaut
// l'exemplaire précédent plus un pas, un nombre ou l'exemplaire précédent d'une autre entrée du
// groupe (« next »: 1 pour des indices qui se suivent, « next »: "largeur" pour des champs accolés).
#pragma once

#include <functional>
#include <map>
#include <string>
#include <vector>

#include "json.h"

namespace fl {

// Types de données. Un type a une base et un rang : 0 pour une valeur simple, 1 pour un tableau,
// 2 pour un tableau de tableaux… Num et Any sont des bases génériques : elles n'existent que dans
// les définitions de blocs et sont résolues en type concret pour chaque nœud du diagramme. Complex
// (0.17) : un nombre complexe (« c64 », CDB dans LabVIEW), flrt::Complex dans le code généré, autre nom
// de std::complex<double>.
// Matrix : une matrice de flottants (0.19), une valeur à part entière, qui ne forme pas de tableau.
enum class Base { Unknown, Bool, I32, F64, String, Num, Any, Complex, Matrix };

struct Type {
    Base base = Base::Unknown;
    int rank = 0;

    constexpr Type() = default;
    constexpr Type(Base b, int r = 0) : base(b), rank(r) {}

    // Valeurs simples, sous leurs noms d'usage : Type::F64, Type::Bool…
    static const Type Unknown, Bool, I32, F64, String, Num, Any, Complex, Matrix;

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
inline constexpr Type Type::Complex{Base::Complex};
inline constexpr Type Type::Matrix{Base::Matrix};

constexpr bool operator==(Type a, Type b) { return a.base == b.base && a.rank == b.rank; }
constexpr bool operator!=(Type a, Type b) { return !(a == b); }

const int kMaxRank = 4;   // profondeur maximale d'un tableau de tableaux

Type parseType(const std::string& s);   // "f64", "i32[]", "any[]"… ; Unknown si le nom n'est pas reconnu
std::string typeId(Type t);             // forme inverse de parseType ; "unknown" pour un type indéterminé
std::string typeLabel(Type t);          // libellé lisible en français : « tableau de flottants (DBL) »
std::string cppType(Type t);            // type C++ correspondant : « std::vector<double> »

constexpr bool isNumeric(Type t) { return t.rank == 0 && (t.base == Base::I32 || t.base == Base::F64); }   // un nombre réel
// Vrai si v est une valeur simple de type t : une chaîne pour une chaîne, un nombre pour un nombre (un
// entier représentable pour un entier). Jamais pour un booléen ni pour un tableau.
bool isValueOf(Type t, const Json& v);
constexpr bool isGeneric(Type t) { return t.base == Base::Num || t.base == Base::Any; }
constexpr bool isConcrete(Type t)
{
    return t.base == Base::Bool || t.base == Base::I32 || t.base == Base::F64 || t.base == Base::String || t.base == Base::Complex ||
           t.base == Base::Matrix;
}
// Un tableau à deux dimensions de nombres réels : ce qui devient une matrice (0.19).
constexpr bool isTable(Type t) { return t.rank == 2 && (t.base == Base::I32 || t.base == Base::F64); }

// Type commun de deux valeurs ; Unknown si elles sont incompatibles. Entier et flottant donnent
// flottant, et de même pour deux tableaux de même rang : i32[] et f64[] donnent f64[]. Un complexe et
// un nombre réel donnent un complexe (0.17).
Type unify(Type a, Type b);
// Vrai si une valeur de type « from » peut alimenter une broche de type concret « to » : même type,
// ou conversion numérique, élément par élément pour un tableau. Un réel devient un complexe ; un
// complexe ne devient pas un réel sans le dire (« Partie réelle », « Module »). Un tableau à deux
// dimensions de nombres devient une matrice, et une matrice un tableau de flottants (0.19).
bool convertible(Type from, Type to);

struct PinDef {
    std::string id;
    std::string name;
    Type type = Type::Unknown;
    bool hasDefault = false;   // entrée facultative : valeur utilisée si rien n'est câblé
    Json def;
    int repeatMax = 0;         // entrée répétable : nombre maximal d'exemplaires ; 0 pour une broche ordinaire
    int repeatDefault = 1;     // exemplaires d'un nœud qui n'en dit rien
    bool repeats = false;      // broche du groupe répété : entrée répétable, ou sortie qui se répète avec elles
    std::string nextPin;       // « next » : non câblé, l'exemplaire k vaut l'exemplaire k − 1, plus nextStep,
    int nextStep = 0;          //   plus l'exemplaire k − 1 de l'entrée nextPin (si elle est donnée)
    bool chained = false;      // l'entrée porte « next »
    // Entrée générique qui a son propre type (« own », 0.23) : elle ne partage pas T avec les autres
    // broches génériques du bloc ; chaque exemplaire d'un groupe répété a le sien (« Afficher »).
    bool own = false;
    // Sur un nœud : exemplaire d'une broche du groupe. origin est l'identifiant de la broche déclarée,
    // copy son rang (1 pour celle qui garde l'identifiant) ; 0 pour une broche hors du groupe.
    std::string origin;
    int copy = 0;
    // Entrée qui attend l'une de quelques valeurs (« values ») : l'éditeur les propose à la constante
    // qu'on y câble, sans interdire d'en saisir une autre. Les exemplaires d'un groupe les gardent.
    std::vector<Json> values;
    // Sortie calculée par sa propre expression (0.19) : « "expr": "$a.rows()" » sur chaque sortie d'un
    // bloc qui en a plusieurs, plutôt que des instructions « code ».
    std::string expr;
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
    std::string fold;                    // entrée qui reçoit le résultat de l'exemplaire précédent du groupe
    bool map = false;                    // « map » : s'applique aussi à des tableaux, élément par élément (0.15)
    bool complex = false;                // « complex » : calcule aussi sur des nombres complexes (0.17)
    bool ordered = false;                // « ordered » : range ses valeurs, ce qui écarte les complexes (0.17)
    bool matrix = false;                 // « matrix » : calcule sur des matrices, par les opérateurs du C++ (0.19)
    bool macroArgs = false;              // appel d'une macro (0.28) : un argument dont une virgule n'est pas entre parenthèses s'y met
    Json raw;                            // description d'origine, transmise à l'éditeur

    const PinDef* input(const std::string& pinId) const;
    const PinDef* output(const std::string& pinId) const;
    const ParamDef* param(const std::string& paramId) const;

    // La première entrée du groupe répété, s'il y en a un : elle en porte le nombre d'exemplaires.
    const PinDef* repeated() const;
    // Nombre d'entrées hors du groupe (celles qui précèdent).
    std::size_t fixedInputs() const;
    // Vrai si une sortie se répète avec le groupe.
    bool repeatsOutputs() const;
    // Nombre d'exemplaires du groupe pour un nœud aux propriétés données (1 si le bloc n'en a pas).
    int repeatCount(const Json& props) const;
    // Entrées d'un nœud : celles du bloc, le groupe en autant d'exemplaires que le nœud en demande.
    std::vector<PinDef> inputsFor(const Json& props) const;
    // Sorties d'un nœud : celles qui se répètent avec le groupe, en autant d'exemplaires.
    std::vector<PinDef> outputsFor(const Json& props) const;
};

// Ce qu'un type de valeur offre aux nœuds de propriétés et de méthodes (0.19) : ses propriétés, une
// sortie chacune, et ses méthodes, avec leurs entrées et leurs sorties. « $o » désigne, dans leurs
// expressions, la valeur câblée sur le nœud.
struct MemberDef {
    std::string id;
    std::string name;
    std::string description;
    std::vector<PinDef> inputs;    // une méthode : ses entrées, après la valeur elle-même
    std::vector<PinDef> outputs;   // une propriété : une seule sortie ; une méthode : les siennes
    std::string expr;              // une sortie : l'expression ; plusieurs : celle de chaque sortie
};

struct ClassDef {
    Type type = Type::Unknown;
    std::string name;              // « Matrice »
    std::string noun;              // la valeur câblée, nom de l'entrée du nœud : « matrice »
    std::string of;                // complément : « d'une matrice »
    std::string category;          // famille et groupe des nœuds dans le menu de pose
    std::string group;
    std::vector<MemberDef> properties;
    std::vector<MemberDef> methods;
    Json raw;

    const MemberDef* property(const std::string& id) const;
    const MemberDef* method(const std::string& id) const;
};

class BlockLibrary {
public:
    // Ajoute les blocs d'un document JSON. Les blocs invalides sont ignorés et signalés dans errors.
    void addFromJson(const Json& doc, const std::string& origin, std::vector<std::string>& errors);
    const BlockDef* find(const std::string& id) const;
    const std::vector<BlockDef>& all() const { return blocks_; }
    const ClassDef* findClass(Type t) const;   // propriétés et méthodes d'un type de valeur (0.19)
    Json toJson() const;   // { "categories": [...], "blocks": [...], "classes": [...] } pour l'éditeur

private:
    std::vector<BlockDef> blocks_;
    std::vector<ClassDef> classes_;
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
