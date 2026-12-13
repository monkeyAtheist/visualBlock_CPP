"""Programmes tirés au hasard, exécutés deux fois : par le C++ que Filaire génère, et par un
interprète de référence écrit ici en quelques lignes. Les deux doivent afficher la même chose.

C'est la règle d'exécution des variables qui est vérifiée : dans un cadre, un bloc attend ceux dont
il reçoit un fil, les autres s'exécutent de gauche à droite puis de haut en bas ; une lecture donne
la valeur de la variable à l'instant où elle s'exécute ; une boucle relit et réécrit à chaque tour ;
une variable locale repart de sa valeur initiale à chaque exécution du VI ; une globale est commune
à tous les VI. Les données ne traversent ici le bord d'une structure que par des variables, et par
le registre qu'une boucle sur trois fait travailler sur une variable (0.20) : il la lit au début de
chaque tour, y écrit à la fin, et donne sa valeur dans la boucle et après elle.

Le C++ est produit deux fois : normalement (une lecture ne copie la variable que si elle peut changer
avant le dernier usage de la valeur) et avec FILAIRE_LECTURES=copie (toujours une copie).

    python3 -m pytest tests/test_variables_random.py
"""
import os
import random
import subprocess

import pytest

from harness import BINARY, DEV_ARGS
from test_core import make_project, node, wire as make_wire
from test_structures import struct

LIMIT = 10 ** 8     # au-delà, le calcul sur 32 bits pourrait déborder : le programme est écarté


class Overflow(Exception):
    pass


# --- tirage d'un programme ------------------------------------------------------------------------

class Builder:
    """Construit le diagramme d'un VI : des instructions posées au hasard, donc dans un ordre d'exécution quelconque."""

    def __init__(self, rng, variables, helpers):
        self.rng = rng
        self.variables = variables      # identifiants lisibles et inscriptibles
        self.helpers = helpers          # sous-VI que ce VI peut appeler
        self.count = 0
        self.taps = {}                  # par cadre (sa liste de nœuds) : la valeur après la boucle des registres qui y sont posés

    def fresh(self):
        self.count += 1
        return f"n{self.count}"

    def at(self):
        # Peu de positions distinctes : les égalités, départagées par l'identifiant, sont fréquentes.
        return self.rng.choice(range(0, 400, 20)), self.rng.choice(range(0, 200, 20))

    def expr(self, frame, owner, depth):
        """Ajoute au cadre les blocs d'une expression entière ; renvoie la source de sa valeur."""
        nodes, wires = frame
        k = self.rng.random()
        if depth <= 0 or k < 0.35:
            pick = self.rng.random()
            if owner and owner["loop"] and pick < 0.25:
                return [owner["id"], "i"]
            if owner and owner.get("reg") and pick < 0.45:
                return [owner["id"], owner["reg"]]          # le registre : la variable au début du tour
            taps = self.taps.get(id(frame[0]))
            if taps and pick > 0.88:
                return self.rng.choice(taps)                # un registre, dehors : la variable après la boucle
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
        wires.append(make_wire(len(wires) + 1, a, [nid, "x"]))
        wires.append(make_wire(len(wires) + 1, b, [nid, "y"]))
        return [nid, "out"]

    def frame(self, owner, depth):
        frame = ([], [])
        nodes, wires = frame
        for _ in range(self.rng.randrange(4, 9) if depth == 0 else self.rng.randrange(1, 5)):
            k = self.rng.random()
            x, y = self.at()
            nid = self.fresh()
            if k < 0.22:
                nodes.append(node(nid, "console.print", x, y))
                wires.append(make_wire(len(wires) + 1, self.expr(frame, owner, 2), [nid, "x"]))
            elif k < 0.62:
                nodes.append(node(nid, "var", x, y, var=self.rng.choice(self.variables), access="write"))
                if self.rng.random() < 0.92:       # parfois une écriture sans fil : elle ne fait rien
                    wires.append(make_wire(len(wires) + 1, self.expr(frame, owner, 2), [nid, "in"]))
            elif k < 0.76 and depth < 2:
                count = self.fresh()
                nodes.append(node(count, "const.i32", x, y, value=self.rng.randrange(0, 4)))
                reg = self.rng.choice(self.variables) if self.rng.random() < 0.35 else None
                inner = self.frame({"id": nid, "loop": True, "reg": "r1" if reg else None}, depth + 1)
                loop = struct(nid, "for", x, y, 300, 200, frames=[inner])
                if reg:
                    loop["tunnels"] = [{"id": "r1", "kind": "shift", "y": 60, "var": reg}]
                    self.taps.setdefault(id(frame[0]), []).append([nid, "r1"])   # la liste des nœuds du cadre vit, elle
                nodes.append(loop)
                wires.append(make_wire(len(wires) + 1, [count, "out"], [nid, "n"]))
            elif k < 0.9 and depth < 2:
                test = self.fresh()
                nodes.append(node(test, "cmp.gt", x, y))
                wires.append(make_wire(len(wires) + 1, self.expr(frame, owner, 1), [test, "x"]))
                wires.append(make_wire(len(wires) + 1, self.expr(frame, owner, 1), [test, "y"]))
                inner = {"id": nid, "loop": False}
                nodes.append(struct(nid, "case", x, y, 300, 200, frames=[self.frame(inner, depth + 1), self.frame(inner, depth + 1)]))
                wires.append(make_wire(len(wires) + 1, [test, "out"], [nid, "sel"]))
            elif self.helpers:
                nodes.append(node(nid, "subvi", x, y, vi=self.rng.choice(self.helpers)))
            else:
                nodes.append(node(nid, "var", x, y, var=self.rng.choice(self.variables), access="read"))   # lecture que rien n'utilise
        if owner and owner.get("reg"):
            # Ce que le registre écrit dans sa variable à la fin de chaque tour (parfois sa propre valeur).
            wires.append(make_wire(len(wires) + 1, self.expr(frame, owner, 2), [owner["id"], owner["reg"]]))
        for k, w in enumerate(wires):
            w["id"] = f"w{k + 1}"
        return frame


