"""« Reprendre la page à la main », à l'écran. Dans l'onglet « IHM » d'une vue dessinée, la commande écrit une fois pour
toutes le HTML de la vue dans son dossier : chaque élément du dessin y est, à sa place — un décor écrit tel quel, un
élément lié en boîte qui dit ce qu'elle montre (data-filaire) —, et la vue devient une vue écrite à la main, qui garde les
éléments de l'outil. Ce que la commande annonce avant d'écrire, ce qu'elle écrit, ce qu'elle change au modèle, ce que
l'onglet montre ensuite ; la page reprise jouée par l'aperçu, pareille à la page dessinée ; le retour au dessin, et la
page qu'on reprend une seconde fois. Dans la fenêtre du programme compilé : la page reprise, retouchée à la main, vit
comme la vue dessinée. Et une page écrite à la main de bout en bout, qui pose des éléments de l'outil où elle veut.

Ce que le cœur fait d'une telle page est dans tests/test_vue_reprise.py ; son texte, dans tests/editeur.test.mjs ;
l'aperçu, dans tests/test_ui_vue_apercu.py.

    python3 -m pytest tests/test_ui_vue_reprise.py
"""
import html
import json
import os
import re

from playwright.sync_api import expect

from test_core import cli
from test_ui import browser  # noqa: F401
from test_ui_ihm import voit
from test_ui_vue_apercu import apercu, journal, ligne, PRESENTEE
from test_ui_vue_dessinee import PERSO_CSS, PERSO_JS, PUPITRE, canevas, dessine_dans, element, enregistre, fiche, fiche_lue, par_le_menu, places, regle, sans_defilement, sur_le_disque, \
    pourquoi, verifie_le_projet, zone
from test_ui_vue_style import ecrit, fichier, montre, sous_onglets
from test_ui_vue_style import zone as texte_montre
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_web import POINT_PNG

FICHIERS = {"point.png": POINT_PNG, "perso.css": PERSO_CSS, "perso.js": PERSO_JS}
# Ce que la commande annonce, pour le pupitre de tests/test_ui_vue_dessinee.py : quatorze éléments, dont un bloc de HTML qui
# a un script et un élément posé hors de la fenêtre.
ANNONCE = [
    "Filaire écrit ihm/principale/index.html d'après ce dessin : 14 éléments, chacun à sa place. La page est ensuite à vous, dans le sous-onglet « Page » : Filaire ne la récrit plus, "
    "et ce que vous changerez au dessin ne s'y verra pas.",
    "Le dessin est gardé : « Dessinée ici », dans la fiche de la vue, y revient.",
    "Le script d'un bloc de HTML n'est pas repris : il ne s'exécutait pas dans la fenêtre.",
    "1 élément est hors de la fenêtre : il reste dans la page, caché (« hidden »).",
]
ECRITE = "La page est écrite : ihm/principale/index.html. Elle est à vous ; « Aperçu » la joue sans compiler."
# Ce que dit chaque boîte de la page reprise : l'élément du modèle, sans sa place, sa variable par son nom.
DITS = {
    "gain": {"kind": "field", "var": "gain"}, "curseur": {"kind": "slider", "var": "gain", "min": 0, "max": 10, "label": "gain, au curseur"},
    "pas": {"kind": "slider", "var": "pas", "min": 0, "max": 10}, "seuil": {"kind": "field", "var": "seuil"}, "arret": {"kind": "button", "var": "arrêter", "text": "Arrêter"},
    "tours": {"kind": "field", "var": "tours"}, "produit": {"kind": "field", "var": "produit"}, "jauge": {"kind": "bar", "var": "produit", "max": 1000, "label": "produit, en barre"},
    "memo": {"kind": "field", "var": "mémo"}, "loin": {"kind": "field", "var": "total"},
}
# Le modèle d'une vue reprise : sa page, et les deux variables locales que ses éléments montraient — une page écrite à la
# main ne les lie que si la vue les nomme.
REPRISE = {**PUPITRE, "page": "index.html", "vars": [{"var": "seuil", "role": "control"}, {"var": "memo"}]}


