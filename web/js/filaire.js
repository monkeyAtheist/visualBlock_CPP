// filaire.js — ce par quoi la page d'une vue web lit, règle et écoute les variables du programme.
//
// Un programme dont le projet a choisi une vue web sert lui-même la page de cette vue, sur 127.0.0.1, et l'ouvre dans sa
// fenêtre. Il y ajoute ce fichier, que la page charge avant ses propres scripts :
//
//   <script src="filaire.js"></script>
//   <script>
//     filaire.listen('tension', (v) => { display.textContent = v.toFixed(2); });   // à chaque changement
//     slider.oninput = () => filaire.set('consigne', slider.value);                 // régler une commande
//     button.onclick = () => filaire.press('relever');                              // un bouton armé
//     filaire.ready.then(() => console.log(filaire.get('tension')));                // la dernière valeur connue
//   </script>
//
// Les variables sont celles que la vue lie (vue.json, écrit à la compilation) : les entrées du VI principal sont des
// commandes, que la page règle ; ses sorties, des indicateurs, qu'elle lit ; une variable locale a le rôle que le modèle
// de la vue lui donne, et une variable globale du projet de même — tous les VI du projet la lisent et l'écrivent, et une
// constante du projet n'est qu'un indicateur. On les nomme par leur nom, tel qu'il est écrit dans l'éditeur, ou par leur
// identifiant.
//
//   filaire.ready                    une promesse, tenue quand le programme a donné ses premières valeurs
//   filaire.variables                les variables liées : [{ name, id, control, type }] — control : vrai pour une commande,
//                                    faux pour un indicateur —, et « global: true » pour une variable globale du projet
//   filaire.get(name)                la dernière valeur connue ; undefined avant « ready »
//   filaire.listen(name, f)          appelle f(valeur, nom) à chaque changement, et d'abord avec la valeur connue ;
//                                    rend une fonction qui arrête l'écoute
//   filaire.set(name, value)         règle une commande ; une promesse, rompue si le programme refuse la valeur. Des
//                                    réglages faits coup sur coup, sans attendre, lui arrivent dans l'ordre
//   filaire.press(name)              un bouton armé : vrai, puis faux dès que le diagramme l'a lu
//   filaire.hold(name), release(name)   un bouton tenu : vrai tant qu'on le tient, faux une fois lu et relâché
//                                    (ni l'un ni l'autre sur une variable globale, que plusieurs VI lisent : le premier
//                                    désarmerait le bouton pour les autres ; « set » la règle à vrai, puis à faux)
//   filaire.follow(name, f, { points })  appelle f(valeur, instant, rang) pour chaque écriture d'un nombre, sans en
//                                    perdre : le programme garde les « points » dernières (1 024 d'office), de quoi
//                                    tracer une courbe. instant : les secondes écoulées depuis le départ du diagramme ;
//                                    rang : le numéro de l'écriture, compté depuis que le programme les garde (depuis la
//                                    première, pour qui suit dès le chargement de la page) ; un saut dit que le
//                                    diagramme a écrit plus vite que la page ne lit
//   filaire.image(name, k)           les pixels d'une image, que « get » ne donne pas ({ w, h }, sa taille) : une promesse
//                                    d'un ImageData, pour un <canvas>, k fois plus petit que l'image si k est donné ; de
//                                    null si elle est vide
//   filaire.finished                 une promesse, tenue quand le diagramme a fini : { code, error }
//   filaire.project                  le nom du projet
//   filaire.screens                  les écrans d'une vue dessinée qui en a plusieurs : [{ name, title }], dans l'ordre ;
//                                    vide pour une autre vue
//   filaire.screen                   le nom de l'écran que la fenêtre montre ; '' s'il n'y a pas d'écrans
//   filaire.showScreen(name)         montre cet écran, comme un clic sur son onglet ; « filaire-screen », sur le document,
//                                    dit chaque changement (event.detail.screen)
//   filaire.windows                  les autres fenêtres de la vue : [{ name, title, open }, …]
//   filaire.open(name)               ouvre cette fenêtre, comme un bouton qui y mène, ou la met devant ; filaire.close(name), comme
//                                    par sa croix : sans nom, celle de cette page. « filaire-window », sur le document, dit chaque
//                                    changement (event.detail : { window, open }). Une fenêtre qui ne dépend d'aucune a sa
//                                    propre page, qui charge aussi le script de la vue
//   filaire.window                   celle où est cette page : { name, title, width, height } ; name : '' dans celle du programme
//
// Ces noms étaient français jusqu'au 31 décembre 2026. Une page écrite avec eux marche comme avant : chacun est resté, à la fin
// de ce fichier, avec ce qu'il rendait ({ nom, titre }, { code, erreur }…), et chaque événement se dit aussi sous le sien.
//
// Les valeurs sont celles de JavaScript : un nombre (NaN et les infinis compris), un booléen, un texte, un tableau ; une
// énumération par le nom de sa valeur ; un cluster en objet, un champ par nom ; un complexe en { re, im } ; un entier de 64
// bits en nombre tant qu'il y tient exactement, en BigInt au-delà ; un dictionnaire en objet.
//
// La page n'a rien d'autre à faire : ce fichier dit au programme qu'elle est là et quand elle s'en va (c'est la fermeture
// de la fenêtre qui arrête le programme), met la fenêtre à sa taille, montre les popups du diagramme, ses boîtes de dialogue
// et ses notifications (les blocs du groupe « Popup »), et l'erreur que rien n'a attrapée.
//
// Un script ordinaire, sans module : « filaire » existe dès qu'il est lu. Ce qui dessine les popups est à part
// (filaire/js/dialogbox.js) : il le charge lui-même.

