// Des éléments à soi tirés au hasard, et ce qui doit toujours en être vrai (web/js/ownmodel.js) : posé, étiré, repris de son
// modèle, gardé de nouveau, défait. Lancé par tests/test_elements_personnels.py, sous Node ; à la main, pour en tirer plus :
//   node tests/hasard_elements_personnels.mjs [graine] [combien]
// Un cas qui échoue dit sa graine : la même commande, avec elle et 1, le rejoue seul.
import assert from 'node:assert/strict';

const { addValue, modelOf, captured, isBlock, blockOf, newBlock, suits, linkBlock, resizeBlock, isStale, refreshBlock, loosenBlock } = await import('../web/js/ownmodel.js');
const { holdersOf, innerBox } = await import('../web/js/viewsheet.js');
const { isItemName } = await import('../web/js/doc.js');
const { boundsOf } = await import('../web/js/decor.js');

// --- Le hasard, le même à chaque fois ---

let graine = Number(process.argv[2] || 1);
const hasard = () => { graine = (graine * 1103515245 + 12345) % 2147483648; return graine / 2147483648; };
const entier = (n) => Math.floor(hasard() * n);
const un = (liste) => liste[entier(liste.length)];
const copie = (o) => JSON.parse(JSON.stringify(o));

// --- Ce qu'on tire ---

// Des formes, et le type de ce que chacune montre : rien pour un décor, ni pour une horloge, qui montre l'heure du poste.
const FORMES = {
  label: '', led: 'bool', field: 'f64', gauge: 'f64', panel: '', tabs: 'string', chart: 'f64', slider: 'f64', image: '', shape: '', line: '', menu: 'string', knob: 'f64',
  text: 'string', clock: '',
};
const REGLENT = ['slider', 'knob', 'menu'];
const NOMS = ['Vanne', 'Température (°C)', 'Un très long nom d\'élément à moi', '7 segments', 'Filaire'];
const VARIABLES = ['f64', 'bool', 'string'].flatMap((type) => ['control', 'indicator'].flatMap((role) => ['a', 'b', 'c'].map((n) => {
  const id = type + role[0] + n;
  return { id, name: id, scope: n === 'b' ? 'local' : role === 'control' ? 'in' : 'out', type, role };
})));
const fields = () => [];

// Des règles pour une pièce (rules.js) : chacune suit une valeur de l'élément, une neuve ou l'une de celles qu'il a.
function desRegles(it, values) {
  const donne = { fill: () => un(['red', 'green', null]), text: () => un(['', 'Ouverte']), invisible: () => hasard() < 0.5 };
  const cles = ['fill', 'invisible', 'x', 'y', ...(it.w ? ['w'] : []), ...(it.h ? ['h'] : []), ...(it.kind === 'label' ? ['text'] : []), ...(TOURNENT.includes(it.kind) ? ['angle'] : [])];
  return Array.from({ length: 1 + entier(2) }, () => {
    const type = un(['bool', 'f64', 'string']);
    const role = un(['control', 'indicator']);
    const deja = hasard() < 0.5 ? values.find((v) => v.type === type) : null;
    const value = deja || addValue(values, `suivie ${it.id}`, type, role === 'control');
    const key = un(cles);
    const at = { bool: () => hasard() < 0.5, f64: () => entier(200) - 50, string: () => un(['', 'marche']) }[type];
    return { key, var: value.id, map: Array.from({ length: entier(4) }, () => [at(), (donne[key] || (() => entier(200) - (key === 'w' || key === 'h' ? 0 : 60)))()]) };
  });
}
const TOURNENT = ['label', 'line', 'shape', 'image'];

