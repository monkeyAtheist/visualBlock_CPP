"""Le menu de pose dans l'éditeur (Playwright + Chromium) : clic droit sur la feuille, une tuile par
famille, la plaque de la famille à côté, la recherche, les derniers blocs posés, le clavier, la
présentation en liste repliable, et sa tenue contre les bords de la fenêtre.

    python3 -m pytest tests/test_ui_pose.py
"""
import re

from playwright.sync_api import expect

from test_ui import app, browser, name_variable, new_project, open_vi, place, saved_vi  # noqa: F401
from test_ui_mise_en_page import audit
from test_ui_structures import at, save

FAMILIES = ["Variables", "Structures", "Constantes", "Numérique", "Comparaison", "Booléen", "Bits", "Chaîne", "Tableau", "Dictionnaire", "Cluster", "Énumération", "Classe", "Algèbre", "Analyse",
            "Signal", "Console", "IHM", "Système", "Fichiers", "Image", "Vidéo", "Son", "Wi-Fi", "Bluetooth", "Instruments", "Liaisons", "Web", "Temps", "Synchronisation", "Erreurs"]


# --- aides ------------------------------------------------------------------------------------

def open_pose(page, x=300, y=200):
    """Clic droit sur la feuille, au point (x, y) du canevas : le menu de pose s'ouvre."""
    page.mouse.click(*at(page, x, y), button="right")
    expect(page.locator(".pose")).to_be_visible()
    return page.locator(".pose")


def open_pose_on_empty_sheet(page):
    """Sur un diagramme déjà rempli : clic droit à un endroit où il n'y a que la feuille."""
    spot = page.evaluate("""() => {
      const r = document.getElementById('canvas').getBoundingClientRect();
      const free = (x, y) => document.elementFromPoint(x, y)?.classList.contains('sheet');
      for (let y = r.bottom - 30; y > r.top + 20; y -= 30)
        for (let x = r.left + 30; x < r.right - 420; x += 30)
          if (free(x, y) && free(x + 12, y) && free(x - 12, y) && free(x, y + 12) && free(x, y - 12)) return [x, y];
      return null;
    }""")
    assert spot, "aucune place libre sur la feuille"
    page.mouse.click(*spot, button="right")
    expect(page.locator(".pose")).to_be_visible()
    return page.locator(".pose")


def tile(page, family):
    return page.locator(f'.pose-tile[data-family="{family}"]')


def plate(page):
    return page.locator(".pose-family")


def names(locator):
    return locator.locator(".pose-name").all_inner_texts()


def posed(page, srv, project, vi="Main"):
    """Types des blocs du diagramme, dans l'ordre de leur pose."""
    save(page)
    return [n["type"] for n in saved_vi(srv, project, vi)["diagram"]["nodes"]]


def inside_window(page, locator):
    box = locator.bounding_box()
    size = page.viewport_size
    return box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= size["width"] and box["y"] + box["height"] <= size["height"]


# --- tests ------------------------------------------------------------------------------------

