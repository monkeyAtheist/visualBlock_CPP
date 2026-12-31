"""Déboguer un programme sur ses diagrammes, à l'écran (Playwright + Chromium) : poser un point d'arrêt sur un bloc, une
structure ou un fil, une sonde sur un fil ; où le programme attend, montré sur sa feuille ; avancer bloc par bloc, entrer dans
un sous-VI, en sortir ; la valeur d'un fil sous la souris ; l'onglet « Débogage » ; ce que deviennent les repères quand le VI
change.

Les projets de ces essais, et ce que l'outil répond, sont dans tests/test_debogage.py ; le programme lui-même, au plus près,
dans tests/test_debogage_transport.py. L'écriture des valeurs a ses essais dans tests/editeur.test.mjs.

    python3 -m pytest tests/test_ui_debogage.py
"""
import os
import re

from playwright.sync_api import expect

from test_console import retient
from test_debogage import avec_un_hote, banc, des_cadres, des_carres, des_pannes, des_tours, deux_appels, en_panne, sans_fin, une_attente
from test_options_projet import regle
from test_projet_textuel import pose
from test_ui import activate, app, box_of, browser, open_vi, unfold  # noqa: F401
from test_ui_face_avant import face
from test_ui_structures import save

LIBELLE = "#run-label"


def ouvre(srv, page, faire=banc, vi="Main"):
    """Le projet de l'essai, actif, ouvert sur l'un de ses VI."""
    d = faire(srv.workspace)
    nom = os.path.basename(d)
    page.set_default_timeout(10000)
    page.reload()
    page.wait_for_selector(".node")
    page.locator("#sel-project").select_option(nom)
    expect(page.locator(".tree-row.project.current")).to_have_attribute("data-project", nom)
    open_vi(page, vi, nom)
    # Combien de fois l'éditeur a montré un lieu : à chaque arrêt, une fois le bon VI affiché et la feuille au bon endroit.
    # Et combien de programmes il a lancés.
    page.evaluate("""Promise.all([import('/js/events.js'), import('/js/store.js')]).then(([{ on }, { S }]) => {
        let tache = null;
        window.lieux = window.lances = 0;
        on('debug-place', () => { window.lieux++; });
        on('job', () => { if (S.job.running && S.job !== tache) { tache = S.job; window.lances++; } });
    })""")
    return d


# --- les gestes ---------------------------------------------------------------------------------------------------------------

def sur_le_fil(page, fil, ou=0.5):
    """Un point du tracé d'un fil, en pixels de la fenêtre."""
    return page.evaluate("""([id, t]) => {
        const p = document.querySelector(`.wire[data-id="${id}"] .line`), q = p.getPointAtLength(p.getTotalLength() * t), m = p.getScreenCTM();
        return [q.x * m.a + m.e, q.y * m.d + m.f];
    }""", [fil, ou])


def menu_du_fil(page, fil, entree, ou=0.5):
    page.mouse.click(*sur_le_fil(page, fil, ou), button="right")
    page.locator(".menu-item", has_text=entree).click()


def sur_le_bloc(page, bloc):
    """Un point d'un bloc, loin de ses broches ; d'une structure, sur son bord du haut."""
    cadre = page.locator(f'.node[data-id="{bloc}"] > .frame')
    if cadre.count():
        r = box_of(cadre)
        return r["x"] + r["width"] * 0.8, r["y"] + 1
    r = box_of(page.locator(f'.node[data-id="{bloc}"]').first)
    return r["x"] + min(12, r["width"] / 2), r["y"] + 5


def menu_du_bloc(page, bloc, entree):
    page.mouse.click(*sur_le_bloc(page, bloc), button="right")
    page.locator(".menu-item", has_text=entree).click()


def survole(page, fil, ou=0.5):
    """La souris sur un fil : la bulle, une fois ouverte."""
    page.mouse.move(3, 3)
    page.mouse.move(*sur_le_fil(page, fil, ou))
    bulle = page.locator(".dbg-tip")
    expect(bulle).to_be_visible()
    return bulle


def arrete(page, geste):
    """Ce qui mène au prochain arrêt : une touche, un geste (une fonction). Attend que l'éditeur l'ait montré."""
    avant = page.evaluate("window.lieux")
    if callable(geste):
        geste()
    else:
        page.keyboard.press(geste)
    page.wait_for_function("(avant) => window.lieux > avant", arg=avant, timeout=60000)
    expect(page.locator(LIBELLE)).to_have_text("En pause")


def fini(page):
    """Le programme a fini. Juste après F5, « Exécuter » se lit encore : il faut d'abord qu'il soit parti."""
    page.wait_for_function("(window.lances ?? 1) > (window.finis ?? 0)", timeout=60000)      # une page rechargée n'en a vu partir aucun
    expect(page.locator(LIBELLE)).to_have_text("Exécuter", timeout=60000)
    page.evaluate("window.finis = window.lances ?? 1")


def ici(page):
    """Où la feuille affichée dit que le programme attend : [(sorte, bloc), …]."""
    return page.evaluate("[...document.querySelectorAll('.dbg-at')].map((g) => [g.getAttribute('class').slice(7), g.dataset.node])")


def liste(page, sorte):
    """Les lignes d'une des trois listes de l'onglet : leurs textes."""
    return page.locator(f"#pane-debug .dbg-row.{sorte}").evaluate_all("(rows) => rows.map((r) => [...r.querySelectorAll('b, small, .dbg-got')].map((e) => e.textContent).filter(Boolean))")


def marque(page, bloc):
    """Ce que la feuille montre d'un arrêt sur un bloc, en pixels : son cadre et sa flèche ; de même la légende d'une structure, et
    le bout de chaque fil qui arrive à ce bloc : [(x, y), …]."""
    return page.evaluate("""(id) => {
        const box = (e) => { const r = e.getBoundingClientRect(); return { x: r.left, y: r.top, d: r.right, b: r.bottom }; };
        const at = document.querySelector(`.dbg-at[data-node="${id}"]`), n = document.querySelector(`.node[data-id="${id}"]`), titre = n.querySelector('.legend');
        const bouts = [...document.querySelectorAll('.wire .line')].map((p) => { const q = p.getPointAtLength(p.getTotalLength()), m = p.getScreenCTM(); return [q.x * m.a + m.e, q.y * m.d + m.f]; });
        const r = box(n);
        return { cadre: box(at.querySelector('rect')), fleche: box(at.querySelector('path')), titre: titre && box(titre), bouts: bouts.filter(([x, y]) => x > r.x - 8 && x < r.d && y > r.y && y < r.b) };
    }""", bloc)


def points(page):
    return page.evaluate("[...document.querySelectorAll('.dbg-break')].map((c) => c.getAttribute('class').slice(10))")


# --- s'arrêter, avancer ---------------------------------------------------------------------------------------------------------

def test_un_point_d_arret_sur_un_bloc(app):  # noqa: F811
    """Le menu d'un bloc, ou F9, y met un point d'arrêt et coche « Débogage ». Le programme s'y arrête à chaque tour ; la
    feuille montre où, la barre d'outils propose de continuer, l'onglet « Débogage » s'ouvre. Au bout, tout s'éteint."""
    srv, page = app
    ouvre(srv, page)
    expect(page.locator("#chk-debug")).not_to_be_checked()
    expect(page.locator("#dbg-tools")).to_be_hidden()
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    expect(page.locator(".dbg-break.on-node")).to_have_count(1)
    expect(page.locator("#chk-debug")).to_be_checked()
    expect(page.locator("#toasts")).to_contain_text("« Débogage » est activé")
    page.locator("#canvas").focus()
    page.keyboard.press("F9")                      # le bloc est resté choisi
    expect(page.locator(".dbg-break")).to_have_count(0)
    page.keyboard.press("F9")
    expect(page.locator(".dbg-break.on-node")).to_have_count(1)

    arrete(page, "F5")
    assert ici(page) == [["now", "n4"]]
    expect(page.locator("#sb-project .sb-state")).to_have_text("en pause")
    vu = marque(page, "n4")
    assert len(vu["bouts"]) == 2 and all(y > vu["fleche"]["b"] for _, y in vu["bouts"]), vu      # la flèche ne cache aucun fil
    expect(page.locator(".dock-tabs button.active")).to_have_attribute("data-tab", "debug")
    expect(page.locator("#dbg-tools")).to_be_visible()
    expect(page.locator("#dbg-pause")).to_be_hidden()
    assert liste(page, "call") == [["Main", "Additionner"]]
    assert liste(page, "break") == [["Additionner"]]
    arrete(page, "F8")
    arrete(page, page.locator("#dbg-continue").click)
    assert ici(page) == [["now", "n4"]]
    page.keyboard.press("F5")                      # F5 continue aussi
    fini(page)
    expect(page.locator(".dbg-at")).to_have_count(0)
    expect(page.locator("#dbg-tools")).to_be_hidden()
    expect(page.locator("#console-out")).to_contain_text("grand")


