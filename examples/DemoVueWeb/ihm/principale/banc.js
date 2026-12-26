// banc.js — ce que fait la page du banc de mesure : elle règle les entrées du VI principal, lit ses sorties et trace une
// de ses variables locales, par « filaire » (filaire.js, que le programme fournit).

const $ = (id) => document.getElementById(id);
const nombre = (v, chiffres, auPlus = chiffres) => Number(v).toLocaleString('fr-FR', { minimumFractionDigits: chiffres, maximumFractionDigits: auPlus });
// Une promesse rompue (une valeur refusée, un programme qui ne répond plus) se dit en bas de la fenêtre.
const signaler = (err) => {
  $('etat').textContent = err.message;
};

// ---------------------------------------------------------------------------------------------------------------------
// Les commandes : les entrées du VI principal, que la page règle
// ---------------------------------------------------------------------------------------------------------------------

// La consigne, une glissière. « ecrire » la donne au programme ; « ecouter » rend ce qu'il en dit, et d'abord sa valeur
// de départ.
$('consigne').addEventListener('input', (e) => filaire.ecrire('consigne', e.target.value).catch(signaler));
filaire.ecouter('consigne', (v) => {
  $('consigne').value = v;
  $('consigne-lue').textContent = nombre(v, 2) + ' V';
  tracer();
});

// La tolérance, un champ de texte : « 0,25 » convient. Ce qui n'est pas un nombre est refusé, et la raison s'affiche.
$('tolerance').addEventListener('change', (e) => {
  filaire.ecrire('tolérance', e.target.value).then(
    () => {
      $('tolerance-refus').textContent = '';
    },
    (err) => {
      $('tolerance-refus').textContent = err.message;
    });
});
filaire.ecouter('tolérance', (v) => {
  $('tolerance').value = nombre(v, 2, 3);
});

// Deux boutons : « appuyer » met la commande à vrai, le temps que le diagramme la lise.
$('relever').addEventListener('click', () => filaire.appuyer('relever').catch(signaler));
$('arreter').addEventListener('click', () => filaire.appuyer('arrêter').catch(signaler));

// ---------------------------------------------------------------------------------------------------------------------
// Les indicateurs : les sorties du VI principal, que la page lit
// ---------------------------------------------------------------------------------------------------------------------

filaire.ecouter('opérateur', (v) => {
  $('operateur').textContent = v || '—';
});
filaire.ecouter('tension', (v) => {
  $('tension').textContent = nombre(v, 3);
});
filaire.ecouter('dans la tolérance', (v) => {
  $('voyant').classList.toggle('allume', v);
  $('voyant-texte').textContent = v ? 'dans la tolérance' : 'hors tolérance';
});
filaire.ecouter('relevés', (liste) => {
  $('releves').replaceChildren(...liste.map((v) => Object.assign(document.createElement('li'), { textContent: nombre(v, 3) })));
  $('releves').lastElementChild?.scrollIntoView({ block: 'nearest' });
});
// Deux variables locales du VI : le modèle de la vue (vue.ihm.json, « vars ») les lie, en indicateurs.
filaire.ecouter('écart', (v) => {
  $('ecart').textContent = (v < 0 ? '−' : '+') + nombre(Math.abs(v), 3);
});
filaire.ecouter('tours', (v) => {
  $('tours').textContent = v;
});

// Le diagramme a fini : il ne lit plus ses commandes.
filaire.fini.then(({ erreur }) => {
  for (const e of document.querySelectorAll('.commandes input, .commandes button')) e.disabled = true;
  if (!erreur) $('etat').textContent = 'Essai terminé.';
});

// ---------------------------------------------------------------------------------------------------------------------
// La courbe : chaque écriture de « évolution », une autre variable locale du VI
// ---------------------------------------------------------------------------------------------------------------------
// « ecouter » rend la dernière valeur ; « suivre » rend toutes les écritures, avec leur instant. Le programme garde pour
// la page les 300 dernières.

const POINTS = 300;
const mesures = [];    // { t : l'instant, en secondes depuis le départ du diagramme ; v : la tension }
let pointeur = null;   // l'abscisse que le pointeur désigne sur la courbe, en pixels
let prevu = false;

filaire.suivre('évolution', (v, t) => {
  mesures.push({ t, v });
  if (mesures.length > POINTS) mesures.shift();
  tracer();
}, { points: POINTS });

$('trace').addEventListener('pointermove', (e) => {
  pointeur = e.clientX - $('trace').getBoundingClientRect().left;
  tracer();
});
$('trace').addEventListener('pointerleave', () => {
  pointeur = null;
  tracer();
});
new ResizeObserver(tracer).observe($('trace'));

// Redessine à la prochaine image : dix écritures arrivées ensemble ne font qu'un dessin.
function tracer() {
  if (prevu) return;
  prevu = true;
  requestAnimationFrame(() => {
    prevu = false;
    dessiner();
  });
}

// Un pas rond pour des graduations : 1, 2 ou 5 fois une puissance de dix.
function pasRond(etendue, combien) {
  const brut = etendue / combien;
  const dix = 10 ** Math.floor(Math.log10(brut));
  return [1, 2, 5, 10].map((k) => k * dix).find((p) => p >= brut);
}

