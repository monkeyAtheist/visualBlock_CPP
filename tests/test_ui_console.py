"""La console de l'éditeur reçoit des saisies (Playwright + Chromium) : le champ sous la console envoie
ce que l'on y tape au programme en cours ; « Fin de saisie » lui dit qu'il n'y a plus rien à lire.
Les blocs de la famille Console se trouvent dans le menu de pose, rangés en sous-groupes.

    python3 -m pytest tests/test_ui_console.py
"""
from playwright.sync_api import expect

from test_console import retient
from test_ui import app, browser, new_project, place, wire  # noqa: F401
from test_ui_pose import names, open_pose, plate, tile
from test_ui_structures import set_value


def dialogue(page, name="Saisie"):
    """« Nom : » → Demander un texte → Afficher ; « Tension (V) : » → Demander un nombre → Afficher."""
    new_project(page, name)
    place(page, "Constante chaîne", 80, 120)          # n1
    set_value(page, "n1", "Nom : ")
    place(page, "Demander un texte", 260, 110)        # n2
    place(page, "Afficher", 520, 120)                 # n3
    place(page, "Constante chaîne", 80, 220)          # n4
    set_value(page, "n4", "Tension (V) : ")
    place(page, "Demander un nombre", 260, 210)       # n5
    place(page, "Afficher", 520, 220)                 # n6
    wire(page, ("n1", "out"), ("n2", "p"))
    wire(page, ("n2", "out"), ("n3", "x"))
    wire(page, ("n4", "out"), ("n5", "p"))
    wire(page, ("n5", "out"), ("n6", "x"))


def start(page):
    """F5, puis attend que le programme tourne et qu'il ait écrit sa première invite."""
    page.locator("#canvas").focus()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-form.open.waiting", timeout=60000)


def finished(page):
    page.wait_for_selector("#console-out .c-line >> text=/Programme terminé/", timeout=30000)
    return page.locator("#console-out").inner_text()


def test_le_champ_de_saisie_repond_au_programme(app):
    srv, page = app
    field = page.locator("#console-in")
    # Rien ne s'exécute : le champ et ses deux boutons sont inactifs.
    expect(field).to_be_disabled()
    expect(page.locator("#console-send")).to_be_disabled()
    expect(page.locator("#console-eof")).to_be_disabled()

    dialogue(page)
    start(page)
    # L'invite attend une réponse : le champ a pris le clavier sans qu'on le clique.
    expect(field).to_be_enabled()
    expect(field).to_be_focused()
    expect(page.locator("#console-out")).to_contain_text("Nom : ")
    page.keyboard.type("Ada Lovelace")
    page.keyboard.press("Enter")
    expect(field).to_have_value("")
    # La réponse s'inscrit à la suite de l'invite, sur sa ligne, et l'invite suivante arrive.
    expect(page.locator("#console-out .c-in").first).to_have_text("Ada Lovelace\n")
    expect(page.locator("#console-out")).to_contain_text("Tension (V) : ")
    page.keyboard.type("abc")
    page.locator("#console-send").click()                                            # le bouton vaut Entrée
    expect(page.locator("#console-out")).to_contain_text("Un nombre est attendu")
    # Flèche vers le haut : les lignes déjà envoyées reviennent, la plus récente d'abord.
    field.focus()
    page.keyboard.press("ArrowUp")
    expect(field).to_have_value("abc")
    page.keyboard.press("ArrowUp")
    expect(field).to_have_value("Ada Lovelace")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(field).to_have_value("")
    page.keyboard.type("3,5")
    page.keyboard.press("Enter")

    text = finished(page)
    assert "Nom : Ada Lovelace\nTension (V) : abc\nUn nombre est attendu, par exemple 12 ou 3,5.\nTension (V) : 3,5\nAda Lovelace\n3.5\n" in text, text
    assert "Programme terminé (code 0)" in text
    # Le programme a fini : le champ se referme.
    expect(field).to_be_disabled()
    expect(page.locator("#console-form.open")).to_have_count(0)


def test_fin_de_saisie_par_le_bouton_et_par_ctrl_d(app):
    srv, page = app
    dialogue(page)
    start(page)
    page.locator("#console-eof").click()
    text = finished(page)
    assert "(fin de la saisie)" in text and "Erreur -2 : plus rien à lire au clavier" in text and "Programme terminé (code 1)" in text, text
    # L'invite restée sans réponse et la ligne de l'éditeur ne se collent pas l'une à l'autre.
    assert "Nom : \n" in text, text

    start(page)
    page.keyboard.type("Ada")
    page.keyboard.press("Enter")
    expect(page.locator("#console-out")).to_contain_text("Tension (V) : ")
    page.keyboard.press("Control+d")                                                 # champ vide : fin de la saisie
    text = finished(page)
    assert "Nom : Ada\n" in text and "Erreur -2" in text, text


