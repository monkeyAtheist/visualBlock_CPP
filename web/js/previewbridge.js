// previewbridge.js — le pont de l'aperçu : ce que la page d'une vue demande à son programme va à l'éditeur, qui le simule.
//
// Le sous-onglet « Aperçu » de l'onglet « Vue web » montre la page d'une vue sans compiler son programme. L'outil sert
// alors à cette page ce que le programme lui servirait (src/server.cpp, « L'aperçu d'une vue web »), et place ce texte en
// tête de filaire.js. Ni la page ni filaire.js ne changent : ils demandent toujours /hello, /state, /set, /answer et
// /bye — et, pour les fichiers du disque, /files, /places et /browse, pour un cadre web, /frame — à l'adresse d'où vient la page. Ici, ces demandes
// ne partent pas sur le réseau : elles sont passées à l'éditeur, qui tient la page dans un cadre, et c'est son programme
// simulé (simulation.js) qui y répond. Tout le reste — /vue.json, les fichiers de la vue, les modules de l'outil — est
// servi comme par le programme.
//
// Le pont dit aussi à l'éditeur ce que la page a à redire, pour qu'on le lise sans ouvrir les outils du navigateur : une
// erreur que rien n'a attrapée, une promesse rompue, un fichier qui ne se charge pas, ce qu'elle écrit par console.warn
// et console.error. Il garde pour la page les touches que le navigateur prendrait pour toute la fenêtre de
// l'éditeur : F5 recharge la page de la vue, pas l'éditeur. Et il donne signe de vie chaque seconde : la page a son
// processus à elle, un script qui y tourne sans fin ne fige qu'elle, et c'est à ce silence que l'éditeur le voit.
//
// L'outil y écrit deux choses, à la place des deux mots en majuscules de ses premières lignes (CLE, EDITEUR) : ce qui
// nomme cet aperçu, et l'adresse de l'éditeur qui l'a demandé — le seul à qui le pont parle, et le seul qu'il écoute.
//
// Un script ordinaire, comme filaire.js, qu'il précède dans le même fichier.

