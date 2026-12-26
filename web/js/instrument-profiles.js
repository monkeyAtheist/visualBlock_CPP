// instrument-profiles.js — les profils d'instruments (0.30), sans rien afficher : écrire une commande
// d'après son modèle et ses paramètres, choisir le bloc qui l'envoie, reprendre les réglages conseillés
// d'une session. La fenêtre des instruments s'en sert, et ses essais (tests/instruments.test.mjs).
//
// Un profil (docs/instruments-profils.md) donne des commandes ; une commande, un modèle où chaque
// paramètre s'écrit {nom} : « SOUR{ch}:FREQ {freq} ». Le profil dit aussi ce que vaut chaque commande :
// générique, documentée par le constructeur, à vérifier, ou essayée sur l'instrument. Seules les
// commandes documentées ou essayées peuvent être déclarées exécutables : les autres s'essaient dans la
// console, mais ne se posent pas d'un clic dans un VI.

export const VERIFICATION = {
  generic: 'Générique',
  documented: 'Documentée',
  candidate: 'À vérifier',
  tested: 'Essayée sur l\'instrument',
};

// Les terminaisons, telles que les listes les proposent.
export const TERMINATORS = [['\n', 'LF (\\n)'], ['\r\n', 'CR LF (\\r\\n)'], ['\r', 'CR (\\r)'], ['', 'Aucune']];

// Le texte d'un paramètre dans la commande ; lève une erreur, en français, si la valeur ne convient pas.
// Un nombre s'écrit avec un point décimal, quelle que soit la langue du système.
export function parameterText(p, value) {
  const text = String(value ?? '');
  if (p.values && !p.values.some((v) => String(v) === text)) throw new Error(`${p.name} : valeur non prévue (${p.values.join(', ')})`);
  if (p.type === 'number' || p.type === 'integer') {
    if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(text.trim())) throw new Error(`${p.name} : un nombre est attendu, avec un point décimal`);
    const n = Number(text);
    if (!Number.isFinite(n) || (p.type === 'integer' && !Number.isSafeInteger(n))) throw new Error(`${p.name} : ${p.type === 'integer' ? 'un entier' : 'un nombre'} est attendu`);
    if (p.min != null && n < p.min) throw new Error(`${p.name} : ${p.min} au moins`);
    if (p.max != null && n > p.max) throw new Error(`${p.name} : ${p.max} au plus`);
    if (p.format === 'zero_pad_14') {
      if (!Number.isSafeInteger(n) || n < 0 || n >= 1e14) throw new Error(`${p.name} : un entier positif de 14 chiffres au plus`);
      return String(n).padStart(14, '0');
    }
    return String(n);
  }
  if (p.type === 'boolean') {
    if (text !== 'true' && text !== 'false') throw new Error(`${p.name} : true ou false`);
    return text === 'true' ? '1' : '0';
  }
  if (p.pattern && !new RegExp(p.pattern).test(text)) throw new Error(`${p.name} : la forme attendue est ${p.pattern}`);
  if (/[\r\n\0]/.test(text)) throw new Error(`${p.name} : pas de fin de ligne dans un paramètre`);
  return text;
}

// La valeur d'exemple d'un paramètre : celle du profil, sa première valeur permise, ou rien.
export function exampleValue(p) {
  return String(p.example ?? p.values?.[0] ?? (p.type === 'boolean' ? 'false' : ''));
}

// La commande écrite, sans terminaison, d'après les valeurs des paramètres ({ nom: texte }).
export function renderCommand(command, values) {
  const texts = new Map(command.parameters.map((p) => [p.name, parameterText(p, values[p.name])]));
  return command.template.replace(/\{([^{}]+)\}/g, (_, name) => texts.get(name));
}

// Un texte dans un format de « Formater » : % et \ doublés, les caractères de contrôle échappés.
const formatText = (s) => s.replace(/\\/g, '\\\\').replace(/%/g, '%%').replace(/\n/g, '\\n').replace(/\r/g, '\\r').replace(/\t/g, '\\t');

// Le format d'un « Formater » qui écrit la commande à l'exécution : une entrée par paramètre cité, dans
// l'ordre du modèle. Un nombre s'écrit %.15g, un entier ou un booléen %d, un texte %s ; les 14 chiffres
// du FY6900, %014.0f, depuis un flottant (exact jusqu'à 2^53). Les bornes et les valeurs permises du
// profil ne sont pas vérifiées à l'exécution : au VI de s'en charger.
export function commandFormat(command) {
  const params = new Map(command.parameters.map((p) => [p.name, p]));
  let out = '';
  let at = 0;
  for (const m of command.template.matchAll(/\{([^{}]+)\}/g)) {
    out += formatText(command.template.slice(at, m.index));
    const p = params.get(m[1]);
    out += p.format === 'zero_pad_14' ? '%014.0f' : p.type === 'number' ? '%.15g' : p.type === 'integer' || p.type === 'boolean' ? '%d' : '%s';
    at = m.index + m[0].length;
  }
  return out + formatText(command.template.slice(at));
}

