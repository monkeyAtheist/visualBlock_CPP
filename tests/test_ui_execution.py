"""Tests des structures d'exécution dans l'éditeur (Playwright + Chromium) : séquence à plat et
empilée, fils d'un cadre à un cadre suivant, condition à plusieurs cas, structure de désactivation,
boucle While « continuer si vrai ».

    python3 -m pytest tests/test_ui_execution.py
"""
import re

from playwright.sync_api import expect

from test_ui import app, box_of, browser, center, choose, new_project, pin, place, run, saved_vi, wire, wrap_in  # noqa: F401
from test_ui_structures import drag, expect_no_error, save, set_value, spot


# --- aides ------------------------------------------------------------------------------------

def bands(page, node):
    """Cadres visibles d'une structure, de gauche à droite : [x0, x1, y0, y1] en coordonnées de la
    page. Une séquence à plat en a un par bande ; toute autre structure n'en montre qu'un."""
    return page.evaluate(
        """(id) => {
            const root = document.querySelector(`.node[data-id="${id}"]`);
            const r = root.querySelector(':scope > .frame').getBoundingClientRect();
            const cuts = [...root.querySelectorAll(':scope > .band-sep')].map((e) => { const b = e.getBoundingClientRect(); return b.x + b.width / 2; });
            const xs = [r.x, ...cuts, r.x + r.width];
            return xs.slice(0, -1).map((x, k) => [x, xs[k + 1], r.y, r.y + r.height]);
        }""", node)


def put(page, label, node, k, dx, dy, name=None):
    """Pose un bloc dans le cadre k de la structure, à (dx, dy) de son coin haut gauche."""
    x0, _, y0, _ = bands(page, node)[k]
    box = box_of(page.locator("#canvas"))
    place(page, label, x0 + dx - box["x"], y0 + dy - box["y"], name)


def frame_menu(page, node, k, label):
    """Menu d'un cadre : clic droit sur le bord bas de la structure, sous ce cadre."""
    x0, x1, _, y1 = bands(page, node)[k]
    page.mouse.click((x0 + x1) / 2, y1 - 1, button="right")
    page.locator(".menu-item", has_text=label).click()
    page.wait_for_timeout(80)


def select_structure(page, node):
    """Sélectionne une structure par sa légende : ses propriétés s'affichent."""
    page.locator(f'.node[data-id="{node}"] > .legend .nt-legend').first.click()
    page.wait_for_timeout(60)


def shown_frame(page, node):
    return page.locator(f'.node[data-id="{node}"] > .legend .frame-switch text')


def visible_nodes(page):
    return sorted(page.evaluate("() => [...document.querySelectorAll('.node')].map((e) => e.dataset.id)"))


def program_lines(out):
    """Ce que le programme a écrit, entre la ligne de lancement et celle de fin."""
    lines = out.splitlines()
    starts = [k for k, line in enumerate(lines) if line.startswith("Exécution de ")]
    assert starts, out                                # le programme n'a pas été lancé : la console dit pourquoi
    return [line for line in lines[starts[-1] + 1:] if line.strip() and not line.startswith("Programme terminé")]


def run_with(page, args):
    """Exécute le programme avec ces arguments (ils se saisissent dans l'onglet Console)."""
    page.locator(".dock-tabs button", has_text="Console").click()
    page.locator(".field.args").fill(args)
    return run(page)


def structure(vi, node_id):
    def find(diagram):
        for n in diagram["nodes"]:
            if n["id"] == node_id:
                return n
            for frame in n.get("frames", []):
                hit = find(frame)
                if hit:
                    return hit
        return None
    return find(vi["diagram"])


def errors_tab(page):
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    return page.locator(".diag .diag-msg")


def pass_pin(page, node, tunnel, direction, frame):
    """Centre de la broche d'un passage dans un cadre (numéroté à partir de 0) : « in » au bord droit
    du cadre qui l'écrit, « out » au bord gauche d'un cadre qui peut le lire."""
    sel = f'.pin.{direction}[data-node="{node}"][data-pin="{tunnel}"][data-frame="{frame}"] .hit'
    return page.evaluate(
        """(sel) => {
            const all = document.querySelectorAll(sel);
            if (all.length !== 1) throw new Error(all.length + ' broche(s) pour ' + sel);
            const r = all[0].getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2];
        }""", sel)


def passages(page, node):
    """Bornes de passage dessinées sur une séquence : une par trait de séparation franchi."""
    return page.locator(f'.node[data-id="{node}"] > .term.pass')


def links(frame):
    """Fils d'un cadre enregistré : [(source, destination)], dans l'ordre où ils ont été posés."""
    return [(tuple(w["from"]), tuple(w["to"])) for w in frame["wires"]]


def move_block(page, node, target, k, dx, dy):
    """Glisse un bloc, pris par son coin, dans le cadre k de la structure « target »."""
    box = box_of(page.locator(f'.node[data-id="{node}"]'))
    x0, _, y0, _ = bands(page, target)[k]
    drag(page, [box["x"] + 8, box["y"] + 8], [x0 + dx, y0 + dy])


# --- tests ------------------------------------------------------------------------------------

