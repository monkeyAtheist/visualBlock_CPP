"""Les familles de design des éléments d'une IHM (après la 0.62) — Encre, Moderne, Relief, Pupitre, Néon —, à l'écran, jouées par Chromium.

Dans la fenêtre d'un programme : chaque forme prend le dessin de sa famille, qu'aucune autre n'a, et ses lettres se lisent, dans les deux
thèmes ; vrai ne se confond pas avec faux ; ce que le clavier atteint se voit ; le diagramme change une famille pendant que le programme
tourne. Sur le canevas de l'éditeur : ce qu'une forme se règle — un fond, une bordure, des lettres — se voit dans chaque famille. Dans
l'onglet « IHM » : un élément neuf naît en Moderne, un élément d'avant garde son dessin, la galerie de la fiche en choisit une, pour un
élément ou pour plusieurs ; l'aperçu, une page reprise à la main. Sur la face-avant d'un VI : ce que montre une face-avant où l'on n'a rien
posé, ce qu'en garde le premier geste, ce qui y arrive ensuite, ce qu'Annuler rend. L'aide.

La liste des familles, ce qui s'en enregistre : tests/test_familles.py ; les mêmes planches dans la page et dans la fenêtre de bureau :
tests/test_vue_bureau_familles.py.

    python3 -m pytest tests/test_ui_familles.py
"""
import io
import itertools
import json
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli, node, wire
from test_face_avant import TYPES, boucle, projet
from test_familles import FAMILLES, SANS_FAMILLE, TABLE
from test_ihm import avec_ihm
from test_proprietes import prop
from test_ui import app, browser, place, saved_vi  # noqa: F401
from test_ui_apparence import reglages_vus
from test_ui_face_avant import choisit as choisit_sur_la_face
from test_ui_face_avant import ecrit, face, item, modifier
from test_ui_face_avant import regle as regle_la_face
from test_ui_structures import save
from test_ui_vue_apercu import apercu
from test_ui_vue_dessinee import choisit, choisit_aussi, dessine_dans, enregistre, fiche, pose, sur_le_disque
from test_ui_vue_reprise import reprend
from test_ui_vue_style import fichier, montre
from test_ui_vue_web import atelier, fenetre, sans_fenetre  # noqa: F401
from test_variables import var
from test_vue_bureau_familles import ARGUMENTS, AUTRES, CIBLES, ECRANS, PLANCHES, diagramme, planche
from test_vue_web import POINT_PNG, verifie, vue

Photo = pytest.importorskip("PIL.Image")
np = pytest.importorskip("numpy")

NOMS = dict(TABLE["keys"]["design"]["values"])
THEMES = {"clair": "light", "sombre": "dark"}

# --- le programme de ces essais ------------------------------------------------------------------------------------------------------

# Les planches de la fenêtre de bureau (tests/test_vue_bureau_familles.py), et ce qu'elles n'ont pas : une fenêtre n'y dessine pas ces formes
# trait pour trait comme la page. Chaque ligne y a cinq colonnes, une par famille.
RESTE = [(14, {"kind": "files", "var": "a_mot", "w": 214, "h": 150}), (174, {"kind": "chart", "var": "s_pct", "w": 104, "h": 110}), (174, {"kind": "xy", "var": "s_pts", "x": 110, "w": 104, "h": 110}),
         (294, {"kind": "web", "var": "s_mot", "w": 104, "h": 90}), (294, {"kind": "graph", "var": "s_serie", "x": 110, "w": 104, "h": 90, "hideLabel": True})]
TOUTES = {**{nom: lignes() for nom, lignes in PLANCHES.items()}, "reste": RESTE}


def les_planches():
    """Toutes les planches sur une feuille, deux de front : sa largeur, sa hauteur, ses éléments, chacun nommé
    « planche_famille_rang »."""
    elements, bas, large = [], [0, 0], 0
    for nom, lignes in TOUTES.items():
        w, h, ici = planche(lignes)
        k = bas.index(min(bas))
        for e in ici:
            e["id"] = f"{nom}_{e['design']}_{len([x for x in ici[:ici.index(e)] if x['design'] == e['design']])}"
            e["x"], e["y"] = e["x"] + k * w, e["y"] + bas[k]
            if "at" in e:
                e["at"] = [e["x"], e["y"]]
        elements += ici
        bas[k], large = bas[k] + h, 2 * w
    return large, max(bas), elements


LARGE, HAUT, ELEMENTS = les_planches()


# Ce que le diagramme change de famille, et les mêmes, nés dans chacune : sous les planches.
CIBLE = {e["id"]: {k: v for k, v in e.items() if k not in ("x", "y", "id")} for e in AUTRES if e["id"] in CIBLES}
CHANGES = [{"id": f"{nom}{'_' + famille if famille else ''}", **e, **({"design": famille} if famille else {}), "w": 150, "h": 110, "x": 20 + 180 * k, "y": HAUT + 40 + 140 * r}
           for r, (nom, e) in enumerate(CIBLE.items()) for k, famille in enumerate(("", *FAMILLES))]
for e_ in CHANGES:
    if e_["kind"] == "popup":
        e_["at"], e_["text"] = [e_["x"], e_["y"]], "Réglages"
BAS = HAUT + 480


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    d = projet(str(tmp_path_factory.mktemp("familles")), {"Main": diagramme()}, types=TYPES, nom="Planches")
    vue(d, {"format": 15, "window": {"title": "Familles", "w": LARGE, "h": BAS, "stop": "arreter"}, "screens": ECRANS,
            "items": [e if e["kind"] == "popup" else {"screen": "un", **e} for e in ELEMENTS + CHANGES]}, {"logo.png": POINT_PNG})
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == [] and [a for a in avertissements if "mène à « absent »" not in a] == [], (erreurs, avertissements)
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Planches")


@pytest.fixture
def ouvre(programme, fenetre):  # noqa: F811
    """Ouvre la page du programme dans un thème, dans une fenêtre où toute la feuille tient ; rien n'y clignote."""
    def ouvrir(theme="clair", *args):
        _, page, _ = fenetre(programme, *ARGUMENTS, *args, largeur=LARGE, hauteur=BAS, script="addEventListener('DOMContentLoaded', () => document.head.append("
                             "Object.assign(document.createElement('style'), { textContent: '* { caret-color: transparent !important; transition: none !important; }' })));")
        expect(page.locator(".vue-item")).to_have_count(len(ELEMENTS) + len(CHANGES))
        page.evaluate("filaire.ready.then(() => null)")
        au_theme(page, theme)
        return page
    return ouvrir


def au_theme(page, theme):
    """Passe la page au thème clair ou sombre, comme le fait filaire.js ; un graphe se redessine à l'image suivante."""
    page.evaluate("""(t) => { document.documentElement.dataset.theme = t; document.dispatchEvent(new Event('filaire-theme'));
        return new Promise((suite) => requestAnimationFrame(() => requestAnimationFrame(suite))); }""", THEMES[theme])


