"""Fils déplaçables (Playwright + Chromium) : on tire un segment de fil pour choisir son tracé, qui
s'enregistre avec le fil et suit les blocs que l'on déplace.

    python3 -m pytest tests/test_ui_fils.py
"""
import os

from playwright.sync_api import expect

from test_ui import app, box_of, browser, new_project, pin, place, run, saved_vi, wire  # noqa: F401
from test_ui_structures import drag, expect_no_error, save, selected, set_value


# --- aides ------------------------------------------------------------------------------------

def corners(page, wire_id):
    """Sommets du tracé d'un fil, de sa source à sa destination, dans le repère de son cadre."""
    return page.evaluate(
        """(id) => {
            const pts = [];
            for (const seg of document.querySelectorAll(`.wire[data-id="${id}"] .seg`)) {
                const [x1, y1, x2, y2] = seg.getAttribute('d').match(/-?[\\d.]+/g).map(Number);
                if (!pts.length) pts.push([x1, y1]);
                pts.push([x2, y2]);
            }
            return pts;
        }""", wire_id)


def grab(page, wire_id, k):
    """Milieu du segment k d'un fil, en coordonnées de la page."""
    return page.evaluate(
        """([id, k]) => {
            const r = document.querySelector(`.wire[data-id="${id}"] .seg[data-seg="${k}"]`).getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2];
        }""", [wire_id, k])


def pull(page, wire_id, k, dx=0, dy=0):
    """Tire le segment k d'un fil de (dx, dy)."""
    x, y = grab(page, wire_id, k)
    drag(page, [x, y], [x + dx, y + dy])


def junctions(page):
    return sorted(page.evaluate("() => [...document.querySelectorAll('.junction')].map((j) => [Number(j.getAttribute('cx')), Number(j.getAttribute('cy'))])"))


def routes(vi):
    """Tracés enregistrés : { fil: cotes }, pour les seuls fils qui en ont un."""
    out = {}

    def walk(diagram):
        for w in diagram["wires"]:
            if "route" in w:
                out[w["id"]] = w["route"]
        for n in diagram["nodes"]:
            for frame in n.get("frames", []):
                walk(frame)

    walk(vi["diagram"])
    return out


def move_block(page, node, dx, dy):
    box = box_of(page.locator(f'.node[data-id="{node}"]'))
    start = [box["x"] + 6, box["y"] + 6]
    drag(page, start, [start[0] + dx, start[1] + dy])


def scale(page):
    """Échelle de la feuille : les déplacements se donnent en pixels de la page."""
    return page.evaluate("() => document.querySelector('#canvas .wire').getScreenCTM().a")


# --- tests ------------------------------------------------------------------------------------

