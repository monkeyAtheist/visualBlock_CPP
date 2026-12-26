"""Le navigateur de fichiers de l'éditeur (Playwright + Chromium) : parcourir le disque pour choisir un fichier à
ouvrir, un fichier à écrire ou un dossier — les emplacements, le fil d'Ariane, la liste et ses tris, le clavier, les
sortes de fichiers, ce qu'il retient d'une fois sur l'autre.

Ces essais l'ouvrent comme le fait l'éditeur (« browse », workspace.js) sur un dossier garni à côté du workspace ; ce
qu'en font les projets est dans test_ui_projets.py, ce qu'en font les blocs dans test_ui_chemins.py.

    python3 -m pytest tests/test_ui_navigateur_fichiers.py
"""
import os
import time

from playwright.sync_api import expect

from test_ui import app, browser  # noqa: F401


# --- aides ------------------------------------------------------------------------------------

FICHIERS = {"notes.txt": 420, "relevé 2.csv": 18234, "relevé 10.csv": 96, "Config.ini": 1, "photo banc.png": 2_340_112, "LISEZMOI": 0, ".caché": 7}


def garnir(srv):
    """Un dossier « banc » à côté du workspace : deux dossiers, des fichiers de plusieurs sortes, un fichier caché.
    Chaque fichier est d'un jour plus ancien que le précédent."""
    banc = os.path.join(srv.tmp, "banc")
    os.makedirs(os.path.join(banc, "Mesures été"))
    os.makedirs(os.path.join(banc, "archives"))
    now = time.time()
    for k, (name, size) in enumerate(FICHIERS.items()):
        with open(os.path.join(banc, name), "wb") as f:
            f.write(b"x" * size)
        os.utime(os.path.join(banc, name), (now - 86400 * (k + 1), now - 86400 * (k + 1)))
    for k in range(3):
        open(os.path.join(banc, "Mesures été", f"mesure {k}.csv"), "w").close()
    return banc


def parcourir(page, **opts):
    """Ouvre le navigateur de fichiers comme le fait l'éditeur ; ce qu'il rendra se lit avec choix()."""
    page.evaluate("""async (opts) => {
        const { browse } = await import('/js/workspace.js');
        window.__choix = undefined;
        browse(opts).then((c) => { window.__choix = c; });
    }""", opts)
    expect(page.locator(".dialog.fb")).to_be_visible()
    expect(page.locator(".fb-crumb.here")).to_have_count(1)        # le premier dossier est lu


def choix(page):
    """Ce que la boîte a rendu, une fois refermée : le choix, ou None."""
    page.wait_for_function("window.__choix !== undefined")
    expect(page.locator(".dialog.fb")).to_have_count(0)
    return page.evaluate("window.__choix")


def noms(page):
    return page.locator(".fb-row[data-name] .fb-name")


def ligne(page, name):
    return page.locator(f'.fb-row[data-name="{name}"]')


def montre(page, path):
    """Attend que la boîte montre ce dossier : on y arrive après une lecture du disque."""
    expect(page.locator(".fb-crumb.here")).to_have_attribute("data-path", path)


def ok(page):
    return page.locator("[data-key=fb-ok]")


TEXTE = [{"name": "Fichiers texte", "patterns": ["*.txt", "*.csv"]}]


# --- essais -----------------------------------------------------------------------------------

