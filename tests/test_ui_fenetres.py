"""Plusieurs fenêtres dans l'IHM d'un programme, à l'écran.

    python3 -m pytest tests/test_ui_fenetres.py
"""
import json
import os
import re
import shutil
import subprocess
import time

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect

from harness import chromium_des_essais
from test_core import cli
from test_face_avant import projet
from test_fenetres_ihm import EXEMPLE, LUES, ZONE, dessin, programme_du_banc
from test_fenetres_ihm import banc as le_vi
from test_ihm_transport import Ihm
from test_ui import box_of, browser  # noqa: F401
from test_ui_ihm import port_libre
from test_ui_proprietes import sans_fenetre  # noqa: F401
from test_vue_web import vue


class Programmes:
    """Les programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = projet_du_banc(self.racine, nom) if nom != "DemoVueFenetres" else shutil.copytree(EXEMPLE, os.path.join(self.racine, nom))
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


# La vue à deux écrans : « niveau » n'est que sur le second ; le journal a de quoi changer d'écran, et un texte sur le premier.
ECRANS = {"screens": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]}
SUR_LES_ECRANS = [{"id": "Suite", "kind": "goto", "in": "Journal", "x": 250, "y": 120, "to": "+1"}, {"id": "Retour", "kind": "goto", "x": 20, "y": 300, "to": "un"},
                  {"id": "Premier", "kind": "label", "x": 200, "y": 60, "text": "Premier écran", "screen": "un"}, {"id": "Second", "kind": "label", "x": 200, "y": 90, "text": "Second écran", "screen": "deux"}]
# Une page écrite à la main qui garde les éléments de l'outil, et ses fenêtres.
PAGE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>À la main</title><link rel="stylesheet" href="filaire/style.css"><link rel="stylesheet" href="filaire/vue.css"></head>
<body class="filaire-vue">
<div id="filaire-zone"><div class="face-sheet" id="filaire-feuille">
  <div id="niveau" class="face-item vue-item" style="left: 20px; top: 20px; width: 120px" data-filaire='{"kind":"field","var":"niveau"}'></div>
  <p style="position: absolute; left: 20px; top: 90px"><a href="#" data-vers="#Reglages">Réglages…</a> <button type="button" id="rien" data-vers="#Rien">Rien</button></p>
  <div id="Reglages" hidden data-filaire='{"kind":"popup","text":"Réglages","parent":"!main","x":40,"y":60,"w":280,"h":160,"modal":true}'>
    <div id="nom" class="face-item vue-item" style="left: 10px; top: 10px; width: 160px" data-filaire='{"kind":"text","var":"nom"}'></div>
    <button type="button" id="finit" data-vers="!close" style="position: absolute; left: 10px; top: 80px">Fermer</button>
  </div>
  <div id="Journal" hidden data-filaire='{"kind":"popup","text":"Journal","shown":true,"w":200,"h":90}'>
    <div id="texte" class="face-item vue-item" style="left: 10px; top: 10px; width: 160px" data-filaire='{"kind":"text","var":"texte"}'></div>
  </div>
</div></div>
<script src="filaire.js" data-dessin></script>
<script type="module" src="filaire/js/vue.js"></script>
</body></html>
"""


# La feuille de style et le script d'une vue : le script dit où il est, et remplit un cadre de la fenêtre « Journal ».
PERSO = {"perso.css": "#Reglages input, #Journal input { letter-spacing: 3px; }\n#Journal { --encre-du-journal: 7px; }\n",
         "perso.js": """document.documentElement.dataset.ici = filaire.fenetre.nom || 'programme';
if (filaire.fenetre.nom === 'Journal') filaire.ecouter('niveau', (v) => { document.documentElement.dataset.niveau = v; });
"""}


def projet_du_banc(racine, nom):
    """Le projet d'un de ces programmes."""
    if nom == "VuePage":
        fenetre_ = {"title": "À la main", "w": ZONE["w"], "h": ZONE["h"], "stop": "stop"}
        return vue(projet(racine, {"Main": le_vi("element")}, nom=nom), {"format": 2, "window": fenetre_, "page": "index.html"}, {"index.html": PAGE})
    if nom == "VueEcrans":
        return vue(projet(racine, {"Main": le_vi("element")}, nom=nom), {**dessin(SUR_LES_ECRANS), **ECRANS}, {})
    if nom == "VueStyle":
        return vue(projet(racine, {"Main": le_vi("element")}, nom=nom), dessin(), PERSO)
    return programme_du_banc(racine, nom, **REGLAGES.get(nom, {}))


# Ce que certains demandent en plus : d'autres réglages de la fenêtre du programme.
REGLAGES = {"VuePleine": {"start": "fullscreen"}, "FacePleine": {"start": "fullscreen"}, "VueEchelle": {"fit": "scale"}, "FaceEchelle": {"fit": "scale"}}


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("fenetres"))


# Une vraie fenêtre ne se déplace ni ne se retaille sous Chromium piloté : ce que sa page demande est noté.
DEMANDES = """window.demandes = [];
window.moveTo = (x, y) => { demandes.push(['place', x, y]); };
window.resizeTo = (w, h) => { demandes.push(['taille', w, h]); };"""


@pytest.fixture
def fenetre(browser):  # noqa: F811
    """Lance un programme et ouvre sa page dans Chromium, à la taille de sa fenêtre : rend (programme, page). Ce que la console
    dit en erreur, dans l'une ou l'autre de ses pages, fait échouer l'essai."""
    ouverts = []

    def ouvrir(exe, largeur=ZONE["w"], hauteur=ZONE["h"], script="", avant=None):
        i = Ihm(exe, bonjour=False, env={"FILAIRE_IHM_GRACE_MS": "400"})
        contexte = browser.new_context(viewport={"width": largeur, "height": hauteur})
        contexte.set_default_timeout(8000)
        contexte.add_init_script(DEMANDES + script)
        if avant:
            avant(contexte)
        problemes = []
        contexte.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        contexte.on("weberror", lambda e: problemes.append(str(e.error)))
        ouverts.append((i, contexte, problemes))
        page = contexte.new_page()
        page.goto(f"http://127.0.0.1:{i.port}/?t={i.jeton}")
        return i, page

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