def test_tirer_un_segment_de_fil(app):
    """Le tronçon vertical d'un fil se tire de côté ; le tracé choisi s'enregistre avec le fil, suit
    ses blocs et se retire par « Tracé automatique »."""
    srv, page = app
    new_project(page, "Fils")
    place(page, "Constante numérique", 150, 150)      # n1
    place(page, "Racine carrée", 450, 250)            # n2
    place(page, "Sortie du VI", 640, 250)             # n3
    wire(page, ("n1", "out"), ("n2", "x"))            # w1
    wire(page, ("n2", "out"), ("n3", "in"))           # w2
    assert scale(page) == 1
    (x1, y1), (mx, _), (_, y2), (x2, _) = corners(page, "w1")
    assert y1 != y2 and x1 < mx < x2

    # Le pointeur dit dans quel sens un segment se déplace.
    cursor = "(e) => getComputedStyle(e).cursor"
    assert page.locator('.wire[data-id="w1"] .seg[data-seg="1"]').evaluate(cursor) == "ew-resize"
    assert page.locator('.wire[data-id="w1"] .seg[data-seg="0"]').evaluate(cursor) == "ns-resize"

    # Un simple clic sélectionne le fil et ne change rien.
    save(page)
    page.mouse.click(*grab(page, "w1", 1))
    assert selected(page) == ([], ["w1"])
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert corners(page, "w1")[1][0] == mx
    expect(page.locator('#inspector [data-key="wire-route"]')).to_contain_text("Un fil se déplace segment par segment")
    expect(page.locator('#inspector [data-key="auto-route"]')).to_have_count(0)

    # Glisser le long du segment, ou le reposer où il était, ne change rien non plus : le VI n'a
    # pas de modification à enregistrer, ni le fil de tracé à lui.
    x, y = grab(page, "w1", 1)
    drag(page, [x, y], [x, y + 30])
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 40, y, steps=4)
    assert corners(page, "w1")[1][0] == mx + 40                                      # il suit le pointeur
    page.mouse.move(x, y, steps=4)
    page.mouse.up()
    page.wait_for_timeout(80)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert corners(page, "w1")[1][0] == mx
    expect(page.locator('#inspector [data-key="auto-route"]')).to_have_count(0)

    # Tiré de 62 vers la droite : il se pose par pas de 5.
    pull(page, "w1", 1, dx=62)
    assert corners(page, "w1") == [[x1, y1], [mx + 60, y1], [mx + 60, y2], [x2, y2]]
    assert selected(page) == ([], ["w1"])
    expect(page.locator('#inspector [data-key="wire-route"]')).to_contain_text("Ce fil suit un tracé choisi à la main.")
    save(page)
    vi = saved_vi(srv, "Fils", "Main")
    assert vi["format"] == 8 and routes(vi) == {"w1": [mx + 60 - x1]}                # compté depuis la source
    expect_no_error(page)

    # Il ne dépasse ni la source ni la destination.
    pull(page, "w1", 1, dx=600)
    assert corners(page, "w1")[1][0] == x2 - 6
    pull(page, "w1", 1, dx=-900)
    assert corners(page, "w1")[1][0] == x1 + 6
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    assert corners(page, "w1")[1][0] == mx + 60                                      # une annulation par geste

    # Le tracé suit la source quand on la déplace, et reste où il est quand c'est la destination.
    move_block(page, "n1", -40, 30)
    assert corners(page, "w1") == [[x1 - 40, y1 + 30], [mx + 20, y1 + 30], [mx + 20, y2], [x2, y2]]
    move_block(page, "n2", 0, 80)
    assert corners(page, "w1")[1:3] == [[mx + 20, y1 + 30], [mx + 20, y2 + 80]]
    # La destination rapprochée en deçà du tronçon : il se serre contre elle plutôt que de la dépasser.
    move_block(page, "n2", -200, 0)
    assert corners(page, "w1")[1:3] == [[x2 - 206, y1 + 30], [x2 - 206, y2 + 80]]
    # Passée à gauche de la source, le tracé choisi ne tient plus du tout : le fil se trace seul,
    # par le détour d'un fil à rebours. Il n'est pas perdu : il s'applique dès qu'il tient de nouveau.
    move_block(page, "n2", -120, 0)
    assert len(corners(page, "w1")) == 6
    save(page)
    assert routes(saved_vi(srv, "Fils", "Main")) == {"w1": [mx + 60 - x1]}
    move_block(page, "n2", 320, 0)
    assert corners(page, "w1")[1:3] == [[mx + 20, y1 + 30], [mx + 20, y2 + 80]]

    # Rechargé, le VI retrouve son tracé.
    save(page)
    page.reload()
    page.wait_for_selector(".wire")
    assert corners(page, "w1")[1:3] == [[mx + 20, y1 + 30], [mx + 20, y2 + 80]]

    # Clic droit : retour au tracé automatique ; l'entrée est grisée pour un fil qui se trace seul.
    page.mouse.click(*grab(page, "w2", 0), button="right")
    expect(page.locator(".menu-item", has_text="Tracé automatique")).to_be_disabled()
    page.keyboard.press("Escape")
    page.mouse.click(*grab(page, "w1", 1), button="right")
    page.locator(".menu-item", has_text="Tracé automatique").click()
    a, b, c, d = corners(page, "w1")
    assert b[0] == int((a[0] + d[0]) / 20 + 0.5) * 10                                # au milieu, sur la grille
    save(page)
    vi = saved_vi(srv, "Fils", "Main")
    assert routes(vi) == {} and vi["format"] == 4                                    # plus rien du format 8
    assert "Sortie = 0" in run(page)                                                 # le tracé ne change rien au programme


