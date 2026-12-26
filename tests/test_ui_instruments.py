"""La fenêtre des instruments (0.30), dans un navigateur piloté : la bibliothèque des profils, ce qu'elle
pose dans un VI, la console contre un instrument simulé, les profils personnels.

    python3 -m pytest tests/test_ui_instruments.py
"""
import json
import os

from playwright.sync_api import expect

from faux_instrument import FauxInstrument
from test_ui import app, browser, open_vi  # noqa: F401


def ouvrir(page, onglet="library"):
    """Ouvre la fenêtre (elle revient sur l'onglet de la dernière fois), puis l'onglet demandé."""
    page.locator("#btn-instruments").click()
    expect(page.locator(".inst-window")).to_be_visible()
    page.wait_for_selector('.iw-tabs button[aria-selected="true"]')
    page.locator(f'.iw-tabs button[data-tab="{onglet}"]').click()
    page.wait_for_selector(".iw-row" if onglet == "library" else ".ic-panel")


def commande(page, libelle):
    page.locator("#iw-results .iw-row", has_text=libelle).first.click()
    expect(page.locator(".iw-detail h4")).to_have_text(libelle)


def test_bibliotheque_recherche_et_parametres(app):
    srv, page = app
    ouvrir(page)
    ids = page.locator("#iw-profile option").evaluate_all("els => els.map(e => e.value)")
    assert set(ids) == {"scpi.generic", "feeltech.fy6900", "metrix.dox2040", "owon.xdm2041"}
    # Une recherche sans accents ni majuscules ; la catégorie et la vérification filtrent aussi.
    page.locator("#iw-search").fill("identification")
    expect(page.locator("#iw-results .iw-row")).to_have_count(1)
    expect(page.locator(".iw-detail .iw-template")).to_have_text("*IDN?")
    page.locator("#iw-search").fill("")
    # Un paramètre change la commande écrite ; une valeur qui ne convient pas la refuse.
    page.locator("#iw-profile").select_option("owon.xdm2041")
    page.locator("#iw-search").fill("cadence")
    commande(page, "Cadence")
    detail = page.locator(".iw-detail")
    expect(page.locator("#iw-preview")).to_have_value("RATE L")
    detail.locator(".iw-params select").select_option("F")
    expect(page.locator("#iw-preview")).to_have_value("RATE F")
    page.locator("#iw-search").fill("")
    page.locator("#iw-profile").select_option("feeltech.fy6900")
    page.locator("#iw-search").fill("régler amplitude")
    expect(page.locator("#iw-results .iw-row")).to_have_count(2)
    page.locator("#iw-results .iw-row").first.click()
    field = detail.locator(".iw-params input").first
    field.fill("abc")
    expect(detail.locator(".iw-problem")).to_contain_text("un nombre est attendu")
    expect(detail.get_by_role("button", name="Copier", exact=True)).to_be_disabled()
    field.fill("2.5")
    expect(detail.locator(".iw-problem")).to_have_text("")
    expect(page.locator("#iw-preview")).to_have_value("WMA2.5")
    page.locator("#iw-terminate").check()
    expect(page.locator("#iw-preview")).to_have_value("WMA2.5\\n")
    # Échap ferme la fenêtre ; elle se rouvre sur le même profil.
    page.keyboard.press("Escape")
    expect(page.locator(".inst-window")).to_have_count(0)
    ouvrir(page)
    expect(page.locator("#iw-profile")).to_have_value("feeltech.fy6900")