def test_pose_juste_avant_ou_pendant_la_compilation(app):  # noqa: F811
    """F9 puis F5 aussitôt : le programme part avec le point d'arrêt, même si le serveur tarde à le recevoir. Un autre, posé
    pendant que le programme se compile, l'arrête aussi."""
    srv, page = app
    ouvre(srv, page)
    tenus, retient = [], [True]
    page.route("**/api/debug/marks", lambda r: tenus.append(r) if r.request.method == "POST" and retient[0] else r.continue_())
    page.mouse.click(*sur_le_bloc(page, "n4"))
    page.keyboard.press("F9")
    page.keyboard.press("F5")
    expect(page.locator(".dbg-break.on-node")).to_have_count(1)
    page.wait_for_timeout(300)
    assert len(tenus) == 1 and page.locator(LIBELLE).text_content() == "Exécuter"      # il attend que le serveur l'ait
    retient[0] = False
    avant = page.evaluate("window.lieux")
    tenus[0].continue_()
    expect(page.locator(LIBELLE)).to_have_text("Compilation…")
    expect(page.locator("#dbg-pause")).to_be_disabled()
    menu_du_bloc(page, "n9", "Poser un point d'arrêt")
    expect(page.locator(".dbg-break.on-node")).to_have_count(2)
    assert page.locator(LIBELLE).text_content() == "Compilation…", "le programme est déjà parti : l'essai ne montre rien"
    page.wait_for_function("(avant) => window.lieux > avant", arg=avant, timeout=60000)
    assert ici(page) == [["now", "n4"]]
    menu_du_bloc(page, "n4", "Retirer le point d'arrêt")
    arrete(page, "F5")
    assert ici(page) == [["now", "n9"]]
    page.keyboard.press("F5")
    fini(page)


def test_pas_a_pas_dans_un_sous_vi(app):  # noqa: F811
    """F10 sans programme en cours le lance et l'arrête à son premier bloc ; pressé trois fois de suite, il ne le lance qu'une
    fois. F11 entre dans le sous-VI, dont le diagramme s'ouvre ; la pile des appels mène à l'appelant, où le bloc qui appelle est
    marqué ; Maj+F11 en sort."""
    srv, page = app
    ouvre(srv, page)
    lances = []
    page.on("request", lambda r: lances.append(r.url) if r.url.endswith("/api/build") else None)
    arrete(page, lambda: [page.keyboard.press("F10") for _ in range(3)])
    assert len(lances) == 1
    expect(page.locator("#chk-debug")).to_be_checked()
    vus = [ici(page)]
    while vus[-1] != [["now", "n3"]]:
        assert len(vus) < 8, vus
        arrete(page, "F11")
        vus.append(ici(page))
    arrete(page, "F11")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Doubler")
    assert ici(page) == [["now", "n2"]]
    assert liste(page, "call") == [["Doubler", "Multiplier"], ["Main", "Doubler"]]
    for rang, vi, bloc in ((1, "Main", ["caller", "n3"]), (0, "Doubler", ["now", "n2"]), (1, "Main", ["caller", "n3"])):
        page.locator("#pane-debug .dbg-row.call").nth(rang).click()
        expect(page.locator(".tab.active .tab-name")).to_have_text(vi)
        assert ici(page) == [bloc]
    expect(page.locator("#pane-debug .dbg-row.call").nth(1)).to_have_attribute("aria-current", "true")
    arrete(page, "F10")                            # le pas est celui du programme, pas de l'appel que l'on regarde
    expect(page.locator(".tab.active .tab-name")).to_have_text("Doubler")
    assert ici(page) == [["now", "n4"]]
    arrete(page, "Shift+F11")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    assert ici(page) == [["now", "n4"]]
    # Au tour suivant, sorti dès son premier bloc : le reste du sous-VI s'exécute d'un trait.
    for _ in range(4):
        if ici(page) != [["now", "n3"]]:
            arrete(page, "F10")
    arrete(page, "F11")
    assert ici(page) == [["now", "n2"]]
    arrete(page, "Shift+F11")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    assert ici(page) == [["now", "n4"]]
    page.keyboard.press("F8")
    fini(page)


def test_un_pas_ne_clignote_pas(app):  # noqa: F811
    """D'un pas au suivant, ce que la feuille montre ne s'éteint pas : le programme n'a tourné qu'un instant."""
    srv, page = app
    ouvre(srv, page)
    arrete(page, "F10")
    page.evaluate("""() => {
        window.eteints = 0;
        new MutationObserver(() => { window.eteints += document.querySelector('.dbg-at') ? 0 : 1; }).observe(document.getElementById('canvas'), { childList: true, subtree: true });
    }""")
    for _ in range(6):
        arrete(page, "F11")
    assert page.evaluate("window.eteints") <= 1                     # une machine très occupée peut en laisser passer un
    page.locator("#btn-stop").click()
    fini(page)


def test_un_point_d_arret_sur_un_fil(app):  # noqa: F811
    """Sur un fil, le programme s'arrête quand il vient de recevoir sa valeur : la bulle la dit. Tous les fils partis de la
    même broche portent le même point d'arrêt."""
    srv, page = app
    ouvre(srv, page)
    menu_du_fil(page, "w14", "Poser un point d'arrêt")              # n3.v2 va aussi à l'addition, par w11
    expect(page.locator(".dbg-break.on-wire").first).to_be_visible()
    assert set(points(page)) == {"on-wire"}
    page.mouse.click(*sur_le_fil(page, "w11"), button="right")
    expect(page.locator(".menu-item", has_text="Retirer le point d'arrêt")).to_be_visible()
    page.keyboard.press("Escape")
    arrete(page, "F5")
    arrete(page, "F8")
    assert page.locator(".dbg-now-wire").count() == 2               # les deux branches
    assert liste(page, "break") == [["fil double (Doubler)"]]
    bulle = survole(page, "w14")
    expect(bulle).to_contain_text("double (Doubler)")
    expect(bulle.locator(".dbg-value")).to_have_text("2")
    menu_du_fil(page, "w11", "Retirer le point d'arrêt")
    expect(page.locator(".dbg-break")).to_have_count(0)
    page.keyboard.press("F8")                                       # retiré en route : le programme va au bout
    fini(page)