def test_ecarter_un_segment_d_une_broche(app):
    """Un segment qui touche une broche ne la quitte pas : tiré, il laisse un bout contre elle et le
    tracé gagne deux coudes. Ramené à sa place, les coudes disparaissent."""
    srv, page = app
    new_project(page, "Coudes")
    place(page, "Constante numérique", 150, 150)      # n1
    place(page, "Racine carrée", 450, 250)            # n2
    place(page, "Racine carrée", 450, 150)            # n3
    wire(page, ("n1", "out"), ("n2", "x"))            # w1
    wire(page, ("n1", "out"), ("n3", "x"))            # w2
    (x1, y1), (mx, _), (_, y2), (x2, _) = corners(page, "w1")
    move_block(page, "n3", 0, y1 - corners(page, "w2")[-1][1])                       # à la hauteur de la constante : w2 va tout droit
    assert corners(page, "w2") == [[x1, y1], [x2, y1]]

    # Le segment d'arrivée, tiré vers le bas : un bout de 10 reste contre la broche.
    pull(page, "w1", 2, dy=42)
    assert corners(page, "w1") == [[x1, y1], [mx, y1], [mx, y2 + 40], [x2 - 10, y2 + 40], [x2 - 10, y2], [x2, y2]]
    save(page)
    assert routes(saved_vi(srv, "Coudes", "Main")) == {"w1": [mx - x1, y2 + 40 - y1, -10]}     # la dernière cote, depuis la destination
    # Ramené à la hauteur de la broche : les deux coudes n'ont plus lieu d'être.
    pull(page, "w1", 2, dy=-40)
    assert corners(page, "w1") == [[x1, y1], [mx, y1], [mx, y2], [x2, y2]]
    save(page)
    assert routes(saved_vi(srv, "Coudes", "Main")) == {"w1": [mx - x1]}

    # Retour au tracé automatique, cette fois par le bouton des propriétés.
    page.mouse.click(*grab(page, "w1", 2))
    page.locator('#inspector [data-key="auto-route"]').click()
    assert routes_now(page, srv, "Coudes") == {}

    # Un fil droit, tiré vers le haut, contourne par le dessus.
    page.keyboard.down("Alt")                          # seul : w1 part de la même sortie et suivrait
    pull(page, "w2", 0, dy=-52)
    page.keyboard.up("Alt")
    assert corners(page, "w2") == [[x1, y1], [x1 + 10, y1], [x1 + 10, y1 - 50], [x2 - 10, y1 - 50], [x2 - 10, y1], [x2, y1]]
    assert routes_now(page, srv, "Coudes") == {"w2": [10, -50, -10]}
    # Ramené sur sa ligne, il redevient un fil droit, sans tracé à lui.
    page.keyboard.down("Alt")
    pull(page, "w2", 2, dy=50)
    page.keyboard.up("Alt")
    assert corners(page, "w2") == [[x1, y1], [x2, y1]]
    assert routes_now(page, srv, "Coudes") == {}


def routes_now(page, srv, project):
    save(page)
    return routes(saved_vi(srv, project, "Main"))