def boites(texte):
    """Les boîtes de la page reprise, dans l'ordre : {nom: (sa place et sa taille, cachée ?, ce qu'elle dit — rien pour un décor)}."""
    lues = {}
    for nom, style, cachee, dit in re.findall(r'^  <div id="([^"]+)" class="face-item vue-item[^"]*" style="([^"]*)"( hidden)?(?: data-filaire=\'([^\']*)\')?>', texte, re.M):
        lues[nom] = (style, bool(cachee), json.loads(html.unescape(dit)) if dit else None)
    return lues


def dialogue(page):
    """La question posée avant d'écrire : son titre, ses paragraphes, ses boutons et leur sorte."""
    boite = page.locator(".dialog")
    expect(boite).to_be_visible()
    lignes = [ligne_ for ligne_ in boite.inner_text().split("\n") if ligne_]
    boutons = boite.locator(".btn").evaluate_all("(l) => l.map((e) => [e.textContent, e.className])")
    return lignes[0], lignes[1:-len(boutons)], boutons


def rectangles(vue):
    """Chaque boîte de la page, telle qu'elle est à l'écran : {nom: [gauche, haut, largeur, hauteur]} ; celles qu'on ne voit pas
    n'y sont pas."""
    return vue.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#filaire-feuille > .vue-item')].filter((b) => b.offsetParent !== null)
        .map((b) => [b.id, [b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight]]))""")


def reprend(page):
    """Reprend la page à la main par le bouton de la fiche, sans rien lire de la question : attend que la page soit écrite."""
    fiche(page, "vw-take").click()
    page.locator(".dialog .btn.primary, .dialog .btn.danger").click()
    expect(page.locator(".toast", has_text=ECRITE)).to_be_visible()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")


# --- dans l'éditeur -------------------------------------------------------------------------------------------------------------

def test_reprendre_la_page_a_la_main(atelier):  # noqa: F811
    """« Reprendre la page à la main… », dans la fiche d'une vue dessinée, dit d'abord ce qu'il va faire : écrire index.html
    d'après le dessin, garder le dessin, laisser de côté le script d'un bloc de HTML, cacher ce qui est hors de la
    fenêtre. Annuler n'écrit rien. « Écrire la page » écrit le fichier aussitôt — chaque élément y est, dans l'ordre du
    dessin, un décor tel quel, un élément lié en boîte qui dit sa forme, sa variable par son nom et ses réglages — et
    montre le sous-onglet « Page » ; le modèle nomme la page et lie les variables locales du dessin, et attend d'être
    enregistré. La vue est alors écrite à la main, et l'onglet dit qu'elle garde les éléments de Filaire : la note du
    canevas, la fiche, qui garde « Contenu » et « Écrans ». L'aperçu joue la page reprise : les mêmes
    boîtes, aux mêmes places et aux mêmes tailles que la page dessinée, le titre de la fenêtre, la feuille de style et
    le script de l'utilisateur, et les commandes vivent. Une fois enregistré, le projet est vérifié sans reproche."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, PUPITRE, FICHIERS)
    # La page dessinée, dans l'aperçu : ce à quoi la page reprise doit ressembler.
    vue = apercu(page)
    page.locator('[data-key="vp-vary-all"]').uncheck()
    dessinee = rectangles(vue)
    assert list(dessinee) == [e["id"] for e in PUPITRE["items"] if e["id"] != "loin"]
    montre(page, "Dessin")
    # Ce que la commande annonce ; annuler.
    bouton = fiche(page, "vw-take")
    assert bouton.inner_text() == "Reprendre la page à la main…"
    assert bouton.get_attribute("title") == "Écrit index.html d'après ce dessin, une fois pour toutes : la page est ensuite à vous, à écrire dans le sous-onglet « Page ». Le dessin est gardé."
    bouton.click()
    assert dialogue(page) == ("Reprendre la page à la main ?", ANNONCE, [["Annuler", "btn"], ["Écrire la page", "btn primary"]])
    page.locator(".dialog .btn", has_text="Annuler").click()
    expect(page.locator(".dialog")).to_have_count(0)
    assert fichier(d, "index.html") is None and not canevas(page)["modifie"] and sous_onglets(page)["noms"] == ["Dessin", "Style", "Script", "Aperçu"]
    # « Écrire la page ».
    bouton.click()
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".toast")).to_have_text(ECRITE)
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    ecrite = fichier(d, "index.html")
    expect(texte_montre(page)).to_have_value(ecrite)
    assert sous_onglets(page) == {"noms": ["Vue", "Page", "perso.css", "perso.js", "Aperçu"], "montre": "Page", "modifies": ["Vue"]}
    assert sur_le_disque(d) == PUPITRE and page.locator(".tab.active .dot-dirty").count() == 1      # le modèle attend d'être enregistré ; la page, elle, est écrite
    # La page : la zone et la feuille de la page du programme, une boîte par élément, le module qui les habille.
    lues = boites(ecrite)
    assert list(lues) == [e["id"] for e in PUPITRE["items"]]
    assert {nom: dit for nom, (_, _, dit) in lues.items() if dit is not None} == DITS
    assert [nom for nom, (_, cachee, _) in lues.items() if cachee] == ["loin"]
    assert (lues["gain"][0], lues["titre"][0], lues["bloc"][0]) == ("left: 20px; top: 60px; width: 120px", "left: 20px; top: 8px; --fl-size: 20px", "left: 260px; top: 250px; width: 220px; height: 60px")
    for attendu in ('<title></title>', '<link rel="stylesheet" href="filaire/style.css">\n<link rel="stylesheet" href="filaire/vue.css">', '<div id="filaire-zone">\n<div class="face-sheet" id="filaire-feuille">',
                    '<script src="filaire.js" data-dessin></script>\n<script type="module" src="filaire/js/vue.js"></script>', '<div class="fd fd-html"><p id="mot">Bonjour <b>vous</b></p></div>',
                    '<img class="fd fd-image" src="point.png" alt="Un point" draggable="false">', '<span class="fd-title">Réglages</span>', "« Reprendre la page à la main »"):
        assert ecrite.count(attendu) == 1, attendu
    assert "window.execute" not in ecrite and ecrite.count("<script") == 2                           # le script du bloc de HTML n'est pas repris
    # L'onglet : une vue écrite à la main, qui garde les éléments de Filaire.
    montre(page, "Vue")
    expect(page.locator(".vd-hand strong")).to_have_text("Page écrite à la main")
    expect(page.locator('.vd-hand [data-key="vd-kit"]')).to_have_text("Garde les éléments de Filaire")
    assert page.locator('.vd-hand [data-key="vd-kit"]').get_attribute("title") == (
        "Chaque boîte qui porte data-filaire — sa forme, sa variable, ses réglages — est dessinée par filaire/js/vue.js, que le programme fournit, "
        "et vit comme dans une vue dessinée.")
    assert page.locator("#inspector [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)") == [
        "vw-mode", "vw-kind", "vw-title", "vw-w", "vw-h", "vw-start", "vw-fit", "vw-theme", "vw-end", "vw-stop", "vw-screens", "vw-one-screen", "vw-screen-add", "vw-files", "vw-icon", "vw-kit",
        "vw-folder"]                                                                           # « Fenêtre », l'icône : la fenêtre de bureau
    assert pourquoi(page, "vw-one-screen") == ("Avec plusieurs, la fenêtre en montre un à la fois : dans la page, une balise dit son écran (data-screen) et ce qui y mène dit où (data-goto) ; "
                                               "une variable du diagramme peut aussi dire l'écran montré.")
    assert fiche_lue(page, "vw-one-screen", "vw-mode", "vw-fit", "vw-files", "vw-kit") == [
        "Un seul écran", "hand", "", "ihm/principale : vue.ihm.json, index.html, perso.css, perso.js, point.png.", "La page garde les éléments de Filaire"]
    assert pourquoi(page, "vw-kit") == ("Elle charge filaire/js/vue.js, qui dessine chaque boîte portant data-filaire. perso.css et perso.js, rangés dans ce dossier, "
                                        "sont chargés une fois ces éléments dessinés.")
    assert fiche(page, "vw-fit").locator("xpath=ancestor::*[contains(@class, 'insp-field')]").locator(".has-tip").get_attribute("title").startswith("Pour la zone que la page a gardée (#filaire-zone). ")
    # L'aperçu joue la page reprise : la même que la page dessinée.
    vue = apercu(page)
    assert rectangles(vue) == dessinee and vue.title() == "Pupitre d'essai"
    assert vue.evaluate("""[document.querySelectorAll('.vue-item').length, document.getElementById('loin').hidden, window.perso, window.execute === undefined,
                            getComputedStyle(document.querySelector('#tours .fe-box')).color, [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => l.getAttribute('href'))]""") == [
        14, True, {"elements": 14, "titre": True, "filaire": "function"}, True, "rgb(0, 0, 255)", ["filaire/style.css", "filaire/vue.css", "perso.css"]]
    assert journal(page) == [["info", PRESENTEE]]                                                  # la page n'a rien à redire
    assert [l_.get_attribute("data-name") for l_ in page.locator(".vp-row[data-name]").all()] == ["produit", "tours", "mémo", "gain", "arrêter", "pas", "total", "seuil"]
    champ = vue.locator("#gain input.fe-box")
    champ.fill("7")
    champ.press("Enter")
    expect(vue.locator("#curseur .fe-readout")).to_have_text("7")                                  # l'autre élément de la même variable suit
    expect(ligne(page, "gain").locator("output")).to_have_text("7")
    seuil = vue.locator("#seuil input.fe-box")
    seuil.fill("500")
    seuil.press("Enter")
    expect(ligne(page, "seuil").locator("output")).to_have_text("500")                             # une variable locale, liée par « vars »
    # Enregistrer : le modèle nomme la page, et lie les variables locales du dessin.
    montre(page, "Vue")                                                                            # le clavier était à la page de l'aperçu
    enregistre(page)
    assert sur_le_disque(d) == REPRISE and fichier(d, "index.html") == ecrite and verifie_le_projet(srv) == []
    assert srv.get("/api/view?project=Compteur")[1]["kit"] is True