def test_choisir_un_fichier_a_ouvrir(app):
    """Un fichier qui existe : la boîte dit pour qui l'on choisit, montre les dossiers puis les fichiers de la sorte
    demandée, avec leur date, leur sorte et leur taille ; un clic sélectionne, le bouton ou un double-clic prend le
    fichier, et un double-clic sur un dossier l'ouvre. Un nom saisi doit exister — c'est le disque qui tranche, pas la
    liste. Annuler, Échap et un clic hors de la boîte ne rendent rien."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Choisir un fichier", subtitle="pour l'entrée « chemin » de « Lire un fichier texte »", mode="open",
              okLabel="Choisir ce fichier", start=banc, filters=TEXTE)
    expect(page.locator(".fb-head h3")).to_have_text("Choisir un fichier")
    expect(page.locator(".fb-sub")).to_have_text("pour l'entrée « chemin » de « Lire un fichier texte »")
    montre(page, banc)
    assert page.locator(".fb-crumb").all_inner_texts()[-2:] == [os.path.basename(srv.tmp), "banc"]
    # Les dossiers d'abord, puis les fichiers de la sorte demandée ; « 2 » vient avant « 10 », et la casse ne compte pas.
    expect(noms(page)).to_have_text(["archives", "Mesures été", "notes.txt", "relevé 2.csv", "relevé 10.csv"])
    expect(page.locator("[data-key=fb-filter] option")).to_have_text(["Fichiers texte (*.txt;*.csv)", "Tous les fichiers (*.*)"])
    page.locator("[data-key=fb-filter]").select_option(label="Tous les fichiers (*.*)")
    expect(noms(page)).to_have_text(["archives", "Mesures été", "Config.ini", "LISEZMOI", "notes.txt", "photo banc.png", "relevé 2.csv", "relevé 10.csv"])
    # Chaque ligne dit sa date, sa sorte, sa taille ; un dossier n'a pas de taille.
    stamp = time.strftime("%d/%m/%Y %H:%M", time.localtime(os.path.getmtime(os.path.join(banc, "notes.txt"))))
    assert ligne(page, "notes.txt").locator("span.fb-c-date, span.fb-c-type, span.fb-c-size").all_inner_texts() == [stamp, "Fichier TXT", "420 octets"]
    cells = lambda name: ligne(page, name).locator("span.fb-c-type, span.fb-c-size").all_inner_texts()  # noqa: E731
    assert cells("relevé 2.csv") == ["Fichier CSV", "18\u00a0Ko"] and cells("photo banc.png") == ["Fichier PNG", "2,2\u00a0Mo"]
    assert cells("LISEZMOI") == ["Fichier", "0 octets"] and cells("Config.ini") == ["Fichier INI", "1 octet"] and cells("archives") == ["Dossier", ""]
    # Rien de choisi : la boîte le demande. Un clic sélectionne, et le nom s'écrit dans le champ.
    ok(page).click()
    expect(page.locator(".fb-error")).to_have_text("Choisissez un fichier dans la liste, ou saisissez son nom.")
    ligne(page, "relevé 2.csv").click()
    expect(ligne(page, "relevé 2.csv")).to_have_class("fb-row file selected")
    expect(page.locator("[data-key=fb-name]")).to_have_value("relevé 2.csv")
    expect(page.locator(".fb-error")).to_have_text("")
    expect(ok(page)).to_have_text("Choisir ce fichier")
    ok(page).click()
    assert choix(page) == {"path": os.path.join(banc, "relevé 2.csv"), "dir": banc, "name": "relevé 2.csv", "isDir": False, "exists": True, "info": {}}

    # Un double-clic sur un fichier le prend ; sur un dossier, il l'ouvre. Le fichier d'où partir est sélectionné.
    parcourir(page, title="Choisir un fichier", mode="open", start=os.path.join(banc, "notes.txt"))
    expect(ligne(page, "notes.txt")).to_have_class("fb-row file selected")
    expect(page.locator("[data-key=fb-name]")).to_have_value("notes.txt")
    expect(page.locator("[data-key=fb-filter]")).to_be_hidden()               # une seule sorte : pas de liste
    ligne(page, "Mesures été").dblclick()
    expect(noms(page)).to_have_text(["mesure 0.csv", "mesure 1.csv", "mesure 2.csv"])
    montre(page, os.path.join(banc, "Mesures été"))
    ligne(page, "mesure 1.csv").dblclick()
    assert choix(page)["path"] == os.path.join(banc, "Mesures été", "mesure 1.csv")

    # Un nom saisi : il doit exister. Le bouton ouvre le dossier sélectionné plutôt que de le prendre pour un fichier.
    parcourir(page, title="Choisir un fichier", mode="open", start=banc)
    page.locator("[data-key=fb-name]").fill("absent.txt")
    page.locator("[data-key=fb-name]").press("Enter")
    expect(page.locator(".fb-error")).to_have_text("« absent.txt » n'existe pas dans ce dossier.")
    page.locator("[data-key=fb-name]").fill(".caché")                         # caché, donc hors de la liste : le disque tranche
    ligne(page, "archives").click()
    expect(ok(page)).to_have_text("Ouvrir le dossier")
    expect(page.locator("[data-key=fb-name]")).to_have_value(".caché")        # un dossier sélectionné ne change pas le nom saisi
    ok(page).click()
    expect(page.locator(".fb-empty")).to_have_text("Ce dossier est vide.")
    montre(page, os.path.join(banc, "archives"))
    page.locator("[data-key=fb-up]").click()
    expect(ligne(page, "archives")).to_have_class("fb-row dir selected")      # on retrouve le dossier d'où l'on vient
    page.locator("[data-key=fb-name]").fill(".caché")
    page.locator("[data-key=fb-name]").press("Enter")
    assert choix(page) == {"path": os.path.join(banc, ".caché"), "dir": banc, "name": ".caché", "isDir": False, "exists": True, "info": {}}

    # Annuler, Échap et un clic hors de la boîte la referment sans rien rendre.
    for close in (lambda: page.locator("[data-key=fb-cancel]").click(), lambda: page.keyboard.press("Escape"), lambda: page.mouse.click(5, 5)):
        parcourir(page, title="Choisir un fichier", mode="open", start=banc)
        close()
        assert choix(page) is None


def test_aller_d_un_dossier_a_l_autre(app):
    """Précédent, suivant, remonter ; le fil d'Ariane, dont chaque étape se clique ; les emplacements (le workspace, la
    racine du disque) ; un chemin saisi ou collé, entre guillemets s'il le faut — celui d'un fichier le montre dans son
    dossier, celui qui ne mène nulle part est dit, sans quitter la boîte."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Parcourir", mode="open", start=banc)
    back, forward, up = (page.locator(f"[data-key=fb-{k}]") for k in ("back", "forward", "up"))
    expect(back).to_be_disabled()
    expect(forward).to_be_disabled()
    ligne(page, "Mesures été").dblclick()
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    expect(back).to_be_enabled()
    up.click()
    expect(page.locator(".fb-crumb.here")).to_have_text("banc")
    back.click()                                                              # précédent : là d'où l'on vient de remonter
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    back.click()
    expect(page.locator(".fb-crumb.here")).to_have_text("banc")
    expect(forward).to_be_enabled()
    forward.click()
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    # Le fil d'Ariane : un clic sur une étape y mène, et montre d'où l'on vient.
    page.locator(".fb-crumb", has_text=os.path.basename(srv.tmp)).click()
    expect(noms(page)).to_have_text(["banc", "ws"])
    expect(ligne(page, "banc")).to_have_class("fb-row dir selected")
    montre(page, srv.tmp)
    # Les emplacements : le workspace ouvert, le dossier personnel, les disques ; celui où l'on est se voit.
    place = page.locator(".fb-place[data-id=workspace]")
    expect(place).to_have_text("Workspace")
    assert place.get_attribute("data-path") == srv.workspace
    place.click()
    expect(page.locator(".fb-crumb.here")).to_have_text("ws")
    expect(place).to_have_class("fb-place here")
    expect(noms(page).first).to_have_text("Demo")
    page.locator(".fb-place[data-id=root]").click()
    expect(page.locator(".fb-place[data-id=root]")).to_have_text("Racine du disque")
    montre(page, "/")
    expect(up).to_be_disabled()                                               # rien au-dessus de la racine
    expect(page.locator(".fb-places-title")).to_have_text(["Emplacements", "Ordinateur"])

    # Saisir ou coller un chemin : le crayon, un clic sur le dossier montré, Ctrl+L ou F4 ouvrent le champ.
    page.locator("[data-key=fb-edit-path]").click()
    field = page.locator(".fb-path-input")
    expect(field).to_be_focused()
    expect(field).to_have_value("/")
    field.fill(os.path.join(banc, "Mesures été"))
    field.press("Enter")
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    expect(field).to_be_hidden()
    expect(page.locator(".dialog.fb")).to_be_visible()                        # Entrée a ouvert le chemin, pas validé la boîte
    page.keyboard.press("Control+l")
    expect(field).to_be_focused()
    field.fill('"' + os.path.join(banc, "notes.txt") + '"')                   # le chemin d'un fichier, entre guillemets comme
    field.press("Enter")                                                      # « Copier en tant que chemin » le donne
    expect(page.locator(".fb-crumb.here")).to_have_text("banc")
    expect(ligne(page, "notes.txt")).to_have_class("fb-row file selected")
    # Un chemin qui ne mène nulle part : la boîte le dit, garde la saisie et reste où elle était.
    page.keyboard.press("F4")
    field.fill(os.path.join(srv.tmp, "nulle part"))
    field.press("Enter")
    expect(page.locator(".fb-error")).to_contain_text("Dossier introuvable")
    expect(field).to_be_focused()
    expect(field).to_have_value(os.path.join(srv.tmp, "nulle part"))
    page.keyboard.press("Escape")                                             # Échap quitte la saisie, pas la boîte
    expect(field).to_be_hidden()
    expect(page.locator(".dialog.fb")).to_be_visible()
    montre(page, banc)
    page.locator(".fb-crumb.here").click()                                    # un clic sur le dossier montré : son chemin, à modifier
    expect(field).to_be_focused()
    expect(field).to_have_value(banc)
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    assert choix(page) is None


