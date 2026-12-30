# DemoTextuel

Un projet sans diagramme : ses fichiers sont ceux que vous écrivez, et le programme commence au `main()` de `main.cpp`.

| Fichier | Ce qu'il fait |
| --- | --- |
| `main.cpp` | lit les arguments, enchaîne le reste |
| `mesures/lecture` | lit un fichier CSV, et dit la ligne qui ne se lit pas |
| `mesures/statistiques` | minimum, maximum, moyenne, écart type |
| `affichage/histogramme` | dessine les barres ; il est en C, pour montrer comment du C++ l'appelle |
| `affichage/console` | les accents, dans une console de Windows |
| `donnees/temperatures.csv` | vingt-quatre températures, une par heure |

À essayer :

- F5 l'exécute. Écrivez `code/donnees/temperatures.csv 10` dans « Arguments du programme », au-dessus de la console :
  l'histogramme a dix barres.
- Effacez une valeur du fichier CSV, puis F5 : le programme dit la ligne qu'il ne sait pas lire.
- Le curseur sur `resumer`, dans `main.cpp` : F12 mène à sa définition, un second F12 à sa déclaration, Alt+O va de
  l'une à l'autre.
- Clic droit sur `mesures`, « Nouveau fichier C/C++… », modèle « En-tête et source » : de quoi ajouter une médiane.
