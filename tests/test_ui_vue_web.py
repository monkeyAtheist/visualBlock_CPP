"""La vue web d'un projet, à l'écran. Dans la fenêtre du programme, jouée par Chromium : filaire.js, par quoi la page lit,
règle et écoute les variables — chaque type de valeur dans les deux sens, ce qui se refuse, un bouton armé, un bouton tenu,
chaque écriture d'un nombre —, les boîtes de dialogue du diagramme, l'erreur que rien n'attrape, la fin du diagramme, la
fenêtre qui se ferme, le programme qui s'en va, une page que le programme ne connaît pas ; le titre, l'icône et la taille
de la fenêtre ; la page de départ que l'outil donne à une vue neuve ; l'exemple DemoVueWeb ; un vrai Chromium, lancé par le
programme lui-même sur la page de sa vue. Dans l'éditeur : « IHM du programme » dans le menu du projet et dans la boîte
« Nouveau projet », la case de la face-avant du VI principal, l'aide, F5.

Ce que le cœur lit, vérifie et génère d'une vue est dans tests/test_vue_web.py.

    python3 -m pytest tests/test_ui_vue_web.py
"""
import json
import os
import re
import shutil
import subprocess
import time

import pytest
from playwright.sync_api import expect

from harness import ROOT, Server, chromium_des_essais
from test_core import cli, node, wire
from test_face_avant import TYPES, boucle, echo, projet
from test_ihm import demandes, dialogues, erreur
from test_ihm_transport import Ihm
from test_ui import FENETRE, browser, open_vi  # noqa: F401
from test_ui_face_avant import face
from test_ui_ihm import port_libre
from test_variables import rd, var, wr
from test_vue_web import EXEMPLE, MODELE, vue


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur de lui-même : le programme écrit l'adresse de sa page."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


# --- les pages et les programmes de ces essais ---------------------------------------------------------------------------------

TETE = '<!doctype html>\n<html lang="fr">\n<head><meta charset="utf-8">'

# « tours » écouté et suivi dès le chargement, avant que le programme ait rien dit.
PAGE_COMPTEUR = TETE + """<title>Essai</title><script src="filaire.js"></script></head>
<body>
<p id="tours"></p>
<p><a id="suite" href="suite.html">la suite</a></p>
<script>
  window.ecoutes = [];
  window.suivis = [];
  filaire.listen('tours', (v) => { ecoutes.push(v); document.getElementById('tours').textContent = v; });
  filaire.follow('tours', (v, instant, rang) => suivis.push([v, instant, rang]));
</script>
</body>
</html>
"""

# Une autre page de la même vue, où mène un lien de la première.
PAGE_SUITE = TETE + """<title>La suite</title><script src="filaire.js"></script></head>
<body><p id="tours"></p><script>filaire.listen('tours', (v) => { document.getElementById('tours').textContent = v; });</script></body>
</html>
"""

# Sans titre, sans icône, sans script à elle.
PAGE_NUE = TETE + '<script src="filaire.js"></script></head>\n<body><p>nue</p></body>\n</html>\n'

# Une page qui nomme son icône.
PAGE_ICONE = TETE + '<title>Icône</title><link rel="icon" href="point.png"><script src="filaire.js"></script></head>\n<body><p>icône</p></body>\n</html>\n'

# Une feuille de style comme une page en écrit pour elle : des boutons larges en capitales, des titres énormes, des
# paragraphes cachés. Les boîtes de dialogue du programme n'en héritent pas.
PAGE_HABILLEE = TETE + """<title>Habillée</title><script src="filaire.js"></script>
<style>
  button { display: block; width: 100%; border: 4px solid red; text-transform: uppercase; }
  h3 { font-size: 40px; text-transform: uppercase; }
  p { display: none; }
  input { width: 20px; }
  form { margin: 50px; }
</style></head>
<body><h3>Ma page</h3><button id="mien">le mien</button></body>
</html>
"""

POINT_PNG = bytes([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 1, 0, 0, 0, 1, 8, 6, 0, 0, 0, 31, 21, 196, 137, 0, 0, 0, 13, 73, 68, 65, 84, 120, 156, 99,
                   248, 207, 192, 240, 31, 0, 5, 0, 1, 255, 137, 153, 61, 29, 0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130])


def echos_en_boucle():
    """Le VI de test_face_avant qui recopie chaque entrée dans une sortie du même type, dans une boucle : jusqu'à « arrêter »."""
    noeuds, fils, variables = echo()
    bas = 40 + 60 * len(noeuds) // 2
    noeuds += [rd("ra", "arreter", 40, bas), node("c5", "const.i32", 40, bas + 60, value=5), node("at", "time.wait", 200, bas + 60)]
    fils += [wire(900, ("ra", "out"), ("L", "stop")), wire(901, ("c5", "out"), ("at", "ms"))]
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 560, "h": bas + 160, "tunnels": [], "frames": [{"nodes": noeuds, "wires": fils}]}
    return [L], [], variables + [var("arreter", "arrêter", "bool", "in", False)]


def boutons():
    """Un VI qui compte : « tours » à chaque tour, « appuis » à chaque tour où la commande « appui » est lue vraie ;
    jusqu'à « arrêter »."""
    interieur = ([
        rd("ra", "appui", 40, 40), node("un", "const.i32", 40, 100, value=1), node("zero", "const.i32", 40, 160, value=0), node("se", "cmp.select", 200, 60),
        node("ad", "num.add", 360, 60), wr("wa", "appuis", 520, 64), node("inc", "num.inc", 40, 240), wr("wt", "tours", 200, 244),
        rd("rs", "arreter", 200, 320), node("c5", "const.i32", 40, 400, value=5), node("at", "time.wait", 200, 390),
    ], [
        wire(1, ("un", "out"), ("se", "t")), wire(2, ("ra", "out"), ("se", "s")), wire(3, ("zero", "out"), ("se", "f")),
        wire(4, ("L", "t1"), ("ad", "x")), wire(5, ("se", "out"), ("ad", "y")), wire(6, ("ad", "out"), ("L", "t1")), wire(7, ("ad", "out"), ("wa", "in")),
        wire(8, ("L", "i"), ("inc", "x")), wire(9, ("inc", "out"), ("wt", "in")), wire(10, ("rs", "out"), ("L", "stop")), wire(11, ("c5", "out"), ("at", "ms")),
    ])
    L = {"id": "L", "type": "while", "x": 200, "y": 40, "w": 700, "h": 480, "tunnels": [{"id": "t1", "kind": "shift", "y": 60}],
         "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("appui", "appui", "bool", "in", False), var("arreter", "arrêter", "bool", "in", False), var("appuis", "appuis", "i32", "out", 0),
                 var("tours", "tours", "i32", "out", 0)]
    return [node("z", "const.i32", 40, 100, value=0), L], [wire(20, ("z", "out"), ("L", "t1"))], variables