def test_des_sondes(app):  # noqa: F811
    """Une sonde garde la dernière valeur de son fil affichée, sur la feuille et dans l'onglet : pendant l'exécution, à
    l'arrêt, et quand le programme a fini. Un cluster se déplie, un champ par ligne."""
    srv, page = app
    ouvre(srv, page)
    menu_du_fil(page, "w13", "Poser une sonde")
    menu_du_fil(page, "w6", "Poser une sonde")
    assert page.evaluate("[...document.querySelectorAll('.dbg-probe')].map((g) => [g.dataset.wire, g.querySelector('.dbg-num').textContent])") == [["n4.out", "1"], ["n14.out", "2"]]
    page.locator('.dock-tabs [data-tab="debug"]').click()
    assert liste(page, "probe") == [["x + y (Additionner)", "—"], ["mesure", "—"]]
    page.keyboard.press("F5")
    fini(page)
    page.locator('.dock-tabs [data-tab="debug"]').click()
    expect(page.locator("#pane-debug .dbg-got").first).to_have_text("6")
    assert liste(page, "probe") == [["x + y (Additionner)", "6"], ["mesure", '{tension = 4.5; voie = "U1"; relevés = [1; 2.5; 4]}']]
    assert page.locator('.dbg-probe[data-wire="n4.out"] .dbg-val').text_content() == "6"
    page.locator("#pane-debug .dbg-got").nth(1).click()
    lignes = page.locator("#pane-debug .dbg-row.probe").nth(1).locator(".dbg-value.rows > *")
    assert lignes.all_text_contents() == ["tension", "4.5", "voie", '"U1"', "relevés", "[1; 2.5; 4]"]
    # Le nom d'une sonde montre son fil, et le choisit.
    page.locator("#pane-debug .dbg-go").nth(0).click()
    expect(page.locator('.wire[data-id="w13"]')).to_have_class("wire t-i32 selected")
    page.locator("#pane-debug .dbg-row.probe").nth(0).get_by_label("Retirer la sonde").click()
    assert liste(page, "probe") == [["mesure", '{tension = 4.5; voie = "U1"; relevés = [1; 2.5; 4]}']]
    menu_du_fil(page, "w6", "Retirer la sonde")
    expect(page.locator(".dbg-probe")).to_have_count(0)


def test_la_valeur_sous_la_souris(app):  # noqa: F811
    """La souris posée sur un fil dit son nom et son type ; pendant un arrêt, sa dernière valeur, et si elle est d'un tour
    précédent ; quand le programme a fini, la dernière de toutes."""
    srv, page = app
    ouvre(srv, page)
    bulle = survole(page, "w13")
    assert bulle.inner_text().split("\n") == ["x + y (Additionner)", "entier (I32)"]
    page.mouse.move(3, 3)
    expect(bulle).to_be_hidden()
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    arrete(page, "F5")
    expect(survole(page, "w13").locator(".dbg-tip-foot")).to_have_text("aucune valeur encore")
    arrete(page, "F8")
    arrete(page, "F8")
    bulle = survole(page, "w13")
    expect(bulle.locator(".dbg-value")).to_have_text("2")
    expect(bulle.locator(".dbg-tip-foot")).to_have_text("valeur d'un tour précédent · 2 passages")
    expect(survole(page, "w14").locator(".dbg-tip-foot")).to_have_text("3 passages")
    page.mouse.move(3, 3)
    menu_du_fil(page, "w13", "Poser une sonde")                     # une sonde le montre aussi : sa valeur est grisée
    menu_du_fil(page, "w14", "Poser une sonde")
    for sondes, valeur in ((".dbg-probe", ".dbg-val"), ("#pane-debug .dbg-row.probe", ".dbg-got:not(.none)")):
        expect(page.locator(f"{sondes} {valeur}")).to_have_count(2)                              # leurs deux valeurs sont arrivées
        assert page.locator(sondes + ".stale").evaluate_all("(els) => els.map((e) => e.dataset.wire)") == ["n4.out"]
    page.keyboard.press("F8")
    fini(page)
    expect(page.locator(".dbg-probe.stale, .dbg-row.probe.stale")).to_have_count(0)
    bulle = survole(page, "w13")
    expect(bulle.locator(".dbg-value")).to_have_text("6")
    expect(bulle.locator(".dbg-tip-foot")).to_have_text("3 passages")
    # Un cluster, champ par champ.
    assert survole(page, "w6").locator(".dbg-value > *").all_text_contents() == ["tension", "4.5", "voie", '"U1"', "relevés", "[1; 2.5; 4]"]


def test_une_valeur_d_avant(app):  # noqa: F811
    """Une valeur d'un tour précédent se dit aussi pour un fil qui n'est pas posé dans la boucle même : dans une condition de
    la boucle, dans une boucle de la boucle, finie à ce moment-là."""
    srv, page = app
    ouvre(srv, page, des_tours)
    menu_du_bloc(page, "n9", "Poser un point d'arrêt")
    arrete(page, "F5")
    assert [survole(page, fil).locator(".dbg-tip-foot").text_content() for fil in ("w20", "w30")] == ["1 passage", "2 passages"]
    menu_du_bloc(page, "n3", "Poser un point d'arrêt")
    arrete(page, "F8")                                              # au tour suivant, avant la condition et la boucle
    assert ici(page) == [["now", "n3"]]
    assert [survole(page, fil).locator(".dbg-tip-foot").text_content() for fil in ("w20", "w30")] == [
        "valeur d'un tour précédent · 1 passage", "valeur d'un tour précédent · 2 passages"]
    page.locator("#btn-stop").click()
    fini(page)


def test_une_valeur_d_un_appel_d_avant(app):  # noqa: F811
    """Au second appel d'un sous-VI, un fil où rien n'est encore passé montre la valeur du premier, et la bulle le dit."""
    srv, page = app
    ouvre(srv, page, vi="Doubler")
    menu_du_bloc(page, "n2", "Poser un point d'arrêt")
    arrete(page, "F5")
    expect(survole(page, "w3").locator(".dbg-tip-foot")).to_have_text("aucune valeur encore")
    arrete(page, "F8")
    bulle = survole(page, "w3")
    expect(bulle.locator(".dbg-value")).to_have_text("0")
    expect(bulle.locator(".dbg-tip-foot")).to_have_text("valeur d'un appel précédent · 1 passage")


