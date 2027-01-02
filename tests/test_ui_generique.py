"""Le VI générique dans l'éditeur (0.55) : « Nombre générique (T) » et « Valeur générique (T) » parmi les types d'une entrée
ou d'une sortie ; la fiche du VI montre son modèle de fonction et ses instances, celle d'un appel son type T ; « Lieu de
l'appel » et « Texte de l'argument » dans la palette, leur fiche ; un nœud de code complète le nom d'un VI ; l'aide
« VI génériques ».

    python3 -m pytest tests/test_ui_generique.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import activate, aide, app, browser, open_vi, place, run, unfold  # noqa: F401
from test_ui_extraction import prepared
from test_ui_structures import expect_no_error, save
from test_ui_variables import count_requests, idle


def vi_du_projet(srv, projet, nom):
    with open(os.path.join(srv.workspace, projet, nom + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def variable(data, vid):
    return next(v for v in data["variables"] if v["id"] == vid)


def test_demo_generique_dans_l_editeur(app):
    """DemoGenerique s'exécute depuis l'éditeur. La fiche d'un appel dit son type T ; celle de « Borner », son modèle de
    fonction et ses trois instances ; le « ? » ouvre l'aide « VI génériques »."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoGenerique")
    open_vi(page, "Main", project="DemoGenerique")
    out = run(page)
    for ligne in ("variable « tension » vaut 5.4, hors de [4.75 ; 5.25] : VI « Main », bloc s3", "tension bornée = 5.25", "essais bornés = 10",
                  "voies à l'envers = [\"T_carte\", \"I_repos\", \"U_alim\"]", "flottant simple borné = 1", "Programme terminé (code 0)"):
        assert ligne in out, out
    page.locator('.node[data-id="s2"]').click()
    expect(page.locator('#inspector [data-key="subvi-generic"]')).to_have_text(
        "VI générique : ici, T = int32_t (entier (I32)). Le C++ l'appelle sous ce type, vi_Borner<int32_t>(…).")
    open_vi(page, "Borner", project="DemoGenerique")
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text(
        "template <typename T>\nvoid vi_Borner(const T& x, const T& bas, const T& haut, T& x_borne, bool& hors_limites)")
    instances = page.locator("#inspector .insp-pins").filter(has=page.locator(".insp-sub", has_text="Instances")).locator(".pin-name")
    expect(instances).to_have_text(["T = double", "T = int32_t", "T = float"])
    aide(page, "generique", "template <typename T>")
    # Le type T reste générique dans le diagramme du VI : la sortie de « Limiter » n'est ni un flottant ni un entier.
    analyse = page.evaluate("async () => (await (await fetch('/api/check', {method: 'POST', headers: {'Content-Type': 'application/json', "
                            "'X-Filaire-Token': document.querySelector('meta[name=filaire-token]').content}, body: JSON.stringify({project: 'DemoGenerique', "
                            "overrides: {}})})).json())")
    assert analyse["vis"]["Borner"]["pins"]["b1.out"] == "num"
    expect_no_error(page)


def test_type_generique_d_une_variable(app):
    """Une entrée prend « Nombre générique (T) », puis « Valeur générique (T) » en tableau ; une locale ne les a pas, et en
    devenant locale une variable générique prend le type automatique. Le VI s'écrit au format 38."""
    srv, page = app
    prepared(srv, page, "Gen", {"Main": ([], []), "Carre": ([{"id": "n1", "type": "var", "x": 60, "y": 60, "props": {"var": "x", "access": "read"}}], [],
                                                            [{"id": "x", "name": "x", "type": "f64", "scope": "in", "default": 2}])})
    count_requests(page)   # après le rechargement de la page
    open_vi(page, "Carre", project="Gen")
    page.locator('.node[data-id="n1"]').click()
    types = page.locator('#inspector [data-key="dataType"]')
    expect(types.locator("option").last).to_have_text("Valeur générique (T)")
    types.select_option("num")
    idle(page)
    expect(page.locator('#inspector [data-key="var-generic"]')).to_contain_text("Générique : T, un nombre")
    expect(page.locator('#inspector [data-key="var-default"]')).to_have_value("2")
    save(page)
    data = vi_du_projet(srv, "Gen", "Carre")
    assert variable(data, "x") == {"id": "x", "name": "x", "type": "num", "scope": "in", "default": 2} and data["format"] == 38
    types.select_option("any")
    idle(page)
    page.locator('#inspector [data-key="shape"]').select_option("1")
    idle(page)
    save(page)
    assert variable(vi_du_projet(srv, "Gen", "Carre"), "x") == {"id": "x", "name": "x", "type": "any[]", "scope": "in"}
    # La fiche du VI : un modèle de fonction, sans instance tant que rien ne l'appelle.
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] - 60, box["y"] + 40)   # un coin vide, loin du cartouche
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text("template <typename T>\nvoid vi_Carre(const std::vector<T>& x)")
    expect(page.locator('#inspector [data-key="vi-instances"]')).to_have_text("Aucune : aucun appel ne lui donne encore de type.")
    # Locale : le type automatique, et plus de type générique à choisir.
    page.locator('.node[data-id="n1"]').click()
    page.locator('#inspector [data-key="var-scope"]').select_option("local")
    idle(page)
    expect(types).to_have_value("auto")
    expect(types.locator("option", has_text="générique")).to_have_count(0)
    save(page)
    assert variable(vi_du_projet(srv, "Gen", "Carre"), "x") == {"id": "x", "name": "x", "type": "auto", "scope": "local"}