def test_une_tuile_par_famille_et_sa_plaque(app):
    srv, page = app
    new_project(page, "Pose")
    pose = open_pose(page)
    assert pose.locator(".pose-tile-name").all_inner_texts() == FAMILIES       # un projet d'un seul VI : pas de sous-VI à poser
    expect(plate(page)).to_be_hidden()
    expect(pose.locator(".picker-input")).to_be_focused()

    # Le survol d'une tuile ouvre la plaque de sa famille, rangée en sous-groupes ; le surligneur marque la tuile.
    tile(page, "Numérique").hover()
    expect(plate(page)).to_be_visible()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Numérique")
    # 60 blocs (les huit conversions de la 0.39 compris), et les nœuds de propriétés et de méthode d'un complexe (0.19).
    expect(plate(page).locator(".pose-count")).to_have_text("62")
    expect(plate(page).locator(".pose-head")).to_have_text(["Opérations", "Puissances et logarithmes", "Trigonométrie", "Hyperboliques",
                                                            "Arrondis et conversions", "Complexes"])
    expect(tile(page, "Numérique")).to_have_class(re.compile(r"\bopen\b"))
    assert inside_window(page, plate(page))

    # Une autre tuile, une autre plaque.
    tile(page, "Tableau").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Tableau")
    expect(plate(page).locator(".pose-head")).to_have_text(["Constantes", "Créer", "Lire", "Modifier", "Calculer et convertir"])
    expect(tile(page, "Numérique")).not_to_have_class(re.compile(r"\bopen\b"))
    # Aucun nom n'y est coupé : deux constantes au nom voisin se distinguent.
    assert "Constante tableau de booléens" in names(plate(page)) and "Constante tableau de chaînes" in names(plate(page))
    cut = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent)")
    assert cut == [], cut

    # Ce que fait le bloc survolé se lit au bas de la plaque.
    ramp = plate(page).locator(".pose-item", has_text="Rampe")
    ramp.hover()
    expect(plate(page).locator(".pose-info")).to_contain_text("pas")
    ramp.click()
    expect(page.locator(".pose")).to_have_count(0)
    expect(page.locator(".node")).to_have_count(1)

    # Le bloc est posé là où l'on a cliqué : deux poses à 200 px d'écart donnent deux blocs à 200 px d'écart.
    open_pose(page, 500, 320)
    tile(page, "Console").click()                      # le clic ouvre aussi la plaque, sans attendre
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Console")
    plate(page).locator('.pose-item[title="Afficher"]').click()
    save(page)
    nodes = saved_vi(srv, "Pose", "Main")["diagram"]["nodes"]
    assert [n["type"] for n in nodes] == ["arr.ramp", "console.print"]
    assert (nodes[1]["x"] - nodes[0]["x"], nodes[1]["y"] - nodes[0]["y"]) == (200, 120)


def test_ni_nom_ni_symbole_coupe(app):
    """Dans aucune plaque un nom n'est coupé ni un symbole rogné par sa pastille. Les plus longs datent de
    la 0.9 : « Argument tangente hyperbolique », « °→rad »."""
    srv, page = app
    new_project(page, "Pose")
    open_pose(page)
    overflowing = """(els) => els.filter((e) => {
      if (e.querySelector('svg')) return false;
      const r = document.createRange();
      r.selectNodeContents(e);
      return r.getBoundingClientRect().width > e.clientWidth;
    }).map((e) => e.textContent)"""
    for family in FAMILIES:
        tile(page, family).click()                     # le clic ouvre la plaque sans attendre
        expect(plate(page).locator(".pose-fam-name")).to_have_text(family)
        cut = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent)")
        assert cut == [], (family, cut)
        assert plate(page).locator(".sym").evaluate_all(overflowing) == [], family

    # Un symbole trop large pour sa pastille y est écrit plus serré ; les autres gardent leur taille.
    tile(page, "Numérique").click()
    expect(plate(page).locator('.pose-item[title="Degrés en radians"] .sym')).to_have_class(re.compile(r"\blong\b"))
    expect(plate(page).locator('.pose-item[title="Argument cosinus hyperbolique"] .sym')).to_have_class(re.compile(r"\blong\b"))
    expect(plate(page).locator('.pose-item[title="Sinus"] .sym')).not_to_have_class(re.compile(r"\blong\b"))
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)

    # La palette de gauche a les mêmes pastilles.
    assert page.locator(".pal-sym").count() > 90
    assert page.locator(".pal-sym").evaluate_all(overflowing) == []
    assert page.locator(".pal-sym.long").count() >= 5


def test_le_pointeur_traverse_les_tuiles_sans_changer_de_famille(app):
    """Pour aller de la tuile à sa plaque, le pointeur passe sur les tuiles voisines : la plaque ne
    change que s'il s'y attarde."""
    srv, page = app
    new_project(page, "Pose")
    open_pose(page)
    tile(page, "Variables").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Variables")
    target = plate(page).locator('.pose-item[title="Sortie du VI"]')
    box = target.bounding_box()
    # Un seul geste, découpé en pas rapprochés : il survole Structures, Constantes et Numérique au passage.
    page.mouse.move(box["x"] + 30, box["y"] + box["height"] / 2, steps=12)
    page.wait_for_timeout(250)
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Variables")
    expect(target).to_have_class(re.compile(r"\bactive\b"))


