"""L'état et l'apparence des éléments d'une IHM, à l'écran. Chaque réglage qu'une forme prend d'après la table se voit, et
aucun autre : c'est ce qui tient la feuille de style d'accord avec la table. Dans la fenêtre d'un programme, jouée par
Chromium : un élément grisé est pâli, ne se règle plus et garde sa valeur à jour ; un élément invisible ne se voit pas et
garde sa place ; la police, la taille, la graisse, l'italique et la couleur des lettres, la couleur du libellé, le fond, la
bordure — sa couleur, son épaisseur, son arrondi —, l'encre que les lettres prennent d'elles-mêmes sur un fond réglé, dans
les deux thèmes. Dans l'éditeur : « État » et « Apparence » dans la fiche d'un élément de l'onglet « IHM », la police
qu'on nomme, la fiche de plusieurs éléments choisis ; les mêmes sur la face-avant d'un VI, qui s'exécute avec eux ; une
page reprise à la main, qui les garde ; l'aide.

Ce que la table dit de ces réglages et ce que le cœur en garde sont dans tests/test_elements.py ; ce qu'ils posent sur un
élément (web/js/scale.js, lookOf), dans tests/editeur.test.mjs.

    python3 -m pytest tests/test_ui_apparence.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_face_avant import TYPES, boucle, projet
from test_ui import app, box_of, browser, saved_vi  # noqa: F401
from test_ui_elements import DESIGN, cles, recopie, regle_la_face
from test_ui_face_avant import choisit as choisit_sur_la_face
from test_ui_face_avant import cadre, ecrit, execute, face, item, modifier, utiliser
from test_ui_structures import save
from test_ui_vue_apercu import apercu
from test_ui_vue_dessinee import ARBRE, choisit, choisit_aussi, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, pose, pourquoi, regle, sur_le_disque
from test_ui_vue_reprise import reprend
from test_ui_vue_style import fichier, montre
from test_ui_vue_web import atelier, fenetre, sans_fenetre  # noqa: F401
from test_variables import var
from test_vue_web import POINT_PNG, ressource, vue

TABLE = json.loads(ressource("resources/ihm.elements.json").decode("utf-8"))
# Les réglages d'état et d'apparence, dans l'ordre où une fiche les montre (tests/test_elements.py dit ce qu'en dit la table).
ETAT = ["dimmed", "invisible"]
APPARENCE = ["font", "size", "bold", "italic", "ink", "labelInk", "fill", "border", "borderWidth", "radius"]
REGLES = ["rules", "rule-add"]   # dessous, ce qui y suit une valeur : tests/test_ui_regles.py
# Sous « Apparence », ces réglages ont un nom plus court que celui de la table : le nom entier ouvre leur explication.
COURTS = {"size": "Taille", "ink": "Lettres", "labelInk": "Libellé", "fill": "Fond", "border": "Bordure", "borderWidth": "Épaisseur"}
POLICES = ["D'office", "Sans empattements", "À empattements", "À chasse fixe", "Autre…"]
NOMMEES = ["Vert", "Rouge", "Orange", "Bleu", "Autre…"]
SERIF = 'Georgia, "Times New Roman", Times, serif'


def a_la_classe(classe):
    """Une boîte porte cette classe, et pas seulement une classe qui commence comme elle (« fl-edge », « fl-edge-w »)."""
    return re.compile(rf"(^|\s){re.escape(classe)}(\s|$)")


# --- chaque réglage d'une forme se voit -------------------------------------------------------------------------------------------

# Un VI qui n'a que des variables, une par sorte de forme ; et la variable de chaque forme.
VARIABLES = [var("cb", "marche", "bool", "in", False), var("ib", "alarme", "bool", "out", False), var("cn", "consigne", "f64", "in", 5), var("in", "mesure", "f64", "out", 0),
             var("ce", "teinte", "Couleur", "in"), var("cp", "point", "Point", "in"), var("cs", "nom", "string", "in", "abc"), var("il", "courbe", "f64[]", "out", [1.5, 2.5, 4]),
             var("ix", "points", "Point[]", "out"), var("ii", "photo", "image", "out"), var("is", "page", "string", "out")]
VARIABLE = {"button": "cb", "switch": "cb", "check": "cb", "rocker": "cb", "toggle": "cb", "lit": "cb", "led": "ib", "field": "cn", "slider": "cn", "knob": "cn", "bar": "in",
            "gauge": "in", "tank": "in", "thermo": "in", "big": "in", "chart": "in", "select": "ce", "group": "cp", "text": "cs", "list": "il", "graph": "il", "xy": "ix",
            "table": "il", "tree": "cs", "seven": "in", "clock": "in", "picture": "ii", "files": "cs", "web": "is"}
# Ce qu'il faut à une forme pour avoir quelque chose à montrer.
GARNI = {"button": {"text": "Marche"}, "lit": {"text": "Marche"}, "label": {"text": "Titre"}, "frame": {"text": "Cadre", "w": 200, "h": 120}, "goto": {"to": "+1", "text": "Suite"},
         "line": {"w": 200}, "shape": {"w": 140, "h": 90}, "web": {"url": "aide/index.html"},
         "image": {"src": "point.png", "w": 60, "h": 60}, "html": {"html": "<p>Bonjour</p>", "w": 120, "h": 40}, "bar": {"scale": True},
         "panel": {"text": "Panneau", "w": 200, "h": 120}, "tabs": {"pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}], "w": 200, "h": 120},
         "menu": {"menus": [{"id": "un", "title": "Un", "items": [{"id": "article", "title": "Article"}]}, {"id": "deux", "title": "Deux"}], "w": 200, "h": 30},
         "tree": {"nodes": [{"id": "abc", "title": "Abc", "open": True, "items": [{"id": "def", "title": "Def"}]}, {"id": "ghi", "title": "Ghi"}]}}
# La valeur d'essai de chaque réglage ; « Gras » se règle à l'inverse de ce que la forme vaut d'office.
VALEUR = {"dimmed": True, "invisible": True, "font": "serif", "size": 22, "italic": True, "ink": "#c00000", "labelInk": "#c00000", "fill": "#ffe08a", "border": "#c00000",
          "borderWidth": 5, "radius": 11}                     # aucune famille de design ne donne cet arrondi
# Un arrondi ne se voit que sur un fond ou une bordure ; une épaisseur, que sur une bordure : ce à quoi on les compare.
SUR = {"radius": {"fill": "#d0e8ff", "border": "#204060", "borderWidth": 2}, "borderWidth": {"border": "#204060"}}

# Ce qu'une boîte du canevas peint, lu sur chacune de ses balises : ses lettres là où il y en a, ses bordures, son fond,
# ses coins, son ombre, son contour, les traits et les teintes d'un dessin, l'image d'un graphe, ce que la feuille ajoute devant et
# derrière une balise ; et, de sa boîte à chaque balise, ce qui pâlit ou cache. Ni ses classes ni ses variables : seulement ce
# qu'elles donnent.
PEINT = """async () => {
  const arbre = %s;
  await new Promise((suite) => requestAnimationFrame(() => requestAnimationFrame(suite)));      // un graphe se dessine à l'image suivante
  const peint = (boite) => {
    const lignes = [];
    const va = (e, chemin) => {
      const s = getComputedStyle(e);
      const ici = chemin + '|' + [s.opacity, s.visibility, s.filter].join(',');
      const l = [];
      if ([...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) || ['INPUT', 'SELECT', 'TEXTAREA', 'OUTPUT'].includes(e.tagName)) {
        l.push('lettres', s.color, s.fontFamily, s.fontSize, s.fontWeight, s.fontStyle);
      }
      const bords = ['Top', 'Right', 'Bottom', 'Left'].filter((c) => s['border' + c + 'Style'] !== 'none' && parseFloat(s['border' + c + 'Width']) > 0);
      for (const c of bords) l.push('bord', s['border' + c + 'Color'], s['border' + c + 'Width']);
      const fond = s.backgroundColor !== 'rgba(0, 0, 0, 0)' || s.backgroundImage !== 'none';
      if (fond) l.push('fond', s.backgroundColor, s.backgroundImage);
      if (bords.length || fond || e.tagName === 'IMG') l.push('coins', s.borderTopLeftRadius, s.borderTopRightRadius, s.borderBottomLeftRadius, s.borderBottomRightRadius);
      if (s.boxShadow !== 'none') l.push('ombre', s.boxShadow);
      if (s.outlineStyle !== 'none') l.push('contour', s.outlineColor, s.outlineWidth, s.outlineStyle);
      if (e instanceof SVGGeometryElement || e.tagName === 'text') l.push('trait', s.fill, s.stroke, s.strokeWidth, e.tagName === 'text' ? [s.fontFamily, s.fontSize, s.fontWeight, s.fontStyle].join(',') : e.getAttribute('d'));
      if (e.tagName === 'stop') l.push('teinte', s.stopColor);
      if (e.tagName === 'CANVAS') l.push('image', e.toDataURL());
      for (const ou of ['::before', '::after']) {
        const p = getComputedStyle(e, ou);
        if (p.content !== 'none' && p.content !== 'normal') l.push(ou, p.backgroundColor, p.backgroundImage, p.borderTopColor, p.borderTopWidth, p.borderTopLeftRadius, p.boxShadow);
      }
      if (l.length) lignes.push(ici + '|' + e.tagName + '|' + l.join(',').replace(/url\\("#[^"]*"\\)/g, 'un de ses dégradés'));      // leur nom est à lui
      for (const enfant of e.children) va(enfant, ici);
    };
    va(boite, '');
    return lignes.join('\\n');
  };
  return Object.fromEntries([...arbre.querySelectorAll('.vd-sheet .vue-item')].map((b) => [b.dataset.key, peint(b)]));
}""" % ARBRE


def reglages_vus(srv, page, famille=None):
    """Pose chaque forme et chaque décor sur le canevas d'une vue — ceux qui ont une famille de design, si l'on en donne une, et dans
    cette famille (tests/test_ui_familles.py) — : une fois nu, puis une fois par réglage. Rend ce qui ne va pas — la forme, le réglage,
    pourquoi — et combien de réglages ont été essayés."""
    items, cas = [], []
    lignes = {nom: ligne for nom, ligne in {**TABLE["forms"], **TABLE["decors"]}.items() if famille is None or "design" in ligne["keys"]}
    for rang, (forme, ligne) in enumerate(lignes.items()):
        prend = (set(ligne["keys"]) | set(TABLE["common"])) - set(ligne.get("without", []))
        colonne = [0]

        def pose_(nom, reglages):
            e = {"id": f"{forme}_{nom}", "kind": forme, "screen": "e1", "x": 20 + 260 * colonne[0], "y": 20 + 260 * rang, **GARNI.get(forme, {}), **({"design": famille} if famille else {}), **reglages}
            if forme in TABLE["forms"]:
                e["var"] = VARIABLE[forme]
            items.append(e)
            colonne[0] += 1
            return e["id"]
        nus = {cle: pose_("sur_" + cle, fond) for cle, fond in SUR.items()}
        nus[""] = pose_("nu", {})
        for cle in ETAT + APPARENCE:
            valeur = (not ligne.get("defaults", {}).get("bold", TABLE["keys"]["bold"]["default"])) if cle == "bold" else VALEUR[cle]
            cas.append((forme, cle, cle in prend, nus.get(cle, nus[""]), pose_(cle, {**SUR.get(cle, {}), cle: valeur})))
    assert sorted(VARIABLE) == sorted(TABLE["forms"])                                               # une forme de plus dans la table a sa variable ici
    modele = {"format": 8, "window": {"w": 640, "h": 480}, "screens": [{"id": "e1", "title": "Un"}, {"id": "e2", "title": "Deux"}], "items": items}
    dessine_dans(srv, page, modele, {"point.png": POINT_PNG}, vis={"Main": ([], [], VARIABLES)}, types=TYPES)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(len(items))
    lu = page.evaluate(PEINT)
    return [(forme, cle, "la table le donne, il ne se voit pas" if prend else "il se voit, la table ne le donne pas")
            for forme, cle, prend, nu, regle_ in cas if (lu[nu] != lu[regle_]) != prend], len(cas)


def test_chaque_reglage_que_prend_une_forme_se_voit(atelier):
    """La table dit, pour chaque forme et chaque décor, ce qu'il prend de l'état et de l'apparence ; la feuille de style
    le dessine. Ici, chaque forme est posée sur le canevas d'une vue une fois nue, puis une fois par réglage : ce qu'elle
    peint change avec un réglage qu'elle prend, et ne change pas avec un réglage qu'elle ne prend pas — une forme qui
    gagne un réglage dans la table sans que la feuille le dessine, ou l'inverse, fait échouer cet essai. Ce que toutes ont,
    sauf une, la table le dit à cette ligne (« without ») : une fenêtre est ouverte ou fermée, jamais invisible. Un arrondi
    se compare sur un fond et une bordure, une épaisseur sur une bordure : seuls, ils ne se voient pas."""
    srv, page, _ = atelier
    ecarts, essayes = reglages_vus(srv, page)
    assert ecarts == [] and essayes == 12 * (len(TABLE["forms"]) + len(TABLE["decors"]))


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

# « régime » suit « consigne » (12,5 au départ), « alarme » suit « marche ». À gauche l'état, au milieu les lettres, à
# droite le fond et la bordure ; en bas, trois textes aux couleurs qui ont un nom : ce à quoi on compare.
VUE = {"format": 2, "window": {"w": 700, "h": 480, "stop": "arreter"}, "items": [
    {"id": "consigne", "kind": "field", "var": "consigne", "x": 20, "y": 20},
    {"id": "grisee", "kind": "field", "var": "consigne", "x": 20, "y": 90, "dimmed": True},
    {"id": "suivi", "kind": "field", "var": "regime", "x": 20, "y": 160, "dimmed": True},
    {"id": "cache", "kind": "field", "var": "pas", "x": 20, "y": 230, "invisible": True},
    {"id": "marche", "kind": "switch", "var": "marche", "x": 20, "y": 300, "dimmed": True},
    {"id": "temoin", "kind": "switch", "var": "marche", "x": 20, "y": 350},
    {"id": "note", "kind": "label", "x": 20, "y": 410, "text": "Une note", "dimmed": True},
    {"id": "zone", "kind": "frame", "x": 10, "y": 10, "w": 190, "h": 440, "invisible": True},
    {"id": "lettres", "kind": "field", "var": "regime", "x": 240, "y": 20, "font": "serif", "size": 20, "bold": True, "italic": True, "ink": "#c00000", "labelInk": "blue"},
    {"id": "fixe", "kind": "field", "var": "regime", "x": 240, "y": 100, "font": "mono"},
    {"id": "franc", "kind": "field", "var": "regime", "x": 240, "y": 170},
    {"id": "maigre", "kind": "button", "var": "marche", "x": 240, "y": 240, "text": "Marche", "action": "switch-press", "bold": False, "font": "Zzz Inconnue, serif", "fill": "#fff3b0"},
    {"id": "sombre", "kind": "field", "var": "regime", "x": 460, "y": 20, "fill": "#101820", "border": "red", "borderWidth": 3, "radius": 8},
    {"id": "clair", "kind": "field", "var": "consigne", "x": 460, "y": 100, "fill": "#fff3b0"},
    {"id": "nomme", "kind": "button", "var": "marche", "x": 460, "y": 170, "text": "Marche", "action": "switch-press", "fill": "green"},
    {"id": "encre", "kind": "field", "var": "regime", "x": 460, "y": 240, "fill": "#101820", "ink": "#ffcc00"},
    {"id": "rouge", "kind": "label", "x": 240, "y": 410, "text": "rouge", "color": "red"},
    {"id": "bleu", "kind": "label", "x": 320, "y": 410, "text": "bleu", "color": "blue"},
    {"id": "vert", "kind": "label", "x": 400, "y": 410, "text": "vert", "color": "green"},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 560, "y": 410, "text": "Arrêter"},
]}


class Programmes:
    """Les programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = vue(projet(self.racine, {"Main": recopie()}, nom=nom), VUE, {})
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("apparence"))


# Ce qu'un élément de la fenêtre montre, lu dans la page. etat : sa boîte se voit-elle, son corps est-il pâli, sans couleur,
# inerte, et où est-elle ; lettres, face : le style de ce qu'un sélecteur désigne dans sa boîte ; teinte, police : ce que
# vaut une couleur, une police de la feuille de style.
LIT = """
const sonde = (prop, valeur) => { const p = document.createElement('i'); p.style[prop] = valeur; document.body.append(p); const lu = getComputedStyle(p)[prop]; p.remove(); return lu; };
const teinte = (valeur) => sonde('color', valeur);
const police = (valeur) => sonde('fontFamily', valeur);
const corps = (id) => document.querySelector(`#${id} > .fe, #${id} > .fd`);
const style = (id, sel) => getComputedStyle(sel ? document.querySelector(`#${id} ${sel}`) : corps(id));
const etat = (id) => { const b = document.getElementById(id); const s = getComputedStyle(corps(id));
  return [getComputedStyle(b).visibility, s.opacity, s.filter, corps(id).inert, [b.offsetLeft, b.offsetTop, b.offsetWidth > 0 && b.offsetHeight > 0]]; };
const lettres = (id, sel) => { const s = style(id, sel); return [s.fontFamily, s.fontSize, s.fontWeight, s.fontStyle, s.color]; };
const face = (id, sel) => { const s = style(id, sel); return [s.backgroundColor, s.borderTopColor, s.borderTopWidth, s.borderTopLeftRadius]; };
"""


def test_grise_et_invisible_dans_la_fenetre(programmes, fenetre):
    """Un élément grisé — une commande, un indicateur, un interrupteur, un texte — est pâli et sans couleur, et son corps
    est inerte : un clic ne le prend pas, ce qu'on tape ne lui arrive pas, la touche Tab le saute. Sa valeur reste tenue à
    jour : il suit la commande franche de la même variable, et le programme. Un élément invisible — un champ, un cadre —
    ne se voit pas ; il garde sa place, ne se règle pas, et reçoit toujours sa valeur. Ce qui a été posé à la naissance de
    l'élément se repose avec ses réglages du moment (applyLook) : un élément qu'on ne grise plus reprend ses couleurs et la
    main, un élément qu'on ne cache plus se voit ; et on les lui reprend de même."""
    i, page, _ = fenetre(programmes["Apparence"], largeur=720, hauteur=500)
    expect(element(page, "suivi").locator("output")).to_have_text("12.5")
    vu = page.evaluate("() => {" + LIT + " return Object.fromEntries(['consigne', 'grisee', 'suivi', 'cache', 'marche', 'temoin', 'note', 'zone'].map((id) => [id, etat(id)])); }")
    franc, gris = ["visible", "1", "none", False], ["visible", "0.45", "grayscale(1)", True]
    assert vu["consigne"][:4] == franc and vu["temoin"][:4] == franc
    assert [vu[nom][:4] for nom in ("grisee", "suivi", "marche", "note")] == [gris] * 4
    assert vu["cache"] == ["hidden", "1", "none", True, [20, 230, True]] and vu["zone"] == ["hidden", "1", "none", True, [10, 10, True]]
    # Une commande grisée ne se règle plus : le clic ne la prend pas, et ce qu'on tape ne va nulle part.
    b = box_of(element(page, "grisee").locator("input"))
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    page.keyboard.type("9")
    page.keyboard.press("Enter")
    assert page.evaluate("() => [document.activeElement === document.body, document.querySelector('#grisee input').value]") == [True, "12.5"]
    # Sa valeur reste tenue à jour : la commande franche de la même variable la change, et l'indicateur grisé suit le programme.
    champ = element(page, "consigne").locator("input")
    champ.fill("30")
    champ.press("Enter")
    expect(element(page, "suivi").locator("output")).to_have_text("30")
    expect(element(page, "grisee").locator("input")).to_have_value("30")
    # Un interrupteur grisé : le clic ne le bascule pas. Celui d'à côté, si — une seule fois —, et le grisé le montre.
    b = box_of(element(page, "marche").locator(".fe-switch"))
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    element(page, "temoin").locator(".fe-switch").click()
    expect(element(page, "marche").locator(".fe")).to_have_class(a_la_classe("on"))
    expect(element(page, "temoin").locator(".fe")).to_have_class(a_la_classe("on"))
    # La touche Tab passe de commande en commande, sans s'arrêter sur ce qui est grisé ou invisible.
    champ.focus()
    atteints = []
    for _ in range(14):
        page.keyboard.press("Tab")
        atteints.append(page.evaluate("() => document.activeElement?.closest('.vue-item')?.id ?? ''"))
    assert {"temoin", "maigre", "arret"} <= set(atteints) and not {"grisee", "suivi", "cache", "marche", "note", "zone"} & set(atteints), atteints
    # Un élément invisible reçoit toujours sa valeur.
    page.evaluate("filaire.set('pas', 7)")
    expect(element(page, "cache").locator("input")).to_have_value("7")
    assert page.evaluate("() => {" + LIT + " return etat('cache'); }") == vu["cache"]
    # Ses réglages du moment, reposés : la main rendue, puis reprise.
    repose = ("async ([id, regles]) => { const { applyLook } = await import(new URL('filaire/js/elements.js', document.baseURI).href); applyLook(document.getElementById(id), regles);"
              + LIT + " return etat(id).slice(0, 4); }")
    assert [page.evaluate(repose, [nom, {}]) for nom in ("grisee", "cache", "note")] == [franc] * 3
    saisie = element(page, "grisee").locator("input")
    saisie.click()
    saisie.fill("9")
    saisie.press("Enter")
    expect(element(page, "suivi").locator("output")).to_have_text("9")
    champ_cache = element(page, "cache").locator("input")
    champ_cache.click()
    assert page.evaluate("() => document.activeElement?.closest('.vue-item')?.id") == "cache"
    assert [page.evaluate(repose, [nom, regles]) for nom, regles in (("grisee", {"dimmed": True}), ("cache", {"invisible": True}), ("note", {"dimmed": True}))] == [
        gris, ["hidden", "1", "none", True], gris]
    assert page.evaluate("() => document.activeElement === document.body")                         # le champ qui tenait le clavier l'a rendu


def test_les_lettres_le_fond_et_la_bordure_dans_la_fenetre(programmes, fenetre):
    """La police, la taille, la graisse, l'italique et la couleur des lettres portent sur le corps de l'élément ; son
    libellé prend la police, et sa couleur à lui. Une police que le PC n'a pas laisse la place à la suivante, puis à celle
    de la fenêtre. « Gras » à faux rend maigres les lettres d'un bouton. Le fond, la couleur de la bordure, son épaisseur,
    son arrondi se voient sur la case d'un champ et la face d'un bouton. Sur un fond réglé, sans couleur de lettres, les
    lettres prennent l'encre qui s'y lit — claire sur un fond sombre, sombre sur un fond clair, celle des couleurs sur une
    couleur nommée — ; une couleur de lettres réglée l'emporte. Au thème sombre, une couleur nommée prend la teinte du
    thème, une couleur écrite ne change pas, et l'encre d'un fond réglé non plus. Enfoncé, un bouton au fond réglé montre
    la couleur de son type, comme tout bouton : ses lettres sont alors celles qui s'écrivent sur les couleurs."""
    i, page, _ = fenetre(programmes["Apparence"], largeur=720, hauteur=500)
    expect(element(page, "franc").locator("output")).to_have_text("12.5")
    lire = "() => {" + LIT + """ return {
        lettres: Object.fromEntries([['lettres', '.fe-box'], ['lettres', '.fe-label'], ['fixe', '.fe-box'], ['fixe', '.fe-label'], ['franc', '.fe-box'], ['franc', '.fe-label'], ['maigre', '.fe-key'],
                                     ['arret', '.fe-key'], ['sombre', '.fe-box'], ['clair', '.fe-box'], ['nomme', '.fe-key'], ['encre', '.fe-box']].map(([id, sel]) => [id + ' ' + sel, lettres(id, sel)])),
        face: Object.fromEntries([['franc', '.fe-box'], ['sombre', '.fe-box'], ['clair', '.fe-box'], ['nomme', '.fe-key'], ['encre', '.fe-box']].map(([id, sel]) => [id, face(id, sel)])),
        nommees: Object.fromEntries(['rouge', 'bleu', 'vert'].map((id) => [id, style(id).color])),
        encres: [teinte('var(--ink-on-light)'), teinte('var(--ink-on-dark)'), teinte('var(--on-color)'), teinte('var(--ink)')],
        polices: [police('var(--font)'), police('var(--mono)')],
        hauteurs: ['lettres', 'franc'].map((id) => document.querySelector(`#${id} .fe-box`).offsetHeight) }; }"""
    vu = page.evaluate(lire)
    lettres, faces, nommees = vu["lettres"], vu["face"], vu["nommees"]
    sur_clair, sur_sombre, sur_couleur, encre = vu["encres"]
    sans, fixe = vu["polices"]
    # Les lettres du corps ; le libellé n'en prend que la police, et a sa couleur.
    assert lettres["lettres .fe-box"] == [SERIF, "20px", "600", "italic", "rgb(192, 0, 0)"]
    assert lettres["lettres .fe-label"] == [SERIF, "12px", "600", "normal", nommees["bleu"]]
    assert lettres["franc .fe-label"] == [sans, "12px", "600", "normal", lettres["franc .fe-label"][4]] and lettres["franc .fe-label"][4] != nommees["bleu"]
    assert vu["hauteurs"][0] > vu["hauteurs"][1]                                                    # la case grandit avec ses lettres
    assert lettres["franc .fe-box"][:4] == [fixe, "13px", "400", "normal"]
    assert (lettres["fixe .fe-box"][0], lettres["fixe .fe-label"][0]) == (fixe, fixe)
    # Une police que le PC n'a pas : la suivante, puis celle de la fenêtre. Un bouton aux lettres maigres.
    assert lettres["maigre .fe-key"][:4] == ['"Zzz Inconnue", serif, ' + sans, lettres["arret .fe-key"][1], "400", "normal"]
    assert lettres["arret .fe-key"][:1] + lettres["arret .fe-key"][2:4] == [sans, "600", "normal"]
    # Le fond et la bordure.
    assert faces["sombre"] == ["rgb(16, 24, 32)", nommees["rouge"], "3px", "8px"]
    assert faces["franc"][2:] == ["1px", "0px"] and faces["franc"][1] != nommees["rouge"]
    assert (faces["clair"][0], faces["nomme"][0], faces["encre"][0]) == ("rgb(255, 243, 176)", nommees["vert"], "rgb(16, 24, 32)")
    # L'encre qui se lit sur le fond réglé ; celle qu'on a réglée l'emporte.
    assert [lettres[nom][4] for nom in ("sombre .fe-box", "clair .fe-box", "nomme .fe-key", "encre .fe-box")] == [sur_sombre, sur_clair, sur_couleur, "rgb(255, 204, 0)"]
    assert lettres["franc .fe-box"][4] == encre and len({sur_clair, sur_sombre, "rgb(255, 204, 0)"}) == 3
    # Au thème sombre : l'encre de la fenêtre change, une couleur nommée prend la teinte du thème ; un fond écrit et son encre restent.
    page.evaluate("() => { document.documentElement.dataset.theme = 'dark'; }")
    expect(element(page, "franc").locator(".fe-box")).not_to_have_css("color", encre)
    nuit = page.evaluate(lire)
    assert nuit["encres"][:2] == [sur_clair, sur_sombre] and nuit["encres"][3] != encre
    assert nuit["nommees"]["vert"] != nommees["vert"] and nuit["face"]["nomme"][0] == nuit["nommees"]["vert"]
    assert (nuit["face"]["clair"][0], nuit["lettres"]["clair .fe-box"][4]) == ("rgb(255, 243, 176)", sur_clair)
    assert (nuit["face"]["sombre"][0], nuit["lettres"]["sombre .fe-box"][4], nuit["face"]["sombre"][1]) == ("rgb(16, 24, 32)", sur_sombre, nuit["nommees"]["rouge"])
    assert nuit["lettres"]["lettres .fe-box"] == lettres["lettres .fe-box"] and nuit["lettres"]["lettres .fe-label"][4] == nuit["nommees"]["bleu"]
    # Un bouton au fond réglé : relâché, l'encre qui se lit sur son fond, dans les deux thèmes. Enfoncé, son fond est la
    # couleur de son type, et ses lettres celles qui s'écrivent sur les couleurs — ni son fond réglé, ni l'encre de ce fond.
    assert lettres["maigre .fe-key"][4] == nuit["lettres"]["maigre .fe-key"][4] == sur_clair != sur_couleur
    page.evaluate("() => { delete document.documentElement.dataset.theme; }")
    expect(element(page, "franc").locator(".fe-box")).to_have_css("color", encre)
    fond = "() => {" + LIT + " return ['maigre', 'nomme'].map((id) => face(id, '.fe-key')[0]); }"
    assert page.evaluate(fond) == ["rgb(255, 243, 176)", nommees["vert"]]
    element(page, "maigre").locator(".fe-key").click()
    expect(element(page, "nomme").locator(".fe")).to_have_class(a_la_classe("on"))
    enfonce = page.evaluate(lire)["lettres"]
    assert enfonce["maigre .fe-key"][4] == enfonce["nomme .fe-key"][4] == sur_couleur
    assert page.evaluate(fond) == [page.evaluate("() => {" + LIT + " return teinte('var(--t-bool)'); }")] * 2


# --- dans l'éditeur d'une vue -------------------------------------------------------------------------------------------------------

# La boucle de test_face_avant, dessinée : un champ, un bouton, une barre, un texte, un cadre.
PETITE = {"format": 2, "window": {"w": 640, "h": 480}, "items": [
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 20},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 100, "text": "Arrêter"},
    {"id": "produit", "kind": "bar", "var": "produit", "x": 20, "y": 180},
    {"id": "titre", "kind": "label", "x": 300, "y": 20, "text": "Banc"},
    {"id": "cadre", "kind": "frame", "x": 290, "y": 80, "w": 200, "h": 120, "text": "Zone"},
    {"id": "bloc", "kind": "html", "x": 290, "y": 240, "w": 200, "h": 60, "html": '<p>Un <a href="#">lien</a></p>'},
]}


