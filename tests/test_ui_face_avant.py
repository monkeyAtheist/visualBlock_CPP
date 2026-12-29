"""La face-avant d'un VI dans l'éditeur (0.59) : le commutateur « Diagramme | Face-avant » de la rangée des onglets, Ctrl+E,
l'icône de l'explorateur ; une commande par entrée et un indicateur par sortie, placés d'office ; « Exécuter ce VI »,
les valeurs en direct, « Arrêter », « En continu » ; le mode « Modifier » (choisir, déplacer, redimensionner, régler,
décors, variables locales) ; les six actions mécaniques d'un bouton ; les valeurs initiales ; ce qui ne s'exécute pas
seul ; l'aide.

    python3 -m pytest tests/test_ui_face_avant.py
"""
import json
import os
import re

from playwright.sync_api import expect

from test_core import node, wire
from test_face_avant import MORT, TYPES, boucle, projet
from test_ui import activate, app, box_of, browser, open_vi, saved_vi, unfold  # noqa: F401
from test_ui_classes import ouvre_membre
from test_ui_structures import save
from test_variables import rd, var, wr


def item(page, vid):
    return page.locator(f'.face-item[data-key="v:{vid}"]')


def lu(page, vid):
    """Ce qu'un indicateur montre."""
    return item(page, vid).locator("output").first.inner_text()


def face(page):
    """Passe à la face-avant du VI affiché (Ctrl+E), s'il n'y est pas."""
    if not page.locator("#face").is_visible():
        page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_visible()
    expect(page.locator(".tab.active .tab-face")).to_have_text("face-avant")


def execute(page, etat="Terminé", delai=120000):
    page.locator("#face-run").click()
    try:
        expect(page.locator("#face-state")).to_have_text(re.compile("^(" + re.escape(etat) + "|Le VI contient des erreurs|Arrêté)$"), timeout=delai)
        expect(page.locator("#face-state")).to_have_text(etat, timeout=1)
    except AssertionError:
        raise AssertionError((page.locator("#face-state").inner_text(), page.locator("#console-out").inner_text()[-1500:])) from None


def modifier(page):
    page.locator("#face-edit").click()
    expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))


def utiliser(page):
    page.locator("#face-use").click()
    expect(page.locator(".face-sheet")).not_to_have_class(re.compile(r"\bediting\b"))


def choisit(page, vid):
    """En mode « Modifier », choisit un élément : sa fiche s'ouvre. La fiche se reconstruit un instant après le clic
    (inspector.js la diffère) : celle d'avant est marquée, et l'on attend qu'elle ait laissé la place — sans quoi, d'un
    élément au suivant, on lirait encore la fiche du premier."""
    b = box_of(item(page, vid))
    page.evaluate("() => { for (const e of document.querySelectorAll('#inspector > *')) e.dataset.avant = '1'; }")
    page.mouse.click(b["x"] + 4, b["y"] + 4)
    expect(item(page, vid)).to_have_class(re.compile(r"\bselected\b"))
    expect(page.locator("#inspector > [data-avant]")).to_have_count(0)
    expect(page.locator("#inspector .insp-kind")).to_have_text(re.compile("^(Commande|Indicateur) — "))
    expect(page.locator('#inspector [data-key="fa-label"]')).to_have_count(1)


def regle(page, cle, valeur):
    """Règle un champ de la fiche d'un élément : une liste, ou un texte validé par Entrée."""
    champ = page.locator(f'#inspector [data-key="fa-{cle}"]')
    if champ.evaluate("(e) => e.tagName") == "SELECT":
        champ.select_option(valeur)
    else:
        champ.fill(valeur)
        champ.press("Enter")
    page.wait_for_timeout(120)


def place(page, vid):
    b = box_of(item(page, vid))
    s = box_of(page.locator(".face-sheet"))
    return round(b["x"] - s["x"]), round(b["y"] - s["y"])


def ecrit(srv, page, nom, vis, vi="Main", **kw):
    """Écrit un projet dans le workspace, recharge l'éditeur, en fait le projet actif et ouvre un de ses VI."""
    projet(srv.workspace, vis, nom=nom, **kw)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != nom:
        activate(page, nom)
    open_vi(page, vi, project=nom)


