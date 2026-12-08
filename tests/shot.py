"""Ouvre l'éditeur dans un navigateur piloté, relève les erreurs de console et prend une capture.

Usage : python3 tests/shot.py [fichier.png] [largeur] [hauteur]
"""
import sys

from playwright.sync_api import sync_playwright

from harness import Server

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/filaire.png"
width = int(sys.argv[2]) if len(sys.argv) > 2 else 1440
height = int(sys.argv[3]) if len(sys.argv) > 3 else 900

with Server() as srv, sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": width, "height": height})
    problems = []
    page.on("console", lambda m: problems.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: problems.append(f"[pageerror] {e}"))
    page.goto(srv.url + "/")
    page.wait_for_selector(".node", timeout=8000)
    page.wait_for_timeout(600)
    page.screenshot(path=out)
    print("nodes:", page.locator(".node").count(), "wires:", page.locator(".wire").count())
    print("problems:", problems or "aucun")
    browser.close()
