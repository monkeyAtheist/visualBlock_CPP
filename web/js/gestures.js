// gestures.js — ce que l'utilisateur fait d'un élément de l'IHM, annoncé au programme (formats 51 et 53 des VI).
//
// Un clic, un double clic, une touche, le clavier qui vient à un élément ou qui s'en va : chacun est un événement, que le
// diagramme reçoit par une structure d'événements ou par un VI de rappel. De même ce qu'on fait dans un tableur — changer une
// case, en choisir une autre — et dans un arbre — ouvrir une branche, la refermer —, que ces éléments disent eux-mêmes
// (tell). Le programme dit en arrivant ce qu'il en attend (« hears », dans son premier état : { cible : [sortes] }), et rien
// d'autre ne lui est annoncé.
//
// La même écoute sert à la fenêtre d'une face-avant (ihm.js), à une vue dessinée (vue.js) et à un VI exécuté dans l'éditeur
// (face.js). Un élément y est une boîte qui porte sa clé (data-key) ; celles de ses conteneurs l'entourent. Un geste vaut
// pour l'élément où il est fait, puis pour chaque conteneur de l'intérieur vers le dehors, puis pour la fenêtre : un
// panneau entend ce qu'on fait de ce qu'il contient, et le clavier ne le quitte pas tant qu'il passe d'un de ses éléments
// à l'autre. Une fenêtre de plus (windows.js) est la dernière à entendre ce qu'on fait dans elle : celle du programme, celle où
// elle s'affiche n'en savent rien. Une case, une branche ne regardent que leur élément. Un élément grisé n'annonce rien.

// Le nom de chaque touche : ceux que donnent déjà « Touche enfoncée ? » et « Appuyer sur des touches » (famille Système).
const KEYS = {
  Enter: 'Entrée', Escape: 'Échap', Tab: 'Tab', Backspace: 'Retour arrière', Delete: 'Suppr', Insert: 'Inser', ' ': 'Espace',
  Home: 'Début', End: 'Fin', PageUp: 'Page préc.', PageDown: 'Page suiv.',
  ArrowUp: 'Haut', ArrowDown: 'Bas', ArrowLeft: 'Gauche', ArrowRight: 'Droite', ContextMenu: 'Menu', Pause: 'Pause',
};

// Le nom d'une frappe : « a » se dit « A », « Ctrl+S », « Maj+Tab », « F5 » ; un autre caractère se dit tel qu'il s'écrit,
// Maj comprise : « ? », « é », « 1 ». Vide pour une touche qui n'en est pas une à elle seule : Maj, Ctrl, un accent en attente.
export function keyName(e) {
  const key = e.key || '';
  const letter = /^[a-z]$/i.test(key);
  const written = !letter && key !== ' ' && [...key].length === 1;
  const name = letter ? key.toUpperCase() : written ? key : KEYS[key] || (/^F\d{1,2}$/.test(key) ? key : '');
  if (!name) return '';
  if (written && e.getModifierState?.('AltGraph')) return name;   // « € », « @ » : AltGr a servi à écrire le caractère
  return [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && !written && 'Maj', name].filter(Boolean).join('+');
}

// Ce que le navigateur ferait de cette touche, et que le programme attend : recharger la page, l'enregistrer, y chercher…
// Ce qui sert à écrire dans un champ reste au champ : copier, coller, tout sélectionner, annuler.
const isTaken = (e) => /^F\d{1,2}$/.test(e.key) || (e.ctrlKey && !e.altKey && !/^[acvxyz]$/i.test(e.key) && [...e.key].length === 1);

// Une touche qui écrit dans un champ, ou qui en efface. Le navigateur la dit d'abord, puis le texte qu'elle a changé, par
// deux messages que rien n'oblige à se suivre dans l'instant : on attend le second, trente millisecondes au plus.
const WRITING = 30;
function writes(e, at) {
  if (!(at instanceof Element) || !at.matches('input, textarea, [contenteditable]')) return false;
  if (e.key === 'Backspace' || e.key === 'Delete') return true;
  if (e.key === 'Enter') return !at.matches('input');
  return [...e.key].length === 1 && (!e.ctrlKey || e.altKey || /^[vxyz]$/i.test(e.key));
}
const changed = (at) => new Promise((next) => {
  const done = () => {
    clearTimeout(late);
    at.removeEventListener('input', done);
    setTimeout(next, 0);
  };
  const late = setTimeout(done, WRITING);
  at.addEventListener('input', done);
});

// Un élément grisé : son corps est inerte, pas sa boîte, où tombe alors un clic qu'on y fait. Ce qui le contient l'entend.
const DIMMED = '.fl-dimmed';
// Une fenêtre de plus ; ce qui n'est pas son contenu : sa barre, ses bords, le voile d'une modale.
const POPUP = '.decor-popup';
const FRAME = '.fd-popup-bar, .fw-grip, .fw-veil';
const STILL = 4;   // un appui qui a bougé de plus de quatre pixels n'est pas un clic : une glissière qu'on tire

