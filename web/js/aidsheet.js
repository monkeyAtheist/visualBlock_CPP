// aidsheet.js — la fiche d'un convertisseur, à droite d'un fichier de code : une couleur, un nombre, des caractères. Le calcul
// est à converters.js ; l'explorateur (libraries.js) les range avec les bibliothèques, et libsheet.js ouvre leur fiche.
//
// On y entre par ce que le curseur désigne : la couleur, le nombre écrits là, le texte choisi. Ce qu'on y insère en prend la
// place ; ailleurs, il va au curseur.

import { h, put, clamp } from './util.js';
import { on, activePage, projectInfo } from './store.js';
import { field, select } from './fields.js';
import { icon } from './icons.js';
import { copyText, toast } from './dialogs.js';
import { textAt } from './cpp.js';
import { reachedHeaders, speaksC } from './codeindex.js';
import { includeLine, missingHeaders, withIncludes } from './libcall.js';
import {
  COLOR_FORMATS, readColor, writeColor, colorAt, readNumber, bitsShown, bitsFor, bitText, numberForms, numberAt,
  ENCODINGS, VALUE_FORMATS, SEPARATORS, valuesOf, textOf, writeValues, cString, readValues, characterTable, searchCharacters,
} from './converters.js';

export const CONVERTERS = [
  { id: 'color', name: 'Couleur', what: 'Une couleur choisie à la palette ou écrite de n\'importe quelle façon, rendue dans douze écritures.' },
  { id: 'number', name: 'Nombre', what: 'Un nombre ou un calcul, en décimal, hexadécimal, binaire, octal, octets ; ses bits se cliquent.' },
  { id: 'chars', name: 'Caractères', what: 'Un texte et les valeurs de ses caractères, dans les deux sens ; la table ASCII.' },
].map((c) => ({ ...c, kind: 'converter', path: ['Convertisseurs'] }));

// Ce qu'on y a mis reste, d'un fichier à l'autre, le temps de la session ; tel qu'on l'a tapé, même ce qui ne se lit pas encore :
// une analyse qui finit, un fichier qu'on enregistre redessinent la fiche. « typed » : les valeurs des caractères écrites à la main ;
// null, ce sont celles du texte.
const color = { r: 47, g: 111, b: 222, a: 255, format: '#', text: '#2F6FDE' };
const number = { text: '0', bits: 32, signed: false };
const chars = { text: '', typed: null, encoding: 'utf8', format: 'hex', separator: ', ', find: '', more: false };

const PRESETS = ['#000000', '#FFFFFF', '#808080', '#C0C0C0', '#FF0000', '#800000', '#FFA500', '#FFFF00', '#00FF00', '#008000', '#00FFFF', '#008080', '#0000FF', '#000080', '#FF00FF', '#663399'];
const RECENT = 'filaire.couleurs';
const recent = (() => {
  try {
    return JSON.parse(localStorage.getItem(RECENT) || '[]').filter((c) => readColor(c)).slice(0, 8);
  } catch {
    return [];
  }
})();

// --- Entre la fiche et le texte -----------------------------------------------------------------------------

const chosen = (page) => page.view.code.text().slice(page.view.input.selectionStart, page.view.input.selectionEnd);

// Ce que le curseur désigne pour ce convertisseur : { from, to, … } ; null, rien.
function pointed(id, page) {
  const { code, input } = page.view;
  if (input.selectionStart !== input.selectionEnd || id === 'chars') return null;
  return (id === 'color' ? colorAt : numberAt)(code.text(), input.selectionStart);
}

// La couleur, le nombre écrits au curseur, pour ses menus : { id, text }. Une couleur l'emporte sur un nombre.
export function valueHere(page) {
  if (chosen(page)) return null;
  const found = pointed('color', page);
  if (found) return { id: found.sure ? 'color' : 'number', text: page.view.code.text().slice(found.from, found.to), both: !found.sure };
  const n = pointed('number', page);
  return n && { id: 'number', text: n.text };
}

