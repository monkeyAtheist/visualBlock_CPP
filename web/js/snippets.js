// snippets.js — les extraits de code de l'explorateur (libraries.js) : ceux de l'outil, et ceux que l'utilisateur garde. Pur,
// sans DOM : essayé sous Node (tests/code.test.mjs), et chacun compilé (tests/test_extraits.py).
//
// Un extrait est une fiche comme celle d'une fonction (libcall.js) : ses champs, et le texte qu'ils remplissent. Il a de plus :
//   lang            'c' ou 'cpp' : pour cette langue seulement
//   insert, params  une fonction de ce qui l'entoure (around) quand ils en dépendent
//   make(values)    le texte, quand il se calcule : un encadré, des lettres dessinées
//   edits(text, a, b, values, around)   les changements, quand il ne va pas au curseur ; null : il n'a pas sa place, et why dit
//                                       pourquoi
//   once            ce qu'on y a écrit ne sert qu'une fois : ses champs reviennent à leur valeur d'office une fois inséré
//   keep            dans un champ : sous quel nom sa valeur se retient d'une fois à l'autre (la société, l'auteur)
//
// around : { file, project, c (du C), text (celui du fichier), at (le curseur), date, kept (les valeurs retenues) }.

import { symbols } from './outline.js';
import { splitParam } from './libcall.js';
import { lineStart, lineEnd } from './editkeys.js';
import { mainText, winMain, dllMain, identOf, lastPart, stemOf } from './skeletons.js';

// --- Ce qui entoure ------------------------------------------------------------------------------------------

const two = (n) => String(n).padStart(2, '0');
export const shortDate = (d) => `${two(d.getDate())}/${two(d.getMonth() + 1)}/${two(d.getFullYear() % 100)}`;
export const guardOf = (file) => identOf(lastPart(file)).toUpperCase();

// Les champs que l'outil remplit lui-même, sous leur nom : dans un extrait de l'utilisateur, « {{garde}} » suffit.
const KNOWN = {
  __proto__: null,                 // un champ peut s'appeler « constructor »
  fichier: (x) => lastPart(x.file),
  nom: (x) => stemOf(x.file),
  garde: (x) => guardOf(x.file),
  projet: (x) => x.project,
  date: (x) => x.date.toLocaleDateString('fr'),
  annee: (x) => String(x.date.getFullYear()),
};
const bare = (name) => name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
export const knownFields = Object.keys(KNOWN);

// --- Les commentaires ------------------------------------------------------------------------------------------

const clean = (text) => String(text ?? '').replace(/[\s\u0000-\u001f]+/g, ' ').trim();

// Le titre d'une partie d'un fichier : un encadré, une ligne, ou l'essentiel.
export function commentSection(title, style) {
  const label = clean(title) || 'Partie';
  if (style === 'ligne') return `//${'='.repeat(78)}\n// ${label}\n`;
  if (style === 'compact') return `/* ${label} */\n`;
  const total = Math.max(54, label.length + 8);
  const left = Math.max(1, Math.floor((total - label.length - 4) / 2));
  return `/${'*'.repeat(left)} ${label} ${'*'.repeat(total - label.length - left - 4)}/\n/${'*'.repeat(total - 2)}/\n`;
}

// L'en-tête d'un fichier : qui l'écrit, puis le tableau de ses évolutions, de 78 colonnes.
const STARS = '//' + '*'.repeat(76);
const inside = (text) => `//**${text.padEnd(72)}**`;
const RULE = `//**${'_'.repeat(10)}|${'_'.repeat(12)}|${'_'.repeat(9)}|${'_'.repeat(38)}**`;
const WIDTHS = [8, 10, 7, 36];

function wrapped(text, width) {
  const rows = [''];
  for (const word of clean(text).split(' ')) {
    for (let w = word; w; w = w.slice(width)) {
      const last = rows[rows.length - 1];
      const part = w.slice(0, width);
      if (!last) rows[rows.length - 1] = part;
      else if (last.length + 1 + part.length <= width) rows[rows.length - 1] = `${last} ${part}`;
      else rows.push(part);
    }
  }
  return rows;
}

