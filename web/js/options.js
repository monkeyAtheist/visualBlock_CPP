// options.js — la page « Options du projet » : ce qu'il produit, comment il se compile, ce qu'« Exécuter » lance.
//
// Une rubrique par sujet, à gauche (rubrics.js) ; à droite, ses réglages. La table RUBRICS les dit tous : leur nom, les mots
// qui les font trouver, leur explication (derrière un « ? ») et de quoi les changer. Un réglage s'enregistre dans project.json
// dès qu'on le quitte (changeOptions, store.js). Une valeur que l'outil refuse reste dans son champ, la raison dessous. Ce qui
// manque à un réglage — un dossier qui n'existe pas —, ce que le projet produit et ce qu'il lancerait viennent du rapport de
// l'outil (GET /api/project/options), relu à chaque changement.

import { h, tied } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, activePage, activeProject, projectInfo, isTextProject, optionOf, changeOptions, runArgs, setRunArgs, saveRunArgs, showRubric, openOptions, setOutput, setStandard,
  projectIhm, setProjectIhm, openView, setActiveProject, build, cleanProject, targetOf, reveal, reportError,
} from './store.js';
import { api } from './api.js';
import { rubrics, finder } from './rubrics.js';
import { rebuild, textInput, select } from './fields.js';
import { section } from './sections.js';
import { ask } from './ask.js';
import { icon } from './icons.js';
import { helpButton } from './help.js';
import { toast } from './dialogs.js';
import { browse, browseStart } from './workspace.js';
import { relativeTo } from './filebrowser.js';
import { diskSep, projectFolder } from './pathpick.js';

const reports = new Map();    // projet -> où il en est (le rapport de l'outil)
const commands = new Map();   // projet -> ses lignes de commande, et le mode qu'elles montrent
const refused = new Map();    // « projet\nréglage » -> { text, why } : une valeur que l'outil n'a pas voulue
const drafts = new Map();     // « projet\nliste » -> la ligne qu'on est en train d'y ajouter
let pending = 0;
let saving = 0;               // les écritures en cours
let asked = 0;                // la dernière demande de rapport : une réponse plus vieille ne vaut plus
let shown = null;             // la page et la rubrique du dernier dessin : le défilement ne se garde que pour elles
let focusOn = '';             // le champ à prendre au prochain dessin

export function initOptionsPage() {
  on('active', () => document.getElementById('page').classList.toggle('options', activePage()?.kind === 'options'));
  for (const evt of ['active', 'state', 'job', 'cleaned']) {
    on(evt, () => {
      schedule();
      if (activePage()?.kind === 'options' && !(evt === 'job' && S.job.running)) refresh(activePage());
    });
  }
}

function schedule() {
  if (pending) return;
  pending = setTimeout(function draw() {
    const root = document.getElementById('page');
    if (heldIn(root, draw)) return;
    pending = 0;
    const page = activePage();
    if (page?.kind !== 'options' || !projectInfo(page.project)) return;
    const at = `${page.project}\n${page.rubric}\n${page.query}`;
    const top = shown === at ? root.querySelector('.po-body')?.scrollTop || 0 : 0;
    shown = at;
    rebuild(root, (el) => render(el, page));
    root.querySelector('.po-body').scrollTop = top;
    if (focusOn) {
      const el = root.querySelector(`[data-key="${focusOn}"]`);
      focusOn = '';
      el?.focus();
    }
    if (page.goto) reach(root, page);
  }, 0);
}

// Met en vue le réglage demandé d'ailleurs — la vue d'ensemble, la console, une recherche —, et l'éclaire un instant.
function reach(root, page) {
  const row = root.querySelector(`[data-option="${page.goto}"]`);
  page.goto = '';
  if (!row) return;
  row.closest('.sec-body')?.hidden && row.closest('.sec').querySelector('.sec-title').click();
  row.scrollIntoView({ block: 'nearest' });
  row.classList.add('flash');
  setTimeout(() => row.classList.remove('flash'), 1600);
  row.querySelector('input, select, button:not(.ask)')?.focus();
}

// --- Le rapport ----------------------------------------------------------------------------------

async function refresh(page) {
  const { project } = page;
  const seq = ++asked;
  const mode = current(page).id === 'commandes' ? modeOf(page) : null;
  try {
    const report = await api.projectReport(project, mode);
    if (seq !== asked) return;
    reports.set(project, report);
    if (mode !== null) commands.set(project, { debug: mode, ...report.commands });
  } catch (err) {
    if (seq === asked) reports.set(project, { notes: [], run: { error: err.message } });
  }
  schedule();
}

// Le mode dont on montre les lignes de commande : celui où l'on compile, à moins d'avoir choisi l'autre.
const modeOf = (page) => page.debug ?? !!S.info.settings.debug;

// --- Changer -------------------------------------------------------------------------------------

// Suit une écriture. at : le réglage touché, sous lequel se dira un refus ; text : ce qu'on y a tapé, qu'un refus y laisse.
function track(c, at, promise, text = null) {
  saving++;
  schedule();
  const place = `${c.project}\n${at}`;
  return promise.then(() => refused.delete(place), (err) => {
    if (err.status === 400) refused.set(place, { text, why: err.message });
    else reportError(err);
  }).finally(() => {
    saving--;
    schedule();
  });
}

// Change une ou plusieurs options (voir changeOptions).
const write = (c, at, change, text = null) => track(c, at, changeOptions(c.project, change), text);

const keep = (promise) => Promise.resolve(promise).catch(reportError);

// --- Les champs ----------------------------------------------------------------------------------
// c : { page, project, info, text (un projet textuel), get(clé), report }.

const refusal = (c, at) => refused.get(`${c.project}\n${at}`);

// Ce qu'on dit sous un champ : le refus de sa valeur, puis ce qui lui manque d'après le rapport.
function said(c, at, key, index = -1) {
  const no = refusal(c, at);
  return [
    no ? h('p', { class: 'field-error po-said' }, no.why, no.text !== null ? h('button', {
      type: 'button', class: 'link', onclick: () => {
        refused.delete(`${c.project}\n${at}`);
        schedule();
      },
    }, 'Reprendre la valeur enregistrée') : null) : null,
    (c.report?.notes || []).filter((n) => n.key === key && (n.index ?? -1) === index).map((n) => h('p', { class: 'po-said po-note' }, icon('warning', 13), h('span', {}, tied(n.text),
      n.bits ? [' ', h('button', { type: 'button', class: 'link', 'data-key': 'po-to-bits', onclick: () => write(c, 'build.bits', { 'build.bits': n.bits === usualBits() ? null : n.bits }) },
        `Mettre le projet en ${n.bits} bits`)] : null))),
  ];
}