def de_la_famille(e):
    """Les classes que sa famille donne à un élément."""
    return [] if e.get("design", "ink") == "ink" else ["fk", "fk-" + e["design"]]


# Les classes de famille de chaque élément : celles de son dessin, et du dessin de chaque champ d'un groupe.
LES_CLASSES = """() => Object.fromEntries([...document.querySelectorAll('.vue-item')].map((b) =>
    [b.id, [...b.querySelectorAll('.fe, .fd')].map((e) => [...e.classList].filter((c) => c === 'fk' || c.startsWith('fk-')))]))"""


# --- dans la fenêtre d'un programme --------------------------------------------------------------------------------------------------

class Image:
    """Une image de la page, dont on lit les morceaux ; un élément y est à la place que dit la page."""

    def __init__(self, page, boites=None):
        self.points = np.asarray(Photo.open(io.BytesIO(page.screenshot())).convert("RGB")).astype(int)
        self.boites = boites or page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.vue-item')].map((b) => { const r = b.getBoundingClientRect(); return [b.id, [r.x, r.y, r.width, r.height]]; }))""")

    def de(self, nom, marge=0):
        x, y, w, h = self.boites[nom]
        return self.points[max(0, round(y) - marge):round(y + h) + marge, max(0, round(x) - marge):round(x + w) + marge]


def ecart(a, b, seuil=24):
    """La part, sur cent, des points de deux morceaux d'image dont une couleur diffère de plus que ce seuil ; de tailles différentes, on
    compare ce qu'ils ont en commun."""
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    return 100 * float(np.mean(np.abs(a[:h, :w] - b[:h, :w]).max(axis=2) > seuil))


# Ce que deux familles dessinent de même : une heure en chiffres, qui n'a pas d'écran en Encre ni en Moderne.
JUMEAUX = {("clock", "ink", "soft")}


def test_chaque_famille_a_son_dessin(ouvre):
    """Chaque élément porte les classes de sa famille, et d'aucune autre ; les champs d'un groupe, celles du groupe. Et cela se voit : une
    forme n'a jamais deux fois le même dessin, dans aucun des deux thèmes, sauf une heure en chiffres, qui n'a pas d'écran en Encre ni en
    Moderne."""
    page = ouvre()
    lues, voulues = page.evaluate(LES_CLASSES), {e["id"]: de_la_famille(e) for e in ELEMENTS + CHANGES}
    assert lues.keys() == voulues.keys() and [(nom, classes) for nom, classes in lues.items() if any(c != voulues[nom] for c in classes)] == []
    for theme in THEMES:
        au_theme(page, theme)
        image, proches = Image(page), {}
        for nom, lignes in TOUTES.items():
            for k, (_, e) in enumerate(lignes):
                if e["kind"] == "panel" and "text" not in e:
                    continue                                    # sans titre, il n'a que son trait : ses familles n'en changent que les coins
                dessins = {f: image.de(f"{nom}_{f}_{k}", 3) for f in FAMILLES}
                for a, b in itertools.combinations(FAMILLES, 2):
                    if (part := ecart(dessins[a], dessins[b], 8)) < 2:
                        proches[e["kind"], a, b] = (nom, k, round(part, 2))
        assert proches.keys() == JUMEAUX, (theme, proches)


# Où un booléen se dessine : sans son libellé, ni l'état qui s'écrit à côté de lui ; d'un bouton lumineux, sa lampe, quand il en montre une.
DESSINS = """() => Object.fromEntries([...document.querySelectorAll('.vue-item')].map((b) => [b.id, [...b.querySelectorAll('.fe-lamp, .fe-key, .fe-switch, .fe-check, .fe-rocker, .fe-toggle, .fe-led')]
    .filter((e) => e.checkVisibility() && e.offsetWidth).sort((a, b) => a.offsetWidth - b.offsetWidth)[0]]).filter(([, e]) => e).map(([nom, e]) => { const r = e.getBoundingClientRect(); return [nom, [r.x, r.y, r.width, r.height]]; }))"""


def test_vrai_ne_se_confond_pas_avec_faux(ouvre):
    """Un bouton, une case, un interrupteur, un voyant : allumé ou éteint, son dessin n'est pas le même, et cela se voit encore sans les
    couleurs, dans chaque famille et dans les deux thèmes."""
    page = ouvre()
    boites = page.evaluate(DESSINS)
    paires = [(k, k + 1) for k in (0, 2, 4, 6, 8, 10, 13)]                     # le premier à faux, le second à vrai (des_booleens)
    for theme in THEMES:
        au_theme(page, theme)
        image, proches = Image(page, boites), {}
        for faux, vrai in paires:
            for famille in FAMILLES:
                gris = [image.de(f"booleens_{famille}_{k}", 2) @ np.array([0.299, 0.587, 0.114]) for k in (faux, vrai)]
                part = 100 * float(np.mean(np.abs(gris[0] - gris[1]) > 24))
                if part < 6:
                    proches[TOUTES["booleens"][faux][1]["kind"], famille] = round(part, 1)
        assert proches == {}, (theme, proches)


# Chaque texte de la page : l'élément où il est, ce qu'il dit, sa couleur, ce qui la pâlit, sa place, sa taille, sa graisse, sa balise. Puis
# plus rien n'a d'encre : il reste ce qu'il y a derrière.
TEXTES = """() => {
    const lus = [];
    const opacite = (e) => { let o = 1; for (; e && e.nodeType === 1; e = e.parentElement) o *= Number(getComputedStyle(e).opacity); return o; };
    const dit = (e, texte, r, couleur) => { const s = getComputedStyle(e);
        // Ce qu'une boîte coupe — le bas d'une liste, la fin d'un long message — n'est pas à lire.
        for (let p = e; p && !p.matches('.vue-item'); p = p.parentElement) if (getComputedStyle(p).overflowY !== 'visible' && !(p instanceof SVGElement)) {
            const b = p.getBoundingClientRect(), x0 = b.x + p.clientLeft, y0 = b.y + p.clientTop, x = Math.max(r.x, x0), y = Math.max(r.y, y0);
            r = { x, y, width: Math.min(r.x + r.width, x0 + p.clientWidth) - x, height: Math.min(r.y + r.height, y0 + p.clientHeight) - y };
        }
        if (r.width > 4 && r.height > 4) lus.push([e.closest('.vue-item').id, texte.trim().slice(0, 24), couleur, opacite(e), [r.x, r.y, r.width, r.height], parseFloat(s.fontSize), Number(s.fontWeight), (e.getAttribute('class') || e.tagName).split(' ')[0]]); };
    const mots = document.createTreeWalker(document.getElementById('filaire-feuille'), NodeFilter.SHOW_TEXT);
    for (let n = mots.nextNode(); n; n = mots.nextNode()) {
        const e = n.parentElement;
        if (!n.data.trim() || !e.closest('.vue-item') || e.closest('option, style, title, :disabled, .fe-clock-dial') || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
        const tout = document.createRange();
        tout.selectNodeContents(n);
        const s = getComputedStyle(e);
        for (const r of tout.getClientRects()) if (r.width > 1 && r.height > 1) dit(e, n.data, r, e instanceof SVGElement ? s.fill : s.webkitTextFillColor);
    }
    for (const e of document.querySelectorAll('.vue-item :is(input:not([type=range]), select, textarea):not(:disabled)')) {
        const r = e.getBoundingClientRect();
        if (e.value) dit(e, e.value, { x: r.x + 5, y: r.y + 5, width: r.width - 10, height: r.height - 10 }, getComputedStyle(e).webkitTextFillColor);
    }
    const sans = document.createElement('style');
    sans.textContent = '#filaire-feuille, #filaire-feuille * { -webkit-text-fill-color: transparent !important; } #filaire-feuille svg text { fill: transparent !important; }';
    document.head.append(sans);
    return lus;
}"""


