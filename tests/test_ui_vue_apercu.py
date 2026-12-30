"""L'aperçu d'une vue web, à l'écran : le sous-onglet « Aperçu » de l'onglet « Vue web », qui joue la page de la vue sans
compiler son programme. À droite, la vraie page — celle que le programme servirait, dessinée ou écrite à la main, avec la
feuille de style et le script de l'utilisateur — dans un cadre à la taille de sa fenêtre ; à gauche, le programme
simulé : ses indicateurs se règlent là ou varient tout seuls, ses commandes montrent ce que la page a réglé, et le
journal dit ce que la page a demandé et ce qu'elle a à redire. La fin du diagramme, « Relancer » ; ce qui n'est pas
enregistré, que l'aperçu montre, et la vue qui change pendant qu'on la regarde ; la fenêtre qu'on essaie à une autre
taille, la vue à l'échelle, son thème ; la page tenue à l'écart de l'éditeur ; les menus « Exécution » et « Affichage » ;
l'aide.

Ce que l'outil prépare et sert pour cela est dans tests/test_vue_apercu.py ; le programme simulé seul, dans
tests/editeur.test.mjs.

    python3 -m pytest tests/test_ui_vue_apercu.py
"""
import os
import re

import pytest
from playwright.sync_api import expect

from harness import Server
from test_ui import FENETRE, box_of, browser  # noqa: F401
from test_ui_vue_dessinee import dessine_dans, enregistre, fiche, par_le_menu, places, regle, sur_le_disque
from test_ui_vue_style import ecrit, fichier, montre, sous_onglets
from test_ui_vue_web import atelier, sans_fenetre  # noqa: F401
from test_vue_dessinee import MODELE
from test_vue_web import POINT_PNG

# Ce que l'utilisateur ajoute à la vue d'essai (la boucle de test_face_avant, dessinée : tests/test_vue_dessinee.py) : une
# feuille de style qui se voit, un script qui écoute le programme.
PERSO_CSS = "#titre .fd-text { color: rgb(0, 0, 255); }\n"
PERSO_JS = """window.perso = { titre: !!document.getElementById('titre'), filaire: typeof filaire.ecouter };
filaire.ecouter('tours', (v) => { document.getElementById('titre').dataset.tours = v; });
"""
FICHIERS = {"logo.png": POINT_PNG, "perso.css": PERSO_CSS, "perso.js": PERSO_JS}
PRESENTEE = "La page s'est présentée au programme."
# Un script qui cesse de rendre la main : dès que le programme écrit 77 dans « tours », il tourne sans fin.
SANS_FIN = PERSO_JS + "filaire.ecouter('tours', (v) => { if (v === 77) for (;;) { /* ne rend plus la main */ } });\n"
# Et la faute la plus ordinaire : une boucle sans fin dès la première ligne du script.
DES_LE_CHARGEMENT = "for (;;) { /* dès le chargement */ }\n" + PERSO_JS
MUETTE = re.compile(r"^La page ne répond plus : un de ses scripts tourne peut-être sans fin\. L'éditeur n'en souffre pas\.")
FINI = "Le diagramme simulé a fini : la page le sait, ses commandes ne sont plus lues."

# Une page écrite à la main : elle écoute « tours », montre « produit », règle « gain » d'un bouton.
A_LA_MAIN = {"format": 2, "window": {"title": "Banc à la main", "w": 420, "h": 300, "stop": "arrêter"}, "page": "index.html", "vars": [{"var": "seuil", "role": "control"}]}
PAGE = """<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Banc</title><link rel="stylesheet" href="banc.css"><script src="filaire.js"></script></head>
<body>
<p>tours : <output id="tours">?</output> — produit : <output id="produit">?</output></p>
<p><button id="plus" type="button">gain = 7</button> <button id="stop" type="button">Arrêter</button></p>
<script>
  filaire.ecouter('tours', (v) => { document.getElementById('tours').textContent = v; });
  filaire.ecouter('produit', (v) => { document.getElementById('produit').textContent = v; });
  document.getElementById('plus').onclick = () => filaire.ecrire('gain', 7);
  document.getElementById('stop').onclick = () => filaire.appuyer('arrêter');
</script>
</body>
</html>
"""


def cadre(page):
    """La page de la vue, dans le cadre de l'aperçu, une fois qu'elle s'est présentée au programme simulé."""
    expect(page.locator('.vp-window [data-key="vp-frame"]')).to_be_visible()
    expect(page.locator(".vp-log li", has_text=PRESENTEE)).to_have_count(1)
    return page.locator('[data-key="vp-frame"]').element_handle().content_frame()


def apercu(page):
    """Passe au sous-onglet « Aperçu », et attend la page de la vue : rend son cadre."""
    page.locator(".vd-tabs .tb", has_text=re.compile("^Aperçu$")).click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Aperçu")
    return cadre(page)


def relance(page, geste):
    """Fait un geste qui relance l'aperçu, et attend la page du nouveau : elle a une autre adresse que celle d'avant."""
    cle = re.search(r"apercu=([0-9a-f]+)", page.locator('[data-key="vp-frame"]').get_attribute("src")).group(1)
    geste()
    expect(page.locator('[data-key="vp-frame"]')).to_have_attribute("src", re.compile(r"apercu=(?!%s)[0-9a-f]{16}$" % cle))
    return cadre(page)


