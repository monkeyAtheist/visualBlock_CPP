"""Un afficheur 7 segments, une horloge et un afficheur d'image (après la 0.62), à l'écran, joués par Chromium.

Dans la fenêtre d'un programme : les segments qu'un nombre allume, case par case ; l'heure d'un cadran, celle qu'on écrit, dans
le fuseau du poste ; l'horloge sans variable, qui avance seule ; une image entière, coupée, étirée ou à sa taille, demandée au
programme une fois par version et réduite au cadre ; celle qu'on ne voit pas, celle d'un programme fini ; « filaire.image », pour
le script de la page ; une horloge dans une page écrite à la main. Sur la face-avant d'un VI exécuté seul. Dans l'onglet « Vue
web » : la palette, la fiche de chacun, le format du modèle, l'aperçu — sa mire et son heure. L'aide.

Le diagramme et les mêmes dessins dans la fenêtre de bureau : tests/test_vue_bureau_indicateurs.py ; le calcul des segments et des
aiguilles, tests/editeur.test.mjs ; les pixels que donne le programme, tests/test_panel_transport.py.

    python3 -m pytest tests/test_ui_indicateurs.py
"""
import datetime
import io
import math
import os
import re
import struct
import time
import urllib.request
import zoneinfo

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_face_avant import projet
from test_ui import app, browser, saved_vi  # noqa: F401
from test_ui_elements import DESIGN
from test_ui_face_avant import choisit as choisit_sur_la_face
from test_ui_face_avant import ecrit, execute, face, item, modifier, sans_famille, utiliser
from test_ui_structures import save
from test_ui_vue_apercu import apercu, journal, ligne
from test_ui_vue_dessinee import ARBRE, canevas, choisit, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, pose, regle, sur_le_disque
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_bureau_indicateurs import BLEU, ORANGE, QUARTIERS, ROUGE, VERT, bien, diagramme, programme_des_indicateurs, quartiers

Photo = pytest.importorskip("PIL.Image")

# --- le programme de ces essais ------------------------------------------------------------------------------------------------

CADRE = {"kind": "picture", "var": "photo", "w": 202, "h": 202, "hideLabel": True}
ELEMENTS = [
    {"id": "chiffres", "kind": "seven", "var": "lu_nombre", "x": 10, "y": 10},
    {"id": "comptes", "kind": "seven", "var": "lu_entier", "x": 200, "y": 10, "w": 160, "h": 54, "places": 6, "zeros": True, "hideLabel": True, "color": "#c00000"},
    {"id": "hexa", "kind": "seven", "var": "lu_octet", "x": 370, "y": 10, "w": 80, "h": 54, "base": "hex", "places": 2, "ghost": False, "hideLabel": True},
    {"id": "tension", "kind": "seven", "var": "lu_nombre", "x": 460, "y": 10, "w": 200, "h": 54, "digits": 1, "unit": "mV", "hideLabel": True},
    {"id": "poste", "kind": "clock", "x": 690, "y": 10, "hideLabel": True},
    {"id": "cadran", "kind": "clock", "var": "lu_instant", "x": 10, "y": 100, "h": 150, "date": True, "numerals": True, "hideLabel": True, "color": "#00a0c0"},
    {"id": "nu", "kind": "clock", "var": "lu_instant", "x": 150, "y": 100, "h": 150, "seconds": False, "color": "blue"},
    {"id": "ecrite", "kind": "clock", "var": "lu_instant", "x": 290, "y": 100, "w": 200, "dial": "digits", "date": True, "color": "#c00000"},
    {"id": "sept", "kind": "clock", "var": "lu_instant", "x": 500, "y": 100, "w": 160, "dial": "seven", "seconds": False, "color": "#106010"},
    {"id": "poste_ecrit", "kind": "clock", "x": 500, "y": 190, "w": 160, "dial": "digits", "hideLabel": True},
    {**CADRE, "id": "entiere", "x": 10, "y": 260}, {**CADRE, "id": "remplie", "x": 220, "y": 260, "fit": "cover"},
    {**CADRE, "id": "etiree", "x": 430, "y": 260, "fit": "stretch", "sharp": True}, {**CADRE, "id": "taille", "x": 640, "y": 260, "fit": "real", "fill": "#ffffff"},
    {"id": "film", "kind": "picture", "var": "film", "x": 10, "y": 470, "w": 122, "h": 92, "hideLabel": True},
    {"id": "dite", "kind": "text", "var": "photo", "x": 150, "y": 470, "w": 200}, {"id": "tours", "kind": "field", "var": "tours", "x": 370, "y": 470},
    # Deux autres fenêtres, fermées tant qu'on ne les ouvre pas : l'une s'affiche dans celle du programme, l'autre a sa page.
    {"id": "va_dedans", "kind": "goto", "to": "#Dedans", "text": "Dedans", "x": 540, "y": 485, "w": 90}, {"id": "va_apart", "kind": "goto", "to": "#Apart", "text": "À part", "x": 640, "y": 485, "w": 90},
    *[e for nom, parent in (("Dedans", {"parent": "!main"}), ("Apart", {})) for e in (
        {"id": nom, "kind": "popup", **parent, "x": 0, "y": 700 if parent else 900, "w": 142, "h": 160},
        {"id": "film_" + nom, "kind": "picture", "var": "film", "in": nom, "x": 10, "y": 10, "w": 122, "h": 92, "hideLabel": True},
        {"id": "heure_" + nom, "kind": "clock", "in": nom, "x": 10, "y": 110, "w": 120, "dial": "digits", "hideLabel": True})]]


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    d = programme_des_indicateurs(tmp_path_factory.mktemp("indicateurs"), "Indicateurs", "web", ELEMENTS)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Indicateurs")


@pytest.fixture
def ouvre(programme, fenetre):  # noqa: F811
    """Ouvre la page du programme, dans une fenêtre où tout tient, à l'heure de ce fuseau."""
    def ouvrir(*args, fuseau="Europe/Paris", finesse=1, **options):
        def regler(page):
            reglages = page.context.new_cdp_session(page)
            reglages.send("Emulation.setTimezoneOverride", {"timezoneId": fuseau})
            if finesse != 1:                                        # un écran de plusieurs pixels par point
                reglages.send("Emulation.setDeviceMetricsOverride", {"width": 900, "height": 660, "deviceScaleFactor": finesse, "mobile": False})
        i, page, problemes = fenetre(programme, *args, largeur=900, hauteur=660, avant=regler, **options)
        expect(element(page, "chiffres").locator(".fe-seven")).to_have_attribute("aria-label", "0")
        return i, page, problemes
    return ouvrir


def style(page, nom, quoi, trait):
    """Ce que le navigateur retient de la feuille de style pour un trait du dessin d'un élément."""
    return element(page, nom).locator(quoi).first.evaluate("(e, trait) => getComputedStyle(e)[trait]", trait)


