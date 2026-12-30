// libsheet.js — la fiche d'une fonction de bibliothèque ou d'un extrait de code, à droite : ce qu'elle fait, un champ par
// paramètre, l'appel tel qu'il s'écrira, et de quoi l'insérer au curseur avec le #include qui manque. L'explorateur
// (libraries.js) l'ouvre ; elle prend la place de la fiche du fichier (filesheet.js) jusqu'à ce qu'on y revienne. Celle d'un
// convertisseur est à aidsheet.js.
//
// Ce qu'on écrit dans les champs y reste, le temps de la session : on peut insérer, revenir, changer une valeur.

import { h, put } from './util.js';
import { S, emit, activePage, openFile, projectInfo, reportError } from './store.js';
import { field, remark, select } from './fields.js';
import { icon } from './icons.js';
import { showMenu, toast } from './dialogs.js';
import { setPanel } from './panels.js';
import { highlighted } from './editor.js';
import { pickPath, BROWSE_TIPS } from './pathpick.js';
import { reachedHeaders, speaksC } from './codeindex.js';
import { headerNote } from './headers.js';
import { lastPart } from './skeletons.js';
import { entryAt, paramsOf, isUsed, givesValue, statement, headersOf, missingHeaders, includeLine, insertion } from './libcall.js';
import { editSnippet, keepValues, keptValues, removeSnippet } from './ownsnippets.js';
import { readHere, renderConverter } from './aidsheet.js';

export const KINDS = {
  function: ['ƒ', 'fonction'], method: ['ƒ', 'méthode'], class: ['C', 'classe'], struct: ['S', 'structure'], union: ['U', 'union'], enum: ['E', 'énumération'], type: ['T', 'type'],
  macro: ['#', 'macro'], constant: ['=', 'constante'], variable: ['v', 'variable'], concept: ['C', 'concept'], keyword: ['k', 'mot du langage'], operator: ['±', 'opérateur'],
  attribute: ['[]', 'attribut'], command: ['>', 'commande'], snippet: ['{}', 'extrait de code'], reference: ['?', 'aide-mémoire'], note: ['i', 'note'], converter: ['⇄', 'convertisseur'],
};

let shown = null;            // la fiche affichée
let ready = false;           // son premier champ prend la main, une fois qu'elle est dessinée
const said = new Map();      // fiche → { values, target } : ce qu'on y a écrit

const written = (entry) => {
  if (!said.has(entry)) said.set(entry, { values: {}, target: '' });
  return said.get(entry);
};

// Le fichier où l'on est, tel que le voient les champs et le texte d'un extrait (snippets.js).
export const aroundOf = (page) => ({
  file: page.file, project: page.project, c: speaksC(page), text: page.view.code.text(), at: page.view.input.selectionStart, date: new Date(), kept: keptValues(),
});

export const shownEntry = () => shown;
export function openEntry(entry, { ready: hand = false } = {}) {
  shown = entry;
  ready = hand;
  if (entry?.kind === 'converter') readHere(entry.id, activePage());
  if (entry) setPanel('right', true);
  emit('library-entry', entry);
}

// Insère l'appel ou l'extrait au curseur du fichier affiché, avec les #include qui manquent ; un convertisseur s'ouvre.
export function insertEntry(base) {
  const page = activePage();
  if (page?.kind !== 'file' || !page.view) return;
  if (base.kind === 'converter') {
    openEntry(base);
    return;
  }
  const entry = entryAt(base, aroundOf(page));
  const { code, input } = page.view;
  const { values, target } = written(base);
  const missing = code.text().trim() ? missingHeaders(code.text(), headersOf(entry), reachedHeaders(page).names) : [];
  const list = insertion(code.text(), input.selectionStart, input.selectionEnd, entry, values, target, reachedHeaders(page).names);
  if (!list) {
    toast(entry.why, 'error');
    return;
  }
  input.focus({ preventScroll: true });
  code.edits(list);
  if (missing.length) toast(`Ajouté aussi : ${missing.map(includeLine).join(', ')}`);
  const kept = paramsOf(entry).filter((p) => p.keep).map((p) => [p.keep, String(values[p.name] ?? p.start).trim()]);
  if (kept.length) keepValues(Object.fromEntries(kept));
  if (entry.once && said.delete(base)) emit('library-entry', shown);
}

// Les changements qui la posent là où on l'a lâchée ; null : elle a sa place à elle.
export function dropped(base, page, text, at) {
  const entry = entryAt(base, { ...aroundOf(page), text, at });
  const list = insertion(text, at, at, entry, written(base).values, written(base).target, reachedHeaders(page).names);
  if (!list) toast(entry.why, 'error');
  return list || [];
}

const button = (key, label, onclick, { primary = false, danger = false, title = null } = {}) => h('button', { type: 'button', class: 'btn' + (primary ? ' primary' : '') + (danger ? ' danger' : ''), 'data-key': key, title, onclick }, label);

