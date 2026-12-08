// Tracé des fils tel qu'il était jusqu'à la version 0.6 : il sert de référence au nouveau, qui doit
// donner les mêmes tracés et les mêmes points de dérivation pour les fils qui se tracent seuls
// (voir test_ui_fils.py). Ne plus le modifier.

export function routeWires(wires) {
  const paths = new Map();
  const junctions = [];
  const groups = new Map();   // abscisse du tronçon vertical -> Map(net -> description)
  const reach = new Map();    // net -> abscisse la plus lointaine atteinte sur la ligne de la source
  const trunks = [];          // tronçons verticaux : { net, x, srcY, targets }
  const straight = [];        // fils droits ou à rebours, tracés un par un
  for (const w of wires) {
    if (w.x2 - w.x1 < 20 || w.y1 === w.y2) {
      paths.set(w.id, wirePath(w.x1, w.y1, w.x2, w.y2));
      straight.push(w);
      continue;
    }
    const mx = Math.round((w.x1 + w.x2) / 20) * 10;
    if (!groups.has(mx)) groups.set(mx, new Map());
    const nets = groups.get(mx);
    if (!nets.has(w.net)) nets.set(w.net, { srcY: w.y1, lo: w.y1, hi: w.y1, targets: [], wires: [], left: -Infinity, right: Infinity });
    const net = nets.get(w.net);
    net.lo = Math.min(net.lo, w.y2);
    net.hi = Math.max(net.hi, w.y2);
    net.left = Math.max(net.left, w.x1);
    net.right = Math.min(net.right, w.x2);
    net.targets.push(w.y2);
    net.wires.push(w);
  }

  // Croisements produits si le tronçon de « l » est à gauche de celui de « r ».
  const crossings = (l, r) => (r.srcY > l.lo && r.srcY < l.hi ? 1 : 0) + l.targets.filter((y) => y > r.lo && y < r.hi).length;

  for (const [mx, nets] of groups) {
    const order = [];
    for (const net of [...nets.values()].sort((a, b) => b.srcY - a.srcY)) {
      let at = order.length;
      while (at > 0 && crossings(net, order[at - 1]) < crossings(order[at - 1], net)) at--;
      order.splice(at, 0, net);
    }
    const room = Math.min(...order.map((n) => n.right)) - Math.max(...order.map((n) => n.left)) - 20;
    const spacing = order.length > 1 ? Math.max(4, Math.min(10, room / (order.length - 1))) : 0;
    order.forEach((net, i) => {
      const x = Math.min(net.right - 10, Math.max(net.left + 10, mx + (i - (order.length - 1) / 2) * spacing));
      for (const w of net.wires) paths.set(w.id, roundedPath([[w.x1, w.y1], [x, w.y1], [x, w.y2], [w.x2, w.y2]], 5));
      const name = net.wires[0].net;
      trunks.push({ net: name, x, srcY: net.srcY, targets: net.targets });
      reach.set(name, Math.max(reach.get(name) ?? -Infinity, x));
    });
  }
  for (const w of straight) {
    if (w.y1 === w.y2 && w.x2 > w.x1) reach.set(w.net, Math.max(reach.get(w.net) ?? -Infinity, w.x2));
  }

  // Jonctions : sur un tronçon vertical, toute ligne située strictement entre ses extrémités ;
  // sur la ligne de la source, tout tronçon que le fil dépasse pour aller plus loin.
  for (const t of trunks) {
    const lo = Math.min(t.srcY, ...t.targets);
    const hi = Math.max(t.srcY, ...t.targets);
    for (const y of new Set(t.targets)) {
      if (y > lo && y < hi) junctions.push({ net: t.net, x: t.x, y });
    }
    if ((t.srcY > lo && t.srcY < hi) || reach.get(t.net) > t.x) junctions.push({ net: t.net, x: t.x, y: t.srcY });
  }
  return { paths, junctions };
}
export function wirePath(x1, y1, x2, y2) {
  let pts;
  if (x2 > x1 && y1 === y2) return `M${x1} ${y1}H${x2}`;
  if (x2 - x1 >= 8) {
    // Le tronçon vertical se cale sur la grille quand la place le permet (bornes très proches : au milieu).
    const mx = x2 - x1 >= 20 ? Math.round((x1 + x2) / 20) * 10 : (x1 + x2) / 2;
    pts = [[x1, y1], [mx, y1], [mx, y2], [x2, y2]];
  } else {
    // La cible est à gauche de la source : le fil contourne par le milieu, ou par le dessous.
    const my = Math.abs(y2 - y1) >= 60 ? Math.round((y1 + y2) / 20) * 10 : Math.max(y1, y2) + 40;
    pts = [[x1, y1], [x1 + 15, y1], [x1 + 15, my], [x2 - 15, my], [x2 - 15, y2], [x2, y2]];
  }
  return roundedPath(pts, 5);
}
function roundedPath(pts, radius) {
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [px, py] = pts[i - 1];
    const [cx, cy] = pts[i];
    const [nx, ny] = pts[i + 1];
    const d1 = Math.hypot(cx - px, cy - py);
    const d2 = Math.hypot(nx - cx, ny - cy);
    const r = Math.min(radius, d1 / 2, d2 / 2);
    if (r < 0.5) {
      d += `L${cx} ${cy}`;
      continue;
    }
    const ax = cx - ((cx - px) / d1) * r;
    const ay = cy - ((cy - py) / d1) * r;
    const bx = cx + ((nx - cx) / d2) * r;
    const by = cy + ((ny - cy) / d2) * r;
    d += `L${ax} ${ay}Q${cx} ${cy} ${bx} ${by}`;
  }
  const last = pts[pts.length - 1];
  return d + `L${last[0]} ${last[1]}`;
}