(() => {
  'use strict';

  // La page qui dessine une vue (vue.html, js/vue.js) le dit sur la balise qui charge ce fichier (« data-dessin ») : il
  // attend alors, pour se présenter au programme, qu'elle ait posé ses éléments et dit ce qu'elle trace.
  const dessin = !!document.currentScript && document.currentScript.hasAttribute('data-dessin');
  // La fenêtre que montre cette page, quand ce n'est pas celle du programme : une vue dessinée peut en avoir d'autres
  // (js/windows.js). Sa page ne se présente pas au programme, et ne lui demande pas son état : la page principale lui passe
  // chacun, et envoie ce qu'on y règle.
  const fenetre = dessin ? new URLSearchParams(location.search).get('w') || '' : '';

  // ----------------------------------------------------------------------------------------------------------------
  // Parler au programme
  // ----------------------------------------------------------------------------------------------------------------

  // Le jeton de l'exécution : le programme le donne dans l'adresse de la page. Il est gardé pour la durée de la fenêtre :
  // une autre page de la vue, ouverte par un lien, le retrouve.
  const garde = (() => {
    try {
      return window.sessionStorage;
    } catch {
      return null;
    }
  })();
  const jeton = new URLSearchParams(location.search).get('t') || garde?.getItem('filaire-jeton') || '';
  if (jeton) garde?.setItem('filaire-jeton', jeton);
  // Qui est cette page, pour le programme : il sait ainsi laquelle arrive, laquelle s'en va.
  const page = Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
  // Elle numérote ce qu'elle dit de sa présence (bonjour, demande d'état, au revoir) : parti avant un autre, un message peut
  // arriver après lui, et le rang dit au programme lequel est le dernier.
  let envoyes = 0;
  let partie = false;   // elle s'en va : elle l'a dit, et ne demande plus rien

  const avecJeton = (chemin) => chemin + (chemin.includes('?') ? '&' : '?') + 't=' + encodeURIComponent(jeton);

  async function demande(chemin, corps) {
    const reponse = await fetch(avecJeton(chemin), corps === undefined ? { cache: 'no-store' } : { method: 'POST', body: JSON.stringify(corps), cache: 'no-store' });
    return reponse.json();
  }

  const pause = (ms) => new Promise((suite) => setTimeout(suite, ms));

  // Les pixels de l'image que porte une variable, k fois plus petite : sa largeur, sa hauteur, puis quatre octets par pixel
  // (/picture, resources/panel_transport.h).
  async function pixels(id, k = 1) {
    const reponse = await fetch(avecJeton(`/picture?id=${encodeURIComponent(id)}&k=${Math.max(1, Math.round(Number(k)) || 1)}`), { cache: 'no-store' });
    if (!reponse.ok) throw new Error('filaire : le programme ne donne pas cette image');
    const lu = await reponse.arrayBuffer();
    const tete = new DataView(lu);
    const [l, h] = [tete.getUint32(0, true), tete.getUint32(4, true)];
    return l > 0 && h > 0 && lu.byteLength === 8 + 4 * l * h ? new ImageData(new Uint8ClampedArray(lu, 8), l, h) : null;
  }

  // L'icône de la fenêtre. Celle de la page, si elle en nomme une (<link rel="icon" href="…">) : placée en tête, la nôtre
  // cède à toute autre. À défaut le fichier favicon.ico de la vue, s'il y en a un (vue.json le dit). À défaut celle-ci.
  // Sans elle, le navigateur demanderait au programme un favicon.ico qu'il n'a pas.
  const icone = document.createElement('link');
  icone.rel = 'icon';
  icone.href = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='5' fill='%2318222E'/%3E%3Cpath d='M8 10h8v12h8' fill='none' stroke='%23E07A10' stroke-width='3'/%3E%3Crect x='4' y='7' width='6' height='6' fill='%23fff'/%3E%3Crect x='22' y='19' width='6' height='6' fill='%23fff'/%3E%3C/svg%3E";
  document.head?.prepend(icone);

  // ----------------------------------------------------------------------------------------------------------------
  // Les valeurs : celles du programme (ce qui voyage), celles de la page (ce que JavaScript manie)
  // ----------------------------------------------------------------------------------------------------------------
  //
  // La forme d'une variable est dans vue.json : 'b' un booléen, 'n' un nombre, 'g' un entier de 64 bits, 's' un texte,
  // 'c' un complexe, 'm' une matrice, 'i' une image, 'a' un son ; { t } un tableau, { d } un dictionnaire, { e } une
  // énumération ([nom, entier]…), { o } un cluster ([identifiant, nom, forme]…).

  const octets = (hex) => Uint8Array.from(hex.match(/../g) || [], (h) => parseInt(h, 16));

  function versPage(forme, v) {
    if (v === null || v === undefined) return v;
    if (forme === 'n') return typeof v === 'string' ? Number(v) : v;               // « NaN », « Infinity », « -Infinity »
    if (forme === 'g') return typeof v === 'string' ? BigInt(v) : v;               // au-delà de 2^53
    if (forme === 's') return typeof v === 'object' && typeof v.hex === 'string' ? octets(v.hex) : v;   // des octets qui ne sont pas un texte
    if (forme === 'c') return Array.isArray(v) ? { re: versPage('n', v[0]), im: versPage('n', v[1]) } : v;
    if (forme === 'm') return Array.isArray(v) ? v.map((ligne) => (Array.isArray(ligne) ? ligne.map((x) => versPage('n', x)) : ligne)) : v;
    if (!forme || typeof forme !== 'object') return v;
    if (forme.t) return Array.isArray(v) ? v.map((x) => versPage(forme.t, x)) : v;
    if (forme.d) return typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([cle, x]) => [cle, versPage(forme.d, x)])) : v;
    if (forme.e) {
      const valeur = forme.e.find((paire) => paire[1] === v);
      return valeur ? valeur[0] : v;
    }
    if (forme.o) {
      const objet = {};
      for (const [id, nom, f] of forme.o) {
        if (typeof v === 'object' && id in v) objet[nom] = versPage(f, v[id]);
      }
      return objet;
    }
    return v;
  }

  const nombre = (v, quoi) => {
    const n = typeof v === 'string' && v.trim() !== '' ? Number(v.trim().replace(',', '.')) : typeof v === 'bigint' ? Number(v) : v;
    if (typeof n !== 'number' || (Number.isNaN(n) && typeof v === 'string' && v.trim() !== 'NaN')) throw new TypeError(`${quoi} : un nombre est attendu`);
    return Number.isNaN(n) ? 'NaN' : n === Infinity ? 'Infinity' : n === -Infinity ? '-Infinity' : n;
  };

  function versProgramme(forme, v, quoi) {
    const refus = (attendu) => {
      throw new TypeError(`${quoi} : ${attendu}`);
    };
    if (forme === 'b') return typeof v === 'boolean' ? v : refus('un booléen est attendu, true ou false');
    if (forme === 'n') return nombre(v, quoi);
    if (forme === 'g') {
      if (typeof v === 'bigint') return String(v);
      if (typeof v === 'number' && Number.isInteger(v)) return v;
      if (typeof v === 'string' && /^\s*-?\d+\s*$/.test(v)) return v.trim();
      return refus('un entier est attendu');
    }
    if (forme === 's') {
      if (v instanceof Uint8Array) return { hex: Array.from(v, (o) => o.toString(16).padStart(2, '0')).join('') };
      return typeof v === 'string' ? v : typeof v === 'number' || typeof v === 'boolean' || typeof v === 'bigint' ? String(v) : refus('un texte est attendu');
    }
    if (forme === 'c') {
      if (Array.isArray(v) && v.length === 2) return [nombre(v[0], quoi), nombre(v[1], quoi)];
      if (v && typeof v === 'object' && 're' in v) return [nombre(v.re, quoi), nombre(v.im ?? 0, quoi)];
      return [nombre(v, quoi), 0];
    }
    if (forme === 'm') return Array.isArray(v) && v.every(Array.isArray) ? v.map((ligne) => ligne.map((x) => nombre(x, quoi))) : refus('une matrice est attendue, un tableau de lignes');
    if (forme === 'i' || forme === 'a') return refus(forme === 'i' ? 'une image ne se règle pas depuis la page' : 'un son ne se règle pas depuis la page');
    if (!forme || typeof forme !== 'object') return v;
    if (forme.t) return Array.isArray(v) ? v.map((x, k) => versProgramme(forme.t, x, `${quoi}[${k}]`)) : refus('un tableau est attendu');
    if (forme.d) {
      if (!v || typeof v !== 'object' || Array.isArray(v)) return refus('un dictionnaire est attendu, un objet');
      return Object.fromEntries((v instanceof Map ? [...v] : Object.entries(v)).map(([cle, x]) => [String(cle), versProgramme(forme.d, x, `${quoi}[${cle}]`)]));
    }
    if (forme.e) {
      const valeur = forme.e.find((paire) => paire[0] === v);
      if (valeur) return valeur[1];
      return typeof v === 'number' && Number.isInteger(v) ? v : refus(`une valeur de l'énumération est attendue (${forme.e.map((paire) => paire[0]).join(', ')})`);
    }
    if (forme.o) {
      if (!v || typeof v !== 'object' || Array.isArray(v)) return refus('un cluster est attendu, un objet');
      const objet = {};
      const connus = new Set(forme.o.map((champ) => champ[1]));
      for (const cle of Object.keys(v)) {
        if (!connus.has(cle)) refus(`le champ « ${cle} » n'existe pas (${[...connus].join(', ')})`);
      }
      for (const [id, nom, f] of forme.o) {
        if (nom in v) objet[id] = versProgramme(f, v[nom], `${quoi}.${nom}`);
      }
      return objet;
    }
    return v;
  }

  // ----------------------------------------------------------------------------------------------------------------
  // Les variables
  // ----------------------------------------------------------------------------------------------------------------

  let vue = null;                  // vue.json
  // { id, nom, role, type, forme, valeur, connue } ; fil : ce que vaut « valeur » telle qu'elle voyage, en JSON, et brut,
  // la même sans l'écrire ; recu : ce que le programme en a dit en dernier, en JSON.
  const variables = [];
  const ecoutes = new Map();       // nom donné par la page -> les fonctions qui écoutent
  const suivis = new Map();        // nom donné par la page -> { points, fonctions }
  // Pour la page qui dessine une vue : qui écoute une variable telle qu'elle voyage, qui reçoit ses écritures par lots.
  const fils = new Map();          // identifiant -> les fonctions qui écoutent
  const lots = new Map();          // identifiant -> { points, fonctions }
  const vus = new Map();           // identifiant -> le nombre d'écritures tracées déjà rendues
  // Ce que la page a réglé : tant que le programme n'a pas dit avoir pris un réglage, ce qu'il rend de cette commande est
  // plus ancien que lui, et la page garde le sien.
  const miens = new Map();         // identifiant -> la version du programme à partir de laquelle il connaît le réglage
  const tours = new Map();         // identifiant -> le rang du dernier réglage envoyé
  const tardifs = new Map();       // identifiant -> un état arrivé avant la réponse au réglage : { version, fil }
  // Les réglages, et les gestes qu'on annonce, partent l'un après l'autre. Chaque envoi a sa liaison, et son fil dans le
  // programme : de deux réglages partis ensemble, le second pouvait être traité le premier, et la commande gardait
  // l'avant-dernier.
  let envoi = Promise.resolve();   // tenue quand le dernier parti a sa réponse, quelle qu'elle soit
  // Dans la page d'une autre fenêtre, tout passe par la principale (js/windows.js) : { envoyer(message), tracer(longueurs) }.
  let relais = null;
  function envoyer(message) {
    if (relais) return relais.envoyer(message);
    const parti = envoi.then(() => demande('/set', message));
    envoi = parti.then(() => {}, () => {});
    return parti;
  }
  // Les réglages qui attendent que le programme ait déclaré leur commande : repris à chaque état, et quand il n'est plus là.
  const attentes = [];
  let absent = false;              // le programme ne répond plus
  // Les réglages que le diagramme écrit aux éléments d'une vue dessinée (le nœud « Propriétés », format 47 des VI) : ce
  // que le programme en dit, par identifiant (« v2.max », « #titre.text »), et la fonction de la page qui les applique
  // (js/vue.js). Une page écrite à la main n'en reçoit rien.
  const reglages = new Map();      // identifiant -> { texte, fil } : ce qu'il vaut, tel qu'il voyage
  let surReglage = null;
  // Les gestes que le programme attend des éléments d'une vue dessinée, un clic, une touche (js/gestures.js) : la fonction de
  // la page qui l'apprend, au premier état. enRoute : les réglages sans réponse encore ; un geste s'annonce après eux.
  let surAttendus = null;
  const enRoute = new Set();
  // Ce que le diagramme fait faire à un élément d'une vue dessinée, lui donner le clavier, effacer un graphe (le nœud « Méthode »,
  // format 52 des VI) : les fonctions de la page qui le font, avant les valeurs d'un état, puis après elles. Un clavier donné
  // pendant une boîte de dialogue attend sa réponse.
  let surOrdres = null;
  let enSuspens = [];
  // Les autres fenêtres de la vue (js/windows.js) : { boite(d), cette boîte de dialogue se montre-t-elle dans celle-ci ;
  // avis(liste), les notifications qui s'y montrent ; etat(etat), un état que cette page vient de s'appliquer, à leur passer ;
  // fermer(), elles se ferment avec elle }.
  let partage = null;
  // Les écrans de la vue, que la page qui la dessine montre un à la fois (js/vue.js) : leur liste, le nom de celui qui est
  // montré, et sa fonction qui en change. Une page qui ne dessine pas la vue n'en a pas.
  let ecrans = [];
  let ecran = '';
  let montrer = null;
  // Ses autres fenêtres, de même : { liste() -> [{ nom, titre, ouverte }], mener(nom, ouvrir) }.
  let fenetres = null;

  function reprendre() {
    for (const suite of attentes.splice(0)) suite();
  }

  // La variable de ce nom ; à défaut, de cet identifiant.
  const trouver = (cle) => variables.find((v) => v.nom === cle) || variables.find((v) => v.id === cle) || null;

  function exiger(cle) {
    const v = trouver(cle);
    if (!v) throw new Error(`filaire : la vue ne lie pas de variable « ${cle} » (${variables.map((x) => x.nom).join(', ') || 'aucune'})`);
    return v;
  }

  function prevenir(v) {
    for (const f of [...(fils.get(v.id) || [])]) {
      try {
        f(v.brut);
      } catch (err) {
        console.error(err);
      }
    }
    for (const [cle, fonctions] of ecoutes) {
      if (trouver(cle) !== v) continue;
      for (const f of [...fonctions]) {
        try {
          f(v.valeur, v.nom);
        } catch (err) {
          console.error(err);
        }
      }
    }
  }

  // Ce que le programme dit d'une variable.
  function recevoir(v, fil) {
    const texte = JSON.stringify(fil);
    v.recu = texte;
    if (texte === v.fil && v.connue) return;   // la même valeur : rien n'a changé pour qui écoute
    v.fil = texte;
    v.brut = fil;
    v.connue = true;
    v.valeur = versPage(v.forme, fil);
    prevenir(v);
  }

  // Ce que le programme dit d'un réglage d'élément : la page qui dessine la vue l'apprend, une fois par changement. Une fenêtre
  // ouverte ou fermée se règle aussi de la page (« shown ») : ce que le programme en dit y vaut chaque fois.
  function reglage(id, fil, version) {
    const texte = JSON.stringify(fil);
    if (reglages.get(id)?.texte === texte && !id.endsWith('.shown')) return;
    reglages.set(id, { texte, fil });
    if (!surReglage) return;
    try {
      surReglage(id, fil, version);
    } catch (err) {
      console.error(err);
    }
  }

  function appliquer(etat) {
    if (etat.hears && surAttendus) surAttendus(etat.hears);
    for (const [id, fil] of Object.entries(etat.values)) {
      const v = variables.find((x) => x.id === id);
      if (!v) {
        if (dessin) reglage(id, fil, etat.version);   // ce qui n'est pas une variable de la vue : le réglage d'un de ses éléments
        continue;
      }
      if (v.role === 'commande' && miens.has(id) && !(etat.version >= miens.get(id))) {
        tardifs.set(id, { version: etat.version, fil });   // peut-être plus récent que le réglage, dont la réponse n'est pas encore là
        continue;
      }
      recevoir(v, fil);
    }
    if (etat.calls && surOrdres) surOrdres.avant(etat.calls);
    // Les écritures tracées : p = [instant, valeur, instant, valeur…], « at » le rang de la première. Ce qu'on a déjà est passé.
    for (const [id, part] of Object.entries(etat.trails && typeof etat.trails === 'object' ? etat.trails : {})) {
      const v = variables.find((x) => x.id === id);
      if (!v || !part || !Array.isArray(part.p)) continue;
      const paires = Math.floor(part.p.length / 2);
      const debut = Number(part.at) || 0;
      for (const f of [...(lots.get(id)?.fonctions || [])]) {
        try {
          f(debut, part.p);
        } catch (err) {
          console.error(err);
        }
      }
      const deja = vus.get(id) || 0;
      for (let k = Math.max(0, deja - debut); k < paires; k++) {
        const valeur = part.p[2 * k + 1] === null ? NaN : Number(part.p[2 * k + 1]);
        for (const [cle, suivi] of suivis) {
          if (trouver(cle) !== v) continue;
          for (const f of [...suivi.fonctions]) {
            try {
              f(valeur, Number(part.p[2 * k]), debut + k);
            } catch (err) {
              console.error(err);
            }
          }
        }
      }
      vus.set(id, Math.max(deja, debut + paires));
    }
  }

  // ----------------------------------------------------------------------------------------------------------------
  // Ce que la page voit du programme : ses boîtes de dialogue, son erreur, sa fin
  // ----------------------------------------------------------------------------------------------------------------

  // Ce qui dessine une boîte de dialogue, une popup, une notification : le même module que sur une face-avant (js/dialogbox.js).
  let boites = null;

  // L'habillage de ce que ce fichier montre lui-même. Il repart de l'habillage du navigateur (« all: revert ») : les règles
  // que la page donne à ses propres boutons, à ses titres, à ses champs ne déforment pas une boîte de dialogue. Il est placé
  // en tête de la page : pour l'habiller autrement, sa feuille de style nomme « dialog.filaire-boite » (une boîte, une popup),
  // « .filaire-avis » (les notifications) et « #filaire-etat ». Les couleurs sont des variables, que les deux premiers portent.
  let habille = false;
  function habiller() {
    if (habille) return;
    habille = true;
    const style = document.createElement('style');
    style.textContent = [
      // Le dessin d'un logo est dit par ses attributs, que « all: revert » effacerait.
      'dialog.filaire-boite, dialog.filaire-boite :not(svg, svg *), .filaire-avis, .filaire-avis :not(svg, svg *) { all: revert; box-sizing: border-box; }',
      'dialog.filaire-boite, .filaire-avis { --ink: #18222e; --ink-2: #33404f; --on-ink: #fff; --on-color: #fff; --slate: #566373; --edge: #8a94a3; --surface: #fff; --pop: #fff; --hover: #e2e7ec;',
      '  --shade: 24, 34, 46; --info: #2160c4; --ok: #1b7f38; --warn: #b4690e; --err: #cf2b2b; --ask: #6a4cc2; }',
      ':root[data-theme="dark"] dialog.filaire-boite, :root[data-theme="dark"] .filaire-avis { --ink: #e6eaef; --ink-2: #cbd2d9; --on-ink: #101419; --on-color: #101419; --slate: #a2acb7; --edge: #6b7681;',
      '  --surface: #2c343d; --pop: #1f262d; --hover: #38424d; --shade: 0, 0, 0; --info: #6ea5fd; --ok: #4fce74; --warn: #eea244; --err: #fe6b68; --ask: #b89eff; }',
      'dialog.filaire-boite { width: min(430px, calc(100vw - 32px)); padding: 16px 18px; border: 1px solid var(--edge); border-radius: 6px;',
      '  background: var(--pop); color: var(--ink); font: 14px/1.45 system-ui, "Segoe UI", sans-serif; box-shadow: 0 8px 30px rgba(0, 0, 0, 0.25); }',
      'dialog.filaire-boite::backdrop { background: rgba(24, 34, 46, 0.35); }',
      'dialog.filaire-boite form { margin: 0; }',
      'dialog.filaire-boite h3 { margin: 0 0 8px; font-size: 15px; font-weight: 600; }',
      'dialog.filaire-boite p { margin: 0 0 12px; max-height: 50vh; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; }',
      'dialog.filaire-boite input { width: 100%; margin: 0 0 6px; padding: 5px 7px; border: 1px solid var(--edge); border-radius: 3px; background: var(--surface); color: inherit; font: inherit; }',
      'dialog.filaire-boite .filaire-refus { min-height: 1.45em; margin: 0 0 6px; color: var(--err); font-size: 12.5px; }',
      'dialog.filaire-boite .filaire-boutons { display: flex; justify-content: flex-end; gap: 8px; }',
      'dialog.filaire-boite button { min-width: 76px; padding: 5px 12px; border: 1px solid var(--edge); border-radius: 3px; background: var(--surface); color: inherit; font: inherit; cursor: pointer; }',
      'dialog.filaire-boite button:hover { background: var(--hover); }',
      'dialog.filaire-boite button[type=submit] { border-color: var(--nature); background: var(--nature); color: var(--on-nature); }',
      'dialog.filaire-boite button[type=submit]:not(:disabled):hover { background: var(--ink-2); }',
      'dialog.filaire-boite button[type=submit]:disabled { opacity: 0.45; cursor: not-allowed; }',
      '.filaire-avis { position: fixed; inset: 0; z-index: 2147483646; overflow: hidden; font: 14px/1.45 system-ui, "Segoe UI", sans-serif; }',
      '#filaire-etat { all: revert; box-sizing: border-box; position: fixed; right: 8px; bottom: 8px; z-index: 2147483647; max-width: calc(100vw - 16px); padding: 3px 10px; border: 0;',
      '  border-radius: 3px; background: #18222e; color: #fff; font: 12px/1.45 system-ui, "Segoe UI", sans-serif; text-align: left; white-space: pre-wrap; cursor: pointer; }',
      '#filaire-etat.erreur { background: #b3261e; }',
      // Dans une fenêtre sombre (data-theme="dark" sur <html> : le thème que la vue lui donne).
      ':root[data-theme="dark"] dialog.filaire-boite { box-shadow: 0 8px 30px rgba(0, 0, 0, 0.6); }',
      ':root[data-theme="dark"] dialog.filaire-boite::backdrop { background: rgba(0, 0, 0, 0.55); }',
      ':root[data-theme="dark"] #filaire-etat { background: #e6eaef; color: #101419; }',
      ':root[data-theme="dark"] #filaire-etat.erreur { background: #b3261e; color: #fff; }',
      boites ? boites.boxStyle('dialog.filaire-boite', '.filaire-avis') : '',
    ].join('\n');
    document.head.prepend(style);
  }

  // Une ligne en bas de la fenêtre ; un clic l'efface.
  function dire(texte, erreur = false) {
    habiller();
    let ligne = document.getElementById('filaire-etat');
    if (!ligne) {
      ligne = document.createElement('button');
      ligne.type = 'button';
      ligne.id = 'filaire-etat';
      ligne.addEventListener('click', () => ligne.remove());
      document.body.append(ligne);
    }
    ligne.textContent = texte;
    ligne.classList.toggle('erreur', erreur);
  }

  let montree = 0;      // la boîte montrée, ou la dernière à laquelle on a répondu
  let ouverte = null;   // celle qui est ouverte

  function fermerBoite() {
    if (!ouverte) return;
    ouverte.stop();
    ouverte.boite.close();
    ouverte.boite.remove();
    ouverte = null;
  }

  // La boîte que le programme attend qu'on referme : d, ce que son état en dit (boxForm, js/dialogbox.js).
  function ouvrirBoite(d) {
    habiller();
    const fiche = boites.boxForm(d, (reponse) => {
      fermerBoite();
      demande('/answer', { id: d.id, ...reponse }).catch(() => { /* le programme n'est plus là */ });
    }, { picture: pixels });
    const boite = document.createElement('dialog');
    boite.classList.add('filaire-boite', ...fiche.classes);
    if (fiche.width) boite.style.setProperty('--prog-w', fiche.width + 'px');
    // Échap referme la boîte qui le permet, sans réponse ; les autres attendent la leur.
    boite.addEventListener('cancel', (e) => {
      e.preventDefault();
      fiche.cancel?.();
    });
    // Un navigateur ferme quand même une boîte à la seconde pression d'Échap : elle revient, tant que le programme l'attend.
    boite.addEventListener('close', () => {
      if (ouverte?.boite === boite) boite.showModal();
    });
    boite.append(fiche.form);
    document.body.append(boite);
    boite.showModal();
    fiche.focus();
    return { boite, stop: fiche.stop };
  }

  // Les notifications du programme, dans les coins de la fenêtre.
  let avis = null;
  function montrerAvis(liste) {
    if (!boites || !Array.isArray(liste) || !liste.length) return;
    habiller();
    avis ??= boites.newNotices(document.body, (id) => {
      demande('/answer', { notice: id }).catch(() => { /* le programme n'est plus là */ });
    }, { cls: 'filaire-avis' });
    avis.show(liste);
  }

  function montrerBoite(d) {
    if (!d) {
      if (montree) fermerBoite();
      montree = 0;
      return;
    }
    if (d.id === montree) return;   // déjà montrée, ou déjà répondue : le programme n'a pas encore lu la réponse
    montree = d.id;
    fermerBoite();
    if (boites) ouverte = ouvrirBoite(d);
  }

  // Ferme la fenêtre. Un onglet ordinaire ne se laisse pas fermer par sa page : elle dit alors qu'on peut le faire.
  let fermeture = false;
  function fermer(pourquoi) {
    if (fermeture) return;
    fermeture = true;
    if (partage) partage.fermer();
    window.close();
    setTimeout(() => dire(`${pourquoi} Vous pouvez fermer cette fenêtre.`.trim()), 400);
  }

  // ----------------------------------------------------------------------------------------------------------------
  // La vie de la page
  // ----------------------------------------------------------------------------------------------------------------

  let tenirPret = null;
  let romprePret = null;
  let tenirFini = null;
  let tenirLue = null;
  let tenirDessin = null;
  const lue = new Promise((tenir) => {      // vue.json est lu
    tenirLue = tenir;
  });
  const dessinee = new Promise((tenir) => {   // la page qui dessine la vue a posé ses éléments
    tenirDessin = tenir;
  });
  let enLigne = false;    // le programme a donné ses premières valeurs
  let salue = false;      // la page s'est présentée
  let termine = false;    // le diagramme a fini
  const pret = new Promise((tenir, rompre) => {
    tenirPret = tenir;
    romprePret = rompre;
  });
  pret.catch(() => { /* dit à la page, en bas de sa fenêtre, et à qui attend la promesse */ });
  const fini = new Promise((tenir) => {
    tenirFini = tenir;
  });

  // Les indicateurs dont le programme garde chaque écriture, et combien : { identifiant : longueur }.
  function traces() {
    const t = {};
    for (const [cle, suivi] of suivis) {
      const v = trouver(cle);
      if (v && suivi.fonctions.size) t[v.id] = Math.max(t[v.id] || 0, suivi.points);
    }
    for (const [id, lot] of lots) {
      if (lot.fonctions.size && variables.some((v) => v.id === id)) t[id] = Math.max(t[id] || 0, lot.points);
    }
    return t;
  }

  const saluer = async () => (relais ? relais.tracer(traces()) : demande('/hello', { page, n: envoyes++, traced: traces(), dialogs: true }));

  // La fenêtre à la taille que la vue lui donne, au pixel près — sauf si elle s'est ouverte agrandie ou en plein écran,
  // ce que cela déferait. Une fenêtre d'application se laisse redimensionner par sa page ; un onglet ordinaire, non.
  function tailler() {
    if (vue.start === 'maximized' || vue.start === 'fullscreen' || !(vue.w > 0 && vue.h > 0)) return;
    const dw = vue.w - window.innerWidth;
    const dh = vue.h - window.innerHeight;
    if (!dw && !dh) return;
    try {
      window.resizeTo(window.outerWidth + dw, window.outerHeight + dh);
    } catch { /* la fenêtre garde sa taille */ }
  }

  // Le thème que la vue donne à sa fenêtre (vue.json) : « dark », ou « system », celui de la machine où le programme
  // tourne. Il est dit à la page sur sa balise <html> (data-theme="dark"), que ses feuilles de style lisent : une vue
  // dessinée y prend sa palette sombre, une page écrite à la main en fait ce qu'elle veut, et les boîtes de dialogue de
  // ce fichier le suivent. Quand il change, « filaire-theme » le dit sur le document : ce qui garde des couleurs (un
  // graphe dessiné sur un canevas) les relit. Une vue claire — toutes, sans rien dire — ne touche pas à la balise.
  function vetir() {
    if (vue.theme !== 'dark' && vue.theme !== 'system') return;
    const racine = document.documentElement;
    const systeme = window.matchMedia('(prefers-color-scheme: dark)');
    const poser = () => {
      const sombre = vue.theme === 'dark' || systeme.matches;
      if (sombre === (racine.getAttribute('data-theme') === 'dark')) return;
      if (sombre) racine.setAttribute('data-theme', 'dark');
      else racine.removeAttribute('data-theme');
      document.dispatchEvent(new Event('filaire-theme'));
    };
    poser();
    if (vue.theme === 'system') systeme.addEventListener('change', poser);
  }

  async function vivre() {
    // Ce qui dessine les boîtes de dialogue, pendant qu'on lit la vue. Il est toujours là : sinon, la page vit sans elles, et le dit.
    const chargement = import('/filaire/js/dialogbox.js').then((module) => {
      boites = module;
    }, (err) => console.error('filaire : les popups ne s\'afficheront pas : ' + err.message));
    const reponse = await fetch('/vue.json', { cache: 'no-store' });
    if (!reponse.ok) throw new Error('vue.json ne se lit pas : cette page n\'est pas servie par le programme dont elle est l\'IHM');
    vue = await reponse.json();
    if (fenetre) {
      const elle = (Array.isArray(vue.items) ? vue.items : []).find((x) => x && x.kind === 'popup' && x.id === fenetre);
      if (!elle) throw new Error(`la vue n'a pas de fenêtre « ${fenetre} »`);
      vue = { ...vue, title: elle.text || elle.id, w: elle.w > 0 ? elle.w : 320, h: elle.h > 0 ? elle.h : 240, start: '' };
    }
    vetir();
    await chargement;
    for (const x of Array.isArray(vue.variables) ? vue.variables : []) {
      variables.push({
        id: x.id, nom: x.name, role: x.role === 'control' ? 'commande' : 'indicateur', type: x.type, forme: x.shape, globale: x.scope === 'global',
        valeur: undefined, connue: false, fil: '', brut: undefined, recu: '',
      });
    }
    // La page qui dessine la vue : elle reçoit vue.json, pose ses éléments, et dit quand c'est fait.
    tenirLue(vue);
    if (dessin) {
      document.title = vue.title || 'Programme';   // avant perso.js, qui peut en décider autrement
      await dessinee;
    }
    for (const cle of new Set([...ecoutes.keys(), ...suivis.keys()])) {
      if (!trouver(cle)) console.warn(`filaire : la vue ne lie pas de variable « ${cle} »`);
    }
    // Le document entier d'abord : ses scripts ont dit ce qu'ils suivent, son titre est lu.
    if (document.readyState === 'loading') await new Promise((suite) => document.addEventListener('DOMContentLoaded', suite, { once: true }));
    if (!document.title) document.title = vue.title || 'Programme';
    if (vue.icon && document.querySelectorAll('link[rel~="icon"]').length === 1) icone.href = vue.icon;
    if (fenetre) return;   // js/vue.js fait le reste, avec la page principale
    tailler();
    // L'au revoir se prépare avant le bonjour : une fenêtre fermée à peine ouverte le dit aussi.
    window.addEventListener('pagehide', () => {
      partie = true;
      navigator.sendBeacon(avecJeton('/bye'), JSON.stringify({ page, n: envoyes++ }));
    });
    // Remise telle quelle par le navigateur (il l'avait gardée de côté) : elle a dit au revoir, elle repart de zéro.
    window.addEventListener('pageshow', (e) => {
      if (e.persisted) location.reload();
    });
    const bonjour = await saluer();
    if (!bonjour || bonjour.ok !== true) throw new Error(bonjour?.error === 'jeton refusé' ? 'le programme refuse le jeton de cette page : ouvrez-la par l\'adresse qu\'il donne' : bonjour?.error || 'le programme ne répond pas');
    salue = true;

    let depuis = 0;
    let manques = 0;
    for (;;) {
      if (partie) return;
      let etat = null;
      try {
        etat = await demande(`/state?since=${depuis}&page=${page}&n=${envoyes++}`);
      } catch { /* le programme ne répond pas */ }
      if (partie) return;
      if (!etat || !etat.values) {
        // Deux demandes sans réponse : le programme n'est plus là, sa fenêtre non plus.
        if (++manques >= 2) {
          absent = true;
          reprendre();
          fermerBoite();
          fermer(termine ? 'Le programme a fini.' : 'Le programme s\'est arrêté.');
          return;
        }
        await pause(300);
        continue;
      }
      manques = 0;
      depuis = etat.version;
      prendre(etat);
      if (partage) partage.etat(etat);
      if (etat.closing) fermer(etat.done ? 'Le programme a fini.' : 'Le programme ferme cette fenêtre.');
    }
  }

  // Un état du programme, tout entier. ici : c'est dans cette fenêtre que se montre sa boîte de dialogue.
  function prendre(etat, ici = !partage || partage.boite(etat.dialog || null)) {
    appliquer(etat);
    if (!enLigne) {
      enLigne = true;
      tenirPret(api);
    }
    if (!etat.error || !termine) montrerBoite((ici && etat.dialog) || null);
    montrerAvis(partage ? partage.avis(etat.notices) : etat.notices);
    if (etat.done && !termine) {
      // Le diagramme a fini : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues.
      termine = true;
      fermerBoite();
      if (etat.error && !fenetre) dire('Le programme s\'est arrêté sur une erreur.\n' + etat.error, true);
      tenirFini({ code: etat.code, erreur: etat.error || '' });
    }
    reprendre();
    // Une boîte de dialogue, même dans une autre fenêtre, retient le clavier jusqu'à sa réponse.
    if (surOrdres) enSuspens = surOrdres.apres([...enSuspens, ...(etat.calls || [])], !!ouverte || (!ici && !!etat.dialog));
  }

  // ----------------------------------------------------------------------------------------------------------------
  // Ce que la page appelle
  // ----------------------------------------------------------------------------------------------------------------

  // Règle une commande. action : { latch, held } pour un bouton armé, { release } quand il est relâché.
  async function regler(cle, valeur, action = {}) {
    await pret;
    const v = exiger(cle);
    if (v.role !== 'commande') throw new Error(`filaire : « ${v.nom} » est un indicateur : le programme l'écrit, la page ne le règle pas`);
    // Un bouton armé revient à faux à la première lecture : une variable globale, plusieurs VI la lisent.
    if (v.globale && action.latch) {
      throw new Error(`filaire : « ${v.nom} » est une variable globale : un bouton ne s'y arme pas, plusieurs VI la lisent. Réglez-la par filaire.set, à vrai puis à faux`);
    }
    // Une variable locale n'existe dans le programme qu'une fois le diagramme parti, et il a pu donner ses premières valeurs
    // juste avant : il refuserait de régler une commande qu'il n'a pas encore. Le réglage attend qu'il en ait dit la valeur.
    while (!v.recu && !termine && !absent && !partie) {
      await new Promise((suite) => {
        attentes.push(suite);
      });
    }
    const id = v.id;
    const tour = (tours.get(id) || 0) + 1;
    tours.set(id, tour);
    let message = { id, release: true };
    if (!action.release) {
      // brut : la valeur est déjà telle qu'elle voyage (la page qui dessine une vue).
      const fil = action.brut ? valeur : versProgramme(v.forme, valeur, `filaire : « ${v.nom} »`);
      message = { id, value: fil, latch: !!action.latch, held: !!action.held };
      // La page voit son réglage aussitôt ; ce que le programme en dit ne vaut qu'à partir du moment où il l'a pris.
      miens.set(id, Infinity);
      v.valeur = versPage(v.forme, fil);
      v.connue = true;
      v.fil = JSON.stringify(fil);
      v.brut = fil;
      prevenir(v);
    }
    const dernier = () => tours.get(id) === tour;   // seule la réponse au dernier réglage compte : un plus ancien est déjà recouvert
    let reponse = null;
    try {
      reponse = await envoyer(message);
    } catch {
      if (dernier()) miens.delete(id);
      throw new Error('filaire : le programme ne répond plus');
    }
    if (!reponse.ok) {
      // Refusé : la commande garde, dans le programme, la valeur qu'elle avait, et la page y revient.
      if (dernier()) {
        miens.delete(id);
        const tard = tardifs.get(id);
        tardifs.delete(id);
        if (tard) recevoir(v, tard.fil);
        else if (v.recu) recevoir(v, JSON.parse(v.recu));
      }
      throw new Error(`filaire : « ${v.nom} » : ${reponse.error || 'réglage refusé'}`);
    }
    if (dernier() && Number.isFinite(reponse.version)) {
      miens.set(id, reponse.version);
      // Un état qui connaissait déjà ce réglage est arrivé avant cette réponse (un bouton armé, lu aussitôt) : il vaut.
      const tard = tardifs.get(id);
      tardifs.delete(id);
      if (tard && tard.version >= reponse.version) recevoir(v, tard.fil);
    }
    return v.valeur;
  }

  // Ses autres fenêtres : [{ nom, titre, ouverte }].
  const autres = () => (fenetres ? fenetres.liste() : []);

  function mener(nom, ouvrir) {
    const liste = autres();
    if (!liste.some((f) => f.nom === nom)) throw new Error(`filaire : la vue n'a pas de fenêtre « ${nom} » (${liste.map((f) => f.nom).join(', ') || 'aucune'})`);
    fenetres.mener(nom, ouvrir);
  }

  function inscrire(table, cle, f, creer) {
    if (typeof cle !== 'string' || typeof f !== 'function') throw new TypeError('filaire : un nom de variable et une fonction sont attendus');
    if (vue && !trouver(cle)) console.warn(`filaire : la vue ne lie pas de variable « ${cle} »`);
    if (!table.has(cle)) table.set(cle, creer());
    return table.get(cle);
  }

  const api = {
    ready: pret,
    finished: fini.then(({ code, erreur }) => ({ code, error: erreur })),
    get variables() {
      // nom, role et globale sont ses noms d'avant.
      return variables.map((v) => ({
        name: v.nom, id: v.id, control: v.role === 'commande', type: v.type, ...(v.globale ? { global: true } : {}),
        nom: v.nom, role: v.role, ...(v.globale ? { globale: true } : {}),
      }));
    },
    get project() {
      return vue ? vue.project : '';
    },
    get window() {
      return vue ? { name: fenetre, title: vue.title, width: vue.w, height: vue.h } : null;
    },
    get screens() {
      return ecrans.map((e) => ({ name: e.nom, title: e.titre }));
    },
    get screen() {
      return ecran;
    },
    showScreen(nom) {
      if (!montrer) throw new Error('filaire : cette vue n\'a pas d\'écrans');
      montrer(String(nom));
    },
    get windows() {
      return autres().map((f) => ({ name: f.nom, title: f.titre, open: f.ouverte }));
    },
    open: (nom) => mener(String(nom), true),
    close: (nom = fenetre) => (nom === '' ? fermer('') : mener(String(nom), false)),
    get(cle) {
      return trouver(cle)?.valeur;
    },
    listen(cle, f) {
      const fonctions = inscrire(ecoutes, cle, f, () => new Set());
      fonctions.add(f);
      // La valeur déjà connue, d'abord : qui écoute n'a pas à la lire à part.
      const v = trouver(cle);
      if (v && v.connue) {
        queueMicrotask(() => {
          if (fonctions.has(f)) f(v.valeur, v.nom);
        });
      }
      return () => fonctions.delete(f);
    },
    set: (cle, valeur) => regler(cle, valeur),
    press: (cle) => regler(cle, true, { latch: true }),
    hold: (cle) => regler(cle, true, { latch: true, held: true }),
    release: (cle) => regler(cle, undefined, { release: true }),
    follow(cle, f, options = {}) {
      const points = Math.max(1, Math.min(65536, Math.round(Number(options.points) || 1024)));
      const suivi = inscrire(suivis, cle, f, () => ({ points, fonctions: new Set() }));
      suivi.points = Math.max(suivi.points, points);
      suivi.fonctions.add(f);
      // Demandé après le bonjour : la page se présente à nouveau, pour que le programme garde aussi ces écritures-là.
      if (salue && !partie) saluer().catch(() => { /* le programme n'est plus là */ });
      return () => suivi.fonctions.delete(f);
    },
    async image(cle, k = 1) {
      await pret;
      const v = exiger(cle);
      if (v.forme !== 'i') throw new TypeError(`filaire : « ${v.nom} » n'est pas une image`);
      return pixels(v.id, k);
    },
  };

  // Ses noms d'avant, en français : ils restent, et rendent ce qu'ils rendaient (web/js/weblang.js, BEFORE, les nomme aussi).
  const avant = {
    pret,
    fini,
    get projet() {
      return api.project;
    },
    get fenetre() {
      return vue ? { nom: fenetre, titre: vue.title, largeur: vue.w, hauteur: vue.h } : null;
    },
    get ecrans() {
      return ecrans.map((e) => ({ nom: e.nom, titre: e.titre }));
    },
    get ecran() {
      return ecran;
    },
    afficher: api.showScreen,
    get fenetres() {
      return autres();
    },
    ouvrir: api.open,
    fermer: api.close,
    lire: api.get,
    ecouter: api.listen,
    ecrire: api.set,
    appuyer: api.press,
    tenir: api.hold,
    relacher: api.release,
    suivre: api.follow,
  };
  Object.defineProperties(api, Object.getOwnPropertyDescriptors(avant));

  // Pour la page qui dessine une vue (js/vue.js), et pour elle seule : les valeurs telles qu'elles voyagent, sans les
  // convertir, et les écritures tracées par lots. Rien de ceci n'est fait pour les pages des utilisateurs, ni promis d'une
  // version à l'autre ; c'est pourquoi la clé n'est pas un nom.
  Object.defineProperty(api, Symbol.for('filaire.dessin'), {
    value: {
      vue: lue,                 // une promesse : vue.json, dès qu'il est lu
      dessinee: () => tenirDessin(),
      dire,
      demander: demande,        // une demande au programme, et sa réponse : le disque, qu'il lit pour la page (js/files.js)
      ferme: () => fermeture,   // la fenêtre a reçu l'ordre de se fermer : si elle est encore là, elle le dit
      // Les autres fenêtres de la vue (js/windows.js). fenetre : celle que montre cette page, '' pour la principale ; adresse(nom) :
      // celle de la page d'une fenêtre ; quitter() : fermer celle du programme, comme par sa croix.
      fenetre,
      adresse: (nom) => avecJeton('/?w=' + encodeURIComponent(nom)),
      quitter: () => fermer(''),
      // Dans la page principale : partager({ boite, avis, etat, fermer }) ; montrerBoite(d), quand la fenêtre qui la montrait s'est fermée ;
      // devancer(titre) : le programme met devant celle qui a ce titre. Dans celle d'une autre fenêtre : relayer({ envoyer, tracer }) ;
      // etat(), tout ce que le programme sait ; prendre(état, montrer ici sa boîte).
      partager(f) {
        partage = f;
      },
      montrerBoite,
      devancer: (titre) => demande('/front', { title: titre }).catch(() => { /* le programme n'est plus là */ }),
      relayer(f) {
        relais = f;
        salue = true;
        saluer();
      },
      etat: () => demande('/state?since=0'),
      prendre,
      // Les écrans de la vue — [{ nom, titre }] — et la fonction qui en change ; puis, à chaque changement, le nom de celui
      // qui est montré.
      ecrans(liste, f) {
        ecrans = liste;
        montrer = f;
      },
      ecranMontre(nom) {
        ecran = nom;
      },
      fenetres(f) {
        fenetres = f;
      },
      // f(valeur telle qu'elle voyage) à chaque changement, et d'abord avec la valeur connue.
      ecouter(id, f) {
        if (!fils.has(id)) fils.set(id, new Set());
        fils.get(id).add(f);
        const v = variables.find((x) => x.id === id);
        if (v && v.connue) {
          queueMicrotask(() => {
            if (fils.get(id).has(f)) f(v.brut);
          });
        }
        return () => fils.get(id).delete(f);
      },
      image: pixels,   // ceux de cette variable, par son identifiant
      // f(identifiant, valeur telle qu'elle voyage, version de l'état qui le dit) pour chaque réglage d'élément que le diagramme
      // écrit (le nœud « Propriétés ») : ceux qu'on a déjà reçus d'abord, puis chaque changement.
      reglages(f) {
        surReglage = f;
        for (const [id, r] of reglages) f(id, r.fil, 0);
      },
      // Règle une commande d'une valeur déjà telle qu'elle voyage ; action : { latch, held }, ou { release }.
      regler(id, fil, action = {}) {
        const reglage = regler(id, fil, { ...action, brut: true });
        const revenu = () => enRoute.delete(reglage);
        enRoute.add(reglage);
        reglage.then(revenu, revenu);
        return reglage;
      },
      // f(ce que le programme attend des éléments : { cible : [sortes] }), quand il le dit, dans son premier état : la page ne
      // le demande qu'une fois la vue dessinée ; une promesse tenue quand les réglages en route ont leur réponse ; et
      // l'annonce d'un geste, qui rend une promesse.
      attendus(f) {
        surAttendus = f;
      },
      regles: () => Promise.allSettled([...enRoute]),
      // avant(ordres), avant les écritures tracées d'un état ; apres(ordres, une boîte de dialogue est ouverte), une fois tout en
      // place : ce qu'elle rend lui revient avec l'état suivant.
      ordres(avant, apres) {
        surOrdres = { avant, apres };
      },
      annoncer: envoyer,
      // f(rang, [instant, valeur, instant, valeur…]) pour chaque lot d'écritures que le programme a gardées.
      tracer(id, points, f) {
        if (!lots.has(id)) lots.set(id, { points: 1, fonctions: new Set() });
        const lot = lots.get(id);
        lot.points = Math.max(lot.points, Math.max(1, Math.min(65536, Math.round(Number(points) || 1024))));
        lot.fonctions.add(f);
        if (salue && !partie) saluer().catch(() => { /* le programme n'est plus là */ });
        return () => lot.fonctions.delete(f);
      },
    },
  });
  window.filaire = api;

  vivre().catch((err) => {
    const message = 'filaire : ' + (err && err.message ? err.message : err);
    console.error(message);
    romprePret(new Error(message));
    if (document.body) dire(message, true);
    else document.addEventListener('DOMContentLoaded', () => dire(message, true), { once: true });
  });
})();
