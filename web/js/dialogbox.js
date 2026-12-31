// dialogbox.js — les boîtes de dialogue d'un programme (0.61) : un message, une question, une saisie ; ses popups et ses
// notifications (après la 0.62).
//
// Le programme les demande (les blocs du groupe « Popup », famille IHM) et attend la réponse ; il n'attend pas une
// notification. Trois pages les montrent, avec ce module : la fenêtre d'un programme à IHM (ihm.js), la face-avant de l'éditeur
// pour un VI qu'on y exécute (face.js), et la page d'une vue web, dessinée ou écrite à la main (filaire.js, qui le charge quand
// il en a besoin). Il ne dépend que de util.js : la fenêtre d'un programme n'a pas l'éditeur avec elle.
//
// La fenêtre de bureau dessine les mêmes (resources/desktop_transport.cpp, « Les boîtes de dialogue »).

import { h, s } from './util.js';

// Ce qu'une saisie doit être quand le programme attend un nombre : ce que la boîte accepte, et ce qu'elle dit sinon.
export const CHECKS = {
  f64: [/^\s*[+-]?(\d+([.,]\d*)?|[.,]\d+)([eE][+-]?\d+)?\s*$/, 'Un nombre est attendu, par exemple 12 ou 3,5.'],
  i32: [/^\s*[+-]?(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)\s*$/, 'Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.'],
};

// Les boîtes d'avant les popups : un titre, un texte, des boutons. Elles n'ont ni croix ni nature.
const PLAIN = ['message', 'question', 'input'];

// ------------------------------------------------------------------------------------------------------------------
// La nature d'une popup
// ------------------------------------------------------------------------------------------------------------------

// Le logo de chacune, sur 24 × 24 : une forme pleine, et un signe au trait par-dessus. Le nom est pour un lecteur d'écran.
const ROUND = 'M12 1.5a10.5 10.5 0 1 0 0 21a10.5 10.5 0 1 0 0-21z';
const NATURES = {
  info: ['Information', ROUND, 'M12 11v6M12 7v0.01'],
  success: ['Réussite', ROUND, 'M7.4 12.4l3.1 3.1l6.2-6.8'],
  warning: ['Avertissement', 'M12 3L22 20.5H2z', 'M12 9.5v4.8M12 17.4v0.01'],
  error: ['Erreur', 'M8 2h8l6 6v8l-6 6h-8l-6-6v-8z', 'M8.6 8.6l6.8 6.8M15.4 8.6l-6.8 6.8'],
  question: ['Question', ROUND, 'M9 9.3a3 3 0 1 1 4.6 2.6c-1.1 0.7-1.6 1.2-1.6 2.4M12 17.3v0.01'],
};
const natureOf = (d) => (Object.hasOwn(NATURES, d.nature || '') ? d.nature : '');
// null : une popup neutre n'en a pas. Sa classe, n-<nature>, en dit la couleur.
export function natureLogo(nature) {
  if (!Object.hasOwn(NATURES, nature || '')) return null;
  const [name, shape, sign] = NATURES[nature];
  return s('svg', { class: 'prog-logo n-' + nature, viewBox: '0 0 24 24', role: 'img', 'aria-label': name }, s('path', { d: shape }), s('path', { class: 'prog-sign', d: sign }));
}

