// search.js — chercher et remplacer dans des textes : dans un fichier (la barre de recherche), dans tous ceux d'un projet
// (l'onglet « Rechercher » du panneau du bas). Pur, sans DOM : essayé sous Node (tests/code.test.mjs).
//
// Une recherche : { text, cased, word, regex } — ce qu'on cherche ; en distinguant les majuscules ; un mot entier ; une
// expression régulière, celle de JavaScript.

const literal = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// L'expression d'une recherche : { re } ; { error } si elle ne se lit pas ; {} si l'on ne cherche rien.
export function pattern({ text = '', cased = false, word = false, regex = false } = {}) {
  if (!text) return {};
  const source = regex ? text : literal(text.replace(/\r\n?/g, '\n'));
  const flags = 'gm' + (cased ? '' : 'i');
  try {
    const re = new RegExp(source, flags);
    if (!word) return { re };
  } catch (err) {
    return { error: `Expression non lue : ${FAULTS.find(([sign]) => err.message.includes(sign))?.[1] || 'faute d\'écriture'}.` };
  }
  try {
    // Un mot entier, accents compris, ce que « \b » ne sait pas ; mais « u » refuse des échappements que l'autre forme admet.
    return { re: new RegExp(`(?<![\\p{L}\\p{N}_])(?:${source})(?![\\p{L}\\p{N}_])`, flags + 'u') };
  } catch {
    return { re: new RegExp(`\\b(?:${source})\\b`, flags) };
  }
}

const FAULTS = [['Unterminated group', 'une parenthèse n\'est pas refermée'], ['Unterminated character class', 'un crochet n\'est pas refermé'],
  ['Unmatched', 'une parenthèse fermée n\'est pas ouverte'], ['Nothing to repeat', '« * », « + » ou « ? » ne suit rien'], ['at end of pattern', 'elle finit par « \\ »'],
  ['Invalid group', 'ce groupe n\'existe pas'], ['out of order', 'un intervalle est à l\'envers']];

// Ce que l'expression trouve dans un texte : [{ from, to }], sans les places vides ; most, le plus qu'on en rend.
export function matches(text, re, most = 20000) {
  const out = [];
  if (!re) return out;
  re.lastIndex = 0;
  for (let m = re.exec(text); m && out.length < most; m = re.exec(text)) {
    if (m[0]) out.push({ from: m.index, to: m.index + m[0].length });
    else re.lastIndex++;
  }
  re.lastIndex = 0;
  return out;
}

// Ce que devient une place trouvée. D'une expression régulière, « $1 » reprend un groupe, « \n » une fin de ligne, « \t » une
// tabulation ; sinon le texte est pris tel quel.
export function replacement(text, match, re, by, regex) {
  if (!regex) return by;
  const with_ = by.replace(/\\([nt\\])/g, (_, c) => (c === 'n' ? '\n' : c === 't' ? '\t' : '\\'));
  const once = new RegExp(re.source, re.flags.replace('g', 'y'));
  once.lastIndex = match.from;
  const found = once.exec(text);
  if (!found) return with_;
  return with_.replace(/\$(\$|&|\d{1,2})/g, (all, what) => (what === '$' ? '$' : what === '&' ? found[0] : Number(what) < found.length ? found[Number(what)] ?? '' : all));
}

// Tout remplacer : le changement du plus petit morceau qui contient toutes les places, { from, to, text, count } ; null, aucune.
export function replaceAll(text, list, re, by, regex) {
  if (!list.length) return null;
  const from = list[0].from;
  const to = list[list.length - 1].to;
  let out = '';
  let at = from;
  for (const m of list) {
    out += text.slice(at, m.from) + replacement(text, m, re, by, regex);
    at = m.to;
  }
  return { from, to, text: out, count: list.length };
}

// La place trouvée où aller depuis at : la suivante, ou la précédente (back) ; à la fin, la première. -1 : aucune.
export function nearest(list, at, back = false) {
  if (!list.length) return -1;
  if (back) {
    for (let k = list.length - 1; k >= 0; k--) if (list[k].to <= at) return k;
    return list.length - 1;
  }
  const k = list.findIndex((m) => m.from >= at);
  return k < 0 ? 0 : k;
}

// Les lignes d'un texte où quelque chose est trouvé : [{ line, column, from, to, before, found, after }], before, found et
// after étant le texte de la ligne autour de la place, coupé s'il est long.
export function matchLines(text, list, around = 80) {
  const out = [];
  let line = 1;
  let start = 0;
  let next = text.indexOf('\n');
  for (const m of list) {
    while (next >= 0 && next < m.from) {
      line++;
      start = next + 1;
      next = text.indexOf('\n', start);
    }
    const end = next < 0 ? text.length : next;
    const stop = Math.min(m.to, end);
    const lead = text.slice(start, m.from);
    const before = lead.trimStart();
    out.push({
      line, column: m.from - start + 1, from: m.from, to: m.to,
      before: before.length > around ? '…' + before.slice(-around) : before,
      found: text.slice(m.from, stop) + (m.to > end ? '…' : ''),
      after: text.slice(stop, Math.min(end, stop + around * 2)) + (end > stop + around * 2 ? '…' : ''),
    });
  }
  return out;
}
