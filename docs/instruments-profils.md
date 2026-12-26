# Le format des profils d'instruments — Filaire 0.30

Un profil décrit un instrument : comment le joindre, et ses commandes. Les profils intégrés sont dans `resources/instruments/` ; les vôtres, dans le workspace, `.instruments.json` (une liste de profils). L'éditeur en crée, en duplique et en modifie par formulaire ; ce guide sert à les écrire à la main, à les relire, ou à les échanger. `resources/instruments/instrument-profile.schema.json` en donne le schéma (JSON Schema 2020-12).

Un profil est vérifié avant d'être enregistré ou importé, par la page puis par l'outil : une faute est dite (« profil « monlabo.alim3005 », commande « set_voltage » : le modèle cite {tension}, qui n'est pas un paramètre déclaré »), et rien n'est écrit.

## Un profil

```json
{
  "format": "filaire-instrument-profile",
  "schemaVersion": 1,
  "id": "monlabo.alim3005",
  "name": "Alimentation du banc 3",
  "manufacturer": "Korad",
  "model": "KA3005P",
  "kind": "power_supply",
  "protocol": "scpi",
  "revision": 1,
  "hardwareTested": false,
  "transport": { "type": "serial", "baudRate": 9600, "dataBits": 8, "parity": "none", "stopBits": 1,
                 "txTerminator": "", "rxTerminator": "\n", "timeoutMs": 1000 },
  "sources": { "manual": "https://exemple.fr/ka3005p-protocole.pdf" },
  "notes": ["Pas de terminaison des commandes : l'alimentation découpe sur un silence."],
  "commands": [ … ]
}
```

| Champ | |
|---|---|
| `format`, `schemaVersion` | `"filaire-instrument-profile"` et `1`, toujours. |
| `id` | Minuscules, chiffres, `.`, `_`, `-` (128 au plus) : `fabricant.modele` le plus souvent. Unique dans la bibliothèque, intégrés compris. |
| `name` | Ce que montre la liste des profils. |
| `manufacturer`, `model` | Facultatifs. |
| `kind` | Ce qu'est l'instrument : `dmm`, `function_generator`, `oscilloscope`, `power_supply`, `generic`… (texte libre, non vide). |
| `protocol` | `scpi`, `feeltech_serial`… (texte libre, non vide). |
| `revision` | Un entier à partir de 1, qui augmente à chaque modification. |
| `hardwareTested` | `true` si le profil a été essayé sur l'instrument. |
| `transport` | Les réglages conseillés (plus bas). |
| `sources` | Des clés et des textes, des adresses le plus souvent : chaque commande cite la sienne par sa clé. |
| `notes` | Un texte ou une liste de textes, facultatifs. |
| `commands` | La liste des commandes. |

## Le transport

Ce sont des réglages **conseillés** : la console et le bloc « Ouvrir l'instrument » les reprennent, et on les change là. Ce que le profil ne dit pas prend la valeur la plus courante.

| Clé | Par défaut | |
|---|---|---|
| `type` | port série | `serial` (aussi `usb_serial`, `rs232`), `tcp` (aussi `lan`, `socket`), `visa`. |
| `port` | 5025 | Port TCP. |
| `baudRate`, `dataBits`, `stopBits`, `parity` | 115200, 8, 1, `none` | Parité `none`, `even`, `odd`. |
| `flowControl` | `none` | `none`, `rtscts`, `xonxoff`. |
| `dtr`, `rts` | `true` | Lignes levées à l'ouverture. |
| `timeoutMs` | 3000 | Le délai de la session. |
| `txTerminator` | `"\n"` | Ajoutée aux commandes : `"\n"`, `"\r\n"`, `"\r"`, `""`. |
| `rxTerminator` | `"\n"` | Fin des réponses ; `null` ou `""` : la fin de message de VISA (avec VISA seulement). |
| `skipEmpty` | `false` | Sauter les lignes vides devant une réponse (aussi : `trailingEmptyLines` présent). |
| `alternatives`, `settingsStatus` | | Informatifs : d'autres liaisons possibles ; `verify_on_device` rappelle que les réglages sont à vérifier. |

## Une commande

```json
{
  "id": "set_voltage",
  "category": "Sortie",
  "label": "Régler la tension",
  "template": "VSET{ch}:{volts}",
  "operation": "write",
  "parameters": [
    { "name": "ch", "type": "integer", "values": [1], "example": 1 },
    { "name": "volts", "type": "number", "min": 0, "max": 30, "unit": "V", "example": 5 }
  ],
  "response": { "mode": "none" },
  "effect": "state_change",
  "verification": "documented",
  "allowExecution": true,
  "source": "manual",
  "notes": "Deux décimales au plus."
}
```

| Champ | |
|---|---|
| `id` | Unique dans le profil. |
| `category`, `label` | Le rangement de la liste, et le nom de la commande. |
| `template` | Le texte envoyé, sans terminaison ; chaque paramètre s'y écrit `{nom}`. Chaque `{nom}` est un paramètre déclaré, et chaque paramètre y figure. |
| `operation` | `write` ou `query`. |
| `parameters` | La liste des paramètres, vide s'il n'y en a pas. |
| `response.mode` | `none` (rien à lire), `ack` (une ligne d'acquittement, même vide), `data` (une réponse). |
| `response.type` | Facultatif : `string`, `number`, `integer`, `boolean`, ou `bytes` pour un bloc binaire IEEE 488.2. `expected` peut dire l'acquittement attendu. |
| `effect` | `read` (ne change rien) ou `state_change` (règle l'instrument). |
| `verification` | `generic`, `documented`, `candidate` (à vérifier) ou `tested` (essayée sur l'instrument). |
| `allowExecution` | Si la commande se pose d'un clic en bloc. Une commande `generic` ou `candidate` ne peut pas l'être. |
| `source` | La clé de sa source dans `sources`. |
| `notes` | Facultatif. |

Le bloc que la bibliothèque pose dépend de la réponse : `bytes`, « Interroger (réponse binaire) » ; `ack`, « Écrire et lire l'acquittement » ; `query` ou `data`, « Interroger l'instrument » ; sinon « Écrire une commande ».

## Un paramètre

| Champ | |
|---|---|
| `name` | Lettres, chiffres et `_`, sans chiffre en tête. |
| `type` | `number`, `integer`, `string`, `enum` ou `boolean`. |
| `values` | Les valeurs permises (obligatoires pour un `enum`) : textes, nombres ou booléens. |
| `min`, `max` | Les bornes d'un nombre. |
| `unit` | Informative. |
| `example` | La valeur proposée au départ. |
| `pattern` | Une expression régulière (JavaScript) qu'un texte doit suivre. |
| `format` | `zero_pad_14` : un entier positif écrit sur 14 chiffres, zéros en tête (les fréquences en µHz du FY6900). |

Les valeurs s'écrivent ainsi : un nombre avec un point décimal, sans séparateur de milliers, quelle que soit la langue du système ; un booléen `1` ou `0` ; un texte tel quel, sans fin de ligne. Une valeur hors des bornes, absente de `values`, ou qui ne suit pas `pattern`, est refusée par la page.

Posée en « Formater », la commande devient un format où chaque paramètre est une entrée : `%.15g` pour un nombre, `%d` pour un entier ou un booléen, `%s` pour un texte, `%014.0f` pour `zero_pad_14`. Les bornes et les valeurs permises ne sont alors plus vérifiées : c'est au VI de s'en charger.

## Échanger un profil

« Exporter » écrit le profil dans un fichier `<id>.json`. « Importer » ouvre un tel fichier dans l'éditeur de profil, où on le relit avant de l'enregistrer ; un identifiant déjà pris est refusé : changez-le. Une commande s'exporte et s'importe seule, de même, dans un profil personnel.

La version de la bibliothèque faite avec ChatGPT (sur la 0.27) avait le même format, et rangeait les profils personnels au même endroit : un `.instruments.json` qu'elle a écrit se relit tel quel.