def test_la_bulle_s_efface(app):  # noqa: F811
    """La bulle s'en va au premier geste : un bouton de la souris, la molette, une touche. La valeur d'un fil que la souris a
    quitté, si elle tarde, ne s'affiche pas sur le suivant."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n5", "Poser un point d'arrêt")
    arrete(page, "F5")
    bulle = page.locator(".dbg-tip")
    for geste in (lambda: page.mouse.down(), lambda: page.mouse.wheel(0, 3), lambda: page.keyboard.press("Shift")):
        survole(page, "w14")
        geste()
        expect(bulle).to_be_hidden(timeout=250)
        page.mouse.up()
    tenus = []
    page.route("**/api/debug/value*", lambda r: tenus.append(r) if not tenus else r.continue_())
    page.mouse.move(3, 3)
    page.mouse.move(*sur_le_fil(page, "w13"))
    page.wait_for_timeout(500)
    assert len(tenus) == 1
    expect(survole(page, "w14").locator("b")).to_have_text("double (Doubler)")
    tenus[0].continue_()
    page.wait_for_timeout(300)
    expect(bulle.locator("b")).to_have_text("double (Doubler)")
    page.unroute("**/api/debug/value*")
    page.locator("#btn-stop").click()
    fini(page)


def test_montrer_un_repere(app):  # noqa: F811
    """Dans la liste, le nom d'un repère mène à lui : le cadre qui le cache s'affiche, la feuille y va s'il en est sorti, et
    ne bouge pas s'il s'y voit. Un arrêt y mène de même."""
    srv, page = app
    ouvre(srv, page, des_cadres)
    menu_du_fil(page, "w20", "Poser une sonde")                    # de l'entrée de la condition, dans son cadre Vrai
    menu_du_bloc(page, "n2", "Poser un point d'arrêt")
    page.locator('.node[data-id="n5"] .frame-switch').click()
    expect(page.locator('.wire[data-id="w20"]')).to_have_count(0)
    page.locator('.dock-tabs [data-tab="debug"]').click()
    page.locator("#pane-debug .dbg-row.probe .dbg-go").click()
    expect(page.locator('.wire[data-id="w20"]')).to_have_class("wire t-i32 selected")
    vue = "(() => { const d = document.querySelector('.node[data-id=\"n2\"]').getBoundingClientRect(), c = document.getElementById('canvas').getBoundingClientRect(); return [Math.round(d.x), Math.round(d.y), d.x > c.x && d.right < c.right && d.y > c.y && d.bottom < c.bottom]; })()"
    avant = page.evaluate(vue)
    assert avant[2]
    page.locator("#pane-debug .dbg-row.break .dbg-go").click()
    expect(page.locator('.node[data-id="n2"]')).to_have_class(re.compile("selected"))
    assert page.evaluate(vue) == avant
    r = box_of(page.locator("#canvas"))

    def loin():
        """La feuille tirée au bouton du milieu, vers le haut : le bloc en sort."""
        x, y = r["x"] + r["width"] / 2, r["y"] + r["height"] - 60
        page.mouse.move(x, y)
        page.mouse.down(button="middle")
        page.mouse.move(x, y - 500, steps=3)
        page.mouse.up(button="middle")
        page.wait_for_function(f"!{vue}[2]")
    loin()
    page.locator("#pane-debug .dbg-row.break .dbg-go").click()
    page.wait_for_function(f"{vue}[2]")
    loin()
    arrete(page, "F5")
    assert page.evaluate(vue)[2]
    page.keyboard.press("F8")
    fini(page)


# --- ce que deviennent les repères ----------------------------------------------------------------------------------------------

def test_plusieurs_a_la_fois(app):  # noqa: F811
    """F9 vaut pour tout ce qui est choisi : des blocs, sans les fils entre eux ; plusieurs fils. Une constante ne s'exécute
    pas : elle n'en prend pas. Dans un champ de texte, sur une face-avant, F9 ne pose rien."""
    srv, page = app
    ouvre(srv, page)
    page.mouse.click(*sur_le_bloc(page, "n1"), button="right")
    expect(page.locator(".menu-item").first).to_be_visible()
    expect(page.locator(".menu-item", has_text="point d'arrêt")).to_have_count(0)
    page.keyboard.press("Escape")
    page.mouse.click(*sur_le_bloc(page, "n1"))
    page.keyboard.press("F9")
    expect(page.locator("#toasts")).to_contain_text("Une constante, un commentaire ne s'exécutent pas")
    expect(page.locator(".dbg-break")).to_have_count(0)
    # Un rectangle autour de deux blocs et du fil qui les relie.
    a, b = (box_of(page.locator(f'.node[data-id="{n}"]').first) for n in ("n14", "n15"))
    page.mouse.move(a["x"] - 12, a["y"] - 12)
    page.mouse.down()
    page.mouse.move(b["x"] + b["width"] + 12, b["y"] + b["height"] + 12, steps=4)
    page.mouse.up()
    expect(page.locator(".wire.selected")).to_have_count(1)
    page.keyboard.press("F9")
    expect(page.locator(".dbg-break")).to_have_count(2)
    assert points(page) == ["on-node"] * 2
    page.keyboard.press("F9")
    expect(page.locator(".dbg-break")).to_have_count(0)
    # Trois fils, dont deux partent de la même broche.
    page.mouse.click(*sur_le_fil(page, "w13"))
    for fil in ("w14", "w11"):
        page.keyboard.down("Shift")
        page.mouse.click(*sur_le_fil(page, fil))
        page.keyboard.up("Shift")
    expect(page.locator(".wire.selected")).to_have_count(3)
    page.mouse.click(*sur_le_fil(page, "w14"), button="right")
    expect(page.locator(".menu-item", has_text="Poser un point d'arrêt")).to_have_count(1)
    expect(page.locator(".menu-item", has_text="sonde")).to_have_count(0)
    page.locator(".menu-item", has_text="Poser un point d'arrêt").click()
    expect(page.locator(".dbg-break").first).to_be_visible()
    assert points(page) == ["on-wire"] * 2
    # Ces fils sont toujours choisis : F9 les leur retirerait.
    page.locator("#palette-search").click()
    page.keyboard.press("F9")
    face(page)
    page.keyboard.press("F9")
    page.keyboard.press("Control+e")
    expect(page.locator("#canvas-wrap")).to_be_visible()
    page.wait_for_timeout(200)
    assert points(page) == ["on-wire"] * 2


def test_l_onglet(app):  # noqa: F811
    """Le nom de l'onglet porte un point tant que le programme attend. L'onglet ne s'ouvre qu'au premier arrêt : ensuite, on
    garde celui que l'on a choisi. Ses listes sont celles du projet que l'on regarde, et un repère y a un nom, même son VI
    fermé. Un tableau s'y déplie en entier."""
    srv, page = app
    ouvre(srv, page, des_cadres)
    menu_du_bloc(page, "n2", "Poser un point d'arrêt")
    menu_du_bloc(page, "n6", "Poser un point d'arrêt")
    menu_du_fil(page, "w1", "Poser une sonde")
    expect(page.locator("#dbg-dot")).to_be_hidden()
    arrete(page, "F5")
    expect(page.locator(".dock-tabs button.active")).to_have_attribute("data-tab", "debug")
    expect(page.locator("#dbg-dot")).to_be_visible()
    page.locator("#pane-debug .dbg-got").click()
    lignes = page.locator("#pane-debug .dbg-row.probe .dbg-value.rows")
    assert [t for t in lignes.locator("> *").all_text_contents() if "de plus" in t] == []
    assert lignes.inner_text().split()[-1] == "29"
    expect(survole(page, "w1").locator(".dbg-more")).to_have_text("… 18 de plus")
    page.locator('.dock-tabs [data-tab="console"]').click()
    arrete(page, "F8")
    expect(page.locator(".dock-tabs button.active")).to_have_attribute("data-tab", "console")
    page.keyboard.press("F8")
    fini(page)
    expect(page.locator("#dbg-dot")).to_be_hidden()
    page.locator('.dock-tabs [data-tab="debug"]').click()
    assert liste(page, "break") == [["copie (écriture)"], ["Afficher"]]
    open_vi(page, "Main", "Demo")
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(0)
    page.locator('.tab[title^="Cadres"] .tab-close').click()
    page.wait_for_timeout(700)                     # le temps que l'éditeur retienne ses onglets
    page.reload()
    page.wait_for_selector(".node")
    unfold(page, "Cadres")
    page.locator('.tree-row.vi.globals[data-project="Cadres"]').click()
    page.locator('.dock-tabs [data-tab="debug"]').click()
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(2)
    assert liste(page, "break") == [["copie (écriture)", "Main"], ["Afficher", "Main"]]
    assert [ligne[0] for ligne in liste(page, "probe")] == ["mesures"]

