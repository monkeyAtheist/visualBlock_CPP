// ruleedit.js — « Suit une valeur », dans la fiche d'un élément d'une IHM : ceux de ses réglages qui dépendent de ce que vaut une
// variable (rules.js). Une règle y est un cadre : « Fond » selon « ouverte », puis ses lignes — non, rouge ; oui, vert. D'un booléen et
// d'une énumération, une ligne par valeur, toujours la même ; d'un nombre et d'un texte, celles qu'on ajoute.
//
// Trois fiches s'en servent : celle d'un élément d'une vue (designer.js), celle d'un élément d'une face-avant (face.js), et celle d'une
// pièce de l'élément à soi qu'on compose (ownpage.js), dont les règles suivent les valeurs. Les réglages offerts sont ceux qu'un nœud
// « Propriétés » écrirait sur cet élément (ihmprops.js).

import { h } from './util.js';
import { select, textInput, listTools } from './fields.js';
import { barGroup, barButton } from './bar.js';
import { ask } from './ask.js';
import { colorControl, numberControl } from './elementfields.js';
import { elementTable, ruledKeys } from './ihmprops.js';
import { enumValues, isEnum } from './types.js';
import { readOf, rulesOf, sameLines } from './rules.js';

const MOST_RULES = 32;   // kMostRules, kMostLines, src/ihmrules.cpp
const MOST_LINES = 64;

// code : dans un projet textuel, où un élément porte sa valeur.
const why = (code) => `Un réglage qui change avec ${code ? 'la valeur d\'un élément, celui-ci ou un autre' : 'une variable'} : un fond rouge ou vert, un volet qui tourne, `
  + 'un avertissement qui ne se voit qu\'en alarme.\n'
  + 'Selon un nombre, un angle ou une taille va tout droit d\'une ligne à la suivante ; une couleur, un texte est celui de la dernière ligne atteinte.\n'
  + 'Un décalage se compte en pixels, de la place où il est posé.\n'
  + `Ailleurs, l'élément garde le réglage de sa fiche. Ce que ${code ? 'votre code écrit lui-même (ui_set_prop…)' : 'le diagramme écrit lui-même (« Propriétés »)'} passe devant.`;

// Le nom d'un réglage, dans la largeur d'une demi-fiche.
const BRIEF = {
  x: 'Décalage en X', y: 'Décalage en Y', fill: 'Fond', ink: 'Lettres', labelInk: 'Lettres du libellé', border: 'Bordure', borderWidth: 'Épaisseur de bordure', thick: 'Épaisseur', size: 'Taille des lettres',
};
// Ceux par où l'on commence, selon ce qui est là : ce qu'on ajoute d'abord à un élément qui les a.
const FIRST = ['fill', 'color', 'angle', 'invisible', 'ink', 'text', 'src'];

// Ce que valent d'office, à peu près, les nombres dont la table ne le dit pas : ce dont part une règle neuve.
const OFFICE = { size: 13, borderWidth: 1, max: 100, yMax: 100, xMax: 100, digits: 2, places: 6, w: 100, h: 40 };

const infoOf = (key) => elementTable()?.keys?.[key] || {};
const isNumeric = (key) => ['int', 'number'].includes(infoOf(key).type);
const isShift = (key) => key === 'x' || key === 'y';   // une place se dit d'un décalage (rules.js)
// Ce que règle un réglage, pour savoir si un autre peut en prendre les lignes : deux couleurs, deux nombres, deux décalages…
const sortOf = (key) => (isShift(key) ? 'shift' : isNumeric(key) ? 'number' : infoOf(key).type === 'choice' || key === 'src' || key === 'to' ? key : infoOf(key).type);