// Une évolution : sa ligne du tableau, ou ses lignes si elle est longue à dire.
export function changeRows({ date, auteur, version, description }) {
  const v = clean(version).slice(0, WIDTHS[2]);
  const centered = v.padStart(v.length + Math.floor((WIDTHS[2] - v.length) / 2)).padEnd(WIDTHS[2]);
  return wrapped(description, WIDTHS[3]).map((part, k) => inside(
    ` ${(k ? '' : clean(date).slice(0, WIDTHS[0])).padEnd(WIDTHS[0])} | ${(k ? '' : clean(auteur).slice(0, WIDTHS[1])).padEnd(WIDTHS[1])} | ${k ? ' '.repeat(WIDTHS[2]) : centered} | ${part.padEnd(WIDTHS[3])} `));
}

export function fileHeader(values) {
  const who = String(values.societe ?? '').split('\n').map((l) => l.trimEnd()).filter((l) => l.trim()).flatMap((l) => l.match(/.{1,66}/g));
  return [
    STARS, inside(''), ...(who.length ? [...who.map((l) => inside('   ' + l)), inside('')] : []), STARS,
    inside(' '.repeat(31) + 'EVOLUTIONS'), inside('_'.repeat(72)),
    inside('   Date   |   Auteur   | Version |             Description'), RULE, ...changeRows(values), inside('          |            |         |'), STARS,
  ].join('\n') + '\n';
}

// Le tableau des évolutions d'un fichier : { at (où écrire la suivante), version (la dernière) } ; null, il n'en a pas.
// Celui de CPM (« Author ») se lit aussi.
const ROW = /^\/\/\*\*(.{10})\|(.{12})\|(.{9})\|(.{38})\*\*[ \t]*$/;
export function changeTable(text) {
  let at = 0;
  let table = null;
  for (const row of text.split('\n')) {
    const end = Math.min(at + row.length + 1, text.length);
    const m = ROW.exec(row);
    if (table && !m) break;
    if (!table && m && /^\s*(auteur|author)\s*$/i.test(m[2]) && /version/i.test(m[3])) table = { at: end, version: '', rows: 0 };
    else if (table && /[^\s_]/.test(m[2] + m[3] + m[4])) {
      table.at = end;
      table.rows++;
      if (m[3].trim()) table.version = m[3].trim();
    } else if (table && !table.rows && /^_+$/.test(m[4])) table.at = end;      // le trait sous les titres
    at = end;
  }
  return table;
}

const nextVersion = (version) => version.replace(/(\d+)(?!.*\d)/, (n) => String(Number(n) + 1));

function changeEdits(text, a, b, values) {
  const table = changeTable(text);
  if (!table) return null;
  const add = (text[table.at - 1] === '\n' ? '' : '\n') + (table.rows ? RULE + '\n' : '') + changeRows(values).join('\n') + '\n';
  const moved = (at) => (at >= table.at ? at + add.length : at);
  return [{ from: table.at, to: table.at, text: add, a: moved(a), b: moved(b) }];
}

// --- De grandes lettres ---------------------------------------------------------------------------------------------
// Les deux polices de CPM. Un dessin par caractère : sa largeur, puis un chiffre en base 32 par rangée, dont les bits sont les points.

const LARGE = {
  A: '5ehhvhhh', B: '5uhhuhhu', C: '5fgggggf', D: '5uhhhhhu', E: '5vgguggv', F: '5vgguggg', G: '5fggjhhf', H: '5hhhvhhh', I: '5v44444v', J: '572222ic', K: '5hikokih',
  L: '5ggggggv', M: '5hrllhhh', N: '5hpljhhh', O: '5ehhhhhe', P: '5uhhuggg', Q: '5ehhhlid', R: '5uhhukih', S: '5fgge11u', T: '5v444444', U: '5hhhhhhe', V: '5hhhhaa4',
  W: '5hhhllla', X: '5hha4ahh', Y: '5hha4444', Z: '5v1248gv', 0: '5ehjlphe', 1: '54c4444e', 2: '5eh1248v', 3: '5u11e11u', 4: '526aiv22', 5: '5vggu11u', 6: '5egguhhe',
  7: '5v124888', 8: '5ehhehhe', 9: '5ehhf11e', '-': '5000v000', _: '5000000v', '.': '30000033', ':': '30330330', '/': '5122488g', '\\': '5g884221', '+': '5044v440', ' ': '30000000',
  '?': '5v124404',
};
const SMALL = {
  A: '325755', B: '365656', C: '334443', D: '365556', E: '374647', F: '374644', G: '334553', H: '355755', I: '372227', J: '311152', K: '356465', L: '344447', M: '5hrlhh', N: '49db99',
  O: '325552', P: '365644', Q: '325573', R: '365655', S: '334216', T: '372222', U: '355557', V: '355552', W: '5hhlla', X: '355255', Y: '355222', Z: '371247', 0: '375557', 1: '326227',
  2: '361247', 3: '361216', 4: '355711', 5: '374616', 6: '334757', 7: '371222', 8: '375757', 9: '375716', '-': '300700', _: '300007', '.': '100001', ':': '101010', '/': '311244',
  '\\': '344211', '+': '302720', ' ': '100000', '?': '371202',
};