function text(c, key, { placeholder = '', mono = false, value = c.get(key) ?? '', commit = (v) => write(c, key, { [key]: v.trim() || null }, v) } = {}) {
  const no = refusal(c, key);
  return dressed(textInput('po-' + key, no?.text ?? value, commit), { placeholder, mono, bad: !!no });
}

function bareInput(key, value) {
  const el = h('input', { type: 'text', class: 'field', 'data-key': key, spellcheck: 'false', autocomplete: 'off' });
  el.value = value;
  return el;
}

function dressed(input, { placeholder = '', mono = false, label = '', bad = false }) {
  input.placeholder = placeholder;
  if (label) input.setAttribute('aria-label', label);
  if (mono) input.classList.add('mono');
  if (bad) input.classList.add('invalid');
  return input;
}

const choice = (c, key, options, fallback = '', label = '') => {
  const el = select('po-' + key, String(c.get(key) ?? fallback), options, (v) => write(c, key, { [key]: v === '' ? null : v }));
  if (label) el.setAttribute('aria-label', label);
  return el;
};

const check = (c, key, label) => h('label', { class: 'po-check' },
  h('input', { type: 'checkbox', 'data-key': 'po-' + key, checked: c.get(key) ? true : null, onchange: (e) => write(c, key, { [key]: e.target.checked || null }) }), label);

// Le petit dossier, au bout d'un champ de chemin. Un chemin pris dans le projet s'écrit depuis son dossier : le projet se
// déplace, et se donne, sans que ses options changent.
function browser(c, key, { title, mode = 'open', filters = [] }, value, done) {
  return h('button', {
    type: 'button', class: 'mini ic', 'data-key': key, title, 'aria-label': title,
    onclick: async () => {
      const sep = diskSep();
      const dir = projectFolder(c.project);
      try {
        const { start } = await browseStart(value(), dir, sep);
        const picked = await browse({ title, mode, filters, start, purpose: 'options', fallback: dir, places: [{ id: 'project', name: 'Projet', path: dir }] });
        if (picked) done(relativeTo(picked.path, dir, sep) ?? picked.path);
      } catch (err) {
        reportError(err);
      }
    },
  }, icon('folder', 14));
}

function path(c, key, { title, mode, filters, placeholder = '' }) {
  const input = text(c, key, { mono: true, placeholder });
  return h('div', { class: 'po-line' }, input, browser(c, `po-${key}-browse`, { title, mode, filters }, () => input.value, (p) => write(c, key, { [key]: p }, p)));
}

// --- Les listes ----------------------------------------------------------------------------------
// Une liste de project.json, ou plusieurs montrées ensemble : celle des deux modes et celle de chacun ; celles des options de
// chaque langage. lanes : [{ key, mode, lang, read(get) -> des textes, write(textes) -> ce qui change }].

const MODES = [['', 'Partout'], ['debug', 'Débogage'], ['release', 'Optimisé']];
const LANGS = [['flags', 'C et C++'], ['cxxflags', 'C++'], ['cflags', 'C']];
const inMode = (mode, name) => `build.${mode ? mode + '.' : ''}${name}`;
const lane = (key, more = {}) => ({ key, read: (get) => get(key) || [], write: (texts) => ({ [key]: texts }), ...more });
const byMode = (name) => MODES.map(([mode]) => lane(inMode(mode, name), { mode }));
const byLang = MODES.flatMap(([mode]) => LANGS.map(([lang]) => lane(inMode(mode, lang), { mode, lang })));
const byEnv = [{
  key: 'run.env',
  read: (get) => Object.entries(get('run.env') || {}).map(([name, value]) => `${name}=${value}`),
  write: (texts) => ({ 'run.env': Object.fromEntries(texts.filter((t) => t && !t.startsWith('=')).map((t) => [t.slice(0, t.indexOf('=')), t.slice(t.indexOf('=') + 1)])) }),
}];

// Chaque entrée d'une liste a un numéro à elle, qui la suit quand une autre s'en va ou change de place : le champ où l'on
// écrit reste le sien, et ce qu'on y a tapé ne finit pas dans la voisine.
const numbered = new Map();   // « projet\nliste » -> { texts, ids }
let nextId = 1;

function idsOf(project, key, texts) {
  const place = `${project}\n${key}`;
  const was = numbered.get(place) || { texts: [], ids: [] };
  const free = new Set(was.ids.keys());
  const ids = texts.map(() => 0);
  const take = (find) => texts.forEach((t, k) => {
    const j = ids[k] ? -1 : find(t, k);
    if (j < 0 || !free.delete(j)) return;
    ids[k] = was.ids[j];
  });
  take((t, k) => (free.has(k) && was.texts[k] === t ? k : -1));                    // restée à sa place
  take((t) => [...free].find((j) => was.texts[j] === t) ?? -1);                    // ailleurs
  if (texts.length === was.texts.length) take((t, k) => (free.has(k) ? k : -1));   // récrite
  numbered.set(place, { texts: [...texts], ids: ids.map((id) => id || nextId++) });
  return numbered.get(place).ids;
}

// Change une entrée, la déplace ou la retire : make reçoit les textes de sa liste, sa place, et de quoi lire une autre option.
const edit = (c, from, id, make) => (get) => {
  const texts = [...from.read(get)];
  const k = idsOf(c.project, from.key, texts).indexOf(id);
  return k < 0 ? null : make(texts, k, get);
};

