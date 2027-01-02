// ownpage.js — la page où se compose un élément à soi (« Mes éléments ») : un onglet du designer, dont le dessin n'est l'IHM d'aucun
// projet. Ses pièces s'y posent et s'y règlent comme sur une IHM (designer.js). Ce qu'elles montrent, ce sont les valeurs de
// l'élément : elles se lieront à des variables une fois l'élément posé.
//
// Son modèle est ce que garde le workspace (ownelements.js), { key, name, what, values, items }, à une chose près : ses pièces sont
// un peu en retrait du coin du canevas, et c'est en l'enregistrant qu'on compte leur place du coin de ce qu'elles couvrent, dont
// la taille est la sienne (settled, ownmodel.js). Ses images attendent ici d'être enregistrées avec lui.

import { S, ViewPage, Refusal, emit, showTab, reportError, onSession, saveSession, typeNatures } from './store.js';
import { api } from './api.js';
import { h, clone, snap } from './util.js';
import { askConfirm } from './dialogs.js';
import { field, textInput, select, remark, listTools, typeFields } from './fields.js';
import { ask } from './ask.js';
import { barGroup, barButton } from './bar.js';
import { GRID, holdersOf } from './sheet.js';
import { onPanel } from './elements.js';
import { isDecor } from './viewsheet.js';
import { isConcrete, typeLabel } from './types.js';
import { addValue, roled, settled } from './ownmodel.js';
import { followed, picturesOf } from './rules.js';
import { trialFields } from './trial.js';
import { ownElements, saveOwn, newKey, freeOwn, askOwn, problemOf, base64Of, pictureOf } from './ownelements.js';

const MARGIN = 2 * GRID;                 // le retrait de ses pièces
const ROOM = { w: 480, h: 320 };         // la feuille d'un élément neuf
const NEW = 'Nouvel élément';

export class OwnPage extends ViewPage {
  // own : son nom dans le workspace ; '' : il n'y est pas encore.
  constructor(own) {
    super('');
    this.own = own;
    this.name = own || NEW;
    this.room = { ...ROOM };      // la taille de la feuille : elle se tire, et ne s'enregistre pas
    this.images = {};             // ses images : nom -> leur contenu, en base64
    this.boxes = new Map();       // la place de ses pièces sur la feuille, au dernier dessin (designer.js)
    this.value = '';              // la valeur que règle sa fiche ; '' : la première
    this.trial = { on: false, values: new Map() };   // « Essayer » (trial.js)
  }

  // Ce que la session en retient : rien d'un élément qui n'est pas encore au workspace.
  session() {
    return this.own ? ['', null, 'own', this.own] : null;
  }

  // Le lit, ou le relit. quiet : au retour dans la fenêtre, sans rien dire s'il ne se lit plus, ni toucher à ce qu'on a changé ici.
  async reread(quiet = false) {
    if (!this.own) {
      if (!this.loaded) this.take({ key: newKey(), name: '', what: '', w: 0, h: 0, values: [], items: [], images: {} }, '');
      return;
    }
    // Renommé dans la palette : c'est encore lui.
    const now = this.model && !ownElements().some((e) => e.name === this.own) ? ownElements().find((e) => e.key === this.model.key) : null;
    if (now) {
      this.own = now.name;
      saveSession();
    }
    try {
      const { element, digest } = await api.ownElement(this.own);
      if (!(quiet && (this.unsaved || digest === this.digest))) this.take(element, digest);
    } catch (err) {
      if (quiet) return;
      if (this.loaded) {
        reportError(err);
        return;
      }
      this.error = err.message;
      emit('view', this);
    }
  }

  take({ key, name, what = '', w, h: tall, values, items, images = {} }, digest) {
    const inside = holdersOf(items);
    const set = (it) => (inside.has(it.id) ? it : { ...it, x: (Number(it.x) || 0) + MARGIN, y: (Number(it.y) || 0) + MARGIN });
    const model = { key, name, what, values: clone(values), items: roled(clone(items), values).map(set) };
    const text = JSON.stringify(model);
    if (this.loaded && text !== JSON.stringify(this.model)) this.undoStack.length = this.redoStack.length = 0;
    const side = (k, size) => Math.max(ROOM[k], snap(size + 2 * MARGIN + GRID / 2 - 1, GRID));
    this.room = { w: Math.max(this.room.w, side('w', w)), h: Math.max(this.room.h, side('h', tall)) };
    this.images = { ...images };
    Object.assign(this, { model, saved: text, digest, unsaved: false, dirty: false, loaded: true, error: '', name: name || NEW });
    this.listFiles();
    this.version++;
    emit('view', this);
    emit('tabs');
  }

