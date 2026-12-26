---
paths:
  - "src/**"
---

# Le cœur

- `model.cpp` lit, normalise et écrit les fichiers ; ce qu'il ne connaît pas est écarté à la lecture.
  `analysis.cpp` type et vérifie ; `codegen.cpp` écrit le C++ ; `workspace.cpp` et `server.cpp` servent l'éditeur.
- Un VI s'écrit au plus petit format qui le décrit (`Vi::format()`), pour rester lisible par les versions d'avant.
- Le C++ généré est fait pour être lu : un commentaire par bloc (son repère sert à rendre les erreurs du compilateur
  au bon bloc), des noms tirés du diagramme, pas de macro.
- Zéro avertissement avec `-Wall -Wextra -Wpedantic -Wshadow`, g++ et clang++ ; chaque `std::` a son en-tête
  (`python3 tools/entetes.py`).
- Les branches Windows (`#if FL_WINDOWS`) se compilent ici contre `tests/winstub` (`-DFL_FAKE_WINDOWS`) : cela ne
  prouve que leur syntaxe.
- Un fil détaché se lance par `fl::launchDetached` (`http.h`), jamais par `std::thread(f).detach()` : même raison que
  dans le runtime (`docs/architecture.md` § 8, « Un fil par requête »).
- `embedded_assets.cpp` est généré (`filaire embed . src/embedded_assets.cpp`) : ne pas le modifier à la main.
