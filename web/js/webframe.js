// webframe.js — le cadre web d'une IHM (après la 0.62) : une page HTML entière, avec ses styles et ses scripts, dans un encadré.
//
// Ce qu'il montre est un texte : celui de sa variable, et, tant qu'elle n'en a pas, celui de sa fiche (« url »). C'est
// l'adresse d'un site ; un fichier, de la vue ou du disque ; ou du HTML. pageOf les distingue, et le programme fait de même
// (resources/frame_transport.h, kindOf).
//
// La page montrée vient d'une autre adresse que celle du programme, et son navigateur l'en sépare : elle ne peut ni la lire, ni
// régler ses commandes. Un site a la sienne ; un fichier, un texte sont donnés à une seconde adresse de cette machine, par ce qui
// sert la page : le programme lui-même (/frame, resources/panel_transport.h), ou Filaire dans l'éditeur. Qui dessine les éléments
// leur donne donc « frames » :
//
//   frames.open({ frame, path, stamp })   -> { ok, url, stamp } : où est ce fichier ; stamp change quand on l'écrit
//   frames.open({ frame, text })          -> { ok, url } : ce HTML, gardé pour ce cadre
//                                            ou { ok: false, error }
//
// Sans « open » — le canevas d'un éditeur —, le cadre dit seulement ce qu'il montrera. « apart » : c'est celui d'une fenêtre de
// bureau, qui n'a pas de navigateur, et où un bouton ouvre la page dans celui du poste (resources/desktop_transport.cpp, bodyWeb).
//
// Deux parties, comme files.js. La première ne touche pas à la page : tests/test_frame_transport.py l'essaie sous Node, et la
// compare à celle du programme. Il fait partie de la page d'un programme à IHM, et n'importe rien du reste de l'éditeur.

import { h, s } from './util.js';

// ------------------------------------------------------------------------------------------------------------------
// Ce que dit un texte
// ------------------------------------------------------------------------------------------------------------------