def couleur_lue(texte):
    """Une couleur que dit le navigateur : ses trois parts, sur 255, et son opacité."""
    if texte.startswith("color(srgb"):
        v = [float(x) for x in re.findall(r"[-\d.e]+", texte[10:])]
        return [255 * x for x in v[:3]], v[3] if len(v) > 3 else 1
    v = [float(x) for x in re.findall(r"[\d.]+", texte)]
    return v[:3], v[3] if len(v) > 3 else 1


def clarte(points):
    """La luminance relative de couleurs, comme la comptent les règles d'accessibilité du web (WCAG)."""
    c = np.asarray(points, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) @ np.array([0.2126, 0.7152, 0.0722])


def contrastes(page, avant="() => null"):
    """Ce que chaque texte de la page a de contraste avec ce qui est derrière lui, et ce qu'il lui en faut : {(élément, classe, texte) :
    (lu, voulu)}. avant : ce qu'on fait à la page juste avant de lire ses textes, dans le même temps qu'eux."""
    textes = page.evaluate("() => { (" + avant + ")(); return (" + TEXTES + ")(); }")
    fond, lus = Image(page).points, {}
    for nom, mot, encre, opacite, (x, y, w, h), corps, graisse, classe in textes:
        derriere = fond[max(0, int(y) + 1):int(y + h) - 1, max(0, int(x) + 1):int(x + w) - 1].reshape(-1, 3)
        if not len(derriere):
            continue
        lettres, alpha = couleur_lue(encre)
        a, b = clarte(np.asarray(lettres) * alpha * opacite + derriere * (1 - alpha * opacite)), clarte(derriere)
        signe = not any(c.isalnum() for c in mot)                                   # « + », « › » : un dessin, qui en demande trois
        lus[nom, classe, mot] = (float(np.percentile((np.maximum(a, b) + 0.05) / (np.minimum(a, b) + 0.05), 10)), 3 if signe or corps >= 24 or (corps >= 18.66 and graisse >= 700) else 4.5)
    return lus


@pytest.mark.parametrize("theme", THEMES)
def test_ce_qui_est_ecrit_se_lit(ouvre, theme):
    """Ce qu'écrit un élément a, sur ce qui est derrière lui, le contraste que demandent les règles d'accessibilité du web : quatre et demi
    pour un, trois pour de grandes lettres ou un signe seul, dans chaque famille autre qu'Encre, qui garde ses couleurs d'avant. Ce qui est derrière se lit
    sur l'image de la page sans ses lettres : un dégradé, une matière, un écran. Un bouton qui ne mène nulle part est pâle exprès."""
    lus = contrastes(ouvre(theme))
    famille = {e["id"]: e.get("design", "ink") for e in ELEMENTS + CHANGES}
    faibles = {qui: round(lu, 1) for qui, (lu, voulu) in lus.items() if famille[qui[0]] != "ink" and lu < voulu}
    vus = {(famille[nom], nom.split("_")[0]) for nom, _, _ in lus}
    assert faibles == {} and vus >= {*itertools.product(FAMILLES[1:], TOUTES)}, (len(faibles), faibles, vus)


@pytest.mark.parametrize("theme", THEMES)
def test_une_valeur_pas_encore_ecrite_palit_et_se_lit(ouvre, theme):
    """Ce que le programme n'a pas encore écrit — sur une face-avant, avant qu'on le lance — est plus pâle dans chaque famille, quelle que
    soit sa matière, et se lit encore : le contraste d'un grand texte ; un peu moins pour des chiffres de quarante pixels. On les pâlit et
    on les lit d'un coup : un graphe déroulant montre « s_pct », et chacun de ses points refait les autres éléments de cette variable."""
    page = ouvre(theme)
    lus = contrastes(page)
    pales = contrastes(page, "() => { document.head.lastElementChild.remove(); document.querySelectorAll('.fe').forEach((e) => e.classList.add('stale')); }")
    famille = {e["id"]: e.get("design", "ink") for e in ELEMENTS + CHANGES}
    boites = {qui: (round(pales[qui][0], 1), round(lu, 1)) for qui, (lu, _) in lus.items() if famille[qui[0]] != "ink" and any(c in qui[1].split() for c in ("fe-box", "fe-big-value", "fx-row", "ft-cell"))}
    assert {qui: v for qui, v in boites.items() if not (2 if qui[1] == "fe-big-value" else 3) <= v[0] < v[1]} == {} and {famille[qui[0]] for qui in boites} == {*FAMILLES[1:]}, boites


# Ce que Tab atteint, dans l'ordre de la page ; et les formes que le clavier prend, sur ces planches : ce qu'on règle, ce qui défile.
PRENABLE = "input:not(:disabled), button:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex='0']"
PRISES = {"button", "lit", "switch", "rocker", "toggle", "check", "knob", "slider", "field", "text", "select", "group", "list", "table", "tree", "goto", "nav", "tabs", "menu", "files", "popup"}


def une_zone(page, x, y, w, h, marge):
    """Un morceau de la page tel qu'on le voit, et sa place."""
    x0, y0 = max(0, round(x) - marge), max(0, round(y) - marge)
    zone = {"x": x0, "y": y0, "width": round(x + w) + marge - x0, "height": round(y + h) + marge - y0}
    return np.asarray(Photo.open(io.BytesIO(page.screenshot(clip=zone))).convert("RGB")).astype(int), x0, y0


