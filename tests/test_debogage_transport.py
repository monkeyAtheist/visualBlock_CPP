"""Déboguer un programme sur son diagramme, au plus près : resources/fl_debug.h (ce que le code généré appelle) et
resources/debug_transport.cpp (l'arrêt, le pas à pas, les valeurs, le serveur local que l'éditeur interroge), par le banc
tests/banc_debogage.cpp : des « VI » écrits à la main comme le générateur les écrit avec « Débogage ».

Ce que l'éditeur voit : où le programme est arrêté et pourquoi, la pile des appels, la valeur de chaque fil, ce que montre
une sonde, les dernières valeurs quand le programme a fini. Et ce qu'il ne doit pas voir : une valeur d'un autre appel, un
bloc qui s'exécute pendant une pause. Puis plusieurs fils d'exécution, une course sous TSan, et le programme lancé à la main,
qui ne doit rien payer.

    python3 -m pytest tests/test_debogage_transport.py
"""
import http.client
import json
import math
import os
import re
import shutil
import socket
import subprocess
import threading
import time

import pytest

from harness import ROOT
from test_arrays import strict

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
BANC = os.path.join(HERE, "banc_debogage.cpp")
TRANSPORT = os.path.join(RESOURCES, "debug_transport.cpp")
LIAISON = os.path.join(RESOURCES, "link_transport.cpp")
STRICT = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
JETON = "0123456789abcdef0123456789abcdef"


