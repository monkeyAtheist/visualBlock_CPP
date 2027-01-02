"""Les traits, les formes et les cadres de la fenêtre de bureau d'une vue (après la 0.62). Un programme compilé une fois, joué
sur un écran virtuel par le pilote de la fenêtre (tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit ce qu'il
faut pour cela).

La fenêtre refait ce que la page d'une vue web confie au navigateur (web/js/decor.js) : des coins arrondis, des facettes, un
dégradé, une ombre, des tirets. Ici, les deux dessinent les mêmes planches, et leurs images se comparent élément par élément,
dans les deux thèmes, à l'échelle un et au double. Puis ce qu'une image ne dit pas : la taille d'office d'un trait, un réglage
que le diagramme écrit pendant que le programme tourne, la souris qui passe au travers — sauf où un clic est attendu —, une
autre fenêtre du programme, une épaisseur qui tombe sur des pixels entiers à toute échelle.

Le modèle et la vérification : tests/test_decors.py ; la page d'un programme et les deux éditeurs : tests/test_ui_decors.py.

    python3 -m pytest tests/test_vue_bureau_decors.py
"""
import json
import mimetypes
import os
import re
import subprocess
import types

import pytest

from harness import ROOT, chromium_des_essais
from test_core import node, wire
from test_face_avant import projet
from test_globales_ihm import globales
from test_proprietes import prop
from test_rappels import GLOBALES, noter
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_bureau import a_l_ecran, au_point, compte, construit, couleur_css, ecran_virtuel, joue, palettes_de_l_editeur, poste  # noqa: F401 (poste : pris par son nom)
from test_vue_web import verifie, vue, vue_json

PIL = pytest.importorskip("PIL.Image")
L, H = 800, 540                    # la fenêtre du programme

# Ce que le diagramme écrit, tant que « écrire » est vrai : (la variable, son type), puis chaque élément et ses réglages.
ECRITS = [("figure", "string"), ("pointe", "string"), ("fond", "string"), ("bas", "string"), ("style", "string"), ("relief", "string"), ("bouts", "string"), ("sens", "string"),
          ("couleur", "string"), ("epais", "i32"), ("large", "i32")]
REGLES = {"forme": {"figure": "figure", "turn": "pointe", "fill": "fond", "fade": "bas", "dash": "style", "relief": "relief", "borderWidth": "epais", "w": "large"},
          "trait": {"way": "sens", "ends": "bouts", "dash": "style", "relief": "relief", "color": "couleur", "thick": "epais", "w": "large"},
          "cadre": {"fill": "fond", "fade": "bas", "dash": "style", "relief": "relief", "borderWidth": "epais", "w": "large"}}


def trait(ident, x, y, **reglages):
    return {"id": ident, "kind": "line", "x": x, "y": y, **reglages}


def forme(ident, x, y, w, h, **reglages):
    return {"id": ident, "kind": "shape", "x": x, "y": y, "w": w, "h": h, **reglages}


def cadre(ident, x, y, w, h, texte="", **reglages):
    return {"id": ident, "kind": "frame", "x": x, "y": y, "w": w, "h": h, "text": texte, **reglages}


# --- le programme ----------------------------------------------------------------------------------------------------------

def diagramme():
    """Une boucle de cinq millisecondes par tour, jusqu'à « arrêter » : elle traite les événements de l'IHM — un clic y appelle
    un VI de rappel —, et, tant que « écrire » est vrai, trois nœuds « Propriétés » règlent une forme, un trait et un cadre."""
    lus = [rd("r" + nom, nom, 20, 20 + 50 * k) for k, (nom, _) in enumerate(ECRITS)]
    noeuds, fils = [], []
    for k, (element, reglages) in enumerate(REGLES.items()):
        noeuds.append(prop("P" + element, 260, 20 + 260 * k, ["=" + cle for cle in reglages], {"element": element}))
        fils += [wire(100 * k + n, ("r" + nom, "out"), ("P" + element, "=" + cle)) for n, (cle, nom) in enumerate(reglages.items())]
    dedans = [rd("re", "ecrire", 40, 40), struct("C", "case", 40, 100, 560, 800, frames=[(lus + noeuds, fils), ([], [])]),
              node("t", "ihm.process", 640, 40), const("c5", "i32", 5, 640, 160), node("at", "time.wait", 760, 160), rd("ra", "arreter", 640, 260)]
    liens = [wire(1, ("re", "out"), ("C", "sel")), wire(2, ("c5", "out"), ("at", "ms")), wire(3, ("ra", "out"), ("L", "stop"))]
    variables = [var("arreter", "arrêter", "bool", "in", False), var("ecrire", "écrire", "bool", "in", False), var("bouton", "bouton", "i32", "in", 0),
                 *(var(nom, nom, sorte, "in", -1 if sorte == "i32" else "") for nom, sorte in ECRITS)]
    return [{"id": "L", "type": "while", "x": 40, "y": 40, "w": 900, "h": 960, "tunnels": [], "frames": [{"nodes": dedans, "wires": liens}]}], [], variables


# De quoi le régler, et ce que son VI de rappel note : l'ID de ce qu'on clique, et combien de clics.
REGLAGES = [{"id": "ecrire", "kind": "switch", "var": "ecrire", "x": 620, "y": 420}, {"id": "source", "kind": "text", "var": "g3", "x": 620, "y": 460, "w": 160, "hideLabel": True},
            {"id": "clics", "kind": "field", "var": "g4", "x": 620, "y": 500, "w": 160, "hideLabel": True}]
LES_TROIS = [forme("forme", 20, 20, 180, 110), trait("trait", 20, 160), cadre("cadre", 20, 220, 180, 100, "Réglages")]
# Un champ sous chacun : on y clique au travers, sauf si un clic est attendu de ce qui est devant.
A_CLIQUER = [{"id": "dessous", "kind": "field", "var": "bouton", "x": 260, "y": 20, "w": 160}, forme("muette", 250, 10, 180, 70, hollow=True),
             {"id": "dessous2", "kind": "field", "var": "bouton", "x": 460, "y": 20, "w": 160}, forme("cible", 450, 10, 180, 70, hollow=True, onClick="Noter"),
             trait("fleche", 260, 160, w=160, thick=8, ends="end", onClick="Noter"), cadre("encadre", 260, 220, 160, 90, "Groupe", relief="etched", onClick="Noter")]
