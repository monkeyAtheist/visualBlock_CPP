---
paths:
  - "web/**"
---

# L'éditeur

- Des modules ES sans framework ni étape de build : le navigateur charge `web/js/main.js`. Pas de paquet npm.
- `h(tag, attrs, …enfants)` (`util.js`) construit le DOM ; `doc.js` porte le modèle d'un VI ouvert, et toute
  modification passe par `doc.change(() => …)`, qui la rend annulable.
- Les textes de l'interface sont en français, avec ses guillemets (« ») et ses espaces insécables là où il en faut.
  Chaque nouveauté a sa ligne dans l'aide (`help.js`).
- `sheet.js`, `elements.js`, `graph.js`, `plot.js`, `dialogbox.js`, `types.js`, `util.js` sont aussi **la page d'un
  programme à IHM** (`ihm.html`, `ihm.js`), compilée dans l'exe : ils ne doivent rien importer du reste de l'éditeur.
- `node --check` ne suffit pas : `eslint --no-config-lookup -c tools/eslint.config.mjs web/js/*.js` doit ne rien dire.
- La fiche de droite (`inspector.js`) est reconstruite de façon différée à chaque changement : ne rien garder d'un
  élément de la fiche d'un tour à l'autre.
- Pendant le travail, l'outil lancé avec `--dev <racine>` sert ces fichiers depuis le disque : recharger la page suffit.