def test_ce_que_le_clavier_prend_se_voit(ouvre):
    """Un élément où Tab arrive ne ressemble pas à ce qu'il est sans le clavier : chaque forme qui le prend, dans chaque famille."""
    page = ouvre()
    boites = page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.vue-item')].filter((b) => b.querySelector(PRENABLE)).map((b) => {
        const r = b.getBoundingClientRect(); return [b.id, [r.x, r.y, r.width, r.height]]; }))""".replace("PRENABLE", json.dumps(PRENABLE)))
    sans, muets, vues = Image(page, boites), [], set()
    sortes = {f"{nom}_{f}_{k}": e["kind"] for nom, lignes in TOUTES.items() for k, (_, e) in enumerate(lignes) for f in FAMILLES}
    for nom, boite in boites.items():
        if sortes.get(nom) in (None, "graph", "chart", "xy"):                  # un graphe : ses outils ne se montrent qu'à la souris
            continue
        # Le clavier vient de ce qui précède, comme en suivant la page à la touche Tab ; dans une fenêtre, où il tourne, de son titre.
        if sortes[nom] == "popup":
            page.mouse.click(boite[0] + 30, boite[1] + 12)
        else: page.evaluate("""([nom, prenable]) => { const tous = [...document.querySelectorAll(prenable)].filter((e) => e.tabIndex >= 0 && e.checkVisibility({ visibilityProperty: true }));
            const k = tous.findIndex((e) => document.getElementById(nom).contains(e)); if (k > 0) tous[k - 1].focus(); else document.activeElement.blur(); }""", [nom, PRENABLE])
        for _ in range(3):
            page.keyboard.press("Tab")
            if page.evaluate("(nom) => document.getElementById(nom).contains(document.activeElement)", nom):
                break
        avec, x0, y0 = une_zone(page, *boite, 6)
        nets = int((np.abs(avec - sans.points[y0:y0 + avec.shape[0], x0:x0 + avec.shape[1]]).max(axis=2) > 24).sum())
        if not page.evaluate("(nom) => document.getElementById(nom).contains(document.activeElement)", nom) or nets < 60:
            muets.append((nom, sortes[nom], nets))
        vues.add(sortes[nom])
    assert muets == [] and vues == PRISES, (muets, vues ^ PRISES)


def test_ce_qu_on_tient_enfonce_se_voit(ouvre):
    """Un bouton, un bouton lumineux, un bouton d'écran qu'on tient enfoncé ne ressemble pas à ce qu'il est sous la souris, relâché ; et la
    souris partie, sa valeur rendue, il est comme avant. Dans chaque famille : le bouton d'écran d'Encre, lui, n'en a jamais rien montré."""
    page, muets, vus = ouvre(), [], set()
    for e in ELEMENTS:
        touche = page.locator(f"#{e['id']} button")
        if e["kind"] not in ("button", "lit", "goto") or (e["kind"], e["design"]) == ("goto", "ink") or not touche.is_enabled():
            continue

        def au_repos():
            page.evaluate("() => { filaire.set('marche', false); filaire.set('option', false); }")
            expect(page.locator(".vue-item > .fe.on:is(.fs-button, .fs-lit)")).to_have_count(0)
            touche.hover()
            return une_zone(page, *page.locator("#" + e["id"]).bounding_box().values(), 4)[0]
        relache = au_repos()
        page.mouse.down()
        tenu = une_zone(page, *page.locator("#" + e["id"]).bounding_box().values(), 4)[0]
        page.mouse.move(2, 2)
        page.mouse.up()
        nets, reste = int((np.abs(tenu - relache).max(axis=2) > 24).sum()), int((np.abs(au_repos() - relache).max(axis=2) > 24).sum())
        if nets < 60 or reste:
            muets.append((e["id"], e["kind"], nets, reste))
        vus.add((e["kind"], e["design"]))
    assert muets == [] and vus == {*itertools.product(("button", "lit", "goto"), FAMILLES)} - {("goto", "ink")}, (muets, vus)


def test_un_bouton_rotatif_pris_a_la_souris(ouvre):
    """Un bouton rotatif qu'on prend à la souris a le clavier, sans le contour noir que le navigateur met autour d'un dessin ; pris à la touche
    Tab, il a le sien (test_ce_que_le_clavier_prend_se_voit)."""
    page, lus = ouvre(), {}
    for e in ELEMENTS:
        if e["kind"] == "knob":
            page.locator(f"#{e['id']} .fe-rotary").click()
            lus[e["design"]] = page.evaluate("() => [document.activeElement.classList.contains('fe-rotary'), getComputedStyle(document.activeElement).outlineStyle]")
    assert lus == {f: [True, "none"] for f in FAMILLES}


def test_un_bouton_qui_ne_mene_nulle_part(ouvre):
    """Un bouton dont l'écran n'existe pas est éteint, et pâle ; grisé en plus, il l'est davantage, dans chaque famille."""
    page = ouvre()
    lus = page.evaluate("""() => [...document.querySelectorAll('.fd-goto:disabled')].map((e) => { const boite = e.closest('.vue-item'), vu = () => Number(getComputedStyle(e).opacity) * Number(getComputedStyle(boite).opacity);
        const seul = vu(); boite.classList.add('fl-dimmed'); return [boite.id.split('_')[1], seul, vu()]; })""")
    assert {f for f, _, _ in lus} == set(FAMILLES) and [e for e in lus if not e[2] < 0.6 * e[1]] == [], lus


def test_le_diagramme_change_de_famille(ouvre):
    """Le nœud « Propriétés » écrit la famille d'un élément pendant que le programme tourne : un cadran, un panneau, une fenêtre sont aussitôt
    ce qu'ils seraient s'ils étaient nés avec elle, et gardent ce qu'ils montrent. Un texte vide rend celle d'office, Encre ; un nom que
    personne ne connaît aussi."""
    page = ouvre()
    dit = page.locator("#cadran .fe-dial-value").text_content()
    page.locator("#decors_ink_12").click(position={"x": 30, "y": 12})           # une autre fenêtre devant : aucune de celles-ci n'a le clavier

    def autres_que(famille):
        """Ceux dont le dessin n'est pas celui du même élément né dans cette famille. L'arrondi d'un cadran n'est pas lissé tout à fait
        de même à un autre endroit : une dizaine de points."""
        image = Image(page)
        return [nom for nom in CIBLE if ecart(image.de(nom, 4), image.de(f"{nom}_{famille}", 4), 48) > 0.1]
    assert autres_que("ink") == [] and autres_que("soft") == list(CIBLE)
    page.evaluate("filaire.set('changer', true)")
    for ecrit_, vue_ in (("neon", "neon"), ("relief", "relief"), ("", "ink"), ("desk", "desk"), ("soft", "soft"), ("chrome", "ink")):
        page.evaluate("(f) => filaire.set('famille', f)", ecrit_)
        voulues = json.dumps(de_la_famille({"design": vue_}))
        page.wait_for_function("(noms) => noms.every((n) => JSON.stringify([...document.querySelector('#' + n + ' > :is(.fe, .fd)').classList].filter((c) => c === 'fk' || c.startsWith('fk-'))) === %s)" % json.dumps(voulues.replace(" ", "")), arg=list(CIBLE))
        assert autres_que(vue_) == [], ecrit_
        assert page.locator("#cadran .fe-dial-value").text_content() == dit