// Les lignes d'une règle qui commence : de quoi voir ce qu'elle fait. now : ce que vaut le réglage dans la fiche.
function startOf(key, type, now) {
  const info = infoOf(key);
  if (isShift(key)) return readOf(type) === 'along' ? [[0, 0], [100, 100]] : [];
  const n = typeof now === 'number' ? now : info.default ?? OFFICE[key] ?? 0;
  if (readOf(type) === 'along') {
    if (info.type === 'color') return [[0, 'green'], [80, 'red']];
    if (info.type === 'bool') return [[0, !!now], [80, !now]];
    if (isNumeric(key)) return key === 'angle' ? [[0, n], [100, n + 90]] : [[0, n], [100, n]];
    return [[0, null]];
  }
  if (readOf(type) !== 'exact' || type === 'string') return type === 'string' ? [['', null]] : [];
  const at = type === 'bool' ? true : enumValues(type)?.[0]?.id;
  if (info.type === 'color') return [[at, 'green']];
  // Ce qui se grise ou se cache le fait d'ordinaire quand la valeur est fausse.
  if (info.type === 'bool') return type === 'bool' && (key === 'invisible' || key === 'dimmed') ? [[false, true]] : [[at, !now]];
  return isNumeric(key) ? [[at, key === 'angle' ? n + 90 : n]] : [];
}
// Une de ces lignes dit-elle une valeur de ce type ?
const says = (map, type) => map.some(([at]) => typeof at === (type === 'bool' ? 'boolean' : readOf(type) === 'along' ? 'number' : 'string'));