// Ce qui habille les popups et les notifications : des règles sous « box » et sous « notes », les sélecteurs de ce qui les porte.
// Aucune couleur n'y est écrite : ce sont des variables, que donnent style.css dans une page de l'outil, filaire.js dans celle
// d'une vue. « all: revert », dans une vue, défait ce que la page de l'utilisateur donne à ses propres boutons : chaque règle dit
// donc tout ce dont elle a besoin.
export const boxStyle = (box, notes) => `
${box}, ${notes} .prog-notice { --nature: var(--ink); --on-nature: var(--on-ink); }
${box}.n-info, ${notes} .n-info { --nature: var(--info); --on-nature: var(--on-color); }
${box}.n-success, ${notes} .n-success { --nature: var(--ok); --on-nature: var(--on-color); }
${box}.n-warning, ${notes} .n-warning { --nature: var(--warn); --on-nature: var(--on-color); }
${box}.n-error, ${notes} .n-error { --nature: var(--err); --on-nature: var(--on-color); }
${box}.n-question, ${notes} .n-question { --nature: var(--ask); --on-nature: var(--on-color); }
${box}.prog-popup { width: min(var(--prog-w, 430px), calc(100vw - 32px)); }
${box}.prog-natured { border-top: 4px solid var(--nature); }
${box}.prog-natured button[type=submit]:not(:disabled) { border-color: var(--nature); background: var(--nature); color: var(--on-nature); }
${box}.prog-natured button[type=submit]:not(:disabled):hover { filter: brightness(1.12); }
${box} .prog-box, ${box}.prog-box { outline: none; }
${box} button:focus-visible, ${box} input:focus-visible, ${box} select:focus-visible, ${box} textarea:focus-visible { outline: 2px solid var(--nature); outline-offset: 1px; }
${box} .prog-input:focus-visible { outline-offset: -1px; }
${box} .prog-head { display: flex; align-items: flex-start; gap: 12px; }
${box} .prog-head > div { flex: 1 1 auto; min-width: 0; }
${box} .prog-logo, ${notes} .prog-logo { flex: none; width: 26px; height: 26px; margin: 0; }
${box} .prog-logo path, ${notes} .prog-logo path { fill: var(--nature); stroke: var(--nature); stroke-width: 1.4; stroke-linejoin: round; }
${box} .prog-logo .prog-sign, ${notes} .prog-logo .prog-sign { fill: none; stroke: var(--on-nature); stroke-width: 2.4; stroke-linecap: round; }
${box}.prog-popup h3 { margin: 0 0 6px; font-size: 16px; line-height: 1.6; overflow-wrap: anywhere; }
${box}.prog-popup.prog-closable h3, ${box}.prog-popup.prog-closable h3:first-child + .prog-text, ${box}.prog-popup.prog-closable .prog-text:first-child { padding-right: 20px; }
${box}.prog-popup .prog-text { margin: 0 0 12px; }
${box}.prog-popup .prog-head .prog-text:first-child { padding-top: 3px; }
${box} .prog-cross, ${notes} .prog-cross { position: absolute; top: 6px; right: 6px; display: grid; place-items: center; width: 26px; min-width: 0; height: 26px; margin: 0; padding: 0; border: 0; border-radius: 3px; background: transparent; color: var(--slate); cursor: pointer; }
${box} .prog-cross:hover, ${notes} .prog-cross:hover { background: var(--hover); color: var(--ink); }
${box} .prog-cross svg, ${notes} .prog-cross svg { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; }
${box} .prog-picture { display: block; max-width: 100%; max-height: 40vh; margin: 0 auto 12px; object-fit: contain; }
${box} .prog-items { max-height: 40vh; margin: 0 -6px 8px; overflow: auto; }
${box} .prog-item { display: flex; align-items: flex-start; gap: 9px; margin: 0; padding: 4px 6px; border-radius: 3px; line-height: 1.4; cursor: pointer; }
${box} .prog-item:hover { background: var(--hover); }
${box} .prog-item input { flex: none; width: 16px; height: 16px; margin: 1px 0 0; padding: 0; accent-color: var(--nature); cursor: pointer; }
${box} .prog-item span { flex: 1 1 auto; min-width: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
${box} .prog-answers { display: grid; gap: 6px; max-height: 50vh; margin: 0 -4px 12px; padding: 4px; overflow: auto; }
${box} .prog-answer { display: block; width: 100%; margin: 0; padding: 8px 12px; border: 1px solid var(--edge); border-radius: 3px; background: var(--surface); color: var(--ink); font: inherit; text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; cursor: pointer; }
${box} .prog-answer:hover, ${box} .prog-answer.on { border-color: var(--nature); box-shadow: inset 3px 0 0 var(--nature); }
${box}.prog-popup .prog-input { display: block; width: 100%; margin: 0 0 6px; padding: 5px 7px; border: 1px solid var(--edge); border-radius: 3px; background: var(--surface); color: var(--ink); font: inherit; }
${box}.prog-popup textarea.prog-input { min-height: 96px; max-height: 40vh; line-height: 1.4; resize: vertical; }
${box} .prog-number { display: flex; align-items: center; gap: 10px; }
${box}.prog-popup .prog-number .prog-input { flex: 1 1 auto; width: auto; min-width: 0; }
${box} .prog-range { flex: 1 1 auto; width: auto; min-width: 0; margin: 4px 0 10px; padding: 0; border: 0; accent-color: var(--nature); }
${box} .prog-range:focus-visible { outline-offset: 5px; border-radius: 1px; }
${box} .prog-number output, ${box} .prog-unit { flex: none; margin: 0 0 6px; font-variant-numeric: tabular-nums; }
${box} .prog-number output { min-width: 3.5em; font-weight: 600; text-align: right; }
${box} .prog-hint.soft { color: var(--slate); }
${box} .prog-left { margin: 0 auto 0 0; align-self: center; color: var(--slate); font-size: 12.5px; }
${notes} { pointer-events: none; }
${notes} .prog-corner { position: absolute; display: flex; flex-direction: column; gap: 8px; width: min(340px, calc((100% - 24px) / var(--ihm-boxes, 1))); transform: scale(var(--ihm-boxes, 1)); }
${notes} .c-tr { top: 12px; right: 12px; transform-origin: 100% 0; }
${notes} .c-tl { top: 12px; left: 12px; transform-origin: 0 0; }
${notes} .c-br { bottom: 40px; right: 12px; flex-direction: column-reverse; transform-origin: 100% 100%; }
${notes} .c-bl { bottom: 40px; left: 12px; flex-direction: column-reverse; transform-origin: 0 100%; }
${notes} .prog-notice { position: relative; display: flex; align-items: flex-start; gap: 10px; box-sizing: border-box; padding: 10px 34px 10px 12px; border: 1px solid var(--edge); border-left: 4px solid var(--nature); border-radius: 3px; background: var(--pop); color: var(--ink); box-shadow: 0 4px 16px rgba(var(--shade), 0.25); font-size: 13.5px; line-height: 1.4; pointer-events: auto; animation: prog-notice 0.16s ease-out; }
${notes} .prog-notice > div { flex: 1 1 auto; min-width: 0; }
${notes} .prog-notice .prog-logo { width: 22px; height: 22px; }
${notes} .prog-notice strong { display: block; margin: 0; font-weight: 600; line-height: 1.6; overflow-wrap: anywhere; }
${notes} .prog-notice p { max-height: 30vh; margin: 0; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; }
@keyframes prog-notice { from { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { ${notes} .prog-notice { animation: none; } }
`;

