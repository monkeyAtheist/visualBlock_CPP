"""Déboguer un programme sur ses diagrammes : ce que « Débogage » ajoute au code généré, et ce que l'outil en fait. Le code
garde ses lignes, le programme son comportement ; lancé par l'outil, il s'arrête à un bloc ou à un fil, avance bloc par bloc,
entre dans un sous-VI et en sort, donne la valeur de chaque fil, et laisse les dernières quand il a fini.

Ce que le programme répond, au plus près, est dans tests/test_debogage_transport.py ; ce que l'éditeur en montre, dans
tests/test_ui_debogage.py, qui prend ici ses projets.

    python3 -m pytest tests/test_debogage.py
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import ROOT, Server, ecrit
from test_arrays import strict
from test_bibliotheque import bibliotheque, construit
from test_code import code as code_cpp
from test_core import cli, node, program_output, wire
from test_debogage_transport import Programme
from test_face_avant import projet
from test_ihm import compteur
from test_ihm_transport import Ihm
from test_parallele import carres
from test_structures import struct
from test_time_errors import attempt, boom, frame, say
from test_variables import const, rd, show, var, wr

EXEMPLES = sorted(os.listdir(os.path.join(ROOT, "examples")))

MESURE = {"id": "t1", "kind": "cluster", "name": "Mesure", "fields": [
    {"id": "f1", "name": "tension", "type": "f64", "default": 4.5},
    {"id": "f2", "name": "voie", "type": "string", "default": "U1"},
    {"id": "f3", "name": "relevés", "type": "f64[]", "default": [1, 2.5, 4]}]}

# --- les projets de ces essais ------------------------------------------------------------------------------------------------


def doubler():
    """« Doubler » : x, deux fois."""
    return ([rd("n1", "v1", 40, 60), const("n3", "i32", 2, 40, 140), node("n2", "num.mul", 200, 80), wr("n4", "v2", 340, 80)],
            [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n4", "in"))],
            [var("v1", "x", "i32", "in"), var("v2", "double", "i32", "out")])


def principal():
    """« Main » : trois tours d'une boucle qui appelle « Doubler », affiche et additionne ; une condition sur la somme ; un
    cluster recopié d'une variable à l'autre."""
    boucle = struct("n2", "for", 180, 40, 440, 190, tunnels=[("t1", "shift", 140)], frames=[([
        node("n3", "subvi", 90, 40, vi="Doubler"), node("n4", "num.add", 240, 90), show("n5", 320, 30),
    ], [
        wire(10, ("n2", "i"), ("n3", "v1")), wire(11, ("n3", "v2"), ("n4", "x")), wire(12, ("n2", "t1"), ("n4", "y")),
        wire(13, ("n4", "out"), ("n2", "t1")), wire(14, ("n3", "v2"), ("n5", "x")),
    ])])
    selon = struct("n9", "case", 180, 300, 260, 110, frames=[
        ([const("n10", "string", "grand", 30, 40), show("n11", 150, 40)], [wire(20, ("n10", "out"), ("n11", "x"))]),
        ([const("n12", "string", "petit", 30, 40), show("n13", 150, 40)], [wire(21, ("n12", "out"), ("n13", "x"))]),
    ])
    return ([
        const("n1", "i32", 3, 60, 60), const("n6", "i32", 0, 60, 180), boucle,
        node("n7", "cmp.gt", 700, 170), const("n8", "i32", 5, 600, 260), selon,
        rd("n14", "v1", 520, 320), wr("n15", "v2", 720, 320),
    ], [
        wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n6", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("n7", "x")),
        wire(4, ("n8", "out"), ("n7", "y")), wire(5, ("n7", "out"), ("n9", "sel")), wire(6, ("n14", "out"), ("n15", "in")),
    ], [var("v1", "mesure", "Mesure"), var("v2", "dernière", "Mesure")])


SORTIE = ["0", "2", "4", "grand"]


def banc(root, nom="Banc"):
    """Le projet de ces essais."""
    return projet(root, {"Main": principal(), "Doubler": doubler()}, types=[MESURE], nom=nom)


def sans_fin(root, nom="SansFin", lent=20):
    """Deux tâches qui tournent jusqu'à ce qu'on arrête le programme : l'une, « Rapide », compte vite ; l'autre, sans nom,
    fait un tour toutes les « lent » millisecondes."""
    def compte(nid, ms):
        return struct(nid, "while", 40, 30, 280, 120, frames=[([
            node(nid + "a", "num.inc", 80, 30), const(nid + "b", "i32", ms, 40, 80), node(nid + "c", "time.wait", 160, 70),
            const(nid + "d", "bool", False, 180, 30),
        ], [
            wire(nid + "1", (nid, "i"), (nid + "a", "x")), wire(nid + "2", (nid + "b", "out"), (nid + "c", "ms")), wire(nid + "3", (nid + "d", "out"), (nid, "stop")),
        ])])

    def tache(nid, y, ms, **props):
        return struct(nid, "task", 100, y, 360, 190, frames=[frame([compte(nid + "w", ms)])], **props)
    return projet(root, {"Main": ([tache("n1", 40, 5, name="Rapide"), tache("n2", 280, lent)], [], [])}, nom=nom)


def des_tours(root, nom="Tours"):
    """Trois tours d'une boucle : une condition, dont le cadre Vrai n'affiche le numéro du tour qu'au premier, puis une boucle
    de deux tours, puis un affichage."""
    selon = struct("n5", "case", 180, 30, 220, 110, tunnels=[("t1", "in", 60)], frames=[
        ([show("n6", 120, 50)], [wire(20, ("n5", "t1"), ("n6", "x"))]), ([], []),
    ])
    dedans = struct("n7", "for", 440, 30, 220, 110, frames=[([show("n8", 120, 50)], [wire(30, ("n7", "i"), ("n8", "x"))])])
    boucle = struct("n2", "for", 160, 40, 860, 300, frames=[([
        const("n4", "i32", 1, 40, 80), node("n3", "cmp.lt", 100, 40), selon, const("n10", "i32", 2, 400, 200), dedans, show("n9", 740, 180),
    ], [
        wire(10, ("n2", "i"), ("n3", "x")), wire(11, ("n4", "out"), ("n3", "y")), wire(12, ("n3", "out"), ("n5", "sel")),
        wire(13, ("n2", "i"), ("n5", "t1")), wire(14, ("n10", "out"), ("n7", "n")), wire(15, ("n2", "i"), ("n9", "x")),
    ])])
    return projet(root, {"Main": ([const("n1", "i32", 3, 40, 60), boucle], [wire(1, ("n1", "out"), ("n2", "n"))], [])}, nom=nom)


def deux_appels(root, nom="DeuxAppels"):
    """Deux tâches appellent le même VI en même temps : « Patienter » attend trois secondes dans l'une, « Lente », le dixième de
    ce temps dans l'autre, sans nom, puis affiche combien. « Jamais » n'est appelé par personne."""
    patienter = ([rd("n1", "v1", 40, 60), node("n2", "time.wait", 200, 40), show("n3", 380, 180)],
                 [wire(1, ("n1", "out"), ("n2", "ms")), wire(2, ("n1", "out"), ("n3", "x"))], [var("v1", "ms", "i32", "in")])

    def tache(nid, y, ms, **props):
        return struct(nid, "task", 100, y, 300, 150, frames=[([
            const(nid + "a", "i32", ms, 40, 50), node(nid + "b", "subvi", 140, 50, vi="Patienter"),
        ], [wire(nid + "1", (nid + "a", "out"), (nid + "b", "v1"))])], **props)
    return projet(root, {"Main": ([tache("n1", 40, 3000, name="Lente"), tache("n2", 240, 300)], [], []), "Patienter": patienter, "Jamais": doubler()}, nom=nom)


def des_cadres(root, nom="Cadres"):
    """Un tableau de trente nombres recopié ; une condition, dont le cadre Vrai affiche ce qui y entre par un tunnel."""
    selon = struct("n5", "case", 300, 200, 260, 120, tunnels=[("t1", "in", 60)], frames=[
        ([show("n6", 140, 50)], [wire(20, ("n5", "t1"), ("n6", "x"))]), ([], []),
    ])
    return projet(root, {"Main": ([
        rd("n1", "v1", 40, 60), wr("n2", "v2", 300, 60), const("n3", "bool", True, 40, 160), const("n4", "i32", 7, 40, 260), selon,
    ], [
        wire(1, ("n1", "out"), ("n2", "in")), wire(2, ("n3", "out"), ("n5", "sel")), wire(3, ("n4", "out"), ("n5", "t1")),
    ], [{**var("v1", "mesures", "i32[]"), "default": list(range(30))}, var("v2", "copie", "i32[]")])}, nom=nom)


def des_carres(root, nom="Carres", **options):
    """Une boucle parallèle : chaque tour attend un peu, puis rend le carré de son numéro, et s'il dépasse 3."""
    return projet(root, {"Main": carres(**options)}, nom=nom)


