"""Le cadre web d'une IHM (après la 0.62), à l'écran, joué par Chromium : une page HTML entière, avec ses styles et ses scripts, dans un
encadré.

Dans la fenêtre d'un programme : ce que montre chaque sorte de texte — un fichier de la vue ou du disque, un site, du HTML —, ce qui
se dit d'une page qui manque ; ce qui sépare la page du programme, dont elle ne lit rien ; un fichier qu'on récrit ; ce que le
diagramme écrit, sans que la page clignote ; ses réglages, changés sans la refaire ; le thème ; le clavier qui y entre et en sort ;
d'autres fenêtres ; l'échelle de l'écran ; l'exemple livré. Sur la face-avant d'un VI, dans l'éditeur et dans son programme. Dans
l'onglet « IHM » : la palette, la fiche, le format du modèle, l'aperçu, la vue d'une fenêtre de bureau. L'aide.

Le diagramme et ce que le cœur en fait : tests/test_cadre_web.py ; ce qui donne les pages : tests/test_frame_transport.py ; la fenêtre de
bureau : tests/test_vue_bureau_cadre_web.py.

    python3 -m pytest tests/test_ui_cadre_web.py
"""
import http.server
import json
import os
import pathlib
import re
import shutil
import threading

import pytest
from playwright.sync_api import expect

from harness import ROOT, chromium_des_essais
from test_cadre_web import CADRES, CARTES, FICHIERS, cadre, diagramme, programme_des_pages
from test_core import cli, node, wire
from test_evenements import FERMEE, STOP, cadre as volet, change, fin, structure, tourne
from test_face_avant import projet
from test_gestes import geste
from test_ihm import Ihm, avec_ihm
from test_methodes import methode
from test_proprietes import prop
from test_ui import app, browser, saved_vi  # noqa: F401
from test_ui_face_avant import choisit as choisit_sur, ecrit, face, item, modifier, utiliser
from test_ui_structures import save
from test_ui_vue_apercu import apercu
from test_ui_vue_dessinee import canevas, choisit, dessine_dans, element, enregistre, fiche, pose, regle, sur_le_disque
from test_ui_vue_reprise import reprend
from test_ui_vue_style import montre
from test_ui_vue_web import atelier, fenetre, ferme, sans_fenetre  # noqa: F401
from test_variables import const, rd, var, wr
from test_vue_web import vue

# --- un site, et le programme de ces essais ---------------------------------------------------------------------------------------


class Site(http.server.BaseHTTPRequestHandler):
    """Un site d'une autre adresse, qui note ce qu'on lui demande. « /refuse » ne veut pas être dans un cadre."""

    def do_GET(self):
        self.server.vues.append((self.path, dict(self.headers)))
        corps = "<!DOCTYPE html><meta charset=utf-8><title>Site</title><body style='background:#eef'><h2>Un site</h2><p id=dit>par son serveur</p>".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        if self.path == "/refuse":
            self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def site():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    s.vues = []
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()


ALLURE = {"ink": "#803010", "fill": "#fff4d0", "font": "mono", "size": 17, "italic": True, "border": "#204080", "borderWidth": 3, "radius": 12}
AUTRES = [{"id": "va_dedans", "kind": "goto", "to": "#Dedans", "text": "Dedans", "x": 780, "y": 430, "w": 70}, {"id": "va_apart", "kind": "goto", "to": "#Apart", "text": "À part", "x": 855, "y": 430, "w": 70},
          *[e for nom, parent in (("Dedans", {"parent": "!main"}), ("Apart", {})) for e in (
              {"id": nom, "kind": "popup", **parent, "x": 0, "y": 600 if parent else 900, "w": 360, "h": 220}, {**cadre("f_" + nom, 10, 10, w=340, h=90, url="aide/suite.html"), "in": nom},
              {**cadre("v_" + nom, 10, 110, w=340, h=90, var="page"), "in": nom})]]


def des_cadres(port):
    """Les cadres de CADRES, dont celui d'un site, à son adresse ; celui de la variable prend une allure à lui."""
    return [{**c, "url": f"http://127.0.0.1:{port}/"} if c["id"] == "site" else {**c, **ALLURE} if c["id"] == "vivant" else c for c in CADRES]


@pytest.fixture(scope="module")
def programme(tmp_path_factory, site):
    d = programme_des_pages(tmp_path_factory.mktemp("pages"), "Pages", "web", [*des_cadres(site.server_address[1]), *AUTRES], theme="system")
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Pages")


NOTE = "<!DOCTYPE html><meta charset=utf-8><title>Notes</title><p id=dit>une note du disque</p><img src='rond.svg'>"