// Dans une page de l'outil, ces règles s'ajoutent à sa feuille de style à la première popup.
let dressed = false;
function dress() {
  if (dressed) return;
  dressed = true;
  document.head.append(h('style', {}, boxStyle('.prog-dialog', '.prog-notices')));
}

const cross = (label, act) => h('button', { class: 'prog-cross', type: 'button', title: label, 'aria-label': label, onclick: act },
  s('svg', { viewBox: '0 0 12 12', 'aria-hidden': 'true' }, s('path', { d: 'M1.5 1.5l9 9M10.5 1.5l-9 9' })));

// ------------------------------------------------------------------------------------------------------------------
// Ce qu'on règle dans une boîte
// ------------------------------------------------------------------------------------------------------------------
//
// Chaque sorte rend { el (ce qui se montre), first (ce qui prend le clavier), read() (ce qu'en dit la réponse), want() (ce qui
// manque pour que le premier bouton s'active ; '' : rien), check() (ce qui ne va pas quand on l'actionne ; '' : rien), note (une
// ligne sous elle, tant que tout va bien) }. again() : on vient d'y toucher ; done(plus) : la réponse est donnée, par le premier bouton.

const nothing = () => '';

// Des cases à cocher. d.on : un signe par case, « 1 » pour celles qui le sont au départ ; d.need : 1, une au moins ; 2, toutes.
function boxes(d, again) {
  const marks = String(d.on || '');
  const all = d.items.map((_, k) => h('input', { type: 'checkbox', checked: marks[k] === '1', onchange: again }));
  const count = () => all.filter((x) => x.checked).length;
  return {
    el: h('div', { class: 'prog-items', role: 'group' }, all.map((x, k) => h('label', { class: 'prog-item' }, x, h('span', {}, d.items[k])))),
    first: all.find((x) => !x.checked) || all[0] || null,
    read: () => ({ on: all.map((x) => (x.checked ? '1' : '0')).join('') }),
    want: () => (d.need === 2 && count() < all.length ? 'Cochez toutes les cases pour continuer.' : d.need === 1 && !count() ? 'Cochez au moins une case pour continuer.' : ''),
    check: nothing,
  };
}