def de(nom, modele):
    """Un élément d'un modèle, sans ce qui le place."""
    return {k: v for k, v in next(e for e in modele["items"] if e["id"] == nom).items() if k not in ("id", "kind", "var", "x", "y", "w", "h", "text")}


def pose_sur(page, nom):
    """Ce que le canevas a posé sur la boîte d'un élément : ses classes d'état et d'apparence, et la valeur de leurs variables."""
    return pose(page, nom).evaluate("""(b) => [[...b.classList].filter((c) => c.startsWith('fl-')).sort().join(' '),
        Object.fromEntries([...b.style].filter((p) => p.startsWith('--fl-')).map((p) => [p, b.style.getPropertyValue(p)]))]""")


def champ_de(page, cle):
    """La ligne de la fiche qui porte ce champ : son nom, sa bulle."""
    return fiche(page, cle).locator("xpath=ancestor::*[contains(@class, 'insp-field')]")


def regle_et_voit(page, cle, valeur, nom, classe, la=True):
    """Règle un champ de la fiche, et attend que le canevas ait posé — ou retiré — la classe de ce réglage sur l'élément."""
    regle(page, cle, valeur)
    attendu = expect(pose(page, nom))
    (attendu.to_have_class if la else attendu.not_to_have_class)(a_la_classe(classe))


