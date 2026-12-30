"""La fenêtre de bureau d'une vue dessinée, dans l'éditeur (après la 0.62). La fiche de la vue choisit la fenêtre du
programme — celle du navigateur, ou une fenêtre de bureau, que le programme dessine lui-même — et règle ce qui n'appartient
qu'à la seconde : la croix inactive, la taille fixe, la fenêtre qui ne se déplace pas, le premier plan. Elle dit ce
qu'une fenêtre de bureau ne montre pas de la vue — sa feuille de style, son script, ses blocs de HTML, les images qu'elle
ne lit pas —, comme l'onglet « Erreurs » et les fiches de ces éléments ; le canevas n'applique alors plus la feuille de
style, et l'aperçu ne charge ni la feuille ni le script. Une page écrite à la main ne va pas dans une fenêtre de bureau.
F5 enregistre la vue et lance le programme : sa fenêtre de bureau s'ouvre, sans navigateur. L'aide ; l'exemple
DemoVueBureau.

Ce que le cœur lit, génère et compile, et le programme lui-même, à l'écran : tests/test_vue_bureau.py ; sous Windows,
tests/test_windows.py.

    python3 -m pytest tests/test_ui_vue_bureau.py
"""
import json
import os
import re
import time

from playwright.sync_api import expect

from harness import ROOT
from test_ui import browser  # noqa: F401
from test_ui_vue_apercu import apercu, relance
from test_ui_vue_dessinee import ARBRE, canevas, choisit, choix_de, dessine_dans, enregistre, fiche, fiche_lue, ouvre_la_vue, pourquoi, regle, sur_le_disque, verifie_le_projet
from test_ui_vue_style import montre as sous_onglet
from test_ui_vue_web import atelier  # noqa: F401
from test_vue_bureau import a_l_ecran, ecran, poste  # noqa: F401 (ecran, poste : l'écran virtuel et le cache du poste, pris par leur nom)

VUE = {"format": 2, "window": {"title": "Banc", "w": 640, "h": 480, "stop": "arrêter"}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc", "size": 18},
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 60},
    {"id": "tours", "kind": "field", "var": "tours", "x": 300, "y": 60},
    {"id": "arret", "kind": "button", "var": "arrêter", "x": 20, "y": 140, "text": "Arrêter"},
]}
# Ce qui ne vit que dans un navigateur : la feuille de style et le script de la vue, un bloc de HTML, une image vectorielle.
STYLE = "#titre .fd-text { color: rgb(0, 0, 255); }\n"
SCRIPT = "window.perso = true;\n"
PLAN = "<svg xmlns='http://www.w3.org/2000/svg' width='20' height='20'><rect width='20' height='20'/></svg>"
HABILLEE = {**VUE, "items": VUE["items"] + [{"id": "bloc", "kind": "html", "x": 20, "y": 220, "w": 200, "h": 60, "html": "<b>Note</b>"},
                                            {"id": "plan", "kind": "image", "x": 300, "y": 220, "w": 40, "h": 40, "src": "plan.svg"}]}
OPTIONS = ("vw-closable", "vw-resizable", "vw-movable", "vw-top")
NOTE = ("Elle dessine les éléments de la vue aux mêmes mesures et aux mêmes couleurs. Ce qui ne vit que dans un navigateur n'y est pas : la feuille de style et le script de la vue, "
        "les blocs HTML, les images qui ne sont ni PNG, ni BMP, ni JPEG.")


def couleur_du_titre(page):
    """La couleur du titre, sur le canevas : celle de l'encre, ou celle que la feuille de style de la vue lui donne."""
    return page.evaluate("getComputedStyle(%s.querySelector('.vd-sheet .vue-item[data-key=\"titre\"] .fd-text')).color" % ARBRE)


def erreurs_dites(page):
    """L'onglet « Erreurs », lu en une fois : [gravité, message]."""
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    return page.locator(".diag").evaluate_all("(l) => l.map((e) => [e.classList.contains('error') ? 'erreur' : 'avertissement', e.querySelector('.diag-msg').textContent])")


def reprise_au_menu(page):
    """« Reprendre la page à la main… », au menu « Édition » : vrai si l'entrée est active. Le menu est refermé."""
    page.locator('.menu-top[data-menu="edition"]').click()
    expect(page.locator(".menu.bar")).to_be_visible()
    active = page.locator('.menu.bar [data-key="m-view-take"]').evaluate("(e) => !e.disabled")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    return active


