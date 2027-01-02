// ownelements.js — « Mes éléments », dans l'éditeur : ceux que l'utilisateur compose, garde dans son workspace
// (src/ownelements.h), et pose sur les IHM de tous ses projets.
//
// Ce module en tient la liste, les dessine en petit dans la palette — une tuile chacun, avec son nom —, et fait ce qui se fait
// d'eux hors d'une IHM : les nommer, les dupliquer, les écrire dans un fichier, en reprendre un d'un fichier, les retirer. Ce
// qu'on en fait dans une vue — garder ce qui est choisi, poser, reprendre un modèle — est dans ownsheet.js, d'après le calcul
// d'ownmodel.js.
//
// L'événement « own » (store.js) dit que la liste a changé.

import { S, on, emit, reportError, reveal, Refusal } from './store.js';
import { api } from './api.js';
import { isDark } from './theme.js';
import { renderToolbox } from './toolbox.js';
import { h, clone } from './util.js';
import { askForm, askConfirm, nameError, showMenu, toast } from './dialogs.js';
import { field, textInput, remark } from './fields.js';
import { barButton } from './bar.js';
import { hasScale } from './elements.js';
import { initialOf } from './sheet.js';
import { drawView, viewItems } from './viewsheet.js';
import { splitType, isIntBase, isFloatBase, typeAbbr, typeLabel } from './types.js';
import { valuesShown } from './ownmodel.js';
import { pageTree } from './pagetree.js';

// --- La liste -------------------------------------------------------------------------------------------------------------

const own = { list: [], problems: [], workspace: null };
let reading = null;

// Eux, dans l'ordre de leurs noms ; de chacun, « images » ne dit que les noms et les tailles (/api/own), « digest » est
// l'empreinte de son fichier.
export const ownElements = () => own.list;

// Relit la liste, et le dit si elle a changé. fresh : on vient d'y écrire, une lecture commencée avant ne suffit pas.
export function loadOwn(fresh = false) {
  if (reading && fresh) return reading.then(() => loadOwn());
  reading ||= (async () => {
    const workspace = S.info?.workspace;
    const { elements, problems } = await api.ownElements();
    const said = (list, wrong) => JSON.stringify([list.map((e) => [e.name, e.digest]), wrong]);
    const same = own.workspace === workspace && said(own.list, own.problems) === said(elements, problems);
    Object.assign(own, { list: elements, problems, workspace });
    if (!same) emit('own');
  })().catch(reportError).finally(() => {
    reading = null;
  });
  return reading;
}

// Lue une fois par workspace, puis relue au retour dans la fenêtre : on range aussi un élément à la main dans leur dossier. La
// palette suit, et le thème de ses dessins avec elle.
export function initOwn() {
  on('state', () => own.workspace !== null && own.workspace !== S.info?.workspace && loadOwn());
  window.addEventListener('focus', () => own.workspace !== null && loadOwn());
  on('own', renderToolbox);
  on('theme', renderToolbox);
}

const named = (name) => own.list.find((e) => e.name === name);
const sameName = (a, b) => a.toLowerCase() === b.toLowerCase();
const hasImages = (e) => Object.keys(e.images || {}).length > 0;

// Un élément entier, images comprises.
export async function wholeOwn(name) {
  const known = named(name);
  if (!known || hasImages(known)) return (await api.ownElement(name)).element;
  const whole = { ...known };
  delete whole.digest;   // de la liste, pas de l'élément
  return whole;
}

// Garde un élément, neuf ou à la place de celui qui s'appelait was. digest : l'empreinte de ce qu'on remplace ; '' : quel qu'il soit.
// Rend { element, digest }, tel qu'il est gardé.
export async function saveOwn(element, was = '', digest = '') {
  const kept = await api.saveOwnElement({ format: 'filaire-element', ...element }, was, digest);
  await loadOwn(true);
  return kept;
}

