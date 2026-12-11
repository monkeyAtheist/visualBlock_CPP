"""Valeurs attendues par les entrées d'un VI (0.14) : celles des cas d'une condition dont l'entrée pilote
le sélecteur, directement, par un tunnel d'entrée, par l'entrée d'un sous-VI qui en attend, ou par
l'entrée d'un bloc qui les déclare (« values »). Le cœur les rend avec l'interface du VI ; l'éditeur
les propose à la constante câblée sur l'appel. Le code généré n'en dépend pas.

    python3 -m pytest tests/test_valeurs.py
"""
import os

from harness import Server
from test_core import make_project, node, wire
from test_structures import struct
from test_variables import const, rd, show, var


def case(nid, x, y, frames, kind):
    """Condition sur un entier ou une chaîne ; frames : attributs de chaque cas ({"values": […]},
    {"default": True}), chacun avec un affichage."""
    built = []
    for k, attrs in enumerate(frames):
        a, b = f"{nid}c{k}", f"{nid}s{k}"
        built.append(([const(a, "string", f"cas {k}", 20, 20), show(b, 140, 20)], [wire(f"{nid}{k}", (a, "out"), (b, "x"))], attrs))
    return struct(nid, "case", x, y, 300, 120, frames=built, selector=kind)


def interface(tmp_path, vis, **kw):
    """Projet écrit sur disque, puis vérifié par le serveur : {VI: {nom d'entrée: valeurs}}, et les
    diagnostics."""
    root = str(tmp_path / "ws")
    os.makedirs(root, exist_ok=True)
    make_project(root, vis, **kw)
    with Server(workspace=root) as srv:
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
    found = {
        name: {t["name"]: t.get("values") for t in vi["interface"]["inputs"]}
        for name, vi in res["vis"].items()
    }
    return found, res["diagnostics"]


def appel(vi, *pins):
    """VI principal : un appel du VI, chaque entrée reçoit une constante."""
    nodes = [node("n1", "subvi", 300, 40, vi=vi)]
    wires = []
    for k, (pin, typ, value) in enumerate(pins):
        nodes.append(const(f"c{k}", typ, value, 40, 40 + 40 * k))
        wires.append(wire(k + 1, (f"c{k}", "out"), ("n1", pin)))
    return nodes, wires


def test_les_cas_d_une_condition(tmp_path):
    """Une entrée chaîne et une entrée entière pilotent chacune une condition : leurs valeurs sont celles
    des cas, dans l'ordre des cas ; le cas par défaut n'en apporte que s'il en nomme. Une entrée qui ne
    pilote rien n'en a pas."""
    choix = ([
        rd("n1", "v1", 20, 40), case("n2", 160, 20, [{"values": ["marche"]}, {"values": ["arrêt", "pause"]}, {"default": True}], "string"),
        rd("n3", "v2", 20, 200), case("n4", 160, 180, [{"values": [1]}, {"values": [2, 3]}, {"values": [7], "default": True}], "int"),
        rd("n5", "v3", 20, 360), show("n6", 160, 360),
    ], [
        wire(1, ("n1", "out"), ("n2", "sel")), wire(2, ("n3", "out"), ("n4", "sel")), wire(3, ("n5", "out"), ("n6", "x")),
    ], [var("v1", "mode", "string", "in", "marche"), var("v2", "voie", "i32", "in", 1), var("v3", "seuil", "f64", "in", 0.5)])
    vis = {"Choix": choix, "Main": appel("Choix", ("v1", "string", "pause"), ("v2", "i32", 2), ("v3", "f64", 1))}
    found, diags = interface(tmp_path, vis)
    assert diags == []
    assert found["Choix"] == {"mode": ["marche", "arrêt", "pause"], "voie": [1, 2, 3, 7], "seuil": None}
    assert found["Main"] == {}