def depuis(tmp_path, programme):
    """Le programme, lancé de ce dossier, où « notes/essai.html » l'attend."""
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "essai.html").write_text(NOTE, encoding="utf-8")
    (tmp_path / "notes" / "rond.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" width="30" height="30"><circle cx="5" cy="5" r="5" fill="#2060c0"/></svg>')
    lance = tmp_path / "lance"
    lance.write_text(f"#!/bin/sh\ncd '{tmp_path}' && exec '{programme}' \"$@\"\n")
    lance.chmod(0o755)
    return str(lance)


@pytest.fixture
def ouvre(programme, fenetre, tmp_path):  # noqa: F811
    lance = depuis(tmp_path, programme)

    def ouvrir(*args, **options):
        i, page, problemes = fenetre(lance, *args, largeur=940, hauteur=560, **options)
        expect(dedans(page, "fixe").locator("#dit")).to_have_text("écrit par son script")
        return i, page, problemes
    return ouvrir


def balise(page, nom):
    """La balise de la page qu'un cadre montre."""
    return element(page, nom).locator(".fe-web-page")


def dedans(page, nom):
    """Ce qu'il y a dans la page d'un cadre."""
    return element(page, nom).frame_locator(".fe-web-page:not(.coming)")


def cadre_de(page, nom):
    """La page d'un cadre, où l'on peut exécuter un script : celle qui est là quand on le demande."""
    return balise(page, nom).last.element_handle().content_frame()


# La fenêtre est occupée quatre dixièmes de seconde dès qu'une page a son cadre ; et chaque page note ce qu'elle mesure en arrivant.
OCCUPEE = """
if (window === top) {
  new MutationObserver((changes) => {
    if (!changes.some((c) => [...c.addedNodes].some((n) => n.matches?.('.fe-web-page')))) return;
    for (const t0 = performance.now(); performance.now() - t0 < 400;);
  }).observe(document, { childList: true, subtree: true });
} else addEventListener('load', () => { window.enArrivant = [innerWidth, document.documentElement.clientWidth, document.body.getClientRects().length]; });
"""


def note(page, nom):
    """Ce qu'il dit d'une page qui manque."""
    return element(page, nom).locator(".fe-web-note")


def ecrit_page(page, texte):
    """Fait écrire ce texte par le diagramme dans la variable « page »."""
    saisie = element(page, "dit").locator("textarea")
    saisie.fill(texte)
    saisie.press("Tab")


# --- ce que montre un cadre --------------------------------------------------------------------------------------------------------

def test_ce_que_montre_chaque_cadre(ouvre, site):
    """Une page de la vue, avec sa feuille de style, son script et son image ; une page du disque ; un site ; une page qui manque, qu'on
    dit ; rien, quand rien n'est dit. La page remplit son cadre, à l'intérieur de la bordure."""
    _, page, _ = ouvre()
    expect(dedans(page, "disque").locator("#dit")).to_have_text("une note du disque")
    expect(dedans(page, "site").locator("#dit")).to_have_text("par son serveur")
    expect(note(page, "absent")).to_have_text(re.compile("^« tard.html » est introuvable : ni dans la vue, ni dans /"))
    # Dans un petit cadre, ce message se lit depuis son début : c'est sa fin qui n'y tient pas.
    page.evaluate("() => Object.assign(document.getElementById('absent').style, { width: '110px', height: '90px' })")
    assert note(page, "absent").evaluate("(e) => { const r = document.createRange(); r.selectNodeContents(e); return [e.scrollHeight > e.clientHeight, r.getClientRects()[0].top - e.getBoundingClientRect().top]; }") == [True, pytest.approx(12, abs=3)]
    aide = cadre_de(page, "fixe").evaluate("""() => ({ fond: getComputedStyle(document.body).backgroundColor, image: document.querySelector('img').naturalWidth, titre: document.title,
        haut: document.documentElement.scrollHeight > innerHeight, taille: [innerWidth, innerHeight] })""")
    assert (aide["fond"], aide["image"] > 0, aide["titre"], aide["haut"], aide["taille"]) == ("rgb(223, 245, 227)", True, "Aide", True, [298, 198])
    assert cadre_de(page, "disque").evaluate("() => document.querySelector('img').naturalWidth") == 30
    assert [balise(page, nom).count() for nom in ("vivant", "absent", "vide")] == [0, 0, 0] and [note(page, nom).count() for nom in ("vivant", "vide", "fixe")] == [0, 0, 0]
    dedans(page, "fixe").locator("button").click()
    expect(dedans(page, "fixe").locator("button")).to_have_text("cliqué")                    # elle vit
    dedans(page, "fixe").locator("#suite").click()
    expect(dedans(page, "fixe").locator("#dit")).to_have_text("la suite")                    # et se parcourt, chez elle
    assert page.title() == "Pages"


def test_ce_que_dit_un_texte_du_diagramme(ouvre, tmp_path, site):
    """Un morceau de HTML, avec ses scripts ; un texte sans balise, dont les lignes restent ; une page entière ; une adresse ; un fichier.
    Vide : rien, ou la page de la fiche. Un morceau prend les lettres et le fond de son cadre ; une page entière garde les siens."""
    _, page, _ = ouvre()
    ecrit_page(page, "<h2>Bonjour</h2><p id=dit>écrit par le <b>diagramme</b></p><script>document.querySelector('h2').textContent += ' à tous'</script>")
    expect(dedans(page, "vivant").locator("h2")).to_have_text("Bonjour à tous")
    allure = "() => { const c = getComputedStyle(document.body); return [c.color, c.backgroundColor, c.fontSize, c.fontStyle, c.fontFamily, c.whiteSpace]; }"
    lu = cadre_de(page, "vivant").evaluate(allure)
    voulu = element(page, "vivant").locator(".fe-web").evaluate("(e) => { const c = getComputedStyle(e); return [c.color, c.backgroundColor, c.fontSize, c.fontStyle, c.fontFamily, 'normal']; }")
    assert lu == voulu and lu[:4] == ["rgb(128, 48, 16)", "rgb(255, 244, 208)", "17px", "italic"] and "mono" in lu[4].lower(), lu
    ecrit_page(page, "deux < trois & quatre\nune autre ligne")
    expect(dedans(page, "vivant").locator("body")).to_have_text("deux < trois & quatre\nune autre ligne", use_inner_text=True)
    assert cadre_de(page, "vivant").evaluate(allure)[5] == "pre-wrap"
    ecrit_page(page, "<!DOCTYPE html><title>x</title><p id=dit>entière</p>")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("entière")
    assert cadre_de(page, "vivant").evaluate(allure)[:4] == ["rgb(0, 0, 0)", "rgba(0, 0, 0, 0)", "16px", "normal"]
    ecrit_page(page, f" http://127.0.0.1:{site.server_address[1]}/autre ")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("par son serveur")
    ecrit_page(page, "aide")
    expect(dedans(page, "vivant").locator("h1")).to_have_text("Mode d'emploi")
    ecrit_page(page, f'"{tmp_path}/notes/essai.html#dit"')
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("une note du disque")
    ecrit_page(page, "")
    expect(balise(page, "vivant")).to_have_count(0)
    assert note(page, "vivant").count() == 0


def test_la_page_est_separee_du_programme(ouvre, site, tmp_path):
    """Elle ne lit rien de la fenêtre du programme, n'en a pas le jeton, ne l'emmène pas ailleurs ; un site qui le voudrait est tenu. Un
    fichier, un site ont leur adresse, et ce qu'ils y rangent ; un texte n'en a pas."""
    i, page, problemes = ouvre()
    ecrit_page(page, "<p id=dit>un texte</p>")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("un texte")
    sonde = """async (port) => { const essaie = async (f) => { try { return String(await f()); } catch (e) { return e.name; } };
        return { dehors: await essaie(() => parent.document.title), etat: await essaie(async () => (await fetch(`http://127.0.0.1:${port}/state?since=0`)).status),
                 range: await essaie(() => { localStorage.setItem('x', '1'); return localStorage.getItem('x'); }), origine: self.origin === 'null', vient: document.referrer, base: document.baseURI }; }"""
    lus = {nom: cadre_de(page, nom).evaluate(sonde, i.port) for nom in ("fixe", "disque", "site", "vivant")}
    for nom, lu in lus.items():
        assert (lu["dehors"], lu["etat"]) == ("SecurityError", "TypeError"), (nom, lu)
        assert (lu["range"], lu["origine"]) == (("SecurityError", True) if nom == "vivant" else ("1", False)), (nom, lu)
        assert i.jeton not in lu["vient"] + lu["base"], (nom, lu)
    assert lus["site"]["vient"] == f"http://127.0.0.1:{i.port}/" and all(i.jeton not in str(v) for v in site.vues)
    # Sans qu'on ait cliqué, puis après un clic : la fenêtre du programme reste où elle est.
    ici = page.url
    dedans(page, "fixe").locator("h1").click()
    for nom in lus:
        assert cadre_de(page, nom).evaluate("() => { try { top.location = 'about:blank'; return ''; } catch (e) { return e.name; } }") == "SecurityError", nom
    assert page.url == ici
    # Un lien qui veut une fenêtre à lui l'ouvre dans le navigateur.
    ecrit_page(page, f"<a target=_blank href='http://127.0.0.1:{site.server_address[1]}/lien'>ailleurs</a>")
    with page.context.expect_page() as neuve:
        dedans(page, "vivant").locator("a").click()
    expect(neuve.value.locator("#dit")).to_have_text("par son serveur")
    neuve.value.close()
    assert [balise(page, nom).get_attribute("sandbox").count("allow-same-origin") for nom in ("fixe", "disque", "site", "vivant")] == [1, 1, 1, 0]
    # Le navigateur a dit ses refus.
    refus = [p for p in problemes if "blocked by CORS policy" in p or "Unsafe attempt to initiate navigation" in p]
    assert len(refus) >= 8, problemes
    problemes[:] = [p for p in problemes if p not in refus]


def test_une_page_du_programme_lui_meme(ouvre):
    """L'adresse du programme, nommée dans un cadre : sa page n'y a pas d'origine, et ne règle rien."""
    i, page, _ = ouvre()
    ecrit_page(page, f"http://127.0.0.1:{i.port}/aide/suite.html")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("la suite")
    assert "allow-same-origin" not in balise(page, "vivant").get_attribute("sandbox") and cadre_de(page, "vivant").evaluate("self.origin") == "null"


def test_un_site_qui_refuse(ouvre, site):
    """Un site peut refuser d'être montré dans une autre page : le cadre n'a que l'erreur du navigateur, et ce qu'on écrit ensuite vient
    comme d'habitude."""
    _, page, problemes = ouvre()
    ecrit_page(page, f"http://127.0.0.1:{site.server_address[1]}/refuse")
    expect(balise(page, "vivant")).to_have_count(1)
    for _ in range(50):
        if cadre_de(page, "vivant").url.startswith("chrome-error:"):
            break
        page.wait_for_timeout(100)
    assert cadre_de(page, "vivant").url.startswith("chrome-error:")
    ecrit_page(page, "<p id=dit>ensuite</p>")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("ensuite")
    refus = [p for p in problemes if "X-Frame-Options" in p]
    assert len(refus) == 1, problemes
    problemes.remove(refus[0])


def test_une_page_occupee(ouvre):
    """Un script qui tourne trois secondes dans un cadre n'arrête pas la fenêtre du programme."""
    _, page, _ = ouvre()
    ecrit_page(page, "<p id=dit>occupée</p><script>setTimeout(() => { const t = Date.now(); while (Date.now() - t < 3000); document.querySelector('#dit').textContent = 'rendue'; }, 300)</script>")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("occupée")
    pire = page.evaluate("""() => new Promise((fin) => { let avant = performance.now(), pire = 0; const debut = avant;
        const tic = () => { const la = performance.now(); pire = Math.max(pire, la - avant); avant = la; if (la - debut > 2500) fin(pire); else setTimeout(tic, 10); }; tic(); })""")
    assert pire < 1500, pire
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("rendue")


PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 100]>>endobj\n"
       b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000054 00000 n \n0000000105 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n172\n%%EOF\n")


