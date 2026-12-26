# Macros dessinées : étude

Étude demandée avec la 0.31 : peut-on écrire une macro sous forme de diagramme, comme on écrit un
sous-VI, plutôt qu'en texte sur la page des macros ? Ce document dit ce qu'une macro apporte, ce que
LabVIEW propose à la place, trois façons de le faire dans Filaire, et ce que je recommande. Les questions
de la fin ont décidé de la suite ; la 0.55 l'a construite (voir « Fait en 0.55 »).

## Ce qu'une macro apporte, et ce que Filaire a déjà

Une macro du C++ sert à plusieurs choses à la fois. Chacune a, ou n'a pas encore, son équivalent dans
un diagramme :

| Ce que fait la macro | En C++ | Dans Filaire aujourd'hui |
| --- | --- | --- |
| Compiler ou non une partie du code | `#if`, `#ifdef`, `#else` | La désactivation « selon une condition » (0.25, 0.28). |
| Nommer une constante | `#define NB_VOIES 8` | « Valeur d'une macro » (0.25), et les constantes globales. |
| Une opération valable pour tous les types | `CARRE(x)`, pour un entier comme pour un flottant | Les blocs de base le font (entrées `any`, `num`) ; un sous-VI, non : ses types sont fixés. |
| Insérer le code sans appel de fonction | L'expansion | Sans objet : le compilateur insère de lui-même les petites fonctions. |
| Savoir d'où l'on est appelé | `__FILE__`, `__LINE__`, `__func__` | Seuls les blocs écrits en C++ le savent (`$ICI`). |
| Citer l'argument tel qu'il est écrit | `#x` : `VERIFIER(u > 0)` affiche « u > 0 » | Rien. |
| Instructions, sorties anticipées | `do { … } while (0)`, un `return` caché | Les structures du diagramme le font mieux, et à la vue. |
| Fabriquer des noms | `##` | Sans objet dans un diagramme. |
| S'appeler depuis du texte | Dans un nœud de code, une autre macro | Les macros de la page le peuvent ; un sous-VI, non. |

Ce qui manque vraiment tient en trois points : **un sous-VI générique**, qui s'adapte aux types câblés ;
**le lieu de l'appel et le texte de l'argument**, pour les traces et les vérifications ; **l'appel
depuis le texte**, pour qu'un nœud de code se serve d'une opération dessinée. Le reste est fait, ou n'a
pas de sens dans un diagramme.

## Ce que fait LabVIEW

LabVIEW n'a pas de macros en texte. Il répond à ces besoins par des VI particuliers :

- **Le VI en ligne** (*Inline subVI into calling VIs*, dans les propriétés d'exécution) : son code est
  recopié chez chaque appelant. L'intérêt est d'abord le temps d'appel, dans une boucle temps réel.
- **Le VI malléable** (`.vim`) : un VI en ligne dont les entrées et les sorties prennent le type de ce
  qu'on y câble. C'est la macro générique de LabVIEW, `CARRE(x)` dessiné une fois pour tous les types.
  La **structure de spécialisation de type** lui donne un cadre par type : LabVIEW garde le premier
  cadre qui compile avec les types reçus. Les VI d'**assertion de type** refusent les types qui n'ont
  pas de sens.
- **Le VI polymorphe** : un jeu de VI, un par type, entre lesquels LabVIEW choisit à l'appel.
- **La structure Conditional Disable**, pour la compilation conditionnelle, que Filaire a reprise.

## Trois façons de dessiner une macro dans Filaire

### A. Le VI générique, à la manière d'un VI malléable

Une entrée ou une sortie d'un VI peut être déclarée « quelconque », « nombre » ou « tableau de
quelconque », comme celles des blocs de base (`any`, `num`, `any[]`). À chaque appel, le type se déduit
de ce qui est câblé, par la règle des blocs de base, et le diagramme du VI est vérifié avec ce type :
une faute (une chaîne câblée là où le VI multiplie) est dite sur l'appel, et dans le VI.

Le C++ généré est un modèle de fonction :

```cpp
template <typename T>
T Carre(const T& x) { return x * x; }
```

Le générateur sait avec quels types le projet appelle le VI. Il peut donc garder la définition dans
`vi_Carre.cpp`, suivie d'une instanciation par type employé (`template double Carre<double>(const
double&);`) : les en-têtes restent légers, et une erreur de compilation désigne le VI lui-même, comme
aujourd'hui.

Ce qu'on y gagne sur une macro en texte : chaque argument est évalué une fois, il n'y a pas de piège
de parenthèses, le diagramme est vérifié, et le VI se suit au débogueur comme une fonction. Un calcul
différent selon le type passe par une **structure de spécialisation**, un cadre par type, que le C++17
écrit `if constexpr (std::is_same_v<T, double>)`.

### B. La macro dessinée qui écrit un `#define`

Le diagramme devient le corps d'une vraie macro, enveloppé dans une lambda appelée sur place pour
garder l'hygiène d'une fonction :

