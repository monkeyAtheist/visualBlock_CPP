"""Parcours visuel de l'éditeur : enchaîne quelques actions et enregistre des captures à relire.

Usage : python3 tests/tour.py [dossier de sortie]
"""
import os
import sys

from playwright.sync_api import sync_playwright

from harness import Server

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/tour"
os.makedirs(out, exist_ok=True)

with Server() as srv, sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    problems = []
    page.on("console", lambda m: problems.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: problems.append(f"[pageerror] {e}"))
    page.goto(srv.url + "/")
    page.wait_for_selector(".node")

    # 1. VI principal de l'exemple des variables
    page.locator('.tree-row.vi[data-project="DemoVariables"][data-vi="Main"]').click()
    page.wait_for_selector(".node.k-var")
    page.wait_for_timeout(400)
    page.screenshot(path=f"{out}/1-main.png")

    # 2. Exécution
    page.keyboard.press("F5")
    page.wait_for_selector(".c-ok >> text=Programme terminé", timeout=60000)
    page.screenshot(path=f"{out}/2-run.png")
    print("console:", page.locator("#console-out").inner_text())

    # 3. Code C++
    page.locator(".dock-tabs button", has_text="Code C++").click()
    page.wait_for_selector(".code .tk-keyword")
    page.screenshot(path=f"{out}/3-code.png")

    # 4. Sélection d'un accès à une variable : ses propriétés, et la liste de ses accès
    page.locator('.node[data-id="n6"] .nt-var').click()
    page.wait_for_timeout(200)
    page.screenshot(path=f"{out}/4-select.png")

    # 5. Liste des variables, sous le bloc
    page.locator('.node[data-id="n6"] .var-pick').click()
    page.wait_for_selector(".var-picker")
    page.screenshot(path=f"{out}/5-variables.png")
    page.keyboard.press("Escape")

    # 6. Tous les blocs numérotés dans leur ordre d'exécution (touche O)
    page.locator("#canvas").focus()
    page.keyboard.press("o")
    page.wait_for_timeout(200)
    page.screenshot(path=f"{out}/6-ordre.png")

    print("problems:", problems or "aucun")
    browser.close()
