"""Programmes tirés au hasard avec des erreurs : gestions d'erreur emboîtées dans les autres structures,
blocs « Lever une erreur », boucles cadencées. Chacun est exécuté par le C++ que Filaire génère et par
un interprète de référence : mêmes affichages, même erreur finale quand rien ne l'attrape.

Ce qui est vérifié en plus de test_execution_random.py : une erreur interrompt ce qui s'exécutait là où
elle est levée, et ce qui a été écrit ou affiché avant elle le reste ; elle remonte de structure en
structure et de VI en VI jusqu'au premier cadre « En cas d'erreur » qui a un contenu ; ce cadre en lit le
code et le message ; « Dans tous les cas » s'exécute toujours, avant que l'erreur ne poursuive son
chemin quand elle le doit (cadre vide, borne « relancer », erreur levée en la traitant) ; un tunnel de
sortie donne la valeur du cadre qui s'est terminé ; une boucle cadencée s'arrête sur sa condition ou au
bout de ses N tours.

    python3 -m pytest tests/test_errors_random.py
"""
import os
import random
import subprocess

import pytest

from test_arrays import strict
from test_core import node, wire as make_wire
from test_execution_random import Builder, build, census
from test_structures import struct
from test_variables_random import LIMIT, Overflow, order_of


# --- tirage d'un programme ------------------------------------------------------------------------

