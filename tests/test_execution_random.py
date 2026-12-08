"""Programmes tirés au hasard avec les structures d'exécution : séquences, conditions à plusieurs cas
sur un entier ou une chaîne, structures de désactivation, boucles While dans les deux sens. Chacun est
exécuté par le C++ que Filaire génère et par un interprète de référence : mêmes affichages.

Ce qui est vérifié en plus de test_variables_random.py : les cadres d'une séquence s'exécutent dans
l'ordre ; la valeur qu'un cadre câble sur un passage est celle que lisent les cadres suivants, quoi
qu'il arrive entre-temps aux variables dont elle vient ; une valeur de sélecteur mène au cas qui la
cite, sinon au cas par défaut ; d'une désactivation ne s'exécute que le cadre retenu, celui que choisit
le mode de build quand elle le suit ; une boucle While s'arrête ou continue sur vrai selon son réglage.
Le C++ est produit normalement et avec FILAIRE_LECTURES=copie, en mode normal et en mode Débogage.

    python3 -m pytest tests/test_execution_random.py
"""
import os
import random
import subprocess

import pytest

from harness import BINARY, DEV_ARGS
from test_arrays import strict
from test_core import make_project, node, wire as make_wire
from test_structures import struct
from test_variables_random import LIMIT, Overflow, order_of


# --- tirage d'un programme ------------------------------------------------------------------------