def journal(page):
    """Le journal de la page : ses lignes, et pour chacune ce qu'elle est (info, warn, error)."""
    return page.locator(".vp-log li").evaluate_all("(l) => l.map((e) => [e.className, e.textContent])")


def lignes(page):
    """Les variables du programme simulé, dans l'ordre du panneau : [nom, rôle, varie-t-elle toute seule (None : elle ne sait pas)]."""
    return page.locator(".vp-row[data-name]").evaluate_all("""(l) => l.map((e) => { const c = e.querySelector('[data-key="vp-vary"]');
        return [e.dataset.name, e.dataset.role, c ? c.checked : null]; })""")


def ligne(page, nom):
    return page.locator(f'.vp-row[data-name="{nom}"]')


# --- la page jouée, le programme simulé -------------------------------------------------------------------------------------------

def test_l_apercu_joue_la_vue_sans_compiler(atelier):  # noqa: F811
    """« Aperçu », dans les sous-onglets d'une vue dessinée : la page que le programme servirait est là, dans un cadre à la
    taille de sa fenêtre — son titre, chaque élément à sa place, la feuille de style et le script de l'utilisateur —,
    sans que rien soit compilé. À gauche, le programme simulé : les indicateurs d'abord, que le programme écrit, puis les
    commandes, que la page règle. Les indicateurs varient tout seuls, et la page les suit ; on arrête cela, et un
    indicateur réglé dans le panneau arrive à la page. Une commande réglée dans la page — une glissière sous le
    pointeur, un champ — se lit dans le panneau, et le journal le note. Le programme simulé refuse ce que le vrai
    refuserait, avec ses mots ; ce que la page écrit par console.warn est au journal. Le bouton d'arrêt de la vue finit
    le diagramme simulé : la page le dit, comme dans la fenêtre du programme. « Relancer » repart d'une page et d'un
    programme neufs ; « Finir le diagramme » le finit sans la commande d'arrêt."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, MODELE, FICHIERS)
    vue = apercu(page)
    # La page : celle du programme.
    assert vue.title() == "Compteur dessiné"
    assert {nom: place[:2] for nom, place in places(vue).items()} == {e["id"]: [e["x"], e["y"]] for e in MODELE["items"]}
    assert vue.evaluate("""[window.perso, getComputedStyle(document.querySelector('#titre .fd-text')).color, document.body.className,
                            [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => l.getAttribute('href'))]""") == [
        {"titre": True, "filaire": "function"}, "rgb(0, 0, 255)", "filaire-vue fit", ["filaire/style.css", "filaire/vue.css", "perso.css"]]
    # L'onglet : la palette et le canevas laissent la place ; la fenêtre de la page a la taille que la vue lui donne.
    assert page.evaluate("""() => { const f = document.querySelector('.vp-window'); const c = document.querySelector('[data-key="vp-frame"]');
        return [document.querySelector('#palette-panel').offsetParent === null, document.querySelector('.vd-preview').hidden, c.clientWidth, c.clientHeight, c.getAttribute('sandbox'),
                document.querySelector('[data-key="vp-tag"]').textContent]; }""") == [
        True, False, 500, 380, "allow-scripts allow-same-origin", "500 × 380 : la taille que la vue donne à sa fenêtre. Tirez le coin pour en essayer une autre."]
    assert sous_onglets(page) == {"noms": ["Dessin", "Style", "Script", "Aperçu"], "montre": "Aperçu", "modifies": []}
    # Le programme simulé.
    assert page.locator(".vd-preview .pal-sub").all_inner_texts() == ["Indicateurs : le programme les écrit", "Commandes : la page les règle", "Journal de la page"]
    assert lignes(page) == [["produit", "indicator", True], ["tours", "indicator", True], ["mémo", "indicator", True],
                            ["gain", "control", None], ["arrêter", "control", None], ["pas", "control", None], ["total", "control", None], ["seuil", "control", None]]
    assert journal(page) == [["info", PRESENTEE]] and page.locator('[data-key="vp-vary-all"]').is_checked()
    # Les indicateurs varient tout seuls : la page suit, et son script aussi.
    expect(vue.locator("#produit output")).not_to_have_text("0.00")
    expect(vue.locator("#titre")).to_have_attribute("data-tours", re.compile(r"^-?\d+$"))
    # On l'arrête, et on règle un indicateur dans le panneau : il arrive à la page.
    page.locator('[data-key="vp-vary-all"]').uncheck()
    assert [varie for _, _, varie in lignes(page)[:3]] == [False, False, False]
    champ = ligne(page, "tours").locator("input.fe-box")
    champ.fill("42")
    champ.press("Enter")
    expect(vue.locator("#tours .fe-readout")).to_have_text("42")
    expect(vue.locator("#titre")).to_have_attribute("data-tours", "42")
    assert vue.locator("#tours .fe-fill").evaluate("(e) => e.style.width") == "42%"
    # Un seul varie de nouveau ; le régler à la main l'arrête.
    ligne(page, "produit").locator('[data-key="vp-vary"]').check()
    expect(vue.locator("#produit output")).not_to_have_text(vue.locator("#produit output").inner_text())
    champ = ligne(page, "produit").locator("input.fe-box")
    champ.fill("12.5")
    champ.press("Enter")
    expect(vue.locator("#produit output")).to_have_text("12.50")
    assert lignes(page)[0] == ["produit", "indicator", False]
    # La page règle ses commandes : le panneau les montre, le journal le note.
    course = box_of(vue.locator("#gain input.fe-range"))
    page.mouse.click(course["x"] + course["width"] * 0.5, course["y"] + course["height"] / 2)
    expect(ligne(page, "gain").locator("output")).to_have_text("5")
    seuil = vue.locator("#seuil input.fe-box")
    seuil.fill("500")
    seuil.press("Enter")
    expect(ligne(page, "seuil").locator("output")).to_have_text("500")
    lu = journal(page)
    assert len(lu) == 3 and re.fullmatch(r"« gain » ← 5(  \(\d+ réglages\))?", lu[1][1]) and lu[2] == ["info", "« seuil » ← 500"], lu
    # Ce que le vrai programme refuserait est refusé, avec ses mots ; ce que la page a à redire est au journal.
    assert vue.evaluate("fetch('/set', { method: 'POST', body: JSON.stringify({ id: 'produit', value: 1 }) }).then((r) => r.json())") == {
        "ok": False, "error": "« produit » est un indicateur : il ne se règle pas"}
    vue.evaluate("console.warn('attention', { a: 1 })")
    expect(page.locator(".vp-log li")).to_have_count(5)
    assert journal(page)[3:] == [["warn", "Réglage refusé de « produit » : « produit » est un indicateur : il ne se règle pas"], ["warn", 'attention {"a":1}']]
    # Le bouton d'arrêt de la vue : le diagramme simulé finit, et la page le dit.
    vue.locator("#arret .fe-key").click()
    expect(vue.locator("#filaire-etat")).to_have_text("Programme terminé")
    assert journal(page)[5:] == [["info", "« arrêter » : appuyé"], ["info", "« arrêter » est la commande d'arrêt de la vue : le diagramme simulé finit, comme celui qui la lit."], ["info", FINI]]
    assert page.locator('[data-key="vp-finish"]').is_disabled() and vue.title() == "Compteur dessiné — terminé"
    assert vue.evaluate("[...document.querySelectorAll('.vue-item[inert]')].map((e) => e.id)") == ["gain", "arret", "seuil"]
    # « Relancer » : une page neuve, devant un programme neuf.
    vue = relance(page, lambda: page.locator('[data-key="vp-restart"]').click())
    assert journal(page) == [["info", PRESENTEE]] and page.locator('[data-key="vp-finish"]').is_enabled()
    expect(vue.locator("#gain .fe-readout")).to_have_text("2")
    expect(ligne(page, "gain").locator("output")).to_have_text("2")
    assert vue.locator("#filaire-etat").count() == 0 and [varie for _, _, varie in lignes(page)[:3]] == [False, False, False]      # « varient » reste comme on l'a laissé
    # « Finir le diagramme ».
    page.locator('[data-key="vp-finish"]').click()
    expect(vue.locator("#filaire-etat")).to_have_text("Programme terminé")
    assert journal(page) == [["info", PRESENTEE], ["info", FINI]]
    # Rien n'a été compilé, ni écrit.
    assert not os.path.exists(os.path.join(d, "build")) and page.locator(".tab.active .dot-dirty").count() == 0
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["logo.png", "perso.css", "perso.js", "vue.ihm.json"]


def test_l_apercu_montre_ce_qui_n_est_pas_enregistre(atelier):  # noqa: F811
    """L'aperçu montre la vue telle qu'elle est dans l'éditeur, enregistrée ou non. La fiche reste à droite, et la vue qui
    change pendant qu'on la regarde relance l'aperçu d'elle-même, une fois le changement fini : le titre de la fenêtre,
    sa taille. Un élément déplacé sur le dessin, une règle ajoutée dans « Style », un script qu'on vient d'écrire : la
    page de l'aperçu les a. La fiche de l'élément choisi sur le dessin reste là, elle aussi : on le règle en le regardant
    vivre. Enregistrer ne relance rien : l'aperçu montrait déjà cela."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, MODELE, {"logo.png": POINT_PNG})
    vue = apercu(page)
    assert places(vue)["gain"][:2] == [20, 50] and vue.evaluate("[typeof window.neuf, getComputedStyle(document.querySelector('#titre .fd-text')).letterSpacing]") == ["undefined", "normal"]
    # La fiche de la vue : son titre, sa taille. L'aperçu repart tout seul.
    vue = relance(page, lambda: regle(page, "vw-title", "Autre titre"))
    assert vue.title() == "Autre titre"
    vue = relance(page, lambda: regle(page, "vw-w", 600))
    expect(page.locator('[data-key="vp-tag"]')).to_have_text("600 × 380 : la taille que la vue donne à sa fenêtre. Tirez le coin pour en essayer une autre.")
    assert page.locator('[data-key="vp-frame"]').evaluate("(c) => [c.clientWidth, c.clientHeight]") == [600, 380]
    # Le dessin, le style, le script : trois changements, sans enregistrer.
    montre(page, "Dessin")
    page.locator('.vd-sheet .vue-item[data-key="gain"]').click(position={"x": 4, "y": 4})
    expect(fiche(page, "vi-id")).to_have_value("gain")
    regle(page, "vi-x", 30)
    montre(page, "Style")
    ecrit(page, "#titre .fd-text { letter-spacing: 3px; }\n")
    montre(page, "Script")
    ecrit(page, "window.neuf = filaire.variables.length;\n")
    assert sous_onglets(page)["modifies"] == ["Dessin", "Style", "Script"] and page.locator(".tab.active .dot-dirty").count() == 1
    vue = apercu(page)
    assert places(vue)["gain"][:2] == [30, 50] and vue.title() == "Autre titre"
    assert vue.evaluate("filaire.pret.then(() => [window.neuf, getComputedStyle(document.querySelector('#titre .fd-text')).letterSpacing])") == [8, "3px"]
    assert sur_le_disque(d) == MODELE and fichier(d, "perso.css") is None and fichier(d, "perso.js") is None
    # La fiche de l'élément choisi : sa glissière va jusqu'à vingt.
    assert vue.locator("#gain input.fe-range").get_attribute("max") == "10"
    vue = relance(page, lambda: regle(page, "vi-max", 20))
    assert vue.locator("#gain input.fe-range").get_attribute("max") == "20"
    # Enregistrer : ce qui est montré ne change pas, l'aperçu reste.
    adresse = page.locator('[data-key="vp-frame"]').get_attribute("src")
    enregistre(page)
    assert sur_le_disque(d)["window"]["title"] == "Autre titre" and fichier(d, "perso.js") == "window.neuf = filaire.variables.length;\n"
    # L'aperçu repart quatre dixièmes de seconde après un changement : ce délai passé, deux fois plutôt qu'une, il n'a pas bougé.
    page.wait_for_timeout(1000)
    vue.evaluate("console.warn('toujours là')")
    expect(page.locator(".vp-log li", has_text="toujours là")).to_have_count(1)
    assert page.locator('[data-key="vp-frame"]').get_attribute("src") == adresse and not os.path.exists(os.path.join(d, "build"))