class ErrorBuilder(Builder):
    """Le tirage de test_execution_random.py, avec en plus des erreurs levées, des gestions d'erreur et
    des boucles cadencées. Les cadres des structures héritées passent par frame() : tout s'emboîte."""

    def text(self, frame, value):
        nid = self.fresh()
        frame[0].append(node(nid, "const.string", *self.at(), value=value))
        return [nid, "out"]

    def number(self, frame, value):
        nid = self.fresh()
        frame[0].append(node(nid, "const.i32", *self.at(), value=value))
        return [nid, "out"]

    def test(self, frame, owner, src=None):
        """Une comparaison d'une expression (ou de src) à une petite constante ; renvoie sa sortie."""
        nid = self.fresh()
        frame[0].append(node(nid, self.rng.choice(["cmp.lt", "cmp.ge"]), *self.at()))
        self.link(frame, src or self.expr(frame, owner, 1), [nid, "x"])
        self.link(frame, self.number(frame, self.rng.randrange(-1, 4)), [nid, "y"])
        return [nid, "out"]

    def raiser(self, frame, owner, always=False):
        """Un bloc qui lève une erreur, toujours ou selon une comparaison. Son code est la valeur d'une
        expression au moment où le bloc s'exécute."""
        nid = self.fresh()
        x, y = self.at()
        if always:
            frame[0].append(node(nid, "err.raise", x, y))
        else:
            frame[0].append(node(nid, "err.raise_if", x, y))
            self.link(frame, self.test(frame, owner), [nid, "si"])
        if self.rng.random() < 0.8:
            self.link(frame, self.expr(frame, owner, 1), [nid, "code"])     # sinon : le code par défaut, 1
        self.link(frame, self.text(frame, f"erreur de {nid}"), [nid, "message"])

    def attempt(self, frame, owner, nid, x, y, depth):
        """Gestion d'erreur. Son cadre « Essayer » contient presque toujours de quoi lever une erreur ; les
        deux autres sont parfois vides."""
        body, handler, last = self.frames(nid, 3, depth)
        me = {"id": nid, "loop": False}
        if self.rng.random() < 0.9:
            self.raiser(body, me, always=self.rng.random() < 0.15)
        if self.rng.random() < 0.2:
            handler = ([], [])
        elif self.rng.random() < 0.25:
            self.raiser(handler, me, always=self.rng.random() < 0.3)        # une erreur levée en traitant la première
        if self.rng.random() < 0.35:
            last = ([], [])
        elif self.rng.random() < 0.2:
            self.raiser(last, me)                                           # ou dans « Dans tous les cas »
        tunnels = []
        if self.rng.random() < 0.5:
            # Ce qui entre par un tunnel est lisible des trois cadres.
            tunnels.append(("t1", "in", 40))
            self.link(frame, self.expr(frame, owner, 1), [nid, "t1"])
            for target in (body, handler, last):
                if target[0] and self.rng.random() < 0.6:
                    self.reader(target, me, [nid, "t1"])
        if handler[0]:
            # Le code et le message de l'erreur attrapée ; parfois elle est relancée.
            for pin in ("code", "message"):
                if self.rng.random() < 0.7:
                    shown = self.fresh()
                    handler[0].append(node(shown, "console.print", *self.at()))
                    self.link(handler, [nid, pin], [shown, "x"])
            if self.rng.random() < 0.3:
                self.reader(handler, me, [nid, "code"])
            k = self.rng.random()
            if k < 0.2:
                self.link(handler, self.test(handler, me, [nid, "code"]), [nid, "rethrow"])
            elif k < 0.3:
                flag = self.fresh()
                handler[0].append(node(flag, "const.bool", *self.at(), value=self.rng.random() < 0.5))
                self.link(handler, [flag, "out"], [nid, "rethrow"])
        if self.rng.random() < 0.5:
            # Un tunnel de sortie : la valeur de « Essayer », ou celle de « En cas d'erreur » s'il attrape.
            tunnels.append(("t2", "out", 80))
            self.link(body, self.expr(body, me, 1), [nid, "t2"])
            if handler[0] or handler[1]:
                self.link(handler, [nid, "code"] if self.rng.random() < 0.4 else self.expr(handler, me, 1), [nid, "t2"])
            shown = self.fresh()
            frame[0].append(node(shown, "console.print", *self.at()))
            self.link(frame, [nid, "t2"], [shown, "x"])
        for part in (body, handler, last):
            for k, w in enumerate(part[1]):
                w["id"] = f"w{k + 1}"
        frame[0].append(struct(nid, "try", x, y, 300, 200, tunnels=tunnels, frames=[body, handler, last]))

    def loop_timed(self, frame, nid, x, y, depth):
        """Boucle cadencée de période nulle : elle s'arrête au bout de N tours, ou quand i atteint une borne."""
        body = self.frame({"id": nid, "loop": True}, depth + 1)
        self.link(body, self.number(body, 0), [nid, "period"])
        counted = self.rng.random() < 0.7
        if counted:
            self.link(body, self.number(body, self.rng.randrange(0, 5)), [nid, "count"])
        if not counted or self.rng.random() < 0.6:
            test = self.fresh()
            body[0].append(node(test, "cmp.ge", *self.at()))
            self.link(body, [nid, "i"], [test, "x"])
            self.link(body, self.number(body, self.rng.randrange(0, 3)), [test, "y"])
            self.link(body, [test, "out"], [nid, "stop"])
        for k, w in enumerate(body[1]):
            w["id"] = f"w{k + 1}"
        frame[0].append(struct(nid, "timed", x, y, 300, 200, frames=[body]))

    def frame(self, owner, depth):
        frame = super().frame(owner, depth)
        # Une ou deux constructions de plus sur le diagramme du VI, parfois une dans un cadre, aucune plus bas.
        for _ in range(self.rng.choice([1, 1, 2]) if depth == 0 else (self.rng.choice([0, 0, 0, 1]) if depth == 1 else 0)):
            x, y = self.at()
            nid = self.fresh()
            if self.rng.random() < 0.7:
                self.attempt(frame, owner, nid, x, y, depth)
            else:
                self.loop_timed(frame, nid, x, y, depth)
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
        nodes, wires = ErrorBuilder(rng, names, helpers).frame(None, 0)
        for k, var in enumerate(names):   # tout à droite, donc en dernier : l'état de chaque variable
            nodes.append(node(f"r{k}", "var", 2000, 20 * k, var=var, access="read"))
            nodes.append(node(f"p{k}", "console.print", 3000, 20 * k))
            wires.append({"id": f"e{k}", "from": [f"r{k}", "out"], "to": [f"p{k}", "x"]})
        vis[name] = (nodes, wires, variables)
    return globals_, vis


