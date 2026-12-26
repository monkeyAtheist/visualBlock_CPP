# Les instruments dans un VI — Filaire 0.30

La famille **Instruments** du menu de pose (après Fichiers) pilote un instrument depuis un programme : un banc qui règle un générateur, relève un multimètre, lit la trace d'un oscilloscope. La console de l'éditeur sert à trouver les bonnes commandes ([instrument-console.md](instrument-console.md)) ; les blocs les rejouent dans l'exécutable.

## Les blocs

**Sessions**

| Bloc | Entrées | Sorties | |
|---|---|---|---|
| Ouvrir l'instrument | ressource (facultative) | session | La liaison, la ressource et les réglages sont dans les propriétés ; une ressource câblée, si elle n'est pas vide, remplace celle des propriétés. |
| Ouvrir (réglages câblés) | ressource, liaison, ressource par défaut, port TCP, débit, bits de données, bits de stop, parité, contrôle de flux, DTR, RTS, délai (ms), terminaisons, sauter les lignes vides | session | Pour un programme qui choisit son port ou son adresse au lancement. Liaison `serial`, `tcp` ou `visa` ; parité `none`, `even`, `odd` ; contrôle de flux `none`, `rtscts`, `xonxoff`. |
| Fermer l'instrument | session | | Ferme la session et toutes ses copies. Fermer une session fermée ne fait rien. |
| Session ouverte ? | session | session, ouverte | Ni fermée, ni rompue. Ne dit rien de l'instrument : seule une commande le fait. |

**Communication**

| Bloc | Entrées | Sorties | |
|---|---|---|---|
| Vider l'entrée | session | session | Jette ce qui attend d'être lu ; avec VISA, efface l'appareil (`viClear`). |
| Écrire une commande | session, commande, terminaison | session | Envoie, sans rien lire. |
| Interroger l'instrument | session, commande, terminaison | session, réponse | Envoie, puis lit une réponse. |
| Écrire et lire l'acquittement | session, commande, terminaison | session, réponse | Envoie, puis lit une ligne, même vide : le FY6900 acquitte chaque commande d'une ligne vide. |
| Lire une réponse | session | session, réponse | Lit la réponse suivante sans rien envoyer : la deuxième ligne d'une réponse qui en compte plusieurs. |
| Interroger (réponse binaire) | session, commande, terminaison | session, octets | Envoie, puis lit un bloc binaire IEEE 488.2. |

**Données** : « Octets en nombres » (octets → tableau de flottants ; format et ordre des octets dans les propriétés), rangé depuis la 0.35 dans la famille Liaisons, groupe « Octets », avec les autres blocs d'octets (hexadécimal, sommes de contrôle, « Nombres en octets ») ; son identifiant, `instrument.bytes_to_numbers`, n'a pas changé. **Ressources** : « Ports série », « Ressources VISA » (tableaux de chaînes).

## Les réglages d'une session

| Propriété | Défaut | |
|---|---|---|
| Liaison | port série | Port série, TCP ou VISA. |
| Ressource | | `COM3`, `/dev/ttyUSB0` ; une adresse IP ou un nom ; `USB0::…::INSTR`. |
| Port TCP | 5025 | Pour le TCP seulement. |
| Débit, bits, stop, parité, contrôle de flux, DTR, RTS | 115200, 8, 1, aucune, aucun, levée, levée | Pour un port série, natif ou VISA. |
| Délai (ms) | 3000 | Le plus long silence admis pendant une réponse ; aussi l'attente d'une connexion TCP. |
| Terminaison des commandes | LF | Ajoutée aux commandes ; LF, CR LF, CR, aucune. |
| Terminaison des réponses | LF | LF, CR LF, CR ; avec VISA, aussi la fin de message (USBTMC, GPIB). |
| Sauter les lignes vides | non | Une question ignore les lignes vides qui précèdent sa réponse. |

L'inspecteur ne montre que les réglages de la liaison choisie. « Poser « Ouvrir l'instrument » » dans la bibliothèque pose le bloc réglé d'après le profil ; sur la broche d'une session, le menu « Ouvrir un instrument » le pose et le câble.