// Une réponse parmi plusieurs : toutes sous les yeux, dans une liste qui se déplie, ou un bouton chacune — il répond aussitôt.
function choices(d, again, done) {
  let pick = Number.isInteger(d.pick) ? d.pick : -1;
  const part = { read: () => ({ pick }), want: () => (d.need && pick < 0 ? 'Choisissez une réponse pour continuer.' : ''), check: nothing };
  if (d.look === 'buttons') {
    const all = d.items.map((text, k) => h('button', { class: 'prog-answer' + (k === pick ? ' on' : ''), type: 'button', onclick: () => done({ pick: k }) }, text));
    return { ...part, el: h('div', { class: 'prog-answers' }, all), first: all[Math.max(0, pick)] || null, direct: true };
  }
  if (d.look === 'menu') {
    const list = h('select', { class: 'prog-input' }, pick < 0 ? h('option', { value: '-1' }, 'Choisir…') : null, d.items.map((text, k) => h('option', { value: String(k) }, text)));
    list.value = String(pick);
    list.addEventListener('change', () => {
      pick = Number(list.value);
      again();
    });
    return { ...part, el: list, first: list };
  }
  const all = d.items.map((_, k) => h('input', { type: 'radio', name: 'prog-choice-' + d.id, checked: k === pick, onchange: () => {
    pick = k;
    again();
  } }));
  return {
    ...part,
    el: h('div', { class: 'prog-items', role: 'radiogroup' }, all.map((x, k) => h('label', { class: 'prog-item' }, x, h('span', {}, d.items[k])))),
    first: all[Math.max(0, pick)] || null,
  };
}

// Un texte : une ligne, des points à la place des lettres, ou plusieurs lignes.
function entry(d, again) {
  const many = d.look === 'lines';
  const el = h(many ? 'textarea' : 'input', {
    class: 'prog-input', type: many ? null : d.look === 'secret' ? 'password' : 'text', placeholder: d.hint || null,
    maxlength: d.most > 0 ? d.most : null, autocomplete: d.look === 'secret' ? 'new-password' : 'off', spellcheck: 'false', oninput: again,
  });
  el.value = d.value || '';
  return {
    el, first: el, read: () => ({ text: el.value }), check: () => (CHECKS[d.check]?.[0].test(el.value) === false ? CHECKS[d.check][1] : ''),
    want: () => (d.need && !el.value.trim() ? 'Écrivez quelque chose pour continuer.' : ''),
  };
}

// Un nombre tel qu'on l'écrit dans une phrase : « 0,5 ».
const inWords = (x) => String(Number(x.toPrecision(12))).replace('.', ',');

// La valeur d'un nombre saisi : « 12,5 », « 0x1F », « 1_000 ».
function valueOf(text, whole) {
  const plain = text.trim().replaceAll('_', '');
  if (!whole) return Number(plain.replace(',', '.'));
  return plain[0] === '-' || plain[0] === '+' ? Number(plain.slice(1)) * (plain[0] === '-' ? -1 : 1) : Number(plain);
}

// Le pas d'un curseur qui n'en dit pas : cent crans environ, d'un compte rond (1, 2 ou 5, et leurs dixièmes).
export function usualStep(low, high, whole) {
  const usual = (high - low) / 100;
  const ten = 10 ** Math.floor(Math.log10(usual));
  const step = (usual / ten < 2 ? 1 : usual / ten < 5 ? 2 : 5) * ten;
  return whole ? Math.max(1, Math.round(step)) : Number(step.toPrecision(3));
}