# --- interprète de référence ----------------------------------------------------------------------

class Raised(Exception):
    def __init__(self, code, message, origin):
        super().__init__(message)
        self.code, self.message, self.origin = code, message, origin


def has_content(frame):
    return bool(frame["wires"]) or any(n["type"] != "comment" for n in frame["nodes"])


class Interpreter:
    """Écrit à part de celui de test_execution_random.py, dont il reprend les règles : il n'en hérite pas,
    pour que chaque règle des erreurs se lise ici d'un seul tenant."""

    def __init__(self, globals_, vis, debug):
        self.vis = vis
        self.debug = debug
        self.globals = {g["id"]: g["default"] for g in globals_}
        self.lines = []
        self.vi = None

    def call(self, name, top=False):
        nodes, wires, variables = self.vis[name]
        store = {v["id"]: v["default"] for v in variables}
        outer, self.vi = self.vi, name
        try:
            self.run({"nodes": nodes, "wires": wires}, store, None, None, None)
        finally:
            self.vi = outer                                # même quand une erreur traverse l'appel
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

    def run(self, frame, store, owner, index, inner):
        """Exécute un cadre. inner : ce que la structure qui le possède lui montre, par borne. Renvoie ce
        que le cadre câble sur les bornes de cette structure : condition, tunnel de sortie, passage."""
        wires = frame["wires"]
        values = {}
        incoming = {(w["to"][0], w["to"][1]): w["from"] for w in wires}

        def value(nid, pin, default=None):
            src = incoming.get((nid, pin))
            if src is None:
                return default
            if owner and src[0] == owner:
                return index if src[1] == "i" else inner[src[1]]
            return values[(src[0], src[1])]

        for n in order_of((frame["nodes"], wires)):
            t, nid, props = n["type"], n["id"], n.get("props", {})
            if t in ("const.i32", "const.string", "const.bool"):
                values[(nid, "out")] = props["value"]
            elif t == "var" and props["access"] == "read":
                values[(nid, "out")] = self.get(store, props["var"])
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
            elif t in ("err.raise", "err.raise_if"):
                if t == "err.raise" or value(nid, "si"):
                    raise Raised(value(nid, "code", 1), value(nid, "message"), f"VI « {self.vi} », bloc {nid}")
            elif t == "for":
                entering = {tunnel["id"]: value(nid, tunnel["id"]) for tunnel in n.get("tunnels", [])}
                for i in range(max(0, value(nid, "n"))):
                    self.run(n["frames"][0], store, nid, i, entering)
            elif t == "while":
                i = 0
                while True:
                    sinks = self.run(n["frames"][0], store, nid, i, None)
                    if sinks["stop"] != (props.get("condition") == "continue"):
                        break
                    i += 1
            elif t == "timed":
                # Fin de tour : s'arrêter si la condition est vraie ; sinon au bout de N tours.
                i = 0
                while True:
                    sinks = self.run(n["frames"][0], store, nid, i, None)
                    if sinks.get("stop") or ("count" in sinks and i + 1 >= sinks["count"]):
                        break
                    i += 1
            elif t == "sequence":
                passed = {}
                for part in n["frames"]:
                    passed.update(self.run(part, store, nid, None, passed))
            elif t == "case":
                sel = value(nid, "sel")
                chosen = [f for f in n["frames"] if sel in f.get("values", [])]
                self.run(chosen[0] if chosen else [f for f in n["frames"] if f.get("default")][0], store, nid, None, None)
            elif t == "disable":
                active = {"on": True, "off": False, "debug": self.debug}[props["state"]]
                self.run(n["frames"][0 if active else 1], store, nid, None, None)
            elif t == "subvi":
                self.call(props["vi"])
            elif t == "try":
                self.attempt(n, store, values, {tunnel["id"]: value(nid, tunnel["id"]) for tunnel in n.get("tunnels", []) if tunnel["kind"] == "in"})
            else:
                raise AssertionError(t)
        return {pin: value(owner, pin) for (to, pin) in incoming if to == owner} if owner else {}

    def attempt(self, n, store, values, entering):
        """Gestion d'erreur. pending : l'erreur qui reprendra son chemin une fois « Dans tous les cas » exécuté."""
        nid = n["id"]
        body, handler, last = n["frames"]
        outs = [tunnel["id"] for tunnel in n.get("tunnels", []) if tunnel["kind"] == "out"]
        pending = None
        try:
            sinks = self.run(body, store, nid, None, dict(entering))
        except Raised as error:
            if not has_content(handler):
                pending = error                            # cadre vide : l'erreur n'est pas attrapée
                sinks = {}
            else:
                try:
                    sinks = self.run(handler, store, nid, None, dict(entering, code=error.code, message=error.message))
                    if sinks.get("rethrow"):
                        pending = error
                except Raised as other:
                    pending = other                        # une erreur levée en traitant la première
                    sinks = {}
        self.run(last, store, nid, None, dict(entering))   # s'il lève une erreur, c'est elle qui continue
        if pending:
            raise pending
        for tid in outs:
            values[(nid, tid)] = sinks[tid]


