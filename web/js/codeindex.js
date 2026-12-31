// codeindex.js — ce que définissent les fichiers d'un projet : pour « Aller à la définition », la complétion, la liste des
// fonctions, la recherche dans tout le projet. Le texte d'un onglet ouvert passe avant celui du disque.

import { S, projectFiles } from './store.js';
import { api } from './api.js';
import { symbols, includes, enclosing, choose, commentAbove } from './outline.js';
import { localAt } from './locals.js';
import { headersFor } from './headers.js';
import { extensionOf, folderOf, isHeaderName, lastPart } from './skeletons.js';

const onDisk = new Map();   // projet → Map(fichier → { text, digest, symbols })
const partial = new Set();  // les projets trop gros pour être lus en entier
const leftOut = new Map();  // projet → ce qu'il laisse hors du programme, tel qu'on l'a su
let stamp = 0;              // avance chaque fois que ce qu'on sait change
export const knownStamp = () => stamp;

// Un fichier parle-t-il C ? Un .c, oui ; un .h aussi dans un projet qui n'a que du C.
export function speaksC(page) {
  const extension = extensionOf(page.file);
  if (extension !== 'h') return extension === 'c';
  const all = projectFiles(page.project).map((f) => extensionOf(f.name));
  return all.includes('c') && !all.some((x) => ['cpp', 'cc', 'cxx'].includes(x));
}

// Relit les textes d'un projet. Rend Map(fichier → texte).
export async function readTexts(project) {
  const { files, complete } = await api.codeTexts(project);
  const had = onDisk.get(project);
  let same = had?.size === files.length;
  onDisk.set(project, new Map(files.map((f) => {
    const old = had?.get(f.name);
    if (old?.text === f.text) return [f.name, old];
    same = false;
    return [f.name, { text: f.text, digest: f.digest }];
  })));
  const left = projectFiles(project).filter((f) => f.excluded).map((f) => f.name).join('\n');
  if (!same || left !== (leftOut.get(project) || '')) stamp++;
  leftOut.set(project, left);
  if (complete) partial.delete(project);
  else partial.add(project);
  return textsOf(project);
}
export const isPartial = (project) => partial.has(project);
export const digestOf = (project, file) => onDisk.get(project)?.get(file)?.digest || '';

const openPages = (project) => S.tabs.filter((t) => t.kind === 'file' && t.project === project && t.loaded);

// Ce que l'on sait des textes d'un projet, sans rien relire : Map(fichier → texte).
export function textsOf(project) {
  const out = new Map([...(onDisk.get(project) || [])].map(([name, f]) => [name, f.text]));
  for (const page of openPages(project)) out.set(page.file, page.text);
  return out;
}

export const isSource = (name) => /\.(c|cc|cpp|cxx|h|hh|hpp|hxx|inl|ipp|tpp|inc)$/i.test(name);

// Ce que définit le texte d'un onglet, relu quand il a changé.
export function pageSymbols(page) {
  if (!isSource(page.file)) return [];
  if (page.index?.text !== page.text) {
    page.index = { text: page.text, symbols: symbols(page.text) };
    stamp++;
  }
  return page.index.symbols;
}

function symbolsIn(project, name) {
  const page = openPages(project).find((p) => p.file === name);
  if (page) return pageSymbols(page);
  const f = onDisk.get(project)?.get(name);
  if (!f || !isSource(name)) return [];
  return (f.symbols ||= symbols(f.text));
}

// Ce que les fichiers d'un projet définissent sous un nom : [{ file, symbol }].
function symbolsNamed(project, word) {
  const out = [];
  for (const [name, text] of textsOf(project)) {
    if (!text.includes(word)) continue;
    for (const symbol of symbolsIn(project, name)) if (symbol.name === word || symbol.name === '~' + word) out.push({ file: name, symbol });
  }
  return out;
}

// Où un projet définit un nom, d'après ce qu'on a lu de ses fichiers : [{ file, symbol }] ; une simple déclaration n'en est pas.
export const definedIn = (project, word) => symbolsNamed(project, word).filter(({ symbol }) => !symbol.decl && !symbol.member);