// Un littéral de chaîne C/C++ : les caractères de contrôle échappés, en octal s'ils n'ont pas de nom
// (un \x avalerait les chiffres qui suivent).
export function cppLiteral(text) {
  const named = { '\\': '\\\\', '"': '\\"', '\n': '\\n', '\r': '\\r', '\t': '\\t' };
  return '"' + [...text].map((c) => {
    if (named[c]) return named[c];
    const code = c.charCodeAt(0);
    return code < 32 || code === 127 ? '\\' + code.toString(8).padStart(3, '0') : c;
  }).join('') + '"';
}

// La liaison qu'un profil conseille : « serial », « tcp », « visa », ou '' s'il ne le dit pas.
export function linkOf(profile) {
  const t = String(profile?.transport?.type ?? '').toLowerCase();
  if (t.includes('visa')) return 'visa';
  if (/serial|rs232|rs-232|uart|com/.test(t)) return 'serial';
  if (/tcp|lan|socket|ethernet|network|réseau/.test(t)) return 'tcp';
  return '';
}

// Les réglages d'une session d'après le profil, sous les noms de la console (l'API des instruments).
// Ce que le profil ne dit pas prend la valeur la plus courante.
export function sessionSettings(profile) {
  const t = profile?.transport || {};
  const link = linkOf(profile);
  const text = (v, fallback) => (typeof v === 'string' ? v : fallback);
  // Une terminaison des réponses nulle : la fin de message de VISA, qui n'existe qu'avec VISA.
  let rx = t.rxTerminator === null ? '' : text(t.rxTerminator, '\n');
  if (rx === '' && link !== 'visa') rx = '\n';
  return {
    type: link || 'serial',
    port: Number.isInteger(t.port) ? t.port : 5025,
    baudRate: Number.isInteger(t.baudRate) ? t.baudRate : 115200,
    dataBits: Number.isInteger(t.dataBits) ? t.dataBits : 8,
    stopBits: t.stopBits === 2 ? 2 : 1,
    parity: ['none', 'even', 'odd'].includes(t.parity) ? t.parity : 'none',
    flowControl: ['none', 'rtscts', 'xonxoff'].includes(t.flowControl) ? t.flowControl : 'none',
    dtr: t.dtr !== false,
    rts: t.rts !== false,
    timeoutMs: Number.isInteger(t.timeoutMs) ? t.timeoutMs : 3000,
    txTerminator: text(t.txTerminator, '\n'),
    rxTerminator: rx,
    // Le FY6900 acquitte chaque écriture d'une ligne vide : la réponse à une question vient après.
    skipEmpty: t.skipEmpty === true || t.trailingEmptyLines != null,
  };
}

// Les propriétés d'un bloc « Ouvrir l'instrument » réglé d'après le profil ; la ressource reste à saisir.
export function openProps(profile) {
  const s = sessionSettings(profile);
  return {
    transport: s.type, resource: '', port: s.port, baud: s.baudRate, bits: s.dataBits, stop: s.stopBits, parity: s.parity,
    flow: s.flowControl, dtr: s.dtr, rts: s.rts, timeout: s.timeoutMs, tx: s.txTerminator, rx: s.rxTerminator, skip: s.skipEmpty,
  };
}

// Le bloc qui envoie une commande, et le mode de la console qui l'essaie : une réponse binaire, un
// acquittement, une réponse, ou rien.
export function blockFor(command) {
  return { block: 'instrument.query_block', ack: 'instrument.ack', query: 'instrument.query', write: 'instrument.write' }[consoleMode(command)];
}

export function consoleMode(command) {
  const r = command?.response || {};
  if (r.type === 'bytes') return 'block';
  if (r.mode === 'ack') return 'ack';
  if (command?.operation === 'query' || r.mode === 'data') return 'query';
  return 'write';
}

// Une commande correspond-elle à la recherche ? Le texte cherché dans le libellé, le modèle, la
// catégorie, les notes et l'identifiant, sans tenir compte des majuscules ni des accents.
const fold = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
export function matches(command, { query = '', category = '', verification = '' } = {}) {
  if (category && command.category !== category) return false;
  if (verification && command.verification !== verification) return false;
  const words = fold(query).split(/\s+/).filter(Boolean);
  const where = fold([command.label, command.template, command.category, command.notes, command.id].join(' '));
  return words.every((w) => where.includes(w));
}