# La face-avant du VI principal, dans la fenêtre du programme : une commande, un indicateur, un conteneur de trois familles, et une entrée
# qui n'en dit rien ; à chaque tour, le diagramme écrit celle de l'indicateur et du conteneur.
SUR_LA_FACE = [{"var": "tours", "x": 40, "y": 40, "design": "relief"}, {"var": "pas", "x": 40, "y": 110, "design": "neon"}, {"var": "arreter", "x": 40, "y": 180},
               {"id": "d1", "kind": "panel", "name": "Boite", "x": 220, "y": 40, "w": 180, "h": 120, "text": "Boîte", "design": "soft"},
               {"id": "d2", "kind": "panel", "name": "Autre", "x": 420, "y": 40, "w": 180, "h": 120, "text": "Autre", "design": "soft"}]


def test_dans_la_fenetre_d_une_face_avant(tmp_path, fenetre):  # noqa: F811
    """La fenêtre d'un programme qui montre la face-avant de son VI : chaque élément y a sa famille, et prend celle que le diagramme lui
    écrit ; une entrée qui n'en dit rien est en Encre."""
    noeuds, fils, variables, elements = boucle(SUR_LA_FACE)
    dedans = noeuds[0]["frames"][0]
    dedans["nodes"] += [node("kf", "const.string", 20, 480, value="desk"), prop("P", 200, 480, ["=design"], {"decor": "d1"}), prop("Q", 200, 560, ["=design"], {"var": "tours"})]
    dedans["wires"] += [wire(50, ("kf", "out"), ("P", "=design")), wire(51, ("kf", "out"), ("Q", "=design"))]
    d = avec_ihm(projet(str(tmp_path), {"Main": (noeuds, fils, variables, elements)}, nom="Face"), {"on": True, "title": "Face", "zone": {"x": 0, "y": 0, "w": 620, "h": 480}, "stop": "arreter"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    _, page, _ = fenetre(os.path.join(d, "build", "bin", "Face"), largeur=640, hauteur=500)
    for cle, famille in (("v:tours", "desk"), ("d:d1", "desk"), ("d:d2", "soft"), ("v:pas", "neon")):
        expect(page.locator(f'.face-item[data-key="{cle}"] > :is(.fe, .fd)')).to_have_class(re.compile(rf"\bfk fk-{famille}\b"))
    assert page.locator('.face-item[data-key="v:arreter"] > .fe').evaluate("(e) => [...e.classList].filter((c) => c.startsWith('fk'))") == []


# --- sur le canevas de l'éditeur ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("famille", FAMILLES[1:])
def test_ce_qu_une_forme_se_regle_se_voit_dans_sa_famille(atelier, famille):  # noqa: F811
    """Une police, une taille, un fond, une bordure, un arrondi, un état passent devant ce que sa famille donne à un élément : chaque réglage
    que prend une forme se voit sur elle, et aucun autre — ce que tests/test_ui_apparence.py dit d'Encre."""
    srv, page, _ = atelier
    ecarts, essayes = reglages_vus(srv, page, famille)
    assert ecarts == [] and essayes == 12 * len([1 for forme in {**TABLE["forms"], **TABLE["decors"]}.values() if "design" in forme["keys"]]), (essayes, ecarts)


def test_l_encre_va_au_fond_qu_on_regle(atelier):  # noqa: F811
    """Un fond qu'on règle donne leur encre à toutes les lettres qui s'y écrivent, dans chaque famille : celles d'un bouton lumineux allumé, le
    petit dossier au bout d'un champ."""
    srv, page, _ = atelier
    items = [{"id": f"{nom}_{f}", "kind": forme, "x": 20 + 180 * k, "y": 20 + 60 * r, "w": 160, "design": f, **reglages}
             for r, (nom, forme, reglages) in enumerate((("clair", "lit", {"var": "arreter", "text": "Pompe", "fill": "#ffe08a"}), ("sombre", "text", {"var": "chemin", "browse": "open", "fill": "#101820"})))
             for k, f in enumerate(FAMILLES)]
    dessine_dans(srv, page, {"format": 13, "window": {"w": 960, "h": 480}, "items": items}, vis={"Main": ([], [], [var("arreter", "arrêter", "bool", "in", True), var("chemin", "chemin", "string", "in", "abc")])})
    for theme in ("light", "dark"):
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
        lus = page.locator(".vd-sheet .vue-item").evaluate_all("(l) => Object.fromEntries(l.map((b) => [b.dataset.key, getComputedStyle(b.querySelector('.fe-lit, .fe-browse')).color]))")
        assert {f: lus["clair_" + f] for f in FAMILLES} == dict.fromkeys(FAMILLES, "rgb(24, 34, 46)"), (theme, lus)
        assert {f: lus["sombre_" + f] for f in FAMILLES} == dict.fromkeys(FAMILLES, "rgb(230, 234, 239)"), (theme, lus)


# --- dans l'onglet « IHM » ------------------------------------------------------------------------------------------------------------

def nees(d):
    """La famille qu'un modèle enregistré dit de chaque élément ; None : il n'en dit rien."""
    return {e["id"]: e.get("design") for e in sur_le_disque(d)["items"]}


def classes(page, nom):
    """Les classes de famille du dessin d'un élément du canevas."""
    return pose(page, nom).locator(":scope > :is(.fe, .fd)").evaluate("(e) => [...e.classList].filter((c) => c === 'fk' || c.startsWith('fk-'))")


def test_un_element_neuf_nait_en_moderne(atelier):  # noqa: F811
    """Chaque ligne de la palette, une forme ou une variable, et « Poser les entrées et les sorties » donnent un élément de la famille
    Moderne ; ce qui n'a pas de famille — un texte, un cadre, un trait, une image — n'en dit rien. L'élément d'avant garde son dessin, et la
    vue enregistrée ne dit rien de plus de lui, même déplacé ; sa copie garde le même."""
    srv, page, _ = atelier
    ancien = {"id": "ancien", "kind": "slider", "var": "pas", "x": 20, "y": 20, "max": 10}
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 1200, "h": 900}, "items": [ancien]})
    assert classes(page, "ancien") == []
    lignes = page.locator(".vd-side .vd-pal[data-kind]")
    formes = lignes.evaluate_all("(l) => l.map((e) => e.dataset.kind)")
    for k in range(len(formes)):
        lignes.nth(k).click()
        expect(page.locator(".vd-sheet .vue-item")).to_have_count(k + 2)
    page.locator('.vd-side .vd-pal[data-var="gain"]').click()
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(len(formes) + 2)
    page.locator('.vd-side [data-key="vd-all"]').click()
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(len(formes) + 6)                                      # « arrêter », « total », « produit », « tours »
    enregistre(page)
    items = sur_le_disque(d)["items"]
    mal = [e for e in items if e["id"] != "ancien" and e.get("design") != (None if e["kind"] in SANS_FAMILLE else "soft")]
    posees = {e["kind"] for e in items}
    assert mal == [] and len(items) == len(formes) + 6 and posees == ({*TABLE["forms"], *TABLE["decors"]} - {"group", "select"}), (mal, posees)
    assert next(e for e in items if e["id"] == "ancien") == ancien
    assert {nom: classes(page, nom) for nom in ("champ1", "voyant1", "cadran1")} == {nom: ["fk", "fk-soft"] for nom in ("champ1", "voyant1", "cadran1")}