def boutons():
    """Un VI qui compte les tours où « b » était vrai (n), jusqu'à « fin » : dix millisecondes par tour."""
    interieur = ([rd("rb", "b", 40, 40), node("inc", "num.inc", 40, 110), node("sel", "cmp.select", 220, 60), wr("wn", "n", 380, 64),
                  node("it", "num.inc", 40, 220), wr("wt", "tours", 220, 224), node("c", "const.i32", 40, 300, value=10), node("at", "time.wait", 220, 290),
                  rd("rf", "fin", 380, 300)],
                 [wire(1, ("L", "t1"), ("inc", "x")), wire(2, ("inc", "out"), ("sel", "t")), wire(3, ("rb", "out"), ("sel", "s")), wire(4, ("L", "t1"), ("sel", "f")),
                  wire(5, ("sel", "out"), ("L", "t1")), wire(6, ("sel", "out"), ("wn", "in")), wire(7, ("L", "i"), ("it", "x")), wire(8, ("it", "out"), ("wt", "in")),
                  wire(9, ("c", "out"), ("at", "ms")), wire(10, ("rf", "out"), ("L", "stop"))])
    L = {"id": "L", "type": "while", "x": 160, "y": 40, "w": 560, "h": 380, "tunnels": [{"id": "t1", "kind": "shift", "y": 80}],
         "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("b", "b", "bool", "in", False), var("fin", "fin", "bool", "in", False), var("n", "n", "i32", "out", 0), var("tours", "tours", "i32", "out", 0)]
    return [node("z", "const.i32", 40, 110, value=0), L], [wire(20, ("z", "out"), ("L", "t1"))], variables


# --- le commutateur, l'explorateur, la disposition d'office -------------------------------------------------------------------

def test_commutateur_et_disposition(app):
    """Chaque VI a sa face-avant, que l'on affiche à la place de son diagramme : par le commutateur de la rangée des
    onglets, par Ctrl+E, par l'icône de sa ligne dans l'explorateur ou son menu. L'onglet dit laquelle est montrée, et la
    session s'en souvient. Chaque entrée y a sa commande, à gauche, chaque sortie son indicateur, à droite, sans rien
    enregistrer : le VI garde son format."""
    srv, page = app
    open_vi(page, "Moyenne", project="Demo")
    expect(page.locator("#view-switch")).to_be_visible()
    expect(page.locator("#btn-diagram")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator("#face")).to_be_hidden()
    page.locator("#btn-face").click()
    expect(page.locator("#face")).to_be_visible()
    expect(page.locator("#canvas-wrap")).to_be_hidden()
    expect(page.locator("#btn-face")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".tab.active .tab-face")).to_have_text("face-avant")
    # Deux commandes à gauche, un indicateur à droite ; les commandes ont le trait épais, la couleur de leur type.
    assert page.locator(".face-item").count() == 3
    cles = page.locator(".face-item").evaluate_all("(els) => els.map((e) => e.dataset.key)")
    assert cles == ["v:n1", "v:n2", "v:n6"], cles
    assert place(page, "n1") == (40, 30) and place(page, "n2")[0] == 40 and place(page, "n2")[1] > 60 and place(page, "n6") == (340, 30)
    expect(item(page, "n1").locator(".fe")).to_have_class(re.compile(r"\bfe-control\b.*\bfs-field\b"))
    expect(item(page, "n6").locator(".fe")).to_have_class(re.compile(r"\bfe-indicator\b"))
    expect(item(page, "n1").locator(".fe-label")).to_have_text("a")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Face-avant du VI « Moyenne »")
    expect(page.locator('#inspector [data-key="face-count"]')).to_have_text("2 commandes, 1 indicateur.")
    # Ctrl+E : de l'une à l'autre.
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    expect(page.locator("#canvas-wrap")).to_be_visible()
    expect(page.locator(".tab.active .tab-face")).to_have_count(0)
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_visible()
    # L'explorateur : l'icône de la ligne d'un VI ouvre sa face-avant ; son menu aussi.
    ligne = page.locator('.tree-row.vi[data-project="Demo"][data-vi="Main"]').first
    ligne.hover()
    ligne.locator(".face-action").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    expect(page.locator("#face")).to_be_visible()
    expect(page.locator(".tab.active .tab-face")).to_have_count(1)
    page.locator("#btn-diagram").click()
    expect(page.locator("#face")).to_be_hidden()
    ligne.click(button="right")
    page.get_by_role("menuitem", name=re.compile("^Ouvrir sa face-avant")).click()
    expect(page.locator("#face")).to_be_visible()
    assert page.locator(".face-item").count() == 3
    # Chaque onglet garde sa face ; la session aussi.
    page.locator(".tab", has_text="Moyenne").click()
    expect(page.locator("#face")).to_be_visible()
    page.locator("#btn-diagram").click()
    page.wait_for_timeout(700)
    page.reload()
    page.wait_for_selector(".tab.active")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne")
    expect(page.locator("#face")).to_be_hidden()
    page.locator(".tab", has_text="Main").click()
    expect(page.locator("#face")).to_be_visible()
    expect(page.locator(".tab.active .tab-face")).to_have_count(1)
    # Rien n'a été enregistré : une face-avant d'office ne change pas le VI.
    assert "panel" not in saved_vi(srv, "Demo", "Moyenne") and "panel" not in saved_vi(srv, "Demo", "Main")
    # Une page (les types, les globales) n'a pas de face-avant : le commutateur disparaît.
    page.locator('.tree-row[data-project="Demo"]', has_text="Types").click()
    expect(page.locator("#view-switch")).to_be_hidden()
    expect(page.locator("#face")).to_be_hidden()


def test_executer_ce_vi(app):
    """« Exécuter ce VI » compile le VI et le lance seul, avec les valeurs de ses commandes ; ses indicateurs montrent ce
    qu'il a écrit ; la console, sa compilation et sa sortie. Ctrl+R fait de même. Ce qu'on a réglé reste pour la fois
    suivante ; « Revenir aux valeurs initiales » l'oublie."""
    srv, page = app
    open_vi(page, "Moyenne", project="Demo")
    face(page)
    expect(page.locator("#face-state")).to_have_text("")
    expect(page.locator("#face-stop")).to_be_disabled()
    a = item(page, "n1").locator("input.fe-box")
    b = item(page, "n2").locator("input.fe-box")
    assert a.input_value() == "0" and lu(page, "n6") == "0"
    a.fill("3")
    a.press("Enter")
    b.fill("4,5")                      # la virgule se lit comme un point
    b.press("Tab")
    execute(page)
    assert lu(page, "n6") == "3.75"
    expect(page.locator("#console-out")).to_contain_text("Exécution de face_Moyenne --filaire-face=build/face/face_Moyenne")
    expect(page.locator("#console-out")).to_contain_text("moyenne = 3.75")
    expect(page.locator("#face-run")).to_be_enabled()
    # Les valeurs restent, et Ctrl+R relance.
    assert a.input_value() == "3" and b.input_value() == "4.5"
    b.fill("-1")
    b.press("Enter")
    page.locator(".face-sheet").click(position={"x": 700, "y": 300})
    page.keyboard.press("Control+r")
    expect(page.locator("#console-out")).to_contain_text("moyenne = 1", timeout=60000)
    expect(page.locator("#face-state")).to_have_text("Terminé")
    assert lu(page, "n6") == "1"
    expect(page.locator("#console-out")).to_contain_text("Déjà compilé")
    # Une saisie qui n'est pas un nombre : le champ la signale et la commande garde sa valeur ; Échap la lui rend.
    a.fill("abc")
    a.press("Enter")
    expect(a).to_have_class(re.compile(r"\binvalid\b"))
    a.press("Escape")
    assert a.input_value() == "3"
    expect(a).not_to_have_class(re.compile(r"\binvalid\b"))
    # Les valeurs initiales : celles du VI.
    page.locator("#face-defaults").click()
    page.get_by_role("menuitem", name="Revenir aux valeurs initiales").click()
    assert a.input_value() == "0" and b.input_value() == "0"
    # Le diagramme n'a pas changé d'état : F5 exécute toujours le projet.
    page.keyboard.press("Control+e")
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text("moyenne = 9.75", timeout=60000)
    expect(page.locator("#console-out")).to_contain_text("Exécution de Demo")