// pair : une entrée est un nom et sa valeur (NOM=valeur) ; path : un chemin, que l'on peut choisir ; order : l'ordre compte.
function list(c, id, lanes, { pair = false, path: pick = null, order = true, placeholder = '', what = 'Entrée', langs = false, modes = true } = {}) {
  const rows = lanes.flatMap((from) => {
    const texts = from.read(c.get);
    return idsOf(c.project, from.key, texts).map((n, index) => row(from, texts[index], n, index, texts.length));
  });

  // Les champs d'une entrée : son texte, ou son nom et sa valeur. commit : ce qu'elle devient, quand on quitte l'un d'eux ; nul
  // pour la ligne vide, qui ne s'écrit qu'une fois quittée tout entière.
  function inputs(at, value, commit, bad) {
    const draft = !commit;
    const make = draft ? bareInput : textInput;
    if (!pair) return [dressed(make(`${at}-text`, value, commit), { placeholder: draft ? placeholder : '', mono: true, label: draft ? `${what} : en ajouter` : what, bad })];
    const eq = value.indexOf('=');
    // L'entrée telle que la montrent ses deux champs : on passe de l'un à l'autre sans attendre que le premier soit enregistré.
    const whole = () => {
      const n = name.value.trim();
      const named = val.value || pair === 'env' || (eq >= 0 && eq === value.length - 1);   // « NOM= » : une valeur, vide
      return !n || n.includes('=') || !named ? n : `${n}=${val.value}`;
    };
    const name = dressed(make(`${at}-name`, eq < 0 ? value : value.slice(0, eq), () => commit(whole())), {
      placeholder: draft ? placeholder : '', mono: true, label: draft ? `${what} : en ajouter` : `${what} : son nom`, bad });
    const val = dressed(make(`${at}-value`, eq < 0 ? '' : value.slice(eq + 1), () => commit(whole())), {
      placeholder: pair === 'env' || (eq >= 0 && !draft) ? '' : '1', mono: true, label: `${what} : sa valeur`, bad });
    name.classList.add('po-name-in');
    return [name, h('span', { class: 'po-eq' }, '='), val];
  }

  function choices(at, from, change) {
    const lang = langs ? select(`${at}-lang`, from.lang, LANGS, (v) => change({ mode: from.mode, lang: v })) : null;
    const mode = modes ? select(`${at}-mode`, from.mode, MODES, (v) => change({ mode: v, lang: from.lang })) : null;
    lang?.setAttribute('aria-label', 'Langage');
    mode?.setAttribute('aria-label', 'Mode');
    return [lang, mode];
  }
  const laneOf = ({ mode, lang }) => lanes.find((l) => l.mode === mode && l.lang === lang);

  function row(from, value, n, index, count) {
    const at = `po-${from.key}-${n}`;
    const place = `${from.key}#${n}`;
    const no = refusal(c, place);
    const put_ = (v) => write(c, place, edit(c, from, n, (texts, k) => from.write(texts.map((t, j) => (j === k ? v : t)))), v);
    const shift = (by) => () => write(c, place, edit(c, from, n, (texts, k) => {
      [texts[k], texts[k + by]] = [texts[k + by], texts[k]];
      return from.write(texts);
    }));
    const boxes = inputs(at, no?.text ?? value, put_, !!no);
    return h('div', { class: 'po-item' },
      h('div', { class: 'po-line' }, boxes,
        pick ? browser(c, `${at}-browse`, pick, () => boxes[0].value, put_) : null,
        choices(at, from, (to) => {
          const target = laneOf(to);
          write(c, place, edit(c, from, n, (texts, k, get) => {
            const [moved] = texts.splice(k, 1);
            return { ...from.write(texts), ...target.write([...target.read(get), moved]) };
          }));
        }),
        h('span', { class: 'po-tools' },
          order && count > 1 ? [
            h('button', { type: 'button', class: 'po-tool', 'data-key': `${at}-up`, title: 'Monter', 'aria-label': 'Monter', disabled: index === 0, onclick: shift(-1) }, icon('up', 13)),
            h('button', { type: 'button', class: 'po-tool', 'data-key': `${at}-down`, title: 'Descendre', 'aria-label': 'Descendre', disabled: index === count - 1, onclick: shift(1) }, icon('down', 13)),
          ] : null,
          h('button', { type: 'button', class: 'po-tool', 'data-key': `${at}-remove`, title: 'Retirer', 'aria-label': `Retirer ${value}`,
            onclick: () => write(c, place, edit(c, from, n, (texts, k) => from.write(texts.filter((t, j) => j !== k)))) }, icon('close', 13)))),
      said(c, place, from.key, index));
  }

  // La ligne vide, toujours là : ce qu'on y écrit s'ajoute quand on la quitte, ou à la touche Entrée, et elle se vide.
  function empty() {
    const spot = `${c.project}\n${id}`;
    const draft = drafts.get(spot) || { text: '', mode: '', lang: langs ? 'flags' : undefined };
    const keepDraft = (patch) => drafts.set(spot, { ...(drafts.get(spot) || draft), ...patch });
    const at = `po-${id}-new`;
    const place = `${id}#new`;
    const no = refusal(c, place);
    const boxes = inputs(at, draft.text, null, !!no);
    const fields = boxes.filter((b) => b.tagName === 'INPUT');
    const raw = () => (fields[1]?.value || (pair === 'env' && fields[0].value.trim()) ? `${fields[0].value.trim()}=${fields[1].value}` : fields[0].value.trim());
    const add = (value) => {
      if (!value && refused.delete(`${c.project}\n${place}`)) schedule();
      if (!value || value.startsWith('=')) return;   // rien, ou une valeur qui attend son nom
      const { mode, lang } = drafts.get(spot) || draft;
      const target = lanes.length > 1 ? laneOf({ mode, lang }) : lanes[0];
      drafts.set(spot, { text: '', mode, lang });
      refused.delete(`${c.project}\n${place}`);
      for (const f of fields) f.value = '';
      write(c, place, (get) => target.write([...target.read(get), value])).then(() => {
        // Refusée, elle revient dans sa ligne, à moins qu'on n'y écrive déjà la suivante.
        if (!refusal(c, place) || drafts.get(spot).text) return;
        drafts.set(spot, { text: value, mode, lang });
        const [first, second] = ['text', 'name', 'value'].flatMap((part) => document.querySelector(`#page [data-key="${at}-${part}"]`) || []);
        const cut = second ? (value + '=').indexOf('=') : value.length;
        if (first) first.value = value.slice(0, cut);
        if (second) second.value = value.slice(cut + 1);
      });
    };
    for (const f of fields) {
      f.addEventListener('input', () => keepDraft({ text: raw() }));
      f.addEventListener('keydown', (e) => {
        if (e.key !== 'Enter' || !raw()) return;
        add(raw());
        fields[0].focus();   // la suivante s'écrit aussitôt
      });
    }
    const line = h('div', { class: 'po-line po-new' }, boxes,
      pick ? browser(c, `${at}-browse`, pick, () => fields[0].value, add) : null,
      lanes.length > 1 ? choices(at, draft, (to) => {
        keepDraft(to);
        schedule();
      }) : null,
      h('span', { class: 'po-tools' }));
    line.addEventListener('focusout', (e) => {
      if (e.target.suspended || line.contains(e.relatedTarget)) return;
      add(raw());
    });
    return h('div', { class: 'po-item' }, line, said(c, place, ''));
  }
  return h('div', { class: 'po-list' + (order ? ' ordered' : ''), role: 'group', 'aria-label': what }, rows, empty());
}

// --- Les choix qui diffèrent d'un mode à l'autre -----------------------------------------------------
// Deux listes côte à côte, une par mode. project.json peut le dire pour les deux à la fois : changer l'un le redit pour l'autre.

const OPTIMIZE = [['0', 'Aucune (-O0)'], ['g', 'Débogage (-Og)'], ['1', 'Légère (-O1)'], ['2', 'Vitesse (-O2)'], ['3', 'Maximale (-O3)'], ['s', 'Taille (-Os)'], ['fast', 'Approchée (-Ofast)']];
const SYMBOLS = [['none', 'Aucun'], ['normal', 'Oui (-g)'], ['full', 'Complets (-g3)']];
const WARNINGS = [['', 'Ceux d\'office'], ['none', 'Aucun (-w)'], ['all', 'Courants (-Wall)'], ['extra', 'Étendus (-Wall -Wextra)'], ['strict', 'Stricts (-Wconversion…)']];