def ecrire(page, nom, valeur):
    """Règle une commande, comme le ferait un script de la page, et attend que le diagramme l'ait recopiée."""
    page.evaluate("""async ([nom, valeur]) => { await filaire.ecrire(nom, valeur); await essai.jusqua(nom === 'motif' ? nom : nom + ' lu', (v) => Object.is(v, valeur)); }""", [nom, valeur])


# Les segments que montre un afficheur, case par case : ceux qui sont allumés, un point s'il l'est, « : » pour deux points.
CASES = """(svg) => {
  const cases = [];
  let rang = 7;
  for (const e of svg.querySelectorAll('.fe-seg')) {
    const allume = e.classList.contains('on');
    if (e.tagName === 'circle') {
      if (Number(e.getAttribute('r')) < 1) { if (allume) cases[cases.length - 1] += '.'; rang = 7; }
      else if (rang === 8) rang = 7;
      else { cases.push(':'); rang = 8; }
    } else {
      if (rang >= 7) { cases.push(''); rang = 0; }
      if (allume) cases[cases.length - 1] += 'abcdefg'[rang];
      rang++;
    }
  }
  return cases.join(' ');
}"""


def cases(page, nom):
    """Avec les segments éteints dessinés : chaque case en a sept, puis son point."""
    return element(page, nom).locator("svg").evaluate(CASES)


def captee(page):
    """Ce que la page montre, en couleurs qu'on lit point par point."""
    image = Photo.open(io.BytesIO(page.screenshot())).convert("RGB")

    class Vue:
        l, h = image.size  # noqa: E741

        @staticmethod
        def pixel(x, y):
            return image.getpixel((int(x), int(y)))
    return Vue


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_les_sept_segments_dans_la_page(ouvre):
    """Un nombre allume les segments de ses chiffres, le point avec celui qu'il suit ; un afficheur au nombre de chiffres réglé
    range le sien à droite, derrière des zéros, et montre des tirets à celui qui n'y tient pas ; l'hexadécimal a ses lettres.
    Les segments éteints se devinent, ou ne sont pas dessinés. Chacun est dans son cadre, à sa couleur, son unité à droite."""
    _, page, _ = ouvre()
    assert [cases(page, n) for n in ("chiffres", "comptes", "tension")] == ["abcdef", " ".join(["abcdef"] * 6), "abcdef. abcdef"]
    assert element(page, "hexa").locator(".fe-seg").count() == 6 * 2                    # « 00 » : les segments allumés, rien d'autre
    for nombre, vus, tension in ((12.5, "bc abdeg. acdfg", "bc abdeg. acdfg"), (-3.25, "g abcdg. abdeg acdfg", "g abcdg. abcdg"), (float("nan"), "g g g", "g g g")):
        page.evaluate("async (v) => { await filaire.ecrire('nombre', v); await essai.jusqua('nombre lu', (x) => Object.is(x, v)); }", nombre)
        assert (cases(page, "chiffres"), cases(page, "tension")) == (vus, tension), nombre
    page.evaluate("Promise.all([filaire.ecrire('entier', -42), filaire.ecrire('octet', 0xb7), filaire.ecrire('nombre', 8.8)])")
    expect(element(page, "comptes").locator("svg")).to_have_attribute("aria-label", "-42")
    expect(element(page, "hexa").locator("svg")).to_have_attribute("aria-label", re.compile("b7$", re.I))
    expect(element(page, "tension").locator("svg")).to_have_attribute("aria-label", "8.8 mV")
    assert cases(page, "comptes") == "g abcdef abcdef abcdef bcfg abdeg"
    assert element(page, "hexa").locator(".fe-seg.on").count() == element(page, "hexa").locator(".fe-seg").count() == 5 + 3
    # Où ils sont, et leur couleur : le milieu du segment du haut et de la barre du milieu du premier chiffre, dans un dessin de
    # dix-huit de haut, penché, au milieu de son cadre.
    vu = captee(page)
    for nom, large, couleur in (("comptes", 6 * 11.5 + 1.575, (0xC0, 0, 0)), ("tension", 2 * 11.5 + 1.575 + 1.2 + 6.6 * 0.62 * 2, None)):
        b = element(page, nom).locator("svg").bounding_box()
        u = min((b["width"] - 20) / large, (b["height"] - 14) / 18)
        x, y = b["x"] + b["width"] / 2 - large * u / 2, b["y"] + b["height"] / 2 - 9 * u
        point = lambda px, py, case=0: vu.pixel(x + (1.575 + 11.5 * case + px - 0.0875 * py) * u, y + py * u)  # noqa: E731,B023
        assert point(5, 9) == (couleur or point(5, 0.85)), (nom, point(5, 9))
        assert (point(5, 0.85) == point(5, 9)) == (nom == "tension"), nom                 # le tiret n'allume que le milieu
        if couleur:
            assert point(5, 9, 1) != couleur and point(5, 0.85, 1) == couleur               # un zéro : tout, sauf le milieu
    # L'unité ne touche pas le dernier chiffre, et tient dans le cadre.
    cadre, unite, chiffre = (element(page, "tension").locator(q).last.bounding_box() for q in ("svg", ".fe-seven-unit", ".fe-seg"))
    assert chiffre["x"] + chiffre["width"] <= unite["x"] and unite["x"] + unite["width"] <= cadre["x"] + cadre["width"], (cadre, unite, chiffre)
    page.evaluate("filaire.ecrire('entier', 1234567)")
    expect(element(page, "comptes").locator("svg")).to_have_attribute("aria-label", "1234567")
    assert cases(page, "comptes") == "g g g g g g"