def une_attente(root, nom="Attente"):
    """Un bloc qui dure : cinq secondes d'attente, puis un nombre affiché."""
    return projet(root, {"Main": ([const("n1", "i32", 5000, 40, 60), node("n2", "time.wait", 200, 40), show("n3", 380, 180)],
                                  [wire(1, ("n1", "out"), ("n2", "ms")), wire(2, ("n1", "out"), ("n3", "x"))], [])}, nom=nom)


def en_panne(root, nom="Panne"):
    """Un sous-VI lève une erreur que rien ne rattrape, après en avoir levé une que sa gestion d'erreur rattrape."""
    noeuds, fils = boom(5, 7, "capteur muet", 60, 200)
    rattrapee = attempt("n1", 40, 20, 320, 150, frame(*boom(2, 3, "sans gravité", 40, 30)), frame(*say(20, "rattrapée", 40, 30)))
    return projet(root, {"Main": ([node("n1", "subvi", 100, 60, vi="Mesurer")], [], []), "Mesurer": ([rattrapee, *noeuds], fils, [])}, nom=nom)


# --- ce que voit l'éditeur ---------------------------------------------------------------------------------------------------

class Debogueur:
    """Ce que fait l'éditeur d'un programme : le lancer, suivre son état, lui parler."""

    def __init__(self, srv, projet):
        self.srv = srv
        self.projet = projet
        self.vu = ""

    def appelle(self, methode, chemin, corps=None):
        code, res = self.srv.request(methode, chemin, corps)
        assert code == 200, (chemin, code, res)
        return res

    def reperes(self, arrets=(), sondes=()):
        return self.appelle("POST", "/api/debug/marks", {"project": self.projet, "breaks": list(arrets), "probes": list(sondes)})

    def lance(self, vi=None, **options):
        chemin = "/api/face/run" if vi else "/api/build"
        res = self.appelle("POST", chemin, {"project": self.projet, "run": True, "debug": True, **({"vi": vi} if vi else {}), **options})
        assert res["ok"], res
        return res

    def attend(self, voulu, delai=60):
        limite = time.time() + delai
        st = None
        while time.time() < limite:
            st = self.appelle("GET", "/api/debug/state?since=" + self.vu)
            if st.get("none"):
                raise AssertionError("rien n'est débogué")
            if st.get("waiting"):
                continue
            self.vu = st.get("seen", self.vu)
            if st["state"] == voulu or st.get("over"):
                assert st["state"] == voulu, st
                return st
        raise AssertionError(f"jamais « {voulu} » : {st}")

    def ou(self, st=None):
        """Où le programme attend : [(VI, bloc ou fil), …], l'appelant d'abord. st : l'état, s'il est déjà lu ; le relire
        attendrait qu'il change."""
        st = st or self.attend("paused")
        fil = next(t for t in st["threads"] if t["id"] == st["thread"])
        return [(c["vi"], c.get("wire") or c["node"]) for c in fil["calls"]]

    def fais(self, quoi, **plus):
        return self.appelle("POST", "/api/debug/do", {"what": quoi, **plus})

    def pas(self, quoi):
        assert self.fais(quoi)["ok"]
        return self.ou()

    def valeur(self, vi, fil, **ou):
        res = self.appelle("POST", "/api/debug/value", {"vi": vi, "wire": fil, **ou})
        assert res["ok"], res
        return res["got"]


