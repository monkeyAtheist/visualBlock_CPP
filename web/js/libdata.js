// libdata.js — les fiches de l'explorateur de bibliothèques : les lire (web/bib/*.json), y chercher, les nommer à la complétion.
//
// Elles viennent de CPM, l'application de l'utilisateur (tools/bibliotheques.py) : le C, le C++, Qt. Un fichier en C n'a que
// celles du C ; un fichier en C++ les a toutes. Leurs textes sont en anglais, leur rangement en français.

import { paramsOf, isCall } from './libcall.js';

const banks = new Map();    // « c » → la promesse de ses fiches

// Une banque lue, prête à servir : { libraries, entries } ; une fiche y a son chemin (path : les noms de ses groupes) et ses
// listes de valeurs à leur place.
export function prepare({ choices, libraries }) {
  const entries = [];
  const walk = (group, trail) => {
    const path = [...trail, group.name];
    for (const e of group.entries || []) {
      e.path = path;
      for (const p of e.params || []) if (p[4] && typeof p[4].options === 'number') p[4].options = choices[p[4].options];
      entries.push(e);
    }
    for (const g of group.groups || []) walk(g, path);
    group.count = (group.entries || []).length + (group.groups || []).reduce((n, g) => n + g.count, 0);
  };
  for (const l of libraries) walk(l, []);
  return { libraries, entries };
}

function bank(id) {
  if (!banks.has(id)) {
    banks.set(id, fetch(`/bib/${id}.json`).then((r) => {
      if (!r.ok) throw new Error('Les fiches des bibliothèques sont illisibles.');
      return r.json();
    }).then(prepare).catch((err) => {
      banks.delete(id);
      throw err;
    }));
  }
  return banks.get(id);
}

// Les bibliothèques d'un fichier, dans l'ordre où on les montre : { libraries, entries }.
export async function librariesFor({ c }) {
  const all = await Promise.all((c ? ['c'] : ['cpp', 'qt', 'c']).map(bank));
  return { libraries: all.flatMap((b) => b.libraries), entries: all.flatMap((b) => b.entries) };
}

const fold = (text) => String(text).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

// Le nom seul, sans ses espaces de noms, sa classe, ni ses paramètres de modèle : « std::vector<T>.push_back » → « push_back ».
export const lastName = (name) => /([A-Za-z_]\w*)(?:<[^<>]*>|\(\)|\[\])*$/.exec(name)?.[1] || name;

// Les fiches que désignent les mots tapés, les mieux nommées d'abord. Un mot se cherche dans le nom, dans la phrase qui dit ce
// que c'est, et dans les groupes où la fiche est rangée : « trier » trouve ce qui est sous « Trier ».
export function searchEntries(entries, query) {
  const words = fold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const whole = words.join(' ');
  const found = [];
  for (const e of entries) {
    e.low ||= { name: fold(e.name), last: fold(lastName(e.name)), all: fold([e.name, e.what || '', e.header || '', ...e.path].join('\n')) };
    if (!words.every((w) => e.low.all.includes(w))) continue;
    const { name, last } = e.low;
    const score = name === whole || last === whole ? 0 : last.startsWith(whole) || name.startsWith(whole) ? 1 : name.includes(whole) ? 2 : words.every((w) => name.includes(w)) ? 3 : 4;
    found.push([score, e.name.length, e]);
  }
  return found.sort((a, b) => a[0] - b[0] || (a[0] < 4 ? a[1] - b[1] : 0)).map((x) => x[2]);
}

// La fiche d'un nom lu dans un texte : « sort » après « std:: », « fopen »… ; qualifier : ce qui précède « :: », member : après
// « . » ou « -> ». null : aucune.
const isMethod = (e) => e.kind === 'method' || /[.>]\w+(\(\))?$/.test(e.name);
export const entriesNamed = (entries, word) => entries.filter((e) => lastName(e.name) === word);
export function entryNamed(entries, word, { qualifier = '', member = false } = {}) {
  const list = entriesNamed(entries, word).filter((e) => isMethod(e) === member);
  const score = (e) => {
    if (qualifier) return new RegExp(`(^|::)${qualifier}(<[^<>]*>)?::${word}\\b`).test(e.name) ? 0 : 4;
    return e.name === word ? 0 : e.name.startsWith('std::') ? 1 : 2;
  };
  return list.map((e) => [score(e), e]).sort(([x, a], [y, b]) => x - y || a.name.length - b.name.length)[0]?.[1] || null;      // std::find avant std::ranges::find
}

// Ce que la complétion propose des bibliothèques : Map(nom → { params, label, what, insert, entry }). Les noms de la
// bibliothèque standard, et ceux des en-têtes que le fichier inclut.
export function libraryNames(entries, { c, included, standard }) {
  const out = new Map();
  const has = new Set(included);
  const usual = new Set(standard);
  for (const e of entries) {
    if (!e.header || !['function', 'macro', 'class', 'struct', 'type', 'constant', 'enum', 'variable'].includes(e.kind)) continue;
    const names = e.header.split(', ');
    if (!names.some((n) => has.has(n) || usual.has(n))) continue;
    const m = /^((?:[A-Za-z_]\w*::)*)([A-Za-z_]\w*)(?:<[^<>]*>)?$/.exec(e.name);
    if (!m || (c && m[1]) || out.has(m[2])) continue;
    const params = isCall(e) && /\(/.test(e.insert || '') ? paramsOf(e).map((p) => (p.type && p.type !== '...' ? `${p.type} ${p.name}` : p.type || p.name)) : null;
    out.set(m[2], { params, label: params ? `${m[1]}${m[2]}(${params.join(', ')})` : e.name, what: e.what || '', insert: m[1] + m[2], entry: e });
  }
  return out;
}