def test_banc_en_direct(app):
    """L'exemple DemoFaceAvant : « Banc » tourne jusqu'à « Arrêter ». Pendant qu'il tourne, la glissière, la liste de
    l'unité et l'interrupteur agissent aussitôt, les indicateurs suivent ; « Relever » (un bouton armé) note une tension à
    chaque clic ; le voyant s'allume au-dessus de 9 V. « Arrêter », dans la barre, arrête un VI qui tourne."""
    srv, page = app
    activate(page, "DemoFaceAvant")
    open_vi(page, "Banc", project="DemoFaceAvant")
    face(page)
    assert page.locator(".face-item").count() == 12 and page.locator(".face-item.decor").count() == 2
    expect(page.locator(".face-item.decor .fd-frame").first).to_contain_text("Commandes")
    expect(item(page, "v1").locator(".fe")).to_have_class(re.compile(r"\bfs-switch\b.*\bon\b"))
    expect(item(page, "v1").locator(".fe-state")).to_have_text("en marche")
    expect(item(page, "v4").locator(".fe-key")).to_have_text("Relever")
    assert place(page, "v2") == (40, 120) and place(page, "v9") == (570, 50)
    execute(page, "En cours…")
    expect(page.locator("#face-run")).to_be_disabled()
    expect(page.locator("#face-stop")).to_be_enabled()
    expect(page.locator("#face-edit")).to_be_disabled()
    expect(item(page, "v6").locator("output")).to_have_text(re.compile(r"^(4\.9|5\.0)\d\d V$"))
    expect(item(page, "v7").locator("output")).to_have_text(re.compile(r" V$"))
    # La consigne, par la glissière : la tension suit, le voyant s'allume.
    item(page, "v2").locator("input[type=range]").fill("9.5")
    expect(item(page, "v2").locator(".fe-readout")).to_have_text("9.50 V")
    expect(item(page, "v6").locator("output")).to_have_text(re.compile(r"^9\.[45]\d\d V$"))
    expect(item(page, "v8").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    expect(item(page, "v8").locator(".fe-state")).to_have_text("oui")
    # L'unité : une énumération, par sa liste.
    liste = item(page, "v3").locator("select")
    assert liste.locator("option").all_inner_texts() == ["V", "mV", "µV"]
    liste.select_option(label="mV")
    expect(item(page, "v7").locator("output")).to_have_text(re.compile(r"^9[45]\d\d(\.\d+)? mV$"))
    # « Relever » : un clic, une ligne.
    for n in (1, 2, 3):
        item(page, "v4").locator(".fe-key").click()
        expect(item(page, "v9").locator(".fe-row")).to_have_count(n)
    expect(item(page, "v4").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))
    assert re.fullmatch(r"9\.[45]\d\d", item(page, "v9").locator(".fe-row .fe-cell").first.inner_text())
    # L'interrupteur coupe l'alimentation.
    item(page, "v1").locator(".fe-switch").click()
    expect(item(page, "v1").locator(".fe-state")).to_have_text("coupée")
    expect(item(page, "v6").locator("output")).to_have_text("0.000 V")
    expect(item(page, "v8").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))
    tours = int(lu(page, "v10"))
    # Son bouton « Arrêter » finit la boucle : le VI finit de lui-même.
    item(page, "v5").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    expect(page.locator("#face-state")).to_have_class(re.compile(r"\bdone\b"))
    assert int(lu(page, "v10")) >= tours and item(page, "v9").locator(".fe-row").count() == 3
    expect(page.locator("#console-out")).to_contain_text("tours = ")
    expect(page.locator("#face-edit")).to_be_enabled()
    # Celui de la barre arrête le programme : ce qu'il montrait reste.
    execute(page, "En cours…")
    expect(item(page, "v10").locator("output")).not_to_have_text("0")
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté")
    expect(page.locator("#face-run")).to_be_enabled()
    assert int(lu(page, "v10")) >= 1


def test_sous_vi_de_l_exemple_et_en_continu(app):
    """« Convertir », un sous-VI, s'exécute seul depuis sa face-avant. « En continu » le relance dès qu'il a fini : ses
    sorties suivent ses commandes, jusqu'à ce qu'on décoche la case ou qu'on arrête."""
    srv, page = app
    activate(page, "DemoFaceAvant")
    open_vi(page, "Convertir", project="DemoFaceAvant")
    face(page)
    champ = item(page, "v1").locator("input.fe-box")
    assert champ.input_value() == "1.5" and item(page, "v1").locator(".fe-suffix").inner_text() == "V"
    # Les flèches du champ : le pas de l'élément (0,1).
    item(page, "v1").locator(".fe-step").first.click()
    assert champ.input_value() == "1.6"
    item(page, "v1").locator(".fe-step").nth(1).click()
    item(page, "v1").locator(".fe-step").nth(1).click()
    assert champ.input_value() == "1.4"
    execute(page)
    assert lu(page, "v3") == "1.4" and lu(page, "v4") == "1.400 V"
    relances = []
    page.on("request", lambda r: relances.append(r.url) if r.url.endswith("/api/face/run") else None)
    page.locator("#face-loop").check()
    expect(page.locator("#face-state")).to_have_text("En continu…")
    expect(item(page, "v4").locator("output")).to_have_text("1.400 V")
    item(page, "v2").locator("select").select_option(label="µV")
    expect(item(page, "v4").locator("output")).to_have_text("1400000 µV", timeout=30000)
    champ.fill("2")
    champ.press("Enter")
    expect(item(page, "v4").locator("output")).to_have_text("2000000 µV", timeout=30000)
    expect(page.locator("#face-loop")).to_be_checked()
    expect(page.locator("#face-state")).to_have_text("En continu…")          # un seul mot, d'une exécution à l'autre
    expect(page.locator("#face-stop")).to_be_enabled()
    page.wait_for_timeout(1200)
    assert len(relances) >= 4, len(relances)                                  # il repart de lui-même, sans s'emballer
    page.locator("#face-loop").uncheck()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=30000)
    expect(page.locator("#face-run")).to_be_enabled()
    page.wait_for_timeout(400)
    compte = len(relances)
    page.wait_for_timeout(700)
    assert len(relances) == compte                                            # décochée : il n'est pas reparti
    # « Arrêter » l'arrête aussi, et décoche la case.
    page.locator("#face-loop").check()
    expect(page.locator("#face-state")).to_have_text("En continu…")
    page.wait_for_timeout(600)
    page.locator("#face-stop").click()
    expect(page.locator("#face-loop")).not_to_be_checked()
    expect(page.locator("#face-state")).to_have_text(re.compile("^(Terminé|Arrêté)$"))
    page.wait_for_timeout(400)
    compte = len(relances)
    page.wait_for_timeout(700)
    assert len(relances) == compte