def test_la_fiche_de_la_vue_choisit_la_fenetre(atelier):  # noqa: F811
    """« Fenêtre », dans la fiche de la vue : « Du navigateur » d'office, ou « De bureau ». Une fenêtre de bureau a quatre
    réglages de plus, qui ne se voient qu'avec elle : la croix, la taille, le déplacement, le premier plan. L'étiquette du
    canevas le dit. Une fenêtre de bureau n'a pas de page : « Reprendre la page à la main » ne se propose plus, ni dans la
    fiche ni au menu « Édition ». Le modèle ne garde que ce qui s'écarte de l'ordinaire ; revenir à la fenêtre du navigateur
    garde les réglages de l'autre, qu'on retrouve en y revenant. Le projet se vérifie sans remarque."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    assert fiche_lue(page, "vw-kind") == [""] and choix_de(page, "vw-kind") == ["Du navigateur", "De bureau"]
    assert [fiche(page, cle).count() for cle in OPTIONS + ("vw-desktop",)] == [0, 0, 0, 0, 0] and reprise_au_menu(page)
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 640 × 480")
    regle(page, "vw-kind", "desktop")
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 640 × 480, de bureau")
    expect(fiche(page, "vw-desktop")).to_have_text("Elle montre toute la vue")
    assert pourquoi(page, "vw-desktop") == NOTE
    assert "warn" not in fiche(page, "vw-desktop").get_attribute("class") and fiche_lue(page, "vw-kind", *OPTIONS) == ["desktop", "", "", "", ""]
    assert [choix_de(page, cle) for cle in OPTIONS] == [
        ["Ferme la fenêtre", "Inactive en marche"], ["Réglable", "Fixe"], ["Libre", "Fixe"], ["Comme les autres", "Toujours devant"]]
    # Les réglages d'une fenêtre ordinaire restent là, et la reprise de la page à la main n'a plus lieu d'être.
    assert fiche_lue(page, "vw-title", "vw-w", "vw-h", "vw-start", "vw-fit", "vw-theme", "vw-end", "vw-stop") == ["Banc", "640", "480", "", "", "", "", "arreter"]
    assert fiche(page, "vw-take").count() == 0 and fiche(page, "vw-icon").inner_text() == "Icône de la fenêtre : aucune"
    assert pourquoi(page, "vw-icon") == "Rangez dans ce dossier un fichier nommé favicon.ico."
    assert not reprise_au_menu(page)
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"title": "Banc", "w": 640, "h": 480, "stop": "arrêter", "kind": "desktop"}
    for cle in OPTIONS:
        regle(page, cle, "x")
        expect(fiche(page, cle)).to_have_value("x")
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"title": "Banc", "w": 640, "h": 480, "stop": "arrêter", "kind": "desktop", "closable": False, "resizable": False, "movable": False, "top": True}
    assert verifie_le_projet(srv) == []
    # Une croix qui ferme de nouveau : la clé s'en va.
    regle(page, "vw-closable", "")
    expect(fiche(page, "vw-closable")).to_have_value("")
    # La fenêtre du navigateur : les réglages de l'autre ne se voient plus, et sont gardés.
    regle(page, "vw-kind", "")
    expect(fiche(page, "vw-desktop")).to_have_count(0)
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 640 × 480")
    assert [fiche(page, cle).count() for cle in OPTIONS] == [0, 0, 0, 0] and fiche(page, "vw-take").count() == 1 and reprise_au_menu(page)
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"title": "Banc", "w": 640, "h": 480, "stop": "arrêter", "resizable": False, "movable": False, "top": True}
    regle(page, "vw-kind", "desktop")
    expect(fiche(page, "vw-resizable")).to_have_value("x")
    assert fiche_lue(page, *OPTIONS) == ["", "x", "x", "x"] and verifie_le_projet(srv) == []


def test_ce_qu_une_fenetre_de_bureau_ne_montre_pas(atelier):  # noqa: F811
    """Une vue qui a sa feuille de style, son script, un bloc de HTML et une image vectorielle. Tant que sa fenêtre est
    celle du navigateur, le canevas applique la feuille. Avec une fenêtre de bureau : la fiche de la vue nomme ce qui n'y
    sera pas, en avertissement ; l'onglet « Erreurs » aussi, avant tout enregistrement ; le canevas n'applique plus la
    feuille ; les sous-onglets « Style » et « Script » disent qu'ils sont sans effet ; les fiches du bloc et de l'image
    préviennent. Rien n'est perdu : revenir à la fenêtre du navigateur rend tout."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, HABILLEE, {"perso.css": STYLE, "perso.js": SCRIPT, "plan.svg": PLAN, "favicon.ico": b"\0\0\1\0"})
    expect(page.locator(".vd-tabs .tb", has_text=re.compile("^Style$"))).to_have_attribute("title", "perso.css : la feuille de style de la vue, que la page charge une fois ses éléments dessinés")
    page.wait_for_function("getComputedStyle(%s.querySelector('.vd-sheet .vue-item[data-key=\"titre\"] .fd-text')).color === 'rgb(0, 0, 255)'" % ARBRE)
    assert erreurs_dites(page) == [] and fiche(page, "vw-icon").inner_text() == "Icône de la fenêtre : favicon.ico"
    regle(page, "vw-kind", "desktop")
    expect(fiche(page, "vw-desktop")).to_have_text("Sans perso.css, perso.js, un bloc HTML, plan.svg")
    assert pourquoi(page, "vw-desktop") == NOTE
    assert "warn" in fiche(page, "vw-desktop").get_attribute("class")
    page.wait_for_function("getComputedStyle(%s.querySelector('.vd-sheet .vue-item[data-key=\"titre\"] .fd-text')).color !== 'rgb(0, 0, 255)'" % ARBRE)
    assert couleur_du_titre(page) == "rgb(24, 34, 46)"                                     # l'encre du thème clair (--ink)
    expect(page.locator(".diag")).to_have_count(4)
    vue_ = "La vue web « principale » : "
    assert erreurs_dites(page) == [
        ["avertissement", "ihm/principale/perso.css : la fenêtre de bureau n'a pas de navigateur, cette feuille de style ne s'y applique pas."],
        ["avertissement", "ihm/principale/perso.js : la fenêtre de bureau n'a pas de navigateur, ce script ne s'y exécute pas."],
        ["avertissement", vue_ + "le bloc de HTML « bloc » ne se dessine pas dans une fenêtre de bureau, qui n'a pas de navigateur. Un cadre vide tient sa place."],
        ["avertissement", vue_ + "l'image « plan » (« plan.svg ») ne se dessine pas dans une fenêtre de bureau, qui lit les images PNG, BMP et JPEG. Un cadre vide tient sa place."]]
    assert "kind" not in sur_le_disque(d)["window"]                                        # rien n'est encore enregistré
    # Les sous-onglets : leur infobulle, et ce qui s'écrit au-dessus du texte ; pourquoi, derrière le « ? ».
    sans_effet = {"Style": "perso.css : la feuille de style de la vue, sans effet dans une fenêtre de bureau", "Script": "perso.js : le script de la vue, sans effet dans une fenêtre de bureau",
                  "Aperçu": "La vue, jouée ici sans compiler, dans un navigateur : la fenêtre de bureau la dessine aux mêmes mesures ; un programme simulé lui répond"}
    for nom, bulle in sans_effet.items():
        expect(page.locator(".vd-tabs .tb", has_text=re.compile(f"^{nom}$"))).to_have_attribute("title", bulle)
    dit = page.locator('[data-key="vd-text-kind"]')
    sous_onglet(page, "Style")
    expect(dit).to_have_text("Sans effet dans une fenêtre de bureau")
    expect(page.locator(".vd-code .fp-head .ask")).to_have_attribute("title", "La vue a une fenêtre de bureau, sans navigateur : cette feuille de style ne s'y applique pas, et le canevas ne "
                                                                     "l'applique plus. Elle resservira si la vue reprend la fenêtre du navigateur.")
    sous_onglet(page, "Script")
    expect(dit).to_have_text("Sans effet dans une fenêtre de bureau")
    expect(page.locator(".vd-code .fp-head .ask")).to_have_attribute("title", "La vue a une fenêtre de bureau, sans navigateur : ce script ne s'y exécute pas. Il resservira si la vue reprend la "
                                                                     "fenêtre du navigateur.")
    sous_onglet(page, "Dessin")
    # Les fiches du bloc et de l'image.
    choisit(page, "bloc")
    expect(fiche(page, "vi-desktop")).to_have_text("Un cadre vide dans la fenêtre de bureau")
    assert pourquoi(page, "vi-desktop") == "Elle n'a pas de navigateur : ce bloc n'y est pas dessiné."
    choisit(page, "plan")
    expect(fiche(page, "vi-id")).to_have_value("plan")
    expect(fiche(page, "vi-desktop")).to_have_text("Un cadre vide dans la fenêtre de bureau")
    assert pourquoi(page, "vi-desktop") == "Elle lit les images PNG, BMP et JPEG : celle-ci n'y est pas dessinée."
    choisit(page, "gain")
    assert fiche(page, "vi-desktop").count() == 0
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("Vue web")
    enregistre(page)
    assert sur_le_disque(d)["window"]["kind"] == "desktop" and [gravite for gravite, _ in verifie_le_projet(srv)] == ["warning"] * 4
    # Retour à la fenêtre du navigateur : la feuille s'applique de nouveau, plus rien n'est dit.
    regle(page, "vw-kind", "")
    page.wait_for_function("getComputedStyle(%s.querySelector('.vd-sheet .vue-item[data-key=\"titre\"] .fd-text')).color === 'rgb(0, 0, 255)'" % ARBRE)
    expect(page.locator(".diag")).to_have_count(0)
    choisit(page, "bloc")
    assert fiche(page, "vi-desktop").count() == 0