def test_la_fiche_regle_l_etat_et_l_apparence(atelier):
    """La fiche d'un élément de l'onglet « IHM » a deux titres de plus, « État » et « Apparence », avant sa place :
    « Grisé », « Invisible » ; la police, la taille des lettres, « Gras », « Italique », la couleur des lettres, celle du
    libellé, celle du fond, celle de la bordure, son épaisseur, son arrondi — ceux que sa forme prend. Le canevas suit
    chaque réglage ; grisé ou invisible, l'élément s'y choisit et s'y règle encore, et l'invisible s'y voit, très pâle. Une
    couleur est une de celles qui ont un nom, ou « Autre… » : elle s'écrit, ou se choisit dans la palette du navigateur ;
    ce qui n'est pas une couleur est refusé. Une taille, une épaisseur, un arrondi sont des entiers dans leurs bornes. La
    fiche n'écrit pas ce que la forme vaut d'office : « Gras » à « Non » pour un champ, à « Oui » pour un bouton. La
    première ligne d'une liste, un champ vidé retirent le réglage. La vue enregistrée garde son format."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, PETITE)
    choisit(page, "gain")
    lus = cles(page)
    assert lus[lus.index("vi-when") + 1:lus.index("vi-place")] == ["vi-on", "vi-onClick", "vi-events",          # son VI de rappel, puis son état
                                                                   "vi-state", "vi-dimmed", "vi-invisible", "vi-look", *("vi-" + c for c in DESIGN), "vi-font", "vi-size", "vi-bold", "vi-italic", "vi-ink", "vi-labelInk",
                                                                   "vi-fill", "vi-border", "vi-borderWidth", "vi-radius", *("vi-" + c for c in REGLES)]
    assert fiche_lue(page, "vi-state", "vi-look") == ["État", "Apparence"]
    assert fiche_lue(page, *("vi-" + c for c in ETAT + APPARENCE)) == ["0", "0", "", "", "0", "0", "", "", "", "", "", ""]
    assert [choix_de(page, "vi-" + c) for c in ("dimmed", "invisible", "bold", "italic")] == [["Oui", "Non"]] * 4 and choix_de(page, "vi-font") == POLICES
    assert [choix_de(page, "vi-" + c) for c in ("ink", "labelInk", "fill", "border")] == [["D'office"] + NOMMEES] * 4
    # Chaque champ porte le nom que la table donne au réglage, ou un nom plus court, et dit ce qu'elle en dit.
    assert [champ_de(page, "vi-" + c).locator(".insp-label").inner_text() for c in ETAT + APPARENCE] == [COURTS.get(c, TABLE["keys"][c]["name"]) for c in ETAT + APPARENCE]
    assert [champ_de(page, "vi-" + c).locator(".has-tip").get_attribute("title") for c in ("dimmed", "labelInk")] == [
        TABLE["keys"]["dimmed"]["hint"], TABLE["keys"]["labelInk"]["name"] + ". " + TABLE["keys"]["labelInk"]["hint"]]
    # L'état. Sur le canevas, un élément grisé ou invisible se choisit et se règle encore : son corps n'y est pas inerte.
    regle_et_voit(page, "vi-dimmed", "1", "gain", "fl-dimmed")
    regle_et_voit(page, "vi-invisible", "1", "gain", "fl-invisible")
    assert pose(page, "gain").evaluate("(b) => { const c = b.querySelector(':scope > .fe'); return [c.inert, getComputedStyle(b).visibility, getComputedStyle(c).opacity]; }") == [
        False, "visible", "0.25"]
    regle_et_voit(page, "vi-invisible", "0", "gain", "fl-invisible", la=False)
    # Un bloc de HTML ne prend que l'état. Sur le canevas il est inerte d'office, et le reste quoi qu'on règle.
    choisit(page, "bloc")
    lus = cles(page)
    assert lus[lus.index("vi-state"):lus.index("vi-place")] == ["vi-state", "vi-dimmed", "vi-invisible", *("vi-" + c for c in REGLES)]
    inerte = "(b) => b.querySelector(':scope > .fd').inert"
    assert pose(page, "bloc").evaluate(inerte)
    regle_et_voit(page, "vi-dimmed", "1", "bloc", "fl-dimmed")
    assert pose(page, "bloc").evaluate(inerte)
    regle_et_voit(page, "vi-dimmed", "0", "bloc", "fl-dimmed", la=False)
    assert pose(page, "bloc").evaluate(inerte)
    choisit(page, "gain")
    # Les lettres.
    regle_et_voit(page, "vi-font", "serif", "gain", "fl-font")
    regle_et_voit(page, "vi-size", 20, "gain", "fl-size")
    regle_et_voit(page, "vi-bold", "1", "gain", "fl-bold")
    regle_et_voit(page, "vi-italic", "1", "gain", "fl-italic")
    regle_et_voit(page, "vi-ink", "red", "gain", "fl-ink")
    regle_et_voit(page, "vi-labelInk", "blue", "gain", "fl-label-ink")
    assert pose(page, "gain").locator(".fe-box").evaluate("(e) => { const s = getComputedStyle(e); return [s.fontFamily, s.fontSize, s.fontWeight, s.fontStyle]; }") == [SERIF, "20px", "600", "italic"]
    # Une couleur qu'on écrit, ou qu'on choisit dans la palette du navigateur ; ce qui n'en est pas une est refusé.
    regle_et_voit(page, "vi-fill", "#", "gain", "fl-fill")
    expect(fiche(page, "vi-fill-hex")).to_have_value("#808080")
    # Trois commandes sur la ligne : elle prend toute la largeur de la fiche, et chacune se lit.
    assert min(fiche(page, cle).evaluate("(c) => c.offsetWidth") for cle in ("vi-fill", "vi-fill-hex")) >= 90
    assert fiche_lue(page, "vi-fill", "vi-fill-pick") == ["#", "#808080"]
    regle(page, "vi-fill-hex", "#fc0")
    expect(fiche(page, "vi-fill-pick")).to_have_value("#ffcc00")
    regle(page, "vi-fill-hex", "jaune")
    expect(page.locator(".toast")).to_have_text("Une couleur s'écrit « #c00000 », ou « #c00 ».")
    expect(fiche(page, "vi-fill-hex")).to_have_value("#fc0")
    fiche(page, "vi-fill-pick").fill("#102030")
    expect(fiche(page, "vi-fill-hex")).to_have_value("#102030")
    expect(pose(page, "gain").locator(".fe-box")).to_have_css("background-color", "rgb(16, 32, 48)")
    # La bordure ; une épaisseur, un arrondi : des entiers dans leurs bornes, et ce qui n'est pas un nombre ne règle rien.
    regle_et_voit(page, "vi-border", "amber", "gain", "fl-edge")
    regle_et_voit(page, "vi-borderWidth", 99, "gain", "fl-edge-w")
    expect(fiche(page, "vi-borderWidth")).to_have_value("20")
    regle(page, "vi-borderWidth", 2.4)
    expect(fiche(page, "vi-borderWidth")).to_have_value("2")
    regle_et_voit(page, "vi-radius", 6, "gain", "fl-round")
    regle(page, "vi-radius", "abc")
    expect(fiche(page, "vi-radius")).to_have_value("6")
    assert pose_sur(page, "gain") == ["fl-bold fl-dimmed fl-edge fl-edge-w fl-fill fl-font fl-ink fl-italic fl-label-ink fl-round fl-size", {
        "--fl-font": SERIF, "--fl-size": "20px", "--fl-ink": "var(--err)", "--fl-label-ink": "var(--t-i32)", "--fl-fill": "#102030", "--fl-edge": "var(--led-amber)", "--fl-edge-w": "2px",
        "--fl-round": "6px"}]
    # Ce qu'une forme vaut d'office ne s'écrit pas : un bouton a ses lettres grasses, un champ non.
    choisit(page, "arret")
    lus = cles(page)
    assert lus[lus.index("vi-look") + 1:lus.index("vi-place")] == ["vi-" + c for c in DESIGN + APPARENCE + REGLES if c != "labelInk"]
    assert fiche_lue(page, "vi-bold") == ["1"]
    regle_et_voit(page, "vi-bold", "0", "arret", "fl-regular")
    expect(pose(page, "arret").locator(".fe-key")).to_have_css("font-weight", "400")
    enregistre(page)
    ecrit_ = sur_le_disque(d)
    assert ecrit_["format"] == 2 and de("arret", ecrit_) == {"bold": False}
    assert de("gain", ecrit_) == {"dimmed": True, "font": "serif", "size": 20, "bold": True, "italic": True, "ink": "red", "labelInk": "blue", "fill": "#102030", "border": "amber", "borderWidth": 2,
                                  "radius": 6}
    regle_et_voit(page, "vi-bold", "1", "arret", "fl-regular", la=False)
    # La première ligne d'une liste, un champ vidé : le réglage s'en va.
    choisit(page, "gain")
    regle_et_voit(page, "vi-dimmed", "0", "gain", "fl-dimmed", la=False)
    regle_et_voit(page, "vi-font", "", "gain", "fl-font", la=False)
    regle_et_voit(page, "vi-size", "", "gain", "fl-size", la=False)
    regle_et_voit(page, "vi-bold", "0", "gain", "fl-bold", la=False)
    regle_et_voit(page, "vi-italic", "0", "gain", "fl-italic", la=False)
    regle_et_voit(page, "vi-ink", "", "gain", "fl-ink", la=False)
    regle_et_voit(page, "vi-labelInk", "", "gain", "fl-label-ink", la=False)
    regle_et_voit(page, "vi-fill", "", "gain", "fl-fill", la=False)
    regle_et_voit(page, "vi-border", "", "gain", "fl-edge", la=False)
    regle_et_voit(page, "vi-borderWidth", "", "gain", "fl-edge-w", la=False)
    regle_et_voit(page, "vi-radius", "", "gain", "fl-round", la=False)
    assert pose_sur(page, "gain") == ["", {}] and fiche(page, "vi-fill-hex").count() == 0
    enregistre(page)
    assert sur_le_disque(d) == PETITE
    # Une annulation rend le dernier réglage.
    page.keyboard.press("Control+z")
    expect(pose(page, "gain")).to_have_class(a_la_classe("fl-round"))
    assert pose_sur(page, "gain") == ["fl-round", {"--fl-round": "6px"}]


# La largeur d'un texte écrit avec une police, mesurée dans la page : c'est ainsi qu'on sait laquelle le PC dessine.
LARGE = "(noms) => { const ctx = document.createElement('canvas').getContext('2d'); const large = (police) => { ctx.font = '72px ' + police; return ctx.measureText('mmmmmmmmmmlliIWW@01').width; };"


def test_la_police_d_un_element(atelier):
    """« Police » offre celle de la forme, trois polices qui ne nomment aucun fichier, et « Autre… » : un champ où écrire
    le nom d'une police du PC, qui en propose. La fiche dit quand ce PC n'a pas la police écrite ; une famille que tout
    navigateur connaît ne manque à aucun ; une police qu'il a est celle des lettres de l'élément, et la fiche se tait. Plusieurs noms s'écrivent, séparés par des virgules. Ce qui ne peut pas être un
    nom de police est refusé, et le champ revient. Écrire un des trois noms revient à le choisir."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, PETITE)
    choisit(page, "gain")
    regle_et_voit(page, "vi-font", "mono", "gain", "fl-font")
    assert pose_sur(page, "gain") == ["fl-font", {"--fl-font": "var(--mono)"}] and fiche(page, "vi-font-name").count() == 0
    regle(page, "vi-font", "#")
    expect(fiche(page, "vi-font-name")).to_have_value("Arial")
    assert fiche(page, "vi-font-name").get_attribute("list") == "vi-font-list"
    proposees = page.locator("#vi-font-list option").evaluate_all("(l) => l.map((o) => o.value)")
    assert {"Segoe UI", "Consolas", "Arial", "Georgia"} <= set(proposees) and proposees == sorted(proposees)
    regle(page, "vi-font-name", "Zzz Inconnue")
    expect(fiche(page, "vi-font-missing")).to_have_text("« Zzz Inconnue » n'est pas sur ce PC")
    assert pourquoi(page, "vi-font-missing") == "Ici, l'élément garde la police de la fenêtre."
    assert pose_sur(page, "gain")[1] == {"--fl-font": '"Zzz Inconnue", var(--font)'}
    regle(page, "vi-font-name", " Zzz Inconnue ,  'monospace' ")
    expect(fiche(page, "vi-font-name")).to_have_value("Zzz Inconnue, monospace")
    expect(fiche(page, "vi-font-missing")).to_have_count(0)
    assert pose_sur(page, "gain")[1] == {"--fl-font": '"Zzz Inconnue", monospace, var(--font)'}
    regle(page, "vi-font-name", "x; color: red")
    expect(page.locator(".toast")).to_have_text("Une police se nomme par ses lettres : « Segoe UI », « Consolas ».")
    expect(fiche(page, "vi-font-name")).to_have_value("Zzz Inconnue, monospace")
    enregistre(page)
    assert de("gain", sur_le_disque(d)) == {"font": "Zzz Inconnue, monospace"}
    # Une police que ce PC a — la première de celles-ci qu'il dessine autrement que ses deux polices de repli. La fiche,
    # qui disait qu'une police manquait, ne le dit plus ; la case la nomme en premier, et le navigateur écrit bien avec
    # elle ce qu'il écrit avec ce nom seul. Sans aucune de ces polices, cette partie ne se joue pas.
    presente = page.evaluate(LARGE + " return noms.find((n) => ['monospace', 'serif'].every((repli) => large(`\"${n}\", ${repli}`) !== large(repli))) || ''; }",
                             ["JetBrains Mono", "DejaVu Sans Mono", "Liberation Mono", "Consolas", "Courier New"])
    if presente:
        regle(page, "vi-font-name", "Zzz Inconnue")
        expect(fiche(page, "vi-font-missing")).to_have_count(1)
        regle(page, "vi-font-name", presente)
        expect(fiche(page, "vi-font-missing")).to_have_count(0)
        expect(fiche(page, "vi-font-name")).to_have_value(presente)
        expect(pose(page, "gain").locator(".fe-box")).to_have_css("font-family", re.compile('^"?' + re.escape(presente) + '"?, '))
        assert pose(page, "gain").locator(".fe-box").evaluate("(e, nom) => { const large = (" + LARGE + " return large; })(); return large(getComputedStyle(e).fontFamily) === large(`\"${nom}\"`); }",
                                                            presente)
    regle(page, "vi-font-name", "serif")
    expect(fiche(page, "vi-font-name")).to_have_count(0)
    assert fiche_lue(page, "vi-font") == ["serif"] and pose_sur(page, "gain")[1] == {"--fl-font": SERIF}