def test_une_plaque_fermee_ne_se_rouvre_pas(app):
    """Le survol d'une tuile ouvre sa plaque un instant plus tard. Un clic l'ouvre aussitôt ; si Échap la referme avant que
    cet instant soit passé, elle reste fermée, et le second Échap ferme le menu."""
    srv, page = app
    new_project(page, "Vif")
    open_pose(page)
    page.evaluate("""() => {
        const tuile = document.querySelector('.pose-tile[data-family="Signal"]');
        tuile.dispatchEvent(new PointerEvent('pointerenter'));
        tuile.click();
        if (document.querySelector('.pose-family').hidden) throw new Error('la plaque ne s\\'ouvre pas');
        document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
    }""")
    page.wait_for_timeout(400)
    expect(plate(page)).to_be_hidden()
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)


def test_derniers_poses(app):
    srv, page = app
    new_project(page, "Pose")
    pose = open_pose(page)
    expect(pose.locator(".pose-body > .pose-head")).to_have_count(0)           # rien n'a encore été posé
    tile(page, "Tableau").click()
    plate(page).locator(".pose-item", has_text="Rampe").click()

    # Ce qui est pris dans la palette compte aussi, et le plus récent vient en tête.
    place(page, "Additionner", 520, 120)
    page.locator("#palette-search").fill("")
    pose = open_pose(page, 300, 330)
    expect(pose.locator(".pose-body > .pose-head")).to_have_text(["Derniers posés"])
    recent = pose.locator(".pose-body > .pose-items")
    assert names(recent) == ["Additionner", "Rampe"]
    recent.locator(".pose-item", has_text="Rampe").click()
    assert posed(page, srv, "Pose") == ["arr.ramp", "num.add", "arr.ramp"]

    # Une nouvelle variable se retient par sa portée ; un bloc reposé remonte en tête, sans doublon.
    open_pose(page, 300, 420)
    tile(page, "Variables").click()
    plate(page).locator(".pose-item", has_text="Entrée du VI").click()
    name_variable(page, "gain")
    pose = open_pose(page, 520, 420)
    assert names(pose.locator(".pose-body > .pose-items")) == ["Entrée du VI", "Rampe", "Additionner"]
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)


def test_recherche(app):
    srv, page = app
    new_project(page, "Pose")
    pose = open_pose(page)
    page.keyboard.type("conc")
    results = pose.locator(".pose-results")
    assert names(results) == ["Concaténer", "Concaténer des tableaux", "Mettre bout à bout"]    # celui-ci par son mot-clé « concaténer » (0.52)
    assert results.locator(".pose-of").all_inner_texts() == ["Chaîne", "Tableau", "Son"]      # la famille de chacun
    expect(results.locator(".pose-item").first).to_have_class(re.compile(r"\bactive\b"))
    page.keyboard.press("ArrowDown")
    expect(results.locator(".pose-item").nth(1)).to_have_class(re.compile(r"\bactive\b"))
    page.keyboard.press("Enter")
    expect(page.locator(".pose")).to_have_count(0)

    # Le nom d'abord, puis les mots-clés ; les accents ne comptent pas.
    pose = open_pose(page, 300, 330)
    page.keyboard.type("timer")
    assert names(pose.locator(".pose-results")) == ["Boucle cadencée"]
    pose.locator(".picker-input").fill("chaine")
    assert names(pose.locator(".pose-results"))[:3] == ["Chaîne en nombre", "Chaîne en entier", "Constante chaîne"]   # début du nom, puis début d'un mot
    pose.locator(".picker-input").fill("xyzzy")
    expect(pose.locator(".picker-empty")).to_have_text("Aucun bloc ne correspond.")

    # Échap revient d'un pas : le texte cherché d'abord, le menu ensuite.
    page.keyboard.press("Escape")
    expect(pose.locator(".picker-input")).to_have_value("")
    expect(pose.locator(".pose-tile")).to_have_count(len(FAMILIES))
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)
    assert posed(page, srv, "Pose") == ["arr.concat"]


