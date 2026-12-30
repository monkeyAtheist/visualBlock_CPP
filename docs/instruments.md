# Instruments — Filaire 0.30

Filaire parle aux instruments d'un banc de mesure : générateurs, multimètres, oscilloscopes, alimentations, ou tout appareil qui répond à des commandes texte. Ce guide en donne la vue d'ensemble ; trois autres le complètent :

- [la console](instrument-console.md), pour essayer des commandes à la main depuis l'éditeur ;
- [les blocs](instrument-vi.md) de la famille Instruments, pour qu'un VI pilote l'instrument ;
- [le format des profils](instruments-profils.md), pour décrire les commandes d'un instrument.

## Trois façons de joindre un instrument

| Liaison | Adresse | Pour |
|---|---|---|
| Port série | `COM3` sous Windows ; `/dev/ttyUSB0`, `/dev/ttyACM0`, `/dev/serial/by-id/…` sous Linux | RS232, USB-série (CH340, FTDI…), Bluetooth série |
| TCP | une adresse IP ou un nom, et un port : 5025 pour la plupart des instruments SCPI en réseau | instruments en réseau, modules (ESP32…), passerelles |
| VISA | une ressource : `USB0::0x1AB1::0x04CE::DS1ZA…::INSTR`, `GPIB0::12::INSTR`, `TCPIP0::192.168.1.20::INSTR`, `ASRL3::INSTR` | USBTMC, GPIB, VXI-11 et tout ce que VISA connaît |

VISA n'est pas fourni : Filaire charge celui qui est installé (NI-VISA, Keysight IO Libraries, R&S VISA), au premier usage, et seulement depuis le dossier du système (`System32` sous Windows). Un programme qui ne s'en sert pas n'en dépend pas. VISA doit être de la même architecture que le programme : 64 bits pour un programme 64 bits. Il n'existe pas de VISA pour Windows ARM64 : un Filaire, ou un programme, compilés pour ARM64 joignent un instrument par le port série ou le TCP, pas par VISA.

## Démarrer sans matériel

Le simulateur d'un multimètre SCPI, en Python, sans rien à installer :

```
python docs/simulateur_instrument.py            (127.0.0.1:5025)
python3 docs/simulateur_instrument.py --serie   (Linux : un port série virtuel, dont il affiche le nom)
```

Il répond à `*IDN?`, `*RST`, `*CLS`, `CONF:VOLT:DC`, `MEAS:VOLT:DC?`, `MEAS:CURR:DC?`, `:WAV:DATA?` (une sinusoïde en bloc binaire) et `SYST:ERR?` ; une question qu'il ne connaît pas va dans sa file d'erreurs, sans réponse, comme le fait un vrai instrument.

1. Lancez le simulateur.
2. Dans l'éditeur, « Instruments », onglet « Console » : liaison TCP, adresse `127.0.0.1`, port `5025`, « Connecter ». Envoyez `*IDN?`.
3. Ouvrez le projet d'exemple **DemoInstruments** et exécutez-le (F5) : identité, cinq mesures et leur moyenne, une trace, la file d'erreurs.

## La bibliothèque

Le bouton « Instruments » de la barre d'outils ouvre la fenêtre, sur l'onglet « Bibliothèque ». Un **profil** décrit un instrument : ses commandes, rangées par catégorie, leurs paramètres, la réponse attendue, la source d'où elles viennent, et le transport conseillé (liaison, débit, terminaisons, délai).

| Profil | Instrument | Liaison conseillée | Commandes |
|---|---|---|---|
| Catalogue SCPI générique | les commandes SCPI courantes (IEEE 488.2, mesure, alimentation, générateur, oscilloscope) | non précisée | 100, génériques |
| FeelTech / FeelElec FY6900 | générateur de fonctions | USB-série, 115200 bauds | 44 |
| OWON XDM2041 | multimètre de table | série, 115200 bauds | 55 |
| Metrix DOX2040 | oscilloscope (série DOX2000) | VISA USBTMC (aussi RS232 et réseau) | 20 |

Chaque commande dit **ce qu'on en sait** :

- *générique* : une syntaxe courante, que tel instrument peut ne pas connaître, ou interpréter autrement ;
- *documentée* : relevée dans la documentation du constructeur ;
- *à vérifier* : une piste (une documentation contradictoire, un micrologiciel qui change) ;
- *essayée sur l'instrument* : quelqu'un l'a vue marcher.

Une commande générique ou à vérifier s'essaie dans la console, se copie, se pose en constante ou en « Formater » ; elle ne se pose pas d'un clic en bloc : elle peut ne pas exister sur votre instrument, ou y faire autre chose. Aucun profil intégré n'a encore été essayé sur un instrument : les commandes « documentées » le sont d'après les manuels.

De la liste, une commande se choisit ; ses paramètres se règlent (une valeur hors des bornes du profil, ou absente d'une liste, est refusée), la commande écrite s'affiche, et elle se pose dans le VI affiché :

- **le bloc** qui l'envoie (« Interroger l'instrument », « Écrire une commande », « Écrire et lire l'acquittement », « Interroger (réponse binaire) », selon la réponse qu'elle attend), la commande dans ses propriétés ;
- **une constante**, la commande écrite ;
- **un « Formater »** dont les entrées sont les paramètres : la commande se calcule à l'exécution (les bornes du profil ne sont plus vérifiées, c'est alors au VI de le faire).

« Poser « Ouvrir l'instrument » » pose le bloc qui ouvre la session, réglé d'après le transport du profil ; sa ressource reste à saisir dans ses propriétés. « Régler la console » reprend ces réglages dans la console.

### Vos profils

Un profil intégré ne se modifie pas : « Dupliquer » en fait un profil personnel, que l'on modifie, complète, exporte. « Nouveau » part d'un profil vide, « Importer » d'un fichier JSON. Ce sont les pictogrammes de la barre, à droite du nom du profil ; leur nom se lit au survol. Un profil personnel a ses commandes à lui : « Nouvelle commande », « Importer une commande », à côté de la recherche, et à côté du nom de chacune « Modifier la commande », « Exporter la commande », « Supprimer la commande ». « JSON complet » montre tout le profil ou toute la commande, pour ce que le formulaire ne propose pas. « Reprendre les réglages de la console » recopie dans le transport du profil le port, le débit et les terminaisons qui ont marché.

Les profils personnels sont rangés dans le workspace, dans `.instruments.json` : ils suivent le workspace d'un poste à l'autre, et un autre workspace a les siens. Un profil est vérifié avant d'être enregistré, par la page puis par l'outil ; une faute est dite, et rien n'est écrit.

## Ce qui reste à faire

Rien n'a encore été essayé sur un vrai instrument, ni sous Windows, ni avec un vrai VISA. La liaison est vérifiée par les essais de Filaire contre un instrument simulé en TCP, un pseudo-terminal pour le port série, des doublures des fonctions de Windows et une bibliothèque VISA factice. Pas encore : l'écriture d'un bloc binaire (une forme d'onde à charger dans un générateur), les événements d'un instrument (SRQ), la lecture de son octet d'état et le déclenchement GPIB, l'USBTMC sans VISA. Les communications plus générales (UART, TCP et UDP, pipes, le web et SSH, Wi-Fi, Bluetooth) viennent dans les versions 0.35 à 0.38.
