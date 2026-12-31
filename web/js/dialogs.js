// dialogs.js — messages brefs, menus contextuels et leurs sous-menus, liste des variables, boîtes de dialogue.
// Le menu de pose, ouvert par un clic droit sur la feuille, est dans pose.js.

import { h } from './util.js';
import { icon } from './icons.js';
import { typeClass, typeLabel } from './types.js';

const overlays = () => document.getElementById('overlays');

// ---------------------------------------------------------------------------------------------
// Messages brefs
// ---------------------------------------------------------------------------------------------

export function toast(message, kind = 'info', ms) {
  const el = h('div', { class: 'toast ' + kind, role: kind === 'info' ? 'status' : 'alert' }, message);
  document.getElementById('toasts').append(el);
  setTimeout(() => el.remove(), ms ?? (kind === 'error' ? 8000 : 2600));
}

// ---------------------------------------------------------------------------------------------
// Menus
// ---------------------------------------------------------------------------------------------

let closeCurrent = null;

export function closeMenu() {
  if (closeCurrent) closeCurrent();
}

// Un menu, une liste ou la bulle d'un « ? » est ouvert, ou ce qu'un champ de code propose (editor.js) : Échap est pour lui, pas
// pour la fenêtre qui est dessous.
export const overlayOpen = () => !!closeCurrent || !!document.querySelector('.cf-complete, .cf-sig');

// Pose un menu ou une liste à l'écran, près du point demandé et sans sortir de la fenêtre.
export function placeOverlay(el, x, y) {
  overlays().append(el);
  const r = el.getBoundingClientRect();
  el.style.left = Math.max(4, Math.min(x, window.innerWidth - r.width - 8)) + 'px';
  el.style.top = Math.max(4, Math.min(y, window.innerHeight - r.height - 8)) + 'px';
}

// Le ferme au premier appui ailleurs, à Échap, ou quand la fenêtre perd la main.
// opts.onEscape : appelé d'abord sur Échap ; s'il rend vrai, il a fait un pas en arrière et le menu reste.
// opts.anchor : ce qui a ouvert le menu et sait le refermer (le titre d'une barre de menus) ; un appui dessus lui est laissé.
export function installOverlay(el, opts = {}) {
  const onDown = (e) => {
    if (!el.contains(e.target) && !opts.anchor?.contains(e.target)) close();
  };
  const onKey = (e) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      if (opts.onEscape?.()) {
        e.preventDefault();
        return;
      }
      close();
    }
  };
  const close = () => {
    el.remove();
    document.removeEventListener('pointerdown', onDown, true);
    document.removeEventListener('keydown', onKey, true);
    window.removeEventListener('blur', close);
    if (closeCurrent === close) closeCurrent = null;
    opts.onClose?.();
  };
  // Différé : l'événement qui ouvre le menu ne doit pas le refermer aussitôt.
  setTimeout(() => document.addEventListener('pointerdown', onDown, true), 0);
  document.addEventListener('keydown', onKey, true);
  window.addEventListener('blur', close);
  // Un clic droit sur le menu lui-même n'ouvre pas, par-dessus, celui du navigateur.
  el.addEventListener('contextmenu', (e) => e.preventDefault());
  closeCurrent = close;
}

// items : { label, action, disabled, danger, hint, key, title, checked }, '-' pour un séparateur, { head } pour le titre
// d'un groupe d'entrées, ou { label, items } pour un sous-menu : il s'ouvre au survol, au clic ou par
// la flèche droite, et se referme par la flèche gauche. Dès qu'une entrée porte « checked » (vrai ou faux), toutes
// celles de son menu réservent la place d'une coche, à gauche.
// opts : { className } une classe de plus pour le menu ; { onClose } appelé quand il se ferme, quelle qu'en soit la
// raison ; { onKey(e) } voit passer les touches que le menu ne prend pas (les flèches de côté d'une barre de menus) ;
// { above } le menu se pose au-dessus du point demandé, et non dessous (celui d'un bouton de la barre d'état) ;
// { anchor } ce qui l'a ouvert et sait le refermer : voir installOverlay.
export function showMenu(x, y, items, opts = {}) {
  closeMenu();
  const menu = buildMenu(items, null);
  if (opts.className) menu.classList.add(opts.className);
  if (opts.onKey) menu.addEventListener('keydown', opts.onKey);
  placeOverlay(menu, x, y);
  if (opts.above) menu.style.top = Math.max(4, y - menu.getBoundingClientRect().height) + 'px';
  installOverlay(menu, { onClose: opts.onClose, anchor: opts.anchor });
  menu.querySelector(':scope > button:not([disabled])')?.focus();
  return menu;
}