# --- le mode « Modifier » ------------------------------------------------------------------------------------------------------

def test_modifier_la_face_avant(app):
    """En mode « Modifier », un élément se choisit, se déplace sur la grille (10), se redimensionne par sa poignée, se
    règle dans sa fiche : sa forme, son libellé, ses bornes, son unité, ses décimales. Les flèches déplacent, Suppr retire
    (une entrée n'est plus montrée, et se remet par le menu de la feuille). Tout s'annule et se refait ; le VI
    enregistré passe au format 42 et ne garde que ce qu'on a changé."""
    srv, page = app
    ecrit(srv, page, "Edit", {"Main": boucle([])})
    face(page)
    assert page.locator(".face-item").count() == 6           # les deux locales n'y sont pas : rien ne les y a posées
    depart = place(page, "gain")
    assert depart == (40, 30)
    modifier(page)
    expect(page.locator("#face-run")).to_be_enabled()
    # En mode « Modifier », un clic choisit l'élément au lieu de le régler.
    choisit(page, "gain")
    expect(page.locator("#inspector .insp-title")).to_have_text("gain")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Champ", "Glissière", "Bouton rotatif"]
    # Le déplacer : il suit le pointeur, sur la grille.
    b = box_of(item(page, "gain"))
    page.mouse.move(b["x"] + 20, b["y"] + 8)
    page.mouse.down()
    page.mouse.move(b["x"] + 20 + 163, b["y"] + 8 + 96, steps=6)
    page.mouse.up()
    assert place(page, "gain") == (200, 130)
    # Sa fiche : la glissière, ses bornes, son unité, ses décimales, son libellé.
    regle(page, "style", "slider")
    expect(item(page, "gain").locator("input[type=range]")).to_have_count(1)
    regle(page, "min", "-5")
    regle(page, "max", "5")
    regle(page, "unit", "V")
    regle(page, "digits", "1")
    regle(page, "label", "Gain de la voie")
    expect(item(page, "gain").locator(".fe-label")).to_have_text("Gain de la voie")
    expect(item(page, "gain").locator(".fe-readout")).to_have_text("2.0 V")
    assert item(page, "gain").locator("input[type=range]").get_attribute("min") == "-5"
    assert page.locator('#inspector [data-key="fa-when"]').input_value() == "input"
    # Un indicateur : la barre, et sa taille par la poignée.
    choisit(page, "tours")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — entier (I32)")
    # Le graphe : depuis la 0.60 ; le cadran, le réservoir, le thermomètre et le grand afficheur : après la 0.62.
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Graphe déroulant"]
    regle(page, "style", "bar")
    regle(page, "max", "500")
    avant = box_of(item(page, "tours"))
    poignee = box_of(item(page, "tours").locator(".face-grip"))
    page.mouse.move(poignee["x"] + 3, poignee["y"] + 3)
    page.mouse.down()
    page.mouse.move(poignee["x"] + 3 + 80, poignee["y"] + 3, steps=5)
    page.mouse.up()
    apres = box_of(item(page, "tours"))
    assert 70 <= apres["width"] - avant["width"] <= 90, (avant, apres)
    # Les flèches déplacent d'un pas ; Maj+clic ajoute au choix ; Échap le vide.
    x, y = place(page, "tours")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowRight")
    assert place(page, "tours") == (x + 10, y + 10)
    b = box_of(item(page, "produit"))
    page.keyboard.down("Shift")
    page.mouse.click(b["x"] + 4, b["y"] + 4)
    page.keyboard.up("Shift")
    expect(page.locator(".face-item.selected")).to_have_count(2)
    expect(page.locator('#inspector [data-key="face-count"]')).to_have_text("2 éléments choisis : les flèches les déplacent, Suppr les retire.")
    page.keyboard.press("Escape")
    expect(page.locator(".face-item.selected")).to_have_count(0)
    # Suppr retire « pas » : l'entrée reste au VI, sa commande n'est plus montrée.
    choisit(page, "pas")
    page.keyboard.press("Delete")
    expect(item(page, "pas")).to_have_count(0)
    assert page.locator(".face-item").count() == 5
    expect(page.locator('#inspector [data-key="face-count"]')).to_have_text("3 commandes, 2 indicateurs.")
    # Annuler, refaire.
    page.keyboard.press("Control+z")
    expect(item(page, "pas")).to_have_count(1)
    page.keyboard.press("Control+y")
    expect(item(page, "pas")).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Edit", "Main")
    assert vi["format"] == 42
    assert vi["panel"]["items"] == [
        {"var": "gain", "x": 200, "y": 130, "style": "slider", "min": -5, "max": 5, "unit": "V", "digits": 1, "label": "Gain de la voie"},
        {"var": "tours", "style": "bar", "max": 500, "w": vi["panel"]["items"][1]["w"], "x": x + 10, "y": y + 10},
        {"var": "pas", "hidden": True}], vi["panel"]["items"]
    # Le menu de la feuille remet ce qu'on a retiré ; celui d'un élément le remet à sa place d'office.
    page.locator(".face-sheet").click(button="right", position={"x": 600, "y": 400})
    page.get_by_role("menuitem", name="Remettre « pas »").click()
    expect(item(page, "pas")).to_have_count(1)
    item(page, "gain").click(button="right")
    page.get_by_role("menuitem", name="Remettre à sa place d'office").click()
    assert place(page, "gain") == depart
    expect(item(page, "gain").locator("input[type=range]")).to_have_count(1)        # sa forme, elle, reste
    page.locator(".face-sheet").click(button="right", position={"x": 600, "y": 400})
    page.get_by_role("menuitem", name="Tout remettre en place").click()
    save(page)
    vi = saved_vi(srv, "Edit", "Main")
    assert vi["panel"]["items"] == [{"var": "gain", "style": "slider", "min": -5, "max": 5, "unit": "V", "digits": 1, "label": "Gain de la voie"},
                                    {"var": "tours", "style": "bar", "max": 500}], vi["panel"]["items"]
    # « Utiliser » : la glissière règle la commande, dans ses bornes ; le VI tourne avec.
    utiliser(page)
    expect(page.locator(".face-item.selected")).to_have_count(0)
    item(page, "gain").locator("input[type=range]").fill("4")
    execute(page, "En cours…")
    expect(item(page, "produit").locator("output")).not_to_have_text("0")
    assert float(lu(page, "produit")) % 4 == 0
    expect(item(page, "tours").locator(".fe-fill")).to_have_count(1)
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


