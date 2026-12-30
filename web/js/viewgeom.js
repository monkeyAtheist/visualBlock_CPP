// viewgeom.js — la géométrie d'un dessin : aligner des éléments, les répartir, leur donner la même taille, dire l'ordre
// où on les lit.
//
// Pour l'éditeur d'une vue web (designer.js) et pour la face-avant d'un VI (face.js), qui rangent leurs éléments de la
// même façon. Des rectangles en entrée — { key, x, y, w, h }, en pixels du modèle —, rien de la page ni de l'éditeur :
// ce module s'essaie sous Node (tests/editeur.test.mjs).

// Ce que les menus proposent pour ranger des éléments, dans leur ordre. Aligner : trois repères en X — le bord gauche,
// l'axe, le bord droit —, puis trois en Y. Répartir, en largeur ou en hauteur. Donner la même largeur, la même hauteur.
export const SIDES = [['left', 'À gauche'], ['center', 'Centrer en X'], ['right', 'À droite'], ['top', 'En haut'], ['middle', 'Centrer en Y'], ['bottom', 'En bas']];
export const SPREADS = [['h', 'Répartir en largeur'], ['v', 'Répartir en hauteur']];
export const SIZES = [['w', 'Même largeur'], ['h', 'Même hauteur']];

// L'axe où un alignement déplace : 'x' pour un repère en X, 'y' pour un repère en Y.
export const axisOf = (side) => (side === 'top' || side === 'middle' || side === 'bottom' ? 'y' : 'x');

// Aligne des rectangles sur un repère (SIDES). Deux au moins : sur le bord, ou sur l'axe, du rectangle qui les entoure
// tous — à gauche, c'est le plus à gauche qui ne bouge pas ; « Centrer en X » les met l'un sous l'autre, leurs centres
// sur une même verticale. Un seul, et un cadre { x, y, w, h } — la fenêtre — : il se centre dans ce cadre, et ne
// s'aligne sur aucun de ses bords. Jamais avant le bord du dessin (0).
// Rend ceux qui bougent : [[clé, sa nouvelle position sur l'axe de ce repère (axisOf)], …].
export function aligned(rects, side, frame = null) {
  const at = axisOf(side);
  const size = at === 'y' ? 'h' : 'w';
  const centring = side === 'center' || side === 'middle';
  let low;
  let high;
  if (rects.length >= 2) {
    low = Math.min(...rects.map((r) => r[at]));
    high = Math.max(...rects.map((r) => r[at] + r[size]));
  } else if (rects.length === 1 && frame && centring) {
    low = frame[at] ?? 0;
    high = low + frame[size];
  } else {
    return [];
  }
  const moved = [];
  for (const r of rects) {
    const said = centring ? (low + high - r[size]) / 2 : side === 'left' || side === 'top' ? low : high - r[size];
    const place = Math.max(0, Math.round(said));
    if (place !== r[at]) moved.push([r.key, place]);
  }
  return moved;
}

// Donne à des rectangles, deux au moins, la même largeur ('w') ou la même hauteur ('h') : la plus grande d'entre eux.
// Rend ceux qui changent : [[clé, sa nouvelle taille], …].
export function sized(rects, dim) {
  if (rects.length < 2) return [];
  const most = Math.max(...rects.map((r) => r[dim]));
  return rects.filter((r) => r[dim] !== most).map((r) => [r.key, most]);
}

// Ce qu'un menu propose pour ranger les éléments choisis, en trois groupes : { sides, spreads, sizes }, chacun une liste
// de lignes { key, icon, label, disabled, action }. chosen : { count, combien sont choisis ; tall, combien d'entre eux ont une
// hauteur qui se règle ; framed, il y a une fenêtre où centrer un élément seul ; held, cet élément seul est posé dans un
// panneau ou dans des onglets, et c'est là qu'il se centre }. act : { align(repère), spread(sens),
// size(dimension) }. Une ligne est grisée quand elle n'aurait rien à faire : il faut deux éléments pour aligner et pour
// donner la même taille, trois pour répartir ; un seul se centre dans la fenêtre — dans ce qui le contient, s'il est
// posé dans un conteneur —, et sa ligne le dit. key : le début des
// clés des lignes — « m-view » donne « m-view-align-left », « m-view-spread-h », « m-view-size-w ».
export function arrangeGroups(chosen, act, key) {
  const { count, tall = count, framed = false, held = false } = chosen;
  const alone = count === 1 && framed;
  const where = held ? 'son conteneur' : 'la fenêtre';
  const side = ([id, label]) => {
    const centring = id === 'center' || id === 'middle';
    return { key: `${key}-align-${id}`, icon: 'align-' + id, label: alone && centring ? `${label} dans ${where}` : label, disabled: !(count >= 2 || (alone && centring)), action: () => act.align(id) };
  };
  return {
    sides: SIDES.map(side),
    spreads: SPREADS.map(([way, label]) => ({ key: `${key}-spread-${way}`, icon: 'spread-' + way, label, disabled: count < 3, action: () => act.spread(way) })),
    sizes: SIZES.map(([dim, label]) => ({ key: `${key}-size-${dim}`, icon: 'size-' + dim, label, disabled: (dim === 'h' ? tall : count) < 2, action: () => act.size(dim) })),
  };
}