def test_revenir_au_dessin_et_reprendre_encore(atelier):  # noqa: F811
    """Le dessin est gardé : « Dessinée ici », dans la fiche, le retrouve, et la page reste dans son dossier. La reprendre
    une seconde fois remplace le fichier : la commande le dit, d'un bouton qui met en garde, et dit aussi qu'elle
    remplace ce qu'on y avait écrit sans l'enregistrer. Le dessin changé entre-temps est celui que la nouvelle page
    montre ; les variables locales ne sont pas liées deux fois. Le menu « Édition » a la commande, pour une vue dessinée
    seulement."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, PUPITRE, FICHIERS)
    lire = lambda: page.locator('.menu.bar [data-key="m-view-take"]').evaluate("(e) => [e.textContent.trim(), e.disabled]")  # noqa: E731
    page.locator('.menu-top[data-menu="edition"]').click()
    assert lire() == ["Reprendre la page à la main…", False]
    page.keyboard.press("Escape")
    reprend(page)
    premiere = fichier(d, "index.html")
    page.locator('.menu-top[data-menu="edition"]').click()
    expect(page.locator(".menu.bar")).to_be_visible()
    assert page.locator('.menu.bar [data-key="m-view-take"]').count() == 0                            # la vue est écrite à la main : les commandes du dessin n'y sont plus
    page.keyboard.press("Escape")
    # On écrit dans la page, sans enregistrer ; puis retour au dessin.
    ecrit(page, premiere.replace("</body>", "<p>à moi</p>\n</body>"))
    montre(page, "Vue")
    regle(page, "vw-mode", "")
    expect(page.locator(".vd-stage")).to_be_visible()
    assert list(canevas(page)["places"]) == [e["id"] for e in PUPITRE["items"]] and fichier(d, "index.html") == premiere
    assert sous_onglets(page)["noms"] == ["Dessin", "Style", "Script", "Aperçu"]
    # Le dessin change : un élément déplacé.
    page.locator('.vd-sheet .vue-item[data-key="tours"]').click(position={"x": 4, "y": 4})
    expect(fiche(page, "vi-id")).to_have_value("tours")
    regle(page, "vi-y", 90)
    page.keyboard.press("Escape")
    expect(fiche(page, "vw-take")).to_be_visible()
    # Reprendre encore, par le menu : la page est remplacée.
    par_le_menu(page, "m-view-take")
    titre, lignes, boutons = dialogue(page)
    assert titre == "Reprendre la page à la main ?" and lignes == ANNONCE[:2] + [
        "index.html existe déjà dans le dossier de la vue : il est remplacé, avec ce que vous y avez écrit sans l'enregistrer."] + ANNONCE[2:]
    assert boutons == [["Annuler", "btn"], ["Remplacer la page", "btn primary danger"]]
    # Le message de la première fois dure huit secondes : on l'ôte, pour ne pas le prendre pour celui de la seconde.
    page.evaluate("document.querySelectorAll('.toast').forEach((t) => t.remove())")
    page.locator(".dialog .btn.danger").click()
    expect(page.locator(".toast", has_text=ECRITE)).to_be_visible()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    seconde = fichier(d, "index.html")
    expect(texte_montre(page)).to_have_value(seconde)
    assert "à moi" not in seconde and boites(seconde)["tours"][0] == "left: 260px; top: 90px; width: 100px" and boites(premiere)["tours"][0] == "left: 260px; top: 60px; width: 100px"
    assert sous_onglets(page)["modifies"] == ["Vue"]                                                # la page est écrite ; le modèle attend
    enregistre(page)
    attendu = json.loads(json.dumps(REPRISE))
    attendu["items"][6]["y"] = 90
    assert sur_le_disque(d) == attendu and verifie_le_projet(srv) == []
    # Une troisième fois, rien à dire de plus que « il est remplacé ».
    montre(page, "Vue")
    regle(page, "vw-mode", "")
    expect(fiche(page, "vw-take")).to_be_visible()
    fiche(page, "vw-take").click()
    assert dialogue(page)[1][2] == "index.html existe déjà dans le dossier de la vue : il est remplacé."
    page.locator(".dialog .btn", has_text="Annuler").click()
    expect(page.locator(".dialog")).to_have_count(0)
    assert fichier(d, "index.html") == seconde


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_le_programme_sert_la_page_reprise(atelier, fenetre):  # noqa: F811
    """La page reprise, retouchée à la main — une boîte déplacée, un paragraphe ajouté —, est celle que le programme compilé
    ouvre dans sa fenêtre : sous le titre que la vue lui donne, chaque élément est à sa place et à sa taille, celui qui
    est hors de la fenêtre reste caché, rien ne défile. Elle vit comme la vue dessinée : les indicateurs suivent le
    programme, une commande réglée lui parvient et l'autre élément de la même variable la suit, une variable locale se
    règle, la feuille de style et le script de l'utilisateur sont chargés une fois les éléments dessinés. Le bouton
    d'arrêt finit le diagramme, la fenêtre le dit, et ne laisse plus régler les commandes."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, PUPITRE, FICHIERS)
    reprend(page)
    ecrite = fichier(d, "index.html")
    ancienne = '<div id="gain" class="face-item vue-item" style="left: 20px; top: 60px; width: 120px"'
    assert ecrite.count(ancienne) == 1
    feuille = '<div class="face-sheet" id="filaire-feuille">\n'
    ecrit(page, ecrite.replace(ancienne, '<div id="gain" class="face-item vue-item" style="left: 24px; top: 64px; width: 110px"')
          .replace(feuille, feuille + '  <p id="a-moi" style="position: absolute; left: 300px; top: 340px; margin: 0">À moi</p>\n'))
    enregistre(page)
    assert sur_le_disque(d) == REPRISE and "À moi" in fichier(d, "index.html")
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, fen, _ = fenetre(os.path.join(d, "build", "bin", "Compteur"), "--gain=3")
    expect(fen).to_have_title("Pupitre d'essai")
    expect(element(fen, "tours").locator("output")).not_to_have_text("0")
    expect(fen.locator(".vue-item")).to_have_count(14)
    assert places(fen) == {"titre": [20, 8, 0, 0], "gain": [24, 64, 110, 0], "curseur": [20, 120, 200, 0], "pas": [20, 180, 200, 0], "seuil": [20, 240, 120, 0],
                           "arret": [20, 320, 120, 0], "tours": [260, 60, 100, 0], "produit": [380, 60, 100, 0], "jauge": [260, 120, 220, 0], "memo": [260, 180, 100, 0],
                           "point": [460, 10, 20, 20], "bloc": [260, 250, 220, 60], "loin": [0, 0, 0, 0], "cadre": [10, 40, 230, 260]}
    assert zone(fen) == [0, 0, 500, 380] and sans_defilement(fen) and fen.locator("#loin").is_hidden() and fen.locator("#a-moi").inner_text() == "À moi"
    assert fen.evaluate("filaire.ready.then(() => filaire.variables.map((v) => `${v.name} : ${v.control ? 'commande' : 'indicateur'}`))") == [
        "gain : commande", "arrêter : commande", "pas : commande", "total : commande", "produit : indicateur", "tours : indicateur", "seuil : commande", "mémo : indicateur"]
    # Une commande et ses deux éléments ; une variable locale.
    gain = element(fen, "gain").locator("input.fe-box")
    curseur = element(fen, "curseur")
    assert gain.input_value() == "3" and curseur.locator(".fe-readout").inner_text() == "3" and curseur.locator(".fe-label").inner_text() == "gain, au curseur"
    gain.fill("10")
    gain.press("Enter")
    expect(curseur.locator(".fe-readout")).to_have_text("10")
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    seuil = element(fen, "seuil").locator("input.fe-box")
    expect(seuil).to_have_value("1000000")
    seuil.fill("500000")
    seuil.press("Tab")
    voit(i, lambda p: p.valeurs.get("seuil") == 500000)
    expect(element(fen, "jauge").locator(".fe-readout")).not_to_have_text("0")
    # Le décor, écrit tel quel ; ce que l'utilisateur a ajouté à sa vue.
    assert fen.evaluate("""[document.querySelector('#titre .fd-text').textContent, document.querySelector('#cadre .fd-title').textContent, document.querySelector('#point img').naturalWidth,
                            document.querySelector('#bloc #mot').innerHTML, window.execute === undefined, window.perso, getComputedStyle(document.querySelector('#tours .fe-box')).color,
                            [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => l.getAttribute('href'))]""") == [
        "Pupitre", "Réglages", 1, "Bonjour <b>vous</b>", True, {"elements": 14, "titre": True, "filaire": "function"}, "rgb(0, 0, 255)", ["filaire/style.css", "filaire/vue.css", "perso.css"]]
    expect(fen.locator("#mot")).to_have_attribute("data-tours", re.compile(r"^\d+$"))
    # Le bouton d'arrêt.
    element(fen, "arret").locator(".fe-key").click()
    expect(etat_de(fen)).to_have_text("Programme terminé")
    expect(fen).to_have_title("Pupitre d'essai — terminé")
    assert fen.evaluate("[...document.querySelectorAll('.vue-item[inert]')].map((e) => e.id)") == ["gain", "curseur", "pas", "seuil", "arret", "loin"]     # « loin », cachée, est une commande aussi
    ferme(fen)
    assert i.sortie() == 0


