"""Nœud de code C++ dans l'éditeur (0.10) : le poser, écrire son texte, régler ses broches, et voir revenir
sur la ligne fautive ce que dit le compilateur.

    python3 -m pytest tests/test_ui_code.py
"""
import os

from playwright.sync_api import expect

from test_code import code
from test_core import make_project, wire
from test_ui import activate, app, box_of, browser, choose, new_project, open_vi, pin, place, run, saved_vi, wire as pull  # noqa: F401
from test_ui_extraction import block, extract, output, pick, prepared
from test_ui_structures import expect_no_error, save
from test_variables import const, show


def editor(page):
    return page.locator("textarea.inline-edit.cpp")


def write(page, nid, text):
    """Double-clic sur le nœud, remplace son texte, valide par Ctrl+Entrée."""
    block(page, nid).dblclick()
    editor(page).fill(text)
    page.keyboard.press("Control+Enter")
    expect(editor(page)).to_have_count(0)


def node_of(vi, nid):
    return next(n for n in vi["diagram"]["nodes"] if n["id"] == nid)


def pin_dialog(page, name=None, nature=None, shape=None, ok=True):
    """La boîte « nom et type » d'une broche."""
    dialog = page.locator(".dialog")
    expect(dialog).to_be_visible()
    if name is not None:
        dialog.locator('[data-key="pin-name"]').fill(name)
    if nature is not None:
        dialog.locator('[data-key="dataType"]').select_option(nature)
    if shape is not None:
        dialog.locator('[data-key="shape"]').select_option(shape)
    if ok:
        dialog.locator("button[type=submit]").click()


def a_node(srv, page, text="y = 2 * x;", name="Code", **more):
    """Un projet : 12 → nœud de code (x → y) → Afficher."""
    nodes = [const("n1", "f64", 12, 40, 70), code("n2", 180, 40, text, [("p1", "x", "f64")], [("p2", "y", "f64")], **more), show("n3", 560, 60)]
    wires = [wire(1, ("n1", "out"), ("n2", "p1")), wire(2, ("n2", "p2"), ("n3", "x"))]
    prepared(srv, page, name, {"Main": (nodes, wires)})


# --- poser, écrire, exécuter ---------------------------------------------------------------------

def test_poser_ecrire_et_executer(app):
    """Le nœud vient de la palette avec une entrée x, une sortie y et « y = 2 * x; ». Un double-clic ouvre
    son texte ; Ctrl+Entrée le valide."""
    srv, page = app
    new_project(page, "Gain")
    place(page, "Constante numérique", 60, 100)          # n1
    place(page, "Nœud de code C++", 180, 80)             # n2
    place(page, "Afficher", 560, 100)                    # n3
    block(page, "n1").dblclick()
    page.locator(".inline-edit").fill("21")
    page.keyboard.press("Enter")
    pull(page, ("n1", "out"), ("n2", "p1"))
    pull(page, ("n2", "p2"), ("n3", "x"))
    expect_no_error(page)
    assert output(page) == ["42"]

    write(page, "n2", "// au carré, puis une unité de plus\ny = x * x + 1;")
    expect(block(page, "n2").locator(".code-text .nt-code").nth(1)).to_have_text("y = x * x + 1;")
    assert output(page) == ["442"]

    save(page)
    vi = saved_vi(srv, "Gain", "Main")
    assert vi["format"] == 10
    n = node_of(vi, "n2")
    assert (n["type"], n["w"], n["h"]) == ("code", 280, 140)
    assert n["props"] == {"text": "// au carré, puis une unité de plus\ny = x * x + 1;",
                          "inputs": [{"id": "p1", "name": "x", "type": "f64"}], "outputs": [{"id": "p2", "name": "y", "type": "f64"}]}
    # Annuler rend l'ancien texte ; le nœud se copie avec son texte et ses broches.
    page.keyboard.press("Control+z")
    expect(block(page, "n2").locator(".code-text .nt-code").first).to_have_text("y = 2 * x;")
    page.keyboard.press("Control+y")
    block(page, "n2").click()
    page.keyboard.press("Control+d")
    expect(page.locator(".node.k-code")).to_have_count(2)
    expect(block(page, "n4").locator(".code-text .nt-code").nth(1)).to_have_text("y = x * x + 1;")


