// Chaque extrait de l'outil (web/js/snippets.js), inséré comme le fait sa fiche dans un fichier qui se compile : écrit la liste
// en JSON, [{ nom, langue, windows, fichier, texte }]. Lancé par tests/test_extraits.py, qui les compile.
const { snippetsFor } = await import('../web/js/snippets.js');
const { entryAt, insertion } = await import('../web/js/libcall.js');

const DEDANS = ['Sortie unique (goto)', 'Ressource rendue toute seule', 'Lire un fichier ligne à ligne', 'Ouvrir un port série (Windows)', 'Commentaire de fonction'];
const VIDES = ['main', 'WinMain', 'DllMain'];                  // ils font tout le fichier
const EN_TETES = ['Garde d\'en-tête', 'Bloc extern "C"'];
const autour = { project: 'Essai', date: new Date(2026, 11, 30), kept: { societe: 'Essais & Cie', auteur: 'Dupont' } };
const pose = (e, c, fichier, texte, a, b = a) => insertion(texte, a, b, entryAt(e, { ...autour, file: fichier, c, text: texte, at: a }))
  .reduce((t, x) => t.slice(0, x.from) + x.text + t.slice(x.to), texte);

const out = [];
for (const c of [true, false]) {
  const langue = c ? 'c' : 'cpp';
  const tous = snippetsFor(c).flatMap((g) => g.entries);
  for (const e of tous) {
    const n = out.length;
    const entete = EN_TETES.includes(e.name);
    const fichier = `extrait${n}.${entete ? 'h' : langue}`;
    let avant = VIDES.includes(e.name) ? '' : entete ? '#pragma once\n\nint lire(int voie);\n' : `int essai${n}(void);\nint essai${n}(void)\n{\n    \n    return 0;\n}\n`;
    if (e.name === 'Évolution') avant = pose(tous.find((x) => x.name === 'En-tête de fichier'), c, fichier, avant, 0);
    const a = DEDANS.includes(e.name) ? avant.indexOf('{\n    ') + 6 : entete ? avant.indexOf('int') : avant.length;
    const texte = pose(e, c, fichier, avant, a, e.name.startsWith('Bloc') ? avant.length - 1 : a);
    out.push({ nom: e.name, langue, windows: /windows\.h/.test(texte), fichier, texte });
  }
}
console.log(JSON.stringify(out));