function buildMenu(items, parent) {
  const menu = h('div', { class: 'menu' + (parent ? ' sub' : ''), role: 'menu' });
  const marks = items.some((it) => it && typeof it === 'object' && 'checked' in it);
  // La coche est dessinée par la feuille de style : le texte d'une entrée reste son libellé, sans rien devant.
  const mark = (it) => (marks ? h('span', { class: 'menu-mark' + (it.checked ? ' on' : ''), 'aria-hidden': 'true' }) : it.icon ? icon(it.icon) : null);
  let sub = null;         // sous-menu ouvert : { button, el }
  let closing = 0;
  const closeSub = () => {
    clearTimeout(closing);
    if (!sub) return;
    sub.el.remove();
    sub.button.setAttribute('aria-expanded', 'false');
    sub = null;
  };
  // Le pointeur qui va vers le sous-menu survole au passage les entrées voisines : on ne le referme
  // que s'il s'y attarde.
  const closeSoon = () => {
    clearTimeout(closing);
    if (sub) closing = setTimeout(closeSub, 260);
  };

  for (const it of items) {
    if (!it) continue;
    if (it === '-') {
      menu.append(h('div', { class: 'menu-sep' }));
      continue;
    }
    if (it.head) {
      menu.append(h('div', { class: 'menu-head' }, it.head));
      continue;
    }
    if (it.items) {
      const button = h('button', {
        class: 'menu-item has-sub', role: 'menuitem', 'aria-haspopup': 'true', 'aria-expanded': 'false',
        disabled: it.disabled ? true : null,
        'data-key': it.key || null,
      }, mark(it), h('span', {}, it.label), h('span', { class: 'menu-hint' }, '▸'));
      const open = (focus) => {
        clearTimeout(closing);
        if (sub?.button !== button) {
          closeSub();
          const el = buildMenu(it.items, {
            close: () => {
              closeSub();
              button.focus();
            },
          });
          el.addEventListener('pointerenter', () => clearTimeout(closing));
          // Une longue liste (les projets d'un workspace) défile dans la hauteur de la fenêtre. Un sous-menu qui en ouvre
          // d'autres ne le peut pas : ils seraient coupés à son bord.
          if (!it.items.some((x) => x && x.items)) el.classList.add('leaf');
          menu.append(el);
          // À droite de son entrée ; à gauche si la place manque ; remonté s'il dépasserait le bas.
          el.style.top = (button.offsetTop - 5) + 'px';
          if (el.getBoundingClientRect().right > window.innerWidth - 8) el.classList.add('left');
          const over = el.getBoundingClientRect().bottom - (window.innerHeight - 8);
          if (over > 0) el.style.top = (button.offsetTop - 5 - over) + 'px';
          sub = { button, el };
          button.setAttribute('aria-expanded', 'true');
        }
        if (focus) sub.el.querySelector(':scope > button:not([disabled])')?.focus();
      };
      button.addEventListener('click', () => open(true));
      button.addEventListener('pointerenter', () => open(false));
      button.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'Enter' || e.key === ' ') {
          open(true);
          e.preventDefault();
          e.stopPropagation();
        }
      });
      menu.append(button);
      continue;
    }
    menu.append(h('button', {
      class: 'menu-item' + (it.danger ? ' danger' : ''),
      role: 'checked' in it ? 'menuitemcheckbox' : 'menuitem',
      'aria-checked': 'checked' in it ? String(!!it.checked) : null,
      disabled: it.disabled ? true : null,
      'data-key': it.key || null,   // pour retrouver l'entrée (0.44)
      title: it.title || null,
      onclick: () => {
        closeMenu();
        it.action();
      },
      onpointerenter: closeSoon,
    }, mark(it), h('span', {}, it.label), it.hint ? h('span', { class: 'menu-hint' }, it.hint) : null));
  }

  // Les flèches parcourent les entrées ; la flèche gauche referme un sous-menu.
  menu.addEventListener('keydown', (e) => {
    if (e.target.parentElement !== menu) return;      // l'appui vient d'un sous-menu : c'est lui qui le traite
    const buttons = [...menu.querySelectorAll(':scope > button:not([disabled])')];
    const i = buttons.indexOf(e.target);
    if (e.key === 'ArrowDown') buttons[(i + 1) % buttons.length]?.focus();
    else if (e.key === 'ArrowUp') buttons[(i - 1 + buttons.length) % buttons.length]?.focus();
    else if (e.key === 'ArrowLeft' && parent) parent.close();
    else return;
    e.preventDefault();
    e.stopPropagation();
  });
  return menu;
}

