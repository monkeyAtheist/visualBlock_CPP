// aidmenu.js — les aides à l'écriture d'un fichier de code, dans ses menus (filepage.js) : « Insérer », au menu « Édition » et
// au clic droit ; ce que le curseur désigne ; la sélection gardée comme extrait ; et « /** » suivi d'Entrée.

import { toast } from './dialogs.js';
import { reportError } from './store.js';
import { speaksC } from './codeindex.js';
import { lineStart, lineEnd } from './editkeys.js';
import { snippetsFor, functionComment, dedent } from './snippets.js';
import { ownEntries, editSnippet } from './ownsnippets.js';
import { CONVERTERS, valueHere } from './aidsheet.js';
import { openEntry, insertEntry } from './libsheet.js';
import { showSnippets } from './libraries.js';

// Un extrait sans champ s'insère aussitôt ; un autre, un convertisseur, ouvre sa fiche, prête à remplir.
const direct = (entry) => entry.kind === 'snippet' && !entry.params.length;
const line = (entry) => ({
  key: `m-aid-${entry.name}`, label: entry.name + (direct(entry) ? '' : '…'), title: entry.what || null, action: () => (direct(entry) ? insertEntry(entry) : openEntry(entry, { ready: true })),
});

// Garde la sélection comme extrait, sans le retrait de ses lignes ; rien de choisi : tout le fichier.
async function keep(page) {
  const { code, input } = page.view;
  const text = code.text();
  let a = input.selectionStart;
  if (!text.slice(lineStart(text, a), a).trim()) a = lineStart(text, a);
  const entry = await editSnippet({ code: dedent(input.selectionStart === input.selectionEnd ? text : text.slice(a, input.selectionEnd)), c: speaksC(page) });
  if (entry) toast(`« ${entry.name} » est dans vos extraits.`);
}

export function insertItems(page) {
  const own = ownEntries();
  const { input } = page.view;
  return [
    { key: 'm-aid-snippets', label: 'Extrait de code…', hint: 'Ctrl+Alt+I', action: showSnippets },
    ...(own.length ? [{ head: 'Mes extraits' }, ...own.slice(0, 12).map(line)] : []),
    { head: 'Commentaires' },
    ...snippetsFor(speaksC(page)).find((g) => g.name === 'Commentaires').entries.map(line),
    { head: 'Convertisseurs' },
    ...CONVERTERS.map(line),
    '-',
    {
      key: 'm-aid-keep', label: input.selectionStart === input.selectionEnd ? 'Garder ce fichier comme extrait…' : 'Garder la sélection comme extrait…',
      action: () => keep(page).catch(reportError),
    },
  ];
}

// La couleur ou le nombre où est le curseur : de quoi le lire autrement, et le changer.
export function hereItems(page) {
  const here = valueHere(page);
  if (!here) return [];
  const entry = (id) => CONVERTERS.find((c) => c.id === id);
  const said = here.text.length > 24 ? here.text.slice(0, 23) + '…' : here.text;
  const item = (id, label) => ({ key: `m-here-${id}`, label, hint: said, action: () => openEntry(entry(id), { ready: true }) });
  return [here.id === 'number' ? item('number', 'Convertir ce nombre') : null, here.id === 'color' || here.both ? item('color', 'Changer cette couleur') : null].filter(Boolean);
}

// « /** » puis Entrée au-dessus d'une fonction : son commentaire, une ligne par paramètre. Vrai : c'est fait.
export function commentKey(page, e) {
  if (e.key !== 'Enter' || e.ctrlKey || e.shiftKey || e.altKey || e.metaKey) return false;
  const { code, input } = page.view;
  const at = input.selectionStart;
  const text = code.text();
  if (at !== input.selectionEnd || !/^\s*\/\*\*$/.test(text.slice(lineStart(text, at), at)) || text.slice(at, lineEnd(text, at)).trim()) return false;
  const change = functionComment(text, at, [at - 3, at]);
  if (!change) return false;
  e.preventDefault();
  code.edit(change);
  return true;
}