def test_la_fenetre_de_l_apercu(atelier):  # noqa: F811
    """La page est montrée dans une fenêtre à la taille que la vue donne à la sienne. On tire son coin pour en essayer une
    autre : la légende le dit, et une vue « à l'échelle de la fenêtre » grandit d'autant ; « Y revenir » rend la taille de
    la vue. Le thème de la page est celui de la vue, non celui de l'éditeur : une vue sombre dans un éditeur clair, une
    vue claire dans un éditeur sombre."""
    srv, page, _ = atelier
    dessine_dans(srv, page, MODELE, FICHIERS)
    vue = apercu(page)
    lue = lambda: page.evaluate("""() => { const c = document.querySelector('[data-key="vp-frame"]'); return [c.clientWidth, c.clientHeight, document.querySelector('[data-key="vp-tag"]').textContent]; }""")  # noqa: E731
    assert lue() == [500, 380, "500 × 380 : la taille que la vue donne à sa fenêtre. Tirez le coin pour en essayer une autre."]
    assert vue.locator("#filaire-zone").get_attribute("data-scale") == "1"
    coin = page.locator(".vp-grip")
    assert coin.get_attribute("title") == "Faire glisser pour essayer une autre taille de fenêtre ; celle de la vue se règle dans sa fiche"
    b = box_of(coin)
    page.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    page.mouse.down()
    page.mouse.move(b["x"] + b["width"] / 2 + 250, b["y"] + b["height"] / 2 + 190, steps=5)
    page.mouse.up()
    assert lue() == [750, 570, "750 × 570, pour essai ; la vue demande 500 × 380. Y revenir"]
    expect(vue.locator("#filaire-zone")).to_have_attribute("data-scale", "1.5")                     # la vue est « à l'échelle »
    b = box_of(vue.locator("#gain"))
    c = box_of(page.locator('[data-key="vp-frame"]'))
    assert (round(b["x"] - c["x"]), round(b["y"] - c["y"]), round(b["width"])) == (30, 75, 300), (b, c)
    page.locator('[data-key="vp-size"]').click()
    assert lue() == [500, 380, "500 × 380 : la taille que la vue donne à sa fenêtre. Tirez le coin pour en essayer une autre."]
    expect(vue.locator("#filaire-zone")).to_have_attribute("data-scale", "1")
    # Le thème : celui de la vue.
    themes = lambda cadre_: [page.locator(":root").get_attribute("data-theme"), cadre_.locator(":root").get_attribute("data-theme"),  # noqa: E731
                             cadre_.evaluate("getComputedStyle(document.documentElement).colorScheme")]
    assert themes(vue) == ["light", None, "light"]
    vue = relance(page, lambda: regle(page, "vw-theme", "dark"))
    assert themes(vue) == ["light", "dark", "dark"]
    fond_sombre = vue.evaluate("getComputedStyle(document.body).backgroundColor")
    page.locator("#sb-theme").click()
    expect(page.locator(":root")).to_have_attribute("data-theme", "dark")
    vue = relance(page, lambda: regle(page, "vw-theme", ""))
    assert themes(vue) == ["dark", None, "light"] and vue.evaluate("getComputedStyle(document.body).backgroundColor") != fond_sombre