class Banc:
    """Un programme du banc, dans Chromium : sa page, et celles de ses autres fenêtres."""

    def __init__(self, i, page, vue):
        self.i, self.page, self.vue = i, page, vue
        page.wait_for_selector(".face-item", state="attached")

    def valeurs(self):
        """Tout ce que le programme sait à présent."""
        self.i.etat(since=0, page="")
        return self.i.valeurs

    def pause(self):
        """Un instant, pendant lequel Playwright apprend ce que font les pages."""
        for p in self.page.context.pages:
            if not p.is_closed():
                p.wait_for_timeout(20)
                return
        time.sleep(0.02)

    def attend(self, condition, delai=6):
        """Relit ce que sait le programme jusqu'à ce que la condition en soit vraie."""
        limite = time.time() + delai
        while not condition(self.valeurs()):
            assert time.time() < limite, ("pas à temps", self.i.valeurs)
            self.pause()

    def cle(self, nom):
        return nom if self.vue else "d:" + nom

    def element(self, nom, page=None):
        """L'élément qui montre une variable."""
        return (page or self.page).locator(f'.face-item[data-key="{"e_" if self.vue else "v:"}{nom}"]')

    def fen(self, nom, page=None):
        """La boîte d'une fenêtre qui s'affiche dans une page."""
        return (page or self.page).locator(f'.decor-popup[data-key="{self.cle(nom)}"]')

    def barre(self, nom, page=None):
        return self.fen(nom, page).locator(":scope > .fd-popup > .fd-popup-bar")

    def croix(self, nom, page=None):
        return self.barre(nom, page).locator(".fd-popup-close")

    def vraie(self, nom):
        """La page d'une vraie fenêtre ; attend qu'elle soit là, et dessinée."""
        for _ in range(250):
            for p in self.page.context.pages:
                if p.is_closed() or f"w={nom}&" not in p.url:
                    continue
                try:
                    p.wait_for_selector(".decor-popup.fw-whole", state="attached")
                    return p
                except PlaywrightError:                                # celle d'avant, qui finissait de se fermer
                    pass
            self.pause()
        raise AssertionError(("pas de fenêtre", nom, [p.url for p in self.page.context.pages]))

    def vraies(self):
        """Les noms des vraies fenêtres ouvertes, hors celle du programme."""
        return sorted(m[1] for p in self.page.context.pages if not p.is_closed() for m in [re.search(r"[?&]w=(\w+)&", p.url)] if m)

    def attend_vraies(self, *noms):
        for _ in range(250):
            if self.vraies() == sorted(noms):
                return
            self.pause()
        raise AssertionError((self.vraies(), noms))

    def ordonne(self, commande, valeur=True):
        """Règle une commande du diagramme, et attend qu'il ait fait ce qu'elle demande."""
        faits = self.valeurs().get("faits", 0)
        code, reponse = self.i.regle(commande, valeur)
        assert (code, reponse["ok"]) == (200, True), reponse
        self.attend(lambda v: v.get("faits", 0) > faits)

    def ouvertes(self, *attendues):
        """Attend que le programme dise ouvertes celles-là, et elles seules."""
        def dit(valeurs):
            return sorted(k[1:-6] for k, v in valeurs.items() if k.startswith("#") and k.endswith(".shown") and v is True)
        self.attend(lambda v: dit(v) == sorted(attendues))

    def notes(self, sorte, *attendues):
        """Attend que le diagramme ait noté ces gestes-là, et eux seuls, de cette sorte : leurs sources, dans l'ordre."""
        def dit(valeurs):
            return [x.split("|")[1] for x in valeurs.get("texte", "").splitlines() if x.split("|")[0] == sorte]
        self.attend(lambda v: len(dit(v)) >= len(attendues))
        assert dit(self.i.valeurs) == list(attendues), self.i.valeurs.get("texte")


@pytest.fixture(params=["Face", "Vue"], ids=["face-avant", "vue"])
def banc(request, programmes, fenetre):
    b = Banc(*fenetre(programmes[request.param]), request.param == "Vue")
    b.vraie("Journal")
    return b


# Ce qu'on voit d'une fenêtre qui s'affiche dans une autre : sa place, la taille de son contenu, son titre, sa croix, ses bords.
VUE_DE = """(b) => {
  const hold = b.querySelector(':scope > .fd-popup > .fd-hold');
  return { place: [b.offsetLeft, b.offsetTop], taille: [hold.clientWidth, hold.clientHeight], titre: b.querySelector('.fd-popup-text').textContent,
           croix: !!b.querySelector(':scope > .fd-popup > .fd-popup-bar > .fd-popup-close'), bords: b.querySelectorAll(':scope > .fw-grip').length,
           dans: b.parentElement.closest('.decor-popup')?.dataset.key || '' };
}"""


def test_une_fenetre_dans_une_autre(banc):
    """Une fenêtre qui dépend d'une autre est absente tant qu'on ne l'ouvre pas ; le diagramme l'ouvre : elle s'affiche dans sa
    parente, à la place que disent ses réglages, sous sa barre, et prend le clavier. Fermer celle dont elle dépend les ferme toutes
    les deux, et le diagramme n'apprend que la fermeture de celle dont on a cliqué la croix ; la rouvrir ne rouvre qu'elle, là où on
    l'avait laissée."""
    assert banc.vraies() == ["Journal"]
    banc.ouvertes("Journal")
    expect(banc.fen("Reglages")).to_be_hidden()
    banc.ordonne("montre")
    expect(banc.fen("Reglages")).to_be_visible()
    assert banc.fen("Reglages").evaluate(VUE_DE) == {"place": [40, 60], "taille": [280, 160], "titre": "Réglages", "croix": True, "bords": 3, "dans": ""}
    expect(banc.element("nom").locator("input")).to_be_focused()
    banc.ordonne("detaille")
    expect(banc.fen("Detail")).to_be_visible()
    assert banc.fen("Detail").evaluate(VUE_DE) == {"place": [100, 30], "taille": [160, 90], "titre": "Détail", "croix": True, "bords": 0, "dans": banc.cle("Reglages")}
    expect(banc.element("seuil").locator("input")).to_be_focused()
    banc.ouvertes("Detail", "Journal", "Reglages")
    banc.ordonne("lit")
    banc.attend(lambda v: [v.get("o" + nom) for nom in LUES] == [True, True, True])
    banc.croix("Reglages").click()
    expect(banc.fen("Reglages")).to_be_hidden()
    banc.ouvertes("Journal")
    banc.notes("fenêtre fermée", "Reglages")
    banc.ordonne("montre")
    expect(banc.fen("Reglages")).to_be_visible()
    expect(banc.fen("Detail")).to_be_hidden()
    # Le diagramme les ferme : aucun geste n'est annoncé.
    banc.ordonne("detaille")
    expect(banc.fen("Detail")).to_be_visible()
    banc.ordonne("replie")
    expect(banc.fen("Reglages")).to_be_hidden()
    banc.ordonne("lit")
    banc.attend(lambda v: [v.get("o" + nom) for nom in LUES] == [False, False, True])
    banc.notes("fenêtre fermée", "Reglages")


def test_une_vraie_fenetre(banc):
    """Une fenêtre qui ne dépend d'aucune est une vraie fenêtre : sa page la montre, elle seule, sans barre ni bord, sous son titre, et
    se met à sa taille, à sa place ou au centre de l'écran. Ce qu'on y règle arrive au programme ; ce qu'il écrit s'y voit. Fermée par
    sa croix, le diagramme l'apprend ; il la rouvre, elle se remet où elle était. Il la ferme : elle s'en va, sans rien annoncer."""
    page, journal = banc.page, banc.vraie("Journal")
    lu = journal.evaluate("""() => ({ titre: document.title, barre: !!document.querySelector('.fd-popup-bar').getClientRects().length,
      cles: [...document.querySelectorAll('.face-item')].map((b) => b.dataset.key), taille: [innerWidth, innerHeight],
      place: demandes.filter((d) => d[0] === 'place').pop(), centre: ['place', Math.max(0, (screen.availWidth - outerWidth) / 2), Math.max(0, (screen.availHeight - outerHeight) / 2)] })""")
    prefixe = "e_" if banc.vue else "v:"
    dedans = [prefixe + "texte", prefixe + "mode", banc.cle("Journal")]
    assert sorted(lu.pop("cles")) == sorted([*dedans, "Interroge", "Double"] if banc.vue else dedans), lu
    assert lu.pop("place") == lu.pop("centre") and lu == {"titre": "Journal", "barre": False, "taille": [360, 200]}, lu
    expect(banc.fen("Journal")).to_have_count(0)                      # elle n'est pas dans celle du programme
    banc.element("mode", journal).locator("input, button").first.click()
    banc.attend(lambda v: v.get("mode") is True)
    banc.notes("clic", "Journal")
    if banc.vue:                                                      # la même variable, dans deux fenêtres
        banc.element("niveau").locator("input").fill("12")
        banc.element("niveau").locator("input").press("Enter")
        expect(journal.locator('[data-key="Double"] input')).to_have_value("12")
    expect(banc.element("texte", journal)).to_contain_text("clic|Journal")
    journal.close(run_before_unload=True)
    banc.notes("fenêtre fermée", "Journal")
    banc.ouvertes()
    banc.ordonne("journalise")
    journal = banc.vraie("Journal")
    expect(banc.element("texte", journal)).to_contain_text("fenêtre fermée|Journal")
    banc.ordonne("referme")
    banc.attend_vraies()
    banc.ordonne("ecrit", True)                                       # par sa propriété « Ouverte »
    banc.vraie("Journal")
    banc.ordonne("ecrit", False)
    banc.attend_vraies()
    banc.notes("fenêtre fermée", "Journal")
    assert not page.is_closed()