// Ce qui désigne un élément neuf, et le suit quand on le renomme (ownmodel.js, sourceOf).
export const newKey = () => 'k' + [...crypto.getRandomValues(new Uint8Array(9))].map((b) => (b % 36).toString(36)).join('');

// --- Ses images -----------------------------------------------------------------------------------------------------------

const TYPES = { svg: 'svg+xml', jpg: 'jpeg', ico: 'x-icon' };
const extOf = (name) => name.slice(name.lastIndexOf('.') + 1).toLowerCase();
// L'adresse d'une image, d'après son contenu.
export const pictureOf = (name, data) => (data ? `data:image/${TYPES[extOf(name)] || extOf(name)};base64,${data}` : '');

// Un fichier (Blob), en base64.
export const base64Of = (blob) => new Promise((done, fail) => {
  const reader = new FileReader();
  reader.onload = () => done(reader.result.slice(reader.result.indexOf(',') + 1));
  reader.onerror = () => fail(reader.error);
  reader.readAsDataURL(blob);
});

// Range les images d'un élément dans le dossier d'une vue. Rend { image: le nom qu'elle y a pris }, pour celles qui ont dû en
// changer : le dossier avait déjà une autre image de ce nom.
export async function bringImages(project, element) {
  const renamed = {};
  for (const [name, data] of Object.entries(element.images || {})) {
    const { name: there } = await api.addViewFile(project, name, Uint8Array.from(atob(data), (c) => c.charCodeAt(0)));
    if (there !== name) renamed[name] = there;
  }
  return renamed;
}

// --- Son dessin, en petit --------------------------------------------------------------------------------------------------

const noFields = () => [];
const TILE = { w: 88, h: 54 };       // ce que son dessin occupe au plus dans sa tuile
const LINE = { w: 30, h: 20 };       // dans une ligne de la palette, quand on y cherche
const thumbs = new Map();            // « nom, thème, taille » -> { digest, node } : un dessin sert tant que l'élément ne change pas

// Ce que montre une pièce : de quoi voir ce qu'elle est. Un voyant allumé, une échelle remplie un peu plus qu'à moitié ; une autre,
// sa valeur de départ.
function sampleOf(it) {
  const { base, rank } = splitType(it.type || '');
  if (it.type === 'bool') return true;
  if (!rank && (isIntBase(base) || isFloatBase(base)) && (hasScale(it.style) || it.style === 'slider')) {
    const [lo, hi] = [Number(it.props.min ?? 0), Number(it.props.max ?? 100)];
    return Math.round(lo + 0.6 * (hi - lo));
  }
  return initialOf(it.v, it.type, noFields);
}

function drawn(element, room) {
  const sheet = h('div', { class: 'face-sheet vd-sheet', id: 'filaire-feuille' });
  const { host, top, own: style } = pageTree(sheet, 'vd-still');
  if (isDark()) top.dataset.theme = 'dark';
  style.replaceSync('body.filaire-vue { background: transparent; }');
  const values = valuesShown(element.values);
  drawView(sheet, viewItems(element.items, values, noFields), {
    fields: noFields, variables: values, editing: true, value: sampleOf, image: () => '', html: (node) => node.append('HTML'), browse: async () => null,
  });
  const scale = Math.min(1, room.w / element.w, room.h / element.h);
  const inner = h('span', { style: { width: element.w + 'px', height: element.h + 'px', transform: `scale(${scale})` } }, host);
  const pictures = [...sheet.querySelectorAll('img[data-file]')];
  if (pictures.length) {
    wholeOwn(element.name).then(({ images = {} }) => {
      for (const img of pictures) if (images[img.dataset.file]) img.src = pictureOf(img.dataset.file, images[img.dataset.file]);
    }).catch(() => {});   // il n'est plus au workspace : la liste va le dire
  }
  return h('span', { class: 'own-thumb', inert: true, 'aria-hidden': 'true', style: { width: element.w * scale + 'px', height: element.h * scale + 'px' } }, inner);
}