// Les mêmes lignes en un seul menu, un trait entre les repères en X et ceux en Y, puis entre les groupes.
export function arrangeItems(chosen, act, key) {
  const g = arrangeGroups(chosen, act, key);
  return [...g.sides.slice(0, 3), '-', ...g.sides.slice(3), '-', ...g.spreads, '-', ...g.sizes];
}

// Le pas d'un déplacement sur la grille, pour tout ce qu'on déplace ensemble : celui qui mène le repère du groupe —
// l'élément qu'on tire, ou le coin de ce qui est choisi —, parti de ref { x, y }, sur la grille, une fois avancé de dx et
// de dy. Un seul pas pour tous, au lieu de ramener chacun à la grille de son côté : ce qu'on a rangé au pixel — centré,
// réparti — reste rangé quand on le déplace. Rend [le pas en x, le pas en y].
export const stepOnGrid = (ref, dx, dy, grid) => [Math.round((ref.x + dx) / grid) * grid - ref.x, Math.round((ref.y + dy) / grid) * grid - ref.y];

// Répartit des rectangles le long d'un axe — 'h', en largeur ; 'v', en hauteur. Les deux du bout restent où ils sont ;
// les autres se rangent entre eux, dans l'ordre où ils étaient, le même vide entre deux voisins (un vide négatif, s'ils
// ne tiennent pas : ils se recouvrent alors d'autant, tous de la même façon).
// Rend ceux qui bougent : [[clé, sa nouvelle position sur l'axe], …]. Il en faut trois.
export function spread(rects, way) {
  const [at, size] = way === 'v' ? ['y', 'h'] : ['x', 'w'];
  if (rects.length < 3) return [];
  const line = [...rects].sort((a, b) => a[at] - b[at] || a[at] + a[size] - (b[at] + b[size]));
  const first = line[0];
  const last = line[line.length - 1];
  const filled = line.reduce((sum, r) => sum + r[size], 0);
  const gap = (last[at] + last[size] - first[at] - filled) / (line.length - 1);
  const moved = [];
  let next = first[at] + first[size] + gap;
  for (const r of line.slice(1, -1)) {
    const place = Math.round(next);
    if (place !== r[at]) moved.push([r.key, place]);
    next += r[size] + gap;
  }
  return moved;
}

// Des rectangles dans l'ordre où on les lit : de haut en bas, ligne par ligne. Deux rectangles sont sur la même ligne
// quand leurs hauteurs se recouvrent de plus de la moitié de la plus petite.
function inOrder(rects) {
  if (rects.length < 2) return rects;
  const rows = [];
  for (const r of [...rects].sort((a, b) => a.y - b.y || a.x - b.x)) {
    const head = rows[rows.length - 1]?.[0];
    const shared = head ? Math.min(head.y + head.h, r.y + r.h) - Math.max(head.y, r.y) : 0;
    if (head && shared > Math.min(head.h, r.h) / 2) rows[rows.length - 1].push(r);
    else rows.push([r]);
  }
  return rows.flatMap(alongRow);
}

// Une ligne, de gauche à droite. Son plus haut rectangle la partage : ce qui est à sa gauche se lit avant lui, ce qui est
// à sa droite après, et chacun de ces deux côtés se lit à son tour de haut en bas. Des rectangles de même hauteur vont
// ainsi de gauche à droite ; à côté d'un cadre, une colonne de champs se lit de haut en bas, et non d'après ses retraits.
function alongRow(row) {
  if (row.length < 2) return row;
  const tall = row.reduce((best, r) => (r.h > best.h ? r : best));
  const middle = (r) => r.x + r.w / 2;
  const others = row.filter((r) => r !== tall);
  return [...inOrder(others.filter((r) => middle(r) < middle(tall))), tall, ...inOrder(others.filter((r) => middle(r) >= middle(tall)))];
}

// L'ordre où on lit des éléments : de haut en bas et de gauche à droite ; ceux qu'un même cadre entoure se suivent, et
// le cadre tient leur place parmi le reste — un cadre dans un cadre, de même, parmi ce que le grand entoure.
// frames : les cadres du dessin, des rectangles eux aussi. Un élément est dans le plus petit cadre qui contient son
// centre ; un cadre, dans le plus petit qui contient le sien et qui est plus grand que lui. Un cadre qui n'entoure aucun
// élément ne compte pas. Rend les clés des éléments, dans l'ordre.
export function readingOrder(rects, frames = []) {
  const area = (f) => f.w * f.h;
  const inside = (r, f) => {
    const cx = r.x + r.w / 2;
    const cy = r.y + r.h / 2;
    return cx >= f.x && cx <= f.x + f.w && cy >= f.y && cy <= f.y + f.h;
  };
  const holder = (r, larger) => frames.filter((f) => f !== r && inside(r, f) && (!larger || area(f) > area(r))).sort((a, b) => area(a) - area(b))[0] ?? null;
  const held = new Map([[null, []]]);   // un cadre — ou rien : le dessin — et ce qu'il entoure directement
  for (const f of frames) held.set(f, []);
  for (const r of rects) held.get(holder(r, false)).push(r);
  for (const f of frames) held.get(holder(f, true)).push(f);
  const full = (u) => !held.has(u) || held.get(u).some(full);
  const read = (units) => inOrder(units.filter(full)).flatMap((u) => (held.has(u) ? read(held.get(u)) : [u.key]));
  return read(held.get(null));
}
