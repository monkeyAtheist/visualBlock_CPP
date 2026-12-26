"""Les opérateurs dans l'éditeur (0.46) : l'arbre et la carte d'une classe montrent un opérateur par son symbole et le nom de
sa fonction, « opérateur + » ; la fiche d'un bloc qui l'applique le dit, et l'ouvre ; celle de l'opérateur dit quel bloc
l'applique, et sa fonction C++. « Ajouter un opérateur ▾ » sur la carte d'une classe ; ⊕ en ajoute une surcharge ;
glissé de l'arbre, il pose le bloc qui l'applique ; « Méthode » ne le propose pas. L'aide « Opérateurs ».

    python3 -m pytest tests/test_ui_operateurs.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import activate, app, browser, run, unfold  # noqa: F401
from test_ui_classes import membre
from test_ui_clusters import ouvre_types
from test_ui_variables import count_requests, idle


def vi_du_projet(srv, nom):
    with open(os.path.join(srv.workspace, "DemoOperateurs", nom + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def test_demo_operateurs_dans_l_editeur(app):
    """DemoOperateurs s'exécute depuis l'éditeur. L'arbre montre ses opérateurs par leur symbole ; la fiche d'« Additionner »
    sur deux vecteurs nomme l'opérateur qu'il applique, et l'ouvre ; la fiche de l'opérateur dit quel bloc l'applique, et sa
    fonction C++. « Méthode » ne propose pas d'opérateur."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoOperateurs")
    unfold(page, "DemoOperateurs")
    page.locator('.tree-row.vi[data-project="DemoOperateurs"][data-vi="Main"]').first.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoOperateurs / Main")
    out = run(page)
    for ligne in ("a + b = (4 ; 6)", "b - a = (2 ; 2)", "a × 2,5 = (2.5 ; 5)", "produit scalaire a · b = 11", "a égal à sa copie = true",
                  "a plus long que b = false", "Programme terminé (code 0)"):
        assert ligne in out, out
    # L'arbre : le constructeur, la méthode, puis les opérateurs dans l'ordre de leurs blocs ; deux « * », distingués par leur entrée.
    rows = page.locator('#tree .tree-row.member-row[data-project="DemoOperateurs"]')
    expect(rows.locator(".tree-name")).to_have_text(["Constructeur", "texte", "opérateur +", "opérateur -", "opérateur * (k)", "opérateur * (autre)",
                                                     "opérateur ==", "opérateur <"])
    expect(rows.locator(".member-icon")).to_have_text(["+", "ƒ", "+", "−", "×", "×", "=", "<"])
    expect(page.locator('#tree .tree-row.member-row[data-vi="Vecteur:Additionner"]')).to_have_attribute("title", "Opérateur + de la classe « Vecteur » : "
        "La somme de deux vecteurs. Glissez-le sur un diagramme pour poser « Additionner », qui l'applique.")
    # La fiche d'« Additionner » sur deux vecteurs.
    page.locator('.node[data-id="a1"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Additionner")
    expect(page.locator('#inspector [data-key="block-operator"]')).to_have_text(
        "Sur ces objets, il applique l'opérateur + de leur classe : « Additionner » de « Vecteur ».")
    page.locator('#inspector [data-key="open-operator"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoOperateurs / Vecteur:Additionner")
    expect(page.locator(".tab.active .tab-name")).to_have_text("opérateur +")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Opérateur + de la classe « Vecteur », projet « DemoOperateurs »")
    expect(page.locator('#inspector [data-key="vi-operator"]')).to_have_text(
        "« Additionner » l'applique à un objet « Vecteur », à gauche (x + y) : x est cet objet, y son entrée.")
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text(
        "flrt::Ref<flt::Vecteur> flt::Vecteur::operator+(const flrt::Ref<flt::Vecteur>& autre)")
    expect(page.locator('#inspector [data-key="member-access"]')).to_have_count(0)   # un opérateur est public
    # La fiche d'une surcharge d'un opérateur : ses autres surcharges.
    page.locator('#tree .tree-row.member-row[data-vi="Vecteur:Multiplier (2)"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoOperateurs / Vecteur:Multiplier (2)")
    expect(page.locator('#inspector [data-key="vi-overload"]')).to_have_text("Une surcharge de « opérateur * » ; son fichier : « Multiplier (2) ».")
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text("double flt::Vecteur::operator*(const flrt::Ref<flt::Vecteur>& autre)")
    # « Méthode » sur un vecteur : sa méthode « texte », pas ses opérateurs.
    page.locator('.tree-row.vi[data-project="DemoOperateurs"][data-vi="Main"]').first.click()
    page.locator('.node[data-id="t0"]').click()
    expect(page.locator('#inspector [data-key="class-method"] option')).to_have_text(["texte"])


def test_ajouter_un_operateur(app):
    """« Ajouter un opérateur ▾ » sur la carte d'une classe : l'opérateur choisi, ouvert aussitôt ; sa ligne, son symbole.
    ⊕ en ajoute une surcharge. Glissé de l'arbre, un opérateur pose le bloc qui l'applique. L'aide « Opérateurs » s'ouvre de
    la page des types."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoOperateurs")
    unfold(page, "DemoOperateurs")
    ouvre_types(page, "DemoOperateurs")
    page.locator('#page [data-key="t-add-op-t1"]').click()
    expect(page.locator(".menu .menu-item")).to_have_count(6)
    page.locator('.menu [data-key="t-op-t1-divise"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoOperateurs / Vecteur:Diviser")
    cree = membre(srv, "DemoOperateurs", "Vecteur", "Diviser")
    assert cree["operator"] == "/" and [v["name"] for v in cree["variables"]] == ["autre", "résultat"], cree
    ouvre_types(page, "DemoOperateurs")
    ligne = page.locator('#page .t-member[data-member="Diviser"]')
    expect(ligne.locator(".member-chip")).to_have_text("÷")
    expect(ligne.locator(".t-mname button.link")).to_have_text("opérateur /")
    expect(ligne.locator(".t-mrole select")).to_have_value("object")   # sa sorte (0.47) : opérateur, ou opérateur constant
    expect(ligne.locator("select")).to_have_count(2)   # sa sorte et sa virtualité ; il est public, sans choix
    # ⊕ devant « opérateur + » : une surcharge, ouverte aussitôt.
    page.locator('#page [data-key="m-overload-t1-Additionner"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoOperateurs / Vecteur:Additionner (2)")
    copie = membre(srv, "DemoOperateurs", "Vecteur", "Additionner (2)")
    assert copie["operator"] == "+" and "overload" not in copie, copie
    # Glissé de l'arbre sur un diagramme, « opérateur - » pose « Soustraire ».
    page.locator('.tree-row.vi[data-project="DemoOperateurs"][data-vi="Main"]').first.click()
    idle(page)
    avant = page.locator(".node").count()
    page.locator('#tree .tree-row.member-row[data-vi="Vecteur:Soustraire"]').drag_to(page.locator("#canvas"), target_position={"x": 160, "y": 300})
    expect(page.locator(".node")).to_have_count(avant + 1)
    expect(page.locator(".node.selected")).to_contain_text("−")
    # L'aide.
    ouvre_types(page, "DemoOperateurs")
    page.locator('#inspector .insp-links [data-help="operateurs"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text("Opérateurs")
    page.keyboard.press("Escape")