def test_le_clavier_dans_la_liste(app):
    """Tout se fait au clavier : les flèches, Début, Fin, la frappe d'un nom (sans accents ni casse, et qui repart de zéro
    après une pause), Entrée, Retour arrière, Alt+flèches, F5. Les touches restent dans la boîte : F5 ne lance pas le
    projet, Suppr et Ctrl+A n'atteignent pas le diagramme qu'elle couvre."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Parcourir", mode="open", start=banc)
    liste = page.locator(".fb-list")
    expect(liste).to_be_focused()                                             # d'emblée, le clavier est dans la liste
    selected = page.locator(".fb-row.selected")
    page.keyboard.press("ArrowDown")
    expect(selected).to_have_attribute("data-name", "archives")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(selected).to_have_attribute("data-name", "Config.ini")
    expect(page.locator("[data-key=fb-name]")).to_have_value("Config.ini")
    page.keyboard.press("ArrowUp")
    expect(selected).to_have_attribute("data-name", "Mesures été")
    page.keyboard.press("End")
    expect(selected).to_have_attribute("data-name", "relevé 10.csv")
    page.keyboard.press("Home")
    expect(selected).to_have_attribute("data-name", "archives")
    # Taper le début d'un nom y saute, sans tenir compte des accents ni de la casse.
    page.keyboard.type("rel")
    expect(selected).to_have_attribute("data-name", "relevé 2.csv")
    page.wait_for_timeout(900)                                                # une pause : la frappe repart de zéro
    page.keyboard.type("mes")
    expect(selected).to_have_attribute("data-name", "Mesures été")
    # Entrée ouvre le dossier sélectionné ; Retour arrière remonte ; Alt+flèches parcourent l'historique.
    page.keyboard.press("Enter")
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    expect(liste).to_be_focused()
    page.keyboard.press("Backspace")
    expect(page.locator(".fb-crumb.here")).to_have_text("banc")
    expect(selected).to_have_attribute("data-name", "Mesures été")
    page.keyboard.press("Alt+ArrowLeft")
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    page.keyboard.press("Alt+ArrowUp")
    expect(page.locator(".fb-crumb.here")).to_have_text("banc")
    # F5 relit le dossier — et ne lance pas le projet, comme il le fait dans l'éditeur.
    open(os.path.join(banc, "arrivé.txt"), "w").close()
    page.keyboard.press("F5")
    expect(ligne(page, "arrivé.txt")).to_have_count(1)
    assert srv.get("/api/job?since=0")[1]["running"] is False and srv.get("/api/job?since=0")[1]["entries"] == []
    # Un clic sur un texte de la boîte ôte le clavier de tout champ : il revient à la liste à la première touche, et
    # rien n'atteint le diagramme que la boîte couvre.
    nodes = page.locator(".node").count()
    page.locator(".fb-head h3").click()
    page.keyboard.press("ArrowDown")
    expect(liste).to_be_focused()
    page.keyboard.press("Delete")
    page.keyboard.press("Control+a")
    assert page.locator(".node").count() == nodes and page.locator(".node.selected").count() == 0
    # Entrée sur un fichier le prend.
    page.keyboard.type("notes")
    expect(selected).to_have_attribute("data-name", "notes.txt")
    page.keyboard.press("Enter")
    assert choix(page)["path"] == os.path.join(banc, "notes.txt")
    assert page.locator(".node").count() == nodes


def test_trier_filtrer_et_montrer_ce_qui_est_cache(app):
    """Les en-têtes trient — par nom, taille, date, sorte ; un second clic inverse, les dossiers restent en tête, et le tri
    est retenu. « Filtrer ce dossier » ne garde que les noms qui contiennent ce qu'on tape. « Éléments cachés » montre ce
    que le système cache, estompé."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Parcourir", mode="open", start=banc)
    files = ["Config.ini", "LISEZMOI", "notes.txt", "photo banc.png", "relevé 2.csv", "relevé 10.csv"]
    dirs = ["archives", "Mesures été"]
    expect(noms(page)).to_have_text(dirs + files)
    expect(page.locator(".fb-col.sorted")).to_have_text("Nom▲")
    col = lambda key: page.locator(f'.fb-col[data-sort="{key}"]')  # noqa: E731
    # Par taille : les plus gros d'abord, puis l'inverse au second clic ; les dossiers restent en tête.
    col("size").click()
    expect(noms(page)).to_have_text(dirs + ["photo banc.png", "relevé 2.csv", "notes.txt", "relevé 10.csv", "Config.ini", "LISEZMOI"])
    expect(page.locator(".fb-col.sorted")).to_have_text("Taille▼")
    col("size").click()
    expect(noms(page)).to_have_text(dirs + ["LISEZMOI", "Config.ini", "relevé 10.csv", "notes.txt", "relevé 2.csv", "photo banc.png"])
    # Par date : les plus récents d'abord (garnir() vieillit chaque fichier d'un jour de plus).
    col("mtime").click()
    expect(noms(page).nth(2)).to_have_text("notes.txt")
    assert noms(page).all_inner_texts()[2:] == ["notes.txt", "relevé 2.csv", "relevé 10.csv", "Config.ini", "photo banc.png", "LISEZMOI"]
    col("type").click()
    assert noms(page).all_inner_texts()[2:] == ["LISEZMOI", "relevé 2.csv", "relevé 10.csv", "Config.ini", "photo banc.png", "notes.txt"]
    col("name").click()
    col("name").click()                                                       # par nom, à rebours
    expect(noms(page)).to_have_text(["Mesures été", "archives"] + files[::-1])

    # Le champ « Filtrer ce dossier » : ce qui contient le texte, sans accents ni casse.
    query = page.locator(".fb-query")
    query.fill("ETE")
    expect(noms(page)).to_have_text(["Mesures été"])
    query.fill("rel")
    expect(noms(page)).to_have_text(["relevé 10.csv", "relevé 2.csv"])
    query.press("Enter")                                                      # Entrée passe à la liste, sans valider la boîte
    expect(page.locator(".fb-list")).to_be_focused()
    expect(page.locator(".fb-row.selected")).to_have_attribute("data-name", "relevé 10.csv")
    query.fill("zzz")
    expect(page.locator(".fb-empty")).to_have_text("Rien ne contient « zzz » dans ce dossier.")
    ligne_vide = page.locator(".fb-row[data-name]")
    expect(ligne_vide).to_have_count(0)
    page.locator("[data-key=fb-up]").click()                                  # le filtre ne suit pas d'un dossier à l'autre
    expect(query).to_have_value("")
    page.keyboard.press("Alt+ArrowLeft")
    expect(page.locator(".fb-crumb.here")).to_have_text("banc")

    # Ce que le système cache ne se montre que si on le demande.
    expect(ligne(page, ".caché")).to_have_count(0)
    page.locator("[data-key=fb-hidden]").check()
    expect(ligne(page, ".caché")).to_have_class("fb-row file hid")
    page.keyboard.press("Escape")
    assert choix(page) is None
    # Le tri et les éléments cachés sont retenus d'une fois sur l'autre.
    parcourir(page, title="Parcourir", mode="open", start=banc)
    expect(page.locator(".fb-col.sorted")).to_have_text("Nom▼")
    expect(page.locator("[data-key=fb-hidden]")).to_be_checked()
    expect(noms(page)).to_have_text(["Mesures été", "archives"] + files[::-1] + [".caché"])
    page.locator("[data-key=fb-hidden]").uncheck()
    expect(ligne(page, ".caché")).to_have_count(0)
    # Aucun fichier de la sorte demandée : la liste le dit.
    page.keyboard.press("Escape")
    parcourir(page, title="Parcourir", mode="open", start=os.path.join(banc, "Mesures été"), filters=[{"name": "Images", "patterns": ["*.png", "*.bmp"]}])
    expect(page.locator(".fb-empty")).to_have_text("Aucun fichier de cette sorte dans ce dossier.")
    page.keyboard.press("Escape")


