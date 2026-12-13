"""La famille « Signal » dans l'éditeur (0.27) : sa tuile du menu de pose, ses quatre groupes, les mots qui
mènent à ses blocs, et « Fenêtrer » posé, dont l'entrée « fenêtre » propose ses fenêtres à la constante
qu'on y crée.

    python3 -m pytest tests/test_ui_signal.py
"""
from playwright.sync_api import expect

from test_ui import app, browser, center, new_project, pin, place, run, wire  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_pose import names, open_pose, plate, tile
from test_ui_structures import expect_no_error
from test_core import node
from test_variables import show

BLOCKS = [
    "Sinusoïde", "Signal carré", "Signal triangulaire", "Dents de scie", "Bruit blanc gaussien", "Bruit blanc uniforme",
    "Transformée de Fourier", "Transformée de Fourier inverse", "Fenêtrer", "Spectre d'amplitude", "Fréquence dominante",
    "Filtre passe-bas", "Filtre passe-haut", "Filtre passe-bande", "Filtre coupe-bande", "Moyenne glissante", "Filtre médian", "Retirer la tendance",
    "Convolution", "Corrélation croisée",
]


def test_la_famille_signal_dans_le_menu_de_pose(app):
    srv, page = app
    new_project(page, "Banc")
    open_pose(page)
    tile(page, "Signal").click()
    expect(plate(page)).to_be_visible()
    assert plate(page).locator(".pose-head").all_inner_texts() == ["Signaux de test", "Fourier et spectre", "Filtres", "Convolution et corrélation"]
    assert names(plate(page)) == BLOCKS
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)
    # Les mots d'un banc de mesure mènent aux blocs.
    for word, block in (("fft", "Transformée de Fourier"), ("butterworth", "Filtre passe-bas"), ("notch", "Filtre coupe-bande"), ("pwm", "Signal carré"),
                        ("hanning", "Fenêtrer"), ("intercorrélation", "Corrélation croisée"), ("aberrantes", "Filtre médian"), ("bruit", "Bruit blanc gaussien")):
        pose = open_pose(page)
        page.keyboard.type(word)
        expect(pose.locator(".pose-item .pose-name").first).to_have_text(block)
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")


def test_fenetrer_propose_ses_fenetres(app):
    """« Fenêtrer » posé depuis le menu et câblé : « Créer une constante » sur son entrée « fenêtre » prend
    Hann, la première des cinq qu'elle propose ; un clic choisit Hamming, et le programme l'applique, le
    gain corrigé."""
    srv, page = app
    nodes = [node("x", "const.f64_array", 40, 60, value=[1, 1, 1, 1]), show("s", 560, 60)]
    prepared(srv, page, "Fenetres", {"Main": (nodes, [])})
    place(page, "Fenêtrer", 300, 60)
    nid = page.eval_on_selector_all(".node", "els => els.map(e => e.dataset.id)")[-1]
    wire(page, ("x", "out"), (nid, "x"))
    wire(page, (nid, "out"), ("s", "x"))
    page.mouse.click(*center(pin(page, nid, "w")), button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()
    expect(page.locator(".value-picker")).to_have_count(1)
    rows = page.locator(".value-picker .menu-item .var-name").all_inner_texts()
    assert rows == ['"Hann"', '"Hamming"', '"Blackman"', '"Flat top"', '"Rectangulaire"']
    expect(page.locator(".value-picker .menu-item.current .var-name")).to_have_text('"Hann"')
    page.locator(".value-picker .menu-item", has_text="Hamming").click()
    expect(page.locator(".value-picker")).to_have_count(0)
    expect(page.locator(".node .nt-value", has_text='"Hamming"')).to_have_count(1)
    expect_no_error(page)
    # Hamming sur quatre points, 0,08 0,54 1 0,54, divisé par son gain cohérent, 0,54.
    assert program_lines(run(page)) == ["[0.148148148148148, 1, 1.85185185185185, 1]"]
