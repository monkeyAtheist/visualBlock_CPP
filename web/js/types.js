// types.js — les types de données vus par l'éditeur, et la saisie de leurs valeurs.
//
// Un type s'écrit comme dans les fichiers : « f64 », « i32 », « bool », « string », « c64 » (un nombre
// complexe, 0.17) ; suivi de « [] » pour un tableau (« f64[] ») et d'autant de « [] » que de dimensions
// (« f64[][] »). Les blocs génériques déclarent « num » (un nombre) ou « any » (n'importe quoi) ;
// « unknown » : pas encore connu. Un complexe vaut [réel, imaginaire] et s'écrit 1+2i. « mat » est une
// matrice de flottants (0.19) : une valeur à part entière, qui ne forme pas de tableau, et qui s'écrit et
// se saisit comme un tableau à deux dimensions, toutes ses lignes de même longueur. « instrument_session »
// est une session d'instrument (0.30) : une poignée sur une liaison, sans valeur à saisir, qui part fermée
// et ne forme pas de tableau. Les références (0.33) de même : « queue<f64> », une file d'attente de
// flottants, « notifier<string[]> », un notificateur de tableaux de chaînes, et « stop_token » (un jeton
// d'arrêt), « mutex » (un verrou), « semaphore », « barrier » ; depuis la 0.34, « rwlock » (un verrou
// lecteurs-écrivain) et « counter » (un compteur atomique). Elles partent non créées. Depuis la 0.35, celles
// de la famille Liaisons : « link » (une liaison), « listener » (une écoute), « udp » (un socket UDP), qui
// partent fermées. Depuis la 0.36, celles de la famille Web : « web_session » (une session web),
// « web_server » (un serveur HTTP), « web_request » (une requête reçue). Depuis la 0.37, « ssh » (une
// connexion SSH), de la famille Liaisons. Depuis la 0.48, « window » (une fenêtre de Windows), de la famille Système :
// elle part vide, « aucune fenêtre ». Depuis la 0.50, « image », de la famille Image : une valeur (elle se copie, se
// compare, se range dans une file, un cluster), sans valeur à saisir (elle part vide, « image vide »), qui ne forme
// pas de tableau. Depuis la 0.52, « sound », de la famille Son : une valeur comme l'image (« son vide »).
// Depuis la 0.38, les types nommés du projet, des clusters : « Mesure », « Mesure[] », « queue<Mesure> ». Leur
// nom commence par une majuscule : les mots en minuscules restent aux types de base. Un cluster est une
// valeur, qui forme des tableaux et se range dans une file ; il n'a pas de valeur à saisir : il part des
// valeurs initiales de ses champs, déclarées dans la page des types.
// Depuis la 0.39, les entiers de 8 à 64 bits, signés (« i8 », « i16 », « i64 ») ou non (« u8 », « u16 », « u32 »,
// « u64 »), et le flottant simple (« f32 ») : des nombres comme « i32 » et « f64 », de la couleur des entiers et
// de celle des flottants. Un entier de 64 bits qu'un nombre de JavaScript ne porte pas exactement (au-delà de
// 2^53) s'écrit dans les fichiers comme une chaîne de chiffres ; l'éditeur le calcule en BigInt. « int » est la
// broche générique des blocs de bits : un entier de n'importe lequel de ces types.
// Et les énumérations, seconde sorte de types nommés du projet : « État ». Rien dans son nom ne distingue une
// énumération d'un cluster : c'est le projet qui le sait, et le magasin le dit ici (setNamedTypes) pour le projet
// affiché. La valeur d'une énumération est l'identifiant de l'une de ses valeurs ; elle se montre et se saisit
// par son nom.
// Depuis la 0.56, le dictionnaire : « dict<string,f64> », des clés (une chaîne ou un entier) vers des valeurs d'un type
// (une valeur, un tableau, un cluster, une image…, mais pas un dictionnaire). Une valeur, qui se copie et se compare, et ne
// forme pas de tableau. Les blocs de la famille Dictionnaire déclarent « dict<key,any> » et « key » : sa clé, générique. Un
// dictionnaire de nombres, de booléens ou de chaînes a des entrées à saisir, une par ligne (« U_alim = 5 ») ; les autres
// partent vides. Dans les fichiers, ses entrées sont un objet JSON : une clé entière s'y écrit en chaîne de chiffres.

const BASES = {
  f64: { abbr: 'DBL', label: 'flottant (DBL)', many: 'de flottants (DBL)', cpp: 'double' },
  i32: { abbr: 'I32', label: 'entier (I32)', many: 'd\'entiers (I32)', cpp: 'int32_t' },
  f32: { abbr: 'SGL', label: 'flottant (SGL)', many: 'de flottants (SGL)', cpp: 'float' },
  i8: { abbr: 'I8', label: 'entier (I8)', many: 'd\'entiers (I8)', cpp: 'int8_t' },
  u8: { abbr: 'U8', label: 'entier (U8)', many: 'd\'entiers (U8)', cpp: 'uint8_t' },
  i16: { abbr: 'I16', label: 'entier (I16)', many: 'd\'entiers (I16)', cpp: 'int16_t' },
  u16: { abbr: 'U16', label: 'entier (U16)', many: 'd\'entiers (U16)', cpp: 'uint16_t' },
  u32: { abbr: 'U32', label: 'entier (U32)', many: 'd\'entiers (U32)', cpp: 'uint32_t' },
  i64: { abbr: 'I64', label: 'entier (I64)', many: 'd\'entiers (I64)', cpp: 'int64_t' },
  u64: { abbr: 'U64', label: 'entier (U64)', many: 'd\'entiers (U64)', cpp: 'uint64_t' },
  bool: { abbr: 'TF', label: 'booléen', many: 'de booléens', cpp: 'bool' },
  string: { abbr: 'abc', label: 'chaîne', many: 'de chaînes', cpp: 'std::string' },
  c64: { abbr: 'CDB', label: 'complexe (CDB)', many: 'de complexes (CDB)', cpp: 'flrt::Complex' },
  mat: { abbr: 'MAT', label: 'matrice (DBL)', many: 'de matrices', cpp: 'flrt::Matrix' },
  instrument_session: { abbr: 'INST', label: 'session d\'instrument', many: 'de sessions d\'instrument', cpp: 'flrt::InstrumentSession' },
  queue: { abbr: 'FILE', label: 'file d\'attente', many: 'de files d\'attente', cpp: 'flrt::Queue' },
  notifier: { abbr: 'NOTIF', label: 'notificateur', many: 'de notificateurs', cpp: 'flrt::Notifier' },
  stop_token: { abbr: 'STOP', label: 'jeton d\'arrêt', many: 'de jetons d\'arrêt', cpp: 'flrt::StopToken' },
  mutex: { abbr: 'VERR', label: 'verrou', many: 'de verrous', cpp: 'flrt::Mutex' },
  semaphore: { abbr: 'SEM', label: 'sémaphore', many: 'de sémaphores', cpp: 'flrt::Semaphore' },
  barrier: { abbr: 'BARR', label: 'barrière', many: 'de barrières', cpp: 'flrt::Barrier' },
  rwlock: { abbr: 'L/É', label: 'verrou lecteurs-écrivain', many: 'de verrous lecteurs-écrivain', cpp: 'flrt::RwLock' },
  counter: { abbr: 'CPT', label: 'compteur', many: 'de compteurs', cpp: 'flrt::Counter' },
  link: { abbr: 'LIA', label: 'liaison', many: 'de liaisons', cpp: 'flrt::Link' },
  listener: { abbr: 'ÉCOU', label: 'écoute', many: 'd\'écoutes', cpp: 'flrt::Listener' },
  udp: { abbr: 'UDP', label: 'socket UDP', many: 'de sockets UDP', cpp: 'flrt::Udp' },
  ssh: { abbr: 'SSH', label: 'connexion SSH', many: 'de connexions SSH', cpp: 'flrt::Ssh' },
  web_session: { abbr: 'WEB', label: 'session web', many: 'de sessions web', cpp: 'flrt::WebSession' },
  web_server: { abbr: 'SERV', label: 'serveur HTTP', many: 'de serveurs HTTP', cpp: 'flrt::WebServer' },
  web_request: { abbr: 'REQ', label: 'requête reçue', many: 'de requêtes reçues', cpp: 'flrt::WebRequest' },
  window: { abbr: 'FEN', label: 'fenêtre', many: 'de fenêtres', cpp: 'flrt::Window' },
  image: { abbr: 'IMG', label: 'image', many: 'd\'images', cpp: 'flrt::Image' },
  camera: { abbr: 'CAM', label: 'caméra', many: 'de caméras', cpp: 'flrt::Camera' },
  video: { abbr: 'VID', label: 'vidéo', many: 'de vidéos', cpp: 'flrt::Video' },
  ble: { abbr: 'BLE', label: 'appareil BLE', many: 'd\'appareils BLE', cpp: 'flrt::BleDevice' },
  sound: { abbr: 'SON', label: 'son', many: 'de sons', cpp: 'flrt::Sound' },
  dict: { abbr: '{ }', label: 'dictionnaire', many: 'de dictionnaires', cpp: 'std::map' },
  key: { abbr: 'clé', label: 'clé', many: 'de clés', cpp: 'K' },
  num: { abbr: 'num', label: 'numérique', many: 'de nombres', cpp: 'T' },
  int: { abbr: 'int', label: 'entier', many: 'd\'entiers', cpp: '?' },
  any: { abbr: '?', label: 'quelconque', many: 'de valeurs quelconques', cpp: 'T' },
  unknown: { abbr: '?', label: 'indéterminé', many: '', cpp: '?' },
};