def test_creer_un_dossier(app):
    """« Nouveau dossier » ouvre une ligne de saisie en tête de liste, son nom prêt à être remplacé : Entrée crée le dossier
    sur le disque et le sélectionne. Un nom déjà pris, un nom refusé sont dits dans la boîte ; Échap renonce."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Parcourir", mode="folder", start=banc)
    page.locator("[data-key=fb-new-folder]").click()
    field = page.locator("[data-key=fb-new-name]")
    expect(field).to_be_focused()
    expect(field).to_have_value("Nouveau dossier")
    assert page.evaluate("[document.activeElement.selectionStart, document.activeElement.selectionEnd]") == [0, len("Nouveau dossier")]
    page.keyboard.type("Essais 2027")
    page.keyboard.press("Enter")
    expect(ligne(page, "Essais 2027")).to_have_class("fb-row dir selected")   # créé, montré, sélectionné
    assert os.path.isdir(os.path.join(banc, "Essais 2027"))
    expect(field).to_have_count(0)
    expect(page.locator(".dialog.fb")).to_be_visible()
    expect(page.locator(".fb-chosen-path")).to_have_text(os.path.join(banc, "Essais 2027"))
    # Le même nom : refusé, et la saisie reste ouverte. Échap la referme sans refermer la boîte.
    page.keyboard.press("Control+Shift+N")
    expect(field).to_be_focused()
    field.fill("essais 2027" if os.path.exists(os.path.join(banc, "essais 2027")) else "Essais 2027")
    page.locator("[data-key=fb-new-create]").click()
    expect(page.locator(".fb-error")).to_contain_text("existe déjà dans ce dossier")
    expect(field).to_be_focused()
    field.fill("a/b")
    field.press("Enter")
    expect(page.locator(".fb-error")).to_contain_text("Nom de dossier refusé")
    page.keyboard.press("Escape")
    expect(field).to_have_count(0)
    expect(page.locator(".dialog.fb")).to_be_visible()
    page.locator("[data-key=fb-new-folder]").click()
    page.locator("[data-key=fb-new-cancel]").click()
    expect(field).to_have_count(0)
    assert sorted(os.listdir(banc)) == sorted(list(FICHIERS) + ["Mesures été", "archives", "Essais 2027"])
    ok(page).click()
    assert choix(page)["path"] == os.path.join(banc, "Essais 2027")


def test_choisir_un_dossier(app):
    """Un dossier : pas de nom à saisir, les fichiers se voient sans se choisir. Le choix est le dossier sélectionné, ou,
    sans sélection, le dossier montré — la boîte l'écrit en toutes lettres avant qu'on valide."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Choisir un dossier", mode="folder", okLabel="Choisir ce dossier", start=banc)
    expect(page.locator(".fb-line")).to_be_hidden()                           # pas de nom à saisir
    chosen = page.locator(".fb-chosen-path")
    expect(page.locator(".fb-chosen .fb-label")).to_have_text("Dossier choisi")
    expect(chosen).to_have_text(banc)                                         # rien de sélectionné : le dossier montré
    # Les fichiers se voient, pour s'y retrouver, mais ne se choisissent pas.
    expect(ligne(page, "notes.txt")).to_have_class("fb-row file dim")
    ligne(page, "notes.txt").click()
    expect(page.locator(".fb-row.selected")).to_have_count(0)
    ligne(page, "notes.txt").dblclick()
    expect(page.locator(".dialog.fb")).to_be_visible()
    ligne(page, "Mesures été").click()
    expect(chosen).to_have_text(os.path.join(banc, "Mesures été"))
    expect(ok(page)).to_have_text("Choisir ce dossier")
    # Un clic dans le vide de la liste, ou Ctrl+clic sur la ligne, ne garde rien de sélectionné.
    page.locator(".fb-list").click(position={"x": 300, "y": 380})
    expect(page.locator(".fb-row.selected")).to_have_count(0)
    expect(chosen).to_have_text(banc)
    ligne(page, "archives").click()
    ligne(page, "archives").click(modifiers=["Control"])
    expect(chosen).to_have_text(banc)
    # Remonter ne sélectionne pas le dossier d'où l'on sort : le choix est le dossier montré.
    ligne(page, "Mesures été").dblclick()
    montre(page, os.path.join(banc, "Mesures été"))
    expect(chosen).to_have_text(os.path.join(banc, "Mesures été"))
    page.keyboard.press("Backspace")
    montre(page, banc)
    expect(chosen).to_have_text(banc)
    expect(page.locator(".fb-row.selected")).to_have_count(0)
    ligne(page, "Mesures été").click()
    ok(page).click()
    assert choix(page) == {"path": os.path.join(banc, "Mesures été"), "dir": banc, "name": "Mesures été", "isDir": True, "exists": True,
                           "info": {"project": False, "workspace": False}}
    parcourir(page, title="Choisir un dossier", mode="folder", start=banc)
    ok(page).click()
    picked = choix(page)
    assert (picked["path"], picked["dir"], picked["name"], picked["isDir"]) == (banc, banc, "", True)


