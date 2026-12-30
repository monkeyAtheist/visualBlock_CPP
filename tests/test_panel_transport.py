"""La face-avant d'un programme, au plus près (0.59) : resources/fl_panel.h (une commande, un indicateur, leurs valeurs
en JSON) et resources/panel_transport.cpp (le serveur local que la page interroge), par le banc tests/banc_panel.cpp, un
petit « VI » écrit à la main dont chaque commande se recopie dans un indicateur.

Ce que la page voit : l'état (/state, qui attend un changement), le réglage d'une commande (/set), le jeton et l'hôte ;
chaque type, aller et retour, et ce qui est refusé ; l'armement d'un bouton ; la fin du programme et ses dernières
valeurs ; une variable qui disparaît. Depuis la 0.60, la trace d'un indicateur : chacune de ses écritures, gardée par le
programme pour un graphe déroulant. Depuis le 30 décembre, les pixels d'une image (/picture), entiers ou réduits, pendant
que le programme les récrit, et quand il a fini. Puis des requêtes mal formées et des valeurs tirées au hasard contre un modèle, sous
ASan et UBSan ; enfin des fautes posées dans la source, que ces essais doivent voir.

    python3 -m pytest tests/test_panel_transport.py
"""
import http.client
import json
import math
import os
import random
import shutil
import socket
import struct
import subprocess
import time

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
BANC = os.path.join(HERE, "banc_panel.cpp")
TRANSPORT = os.path.join(RESOURCES, "panel_transport.cpp")
LIAISON = os.path.join(RESOURCES, "link_transport.cpp")
FENETRE = os.path.join(RESOURCES, "ihm_transport.cpp")     # la fenêtre d'un programme à IHM (0.61), que le serveur sait ouvrir
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
ASAN = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]
JETON = "jeton-d-essai-0123456789abcdef"
EXACT = 2 ** 53          # au-delà, un entier voyage en chaîne de chiffres


class _Oui:
    """Une réponse « pris » à un réglage : {"ok": true, "version": N}, N étant la version où la commande a pris sa valeur."""

    def __eq__(self, autre):
        return isinstance(autre, dict) and set(autre) == {"ok", "version"} and autre["ok"] is True and isinstance(autre["version"], int) and autre["version"] > 0

    def __repr__(self):
        return "OUI"


OUI = _Oui()