@pytest.fixture()
def outil(tmp_path):
    with Server(workspace=str(tmp_path / "ws")) as srv:
        yield srv
        srv.post("/api/job/stop", {})


# --- le code généré ------------------------------------------------------------------------------------------------------------

def generes(d, *options):
    """Les fichiers générés d'un projet, une fois « gen » passé ; None si l'outil refuse."""
    shutil.rmtree(os.path.join(d, "build"), ignore_errors=True)
    code, out = cli("gen", d, *options)
    if code:
        return out
    dossier = os.path.join(d, "build", "gen")
    fichiers = {}
    for nom in sorted(os.listdir(dossier)):
        with open(os.path.join(dossier, nom), encoding="utf-8") as f:
            fichiers[nom] = f.read()
    return fichiers


EN_PLUS = {"fl_debug.h", "debug_transport.cpp", "fl_link.h", "link_transport.h", "link_transport.cpp"}
APRES_LES_TYPES = "\n// Le débogage : ce que montre un fil"      # fl_types.h, fl_types.cpp : après leur code, de quoi écrire un cluster


def ecarts(d, *options):
    """Ce qui distingue le code de « Débogage » du code sans : rien, sinon ce qui est écrit devant une ligne."""
    sans, avec = generes(d, *options), generes(d, "--debug", *options)
    if isinstance(sans, str):
        assert options, sans            # le projet se génère ; un VI ne s'exécute pas toujours seul
        assert isinstance(avec, str)
        return []
    trouve = [f"{nom} : en plus" for nom in set(avec) - set(sans) - EN_PLUS] + [f"{nom} : en moins" for nom in set(sans) - set(avec)]
    for nom, texte in sans.items():
        if nom == "CMakeLists.txt" or nom.startswith("bib_"):     # l'un nomme les fichiers en plus, l'autre dit comment se lier
            continue
        a, b = texte.rstrip("\n").split("\n"), avec.get(nom, "").split(APRES_LES_TYPES)[0].rstrip("\n").split("\n")
        if len(a) != len(b):
            trouve.append(f"{nom} : {len(a)} lignes, {len(b)} avec « Débogage »")
        trouve += [f"{nom}:{k + 1}\n  sans {x}\n  avec {y}" for k, (x, y) in enumerate(zip(a, b)) if not y.endswith(x.strip())][:3]
    return trouve


def test_le_code_garde_ses_lignes(tmp_path):
    """Sur chaque exemple, le programme et chaque VI exécuté seul : « Débogage » n'ajoute ni ne retire une ligne aux sources
    des VI, il écrit devant elles. L'onglet « Code C++ », une erreur du compilateur, gdb montrent donc la même ligne."""
    def un(nom):
        d = str(tmp_path / nom)
        shutil.copytree(os.path.join(ROOT, "examples", nom), d, ignore=shutil.ignore_patterns("build"))
        vis = [f[:-len(".vi.json")] for f in sorted(os.listdir(d)) if f.endswith(".vi.json")]
        return [f"{nom}, {vi or 'le programme'} : {e}" for vi in [None, *vis] for e in ecarts(d, *(["--face", vi] if vi else []))]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        trouve = [e for liste in pool.map(un, EXEMPLES) for e in liste]
    assert not trouve, "\n".join(trouve[:20])


def les_fils(graphe, structure=None):
    """Les fils d'un diagramme et de ses cadres, chacun nommé par la broche d'où il part : « n4.out », « n5:i » vue de dedans."""
    noms = {(":" if bloc == structure else ".").join((bloc, broche)) for bloc, broche in (fil["from"] for fil in graphe["wires"])}
    return noms.union(*(les_fils(cadre, bloc["id"]) for bloc in graphe["nodes"] for cadre in bloc.get("frames", [])))