# Où est le clavier : l'élément qui le tient, ou rien.
CLAVIER = "() => document.activeElement.closest('.face-item')?.dataset.key || ''"


def tient(banc, page, nom):
    """Attend que le clavier soit à l'élément qui montre cette variable."""
    expect(banc.element(nom, page).locator("input, button").first).to_be_focused()


def test_le_clavier_reste_dans_la_fenetre_devant(banc):
    """La fenêtre qui s'ouvre prend le clavier, par son premier élément ; Tab tourne dans elle, et n'en sort pas ; se refermer le
    rend à ce qui l'avait. Cliquer une fenêtre, ou y mettre le clavier, la passe devant : les autres ont le titre plus pâle. Une
    méthode donne le clavier à un élément d'une fenêtre fermée : rien ne se passe ; ouverte, il le prend."""
    page = banc.page
    banc.element("niveau").locator("input").click()
    banc.ordonne("clavier")
    tient(banc, page, "niveau")                                        # « nom » est dans une fenêtre fermée
    banc.ordonne("montre")
    tient(banc, page, "nom")
    banc.notes("focus reçu", "Journal", "Reglages")                    # le journal l'a pris en s'ouvrant, au départ
    banc.notes("focus perdu", "Journal")
    page.keyboard.press("Tab")
    tient(banc, page, "marche")
    if banc.vue:
        page.keyboard.press("Tab")
        assert page.evaluate(CLAVIER) == "Creuse"
    page.keyboard.press("Tab")
    tient(banc, page, "nom")
    page.keyboard.press("Shift+Tab")
    assert page.evaluate(CLAVIER) == ("Creuse" if banc.vue else "v:marche")
    banc.ordonne("detaille")
    tient(banc, page, "seuil")
    # Qui est devant : celle où l'on est.
    pales = "() => [...document.querySelectorAll('.decor-popup:not([hidden])')].filter((b) => b.classList.contains('fw-back')).map((b) => b.dataset.key)"
    assert page.evaluate(pales) == [banc.cle("Reglages")]
    banc.barre("Reglages").click()                                     # le clavier reste dans celle qu'elle contient, qui reste devant
    tient(banc, page, "seuil")
    assert page.evaluate(pales) == [banc.cle("Reglages")]
    banc.fen("Reglages").click(position={"x": 20, "y": 180})
    assert page.evaluate(pales) == [banc.cle("Detail")]
    banc.croix("Detail").click()
    expect(banc.fen("Detail")).to_be_hidden()
    assert page.evaluate(CLAVIER) == ("Creuse" if banc.vue else "v:marche")   # ce qui l'avait quand elle s'est ouverte
    banc.croix("Reglages").click()
    tient(banc, page, "niveau")
    banc.notes("focus perdu", "Journal", "Reglages", "Reglages", "Reglages")
    # Celle où est la fenêtre fermée passe devant ; sans rien d'autre à qui le rendre, c'est elle qui prend le clavier.
    banc.ordonne("montre")
    tient(banc, page, "nom")
    banc.ordonne("detaille")
    tient(banc, page, "seuil")
    page.evaluate("document.activeElement.blur()")
    banc.barre("Detail").click()
    tient(banc, page, "seuil")


def test_une_modale(banc):
    """Une fenêtre modale retient tout le reste : la fenêtre du programme, celles qui y sont, les vraies fenêtres. Rien n'y prend le
    clavier ni la souris ; elle, si. Un clic à côté la ramène devant. Fermée, tout est rendu."""
    page, journal = banc.page, banc.vraie("Journal")
    banc.ordonne("montre")
    banc.ordonne("demande")
    question = banc.fen("Question")
    expect(question).to_be_visible()
    tient(banc, page, "reponse")
    lu = question.evaluate(VUE_DE)
    assert lu["taille"] == [200, 90] and lu["titre"] == "Question"     # sans titre, son nom
    assert lu["place"] == [round((ZONE["w"] - 202) / 2), round((ZONE["h"] - 120) / 2)], lu    # sans place, au milieu
    retenus = "() => [...document.querySelectorAll('input, button')].filter((n) => n.getClientRects().length && !n.closest('[inert]')).map((n) => n.closest('.face-item')?.dataset.key)"
    assert set(page.evaluate(retenus)) == {("e_" if banc.vue else "v:") + "reponse", banc.cle("Question")}
    expect(journal.locator(".fw-veil")).to_have_count(1)
    assert journal.evaluate(retenus) == []
    # Un clic à côté : il ne règle rien, et elle reste devant, avec le clavier.
    b = box_of(banc.element("nom").locator("input"))
    page.mouse.click(b["x"] + 5, b["y"] + 5)
    tient(banc, page, "reponse")
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("oui")
    page.keyboard.press("Enter")
    banc.attend(lambda v: v.get("reponse") == "oui")
    banc.croix("Question").click()
    expect(question).to_be_hidden()
    banc.notes("fenêtre fermée", "Question")
    tient(banc, page, "nom")
    expect(journal.locator(".fw-veil")).to_have_count(0)
    assert page.locator(".fw-veil").count() == 0 and page.evaluate("document.querySelectorAll('[inert]').length") == 0
    assert journal.evaluate("document.querySelectorAll('[inert]').length") == 0
    # Le diagramme l'ouvre et la referme : tout est rendu aussi.
    banc.ordonne("demande")
    expect(question).to_be_visible()
    banc.ordonne("repond")
    expect(question).to_be_hidden()
    assert page.locator(".fw-veil").count() == 0
    banc.notes("fenêtre fermée", "Question")


def tire(page, x, y, dx, dy):
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx / 2, y + dy / 2)
    page.mouse.move(x + dx, y + dy)
    page.mouse.up()