def draw(seed):
    """Un projet : des variables globales, deux sous-VI sans appel, un VI principal qui les appelle."""
    rng = random.Random(seed)
    globals_ = [{"id": f"g{k}", "name": f"globale {k}", "type": "i32", "default": rng.randrange(-2, 5)} for k in (1, 2)]
    vis = {}
    for name, helpers in (("Aide1", []), ("Aide2", []), ("Main", ["Aide1", "Aide2"])):
        variables = [{"id": f"v{k}", "name": f"locale {k}", "type": "i32", "scope": "local", "default": rng.randrange(-2, 5)} for k in (1, 2)]
        if name == "Main":
            variables.append({"id": "v3", "name": "entrée", "type": "i32", "scope": "in", "default": rng.randrange(0, 4)})
            variables.append({"id": "v4", "name": "sortie", "type": "i32", "scope": "out", "default": rng.randrange(0, 4)})
        names = [v["id"] for v in variables] + ["g1", "g2"]
        builder = Builder(rng, names, helpers)
        nodes, wires = builder.frame(None, 0)
        # Tout à droite, donc en dernier : l'état de chaque variable est affiché. Rien de ce que le
        # VI a fait à ses variables ne passe inaperçu.
        for k, var in enumerate(names):
            nodes.append(node(f"r{k}", "var", 2000, 20 * k, var=var, access="read"))
            nodes.append(node(f"p{k}", "console.print", 3000, 20 * k))
            wires.append({"id": f"e{k}", "from": [f"r{k}", "out"], "to": [f"p{k}", "x"]})
        vis[name] = (nodes, wires, variables)
    return globals_, vis


# --- interprète de référence ----------------------------------------------------------------------

def order_of(diagram):
    """Ordre d'exécution d'un cadre : tri topologique, à égalité de gauche à droite, de haut en bas, puis par identifiant."""
    nodes, wires = diagram
    ids = {n["id"] for n in nodes}
    waiting = {n["id"]: 0 for n in nodes}
    after = {n["id"]: [] for n in nodes}
    for w in wires:
        if w["from"][0] in ids and w["to"][0] in ids:
            waiting[w["to"][0]] += 1
            after[w["from"][0]].append(w["to"][0])
    by_id = {n["id"]: n for n in nodes}
    key = lambda i: (by_id[i]["x"], by_id[i]["y"], i)
    ready = sorted((i for i in ids if waiting[i] == 0), key=key)
    order = []
    while ready:
        i = ready.pop(0)
        order.append(by_id[i])
        for j in after[i]:
            waiting[j] -= 1
            if waiting[j] == 0:
                ready.append(j)
        ready.sort(key=key)
    assert len(order) == len(nodes)
    return order


class Interpreter:
    def __init__(self, globals_, vis):
        self.vis = vis
        self.globals = {g["id"]: g["default"] for g in globals_}
        self.lines = []

    def call(self, name, top=False):
        nodes, wires, variables = self.vis[name]
        store = {v["id"]: v["default"] for v in variables}      # les locales repartent de leur valeur initiale
        self.run((nodes, wires), store, None, None)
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

    def run(self, diagram, store, owner, index, regs=None):
        """Exécute un cadre ; rend la valeur de chaque sortie. regs : valeur des registres de la boucle owner."""
        _, wires = diagram
        values = {}
        incoming = {(w["to"][0], w["to"][1]): w["from"] for w in wires}

        def source(src):
            if owner and src[0] == owner:
                return index if src[1] == "i" else regs[src[1]]
            return values[(src[0], src[1])]

        def value(nid, pin):
            src = incoming.get((nid, pin))
            return None if src is None else source(src)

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
            elif t == "cmp.gt":
                values[(nid, "out")] = value(nid, "x") > value(nid, "y")
            elif t == "console.print":
                self.lines.append(str(value(nid, "x")))
            elif t == "for":
                frame = (n["frames"][0]["nodes"], n["frames"][0]["wires"])
                on = {tn["id"]: tn["var"] for tn in n.get("tunnels", []) if tn.get("var")}
                back = {w["to"][1]: w["from"] for w in frame[1] if w["to"][0] == nid}
                for i in range(max(0, value(nid, "n"))):
                    turn = {tid: self.get(store, v) for tid, v in on.items()}     # au début du tour
                    inside = self.run(frame, store, nid, i, turn)
                    news = {}
                    for tid in on:                                                 # à la fin du tour
                        src = back[tid]
                        if src == [nid, tid]:
                            continue      # relié à lui-même : il n'écrit rien, la variable garde ce que le tour y a mis
                        news[tid] = (i if src[1] == "i" else turn[src[1]]) if src[0] == nid else inside[(src[0], src[1])]
                    for tid, value_ in news.items():
                        self.put(store, on[tid], value_)
                for tid, v in on.items():
                    values[(nid, tid)] = self.get(store, v)                        # après la boucle
            elif t == "case":
                f = n["frames"][0 if value(nid, "sel") else 1]
                self.run((f["nodes"], f["wires"]), store, nid, None)
            elif t == "subvi":
                self.call(props["vi"])
            else:
                raise AssertionError(t)
        return values