// Un texte de fiche : des phrases, dont une adresse s'ouvre dans le navigateur, et du code entre ```.
const ADDRESS = /(https?:\/\/[^\s<>"]*[^\s<>".,;:)])/;
const linked = (text) => text.replace(/`([^`]+)`/g, '$1').split(ADDRESS).map((part, k) => (k % 2
  ? h('a', { href: part, target: '_blank', rel: 'noopener', 'data-key': 'bib-link' }, part.replace(/^https?:\/\//, '')) : part));
function prose(text, ctx) {
  return text.split(/```\w*\n([\s\S]*?)\n?```/).map((part, k) => {
    if (k % 2) return h('pre', { class: 'insp-code' }, highlighted(part, ctx));
    return part.trim() ? part.trim().split(/\n{2,}/).map((p) => h('p', { class: 'insp-text bib-prose' }, linked(p))) : null;
  });
}

// Le champ d'un paramètre : sa valeur, et le menu de celles qu'il admet, ou le navigateur de fichiers.
function valueField(page, p, now, redraw) {
  const set = (value) => {
    now.values[p.name] = value;
    redraw();
  };
  const key = 'bib-' + p.name;
  const value = Object.hasOwn(now.values, p.name) ? now.values[p.name] : p.start;
  if (p.map || p.pick) return select(key, value, p.pick || p.options.map(([v]) => [v, v]), set);
  const input = p.lines ? h('textarea', { class: 'field', 'data-key': key, spellcheck: 'false', rows: 3 })
    : h('input', { type: 'text', class: 'field', 'data-key': key, spellcheck: 'false', autocomplete: 'off', title: p.type || null });
  input.value = value;
  input.addEventListener('input', () => set(input.value));
  // Choisie au menu, ou dans le navigateur de fichiers : la fiche a pu se redessiner entre-temps, et son champ n'est plus celui-ci.
  const put = (text) => {
    const field = input.isConnected ? input : document.querySelector(`#inspector [data-key="${key}"]`);
    if (!field) return;
    field.value = text;
    field.dispatchEvent(new Event('input'));
    field.focus();
  };
  const list = [...(p.options || []), ...(p.presets || []).filter((x) => !p.options?.some(([v]) => v === x)).map((x) => [x, ''])].filter(([v]) => v);
  const more = p.path ? h('button', {
    type: 'button', class: 'tb ic', 'data-key': `${key}-more`, title: BROWSE_TIPS[p.path === 'folder' ? 'folder' : 'open'], 'aria-label': 'Parcourir…',
    onclick: async () => {
      const path = await pickPath(page.project, { kind: p.path === 'folder' ? 'folder' : 'open' }, input.value.replace(/^"|"$/g, ''));
      if (path) put(`"${path.replace(/\\/g, '\\\\')}"`);
    },
  }, icon('folder', 14)) : list.length ? h('button', {
    type: 'button', class: 'tb ic', 'data-key': `${key}-more`, title: 'Les valeurs possibles', 'aria-label': `Valeurs de ${p.label || p.name}`, 'aria-haspopup': 'menu',
    onclick: (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      showMenu(r.right - 240, r.bottom + 2, list.map(([v, what]) => ({ label: v, hint: what || null, action: () => put(v) })), { className: 'values' });
    },
  }, icon('caret', 12)) : null;
  return p.lines ? input : h('span', { class: 'bib-value' }, input, more);
}

// Les gestes d'un extrait que l'utilisateur garde : le corriger, le retirer.
const ownButtons = (entry, c) => [
  button('bib-edit', 'Modifier…', async () => {
    const now = await editSnippet({ entry, c }).catch(reportError);
    if (!now) return;
    said.delete(entry);
    openEntry(now);
  }),
  button('bib-delete', 'Supprimer', async () => {
    if (await removeSnippet(entry).catch(reportError)) openEntry(null);
  }, { danger: true }),
];

// Le premier champ vide, à défaut le premier.
function handOver() {
  if (!ready) return;
  ready = false;
  const fields = [...document.querySelectorAll('#inspector .insp-field input.field, #inspector .insp-field textarea')];
  const el = fields.find((f) => !f.value) || fields[0];
  el?.focus();
  el?.select();
}