# Des décors tournés, devant un fond et dans un panneau, dont chacun attend un clic (test_la_souris_sur_un_decor_tourne). La vue les a
# hors de sa fenêtre : le programme n'appelle un VI de rappel que pour les éléments avec lesquels il est compilé.
TOURNES = [{**e, "onClick": "Noter"} for e in (
    {"id": "fond", "kind": "shape", "x": 0, "y": 0, "w": 600, "h": 360, "fill": "#ffffff", "borderWidth": 0}, forme("carre", 60, 60, 100, 40, angle=60, fill="amber"), trait("barre", 220, 90, w=160, thick=14, angle=-35),
    forme("ovale", 40, 200, 140, 50, figure="ellipse", angle=20), {"id": "mot", "kind": "label", "x": 330, "y": 230, "text": "Température", "size": 22, "angle": 90, "fill": "#fff8e0"},
    {"id": "boite", "kind": "panel", "x": 440, "y": 180, "w": 140, "h": 120}, forme("losange", 30, 30, 80, 40, angle=-45, fill="green", **{"in": "boite"}))]
# Deux fenêtres de plus, l'une dans la principale, l'autre à part, et de quoi les ouvrir.
FENETRES = [{"id": nom, "kind": "popup", **parent, "at": ou, "x": 0, "y": 700 + 200 * k, "w": 250, "h": 170, "text": titre} for k, (nom, titre, parent, ou) in enumerate((
    ("dedans", "Dedans", {"parent": "!main"}, [300, 40]), ("apart", "À part", {}, [60, 60])))]
FENETRES += [{"id": "ouvre_" + nom, "kind": "goto", "to": "#" + nom, "text": "Ouvrir", "x": 620 + 90 * k, "y": 350, "w": 80} for k, nom in enumerate(("dedans", "apart"))]


def programme_des_decors(racine, nom, genre, elements=()):
    """Le projet du programme de ces essais ; genre : « web », la page d'une fenêtre d'Edge, ou « desktop »."""
    d = globales(projet(str(racine), {"Main": diagramme(), "Noter": noter()}, nom=nom), GLOBALES)
    return vue(d, {"format": 14, "window": {"title": nom, "w": L, "h": H, "stop": "arrêter", "kind": genre}, "items": [*(elements or [*LES_TROIS, *A_CLIQUER, *FENETRES, *({**e, "x": e["x"] + ("in" not in e) * 1000} for e in TOURNES)]), *REGLAGES]}, {})