// Les règles d'un élément, dans sa fiche. kind : sa sorte, dans la table des éléments ; now(réglage) : ce qu'il y vaut ; set(retouche)
// l'écrit ; again() redessine la fiche ; vars : ce qu'une règle peut suivre, [{ id, name, type, role, said (son nom dans la liste) }] ; own :
// la première à proposer, celle qu'il montre ; waits(règle) : le nom de la valeur qu'elle attend, sur une pièce posée que rien ne lie ;
// choices(réglage) : ce qu'il admet ici — une image du dossier, un écran —, [[valeur, nom]] ; create : { label, ask(type, write) }, qui en
// crée une de plus, et écrit d'un geste la retouche write(identifiant, type). only : ces réglages-là seulement. code : dans un projet
// textuel, une règle suit la valeur d'un élément.
export function ruleFields(it, { kind, only = null, now, set, prefix, again, vars, own = '', waits = () => '', choices = () => null, create = null, code = false }) {
  const keys = ruledKeys(kind).filter((k) => !only || only.includes(k.id));
  if (!keys.length) return [];
  // Une copie, que chaque geste change : la fiche ne se redessine pas tant que la souris y tient un bouton (held.js), et ce qu'on vient d'y
  // taper compte pour le clic qui suit. Une règle s'y retrouve à son rang, et une de ses lignes, que son nombre range, par elle-même.
  let rules = structuredClone(rulesOf(it));
  const known = vars.filter((v) => readOf(v.type));
  const typeOf = (id) => known.find((v) => v.id === id)?.type;
  const nameOf = (key) => BRIEF[key] || keys.find((k) => k.id === key)?.name || infoOf(key).name || key;
  const written = (list) => {
    rules = list;
    return { rules: list.length ? structuredClone(list) : null };
  };
  const changed = (n, rule) => written(rules.map((r, k) => (k === n ? rule : r)));

  // La variable qu'une règle neuve suit d'abord : celle que l'élément montre ; sinon la première de la sorte qui va le mieux au réglage,
  // de celles que le programme écrit — un état à montrer — avant celles que l'utilisateur règle.
  const firstFor = (key) => {
    const wants = isNumeric(key) ? ['along', 'exact'] : ['exact', 'along'];
    const fits = (read) => (v) => readOf(v.type) === read && (read === 'along' || v.type === 'bool' || isEnum(v.type));
    const best = (test) => known.find((v) => test(v) && v.role !== 'control') || known.find(test);
    return known.find((v) => v.id === own) || wants.map((read) => best(fits(read))).find(Boolean) || known[0];
  };
  const add = () => {
    const free = (key) => !rules.some((r) => r.key === key);
    const key = FIRST.find((k) => free(k) && keys.some((x) => x.id === k)) || (keys.find((k) => free(k.id)) || keys[0]).id;
    const v = firstFor(key);
    set(written([...rules, { key, ...(v ? { var: v.id } : {}), map: v ? startOf(key, v.type, now(key)) : [] }]));
  };
  // Ce qu'elle suit : ses lignes restent si elles disent encore quelque chose. La valeur du modèle qu'elle suivait n'y est plus pour rien.
  const following = (rule, id, type) => {
    const { value, ...rest } = rule;   // eslint-disable-line no-unused-vars
    const keeps = sameLines(typeOf(rule.var), type) || (!typeOf(rule.var) && rule.map.length > 0 && says(rule.map, type));
    return { ...rest, var: id, map: keeps ? rule.map : startOf(rule.key, type, now(rule.key)) };
  };
  const follow = (n, id) => {
    const rule = rules[n];
    if (id === '+') {
      // Une variable de plus, du type qui va au réglage ; la liste, d'ici là, montre celle d'avant.
      again();
      create.ask(isNumeric(rule.key) ? 'f64' : 'bool', (made, type) => changed(n, following(rules[n], made, type)));
    } else if (id) set(changed(n, following(rule, id, typeOf(id))));
    else {
      const { var: _, value, ...rest } = rule;   // eslint-disable-line no-unused-vars
      set(changed(n, rest));
    }
  };

  // Ce que vaut alors le réglage, sur une ligne : vide, celui de la fiche.
  const worth = (n, k, rule, to, pick) => {
    const id = `${prefix}-rule-to-${n}-${k}`;
    const info = infoOf(rule.key);
    const said = choices(rule.key) || (info.type === 'choice' ? info.values : null);
    const same = 'Comme sa fiche';
    let el;
    if (info.type === 'color') el = colorControl(id, typeof to === 'string' ? to : '', same, (c) => pick(c || null), again);
    else if (info.type === 'bool') el = select(id, to === true ? '1' : to === false ? '0' : '~', [['~', same], ['1', 'Oui'], ['0', 'Non']], (v) => pick(v === '~' ? null : v === '1'));
    else if (said) {
      const list = [['~', same], ...said.filter(([v]) => v !== '' || info.type === 'choice')];
      if (typeof to === 'string' && !list.some(([v]) => v === to)) list.push([to, `${to} (absent)`]);
      el = select(id, typeof to === 'string' ? to : '~', list, (v) => pick(v === '~' ? null : v));
    } else if (isNumeric(rule.key)) {
      // Entre deux lignes, un nombre se calcule : il en faut un sur chacune.
      const due = readOf(typeOf(rule.var)) === 'along';
      el = numberControl(id, to, (x) => (x === null && due ? again() : pick(x)), again, info.type === 'int' ? [isShift(rule.key) ? -100000 : info.min ?? -100000, info.max ?? 100000] : null);
    } else el = textInput(id, to ?? '', (v) => pick(v === '' ? null : v));
    if (el.matches('input')) el.placeholder = 'comme sa fiche';
    el.setAttribute('aria-label', nameOf(rule.key));
    return el;
  };
  const cross = (key, title, onclick) => h('button', { type: 'button', class: 'mini', 'data-key': key, title, 'aria-label': title, onclick }, '×');

  // Les lignes d'une règle qui suit un booléen, une énumération : chacune de ses valeurs, dites ou non.
  const exactRows = (n, rule, values) => values.map(([at, name], k) => {
    const said = rule.map.find(([x]) => x === at);
    return h('div', { class: 'insp-zone' }, h('span', { class: 'insp-rule-at', title: name }, name),
      worth(n, k, rule, said?.[1], (to) => {
        const rest = values.map(([v]) => (v === at ? [v, to] : rules[n].map.find(([x]) => x === v))).filter((line) => line && line[1] !== null);
        set(changed(n, { ...rules[n], map: rest }));
      }), h('span', {}));
  });
  // … un nombre, un texte : celles qu'on a écrites, dans l'ordre d'un nombre.
  const freeRows = (n, rule, name) => {
    const along = readOf(typeOf(rule.var)) === 'along';
    const sorted = (map) => (along ? [...map].sort((a, b) => a[0] - b[0]) : map);
    const write = (next) => set(changed(n, { ...rules[n], map: sorted(next) }));
    const change = (line, k, x) => {
      line[k] = x;
      write(rules[n].map);
    };
    const map = sorted(rule.map);
    const rows = map.map((line, k) => {
      const id = `${prefix}-rule-at-${n}-${k}`;
      const from = along ? numberControl(id, line[0], (x) => (x === null ? again() : change(line, 0, x)), again) : textInput(id, line[0], (x) => change(line, 0, x));
      from.setAttribute('aria-label', name);
      if (!along) from.placeholder = '(vide)';
      return h('div', { class: 'insp-zone' }, from, worth(n, k, rule, line[1], (x) => change(line, 1, x)),
        cross(`${prefix}-rule-less-${n}-${k}`, 'Retirer cette ligne', () => write(rules[n].map.filter((x) => x !== line))));
    });
    // Une ligne de plus : plus loin que la dernière, d'autant que celle-ci l'est de la précédente.
    const more = () => {
      const lines = sorted(rules[n].map);
      const last = lines[lines.length - 1];
      const step = lines.length > 1 ? last[0] - lines[lines.length - 2][0] : 100;
      const at = !along ? '' : last ? Number((last[0] + (step || 100)).toPrecision(6)) : 0;
      const first = isShift(rule.key) ? 0 : isNumeric(rule.key) ? now(rule.key) ?? 0 : null;
      write([...lines, [at, last ? last[1] : first]]);
    };
    return [
      map.length ? h('div', { class: 'insp-zone insp-zone-head' }, h('span', {}, name), h('span', {}, nameOf(rule.key)), h('span', {})) : null, rows,
      listTools(barGroup('Ajouter', barButton(`${prefix}-rule-more-${n}`, 'Ligne', { icon: 'add', text: true, off: map.length >= MOST_LINES, title: 'une valeur de plus', onclick: more }))),
    ];
  };

  const cards = rules.map((rule, n) => {
    const type = typeOf(rule.var);
    const v = known.find((x) => x.id === rule.var);
    const waited = rule.var ? '' : waits(rule);
    const lost = rule.var && !v;
    const list = [[waited ? '~' : '', waited ? `« ${waited} », à lier` : '(à choisir)'], ...known.map((x) => [x.id, x.said || x.name]), ...(lost ? [[rule.var, `${rule.var} (${code ? 'absent' : 'absente'})`]] : []),
      ...(create ? [['+', create.label]] : [])];
    const key = select(`${prefix}-rule-key-${n}`, rule.key, keys.map((k) => [k.id, nameOf(k.id)]), (k) => {
      const was = rules[n];
      set(changed(n, { ...was, key: k, map: sortOf(k) === sortOf(was.key) ? was.map : startOf(k, typeOf(was.var), now(k)) }));
    });
    const from = select(`${prefix}-rule-var-${n}`, rule.var || (waited ? '~' : ''), list, (id) => { if (id !== '~') follow(n, id); });
    key.setAttribute('aria-label', 'Réglage');
    from.setAttribute('aria-label', code ? 'Selon l\'élément' : 'Selon la variable');
    const values = type === 'bool' ? [[false, 'non'], [true, 'oui']] : isEnum(type || '') ? (enumValues(type) || []).map((x) => [x.id, x.name]) : null;
    return h('div', { class: 'insp-rule', role: 'group', 'data-key': `${prefix}-rule-${n}`, 'aria-label': `${nameOf(rule.key)} selon ${v?.name || waited || '…'}` },
      h('div', { class: 'insp-rule-head' }, key, h('span', {}, 'selon'), from,
        cross(`${prefix}-rule-del-${n}`, 'Retirer cette règle', () => set(written(rules.filter((_, k) => k !== n))))),
      !type ? null : values ? exactRows(n, rule, values) : freeRows(n, rule, v.name));
  });
  return [
    h('div', { class: 'insp-sub', 'data-key': `${prefix}-rules` }, 'Suit une valeur', ask(why(code), { label: 'Suit une valeur', topic: 'suit-une-valeur' })),
    cards,
    listTools(barGroup('Ajouter', barButton(`${prefix}-rule-add`, 'Règle', {
      icon: 'add', text: true, off: rules.length >= MOST_RULES, title: `un réglage de plus qui change avec ${code ? 'la valeur d\'un élément' : 'une variable'}`, onclick: add,
    }))),
  ];
}