def test_deplacer_et_retailler(banc):
    """On déplace une fenêtre par sa barre, et on la retaille par ses bords : son contenu, pas moins que ce qu'il faut pour la
    reprendre. Elle reste à portée dans celle où elle s'affiche, qui la coupe à son bord. Une fenêtre qui ne se déplace pas, ou ne se
    retaille pas, reste comme elle est. Refermée et rouverte, elle est où on l'avait laissée. Le diagramme la déplace, la retaille,
    change son titre."""
    page = banc.page
    banc.ordonne("montre")
    fen = banc.fen("Reglages")
    expect(fen).to_be_visible()
    b = box_of(banc.barre("Reglages"))
    tire(page, b["x"] + 60, b["y"] + 10, 50, 40)
    assert fen.evaluate(VUE_DE)["place"] == [90, 100]
    b = box_of(fen)
    tire(page, b["x"] + b["width"] - 1, b["y"] + b["height"] - 1, 30, -20)
    assert fen.evaluate(VUE_DE)["taille"] == [310, 140]
    b = box_of(fen)
    tire(page, b["x"] + b["width"] + 1, b["y"] + 60, -400, 30)         # le bord droit ne change que la largeur
    assert fen.evaluate(VUE_DE)["taille"] == [80, 140]
    b = box_of(banc.barre("Reglages"))
    tire(page, b["x"] + 20, b["y"] + 10, 2000, 2000)                   # il en reste de quoi la reprendre
    assert fen.evaluate(VUE_DE)["place"] == [ZONE["w"] - 48, ZONE["h"] - 28]
    banc.ordonne("replie")
    expect(fen).to_be_hidden()
    banc.ordonne("montre")
    expect(fen).to_be_visible()
    lu = fen.evaluate(VUE_DE)
    assert (lu["place"], lu["taille"]) == ([ZONE["w"] - 48, ZONE["h"] - 28], [80, 140])
    banc.ordonne("place")
    page.wait_for_function("(cle) => document.querySelector(`.decor-popup[data-key=\"${cle}\"] .fd-popup-text`).textContent === 'Réglages du banc'", arg=banc.cle("Reglages"))
    lu = fen.evaluate(VUE_DE)
    assert (lu["place"], lu["taille"], lu["croix"]) == ([120, 30], [240, 130], True)
    # Dans la sienne, « Detail » se déplace, et ne se retaille pas ; elle y est coupée.
    banc.ordonne("detaille")
    b = box_of(banc.barre("Detail"))
    tire(page, b["x"] + 40, b["y"] + 10, 300, 200)
    assert banc.fen("Detail").evaluate(VUE_DE)["place"] == [240 - 48, 130 - 28]
    assert banc.fen("Detail").evaluate("(b) => { const r = b.getBoundingClientRect(); return document.elementFromPoint(r.right - 4, r.top + 5).closest('.decor-popup')?.dataset.key || ''; }") == ""
    # « Loupe » n'a pas de croix, et ne se déplace pas.
    banc.ordonne("equipe")
    banc.ordonne("grossit")
    outils = banc.vraie("Outils")
    loupe = banc.fen("Loupe", outils)
    expect(loupe).to_be_visible()
    avant = loupe.evaluate(VUE_DE)
    assert not avant["croix"] and avant["place"] == [round((320 - 152) / 2), round((220 - 110) / 2)], avant
    b = box_of(banc.barre("Loupe", outils))
    tire(outils, b["x"] + 30, b["y"] + 10, 40, 30)
    assert loupe.evaluate(VUE_DE) == avant


def boite_du_programme(banc, page):
    """La boîte de dialogue du programme, dans cette page."""
    return page.locator("dialog[open]" if banc.vue else ".prog-dialog")


def test_une_boite_de_dialogue(banc):
    """La boîte de dialogue que le programme attend se montre dans la fenêtre qui a le clavier, et là seulement ; les autres
    attendent. Répondue, tout est rendu. Si la fenêtre qui la montre se ferme, elle passe dans celle du programme."""
    page, journal = banc.page, banc.vraie("Journal")
    banc.element("mode", journal).locator("button").click()            # le journal a le clavier
    banc.i.regle("avertit", True)
    expect(boite_du_programme(banc, journal)).to_be_visible()
    expect(boite_du_programme(banc, page)).to_have_count(0)
    expect(page.locator(".fw-veil")).to_have_count(1)
    faits = banc.valeurs()["faits"]
    boite_du_programme(banc, journal).get_by_role("button", name="OK").click()
    banc.attend(lambda v: v["faits"] > faits)
    expect(boite_du_programme(banc, journal)).to_have_count(0)
    expect(page.locator(".fw-veil")).to_have_count(0)
    banc.element("niveau").locator("input").click()                    # celle du programme l'a
    banc.i.regle("avertit", False)
    expect(boite_du_programme(banc, page)).to_be_visible()
    expect(boite_du_programme(banc, journal)).to_have_count(0)
    expect(journal.locator(".fw-veil")).to_have_count(1)
    faits = banc.valeurs()["faits"]
    page.keyboard.press("Enter")
    banc.attend(lambda v: v["faits"] > faits)
    expect(journal.locator(".fw-veil")).to_have_count(0)
    banc.element("mode", journal).locator("button").click()
    banc.i.regle("avertit", True)
    expect(boite_du_programme(banc, journal)).to_be_visible()
    journal.close(run_before_unload=True)
    expect(boite_du_programme(banc, page)).to_be_visible()
    faits = banc.valeurs()["faits"]
    boite_du_programme(banc, page).get_by_role("button", name="OK").click()
    banc.attend(lambda v: v["faits"] > faits)
    banc.notes("fenêtre fermée", "Journal")


def test_recharger_une_page(banc):
    """La page d'une vraie fenêtre rechargée se retrouve, avec ce que le programme sait, sans que rien soit fermé. Celle du
    programme rechargée retrouve les fenêtres qui étaient ouvertes : les vraies se rouvrent."""
    page, journal = banc.page, banc.vraie("Journal")
    banc.element("mode", journal).locator("button").click()
    banc.attend(lambda v: v.get("mode") is True)
    journal.reload()
    journal = banc.vraie("Journal")
    expect(banc.element("texte", journal)).to_contain_text("clic|Journal")
    expect(banc.element("mode", journal).locator("button")).to_have_attribute("aria-checked", "true")
    banc.ordonne("montre")
    page.wait_for_timeout(700)                                         # de quoi croire qu'elle s'est fermée
    banc.notes("fenêtre fermée")
    banc.ouvertes("Journal", "Reglages")
    page.reload()
    page.wait_for_selector(".face-item", state="attached")
    expect(banc.fen("Reglages")).to_be_visible()
    journal = banc.vraie("Journal")
    expect(banc.element("mode", journal).locator("button")).to_have_attribute("aria-checked", "true")
    assert banc.vraies() == ["Journal"]
    banc.notes("fenêtre fermée")
    banc.ouvertes("Journal", "Reglages")


def test_fermer_la_fenetre_du_programme(banc):
    """Fermer la fenêtre du programme ferme toutes les autres, et finit le programme comme d'habitude : ce qui se ferme avec elle
    n'est pas annoncé au diagramme."""
    banc.ordonne("montre")
    banc.ordonne("equipe")
    banc.vraie("Outils")
    contexte = banc.page.context
    garde = contexte.new_page()                                        # de quoi laisser vivre le navigateur des essais
    banc.page.close(run_before_unload=True)
    assert banc.i.sortie() == 0
    for _ in range(100):
        if [p for p in contexte.pages if not p.is_closed()] == [garde]:
            break
        garde.wait_for_timeout(20)
    assert [p.url for p in contexte.pages if not p.is_closed()] == ["about:blank"]
    sorties = "\n".join(banc.i.sorties)
    assert "fenêtre fermée" not in sorties and "oJournal = false" in sorties, sorties


def test_le_diagramme_ferme_la_fenetre_du_programme(banc):
    """La méthode « Fermer la fenêtre » du programme : toutes ses fenêtres se ferment."""
    banc.ordonne("equipe")
    banc.vraie("Outils")
    banc.page.evaluate("window.close = () => { window.fermee = true; }")     # une page que Playwright a ouverte ne se ferme pas d'elle-même
    banc.i.regle("ferme", True)
    assert banc.i.sortie() == 0
    banc.attend_vraies()
    assert banc.page.evaluate("window.fermee") is True