Le port série est purgé à l'ouverture ; `COM10` et au-delà s'ouvrent sous leur nom complet (`\\.\COM10`). DTR et RTS sont levées comme le ferait un terminal : une carte Arduino redémarre alors à l'ouverture (décochez DTR pour l'éviter). Sous Windows, le débit est celui que l'on donne, si l'adaptateur l'accepte ; sous Linux et macOS, un des débits que le système connaît, de 50 bauds à 4 Mbauds sous Linux. En TCP, la ressource est une adresse IPv4, IPv6 ou un nom ; les commandes partent sans attendre (`TCP_NODELAY`).

## Les commandes

La commande d'un bloc vient de ses propriétés (« Commande », qui s'affiche sous le titre du bloc) ou de son entrée « commande », qui la remplace quand elle n'est pas vide. Une commande qui dépend de valeurs calculées se câble depuis un « Formater » : la bibliothèque pose un « Formater » dont les entrées sont les paramètres de la commande. La terminaison s'ajoute si l'entrée « terminaison » est vraie (par défaut) et que la commande ne la porte pas déjà.

Les réponses sont rendues **sans leur terminaison** ; avec une terminaison LF, un CR qui la précède est retiré aussi. Pour un nombre, enchaînez « Chaîne en nombre » : la plupart des instruments répondent en notation scientifique (`+3.30012E+00`), qu'il lit.

## L'ordre des échanges

Chaque bloc rend la session qu'il a reçue : le fil de session ordonne les échanges, comme le fil d'erreur de LabVIEW. Deux blocs qui reçoivent la même session sans se suivre par ce fil s'exécutent dans l'ordre que l'analyse choisit : chaînez-les.

Une session est une **poignée partagée** : toutes ses copies (un fil qui se sépare, une variable, une globale, l'entrée d'un sous-VI) désignent la même liaison. Fermer l'une ferme les autres. Une session va dans une variable, une globale, une entrée ou une sortie de VI, un tunnel, un registre à décalage ; elle ne va pas sur un bloc générique (« Afficher », « Égal ? ») : l'analyse le refuse. Elle ne forme pas de tableau, et un tunnel de sortie indexé la refuse : désactivez l'indexation. L'entrée de session d'un bloc doit être câblée ; une constante de session est une session fermée, comme la valeur initiale d'une variable de session.

**Plusieurs tâches** peuvent se servir de la même session : chaque bloc la tient pendant son échange, si bien qu'une question et sa réponse se suivent toujours, sans qu'une autre tâche s'intercale. Deux échanges de deux tâches, eux, se suivent dans un ordre quelconque.

## Les erreurs

Une opération qui échoue lève une erreur de code **−7**, qu'une gestion d'erreur attrape. Le message dit l'instrument, la commande et ce qui s'est passé :

```
instrument « 192.168.1.20:5025 », commande « MEAS:VOLT:DC? » : délai dépassé (1500 ms sans réponse)
instrument « COM3 », commande « *IDN? » : le port « COM3 » ne répond plus (câble ou adaptateur USB débranché ?) ; la session est fermée
ouverture de l'instrument « COM9 » impossible : le port « COM9 » n'existe pas (appareil branché ?)
session d'instrument jamais ouverte : câblez la sortie d'un bloc « Ouvrir l'instrument »
```

- **Délai dépassé** : la session reste ouverte. Elle est marquée : la commande suivante jette d'abord ce qui attend, puis attend, au plus le délai de la session, une réponse en retard, et la jette dès que la ligne se tait ; sans cela, la réponse en retard passerait pour celle de la question suivante. Une réponse plus en retard encore (plus de deux fois le délai) peut toujours se glisser : allongez le délai, ou « Vider l'entrée » avant de reprendre.
- **Liaison rompue** (câble débranché, connexion fermée par l'instrument, VISA qui perd l'appareil) : la session se ferme, et les opérations suivantes le rappellent, avec la raison.
- **Une écriture qui échoue** peut avoir envoyé une partie de la commande : elle n'est pas répétée.
- Un instrument SCPI ne répond pas à une question qu'il ne connaît pas : le délai est dépassé, et `SYST:ERR?` dit pourquoi.