function dessiner() {
  const toile = $('courbe');
  const largeur = toile.clientWidth;
  const hauteur = toile.clientHeight;
  const finesse = window.devicePixelRatio || 1;
  toile.width = Math.round(largeur * finesse);   // donner sa taille à la toile l'efface
  toile.height = Math.round(hauteur * finesse);
  const consigne = filaire.lire('consigne');
  $('bulle').hidden = true;
  if (!mesures.length || !Number.isFinite(consigne) || largeur < 160 || hauteur < 80) return;
  const c = toile.getContext('2d');
  c.scale(finesse, finesse);
  c.font = '11px system-ui, "Segoe UI", sans-serif';
  c.textBaseline = 'middle';

  // Ce que la courbe montre : les mesures et la consigne, avec un peu d'air ; le temps des mesures gardées.
  const valeurs = mesures.map((m) => m.v).concat(consigne);
  const air = Math.max((Math.max(...valeurs) - Math.min(...valeurs)) * 0.15, 0.05);
  const bas = Math.min(...valeurs) - air;
  const haut = Math.max(...valeurs) + air;
  const debut = mesures[0].t;
  const fin = Math.max(mesures[mesures.length - 1].t, debut + 1);
  const cadre = { gauche: 40, droite: largeur - 66, haut: 8, bas: hauteur - 20 };
  const x = (t) => cadre.gauche + (t - debut) / (fin - debut) * (cadre.droite - cadre.gauche);
  const y = (v) => cadre.bas - (v - bas) / (haut - bas) * (cadre.bas - cadre.haut);
  const trait = (x1, y1, x2, y2) => {
    c.beginPath();
    c.moveTo(x1, y1);
    c.lineTo(x2, y2);
    c.stroke();
  };

  // La grille et ses graduations, discrètes.
  c.lineWidth = 1;
  c.strokeStyle = '#e6eaee';
  c.fillStyle = '#566373';
  const pasV = pasRond(haut - bas, 4);
  const chiffres = Math.max(0, -Math.floor(Math.log10(pasV)));
  c.textAlign = 'right';
  for (let v = Math.ceil(bas / pasV) * pasV; v <= haut; v += pasV) {
    trait(cadre.gauche, Math.round(y(v)) + 0.5, cadre.droite, Math.round(y(v)) + 0.5);
    c.fillText(nombre(v, chiffres), cadre.gauche - 6, y(v));
  }
  const pasT = pasRond(fin - debut, 5);
  c.textAlign = 'center';
  for (let t = Math.ceil(debut / pasT) * pasT; t <= fin; t += pasT) c.fillText(nombre(t, pasT < 1 ? 1 : 0) + ' s', x(t), cadre.bas + 12);
  c.strokeStyle = '#c6cdd6';
  trait(cadre.gauche, cadre.bas + 0.5, cadre.droite, cadre.bas + 0.5);

  // La consigne : une ligne de repère, en pointillé, sous la courbe ; son nom et sa valeur au bout.
  c.strokeStyle = '#566373';
  c.lineWidth = 1.5;
  c.setLineDash([6, 4]);
  trait(cadre.gauche, y(consigne), cadre.droite, y(consigne));
  c.setLineDash([]);
  c.textAlign = 'left';
  c.fillText('consigne', cadre.droite + 6, y(consigne) - 7);
  c.fillText(nombre(consigne, 2) + ' V', cadre.droite + 6, y(consigne) + 7);

  // La courbe.
  c.strokeStyle = '#257de0';
  c.lineWidth = 2;
  c.lineJoin = 'round';
  c.lineCap = 'round';
  c.beginPath();
  mesures.forEach((m, k) => (k ? c.lineTo(x(m.t), y(m.v)) : c.moveTo(x(m.t), y(m.v))));
  c.stroke();

  // La mesure que le pointeur désigne : la plus proche de son abscisse, avec sa valeur et son instant.
  if (pointeur === null) return;
  const m = mesures.reduce((proche, autre) => (Math.abs(x(autre.t) - pointeur) < Math.abs(x(proche.t) - pointeur) ? autre : proche));
  c.strokeStyle = '#8a94a0';
  c.lineWidth = 1;
  trait(Math.round(x(m.t)) + 0.5, cadre.haut, Math.round(x(m.t)) + 0.5, cadre.bas);
  c.beginPath();
  c.arc(x(m.t), y(m.v), 5, 0, 2 * Math.PI);
  c.fillStyle = '#257de0';
  c.fill();
  c.strokeStyle = '#ffffff';
  c.lineWidth = 2;
  c.stroke();
  $('bulle-valeur').textContent = nombre(m.v, 3) + ' V';
  $('bulle-instant').textContent = 'à ' + nombre(m.t, 1) + ' s';
  const bulle = $('bulle');
  bulle.hidden = false;
  bulle.classList.toggle('dessous', y(m.v) < 56);   // trop près du haut : la bulle passe sous le point
  bulle.style.left = Math.min(Math.max(x(m.t), 50), largeur - 50) + 'px';
  bulle.style.top = y(m.v) + 'px';
}
