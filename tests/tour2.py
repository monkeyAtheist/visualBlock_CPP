"""Second parcours visuel : états moins courants (erreurs, menus, dialogues, feuille vide).

Usage : python3 tests/tour2.py [dossier de sortie]
"""
import os
import sys

from playwright.sync_api import sync_playwright

from harness import Server
from test_ui import new_project, place, wire, pin

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/tour2"
os.makedirs(out, exist_ok=True)

with Server() as srv, sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    problems = []
    page.on("console", lambda m: problems.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: problems.append(f"[pageerror] {e}"))
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")

    # 1. Dialogue de création de projet
    page.locator("#btn-new-project").click()
    page.locator(".dialog input").fill("Banc de test")
    page.screenshot(path=f"{out}/1-dialog.png")
    page.locator(".dialog button[type=submit]").click()
    page.wait_for_timeout(300)

    # 2. Feuille vide
    page.screenshot(path=f"{out}/2-empty.png")

    # 3. Sélecteur de bloc (clic droit sur la feuille)
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + 300, box["y"] + 200, button="right")
    page.locator(".picker-input").fill("ch")
    page.screenshot(path=f"{out}/3-picker.png")
    page.keyboard.press("Escape")

    # 4. Erreurs : chaîne vers une entrée numérique, entrée non câblée, bloc opérateur varié
    place(page, "Constante chaîne", 150, 120)      # n1
    place(page, "Racine carrée", 380, 120)         # n2
    place(page, "Constante entière", 150, 220)     # n3
    place(page, "Puissance", 380, 220)             # n4
    place(page, "Entrée du VI", 150, 320, "tension")   # n5
    place(page, "Quotient et reste", 380, 320)     # n6
    place(page, "Constante booléenne", 150, 420)   # n7
    place(page, "Non", 380, 420)                   # n8
    place(page, "Afficher", 560, 420)              # n9
    wire(page, ("n1", "out"), ("n2", "x"))
    wire(page, ("n3", "out"), ("n4", "x"))
    wire(page, ("n5", "out"), ("n6", "x"))
    wire(page, ("n7", "out"), ("n8", "x"))
    wire(page, ("n8", "out"), ("n9", "x"))
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    page.wait_for_timeout(400)
    page.screenshot(path=f"{out}/4-errors.png")

    # 5. Menu contextuel d'une broche + sélection multiple
    page.locator("#canvas").focus()
    page.keyboard.press("Control+a")
    pin(page, "n4", "y").click(button="right")
    page.screenshot(path=f"{out}/5-pin-menu.png")
    page.keyboard.press("Escape")

    # 6. Zoom arrière
    for _ in range(3):
        page.locator(".cart-btn", has_text="−").click()
    page.screenshot(path=f"{out}/6-zoom.png")

    # 7. Fenêtre étroite
    page.set_viewport_size({"width": 900, "height": 640})
    page.wait_for_timeout(200)
    page.screenshot(path=f"{out}/7-narrow.png")

    print("problems:", problems or "aucun")
    browser.close()