## Les réponses binaires

« Interroger (réponse binaire) » lit un bloc de la norme IEEE 488.2 : `#`, un chiffre n, n chiffres qui donnent la longueur, puis les octets (`#42000` suivi de 2000 octets) ; ou `#0`, des octets jusqu'à la fin du message. Les octets peuvent contenir des fins de ligne : ils sont comptés, pas cherchés. La terminaison qui suit le bloc est lue aussi. Un bloc fait au plus 64 Mio. Un court préfixe de texte, sur la même ligne que le `#`, est sauté : `DAT2,#9…`, que renvoient les oscilloscopes qui répètent la commande en tête de leur réponse.

« Octets en nombres » (famille Liaisons, groupe « Octets ») en fait des valeurs : `i8`, `u8` (un octet), `i16`, `u16` (deux), `i32`, `u32`, `f32` (quatre), `f64` (huit). La plupart des instruments envoient le poids faible en tête ; « poids fort en tête » lit l'ordre réseau. Un nombre d'octets qui n'est pas un multiple de la taille d'une valeur lève une erreur (code −4).

## Le code généré

Une session est un `flrt::InstrumentSession` (`fl_instrument_session.h`), une poignée partagée vers la liaison ; les blocs appellent les fonctions de `fl_instrument.h`. Extrait de l'exemple `DemoInstruments` :

```cpp
const flrt::InstrumentSession open_n2 = flrt::instrument_open(flrt::instrument_config(std::string("tcp"),
    std::string("127.0.0.1"), std::string(""), 5025, 115200, 8, 1, std::string("none"), std::string("none"),
    true, true, 1500, std::string("\n"), std::string("\n"), false), "VI « Main », bloc n2");

query_n3_response = flrt::instrument_query(open_n2, flrt::instrument_command(std::string(""), std::string("*IDN?")),
    true, "VI « Main », bloc n3");
...
query_block_n10_data = flrt::instrument_query_block(tunnel_n6_t3, flrt::instrument_command(std::string(""),
    std::string(":WAV:DATA?")), true, "VI « Main », bloc n10");
const std::vector<double> bytes_to_numbers_n11 = flrt::bytes_to_numbers(query_block_n10_data, std::string("u8"),
    false, "VI « Main », bloc n11");
...
flrt::instrument_close(query_n14_out);
```

Un projet qui parle à un instrument reçoit aussi `instrument_transport.h` et `instrument_transport.cpp` : la liaison elle-même, la même source que celle de la console de l'éditeur, en C++17 sans dépendance. Elle se lie à `ws2_32` et `advapi32` sous Windows (MinGW : `-lws2_32` ; MSVC les demande lui-même par `#pragma comment`), à `libdl` ailleurs ; le `CMakeLists.txt` généré le dit aussi. VISA n'est pas lié : il est chargé au premier usage (`visa64.dll` ou `visa32.dll`, depuis `System32` seulement ; `libvisa.so` et ses variantes sous Linux ; le framework VISA sous macOS). Un projet sans instrument ne reçoit pas ces fichiers, et ne se lie à rien de plus.

Sous MinGW sans fils POSIX, le verrou d'une session est vide : un programme sans tâches n'en a pas besoin, et un programme avec tâches ne se compile de toute façon pas avec ce MinGW.

## Essayer

`python docs/simulateur_instrument.py` lance un multimètre SCPI simulé sur 127.0.0.1:5025 ; le projet d'exemple `DemoInstruments` l'interroge : identité, cinq mesures, leur moyenne, une trace de 1000 points, la file d'erreurs. Les essais de Filaire (`tests/test_instrument_vi.py`, `tests/test_instrument_transport.py`) font de même avec un instrument simulé dans le test, un pseudo-terminal pour le port série (sans contrôle de flux, matériel et logiciel), des doublures des fonctions de Windows et une bibliothèque VISA factice.
