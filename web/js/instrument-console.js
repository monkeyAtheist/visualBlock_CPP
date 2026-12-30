// instrument-console.js — la console des instruments (0.30) : ouvrir une session depuis l'éditeur, y
// envoyer des commandes à la main, lire ce qui revient, avant de les mettre dans un VI.
//
// La session vit dans l'outil, une seule à la fois : elle reste ouverte quand la fenêtre se ferme, et
// jusqu'à « Déconnecter » (ou un changement de workspace). Le journal, les commandes déjà envoyées et
// les derniers réglages survivent aussi à la fenêtre, le temps que la page reste ouverte.

import { api } from './api.js';
import { h } from './util.js';
import { TERMINATORS, sessionSettings, consoleMode, VERIFICATION } from './instrument-profiles.js';

const memory = { log: [], sent: [], settings: null };
const LOG_MAX = 500;
const SENT_MAX = 50;

const LINKS = [['serial', 'Port série (COM, USB-série)'], ['tcp', 'TCP (réseau)'], ['visa', 'VISA (USB, GPIB, réseau)']];
const MODES = [
  ['query', 'Interroger'], ['write', 'Écrire'], ['ack', 'Écrire et lire l\'acquittement'], ['read', 'Lire une réponse'],
  ['block', 'Interroger, réponse binaire'], ['clear', 'Vider l\'entrée'],
];
const RATES = [1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600];

const option = ([value, label]) => h('option', { value: String(value) }, label);
function choice(id, options, value) {
  const el = h('select', { id }, options.map(option));
  el.value = String(value);
  return el;
}
const labelled = (text, control, cls = '') => h('label', { class: 'ic-field' + (cls ? ' ' + cls : '') }, h('span', {}, text), control);
const ticked = (box, text, title = null) => h('label', { class: 'ic-check', title }, box, text);

// Une ressource VISA de port série : ses réglages s'appliquent.
const serialResource = (address) => /^(asrl|com)/i.test(address.trim());

const clock = () => new Date().toLocaleTimeString('fr-FR', { hour12: false }) + '.' + String(new Date().getMilliseconds()).padStart(3, '0');