def test_un_pdf(ouvre, tmp_path):
    """Le lecteur de PDF d'un navigateur ne s'ouvre pas dans une page tenue : celle-ci ne l'est pas."""
    _, page, _ = ouvre()
    (tmp_path / "notes" / "fiche.PDF").write_bytes(PDF)
    with page.expect_response(lambda r: r.url.endswith("/notes/fiche.PDF")) as reponse:
        ecrit_page(page, "notes/fiche.PDF")
    assert (reponse.value.status, reponse.value.headers["content-type"]) == (200, "application/pdf")
    expect(balise(page, "vivant")).to_have_count(1)
    assert balise(page, "vivant").get_attribute("sandbox") is None and not cadre_de(page, "vivant").url.startswith("chrome-error")


# --- ce qui change pendant l'exécution ----------------------------------------------------------------------------------------------

MARQUE = "() => { window.marque = 1; }"


def test_un_fichier_qu_on_recrit(ouvre, tmp_path):
    """La page d'un fichier du disque se redessine quand on l'enregistre, et pas sans raison ; celle qui manquait paraît quand elle
    arrive ; celle qui part se dit."""
    _, page, _ = ouvre()
    expect(note(page, "absent")).to_be_visible()
    expect(dedans(page, "disque").locator("#dit")).to_have_text("une note du disque")
    cadre_de(page, "disque").evaluate(MARQUE)
    (tmp_path / "tard.html").write_text("<!DOCTYPE html><title>x</title><p id=dit>enfin</p>", encoding="utf-8")
    expect(dedans(page, "absent").locator("#dit")).to_have_text("enfin", timeout=8000)
    assert note(page, "absent").count() == 0
    assert cadre_de(page, "disque").evaluate("window.marque") == 1                           # deux regards sont passés : elle n'a pas bougé
    (tmp_path / "notes" / "essai.html").write_text(NOTE.replace("une note", "une autre note"), encoding="utf-8")
    expect(dedans(page, "disque").locator("#dit")).to_have_text("une autre note du disque", timeout=8000)
    (tmp_path / "tard.html").unlink()
    expect(note(page, "absent")).to_have_text(re.compile("^« tard.html » est introuvable"), timeout=8000)
    expect(balise(page, "absent")).to_have_count(0)