def test_la_fin_du_diagramme(banc):
    """Le diagramme finit, et les fenêtres restent sur les résultats : plus rien ne s'y règle, aucune modale ne retient plus les
    autres, et chacune se ferme."""
    page, journal = banc.page, banc.vraie("Journal")
    banc.ordonne("montre")
    banc.ordonne("demande")
    expect(banc.fen("Question")).to_be_visible()
    banc.i.regle("stop", True)
    expect(page.locator("#filaire-etat" if banc.vue else "#ihm-status")).to_have_text("Programme terminé")
    assert page.title() == "Banc des fenêtres — terminé" and journal.title() == "Journal"
    expect(page.locator(".fw-veil")).to_have_count(0)
    expect(journal.locator(".fw-veil")).to_have_count(0)
    expect(banc.element("mode", journal)).to_have_attribute("inert", "")
    expect(journal.locator("#filaire-etat, #ihm-status:not([hidden])")).to_have_count(0)
    banc.croix("Question").click()
    expect(banc.fen("Question")).to_be_hidden()
    banc.croix("Reglages").click()
    expect(banc.fen("Reglages")).to_be_hidden()
    journal.close(run_before_unload=True)
    page.wait_for_timeout(300)
    assert not page.is_closed() and banc.vraies() == []


# Une vraie fenêtre, telle que le navigateur d'un programme en ouvre : à la taille de celle du programme, avec un titre de 56 pixels.
# Retaillée, elle dit aussitôt sa taille nouvelle, et celle de son contenu un dixième de seconde plus tard. En s'en allant, elle n'a
# plus de titre : sa place est celle de son contenu.
COMME_UNE_VRAIE = """
if (window.opener) {
  const dit = { innerWidth: 560, innerHeight: 360, outerWidth: 560, outerHeight: 416, screenX: 0, screenY: 0 };
  for (const nom of Object.keys(dit)) Object.defineProperty(window, nom, { get: () => dit[nom] });
  window.resizeTo = (w, h) => {
    demandes.push(['taille', w, h]);
    Object.assign(dit, { outerWidth: w, outerHeight: h });
    setTimeout(() => Object.assign(dit, { innerWidth: w, innerHeight: h - 56 }), 100);
  };
  window.moveTo = (x, y) => {
    demandes.push(['place', x, y]);
    Object.assign(dit, { screenX: x, screenY: y });
  };
  addEventListener('pagehide', () => location.search && Object.assign(dit, { screenY: dit.screenY + 56, outerHeight: dit.innerHeight }));
}"""


@pytest.mark.parametrize("nom", ["Face", "Vue"], ids=["face-avant", "vue"])
def test_la_taille_d_une_vraie_fenetre(programmes, fenetre, nom):
    """Une vraie fenêtre se met à sa taille, son contenu compté, quoi que le navigateur tarde à lui dire : en s'ouvrant, puis quand le
    diagramme lui écrit sa place, sa largeur, sa hauteur et son titre, l'un après l'autre. Il la ferme, et la rouvre : elle est où elle
    était. « Réglages » ne dépend ici d'aucune."""
    def sans_parente(route):
        lu = route.fetch()
        ihm = lu.json()
        next(x for x in ihm["items"] if "Reglages" in (x.get("id"), x.get("name"))).pop("parent")
        route.fulfill(response=lu, json=ihm)

    banc = Banc(*fenetre(programmes[nom], script=COMME_UNE_VRAIE, avant=lambda contexte: contexte.route(re.compile(r"/(panel|vue)\.json"), sans_parente)), nom == "Vue")
    banc.ordonne("montre")
    reglages = banc.vraie("Reglages")
    reglages.wait_for_function("innerWidth === 280 && innerHeight === 160")
    reglages.wait_for_timeout(1100)                                    # ce qu'elle a autour de son contenu se mesure à nouveau
    reglages.evaluate("demandes.length = 0")
    banc.ordonne("place")
    reglages.wait_for_function("innerWidth === 240 && innerHeight === 130")
    lu = reglages.evaluate("({ titre: document.title, taille: demandes.filter((d) => d[0] === 'taille').pop(), place: demandes.filter((d) => d[0] === 'place').pop() })")
    assert lu == {"titre": "Réglages du banc", "taille": ["taille", 240, 186], "place": ["place", 120, 30]}, lu
    reglages.evaluate("moveTo(300, 200)")                              # l'utilisateur la déplace
    banc.ordonne("replie")
    banc.attend_vraies("Journal")
    banc.ordonne("montre")
    reglages = banc.vraie("Reglages")
    reglages.wait_for_function("innerWidth === 240 && innerHeight === 130")
    assert reglages.evaluate("[screenX, screenY]") == [300, 200]


@pytest.mark.parametrize("nom", ["Face", "Vue"], ids=["face-avant", "vue"])
def test_la_fenetre_du_programme_s_agrandit_seule(programmes, fenetre, nom):
    """La fenêtre du programme s'ouvre agrandie : elle seule. Le navigateur agrandirait aussi celles qu'elle ouvre : la page prend donc
    elle-même toute la place de l'écran, moins la barre de titre que le système lui met. Sous Windows, le programme s'en charge. Et
    quand toutes ses fenêtres s'affichent dedans, le navigateur l'ouvre agrandie comme avant."""
    ecran = """
Object.defineProperty(screen, 'availHeight', { get: () => 700 });
Object.defineProperty(screen, 'availTop', { get: () => 24 });
Object.defineProperty(screen, 'availWidth', { get: () => 1200 });
if (!window.opener) {
  const dit = { outerWidth: 600, outerHeight: 400, screenY: 90 };
  for (const nom of Object.keys(dit)) Object.defineProperty(window, nom, { get: () => dit[nom] });
  window.moveTo = (x, y) => { demandes.push(['place', x, y]); dit.screenY = y + 20; };
  window.resizeTo = (w, h) => {
    demandes.push(['taille', w, h]);
    Object.assign(dit, { outerWidth: w, outerHeight: h });
    setTimeout(() => dispatchEvent(new Event('resize')), 20);
  };
}"""
    windows = "\nObject.defineProperty(navigator, 'userAgent', { get: () => 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)' });"

    def agrandie(contexte, dedans):
        def change(route):
            lu = route.fetch()
            ihm = lu.json()
            ihm["start"] = "maximized"
            for x in ihm["items"]:
                if dedans and x.get("kind") == "popup":
                    x.setdefault("parent", "!main")
            route.fulfill(response=lu, json=ihm)
        contexte.route(re.compile(r"/(panel|vue)\.json"), change)

    toute = [["place", 0, 24], ["taille", 1200, 700], ["taille", 1200, 680]]
    for script, dedans, attendu in ((ecran, False, toute), (ecran + windows, False, []), (ecran, True, [])):
        banc = Banc(*fenetre(programmes[nom], script=script, avant=lambda contexte, dedans=dedans: agrandie(contexte, dedans)), nom == "Vue")
        if dedans:
            expect(banc.fen("Journal")).to_be_visible()
        else:
            banc.vraie("Journal")
        banc.page.wait_for_timeout(100)
        assert banc.page.evaluate("demandes") == attendu, (dedans, banc.page.evaluate("demandes"))


# Où l'utilisateur vient d'agir (« agit ») : là, et là seulement, un navigateur laisse mettre une fenêtre devant. Celles que la page
# y met, par leur nom.
QUI_AGIT = """
window.agit = false;
window.tirees = [];
Object.defineProperty(navigator, 'userActivation', { get: () => ({ isActive: window.agit }) });
const ouvre = window.open.bind(window);
window.open = (adresse, nom, ...reste) => {
  if (!adresse) tirees.push(nom);
  return ouvre(adresse, nom, ...reste);
};"""