  listFiles() {
    this.files = Object.entries(this.images).map(([path, data]) => ({ path, size: data.length }));
  }

  // Une image de plus : elle prend un autre nom si elle en a déjà une autre du sien. Rend ce nom.
  async addFile(name, bytes) {
    const data = await base64Of(new Blob([bytes]));
    const dot = name.lastIndexOf('.');
    let said = name;
    for (let k = 2; said in this.images && this.images[said] !== data; k++) said = `${name.slice(0, dot)}-${k}${name.slice(dot)}`;
    this.images[said] = data;
    this.listFiles();
    return said;
  }

  // L'adresse de l'une d'elles.
  async readFile(name) {
    return pictureOf(name, this.images[name]);
  }

  // Le garde au workspace. Un élément neuf demande son nom ; ce qui a changé sur le disque depuis n'est écrasé qu'après l'avoir
  // demandé. Rend vrai s'il est enregistré.
  async write() {
    if (!this.model.items.length) throw new Refusal('Cet élément est vide : posez-y au moins une pièce.');
    const { name, what, values, items, w, h: tall } = settled(this.model, this.boxes);
    const element = { key: this.model.key, name, what, w, h: tall, values, items };
    if (!element.name) {
      const said = await askOwn({ title: 'Garder cet élément', element: { ...element, name: freeOwn('Élément') } });
      if (!said) return false;
      Object.assign(element, said);
      Object.assign(this.model, { name: said.name, what: said.what });
      for (const value of this.model.values) value.name = said.values.find((v) => v.id === value.id)?.name || value.name;
    }
    const text = JSON.stringify(this.model);
    const used = new Set(items.flatMap(picturesOf));
    element.images = Object.fromEntries(Object.entries(this.images).filter(([file]) => used.has(file)));
    let kept;
    try {
      kept = await saveOwn(element, this.own, this.digest);
    } catch (err) {
      if (err.status !== 409) throw err;
      const yes = await askConfirm({
        title: 'Écraser cet élément ?', okLabel: 'Écraser', danger: true,
        message: `${err.message} L'enregistrer d'ici remplacerait cette autre version. Pour la garder, annulez, fermez l'onglet sans enregistrer et rouvrez-le.`,
      });
      if (!yes) return false;
      kept = await saveOwn(element, this.own, '');
    }
    const unsaved = JSON.stringify(this.model) !== text;
    Object.assign(this, { own: kept.element.name, name: kept.element.name, digest: kept.digest, saved: text, unsaved, dirty: unsaved });
    saveSession();
    emit('view', this);
    emit('tabs');
    return true;
  }
}

// Ouvre la page d'un élément ; '' : d'un élément neuf.
export function openOwn(name = '', activate = true) {
  let page = name && S.tabs.find((t) => t.own === name);
  if (!page) {
    page = new OwnPage(name);
    S.tabs.push(page);
  }
  if (activate) showTab(S.tabs.indexOf(page));
}
onSession('own', (name) => openOwn(name, false));

// --- Sa fiche ---------------------------------------------------------------------------------------------------------------

const refused = (why) => reportError(new Refusal(why));