def test_sequence_a_plat(app):
    """Deux cadres côte à côte, exécutés de gauche à droite : on y pose des blocs, on en ajoute, on
    les élargit, on les échange. Un fil ne remonte pas d'un cadre vers un cadre précédent."""
    srv, page = app
    new_project(page, "Seq")
    place(page, "Séquence", 140, 100)                           # n1
    expect(page.locator('.node[data-id="n1"] .band-num')).to_have_text(["1", "2"])
    put(page, "Constante chaîne", "n1", 0, 30, 60)              # n2, premier cadre
    set_value(page, "n2", "premier")
    put(page, "Afficher", "n1", 0, 30, 110)                     # n3
    put(page, "Constante chaîne", "n1", 1, 30, 60)              # n4, second cadre
    set_value(page, "n4", "second")
    put(page, "Afficher", "n1", 1, 30, 110)                     # n5
    wire(page, ("n2", "out"), ("n3", "x"))
    wire(page, ("n4", "out"), ("n5", "x"))
    expect_no_error(page)

    # Un fil ne se pose pas du second cadre vers le premier, qui s'exécute avant : l'éditeur le dit.
    wire(page, ("n4", "out"), ("n3", "x"))
    expect(page.locator(".toast.error")).to_contain_text("Un fil ne remonte pas vers un cadre précédent : le cadre 1 s'exécute avant le cadre 2.")
    expect(page.locator(".wire")).to_have_count(2)

    lines = program_lines(run(page))
    assert lines == ["premier", "second"], lines

    # Un troisième cadre, par le menu du bord ; le trait de séparation se tire.
    frame_menu(page, "n1", 1, "Ajouter un cadre après")
    expect(page.locator('.node[data-id="n1"] .band-num')).to_have_text(["1", "2", "3"])
    before = bands(page, "n1")
    x4 = box_of(page.locator('.node[data-id="n4"]'))["x"]
    grip = box_of(page.locator('.node[data-id="n1"] .band-grip').first)
    start = [grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2]
    drag(page, start, [start[0] + 60, start[1]])
    after = bands(page, "n1")
    assert round(after[0][1] - after[0][0]) == round(before[0][1] - before[0][0]) + 60
    assert round(after[2][1] - after[2][0]) == round(before[2][1] - before[2][0])       # les autres gardent leur largeur
    assert round(box_of(page.locator('.node[data-id="n4"]'))["x"] - x4) == 60     # et leur contenu les suit

    save(page)
    vi = saved_vi(srv, "Seq", "Main")
    seq = structure(vi, "n1")
    assert vi["format"] == 5
    assert seq["props"] == {"layout": "flat"}
    assert [[n["id"] for n in f["nodes"]] for f in seq["frames"]] == [["n2", "n3"], ["n4", "n5"], []]
    assert sum(f["w"] for f in seq["frames"]) == seq["w"]

    # L'ordre des cadres est celui de l'exécution : échanger deux cadres échange ce qu'ils font.
    frame_menu(page, "n1", 1, "Déplacer ce cadre vers la gauche")
    lines = program_lines(run(page))
    assert lines == ["second", "premier"], lines
    assert box_of(page.locator('.node[data-id="n4"]'))["x"] < box_of(page.locator('.node[data-id="n2"]'))["x"]

    # Un bloc se glisse d'un cadre à l'autre. Le fil qui l'y reliait remonterait vers le cadre qu'il
    # quitte : il ne peut pas suivre.
    box = box_of(page.locator('.node[data-id="n4"]'))
    empty = bands(page, "n1")[2]
    drag(page, [box["x"] + 8, box["y"] + box["height"] / 2], [empty[0] + 60, empty[2] + 70])
    expect(page.locator(".toast.info")).to_contain_text("Un fil remontait maintenant vers un cadre précédent : il a été retiré.")
    expect(page.locator(".wire")).to_have_count(1)
    save(page)
    seq = structure(saved_vi(srv, "Seq", "Main"), "n1")
    assert [[n["id"] for n in f["nodes"]] for f in seq["frames"]] == [["n5"], ["n2", "n3"], ["n4"]]
    page.keyboard.press("Control+z")
    expect(page.locator(".wire")).to_have_count(2)

    # Supprimer un cadre qui contient quelque chose se confirme, et s'annule.
    frame_menu(page, "n1", 1, "Supprimer ce cadre")
    expect(page.locator(".dialog")).to_contain_text("Le cadre et les 2 blocs qu'il contient seront supprimés.")
    page.locator(".dialog button", has_text="Supprimer le cadre").click()
    expect(page.locator('.node[data-id="n1"] .band-num')).to_have_text(["1", "2"])
    assert visible_nodes(page) == ["n1", "n4", "n5"]
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n1"] .band-num')).to_have_text(["1", "2", "3"])
    assert visible_nodes(page) == ["n1", "n2", "n3", "n4", "n5"]

    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("// Séquence [n1]")
    expect(code).to_contain_text("{   // cadre 1")