def test_l_apercu_d_une_page_ecrite_a_la_main(atelier):  # noqa: F811
    """Une vue écrite à la main a le même aperçu : sa page, son titre, sa feuille de style, devant le programme simulé. Ce
    qu'elle écoute par filaire.js suit le panneau ; ce qu'elle écrit et ce qu'elle appuie s'y lit, et sa commande d'arrêt
    finit le diagramme simulé. La page qu'on est en train d'écrire dans « Page », pas encore enregistrée, est celle
    qu'on voit ; une faute de son script est au journal."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, A_LA_MAIN, {"index.html": PAGE, "banc.css": "output { color: rgb(0, 128, 0); }\n"})
    assert sous_onglets(page)["noms"] == ["Vue", "Page", "banc.css", "Aperçu"]
    vue = apercu(page)
    assert vue.title() == "Banc" and vue.evaluate("getComputedStyle(document.getElementById('tours')).color") == "rgb(0, 128, 0)"
    assert page.locator('[data-key="vp-frame"]').evaluate("(c) => [c.clientWidth, c.clientHeight]") == [420, 300]
    # Les entrées et les sorties du VI principal sont liées d'office ; « seuil », parce que la vue la nomme.
    assert [l[:2] for l in lignes(page)] == [["produit", "indicator"], ["tours", "indicator"], ["gain", "control"], ["arrêter", "control"], ["pas", "control"], ["total", "control"],
                                              ["seuil", "control"]]
    page.locator('[data-key="vp-vary-all"]').uncheck()
    champ = ligne(page, "tours").locator("input.fe-box")
    champ.fill("17")
    champ.press("Enter")
    expect(vue.locator("#tours")).to_have_text("17")
    vue.locator("#plus").click()
    expect(ligne(page, "gain").locator("output")).to_have_text("7")
    assert journal(page) == [["info", PRESENTEE], ["info", "« gain » ← 7"]]
    vue.locator("#stop").click()
    expect(page.locator(".vp-log li", has_text=FINI)).to_have_count(1)
    assert page.locator('[data-key="vp-finish"]').is_disabled()
    # La page telle qu'on l'écrit : un mot de plus, et une faute dans son script.
    montre(page, "Page")
    ecrit(page, PAGE.replace("<p>tours", '<p id="neuf">pas encore enregistré</p>\n<p>tours').replace("  filaire.ecouter('tours'", "  console.warn('en cours');\n  filaire.ecouter('tours'"))
    vue = apercu(page)
    assert vue.locator("#neuf").inner_text() == "pas encore enregistré" and fichier(d, "index.html") == PAGE
    expect(page.locator(".vp-log li.warn")).to_have_text("en cours")
    assert not os.path.exists(os.path.join(d, "build"))


@pytest.fixture
def atelier_et_sa_console(browser, tmp_path):  # noqa: F811
    """(serveur, page, ce que la console a dit en erreur) : l'éditeur sur un workspace neuf. L'essai retire de la liste ce qu'il
    attendait ; ce qui y reste le fait échouer."""
    with Server() as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page, problemes
        page.close()
        assert not problemes, f"erreurs dans la console du navigateur : {problemes}"


def test_l_apercu_ouvert_avant_que_la_feuille_soit_lue_ne_repart_pas(atelier):
    """L'éditeur lit la feuille de style de la vue en ouvrant l'onglet. L'aperçu lancé avant qu'elle soit lue ne repart
    pas quand elle l'est : la page la montre déjà. Un vrai changement de cette feuille, ensuite, le relance."""
    srv, page, _ = atelier
    retenues = []
    page.route("**/api/view/text?*", lambda route: retenues.append(route))
    dessine_dans(srv, page, MODELE, FICHIERS)
    vue = apercu(page)
    assert [r.request.url.split("name=")[1] for r in retenues] == ["perso.css"]     # demandée, et pas encore lue
    assert vue.evaluate("getComputedStyle(document.querySelector('#titre .fd-text')).color") == "rgb(0, 0, 255)"
    adresse = page.locator('[data-key="vp-frame"]').get_attribute("src")
    with page.expect_response("**/api/view/text?*"):
        retenues[0].continue_()
    page.unroute("**/api/view/text?*")
    # L'aperçu repart quatre dixièmes de seconde après un changement : ce délai passé, deux fois plutôt qu'une, il n'a pas bougé.
    page.wait_for_timeout(1000)
    assert page.locator('[data-key="vp-frame"]').get_attribute("src") == adresse
    montre(page, "Style")
    ecrit(page, PERSO_CSS.replace("rgb(0, 0, 255)", "rgb(0, 0, 254)"))     # de la même longueur : c'est le texte qui compte
    vue = apercu(page)
    assert vue.evaluate("getComputedStyle(document.querySelector('#titre .fd-text')).color") == "rgb(0, 0, 254)"


