"""Régénère les captures d'écran du README.

docs/apercu.png : le projet d'exemple DemoSequence après exécution, cadré sur les cadres 2 et 3 de sa
séquence, la condition à plusieurs cas sélectionnée.
docs/cadence.png : le projet d'exemple DemoCadence après exécution, sa boucle cadencée sélectionnée.
docs/projets.png : le panneau Workspace, le menu d'un projet ouvert.
docs/menu.png : le menu de pose, la tuile « Numérique » survolée et sa plaque ouverte à côté.

Usage : python3 tests/apercu.py
"""
import os
import shutil

from playwright.sync_api import sync_playwright

from harness import ROOT, Server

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
    page = browser.new_context(viewport={"width": 1280, "height": 760}).new_page()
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
    page.screenshot(path=out, clip={"x": 250, "y": 42, "width": 1010, "height": 700})
    print("capture écrite :", out)
    browser.close()