// Les tailles : [nom, police, échelle, un seul caractère du motif par point].
export const LETTER_SIZES = { 'très petite': [SMALL, 1, true], petite: [SMALL, 1, false], fine: [LARGE, 1, true], normale: [LARGE, 1, false], grande: [LARGE, 2, false] };

export function bigLetters(text, pattern, size, as) {
  const [font, scale, single] = LETTER_SIZES[size] || LETTER_SIZES.normale;
  const motif = String(pattern || '').replace(/\s/g, '').slice(0, 8) || '//';
  const dot = (single ? motif[0] : motif).repeat(scale);
  const glyphs = [...(clean(text) || '?').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase()].map((c) => font[c] || font['?']);
  const rows = [];
  for (let k = 1; k < glyphs[0].length; k++) {
    const row = glyphs.map((g) => parseInt(g[k], 32).toString(2).padStart(Number(g[0]), '0').replace(/./g, (bit) => (bit === '1' ? dot : ' '.repeat(dot.length)))).join(' '.repeat(dot.length)).trimEnd();
    for (let n = 0; n < scale; n++) rows.push(row);
  }
  // « */ » refermerait le bloc, « /* » en ouvrirait un autre ; un « \ » en fin de ligne continuerait le commentaire « // ».
  if (as === 'bloc') return `/*\n${rows.join('\n').replace(/\*(?=\/)/g, '* ').replace(/\/(?=\*)/g, '/ ')}\n*/\n`;
  if (as === 'texte seul') return rows.join('\n') + '\n';
  return rows.map((row) => `// ${row}${row.endsWith('\\') ? ' .' : ''}`.trimEnd()).join('\n') + '\n';
}

// --- Le commentaire d'une fonction --------------------------------------------------------------------------------

// La fonction qu'on commente : celle dont la déclaration est sur la ligne du curseur, ou la première qui suit ; ailleurs, celle
// où l'on est.
function functionNear(text, at) {
  const list = symbols(text).filter((s) => s.kind === 'function');
  const bol = lineStart(text, at);
  const eol = lineEnd(text, at);
  const rest = text.slice(eol).search(/\S/);
  const next = rest < 0 ? -1 : lineEnd(text, eol + rest);        // la première ligne écrite après celle du curseur
  const starts = (s, from, to) => startOf(text, s) >= from && startOf(text, s) <= to;
  return list.find((s) => (s.at >= bol && s.at <= eol) || starts(s, bol, eol)) || (next < 0 ? null : list.find((s) => starts(s, eol, next)))
    || list.filter((s) => !s.decl && s.at <= at && at <= s.end).pop() || null;
}