@pytest.mark.parametrize("nom", ["Face", "Vue"], ids=["face-avant", "vue"])
def test_une_fenetre_laissee_sur_l_autre_ecran(programmes, tmp_path, browser, nom):  # noqa: F811
    """Un poste à deux écrans, où le programme lance lui-même Chromium. L'utilisateur mène « Journal » sur l'autre écran et la retaille ;
    le diagramme la ferme et la rouvre : elle y revient, à cette place et à cette taille. De même quand l'utilisateur l'a fermée. Le
    navigateur la garderait sinon sur l'écran de la fenêtre du programme (allowScreens, ihm_transport.cpp)."""
    sorte, port, profil = browser.browser_type, port_libre(), str(tmp_path / "profil")
    i = Ihm(programmes[nom], bonjour=False, adresse=False, env={
        "FILAIRE_IHM_BROWSER": chromium_des_essais() or sorte.executable_path, "FILAIRE_IHM_PROFILE": profil, "FILAIRE_IHM_GRACE_MS": "400",
        "FILAIRE_IHM_FLAGS": f"--headless=new --no-sandbox --screen-info={{1600x900}}{{1280x1024}} --remote-debugging-port={port}"})
    try:
        navigateur = None
        for _ in range(150):
            try:
                navigateur = sorte.connect_over_cdp(f"http://127.0.0.1:{port}")
                break
            except PlaywrightError:
                time.sleep(0.2)
        assert navigateur and i.p.poll() is None, i.erreurs
        [contexte] = navigateur.contexts
        for _ in range(100):
            page = next((p for p in contexte.pages if re.search(r"/\?t=\w+$", p.url)), None)
            if page:
                break
            time.sleep(0.05)
        i.adresse(page.url)
        b = Banc(i, page, nom == "Vue")
        ou = "[screenX, screenY, innerWidth, innerHeight, screen.availLeft]"
        journal = b.vraie("Journal")
        journal.wait_for_function(ou + ".slice(2, 4).join() === '360,200'")
        assert journal.evaluate("screen.availLeft") == 0
        for tour, ferme in enumerate((lambda: b.ordonne("referme"), lambda: journal.close(run_before_unload=True))):
            cdp = contexte.new_cdp_session(journal)
            la = cdp.send("Browser.getWindowForTarget")
            cdp.send("Browser.setWindowBounds", {"windowId": la["windowId"], "bounds": {"left": 1900, "top": 120, "width": 500, "height": 400}})
            journal.wait_for_function(ou + "[0] === 1900")
            avant = journal.evaluate(ou)
            assert avant[1] == 120 and avant[4] == 1600 and avant[2] == 500, avant
            ferme()
            b.attend_vraies()
            b.attend(lambda v: v.get("#Journal.shown") is False)
            b.ordonne("journalise", tour == 0)
            journal = b.vraie("Journal")
            journal.wait_for_function(f"{ou}.join() === '{','.join(map(str, avant))}'")
    finally:
        i.tue()
        subprocess.run(["pkill", "-9", "-f", profil], check=False)


@pytest.mark.parametrize("nom", ["Face", "Vue"], ids=["face-avant", "vue"])
def test_mettre_devant_une_vraie_fenetre(programmes, fenetre, nom):
    """« Mettre au premier plan » une vraie fenêtre. Un navigateur ne l'accorde qu'à la page où l'utilisateur vient d'agir : c'est elle
    qui le demande, où qu'elle soit, et la fenêtre reste à celle du programme. Sans cela, c'est au programme de le faire : la page lui
    dit le titre de la fenêtre. Ce qui s'ouvre dans la principale depuis une autre, ou la retient, la met devant de même."""
    banc = Banc(*fenetre(programmes[nom], script=QUI_AGIT), nom == "Vue")
    page, journal, demandes = banc.page, banc.vraie("Journal"), []
    page.on("request", lambda r: demandes.append(json.loads(r.post_data)) if "/front?" in r.url else None)
    banc.ordonne("equipe")
    outils = banc.vraie("Outils")
    tirees = lambda: [p.evaluate("tirees.splice(0)") for p in (page, outils, journal)]   # noqa: E731
    assert tirees() == [[], [], []] and demandes == []                 # une fenêtre qui s'ouvre est déjà devant
    banc.ordonne("devant")
    page.wait_for_timeout(100)
    assert demandes == [{"title": "Journal"}] and tirees() == [[], [], []]
    for agit, attendues in ((page, [["filaire-Journal"], [], []]), (outils, [["filaire-Journal"], ["filaire-Journal"], []])):
        agit.evaluate("window.agit = true")
        banc.ordonne("devant")
        page.wait_for_timeout(100)
        assert tirees() == attendues and journal.evaluate("window.opener.name") == "filaire"
        agit.evaluate("window.agit = false")
    # Une modale de la principale, ouverte d'ailleurs ; puis cliquer une fenêtre qu'elle retient.
    if banc.vue:
        journal.evaluate("window.agit = true")
        journal.locator('[data-key="Interroge"] button').click()
        expect(banc.fen("Question")).to_be_visible()
        assert tirees() == [[], [], ["filaire"]]
        journal.evaluate("window.agit = false")
    else:
        banc.ordonne("demande")
        expect(banc.fen("Question")).to_be_visible()
        assert tirees() == [[], [], []]
    outils.evaluate("window.agit = true")
    outils.mouse.click(300, 200)
    assert tirees() == [[], ["filaire"], []]
    assert demandes == [{"title": "Journal"}]


@pytest.mark.parametrize("nom", ["Face", "Vue"], ids=["face-avant", "vue"])
def test_un_navigateur_qui_n_ouvre_pas_de_fenetre(programmes, fenetre, nom):
    """Un navigateur qui refuse d'ouvrir une vraie fenêtre : elle s'affiche dans celle du programme, avec sa barre et sa croix, et ce
    qu'elle montre vit."""
    banc = Banc(*fenetre(programmes[nom], script="\nwindow.open = () => null;"), nom == "Vue")
    page, journal = banc.page, banc.fen("Journal")
    expect(journal).to_be_visible()
    lu = journal.evaluate(VUE_DE)
    assert lu["place"] == [round((ZONE["w"] - 362) / 2), round((ZONE["h"] - 230) / 2)] and lu["taille"] == [360, 200], lu
    banc.element("mode").locator("button").click()
    banc.attend(lambda v: v.get("mode") is True)
    expect(banc.element("texte")).to_contain_text("clic|Journal")
    banc.ordonne("equipe")
    banc.ordonne("grossit")
    expect(banc.fen("Loupe")).to_be_visible()
    assert banc.fen("Loupe").evaluate(VUE_DE)["dans"] == banc.cle("Outils") and banc.vraies() == []
    banc.croix("Outils").click()
    expect(banc.fen("Outils")).to_be_hidden()
    banc.ouvertes("Journal")
    banc.notes("fenêtre fermée", "Outils")
    banc.ordonne("pas", 3.5)
    banc.ordonne("equipe")
    banc.attend(lambda v: v.get("onde") == 3.5)
    expect(page.locator(".fw-layer > .decor-popup:not([hidden])")).to_have_count(2)