def test_tout_au_clavier(app):
    srv, page = app
    new_project(page, "Pose")
    pose = open_pose(page)
    active = pose.locator(".pose-target.active")

    # Les flèches déplacent le repère sur les tuiles ; la plaque de la tuile repérée se montre.
    page.keyboard.press("ArrowDown")
    expect(active).to_have_attribute("data-family", "Variables")
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Variables")
    for _ in range(3):
        page.keyboard.press("ArrowRight")
    expect(active).to_have_attribute("data-family", "Numérique")
    page.keyboard.press("ArrowDown")
    expect(active).to_have_attribute("data-family", "Chaîne")
    page.keyboard.press("ArrowDown")
    expect(active).to_have_attribute("data-family", "Énumération")   # Dictionnaire (0.56), Cluster (0.38) et Énumération (0.39) suivent Tableau sur la troisième rangée
    for _ in range(3):
        page.keyboard.press("ArrowLeft")
    expect(active).to_have_attribute("data-family", "Tableau")
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Tableau")
    page.keyboard.press("ArrowRight")
    expect(active).to_have_attribute("data-family", "Dictionnaire")
    page.keyboard.press("ArrowLeft")

    # Entrée : le repère entre dans la plaque. Les flèches y suivent les deux colonnes, d'un sous-groupe
    # à l'autre.
    page.keyboard.press("Enter")
    in_plate = plate(page).locator(".pose-item.active .pose-name")
    expect(in_plate).to_have_text("Constante tableau")
    page.keyboard.press("ArrowRight")
    expect(in_plate).to_have_text("Constante tableau d'entiers")
    page.keyboard.press("ArrowDown")
    expect(in_plate).to_have_text("Constante tableau de chaînes")
    page.keyboard.press("ArrowDown")
    expect(in_plate).to_have_text("Initialiser un tableau")
    expect(plate(page).locator(".pose-info")).to_contain_text("taille")

    # La flèche gauche, depuis la première colonne, ramène le repère sur la tuile, dont la plaque reste
    # montrée ; Entrée y retourne.
    page.keyboard.press("ArrowLeft")
    expect(in_plate).to_have_text("Construire un tableau")
    page.keyboard.press("ArrowLeft")
    expect(in_plate).to_have_count(0)
    expect(active).to_have_attribute("data-family", "Tableau")
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Tableau")
    page.keyboard.press("Enter")
    expect(in_plate).to_have_text("Constante tableau")
    for _ in range(3):
        page.keyboard.press("ArrowDown")
    expect(in_plate).to_have_text("Rampe")
    page.keyboard.press("Enter")
    expect(page.locator(".pose")).to_have_count(0)
    assert posed(page, srv, "Pose") == ["arr.ramp"]

    # Échap : la plaque d'abord, le menu ensuite. Taper un nom à tout moment lance la recherche.
    pose = open_pose(page, 300, 330)
    page.keyboard.press("ArrowDown")                       # le dernier posé
    expect(pose.locator(".pose-item.active .pose-name")).to_have_text("Rampe")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(plate(page)).to_be_visible()
    page.keyboard.type("sin")
    # Le début du nom d'abord, puis le début d'un mot, puis le reste (« dessiner », dans le nom ou les mots-clés de trois blocs de la famille Image ;
    # « sinus », dans les mots-clés de « Générer un son », 0.52).
    assert names(pose.locator(".pose-results")) == ["Sinus", "Sinus hyperbolique", "Sinusoïde", "Arc sinus", "Argument sinus hyperbolique",
                                                    "Cosinus", "Arc cosinus", "Cosinus hyperbolique", "Argument cosinus hyperbolique",
                                                    "Dessiner un rectangle", "Dessiner une ligne", "Écrire un pixel", "Générer un son"]
    expect(plate(page)).to_be_hidden()
    page.keyboard.press("Enter")
    assert posed(page, srv, "Pose") == ["arr.ramp", "num.sin"]
    open_pose(page, 300, 420)
    tile(page, "Temps").click()
    page.keyboard.press("Escape")
    expect(plate(page)).to_be_hidden()
    expect(page.locator(".pose")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".pose")).to_have_count(0)


