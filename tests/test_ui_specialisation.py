"""La structure de spécialisation dans l'éditeur (0.57) : posée depuis la palette, avec un cadre pour les entiers et un cadre
par défaut ; ses propriétés règlent les sortes de type et les types précis du cadre affiché, le cadre par défaut, l'ordre des
cadres, et disent le cadre que garde chaque appel. La pastille de la légende donne les types des appels qui gardent le cadre
affiché ; un cadre qu'aucun ne garde est hachuré. Double-clic sur la légende : les types d'un coup. L'aide
« Structure de spécialisation ».

    python3 -m pytest tests/test_ui_specialisation.py
"""
import json
import os

from playwright.sync_api import expect

from test_core import node
from test_ui import activate, aide, app, browser, open_vi, place, run  # noqa: F401
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save
from test_ui_variables import count_requests, idle


def lien(i, a, pa, b, pb):
    return {"id": f"w{i}", "from": [a, pa], "to": [b, pb]}


def projet_spe(srv, page, *valeurs):
    """« Spe » : un VI générique « Gen », valeur → texte, encore vide ; Main l'appelle avec chacune des constantes données."""
    gen = ([node("r1", "var", 40, 160, var="valeur", access="read"), node("w1", "var", 640, 160, var="texte", access="write")], [],
           [{"id": "valeur", "name": "valeur", "type": "any", "scope": "in"}, {"id": "texte", "name": "texte", "type": "auto", "scope": "out"}])
    nodes, wires = [], []
    for k, (bloc, props) in enumerate(valeurs):
        nodes += [node(f"c{k}", bloc, 0, 100 * k, **props), node(f"s{k}", "subvi", 150, 100 * k, vi="Gen"), node(f"p{k}", "console.print", 350, 100 * k)]
        wires += [lien(10 * k + 1, f"c{k}", "out", f"s{k}", "valeur"), lien(10 * k + 2, f"s{k}", "texte", f"p{k}", "x")]
    prepared(srv, page, "Spe", {"Main": (nodes, wires), "Gen": gen})
    count_requests(page)   # après le rechargement de la page
    open_vi(page, "Gen", project="Spe")


def structure(page):
    return page.locator(".node.s-specialize")


def choisir(page):
    """Sélectionne la structure par le titre de sa légende."""
    structure(page).locator(".legend > text.nt-legend").first.click()
    idle(page)


def cadres(page):
    return page.locator('#inspector [data-key="shown"] option')