function twoModes(c, name, options, usual) {
  return h('div', { class: 'po-two' }, ['debug', 'release'].map((mode) => {
    const value = c.get(inMode(mode, name)) ?? c.get(inMode('', name)) ?? '';
    const el = select(`po-${inMode(mode, name)}`, value, [['', `D'office : ${usual[mode]}`], ...options], (v) => write(c, 'build.' + name, (get) => {
      const both = get(inMode('', name));
      const set = { [inMode(mode, name)]: v || null };
      if (both !== undefined) {
        const other = mode === 'debug' ? 'release' : 'debug';
        Object.assign(set, { [inMode('', name)]: null, [inMode(other, name)]: get(inMode(other, name)) ?? both });
      }
      return set;
    }));
    el.setAttribute('aria-label', MODES.find(([m]) => m === mode)[1]);
    return el;
  }));
}

// Un choix qui vaut pour les deux modes ; un project.json écrit à la main peut le dire autrement pour l'un d'eux : cela se
// voit, et se retire.
function exceptions(c, name, tell) {
  return ['debug', 'release'].filter((mode) => c.get(inMode(mode, name)) !== undefined).map((mode) => h('p', { class: 'po-said' },
    `${mode === 'debug' ? 'En débogage' : 'Optimisé'} : ${tell(c.get(inMode(mode, name)))}. `,
    h('button', { type: 'button', class: 'link', onclick: () => write(c, 'build.' + name, { [inMode(mode, name)]: null }) }, 'Retirer')));
}

const sentence = (words) => words.charAt(0).toUpperCase() + words.slice(1);
const labelOf = (options, v) => options.find(([id]) => id === v)?.[1] ?? String(v);
const yes = (v) => (v ? 'oui' : 'non');

// --- Ce qu'un texte peut nommer --------------------------------------------------------------------

const VARIABLES = [['FILAIRE_SORTIE', 'le fichier produit'], ['FILAIRE_BIN', 'son dossier'], ['FILAIRE_PROJET', 'le dossier du projet'], ['FILAIRE_MODE', 'le mode']];
let lastField = '';   // le champ où l'on écrivait : c'est là que s'insère une variable

