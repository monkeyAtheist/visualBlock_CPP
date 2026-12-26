"""Nombres dans l'éditeur (0.39) : le type d'une constante (entiers de 8 à 64 bits, flottant simple), sa valeur
saisie et montrée dans ce type, la constante tableau d'octets, les variables et les globales de ces types, la
constante créée sur une broche, les conversions.

    python3 -m pytest tests/test_ui_nombres.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import app, browser, center, choose, new_project, open_vi, pin, place, saved_vi, wire  # noqa: F401
from test_ui_extraction import output
from test_ui_structures import expect_no_error, save
from test_ui_variables import count_requests, idle

ENTIERS = ["i32", "i8", "u8", "i16", "u16", "u32", "i64", "u64"]


def fiche(page, key):
    return page.locator(f'#inspector [data-key="{key}"]')


def saisit(page, key, text):
    """Remplit un champ de la fiche et valide."""
    champ = fiche(page, key)
    champ.fill(text)
    champ.press("Tab")


def valeur(page, nid):
    return page.locator(f'.node[data-id="{nid}"] .nt-value')


def choisit(page, nid):
    """Sélectionne un bloc, et attend que la fiche soit la sienne : elle se redessine un instant après le clic."""
    page.locator(f'.node[data-id="{nid}"]').click()
    expect(page.locator("#inspector .insp-ref")).to_contain_text(f"[{nid}]")


def test_le_type_d_une_constante(app):
    """Une constante entière est un I32 au départ ; sa fiche en fait un U8, un I8, un U64. Sa valeur se saisit et
    se montre dans ce type : bornée à la saisie, convertie quand le type change, dans sa largeur en hexadécimal.
    Deux octets s'additionnent en octet, et rebouclent."""
    srv, page = app
    new_project(page, "Essai")
    place(page, "Constante entière", 120, 120)         # n1
    place(page, "Constante entière", 120, 200)         # n2
    place(page, "Additionner", 320, 140)               # n3
    place(page, "Afficher", 480, 140)                  # n4
    for nid, texte in (("n1", "200"), ("n2", "100")):
        choisit(page, nid)
        assert fiche(page, "const-type").locator("option").evaluate_all("(els) => els.map((e) => e.value)") == ENTIERS
        expect(fiche(page, "const-type")).to_have_value("i32")
        fiche(page, "const-type").select_option("u8")
        saisit(page, "value", texte)
    wire(page, ("n1", "out"), ("n3", "x"))
    wire(page, ("n2", "out"), ("n3", "y"))
    wire(page, ("n3", "out"), ("n4", "x"))
    # Les fils d'un octet ont la couleur des entiers, et disent leur type.
    expect(page.locator(".wire.t-i32.t-u8")).to_have_count(3)
    assert output(page) == ["44"]                      # 200 + 100, sur 8 bits

    # La valeur dans son type : bornée à la saisie, montrée dans sa largeur.
    choisit(page, "n1")
    fiche(page, "int-base").select_option("hex")
    expect(valeur(page, "n1")).to_have_text("0xC8")
    saisit(page, "value", "300")
    expect(valeur(page, "n1")).to_have_text("0xFF")
    saisit(page, "value", "-3")
    expect(valeur(page, "n1")).to_have_text("0x00")
    saisit(page, "value", "0xFF")
    # Un autre type : la valeur le suit, ramenée dans ses bornes.
    fiche(page, "const-type").select_option("i8")
    expect(valeur(page, "n1")).to_have_text("0x7F")
    saisit(page, "value", "0xFF")                      # écrit sans signe : le motif de -1
    expect(valeur(page, "n1")).to_have_text("0xFF")
    fiche(page, "int-base").select_option("")
    expect(valeur(page, "n1")).to_have_text("-1")
    save(page)
    props = {n["id"]: n.get("props") for n in saved_vi(srv, "Essai", "Main")["diagram"]["nodes"]}
    assert props["n1"] == {"value": -1, "type": "i8"} and props["n2"] == {"value": 100, "type": "u8"}
    assert saved_vi(srv, "Essai", "Main")["format"] == 26

    # Un entier de 64 bits au-delà de ce qu'un nombre porte exactement : il s'enregistre en chiffres.
    fiche(page, "const-type").select_option("u64")
    saisit(page, "value", "18446744073709551615")
    expect(valeur(page, "n1")).to_have_text("18446744073709551615")
    choisit(page, "n2")
    fiche(page, "const-type").select_option("u64")
    assert output(page) == ["99"]                      # 2^64 - 1 + 100, sur 64 bits
    save(page)
    props = {n["id"]: n.get("props") for n in saved_vi(srv, "Essai", "Main")["diagram"]["nodes"]}
    assert props["n1"] == {"value": "18446744073709551615", "type": "u64"}
    # Revenue à l'I32, la constante ne dit plus son type.
    choisit(page, "n1")
    fiche(page, "const-type").select_option("i32")
    expect(valeur(page, "n1")).to_have_text("2147483647")
    choisit(page, "n2")
    fiche(page, "const-type").select_option("i32")
    save(page)
    props = {n["id"]: n.get("props") for n in saved_vi(srv, "Essai", "Main")["diagram"]["nodes"]}
    assert props["n1"] == {"value": 2147483647} and props["n2"] == {"value": 100}
    assert saved_vi(srv, "Essai", "Main")["format"] == 1