def test_les_reperes_suivent_le_vi(app):  # noqa: F811
    """Un bloc supprimé emporte son point d'arrêt et la sonde de son fil quand le VI s'enregistre ; jusque-là, annuler les rend.
    Ce qui reste se retrouve à la prochaine ouverture, avec son nom, même VI fermé."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    menu_du_fil(page, "w14", "Poser une sonde")
    menu_du_fil(page, "w13", "Poser une sonde")
    menu_du_bloc(page, "n9", "Poser un point d'arrêt")
    page.locator('.dock-tabs [data-tab="debug"]').click()
    assert liste(page, "break") == [["Additionner"], ["Condition"]] and len(liste(page, "probe")) == 2
    page.mouse.click(*sur_le_bloc(page, "n4"))
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="n4"]')).to_have_count(0)
    assert points(page) == ["on-node"] and liste(page, "break") == [["Additionner"], ["Condition"]]
    page.keyboard.press("Control+z")
    expect(page.locator(".dbg-break")).to_have_count(2)
    expect(page.locator(".dbg-probe")).to_have_count(2)
    page.keyboard.press("Control+y")
    expect(page.locator(".dbg-break")).to_have_count(1)
    expect(page.locator(".dbg-probe")).to_have_count(1)
    save(page)
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(1)
    assert liste(page, "break") == [["Condition"]]
    open_vi(page, "Doubler", "Banc")
    assert liste(page, "break") == [["Condition", "Main"]] and liste(page, "probe") == [["double (Doubler)", "Main", "—"]]
    page.reload()
    page.wait_for_selector(".node")
    page.locator('.dock-tabs [data-tab="debug"]').click()
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(1)
    open_vi(page, "Doubler", "Banc")
    assert liste(page, "break") == [["Condition", "Main"]] and liste(page, "probe") == [["double (Doubler)", "Main", "—"]]
    # Son nom, dans la liste, ouvre son VI et le choisit.
    page.locator("#pane-debug .dbg-row.break .dbg-go").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    expect(page.locator('.node.selected[data-id="n9"]')).to_have_count(1)
    # Un VI enregistré ne touche pas aux repères des autres : ce fil de « Doubler » n'a pas son pareil dans « Main ».
    open_vi(page, "Doubler", "Banc")
    menu_du_fil(page, "w3", "Poser un point d'arrêt")
    menu_du_bloc(page, "n1", "Poser un point d'arrêt")              # « Main » a aussi un bloc de ce numéro
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(3)
    open_vi(page, "Main", "Banc")
    assert points(page) == ["on-node"]                              # celui de n9
    page.mouse.click(*sur_le_bloc(page, "n9"))
    page.keyboard.press("Delete")
    save(page)
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(2)
    assert [ligne[1] for ligne in liste(page, "break")] == ["Doubler"] * 2
    # Un VI renommé garde les siens.
    page.locator('.tree-row.vi[data-project="Banc"]', has_text="Doubler").click(button="right")
    page.locator(".menu-item", has_text="Renommer").click()
    page.locator(".dialog input").fill("Deux fois")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator("#pane-debug .dbg-row.break small")).to_have_text(["Deux fois"] * 2)


def test_une_relecture_en_retard(app):  # noqa: F811
    """Les repères se relisent quand l'état du workspace change. Posé pendant que la réponse tarde, un point d'arrêt reste : elle
    ne le connaît pas."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    expect(page.locator("#chk-debug")).to_be_checked()
    tenus, retient = [], [True]
    page.route("**/api/debug/marks?*", lambda r: tenus.append(r) if retient[0] else r.continue_())
    page.locator("#chk-debug").uncheck()                 # un réglage changé : l'état du workspace l'est aussi
    page.wait_for_timeout(200)
    [tenu] = [r for r in tenus if "project=Banc" in r.request.url]
    menu_du_bloc(page, "n9", "Poser un point d'arrêt")
    expect(page.locator(".dbg-break.on-node")).to_have_count(2)
    retient[0] = False
    tenu.fulfill(json={"breaks": [{"vi": "Main", "node": "n4"}], "probes": []})
    page.wait_for_timeout(200)
    assert points(page) == ["on-node"] * 2


def test_un_cadre_cache(app):  # noqa: F811
    """Un point d'arrêt dans un cadre que la feuille ne montre pas ne s'y dessine pas, et vaut quand même : à l'arrêt, le
    cadre s'affiche."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n11", "Poser un point d'arrêt")             # dans le cadre Vrai
    page.locator('.node[data-id="n9"] .frame-switch').click()
    expect(page.locator('.node[data-id="n13"]')).to_have_count(1)
    expect(page.locator(".dbg-break")).to_have_count(0)
    arrete(page, "F5")
    assert ici(page) == [["now", "n11"]]
    expect(page.locator(".dbg-break.on-node")).to_have_count(1)
    page.keyboard.press("F8")
    fini(page)


def test_un_point_d_arret_muet(app):  # noqa: F811
    """La case d'un point d'arrêt, dans l'onglet, le garde sans s'y arrêter ; le menu du bloc aussi. La poubelle les retire
    tous."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    menu_du_bloc(page, "n3", "Poser un point d'arrêt")
    page.locator('.dock-tabs [data-tab="debug"]').click()
    page.locator("#pane-debug .dbg-row.break input").nth(0).uncheck()
    menu_du_bloc(page, "n3", "Désactiver le point d'arrêt")
    assert points(page) == ["on-node off", "on-node off"]
    page.keyboard.press("F5")
    fini(page)
    expect(page.locator("#console-out")).to_contain_text("grand")
    menu_du_bloc(page, "n3", "Réactiver le point d'arrêt")
    assert sorted(points(page)) == ["on-node", "on-node off"]
    page.locator('.dock-tabs [data-tab="debug"]').click()
    page.get_by_label("Retirer tous les points d'arrêt").click()
    expect(page.locator(".dbg-break")).to_have_count(0)
    assert liste(page, "break") == []


# --- un programme qui tourne ------------------------------------------------------------------------------------------------------

def test_deux_taches_qui_tournent(app):  # noqa: F811
    """Un point d'arrêt posé pendant que le programme tourne l'arrête : les autres tâches attendent aussi, chacune à son
    bloc, et l'onglet les donne toutes. Retiré, le programme repart ; « Mettre en pause » l'arrête où il est."""
    srv, page = app
    ouvre(srv, page, sans_fin)
    page.locator("#chk-debug").check()
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    expect(page.locator("#dbg-pause")).to_be_enabled()
    expect(page.locator("#dbg-over")).to_be_disabled()
    arrete(page, lambda: menu_du_bloc(page, "n2wa", "Poser un point d'arrêt"))
    expect(page.locator(".dbg-at.now")).to_have_attribute("data-node", "n2wa")
    noms = page.locator("#pane-debug .dbg-thread").evaluate_all("(els) => els.map((e) => e.firstChild.textContent)")
    rapide = noms.index("Tâche Rapide")                            # avant ou après l'autre : elles partent ensemble
    assert noms[0] == "Principal" and noms[3 - rapide] == "Tâche" and len(noms) == 3
    assert liste(page, "call")[0] == ["Main", "Tâche Rapide"]      # le principal attend la première, nommée comme sur la feuille
    expect(page.locator(".dbg-at.other")).to_have_count(2)         # l'autre tâche, et le principal, qui les attend
    vu = marque(page, "n1")
    assert vu["cadre"]["y"] < vu["titre"]["y"], vu                 # son cadre ne barre pas sa légende
    menu_du_bloc(page, "n2wa", "Retirer le point d'arrêt")
    page.keyboard.press("F8")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…")
    expect(page.locator(".dbg-at")).to_have_count(0)
    expect(page.locator("#sb-project .sb-state")).to_have_text("en cours d'exécution")
    arrete(page, page.locator("#dbg-pause").click)
    assert len(ici(page)) == 3
    # Un pas est celui de la tâche que l'on regarde.
    for rang, tache in ((rapide, "n1w"), (3 - rapide, "n2w"), (rapide, "n1w")):
        page.locator("#pane-debug .dbg-row.call").nth(rang).click()
        arrete(page, "F10")
        expect(page.locator(".dbg-at.now")).to_have_attribute("data-node", re.compile(f"^{tache}"))
        expect(page.locator("#pane-debug .dbg-row.call").nth(rang)).to_have_attribute("aria-current", "true")
    page.locator("#btn-stop").click()
    fini(page)
    expect(page.locator(".dbg-at")).to_have_count(0)
    expect(survole(page, "wn1w1").locator(".dbg-value")).to_have_text(re.compile(r"^\d+$"))       # la dernière valeur reste


