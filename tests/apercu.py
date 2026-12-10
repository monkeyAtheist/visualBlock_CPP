"""Régénère les captures d'écran du README.

docs/apercu.png : le projet d'exemple DemoSequence après exécution, cadré sur les cadres 2 et 3 de sa
séquence, la condition à plusieurs cas sélectionnée.
docs/cadence.png : le projet d'exemple DemoCadence après exécution, sa boucle cadencée sélectionnée.
docs/projets.png : le panneau Workspace, le menu d'un projet ouvert.
docs/menu.png : le menu de pose, la tuile « Numérique » survolée et sa plaque ouverte à côté.
docs/traversee.png : trois boucles et trois fils, l'un qui traverse, l'autre qui passe derrière, le
troisième en cours de tirage, la boucle allumée et ses tunnels annoncés.
docs/code.png : le projet d'exemple DemoCode, une faute de frappe glissée dans le texte de son premier nœud
de code, et l'erreur du compilateur revenue sur sa ligne.

Usage : python3 tests/apercu.py
"""
import os
import shutil

from playwright.sync_api import sync_playwright

from harness import ROOT, Server
from test_ui import center, new_project, pin, place
from test_ui_structures import at, drag, set_value, spot
from test_ui_traversee import drop, pull

workspace = "/tmp/filaire/workspace"
shutil.rmtree("/tmp/filaire", ignore_errors=True)


def show(page, project, vi="Main"):
    """Fait d'un projet le projet actif (F5 le compilera) et ouvre un de ses VI."""
    page.locator(f'.tree-row.project[data-project="{project}"]').click(button="right")
    page.locator(".menu-item", has_text="Définir comme projet actif").click()
    page.locator(f'.tree-row.vi[data-project="{project}"][data-vi="{vi}"]').first.click()