def test_choisir_un_fichier_a_ecrire(app):
    """Un fichier à écrire : un nom dans un dossier, qui n'a pas à exister, et rien n'est écrit. Un nom sans extension prend
    celle de la sorte choisie ; un nom vide, des caractères interdits sont refusés ; un chemin saisi dans le champ du nom
    mène à son dossier, s'il existe."""
    srv, page = app
    banc = garnir(srv)
    csv = [{"name": "Fichiers CSV", "patterns": ["*.csv"]}]
    parcourir(page, title="Enregistrer sous", mode="save", okLabel="Choisir", start=banc, name="résultats.csv", filters=csv)
    name = page.locator("[data-key=fb-name]")
    expect(name).to_be_focused()                                              # le nom proposé, prêt à être remplacé
    expect(name).to_have_value("résultats.csv")
    expect(noms(page)).to_have_text(["archives", "Mesures été", "relevé 2.csv", "relevé 10.csv"])
    # Un nom sans extension prend celle de la sorte choisie ; le fichier n'a pas à exister.
    name.fill("essai")
    name.press("Enter")
    assert choix(page) == {"path": os.path.join(banc, "essai.csv"), "dir": banc, "name": "essai.csv", "isDir": False, "exists": False, "info": {}}
    assert not os.path.exists(os.path.join(banc, "essai.csv"))                # choisir un chemin n'écrit rien

    parcourir(page, title="Enregistrer sous", mode="save", start=banc, filters=csv)
    name = page.locator("[data-key=fb-name]")
    ok(page).click()
    expect(page.locator(".fb-error")).to_have_text("Saisissez le nom du fichier.")
    name.fill("a<b.csv")
    ok(page).click()
    expect(page.locator(".fb-error")).to_contain_text("Caractères interdits dans un nom de fichier")
    name.fill("notes.TXT")                                                    # une extension saisie est gardée telle quelle
    ok(page).click()
    assert choix(page)["name"] == "notes.TXT"
    # Un fichier qui existe se choisit d'un clic : son nom vient dans le champ.
    parcourir(page, title="Enregistrer sous", mode="save", start=banc, filters=csv)
    ligne(page, "relevé 2.csv").click()
    expect(page.locator("[data-key=fb-name]")).to_have_value("relevé 2.csv")
    ok(page).click()
    picked = choix(page)
    assert picked["path"] == os.path.join(banc, "relevé 2.csv") and picked["exists"] is True
    # Le chemin d'un fichier d'où partir : son dossier s'ouvre, son nom est proposé.
    parcourir(page, title="Enregistrer sous", mode="save", start=os.path.join(banc, "Mesures été", "mesure 1.csv"))
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    expect(page.locator("[data-key=fb-name]")).to_have_value("mesure 1.csv")
    # Un chemin entier saisi dans le champ du nom : on y va, et le fichier est pris là-bas — si son dossier existe.
    name = page.locator("[data-key=fb-name]")
    name.fill(os.path.join(banc, "absent", "x.csv"))
    name.press("Enter")
    expect(page.locator(".fb-error")).to_contain_text("Dossier introuvable")
    expect(page.locator(".dialog.fb")).to_be_visible()
    name.fill(os.path.join(banc, "archives"))                                 # un dossier : on l'ouvre
    name.press("Enter")
    expect(page.locator(".fb-crumb.here")).to_have_text("archives")
    expect(name).to_have_value("")
    name.fill(os.path.join(banc, "nouveau.log"))
    name.press("Enter")
    assert choix(page) == {"path": os.path.join(banc, "nouveau.log"), "dir": banc, "name": "nouveau.log", "isDir": False, "exists": False, "info": {}}
    # De même pour un fichier à ouvrir : le chemin entier d'un fichier qui existe est pris d'un coup.
    parcourir(page, title="Ouvrir", mode="open", start=srv.workspace)
    page.locator("[data-key=fb-name]").fill(os.path.join(banc, "notes.txt"))
    page.locator("[data-key=fb-name]").press("Enter")
    assert choix(page) == {"path": os.path.join(banc, "notes.txt"), "dir": banc, "name": "notes.txt", "isDir": False, "exists": True, "info": {}}
    parcourir(page, title="Ouvrir", mode="open", start=srv.workspace)
    page.locator("[data-key=fb-name]").fill(os.path.join(banc, "absent.txt"))
    page.locator("[data-key=fb-name]").press("Enter")
    expect(page.locator(".fb-error")).to_have_text("Introuvable : " + os.path.join(banc, "absent.txt"))
    page.keyboard.press("Escape")