def test_clavier_dans_le_texte(app):
    """Tab indente, Maj+Tab désindente, Entrée garde le retrait et en ajoute un après « { » ; Échap abandonne."""
    srv, page = app
    a_node(srv, page)
    block(page, "n2").dblclick()
    ed = editor(page)
    expect(ed).to_be_focused()
    ed.fill("")
    page.keyboard.type("if (x > 0) {")
    page.keyboard.press("Enter")
    page.keyboard.type("y = x;")
    page.keyboard.press("Enter")
    page.keyboard.press("Shift+Tab")
    page.keyboard.type("}")
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    page.keyboard.type("y += 1;")
    assert ed.input_value() == "if (x > 0) {\n    y = x;\n}\n    y += 1;"
    # Maj+Tab sur plusieurs lignes sélectionnées : chacune perd un retrait.
    page.keyboard.press("Control+a")
    page.keyboard.press("Shift+Tab")
    assert ed.input_value() == "if (x > 0) {\ny = x;\n}\ny += 1;"
    page.keyboard.press("Control+Enter")
    assert output(page) == ["13"]
    # Échap : ce qui a été tapé est abandonné.
    block(page, "n2").dblclick()
    editor(page).fill("y = 0;")
    page.keyboard.press("Escape")
    expect(editor(page)).to_have_count(0)
    assert output(page) == ["13"]
    # F5 depuis le texte : il est validé, puis le programme part.
    block(page, "n2").dblclick()
    editor(page).fill("y = x + 0.5;")
    page.keyboard.press("F5")
    expect(editor(page)).to_have_count(0)
    expect(page.locator("#console-out")).to_contain_text("12.5", timeout=60000)   # et non le « 13 » de l'exécution précédente


def test_enregistrer_depuis_une_saisie_sur_place(app):
    """Ctrl+S pendant qu'on écrit, dans le texte d'un nœud de code comme dans un commentaire : la saisie est
    validée, puis le VI est enregistré. (Le raccourci restait au navigateur jusqu'à la 0.9.)"""
    srv, page = app
    a_node(srv, page)
    block(page, "n2").dblclick()
    editor(page).fill("y = x - 2;")
    page.keyboard.press("Control+s")
    expect(editor(page)).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert node_of(saved_vi(srv, "Code", "Main"), "n2")["props"]["text"] == "y = x - 2;"
    place(page, "Commentaire", 200, 300)                 # n4
    block(page, "n4").dblclick()
    page.locator("textarea.inline-edit").fill("à revoir")
    page.keyboard.press("Control+s")
    expect(page.locator("textarea.inline-edit")).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert node_of(saved_vi(srv, "Code", "Main"), "n4")["props"]["text"] == "à revoir"


# --- broches --------------------------------------------------------------------------------------

def test_ajouter_renommer_et_retirer_une_broche(app):
    srv, page = app
    a_node(srv, page, w=420)
    # Une entrée de plus : son nom est celui d'une variable C++, et il est vérifié à la saisie.
    block(page, "n2").click(button="right")
    choose(page, "Ajouter une entrée…")
    dialog = page.locator(".dialog")
    expect(dialog.locator('[data-key="pin-name"]')).to_have_value("x2")
    for bad, said in [("2x", "Un nom de variable C++"), ("été", "Un nom de variable C++"), ("for", "« for » est un mot du C++"),
                      ("x", "Une autre broche de ce nœud porte déjà ce nom."), ("", "Il faut un nom")]:
        pin_dialog(page, name=bad)
        expect(dialog.locator(".field-error")).to_contain_text(said)
    pin_dialog(page, name="gain", nature="i32")
    expect(dialog).to_have_count(0)
    expect(block(page, "n2").locator(".pin-name").nth(1)).to_have_text("gain")
    # Elle n'est pas câblée : l'analyse le dit. Une constante créée depuis la broche y remédie.
    expect(page.locator(".cart-cell .cart-val").last).to_have_text("1 erreur")
    pin(page, "n2", "p3").click(button="right")
    choose(page, "Créer une constante")
    expect_no_error(page)
    write(page, "n2", "y = gain * x;   // x fois le gain")
    assert output(page) == ["0"]

    # Renommer : le texte suit, là où c'est du code. Un commentaire garde ses mots.
    pin(page, "n2", "p1").click(button="right")
    choose(page, "Nom et type de la broche…")
    pin_dialog(page, name="tension")
    expect(block(page, "n2").locator(".code-text .nt-code").first).to_have_text("y = gain * tension;   // x fois le gain")
    expect_no_error(page)

    # Une sortie de plus, d'un autre type : un tableau d'entiers.
    block(page, "n2").click(button="right")
    choose(page, "Ajouter une sortie…")
    pin_dialog(page, name="liste", nature="i32", shape="1")
    save(page)
    props = node_of(saved_vi(srv, "Code", "Main"), "n2")["props"]
    assert props["inputs"] == [{"id": "p1", "name": "tension", "type": "f64"}, {"id": "p3", "name": "gain", "type": "i32"}]
    assert props["outputs"] == [{"id": "p2", "name": "y", "type": "f64"}, {"id": "p4", "name": "liste", "type": "i32[]"}]

    # Descendre une broche change son rang sur le bord ; la retirer emporte son fil.
    pin(page, "n2", "p1").click(button="right")
    choose(page, "Descendre")
    expect(block(page, "n2").locator(".pin-name").first).to_have_text("gain")
    wires_before = page.locator(".wire").count()
    pin(page, "n2", "p1").click(button="right")
    choose(page, "Retirer cette broche")
    expect(page.locator(".wire")).to_have_count(wires_before - 1)
    save(page)
    props = node_of(saved_vi(srv, "Code", "Main"), "n2")["props"]
    assert [p["id"] for p in props["inputs"]] == ["p3"]
    # Le texte nomme encore « tension », qui n'existe plus : c'est le compilateur qui le dira, sur sa ligne.
    run(page)
    page.locator('button[data-tab="errors"]').click()
    expect(page.locator("#pane-errors .diag.error")).to_contain_text("Compilation, ligne 1 :")
    expect(page.locator("#pane-errors .diag.error")).to_contain_text("tension")