def test_une_fenetre_de_bureau_prend_tout_ce_qu_on_pose(atelier):  # noqa: F811
    """Un panneau et sa glissière, des onglets, une barre de menus, des lettres et un état réglés : la fenêtre de bureau les
    dessine comme celle du navigateur. Avec « De bureau », la fiche de la vue et l'onglet « Erreurs » ne parlent donc que du
    bloc de HTML qui est là aussi ; avec « Du navigateur », ils ne disent rien."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {**VUE, "format": 6, "items": [
        {"id": "titre", "kind": "label", "x": 20, "y": 40, "text": "Banc", "size": 18, "bold": True, "italic": True},
        {"id": "boite", "kind": "panel", "x": 20, "y": 80, "w": 280, "h": 160, "text": "Réglages"},
        {"id": "gain", "kind": "slider", "var": "gain", "in": "boite", "x": 10, "y": 10, "size": 16},
        {"id": "classeur", "kind": "tabs", "x": 320, "y": 80, "w": 280, "h": 160, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
        {"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 640, "h": 30, "dock": "top", "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir"}]}]},
        {"id": "bloc", "kind": "html", "x": 320, "y": 260, "w": 200, "h": 60, "html": "<b>Note</b>"},
        {"id": "arret", "kind": "button", "var": "arrêter", "x": 20, "y": 260, "text": "Arrêter", "dimmed": True}]})
    assert erreurs_dites(page) == [] and fiche(page, "vw-desktop").count() == 0
    regle(page, "vw-kind", "desktop")
    expect(fiche(page, "vw-desktop")).to_have_text("Sans un bloc HTML")
    expect(page.locator(".diag")).to_have_count(1)
    assert erreurs_dites(page) == [["avertissement", "La vue web « principale » : le bloc de HTML « bloc » ne se dessine pas dans une fenêtre de bureau, qui n'a pas de navigateur. Un cadre vide "
                                    "tient sa place."]]
    regle(page, "vw-kind", "")
    expect(page.locator(".diag")).to_have_count(0)
    expect(fiche(page, "vw-desktop")).to_have_count(0)


def test_ce_qu_elle_ne_dessinerait_pas_encore(atelier):  # noqa: F811
    """Un tableur, un arbre : la fenêtre de bureau les dessine, et l'éditeur n'en dit rien. Une forme que le designer apprend
    avant elle y est remplacée par un champ de texte : l'éditeur la connaît par une petite liste, l'envers de celle du cœur.
    Elle est vide aujourd'hui ; l'essai y remet ces deux-là, qui y ont été. La fiche de la vue les compte alors, celle de
    l'élément le dit ; avec la fenêtre du navigateur, plus rien n'est dit."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {**VUE, "format": 8, "window": {**VUE["window"], "kind": "desktop"}, "items": VUE["items"] + [
        {"id": "devis", "kind": "table", "x": 20, "y": 200, "w": 160, "h": 120}, {"id": "tarif", "kind": "table", "x": 200, "y": 200, "w": 160, "h": 120},
        {"id": "choix", "kind": "tree", "x": 380, "y": 200, "w": 160, "h": 120, "nodes": [{"id": "un", "title": "Un"}]}]})
    expect(fiche(page, "vw-desktop")).to_have_text("Elle montre toute la vue")
    assert "warn" not in (fiche(page, "vw-desktop").get_attribute("class") or "")
    expect(page.locator(".diag", has_text="n'est lié à aucune variable")).to_have_count(3)
    expect(page.locator(".diag", has_text="fenêtre de bureau")).to_have_count(0)
    choisit(page, "devis")
    expect(fiche(page, "vi-desktop")).to_have_count(0)

    def avant(route):
        r = route.fetch()
        texte = r.text()
        assert texte.count("const DESKTOP_LATER = {};") == 1
        route.fulfill(response=r, body=texte.replace("const DESKTOP_LATER = {};", "const DESKTOP_LATER = { table: 'tableur', tree: 'arbre' };"))

    page.route("**/js/designer.js*", avant)
    page.reload()
    page.wait_for_selector(".tab.active")
    ouvre_la_vue(page, "Compteur")
    expect(fiche(page, "vw-desktop")).to_have_text("Un champ de texte pour 2 tableurs, un arbre")
    assert "warn" in fiche(page, "vw-desktop").get_attribute("class") and pourquoi(page, "vw-desktop") == NOTE + " Un champ de texte y remplace ce qu'elle ne dessine pas encore."
    for nom, dit in (("devis", "un tableur"), ("choix", "un arbre")):
        choisit(page, nom)
        expect(fiche(page, "vi-id")).to_have_value(nom)
        expect(fiche(page, "vi-desktop")).to_have_text("Un champ de texte dans la fenêtre de bureau")
        assert pourquoi(page, "vi-desktop") == f"Elle ne dessine pas encore {dit}."
    choisit(page, "gain")
    expect(fiche(page, "vi-desktop")).to_have_count(0)
    page.keyboard.press("Escape")
    regle(page, "vw-kind", "")
    choisit(page, "devis")
    expect(fiche(page, "vi-desktop")).to_have_count(0)

    def liste(chemin, motif, mot):
        with open(os.path.join(ROOT, *chemin.split("/")), encoding="utf-8") as f:
            return set(re.findall(mot, re.search(motif, f.read(), re.S).group(1)))

    with open(os.path.join(ROOT, "resources", "ihm.elements.json"), encoding="utf-8") as f:
        formes = set(json.load(f)["forms"])
    dessinees = liste("src/view.cpp", r"kDesktopKinds\[\] = \{(.*?)\};", r'"([\w-]+)"')
    assert liste("web/js/designer.js", r"const DESKTOP_LATER = \{(.*?)\};", r"(\w+): '") == formes - dessinees