def test_choisir_un_fichier_ou_un_dossier(app):
    """Le quatrième mode : pour un bloc à qui l'un et l'autre conviennent (« Le fichier existe ? », « Supprimer »)."""
    srv, page = app
    banc = garnir(srv)
    parcourir(page, title="Choisir un fichier ou un dossier", mode="any", okLabel="Choisir", start=banc)
    here = page.locator("[data-key=fb-here]")
    expect(here).to_have_text("Choisir ce dossier")
    expect(page.locator(".fb-line .fb-label")).to_have_text("Nom")
    ligne(page, "archives").click()
    expect(here).to_have_text("Choisir « archives »")                         # le dossier sélectionné, d'un bouton
    expect(ok(page)).to_have_text("Ouvrir le dossier")                        # l'autre l'ouvre
    here.click()
    assert choix(page) == {"path": os.path.join(banc, "archives"), "dir": banc, "name": "archives", "isDir": True, "exists": True,
                           "info": {"project": False, "workspace": False}}
    parcourir(page, title="Choisir un fichier ou un dossier", mode="any", start=banc)
    page.locator("[data-key=fb-here]").click()                                # rien de sélectionné : le dossier montré
    picked = choix(page)
    assert (picked["path"], picked["isDir"], picked["name"]) == (banc, True, "")
    parcourir(page, title="Choisir un fichier ou un dossier", mode="any", start=banc)
    ligne(page, "notes.txt").click()
    expect(page.locator("[data-key=fb-here]")).to_have_text("Choisir ce dossier")
    ok(page).click()
    assert choix(page)["path"] == os.path.join(banc, "notes.txt")
    parcourir(page, title="Choisir un fichier ou un dossier", mode="any", start=banc)
    page.locator("[data-key=fb-name]").fill("pas encore là.txt")              # ce qui n'existe pas encore se nomme
    ok(page).click()
    picked = choix(page)
    assert (picked["path"], picked["exists"], picked["isDir"]) == (os.path.join(banc, "pas encore là.txt"), False, False)
    # Dans les autres modes, ce bouton n'existe pas.
    parcourir(page, title="Ouvrir", mode="open", start=banc)
    expect(page.locator("[data-key=fb-here]")).to_be_hidden()
    page.keyboard.press("Escape")


