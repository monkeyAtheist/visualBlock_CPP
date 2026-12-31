# DemoTextuel

Un projet sans diagramme : ses fichiers sont ceux que vous écrivez, et le programme commence au `main()` de `main.cpp`.

| Fichier | Ce qu'il fait |
| --- | --- |
| `main.cpp` | lit les arguments, enchaîne le reste |
| `measurements/reader` | lit un fichier CSV, et dit la ligne qui ne se lit pas |
| `measurements/statistics` | minimum, maximum, moyenne, écart type |
| `display/histogram` | dessine les barres ; il est en C, pour montrer comment du C++ l'appelle |
| `display/console` | les accents, dans une console de Windows |
| `data/temperatures.csv` | vingt-quatre températures, une par heure |

À essayer :

- F5 l'exécute. Écrivez `code/data/temperatures.csv 10` dans « Arguments du programme », au-dessus de la console :
  l'histogramme a dix barres.
- Effacez une valeur du fichier CSV, puis F5 : le programme dit la ligne qu'il ne sait pas lire.
- Le curseur sur `summarize`, dans `main.cpp` : F12 mène à sa définition, un second F12 à sa déclaration, Alt+O va de
  l'une à l'autre.
- Clic droit sur `measurements`, « Nouveau fichier C/C++… », modèle « En-tête et source » : de quoi ajouter une médiane.