const normalize = (str) => String(str).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// Choix de la variable d'un accès : son nom dans un champ, et dessous les variables qui existent déjà.
// Choisir une ligne fait de l'accès un accès à cette variable ; saisir un nom qui n'existe pas encore
// renomme la variable, ou en crée une.
//
// opts = {
//   current   : { id, name } de la variable de l'accès (null si elle est introuvable) ;
//   variables : [{ id, name, type, scope }] dans l'ordre d'affichage (type résolu) ;
//   scopes    : libellé de chaque portée ;
//   shared    : nombre d'autres accès à la variable courante ; fixed : elle ne se renomme pas d'ici (une globale) ;
//   onManage  : ouvre la page où les globales se déclarent ;
//   onPick(id), onRename(nom), onCreate(nom).
// }
export function showVariablePicker(x, y, opts) {
  closeMenu();
  const label = 'Nom de la variable';
  const input = h('input', { type: 'text', class: 'picker-input', spellcheck: 'false', autocomplete: 'off', 'aria-label': label, placeholder: label });
  input.value = opts.current?.name || '';
  const list = h('div', { class: 'picker-list', role: 'listbox' });
  const box = h('div', { class: 'menu picker var-picker' }, input, list);
  let rows = [];
  let index = 0;
  let typed = false;   // tant que rien n'est saisi, toutes les variables sont proposées

  const run = (row) => {
    closeMenu();
    row.action();
  };
  const render = () => {
    const text = input.value.trim();
    const query = typed ? normalize(text) : '';
    const exact = opts.variables.find((v) => v.name === text) || null;
    rows = opts.variables
      .filter((v) => !query || normalize(v.name).includes(query))
      .map((v) => ({ variable: v, action: () => v.id !== opts.current?.id && opts.onPick(v.id) }));
    // Un nom qui n'existe pas encore : ce qu'on peut en faire.
    const fresh = [];
    if (typed && text && !exact) {
      const create = { label: `Nouvelle variable « ${text} »`, sym: '+', action: () => opts.onCreate(text) };
      if (!opts.current || opts.fixed) fresh.push(create);
      else if (opts.shared > 0) {
        fresh.push(create, {
          label: `Renommer « ${opts.current.name} » en « ${text} »`, sym: '✎', hint: `${opts.shared + 1} accès`, action: () => opts.onRename(text),
        });
      } else fresh.push({ label: `Renommer en « ${text} »`, sym: '✎', action: () => opts.onRename(text) });
    }
    rows.push(...fresh);
    // Les globales ne se déclarent pas d'ici : la liste y mène.
    const manage = !typed && opts.onManage ? { label: 'Variables globales du projet…', sym: '⊕', action: opts.onManage } : null;
    if (manage) rows.push(manage);

    const wanted = !typed ? rows.findIndex((r) => r.variable?.id === opts.current?.id)
      : exact ? rows.findIndex((r) => r.variable === exact)
        : fresh.length ? rows.length - fresh.length : 0;
    if (index < 0) index = Math.max(0, wanted);
    index = Math.max(0, Math.min(index, rows.length - 1));

    list.replaceChildren();
    let group = null;
    rows.forEach((row, i) => {
      const v = row.variable;
      if (v) {
        const name = v.scope === 'global' ? 'Globales du projet' : 'Variables de ce VI';
        if (!query && name !== group) {
          group = name;
          list.append(h('div', { class: 'picker-group' }, group));
        }
      } else if ((row === fresh[0] && rows.length > fresh.length) || (row === manage && rows.length > 1)) {
        list.append(h('div', { class: 'menu-sep' }));
      }
      list.append(h('button', {
        class: 'menu-item' + (i === index ? ' active' : '') + (v && v.id === opts.current?.id ? ' current' : '') + (row === manage ? ' manage' : ''),
        role: 'option',
        tabindex: '-1',
        title: v ? `${v.name} : ${typeLabel(v.type)}, ${opts.scopes[v.const ? 'const' : v.scope]}` : null,
        onclick: () => run(row),
      },
      v ? h('span', { class: 'var-dot ' + typeClass(v.type) }) : h('span', { class: 'sym' }, row.sym),
      h('span', { class: 'var-name' }, v ? v.name : row.label),
      h('span', { class: 'menu-hint' }, v ? opts.scopes[v.const ? 'const' : v.scope] : (row.hint || ''))));
    });
    if (!rows.length) list.append(h('div', { class: 'picker-empty' }, 'Saisissez un nom pour cette variable.'));
    list.querySelector('.active')?.scrollIntoView({ block: 'nearest' });
  };

  input.addEventListener('input', () => {
    typed = true;
    index = -1;
    render();
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') {
      index = Math.min(rows.length - 1, index + 1);
      render();
      e.preventDefault();
    } else if (e.key === 'ArrowUp') {
      index = Math.max(0, index - 1);
      render();
      e.preventDefault();
    } else if (e.key === 'Enter') {
      if (rows[index]) run(rows[index]);
      else closeMenu();
      e.preventDefault();
    }
  });

  index = -1;
  render();
  placeOverlay(box, x, y);
  installOverlay(box);
  input.focus();
  input.select();
}