def test_ce_que_la_boite_retient(app):
    """D'une fois sur l'autre : le dernier dossier de chaque usage, et les dossiers récents, proposés à gauche. Un dossier
    d'où partir passe avant ; ce qui est retenu et n'existe plus ne bloque rien."""
    srv, page = app
    banc = garnir(srv)
    # Sans rien de retenu ni dossier d'où partir : le dossier qui contient le workspace.
    parcourir(page, title="Ouvrir", mode="open", purpose="essai")
    montre(page, srv.tmp)
    expect(page.locator(".fb-places-title")).to_have_text(["Emplacements", "Ordinateur"])
    page.locator(".fb-path-input").evaluate("(el, path) => { el.hidden = false; el.value = path; }", os.path.join(banc, "Mesures été"))
    page.locator(".fb-path-input").press("Enter")
    ligne(page, "mesure 2.csv").dblclick()
    assert choix(page)["dir"] == os.path.join(banc, "Mesures été")
    # La fois suivante, pour le même usage : le dossier du dernier choix, qui figure aussi parmi les dossiers récents.
    parcourir(page, title="Ouvrir", mode="open", purpose="essai")
    montre(page, os.path.join(banc, "Mesures été"))
    expect(page.locator(".fb-places-title")).to_have_text(["Emplacements", "Dossiers récents", "Ordinateur"])
    recent = page.locator(".fb-place[data-id=recent]")
    expect(recent).to_have_text(["Mesures été"])
    assert recent.get_attribute("data-path") == os.path.join(banc, "Mesures été") and recent.get_attribute("class") == "fb-place here"
    page.keyboard.press("Escape")
    # Un autre usage ne s'en souvient pas ; un dossier d'où partir passe avant ce qui est retenu.
    parcourir(page, title="Ouvrir", mode="open", purpose="autre")
    montre(page, srv.tmp)
    page.locator(".fb-place[data-id=recent]").click()
    expect(page.locator(".fb-crumb.here")).to_have_text("Mesures été")
    page.keyboard.press("Escape")
    parcourir(page, title="Ouvrir", mode="open", purpose="essai", start=srv.workspace)
    montre(page, srv.workspace)
    page.keyboard.press("Escape")
    # Un dossier choisi : on repart de celui qui le contient, et c'est lui qui est récent. Un choix refermé ne retient rien.
    parcourir(page, title="Dossier", mode="folder", purpose="dossier", start=os.path.join(banc, "archives"))
    ok(page).click()
    assert choix(page)["path"] == os.path.join(banc, "archives")
    parcourir(page, title="Dossier", mode="folder", purpose="dossier")
    montre(page, banc)
    expect(page.locator(".fb-place[data-id=recent]")).to_have_text(["archives", "Mesures été"])
    page.keyboard.press("Escape")
    # Ce qui est retenu peut ne plus exister : la boîte part d'ailleurs, sans rien dire.
    os.rename(os.path.join(banc, "Mesures été"), os.path.join(banc, "Mesures hiver"))
    parcourir(page, title="Ouvrir", mode="open", purpose="essai")
    montre(page, srv.tmp)
    expect(page.locator(".fb-error")).to_have_text("")
    page.locator(".fb-place[data-id=recent]").nth(1).click()                  # un dossier récent disparu : la boîte le dit
    expect(page.locator(".fb-error")).to_contain_text("Dossier introuvable")
    montre(page, srv.tmp)
    page.keyboard.press("Escape")
    # Un départ qui n'existe plus ne bloque pas non plus : « fallback », puis ce que le serveur propose.
    parcourir(page, title="Ouvrir", mode="open", start=os.path.join(banc, "parti"), fallback=banc)
    montre(page, banc)
    page.keyboard.press("Escape")