# --- une page écrite à la main de bout en bout -----------------------------------------------------------------------------------

LIBRE = {"format": 2, "window": {"title": "Banc libre", "w": 420, "h": 320, "stop": "arrêter"}, "page": "index.html", "vars": [{"var": "seuil", "role": "control"}]}
# Une page à soi, sans la zone ni la feuille de la page du programme : des boîtes de Filaire dans le fil du texte, une
# autre sans nom, trois qui ne vont pas, et la feuille de style de l'utilisateur chargée par la page elle-même.
PAGE_LIBRE = """<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Banc libre</title>
<link rel="stylesheet" href="filaire/style.css">
<link rel="stylesheet" href="filaire/vue.css">
<link rel="stylesheet" href="perso.css">
</head>
<body>
<h1>Mon banc</h1>
<section id="reglages">
  <div id="gain" data-filaire='{"kind":"slider","var":"gain","min":0,"max":10,"tab":2}'></div>
  <div id="seuil" data-filaire='{"kind":"field","var":"seuil","tab":1}'></div>
  <div data-filaire='{"kind":"field","var":"tours"}'></div>
</section>
<div id="toupie" data-filaire='{"kind":"toupie","var":"gain"}'></div>
<div id="perdue" data-filaire='{"kind":"field","var":"vitesse"}'></div>
<div id="bancale" data-filaire='{pas du JSON'></div>
<script src="filaire.js" data-dessin></script>
<script type="module" src="filaire/js/vue.js"></script>
</body>
</html>
"""