class Builder:
    """Construit le diagramme d'un VI : des instructions posées au hasard, donc dans un ordre d'exécution
    quelconque, et des structures d'exécution emboîtées."""

    def __init__(self, rng, variables, helpers):
        self.rng = rng
        self.variables = variables
        self.helpers = helpers
        self.count = 0

    def fresh(self):
        self.count += 1
        return f"n{self.count}"

    def at(self):
        return self.rng.choice(range(0, 400, 20)), self.rng.choice(range(0, 200, 20))

    def link(self, frame, src, dst):
        frame[1].append(make_wire(len(frame[1]) + 1, src, dst))

    def expr(self, frame, owner, depth):
        """Ajoute au cadre les blocs d'une expression entière ; renvoie la source de sa valeur."""
        nodes, _ = frame
        if depth <= 0 or self.rng.random() < 0.35:
            pick = self.rng.random()
            if owner and owner["loop"] and pick < 0.25:
                return [owner["id"], "i"]
            nid = self.fresh()
            x, y = self.at()
            if pick < 0.8:
                nodes.append(node(nid, "var", x, y, var=self.rng.choice(self.variables), access="read"))
            else:
                nodes.append(node(nid, "const.i32", x, y, value=self.rng.randrange(-3, 6)))
            return [nid, "out"]
        a = self.expr(frame, owner, depth - 1)
        b = self.expr(frame, owner, depth - 1)
        nid = self.fresh()
        x, y = self.at()
        nodes.append(node(nid, self.rng.choice(["num.add", "num.add", "num.sub"]), x, y))
        self.link(frame, a, [nid, "x"])
        self.link(frame, b, [nid, "y"])
        return [nid, "out"]

    def frames(self, owner_id, count, depth, loop=False):
        return [self.frame({"id": owner_id, "loop": loop}, depth + 1) for _ in range(count)]

    def reader(self, frame, owner, src):
        """Ajoute au cadre de quoi lire une source de la structure qui le possède : un affichage, une
        écriture de variable, une somme affichée, ou une boucle For qui la reçoit par un tunnel."""
        nodes, _ = frame
        nid = self.fresh()
        x, y = self.at()
        k = self.rng.random()
        if k < 0.4:
            nodes.append(node(nid, "console.print", x, y))
            self.link(frame, src, [nid, "x"])
        elif k < 0.6:
            nodes.append(node(nid, "var", x, y, var=self.rng.choice(self.variables), access="write"))
            self.link(frame, src, [nid, "in"])
        elif k < 0.8:
            shown = self.fresh()
            nodes.append(node(nid, self.rng.choice(["num.add", "num.sub"]), x, y))
            nodes.append(node(shown, "console.print", *self.at()))
            self.link(frame, src, [nid, "x"])
            self.link(frame, self.expr(frame, owner, 1), [nid, "y"])
            self.link(frame, [nid, "out"], [shown, "x"])
        else:
            # Dans une boucle du cadre : la valeur y entre par un tunnel, et s'ajoute au numéro du tour.
            count, add, shown = self.fresh(), self.fresh(), self.fresh()
            body = ([node(add, "num.add", *self.at()), node(shown, "console.print", *self.at())],
                    [make_wire(1, [nid, "t1"], [add, "x"]), make_wire(2, [nid, "i"], [add, "y"]), make_wire(3, [add, "out"], [shown, "x"])])
            nodes.append(node(count, "const.i32", *self.at(), value=self.rng.randrange(0, 3)))
            nodes.append(struct(nid, "for", x, y, 300, 200, tunnels=[("t1", "in", 40)], frames=[body]))
            self.link(frame, [count, "out"], [nid, "n"])
            self.link(frame, src, [nid, "t1"])

    def sequence(self, frame, nid, x, y, depth):
        count = self.rng.randrange(1, 4)
        inner = self.frames(nid, count, depth)
        # Passages : la valeur d'une expression d'un cadre, lue dans des cadres suivants. Certains
        # ne sont lus par personne, d'autres plusieurs fois, y compris par un autre passage.
        owner = {"id": nid, "loop": False}
        tunnels = []
        for k in range(self.rng.choice([0, 1, 1, 2]) if count > 1 else 0):
            tid = f"t{k + 1}"
            writer = self.rng.randrange(count - 1)
            # Ce que le cadre y câble : un passage qu'il lit lui-même, une variable, ou une expression.
            earlier = [t for t, w in tunnels if w < writer]
            pick = self.rng.random()
            if earlier and pick < 0.25:
                source = [nid, self.rng.choice(earlier)]
            elif pick < 0.6:
                # Une variable lue tout à gauche du cadre et réécrite tout à droite : le passage porte la
                # valeur lue, et non celle que la variable a quand le cadre se termine.
                name = self.rng.choice(self.variables)
                read, write = self.fresh(), self.fresh()
                inner[writer][0].append(node(read, "var", 0, self.at()[1], var=name, access="read"))
                inner[writer][0].append(node(write, "var", 380, self.at()[1], var=name, access="write"))
                self.link(inner[writer], self.expr(inner[writer], owner, 1), [write, "in"])
                source = [read, "out"]
            else:
                source = self.expr(inner[writer], owner, 1)
            self.link(inner[writer], source, [nid, tid])
            for later in range(writer + 1, count):
                for _ in range(self.rng.choice([0, 1, 1, 2])):
                    self.reader(inner[later], owner, [nid, tid])
            tunnels.append((tid, writer))
        ends = [(tid, "pass", 40 + 40 * k) for k, (tid, _) in enumerate(tunnels)]
        if self.rng.random() < 0.6:
            frame[0].append(struct(nid, "sequence", x, y, 300 * count, 200, tunnels=ends, frames=[(n, w, {"w": 300}) for n, w in inner], layout="flat"))
        else:
            frame[0].append(struct(nid, "sequence", x, y, 300, 200, tunnels=ends, frames=inner, layout="stack"))

    def cases(self, frame, owner, nid, x, y, depth):
        """Condition sur un entier, ou sur une chaîne faite de cet entier écrit en chiffres."""
        count = self.rng.randrange(2, 5)
        text = self.rng.random() < 0.35
        pool = self.rng.sample(range(-3, 7), self.rng.randrange(count - 1, 7))
        default = self.rng.randrange(count)
        # Chaque cas autre que le cas par défaut reçoit au moins une valeur ; le reste se répartit au hasard.
        shares = [[] for _ in range(count)]
        others = [k for k in range(count) if k != default]
        for k in others:
            shares[k].append(pool.pop())
        for v in pool:
            shares[self.rng.randrange(count)].append(v)
        inner = self.frames(nid, count, depth)
        built = []
        for k, (n, w) in enumerate(inner):
            attrs = {"values": [str(v) for v in shares[k]] if text else shares[k]}
            if k == default:
                attrs["default"] = True
            built.append((n, w, attrs))
        selector = self.expr(frame, owner, 1)
        if text:
            conv = self.fresh()
            cx, cy = self.at()
            frame[0].append(node(conv, "str.from_num", cx, cy))
            self.link(frame, selector, [conv, "x"])
            selector = [conv, "out"]
        # La nature du sélecteur est écrite, comme le fait l'éditeur ; parfois non, et elle se déduit des valeurs.
        props = {"selector": "string" if text else "int"} if self.rng.random() < 0.8 else {}
        frame[0].append(struct(nid, "case", x, y, 300, 200, frames=built, **props))
        self.link(frame, selector, [nid, "sel"])

    def disable(self, frame, nid, x, y, depth):
        inner = self.frames(nid, 2, depth)
        frame[0].append(struct(nid, "disable", x, y, 300, 200, frames=inner, state=self.rng.choice(["on", "off", "debug", "debug"])))

    def loop_while(self, frame, nid, x, y, depth):
        """Boucle While de k + 1 tours : elle s'arrête quand i >= k, ou continue tant que i < k."""
        body = self.frame({"id": nid, "loop": True}, depth + 1)
        again = self.rng.random() < 0.5
        test, bound = self.fresh(), self.fresh()
        tx, ty = self.at()
        bx, by = self.at()
        body[0].append(node(test, "cmp.lt" if again else "cmp.ge", tx, ty))
        body[0].append(node(bound, "const.i32", bx, by, value=self.rng.randrange(0, 3)))
        self.link(body, [nid, "i"], [test, "x"])
        self.link(body, [bound, "out"], [test, "y"])
        self.link(body, [test, "out"], [nid, "stop"])
        frame[0].append(struct(nid, "while", x, y, 300, 200, frames=[body], **({"condition": "continue"} if again else {})))

    def frame(self, owner, depth):
        frame = ([], [])
        nodes, _ = frame
        for _ in range(self.rng.randrange(3, 7) if depth == 0 else self.rng.randrange(1, 4)):
            k = self.rng.random()
            x, y = self.at()
            nid = self.fresh()
            deep = depth >= 3
            if k < 0.2:
                nodes.append(node(nid, "console.print", x, y))
                self.link(frame, self.expr(frame, owner, 2), [nid, "x"])
            elif k < 0.5 or deep:
                nodes.append(node(nid, "var", x, y, var=self.rng.choice(self.variables), access="write"))
                if self.rng.random() < 0.92:
                    self.link(frame, self.expr(frame, owner, 2), [nid, "in"])
            elif k < 0.62:
                self.sequence(frame, nid, x, y, depth)
            elif k < 0.74:
                self.cases(frame, owner, nid, x, y, depth)
            elif k < 0.84:
                self.disable(frame, nid, x, y, depth)
            elif k < 0.9:
                self.loop_while(frame, nid, x, y, depth)
            elif k < 0.95:
                count = self.fresh()
                nodes.append(node(count, "const.i32", x, y, value=self.rng.randrange(0, 3)))
                nodes.append(struct(nid, "for", x, y, 300, 200, frames=[self.frame({"id": nid, "loop": True}, depth + 1)]))
                self.link(frame, [count, "out"], [nid, "n"])
            elif self.helpers:
                nodes.append(node(nid, "subvi", x, y, vi=self.rng.choice(self.helpers)))
            else:
                nodes.append(node(nid, "var", x, y, var=self.rng.choice(self.variables), access="read"))
        for k, w in enumerate(frame[1]):
            w["id"] = f"w{k + 1}"
        return frame