def test_la_page_de_l_apercu_est_tenue_a_l_ecart(atelier_et_sa_console):
    """La page de l'aperçu est celle de l'utilisateur, et ses scripts tournent : elle est servie à une autre adresse que
    l'éditeur, dans un cadre qui ne lui laisse ni ouvrir une fenêtre, ni une boîte du navigateur, ni naviguer hors de
    lui. Elle ne lit ni la page de l'éditeur, ni son API. Ce qu'elle dit à l'éditeur sous une autre clé que la sienne
    reste sans réponse, et le programme simulé n'en sait rien. Une erreur de son script, un fichier qui manque : le
    journal les dit, sans qu'on ouvre les outils du navigateur."""
    srv, page, problemes = atelier_et_sa_console
    dessine_dans(srv, page, MODELE, FICHIERS)
    vue = apercu(page)
    assert vue.url.startswith("http://127.0.0.2:") and not vue.url.startswith(srv.url) and vue.evaluate("location.origin") != srv.url
    assert vue.evaluate("""async () => {
        const essais = {};
        try { essais.editeur = typeof window.parent.document; } catch (e) { essais.editeur = e.name; }
        try { essais.jeton = typeof window.top.document.querySelector; } catch (e) { essais.jeton = e.name; }
        try { essais.api = (await fetch(%r + '/api/workspace')).status; } catch (e) { essais.api = e.name; }
        try { essais.fenetre = window.open('about:blank') === null; } catch (e) { essais.fenetre = e.name; }
        try { window.top.location = 'about:blank'; essais.sortir = 'parti'; } catch (e) { essais.sortir = e.name; }
        essais.boite = window.confirm('?');
        return essais; }""" % srv.url) == {"editeur": "SecurityError", "jeton": "SecurityError", "api": "TypeError", "fenetre": True, "sortir": "SecurityError", "boite": False}
    expect(page.locator(".tab.active")).to_have_attribute("title", "Compteur / Vue web")                # l'éditeur est toujours là
    # Ce que le navigateur en a dit : attendu.
    attendus = [p for p in problemes if "sandboxed" in p or "allow-modals" in p or "allow-popups" in p or "Access-Control-Allow-Origin" in p or "Failed to load resource" in p
                or "Unsafe attempt" in p or "net::ERR_FAILED" in p]
    for p in attendus:
        problemes.remove(p)
    # Une demande sous une autre clé : sans réponse, et rien ne change.
    assert vue.evaluate("""() => new Promise((tenir) => {
        const recus = [];
        window.addEventListener('message', (e) => recus.push(e.data && e.data.id));
        window.parent.postMessage({ filaire: 'apercu', key: '0000000000000000', id: 991, what: 'set', query: '', body: JSON.stringify({ id: 'gain', value: 9 }) }, '*');
        fetch('/set', { method: 'POST', body: JSON.stringify({ id: 'gain', value: 4 }) }).then((r) => r.json()).then((r) => setTimeout(() => tenir([r.ok, recus.includes(991)]), 0));
    })""") == [True, False]
    expect(ligne(page, "gain").locator("output")).to_have_text("4")
    assert journal(page) == [["info", PRESENTEE], ["info", "« gain » ← 4"]]
    # Ce que la page a à redire : une erreur que rien n'attrape, une promesse rompue, un fichier qui ne se charge pas.
    vue.evaluate("""() => { setTimeout(() => { throw new Error('boum'); }, 0); Promise.reject(new Error('rompue'));
        const image = document.createElement('img'); image.src = 'absente.png'; document.body.append(image); }""")
    expect(page.locator(".vp-log li.error")).to_have_count(3)
    dits = sorted(texte for sorte, texte in journal(page) if sorte == "error")
    assert dits == ["Uncaught Error: boum", "absente.png ne se charge pas", "promesse rompue : rompue"]
    for p in [p for p in problemes if "boum" in p or "rompue" in p or "absente.png" in p or "Failed to load resource" in p]:
        problemes.remove(p)