def test_proprietes_titre_et_dimensions(app):
    """La fiche du nœud règle son titre et ouvre ses broches ; le coin bas droit le redimensionne."""
    srv, page = app
    a_node(srv, page, text="\n".join(f"y = x + {k};" for k in range(12)))
    block(page, "n2").click()
    panel = page.locator("#inspector")
    expect(panel.locator(".insp-title")).to_have_text("Nœud de code C++")
    panel.locator('[data-key="code-title"]').fill("Décalage")
    panel.locator('[data-key="code-title"]').press("Enter")
    expect(block(page, "n2").locator(".nt-title")).to_have_text("Décalage")
    # Douze lignes dans un cadre de 140 : sept se voient, le reste s'annonce.
    expect(block(page, "n2").locator(".code-text .nt-code.more")).to_have_text("+ 5 lignes")
    grip = box_of(block(page, "n2").locator(".resize .hit"))
    page.mouse.move(grip["x"] + 9, grip["y"] + 9)
    page.mouse.down()
    page.mouse.move(grip["x"] + 60, grip["y"] + 70, steps=4)
    page.mouse.move(grip["x"] + 109, grip["y"] + 109, steps=4)
    page.mouse.up()
    expect(block(page, "n2").locator(".code-text .nt-code.more")).to_have_count(0)
    # Il ne se réduit pas en deçà de ce que demandent son titre et ses broches.
    grip = box_of(block(page, "n2").locator(".resize .hit"))
    page.mouse.move(grip["x"] + 9, grip["y"] + 9)
    page.mouse.down()
    page.mouse.move(grip["x"] - 200, grip["y"] - 150, steps=4)
    page.mouse.move(grip["x"] - 391, grip["y"] - 291, steps=4)
    page.mouse.up()
    save(page)
    n = node_of(saved_vi(srv, "Code", "Main"), "n2")
    assert (n["w"], n["h"]) == (160, 80) and n["props"]["title"] == "Décalage"
    # Une broche s'ouvre depuis la fiche.
    block(page, "n2").click()
    panel.locator(".insp-pin.pick", has_text="x").click()
    pin_dialog(page, name="entree")
    expect(block(page, "n2").locator(".pin-name").first).to_have_text("entree")
    assert output(page) == ["23"]


# --- erreurs ------------------------------------------------------------------------------------