def test_decors_et_variables_locales(app):
    """Un clic droit sur la feuille ajoute un texte, un cadre, et pose une variable locale du VI : en indicateur (ce que
    le diagramme y écrit) ou en commande (le diagramme la lit). Un décor se règle et se supprime ; une locale retirée
    quitte la face-avant. Le VI exécuté seul les fait vivre."""
    srv, page = app
    ecrit(srv, page, "Locales", {"Main": boucle([])})
    face(page)
    feuille = page.locator(".face-sheet")
    feuille.click(button="right", position={"x": 620, "y": 60})
    entrees = [t.split("\n")[0] for t in page.locator(".menu .menu-item").all_inner_texts()]      # les graphes (0.60) disent en dessous ce qu'ils tracent
    assert entrees == ["Ajouter un texte", "Ajouter un cadre", "Ajouter un graphe déroulant", "Ajouter un graphe", "Ajouter un graphe de signal", "Ajouter un graphe XY",
                       "Poser « seuil » en indicateur", "Poser « seuil » en commande", "Poser « mémo » en indicateur", "Poser « mémo » en commande", "Tout remettre en place"], entrees
    page.get_by_role("menuitem", name="Poser « mémo » en indicateur").click()
    expect(feuille).to_have_class(re.compile(r"\bediting\b"))                    # poser passe en mode « Modifier »
    assert place(page, "memo") == (620, 60)
    expect(item(page, "memo").locator(".fe")).to_have_class(re.compile(r"\bfe-indicator\b"))
    feuille.click(button="right", position={"x": 620, "y": 140})
    page.get_by_role("menuitem", name="Poser « seuil » en commande").click()
    expect(item(page, "seuil").locator(".fe")).to_have_class(re.compile(r"\bfe-control\b"))
    # Le rôle d'une locale se change dans sa fiche.
    choisit(page, "memo")
    assert page.locator('#inspector [data-key="fa-role"]').input_value() == "indicator"
    regle(page, "role", "control")
    expect(item(page, "memo").locator(".fe")).to_have_class(re.compile(r"\bfe-control\b"))
    regle(page, "role", "indicator")
    expect(item(page, "memo").locator(".fe")).to_have_class(re.compile(r"\bfe-indicator\b"))
    # Un cadre et un texte.
    feuille.click(button="right", position={"x": 20, "y": 330})
    page.get_by_role("menuitem", name="Ajouter un cadre").click()
    cadre = page.locator(".face-item.decor").first
    expect(cadre.locator(".fd-frame")).to_contain_text("Cadre")
    b = box_of(cadre)
    page.mouse.click(b["x"] + 6, b["y"] + 6)
    expect(page.locator("#inspector .insp-title")).to_have_text("Cadre")
    regle(page, "text", "Réglages")
    expect(cadre.locator(".fd-frame")).to_contain_text("Réglages")
    feuille.click(button="right", position={"x": 620, "y": 330})
    page.get_by_role("menuitem", name="Ajouter un texte").click()
    expect(page.locator(".face-item.decor")).to_have_count(2)
    texte = page.locator(".face-item.decor .fd-text")
    b = box_of(texte)
    page.mouse.click(b["x"] + 3, b["y"] + 3)
    expect(page.locator("#inspector .insp-title")).to_have_text("Texte")
    champ = page.locator('#inspector [data-key="fa-text"]')
    champ.fill("Banc d'essai")
    champ.press("Control+Enter")
    champ.blur()
    expect(texte).to_have_text("Banc d'essai")
    save(page)
    items = saved_vi(srv, "Locales", "Main")["panel"]["items"]
    assert items[0] == {"var": "memo", "x": 620, "y": 60} and items[1] == {"var": "seuil", "x": 620, "y": 140, "role": "control"}, items[:2]
    assert [(i["id"], i["kind"], i["text"]) for i in items[2:]] == [("d1", "frame", "Réglages"), ("d2", "text", "Banc d'essai")] and items[2]["w"] == 240
    # Exécuté : la locale posée en commande finit la boucle, celle en indicateur suit les tours.
    utiliser(page)
    seuil = item(page, "seuil").locator("input.fe-box")
    assert seuil.input_value() == "1000000"
    seuil.fill("40")
    seuil.press("Enter")
    execute(page)
    assert lu(page, "memo") == "40" and lu(page, "tours") == "40"
    # Retirer : la locale quitte la face-avant, le décor disparaît ; ce qui reste suffit au VI.
    modifier(page)
    choisit(page, "memo")
    page.locator("#inspector button", has_text="Retirer de la face-avant").click()
    expect(item(page, "memo")).to_have_count(0)
    b = box_of(texte)
    page.mouse.click(b["x"] + 3, b["y"] + 3)
    page.locator("#inspector button", has_text="Supprimer").click()
    expect(page.locator(".face-item.decor")).to_have_count(1)
    save(page)
    items = saved_vi(srv, "Locales", "Main")["panel"]["items"]
    assert [i.get("var") or i["id"] for i in items] == ["seuil", "d1"], items
    # « Montrer sur le diagramme » : le nœud de la variable, choisi.
    choisit(page, "seuil")
    page.locator("#inspector button", has_text="Montrer sur le diagramme").click()
    expect(page.locator("#face")).to_be_hidden()
    expect(page.locator('.node.selected[data-id="rs"]')).to_have_count(1)