(() => {
  'use strict';

  const CLE = '__APERCU_CLE__';
  const EDITEUR = '__APERCU_EDITEUR__';
  // Ce que la page demande à son programme, et que l'éditeur simule.
  const DEMANDES = new Set(['/hello', '/state', '/set', '/answer', '/bye', '/files', '/places', '/browse', '/frame']);
  if (window.parent === window) return;   // la page n'est pas dans un cadre de l'éditeur : il n'y a personne à qui parler

  const attentes = new Map();   // le rang d'une demande -> de quoi tenir sa promesse
  let rang = 0;
  const dire = (message) => window.parent.postMessage({ filaire: 'apercu', key: CLE, ...message }, EDITEUR);

  window.addEventListener('message', (e) => {
    if (e.source !== window.parent || e.origin !== EDITEUR || !e.data || e.data.filaire !== 'apercu' || e.data.key !== CLE) return;
    const tenir = attentes.get(e.data.id);
    if (!tenir) return;
    attentes.delete(e.data.id);
    tenir(e.data);
  });

  // L'adresse d'une demande au programme, si c'en est une : à l'adresse de la page, sous l'un de ces noms.
  const auProgramme = (adresse, noms = DEMANDES) => {
    try {
      const url = new URL(typeof adresse === 'string' ? adresse : adresse && adresse.url ? adresse.url : String(adresse), location.href);
      return url.origin === location.origin && noms.has(url.pathname) ? url : null;
    } catch {
      return null;
    }
  };

  // Une image du programme : le programme simulé n'en fait pas, et la page en montre une à leur place, une mire — huit bandes
  // de couleur, un dégradé de gris dessous —, à la taille que simulation.js donne à toute image, 320 × 240, k fois plus petite.
  const IMAGES = new Set(['/picture']);
  const BANDES = [[235, 235, 235], [235, 235, 16], [16, 235, 235], [16, 235, 16], [235, 16, 235], [235, 16, 16], [16, 16, 235], [16, 16, 16]];
  const mire = (k) => {
    const [l, h] = [Math.max(1, Math.floor(320 / k)), Math.max(1, Math.floor(240 / k))];
    const lu = new ArrayBuffer(8 + 4 * l * h);
    const tete = new DataView(lu);
    tete.setUint32(0, l, true);
    tete.setUint32(4, h, true);
    const points = new Uint8Array(lu, 8);
    for (let y = 0, n = 0; y < h; y++) {
      for (let x = 0; x < l; x++, n += 4) {
        const gris = Math.round((255 * x) / Math.max(1, l - 1));
        points.set(y < 0.75 * h ? BANDES[Math.floor((8 * x) / l)] : [gris, gris, gris], n);
        points[n + 3] = 255;
      }
    }
    return lu;
  };

  const reseau = window.fetch.bind(window);
  window.fetch = (adresse, options) => {
    const image = auProgramme(adresse, IMAGES);
    if (image) return Promise.resolve(new Response(mire(Math.max(1, Math.round(Number(image.searchParams.get('k'))) || 1)), { headers: { 'Content-Type': 'application/octet-stream' } }));
    const url = auProgramme(adresse);
    if (!url) return reseau(adresse, options);
    return new Promise((tenir) => {
      const id = ++rang;
      attentes.set(id, tenir);
      dire({ id, what: url.pathname.slice(1), query: url.search, body: options && typeof options.body === 'string' ? options.body : '' });
    }).then((reponse) => new Response(String(reponse.text ?? ''), {
      status: Number(reponse.status) || 200, headers: { 'Content-Type': 'application/json; charset=utf-8' },
    }));
  };

  // L'au revoir part par sendBeacon, quand la page s'en va.
  const balise = navigator.sendBeacon ? navigator.sendBeacon.bind(navigator) : null;
  Object.defineProperty(navigator, 'sendBeacon', {
    configurable: true,
    value: (adresse, donnees) => {
      const url = auProgramme(adresse);
      if (!url) return balise ? balise(adresse, donnees) : false;
      dire({ id: 0, what: url.pathname.slice(1), query: url.search, body: typeof donnees === 'string' ? donnees : '' });
      return true;
    },
  });

  // Un signe de vie, tout de suite puis chaque seconde ; et un mot quand la page s'en va d'elle-même — rechargée, ou
  // partie vers une autre adresse —, pour que ce silence-là ne soit pas pris pour un script qui ne rend pas la main.
  dire({ id: 0, what: 'alive' });
  setInterval(() => dire({ id: 0, what: 'alive' }), 1000);
  window.addEventListener('pagehide', () => dire({ id: 0, what: 'gone' }));

  // Le clavier, quand la page l'a. F5 et Ctrl+R rechargeraient l'éditeur tout entier : ils rechargent la page, comme dans
  // la fenêtre du programme. Ctrl+S ouvrirait « Enregistrer sous » : il ne fait rien, et l'éditeur dit pourquoi — la page
  // ne lui commande rien, pas même d'enregistrer. Une page qui prend ces touches pour elle (preventDefault) les garde.
  window.addEventListener('keydown', (e) => {
    if (e.defaultPrevented) return;
    const avec = (e.ctrlKey || e.metaKey) && !e.altKey;
    const touche = String(e.key).toLowerCase();
    if (touche === 'f5' || (avec && touche === 'r')) {
      e.preventDefault();
      location.reload();
    } else if (avec && touche === 's') {
      e.preventDefault();
      dire({ id: 0, what: 'key', text: 'Ctrl+S' });
    }
  });

  // Ce que la page a à redire.
  const texte = (x) => {
    if (typeof x === 'string') return x;
    if (x instanceof Error) return x.message || String(x);
    try {
      return typeof x === 'object' && x !== null ? JSON.stringify(x) : String(x);
    } catch {
      return String(x);
    }
  };
  const redire = (level, message) => dire({ id: 0, what: 'said', level, text: String(message).slice(0, 2000) });
  // Le nom d'un fichier de la page, sans l'adresse du serveur.
  const fichier = (adresse) => {
    try {
      const url = new URL(adresse, location.href);
      return url.origin === location.origin ? decodeURIComponent(url.pathname.slice(1)) || 'la page' : String(adresse);
    } catch {
      return String(adresse || '');
    }
  };
  window.addEventListener('error', (e) => {
    const cible = e.target;
    // Un fichier qui ne se charge pas : l'événement part de sa balise, et ne se lit qu'en le capturant.
    if (cible && cible !== window && (cible.src || cible.href)) {
      redire('error', `${fichier(cible.src || cible.href)} ne se charge pas`);
      return;
    }
    redire('error', (e.filename ? `${fichier(e.filename)}, ligne ${e.lineno} : ` : '') + (e.message || 'erreur'));
  }, true);
  window.addEventListener('unhandledrejection', (e) => redire('error', 'promesse rompue : ' + texte(e.reason)));
  for (const level of ['warn', 'error']) {
    const ecrire = console[level].bind(console);
    console[level] = (...ce) => {
      ecrire(...ce);
      redire(level, ce.map(texte).join(' '));
    };
  }
})();