def expected(globals_, vis, entree=None, debug=False):
    """Ce que le programme doit écrire, et l'erreur sur laquelle il doit s'arrêter (ou None)."""
    if entree is not None:
        nodes, wires, variables = vis["Main"]
        vis = dict(vis, Main=(nodes, wires, [dict(v, default=entree) if v["id"] == "v3" else v for v in variables]))
    it = Interpreter(globals_, vis, debug)
    try:
        it.call("Main", top=True)
    except Raised as error:
        return it.lines, f"Erreur {error.code} : {error.message} ({error.origin})"
    return it.lines, None


# --- le test --------------------------------------------------------------------------------------

def run_exe(exe, *args):
    r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=30)
    error = r.stderr.strip() or None
    assert r.returncode == (1 if error else 0), (r.returncode, r.stderr)
    return r.stdout.splitlines(), error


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
    """Compile le programme dans les quatre variantes et compare ce qu'il écrit à ce que dit l'interprète."""
    shown = 0
    for debug in (False, True):
        for copies in (False, True):
            exe, d = build(os.path.join(str(root), f"{seed}-{int(debug)}{int(copies)}"), globals_, vis, copies, debug)
            where = f"graine {seed}, debug={debug}, copies={copies} : voir {d}"
            assert run_exe(exe) == lines[(debug, None)], where
            assert run_exe(exe, "--entree=7") == lines[(debug, 7)], where + " (--entree=7)"
            if pedantic and not copies:
                strict(d, *(["-DFL_DEBUG"] if debug else []))
        shown += len(lines[(debug, None)][0])
    return shown


def tally(vis, lines, seen):
    """Ce que le tirage a vraiment produit : structures, cadres vides, bornes câblées, fins sur une erreur."""
    for kind, count in census(vis).items():
        seen[kind] = seen.get(kind, 0) + count

    def walk(nodes):
        for n in nodes:
            if n["type"] in ("err.raise", "err.raise_if"):
                seen[n["type"]] = seen.get(n["type"], 0) + 1
            if "frames" not in n:
                continue
            if n["type"] == "try":
                handler = n["frames"][1]
                wired = {w["to"][1] for f in n["frames"] for w in f["wires"] if w["to"][0] == n["id"]}
                read = {w["from"][1] for f in n["frames"] for w in f["wires"] if w["from"][0] == n["id"]}
                for name, yes in (("try:attrape", has_content(handler)), ("try:cadre vide", not has_content(handler)),
                                  ("try:sans dans tous les cas", not has_content(n["frames"][2])), ("try:relancer", "rethrow" in wired),
                                  ("try:code lu", "code" in read), ("try:tunnel de sortie", "t2" in wired)):
                    seen[name] = seen.get(name, 0) + (1 if yes else 0)
            for f in n["frames"]:
                walk(f["nodes"])

    for nodes, _, _ in vis.values():
        walk(nodes)
    for (debug, entree), (_, error) in lines.items():
        name = "fin:erreur" if error else "fin:normale"
        seen[name] = seen.get(name, 0) + 1