function takeColor(found) {
  Object.assign(color, found, { text: writeColor(found, '#') });
}

// Reprend dans la fiche ce que le curseur désigne, quand on l'ouvre.
export function readHere(id, page) {
  if (!page?.view) return;
  const picked = chosen(page);
  if (id === 'color') {
    const found = picked ? readColor(picked) : pointed(id, page)?.color;
    if (found) takeColor(found);
  } else if (id === 'number') {
    const text = picked ? picked.trim() : pointed(id, page)?.text;
    if (!text || readNumber(text).value === undefined) return;
    Object.assign(number, { text, bits: bitsShown(text), signed: /^-/.test(text) });
  } else if (picked) {
    const values = /^[\s{]*(?:0[xXbB]|\d|'|"|L")/.test(picked) ? readValues(picked, chars.encoding) : null;
    chars.text = (values && textOf(values, chars.encoding)) ?? picked;
    chars.typed = null;
  }
}

// Écrit dans le fichier : à la place de ce que le curseur désigne, ou au curseur.
function write(page, id, text, headers = []) {
  const { code, input } = page.view;
  const at = pointed(id, page) || { from: input.selectionStart, to: input.selectionEnd };
  const missing = missingHeaders(code.text(), headers, reachedHeaders(page).names);
  input.focus({ preventScroll: true });
  code.edits(withIncludes(code.text(), { from: at.from, to: at.to, text }, missing));
  if (missing.length) toast(`Ajouté aussi : ${missing.map(includeLine).join(', ')}`);
}

// Dit, à mesure que le curseur bouge, ce qu'un clic remplacera.
let aim = null;
on('file-caret', ({ page }) => page === activePage() && aim?.());

const button = (key, label, onclick, primary = false) => h('button', { type: 'button', class: 'btn' + (primary ? ' primary' : ''), 'data-key': key, onclick }, label);
const copyButton = (key, label, text) => h('button', { type: 'button', class: 'tb ic', 'data-key': key, title: 'Copier', 'aria-label': `Copier : ${label}`, onclick: () => copyText(text()) }, icon('copy', 13));

const line = (key, value, { rows = 0, placeholder = '' } = {}) => {
  const el = h(rows ? 'textarea' : 'input', { class: 'field bib-code', 'data-key': key, spellcheck: 'false', autocomplete: 'off', rows: rows || null, placeholder: placeholder || null });
  if (!rows) el.type = 'text';
  el.value = value;
  return el;
};

const say = (el, text, warn = false) => {
  el.textContent = text;
  el.hidden = !text;
  el.classList.toggle('warn', warn);
};

// Une grille de petits boutons : un seul arrêt de Tab, les flèches vont de l'un à l'autre. Rend ce qui est à refaire quand ses
// boutons ont changé. Chacun a sa clé (data-key) : la fiche redessinée lui rend la main.
function arrows(grid, columns) {
  const all = () => [...grid.querySelectorAll('button')];
  const only = (stop) => all().forEach((b) => {
    b.tabIndex = b === stop ? 0 : -1;
  });
  grid.addEventListener('focusin', (e) => only(e.target));
  grid.addEventListener('keydown', (e) => {
    const list = all();
    const by = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -columns(), ArrowDown: columns() }[e.key];
    const next = by && list.includes(e.target) && list[list.indexOf(e.target) + by];
    if (!next || e.ctrlKey || e.altKey || e.metaKey) return;
    e.preventDefault();
    next.focus();
  });
  return () => only(all()[0]);
}

// --- Une couleur ------------------------------------------------------------------------------------------------

const CLEAR = ['#', '0xa', 'rgba', 'list4', 'brace', 'float', 'QColor'];      // les écritures qui portent une opacité

function colorSheet(root, page) {
  const text = line('aid-color', color.text);
  const pick = h('input', { type: 'color', class: 'insp-swatch', 'data-key': 'aid-color-pick', title: 'Choisir la couleur dans une palette', 'aria-label': 'Choisir la couleur dans une palette' });
  const range = h('input', { type: 'range', min: '0', max: '100', step: '1', 'data-key': 'aid-alpha', 'aria-label': 'Opacité' });
  const percent = h('span', { class: 'aid-percent' });
  const bad = h('div', { class: 'insp-hint', 'data-key': 'aid-color-bad', role: 'status' });
  const preview = h('pre', { class: 'insp-code', 'data-key': 'aid-preview' });
  const adds = h('div', { class: 'insp-hint', 'data-key': 'aid-adds' });
  const target = h('div', { class: 'insp-hint', 'data-key': 'aid-aim' });
  const insert = button('aid-insert', 'Insérer', () => {
    keep();
    write(page, 'color', result(), headers());
  }, true);
  const headers = () => {
    const name = COLOR_FORMATS.find(([id]) => id === color.format)?.[2];
    return name ? [{ name, quoted: false }] : [];
  };
  const result = () => writeColor(color, color.format);
  // De quoi la retrouver la prochaine fois.
  const keep = () => {
    const now = writeColor(color, '#');
    if (PRESETS.includes(now)) return;
    recent.splice(0, recent.length, now, ...recent.filter((c) => c !== now).slice(0, 7));
    localStorage.setItem(RECENT, JSON.stringify(recent));
    swatches();
  };
  const redraw = (typed = false) => {
    if (!typed) text.value = color.text = writeColor(color, '#');
    pick.value = writeColor({ ...color, a: 255 }, '#').toLowerCase();
    range.value = String(Math.round(color.a * 100 / 255));
    percent.textContent = `${range.value} %`;
    preview.textContent = result();
    const missing = missingHeaders(page.view.code.text(), headers(), reachedHeaders(page).names);
    say(adds, [missing.length ? `Ajoute ${missing.map(includeLine).join(', ')}.` : '', color.a < 255 && !CLEAR.includes(color.format) ? 'Cette écriture ne dit pas l\'opacité.' : ''].filter(Boolean).join(' '));
  };
  const reading = () => {
    const found = readColor(text.value);
    say(bad, found || !text.value.trim() ? '' : 'Ce n\'est pas une couleur : #FF8800, 0xFF8800, 255, 136, 0…', true);
    return found;
  };
  text.addEventListener('input', () => {
    color.text = text.value;
    const found = reading();
    if (!found) return;
    Object.assign(color, { r: found.r, g: found.g, b: found.b, a: found.a });
    redraw(true);
  });
  pick.addEventListener('input', () => {
    const { r, g, b } = readColor(pick.value);
    Object.assign(color, { r, g, b });
    say(bad, '');
    redraw();
  });
  range.addEventListener('input', () => {
    color.a = clamp(Math.round(Number(range.value) * 255 / 100), 0, 255);
    redraw();
  });
  const list = h('div', { class: 'aid-swatches', role: 'group', 'aria-label': 'Couleurs toutes prêtes' });
  const drawn = arrows(list, () => 8);
  function swatches() {
    list.replaceChildren(...[...PRESETS, ...recent].map((c, k) => h('button', {
      type: 'button', 'data-key': `aid-swatch-${k}`, title: c, 'aria-label': c, style: { background: c },
      onclick: () => {
        const { r, g, b, a } = readColor(c);
        Object.assign(color, { r, g, b, a });
        say(bad, '');
        redraw();
      },
    })));
    drawn();
  }
  swatches();
  aim = () => {
    const here = pointed('color', page);
    insert.textContent = here || chosen(page) ? 'Remplacer' : 'Insérer';
    say(target, here ? `Remplace ${page.view.code.text().slice(here.from, here.to)}.` : '');
  };
  reading();
  put(root,
    field('Couleur', h('span', { class: 'insp-color' }, text, pick), 'Écrite comme vous voulez : #FF8800, 0xFF8800, RGB(255, 136, 0), 255, 136, 0, ou des flottants de 0 à 1.'),
    bad,
    field('Opacité', h('span', { class: 'aid-range' }, range, percent)),
    list,
    h('h3', { class: 'insp-sub' }, 'Insérer'),
    field('Écriture', select('aid-format', color.format, COLOR_FORMATS, (v) => {
      color.format = v;
      redraw(true);
    })),
    preview, adds, target,
    h('div', { class: 'insp-actions' }, insert, button('aid-copy', 'Copier', () => {
      keep();
      copyText(result());
    })));
  redraw(true);
  aim();
}

// --- Un nombre --------------------------------------------------------------------------------------------------------

const yearOf = (standard) => Number(/\d+$/.exec(standard || 'c++17')?.[0]);

function numberSheet(root, page) {
  // Un trait entre les chiffres d'un binaire (0b1010'0101) se lit depuis le C++14.
  const marks = !speaksC(page) && ![98, 3, 11].includes(yearOf(projectInfo(page.project)?.standard));
  const text = line('aid-number', number.text, { placeholder: '0xF0 | 3' });
  const bad = h('div', { class: 'insp-hint', 'data-key': 'aid-number-bad', role: 'status' });
  const grid = h('div', { class: 'aid-bits', role: 'group', 'aria-label': 'Les bits, le plus fort d\'abord' });
  const forms = h('div', { class: 'aid-forms', 'data-key': 'aid-forms' });
  const target = h('div', { class: 'insp-hint', 'data-key': 'aid-aim' });
  const signed = h('input', { type: 'checkbox', 'data-key': 'aid-signed' });
  signed.checked = number.signed;
  let value = 0n;
  const redraw = () => {
    const read = readNumber(number.text, number.bits);
    if (read.value === undefined) {
      say(bad, read.error, true);
      if (read.error) return;
    }
    value = read.value ?? 0n;
    const need = bitsFor(value);
    const kept = BigInt.asUintN(number.bits, value);
    say(bad, need && need <= number.bits ? '' : `Ne tient pas sur ${number.bits} bits : il en reste ${number.signed ? BigInt.asIntN(number.bits, value) : kept}.`, true);
    drawBits(kept);
    forms.replaceChildren(...numberForms(value, { bits: number.bits, signed: number.signed, marks }).map((f) => h('div', { class: 'aid-form', 'data-key': `aid-form-${f.id}` },
      h('button', { type: 'button', class: 'aid-value', 'data-key': `aid-put-${f.id}`, onclick: () => write(page, 'number', f.text) }, h('span', { class: 'aid-label' }, f.label), h('code', {}, breakable(f.text))),
      copyButton(`aid-copy-${f.id}`, f.label, () => f.text))));
  };
  // Les bits, seize par rangée, de quatre en quatre ; un clic en change un.
  let drawnBits = 0;
  const drawn = arrows(grid, () => 16);
  const drawBits = (now) => {
    if (drawnBits !== number.bits) {
      drawnBits = number.bits;
      grid.replaceChildren(...Array.from({ length: number.bits }, (_, k) => {
        const rank = number.bits - 1 - k;
        return h('button', {
          type: 'button', class: rank % 4 === 0 ? 'edge' : null, 'data-key': `aid-bit-${rank}`, title: `Bit ${rank} : ${1n << BigInt(rank)}`, 'aria-label': `Bit ${rank}`,
          onclick: () => {
            const next = BigInt.asUintN(number.bits, value) ^ (1n << BigInt(rank));
            number.text = text.value = '0x' + next.toString(16).toUpperCase().padStart(number.bits / 4, '0');
            redraw();
          },
        });
      }));
      drawn();
    }
    const bits = bitText(now, number.bits);
    [...grid.children].forEach((b, k) => {
      b.textContent = bits[k];
      b.setAttribute('aria-pressed', String(bits[k] === '1'));
    });
  };
  text.addEventListener('input', () => {
    number.text = text.value;
    redraw();
  });
  signed.addEventListener('change', () => {
    number.signed = signed.checked;
    redraw();
  });
  aim = () => {
    const here = pointed('number', page);
    say(target, here ? `Un clic remplace ${here.text}.` : chosen(page) ? 'Un clic remplace la sélection.' : 'Un clic l\'insère au curseur.');
  };
  put(root,
    field('Valeur', text, 'Un nombre, ou un calcul : 0xF0 | 3, 1 << 5, ~0x0F, (40 + 2) * 10, \'A\' + 1. Aussi 41h, 1010b, 3.14 (ses bits), rol(x, 3), ror(x, 3) et gray(x), l\'inverse du code Gray.'),
    bad,
    field('Taille', select('aid-bits', String(number.bits), [8, 16, 32, 64].map((n) => [String(n), `${n} bits`]), (v) => {
      number.bits = Number(v);
      redraw();
    })),
    field('Signé', h('span', { class: 'insp-check' }, signed), 'Lit son bit de poids fort comme un signe : 0xFF sur 8 bits vaut -1.'),
    grid,
    h('h3', { class: 'insp-sub' }, 'Écritures'), target, forms);
  drawBits(0n);
  redraw();
  aim();
}

// Un long nombre va à la ligne entre ses groupes.
const breakable = (text) => text.split(/(?<=[,'] ?)(?! )/).flatMap((part, k) => (k ? [h('wbr'), part] : [part]));

// --- Des caractères --------------------------------------------------------------------------------------------------------

function charsSheet(root, page) {
  const text = line('aid-text', chars.text, { rows: 2 });
  const values = line('aid-values', '', { rows: 3 });
  const bad = h('div', { class: 'insp-hint', 'data-key': 'aid-chars-bad', role: 'status' });
  const encodingName = () => ENCODINGS.find(([id]) => id === chars.encoding)[1].replace(/^Octets en /, '');
  const written = () => {
    if (chars.format === 'string') return chars.text ? cString(chars.text, chars.encoding) : '';
    const list = valuesOf(chars.text, chars.encoding);
    return list && writeValues(list, chars.format, chars.separator);
  };
  const separator = field('Entre elles', select('aid-separator', chars.separator, SEPARATORS, (v) => {
    chars.separator = v;
    redraw();
  }));
  const insert = button('aid-insert', 'Insérer', () => write(page, 'chars', written() || ''), true);
  const redraw = (typed = false) => {
    const now = written();
    if (!typed) {
      chars.typed = null;
      values.value = now ?? '';
    }
    say(bad, now === null ? `Un de ces caractères n'existe pas en ${encodingName()}.` : '', true);
    separator.hidden = chars.format === 'string';
    insert.disabled = !now;
  };
  text.addEventListener('input', () => {
    chars.text = text.value;
    redraw();
  });
  const reading = () => {
    chars.typed = values.value;
    const list = readValues(values.value, chars.encoding);
    const said = list && textOf(list, chars.encoding);
    if (typeof said !== 'string') {
      say(bad, list ? `Ces valeurs n'écrivent pas un texte en ${encodingName()}.` : 'Ces valeurs ne se lisent pas : 0x41, 65, 0b1000001, \'A\', ou une chaîne entre guillemets.', true);
      return;
    }
    chars.text = text.value = said;
    redraw(true);
  };
  values.addEventListener('input', reading);

  // La table : on y clique un caractère pour l'écrire, entre ses apostrophes, ou nu dans une chaîne.
  const find = h('input', { type: 'search', class: 'field', 'data-key': 'aid-find', value: chars.find, placeholder: 'Rechercher un caractère', 'aria-label': 'Rechercher un caractère', title: 'Lui-même, son nom, son code : A, tabulation, 65, 0x41', spellcheck: 'false', autocomplete: 'off' });
  const more = h('input', { type: 'checkbox', 'data-key': 'aid-more' });
  more.checked = chars.more;
  const table = h('div', { class: 'aid-table' });
  const facts = h('div', { class: 'aid-facts', 'data-key': 'aid-facts' });
  const put1 = (row) => {
    const { code, input } = page.view;
    const at = input.selectionStart;
    const inside = textAt(code.reading().tokens, at)?.type === 'string';
    write(page, 'chars', !inside ? row.text : row.code > 126 ? row.shown || row.text.slice(1, -1) : row.text === "'\\''" ? "'" : row.shown === '"' ? '\\"' : row.text.slice(1, -1));
  };
  const cell = (row, wide) => h('button', {
    type: 'button', class: wide ? 'wide' : null, 'data-key': `aid-char-${row.dec}`, title: [row.name, row.dec, row.hex, row.text].filter(Boolean).join(' · '), 'aria-label': [row.shown || row.name, row.dec].join(', '),
    onclick: () => put1(row), onpointerenter: () => tell(row), onfocus: () => tell(row),
  }, wide ? [h('code', {}, row.shown || '·'), h('span', { class: 'aid-label' }, row.name), h('code', {}, row.dec), h('code', {}, row.hex)] : row.shown || h('span', { class: 'aid-control' }, row.hex.slice(2)));
  const tell = (row) => facts.replaceChildren(h('code', {}, row.text), h('code', {}, row.dec), h('code', {}, row.hex), h('span', {}, row.name));
  const drawn = arrows(table, () => (chars.find.trim() ? 1 : 12));
  const drawTable = () => {
    const rows = characterTable(chars.more);
    const kept = searchCharacters(rows, chars.find);
    const wide = !!chars.find.trim();
    table.className = 'aid-table' + (wide ? ' found' : '');
    table.replaceChildren(...(kept.length ? kept.map((r) => cell(r, wide)) : [h('div', { class: 'insp-hint' }, 'Aucun caractère de ce nom.')]));
    facts.hidden = wide;
    drawn();
  };
  tell({ text: '\'A\'', dec: '65', hex: '0x41', name: '' });
  find.addEventListener('input', () => {
    chars.find = find.value;
    drawTable();
  });
  more.addEventListener('change', () => {
    chars.more = more.checked;
    drawTable();
  });
  aim = () => {
    insert.textContent = chosen(page) ? 'Remplacer' : 'Insérer';
  };
  put(root,
    field('Texte', text),
    field('Ses valeurs', values, 'Se corrigent aussi : des valeurs écrites ici donnent le texte.'),
    bad,
    field('Codage', select('aid-encoding', chars.encoding, ENCODINGS, (v) => {
      chars.encoding = v;
      redraw();
    })),
    field('Écriture', select('aid-values-format', chars.format, VALUE_FORMATS, (v) => {
      chars.format = v;
      redraw();
    })),
    separator,
    h('div', { class: 'insp-actions' }, insert, button('aid-copy', 'Copier', () => copyText(written() || ''))),
    h('h3', { class: 'insp-sub' }, 'Table'),
    h('div', { class: 'sym-find' }, find), table, facts,
    field('Au-delà de 127', h('span', { class: 'insp-check' }, more), 'Les caractères de 128 à 255 en Windows-1252 ; en UTF-8, ils s\'écrivent sur plusieurs octets.'));
  const typed = chars.typed;
  redraw();
  if (typed !== null) {
    values.value = typed;
    reading();
  }
  drawTable();
  aim();
}

export function renderConverter(root, page, entry) {
  aim = null;
  root.append(h('div', { class: 'insp-kind', title: entry.what }, 'Convertisseur'));
  ({ color: colorSheet, number: numberSheet, chars: charsSheet })[entry.id](root, page);
}