with Server(workspace=workspace) as srv, sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1600, "height": 960})
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    show(page, "DemoSequence")
    page.wait_for_selector(".node.s-sequence")
    page.locator(".field.args").fill("--mode=complet")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)

    # Échelle de 80 % : les cadres 2 et 3 tiennent dans la feuille.
    canvas = page.locator("#canvas").bounding_box()
    page.mouse.move(canvas["x"] + canvas["width"] / 2, canvas["y"] + canvas["height"] / 2)
    scale = page.locator('.cart-btn[title="Revenir à 100 %"]')
    for _ in range(60):
        if int(scale.inner_text().replace("%", "").strip()) >= 80:
            break
        page.mouse.wheel(0, -40)                       # la molette zoome autour du pointeur
        page.wait_for_timeout(40)
    # Le deuxième cadre contre le bord gauche de la feuille, la légende de la séquence en haut.
    band = page.locator('.node[data-id="n1"] .band-sep').first.bounding_box()
    top = page.locator('.node[data-id="n1"] > .frame').bounding_box()
    start = [canvas["x"] + canvas["width"] / 2, canvas["y"] + 30]
    page.mouse.move(*start)
    page.mouse.down(button="middle")
    page.mouse.move(start[0] + (canvas["x"] + 40 - band["x"]) / 2, start[1], steps=4)
    page.mouse.move(start[0] + canvas["x"] + 40 - band["x"], start[1] + canvas["y"] + 110 - top["y"], steps=4)
    page.mouse.up(button="middle")
    page.locator('.node[data-id="n7"] > .legend .nt-legend').first.click()      # la condition sur une chaîne : ses propriétés à droite
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "apercu.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # DemoCadence : la gestion d'erreur sur son cadre « Essayer », la boucle cadencée et ses bornes.
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    show(page, "DemoCadence")
    page.wait_for_selector(".node.s-timed")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-ok >> text=Programme terminé", timeout=60000)
    page.locator('.node[data-id="n2"] > .legend .nt-legend').first.click()      # la boucle cadencée : ses bornes à droite
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "cadence.png")
    page.screenshot(path=out)
    print("capture écrite :", out)

    # Le panneau Workspace : DemoBoucles est le projet actif, déplié sur son VI principal et le
    # sous-VI qu'il appelle ; le menu d'un autre projet est ouvert. Un contexte neuf : l'arborescence
    # et les onglets ne gardent rien des captures précédentes.
    page = browser.new_context(viewport={"width": 1280, "height": 800}).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    show(page, "DemoBoucles")
    page.wait_for_selector(".node.s-for")
    page.locator('.tree-row.project[data-project="DemoCadence"] .tree-name').click()      # replié : la liste reste courte
    page.locator('.tree-row.project[data-project="DemoCadence"]').click(button="right")
    page.wait_for_timeout(300)
    out = os.path.join(ROOT, "docs", "projets.png")
    page.screenshot(path=out, clip={"x": 0, "y": 0, "width": 760, "height": 520})
    print("capture écrite :", out)

    # Le menu de pose, sur un projet neuf où quelques blocs viennent d'être posés : ils figurent parmi
    # les « derniers posés ». La tuile « Numérique » est survolée, sa plaque ouverte, un bloc repéré.
    page = browser.new_context(viewport={"width": 1280, "height": 920}).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")
    page.locator("#btn-new-project").click()
    page.locator(".dialog input").fill("Essai")
    page.locator(".dialog button[type=submit]").click()
    page.wait_for_selector(".tab.active .tab-name >> text=Main")
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    for label, x, y in (("Afficher", 560, 60), ("Boucle For", 80, 300), ("Additionner", 420, 60), ("Rampe", 250, 50)):
        page.locator("#palette-search").fill(label)
        page.locator(".pal-item", has_text=label).first.click()
        page.mouse.click(canvas["x"] + x, canvas["y"] + y)
        page.wait_for_timeout(150)
    page.locator("#palette-search").fill("")
    page.mouse.click(canvas["x"] + 60, canvas["y"] + 150, button="right")
    page.wait_for_selector(".pose")
    page.locator('.pose-tile[data-family="Numérique"]').hover()
    page.wait_for_selector(".pose-family:not([hidden])")
    page.locator('.pose-family .pose-item[title="Sinus"]').hover()
    page.wait_for_timeout(200)
    out = os.path.join(ROOT, "docs", "menu.png")
    page.screenshot(path=out, clip={"x": 250, "y": 42, "width": 1010, "height": 860})
    print("capture écrite :", out)

    # Fils et structures. Trois fois la même scène : une valeur à gauche, une boucle For de trois tours
    # qui affiche son indice, une destination à droite, et une légende en commentaire.
    page = browser.new_context(viewport={"width": 1440, "height": 1200}).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")              # le projet actif est celui de la capture précédente : sa feuille est vide
    new_project(page, "Traversee")

    def scene(y, n, value, last, name=None, constant="Constante numérique", last_y=62):
        place(page, constant, 40, y + 62)
        set_value(page, f"n{n}", value)
        place(page, "Boucle For", 190, y + 10)
        place(page, "Constante entière", 100, y + 14)
        set_value(page, f"n{n + 2}", "3")
        drag(page, spot(page, f"n{n + 2}", "out"), spot(page, f"n{n + 1}", "n", "outer"))
        place(page, "Afficher", 300, y + 95)
        drag(page, spot(page, f"n{n + 1}", "i", "inner"), center(pin(page, f"n{n + 3}", "x")))
        place(page, last, 560, y + last_y, name)
        return center(pin(page, f"n{n}", "out")), f"n{n + 4}"

    # Le fil tiré dans la boucle la traverse : deux tunnels.
    a, last = scene(40, 1, "2,5", "Sortie du VI", "après")
    pull(page, a, center(pin(page, last, "in")), via=[[a[0] + 260, a[1]]])
    drop(page)
    # Tiré autour, par le dessous, il passe derrière elle.
    a, last = scene(230, 6, "7", "Sortie du VI", "à côté")
    z = center(pin(page, last, "in"))
    pull(page, a, z, via=[[a[0] + 30, a[1] + 120], [z[0] - 30, z[1] + 120]])
    drop(page)
    # Le troisième n'est pas relâché : la capture montre ce que le geste annonce.
    a, last = scene(420, 11, "500", "Attendre (ms)", constant="Constante entière", last_y=42)
    for k, (y, text) in enumerate(((40, "Tiré dans la boucle : le fil la traverse, « après » attend sa fin"),
                                   (230, "Tiré autour : le fil passe derrière elle, estompé"),
                                   (420, "En cours : la boucle s'allume, les tunnels se montrent"))):
        place(page, "Commentaire", 440, y + 8)
        set_value(page, f"n{16 + k}", text)
    page.mouse.click(*at(page, 30, 590))               # plus rien de sélectionné
    pull(page, a, center(pin(page, last, "ms")), via=[[a[0] + 260, a[1]]])
    page.wait_for_timeout(200)
    canvas = page.locator("#canvas").bounding_box()
    out = os.path.join(ROOT, "docs", "traversee.png")
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] + 20, "width": 840, "height": 590})
    drop(page)
    print("capture écrite :", out)

    # Nœud de code C++ : une variable mal orthographiée dans le texte, F5, et l'onglet Erreurs.
    page = browser.new_context(viewport={"width": 1900, "height": 900}).new_page()
    page.goto(srv.url + "/")
    page.wait_for_selector(".tab.active")
    show(page, "DemoCode")
    page.wait_for_selector(".node.k-code")
    page.locator('.node[data-id="n2"]').dblclick()
    text = page.locator("textarea.inline-edit.cpp")
    text.fill(text.input_value().replace("carres += ecart * ecart;", "carres += ecart * ecrat;"))
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out >> text=Échec de la compilation", timeout=60000)
    page.locator('button[data-tab="errors"]').click()
    page.locator("#pane-errors .diag.error").wait_for()
    page.mouse.click(*at(page, 600, 500))              # la feuille prend le clavier, rien n'est sélectionné
    page.keyboard.press("f")                           # tout le diagramme dans la feuille
    page.evaluate("document.activeElement.blur()")     # sans le liseré de la feuille qui a le clavier
    page.wait_for_timeout(300)
    canvas = page.locator("#canvas").bounding_box()
    out = os.path.join(ROOT, "docs", "code.png")
    page.screenshot(path=out, clip={"x": canvas["x"], "y": canvas["y"] + 60, "width": canvas["width"], "height": 900 - canvas["y"] - 60 - 110})
    print("capture écrite :", out)
    browser.close()