def test_une_copie_garde_sa_famille(atelier):  # noqa: F811
    """Une vue d'avant ne dit la famille de personne, et tout y est en Encre : la déplacer, l'enregistrer n'y ajoute rien. Une copie, un double
    ont la famille de leur modèle, dite ou non."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 640, "h": 480}, "items": [
        {"id": "gain", "kind": "slider", "var": "gain", "x": 20, "y": 20}, {"id": "pas", "kind": "slider", "var": "pas", "x": 20, "y": 120, "design": "neon"}]})
    choisit(page, "gain")
    page.keyboard.press("ArrowRight")
    enregistre(page)
    assert nees(d) == {"gain": None, "pas": "neon"} and sur_le_disque(d)["items"][0] == {"id": "gain", "kind": "slider", "var": "gain", "x": 30, "y": 20}
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(3)
    choisit(page, "pas")
    page.keyboard.press("Control+d")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(4)
    enregistre(page)
    lues = nees(d)
    assert sorted(lues.values(), key=str) == [None, None, "neon", "neon"], lues
    assert {nom: classes(page, nom) for nom in lues} == {nom: de_la_famille({"design": f or "ink"}) for nom, f in lues.items()}


ECHANTILLONS = """() => [...document.querySelectorAll('#inspector [data-key$="-design"] > button')].map((b) => {
    const t = b.querySelector('.fe-switch'), s = getComputedStyle(t), k = getComputedStyle(t.querySelector('.fe-knob'));
    return [b.ariaLabel, b.ariaChecked, [s.backgroundColor, s.backgroundImage, s.borderTopWidth, s.borderTopColor, s.borderTopLeftRadius, s.boxShadow, k.backgroundColor, k.backgroundImage, k.boxShadow, k.width].join(' '), b.offsetWidth > 20 && t.getBoundingClientRect().width > 15]; })"""


def test_la_galerie_des_familles(atelier):  # noqa: F811
    """En tête de l'apparence d'un élément, cinq échantillons : le même interrupteur, dessiné par chaque famille, dans les deux thèmes. Un clic
    en choisit une, les flèches aussi ; le canevas suit, Ctrl+Z revient. La famille choisie s'écrit toujours, Encre comprise. Un texte n'en a
    pas."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 640, "h": 480}, "items": [
        {"id": "gain", "kind": "slider", "var": "gain", "x": 20, "y": 20}, {"id": "titre", "kind": "label", "x": 20, "y": 120, "text": "Banc"}]})
    choisit(page, "titre")
    expect(fiche(page, "vi-look")).to_have_count(1)
    assert fiche(page, "vi-design").count() == 0
    choisit(page, "gain")
    expect(fiche(page, "vi-design")).to_have_count(1)
    vus = {}
    for theme, nom in THEMES.items():
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", nom)
        lus = page.evaluate(ECHANTILLONS)
        assert [(e[0], e[1], e[3]) for e in lus] == [(n, "true" if n == "Encre" else "false", True) for n in NOMS.values()], lus
        assert len({e[2] for e in lus}) == 5, (theme, lus)
        vus[theme] = [e[2] for e in lus]
    assert vus["clair"] != vus["sombre"]
    page.evaluate("() => { delete document.documentElement.dataset.theme; }")
    ordre = page.evaluate("() => [...document.querySelectorAll('#inspector [data-key]')].map((e) => e.dataset.key)")
    assert ordre[ordre.index("vi-look") + 1:][:7] == ["vi-design", *("vi-design-" + f for f in FAMILLES), "vi-font"]
    for famille in ("relief", "desk"):
        fiche(page, "vi-design-" + famille).click()
        expect(fiche(page, "vi-design-" + famille)).to_have_attribute("aria-checked", "true")
        assert classes(page, "gain") == ["fk", "fk-" + famille]
    page.keyboard.press("ArrowRight")                                                                               # du Pupitre au Néon
    expect(fiche(page, "vi-design-neon")).to_have_attribute("aria-checked", "true")
    assert page.evaluate("document.activeElement.dataset.key") == "vi-design-neon"
    page.keyboard.press("ArrowRight")                                                                               # puis à Encre, de l'autre bout
    expect(fiche(page, "vi-design-ink")).to_have_attribute("aria-checked", "true")
    assert classes(page, "gain") == []
    enregistre(page)
    assert nees(d) == {"gain": "ink", "titre": None}
    page.keyboard.press("Control+z")
    expect(fiche(page, "vi-design-neon")).to_have_attribute("aria-checked", "true")
    assert classes(page, "gain") == ["fk", "fk-neon"]
    for _ in range(3):
        page.keyboard.press("Control+z")
    expect(fiche(page, "vi-design-ink")).to_have_attribute("aria-checked", "true")
    enregistre(page)
    assert nees(d) == {"gain": None, "titre": None}                                                                 # comme elle était : rien n'en est dit