@pytest.fixture(scope="module")
def decors(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Decors », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = programme_des_decors(tmp_path_factory.mktemp("decors"), "Decors", "desktop")
    assert verifie(d) == (0, [], [])
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@pytest.fixture(scope="module")
def ecran():
    """Un écran où tient une planche deux fois plus grande."""
    yield from ecran_virtuel(1600, 1400)


@pytest.fixture
def jeu(decors, ecran, tmp_path):
    """Joue un scénario dans la fenêtre de « Decors » ; elements : ce qu'elle montre à la place de sa vue. La passe dit si le
    moteur de rendu se passe de carte graphique (logiciel)."""
    passes = []

    def jouer(scenario, *args, elements=None, theme="clair", echelle=1, **autres):
        modele = {**json.loads(json.dumps(decors.vue)), **({} if elements is None else {"items": elements}), **autres}
        env = {"FILAIRE_BUREAU_CHRONO": "1", **({"FILAIRE_BUREAU_THEME": "dark"} if theme == "sombre" else {}), **({"FILAIRE_BUREAU_ECHELLE": str(echelle)} if echelle != 1 else {})}
        p = joue(ecran, tmp_path / str(len(passes)), decors.exe, scenario, *args, env=env, vue=modele)
        assert p.code == 0, p.erreurs
        p.logiciel = re.search(r"\(rendu : (\w+)\)", p.erreurs).group(1) == "software"
        passes.append(p)
        return p
    return jouer


# --- la page et la fenêtre -------------------------------------------------------------------------------------------------

# Une page qui dessine des éléments comme celle d'un programme (web/js/vue.js) : la même feuille de style, le même drawView.
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><link rel="stylesheet" href="style.css"><link rel="stylesheet" href="vue.css"></head>
<body class="filaire-vue"><div id="filaire-zone"><div class="face-sheet" id="filaire-feuille"></div></div><script type="module">
import { drawView, viewItems, wireMenu } from './js/viewsheet.js';
import { setNamedTypes } from './js/types.js';
window.dessine = (modele, theme) => {
  window.redessine = () => dessine(modele, theme);
  const { items, w, h, variables = [], types = [], values = {}, screens = [] } = modele;
  document.documentElement.dataset.theme = theme;
  setNamedTypes(() => types);
  const zone = document.getElementById('filaire-zone');
  Object.assign(zone.style, { width: w + 'px', height: h + 'px', margin: 0 });
  const fields = (nom) => types.find((t) => t.name === nom)?.fields || [];
  const zero = (t) => (t === 'bool' ? false : t === 'string' ? '' : 0);
  const feuille = document.getElementById('filaire-feuille');
  drawView(feuille, viewItems(items, variables, fields), { fields, variables, value: (it) => (it.v.id in values ? values[it.v.id] : zero(it.type)), editing: false, screens, screen: screens[0]?.id,
    browse: async () => null, disk: { list: async () => ({ ok: true, path: '/', entries: [] }) } });
  // Ce qui ne mène nulle part est grisé, l'écran montré est marqué : web/js/vue.js le fait à chaque changement d'écran.
  const mene = (vers) => screens.some((e) => e.id === vers);
  for (const b of feuille.querySelectorAll('.fd-goto')) b.disabled = !mene(b.dataset.vers);
  // De plusieurs fenêtres montrées, la dernière est devant : le titre des autres pâlit (web/js/windows.js).
  for (const b of [...feuille.querySelectorAll('.decor-popup')].slice(0, -1)) b.classList.add('fw-back');
  for (const e of items.filter((x) => x.kind === 'menu')) {
    const boite = feuille.querySelector(`[data-key="${e.id}"]`);
    wireMenu(boite, e, () => {});
    e.menus.forEach((m, k) => {
      if (!m.to) return;
      const titre = boite.querySelectorAll('.fd-menu-title')[k];
      titre.disabled = !mene(m.to);
      titre.classList.toggle('on', m.to === screens[0]?.id);
    });
  }
};
document.body.dataset.prete = '1';
</script></body></html>"""


@pytest.fixture(scope="module")
def page_qui_dessine(tmp_path_factory):
    """dessin(éléments, w, h, thème, échelle) : l'image de ce que la page dessine. Le navigateur prend les fichiers du dépôt, et a
    vraiment cette échelle : celle qu'émule Playwright arrondit autrement les traits d'un pixel et demi. modele : les variables que
    montrent les éléments, les types du projet, la valeur de chacune, les écrans de la vue. gestes : des fonctions de la page, et
    alors une image après chacune ; redessine(), dans la page, remet chaque élément comme au début."""
    playwright = pytest.importorskip("playwright.sync_api")
    dossier = tmp_path_factory.mktemp("page")

    def sert(route):
        nom = route.request.url.split("/", 3)[3].split("?")[0]
        if nom == "":
            return route.fulfill(body=PAGE, content_type="text/html; charset=utf-8")
        chemin = os.path.join(ROOT, *(["resources", "ihm.elements.json"] if nom == "api/elements" else ["web", *nom.split("/")]))
        if not os.path.isfile(chemin):
            return route.fulfill(status=404, body="")
        with open(chemin, "rb") as f:
            return route.fulfill(body=f.read(), content_type="text/javascript" if nom.endswith(".js") else mimetypes.guess_type(chemin)[0] or "application/octet-stream")

    with playwright.sync_playwright() as p:
        navigateurs = {}

        def dessin(elements, w, h, theme, echelle, gestes=None, **modele):
            if echelle not in navigateurs:
                navigateurs[echelle] = p.chromium.launch(executable_path=chromium_des_essais(), args=[f"--force-device-scale-factor={echelle}", "--window-size=1400,1400"])
            page = navigateurs[echelle].new_page(no_viewport=True)
            dites = []
            page.on("pageerror", lambda e: dites.append(str(e)))
            page.route("**/*", sert)
            page.goto("http://filaire.essai/")
            page.wait_for_selector("body[data-prete]")
            page.evaluate("([modele, theme]) => dessine(modele, theme)", [{**modele, "items": elements, "w": w, "h": h}, "dark" if theme == "sombre" else "light"])
            image = str(dossier / f"{theme}-{echelle}.png")

            def photo():
                page.evaluate("() => document.fonts.ready.then(() => new Promise((fini) => requestAnimationFrame(() => requestAnimationFrame(fini))))")
                page.screenshot(path=image, clip={"x": 0, "y": 0, "width": w, "height": h}, scale="device")
                return PIL.open(image).convert("RGB")
            photos = []
            for geste in gestes or [lambda _: None]:
                geste(page)
                photos.append(photo())
            page.close()
            assert dites == []
            return photos if gestes else photos[0]
        yield dessin
        for navigateur in navigateurs.values():
            navigateur.close()


def difference(page, fenetre, souple):
    """De combien les deux images diffèrent, point par point, sur celle de leurs couleurs qui diffère le plus. souple : un point est
    juste quand sa couleur est entre celles qui l'entourent dans l'autre image, ou aussi loin d'elles qu'elles le sont entre elles ;
    là où rien ne change dans l'une, l'autre ne peut toujours rien montrer."""
    from PIL import ImageChops, ImageFilter

    def dehors(a, b):
        """De combien chaque point de a sort de ce que b montre là, ou tout autour."""
        haut, bas = b.filter(ImageFilter.MaxFilter(3)), b.filter(ImageFilter.MinFilter(3))
        marge = ImageChops.subtract(haut, bas)
        return ImageChops.lighter(ImageChops.subtract(a, ImageChops.add(haut, marge)), ImageChops.subtract(ImageChops.subtract(bas, marge), a))
    rouge, vert, bleu = (ImageChops.lighter(dehors(page, fenetre), dehors(fenetre, page)) if souple else ImageChops.difference(page, fenetre)).split()
    return ImageChops.lighter(ImageChops.lighter(rouge, vert), bleu)


def part(image, x, y, w, h, seuil):
    """Sur cent points d'un rectangle, combien dépassent ce seuil."""
    histogramme = image.crop((max(0, x), max(0, y), min(image.width, x + w), min(image.height, y + h))).histogram()
    return 100 * sum(histogramme[seuil + 1:]) / max(1, sum(histogramme))


CARREAU = 24


def ecarts(page, fenetre, boites, echelle, logiciel):
    """Où les deux images diffèrent trop, et de combien de points sur cent. Trois mesures, qui laissent passer l'anticrénelage de deux
    moteurs, et lui seul :
    - nettement — de plus de 60 sur une couleur —, dans la boîte d'un élément : une ligne d'un pixel décalée, une facette qui
      manque. Sans carte graphique (logiciel), un trait lissé tombe un demi-point plus tôt, à demi-ton sur deux rangées : la
      différence se compte alors souplement. De même d'un texte tourné, qu'aucun des deux ne pose sur la grille des points : il est
      à un point près là où le met la page ;
    - à peine — de plus de 8 —, et jusqu'à huit pixels autour de lui : une ombre, une facette d'un ton un peu autre ;
    - dans un carreau, pour un détail que la taille de l'élément noierait : un trait derrière un titre, un point coupé en deux."""
    nette, fine, trop = difference(page, fenetre, logiciel), difference(page, fenetre, True), {}
    for nom, (x, y, w, h) in boites.items():
        en_points = lambda marge: [int(round(v * echelle)) for v in (x - marge, y - marge, w + 2 * marge, h + 2 * marge)]      # noqa: B023, E731
        trop[nom] = round(part(nette, *en_points(0), 60), 1)
        trop[nom + ", à peine"] = round(part(fine, *en_points(8), 8), 1)
    trop = {nom: n for nom, n in trop.items() if n > (2.5 if nom.endswith("à peine") else 3)}
    cote = CARREAU * echelle
    for y in range(0, page.height, cote):
        for x in range(0, page.width, cote):
            n = round(part(fine, x, y, cote, cote, 12), 1)
            if n > 12:
                trop[f"en ({x // echelle}, {y // echelle})"] = n
    return trop


FIGURES = ["rect", "ellipse", "triangle", "diamond", "hexagon", "arrow"]
CREUX = ["raised", "sunken", "etched"]


def des_traits():
    """Couchés, debout, en diagonale : l'épaisseur, le style, le relief, les pointes, l'ombre ; et de tout petits, ou très épais ;
    en relief, à leur couleur ou au ton du papier."""
    couches = [{}, {"thick": 6}, {"dash": "dash"}, {"dash": "dot", "thick": 4}, {"dash": "dashdot", "thick": 3}, {"dash": "double", "thick": 5}, {"relief": "raised", "thick": 4},
               {"relief": "sunken", "thick": 5}, {"relief": "etched", "thick": 2}, {"ends": "end"}, {"ends": "both", "thick": 5, "color": "red"},
               {"ends": "start", "dash": "dash", "thick": 3, "color": "#2160c4"}, {"shadow": True, "thick": 6, "color": "green"}, {"dash": "dot", "thick": 20, "color": "violet"},
               {"ends": "end", "thick": 20, "color": "teal"}]
    e = [trait(f"h{k}", 20, 20 + 24 * k if k < 13 else 330 + 34 * (k - 13), **r) for k, r in enumerate(couches)]
    debout = [{}, {"relief": "raised", "thick": 4}, {"ends": "end"}, {"dash": "dot", "thick": 6}, {"dash": "double", "thick": 6}, {"ends": "both", "thick": 4, "shadow": True}]
    e += [trait(f"v{k}", 250 + 30 * k, 20, way="v", h=110, **r) for k, r in enumerate(debout)]
    biais = [{}, {"ends": "both", "thick": 3}, {"dash": "dash", "thick": 4}, {"relief": "raised", "thick": 8}, {"dash": "double", "thick": 12}, {"dash": "dashdot", "thick": 5, "ends": "start"},
             {"relief": "sunken", "thick": 3}, {"thick": 14, "shadow": True}]
    e += [trait(f"d{k}", 250 + 100 * (k % 4), 150 + 90 * (k // 4), way="up" if k % 2 else "down", w=80, h=70, **r) for k, r in enumerate(biais)]
    teints = [{"relief": "raised", "thick": 8, "color": "#2160c4"}, {"relief": "etched", "thick": 6, "color": "#808080"}, {"relief": "raised", "thick": 1, "color": "#2160c4"}, {"dash": "dashdot", "thick": 6, "w": 70}]
    e += [trait(f"c{k}", 260 + 130 * (k % 2), 345 + 24 * (k // 2), **{"w": 100, **r}) for k, r in enumerate(teints)]
    return 660, 440, e


def des_formes():
    """Les six figures : à plat, en relief, en creux, gravées, d'une bordure mince à une épaisse, au ton de leur fond ou de leur
    bordure ; ce qui pointe, tourné ; le fond, son dégradé, l'ombre, les coins ; une bordure en tirets, en points, double ; de
    toutes petites ; un relief sans fond, au ton de ce qui est derrière."""
    e = [forme(f"p{k}", 20 + 110 * k, 20, 90, 60, figure=f, **({"radius": 14} if k == 0 else {})) for k, f in enumerate(FIGURES)]
    tons = {1: {"fill": "#7a8794"}, 2: {"fill": "#808080"}, 4: {"border": "#2160c4"}}
    e += [forme(f"r{n}{k}", 20 + 110 * k, 100 + 80 * n, 90, 60, figure=f, relief=r, borderWidth=(2, 4, 6, 3, 5, 4)[k], **tons.get(k, {})) for n, r in enumerate(CREUX) for k, f in enumerate(FIGURES)]
    tournees = [{"figure": "arrow", "turn": "up", "fill": "amber", "shadow": True}, {"figure": "triangle", "turn": "left", "hollow": True, "borderWidth": 5, "border": "red"},
                {"figure": "arrow", "turn": "down", "dash": "double", "borderWidth": 6}, {"figure": "triangle", "turn": "right", "relief": "raised", "borderWidth": 6},
                {"figure": "arrow", "turn": "left", "relief": "sunken", "borderWidth": 4}, {"figure": "triangle", "turn": "down", "dash": "dot", "borderWidth": 3}]
    e += [forme(f"t{k}", 20 + 110 * k, 340, 90, 60, **r) for k, r in enumerate(tournees)]
    fonds = [{"fill": "#2160c4", "fade": "#0b2a5c", "radius": 16, "borderWidth": 0, "shadow": True}, {"figure": "ellipse", "fill": "green", "fade": "#ffffff", "shadow": True},
             {"dash": "dash"}, {"dash": "dot", "borderWidth": 4, "radius": 30, "hollow": True}, {"figure": "hexagon", "dash": "double", "borderWidth": 6}, {"figure": "ellipse", "dash": "dashdot", "borderWidth": 3}]
    e += [forme(f"f{k}", 20 + 110 * k, 420, 90, 60, **r) for k, r in enumerate(fonds)]
    petites = [{"w": 12, "h": 12, "borderWidth": 8}, {"w": 10, "h": 10, "relief": "raised", "borderWidth": 9}, {"w": 60, "h": 12, "radius": 40, "borderWidth": 2, "fill": "blue"},
               {"w": 90, "h": 16, "relief": "raised", "fill": "#808080"}, {"w": 50, "h": 40, "dash": "dash", "borderWidth": 8}, {"w": 60, "h": 40, "hollow": True, "relief": "raised", "borderWidth": 6}]
    e += [forme(f"m{k}", 20 + 110 * k, 500, r.pop("w"), r.pop("h"), **r) for k, r in enumerate(petites)]
    return 690, 560, e


def des_cadres():
    """Un cadre à lui seul, comme avant ; en relief, en tirets, avec une ombre, un dégradé ; sur une plaque, qui se voit derrière
    son titre, et devant ce qu'on y a posé avant lui ; dans un autre cadre ; un titre trop long pour lui ; sans titre ; d'une bordure
    épaisse, pleine ou en points, que son titre interrompt."""
    e = [cadre("nu", 20, 30, 150, 80), cadre("titre", 190, 30, 150, 80, "Réglages"), cadre("nuit", 360, 30, 150, 80, "Réglages", fill="#203040"),
         cadre("gros", 530, 30, 150, 80, "Titre", size=20, border="red", borderWidth=4, radius=14),
         cadre("grave", 20, 140, 150, 80, "Gravé", relief="etched"), cadre("relief", 190, 140, 150, 80, "En relief", relief="raised", borderWidth=6),
         cadre("tirets", 360, 140, 150, 80, "Tirets", dash="dash", fill="#fff8e0"), cadre("points", 530, 140, 150, 80, "Points", dash="dot", borderWidth=3, radius=14),
         forme("plaque", 20, 250, 320, 130, relief="raised", borderWidth=3, fill="#d7dce2"), trait("barre", 200, 330, w=110, thick=4, color="red"),
         cadre("sur1", 40, 280, 130, 80, "Réglages"), cadre("sur2", 190, 280, 130, 80, "Mesures", relief="etched", fill="#c9d3dd"),
         forme("nuitee", 360, 250, 320, 130, fill="#2160c4", fade="#0b2a5c", radius=12, borderWidth=0, shadow=True),
         cadre("sur3", 380, 280, 130, 80, "Moteur", border="#ffffff", ink="#ffffff", radius=8), cadre("sur4", 530, 280, 130, 80, "Un titre trop long pour lui", fill="#fff8e0", radius=6, shadow=True),
         cadre("dehors", 20, 410, 320, 120, "Dehors", fill="#dfe8f2"), cadre("dedans", 40, 440, 130, 70, "Dedans", fill="#ffffff"), cadre("dedans2", 190, 440, 130, 70, "Sans fond"),
         cadre("vide", 360, 420, 150, 100, dash="dash"), cadre("degrade", 530, 420, 150, 100, "Dégradé", fill="#e8f0fe", fade="#b8ccf0", radius=10, shadow=True),
         cadre("epais", 20, 560, 150, 70, "Épais", fill="#f0c860", borderWidth=14, shadow=True), cadre("ronds", 190, 560, 150, 70, "Ronds", dash="dot", borderWidth=12),
         cadre("teinte", 360, 560, 150, 70, "Teinté", relief="raised", borderWidth=6, border="#2160c4"), cadre("sombre", 530, 560, 150, 70, "Sombre", relief="raised", fill="#203040")]
    return 700, 650, e


def des_grises():
    """Grisés, invisibles ; dans un panneau, qui les coupe à son bord et leur donne son papier ; posés sur une plaque : unie, au ton
    d'office, sans fond, en dégradé."""
    e = [trait("g1", 20, 20, w=150, thick=6, dimmed=True), trait("g2", 20, 40, w=150, thick=4, ends="both", color="red", dimmed=True), trait("g3", 20, 70, w=150, thick=6, relief="raised", dimmed=True),
         trait("g4", 20, 90, w=150, thick=6, shadow=True, color="green", dimmed=True), forme("g5", 190, 20, 100, 80, relief="raised", borderWidth=6, dimmed=True),
         forme("g6", 310, 20, 100, 80, shadow=True, fill="#2160c4", fade="#0b2a5c", radius=14, borderWidth=3, border="red", dimmed=True), forme("inv", 430, 20, 100, 80, invisible=True),
         cadre("g7", 20, 120, 150, 70, "Grisé", relief="etched", dimmed=True), cadre("g8", 190, 120, 150, 70, "Grisé", fill="#fff8e0", shadow=True, dimmed=True),
         {"id": "p", "kind": "panel", "x": 20, "y": 210, "w": 340, "h": 180, "text": "Panneau"}, forme("p1", 20, 20, 120, 70, relief="raised", borderWidth=4, **{"in": "p"}),
         trait("p2", 160, 30, w=260, thick=6, color="#2160c4", **{"in": "p"}), forme("p3", 200, 110, 100, 90, figure="ellipse", fill="amber", shadow=True, **{"in": "p"}),
         cadre("p4", 20, 110, 130, 60, "Dedans", relief="sunken", **{"in": "p"})]
    e += [forme("s1", 20, 410, 120, 110, fill="#2160c4"), trait("s1a", 35, 425, w=90, thick=8, color="#ffffff", dimmed=True), forme("s1b", 35, 455, 90, 50, fill="amber", borderWidth=4, dimmed=True),
          forme("s2", 155, 410, 120, 110), trait("s2a", 170, 425, w=90, thick=8, color="red", dimmed=True), forme("s2b", 170, 455, 90, 50, fill="amber", borderWidth=4, dimmed=True),
          forme("s3", 290, 410, 120, 110, fill="#2160c4"), forme("s3a", 300, 420, 100, 90, hollow=True), forme("s3b", 312, 432, 76, 66, fill="amber", borderWidth=4, dimmed=True),
          forme("s4", 425, 410, 110, 110, fill="#ffffff", fade="#2160c4"), forme("s4a", 435, 460, 90, 50, fill="red", borderWidth=0, dimmed=True)]
    return 550, 540, e


def du_vrac():
    """Des réglages qu'aucune fiche n'écrit : hors des bornes, d'un autre type, inconnus, qui ne vont pas ensemble. La fenêtre et
    la page les lisent de même — d'office pour ce qui ne se comprend pas, au plus près pour un nombre."""
    traits = [{"thick": 0}, {"thick": -5}, {"thick": 7.5}, {"thick": "4"}, {"thick": True}, {"thick": 900, "w": 60}, {"way": "biais"}, {"ends": 3}, {"dash": "pointillé"}, {"relief": "raised", "ends": "end", "thick": 4},
              {"relief": "raised", "dash": "dash", "thick": 4}, {"relief": "raised"}, {"dash": "double"}, {"color": "pas une couleur"}, {"shadow": "oui", "thick": 4}, {"w": 0}]
    e = [trait(f"t{k}", 20 + 230 * (k % 3), 20 + 70 * (k // 3), **r) for k, r in enumerate(traits)]
    formes = [{"figure": "étoile"}, {"turn": "haut", "figure": "triangle"}, {"radius": 400}, {"radius": -3}, {"borderWidth": 900}, {"borderWidth": 2.4}, {"relief": "raised", "borderWidth": 0}, {"relief": "bosse"},
              {"hollow": "oui"}, {"fill": 12, "fade": "#12"}, {"dash": "dot", "borderWidth": 0}, {"dash": "double", "borderWidth": 1}, {"fade": "#c0d8ff"}, {"hollow": True, "fill": "red", "shadow": True}]
    e += [forme(f"f{k}", 20 + 95 * (k % 7), 460 + 80 * (k // 7), 80, 60, **r) for k, r in enumerate(formes)]
    return 700, 620, e


def des_tournes():
    """Un texte, un trait, une forme tournés autour de leur centre : d'un quart, d'un demi-tour, de quelques degrés, à l'envers ; avec un
    fond, une bordure, un relief, une ombre, un dégradé, qui tournent avec eux ; à côté du même, droit ; au bord de la fenêtre, où un
    texte sans largeur ne se replie pas ; dans un panneau, qui les coupe à son bord ; grisés."""
    texte = lambda ident, x, y, dit, **r: {"id": ident, "kind": "label", "x": x, "y": y, "text": dit, **r}      # noqa: E731
    e = [texte(f"t{k}", 20 + 95 * k, 40, "Débit", angle=a, **r) for k, (a, r) in enumerate(((0, {}), (-90, {}), (90, {"size": 20}), (180, {}), (30, {"fill": "#fff8e0"}),
         (-45, {"fill": "#203040", "ink": "#ffffff", "radius": 8}), (15, {"border": "red", "borderWidth": 3})))]
    e += [forme(f"f{k}", 20 + 110 * k, 110, 80, 50, angle=a, **r) for k, (a, r) in enumerate(((30, {}), (-20, {"radius": 14, "fill": "#2160c4", "fade": "#0b2a5c", "borderWidth": 0}),
          (45, {"shadow": True, "fill": "amber"}), (90, {"figure": "arrow", "fill": "green"}), (200, {"figure": "triangle", "dash": "dash", "borderWidth": 3}), (12.5, {"relief": "raised", "borderWidth": 6})))]
    e += [trait(f"l{k}", 20 + 130 * k, 220, w=100, angle=a, **r) for k, (a, r) in enumerate(((20, {"thick": 5}), (-70, {"thick": 3, "ends": "end", "color": "red"}), (45, {"thick": 6, "dash": "dash"}),
          (90, {"thick": 5, "dash": "double"}), (10, {"thick": 8, "relief": "raised"})))]
    e += [texte("bord", 590, 300, "Température de la cuve", angle=90), forme("coin", -40, 280, 80, 50, angle=90, fill="blue"),
          {"id": "p", "kind": "panel", "x": 90, "y": 290, "w": 260, "h": 140, "text": "Panneau"}, forme("p1", 10, 20, 90, 60, angle=35, fill="amber", shadow=True, **{"in": "p"}),
          forme("p2", 200, 20, 90, 60, angle=-35, fill="green", **{"in": "p"}), texte("p3", 100, 70, "Dedans", angle=-30, **{"in": "p"}),
          forme("s1", 370, 290, 120, 110, fill="#2160c4"), forme("s1a", 385, 320, 90, 50, angle=25, fill="amber", borderWidth=4, dimmed=True), texte("s1b", 520, 370, "Grisé", angle=60, dimmed=True)]
    return 690, 450, e


PLANCHES = {"traits": des_traits, "formes": des_formes, "cadres": des_cadres, "grises": des_grises, "vrac": du_vrac, "tournés": des_tournes}


@a_l_ecran
@pytest.mark.parametrize("theme, echelle", [("clair", 1), ("sombre", 1), ("clair", 2)], ids=["clair", "sombre", "double"])
@pytest.mark.parametrize("planche", PLANCHES)
def test_les_memes_dessins_que_la_page(jeu, page_qui_dessine, planche, theme, echelle):
    """Chaque trait, chaque forme, chaque cadre est dans la fenêtre ce qu'il est dans la page, à un filet d'anticrénelage près."""
    w, h, elements = PLANCHES[planche]()
    p = jeu("attendre:250\netat:vu\ncapture:vu\nfermer", elements=elements, theme=theme, echelle=echelle, w=w, h=h)
    fenetre = PIL.open(os.path.join(p.dossier, "vu.bmp")).convert("RGB")
    page = page_qui_dessine(elements, w, h, theme, echelle)
    assert fenetre.size == page.size == (w * echelle, h * echelle), (fenetre.size, page.size)
    boites = {n: e["rect"] for n, e in p.etat("vu")["items"].items()}
    assert sorted(boites) == sorted(e["id"] for e in elements)
    assert ecarts(page, fenetre, boites, echelle, p.logiciel or planche == "tournés") == {}, (planche, theme, echelle)


# --- ce qu'une image ne dit pas ---------------------------------------------------------------------------------------------

def de_la_page(corps, cas):
    """Ce que la page calcule (web/js/decor.js, joué par Node) : « corps », une fonction de JavaScript, pour chacun des cas."""
    script = f"""import * as decor from './web/js/decor.js';
        process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map({corps})));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cas)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@a_l_ecran
def test_la_place_que_prend_un_trait(jeu):
    """Un trait couché n'a qu'une longueur, un trait debout qu'une hauteur : en travers, ils prennent leur épaisseur, ou celle de
    leurs pointes, quoi que dise le modèle. En diagonale, une boîte, comme une forme. Ce que la page calcule (drawnSize)."""
    cas = [{}, {"thick": 7}, {"ends": "end"}, {"ends": "both", "thick": 5}, {"ends": "start", "thick": 6}, {"dash": "double"}, {"relief": "raised"}, {"w": 90, "h": 44}, {"way": "v"}, {"way": "v", "ends": "end"},
           {"way": "v", "thick": 4, "h": 60, "w": 33}, {"way": "down"}, {"way": "up", "w": 50, "h": 30}, {"thick": 100}, {"thick": 60, "ends": "both"},
           {"thick": 1, "relief": "etched"}, {"thick": 1, "dash": "double"}, {"thick": 1, "dash": "dot"}]
    voulus = de_la_page("(e) => { const s = decor.drawnSize('line', e); return [s.fixed !== 'w' && e.w > 0 ? e.w : s.w, s.fixed !== 'h' && e.h > 0 ? e.h : s.h]; }", cas)
    p = jeu("etat:vu\nfermer", elements=[trait(f"t{k}", 10, 10, **r) for k, r in enumerate(cas)] + [{"id": "f", "kind": "shape", "x": 5, "y": 5}])
    places = {n: e["rect"] for n, e in p.etat("vu")["items"].items()}
    assert [places[f"t{k}"][2:] for k in range(len(cas))] == voulus and places["f"] == [5, 5, 140, 90]
    assert voulus[:3] == [[200, 2], [200, 7], [200, 10]] and voulus[7] == [90, 2] and voulus[8] == [2, 200] and voulus[11] == [160, 100] and [v[1] for v in voulus[-3:]] == [2, 3, 1], voulus


def zone(image, x, y, w, h):
    return [image.pixel(i, j) for j in range(y, y + h) for i in range(x, x + w)]


@a_l_ecran
def test_un_reglage_que_le_diagramme_ecrit(jeu):
    """Le nœud « Propriétés » change une forme, un trait, un cadre pendant que le programme tourne : la fenêtre les redessine, au
    point près, comme s'ils avaient eu ces réglages en naissant. Un texte vide, un entier négatif rendent le réglage d'office.
    Ce que dit le relevé de la fenêtre : la figure d'une forme, le sens d'un trait."""
    boites = {"forme": (10, 10, 420, 130), "trait": (10, 150, 420, 60), "cadre": (10, 212, 420, 120)}
    valeurs = {"figure": "arrow", "pointe": "left", "fond": "#2160c4", "bas": "#0b2a5c", "style": "dash", "relief": "", "bouts": "both", "sens": "", "couleur": "red", "epais": 5, "large": 300}
    sans_rien = [e for e in LES_TROIS]
    for change in ({}, {"style": "", "relief": "raised", "bouts": "", "figure": "ellipse", "epais": 6}, {"sens": "down", "large": 40, "style": "double", "bas": "", "fond": "amber"}):
        v = {**valeurs, **change}
        ecrits = {e: {cle: v[nom] for cle, nom in r.items() if v[nom] != ""} for e, r in REGLES.items()}
        args = [f"--{nom}={v[nom]}" for nom, _ in ECRITS]
        p = jeu("etat:avant\ncapture:avant\nclic:ecrire\nattendre:200\netat:apres\ncapture:apres\nfermer", *args, elements=[*sans_rien, *REGLAGES])
        q = jeu("attendre:200\netat:ne\ncapture:ne\nfermer", elements=[{**e, **ecrits[e["id"]]} for e in sans_rien])
        avant, apres, ne = p.etat("avant"), p.etat("apres"), q.etat("ne")
        assert avant["written"] == {} and (avant["said"]["forme"], avant["said"]["trait"]) == ("rect", "h")
        assert {e: {c: x for c, x in apres["written"][e].items() if x is not None} for e in REGLES} == ecrits
        assert {e: apres["items"][e]["rect"] for e in REGLES} == {e: ne["items"][e]["rect"] for e in REGLES}
        assert [apres["said"][n] for n in ("forme", "trait")] == [ne["said"][n] for n in ("forme", "trait")] == [v["figure"], v["sens"] or "h"]
        for nom, b in boites.items():
            la, lb, lc = zone(p.image("apres"), *b), zone(q.image("ne"), *b), zone(p.image("avant"), *b)
            assert la == lb != lc, (nom, change)
    # Rendus à eux-mêmes : tout est retiré, et l'on revoit la vue d'avant — la largeur, elle, est celle d'office.
    p = jeu("etat:avant\ncapture:avant\nclic:ecrire\nattendre:200\netat:apres\ncapture:apres\nfermer", elements=[*({**e, "w": 200} for e in LES_TROIS), *REGLAGES])
    assert all(x is None for r in p.etat("apres")["written"].values() for x in r.values()) and p.etat("apres")["said"]["forme"] == "rect"
    assert zone(p.image("apres"), *boites["trait"]) == zone(p.image("avant"), *boites["trait"])


@a_l_ecran
def test_la_souris_passe_au_travers(jeu):
    """Une forme posée devant un champ laisse la souris l'atteindre, comme un trait, un cadre ; celle dont on attend un clic le
    prend — et la main le dit —, et ce qu'elle couvre ne reçoit rien."""
    p = jeu(f"""
        clic:{au_point(340, 52, L, H)}
        attendre:80
        etat:champ
        clic:{au_point(425, 75, L, H)}
        clic:{au_point(540, 52, L, H)}
        voir:clics=1
        voir:source=cible
        attendre:80
        etat:cible
        clic:{au_point(340, 170, L, H)}
        voir:clics=2
        voir:source=fleche
        clic:{au_point(340, 270, L, H)}
        voir:clics=3
        voir:source=encadre
        fermer
    """)
    champ, cible = p.etat("champ"), p.etat("cible")
    assert champ["focus"] == "dessous" and champ["said"]["clics"] == "0", champ["said"]
    assert cible["focus"] != "dessous2" and cible["said"]["clics"] == "1", cible["focus"]


@a_l_ecran
def test_la_souris_passe_au_travers_d_un_panneau(decors, jeu, page_qui_dessine):
    """Un panneau sans fond laisse la souris atteindre ce qu'il couvre, dans la fenêtre comme dans la page, sauf là où est ce qu'il
    contient : dans un autre panneau sans fond aussi, et au-delà de son bord quand il n'en a pas. Un panneau qui a son fond
    l'arrête ; un panneau sans fond dont on attend un clic le prend."""
    champ = lambda ident, x, y, **autres: {"id": ident, "kind": "field", "var": "bouton", "x": x, "y": y, "w": 160, **autres}                    # noqa: E731
    panneau = lambda ident, x, y, w, h, **autres: {"id": ident, "kind": "panel", "x": x, "y": y, "w": w, "h": h, **autres}                       # noqa: E731
    elements = [champ("a", 20, 20), panneau("pa", 10, 10, 200, 160, hollow=True), champ("a2", 10, 90, **{"in": "pa"}),
                champ("b", 240, 20), panneau("pb", 230, 10, 200, 160, hollow=True, borderWidth=0), panneau("pb2", 0, 0, 190, 150, hollow=True, **{"in": "pb"}), champ("b2", 9, 9, **{"in": "pb2"}),
                champ("c", 460, 20), panneau("cible", 450, 10, 200, 90, hollow=True), champ("d", 20, 220), panneau("pd", 10, 210, 200, 90),
                champ("e", 240, 220), panneau("pe", 230, 210, 60, 90, hollow=True, borderWidth=0), champ("e2", 10, 10, **{"in": "pe"}),
                champ("f", 460, 220), panneau("pf", 450, 210, 60, 90, hollow=True), champ("f2", 9, 9, **{"in": "pf"})]
    ou = {"a": ((90, 52), "a"), "a2": ((90, 133), "a2"), "b": ((310, 52), "b2"), "d": ((90, 252), "pd"), "e": ((370, 252), "e2"), "f": ((590, 252), "f"), "f2": ((480, 252), "f2")}
    p = jeu("\n".join([*(f"clic:{au_point(*point, L, H)}\nattendre:80\netat:{nom}\ntouche:Échap" for nom, (point, _) in ou.items()), f"clic:{au_point(530, 52, L, H)}\nvoir:clics=1\nvoir:source=cible\netat:c\nfermer"]),
            elements=[*elements, *REGLAGES])
    lus = {nom: p.etat(nom)["focus"] for nom in ou}
    assert {**lus, "d": lus["d"] != "d" and "pd"} == {nom: voulu for nom, (_, voulu) in ou.items()} and p.etat("c")["focus"] != "c", lus
    dits = []
    page_qui_dessine(elements, L, H, "clair", 1, variables=decors.vue["variables"], gestes=[lambda page: dits.append(page.evaluate(
        "(points) => points.map(([x, y]) => document.elementFromPoint(x, y).closest('[data-key]')?.dataset.key)", [point for point, _ in ou.values()]))])
    assert dits == [[voulu for _, voulu in ou.values()]]


@a_l_ecran
def test_la_souris_sur_un_decor_tourne(decors, jeu, page_qui_dessine):
    """Un décor tourné prend la souris là où il se voit — au bout de ce qui dépasse de sa boîte droite, dans un panneau aussi —, pas dans
    les coins qu'il a quittés, où elle atteint ce qui est derrière. La fenêtre et la page le disent des mêmes points. Un clic sur le
    losange compte deux fois : son panneau l'entend après lui."""
    points = [(110, 80), (85, 40), (135, 122), (65, 65), (155, 95), (300, 97), (245, 135), (355, 60), (230, 95), (370, 96), (110, 225), (52, 208), (45, 240), (170, 210),
              (390, 200), (390, 290), (340, 245), (450, 245), (512, 232), (490, 258), (540, 205), (480, 215), (545, 258)]
    vus = []

    def releve(page):
        # Dans la page d'un programme, un décor dont on attend un clic prend la souris : web/js/gestures.js (hear) l'écrit de même.
        page.add_style_tag(content="\n".join(f'[data-key="{e["id"]}"] {{ pointer-events: auto !important; }}' for e in TOURNES))
        vus.extend(page.evaluate("(points) => points.map(([x, y]) => document.elementFromPoint(x, y).closest('[data-key]')?.dataset.key)", points))
    page_qui_dessine(TOURNES, L, H, "clair", 1, variables=decors.vue["variables"], gestes=[releve])
    assert set(vus) == {e["id"] for e in TOURNES}, vus
    comptes = [sum(1 + (vu == "losange") for vu in vus[:k + 1]) for k in range(len(points))]
    p = jeu("\n".join(f"clic:{au_point(x, y, L, H)}\nvoir:clics={compte}\netat:c{k}" for k, ((x, y), compte) in enumerate(zip(points, comptes))) + "\nfermer", elements=[*TOURNES, *REGLAGES])
    lus = [p.etat(f"c{k}")["said"]["source"] for k in range(len(points))]
    voulus = ["boite" if vu == "losange" else vu for vu in vus]
    assert lus == voulus, [ou for ou in zip(points, voulus, lus) if ou[1] != ou[2]]


@a_l_ecran
def test_dans_une_autre_fenetre(decors, jeu):
    """Une fenêtre qui s'ouvre dans la principale, une autre qui s'ouvre à part : leurs traits et leurs formes y sont dessinés
    comme dans la principale — la seconde a son moteur de dessin, et ses images à elle."""
    dessins = [forme("f", 20, 20, 100, 60, relief="raised", borderWidth=4), trait("t", 20, 100, w=100, ends="end"), forme("e", 140, 20, 80, 60, figure="ellipse", fill="amber", shadow=True),
               cadre("c", 140, 100, 90, 50, "Titre", relief="etched")]
    dans = lambda ou: [{**e, "id": e["id"] + "_" + ou, "in": ou} for e in dessins]                          # noqa: E731
    p = jeu("clic:ouvre_dedans\nclic:ouvre_apart\nvoir:#ouvertes=dedans,apart\nattendre:300\ncapture:vu\ncapture:apart>apart.bmp\nfermer",
            elements=[*dessins, *dans("dedans"), *dans("apart"), *(e for e in decors.vue["items"] if e["id"] in [f["id"] for f in FENETRES])])
    vu = p.image("vu")
    apart = p.image("apart")
    # Le papier d'une fenêtre n'est pas celui de la feuille : on compte ce que les dessins peignent, à la même place dans chacune —
    # celle qui est dans la principale a un bord d'un pixel et une barre de titre de vingt-huit.
    theme = palettes_de_l_editeur()[0]
    encre, ambre = (couleur_css(theme[n])[:3] for n in ("ink", "led-amber"))
    fond = couleur_css(theme["panel"])[:3]
    for nom, (x, y, w, h), couleur, au_moins in (("trait", (18, 98, 104, 14), encre, 200), ("ellipse", (138, 18, 84, 64), ambre, 3000), ("face", (30, 30, 80, 40), fond, 3200), ("titre", (150, 90, 60, 18), encre, 10)):
        combien = [compte(image, [x + dx, y + dy, w, h], couleur, 2) for image, dx, dy in ((vu, 0, 0), (vu, 301, 69), (apart, 0, 0))]
        assert min(combien) >= au_moins and max(combien) - min(combien) <= 0.02 * max(combien), (nom, combien)


@a_l_ecran
def test_une_epaisseur_entiere_a_toute_echelle(jeu):
    """À une fois et demie, un trait de 3 pixels en a 4 ou 5, jamais 4 et demi : pas de rangée à moitié peinte. Une bordure de
    même, et les facettes d'un relief."""
    e = [trait("t", 10, 11, w=200, thick=3), trait("v", 230, 11, way="v", h=80, thick=5), forme("f", 11, 31, 121, 61, borderWidth=3), forme("d", 11, 111, 121, 61, dash="double", borderWidth=7)]
    p = jeu("attendre:250\netat:vu\ncapture:vu\nfermer", elements=e, echelle=1.5, w=300, h=200)
    vu = p.image("vu")
    theme = palettes_de_l_editeur()[0]
    encre, fond = (couleur_css(theme[n])[:3] for n in ("ink", "panel"))
    papier = vu.pixel(2, 2)
    for boite, long, nettes in (((20, 0, 100, 40), "h", {encre, papier}), ((330, 30, 30, 60), "v", {encre, papier}), ((60, 40, 60, 60), "h", {encre, papier, fond}), ((60, 160, 60, 40), "h", {encre, papier, fond})):
        x, y, w, h = boite
        rangs = [{vu.pixel(x + i, y + j) for i in range(w)} for j in range(h)] if long == "h" else [{vu.pixel(x + i, y + j) for j in range(h)} for i in range(w)]
        assert all(len(r) == 1 for r in rangs) and {next(iter(r)) for r in rangs} == nettes, (boite, {next(iter(r)) for r in rangs}, nettes)


@a_l_ecran
def test_une_ombre_et_un_tiret_a_l_echelle(jeu):
    """Une ombre dépasse des deux côtés de sa forme, et surtout dessous, en proportion de l'échelle comme tout le reste. Un tiret qui
    commence ou finit entre deux points n'en peint que sa part."""
    e = [forme("f", 20, 20, 60, 40, fill="#2160c4", borderWidth=0, shadow=True), trait("t", 10, 90, w=57, thick=4, dash="dash")]
    encre = couleur_css(palettes_de_l_editeur()[0]["ink"])[:3]
    ombres = {}
    for k in (1, 3):
        vu = jeu("attendre:250\ncapture:vu\nfermer", elements=e, echelle=k, w=200, h=140).image("vu")
        papier = vu.pixel(2, 2)
        ombres[k] = sum(papier[1] - vu.pixel(50 * k, y)[1] for y in range(60 * k, 75 * k)) / k
        if k == 1:
            gauche, droite, haut, bas = (papier[1] - vu.pixel(x, y)[1] for x, y in ((18, 42), (81, 42), (50, 18), (50, 61)))
            assert abs(gauche - droite) < 6 and haut < 15 < min(gauche, droite) < bas - 15, (gauche, droite, haut, bas)
            # Une longueur de 57 : douze pixels, puis un écart de dix et demi ; le deuxième tiret va de 22,5 à 34,5.
            assert [vu.pixel(10 + x, 91) for x in (0, 11, 12, 21, 23, 33, 35)] == [encre, encre, papier, papier, encre, encre, papier]
            assert all(abs(vu.pixel(10 + x, 91)[c] - (encre[c] + papier[c]) / 2) < 14 for x in (22, 34) for c in range(3)), [vu.pixel(10 + x, 91) for x in (22, 34)]
    assert ombres[1] > 60 and abs(ombres[3] - ombres[1]) < 0.15 * ombres[1], ombres