@pytest.mark.parametrize("first", [8000, 9000])
def test_programmes_au_hasard(tmp_path, first):
    shown = 0
    seen = {}
    for k, (seed, globals_, vis, lines) in enumerate(programs(first, 5)):
        shown += check_program(tmp_path, seed, globals_, vis, lines, pedantic=k == 0)
        tally(vis, lines, seen)
    assert shown > 60
    # Chaque lot contient de quoi exercer chaque règle.
    for kind in ("try", "timed", "err.raise_if", "try:attrape", "try:cadre vide", "try:relancer", "try:code lu", "try:tunnel de sortie",
                 "fin:erreur", "fin:normale"):
        assert seen.get(kind, 0) > 0, (kind, seen)


def test_l_interprete_de_reference():
    """L'interprète lui-même, sur des cas écrits à la main."""
    def show(nid, value, x):
        return [node(nid + "c", "const.i32", x, 0, value=value), node(nid, "console.print", x + 20, 0)], [make_wire(1, [nid + "c", "out"], [nid, "x"])]

    def boom(nid, code, x):
        return ([node(nid + "c", "const.i32", x, 0, value=code), node(nid + "m", "const.string", x, 40, value="m" + str(code)), node(nid, "err.raise", x + 20, 0)],
                [make_wire(1, [nid + "c", "out"], [nid, "code"]), make_wire(2, [nid + "m", "out"], [nid, "message"])])

    def both(*parts):
        nodes, wires = [], []
        for part in parts:
            nodes += part[0]
            wires += [dict(w, id=f"w{len(wires) + k + 1}") for k, w in enumerate(part[1])]
        return (nodes, wires)

    def program(handler, last=([], []), after=True):
        tr = struct("n1", "try", 0, 0, 300, 200, frames=[both(show("a", 1, 0), boom("b", 5, 100), show("c", 2, 200)), handler, last])
        nodes, wires = both(([tr], []), show("z", 9, 600)) if after else ([tr], [])
        variables = [{"id": "v3", "name": "entrée", "type": "i32", "scope": "in", "default": 0}, {"id": "v4", "name": "sortie", "type": "i32", "scope": "out", "default": 5}]
        return {"Main": (nodes, wires, variables), "Aide1": ([], [], []), "Aide2": ([], [], [])}

    code = ([node("h", "console.print", 0, 0)], [make_wire(1, ["n1", "code"], ["h", "x"])])
    # Attrapée : l'affichage qui suit l'erreur dans « Essayer » n'a pas lieu ; le diagramme continue.
    assert expected([], program(code, show("f", 7, 0))) == (["1", "5", "7", "9", "sortie = 5"], None)
    # Cadre vide : « Dans tous les cas », puis l'erreur arrête le programme.
    assert expected([], program(([], []), show("f", 7, 0))) == (["1", "7"], "Erreur 5 : m5 (VI « Main », bloc b)")
    # Relancée après avoir été traitée ; puis une erreur levée dans « Dans tous les cas » la remplace.
    again = both(code, ([node("r", "const.bool", 100, 0, value=True)], [make_wire(1, ["r", "out"], ["n1", "rethrow"])]))
    assert expected([], program(again, show("f", 7, 0))) == (["1", "5", "7"], "Erreur 5 : m5 (VI « Main », bloc b)")
    assert expected([], program(again, boom("g", 6, 0))) == (["1", "5"], "Erreur 6 : m6 (VI « Main », bloc g)")
