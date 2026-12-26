"""« Exécuter » sans recompiler (0.34.1), dans l'éditeur (Playwright + Chromium) : la seconde exécution d'un
projet qui n'a pas changé lance l'exécutable tel qu'il est ; un réglage qui change la compilation fait
recompiler ; « Compiler » le dit quand il n'y a rien à faire, et recompile quand même avec Maj.

    python3 -m pytest tests/test_ui_deja_compile.py
"""
from playwright.sync_api import expect

from test_ui import app, browser, open_vi, run  # noqa: F401


def compile_(page, shift=False):
    """Clique « Compiler » (avec Maj : recompiler quand même) et rend ce que dit la console à la fin."""
    page.evaluate("() => document.querySelectorAll('#console-out .c-line').forEach((e) => { e.dataset.old = '1'; })")
    page.locator("#btn-build").click(modifiers=["Shift"] if shift else [])
    page.wait_for_selector("#console-out .c-line:not([data-old]) >> text=/Compilation réussie|Déjà compilé|Échec/i", timeout=60000)
    expect(page.locator("#btn-build")).to_be_enabled()
    return page.locator("#console-out").inner_text()


def test_executer_deux_fois(app):
    srv, page = app
    open_vi(page, "Main")
    expect(page.locator("#btn-run")).to_have_attribute("title", "Exécuter le projet actif, « Demo » (F5). Il n'est recompilé que si quelque chose a changé")

    out = run(page)
    assert "Compilation avec" in out and "Compilation réussie" in out and "Moyenne = 9.75" in out

    out = run(page)
    assert "Déjà compilé, rien n'a changé depuis" in out and "Compilation avec" not in out, out
    assert "Moyenne = 9.75" in out and "Programme terminé (code 0)" in out

    # Le mode Débogage est une autre compilation ; puis plus rien ne change.
    page.locator("#chk-debug").check()
    out = run(page)
    assert "Compilation avec" in out and "Moyenne = 9.75" in out
    out = run(page)
    assert "Déjà compilé" in out and "Moyenne = 9.75" in out
    page.locator("#chk-debug").uncheck()


def test_compiler_et_recompiler_quand_meme(app):
    srv, page = app
    open_vi(page, "Main")
    out = compile_(page)
    assert "Compilation réussie" in out
    out = compile_(page)
    assert "Déjà compilé, rien n'a changé depuis" in out and "« Compiler » en tenant Maj" in out and "Compilation avec" not in out
    out = compile_(page, shift=True)
    assert "Compilation avec" in out and "Compilation réussie" in out
    # Ctrl+Maj+B recompile de même ; Ctrl+B non.
    page.evaluate("() => document.querySelectorAll('#console-out .c-line').forEach((e) => { e.dataset.old = '1'; })")
    page.keyboard.press("Control+Shift+B")
    page.wait_for_selector("#console-out .c-line:not([data-old]) >> text=/Compilation réussie/", timeout=60000)
    expect(page.locator("#btn-build")).to_be_enabled()
    page.evaluate("() => document.querySelectorAll('#console-out .c-line').forEach((e) => { e.dataset.old = '1'; })")
    page.keyboard.press("Control+B")
    page.wait_for_selector("#console-out .c-line:not([data-old]) >> text=/Déjà compilé/", timeout=60000)
