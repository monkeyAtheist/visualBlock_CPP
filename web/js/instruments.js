// instruments.js — la fenêtre des instruments (0.30), ouverte par le bouton « Instruments » : la
// bibliothèque des profils (les commandes d'un instrument, leurs paramètres, le transport conseillé) et
// la console (instrument-console.js).
//
// De la bibliothèque, une commande s'essaie dans la console, se copie, ou se pose dans le VI affiché :
// le bloc qui l'envoie (« Interroger l'instrument »…), une constante, ou un « Formater » dont les
// entrées sont ses paramètres. Les profils intégrés ne se modifient pas ; on les duplique pour en faire
// un profil personnel, rangé dans le workspace (.instruments.json).
//
// Sa barre est celle d'une page (bar.js) : le profil, ce qu'on en fait, son fichier, et au bout ce qu'on en tire pour le VI.
// Ce qui touche à une commande est près d'elle : dans la barre de la liste, ou à côté de son nom.

import { api } from './api.js';
import { h, put } from './util.js';
import { toast, askConfirm, overlayOpen } from './dialogs.js';
import { viewBar, barGroup, barButton, barGap } from './bar.js';
import { ask } from './ask.js';
import { activeDoc } from './store.js';
import { consolePanel } from './instrument-console.js';
import {
  VERIFICATION, exampleValue, renderCommand, commandFormat, cppLiteral, linkOf, openProps, blockFor, matches, newProfile, newCommand,
  profileProblem,
} from './instrument-profiles.js';

const LINK_NAMES = { serial: 'port série', tcp: 'TCP', visa: 'VISA' };
const BLOCK_NAMES = {
  'instrument.query': 'Interroger l\'instrument', 'instrument.write': 'Écrire une commande',
  'instrument.ack': 'Écrire et lire l\'acquittement', 'instrument.query_block': 'Interroger (réponse binaire)',
};
const pretty = (v) => JSON.stringify(v, null, 2);
const clone = (v) => JSON.parse(JSON.stringify(v));
const button = (text, onclick, attrs = {}) => h('button', { type: 'button', class: 'btn', onclick, ...attrs }, text);
const labelled = (text, control, hint = null) => h('label', { class: 'iw-field' }, h('span', {}, text), control, hint ? h('small', {}, hint) : null);

// Ce qui survit à la fenêtre : le profil et l'onglet choisis.
const memory = { profile: 'scpi.generic', tab: 'library' };