// La fiche de la page, quand rien n'y est choisi : le nom de l'élément, sa description, ses valeurs, de quoi les essayer. change(fn(
// modèle)) : un geste ; again() : la fiche se redessine ; size : celle de ce que couvrent ses pièces, { w, h } ; rien, s'il n'y en a
// pas ; trial : { changed, back }, comme pour trialFields.
export function ownPageFields(page, { change, again, size, trial }) {
  const { model } = page;
  const { values } = model;
  const now = values.find((v) => v.id === page.value) || values[0];
  const k = values.indexOf(now);
  const used = !!now && model.items.some((it) => [it.var, ...(Array.isArray(it.more) ? it.more : []), ...followed(it)].includes(now.id));
  const move = (by) => {
    page.value = now.id;   // c'est encore elle que règle la fiche
    change((m) => { m.values.splice(k + by, 0, ...m.values.splice(k, 1)); });
  };
  return [
    field('Nom', textInput('own-name', model.name, (v) => {
      const name = v.trim();
      const problem = name === model.name ? '' : problemOf(name, page.own);
      if (problem) {
        refused(problem);
        again();
      } else change((m) => { m.name = name; });
    }), 'Celui de sa tuile, dans la palette.'),
    field('Description', textInput('own-what', model.what, (v) => change((m) => { m.what = v.trim(); })), 'Une ligne, montrée au survol de sa tuile.'),
    remark('own-size', size ? `Sa taille : ${size.w} × ${size.h}` : 'Vide',
      'Celle de ce que ses pièces couvrent ensemble. Une fois posé, il s\'étire par son coin, et ses pièces avec lui.'),
    h('div', { class: 'insp-sub', 'data-key': 'own-values' }, 'Ses valeurs', ask(
      'Ce que montrent ses pièces. Chaque commande, chaque indicateur que vous posez en reçoit une ; deux pièces peuvent montrer la même. '
      + 'Une fois l\'élément posé sur une IHM, sa fiche lie chacune à une variable du projet.', { label: 'Ses valeurs' })),
    now ? [
      field('Valeur', select('own-value', now.id, values.map((v, n) => [v.id, `${n + 1}. ${v.name}`]), (id) => {
        page.value = id;
        again();
      }), 'Celle que règlent les champs qui suivent.'),
      ...ownValueFields(page, now, { change, again }),
    ] : null,
    listTools(barGroup('Ajouter', barButton('own-value-add', 'Ajouter une valeur', { icon: 'add', text: !now, onclick: () => change((m) => { page.value = addValue(m.values, 'Valeur', 'f64', false).id; }) })),
      now && values.length > 1 ? barGroup('Déplacer',
        barButton('own-value-up', 'Monter', { icon: 'up', off: k === 0, title: 'plus haut dans la fiche de l\'élément posé', onclick: () => move(-1) }),
        barButton('own-value-down', 'Descendre', { icon: 'down', off: k === values.length - 1, title: 'plus bas', onclick: () => move(1) })) : null,
      now ? barGroup('Retirer', barButton('own-value-del', 'Retirer la valeur', {
        icon: 'trash', off: used, title: used ? 'une pièce la montre, ou la suit' : 'aucune pièce ne la montre ni ne la suit', onclick: () => {
          page.value = (values[k + 1] || values[k - 1])?.id || '';
          change((m) => { m.values = m.values.filter((v) => v.id !== now.id); });
        },
      })) : null),
    trialFields(page, trial),
  ];
}

// Une valeur : son nom, son type, son rôle.
export function ownValueFields(page, value, { change, again }) {
  const edit = (fn) => change((m) => fn(m.values.find((v) => v.id === value.id), m));
  const { natures, items } = typeNatures('', value.type || null);
  return [
    field('Nom', textInput('own-value-name', value.name, (v) => {
      const name = v.trim();
      if (name && !page.model.values.some((x) => x.id !== value.id && x.name === name)) edit((x) => { x.name = name; });
      else {
        if (name) refused(`Cet élément a déjà une valeur « ${name} ».`);
        again();
      }
    }), 'Écrit dans la fiche de l\'élément posé, où on la lie ; et au-dessus de la pièce qui la montre, tant qu\'elle n\'a pas de libellé.'),
    ...(value.type ? typeFields(value.type, natures.filter(([type]) => onPanel(type)), (type) => {
      if (isConcrete(type) && onPanel(type)) edit((x) => { x.type = type; });
      else {
        refused(`Ce type (${typeLabel(type)}) ne se montre pas sur une IHM.`);
        again();
      }
    }, items.filter(([type]) => onPanel(type))) : [remark('own-value-type', 'Un type du projet où elle a été gardée', 'Elle se lie aux variables que ses pièces savent montrer.')]),
    field('Rôle', select('own-value-role', value.role, [['indicator', 'Indicateur'], ['control', 'Commande']], (role) => edit((x, m) => {
      x.role = role;
      for (const it of m.items) if (!isDecor(it.kind) && it.var === value.id) it.role = role;
    })), 'Un indicateur montre ce que le diagramme écrit ; une commande se règle, et le diagramme la lit.'),
  ];
}