def saved(srv, project, vi):
    with open(os.path.join(srv.workspace, project, vi + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def test_demo_specialisation_dans_l_editeur(app):
    """DemoSpecialisation s'exécute depuis l'éditeur. Dans « Formater », la légende dit le cadre affiché et, sur sa
    pastille, les types des appels qui le gardent ; les propriétés de la structure, ses sortes de type et le cadre de
    chaque appel ; le « ? » ouvre l'aide « Structure de spécialisation »."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoSpecialisation")
    open_vi(page, "Main", project="DemoSpecialisation")
    out = run(page)
    for ligne in ("mot d'état : 0x002A", "tension : 5.432", "conforme : OK", "voie : « U_alim »", "seuils : [4.75, 5.25]", "Programme terminé (code 0)"):
        assert ligne in out, out
    open_vi(page, "Formater", project="DemoSpecialisation")
    sp = structure(page)
    expect(sp.locator(".frame-switch text")).to_have_text("entier")
    expect(sp.locator(".state-chip.types text")).to_have_text("T = U16")
    sp.locator(".frame-switch text").click()
    expect(sp.locator(".frame-switch text")).to_have_text("flottant")
    expect(sp.locator(".state-chip.types text")).to_have_text("T = DBL")
    choisir(page)
    expect(cadres(page)).to_have_text(["entier", "flottant", "booléen", "chaîne", "défaut"])
    expect(page.locator('#inspector [data-key="shown"]')).to_have_value("1")
    expect(page.locator('#inspector [data-kind="float"]')).to_be_checked()
    expect(page.locator('#inspector [data-kind="int"]')).not_to_be_checked()
    expect(page.locator('#inspector [data-key="specialize-default"]')).not_to_be_checked()
    appels = page.locator('#inspector [data-key="specialize-users"] .pin-note')
    expect(appels).to_have_text(["T = entier (U16) : cadre « entier »", "T = flottant (DBL) : cadre « flottant »",
                                 "T = booléen : cadre « booléen »", "T = chaîne : cadre « chaîne »",
                                 "T = tableau de flottants (DBL) : cadre « défaut »"])
    expect(page.locator('#inspector [data-key="specialize-users"] .insp-pin.current')).to_have_count(1)
    aide(page, "specialisation", "une spécialisation de la fonction par type")
    expect_no_error(page)


def test_poser_et_regler_une_specialisation(app):
    """Posée depuis la palette, la structure a un cadre « entier » et un cadre par défaut. Le cadre « entier » accepte aussi
    les flottants et le type précis u8 ; un type inconnu est refusé. Un cadre ajouté prend la première sorte de type libre,
    « booléen », et passe avant les autres ; il devient le cadre par défaut, et l'ancien, sans type, est signalé puis
    supprimé. Le VI s'enregistre au format 40."""
    srv, page = app
    projet_spe(srv, page, ("const.i32", {"value": 31}), ("const.f64", {"value": 2.5}))
    place(page, "Spécialisation", 250, 60)
    idle(page)
    sp = structure(page)
    expect(sp.locator(".frame-switch text")).to_have_text("entier")
    choisir(page)
    expect(cadres(page)).to_have_text(["entier", "défaut"])
    page.locator('#inspector [data-kind="float"]').check()
    idle(page)
    precis = page.locator('#inspector [data-key="specialize-types"]')
    precis.fill("f65")
    precis.press("Enter")
    expect(page.locator(".toast.error")).to_contain_text("« f65 » n'est ni une sorte de type")
    idle(page)
    page.locator('#inspector [data-key="specialize-types"]').fill("u8")
    page.locator('#inspector [data-key="specialize-types"]').press("Enter")
    idle(page)
    expect(cadres(page)).to_have_text(["entier, flottant, u8", "défaut"])
    page.locator('#inspector [data-key="frame-add"]').click()
    idle(page)
    expect(cadres(page)).to_have_text(["entier, flottant, u8", "booléen", "défaut"])
    expect(sp.locator(".frame-switch text")).to_have_text("booléen")
    page.locator('#inspector [data-key="frame-up"]').click()
    idle(page)
    expect(cadres(page)).to_have_text(["booléen", "entier, flottant, u8", "défaut"])
    expect(page.locator('#inspector [data-key="shown"]')).to_have_value("0")
    page.locator('#inspector [data-key="specialize-default"]').check()
    idle(page)
    expect(cadres(page)).to_have_text(["booléen, défaut", "entier, flottant, u8", "sans type"])
    expect(page.locator(".cart-cell.bad .cart-val")).to_contain_text("erreur")
    page.locator('#inspector [data-key="shown"]').select_option("2")
    idle(page)
    expect(page.locator("#inspector .insp-diag.error")).to_contain_text("n'accepte aucun type")
    page.locator("#inspector button", has_text="Supprimer ce cadre").click()
    idle(page)
    expect(cadres(page)).to_have_text(["booléen, défaut", "entier, flottant, u8"])
    # Les deux appels, un entier et un flottant, gardent le second cadre ; le premier n'est compilé pour aucun.
    page.locator('#inspector [data-key="shown"]').select_option("0")
    idle(page)
    expect(sp.locator(".state-chip.types text")).to_have_text("aucun appel")
    assert "idle" in sp.get_attribute("class").split()
    save(page)
    data = saved(srv, "Spe", "Gen")
    assert data["format"] == 40
    frames = next(n for n in data["diagram"]["nodes"] if n["type"] == "specialize")["frames"]
    assert [(f.get("values"), f.get("default")) for f in frames] == [(["bool"], True), (["int", "float", "u8"], None)]


def test_types_d_un_coup_et_menu(app):
    """Double-clic sur la légende : les types du cadre affiché se saisissent d'un coup, « chaîne, Mesure, défaut » ; une
    saisie fautive est refusée dans la boîte. Le clic droit sur le bord propose les réglages des cadres, et « Placer dans »
    met une sélection dans une spécialisation."""
    srv, page = app
    projet_spe(srv, page, ("const.string", {"value": "x"}))
    place(page, "Spécialisation", 250, 60)
    idle(page)
    sp = structure(page)
    sp.locator(".legend > text.nt-legend").first.dblclick()
    boite = page.locator(".dialog")
    expect(boite).to_contain_text("Types de ce cadre")
    champ = boite.locator("input")
    expect(champ).to_have_value("entier")
    champ.fill("chaîne, flottant, i8[]")
    boite.locator("button", has_text="Valider").click()
    idle(page)
    expect(sp.locator(".frame-switch text")).to_have_text("flottant, chaîne, i8[]")   # les sortes de type d'abord
    expect(sp.locator(".state-chip.types text")).to_have_text("T = abc")
    sp.locator(".legend > text.nt-legend").first.dblclick()
    champ = page.locator(".dialog input")
    champ.fill("chaîne, Machin")
    page.locator(".dialog button", has_text="Valider").click()
    expect(page.locator(".dialog")).to_contain_text("« Machin » n'est ni une sorte de type")
    page.locator(".dialog button", has_text="Annuler").click()
    # Le menu du bord.
    box = sp.locator("rect.grab").bounding_box()
    page.mouse.click(box["x"] + 3, box["y"] + box["height"] / 2, button="right")
    menu = page.locator(".menu")
    for item in ("Types de ce cadre…", "En faire le cadre par défaut", "Ajouter un cadre après", "Dupliquer ce cadre",
                 "Essayer ce cadre plus tôt", "Essayer ce cadre plus tard", "Supprimer ce cadre", "Retirer la spécialisation, garder ce cadre"):
        expect(menu.locator(".menu-item", has_text=item)).to_have_count(1)
    menu.locator(".menu-item", has_text="Ajouter un cadre après").click()
    idle(page)
    choisir(page)
    expect(cadres(page)).to_have_text(["flottant, chaîne, i8[]", "entier", "défaut"])
    # Une sélection placée dans une spécialisation, et refusée pour un sous-VI.
    page.locator('.node[data-id="r1"]').click(button="right")
    page.locator(".menu-item", has_text="Placer dans").hover()
    page.locator(".menu-item", has_text="Une spécialisation").click()
    idle(page)
    expect(structure(page)).to_have_count(2)
    nouvelle = structure(page).filter(has=page.locator('.node[data-id="r1"]'))
    nouvelle.locator(".legend > text.nt-legend").first.click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI à partir de ce bloc").click()
    expect(page.locator(".toast.error")).to_contain_text("La sélection contient une spécialisation")