function download(name, text, type = 'application/json') {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h('a', { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast('Copié');
  } catch {
    toast('Le presse-papiers n\'est pas accessible : sélectionnez le texte et copiez-le.', 'error');
  }
}

// Un fichier JSON choisi sur le disque, lu.
function pickJson() {
  return new Promise((resolve, reject) => {
    const input = h('input', { type: 'file', accept: '.json,application/json', hidden: true });
    input.addEventListener('change', async () => {
      try {
        const file = input.files[0];
        if (!file) return resolve(null);
        if (file.size > 4 * 1024 * 1024) throw new Error('Fichier trop volumineux (4 Mo au plus).');
        resolve(JSON.parse(await file.text()));
      } catch (e) {
        reject(e);
      } finally {
        input.remove();
      }
    });
    document.body.append(input);
    input.click();
  });
}

// Ouvre la fenêtre. view : le diagramme de l'éditeur, où les blocs se posent.
export async function openInstruments(view, { tab } = {}) {
  if (document.querySelector('.inst-window')) return;
  const error = h('p', { class: 'iw-error', role: 'alert' });
  const body = h('div', { class: 'iw-body' }, h('p', { class: 'iw-wait' }, 'Chargement de la bibliothèque…'));
  const tabs = h('div', { class: 'iw-tabs', role: 'tablist' });
  const session = h('span', { class: 'iw-session' }, 'déconnecté');
  const close = h('button', { type: 'button', class: 'iw-close', title: 'Fermer (Échap)', 'aria-label': 'Fermer' }, '×');
  const win = h('section', { class: 'inst-window', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Instruments' },
    h('header', { class: 'iw-head' }, h('h3', {}, 'Instruments'), tabs, session, close), error, body);
  const back = h('div', { class: 'backdrop' }, win);

  let catalog = null;
  let editing = null;   // un éditeur de profil ou de commande est ouvert : Échap l'annule
  const query = { query: '', category: '', verification: '' };
  let command = null;

  const done = () => {
    back.remove();
    document.removeEventListener('keydown', onKey, true);
  };
  const onKey = (e) => {
    // Échap ferme la fenêtre, ou l'éditeur ouvert ; pas quand une autre boîte (une confirmation) ou la bulle d'un « ? » est
    // au-dessus.
    if (e.key !== 'Escape' || overlayOpen() || !win.contains(document.activeElement)) return;
    e.stopPropagation();
    if (editing) {
      editing = null;
      drawLibrary();
    } else {
      done();
    }
  };
  close.addEventListener('click', done);
  back.addEventListener('pointerdown', (e) => {
    if (e.target === back) done();
  });
  document.addEventListener('keydown', onKey, true);
  // Avec les autres boîtes : une confirmation ouverte depuis la fenêtre passe au-dessus d'elle.
  document.getElementById('overlays').append(back);

  const fail = (e) => {
    error.textContent = e?.message || String(e);
  };
  const all = () => (catalog ? [...catalog.builtin, ...catalog.custom] : []);
  const profile = () => all().find((p) => p.id === memory.profile) || all()[0] || null;
  const personal = (p) => !!p && catalog.custom.some((c) => c.id === p.id);

  let consoleBox = null;   // la console, une fois le catalogue lu

  function showTab(name) {
    memory.tab = name;
    error.textContent = '';
    editing = null;
    for (const b of tabs.children) b.setAttribute('aria-selected', String(b.dataset.tab === name));
    if (name === 'console') {
      body.replaceChildren(consoleBox.el);
      consoleBox.focus();
    } else {
      drawLibrary();
    }
  }
  tabs.append(
    h('button', { type: 'button', role: 'tab', dataset: { tab: 'library' }, onclick: () => showTab('library') }, 'Bibliothèque'),
    h('button', { type: 'button', role: 'tab', dataset: { tab: 'console' }, onclick: () => showTab('console') }, 'Console'));

  // Pose un bloc dans le VI affiché, et ferme la fenêtre pour le montrer. said : ce que dit la notification.
  function place(item, said) {
    if (!activeDoc() || view.doc !== activeDoc()) {
      fail(new Error('Ouvrez d\'abord un VI : le bloc se pose sur son diagramme.'));
      return;
    }
    view.addAtCenter(item);
    done();
    toast(said);
  }

  async function save(p, replace = false) {
    error.textContent = '';
    try {
      // Les fautes les plus courantes, dites tout de suite ; l'outil vérifie le reste.
      const problem = profileProblem(p);
      if (problem) throw new Error(problem);
      catalog = await api.saveInstrument(catalog.workspace, p, replace);
      memory.profile = p.id;
      editing = null;
      drawLibrary();
      toast('Profil enregistré.');
    } catch (e) {
      fail(e);
    }
  }

  // --- la bibliothèque ------------------------------------------------------------------------

  function drawLibrary() {
    error.textContent = '';
    const p = profile();
    const link = linkOf(p);
    const picker = h('select', { id: 'iw-profile', class: 'field', title: 'Le profil : un instrument, ses commandes, comment le joindre', 'aria-label': 'Profil' },
      h('optgroup', { label: 'Profils intégrés' }, catalog.builtin.map((x) => h('option', { value: x.id }, `${x.name} (${x.commands.length})`))),
      catalog.custom.length ? h('optgroup', { label: 'Profils personnels' }, catalog.custom.map((x) => h('option', { value: x.id }, `${x.name} (${x.commands.length})`))) : null);
    picker.value = p?.id || '';
    picker.addEventListener('change', () => {
      memory.profile = picker.value;
      command = null;
      Object.assign(query, { query: '', category: '', verification: '' });
      consoleBox.useProfile(profile());
      drawLibrary();
    });
    const mine = personal(p);
    const readOnly = 'un profil intégré ne se modifie pas, dupliquez-le';
    const unknown = 'ce profil ne dit pas comment joindre l\'instrument';
    const bar = viewBar('Le profil',
      barGroup('Profil', picker),
      barGroup('Ce qu\'on en fait',
        barButton('iw-new', 'Nouveau', { icon: 'add', title: 'un profil à remplir', onclick: () => editProfile(newProfile(), false) }),
        barButton('iw-copy', 'Dupliquer', { icon: 'copy', title: 'en faire un profil à vous, que vous modifiez', off: !p, onclick: () => {
          const copyOf = clone(p);
          copyOf.id = (p.id + '.copie').slice(0, 128);
          copyOf.name = p.name + ' (copie)';
          copyOf.revision = 1;
          editProfile(copyOf, false);
        } }),
        barButton('iw-edit', 'Modifier', { icon: 'edit', title: mine ? '' : readOnly, off: !mine, onclick: () => editProfile(clone(p), true) }),
        barButton('iw-delete', 'Supprimer', { icon: 'trash', title: mine ? '' : readOnly, off: !mine, onclick: async () => {
          if (!await askConfirm({ title: 'Supprimer le profil', message: `Supprimer le profil « ${p.name} » et ses ${p.commands.length} commandes ?`, okLabel: 'Supprimer', danger: true })) return;
          try {
            catalog = await api.deleteInstrument(catalog.workspace, p.id);
            memory.profile = 'scpi.generic';
            drawLibrary();
          } catch (e) {
            fail(e);
          }
        } })),
      barGroup('Fichier',
        barButton('iw-import', 'Importer', { icon: 'import', title: 'un profil écrit dans un fichier JSON', onclick: async () => {
          try {
            const data = await pickJson();
            if (data) editProfile(data, false);
          } catch (e) {
            fail(e);
          }
        } }),
        barButton('iw-export', 'Exporter', { icon: 'export', title: 'ce profil, dans un fichier JSON', off: !p, onclick: () => download(p.id + '.json', pretty(p) + '\n') })),
      barGap(),
      barGroup('S\'en servir',
        barButton('iw-open', 'Poser « Ouvrir l\'instrument »', { icon: 'diagram', text: true, title: link ? 'un bloc réglé d\'après ce profil ; sa ressource reste à saisir' : unknown, off: !link,
          onclick: () => place({ type: 'instrument.open', props: openProps(p) }, '« Ouvrir l\'instrument » posé : saisissez sa ressource dans ses propriétés.') }),
        barButton('iw-console', 'Régler la console', { icon: 'instruments', text: true, title: link ? 'la liaison de la console, d\'après ce profil' : unknown, off: !link, onclick: () => {
          consoleBox.useProfile(p);
          showTab('console');
        } })));
    if (!p) {
      body.replaceChildren(bar, h('p', {}, 'Aucun profil.'));
      return;
    }

    // Ce qu'est le profil, d'une ligne ; ses notes s'ouvrent dessous.
    const facts = [[p.manufacturer, p.model].filter(Boolean).join(' ') || p.name, p.protocol, link ? LINK_NAMES[link] : 'transport non précisé',
      p.hardwareTested ? 'essayé sur l\'instrument' : 'pas encore essayé sur l\'instrument', mine ? 'profil personnel' : 'profil intégré, en lecture seule'].join(' · ');
    const about = (p.notes || []).length
      ? h('details', { class: 'iw-about' }, h('summary', {}, facts, ' ', h('span', { class: 'iw-more' }, 'Notes')), h('ul', {}, p.notes.map((n) => h('li', {}, n))))
      : h('p', { class: 'iw-about' }, facts);

    // Recherche et filtres.
    const search = h('input', { id: 'iw-search', type: 'search', placeholder: 'Chercher une commande…', value: query.query, 'aria-label': 'Chercher une commande' });
    const category = h('select', { title: 'Catégorie', 'aria-label': 'Catégorie' }, h('option', { value: '' }, 'Toutes les catégories'),
      [...new Set(p.commands.map((c) => c.category))].sort().map((c) => h('option', { value: c }, c)));
    category.value = query.category;
    const verification = h('select', { title: 'Ce qu\'on sait de la commande', 'aria-label': 'Vérification' }, h('option', { value: '' }, 'Vérifiées ou non'),
      Object.entries(VERIFICATION).map(([k, v]) => h('option', { value: k }, v)));
    verification.value = query.verification;
    const filters = h('div', { class: 'iw-bar' }, search, category, verification,
      mine ? barGroup('Commandes',
        barButton('iw-cmd-new', 'Nouvelle commande', { icon: 'add', onclick: () => editCommand(newCommand(), null) }),
        barButton('iw-cmd-import', 'Importer une commande', { icon: 'import', title: 'écrite dans un fichier JSON', onclick: async () => {
          try {
            const data = await pickJson();
            if (data) editCommand(data, null);
          } catch (e) {
            fail(e);
          }
        } })) : null);

    const list = h('div', { class: 'iw-list', role: 'listbox', id: 'iw-results', 'aria-label': 'Commandes' });
    const detail = h('section', { class: 'iw-detail' });
    const refresh = () => {
      const shown = p.commands.filter((c) => matches(c, query));
      if (!shown.includes(command)) command = shown[0] || null;
      list.replaceChildren(...shown.map((c) => h('button', {
        type: 'button', role: 'option', 'aria-selected': String(c === command), class: 'iw-row' + (c === command ? ' selected' : ''),
        onclick: () => {
          command = c;
          refresh();
        },
      }, h('span', {}, c.label), h('code', {}, c.template), h('small', {}, `${c.category} · ${VERIFICATION[c.verification]}`))));
      if (!shown.length) list.append(h('p', { class: 'iw-none' }, 'Aucune commande ne correspond.'));
      drawDetail(detail, p, command);
    };
    search.addEventListener('input', () => {
      query.query = search.value;
      refresh();
    });
    category.addEventListener('change', () => {
      query.category = category.value;
      refresh();
    });
    verification.addEventListener('change', () => {
      query.verification = verification.value;
      refresh();
    });
    body.replaceChildren(bar, about, filters, h('div', { class: 'iw-grid' }, list, detail));
    refresh();
  }

  // Le détail d'une commande : ses paramètres, la commande écrite, et ce qu'on en fait.
  function drawDetail(detail, p, c) {
    detail.replaceChildren();
    if (!c) return;
    const values = Object.fromEntries(c.parameters.map((x) => [x.name, exampleValue(x)]));
    const tx = typeof p.transport?.txTerminator === 'string' ? p.transport.txTerminator : '\n';
    const terminate = h('input', { type: 'checkbox', id: 'iw-terminate' });
    const preview = h('input', { id: 'iw-preview', class: 'mono', readonly: true, 'aria-label': 'Commande écrite' });
    const problem = h('p', { class: 'iw-problem', role: 'status' });
    let text = '';
    const fields = c.parameters.map((x) => {
      const options = x.values || (x.type === 'boolean' ? ['false', 'true'] : null);
      const el = options ? h('select', {}, options.map((v) => h('option', { value: String(v) }, String(v))))
        : h('input', { class: 'mono', spellcheck: 'false', value: values[x.name] });
      el.value = values[x.name];
      el.addEventListener('input', () => {
        values[x.name] = el.value;
        update();
      });
      const about = [x.type, x.unit, x.min != null ? `≥ ${x.min}` : '', x.max != null ? `≤ ${x.max}` : ''].filter(Boolean).join(' · ');
      return labelled(x.name, el, about);
    });
    const block = blockFor(c);
    const executable = c.allowExecution === true;
    const tryIt = button('Essayer dans la console', () => {
      showTab('console');
      consoleBox.prepare(c, text);
    });
    const copyText = button('Copier', () => copy(text + (terminate.checked ? tx : '')));
    const copyCpp = button('Copier en C++', () => copy(cppLiteral(text + (terminate.checked ? tx : ''))));
    const placeBlock = button('Le bloc', () => place({ type: block, props: { preset: text } }, `« ${BLOCK_NAMES[block]} » posé.`), {
      disabled: !executable,
      title: executable ? `« ${BLOCK_NAMES[block]} », qui envoie cette commande` : 'Commande générique ou à vérifier : essayez-la dans la console, ou posez-la en constante.',
    });
    const placeConst = button('Une constante', () => place({ type: 'const.string', props: { value: text + (terminate.checked ? tx : '') } }, 'Constante posée.'));
    const formatTx = tx.replace(/\\/g, '\\\\').replace(/%/g, '%%').replace(/\n/g, '\\n').replace(/\r/g, '\\r');
    const placeFormat = button('Un « Formater »', () => place({ type: 'format', props: { format: commandFormat(c) + (terminate.checked ? formatTx : '') } }, '« Formater » posé : ses entrées sont les paramètres de la commande.'), {
      disabled: !c.parameters.length,
      title: 'Un « Formater » dont les entrées sont les paramètres : la commande se calcule à l\'exécution.',
    });
    function update() {
      try {
        text = renderCommand(c, values);
        preview.value = text + (terminate.checked ? tx.replace(/\r/g, '\\r').replace(/\n/g, '\\n') : '');
        problem.textContent = '';
        for (const b of [tryIt, copyText, copyCpp, placeConst]) b.disabled = false;
        placeBlock.disabled = !executable;
      } catch (e) {
        text = '';
        preview.value = '';
        problem.textContent = e.message;
        for (const b of [tryIt, copyText, copyCpp, placeConst, placeBlock]) b.disabled = true;
      }
    }
    terminate.addEventListener('change', update);
    const mine = personal(p);
    put(detail,
      h('div', { class: 'iw-title' }, h('h4', {}, c.label), mine ? barGroup('Cette commande',
        barButton('iw-cmd-edit', 'Modifier la commande', { icon: 'edit', onclick: () => editCommand(clone(c), c) }),
        barButton('iw-cmd-export', 'Exporter la commande', { icon: 'export', title: 'dans un fichier JSON', onclick: () => download(c.id + '.json', pretty(c) + '\n') }),
        barButton('iw-cmd-delete', 'Supprimer la commande', { icon: 'trash', onclick: async () => {
          if (!await askConfirm({ title: 'Supprimer la commande', message: `Supprimer « ${c.label} » du profil « ${p.name} » ?`, okLabel: 'Supprimer', danger: true })) return;
          const next = clone(p);
          next.commands = next.commands.filter((x) => x.id !== c.id);
          next.revision += 1;
          next.hardwareTested = false;
          await save(next, true);
        } })) : null),
      h('code', { class: 'iw-template' }, c.template),
      h('p', { class: 'iw-meta' }, h('span', { class: 'iw-badge ' + c.verification }, VERIFICATION[c.verification]), ' ',
        c.operation === 'query' ? 'question' : 'écriture', ' · réponse : ',
        { none: 'aucune', ack: 'un acquittement', data: 'des données' }[c.response.mode], c.response.type ? ` (${c.response.type})` : '',
        ' · ', c.effect === 'state_change' ? 'change l\'état de l\'instrument' : 'ne change rien'),
      executable ? null : h('p', { class: 'iw-warn' }, 'Essayez-la d\'abord dans la console. ',
        ask('Commande générique ou à vérifier : elle peut ne pas exister sur votre instrument, ou y faire autre chose.', { label: 'Commande à vérifier' })),
      c.notes ? h('p', { class: 'iw-notes' }, c.notes) : null,
      h('p', { class: 'iw-source' }, 'Source : ', p.sources?.[c.source] ? h('a', { href: p.sources[c.source], target: '_blank', rel: 'noopener' }, c.source) : c.source),
      fields.length ? h('div', { class: 'iw-params' }, fields) : null,
      h('div', { class: 'iw-preview' }, preview, h('label', { class: 'iw-check' }, terminate, 'terminaison')),
      problem,
      h('div', { class: 'iw-acts' },
        h('span', { class: 'iw-label' }, 'S\'en servir'), h('div', { class: 'iw-bar' }, tryIt, copyText, copyCpp),
        h('span', { class: 'iw-label' }, 'Poser dans le VI'), h('div', { class: 'iw-bar' }, placeBlock, placeConst, placeFormat)));
    update();
  }

  // --- éditeurs -------------------------------------------------------------------------------

  // Un éditeur : un formulaire, un bouton « JSON complet » pour tout le reste, Annuler et Enregistrer.
  // read() rend l'objet édité ; submit(objet) l'enregistre.
  function editor(title, form, read, submit, asJson) {
    editing = title;
    error.textContent = '';
    const go = (fn) => async () => {
      try {
        await fn(read());
      } catch (e) {
        fail(e);
      }
    };
    body.replaceChildren(h('div', { class: 'iw-editor' }, h('h4', {}, title), form,
      h('div', { class: 'iw-bar' }, button('Annuler', () => {
        editing = null;
        drawLibrary();
      }), asJson ? button('JSON complet', go(asJson)) : null, h('button', { type: 'button', class: 'btn primary', onclick: go(submit) }, 'Enregistrer'))));
    form.querySelector('input, textarea, select')?.focus();
  }

  // Le JSON entier d'un profil ou d'une commande, à modifier tel quel.
  function editJson(title, data, submit) {
    const text = h('textarea', { class: 'iw-json mono', spellcheck: 'false', 'aria-label': title });
    text.value = pretty(data);
    editor(title, h('div', {}, h('p', { class: 'iw-hint' }, 'Le JSON du format v1 (docs/instruments-profils.md) ; l\'outil le vérifie à l\'enregistrement.'), text),
      () => JSON.parse(text.value), submit, null);
  }

  function editProfile(draft, replace) {
    if (!draft || typeof draft !== 'object' || Array.isArray(draft)) {
      editJson('Profil (JSON)', draft, (v) => save(v, replace));
      return;
    }
    const keys = [['id', 'Identifiant', 'minuscules, chiffres, « . », « _ », « - »'], ['name', 'Nom'], ['manufacturer', 'Fabricant'], ['model', 'Modèle'],
      ['kind', 'Famille', 'dmm, oscilloscope, function_generator, power_supply, other…'], ['protocol', 'Protocole', 'scpi, ou celui du constructeur']];
    const inputs = keys.map(([key, label, hint]) => {
      const el = h('input', { spellcheck: 'false', value: String(draft[key] ?? ''), readonly: replace && key === 'id' });
      el.addEventListener('input', () => {
        draft[key] = el.value;
      });
      return labelled(label, el, hint);
    });
    const transport = h('textarea', { class: 'mono', rows: 7, spellcheck: 'false', 'aria-label': 'Transport' });
    transport.value = pretty(draft.transport ?? {});
    const sources = h('textarea', { class: 'mono', rows: 4, spellcheck: 'false', 'aria-label': 'Sources' });
    sources.value = pretty(draft.sources ?? {});
    const fromConsole = button('Reprendre les réglages de la console', () => {
      const s = consoleBox.settings();
      transport.value = pretty({
        type: s.type, ...(s.type === 'tcp' ? { port: s.port } : {}),
        ...(s.type !== 'tcp' ? { baudRate: s.baudRate, dataBits: s.dataBits, stopBits: s.stopBits, parity: s.parity, flowControl: s.flowControl, dtr: s.dtr, rts: s.rts } : {}),
        txTerminator: s.txTerminator, rxTerminator: s.rxTerminator === '' ? null : s.rxTerminator, timeoutMs: s.timeoutMs, skipEmpty: s.skipEmpty,
      });
    });
    const read = () => {
      draft.transport = JSON.parse(transport.value);
      draft.sources = JSON.parse(sources.value);
      return draft;
    };
    const submit = (v) => {
      if (replace && v.id !== memory.profile) throw new Error('L\'identifiant d\'un profil ne change pas : dupliquez-le.');
      return save(v, replace);
    };
    editor(replace ? `Modifier le profil « ${draft.name} »` : 'Nouveau profil',
      h('div', { class: 'iw-form' }, inputs,
        h('p', { class: 'iw-hint' }, `${(draft.commands || []).length} commandes · révision ${draft.revision}`),
        labelled('Transport conseillé (JSON)', transport, 'type : serial, tcp ou visa ; baudRate, dataBits, stopBits, parity, txTerminator, rxTerminator (null : fin de message VISA), timeoutMs…'),
        h('div', { class: 'iw-bar' }, fromConsole),
        labelled('Sources (JSON)', sources, 'un nom pour chaque document : { "manuel": "https://…" }')),
      read, submit, (v) => editJson(replace ? 'Profil (JSON)' : 'Nouveau profil (JSON)', v, (w) => save(w, replace)));
  }

  function editCommand(draft, original) {
    const p = profile();
    const submit = async (value) => {
      const next = clone(p);
      if (original) next.commands[next.commands.findIndex((x) => x.id === original.id)] = value;
      else next.commands.push(value);
      next.revision += 1;
      next.hardwareTested = false;
      await save(next, true);
      command = null;
    };
    if (!draft || typeof draft !== 'object' || Array.isArray(draft)) {
      editJson('Commande (JSON)', draft, submit);
      return;
    }
    const text = (key, label, hint) => {
      const el = h('input', { spellcheck: 'false', value: String(draft[key] ?? ''), class: key === 'template' ? 'mono' : '' });
      el.addEventListener('input', () => {
        draft[key] = el.value;
      });
      return labelled(label, el, hint);
    };
    const pick = (key, label, options, onPick = () => {}) => {
      const el = h('select', {}, options.map(([v, t]) => h('option', { value: v }, t)));
      el.value = draft[key];
      el.addEventListener('change', () => {
        draft[key] = el.value;
        onPick(el.value);
      });
      return labelled(label, el);
    };
    const allow = h('input', { type: 'checkbox' });
    allow.checked = draft.allowExecution === true;
    allow.addEventListener('change', () => {
      draft.allowExecution = allow.checked;
    });
    const params = h('textarea', { class: 'mono', rows: 6, spellcheck: 'false', 'aria-label': 'Paramètres' });
    params.value = pretty(draft.parameters ?? []);
    const response = h('textarea', { class: 'mono', rows: 2, spellcheck: 'false', 'aria-label': 'Réponse' });
    response.value = pretty(draft.response ?? { mode: 'none' });
    const read = () => {
      draft.parameters = JSON.parse(params.value);
      draft.response = JSON.parse(response.value);
      return draft;
    };
    editor(original ? `Modifier « ${draft.label} »` : 'Nouvelle commande',
      h('div', { class: 'iw-form' },
        text('id', 'Identifiant'), text('label', 'Libellé'), text('category', 'Catégorie'),
        text('template', 'Modèle', 'chaque paramètre s\'écrit {nom} : SOUR{ch}:FREQ {freq}'),
        pick('operation', 'Opération', [['query', 'Question (une réponse revient)'], ['write', 'Écriture']]),
        pick('effect', 'Effet', [['read', 'Ne change rien'], ['state_change', 'Change l\'état de l\'instrument']]),
        pick('verification', 'Vérification', Object.entries(VERIFICATION), (v) => {
          if (v === 'generic' || v === 'candidate') {
            allow.checked = false;
            draft.allowExecution = false;
          }
        }),
        labelled('Exécutable', h('span', { class: 'iw-check' }, allow, 'se pose d\'un clic dans un VI'), 'documentée ou essayée seulement'),
        text('notes', 'Notes'), text('source', 'Source', 'le nom d\'une source du profil'),
        labelled('Paramètres (JSON)', params, '[{ "name": "freq", "type": "number", "min": 0, "unit": "Hz", "example": "1000" }] ; types : number, integer, string, enum (avec « values »), boolean'),
        labelled('Réponse (JSON)', response, '{ "mode": "none" | "ack" | "data", "type": "string" | "number" | "integer" | "bytes" | "boolean" }')),
      read, submit, (v) => editJson('Commande (JSON)', v, submit));
  }

  // --- démarrage ------------------------------------------------------------------------------

  try {
    catalog = await api.instruments();
  } catch (e) {
    fail(e);
    body.replaceChildren(h('p', {}, 'La bibliothèque n\'a pas pu être lue.'));
    return;
  }
  consoleBox = consolePanel({
    workspace: catalog.workspace,
    profile: profile(),
    onState: (s) => {
      session.textContent = s.connected ? `connecté : ${s.config.type === 'tcp' ? `${s.config.address}:${s.config.port}` : s.config.address}` : 'déconnecté';
      session.classList.toggle('on', !!s.connected);
    },
  });
  showTab(tab || memory.tab);
}