def test_des_textes_qui_se_suivent(ouvre):
    """Le diagramme récrit la page plus vite qu'elle ne se dessine : la précédente se voit jusqu'à ce que la suivante soit là, et la
    dernière est la bonne."""
    i, page, _ = ouvre()
    ecrit_page(page, "<p id=dit>0</p>")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("0")
    page.evaluate("""() => { const boite = document.querySelector('#vivant .fe-web'); window.releve = [];
        const note = () => window.releve.push([boite.querySelectorAll('.fe-web-page:not(.coming)').length, boite.querySelectorAll('.fe-web-page').length]);
        new MutationObserver(note).observe(boite, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] }); }""")
    for k in range(1, 41):
        assert i.regle("dit", f"<p id=dit>{k}</p>")[0] == 200
        page.wait_for_timeout(15)
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("40")
    expect(balise(page, "vivant")).to_have_count(1)
    releve = page.evaluate("window.releve")
    assert min(vues for vues, _ in releve) == 1 and max(toutes for _, toutes in releve) == 2 and 2 <= sum(toutes == 2 for _, toutes in releve), releve[:20]


def test_les_reglages_que_le_diagramme_ecrit(ouvre):
    """« Page » change la page ; un autre réglage — ici la bordure — la laisse telle qu'on l'a mise."""
    _, page, _ = ouvre()
    expect(dedans(page, "disque").locator("#dit")).to_have_text("une note du disque")
    cadre_de(page, "disque").evaluate(MARQUE)
    bordure = "(e) => getComputedStyle(e).borderTopColor"
    avant = element(page, "disque").locator(".fe-web").evaluate(bordure)
    element(page, "changer").locator("button").click()
    expect(dedans(page, "fixe").locator("#dit")).to_have_text("la suite")
    assert [element(page, nom).locator(".fe-web").evaluate(bordure) for nom in ("fixe", "disque")] == ["rgb(138, 43, 226)"] * 2 and avant != "rgb(138, 43, 226)"
    assert cadre_de(page, "disque").evaluate("window.marque") == 1


def test_le_theme(ouvre):
    """Un morceau de HTML sans couleurs à lui suit le thème de la fenêtre ; une page entière garde les siennes, et ce qu'on y a fait."""
    _, page, _ = ouvre()
    with page.expect_popup() as ouverte:
        element(page, "va_apart").locator("button").click()
    a_part = ouverte.value
    ecrit_page(page, "<p id=dit>selon le thème</p>")
    couleurs = "() => { const c = getComputedStyle(document.body); return [c.color, c.backgroundColor, getComputedStyle(document.documentElement).colorScheme]; }"
    expect(dedans(a_part, "v_Apart").locator("#dit")).to_have_text("selon le thème")
    clair = cadre_de(a_part, "v_Apart").evaluate(couleurs)
    cadre_de(page, "fixe").evaluate(MARQUE)
    for p in (page, a_part):
        p.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    a_part.wait_for_function("(clair) => getComputedStyle(document.querySelector('#v_Apart .fe-web')).backgroundColor !== clair", arg=clair[1])
    voulu = a_part.evaluate("() => { const c = getComputedStyle(document.querySelector('#v_Apart .fe-web')); return [c.color, c.backgroundColor, 'dark']; }")
    expect(dedans(a_part, "v_Apart").locator("body")).to_have_css("background-color", voulu[1])
    assert cadre_de(a_part, "v_Apart").evaluate(couleurs) == voulu != clair and clair[2] == "light"
    assert cadre_de(page, "fixe").evaluate("window.marque") == 1 and cadre_de(page, "vivant").evaluate(couleurs)[:2] == ["rgb(128, 48, 16)", "rgb(255, 244, 208)"]


def test_d_autres_fenetres(ouvre):
    """Un cadre d'une fenêtre fermée ne demande rien ; à son ouverture, il montre sa page, dans celle du programme comme à part. Chacun a
    son texte. Fermée puis rouverte, la page revient."""
    _, page, _ = ouvre()
    ecrit_page(page, "<p id=dit>partout</p>")
    expect(dedans(page, "vivant").locator("#dit")).to_have_text("partout")
    assert page.evaluate("document.querySelectorAll('#Dedans iframe').length") == 0
    element(page, "va_dedans").locator("button").click()
    with page.expect_popup() as ouverte:
        element(page, "va_apart").locator("button").click()
    a_part = ouverte.value
    for ou, nom in ((page, "Dedans"), (a_part, "Apart")):
        expect(dedans(ou, "f_" + nom).locator("#dit")).to_have_text("la suite")
        expect(dedans(ou, "v_" + nom).locator("#dit")).to_have_text("partout")
    ecrit_page(page, "<p id=dit>de nouveau</p>")
    for ou, nom in ((page, "vivant"), (page, "v_Dedans"), (a_part, "v_Apart")):
        expect(dedans(ou, nom).locator("#dit")).to_have_text("de nouveau")
    ferme(a_part)
    with page.expect_popup() as rouverte:
        element(page, "va_apart").locator("button").click()
    expect(dedans(rouverte.value, "v_Apart").locator("#dit")).to_have_text("de nouveau")
    expect(dedans(rouverte.value, "f_Apart").locator("#dit")).to_have_text("la suite")


# --- le clavier ----------------------------------------------------------------------------------------------------------------------

