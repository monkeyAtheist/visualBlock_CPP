// blockfields.js — la fiche d'un bloc du catalogue : ce qui s'écrit de ses entrées tant que rien n'y est câblé (« edit »), et la
// commande qui convient à chacun de ses réglages (« params »). Ce que le catalogue en dit : docs/architecture.md § 4.

import { h, s } from './util.js';
import { field, fieldGroup, gallery, select, textInput, valueField } from './fields.js';
import { splitType, isRealBase, parseValue, valueHint, valueText } from './types.js';
import { natureLogo } from './dialogbox.js';

const capital = (text) => text.replace(/^./, (c) => c.toUpperCase());

// La valeur d'une liste de choix (0.30), dans le type de son réglage : la liste ne rend que du texte.
const choiceValue = (type, text) => (isRealBase(type) ? Number(text) : type === 'bool' ? text === 'true' : text);

// Un nombre qui peut manquer : un champ vide.
function maybeNumber(key, type, value, commit, redraw) {
  return textInput(key, value === null || value === undefined ? '' : valueText(type, value), (text) => {
    if (!text.trim()) commit(null);
    else {
      const read = parseValue(type, text);
      if (read.ok) commit(read.value);
      else redraw();
    }
  });
}

// Les entrées qui s'écrivent dans la fiche, dans l'ordre du bloc. wired(id) : un fil y arrive — il décide seul, et la ligne le dit.
// set(id, valeur) : la valeur écrite ; redraw() : la saisie ne convient pas, la fiche se redessine.
export function inputFields(def, props, { wired, set, redraw }) {
  const out = [];
  for (const pin of def.inputs || []) {
    if (!pin.edit) continue;
    const name = capital(pin.name);
    if (wired(pin.id)) {
      out.push(field(name, h('span', { class: 'insp-static', 'data-key': pin.id }, 'Donné par un fil'), 'Sans fil, il s\'écrit ici.'));
      continue;
    }
    const value = props[pin.id] ?? pin.default;
    const commit = (v) => set(pin.id, v);
    // Ce qui se dit d'une liste écrite plus haut (« of ») : lesquels de ses éléments, ou lequel.
    if (pin.of && !wired(pin.of)) {
      const items = props[pin.of] ?? def.inputs.find((p) => p.id === pin.of)?.default ?? [];
      if (!items.length) continue;
      if (splitType(pin.type).rank) {
        const on = items.map((_, k) => !!value[k]);
        out.push(fieldGroup(pin.id, name, pin.about || '', items.map((text, k) => h('label', { class: 'insp-check' },
          h('input', {
            type: 'checkbox', 'data-key': `${pin.id}-${k}`, checked: on[k],
            onchange: (e) => {
              on[k] = e.target.checked;
              commit(on.slice(0, on.lastIndexOf(true) + 1));
            },
          }), h('span', {}, text || `(${k + 1})`)))));
      } else {
        const list = [['-1', '(aucun)'], ...items.map((text, k) => [String(k), text || `(${k + 1})`])];
        if (!list.some(([v]) => v === String(value))) list.push([String(value), `${value} (absent)`]);
        out.push(field(name, select(pin.id, String(value), list, (v) => commit(Number(v))), pin.about));
      }
      continue;
    }
    const { base, rank } = splitType(pin.type);
    const words = base === 'string';
    out.push(field(name, words && pin.line ? textInput(pin.id, String(value ?? ''), commit)
      : words && rank ? textInput(pin.id, valueText(pin.type, value), (text) => commit(parseValue(pin.type, text.replace(/\s+$/, '')).value), true)
        : !rank && isRealBase(pin.type) && pin.default === null ? maybeNumber(pin.id, pin.type, value, commit, redraw)
          : valueField(pin.id, pin.type, value, commit, redraw), pin.about || valueHint(pin.type)));
  }
  return out;
}

// Un réglage qui a une commande à lui : une liste de choix (0.30), la nature d'une popup, un texte d'une ligne. null : celle de son type.
export function paramControl(param, value, commit) {
  if (param.draw === 'nature') {
    const plain = () => s('svg', { viewBox: '0 0 24 24', width: 20, height: 20 }, s('rect', { x: 2.5, y: 5, width: 19, height: 14, rx: 2, 'stroke-width': 1.6 }));
    const logos = gallery(param.id, value, param.choices.map(([v, label]) => [v, label, natureLogo(v) || plain()]), commit);
    logos.classList.add('broad');   // tous sur une ligne, sous leur nom
    return logos;
  }
  if (param.choices) {
    // Leurs libellés ; une valeur venue d'ailleurs reste visible.
    const options = param.choices.map(([v, label]) => [String(v), label]);
    if (!options.some(([v]) => v === String(value))) options.push([String(value), String(value)]);
    return select(param.id, String(value), options, (v) => commit(choiceValue(param.type, v)));
  }
  return param.line ? textInput(param.id, String(value ?? ''), commit) : null;
}