def test_noeuds_de_l_appel(app):
    """« Lieu de l'appel » et « Texte de l'argument » se posent depuis la famille Variables. Le second choisit dans sa fiche
    l'entrée dont il donne le texte, que son titre dit ensuite. Ils ne passent pas dans un sous-VI tiré d'une sélection."""
    srv, page = app
    prepared(srv, page, "Appel", {"Main": ([{"id": "c", "type": "const.f64", "x": 40, "y": 40, "props": {"value": 2.5}},
                                            {"id": "s", "type": "subvi", "x": 200, "y": 40, "props": {"vi": "Temoin"}}],
                                           [{"id": "w1", "from": ["c", "out"], "to": ["s", "v"]}]),
                                  "Temoin": ([{"id": "r", "type": "var", "x": 40, "y": 300, "props": {"var": "v", "access": "read"}}], [],
                                             [{"id": "v", "name": "tension", "type": "f64", "scope": "in"}])})
    count_requests(page)   # après le rechargement de la page
    open_vi(page, "Temoin", project="Appel")
    place(page, "Texte de l'argument", 120, 80)
    node = page.locator(".node.selected")
    expect(node.locator(".nt-title")).to_have_text("Texte de l'argument ?")
    choix = page.locator('#inspector [data-key="argtext-var"]')
    expect(choix.locator("option")).to_have_text(["Choisir une entrée…", "tension"])
    choix.select_option("v")
    idle(page)
    expect(node.locator(".nt-title")).to_have_text("Texte de « tension »")
    place(page, "Lieu de l'appel", 120, 200)
    lieu = page.locator(f'.node[data-id="{page.locator(".node.selected").get_attribute("data-id")}"]')
    expect(lieu.locator(".pin.out")).to_have_count(5)
    aide(page, "generique", "Lieu de l'appel")
    save(page)
    data = vi_du_projet(srv, "Appel", "Temoin")
    assert data["format"] == 38 and sorted(n["type"] for n in data["diagram"]["nodes"]) == ["argtext", "callsite", "var"]
    # La fiche du VI : les arguments cachés de sa fonction.
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] - 60, box["y"] + 40)   # un coin vide, loin du cartouche
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text(
        "void vi_Temoin(double tension, const flrt::CallSite& fl_site, const char* fl_text_tension)")
    # Un sous-VI tiré d'une sélection n'emporte pas ce que l'appel apprend à ce VI.
    lieu.click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast")).to_contain_text("« Lieu de l'appel » ou « Texte de l'argument »")