def test_a_l_echelle_de_l_ecran(browser, programme, tmp_path):  # noqa: F811
    """À 150 %, l'échelle d'un écran de portable : la page a la taille de son cadre, et la souris y touche ce qu'on voit. L'échelle est celle
    du navigateur : celle qu'émule Playwright se trompe de taille pour une page d'une autre adresse."""
    i = Ihm(depuis(tmp_path, programme), bonjour=False, env={"FILAIRE_IHM_GRACE_MS": "400"})
    grand = browser.browser_type.launch(executable_path=chromium_des_essais(), args=["--force-device-scale-factor=1.5", "--window-size=1000,720"])
    try:
        page = grand.new_context(no_viewport=True).new_page()
        page.goto(f"http://127.0.0.1:{i.port}/?t={i.jeton}")
        for nom, attend in (("fixe", "écrit par son script"), ("disque", "une note du disque")):
            expect(dedans(page, nom).locator("#dit")).to_have_text(attend)
            cadre_, dit = balise(page, nom).bounding_box(), cadre_de(page, nom).evaluate("() => [devicePixelRatio, innerWidth, innerHeight]")
            assert dit[0] == 1.5 and abs(dit[1] - cadre_["width"]) < 1 and abs(dit[2] - cadre_["height"]) < 1, (nom, cadre_, dit)
        bouton, place = dedans(page, "fixe").locator("button"), balise(page, "fixe").bounding_box()
        lui = bouton.evaluate("(e) => { e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; }")
        page.mouse.click(place["x"] + lui[0], place["y"] + lui[1])
        expect(bouton).to_have_text("cliqué")
    finally:
        grand.close()
        i.tue()


def compte(k, nom):
    """Un cadre de la structure d'événements qui ajoute un à cette variable : ses nœuds, ses fils."""
    return ([rd(f"r{k}", nom, 40, 60), node(f"i{k}", "num.inc", 140, 60), wr(f"w{k}", nom, 240, 64)], [wire(100 + 10 * k, (f"r{k}", "out"), (f"i{k}", "x")), wire(101 + 10 * k, (f"i{k}", "out"), (f"w{k}", "in"))])