// Un modèle : une à douze pièces, les unes dans les autres ou non, chacune montrant une valeur à elle ou celle d'une autre.
function unModele() {
  const items = [];
  const values = [];
  const conteneurs = [''];
  for (let k = 1 + entier(12); k > 0; k--) {
    const kind = un(Object.keys(FORMES));
    const tient = kind === 'panel' || kind === 'tabs';
    const it = { id: `${kind}${items.length + 1}`, kind, x: entier(300), y: entier(300) };
    if (tient || hasard() < 0.6) it.w = 40 + entier(300);
    if (tient || (it.w && hasard() < 0.7)) it.h = 40 + entier(300);
    if (kind === 'line' && hasard() < 0.5) it.way = un(['v', 'up', 'down']);
    if (kind === 'tabs') it.pages = [{ id: 'p1', title: 'Un' }, { id: 'p2', title: 'Deux' }];
    if (kind === 'menu') it.menus = [{ id: 'f', title: 'Fichier' }];
    if (kind === 'menu' && hasard() < 0.3) it.dock = un(['left', 'bottom']);
    if (kind === 'image') it.src = un(['a.png', 'b.png']);
    const dans = un(conteneurs);
    if (dans) it.in = dans;
    if (dans.startsWith('tabs')) it.page = un(['p1', 'p2']);
    if (tient && hasard() < 0.5) it.text = 'Titre';
    if (tient) conteneurs.push(it.id);
    if (FORMES[kind] && (!['tabs', 'menu'].includes(kind) || hasard() < 0.5)) {
      const role = REGLENT.includes(kind) ? 'control' : 'indicator';
      const deja = hasard() < 0.3 ? values.find((v) => v.type === FORMES[kind] && v.role === role) : null;
      const value = deja || addValue(values, it.id, FORMES[kind], role === 'control');
      it.var = value.id;
      if (kind !== 'tabs' && kind !== 'menu') it.role = role;
      if (kind === 'chart' && hasard() < 0.5) it.more = [addValue(values, `aussi ${it.id}`, 'f64', false).id];
    }
    if (TOURNENT.includes(kind) && hasard() < 0.4) it.angle = un([90, -90, 45, 180, -12.5]);
    if (hasard() < 0.35) it.rules = desRegles(it, values);
    items.push(it);
  }
  return { key: 'k', name: un(NOMS), w: 50 + entier(500), h: 50 + entier(500), values, items };
}

// Le même, retouché : des pièces en moins, en plus, déplacées, réglées, sorties de leur conteneur.
function retouche(modele) {
  const m = copie(modele);
  m.w += entier(3) * 20;
  if (m.items.length > 1 && hasard() < 0.3) {
    const parti = un(m.items).id;
    const reste = m.items.filter((it) => !chaine(m.items, it.id).includes(parti));
    if (reste.length) m.items = reste;
  }
  for (let k = entier(3); k > 0; k--) {
    const kind = un(['label', 'led', 'panel']);
    const dans = un(['', ...m.items.filter((it) => it.kind === 'panel').map((it) => it.id)]);
    m.items.splice(entier(m.items.length + 1), 0, { id: `neuf${k}`, kind, x: entier(200), y: entier(200), ...(kind === 'panel' ? { w: 100, h: 90 } : {}), ...(dans ? { in: dans } : {}) });
  }
  for (const it of m.items) {
    if (hasard() < 0.2) it.x += 10;
    if (hasard() < 0.1) it.dimmed = true;
    if (hasard() < 0.05) { delete it.in; delete it.page; }
    if (it.rules && hasard() < 0.2) it.rules = it.rules.slice(1).length ? it.rules.slice(1) : desRegles(it, m.values);
  }
  const montrees = new Set(m.items.flatMap((it) => [it.var, ...(it.more || []), ...(it.rules || []).map((rule) => rule.var)]));
  m.values = m.values.filter((v) => montrees.has(v.id));
  return m;
}

// Des variables pour ses valeurs, à sept valeurs sur dix.
function desLiens(modele) {
  const liens = {};
  for (const v of modele.values) {
    const convient = VARIABLES.filter((x) => x.role === v.role && suits(modele, v, x, fields));
    if (hasard() < 0.7 && convient.length) liens[v.id] = un(convient).id;
  }
  return liens;
}