```cpp
#define CARRE(x) ([&](const auto& x_) { return x_ * x_; }(x))
```

Une telle macro s'appelle depuis un nœud de code, depuis une autre macro, et peut employer `#x`,
`__FILE__` et `__LINE__` là où elle est appelée. Mais la lambda générique est déjà un modèle : pour
les types, B ne fait rien de plus que A. Les erreurs apparaissent après l'expansion, à chaque appel,
et l'intérieur d'une macro ne se suit pas au débogueur. B ne vaut que pour ce que A ne fait pas.

### C. Le sous-VI en ligne

Une propriété « en ligne » recopierait le code du sous-VI chez l'appelant, comme LabVIEW. En C++,
presque rien n'y gagne : les compilateurs insèrent déjà les petites fonctions, et le font mieux que le
générateur ne le ferait. Seul, ce n'est pas une piste.

### Ce qui entoure l'appel, sans macro

Le générateur sait, à chaque appel, où il se trouve (« VI « Mesure », bloc n7 », que les blocs en C++
reçoivent déjà par `$ICI`) et ce qui est câblé sur chaque entrée (« constante 2,5 », « variable
tension », « sortie de Lire une clé INI »). Deux nœuds, posés dans un VI, suffiraient :

- **Lieu de l'appel** : le VI et le bloc qui appellent, et, si on le veut, le fichier et la ligne du
  code généré ;
- **Texte de l'argument** : ce qui est câblé sur une entrée, l'équivalent de `#x`.

Le générateur les passe en arguments cachés, à chaque appel. Une vérification dessinée écrirait ainsi
« tension > 0 est faux (VI « Mesure », bloc n7) », ce qui, en C++, demande une macro. Cela vaut pour un
VI générique comme pour un VI ordinaire.

## Recommandation

**A, avec les deux nœuds de l'appel.** Le VI générique est ce que LabVIEW a retenu pour dessiner une
macro, il garde la vérification du diagramme, et il se traduit en C++ par ce que le C++ moderne emploie
à la place des macros : un modèle de fonction. Les deux nœuds couvrent `__FILE__`, `__LINE__` et `#x`,
pour les traces et les vérifications. B reste possible plus tard, sur le même diagramme, si l'appel
depuis le texte devient nécessaire : la lambda générée reprendrait le corps du modèle.

Ce que demanderait A :

- **Le modèle** : les types `any`, `num` et `any[]` permis sur les variables d'interface d'un VI, et une
  propriété « générique » du VI.
- **L'analyse** : à chaque appel, la déduction du type, puis la vérification du diagramme avec ce
  type, une fois par type employé ; la structure de spécialisation.
- **La génération** : le modèle de fonction et ses instanciations ; les arguments cachés des deux
  nœuds de l'appel.
- **L'éditeur** : la propriété du VI, la couleur des broches génériques, la structure de
  spécialisation, les deux nœuds.

C'est l'ampleur d'une version, comme les tâches de la 0.29.

## Décisions du 14 décembre

Les réponses aux questions ci-dessous :

- **Le VI générique est retenu** (A), à la manière des VI malléables de LabVIEW.
- **Les deux usages comptent** : une opération dessinée une fois pour plusieurs types, et le lieu de
  l'appel avec le texte de l'argument, pour les traces et les vérifications. Les deux nœuds de l'appel
  font donc partie de la même version.
- **Il s'appelle aussi depuis un nœud de code**, par son nom : le modèle de fonction généré porte un nom
  lisible, et la complétion du nœud de code le propose.
- **Pas de structure de spécialisation dans la première version** : un seul diagramme pour tous les types.
  Les cadres par type viendront ensuite, si le besoin s'en fait sentir.
- **Après les communications** : la version vient après le Bluetooth.

## Fait en 0.55

Le plan, validé le 21 décembre à 20 h 47, est construit : les types « Nombre générique (T) » et « Valeur
générique (T) » (`num`, `any`, et leurs tableaux) sur les entrées, sorties, entrées et sorties d'un VI ; T déduit
à chaque appel et le VI vérifié pour chaque type employé ; le modèle de fonction C++, un seul corps suivi de
ses instanciations, ou une spécialisation par type quand le C++ change d'un type à l'autre ; l'appel par son
nom depuis un nœud de code ; « Lieu de l'appel » et « Texte de l'argument », passés en arguments cachés. Ni
structure de spécialisation, ni plusieurs types (T et U) dans cette première version. Le README le décrit, à
« VI génériques ».

## Questions

1. Votre premier besoin : une opération dessinée une fois pour plusieurs types, des traces et des
   vérifications qui disent d'où elles viennent, ou autre chose ?
2. Un VI générique doit-il pouvoir s'appeler depuis un nœud de code, par son nom ?
3. La structure de spécialisation (un cadre par type) est-elle utile dès la première version ?
4. Où le placer : juste après la fin de l'étape 3 (files d'attente, notifications, arrêt d'une
   tâche), ou après les communications ?