// Valeurs qu'attend l'entrée où une constante est câblée (0.14), sous la constante. Le champ montre sa
// valeur ; la liste, les valeurs attendues. Taper filtre la liste, et une valeur qui n'y est pas reste
// permise : la dernière ligne la propose. opts : { type, text, current, values: [{ value, label, text }],
// parse(text) → { ok, value }, onPick(value) }.
export function showValuePicker(x, y, opts) {
  closeMenu();
  const label = 'Valeur';
  const input = h('input', { type: 'text', class: 'picker-input', spellcheck: 'false', autocomplete: 'off', 'aria-label': label, placeholder: label });
  input.value = opts.text;
  const list = h('div', { class: 'picker-list', role: 'listbox' });
  const box = h('div', { class: 'menu picker value-picker' }, input, list);
  const same = (a, b) => typeof a === typeof b && a === b;
  let rows = [];
  let index = -1;
  let typed = false;   // tant que rien n'est saisi, toutes les valeurs sont proposées

  const run = (row) => {
    closeMenu();
    row.action();
  };
  const render = () => {
    const text = input.value;
    const query = typed ? normalize(text.trim()) : '';
    const parsed = opts.parse(text);
    const exact = parsed.ok ? opts.values.find((v) => same(v.value, parsed.value)) : null;
    rows = opts.values
      .filter((v) => !query || normalize(v.text).includes(query))
      .map((v) => ({ item: v, action: () => opts.onPick(v.value) }));
    const free = typed && parsed.ok && !exact
      ? { label: `Utiliser « ${text} »`, sym: '✎', hint: 'hors liste', action: () => opts.onPick(parsed.value) }
      : null;
    if (free) rows.push(free);
    // Ligne active : la valeur actuelle tant que rien n'est saisi (aucune si elle n'est pas dans la
    // liste : Entrée la garde), puis la valeur saisie, qu'elle soit dans la liste ou non.
    if (index < 0) {
      index = !typed ? rows.findIndex((r) => r.item && same(r.item.value, opts.current))
        : exact ? rows.findIndex((r) => r.item === exact)
          : free ? rows.length - 1 : -1;
    }
    index = Math.min(index, rows.length - 1);

    list.replaceChildren();
    if (!query && rows.some((r) => r.item)) list.append(h('div', { class: 'picker-group' }, 'Valeurs attendues'));
    rows.forEach((row, i) => {
      if (row === free && rows.length > 1) list.append(h('div', { class: 'menu-sep' }));
      const v = row.item;
      const isCurrent = !!v && same(v.value, opts.current);
      list.append(h('button', {
        class: 'menu-item' + (i === index ? ' active' : '') + (isCurrent ? ' current' : ''),
        role: 'option',
        tabindex: '-1',
        onclick: () => run(row),
      },
      v ? h('span', { class: 'var-dot ' + typeClass(opts.type) }) : h('span', { class: 'sym' }, row.sym),
      h('span', { class: 'var-name' }, v ? v.label : row.label),
      h('span', { class: 'menu-hint' }, v ? (isCurrent ? 'actuelle' : '') : row.hint)));
    });
    if (!rows.length) {
      list.append(h('div', { class: 'picker-empty' }, parsed.ok ? 'Aucune valeur attendue ne correspond.' : 'Ce n\'est pas une valeur de ce type.'));
    }
    list.querySelector('.active')?.scrollIntoView({ block: 'nearest' });
  };

  input.addEventListener('input', () => {
    typed = true;
    index = -1;
    render();
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') {
      index = Math.min(rows.length - 1, index + 1);
      render();
      e.preventDefault();
    } else if (e.key === 'ArrowUp') {
      index = Math.max(0, index - 1);
      render();
      e.preventDefault();
    } else if (e.key === 'Enter') {
      if (rows[index]) run(rows[index]);
      else closeMenu();
      e.preventDefault();
    }
  });

  render();
  placeOverlay(box, x, y);
  installOverlay(box);
  input.focus();
  input.select();
}