def depart():
    """La page de départ d'une vue écrite à la main, telle que l'outil la donne à qui choisit d'écrire sa page : le modèle
    d'une vue neuve, où l'éditeur a nommé la page, et la page elle-même."""
    with open(os.path.join(ROOT, "resources", "vue", "vue.ihm.json"), encoding="utf-8") as f:
        modele = json.load(f)
    with open(os.path.join(ROOT, "resources", "vue", "index.html"), encoding="utf-8") as f:
        page = f.read()
    return {**modele, "page": "index.html"}, {"index.html": page}


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Les programmes à vue web de ces essais, compilés une fois."""
    racine = tmp_path_factory.mktemp("vue")
    modele, fichiers = depart()
    arret = {"stop": "arrêter"}
    projets = (
        ("Compteur", {"Main": boucle()}, None, MODELE, {"index.html": PAGE_COMPTEUR, "suite.html": PAGE_SUITE}),
        ("Valeurs", {"Main": echos_en_boucle()}, TYPES, {"page": "index.html", "window": arret}, {"index.html": PAGE_NUE}),
        ("Boutons", {"Main": boutons()}, None, {"page": "index.html", "window": {**arret, "start": "maximized", "end": "close"}}, {"index.html": PAGE_NUE}),
        ("Boites", {"Main": dialogues()}, None, {"page": "index.html"}, {"index.html": PAGE_HABILLEE}),
        ("Demandes", {"Main": demandes()}, None, {"page": "index.html"}, {"index.html": PAGE_NUE}),
        ("Sonde", {"Main": erreur()}, None, {"page": "index.html", "window": {"end": "close"}}, {"index.html": PAGE_NUE}),
        ("Nue", {"Main": boucle()}, None, {"page": "accueil.html", "window": {"title": "Fenêtre d'essai", "w": 500, "h": 380, **arret}},
         {"accueil.html": PAGE_NUE, "favicon.ico": POINT_PNG}),
        ("Icone", {"Main": boucle()}, None, {"page": "index.html", "window": arret}, {"index.html": PAGE_ICONE, "point.png": POINT_PNG, "favicon.ico": POINT_PNG}),
        ("Depart", {"Main": boucle()}, None, modele, fichiers),
    )
    faits = {}
    for nom, vis, types, vue_, pages in projets:
        d = vue(projet(racine, vis, types=types, nom=nom), vue_, pages)
        code, out = cli("build", d)
        assert code == 0, out[-3000:]
        faits[nom] = os.path.join(d, "build", "bin", nom)
    d = str(racine / "DemoVueWeb")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    faits["DemoVueWeb"] = os.path.join(d, "build", "bin", "DemoVueWeb")
    return faits


# Ce dont les essais se servent dans la page : placé avant tout script de la page.
OUTILS = """
window.essai = {
  // Une valeur telle qu'elle se compare : un entier de 64 bits en « 12n », ce qui n'est pas un nombre fini par son nom, des
  // octets par leur liste, les champs d'un objet dans l'ordre de leur nom.
  decrire(v) {
    if (typeof v === 'bigint') return `${v}n`;
    if (typeof v === 'number') return Number.isFinite(v) ? v : String(v);
    if (v instanceof Uint8Array) return { octets: Array.from(v) };
    if (Array.isArray(v)) return v.map(essai.decrire);
    if (v && typeof v === 'object') return Object.fromEntries(Object.keys(v).sort().map((k) => [k, essai.decrire(v[k])]));
    return v;
  },
  // Ce qu'une promesse rompue dit ; « accepté » si elle est tenue.
  async refus(f) {
    try {
      await f();
      return 'accepté';
    } catch (e) {
      return e.message;
    }
  },
  // Attend que la variable convienne, et rend alors sa valeur.
  jusqua(nom, convient, delai = 15000) {
    return new Promise((tenir, rompre) => {
      let dernier;
      const garde = setTimeout(() => {
        arret();
        rompre(new Error(`${nom} : pas à temps, ${JSON.stringify(essai.decrire(dernier))}`));
      }, delai);
      const arret = filaire.listen(nom, (v) => {
        dernier = v;
        if (!convient(v)) return;
        clearTimeout(garde);
        arret();
        tenir(v);
      });
    });
  },
  // Attend que la variable vaille ce qui est attendu (décrit comme ci-dessus).
  attendre: (nom, attendu) => essai.jusqua(nom, (v) => JSON.stringify(essai.decrire(v)) === JSON.stringify(essai.decrire(attendu))),
};
"""

# La fenêtre ne se redimensionne pas sous Chromium piloté : ce que la page demande est noté.
TAILLE = "window.resizeTo = (largeur, hauteur) => { window.taille = [largeur, hauteur]; };"


@pytest.fixture
def fenetre(browser):  # noqa: F811
    """Lance un programme à vue web et ouvre sa page dans Chromium, comme le ferait sa fenêtre : rend le programme, la
    page, et ce que sa console a dit en erreur — l'essai en retire ce qu'il attendait, le reste le fait échouer."""
    ouverts = []

    def ouvrir(exe, *args, env=None, largeur=500, hauteur=380, script=None, jeton=None, avant=None):
        i = Ihm(exe, *args, bonjour=False, env={"FILAIRE_IHM_GRACE_MS": "400", **(env or {})})
        contexte = browser.new_context(viewport={"width": largeur, "height": hauteur})
        page = contexte.new_page()
        page.add_init_script(OUTILS + (script or ""))
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        ouverts.append((i, contexte, problemes))
        if avant:
            avant(page)                                                 # avant que la page ne demande quoi que ce soit
        page.goto(f"http://127.0.0.1:{i.port}/?t={jeton or i.jeton}")
        return i, page, problemes

    yield ouvrir
    for i, contexte, _ in ouverts:
        i.tue()
        try:
            contexte.close()
        except Exception:
            pass
    for _, _, problemes in ouverts:
        # Une demande coupée par la fin du programme n'est pas une faute de la page.
        graves = [p for p in problemes if "Failed to load resource" not in p and "ERR_CONNECTION" not in p and "Failed to fetch" not in p]
        assert not graves, graves


def ferme(page):
    """Ferme la fenêtre comme on le fait à la main : la page dit au revoir."""
    page.close(run_before_unload=True)


def etat_de(page):
    """La ligne que filaire.js écrit en bas de la fenêtre."""
    return page.locator("#filaire-etat")


def liee(nom, ident, commande, type_, globale=False):
    """Une variable, telle que la rend « filaire.variables » : ses clés, et celles d'avant, en français."""
    return {"name": nom, "id": ident, "control": commande, "type": type_, "nom": nom, "role": "commande" if commande else "indicateur",
            **({"global": True, "globale": True} if globale else {})}


# --- filaire.js : lire, régler, écouter ----------------------------------------------------------------------------------------

def test_la_page_lit_regle_et_ecoute(programmes, fenetre):
    """« filaire » existe dès que le script est lu ; « ready » est tenue quand le programme a donné ses premières valeurs.
    La page connaît alors les variables que la vue lie, avec leur rôle, le projet et la fenêtre ; elle les nomme par leur
    nom ou par leur identifiant. « listen » donne d'abord la valeur connue, puis chaque changement, jusqu'à ce qu'on
    l'arrête. « set » règle une commande — une variable locale aussi —, la page voit son réglage aussitôt, et le
    programme le prend. Ce qui se refuse le dit : un indicateur, une variable que la vue ne lie pas, une valeur qui ne
    convient pas ; la commande revient alors à la valeur que le programme a gardée. Fermer la fenêtre arrête le programme
    par sa commande d'arrêt : il écrit ses sorties."""
    i, page, _ = fenetre(programmes["Compteur"], "--gain=3")
    lu = page.evaluate("""async () => {
        const rendu = await filaire.ready;
        await essai.attendre('seuil', 1000000);          // une variable locale : le diagramme la déclare en partant
        return { meme: rendu === filaire && rendu === window.filaire, variables: filaire.variables, projet: filaire.project, fenetre: filaire.window, titre: document.title,
                 gain: filaire.get('gain'), parNom: filaire.get('arrêter'), parIdentifiant: filaire.get('arreter'), rien: filaire.get('rien') === undefined };
    }""")
    assert lu == {"meme": True, "projet": "Compteur", "fenetre": {"name": "", "title": "Compteur web", "width": 500, "height": 380}, "titre": "Essai", "gain": 3, "parNom": False,
                  "parIdentifiant": False, "rien": True, "variables": [
                      liee("gain", "gain", True, "f64"), liee("arrêter", "arreter", True, "bool"),
                      liee("pas", "pas", True, "i32"), liee("total", "total", True, "i32"),
                      liee("produit", "produit", False, "f64"), liee("tours", "tours", False, "i32"),
                      liee("seuil", "seuil", True, "i32"), liee("mémo", "memo", False, "i32")]}
    # Ce que la page écoutait avant même que le programme ait parlé : chaque changement, dans l'ordre.
    page.wait_for_function("ecoutes.length >= 5")
    vus = page.evaluate("ecoutes.slice()")
    assert vus == sorted(set(vus)) and vus[0] >= 0, vus
    expect(page.locator("#tours")).not_to_have_text("")
    # Une écoute demandée plus tard : la valeur connue d'abord, puis les changements ; arrêtée, plus rien.
    ecoute = page.evaluate("""async () => {
        const vus = [];
        const arret = filaire.listen('tours', (v, nom) => vus.push([v, nom]));
        const connu = filaire.get('tours');
        await Promise.resolve();
        const premier = vus.length === 1 && vus[0][0] === connu && vus[0][1] === 'tours';
        await essai.jusqua('tours', (v) => v >= connu + 3);
        arret();
        const pendant = vus.length;
        await essai.jusqua('tours', (v) => v >= connu + 6);
        return { premier, pendant, apres: vus.length };
    }""")
    assert ecoute["premier"] is True and ecoute["pendant"] >= 2 and ecoute["apres"] == ecoute["pendant"], ecoute
    # Régler : un nombre, donné en texte avec sa virgule ; une variable locale.
    regle = page.evaluate("""async () => {
        const rendu = await filaire.set('gain', ' 0,5 ');
        const aussitot = filaire.get('gain');
        const produit = await essai.jusqua('produit', (v) => v > 0 && v < filaire.get('tours'));        // gain × tours, avec le nouveau gain
        const seuil = await filaire.set('seuil', 2000000);
        return { rendu, aussitot, demi: produit % 0.5 === 0, seuil, lu: filaire.get('seuil') };
    }""")
    assert regle == {"rendu": 0.5, "aussitot": 0.5, "demi": True, "seuil": 2000000, "lu": 2000000}
    valeurs = i.etat(0, page="")["values"]                              # ce que le programme en dit, sans se présenter comme une page
    assert valeurs["gain"] == 0.5 and valeurs["seuil"] == 2000000
    # Ce qui se refuse.
    refus = page.evaluate("""async () => {
        const dits = [];
        for (const [nom, valeur] of [['mémo', 1], ['rien', 1], ['gain', 'abc'], ['gain', ''], ['arrêter', 1], ['pas', 2.5], ['pas', 2 ** 40], ['seuil', null]]) {
            dits.push(await essai.refus(() => filaire.set(nom, valeur)));
        }
        dits.push(await essai.refus(() => filaire.press('tours')), await essai.refus(() => filaire.release('rien')));
        return dits;
    }""")
    assert refus == [
        "filaire : « mémo » est un indicateur : le programme l'écrit, la page ne le règle pas",
        "filaire : la vue ne lie pas de variable « rien » (gain, arrêter, pas, total, produit, tours, seuil, mémo)",
        "filaire : « gain » : un nombre est attendu", "filaire : « gain » : un nombre est attendu", "filaire : « arrêter » : un booléen est attendu, true ou false",
        "filaire : « pas » : un entier est attendu", "filaire : « pas » : l'entier sort des bornes de son type (de -2147483648 à 2147483647)",
        "filaire : « seuil » : un nombre est attendu",
        "filaire : « tours » est un indicateur : le programme l'écrit, la page ne le règle pas",
        "filaire : la vue ne lie pas de variable « rien » (gain, arrêter, pas, total, produit, tours, seuil, mémo)"]
    # Une valeur que le programme refuse : la page avait montré son réglage, elle revient à ce que le programme a gardé.
    retour = page.evaluate("""async () => {
        const vus = [];
        const arret = filaire.listen('pas', (v) => vus.push(v));
        await Promise.resolve();
        const refus = await essai.refus(() => filaire.set('pas', 2.5));
        arret();
        return { vus, refus, pas: filaire.get('pas') };
    }""")
    assert retour == {"vus": [1, 2.5, 1], "refus": "filaire : « pas » : un entier est attendu", "pas": 1}
    expect(etat_de(page)).to_have_count(0)                              # rien à dire : la page n'a pas de ligne d'état
    ferme(page)
    assert i.sortie() == 0
    assert len(i.sorties) == 3 and i.sorties[0].startswith("produit = ") and i.sorties[1].startswith("tours = ") and i.sorties[2].startswith("total = "), i.sorties


