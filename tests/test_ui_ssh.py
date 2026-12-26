"""SSH dans l'éditeur (0.37) : le groupe « SSH » de la famille Liaisons, le bloc proposé sur une broche qui attend
une connexion, le fil d'une connexion, le type « Connexion SSH » pour une variable, et l'exemple DemoSsh, exécuté
depuis l'éditeur contre le faux client OpenSSH des essais (tests/faux_ssh.py).

    python3 -m pytest tests/test_ui_ssh.py
"""
import os
import re

import pytest
from playwright.sync_api import expect

from faux_ssh import installe
from test_ui import activate, app, browser, new_project, open_vi, pin, place, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save
from test_ui_variables import add_global, expect_globals, gfield, inspector, open_globals, saved_after, select
from test_core import node, wire as wire_
from test_variables import const, rd, var

GROUPES = ["Ouvrir", "Lire et écrire", "Liaison", "Port série", "Programme lancé", "Serveur", "En arrière-plan", "UDP", "SSH", "Octets"]
BLOCS = ["Connexion SSH", "Exécuter à distance", "Ouvrir une liaison SSH", "Envoyer un fichier (SCP)", "Récupérer un fichier (SCP)", "SSH disponible ?"]


@pytest.fixture()
def monde(tmp_path, monkeypatch):
    """Le faux client OpenSSH en tête de PATH, avant que le serveur de l'éditeur ne démarre : les programmes qu'il
    lance en héritent. Rend le dossier du compte « distant » et la clé que l'hôte accepte."""
    maison = tmp_path / "maison"
    maison.mkdir()
    cle = tmp_path / "cle"
    cle.write_text("-----BEGIN OPENSSH PRIVATE KEY-----\n", encoding="utf-8")
    monkeypatch.setenv("PATH", installe(str(tmp_path / "bin")) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("FAUX_SSH_HOME", os.path.realpath(maison))
    monkeypatch.setenv("FAUX_SSH_KEY", str(cle))
    return os.path.realpath(maison), str(cle)


def test_le_groupe_ssh(app):
    """La famille Liaisons a un groupe « SSH », avant « Octets » : six blocs, dont aucun nom ne se coupe ; la
    recherche les trouve par « scp », « distant » ou « openssh » ; l'aide en parle."""
    srv, page = app
    new_project(page, "Groupe")
    open_pose(page)
    tile(page, "Liaisons").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Liaisons")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("53")
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert [n for n in noms if n in BLOCS] == BLOCS, noms
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    page.keyboard.press("Escape")
    page.locator("#btn-help").click()   # l'aide, une fenêtre à sujets (0.44) : SSH est parmi les liaisons
    page.locator('.help-topic[data-topic="liaisons"]').click()
    expect(page.locator(".help-window")).to_contain_text("une connexion SSH : l'hôte, le compte, et la façon de s'y présenter")
    expect(page.locator(".help-window")).to_contain_text("« Ouvrir une liaison SSH »")
    expect(page.locator(".help-window")).to_contain_text("le client OpenSSH du système (ssh, scp)")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("distant", "Exécuter à distance"), ("upload", "Envoyer un fichier (SCP)"), ("rapatrier", "Récupérer un fichier (SCP)"),
                      ("raspberry", "Connexion SSH"), ("installé", "SSH disponible ?"), ("tail", "Ouvrir une liaison SSH")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_creer_depuis_une_broche(app):
    """Sur la broche « connexion » d'« Exécuter à distance », le menu propose « Connexion SSH », et pas de
    constante : le bloc se pose et se câble. Le fil d'une connexion est un trait double fin, à sa couleur. Sur une
    broche « liaison », le menu propose aussi « Ouvrir une liaison SSH »."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Exécuter à distance", 560, 120)                  # n1
    assert page.locator('.pin.in[data-node="n1"][data-pin="ssh"] title').text_content() == "connexion : connexion SSH"
    pin(page, "n1", "ssh").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    page.get_by_role("menuitem", name="Connexion SSH", exact=True).click()            # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    fil = page.locator(".wire.t-ssh")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".core")).to_have_count(1)
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(47, 65, 86)")
    # La commande reste à donner : une chaîne, que le menu de sa broche pose en constante.
    pin(page, "n1", "command").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(1)
    page.keyboard.press("Escape")
    expect_no_error(page)

    # Les propriétés de la connexion : le port, la clé de l'hôte et ses trois réglages, le délai.
    page.locator('.node[data-id="n2"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Connexion SSH")
    for texte in ("Port", "Clé de l'hôte", "Délai de connexion (ms)"):
        expect(page.locator("#inspector")).to_contain_text(texte)
    choix = page.locator("#inspector select option").all_inner_texts()
    assert [c for c in choix if "hôte" in c] == ["Accepter un hôte inconnu, refuser un hôte changé", "Exiger un hôte déjà connu"], choix
    assert "Ne rien vérifier" in choix

    place(page, "Lire une ligne", 560, 380)                       # n3
    pin(page, "n3", "link").click(button="right")
    expect(page.get_by_role("menuitem", name="Ouvrir un port série", exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Ouvrir une liaison SSH", exact=True).click()   # n4
    expect(page.locator('.node[data-id="n4"]')).to_have_count(1)
    expect(page.locator(".wire.t-link")).to_have_count(1)
    pin(page, "n4", "ssh").click(button="right")
    page.get_by_role("menuitem", name="Connexion SSH", exact=True).click()            # n5
    expect(page.locator(".wire.t-ssh")).to_have_count(2)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["link.read_line", "ssh.connection", "ssh.connection", "ssh.open", "ssh.run"]
    assert vi["format"] < 24     # des blocs, pas de variable de ce type


def test_une_connexion_ne_va_pas_sur_un_bloc_generique(app):
    """Une connexion câblée sur « Afficher » : l'erreur le dit, et nomme la famille."""
    srv, page = app
    nodes = [node("n1", "ssh.connection", 40, 40), node("n2", "console.print", 320, 40)]
    prepared(srv, page, "Refus", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "x"))])})
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-problems, #pane-errors, .dock").first).to_contain_text("ne prend pas de connexion SSH : seuls les blocs de la famille Liaisons s'en servent")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_le_type_connexion_ssh(app):
    """Une variable peut être une connexion SSH : globale, elle n'est pas une constante ; locale, elle n'a pas de
    valeur à saisir, et le VI prend le format 24."""
    srv, page = app
    new_project(page, "Types37")
    open_globals(page, "Types37")
    g1 = add_global(page, "banc", "ssh")
    expect_globals(srv, "Types37", [{"id": "g1", "name": "banc", "type": "ssh"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    expect(gfield(page, "item", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Ssh banc;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), const("n2", "string", "ls", 40, 110), node("n3", "ssh.run", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n3", "ssh")), wire_(2, ("n2", "out"), ("n3", "command"))],
                                              [var("v1", "banc", "ssh")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("ssh")
    assert "Connexion SSH" in inspector(page, "dataType").locator("option").all_inner_texts()
    expect(page.locator("#inspector")).to_contain_text("connexion non créée")
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")   # au survol (0.44)
    assert conseil.startswith("Rien à saisir : « Connexion SSH » la crée."), conseil
    # Devenue une liaison, elle ne va plus sur la broche « connexion » ; redevenue une connexion, le VI s'enregistre au format 24.
    inspector(page, "dataType").select_option("link")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "dataType").select_option("ssh")
    expect_no_error(page)
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "ssh" and vi["format"] == 24, (vi["variables"], vi["format"])


def test_l_exemple_s_execute(monde, app):
    """DemoSsh, ouvert et exécuté depuis l'éditeur. Sans hôte, il dit seulement si le client OpenSSH est là, et
    comment donner l'hôte ; avec « --hote » dans les arguments du programme, il exécute la commande."""
    maison, cle = monde
    srv, page = app
    open_vi(page, "Main", project="DemoSsh")
    activate(page, "DemoSsh")
    expect_no_error(page)
    expect(page.locator(".wire.t-ssh")).to_have_count(1)
    out = run(page)
    lignes = program_lines(out)
    assert lignes[0].startswith("Aucun hôte donné : écrivez --hote=pi@192.168.1.20 dans « Arguments du programme »"), out
    assert lignes[1:] == ["client SSH présent = true", "version du client = OpenSSH_9.6p1 Faux-1, OpenSSL 3.0.13 30 Jan 2024", "sortie = ", "code de sortie = 0"], out
    page.locator(".field.args").fill(f"--hote=pi@hote.test --cle={cle} --commande=pwd")
    out = run(page)
    assert program_lines(out) == ["client SSH présent = true", "version du client = OpenSSH_9.6p1 Faux-1, OpenSSL 3.0.13 30 Jan 2024",
                                  "sortie = " + maison, "code de sortie = 0"], out
    assert "Déjà compilé" in out, out
    # Un hôte qui refuse la connexion : l'erreur dit quoi, et le bloc.
    page.locator(".field.args").fill(f"--hote=pi@refuse.test --cle={cle}")
    out = run(page)
    assert "Erreur -10 : impossible d'exécuter « hostname » sur pi@refuse.test : connexion refusée par refuse.test" in out, out