def test_une_boucle_parallele(app):  # noqa: F811
    """Deux tours d'une boucle parallèle à la fois. L'onglet nomme par son « i » celui qu'un autre fil d'exécution déroule ;
    l'appel qu'on y choisit montre ses valeurs, sous la souris et sous la sonde. Un fil où il n'a encore rien passé montre
    celle d'un autre tour, en pâle. Au bout restent les valeurs du dernier."""
    srv, page = app
    ouvre(srv, page, lambda racine: des_carres(racine, workers=2, n=4, ms=50))
    page.locator("#chk-debug").check()
    menu_du_fil(page, "w13", "Poser une sonde")           # « i »
    menu_du_fil(page, "w15", "Poser une sonde")           # ce que rend le bloc du point d'arrêt
    menu_du_bloc(page, "p1", "Poser un point d'arrêt")
    lignes, noms = page.locator("#pane-debug .dbg-row.call"), page.locator("#pane-debug .dbg-thread")
    i, grand = (page.locator(f'.dbg-probe[data-wire="{fil}"]') for fil in ("f1:i", "p1.out"))
    arrete(page, "F5")
    expect(noms).to_have_text(["Principal", re.compile("^Tour i = [01]$")])         # sans « dans un bloc » : les deux attendent
    expect(grand.locator(".dbg-val")).to_have_count(0)
    autre = int(noms.nth(1).text_content()[-1])
    for ligne, tour in ((0, 1 - autre), (1, autre), (0, 1 - autre)):
        lignes.nth(ligne).click()
        expect(i.locator(".dbg-val")).to_have_text(str(tour))
        expect(survole(page, "w13").locator(".dbg-value")).to_have_text(str(tour))
    arrete(page, "F5")
    arrete(page, "F5")                                    # le troisième tour arrivé là : l'un des deux premiers a fini
    expect(noms.locator("small")).to_have_count(0)
    vus = []
    for k in range(2):
        lignes.nth(k).click()
        expect(lignes.nth(k)).to_have_attribute("aria-current", "true")
        expect(survole(page, "w15").locator(".dbg-tip-foot")).to_contain_text("valeur d'un autre tour")
        expect(grand).to_have_class("dbg-probe stale")
        expect(i).to_have_class("dbg-probe")
        vus.append(survole(page, "w13").locator(".dbg-value").text_content())
        expect(i.locator(".dbg-val")).to_have_text(vus[-1])
    assert noms.nth(1).text_content() == f"Tour i = {vus[1]}" and vus[0] != vus[1], vus
    menu_du_bloc(page, "p1", "Retirer le point d'arrêt")
    page.keyboard.press("F5")
    fini(page)
    expect(i.locator(".dbg-val")).to_have_text("3")
    expect(survole(page, "w12").locator(".dbg-value")).to_have_text("9")


def test_une_pause_pendant_un_bloc_qui_dure(app):  # noqa: F811
    """« Mettre en pause » pendant un bloc qui dure : le programme s'arrêtera au suivant, et l'éditeur le dit. On peut y
    renoncer d'ici là, par la même touche ; redemandée, la pause arrive."""
    srv, page = app
    ouvre(srv, page, une_attente)
    page.locator("#chk-debug").check()
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    page.locator('.dock-tabs [data-tab="debug"]').click()
    expect(page.locator("#pane-debug")).to_contain_text("Le programme tourne.")
    page.keyboard.press("F8")
    expect(page.locator("#pane-debug")).to_contain_text("Arrêt au prochain bloc…")
    expect(page.locator("#dbg-continue")).to_be_visible()
    expect(page.locator("#dbg-pause")).to_be_hidden()
    expect(page.locator("#dbg-over")).to_be_disabled()
    page.keyboard.press("F8")
    expect(page.locator("#pane-debug")).to_contain_text("Le programme tourne.")
    expect(page.locator("#dbg-pause")).to_be_visible()
    arrete(page, "F8")
    assert ici(page) == [["now", "n3"]]
    page.keyboard.press("F8")
    fini(page)


def test_une_tache_finit_son_bloc(app):  # noqa: F811
    """À l'arrêt, une autre tâche est encore dans son bloc, comme le principal, qui les attend toutes les deux : l'onglet le
    dit. Elle le finit et attend à son tour, sans que l'éditeur ramène à l'arrêt celui qui regarde déjà un autre appel, un
    autre VI."""
    srv, page = app
    ouvre(srv, page, lambda racine: sans_fin(racine, lent=4000))
    page.locator("#chk-debug").check()
    menu_du_fil(page, "wn2w1", "Poser une sonde")
    page.keyboard.press("F5")
    expect(page.locator('.dbg-probe[data-wire="n2w:i"] .dbg-val')).to_have_text("0", timeout=60000)       # elle commence à attendre
    arrete(page, lambda: menu_du_bloc(page, "n1wa", "Poser un point d'arrêt"))
    expect(page.locator("#pane-debug .dbg-thread small")).to_have_text(["dans un bloc"] * 2)
    page.locator("#pane-debug .dbg-row.call").nth(0).click()        # le principal
    open_vi(page, "Moyenne", "Demo")
    expect(page.locator("#pane-debug .dbg-thread small")).to_have_count(1)
    page.wait_for_timeout(200)
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne")
    expect(page.locator("#pane-debug .dbg-row.call").nth(0)).to_have_attribute("aria-current", "true")
    page.locator("#btn-stop").click()
    fini(page)


def test_le_meme_vi_dans_deux_taches(app):  # noqa: F811
    """Deux tâches sont dans le même VI, l'une arrêtée, l'autre encore dans un bloc qui dure : la valeur d'un fil est celle de
    l'appel que l'on regarde, sous la souris et sous la sonde, et le reste quand l'autre tâche s'arrête à son tour. À la fin,
    un fil d'un VI que personne n'a appelé n'a aucune valeur."""
    srv, page = app
    ouvre(srv, page, deux_appels, vi="Patienter")
    menu_du_fil(page, "w2", "Poser une sonde")
    menu_du_bloc(page, "n3", "Poser un point d'arrêt")
    sonde = page.locator(".dbg-probe .dbg-val")
    arrete(page, "F5")
    assert ici(page) == [["other", "n2"], ["now", "n3"]]
    appels = page.locator("#pane-debug .dbg-row.call").filter(has=page.locator("b", has_text="Patienter"))
    arretee = [a.get_attribute("aria-current") for a in appels.all()].index("true")
    noms = page.locator("#pane-debug .dbg-thread")                              # « Lente », même si le VI qui la lance est fermé
    expect(noms.nth(2 - arretee)).to_have_text("Tâche Lentedans un bloc")
    expect(noms.nth(1 + arretee)).to_have_text("Tâche")
    for rang, ms in ((1 - arretee, "3000"), (arretee, "300"), (1 - arretee, "3000")):
        appels.nth(rang).click()
        expect(survole(page, "w2").locator(".dbg-value")).to_have_text(ms)
        expect(sonde).to_have_text(ms)
    expect(page.locator("#pane-debug .dbg-thread small")).to_have_count(1)         # l'attente finie, elle s'est arrêtée aussi
    page.wait_for_timeout(200)
    expect(sonde).to_have_text("3000")
    # La valeur d'un appel que l'on ne regarde plus, si elle tarde, ne remplace pas celle de l'autre.
    tenus = []
    page.route("**/api/debug/value*", lambda r: tenus.append(r) if not tenus else r.continue_())
    page.mouse.move(3, 3)
    appels.nth(arretee).click()
    appels.nth(1 - arretee).click()
    page.wait_for_timeout(200)
    tenus[0].continue_()
    page.wait_for_timeout(200)
    expect(sonde).to_have_text("3000")
    arrete(page, "F8")
    page.keyboard.press("F8")
    fini(page)
    expect(survole(page, "w2").locator(".dbg-value")).to_have_text(re.compile("^3000?$"))         # du dernier appel qui a fini
    open_vi(page, "Jamais", "DeuxAppels")
    expect(survole(page, "w3").locator(".dbg-tip-foot")).to_have_text("aucune valeur")


def test_la_valeur_en_direct(app):  # noqa: F811
    """Le programme tourne : la bulle et la sonde suivent la valeur du fil, sans l'arrêter."""
    srv, page = app
    ouvre(srv, page, sans_fin)
    page.locator("#chk-debug").check()
    menu_du_fil(page, "wn1w1", "Poser une sonde")
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    bulle = survole(page, "wn1w1")
    expect(bulle.locator(".dbg-value")).to_have_count(1)                                  # le programme a répondu
    # Quatre valeurs différentes, relues pendant dix secondes au plus.
    change = """(sel) => new Promise((ok) => { const vu = new Set(), fin = performance.now() + 10000; const t = setInterval(() => {
        const e = document.querySelector(sel); if (e) vu.add(e.textContent); if (vu.size >= 4 || performance.now() > fin) { clearInterval(t); ok([...vu].map(Number)); } }, 20); })"""
    for ou in (".dbg-tip .dbg-value", '.dbg-probe[data-wire="n1w:i"] .dbg-val'):
        valeurs = page.evaluate(change, ou)
        assert len(valeurs) == 4 and valeurs == sorted(valeurs), (ou, valeurs)
    expect(page.locator(LIBELLE)).to_have_text("Exécution…")
    expect(bulle).to_be_visible()
    page.locator("#btn-stop").click()
    fini(page)