def test_a_travers_un_tunnel_et_un_sous_vi(tmp_path):
    """Le sélecteur est dans une boucle : l'entrée y arrive par un tunnel. Un autre VI passe son entrée
    à ce VI et pilote aussi une condition : il attend les valeurs des deux. Une valeur transformée par
    un bloc n'est plus attendue, ni un tableau qu'un tunnel indexe."""
    niveau = ([
        rd("n1", "v1", 20, 40),
        struct("n2", "while", 140, 20, 420, 200, tunnels=[("t1", "in", 30)], frames=[(
            [case("n3", 60, 20, [{"values": ["bas"]}, {"values": ["haut"]}, {"default": True}], "string"),
             const("n4", "bool", True, 340, 160)],
            [wire(1, ("n2", "t1"), ("n3", "sel")), wire(2, ("n4", "out"), ("n2", "stop"))],
        )]),
    ], [wire(3, ("n1", "out"), ("n2", "t1"))], [var("v1", "n", "string", "in", "bas")])
    relais = ([
        rd("n1", "v1", 20, 40), node("n2", "subvi", 160, 40, vi="Niveau"),
        rd("n3", "v1", 20, 120), case("n4", 160, 100, [{"values": ["haut"]}, {"values": ["moyen"]}, {"default": True}], "string"),
        rd("n5", "v2", 20, 280), node("n6", "str.upper", 120, 280), case("n7", 240, 260, [{"values": ["X"]}, {"default": True}], "string"),
        rd("n8", "v3", 20, 440),
        struct("n9", "for", 140, 420, 300, 160, tunnels=[("t1", "in", 30, "index")], frames=[(
            [case("n10", 40, 20, [{"values": ["a"]}, {"default": True}], "string")], [wire(4, ("n9", "t1"), ("n10", "sel"))],
        )]),
    ], [
        wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n3", "out"), ("n4", "sel")),
        wire(5, ("n5", "out"), ("n6", "s")), wire(6, ("n6", "out"), ("n7", "sel")), wire(7, ("n8", "out"), ("n9", "t1")),
    ], [var("v1", "m", "string", "in", "bas"), var("v2", "brut", "string", "in", "x"), var("v3", "liste", "string[]", "in", [])])
    vis = {"Niveau": niveau, "Relais": relais,
           "Main": appel("Relais", ("v1", "string", "haut"), ("v2", "string", "y"))}
    found, diags = interface(tmp_path, vis)
    assert [d for d in diags if d["severity"] == "error"] == []
    assert found["Niveau"] == {"n": ["bas", "haut"]}
    assert found["Relais"] == {"m": ["bas", "haut", "moyen"], "brut": None, "liste": None}