// Le dessin d'un élément de la liste, à la mesure de room.
export function thumbOf(element, room = TILE) {
  const key = JSON.stringify([element.name, isDark(), room]);
  const had = thumbs.get(key);
  if (had?.digest === element.digest) return had.node;
  const node = drawn(element, room);
  thumbs.set(key, { digest: element.digest, node });
  return node;
}

// --- Les boîtes de dialogue -------------------------------------------------------------------------------------------------

// Pourquoi ce nom ne convient pas, ou rien. was : celui que l'élément a déjà.
export function problemOf(name, was = '') {
  const taken = own.list.find((e) => sameName(e.name, name) && !(was && sameName(e.name, was)));
  return nameError(name) || (taken ? `Vous avez déjà un élément « ${taken.name} ».` : '');
}
// Un nom libre, d'après celui-ci, et qu'un fichier peut porter.
export function freeOwn(name) {
  const bare = String(name).replace(/[\\/:*?"<>|]|\p{Cc}/gu, ' ').replace(/\s+/g, ' ').trim().slice(0, 60).replace(/[. ]+$/, '');
  const stem = bare && !nameError(bare) ? bare : 'Élément';
  for (let k = 1; ; k++) {
    const said = k === 1 ? stem : `${stem} ${k}`;
    if (!problemOf(said)) return said;
  }
}

const ROLES = { control: 'Commande', indicator: 'Indicateur' };
const typeSaid = (value) => (value.type ? `Une valeur de type ${typeLabel(value.type)}.` : 'D\'un type du projet où l\'élément a été gardé.');

// Demande le nom d'un élément, sa description et les noms de ses valeurs. notes : ce qu'il y a de plus à dire. Rend
// { name, what, values }, ou rien si l'on renonce.
export function askOwn({ title, okLabel = 'Garder', element, was = '', notes = [] }) {
  const state = { name: element.name, what: element.what || '', values: clone(element.values) };
  const message = h('div', { class: 'field-error', role: 'alert' });
  const typed = (key, now) => (document.querySelector(`.dialog [data-key="${key}"]`)?.value ?? now).trim();
  return askForm({
    title, okLabel,
    build: () => [
      field('Nom', textInput('own-name', state.name, (v) => { state.name = v.trim(); })),
      field('Description', textInput('own-what', state.what, (v) => { state.what = v.trim(); }), 'Une ligne, montrée au survol de sa tuile.'),
      state.values.length ? h('div', { class: 'insp-sub' }, 'Ses valeurs') : null,
      ...state.values.map((value, k) => field(`${ROLES[value.role]}${value.type ? ', ' + typeAbbr(value.type) : ''}`,
        textInput('own-value-' + k, value.name, (v) => { value.name = v.trim() || value.name; }), typeSaid(value))),
      ...notes, message,
    ],
    submit: () => {
      Object.assign(state, { name: typed('own-name', state.name), what: typed('own-what', state.what) });
      state.values.forEach((value, k) => { value.name = typed('own-value-' + k, value.name) || value.name; });
      message.textContent = problemOf(state.name, was);
      return message.textContent ? undefined : state;
    },
  });
}

// --- Ce qui se fait d'eux ----------------------------------------------------------------------------------------------------

const act = (fn) => () => fn().catch(reportError);

async function rename(name) {
  const known = named(name);
  if (!known) return;
  const said = await askOwn({ title: `Nom de « ${name} »`, okLabel: 'Enregistrer', element: known, was: name });
  if (said) await saveOwn({ ...await wholeOwn(name), ...said }, name);
}

async function duplicate(name) {
  const copy = freeOwn(name + ' (copie)');
  await saveOwn({ ...await wholeOwn(name), name: copy, key: newKey() });
  toast(`« ${copy} » est dans « Mes éléments ».`);
}

async function exported(name) {
  const text = JSON.stringify({ format: 'filaire-element', ...await wholeOwn(name) }, null, 2) + '\n';
  const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
  h('a', { href: url, download: name + '.json' }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function remove(name) {
  const yes = await askConfirm({
    title: `Supprimer « ${name} » ?`, okLabel: 'Supprimer', danger: true,
    message: 'Il quitte la palette, dans tous vos projets. Ceux que vous avez posés restent où ils sont. Son fichier va dans la corbeille du workspace.',
  });
  if (!yes) return;
  await api.deleteOwnElement(name);
  await loadOwn(true);
}

// Un élément écrit dans un fichier : choisi sur le disque, il entre dans la liste, sous un nom libre.
const BIGGEST = 16 * 1024 * 1024;   // ce que pèsent au plus un élément et ses images, celles-ci en base64 (kViewBytes, src/view.h)
function imported() {
  const input = h('input', { type: 'file', accept: '.json,application/json', hidden: true, 'data-key': 'own-file' });
  input.addEventListener('cancel', () => input.remove());
  input.addEventListener('change', act(async () => {
    const file = input.files[0];
    input.remove();
    if (!file) return;
    if (file.size > BIGGEST) throw new Refusal(`« ${file.name} » est trop gros pour un élément.`);
    let element = null;
    try {
      element = JSON.parse(await file.text());
    } catch { /* ce n'est pas du JSON */ }
    if (element?.format !== 'filaire-element') throw new Refusal(`« ${file.name} » n'est pas un élément de Filaire.`);
    const { element: kept } = await saveOwn({ ...element, name: freeOwn(element.name || file.name.replace(/\.json$/i, '')) });
    toast(`« ${kept.name} » est dans « Mes éléments ».`);
  }));
  document.body.append(input);
  input.click();
}

// La famille « Mes éléments » de la palette (elementpalette.js). create() ouvre la page d'un élément neuf, edit(nom) celle d'un
// autre ; more(élément) : ce que la page où l'on pose ajoute au menu d'une tuile.
export function ownFamily({ create, edit, more = () => [] }) {
  if (own.workspace === null) loadOwn();
  const menu = (e) => [
    { label: 'Modifier', action: () => edit(e.name) },
    { label: 'Nom et description…', action: act(() => rename(e.name)) },
    { label: 'Dupliquer', action: act(() => duplicate(e.name)) },
    ...more(e),
    { label: 'Exporter…', action: act(() => exported(e.name)) },
    '-',
    { label: 'Supprimer…', danger: true, action: act(() => remove(e.name)) },
  ];
  return {
    key: 'own', title: 'Mes éléments', topic: 'mes-elements',
    why: 'Ceux que vous composez : un groupe d\'éléments, gardé avec leurs réglages et leur place, à reposer d\'un geste dans tous vos projets. Choisissez-en sur une IHM, puis « Garder comme élément… », au clic droit ; '
      + 'ou partez d\'une page vide, avec « Nouvel élément ».',
    rows: own.list.map((e) => ({
      spec: { own: e.name }, name: e.name, stamp: e.digest, title: `${e.name}${e.what ? ` : ${e.what}` : ''}. Cliquez pour le poser, ou glissez-le ; le clic droit le modifie`,
      sym: () => h('span', { class: 'pal-sym own-sym' }, thumbOf(e, LINE)), art: () => thumbOf(e), menu: (x, y) => showMenu(x, y, menu(e)),
    })),
    add: { name: 'Nouvel élément', title: 'Ouvre une page vide, où le composer', act: create },
    note: own.problems.length ? () => remark('own-problems', `${own.problems.length} fichier${own.problems.length > 1 ? 's' : ''} illisible${own.problems.length > 1 ? 's' : ''}`, own.problems.join('\n'), { warn: true }) : null,
    stamp: [own.problems, isDark()],
    tools: () => [
      barButton('own-import', 'Importer un élément', { icon: 'import', title: 'écrit dans un fichier par « Exporter »', onclick: imported }),
      barButton('own-folder', 'Ouvrir leur dossier', { icon: 'folder', title: 'dans votre workspace : un fichier par élément', onclick: act(() => reveal('own')) }),
    ],
  };
}