def test_le_clavier(tmp_path, fenetre):  # noqa: F811
    """La touche Tab entre dans la page d'un cadre à son rang, y va d'une saisie à l'autre, puis en sort par la suivante ; une bague dit
    où est le clavier. Le diagramme l'apprend quand il y va, quand il en part ; et il le donne."""
    boucle_ = tourne([structure([volet([geste("focus", element="aide")], *compte(1, "venu")), volet([geste("blur", element="aide")], *compte(2, "parti")),
                                 volet([change("donner")], [methode("m", 100, 60, "focus", {"element": "aide"})]), volet([change("stop"), FERMEE], *fin(0))])], [])
    variables = [STOP, var("donner", "donner", "bool", "in", False), var("avant", "avant", "string", "in", ""), var("apres", "après", "string", "in", ""), var("venu", "venu", "i32", "out", 0), var("parti", "parti", "i32", "out", 0)]
    # Dessinés dans un autre ordre que celui de leurs rangs, que la touche Tab suit.
    elements = [{"id": "apres", "kind": "text", "var": "apres", "x": 10, "y": 280, "w": 200, "tab": 3}, {"id": "avant", "kind": "text", "var": "avant", "x": 10, "y": 10, "w": 200, "tab": 1},
                {"id": "donner", "kind": "button", "var": "donner", "x": 330, "y": 10}, {"id": "venu", "kind": "field", "var": "venu", "x": 330, "y": 60}, {"id": "parti", "kind": "field", "var": "parti", "x": 330, "y": 120},
                {**cadre("aide", 10, 60, url="saisie.html"), "tab": 2}]
    d = vue(projet(str(tmp_path), {"Main": ([boucle_], [], variables)}, nom="Clavier"), {"format": 15, "window": {"w": 480, "h": 340, "stop": "stop"}, "items": elements},
            {"saisie.html": "<!DOCTYPE html><meta charset=utf-8><title>x</title><input id=un><button id=deux>deux</button>"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    _, page, _ = fenetre(os.path.join(d, "build", "bin", "Clavier"), largeur=480, hauteur=340)
    expect(dedans(page, "aide").locator("#un")).to_be_visible()
    lu = lambda nom: element(page, nom).locator("output")  # noqa: E731
    bague = "() => { const b = document.querySelector('#aide .fe-web'); const c = getComputedStyle(b); return [c.outlineStyle, c.boxShadow].join(' '); }"
    sans = page.evaluate(bague)
    element(page, "avant").locator("input").click()
    page.keyboard.press("Tab")
    expect(lu("venu")).to_have_text("1")
    cadre_ = cadre_de(page, "aide")
    # Chromium s'arrête d'abord sur la page elle-même, puis sur ce qu'elle contient.
    for _ in range(3):
        if cadre_.evaluate("document.activeElement.id") == "un":
            break
        page.keyboard.press("Tab")
    page.keyboard.type("dans la page")
    assert cadre_.evaluate("document.querySelector('#un').value") == "dans la page" and page.evaluate("document.activeElement.className") == "fe-web-page"
    avec = page.evaluate(bague)
    assert avec != sans
    page.keyboard.press("Tab")
    assert cadre_.evaluate("document.activeElement.id") == "deux" and lu("parti").inner_text() == "0"
    page.keyboard.press("Tab")
    expect(lu("parti")).to_have_text("1")
    page.keyboard.type("dehors")
    expect(element(page, "apres").locator("input")).to_have_value("dehors")
    expect(element(page, "apres").locator("input")).to_be_focused()
    assert page.evaluate(bague) == sans
    # À la souris : un clic dans la page y met le clavier ; un clic ailleurs l'en sort.
    page.wait_for_timeout(450)
    dedans(page, "aide").locator("#deux").click()
    expect(lu("venu")).to_have_text("2")
    assert page.evaluate(bague) == sans                                                      # sans bague : la main sait où elle est
    element(page, "avant").locator("input").click()
    expect(lu("parti")).to_have_text("2")
    element(page, "donner").locator("button").click()
    expect(lu("venu")).to_have_text("3")
    assert page.evaluate("document.activeElement.className") == "fe-web-page"
    # Au clavier, il reprend où la page l'avait laissé : le bouton, la saisie, la page elle-même, puis ce qui est avant le cadre.
    for _ in range(4):
        page.keyboard.press("Shift+Tab")
        if page.evaluate("document.activeElement.className") != "fe-web-page":
            break
    expect(lu("parti")).to_have_text("3")
    expect(element(page, "avant").locator("input")).to_be_focused()


def test_une_page_qui_se_mesure_en_arrivant(ouvre):
    """Une page a sa place dès qu'elle est chargée, même quand la fenêtre, occupée, ne s'est pas redessinée depuis : un graphe, un
    sommaire qui se mesurent alors n'y lisent pas des zéros."""
    _, page, _ = ouvre(script=OCCUPEE)
    en_arrivant, apres = cadre_de(page, "fixe").evaluate("[window.enArrivant, [innerWidth, document.documentElement.clientWidth, document.body.getClientRects().length]]")
    assert en_arrivant == apres and apres[0] > 100 and apres[2] == 1, (en_arrivant, apres)


# --- l'exemple livré ------------------------------------------------------------------------------------------------------------------

def test_l_exemple(tmp_path, fenetre):  # noqa: F811
    """DemoCadreWeb, tel qu'il est livré : la notice d'une pompe, une page rangée avec la vue, dont le script trace une courbe et la lit
    sous la souris ; les relevés, un tableau que le diagramme écrit en HTML. Sous 4 bar, la ligne est en rouge, et la notice s'ouvre
    d'elle-même au chapitre « Pression faible »."""
    d = str(tmp_path / "DemoCadreWeb")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoCadreWeb"), d)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "DemoCadreWeb"), largeur=900, hauteur=500)
    page.emulate_media(reduced_motion="reduce")                                                  # sans quoi la notice défile en douceur, et la souris vise à côté
    ici = dedans(page, "notice").locator("nav a.ici")
    expect(ici).to_have_text("Démarrage")
    expect(dedans(page, "releves").locator("p")).to_have_text("Réglez le débit, puis cliquez « Relever ».")
    dedans(page, "notice").locator("#trace").hover()
    expect(dedans(page, "notice").locator("#lecture")).to_have_text(re.compile(r"^À \d+ l/min : \d,\d\d bar\.$"))
    lignes = dedans(page, "releves").locator("tr:has(td)")
    page.locator("#relever button").click()
    expect(lignes).to_have_text(["1305.21"])                                                     # le n° 1, 30 l/min, 5,21 bar
    expect(ici).to_have_text("Courbe")
    page.locator("#debit").get_by_role("slider").focus()
    page.keyboard.press("End")
    page.locator("#relever button").click()
    expect(lignes).to_have_text(["2602.24", "1305.21"])
    expect(ici).to_have_text("Pression faible")
    expect(lignes.first).to_have_class("faible")
    assert lignes.first.locator("td").first.evaluate("(e) => getComputedStyle(e).color") == "rgb(198, 40, 40)"
    page.locator("#arreter button").click()
    ferme(page)
    assert i.sortie() == 0


# --- dans l'éditeur : l'onglet « IHM » -------------------------------------------------------------------------------------------

def des_notes(d):
    """Un dossier « notes » dans ce projet, à côté de ses VI."""
    os.mkdir(os.path.join(d, "notes"))
    with open(os.path.join(d, "notes", "essai.html"), "w", encoding="utf-8") as fichier:
        fichier.write(NOTE)
    with open(os.path.join(d, "notes", "rond.svg"), "w", encoding="utf-8") as fichier:
        fichier.write(FICHIERS["aide/images/rond.svg"])


def test_dans_une_vue(atelier):  # noqa: F811
    """La palette a un « Cadre web », parmi ce qui montre : il arrive sans libellé, et nomme la page qu'il montrera. Sa fiche a la page,
    qu'un petit dossier fait choisir dans la vue ou dans le projet ; le reste est l'apparence de tous. Une variable de texte prend
    cette forme ; un nombre, non. La vue passe au format 15."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 860, "h": 480}, "items": []}, FICHIERS, vis={"Main": diagramme()}, nom="Pages")
    des_notes(d)
    page.locator('.vd-side [data-key="sec-pal-indicators"] .vd-pal[data-kind="web"]').click()
    expect(fiche(page, "vi-id")).to_have_value("page1")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — une page")
    assert canevas(page)["places"]["page1"][2:] == [360, 260]
    carte = pose(page, "page1").locator(".fe-web-card")
    expect(carte).to_have_text("aucune page")
    expect(carte.locator(".fe-web-globe")).to_be_visible()
    # Un fichier de la vue se nomme depuis elle ; un autre du projet, depuis le projet, d'où l'on lance son programme.
    fiche(page, "vi-url-pick").click()
    page.locator('.fb-row[data-name="aide"]').dblclick()
    page.locator('.fb-row[data-name="index.html"]').click()
    page.locator(".dialog.fb .btn.primary").click()
    expect(fiche(page, "vi-url")).to_have_value("aide/index.html")
    expect(carte).to_have_text("aide/index.html")
    fiche(page, "vi-url-pick").click()
    page.locator(".fb-places").get_by_text("Projet", exact=True).click()
    page.locator('.fb-row[data-name="notes"]').dblclick()
    page.locator('.fb-row[data-name="essai.html"]').click()
    page.locator('[data-key="fb-relative"]').check()
    page.locator(".dialog.fb .btn.primary").click()
    expect(fiche(page, "vi-url")).to_have_value("notes/essai.html")
    enregistre(page)
    ecrits = sur_le_disque(d)
    assert ecrits["format"] == 15 and ecrits["items"] == [{"id": "page1", "kind": "web", "role": "indicator", "x": 20, "y": 20, "design": "soft", "hideLabel": True, "url": "notes/essai.html"}], ecrits
    # La carte dit ce qu'on y mettra : du HTML, une adresse, rien.
    for dit, montre_ in (("<h2>Bienvenue</h2><p>Un mot</p>", "HTML"), ("www.exemple.fr/aide", "www.exemple.fr/aide"), ("", "aucune page")):
        regle(page, "vi-url", dit)
        expect(carte).to_have_text(montre_)
    regle(page, "vi-radius", 12)
    expect(pose(page, "page1").locator(".fe-web")).to_have_css("border-top-left-radius", "12px")
    # La page prend le clavier — un lien, une saisie — : son cadre a un rang, comme un bloc de HTML.
    regle(page, "vi-tab", 2)
    # Une variable de texte que le diagramme écrit prend cette forme.
    page.locator('.vd-pal[data-var="page"]').click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — chaîne")             # sa fiche : celle d'avant a une liste aussi
    assert "Cadre web" in fiche(page, "vi-kind").inner_text()
    fiche(page, "vi-kind").select_option("web")
    enregistre(page)
    assert [(e.get("var"), e["kind"], e.get("tab")) for e in sur_le_disque(d)["items"]] == [(None, "web", 2), ("page", "web", None)]
    page.locator('.vd-pal[data-var="tours"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    assert "Cadre web" not in fiche(page, "vi-kind").inner_text()


def test_l_apercu(atelier):  # noqa: F811
    """L'aperçu montre les pages elles-mêmes, avec leurs scripts : celles de la vue, celles du projet, du HTML ; pas ce qui est ailleurs
    sur le disque, que seul le programme montrera. Un fichier qu'on enregistre se relit."""
    srv, page, _ = atelier
    elements = [cadre("vivant", 10, 10, var="page", url="<p id=dit>en attendant</p>"), cadre("fixe", 320, 10, url="aide/index.html"), cadre("disque", 10, 220, url="notes/essai.html"), cadre("dehors", 320, 220, url="/etc/hostname")]
    d = dessine_dans(srv, page, {"format": 15, "window": {"title": "Pages", "w": 640, "h": 480, "stop": "arrêter"}, "items": elements}, FICHIERS, vis={"Main": diagramme()}, nom="Pages")
    des_notes(d)
    vue_ = apercu(page)
    expect(dedans(vue_, "fixe").locator("#dit")).to_have_text("écrit par son script")
    expect(dedans(vue_, "disque").locator("#dit")).to_have_text("une note du disque")
    expect(dedans(vue_, "vivant").locator("#dit")).to_have_text("en attendant")
    expect(note(vue_, "dehors")).to_have_text("L'aperçu ne montre que les pages de la vue et du projet : le programme montrera celle-ci.")
    pathlib.Path(d, "notes", "essai.html").write_text("<!DOCTYPE html><meta charset=utf-8><title>x</title><p id=dit>récrite</p>", encoding="utf-8")
    expect(dedans(vue_, "disque").locator("#dit")).to_have_text("récrite", timeout=8000)
    # La même page, écrite à la main : le module de Filaire y dessine les mêmes cadres.
    montre(page, "Dessin")
    reprend(page)
    with open(os.path.join(d, "ihm", "principale", "index.html"), encoding="utf-8") as fichier:
        ecrite = fichier.read()
    assert ecrite.count('"kind":"web"') == 4 and "<iframe" not in ecrite, ecrite[-2000:]
    vue_ = apercu(page)
    expect(dedans(vue_, "fixe").locator("#dit")).to_have_text("écrit par son script")
    expect(dedans(vue_, "disque").locator("#dit")).to_have_text("récrite")


def test_la_vue_d_une_fenetre_de_bureau(atelier):  # noqa: F811
    """La vue d'une fenêtre de bureau dessine le bouton que cette fenêtre aura, et la fiche le dit : elle n'a pas de navigateur. Le bouton
    dit moins, puis le nom et le globe s'en vont, quand la place manque."""
    srv, page, _ = atelier
    elements = [*(cadre(nom, 10 + 310 * (k % 2), 10 + 210 * (k // 2), w=w, h=h, url="aide/index.html") for k, (nom, (w, h, _)) in enumerate(CARTES.items())), cadre("vide", 630, 10)]
    dessine_dans(srv, page, {"format": 15, "window": {"title": "Pages", "w": 940, "h": 480, "stop": "arrêter", "kind": "desktop"}, "items": elements}, FICHIERS, vis={"Main": diagramme()}, nom="Pages")
    voit = lambda nom: pose(page, nom).locator(".fe-web").evaluate("""(e) => ['.fe-web-globe', '.fe-web-name', '.fe-web-out', '.fe-web-out > span']
        .map((s) => +!!e.querySelector(s)?.getClientRects().length).join('')""")      # noqa: E731
    expect(pose(page, "fixe").locator(".fe-web-out")).to_have_text("Ouvrir dans le navigateur")
    assert {e["id"]: voit(e["id"]) for e in elements} == {**{nom: tient for nom, (_, _, tient) in CARTES.items()}, "vide": "1111"}
    assert pose(page, "vide").locator(".fe-web-out.off").count() == 1
    assert "Un bouton pour 5 cadres web" in page.locator('[data-key="vw-desktop"]').first.inner_text()
    choisit(page, "fixe")
    assert "Un bouton dans la fenêtre de bureau" in fiche(page, "vi-desktop").first.inner_text()


# --- sur la face-avant d'un VI --------------------------------------------------------------------------------------------------------

# Ce qu'on tape dans « dit » se recopie dans « page », jusqu'à « arrêter ».
A_RECOPIER = ([tourne([rd("rd", "dit", 40, 40), wr("wp", "page", 300, 40), rd("ra", "arreter", 40, 140), const("c20", "i32", 20, 40, 240), {"id": "at", "type": "time.wait", "x": 200, "y": 240}],
                      [wire(1, ("rd", "out"), ("wp", "in")), wire(3, ("c20", "out"), ("at", "ms"))], arret=("ra", "out"))],
              [], [var("dit", "dit", "string", "in", ""), var("page", "page", "string", "out", ""), var("arreter", "arrêter", "bool", "in", False)])


def test_sur_la_face_avant(app):  # noqa: F811
    """La palette d'une face-avant a le même « Cadre web », sous son ID, sans variable : le VI passe au format 57. Pendant qu'on la dispose,
    il nomme sa page ; quand on s'en sert, il la montre, avant et après l'exécution comme pendant. Une variable de texte prend la même
    forme."""
    srv, page = app
    ecrit(srv, page, "Pages", {"Main": A_RECOPIER})
    d = os.path.join(srv.workspace, "Pages")
    des_notes(d)
    face(page)
    modifier(page)
    choisit_sur(page, "page")
    page.locator('#inspector [data-key="fa-style"]').select_option("web")
    page.locator('.vd-side [data-key="sec-pal-indicators"] .vd-pal[data-kind="web"]').click()
    pose_ = page.locator('.face-item[data-key="d:d1"]')
    fa = lambda cle: page.locator(f'#inspector [data-key="fa-{cle}"]')      # noqa: E731
    expect(fa("id")).to_have_value("Page1")
    expect(page.locator("#inspector .insp-title")).to_have_text("Cadre web")
    expect(pose_.locator(".fe-web-card")).to_have_text("aucune page")
    fa("url-pick").click()
    page.locator('.fb-row[data-name="notes"]').dblclick()
    page.locator('.fb-row[data-name="essai.html"]').click()
    page.locator('[data-key="fb-relative"]').check()
    page.locator(".dialog.fb .btn.primary").click()
    expect(fa("url")).to_have_value("notes/essai.html")
    expect(pose_.locator(".fe-web-card")).to_have_text("notes/essai.html")
    tons = []
    for theme in ("dark", "light"):
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
        tons.append(pose_.locator(".fe-web").evaluate("(e) => [getComputedStyle(e).backgroundColor, getComputedStyle(e.querySelector('.fe-web-name')).color]"))
    assert tons[0][0] != tons[1][0] and tons[0][1] != tons[1][1], tons
    save(page)
    vi = saved_vi(srv, "Pages", "Main")
    assert vi["format"] == 57 and [{k: v for k, v in i.items() if k not in ("x", "y")} for i in vi["panel"]["items"] if "kind" in i or i.get("style") == "web"] == [
        {"var": "page", "style": "web", "design": "soft"}, {"id": "d1", "kind": "web", "name": "Page1", "design": "soft", "hideLabel": True, "url": "notes/essai.html"}], vi["panel"]["items"]
    utiliser(page)
    la = lambda ou: ou.frame_locator(".fe-web-page:not(.coming)").locator("#dit")      # noqa: E731
    expect(la(pose_)).to_have_text("une note du disque")
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=60000)
    dit = item(page, "dit").locator("input, textarea").first
    dit.fill("<b id=dit>Bonjour</b> à tous")
    dit.press("Enter")
    expect(la(item(page, "page"))).to_have_text("Bonjour")
    expect(la(pose_)).to_have_text("une note du disque")
    item(page, "arreter").locator("button").first.click()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=20000)
    expect(la(item(page, "page"))).to_have_text("Bonjour")
    expect(la(pose_)).to_have_text("une note du disque")


def test_dans_la_fenetre_d_une_face_avant(tmp_path, fenetre):  # noqa: F811
    """La fenêtre d'un programme dont l'IHM est la face-avant de son VI principal montre la même chose : la page du décor, prise sur le
    disque, d'où l'on lance le programme ; celle de la variable. Le diagramme change la page du décor par sa propriété « Page »."""
    dedans_ = [rd("rd", "dit", 40, 40), wr("wp", "page", 300, 40), rd("ru", "ou", 40, 120), prop("P", 300, 120, ["=url"], {"decor": "d1"}), rd("ra", "arreter", 40, 240), const("c20", "i32", 20, 40, 320),
               {"id": "at", "type": "time.wait", "x": 200, "y": 320}]
    boucle_ = tourne(dedans_, [wire(1, ("rd", "out"), ("wp", "in")), wire(4, ("ru", "out"), ("P", "=url")), wire(3, ("c20", "out"), ("at", "ms"))], arret=("ra", "out"))
    face_ = [{"id": "d1", "kind": "web", "name": "Page1", "hideLabel": True, "url": "notes/essai.html", "x": 20, "y": 120, "w": 300, "h": 160}, {"var": "page", "style": "web", "x": 340, "y": 120, "w": 300, "h": 160},
             {"var": "dit", "x": 20, "y": 20, "w": 200}, {"var": "ou", "x": 240, "y": 20, "w": 200}, {"var": "arreter", "x": 480, "y": 20}]
    variables = [*A_RECOPIER[2], var("ou", "ou", "string", "in", "notes/essai.html")]
    d = avec_ihm(projet(str(tmp_path), {"Main": ([boucle_], [], variables, face_)}, nom="Face"), {"on": True, "zone": {"x": 0, "y": 0, "w": 660, "h": 300}, "stop": "arreter"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    _, page, _ = fenetre(depuis(tmp_path, os.path.join(d, "build", "bin", "Face")), largeur=660, hauteur=300)
    la = lambda cle: page.locator(f'.face-item[data-key="{cle}"]').frame_locator(".fe-web-page:not(.coming)").locator("#dit")      # noqa: E731
    expect(la("d:d1")).to_have_text("une note du disque")
    for var_, texte in (("dit", "<p id=dit>écrit par le diagramme</p>"), ("ou", "<p id=dit>par sa propriété</p>")):
        saisie = page.locator(f'.face-item[data-key="v:{var_}"]').locator("input, textarea").first
        saisie.fill(texte)
        saisie.press("Enter")
    expect(la("v:page")).to_have_text("écrit par le diagramme")
    expect(la("d:d1")).to_have_text("par sa propriété")


# --- l'aide ---------------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_le_cadre_web(app):  # noqa: F811
    """« Face-avant » dit ce qu'il montre, ce que « Page » accepte et ce qui reste à la page ; « Dessiner l'IHM », où le prendre, et ce qu'en a
    une fenêtre de bureau."""
    _, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("Un cadre web", "« Page », dans la fiche d'un cadre web", "Un fichier qu'on récrit se recharge de lui-même", "Ce qui reste à la page d'un cadre web"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("« Cadre web »", "la page d'un cadre web — son nom et un bouton, qui l'ouvre dans le navigateur du poste —"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