A_LA_MAIN = {"format": 1, "page": "index.html", "window": {"w": 640, "h": 480, "kind": "desktop", "closable": False}}
PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>Banc</title></head>
<body><p id="p">…</p><script src="filaire.js"></script></body></html>
"""


def test_une_page_ecrite_a_la_main_n_a_pas_de_fenetre_de_bureau(atelier):  # noqa: F811
    """Une fenêtre de bureau dessine les éléments de la vue : une page écrite à la main ne s'y montre pas. La fiche le dit,
    sans proposer les réglages de la fenêtre de bureau, et l'onglet « Erreurs » en fait une erreur : le projet ne se
    compile pas ainsi. Choisir la fenêtre du navigateur la lève."""
    srv, page, _ = atelier
    dessine_dans(srv, page, A_LA_MAIN, {"index.html": PAGE})
    assert fiche_lue(page, "vw-mode", "vw-kind") == ["hand", "desktop"] and [fiche(page, cle).count() for cle in OPTIONS] == [0, 0, 0, 0]
    expect(fiche(page, "vw-desktop")).to_have_text("Elle ne montre pas index.html")
    assert pourquoi(page, "vw-desktop") == ("Une fenêtre de bureau dessine les éléments de la vue : la page écrite à la main ne s'y montre pas, et le projet ne se compile pas ainsi. "
                                            "Choisissez la fenêtre du navigateur, ou « Dessinée ici ».")
    assert "warn" in fiche(page, "vw-desktop").get_attribute("class")
    expect(page.locator(".diag.error")).to_have_count(1)
    assert erreurs_dites(page) == [["erreur", "La vue web « principale » demande une fenêtre de bureau, que le programme dessine lui-même d'après les éléments de la vue : sa page écrite à la "
                                    "main, « index.html », ne s'y montre pas. Choisissez la fenêtre du navigateur dans la fiche de la vue, ou dessinez la vue."]]
    regle(page, "vw-kind", "")
    expect(fiche(page, "vw-desktop")).to_have_count(0)
    expect(page.locator(".diag")).to_have_count(0)


def test_l_apercu_d_une_vue_a_fenetre_de_bureau(atelier):  # noqa: F811
    """L'aperçu reste joué dans un navigateur, aux mesures de la vue. Pour une fenêtre de bureau, il ne charge ni la
    feuille de style ni le script de la vue, qu'elle ne lira pas ; il les charge de nouveau quand la vue reprend la
    fenêtre du navigateur."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {**VUE, "window": {**VUE["window"], "kind": "desktop"}}, {"perso.css": STYLE, "perso.js": SCRIPT})
    lu = "() => [getComputedStyle(document.querySelector('#titre .fd-text')).color === 'rgb(0, 0, 255)', window.perso === true, document.querySelectorAll('.vue-item').length]"
    vue_ = apercu(page)
    assert vue_.evaluate(lu) == [False, False, 4]
    vue_ = relance(page, lambda: regle(page, "vw-kind", ""))
    vue_.wait_for_function("window.perso === true")
    assert vue_.evaluate(lu) == [True, True, 4]