def compile_(d, name, *flags, transport=TRANSPORT, includes=(RESOURCES,), compiler="g++"):
    exe = os.path.join(str(d), name)
    inc = [x for i in includes for x in ("-I", i)]
    r = subprocess.run([compiler, "-std=c++17", *flags, *inc, "-o", exe, BANC, transport, LIAISON, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_debogage"), "banc", "-O0", "-g", *STRICT)


class Programme:
    """Un banc lancé comme l'outil lance un programme à déboguer : son dossier, son port, et ce qu'on lui demande."""

    def __init__(self, exe, d, *args, marques=(), pause=False, jeton=JETON, projet="Banc", init=True, env=None):
        self.dir = str(d)
        os.makedirs(self.dir, exist_ok=True)
        if init:
            with open(os.path.join(self.dir, "init.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(f"project\t{projet}\ntoken\t{jeton}\n" + ("pause\n" if pause else "") + self.lignes(marques))
        self.jeton = jeton
        self.vu = ""
        self.sortie = open(os.path.join(self.dir, "sortie.txt"), "w+", encoding="utf-8")
        self.p = subprocess.Popen([exe, *map(str, args)], stdout=self.sortie, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                  env={**os.environ, "FILAIRE_DEBUG": self.dir, **(env or {})})
        self.port = 0
        limite = time.time() + 20
        while time.time() < limite:
            try:
                with open(os.path.join(self.dir, "port"), encoding="utf-8") as f:
                    self.port = int(f.read())
                break
            except (OSError, ValueError):
                if self.p.poll() is not None:
                    break
                time.sleep(0.005)

    @staticmethod
    def lignes(marques):
        return "".join("\t".join(m) + "\n" for m in marques)

    def demande(self, methode, chemin, corps=None, hote=None, jeton=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request(methode, chemin + ("&" if "?" in chemin else "?") + "t=" + (self.jeton if jeton is None else jeton), body=corps.encode("utf-8") if corps is not None else None,
                  headers={"Host": hote} if hote else {})
        r = c.getresponse()
        texte = r.read().decode("utf-8")
        c.close()
        return r.status, json.loads(texte)

    def etat(self, vu=None):
        code, st = self.demande("GET", "/state?since=" + (self.vu if vu is None else vu))
        assert code == 200, (code, st)
        self.vu = st["seen"]
        return st

    def fais(self, quoi, fil=None):
        code, res = self.demande("POST", "/do", quoi if fil is None else f"{quoi}\t{fil}")
        assert code == 200, (code, res)
        return res

    def marque(self, marques):
        assert self.demande("POST", "/marks", self.lignes(marques)) == (200, {"ok": True})

    def valeur(self, vi, fil, *plus):
        code, res = self.demande("POST", "/value", "\t".join([vi, fil, *map(str, plus)]))
        assert code == 200, (code, res)
        return res

    def attend(self, voulu="paused", delai=20):
        """Relit l'état jusqu'à ce que le programme soit où on l'attend."""
        limite = time.time() + delai
        st = None
        while time.time() < limite:
            st = self.etat()
            if st["state"] == voulu:
                return st
        raise AssertionError(f"jamais « {voulu} » : {st}")

    def ou(self, st=None):
        """Où le fil d'exécution qui a causé l'arrêt est arrêté : [(VI, bloc), …], l'appelant d'abord."""
        st = st or self.attend()
        fil = next(t for t in st["threads"] if t["id"] == st["thread"])
        assert fil["stopped"]
        return [(c["vi"], c.get("node")) for c in fil["calls"]]

    def pas(self, quoi, fil=None):
        """Un pas, et où il mène."""
        assert self.fais(quoi, fil) == {"ok": True}
        return self.ou()

    def dit(self):
        self.sortie.seek(0)
        return self.sortie.read().split("\n")[:-1]

    def fin(self, delai=20):
        code = self.p.wait(timeout=delai)
        with open(os.path.join(self.dir, "final.json"), encoding="utf-8") as f:
            return code, json.loads(f.read())

    def ferme(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        self.sortie.close()


@pytest.fixture
def lance(banc, tmp_path):
    lances = []

    def f(*args, exe=None, **options):
        p = Programme(exe or banc, tmp_path / f"run{len(lances)}", *args, **options)
        lances.append(p)
        return p

    yield f
    for p in lances:
        p.ferme()


# ---------------------------------------------------------------------------------------------------------------------
# S'arrêter
# ---------------------------------------------------------------------------------------------------------------------

def test_un_point_d_arret_sur_un_bloc(lance):
    """Le programme s'arrête avant le bloc : rien de lui n'a tourné, tout ce qui le précède a tourné."""
    p = lance("sequence", marques=[("B", "Séquence", "n2")])
    st = p.attend()
    assert st["why"] == "break"
    assert p.ou(st) == [("Séquence", "n2")]
    assert p.dit() == ["bloc n1"]
    time.sleep(0.2)
    assert p.dit() == ["bloc n1"], "le programme a continué pendant la pause"
    assert p.valeur("Séquence", "n1.out")["got"]["v"] == 3
    assert "v" not in p.valeur("Séquence", "n2.out")["got"], "rien n'est encore passé là"
    assert p.fais("continue") == {"ok": True}
    code, fin = p.fin()
    assert code == 0 and fin["state"] == "done"
    assert p.dit()[-1] == "fini"


def test_un_point_d_arret_sur_un_fil(lance):
    """Sur un fil, le programme s'arrête une fois la valeur passée, et l'état dit lequel."""
    p = lance("sequence", marques=[("W", "Séquence", "n2.out")])
    st = p.attend()
    assert st["why"] == "break"
    appel = st["threads"][0]["calls"][-1]
    assert (appel["vi"], appel["node"], appel["wire"]) == ("Séquence", "n2", "n2.out")
    assert p.valeur("Séquence", "n2.out")["got"]["v"] == 4
    assert p.dit() == ["bloc n1", "bloc n2"]
    assert p.pas("over") == [("Séquence", "n3")]
    p.fais("continue")
    assert p.fin()[0] == 0


def test_un_point_d_arret_dans_une_boucle(lance):
    """À chaque tour, avec les valeurs du tour ; celle d'un bloc qui vient après est encore du tour d'avant, et le dit."""
    p = lance("sequence", marques=[("B", "Séquence", "n4")])
    for i in range(3):
        st = p.attend()
        assert p.ou(st) == [("Séquence", "n4")]
        tours = st["threads"][0]["calls"][-1]["turns"]
        assert set(tours) == {"", "n3"}
        rang = p.valeur("Séquence", "n3:i")["got"]
        assert rang["v"] == i and rang["n"] == i + 1 and rang["turn"] == tours["n3"]
        carre = p.valeur("Séquence", "n4.out")["got"]
        if i == 0:
            assert "v" not in carre
        else:
            assert carre["v"] == (i - 1) ** 2 and carre["turn"] < tours["n3"], "la valeur du tour d'avant doit se reconnaître"
        dehors = p.valeur("Séquence", "n1.out")["got"]
        assert dehors["turn"] == tours[""]
        p.fais("continue")
    assert p.fin()[0] == 0


def test_poser_et_retirer_en_route(lance):
    """Les points d'arrêt se posent et se retirent pendant que le programme tourne, sans le recompiler."""
    p = lance("boucle", 2000)
    assert p.etat("")["state"] == "running"
    p.marque([("B", "Boucle", "n2")])
    st = p.attend()
    assert p.ou(st) == [("Boucle", "n2")]
    i = p.valeur("Boucle", "n1:i")["got"]["v"]
    assert p.fais("continue") == {"ok": True}
    p.attend()
    assert p.valeur("Boucle", "n1:i")["got"]["v"] == i + 1, "il s'arrête à chaque tour"
    p.marque([])
    p.fais("continue")
    p.attend("running")
    time.sleep(0.1)
    assert p.etat("")["state"] == "running"
    assert p.valeur("Boucle", "n1:i")["got"]["v"] > i + 1


def test_poser_pendant_la_pause(lance):
    """Un point d'arrêt posé là où l'on est arrêté ne retient pas le programme une seconde fois au même passage."""
    p = lance("sequence", marques=[("B", "Séquence", "n2")])
    p.attend()
    p.marque([("B", "Séquence", "n2"), ("B", "Séquence", "n6")])
    p.fais("continue")
    assert p.ou() == [("Séquence", "n6")]
    p.marque([])
    p.fais("continue")
    assert p.fin()[0] == 0


def test_pause(lance):
    """« Pause » arrête au premier bloc venu, et rien n'avance tant qu'elle dure."""
    p = lance("boucle", 2000)
    p.etat("")
    assert p.fais("pause") == {"ok": True}
    st = p.attend()
    assert st["why"] == "pause" and p.ou(st)[0][0] == "Boucle"
    i = p.valeur("Boucle", "n1:i")["got"]
    time.sleep(0.1)
    assert p.valeur("Boucle", "n1:i")["got"] == i, "le programme a continué pendant la pause"
    assert p.fais("pause") == {"ok": True}, "déjà en pause : rien à faire"
    p.fais("continue")
    p.attend("running")


def test_renoncer_a_une_pause(lance):
    """« Continuer » avant qu'un bloc ait atteint la pause demandée : elle n'a plus lieu. Un second « Continuer », parti avant que
    l'éditeur sache que le programme est reparti, ne fait rien."""
    p = lance("boucle", 3000)
    p.etat("")
    for _ in range(20):
        p.fais("pause")
        assert p.fais("continue") == {"ok": True}      # atteinte ou non entre les deux
        assert p.fais("continue") == {"ok": True}
    time.sleep(0.05)
    assert p.etat("")["state"] == "running"


def test_pause_au_depart(lance):
    """L'exécution pas à pas depuis le début : arrêté au tout premier bloc."""
    p = lance("sequence", pause=True)
    st = p.attend()
    assert st["why"] == "pause" and p.ou(st) == [("Séquence", "n1")]
    assert p.dit() == []
    p.fais("continue")
    assert p.fin()[0] == 0


# ---------------------------------------------------------------------------------------------------------------------
# Le pas à pas
# ---------------------------------------------------------------------------------------------------------------------

def test_bloc_suivant(lance):
    """« Bloc suivant » n'entre ni dans un sous-VI, ni dans une structure."""
    p = lance("sequence", pause=True)
    assert p.ou() == [("Séquence", "n1")]
    assert p.pas("over") == [("Séquence", "n2")]
    assert p.pas("over") == [("Séquence", "n3")]
    assert p.pas("over") == [("Séquence", "n6")]
    assert p.dit()[-1] == "bloc n5, tour 2"
    p.fais("over")
    assert p.fin()[0] == 0


def test_entrer_et_sortir(lance):
    """« Entrer » va dans le sous-VI et dans la boucle ; « Sortir » finit le VI, ou la structure, et s'arrête après."""
    p = lance("sequence", marques=[("B", "Séquence", "n2")])
    p.attend()
    assert p.pas("into") == [("Séquence", "n2"), ("Moyenne", "n1")]
    assert p.pas("over") == [("Séquence", "n2"), ("Moyenne", "n2")]
    assert p.pas("over") == [("Séquence", "n3")], "au bout du sous-VI, l'appelant reprend"
    assert p.pas("into") == [("Séquence", "n4")]
    assert p.pas("over") == [("Séquence", "n5")]
    assert p.pas("over") == [("Séquence", "n4")], "au bout du tour, le tour suivant"
    assert p.valeur("Séquence", "n3:i")["got"]["v"] == 1
    assert p.pas("out") == [("Séquence", "n6")]
    assert p.valeur("Séquence", "n3.total")["got"]["v"] == 5
    p.fais("continue")
    assert p.fin()[0] == 0


def test_des_structures_imbriquees(lance):
    """Une boucle dans une boucle : sortie de la seconde, la première en est toujours au même tour, et ce qui y passe alors est
    de ce tour. Une condition : « Bloc suivant » passe son cadre, « Entrer » y va, « Sortir » en sort."""
    p = lance("imbriquees", marques=[("B", "Imbriquées", "n4")])
    for i in range(2):
        st = p.attend()
        assert p.ou(st) == [("Imbriquées", "n4")]
        tours = st["threads"][0]["calls"][0]["turns"]
        assert set(tours) == {"", "n1"}                                            # la seconde boucle a fini
        assert p.valeur("Imbriquées", "n2.total")["got"]["turn"] == p.valeur("Imbriquées", "n1:i")["got"]["turn"] == tours["n1"]
        assert p.valeur("Imbriquées", "n2:i")["got"]["turn"] > tours["n1"]
        if i == 0:
            p.fais("continue")
    p.marque([])
    assert p.pas("over") == [("Imbriquées", "n5")]
    assert p.pas("over") == [("Imbriquées", "n7")] and p.dit() == ["bloc n6"]
    p.fais("continue")
    assert p.fin()[0] == 0
    p = lance("imbriquees", marques=[("B", "Imbriquées", "n5")])
    p.attend()
    assert p.pas("into") == [("Imbriquées", "n6")]
    assert p.pas("out") == [("Imbriquées", "n7")]
    p.fais("continue")
    assert p.fin()[0] == 0


def test_sortir_d_un_sous_vi(lance):
    p = lance("sequence", marques=[("B", "Moyenne", "n1")])
    assert p.ou() == [("Séquence", "n2"), ("Moyenne", "n1")]
    assert p.pas("out") == [("Séquence", "n3")]
    p.fais("continue")
    assert p.fin()[0] == 0


def test_lire_une_variable_n_est_pas_un_pas(lance):
    """La lecture d'une variable n'a pas d'instant à elle : ni la pause ni le pas à pas ne s'y arrêtent ; un point d'arrêt, si."""
    p = lance("lecture", pause=True)
    assert p.ou() == [("Lecture", "n1")]
    assert p.pas("over") == [("Lecture", "n3")]
    p.fais("continue")
    assert p.fin()[0] == 0
    p = lance("lecture", marques=[("B", "Lecture", "n2")])
    st = p.attend()
    assert st["why"] == "break" and p.ou(st) == [("Lecture", "n2")] and p.dit() == ["bloc n1"]
    assert p.pas("into") == [("Lecture", "n3")]
    assert p.valeur("Lecture", "n2.out")["got"]["v"] is True
    p.fais("continue")
    code, fin = p.fin()
    assert code == 0 and fin["vis"]["Lecture"]["n3.out"]["v"] is False


def test_un_point_d_arret_pendant_un_pas(lance):
    """« Bloc suivant » sur une boucle s'arrête au point d'arrêt qu'elle contient."""
    p = lance("sequence", marques=[("B", "Séquence", "n3"), ("B", "Séquence", "n5")])
    assert p.ou() == [("Séquence", "n3")]
    p.fais("over")
    st = p.attend()
    assert st["why"] == "break" and p.ou(st) == [("Séquence", "n5")]
    p.marque([])
    p.fais("continue")
    assert p.fin()[0] == 0


def test_la_recursion(lance):
    """Chaque appel d'un VI qui s'appelle a ses valeurs : la pile dit où l'on est, et l'on relit celles de chacun."""
    p = lance("factorielle", 5, marques=[("B", "Factorielle", "n2")])
    for profondeur in range(1, 5):
        assert p.ou() == [("Factorielle", "n2")] * profondeur
        st = p.etat("")
        fil = st["thread"]
        lus = [p.valeur("Factorielle", "n1.out", fil, k)["got"]["v"] for k in range(profondeur)]
        assert lus == [5 - k for k in range(profondeur)]
        assert p.valeur("Factorielle", "n1.out")["got"]["v"] == 5 - profondeur + 1, "sans précision : l'appel où l'on est"
        p.fais("continue")
    code, fin = p.fin()
    assert code == 0 and p.dit() == ["120", "fini"]
    assert fin["vis"]["Factorielle"]["n2.out"] == {"n": 4, "turn": fin["vis"]["Factorielle"]["n2.out"]["turn"], "v": 120}
    # Deux cents appels l'un dans l'autre : les valeurs de tous ne sont pas gardées, le compte des passages l'est.
    fin = lance("factorielle", 200).fin()[1]
    assert [fin["vis"]["Factorielle"][fil]["n"] for fil in ("n1.out", "n2.out")] == [200, 199]


# ---------------------------------------------------------------------------------------------------------------------
# Les valeurs
# ---------------------------------------------------------------------------------------------------------------------

def test_chaque_sorte_de_valeur(lance):
    p = lance("valeurs", marques=[("B", "Valeurs", "n1")])
    p.attend()
    lu = {}
    for fil in ("bool i8 u8 i16 u16 i32 u32 i64 u64 grand f32 f64 nan inf moins enum texte octets long coupe complexe tableau vrais million textes cluster clusters dict dicten "
                "matrice image son file inconnu vide lignes").split():
        got = p.valeur("Valeurs", fil)["got"]
        assert got["n"] == 1, (fil, got)
        lu[fil] = got["v"]
    assert lu["bool"] is True
    assert [lu[k] for k in ("i8", "u8", "i16", "u16", "i32", "u32", "u64")] == [-5, 200, -30000, 60000, -2000000000, 4000000000, 12]
    assert lu["i64"] == -(2 ** 53)
    assert lu["grand"] == str(2 ** 53 + 1), "au-delà de 2^53, une chaîne de chiffres"
    assert lu["f32"] == 0.1 and lu["f64"] == 0.1
    assert (lu["nan"], lu["inf"], lu["moins"]) == ("NaN", "Infinity", "-Infinity")
    assert lu["enum"] == 7
    assert lu["texte"] == "été « \"a\\b\"\n»"
    assert lu["octets"] == {"hex": "01ff007a"}
    assert lu["long"] == {"~n": 5000, "~s": "x" * 2048}
    assert lu["coupe"]["~n"] == 6001
    assert re.fullmatch("aé+", lu["coupe"]["~s"]) and len(lu["coupe"]["~s"]) >= 1024, "coupé entre deux caractères"
    assert lu["complexe"] == [1.5, -2]
    assert lu["tableau"] == [1, 2.5, -3]
    assert lu["vrais"] == [True, False, True]
    assert lu["million"] == {"~n": 1000000, "~": list(range(256))}
    assert lu["textes"] == ["a", "", "c"]
    assert lu["cluster"] == {"f1": 1.5, "f2": "origine", "f3": [1, 2, 3]}
    assert lu["clusters"]["~n"] == 200 and 20 <= len(lu["clusters"]["~"]) < 200
    assert lu["clusters"]["~"][0] == {"f1": 2, "f2": "p", "f3": [7]}
    assert lu["dict"] == {"deux": 2, "un": 1}
    assert lu["dicten"] == {"-3": True, "4": False}
    assert lu["matrice"] == [[0, 1, 2], [10, 11, 12]]
    assert lu["image"] == {"w": 640, "h": 480}
    assert lu["son"] == {"n": 44100, "fe": 22050, "voies": 2}
    assert lu["file"] == {"~r": "File « mesures » (3)"}
    long = p.valeur("Valeurs", "nom long")["got"]["v"]["~r"]
    assert re.fullmatch("File « aé+", long) and 150 <= len(long) <= 250, "coupé entre deux caractères aussi"
    assert lu["inconnu"] == {"~r": "…"}
    assert lu["vide"] == []
    assert lu["lignes"] == [[1, 2], [], [3]]
    assert p.valeur("Valeurs", "jamais") == {"ok": True, "got": {"n": 0}}
    assert p.valeur("Valeurs", "disparu")["ok"] is False
    assert p.valeur("Autre", "n1.out") == {"ok": True, "got": {"n": 0}}, "un VI qui n'a pas encore été appelé"


def test_une_sonde(lance):
    """Une sonde suit le programme qui tourne : l'état revient dès que sa valeur a changé, pas à chaque passage."""
    p = lance("boucle", 1500, marques=[("P", "Boucle", "n2.out"), ("P", "Boucle", "n3.out"), ("P", "Ailleurs", "n1.out"), ("P", "Boucle", "n2.out"), ("P", "Boucle", "n8.out")])
    st = p.etat("")
    assert [(s["vi"], s["wire"]) for s in st["probes"]] == [("Boucle", "n2.out"), ("Boucle", "n3.out"), ("Ailleurs", "n1.out"), ("Boucle", "n8.out")]
    assert st["probes"][2]["got"] == {"n": 0}, "ce VI n'a pas tourné"
    assert "got" not in st["probes"][3], "ce VI n'a pas ce fil"
    vus = []
    debut = time.time()
    while time.time() - debut < 1:
        st = p.etat()
        vus.append(st["probes"][0]["got"])
    assert 5 <= len(vus) <= 12, "dix états par seconde au plus"
    assert [v["n"] for v in vus] == sorted({v["n"] for v in vus}), "chacun apporte du nouveau"
    assert all(v["v"] == (v["n"] - 1) * 0.5 or abs(v["v"] - (v["n"] - 1) * 0.5) <= 0.5 for v in vus)
    assert len(st["probes"][1]["got"]["v"]) == 4


def test_une_sonde_garde_plus(lance):
    """Sous une sonde, un grand tableau est gardé plus loin : ses mille premiers éléments, et sa taille."""
    p = lance("valeurs", marques=[("B", "Valeurs", "n1"), ("P", "Valeurs", "million")])
    st = p.attend()
    assert st["probes"][0]["got"]["v"] == {"~n": 1000000, "~": list(range(1000))}
    assert p.valeur("Valeurs", "million")["got"]["v"]["~"] == list(range(1000))


def test_un_vi_generique(lance):
    """Un VI générique a une fonction par type, sous un seul nom : un point d'arrêt vaut pour toutes, et la valeur d'un fil est
    celle du dernier appel, quel que soit son type ; après la fin aussi."""
    p = lance("generique", marques=[("B", "Double", "n1"), ("B", "Générique", "n3")])
    assert p.ou() == [("Générique", "n1"), ("Double", "n1")]
    p.fais("continue")
    assert p.ou() == [("Générique", "n2"), ("Double", "n1")]
    p.fais("continue")
    assert p.ou() == [("Générique", "n3")]
    assert p.valeur("Double", "n1.out")["got"]["v"] == "abab"
    p.fais("continue")
    assert p.fin()[1]["vis"]["Double"]["n1.out"]["v"] == "abab"


def test_apres_la_fin(lance):
    """Le programme a fini : final.json porte la dernière valeur de chaque fil."""
    p = lance("sequence")
    code, fin = p.fin()
    assert code == 0 and fin["state"] == "done"
    assert set(fin["vis"]) == {"Séquence", "Moyenne"}
    vus = {k: v.get("v") for k, v in fin["vis"]["Séquence"].items()}
    assert vus == {"n1.out": 3, "n2.out": 4, "n3:i": 2, "n4.out": 4, "n3.total": 5}
    assert fin["vis"]["Séquence"]["n3:i"]["n"] == 3


def test_avant_d_etre_arrete(lance):
    """Ce que l'outil garde avant d'arrêter un programme : ce que serait final.json s'il finissait là. En pause aussi."""
    p = lance("boucle", 5000)
    p.etat("")
    limite = time.time() + 20
    while time.time() < limite and p.valeur("Boucle", "n1:i")["got"]["n"] < 5:
        time.sleep(0.01)
    code, fin = p.demande("GET", "/final")
    assert code == 200 and set(fin["vis"]) == {"Boucle"} and set(fin["vis"]["Boucle"]) == {"n1:i", "n2.out", "n3.out"}
    i = fin["vis"]["Boucle"]["n1:i"]
    assert i["v"] == i["n"] - 1 >= 4 and len(fin["vis"]["Boucle"]["n3.out"]["v"]) == 4
    p.fais("pause")
    p.attend()
    vus = [p.demande("GET", "/final") for _ in range(2)]
    assert vus[0] == vus[1] and vus[0][1]["vis"]["Boucle"]["n1:i"]["v"] >= i["v"]
    assert not os.path.exists(os.path.join(p.dir, "final.json")), "le programme n'a pas fini"


# ---------------------------------------------------------------------------------------------------------------------
# Plusieurs fils d'exécution
# ---------------------------------------------------------------------------------------------------------------------

def test_tous_s_arretent(lance):
    """Un point d'arrêt dans une tâche arrête aussi les autres fils d'exécution, à leur prochain bloc ; l'état les montre."""
    p = lance("taches", marques=[("B", "Tâches", "n2")])
    st = p.attend()
    assert p.ou(st) == [("Tâches", "n2")]
    tache = next(t for t in st["threads"] if t["id"] == st["thread"])
    assert tache["from"] == {"vi": "Tâches", "node": "n1", "name": "Mesure"}
    limite = time.time() + 10
    while time.time() < limite:   # l'autre tâche s'arrête à son tour ; le premier fil, lui, attend leur fin dans son bloc
        st = p.etat("")
        autre = [t for t in st["threads"] if t.get("from") == {"vi": "Tâches", "node": "n3"}]
        if autre and autre[0]["stopped"]:
            break
        time.sleep(0.01)
    assert autre and autre[0]["stopped"], st
    premier = p.valeur("Tâches", "n4.out")["got"]
    time.sleep(0.05)
    assert p.valeur("Tâches", "n4.out")["got"] == premier and premier["v"] % 100 == 0        # d'une tâche, on lit aussi les autres
    p.marque([])
    p.fais("continue")
    assert p.fin()[0] == 0


def test_chacun_son_point_d_arret(lance):
    """Deux tâches atteignent chacune le leur : aucun n'est perdu, l'un après l'autre."""
    p = lance("taches", marques=[("B", "Tâches", "n2"), ("B", "Tâches", "n4")])
    vus = []
    for _ in range(8):
        st = p.attend()
        assert st["why"] == "break"
        vus.append(p.ou(st)[0][1])
        p.fais("continue")
    assert sorted(vus) == ["n2"] * 4 + ["n4"] * 4
    assert p.fin()[0] == 0


def test_entrer_dans_une_tache(lance):
    """« Entrer » sur une tâche va dans le fil d'exécution qu'elle lance."""
    p = lance("taches", pause=True)
    assert p.ou() == [("Tâches", "n1")]
    assert p.pas("into") == [("Tâches", "n2")]
    p.fais("continue")
    assert p.fin()[0] == 0


def test_la_tache_conduite_finit(lance):
    """Le pas à pas conduit une tâche jusqu'à son bout : la suite est à ce qui l'a lancée, arrêté à son prochain bloc."""
    p = lance("taches", marques=[("B", "Tâches", "n2")])
    for tour in range(4):
        st = p.attend()
        assert p.ou(st) == [("Tâches", "n2")]
        if tour < 3:
            p.fais("continue")
    p.marque([])
    assert p.fais("over", st["thread"]) == {"ok": True}
    st = p.attend()
    assert st["why"] == "step" and p.ou(st) == [("Tâches", "n5")]
    p.fais("continue")
    assert p.fin()[0] == 0


def test_la_pile_d_une_tache(lance):
    """La pile d'une tâche continue par ce qui a appelé le VI où elle est, dans un autre fil d'exécution. Ce que le VI a reçu
    avant de la lancer est toujours du même appel."""
    p = lance("appelant", marques=[("B", "Tâches", "n2"), ("B", "Tâches", "n6")])
    st = p.attend()
    assert p.ou(st) == [("Appelant", "n1"), ("Tâches", "n2")]
    tours = next(t for t in st["threads"] if t["id"] == st["thread"])["calls"][-1]["turns"]
    assert p.valeur("Tâches", "n9.out")["got"]["turn"] == tours[""] < tours["n1"]
    p.marque([("B", "Tâches", "n6")])
    p.fais("continue")
    assert p.ou() == [("Appelant", "n1"), ("Tâches", "n6")]
    p.marque([])
    p.fais("continue")
    assert p.fin()[0] == 0


def test_boucle_parallele(lance):
    """Chaque tour d'une boucle parallèle a ses valeurs : arrêté dans l'un d'eux, on lit les siennes. Un fil où il n'a encore
    rien passé montre celle d'un tour voisin, comme d'avant lui. Après la boucle restent celles du dernier tour, même s'il a
    fini le premier."""
    p = lance("taches", marques=[("B", "Tâches", "n6"), ("B", "Tâches", "n7")])
    vus = []
    for _ in range(6):
        st = p.attend()
        fil = next(t for t in st["threads"] if t["id"] == st["thread"])
        appel = fil["calls"][-1]
        assert appel["node"] == "n6" and "n5" in appel["turns"]
        i = p.valeur("Tâches", "n5:i")["got"]
        assert i["turn"] >= appel["turns"]["n5"]
        if "from" in fil:                         # l'autre fil d'exécution ; le premier déroule lui aussi des tours
            d_ou = fil["from"]                    # sans « n », le compte de tous les tours : un voisin en commence encore un
            assert (d_ou["vi"], d_ou["node"], d_ou["i"]["turn"], d_ou["i"]["v"]) == ("Tâches", "n5", i["turn"], i["v"]) and "name" not in d_ou
        carre = p.valeur("Tâches", "n6.out")["got"]
        assert carre["n"] < 6 and carre.get("turn", 0) < appel["turns"]["n5"], (carre, appel)
        vus.append(i["v"])
        p.fais("continue")
    assert sorted(vus) == list(range(6))
    assert p.ou() == [("Tâches", "n7")]
    assert [(p.valeur("Tâches", fil)["got"]["v"], p.valeur("Tâches", fil)["got"]["n"]) for fil in ("n5:i", "n6.out")] == [(5, 6), ("25", 6)]
    assert p.valeur("Tâches", "n2.out")["got"]["v"] == 3 and p.valeur("Tâches", "n2.out")["got"]["n"] == 4       # d'une tâche finie
    p.fais("continue")
    assert p.fin()[0] == 0


def test_le_tour_d_a_cote(lance):
    """L'avant-dernier tour attend, le dernier l'a dépassé : vue de l'avant-dernier, la valeur que le dernier a mise dans un fil
    compte comme d'avant lui, et non comme la sienne."""
    p = lance("taches", marques=[("W", "Tâches", "n6.out")])
    while (st := p.attend()) and p.valeur("Tâches", "n5:i")["got"]["v"] != 5:
        p.fais("continue")
    autre = next(t for t in st["threads"] if t["id"] != st["thread"] and t["calls"][-1]["node"] == "n6")      # dedans, ou devant
    i, carre = (p.valeur("Tâches", fil, autre["id"], len(autre["calls"]) - 1)["got"] for fil in ("n5:i", "n6.out"))
    assert (i["v"], carre["v"]) == (4, "25") and carre["turn"] < i["turn"]
    p.marque([])
    p.fais("continue")
    assert p.fin()[0] == 0


def test_conduire_un_autre_fil(lance):
    """Le pas à pas conduit le fil d'exécution qu'on lui désigne, s'il est arrêté."""
    p = lance("taches", marques=[("B", "Tâches", "n2")])
    p.attend()
    limite = time.time() + 10
    autre = None
    while time.time() < limite and not autre:
        autre = next((t for t in p.etat("")["threads"] if t.get("from", {}).get("node") == "n3" and t["stopped"]), None)
        time.sleep(0.005)
    assert autre
    p.marque([])
    assert p.fais("over", autre["id"]) == {"ok": True}
    st = p.attend()
    assert st["thread"] == autre["id"] and st["why"] == "step"
    assert p.fais("over", 999)["ok"] is False
    p.fais("continue")
    assert p.fin()[0] == 0


# ---------------------------------------------------------------------------------------------------------------------
# Les erreurs, l'environnement, qui a le droit de parler
# ---------------------------------------------------------------------------------------------------------------------

def test_d_ou_part_une_erreur(lance):
    """Une erreur que rien n'attrape : l'état dit le bloc d'où elle est partie, au plus profond."""
    code, fin = (p := lance("erreur")).fin()
    assert code == 1 and "Erreur : la pompe est vide" in p.dit()
    assert fin["error"] == {"vi": "Fautif", "node": "n1"}


def test_une_erreur_attrapee_est_oubliee(lance):
    code, fin = lance("attrape").fin()
    assert code == 0 and "error" not in fin


@pytest.mark.parametrize("cas,attendu", [(0, ("Fautif", "n1")), (1, ("Fautif", "n1")), (2, ("Objet", "n3"))])
def test_une_erreur_et_le_destructeur_d_un_objet(lance, cas, attendu):
    """Un objet disparaît pendant qu'une erreur remonte, et son destructeur est un VI : l'erreur garde son bloc, même si lui aussi en
    lève une. Celle d'un destructeur, que personne n'apprend, ne prend pas la place de la suivante."""
    code, fin = lance("objet", cas).fin()
    assert code == 1 and fin["error"] == dict(zip(("vi", "node"), attendu))


@pytest.mark.parametrize("scene,cas,attendu", [("tours", 0, "n2"), ("tours", 1, "n2"), ("tours", 2, "n3"), ("attendues", 0, "n4")])
def test_plusieurs_erreurs_a_la_fois(lance, scene, cas, attendu):
    """Deux tours d'une boucle parallèle échouent : l'erreur qu'elle relance est celle du tour parti le premier, qu'il finisse avant
    l'autre ou après, et même si l'autre a tourné dans le fil d'exécution qui attend. Une erreur attrapée, ou celle d'une tâche que
    personne n'a apprise, ne compte plus la fois suivante."""
    code, fin = lance(scene, cas).fin()
    assert code == 1 and fin["error"] == {"vi": scene.capitalize(), "node": attendu}


@pytest.mark.parametrize("rate", [0, 1])
def test_le_dernier_appel_d_une_dll_decide(lance, rate):
    """Un programme appelle plusieurs VI d'une DLL : une erreur qu'il a prise pour lui, et suivie d'appels qui réussissent, n'est pas
    celle sur quoi il finit."""
    code, fin = lance("hote", rate).fin()
    assert code == 0 and fin.get("error") == ({"vi": "Fautif", "node": "n1"} if rate else None)


def test_les_enfants_ne_sont_pas_debogues(lance):
    """Un programme que celui-ci lance ne reçoit pas la variable : il n'est pas celui que l'éditeur débogue."""
    p = lance("enfant")
    p.fin()
    assert "FILAIRE_DEBUG=(absente)" in p.dit()


def test_un_autre_projet(lance):
    """Les VI d'un autre projet que celui que l'on débogue : rien ne s'arrête, rien ne s'ouvre, et le dossier reste à qui
    l'attend — la DLL qu'un programme de Filaire charge, un programme qu'il lance."""
    p = lance("enfant", projet="Lib", pause=True, marques=[("B", "Moyenne", "n1")])
    assert p.p.wait(timeout=20) == 0
    assert p.dit() == ["FILAIRE_DEBUG=" + p.dir, "fini"] and sorted(os.listdir(p.dir)) == ["init.txt", "sortie.txt"]


def test_un_dossier_deja_pris(lance, banc):
    """Deux programmes chargent la même DLL : le premier est débogué, l'autre va jusqu'au bout sans s'arrêter, et ne prend ni son
    port, ni ses dernières valeurs."""
    p = lance("sequence", marques=[("B", "Séquence", "n2")])
    assert p.ou() == [("Séquence", "n2")]
    r = subprocess.run([banc, "sequence"], capture_output=True, text=True, env={**os.environ, "FILAIRE_DEBUG": p.dir}, timeout=20)
    assert r.returncode == 0 and r.stdout.endswith("fini\n") and r.stderr == ""
    assert not os.path.exists(os.path.join(p.dir, "final.json")) and p.ou(p.etat("")) == [("Séquence", "n2")]
    assert p.fais("continue") == {"ok": True}
    assert p.fin()[0] == 0


@pytest.mark.parametrize("ms", [300, None])
def test_un_dossier_qui_ne_se_prend_pas(tmp_path, banc, ms):
    """Le dossier de l'exécution se refuse, sans être à un autre programme — un antivirus, sous Windows, tient un instant ce qui vient
    d'y être écrit ; ici, un fichier est à la place de « pris ». Le programme insiste ; s'il n'y arrive pas, il le dit, et tourne sans
    débogage. Avant le 31 décembre 2026 il renonçait au premier refus, sans un mot."""
    d = tmp_path / "suivi"
    d.mkdir()
    (d / "pris").write_text("")
    if ms:
        threading.Timer(ms / 1000, (d / "pris").unlink).start()
    p = Programme(banc, d, "sequence", marques=[("B", "Séquence", "n2")])
    try:
        if ms:
            assert p.ou() == [("Séquence", "n2")] and p.fais("continue") == {"ok": True}
            assert p.fin()[0] == 0 and p.dit()[-1] == "fini" and not any("Débogage" in ligne for ligne in p.dit())
        else:
            assert p.p.wait(timeout=20) == 0
            assert [ligne for ligne in p.dit() if "ne se prend pas" in ligne and "tourne sans débogage" in ligne] and p.dit()[-1] == "fini"
            assert not os.path.exists(d / "port") and not os.path.exists(d / "final.json")
    finally:
        p.ferme()


def test_sans_avertissement(tmp_path):
    """resources/debug_transport.cpp, par g++ et clang++, puis derrière les macros de Windows ; pour Windows, tests/test_windows.py."""
    gen = tmp_path / "build" / "gen"
    gen.mkdir(parents=True)
    for nom in ("fl_debug.h", "debug_transport.cpp", "link_transport.h"):
        shutil.copy(os.path.join(RESOURCES, nom), gen / nom)
    strict(str(tmp_path), only={"debug_transport.cpp"})


def test_lance_a_la_main(banc, tmp_path):
    """Sans la variable, rien ne s'arrête, rien ne s'écrit, aucun port ne s'ouvre."""
    env = {k: v for k, v in os.environ.items() if k != "FILAIRE_DEBUG"}
    r = subprocess.run([banc, "sequence"], capture_output=True, text=True, env=env, cwd=tmp_path, timeout=30)
    assert r.returncode == 0 and r.stdout.split("\n")[-2] == "fini" and r.stderr == ""
    assert os.listdir(tmp_path) == []


def test_un_dossier_sans_jeton(lance):
    """Un dossier qui ne se lit pas : le programme le dit, et tourne sans débogage."""
    p = lance("sequence", init=False)
    assert p.p.wait(timeout=20) == 0
    assert any("tourne sans débogage" in ligne for ligne in p.dit()) and p.dit()[-1] == "fini"


def test_le_jeton_et_l_hote(lance):
    p = lance("boucle", 2000)
    assert p.demande("GET", "/state", jeton="faux")[0] == 403
    assert p.demande("GET", "/state", hote="exemple.fr")[0] == 403
    assert p.demande("POST", "/do", "continue", jeton="")[0] == 403
    assert p.demande("GET", "/ailleurs")[0] == 404
    assert p.demande("GET", "/state?since=")[0] == 200
    assert p.fais("into")["ok"] is False, "rien à conduire tant qu'il n'est pas en pause"
    p.fais("pause")
    p.attend()
    assert p.fais("danser")["ok"] is False
    # Un corps démesuré n'est pas attendu : la liaison se ferme aussitôt.
    with socket.create_connection(("127.0.0.1", p.port), timeout=3) as s:
        s.sendall(b"POST /do HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Length: 100000000\r\n\r\n" % p.port)
        assert s.recv(100) == b""
    assert p.fais("continue") == {"ok": True}


# ---------------------------------------------------------------------------------------------------------------------
# Ce que cela coûte, et les courses
# ---------------------------------------------------------------------------------------------------------------------

def test_ce_que_cela_coute(banc, lance):
    """Un ordre de grandeur, pas un record : un appel, un tour et trois valeurs, dont un texte, en moins de dix microsecondes."""
    p = lance("cadence", 100000)
    p.fin(60)
    duree = next(float(ligne.split()[1]) for ligne in p.dit() if ligne.startswith("durée"))
    assert duree / 100000 < 0.010, f"{duree / 100:.1f} µs par tour"


@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ absent")
def test_sans_course(tmp_path_factory, tmp_path):
    """Sous TSan : quatre fils d'exécution qui appellent le même sous-VI, une sonde, des pauses, des marques en route."""
    exe = compile_(tmp_path_factory.mktemp("banc_debogage_tsan"), "banc_tsan", "-O1", "-g", "-fsanitize=thread")
    p = Programme(exe, tmp_path / "run", "cadence", 3000, 4, marques=[("P", "Cadence", "n3.out"), ("P", "Moyenne", "n2.out")])
    try:
        for k in range(12):
            p.fais("pause")
            st = p.attend()
            p.valeur("Cadence", "n3.out")
            p.valeur("Moyenne", "n2.out", st["thread"], 1)
            p.marque([("P", "Cadence", "n3.out"), ("B", "Moyenne", "n2")] if k % 2 else [("P", "Moyenne", "n2.out")])
            p.fais(["continue", "over", "into", "out"][k % 4])
        p.marque([])
        p.fais("continue")
        code = p.p.wait(timeout=120)
        texte = "\n".join(p.dit())
        assert "WARNING: ThreadSanitizer" not in texte, texte[:4000]
        assert code == 0, texte[-2000:]
    finally:
        p.ferme()