def expected(globals_, vis, entree=None):
    it = Interpreter(globals_, vis)
    if entree is not None:
        for v in vis["Main"][2]:
            if v["id"] == "v3":
                v = dict(v)
        vis = dict(vis)
        nodes, wires, variables = vis["Main"]
        vis["Main"] = (nodes, wires, [dict(v, default=entree) if v["id"] == "v3" else v for v in variables])
        it = Interpreter(globals_, vis)
    it.call("Main", top=True)
    return it.lines


# --- le test --------------------------------------------------------------------------------------

def build(root, globals_, vis, copies):
    d = make_project(str(root), vis, globals=globals_)
    env = dict(os.environ, FILAIRE_LECTURES="copie" if copies else "")
    r = subprocess.run([BINARY, "build", *DEV_ARGS, d], capture_output=True, text=True, timeout=180, env=env)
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
            lines = expected(globals_, vis)
            other = expected(globals_, vis, entree=7)
        except Overflow:
            seed += 1
            continue
        out.append((seed, globals_, vis, lines, other))
        seed += 1
    return out


@pytest.mark.parametrize("first", [1000, 2000, 3000, 4000])
def test_programmes_au_hasard(tmp_path, first):
    shown = 0
    for seed, globals_, vis, lines, other in programs(first, 8):
        for copies in (False, True):
            exe, d = build(tmp_path / f"{seed}-{int(copies)}", globals_, vis, copies)
            assert run_exe(exe) == lines, f"graine {seed}, copies={copies} : voir {d}"
            assert run_exe(exe, "--entree=7") == other, f"graine {seed}, copies={copies}, --entree=7 : voir {d}"
        shown += len(lines)
    assert shown > 100     # les programmes tirés affichent bien quelque chose


def test_l_interprete_de_reference():
    """L'interprète lui-même, sur un cas écrit à la main : lecture avant écriture, boucle, locale réinitialisée, globale partagée."""
    aide = ([node("n1", "var", 0, 0, var="v1", access="read"), node("n2", "const.i32", 0, 20, value=1), node("n3", "num.add", 40, 0),
             node("n4", "var", 80, 0, var="v1", access="write"), node("n5", "var", 100, 0, var="v1", access="read"), node("n6", "console.print", 120, 0),
             node("n7", "var", 100, 40, var="g1", access="read"), node("n8", "num.add", 140, 40), node("n9", "var", 180, 40, var="g1", access="write")],
            [make_wire(1, ["n1", "out"], ["n3", "x"]), make_wire(2, ["n2", "out"], ["n3", "y"]), make_wire(3, ["n3", "out"], ["n4", "in"]),
             make_wire(4, ["n5", "out"], ["n6", "x"]), make_wire(5, ["n7", "out"], ["n8", "x"]), make_wire(6, ["n5", "out"], ["n8", "y"]),
             make_wire(7, ["n8", "out"], ["n9", "in"])],
            [{"id": "v1", "name": "a", "type": "i32", "scope": "local", "default": 4}])
    loop = struct("n2", "for", 20, 0, 200, 100, frames=[([node("n3", "subvi", 0, 0, vi="Aide1")], [])])
    main = ([node("n1", "const.i32", 0, 0, value=2), loop, node("n4", "var", 300, 0, var="g1", access="read"), node("n5", "var", 400, 0, var="v4", access="write")],
            [make_wire(1, ["n1", "out"], ["n2", "n"]), make_wire(2, ["n4", "out"], ["n5", "in"])],
            [{"id": "v3", "name": "entrée", "type": "i32", "scope": "in", "default": 0}, {"id": "v4", "name": "sortie", "type": "i32", "scope": "out", "default": 0}])
    globals_ = [{"id": "g1", "name": "globale 1", "type": "i32", "default": 10}, {"id": "g2", "name": "globale 2", "type": "i32", "default": 0}]
    # Chaque appel : a repart de 4, passe à 5, est affichée, et s'ajoute à la globale.
    assert expected(globals_, {"Main": main, "Aide1": aide, "Aide2": ([], [], [])}) == ["5", "5", "sortie = 20"]