// Ce qu'on fait ici de quelques pièces d'un bloc : les déplacer, les régler, en changer le conteneur, en ôter, y ajouter un
// panneau et son texte. Rend { items, change (pièce -> ce qu'on y a écrit), otees }.
function mainsDessus(posee, key) {
  let items = copie(posee);
  const change = new Map();
  const dit = (it, quoi) => change.set(it.piece, { ...change.get(it.piece), ...quoi });
  const pieces = items.filter((it) => it.piece && !it.from);
  for (const it of pieces) {
    if (hasard() < 0.3) { it.x += 7; dit(it, { x: it.x }); }
    if (hasard() < 0.2) { it.tab = 3; dit(it, { tab: 3 }); }
    if (hasard() < 0.2) { it.ink = '#123456'; dit(it, { ink: '#123456' }); }
    if (hasard() < 0.1) { it.rules = [...(it.rules || []), { key: 'ink', var: un(VARIABLES).id, map: [[true, 'red']] }]; dit(it, { rules: it.rules.length }); }
    const ailleurs = pieces.filter((x) => x.kind === 'panel' && x.id !== it.in && !chaine(items, x.id).includes(it.id));
    if (it.kind !== 'panel' && ailleurs.length && hasard() < 0.1) { it.in = un(ailleurs).id; delete it.page; dit(it, { in: it.in, x: it.x }); }
  }
  const partis = pieces.filter(() => hasard() < 0.1).map((it) => it.id);
  const parti = (id) => chaine(items, id).some((k) => partis.includes(k));
  const otees = new Set(items.filter((it) => it.piece && parti(it.id)).map((it) => it.piece));
  items = items.filter((it) => !parti(it.id));
  const ici = items.filter((it) => it.kind === 'panel' && (it.id === key || it.piece)).map((it) => it.id);
  if (ici.length && hasard() < 0.4) items.push({ id: 'ajout1', kind: 'panel', x: 5, y: 6, w: 50, h: 40, in: un(ici) }, { id: 'ajout2', kind: 'label', x: 1, y: 1, in: 'ajout1' });
  return { items, change, otees };
}

// --- Ce qu'on regarde ---

// Un élément, puis les conteneurs où il est.
function chaine(items, id) {
  const dans = holdersOf(items);
  const suite = [];
  for (let k = id; k; k = dans.get(k)) suite.push(k);
  return suite;
}
// Où est chaque élément, compté du coin de la fenêtre : nom -> [x, y].
function places(items) {
  const parNom = new Map(items.map((it) => [it.id, it]));
  const dans = holdersOf(items);
  const ou = (id) => {
    const it = parNom.get(id);
    if (!dans.get(id)) return [it.x, it.y];
    const [x, y] = ou(dans.get(id));
    const zone = innerBox(parNom.get(dans.get(id)));
    return [x + zone.x + it.x, y + zone.y + it.y];
  };
  return new Map(items.map((it) => [it.id, ou(it.id)]));
}
// Une vue que l'outil accepterait, dont le bloc tient toutes ses pièces.
function saine(items, key, quand) {
  const noms = items.map((it) => it.id);
  assert.equal(new Set(noms).size, noms.length, `${quand} : un nom en double`);
  assert.deepEqual(noms.filter((n) => !isItemName(n)), [], `${quand} : un nom refusé`);
  assert.ok(isBlock(items.find((it) => it.id === key)), `${quand} : plus de bloc`);
  const dans = holdersOf(items);
  for (const it of items) {
    if (it.in) assert.equal(dans.get(it.id), it.in, `${quand} : ${it.id} n'est pas dans ${it.in}`);
    if (it.piece && it.id !== key) assert.equal(blockOf(items, it.id), key, `${quand} : ${it.id}, hors de son bloc`);
    assert.ok(!Object.values(it).includes(undefined), `${quand} : ${it.id}, une clé vide`);
    assert.ok(it.from || !('links' in it), `${quand} : ${it.id}, des liens sans modèle`);
    // Une règle suit la variable que son bloc lie à la valeur dont elle parle ; une autre, celle qu'on lui a donnée ici.
    const bloc = items.find((x) => x.id === (it.id === key ? key : blockOf(items, it.id)));
    assert.ok(!('rules' in it) || it.rules.length, `${quand} : ${it.id}, des règles vides`);
    for (const rule of it.rules || []) {
      assert.ok('value' in rule ? bloc.from.values.some((v) => v.id === rule.value) && rule.var === bloc.links[rule.value] : !!rule.var, `${quand} : ${it.id}, une règle de rien`);
    }
  }
}
const reprend = (items, key, modele) => refreshBlock(items, key, modele, { variables: VARIABLES, fields });

// --- Un cas ---