// Lit d'avance ce que définissent les en-têtes d'un projet, par petits bouts pour que la page reste vive ; puis appelle done.
export function learnHeaders(project, done) {
  const names = [...(onDisk.get(project)?.keys() || [])].filter((n) => isHeaderName(n) && !onDisk.get(project).get(n).symbols);
  const some = () => {
    const until = performance.now() + 12;
    while (names.length && performance.now() < until) {
      const f = onDisk.get(project)?.get(names.pop());
      if (f && !f.symbols) {
        f.symbols = symbols(f.text);
        stamp++;
      }
    }
    if (names.length) setTimeout(some, 0);
    else done();
  };
  some();
}

// Le fichier que nomme un #include de from : à côté de lui, dans code/ ou l'un de ses dossiers ; null s'il n'est pas du projet.
export function included(project, from, name) {
  const files = projectFiles(project).map((f) => f.name);
  const parts = [];
  for (const part of `${folderOf(from)}/${name}`.split('/')) {
    if (part === '..') parts.pop();
    else if (part && part !== '.') parts.push(part);
  }
  const plain = name.split('/').filter((p) => p && p !== '.' && p !== '..').join('/');
  const out = outside(project, from);
  return [parts.join('/'), plain].find((n) => files.includes(n))
    || files.filter((n) => n.endsWith('/' + plain)).sort((a, b) => out.has(a) - out.has(b) || a.length - b.length)[0] || null;
}

// Les fichiers qu'un projet textuel laisse hors du programme : un #include n'en trouve les en-têtes que depuis leur dossier.
const outside = (project, from) => new Set(projectFiles(project).filter((f) => f.excluded && folderOf(f.name) !== folderOf(from)).map((f) => f.name));

// Ce qu'un #include du fichier peut nommer, pour la complétion : { system, project }, des listes de [nom, ce qu'il apporte].
export function headersOf(page, standard) {
  const out = outside(page.project, page.file);
  const project = projectFiles(page.project).map((f) => f.name).filter((n) => isHeaderName(n) && n !== page.file && !out.has(n))
    .map((n) => [includeName(page, n), 'un fichier du projet']);
  return { system: headersFor({ c: speaksC(page), standard }), project };
}

// Les en-têtes qu'un fichier a déjà par ceux du projet qu'il inclut, de proche en proche : { names, files } ; names, tels
// qu'ils sont écrits ; files, ceux du projet.
export function reachedHeaders(page) {
  const { project, file } = page;
  const texts = textsOf(project);
  const names = new Set();
  const files = new Set();
  const read = (name, text) => {
    for (const i of includes(text)) {
      if (name !== file) names.add(i.name);
      const own = included(project, name, i.name);
      if (!own || own === file || files.has(own)) continue;
      files.add(own);
      if (texts.has(own)) read(own, texts.get(own));
    }
  };
  read(file, page.text);
  return { names: [...names], files };
}

// Le nom sous lequel un fichier inclut un en-tête du projet : court, s'ils sont dans le même dossier.
export const includeName = (page, header) => (folderOf(header) === folderOf(page.file) ? lastPart(header) : header);

// Les fonctions et les macros des en-têtes d'un projet, de ceux qu'on a déjà lus et que le programme prend : [{ file, list:
// [{ symbol, what }] }] ; what : le commentaire écrit au-dessus d'elle.
export function headerFunctions(project) {
  const out = [];
  const left = new Set(projectFiles(project).filter((f) => f.excluded).map((f) => f.name));
  for (const [file, text] of textsOf(project)) {
    if (!isHeaderName(file) || left.has(file) || !(onDisk.get(project)?.get(file)?.symbols || openPages(project).some((p) => p.file === file && p.index))) continue;
    const list = symbolsIn(project, file).filter((s) => (s.kind === 'function' || (s.kind === 'macro' && s.params)) && !s.member && s.short === s.name);
    if (list.length) out.push({ file, list: list.map((symbol) => ({ symbol, what: commentAbove(text, symbol.at) })) });
  }
  return out.sort((a, b) => a.file.localeCompare(b.file));
}