# Chaque type qui a une forme : (le nom de test_face_avant, ce que la page écrit, ce qu'elle relit).
VALEURS = [
    ("b", "true", True), ("i8", "-128", -128), ("u8", "255", 255), ("i16", "-32768", -32768), ("u16", "65535", 65535), ("i32", "-(2 ** 31)", -2 ** 31),
    ("u32", "2 ** 32 - 1", 2 ** 32 - 1), ("i64", "-(2n ** 63n)", "-9223372036854775808n"), ("u64", "2n ** 64n - 1n", "18446744073709551615n"), ("f32", "0.1", 0.1),
    ("f64", "NaN", "NaN"), ("s", "'été \"x\"\\n'", 'été "x"\n'), ("c", "({ re: 1.5, im: -2 })", {"re": 1.5, "im": -2}), ("m", "[[1, 2], [3, 4.5]]", [[1, 2], [3, 4.5]]),
    ("af", "[1, Infinity, -0.5]", [1, "Infinity", -0.5]), ("as", "['a', '']", ["a", ""]), ("a2", "[[1, 2], [], [3]]", [[1, 2], [], [3]]), ("ab", "[true, false]", [True, False]),
    ("ds", "({ b: 2, a: 1 })", {"a": 1, "b": 2}), ("di", "({ 10: 'dix', '-1': 'moins' })", {"-1": "moins", "10": "dix"}),
    ("e", "'Bleu'", "Bleu"), ("p", "({ x: 3 })", {"x": 3, "y": 1.5}),
    ("r", "({ 'où': { y: 9 }, couleur: 'Vert', points: [1, 2], matrice: [[1]], notes: { k: 0.5 } })",
     {"voie": "U1", "où": {"x": 0, "y": 9}, "couleur": "Vert", "points": [1, 2], "matrice": [[1]], "notes": {"k": 0.5}}),
    ("ar", "[{ x: 1, y: 2 }, {}]", [{"x": 1, "y": 2}, {"x": 0, "y": 1.5}]), ("ae", "['Rouge', 'Vert']", ["Rouge", "Vert"]),
]
# D'autres façons de dire une valeur, que filaire.js entend aussi.
AUTREMENT = [
    ("f64", "'2,5'", 2.5), ("f64", "-Infinity", "-Infinity"), ("f64", "7n", 7), ("i64", "42", 42), ("i64", "' -12 '", -12), ("i64", "2n ** 53n", 2 ** 53),
    ("u64", "2n ** 53n + 1n", "9007199254740993n"), ("s", "12", "12"), ("s", "true", "true"), ("s", "new Uint8Array([255, 0, 65])", {"octets": [255, 0, 65]}),
    ("c", "3", {"re": 3, "im": 0}), ("c", "[1, 2]", {"re": 1, "im": 2}), ("c", "({ re: '0,5' })", {"re": 0.5, "im": 0}), ("e", "5", "Vert"), ("e", "'Rouge'", "Rouge"),
    ("ds", "new Map([['z', 1]])", {"z": 1}), ("af", "[]", []), ("m", "[]", []),
    ("s", "'fin'", "fin"),                  # un texte lisible pour finir : le programme écrit ses sorties à sa console
]
REFUS = [
    ("e", "'Jaune'", "une valeur de l'énumération est attendue (Rouge, Vert, Bleu)"), ("p", "({ z: 1 })", "le champ « z » n'existe pas (x, y)"), ("p", "[1, 2]", "un cluster est attendu, un objet"),
    ("af", "5", "un tableau est attendu"), ("m", "[1, 2]", "une matrice est attendue, un tableau de lignes"), ("ds", "[1]", "un dictionnaire est attendu, un objet"),
    ("i64", "1.5", "un entier est attendu"), ("s", "({})", "un texte est attendu"), ("b", "'vrai'", "un booléen est attendu, true ou false"),
    ("u8", "256", "l'entier sort des bornes de son type (de 0 à 255)"),
]


def test_les_valeurs_de_chaque_type(programmes, fenetre):
    """Chaque type se règle et se relit avec les valeurs de JavaScript : un nombre (NaN et les infinis compris), un entier
    de 64 bits en BigInt au-delà de ce qu'un nombre tient exactement, un texte, un complexe en { re, im }, une matrice, un
    tableau, un dictionnaire, une énumération par le nom de sa valeur, un cluster par le nom de ses champs — ceux qu'on ne
    donne pas gardent leur valeur initiale. filaire.js entend aussi un nombre écrit en texte, un complexe réduit à un réel,
    des octets pour un texte, une Map pour un dictionnaire. Ce qui n'a pas la forme attendue est refusé avant de partir,
    en disant où ; ce que le programme refuse, avec ce qu'il en dit."""
    i, page, _ = fenetre(programmes["Valeurs"])
    rates = page.evaluate("""async ([valeurs, autrement]) => {
        await filaire.ready;
        const rates = [];
        for (const [nom, source, attendu] of [...valeurs, ...autrement]) {
            try {
                await filaire.set('e ' + nom, new Function('return ' + source)());
                await essai.attendre('s ' + nom, attendu);
            } catch (e) {
                rates.push([nom, source, e.message]);
            }
        }
        return rates;
    }""", [VALEURS, AUTREMENT])
    assert rates == []
    types = page.evaluate("Object.fromEntries(filaire.variables.map((v) => [v.name, [v.control, v.type]]))")
    assert types["e r"] == [True, "Relevé"] and types["s ar"] == [False, "Point[]"] and len(types) == 2 * len(VALEURS) + 1
    refus = page.evaluate("""async (cas) => {
        const dits = [];
        for (const [nom, source] of cas) dits.push(await essai.refus(() => filaire.set('e ' + nom, new Function('return ' + source)())));
        dits.push(await essai.refus(() => filaire.set('e af', [1, 'x'])), await essai.refus(() => filaire.set('e r', { 'où': { y: 'haut' } })));
        return dits;
    }""", [[nom, source] for nom, source, _ in REFUS])
    assert refus == [f"filaire : « e {nom} » : {message}" for nom, _, message in REFUS] + [
        "filaire : « e af »[1] : un nombre est attendu", "filaire : « e r ».où.y : un nombre est attendu"]
    # Refusée, une commande garde sa valeur : l'énumération est restée sur « Rouge », le dernier réglage accepté.
    assert page.evaluate("[filaire.get('e e'), filaire.get('s e')]") == ["Rouge", "Rouge"]
    ferme(page)
    assert i.sortie() == 0


# Retient en route ce que la page envoie au programme, réglages et gestes annoncés : « retenus » le garde dans l'ordre où il
# part, avec ce qu'il dit — la valeur du réglage, ou le geste — et de quoi le laisser passer, ou le perdre. « relache » : la
# suite passe d'elle-même.
RETIENT = """() => {
  const envoie = window.fetch;
  window.retenus = [];
  window.relache = () => { window.fetch = envoie; };
  window.fetch = (adresse, options) => {
    if (!/\\/set\\b/.test(adresse)) return envoie(adresse, options);
    const { value, event } = JSON.parse(options.body);
    return new Promise((rendre, rompre) => {
      const passe = () => { const reponse = envoie(adresse, options); rendre(reponse); return reponse.then(() => true); };
      window.retenus.push({ dit: event ?? value, passe, perd: () => rompre(new TypeError('Failed to fetch')) });
    });
  };
}"""


def partis(page, n):
    """Ce que la page a envoyé au programme depuis qu'on la retient, une fois qu'elle a fait au moins n envois."""
    return page.wait_for_function("(n) => retenus.length >= n && retenus.map((r) => r.dit)", arg=n, timeout=10000).json_value()


def test_les_reglages_partent_l_un_apres_l_autre(programmes, fenetre):
    """Une page qui règle une commande plusieurs fois de suite sans attendre, comme une glissière qu'on tire : chaque réglage
    part quand celui d'avant a sa réponse, et la commande garde le dernier. Chacun a sa liaison, et son fil dans le
    programme : de deux partis ensemble, le second pouvait être traité le premier. Un réglage qui se perd le dit à qui l'a
    demandé, et n'arrête pas les suivants."""
    i, page, _ = fenetre(programmes["Compteur"])
    page.evaluate("async () => { await filaire.ready; }")
    page.evaluate(RETIENT)
    page.evaluate("""() => { window.issues = []; for (const v of [2, 3, 4]) filaire.set('pas', v).then((lu) => issues.push(lu), (e) => issues.push(e.message)); }""")
    assert partis(page, 1) == [2]
    page.evaluate("retenus[0].passe()")
    assert partis(page, 2) == [2, 3]
    page.evaluate("retenus[1].perd()")
    assert partis(page, 3) == [2, 3, 4]
    page.evaluate("retenus[2].passe()")
    page.wait_for_function("issues.length === 3")
    # La page montre son dernier réglage dès qu'il est fait : la promesse d'un plus ancien le rend aussi.
    assert page.evaluate("issues") == [4, "filaire : le programme ne répond plus", 4]
    i.etat(page="")
    assert i.valeurs["pas"] == 4 and page.evaluate("filaire.get('pas')") == 4, i.valeurs
    ferme(page)
    assert i.sortie() == 0