def test_une_bulle_ouverte_avant_que_le_programme_reponde(tmp_path, monkeypatch, request):
    """Le système retient un programme neuf : la souris est sur un fil avant qu'il soit parti. La bulle dit déjà le nom et le type ;
    la valeur y vient dès que le programme en a une, sans que la souris ait à sortir et à revenir (vu le 31 décembre 2026 sur le PC
    de l'utilisateur)."""
    retient(tmp_path, monkeypatch, "SansFin", 2)
    srv, page = request.getfixturevalue("app")
    ouvre(srv, page, sans_fin)
    page.locator("#chk-debug").check()
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    bulle = survole(page, "wn1w1")
    assert bulle.inner_text().split("\n") == ["numéro de l'itération", "entier (I32)"]
    expect(bulle.locator(".dbg-value")).to_have_count(1)
    page.locator("#btn-stop").click()
    fini(page)


def test_une_bulle_lue_pendant_que_le_programme_s_arrete(app):  # noqa: F811
    """Une lecture partie avant l'arrêt revient après lui : la bulle ne garde pas cette valeur-là, elle dit celle de l'arrêt."""
    srv, page = app
    ouvre(srv, page, sans_fin)
    page.locator("#chk-debug").check()
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    valeur = survole(page, "wn1w1").locator(".dbg-value")
    expect(valeur).to_have_count(1)
    # Chaque lecture tarde : l'arrêt tombe entre la demande et la réponse.
    page.evaluate("""() => {
        const vite = window.fetch;
        window.demandes = 0;
        window.fetch = async (...a) => {
            if (!String(a[0]).includes('/api/debug/value')) return vite(...a);
            window.demandes++;
            const reponse = await vite(...a);
            await new Promise((ok) => setTimeout(ok, 700));
            return reponse;
        };
    }""")
    page.wait_for_function("() => window.demandes === 1")
    page.wait_for_timeout(200)
    page.evaluate("import('/js/debug.js').then(({ command }) => command('pause'))")          # la souris ne quitte pas le fil
    expect(page.locator(LIBELLE)).to_have_text("En pause")
    vraie = page.evaluate("import('/js/debug.js').then(({ valueOf }) => valueOf('SansFin', 'Main', 'n1w:i')).then((got) => got.v)")
    expect(valeur).to_have_text(str(vraie))
    page.locator("#btn-stop").click()
    fini(page)


def test_une_erreur_que_rien_n_attrape(app):  # noqa: F811
    """Le programme finit sur une erreur : le VI d'où elle part s'ouvre, le bloc y est montré."""
    srv, page = app
    ouvre(srv, page, en_panne)
    page.locator("#chk-debug").check()
    page.keyboard.press("F5")
    fini(page)
    expect(page.locator(".tab.active .tab-name")).to_have_text("Mesurer")
    expect(page.locator(".dbg-at.failed")).to_have_attribute("data-node", "n7")
    assert ici(page) == [["failed", "n7"]]


def test_une_erreur_partie_d_une_tache(app):  # noqa: F811
    """L'erreur est sortie d'une boucle parallèle, puis d'une tâche : le bloc montré est celui d'où elle est partie, et non celui
    qui a attendu les autres. Son cas était caché : il se montre."""
    srv, page = app
    regle(des_pannes(srv.workspace), run={"args": "--cas=2"})
    ouvre(srv, page, lambda racine: os.path.join(racine, "Pannes"))
    page.locator("#chk-debug").check()
    expect(page.locator('.node[data-id="n12r"]')).to_have_count(0)
    for bloc, suivant in (("n12r", "--cas=0"), ("n10r", "")):
        page.keyboard.press("F5")
        expect(page.locator(f'.dbg-at.failed[data-node="{bloc}"]')).to_be_visible(timeout=60000)
        fini(page)
        assert ici(page) == [["failed", bloc]] and page.locator(f'.node[data-id="{bloc}"]').count() == 1
        page.locator('.dock-tabs [data-tab="console"]').click()
        page.locator("#dock-tools input.args").fill(suivant)
        page.locator("#canvas").focus()


def test_une_dll_dans_son_programme_cible(app):  # noqa: F811
    """F5 dans une bibliothèque lance son programme cible. Tant qu'il n'en a appelé aucun VI, l'onglet le dit ; chaque appel
    s'arrête ensuite au point d'arrêt, et les fils du VI y ont leur valeur."""
    srv, page = app
    ouvre(srv, page, lambda racine: avec_un_hote(racine, "attends"), vi="Doubler")
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    page.keyboard.press("F5")
    page.locator('.dock-tabs [data-tab="debug"]').click()
    appels = page.locator("#pane-debug .dbg-part-of", has_text="Appels")
    expect(appels).to_contain_text("Compilation…")
    expect(appels).to_contain_text("« hote » n'a encore appelé aucun VI.", timeout=60000)
    expect(page.locator(LIBELLE)).to_have_text("Exécution…")
    page.locator('.dock-tabs [data-tab="console"]').click()
    page.locator("#console-in").fill("va")
    arrete(page, "Enter")
    for x in ("1", "2", "3"):
        assert ici(page) == [["now", "n4"]] and liste(page, "call") == [["Doubler", "double (écriture)"]]
        expect(survole(page, "w1").locator(".dbg-value")).to_have_text(x)
        if x != "3":
            arrete(page, "F8")
    page.keyboard.press("F8")
    fini(page)
    page.locator('.dock-tabs [data-tab="console"]').click()
    expect(page.locator("#console-out")).to_contain_text("6")


def test_compile_sans_debogage(app):  # noqa: F811
    """Un programme lancé sans « Débogage » ne s'arrête pas : poser un point d'arrêt le dit, et vaudra au prochain
    lancement."""
    srv, page = app
    ouvre(srv, page, sans_fin)
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    expect(page.locator("#dbg-tools")).to_be_hidden()
    menu_du_bloc(page, "n1wa", "Poser un point d'arrêt")
    expect(page.locator("#toasts")).to_contain_text("dès la prochaine exécution")
    expect(page.locator("#chk-debug")).to_be_checked()
    menu_du_bloc(page, "n1wc", "Poser un point d'arrêt")            # la case est cochée, le programme en cours n'en sait rien
    expect(page.locator("#toasts")).to_contain_text("Le programme en cours a été compilé sans « Débogage »")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…")
    page.locator("#btn-stop").click()
    fini(page)
    arrete(page, "F5")
    assert ["now", "n1wa"] in ici(page)
    page.locator("#btn-stop").click()
    fini(page)


def test_un_vi_execute_depuis_sa_face_avant(app):  # noqa: F811
    """« Exécuter ce VI » s'arrête aussi à un point d'arrêt : l'éditeur passe de la face-avant au diagramme."""
    srv, page = app
    ouvre(srv, page, vi="Doubler")
    menu_du_bloc(page, "n2", "Poser un point d'arrêt")
    face(page)
    arrete(page, page.locator("#face-run").click)
    expect(page.locator("#canvas-wrap")).to_be_visible()
    assert ici(page) == [["now", "n2"]]
    page.keyboard.press("F8")
    expect(page.locator("#dbg-tools")).to_be_hidden()