def test_poser_dans_le_vi(app):
    srv, page = app
    open_vi(page, "Main", "Demo")
    before = page.locator(".node").count()
    ouvrir(page)
    page.locator("#iw-profile").select_option("owon.xdm2041")
    commande(page, "Identification")
    page.locator(".iw-detail").get_by_role("button", name="Le bloc").click()
    expect(page.locator(".inst-window")).to_have_count(0)
    expect(page.locator(".node")).to_have_count(before + 1)
    # Le bloc posé montre sa commande sous son titre, et la garde dans ses propriétés.
    expect(page.locator(".caption-strip text")).to_have_text("*IDN?")
    expect(page.locator('#inspector [data-key="preset"]')).to_have_value("*IDN?")
    # « Ouvrir l'instrument » réglé d'après le profil : liste de choix, propriétés selon la liaison.
    ouvrir(page)
    page.locator(".iw-about").get_by_role("button", name="Poser « Ouvrir l'instrument »").click()
    expect(page.locator(".node")).to_have_count(before + 2)
    link = page.locator('#inspector [data-key="transport"]')
    expect(link).to_have_value("serial")
    expect(page.locator('#inspector [data-key="baud"]')).to_have_value("115200")
    expect(page.locator('#inspector [data-key="port"]')).to_have_count(0)
    link.select_option("tcp")
    expect(page.locator('#inspector [data-key="port"]')).to_have_count(1)
    expect(page.locator('#inspector [data-key="baud"]')).to_have_count(0)
    # Une commande générique ne se pose pas d'un clic en bloc ; en « Formater », ses entrées sont ses
    # paramètres.
    ouvrir(page)
    page.locator("#iw-profile").select_option("scpi.generic")
    page.locator("#iw-search").fill("tension programmée")
    commande(page, "Tension programmée")
    expect(page.locator(".iw-detail").get_by_role("button", name="Le bloc")).to_be_disabled()
    page.locator(".iw-detail").get_by_role("button", name="Un « Formater »").click()
    expect(page.locator(".node")).to_have_count(before + 3)
    expect(page.locator(".format-strip text").last).to_have_text("VOLT %.15g")


def test_console_avec_un_instrument_simule(app):
    srv, page = app

    def repond(cmd):
        if cmd == b"*IDN?":
            return b"FILAIRE,SIMULATEUR,1,0.30\n"
        if cmd == b"WMW1":
            return b"\n"
        if cmd == b"MULTI?":
            return b"un\ndeux\n"
        if cmd == b":WAV:DATA?":
            return b"#14\x00\n\xff\x01\n"
        return None

    with FauxInstrument(repond) as inst:
        ouvrir(page, "console")
        page.locator("#ic-link").select_option("tcp")
        page.locator("#ic-address").fill("127.0.0.1")
        page.locator("#ic-port").fill(str(inst.port))
        page.locator("#ic-timeout").fill("400")
        page.get_by_role("button", name="Connecter", exact=True).click()
        expect(page.locator(".iw-session")).to_have_text(f"connecté : 127.0.0.1:{inst.port}")
        expect(page.locator("#ic-link")).to_be_disabled()
        cmd = page.locator("#ic-command")
        cmd.fill("*IDN?")
        cmd.press("Enter")
        expect(page.locator(".ic-rx").last).to_contain_text("FILAIRE,SIMULATEUR,1,0.30\\n")
        page.locator("#ic-mode").select_option("ack")
        cmd.fill("WMW1")
        cmd.press("Enter")
        expect(page.locator(".ic-rx")).to_have_count(2)
        page.locator("#ic-mode").select_option("query")
        cmd.fill("MULTI?")
        cmd.press("Enter")
        expect(page.locator(".ic-rx").last).to_contain_text("un\\n")
        page.locator("#ic-mode").select_option("read")
        expect(cmd).to_be_disabled()
        page.locator(".ic-command").get_by_role("button", name="Envoyer").click()
        expect(page.locator(".ic-rx").last).to_contain_text("deux\\n")
        page.locator("#ic-mode").select_option("block")
        cmd.fill(":WAV:DATA?")
        cmd.press("Enter")
        expect(page.locator(".ic-rx").last).to_contain_text("bloc de 4 octets")
        page.locator("#ic-hex").check()
        expect(page.locator(".ic-rx").last).to_contain_text("[00 0A FF 01]")
        # Une question sans réponse : le délai, dit au journal ; la session reste ouverte.
        page.locator("#ic-mode").select_option("query")
        cmd.fill("RIEN?")
        cmd.press("Enter")
        expect(page.locator(".ic-error").last).to_contain_text("délai dépassé (400 ms sans réponse)")
        expect(page.locator(".iw-session")).to_have_class("iw-session on")
        # ↑ rappelle les commandes envoyées.
        cmd.fill("")
        cmd.press("ArrowUp")
        expect(cmd).to_have_value("RIEN?")
        cmd.press("ArrowUp")
        expect(cmd).to_have_value(":WAV:DATA?")
        # La session et le journal survivent à la fenêtre.
        page.keyboard.press("Escape")
        ouvrir(page, "console")
        expect(page.locator(".iw-session")).to_have_class("iw-session on")
        expect(page.locator(".ic-rx").first).to_contain_text("FILAIRE")
        page.get_by_role("button", name="Déconnecter").click()
        expect(page.locator(".iw-session")).to_have_text("déconnecté")
        expect(page.locator(".ic-info").last).to_contain_text("Session fermée.")
        assert inst.commands == [b"*IDN?", b"WMW1", b"MULTI?", b":WAV:DATA?", b"RIEN?"]