// Ce que la feuille envoie au programme, un réglage ou l'annonce d'un geste, part l'un après l'autre. Chaque envoi a sa
// liaison, et son fil là-bas : de deux réglages partis ensemble, le second pouvait être traité le premier ; la commande
// gardait alors l'avant-dernier, ou un bouton tenu restait pressé, relâché avant de l'être. post(envoi) fait cet envoi quand
// celui d'avant a sa réponse, quelle qu'elle soit, et rend sa promesse ; settled() est tenue quand tous ceux du moment ont
// la leur.
export function postsInTurn() {
  let lane = Promise.resolve();
  return {
    post(send) {
      const sent = lane.then(send);
      lane = sent.then(() => {}, () => {});
      return sent;
    },
    settled: () => lane,
  };
}

// Écoute la page. zone() : ce qui porte la feuille, ou rien quand elle ne se montre pas ; son coin est celui de la fenêtre
// du programme. targetsOf(clé) : les cibles d'un élément, telles que le programme les nomme, et la variable qu'il montre
// ({ ids, shown }), ou rien ; keyOf(ID) : à l'inverse, la clé de l'élément que nomme la cible « #ID ». settled() : une
// promesse tenue quand le programme a reçu ce qu'on vient de régler ; send(message) : l'annonce, et rend une promesse.
// among : la feuille n'est pas seule dans la page (l'éditeur) ; le clavier n'est à elle que s'il est dans la feuille, ou à
// rien depuis qu'on y a cliqué, et les raccourcis de la page restent à la page. root : la clé de la fenêtre que montre cette
// page, quand ce n'est pas celle du programme (windows.js). Rend de quoi dire ce que le programme
// attend, hear(« hears » de son état), hear({}) quand il n'attend plus rien ; de quoi annoncer ce qu'un élément dit de
// lui-même, tell(événement, clé, [[ligne, colonne, nom], …]) : « cell », « pick », « open », « fold » ; de quoi annoncer
// qu'une fenêtre vient d'être fermée, shut(clé) ; et de quoi dire qu'une autre fenêtre du programme a pris le clavier, away(vrai),
// ou l'a rendu, away(faux) : les éléments de celle-ci l'ont alors perdu.
export function listenGestures({ zone, targetsOf, keyOf, settled, send, among = false, root = '' }) {
  let hears = new Map();       // cible -> les sortes que le programme en attend
  let lane = Promise.resolve();
  let down = null;             // où l'appui a commencé
  let inside = !among;         // le dernier appui était dans la feuille
  let holding = [];            // les clés des éléments qui ont le clavier, de l'intérieur vers le dehors
  let elsewhere = false;       // une autre fenêtre du programme a le clavier
  let due = 0;
  // Un texte, un cadre laissent passer la souris à ce qu'ils couvrent (style.css, vue.css) : celui dont le programme attend
  // un clic la prend, et le montre ; pas s'il est grisé.
  const taking = new CSSStyleSheet();
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, taking];

  const boxesOf = (node) => {
    const boxes = [];
    for (let box = node instanceof Element ? node.closest('[data-key]') : null; box; box = box.parentElement?.closest('[data-key]')) {
      if (!box.matches(DIMMED)) boxes.push(box);
      if (box.matches(POPUP)) break;
    }
    return zone()?.contains(node) ? boxes : [];
  };
  // Une boîte de dialogue du programme a le clavier : ce qu'on y tape est pour elle.
  const inDialog = (node) => !!node?.closest('dialog, .prog-back');
  // Un geste après l'autre, et chacun après ce qu'il a réglé : un bouton qu'on clique change de valeur, puis dit son clic.
  // after : ce qu'il faut attendre avant de le dire ; d'office, que la page ait fini de le servir.
  const tell = (event, id, shown, more, after) => {
    if (!hears.get(id)?.has(event)) return false;
    lane = lane.then(() => after || new Promise((next) => { setTimeout(next, 0); })).then(settled)
      .then(() => send({ id, event, ...(shown ? { shown } : {}), ...more })).catch(() => { /* le programme n'est plus là */ });
    return true;
  };
  const tellOf = (event, key, more, after) => {
    const to = hears.size ? targetsOf(key) : null;   // le programme fini, plus personne ne sait dire les cibles
    return (to?.ids || []).map((id) => tell(event, id, to.shown, more, after)).some(Boolean);
  };
  const tellRoot = (event, more, after) => (root ? tellOf(event, root, more, after) : tell(event, '', '', more, after));
  // La fenêtre de plus où est cette balise, ou rien.
  const popupOf = (node) => (node instanceof Element ? node.closest(POPUP) : null);
  // L'endroit d'un clic dans une boîte, en pixels du modèle : la fenêtre a pu être mise à l'échelle. Dans une fenêtre de plus,
  // il se compte de son contenu, comme la place de ce qu'on y pose ; d'un élément tourné, du coin de sa boîte droite, comme la sienne.
  const placeIn = (of, e) => {
    const box = (of.matches(POPUP) && of.querySelector(':scope > .fd-popup > .fd-hold')) || of;
    const r = box.getBoundingClientRect();
    const turned = !!box.style.transform;
    const still = turned ? zone() : box;   // elle ne dit plus l'échelle ; son milieu, lui, n'a pas bougé
    const k = still.offsetWidth ? still.getBoundingClientRect().width / still.offsetWidth : 1;
    const [left, top] = turned ? [(r.left + r.right - box.offsetWidth * k) / 2, (r.top + r.bottom - box.offsetHeight * k) / 2] : [r.left, r.top];
    return { x: Math.round((e.clientX - left) / k), y: Math.round((e.clientY - top) / k) };
  };

  // Le clavier a changé de place. Une autre fenêtre, une boîte de dialogue du programme le prennent le temps d'une réponse :
  // il reviendra où il était, et rien n'est annoncé.
  const readFocus = () => {
    due = 0;
    const at = document.activeElement;
    if (!elsewhere && (!document.hasFocus() || inDialog(at))) return;
    const now = elsewhere ? [] : boxesOf(at).map((box) => box.dataset.key);
    const left = holding.filter((key) => !now.includes(key));
    const came = now.filter((key) => !holding.includes(key));
    holding = now;
    for (const key of left) tellOf('blur', key);
    for (const key of came) tellOf('focus', key);
  };
  const onFocus = () => { due = due || setTimeout(readFocus, 0); };
  // Ce qu'un élément vient de dire de lui-même, pendant l'appui ou la frappe qui l'a fait : [événement, clé, cases].
  let own = [];
  let soon = 0;
  // Un appui amène le clavier, choisit une case, puis fait un clic : dans cet ordre, même si le doigt fait les trois dans
  // l'instant. S'il quitte la saisie d'une autre case, celle-ci a changé avant : quel que soit le tableur où elle est.
  const settle = () => {
    if (due) {
      clearTimeout(due);
      readFocus();
    }
    clearTimeout(soon);
    soon = 0;
    const told = own.splice(0);
    for (const last of [false, true]) {
      for (const [event, key, at] of told) if ((event === 'pick') === last) tellOf(event, key, { at });
    }
  };

  const onDown = (e) => {
    down = e.button === 0 ? { x: e.clientX, y: e.clientY } : null;
    if (among) inside = !!zone()?.contains(e.target);
  };
  const onClick = (e) => {
    // Un clic fait au clavier, ou par un script, n'a pas eu d'appui : c'est la valeur du bouton qui en dit l'effet.
    if (!e.detail || !down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > STILL) return;
    const sheet = zone();
    if (!(e.target instanceof Node) || !sheet?.contains(e.target)) return;
    settle();
    if (e.target instanceof Element && e.target.closest(FRAME)) return;
    const event = e.type === 'dblclick' ? 'double' : 'click';
    for (const box of boxesOf(e.target)) tellOf(event, box.dataset.key, placeIn(box, e));
    if (!popupOf(e.target)) tellRoot(event, placeIn(sheet, e));
  };
  const onKey = (e) => {
    const key = e.isComposing ? '' : keyName(e);
    const at = document.activeElement;
    const sheet = zone();
    if (!key || !sheet || inDialog(at) || (among && !sheet.contains(at) && !(inside && at === document.body))) return;
    settle();
    const after = writes(e, at) ? changed(at) : null;
    const heard = boxesOf(at).map((box) => tellOf('key', box.dataset.key, { key }, after));
    if (!popupOf(at)) heard.push(tellRoot('key', { key }, after));
    if (heard.some(Boolean) && !among && isTaken(e)) e.preventDefault();
  };

  // À la descente, avant que l'élément n'ait servi : il a pu, en servant, être redessiné ou retiré.
  const served = [['pointerdown', onDown], ['click', onClick], ['dblclick', onClick], ['keydown', onKey], ['focusin', onFocus], ['focusout', onFocus]];
  for (const [name, f] of served) window.addEventListener(name, f, true);
  return {
    tell(event, key, at) {
      if (!hears.size || !zone()) return;
      own.push([event, key, at]);
      soon = soon || setTimeout(settle, 0);
    },
    // Rien à laisser faire à la page d'abord : la fenêtre n'est déjà plus là. Et sans minuterie, que le navigateur ralentit
    // quand la fenêtre du programme est réduite.
    shut(key) {
      tellOf('shut', key, {}, Promise.resolve());
    },
    away(on) {
      if (on === elsewhere) return;
      elsewhere = on;
      onFocus();
    },
    hear(said) {
      hears = new Map(Object.entries(said && typeof said === 'object' ? said : {}).map(([id, kinds]) => [id, new Set(Array.isArray(kinds) ? kinds : [])]));
      const clicked = [...hears].filter(([id, kinds]) => id.startsWith('#') && (kinds.has('click') || kinds.has('double')));
      taking.replaceSync(clicked.map(([id]) => `[data-key=${JSON.stringify(keyOf(id.slice(1)))}]:not(${DIMMED}) { pointer-events: auto !important; cursor: pointer; }`).join('\n'));
    },
  };
}