# --- les actions mécaniques ----------------------------------------------------------------------------------------------------

def test_actions_mecaniques(app):
    """Les six actions d'un bouton, comme dans LabVIEW, sur un VI qui compte les tours où il est vrai. Commutation : à
    l'appui, au relâchement, jusqu'au relâchement. Armement : la valeur revient à faux dès que le diagramme l'a lue, une
    fois (à l'appui, au relâchement), ou à chaque tour tant qu'on tient (jusqu'au relâchement)."""
    srv, page = app
    ecrit(srv, page, "Boutons", {"Main": boutons()})
    face(page)
    bouton = item(page, "b").locator(".fe-key")
    compte = lambda: int(lu(page, "n"))                    # noqa: E731

    def stable():
        """Le compte ne bouge plus : rend sa valeur."""
        page.wait_for_timeout(150)
        a = compte()
        page.wait_for_timeout(250)
        assert compte() == a, (a, compte())
        return a

    def grandit(depuis):
        expect(item(page, "n").locator("output")).not_to_have_text(str(depuis))
        a = compte()
        page.wait_for_timeout(200)
        assert compte() > a >= depuis

    def action(nom):
        """Finit le VI s'il tourne, règle l'action du bouton, et relance."""
        if page.locator("#face-stop").is_enabled():
            item(page, "fin").locator(".fe-key").click()
            expect(page.locator("#face-state")).to_have_text("Terminé")
        modifier(page)
        choisit(page, "b")
        regle(page, "action", nom)
        utiliser(page)
        page.locator("#face-defaults").click()
        retour = page.get_by_role("menuitem", name="Revenir aux valeurs initiales")
        if retour.is_enabled():
            retour.click()
        else:
            page.keyboard.press("Escape")
        expect(page.locator(".menu")).to_have_count(0)
        avant = lu(page, "tours")
        execute(page, "En cours…")
        # Les indicateurs montrent encore l'exécution d'avant, jusqu'au premier état de celle-ci : on l'attend.
        expect(item(page, "n").locator("output")).to_have_text("0")
        expect(item(page, "tours").locator("output")).not_to_have_text(avant)
        assert compte() == 0
        b = box_of(bouton)
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

    # D'office, un bouton arme au relâchement.
    modifier(page)
    choisit(page, "b")
    assert page.locator('#inspector [data-key="fa-action"]').input_value() == "latch-release"
    assert page.locator('#inspector [data-key="fa-action"] option').all_inner_texts() == [
        "Commutation à l'appui", "Commutation au relâchement", "Commutation jusqu'au relâchement", "Armement à l'appui", "Armement au relâchement",
        "Armement jusqu'au relâchement"]
    expect(page.locator('#inspector [data-key="fa-action-hint"]')).to_have_text("Vraie quand on relâche ; revient à faux quand le diagramme l'a lue une fois. À lire dans une boucle.")
    utiliser(page)

    x, y = action("latch-release")
    page.mouse.move(x, y)
    page.mouse.down()
    assert stable() == 0                                   # rien tant qu'on tient
    page.mouse.up()
    expect(item(page, "n").locator("output")).to_have_text("1")
    assert stable() == 1                                   # lue une fois
    expect(item(page, "b").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))
    page.mouse.down()
    page.mouse.move(x + 300, y + 200, steps=3)             # relâché hors du bouton : rien
    page.mouse.up()
    assert stable() == 1

    x, y = action("latch-press")
    page.mouse.move(x, y)
    page.mouse.down()
    expect(item(page, "n").locator("output")).to_have_text("1")
    assert stable() == 1                                   # même tenu : une fois
    page.mouse.up()
    assert stable() == 1

    x, y = action("latch-hold")
    page.mouse.move(x, y)
    page.mouse.down()
    grandit(0)                                             # vraie à chaque tour tant qu'on tient
    page.mouse.up()
    a = stable()
    assert a >= 3
    expect(item(page, "b").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))

    x, y = action("switch-press")
    page.mouse.move(x, y)
    page.mouse.down()
    grandit(0)
    expect(item(page, "b").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    page.mouse.up()
    grandit(compte())                                      # reste vraie
    page.mouse.down()
    stable()                                               # un second appui : fausse
    page.mouse.up()
    expect(item(page, "b").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))

    x, y = action("switch-release")
    page.mouse.move(x, y)
    page.mouse.down()
    assert stable() == 0
    page.mouse.up()
    grandit(0)
    page.mouse.click(x, y)
    stable()

    x, y = action("switch-hold")
    page.mouse.move(x, y)
    page.mouse.down()
    grandit(0)
    page.mouse.up()
    stable()
    # Au clavier : Espace appuie, son relâchement relâche.
    bouton.focus()
    page.keyboard.down("Space")
    grandit(compte())
    page.keyboard.up("Space")
    stable()
    item(page, "fin").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    save(page)
    assert saved_vi(srv, "Boutons", "Main")["panel"]["items"] == [{"var": "b", "action": "switch-hold"}]


# --- chaque sorte d'élément ---------------------------------------------------------------------------------------------------

def formes():
    """Un VI qui recopie des entrées de plusieurs sortes dans des sorties."""
    paires = [("b", "bool"), ("n", "u8"), ("t", "string"), ("e", "Couleur"), ("p", "Point"), ("a", "f64[]"), ("d", "dict<string,i32>"), ("m", "mat"), ("c", "c64")]
    noeuds, fils, variables = [], [], []
    for k, (nom, typ) in enumerate(paires):
        defaut = [] if typ == "mat" else None
        variables += [var("e" + nom, "e " + nom, typ, "in", defaut), var("s" + nom, "s " + nom, typ, "out", defaut)]
        noeuds += [rd(f"r{k}", "e" + nom, 40, 40 + 60 * k), wr(f"w{k}", "s" + nom, 300, 40 + 60 * k)]
        fils.append(wire(k, (f"r{k}", "out"), (f"w{k}", "in")))
    # Deux sorties qui ne font que se relire : un tableau de clusters et un tableau d'énumérations, avec leur valeur initiale.
    variables += [var("lp", "points", "Point[]", "out", [{"f1": 1, "f2": 2}, {"f1": 3, "f2": 4.5}]), var("le", "couleurs", "Couleur[]", "out", ["v2", "v3"])]
    noeuds += [rd("rlp", "lp", 560, 40), wr("wlp", "lp", 760, 40), rd("rle", "le", 560, 120), wr("wle", "le", 760, 120)]
    fils += [wire(50, ("rlp", "out"), ("wlp", "in")), wire(51, ("rle", "out"), ("wle", "in"))]
    return noeuds, fils, variables