// ---------------------------------------------------------------------------------------------
// Boîtes de dialogue
// ---------------------------------------------------------------------------------------------

// aside : { label, value } ajoute à gauche un bouton qui referme la boîte en renvoyant cette valeur.
function openDialog(title, content, okLabel, danger, onSubmit, single = false, aside = null, wide = single) {
  return new Promise((resolve) => {
    const ok = h('button', { class: 'btn primary' + (danger ? ' danger' : ''), type: 'submit' }, okLabel);
    const form = h('form', { class: 'dialog' + (wide ? ' wide' : ''), role: 'dialog', 'aria-modal': 'true', 'aria-label': title },
      h('h3', {}, title),
      content,
      h('div', { class: 'dialog-actions' },
        aside ? h('button', { class: 'btn danger aside', type: 'button', onclick: () => done(aside.value) }, aside.label) : null,
        single ? null : h('button', { class: 'btn', type: 'button', onclick: () => done(null) }, 'Annuler'),
        ok));
    const back = h('div', { class: 'backdrop' }, form);
    const onKey = (e) => {
      if (e.key === 'Escape' && !overlayOpen()) {
        e.stopPropagation();
        done(null);
      }
    };
    const done = (value) => {
      back.remove();
      document.removeEventListener('keydown', onKey, true);
      resolve(value);
    };
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const value = onSubmit();
      if (value !== undefined) done(value);
    });
    back.addEventListener('pointerdown', (e) => {
      if (e.target === back) done(null);
    });
    document.addEventListener('keydown', onKey, true);
    overlays().append(back);
    (form.querySelector('input, textarea') || ok).focus();
    form.querySelector('input')?.select();
  });
}