def test_troncon_commun_a_plusieurs_fils(app):
    """Les fils d'une même sortie partent ensemble : le tronçon qu'ils partagent se déplace d'un
    bloc, et les points de dérivation suivent. Alt maintenue, seul le fil saisi se déplace."""
    srv, page = app
    new_project(page, "Faisceau")
    place(page, "Constante numérique", 150, 150)      # n1
    place(page, "Multiplier", 450, 220)               # n2
    place(page, "Racine carrée", 450, 320)            # n3
    wire(page, ("n1", "out"), ("n2", "x"))            # w1
    wire(page, ("n1", "out"), ("n2", "y"))            # w2
    wire(page, ("n1", "out"), ("n3", "x"))            # w3
    x1, y1 = corners(page, "w1")[0]
    mx = corners(page, "w1")[1][0]
    ys = [corners(page, w)[-1][1] for w in ("w1", "w2", "w3")]
    assert [corners(page, w)[1][0] for w in ("w1", "w2", "w3")] == [mx, mx, mx]
    assert junctions(page) == [[mx, ys[0]], [mx, ys[1]]]

    # Le tronçon commun, saisi entre les deux dernières dérivations : les trois fils le suivent.
    x, middle = grab(page, "w3", 1)
    y = middle + (ys[1] - y1) / 2                      # à mi-chemin des deux dernières arrivées
    drag(page, [x, y], [x - 40, y])
    assert [corners(page, w)[1][0] for w in ("w1", "w2", "w3")] == [mx - 40] * 3
    assert junctions(page) == [[mx - 40, ys[0]], [mx - 40, ys[1]]]
    assert routes_now(page, srv, "Faisceau") == {"w1": [mx - 40 - x1], "w2": [mx - 40 - x1], "w3": [mx - 40 - x1]}

    # Alt : le fil saisi quitte le faisceau. La dérivation se fait là où il s'en sépare.
    page.keyboard.down("Alt")
    drag(page, [x - 40, y], [x + 30, y])
    page.keyboard.up("Alt")
    assert [corners(page, w)[1][0] for w in ("w1", "w2", "w3")] == [mx - 40, mx - 40, mx + 30]
    assert junctions(page) == [[mx - 40, y1], [mx - 40, ys[0]]]
    expect_no_error(page)

    # Le segment de départ, commun aux trois : tous contournent ensemble par le dessus.
    pull(page, "w1", 0, dy=-60)
    for w, trunk in (("w1", mx - 40), ("w2", mx - 40), ("w3", mx + 30)):
        assert corners(page, w)[:4] == [[x1, y1], [x1 + 10, y1], [x1 + 10, y1 - 60], [trunk, y1 - 60]], w
    assert junctions(page) == [[mx - 40, y1 - 60], [mx - 40, ys[0]]]

    # « Tracé automatique » sur plusieurs fils à la fois : la sélection entière y revient.
    page.mouse.click(*grab(page, "w3", 4))
    page.keyboard.down("Shift")
    page.mouse.click(*grab(page, "w1", 4))
    page.mouse.click(*grab(page, "w2", 4))
    page.keyboard.up("Shift")
    assert selected(page) == ([], ["w1", "w2", "w3"])
    page.mouse.click(*grab(page, "w2", 4), button="right")
    assert selected(page) == ([], ["w1", "w2", "w3"])                                # le clic droit garde la sélection
    page.locator(".menu-item", has_text="Tracé automatique").click()
    assert [corners(page, w)[1][0] for w in ("w1", "w2", "w3")] == [mx, mx, mx]
    assert routes_now(page, srv, "Faisceau") == {}


def test_trace_dans_une_structure_et_copie(app):
    """Dans une boucle comme ailleurs ; le tracé suit la boucle que l'on déplace, et une copie des
    blocs garde le tracé de leurs fils."""
    srv, page = app
    new_project(page, "Dedans")
    place(page, "Boucle While", 300, 120)             # n1
    place(page, "Constante entière", 340, 170)        # n2, dedans
    place(page, "Incrémenter", 460, 230)              # n3, dedans
    wire(page, ("n2", "out"), ("n3", "x"))            # w1, dans le cadre
    before = corners(page, "w1")
    pull(page, "w1", 1, dx=-20)
    moved = corners(page, "w1")
    assert moved[1][0] == before[1][0] - 20 and selected(page) == ([], ["w1"])
    loop = [n for n in saved_now(page, srv, "Dedans")["diagram"]["nodes"] if n["id"] == "n1"][0]
    assert loop["frames"][0]["wires"][0]["route"] == [moved[1][0] - moved[0][0]]

    # La boucle déplacée emporte son contenu : dans son cadre, le tracé n'a pas bougé.
    legend = box_of(page.locator('.node[data-id="n1"] > .legend'))
    drag(page, [legend["x"] + 10, legend["y"] + 6], [legend["x"] + 90, legend["y"] + 66])
    assert corners(page, "w1") == moved

    # Dupliquer les deux blocs : le fil copié garde son tracé.
    a = box_of(page.locator('.node[data-id="n2"]'))
    b = box_of(page.locator('.node[data-id="n3"]'))
    drag(page, [a["x"] - 10, a["y"] - 10], [b["x"] + b["width"] + 8, b["y"] + b["height"] + 8])
    assert selected(page) == (["n2", "n3"], ["w1"])
    page.keyboard.press("Control+d")
    page.wait_for_timeout(100)
    loop = [n for n in saved_now(page, srv, "Dedans")["diagram"]["nodes"] if n["id"] == "n1"][0]
    assert [w.get("route") for w in loop["frames"][0]["wires"]] == [[moved[1][0] - moved[0][0]]] * 2


