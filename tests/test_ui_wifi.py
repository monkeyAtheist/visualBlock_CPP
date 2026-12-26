"""La famille Wi-Fi dans l'éditeur (0.53) : sa tuile après Son, ses trois groupes, son aide, la recherche de ses blocs ; et
l'exemple DemoWifi, exécuté depuis l'éditeur (ici, sans Wi-Fi : les calculs, et « pas de Wi-Fi », que l'erreur dit).

    python3 -m pytest tests/test_ui_wifi.py
"""
import re

from playwright.sync_api import expect

from test_ui import activate, app, browser, new_project, open_vi, run  # noqa: F401
from test_ui_execution import program_lines
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error

GROUPES = ["Réseaux", "Puissance et lissage", "Distance et position"]


def test_la_famille_wifi(app):
    """La tuile « Wi-Fi » suit Son et précède Instruments, son pictogramme (trois ondes autour d'un point) ; sa plaque a
    trois groupes, douze blocs, dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la recherche trouve les blocs
    par les mots d'ailleurs (« ssid », « milliwatt », « localiser ») comme par les siens."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    assert noms.index("Wi-Fi") == noms.index("Son") + 1 == noms.index("Bluetooth") - 1, noms   # le Bluetooth suit (0.54)
    expect(tile(page, "Wi-Fi").locator("svg path")).to_have_count(1)
    expect(tile(page, "Wi-Fi").locator("svg circle.t-f64")).to_have_count(1)
    tile(page, "Wi-Fi").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Wi-Fi")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("12")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert noms[:2] == ["Lister les interfaces Wi-Fi", "Lister les réseaux Wi-Fi"] and noms[-1] == "Position par trilatération", noms
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="wifi"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Wi-Fi$"))
    for texte in ("« Lister les réseaux Wi-Fi »", "Native Wifi", "nl80211", "BSSID", "log-distance", "Localisation", "Erreur −18"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("ssid", "Lister les réseaux Wi-Fi"), ("milliwatt", "dBm en mW"), ("localiser", "Position par trilatération"),
                      ("étalonner", "Calibrer le modèle"), ("médiane", "Lisser le RSSI"), ("adaptateur", "Lister les interfaces Wi-Fi"),
                      ("débit", "Réseau Wi-Fi connecté")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_l_exemple_s_execute(app):
    """DemoWifi, ouvert et exécuté depuis l'éditeur : le modèle calibré, la série lissée, la boucle, la position ; sans
    Wi-Fi, « En cas d'erreur » le dit."""
    srv, page = app
    open_vi(page, "Main", project="DemoWifi")
    activate(page, "DemoWifi")
    expect_no_error(page)
    out = run(page)
    v = dict(l.split(" = ", 1) for l in program_lines(out))
    assert list(v) == ["RSSI à 1 m (dBm)", "exposant n", "écart type (dB)", "médiane glissante", "lissé pas à pas (dBm)", "distances (m)",
                       "puissances reçues (mW)", "position x (m)", "position y (m)", "écart (m)", "interfaces", "réseaux vus", "Wi-Fi"], out
    assert float(v["exposant n"]) == pytest_approx(2.4626560276765) and v["interfaces"] == "[]", out
    assert abs(float(v["position x (m)"]) - 5) < 0.5 and abs(float(v["position y (m)"]) - 4) < 0.5, out
    assert v["Wi-Fi"].startswith("pas de Wi-Fi : aucune interface Wi-Fi"), out


def pytest_approx(x):
    import pytest
    return pytest.approx(x, abs=1e-9)