// Le nom écrit à une place : { word, from, qualifier (ce qui précède « :: »), member (après « . » ou « -> ») } ; word vide, aucun.
export function nameAt(text, at) {
  let from = at;
  let to = at;
  while (from > 0 && /\w/.test(text[from - 1])) from--;
  while (to < text.length && /\w/.test(text[to])) to++;
  const lead = text.slice(Math.max(0, from - 200), from);
  return {
    word: /^\d/.test(text.slice(from, to)) ? '' : text.slice(from, to), from,
    qualifier: /([A-Za-z_]\w*)\s*(?:<[^<>;{}]*>)?\s*::\s*~?$/.exec(lead)?.[1] || '', member: /(\.|->)\s*$/.test(lead),
  };
}

// Où mène « Aller à la définition » depuis une place d'un onglet. Rend { word, include, list: [{ file, line, column, length,
// text, decl }] } ; include : le nom d'un en-tête du système ; qualifier, ce qui précède « :: », et member, après « . » ou « -> ».
export async function definitions(page, at) {
  const { project, file, text } = page;
  const inc = includes(text).find((i) => at >= text.lastIndexOf('\n', i.at) && at <= i.end + 1);
  if (inc) {
    const target = included(project, file, inc.name);
    return { word: inc.name, include: target ? '' : inc.name, list: target ? [{ file: target, line: 1, column: 0, length: 0, text: target }] : [] };
  }
  const { word, from, qualifier, member } = nameAt(text, at);
  if (!word) return { word: '', list: [] };
  const place = (name, body, start, s) => {
    const line = start === 0 ? 0 : body.lastIndexOf('\n', start - 1) + 1;
    return { file: name, line: s.line, column: start - line + 1, length: word.length, text: s.kind === 'function' ? s.text : s.full, decl: s.decl, kind: s.kind };
  };
  if (!qualifier && !member) {
    const local = localAt(text, pageSymbols(page), word, from);
    if (local) return { word, list: [place(file, text, local.at, { ...local, kind: 'local', full: word, decl: false })] };
  }
  await readTexts(project);
  const texts = textsOf(project);
  const list = choose(symbolsNamed(project, word), { file, at: from, qualifier, member, scope: enclosing(pageSymbols(page), at)?.full || '' });
  return { word, qualifier, member, list: list.map((x) => place(x.file, texts.get(x.file), x.symbol.at, x.symbol)) };
}

const params = (s) => (s.params ? s.params.map((p) => p.replace(/\s*=.*$/, '')) : null);

// Ce que la complétion propose de plus dans un fichier : ce qu'il définit, ce que définissent les en-têtes du projet (ceux que
// l'on a déjà lus), puis les mots qu'il emploie. Map(nom → { params, label, what, header }).
export function namesFor(page) {
  pageSymbols(page);
  if (page.names?.stamp === stamp) return page.names.map;
  const out = outside(page.project, page.file);
  const map = new Map();
  const add = (s, where, header = '') => {
    if (s.kind === 'namespace' || map.has(s.name) || !/^[A-Za-z_]\w*$/.test(s.name)) return;
    map.set(s.name, { params: s.kind === 'function' || s.kind === 'macro' ? params(s) : null, label: s.text.length < 90 ? s.text : s.full, what: where, header });
  };
  for (const s of pageSymbols(page)) add(s, `ligne ${s.line}`);
  for (const [name, f] of onDisk.get(page.project) || []) {
    if (name === page.file || !isHeaderName(name) || out.has(name)) continue;
    if (f.symbols || openPages(page.project).some((p) => p.file === name)) for (const s of symbolsIn(page.project, name)) add(s, name, name);
  }
  if (isSource(page.file)) for (const m of page.text.matchAll(/[A-Za-z_]\w{2,}/g)) if (!map.has(m[0])) map.set(m[0], { params: null, label: m[0], what: '' });
  page.names = { stamp, map };
  return map;
}