def test_erreur_du_compilateur_sur_la_ligne(app):
    """Le compilateur refuse la ligne 3 : l'erreur est dans la liste avec sa ligne, le nœud est marqué, la
    ligne surlignée. Un clic sur l'erreur ouvre le texte, cette ligne sélectionnée. Corrigée, elle s'efface."""
    srv, page = app
    a_node(srv, page, text="double k = 3;\n\ny = x * coef;\ny += k;")
    expect_no_error(page)                                 # l'analyse n'y voit rien : c'est du C++ bien formé
    text = run(page)
    assert "Échec de la compilation" in text and "L'erreur du compilateur est signalée sur son bloc : voir l'onglet Erreurs." in text
    expect(page.locator("#err-count")).to_have_text("1")
    page.locator('button[data-tab="errors"]').click()
    diag = page.locator("#pane-errors .diag.error")
    expect(diag).to_have_count(1)
    expect(diag).to_contain_text("Compilation, ligne 3 :")
    expect(diag).to_contain_text("coef")
    expect(block(page, "n2")).to_have_class("node k-code error")
    fault = block(page, "n2").locator(".code-fault.error")
    expect(fault).to_have_count(1)
    line = box_of(block(page, "n2").locator(".code-text .nt-code", has_text="y = x * coef;"))
    assert abs(box_of(fault)["y"] + box_of(fault)["height"] / 2 - (line["y"] + line["height"] / 2)) < 4
    expect(page.locator(".cart-cell .cart-val").last).to_have_text("1 erreur")

    diag.click()
    ed = editor(page)
    expect(ed).to_be_focused()
    assert ed.evaluate("t => t.value.slice(t.selectionStart, t.selectionEnd)") == "y = x * coef;"
    page.keyboard.type("y = x * k;")
    page.keyboard.press("Control+Enter")
    # Le diagramme a changé depuis la compilation : son erreur ne vaut plus.
    expect(page.locator("#pane-errors .diag")).to_have_count(0)
    expect(block(page, "n2").locator(".code-fault")).to_have_count(0)
    expect_no_error(page)
    assert output(page) == ["39"]


def test_erreur_dans_un_bloc_voisin_et_avertissement_du_projet(app):
    """Deux nœuds de code, dont un seul fautif : l'autre reste net. Une erreur d'édition de liens n'appartient
    à aucun bloc : elle est au projet, et reste jusqu'à la compilation suivante."""
    srv, page = app
    nodes = [const("n1", "f64", 2, 40, 70), code("n2", 180, 40, "y = x + 1;", [("p1", "x", "f64")], [("p2", "y", "f64")]),
             code("n3", 520, 40, "extern double ailleurs(double);\ny = ailleurs(x);", [("p1", "x", "f64")], [("p2", "y", "f64")]), show("n4", 880, 60)]
    wires = [wire(1, ("n1", "out"), ("n2", "p1")), wire(2, ("n2", "p2"), ("n3", "p1")), wire(3, ("n3", "p2"), ("n4", "x"))]
    prepared(srv, page, "Liens", {"Main": (nodes, wires)})
    run(page)
    page.locator('button[data-tab="errors"]').click()
    diag = page.locator("#pane-errors .diag.error")
    expect(diag).to_have_count(1)
    expect(diag.locator(".diag-vi")).to_have_text("Projet")
    expect(diag).to_contain_text("Compilation : ")
    expect(diag).to_contain_text("ailleurs")
    expect(page.locator(".node.error")).to_have_count(0)
    # Déplacer un bloc ne l'efface pas : elle ne tient à aucun VI.
    block(page, "n4").click()
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(400)
    expect(diag).to_have_count(1)
    # La compilation suivante, corrigée, l'emporte.
    write(page, "n3", "y = x * 10;")
    assert output(page) == ["30"]
    expect(page.locator("#pane-errors .diag")).to_have_count(0)


def test_accolade_depareillee(app):
    """Une accolade fermée en trop sortirait le texte de sa fonction : l'analyse le dit, avec la ligne, sans
    attendre le compilateur."""
    srv, page = app
    a_node(srv, page)
    write(page, "n2", "y = x;\n}\n")
    page.locator('button[data-tab="errors"]').click()
    diag = page.locator("#pane-errors .diag.error")
    expect(diag).to_contain_text("Ligne 2 : « } » ferme une accolade que ce code n'a pas ouverte.")
    expect(block(page, "n2").locator(".code-fault.error")).to_have_count(1)
    diag.click()
    assert editor(page).evaluate("t => t.value.slice(t.selectionStart, t.selectionEnd)") == "}"
    page.keyboard.press("Backspace")
    page.keyboard.press("Control+Enter")
    expect_no_error(page)


def test_un_noeud_de_code_part_dans_un_sous_vi(app):
    """Un nœud de code se prend dans une sélection comme un autre bloc."""
    srv, page = app
    a_node(srv, page, text="y = x / 4;")
    pick(page, ["n1", "n2"])
    extract(page, "n2", "Quart")
    expect_no_error(page)
    assert output(page) == ["3"]
    sub = saved_vi(srv, "Code", "Quart")
    assert sub["format"] == 10 and [n["type"] for n in sub["diagram"]["nodes"]].count("code") == 1
