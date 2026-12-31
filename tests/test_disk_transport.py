"""Ce qu'un programme lit du disque pour les éléments de son IHM (resources/disk_transport.cpp, après la 0.62), au plus près : le
contenu d'un dossier, dans l'ordre où une page le range, et ce qui n'y est pas montré ; un chemin relatif, celui d'un fichier, un
dossier qui n'existe pas ; ce qui change quand le dossier change ; les sortes de fichiers, lues comme la page les lit (web/js/files.js,
joué par Node). Puis ce que la page en demande au programme (/files, /places, /browse, resources/panel_transport.cpp), et la boîte des
fichiers du système, que l'essai joue. Enfin la branche Windows, contre un faux Windows : ses dossiers, ses lecteurs, et sa vraie
boîte, par COM.

Des fautes sont posées une à une dans la source, que ces essais doivent voir.

    python3 -m pytest tests/test_disk_transport.py
"""
import json
import os
import random
import subprocess
import time

import pytest

from harness import ROOT
from test_fenetre import appels_perdus
from test_ihm_transport import ASAN, WARNINGS, Ihm

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
DISQUE = os.path.join(RESOURCES, "disk_transport.cpp")
AUTRES = [os.path.join(RESOURCES, f) for f in ("panel_transport.cpp", "link_transport.cpp", "ihm_transport.cpp")]
TEXTE = "Fichiers texte|*.txt;*.csv"