def test_un_bouton_arme_un_bouton_tenu(programmes, fenetre):
    """« appuyer » : un bouton armé, vrai pour une lecture du diagramme et une seule. « tenir » : vrai tant qu'on le tient,
    faux une fois lu et relâché (« relacher »). « ecrire » : la commande garde ce qu'on lui donne. Le diagramme fini,
    « fini » est tenue avec son code ; la fenêtre se ferme si la vue le demande — un onglet ne se laisse pas fermer par sa
    page, qui dit alors qu'on peut le faire. Une fenêtre qui s'ouvre agrandie n'est pas remise à sa taille."""
    i, page, _ = fenetre(programmes["Boutons"], script=TAILLE)
    lu = page.evaluate("""async () => {
        await filaire.ready;
        const tours = () => filaire.get('tours');
        const quelquesTours = () => {
            const repere = tours();
            return essai.jusqua('tours', (v) => v >= repere + 6);
        };
        // Armé : une lecture.
        await filaire.press('appui');
        await essai.jusqua('appuis', (v) => v === 1);
        await quelquesTours();
        const arme = [filaire.get('appuis'), filaire.get('appui')];
        // Tenu : chaque lecture, jusqu'à ce qu'on le relâche.
        await filaire.hold('appui');
        await essai.jusqua('appuis', (v) => v >= 5);
        const tenu = filaire.get('appui');
        await filaire.release('appui');
        await essai.jusqua('appui', (v) => v === false);
        let compte = filaire.get('appuis');
        await quelquesTours();
        const relache = filaire.get('appuis') - compte;
        // Réglé : il garde sa valeur.
        compte = filaire.get('appuis');
        await filaire.set('appui', true);
        await essai.jusqua('appuis', (v) => v >= compte + 5);
        const garde = filaire.get('appui');
        await filaire.set('appui', false);
        await quelquesTours();
        compte = filaire.get('appuis');
        await quelquesTours();
        const repos = filaire.get('appuis') - compte;
        // La fin.
        await filaire.press('arrêter');
        const fin = await filaire.finished;
        return { arme, tenu, relache, garde, repos, fin, taille: window.taille === undefined };
    }""")
    assert lu["arme"] == [1, False] and lu["tenu"] is True and lu["relache"] in (0, 1) and lu["garde"] is True and lu["repos"] == 0, lu
    assert lu["fin"] == {"code": 0, "error": ""} and lu["taille"] is True
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    expect(etat_de(page)).not_to_have_class(re.compile(r"\berreur\b"))
    etat_de(page).click()                                               # un clic efface la ligne
    expect(etat_de(page)).to_have_count(0)
    ferme(page)
    assert i.sortie() == 0 and len(i.sorties) == 2 and i.sorties[0].startswith("appuis = ") and i.sorties[1].startswith("tours = "), i.sorties


def test_suivre_chaque_ecriture(programmes, fenetre):
    """« suivre » rend chaque écriture d'un nombre, sans en perdre : sa valeur, l'instant (en secondes depuis le départ du
    diagramme) et son rang, compté depuis que le programme les garde. Demandé dès le chargement, il les a toutes depuis la
    première ; demandé en route, depuis ce moment-là, la page se présentant à nouveau au programme. Arrêté, il ne rend
    plus rien."""
    i, page, _ = fenetre(programmes["Compteur"], "--gain=3")
    page.wait_for_function("suivis.length >= 40")
    points = page.evaluate("suivis.slice()")
    # « tours » vaut 1 au premier tour, 2 au deuxième : la valeur dit le rang.
    assert [p[2] for p in points] == list(range(len(points))), points[:6]
    assert [p[0] for p in points] == [p[2] + 1 for p in points], points[:6]
    instants = [p[1] for p in points]
    assert instants == sorted(instants) and 0 <= instants[0] < 5 and instants[-1] - instants[0] >= 0.15, instants[:6]      # cinq millisecondes par tour
    tard = page.evaluate("""async () => {
        const points = [];
        const arret = filaire.follow('produit', (v, instant, rang) => points.push([v, instant, rang]), { points: 4096 });
        const tours = filaire.get('tours');
        await essai.jusqua('tours', (v) => v >= tours + 30 && points.length >= 10);
        arret();
        const pendant = points.length;
        await essai.jusqua('tours', (v) => v >= tours + 40);
        return { points, apres: points.length - pendant, inconnue: await essai.refus(async () => filaire.follow('tours')) };
    }""")
    assert [p[2] for p in tard["points"]] == list(range(len(tard["points"]))), tard["points"][:6]
    valeurs = [p[0] for p in tard["points"]]
    assert valeurs[0] > 0 and [b - a for a, b in zip(valeurs, valeurs[1:])] == [3] * (len(valeurs) - 1), valeurs[:6]      # produit = gain × tour : aucun ne manque
    assert tard["apres"] == 0 and tard["inconnue"] == "filaire : un nom de variable et une fonction sont attendus"
    ferme(page)
    assert i.sortie() == 0


def test_un_reglage_attend_sa_commande(programmes, fenetre):
    """Une variable locale n'existe dans le programme qu'une fois le diagramme parti, et il a pu donner ses premières
    valeurs juste avant : un réglage demandé dès « pret » attend que le programme ait dit la valeur de sa commande, au
    lieu d'être refusé. Ici, les trois premiers états que la page reçoit ne disent rien de « seuil »."""
    journal = []
    garde = {}

    def etat(route):
        reponse = route.fetch()
        corps = reponse.json()
        if "seuil" in corps["values"]:
            garde["seuil"] = corps["values"]["seuil"]
        cache = sum(1 for quoi, _ in journal if quoi == "état") < 3
        if cache:
            corps["values"].pop("seuil", None)
        elif "seuil" in garde:
            corps["values"].setdefault("seuil", garde.pop("seuil"))
        journal.append(("état", "seuil" in corps["values"]))
        route.fulfill(response=reponse, json=corps)

    def reglage(route):
        journal.append(("réglage", json.loads(route.request.post_data)))
        route.continue_()

    def avant(page):
        page.route(re.compile(r"/state\?"), etat)
        page.route(re.compile(r"/set\?"), reglage)

    # Dès que la page est lue : le réglage est demandé avant que le programme ait rien dit.
    demande = """document.addEventListener('DOMContentLoaded', () => {
        window.regle = 'en attente';
        filaire.ready.then(() => filaire.set('seuil', 12)).then((v) => { window.regle = 'pris : ' + v; }, (e) => { window.regle = e.message; });
    });"""
    i, page, _ = fenetre(programmes["Compteur"], script=demande, avant=avant)
    page.wait_for_function("window.regle !== 'en attente'")
    assert page.evaluate("window.regle") == "pris : 12"
    quand = [k for k, (quoi, _) in enumerate(journal) if quoi == "réglage"]
    assert len(quand) == 1 and journal[quand[0]][1] == {"id": "seuil", "value": 12, "latch": False, "held": False}, journal
    avant_lui = [vu for quoi, vu in journal[:quand[0]] if quoi == "état"]
    assert avant_lui[:3] == [False, False, False] and avant_lui[-1] is True, journal                # il est parti après l'état qui dit « seuil », pas avant
    # Le diagramme le prend : la boucle, qui a déjà fait plus de douze tours, finit.
    assert page.evaluate("filaire.finished") == {"code": 0, "error": ""}
    assert page.evaluate("[filaire.get('seuil'), filaire.get('tours') >= 12]") == [12, True]
    page.unroute_all(behavior="ignoreErrors")                           # une demande d'état est encore en route : elle ne compte plus
    ferme(page)
    assert i.sortie() == 0


# --- les boîtes de dialogue, l'erreur, la fin ------------------------------------------------------------------------------------

def boite_de(page):
    return page.locator("dialog.filaire-boite")


def test_les_boites_de_dialogue(programmes, fenetre):
    """Les boîtes de dialogue du diagramme s'ouvrent dans la page : un message, une question, une saisie. Le premier
    bouton est celui de la touche Entrée, à droite ; Échap ne referme que la boîte qui le permet. La feuille de style de
    la page ne les déforme pas : ses boutons larges, ses titres énormes, ses paragraphes cachés restent les siens."""
    i, page, _ = fenetre(programmes["Boites"])
    boite = boite_de(page)
    expect(boite.locator("h3")).to_have_text("Banc")
    expect(boite.locator("p")).to_have_text("Prêt ?")
    expect(boite.locator("p")).to_be_visible()
    habits = page.evaluate("""() => {
        const style = (e, cle) => getComputedStyle(e)[cle];
        const boite = document.querySelector('dialog.filaire-boite');
        const [titre, bouton, mien] = [boite.querySelector('h3'), boite.querySelector('button'), document.getElementById('mien')];
        return { ouverte: boite.open && boite.matches(':modal'), titre: [style(titre, 'textTransform'), style(titre, 'fontSize')], bouton: style(bouton, 'textTransform'),
                 etroit: bouton.getBoundingClientRect().width < boite.getBoundingClientRect().width / 2, marge: style(boite.querySelector('form'), 'marginTop'),
                 mien: [style(mien, 'textTransform'), style(document.querySelector('body > h3'), 'fontSize')] };
    }""")
    assert habits == {"ouverte": True, "titre": ["none", "15px"], "bouton": "none", "etroit": True, "marge": "0px", "mien": ["uppercase", "40px"]}
    assert boite.locator("button").all_inner_texts() == ["OK"]
    page.keyboard.press("Escape")                                       # un message attend sa réponse
    expect(boite.locator("p")).to_have_text("Prêt ?")
    page.keyboard.press("Enter")
    expect(boite.locator("p")).to_have_text("Continuer ?")
    expect(boite.locator("h3")).to_have_count(0)                        # sans titre
    assert boite.locator("button").all_inner_texts() == ["Non", "Oui"]
    boite.get_by_role("button", name="Non").click()
    expect(boite.locator("p")).to_have_text("Votre nom")
    champ = boite.locator("input")
    assert champ.input_value() == "personne" and boite.locator("button").all_inner_texts() == ["Annuler", "Valider"]
    assert champ.evaluate("(e) => [document.activeElement === e, e.selectionStart, e.selectionEnd, getComputedStyle(e).width !== '20px']") == [True, 0, 8, True]
    page.keyboard.type("Zoé")                                           # la valeur proposée est choisie : ce qu'on tape la remplace
    page.keyboard.press("Enter")
    assert page.evaluate("filaire.finished") == {"code": 0, "error": ""}
    expect(boite).to_have_count(0)
    assert page.evaluate("[filaire.get('oui'), filaire.get('nom'), filaire.get('validé')]") == [False, "Zoé", True]
    ferme(page)
    assert i.sortie() == 0 and i.sorties == ["oui = false", "nom = Zoé", "validé = true"]
    # Entrée choisit le premier bouton ; Échap referme la saisie, sans réponse.
    i, page, _ = fenetre(programmes["Boites"])
    boite = boite_de(page)
    expect(boite.locator("p")).to_have_text("Prêt ?")
    boite.get_by_role("button", name="OK").click()
    expect(boite.locator("p")).to_have_text("Continuer ?")
    page.keyboard.press("Enter")
    expect(boite.locator("p")).to_have_text("Votre nom")
    page.keyboard.press("Escape")
    assert page.evaluate("filaire.finished") == {"code": 0, "error": ""}
    assert page.evaluate("[filaire.get('oui'), filaire.get('nom'), filaire.get('validé')]") == [True, "personne", False]
    ferme(page)
    assert i.sortie() == 0