def test_liste_repliable(app):
    srv, page = app
    new_project(page, "Pose")
    pose = open_pose(page)
    pose.locator('.pose-mode[data-mode="list"]').click()
    expect(pose).to_have_class(re.compile(r"\blist\b"))
    sections = pose.locator(".pose-section")
    assert sections.locator(".pose-name").all_inner_texts() == FAMILIES
    assert set(sections.evaluate_all("(els) => els.map((e) => e.getAttribute('aria-expanded'))")) == {"false"}     # tout est replié
    expect(pose.locator(".pose-item")).to_have_count(0)
    expect(pose.locator(".picker-input")).to_be_focused()

    # Déplier une section montre ses sous-groupes, sans déplacer le menu.
    before = pose.bounding_box()
    section = pose.locator('.pose-section[data-family="Tableau"]')
    section.click()
    expect(section).to_have_attribute("aria-expanded", "true")
    expect(pose.locator(".pose-section-body .pose-head")).to_have_text(["Constantes", "Créer", "Lire", "Modifier", "Calculer et convertir"])
    assert pose.bounding_box() == before
    assert inside_window(page, pose)
    pose.locator(".pose-item", has_text="Rampe").click()

    # Dans une liste qui défile, déplier une section ne la fait pas sauter : son titre reste en vue et
    # son contenu se montre.
    pose = open_pose(page, 300, 330)
    for family in ("Variables", "Structures", "Numérique"):
        pose.locator(f'.pose-section[data-family="{family}"]').click()
    body = pose.locator(".pose-body")
    body.evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
    last = pose.locator('.pose-section[data-family="Erreurs"]')
    last.click()
    expect(last).to_have_attribute("aria-expanded", "true")
    shown = body.evaluate("""(el) => {
      const r = el.getBoundingClientRect();
      const inside = (node) => { const b = node.getBoundingClientRect(); return b.top >= r.top - 1 && b.bottom <= r.bottom + 1; };
      const header = el.querySelector('.pose-section[data-family="Erreurs"]');
      return [inside(header), [...header.nextElementSibling.querySelectorAll('.pose-item')].every(inside), el.scrollTop > 0];
    }""")
    assert shown == [True, True, True], shown
    for family in ("Variables", "Structures", "Numérique", "Erreurs"):
        pose.locator(f'.pose-section[data-family="{family}"]').click()
    # Un clic droit sur le menu n'ouvre pas celui du navigateur par-dessus.
    assert pose.locator(".pose-bar").evaluate("(el) => !el.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true }))")
    page.keyboard.press("Escape")

    # Le choix de la présentation et les sections dépliées se retiennent.
    pose = open_pose(page, 300, 330)
    expect(pose).to_have_class(re.compile(r"\blist\b"))
    expect(pose.locator('.pose-section[data-family="Tableau"]')).to_have_attribute("aria-expanded", "true")
    expect(pose.locator(".pose-body > .pose-head").first).to_have_text("Derniers posés")

    # Au clavier : droite déplie, gauche replie, Entrée pose.
    for _ in range(2):
        page.keyboard.press("ArrowDown")                   # « Rampe », dernier posé, puis « Variables »
    expect(pose.locator(".pose-section.active")).to_have_attribute("data-family", "Variables")
    page.keyboard.press("ArrowRight")
    expect(pose.locator('.pose-section[data-family="Variables"]')).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("ArrowDown")
    expect(pose.locator(".pose-item.active .pose-name")).to_have_text("Variable")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("ArrowLeft")
    expect(pose.locator('.pose-section[data-family="Variables"]')).to_have_attribute("aria-expanded", "false")
    page.keyboard.type("afficher")
    page.keyboard.press("Enter")
    assert posed(page, srv, "Pose") == ["arr.ramp", "console.print"]

    # Retour aux tuiles.
    pose = open_pose(page, 300, 420)
    pose.locator('.pose-mode[data-mode="tiles"]').click()
    expect(pose).not_to_have_class(re.compile(r"\blist\b"))
    expect(pose.locator(".pose-tile")).to_have_count(len(FAMILIES))
    page.keyboard.press("Escape")
    pose = open_pose(page, 300, 420)
    expect(pose.locator(".pose-tile")).to_have_count(len(FAMILIES))