const BLANK = /^[ \t\r\n\f\v]+|[ \t\r\n\f\v]+$/g;
const TAG = /<[a-z!/]/i;
// Une machine sans « http:// » devant : « localhost:3000 », « 192.168.1.20/mesures ».
const MACHINE = /^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?([/?#]|$)/i;

// { kind, what } : « », rien ; « html », ce texte ; « site », cette adresse ; « file », ce chemin.
export function pageOf(text) {
  let said = String(text ?? '').replace(BLANK, '');
  if (said && (said.includes('\n') || TAG.test(said))) return { kind: 'html', what: String(text) };
  // « Copier en tant que chemin », sous Windows, met des guillemets autour.
  if (said.length >= 2 && said.startsWith('"') && said.endsWith('"')) said = said.slice(1, -1).replace(BLANK, '');
  if (!said) return { kind: '', what: '' };
  if (/^https?:\/\//i.test(said)) return { kind: 'site', what: said };
  if (/^www\./i.test(said)) return { kind: 'site', what: 'https://' + said };
  if (MACHINE.test(said)) return { kind: 'site', what: 'http://' + said };
  return { kind: 'file', what: said };
}

// Ce morceau de HTML est-il une page entière, qui se dit telle ? Un « <header> » n'en est pas une.
export const wholePage = (html) => /<(!doctype|html|head|body)(?=[\s>/]|$)/i.test(html);

// Un morceau de HTML mis en page : les lettres et le fond de son cadre. Un texte sans aucune balise garde ses lignes. Une page
// entière reste ce qu'elle est.
export function dressed(html, look) {
  if (wholePage(html)) return html;
  const tagged = TAG.test(html);
  const clean = (v) => String(v).replace(/[<>{};]/g, '');
  const style = `:root { color-scheme: ${clean(look.scheme)}; } body { margin: 8px; color: ${clean(look.ink)}; background: ${clean(look.fill)}; font: ${clean(look.font)};${tagged ? '' : ' white-space: pre-wrap;'} }`;
  const body = tagged ? html : html.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  return `<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><style>${style}</style></head><body>${body}</body></html>\n`;
}

// Ce qu'une page montrée a le droit de faire : exécuter ses scripts, envoyer ses formulaires, ouvrir un lien dans le navigateur,
// télécharger. Jamais d'emmener ailleurs la fenêtre du programme : un site qui refuse d'être dans un cadre l'essaie. Un fichier,
// un site gardent leur adresse, et ce qu'ils y rangent ; un texte n'en a pas, ni ce qui viendrait de l'adresse même du programme
// (here). Rien (null) : le lecteur de PDF d'un navigateur ne s'ouvre pas dans une page ainsi tenue.
const MAY = 'allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads allow-pointer-lock';
export function sandboxOf(kind, url, here = '') {
  let at = null;
  try {
    at = new URL(url);
  } catch { /* une adresse que le navigateur refusera */ }
  if (kind !== 'html' && at && /\.pdf$/i.test(at.pathname)) return null;
  return kind === 'html' || !at || at.origin === here ? MAY : MAY + ' allow-same-origin';
}

// Ce qu'on écrit de lui là où sa page ne se voit pas : l'adresse, sans ce que chacun sait ; le chemin ; « HTML ».
export const nameOf = (page) => (page.kind === 'site' ? page.what.replace(/^https?:\/\//i, '').replace(/\/$/, '') : page.kind === 'html' ? 'HTML' : page.what);

// ------------------------------------------------------------------------------------------------------------------
// Le cadre
// ------------------------------------------------------------------------------------------------------------------

const PATIENCE = 1500;   // une page qui se charge n'en retient pas une autre plus longtemps, en millisecondes
const AGAIN = 1500;      // d'un regard sur son fichier au suivant
const SETTLE = 250;      // un fichier qu'on écrit : on attend qu'il ne change plus

// Un globe : ce qui dit « une page web » là où elle ne se voit pas.
export const globe = () => s('svg', { class: 'fe-web-globe', viewBox: '0 0 32 32', 'aria-hidden': 'true' },
  s('circle', { cx: 16, cy: 16, r: 13 }), s('ellipse', { cx: 16, cy: 16, rx: 5.6, ry: 13 }), s('path', { d: 'M3.6 12h24.8M3.6 20h24.8' }));

// De quoi donner ces pages, tel que le programme l'offre à la sienne. ask(adresse, demande) : lui parle, et rend sa réponse.
export const programFrames = (ask) => ({ open: (wish) => ask('/frame', wish) });

const pause = (ms) => new Promise((done) => { setTimeout(done, ms); });

if (typeof document !== 'undefined') {
  // Le thème de la fenêtre change : un morceau de HTML prend ses nouvelles couleurs.
  document.addEventListener('filaire-theme', () => {
    for (const box of document.querySelectorAll('.fe-web')) box.dispatchEvent(new Event('fl-theme'));
  });
  // Le clavier va dans la page d'un cadre, ou la quitte : le navigateur ne le dit qu'à la fenêtre — « blur », « focus » —, et à
  // aucune de ses balises. Celle du cadre le dit donc comme le font les autres, à ce qui écoute la feuille (gestures.js,
  // windows.js). Et une feuille de style n'en sait rien : la bague du clavier (« held ») se met d'ici, quand la touche Tab l'y mène.
  let held = null;
  let tabbed = -1e9;
  const moved = () => setTimeout(() => {
    const at = document.activeElement;
    const now = at?.matches('.fe-web-page') ? at : null;
    if (now === held) return;
    held?.closest('.fe-web')?.classList.remove('held');
    held?.dispatchEvent(new FocusEvent('focusout', { bubbles: true }));
    held = now;
    now?.closest('.fe-web').classList.toggle('held', performance.now() - tabbed < 400);
    now?.dispatchEvent(new FocusEvent('focusin', { bubbles: true }));
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Tab') tabbed = performance.now(); }, true);
  window.addEventListener('blur', moved);
  window.addEventListener('focus', moved);
}

export function createWebFrame(spec, env, body, root) {
  let props = spec.props;
  let value = '';
  const box = h('div', { class: 'fe-web' });
  root.classList.add('fe-tall');
  body.append(box);
  // Ce qu'il faut montrer : ce que dit la variable ; tant qu'elle ne dit rien, la page de la fiche.
  const wanted = () => {
    const said = pageOf(spec.loose || typeof value !== 'string' ? '' : value);
    return said.kind ? said : pageOf(props.url);
  };
  const title = () => props.label || spec.name || 'Page web';

  if (!env.frames?.open) {
    const paint = () => {
      const page = wanted();
      const text = page.kind ? nameOf(page) : spec.loose ? 'aucune page' : 'la page que dit sa variable';
      box.replaceChildren(h('div', { class: 'fe-web-card' }, globe(), h('span', { class: 'fe-web-name' + (page.kind ? '' : ' none'), title: page.kind ? nameOf(page) : null }, text),
        env.frames?.apart ? h('span', { class: 'fe-web-out' + (page.kind ? '' : ' off') }, 'Ouvrir', h('span', {}, ' dans le navigateur')) : null));
    };
    paint();
    return {
      set(v) {
        value = v;
        paint();
      },
      get: () => value,
    };
  }

  const id = 'c' + Math.random().toString(36).slice(2, 12);   // son nom, pour ce qui garde son texte
  const doc = () => box.ownerDocument;
  let shown = null;      // la page qu'on voit
  let current = null;    // ce qu'elle est, sous une clé
  let stamp = '';        // celui de son fichier
  let lost = false;      // son fichier n'est pas là
  let busy = false;
  let again = false;
  let forced = false;
  let late = false;      // il ne se voit pas : ce qu'il faut montrer attend
  let timer = 0;

  // Les lettres et le fond du cadre, tels qu'on les voit.
  const lettersOf = () => {
    const c = getComputedStyle(box);
    return { ink: c.color, fill: c.backgroundColor, font: `${c.fontStyle} ${c.fontWeight} ${c.fontSize} ${c.fontFamily}`, scheme: c.colorScheme };
  };

  const say = (text) => {
    box.querySelector(':scope > .fe-web-note')?.remove();
    if (text) box.append(h('div', { class: 'fe-web-note', role: 'status' }, text));
  };

  // Met une page dans le cadre. La précédente se voit jusqu'à ce que celle-ci soit dessinée : un texte que le diagramme récrit
  // chaque seconde ne clignote pas. Et une balise neuve à chaque page : le bouton « Précédent » n'a rien à remonter.
  async function put(url, sandbox) {
    const before = shown;
    const frame = h('iframe', {
      class: 'fe-web-page' + (before ? ' coming' : ''), src: url, sandbox, title: title(), tabindex: '0',
      allow: 'autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture', referrerpolicy: 'strict-origin-when-cross-origin',
    });
    shown = frame;
    const drawn = new Promise((done) => { frame.addEventListener('load', done, { once: true }); });
    box.append(frame);
    // Sa place, tout de suite : la page peut être là avant que la fenêtre, occupée, ne se redessine, et ce qu'elle mesure alors en
    // arrivant — un graphe, un sommaire — vaudrait zéro.
    frame.getBoundingClientRect();
    await Promise.race([drawn, pause(PATIENCE)]);
    if (!before) return;
    const had = doc().activeElement === before;
    frame.classList.remove('coming');
    before.remove();
    if (had) frame.focus({ preventScroll: true });
  }

  const ask = async (wish) => {
    try {
      return await env.frames.open({ frame: id, ...wish });
    } catch {
      return { ok: false, gone: true, error: 'Le programme ne répond pas.' };
    }
  };

  async function open(page, text) {
    clearTimeout(timer);
    lost = false;
    stamp = '';
    if (page.kind === 'site') {
      say('');
      await put(page.what, sandboxOf('site', page.what, location.origin));
      return;
    }
    const answer = page.kind ? await ask(page.kind === 'html' ? { text } : { path: page.what }) : { ok: false, error: '' };
    if (answer.ok) {
      say('');
      stamp = answer.stamp || '';
      await put(answer.url, sandboxOf(page.kind, answer.url, location.origin));
    } else {
      shown?.remove();
      shown = null;
      lost = page.kind === 'file';
      say(answer.error);
    }
    if (lost || stamp) watch();
  }

  // Montre ce qu'il faut montrer à présent. Une page à la fois : de celles que le diagramme écrit pendant qu'une autre se dessine,
  // la dernière seule.
  async function refresh(force = false) {
    again = true;
    forced ||= force;
    if (busy) return;
    busy = true;
    try {
      // Il naît avant d'être posé : ses lettres ne se lisent pas encore. Et celui d'une fenêtre fermée, d'un onglet, d'un écran
      // qu'on ne voit pas ne charge rien : une page y jouerait un son, et le diagramme la récrirait pour personne. Il la prend
      // quand il paraît (posed), et la garde.
      for (let k = 0; k < 50 && !box.isConnected; k++) await pause(20);
      late = !box.clientHeight;
      while (again && !late) {
        const anew = forced;
        again = false;
        forced = false;
        const page = wanted();
        const text = page.kind === 'html' ? dressed(page.what, lettersOf()) : '';
        const key = JSON.stringify([page.kind, text || page.what]);
        if (key === current && !anew) continue;
        current = key;
        await open(page, text);
        late = !box.clientHeight;
      }
    } finally {
      busy = false;
    }
  }

  // Le fichier du disque qu'il montre a changé : la page est redessinée, une fois qu'on a fini de l'écrire. Et celui qui n'était
  // pas là y est peut-être : le programme a pu l'écrire.
  function watch() {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      if (!box.isConnected) return;                       // refait, ou retiré
      if (busy) return;                                   // une autre page vient : elle reprendra le guet
      if (!box.clientHeight || document.hidden) {
        watch();
        return;
      }
      const page = wanted();
      let now = await ask({ path: page.what, stamp });
      if (now.gone) return;                               // le programme a fini : ce qu'on voit reste
      const before = lost ? '' : stamp;
      for (let k = 0; k < 8 && now.ok && now.stamp !== before; k++) {
        const last = now.stamp;
        await pause(SETTLE);
        now = await ask({ path: page.what, stamp });
        if (now.stamp === last) break;
      }
      if (busy) return;
      if (now.ok && (lost || now.stamp !== before)) refresh(true);
      else if (!now.ok && !lost) refresh(true);           // il n'y est plus : on le dit
      else watch();
    }, AGAIN);
  }

  const posed = new ResizeObserver(() => { if (late && box.clientHeight) refresh(); });
  posed.observe(box);
  // Le thème, ses lettres ou son fond ont changé : un morceau de HTML les prend.
  box.addEventListener('fl-theme', () => refresh());
  return {
    set(v) {
      value = v;
      refresh();
    },
    get: () => value,
    // Ses réglages changent, et sa page reste : la refaire lui ferait perdre ce qu'on y a fait.
    redress(next) {
      props = next;
      if (shown) shown.title = title();
      refresh();
    },
  };
}
