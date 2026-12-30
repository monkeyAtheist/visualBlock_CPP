// ownsnippets.js — les extraits de code que l'utilisateur garde (src/snippets.h), et ce que retiennent les champs d'un en-tête
// de fichier : les lire, les dire à l'explorateur (libraries.js), la boîte qui en garde un ou le corrige.

import { h } from './util.js';
import { api } from './api.js';
import { emit } from './store.js';
import { askConfirm, askForm, toast } from './dialogs.js';
import { ask } from './ask.js';
import { codeField } from './editor.js';
import { ownSnippet, fieldsOf, knownFields } from './snippets.js';

let store = null;            // { snippets, values, file, error }, une fois lu
let reading = null;          // la promesse de les avoir lus
let entries = [];            // une fiche par extrait, dans l'ordre de leurs noms

function read(data) {
  const before = new Map(entries.map((e) => [JSON.stringify([e.name, e.what, e.code]), e]));
  store = data;
  if (data.error) toast(`Vos extraits : ${data.error}`, 'error');
  // La même fiche tant que l'extrait n'a pas changé : elle garde ce qu'on y a écrit.
  entries = [...data.snippets].sort((a, b) => a.name.localeCompare(b.name, 'fr', { sensitivity: 'base', numeric: true }))
    .map((s) => before.get(JSON.stringify([s.name, s.what || '', s.code])) || ownSnippet(s));
  emit('snippets');
}

// Les lit, une fois ; ce qui les montre l'apprend par « snippets ».
export function snippetsRead() {
  reading ||= api.snippets().then(read).catch((err) => {
    reading = null;
    throw err;
  });
  return reading;
}

// Les fiches des extraits gardés ; aucune tant qu'on ne les a pas lus.
export function ownEntries() {
  snippetsRead().catch(() => {});
  return entries;
}
export const snippetsError = () => store?.error || '';
export const keptValues = () => store?.values || {};

// Retient ce que valent ces champs, s'il y a du nouveau. Un refus se dit, sans défaire l'insertion.
export function keepValues(values) {
  if (Object.entries(values).every(([k, v]) => (keptValues()[k] || '') === v)) return;
  api.keepValues(values).then(read, (err) => toast(`Pas retenu pour la prochaine fois : ${err.message}`, 'error'));
}

// La boîte qui garde un extrait ; entry : celui qu'on corrige. Rend sa fiche, ou null.
export async function editSnippet({ entry = null, code = '', c = false } = {}) {
  const name = h('input', { type: 'text', class: 'field', value: entry?.name || '', spellcheck: 'false', autocomplete: 'off', maxlength: '80', 'data-key': 'sn-name' });
  const what = h('input', { type: 'text', class: 'field', value: entry?.what || '', autocomplete: 'off', maxlength: '300', 'data-key': 'sn-what' });
  const message = h('div', { class: 'field-error', role: 'alert' });
  const fields = h('div', { class: 'insp-hint', 'data-key': 'sn-fields' });
  const text = codeField({ key: 'sn-code', value: entry ? entry.code : code, mode: 'code', multiline: true, rows: 6, label: 'Code de l\'extrait', context: () => ({ c, file: true }), onCommit: () => {}, onInput: () => show() });
  const show = () => {
    const list = fieldsOf(text.input.value);
    fields.textContent = list.length ? `${list.length === 1 ? 'Champ' : 'Champs'} : ${list.join(', ')}.` : '';
    fields.hidden = !list.length;
  };
  show();
  const saved = await askForm({
    title: entry ? 'Modifier l\'extrait' : 'Garder un extrait', okLabel: entry ? 'Enregistrer' : 'Garder', wide: true,
    build: () => [
      h('label', { class: 'dialog-label' }, h('span', {}, 'Nom'), name),
      h('label', { class: 'dialog-label' }, h('span', {}, 'Ce qu\'il fait'), what),
      h('div', { class: 'dialog-label' }, h('span', {}, 'Code ', ask(
        'Écrivez {{nom}} là où une valeur change d\'une fois à l\'autre : la fiche en fait un champ. {{port=COM3}} lui donne sa valeur d\'office, et {{|}} dit où va le curseur, ou ce qui était sélectionné. '
        + `Ces champs se remplissent seuls : ${knownFields.join(', ')}, auteur.`, { label: 'Champs d\'un extrait', topic: 'explorateur' }))),
      text, fields, message,
    ],
    submit: () => {
      const said = { name: name.value.trim(), what: what.value.trim(), code: text.input.value };
      if (!said.name || !said.code.trim()) {
        message.textContent = said.name ? 'Un extrait a du code.' : 'Donnez-lui un nom.';
        (said.name ? text.input : name).focus();
        return undefined;
      }
      if (entries.some((e) => e !== entry && e.name.toLowerCase() === said.name.toLowerCase())) {
        message.textContent = 'Vous avez déjà un extrait de ce nom.';
        name.focus();
        return undefined;
      }
      return said;
    },
  });
  if (!saved) return null;
  read(await api.saveSnippet(saved, entry?.name || ''));
  return entries.find((e) => e.name === saved.name) || null;
}

// Retire un extrait, après confirmation ; vrai si c'est fait.
export async function removeSnippet(entry) {
  if (!(await askConfirm({ title: `Supprimer « ${entry.name} » ?`, message: 'Cet extrait quitte votre liste. Le code où vous l\'avez inséré ne change pas.', okLabel: 'Supprimer', danger: true }))) return false;
  read(await api.deleteSnippet(entry.name));
  return true;
}
