"""Fils et structures, à la souris (Playwright + Chromium) : un fil relâché sur le bord d'une structure y
pose un tunnel ; un fil tiré à travers une structure la traverse, par deux tunnels ; celui qui la contourne
passe derrière elle. La valeur qui traverse une boucle se prend à son entrée.

    python3 -m pytest tests/test_ui_traversee.py
"""
from playwright.sync_api import expect

from test_ui import app, box_of, browser, center, choose, new_project, pin, place, run, saved_vi  # noqa: F401
from test_ui_structures import click_wire, drag, expect_no_error, save, set_value, spot, wire_at


# --- aides ------------------------------------------------------------------------------------

def edge(page, node, side="left", dy=100):
    """Point du bord gauche ou droit d'une structure, à dy de son haut."""
    box = box_of(page.locator(f'.node[data-id="{node}"] > .frame'))
    return [box["x"] + (1 if side == "left" else box["width"] - 1), box["y"] + dy]


def pull(page, a, b, via=(), keys=()):
    """Tire de a à b en passant par les points « via », touches « keys » maintenues ; ne relâche pas."""
    page.mouse.move(*a)
    page.mouse.down()
    for key in keys:
        page.keyboard.down(key)
    for point in [*via, b]:
        page.mouse.move(*point, steps=5)


def drop(page, keys=()):
    page.mouse.up()
    for key in keys:
        page.keyboard.up(key)
    page.wait_for_timeout(120)


def structure(vi, node_id):
    def walk(diagram):
        for n in diagram["nodes"]:
            if n["id"] == node_id:
                return n
            for frame in n.get("frames", []):
                hit = walk(frame)
                if hit:
                    return hit
        return None
    return walk(vi["diagram"])


def tunnels(vi, node_id):
    return [(t["kind"], t.get("mode")) for t in structure(vi, node_id)["tunnels"]]


def ends(wires):
    return sorted((tuple(w["from"]), tuple(w["to"])) for w in wires)


def scene(page, name, loop="Boucle While"):
    """Une constante 2,5 à gauche (n2), une structure au milieu (n1), une sortie du VI à droite (n3)."""
    new_project(page, name)
    place(page, loop, 300, 120)                       # n1
    place(page, "Constante numérique", 110, 210)      # n2
    place(page, "Sortie du VI", 700, 200, "Sortie")   # n3
    set_value(page, "n2", "2,5")
    return center(pin(page, "n2", "out")), center(pin(page, "n3", "in"))


def stop_at_once(page, node="n4"):
    """Dans la boucle While n1 : une constante VRAI (le nœud suivant, n4) sur la condition d'arrêt : un seul tour."""
    place(page, "Constante booléenne", 420, 250)
    page.locator(f'.node[data-id="{node}"]').dblclick()
    expect(page.locator(f'.node[data-id="{node}"] .nt-value')).to_have_text("VRAI")
    drag(page, spot(page, node, "out"), spot(page, "n1", "stop", "inner"))


# --- tests ------------------------------------------------------------------------------------

def test_un_fil_tire_a_travers_une_boucle_la_traverse(app):
    """Le pointeur passe dans la boucle : le fil y entre et en sort par deux tunnels, montrés avant le lâcher."""
    srv, page = app
    a, z = scene(page, "Traverse")
    stop_at_once(page)

    pull(page, a, z, via=[[(a[0] + z[0]) / 2, a[1]]])
    expect(page.locator(".k-structure.through")).to_have_count(1)                    # aperçu : la boucle s'allume
    expect(page.locator(".overlay .tunnel-ghost")).to_have_count(2)                  # et les deux tunnels se montrent
    drop(page)
    expect(page.locator(".k-structure.through")).to_have_count(0)
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(2)
    expect_no_error(page)
    assert "Sortie = 2.5" in run(page)

    save(page)
    vi = saved_vi(srv, "Traverse", "Main")
    assert tunnels(vi, "n1") == [("in", None), ("out", None)]
    assert ends(vi["diagram"]["wires"]) == [(("n1", "t2"), ("n3", "in")), (("n2", "out"), ("n1", "t1"))]
    assert (("n1", "t1"), ("n1", "t2")) in ends(structure(vi, "n1")["frames"][0]["wires"])

    # Une seule annulation défait la traversée.
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(1)                                   # reste la condition d'arrêt