def draw(seed):
    """Un projet : deux globales, deux sous-VI sans appel, un VI principal qui les appelle."""
    rng = random.Random(seed)
    globals_ = [{"id": f"g{k}", "name": f"globale {k}", "type": "i32", "default": rng.randrange(-2, 5)} for k in (1, 2)]
    vis = {}
    for name, helpers in (("Aide1", []), ("Aide2", []), ("Main", ["Aide1", "Aide2"])):
        variables = [{"id": f"v{k}", "name": f"locale {k}", "type": "i32", "scope": "local", "default": rng.randrange(-2, 5)} for k in (1, 2)]
        if name == "Main":
            variables.append({"id": "v3", "name": "entrée", "type": "i32", "scope": "in", "default": rng.randrange(0, 4)})
            variables.append({"id": "v4", "name": "sortie", "type": "i32", "scope": "out", "default": rng.randrange(0, 4)})
        names = [v["id"] for v in variables] + ["g1", "g2"]
        nodes, wires = Builder(rng, names, helpers).frame(None, 0)
        # Tout à droite, donc en dernier : l'état de chaque variable est affiché.
        for k, var in enumerate(names):
            nodes.append(node(f"r{k}", "var", 2000, 20 * k, var=var, access="read"))
            nodes.append(node(f"p{k}", "console.print", 3000, 20 * k))
            wires.append({"id": f"e{k}", "from": [f"r{k}", "out"], "to": [f"p{k}", "x"]})
        vis[name] = (nodes, wires, variables)
    return globals_, vis