def test_une_famille_pour_plusieurs_elements(atelier):  # noqa: F811
    """Plusieurs éléments choisis : la galerie dit leur famille s'ils ont la même, et rien sinon. Celle qu'on y choisit va à tous ceux qui en
    ont une, d'un seul geste ; un texte choisi avec eux reste comme il est."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 640, "h": 480}, "items": [
        {"id": "gain", "kind": "slider", "var": "gain", "x": 20, "y": 20}, {"id": "tours", "kind": "gauge", "var": "tours", "x": 300, "y": 20, "design": "desk"},
        {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 120, "design": "desk"}, {"id": "titre", "kind": "label", "x": 20, "y": 220, "text": "Banc"}]})
    enfoncees = lambda: page.locator('#inspector [data-key="vw-design"] > button[aria-checked="true"]').evaluate_all("(l) => l.map((e) => e.dataset.key)")      # noqa: E731
    choisit(page, "tours")
    choisit_aussi(page, "arret")
    expect(fiche(page, "vw-design")).to_have_count(1)
    assert enfoncees() == ["vw-design-desk"]
    choisit_aussi(page, "titre", "gain")
    assert enfoncees() == [] and fiche(page, "vw-design-ink").get_attribute("tabindex") == "0"
    fiche(page, "vw-design-neon").click()
    expect(fiche(page, "vw-design-neon")).to_have_attribute("aria-checked", "true")
    assert {nom: classes(page, nom) for nom in ("gain", "tours", "arret", "titre")} == {**{nom: ["fk", "fk-neon"] for nom in ("gain", "tours", "arret")}, "titre": []}
    enregistre(page)
    assert nees(d) == {"gain": "neon", "tours": "neon", "arret": "neon", "titre": None}
    page.keyboard.press("Control+z")
    expect(fiche(page, "vw-design-neon")).to_have_attribute("aria-checked", "false")
    assert {nom: classes(page, nom) for nom in ("gain", "tours", "arret")} == {"gain": [], "tours": ["fk", "fk-desk"], "arret": ["fk", "fk-desk"]}


HABILLEE = {"format": 3, "window": {"w": 520, "h": 460}, "screens": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}], "items": [
    {"id": "aller", "kind": "goto", "x": 20, "y": 340, "w": 120, "to": "deux", "text": "Suite", "design": "neon"}, {"id": "barre", "kind": "nav", "x": 160, "y": 340, "w": 200, "design": "desk"},
    {"id": "gain", "kind": "slider", "var": "gain", "x": 20, "y": 20, "design": "soft"}, {"id": "tours", "kind": "gauge", "var": "tours", "x": 300, "y": 20, "design": "relief", "fill": "#fff3b0"},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 120, "design": "neon", "text": "Arrêter"}, {"id": "boite", "kind": "panel", "x": 20, "y": 200, "w": 200, "h": 120, "text": "Boîte", "design": "desk"},
    {"id": "ancien", "kind": "field", "var": "produit", "x": 300, "y": 220}, {"id": "inconnu", "kind": "field", "var": "total", "x": 300, "y": 300, "design": "chrome"}]}
PORTEES = """() => Object.fromEntries([...document.querySelectorAll('#filaire-feuille .vue-item')].map((b) => { const e = b.querySelector(':scope > .fe, :scope > .fd'), r = b.getBoundingClientRect();
    const dedans = b.querySelector('.fe-range, .fe-case-0, .fe-key, .fd-panel-title, .fe-box, .fd-nav-tab') ?? e, s = getComputedStyle(dedans);
    return [b.id, [[...e.classList].filter((c) => c === 'fk' || c.startsWith('fk-')), [r.width, r.height], [s.backgroundColor, s.backgroundImage, s.borderTopColor, s.borderTopWidth, s.color, s.stopColor, s.boxShadow]]]; }))"""


def test_dans_l_apercu_et_dans_une_page_reprise(atelier):  # noqa: F811
    """L'aperçu d'une vue donne à chacun sa famille ; un nom que personne ne connaît se dessine en Encre. « Reprendre la page à la main… »
    l'écrit avec les autres réglages d'un élément, et la page reprise a le même dessin."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, HABILLEE)
    dessinee = apercu(page).evaluate(PORTEES)
    assert {nom: vu[0] for nom, vu in dessinee.items()} == {"gain": ["fk", "fk-soft"], "tours": ["fk", "fk-relief"], "arret": ["fk", "fk-neon"], "boite": ["fk", "fk-desk"], "ancien": [], "inconnu": [], "aller": ["fk", "fk-neon"], "barre": ["fk", "fk-desk"]}
    montre(page, "Dessin")
    reprend(page)
    ecrite = fichier(d, "index.html")
    assert [ecrite.count(f'"design":"{f}"') for f in ("soft", "relief", "neon", "desk", "chrome")] == [1, 1, 1, 1, 1], ecrite[-3000:]
    assert apercu(page).evaluate(PORTEES) == dessinee


# --- sur la face-avant d'un VI ------------------------------------------------------------------------------------------------------------------

VUES = """() => Object.fromEntries([...document.querySelectorAll('.face-item')].map((b) => [b.dataset.key, [...b.querySelector(':scope > .fe, :scope > .fd').classList].find((c) => c.startsWith('fk-')) ?? '']))"""


def enregistrees(srv, nom):
    """Les éléments qu'enregistre la face-avant d'un VI."""
    return (saved_vi(srv, nom, "Main").get("panel") or {}).get("items", [])


def test_une_face_avant_neuve(app):  # noqa: F811
    """Sur une face-avant où l'on n'a rien posé ni réglé, les entrées et les sorties se montrent d'elles-mêmes, en Moderne, et le VI n'en dit
    rien. Le premier geste qui en écrit une écrit la famille de toutes, dans l'ordre des variables : aucune ne change de dessin. Annulé, il ne
    reste rien ; et rien de ce qui se ferait puis se déferait à la main ne reste non plus."""
    srv, page = app
    ecrit(srv, page, "Neuve", {"Main": boucle([])})
    # Une entrée de plus sur le diagramme : elle s'y montre comme les autres, et le VI n'en dit rien non plus.
    place(page, "Entrée du VI", 620, 420, "debit")
    save(page)
    assert enregistrees(srv, "Neuve") == []
    face(page)
    entrees = [v["id"] for v in saved_vi(srv, "Neuve", "Main")["variables"] if v["scope"] != "local"]
    expect(page.locator(".face-item")).to_have_count(len(entrees))
    assert page.evaluate(VUES) == {"v:" + v: "fk-soft" for v in entrees} and len(entrees) >= 6
    modifier(page)
    choisit_sur_la_face(page, "gain")
    expect(page.locator('#inspector [data-key="fa-design-soft"]')).to_have_attribute("aria-checked", "true")
    regle_la_face(page, "unit", "bar")
    expect(item(page, "gain").locator(".fe-body")).to_contain_text("bar")
    assert page.evaluate(VUES) == {"v:" + v: "fk-soft" for v in entrees}
    save(page)
    assert sorted(enregistrees(srv, "Neuve"), key=lambda e: entrees.index(e["var"])) == [{"var": v, "design": "soft", **({"unit": "bar"} if v == "gain" else {})} for v in entrees], enregistrees(srv, "Neuve")
    regle_la_face(page, "unit", "")
    save(page)
    assert enregistrees(srv, "Neuve") == [], enregistrees(srv, "Neuve")                                             # défait à la main : la face-avant est comme neuve
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    expect(item(page, "gain").locator(".fe-body")).not_to_contain_text("bar")
    save(page)
    assert enregistrees(srv, "Neuve") == [] and page.evaluate(VUES) == {"v:" + v: "fk-soft" for v in entrees}
    # Choisir une famille est un geste comme un autre.
    choisit_sur_la_face(page, "gain")
    page.locator('#inspector [data-key="fa-design-ink"]').click()
    expect(page.locator('#inspector [data-key="fa-design-ink"]')).to_have_attribute("aria-checked", "true")
    assert page.evaluate(VUES) == {"v:" + v: "" if v == "gain" else "fk-soft" for v in entrees}
    save(page)
    assert {e["var"]: e["design"] for e in enregistrees(srv, "Neuve")} == {v: "ink" if v == "gain" else "soft" for v in entrees}
    # Un texte posé le premier : il reste, et la famille de chaque entrée, de chaque sortie s'écrit avec lui ; même celle d'une sortie que
    # rien ne relie encore : on ne connaît pas son type, elle ne se montre pas, et elle viendra en Moderne comme les autres.
    ecrit(srv, page, "Titrée", {"Main": boucle([])})
    place(page, "Sortie du VI", 620, 420, "reste")
    save(page)
    toutes = [v for v in saved_vi(srv, "Titrée", "Main")["variables"] if v["scope"] != "local"]
    assert [v["name"] for v in toutes if v["type"] == "auto"] == ["reste"]
    entrees = [v["id"] for v in toutes]
    face(page)
    expect(page.locator(".face-item")).to_have_count(len(entrees) - 1)
    modifier(page)
    page.locator('.vd-side .vd-pal[data-kind="label"]').first.click()
    expect(page.locator(".face-item")).to_have_count(len(entrees))
    save(page)
    ecrites = enregistrees(srv, "Titrée")
    assert [e["kind"] for e in ecrites if "kind" in e] == ["text"] and {e["var"]: e["design"] for e in ecrites if "var" in e} == {v: "soft" for v in entrees}, ecrites
    # Montrer la face-avant dans l'IHM du programme est un réglage de la face-avant : même si tout y est en Moderne, il s'écrit.
    ecrit(srv, page, "Montrée", {"Main": boucle([])})
    entrees = [v["id"] for v in saved_vi(srv, "Montrée", "Main")["variables"] if v["scope"] != "local"]
    face(page)
    page.locator("#face-ihm").check()
    save(page)
    assert enregistrees(srv, "Montrée") == [{"var": v, "design": "soft"} for v in entrees] and page.evaluate(VUES) == {"v:" + v: "fk-soft" for v in entrees}