def test_ce_que_dit_le_champ(tmp_path, monkeypatch, request):
    """« La saisie est terminée » ne se lit qu'une fois « Fin de saisie » pressé : pas pendant qu'un antivirus retient encore le
    programme (vu le 31 décembre 2026 sur le PC de l'utilisateur, une demi-minute durant)."""
    retient(tmp_path, monkeypatch, "Attente", 3)
    srv, page = request.getfixturevalue("app")
    new_project(page, "Attente")
    place(page, "Constante entière", 80, 120)         # n1
    set_value(page, "n1", "4000")
    place(page, "Attendre (ms)", 260, 120)            # n2
    wire(page, ("n1", "out"), ("n2", "ms"))
    champ, au_repos = page.locator("#console-in"), "Saisie pour le programme, pendant qu'il s'exécute"
    expect(champ).to_have_attribute("placeholder", au_repos)
    page.locator("#canvas").focus()
    page.keyboard.press("F5")
    expect(page.locator("#run-label")).to_have_text("Exécution…", timeout=60000)       # le système le retient
    assert champ.is_disabled() and champ.get_attribute("placeholder") == au_repos
    expect(champ).to_be_enabled()
    expect(champ).to_have_attribute("placeholder", "Saisie pour le programme, puis Entrée")
    page.locator("#console-eof").click()
    expect(champ).to_have_attribute("placeholder", "La saisie est terminée")
    expect(champ).to_be_disabled()
    finished(page)
    expect(champ).to_have_attribute("placeholder", au_repos)


def test_un_champ_en_cours_de_saisie_garde_le_clavier(app):
    """L'invite ne vole pas le clavier à qui est en train d'écrire ailleurs."""
    srv, page = app
    dialogue(page)
    args = page.locator("#dock-tools input.args")
    args.click()
    page.keyboard.press("F5")
    page.wait_for_selector("#console-form.open.waiting", timeout=60000)
    expect(args).to_be_focused()                                                     # ni volé par l'invite, ni perdu au lancement
    page.locator("#console-in").fill("Ada")
    page.keyboard.press("Enter")
    page.locator("#console-in").fill("12")
    page.keyboard.press("Enter")
    assert "Ada\n12\n" in finished(page)


def test_les_lignes_partent_dans_l_ordre(app):
    """Deux lignes validées coup sur coup arrivent au programme dans cet ordre, même quand la première
    requête part en retard : l'éditeur attend qu'elle soit reçue pour envoyer la suivante (0.19). Sans
    cela, le programme lisait « 12 » pour le nom, puis attendait encore un nombre."""
    srv, page = app
    page.evaluate("""() => {
        const orig = window.fetch;
        let first = true;
        window.fetch = async (url, opts) => {
            if (String(url).includes('/api/job/input') && first) {
                first = false;
                await new Promise((res) => setTimeout(res, 300));
            }
            return orig(url, opts);
        };
    }""")
    dialogue(page)
    start(page)
    page.wait_for_selector("#console-form.open.waiting", timeout=60000)
    page.locator("#console-in").fill("Ada")
    page.keyboard.press("Enter")
    page.locator("#console-in").fill("12")
    page.keyboard.press("Enter")
    # Ce que le programme a lu, il l'écrit en finissant. À l'écran, « 12 » précède parfois l'invite à laquelle il répond : la
    # ligne part sitôt la première reçue, sans attendre que le programme la demande.
    assert "Ada\n12\n\nProgramme terminé (code 0)" in finished(page)


def test_la_famille_console_dans_le_menu_de_pose(app):
    srv, page = app
    new_project(page, "Famille")
    open_pose(page)
    tile(page, "Console").click()
    expect(plate(page)).to_be_visible()
    # « Système » est une famille (0.48) ; les boîtes de dialogue (0.61) sont dans la famille « IHM », avec les popups.
    assert plate(page).locator(".pose-head").all_inner_texts() == ["Afficher", "Demander", "Commandes et environnement"]
    assert names(plate(page)) == ["Afficher", "Afficher sans retour à la ligne", "Afficher selon un format", "Demander un texte", "Demander un nombre",
                                  "Demander un entier", "Demander oui ou non", "Attendre la touche Entrée",
                                  "Exécuter une commande", "Lancer une commande", "Arguments du programme",
                                  "Variable d'environnement", "Modifier l'environnement"]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)
    # « cmd », « saisie », « clavier », « argv », « setenv » : les mots de l'utilisateur mènent aux blocs. Celui dont le nom dit ce mot
    # vient d'abord : « saisie », c'est une popup, puis la demande dans la console.
    for word, *blocks in (("cmd", "Exécuter une commande"), ("saisie", "Popup de saisie", "Demander un texte"), ("clavier", "Demander un texte"),
                          ("argv", "Arguments du programme"), ("setenv", "Modifier l'environnement")):
        pose = open_pose(page)
        page.keyboard.type(word)
        expect(pose.locator(".pose-item .pose-name").first).to_have_text(blocks[0])
        assert set(blocks) <= set(names(pose)), names(pose)
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