def saved_now(page, srv, project):
    save(page)
    return saved_vi(srv, project, "Main")


def test_les_fils_non_touches_gardent_leur_trace(app):
    """Pour les fils qui se tracent seuls, le nouveau tracé donne exactement les chemins de l'ancien
    (tests/data/ancien_trace.js), sur des milliers de dispositions tirées au hasard, et tous ses
    points de dérivation. Il en ajoute là où l'ancien en oubliait : quand deux fils d'une même
    sortie, rangés dans des couloirs calculés à part, se retrouvent sur le même tronçon vertical."""
    srv, page = app
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ancien_trace.js"), encoding="utf-8") as f:
        old = f.read()
    result = page.evaluate(
        """async (oldSource) => {
            const before = await import(URL.createObjectURL(new Blob([oldSource], { type: 'text/javascript' })));
            const now = await import('/js/geometry.js');
            let seed = 20261208;
            const rnd = (n) => {
                seed = (Math.imul(seed, 1103515245) + 12345) >>> 0;
                return (seed >>> 8) % n;
            };
            const keys = (list) => new Set(list.map((j) => [j.net, j.x, j.y].join(' ')));
            // Couloir où l'ancien tracé rangeait un fil : il ne voyait pas que deux fils d'une même
            // sortie, rangés dans deux couloirs, pouvaient finir sur le même tronçon vertical.
            const corridor = (w) => Math.round((w.x1 + w.x2) / 20) * 10;
            let wires = 0;
            let dots = 0;
            let added = 0;
            for (let round = 0; round < 3000; round++) {
                // Quelques sorties, chacune reliée à une ou plusieurs entrées placées à droite, sur
                // des rangées distinctes : deux entrées en vis-à-vis feraient passer un fil sur une broche.
                const list = [];
                const sources = 1 + rnd(4);
                for (let s = 0; s < sources; s++) {
                    const x1 = 10 * rnd(12);
                    const y1 = 10 * rnd(30);
                    const fan = 1 + rnd(4);
                    const rows = new Set();
                    for (let k = 0; k < fan; k++) {
                        let y2 = 10 * rnd(30);
                        while (rows.has(y2)) y2 = 10 * rnd(30);
                        rows.add(y2);
                        list.push({ id: `w${s}_${k}`, net: 'n' + s, x1, y1, x2: x1 + 20 + 10 * rnd(30), y2 });
                    }
                }
                const a = before.routeWires(list);
                const b = now.routeWires(list);
                for (const w of list) {
                    if (a.paths.get(w.id) !== b.paths.get(w.id)) return { ok: false, why: 'tracé', round, w, before: a.paths.get(w.id), now: b.paths.get(w.id) };
                }
                const old = keys(a.junctions);
                const fresh = keys(b.junctions);
                for (const k of old) {
                    if (!fresh.has(k)) return { ok: false, why: 'dérivation perdue', round, list, k };
                }
                for (const j of b.junctions) {
                    if (old.has([j.net, j.x, j.y].join(' '))) continue;
                    // Une dérivation de plus : sur un tronçon que se partagent des fils de couloirs différents.
                    const shared = list.filter((w) => w.net === j.net && b.lines.get(w.id).cotes[0] === j.x);
                    if (new Set(shared.map(corridor)).size < 2) return { ok: false, why: 'dérivation inattendue', round, list, j };
                    added++;
                }
                wires += list.length;
                dots += old.size;
            }
            // Un fil isolé, dans toutes les positions relatives, y compris à rebours.
            for (let dx = -200; dx <= 200; dx += 4) {
                for (let dy = -120; dy <= 120; dy += 10) {
                    if (before.wirePath(100, 100, 100 + dx, 100 + dy) !== now.wirePath(100, 100, 100 + dx, 100 + dy)) return { ok: false, why: 'fil isolé', dx, dy };
                }
            }
            return { ok: true, wires, dots, added };
        }""", old)
    assert result["ok"], result
    assert result["wires"] > 15000 and result["dots"] > 3000 and 0 < result["added"] < 60, result


