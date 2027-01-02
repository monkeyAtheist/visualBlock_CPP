// trial.js — « Essayer », dans la page d'un élément à soi (ownpage.js) : ce que deviennent ses pièces quand ses valeurs changent.
//
// Ce qui suit une valeur (rules.js) ne joue que dans la fenêtre d'un programme, et le canevas montre l'élément tel qu'on l'a dessiné.
// Ici, on règle ses valeurs à la main, et une image de l'élément, posée devant le canevas, le montre comme cette fenêtre le montrerait.
// Rien n'en est gardé : le dessin est dessous, tel quel, et un geste sur le canevas y revient.
//
// page.trial : { on, values (identifiant d'une valeur -> ce qu'on lui a donné) }.

import { h } from './util.js';
import { ask } from './ask.js';
import { createElement, stylesFor } from './elements.js';
import { initialOf, toWire, fromWire, withProps, sameWritten } from './sheet.js';
import { viewItems, drawView, redressView } from './viewsheet.js';
import { valuesShown } from './ownmodel.js';
import { rulesOf, readOf, ruledProps } from './rules.js';
import { splitType } from './types.js';
import { pageTree } from './pagetree.js';
import { pictureOf } from './ownelements.js';
import { isDark } from './theme.js';

const noFields = () => [];
// Ce qu'on a donné à une valeur, si elle est toujours de ce type ; sinon, ce qu'elle vaut au départ.
function valueOf(page, v) {
  const [had, start] = [page.trial.values.get(v.id), initialOf(v, v.type, noFields)];
  return typeof had === typeof start ? had : start;
}

// Entre quoi varie un nombre : les lignes des règles qui le suivent, ou l'échelle de la première pièce qui le montre ; à défaut, de 0
// à 100.
function rangeOf(page, id) {
  const { items } = page.model;
  const ends = items.flatMap((it) => rulesOf(it).filter((rule) => rule.var === id).flatMap(({ map }) => map.map(([at]) => at))).filter(Number.isFinite);
  const piece = items.find((it) => it.var === id && Number.isFinite(it.min) && Number.isFinite(it.max));
  const [low, high] = [Math.min(...ends, piece?.min ?? Infinity), Math.max(...ends, piece?.max ?? -Infinity)];
  return low < high ? [low, high] : [0, 100];
}

// Les valeurs de l'élément qu'on règle pour essayer : ids, celles-là seulement. changed() : l'une d'elles vient de changer ; back() : on
// revient au dessin. Rien s'il n'en a pas qui se règle.
export function trialFields(page, { ids = null, changed, back }) {
  const values = valuesShown(page.model.values).filter((v) => readOf(v.type) && (!ids || ids.includes(v.id)));
  if (!values.length) return [];
  const done = h('button', { type: 'button', 'data-key': 'own-try-end', disabled: page.trial.on ? null : true, title: 'Le canevas montre de nouveau l\'élément tel qu\'il est dessiné', onclick: back }, 'Revenir au dessin');
  const rows = values.map((v) => {
    const along = readOf(v.type) === 'along';
    const [min, max] = along ? rangeOf(page, v.id) : [0, 0];
    const whole = !['f64', 'f32'].includes(splitType(v.type).base);
    const handle = createElement({
      type: v.type, control: true, style: v.type === 'bool' ? 'switch' : along ? 'slider' : stylesFor(v.type, true)[0][0], name: v.name,
      props: along ? { min, max, step: whole ? 1 : Number(((max - min) / 100).toPrecision(2)), when: 'input' } : { when: 'input' },
    }, {
      fields: noFields, compact: true, onInput: (message) => {
        if (!('value' in message)) return;
        page.trial.values.set(v.id, fromWire(v.type, toWire(v.type, message.value, noFields), noFields));
        page.trial.on = true;
        done.disabled = false;
        changed();
      },
    });
    handle.set(valueOf(page, v), false);
    return h('div', { class: 'vp-row', 'data-key': `own-try-${v.id}` }, handle.root);
  });
  return [
    h('div', { class: 'insp-sub', 'data-key': 'own-try' }, 'Essayer', ask(
      'Réglez une valeur : le canevas montre l\'élément comme il sera dans la fenêtre d\'un programme. Rien n\'en est gardé ; un clic sur le canevas revient au dessin.', { label: 'Essayer' })),
    h('div', { class: 'own-try' }, rows), h('div', { class: 'insp-actions' }, done),
  ];
}

// --- L'image ----------------------------------------------------------------------------------------------------------------

let shown = null;   // l'image en place : { page, said (ce dont elle est faite), host, els, items (pièce -> telle que dessinée), options }

// L'élément tel que ses valeurs d'essai le montrent : ce qui se pose devant le canevas. Tant que son dessin ne change pas, c'est la même
// image, dont seules changent les pièces que ses valeurs changent. html(boîte, texte) : comme pour drawView.
export function trialView(page, { html }) {
  const values = valuesShown(page.model.values);
  const said = JSON.stringify([page.model.items, values, Object.keys(page.images), isDark()]);
  if (shown?.page !== page || shown.said !== said) {
    const sheet = h('div', { class: 'face-sheet vd-sheet vd-trial', id: 'filaire-feuille' });
    const { host, top } = pageTree(sheet, 'vd-tried');
    if (isDark()) top.dataset.theme = 'dark';
    const options = {
      fields: noFields, variables: values, image: (src) => pictureOf(src, page.images[src]), html, browse: async () => null, value: (it) => valueOf(page, it.v), popups: [], screens: [],
    };
    const els = drawView(sheet, viewItems(page.model.items, values, noFields), options);
    shown = { page, said, host, els, options, items: new Map([...els].map(([key, e]) => [key, e.it])) };
  }
  const known = (id) => {
    const v = values.find((x) => x.id === id);
    return v ? { value: valueOf(page, v), type: v.type } : null;
  };
  for (const [key, it] of shown.items) {
    const e = shown.els.get(key);
    const written = ruledProps(it.item, known);
    if (!sameWritten(e.it.written, written)) {
      const props = withProps(it.item, written);
      redressView(e, { ...it, item: props, props, written }, shown.options);
    }
    if (e.handle && !it.loose && it.v) e.handle.set(valueOf(page, it.v), false);
  }
  return shown.host;
}