@pytest.mark.parametrize("fuseau", ["Europe/Paris", "America/Sao_Paulo"])
def test_l_heure_dans_la_page(ouvre, fuseau):
    """Un instant, en secondes depuis 1970, met les aiguilles à l'heure du poste ; en chiffres ou en sept segments, l'heure
    s'écrit ; la date dessous. Sans les secondes, deux aiguilles, et l'heure sans elles. Zéro, ce que vaut une variable que
    rien n'a écrite, n'est pas une heure ; une heure qui passe par minuit change de jour."""
    _, page, _ = ouvre(fuseau=fuseau)
    aiguilles = lambda nom: element(page, nom).locator(".fe-clock-hand, .fe-clock-second").evaluate_all(  # noqa: E731
        "(l) => l.filter((e) => e.getClientRects().length).map((e) => Number(e.getAttribute('transform').match(/rotate\\(([-\\d.]+)\\)/)[1]))")
    assert aiguilles("cadran") == aiguilles("nu") == [] and element(page, "ecrite").locator(".fe-clock-time").text_content() == "--:--:--" and cases(page, "sept") == "g g : g g"
    assert element(page, "cadran").locator("svg").get_attribute("aria-label") == "pas d'heure" and element(page, "cadran").locator(".fe-clock-date").text_content() == ""
    jours = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
    mois = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
    chiffres = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg", "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", ":": ":"}
    for instant in (1798641015, 1798671599.75, 1798671600, 1817078400, 951782400):            # un 30 décembre, deux fois la même minute de minuit, un 1er août, un 29 février
        ecrire(page, "instant", instant)
        t = datetime.datetime.fromtimestamp(math.floor(instant), zoneinfo.ZoneInfo(fuseau))
        date = f"{jours[t.weekday()]} {'1er' if t.day == 1 else t.day} {mois[t.month - 1]} {t.year}"
        heure, minute, seconde = (t.hour % 12 + t.minute / 60) * 30, (t.minute + t.second / 60) * 6, t.second * 6
        assert aiguilles("cadran") == pytest.approx([heure, minute, seconde], abs=0.01) and aiguilles("nu") == pytest.approx([heure, minute], abs=0.01), t
        assert element(page, "cadran").locator("svg").get_attribute("aria-label") == f"{date}, {t:%H:%M:%S}" and element(page, "cadran").locator(".fe-clock-date").text_content() == date
        assert element(page, "ecrite").locator("text").all_text_contents() == [f"{t:%H:%M:%S}", date]
        assert cases(page, "sept") == " ".join(chiffres[c] for c in f"{t:%H:%M}")
    assert element(page, "cadran").locator(".fe-clock-numeral").all_text_contents() == [str(n) for n in range(1, 13)] and element(page, "nu").locator(".fe-clock-numeral").count() == 0
    places = element(page, "cadran").locator(".fe-clock-numeral").evaluate_all("(l) => l.flatMap((e) => [Number(e.getAttribute('x')), Number(e.getAttribute('y'))])")
    assert places == pytest.approx([c for n in range(1, 13) for c in (34 * math.sin(n * math.pi / 6), -34 * math.cos(n * math.pi / 6))], abs=0.01)
    assert [element(page, n).locator(".fe-clock-tick").count() for n in ("cadran", "nu", "ecrite")] == [12, 12, 0]
    # La couleur qu'on lui règle est celle de l'aiguille des secondes, ou de l'heure écrite.
    assert [style(page, *q) for q in (("cadran", ".fe-clock-second", "stroke"), ("cadran", ".fe-clock-hub", "fill"), ("ecrite", ".fe-clock-time", "fill"), ("sept", ".fe-seg.on", "fill"))] == [
        "rgb(0, 160, 192)", "rgb(0, 160, 192)", "rgb(192, 0, 0)", "rgb(16, 96, 16)"]
    # L'instant n'est plus connu : plus d'aiguilles, ni d'heure, ni de date.
    ecrire(page, "instant", 0)
    assert aiguilles("cadran") == aiguilles("nu") == [] and cases(page, "sept") == "g g : g g"
    assert [element(page, n).locator(".fe-clock-date").text_content() for n in ("cadran", "ecrite")] == ["", ""] and element(page, "ecrite").locator(".fe-clock-time").text_content() == "--:--:--"


def test_une_horloge_sans_variable_dans_la_page(ouvre):
    """Une horloge liée à rien montre l'heure du poste, et la suit d'elle-même, à chaque seconde qui commence ; le programme
    fini, elle continue. Aucune variable de la page n'en dit rien."""
    i, page, _ = ouvre(fuseau="UTC")
    page.evaluate("""() => { window.vues = []; const t = document.querySelector('#poste_ecrit .fe-clock-time');
        const autre = document.querySelector('#poste svg');
        const noter = () => vues.push([t.textContent, Date.now() / 1000, autre.getAttribute('aria-label').slice(-8)]);
        new MutationObserver(noter).observe(t, { childList: true, characterData: true, subtree: true }); noter(); }""")
    page.wait_for_function("vues.length >= 4")
    vues = page.evaluate("vues")
    secondes = [int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in (v[0].split(":") for v in vues)]
    assert all((b - a) % 86400 == 1 for a, b in zip(secondes, secondes[1:])), vues                # une à une
    for (_, quand, _), lue in list(zip(vues, secondes))[1:]:
        assert 0 <= (quand - lue) % 86400 < 0.6, (quand, lue)                                  # et dès qu'elle commence
    page.evaluate("filaire.appuyer('arrêter')")
    expect(etat_de(page)).to_contain_text("terminé")
    combien = page.evaluate("vues.length")
    page.wait_for_function(f"vues.length >= {combien + 2}")
    # Retirée de la page, elle s'arrête : l'autre avance de deux secondes, pas elle.
    dite = page.evaluate("() => { const h = document.getElementById('poste'); window.retiree = h.querySelector('svg'); h.remove(); return retiree.getAttribute('aria-label'); }")
    combien = page.evaluate("vues.length")
    page.wait_for_function(f"vues.length >= {combien + 2}")
    assert page.evaluate("retiree.getAttribute('aria-label')") == dite
    # On lui redit une valeur, comme à tout élément : elle ne la montre pas, et garde l'heure.
    assert page.evaluate("""async () => { const { createElement } = await import('/filaire/js/elements.js');
        const e = createElement({ type: 'f64', control: false, style: 'clock', props: { dial: 'digits', seconds: false }, name: 'h', loose: true }, {});
        document.body.append(e.root);
        const vu = () => e.root.querySelector('.fe-clock-time').textContent;
        const vus = [0, 0, 1].map((v) => { e.set(v); return /^\\d\\d:\\d\\d$/.test(vu()); });
        e.root.remove();
        return vus; }""") == [True, True, True]
    assert page.evaluate("filaire.variables.length") == 5 + 5 + 4                            # les cinq nombres, leurs copies ; arrêter, tours, photo et film
    assert i.etat(0, page="")["values"]["photo"] is not None


def demandes(page):
    """Note ce que la page demande au programme : les images, (variable, combien de fois plus petite)."""
    vues = []
    page.on("request", lambda r: vues.append(tuple(re.search(r"/picture\?id=(\w+)&k=(\d+)", r.url).groups())) if "/picture?" in r.url else None)
    return vues