def test_les_demandes_de_la_console(programmes, fenetre):
    """Un programme à vue web n'a pas de console : ses demandes deviennent des boîtes de la page. Là où le programme attend
    un nombre, la boîte n'accepte qu'un nombre, et dit ce qu'elle attend ; une demande ne s'annule pas."""
    i, page, _ = fenetre(programmes["Demandes"])
    boite = boite_de(page)
    champ = boite.locator("input")
    refus = boite.locator(".filaire-refus")
    expect(boite.locator("p")).to_have_text("Nom ?")
    assert boite.locator("button").all_inner_texts() == ["Valider"]
    page.keyboard.press("Escape")
    expect(boite.locator("p")).to_have_text("Nom ?")
    champ.fill("Zoé")
    page.keyboard.press("Enter")
    expect(boite.locator("p")).to_have_text("Tension ?")
    champ.fill("beaucoup")
    page.keyboard.press("Enter")
    expect(refus).to_have_text("Un nombre est attendu, par exemple 12 ou 3,5.")
    expect(boite.locator("p")).to_have_text("Tension ?")
    champ.fill("3,5")
    page.keyboard.press("Enter")
    expect(boite.locator("p")).to_have_text("Voies ?")
    expect(refus).to_have_text("")
    champ.fill("1.5")
    boite.get_by_role("button", name="Valider").click()
    expect(refus).to_have_text("Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.")
    champ.fill("0x10")
    page.keyboard.press("Enter")
    expect(boite.locator("p")).to_have_text("Prêt ?")
    assert boite.locator("button").all_inner_texts() == ["Non", "Oui"]
    boite.get_by_role("button", name="Oui").click()
    expect(boite.locator("p")).to_have_text("Entrée pour finir")
    boite.get_by_role("button", name="Continuer").click()
    assert page.evaluate("filaire.finished") == {"code": 0, "error": ""}
    assert page.evaluate("[filaire.get('nom'), filaire.get('tension'), filaire.get('voies'), filaire.get('prêt')]") == ["Zoé", 3.5, 16, True]
    ferme(page)
    assert i.sortie() == 0


def test_l_erreur_que_rien_n_attrape(programmes, fenetre):
    """Une erreur que rien n'attrape arrête le diagramme : la page la montre en bas de sa fenêtre, « finished » la donne avec
    son code, et la fenêtre reste, même réglée pour se fermer à la fin. Les indicateurs gardent ce que le diagramme avait
    écrit ; le programme finit quand on ferme la fenêtre, sur le code de l'erreur."""
    i, page, _ = fenetre(programmes["Sonde"])
    fin = page.evaluate("filaire.finished")
    assert fin["code"] == 1 and re.fullmatch(r"Erreur 7 : la sonde ne répond pas \(.*Main.*\)", fin["error"]), fin
    expect(etat_de(page)).to_have_text("Le programme s'est arrêté sur une erreur.\n" + fin["error"], use_inner_text=True)
    expect(etat_de(page)).to_have_class(re.compile(r"\berreur\b"))
    assert page.evaluate("filaire.get('n')") == 1 and i.tourne(0.5)     # la fenêtre ne se ferme pas d'elle-même
    ferme(page)
    assert i.sortie() == 1


def test_le_programme_s_en_va(programmes, fenetre):
    """Le programme s'arrête sans prévenir (tué, planté) : la page, qui n'a plus de réponse, le dit et ne demande plus rien ;
    un réglage est rompu en disant pourquoi."""
    i, page, _ = fenetre(programmes["Compteur"])
    page.evaluate("essai.jusqua('tours', (v) => v >= 3)")
    i.tue()
    expect(etat_de(page)).to_have_text("Le programme s'est arrêté. Vous pouvez fermer cette fenêtre.", timeout=15000)
    assert page.evaluate("essai.refus(() => filaire.set('gain', 1))") == "filaire : le programme ne répond plus"
    assert page.evaluate("essai.refus(() => filaire.set('seuil', 1))") == "filaire : le programme ne répond plus"


def test_une_page_que_le_programme_ne_connait_pas(programmes, fenetre, browser):  # noqa: F811
    """Une page ouverte sans le jeton que le programme donne dans son adresse : « pret » est rompue, et la page dit pourquoi
    en bas de sa fenêtre. De même une page qui charge filaire.js sans être servie par un programme (ouverte depuis le
    dossier de la vue, par un autre serveur) : elle n'a pas de vue.json."""
    i, page, problemes = fenetre(programmes["Compteur"], jeton="0" * 32)
    refus = "filaire : le programme refuse le jeton de cette page : ouvrez-la par l'adresse qu'il donne"
    expect(etat_de(page)).to_have_text(refus)
    expect(etat_de(page)).to_have_class(re.compile(r"\berreur\b"))
    assert page.evaluate("essai.refus(() => filaire.ready)") == refus and page.evaluate("essai.refus(() => filaire.set('gain', 1))") == refus
    assert refus in problemes and i.tourne(0.3)                          # dit aussi dans la console de la page ; le programme attend toujours la sienne
    problemes[:] = [p for p in problemes if p != refus]
    # Servie par un autre que le programme.
    with open(os.path.join(ROOT, "web", "js", "filaire.js"), "rb") as f:
        script = f.read()
    ailleurs = browser.new_context()
    try:
        page = ailleurs.new_page()
        dits = []
        page.on("console", lambda m: dits.append(m.text) if m.type == "error" else None)

        def sert(route):
            chemin = route.request.url.split("/", 3)[3].split("?")[0]
            if chemin == "":
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE_COMPTEUR)
            elif chemin == "filaire.js":
                route.fulfill(status=200, content_type="text/javascript; charset=utf-8", body=script)
            else:
                route.fulfill(status=404, content_type="text/plain", body="absent")

        page.route("http://vue.invalid/**", sert)
        page.goto("http://vue.invalid/")
        seule = "filaire : vue.json ne se lit pas : cette page n'est pas servie par le programme dont elle est l'IHM"
        expect(etat_de(page)).to_have_text(seule)
        assert seule in dits and page.evaluate("typeof filaire.get") == "function" and page.evaluate("filaire.get('tours')") is None
    finally:
        ailleurs.close()


# --- la fenêtre ----------------------------------------------------------------------------------------------------------------

def icones(page):
    """Les icônes que la page nomme, dans l'ordre : le début de leur adresse."""
    return page.evaluate("[...document.querySelectorAll('link[rel~=\"icon\"]')].map((e) => e.getAttribute('href').slice(0, 19))")


def test_la_fenetre_son_titre_son_icone_sa_taille(programmes, fenetre):
    """Une page sans titre prend celui de la fenêtre de la vue ; une page qui a le sien le garde. L'icône : celle que la
    page nomme ; à défaut le favicon.ico de la vue ; à défaut celle de Filaire — jamais une demande que le programme ne
    saurait servir. La fenêtre est mise à la taille que la vue lui donne, sauf si elle s'ouvre agrandie : la page déferait
    l'agrandissement. La page de la vue, quel que soit son nom, est servie à « / »."""
    i, page, _ = fenetre(programmes["Nue"], largeur=640, hauteur=400, script=TAILLE)
    assert page.evaluate("filaire.ready.then(() => [document.title, filaire.window, document.body.innerText.trim()])") == [
        "Fenêtre d'essai", {"name": "", "title": "Fenêtre d'essai", "width": 500, "height": 380}, "nue"]
    assert icones(page) == ["favicon.ico"]
    # La fenêtre : ce qu'il lui manque pour que la page ait 500 × 380.
    assert page.evaluate("[window.taille[0] - window.outerWidth, window.taille[1] - window.outerHeight]") == [500 - 640, 380 - 400]
    ferme(page)
    assert i.sortie() == 0
    # Une page qui a son titre, sans icône : celle de Filaire.
    i, page, _ = fenetre(programmes["Compteur"], script=TAILLE)
    assert page.evaluate("filaire.ready.then(() => [document.title, window.taille === undefined])") == ["Essai", True]       # déjà à sa taille
    assert icones(page) == ["data:image/svg+xml,"]
    ferme(page)
    assert i.sortie() == 0
    # Une page qui nomme son icône : la sienne vaut, même si la vue a un favicon.ico.
    demandes_ = []
    i, page, _ = fenetre(programmes["Icone"], avant=lambda p: p.on("request", lambda r: demandes_.append(r.url.split("/", 3)[3].split("?")[0])))
    page.evaluate("filaire.ready")
    assert icones(page) == ["data:image/svg+xml,", "point.png"]
    assert "favicon.ico" not in demandes_, demandes_
    ferme(page)
    assert i.sortie() == 0
    # Une vue qui s'ouvre agrandie (« start » : « maximized ») : sa fenêtre n'a pas la taille de la vue, et la garde.
    i, page, _ = fenetre(programmes["Boutons"], largeur=900, hauteur=600, script=TAILLE)
    assert page.evaluate("filaire.ready.then(() => [filaire.window.width, filaire.window.height, window.taille === undefined])") == [640, 480, True]
    ferme(page)
    assert i.sortie() == 0