def census(vis):
    """Nombre de structures de chaque nature dans un projet : ce que le tirage a vraiment produit."""
    found = {}

    def walk(nodes):
        for n in nodes:
            if "frames" not in n:
                continue
            kind = n["type"]
            if kind == "case":
                kind = "case:" + ("texte" if any(isinstance(v, str) for f in n["frames"] for v in f.get("values", [])) else "entier")
            elif kind == "disable":
                kind = "disable:" + n["props"]["state"]
            elif kind == "while":
                kind = "while:" + ("continuer" if n.get("props", {}).get("condition") == "continue" else "arrêter")
            elif kind == "sequence":
                kind = "sequence:" + n["props"]["layout"]
                for t in n.get("tunnels", []):
                    read = any(w["from"] == [n["id"], t["id"]] for f in n["frames"] for w in f["wires"])
                    name = "passage:" + ("lu" if read else "non lu")
                    found[name] = found.get(name, 0) + 1
            found[kind] = found.get(kind, 0) + 1
            for f in n["frames"]:
                walk(f["nodes"])

    for nodes, _, _ in vis.values():
        walk(nodes)
    return found


# --- interprète de référence ----------------------------------------------------------------------

class Interpreter:
    def __init__(self, globals_, vis, debug):
        self.vis = vis
        self.debug = debug
        self.globals = {g["id"]: g["default"] for g in globals_}
        self.lines = []

    def call(self, name, top=False):
        nodes, wires, variables = self.vis[name]
        store = {v["id"]: v["default"] for v in variables}      # les locales repartent de leur valeur initiale
        self.run((nodes, wires), store, None, None, None)
        if top:
            self.lines.append(f"sortie = {store['v4']}")

    def get(self, store, var):
        return store[var] if var in store else self.globals[var]

    def put(self, store, var, value):
        if abs(value) > LIMIT:
            raise Overflow()
        if var in store:
            store[var] = value
        else:
            self.globals[var] = value

    def run(self, diagram, store, owner, index, inner):
        """Exécute un cadre ; renvoie ce qui est câblé sur la condition de la boucle qui le possède.
        inner : ce que la structure qui le possède lui montre, par borne — la valeur entrée par un tunnel
        d'une boucle, ou celle d'un passage de séquence. Ce que le cadre câble sur un passage s'y ajoute."""
        _, wires = diagram
        values = {}
        incoming = {(w["to"][0], w["to"][1]): w["from"] for w in wires}

        def value(nid, pin):
            src = incoming.get((nid, pin))
            if src is None:
                return None
            if owner and src[0] == owner:
                return index if src[1] == "i" else inner[src[1]]
            return values[(src[0], src[1])]

        def body(frame):
            return (frame["nodes"], frame["wires"])

        for n in order_of(diagram):
            t, nid, props = n["type"], n["id"], n.get("props", {})
            if t == "const.i32":
                values[(nid, "out")] = props["value"]
            elif t == "var" and props["access"] == "read":
                values[(nid, "out")] = self.get(store, props["var"])        # la valeur de cet instant
            elif t == "var":
                v = value(nid, "in")
                if v is not None:
                    self.put(store, props["var"], v)
            elif t in ("num.add", "num.sub"):
                a, b = value(nid, "x"), value(nid, "y")
                r = a + b if t == "num.add" else a - b
                if abs(r) > LIMIT:
                    raise Overflow()
                values[(nid, "out")] = r
            elif t == "cmp.lt":
                values[(nid, "out")] = value(nid, "x") < value(nid, "y")
            elif t == "cmp.ge":
                values[(nid, "out")] = value(nid, "x") >= value(nid, "y")
            elif t == "str.from_num":
                values[(nid, "out")] = str(value(nid, "x"))
            elif t == "console.print":
                self.lines.append(str(value(nid, "x")))
            elif t == "for":
                # Ce qui entre par un tunnel est la valeur du moment où la boucle commence.
                entering = {tunnel["id"]: value(nid, tunnel["id"]) for tunnel in n.get("tunnels", [])}
                for i in range(max(0, value(nid, "n"))):
                    self.run(body(n["frames"][0]), store, nid, i, entering)
            elif t == "while":
                i = 0
                while True:
                    condition = self.run(body(n["frames"][0]), store, nid, i, None)
                    if condition != (props.get("condition") == "continue"):
                        break
                    i += 1
            elif t == "sequence":
                passed = {}                                                 # passages : ce que les cadres déjà exécutés y ont câblé
                for frame in n["frames"]:                                   # dans l'ordre, du premier au dernier
                    self.run(body(frame), store, nid, None, passed)
            elif t == "case":
                sel = value(nid, "sel")
                chosen = [f for f in n["frames"] if sel in f.get("values", [])]
                frame = chosen[0] if chosen else [f for f in n["frames"] if f.get("default")][0]
                self.run(body(frame), store, nid, None, None)
            elif t == "disable":
                active = {"on": True, "off": False, "debug": self.debug}[props["state"]]
                self.run(body(n["frames"][0 if active else 1]), store, nid, None, None)
            elif t == "subvi":
                self.call(props["vi"])
            else:
                raise AssertionError(t)
        # Fin du cadre : ce qu'il câble sur les passages de sa séquence devient lisible par les suivants.
        # C'est la valeur que portait le fil, et non celle qu'ont à cet instant les variables dont elle vient.
        if owner and inner is not None and index is None:
            for (to, pin) in list(incoming):
                if to == owner:
                    inner[pin] = value(owner, pin)
        return value(owner, "stop") if owner else None