// La console, à placer dans la fenêtre des instruments. workspace : celui de l'outil ; profile : le
// profil choisi dans la bibliothèque, dont les réglages servent à défaut des derniers employés ;
// onState(état) : la session change (connected, config). Rend { el, prepare, refresh }.
export function consolePanel({ workspace, profile, onState = () => {} }) {
  let state = { connected: false };
  let busy = false;
  let prepared = null;   // la commande du profil préparée dans la ligne de commande
  let recall = -1;       // la commande rappelée par ↑ et ↓

  const start = memory.settings || sessionSettings(profile);

  // --- réglages ---
  const link = choice('ic-link', LINKS, start.type);
  const address = h('input', { id: 'ic-address', class: 'mono', spellcheck: 'false', autocomplete: 'off', list: 'ic-found', value: start.address || '' });
  const found = h('datalist', { id: 'ic-found' });
  const search = h('button', { type: 'button', class: 'btn', title: 'Chercher les ports série, ou les ressources que VISA voit' }, 'Chercher');
  const port = h('input', { id: 'ic-port', type: 'number', min: 1, max: 65535, value: start.port });
  const rate = h('input', { id: 'ic-baud', type: 'number', min: 50, max: 4000000, list: 'ic-rates', value: start.baudRate });
  const rates = h('datalist', { id: 'ic-rates' }, RATES.map((r) => h('option', { value: String(r) })));
  const bits = choice('ic-bits', [[8, '8'], [7, '7'], [6, '6'], [5, '5']], start.dataBits);
  const stop = choice('ic-stop', [[1, '1'], [2, '2']], start.stopBits);
  const parity = choice('ic-parity', [['none', 'Aucune'], ['even', 'Paire'], ['odd', 'Impaire']], start.parity);
  const flow = choice('ic-flow', [['none', 'Aucun'], ['rtscts', 'Matériel (RTS/CTS)'], ['xonxoff', 'Logiciel (XON/XOFF)']], start.flowControl);
  const dtr = h('input', { id: 'ic-dtr', type: 'checkbox' });
  dtr.checked = start.dtr;
  const rts = h('input', { id: 'ic-rts', type: 'checkbox' });
  rts.checked = start.rts;
  const timeout = h('input', { id: 'ic-timeout', type: 'number', min: 1, max: 600000, value: start.timeoutMs });
  const tx = choice('ic-tx', TERMINATORS, start.txTerminator);
  const rx = choice('ic-rx', [...TERMINATORS.slice(0, 3), ['', 'Fin de message VISA']], start.rxTerminator);
  const skip = h('input', { id: 'ic-skip', type: 'checkbox' });
  skip.checked = start.skipEmpty;
  const connect = h('button', { type: 'button', class: 'btn primary' }, 'Connecter');
  const disconnect = h('button', { type: 'button', class: 'btn' }, 'Déconnecter');

  // À qui l'on parle, et le bouton qui ouvre la session, sur la première ligne ; dessous, les réglages de la liaison.
  const tcpField = labelled('Port TCP', port, 'narrow');
  const serialFields = h('div', { class: 'ic-row ic-serial' },
    labelled('Débit (bauds)', rate), rates, labelled('Bits de données', bits), labelled('Bits de stop', stop), labelled('Parité', parity),
    labelled('Contrôle de flux', flow), ticked(dtr, 'DTR levée', 'La ligne DTR, levée à l\'ouverture du port'), ticked(rts, 'RTS levée', 'La ligne RTS, levée à l\'ouverture du port'));
  const settings = h('fieldset', { class: 'ic-settings' },
    h('legend', {}, 'Session'),
    h('div', { class: 'ic-row' }, labelled('Liaison', link, 'link'), labelled('Adresse ou ressource', h('span', { class: 'ic-address' }, address, search), 'wide'), found,
      tcpField, connect, disconnect),
    serialFields,
    h('div', { class: 'ic-row' }, labelled('Délai (ms)', timeout), labelled('Terminaison des commandes', tx), labelled('Terminaison des réponses', rx),
      ticked(skip, 'Sauter les lignes vides')));

  // --- ligne de commande ---
  const mode = choice('ic-mode', MODES, 'query');
  const command = h('input', { id: 'ic-command', class: 'mono', spellcheck: 'false', autocomplete: 'off', placeholder: '*IDN?', 'aria-label': 'Commande' });
  const append = h('input', { id: 'ic-append', type: 'checkbox' });
  append.checked = true;
  const send = h('button', { type: 'button', class: 'btn primary' }, 'Envoyer');
  const notice = h('p', { class: 'ic-notice', role: 'status' });
  const line = h('div', { class: 'ic-command' }, mode, command, h('label', { class: 'ic-check', title: 'Ajouter la terminaison des commandes, si la commande ne la porte pas déjà' }, append, 'terminaison'), send);

  // --- journal ---
  const hex = h('input', { id: 'ic-hex', type: 'checkbox' });
  const log = h('pre', { class: 'ic-log', 'aria-label': 'Journal de la console', tabindex: '0' });
  const clearLog = h('button', { type: 'button', class: 'mini' }, 'Effacer');
  const saveLog = h('button', { type: 'button', class: 'mini' }, 'Enregistrer');
  const status = h('span', { class: 'ic-status' });

  const el = h('div', { class: 'ic-panel' }, settings,
    h('div', { class: 'ic-exchange' }, line, notice,
      h('div', { class: 'ic-log-bar' }, h('strong', {}, 'Journal'), status, h('span', { class: 'ic-spacer' }),
        h('label', { class: 'ic-check' }, hex, 'octets en hexadécimal'), clearLog, saveLog),
      log));

  const config = () => ({
    type: link.value, address: address.value.trim(), port: Number(port.value), baudRate: Number(rate.value), dataBits: Number(bits.value),
    stopBits: Number(stop.value), parity: parity.value, flowControl: flow.value, dtr: dtr.checked, rts: rts.checked,
    timeoutMs: Number(timeout.value), txTerminator: tx.value, rxTerminator: rx.value, skipEmpty: skip.checked,
  });
  const load = (c) => {
    link.value = c.type;
    address.value = c.address;
    port.value = c.port;
    rate.value = c.baudRate;
    bits.value = String(c.dataBits);
    stop.value = String(c.stopBits);
    parity.value = c.parity;
    flow.value = c.flowControl;
    dtr.checked = c.dtr;
    rts.checked = c.rts;
    timeout.value = c.timeoutMs;
    tx.value = c.txTerminator;
    rx.value = c.rxTerminator;
    skip.checked = c.skipEmpty;
  };

  function write(kind, text, bytes = '', time = clock()) {
    memory.log.push({ time, kind, text, bytes });
    if (memory.log.length > LOG_MAX) memory.log.splice(0, memory.log.length - LOG_MAX);
    show();
  }
  const SIGNS = { tx: '→', rx: '←', error: '!', info: '·' };
  function logText() {
    return memory.log.map((e) => {
      const bytes = hex.checked && e.bytes ? '   [' + e.bytes.match(/../g).join(' ') + ']' : '';
      return `${e.time}  ${SIGNS[e.kind]}  ${e.text}${bytes}`;
    }).join('\n');
  }
  function show() {
    log.replaceChildren(...memory.log.map((e) => {
      const bytes = hex.checked && e.bytes ? '   [' + e.bytes.match(/../g).join(' ') + ']' : '';
      return h('span', { class: 'ic-' + e.kind }, `${e.time}  ${SIGNS[e.kind]}  ${e.text}${bytes}\n`);
    }));
    log.scrollTop = log.scrollHeight;
  }

  function update() {
    const connected = !!state.connected;
    const serial = link.value === 'serial' || (link.value === 'visa' && serialResource(address.value));
    tcpField.hidden = link.value !== 'tcp';
    serialFields.hidden = !serial;
    search.hidden = link.value === 'tcp';
    // « Fin de message » n'existe qu'avec VISA.
    rx.querySelector('option[value=""]').disabled = link.value !== 'visa';
    if (link.value !== 'visa' && rx.value === '') rx.value = '\n';
    for (const c of [link, address, search, port, rate, bits, stop, parity, flow, dtr, rts, timeout, tx, rx, skip]) c.disabled = busy || connected;
    connect.disabled = busy || connected;
    connect.hidden = connected;
    disconnect.disabled = busy || !connected;
    disconnect.hidden = !connected;
    const needsText = !['read', 'clear'].includes(mode.value);
    command.disabled = busy || !needsText;
    append.disabled = busy || !needsText;
    mode.disabled = busy;
    send.disabled = busy || !connected || (needsText && !command.value.trim());
    // Connecté ou non, et à quoi : l'en-tête de la fenêtre le dit.
    status.textContent = busy ? 'opération en cours…' : '';
    if (prepared && prepared.text !== command.value) prepared = null;
    notice.textContent = !prepared ? ''
      : prepared.command.allowExecution ? `${prepared.command.label} — ${VERIFICATION[prepared.command.verification]}.`
        : `${prepared.command.label} — ${VERIFICATION[prepared.command.verification].toLowerCase()} : à vérifier dans la documentation de l'instrument avant de l'envoyer.`;
    notice.className = 'ic-notice' + (prepared && !prepared.command.allowExecution ? ' warn' : '');
  }

  // Une requête à la console de l'outil. Ses réponses disent l'état de la session ; un refus (requête
  // incorrecte, session expirée) arrive en erreur.
  // Une erreur de communication est écrite au journal ici, sauf pour un échange : celui qui l'a demandé
  // l'écrit après ce qui est parti.
  async function call(action, data = {}) {
    if (busy) return null;
    busy = true;
    update();
    try {
      const r = await api.instrumentConsole(workspace, action, data);
      state = r;
      if (r.config) load(r.config);
      if (!r.ok && action !== 'exchange') write('error', r.error);
      onState(state);
      return r;
    } catch (e) {
      write('error', e.message);
      if (e.status === 400 || e.status === 409) {
        try {
          state = await api.instrumentConsole(workspace, 'status');
          onState(state);
        } catch {
          // l'état reste celui d'avant
        }
      }
      return null;
    } finally {
      busy = false;
      update();
    }
  }

  link.addEventListener('change', () => {
    address.value = '';
    found.replaceChildren();
    update();
  });
  for (const c of [address, mode]) c.addEventListener('input', update);
  mode.addEventListener('change', update);
  command.addEventListener('input', () => {
    recall = -1;
    update();
  });
  hex.addEventListener('change', show);
  search.addEventListener('click', async () => {
    const r = await call('discover', { type: link.value });
    if (!r?.resources) return;
    found.replaceChildren(...r.resources.map((v) => h('option', { value: v })));
    if (r.resources.length && !address.value) address.value = r.resources[0];
    write('info', r.resources.length ? `${r.resources.length === 1 ? 'Trouvé' : `${r.resources.length} trouvés`} : ${r.resources.join(', ')}` : 'Rien trouvé.');
    update();
  });
  connect.addEventListener('click', async () => {
    memory.settings = config();
    const r = await call('open', { config: memory.settings });
    if (r?.connected) write('info', `Session ouverte : ${r.config.type === 'tcp' ? `${r.config.address}:${r.config.port}` : r.config.address}`);
  });
  disconnect.addEventListener('click', async () => {
    const r = await call('close', { session: state.session });
    if (r && !r.connected) write('info', 'Session fermée.');
  });
  async function sendNow() {
    if (send.disabled) return;
    const sentAt = clock();   // l'heure de l'envoi, pas celle de la réponse
    const text = command.value;
    const needsText = !['read', 'clear'].includes(mode.value);
    if (needsText && text.trim()) {
      memory.sent = [text, ...memory.sent.filter((t) => t !== text)].slice(0, SENT_MAX);
      recall = -1;
    }
    const r = await call('exchange', { session: state.session, mode: mode.value, command: needsText ? text : '', appendTerminator: append.checked });
    if (!r) return;
    if (r.tx) write('tx', r.txComplete ? r.tx.text : r.tx.text + '   (envoi interrompu)', r.tx.hex, sentAt);
    if (r.rx) write('rx', mode.value === 'block' ? `bloc de ${r.rx.count} octets : ${r.rx.text}` : r.rx.text, r.rx.hex);
    if (!r.ok) write('error', r.error);
    else if (mode.value === 'clear') write('info', 'Entrée vidée.');
  }
  send.addEventListener('click', sendNow);
  command.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      sendNow();
    } else if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && memory.sent.length) {
      e.preventDefault();
      recall = Math.max(-1, Math.min(memory.sent.length - 1, recall + (e.key === 'ArrowUp' ? 1 : -1)));
      command.value = recall < 0 ? '' : memory.sent[recall];
      update();
    }
  });
  clearLog.addEventListener('click', () => {
    memory.log = [];
    show();
  });
  saveLog.addEventListener('click', () => {
    const url = URL.createObjectURL(new Blob([logText() + '\n'], { type: 'text/plain;charset=utf-8' }));
    const a = h('a', { href: url, download: 'console-instruments.log' });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  show();
  update();
  call('status');

  return {
    el,
    // Une commande d'un profil, préparée dans la ligne de commande : son mode, son texte.
    prepare(cmd, text) {
      prepared = { command: cmd, text };
      mode.value = consoleMode(cmd);
      command.value = text;
      update();
      command.focus();
    },
    // Les réglages d'un profil, si aucune session n'est ouverte.
    useProfile(p) {
      if (state.connected || busy) return;
      load({ ...config(), ...sessionSettings(p), address: address.value });
      update();
    },
    focus() {
      (state.connected ? command : address).focus();
    },
    // Les réglages tels qu'ils sont saisis (un profil les reprend).
    settings: config,
  };
}