def test_chaque_fil_est_suivi(tmp_path):
    """Dans les exemples et les projets d'ici, le code de chaque VI garde la valeur de chaque fil de son diagramme, et de rien
    d'autre : une broche sans fil n'a personne pour la lire."""
    for exemple in EXEMPLES:
        shutil.copytree(os.path.join(ROOT, "examples", exemple), tmp_path / exemple, ignore=shutil.ignore_patterns("build"))
    ici = [os.path.basename(faire(tmp_path)) for faire in (banc, des_tours, des_cadres, des_carres, sans_fin)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        codes = dict(zip(EXEMPLES + ici, pool.map(lambda nom: generes(str(tmp_path / nom), "--debug"), EXEMPLES + ici)))
    compares = 0
    for nom, fichiers in codes.items():
        suivis = {}                           # un VI que le programme n'appelle pas n'y est pas ; un VI générique, une fois par type
        for texte in (fichiers[fichier] for fichier in fichiers if fichier != "fl_debug.h"):
            for vi, fils in re.findall(r'fl::dbg::unit\("([^"]*)", \{[^}]*\}, \{([^}]*)\}\)', texte):
                suivis.setdefault(vi, set()).update(re.findall('"([^"]+)"', fils))
        for vi, fils in suivis.items():
            dossier = tmp_path.joinpath(nom, *(["classes", vi.split(":")[0]] if ":" in vi else []))
            with open(dossier / (vi.split(":")[-1] + ".vi.json"), encoding="utf-8") as f:
                assert fils == les_fils(json.load(f)["diagram"]), (nom, vi)
            compares += len(fils)
    assert compares > 1500


def test_une_expression_sur_deux_lignes(tmp_path):
    """Un bloc du projet peut donner sa valeur sur deux lignes : le débogage ne la suit pas, et le code garde les siennes."""
    d = projet(tmp_path, {"Main": ([node("n1", "perso.somme", 40, 60), show("n2", 240, 60)], [wire(1, ("n1", "out"), ("n2", "x"))], [])}, nom="Perso")
    os.makedirs(os.path.join(d, "blocs"))
    ecrit(os.path.join(d, "blocs", "perso.blocks.json"), {"blocks": [
        {"id": "perso.somme", "name": "Somme", "category": "Perso", "inline": True, "expr": "(1 +\n        2)", "outputs": [{"id": "out", "name": "somme", "type": "i32"}]}]})
    assert ecarts(d) == []
    code, out = cli("run", d, "--debug")
    assert code == 0 and program_output(out) == ["3"], out


@pytest.mark.parametrize("faire", [banc, sans_fin, en_panne], ids=lambda f: f.__name__)
def test_sans_avertissement(tmp_path, faire):
    """Le code de « Débogage » se compile sans un avertissement, par g++ et clang++, et derrière les macros de Windows ;
    resources/debug_transport.cpp, qu'il emporte, l'est dans tests/test_debogage_transport.py."""
    d = faire(tmp_path)
    code, out = cli("gen", d, "--debug")
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    with open(os.path.join(gen, "vi_Main.cpp"), encoding="utf-8") as f:
        assert "dbg.at(" in f.read()
    strict(d, "-DFL_DEBUG", only={nom for nom in os.listdir(gen) if nom.startswith(("vi_", "main", "fl_types"))})


@pytest.mark.parametrize("exemple", ["DemoSequence", "DemoParallele", "DemoTaches", "DemoGenerique", "DemoClasses"])
def test_le_programme_fait_la_meme_chose(tmp_path, exemple):
    """Compilé avec « Débogage », un exemple écrit les mêmes lignes : un cadre sous #if, une boucle parallèle, des tâches, un VI
    générique, une classe. « DemoSequence » en a une de plus, celle qu'il n'écrit qu'avec « Débogage »."""
    d = str(tmp_path / exemple)
    shutil.copytree(os.path.join(ROOT, "examples", exemple), d, ignore=shutil.ignore_patterns("build"))
    lignes = []
    for options in ([], ["--debug"]):
        code, out = cli("run", d, *options)
        assert code == 0, out
        lignes.append([ligne for ligne in program_output(out) if "(ms)" not in ligne])       # une durée change d'une fois à l'autre
    if exemple == "DemoSequence":
        lignes[1].remove("Relevé (V) : 5.1")
    assert lignes[0] == lignes[1] and len(lignes[0]) >= 2


def test_lance_a_la_main(tmp_path):
    """Compilé avec « Débogage » et lancé hors de l'outil, le programme fait ce qu'il faisait : ni serveur, ni fichier."""
    d = banc(tmp_path)
    code, out = cli("run", d, "--debug")
    assert code == 0, out
    assert program_output(out) == SORTIE
    assert not os.path.exists(os.path.join(d, "build", "debug"))
    assert cli("run", d)[0] == 0
    assert "fl_debug.h" not in os.listdir(os.path.join(d, "build", "gen"))


def test_cmake(tmp_path):
    """Le CMakeLists.txt généré avec « Débogage » donne le même programme, sans Filaire."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    d = banc(tmp_path)
    assert cli("gen", d, "--debug")[0] == 0
    fait = str(tmp_path / "fait")
    for commande in (["cmake", "-S", os.path.join(d, "build", "gen"), "-B", fait], ["cmake", "--build", fait, "-j2"]):
        r = subprocess.run(commande, capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
    assert subprocess.run([os.path.join(fait, "Banc")], capture_output=True, text=True, timeout=30).stdout.split() == SORTIE


APPEL = """
#include <stdio.h>
#include "Lib.h"
int main(void)
{
    int32_t y = 0;
    for (int k = 1; k <= 3; ++k) {
        if (Lib_Doubler(k, &y) != 0) return 1;
        printf("%d\\n", (int)y);
        fflush(stdout);
    }
    return 0;
}
"""


@pytest.mark.parametrize("sortie", ["dll", "lib"])
def test_dans_une_bibliotheque(tmp_path, sortie):
    """Une bibliothèque compilée avec « Débogage », appelée par un programme en C : à la main, elle répond comme avant ; le
    programme lancé comme l'outil lance le sien, il s'arrête dans le VI, dont on lit les fils."""
    d = bibliotheque(tmp_path, {"Doubler": doubler()}, ["Doubler"], sortie=sortie)
    construit(d, "--debug")
    bin_ = os.path.join(d, "build", "bin")
    ecrit(str(tmp_path / "appel.c"), APPEL)
    lien = ["-L", bin_, "-lLib", "-Wl,-rpath," + bin_] if sortie == "dll" else [os.path.join(bin_, "libLib.a"), "-pthread", "-ldl", "-lstdc++", "-lm"]
    exe = str(tmp_path / "appel")
    r = subprocess.run(["gcc", str(tmp_path / "appel.c"), "-I", bin_, *lien, "-o", exe], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert subprocess.run([exe], capture_output=True, text=True, timeout=30).stdout.split() == ["2", "4", "6"]
    p = Programme(exe, tmp_path / "suivi", marques=[("B", "Doubler", "n4")])
    try:
        assert p.ou() == [("Doubler", "n4")]
        assert p.fais("continue") == {"ok": True}
        assert p.ou() == [("Doubler", "n4")]
        assert p.valeur("Doubler", "n2.out")["got"]["v"] == 4
        p.marque([])
        assert p.fais("continue") == {"ok": True}
        code, fin = p.fin()
        assert code == 0 and p.dit() == ["2", "4", "6"] and fin["vis"]["Doubler"]["n2.out"]["v"] == 6
    finally:
        p.ferme()


# --- s'arrêter, avancer, lire ------------------------------------------------------------------------------------------------------

def test_s_arreter_avancer_lire(outil):
    """Un point d'arrêt dans la boucle, une sonde ; entrer dans le sous-VI, en sortir ; la valeur des fils, à chaque tour ;
    puis le programme va au bout, et ses dernières valeurs restent."""
    banc(outil.workspace)
    dbg = Debogueur(outil, "Banc")
    dbg.reperes([{"vi": "Main", "node": "n4"}], [{"vi": "Main", "wire": "n4.out"}, {"vi": "Doubler", "wire": "n2.out"}])
    dbg.lance()
    assert dbg.ou() == [("Main", "n4")]
    st = dbg.appelle("GET", "/api/debug/state?since=")
    assert (st["project"], st["why"], st["threads"][0]["calls"][0]["turns"]) == ("Banc", "break", {"": 1, "n2": 2})
    # Ce qui est passé au premier tour : l'indice, le résultat du sous-VI, le registre. L'addition n'est pas faite.
    assert [dbg.valeur("Main", w).get("v") for w in ("n2:i", "n3.v2", "n2:t1", "n4.out")] == [0, 0, 0, None]
    assert dbg.fais("continue")["ok"]
    assert dbg.ou() == [("Main", "n4")]
    assert [dbg.valeur("Main", w)["v"] for w in ("n2:i", "n3.v2", "n2:t1", "n4.out")] == [1, 2, 0, 0]
    assert dbg.valeur("Main", "n4.out") == {"n": 1, "turn": 2, "v": 0}
    # Bloc par bloc : l'affichage, puis le sous-VI du tour suivant, où l'on entre. Lire une variable n'est pas un pas.
    assert dbg.pas("over") == [("Main", "n5")]
    assert dbg.pas("over") == [("Main", "n3")]
    assert dbg.pas("into") == [("Main", "n3"), ("Doubler", "n2")]
    assert dbg.valeur("Doubler", "n1.out")["v"] == 2
    assert dbg.pas("over") == [("Main", "n3"), ("Doubler", "n4")]
    assert dbg.valeur("Doubler", "n2.out")["v"] == 4
    assert dbg.pas("out") == [("Main", "n4")]
    st = dbg.appelle("GET", "/api/debug/state?since=")
    assert [(p["vi"], p["wire"], p["got"].get("v")) for p in st["probes"]] == [("Main", "n4.out", 2), ("Doubler", "n2.out", 4)]
    # Sans point d'arrêt, il va au bout.
    dbg.reperes()
    assert dbg.fais("continue")["ok"]
    fin = dbg.attend("done")
    etat, sortie = outil.wait_job()
    assert etat["exitCode"] == 0 and "".join(e["t"] for e in sortie if e["k"] == "out").split() == SORTIE
    assert fin["over"] and (fin["vis"]["Main"]["n4.out"]["n"], fin["vis"]["Main"]["n4.out"]["v"]) == (3, 6)
    assert fin["vis"]["Main"]["n14.out"]["v"] == {"f1": 4.5, "f2": "U1", "f3": [1, 2.5, 4]}
    assert dbg.fais("continue")["idle"]           # il n'y a plus rien à conduire, et ce n'est pas une erreur


def test_un_fil_un_bloc_muet_une_pause(outil):
    """Un point d'arrêt sur un fil s'arrête quand il vient de recevoir sa valeur. Muet, il laisse passer. « pause », à la
    compilation, arrête le programme à son premier bloc."""
    banc(outil.workspace)
    dbg = Debogueur(outil, "Banc")
    dbg.reperes([{"vi": "Main", "wire": "n4.out"}, {"vi": "Doubler", "node": "n2", "off": True}])
    dbg.lance(pause=True)
    st = dbg.attend("paused")
    assert (st["why"], [c["vi"] for c in st["threads"][0]["calls"]]) == ("pause", ["Main"])
    premier = st["threads"][0]["calls"][0]["node"]
    assert premier in ("n2", "n14", "n15"), premier       # une constante ne s'exécute pas
    vus = []
    for _ in range(3):
        assert dbg.fais("continue")["ok"]
        assert dbg.ou() == [("Main", "n4.out")]
        vus.append(dbg.valeur("Main", "n4.out")["v"])
    assert vus == [0, 2, 6]
    assert dbg.fais("continue")["ok"]
    dbg.attend("done")


def test_une_constante_n_est_pas_un_pas(outil):
    """Un tableau écrit sur le diagramme a sa ligne de code ; le programme ne s'y arrête pas pour autant, et sa valeur se lit."""
    projet(outil.workspace, {"Main": ([const("n1", "i32_array", [1, 2, 3], 40, 60), wr("n2", "v1", 240, 60)], [wire(1, ("n1", "out"), ("n2", "in"))],
                                      [var("v1", "copie", "i32[]")])}, nom="Tableau")
    dbg = Debogueur(outil, "Tableau")
    dbg.lance(pause=True)
    assert dbg.ou() == [("Main", "n2")]
    assert dbg.valeur("Main", "n1.out")["v"] == [1, 2, 3]
    assert dbg.fais("continue")["ok"]
    dbg.attend("done")


def test_les_reperes(outil):
    """Gardés d'une ouverture à l'autre dans build/debug/reperes.json, remis en forme ; un VI renommé garde les siens, un VI
    supprimé les emporte ; un projet inconnu est refusé."""
    d = banc(outil.workspace)
    dbg = Debogueur(outil, "Banc")
    chemin = os.path.join(d, "build", "debug", "reperes.json")
    assert dbg.appelle("GET", "/api/debug/marks?project=Banc") == {"breaks": [], "probes": []}
    assert not os.path.exists(chemin)
    arret, fil, sonde = {"vi": "Main", "node": "n4", "label": "x + y"}, {"vi": "Doubler", "wire": "n2.out", "off": True}, {"vi": "Main", "wire": "n2:i"}
    assert dbg.reperes([{**arret, "label": "x" * 500}], []) == {"breaks": [{"vi": "Main", "node": "n4"}], "probes": []}, "un nom démesuré n'est pas gardé"
    assert dbg.reperes([{"vi": "Main\tn5", "node": "n4"}, {"vi": "Main", "node": "n4\nB\tMain\tn5"}], []) == {"breaks": [], "probes": []}, "un nom tient sur une ligne"
    assert dbg.reperes([arret, fil, arret, {"vi": "Main"}, "n5"], [sonde, {"vi": "Main", "node": "n4"}]) == {"breaks": [arret, fil], "probes": [sonde]}
    with open(chemin, encoding="utf-8") as f:
        assert json.load(f) == {"breaks": [arret, fil], "probes": [sonde]}
    assert outil.post("/api/vi/rename", {"project": "Banc", "vi": "Doubler", "newName": "Deux fois"})[0] == 200
    assert dbg.appelle("GET", "/api/debug/marks?project=Banc")["breaks"] == [arret, {**fil, "vi": "Deux fois"}]
    assert outil.post("/api/vi/delete", {"project": "Banc", "vi": "Deux fois"})[0] == 200
    assert dbg.appelle("GET", "/api/debug/marks?project=Banc") == {"breaks": [arret], "probes": [sonde]}
    assert outil.get("/api/debug/marks?project=Absent")[0] == 404
    assert outil.post("/api/debug/marks", {"project": "Absent", "breaks": [], "probes": []})[0] == 404


def test_les_reperes_d_une_classe(outil):
    """Ceux des membres d'une classe suivent la classe que l'on renomme, et ceux d'une méthode le nom qu'elle prend dans chaque
    classe qui la redéfinit. Un projet sans repère n'a pas de fichier pour cela."""
    d = os.path.join(outil.workspace, "DemoHeritage")
    dbg = Debogueur(outil, "DemoHeritage")
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        types = json.load(f)["types"]

    def renomme(ancien, neuf):
        for t in types:
            t["name"] = neuf if t["name"] == ancien else t["name"]
            t["base"] = neuf if t.get("base") == ancien else t.get("base")
        code, res = outil.post("/api/project/types", {"project": "DemoHeritage", "types": [{k: v for k, v in t.items() if v is not None} for t in types]})
        assert code == 200, res
    renomme("Thermocouple", "Sonde")
    assert not os.path.exists(os.path.join(d, "build", "debug", "reperes.json"))
    dbg.reperes([{"vi": "Instrument:mesurer", "node": "n1"}, {"vi": "Sonde:mesurer", "node": "n2"}, {"vi": "Main", "node": "n3"}],
                [{"vi": "Voltmètre:mesurer", "wire": "n1.out"}, {"vi": "Voltmètre:décrire", "wire": "n1.out"}])
    renomme("Voltmètre", "Multimètre")
    code, res = outil.post("/api/vi/rename", {"project": "DemoHeritage", "vi": "Instrument:mesurer", "newName": "Instrument:lire"})
    assert code == 200, res
    vus = dbg.appelle("GET", "/api/debug/marks?project=DemoHeritage")
    assert [m["vi"] for m in vus["breaks"]] == ["Instrument:lire", "Sonde:lire", "Main"]
    assert [m["vi"] for m in vus["probes"]] == ["Multimètre:lire", "Multimètre:décrire"]


def test_sans_debogage_rien_a_suivre(outil):
    """Compilé sans « Débogage », le programme n'a pas de quoi s'arrêter : l'outil le dit, et le pas à pas ne fait rien."""
    banc(outil.workspace)
    dbg = Debogueur(outil, "Banc")
    dbg.reperes([{"vi": "Main", "node": "n4"}])
    dbg.lance(debug=False)
    assert dbg.appelle("GET", "/api/debug/state?since=") == {"none": True}
    assert dbg.fais("continue")["idle"]
    etat, sortie = outil.wait_job()
    assert etat["exitCode"] == 0 and "".join(e["t"] for e in sortie if e["k"] == "out").split() == SORTIE


def test_poser_en_route_arreter(outil):
    """Le programme tourne : un point d'arrêt posé alors l'arrête, sans recompiler ; tous ses fils d'exécution attendent.
    « Arrêter » le termine, et les dernières valeurs restent."""
    sans_fin(outil.workspace)
    dbg = Debogueur(outil, "SansFin")
    dbg.lance()
    dbg.attend("running")
    dbg.reperes([{"vi": "Main", "node": "n2wa"}])
    st = dbg.attend("paused")
    assert len(st["threads"]) >= 2 and st["why"] == "break"
    assert dbg.ou(st)[-1] == ("Main", "n2wa")
    # L'autre tâche finit d'abord le bloc où elle est, une attente de quelques millisecondes ; le fil principal, lui, reste
    # dans le sien : il attend les tâches.
    while not all(t["stopped"] for t in st["threads"] if t.get("from")):
        st = dbg.attend("paused")
    compte = dbg.valeur("Main", "n1w:i")
    time.sleep(0.2)
    assert compte["n"] >= 1 and dbg.valeur("Main", "n1w:i") == compte        # l'autre tâche aussi est arrêtée
    dbg.reperes()
    assert dbg.fais("continue")["ok"]
    dbg.attend("running")
    assert outil.post("/api/job/stop", {})[0] == 200
    fin = dbg.attend("done")
    assert fin["over"] and fin["vis"]["Main"]["n1w:i"]["v"] >= compte["v"]


@pytest.mark.parametrize("pause", [False, True])
def test_poser_pendant_la_compilation(outil, pause):
    """Un point d'arrêt posé pendant que le programme se compile vaut pour ce programme-là, qui le trouve en partant ; il
    s'arrête toujours à son premier bloc si on le lui a demandé."""
    d = banc(outil.workspace)
    dossier = os.path.join(d, "build", "debug", "Banc")
    dbg = Debogueur(outil, "Banc")
    dbg.lance(pause=pause)
    dbg.reperes([{"vi": "Main", "node": "n9"}])
    assert not os.path.exists(os.path.join(dossier, "port")), "le programme est déjà parti : l'essai ne montre rien"
    if pause:
        st = dbg.attend("paused")
        assert st["why"] == "pause" and dbg.ou(st) == [("Main", "n2")]      # une constante n'est pas un pas
        assert dbg.fais("continue")["ok"]
    assert dbg.ou() == [("Main", "n9")]


def test_poser_pendant_qu_il_demarre(outil):
    """Il a lu ses points d'arrêt et n'a pas encore dit son port : ceux que l'on pose alors lui arrivent dès qu'il répond."""
    d = sans_fin(outil.workspace)
    port, cache = os.path.join(d, "build", "debug", "SansFin", "port"), os.path.join(d, "port.retenu")
    dbg = Debogueur(outil, "SansFin")
    dbg.lance()
    limite = time.time() + 60
    while not os.path.exists(port) and time.time() < limite:
        time.sleep(0.01)
    os.replace(port, cache)                                       # l'outil n'a encore rien demandé : il ne l'a pas lu
    dbg.reperes([{"vi": "Main", "node": "n1wa"}])
    assert dbg.appelle("GET", "/api/debug/state?since=")["waiting"]
    dbg.reperes([{"vi": "Main", "node": "n2wa"}])
    os.replace(cache, port)
    assert dbg.ou()[-1] == ("Main", "n2wa")                       # le dernier posé, et lui seul


def test_le_meme_vi_dans_deux_taches(outil):
    """Deux tâches sont dans le même VI, l'une arrêtée, l'autre encore dans son attente : chacune a sa valeur."""
    deux_appels(outil.workspace)
    dbg = Debogueur(outil, "DeuxAppels")
    dbg.reperes([{"vi": "Patienter", "node": "n3"}])
    dbg.lance()
    st = dbg.attend("paused")
    lus = {t["stopped"]: dbg.valeur("Patienter", "n1.out", thread=t["id"], level=1)["v"] for t in st["threads"] if "from" in t}
    assert lus == {True: 300, False: 3000}


def test_une_boucle_parallele(outil):
    """Chaque tour d'une boucle parallèle a son fil d'exécution, l'un d'eux celui du programme : l'état les donne tous, et la
    valeur d'un fil du diagramme y est celle de son tour."""
    des_carres(outil.workspace, ms=300)
    dbg = Debogueur(outil, "Carres")
    dbg.reperes([{"vi": "Main", "node": "m1"}])
    dbg.lance()
    st, limite = dbg.attend("paused"), time.time() + 20
    while sum(t["stopped"] for t in st["threads"]) < 8 and time.time() < limite:
        st = dbg.attend("paused")                         # les autres tours finissent leur attente
    tours = [t for t in st["threads"] if t["stopped"]]
    assert len(tours) == 8, st
    assert all([c["node"] for c in t["calls"]] == ["m1"] for t in tours)
    lances = {t["id"]: t["from"] for t in tours if "from" in t}
    assert [(f["vi"], f["node"]) for f in lances.values()] == [("Main", "f1")] * 7
    lus = {t["id"]: dbg.valeur("Main", "f1:i", thread=t["id"], level=0)["v"] for t in tours}
    assert sorted(lus.values()) == list(range(8))
    assert {k: f["i"]["v"] for k, f in lances.items()} == {k: v for k, v in lus.items() if k in lances}
    dbg.reperes()
    assert dbg.fais("continue")["ok"]
    assert dbg.attend("done")["vis"]["Main"]["s1.out"]["v"] == 140


def test_une_erreur_que_rien_n_attrape(outil):
    """Le programme finit sur une erreur : le bloc d'où elle part est dit ; celle qu'une gestion d'erreur attrape ne l'est
    pas."""
    en_panne(outil.workspace)
    dbg = Debogueur(outil, "Panne")
    dbg.lance()
    fin = dbg.attend("done")
    assert fin["error"] == {"vi": "Mesurer", "node": "n7"}
    assert outil.wait_job()[0]["exitCode"] != 0


@pytest.mark.parametrize("sorte", ["exe", "dll"])
def test_un_vi_lance_seul(outil, sorte):
    """« Exécuter ce VI », depuis sa face-avant : le même débogage, sur ses diagrammes à lui. D'une DLL, dont Filaire ne lance
    pas le programme qui la charge, c'est ainsi que ses VI se déboguent."""
    manifeste = os.path.join(banc(outil.workspace), "project.json")
    with open(manifeste, encoding="utf-8") as f:
        ecrit(manifeste, {**json.load(f), "type": sorte})
    dbg = Debogueur(outil, "Banc")
    dbg.reperes([{"vi": "Doubler", "node": "n4"}])
    dbg.lance(vi="Doubler", values={"v1": 21})
    assert dbg.ou() == [("Doubler", "n4")]
    assert dbg.valeur("Doubler", "n2.out")["v"] == 42
    assert dbg.fais("continue")["ok"]
    assert dbg.attend("done")["vis"]["Doubler"]["n1.out"]["v"] == 21


class Page(Ihm):
    """La page d'un programme à IHM que l'outil a lancé : il écrit son adresse dans la console."""

    def __init__(self, srv, delai=60):
        self.version, self.valeurs, self.fini, self.code, self.dernier, self.page = 0, {}, False, None, {}, "p1"
        limite = time.time() + delai
        while time.time() < limite:
            dit = "".join(e["t"] for e in srv.get("/api/job?since=0")[1]["entries"])
            if "IHM : http://" in dit:
                self.adresse(dit.split("IHM : ")[1].split()[0])
                assert self.bonjour() == (200, {"ok": True})
                return
            time.sleep(0.05)
        raise AssertionError(dit)


def test_un_programme_a_fenetre(tmp_path, monkeypatch):
    """Un programme à IHM : arrêté à un point d'arrêt, sa fenêtre répond toujours, et ses valeurs ne bougent plus ; ce que
    l'on y règle compte dès qu'il repart. La fenêtre fermée pendant une pause : le programme finit, ses valeurs restent."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")
    monkeypatch.setenv("FILAIRE_IHM_GRACE_MS", "200")
    monkeypatch.setenv("FILAIRE_IHM_STOP_MS", "300")
    with Server(workspace=str(tmp_path / "ws")) as srv:
        compteur(srv.workspace)
        dbg = Debogueur(srv, "Compteur")
        dbg.lance()
        page = Page(srv)
        page.attend(lambda i: i.valeurs.get("tours", 0) >= 3)
        dbg.reperes([{"vi": "Main", "node": "ad"}])
        assert dbg.ou() == [("Main", "ad")]
        page.etat(0)
        avant = dict(page.valeurs)
        assert page.regle("gain", 10)[1]["ok"]
        time.sleep(0.2)
        page.etat(0)
        assert (page.valeurs["tours"], page.valeurs["produit"]) == (avant["tours"], avant["produit"]) and page.valeurs["gain"] == 10
        assert dbg.fais("continue")["ok"] and dbg.ou() == [("Main", "ad")]
        assert dbg.valeur("Main", "g.out")["v"] == 10 and dbg.valeur("Main", "mu.out")["v"] == 10 * dbg.valeur("Main", "L:i")["v"]
        dbg.reperes()
        assert dbg.fais("continue")["ok"]
        page.attend(lambda i: i.valeurs["tours"] >= avant["tours"] + 5)
        assert page.regle("arreter", True)[1]["ok"]
        page.attend(lambda i: i.fini)
        assert page.au_revoir() == (200, {"ok": True})
        fin = dbg.attend("done")
        assert srv.wait_job()[0]["exitCode"] == 0 and fin["vis"]["Main"]["ou.out"]["v"] is True
        # La fenêtre fermée pendant qu'il est arrêté : il ne finira pas son diagramme.
        dbg.reperes([{"vi": "Main", "node": "ad"}])
        dbg.lance()
        page = Page(srv)
        assert dbg.ou() == [("Main", "ad")]
        tour = dbg.valeur("Main", "L:i")
        assert page.au_revoir() == (200, {"ok": True})
        fin = dbg.attend("done")
        assert fin["over"] and fin["vis"]["Main"]["L:i"] == tour


def tue(outil, nom):
    """Le programme meurt d'un coup, sans rien dire."""
    exe = os.path.realpath(os.path.join(outil.workspace, nom, "build", "bin", nom))
    [pid] = [int(p) for p in os.listdir("/proc") if p.isdigit() and os.path.realpath(f"/proc/{p}/exe") == exe]
    os.kill(pid, 9)


def test_tue_apres_une_pause(outil):
    """Il meurt après être reparti : ses valeurs à l'arrêt ne sont plus les dernières, on ne les donne pas pour telles."""
    sans_fin(outil.workspace)
    dbg = Debogueur(outil, "SansFin")
    dbg.reperes([{"vi": "Main", "node": "n1wa"}])
    dbg.lance()
    dbg.attend("paused")
    dbg.reperes()
    assert dbg.fais("continue")["ok"]
    dbg.attend("running")
    tue(outil, "SansFin")
    assert "vis" not in dbg.attend("done")


def test_tue_pendant_une_pause(outil):
    """Il meurt sans rien dire pendant qu'il est arrêté : ses valeurs à ce moment-là restent. Relancé, elles s'oublient."""
    banc(outil.workspace)
    dbg = Debogueur(outil, "Banc")
    dbg.reperes([{"vi": "Main", "node": "n4"}])
    dbg.lance()
    dbg.ou()
    assert dbg.fais("continue")["ok"] and dbg.ou() == [("Main", "n4")]
    tue(outil, "Banc")
    fin = dbg.attend("done")
    assert set(fin) == {"state", "over", "job", "project", "vis"} and fin["over"]          # plus rien de l'arrêt : il a fini
    assert fin["vis"]["Main"]["n3.v2"] == {"n": 2, "turn": fin["vis"]["Main"]["n3.v2"]["turn"], "v": 2}
    assert outil.wait_job()[0]["exitCode"] != 0
    dbg.reperes()
    dbg.lance()
    assert dbg.attend("done")["vis"]["Main"]["n3.v2"]["v"] == 4


def test_la_compilation_echoue(outil):
    """Rien ne s'est exécuté : l'état le dit, et l'éditeur n'attend plus rien."""
    d = banc(outil.workspace)
    ecrit(os.path.join(d, "Doubler.vi.json"), {"format": 7, "variables": doubler()[2], "diagram": {"nodes": [
        rd("n1", "v1", 40, 60), code_cpp("n2", 200, 60, "ceci n'est pas du C++;"), wr("n4", "v2", 540, 80)], "wires": [wire(1, ("n1", "out"), ("n4", "in"))]}})
    dbg = Debogueur(outil, "Banc")
    dbg.lance()
    fin = dbg.attend("done")
    assert fin["over"] and "vis" not in fin
    assert outil.wait_job()[0]["exitCode"] != 0