def test_une_face_avant_deja_faite(app):  # noqa: F811
    """Une face-avant d'avant garde son dessin : rien n'y dit de famille, tout y est en Encre, et l'enregistrer n'y ajoute rien. Une entrée posée
    ensuite sur le diagramme y arrive en Moderne, un élément posé depuis la palette aussi. « Tout remettre en place », qui n'y laisse rien, ne
    redessine personne non plus."""
    srv, page = app
    posee = [{"var": "gain", "x": 40, "y": 40, "style": "slider"}, {"var": "tours", "x": 300, "y": 40}]
    ecrit(srv, page, "Faite", {"Main": boucle(posee)})
    entrees = [v["id"] for v in saved_vi(srv, "Faite", "Main")["variables"] if v["scope"] != "local"]
    face(page)
    assert set(page.evaluate(VUES).values()) == {""}
    modifier(page)
    choisit_sur_la_face(page, "tours")
    page.keyboard.press("ArrowRight")
    save(page)
    assert enregistrees(srv, "Faite") == [posee[0], {**posee[1], "x": 310}]
    # Une entrée de plus, sur le diagramme.
    page.keyboard.press("Control+e")
    expect(page.locator("#canvas")).to_be_visible()
    place(page, "Entrée du VI", 620, 420, "debit")
    page.keyboard.press("Control+e")
    expect(page.locator(".face-item")).to_have_count(len(entrees) + 1)
    vues = page.evaluate(VUES)
    neuve, = set(vues) - {"v:" + v for v in entrees}
    assert vues == {**{"v:" + v: "" for v in entrees}, neuve: "fk-soft"}
    save(page)
    assert enregistrees(srv, "Faite") == [posee[0], {**posee[1], "x": 310}, {"var": neuve[2:], "design": "soft"}]
    # Une forme de la palette, qui crée sa variable ; un panneau ; un texte, qui n'a pas de famille.
    for sorte in ("gauge", "panel", "label"):
        page.locator(f'.vd-side .vd-pal[data-kind="{sorte}"]').first.click()
    expect(page.locator(".face-item")).to_have_count(len(entrees) + 4)
    save(page)
    avant = {"v:gain", "v:tours", neuve}
    assert {(e.get("style") or e.get("kind"), e.get("design")) for e in enregistrees(srv, "Faite") if "v:" + e.get("var", "") not in avant} == {("gauge", "soft"), ("panel", "soft"), ("text", None)}, enregistrees(srv, "Faite")


def test_ce_qu_on_pose_sans_la_palette_des_formes(app):  # noqa: F811
    """Sur une face-avant déjà faite, ce que pose le menu de la feuille naît aussi en Moderne : un panneau, une fenêtre, une variable locale, en
    indicateur ou en commande ; de même une variable prise dans la liste des variables du VI. Ce qui y était garde son dessin."""
    srv, page = app
    ecrit(srv, page, "Menu", {"Main": boucle([{"var": "gain", "x": 40, "y": 40}, {"var": "pas", "hidden": True}])})
    face(page)
    for nom, y in (("Ajouter un panneau", 60), ("Ajouter une fenêtre", 300), ("Poser « mémo » en indicateur", 420), ("Poser « seuil » en commande", 500)):
        page.locator(".face-sheet").click(button="right", position={"x": 620, "y": y})
        page.get_by_role("menuitem", name=nom, exact=True).click()
        expect(page.locator(".menu")).to_have_count(0)
    attendu = {"gain": None, "pas": None, "panel": "soft", "popup": "soft", "memo": "soft", "seuil": "soft"}
    familles_lues = lambda: {e.get("kind") or e["var"]: e.get("design") for e in enregistrees(srv, "Menu")}      # noqa: E731
    save(page)
    assert familles_lues() == attendu
    # Les deux dernières, retirées, puis prises dans la liste.
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    for v in ("memo", "seuil"):
        expect(page.locator(f'.face-item[data-key="v:{v}"]')).to_have_count(0)
        page.locator(f'.vd-pal[data-var="{v}"]').click()
        expect(page.locator(f'.face-item[data-key="v:{v}"]')).to_have_count(1)
    save(page)
    assert familles_lues() == attendu


def test_tout_remettre_en_place(app):  # noqa: F811
    """« Tout remettre en place » retire d'une face-avant d'avant les places qu'on avait données : il n'y reste rien, et une face-avant où rien
    n'est écrit se montre en Moderne. Ses éléments gardent pourtant leur dessin : leur famille s'écrit."""
    srv, page = app
    ecrit(srv, page, "Remise", {"Main": boucle([{"var": "gain", "x": 400, "y": 40}, {"var": "tours", "x": 300, "y": 240}])})
    entrees = [v["id"] for v in saved_vi(srv, "Remise", "Main")["variables"] if v["scope"] != "local"]
    face(page)
    modifier(page)
    page.locator(".face-sheet").click(button="right", position={"x": 700, "y": 420})
    page.get_by_role("menuitem", name="Tout remettre en place").click()
    expect(item(page, "gain")).not_to_have_css("left", "400px")
    assert page.evaluate(VUES) == {"v:" + v: "" for v in entrees}
    save(page)
    assert sorted(enregistrees(srv, "Remise"), key=lambda e: entrees.index(e["var"])) == [{"var": v, "design": "ink"} for v in entrees]
    page.keyboard.press("Control+z")
    expect(item(page, "gain")).to_have_css("left", "400px")
    save(page)
    assert enregistrees(srv, "Remise") == [{"var": "gain", "x": 400, "y": 40}, {"var": "tours", "x": 300, "y": 240}]


# --- l'aide ---------------------------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_les_familles(app):  # noqa: F811
    """« Face-avant » nomme les cinq familles, dit où les choisir et laquelle ont les éléments neufs ; « Dessiner l'IHM » y renvoie."""
    _, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("« Design »", *("« " + n + " »" for n in NOMS.values())):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    expect(aide.locator(".help-body")).to_contain_text("« Design »")