function unCas() {
  const modele = unModele();
  const liens = desLiens(modele);
  const pose = (m, l, taken) => {
    const bloc = newBlock(m, { taken });
    Object.assign(bloc[0], { x: 40, y: 50 });
    const items = [{ id: 'avant', kind: 'label', x: 1, y: 2 }, ...bloc, { id: 'apres', kind: 'label', x: 3, y: 4 }];
    linkBlock(items, bloc[0].id, l, VARIABLES);
    return items;
  };
  const posee = pose(modele, liens, ['avant', 'apres']);
  const key = posee[1].id;
  const seule = !!posee[1].piece;                                    // tout l'élément tient dans une pièce
  saine(posee, key, 'posé');

  // Reprendre un modèle qui n'a pas changé ne change rien, étiré ou non ; revenu à sa taille, il est comme au premier jour.
  let items = copie(posee);
  reprend(items, key, modele);
  assert.deepEqual(items, posee, 'repris du même modèle');
  for (let k = 1 + entier(4); k > 0; k--) resizeBlock(items, key, { w: 20 + entier(900), h: 20 + entier(900) });
  const etiree = copie(items);
  reprend(items, key, modele);
  assert.deepEqual(items, etiree, 'étiré, repris du même modèle');
  resizeBlock(items, key, { w: modele.w, h: modele.h });
  if (!seule) assert.deepEqual(items, posee, 'étiré, puis revenu à sa taille');

  // Repris d'un modèle retouché, sans que rien ait changé ici : comme s'il venait d'être posé. Et deux fois n'y font pas plus qu'une.
  const autre = retouche(modele);
  items = copie(posee);
  const repris = reprend(items, key, autre);
  saine(items, repris, 'repris');
  assert.ok(!isStale(items.find((it) => it.id === repris), autre), 'repris, et encore à reprendre');
  const une = copie(items);
  assert.equal(reprend(items, repris, autre), repris);
  assert.deepEqual(items, une, 'repris deux fois');
  const neuf = newBlock({ ...autre, name: modele.name }, { taken: ['avant', 'apres'] });
  if (!seule && !neuf[0].piece) {
    const encore = Object.entries(liens).filter(([id, v]) => {
      const valeur = autre.values.find((x) => x.id === id);
      return valeur && suits(autre, valeur, VARIABLES.find((x) => x.id === v), fields);
    });
    const attendue = pose({ ...autre, name: modele.name }, Object.fromEntries(encore), ['avant', 'apres']);
    attendue[1].from = modelOf(autre);
    const noms = new Map(attendue.map((it, k) => [it.id, items[k]?.id]));
    assert.deepEqual(items, attendue.map((it) => ({ ...it, id: noms.get(it.id), ...(it.in ? { in: noms.get(it.in) } : {}) })), 'repris, et non comme neuf');
  }

  // Repris après qu'on y a mis les mains : ce qu'on a écrit ici reste, ce qu'on a ôté ne revient pas, ce qu'on a ajouté ne bouge pas.
  const ici = mainsDessus(posee, key);
  items = ici.items;
  const avant = places(items);
  const tenait = holdersOf(items).get('ajout1');
  const rendu = reprend(items, key, autre);
  saine(items, rendu, 'repris après des retouches');
  const pieces = new Map(items.filter((it) => it.piece).map((it) => [it.piece, it]));
  assert.deepEqual([...ici.otees].filter((p) => pieces.has(p)), [], 'une pièce ôtée est revenue');
  const [dansA, dansB] = [holdersOf(modele.items), holdersOf(autre.items)];
  for (const [piece, ecrit] of ici.change) {
    const it = pieces.get(piece);
    if (!it) {
      assert.ok(ici.otees.has(piece) || !autre.items.some((p) => p.id === piece), `${piece} s'est perdue`);
      continue;
    }
    for (const cle of ['tab', 'ink']) if (cle in ecrit) assert.equal(it[cle], ecrit[cle], `${piece}.${cle}`);
    if ('rules' in ecrit) assert.ok(it.rules.some((rule) => rule.key === 'ink' && !rule.value), `${piece}, sa règle d'ici s'est perdue`);
    const la = items.some((x) => x.id === ecrit.in);
    if (la) assert.deepEqual([it.in, it.x], [ecrit.in, ecrit.x], `${piece} a changé de conteneur`);
    else if ('x' in ecrit && !ecrit.in && dansA.get(piece) === dansB.get(piece) && ![rendu, key].includes(it.id)) assert.equal(it.x, ecrit.x, `${piece}.x`);
  }
  if (avant.has('ajout1')) {
    assert.ok(['ajout1', 'ajout2'].every((n) => items.some((it) => it.id === n)), 'un ajout s\'est perdu');
    if (!items.some((it) => it.id === tenait)) assert.deepEqual(places(items).get('ajout1'), avant.get('ajout1'), 'un ajout a bougé');
  }

  // Gardé, puis reposé : les mêmes pièces, aux mêmes places les unes des autres, et les mêmes variables.
  const la = places(items);
  const boites = new Map(items.map((it) => [it.id, { x: la.get(it.id)[0], y: la.get(it.id)[1], w: it.w || 20, h: it.h || 20 }]));
  const pris = captured(items, [rendu], { boxes: boites, variables: VARIABLES, fields });
  const cadre = !items.find((it) => it.id === rendu).piece;
  const dedans = items.filter((it) => chaine(items, it.id).includes(rendu) && !(cadre && it.id === rendu));
  if (!pris) {
    assert.deepEqual(dedans, [], 'rien n\'en a été gardé');           // on en a ôté toutes les pièces : l'éditeur défait un tel bloc
    return;
  }
  const refait = newBlock({ ...pris.element, name: 'Refait' });
  if (!refait[0].piece) Object.assign(refait[0], { x: 0, y: 0 });
  const rang = new Map(pris.element.items.map((p, k) => [p.id, k]));
  const refaites = refait.filter((it) => it.piece).sort((a, b) => rang.get(a.piece) - rang.get(b.piece));
  const dessus = dedans.map((it, k) => [it, refaites[k]]).filter(([it]) => (cadre ? holdersOf(items).get(it.id) === rendu : it.id === rendu));
  const ou = places(refait);
  const coin = [0, 1].map((k) => la.get(dessus[0][0].id)[k] - ou.get(dessus[0][1].id)[k]);
  assert.deepEqual(refaites.map((it) => [it.kind, ou.get(it.id)[0] + coin[0], ou.get(it.id)[1] + coin[1]]), dedans.map((it) => [it.kind, ...la.get(it.id)]), 'gardé, puis reposé');
  // Leur place se compte du coin de ce qu'on en voit, les pièces tournées comprises.
  const vues = dessus.map(([it, neuve]) => boundsOf({ x: ou.get(neuve.id)[0], y: ou.get(neuve.id)[1], w: it.w || 20, h: it.h || 20 }, it.angle || 0));
  assert.deepEqual(['x', 'y'].map((k) => Math.floor(Math.min(...vues.map((r) => r[k])) + 1e-6)), [0, 0], 'le coin de l\'élément gardé');
  const relies = {};
  pris.element.items.forEach((p, k) => {
    if (!p.var || !dedans[k].var) return;
    assert.ok(!(p.var in relies) || relies[p.var] === dedans[k].var, `${p.var} : deux variables pour une valeur`);
    relies[p.var] = dedans[k].var;
  });
  pris.element.items.forEach((p, k) => (p.rules || []).forEach((rule, n) => {
    const suivie = dedans[k].rules[n].var;
    if (!suivie) return;
    assert.ok(!(rule.var in relies) || relies[rule.var] === suivie, `${rule.var} : deux variables pour une valeur`);
    relies[rule.var] = suivie;
  }));
  linkBlock(refait, refait[0].id, relies, VARIABLES);
  dedans.forEach((it, k) => assert.ok(!it.var || refaites[k].var === it.var, `${it.id} n'est plus lié de même`));
  const regles = (it) => (it.rules || []).map((rule) => [rule.key, rule.var || '', rule.map]);
  dedans.forEach((it, k) => assert.deepEqual(regles(refaites[k]), regles(it), `${it.id} ne suit plus les mêmes`));

  // Défait : rien ne bouge, et rien ne dit plus d'où cela vient.
  loosenBlock(items, rendu);
  for (const [nom, place] of places(items)) assert.deepEqual(place, la.get(nom), `défait, ${nom} a bougé`);
  assert.ok(!items.some((it) => it.piece || it.from || it.links), 'défait, et encore un bloc');
}

const combien = Number(process.argv[3] || 300);
for (let cas = 0; cas < combien; cas++) {
  const depart = graine;
  try {
    unCas();
  } catch (e) {
    e.message = `graine ${depart} (cas ${cas}) : ${e.message}`;
    throw e;
  }
}
console.log(`éléments personnels : ${combien} tirés au hasard`);