# Les noms d'avant, en français, et les nouveaux (web/js/weblang.js, BEFORE).
FONCTIONS = {"lire": "get", "ecouter": "listen", "ecrire": "set", "appuyer": "press", "tenir": "hold", "relacher": "release", "suivre": "follow", "afficher": "showScreen",
             "ouvrir": "open", "fermer": "close"}


def test_les_noms_d_avant(programmes, fenetre):
    """« filaire » avait des noms français : une page écrite avec eux marche comme avant. Chaque fonction est la même sous ses deux noms ;
    ce qui rend un objet le rend avec ses clés d'avant : la fenêtre, les variables, la fin du diagramme."""
    i, page, _ = fenetre(programmes["Compteur"], "--gain=3")
    assert page.evaluate("filaire.pret.then((rendu) => [rendu === filaire, filaire.pret === filaire.ready, filaire.projet])") == [True, True, "Compteur"]
    assert page.evaluate("(noms) => Object.entries(noms).filter(([avant, nom]) => typeof filaire[nom] !== 'function' || filaire[avant] !== filaire[nom])", FONCTIONS) == []
    assert page.evaluate("[filaire.fenetre, filaire.ecrans, filaire.ecran, filaire.fenetres]") == [{"nom": "", "titre": "Compteur web", "largeur": 500, "hauteur": 380}, [], "", []]
    assert page.evaluate("[filaire.window, filaire.screens, filaire.screen, filaire.windows]") == [{"name": "", "title": "Compteur web", "width": 500, "height": 380}, [], "", []]
    assert page.evaluate("filaire.variables.map((v) => [v.nom === v.name, v.role === (v.control ? 'commande' : 'indicateur')])") == [[True, True]] * 8
    lu = page.evaluate("""async () => {
        const [vus, connu] = [[], filaire.lire('tours') ?? 0];          // le diagramme tourne déjà
        const arret = filaire.ecouter('tours', (v) => vus.push(v));
        await filaire.ecrire('gain', 0.5);
        await essai.jusqua('tours', (v) => v >= connu + 5);
        arret();
        await filaire.appuyer('arrêter');
        return { gain: filaire.lire('gain'), croit: vus.length > 1 && vus.every((v, k) => !k || v > vus[k - 1]), fin: await filaire.fini, fini: await filaire.finished };
    }""")
    assert lu == {"gain": 0.5, "croit": True, "fin": {"code": 0, "erreur": ""}, "fini": {"code": 0, "error": ""}}
    ferme(page)
    assert i.sortie() == 0


def test_une_autre_page_de_la_vue(programmes, fenetre):
    """Une vue peut avoir plusieurs pages : un lien mène de l'une à l'autre dans la même fenêtre. La première dit au revoir,
    la seconde se présente avec le jeton que la fenêtre a gardé : le programme n'y voit pas une fenêtre fermée, et la
    seconde page lit ses variables."""
    i, page, _ = fenetre(programmes["Compteur"], env={"FILAIRE_IHM_GRACE_MS": "5000"})
    expect(page.locator("#tours")).not_to_have_text("")
    page.locator("#suite").click()
    expect(page).to_have_title("La suite")
    assert "t=" not in page.url                                           # l'adresse du lien ne porte pas le jeton
    avant = page.evaluate("filaire.ready.then(() => filaire.get('tours'))")
    assert page.evaluate("([avant]) => essai.jusqua('tours', (v) => v >= avant + 5)", [avant]) >= avant + 5
    assert i.tourne(0.2)
    ferme(page)
    assert i.sortie() == 0 and len(i.sorties) == 3


# --- la page de départ, l'exemple --------------------------------------------------------------------------------------------------

def ligne(page, nom):
    """La ligne d'une variable, sur la page de départ."""
    return page.locator(".row").filter(has=page.locator(".name", has_text=re.compile("^" + re.escape(nom) + " ")))


def test_la_page_de_depart(programmes, fenetre):
    """La page de départ que l'outil donne à qui choisit d'écrire sa page montre les variables liées : les commandes, que
    l'on règle, et les indicateurs, qui suivent. Sous le nom du projet, que prend aussi la fenêtre. Ce que le programme refuse est dit sous
    le champ ; la fin du diagramme, en bas de la page."""
    i, page, _ = fenetre(programmes["Depart"], "--gain=3", largeur=640, hauteur=480)
    expect(page.locator("#title")).to_have_text("Depart")
    expect(page).to_have_title("Depart")
    assert page.locator("#controls .name").all_inner_texts() == ["gain f64", "arrêter bool", "pas i32", "total i32"]
    assert page.locator("#indicators .name").all_inner_texts() == ["produit f64", "tours i32"]
    expect(ligne(page, "tours").locator("output")).not_to_have_text(re.compile("^[0-3]?$"))
    assert ligne(page, "gain").locator("input").input_value() == "3"
    champ = ligne(page, "gain").locator("input")
    champ.fill("0.5")
    champ.press("Enter")
    page.wait_for_function("filaire.get('produit') > 0 && filaire.get('produit') < filaire.get('tours')")
    pas = ligne(page, "pas").locator("input")
    pas.fill("2.5")
    pas.press("Enter")
    expect(ligne(page, "pas").locator(".refusal")).to_have_text("filaire : « pas » : un entier est attendu")
    pas.fill("4")
    pas.press("Enter")
    expect(ligne(page, "pas").locator(".refusal")).to_have_text("")
    expect(page.locator("#end")).to_be_hidden()
    ligne(page, "arrêter").locator("input").check()
    expect(page.locator("#end")).to_have_text("Le programme a fini.")
    ferme(page)
    assert i.sortie() == 0


def test_l_exemple_dans_sa_fenetre(programmes, fenetre):
    """DemoVueWeb, joué comme on s'en sert : la boîte demande l'opérateur ; la glissière règle la consigne, que la tension
    suit ; la tolérance refuse ce qui n'est pas un nombre, et le voyant dit si la tension y tient ; « Relever » ajoute une
    ligne aux relevés ; la courbe se trace, et montre la valeur sous le pointeur ; « Arrêter » finit l'essai : le message
    de fin, puis la fenêtre se ferme."""
    i, page, _ = fenetre(programmes["DemoVueWeb"], largeur=820, hauteur=500)
    boite = boite_de(page)
    expect(boite.locator("h3")).to_have_text("Banc de mesure")
    expect(boite.locator("p")).to_have_text("Nom de l'opérateur")
    assert boite.locator("input").input_value() == "anonyme"
    boite.locator("input").fill("Zoé")
    page.keyboard.press("Enter")
    expect(page.locator("#operateur")).to_have_text("Zoé")
    expect(page).to_have_title("Banc de mesure")
    page.locator("#consigne").fill("7.5")
    expect(page.locator("#consigne-lue")).to_have_text("7,50 V")
    page.wait_for_function("Math.abs(filaire.get('tension') - 7.5) <= 0.1501")
    tolerance = page.locator("#tolerance")
    tolerance.fill("abc")
    tolerance.press("Enter")
    expect(page.locator("#tolerance-refus")).to_have_text("filaire : « tolérance » : un nombre est attendu")
    tolerance.fill("0,5")
    tolerance.press("Enter")
    expect(page.locator("#tolerance-refus")).to_have_text("")
    expect(page.locator("#voyant-texte")).to_have_text("dans la tolérance")
    for n in (1, 2, 3):
        page.locator("#relever").click()
        expect(page.locator("#releves li")).to_have_count(n)
    # La courbe : tracée, et la valeur sous le pointeur dans sa bulle.
    page.wait_for_function("filaire.get('tours') >= 40")
    trace = page.locator("#trace").bounding_box()
    page.mouse.move(trace["x"] + trace["width"] * 0.55, trace["y"] + trace["height"] * 0.5)
    expect(page.locator("#bulle")).to_be_visible()
    expect(page.locator("#bulle-valeur")).to_have_text(re.compile(r"^\d,\d{3} V$"))
    expect(page.locator("#bulle-instant")).to_have_text(re.compile(r"^à \d+,\d s$"))
    assert page.evaluate("""() => {
        const c = document.getElementById('courbe');
        const points = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
        let bleus = 0;
        for (let k = 0; k < points.length; k += 4) if (points[k] === 0x25 && points[k + 1] === 0x7d && points[k + 2] === 0xe0) bleus++;
        return bleus > 50;
    }""")
    expect(page.locator("#ecart")).to_have_text(re.compile(r"^[+−]\d,\d{3}$"))                # l'écart à la consigne, avec son signe
    expect(page.locator("#tours")).to_have_text(re.compile(r"^\d{2,}$"))
    page.locator("#arreter").click()
    expect(boite.locator("p")).to_have_text("Essai terminé : 3 relevé(s), opérateur « Zoé ».")
    page.keyboard.press("Enter")
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    ferme(page)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Zoé", i.sorties


# --- une vraie fenêtre ---------------------------------------------------------------------------------------------------------