// Un nombre, entre deux bornes s'il en a : un champ, ou un curseur de l'une à l'autre.
function number(d, again) {
  const whole = d.check === 'i32';
  const [low, high] = [d.low ?? -Infinity, d.high ?? Infinity];
  const unit = d.hint ? h('span', { class: 'prog-unit' }, d.hint) : null;
  if (d.look === 'slider' && high - low > 0 && high - low < Infinity) {
    const step = d.step > 0 ? d.step : usualStep(low, high, whole);
    const el = h('input', { class: 'prog-range', type: 'range', min: low, max: high, step: whole ? Math.max(1, Math.round(step)) : step });
    el.value = d.value;
    const shown = h('output', {});
    const show = () => {
      shown.textContent = String(Number(Number(el.value).toPrecision(12)));
    };
    el.addEventListener('input', () => {
      show();
      again();
    });
    show();
    return { el: h('div', { class: 'prog-number' }, el, shown, unit), first: el, read: () => ({ text: el.value }), want: nothing, check: nothing };
  }
  const el = h('input', { class: 'prog-input', type: 'text', inputmode: whole ? 'numeric' : 'decimal', autocomplete: 'off', spellcheck: 'false', oninput: again });
  el.value = d.value || '';
  // Ce que ses bornes disent, en toutes lettres.
  const range = Number.isFinite(low) && Number.isFinite(high) ? `de ${inWords(low)} à ${inWords(high)}` : Number.isFinite(low) ? `d'au moins ${inWords(low)}` : Number.isFinite(high) ? `d'au plus ${inWords(high)}` : '';
  const check = () => {
    const [form, refusal] = CHECKS[whole ? 'i32' : 'f64'];
    if (!form.test(el.value)) return refusal;
    const x = valueOf(el.value, whole);
    if (x < low || x > high) return `Un nombre ${range} est attendu.`;
    return whole && Math.abs(x) > 2147483647 ? 'Ce nombre est trop grand : un entier de 32 bits est attendu.' : '';
  };
  return { el: h('div', { class: 'prog-number' }, el, unit), first: el, read: () => ({ text: el.value }), want: nothing, check, note: range && `Un nombre ${range}.` };
}

const PARTS = { input: entry, prompt: entry, check: boxes, choose: choices, number };

// L'image d'une popup : sa place est prise tout de suite, ses pixels arrivent ensuite (picture(id, k) : une promesse d'un
// ImageData, k fois plus petit que l'image). Elle garde ses proportions, et n'est jamais agrandie.
function pictureLine({ id, w, h: tall }, picture, room) {
  const el = h('canvas', { class: 'prog-picture', width: w, height: tall, role: 'img', 'aria-label': 'Image' });
  const k = Math.max(1, Math.floor(w / (room * (window.devicePixelRatio || 1))));
  picture(id, k).then((pixels) => {
    if (!pixels) return;
    if (k > 1) el.style.width = w + 'px';
    [el.width, el.height] = [pixels.width, pixels.height];
    el.getContext('2d').putImageData(pixels, 0, 0);
  }).catch(() => { /* la popup est déjà refermée, ou le programme n'est plus là */ });
  return el;
}

// ------------------------------------------------------------------------------------------------------------------
// La boîte
// ------------------------------------------------------------------------------------------------------------------

