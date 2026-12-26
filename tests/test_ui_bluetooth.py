"""La famille Bluetooth dans l'éditeur (0.54) : sa tuile après Wi-Fi, ses quatre groupes (deux de plus en 0.58, la
connexion GATT : tests/test_ui_gatt.py), son aide, la recherche de ses blocs ;
et l'exemple DemoBluetooth, exécuté depuis l'éditeur (ici, sans Bluetooth : la balise, sa distance, et « pas de
Bluetooth », que l'erreur dit).

    python3 -m pytest tests/test_ui_bluetooth.py
"""
import re

import pytest
from playwright.sync_api import expect

from test_ui import activate, app, browser, new_project, open_vi, run  # noqa: F401
from test_ui_execution import program_lines
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error

GROUPES = ["Appareils", "Annonces BLE", "Connexion GATT", "Mesures standard"]
BLOCS = ["Lister les adaptateurs Bluetooth", "Chercher les appareils Bluetooth", "Mesurer le RSSI d'un appareil", "Écouter les annonces BLE",
         "Lire un iBeacon", "Connecter un appareil BLE", "Lister les caractéristiques", "Lire une caractéristique", "Écrire une caractéristique",
         "Activer les notifications", "Attendre une notification", "Déconnecter l'appareil BLE", "Décoder la fréquence cardiaque",
         "Décoder un nombre IEEE 11073"]


def test_la_famille_bluetooth(app):
    """La tuile « Bluetooth » suit Wi-Fi et précède Instruments, son pictogramme (une balise : un point, un cercle, un cercle
    en pointillés) ; sa plaque a quatre groupes, quatorze blocs, dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la
    recherche trouve les blocs par les mots d'ailleurs (« dongle », « eddystone », « major ») comme par les siens."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    assert noms.index("Bluetooth") == noms.index("Wi-Fi") + 1 == noms.index("Instruments") - 1, noms
    icone = tile(page, "Bluetooth").locator("svg")
    expect(icone.locator("circle")).to_have_count(3)
    expect(icone.locator("circle.t-f64")).to_have_count(1)
    expect(icone.locator("path")).to_have_count(0)
    tile(page, "Bluetooth").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Bluetooth")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("14")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    assert plate(page).locator(".pose-name").all_inner_texts() == BLOCS
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="bluetooth"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Bluetooth$"))
    for texte in ("« Chercher les appareils Bluetooth »", "BlueZ", "WinRT", "Classique ou BLE", "iBeacon", "RSSI à 1 m", "bluetoothctl power on",
                  "Erreur −19"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("dongle", BLOCS[0]), ("découvrir", BLOCS[1]), ("proximité", BLOCS[2]), ("eddystone", BLOCS[3]), ("major", BLOCS[4]),
                      ("balise", BLOCS[4]), ("bluetooth", BLOCS[2])):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_l_exemple_s_execute(app):
    """DemoBluetooth, ouvert et exécuté depuis l'éditeur : la balise et ce qu'elle dit, la médiane, la distance, la
    proximité ; sans Bluetooth, « En cas d'erreur » le dit."""
    srv, page = app
    open_vi(page, "Main", project="DemoBluetooth")
    activate(page, "DemoBluetooth")
    expect_no_error(page)
    out = run(page)
    v = dict(l.split(" = ", 1) for l in program_lines(out))
    assert list(v) == ["UUID", "major", "minor", "puissance à 1 m (dBm)", "RSSI médian (dBm)", "distance (m)", "proximité", "adaptateurs",
                       "appareils vus", "Bluetooth", "annonces BLE", "iBeacon entendus"], out
    assert (v["UUID"], v["major"], v["minor"], v["RSSI médian (dBm)"], v["proximité"]) == ("5e1b2c3d-4a5b-4c6d-8e7f-90a1b2c3d4e5", "3", "258", "-68",
                                                                                              "proche"), out
    assert float(v["distance (m)"]) == pytest.approx(10 ** (9 / 22), rel=1e-12) and v["adaptateurs"] == "[]", out
    assert v["Bluetooth"].startswith("pas de Bluetooth : "), out
