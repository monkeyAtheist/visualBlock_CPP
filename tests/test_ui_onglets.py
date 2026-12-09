"""Menu des onglets, au clic droit (Playwright + Chromium) : fermer celui-ci, les autres, ceux de droite,
ceux qui n'ont pas de modification, tous ; enregistrer ; montrer le VI dans l'arborescence.

    python3 -m pytest tests/test_ui_onglets.py
"""
from playwright.sync_api import expect

from test_ui import app, browser, choose, open_vi, saved_vi  # noqa: F401


def tabs(page):
    return page.locator(".tab .tab-name").all_inner_texts()


def menu_of(page, name, nth=0):
    """Ouvre le menu de l'onglet de ce nom (le nth-ième s'il y en a plusieurs)."""
    page.locator(".tab", has=page.locator(".tab-name", has_text=name)).nth(nth).click(button="right")
    expect(page.locator(".menu")).to_be_visible()


def modify(page, value="8"):
    """Change la constante du VI affiché (Moyenne) : l'onglet devient « modifié »."""
    page.locator(".node.k-const").dblclick()
    page.locator(".inline-edit").fill(value)
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)


def four_tabs(page):
    """Main et Moyenne (Demo), Pas RC (DemoBoucles), Etendue (DemoTableaux) : quatre onglets, le dernier affiché."""
    open_vi(page, "Moyenne", "Demo")
    open_vi(page, "Pas RC", "DemoBoucles")
    open_vi(page, "Etendue", "DemoTableaux")
    assert tabs(page) == ["Main", "Moyenne", "Pas RC", "Etendue"]


def test_fermer_les_autres_ceux_de_droite_et_tous(app):
    srv, page = app
    four_tabs(page)

    # Le menu d'un onglet qui n'est pas celui que l'on regarde : il n'en devient pas l'onglet affiché.
    menu_of(page, "Moyenne")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Etendue")
    choose(page, "Fermer les onglets à droite")
    assert tabs(page) == ["Main", "Moyenne"]
    # L'onglet affiché a été fermé : son plus proche voisin de gauche prend sa place.
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne")

    open_vi(page, "Pas RC", "DemoBoucles")
    menu_of(page, "Main")
    choose(page, "Fermer les autres")
    assert tabs(page) == ["Main"]
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")

    # Seul : rien d'autre à fermer.
    menu_of(page, "Main")
    expect(page.locator(".menu-item", has_text="Fermer les autres")).to_be_disabled()
    expect(page.locator(".menu-item", has_text="Fermer les onglets à droite")).to_be_disabled()
    choose(page, "Tout fermer")
    assert tabs(page) == []
    expect(page.locator(".menu")).to_have_count(0)


def test_les_onglets_modifies_demandent_une_seule_confirmation(app):
    srv, page = app
    four_tabs(page)
    page.locator(".tab", has=page.locator(".tab-name", has_text="Moyenne")).click()
    modify(page)

    # Refusée : l'onglet modifié reste, les autres se ferment.
    menu_of(page, "Etendue")
    choose(page, "Tout fermer")
    expect(page.locator(".dialog")).to_contain_text("« Moyenne » contient des modifications non enregistrées")
    page.locator(".dialog button", has_text="Annuler").click()
    assert tabs(page) == ["Moyenne"]
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)

    # « Fermer les onglets sans modification » ne demande rien et ne le touche pas.
    open_vi(page, "Pas RC", "DemoBoucles")
    menu_of(page, "Pas RC")
    choose(page, "Fermer les onglets sans modification")
    expect(page.locator(".dialog")).to_have_count(0)
    assert tabs(page) == ["Moyenne"]

    # « Enregistrer », depuis le menu de l'onglet.
    menu_of(page, "Moyenne")
    choose(page, "Enregistrer")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert [n for n in saved_vi(srv, "Demo", "Moyenne")["diagram"]["nodes"] if n["type"] == "const.f64"][0]["props"]["value"] == 8
    menu_of(page, "Moyenne")
    expect(page.locator(".menu-item", has_text="Enregistrer")).to_be_disabled()
    page.keyboard.press("Escape")

    # Acceptée : tout se ferme, et rien de plus n'est écrit.
    modify(page, "9")
    menu_of(page, "Moyenne")
    choose(page, "Tout fermer")
    page.locator(".dialog button", has_text="Fermer sans enregistrer").click()
    assert tabs(page) == []
    assert [n for n in saved_vi(srv, "Demo", "Moyenne")["diagram"]["nodes"] if n["type"] == "const.f64"][0]["props"]["value"] == 8


def test_montrer_dans_l_arborescence_et_page_des_globales(app):
    srv, page = app
    open_vi(page, "Limites", "DemoVariables")
    # On replie le projet : la ligne du VI n'est plus à l'écran.
    page.locator('.tree-row.project[data-project="DemoVariables"] .tree-name').click()
    expect(page.locator('.tree-row.vi[data-project="DemoVariables"][data-vi="Limites"]')).to_have_count(0)
    menu_of(page, "Limites")
    choose(page, "Montrer dans l'arborescence")
    row = page.locator('.tree-row.vi[data-project="DemoVariables"][data-vi="Limites"]').first
    expect(row).to_be_visible()
    expect(row).to_have_class("tree-row vi active flash")

    # La page des variables globales a son onglet, et son menu : pas d'« Enregistrer », elle s'écrit seule.
    page.locator('.tree-row.globals[data-project="DemoVariables"]').click()
    expect(page.locator(".tab.active.page")).to_have_count(1)
    page.locator(".tab.active").click(button="right")
    expect(page.locator(".menu-item", has_text="Enregistrer")).to_have_count(0)
    choose(page, "Montrer dans l'arborescence")
    expect(page.locator('.tree-row.globals[data-project="DemoVariables"]')).to_have_class("tree-row vi globals active flash")
    page.locator(".tab.active").click(button="right")
    page.locator(".menu-item").first.click()                                         # « Fermer »
    assert tabs(page) == ["Main", "Limites"]