// --- vérifications ------------------------------------------------------------------------------
// Les fautes les plus courantes d'un profil ou d'une commande, dites avant d'enregistrer ; l'outil
// (src/instruments.cpp) les vérifie toutes de nouveau. Rendent le message, ou null.

const isText = (v) => typeof v === 'string' && v.trim() !== '';

export function commandProblem(c) {
  if (!c || typeof c !== 'object' || Array.isArray(c)) return 'Une commande est un objet JSON.';
  const who = `Commande « ${c.id || '?'} »`;
  for (const [key, name] of [['id', 'identifiant'], ['label', 'libellé'], ['category', 'catégorie'], ['template', 'modèle'], ['source', 'source']]) {
    if (!isText(c[key])) return `${who} : ${name} manquant.`;
  }
  if (!Array.isArray(c.parameters)) return `${who} : « parameters » doit être une liste (vide s'il n'y en a pas).`;
  const names = new Set();
  for (const p of c.parameters) {
    if (!p || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(p.name ?? '')) return `${who} : nom de paramètre incorrect (lettres, chiffres et _, sans chiffre en tête).`;
    if (names.has(p.name)) return `${who} : le paramètre « ${p.name} » est déclaré deux fois.`;
    if (!['number', 'integer', 'string', 'enum', 'boolean'].includes(p.type)) return `${who}, paramètre « ${p.name} » : type inconnu (number, integer, string, enum ou boolean).`;
    if (p.type === 'enum' && !(Array.isArray(p.values) && p.values.length)) return `${who}, paramètre « ${p.name} » : une énumération doit donner ses valeurs (« values »).`;
    names.add(p.name);
  }
  const used = new Set();
  for (const m of c.template.matchAll(/\{([^{}]*)\}/g)) {
    if (!names.has(m[1])) return `${who} : le modèle cite {${m[1]}}, qui n'est pas un paramètre déclaré.`;
    used.add(m[1]);
  }
  for (const name of names) if (!used.has(name)) return `${who} : le paramètre « ${name} » n'apparaît pas dans le modèle.`;
  if ((c.verification === 'generic' || c.verification === 'candidate') && c.allowExecution) {
    return `${who} : une commande générique ou à vérifier ne peut pas être déclarée exécutable.`;
  }
  return null;
}

export function profileProblem(p) {
  if (!p || typeof p !== 'object' || Array.isArray(p)) return 'Un profil est un objet JSON.';
  if (!/^[a-z0-9_.-]{1,128}$/.test(p.id ?? '')) return 'Identifiant de profil incorrect : minuscules, chiffres, « . », « _ », « - ».';
  for (const [key, name] of [['name', 'nom'], ['kind', 'famille'], ['protocol', 'protocole']]) {
    if (!isText(p[key])) return `Profil « ${p.id} » : ${name} manquant.`;
  }
  if (!p.transport || typeof p.transport !== 'object' || Array.isArray(p.transport)) return `Profil « ${p.id} » : le transport est un objet JSON.`;
  if (!p.sources || typeof p.sources !== 'object' || Array.isArray(p.sources)) return `Profil « ${p.id} » : les sources sont un objet JSON.`;
  if (!Array.isArray(p.commands)) return `Profil « ${p.id} » : « commands » doit être une liste.`;
  const ids = new Set();
  for (const c of p.commands) {
    const problem = commandProblem(c);
    if (problem) return problem;
    if (ids.has(c.id)) return `Profil « ${p.id} » : deux commandes portent l'identifiant « ${c.id} ».`;
    ids.add(c.id);
  }
  return null;
}

// Un profil personnel tout neuf, et une commande toute neuve.
export function newProfile() {
  return {
    format: 'filaire-instrument-profile', schemaVersion: 1, id: 'perso.instrument', name: 'Nouvel instrument', manufacturer: '', model: '',
    kind: 'other', protocol: 'scpi', revision: 1, sources: {}, hardwareTested: false, transport: { type: 'unspecified' }, commands: [],
  };
}

export function newCommand() {
  return {
    id: 'nouvelle_commande', category: 'Système', label: 'Nouvelle commande', template: '*IDN?', operation: 'query', parameters: [],
    response: { mode: 'data', type: 'string' }, verification: 'candidate', source: 'user', allowExecution: false, effect: 'read',
  };
}