def test_une_page_a_la_main_pose_des_elements(atelier):  # noqa: F811
    """Une page écrite à la main de bout en bout peut poser des éléments de Filaire où elle veut : une boîte qui porte
    data-filaire est habillée par filaire/js/vue.js, sans zone ni feuille, et vit — une glissière règle sa commande, un
    afficheur suit son indicateur, une variable locale liée par « vars » se règle, le rang de tabulation devient un
    tabindex. L'onglet le reconnaît : la fiche le dit. Ce qui ne va pas dans une boîte est dit dans la console de la
    page, que le journal de l'aperçu montre : une forme inconnue, une variable que la vue ne lie pas, un attribut qui
    ne se lit pas. La feuille de style que la page charge elle-même n'est pas chargée une seconde fois ; le script de
    l'utilisateur, qu'elle ne charge pas, l'est une fois les éléments habillés."""
    srv, page, _ = atelier
    dessine_dans(srv, page, LIBRE, {"index.html": PAGE_LIBRE, "perso.css": "h1 { letter-spacing: 2px; }\n", "perso.js": "window.perso = document.querySelectorAll('.fe').length;\n"})
    assert fiche(page, "vw-kit").count() == 1 and fiche(page, "vw-fit").count() == 1 and srv.get("/api/view?project=Compteur")[1]["kit"] is True
    vue = apercu(page)
    page.locator('[data-key="vp-vary-all"]').uncheck()
    assert sorted(journal(page)) == sorted([
        ["info", PRESENTEE],
        ["warn", "filaire : « #bancale » : son attribut data-filaire ne se lit pas — un objet JSON est attendu, comme {\"kind\":\"field\",\"var\":\"tension\"}"],
        ["warn", "filaire : « #toupie » : « toupie » n'est pas une forme d'élément (data-filaire, « kind »)"],
        ["warn", "filaire : « #perdue » nomme « vitesse », que la vue ne lie pas : il est dessiné, et ne fait rien"]])
    lu = vue.evaluate("""() => ({
        habillees: [...document.querySelectorAll('[data-filaire]')].map((b) => [b.id, b.querySelectorAll('.fe').length]),
        rangs: [...document.querySelectorAll('#reglages input')].map((e) => [e.closest('[data-filaire]').id, e.tabIndex]),
        feuilles: [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => l.getAttribute('href')), perso: window.perso,
        espacement: getComputedStyle(document.querySelector('h1')).letterSpacing, zone: !!document.getElementById('filaire-zone') })""")
    assert lu["habillees"] == [["gain", 1], ["seuil", 1], ["", 1], ["toupie", 0], ["perdue", 1], ["bancale", 0]], lu
    assert lu["rangs"] == [["gain", 2], ["seuil", 1]] and lu["feuilles"] == ["filaire/style.css", "filaire/vue.css", "perso.css"], lu
    assert (lu["perso"], lu["espacement"], lu["zone"]) == (4, "2px", False), lu
    # Elle vit.
    champ = ligne(page, "tours").locator("input.fe-box")
    champ.fill("12")
    champ.press("Enter")
    expect(vue.locator("#reglages > div:not([id]) output")).to_have_text("12")
    seuil = vue.locator("#seuil input.fe-box")
    seuil.fill("250")
    seuil.press("Enter")
    expect(ligne(page, "seuil").locator("output")).to_have_text("250")
    course = vue.locator("#gain input.fe-range").bounding_box()
    page.mouse.click(course["x"] + course["width"] * 0.5, course["y"] + course["height"] / 2)
    expect(ligne(page, "gain").locator("output")).to_have_text("5")


def test_l_aide_dit_comment_reprendre_la_page(atelier):  # noqa: F811
    """Le sujet « Dessiner l'IHM » de l'aide dit ce que fait « Reprendre la page à la main » — la page écrite une fois pour toutes,
    le dessin gardé —, et comment une page écrite à la main pose un élément de Filaire : la boîte, son attribut
    data-filaire, le module qu'elle charge."""
    srv, page, _ = atelier
    dessine_dans(srv, page, PUPITRE, FICHIERS)
    page.locator('.vd-bar .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    for texte in ("« Reprendre la page à la main… »", "Filaire écrit index.html d'après le dessin, une fois pour toutes", "Filaire ne la récrit plus",
                  "« Dessinée ici » y revient, sans rien reprendre de ce qu'on a écrit dans la page", "data-filaire", "filaire/js/vue.js",
                  '<div data-filaire=\'{"kind":"field","var":"tension"}\'></div>', "« kind » est sa forme, « var » le nom de sa variable",
                  "dans le journal de l'aperçu"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