export function renderEntrySheet(root, page, titleLine) {
  if (!shown || page.kind !== 'file' || !page.view) return false;
  const base = shown;
  const entry = entryAt(base, aroundOf(page));
  const c = speaksC(page);
  const ctx = { c, file: true };
  put(root,
    h('button', { type: 'button', class: 'link bib-back', 'data-key': 'bib-back', onclick: () => openEntry(null) }, icon('go-back', 12), lastPart(page.file)),
    titleLine(entry.name, 'explorateur', 'les bibliothèques et les outils'));
  if (ready) setTimeout(handOver, 0);      // la fiche se range d'abord en sections
  if (entry.kind === 'converter') {
    renderConverter(root, page, entry);
    return true;
  }
  const now = written(base);
  const params = paramsOf(entry);
  put(root,
    h('div', { class: 'insp-kind' }, `${KINDS[entry.kind]?.[1] || ''}, ${entry.path.join(' › ')}`),
    entry.sig ? h('pre', { class: 'insp-code' }, highlighted(entry.sig, ctx)) : null,
    entry.what ? h('p', { class: 'insp-text' }, entry.what) : null,
    h('dl', { class: 'insp-facts bib-facts' },
      entry.header ? [h('dt', {}, 'En-tête'), h('dd', { class: 'bib-code' }, headersOf({ header: entry.header }).map((x) => (x.quoted ? `"${x.name}"` : `<${x.name}>`)).join(' '))] : null,
      entry.returns && !['void', ''].includes(entry.returns) ? [h('dt', {}, 'Rend'), h('dd', {}, h('span', { class: 'bib-code' }, entry.returns), entry.returnsWhat ? ` : ${entry.returnsWhat}` : '')] : null));
  // Ce qu'elle demande de plus que le compilateur : une norme plus récente, Windows, une bibliothèque à installer.
  const standard = projectInfo(page.project)?.standard;
  const note = headersOf(entry).filter((x) => !x.quoted).map((x) => headerNote(x.name, { standard, windows: S.info?.platform === 'windows' })).find(Boolean);
  if (note) root.append(remark('bib-needs', ...note));
  if (entry.note) root.append(remark('bib-note', ...entry.note));
  if (entry.file) root.append(h('button', { type: 'button', class: 'link bib-declared', 'data-key': 'bib-declared', onclick: () => openFile(page.project, entry.file, entry.line) }, `Voir ${entry.file}, ligne ${entry.line}`));

  const preview = h('pre', { class: 'insp-code' + (entry.kind === 'snippet' ? ' lines' : ''), 'data-key': 'bib-preview' });
  const adds = h('div', { class: 'insp-hint', 'data-key': 'bib-adds' });
  const rows = new Map();
  const redraw = () => {
    for (const p of params) rows.get(p).hidden = !isUsed(p, params, now.values);
    preview.replaceChildren(highlighted(statement(entry, now.values, now.target), ctx));
    const missing = missingHeaders(page.text, headersOf(entry), reachedHeaders(page).names);
    adds.textContent = missing.length ? `Ajoute ${missing.map(includeLine).join(', ')}.` : '';
    adds.hidden = !missing.length;
  };
  for (const p of params) {
    const row = field(p.label || p.name, valueField(page, p, now, redraw), [p.type, p.what].filter(Boolean).join(' : '));
    // Un long nom va à la ligne entre deux de ses mots : security|Attributes.
    if (!p.label) row.querySelector('.insp-label').replaceChildren(...p.name.split(/(?<=[a-z0-9])(?=[A-Z])|(?<=_)/).flatMap((word, k) => (k ? [h('wbr'), word] : [word])));
    row.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' || e.target.tagName !== 'INPUT') return;
      e.preventDefault();
      insertEntry(base);
    });
    rows.set(p, row);
  }
  if (params.length) root.append(h('h3', { class: 'insp-sub' }, entry.kind === 'snippet' ? 'Champs' : 'Paramètres'), ...rows.values());
  root.append(h('h3', { class: 'insp-sub' }, 'Insérer'));
  if (givesValue(entry)) {
    const target = h('input', { type: 'text', class: 'field bib-code', 'data-key': 'bib-target', placeholder: 'auto resultat', spellcheck: 'false', autocomplete: 'off' });
    target.value = now.target;
    target.addEventListener('input', () => {
      now.target = target.value;
      redraw();
    });
    root.append(field('Affecter à', target, 'La variable qui reçoit ce que l\'appel rend : « total », ou « auto total » pour la déclarer.'));
  }
  root.append(preview, adds, h('div', { class: 'insp-actions' },
    button('bib-insert', 'Insérer', () => insertEntry(base), { primary: true, title: 'Au curseur du fichier, avec ses #include (Entrée, depuis un champ)' }),
    button('bib-copy', 'Copier', async () => {
      try {
        await navigator.clipboard.writeText(statement(entry, now.values, now.target));
        toast('Copié.');
      } catch {
        toast('Le presse-papiers n\'est pas accessible : sélectionnez le texte et copiez-le.', 'error');
      }
    }),
    params.length ? button('bib-reset', 'Réinitialiser', () => {
      said.delete(base);
      emit('library-entry', base);
    }) : null, entry.own ? ownButtons(base, c) : null));
  redraw();

  const list = (title, rowsOf) => root.append(h('h3', { class: 'insp-sub' }, title), h('dl', { class: 'bib-list' },
    rowsOf.map(([name, what]) => [h('dt', {}, highlighted(name, ctx)), what ? h('dd', {}, what) : null])));
  if (entry.values?.length) list('Valeurs', entry.values);
  if (entry.methods?.length) list('Méthodes', entry.methods);
  if (entry.more) root.append(h('h3', { class: 'insp-sub' }, entry.more.includes('```') ? 'Exemples' : 'Remarques'), ...prose(entry.more, ctx).flat(2).filter(Boolean));
  return true;
}