def test_contre_les_bords_de_la_fenetre(app):
    srv, page = app
    new_project(page, "Pose")
    canvas = page.locator("#canvas").bounding_box()

    # Contre le bord droit : la plaque s'ouvre à gauche des tuiles.
    pose = open_pose(page, canvas["width"] - 10, 40)
    tile(page, "Numérique").click()
    expect(plate(page)).to_have_class(re.compile(r"\bleft\b"))
    assert inside_window(page, pose) and inside_window(page, plate(page))
    assert plate(page).bounding_box()["x"] + plate(page).bounding_box()["width"] <= pose.bounding_box()["x"] + 2
    assert audit(page, ".pose") == []
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    # En bas : le menu remonte, la plaque aussi, et tout ce qu'ils contiennent reste cliquable.
    pose = open_pose(page, 60, canvas["height"] - 6)
    tile(page, "Numérique").click()
    expect(plate(page)).not_to_have_class(re.compile(r"\bleft\b"))
    assert inside_window(page, pose) and inside_window(page, plate(page))
    assert audit(page, ".pose") == []
    page.keyboard.press("Escape")
    page.keyboard.type("co")                              # une longue liste de résultats
    assert inside_window(page, pose)
    assert audit(page, ".pose") == []
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    # Fenêtre trop étroite pour deux plaques côte à côte : la plaque de la famille recouvre les tuiles,
    # s'ouvre au clic seulement, et un bouton y ramène.
    page.set_viewport_size({"width": 700, "height": 560})
    page.wait_for_timeout(150)
    pose = open_pose(page, 120, 60)
    tile(page, "Numérique").hover()
    page.wait_for_timeout(350)
    expect(plate(page)).to_be_hidden()
    tile(page, "Numérique").click()
    expect(plate(page)).to_have_class(re.compile(r"\bover\b"))
    assert inside_window(page, plate(page))
    assert audit(page, ".pose-family") == []
    plate(page).locator(".pose-back").click()
    expect(plate(page)).to_be_hidden()
    tile(page, "Console").click()
    plate(page).locator('.pose-item[title="Afficher"]').click()
    assert posed(page, srv, "Pose") == ["console.print"]


def test_variables_existantes_sous_vi_et_blocs_du_projet(app):
    srv, page = app
    open_vi(page, "Main")
    pose = open_pose_on_empty_sheet(page)
    assert pose.locator(".pose-tile-name").all_inner_texts() == FAMILIES + ["Sous-VI"]

    # Les variables : celles que l'on crée, les nœuds d'arguments (0.22), ceux de l'appel (0.55), puis les variables du VI,
    # qu'un clic pose sans rien demander.
    tile(page, "Variables").click()
    expect(plate(page).locator(".pose-head")).to_have_text(["Créer", "Graphes", "Arguments", "Appel", "Variables existantes"])
    assert names(plate(page)) == ["Variable", "Entrée du VI", "Sortie du VI", "Entrée et sortie du VI",
                                  "Graphe déroulant", "Graphe", "Graphe XY",        # 0.60 : l'écriture d'un graphe de la face-avant
                                  "Nombre d'arguments", "Argument suivant", "Écrire l'argument suivant",
                                  "Lieu de l'appel", "Texte de l'argument", "x", "y", "moyenne"]
    before = page.locator(".node").count()
    plate(page).locator(".pose-item", has_text=re.compile(r"^.?y$")).click()
    expect(page.locator(".node")).to_have_count(before + 1)
    expect(page.locator(".var-picker")).to_have_count(0)

    # Les autres VI du projet.
    pose = open_pose_on_empty_sheet(page)
    tile(page, "Sous-VI").click()
    assert names(plate(page)) == ["Moyenne"]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    # La catégorie d'une bibliothèque de blocs du projet est une famille de plus, après celles de base.
    open_vi(page, "Triangle", "DemoBlocsCpp")
    pose = open_pose_on_empty_sheet(page)
    assert pose.locator(".pose-tile-name").all_inner_texts() == FAMILIES + ["Géométrie"]
    tile(page, "Géométrie").click()
    assert names(plate(page)) == ["Hypoténuse", "Rectangle"]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