def test_contourner_la_structure_ou_tenir_alt_laisse_le_fil_derriere(app):
    """Le fil qui ne passe pas dans la boucle, ou tiré avec Alt, la croise sans y être câblé ; son menu l'y fait passer."""
    srv, page = app
    a, z = scene(page, "Derriere", "Boucle For")
    place(page, "Constante entière", 110, 140)        # n4 : N = 0, la boucle ne fait aucun tour
    drag(page, spot(page, "n4", "out"), spot(page, "n1", "n", "outer"))

    # Par le dessous de la boucle : aucun aperçu, aucun tunnel.
    pull(page, a, z, via=[[a[0] + 40, a[1] + 170], [z[0] - 40, z[1] + 170]])
    expect(page.locator(".k-structure.through")).to_have_count(0)
    drop(page)
    expect(page.locator(".term.tunnel")).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(2)
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    expect(page.locator(".wire")).to_have_count(1)

    # À travers, Alt maintenue : l'aperçu s'éteint, le fil passe derrière.
    pull(page, a, z, via=[[(a[0] + z[0]) / 2, a[1]]])
    expect(page.locator(".k-structure.through")).to_have_count(1)
    page.keyboard.down("Alt")
    page.mouse.move(z[0], z[1] + 1)
    expect(page.locator(".k-structure.through")).to_have_count(0)
    drop(page, keys=["Alt"])
    expect(page.locator(".term.tunnel")).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(2)
    expect_no_error(page)
    assert "Sortie = 2.5" in run(page)

    # Son menu propose de le faire passer par la boucle qu'il croise.
    save(page)
    direct = [w["id"] for w in saved_vi(srv, "Derriere", "Main")["diagram"]["wires"] if w["to"][0] == "n3"][0]
    page.mouse.click(*wire_at(page, direct, 0.5), button="right")
    choose(page, "Faire passer par la boucle For")
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(2)
    expect(page.locator(".term.tunnel.indexed")).to_have_count(0)                    # une valeur qui traverse n'est pas réunie en tableau
    expect_no_error(page)
    # La boucle ne fait aucun tour : la valeur qui la traverse en sort quand même.
    out = run(page)
    assert "Sortie = 2.5" in out, out
    save(page)
    vi = saved_vi(srv, "Derriere", "Main")
    assert tunnels(vi, "n1") == [("in", None), ("out", None)]
    assert (("n1", "t1"), ("n1", "t2")) in ends(structure(vi, "n1")["frames"][0]["wires"])


def test_lacher_un_fil_sur_le_bord_pose_un_tunnel(app):
    """Bord gauche depuis le dehors, bord droit depuis le dedans, puis la suite : la traversée faite à la main."""
    srv, page = app
    a, z = scene(page, "Bord")
    stop_at_once(page)

    left = edge(page, "n1", "left", 110)
    pull(page, a, left, via=[[left[0] - 30, left[1]]])
    expect(page.locator(".overlay .tunnel-ghost")).to_have_count(1)                  # le tunnel se montre sous le pointeur
    drop(page)
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(1)
    # Rien ne le prolonge dedans, et il reste : ni erreur sur lui, ni retrait à l'enregistrement.
    expect(page.locator(".term.tunnel.bad")).to_have_count(0)
    save(page)
    vi = saved_vi(srv, "Bord", "Main")
    assert tunnels(vi, "n1") == [("in", None)]
    assert ends(vi["diagram"]["wires"]) == [(("n2", "out"), ("n1", "t1"))]

    # De sa face intérieure au bord droit : un tunnel de sortie, et le fil qui va de l'un à l'autre.
    right = edge(page, "n1", "right", 110)
    pull(page, spot(page, "n1", "t1", "inner"), right, via=[[right[0] - 40, right[1]]])
    drop(page)
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(2)
    # Le tunnel de sortie n'alimente encore rien : il reste lui aussi.
    drag(page, spot(page, "n1", "t2", "outer"), z)
    expect_no_error(page)
    assert "Sortie = 2.5" in run(page)
    save(page)
    vi = saved_vi(srv, "Bord", "Main")
    assert tunnels(vi, "n1") == [("in", None), ("out", None)]
    assert (("n1", "t1"), ("n1", "t2")) in ends(structure(vi, "n1")["frames"][0]["wires"])

    # Depuis l'entrée d'un bloc posé dedans, vers le bord gauche : le tunnel attend son fil du dehors.
    place(page, "Racine carrée", 400, 170)            # n5, dedans
    left2 = edge(page, "n1", "left", 50)
    pull(page, spot(page, "n5", "x"), left2, via=[[left2[0] + 40, left2[1]]])
    drop(page)
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(3)
    expect(page.locator(".term.tunnel.bad")).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("n'est pas câblé à l'extérieur")


def test_de_l_interieur_d_un_tunnel_vers_un_bloc_du_dehors(app):
    """Le fil se pose tel qu'il est tiré : la valeur ressort de la boucle au lieu de la court-circuiter."""
    srv, page = app
    a, z = scene(page, "Litteral", "Boucle For")
    place(page, "Constante entière", 110, 140)        # n4 : N
    set_value(page, "n4", "3")
    drag(page, spot(page, "n4", "out"), spot(page, "n1", "n", "outer"))
    place(page, "Opposé", 400, 200)                   # n5, dedans
    drag(page, a, spot(page, "n5", "x"))
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(1)

    drag(page, spot(page, "n1", "t1", "inner"), z)
    expect(page.locator('.node[data-id="n1"] > .term.tunnel')).to_have_count(2)
    expect(page.locator(".term.tunnel.indexed")).to_have_count(0)                    # même vers une variable sans type : pas de tableau
    expect_no_error(page)
    assert "Sortie = 2.5" in run(page)
    save(page)
    vi = saved_vi(srv, "Litteral", "Main")
    assert ends(vi["diagram"]["wires"]) == [(("n1", "t2"), ("n3", "in")), (("n2", "out"), ("n1", "t1")), (("n4", "out"), ("n1", "n"))]
    with open(f"{srv.workspace}/Litteral/build/gen/vi_Main.cpp", encoding="utf-8") as f:
        assert "const double tunnel_n1_t2 = 2.5;   // traverse la boucle" in f.read()