def test_une_image_dans_la_page(ouvre):
    """L'image qu'écrit le diagramme se montre entière au milieu de son cadre, coupée pour le remplir, étirée, ou à sa taille.
    La page la demande une fois par version et par cadre ; plus grande que son cadre, elle ne la prend qu'aussi fine qu'elle
    se voit. Vide, un dessin tient sa place."""
    vues = []

    def ecouter(page):
        vues.append(demandes(page))
    i, page, _ = ouvre()
    ecouter(page)
    noms = ("entiere", "remplie", "etiree", "taille")
    boite = lambda nom: element(page, nom).locator(".fe-picture")  # noqa: E731
    expect(boite("film").locator("canvas")).to_be_visible()
    for nom in noms:
        assert boite(nom).get_attribute("aria-label") == boite(nom).get_attribute("title") == "image vide"
        assert boite(nom).locator("canvas").is_visible() is False and boite(nom).locator(".fe-picture-none").is_visible()
    for motif, taille, reduites in ((1, "120 × 80", {"1"}), (4, "2400 × 1600", {"12", "8", "1"})):
        avant = len(vues[0])
        ecrire(page, "motif", motif)
        for nom in noms:
            expect(boite(nom)).to_have_attribute("aria-label", "image " + taille)
            expect(boite(nom).locator("canvas")).to_be_visible()
            assert boite(nom).locator(".fe-picture-none").is_visible() is False, nom
        expect(element(page, "dite").locator("output")).to_have_text("image " + taille)
        page.wait_for_timeout(250)
        photo = [k for v, k in vues[0][avant:] if v == "photo"]
        assert len(photo) == 4 and set(photo) == reduites, photo                       # une fois chacune ; aussi fine qu'il le faut
        vu = captee(page)
        surface = vu.pixel(100, 267)
        assert bien(quartiers(vu, 11, 261 + 33, 200, 134), QUARTIERS) and vu.pixel(100, 455) == surface not in QUARTIERS, motif
        assert bien(quartiers(vu, 221 - 50, 261, 300, 200)[1::2], QUARTIERS[1::2]) and bien([vu.pixel(223, 263), vu.pixel(418, 263), vu.pixel(223, 458), vu.pixel(418, 458)], QUARTIERS[::2]), motif
        assert bien(quartiers(vu, 431, 261, 200, 200), QUARTIERS), motif
        if motif == 1:
            assert bien(quartiers(vu, 641 + 40, 261 + 60, 120, 80, 0), QUARTIERS, 0) and vu.pixel(680, 350) == (255, 255, 255) == vu.pixel(700, 320)
        else:
            assert bien(quartiers(vu, 641, 261, 200, 200), QUARTIERS)
    # Une image de quatre pixels sur deux, étirée, « Pixels nets » : chacun garde sa couleur jusqu'à son bord ; ailleurs, elle se fond.
    ecrire(page, "motif", 2)
    expect(boite("etiree")).to_have_attribute("aria-label", "image 4 × 2")
    page.wait_for_timeout(150)
    vu = captee(page)
    assert vu.pixel(431 + 48, 300) == ROUGE and vu.pixel(431 + 52, 300) == BLEU and vu.pixel(431 + 48, 400) == BLEU and vu.pixel(431 + 52, 400) == ROUGE
    assert ROUGE[0] - 30 > vu.pixel(11 + 50, 261 + 75)[0] > BLEU[0] + 30, vu.pixel(11 + 50, 261 + 75)
    # À demi transparente : le fond du cadre se voit au travers.
    ecrire(page, "motif", 3)
    expect(boite("taille")).to_have_attribute("aria-label", "image 80 × 80")
    page.wait_for_timeout(150)
    vu = captee(page)
    assert vu.pixel(641 + 60 + 20, 261 + 60 + 20) == (255, 255, 255) and bien([vu.pixel(641 + 60 + 20, 261 + 60 + 60), vu.pixel(641 + 60 + 60, 261 + 60 + 40)], [(127, 127, 127), VERT])
    ecrire(page, "motif", 0)
    expect(boite("taille")).to_have_attribute("aria-label", "image vide")
    expect(boite("taille").locator(".fe-picture-none")).to_be_visible()
    assert boite("taille").locator("canvas").is_visible() is False
    assert i.etat(0, page="")["values"]["photo"]["w"] == 0