def test_le_programme_ouvre_la_fenetre_de_sa_vue(programmes, tmp_path, browser):  # noqa: F811
    """Le programme lance lui-même Chromium (sans écran, ici), en fenêtre d'application sur la page de sa vue, avec un
    profil à lui : la page se présente, le diagramme part, la fenêtre a le titre et la taille que dit le modèle de la vue.
    On ferme la fenêtre : la commande d'arrêt passe à vrai, le programme écrit ses sorties et finit. Une vue réglée pour se
    fermer à la fin du diagramme : sa fenêtre se ferme d'elle-même, et le programme finit avec elle, sans attendre les
    trois secondes au bout desquelles il arrêterait le navigateur."""
    sorte = browser.browser_type
    chromium = chromium_des_essais() or sorte.executable_path
    profil = str(tmp_path / "profil")
    port = port_libre()
    env = dict(os.environ, FILAIRE_IHM_BROWSER=chromium, FILAIRE_IHM_PROFILE=profil, FILAIRE_IHM_FLAGS=f"--headless=new --no-sandbox --remote-debugging-port={port}",
               FILAIRE_IHM_GONE_MS="1500", FILAIRE_IHM_HANDOFF_MS="500", FILAIRE_IHM_GRACE_MS="400")
    p = subprocess.Popen([programmes["Nue"]], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    try:
        navigateur = None
        limite = time.time() + 30
        while navigateur is None and time.time() < limite:
            try:
                navigateur = sorte.connect_over_cdp(f"http://127.0.0.1:{port}")
            except Exception:
                time.sleep(0.2)
        assert navigateur is not None and p.poll() is None
        pages = [pg for c in navigateur.contexts for pg in c.pages]
        assert len(pages) == 1 and re.fullmatch(r"http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32}", pages[0].url), [pg.url for pg in pages]
        page = pages[0]
        expect(page).to_have_title("Fenêtre d'essai")
        page.wait_for_function("window.filaire && filaire.get('tours') > 3")
        assert page.evaluate("[innerWidth, innerHeight, history.length, document.body.innerText.trim()]") == [500, 380, 1, "nue"]
        assert os.path.isfile(os.path.join(profil, "First Run"))
        page.close(run_before_unload=True)
        assert p.wait(20) == 0
        sortie = p.stdout.read().splitlines()
        assert len(sortie) == 3 and sortie[1].startswith("tours = "), sortie
    finally:
        if p.poll() is None:
            p.kill()
        subprocess.run(["pkill", "-9", "-f", profil], check=False)
    # « end » : « close ». Le diagramme finit au premier tour ; la page ferme sa fenêtre, et le programme finit avec elle.
    profil = str(tmp_path / "profil_fin")
    env = dict(os.environ, FILAIRE_IHM_BROWSER=chromium, FILAIRE_IHM_PROFILE=profil, FILAIRE_IHM_FLAGS="--headless=new --no-sandbox", FILAIRE_IHM_GRACE_MS="400")
    debut = time.time()
    r = subprocess.run([programmes["Boutons"], "--arreter=true"], capture_output=True, text=True, timeout=60, env=env)
    duree = time.time() - debut
    subprocess.run(["pkill", "-9", "-f", profil], check=False)
    assert r.returncode == 0 and r.stdout.splitlines() == ["appuis = 0", "tours = 1"] and duree < 3.5, (r.returncode, r.stdout, r.stderr, duree)


# --- dans l'éditeur ------------------------------------------------------------------------------------------------------------

@pytest.fixture
def atelier(browser, tmp_path):  # noqa: F811
    """(serveur, page, ce que l'explorateur de fichiers a été prié d'ouvrir) : l'éditeur sur un workspace neuf, avec ses
    exemples ; échoue si la page a journalisé une erreur."""
    note = tmp_path / "ouvert.txt"
    ouvreur = tmp_path / "ouvre.sh"
    ouvreur.write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> "{note}"\n')
    ouvreur.chmod(0o755)
    with Server(opener=str(ouvreur)) as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page, note
        page.close()
        assert not problemes, f"erreurs dans la console du navigateur : {problemes}"


def ligne_du_projet(page, projet_):
    return page.locator(f'.tree-row.project[data-project="{projet_}"]')


def menu_ihm(page, projet_):
    """Ouvre « IHM du programme » dans le menu du projet : rend ses lignes, et celles qui ne se choisissent pas."""
    ligne_du_projet(page, projet_).click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="IHM du programme").click()
    lignes = page.locator(".menu.sub .menu-item")
    expect(lignes).to_have_count(5)
    return lignes.all_inner_texts(), lignes.evaluate_all("(els) => els.filter((e) => e.disabled).map((e) => e.innerText)")


def choisit_ihm(page, projet_, libelle):
    menu_ihm(page, projet_)
    page.locator(".menu.sub").get_by_role("menuitem", name=re.compile("^(✓ )?" + re.escape(libelle) + "$")).click()
    expect(page.locator(".menu")).to_have_count(0)


def manifeste(srv, projet_):
    with open(os.path.join(srv.workspace, projet_, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def ihm_du_vi(srv, projet_):
    with open(os.path.join(srv.workspace, projet_, "Main.vi.json"), encoding="utf-8") as f:
        return json.load(f).get("panel", {}).get("ihm")


def ihm_dite(srv, projet_):
    """Ce que l'état du workspace dit de l'IHM du projet."""
    return next(p["ihm"] for p in srv.get("/api/state")[1]["projects"] if p["name"] == projet_)


def test_l_ihm_du_programme_dans_le_menu_du_projet(atelier):
    """Le menu d'un projet dit l'IHM de son programme et la change : aucune, la face-avant du VI principal, une vue web.
    « IHM » crée la vue la première fois — une vue dessinée, encore vide —, dit où elle se dessine et ouvre son
    onglet ; « Dessiner la vue web » l'ouvre aussi, « Ouvrir le dossier de la vue web » montre son dossier. Revenir à la
    face-avant ou à « Aucune » retire la vue du project.json, pas du disque, et ferme son onglet. Le VI principal, ouvert
    dans l'éditeur, suit : il est enregistré avec ce que le menu a choisi. Une vue qui ne va pas se lit dans l'onglet
    « Erreurs »."""
    srv, page, note = atelier
    AUCUNE, FACE, WEB, DESSINER, DOSSIER = "Aucune", "Face avant du VI principal", "IHM du projet", "Dessiner l'IHM", "Ouvrir le dossier de l'IHM"
    onglet = page.locator('.tab[title="DemoBoucles / IHM"]')
    assert menu_ihm(page, "DemoIHM") == ([AUCUNE, "✓ " + FACE, WEB, DESSINER, DOSSIER], [DESSINER, DOSSIER])
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    assert menu_ihm(page, "DemoVueWeb") == ([AUCUNE, FACE, "✓ " + WEB, DESSINER, DOSSIER], [])
    page.locator(".menu.sub .menu-item", has_text=DOSSIER).click()
    dossier = os.path.join(srv.workspace, "DemoVueWeb", "ihm", "principale")
    expect(page.locator(".menu")).to_have_count(0)
    limite = time.time() + 10                                           # l'explorateur est un autre programme : sa trace arrive quand il a tourné
    while not note.exists() and time.time() < limite:
        time.sleep(0.05)
    assert note.read_text().splitlines() == [dossier]
    # Un projet sans IHM choisit une vue web : elle est créée, vide, et son onglet s'ouvre.
    assert menu_ihm(page, "DemoBoucles") == (["✓ " + AUCUNE, FACE, WEB, DESSINER, DOSSIER], [DESSINER, DOSSIER])
    page.get_by_role("menuitem", name=WEB, exact=True).click()
    expect(page.locator(".toast")).to_have_text("L'IHM du projet est créée dans ihm/principale. Elle se dessine dans l'onglet « IHM », sous le projet : posez-y des éléments, "
                                                "liés aux variables du VI principal.")
    expect(onglet).to_have_class(re.compile(r"\bactive\b"))
    expect(page.locator(".vd-empty")).to_contain_text("La vue est vide.")
    d = os.path.join(srv.workspace, "DemoBoucles")
    assert manifeste(srv, "DemoBoucles")["ihm"] == {"kind": "web", "view": "principale"} and manifeste(srv, "DemoBoucles")["format"] == 2
    assert os.listdir(os.path.join(d, "ihm", "principale")) == ["vue.ihm.json"] and ihm_dite(srv, "DemoBoucles") == "web"
    assert menu_ihm(page, "DemoBoucles") == ([AUCUNE, FACE, "✓ " + WEB, DESSINER, DOSSIER], [])
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    # La face-avant : la clé quitte project.json, le VI principal se dit l'IHM du programme ; la vue reste sur le disque, et
    # son onglet, qui n'a plus rien à dessiner, se ferme.
    choisit_ihm(page, "DemoBoucles", FACE)
    expect(onglet).to_have_count(0)
    expect(page.locator(".toast", has_text="L'IHM du projet")).to_have_count(1)                # rien de neuf n'est annoncé
    assert menu_ihm(page, "DemoBoucles") == ([AUCUNE, "✓ " + FACE, WEB, DESSINER, DOSSIER], [DESSINER, DOSSIER])
    page.keyboard.press("Escape")
    assert "ihm" not in manifeste(srv, "DemoBoucles") and manifeste(srv, "DemoBoucles")["format"] == 1 and ihm_du_vi(srv, "DemoBoucles")["on"] is True
    assert os.path.exists(os.path.join(d, "ihm", "principale", "vue.ihm.json")) and ihm_dite(srv, "DemoBoucles") == "panel"
    choisit_ihm(page, "DemoBoucles", AUCUNE)
    assert menu_ihm(page, "DemoBoucles") == (["✓ " + AUCUNE, FACE, WEB, DESSINER, DOSSIER], [DESSINER, DOSSIER])
    page.keyboard.press("Escape")
    assert ihm_du_vi(srv, "DemoBoucles")["on"] is False and ihm_dite(srv, "DemoBoucles") == "none"
    # Le VI principal est ouvert : sa face-avant suit ce que le menu choisit, et il est enregistré.
    open_vi(page, "Main", project="DemoBoucles")
    face(page)
    expect(page.locator("#face-ihm")).not_to_be_checked()
    choisit_ihm(page, "DemoBoucles", FACE)
    expect(page.locator("#face-ihm")).to_be_checked()
    expect(page.locator("#face-zone")).to_have_count(1)
    expect(page.locator(".tab.active")).not_to_have_class(re.compile(r"\bdirty\b"))
    assert ihm_du_vi(srv, "DemoBoucles")["on"] is True
    # Revenir à la vue web : elle est retrouvée telle quelle, sans rien recréer, et son onglet s'ouvre ; la face-avant n'est
    # plus l'IHM.
    choisit_ihm(page, "DemoBoucles", WEB)
    expect(onglet).to_have_class(re.compile(r"\bactive\b"))
    page.locator('.tab[title="DemoBoucles / Main"]').click()
    expect(page.locator("#face-ihm")).not_to_be_checked()
    expect(page.locator("#face-zone")).to_have_count(0)
    assert manifeste(srv, "DemoBoucles")["ihm"] == {"kind": "web", "view": "principale"} and ihm_dite(srv, "DemoBoucles") == "web"
    # « Dessiner la vue web » : son onglet.
    menu_ihm(page, "DemoBoucles")
    page.locator(".menu.sub .menu-item", has_text=DESSINER).click()
    expect(onglet).to_have_class(re.compile(r"\bactive\b"))
    # Ce qui ne va pas dans la vue se lit dans l'onglet « Erreurs » : ici, son modèle, changé sur le disque, montre une
    # variable que le VI n'a pas. Choisir à nouveau la vue web ne recrée rien — son modèle est là —, et le projet est vérifié.
    expect(page.locator("#err-count")).to_be_hidden()
    modele = {"format": 2, "items": [{"id": "v", "kind": "field", "var": "vitesse", "x": 20, "y": 20}]}
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), "w", encoding="utf-8") as f:
        json.dump(modele, f)
    choisit_ihm(page, "DemoBoucles", WEB)
    expect(page.locator("#err-count")).to_have_text("1")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg")).to_have_text("L'IHM « principale » : l'élément « v » (un champ) montre « vitesse » : le VI principal « Main » n'a pas de variable "
                                                               "« vitesse » (ni de ce nom, ni de cet identifiant).")
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
        assert json.load(f) == modele
    # Un clic sur l'erreur : l'onglet de la vue, relue, et l'élément qu'elle nomme y est choisi.
    page.locator(".diag.error").click()
    expect(page.locator('.vd-sheet .vue-item.selected[data-key="v"]')).to_have_count(1)