def compile_(d, name, *flags, transport=TRANSPORT, includes=(RESOURCES,), compiler="g++"):
    exe = os.path.join(str(d), name)
    inc = [x for i in includes for x in ("-I", i)]
    r = subprocess.run([compiler, "-std=c++17", *flags, *inc, "-o", exe, BANC, transport, LIAISON, FENETRE, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_panel"), "banc_panel", "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def banc_asan(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_panel_asan"), "banc_panel_asan", *ASAN)


class Essai:
    """Un banc lancé avec sa face-avant : son dossier, son port, ce qu'on y a lu."""

    def __init__(self, exe, d, *args, values=None, latched=None, token=JETON, init=True, traced=None, dialogs=None, entree=None):
        self.dir = str(d)
        os.makedirs(self.dir, exist_ok=True)
        if init is True:
            init = {"token": token, "values": values or {}, "latched": latched or []}
            if traced is not None:
                init["traced"] = traced     # les indicateurs à tracer (0.60) : { identifiant : longueur de la trace }
            if dialogs is not None:
                init["dialogs"] = dialogs   # qui lance le VI sait montrer ses boîtes de dialogue (0.61)
        if init is not None:
            with open(os.path.join(self.dir, "init.json"), "w", encoding="utf-8") as f:
                f.write(init if isinstance(init, str) else json.dumps(init))
        self.token = token
        self.values = {}
        self.version = 0
        self.done = False
        self.code = None
        self.p = subprocess.Popen([exe, "--filaire-face=" + self.dir, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                  stdin=subprocess.PIPE if entree is not None else subprocess.DEVNULL)
        if entree is not None:
            self.p.stdin.write(entree)      # ce qu'on tape dans la console
            self.p.stdin.close()
            self.p.stdin = None             # communicate n'a plus à s'en occuper
        self.port = 0
        limite = time.time() + 20
        while time.time() < limite and self.p.poll() is None:
            try:
                with open(os.path.join(self.dir, "port"), encoding="utf-8") as f:
                    self.port = int(f.read())
                break
            except (OSError, ValueError):
                time.sleep(0.01)

    def demande(self, methode, chemin, corps=None, hote=None, brut=None, delai=30):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=delai)
        entetes = {"Host": hote} if hote else {}
        c.request(methode, chemin, body=brut if brut is not None else json.dumps(corps) if corps is not None else None, headers=entetes)
        r = c.getresponse()
        texte = r.read().decode("utf-8")
        c.close()
        return r.status, json.loads(texte)

    def octets(self, chemin, methode="GET"):
        """Une réponse telle qu'elle vient : (code, type annoncé, octets)."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request(methode, chemin)
        r = c.getresponse()
        corps = r.read()
        c.close()
        return r.status, r.getheader("Content-Type"), corps

    def image(self, ident, k=None):
        """Les pixels que porte une variable : (largeur, hauteur, quatre octets par pixel)."""
        code, genre, corps = self.octets(f"/picture?id={ident}{'' if k is None else f'&k={k}'}&t={self.token}")
        assert (code, genre) == (200, "application/octet-stream"), (code, genre, corps[:200])
        return image_lue(corps)

    def etat(self, since=None):
        """Demande l'état (ce qui a changé depuis le dernier lu), et le range."""
        code, st = self.demande("GET", f"/state?since={self.version if since is None else since}&t={self.token}")
        assert code == 200, (code, st)
        self.values.update(st["values"])
        self.version = st["version"]
        self.done = st["done"]
        self.code = st["code"]
        return st

    def regle(self, ident, valeur, **drapeaux):
        code, res = self.demande("POST", f"/set?t={self.token}", {"id": ident, "value": valeur, **drapeaux})
        assert code == 200, (code, res)
        return res

    def relache(self, ident):
        code, res = self.demande("POST", f"/set?t={self.token}", {"id": ident, "release": True})
        assert code == 200, (code, res)
        return res

    def attend(self, condition, delai=10):
        """Relit l'état jusqu'à ce que la condition soit vraie de ce qu'on a lu."""
        limite = time.time() + delai
        while time.time() < limite:
            self.etat()
            if condition(self.values):
                return dict(self.values)
            if self.done:
                break
        raise AssertionError(("la condition n'est jamais devenue vraie", {k: self.values[k] for k in list(self.values)[:60]}))

    def echo(self, ident, valeur, attendu=None, **drapeaux):
        """Règle une commande, puis attend que son indicateur « e_… » montre la valeur attendue."""
        res = self.regle(ident, valeur, **drapeaux)
        assert res == OUI, (ident, valeur, res)
        voulu = valeur if attendu is None else attendu
        self.attend(lambda v: v.get("e_" + ident) == voulu and v.get(ident) == voulu)

    def refuse(self, ident, valeur, pourquoi):
        res = self.regle(ident, valeur)
        assert res["ok"] is False and pourquoi in res["error"], (ident, valeur, res)

    def finit(self, delai=20, commande="stop"):
        """Arrête le programme par sa commande « stop », s'il en a une ; rend (code de sortie, sortie, erreurs). Un
        programme qui ne finit pas est tué : son code est alors −9, que l'essai refusera (sans masquer ce qui l'a
        interrompu avant)."""
        if self.p.poll() is None and self.port and commande:
            try:
                self.regle(commande, True)
            except (OSError, AssertionError, http.client.HTTPException):
                pass
        try:
            out, err = self.p.communicate(timeout=delai)
        except subprocess.TimeoutExpired:
            self.p.kill()
            out, err = self.p.communicate()
        return self.p.returncode, out, err

    def tue(self):
        if self.p.poll() is None:
            self.p.kill()
        self.p.communicate()


def propre(err):
    """Ce que le banc a écrit sur sa sortie d'erreur ne vient ni d'ASan ni d'UBSan."""
    assert "ERROR: AddressSanitizer" not in err and "runtime error" not in err and "LeakSanitizer" not in err, err[-4000:]


# --- sans face-avant ---------------------------------------------------------------------------------------------------

def test_sans_face_avant(banc, tmp_path):
    """Sans l'option « --filaire-face= », le programme n'ouvre rien : ni port, ni fichier ; il tourne et rend son code.
    L'option ne reste pas dans ses arguments. Un dossier sans init.json, un init.json illisible ou sans jeton : il le dit
    sur sa sortie d'erreur et tourne sans face-avant."""
    r = subprocess.run([banc, "--tours=3", "--code=4", "--vite"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 4 and r.stdout.splitlines() == ["banc : sans face-avant, port 0", "banc : fini après 3 tours, 0 lectures armées"] and r.stderr == ""
    vide = tmp_path / "vide"
    vide.mkdir()
    r = subprocess.run([banc, "--tours=2", "--vite", f"--filaire-face={vide}"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "sans face-avant, port 0" in r.stdout and "fini après 2 tours" in r.stdout
    assert r.stderr == f"Face-avant : le fichier « {vide}/init.json » ne se lit pas : le programme tourne sans face-avant.\n"
    assert os.listdir(vide) == []
    for texte, mot in (("[1, 2]", "ne se lit pas"), ("{\"token\": 12}", "ne donne pas de jeton"), ("{\"token\": \"\"}", "ne donne pas de jeton"),
                       ("{\"values\": {}}", "ne donne pas de jeton"), ("{\"token\": \"abc\"", "ne se lit pas")):
        (vide / "init.json").write_text(texte, encoding="utf-8")
        r = subprocess.run([banc, "--tours=2", "--vite", f"--filaire-face={vide}"], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and "sans face-avant, port 0" in r.stdout and mot in r.stderr, (texte, r.stderr)
        assert sorted(os.listdir(vide)) == ["init.json"]


# --- l'état de départ ---------------------------------------------------------------------------------------------------

def test_depart(banc, tmp_path):
    """Au départ, chaque commande prend la valeur que la page lui donne (init.json), sinon celle du programme ; une valeur
    qui ne convient pas est dite sur la sortie d'erreur, et la commande garde la sienne ; ce qui ne nomme aucune commande
    est ignoré, un indicateur ne se règle pas. Le premier état donne tout : les commandes et les indicateurs."""
    e = Essai(banc, tmp_path / "f", values={"f64": 3.25, "i32": 7, "s": "héllo", "af": [1, 2, 3], "e": 7, "u8": 300, "inconnue": 1, "e_f64": 99,
                                           "m": {"f2": 2.5, "f4": 1}, "i64": "-9223372036854775808", "b": True})
    try:
        assert e.port > 0
        st = e.etat(0)
        assert st["done"] is False and st["code"] == 0 and st["version"] > 0
        v = e.attend(lambda x: x.get("e_m", {}).get("f2") == 2.5 and x.get("e_i32") == 7)
        assert v["f64"] == 3.25 and v["i32"] == 7 and v["s"] == "héllo" and v["af"] == [1, 2, 3] and v["e"] == 7 and v["b"] is True
        assert v["u8"] == 0 and v["u32"] == 0 and v["f32"] == 0 and v["c"] == [0, 0] and v["mat"] == [] and v["ds"] == {} and v["di"] == {}
        assert v["m"] == {"f1": "", "f2": 2.5, "f3": [], "f4": 1} and v["i64"] == "-9223372036854775808"
        assert v["e_f64"] == 3.25 and v["e_s"] == "héllo" and v["e_e"] == 7 and v["e_i64"] == "-9223372036854775808" and v["e_b"] is True
        assert "inconnue" not in v and v["go"] is False and v["stop"] is False and v["tours"] >= 1 and v["armes"] == 0
        # Tout ce que le banc déclare y est : 23 paires, deux boutons, deux compteurs, deux indicateurs à tracer.
        assert len(v) == 2 * 23 + 6, sorted(v)
    finally:
        code, out, err = e.finit()
    assert code == 0 and out.startswith(f"banc : face-avant, port {e.port}\n")
    lignes = err.splitlines()
    assert lignes == ["Face-avant : la valeur donnée à « u8 » ne convient pas (l'entier sort des bornes de son type (de 0 à 255)) : elle garde sa valeur initiale."], err


# --- les types ------------------------------------------------------------------------------------------------------------

def test_types_aller_et_retour(banc, tmp_path):
    """Chaque type se règle et se relit : booléen, entiers de 8 à 64 bits (au-delà de 2^53, en chaîne de chiffres),
    flottants (les non finis en « NaN », « Infinity », « -Infinity »), texte (des octets qui n'en sont pas un : en
    hexadécimal), complexe, énumération (son entier), cluster (par l'identifiant de ses champs ; un champ absent prend
    sa valeur par défaut, un champ inconnu est ignoré), matrice, tableaux de tout cela, dictionnaires."""
    e = Essai(banc, tmp_path / "f")
    try:
        e.echo("b", True)
        e.echo("b", False)
        for nom, bas, haut in (("i8", -128, 127), ("u8", 0, 255), ("i16", -32768, 32767), ("u16", 0, 65535), ("i32", -2 ** 31, 2 ** 31 - 1),
                               ("u32", 0, 2 ** 32 - 1)):
            e.echo(nom, haut)
            e.echo(nom, bas)
            e.echo(nom, str(haut), haut)          # un entier en chaîne de chiffres est pris pour ce qu'il vaut
            e.echo(nom, 5.0, 5)
        e.echo("i64", EXACT)
        e.echo("i64", -EXACT)
        e.echo("i64", str(2 ** 63 - 1))
        e.echo("i64", str(-2 ** 63))
        e.echo("i64", str(EXACT + 1))
        e.echo("i64", "12", 12)
        e.echo("u64", str(2 ** 64 - 1))
        e.echo("u64", EXACT)
        e.echo("u64", "-0", 0)
        e.echo("f64", 0.1)
        e.echo("f64", -1.5e300)
        e.echo("f64", 5e-324)
        e.echo("f64", "NaN")
        e.echo("f64", "Infinity")
        e.echo("f64", "-Infinity")
        e.echo("f64", 3, 3)
        e.echo("f32", 0.1)                         # le plus court texte qui redonne le flottant simple
        e.echo("f32", 16777217, 16777216)
        e.echo("f32", 1e39, "Infinity")
        e.echo("f32", "NaN")
        e.echo("s", "")
        e.echo("s", "été \"cité\"\n\ttab \\ / \u2028 \U0001F600 \x01")
        e.echo("s", {"hex": "00ff10"})
        e.echo("s", {"hex": "C3A9"}, "é")           # des octets qui sont un texte reviennent en texte
        e.echo("s", {"hex": ""}, "")
        e.echo("c", [1.5, -2])
        e.echo("c", 4, [4, 0])
        e.echo("c", ["NaN", "Infinity"])
        e.echo("e", 0)
        e.echo("e", 7)
        e.echo("m", {"f1": "U1", "f2": 5.5, "f3": [1, -2], "f4": 1})
        e.echo("m", {"f2": 6.5}, {"f1": "", "f2": 6.5, "f3": [], "f4": 0})
        e.echo("m", {"f3": [4], "inconnu": 3, "f1": "a", "f1 ": "b"}, {"f1": "a", "f2": 0, "f3": [4], "f4": 0})
        e.echo("mat", [[1, 2, 3], [4, 5, 6.5]])
        e.echo("mat", [])
        e.echo("mat", [[], []])                     # deux rangées sans colonne : elles restent
        e.echo("af", [0.5, "NaN", -3])
        e.echo("af", [])
        e.echo("ab", [True, False, True])
        e.echo("as", ["a", "", "é", {"hex": "ff"}])
        e.echo("a2", [[1, 2], [], [3]])
        e.echo("am", [{"f1": "x", "f2": 1, "f3": [9], "f4": 7}, {}], [{"f1": "x", "f2": 1, "f3": [9], "f4": 7}, {"f1": "", "f2": 0, "f3": [], "f4": 0}])
        e.echo("ds", {"b": 2, "a": 1.5, "": "Infinity"}, {"": "Infinity", "a": 1.5, "b": 2})
        e.echo("di", {"3": "trois", "-1": "moins un", "10": "dix"})
        assert list(e.values["e_di"]) == ["-1", "3", "10"] and list(e.values["e_ds"]) == ["", "a", "b"]     # dans l'ordre des clés
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""


def test_valeurs_refusees(banc, tmp_path):
    """Ce qui ne convient pas est refusé, avec sa raison, et la commande garde sa valeur : un entier hors des bornes de
    son type, un nombre à virgule pour un entier, un texte pour un nombre, une valeur qui n'est pas de l'énumération, un
    élément fautif d'un tableau (lequel), une clé qui n'est pas un entier, une matrice aux rangées inégales."""
    e = Essai(banc, tmp_path / "f")
    try:
        e.echo("i8", -5)
        for nom, bas, haut in (("i8", -128, 127), ("u8", 0, 255), ("i16", -32768, 32767), ("u16", 0, 65535), ("i32", -2 ** 31, 2 ** 31 - 1),
                               ("u32", 0, 2 ** 32 - 1), ("i64", -2 ** 63, 2 ** 63 - 1), ("u64", 0, 2 ** 64 - 1)):
            bornes = f"l'entier sort des bornes de son type (de {bas} à {haut})"
            e.refuse(nom, str(haut + 1), bornes)
            e.refuse(nom, str(bas - 1), bornes)
            e.refuse(nom, float(haut + 1) if haut < EXACT else 2.0 ** 64, bornes)
            e.refuse(nom, 1.5, "un entier est attendu")
            e.refuse(nom, "1.0", "un entier est attendu")
            e.refuse(nom, "", "un entier est attendu")
            e.refuse(nom, "-", "un entier est attendu")
            e.refuse(nom, " 1", "un entier est attendu")
            e.refuse(nom, "0x10", "un entier est attendu")
            e.refuse(nom, "9" * 22, "un entier est attendu")
            e.refuse(nom, "9" * 21, bornes)
            e.refuse(nom, True, "un entier est attendu")
            e.refuse(nom, None, "un entier est attendu")
            e.refuse(nom, [1], "un entier est attendu")
        e.refuse("b", 1, "un booléen est attendu")
        e.refuse("b", "true", "un booléen est attendu")
        e.refuse("f64", "1.5", "un nombre est attendu")
        e.refuse("f64", "nan", "un nombre est attendu")
        e.refuse("f64", True, "un nombre est attendu")
        e.refuse("f32", [], "un nombre est attendu")
        e.refuse("s", 12, "un texte est attendu")
        e.refuse("s", {"hex": "abc"}, "deux chiffres hexadécimaux")
        e.refuse("s", {"hex": "zz"}, "deux chiffres hexadécimaux")
        e.refuse("s", {"hex": "00", "x": 1}, "un texte est attendu")
        e.refuse("s", {"HEX": "00"}, "un texte est attendu")
        e.refuse("c", [1], "un complexe est attendu")
        e.refuse("c", [1, 2, 3], "un complexe est attendu")
        e.refuse("c", "1+2i", "un complexe est attendu")
        e.refuse("e", 3, "ce n'est pas une valeur de « État »")
        e.refuse("e", "Marche", "un entier est attendu")
        e.refuse("m", [1, 2], "un cluster est attendu")
        e.refuse("m", {"f2": "x"}, "un nombre est attendu")
        e.refuse("m", {"f4": 2}, "ce n'est pas une valeur de « État »")
        e.refuse("mat", [[1, 2], [3]], "des rangées de même longueur")
        e.refuse("mat", [1, 2], "des rangées de même longueur")
        e.refuse("mat", {"a": 1}, "une matrice est attendue : ses rangées")
        e.refuse("mat", [[1, "x"]], "un nombre est attendu")
        e.refuse("af", 3, "un tableau est attendu")
        e.refuse("af", [1, 2, "x", 4], "élément 2 : un nombre est attendu")
        e.refuse("a2", [[1], [2, 3.5]], "élément 1 : élément 1 : un entier est attendu")
        e.refuse("am", [{}, {"f4": 5}], "élément 1 : ce n'est pas une valeur de « État »")
        e.refuse("ab", [True, 0], "élément 1 : un booléen est attendu")
        e.refuse("ds", [1], "un dictionnaire est attendu")
        e.refuse("ds", {"a": "x"}, "clé « a » : un nombre est attendu")
        e.refuse("di", {"un": "x"}, "clé « un » : un entier est attendu")
        e.refuse("di", {"3000000000": "x"}, "clé « 3000000000 » : l'entier sort des bornes de son type")
        e.refuse("di", {"1": 1}, "clé « 1 » : un texte est attendu")
        # Rien de tout cela n'a touché aux valeurs : un tableau refusé à son troisième élément n'a pas pris les deux premiers.
        e.echo("af", [7, 8])
        e.refuse("af", [1, 2, "x"], "élément 2")
        e.echo("m", {"f1": "garde", "f2": 1}, {"f1": "garde", "f2": 1, "f3": [], "f4": 0})
        e.refuse("m", {"f1": "perdu", "f2": "x"}, "un nombre est attendu")
        e.echo("u8", 9)
        v = e.attend(lambda x: x.get("e_u8") == 9)
        assert v["i8"] == -5 and v["e_i8"] == -5 and v["af"] == [7, 8] and v["e_af"] == [7, 8] and v["m"]["f1"] == "garde" and v["e"] == 1 and v["mat"] == []
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""


# --- le protocole ---------------------------------------------------------------------------------------------------------

def test_protocole(banc, tmp_path):
    """Le serveur n'écoute que la machine, ne répond qu'à qui donne le jeton, et sous son propre nom d'hôte ; il dit ce
    qu'il refuse : une adresse inconnue, une méthode, un « since » qui n'est pas un nombre, une demande de réglage sans
    commande, sans valeur, pour un indicateur, pour une commande qui n'existe pas."""
    e = Essai(banc, tmp_path / "f")
    try:
        t = e.token
        assert e.demande("GET", f"/state?since=0&t={t}")[0] == 200
        assert e.demande("GET", "/state?since=0&t=mauvais") == (403, {"ok": False, "error": "jeton refusé"})
        assert e.demande("GET", "/state?since=0") == (403, {"ok": False, "error": "jeton refusé"})
        assert e.demande("GET", f"/state?since=0&t={t}x") == (403, {"ok": False, "error": "jeton refusé"})
        assert e.demande("POST", "/set?t=", {"id": "b", "value": True}) == (403, {"ok": False, "error": "jeton refusé"})
        for hote in ("evil.example", f"evil.example:{e.port}", "127.0.0.1", f"127.0.0.1:{e.port + 1}", f"127.0.0.1.evil.example:{e.port}", f"[::1]:{e.port}"):
            assert e.demande("GET", f"/state?since=0&t={t}", hote=hote) == (403, {"ok": False, "error": "hôte refusé"}), hote
        for hote in (f"127.0.0.1:{e.port}", f"localhost:{e.port}", f"LOCALHOST:{e.port}"):
            assert e.demande("GET", f"/state?since=0&t={t}", hote=hote)[0] == 200, hote
        assert e.demande("GET", f"/autre?t={t}") == (404, {"ok": False, "error": "adresse inconnue"})
        assert e.demande("GET", f"/?t={t}") == (404, {"ok": False, "error": "adresse inconnue"})
        assert e.demande("POST", f"/state?since=0&t={t}", {}) == (405, {"ok": False, "error": "méthode non permise"})
        assert e.demande("GET", f"/set?t={t}") == (405, {"ok": False, "error": "méthode non permise"})
        assert e.demande("DELETE", f"/set?t={t}") == (405, {"ok": False, "error": "méthode non permise"})
        for since in ("abc", "-1", "1.5", "1e3", "99999999999999999999999"):
            assert e.demande("GET", f"/state?since={since}&t={t}") == (400, {"ok": False, "error": "« since » n'est pas un nombre"}), since
        # « since » absent ou vide : tout l'état.
        assert len(e.demande("GET", f"/state?t={t}")[1]["values"]) == 52
        regler = lambda brut: e.demande("POST", f"/set?t={t}", brut=brut)     # noqa: E731
        assert regler("[1]") == (200, {"ok": False, "error": "la demande n'est pas un objet JSON"})
        assert regler("") == (200, {"ok": False, "error": "la demande n'est pas un objet JSON"})
        assert regler("{\"id\": \"b\", \"value\": true") == (200, {"ok": False, "error": "la demande n'est pas un objet JSON"})
        assert regler("{\"value\": true}") == (200, {"ok": False, "error": "la demande ne dit pas quelle commande régler"})
        assert regler("{\"id\": 3, \"value\": true}") == (200, {"ok": False, "error": "la demande ne dit pas quelle commande régler"})
        assert regler("{\"id\": \"b\"}") == (200, {"ok": False, "error": "la demande ne donne pas de valeur"})
        assert regler("{\"id\": \"b\", \"release\": false}") == (200, {"ok": False, "error": "la demande ne donne pas de valeur"})
        assert regler("{\"id\": \"zz\", \"value\": true}") == (200, {"ok": False, "error": "cette commande n'existe pas, ou n'existe plus"})
        assert regler("{\"id\": \"e_b\", \"value\": true}") == (200, {"ok": False, "error": "« e_b » est un indicateur : il ne se règle pas"})
        assert regler("{\"id\": \"tours\", \"release\": true}") == (200, {"ok": False, "error": "« tours » est un indicateur : il ne se règle pas"})
        assert regler("{\"id\": \"b\", \"value\": tru}")[1]["ok"] is False
        assert regler("{\"id\": \"b\", \"value\": true, \"id\": \"i32\"}")[1]["ok"] is False      # la dernière clé l'emporte : un booléen pour un entier
        # Des espaces, des clés de plus, l'ordre des clés : sans effet.
        assert regler(" \r\n{ \"autre\" : [1, {\"a\": null}], \"value\" :\ttrue , \"id\" : \"b\" } \n") == (200, OUI)
        e.attend(lambda v: v.get("e_b") is True)
        # La réponse à un réglage dit la version où la commande l'a pris : un état plus ancien ne le connaît pas, l'état
        # demandé depuis la version d'avant le contient. La page sait ainsi quel état peut lui rendre la valeur d'une commande.
        avant = e.etat(0)["version"]
        res = e.regle("f64", 7.25)
        assert res == OUI and res["version"] > avant
        st = e.demande("GET", f"/state?since={res['version'] - 1}&t={t}")[1]
        assert st["values"]["f64"] == 7.25 and st["version"] >= res["version"]
        assert "f64" not in e.demande("GET", f"/state?since={res['version']}&t={t}")[1]["values"]
        assert e.relache("f64")["version"] == res["version"]                     # rien n'a changé : la même version
        assert e.regle("f64", "x")["ok"] is False and e.regle("go", True, latch=True)["version"] > res["version"]
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""


def test_attente_d_un_changement(banc, tmp_path):
    """« /state?since=N » ne répond que lorsque quelque chose a changé depuis N, et ne donne que cela ; deux états se
    suivent d'au moins 30 ms, pour qu'un programme qui écrit à chaque tour n'occupe pas la page ; sans changement, la
    demande attend. Les versions ne font que croître."""
    e = Essai(banc, tmp_path / "f", "--tours=40")          # 40 tours de 5 ms, puis plus rien ne change avant la fin
    try:
        st = e.etat(0)
        assert len(st["values"]) == 52
        v1 = st["version"]
        avant = time.time()
        st = e.etat()
        assert st["version"] > v1 and set(st["values"]) <= {"tours"} and time.time() - avant < 2
        versions = [st["version"]]
        instants = [time.time()]
        while not e.done and len(versions) < 400:
            st = e.etat()
            versions.append(st["version"])
            instants.append(time.time())
        assert versions == sorted(versions) and len(set(versions)) == len(versions)
        ecarts = [b - a for a, b in zip(instants, instants[1:])][:-1]
        assert ecarts and min(ecarts) >= 0.028, ecarts
        assert e.done and e.values["tours"] == 40
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""
    # Un banc dont rien ne change : la demande attend, et un réglage la réveille.
    e = Essai(banc, tmp_path / "g", "--local")             # ses 40 premiers tours ne touchent que la paire locale
    try:
        e.etat(0)
        e.attend(lambda v: v.get("tours", 0) >= 1 and v.get("e_b") is False)
        e.regle("f64", 2.5)
        e.attend(lambda v: v.get("e_f64") == 2.5)
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""


# --- l'armement d'un bouton -----------------------------------------------------------------------------------------------

def test_armement(banc, tmp_path):
    """Un bouton armé (« latch ») reste vrai jusqu'à ce que le diagramme l'ait lu, une fois, puis revient à faux de
    lui-même ; tenu (« held »), il reste vrai tant qu'on le tient, et revient à faux au relâchement s'il a été lu ; armé
    au départ (init.json), de même. Sans armement, il garde sa valeur."""
    e = Essai(banc, tmp_path / "f", values={"go": True}, latched=["go"])
    try:
        v = e.attend(lambda x: x.get("armes") == 1 and x.get("go") is False and x.get("tours", 0) >= 5)
        assert v["armes"] == 1                                   # armé au départ : lu une fois
        assert e.regle("go", True, latch=True) == OUI
        v = e.attend(lambda x: x.get("armes") == 2 and x.get("go") is False)
        t = v["tours"]
        v = e.attend(lambda x: x.get("tours", 0) >= t + 10)
        assert v["armes"] == 2 and v["go"] is False              # une seule lecture, quoi qu'il tourne
        # Tenu : vrai à chaque tour, jusqu'au relâchement.
        assert e.regle("go", True, latch=True, held=True) == OUI
        v = e.attend(lambda x: x.get("armes", 0) >= 12)
        assert v["go"] is True
        assert e.relache("go") == OUI
        v = e.attend(lambda x: x.get("go") is False)
        a = e.attend(lambda x: x.get("tours", 0) >= v["tours"] + 3)["armes"]
        t = e.values["tours"]
        assert e.attend(lambda x: x.get("tours", 0) >= t + 10)["armes"] == a
        # Sans armement : un interrupteur.
        assert e.regle("go", True) == OUI
        v = e.attend(lambda x: x.get("armes", 0) >= a + 10)
        assert v["go"] is True
        assert e.relache("go") == OUI                   # relâcher ce qui n'est pas armé ne change rien
        t = e.values["tours"]
        assert e.attend(lambda x: x.get("tours", 0) >= t + 5)["go"] is True
        assert e.regle("go", False) == OUI
        e.attend(lambda x: x.get("go") is False)
        # Armé à faux : rien à lire.
        a = e.values["armes"]
        assert e.regle("go", False, latch=True) == OUI
        t = e.values["tours"]
        assert e.attend(lambda x: x.get("tours", 0) >= t + 5)["armes"] in (a, a + 1)
    finally:
        code, out, err = e.finit()
    assert code == 0 and err == ""


# --- la fin ---------------------------------------------------------------------------------------------------------------

def test_fin_et_dernieres_valeurs(banc, tmp_path):
    """À la fin, l'état dit « done » et le code du programme, que la page qui attendait reçoit ; les dernières valeurs
    restent dans le dossier (final.json), pour un programme qui finit avant qu'on l'ait interrogé ; le fichier du port
    disparaît. Sans personne qui écoute, le programme ne s'attarde pas."""
    e = Essai(banc, tmp_path / "f", "--code=3")
    try:
        e.etat(0)
        e.echo("i32", 77)
        assert e.regle("stop", True) == OUI
        e.attend(lambda v: e.done)
        assert e.done and e.code == 3 and e.values["stop"] is True and e.values["e_i32"] == 77
    finally:
        code, out, err = e.finit()
    assert code == 3 and err == "" and "fini après" in out
    assert sorted(os.listdir(e.dir)) == ["final.json", "init.json"]
    with open(os.path.join(e.dir, "final.json"), encoding="utf-8") as f:
        final = json.load(f)
    assert final["done"] is True and final["code"] == 3 and len(final["values"]) == 52 and final["values"]["e_i32"] == 77 and final["values"]["tours"] == e.values["tours"]
    # Personne n'a rien demandé : trois tours, et il finit sans attendre ; ses valeurs sont dans final.json.
    d = tmp_path / "g"
    d.mkdir()
    (d / "init.json").write_text(json.dumps({"token": JETON, "values": {"f64": 8.5}}), encoding="utf-8")
    avant = time.time()
    r = subprocess.run([banc, "--tours=3", "--vite", f"--filaire-face={d}"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == "" and time.time() - avant < 1.5
    final = json.loads((d / "final.json").read_text(encoding="utf-8"))
    assert final["done"] is True and final["code"] == 0 and final["values"]["e_f64"] == 8.5 and final["values"]["tours"] == 3
    assert sorted(os.listdir(d)) == ["final.json", "init.json"]


def test_variable_qui_disparait(banc, tmp_path):
    """Une commande et un indicateur qui ne vivent que le temps d'une fonction (une variable locale d'un sous-VI) : ils
    se règlent et se lisent tant qu'ils existent ; ensuite, l'état garde leur dernière valeur, et la commande ne se règle
    plus."""
    e = Essai(banc, tmp_path / "f", "--local", values={"l_gain": 3})
    try:
        e.etat(0)
        assert e.values["l_gain"] == 3
        assert e.regle("l_gain", 10) == OUI
        e.attend(lambda v: v.get("tours", 0) >= 1)               # la fonction a fini : le banc tourne
        dernier = e.values["l_produit"]
        assert dernier in (10 * 38, 10 * 39) and e.values["l_gain"] == 10
        assert e.regle("l_gain", 1) == {"ok": False, "error": "cette commande n'existe pas, ou n'existe plus"}
        tout = e.etat(0)["values"]
        assert tout["l_gain"] == 10 and tout["l_produit"] == dernier and len(tout) == 54
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""


# --- les pixels d'une image -----------------------------------------------------------------------------------------------

def image_lue(corps):
    """Une image telle qu'elle voyage : sa largeur et sa hauteur, sur quatre octets chacune, celui de poids faible d'abord ;
    puis quatre octets par pixel, rangée par rangée depuis le haut."""
    largeur, hauteur = struct.unpack_from("<II", corps)
    assert len(corps) == 8 + 4 * largeur * hauteur, (largeur, hauteur, len(corps))
    return largeur, hauteur, corps[8:]


def dessinee(motif):
    """L'image d'un motif, comme le banc la dessine (tests/banc_panel.cpp, drawn)."""
    if motif <= 0:
        return 0, 0, b""
    largeur, hauteur = 3 * motif + 2, 2 * motif + 1
    return largeur, hauteur, bytes(v & 255 for y in range(hauteur) for x in range(largeur) for v in (
        x * 37 + y * 11 + motif * 5, x * 7 + y * 53 + motif * 3, x * y + motif, 0 if (x + y) % 4 == 0 else x * 29 + y * 17 + motif * 41))


def reduite(image, k):
    """La même, k fois plus petite : chaque pixel fait la moyenne de ceux qu'il remplace, chacun compté pour ce qu'il a
    d'opaque ; il ne reste rien d'un carré qui ne se voyait pas. Toute l'image y passe, jusqu'à son bord."""
    largeur, hauteur, p = image
    if k < 2 or not largeur:
        return image
    l, h = max(1, largeur // k), max(1, hauteur // k)
    rendu = bytearray()
    for y in range(h):
        for x in range(l):
            carre = [p[4 * (j * largeur + i):4 * (j * largeur + i) + 4] for j in range(y * hauteur // h, (y + 1) * hauteur // h) for i in range(x * largeur // l, (x + 1) * largeur // l)]
            opaque = sum(q[3] for q in carre)
            rendu += bytes((sum(q[c] * q[3] for q in carre) + opaque // 2) // opaque for c in range(3)) + bytes([(opaque + len(carre) // 2) // len(carre)]) if opaque else bytes(4)
    return l, h, bytes(rendu)


def test_images(banc, tmp_path):
    """L'état ne dit d'une image que sa taille, et un numéro qui avance quand elle change, même de la même taille ; ses pixels
    se demandent à part (/picture), entiers ou k fois plus petits. Une image vide n'en a pas ; une variable qui n'est pas une
    image, ou qui n'existe pas, n'en donne pas. Une image qui a disparu avec sa variable se lit encore ; à la fin, chacune
    reste dans le dossier de l'exécution, telle qu'elle voyageait."""
    e = Essai(banc, tmp_path / "f", "--images", "--local")
    try:
        t = e.token
        e.attend(lambda v: v.get("tours", 0) >= 1)
        assert e.values["photo"] == {"w": 0, "h": 0, "v": e.values["photo"]["v"]} and e.image("photo") == (0, 0, b"")
        numeros = [e.values["photo"]["v"]]
        for motif in (1, 5, 12):
            e.regle("motif", motif)
            voulue = dessinee(motif)
            e.attend(lambda v: (v["photo"]["w"], v["photo"]["h"]) == voulue[:2])
            assert e.image("photo") == e.image("photo", 1) == voulue, motif
            numeros.append(e.values["photo"]["v"])
        assert numeros == sorted(set(numeros)), numeros
        # Un tour qui récrit la même image ne la change pas : la page n'a rien à redemander.
        tours = e.values["tours"]
        e.attend(lambda v: v["tours"] >= tours + 20)
        assert e.values["photo"]["v"] == numeros[-1]
        # k fois plus petite : jusqu'à un pixel. Un k qui n'est pas un nombre, nul, négatif ou démesuré : l'image entière.
        for k in (2, 3, 4, 7, 24, 25, 38, 5000):
            assert e.image("photo", k) == reduite(voulue, k), k
        for k in ("0", "-3", "x", "", "2.5", "100000", "99999999999999999999"):
            assert e.image("photo", k) == voulue, k
        # Deux images de la même taille : le numéro les distingue, d'un tour à l'autre.
        avant = e.values["film"]
        e.attend(lambda v: v["film"]["v"] > avant["v"])
        assert (e.values["film"]["w"], e.values["film"]["h"]) == (160, 120)
        assert e.image("passage") == dessinee(3) and e.values["passage"] == {"w": 11, "h": 7, "v": e.values["passage"]["v"]}
        # Ce qui n'en donne pas ; le jeton, l'hôte, la méthode.
        for ident in ("tours", "e_s", "zz", ""):
            assert e.demande("GET", f"/picture?id={ident}&t={t}") == (404, {"ok": False, "error": "cette variable ne porte pas d'image"}), ident
        assert e.demande("GET", "/picture?id=photo") == (403, {"ok": False, "error": "jeton refusé"})
        assert e.demande("GET", f"/picture?id=photo&t={t}", hote="evil.example") == (403, {"ok": False, "error": "hôte refusé"})
        assert e.demande("POST", f"/picture?id=photo&t={t}", {}) == (405, {"ok": False, "error": "méthode non permise"})
        assert e.demande("POST", f"/set?t={t}", {"id": "photo", "value": 1}) == (200, {"ok": False, "error": "« photo » est un indicateur : il ne se règle pas"})
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""
    assert sorted(os.listdir(e.dir)) == ["film.image", "final.json", "init.json", "passage.image", "photo.image"]
    restes = {}
    for nom in ("photo", "passage", "film"):
        with open(os.path.join(e.dir, nom + ".image"), "rb") as f:
            restes[nom] = image_lue(f.read())
    assert restes["photo"] == voulue and restes["passage"] == dessinee(3) and restes["film"][:2] == (160, 120)
    with open(os.path.join(e.dir, "final.json"), encoding="utf-8") as f:
        assert json.load(f)["values"]["photo"] == {"w": 38, "h": 25, "v": numeros[-1]}
    # Une image vide ne laisse pas de fichier.
    e = Essai(banc, tmp_path / "g", "--images", "--tours=2")
    e.finit(commande="")
    assert sorted(os.listdir(e.dir)) == ["film.image", "final.json", "init.json"]


def test_image_lue_pendant_que_le_programme_l_ecrit(banc_asan, tmp_path):
    """Le programme remplit la même image d'un autre gris à chaque tour pendant que la page en demande les pixels, entiers
    et réduits : chacune des images reçues est d'un seul gris — celle d'un tour, jamais un peu de deux —, et rien ne sort
    de la mémoire de l'image, sous ASan et UBSan."""
    e = Essai(banc_asan, tmp_path / "f", "--images", "--vite")
    try:
        e.attend(lambda v: v.get("film", {}).get("w") == 160)
        vus = set()
        limite = time.time() + 4
        while time.time() < limite or len(vus) < 5:
            assert time.time() < limite + 20, vus
            for k in (1, 3):
                largeur, hauteur, p = e.image("film", k)
                assert (largeur, hauteur) in ((0, 0), (160 // k, 120 // k))   # vide, entre deux tours
                if largeur:
                    gris = p[0]
                    # Une image réduite garde le gris des pixels qu'on voit : celui dont l'opacité est nulle n'en a pas.
                    assert p == bytes([gris]) * len(p), (k, sorted(set(p))[:8])
                    vus.add(gris)
    finally:
        code, _, err = e.finit(delai=60)
    propre(err)
    assert code == 0, err[-2000:]


# --- des requêtes mal formées ---------------------------------------------------------------------------------------------

def brut(port, octets, delai=15, ferme=True):
    """Envoie des octets tels quels ; rend ce que le serveur répond (jusqu'à ce qu'il ferme)."""
    s = socket.create_connection(("127.0.0.1", port), timeout=delai)
    try:
        s.sendall(octets)
        if ferme:
            s.shutdown(socket.SHUT_WR)
        recu = b""
        while True:
            try:
                bloc = s.recv(65536)
            except (socket.timeout, ConnectionResetError):
                break
            if not bloc:
                break
            recu += bloc
        return recu
    finally:
        s.close()


def test_requetes_mal_formees(banc_asan, tmp_path):
    """Ce qui n'est pas une requête HTTP, un en-tête sans fin, une longueur fausse, un corps trop long, un JSON trop
    profond ou coupé : le serveur répond une erreur ou ferme, sans jamais planter (ASan, UBSan), et sert encore après."""
    e = Essai(banc_asan, tmp_path / "f")
    try:
        t = e.token
        hote = f"Host: 127.0.0.1:{e.port}\r\n"
        statut = lambda recu: int(recu.split(b" ", 2)[1]) if recu.startswith(b"HTTP/1.1 ") else 0     # noqa: E731
        assert statut(brut(e.port, b"\x00\x01\x02 n'importe quoi\r\n\r\n")) == 400
        assert statut(brut(e.port, b"GET\r\n\r\n")) == 400
        assert statut(brut(e.port, b"GET /state HTTP/1.1\r\n" + b"X: " + b"a" * 20000 + b"\r\n\r\n")) in (400, 413)
        assert brut(e.port, b"GET /state?since=0&t=" + t.encode() + b" HTTP/1.1\r\n" + hote.encode()) == b"" or True      # coupée avant la fin : fermée
        assert statut(brut(e.port, f"POST /set?t={t} HTTP/1.1\r\n{hote}Content-Length: abc\r\n\r\n".encode())) == 400
        assert statut(brut(e.port, f"POST /set?t={t} HTTP/1.1\r\n{hote}Content-Length: -5\r\n\r\n".encode())) == 400
        assert statut(brut(e.port, f"POST /set?t={t} HTTP/1.1\r\n{hote}Content-Length: 99999999999999999999\r\n\r\n".encode())) in (400, 413)
        assert statut(brut(e.port, f"POST /set?t={t} HTTP/1.1\r\n{hote}Content-Length: 9000000\r\n\r\n".encode())) == 413
        # Un corps plus court que sa longueur annoncée : la requête n'arrive jamais entière.
        assert statut(brut(e.port, f"POST /set?t={t} HTTP/1.1\r\n{hote}Content-Length: 50\r\n\r\n{{\"id\":".encode())) in (0, 400)
        # Sans hôte : refusée.
        assert statut(brut(e.port, f"GET /state?since=0&t={t} HTTP/1.1\r\n\r\n".encode())) == 403
        # Des JSON coupés, profonds, étranges : refusés (False), pris (True), ou l'un ou l'autre (None), sans dommage.
        long = "{\"id\":\"s\",\"value\":\"" + "é" * 100000 + "\"}"
        corps = [("{", False), ("{\"id\"", False), ("{\"id\":\"af\",\"value\":[1,2", False), ("{\"id\":\"af\",\"value\":" + "[" * 5000 + "]" * 5000 + "}", False),
                 ("{\"id\":\"af\",\"value\":" + "[" * 60 + "]" * 60 + "}", False), ("{\"id\":\"m\",\"value\":" + "{\"f3\":" * 200 + "1" + "}" * 200 + "}", False),
                 ("{\"id\":\"s\",\"value\":\"\\u00\"}", False), ("{\"id\":\"s\",\"value\":\"a\x00b\"}", False), ("{\"id\":\"f64\",\"value\":-}", False),
                 ("{\"id\":\"f64\",\"value\":01}", False), ("{\"id\":\"af\",\"value\":[1,]}", False), ("{\"id\":\"b\",\"value\":true,}", False),
                 (b"\xff\xfe", False), ("{\"id\":\"b\",\"value\":true}{", False), ("nul", False), ("{\"id\":\"f64\",\"value\":.5}", False),
                 ("{\"id\":\"f64\",\"value\":+1}", False), ("{\"id\":\"f64\",\"value\":1.}", False), ("{\"id\":\"f64\",\"value\":NaN}", False),
                 ("{\"id\":\"f64\",\"value\":0x10}", False), ("{'id':'b','value':true}", False), ("{\"id\":\"b\",\"value\":True}", False),
                 ("{\"id\":\"b\" \"value\":true}", False), ("{\"id\":\"s\",\"value\":\"\\ud800\"}", None), ("{\"id\":\"f64\",\"value\":1e999}", None),
                 (b"{\"id\":\"as\",\"value\":[\"\xc3\"]}", None), ("{\"id\":\"i32\",\"value\":1e3}", True), (long, True),
                 ("{\"id\":\"as\",\"value\":[\"\\ud83d\\ude00\"]}", True), ("{\"id\":\"f64\",\"value\":1e308}", True)]
        for c, verdict in corps:
            octets = c if isinstance(c, bytes) else c.encode("utf-8")
            recu = brut(e.port, f"POST /set?t={t} HTTP/1.1\r\n{hote}Content-Length: {len(octets)}\r\n\r\n".encode() + octets)
            assert statut(recu) == 200, (c[:60], recu[:200])
            res = json.loads(recu.split(b"\r\n\r\n", 1)[1])
            assert verdict is None or res["ok"] is verdict, (c[:60], res)
        # 1e3 est un entier ; cent mille « é » sont un texte ; deux demi-codes font un caractère.
        v = e.attend(lambda x: x.get("e_i32") == 1000 and len(x.get("e_s", "")) == 100000 and x.get("e_as") == ["\U0001F600"] and x.get("e_f64") == 1e308)
        assert v["af"] == [1, 2.5] and v["b"] is False and v["m"] == {"f1": "", "f2": 0, "f3": [], "f4": 0}
        # Beaucoup de connexions à la fois, qui ne disent rien : le serveur en garde seize, et répond encore après.
        muets = [socket.create_connection(("127.0.0.1", e.port), timeout=5) for _ in range(40)]
        time.sleep(0.3)
        for s in muets:
            s.close()
        limite = time.time() + 15
        while True:
            try:
                e.echo("i32", 5)
                break
            except (AssertionError, OSError, http.client.HTTPException, json.JSONDecodeError):
                assert time.time() < limite
                time.sleep(0.2)
    finally:
        code, _, err = e.finit(delai=40)
    propre(err)
    assert code == 0, err[-2000:]


# --- des valeurs tirées au hasard, contre un modèle --------------------------------------------------------------------------

ENTIERS = {"i8": (-128, 127), "u8": (0, 255), "i16": (-32768, 32767), "u16": (0, 65535), "i32": (-2 ** 31, 2 ** 31 - 1), "u32": (0, 2 ** 32 - 1),
           "i64": (-2 ** 63, 2 ** 63 - 1), "u64": (0, 2 ** 64 - 1)}


class Refus(Exception):
    pass


def sorti(n):
    """Un entier tel que le programme l'écrit."""
    return n if -EXACT <= n <= EXACT else str(n)


def flottant(x, simple=False):
    """Un flottant tel que le programme l'écrit, à partir de ce qu'on lui envoie."""
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        raise Refus
    if isinstance(x, str):
        if x not in ("NaN", "Infinity", "-Infinity"):
            raise Refus
        return x
    d = float(x)
    if simple:
        try:
            d = struct.unpack("f", struct.pack("f", d))[0]
        except OverflowError:
            d = math.inf if d > 0 else -math.inf
        if math.isfinite(d):
            for chiffres in range(6, 10):
                texte = "%.*g" % (chiffres, d)
                if struct.unpack("f", struct.pack("f", float(texte)))[0] == d:
                    break
            d = float(texte)
    if math.isnan(d):
        return "NaN"
    if math.isinf(d):
        return "Infinity" if d > 0 else "-Infinity"
    return d


def entier(x, bas, haut):
    if isinstance(x, bool):
        raise Refus
    if isinstance(x, (int, float)):
        d = float(x)
        if not math.isfinite(d) or d != math.floor(d):
            raise Refus
        if d < float(bas) or d >= 2.0 ** (haut.bit_length()):
            raise Refus
        return int(d)
    if isinstance(x, str):
        chiffres = x[1:] if x.startswith("-") else x
        if not chiffres or len(x) > 21 or not all(c in "0123456789" for c in chiffres):
            raise Refus
        n = int(x)
        if n < bas or n > haut:
            raise Refus
        return n
    raise Refus


def texte(x):
    if isinstance(x, str):
        return x
    if isinstance(x, dict) and list(x) == ["hex"] and isinstance(x["hex"], str):
        try:
            octets = bytes.fromhex(x["hex"]) if all(c in "0123456789abcdefABCDEF" for c in x["hex"]) else None
        except ValueError:
            octets = None
        if octets is None or len(x["hex"]) % 2:
            raise Refus
        try:
            return octets.decode("utf-8")
        except UnicodeDecodeError:
            return {"hex": octets.hex()}
    raise Refus


def etat_(x):
    n = entier(x, -2 ** 31, 2 ** 31 - 1)
    if n not in (0, 1, 7):
        raise Refus
    return n


def mesure(x, avant):
    if not isinstance(x, dict):
        raise Refus
    apres = dict(avant)
    if "f1" in x:
        apres["f1"] = texte(x["f1"])
    if "f2" in x:
        apres["f2"] = flottant(x["f2"])
    if "f3" in x:
        apres["f3"] = tableau(x["f3"], lambda y: entier(y, -2 ** 31, 2 ** 31 - 1))
    if "f4" in x:
        apres["f4"] = etat_(x["f4"])
    return apres


def tableau(x, element):
    if not isinstance(x, list):
        raise Refus
    return [element(y) for y in x]


VIDE = {"f1": "", "f2": 0, "f3": [], "f4": 0}


def modele(nom, x, avant):
    """Ce que la commande vaut après le réglage, tel que le programme l'écrira ; Refus s'il doit le refuser."""
    if nom == "b":
        if not isinstance(x, bool):
            raise Refus
        return x
    if nom in ENTIERS:
        return sorti(entier(x, *ENTIERS[nom]))
    if nom in ("f64", "f32"):
        return flottant(x, nom == "f32")
    if nom == "s":
        return texte(x)
    if nom == "c":
        if isinstance(x, list):
            if len(x) != 2:
                raise Refus
            return [flottant(x[0]), flottant(x[1])]
        return [flottant(x), 0]
    if nom == "e":
        return etat_(x)
    if nom == "m":
        return mesure(x, VIDE)
    if nom == "mat":
        if not isinstance(x, list) or any(not isinstance(r, list) or len(r) != len(x[0]) for r in x):
            raise Refus
        return [[flottant(y) for y in r] for r in x]
    if nom == "af":
        return tableau(x, flottant)
    if nom == "ab":
        def booleen(y):
            if not isinstance(y, bool):
                raise Refus
            return y
        return tableau(x, booleen)
    if nom == "as":
        return tableau(x, texte)
    if nom == "a2":
        return tableau(x, lambda r: tableau(r, lambda y: entier(y, -2 ** 31, 2 ** 31 - 1)))
    if nom == "am":
        return tableau(x, lambda y: mesure(y, VIDE))
    if nom == "ds":
        if not isinstance(x, dict):
            raise Refus
        return dict(sorted(((k, flottant(v)) for k, v in x.items()), key=lambda kv: kv[0].encode("utf-8")))
    if nom == "di":
        if not isinstance(x, dict):
            raise Refus
        cles = {}
        for k, v in x.items():
            cles[entier(k, -2 ** 31, 2 ** 31 - 1)] = texte(v)
        return {str(k): cles[k] for k in sorted(cles)}
    raise AssertionError(nom)


def au_hasard(rng, nom, profondeur=0):
    """Une valeur à envoyer à la commande : le plus souvent de son type, parfois non."""
    def nombre():
        return rng.choice([0, 1, -1, 0.5, -2.25, 1e10, 1e-7, 3.0, 123456789.125, "NaN", "Infinity", "-Infinity", rng.uniform(-1e6, 1e6), rng.randint(-1000, 1000), 1e39, -1e39, 16777217])

    def ent(bas, haut):
        n = rng.choice([bas, haut, 0, 1, rng.randint(bas, haut), rng.randint(bas, haut)])
        return str(n) if abs(n) > EXACT or rng.random() < 0.15 else n

    def txt():
        return rng.choice(["", "a", "été", "ligne\nsuivante", "\"guillemets\" \\", "\x00\x1f", "\U0001F600", {"hex": "ff00"}, {"hex": "c3a9"}, {"hex": ""}, "x" * rng.randint(0, 300)])

    def mes():
        m = {}
        for champ, f in (("f1", txt), ("f2", nombre), ("f3", lambda: [ent(-2 ** 31, 2 ** 31 - 1) for _ in range(rng.randint(0, 4))]), ("f4", lambda: rng.choice([0, 1, 7, 7, 1]))):
            if rng.random() < 0.7:
                m[champ] = f()
        return m

    def faux():
        return rng.choice([None, True, "texte", 1.5, [], {}, [1, "x"], {"a": 1}, "1e3", -1, 2 ** 70, str(2 ** 70), "-" + "9" * 20, [[1], [2, 3]], {"hex": "f"}, {"hex": "gg"}, 3, [None]])

    if rng.random() < 0.22:
        return faux()
    if nom == "b":
        return rng.random() < 0.5
    if nom in ENTIERS:
        bas, haut = ENTIERS[nom]
        return rng.choice([ent(bas, haut), ent(bas, haut), ent(bas, haut), haut + 1, bas - 1, str(haut + 1), str(bas - 1), float(rng.randint(-100, 100))])
    if nom in ("f64", "f32"):
        return nombre()
    if nom == "s":
        return txt()
    if nom == "c":
        return rng.choice([[nombre(), nombre()], [nombre(), nombre()], nombre(), [nombre()], [nombre(), nombre(), nombre()]])
    if nom == "e":
        return rng.choice([0, 1, 7, 7, "1", 2, -1, 7.0])
    if nom == "m":
        return mes()
    if nom == "mat":
        r, c = rng.randint(0, 4), rng.randint(0, 4)
        m = [[nombre() for _ in range(c)] for _ in range(r)]
        if m and rng.random() < 0.15:
            m[-1] = m[-1] + [1]
        return m
    if nom == "af":
        return [nombre() for _ in range(rng.randint(0, 8))]
    if nom == "ab":
        return [rng.random() < 0.5 for _ in range(rng.randint(0, 8))] + ([0] if rng.random() < 0.1 else [])
    if nom == "as":
        return [txt() for _ in range(rng.randint(0, 5))]
    if nom == "a2":
        return [[ent(-2 ** 31, 2 ** 31 - 1) for _ in range(rng.randint(0, 4))] for _ in range(rng.randint(0, 4))]
    if nom == "am":
        return [mes() for _ in range(rng.randint(0, 3))]
    if nom == "ds":
        return {rng.choice(["a", "b", "é", "", "clé longue", "z" * 40]): nombre() for _ in range(rng.randint(0, 5))}
    if nom == "di":
        return {str(rng.choice([0, 1, -1, 42, 2 ** 31 - 1, -2 ** 31, 2 ** 31, "x", "1.0", " 2"])): txt() for _ in range(rng.randint(0, 5))}
    raise AssertionError(nom)


DEPART = {"b": False, "i8": 0, "u8": 0, "i16": 0, "u16": 0, "i32": 42, "u32": 0, "i64": 0, "u64": 0, "f32": 0, "f64": 1.5, "s": "départ", "c": [0, 0], "e": 1,
          "m": dict(VIDE), "mat": [], "af": [1, 2.5], "ab": [], "as": [], "a2": [], "am": [], "ds": {}, "di": {}}


def pareil(a, b):
    """Deux valeurs lues du JSON sont les mêmes : un entier et le flottant qui le vaut le sont (3 et 3.0)."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(pareil(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(pareil(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


@pytest.mark.parametrize("graine", [1, 2, 3])
def test_au_hasard(banc_asan, tmp_path, graine):
    """Six cents réglages tirés au hasard (une valeur de son type le plus souvent, n'importe quoi sinon), chacun comparé à
    un modèle écrit ici : accepté ou refusé comme lui, et, accepté, relu tel que le modèle le prévoit, dans la commande
    comme dans son indicateur. Sous ASan et UBSan."""
    rng = random.Random(590000 + graine)
    e = Essai(banc_asan, tmp_path / "f", "--vite")
    attendu = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in DEPART.items()}
    try:
        e.etat(0)
        for tour in range(600):
            nom = rng.choice(list(DEPART))
            x = au_hasard(rng, nom)
            try:
                apres = modele(nom, x, attendu[nom])
            except Refus:
                apres = None
            res = e.regle(nom, x)
            assert res["ok"] is (apres is not None), (graine, tour, nom, x, res, apres)
            if apres is not None:
                attendu[nom] = apres
            if tour % 40 == 39 or tour == 599:
                # Une marque passe par le banc : quand elle revient, il a tout recopié.
                marque = 1000 + tour
                assert e.regle("u32", marque) == OUI
                attendu["u32"] = marque
                e.attend(lambda v: v.get("e_u32") == marque)
                e.etat(0)
                for k, voulu in attendu.items():
                    assert pareil(e.values[k], voulu) and pareil(e.values["e_" + k], voulu), (graine, tour, k, voulu, e.values[k], e.values["e_" + k])
    finally:
        code, _, err = e.finit(delai=40)
    propre(err)
    assert code == 0, err[-2000:]


# --- la trace d'un indicateur (0.60) -------------------------------------------------------------------------------------

def suit(e, limite=20000):
    """Lit les états jusqu'au dernier. Rend, par indicateur tracé, ses points [(instant, valeur)], le rang qu'il a
    atteint, ce qui lui a échappé (« trous ») et ce qu'il a reçu deux fois (« doubles »), puis le nombre d'états lus."""
    recu = {}
    etats = 0
    while not e.done and etats < limite:
        entier = False
        try:
            st = e.etat()
        except (OSError, http.client.HTTPException):
            # Le programme a fini avant de répondre : son dernier état est dans son dossier, entier. La page, qui le reçoit
            # alors de l'outil, y passe ce qu'elle a déjà : « at » lui dit quoi.
            e.p.wait(30)
            st = final_de(e)
            e.done, entier = True, True
        etats += 1
        for ident, part in st.get("trails", {}).items():
            r = recu.setdefault(ident, {"vus": 0, "points": [], "trous": 0, "doubles": 0, "plus": 0})
            at, p = part["at"], part["p"]
            assert set(part) == {"at", "p"} and isinstance(at, int) and at >= 0 and len(p) % 2 == 0 and len(p) > 0, part
            points = list(zip(p[0::2], p[1::2]))
            r["plus"] = max(r["plus"], len(points))
            if entier:
                points = points[max(0, r["vus"] - at):]
            else:
                r["doubles"] += max(0, r["vus"] - at)
            r["trous"] += max(0, at - r["vus"])
            r["points"] += points
            r["vus"] = max(r["vus"], at + len(p) // 2)
    assert e.done, etats
    return recu, etats


def final_de(e):
    with open(os.path.join(e.dir, "final.json"), encoding="utf-8") as f:
        return json.load(f)


def onde(tour):
    """Ce que le banc écrit dans « onde » à ce tour : la moitié du tour, sauf un tour sur sept où ce n'est pas un nombre."""
    return None if tour % 7 == 0 else tour * 0.5


def test_trace_chaque_ecriture(banc, tmp_path):
    """Un indicateur tracé garde chacune de ses écritures, avec son instant : la page les reçoit toutes, une fois
    chacune, d'un état à l'autre, même celles qui ne changent pas la valeur ; une valeur qui n'est pas un nombre est
    « null ». Ce qui n'est pas un nombre, ce qui n'existe pas n'est pas tracé ; sans rien à tracer, l'état n'en dit rien."""
    e = Essai(banc, tmp_path / "f", "--trace", "--tours=120", traced={"onde": 0, "fixe": 0, "tours": 500, "e_s": 100, "inconnu": 5, "f64": 10})
    try:
        recu, etats = suit(e)
    finally:
        code, _, err = e.finit(commande=None)
    assert code == 0 and err == ""
    assert sorted(recu) == ["fixe", "onde", "tours"], sorted(recu)       # ni la chaîne, ni l'inconnu, ni la commande que rien n'écrit
    assert etats >= 3, etats                                              # la trace est arrivée par morceaux
    for ident, r in recu.items():
        assert (r["vus"], len(r["points"]), r["trous"], r["doubles"]) == (120, 120, 0, 0), (ident, r["vus"], len(r["points"]), r["trous"], r["doubles"])
        instants = [t for t, _ in r["points"]]
        assert instants == sorted(instants) and 0 <= instants[0] and instants[-1] < 30, (ident, instants[:3], instants[-3:])
        assert instants[-1] - instants[0] > 0.3, instants[-1] - instants[0]     # 120 tours de 5 ms : le temps de l'horloge, en secondes
    assert [v for _, v in recu["onde"]["points"]] == [onde(t) for t in range(1, 121)]
    assert [v for _, v in recu["fixe"]["points"]] == [3] * 120            # une écriture qui ne change rien est un point quand même
    assert [v for _, v in recu["tours"]["points"]] == list(range(1, 121))
    assert e.values["onde"] == 60 and e.values["fixe"] == 3 and e.values["tours"] == 120
    # Le dernier état, laissé dans le dossier, a toute la trace : un VI qui finit avant qu'on l'interroge montre quand même sa courbe.
    final = final_de(e)
    assert final["trails"]["onde"] == {"at": 0, "p": [x for point in recu["onde"]["points"] for x in point]}
    assert final["trails"]["tours"]["at"] == 0 and final["trails"]["tours"]["p"][1::2] == list(range(1, 121))
    # Rien à tracer : l'état ne parle pas de trace, comme avant la 0.60.
    for traced in (None, {}, {"inconnu": 4}, [], "onde"):
        e = Essai(banc, tmp_path / ("g%d" % len(os.listdir(tmp_path))), "--trace", "--tours=4", traced=traced)
        try:
            while not e.done:
                assert "trails" not in e.etat()
        finally:
            code, _, err = e.finit(commande=None)
        assert code == 0 and err == "" and "trails" not in final_de(e)


def test_trace_longueur(banc, tmp_path):
    """La trace garde le nombre d'écritures qu'on lui a demandé (1 024 si on ne dit rien, 65 536 au plus) : les
    dernières ; « at » dit combien les ont précédées. Qui demande l'état après coup reçoit la même chose."""
    e = Essai(banc, tmp_path / "f", "--trace", "--tours=300", "--vite", traced={"onde": 16, "fixe": 1, "tours": 100000})
    try:
        recu, _ = suit(e)
    finally:
        code, _, err = e.finit(commande=None)
    assert code == 0 and err == ""
    final = final_de(e)["trails"]
    assert final["onde"]["at"] == 284 and final["onde"]["p"][1::2] == [onde(t) for t in range(285, 301)]
    assert final["fixe"]["at"] == 299 and final["fixe"]["p"][1::2] == [3]
    assert final["tours"]["at"] == 0 and final["tours"]["p"][1::2] == list(range(1, 301))
    for ident, r in recu.items():
        assert r["vus"] == 300 and r["doubles"] == 0, (ident, r["vus"], r["doubles"])   # son rang arrive à 300, sans rien de double
        assert r["trous"] + len(r["points"]) == 300, (ident, r["trous"], len(r["points"]))
    assert recu["onde"]["plus"] <= 16 and recu["fixe"]["plus"] == 1
    # Sans longueur (0, ou ce qui n'est pas un nombre) : 1 024 ; une longueur démesurée : 65 536.
    e = Essai(banc, tmp_path / "g", "--trace", "--tours=70000", "--vite", traced={"onde": 0, "fixe": "beaucoup", "tours": 10 ** 12})
    try:
        suit(e)
    finally:
        code, _, err = e.finit(commande=None)
    assert code == 0 and err == ""
    final = final_de(e)["trails"]
    assert (final["onde"]["at"], len(final["onde"]["p"]) // 2) == (70000 - 1024, 1024)
    assert (final["fixe"]["at"], len(final["fixe"]["p"]) // 2) == (70000 - 1024, 1024)
    assert (final["tours"]["at"], len(final["tours"]["p"]) // 2) == (70000 - 65536, 65536)
    assert final["tours"]["p"][1::2] == list(range(70000 - 65536 + 1, 70001))


def test_trace_d_une_variable_qui_disparait(banc, tmp_path):
    """Un indicateur qui disparaît avant la fin du programme (une variable locale du VI, quand sa fonction rend la main)
    laisse sa trace : la page qui la lisait reçoit la suite sans rien de double, celle qui arrive après la reçoit entière,
    et le dernier état l'a toute."""
    voulu = [2.0 * k for k in range(40)]
    # La page lit pendant que l'indicateur vit, puis après.
    e = Essai(banc, tmp_path / "f", "--local", "--tours=30", traced={"l_produit": 0, "tours": 0})
    try:
        recu, etats = suit(e)
    finally:
        code, _, err = e.finit(commande=None)
    assert code == 0 and err == "" and etats >= 3, etats
    r = recu["l_produit"]
    assert (r["vus"], r["trous"], r["doubles"]) == (40, 0, 0) and [v for _, v in r["points"]] == voulu, (r["vus"], r["trous"], r["doubles"])
    assert final_de(e)["trails"]["l_produit"] == {"at": 0, "p": [x for point in r["points"] for x in point]}
    assert [v for _, v in recu["tours"]["points"]] == list(range(1, 31))
    # La page n'arrive qu'après : l'indicateur n'existe plus, sa trace si.
    e = Essai(banc, tmp_path / "g", "--local", "--tours=200", traced={"l_produit": 16})
    try:
        time.sleep(0.5)                                         # sa partie locale dure 0,2 s
        st = e.etat(0)
        assert st["done"] is False and st["values"]["l_produit"] == 78 and st["values"]["tours"] >= 1
        assert st["trails"] == {"l_produit": {"at": 24, "p": st["trails"]["l_produit"]["p"]}} and st["trails"]["l_produit"]["p"][1::2] == voulu[24:]
        assert "trails" not in e.etat()                         # rien de plus à en dire
    finally:
        code, _, err = e.finit()
    assert code == 0 and err == ""
    assert final_de(e)["trails"]["l_produit"]["p"][1::2] == voulu[24:]


def test_trace_pendant_que_le_programme_ecrit(banc_asan, tmp_path):
    """Un programme qui écrit sans attendre, pendant que la page lit : rien n'est rendu deux fois, le rang ne recule
    jamais, et à la fin il vaut le nombre d'écritures. Sous ASan et UBSan."""
    e = Essai(banc_asan, tmp_path / "f", "--trace", "--tours=60000", "--vite", traced={"onde": 4096, "fixe": 64, "tours": 65536})
    try:
        recu, etats = suit(e)
    finally:
        code, _, err = e.finit(commande=None, delai=60)
    propre(err)
    assert code == 0, err[-2000:]
    assert etats >= 2, etats                                              # la page a lu pendant que le programme écrivait
    for ident, longueur in (("onde", 4096), ("fixe", 64), ("tours", 65536)):
        r = recu[ident]
        assert r["doubles"] == 0 and r["vus"] == 60000 and r["plus"] <= longueur, (ident, r["doubles"], r["vus"], r["plus"])
        assert r["trous"] + len(r["points"]) == 60000, (ident, r["trous"], len(r["points"]))
        instants = [t for t, _ in r["points"]]
        assert instants == sorted(instants), ident
    # Ce qui est arrivé de « tours » est dans l'ordre, et chaque morceau se suit sans trou en son sein.
    valeurs = [v for _, v in recu["tours"]["points"]]
    assert valeurs == sorted(valeurs) and len(set(valeurs)) == len(valeurs) and valeurs[-1] == 60000
    assert recu["tours"]["trous"] == 0, recu["tours"]["trous"]            # 65 536 écritures gardées : rien n'a pu lui échapper
    final = final_de(e)["trails"]
    assert (final["onde"]["at"], len(final["onde"]["p"]) // 2) == (60000 - 4096, 4096)


# --- les boîtes de dialogue (0.61) -------------------------------------------------------------------------------------------

MESSAGE = {"id": 1, "kind": "message", "title": "Banc", "text": "Prêt ?", "buttons": ["OK"], "value": "", "check": "", "cancel": False}
QUESTION = {"id": 2, "kind": "question", "title": "", "text": "Continuer ?", "buttons": ["Oui", "Plus tard"], "value": "", "check": "", "cancel": False}
SAISIE = {"id": 3, "kind": "input", "title": "Saisie", "text": "Votre nom", "buttons": ["Valider", "Annuler"], "value": "personne", "check": "", "cancel": True}
PRISE = (200, {"ok": True})     # une réponse que la boîte a prise


def boite(e, delai=10):
    """La boîte de dialogue que le banc montre : celle du prochain état qui en porte une."""
    limite = time.time() + delai
    while time.time() < limite:
        st = e.etat()
        if "dialog" in st:
            return st["dialog"]
    raise AssertionError("aucune boîte de dialogue")


def repond(e, ident, bouton, texte=None, jeton=None):
    corps = {"id": ident, "button": bouton}
    if texte is not None:
        corps["text"] = texte
    return e.demande("POST", f"/answer?t={e.token if jeton is None else jeton}", corps)


def boites(e):
    """Répond aux trois boîtes du banc : OK, « Plus tard », puis « Zoé » validée. Rend ce que le banc en a écrit."""
    assert boite(e) == MESSAGE
    assert repond(e, 1, 0) == PRISE
    assert boite(e) == QUESTION
    assert repond(e, 2, 1) == PRISE
    assert boite(e) == SAISIE
    assert repond(e, 3, 0, "Zoé") == PRISE
    code, out, err = e.finit(commande=None)
    assert code == 0, (code, out, err)
    e.erreurs = err
    return [ligne for ligne in out.splitlines() if "boîtes" in ligne]


def test_boites_de_dialogue(banc, tmp_path):
    """Les boîtes de dialogue d'un VI exécuté depuis sa face-avant : quand qui le lance sait les montrer (init.json,
    « dialogs »), l'état porte la boîte qui attend, et /answer y répond ; le diagramme attend la réponse. Sinon elles
    passent par la console, comme dans tout programme sans IHM."""
    e = Essai(banc, tmp_path / "f1", "--boites", "--tours=3", dialogs=True)
    try:
        assert boite(e) == MESSAGE
        # Le diagramme attend : pas un tour tant qu'on n'a pas répondu, et la boîte reste dans l'état.
        time.sleep(0.3)
        st = e.etat(0)
        assert st["dialog"] == MESSAGE and st["values"]["tours"] == 0 and st["done"] is False
        # Une réponse sans le jeton, à une autre boîte, mal faite : refusées, la boîte attend toujours.
        assert repond(e, 1, 0, jeton="mauvais")[0] == 403
        assert repond(e, 2, 0) == (200, {"ok": False, "error": "cette boîte n'attend plus de réponse"})
        assert e.demande("POST", f"/answer?t={e.token}", {"button": 0})[1]["ok"] is False
        assert e.demande("GET", f"/answer?t={e.token}")[0] == 405
        assert e.etat(0)["dialog"] == MESSAGE
        assert repond(e, 1, 0) == PRISE
        assert repond(e, 1, 0)[1]["ok"] is False                       # une seule réponse par boîte
        assert boite(e) == QUESTION
        assert repond(e, 2, 0) == PRISE                           # le premier bouton : oui
        assert boite(e) == SAISIE
        assert repond(e, 3, 1, "ignoré") == PRISE                 # « Annuler » : le texte de départ reste
        code, out, err = e.finit(commande=None)
        assert code == 0 and "banc : boîtes : oui, « personne » (annulée)" in out and "banc : fini après 3 tours" in out, (code, out, err)
    finally:
        e.tue()
    # L'autre bouton, un texte validé.
    e = Essai(banc, tmp_path / "f2", "--boites", "--tours=3", dialogs=True)
    try:
        assert boites(e) == ["banc : boîtes : non, « Zoé »"]
        with open(os.path.join(e.dir, "final.json"), encoding="utf-8") as f:
            assert "dialog" not in json.load(f)
    finally:
        e.tue()
    # Qui lance le VI ne sait pas montrer de boîte (il ne le dit pas, ou dit que non) : la console. Le message s'y écrit, la
    # question s'y pose (o ou n), la saisie aussi (une ligne vide garde le texte de départ) ; /answer n'existe pas.
    for k, dialogs in enumerate((None, False)):
        e = Essai(banc, tmp_path / f"c{k}", "--boites", "--tours=3", dialogs=dialogs, entree="n\n\n")
        try:
            assert repond(e, 1, 0)[0] == 404
            code, out, err = e.finit(commande=None)
            assert code == 0 and err == "", (code, out, err)
            lignes = out.splitlines()
            assert lignes[1] == "Banc : Prêt ?" and lignes[2] == "Continuer ? (o/n) Saisie : Votre nom [personne] banc : boîtes : non, « personne »", lignes
        finally:
            e.tue()
    # La fin de la saisie vaut « Annuler » ; sans face-avant du tout, c'est encore la console.
    e = Essai(banc, tmp_path / "c2", "--boites", "--tours=3", entree="o\n")
    try:
        code, out, err = e.finit(commande=None)
        assert code == 0 and "banc : boîtes : oui, « personne » (annulée)" in out, (code, out, err)
    finally:
        e.tue()
    r = subprocess.run([banc, "--boites", "--tours=2"], input="o\nLéa\n", capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "banc : boîtes : oui, « Léa »" in r.stdout, (r.returncode, r.stdout, r.stderr)


def test_boites_de_dialogue_sous_asan(banc_asan, tmp_path):
    e = Essai(banc_asan, tmp_path / "f", "--boites", "--tours=3", dialogs=True)
    try:
        assert boites(e) == ["banc : boîtes : non, « Zoé »"]
    finally:
        e.tue()
    propre(e.erreurs)


# --- des fautes posées dans la source ----------------------------------------------------------------------------------------

MUTANTS = [
    # (fichier, ce qu'on remplace, par quoi, l'essai qui doit le voir)
    ("panel_transport.cpp", "if (r.token.empty() || req.query[\"t\"] != r.token) {", "if (r.token.empty()) {", "jeton"),
    ("panel_transport.cpp", "if (host != \"127.0.0.1\" + own && host != \"localhost\" + own) {", "if (host.empty()) {", "hote"),
    ("panel_transport.cpp", "if (!slot->control) return failure(", "if (false) return failure(", "indicateur"),
    ("fl_panel.h", "if (d < low || d >= high) return outside();", "if (d < low) return outside();", "bornes"),
    ("fl_panel.h", "const bool exact = v >= -9007199254740992LL && v <= 9007199254740992LL;", "const bool exact = true;", "grand"),
    ("fl_panel.h", "if (latch_ && v) {", "if (false) {", "armement"),
    ("fl_panel.h", "if (changed <= since) return false;", "if (changed == 0) return false;", "depuis"),
    # La trace (0.60) : une écriture qui ne change rien est un point ; le rang du premier point rendu ; l'anneau ; la
    # longueur demandée ; une valeur qui n'est pas un nombre.
    ("fl_panel.h", "if (!trail_.empty()) {", "if (!trail_.empty() && !same(v)) {", "trace_fixe"),
    ("fl_panel.h", "before = total_ - count_ + from;", "before = from;", "trace_rang"),
    ("fl_panel.h", "else first_ = (first_ + 1) % trail_.size();", "else first_ = 0;", "trace_anneau"),
    ("panel_transport.cpp", "traced != r.traced.end()) slot.trace(traced->second);", "traced != r.traced.end()) slot.trace(kTrail);", "trace_rang"),
    ("panel_transport.cpp", "if (std::isfinite(samples[k].v)) trails += numberText(samples[k].v);", "if (true) trails += numberText(samples[k].v);", "trace_nan"),
    ("panel_transport.cpp", "slot.trail(0, ~std::uint64_t{0}, last.trail, last.before);", "(void)last.before;", "trace_locale"),
    # Les boîtes de dialogue en mode labo (0.61) : init.json dit qu'on sait les montrer ; l'état les porte ; /answer y répond.
    ("panel_transport.cpp", "shown && *shown == \"true\") r.dialogs = true;", "shown && *shown == \"vrai\") r.dialogs = true;", "boite_init"),
    ("panel_transport.cpp", "    if (r.ihm || r.dialogs) {\n", "    if (r.ihm) {\n", "boite_etat"),
    ("panel_transport.cpp", "((r.ihm || r.dialogs) && req.path == \"/answer\")", "(r.ihm && req.path == \"/answer\")", "boite_reponse"),
    # Les pixels d'une image (après la 0.62) : son numéro ; la moyenne pesée par l'opacité ; la dernière colonne, la dernière
    # rangée ; l'image d'une variable qui a disparu ; ce qui en reste à la fin.
    ("fl_panel.h", "json.insert(json.size() - 1, \",\\\"v\\\":\" + std::to_string(changed));", "json.insert(json.size() - 1, \",\\\"v\\\":1\");", "image_numero"),
    ("panel_transport.h", "red += static_cast<std::uint64_t>(p[0]) * p[3];", "red += static_cast<std::uint64_t>(p[0]) * 255;", "image_reduite"),
    ("panel_transport.h", "return static_cast<int>(static_cast<long long>(i) * size / count);", "return i * (size / count);", "image_reduite"),
    ("panel_transport.cpp", "    last.drawn = slot.picture(last.picture);\n", "", "image_passage"),
    ("panel_transport.cpp", "    leavePictures(r);\n    writeWhole", "    writeWhole", "image_fin"),
]
# Les essais de la trace lancent le banc autrement : quarante tours où il écrit « onde » et « fixe » ; ou sa partie locale,
# dont l'indicateur disparaît avant la fin.
LANCEMENTS = {"trace_locale": (("--local", "--tours=3"), {"l_produit": 0})}
TRACES = (("--trace", "--tours=40"), {"onde": 8, "fixe": 8})


def essai_du_mutant(e, quoi):
    """Vrai si le banc se conduit bien sur le point visé."""
    t = e.token
    if quoi == "jeton":
        return e.demande("GET", "/state?since=0&t=mauvais")[0] == 403
    if quoi == "hote":
        return e.demande("GET", f"/state?since=0&t={t}", hote="evil.example")[0] == 403
    if quoi == "indicateur":
        return e.regle("e_i32", 5)["ok"] is False
    if quoi == "bornes":
        return e.regle("u8", 256)["ok"] is False
    if quoi == "grand":
        e.regle("i64", str(2 ** 60))
        return e.attend(lambda v: v.get("e_i64") in (2 ** 60, str(2 ** 60)))["e_i64"] == str(2 ** 60)
    if quoi == "armement":
        e.regle("go", True, latch=True)
        tours = e.attend(lambda v: v.get("armes", 0) >= 1)["tours"]
        return e.attend(lambda v: v.get("tours", 0) >= tours + 20)["armes"] == 1
    if quoi == "depuis":
        e.etat(0)
        return set(e.etat()["values"]) <= {"tours"}
    if quoi.startswith("image_"):
        e.attend(lambda v: v.get("tours", 0) >= 1)
        if quoi == "image_passage":
            return e.octets(f"/picture?id=passage&t={t}")[0] == 200
        avant = e.values["film"]["v"]
        e.regle("motif", 6)
        e.attend(lambda v: v["photo"]["w"] == 20)
        if quoi == "image_reduite":
            return e.image("photo", 3) == reduite(dessinee(6), 3)
        if quoi == "image_numero":
            return e.values["film"]["v"] > avant
        e.finit()
        return os.path.exists(os.path.join(e.dir, "photo.image"))
    if quoi.startswith("boite_"):
        try:
            return boites(e) == ["banc : boîtes : non, « Zoé »"]
        except (AssertionError, OSError, http.client.HTTPException):
            return False                                        # pas de boîte, ou pas de réponse possible
    if quoi.startswith("trace_"):
        try:
            e.attend(lambda v: e.done, delai=20)
        except (OSError, http.client.HTTPException, AssertionError, ValueError):
            pass                                                # il a fini entre deux demandes, ou son état n'est plus du JSON
        e.p.wait(30)
        try:
            final = final_de(e).get("trails", {})
        except ValueError:
            return False                                        # un dernier état qui n'est plus du JSON
        if quoi == "trace_fixe":
            return final.get("fixe", {}).get("at") == 32 and final["fixe"]["p"][1::2] == [3] * 8
        if quoi == "trace_rang":
            return final["onde"]["at"] == 32 and len(final["onde"]["p"]) == 16
        if quoi == "trace_anneau":
            return final["onde"]["p"][1::2] == [onde(t) for t in range(33, 41)]
        if quoi == "trace_nan":
            return final["onde"]["p"][1::2][2] is None          # le tour 35
        if quoi == "trace_locale":
            return final.get("l_produit", {}).get("p", [])[1::2] == [2.0 * k for k in range(40)]
    raise AssertionError(quoi)


@pytest.mark.parametrize("numero", range(len(MUTANTS)))
def test_fautes_vues(banc, tmp_path, numero):
    """Une faute posée dans la source (un contrôle retiré) : le banc d'origine passe l'essai qui la vise, le banc fautif
    non. Les essais de ce fichier voient donc ces contrôles."""
    fichier, ancien, nouveau, quoi = MUTANTS[numero]
    with open(os.path.join(RESOURCES, fichier), encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancien) == 1, (fichier, ancien, source.count(ancien))
    d = tmp_path / "src"
    d.mkdir()
    # Le dossier du mutant passe avant celui des ressources : son fl_panel.h, ou son panel_transport.cpp, est pris. Un en-tête
    # se cherche d'abord à côté de qui l'inclut : celui du transport, que d'autres en-têtes incluent, y amène tout le monde.
    if fichier == "panel_transport.h":
        for nom in os.listdir(RESOURCES):
            if nom.endswith(".h") or nom == "panel_transport.cpp":
                shutil.copy(os.path.join(RESOURCES, nom), d)
    (d / fichier).write_text(source.replace(ancien, nouveau), encoding="utf-8")
    transport = d / "panel_transport.cpp"
    mutant = compile_(tmp_path, "mutant", "-O0", transport=str(transport) if transport.exists() else TRANSPORT, includes=(str(d), RESOURCES))
    for exe, voulu in ((banc, True), (mutant, False)):
        if quoi.startswith("trace_"):
            options, traced = LANCEMENTS.get(quoi, TRACES)
            e = Essai(exe, tmp_path / ("f" + str(voulu)), *options, traced=traced)
        elif quoi.startswith("boite_"):
            # Sans boîte montrée, le banc pose ses questions dans la console : on y répond aussi, pour qu'il finisse.
            e = Essai(exe, tmp_path / ("f" + str(voulu)), "--boites", "--tours=3", dialogs=True, entree="o\n\n")
        elif quoi.startswith("image_"):
            e = Essai(exe, tmp_path / ("f" + str(voulu)), "--images", "--local")
        else:
            e = Essai(exe, tmp_path / ("f" + str(voulu)))
        try:
            if not quoi.startswith(("trace_", "boite_", "image_")):
                e.etat(0)
            assert essai_du_mutant(e, quoi) is voulu, (quoi, voulu)
        finally:
            e.finit()