def test_chaque_sorte_d_element(app):
    """Un élément par sorte de valeur : case à cocher et voyant, champ d'entier ramené aux bornes de son type, texte, liste d'une
    énumération, groupe d'un cluster (un élément par champ), saisie d'un tableau, d'un dictionnaire, d'une matrice, d'un
    complexe. Exécuté, le VI rend ce qu'on a saisi. « Prendre les valeurs actuelles » en fait les valeurs initiales du VI."""
    srv, page = app
    ecrit(srv, page, "Formes", {"Main": formes()}, types=TYPES)
    face(page)
    assert page.locator(".face-item").count() == 20
    # La liste d'un tableau écrit un cluster par le nom de ses champs, une énumération par le nom de sa valeur.
    assert item(page, "lp").locator(".fe-row .fe-cell").all_inner_texts() == ["{x: 1, y: 2}", "{x: 3, y: 4.5}"]
    assert item(page, "le").locator(".fe-row .fe-cell").all_inner_texts() == ["Vert", "Bleu"]
    assert item(page, "le").locator(".fe-row .fe-index").all_inner_texts() == ["0", "1"]
    # Le booléen : d'office un bouton pour une commande, un voyant pour un indicateur ; ici, une case à cocher.
    modifier(page)
    choisit(page, "eb")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Bouton", "Interrupteur", "Case à cocher", "Interrupteur à bascule", "Interrupteur à levier",
                                                                                                "Bouton lumineux"]
    regle(page, "style", "check")
    assert page.locator('#inspector [data-key="fa-action"]').input_value() == "switch-press"
    regle(page, "onText", "oui")
    choisit(page, "sb")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Voyant", "Case"]
    assert page.locator('#inspector [data-key="fa-color"] option').all_inner_texts() == ["Vert", "Rouge", "Orange", "Bleu", "Autre…"]
    regle(page, "color", "amber")
    expect(item(page, "sb").locator(".fe-led")).to_have_class(re.compile(r"\bled-amber\b"))
    choisit(page, "et")
    regle(page, "lines", "3")
    expect(item(page, "et").locator("textarea")).to_have_count(1)
    utiliser(page)
    item(page, "eb").locator(".fe-check").click()
    expect(item(page, "eb").locator(".fe-state")).to_have_text("oui")
    # L'entier 8 bits : une saisie hors de ses bornes y est ramenée ; ce qui n'est pas un entier est signalé.
    n = item(page, "en").locator("input.fe-box")
    n.fill("300")
    n.press("Enter")
    assert n.input_value() == "255"
    n.fill("-4")
    n.press("Enter")
    assert n.input_value() == "0"
    n.fill("douze")
    n.press("Enter")
    expect(n).to_have_class(re.compile(r"\binvalid\b"))
    n.fill("200")
    n.press("Enter")
    expect(n).not_to_have_class(re.compile(r"\binvalid\b"))
    zone = item(page, "et").locator("textarea")
    zone.fill("deux\nlignes")
    zone.blur()
    item(page, "ee").locator("select").select_option(label="Bleu")
    # Le cluster : un groupe, un élément par champ.
    groupe = item(page, "ep")
    expect(groupe.locator(".fe").first).to_have_class(re.compile(r"\bfs-group\b"))
    champs = groupe.locator(".fe-compact")
    assert champs.count() == 2 and champs.nth(0).locator(".fe-label").inner_text() == "x" and champs.nth(1).locator("input").input_value() == "1.5"
    champs.nth(0).locator("input").fill("-2")
    champs.nth(0).locator("input").press("Enter")
    # Le tableau, le dictionnaire, la matrice, le complexe : leur écriture, comme dans une constante.
    for cle, texte in (("ea", "1; 2,5; -3"), ("ed", "a = 1\nb = 2"), ("em", "1 2\n3 4"), ("ec", "1+2i")):
        saisie = item(page, cle).locator("input.fe-box, textarea.fe-box").first
        saisie.fill(texte)
        saisie.press("Control+Enter") if saisie.evaluate("(e) => e.tagName") == "TEXTAREA" else saisie.press("Enter")
        saisie.blur()
        expect(saisie).not_to_have_class(re.compile(r"\binvalid\b"))
    execute(page)
    expect(item(page, "sb").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    assert lu(page, "sn") == "200" and lu(page, "se") == "Bleu"
    assert item(page, "st").locator("output").text_content() == "deux\nlignes"
    sorti = item(page, "sp").locator(".fe-compact output")
    assert sorti.all_inner_texts() == ["-2", "1.5"]
    assert item(page, "sa").locator(".fe-row .fe-cell").all_inner_texts() == ["1", "2.5", "-3"]
    for cle, mots in (("sd", ("a", "1", "b", "2")), ("sm", ("1", "2", "3", "4")), ("sc", ("1", "2"))):
        texte = item(page, cle).locator(".fe-box").inner_text()
        assert all(m in texte for m in mots), (cle, texte)
    expect(page.locator("#console-out")).to_contain_text("s e = Bleu")
    # Les valeurs actuelles deviennent celles du VI : son fichier les garde (celles qu'une variable sait garder).
    page.locator("#face-defaults").click()
    page.get_by_role("menuitem", name="Prendre les valeurs actuelles comme valeurs initiales").click()
    save(page)
    vi = saved_vi(srv, "Formes", "Main")
    defauts = {v["id"]: v.get("default") for v in vi["variables"]}
    assert defauts["eb"] is True and defauts["en"] == 200 and defauts["et"] == "deux\nlignes" and defauts["ee"] == "v3" and defauts["ea"] == [1, 2.5, -3], defauts
    assert defauts["sb"] is None and defauts["sn"] is None
    assert vi["panel"]["items"] == [{"var": "eb", "style": "check", "onText": "oui"}, {"var": "sb", "color": "amber"}, {"var": "et", "lines": 3}]
    # Revenues aux valeurs initiales, les commandes montrent donc les nouvelles.
    page.locator("#face-defaults").click()
    page.get_by_role("menuitem", name="Revenir aux valeurs initiales").click()
    assert n.input_value() == "200" and item(page, "ee").locator("select").evaluate("(e) => e.selectedOptions[0].textContent") == "Bleu"
    expect(item(page, "eb").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    # Le cœur lit ces valeurs initiales comme celles qu'on saisit dans la fiche d'une variable : le VI se compile et les rend.
    assert {k: defauts[k] for k in ("ed", "em", "ec")} == {"ed": {"a": 1, "b": 2}, "em": [[1, 2], [3, 4]], "ec": [1, 2]}, defauts
    execute(page)
    assert lu(page, "sn") == "200" and lu(page, "se") == "Bleu" and item(page, "sa").locator(".fe-row .fe-cell").all_inner_texts() == ["1", "2.5", "-3"]
    expect(page.locator("#console-out")).to_contain_text("s c = 1+2i")


# --- ce qui ne s'exécute pas seul, ce qui n'a pas d'élément, l'aide -----------------------------------------------------------

def test_programme_qui_s_arrete_avant_sa_face_avant(app):
    """Le programme du VI s'arrête de lui-même avant d'avoir ouvert sa face-avant : la barre dit qu'il a fini sur une erreur,
    et son code — pas que le VI contient des erreurs, ce qui enverrait chercher la faute dans le diagramme."""
    srv, page = app
    # Un bloc C++ du projet arrête le programme avant même son point d'entrée (sous Windows, la 0.60 s'arrêtait de même sur
    # « argument inconnu », code 2).
    os.makedirs(os.path.join(srv.workspace, "Demo", "blocs"))
    with open(os.path.join(srv.workspace, "Demo", "blocs", "mort.cpp"), "w", encoding="utf-8") as f:
        f.write(MORT)
    page.reload()
    page.wait_for_selector(".tab.active")
    open_vi(page, "Moyenne", project="Demo")
    face(page)
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("Terminé sur une erreur (code 2)", timeout=30000)
    expect(page.locator("#face-state")).to_have_class(re.compile(r"\bbad\b"))
    expect(page.locator("#console-out")).to_contain_text("Erreur : argument inconnu : --filaire-face")
    expect(page.locator("#face-run")).to_be_enabled()


def test_refus_sans_element_et_aide(app):
    """Un membre de classe et un VI générique ont leur face-avant, mais ne s'exécutent pas seuls : le bouton le dit, la
    fiche aussi. Une référence n'a pas d'élément : la fiche le dit. Un VI en erreur ne part pas. L'aide a sa rubrique
    « Face-avant », et le clavier ses deux raccourcis."""
    srv, page = app
    open_vi(page, "Borner", project="DemoGenerique")
    face(page)
    expect(page.locator("#face-run")).to_be_disabled()
    assert "VI générique" in page.locator("#face-run").get_attribute("title")
    expect(page.locator('#inspector [data-key="face-refusal"]')).to_contain_text("Un VI générique ne s'exécute pas seul")
    expect(page.locator("#face-loop")).to_be_disabled()
    unfold(page, "DemoClasses")
    ouvre_membre(page, "DemoClasses", "Capteur", "corriger")
    face(page)
    expect(page.locator("#face-run")).to_be_disabled()
    expect(page.locator('#inspector [data-key="face-refusal"]')).to_contain_text("Un membre de classe a besoin d'un objet")
    # Une file d'attente en entrée : sans élément.
    noeuds = [rd("rq", "file", 40, 40), rd("rx", "x", 40, 120), wr("wy", "y", 300, 120)]
    variables = [var("file", "file", "queue<i32>", "in"), var("x", "x", "i32", "in", 3), var("y", "y", "i32", "out", 0)]
    faux = ([node("add", "num.add", 40, 40), wr("wz", "z", 300, 40)], [wire(1, ("add", "out"), ("wz", "in"))], [var("z", "z", "string", "out", "")])
    ecrit(srv, page, "Sans", {"Main": (noeuds, [wire(1, ("rx", "out"), ("wy", "in"))], variables), "Faux": faux})
    face(page)
    assert page.locator(".face-item").count() == 2
    expect(page.locator('#inspector [data-key="face-less"]')).to_have_text("Sans élément : « file » (file d'attente d'entiers (I32)). Elle part non créée quand le VI s'exécute seul.")
    execute(page)
    assert lu(page, "y") == "3"
    # Une erreur dans le diagramme (un nombre vers une chaîne) : rien ne part, la console dit pourquoi.
    open_vi(page, "Faux", project="Sans")
    face(page)
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("Le VI contient des erreurs", timeout=30000)
    expect(page.locator("#console-out")).to_contain_text("contient des erreurs")
    expect(page.locator("#face-run")).to_be_enabled()
    # L'aide.
    page.locator("#inspector .insp-title-line .help-q").click()
    expect(page.locator(".help-window .help-title")).to_have_text("Face-avant")
    for texte in ("Ctrl+E", "« Exécuter ce VI », Ctrl+R", "« En continu »", "« Action mécanique »", "armement (elle revient à faux quand le diagramme l'a lue)", "« Modifier »",
                  "le VI la reçoit non créée", "Un indicateur estompé", "poser une variable locale en indicateur ou en commande"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    sujets = page.locator(".help-topic").evaluate_all("(els) => els.map((e) => e.dataset.topic)")
    assert "faceavant" in sujets and "graphes" in sujets and "ihm" in sujets and "evenements" in sujets and len(sujets) == 51
    page.locator('.help-topic[data-topic="clavier"]').click()
    expect(page.locator(".help-window")).to_contain_text("Ctrl+E")
    expect(page.locator(".help-window")).to_contain_text("Ctrl+R")
    page.keyboard.press("Escape")