# Les mêmes, déjà réglés chacun à sa façon.
MELES = {"format": 2, "window": {"w": 640, "h": 480}, "items": [
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 20, "font": "mono", "border": "red", "radius": 4, "dimmed": True},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 100, "text": "Arrêter"},
    {"id": "produit", "kind": "bar", "var": "produit", "x": 20, "y": 180},
    {"id": "titre", "kind": "label", "x": 300, "y": 20, "text": "Banc"},
    {"id": "cadre", "kind": "frame", "x": 290, "y": 80, "w": 200, "h": 120, "text": "Zone"},
]}
RANGER = ["vw-align-left", "vw-align-center", "vw-align-right", "vw-align-top", "vw-align-middle", "vw-align-bottom", "vw-spread-h", "vw-spread-v", "vw-size-w", "vw-size-h"]


def test_plusieurs_elements_choisis_se_reglent_ensemble(atelier):
    """La fiche de plusieurs éléments choisis règle ensemble leur état, et ce que toutes leurs formes prennent de
    l'apparence : un champ et un bouton ont la couleur des lettres, pas celle du libellé, qu'un bouton n'a pas ; avec un
    texte, plus de couleur des lettres. Un réglage qui n'a pas la même valeur partout dit « (différents) », et ne change
    rien tant qu'on n'en choisit pas une ; choisi, il vaut pour tous — sauf là où c'est déjà ce que la forme vaut
    d'office. Un geste règle tous les éléments, une annulation les rend tous."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, MELES)
    choisit(page, "gain")
    choisit_aussi(page, "arret")
    lus = cles(page)
    assert lus[lus.index("vw-state"):] == ["vw-state", "vw-dimmed", "vw-invisible", "vw-look", *("vw-" + c for c in DESIGN), "vw-font", "vw-size", "vw-bold", "vw-italic", "vw-ink", "vw-fill", "vw-border", "vw-borderWidth",
                                           "vw-radius", "vw-remove"]
    choisit_aussi(page, "titre")
    lus = cles(page)
    assert [c for c in lus if c in RANGER] == RANGER and lus[lus.index("vw-state"):] == [
        "vw-state", "vw-dimmed", "vw-invisible", "vw-look", *("vw-" + c for c in DESIGN), "vw-font", "vw-size", "vw-bold", "vw-italic", "vw-fill", "vw-border", "vw-borderWidth", "vw-radius",
        "vw-remove"]
    # Ce qu'ils ont en commun se lit ; le reste dit « (différents) ».
    assert fiche_lue(page, *("vw-" + c for c in ("dimmed", "invisible", "font", "size", "bold", "italic", "fill", "border", "borderWidth", "radius"))) == ["", "0", "~", "", "", "0", "", "~", "", ""]
    assert choix_de(page, "vw-dimmed") == ["(différents)", "Oui", "Non"] and choix_de(page, "vw-invisible") == ["Oui", "Non"]
    assert choix_de(page, "vw-font") == ["(différents)"] + POLICES and choix_de(page, "vw-border") == ["(différents)", "D'office"] + NOMMEES
    assert choix_de(page, "vw-fill") == ["D'office"] + NOMMEES and choix_de(page, "vw-bold") == ["(différents)", "Oui", "Non"]
    assert [fiche(page, "vw-" + c).get_attribute("placeholder") for c in ("size", "borderWidth", "radius")] == [None, None, "(différents)"]
    # « (différents) », rechoisi, ne change rien.
    regle(page, "vw-font", "~")
    regle(page, "vw-border", "~")
    assert [pose_sur(page, nom) for nom in ("gain", "arret", "titre")] == [
        ["fl-dimmed fl-edge fl-font fl-round", {"--fl-font": "var(--mono)", "--fl-edge": "var(--err)", "--fl-round": "4px"}], ["", {}], ["", {}]] and page.locator(".tab.active .dot-dirty").count() == 0
    # Un réglage choisi vaut pour tous. « Gras » : le champ l'écrit, le bouton et le texte le valent déjà.
    regle_et_voit(page, "vw-bold", "1", "gain", "fl-bold")
    expect(fiche(page, "vw-bold")).to_have_value("1")
    assert choix_de(page, "vw-bold") == ["Oui", "Non"]
    regle_et_voit(page, "vw-fill", "amber", "titre", "fl-fill")
    regle_et_voit(page, "vw-size", 18, "titre", "fl-size")
    regle_et_voit(page, "vw-border", "blue", "arret", "fl-edge")
    regle_et_voit(page, "vw-dimmed", "0", "gain", "fl-dimmed", la=False)
    regle_et_voit(page, "vw-radius", 6, "arret", "fl-round")
    expect(fiche(page, "vw-radius")).to_have_value("6")
    assert fiche(page, "vw-radius").get_attribute("placeholder") is None and fiche_lue(page, "vw-dimmed", "vw-border", "vw-fill", "vw-size") == ["0", "blue", "amber", "18"]
    commun = {"--fl-size": "18px", "--fl-fill": "var(--led-amber)", "--fl-edge": "var(--t-i32)", "--fl-round": "6px"}
    assert [pose_sur(page, nom) for nom in ("gain", "arret", "titre", "produit")] == [
        ["fl-bold fl-edge fl-fill fl-font fl-on-tint fl-round fl-size", {"--fl-font": "var(--mono)", **commun}], ["fl-edge fl-fill fl-on-tint fl-round fl-size", commun],
        ["fl-edge fl-fill fl-on-tint fl-round fl-size", commun], ["", {}]]
    # Une annulation rend le dernier réglage à tous ; la vue enregistrée garde ce que chacun a reçu.
    page.keyboard.press("Control+z")
    expect(pose(page, "arret")).not_to_have_class(a_la_classe("fl-round"))
    assert [pose_sur(page, nom)[1].get("--fl-round") for nom in ("gain", "arret", "titre")] == ["4px", None, None]
    page.keyboard.press("Control+y")
    expect(pose(page, "arret")).to_have_class(a_la_classe("fl-round"))
    enregistre(page)
    ecrit_ = sur_le_disque(d)
    regles = {"size": 18, "fill": "amber", "border": "blue", "radius": 6}
    assert ecrit_["format"] == 2 and [de(nom, ecrit_) for nom in ("gain", "arret", "titre", "produit")] == [{"font": "mono", "bold": True, **regles}, regles, regles, {}]
    # Un champ et une barre : toute l'apparence qu'ils prennent tous deux, la couleur du libellé comprise.
    page.locator(".vd-sheet").click(position={"x": 600, "y": 440})                                  # un clic sur le fond : plus rien n'est choisi
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    choisit(page, "gain")
    choisit_aussi(page, "produit")
    lus = cles(page)
    assert lus[lus.index("vw-look") + 1:] == ["vw-" + c for c in DESIGN + APPARENCE] + ["vw-remove"]


# --- sur la face-avant d'un VI ------------------------------------------------------------------------------------------------------

FACE = [{"var": "gain", "x": 40, "y": 40}, {"var": "arreter", "x": 40, "y": 120, "style": "button"}, {"var": "pas", "x": 40, "y": 200}, {"var": "produit", "x": 280, "y": 40},
        {"var": "tours", "x": 280, "y": 120}, {"id": "t1", "kind": "text", "x": 280, "y": 220, "text": "Un titre"},
        {"id": "c1", "kind": "frame", "x": 500, "y": 30, "w": 200, "h": 150, "text": "Zone"}]


def decor(page, nom):
    return page.locator(f'.face-item[data-key="d:{nom}"]')


def choisit_le_decor(page, nom, titre):
    """En mode « Modifier », choisit un texte ou un cadre d'un clic dans son coin, et attend sa fiche."""
    page.evaluate("() => { for (const e of document.querySelectorAll('#inspector > *')) e.dataset.avant = '1'; }")
    decor(page, nom).click(position={"x": 3, "y": 3})
    expect(decor(page, nom)).to_have_class(a_la_classe("selected"))
    expect(page.locator("#inspector > [data-avant]")).to_have_count(0)
    expect(page.locator("#inspector .insp-title")).to_have_text(titre)


