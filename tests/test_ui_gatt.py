"""La connexion à un appareil BLE dans l'éditeur (0.58) : l'aide « Connexion BLE (GATT) », le « ? » de ses blocs, la
recherche ; le bloc proposé sur une broche « appareil BLE », et son fil ; le type « Appareil BLE » d'une variable et d'une
globale ; l'exemple DemoGatt, exécuté depuis l'éditeur (ici, sans Bluetooth : l'erreur le dit).

    python3 -m pytest tests/test_ui_gatt.py
"""
import re

from playwright.sync_api import expect

from test_core import node, wire as wire_
from test_ui import activate, aide, app, browser, new_project, open_vi, pin, place, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save
from test_ui_variables import add_global, expect_globals, gfield, inspector, open_globals, saved_after, select
from test_variables import rd, var


def test_aide_et_recherche(app):
    """L'aide a une rubrique « Connexion BLE (GATT) », après « Bluetooth » ; la recherche trouve les blocs par les mots
    d'ailleurs (« cardiofréquencemètre », « subscribe », « sfloat », « uart », « esp32 »)."""
    srv, page = app
    new_project(page, "AideGatt")
    page.locator("#btn-help").click()
    sujets = page.locator(".help-topic").evaluate_all("(els) => els.map((e) => e.dataset.topic)")
    assert sujets.index("gatt") == sujets.index("bluetooth") + 1, sujets
    page.locator('.help-topic[data-topic="gatt"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile(r"^Connexion BLE \(GATT\)$"))
    for texte in ("« Connecter un appareil BLE »", "Le GATT", "« 2A19 »", "Octets en nombres", "Attendre une notification", "IEEE 11073",
                  "6e400002-b5a3-f393-e0a9-e50e24dcca9e", "bluetoothctl pair", "Windows 10 (version 1703)", "Erreur −19"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("cardiofréquencemètre", "Décoder la fréquence cardiaque"), ("subscribe", "Activer les notifications"),
                      ("sfloat", "Décoder un nombre IEEE 11073"), ("uart", "Écrire une caractéristique"), ("esp32", "Connecter un appareil BLE"),
                      ("explorer", "Lister les caractéristiques")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_creer_depuis_une_broche(app):
    """Sur la broche « appareil BLE » d'un bloc, le menu propose « Connecter un appareil BLE », jamais de constante ; le
    bloc se pose et se câble ; le fil est bleu, fin, comme les références. Le « ? » d'un bloc de la connexion GATT ouvre sa
    rubrique d'aide. Un VI qui n'a que les blocs garde un format d'avant la 0.58."""
    srv, page = app
    new_project(page, "CreerBle")
    place(page, "Lire une caractéristique", 560, 120)               # n1
    assert page.locator('.pin.in[data-node="n1"][data-pin="ble"] title').text_content() == "appareil BLE : appareil BLE"
    pin(page, "n1", "ble").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    page.get_by_role("menuitem", name="Connecter un appareil BLE", exact=True).click()     # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    fil = page.locator(".wire.t-ble")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(23, 103, 176)")
    page.locator('.node[data-id="n1"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Lire une caractéristique")
    aide(page, "gatt", "« Lister les caractéristiques »")
    save(page)
    vi = saved_vi(srv, "CreerBle", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["bt.connect", "bt.read"]
    assert vi["format"] < 41


def test_le_type_appareil_ble(app):
    """Une variable peut être un appareil BLE : globale, jamais une constante ; locale, sans valeur à saisir (« appareil
    non connecté ») ; une file d'attente n'en contient pas ; le VI prend le format 41."""
    srv, page = app
    new_project(page, "Types58")
    open_globals(page, "Types58")
    g1 = add_global(page, "capteur", "ble")
    expect_globals(srv, "Types58", [{"id": "g1", "name": "capteur", "type": "ble"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::BleDevice capteur;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "bt.characteristics", 240, 30)]
    prepared(srv, page, "VariableBle", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "ble"))], [var("v1", "ceinture", "ble")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("ble")
    options = inspector(page, "dataType").locator("option").all_inner_texts()
    assert options[-1] == "Appareil BLE" and options[-3:-1] == ["Caméra", "Vidéo"], options
    expect(page.locator("#inspector")).to_contain_text("appareil non connecté")
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")
    assert conseil.startswith("Rien à saisir : il part non connecté. « Connecter un appareil BLE » le connecte."), conseil
    # Devenue une caméra, elle ne va plus sur la broche ; redevenue un appareil BLE, le VI s'enregistre au format 41.
    inspector(page, "dataType").select_option("camera")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "dataType").select_option("ble")
    expect_no_error(page)
    vi = saved_after(page, srv, "VariableBle")
    assert vi["variables"][0]["type"] == "ble" and vi["format"] == 41, (vi["variables"], vi["format"])
    inspector(page, "dataType").select_option("queue")
    elements = inspector(page, "itemType").locator("option").all_inner_texts()
    assert "Appareil BLE" not in elements, elements


def test_l_exemple_s_execute(app):
    """DemoGatt, ouvert et exécuté depuis l'éditeur : sans Bluetooth, « En cas d'erreur » le dit ; le reste garde ses
    valeurs de départ."""
    srv, page = app
    open_vi(page, "Main", project="DemoGatt")
    activate(page, "DemoGatt")
    expect_no_error(page)
    out = run(page)
    v = dict(l.split(" = ", 1) for l in program_lines(out))
    assert list(v) == ["appareil", "caractéristiques", "nom lu", "batterie (%)", "battements/min", "BLE"], out
    assert (v["caractéristiques"], v["battements/min"]) == ("0", "[]") and v["BLE"].startswith("pas de mesure : "), out