def test_un_script_qui_tourne_sans_fin_ne_fige_que_la_page(atelier):  # noqa: F811
    """La page de l'aperçu a un processus à elle : l'outil la sert à 127.0.0.2, un autre site que l'éditeur pour le
    navigateur. Un script de la vue qui ne rend plus la main fige la page, pas l'éditeur : le journal dit qu'elle ne
    répond plus, le programme simulé se règle toujours, « Relancer » recharge la page, les sous-onglets se montrent. Le
    script corrigé dans « Script », l'aperçu joue la vue, et la valeur qui la figeait lui arrive. Tant que la page
    répond, le journal n'en dit rien."""
    srv, page, _ = atelier
    dessine_dans(srv, page, MODELE, {**FICHIERS, "perso.js": SANS_FIN})
    vue = apercu(page)
    assert vue.url.startswith("http://127.0.0.2:")
    page.locator('[data-key="vp-vary-all"]').uncheck()
    champ = ligne(page, "tours").locator("input.fe-box")
    champ.fill("76")
    champ.press("Enter")
    expect(vue.locator("#tours .fe-readout")).to_have_text("76")
    # Plus longtemps que le silence qui la ferait dire muette : une page qui répond n'a rien au journal.
    page.wait_for_timeout(5000)
    assert journal(page) == [["info", PRESENTEE]]
    # Le programme écrit 77 : le script de la vue ne rend plus la main. Quatre secondes de silence, et le journal le dit ;
    # la fourchette est large, la machine pouvant être chargée.
    champ.fill("77")
    champ.press("Enter")
    expect(page.locator(".vp-log li.warn")).to_have_text(MUETTE, timeout=20000)
    # L'éditeur répond : le programme simulé se règle, et sa valeur s'y lit.
    autre = ligne(page, "mémo").locator("input.fe-box")
    autre.fill("12")
    autre.press("Enter")
    assert page.evaluate("1 + 1") == 2 and len(journal(page)) == 2
    # « Relancer » : la page figée s'en va, une neuve se présente devant un programme neuf.
    vue = relance(page, lambda: page.locator('[data-key="vp-restart"]').click())
    assert journal(page) == [["info", PRESENTEE]]
    champ = ligne(page, "tours").locator("input.fe-box")
    champ.fill("77")
    champ.press("Enter")
    expect(page.locator(".vp-log li.warn")).to_have_text(MUETTE, timeout=20000)
    # Le script corrigé, sans quitter l'éditeur : l'aperçu joue la vue, et 77 lui arrive.
    montre(page, "Script")
    ecrit(page, PERSO_JS)
    vue = apercu(page)
    champ = ligne(page, "tours").locator("input.fe-box")
    champ.fill("77")
    champ.press("Enter")
    expect(vue.locator("#tours .fe-readout")).to_have_text("77")
    expect(vue.locator("#titre")).to_have_attribute("data-tours", "77")
    assert journal(page) == [["info", PRESENTEE]]