// Une boîte : un formulaire, à poser dans ce qui la porte. d : ce que l'état du programme en dit ({ id, kind, title, text, buttons,
// value, check, cancel } ; une popup : aussi nature, width, picture, items, on, pick, need, look, hint, most, low, high, step, late,
// et left, le temps qu'il lui reste). answer({ button, text, on, pick }) est appelée une fois, quand on y a répondu — bouton −1 :
// refermée sans réponse —, à qui l'a posée de la retirer. picture : de quoi lire une image (pictureLine).
//
// Rend { form, classes (celles de ce qui la porte), width (sa largeur, si elle la dit), focus() (lui donner le clavier), stop() (elle
// n'est plus là) }.
export function boxForm(d, answer, { picture = null } = {}) {
  const popup = !PLAIN.includes(d.kind);
  const said = Array.isArray(d.buttons) ? d.buttons : [];
  const labels = said.length || popup ? said : ['OK'];
  const nature = popup ? natureOf(d) : '';
  let over = false;
  let clock = null;
  const reply = (button, more = {}) => {
    if (over) return;
    over = true;
    clearInterval(clock);
    answer({ button, text: '', ...(part ? part.read() : {}), ...more });
  };
  const part = PARTS[d.kind]?.({ ...d, items: Array.isArray(d.items) ? d.items : [] }, () => settle(), (more) => reply(0, more)) || null;
  // Sa ligne a toujours sa place, là où il peut y avoir quelque chose à dire : rien ne bouge quand cela vient.
  const hint = part && (d.kind === 'input' || d.kind === 'number' && d.look !== 'slider' || d.need) ? h('div', { class: 'prog-hint filaire-refus', role: 'alert' }) : null;
  const main = labels.length && !part?.direct ? h('button', { type: 'submit' }, labels[0]) : null;
  // Ce qui manque, ou ce qui ne va pas. Un refus reste jusqu'à ce qu'on y touche.
  const tell = (text, soft) => {
    if (!hint) return;
    hint.textContent = text;
    hint.classList.toggle('soft', soft);
  };
  function settle() {
    if (!part) return;
    const wanted = part.want();
    if (main) main.disabled = !!wanted;
    tell(wanted || part.note || '', true);
  }
  const validate = () => {
    if (part?.want()) return;
    const refusal = part ? part.check() : '';
    if (refusal) {
      tell(refusal, false);
      part.first.focus();
      part.first.select?.();
      return;
    }
    reply(0);
  };
  const others = labels.slice(1).map((label, k) => h('button', { type: 'button', onclick: () => reply(k + 1) }, label)).reverse();
  // Son compte à rebours est sur le bouton qui la refermera ; à défaut, à gauche des autres.
  const timed = Number.isFinite(d.left);
  const counting = !timed ? null : d.late === 0 ? main : others[others.length - d.late] || null;
  const left = timed && !counting ? h('span', { class: 'prog-left' }) : null;
  const close = popup && d.cancel ? cross('Fermer', () => reply(-1)) : null;
  const words = [d.title ? h('h3', {}, d.title) : null, d.text || !popup ? h('p', { class: 'prog-text' }, d.text || '') : null];
  const form = h('form', { class: 'prog-box', method: 'dialog', tabindex: '-1' },
    nature ? h('div', { class: 'prog-head' }, natureLogo(nature), h('div', {}, words)) : words,
    d.picture && picture ? pictureLine(d.picture, picture, d.width || 430) : null,
    part?.el, hint,
    main || others.length || left ? h('div', { class: 'filaire-boutons' }, left, others, main) : null,
    close);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    validate();
  });
  // Entrée vaut le premier bouton aussi quand la boîte elle-même a le clavier (on a cliqué dans son texte). Dans plusieurs lignes, elle
  // va à la ligne : c'est Ctrl+Entrée.
  form.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || !main || !(e.target === form || e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    e.stopPropagation();
    validate();
  });
  settle();

  // Au bout de son temps, elle se referme d'elle-même : comme par le bouton que dit « late » — le premier, s'il est actif et que rien ne
  // va mal —, sinon sans réponse.
  if (timed) {
    const until = performance.now() + d.left;
    const label = labels[d.late];
    const tick = () => {
      const rest = until - performance.now();
      if (rest <= 0) {
        reply(d.late > 0 || (d.late === 0 && !part?.want() && !part?.check()) ? d.late : -1);
        return;
      }
      const seconds = Math.ceil(rest / 1000);
      if (counting) counting.textContent = `${label} (${seconds})`;
      else left.textContent = `Se ferme dans ${seconds} s`;
    };
    tick();
    clock = setInterval(tick, 100);
  }

  return {
    form, width: popup && d.width > 0 ? d.width : 0,
    classes: [popup && 'prog-popup', close && 'prog-closable', nature && 'prog-natured', nature && 'n-' + nature].filter(Boolean),
    cancel: d.cancel ? () => reply(-1) : null,
    focus() {
      const first = part?.first;
      (first || main || others.at(-1) || close || form).focus({ preventScroll: true });
      // Au bout d'une longue liste, la réponse du départ se voit.
      const list = first?.closest('.prog-items, .prog-answers');
      if (list) {
        const [line, room] = [(first.closest('.prog-item') || first).getBoundingClientRect(), list.getBoundingClientRect()];
        if (line.top < room.top || line.bottom > room.bottom) list.scrollTop += (line.top + line.bottom - room.top - room.bottom) / 2;
      }
      // Ce qu'on tape remplace la valeur proposée ; dans plusieurs lignes, il s'y ajoute.
      if (first?.matches('input[type=text], input[type=password]')) first.select();
      else if (first?.matches('textarea')) first.setSelectionRange(first.value.length, first.value.length);
    },
    stop() {
      over = true;
      clearInterval(clock);
    },
  };
}