def test_la_liste_de_completion_suit_le_champ_qui_defile(app):
    """0.62. Sur une ligne plus longue que le champ, chaque lettre le fait défiler, et l'événement n'arrive qu'à l'image
    suivante : la liste de complétion suit alors le curseur au lieu de se fermer, et se replace sous lui. Elle ne se ferme
    que si le curseur sort de la vue."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoGenerique")
    open_vi(page, "Main", project="DemoGenerique")
    idle(page)
    page.locator('.node[data-id="n1"] .nt-code').last.dblclick()   # une ligne : entre deux, la souris est sur le bloc
    editor = page.locator("textarea.inline-edit.cpp")
    expect(editor).to_be_focused()
    page.keyboard.press("Control+End")
    page.keyboard.press("Enter")
    page.keyboard.type("const double une_valeur_au_nom_bien_trop_long_pour_tenir_dans_le_champ = ")
    images(page)
    avant = editor.evaluate("(e) => e.scrollLeft")
    assert avant > 50, avant                                      # la ligne dépasse : le champ a défilé
    page.keyboard.type("vi_Ve")
    images(page, 3)                                               # les « scroll » de ces cinq lettres sont passés
    assert editor.evaluate("(e) => e.scrollLeft") > avant         # et le champ a encore défilé avec elles
    expect(page.locator(".cf-complete .cf-label").first).to_have_text("vi_Verifier<T>(const T& valeur, const T& bas, const T& haut, bool& conforme)")
    # La liste est sous le curseur, au début du mot : replacée après le dernier défilement, et non là où la dernière
    # lettre l'avait ouverte.
    g = page.evaluate("""() => {
        const pre = document.querySelector('pre.inline-edit.cf-hl');
        const c = pre.querySelector('.cf-caret').getBoundingClientRect();
        const l = document.querySelector('.cf-complete').getBoundingClientRect();
        const z = document.querySelector('textarea.inline-edit.cpp').getBoundingClientRect();
        const style = getComputedStyle(pre);
        const ctx = document.createElement('canvas').getContext('2d');
        ctx.font = `${style.fontSize} ${style.fontFamily}`;
        return {curseur: [c.left, c.top], liste: [l.left, l.top, l.width], champ: [z.left, z.right], lettre: ctx.measureText('0').width,
                ligne: parseFloat(style.lineHeight), fenetre: innerWidth};
    }""")
    assert g["champ"][0] <= g["curseur"][0] <= g["champ"][1] + 1, g
    attendu = max(4, min(g["curseur"][0] - 5 * g["lettre"], g["fenetre"] - g["liste"][2] - 4))
    assert abs(g["liste"][0] - attendu) <= 1 and abs(g["liste"][1] - (g["curseur"][1] + g["ligne"] + 2)) <= 1, (g, attendu)
    # Le champ ramené à son bord gauche : le curseur n'est plus en vue, la liste se ferme.
    editor.evaluate("(e) => { e.scrollLeft = 0; }")
    expect(page.locator(".cf-complete")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(editor).to_have_count(0)
    expect_no_error(page)


def images(page, combien=2):
    """Laisse passer quelques images : le navigateur envoie alors les événements qu'il groupe par image (« scroll »)."""
    page.evaluate("(n) => new Promise((fini) => { const suivante = () => (n-- > 0 ? requestAnimationFrame(suivante) : fini(true)); suivante(); })", combien)


def test_completion_des_vi_dans_un_noeud_de_code(app):
    """Ctrl+Espace propose les VI du projet, un VI générique avec son type T ; entre les parenthèses d'un appel, et derrière
    ses chevrons, l'aide de signature le montre."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoGenerique")
    open_vi(page, "Main", project="DemoGenerique")
    idle(page)                                                    # la vérification du projet est revenue : c'est d'elle que viennent ses VI
    page.locator('.node[data-id="n1"] .nt-code').last.dblclick()   # une ligne : entre deux, la souris est sur le bloc
    editor = page.locator("textarea.inline-edit.cpp")
    expect(editor).to_be_focused()
    page.keyboard.press("Control+End")
    page.keyboard.press("Enter")
    # La dernière ligne dépasse du champ : à la première lettre de la nouvelle, il défile pour revenir à son bord gauche,
    # et son « scroll » arrive à l'image suivante, la liste déjà ouverte. Jusqu'à la 0.61, il la fermait (une fois sur
    # dix ici, où cinq lettres se tapent en dix millisecondes) ; depuis la 0.62, la liste suit le champ.
    page.keyboard.type("vi_Ve")
    items = page.locator(".cf-complete .cf-label")
    expect(items.first).to_have_text("vi_Verifier<T>(const T& valeur, const T& bas, const T& haut, bool& conforme)")
    page.keyboard.press("Enter")
    expect(page.locator(".cf-sig .cf-sig-call")).to_have_text("vi_Verifier(const T& valeur, const T& bas, const T& haut, bool& conforme)")
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(editor).to_have_count(0)
    page.locator('.node[data-id="n1"] .nt-code').last.dblclick()   # une ligne : entre deux, la souris est sur le bloc
    expect(editor).to_be_focused()
    page.keyboard.press("Control+End")
    page.keyboard.press("Enter")
    page.keyboard.type("vi_Inverser_l_ordre<double>(")
    expect(page.locator(".cf-sig .cf-sig-call")).to_contain_text("vi_Inverser_l_ordre(const std::vector<T>& tableau")
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect_no_error(page)