def test_les_valeurs_d_un_bloc_du_projet(tmp_path):
    """Un bloc du projet déclare les valeurs d'une entrée (« values ») : une entrée de VI qui y est câblée
    les attend, y compris sur un exemplaire d'un groupe répété. Une définition qui les déclare mal est
    écartée, avec la raison."""
    lib = {"format": 1, "library": "alim", "blocks": [
        {"id": "alim.mode", "name": "Mode", "category": "Alim",
         "inputs": [{"id": "m", "name": "mode", "type": "string", "values": ["DC", "AC", "DC"]}],
         "outputs": [{"id": "out", "name": "code", "type": "i32"}], "expr": "static_cast<int32_t>($m.size())"},
        {"id": "alim.voies", "name": "Voies", "category": "Alim",
         "inputs": [{"id": "v", "name": "voie", "type": "i32", "repeat": 4, "values": [1, 2, 4, 8]}],
         "outputs": [{"id": "out", "name": "masque", "type": "i32"}], "expr": "($*v)"},
        {"id": "alim.sortie", "name": "Sortie", "outputs": [{"id": "out", "name": "o", "type": "f64", "values": [1]}], "expr": "1.0"},
        {"id": "alim.type", "name": "Type", "inputs": [{"id": "x", "name": "x", "type": "i32", "values": [1.5]}],
         "outputs": [{"id": "out", "name": "o", "type": "i32"}], "expr": "$x"},
        {"id": "alim.vide", "name": "Vide", "inputs": [{"id": "x", "name": "x", "type": "string", "values": []}],
         "outputs": [{"id": "out", "name": "o", "type": "string"}], "expr": "$x"},
        {"id": "alim.chaine", "name": "Chaîne", "inputs": [{"id": "x", "name": "x", "type": "string", "values": ["a", 2]}],
         "outputs": [{"id": "out", "name": "o", "type": "string"}], "expr": "$x"},
    ]}
    alim = ([
        rd("n1", "v1", 20, 40), node("n2", "alim.mode", 160, 40), show("n3", 320, 40),
        const("n7", "i32", 1, 20, 120), rd("n4", "v2", 20, 160), node("n5", "alim.voies", 160, 120, repeat=2), show("n6", 320, 140),
    ], [
        wire(1, ("n1", "out"), ("n2", "m")), wire(2, ("n2", "out"), ("n3", "x")),
        wire(5, ("n7", "out"), ("n5", "v")), wire(3, ("n4", "out"), ("n5", "v2")), wire(4, ("n5", "out"), ("n6", "x")),
    ], [var("v1", "mode", "string", "in", "DC"), var("v2", "voie", "i32", "in", 2)])
    vis = {"Alim": alim, "Main": appel("Alim", ("v1", "string", "AC"), ("v2", "i32", 4))}
    found, diags = interface(tmp_path, vis, blocs={"alim.blocks.json": lib})
    assert found["Alim"] == {"mode": ["DC", "AC"], "voie": [1, 2, 4, 8]}
    messages = [d["message"] for d in diags]
    pre = "blocs/alim.blocks.json : bloc "
    assert pre + "« alim.sortie » ignoré — « values » ne vaut que pour une entrée (« out »)" in messages
    assert pre + "« alim.type » ignoré — « values » : 1.5 n'est pas une valeur de la broche « x » (entier (I32))" in messages
    assert pre + "« alim.vide » ignoré — « values » attend une liste de valeurs (broche « x »)" in messages
    assert pre + "« alim.chaine » ignoré — « values » : 2 n'est pas une valeur de la broche « x » (chaîne)" in messages
    assert [d for d in diags if d["severity"] == "error"] == []


def test_types_et_appels_recursifs(tmp_path):
    """Seules les valeurs du type de l'entrée sont rendues : un flottant attend les entiers d'une
    condition sur un entier, une chaîne ne les attend pas. Un VI qui s'appelle lui-même ne fait pas
    tourner la recherche en rond."""
    melange = ([
        rd("n1", "v1", 20, 40), case("n2", 160, 20, [{"values": [1]}, {"values": [2]}, {"default": True}], "int"),
        rd("n3", "v2", 20, 200), case("n4", 160, 180, [{"values": [5]}, {"default": True}], "int"),
    ], [wire(1, ("n1", "out"), ("n2", "sel")), wire(2, ("n3", "out"), ("n4", "sel"))],
        [var("v1", "x", "f64", "in", 1), var("v2", "s", "string", "in", "")])
    boucle = ([
        rd("n1", "v1", 20, 40), node("n2", "subvi", 160, 40, vi="Boucle"),
        rd("n3", "v1", 20, 160), case("n4", 160, 140, [{"values": ["fin"]}, {"default": True}], "string"),
    ], [wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n3", "out"), ("n4", "sel"))], [var("v1", "etat", "string", "in", "fin")])
    vis = {"Melange": melange, "Boucle": boucle, "Main": ([node("n1", "subvi", 100, 40, vi="Melange")], [])}
    found, diags = interface(tmp_path, vis)
    assert found["Melange"] == {"x": [1, 2], "s": None}
    assert found["Boucle"] == {"etat": ["fin"]}
    # La chaîne câblée sur une condition entière, et l'appel récursif, restent signalés comme avant.
    assert any(d["severity"] == "error" for d in diags)