def expected(globals_, vis, entree=None, debug=False):
    if entree is not None:
        nodes, wires, variables = vis["Main"]
        vis = dict(vis, Main=(nodes, wires, [dict(v, default=entree) if v["id"] == "v3" else v for v in variables]))
    it = Interpreter(globals_, vis, debug)
    it.call("Main", top=True)
    return it.lines


# --- le test --------------------------------------------------------------------------------------

def build(root, globals_, vis, copies, debug):
    d = make_project(str(root), vis, globals=globals_)
    env = dict(os.environ, FILAIRE_LECTURES="copie" if copies else "")
    r = subprocess.run([BINARY, "build", *DEV_ARGS, d, *(["--debug"] if debug else [])], capture_output=True, text=True, timeout=180, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    return os.path.join(d, "build", "bin", "P"), d


def run_exe(exe, *args):
    r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout.splitlines()


def programs(first, count):
    """count programmes à partir de la graine first, sans ceux dont le calcul sortirait des 32 bits."""
    out = []
    seed = first
    while len(out) < count:
        globals_, vis = draw(seed)
        try:
            lines = {(debug, entree): expected(globals_, vis, entree, debug) for debug in (False, True) for entree in (None, 7)}
        except Overflow:
            seed += 1
            continue
        out.append((seed, globals_, vis, lines))
        seed += 1
    return out


def check_program(root, seed, globals_, vis, lines, pedantic=False):
    """Compile le programme dans les quatre variantes et compare ses affichages à ceux de l'interprète."""
    shown = 0
    for debug in (False, True):
        for copies in (False, True):
            exe, d = build(os.path.join(str(root), f"{seed}-{int(debug)}{int(copies)}"), globals_, vis, copies, debug)
            where = f"graine {seed}, debug={debug}, copies={copies} : voir {d}"
            assert run_exe(exe) == lines[(debug, None)], where
            assert run_exe(exe, "--entree=7") == lines[(debug, 7)], where + " (--entree=7)"
            if pedantic and not copies:
                strict(d, *(["-DFL_DEBUG"] if debug else []))
        shown += len(lines[(debug, None)])
    return shown


@pytest.mark.parametrize("first", [5000, 6000, 7000])
def test_programmes_au_hasard(tmp_path, first):
    shown = 0
    seen = {}
    for k, (seed, globals_, vis, lines) in enumerate(programs(first, 5)):
        shown += check_program(tmp_path, seed, globals_, vis, lines, pedantic=k == 0)
        for kind, count in census(vis).items():
            seen[kind] = seen.get(kind, 0) + count
    assert shown > 100                                  # les programmes tirés affichent bien quelque chose
    # Chaque lot contient de quoi exercer chaque structure.
    for kind in ("sequence:flat", "sequence:stack", "passage:lu", "case:entier", "disable:debug", "while:continuer"):
        assert seen.get(kind, 0) > 0, (kind, seen)


def test_l_interprete_de_reference():
    """L'interprète lui-même, sur un cas écrit à la main : séquence dans l'ordre de ses cadres et non de
    leur position, condition sur un entier, désactivation selon le mode, boucle While dans les deux sens."""
    def show(nid, value, x):
        return [node(nid + "c", "const.i32", x, 0, value=value), node(nid, "console.print", x + 20, 0)], [make_wire(1, [nid + "c", "out"], [nid, "x"])]

    def frame(nid, value, **attrs):
        nodes, wires = show(nid, value, 0)
        return (nodes, wires, attrs) if attrs else (nodes, wires)

    def loop(nid, again):
        nodes = [node(nid + "p", "console.print", 0, 0), node(nid + "t", "cmp.lt" if again else "cmp.ge", 0, 40), node(nid + "k", "const.i32", 0, 80, value=2)]
        wires = [make_wire(1, [nid, "i"], [nid + "p", "x"]), make_wire(2, [nid, "i"], [nid + "t", "x"]), make_wire(3, [nid + "k", "out"], [nid + "t", "y"]),
                 make_wire(4, [nid + "t", "out"], [nid, "stop"])]
        return struct(nid, "while", 600 if again else 700, 0, 100, 100, frames=[(nodes, wires)], **({"condition": "continue"} if again else {}))

    main = ([
        struct("n1", "sequence", 0, 0, 600, 100, frames=[frame("a", 1, w=300), frame("b", 2, w=300)], layout="flat"),
        node("n2", "var", 300, 200, var="v3", access="read"),
        struct("n3", "case", 400, 200, 100, 100, frames=[frame("c", 10, values=[7, 8]), frame("d", 20, values=[0]), frame("e", 30, default=True)], selector="int"),
        struct("n4", "disable", 500, 0, 100, 100, frames=[frame("f", 100), frame("g", 200)], state="debug"),
        loop("n5", True), loop("n6", False),
    ], [make_wire(1, ["n2", "out"], ["n3", "sel"])],
        [{"id": "v3", "name": "entrée", "type": "i32", "scope": "in", "default": 0}, {"id": "v4", "name": "sortie", "type": "i32", "scope": "out", "default": 5}])
    vis = {"Main": main, "Aide1": ([], [], []), "Aide2": ([], [], [])}
    tail = ["0", "1", "2", "0", "1", "2", "sortie = 5"]
    assert expected([], vis) == ["1", "2", "20", "200"] + tail
    assert expected([], vis, entree=7) == ["1", "2", "10", "200"] + tail
    assert expected([], vis, entree=3, debug=True) == ["1", "2", "30", "100"] + tail