def test_un_script_qui_fige_la_page_des_son_chargement(atelier):  # noqa: F811
    """La faute la plus ordinaire d'un script qu'on essaie : une boucle sans fin à sa première ligne. La page se fige en
    se chargeant, avant même de s'être présentée au programme — le script de la vue se charge avant —, et l'éditeur le
    voit de même : le pont, qui précède filaire.js, avait donné signe de vie. Le journal le dit, et lui seul ; l'éditeur
    répond, « Relancer » aussi, et le script corrigé dans « Script », l'aperçu joue la vue."""
    srv, page, _ = atelier
    dessine_dans(srv, page, MODELE, {**FICHIERS, "perso.js": DES_LE_CHARGEMENT})
    page.locator(".vd-tabs .tb", has_text=re.compile("^Aperçu$")).click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Aperçu")
    # Quatre secondes de silence, et le journal le dit ; la fourchette est large, la machine pouvant être chargée.
    expect(page.locator(".vp-log li.warn")).to_have_text(MUETTE, timeout=20000)
    assert [c for c, _ in journal(page)] == ["warn"]
    # L'éditeur répond : le programme simulé se règle.
    champ = ligne(page, "mémo").locator("input.fe-box")
    champ.fill("12")
    champ.press("Enter")
    assert page.evaluate("1 + 1") == 2
    # « Relancer » recharge la page telle qu'elle est : une page neuve, qui se fige de même, et le journal le redit.
    cle = re.search(r"apercu=([0-9a-f]+)", page.locator('[data-key="vp-frame"]').get_attribute("src")).group(1)
    page.locator('[data-key="vp-restart"]').click()
    expect(page.locator('[data-key="vp-frame"]')).to_have_attribute("src", re.compile(r"apercu=(?!%s)[0-9a-f]{16}$" % cle))
    expect(page.locator(".vp-log li")).to_have_count(0)      # le journal de la page d'avant est parti avec elle
    expect(page.locator(".vp-log li.warn")).to_have_text(MUETTE, timeout=20000)
    assert [c for c, _ in journal(page)] == ["warn"]
    # Le script corrigé, sans quitter l'éditeur : l'aperçu joue la vue.
    montre(page, "Script")
    ecrit(page, PERSO_JS)
    vue = apercu(page)
    champ = ligne(page, "tours").locator("input.fe-box")
    page.locator('[data-key="vp-vary-all"]').uncheck()
    champ.fill("31")
    champ.press("Enter")
    expect(vue.locator("#titre")).to_have_attribute("data-tours", "31")
    assert journal(page) == [["info", PRESENTEE]]