@a_l_ecran
def test_f5_ouvre_la_fenetre_de_bureau(browser, poste, ecran, tmp_path, monkeypatch):  # noqa: F811
    """F5, depuis l'onglet de la vue : le choix « De bureau », pas encore enregistré, l'est ; le programme est compilé et
    lancé, et sa fenêtre de bureau s'ouvre à l'écran — au titre et à la taille de la vue, sans navigateur : il n'écrit
    pas d'adresse. Ce que le diagramme écrit à sa fin arrive dans la console de l'éditeur."""
    from harness import Server
    from test_ui import FENETRE
    scenario = tmp_path / "scenario.txt"
    scenario.write_text(f"voir:tours~1\nattendre:200\netat:{tmp_path}/ouverte.json\nclic:arret\nvoir:#fin=1\nfermer\n", encoding="utf-8")
    for cle, valeur in {**poste.env, **ecran, "FILAIRE_BUREAU_SCRIPT": "@" + str(scenario)}.items():
        monkeypatch.setenv(cle, valeur)
    with Server() as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        d = dessine_dans(srv, page, VUE)
        regle(page, "vw-kind", "desktop")
        expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 640 × 480, de bureau")
        assert "kind" not in sur_le_disque(d)["window"]
        page.keyboard.press("F5")
        sortie = page.locator("#console-out")
        expect(sortie).to_contain_text("Programme terminé (code 0)", timeout=180000)
        dit = sortie.inner_text()
        assert sur_le_disque(d)["window"]["kind"] == "desktop" and re.search(r"^tours = \d+$", dit, re.M) and "IHM : http" not in dit, dit
        limite = time.time() + 10
        while not os.path.exists(tmp_path / "ouverte.json") and time.time() < limite:
            time.sleep(0.05)
        with open(tmp_path / "ouverte.json", encoding="utf-8") as f:
            ouverte = json.load(f)
        assert (ouverte["title"], ouverte["window"]["w"], ouverte["window"]["h"], ouverte["ended"]) == ("Banc", 640, 480, False)
        page.close()
        assert not problemes, f"erreurs dans la console du navigateur : {problemes}"