def test_octets_flottant_simple_et_variables(app):
    """Une constante tableau d'entiers devient un tableau d'octets ; une constante numérique, un flottant simple.
    Une variable, une globale se déclarent de ces types, et leur valeur initiale se saisit dans ce type."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    place(page, "Constante tableau d'entiers", 120, 100)       # n1
    place(page, "Afficher", 480, 100)                          # n2
    place(page, "Constante numérique", 120, 200)               # n3
    place(page, "Afficher", 480, 200)                          # n4
    choisit(page, "n1")
    assert fiche(page, "const-type").locator("option").evaluate_all("(els) => els.map((e) => e.value)") == [t + "[]" for t in ENTIERS]
    fiche(page, "const-type").select_option("u8[]")
    saisit(page, "value", "0x02 16; 300")
    fiche(page, "int-base").select_option("hex")
    expect(valeur(page, "n1")).to_have_text("[0x02; 0x10; 0xFF]")
    choisit(page, "n3")
    assert fiche(page, "const-type").locator("option").evaluate_all("(els) => els.map((e) => e.value)") == ["f64", "f32"]
    fiche(page, "const-type").select_option("f32")
    saisit(page, "value", "0,1")
    wire(page, ("n1", "out"), ("n2", "x"))
    wire(page, ("n3", "out"), ("n4", "x"))
    expect(page.locator(".wire.t-i32.t-u8.arr")).to_have_count(1)
    expect(page.locator(".wire.t-f64.t-f32")).to_have_count(1)
    assert output(page) == ["[2, 16, 255]", "0.1"]

    # Une sortie du VI prend le type de ce qu'on y écrit : la fiche le dit.
    pin(page, "n1", "out").click(button="right")
    choose(page, "Créer une sortie du VI", "trame")            # n5
    choisit(page, "n5")
    expect(page.locator("#inspector")).to_contain_text("Actuellement : tableau d'entiers (U8).")
    # Une variable déclarée : les nombres de la 0.39 sont dans la liste, après les types d'avant.
    place(page, "Variable", 120, 300, name="compteur")         # n6
    choisit(page, "n6")
    types = fiche(page, "dataType").locator("option").evaluate_all("(els) => els.map((e) => e.value)")
    assert types[:15] == ["auto", "f64", "i32", "bool", "string", "c64", "mat", "f32", "i8", "i16", "i64", "u8", "u16", "u32", "u64"]
    fiche(page, "dataType").select_option("u64")
    saisit(page, "var-default", "18446744073709551615")
    fiche(page, "var-base").select_option("hex")
    expect(fiche(page, "var-default")).to_have_value("0xFFFFFFFFFFFFFFFF")
    save(page)
    idle(page)
    variables = {v["name"]: v for v in saved_vi(srv, "Essai", "Main")["variables"]}
    assert variables["compteur"] == {"id": variables["compteur"]["id"], "name": "compteur", "type": "u64", "scope": "local",
                                      "default": "18446744073709551615", "base": "hex"}
    assert output(page) == ["[2, 16, 255]", "0.1", "trame = [2, 16, 255]"]

    # Une globale d'un de ces types.
    page.locator('#tree .tree-row[data-project="Essai"][data-page="globals"]').click()
    page.locator('#page [data-key="g-add"]').click()
    idle(page)
    page.locator('#page [data-key="g-type-g1"]').select_option("i16")
    idle(page)
    champ = page.locator('#page [data-key="g-default-g1"]')
    champ.fill("-40000")
    champ.press("Tab")
    idle(page)
    with open(os.path.join(srv.workspace, "Essai", "globals.json"), encoding="utf-8") as f:
        globale = json.load(f)["variables"][0]
    assert (globale["type"], globale["default"]) == ("i16", -32768)


def test_constante_sur_une_broche_et_conversions(app):
    """« Créer une constante » sur une broche lui donne son type : un I32 sur l'entrée encore libre d'un bloc de bits,
    un octet sur une entrée devenue octet. Les blocs « Vers entier » sont dans la famille Numérique ; une conversion
    faite d'office par un fil met un point sur la broche."""
    srv, page = app
    new_project(page, "Essai")
    place(page, "Et bit à bit", 360, 140)              # n1
    # L'entrée d'un bloc de bits ne prend que des entiers : libre, c'est un I32, et sa constante en est un.
    expect(page.locator('.pin.t-i32[data-node="n1"][data-pin="x"]')).to_have_count(1)
    page.mouse.click(*center(pin(page, "n1", "x")), button="right")
    choose(page, "Créer une constante")                # n2
    choisit(page, "n2")
    expect(fiche(page, "const-type")).to_have_value("i32")
    fiche(page, "const-type").select_option("u16")
    saisit(page, "value", "0x0FF0")
    # L'autre entrée est devenue un U16 avec le bloc : sa constante en est une.
    expect(page.locator('.pin.t-u16[data-node="n1"][data-pin="y"]')).to_have_count(1)
    page.mouse.click(*center(pin(page, "n1", "y")), button="right")
    choose(page, "Créer une constante")                # n3
    choisit(page, "n3")
    expect(fiche(page, "const-type")).to_have_value("u16")
    saisit(page, "value", "0xABCD")
    place(page, "Afficher", 560, 140)                  # n4
    wire(page, ("n1", "out"), ("n4", "x"))
    assert output(page) == [str(0x0FF0 & 0xABCD)]

    # Une conversion voulue : « Vers entier (U8) », arrondi et borné. D'office, par un fil : un point sur la broche.
    place(page, "Constante numérique", 120, 300)       # n5
    page.locator('.node[data-id="n5"]').dblclick()
    page.locator(".inline-edit").fill("300,7")
    page.keyboard.press("Enter")
    place(page, "Vers entier (U8)", 320, 290)          # n6
    place(page, "Afficher", 480, 290)                  # n7
    wire(page, ("n5", "out"), ("n6", "x"))
    wire(page, ("n6", "out"), ("n7", "x"))
    expect(page.locator(".pin.coerced")).to_have_count(0)
    place(page, "Variable", 320, 380, name="octet")    # n8 : une écriture
    choisit(page, "n8")
    fiche(page, "dataType").select_option("i8")
    wire(page, ("n5", "out"), ("n8", "in"))
    expect(page.locator('.pin.coerced[data-node="n8"]')).to_have_count(1)
    expect_no_error(page)
    assert output(page) == ["255", str(0x0FF0 & 0xABCD)]      # sans fil entre elles, la chaîne de gauche d'abord
    save(page)
    props = {n["id"]: n.get("props") for n in saved_vi(srv, "Essai", "Main")["diagram"]["nodes"]}
    assert props["n2"] == {"value": 0x0FF0, "type": "u16"} and props["n3"] == {"value": 0xABCD, "type": "u16"}