def test_geometrie_des_traces(app):
    """Les opérations sur un tracé, une à une : cotes comptées depuis les broches, déplacement d'un
    segment, coudes inutiles retirés, tracé qui ne tient plus."""
    srv, page = app
    out = page.evaluate(
        """async () => {
            const g = await import('/js/geometry.js');
            const a = { x1: 100, y1: 50, x2: 300, y2: 150 };
            const there = (cotes) => g.decodeRoute(a, g.encodeRoute(a, cotes));
            const moved = { x1: 130, y1: 20, x2: 300, y2: 150 };          // la source déplacée de (+30, -30)
            return {
                points: g.routePoints(a, [180, 90, 240]),
                encode1: g.encodeRoute(a, [180]),
                encode3: g.encodeRoute(a, [180, 90, 240]),
                encode5: g.encodeRoute(a, [120, 10, 200, 190, 280]),
                round: [there([180]), there([180, 90, 240]), there([120, 10, 200, 190, 280])],
                follow: g.decodeRoute(moved, g.encodeRoute(a, [120, 10, 200, 190, 280])),
                refuse: [g.decodeRoute(a, []), g.decodeRoute(a, [10, 20]), g.decodeRoute(a, ['x']), g.decodeRoute(a, null),
                         g.decodeRoute({ x1: 100, y1: 50, x2: 108, y2: 150 }, [40]), g.decodeRoute(a, new Array(33).fill(1))],
                clamp: [g.decodeRoute(a, [1]), g.decodeRoute(a, [900]), g.decodeRoute(a, [-50, 0, 400])],
                vertical: g.moveSegment(a, [180], 1, 215),
                inner: g.moveSegment(a, [180, 90, 240], 2, 120),
                first: g.moveSegment(a, [180], 0, 20),
                last: g.moveSegment(a, [180], 2, 200),
                straight: g.moveSegment({ x1: 100, y1: 50, x2: 300, y2: 50 }, [], 0, 90),
                full: g.moveSegment(a, new Array(31).fill(150), 0, 20).length,
                simplify: [
                    g.simplifyRoute(a, [110, 50, 180]),                    // le premier coude ramené à la hauteur de la source
                    g.simplifyRoute(a, [180, 150, 290]),                   // le dernier, à celle de la destination
                    g.simplifyRoute(a, [180, 90, 180]),                    // deux tronçons verticaux bout à bout
                    g.simplifyRoute({ x1: 100, y1: 50, x2: 300, y2: 50 }, [180]),
                    g.simplifyRoute({ x1: 100, y1: 50, x2: 300, y2: 50 }, [110, 50, 290]),
                    g.simplifyRoute(a, [180, 90, 240]),                    // rien à retirer
                    g.simplifyRoute(a, [110, 50, 180, 50, 240]),           // en cascade
                ],
            };
        }""")
    assert out["points"] == [[100, 50], [180, 50], [180, 90], [240, 90], [240, 150], [300, 150]]
    assert out["encode1"] == [80]                                                    # depuis la source
    assert out["encode3"] == [80, 40, -60]                                           # la dernière depuis la destination
    assert out["encode5"] == [20, -40, 100, 40, -20]                                 # trois depuis la source, deux depuis la destination
    assert out["round"] == [[180], [180, 90, 240], [120, 10, 200, 190, 280]]
    assert out["follow"] == [150, -20, 230, 190, 280]                                # ce qui est près de la source l'a suivie
    assert out["refuse"] == [None] * 6
    assert out["clamp"] == [[106], [294], [106, 50, 294]]
    assert out["vertical"] == [215] and out["inner"] == [180, 120, 240]
    assert out["first"] == [110, 20, 180] and out["last"] == [180, 200, 290]
    assert out["straight"] == [110, 90, 290]
    assert out["full"] == 31                                                         # un tracé plein ne gagne plus de coude
    assert out["simplify"] == [[180], [180], [180], [], [], [180, 90, 240], [240]]