def test_profils_personnels(app):
    srv, page = app
    ouvrir(page)
    page.locator("#iw-profile").select_option("feeltech.fy6900")
    expect(page.get_by_role("button", name="Modifier", exact=True)).to_be_disabled()
    page.get_by_role("button", name="Dupliquer").click()
    expect(page.locator(".iw-editor h4")).to_have_text("Nouveau profil")
    page.locator(".iw-editor .iw-field", has_text="Nom").locator("input").fill("Mon générateur")
    page.locator(".iw-editor").get_by_role("button", name="Enregistrer").click()
    expect(page.locator("#iw-profile")).to_have_value("feeltech.fy6900.copie")
    expect(page.locator('#iw-profile optgroup[label="Profils personnels"] option')).to_have_count(1)
    saved = json.load(open(os.path.join(srv.workspace, ".instruments.json"), encoding="utf-8"))
    assert [p["name"] for p in saved] == ["Mon générateur"]
    # Une commande au modèle faux : le refus de l'outil s'affiche, rien n'est enregistré.
    page.get_by_role("button", name="Nouvelle commande").click()
    page.locator(".iw-editor .iw-field", has_text="Modèle").locator("input").fill("VOLT {tension}")
    page.locator(".iw-editor").get_by_role("button", name="Enregistrer").click()
    expect(page.locator(".iw-error")).to_contain_text("{tension}, qui n'est pas un paramètre déclaré")
    page.locator(".iw-editor .iw-field", has_text="Paramètres").locator("textarea").fill('[{"name": "tension", "type": "number", "example": "1.5"}]')
    page.locator(".iw-editor .iw-field", has_text="Identifiant").locator("input").fill("tension")
    page.locator(".iw-editor .iw-field", has_text="Libellé").locator("input").fill("Régler la tension")
    page.locator(".iw-editor").get_by_role("button", name="Enregistrer").click()
    expect(page.locator(".iw-editor")).to_have_count(0)
    page.locator("#iw-search").fill("Régler la tension")
    page.locator("#iw-results .iw-row").first.click()
    expect(page.locator("#iw-preview")).to_have_value("VOLT 1.5")
    saved = json.load(open(os.path.join(srv.workspace, ".instruments.json"), encoding="utf-8"))
    assert saved[0]["revision"] == 2 and saved[0]["commands"][-1]["id"] == "tension"
    # Supprimer le profil, après confirmation.
    page.get_by_role("button", name="Supprimer", exact=True).click()
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator('#iw-profile optgroup[label="Profils personnels"]')).to_have_count(0)
    assert json.load(open(os.path.join(srv.workspace, ".instruments.json"), encoding="utf-8")) == []


def test_la_fenetre_garde_le_clavier(app):
    """Fenêtre ouverte, la touche Suppr ne touche pas au diagramme qu'elle couvre."""
    srv, page = app
    open_vi(page, "Main", "Demo")
    page.locator(".node").first.click()
    count = page.locator(".node").count()
    ouvrir(page)
    page.locator("#iw-results .iw-row").first.click()
    page.keyboard.press("Delete")
    page.keyboard.press("Escape")
    expect(page.locator(".node")).to_have_count(count)