def test_l_etat_et_l_apparence_sur_la_face_avant(app):
    """La face-avant d'un VI a les mêmes réglages, dans la même fiche : « État » et « Apparence » pour un élément, pour un
    cadre, et pour un texte, qui règle aussi sa taille, sa graisse, son alignement et sa couleur. Plusieurs éléments
    choisis se règlent ensemble. Le VI les enregistre avec ses éléments, sans changer de format. En « Modifier », un
    élément invisible se voit, très pâle, et se choisit ; en « Utiliser », il ne se voit plus, et un élément grisé ne se
    règle plus. Exécuté seul, le VI vit avec eux."""
    srv, page = app
    ecrit(srv, page, "Essai", {"Main": boucle(FACE)})
    face(page)
    modifier(page)
    choisit_sur_la_face(page, "gain")
    lus = cles(page)
    assert lus[lus.index("fa-state"):] == ["fa-state", "fa-dimmed", "fa-invisible", "fa-look"] + ["fa-" + c for c in DESIGN + APPARENCE + REGLES] + [
        "fa-place", "fa-x", "fa-y", "fa-w", "fa-h", "fa-office", "fa-show", "fa-del"]
    assert fiche_lue(page, "fa-state", "fa-look") == ["État", "Apparence"]
    regle_la_face(page, "fill", "amber")
    regle_la_face(page, "labelInk", "blue")
    regle_la_face(page, "size", 18)
    regle_la_face(page, "dimmed", "1")
    expect(item(page, "gain")).to_have_class(a_la_classe("fl-dimmed"))
    # Un texte : ses lettres, puis son état et le reste de son apparence.
    choisit_le_decor(page, "t1", "Texte")
    assert cles(page) == ["fa-id", "fa-text", "fa-size", "fa-bold", "fa-align", "fa-color", "fa-onClick", "fa-events", "fa-state", "fa-dimmed", "fa-invisible", "fa-look", "fa-font", "fa-italic", "fa-fill", "fa-border",
                          "fa-borderWidth", "fa-radius", *("fa-" + c for c in REGLES), "fa-place", "fa-x", "fa-y", "fa-w", "fa-angle", "fa-front", "fa-back", "fa-del"]
    assert fiche_lue(page, "fa-size", "fa-bold", "fa-align", "fa-color") == ["", "", "", ""]
    assert [choix_de(page, "fa-" + c) for c in ("bold", "align", "color")] == [["Gras", "Normal"], ["À gauche", "Centré", "À droite"], ["D'office"] + NOMMEES]
    regle_la_face(page, "size", 22)
    regle_la_face(page, "bold", "0")
    regle_la_face(page, "align", "center")
    regle_la_face(page, "color", "red")
    regle_la_face(page, "font", "serif")
    regle_la_face(page, "italic", "1")
    expect(decor(page, "t1")).to_have_class(a_la_classe("fl-italic"))
    assert decor(page, "t1").locator(".fd-text").evaluate("(e) => { const s = getComputedStyle(e); return [e.style.fontSize, e.style.fontWeight, e.style.textAlign, e.style.color, s.fontFamily, s.fontStyle]; }") == [
        "22px", "400", "center", "var(--err)", SERIF, "italic"]
    # Un cadre : comment son trait se dessine, son état, son apparence — un dégradé en plus, qui n'y est pas d'office.
    choisit_le_decor(page, "c1", "Cadre")
    assert cles(page) == ["fa-id", "fa-text", "fa-drawn", "fa-dash", *("fa-dash-" + c for c in ("solid", "dash", "dot", "dashdot", "double")), "fa-relief", *("fa-relief-" + c for c in ("flat", "raised", "sunken", "etched")),
                          "fa-shadow", "fa-onClick", "fa-events", "fa-state", "fa-dimmed", "fa-invisible", "fa-look", "fa-font", "fa-size", "fa-bold", "fa-italic", "fa-ink", "fa-fill", "fa-fade", "fa-border",
                          "fa-borderWidth", "fa-radius", *("fa-" + c for c in REGLES), "fa-place", "fa-x", "fa-y", "fa-w", "fa-h", "fa-front", "fa-back", "fa-del"]
    assert choix_de(page, "fa-fade") == ["Aucun"] + NOMMEES
    assert fiche_lue(page, "fa-bold") == ["1"]
    regle_la_face(page, "fill", "#")
    regle_la_face(page, "fill-hex", "#fff3b0")
    regle_la_face(page, "radius", 8)
    expect(decor(page, "c1").locator(".fd-frame")).to_have_css("border-top-left-radius", "8px")
    assert decor(page, "c1").locator(".fd-frame").evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(255, 243, 176)"
    # Plusieurs éléments choisis : ce qu'ils prennent tous, réglé d'un geste.
    choisit_sur_la_face(page, "pas")
    item(page, "tours").click(position={"x": 4, "y": 4}, modifiers=["Shift"])
    expect(page.locator('#inspector [data-key="face-count"]')).to_have_text(re.compile("^2 éléments choisis"))
    lus = cles(page)
    assert lus[lus.index("fa-state"):] == ["fa-state", "fa-dimmed", "fa-invisible", "fa-look"] + ["fa-" + c for c in DESIGN + APPARENCE]
    regle_la_face(page, "invisible", "1")
    expect(item(page, "tours")).to_have_class(a_la_classe("fl-invisible"))
    # En « Modifier », l'invisible se voit, très pâle, et se choisit.
    assert [item(page, nom).evaluate("(b) => { const c = b.querySelector(':scope > .fe'); return [getComputedStyle(b).visibility, getComputedStyle(c).opacity, c.inert]; }")
            for nom in ("pas", "tours", "gain")] == [["visible", "0.25", False], ["visible", "0.25", False], ["visible", "0.45", False]]
    page.keyboard.press("Control+z")
    expect(page.locator(".face-item.fl-invisible")).to_have_count(0)
    cadre(page, 700, 400, 702, 401)                                                                # un clic sur le fond : plus rien n'est choisi
    expect(page.locator(".face-item.selected")).to_have_count(0)
    choisit_sur_la_face(page, "pas")
    regle_la_face(page, "invisible", "1")
    expect(item(page, "pas")).to_have_class(a_la_classe("fl-invisible"))
    # Le VI enregistre ces réglages avec ses éléments, sans changer de format.
    save(page)
    vi = saved_vi(srv, "Essai", "Main")
    regles = {x.get("var") or x["id"]: {k: v for k, v in x.items() if k not in ("var", "id", "name", "kind", "x", "y", "w", "h", "text", "style")} for x in vi["panel"]["items"]}
    assert regles == {"gain": {"fill": "amber", "labelInk": "blue", "size": 18, "dimmed": True}, "arreter": {}, "pas": {"invisible": True}, "produit": {}, "tours": {},
                      "t1": {"size": 22, "bold": False, "align": "center", "color": "red", "font": "serif", "italic": True}, "c1": {"fill": "#fff3b0", "radius": 8}}, regles
    assert vi["format"] < 43, vi["format"]
    # En « Utiliser » : l'invisible ne se voit plus, le grisé ne se règle plus. Exécuté seul, le VI vit avec eux.
    utiliser(page)
    assert [item(page, nom).evaluate("(b) => { const c = b.querySelector(':scope > .fe'); return [getComputedStyle(b).visibility, c.inert]; }") for nom in ("pas", "gain", "tours")] == [
        ["hidden", True], ["visible", True], ["visible", False]]
    execute(page, "En cours…")
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    expect(item(page, "produit").locator("output")).not_to_have_text("0")
    assert item(page, "gain").locator("input").input_value() == "2"                                 # grisée, la commande garde sa valeur : produit = gain × tours
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- une page reprise à la main ------------------------------------------------------------------------------------------------------