def test_traverser_une_condition_une_gestion_d_erreur_une_sequence(app):
    """L'éditeur câble ce qu'il faut pour que la valeur ressorte telle quelle, sans changer ce que fait la structure."""
    srv, page = app
    new_project(page, "Cadres")
    place(page, "Constante numérique", 50, 160)       # n1
    set_value(page, "n1", "2,5")
    place(page, "Condition", 150, 100)                # n2
    place(page, "Gestion d'erreur", 430, 100)         # n3
    place(page, "Sortie du VI", 760, 160, "Sortie")   # n4
    place(page, "Constante booléenne", 50, 100)       # n5
    drag(page, spot(page, "n5", "out"), spot(page, "n2", "sel", "outer"))
    place(page, "Constante numérique", 50, 400)       # n6
    set_value(page, "n6", "7")
    place(page, "Séquence", 150, 340)                 # n7
    place(page, "Sortie du VI", 760, 400, "Suite")    # n8

    # Un seul geste, à travers la condition puis la gestion d'erreur.
    a = center(pin(page, "n1", "out"))
    z = center(pin(page, "n4", "in"))
    pull(page, a, z, via=[[a[0] + 200, a[1]], [a[0] + 480, a[1]]])
    expect(page.locator(".k-structure.through")).to_have_count(2)
    drop(page)
    expect(page.locator(".term.tunnel")).to_have_count(4)
    # Un autre, à travers la séquence.
    a = center(pin(page, "n6", "out"))
    z = center(pin(page, "n8", "in"))
    pull(page, a, z, via=[[a[0] + 250, a[1]]])
    expect(page.locator(".k-structure.through")).to_have_count(1)
    drop(page)
    expect(page.locator(".term.tunnel")).to_have_count(6)
    expect_no_error(page)
    out = run(page)
    assert "Sortie = 2.5" in out and "Suite = 7" in out, out

    save(page)
    vi = saved_vi(srv, "Cadres", "Main")
    through = lambda frame, node: [w for w in frame["wires"] if w["from"][0] == node and w["to"][0] == node]   # noqa: E731
    cases = structure(vi, "n2")["frames"]
    assert [len(through(f, "n2")) for f in cases] == [1, 1]                           # dans chacun des deux cas
    handled = structure(vi, "n3")["frames"]
    assert [len(through(f, "n3")) for f in handled] == [1, 0, 0]                      # « Essayer » seulement : le cadre vide n'attrape toujours rien
    steps = structure(vi, "n7")["frames"]
    assert len(steps) >= 2 and [len(through(f, "n7")) for f in steps] == [0] * (len(steps) - 1) + [1]   # le dernier cadre : la valeur sort quand la séquence a fini
    chain = ends(vi["diagram"]["wires"])
    assert (("n1", "out"), ("n2", "t1")) in chain and (("n2", "t2"), ("n3", "t1")) in chain and (("n3", "t2"), ("n4", "in")) in chain
    assert (("n6", "out"), ("n7", "t1")) in chain and (("n7", "t2"), ("n8", "in")) in chain


def test_ce_que_le_fil_ne_traverse_pas(app):
    """Une structure placée ailleurs qu'entre les deux broches, ou d'où l'on est ressorti par où l'on était entré."""
    srv, page = app
    a, z = scene(page, "Limites")
    stop_at_once(page)
    place(page, "Sortie du VI", 380, 330, "Dessous")  # n5, sous la boucle : sa broche est à gauche du bord droit
    u = center(pin(page, "n5", "in"))

    # On entre dans la boucle, puis on revient à gauche de son bord : elle est oubliée.
    mid = [(a[0] + z[0]) / 2, a[1]]
    pull(page, a, [a[0] + 30, a[1] + 150], via=[mid])
    expect(page.locator(".k-structure.through")).to_have_count(0)
    page.mouse.move(z[0] - 40, z[1] + 170, steps=5)
    page.mouse.move(*z, steps=4)
    drop(page)
    expect(page.locator(".term.tunnel")).to_have_count(0)

    # La destination est sous la boucle : le fil y passe, mais ne pourrait pas en ressortir à droite.
    pull(page, a, u, via=[mid, [mid[0], u[1] - 40]])
    expect(page.locator(".k-structure.through")).to_have_count(0)
    drop(page)
    expect(page.locator(".term.tunnel")).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(3)
    expect_no_error(page)