def test_un_graphe_dans_une_vraie_fenetre(banc):
    """Un graphe déroulant, dans une fenêtre qu'on ouvre plus tard : le programme en a gardé chaque écriture depuis le début."""
    for k in range(1, 6):
        banc.ordonne("pas", k * 1.5)
    banc.ordonne("equipe")
    graphe = banc.element("onde", banc.vraie("Outils")).locator(".fg")
    expect(graphe).to_have_attribute("data-points", "6")               # sa valeur au départ, et les cinq
    banc.ordonne("pas", 20)
    expect(graphe).to_have_attribute("data-points", "7")


# --- une vue web : ses boutons, ses menus, ses écrans, son script --------------------------------------------------------------

@pytest.fixture
def web(programmes, fenetre):
    b = Banc(*fenetre(programmes["Vue"]), True)
    b.vraie("Journal")
    return b


def test_un_bouton_un_article_ouvrent_et_ferment(web):
    """Dans une vue, un bouton d'écran et un article de menu ouvrent une fenêtre, ou ferment celle où ils sont ; dans la fenêtre du
    programme, elle-même. Une fenêtre déjà ouverte passe devant. Fermée par eux, le diagramme l'apprend, comme par sa croix. Le bouton
    porte le titre de la fenêtre où il mène ; un article vers une fenêtre que la vue n'a pas est grisé."""
    page = web.page
    bouton = lambda nom, p=page: p.locator(f'.face-item[data-key="{nom}"] button')   # noqa: E731
    bouton("Ouvre").click()
    expect(web.fen("Reglages")).to_be_visible()
    assert bouton("Creuse").inner_text() == "Détail" and bouton("Finit").text_content() == "Fermer"
    bouton("Creuse").click()
    tient(web, page, "seuil")
    bouton("Finit").click()
    expect(web.fen("Detail")).to_be_hidden()
    assert page.evaluate(CLAVIER) == "Creuse"
    web.notes("fenêtre fermée", "Detail")
    web.ouvertes("Journal", "Reglages")
    # Par un article de menu : une vraie fenêtre ; l'autre, que la vue n'a pas, ne se choisit pas.
    page.locator(".fd-menu-title").click()
    articles = page.locator(".fd-menu-item, [data-article]")
    dits = {x.inner_text().strip(): x.is_disabled() for x in articles.all() if x.is_visible()}
    assert dits == {"Outils": False, "Perdue": True, "Quitter": False}, dits
    articles.filter(has_text="Outils").first.click()
    outils = web.vraie("Outils")
    # D'une vraie fenêtre, un bouton en ouvre une autre, ou la remet devant ; un autre ouvre une modale dans celle du programme.
    journal = web.vraie("Journal")
    journal.close(run_before_unload=True)
    web.ouvertes("Outils", "Reglages")
    bouton("Journalise", outils).click()
    journal = web.vraie("Journal")
    assert web.vraies() == ["Journal", "Outils"]
    bouton("Interroge", journal).click()
    expect(web.fen("Question")).to_be_visible()
    web.ouvertes("Journal", "Outils", "Question", "Reglages")
    web.croix("Question").click()
    # « Quitter » ferme la fenêtre du programme.
    page.evaluate("window.close = () => { window.fermee = true; }")
    page.locator(".fd-menu-title").click()
    articles.filter(has_text="Quitter").first.click()
    web.attend_vraies()
    assert page.evaluate("window.fermee") is True


def test_le_script_de_la_vue(web):
    """filaire.fenetres dit les fenêtres de la vue, et lesquelles on voit ; filaire.ouvrir et filaire.fermer en changent, et le
    programme le sait ; « filaire-fenetre » dit chaque changement. La page d'une vraie fenêtre a le même script : filaire.fenetre.nom
    dit laquelle c'est."""
    page, journal = web.page, web.vraie("Journal")
    toutes = [{"nom": n, "titre": t, "ouverte": n == "Journal"} for n, t in (("Reglages", "Réglages"), ("Detail", "Détail"), ("Question", "Question"), ("Journal", "Journal"),
                                                                             ("Outils", "Outils"), ("Loupe", "Loupe"))]
    page.wait_for_function("filaire.fenetres.some((f) => f.ouverte)")
    assert page.evaluate("filaire.fenetres") == toutes
    journal.wait_for_function("filaire.fenetres.some((f) => f.ouverte)")
    assert journal.evaluate("filaire.fenetres") == toutes
    assert page.evaluate("filaire.fenetre") == {"nom": "", "titre": "Banc des fenêtres", "largeur": ZONE["w"], "hauteur": ZONE["h"]}
    assert journal.evaluate("filaire.fenetre") == {"nom": "Journal", "titre": "Journal", "largeur": 360, "hauteur": 200}
    page.evaluate("window.dits = []; document.addEventListener('filaire-fenetre', (e) => dits.push(e.detail))")
    page.evaluate("filaire.ouvrir('Reglages')")
    web.ouvertes("Journal", "Reglages")
    journal.evaluate("filaire.ouvrir('Detail')")
    web.ouvertes("Detail", "Journal", "Reglages")
    expect(web.fen("Detail")).to_be_visible()
    journal.evaluate("filaire.fermer('Reglages')")
    web.ouvertes("Journal")
    web.notes("fenêtre fermée", "Reglages")
    journal.evaluate("filaire.fermer()")                               # la sienne
    web.attend_vraies()
    web.ouvertes()
    assert page.evaluate("dits") == [{"fenetre": "Reglages", "ouverte": True}, {"fenetre": "Detail", "ouverte": True}, {"fenetre": "Reglages", "ouverte": False},
                                     {"fenetre": "Detail", "ouverte": False}, {"fenetre": "Journal", "ouverte": False}]
    dit = page.evaluate("(() => { try { filaire.ouvrir('Rien'); } catch (e) { return e.message; } })()")
    assert dit == "filaire : la vue n'a pas de fenêtre « Rien » (Reglages, Detail, Question, Journal, Outils, Loupe)"


def test_la_feuille_et_le_script_dans_chaque_fenetre(programmes, fenetre):
    """« Style » et « Script » valent pour chaque vraie fenêtre, dont la page les charge aussi, une fois son contenu dessiné : la
    feuille y règle ses éléments, le script y sait où il est (filaire.fenetre.nom) et y suit les variables."""
    web = Banc(*fenetre(programmes["VueStyle"]), True)
    page, journal = web.page, web.vraie("Journal")
    journal.wait_for_function("document.documentElement.dataset.niveau !== undefined")
    assert [p.evaluate("document.documentElement.dataset.ici") for p in (page, journal)] == ["programme", "Journal"]
    lu = journal.evaluate("(() => { const b = document.querySelector('#Journal'); return [getComputedStyle(b).getPropertyValue('--encre-du-journal'), getComputedStyle(b.querySelector('input')).letterSpacing]; })()")
    assert lu == ["7px", "3px"], lu
    web.ordonne("montre")
    assert page.evaluate("getComputedStyle(document.querySelector('#Reglages input')).letterSpacing") == "3px"
    web.element("niveau").locator("input").fill("12")
    web.element("niveau").locator("input").press("Enter")
    journal.wait_for_function("document.documentElement.dataset.niveau === '12'")
    assert page.evaluate("document.documentElement.dataset.niveau") is None


@pytest.mark.parametrize("nom", ["FacePleine", "VuePleine"], ids=["face-avant", "vue"])
def test_un_programme_en_plein_ecran(programmes, fenetre, nom):
    """Un programme en plein écran : ses fenêtres s'affichent toutes dans la sienne, où l'utilisateur les voit."""
    banc = Banc(*fenetre(programmes[nom]), nom == "VuePleine")
    expect(banc.fen("Journal")).to_be_visible()
    banc.ordonne("equipe")
    expect(banc.fen("Outils")).to_be_visible()
    assert banc.vraies() == [] and banc.fen("Outils").evaluate(VUE_DE)["place"] == [ZONE["w"] - 322, 80]    # celle qu'on lui donne sur l'écran sort de là
    banc.croix("Outils").click()
    banc.croix("Journal").click()
    banc.notes("fenêtre fermée", "Outils", "Journal")