def test_une_image_se_redemande_plus_fine(ouvre):
    """Un écran à deux pixels par point en montre deux fois plus fin ; un cadre qui s'agrandit, aussi : l'image se redemande, même
    au programme qui a fini. Parti, il ne la donne plus : un cadre plus grand garde ce qu'on en a."""
    i, page, _ = ouvre("--motif=4", finesse=2)
    large = lambda nom, l: page.wait_for_function("([nom, l]) => document.querySelector('#' + nom + ' canvas').width === l", arg=[nom, l], timeout=5000)  # noqa: E731,E741
    large("entiere", 2400 // 5)                                       # deux cent deux points, quatre cent quatre pixels : cinq fois moins que l'image, et un peu
    large("remplie", 2400 // 3)
    page.evaluate("Object.assign(document.getElementById('entiere').style, { width: '602px', height: '602px' })")
    large("entiere", 2400 // 2)
    page.evaluate("filaire.appuyer('arrêter')")
    expect(etat_de(page)).to_contain_text("terminé")
    page.evaluate("Object.assign(document.getElementById('remplie').style, { width: '802px', height: '602px' })")
    large("remplie", 2400)
    i.tue()
    with page.expect_event("requestfailed", lambda demande: "/picture?" in demande.url, timeout=5000):
        page.evaluate("Object.assign(document.getElementById('entiere').style, { width: '1202px', height: '1202px' })")
    page.wait_for_timeout(100)
    assert element(page, "entiere").locator("canvas").is_visible() and page.evaluate("document.querySelector('#entiere canvas').width") == 2400 // 2


def test_une_image_qui_change_ou_qu_on_ne_voit_pas(ouvre):
    """Une image que le diagramme récrit à chaque tour se suit, une demande à la fois. Celle d'un élément qu'on ne voit pas
    n'est pas demandée ; montré, il prend la dernière. Le programme fini, chaque image reste, et suit son cadre."""
    _, page, _ = ouvre("--motif=1")
    vues = demandes(page)
    film = element(page, "film").locator("canvas")
    couleur = "(c) => Array.from(c.getContext('2d').getImageData(20, 15, 1, 1).data)"
    expect(film).to_be_visible()
    page.wait_for_timeout(700)
    combien = [v for v, _ in vues].count("film")
    assert 4 < combien < 90 and "photo" not in [v for v, _ in vues[8:]], vues                  # soixante-dix tours : la page n'en suit que ce qu'elle peut
    # Un programme lent à répondre, soixante millisecondes : on n'en demande pas une autre avant d'avoir celle-ci.
    page.evaluate("""() => { const demande = window.fetch; let ensemble = 0; window.auPlus = 0;
        window.fetch = async (adresse, ...suite) => {
            if (!String(adresse).includes('/picture?id=film')) return demande(adresse, ...suite);
            auPlus = Math.max(auPlus, ++ensemble);
            try { await new Promise((fini) => setTimeout(fini, 60)); return await demande(adresse, ...suite); } finally { ensemble--; } }; }""")
    a = film.evaluate(couleur)
    page.wait_for_timeout(400)
    b = film.evaluate(couleur)
    assert page.evaluate("auPlus") == 1
    assert a[1:] == b[1:] == [0x40, 0x60, 255] and a[0] != b[0], (a, b)
    # Cachée : plus une demande ; ni quand la variable change.
    page.evaluate("for (const n of ['film', 'entiere', 'remplie', 'etiree', 'taille']) document.getElementById(n).style.display = 'none'")
    page.wait_for_timeout(200)
    vues.clear()
    ecrire(page, "motif", 5)
    page.wait_for_timeout(300)
    assert vues == []
    page.evaluate("for (const n of ['film', 'entiere']) document.getElementById(n).style.display = ''")
    page.wait_for_timeout(300)
    assert [v for v, _ in vues].count("photo") == 1 and [v for v, _ in vues].count("film") > 3
    assert element(page, "entiere").locator("canvas").evaluate("(c) => [c.width, c.height]") == [80, 120]
    # Le programme fini : la dernière image reste ; un cadre plus grand, qui en voudrait davantage, garde ce qu'on en a.
    page.evaluate("filaire.appuyer('arrêter')")
    expect(etat_de(page)).to_contain_text("terminé")
    page.wait_for_timeout(300)
    tour = int(element(page, "tours").locator("output").inner_text())
    assert film.evaluate(couleur) == [tour * 7 % 200, 0x40, 0x60, 255]
    page.evaluate("document.getElementById('film').style.width = '400px'")
    page.wait_for_timeout(200)
    assert film.is_visible() and film.evaluate(couleur) == [tour * 7 % 200, 0x40, 0x60, 255]


def test_dans_d_autres_fenetres(ouvre):
    """Une horloge et une image vivent de même dans une autre fenêtre, qu'elle s'affiche dans la page ou qu'elle ait la sienne :
    fermée, elle ne demande rien ; ouverte, l'heure y avance et l'image s'y suit. Le programme fini, la dernière image reste, et
    une fenêtre qu'on rouvre la montre."""
    _, page, _ = ouvre()
    lue = "(c) => Array.from(c.getContext('2d').getImageData(20, 15, 1, 1).data).join()"
    film = lambda ou, nom: element(ou, "film_" + nom).locator("canvas")  # noqa: E731
    change = "([id, avant]) => { const c = document.querySelector('#' + id + ' canvas'); return c.width === 40 && (" + lue + ")(c) !== avant; }"
    reste = "([id, voulue]) => { const c = document.querySelector('#' + id + ' canvas'); return c.width === 40 && (" + lue + ")(c) === voulue; }"
    vues = demandes(page)
    page.evaluate("document.getElementById('film').style.display = 'none'")
    page.wait_for_timeout(200)
    vues.clear()
    page.wait_for_timeout(300)
    assert vues == []
    element(page, "va_dedans").click()
    with page.expect_popup() as ouverte:
        element(page, "va_apart").click()
    a_part = ouverte.value
    for ou, nom in ((page, "Dedans"), (a_part, "Apart")):
        expect(film(ou, nom)).to_be_visible()
        avant = film(ou, nom).evaluate(lue)
        ou.wait_for_function(change, arg=["film_" + nom, avant], timeout=3000)
        heure = element(ou, "heure_" + nom).locator(".fe-clock-time")
        expect(heure).not_to_have_text(heure.text_content(), timeout=3000)
    page.evaluate("filaire.appuyer('arrêter')")
    expect(etat_de(page)).to_contain_text("terminé")
    derniere = lambda: f"{int(element(page, 'tours').locator('output').inner_text()) * 7 % 200},64,96,255"  # noqa: E731
    page.wait_for_function("(n) => document.querySelector('#tours output').innerText !== n", arg="0")
    for ou, nom in ((page, "Dedans"), (a_part, "Apart")):
        ou.wait_for_function(reste, arg=["film_" + nom, derniere()], timeout=3000)
    ferme(a_part)
    page.wait_for_timeout(300)
    with page.expect_popup() as rouverte:
        element(page, "va_apart").click()
    expect(film(rouverte.value, "Apart")).to_be_visible()
    rouverte.value.wait_for_function(reste, arg=["film_Apart", derniere()], timeout=3000)


def test_le_script_de_la_page_prend_une_image(ouvre):
    """« filaire.image » rend les pixels d'une image, pour un canevas : entière, ou k fois plus petite ; de rien si elle est
    vide. « lire » n'en donne que la taille. Ce qui n'est pas une image, ou que la vue ne lie pas, est refusé et dit pourquoi."""
    _, page, _ = ouvre("--motif=1")
    page.wait_for_function("filaire.lire('photo').w === 120")
    lu = page.evaluate("""async () => {
        const [entiere, petite] = [await filaire.image('photo'), await filaire.image('photo', 4)];
        const point = (im, x, y) => Array.from(im.data.slice(4 * (y * im.width + x), 4 * (y * im.width + x) + 4));
        return { sorte: entiere instanceof ImageData, tailles: [entiere.width, entiere.height, petite.width, petite.height],
                 coins: [point(entiere, 0, 0), point(entiere, 119, 0), point(entiere, 59, 39), point(entiere, 60, 40), point(petite, 29, 19)],
                 lire: filaire.lire('photo'), refus: [await essai.refus(() => filaire.image('nombre')), await essai.refus(() => filaire.image('rien'))] }; }""")
    assert lu["sorte"] and lu["tailles"] == [120, 80, 30, 20] and lu["coins"] == [[*c, 255] for c in (ROUGE, VERT, ROUGE, ORANGE, ORANGE)], lu
    assert (lu["lire"]["w"], lu["lire"]["h"]) == (120, 80) and lu["refus"][0] == "filaire : « nombre » n'est pas une image" and "ne lie pas de variable « rien »" in lu["refus"][1], lu
    ecrire(page, "motif", 0)
    page.wait_for_function("filaire.lire('photo').w === 0")
    assert page.evaluate("filaire.image('photo')") is None


# --- sur la face-avant d'un VI ---------------------------------------------------------------------------------------------------

def regle_la_face(page, cle, valeur):
    """Règle un champ de la fiche d'un élément de la face-avant, et attend que la fiche le montre."""
    champ = page.locator(f'#inspector [data-key="fa-{cle}"]')
    if champ.evaluate("(e) => e.tagName") == "SELECT":
        champ.select_option(valeur)
    else:
        champ.fill(str(valeur))
        champ.press("Enter")
    expect(page.locator(f'#inspector [data-key="fa-{cle}"]')).to_have_value(str(valeur))


def test_les_indicateurs_sur_la_face_avant(app):  # noqa: F811
    """Un nombre s'y montre aussi en 7 segments ou en horloge, une image en image, sans que le VI change de format. Exécuté
    seul, il les fait vivre : l'image qu'il écrit se montre, réduite à son cadre ; il a fini, elle reste, et l'outil la donne
    entière. Relancé, il en montre de nouvelles."""
    srv, page = app
    places = {"motif": (20, 20), "nombre": (160, 20), "instant": (300, 20), "arreter": (440, 20), "photo": (20, 90), "lu_nombre": (280, 90), "lu_instant": (280, 180), "tours": (480, 90)}
    elements = [{"var": v, "x": x, "y": y} for v, (x, y) in places.items()]
    ecrit(srv, page, "Indicateurs", {"Main": (*diagramme(), elements + [{"var": v, "hidden": True} for v in ("entier", "octet", "lu_entier", "lu_octet", "lu_motif", "film")])})
    face(page)
    modifier(page)
    # Une image qu'on n'a pas réglée se lit : sa taille. Sa fiche la montre.
    assert item(page, "photo").locator("output").count() == 1 and item(page, "photo").locator(".fe-picture").count() == 0
    choisit_sur_la_face(page, "photo")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Afficheur d'image", "Texte"]
    regle_la_face(page, "style", "picture")
    expect(item(page, "photo").locator(".fe-picture-none")).to_be_visible()
    page.locator('#inspector [data-key="fa-fit-stretch"]').click()
    expect(item(page, "photo").locator(".fe-picture")).to_have_class(re.compile(r"\bfit-stretch\b"))
    choisit_sur_la_face(page, "lu_nombre")
    regle_la_face(page, "style", "seven")
    regle_la_face(page, "places", 5)
    expect(item(page, "lu_nombre").locator(".fe-seg.on")).to_have_count(6)
    choisit_sur_la_face(page, "lu_instant")
    regle_la_face(page, "style", "clock")
    page.locator('#inspector [data-key="fa-dial-digits"]').click()
    expect(item(page, "lu_instant").locator(".fe-clock-time")).to_have_text("--:--:--")
    regle_la_face(page, "seconds", "0")
    expect(item(page, "lu_instant").locator(".fe-clock-time")).to_have_text("--:--")
    save(page)
    vi = saved_vi(srv, "Indicateurs", "Main")
    regles = {x["var"]: {k: v for k, v in x.items() if k not in ("var", "x", "y")} for x in sans_famille(vi["panel"]["items"]) if "style" in x}
    assert regles == {"photo": {"style": "picture", "fit": "stretch"}, "lu_nombre": {"style": "seven", "places": 5}, "lu_instant": {"style": "clock", "dial": "digits", "seconds": False}}, regles
    assert vi["format"] < 43, vi["format"]                                                    # ces formes n'en demandent pas un récent
    utiliser(page)
    demande = []
    page.on("request", lambda r: demande.append(r.url.split("/api/face/picture?")[1]) if "/api/face/picture?" in r.url else None)
    execute(page, "En cours…")

    def saisit(nom, valeur):
        champ = item(page, nom).locator("input.fe-box")
        champ.fill(str(valeur))
        champ.press("Enter")
    photo = item(page, "photo").locator("canvas")
    point = lambda x, y: tuple(photo.evaluate("(c, [x, y]) => Array.from(c.getContext('2d').getImageData(x * c.width, y * c.height, 1, 1).data)", [x, y])[:3])  # noqa: E731
    quatre = lambda: [point(x, y) for y in (0.25, 0.75) for x in (0.25, 0.75)]  # noqa: E731
    saisit("motif", 4)
    expect(item(page, "photo").locator(".fe-picture")).to_have_attribute("aria-label", "image 2400 × 1600")
    expect(photo).to_be_visible()
    assert quatre() == [ROUGE, VERT, BLEU, ORANGE]
    saisit("nombre", 3.14)
    expect(item(page, "lu_nombre").locator(".fe-seven")).to_have_attribute("aria-label", "3.14")
    assert item(page, "lu_nombre").locator("svg").evaluate(CASES) == "  abcdg. bc bcfg"
    heure = datetime.datetime.now()
    saisit("instant", int(heure.timestamp()))
    expect(item(page, "lu_instant").locator(".fe-clock-time")).to_have_text(f"{heure:%H:%M}")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    assert demande and all(int(d.split("k=")[1]) >= 8 for d in demande if d.startswith("id=photo&") and d != "id=photo&k=1"), demande
    # Le programme n'est plus là : l'outil a gardé ses images, entières, quoi qu'on lui demande. Celle qu'on voit peut être la
    # dernière que le programme ait donnée en partant, réduite.
    demandee = urllib.request.Request(srv.url + "/api/face/picture?id=photo&k=8", headers={"X-Filaire-Token": srv.token})
    limite = time.time() + 20
    while True:
        with urllib.request.urlopen(demandee, timeout=30) as r:
            gardee = r.read()
        if gardee[:8] == struct.pack("<II", 2400, 1600) or time.time() > limite:
            break
        time.sleep(0.1)
    assert gardee[:8] == struct.pack("<II", 2400, 1600) and len(gardee) == 8 + 4 * 2400 * 1600, (gardee[:8], len(gardee))
    assert photo.is_visible() and quatre() == [ROUGE, VERT, BLEU, ORANGE]
    # Relancé, avec le motif qu'on y a laissé : c'est de nouveau le programme qui les donne.
    execute(page, "En cours…")
    expect(item(page, "photo").locator(".fe-picture")).to_have_attribute("aria-label", "image 2400 × 1600")
    saisit("motif", 1)
    expect(item(page, "photo").locator(".fe-picture")).to_have_attribute("aria-label", "image 120 × 80")
    page.wait_for_function("document.querySelector('.face-item[data-key=\"v:photo\"] canvas').width === 120")
    assert quatre() == [ROUGE, VERT, BLEU, ORANGE]
    saisit("motif", 0)
    expect(item(page, "photo").locator(".fe-picture-none")).to_be_visible()
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- dans l'éditeur : l'onglet « IHM » --------------------------------------------------------------------------------------

def cles(page):
    """Les champs que la fiche montre, dans l'ordre, sans ceux de tout élément."""
    communs = "id var kind label hideLabel onClick events state dimmed invisible look place x y w h dup front back del".split()
    return [k for k in page.evaluate("() => [...document.querySelectorAll('#inspector [data-key]')].map((e) => e.dataset.key)") if k[3:] not in communs]


def options(page, cle):
    """Les formes que propose une liste de la fiche."""
    return fiche(page, cle).locator("option").evaluate_all("(l) => l.map((o) => o.value)")


def test_la_palette_et_la_fiche_des_indicateurs(atelier):  # noqa: F811
    """Trois lignes de la palette, chacune à sa taille d'office. La fiche d'un afficheur 7 segments : ses chiffres, ses zéros
    quand leur nombre est réglé, ses segments éteints ; celle d'une horloge, qui n'est à lier à rien : aiguilles, chiffres
    ou segments, et ce que chacun règle ; celle d'une image : son ajustement. La vue est au format 11."""
    srv, page, _ = atelier
    noeuds, fils, variables = diagramme()
    variables = [{**v, "base": "hex"} if v["id"] == "lu_octet" else v for v in variables]
    d = dessine_dans(srv, page, vis={"Main": (noeuds, fils, variables)}, nom="Indicateurs")
    page.locator('.vd-pal[data-kind="seven"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    assert canevas(page)["places"]["afficheur1"][2:] == [180, 74]
    # Un afficheur 7 segments : le nombre de ses chiffres, et de quoi le remplir une fois qu'il est réglé.
    regle(page, "vi-var", "lu_nombre")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    design = ["vi-" + c for c in DESIGN]
    assert cles(page) == ["vi-unit", "vi-digits", "vi-places", "vi-ghost", "vi-color", *design, "vi-font", "vi-labelInk", "vi-fill", "vi-border", "vi-borderWidth", "vi-radius"]
    regle(page, "vi-places", 4)
    expect(fiche(page, "vi-zeros")).to_have_value("0")
    chiffre = pose(page, "afficheur1").locator(".fe-seg")
    expect(chiffre).to_have_count(4 * 8)
    regle(page, "vi-zeros", "1")
    regle(page, "vi-ghost", "0")
    expect(chiffre).to_have_count(4 * 6)                                                      # 0000, et rien d'éteint
    regle(page, "vi-digits", 1)
    expect(chiffre).to_have_count(4 * 6 + 1)
    regle(page, "vi-places", 40)
    expect(fiche(page, "vi-places")).to_have_value("16")
    regle(page, "vi-places", "")
    expect(fiche(page, "vi-zeros")).to_have_count(0)                                          # sans cases en plus, plus de zéros à y mettre
    expect(chiffre).to_have_count(2 * 6 + 1)
    regle(page, "vi-unit", "V")
    expect(pose(page, "afficheur1").locator(".fe-seven-unit")).to_have_text("V")
    # Un nombre se montre aussi en horloge ; un entier s'écrit dans la base de sa variable.
    assert "seven" in options(page, "vi-kind") and "clock" in options(page, "vi-kind")
    regle(page, "vi-var", "lu_octet")
    expect(pose(page, "afficheur1").locator("svg")).to_have_attribute("aria-label", re.compile("^0x0+ V$"))
    # Une horloge n'est pas à lier : la vue ne la compte pas parmi ce qui l'est, et sa fiche dit ce qu'elle montre.
    page.locator('.vd-pal[data-kind="clock"]').click()
    expect(fiche(page, "vi-id")).to_have_value("horloge1")
    assert canevas(page)["places"]["horloge1"] == [20, 110, 130, 150] and page.locator("#inspector .insp-kind").inner_text() == "Indicateur — l'heure du PC"
    assert "loose" not in pose(page, "horloge1").get_attribute("class").split() and pose(page, "horloge1").locator(".fe-label").count() == 0
    dit = pose(page, "horloge1").locator("svg")
    montree = dit.get_attribute("aria-label")
    assert re.fullmatch(r"\S+ \S+ \S+ \d{4}, \d\d:\d\d:\d\d", montree)
    expect(dit).not_to_have_attribute("aria-label", montree)                                  # elle avance sur le canevas
    cadran = ["vi-alone", "vi-dial", "vi-dial-hands", "vi-dial-digits", "vi-dial-seven", "vi-seconds", "vi-date"]
    assert cles(page) == [*cadran, "vi-numerals", "vi-color", *design, "vi-font", "vi-ink", "vi-labelInk", "vi-fill", "vi-border"]
    regle(page, "vi-numerals", "1")
    regle(page, "vi-date", "1")
    regle(page, "vi-seconds", "0")
    expect(pose(page, "horloge1").locator(".fe-clock-numeral")).to_have_count(12)
    assert pose(page, "horloge1").locator(".fe-clock-second").count() == 0 and pose(page, "horloge1").locator(".fe-clock-date").count() == 1
    fiche(page, "vi-dial-seven").click()
    expect(pose(page, "horloge1").locator(".fe-clock-seven")).to_have_count(1)
    expect(fiche(page, "vi-numerals")).to_have_count(0)
    assert cles(page) == [*cadran, "vi-ghost", "vi-color", *design, "vi-font", "vi-ink", "vi-labelInk", "vi-fill", "vi-border"]
    regle(page, "vi-color", "red")
    # Une image : sa place, comment elle y tient.
    page.locator('.vd-pal[data-kind="picture"]').click()
    expect(fiche(page, "vi-id")).to_have_value("image1")
    assert canevas(page)["places"]["image1"][2:] == [240, 190] and pose(page, "image1").locator(".fe-picture-none").is_visible()
    assert "loose" in pose(page, "image1").get_attribute("class").split()
    regle(page, "vi-var", "photo")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — image")
    assert cles(page) == ["vi-fit", "vi-fit-whole", "vi-fit-cover", "vi-fit-stretch", "vi-fit-real", "vi-sharp", *design, "vi-font", "vi-labelInk", "vi-fill", "vi-border", "vi-borderWidth", "vi-radius"]
    assert options(page, "vi-kind") == ["picture", "text"]
    fiche(page, "vi-fit-cover").click()
    expect(pose(page, "image1").locator(".fe-picture")).to_have_class(re.compile(r"\bfit-cover\b"))
    regle(page, "vi-sharp", "1")
    expect(pose(page, "image1").locator(".fe-picture")).to_have_class(re.compile(r"\bsharp\b"))
    enregistre(page)
    ecrits = [{"design": "soft", **e} for e in (
        {"id": "afficheur1", "kind": "seven", "var": "lu_octet", "x": 20, "y": 20, "ghost": False, "digits": 1, "unit": "V"},
        {"id": "horloge1", "kind": "clock", "role": "indicator", "x": 20, "y": 110, "hideLabel": True, "numerals": True, "date": True, "seconds": False, "dial": "seven", "color": "red"},
        {"id": "image1", "kind": "picture", "var": "photo", "x": 20, "y": 180, "fit": "cover", "sharp": True})]
    assert sur_le_disque(d) == {"format": 11, "window": {"w": 640, "h": 480}, "items": ecrits}, sur_le_disque(d)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-2000:]
    # Rien ne reste à lier ; sans ces trois formes, la vue revient à un format plus ancien.
    page.locator(".vd-sheet").click(position={"x": 600, "y": 460})
    expect(fiche(page, "vw-count")).to_have_text("3 éléments, 2 liés")
    for nom in ("horloge1", "image1"):
        choisit(page, nom)
        fiche(page, "vi-del").click()
        expect(pose(page, nom)).to_have_count(0)
    choisit(page, "afficheur1")
    regle(page, "vi-kind", "field")
    enregistre(page)
    assert sur_le_disque(d)["format"] == 2 and sur_le_disque(d)["items"] == [{**ecrits[0], "kind": "field"}]


def test_l_apercu_d_une_horloge_et_d_une_image(atelier):  # noqa: F811
    """Le programme simulé donne une mire à la place de chaque image, et l'heure qu'il est à la variable que montre une
    horloge ; le script de la page prend la mire comme il prendrait l'image du programme."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {"format": 11, "window": {"w": 640, "h": 480, "stop": "arrêter"}, "items": [
        {"id": "heure", "kind": "clock", "var": "lu_instant", "x": 20, "y": 20, "w": 160, "dial": "digits"}, {"id": "poste", "kind": "clock", "x": 200, "y": 20},
        {"id": "nombre", "kind": "seven", "var": "lu_nombre", "x": 350, "y": 20}, {"id": "image", "kind": "picture", "var": "photo", "x": 20, "y": 200, "w": 102, "h": 96}]},
        {"perso.js": "filaire.image('photo', 4).then((im) => { window.prise = [im.width, im.height]; });\n"}, vis={"Main": diagramme()}, nom="Indicateurs")
    vue_ = apercu(page)
    toile = vue_.locator("#image canvas")
    expect(toile).to_be_visible()
    # Huit bandes, un dégradé dessous ; trois cent vingt sur deux cent quarante, réduite au cadre.
    lu = toile.evaluate("(c) => { const p = (x, y) => Array.from(c.getContext('2d').getImageData(x * c.width, y * c.height, 1, 1).data).slice(0, 3); return [c.width, c.height, p(0.06, 0.3), p(0.69, 0.3), p(0.94, 0.3), p(0.02, 0.9)[0] < 20, p(0.98, 0.9)[0] > 235]; }")
    assert lu == [106, 80, [235, 235, 235], [235, 16, 16], [16, 16, 16], True, True], lu
    vue_.wait_for_function("window.prise")
    assert vue_.evaluate("window.prise") == [80, 60] and vue_.locator("#image .fe-picture").get_attribute("aria-label") == "image 320 × 240"
    ecart = vue_.evaluate("""() => { const t = document.querySelector('#heure .fe-clock-time').textContent.split(':').map(Number), n = new Date();
        return (n.getHours() * 3600 + n.getMinutes() * 60 + n.getSeconds() - (t[0] * 3600 + t[1] * 60 + t[2]) + 86400) % 86400; }""")
    assert ecart <= 2, ecart
    avant = vue_.locator("#heure .fe-clock-time").text_content()
    expect(vue_.locator("#heure .fe-clock-time")).not_to_have_text(avant)
    # Qu'on arrête la simulation, l'heure de la variable s'arrête ; celle du PC, non.
    page.locator('[data-key="vp-vary-all"]').uncheck()
    page.wait_for_timeout(300)
    figee, poste = vue_.locator("#heure .fe-clock-time").text_content(), vue_.locator("#poste svg").get_attribute("aria-label")
    expect(vue_.locator("#poste svg")).not_to_have_attribute("aria-label", poste)
    assert vue_.locator("#heure .fe-clock-time").text_content() == figee


# Une page à soi : une horloge qui n'est liée à rien, une autre qu'un nombre met à l'heure, une image, un nombre en segments ; et
# une forme qui n'existe pas sans variable.
PAGE = """<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Mon banc</title><link rel="stylesheet" href="filaire/style.css"><link rel="stylesheet" href="filaire/vue.css"></head>
<body>
<div id="poste" data-filaire='{"kind":"clock","dial":"digits","hideLabel":true}'></div>
<div id="heure" data-filaire='{"kind":"clock","var":"lu_instant","dial":"seven","seconds":false}'></div>
<div id="image" data-filaire='{"kind":"picture","var":"photo","fit":"cover"}' style="width: 162px; height: 142px"></div>
<div id="nombre" data-filaire='{"kind":"seven","var":"lu_nombre","places":4,"digits":1}'></div>
<script src="filaire.js" data-dessin></script>
<script type="module" src="filaire/js/vue.js"></script>
</body>
</html>
"""


def test_dans_une_page_ecrite_a_la_main(atelier):  # noqa: F811
    """Une boîte « data-filaire » prend ces formes comme les autres ; une horloge sans « var » montre l'heure du poste, sans
    que la page ait rien à redire."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {"format": 2, "window": {"title": "Mon banc", "w": 420, "h": 420, "stop": "arrêter"}, "page": "index.html"}, {"index.html": PAGE},
                 vis={"Main": diagramme()}, nom="Indicateurs")
    vue_ = apercu(page)
    page.locator('[data-key="vp-vary-all"]').uncheck()
    assert [e for e, _ in journal(page)] == ["info"], journal(page)
    champ = ligne(page, "nombre lu").locator("input.fe-box")
    champ.fill("-1,5")
    champ.press("Enter")
    expect(vue_.locator("#nombre svg")).to_have_attribute("aria-label", "-1.5")
    assert vue_.locator("#nombre svg").evaluate(CASES) == " g bc. acdfg"
    expect(vue_.locator("#image canvas")).to_be_visible()
    assert re.fullmatch(r"\d\d:\d\d:\d\d", vue_.locator("#poste .fe-clock-time").text_content())
    lue = vue_.locator("#poste .fe-clock-time").text_content()
    expect(vue_.locator("#poste .fe-clock-time")).not_to_have_text(lue)
    champ = ligne(page, "instant lu").locator("input.fe-box")
    champ.fill("0")
    champ.press("Enter")
    expect(vue_.locator("#heure svg")).to_have_attribute("aria-label", "pas d'heure")


def test_l_aide_dit_les_indicateurs(app):  # noqa: F811
    """« Face-avant » dit les trois formes et leurs réglages ; « Dessiner l'IHM », ce que le script de la page prend d'une image."""
    _, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("Un afficheur 7 segments", "« Nombre de chiffres » en fixe les cases", "une valeur qui n'y tient pas se montre par des tirets", "« Zéros devant »", "« Segments éteints »",
                  "Une horloge", "celui que rend le bloc « Horodatage »", "Sans variable, elle montre l'heure du PC, et avance seule", "sur une face-avant comme dans l'IHM du projet",
                  "Un afficheur d'image",
                  "« Ajustement » la montre entière, lui fait remplir le cadre, l'étire, ou la garde à sa taille", "« Pixels nets »", "Sous la forme « Texte », on n'en lit que la taille"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("filaire.image(nom, k)", "les pixels d'une variable de type image", "les chiffres à segments, l'horloge, l'image"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