def compile_(d, nom, *options, disque=DISQUE, compilateur="g++"):
    exe = os.path.join(str(d), nom)
    r = subprocess.run([compilateur, "-std=c++17", *options, "-I", RESOURCES, "-o", exe, os.path.join(HERE, "banc_disque.cpp"), disque, *AUTRES, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_disque"), "banc_disque", "-O1", *WARNINGS)


def demande(exe, *lignes, ici=None, env=None):
    """Ce que le banc répond à chaque demande."""
    r = subprocess.run([exe], input="".join("\t".join(x) + "\n" for x in lignes), capture_output=True, text=True, cwd=ici, env=dict(os.environ, **(env or {})), timeout=60)
    assert r.returncode == 0 and not r.stderr, r.stderr
    out = [json.loads(x) for x in r.stdout.splitlines()]
    assert len(out) == len(lignes)
    return out


def noms(lu):
    return [x[0] for x in lu["entries"]]


def dossier(racine):
    """Un dossier d'essai, ce qu'on y voit et ce qu'on n'y voit pas."""
    d = racine / "Mesures"
    (d / "Réglages").mkdir(parents=True)
    (d / "archives").mkdir()
    (d / ".cache").mkdir()
    for nom, taille in (("essai 10.csv", 30), ("Essai 2.csv", 20), ("essai 1.csv", 10), ("été.txt", 0), ("Zone.txt", 5), (".secret", 5), ("notes.txt", 7)):
        (d / nom).write_bytes(b"x" * taille)
        os.utime(d / nom, (1798466700, 1798466700 + taille))
    os.utime(d / "archives", (1798460000, 1798460000))
    os.mkfifo(d / "tube")
    (d / "perdu").symlink_to(d / "nulle part")
    (d / "ailleurs").symlink_to(d / "archives")
    return d


# --- un dossier ----------------------------------------------------------------------------------------------------------------

def test_ce_que_contient_un_dossier(banc, tmp_path):
    """Ses dossiers, puis ses fichiers, dans l'ordre des noms ; leur taille, leur date à la seconde. Ni ce que le système cache, ni un
    tube, ni un lien qui ne mène nulle part."""
    d = dossier(tmp_path)
    lu, = demande(banc, ("liste", str(d)))
    assert (lu["error"], lu["path"], lu["parent"], lu["top"], lu["file"], lu["truncated"]) == ("", str(d), str(tmp_path), False, "", False)
    assert noms(lu) == ["ailleurs", "archives", "Réglages", "essai 1.csv", "Essai 2.csv", "essai 10.csv", "été.txt", "notes.txt", "Zone.txt"]
    assert [x[1] for x in lu["entries"]] == [True] * 3 + [False] * 6
    assert [x[2] for x in lu["entries"]] == [0, 0, 0, 10, 20, 30, 0, 7, 5]
    assert [x[3] - 1798466700 for x in lu["entries"][3:]] == [10, 20, 30, 0, 7, 5] and lu["entries"][1][3] == 1798460000
    os.utime(d / "notes.txt", ns=(0, 1798466759_900_000_000))                                       # à 59,9 s, la minute n'est pas finie
    lu, = demande(banc, ("liste", str(d)))
    assert lu["entries"][7][3] == 1798466759


def test_les_chemins(banc, tmp_path):
    """Un chemin relatif part du dossier courant ; « . », « .. », un séparateur de trop, les guillemets d'un chemin copié s'y lisent. Le
    chemin d'un fichier montre son dossier, et dit son nom. Rien : la racine. Ce qui n'existe pas le dit, avec le chemin complet."""
    d = dossier(tmp_path)
    memes = [str(d), str(d) + "/", str(d) + "/.", str(d / "archives" / ".."), f' "{d}" ', "Mesures", "./Mesures/", "Mesures//archives/.."]
    for chemin, lu in zip(memes, demande(banc, *[("liste", x) for x in memes], ici=tmp_path)):
        assert (lu["error"], lu["path"], len(lu["entries"])) == ("", str(d), 9), (chemin, lu)
    fichier, courant, racine, rien, absent, pas_un = demande(banc, ("liste", "Mesures/été.txt"), ("liste", "."), ("liste", "/"), ("liste", ""), ("liste", "Mesures/absent/là"), ("liste", "Mesures/été.txt/x"), ici=tmp_path)
    assert (fichier["path"], fichier["file"], len(fichier["entries"])) == (str(d), "été.txt", 9)
    assert (courant["path"], noms(courant)) == (str(tmp_path), ["Mesures"])
    assert racine == rien and (racine["path"], racine["parent"], racine["top"]) == ("/", "", True) and "tmp" in noms(racine)
    assert (absent["error"], absent["entries"]) == (f"Dossier introuvable : {d}/absent/là", []) and pas_un["error"] == f"Dossier introuvable : {d}/été.txt/x"
    ici, places = demande(banc, ("ici",), ("places",), ici=d, env={"HOME": str(tmp_path)})
    assert ici == {"here": str(d), "sep": "/", "box": False} and places == [["home", str(tmp_path)], ["root", "/"]]
    for nom in ("Desktop", "Documents", "Téléchargements"):
        (tmp_path / nom).mkdir()
    assert demande(banc, ("places",), env={"HOME": str(tmp_path)})[0] == [["home", str(tmp_path)], ["desktop", f"{tmp_path}/Desktop"], ["documents", f"{tmp_path}/Documents"], ["downloads", f"{tmp_path}/Téléchargements"], ["root", "/"]]
    assert demande(banc, ("places",), env={"HOME": str(tmp_path / "absent")})[0] == [["root", "/"]]
    assert demande(banc, ("boite",))[0] == [2, "", "ce système n'a pas de boîte des fichiers à lui"]


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="l'administrateur lit tous les dossiers")
def test_un_dossier_interdit(banc, tmp_path):
    (tmp_path / "interdit").mkdir(mode=0)
    assert demande(banc, ("liste", str(tmp_path / "interdit")))[0]["error"] == f"Accès refusé : {tmp_path}/interdit"


def test_ce_qui_change_dans_un_dossier(banc, tmp_path):
    """Le même « stamp » tant que rien n'y change ; un autre dès qu'un nom, une taille, une date changent, ou que c'est un autre dossier.
    De ce que le système cache, rien ne se dit."""
    d = dossier(tmp_path)
    lire = lambda chemin=d: demande(banc, ("liste", str(chemin)))[0]["stamp"]  # noqa: E731
    vus = [lire()]
    assert demande(banc, *[("liste", str(d))] * 20)[19]["stamp"] == vus[0]
    (d / ".secret").write_bytes(b"autre chose")
    assert lire() == vus[0]
    gestes = [lambda: (d / "neuf.txt").write_bytes(b""), lambda: (d / "neuf.txt").rename(d / "vieux.txt"), lambda: os.utime(d / "vieux.txt", (5, 5)), lambda: ((d / "vieux.txt").write_bytes(b"x"), os.utime(d / "vieux.txt", (5, 5))),
              lambda: (d / "vieux.txt").unlink(), lambda: (d / "Réglages").rename(d / "Réglages 2")]
    for geste in gestes:
        geste()
        vus.append(lire())
    assert vus[5] == vus[0] and len(set(vus)) == len(vus) - 1, vus                            # le fichier parti, c'est de nouveau le même dossier
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert lire(tmp_path / "a") != lire(tmp_path / "b")
    assert lire(d) != lire(d / "notes.txt")


def test_un_dossier_trop_grand(banc, tmp_path):
    """Cinq mille lignes au plus ; il dit qu'il en manque."""
    for k in range(5001):
        (tmp_path / f"f{k}").touch()
    lu, = demande(banc, ("liste", str(tmp_path)))
    assert len(lu["entries"]) == 5000 and lu["truncated"] is True
    (tmp_path / "f17").unlink()
    lu, = demande(banc, ("liste", str(tmp_path)))
    assert len(lu["entries"]) == 5000 and lu["truncated"] is False and noms(lu)[:4] == ["f0", "f1", "f2", "f3"] and noms(lu)[-1] == "f5000"


# --- comme la page -------------------------------------------------------------------------------------------------------------

def de_la_page(corps, cas, fuseau="UTC"):
    """Ce que la page fait de chaque cas (web/js/files.js et web/js/filebrowser.js, joués par Node)."""
    script = f"""import {{ kindsOf, kindsTest, rowsOf, columnsFor, stepsOf, pathIn, straightPath, WISH_TITLES, WISH_TIPS }} from './web/js/files.js';
        import {{ sizeText, dateText, crumbsOf, joinPath, baseName, parentOf, relativeTo, isAbsolute }} from './web/js/filebrowser.js';
        process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map({corps})));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cas)], cwd=ROOT, env=dict(os.environ, TZ=fuseau), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_les_sortes_de_fichiers_sont_celles_de_la_page(banc):
    """« *.csv;*.txt », avec ou sans leur nom ; et quels noms leur conviennent."""
    reglages = ["", " ", "*.csv", "*.csv;*.txt", " *.csv ; ; *.TXT ", TEXTE, "Mesures|*.csv;*.txt|Images|*.png", "Mesures|", "|*.csv", "A|*.a|*.b", "*", "*.*", "essai*.csv", "?.txt", "é*", "*é?.t*", "*©*", "a*b*c", "[a].txt", "Journal|*.log;|Vide||Tout|*"]
    page = de_la_page("(t) => kindsOf(t).map((k) => [k.name, k.patterns.join(';')])", reglages)
    assert demande(banc, *[("sortes", x) for x in reglages]) == page and page[6] == [["Mesures", "*.csv;*.txt"], ["Images", "*.png"]]
    fichiers = ["a.csv", "A.CSV", "a.csv.bak", "notes.txt", "x.txt", "é.txt", "Été.TXT", "sans extension", "essai 1.csv", "aXbYc", "abcd", "[a].txt", "a.b", "x.log", "œ.png", ".csv"]
    cas = [(r, f) for r in reglages for f in fichiers]
    attendu = de_la_page("([r, f]) => kindsTest(kindsOf(r))(f)", cas)
    lu = demande(banc, *[("convient", *c) for c in cas])
    assert lu == attendu, [(c, a, b) for c, a, b in zip(cas, lu, attendu) if a != b][:10]
    assert 40 < sum(lu) < len(lu) - 40


def test_les_noms_se_rangent_comme_dans_la_page(banc):
    """Sans regarder les majuscules ni les accents, un nombre par sa valeur, les signes avant les chiffres, avant les lettres : l'ordre
    d'Intl.Collator, sur des noms tirés au hasard."""
    vus = ["Mesure 2", "mesure 10", "mesure 2", "Mesure_1", "mesure-1", "mesure1", "mesure 010", "mesure 10b", "œuf", "olive", "oeuf", "Oeil", "æ", "af", "ad", "straße", "strasse", "strast", "île", "ile", "Zoé", "zoe", "n°1", "n2", "a.b", "a b",
           "a", "", "a1", "a01", "a001b", "élan", "Élan 3", "€uro", "l'an", "l’an", "« x »", "“x”", "5 €", "5 %", "5 £", "a–b", "1.5", "1.10", "10", "9", "09", "Ł", "lz", "đ", "日本", "日"]
    hasard = random.Random(12)
    lettres = "aAbBeEéÈoOœŒcçzZ0012399 \u00a0._-()'’&+,#°«»$€%–=~!@[]{}·"
    tires = ["".join(hasard.choice(lettres) for _ in range(hasard.randint(1, 7))) for _ in range(1500)]
    for lot in (vus, tires[:700], tires[700:]):
        # Deux noms que l'ordre ne distingue pas (é et É) gardent celui de leurs caractères : le banc et la page le font tous deux.
        attendu, = de_la_page("(l) => rowsOf({ files: l.map((name) => ({ name })) }, [], false).map((r) => r.name)", [lot])
        lu, = demande(banc, ("range", *lot))
        assert lu == attendu, [(k, a, b) for k, (a, b) in enumerate(zip(lu, attendu)) if a != b][:6]


# --- ce que la page demande au programme ---------------------------------------------------------------------------------------

class Page(Ihm):
    """Le banc, son IHM ouverte dans ce dossier ; et la page que l'essai joue."""

    def __init__(self, exe, ici, *args):
        avant = os.getcwd()
        os.chdir(ici)
        try:
            super().__init__(exe, "--page", *args)
        finally:
            os.chdir(avant)

    def dit(self, chemin, **corps):
        code, lu = self.demande("POST", f"{chemin}?t={self.jeton}", corps)
        assert code == 200, (code, lu)
        return lu

    def finit(self):
        self.regle("stop", True)
        assert self.p.wait(10) == 0, self.erreurs


def attend(chemin, delai=10):
    limite = time.time() + delai
    while not os.path.exists(chemin):
        assert time.time() < limite, f"{chemin} ne vient pas"
        time.sleep(0.005)
    return chemin


def test_la_page_lit_le_disque(banc, tmp_path):
    """/files : les dossiers, puis les fichiers d'un dossier, et ce qu'il faut pour ne pas les redire tant que rien n'y change. /places :
    d'où partir. Il y faut le jeton, une demande bien faite ; et un programme dont l'IHM ne lit pas le disque ne les connaît pas."""
    d = dossier(tmp_path)
    i = Page(banc, tmp_path)
    try:
        lu = i.dit("/files", path="Mesures")
        assert {k: lu[k] for k in ("ok", "path", "parent", "top", "truncated")} == {"ok": True, "path": str(d), "parent": str(tmp_path), "top": False, "truncated": False} and "file" not in lu
        assert [x["name"] for x in lu["dirs"]] == ["ailleurs", "archives", "Réglages"] and "size" not in lu["dirs"][0] and lu["dirs"][1]["mtime"] == 1798460000
        assert lu["files"][1] == {"name": "Essai 2.csv", "size": 20, "mtime": 1798466720} and len(lu["files"]) == 6
        assert i.dit("/files", path="Mesures", stamp=lu["stamp"]) == {"ok": True, "same": True}
        (d / "neuf").touch()
        autre = i.dit("/files", path="Mesures", stamp=lu["stamp"])
        assert autre["stamp"] != lu["stamp"] and len(autre["files"]) == 7
        assert i.dit("/files", path=str(d / "notes.txt"))["file"] == "notes.txt"
        assert i.dit("/files", path="absent") == {"ok": False, "error": f"Dossier introuvable : {tmp_path}/absent"}
        dit = i.dit("/places")
        assert (dit["ok"], dit["sep"], dit["here"], dit["box"]) == (True, "/", str(tmp_path), False) and dit["places"][-1] == {"id": "root", "path": "/"}
        assert i.dit("/browse", kind="open") == {"ok": False, "none": True, "error": "ce système n'a pas de boîte des fichiers à lui"}
        assert i.demande("POST", "/files", {"path": "."}) == (403, {"ok": False, "error": "jeton refusé"})
        assert i.demande("GET", f"/files?t={i.jeton}") == (405, {"ok": False, "error": "méthode non permise"})
        assert i.demande("POST", f"/files?t={i.jeton}", "[1]") == (200, {"ok": False, "error": "la demande n'est pas un objet JSON"})
        i.finit()
    finally:
        i.tue()
    i = Page(banc, tmp_path, "--sans-disque")
    try:
        assert [i.brut("GET", f"/{x}?t={i.jeton}")[0] for x in ("files", "places", "browse", "set")] == [404, 404, 404, 405]
    finally:
        i.tue()


def test_la_boite_du_systeme(banc, tmp_path):
    """/browse ouvre la boîte, et rend son numéro ; la page attend avec lui qu'on l'ait refermée : un chemin, rien, ou pourquoi elle ne
    s'est pas ouverte. Une boîte à la fois ; le programme, pendant ce temps, répond au reste. Fini, il ne l'attend pas."""
    i = Page(banc, tmp_path, "--boite")
    try:
        assert i.dit("/places")["box"] is True
        for dite, attendu in (("choisi /mesures/essai é.csv", {"ok": True, "done": True, "path": "/mesures/essai é.csv"}), ("ferme", {"ok": True, "done": True}), ("manque plus de place", {"ok": False, "none": True, "error": "plus de place"})):
            ouverte = i.dit("/browse", kind="save", files=TEXTE, title="Choisir « où »", value="essai.csv")
            assert set(ouverte) == {"ok", "ticket"} and ouverte["ok"], ouverte
            with open(attend(tmp_path / "demande.json"), encoding="utf-8") as f:
                assert json.load(f) == {"kind": "save", "title": "Choisir « où »", "kinds": [["Fichiers texte", "*.txt;*.csv"]], "value": "essai.csv", "owner": False}
            os.unlink(tmp_path / "demande.json")
            assert i.dit("/browse", kind="open") == {"ok": False, "error": "une boîte est déjà ouverte : choisissez-y un fichier, ou refermez-la"}
            assert i.dit("/files", path=".")["ok"] and i.dit("/browse", ticket=ouverte["ticket"] + 1) == {"ok": False, "error": "cette boîte n'est plus là"}
            (tmp_path / "reponse.tmp").write_text(dite + "\n", encoding="utf-8")
            os.rename(tmp_path / "reponse.tmp", tmp_path / "reponse.txt")
            assert i.dit("/browse", ticket=ouverte["ticket"]) == attendu == i.dit("/browse", ticket=ouverte["ticket"])
        assert i.dit("/browse", ticket=0)["error"] == "cette boîte n'est plus là"
        ouverte = i.dit("/browse", kind="folder")
        attend(tmp_path / "demande.json")
        assert ouverte["ok"]
        i.finit()                                                                             # sa boîte encore ouverte
    finally:
        i.tue()


# --- la branche Windows, contre un faux Windows ---------------------------------------------------------------------------------

def compile_windows(d, disque=RESOURCES, *options):
    exe = os.path.join(str(d), "banc_disque_windows")
    r = subprocess.run(["g++", "-std=c++17", *(options or ("-O1", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror")), "-I", str(disque), "-I", RESOURCES, "-I", os.path.join(HERE, "winstub"),
                        "-o", exe, os.path.join(HERE, "banc_disque_windows.cpp")], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc_windows(tmp_path_factory):
    return compile_windows(tmp_path_factory.mktemp("banc_disque_windows"))


def sous_windows(exe, *lignes, options=()):
    """Ce que le banc répond à chaque demande ; il n'y a rien à redire à la façon dont Windows a été appelé."""
    r = subprocess.run([exe, *options], input="".join("\t".join(x) + "\n" for x in lignes), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and not r.stderr, r.stderr
    dites = r.stdout.splitlines()
    assert dites[1::2] == ["fautes"] * len(lignes), dites[1::2]
    return [json.loads(x) for x in dites[::2]]


LONG = "l" * 200
FOND = f"C:\\mesures\\{LONG}\\{LONG}"


def test_un_dossier_de_windows(banc_windows):
    """Ses lignes : ni « . », ni « .. », ni ce que Windows cache ; une taille de plus de quatre gigaoctets, une date à la seconde. Un
    lecteur vide, un partage du réseau, un chemin de plus de deux cent soixante caractères ; ce qui se refuse, en français."""
    mesures = [["archives", True, 0, 1798466700], [LONG, True, 0, 1798466700], ["Essai 2.csv", False, 42, 1798466699], ["essai 10.csv", False, 5000000000, 1798466701], ["été.txt", False, 0, 0]]
    chemins = ["C:\\mesures", "C:/mesures/", ".", "archives\\..", '"C:\\mesures"', "C:\\mesures\\été.txt", "été.txt"]
    for chemin, lu in zip(chemins, sous_windows(banc_windows, *[("liste", x) for x in chemins])):
        assert lu == {"error": "", "path": "C:\\mesures", "parent": "C:\\", "top": False, "file": "été.txt" if chemin.endswith("été.txt") else "", "entries": mesures}, chemin
    ordinateur, racine, lecteur, vide, partage, dedans, fond = sous_windows(banc_windows, *[("liste", x) for x in ("", "C:\\", "C:", "D:\\", "\\\\serveur\\partage\\", "\\\\serveur\\partage\\relevés", FOND)])
    assert ordinateur == {"error": "", "path": "", "parent": "", "top": True, "file": "", "entries": [["C:", True, 0, 0], ["D:", True, 0, 0]]}
    assert racine == lecteur and (racine["path"], racine["parent"], racine["top"], noms(racine)) == ("C:\\", "", False, ["interdit", "mesures", "Users"])
    assert (vide["error"], vide["path"], vide["entries"]) == ("", "D:\\", [])
    assert (partage["path"], partage["parent"], noms(partage)) == ("\\\\serveur\\partage", "", ["relevés", "a.txt"])
    assert (dedans["path"], dedans["parent"], noms(dedans)) == ("\\\\serveur\\partage\\relevés", "\\\\serveur\\partage", ["b.txt"])
    assert (fond["error"], fond["path"], fond["parent"], noms(fond)) == ("", FOND, f"C:\\mesures\\{LONG}", ["au fond.txt"])
    refus = {"C:\\interdit": "Accès refusé : C:\\interdit", "C:\\rien\\là": "Dossier introuvable : C:\\rien\\là", "C:\\a|b": "Dossier introuvable : C:\\a|b", "E:": "Ce lecteur est vide : E:\\"}
    assert [x["error"] for x in sous_windows(banc_windows, *[("liste", x) for x in refus])] == list(refus.values())


def test_d_ou_partir_sous_windows(banc_windows):
    """Les dossiers de l'utilisateur sont là où Windows les range : ici, le Bureau dans OneDrive ; ceux qu'il ne trouve pas manquent.
    Sans shell32, il reste les lecteurs."""
    lecteurs = [["root", "C:\\"], ["root", "D:\\"]]
    places, ici = sous_windows(banc_windows, ("places",), ("ici",))
    assert places == [["home", "C:\\Users\\moi"], ["desktop", "C:\\Users\\moi\\OneDrive\\Bureau"], ["documents", "D:\\Documents"], *lecteurs]
    assert ici == {"here": "C:\\mesures", "sep": "\\", "box": True}
    assert sous_windows(banc_windows, ("places",), options=["--sans-shell"]) == [lecteurs]


TOUS = "[Tous les fichiers (*.*) = *.*]"


@pytest.mark.parametrize("sorte,fichiers,valeur,dite", [
    # Un fichier à lire : il existe. La boîte s'ouvre sur celui qu'on a déjà, relatif au dossier courant du programme.
    ("open", TEXTE, "essai 2.csv", ["ouvrir", f"sortes [Fichiers texte (*.txt;*.csv) = *.txt;*.csv] {TOUS}", "sorte 1", "extension txt", "part de C:\\mesures", "nom essai 2.csv", "options 0x1848"]),
    # Rien encore : le dossier du programme, à défaut du dernier où l'on a choisi.
    ("open", "", "", ["ouvrir", f"sortes {TOUS}", "sorte 1", "part au besoin de C:\\mesures", "options 0x1848"]),
    ("open", "*.c*", "C:\\mesures\\archives", ["ouvrir", f"sortes [*.c* = *.c*] {TOUS}", "sorte 1", "part de C:\\mesures\\archives", "options 0x1848"]),
    # Un fichier à écrire n'existe pas forcément, et le choisir n'y écrit rien : la boîte ne demande pas de le remplacer.
    ("save", "Mesures|*.csv|Images|*.png", "D:\\neuf.csv", ["enregistrer", f"sortes [Mesures (*.csv) = *.csv] [Images (*.png) = *.png] {TOUS}", "sorte 1", "extension csv", "part de D:\\", "nom neuf.csv", "options 0x848"]),
    # Un dossier se choisit dans celui qui le contient ; pas de sortes de fichiers.
    ("folder", TEXTE, "C:\\mesures\\archives", ["ouvrir", "part de C:\\mesures", "nom archives", "options 0x1868"]),
    ("folder", "", "", ["ouvrir", "part au besoin de C:\\mesures", "options 0x1868"]),
    ("folder", "", "C:\\", ["ouvrir", "part de C:\\", "options 0x1868"]),
    # Un fichier, qu'il existe ou non ; celui d'un dossier parti : son nom seul.
    ("any", "", "C:\\parti\\x.dat", ["ouvrir", f"sortes {TOUS}", "sorte 1", "nom x.dat", "options 0x848"]),
])
def test_la_boite_de_windows(banc_windows, sorte, fichiers, valeur, dite):
    """Ce qu'on demande à la boîte « Ouvrir » ou « Enregistrer sous », dans l'ordre ; elle s'ouvre devant la fenêtre qu'on lui donne, à
    défaut devant celle où l'on travaille, et rend un chemin, ou rien si on la referme."""
    demande_ = ("boite", sorte, "Choisir « x »", fichiers, valeur)
    lu, ferme = sous_windows(banc_windows, (*demande_, "1A", "choisi C:\\mesures\\é té.csv"), (*demande_, "", "ferme"))
    attendu = [*dite[:1], "titre Choisir « x »", *dite[1:-1]]
    assert (lu["how"], lu["path"], lu["why"], lu["sharp"]) == (0, "C:\\mesures\\é té.csv", "", 1) and lu["calls"] == [*attendu, "montre devant 0x1a, " + dite[-1]], lu
    assert (ferme["how"], ferme["path"], ferme["why"]) == (1, "", "") and ferme["calls"][-1] == "montre devant 0xf0, " + dite[-1], ferme


def test_la_boite_de_windows_qui_ne_s_ouvre_pas(banc_windows):
    """Ce qui manque se dit, et la page en ouvre alors une à elle ; tout a été rendu, même alors."""
    pour = lambda geste, *options: sous_windows(banc_windows, ("boite", "open", "", "", "", "", geste), options=options)[0]  # noqa: E731
    pannes = {("panne",): "la boîte des fichiers de Windows n'a pas rendu de chemin (0x80004005)", ("rien",): "la boîte des fichiers de Windows n'a pas rendu de chemin (0x80004005)",
              ("sans nom",): "la boîte des fichiers de Windows n'a pas rendu de chemin (0x80004005)", ("ferme", "--sans-classe"): "la boîte des fichiers de Windows ne s'ouvre pas (0x80040154)",
              ("ferme", "--com-refuse"): "COM ne s'ouvre pas (0x80010106)", ("ferme", "--sans-shell"): "ce Windows n'a pas la boîte des fichiers"}
    for quoi, pourquoi in pannes.items():
        lu = pour(*quoi)
        assert (lu["how"], lu["path"], lu["why"]) == (2, "", pourquoi), quoi
    ancien = pour("choisi D:\\x", "--windows-7")
    assert (ancien["how"], ancien["path"], ancien["sharp"]) == (0, "D:\\x", 0)


def test_la_boite_dans_un_espace_anonyme_se_voit(tmp_path):
    """tests/test_fenetre.py compile seule chaque source qui parle à Windows par des interfaces COM, et compte les appels que g++ -O2
    a perdus ; il les compterait dans celle-ci : ses interfaces, remises dans l'espace anonyme."""
    with open(DISQUE, encoding="utf-8") as f:
        texte = f.read()
    for ancien in ("}  // namespace\n\n// --- La boîte des fichiers, par COM ---", "namespace {\n\nconstexpr bool good"):
        assert texte.count(ancien) == 1, ancien
        texte = texte.replace(ancien, ancien.replace("}  // namespace", "").replace("namespace {", ""))
    assert appels_perdus(tmp_path, texte) > 0


# --- les essais voient les fautes ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def objets(tmp_path_factory):
    """Le banc et ce dont il se sert, sauf disk_transport.cpp : compilés une fois."""
    d = tmp_path_factory.mktemp("objets_du_banc")
    sources = [os.path.join(HERE, "banc_disque.cpp"), *AUTRES]
    r = subprocess.run(["g++", "-std=c++17", "-I", RESOURCES, "-c", *sources, "-pthread"], cwd=d, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:4000]
    return [str(d / (os.path.basename(s)[:-4] + ".o")) for s in sources]


FAUTES = [
    ("        if (e.name.empty() || e.name[0] == '.') continue;\n", "", test_ce_que_contient_un_dossier),
    ("        if (!e.folder && !it->is_regular_file(no)) continue;", "        if (!it->exists(no)) continue;", test_ce_que_contient_un_dossier),
    ("(at.time_since_epoch()).count() + skew;", "(at.time_since_epoch()).count() + skew - 1;", test_ce_que_contient_un_dossier),
    ("return a.folder != b.folder ? a.folder : before(a.name, b.name);", "return before(a.name, b.name);", test_ce_que_contient_un_dossier),
    ("    if (s.size() >= 2 && s.front() == '\"' && s.back() == '\"') s = trimmed(s.substr(1, s.size() - 2));\n", "", test_les_chemins),
    ("    if (!p.has_filename() && p.has_relative_path()) p = p.parent_path();\n", "", test_les_chemins),
    ("    if (!out.top) out.parent = dir.parent_path().u8string();", "    out.parent = dir.parent_path().u8string();", test_les_chemins),
    ("        eat(e.size);\n", "", test_ce_qui_change_dans_un_dossier),
    ("        eat(static_cast<std::uint64_t>(e.time));\n", "", test_ce_qui_change_dans_un_dossier),
    ("        for (const char c : e.name) sum = (sum ^ static_cast<unsigned char>(c)) * 1099511628211u;\n", "", test_ce_qui_change_dans_un_dossier),
    ("    for (const char c : out.path + '\\n' + out.file) sum = (sum ^ static_cast<unsigned char>(c)) * 1099511628211u;\n", "", test_ce_qui_change_dans_un_dossier),
    ("pattern == \"*.*\" || ", "", test_les_sortes_de_fichiers_sont_celles_de_la_page),
    ("p == '?' || p == c", "p == c", test_les_sortes_de_fichiers_sont_celles_de_la_page),
    ("            nextOf(name, resume);\n", "            ++resume;\n", test_les_sortes_de_fichiers_sont_celles_de_la_page),
    ("        while (from < in.size() && in[from] == '0') ++from;\n", "", test_les_noms_se_rangent_comme_dans_la_page),
    ("return ie - i < je - j;   // le plus long est le plus grand", "return false;", test_les_noms_se_rangent_comme_dans_la_page),
    ("        else if (c == 0xA0) c = ' ';\n", "", test_les_noms_se_rangent_comme_dans_la_page),
    ("    return a < b;\n}\n\nstd::vector<Kind>", "    return false;\n}\n\nstd::vector<Kind>", test_les_noms_se_rangent_comme_dans_la_page),
]


@pytest.mark.parametrize("ancien,nouveau,essai", FAUTES)
def test_une_faute_se_voit(objets, tmp_path, ancien, nouveau, essai):
    source = open(DISQUE, encoding="utf-8").read()
    assert source.count(ancien) == 1, ancien
    (tmp_path / "disk_transport.cpp").write_text(source.replace(ancien, nouveau), encoding="utf-8")
    exe = str(tmp_path / "banc")
    r = subprocess.run(["g++", "-std=c++17", "-I", RESOURCES, "-o", exe, str(tmp_path / "disk_transport.cpp"), *objets, "-pthread"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    (tmp_path / "ici").mkdir()
    with pytest.raises(AssertionError):
        essai(exe, *([tmp_path / "ici"] if "tmp_path" in essai.__code__.co_varnames[:2] else []))


def la_boite(exe):
    for cas in test_la_boite_de_windows.pytestmark[0].args[1]:
        test_la_boite_de_windows(exe, *cas)
    test_la_boite_de_windows_qui_ne_s_ouvre_pas(exe)


FAUTES_DE_WINDOWS = [
    ("    if (path.size() == 2 && path[1] == L':') path += L'\\\\';\n", "", test_un_dossier_de_windows),
    ("    if (path.size() < 240 || path.compare(0, 4, L\"\\\\\\\\?\\\\\") == 0) return path;", "    if (!path.empty()) return path;", test_un_dossier_de_windows),
    ("        if (share == std::wstring::npos || cut <= share) return std::wstring();\n", "", test_un_dossier_de_windows),
    (" | FILE_ATTRIBUTE_SYSTEM)) != 0) continue;", ")) != 0) continue;", test_un_dossier_de_windows),
    ("(static_cast<std::uint64_t>(found.nFileSizeHigh) << 32) | ", "", test_un_dossier_de_windows),
    ("        if (ticks > 116444736000000000u) ", "        ", test_un_dossier_de_windows),
    ("    FindClose(h);\n", "", test_un_dossier_de_windows),
    ("        if (error == ERROR_FILE_NOT_FOUND && isFolder(dir)) {", "        if (false) {", test_un_dossier_de_windows),
    ("        if (text) a.coFree(text);\n", "", test_d_ou_partir_sous_windows),
    ("    a.coUninit();\n    return picked;", "    return picked;", la_boite),
    ("    a.coFree(text);\n    return Picked::Chosen;", "    return Picked::Chosen;", la_boite),
    ("        if (p_) p_->Release();\n", "", la_boite),
    ("options |= kForceFileSystem | kNoChangeDir;", "options |= kForceFileSystem;", la_boite),
    ("    if (save) options &= ~kOverwritePrompt;", "    //", la_boite),
    ("    if (wish.kind == \"any\") options &= ~kFileMustExist;\n", "", la_boite),
    ("        if (value.empty()) box->SetDefaultFolder(start.get());\n        else ", "        ", la_boite),
    ("owner ? static_cast<HWND>(owner) : GetForegroundWindow()", "static_cast<HWND>(owner)", la_boite),
    ("    if (h == kCancelled) return Picked::Closed;\n", "", la_boite),
]


@pytest.mark.parametrize("ancien,nouveau,essai", FAUTES_DE_WINDOWS)
def test_une_faute_se_voit_sous_windows(tmp_path, ancien, nouveau, essai):
    source = open(DISQUE, encoding="utf-8").read()
    assert source.count(ancien) == 1, ancien
    (tmp_path / "disk_transport.cpp").write_text(source.replace(ancien, nouveau), encoding="utf-8")
    exe = compile_windows(tmp_path, tmp_path, "-O0")
    with pytest.raises(AssertionError):
        essai(exe)


@pytest.mark.parametrize("quoi", ["linux", "windows"])
def test_sous_asan(tmp_path, quoi):
    """Les mêmes demandes, sous ASan et UBSan."""
    if quoi == "windows":
        exe = compile_windows(tmp_path, RESOURCES, *ASAN)
        test_un_dossier_de_windows(exe)
        test_d_ou_partir_sous_windows(exe)
        la_boite(exe)
        return
    exe = compile_(tmp_path, "banc_disque_asan", *ASAN)
    for k, essai in enumerate((test_ce_que_contient_un_dossier, test_les_chemins, test_la_page_lit_le_disque, test_la_boite_du_systeme)):
        (tmp_path / str(k)).mkdir()
        essai(exe, tmp_path / str(k))
    test_les_sortes_de_fichiers_sont_celles_de_la_page(exe)
    test_les_noms_se_rangent_comme_dans_la_page(exe)