// Un nom de type du projet (0.38) : une majuscule ou une lettre accentuée d'abord, puis des lettres, des
// chiffres, des espaces et « _ - ' . » ; pas d'espace à la fin, 60 octets au plus. La règle du cœur (isTypeName).
const TYPE_NAME = /^[A-Z\u0080-\uffff][A-Za-z0-9\u0080-\uffff _\-'.]*$/;
export const TYPE_NAME_RULE = 'Un nom de type commence par une majuscule et se compose de lettres, de chiffres, d\'espaces et de « _ - \' . ».';
export function isTypeName(name) {
  return typeof name === 'string' && TYPE_NAME.test(name) && !name.endsWith(' ') && new TextEncoder().encode(name).length <= 60;
}

// Les énumérations du projet affiché (0.39) : nom -> ses valeurs, [{ id, name, value }]. Le magasin dit où lire
// la liste des types du projet que l'on regarde (store.js) ; la table se refait quand cette liste change.
let namedSource = () => null;
let namedSeen;
let enumTable = new Map();
let classTable = new Set();   // les classes du projet (0.41), par leur nom
export function setNamedTypes(source) {
  namedSource = source;
  namedSeen = undefined;
}
function enumsNow() {
  const types = namedSource() || null;
  if (types !== namedSeen) {
    namedSeen = types;
    enumTable = new Map((types || []).filter((t) => t.kind === 'enum').map((t) => [t.name, t.values || []]));
    classTable = new Set((types || []).filter((t) => t.kind === 'class').map((t) => t.name));
  }
  return enumTable;
}
function classesNow() {
  enumsNow();
  return classTable;
}

// Ce que l'éditeur sait d'une base : une base de la table, ou un type du projet du nom donné, cluster ou énumération.
function info(base) {
  if (Object.prototype.hasOwnProperty.call(BASES, base)) return BASES[base];
  if (isTypeName(base)) {
    if (classesNow().has(base)) return { abbr: 'OBJ', label: `objet « ${base} »`, many: `d'objets « ${base} »`, cpp: `flrt::Ref<flt::${base}>` };
    return enumsNow().has(base) ? { abbr: 'ENUM', label: `énumération « ${base} »`, many: `d'énumérations « ${base} »`, cpp: 'flt::' + base }
      : { abbr: 'CLU', label: `cluster « ${base} »`, many: `de clusters « ${base} »`, cpp: 'flt::' + base };
  }
  return BASES.unknown;
}

// Les valeurs : les types d'avant la 0.39 d'abord, puis les autres nombres.
const VALUE_TYPES = [['f64', 'Flottant (DBL)'], ['i32', 'Entier (I32)'], ['bool', 'Booléen'], ['string', 'Chaîne'], ['c64', 'Complexe (CDB)'],
  ['mat', 'Matrice (DBL)'],
  ['f32', 'Flottant simple (SGL)'], ['i8', 'Entier 8 bits (I8)'], ['i16', 'Entier 16 bits (I16)'], ['i64', 'Entier 64 bits (I64)'],
  ['u8', 'Entier sans signe 8 bits (U8)'], ['u16', 'Entier sans signe 16 bits (U16)'], ['u32', 'Entier sans signe 32 bits (U32)'],
  ['u64', 'Entier sans signe 64 bits (U64)']];
export const BASE_TYPES = [...VALUE_TYPES, ['image', 'Image'], ['sound', 'Son'], ['instrument_session', 'Session d\'instrument'],
  // Les références (0.33) : une file d'attente et un notificateur ont des éléments, d'un type de valeur.
  ['queue', 'File d\'attente'], ['notifier', 'Notificateur'], ['mutex', 'Verrou'], ['rwlock', 'Verrou lecteurs-écrivain'],
  ['semaphore', 'Sémaphore'], ['barrier', 'Barrière'], ['counter', 'Compteur atomique'], ['stop_token', 'Jeton d\'arrêt'],
  // Celles de la famille Liaisons (0.35), et la connexion SSH (0.37).
  ['link', 'Liaison'], ['listener', 'Écoute'], ['udp', 'Socket UDP'], ['ssh', 'Connexion SSH'],
  // Celles de la famille Web (0.36).
  ['web_session', 'Session web'], ['web_server', 'Serveur HTTP'], ['web_request', 'Requête reçue'],
  // Celle de la famille Système (0.48).
  ['window', 'Fenêtre'],
  // Celles de la famille Vidéo (0.51).
  ['camera', 'Caméra'], ['video', 'Vidéo'],
  // Celle de la famille Bluetooth (0.58).
  ['ble', 'Appareil BLE']];
// Ce que peuvent être les éléments d'une file d'attente ou d'un notificateur : une valeur, une image (0.50) et un son
// (0.52) compris. Ce sont aussi les valeurs d'un dictionnaire (0.56), qui n'est pas parmi elles : il ne se range ni dans une
// file ni dans un autre dictionnaire.
export const ITEM_TYPES = [...VALUE_TYPES, ['image', 'Image'], ['sound', 'Son']];
// Le dictionnaire (0.56), parmi les types d'une variable, d'une globale, d'un champ.
BASE_TYPES.splice(BASE_TYPES.findIndex(([v]) => v === 'image'), 0, ['dict', 'Dictionnaire']);
// Les valeurs d'une constante dictionnaire, qui s'écrivent : des nombres, des booléens, des chaînes.
export const DICT_CONSTANT_VALUES = VALUE_TYPES.filter(([v]) => v !== 'c64' && v !== 'mat');
// Ce que peut être sa clé : une chaîne ou un entier.
export const KEY_TYPES = [['string', 'Chaîne'], ['i32', 'Entier (I32)'], ['i8', 'Entier 8 bits (I8)'], ['i16', 'Entier 16 bits (I16)'],
  ['i64', 'Entier 64 bits (I64)'], ['u8', 'Entier sans signe 8 bits (U8)'], ['u16', 'Entier sans signe 16 bits (U16)'],
  ['u32', 'Entier sans signe 32 bits (U32)'], ['u64', 'Entier sans signe 64 bits (U64)']];
// Les types génériques d'une entrée ou d'une sortie d'un VI (0.55) : le type T que chaque appel déduit de ce qu'il y câble,
// un nombre réel ou n'importe quelle valeur ; « num[] » et « any[] » en font un tableau de T. Le VI devient un VI générique,
// un modèle de fonction en C++. Ils viennent après les autres dans la liste.
export const GENERIC_TYPES = [['num', 'Nombre générique (T)'], ['any', 'Valeur générique (T)']];
export function isGenericType(type) {
  const { base } = splitType(type);
  return base === 'num' || base === 'any';
}
const ROWS = 'f64[][]';   // ce qu'est une matrice pour l'écrire et la saisir
export const MAX_RANK = 4;

// Une file d'attente, un notificateur (0.33) : une référence vers des éléments d'un type.
export const hasItem = (base) => base === 'queue' || base === 'notifier';
// Une liaison, une écoute, un socket UDP (0.35), une connexion SSH (0.37) : les références de la famille Liaisons.
export const isLinkBase = (base) => base === 'link' || base === 'listener' || base === 'udp' || base === 'ssh';
// Une session web, un serveur HTTP, une requête reçue (0.36) : les références de la famille Web.
export const isWebBase = (base) => base === 'web_session' || base === 'web_server' || base === 'web_request';
// Une fenêtre (0.48) : la référence de la famille Système.
export const isSystemBase = (base) => base === 'window';
// Une caméra, une vidéo (0.51) : les références de la famille Vidéo.
export const isVideoBase = (base) => base === 'camera' || base === 'video';
// Un appareil BLE connecté (0.58) : la référence de la famille Bluetooth.
export const isBluetoothBase = (base) => base === 'ble';
// Une référence (0.33) : ses copies désignent le même objet, qui n'a pas de valeur à saisir.
export const isReferenceBase = (base) => hasItem(base) || base === 'stop_token' || base === 'mutex' || base === 'semaphore' || base === 'barrier'
  || base === 'rwlock' || base === 'counter' || isLinkBase(base) || isWebBase(base) || isSystemBase(base) || isVideoBase(base) || isBluetoothBase(base);
const REF = /^(queue|notifier)<(.+)>$/;
// Un dictionnaire (0.56) : « dict<string,f64[]> » ; sa clé ne contient ni virgule ni chevron.
const DICT = /^dict<([^,<>]+),(.+)>$/;
// Ce que peut être sa clé : une chaîne, un entier ; « key », la clé générique des blocs de la famille Dictionnaire.
const isKeyBase = (base) => base === 'string' || isIntBase(base) || base === 'key';

// « f64[][] » -> { base: 'f64', rank: 2 } ; « queue<f64[]> » -> { base: 'queue', rank: 0, item: 'f64[]' } ;
// « dict<string,f64> » -> { base: 'dict', rank: 0, key: 'string', item: 'f64' } (0.56).
export function splitType(type) {
  const dict = typeof type === 'string' ? DICT.exec(type) : null;
  if (dict) {
    // Ses valeurs : une valeur, ou générique ; ni un dictionnaire, ni une référence, ni une session, ni un objet.
    const value = splitType(dict[2]);
    const fits = isKeyBase(dict[1]) && value.base !== 'unknown' && value.base !== 'dict' && value.base !== 'key' && !isReferenceBase(value.base) &&
      value.base !== 'instrument_session' && !classesNow().has(value.base);
    return fits ? { base: 'dict', rank: 0, key: dict[1], item: dict[2] } : { base: 'unknown', rank: 0 };
  }
  const ref = typeof type === 'string' ? REF.exec(type) : null;
  if (ref) {
    // Les éléments : une valeur, ou générique (any, num) ; jamais une référence ni une session.
    const element = splitType(ref[2]);
    const fits = element.base !== 'unknown' && !isReferenceBase(element.base) && element.base !== 'instrument_session';
    return fits ? { base: ref[1], rank: 0, item: ref[2] } : { base: 'unknown', rank: 0 };
  }
  let base = typeof type === 'string' ? type : 'unknown';
  let rank = 0;
  while (base.endsWith('[]')) {
    base = base.slice(0, -2);
    rank++;
  }
  if (isUnarrayable(base) && rank > 0) return { base: 'unknown', rank: 0 };   // pas de tableau de matrices
  if (hasItem(base) || base === 'dict') return { base: 'unknown', rank: 0 };   // une file d'attente sans ses éléments
  return (Object.prototype.hasOwnProperty.call(BASES, base) || isTypeName(base)) && rank <= MAX_RANK ? { base, rank } : { base: 'unknown', rank: 0 };
}

// Un cluster (0.38), ou un tableau de clusters : un type nommé du projet qui n'est ni une énumération ni une classe.
export const isCluster = (type) => isTypeName(splitType(type).base) && !enumsNow().has(splitType(type).base) && !classesNow().has(splitType(type).base);
// Un objet d'une classe du projet (0.41) : une référence à lui. Pas de tableau d'objets.
export const isObject = (type) => classesNow().has(splitType(type).base);
export const isClassName = (name) => classesNow().has(name);
// Une énumération du projet (0.39), ou un tableau de ses valeurs ; ses valeurs, [{ id, name, value }], ou null.
export const isEnum = (type) => enumsNow().has(splitType(type).base);
export const enumValues = (type) => enumsNow().get(splitType(type).base) || null;
// Le nom de la valeur d'une énumération d'après son identifiant ; sans identifiant, celui de la première.
export function enumName(type, id) {
  const values = enumValues(type) || [];
  if (id === null || id === undefined) return values[0]?.name ?? '';
  return values.find((v) => v.id === id)?.name ?? `? (${id})`;
}
// Le nom du type du projet que ce type emploie : le sien, ou celui des éléments d'une file, des valeurs d'un dictionnaire ;
// nul sinon.
export function namedOf(type) {
  const { base, item } = splitType(type);
  return isTypeName(base) ? base : hasItem(base) || base === 'dict' ? namedOf(item) : null;
}

// Une base qui ne forme pas de tableau : la matrice (0.19), la session d'instrument (0.30), une référence (0.33), un
// objet d'une classe du projet (0.41), une image (0.50), un son (0.52), un dictionnaire (0.56).
export const isUnarrayable = (base) => base === 'mat' || base === 'instrument_session' || isReferenceBase(base) || classesNow().has(base) ||
  base === 'image' || base === 'sound' || base === 'dict';

// --- Les dictionnaires (0.56) --------------------------------------------------------------------

// « dict<string,f64> » : des clés de ce type vers des valeurs de ce type.
export const makeDict = (key, item) => `dict<${key},${item}>`;
// Un dictionnaire ?
export const isDict = (type) => splitType(type).base === 'dict';
// Un dictionnaire dont les entrées se saisissent : des clés chaînes ou entières, des valeurs nombres, booléens ou chaînes.
export function isWritableDict(type) {
  const { base, key, item } = splitType(type);
  if (base !== 'dict' || key === 'key') return false;
  const value = splitType(item);
  return value.rank === 0 && (isRealBase(value.base) || value.base === 'bool' || value.base === 'string');
}

// Les entrées d'une valeur de dictionnaire, [[clé, valeur]], dans l'ordre de l'objet ; aucune pour ce qui n'en est pas un.
function dictEntries(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? Object.entries(value) : [];
}

// Les entrées dans l'ordre du dictionnaire, celui où le programme les range et les écrit : des entiers croissants, des
// chaînes dans l'ordre de leurs caractères (celui de leurs octets en UTF-8). Une clé entière qui n'en est pas une vient à la fin.
export function sortedEntries(key, value) {
  const entries = dictEntries(value);
  if (isIntBase(key)) {
    const big = (k) => (/^-?\d+$/.test(k) ? BigInt(k) : null);
    return entries.sort(([a], [b]) => {
      const x = big(a);
      const y = big(b);
      if (x === null || y === null) return (x === null) - (y === null);
      return x < y ? -1 : x > y ? 1 : 0;
    });
  }
  const points = (s) => Array.from(s, (c) => c.codePointAt(0));
  return entries.sort(([a], [b]) => {
    const x = points(a);
    const y = points(b);
    for (let k = 0; k < Math.min(x.length, y.length); k++) if (x[k] !== y[k]) return x[k] - y[k];
    return x.length - y.length;
  });
}

// Une clé sur le diagramme : un entier dans sa base d'affichage, une chaîne telle quelle.
const keyShown = (key, k, intBase) => (isIntBase(key) ? intText(k, intBase, key) : k);

// Une chaîne à saisir entre guillemets : vide, des espaces au bord, un « = » (pour une clé), un guillemet au début, une fin
// de ligne. Sinon, telle quelle.
const needsQuotes = (s, isKey) => s === '' || s.trim() !== s || (isKey && s.includes('=')) || s.startsWith('"') || /[\r\n]/.test(s);
const quotedIf = (s, isKey) => (needsQuotes(s, isKey) ? JSON.stringify(s) : s);

// Une clé à saisir : un entier dans sa base d'affichage, une chaîne entre guillemets s'il le faut.
const keyText = (key, k, intBase) => (isIntBase(key) ? intText(k, intBase, key) : quotedIf(String(k), true));

// Une valeur à saisir : comme une valeur simple, une chaîne entre guillemets s'il le faut.
function entryValueText(item, v) {
  const base = splitType(item).base;
  if (base === 'string') return quotedIf(String(v ?? ''), false);
  return valueText(item, v);
}

// Où finit la chaîne entre guillemets qui commence la ligne : l'indice qui suit son guillemet fermant ; -1 s'il n'y en a pas.
function quotedEnd(line) {
  for (let k = 1; k < line.length; k++) {
    if (line[k] === '\\') k++;
    else if (line[k] === '"') return k + 1;
  }
  return -1;
}

// Une chaîne saisie : entre guillemets, comme en JSON ; sinon telle quelle.
function quotedValue(text) {
  if (!text.startsWith('"')) return text;
  try {
    const read = JSON.parse(text);
    return typeof read === 'string' ? read : text;
  } catch {
    return text;
  }
}

// Les entrées saisies d'un dictionnaire : une par ligne, « clé = valeur » ; une ligne vide ne compte pas. Une clé deux fois,
// une ligne sans « = », une clé ou une valeur qui ne conviennent pas : { ok: false }.
function parseDict(type, text) {
  const { key, item } = splitType(type);
  const value = splitType(item).base;
  const entries = [];
  const seen = new Set();
  for (const raw of String(text).replace(/\r/g, '').split('\n')) {
    const line = raw.trim();
    if (!line) continue;
    let k;
    let rest;
    if (line.startsWith('"')) {
      const end = quotedEnd(line);
      if (end < 0) return { ok: false };
      try {
        k = JSON.parse(line.slice(0, end));
      } catch {
        return { ok: false };
      }
      rest = line.slice(end).trimStart();
      if (!rest.startsWith('=')) return { ok: false };
      rest = rest.slice(1);
    } else {
      const eq = line.indexOf('=');
      if (eq < 0) return { ok: false };
      k = line.slice(0, eq).trim();
      rest = line.slice(eq + 1);
    }
    if (isIntBase(key)) {
      const read = parseInteger(k, key);
      if (!read.ok) return { ok: false };
      k = String(read.value);
    }
    if (seen.has(k)) return { ok: false };
    seen.add(k);
    const v = rest.trim();
    const read = value === 'string' ? { ok: true, value: quotedValue(v) } : parseScalar(value, v);
    if (!read.ok) return { ok: false };
    entries.push([k, read.value]);
  }
  // Object.fromEntries, et non une affectation : une clé « __proto__ » reste une entrée comme les autres.
  return { ok: true, value: Object.fromEntries(entries) };
}

// Une image (0.50) ?
export const isImage = (type) => type === 'image';

// Un son (0.52) ?
export const isSound = (type) => type === 'sound';

// Une session d'instrument (0.30) ?
export const isSession = (type) => type === 'instrument_session';

// Une référence (0.33) : file d'attente, notificateur, jeton d'arrêt, verrou, sémaphore, barrière ?
export const isReference = (type) => isReferenceBase(splitType(type).base);

// Une poignée, sans valeur à saisir : une session d'instrument (0.30), une référence (0.33) ; de même un
// cluster (0.38), qui part des valeurs initiales de ses champs, et un tableau de clusters, qui part vide.
// Une image (0.50) non plus : elle part vide ; un son (0.52) de même.
// Un dictionnaire de clusters, d'images, de tableaux… (0.56) non plus : il part vide.
export const isHandle = (type) => isSession(type) || isReference(type) || isCluster(type) || isObject(type) || isImage(type) || isSound(type) ||
  (isDict(type) && !isWritableDict(type));

// « queue<f64> » : une file d'attente, ou un notificateur, de ces éléments.
export const makeRef = (base, item) => `${base}<${item}>`;

// Le type obtenu en choisissant la base b à partir du type now. Sa forme est gardée, sauf pour une base
// qui ne forme pas de tableau. Une file d'attente ou un notificateur (0.33) prend pour éléments les
// éléments d'avant, ou la valeur d'avant : passer de « tableau de flottants » à « file d'attente » donne
// une file d'attente de tableaux de flottants.
// Un dictionnaire (0.56) de même : ses valeurs sont la valeur d'avant, ou les éléments de la file d'avant, et sa clé une
// chaîne.
export function withBase(b, now) {
  const { base, rank, item } = splitType(now);
  if (hasItem(b)) {
    if (hasItem(base) || base === 'dict') return makeRef(b, item);
    return makeRef(b, isConcrete(now) && !isHandle(now) ? now : 'f64');
  }
  if (b === 'dict') {
    if (base === 'dict') return now;
    if (hasItem(base)) return makeDict('string', item);
    const fits = isConcrete(now) && (!isUnarrayable(base) || base === 'mat' || base === 'image' || base === 'sound');
    return makeDict('string', fits ? now : 'f64');
  }
  return makeType(b, isUnarrayable(b) ? 0 : rank);
}

// Une matrice ?
export const isMatrix = (type) => type === 'mat';

// Épaisseur du trait d'un type, en dimensions : celle d'un tableau ; une matrice a celle d'un tableau à
// deux dimensions.
export const lineRank = (type) => (isMatrix(type) ? 2 : rankOf(type));

// Les lignes d'une valeur de matrice ont-elles toutes la même longueur ?
export function isRectangular(rows) {
  return Array.isArray(rows) && rows.every((r) => Array.isArray(r) && r.length === rows[0].length);
}

export const baseOf = (type) => splitType(type).base;
export const rankOf = (type) => splitType(type).rank;
export const makeType = (base, rank) => base + '[]'.repeat(rank);

// Type complètement déterminé : une valeur simple ou un tableau de flottants, d'entiers, de booléens, de
// chaînes ou de complexes ; une matrice.
export function isConcrete(type) {
  const { base, item, key } = splitType(type);
  if (hasItem(base)) return isConcrete(item);
  if (base === 'dict') return key !== 'key' && isConcrete(item);   // 0.56
  return isRealBase(base) || base === 'bool' || base === 'string' || base === 'c64' || base === 'mat' || base === 'image' ||
    base === 'sound' || base === 'instrument_session' || isReferenceBase(base) || isTypeName(base);
}

// Un type de valeur que le projet affiché connaît (0.57), en tableau ou non : un nombre, un booléen, une chaîne, un
// complexe, une matrice, une image, un son, un dictionnaire, ou un cluster ou une énumération de sa page « Types ».
// isConcrete ne regarde que l'écriture d'un nom de type ; le cœur fait comme ceci (specializeType).
export function isKnownValueType(type) {
  const { base } = splitType(type);
  if (!isConcrete(type)) return false;
  if (base === 'dict') return true;
  if (Object.prototype.hasOwnProperty.call(BASES, base)) {
    return isRealBase(base) || base === 'bool' || base === 'string' || base === 'c64' || base === 'mat' || base === 'image' || base === 'sound';
  }
  return (namedSource() || []).some((t) => t.name === base && (t.kind === 'cluster' || t.kind === 'enum' || !t.kind));
}

// Des éléments de ce type, au pluriel : « de flottants (DBL) », « de tableaux de chaînes ».
function itemsLabel(type) {
  const { base, rank } = splitType(type);
  if (!rank) return info(base).many || 'de valeurs';
  const what = rank === 1 ? 'tableaux' : `tableaux à ${rank} dimensions`;
  return `de ${what} ${info(base).many || 'de valeurs'}`;
}

export function typeLabel(type) {
  const { base, rank, item, key } = splitType(type);
  if (hasItem(base)) return `${info(base).label} ${itemsLabel(item)}`;
  // « dictionnaire chaîne → flottant (DBL) » (0.56), comme le dit le cœur.
  if (base === 'dict') return `dictionnaire ${info(key).label} → ${typeLabel(item)}`;
  if (!rank) return info(base).label;
  const what = rank === 1 ? 'tableau' : `tableau à ${rank} dimensions`;
  return info(base).many ? `${what} ${info(base).many}` : what;
}

// Abréviation d'un type, portée par les constantes de la palette : DBL, [DBL] pour un tableau.
export function typeAbbr(type) {
  const { base, rank } = splitType(type);
  return '['.repeat(rank) + info(base).abbr + ']'.repeat(rank);
}

// Classes CSS d'un type : la couleur vient du type de base, l'épaisseur du trait du nombre de dimensions.
export function typeClass(type) {
  const { base, rank } = splitType(type);
  if (base === 'mat') return 't-mat arr arr2';   // le trait d'un tableau à deux dimensions, sa propre couleur
  if (base === 'image') return 't-image img';      // une image (0.50) : un ruban, son âme percée comme une pellicule
  if (base === 'sound') return 't-sound snd';      // un son (0.52) : un ruban, son âme rythmée comme une piste sonore
  if (base === 'dict') return 't-dict dic';        // un dictionnaire (0.56) : un ruban, son âme faite de paires
  if (base === 'key') return 't-key';              // la clé générique d'un bloc (0.56) : une chaîne ou un entier, pas encore dit
  if (isReferenceBase(base)) return 't-' + base + ' ref';   // une référence (0.33) : sa couleur, un trait fin
  if (classesNow().has(base)) return 't-object ref';         // un objet (0.41) : une référence aussi, la couleur des objets
  // Un cluster (0.38) : une couleur pour tous, quel que soit son type ; le trait dit s'il est en tableau. De même
  // une énumération (0.39). Les entiers ont tous la couleur de i32, les flottants celle de f64 ; la seconde classe
  // dit le type exact.
  const color = isTypeName(base) ? (enumsNow().has(base) ? 'enum enu' : 'cluster clu')
    : isIntBase(base) && base !== 'i32' ? 'i32 t-' + base
      : base === 'int' ? 'i32 t-int'
        : base === 'f32' ? 'f64 t-f32' : base;
  return 't-' + color + (rank === 1 ? ' arr' : rank > 1 ? ' arr arr2' : '');
}

// idents : pour un cluster (0.38), le nom C++ de sa struct d'après l'analyse du projet ({ nom: identifiant }) ;
// à défaut, son nom tel quel.
export function cppType(type, idents = null) {
  const { base, rank, item, key } = splitType(type);
  if (hasItem(base)) return `${BASES[base].cpp}<${cppType(item, idents)}>`;
  if (base === 'dict') return `std::map<${cppType(key)}, ${cppType(item, idents)}>`;   // 0.56
  if (classesNow().has(base)) return `flrt::Ref<flt::${idents?.[base] || base}>`;   // un objet (0.41)
  let s = isTypeName(base) ? 'flt::' + (idents?.[base] || base) : info(base).cpp;
  for (let k = 0; k < rank; k++) s = `std::vector<${s}>`;
  return s;
}

// La couleur d'un type, pour une pastille : celle de sa base, celle des entiers ou des flottants pour un nombre
// (0.39), celle des clusters ou des énumérations pour un type du projet.
export function toneOf(type) {
  const { base } = splitType(type);
  if (isTypeName(base)) return enumsNow().has(base) ? 'enum' : classesNow().has(base) ? 'object' : 'cluster';
  return isIntBase(base) ? 'i32' : isFloatBase(base) ? 'f64' : base;
}

// --- Les nombres (0.39) --------------------------------------------------------------------------

// Les entiers : leur nombre de bits, et s'ils sont signés.
const INTS = { i8: [8, true], u8: [8, false], i16: [16, true], u16: [16, false], i32: [32, true], u32: [32, false], i64: [64, true], u64: [64, false] };
export const isIntBase = (base) => Object.prototype.hasOwnProperty.call(INTS, base);
export const isFloatBase = (base) => base === 'f64' || base === 'f32';
export const isRealBase = (base) => isIntBase(base) || isFloatBase(base);
const intsOf = (base) => INTS[isIntBase(base) ? base : 'i32'];

// Les bornes d'un type d'entier.
function intRange(base) {
  const [bits, signed] = intsOf(base);
  return signed ? [-(1n << BigInt(bits - 1)), (1n << BigInt(bits - 1)) - 1n] : [0n, (1n << BigInt(bits)) - 1n];
}

// La valeur d'un entier telle qu'un fichier la garde : un nombre, ou, pour un entier de 64 bits qu'un nombre ne
// porte pas exactement, une chaîne de chiffres. La règle du cœur (integerJson).
const EXACT = 9007199254740992n;   // 2^53
const intJson = (big) => (big >= -EXACT && big <= EXACT ? Number(big) : big.toString());

// La valeur d'un entier lue d'un fichier : un nombre, ou une chaîne de chiffres ; 0 pour tout le reste.
function intBig(value) {
  if (typeof value === 'bigint') return value;
  if (typeof value === 'string' && /^-?\d+$/.test(value)) return BigInt(value);
  const n = Math.round(Number(value) || 0);
  return Number.isFinite(n) ? BigInt(n) : 0n;
}

// Un nombre quelconque ramené à un entier de ce type : arrondi, puis borné.
export function clampInt(base, value) {
  const [lo, hi] = intRange(base);
  const n = typeof value === 'number' ? value : NaN;
  const big = Number.isNaN(n) ? intBig(value) : n === Infinity ? hi : n === -Infinity ? lo : BigInt(Math.round(n));
  return intJson(big < lo ? lo : big > hi ? hi : big);
}

// --- Entiers en hexadécimal et en binaire ------------------------------------------------------

// Bases d'affichage d'un entier : sur le diagramme, dans les propriétés, et à la fin du programme.
export const INT_BASES = [['', 'Décimal'], ['hex', 'Hexadécimal'], ['bin', 'Binaire']];

// Le type est-il fait d'entiers : I32, tableau d'I32… ?
export function isIntegerType(type) {
  return isConcrete(type) && isIntBase(splitType(type).base);
}

// Un entier dans sa base d'affichage : 0x0FFF (un nombre pair de chiffres, deux au moins),
// 0b0101_1010 (des groupes de quatre chiffres) ; un entier négatif, par son motif, des bits de son type
// (32 pour i32, 8 pour i8). Le programme écrit de même (flrt::shown_int). type : le type de l'entier, i32 à défaut.
export function intText(value, base, type = 'i32') {
  const [bits, signed] = intsOf(type);
  const big = signed ? BigInt.asIntN(bits, intBig(value)) : BigInt.asUintN(bits, intBig(value));
  if (base !== 'hex' && base !== 'bin') return big.toString();
  const step = base === 'hex' ? 2 : 4;
  let digits = BigInt.asUintN(bits, big).toString(base === 'hex' ? 16 : 2).toUpperCase();
  while (digits.length % step) digits = '0' + digits;
  return base === 'hex' ? '0x' + digits : '0b' + digits.replace(/(.{4})(?=.)/g, '$1_');
}

// Lit un entier comme le programme lit ses options (flrt::parse_i32) : espaces autour, signe
// facultatif, 0x pour l'hexadécimal, 0b pour le binaire, « _ » entre deux chiffres. Hors du décimal,
// un nombre sans signe est un motif, des bits du type : 0xFFFFFFFF vaut -1 pour i32, 0xFF vaut -1 pour i8.
// Renvoie { ok, value } ; la valeur est celle qu'un fichier garde (une chaîne au-delà de 2^53).
// type : le type de l'entier (flrt::parse_int), i32 à défaut.
export function parseInteger(text, type = 'i32') {
  const m = /^\s*([+-]?)(0[xX](?=[0-9A-Za-z_])|0[bB](?=[0-9A-Za-z_]))?([0-9A-Za-z_]+)\s*$/.exec(String(text));
  if (!m) return { ok: false };
  const radix = !m[2] ? 10 : /x/i.test(m[2]) ? 16 : 2;
  const body = m[3];
  if (/^_|_$|__/.test(body)) return { ok: false };
  const digits = body.replace(/_/g, '');
  const valid = radix === 16 ? /^[0-9a-fA-F]+$/ : radix === 2 ? /^[01]+$/ : /^[0-9]+$/;
  if (!valid.test(digits)) return { ok: false };
  const big = BigInt((radix === 16 ? '0x' : radix === 2 ? '0b' : '') + digits);
  const [bits, signed] = intsOf(type);
  const [lo, hi] = intRange(type);
  if (m[1] === '-') return -big >= lo ? { ok: true, value: intJson(-big) } : { ok: false };
  if (radix === 10 || m[1] === '+') return big <= hi ? { ok: true, value: intJson(big) } : { ok: false };
  if (big > (1n << BigInt(bits)) - 1n) return { ok: false };
  return { ok: true, value: intJson(signed ? BigInt.asIntN(bits, big) : big) };
}

// --- Nombres complexes (0.17) ------------------------------------------------------------------

// Un complexe vaut [réel, imaginaire] ; un nombre seul est un réel. Ce qui n'en est pas un vaut 0.
export function complexValue(value) {
  if (Array.isArray(value)) return [Number(value[0]) || 0, Number(value[1]) || 0];
  const n = Number(value);
  return [Number.isFinite(n) ? n : 0, 0];
}

// 1+2i, 0.5-3i, 3+0i : comme le programme les écrit (flrt::to_string).
export function complexText(value) {
  const [re, im] = complexValue(value);
  return String(re) + (im < 0 || Object.is(im, -0) ? '-' : '+') + String(Math.abs(im)) + 'i';
}

// Lit un complexe : « 1+2i », « 3-0,5i », « 2i », « -i », « 4 » ; i ou j, la virgule décimale acceptée,
// les espaces ignorés. Renvoie { ok, value }.
const NUM = '(?:\\d+(?:[.,]\\d*)?|[.,]\\d+)(?:[eE][+-]?\\d+)?';
const ONLY_IMAG = new RegExp(`^([+-]?)(${NUM})?[ij]$`);
const BOTH = new RegExp(`^([+-]?${NUM})([+-])(${NUM})?[ij]$`);
const ONLY_REAL = new RegExp(`^[+-]?${NUM}$`);
const decimal = (t) => Number(t.replace(',', '.'));
export function parseComplex(text) {
  const t = String(text).replace(/\s+/g, '');
  let m = ONLY_REAL.exec(t);
  if (m) return { ok: true, value: [decimal(t), 0] };
  m = ONLY_IMAG.exec(t);
  if (m) return { ok: true, value: [0, (m[1] === '-' ? -1 : 1) * (m[2] ? decimal(m[2]) : 1)] };
  m = BOTH.exec(t);
  if (m) return { ok: true, value: [decimal(m[1]), (m[2] === '-' ? -1 : 1) * (m[3] ? decimal(m[3]) : 1)] };
  return { ok: false };
}

// --- Valeurs -----------------------------------------------------------------------------------

// Valeur de départ d'un type : 0, faux, chaîne vide, tableau vide, dictionnaire vide.
export function defaultValue(type) {
  const { base, rank } = splitType(type);
  if (base === 'dict') return isWritableDict(type) ? {} : null;   // 0.56
  // Une énumération (0.39) part de sa première valeur, un tableau d'énumérations part vide.
  if (enumsNow().has(base)) return rank ? [] : (enumsNow().get(base)[0]?.id ?? null);
  if (isTypeName(base)) return null;   // un cluster (0.38) part des valeurs initiales de ses champs, un tableau de clusters part vide
  if (rank || base === 'mat') return [];
  // Une session part fermée, une référence non créée, une image vide, un son vide.
  if (base === 'instrument_session' || isReferenceBase(base) || base === 'image' || base === 'sound') return null;
  return base === 'bool' ? false : base === 'string' ? '' : base === 'c64' ? [0, 0] : 0;
}

// Ce qui va sur une face-avant : une valeur d'un type connu. Une référence, un objet, une session n'y ont pas d'élément.
export function onPanel(type) {
  if (!type || type === 'auto' || !isConcrete(type) || isGenericType(type)) return false;
  return !isReference(type) && !isObject(type) && !isSession(type);
}

// La valeur de départ d'un cluster : celles de ses champs, pour ceux qui vont sur une face-avant. fieldsOf : le nom d'un
// type -> ses champs.
export function clusterDefault(type, fieldsOf) {
  const out = {};
  for (const f of fieldsOf(splitType(type).base) || []) {
    if (!onPanel(f.type)) continue;
    const nested = isCluster(f.type) && splitType(f.type).rank === 0 && !isDict(f.type);
    out[f.id] = nested ? clusterDefault(f.type, fieldsOf) : (f.default ?? defaultValue(f.type));
  }
  return out;
}

function formatScalar(base, value, intBase) {
  switch (base) {
    case 'bool': return value ? 'VRAI' : 'FAUX';
    case 'string': return '"' + String(value ?? '').replace(/\n/g, '↵') + '"';
    case 'c64': return complexText(value);
    case 'instrument_session': return 'session fermée';
    case 'queue': return 'file non créée';
    case 'notifier': return 'notificateur non créé';
    case 'stop_token': return 'jeton non créé';
    case 'mutex': return 'verrou non créé';
    case 'semaphore': return 'sémaphore non créé';
    case 'barrier': return 'barrière non créée';
    case 'rwlock': return 'verrou non créé';
    case 'counter': return 'compteur non créé';
    case 'link': return 'liaison fermée';
    case 'listener': return 'écoute fermée';
    case 'udp': return 'socket fermé';
    case 'ssh': return 'connexion non créée';
    case 'web_session': return 'session ordinaire';   // jamais écrite, elle vaut une entrée « session » sans fil
    case 'web_server': return 'serveur non ouvert';
    case 'web_request': return 'requête jamais reçue';
    case 'window': return 'aucune fenêtre';
    case 'image': return 'image vide';
    case 'sound': return 'son vide';
    case 'camera': return 'caméra fermée';
    case 'video': return 'vidéo fermée';
    case 'ble': return 'appareil non connecté';
    default:
      if (classesNow().has(base)) return 'aucun objet';   // 0.41
      if (isIntBase(base)) return intText(value, intBase, base);
      if (enumsNow().has(base)) return enumName(base, value);
      return isTypeName(base) ? 'valeurs initiales' : String(Number(value) || 0);
  }
}

// Texte affiché sur le diagramme pour une constante : 2.5, "abc", VRAI, [1; 2.5; 4], 0x0FFF.
// intBase : base d'affichage d'un entier, « hex » ou « bin » ; décimal par défaut.
export function formatValue(type, value, intBase = '') {
  if (isMatrix(type)) return formatValue(ROWS, value);
  const { base, rank, key, item } = splitType(type);
  // Un dictionnaire (0.56) : {I_repos = 0.18; U_alim = 5}, ses entrées comme elles se saisissent, dans l'ordre de ses clés ;
  // vide, { }.
  if (base === 'dict') {
    const entries = isWritableDict(type) ? sortedEntries(key, value) : [];
    if (!entries.length) return '{ }';
    return '{' + entries.map(([k, v]) => `${keyShown(key, k, intBase)} = ${formatScalar(splitType(item).base, v, '')}`).join('; ') + '}';
  }
  if (rank && isTypeName(base) && !enumsNow().has(base)) return 'tableau vide';   // un tableau de clusters (0.38) n'a pas de valeur écrite
  if (!rank) return formatScalar(base, value, intBase);
  const items = Array.isArray(value) ? value : [];
  if (!items.length) return '[ ]';
  if (rank > 1) return '[' + items.map((row) => formatValue(makeType(base, rank - 1), row, intBase)).join(' ') + ']';
  return '[' + items.map((v) => (base === 'bool' ? (v ? 'V' : 'F') : formatScalar(base, v, intBase))).join('; ') + ']';
}

// Les valeurs de ce type se saisissent-elles au clavier ? Oui jusqu'à deux dimensions, sauf pour un
// tableau de chaînes à deux dimensions.
export function isEditable(type) {
  if (isMatrix(type)) return true;
  if (isDict(type)) return isWritableDict(type);   // 0.56
  if (isHandle(type)) return false;
  const { base, rank } = splitType(type);
  return isConcrete(type) && (rank < 2 || (rank === 2 && base !== 'string'));
}

// La saisie occupe-t-elle plusieurs lignes ? (une chaîne, une chaîne par ligne, une rangée par ligne)
export function isMultiline(type) {
  const { base, rank } = splitType(type);
  return base === 'string' || rank > 1 || base === 'mat' || base === 'dict';
}

// Rappel de la façon de saisir un tableau, à placer sous le champ.
export function valueHint(type) {
  if (isMatrix(type)) return 'Une rangée par ligne, toutes de même longueur ; dans une rangée, des valeurs séparées par un espace ou un point-virgule.';
  if (isSession(type)) return 'Une session part fermée : « Ouvrir l\'instrument » l\'ouvre.';
  if (splitType(type).base === 'ssh') return 'Rien à saisir : « Connexion SSH » la crée.';
  if (isLinkBase(splitType(type).base)) return 'Elle part fermée : un bloc de la famille Liaisons l\'ouvre.';
  if (splitType(type).base === 'web_session') return 'Rien à saisir : « Session web » la crée. Tant que rien n\'y est écrit, c\'est la session ordinaire, celle d\'une entrée « session » sans fil.';
  if (isWebBase(splitType(type).base)) return 'Rien à saisir : « Servir (HTTP) » ouvre un serveur, « Attendre une requête » rend une requête.';
  if (isSystemBase(splitType(type).base)) return 'Rien à saisir : « Trouver une fenêtre » la trouve, « Attendre une fenêtre » attend qu\'elle apparaisse.';
  if (isImage(type)) return 'Rien à saisir : une image part vide. « Lire une image », « Nouvelle image » ou une capture de l\'écran en produisent une.';
  if (isSound(type)) return 'Rien à saisir : un son part vide. « Lire un son », « Générer un son » ou « Enregistrer un son » en produisent un.';
  if (splitType(type).base === 'camera') return 'Rien à saisir : elle part fermée. « Ouvrir une caméra » l\'ouvre.';
  if (splitType(type).base === 'video') return 'Rien à saisir : elle part fermée. « Créer une vidéo » en écrit une, « Ouvrir une vidéo » en lit une.';
  if (isBluetoothBase(splitType(type).base)) return 'Rien à saisir : il part non connecté. « Connecter un appareil BLE » le connecte.';
  if (isReference(type)) return 'Une référence part non créée : un bloc « Obtenir » de la famille Synchronisation la crée.';
  if (isDict(type)) {
    return isWritableDict(type)
      ? 'Une entrée par ligne : la clé, « = », puis la valeur (U_alim = 5). Une clé, une chaîne, qui contient « = » ou des espaces au bord s\'écrit entre guillemets ; de même une valeur chaîne.'
      : 'Rien à saisir : un dictionnaire de ces valeurs part vide. « Insérer dans le dictionnaire » le remplit.';
  }
  if (isCluster(type)) {
    return splitType(type).rank ? 'Rien à saisir : un tableau de clusters part vide.'
      : 'Rien à saisir : un cluster part des valeurs initiales de ses champs, déclarées dans la page des types.';
  }
  const { base, rank } = splitType(type);
  if (!rank) return '';
  if (!isEditable(type)) return 'Ce tableau ne se saisit pas ici ; sa valeur se modifie dans le fichier du VI.';
  if (enumsNow().has(base)) return rank > 1 ? 'Une rangée par ligne ; dans une rangée, les noms des valeurs, séparés par un point-virgule.' : 'Les noms des valeurs, séparés par un point-virgule.';
  if (rank > 1) return 'Une rangée par ligne ; dans une rangée, des valeurs séparées par un espace ou un point-virgule.';
  if (base === 'string') return 'Une chaîne par ligne.';
  if (base === 'bool') return 'V ou F, séparés par un espace ou un point-virgule.';
  if (base === 'c64') return 'Valeurs séparées par un espace ou un point-virgule, sans espace dans un complexe : 1+2i; -0,5i.';
  return 'Valeurs séparées par un espace ou un point-virgule.';
}

// Texte de saisie d'une valeur, celui que parseValue relit : « 2.5 », « 1; 2.5; 4 », « 0x0FFF ».
export function valueText(type, value, intBase = '') {
  if (isMatrix(type)) return valueText(ROWS, value);
  if (isHandle(type)) return '';
  const { base, rank, key, item } = splitType(type);
  // Un dictionnaire (0.56) : une entrée par ligne, « clé = valeur », dans l'ordre de ses clés ; parseValue la relit.
  if (base === 'dict') {
    return sortedEntries(key, value).map(([k, v]) => `${keyText(key, k, intBase)} = ${entryValueText(item, v)}`).join('\n');
  }
  if (!rank) {
    if (base === 'string') return String(value ?? '');
    if (base === 'bool') return value ? 'vrai' : 'faux';
    if (isIntBase(base)) return intText(value ?? 0, intBase, base);
    if (base === 'c64') return complexText(value);
    if (enumsNow().has(base)) return enumName(base, value);
    return String(value ?? 0);
  }
  const items = Array.isArray(value) ? value : [];
  if (rank > 1) return items.map((row) => valueText(makeType(base, rank - 1), row, intBase)).join('\n');
  if (base === 'string') return items.map((v) => String(v ?? '').replace(/\n/g, ' ')).join('\n');
  if (base === 'bool') return items.map((v) => (v ? 'V' : 'F')).join('; ');
  if (isIntBase(base)) return items.map((v) => intText(v, intBase, base)).join('; ');
  if (base === 'c64') return items.map(complexText).join('; ');
  if (enumsNow().has(base)) return items.map((v) => enumName(base, v)).join('; ');
  return items.map((v) => String(Number(v) || 0)).join('; ');
}

const TRUE_WORDS = new Set(['v', 'vrai', 'true', 't', 'oui', '1']);
const FALSE_WORDS = new Set(['f', 'faux', 'false', 'non', '0']);

function parseScalar(base, text) {
  if (base === 'string') return { ok: true, value: text };
  if (base === 'c64') return parseComplex(text);
  const word = text.trim();
  if (base === 'bool') {
    const k = word.toLowerCase();
    if (TRUE_WORDS.has(k)) return { ok: true, value: true };
    if (FALSE_WORDS.has(k)) return { ok: true, value: false };
    return { ok: false };
  }
  if (enumsNow().has(base)) {
    // Une énumération (0.39) se saisit par le nom de l'une de ses valeurs, et se garde par son identifiant.
    const found = enumsNow().get(base).find((v) => v.name === word);
    return found ? { ok: true, value: found.id } : { ok: false };
  }
  if (isIntBase(base)) {
    // 0x1F, 0b0101_1010, -0x10 : comme dans le programme. Un nombre à virgule s'arrondit, plus bas.
    const integer = parseInteger(word, base);
    if (integer.ok || /^[+-]?0[xXbB]/.test(word)) return integer;
  }
  const n = Number(word.replace(',', '.'));   // la virgule décimale est acceptée
  if (word === '' || Number.isNaN(n)) return { ok: false };
  return { ok: true, value: isIntBase(base) ? clampInt(base, n) : n };
}

// Lit une valeur saisie. Renvoie { ok, value } ; ok est faux si le texte ne convient pas au type.
export function parseValue(type, text) {
  if (isMatrix(type)) {
    const read = parseValue(ROWS, text);
    return read.ok && isRectangular(read.value) ? read : { ok: false };
  }
  if (isHandle(type)) return { ok: true, value: null };
  if (isDict(type)) return parseDict(type, text);   // 0.56
  const { base, rank } = splitType(type);
  if (!rank) return parseScalar(base, text);
  if (!isEditable(type)) return { ok: false };
  const source = String(text).replace(/\r/g, '');

  // Les noms d'une énumération (0.39) peuvent contenir des espaces : seul le point-virgule les sépare.
  const separator = enumsNow().has(base) ? /;/ : /[;\s]+/;
  const row = (line) => {
    const out = [];
    for (const piece of line.split(separator)) {
      const word = piece.trim();
      if (!word) continue;
      const item = parseScalar(base, word);
      if (!item.ok) return null;
      out.push(item.value);
    }
    return out;
  };

  if (rank > 1) {
    const rows = [];
    for (const line of source.split('\n')) {
      if (!line.trim()) continue;
      const items = row(line);
      if (!items) return { ok: false };
      rows.push(items);
    }
    return { ok: true, value: rows };
  }
  if (base === 'string') return { ok: true, value: source === '' ? [] : source.split('\n') };
  // Un tableau d'énumérations : le retour à la ligne sépare aussi.
  const items = row(enumsNow().has(base) ? source.replace(/\n/g, ';') : source);
  return items ? { ok: true, value: items } : { ok: false };
}

// Adapte une valeur à un nouveau type (changement du type d'une variable) : les nombres et les
// booléens se convertissent ; ce qui n'a pas la bonne forme repart de la valeur de départ.
export function convertValue(value, type) {
  if (isMatrix(type)) {
    const rows = convertValue(value, ROWS);
    return isRectangular(rows) ? rows : [];
  }
  if (isHandle(type)) return null;   // une poignée n'a pas de valeur
  if (isDict(type)) {
    // Un dictionnaire (0.56) : les entrées d'avant dont la clé convient, leurs valeurs converties ; sinon, vide.
    const { key, item } = splitType(type);
    const entries = [];
    const seen = new Set();
    for (const [k, v] of dictEntries(value)) {
      const read = isIntBase(key) ? parseInteger(k, key) : { ok: true, value: k };
      if (!read.ok || seen.has(String(read.value))) continue;
      seen.add(String(read.value));
      entries.push([String(read.value), convertValue(v, item)]);
    }
    return Object.fromEntries(entries);
  }
  const { base, rank } = splitType(type);
  // Un complexe est lui-même une paire : un réel en devient un, de partie imaginaire nulle.
  if (base === 'c64') {
    if (!rank) return complexValue(value);
    return Array.isArray(value) ? value.map((v) => convertValue(v, makeType(base, rank - 1))) : [];
  }
  const depth = (v) => (Array.isArray(v) ? 1 + (v.length ? depth(v[0]) : 0) : 0);
  if (rank) {
    if (!Array.isArray(value) || (value.length && depth(value) !== rank)) return [];
    return value.map((v) => convertValue(v, makeType(base, rank - 1)));
  }
  if (Array.isArray(value)) return defaultValue(type);
  // Une énumération (0.39) : l'identifiant de l'une de ses valeurs, sinon la première.
  if (enumsNow().has(base)) return enumsNow().get(base).some((v) => v.id === value) ? value : defaultValue(type);
  if (base === 'bool') return value === true || value === 'true' || (typeof value === 'number' && value !== 0);
  if (base === 'string') return value === undefined || value === null ? '' : String(value);
  // Un entier : arrondi et borné à son type ; un entier de 64 bits arrive parfois en chaîne de chiffres.
  if (isIntBase(base)) return clampInt(base, typeof value === 'string' && /^-?\d+$/.test(value) ? value : (Number.isFinite(Number(value)) ? Number(value) : 0));
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}