def test_fil_d_un_cadre_a_un_cadre_suivant(app):
    """Un fil tiré d'un bloc d'un cadre vers un bloc d'un cadre suivant crée son passage, sur les traits
    de séparation. Le passage se réemploie, s'allonge, se lit depuis sa borne ; un bloc qui change de
    cadre garde ses fils quand ils vont encore dans le bon sens."""
    srv, page = app
    new_project(page, "Fil")
    place(page, "Séquence", 140, 100)                           # n1
    frame_menu(page, "n1", 1, "Ajouter un cadre après")
    put(page, "Constante entière", "n1", 0, 30, 60)             # n2
    set_value(page, "n2", "41")
    put(page, "Incrémenter", "n1", 0, 80, 50)                   # n3
    put(page, "Afficher", "n1", 1, 40, 60)                      # n4
    put(page, "Afficher", "n1", 2, 40, 110)                     # n5
    wire(page, ("n2", "out"), ("n3", "x"))

    # Du cadre 1 au cadre 2 : une borne de passage sur le trait qui les sépare.
    wire(page, ("n3", "out"), ("n4", "x"))
    expect(passages(page, "n1")).to_have_count(1)
    expect(page.locator('.node[data-id="n1"] > .through')).to_have_count(0)
    # Du même bloc au cadre 3 : le même passage va plus loin. Il traverse le cadre 2, et se place
    # pour ne pas passer derrière son bloc.
    wire(page, ("n3", "out"), ("n5", "x"))
    expect(passages(page, "n1")).to_have_count(2)
    expect(page.locator('.node[data-id="n1"] > .through')).to_have_count(1)
    through = box_of(page.locator('.node[data-id="n1"] > .through .line'))
    crossed = box_of(page.locator('.node[data-id="n4"] .body'))
    assert through["y"] + through["height"] < crossed["y"], (through, crossed)
    assert program_lines(run(page)) == ["42", "42"]
    # Les propriétés de la séquence disent d'où part chaque passage, où il est lu, et ce qu'il porte.
    select_structure(page, "n1")
    expect(page.locator("#inspector .insp-pins", has_text="Passages")).to_contain_text("du cadre 1 aux cadres 2, 3")
    expect(page.locator("#inspector .insp-pins", has_text="Passages")).to_contain_text("entier (I32)")
    save(page)
    vi = saved_vi(srv, "Fil", "Main")
    seq = structure(vi, "n1")
    assert vi["format"] == 6
    assert seq["tunnels"] == [{"id": "t1", "kind": "pass", "y": 30}]
    assert [links(f) for f in seq["frames"]] == [
        [(("n2", "out"), ("n3", "x")), (("n3", "out"), ("n1", "t1"))],
        [(("n1", "t1"), ("n4", "x"))],
        [(("n1", "t1"), ("n5", "x"))],
    ]
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("int32_t passage_n1_t1{};   // passage vers les cadres suivants")

    # Dans l'autre sens, rien ne se pose : le cadre 2 s'exécute avant le cadre 3.
    put(page, "Incrémenter", "n1", 2, 40, 50)                   # n6
    wire(page, ("n6", "out"), ("n4", "x"))
    expect(page.locator(".toast.error")).to_contain_text("Un fil ne remonte pas vers un cadre précédent : le cadre 2 s'exécute avant le cadre 3.")
    expect(page.locator(".wire")).to_have_count(4)

    # La borne du passage se tire comme une sortie, vers n'importe quel cadre qui suit celui qui l'écrit.
    drag(page, pass_pin(page, "n1", "t1", "out", 1), list(center(pin(page, "n6", "x"))))
    # Et un fil se tire aussi à l'envers, de l'entrée vers la sortie d'un cadre précédent.
    put(page, "Afficher", "n1", 2, 150, 60)                     # n7
    wire(page, ("n7", "x"), ("n2", "out"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["42", "42", "41"]
    save(page)
    seq = structure(saved_vi(srv, "Fil", "Main"), "n1")
    assert [(t["id"], t["kind"]) for t in seq["tunnels"]] == [("t1", "pass"), ("t2", "pass")]
    assert links(seq["frames"][0])[2:] == [(("n2", "out"), ("n1", "t2"))]
    assert links(seq["frames"][2]) == [(("n1", "t1"), ("n5", "x")), (("n1", "t1"), ("n6", "x")), (("n1", "t2"), ("n7", "x"))]
    # Deux passages : chacun a sa ligne, et ses bornes sur les deux traits.
    assert len({t["y"] for t in seq["tunnels"]}) == 2
    expect(passages(page, "n1")).to_have_count(4)

    # Un bloc qui lit un passage change de cadre : son fil le suit dans un cadre qui vient après…
    move_block(page, "n4", "n1", 2, 150, 20)
    expect(page.locator(".toast.info")).to_have_count(0)                  # rien ne s'est perdu
    save(page)
    seq = structure(saved_vi(srv, "Fil", "Main"), "n1")
    assert links(seq["frames"][1]) == [] and (("n1", "t1"), ("n4", "x")) in links(seq["frames"][2])
    # … et dans le cadre qui écrit le passage, il lit directement ce que ce cadre y câblait.
    move_block(page, "n4", "n1", 0, 40, 130)
    expect(page.locator(".toast.info")).to_have_count(0)
    save(page)
    seq = structure(saved_vi(srv, "Fil", "Main"), "n1")
    assert (("n3", "out"), ("n4", "x")) in links(seq["frames"][0])
    assert program_lines(run(page)) == ["42", "42", "41"]

    # Le bloc qui écrit le passage passe au cadre 2 : ce que le cadre 3 en lisait le suit par un passage
    # neuf, son entrée lui vient du cadre 1 par le passage qui existait ; ce que le cadre 1 en lisait
    # remonterait, et se perd.
    move_block(page, "n3", "n1", 1, 60, 60)
    expect(page.locator(".toast.info")).to_contain_text("Un fil remontait maintenant vers un cadre précédent : il a été retiré.")
    save(page)
    seq = structure(saved_vi(srv, "Fil", "Main"), "n1")
    assert [(t["id"], t["kind"]) for t in seq["tunnels"]] == [("t2", "pass"), ("t3", "pass")]
    assert links(seq["frames"][0]) == [(("n2", "out"), ("n1", "t2"))]
    assert links(seq["frames"][1]) == [(("n1", "t2"), ("n3", "x")), (("n3", "out"), ("n1", "t3"))]
    assert sorted(links(seq["frames"][2])) == [(("n1", "t2"), ("n7", "x")), (("n1", "t3"), ("n5", "x")), (("n1", "t3"), ("n6", "x"))]
    expect(errors_tab(page)).to_have_text(["L'entrée « valeur » de « Afficher » n'est pas câblée."])
    page.keyboard.press("Control+z")
    expect_no_error(page)

    # Le menu de la borne supprime le passage, avec ses fils dans tous les cadres.
    page.mouse.click(*pass_pin(page, "n1", "t2", "out", 2), button="right")
    choose(page, "Supprimer le passage")
    expect(passages(page, "n1")).to_have_count(2)
    save(page)
    vi = saved_vi(srv, "Fil", "Main")
    assert [t["id"] for t in structure(vi, "n1")["tunnels"]] == ["t1"]
    page.keyboard.press("Control+z")
    expect(passages(page, "n1")).to_have_count(4)


def test_passage_d_une_sequence_empilee(app):
    """Empilée, la séquence ne montre qu'un cadre : une valeur passe aux suivants par le menu de sa
    sortie, et se lit sur leur bord gauche. Remise à plat, c'est le même passage."""
    srv, page = app
    new_project(page, "Pile")
    place(page, "Séquence", 140, 100)                           # n1
    frame_menu(page, "n1", 1, "Ajouter un cadre après")
    frame_menu(page, "n1", 0, "Présenter empilée")
    expect(shown_frame(page, "n1")).to_have_text("1 / 3")
    put(page, "Constante entière", "n1", 0, 30, 60)             # n2
    set_value(page, "n2", "41")
    put(page, "Incrémenter", "n1", 0, 90, 50)                   # n3
    wire(page, ("n2", "out"), ("n3", "x"))

    page.mouse.click(*center(pin(page, "n3", "out")), button="right")
    choose(page, "Passer cette valeur aux cadres suivants")
    expect(page.locator(".toast.info")).to_contain_text("Cette valeur attend maintenant sur le bord gauche des cadres suivants")
    expect(passages(page, "n1")).to_have_count(1)
    select_structure(page, "n1")
    expect(page.locator("#inspector .insp-pins", has_text="Passages")).to_contain_text("du cadre 1, pas encore lu")
    right = box_of(page.locator('.node[data-id="n1"] > .frame'))
    assert abs(pass_pin(page, "n1", "t1", "in", 0)[0] - (right["x"] + right["width"])) < 14       # sur le bord droit
    # Elle y passe déjà : le menu ne le propose plus.
    page.mouse.click(*center(pin(page, "n3", "out")), button="right")
    expect(page.locator(".menu-item", has_text="Créer une variable")).to_have_count(1)
    expect(page.locator(".menu-item", has_text="Passer cette valeur")).to_have_count(0)
    page.keyboard.press("Escape")

    # Cadre 2 : la valeur attend sur le bord gauche.
    page.locator('.node[data-id="n1"] .frame-switch').click()
    expect(shown_frame(page, "n1")).to_have_text("2 / 3")
    assert abs(pass_pin(page, "n1", "t1", "out", 1)[0] - right["x"]) < 14
    put(page, "Afficher", "n1", 0, 60, 60)                      # n4
    drag(page, pass_pin(page, "n1", "t1", "out", 1), list(center(pin(page, "n4", "x"))))
    # Cadre 3 : de même, en tirant le fil depuis l'entrée.
    page.locator('.node[data-id="n1"] .frame-switch').click()
    put(page, "Afficher", "n1", 0, 60, 100)                     # n5
    drag(page, list(center(pin(page, "n5", "x"))), pass_pin(page, "n1", "t1", "out", 2))
    expect_no_error(page)
    assert program_lines(run(page)) == ["42", "42"]
    # Le dernier cadre n'a pas de suivant : rien à y faire passer.
    put(page, "Constante entière", "n1", 0, 60, 30)             # n6
    page.mouse.click(*center(pin(page, "n6", "out")), button="right")
    expect(page.locator(".menu-item", has_text="Créer une variable")).to_have_count(1)
    expect(page.locator(".menu-item", has_text="Passer cette valeur")).to_have_count(0)
    page.keyboard.press("Escape")

    save(page)
    vi = saved_vi(srv, "Pile", "Main")
    seq = structure(vi, "n1")
    assert vi["format"] == 6 and seq["props"] == {"layout": "stack", "shown": 2}
    assert seq["tunnels"] == [{"id": "t1", "kind": "pass", "y": 60}]            # empilée, le passage reste où il a été posé
    assert [links(f) for f in seq["frames"]] == [
        [(("n2", "out"), ("n3", "x")), (("n3", "out"), ("n1", "t1"))], [(("n1", "t1"), ("n4", "x"))], [(("n1", "t1"), ("n5", "x"))]]

    # À plat : les bornes sont sur les traits de séparation, et le passage évite le bloc du cadre 2.
    frame_menu(page, "n1", 0, "Présenter à plat")
    expect(passages(page, "n1")).to_have_count(2)
    expect(page.locator('.node[data-id="n1"] > .through')).to_have_count(1)
    through = box_of(page.locator('.node[data-id="n1"] > .through .line'))
    crossed = box_of(page.locator('.node[data-id="n4"] .body'))
    assert through["y"] + through["height"] < crossed["y"] or through["y"] > crossed["y"] + crossed["height"], (through, crossed)
    assert program_lines(run(page)) == ["42", "42"]

    # L'ordre des cadres est celui de l'exécution : si le cadre qui lit passe avant celui qui écrit,
    # l'erreur le dit, et les bornes du passage la montrent.
    frame_menu(page, "n1", 0, "Déplacer ce cadre vers la droite")
    expect(errors_tab(page)).to_have_text([
        "Un passage de la séquence est lu dans le cadre 1, avant le cadre 2 qui lui donne sa valeur : un fil ne remonte pas vers un cadre précédent."])
    assert page.locator('.node[data-id="n1"] > .term.pass.bad').count() >= 2
    page.keyboard.press("Control+z")
    expect_no_error(page)


def test_passage_qui_s_allonge_et_lecteur_d_un_tunnel_de_sortie(app):
    """Un passage qui s'allonge ne change de hauteur que si un bloc se trouve sur son chemin. Un bloc qui
    lit un tunnel de sortie de la séquence, glissé dans un de ses cadres, reçoit la valeur par un passage
    si ce cadre suit celui qui l'alimente ; sinon son fil est retiré, et l'éditeur le dit."""
    srv, page = app
    new_project(page, "Long")
    place(page, "Séquence", 140, 100)                           # n1
    frame_menu(page, "n1", 1, "Ajouter un cadre après")
    put(page, "Constante entière", "n1", 0, 30, 40)             # n2, cadre 1, en haut
    set_value(page, "n2", "5")
    put(page, "Afficher", "n1", 1, 40, 100)                     # n3, cadre 2, plus bas que le fil
    put(page, "Afficher", "n1", 2, 40, 100)                     # n4, cadre 3
    wire(page, ("n2", "out"), ("n3", "x"))
    save(page)
    before = structure(saved_vi(srv, "Long", "Main"), "n1")["tunnels"]
    assert [t["kind"] for t in before] == ["pass"]
    # Jusqu'au cadre 3 : rien ne gêne dans le cadre 2 à cette hauteur, le passage reste où il est.
    wire(page, ("n2", "out"), ("n4", "x"))
    expect(page.locator('.node[data-id="n1"] > .through')).to_have_count(1)
    save(page)
    assert structure(saved_vi(srv, "Long", "Main"), "n1")["tunnels"] == before
    assert program_lines(run(page)) == ["5", "5"]

    # Un bloc du dehors lit un tunnel de sortie alimenté par le cadre 2.
    put(page, "Incrémenter", "n1", 1, 40, 40)                   # n5, cadre 2
    drag(page, pass_pin(page, "n1", "t1", "out", 1), list(center(pin(page, "n5", "x"))))
    place(page, "Afficher", 760, 240)                           # n6, dehors
    wire(page, ("n5", "out"), ("n6", "x"))
    expect_no_error(page)
    assert program_lines(run(page)) == ["5", "5", "6"]
    # Glissé dans le cadre 3, il lit la même valeur par un passage : le tunnel de sortie n'a plus lieu d'être.
    move_block(page, "n6", "n1", 2, 40, 40)
    expect(page.locator(".toast.info")).to_have_count(0)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Long", "Main")
    seq = structure(vi, "n1")
    assert [n["id"] for n in vi["diagram"]["nodes"]] == ["n1"]
    assert sorted(t["kind"] for t in seq["tunnels"]) == ["pass", "pass"]
    assert (("n5", "out"), ("n1", "t3")) in links(seq["frames"][1]) and (("n1", "t3"), ("n6", "x")) in links(seq["frames"][2])
    assert sorted(program_lines(run(page))) == ["5", "5", "6"]
    # Glissé dans le cadre 1, il lirait une valeur que le cadre 2 n'a pas encore donnée : le fil est retiré.
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n1"] > .term.pass')).to_have_count(2)
    move_block(page, "n6", "n1", 0, 40, 100)
    expect(page.locator(".toast.info")).to_contain_text("Un fil remontait maintenant vers un cadre précédent : il a été retiré.")
    save(page)
    seq = structure(saved_vi(srv, "Long", "Main"), "n1")
    assert [t["kind"] for t in seq["tunnels"]] == ["pass"]
    assert all(w[1][0] != "n6" for f in seq["frames"] for w in links(f))


def test_bornes_d_une_sequence_a_plat(app):
    """Un tunnel d'une séquence à plat sert tous ses cadres : un fil tiré depuis sa borne se pose dans
    le cadre de l'autre bout, et ce qu'on crée à partir d'elle va dans le cadre qu'elle touche."""
    srv, page = app
    new_project(page, "Bornes")
    place(page, "Constante entière", 60, 160)                   # n1
    set_value(page, "n1", "7")
    place(page, "Séquence", 220, 100)                           # n2
    put(page, "Afficher", "n2", 0, 40, 60)                      # n3
    put(page, "Afficher", "n2", 1, 40, 60)                      # n4
    wire(page, ("n1", "out"), ("n3", "x"))                      # tunnel d'entrée t1
    drag(page, spot(page, "n2", "t1", "inner"), list(center(pin(page, "n4", "x"))))
    expect_no_error(page)
    assert program_lines(run(page)) == ["7", "7"]
    save(page)
    seq = structure(saved_vi(srv, "Bornes", "Main"), "n2")
    assert [links(f) for f in seq["frames"]] == [[(("n2", "t1"), ("n3", "x"))], [(("n2", "t1"), ("n4", "x"))]]

    # Un tunnel de sortie, câblé dans le second cadre. Le menu de sa face intérieure y trouve son fil,
    # où qu'il soit, et le supprime ; la constante créée ensuite depuis cette borne se pose dans le
    # dernier cadre, celui qu'elle touche.
    put(page, "Incrémenter", "n2", 1, 40, 110)                  # n5
    drag(page, spot(page, "n2", "t1", "inner"), list(center(pin(page, "n5", "x"))))
    place(page, "Afficher", 640, 200)                           # n6, dehors
    wire(page, ("n5", "out"), ("n6", "x"))                      # tunnel de sortie t2
    expect_no_error(page)
    assert program_lines(run(page)) == ["7", "7", "8"]
    page.mouse.click(*spot(page, "n2", "t2", "inner"), button="right")
    choose(page, "Supprimer le fil")
    page.mouse.click(*spot(page, "n2", "t2", "inner"), button="right")
    choose(page, "Créer une constante")
    expect_no_error(page)
    save(page)
    seq = structure(saved_vi(srv, "Bornes", "Main"), "n2")
    assert [[n["id"] for n in f["nodes"]] for f in seq["frames"]] == [["n3"], ["n4", "n5", "n7"]]
    assert links(seq["frames"][1]) == [(("n2", "t1"), ("n4", "x")), (("n2", "t1"), ("n5", "x")), (("n7", "out"), ("n2", "t2"))]
    assert sum(f["w"] for f in seq["frames"]) == seq["w"]
    box = box_of(page.locator('.node[data-id="n7"]'))
    cut = bands(page, "n2")[1]
    assert cut[0] < box["x"] and box["x"] + box["width"] < cut[1]                # dans la bande de son cadre


def test_sequence_empilee(app):
    """La même séquence, un cadre à la fois : on passe de l'un à l'autre par les flèches de sa légende."""
    srv, page = app
    new_project(page, "Pile")
    place(page, "Séquence", 140, 100)                           # n1
    put(page, "Constante chaîne", "n1", 0, 30, 60)              # n2
    set_value(page, "n2", "premier")
    put(page, "Afficher", "n1", 0, 30, 110)                     # n3
    put(page, "Constante chaîne", "n1", 1, 30, 60)              # n4
    set_value(page, "n4", "second")
    put(page, "Afficher", "n1", 1, 30, 110)                     # n5
    wire(page, ("n2", "out"), ("n3", "x"))
    wire(page, ("n4", "out"), ("n5", "x"))

    # Empilée depuis le bord du second cadre : c'est lui qui reste affiché.
    frame_menu(page, "n1", 1, "Présenter empilée")
    expect(shown_frame(page, "n1")).to_have_text("2 / 2")
    expect(page.locator('.node[data-id="n1"] .band-sep')).to_have_count(0)
    assert visible_nodes(page) == ["n1", "n4", "n5"]
    page.locator('.node[data-id="n1"] .frame-switch .switch-prev').click()
    expect(shown_frame(page, "n1")).to_have_text("1 / 2")
    assert visible_nodes(page) == ["n1", "n2", "n3"]
    page.locator('.node[data-id="n1"] .frame-switch').click()           # le reste du sélecteur : cadre suivant
    expect(shown_frame(page, "n1")).to_have_text("2 / 2")

    # Un troisième cadre vient après celui que l'on regarde ; on l'exécute plus tôt.
    select_structure(page, "n1")
    expect(page.locator('#inspector [data-key="layout"]')).to_have_value("stack")
    page.locator('#inspector [data-key="frame-add"]').click()
    expect(shown_frame(page, "n1")).to_have_text("3 / 3")
    put(page, "Constante chaîne", "n1", 0, 30, 60)              # n6
    set_value(page, "n6", "troisième")
    put(page, "Afficher", "n1", 0, 30, 110)                     # n7
    wire(page, ("n6", "out"), ("n7", "x"))
    assert program_lines(run(page)) == ["premier", "second", "troisième"]
    frame_menu(page, "n1", 0, "Exécuter ce cadre plus tôt")
    expect(shown_frame(page, "n1")).to_have_text("2 / 3")                # on regarde toujours le même cadre
    assert visible_nodes(page) == ["n1", "n6", "n7"]
    assert program_lines(run(page)) == ["premier", "troisième", "second"]

    vi = saved_vi(srv, "Pile", "Main")
    seq = structure(vi, "n1")
    assert seq["props"] == {"layout": "stack", "shown": 1}
    assert [[n["id"] for n in f["nodes"]] for f in seq["frames"]] == [["n2", "n3"], ["n6", "n7"], ["n4", "n5"]]
    assert all("w" not in f for f in seq["frames"])

    # Remise à plat : chaque cadre retrouve sa bande, son contenu avec lui, et rien ne se chevauche.
    select_structure(page, "n1")
    page.locator('#inspector [data-key="layout"]').select_option("flat")
    expect(page.locator('.node[data-id="n1"] .band-num')).to_have_text(["1", "2", "3"])
    assert visible_nodes(page) == ["n1", "n2", "n3", "n4", "n5", "n6", "n7"]
    cuts = bands(page, "n1")
    for k, ids in enumerate((["n2", "n3"], ["n6", "n7"], ["n4", "n5"])):
        for node in ids:
            box = box_of(page.locator(f'.node[data-id="{node}"]'))
            assert cuts[k][0] < box["x"] and box["x"] + box["width"] < cuts[k][1], (node, k)
    assert program_lines(run(page)) == ["premier", "troisième", "second"]


def test_condition_sur_un_entier(app):
    """Câbler un entier sur le sélecteur fait de la condition un aiguillage : des valeurs par cas, un
    cas par défaut, autant de cas qu'il en faut."""
    srv, page = app
    new_project(page, "Cas")
    place(page, "Entrée du VI", 60, 150, "code")                # n1
    page.locator('#inspector [data-key="dataType"]').select_option("i32")
    place(page, "Condition", 240, 100)                          # n2
    expect(shown_frame(page, "n2")).to_have_text("Vrai")
    drag(page, spot(page, "n1", "out"), spot(page, "n2", "sel"))
    # Vrai devient 1 ; Faux devient 0 et le cas par défaut.
    expect(shown_frame(page, "n2")).to_have_text("1")
    select_structure(page, "n2")
    expect(page.locator('#inspector [data-key="case-kind"]')).to_have_value("int")
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_text(["1", "0, défaut"])

    put(page, "Constante chaîne", "n2", 0, 40, 60)              # n3, cas 1
    set_value(page, "n3", "un")
    place(page, "Sortie du VI", 640, 160, "libellé")            # n4, dehors
    wire(page, ("n3", "out"), ("n4", "in"))
    page.locator('.node[data-id="n2"] .frame-switch').click()
    expect(shown_frame(page, "n2")).to_have_text("0, défaut")
    put(page, "Constante chaîne", "n2", 0, 40, 60)              # n5, cas par défaut
    set_value(page, "n5", "autre")
    drag(page, spot(page, "n5", "out"), spot(page, "n2", "t1", "inner"))
    expect_no_error(page)

    # Un troisième cas : sans valeur, c'est une erreur ; ses valeurs se saisissent dans les propriétés.
    select_structure(page, "n2")
    page.locator('#inspector [data-key="case-add"]').click()
    expect(shown_frame(page, "n2")).to_have_text("sans valeur")
    expect(errors_tab(page).first).to_contain_text("Le cas n° 3 de la condition n'a aucune valeur.")
    values = page.locator('#inspector [data-key="case-values"]')
    values.fill("deux")
    values.press("Enter")
    expect(page.locator(".toast.error")).to_contain_text("« deux » n'est pas un entier.")
    values = page.locator('#inspector [data-key="case-values"]')
    values.fill("2, 3")
    values.press("Enter")
    expect(shown_frame(page, "n2")).to_have_text("2, 3")
    put(page, "Constante chaîne", "n2", 0, 40, 60)              # n6
    set_value(page, "n6", "deux ou trois")
    drag(page, spot(page, "n6", "out"), spot(page, "n2", "t1", "inner"))
    expect_no_error(page)

    # Dupliquer un cas recopie son contenu ; ses valeurs se saisissent d'un double-clic sur la légende.
    frame_menu(page, "n2", 0, "Dupliquer ce cas")
    expect(shown_frame(page, "n2")).to_have_text("sans valeur")
    assert visible_nodes(page) == ["n1", "n2", "n4", "n7"]
    set_value(page, "n7", "dix")
    page.locator('.node[data-id="n2"] > .legend .nt-legend').first.dblclick()
    page.locator(".dialog input").fill("10, 3")
    page.locator(".dialog button[type=submit]").click()
    # Une valeur ne mène qu'à un cas : 3 a quitté l'autre, et l'éditeur le dit.
    expect(page.locator(".toast.info")).to_contain_text("3 menait à un autre cas")
    expect(shown_frame(page, "n2")).to_have_text("10, 3")
    select_structure(page, "n2")
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_text(["1", "0, défaut", "2", "10, 3"])
    expect_no_error(page)

    for arg, wanted in (("1", "un"), ("2", "deux ou trois"), ("3", "dix"), ("10", "dix"), ("7", "autre")):
        assert f"libellé = {wanted}" in run_with(page, "--code=" + arg), arg

    vi = saved_vi(srv, "Cas", "Main")
    case = structure(vi, "n2")
    assert vi["format"] == 5
    assert case["props"] == {"selector": "int", "shown": 3}
    assert [(f.get("values"), f.get("default")) for f in case["frames"]] == [([1], None), ([0], True), ([2], None), ([10, 3], None)]
    assert [[n["id"] for n in f["nodes"]] for f in case["frames"]] == [["n3"], ["n5"], ["n6"], ["n7"]]

    # Un autre cas par défaut, par le menu du bord ; le cas par défaut peut n'avoir aucune valeur.
    frame_menu(page, "n2", 0, "En faire le cas par défaut")
    expect(shown_frame(page, "n2")).to_have_text("10, 3, défaut")
    page.locator('.node[data-id="n2"] .frame-switch').click()
    page.locator('.node[data-id="n2"] .frame-switch').click()
    expect(shown_frame(page, "n2")).to_have_text("0")
    assert "libellé = dix" in run_with(page, "--code=7")

    # Supprimer un cas qui contient quelque chose se confirme.
    frame_menu(page, "n2", 0, "Supprimer ce cas")
    expect(page.locator(".dialog")).to_contain_text("Le cas et le bloc qu'il contient seront supprimés.")
    page.locator(".dialog button", has_text="Supprimer le cas").click()
    select_structure(page, "n2")
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_text(["1", "2", "10, 3, défaut"])
    assert "libellé = dix" in run_with(page, "--code=0")

    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("switch (code) {")
    expect(code).to_contain_text("case 10:")
    expect(code).to_contain_text("default: {")


def test_condition_sur_une_chaine(app):
    """Un sélecteur de chaîne : des textes par cas, entre guillemets s'ils contiennent une virgule.
    Revenir à un booléen ne garde que deux cas, et le demande avant d'en supprimer."""
    srv, page = app
    new_project(page, "Ordre")
    place(page, "Entrée du VI", 60, 150, "ordre")               # n1
    page.locator('#inspector [data-key="dataType"]').select_option("string")
    place(page, "Condition", 240, 100)                          # n2
    drag(page, spot(page, "n1", "out"), spot(page, "n2", "sel"))
    expect(shown_frame(page, "n2")).to_have_text('"Vrai"')
    select_structure(page, "n2")
    expect(page.locator('#inspector [data-key="case-kind"]')).to_have_value("string")
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_text(['"Vrai"', '"Faux", défaut'])

    values = page.locator('#inspector [data-key="case-values"]')
    values.fill('marche, "arrêt, net"')
    values.press("Enter")
    expect(shown_frame(page, "n2")).to_have_text('"marche", "arrêt, net"')
    put(page, "Constante chaîne", "n2", 0, 40, 60)              # n3
    set_value(page, "n3", "compris")
    put(page, "Afficher", "n2", 0, 40, 110)                     # n4
    wire(page, ("n3", "out"), ("n4", "x"))
    page.locator('.node[data-id="n2"] .frame-switch').click()
    put(page, "Constante chaîne", "n2", 0, 40, 60)              # n5, cas par défaut
    set_value(page, "n5", "ordre inconnu")
    put(page, "Afficher", "n2", 0, 40, 110)                     # n6
    wire(page, ("n5", "out"), ("n6", "x"))
    expect_no_error(page)

    for arg, wanted in (("marche", "compris"), ("arrêt, net", "compris"), ("Marche", "ordre inconnu"), ("Faux", "ordre inconnu")):
        assert program_lines(run_with(page, f'"--ordre={arg}"')) == [wanted], arg

    # Vider le cas par défaut de sa valeur ne change pas la nature du sélecteur.
    select_structure(page, "n2")
    values = page.locator('#inspector [data-key="case-values"]')
    values.fill("")
    values.press("Enter")
    expect(shown_frame(page, "n2")).to_have_text("défaut")
    expect(page.locator('#inspector [data-key="case-kind"]')).to_have_value("string")
    save(page)
    case = structure(saved_vi(srv, "Ordre", "Main"), "n2")
    assert case["props"]["selector"] == "string"
    assert [(f.get("values"), f.get("default")) for f in case["frames"]] == [(["marche", "arrêt, net"], None), ([], True)]

    # Un troisième cas avec un bloc, puis retour à un booléen : il faut le confirmer. Les propriétés
    # montrent d'abord le nouveau cas : saisies plus tôt, les valeurs iraient au cas encore affiché.
    page.locator('#inspector [data-key="case-add"]').click()
    expect(page.locator('#inspector [data-key="shown"]')).to_have_value("2")
    values = page.locator('#inspector [data-key="case-values"]')
    values.fill("pause")
    values.press("Enter")
    put(page, "Constante chaîne", "n2", 0, 40, 60)              # n7
    select_structure(page, "n2")
    page.locator('#inspector [data-key="case-kind"]').select_option("bool")
    expect(page.locator(".dialog")).to_contain_text("Il ne restera que deux cas, Vrai et Faux : le troisième sera supprimé, avec le bloc qu'il contient.")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator('#inspector [data-key="case-kind"]')).to_have_value("string")
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_count(3)
    page.locator('#inspector [data-key="case-kind"]').select_option("bool")
    page.locator(".dialog button", has_text="Garder deux cas").click()
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_text(["Vrai", "Faux"])
    # Le sélecteur attend maintenant un booléen : la chaîne câblée ne convient plus.
    expect(errors_tab(page).first).to_contain_text("Types incompatibles sur le sélecteur de la condition : attendu booléen, reçu chaîne.")
    page.keyboard.press("Control+z")
    select_structure(page, "n2")
    expect(page.locator('#inspector [data-key="shown"] option')).to_have_count(3)
    expect_no_error(page)


def test_structure_de_desactivation(app):
    """Entourer du code pour le mettre de côté : il reste sur le diagramme, hachuré, et rien n'en est
    généré. L'état se bascule d'un clic, ou suit le mode Débogage."""
    srv, page = app
    new_project(page, "Trace")
    place(page, "Constante chaîne", 200, 160)                   # n1
    set_value(page, "n1", "trace")
    place(page, "Afficher", 300, 160)                           # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    place(page, "Constante chaîne", 200, 320)                   # n3, hors de la structure
    set_value(page, "n3", "fin")
    place(page, "Afficher", 300, 320)                           # n4
    wire(page, ("n3", "out"), ("n4", "x"))
    assert program_lines(run(page)) == ["trace", "fin"]

    # Sélection au lasso des deux premiers blocs, puis « Désactiver ce code ».
    box = box_of(page.locator("#canvas"))
    drag(page, [box["x"] + 170, box["y"] + 130], [box["x"] + 420, box["y"] + 220])
    expect(page.locator(".node.selected")).to_have_count(2)
    page.locator('.node[data-id="n2"]').click(button="right")
    page.locator(".menu-item", has_text="Désactiver ce code").click()
    off = page.locator('.node[data-id="n5"]')
    expect(off).to_have_class(re.compile(r"\bs-disable\b"))
    expect(off).to_have_class(re.compile(r"\bidle\b"))
    expect(shown_frame(page, "n5")).to_have_text("Actif")
    expect(page.locator('.node[data-id="n5"] .state-chip text')).to_have_text("désactivée")
    expect(page.locator('.node[data-id="n5"] .idle-veil')).to_have_count(1)
    expect_no_error(page)
    assert program_lines(run(page)) == ["fin"]

    # Le code mis de côté reste vérifié, mais ses erreurs n'empêchent plus de compiler.
    put(page, "Racine carrée", "n5", 0, 40, 110)                # n6, non câblé
    expect(errors_tab(page).first).to_contain_text("Code désactivé : ")
    expect(page.locator(".diag.error")).to_have_count(0)
    assert program_lines(run(page)) == ["fin"]
    page.locator('.node[data-id="n6"]').click()
    page.keyboard.press("Delete")

    # Un clic sur l'état l'active : le cadre Actif s'exécute de nouveau.
    page.locator('.node[data-id="n5"] .state-chip').click()
    expect(page.locator('.node[data-id="n5"] .state-chip text')).to_have_text("activée")
    expect(page.locator('.node[data-id="n5"] .idle-veil')).to_have_count(0)
    assert program_lines(run(page)) == ["trace", "fin"]

    # Le cadre Inactif : ce qui s'exécute à la place quand la structure est désactivée.
    page.locator('.node[data-id="n5"] .frame-switch').click()
    expect(shown_frame(page, "n5")).to_have_text("Inactif")
    expect(page.locator('.node[data-id="n5"] .idle-veil')).to_have_count(1)       # activée : c'est lui qui est écarté
    put(page, "Constante chaîne", "n5", 0, 40, 60)              # n6 : le numéro du bloc supprimé resert
    set_value(page, "n6", "sans trace")
    put(page, "Afficher", "n5", 0, 140, 60)                     # n7
    wire(page, ("n6", "out"), ("n7", "x"))
    page.locator('.node[data-id="n5"] .state-chip').click()
    expect(page.locator('.node[data-id="n5"] .state-chip text')).to_have_text("désactivée")
    assert program_lines(run(page)) == ["sans trace", "fin"]

    # Selon le mode Débogage : la case de la barre d'outils choisit le cadre, à l'écran comme à la compilation.
    select_structure(page, "n5")
    page.locator('#inspector [data-key="state"]').select_option("debug")
    expect(page.locator('.node[data-id="n5"] .state-chip text')).to_have_text("selon Débogage")
    expect(page.locator('.node[data-id="n5"] .idle-veil')).to_have_count(0)       # Débogage décoché : Inactif s'exécute
    assert program_lines(run(page)) == ["sans trace", "fin"]
    page.locator("#chk-debug").check()
    expect(page.locator('.node[data-id="n5"] .idle-veil')).to_have_count(1)
    assert program_lines(run(page)) == ["trace", "fin"]
    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("#if defined(FL_DEBUG)")
    expect(code).to_contain_text("#else")
    page.locator("#chk-debug").uncheck()

    vi = saved_vi(srv, "Trace", "Main")
    box = structure(vi, "n5")
    assert vi["format"] == 5
    assert box["type"] == "disable" and box["props"] == {"state": "debug", "shown": 1}
    assert [[n["id"] for n in f["nodes"]] for f in box["frames"]] == [["n1", "n2"], ["n6", "n7"]]


def test_while_continuer_si_vrai(app):
    """La condition d'une boucle While se lit dans un sens ou dans l'autre : arrêter si vrai, ou
    continuer si vrai."""
    srv, page = app
    new_project(page, "Tant")
    place(page, "Boucle While", 200, 100)                       # n1
    put(page, "Afficher", "n1", 0, 150, 50)                     # n2
    put(page, "Inférieur ?", "n1", 0, 140, 100)                 # n3
    put(page, "Constante entière", "n1", 0, 60, 90)             # n4
    set_value(page, "n4", "3")
    drag(page, spot(page, "n1", "i", "inner"), spot(page, "n2", "x"))
    drag(page, spot(page, "n1", "i", "inner"), spot(page, "n3", "x"))
    wire(page, ("n4", "out"), ("n3", "y"))
    drag(page, spot(page, "n3", "out"), spot(page, "n1", "stop", "inner"))
    expect_no_error(page)
    # Arrêter si vrai : 0 < 3 dès le premier tour.
    assert program_lines(run(page)) == ["0"]

    select_structure(page, "n1")
    again = page.locator('#inspector [data-key="continue"]')
    expect(again).not_to_be_checked()
    again.check()
    expect(page.locator('.node[data-id="n1"] .again-glyph')).to_have_count(1)
    expect(page.locator('.node[data-id="n1"] .stop-glyph')).to_have_count(0)
    # Continuer si vrai : la boucle tourne tant que i < 3, et s'exécute une dernière fois pour i = 3.
    assert program_lines(run(page)) == ["0", "1", "2", "3"]
    vi = saved_vi(srv, "Tant", "Main")
    assert vi["format"] == 5 and structure(vi, "n1")["props"] == {"condition": "continue"}
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("if (!")

    # Le menu du bord remet la boucle dans l'autre sens.
    frame_menu(page, "n1", 0, "Arrêter si vrai")
    expect(page.locator('.node[data-id="n1"] .stop-glyph')).to_have_count(1)
    assert program_lines(run(page)) == ["0"]
    save(page)
    vi = saved_vi(srv, "Tant", "Main")
    assert vi["format"] == 2 and not structure(vi, "n1").get("props")       # plus rien qui demande le format 5


def test_entourer_d_une_sequence_et_dupliquer(app):
    """« Placer dans une séquence » met la sélection dans le premier cadre ; une séquence se duplique
    avec tous ses cadres."""
    srv, page = app
    new_project(page, "Tour")
    place(page, "Constante chaîne", 200, 160)                   # n1
    set_value(page, "n1", "a")
    place(page, "Afficher", 300, 160)                           # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    box = box_of(page.locator("#canvas"))
    drag(page, [box["x"] + 170, box["y"] + 130], [box["x"] + 420, box["y"] + 220])
    expect(page.locator(".node.selected")).to_have_count(2)
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une séquence")
    expect(page.locator('.node[data-id="n3"] .band-num')).to_have_text(["1", "2"])
    first, second = bands(page, "n3")
    for node in ("n1", "n2"):
        b = box_of(page.locator(f'.node[data-id="{node}"]'))
        assert first[0] < b["x"] and b["x"] + b["width"] < first[1], node
    put(page, "Constante chaîne", "n3", 1, 40, 60)              # n4, second cadre
    set_value(page, "n4", "b")
    put(page, "Afficher", "n3", 1, 40, 110)                     # n5
    wire(page, ("n4", "out"), ("n5", "x"))
    assert program_lines(run(page)) == ["a", "b"]

    select_structure(page, "n3")
    page.keyboard.press("Control+d")
    expect(page.locator(".node.s-sequence")).to_have_count(2)
    assert program_lines(run(page)) == ["a", "b", "a", "b"]
    vi = saved_vi(srv, "Tour", "Main")
    one, two = [n for n in vi["diagram"]["nodes"] if n["type"] == "sequence"]
    assert [f["w"] for f in one["frames"]] == [f["w"] for f in two["frames"]] and one["w"] == two["w"]
    assert [[n["type"] for n in f["nodes"]] for f in two["frames"]] == [["const.string", "console.print"]] * 2
    assert [len(f["wires"]) for f in two["frames"]] == [1, 1]
    # Dans la copie, chaque bloc est resté dans son cadre.
    for f, start in zip(two["frames"], (0, two["frames"][0]["w"])):
        assert all(start <= n["x"] < start + f["w"] for n in f["nodes"])

    # Copier une condition à plusieurs cas : ses valeurs et son cas par défaut suivent.
    place(page, "Constante entière", 200, 420)                  # n11 (la copie de la séquence a pris n6 à n10)
    place(page, "Condition", 320, 380)                          # n12
    drag(page, spot(page, "n11", "out"), spot(page, "n12", "sel"))
    select_structure(page, "n12")
    page.keyboard.press("Control+c")
    page.mouse.move(box["x"] + 700, box["y"] + 420)
    page.keyboard.press("Control+v")
    expect(page.locator(".node.s-case")).to_have_count(2)
    save(page)
    vi = saved_vi(srv, "Tour", "Main")
    cases = [n for n in vi["diagram"]["nodes"] if n["type"] == "case"]
    assert len(cases) == 2
    for case in cases:
        assert case["props"]["selector"] == "int"
        assert [(f.get("values"), f.get("default")) for f in case["frames"]] == [([1], None), ([0], True)]