@pytest.mark.parametrize("nom", ["FaceEchelle", "VueEchelle"], ids=["face-avant", "vue"])
def test_une_fenetre_a_l_echelle(programmes, fenetre, nom):
    """Une fenêtre dont le contenu suit la taille : celles qui s'affichent dans elle sont à son échelle, et se déplacent à celle-ci."""
    banc = Banc(*fenetre(programmes[nom], ZONE["w"] * 2, ZONE["h"] * 2), nom == "VueEchelle")
    banc.ordonne("montre")
    fen = banc.fen("Reglages")
    expect(fen).to_be_visible()
    b = box_of(fen)
    assert (b["x"], b["y"], b["width"], b["height"]) == (80, 120, 282 * 2, 190 * 2), b
    b = box_of(banc.barre("Reglages"))
    tire(banc.page, b["x"] + 100, b["y"] + 20, 60, 40)
    assert fen.evaluate(VUE_DE)["place"] == [70, 80]


def test_des_ecrans_et_des_fenetres(programmes, fenetre):
    """Les écrans sont ceux de la fenêtre du programme : une autre se voit quel que soit l'écran, et le reste quand il change. Un bouton
    d'écran posé dans une vraie fenêtre change celui de la fenêtre du programme, et suit l'écran montré : au dernier, « Suivant » ne
    mène plus nulle part."""
    web = Banc(*fenetre(programmes["VueEcrans"]), True)
    page, journal = web.page, web.vraie("Journal")
    web.ordonne("montre")
    expect(web.fen("Reglages")).to_be_visible()
    expect(page.locator("#Premier")).to_be_visible()
    expect(page.locator("#Second")).to_be_hidden()
    suite = journal.locator("#Suite button")
    assert suite.inner_text() == "Suivant"
    suite.click()
    expect(page.locator("#Second")).to_be_visible()
    expect(page.locator("#Premier")).to_be_hidden()
    expect(web.fen("Reglages")).to_be_visible()
    expect(suite).to_be_disabled()
    assert page.evaluate("filaire.ecran") == "deux" and journal.evaluate("filaire.ecran") == "deux"
    page.locator("#Retour button").click()
    expect(suite).to_be_enabled()
    journal.evaluate("filaire.afficher('deux')")
    expect(page.locator("#Second")).to_be_visible()


def test_une_page_ecrite_a_la_main(programmes, fenetre):
    """Une page écrite à la main garde ses fenêtres : une boîte dit la sienne (data-filaire), et ce qu'elle contient est écrit dans
    elle. La page les montre dans la fenêtre du programme, qui n'en sait rien : une balise, un script les ouvrent et les ferment."""
    i, page = fenetre(programmes["VuePage"])
    journal, reglages = page.locator("#Journal"), page.locator("#Reglages")
    expect(journal).to_be_visible()
    expect(reglages).to_be_hidden()
    assert journal.locator(".fd-popup-text").inner_text() == "Journal" and page.locator("#Journal .fd-hold > #texte").count() == 1
    expect(page.locator("#rien")).to_be_disabled()
    page.evaluate("window.dits = []; document.addEventListener('filaire-fenetre', (e) => dits.push(e.detail.fenetre + (e.detail.ouverte ? ' ouverte' : ' fermée')))")
    page.get_by_text("Réglages…").click()
    expect(reglages).to_be_visible()
    lu = reglages.evaluate(VUE_DE)
    assert (lu["place"], lu["taille"], lu["titre"]) == ([40, 60], [280, 160], "Réglages")
    expect(page.locator("#nom input")).to_be_focused()
    assert page.locator(".fw-veil").count() > 0
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("à la main")
    page.keyboard.press("Enter")
    page.wait_for_function("filaire.lire('nom') === 'à la main'")
    page.locator("#finit").click()
    expect(reglages).to_be_hidden()
    page.evaluate("filaire.fermer('Journal')")
    expect(journal).to_be_hidden()
    page.evaluate("filaire.ouvrir('Reglages')")
    expect(reglages).to_be_visible()
    assert page.evaluate("dits") == ["Reglages ouverte", "Reglages fermée", "Journal fermée", "Reglages ouverte"]
    i.etat(since=0, page="")
    assert i.valeurs["nom"] == "à la main" and not [k for k in i.valeurs if k.startswith("#")]


# --- l'exemple -------------------------------------------------------------------------------------------------------------------

def test_l_exemple(programmes, fenetre):
    """DemoVueFenetres, tel qu'il est livré : une étuve simulée. Un bouton ouvre « Réglages » dans la fenêtre du programme, un autre
    « Seuil d'alarme » dans « Réglages ». La consigne au plus haut, la température passe le seuil : le diagramme ouvre « Alarme »,
    qui n'a pas de croix, et « Journal », une vraie fenêtre, où la ligne est déjà. La consigne au plus bas, « Alarme » se ferme
    seule. « Réglages », fermée par son bouton, emmène « Seuil d'alarme », et le journal reçoit la consigne. « Quitter » est
    modale : « Non » la ferme, « Oui » finit le programme, et ferme « Journal » avec lui."""
    b = Banc(*fenetre(programmes["DemoVueFenetres"], 620, 330), True)
    page = b.page
    bouton = lambda nom, dans=page: dans.locator(f"#{nom} button")  # noqa: E731
    bouton("ouvre").click()
    expect(b.fen("reglages")).to_be_visible()
    expect(page.locator("#consigne input")).to_be_focused()
    bouton("alarmer").click()
    expect(b.fen("seuils")).to_be_visible()
    assert b.fen("seuils").evaluate(VUE_DE) == {"place": [100, 50], "taille": [180, 60], "titre": "Seuil d'alarme", "croix": True, "bords": 0, "dans": "reglages"}
    # Rien ne se recouvre de ce qu'on doit atteindre : la fenêtre du seuil laisse les deux boutons de la sienne.
    page.locator("#consigne input").focus()
    page.keyboard.press("End")
    b.ouvertes("alarme", "journal", "reglages", "seuils")
    expect(b.fen("alarme")).to_be_visible()
    assert b.fen("alarme").evaluate(VUE_DE) == {"place": [374, 210], "taille": [230, 70], "titre": "Alarme", "croix": False, "bords": 0, "dans": ""}
    journal = b.vraie("journal")
    expect(journal.locator("#lignes")).to_contain_text("Trop chaud")
    page.locator("#consigne input").focus()
    page.keyboard.press("Home")
    b.ouvertes("journal", "reglages", "seuils")
    expect(b.fen("alarme")).to_be_hidden()
    bouton("referme").click()
    b.ouvertes("journal")
    expect(b.fen("seuils")).to_be_hidden()
    expect(journal.locator("#lignes")).to_contain_text("Consigne")
    # Le menu mène aux mêmes fenêtres.
    page.locator('#menus button[data-menu="etuve"]').click()
    page.locator('#menus [data-article="quitter"]').click()
    expect(b.fen("sortie")).to_be_visible()
    b.ouvertes("journal", "sortie")
    bouton("non").click()
    b.ouvertes("journal")
    bouton("finit").click()
    bouton("oui").click()
    b.attend_vraies()
    assert b.i.sortie() == 0