function variables(c, into) {
  return h('div', { class: 'po-vars' }, h('span', {}, 'Insérer'), VARIABLES.map(([name, what]) => h('button', {
    type: 'button', class: 'po-var', 'data-key': `po-var-${name}`, title: `%${name}%${name === 'FILAIRE_MODE' ? ' : « debug » ou « release »' : ''}`,
    // L'appui ne prend pas la main au champ : ce qu'on y écrivait n'est pas quitté.
    onpointerdown: (e) => e.preventDefault(), onmousedown: (e) => e.preventDefault(),
    onclick: () => {
      const root = document.getElementById('page');
      const field = root.querySelector(`[data-key="${lastField}"]`) || root.querySelector(`[data-key="${into}"]`);
      if (!field) return;
      const [from, to] = document.activeElement === field ? [field.selectionStart, field.selectionEnd] : [field.value.length, field.value.length];
      // Un chemin peut avoir des espaces : hors de guillemets, il s'en donne.
      const quoted = (field.value.slice(0, from).match(/"/g) || []).length % 2;
      field.focus();
      field.setRangeText(quoted || name === 'FILAIRE_MODE' ? `%${name}%` : `"%${name}%"`, from, to, 'end');
      field.dispatchEvent(new Event('input'));
    },
  }, what)), ask('Dans une commande, un argument ou un chemin, %NOM% et ${NOM} deviennent la valeur de cette variable : une des quatre de Filaire, ou une variable d\'environnement de votre poste.', { label: 'Variables' }));
}

// --- Les rubriques -------------------------------------------------------------------------------

const EXE = [{ name: 'Programmes', patterns: ['*.exe', '*.com', '*.bat', '*.cmd'] }];
const ICONS = [{ name: 'Icônes et images', patterns: ['*.ico', '*.png'] }];
const LIBS = [{ name: 'Bibliothèques', patterns: ['*.a', '*.lib', '*.dll', '*.so'] }];
const programs = () => (S.info.platform === 'windows' ? EXE : []);

// Le compilateur que le workspace a choisi, et l'architecture d'un projet qui n'en dit rien : la sienne.
const chain = () => (S.info.toolchains || []).find((t) => t.id === S.info.settings.toolchain) || S.info.toolchains?.[0];
const usualBits = () => String(chain()?.bits || '');

const isExe = (c) => (c.info.type || 'exe') === 'exe';
const isLibrary = (c) => !isExe(c);
const hasC = (c) => (c.info.files || []).some((f) => f.kind === 'c') || c.get('cstandard') !== undefined;
const hasCpp = (c) => !c.text || (c.info.files || []).some((f) => f.kind === 'cpp') || !hasC(c);

export const OUTPUTS = [['exe', 'Programme (.exe)'], ['dll', 'Bibliothèque (.dll)'], ['lib', 'Bibliothèque statique (.lib)']];
export const IHMS = [['none', 'Aucune'], ['panel', 'Face avant du VI principal'], ['web', 'IHM du projet']];
// Celles d'un projet textuel, qui n'a pas de VI (text), ou d'un projet à diagrammes.
export const ihmsOf = (text) => IHMS.filter(([v]) => !text || v !== 'panel');
const STANDARDS = [['c++11', 'C++11'], ['c++14', 'C++14'], ['c++17', 'C++17'], ['c++20', 'C++20'], ['c++23', 'C++23']];
// Le code que Filaire génère demande le C++17 ; un projet textuel n'a que le vôtre.
export const standardsFor = (project) => STANDARDS.filter(([v]) => isTextProject(project) || v >= 'c++17');
const CSTANDARDS = [['c89', 'C89'], ['c99', 'C99'], ['c11', 'C11'], ['c17', 'C17'], ['c23', 'C23']];
const WINDOWS = [['', 'D\'office'], ['false', 'Affichée'], ['true', 'Cachée']];

// Un réglage : key, sa clé dans project.json ; label, son nom ; words, d'autres mots qui le font trouver ; why, son explication ;
// when(c), s'il a un sens pour ce projet ; draw(c), de quoi le changer ; say(valeur), sa valeur en mots, pour la vue d'ensemble.
// bare : il occupe toute la largeur, sous le titre de sa section.
const RUBRICS = [
  { group: 'Projet', id: 'ensemble', label: 'Vue d\'ensemble', icon: 'overview', draw: overview },
  {
    group: 'Projet', id: 'sortie', label: 'Sortie', icon: 'output', sections: [
      {
        id: 'produit', title: 'Fichier produit', fields: [
          { key: 'type', label: 'Sorte', words: 'type exe dll lib programme bibliothèque statique', draw: (c) => {
            const el = select('po-type', c.info.type || 'exe', OUTPUTS, (v) => track(c, 'type', setOutput(c.project, v)));
            el.setAttribute('aria-label', 'Sorte');
            return el;
          } },
          { key: 'build.bits', label: 'Architecture', words: '32 bits 64 bits x86 x64 win32 -m32 -m64 processeur plateforme cible',
            why: 'Une DLL ne se charge que dans un programme de la même architecture. Pour l\'autre, Filaire prend un second compilateur, qu\'il cherche à côté du premier.', draw: architecture, say: (v) => `${v} bits` },
          { key: 'build.name', label: 'Nom', name: 'Nom du fichier produit', words: 'renommer exécutable fichier', why: 'Sans extension. Vide : le nom du projet.', draw: (c) => [text(c, 'build.name', { placeholder: c.report?.output?.usual || c.project }), produced(c)] },
          { key: 'build.copy', label: 'Copier dans', words: 'dossier livraison déploiement destination', why: 'Un dossier où le fichier produit, et ceux qui vont à côté, sont copiés après chaque compilation.',
            draw: (c) => path(c, 'build.copy', { title: 'Choisir le dossier où copier', mode: 'folder' }) },
          { key: 'build.files', label: 'Fichiers à côté', words: 'données ressources copier dll motif', why: 'Des fichiers ou des dossiers copiés à côté de ce qui est produit : des données, une DLL, une notice. « donnees/*.csv » en prend plusieurs.',
            draw: (c) => list(c, 'build.files', [lane('build.files')], { path: { title: 'Choisir un fichier ou un dossier', mode: 'any' }, placeholder: 'donnees/*.csv', what: 'Fichier à côté', modes: false, order: false }) },
        ],
      },
      {
        id: 'fenetre', title: 'Fenêtre', when: isExe, fields: [
          { key: 'ihm', label: 'IHM du programme', words: 'face avant vue web interface fenêtre', draw: ihm },
          { key: 'build.window', label: 'Console', words: 'fenêtre noire terminal windows', why: 'La fenêtre de texte qui s\'ouvre avec le programme sous Windows. D\'office : affichée, sauf s\'il a une IHM.',
            draw: (c) => select('po-build.window', c.get('build.window') === undefined ? '' : String(c.get('build.window')), WINDOWS, (v) => write(c, 'build.window', { 'build.window': v === '' ? null : v === 'true' })),
            say: (v) => labelOf(WINDOWS, String(v)) },
        ],
      },
      {
        id: 'identite', title: 'Icône et version', when: (c) => c.info.type !== 'lib', why: 'Ce que Windows montre du fichier : son icône, et l\'onglet « Détails » de ses propriétés.', fields: [
          { key: 'build.icon', label: 'Icône', words: 'ico png image', why: 'Un fichier .ico, ou une image .png de 256 points de côté au plus.', draw: (c) => path(c, 'build.icon', { title: 'Choisir une icône', filters: ICONS }) },
          { key: 'build.version.number', label: 'Version', words: 'numéro détails propriétés', why: 'Quatre nombres au plus : 1.2.0.4.', draw: (c) => text(c, 'build.version.number', { placeholder: '1.0.0' }) },
          { key: 'build.version.product', label: 'Produit', words: 'nom version', draw: (c) => text(c, 'build.version.product') },
          { key: 'build.version.company', label: 'Société', words: 'entreprise version', draw: (c) => text(c, 'build.version.company') },
          { key: 'build.version.description', label: 'Description', words: 'version', draw: (c) => text(c, 'build.version.description') },
          { key: 'build.version.copyright', label: 'Copyright', words: 'droits licence version', draw: (c) => text(c, 'build.version.copyright') },
        ],
      },
    ],
  },
  {
    group: 'Projet', id: 'execution', label: 'Exécution', icon: 'run', sections: [
      {
        id: 'cible', title: 'Programme cible', when: isLibrary, why: 'Une bibliothèque ne s\'exécute pas seule. « Exécuter » la compile, puis lance ce programme, qui la charge.', fields: [
          { key: 'run.program', label: 'Programme', name: 'Programme cible', words: 'exécutable hôte cible dll lancer exe', why: 'Un fichier, ou le nom d\'un programme du PATH (python).',
            draw: (c) => path(c, 'run.program', { title: 'Choisir le programme cible', filters: programs(), placeholder: 'banc/essai.exe' }) },
          { key: 'run.copy', label: 'DLL', name: 'Copier la DLL', words: 'copier à côté hôte', when: (c) => c.info.type === 'dll', draw: (c) => check(c, 'run.copy', 'La copier à côté du programme avant de le lancer'), say: () => 'à côté du programme cible' },
        ],
      },
      {
        id: 'lancement', title: 'Lancement', fields: [
          { key: 'run.args', label: 'Arguments', words: 'ligne de commande argv paramètres', why: 'La ligne de commande du programme, la même que dans la console. Des guillemets gardent les espaces.',
            draw: (c) => [text(c, 'run.args', { mono: true, placeholder: isLibrary(c) ? '"%FILAIRE_SORTIE%"' : '--nom=valeur', value: runArgs(c.project), commit: (v) => {
              setRunArgs(c.project, v);
              return track(c, 'run.args', saveRunArgs(c.project), v);
            } }), variables(c, 'po-run.args')] },
          { key: 'run.dir', label: 'Dossier de travail', words: 'répertoire courant cwd', why: 'D\'où partent ses chemins relatifs. Vide : le dossier du projet, ou celui du programme cible.',
            draw: (c) => path(c, 'run.dir', { title: 'Choisir le dossier de travail', mode: 'folder' }) },
          { key: 'run.env', label: 'Environnement', words: 'variables d\'environnement PATH', why: 'Des variables d\'environnement que lui seul reçoit.', draw: (c) => list(c, 'run.env', byEnv, { pair: 'env', order: false, modes: false, placeholder: 'NOM', what: 'Variable d\'environnement' }) },
          { key: 'preview', label: 'Sera lancé', words: 'aperçu commande', draw: preview },
        ],
      },
    ],
  },
  {
    group: 'Compilation', id: 'compilateur', label: 'Compilateur', icon: 'chip', sections: [
      {
        id: 'langage', title: 'Langage', fields: [
          { key: 'standard', label: 'Norme du C++', words: 'std c++17 c++20 c++23 standard', when: hasCpp, draw: (c) => select('po-standard', c.info.standard || 'c++17',
            standardsFor(c.project), (v) => track(c, 'standard', setStandard(c.project, v))) },
          { key: 'cstandard', label: 'Norme du C', words: 'std c99 c11 c17 c23 standard', when: hasC, draw: (c) => choice(c, 'cstandard', CSTANDARDS, 'c11'), say: (v) => labelOf(CSTANDARDS, v) },
        ],
      },
      {
        id: 'code', title: 'Code produit', fields: [
          { key: 'build.optimize', label: 'Optimisation', twin: true, words: 'vitesse taille -O0 -O2 -O3 -Os débogage optimisé release',
            why: 'Débogage (-Og) : un programme facile à suivre pas à pas, et moins lent que sans rien. Approchée (-Ofast) relâche les règles du calcul à virgule : un résultat peut changer.', draw: (c) => twoModes(c, 'optimize', OPTIMIZE, { debug: '-O0', release: '-O2' }), say: (v) => labelOf(OPTIMIZE, v) },
          { key: 'build.symbols', label: 'Symboles', twin: true, words: 'débogage -g gdb informations', why: 'De quoi suivre le programme dans un débogueur : le nom de ses fonctions et de ses variables.', draw: (c) => twoModes(c, 'symbols', SYMBOLS, { debug: 'oui', release: 'aucun' }), say: (v) => labelOf(SYMBOLS, v) },
        ],
      },
      {
        id: 'avertissements', title: 'Avertissements', fields: [
          { key: 'build.warnings', label: 'Signaler', name: 'Avertissements', words: 'warning -Wall -Wextra -Wpedantic -Wshadow -Wconversion -w niveau avertissement',
            why: 'Sur votre code ; celui que Filaire écrit autour n\'en donne pas. Stricts : les étendus, et -Wpedantic -Wshadow -Wconversion.', draw: (c) => [choice(c, 'build.warnings', WARNINGS), exceptions(c, 'warnings', (v) => labelOf(WARNINGS, v))], say: (v) => labelOf(WARNINGS, v) },
          { key: 'build.werror', label: 'Arrêter au premier', name: 'Avertissement = erreur', words: '-Werror erreur avertissement', why: 'Un avertissement arrête la compilation, comme une erreur.', draw: (c) => [check(c, 'build.werror', 'Un avertissement est une erreur'), exceptions(c, 'werror', yes)], say: yes },
        ],
      },
      {
        id: 'preprocesseur', title: 'Définitions et en-têtes', fields: [
          { key: 'build.defines', label: 'Définitions', words: 'define macro -D préprocesseur', why: 'Des macros définies pour toutes les sources, comme un #define en tête de chacune. Sans valeur : 1.',
            draw: (c) => list(c, 'build.defines', byMode('defines'), { pair: 'define', order: false, placeholder: 'SIMULATION', what: 'Définition' }) },
          { key: 'build.includes', label: 'Dossiers d\'en-têtes', words: 'include -I .h chemin', why: 'Où chercher les fichiers que nomme #include, dans cet ordre.',
            draw: (c) => list(c, 'build.includes', byMode('includes'), { path: { title: 'Choisir un dossier d\'en-têtes', mode: 'folder' }, placeholder: 'vendor/include', what: 'Dossier d\'en-têtes' }) },
        ],
      },
      {
        id: 'options-compilateur', title: 'Options ajoutées', open: false, count: (c) => byLang.reduce((n, l) => n + l.read(c.get).length, 0), fields: [
          { key: 'build.flags', label: 'Options du compilateur', bare: true, words: 'flags cflags cxxflags -march -f ligne de commande supplémentaires', why: 'Écrites telles quelles sur sa ligne de commande.',
            draw: (c) => list(c, 'build.flags', byLang, { langs: true, placeholder: '-march=native', what: 'Option du compilateur' }) },
        ],
      },
    ],
  },
  {
    group: 'Compilation', id: 'liaison', label: 'Liaison', icon: 'link', sections: [
      {
        id: 'bibliotheques', title: 'Bibliothèques', note: (c) => (c.info.type === 'lib' ? 'Une bibliothèque statique ne se lie pas : ces réglages ne servent qu\'à un programme ou à une DLL.' : ''), fields: [
          { key: 'build.libs', label: 'Bibliothèques', words: 'lib .a .lib .dll -l user32 lier', why: 'Un nom (user32, m), ou le chemin d\'un fichier.',
            draw: (c) => list(c, 'build.libs', byMode('libs'), { path: { title: 'Choisir une bibliothèque', filters: LIBS }, placeholder: 'user32', what: 'Bibliothèque' }) },
          { key: 'build.libdirs', label: 'Où les chercher', name: 'Dossiers de bibliothèques', words: 'dossiers de bibliothèques -L chemin', why: 'Les dossiers où l\'éditeur de liens cherche celles qu\'on donne par leur nom.',
            draw: (c) => list(c, 'build.libdirs', byMode('libdirs'), { path: { title: 'Choisir un dossier de bibliothèques', mode: 'folder' }, placeholder: 'vendor/lib', what: 'Dossier de bibliothèques' }) },
        ],
      },
      {
        id: 'options-liaison', title: 'Options ajoutées', fields: [
          { key: 'build.ldflags', label: 'Options de l\'éditeur de liens', bare: true, words: 'ldflags -Wl linker ligne de commande supplémentaires', draw: (c) => list(c, 'build.ldflags', byMode('ldflags'), { placeholder: '-Wl,--stack,8388608', what: 'Option de l\'éditeur de liens' }) },
        ],
      },
    ],
  },
  {
    group: 'Compilation', id: 'etapes', label: 'Étapes', icon: 'steps', sections: [
      {
        id: 'avant', title: 'Avant la compilation', why: 'Des commandes lancées dans l\'ordre, dans le dossier du projet. L\'une échoue : la compilation s\'arrête là.', fields: [
          { key: 'build.before', label: 'Avant la compilation', bare: true, words: 'étape commande script pre-build générer', draw: (c) => list(c, 'build.before', [lane('build.before')], { modes: false, placeholder: 'python outils/tables.py', what: 'Commande d\'avant' }) },
        ],
      },
      {
        id: 'apres', title: 'Après la compilation', fields: [
          { key: 'build.after', label: 'Après la compilation', bare: true, words: 'étape commande script post-build signer', draw: (c) => [
            list(c, 'build.after', [lane('build.after')], { modes: false, placeholder: 'signtool sign "%FILAIRE_SORTIE%"', what: 'Commande d\'après' }), variables(c, 'po-build.after-new-text')] },
        ],
      },
    ],
  },
  { group: 'Compilation', id: 'commandes', label: 'Lignes de commande', icon: 'terminal', words: 'commande compilateur g++ copier', draw: commandLines },
];

const GROUPS = ['Projet', 'Compilation'];
const current = (page) => RUBRICS.find((r) => r.id === page.rubric) || RUBRICS[0];
const live = (c, it) => !it.when || it.when(c);

// --- Les dessins ---------------------------------------------------------------------------------

function render(root, page) {
  const info = projectInfo(page.project);
  const c = { page, project: page.project, info, text: isTextProject(page.project), get: (key) => optionOf(page.project, key), report: reports.get(page.project) };
  const find = finder(page.query);
  const matches = (rubric) => (rubric.sections || []).filter((sec) => live(c, sec)).flatMap((sec) => sec.fields.filter((f) => live(c, f) && find(`${f.name || ''} ${f.label} ${f.words || ''} ${rubric.label}`)));
  const groups = GROUPS.map((label) => ({
    label, items: RUBRICS.filter((r) => r.group === label).map((r) => ({ id: r.id, label: r.label, icon: r.icon, found: find ? matches(r).length || (r.draw && find(`${r.label} ${r.words || ''}`) ? 1 : 0) : 0 })),
  }));
  const rubric = current(page);
  root.replaceChildren(
    h('header', { class: 'po-head' }, h('h1', {}, 'Options du projet'), h('span', { class: 'po-project' }, page.project),
      h('span', { class: 'po-state', role: 'status' }, saving ? 'Enregistrement…' : [icon('check', 13), 'Enregistré']), helpButton('optionsprojet', 'les options du projet')),
    rubrics({
      label: 'Rubriques des options', groups, current: rubric.id, query: page.query,
      onSelect: (id) => {
        showRubric(page, id);
        schedule();
        refresh(page);
      },
      onQuery: (q) => {
        page.query = q;
        schedule();
      },
      onEnter: () => root.querySelector('.po-body :is(input, select)')?.focus(),
    }),
    h('div', { class: 'po-body' }, find ? results(c, matches) : [h('h2', { class: 'po-title' }, rubric.label), rubric.draw ? rubric.draw(c) : rubric.sections.filter((sec) => live(c, sec)).map((sec) => drawSection(c, sec))]));
}

function drawSection(c, sec) {
  const count = sec.count?.(c);
  return section('po-' + sec.id, sec.title, { open: sec.open !== false || !!count, why: sec.why, detail: count ? String(count) : '' },
    sec.note?.(c) ? h('p', { class: 'po-said' }, sec.note(c)) : null, drawFields(c, sec.fields.filter((f) => live(c, f))));
}

// Les réglages d'une section ; au-dessus de ceux qui se disent pour chaque mode, le nom des modes.
const drawFields = (c, fields) => fields.map((f, k) => [f.twin && !fields[k - 1]?.twin ? modesHead() : null, drawField(c, f)]);

const modesHead = () => h('div', { class: 'po-row po-modes', 'aria-hidden': 'true' }, h('span', {}), h('div', { class: 'po-two' },
  [['Débogage', true], ['Optimisé', false]].map(([label, debug]) => h('span', {}, label, !!S.info.settings.debug === debug ? h('em', {}, 'en cours') : null))));

function drawField(c, f) {
  return h('div', { class: 'po-row' + (f.bare ? ' bare' : ''), 'data-option': f.key },
    f.bare ? null : h('div', { class: 'po-name' }, h('span', { title: f.why || null }, f.label), f.why ? ask(f.why, { label: f.label, quiet: true }) : null),
    h('div', { class: 'po-control' }, f.draw(c), said(c, f.key, f.key)));
}

// Une recherche : les réglages trouvés, sous le nom de leur rubrique, prêts à changer.
function results(c, matches) {
  const found = RUBRICS.map((r) => [r, matches(r)]).filter(([, fields]) => fields.length);
  if (!found.length) return h('p', { class: 'page-empty' }, 'Aucun réglage de ce nom.');
  return found.map(([r, fields]) => h('div', { class: 'po-found' },
    h('button', { type: 'button', class: 'link', onclick: () => openOptions(c.project, r.id) }, r.label),
    drawFields(c, fields.map((f) => ({ ...f, bare: false })))));
}

const folderName = (c, dir) => (inProject(c, dir) === '.' ? 'le dossier du projet' : inProject(c, dir));

// Un chemin du projet, vu de son dossier.
const inProject = (c, p) => relativeTo(p, projectFolder(c.project), diskSep()) ?? p;

function architecture(c) {
  const own = c.get('build.bits');
  const found = c.report?.compiler;
  return [
    choice(c, 'build.bits', [['', usualBits() ? `D'office : ${usualBits()} bits` : 'D\'office'], ['32', '32 bits'], ['64', '64 bits']], '', 'Architecture'),
    own && found?.path ? h('p', { class: 'po-said' }, `${found.name} : ${found.path}`) : null,
  ];
}

const produced = (c) => (c.report?.output ? h('p', { class: 'po-said' }, inProject(c, c.report.output.path),
  c.report.output.exists ? h('button', { type: 'button', class: 'link', onclick: () => keep(reveal('bin', c.project)) }, 'Ouvrir le dossier') : null) : null);

function ihm(c) {
  const el = select('po-ihm', projectIhm(c.project), ihmsOf(c.text), (v) => track(c, 'ihm', setProjectIhm(c.project, v)));
  el.setAttribute('aria-label', 'IHM du programme');
  return h('div', { class: 'po-line' }, el, projectIhm(c.project) === 'web' ? h('button', { type: 'button', class: 'mini', onclick: () => openView(c.project) }, 'Dessiner l\'IHM') : null);
}

function preview(c) {
  const run = c.report?.run;
  if (!run) return null;
  // Ce qui l'empêche se dit sous le réglage en cause, s'il y en a un.
  if (run.error) return h('p', { class: 'po-said' }, c.report.notes.some((n) => n.key === 'run.program' || n.key === 'run.dir') ? 'Rien pour l\'instant.' : `Rien : ${run.error}.`);
  return [h('pre', { class: 'po-pre' }, run.line), h('p', { class: 'po-said' }, `dans ${folderName(c, run.dir)}`)];
}

function commandLines(c) {
  const seen = commands.get(c.project);
  const mode = modeOf(c.page);
  const names = (what) => ({ link: 'Édition de liens', '': 'Compilation et liaison' }[what] ?? what.replace(/^\.\.\//, ''));
  const copy = (line) => keep(navigator.clipboard.writeText(line).then(() => toast('Copié.')));
  return [
    h('div', { class: 'po-line' },
      h('div', { class: 'po-seg', role: 'group', 'aria-label': 'Mode' }, [[true, 'Débogage'], [false, 'Optimisé']].map(([debug, label]) => h('button', {
        type: 'button', 'data-key': `po-seg-${debug}`, 'aria-pressed': String(mode === debug), onclick: () => {
          c.page.debug = debug;
          schedule();
          refresh(c.page);
        },
      }, label))),
      h('span', { class: 'po-said' }, 'Une ligne de chaque sorte ; les autres sources ne diffèrent que par leur nom.')),
    !seen || seen.debug !== mode ? h('p', { class: 'po-said' }, 'Lecture…') : [
      seen.error ? h('p', { class: 'field-error' }, seen.error) : null,
      (seen.lines || []).map((l) => h('div', { class: 'po-cmd' },
        h('div', { class: 'po-cmd-head' }, h('span', {}, names(l.what)), h('button', { type: 'button', class: 'mini ic', title: 'Copier', 'aria-label': `Copier : ${names(l.what)}`, onclick: () => copy(l.line) }, icon('copy', 13))),
        h('pre', { class: 'po-pre' }, l.line))),
      seen.dir ? h('p', { class: 'po-said' }, `Lancées dans ${seen.dir}`) : null,
    ],
  ];
}

// --- La vue d'ensemble ---------------------------------------------------------------------------

const sizeText = (n) => (n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024))} Ko` : `${(n / 1024 / 1024).toFixed(1).replace('.', ',')} Mo`);

function whenText(seconds) {
  const d = new Date(seconds * 1000);
  const time = d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? `à ${time}` : `le ${d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' })} à ${time}`;
}

function overview(c) {
  const { info, report } = c;
  const running = !!S.job.running;
  const target = targetOf(c.project);
  const act = (key, glyph, label, action, more = {}) => h('button', { type: 'button', class: 'btn po-act' + (more.primary ? ' primary' : ''), 'data-key': key, title: more.title || null, disabled: running || more.off || null, onclick: action },
    glyph ? icon(glyph, 14) : null, label);
  const bits = c.get('build.bits');
  const compiler = report?.compiler || chain();
  const out = report?.output;
  const faced = isExe(c);   // un programme peut avoir une IHM
  const card = (at, glyph, title, name, badge, ...lines) => h('button', { type: 'button', class: 'po-card', 'data-key': 'po-card-' + title, onclick: () => openOptions(c.project, ...[at].flat()) },
    h('span', { class: 'po-card-head' }, icon(glyph, 14), title, badge ? h('span', { class: 'po-badge ' + (badge[1] || '') }, badge[0]) : null),
    h('span', { class: 'po-card-name' }, name), lines.filter(Boolean).map((l) => h('span', { class: 'po-card-line' }, l)));
  return [
    h('div', { class: 'po-acts' },
      isExe(c) || target ? act('po-run', 'run', 'Exécuter', () => build(true, false, c.project), { primary: true }) : null,
      act('po-build', 'build', 'Compiler', () => build(false, false, c.project), { primary: isLibrary(c) && !target }),
      act('po-rebuild', null, 'Tout recompiler', () => build(false, true, c.project)),
      act('po-clean', null, 'Nettoyer', () => cleanUp(c.project), { title: 'Retirer ce que les compilations ont écrit dans build/' }),
      activeProject() === c.project ? null : act('po-active', null, 'Définir comme projet actif', () => keep(setActiveProject(c.project)))),
    h('div', { class: 'po-cards' + (faced ? '' : ' three') },
      card('sortie', 'output', 'Sortie', out?.name || info.name, out ? (out.exists ? ['Compilé', 'ok'] : ['À compiler']) : null,
        labelOf(OUTPUTS, info.type || 'exe') + (bits ? `, ${bits} bits` : ''), out?.exists ? `${sizeText(out.size)}, ${whenText(out.time)}` : null),
      card(compiler?.name || !chain() ? 'compilateur' : ['sortie', 'build.bits'], 'chip', 'Compilateur', compiler?.name || (chain() ? `Aucun compilateur ${bits} bits` : 'Aucun compilateur trouvé'), compiler?.name ? null : ['Manque', 'bad'],
        [hasCpp(c) ? labelOf(STANDARDS, info.standard || 'c++17') : labelOf(CSTANDARDS, c.get('cstandard') || 'c11'), S.info.settings.debug ? 'débogage' : 'optimisé'].join(', ')),
      card('execution', 'run', isExe(c) ? 'Exécution' : 'Programme cible', isExe(c) ? report?.run?.line || out?.name || info.name : target || 'Aucun',
        report?.run?.error && (isExe(c) || target) ? ['Impossible', 'bad'] : null,
        report?.run?.error ? (isExe(c) || target ? sentence(report.run.error) : 'Celui qui charge la bibliothèque, pour l\'essayer') : isExe(c) ? null : runArgs(c.project),
        report?.run?.dir ? `dans ${folderName(c, report.run.dir)}` : null),
      !faced ? null : card('sortie', 'panel-left', 'IHM', labelOf(IHMS, projectIhm(c.project)), null)),
    chosen(c),
  ];
}

// « Nettoyer », de la page et des menus.
export const cleanUp = (project) => keep(cleanProject(project).then(({ removed, kept }) => {
  toast((!removed ? 'Rien à nettoyer.' : removed === 1 ? '1 fichier retiré de build/.' : `${removed} fichiers retirés de build/.`)
    + (kept.length ? ` Gardés, parce qu'ils ne viennent pas d'une compilation : ${kept.slice(0, 4).join(', ')}${kept.length > 4 ? '…' : ''}.` : ''));
}));

// Ce que ce projet règle autrement que d'office : une ligne par réglage, qui y mène, et de quoi le remettre d'office.
function chosen(c) {
  const lines = [];
  for (const rubric of RUBRICS) {
    for (const f of (rubric.sections || []).flatMap((sec) => sec.fields)) {
      const names = f.key === 'build.flags' ? LANGS.map(([lang]) => lang) : [f.key.replace(/^build\./, '')];
      const keys = f.key.startsWith('build.') ? names.flatMap((name) => MODES.map(([mode, label]) => [inMode(mode, name), mode ? label.toLowerCase() : ''])) : [[f.key, '']];
      for (const [key, mode] of keys) {
        const value = c.get(key);
        if (value === undefined) continue;
        const words = Array.isArray(value) ? value.join(', ') : typeof value === 'object' ? Object.entries(value).map(([k, v]) => `${k}=${v}`).join(', ') : f.say ? f.say(value) : String(value);
        lines.push(h('div', { class: 'po-chosen' },
          h('button', { type: 'button', class: 'po-chosen-go', 'data-key': `po-go-${key}`, onclick: () => openOptions(c.project, rubric.id, f.key) },
            h('span', { class: 'po-chosen-name' }, f.name || f.label, mode ? h('em', {}, mode) : null), h('span', { class: 'po-chosen-value', title: words }, words)),
          h('button', { type: 'button', class: 'po-tool', 'data-key': `po-reset-${key}`, title: 'Remettre d\'office', 'aria-label': `Remettre d'office : ${f.label}`, onclick: () => write(c, f.key, { [key]: null }) }, icon('close', 13))));
      }
    }
  }
  return section('po-choisi', 'Réglé pour ce projet', { detail: lines.length ? String(lines.length) : '' }, lines.length ? lines : h('p', { class: 'po-said' }, 'Tout est d\'office.'));
}

// Le champ où l'on écrit : c'est là qu'une variable s'insère.
document.addEventListener('focusin', (e) => {
  if (e.target.matches?.('#page.options input[type=text]')) lastField = e.target.dataset.key;
});