// Où commence sa déclaration : après ce qui finit la précédente, son commentaire et les lignes vides passés.
function startOf(text, s) {
  let from = lineStart(text, s.at);
  while (from > 0) {
    const above = text.slice(lineStart(text, from - 1), from - 1);
    if (!above.trim() || /^\s*(#|\/\/|\*|\/\*)|[;{}:]\s*(\/\/.*)?$|\*\/\s*$|^\s*[A-Z_][A-Z0-9_]*(\(.*\))?\s*$/.test(above)) break;
    from = lineStart(text, from - 1);
  }
  return from;
}

// Ce que rend une fonction, d'après sa première ligne ; '' : rien, ou un constructeur.
function returnsOf(s) {
  const m = /^(.*?)(?:[\w:~]+|operator\W+)\s*\(/.exec(s.text.replace(/\[\[.*?\]\]\s*|\bextern\s*"C(?:\+\+)?"\s*|\btemplate\s*<[^>]*>\s*|\b(?:static|inline|extern|constexpr|virtual|explicit|friend|WINAPI|CALLBACK|Q_[A-Z_]+)\s*/g, ''));
  const type = (m?.[1] || '').trim();
  return type === 'void' ? '' : type;
}

// Le nom d'un paramètre ; '' s'il n'en a pas.
const paramName = (p, k) => {
  const [name, type] = splitParam(p, k);
  return name === `arg${k + 1}` && type === p.trim() ? '' : name;
};

// Le commentaire à écrire au-dessus d'une fonction : { from, to, text, a, b } ; null, il n'y a pas de fonction ici. opened : le
// « /** » qu'on vient de taper, qu'il remplace : [début, fin].
export function functionComment(text, at, opened = null) {
  if (opened) text = text.slice(0, opened[0]) + ' '.repeat(opened[1] - opened[0]) + text.slice(opened[1]);     // pas encore refermé, il cacherait la suite
  const s = functionNear(text, opened ? opened[1] : at);
  if (!s) return null;
  const from = opened ? opened[0] : startOf(text, s);
  if (!opened && /(^|\n)[ \t]*(\/\/[^\n]*|[^\n]*\*\/)[ \t]*\n$/.test(text.slice(0, from))) return null;     // elle a déjà son commentaire
  const lead = opened ? '' : /^[ \t]*/.exec(text.slice(from))[0];
  const pad = opened ? /^[ \t]*/.exec(text.slice(lineStart(text, from), from))[0] : lead;
  const names = (s.params || []).filter((p) => p !== '...').map(paramName).filter(Boolean);
  const wide = Math.max(0, ...names.map((n) => n.length));
  const rows = ['/**', ' * @brief ', ...(names.length || returnsOf(s) ? [' *'] : []), ...names.map((n) => ` * @param ${n.padEnd(wide)} `), ...(returnsOf(s) ? [' * @return '] : []), ' */'];
  const body = lead + rows.join('\n' + pad) + (opened ? '' : '\n');
  const caret = from + lead.length + rows[0].length + 1 + pad.length + rows[1].length;
  return { from, to: opened ? opened[1] : from, text: body, a: caret, b: caret };
}

// --- La garde d'un en-tête --------------------------------------------------------------------------------------------

function guardEdits(text, a, b, { garde }) {
  const name = identOf(garde.trim() || 'EN_TETE_H');
  const top = `#ifndef ${name}\n#define ${name}\n\n`;
  const end = `#endif /* ${name} */\n`;
  if (!text.trim()) return [{ from: 0, to: text.length, text: `${top}\n\n${end}`, a: top.length, b: top.length }];
  // Sous le commentaire qui ouvre le fichier ; à la place de son « #pragma once ».
  let from = 0;
  for (const m of text.matchAll(/[ \t]*(?:\/\/[^\n]*|\/\*[\s\S]*?\*\/)[ \t]*\n|[ \t]*\n/g)) {
    if (m.index !== from) break;
    from = m.index + m[0].length;
  }
  const once = /^[ \t]*#[ \t]*pragma[ \t]+once[^\n]*\n?\s*?\n?/.exec(text.slice(from))?.[0].length || 0;
  const tail = { from: text.length, to: text.length, text: (text.endsWith('\n') ? '\n' : '\n\n') + end, a, b };
  const moved = (at) => (at < from ? at : Math.max(from, at - once) + top.length);
  return [tail, { from, to: from + once, text: top, a: moved(a), b: moved(b) }];
}

// --- Des extraits de code ------------------------------------------------------------------------------------------------

const list = (text) => text.split(/[\s,;]+/).map((n) => identOf(n)).filter(Boolean);

// Une machine à états : le type, un cas par état, chacun menant au suivant.
function stateMachine({ type, etats, fonction }, c) {
  const name = identOf(type || 'Etat');
  const states = list(etats || '');
  const kept = states.length ? states : ['INIT'];
  const said = (s) => (c ? `${name.toUpperCase()}_${s}` : `${name}::${s}`);
  const cases = kept.map((s, k) => `    case ${said(s)}:\n${k + 1 < kept.length ? `        ${c ? '*' : ''}etat = ${said(kept[k + 1])};\n` : ''}        break;\n`).join('');
  const head = c ? `typedef enum {\n${kept.map((s) => `    ${said(s)},\n`).join('')}} ${name};\n` : `enum class ${name} {\n${kept.map((s) => `    ${s},\n`).join('')}};\n`;
  return `${head}\nvoid ${identOf(fonction || 'avancer')}(${name}${c ? ' *' : '& '}etat)\n{\n    switch (${c ? '*' : ''}etat) {\n${cases}    }\n}\n`;
}

const tcpClient = (c) => `#if defined(_WIN32)
#include <winsock2.h>
#include <ws2tcpip.h>
typedef SOCKET socket_t;
#else
#include <netdb.h>
#include <sys/socket.h>
#include <unistd.h>
typedef int socket_t;
#define INVALID_SOCKET (-1)
#define closesocket close
#endif
#include <string.h>

/* Se connecte à un serveur, par son nom ou son adresse ; INVALID_SOCKET : pas de réponse. */
static socket_t {{fonction}}(const char *serveur, const char *port)
{
#if defined(_WIN32)
    WSADATA data;
    if (WSAStartup(MAKEWORD(2, 2), &data) != 0)
        return INVALID_SOCKET;
#endif
    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    struct addrinfo *found = ${c ? 'NULL' : 'nullptr'};
    if (getaddrinfo(serveur, port, &hints, &found) != 0)
        return INVALID_SOCKET;

    socket_t s = INVALID_SOCKET;
    for (struct addrinfo *a = found; a != ${c ? 'NULL' : 'nullptr'}; a = a->ai_next) {
        s = socket(a->ai_family, a->ai_socktype, a->ai_protocol);
        if (s == INVALID_SOCKET)
            continue;
        if (connect(s, a->ai_addr, ${c ? '(int)a->ai_addrlen' : 'static_cast<int>(a->ai_addrlen)'}) == 0)
            break;
        closesocket(s);
        s = INVALID_SOCKET;
    }
    freeaddrinfo(found);
    return s;
}
`;

const STYLES = [['encadré', 'encadré'], ['ligne', 'ligne'], ['compact', 'compact']];
const pick = (values) => ({ pick: values.map((v) => (Array.isArray(v) ? v : [v, v])) });

// Les extraits de l'outil, par groupe.
export const SNIPPETS = [
  {
    name: 'Commentaires',
    entries: [
      {
        name: 'En-tête de fichier', what: 'En tête du fichier : qui l\'a écrit, et le tableau de ses évolutions. Ce que vous y écrivez se retient pour les autres fichiers.',
        params: [
          ['societe', '', 'Société, adresse, téléphone… une ligne chacun', (x) => x.kept.societe || '', { keep: 'societe', lines: true, label: 'Société' }],
          ['auteur', '', 'Dix lettres au plus', (x) => x.kept.auteur || '', { keep: 'auteur', label: 'Auteur' }],
          ['date', '', '', (x) => shortDate(x.date), { label: 'Date' }],
          ['version', '', '', '1.0.0', { label: 'Version' }],
          ['description', '', 'La première évolution', 'Création', { label: 'Description' }],
        ],
        make: fileHeader,
        edits: (text, a, b, values) => {
          if (changeTable(text)) return null;
          const head = fileHeader(values) + (text.trim() ? '\n' : '');
          return [{ from: 0, to: text.trim() ? 0 : text.length, text: head, a: head.length + (text.trim() ? a : 0), b: head.length + (text.trim() ? b : 0) }];
        },
        why: 'Ce fichier a déjà son en-tête : ajoutez-y une évolution.',
      },
      {
        name: 'Évolution', what: 'Une ligne de plus au tableau des évolutions du fichier, où que soit le curseur.',
        params: [
          ['date', '', '', (x) => shortDate(x.date), { label: 'Date' }],
          ['auteur', '', 'Dix lettres au plus', (x) => x.kept.auteur || '', { keep: 'auteur', label: 'Auteur' }],
          ['version', '', 'Celle qui suit la dernière du tableau', (x) => nextVersion(changeTable(x.text)?.version || '') || '1.0.0', { label: 'Version' }],
          ['description', '', '', '', { label: 'Description' }],
        ],
        make: (values) => changeRows(values).join('\n') + '\n',
        once: true, edits: changeEdits, why: 'Ce fichier n\'a pas de tableau des évolutions : insérez d\'abord son en-tête.',
      },
      {
        name: 'Section', what: 'Le titre d\'une partie du fichier.',
        params: [
          ['titre', '', '', 'Paramètres', { label: 'Titre', presets: ['Paramètres', 'Constantes', 'Types', 'Variables', 'Prototypes', 'Fonctions internes', 'Fonctions'] }],
          ['style', '', '', 'encadré', { label: 'Style', ...pick(STYLES) }],
        ],
        make: ({ titre, style }) => commentSection(titre, style),
      },
      {
        name: 'Commentaire de fonction', what: 'Au-dessus de la fonction où est le curseur, ou de celle qui suit : une ligne par paramètre, et ce qu\'elle rend. Taper « /** » puis Entrée fait la même chose.',
        params: [],
        make: () => '/**\n * @brief \n *\n * @param  \n * @return \n */\n',
        edits: (text, a) => {
          const change = functionComment(text, a);
          return change && [change];
        },
        why: 'Placez le curseur dans une fonction qui n\'a pas encore de commentaire, ou juste au-dessus.',
      },
      {
        name: 'Grandes lettres', what: 'Un mot dessiné en grand, qui se voit quand on fait défiler le fichier.',
        params: [
          ['texte', '', 'Lettres sans accent, chiffres, - _ . : / \\ +', (x) => stemOf(x.file).slice(0, 12), { label: 'Texte' }],
          ['motif', '', 'De un à huit caractères par point', '//', { label: 'Motif', presets: ['//', '\\\\', '||', '**', '##', '==', '--', '++'] }],
          ['taille', '', '', 'normale', { label: 'Taille', ...pick(Object.keys(LETTER_SIZES)) }],
          ['forme', '', '', 'lignes', { label: 'Écrit en', ...pick([['lignes', 'lignes « // »'], ['bloc', 'bloc « /* */ »'], ['texte seul', 'texte seul']]) }],
        ],
        make: ({ texte, motif, taille, forme }) => bigLetters(texte, motif, taille, forme),
      },
    ],
  },
  {
    name: 'Programme et en-têtes',
    entries: [
      { name: 'main', what: 'Le point d\'entrée d\'un programme : il affiche les arguments de sa ligne de commande.', params: [], insert: (x) => mainText(x.c) },
      { name: 'WinMain', what: 'Le point d\'entrée d\'un programme Windows sans console.', params: [], insert: (x) => winMain(x.c) },
      { name: 'DllMain', what: 'Ce que Windows appelle quand une DLL est chargée, puis déchargée.', params: [], insert: (x) => dllMain(x.c) },
      {
        name: 'Garde d\'en-tête', what: 'Entoure tout le fichier de « #ifndef … #endif » : l\'inclure deux fois ne le lit qu\'une. Elle remplace « #pragma once ».',
        params: [['garde', '', 'La macro qui dit que le fichier est lu', (x) => guardOf(x.file), { label: 'Macro' }]],
        make: ({ garde }) => `#ifndef ${identOf(garde)}\n#define ${identOf(garde)}\n\n…\n\n#endif /* ${identOf(garde)} */\n`,
        edits: guardEdits,
      },
      {
        name: 'Bloc extern "C"', what: 'Des déclarations qu\'un programme en C et un programme en C++ peuvent tous deux inclure. Il entoure la sélection.',
        params: [], insert: '#ifdef __cplusplus\nextern "C" {\n#endif\n\n{{|}}\n\n#ifdef __cplusplus\n}\n#endif\n',
      },
    ],
  },
  {
    name: 'Erreurs',
    entries: [
      {
        name: 'Sortie unique (goto)', lang: 'c', what: 'Une ressource ouverte, et un seul endroit où la rendre, quoi qu\'il arrive entre les deux.', header: 'stdio.h',
        params: [
          ['type', '', '', 'FILE *', { label: 'Type' }], ['ressource', '', '', 'fichier', { label: 'Ressource' }],
          ['ouvrir', '', '', 'fopen("donnees.bin", "rb")', { label: 'L\'ouvrir' }], ['fermer', '', '', 'fclose', { label: 'La rendre' }],
        ],
        make: ({ type, ressource, ouvrir, fermer }) => `int status = 0;\n\n${type}${/[*&]$/.test(type) ? '' : ' '}${ressource} = ${ouvrir};\nif (${ressource} == NULL) {\n    status = -1;\n    goto cleanup;\n}\n\n{{|}}\n\ncleanup:\nif (${ressource} != NULL)\n    ${fermer}(${ressource});\nreturn status;\n`,
      },
      {
        name: 'Ressource rendue toute seule', lang: 'cpp', what: 'Une ressource du C (un fichier, une prise…) rendue dès qu\'on quitte le bloc, même par une exception.', header: 'cstdio, memory',
        params: [
          ['type', '', 'Ce sur quoi pointe la ressource', 'std::FILE', { label: 'Type' }], ['ressource', '', '', 'fichier', { label: 'Ressource' }],
          ['ouvrir', '', '', 'std::fopen("donnees.bin", "rb")', { label: 'L\'ouvrir' }], ['fermer', '', '', 'std::fclose', { label: 'La rendre' }], failField(),
        ],
        insert: 'auto rendre = []({{type}}* p) { {{fermer}}(p); };\nstd::unique_ptr<{{type}}, decltype(rendre)> {{ressource}}({{ouvrir}}, rendre);\nif (!{{ressource}}) {\n    {{sinon}}\n}\n\n{{|}}\n',
      },
      {
        name: 'Macro de contrôle', lang: 'c', what: 'Une macro qui essaie une expression, et va à « cleanup » si elle échoue : à écrire avant les fonctions qui s\'en servent.',
        params: [['macro', '', '', 'CHECK', { label: 'Macro' }]],
        insert: '#define {{macro}}(expr) \\\n    do { \\\n        status = (expr); \\\n        if (status < 0) \\\n            goto cleanup; \\\n    } while (0)\n',
      },
    ],
  },
  {
    name: 'Fichiers et communication',
    entries: [
      {
        name: 'Lire un fichier ligne à ligne', lang: 'c', what: 'Un fichier de texte, une ligne à la fois, sans sa fin de ligne.', header: 'stdio.h, string.h',
        params: [
          ['chemin', '', '', '"donnees.txt"', { label: 'Fichier', path: 'open' }], ['fichier', '', '', 'f', { label: 'Variable' }],
          ['taille', '', 'La plus longue ligne qu\'on lit d\'un coup', '512', { label: 'Tampon' }], failField(),
        ],
        insert: 'FILE *{{fichier}} = fopen({{chemin}}, "r");\nif ({{fichier}} == NULL) {\n    perror({{chemin}});\n    {{sinon}}\n}\n\nchar ligne[{{taille}}];\nwhile (fgets(ligne, sizeof(ligne), {{fichier}}) != NULL) {\n    ligne[strcspn(ligne, "\\r\\n")] = \'\\0\';\n    {{|}}\n}\nfclose({{fichier}});\n',
      },
      {
        name: 'Lire un fichier ligne à ligne', lang: 'cpp', what: 'Un fichier de texte, une ligne à la fois, sans sa fin de ligne.', header: 'fstream, iostream, string',
        params: [['chemin', '', '', '"donnees.txt"', { label: 'Fichier', path: 'open' }], ['fichier', '', '', 'fichier', { label: 'Variable' }], failField()],
        insert: 'std::ifstream {{fichier}}({{chemin}});\nif (!{{fichier}}) {\n    std::cerr << {{chemin}} << " : fichier illisible\\n";\n    {{sinon}}\n}\n\nstd::string ligne;\nwhile (std::getline({{fichier}}, ligne)) {\n    {{|}}\n}\n',
      },
      {
        name: 'Ouvrir un port série (Windows)', what: 'Un port COM ouvert et réglé : 8 bits, sans parité, un bit d\'arrêt, une seconde d\'attente au plus.', header: 'windows.h',
        params: [
          ['port', '', '', 'COM3', { label: 'Port', presets: ['COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM10'] }],
          ['vitesse', '', 'En bauds', '115200', { label: 'Vitesse', presets: ['9600', '19200', '38400', '57600', '115200', '921600'] }], ['variable', '', '', 'port', { label: 'Variable' }], failField(),
        ],
        insert: (x) => {
          const none = x.c ? 'NULL' : 'nullptr';
          const zero = x.c ? ' = { 0 }' : '{}';
          return `HANDLE {{variable}} = CreateFileA("\\\\\\\\.\\\\{{port}}", GENERIC_READ | GENERIC_WRITE, 0, ${none}, OPEN_EXISTING, 0, ${none});\nif ({{variable}} == INVALID_HANDLE_VALUE) {\n    {{sinon}}\n}\n\n`
            + `DCB dcb${zero};\ndcb.DCBlength = sizeof(dcb);\nGetCommState({{variable}}, &dcb);\ndcb.BaudRate = {{vitesse}};\ndcb.ByteSize = 8;\ndcb.Parity = NOPARITY;\ndcb.StopBits = ONESTOPBIT;\nSetCommState({{variable}}, &dcb);\n\n`
            + `COMMTIMEOUTS delais${zero};\ndelais.ReadIntervalTimeout = 50;\ndelais.ReadTotalTimeoutConstant = 1000;\ndelais.WriteTotalTimeoutConstant = 1000;\nSetCommTimeouts({{variable}}, &delais);\n\n{{|}}\n\nCloseHandle({{variable}});\n`;
        },
      },
      {
        name: 'Client TCP', what: 'Une fonction qui se connecte à un serveur, sous Windows comme sous Linux ; on lui parle ensuite avec send et recv. À écrire en dehors de toute fonction.',
        note: ['Windows : ws2_32', 'Sous Windows, ajoutez « ws2_32 » aux bibliothèques à lier : les options du projet.'],
        params: [['fonction', '', '', 'connecter', { label: 'Fonction' }]], insert: (x) => tcpClient(x.c),
      },
    ],
  },
  {
    name: 'Structure',
    entries: [
      {
        name: 'Machine à états', what: 'Le type de ses états, et la fonction qui passe de l\'un à l\'autre. À écrire en dehors de toute fonction.',
        params: [
          ['type', '', '', 'Etat', { label: 'Type' }], ['etats', '', 'Séparés par des virgules', 'INIT, ATTENTE, MARCHE, ERREUR', { label: 'États' }],
          ['fonction', '', '', 'avancer', { label: 'Fonction' }],
        ],
        make: (values, x) => stateMachine(values, x.c),
      },
    ],
  },
];

// Ce qu'on fait quand rien ne va : le même champ pour plusieurs extraits.
function failField() {
  return ['sinon', '', 'Ce que fait votre fonction si cela échoue', 'return -1;', { label: 'En cas d\'échec' }];
}

for (const group of SNIPPETS) for (const e of group.entries) Object.assign(e, { kind: 'snippet', path: ['Extraits', group.name] });

// Les groupes d'une langue.
export const snippetsFor = (c) => SNIPPETS.map((g) => ({ name: g.name, entries: g.entries.filter((e) => !e.lang || (e.lang === 'c') === c) })).filter((g) => g.entries.length);

// --- Les extraits de l'utilisateur --------------------------------------------------------------------------------------------

// Un champ : {{son nom}}, ou {{son nom=sa valeur}}. Son nom commence par une lettre : « {{1, 2}} » est du C++.
const FIELD = /\{\{\s*(\p{L}[\p{L}\d _'’-]*?)\s*(?:=([^{}\n]*))?\}\}/gu;

// La fiche d'un extrait gardé : { name, what, code } ; ses champs, dans l'ordre où il les nomme.
export function ownSnippet({ name, what = '', code }) {
  const params = new Map();
  for (const [, field, start] of code.matchAll(FIELD)) {
    const known = params.get(field);
    if (known && start === undefined) continue;
    const auto = KNOWN[bare(field)];
    const keep = ['auteur', 'societe'].includes(bare(field)) ? bare(field) : '';
    params.set(field, [field, '', '', start !== undefined ? start.trim() : auto ? auto : keep ? (x) => x.kept[keep] || '' : field, { label: field, ...(keep ? { keep, lines: keep === 'societe' } : {}) }]);
  }
  return { name, what, kind: 'snippet', path: ['Extraits', 'Mes extraits'], own: true, code, params: [...params.values()], insert: code.replace(FIELD, (all, field) => `{{${field}}}`) };
}

// Un morceau de code sans le retrait que toutes ses lignes ont en commun : ce qu'on garde d'une sélection.
export function dedent(code) {
  const rows = code.replace(/^(?:[ \t]*\n)+|\s+$/g, '').split('\n');
  // La première ligne d'une sélection commence souvent après son retrait : on ne compte que les suivantes, si elles en ont un.
  const leads = rows.filter((r, k) => r.trim() && !(k === 0 && /^\S/.test(r)) && !/^#/.test(r)).map((r) => /^[ \t]*/.exec(r)[0].length);
  const most = leads.length ? Math.min(...leads) : 0;
  return rows.map((r) => r.slice(Math.min(most, /^[ \t]*/.exec(r)[0].length))).join('\n') + '\n';
}

// Les noms des champs d'un code, pour les dire pendant qu'on l'écrit.
export const fieldsOf = (code) => [...new Set([...code.matchAll(FIELD)].map(([, field]) => field))];