REPRISE = {"format": 2, "window": {"w": 500, "h": 380}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc", "size": 20, "font": "serif", "fill": "#102030", "radius": 6},
    {"id": "cadre", "kind": "frame", "x": 10, "y": 50, "w": 230, "h": 200, "text": "Réglages", "fill": "#fff3b0", "border": "red", "borderWidth": 2, "dimmed": True},
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 80, "w": 120, "fill": "#fff3b0", "labelInk": "blue", "dimmed": True},
    {"id": "pas", "kind": "field", "var": "pas", "x": 20, "y": 150, "w": 120, "invisible": True},
    {"id": "tours", "kind": "field", "var": "tours", "x": 260, "y": 80, "font": "mono", "size": 18, "bold": True},
]}
# Ce que chaque boîte de la page montre de son état et de son apparence, lu dans le cadre de l'aperçu.
POSE = """() => Object.fromEntries([...document.querySelectorAll('#filaire-feuille > .vue-item')].map((b) => { const c = b.querySelector(':scope > .fe, :scope > .fd');
    const s = getComputedStyle(c); const coeur = b.querySelector('.fe-box, .fd-text, .fd-frame'); const t = getComputedStyle(coeur);
    return [b.id, { classes: [...b.classList].filter((x) => x.startsWith('fl-')).join(' '), variables: [...b.style].filter((p) => p.startsWith('--fl-')).map((p) => p + ': ' + b.style.getPropertyValue(p)).join('; '),
                    inerte: c.inert, vu: [getComputedStyle(b).visibility, s.opacity], coeur: [t.backgroundColor, t.fontFamily, t.fontSize, t.fontWeight, t.borderTopWidth, t.borderTopLeftRadius] }]; }))"""