def test_le_clavier_dans_la_page_de_l_apercu(atelier):  # noqa: F811
    """Quand la page de l'aperçu a le clavier, les touches sont à elle, comme dans la fenêtre du programme. F5 la recharge,
    elle seule : l'éditeur reste, le programme simulé garde ses valeurs, et la page se présente de nouveau. Ctrl+S
    n'enregistre pas la vue — la page ne commande rien à l'éditeur, pas même cela — et le journal dit comment faire ;
    l'éditeur, une fois qu'il a le clavier, enregistre."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, MODELE, FICHIERS)
    regle(page, "vw-title", "Pas encore enregistré")
    vue = apercu(page)
    page.evaluate("() => { window.marque = 'la même page'; }")
    champ = vue.locator("#seuil input.fe-box")
    champ.fill("321")
    champ.press("Enter")
    expect(ligne(page, "seuil").locator("output")).to_have_text("321")
    # F5 : la page, et elle seule. La touche est tenue jusqu'à ce que la page soit revenue, puis relâchée : la page se
    # recharge dès l'appui, et un relâchement envoyé à une page qui s'en va reste parfois sans réponse du navigateur —
    # press("F5") attendait alors trente secondes une touche qui avait fait son effet (une fois sur soixante ici, la page
    # bien rechargée : docs/etat.md, « Ce que le travail a appris »).
    champ.focus()
    page.keyboard.down("F5")
    expect(page.locator(".vp-log li", has_text=PRESENTEE)).to_have_count(2)
    page.keyboard.up("F5")
    expect(vue.locator("#seuil input.fe-box")).to_have_value("321")
    assert page.evaluate("window.marque") == "la même page" and vue.title() == "Pas encore enregistré"
    assert journal(page) == [["info", PRESENTEE], ["info", "« seuil » ← 321"], ["info", PRESENTEE]]
    # Ctrl+S : rien n'est enregistré, et le journal dit pourquoi.
    vue.locator("#seuil input.fe-box").press("Control+s")
    expect(page.locator(".vp-log li")).to_have_count(4)
    assert journal(page)[3] == ["info", "Ctrl+S : le clavier est à la page de l'aperçu. Pour enregistrer la vue, cliquez d'abord dans l'éditeur, ou passez par son bouton « Enregistrer »."]
    assert page.locator(".tab.active .dot-dirty").count() == 1 and sur_le_disque(d) == MODELE
    # L'éditeur a le clavier : il enregistre.
    page.locator(".vp-side h2").click()
    enregistre(page)
    assert sur_le_disque(d)["window"]["title"] == "Pas encore enregistré"


# --- les menus, l'aide ------------------------------------------------------------------------------------------------------------

def test_l_apercu_dans_les_menus(atelier):  # noqa: F811
    """« Aperçu de la vue web, sans compiler », au menu « Exécution », mène au sous-onglet depuis n'importe quel autre ; une
    fois dessus, il relance l'aperçu. Le menu « Affichage » le range avec les autres sous-onglets. L'entrée ne sert pas
    quand l'onglet montré n'est pas celui d'une vue."""
    srv, page, _ = atelier
    lire = lambda: page.locator('.menu.bar [data-key="m-preview"]').evaluate("(e) => [e.textContent.trim(), e.disabled]")  # noqa: E731
    page.locator('.menu-top[data-menu="execution"]').click()
    assert lire() == ["Aperçu de la vue web, sans compiler", True]                                     # l'onglet d'un VI
    page.keyboard.press("Escape")
    dessine_dans(srv, page, MODELE, FICHIERS)
    page.locator('.menu-top[data-menu="execution"]').click()
    assert lire() == ["Aperçu de la vue web, sans compiler", False]
    page.locator('.menu.bar [data-key="m-preview"]').click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Aperçu")
    vue = cadre(page)
    assert vue.title() == "Compteur dessiné"
    # Une seconde fois : il repart.
    vue.evaluate("console.warn('avant')")
    expect(page.locator(".vp-log li")).to_have_count(2)
    relance(page, lambda: par_le_menu(page, "m-preview", "execution"))
    assert journal(page) == [["info", PRESENTEE]]
    # « Affichage ».
    page.locator('.menu-top[data-menu="affichage"]').click()
    assert page.locator('.menu.bar [data-key^="m-view-pane-"]').evaluate_all("(l) => l.map((e) => [e.textContent.trim(), e.getAttribute('aria-checked')])") == [
        ["Dessin", "false"], ["Style", "false"], ["Script", "false"], ["Aperçu", "true"]]
    page.locator('.menu.bar [data-key="m-view-pane-0"]').click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Dessin")
    expect(page.locator('[data-key="vp-frame"]')).to_have_count(0)                                    # la page s'en va avec le sous-onglet


def test_l_aide_dit_ce_que_joue_l_apercu(atelier):  # noqa: F811
    """Le sujet « Vue web » de l'aide dit ce qu'est l'aperçu : la vraie page devant un programme simulé, ce qu'on y règle et
    ce qu'on y lit, ce qui le relance, sa fenêtre, ce qu'il ne joue pas, à qui va le clavier, et ce que devient un script
    qui ne rend pas la main. Le bouton d'aide de la barre de l'onglet y mène, depuis l'aperçu comme depuis le dessin."""
    srv, page, _ = atelier
    dessine_dans(srv, page, MODELE, FICHIERS)
    apercu(page)
    page.locator('.vd-bar .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    expect(aide.locator(".help-title")).to_have_text("Vue web")
    for texte in ("« Dessin », « Style », « Script », « Aperçu »", "la vue jouée sans compiler", "un programme simulé lui répond", "« Les indicateurs varient »",
                  "ce qu'elle a à redire", "« Relancer », « Finir le diagramme »", "La commande d'arrêt de la vue, réglée à vrai par la page, le finit aussi",
                  "l'enregistrer ne relance rien", "La fenêtre de l'aperçu", "« Y revenir »", "Ce que l'aperçu ne joue pas", "Ni les boîtes de dialogue du diagramme",
                  "Le clavier dans l'aperçu", "F5 et Ctrl+R ne rechargent qu'elle", "Ctrl+S, tapé dans la page, n'enregistre pas", "« Aperçu » la joue sans compiler",
                  "regardez-le dans « Aperçu »", "Un script qui ne rend pas la main", "fige la page de l'aperçu et elle seule", "Le journal dit qu'elle ne répond plus"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Aperçu")
