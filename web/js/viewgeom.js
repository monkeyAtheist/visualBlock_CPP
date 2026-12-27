// viewgeom.js — la géométrie d'un dessin de vue web : répartir des éléments, dire l'ordre où on les lit.
//
// Pour l'éditeur de la vue (designer.js). Des rectangles en entrée — { key, x, y, w, h }, en pixels du modèle —, rien de
// la page ni de l'éditeur : ce module s'essaie sous Node (tests/editeur.test.mjs).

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