def test_modifier_pendant_un_arret(app):  # noqa: F811
    """Le programme en cours est celui qu'on a compilé : on peut changer le diagramme pendant qu'il attend. Le bloc où il
    est, supprimé, n'est plus montré ; le VI enregistré, son point d'arrêt part, et le programme va au bout."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    arrete(page, "F5")
    page.mouse.click(*sur_le_bloc(page, "n4"))
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="n4"]')).to_have_count(0)
    assert ici(page) == []
    expect(page.locator(LIBELLE)).to_have_text("En pause")
    arrete(page, "F8")                                              # pas encore enregistré : il s'y arrête toujours
    assert liste(page, "call") == [["Main", "Additionner"]]
    save(page)
    expect(page.locator("#pane-debug .dbg-row.break")).to_have_count(0)
    page.keyboard.press("F8")
    fini(page)
    expect(page.locator("#console-out")).to_contain_text("grand")


# --- le menu, la barre ---------------------------------------------------------------------------------------------------------------

def test_la_page_rechargee(app):  # noqa: F811
    """L'éditeur rechargé pendant un arrêt : il retrouve le programme où il attend, ce qu'il a écrit dans la console, et le
    fait continuer. Rien ne tourne : il ne reprend rien."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n5", "Poser un point d'arrêt")
    arrete(page, "F5")
    arrete(page, "F5")
    assert liste(page, "call") == [["Main", "Afficher"]]
    page.reload()
    expect(page.locator(LIBELLE)).to_have_text("En pause")
    expect(page.locator('.dbg-at.now[data-node="n5"]')).to_be_visible()
    expect(page.locator("#dbg-tools")).to_be_visible()
    expect(page.locator("#console-out")).to_contain_text("0")
    assert ici(page) == [["now", "n5"]] and liste(page, "call") == [["Main", "Afficher"]]
    expect(survole(page, "w14").locator(".dbg-value")).to_have_text("2")
    menu_du_bloc(page, "n5", "Retirer le point d'arrêt")
    page.locator("#dbg-continue").click()
    fini(page)
    expect(page.locator("#console-out")).to_contain_text("grand")
    page.reload()
    page.wait_for_selector(".node")
    expect(page.locator(LIBELLE)).to_have_text("Exécuter")
    expect(page.locator("#dbg-tools")).to_be_hidden()


def entrees(page):
    """Les entrées du débogage, dans le menu « Exécution » : leur nom, et si on peut les prendre."""
    page.locator("#menus").get_by_text("Exécution", exact=True).click()
    vues = page.locator(".menu.bar .menu-item").evaluate_all("(els) => els.map((b) => [b.dataset.key, b.textContent, !b.disabled])")
    page.keyboard.press("Escape")
    cles = ["m-pause", "m-over", "m-into", "m-out", "m-break", "m-probe", "m-clear-breaks", "m-clear-probes"]
    vues = {cle: (nom, prenable) for cle, nom, prenable in vues if cle in cles}
    assert list(vues) == cles
    return vues


def test_le_menu_execution(app):  # noqa: F811
    """Chaque commande du débogage est dans le menu « Exécution », avec son raccourci ; seules celles qui ont un sens à cet
    instant s'y prennent."""
    srv, page = app
    ouvre(srv, page)
    prenables = lambda: [cle[2:] for cle, (_, oui) in entrees(page).items() if oui]   # noqa: E731
    assert prenables() == ["over", "into"]                          # rien ne tourne, rien n'est choisi
    page.mouse.click(*sur_le_bloc(page, "n4"))
    assert prenables() == ["over", "into", "break"]
    page.keyboard.press("F9")
    page.mouse.click(*sur_le_fil(page, "w13"))
    assert prenables() == ["over", "into", "break", "probe", "clear-breaks"]
    page.locator("#menus").get_by_text("Exécution", exact=True).click()
    page.locator('.menu.bar [data-key="m-probe"]').click()
    expect(page.locator(".dbg-probe")).to_have_count(1)
    arrete(page, "F5")
    assert entrees(page)["m-pause"] == ("ContinuerF8", True)        # son nom, puis son raccourci, à droite
    assert prenables() == ["pause", "over", "into", "out", "break", "probe", "clear-breaks", "clear-probes"]
    page.locator("#menus").get_by_text("Exécution", exact=True).click()
    page.locator('.menu.bar [data-key="m-clear-breaks"]').click()
    expect(page.locator(".dbg-break")).to_have_count(0)
    page.keyboard.press("F8")
    fini(page)


def test_la_barre_tient_sur_une_ligne(app):  # noqa: F811
    """Dans une fenêtre étroite, les boutons du pas à pas prennent la place du choix du compilateur : ce que l'on regarde ne
    descend pas au moment où le programme s'arrête."""
    srv, page = app
    ouvre(srv, page)
    menu_du_bloc(page, "n4", "Poser un point d'arrêt")
    arrete(page, "F5")
    hauteurs = {}
    for largeur in (1440, 1280, 1200, 1100, 1060, 1000, 960, 920, 900):
        page.set_viewport_size({"width": largeur, "height": 954})
        hauteurs[largeur] = page.evaluate("[document.getElementById('toolbar').offsetHeight, document.getElementById('dbg-out').getBoundingClientRect().right <= innerWidth]")
    assert set(map(tuple, hauteurs.values())) == {(hauteurs[1440][0], True)}, hauteurs
    page.keyboard.press("F8")


def test_un_clic_pendant_que_les_valeurs_changent(app):  # noqa: F811
    """L'onglet est redessiné à chaque valeur d'une sonde : le bouton que la souris tient y reste, et un seul clic suffit."""
    srv, page = app
    ouvre(srv, page, sans_fin)
    page.locator("#chk-debug").check()
    menu_du_fil(page, "wn1w1", "Poser une sonde")
    menu_du_fil(page, "wn2w1", "Poser une sonde")
    page.keyboard.press("F5")
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=60000)
    page.locator('.dock-tabs [data-tab="debug"]').click()
    valeur = page.locator("#pane-debug .dbg-got").nth(1)
    expect(valeur).to_have_text(re.compile(r"^\d+$"))
    r = box_of(page.locator("#pane-debug .dbg-row.probe").nth(0).get_by_label("Retirer la sonde"))
    page.mouse.move(r["x"] + 5, r["y"] + 5)
    page.mouse.down()
    page.wait_for_function("(avant) => +document.querySelector('.dbg-probe[data-wire=\"n2w:i\"] .dbg-val').textContent > avant + 5", arg=int(valeur.text_content()))
    page.mouse.up()
    expect(page.locator("#pane-debug .dbg-row.probe")).to_have_count(1)
    expect(page.locator('.dbg-probe[data-wire="n1w:i"]')).to_have_count(0)
    page.locator("#btn-stop").click()
    fini(page)


def test_l_aide(app):  # noqa: F811
    """Le « ? » de l'onglet ouvre l'aide à « Débogage »."""
    srv, page = app
    page.locator('.dock-tabs [data-tab="debug"]').click()
    page.locator('#dock-tools [data-help="debogage"]').click()
    expect(page.locator(".help-topic.active")).to_have_attribute("data-topic", "debogage")
    expect(page.locator(".help-body")).to_contain_text("Poser une sonde")
    page.keyboard.press("Escape")


def test_un_projet_sans_diagramme(app):  # noqa: F811
    """Un projet en C++ n'a ni bloc ni fil à montrer : pas d'onglet « Débogage », ses commandes grisées, F10 sans effet. Un
    diagramme sous les yeux, l'onglet revient."""
    srv, page = app
    pose(os.path.join(srv.workspace, "Texte"), {"main.cpp": "int main()\n{\n    return 0;\n}\n"})
    ouvre(srv, page)
    onglet = page.locator('.dock-tabs [data-tab="debug"]')
    onglet.click()
    activate(page, "Texte")
    unfold(page, "Texte")
    page.locator('.tree-row.file-row[data-project="Texte"][data-file="main.cpp"]').click()
    expect(onglet).to_be_hidden()
    expect(page.locator("#pane-debug")).to_be_hidden()
    assert [cle for cle, (_, oui) in entrees(page).items() if oui] == []
    page.keyboard.press("F10")
    page.keyboard.press("F11")
    page.wait_for_timeout(300)
    expect(page.locator(LIBELLE)).to_have_text("Exécuter")
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text("Programme terminé", timeout=60000)
    open_vi(page, "Main", "Banc")
    expect(onglet).to_be_visible()