// Un champ d'une boîte : son nom, et sa commande dessous. why : le « ? » qui l'explique (ask.js), à côté du nom ; celui-ci
// désigne alors sa commande (« for ») : sinon, un clic sur le nom irait au « ? », qui vient avant elle.
let named = 0;
export function dialogField(label, control, why = null) {
  if (!why) return h('label', { class: 'dialog-label' }, h('span', {}, label), control);
  control.id ||= 'dialog-field-' + (++named);
  control.setAttribute('aria-label', label);   // sans le « ? », que le survol de la commande dit aussi
  control.title ||= why.title;
  return h('label', { class: 'dialog-label', for: control.id }, h('span', {}, label, ' ', why), control);
}

// Demande un texte. validate(valeur) renvoie un message d'erreur, ou rien si la valeur convient. why : le « ? » du champ ;
// note : quelques mots dessous.
export function askText({ title, label, value = '', okLabel = 'Valider', validate, why = null, note = '' }) {
  const input = h('input', { type: 'text', class: 'field', value, spellcheck: 'false', autocomplete: 'off' });
  const message = h('div', { class: 'field-error', role: 'alert' });
  const content = h('div', {}, dialogField(label, input, why), note ? h('div', { class: 'insp-hint' }, note) : null, message);
  return openDialog(title, content, okLabel, false, () => {
    const v = input.value.trim();
    const err = validate ? validate(v) : (v ? null : 'Saisissez un nom.');
    if (err) {
      message.textContent = err;
      input.focus();
      return undefined;
    }
    return v;
  });
}

// Met un texte dans le presse-papiers, et le dit.
export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast('Copié.');
  } catch {
    toast('Le presse-papiers n\'est pas accessible : sélectionnez le texte et copiez-le.', 'error');
  }
}

export async function askConfirm({ title, message, okLabel = 'Confirmer', danger = false }) {
  const result = await openDialog(title, h('p', { class: 'dialog-text' }, message), okLabel, danger, () => true);
  return result === true;
}

// Boîte de saisie libre. build(refresh) renvoie le contenu, et peut appeler refresh() pour le
// reconstruire (un champ en fait apparaître un autre) ; submit() renvoie la valeur finale, ou
// undefined pour garder la boîte ouverte. aside : voir openDialog. wide : une boîte plus large.
export function askForm({ title, okLabel = 'Valider', build, submit, aside = null, wide = false }) {
  const content = h('div', { class: 'dialog-form' });
  const refresh = () => {
    const active = content.contains(document.activeElement) ? document.activeElement : null;
    const focused = active?.dataset.key || null;
    active?.blur();   // ce qui est en cours de saisie est d'abord validé : la reconstruction ne le perd pas
    content.replaceChildren(...[build(refresh)].flat(Infinity).filter(Boolean));
    if (focused) content.querySelector(`[data-key="${focused}"]`)?.focus();
  };
  refresh();
  return openDialog(title, content, okLabel, false, submit, false, aside, wide);
}

// Boîte d'information à un seul bouton.
export function showInfo(title, content) {
  return openDialog(title, content, 'Fermer', false, () => true, true);
}

// Règles communes aux noms de projets et de VI (le serveur revérifie de son côté).
export function nameError(name) {
  if (!name) return 'Saisissez un nom.';
  if (/[<>:"/\\|?*]/.test(name)) return 'Caractères interdits : < > : " / \\ | ? *';
  if (/^\.|\.$/.test(name)) return 'Le nom ne doit pas commencer ni finir par un point.';
  if (!/[\p{L}\p{N}]/u.test(name)) return 'Le nom doit contenir au moins une lettre ou un chiffre.';
  return null;
}