def test_la_case_de_la_face_avant(atelier):
    """Dans un projet qui a choisi sa vue web, la face-avant du VI principal reste pour le labo : sa case « IHM du
    programme » n'est pas cochée, et sa fiche dit pourquoi. La cocher, c'est choisir à nouveau la face-avant : project.json
    ne nomme plus la vue, qui reste dans son dossier, et le menu du projet le montre."""
    srv, page, _ = atelier
    open_vi(page, "Main", project="DemoVueWeb")
    face(page)
    case = page.locator("#face-ihm")
    expect(case).not_to_be_checked()
    expect(page.locator("#face-zone")).to_have_count(0)
    expect(page.locator('#inspector [data-key="ihm-on"]')).not_to_be_checked()
    expect(page.locator('#inspector [data-key="ihm-hint"]')).to_have_text("Le programme ouvre l'IHM du projet")
    expect(page.locator('#inspector [data-key="ihm-hint"]')).to_have_attribute(
        "title", "Le projet a son IHM à lui : cette face-avant reste pour le labo. Cochée, c'est de nouveau elle que le programme ouvre, et l'IHM du projet reste dans son dossier.")
    case.check()
    expect(page.locator("#face-zone")).to_have_count(1)
    expect(page.locator('#inspector [data-key="ihm-on"]')).to_be_checked()
    expect(page.locator('#inspector [data-key="ihm-hint"]')).to_have_text("Dans sa fenêtre, sans console")
    expect(page.locator(".tab.active")).not_to_have_class(re.compile(r"\bdirty\b"))
    assert "ihm" not in manifeste(srv, "DemoVueWeb") and ihm_du_vi(srv, "DemoVueWeb")["on"] is True and ihm_dite(srv, "DemoVueWeb") == "panel"
    assert os.path.exists(os.path.join(srv.workspace, "DemoVueWeb", "ihm", "principale", "banc.js"))
    assert menu_ihm(page, "DemoVueWeb")[0][1] == "✓ Face avant du VI principal"
    page.keyboard.press("Escape")
    # Décochée : plus d'IHM, comme pour tout projet.
    case.uncheck()
    expect(page.locator("#face-zone")).to_have_count(0)
    assert menu_ihm(page, "DemoVueWeb")[0][0] == "✓ Aucune"
    page.keyboard.press("Escape")


def test_nouveau_projet_avec_sa_vue_web(atelier):
    """La boîte « Nouveau projet » demande l'IHM du programme — aucune d'office — et dit ce que chacune donne. Avec « Vue
    web », le projet naît avec sa vue, dessinée et encore vide, et une ligne « IHM » dans l'arbre ; F5 compile le
    programme, qui ouvre sa fenêtre (ici, il écrit son adresse) : la vue s'y dessine, vide, et le programme finit quand
    on la ferme."""
    srv, page, _ = atelier
    page.locator("#btn-new-project").click()
    choix = page.locator('.dialog [data-key="np-ihm"]')
    assert choix.locator("option").all_inner_texts() == ["Aucune", "Face avant du VI principal", "IHM du projet"] and choix.input_value() == "none"
    page.get_by_role("button", name="Explication : IHM du programme").click()
    expect(page.locator(".ask-bubble > p")).to_have_text(
        "Aucune : le programme parle dans la console. Face avant du VI principal : le programme ouvre la face-avant de son VI principal dans "
        "une fenêtre à lui. IHM du projet : le programme ouvre dans sa fenêtre une IHM à lui, liée aux variables de son VI principal. Elle se "
        "dessine dans l'éditeur : « IHM », sous le projet.")
    page.keyboard.press("Escape")
    choix.select_option("web")
    page.locator(".dialog button[type=submit]").click()                 # sans nom
    expect(page.locator(".dialog .field-error")).not_to_have_text("")
    page.locator('.dialog [data-key="np-name"]').fill("DemoIHM")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog .field-error")).to_have_text("Un projet porte déjà ce nom.")
    page.locator('.dialog [data-key="np-name"]').fill("Atelier")
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Atelier / Main")
    expect(page.locator(".toast")).to_contain_text("L'IHM du projet est créée dans ihm/principale")
    assert manifeste(srv, "Atelier") == {"format": 2, "name": "Atelier", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert os.listdir(os.path.join(srv.workspace, "Atelier", "ihm", "principale")) == ["vue.ihm.json"]
    expect(page.locator('.tree-row.view[data-project="Atelier"]')).to_have_text(re.compile("IHM"))
    assert menu_ihm(page, "Atelier")[0][2] == "✓ IHM du projet"
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    assert srv.post("/api/check", {"project": "Atelier", "overrides": {}})[1]["diagnostics"] == []     # la vue de départ, vide : rien à redire
    expect(page.locator("#err-count")).to_be_hidden()
    # F5 : le programme sert la page qui dessine sa vue.
    page.keyboard.press("F5")
    sortie = page.locator("#console-out")
    expect(sortie).to_contain_text("IHM : http://127.0.0.1:", timeout=120000)
    expect(sortie).to_contain_text("fl_ihm_page.cpp")
    adresse = re.search(r"IHM : (http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32})", sortie.inner_text()).group(1)
    fenetre_ = page.context.browser.new_context(viewport={"width": 640, "height": 480}).new_page()
    fenetre_.goto(adresse)
    expect(fenetre_).to_have_title("Atelier — terminé")                         # un VI vide : le diagramme finit aussitôt
    expect(fenetre_.locator("#filaire-etat")).to_have_text("Programme terminé")
    assert fenetre_.evaluate("[!!document.getElementById('filaire-feuille'), document.querySelectorAll('.vue-item').length, document.body.classList.contains('ended')]") == [True, 0, True]
    fenetre_.close(run_before_unload=True)
    expect(sortie).to_contain_text("Programme terminé", timeout=30000)
    fenetre_.context.close()
    # Un projet créé avec la face-avant : son VI principal le dit.
    page.locator("#btn-new-project").click()
    page.locator('.dialog [data-key="np-name"]').fill("Pupitre")
    page.locator('.dialog [data-key="np-ihm"]').select_option("panel")
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / Main")
    assert "ihm" not in manifeste(srv, "Pupitre") and ihm_du_vi(srv, "Pupitre")["on"] is True and not os.path.exists(os.path.join(srv.workspace, "Pupitre", "ihm"))
    face(page)
    expect(page.locator("#face-ihm")).to_be_checked()


def test_l_aide_dit_la_vue_web(atelier):
    """L'aide a son sujet « Dessiner l'IHM » : choisir l'IHM, le dossier de la vue et son modèle, ce que filaire.js donne à la
    page."""
    _, page, _ = atelier
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator('.help-topic[data-topic="vueweb"]').click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("« IHM du programme »", "ihm/principale", "vue.ihm.json", "filaire.js", "filaire.listen", "filaire.set", "filaire.press", "filaire.follow", "f(valeur, instant, rang)",
                  "--sans-ihm", "DemoVueWeb"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