// La boîte d'une demande du programme, dans « host », par-dessus ce qu'il montre : d et answer comme pour boxForm, et la boîte est
// refermée quand on y a répondu. behind : ce qui ne se règle plus tant qu'elle est là ; cls : une classe de plus. Rend { el, close }.
export function programBox(host, d, answer, { behind = null, picture = null, cls = '' } = {}) {
  dress();
  let open = true;
  const close = () => {
    if (!open) return;
    open = false;
    drawn.stop();
    el.remove();
    if (behind) behind.inert = false;
  };
  const drawn = boxForm(d, (reply) => {
    close();
    answer(reply);
  }, { picture });
  const { form } = drawn;
  form.classList.add('dialog', 'prog-dialog', ...drawn.classes);
  if (cls) form.classList.add(cls);
  if (drawn.width) form.style.setProperty('--prog-w', drawn.width + 'px');
  // Ses boutons et ses champs sont ceux de l'outil. Dans la page d'une vue, qui a les siens, ils ne portent que leurs classes à eux :
  // une règle de cette page ne les prend pas pour les siens.
  const actions = form.querySelector('.filaire-boutons');
  actions?.classList.add('dialog-actions');
  for (const one of actions?.querySelectorAll('button') || []) one.classList.add('btn', ...(one.type === 'submit' ? ['primary'] : []));
  for (const one of form.querySelectorAll('.prog-input')) one.classList.add('field');
  form.setAttribute('role', 'dialog');
  form.setAttribute('aria-modal', 'true');
  form.setAttribute('aria-label', d.title || d.text || 'Popup');
  // Le clavier est à la boîte : une touche frappée n'agit pas sur ce qu'elle couvre (Suppr n'y retire rien, les flèches n'y
  // déplacent rien). Les raccourcis de la page qui la porte passent : Ctrl+E, Ctrl+S, F5 dans l'éditeur.
  form.addEventListener('keydown', (e) => {
    if (!(e.ctrlKey || e.metaKey || e.altKey) && !/^F\d+$/.test(e.key)) e.stopPropagation();
    if (e.key !== 'Escape') return;
    e.preventDefault();
    drawn.cancel?.();
  });
  const el = h('div', { class: 'prog-back' }, form);
  if (behind) behind.inert = true;
  host.append(el);
  drawn.focus();
  return { el, close };
}

// ------------------------------------------------------------------------------------------------------------------
// Les notifications
// ------------------------------------------------------------------------------------------------------------------

const CORNERS = ['tr', 'tl', 'br', 'bl'];
const NOTICES = 5;   // ce qu'on en montre à la fois (kNotices, resources/panel_transport.h)

// Les notifications d'un programme, dans « host » : une pile dans chaque coin de la fenêtre, la dernière au plus près du coin.
// closed(id) : l'utilisateur en ferme une. cls : la classe de ce qui les porte.
//
// Rend { show(liste) (celles que l'état du programme donne : { id, nature, title, text, corner, left } ; on n'en montre chacune
// qu'une fois), clear() (il n'y en a plus ; un autre programme les compte depuis un) }.
export function newNotices(host, closed, { cls = 'prog-notices' } = {}) {
  const el = h('div', { class: cls });
  const corners = new Map();
  const cards = [];
  let last = 0;

  function drop(card) {
    const at = cards.indexOf(card);
    if (at < 0) return;
    cards.splice(at, 1);
    clearTimeout(card.timer);
    card.el.remove();
    if (!cards.length) el.remove();
  }
  function add(n) {
    const nature = natureOf(n);
    const card = { timer: null };
    card.el = h('div', { class: 'prog-notice' + (nature ? ' n-' + nature : ''), role: nature === 'warning' || nature === 'error' ? 'alert' : 'status' },
      natureLogo(nature), h('div', {}, n.title ? h('strong', {}, n.title) : null, n.text ? h('p', {}, n.text) : null),
      cross('Fermer', () => {
        drop(card);
        closed(n.id);
      }));
    // Elle s'en va d'elle-même, mais pas sous la souris de qui la lit.
    if (Number.isFinite(n.left)) {
      const leave = (ms) => {
        card.timer = setTimeout(() => drop(card), ms);
      };
      let until = performance.now() + n.left;
      leave(n.left);
      card.el.addEventListener('pointerenter', () => clearTimeout(card.timer));
      card.el.addEventListener('pointerleave', () => {
        until = Math.max(until, performance.now() + 1500);
        leave(until - performance.now());
      });
    }
    const where = CORNERS.includes(n.corner) ? n.corner : 'tr';
    if (!corners.has(where)) {
      corners.set(where, h('div', { class: 'prog-corner c-' + where }));
      el.append(corners.get(where));
    }
    corners.get(where).prepend(card.el);
    if (!el.isConnected) host.append(el);
    cards.push(card);
    if (cards.length > NOTICES) drop(cards[0]);
  }

  return {
    show(list) {
      for (const n of Array.isArray(list) ? list : []) {
        if (!(n.id > last)) continue;
        last = n.id;
        if (cls === 'prog-notices') dress();
        add(n);
      }
    },
    clear() {
      last = 0;
      for (const card of [...cards]) drop(card);
    },
  };
}
