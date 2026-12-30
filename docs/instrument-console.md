# La console des instruments — Filaire 0.30

La console ouvre une session avec un instrument depuis l'éditeur, pour lui envoyer des commandes à la main et lire ce qu'il répond : trouver le bon port et les bonnes terminaisons, essayer une commande avant de la mettre dans un VI, regarder les octets qui passent. « Instruments », onglet « Console ».

## Se connecter

| Réglage | |
|---|---|
| Liaison | Port série, TCP ou VISA. |
| Adresse ou ressource | `COM3`, `/dev/ttyUSB0` ; `192.168.1.20` ou le nom de l'instrument ; `USB0::…::INSTR`. « Chercher » liste les ports série du système, ou les ressources que voit VISA. |
| Port TCP | 5025 pour la plupart des instruments SCPI ; celui de l'instrument sinon. |
| Débit, bits, stop, parité | Ceux de l'instrument : 115200 bauds, 8 bits, 1 stop, sans parité, le plus souvent. |
| Contrôle de flux | Aucun, matériel (RTS/CTS) ou logiciel (XON/XOFF). |
| DTR, RTS | Levées par défaut, comme le font la plupart des terminaux. Une carte Arduino redémarre quand DTR se lève : décochez-la pour l'éviter. |
| Délai (ms) | Le plus long silence admis : une réponse qui arrive sans interruption ne le dépasse pas, un instrument muet si. |
| Terminaisons | Celle qu'on ajoute aux commandes, celle qui termine les réponses : LF le plus souvent ; CR LF, CR ; avec VISA, la fin de message (pour l'USBTMC, le GPIB). |
| Sauter les lignes vides | Une question ignore les lignes vides qui la précèdent : celles des acquittements du FY6900. |

Les réglages partent du profil choisi dans la bibliothèque (« Régler la console »), ou de ceux de la dernière connexion. Pour un port série VISA (`ASRL3::INSTR`), les réglages du port passent par VISA.

« Connecter » ouvre la session ; l'en-tête de la fenêtre le montre, « connecté : COM3 » après un point turquoise. **Une session à la fois**, tenue par l'outil : elle reste ouverte quand la fenêtre se ferme, et jusqu'à « Déconnecter », qui prend la place de « Connecter » ; changer de workspace la ferme. Un port série ne s'ouvre qu'une fois : fermez la session de la console avant d'exécuter un VI qui parle au même instrument par le même port.

## Envoyer

| Mode | Ce qu'il fait |
|---|---|
| Interroger | La commande, puis une réponse. |
| Écrire | La commande seule. |
| Écrire et lire l'acquittement | La commande, puis une ligne, même vide. |
| Lire une réponse | Une réponse, sans rien envoyer : la ligne suivante d'une réponse qui en compte plusieurs. |
| Interroger, réponse binaire | La commande, puis un bloc binaire IEEE 488.2 (`#42048…`) : le journal dit sa taille et montre ses octets. |
| Vider l'entrée | Jette ce qui attend d'être lu ; avec VISA, efface l'appareil (`viClear`). |

Entrée envoie ; ↑ et ↓ rappellent les commandes déjà envoyées. « terminaison » ajoute celle des commandes, si la commande ne la porte pas déjà. Une commande est une ligne de texte : UTF-8 permis, pas de caractère de contrôle.

Une commande préparée depuis la bibliothèque (« Essayer dans la console ») arrive avec son mode ; si elle est générique ou à vérifier, la console le rappelle sous la ligne de commande.

## Le journal

Chaque ligne a son heure (celle de l'envoi pour ce qui part) : `→` ce qui part, `←` ce qui revient, `!` une erreur, `·` le reste. Les caractères de contrôle s'écrivent `\r`, `\n`, `\t`, `\xHH`, comme les octets qui ne forment pas de l'UTF-8 ; « octets en hexadécimal » montre chaque octet. « Enregistrer » écrit le journal dans un fichier texte. Il garde 500 lignes, et reste tant que la page de l'éditeur est ouverte.

## Quand ça ne répond pas

- **Délai dépassé** : rien n'est revenu à temps. La session reste ouverte ; la commande suivante attend d'abord, au plus le délai de la session, une réponse en retard, et la jette, pour qu'elle ne passe pas pour la sienne. Une question qu'un instrument SCPI ne connaît pas ne reçoit pas de réponse : `SYST:ERR?` dit souvent pourquoi.
- **Liaison rompue** : câble débranché, instrument éteint, connexion fermée par l'autre bout. La session se ferme.
- **Le port est déjà ouvert par un autre programme** : un autre logiciel, ou un VI en cours d'exécution, le tient.
- **Accès refusé au port** (Linux) : l'utilisateur doit être du groupe `dialout`.
- **VISA introuvable** : il n'est pas installé, ou pas de la même architecture que Filaire.

## Côté outil

`src/instrument_console.{h,cpp}` tient la session ; la liaison est celle des programmes générés (`resources/instrument_transport.{h,cpp}`, que `src/instrument_transport.cpp` compile dans l'éditeur). Les requêtes passent par `POST /api/instruments/console/{status,discover,open,close,exchange}`, avec le jeton de l'éditeur et le chemin du workspace. Une opération peut durer le délai de la session : elle se fait sous le verrou de la console seule, si bien que l'éditeur reste servi pendant ce temps ; une autre opération de la console qui arrive entre-temps est refusée (409). Une page restée ouverte sur une session fermée depuis est refusée aussi : chaque ouverture porte un numéro.