def test_l_aide_parle_de_la_fenetre_de_bureau(atelier):  # noqa: F811
    """Le sujet « Vue web » de l'aide dit ce qu'est une fenêtre de bureau, où on la choisit, ce qu'elle ne montre pas,
    qu'elle dessine comme la page les cadrans et les interrupteurs, le tableur et l'arbre, l'état et l'apparence d'un
    élément, les panneaux, les onglets et les menus, ses réglages, son icône, et comment elle se compile."""
    srv, page, _ = atelier
    dessine_dans(srv, page, VUE)
    page.locator('#inspector .insp-title-line .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-title")).to_have_text("Vue web")
    for texte in ("Une vue dessinée peut aussi avoir une fenêtre de bureau", "« Fenêtre », dans la fiche de la vue", "une application de bureau, qui ne demande ni navigateur ni serveur local",
                  "« Reprendre la page à la main… » ne se propose pas tant que la fenêtre est de bureau",
                  "Ce qu'une fenêtre de bureau ne montre pas", "un cadre vide tient leur place", "elle lit les PNG, les BMP et les JPEG",
                  "Les cadrans et les interrupteurs dans une fenêtre de bureau", "elle dessine toutes les formes du designer comme la page les dessine",
                  "une barre ou une glissière debout, les graduations, le repère, les zones de couleur", "l'onglet « Erreurs » le dirait alors, élément par élément",
                  "Le tableur et l'arbre dans une fenêtre de bureau", "échangent les mêmes cases avec un tableur du bureau", "un appui choisit et un glissement fait défiler",
                  "L'état et l'apparence dans une fenêtre de bureau", "par son nom de famille", "la fenêtre la penche ou l'épaissit",
                  "Les panneaux, les onglets et les menus dans une fenêtre de bureau", "une barre de menus au bord que vous voulez", "ce n'est pas le menu de Windows",
                  "Les réglages d'une fenêtre de bureau",
                  "« Croix » : inactive tant que le diagramme tourne", "la fenêtre reste où elle s'ouvre (sous Windows)", "favicon.ico", "Compiler une fenêtre de bureau",
                  "avec MinGW-w64 (g++ ou clang++) ; pas avec MSVC", "SDL3 et Dear ImGui", "<programme>.licences.txt", "« kind » : « desktop » pour une fenêtre de bureau",
                  "« DemoVueBureau » : le banc dans une fenêtre de bureau, avec son icône, un interrupteur et une barre"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    assert "`" not in aide.locator(".help-body").inner_text()
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)


def test_l_exemple_dans_l_editeur(atelier):  # noqa: F811
    """L'exemple DemoVueBureau, tel qu'un workspace neuf le reçoit : sa ligne « Vue web » ouvre le canevas, dont l'étiquette
    dit la fenêtre de bureau ; chaque élément y est à la place de son modèle. La fiche de la vue dit « De bureau », nomme
    l'icône de la fenêtre, et n'a rien à signaler : la vue n'a ni feuille de style, ni script, ni bloc de HTML. Ses quatre
    réglages sont ceux d'une fenêtre ordinaire. Rien n'y est à redire, et le parcourir ne modifie rien."""
    srv, page, _ = atelier
    ouvre_la_vue(page, "DemoVueBureau")
    lu = sur_le_disque(os.path.join(srv.workspace, "DemoVueBureau"))
    assert lu["format"] == 2 and lu["window"]["kind"] == "desktop" and sorted(os.listdir(os.path.join(srv.workspace, "DemoVueBureau", "ihm", "principale"))) == ["favicon.ico", "vue.ihm.json"]
    vu = canevas(page)
    assert {cle: place[:2] for cle, place in vu["places"].items()} == {e["id"]: [e["x"], e["y"]] for e in lu["items"]} and list(vu["places"]) == [e["id"] for e in lu["items"]]
    assert not vu["modifie"] and page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    assert page.evaluate("() => { const f = document.querySelector('.vd-window'); return [f.offsetWidth, f.offsetHeight, document.querySelector('.vd-tag').textContent]; }") == [
        840, 550, "Fenêtre du programme, 840 × 550, à l'échelle, de bureau"]
    assert fiche_lue(page, "vw-title", "vw-kind", "vw-count", *OPTIONS) == ["Banc de mesure", "desktop", "16 éléments, 13 liés", "", "", "", ""]
    expect(fiche(page, "vw-desktop")).to_have_text("Elle montre toute la vue")
    assert "warn" not in (fiche(page, "vw-desktop").get_attribute("class") or "")
    expect(fiche(page, "vw-icon")).to_have_text("Icône de la fenêtre : favicon.ico")
    assert verifie_le_projet(srv, "DemoVueBureau") == []
    assert erreurs_dites(page) == []