def test_une_page_reprise_garde_l_etat_et_l_apparence(atelier):
    """« Reprendre la page à la main… » écrit l'état et l'apparence dans la page : un décor les porte sur sa boîte — ses
    classes, ses variables, et son corps inerte s'il est grisé ou invisible — ; un élément lié les dit avec ses autres
    réglages, et le module de Filaire les pose en le dessinant. L'aperçu de la page reprise montre chaque boîte comme
    celui de la page dessinée."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, REPRISE)
    dessinee = apercu(page).evaluate(POSE)
    assert {nom: (b["classes"], b["inerte"], b["vu"]) for nom, b in dessinee.items()} == {
        "titre": ("fl-font fl-size fl-fill fl-on-dark fl-round", False, ["visible", "1"]), "cadre": ("fl-dimmed fl-fill fl-on-light fl-edge fl-edge-w", True, ["visible", "0.45"]),
        "gain": ("fl-dimmed fl-label-ink fl-fill fl-on-light", True, ["visible", "0.45"]), "pas": ("fl-invisible", True, ["hidden", "1"]), "tours": ("fl-font fl-size fl-bold", False, ["visible", "1"])}
    assert dessinee["titre"]["coeur"] == ["rgb(16, 32, 48)", SERIF, "20px", "600", "0px", "6px"] and dessinee["cadre"]["coeur"][:1] + dessinee["cadre"]["coeur"][4:] == ["rgb(255, 243, 176)", "2px", "0px"]
    assert dessinee["tours"]["coeur"][2:4] == ["18px", "600"] and dessinee["gain"]["coeur"][0] == "rgb(255, 243, 176)"
    montre(page, "Dessin")
    reprend(page)
    ecrite = fichier(d, "index.html")
    for attendu in ('<div id="titre" class="face-item vue-item decor decor-label fl-font fl-size fl-fill fl-on-dark fl-round" '
                    'style="left: 20px; top: 10px; --fl-font: Georgia, &quot;Times New Roman&quot;, Times, serif; --fl-size: 20px; --fl-fill: #102030; --fl-round: 6px">'
                    '<div class="fd fd-text" style="font-size: 20px">Banc</div></div>',
                    '<div id="cadre" class="face-item vue-item decor decor-frame sized fl-dimmed fl-fill fl-on-light fl-edge fl-edge-w" '
                    'style="left: 10px; top: 50px; width: 230px; height: 200px; --fl-fill: #fff3b0; --fl-edge: var(--err); --fl-edge-w: 2px"><div class="fd fd-frame" inert><span class="fd-title">Réglages</span></div></div>',
                    """<div id="gain" class="face-item vue-item" style="left: 20px; top: 80px; width: 120px" data-filaire='{"kind":"field","var":"gain","fill":"#fff3b0","labelInk":"blue","dimmed":true}'></div>""",
                    """<div id="pas" class="face-item vue-item" style="left: 20px; top: 150px; width: 120px" data-filaire='{"kind":"field","var":"pas","invisible":true}'></div>"""):
        assert ecrite.count(attendu) == 1, attendu
    assert apercu(page).evaluate(POSE) == dessinee


# --- l'aide ---------------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_l_etat_et_l_apparence(app):
    """Le sujet « Face-avant » de l'aide dit l'état — grisé, invisible —, l'apparence et ce sur quoi elle porte, la police
    qu'on nomme, les couleurs et l'encre d'un fond réglé, le texte et le cadre, la fiche de plusieurs éléments choisis ; le
    sujet « Dessiner l'IHM » y renvoie."""
    srv, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("« État » : « Grisé », « Invisible »", "ni la souris ni le clavier ne l'atteignent", "la fenêtre du programme ne le montre pas, et sa place reste vide",
                  "« Apparence »", "un cadran n'a pas de fond, un interrupteur n'a pas d'épaisseur de bordure", "« Couleur du libellé »", "« Police »",
                  "Le programme n'emporte pas de fichier de police", "se choisit dans la palette à côté", "les lettres prennent d'elles-mêmes l'encre qui s'y lit", "Un texte, un cadre",
                  "dit « (différents) »", "Un geste, une seule annulation"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    expect(aide.locator(".help-body")).to_contain_text("Puis son état — grisé, invisible — et son apparence : ses lettres, son fond, sa bordure, comme sur une face-avant")
    assert "`" not in aide.locator(".help-body").inner_text()
