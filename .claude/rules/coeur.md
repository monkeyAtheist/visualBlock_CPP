---
paths:
  - "src/**"
---

# Le cœur

- `model.cpp` lit, normalise et écrit les fichiers ; ce qu'il ne connaît pas est écarté à la lecture.
  `analysis.cpp` type et vérifie ; `codegen.cpp` écrit le C++ ; `workspace.cpp` et `server.cpp` servent l'éditeur.
- Un VI s'écrit au plus petit format qui le décrit (`Vi::format()`), pour rester lisible par les versions d'avant.
- Le C++ généré est fait pour être lu : un commentaire par bloc (son repère sert à rendre les erreurs du compilateur
  au bon bloc), des noms tirés du diagramme, pas de macro. Un nom que l'outil y ajoute est en anglais (`pending_n1`,
  `fl_site` ; la liste des mots : `tests/test_core.py`), son commentaire en français.
- Une variable globale liée à une IHM — posée sur une face-avant, ou nommée par la vue web — devient une commande ou un
  indicateur de l'espace `flg` (`LiveGlobals`, `codegen.h` ; `faceGlobals`, `viewLinks`). Sans IHM, le code généré ne
  change pas d'un octet : `tests/test_globales_ihm.py` le tient.
- Le nœud « Propriétés » d'un élément de l'IHM (`ihmprop`, format 47 ; `docs/architecture.md` § 5, § 6) : ses broches se
  typent d'après la seule table des éléments (`ihmKey`, `view.cpp`), sans savoir quelle IHM montrera sa cible — le même
  VI sert de programme, de face-avant exécutée seule et de sous-VI. C'est le générateur qui le sait, programme par
  programme (`props_`, `faced_`, `codegen.cpp`) : là où l'IHM ne montre pas la cible, le code ne fait rien voyager. Une
  cible que rien ne montre est donc un avertissement (`checkIhmProps`), jamais une erreur. Une variable visée est un
  usage : une globale visée ne se retire pas (`Workspace::setGlobals`).
- Les VI de rappel d'une IHM (la clé `on` d'un élément, format 50 des VI, 7 des vues ; `docs/architecture.md` § 5, § 6)
  se lisent en un seul endroit, `ihmCallbacks` (`view.cpp`) : la vérification et `fl_callbacks.cpp` (`callbacksFile`,
  `codegen.cpp`) s'en servent toutes deux. Une règle sur ce qu'un VI de rappel peut être ou recevoir s'écrit là
  (`callbackRefusal`, `callbackInput`, `callbackTakes`) ; la liste de l'éditeur n'écarte que ce qui saute aux yeux.
- Zéro avertissement avec `-Wall -Wextra -Wpedantic -Wshadow`, g++ et clang++ ; chaque `std::` a son en-tête
  (`python3 tools/entetes.py`).
- Les branches Windows (`#if FL_WINDOWS`) se compilent ici contre `tests/winstub` (`-DFL_FAKE_WINDOWS`) : cela ne
  prouve que leur syntaxe.
- Un fil détaché se lance par `fl::launchDetached` (`http.h`), jamais par `std::thread(f).detach()` : même raison que
  dans le runtime (`docs/architecture.md` § 8, « Un fil par requête »).
- `embedded_assets.cpp` est généré (`filaire embed . src/embedded_assets.cpp`) : ne pas le modifier à la main.
