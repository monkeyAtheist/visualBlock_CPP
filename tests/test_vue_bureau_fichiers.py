"""Les fichiers du disque dans la fenêtre de bureau d'une vue (après la 0.62) : le petit dossier au bout d'un champ de texte, qui
ouvre la boîte des fichiers du système, et l'explorateur de fichiers. Un programme compilé une fois, joué sur un écran virtuel par
le pilote de la fenêtre (tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit ce qu'il faut pour cela).

La fenêtre lit les chemins, les tailles et les dates comme la page d'une vue web (web/js/files.js, web/js/filebrowser.js) : ses
fonctions sont tirées de resources/desktop_transport.cpp et comparées à celles de la page, pour des chemins de Linux et de Windows.
L'explorateur : ce qu'il montre, ce qu'on y fait à la souris, au clavier et au doigt, ce que le diagramme y écrit, le dossier dont on
ne sort pas, un dossier qui change ou qui manque. Le petit dossier : les champs qui l'ont, ce qu'il demande à la boîte du système (un
faux zenity), ce qu'il en reçoit. La boîte de Windows : tests/test_windows.py, sous Wine ; ce que lit le disque lui-même :
tests/test_disk_transport.py.

    python3 -m pytest tests/test_vue_bureau_fichiers.py
"""
import json
import os
import re
import shutil
import subprocess
import types

import pytest

from harness import ROOT
from test_core import node, wire
from test_disk_transport import de_la_page, dossier
from test_face_avant import projet
from test_proprietes import prop
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_bureau import (  # noqa: F401 (ecran, poste : l'écran virtuel et le cache du poste, pris par leur nom)
    Lance, a_l_ecran, construit, couleur_css, ecran, joue, melange, palettes_de_l_editeur, poste, proche,
)
from test_vue_web import verifie, vue, vue_json

BUREAU = os.path.join(ROOT, "resources", "desktop_transport.cpp")

# Les textes qu'on règle, et l'entrée où va chacun : celle qui attend un chemin donne à son champ un petit dossier. « fichier »,
# « autre » et « rep » sont ceux des explorateurs ; « libre » ne va nulle part.
TEXTES = [("lire", "à lire", ("file.read", "p")), ("ecrire", "à écrire", ("file.write", "p")), ("lister", "à lister", ("file.list", "p")), ("nommer", "à nommer", ("path.absolute", "p")),
          ("libre", "libre", None), ("fichier", "fichier", None), ("autre", "autre", None), ("rep", "rep", None), ("cible", "cible", None)]


def diagramme():
    """Une boucle de dix millisecondes par tour, jusqu'à « arrêter » : chaque texte qu'on règle (« libre ») se recopie dans un
    indicateur (« libre lu »). Ceux qui vont à un bloc de fichiers y vont dans un cas qui ne s'exécute jamais. « aller » écrit
    « cible » dans « fichier », la valeur d'un explorateur ; « trier » n'y laisse voir que les tableaux."""
    dedans, fils, variables = [], [], [*(var(nom, titre, "bool", "in", False) for nom, titre in (("arreter", "arrêter"), ("aller", "aller"), ("trier", "trier"))), var("tours", "tours", "i32", "out", 0)]
    jamais, liens, entrees = [], [], []
    for k, (nom, titre, bloc) in enumerate(TEXTES):
        dedans += [rd("r" + nom, nom, 40, 40 + 60 * k), wr("w" + nom, "lu_" + nom, 300, 40 + 60 * k)]
        fils.append(wire(k + 1, ("r" + nom, "out"), ("w" + nom, "in")))
        variables += [var(nom, titre, "string", "in", ""), var("lu_" + nom, titre + " lu", "string", "out", "")]
        if bloc:
            entrees.append(("t" + nom, "in", 30 + 60 * k))
            jamais.append(node("b" + nom, bloc[0], 100, 20 + 60 * k))
            liens.append(wire(40 + k, ("C", "t" + nom), ("b" + nom, bloc[1])))
            fils.append(wire(20 + k, ("r" + nom, "out"), ("C", "t" + nom)))
    jamais.append(const("mot", "string", "essai", 20, 300))
    liens.append(wire(61, ("mot", "out"), ("becrire", "text")))
    dedans += [const("non", "bool", False, 500, 20), struct("C", "case", 560, 40, 320, 320, tunnels=entrees, frames=[(jamais, liens), ([], [])]),
               rd("rva", "aller", 500, 420), struct("V", "case", 560, 420, 320, 120, tunnels=[("tc", "in", 60)], frames=[([wr("wva", "fichier", 160, 60)], [wire(60, ("V", "tc"), ("wva", "in"))]), ([], [])]),
               rd("rtr", "trier", 500, 560), struct("T", "case", 560, 560, 320, 120, frames=[([const("csv", "string", "Tableaux|*.csv", 20, 40), prop("PF", 160, 40, ["=files"], {"var": "fichier"})],
                                                                                              [wire(62, ("csv", "out"), ("PF", "=files"))]), ([], [])]),
               rd("ra", "arreter", 40, 640), const("c10", "i32", 10, 40, 700), node("at", "time.wait", 200, 700), wr("wt", "tours", 300, 760)]
    fils += [wire(70, ("non", "out"), ("C", "sel")), wire(71, ("rva", "out"), ("V", "sel")), wire(72, ("rcible", "out"), ("V", "tc")), wire(73, ("ra", "out"), ("L", "stop")),
             wire(74, ("c10", "out"), ("at", "ms")), wire(75, ("L", "i"), ("wt", "in")), wire(76, ("rtr", "out"), ("T", "sel"))]
    return [{"id": "L", "type": "while", "x": 40, "y": 40, "w": 1000, "h": 900, "tunnels": [], "frames": [{"nodes": dedans, "wires": fils}]}], [], variables


D_OFFICE = [{"id": "lire", "kind": "text", "var": "lire", "x": 20, "y": 20, "w": 260}, {"id": "ecrire", "kind": "text", "var": "ecrire", "x": 20, "y": 90, "w": 260},
            {"id": "lister", "kind": "text", "var": "lister", "x": 20, "y": 160, "w": 260}, {"id": "libre", "kind": "text", "var": "libre", "x": 20, "y": 230, "w": 260},
            {"id": "fichier", "kind": "files", "var": "fichier", "x": 300, "y": 20}, {"id": "rep", "kind": "files", "var": "rep", "x": 640, "y": 20, "w": 240, "pick": "folder", "above": False},
            {"id": "fin", "kind": "button", "var": "arreter", "x": 780, "y": 560, "w": 100, "text": "Arrêter"}]


def programme_des_fichiers(racine, nom, genre, elements=(), w=900):
    """Le projet du programme de ces essais ; genre : « web », la page d'une fenêtre d'Edge, ou « desktop »."""
    return vue(projet(str(racine), {"Main": diagramme()}, nom=nom),
               {"format": 13, "window": {"title": nom, "w": w, "h": 620, "stop": "arrêter", "kind": genre}, "items": [*(elements or D_OFFICE)]}, {})


@pytest.fixture(scope="module")
def fichiers(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Fichiers », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = programme_des_fichiers(tmp_path_factory.mktemp("fichiers"), "Fichiers", "desktop")
    assert verifie(d) == (0, [], [])
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@pytest.fixture
def jeu(fichiers, ecran, tmp_path):  # noqa: F811
    """Joue un scénario dans la fenêtre de « Fichiers », où sont ces éléments, avec un écho de chaque texte (« lu_fichier »), de quoi
    faire écrire « cible » par le diagramme, et un bouton d'arrêt. attend : rend le programme en marche au lieu d'attendre sa fin."""
    passes = []

    def jouer(scenario, elements, *args, env=None, vue_=None, attend=True, **options):
        lus = [{"id": "lu_" + nom, "kind": "text", "var": "lu_" + nom, "x": 10 + 220 * (k % 4), "y": 640 + 28 * (k // 4), "w": 210, "hideLabel": True} for k, (nom, _, _) in enumerate(TEXTES[:8])]
        menu = [{"id": "cible", "kind": "text", "var": "cible", "x": 10, "y": 606, "w": 520, "hideLabel": True}, {"id": "aller", "kind": "button", "var": "aller", "x": 540, "y": 604, "w": 100},
                {"id": "fin", "kind": "button", "var": "arreter", "x": 780, "y": 604, "w": 100, "text": "Arrêter"}]
        modele = {**json.loads(json.dumps(fichiers.vue)), "h": 700, "items": [*elements, *menu, *lus], **(vue_ or {})}
        p = Lance(ecran, tmp_path / f"passe{len(passes)}", fichiers.exe, scenario, *args, env=env, vue=modele)
        passes.append(p)
        if not attend:
            return p
        fini = p.finit(**options)
        assert fini.code == 0, fini.erreurs
        return fini
    yield jouer
    for p in passes:
        p.tue()


# --- les chemins, les tailles, les dates ----------------------------------------------------------------------------------------

def fonction(source, debut):
    """Le texte d'une fonction du runtime : de sa première ligne à l'accolade qui la ferme."""
    assert source.count(debut) == 1, debut
    a = source.index(debut)
    return source[a:source.index("\n}\n", a) + 3]


def banc_des_chemins(d, source):
    """Un banc des fonctions que l'explorateur de la fenêtre a en propre : une demande par ligne, ses champs séparés par des
    tabulations ; une réponse de JSON par ligne."""
    aides = ["std::size_t charBytes(const std::string& s, std::size_t at)\n{", "std::string fixedText(double n, int digits)\n", "std::string replaced(std::string s, char from, const char* to)\n",
             "bool localTime(std::time_t at, std::tm& t)\n", "unsigned lowered(unsigned cp)\n"]
    a, b = "// Les chemins, comme filebrowser.js les lit.", "// Un signe de 16 px"
    assert source.count(a) == source.count(b) == 1
    texte = """#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
""" + "\n".join(fonction(source, x) for x in aides) + source[source.index(a):source.index(b)] + r"""
std::string q(const std::string& s)
{
    std::string out = "\"";
    for (const char c : s) out += c == '"' || c == '\\' ? std::string("\\") + c : std::string(1, c);
    return out + "\"";
}
std::string said(const std::vector<Step>& steps)
{
    std::string out;
    for (const Step& s : steps) out += (out.empty() ? "[" : ",[") + q(s.name) + "," + q(s.path) + "]";
    return "[" + out + "]";
}
int main()
{
    for (std::string line; std::getline(std::cin, line);) {
        std::vector<std::string> d;
        std::istringstream cut(line);
        for (std::string x; std::getline(cut, x, '\t');) d.push_back(x);
        while (d.size() < 4) d.emplace_back();
        const char sep = d[1].empty() ? '/' : d[1][0];
        const std::string& f = d[0];
        std::cout << (f == "base" ? q(baseName(d[2])) : f == "joint" ? q(joinPath(d[2], d[3], sep)) : f == "absolu" ? std::string(isAbsolute(d[2], sep) ? "true" : "false")
                    : f == "parent" ? q(parentOf(d[2], sep)) : f == "dedans" ? std::string(within(d[2], d[3], sep) ? "true" : "false") : f == "etapes" ? said(stepsOf(d[2], sep, d[3]))
                    : f == "ligne" ? q(pathIn(d[2], d[3], sep)) : f == "droit" ? q(straightPath(d[2], sep)) : f == "taille" ? q(sizeText(std::strtoull(d[2].c_str(), nullptr, 10))) : f == "date" ? q(dateText(std::strtoll(d[2].c_str(), nullptr, 10))) : "null") << "\n";
    }
}
"""
    (d / "chemins.cpp").write_text(texte, encoding="utf-8")
    r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-Wshadow", "-o", str(d / "chemins"), str(d / "chemins.cpp")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and not r.stderr, r.stderr[:3000]
    return str(d / "chemins")


CHEMINS = {
    "/": ["/", "/home", "/home/", "/home/moi/Mesures", "/home/moi/été.txt", "relatif/x.txt", "nom", "", "/a\\b", "../haut", "/home/moi/", "//deux"],
    "\\": ["C:\\", "c:\\Users", "C:\\Users\\moi", "C:\\Users\\moi\\", "C:/Users/moi/x.txt", "D:", "\\\\serveur\\partage", "\\\\serveur\\partage\\", "\\\\serveur\\partage\\Relevés\\été.csv", "\\\\serveur",
           "\\\\", "relatif\\x.txt", "x/y.txt", "nom", "", "\\Users", "C:relatif", "C:\\ÉTÉ\\Œuvre", "c:\\été\\œUVRE\\Ÿ.txt"],
}


def essaie_les_chemins(exe):
    cas = [(f, sep, a, "") for sep, chemins in CHEMINS.items() for f in ("base", "absolu", "parent") for a in chemins]
    # Un dossier tel que le disque le rend, et ce qu'on y met ou ce qu'on y cherche.
    dossiers = {"/": ["/", "/home", "/home/moi"], "\\": ["C:\\", "C:\\Users", "C:\\ÉTÉ", "\\\\serveur\\partage", "C:"]}
    cas += [(f, sep, a, b) for sep, chemins in dossiers.items() for f in ("joint", "ligne") for a in chemins for b in ("x.txt", "Mesures", "")]
    cas += [("ligne", "\\", "", "C:"), ("ligne", "\\", "", "C:\\"), ("ligne", "/", "", "/")]
    cas += [("dedans", sep, b, a) for sep, chemins in dossiers.items() for a in chemins for b in CHEMINS[sep] if b]
    cas += [("etapes", "/", a, "") for a in ("/", "/home", "/home/moi/Mesures", "")] + [("etapes", "\\", a, "") for a in ("", "C:\\", "C:\\Users\\moi", "\\\\serveur\\partage", "\\\\serveur\\partage\\Relevés")]
    cas += [("etapes", "/", "/home/moi/Mesures/a", "/home/moi/Mesures"), ("etapes", "/", "/home/moi/Mesures", "/home/moi/Mesures"), ("etapes", "/", "/etc", "/"), ("etapes", "\\", "C:\\Mesures\\Été\\x", "c:\\mesures"), ("etapes", "\\", "C:\\a", "C:\\")]
    cas += [("droit", "/", a, "") for a in ("/a/./b/../c", "/../..", "/a//b/", "/a/b.c/...", "/")] + [("droit", "\\", a, "") for a in ("C:\\a\\.\\b\\..\\c", "c:/a/../../b/", "\\\\serveur\\partage\\..\\x\\", "C:\\", "C:\\..")]
    cas += [("taille", "", str(n), "") for n in (0, 1, 2, 1023, 1024, 1025, 1536, 10188, 10240, 10752, 1048575, 1048576, 1258291, 5000000000, 1099511627776, 1649267441664, 5629499534213120, 123456789012345678)]
    dates = [0, 1, 1798466700, 1782655500, 951782399, 4102444799]
    r = subprocess.run([exe], input="".join("\t".join(x) + "\n" for x in cas), capture_output=True, text=True, timeout=60)
    lu = [json.loads(x) for x in r.stdout.splitlines()]
    page = de_la_page("""([f, sep, a, b]) => f === 'base' ? baseName(a) : f === 'joint' ? joinPath(a, b, sep) : f === 'absolu' ? Boolean(isAbsolute(a, sep)) : f === 'parent' ? parentOf(a, sep)
        : f === 'dedans' ? relativeTo(sep === '\\\\' ? a.replaceAll('/', sep) : a, b, sep) !== null : f === 'etapes' ? stepsOf(a, sep, b).map((x) => [x.name, x.path]) : f === 'ligne' ? pathIn(a, b, sep) : f === 'droit' ? straightPath(a, sep)
        : sizeText(Number(a)).replaceAll('\\u202f', '\\u00a0')""", cas)   # la police d'un système n'a pas toujours l'espace fine que le navigateur met aux milliers
    assert lu == page, [(c, a, b) for c, a, b in zip(cas, lu, page) if a != b][:8]
    for fuseau in ("UTC", "Europe/Paris", "America/St_Johns"):
        r = subprocess.run([exe], input="".join(f"date\t\t{x}\n" for x in dates), env=dict(os.environ, TZ=fuseau), capture_output=True, text=True, timeout=60)
        assert [json.loads(x) for x in r.stdout.splitlines()] == de_la_page("(t) => dateText(t)", dates, fuseau), fuseau


def test_les_chemins_sont_ceux_de_la_page(tmp_path):
    """Le nom d'un chemin, son dossier, ce qui est dans un dossier, les étapes qu'on en voit, la taille et la date d'un fichier : comme
    la page les écrit, sous Linux et sous Windows — où la casse ne compte pas, où un partage du réseau tient lieu de lecteur."""
    essaie_les_chemins(banc_des_chemins(tmp_path, open(BUREAU, encoding="utf-8").read()))


# --- l'explorateur ---------------------------------------------------------------------------------------------------------------

def explorateur(d, ident="x", var_="fichier", x=10, y=10, w=440, h=280, **plus):
    return {"id": ident, "kind": "files", "var": var_, "x": x, "y": y, "w": w, "h": h, "hideLabel": True, "root": str(d), **plus}


def lignes_de_la_page(d, sortes="", dossiers=False, large=440, details=True, fuseau="UTC", corps=13):
    """Les lignes de ce dossier telles que la page les montre : le nom, si c'est un dossier, sa date, sa taille."""
    vus = {"dirs": [], "files": []}
    for e in os.scandir(d):
        if not e.name.startswith(".") and (e.is_dir() or e.is_file()):
            vus["dirs" if e.is_dir() else "files"].append({"name": e.name, "size": 0 if e.is_dir() else e.stat().st_size, "mtime": int(e.stat().st_mtime)})
    [lignes] = de_la_page("""([l, sortes, dossiers, place, details]) => { const voit = columnsFor(place); return rowsOf(l, kindsOf(sortes), dossiers)
        .map((r) => [r.name, r.dir, details && voit.date ? dateText(r.mtime) : '', details && voit.size && !r.dir ? sizeText(r.size) : '']); }""", [[vus, sortes, dossiers, (large - 4) / corps, details]], fuseau)
    return lignes


@a_l_ecran
def test_ce_que_montre_un_explorateur(jeu, tmp_path):
    """Les dossiers, puis les fichiers, dans l'ordre de la page ; leur date et leur taille si la largeur le permet, à l'heure du poste ;
    ce que ses réglages en gardent. Les étapes du chemin, depuis la racine du disque, ou depuis le dossier dont on ne sort pas. Ce qu'il
    dit d'un dossier où il n'y a rien à montrer, ou qui ne se lit pas."""
    d = dossier(tmp_path)
    (d / "Réglages" / "a.txt").write_text("a")
    with open(d / "gros.bin", "wb") as f:
        f.truncate(5_000_000_000)
    os.utime(d / "gros.bin", (1782655500, 1782655500))                                          # en juin : l'heure d'été de Paris
    elements = [explorateur(d), explorateur(d, "moyen", x=460, w=300, h=130), explorateur(d, "mince", x=770, w=120), explorateur(d, "nus", x=460, y=150, w=300, h=140, details=False),
                explorateur(d, "sortes", y=300, w=340, h=140, files="Mesures|*.csv|Images|*.png"), explorateur(d, "dossiers", "rep", x=360, y=300, w=260, h=140, pick="folder", above=False),
                explorateur(d / "archives", "vide", x=630, y=300, w=260, h=80, above=False), explorateur(d / "Réglages", "aucun", x=630, y=390, w=260, h=80, files="*.png"),
                explorateur(d / "Réglages", "rien", "rep", x=630, y=480, w=260, h=80, pick="folder"), explorateur(tmp_path / "parti", "absent", y=450, w=340, h=110),
                explorateur("", "ici", x=360, y=450, w=260, h=110)]
    p = jeu("voir:x~notes.txt\nvoir:absent~introuvable\nvoir:ici~scenario.txt\nattendre:150\netat:vu\nfermer", elements, env={"TZ": "Europe/Paris"})
    vus = p.etat("vu")["files"]
    page = lambda *a, **k: lignes_de_la_page(*a, fuseau="Europe/Paris", **k)  # noqa: E731
    assert vus["x"]["rows"] == page(d) and ["gros.bin", False, "28/06/2026 16:05", "4,7\xa0Go"] in vus["x"]["rows"] and ["essai 1.csv", False, "28/12/2026 15:05", "10\xa0octets".replace("\xa0", " ")] in vus["x"]["rows"]
    assert [r[0] for r in vus["x"]["rows"]] == ["ailleurs", "archives", "Réglages", "essai 1.csv", "Essai 2.csv", "essai 10.csv", "été.txt", "gros.bin", "notes.txt", "Zone.txt"]
    assert vus["moyen"]["rows"] == page(d, large=300) and vus["moyen"]["rows"][4][2:] == ["", "20 octets"]
    assert vus["mince"]["rows"] == page(d, large=120) == vus["nus"]["rows"] == page(d, details=False) and vus["mince"]["rows"][4][2:] == ["", ""]
    assert vus["sortes"]["rows"] == page(d, "Mesures|*.csv|Images|*.png") and len(vus["sortes"]["rows"]) == 6
    assert vus["dossiers"]["rows"] == page(d, dossiers=True, large=260) and [r[0] for r in vus["dossiers"]["rows"]] == ["ailleurs", "archives", "Réglages"]
    # Où l'on est, et si l'on peut remonter.
    assert (vus["x"]["folder"], vus["x"]["steps"], vus["x"]["rises"]) == (str(d), ["/", *str(d).strip("/").split("/")], True)
    assert (vus["dossiers"]["folder"], vus["dossiers"]["steps"], vus["dossiers"]["rises"]) == (str(d), ["Mesures"], False)
    assert "mince/etape/0" not in p.etat("vu")["zones"]                                                  # d'un chemin trop long, on voit la fin
    assert vus["ici"]["folder"] == p.dossier and {"scenario.txt", "vue.json"} <= {r[0] for r in vus["ici"]["rows"]}   # sans dossier de départ : celui où le programme a été lancé
    assert {k: (vus[k]["note"], vus[k]["trouble"]) for k in ("x", "vide", "aucun", "rien", "absent")} == {
        "x": ("", False), "vide": ("dossier vide", False), "aucun": ("aucun fichier de cette sorte", False), "rien": ("aucun dossier", False), "absent": (f"Dossier introuvable : {tmp_path}/parti", True)}
    assert {k: v["chosen"] for k, v in vus.items()} == dict.fromkeys(vus) and vus["absent"]["rows"] == []


@a_l_ecran
def test_a_la_souris(jeu, tmp_path):
    """Un clic choisit un fichier : la variable reçoit son chemin complet. Un double clic ouvre un dossier, dont le premier clic n'est
    pas une valeur ; une étape du chemin y mène, le bouton du haut remonte ; en remontant, le repère est sur le dossier d'où l'on vient.
    Ce qui était choisi se revoit choisi quand on revient dans son dossier."""
    d = dossier(tmp_path)
    (d / "Réglages" / "Capteur").mkdir()
    (d / "Réglages" / "Capteur" / "gain.txt").write_text("2")
    p = jeu(f"""
        voir:x~notes.txt
        clic:x/3
        voir:lu_fichier={d}/essai 1.csv
        etat:choisi
        clic:x/1
        attendre:200
        etat:dossier
        double:x/2
        voir:x=Capteur
        etat:dedans
        double:x/0
        voir:x=gain.txt
        clic:x/0
        voir:lu_fichier={d}/Réglages/Capteur/gain.txt
        clic:x/etape/{len(str(d).strip('/').split('/'))}
        voir:x~notes.txt
        etat:etape
        clic:x/haut
        voir:x~Mesures
        etat:haut
        double:x/0
        voir:x~notes.txt
        etat:revenu
        survol:x/haut
        attendre:700
        voir:#bulle=Dossier parent (Retour arrière)
        survol:x/3
        attendre:700
        etat:entier
        fermer
    """, [explorateur(d)])
    choisi, sur, dedans, etape, haut, revenu = (p.etat(n)["files"]["x"] for n in ("choisi", "dossier", "dedans", "etape", "haut", "revenu"))
    assert (choisi["at"], choisi["chosen"], choisi["folder"]) == ("essai 1.csv", "essai 1.csv", str(d))
    assert (sur["at"], sur["chosen"]) == ("archives", "essai 1.csv")                                   # le repère y va, le choix reste
    assert (dedans["folder"], dedans["steps"][-2:], dedans["chosen"]) == (f"{d}/Réglages", ["Mesures", "Réglages"], None)
    assert (etape["folder"], etape["at"], etape["chosen"]) == (str(d), "Réglages", None)
    assert (haut["folder"], haut["at"]) == (str(tmp_path), "Mesures")
    assert revenu["folder"] == str(d) and "#bulle" not in p.etat("entier")["said"]                      # un nom qu'on lit en entier n'en a pas


@a_l_ecran
def test_au_clavier(jeu, tmp_path):
    """Tab arrive sur la liste, une seule fois ; les flèches, Début, Fin et les pages y mènent le repère, et choisissent un fichier ;
    des lettres le mènent au nom qui commence ainsi, sans regarder ni les accents ni les majuscules. Entrée ouvre le dossier, Retour
    arrière et Alt+Haut remontent. Un anneau entoure la ligne tant qu'on est au clavier."""
    d = dossier(tmp_path)
    for k in range(40):
        (d / f"suite {k}").touch()
    p = jeu(f"""
        voir:x~notes.txt
        touche:Tab
        attendre:80
        etat:arrive
        touche:Bas
        touche:Bas
        touche:Bas
        voir:lu_fichier={d}/essai 1.csv
        capture:anneau
        touche:Haut
        etat:dossier
        touche:Fin
        voir:lu_fichier={d}/Zone.txt
        etat:fin
        touche:PagePréc
        etat:page
        touche:PageSuiv
        voir:lu_fichier={d}/Zone.txt
        touche:Début
        etat:debut
        taper:e
        voir:lu_fichier={d}/essai 1.csv
        taper:t
        voir:lu_fichier={d}/été.txt
        attendre:800
        taper:RE
        attendre:80
        etat:lettres
        touche:Entrée
        voir:#clavier=x
        voir:x=dossier vide
        touche:Retour
        voir:x~notes.txt
        etat:remonte
        touche:Ctrl+Fin
        touche:Alt+Bas
        etat:pas_a_lui
        touche:Alt+Haut
        voir:x~Mesures
        touche:Tab
        attendre:80
        etat:apres
        fermer
    """, [explorateur(d)])
    vu = lambda nom: p.etat(nom)["files"]["x"]  # noqa: E731
    assert (vu("arrive")["at"], vu("arrive")["chosen"], p.etat("arrive")["focus"]) == ("ailleurs", None, "x")
    assert (vu("dossier")["at"], vu("dossier")["chosen"]) == ("Réglages", "essai 1.csv")
    assert vu("fin")["at"] == "Zone.txt" and vu("fin")["scroll"] > 700 and (vu("debut")["at"], vu("debut")["scroll"]) == ("ailleurs", 0)
    noms = [r[0] for r in vu("fin")["rows"]]
    assert noms.index("Zone.txt") - noms.index(vu("page")["at"]) == 9                                 # la hauteur de la liste, moins une ligne
    assert (vu("lettres")["at"], vu("remonte")["at"], vu("remonte")["folder"], vu("pas_a_lui")["at"]) == ("Réglages", "Réglages", str(d), "Réglages")
    assert p.etat("apres")["focus"] == "cible"
    # L'anneau de la ligne : deux pixels d'encre à ses bords ; son fond, celui d'un choix.
    couleurs = {nom: couleur_css(v)[:3] for nom, v in palettes_de_l_editeur()[0].items() if re.fullmatch(r"#[0-9a-f]{3,6}", v.strip(), re.I)}
    x0, y0, x1, y1 = p.etat("arrive")["zones"]["x/3"]
    image, milieu = p.image("anneau"), int((x0 + x1) / 2) + 30
    assert all(proche(image.pixel(milieu, y), couleurs["ink"], 3) for y in (int(y0), int(y0) + 1, int(y1) - 1, int(y1) - 2)), [image.pixel(milieu, y) for y in range(int(y0) - 1, int(y1) + 1)]
    assert proche(image.pixel(milieu, int(y0) + 5), melange(couleurs["t-string"], couleurs["surface"], 0.24), 2)


@a_l_ecran
def test_le_diagramme_y_mene(jeu, tmp_path):
    """Un chemin que le diagramme écrit ouvre son dossier, et sa ligne est celle qu'on voit choisie ; un chemin relatif part du dossier
    courant du programme, ses « .. » suivis ; un fichier qui n'est pas encore là ouvre le sien. Un chemin qui ne mène nulle part, un
    texte vide ne bougent rien. On ne sort pas du dossier de départ quand il le dit."""
    d = dossier(tmp_path)
    (d / "Réglages" / "gain.txt").write_text("2")
    libre, garde = explorateur(d), explorateur(d, "garde", x=460, w=420, above=False)
    mene = lambda chemin: f"clic:cible\ntouche:Ctrl+A\ntaper:{chemin}\ntouche:Entrée\nvoir:cible={chemin}\nclic:aller\nvoir:lu_fichier={chemin}\nattendre:200\n"  # noqa: E731
    p = jeu("voir:x~notes.txt\nvoir:garde~notes.txt\n" + mene(f"{d}/notes.txt") + "touche:Maj+Tab\ntouche:Maj+Tab\nattendre:80\netat:clavier\n" + mene(f"{d}/Réglages/gain.txt") + "voir:x=gain.txt\netat:dedans\n" + mene(f"{d}/pas encore.csv") + "voir:x~notes.txt\netat:futur\n" + mene("../Mesures/été.txt")
            + "etat:relatif\n" + mene(f"{tmp_path}/ailleurs.txt") + "voir:x~Mesures\netat:dehors\n" + mene("/n/existe/pas.txt") + "etat:nulle_part\n" + mene(f"{d}/archives") + "voir:x~Zone.txt\netat:un_dossier\n" + mene(f"{d}/notes.txt") + "etat:revenu\n"
            + "clic:cible\ntouche:Ctrl+A\ntouche:Suppr\ntouche:Entrée\nvoir:cible=\nclic:aller\nvoir:lu_fichier=\nattendre:200\netat:vide\nfermer", [libre, garde])
    vu = lambda nom: [(e["folder"], e["chosen"]) for e in (p.etat(nom)["files"][x] for x in ("x", "garde"))]  # noqa: E731
    assert (p.etat("clavier")["focus"], p.etat("clavier")["files"]["garde"]["at"]) == ("garde", "notes.txt")       # le clavier y arrive sur la ligne choisie
    assert vu("dedans") == [(f"{d}/Réglages", "gain.txt")] * 2
    assert vu("futur") == [(str(d), None)] * 2
    assert vu("relatif") == [(str(d), "été.txt")] * 2                                                    # chaque passe a son dossier, à côté de « Mesures »
    assert vu("dehors") == [(str(tmp_path), None), (str(d), None)]
    assert vu("nulle_part") == vu("dehors")
    assert vu("un_dossier") == [(str(d), None)] * 2                                                       # on y choisit un fichier : ce nom n'en est pas un
    assert vu("revenu") == [(str(d), "notes.txt")] * 2 and vu("vide") == [(str(d), None)] * 2


@a_l_ecran
def test_on_y_choisit_un_dossier(jeu, tmp_path):
    """« On y choisit : un dossier » : un clic sur un dossier le choisit, un double clic y entre. Gardé dans son dossier de départ, il ne
    remonte pas plus haut, ni par le bouton, ni au clavier ; ses étapes partent de là. L'écrire, lui qui n'y a pas de ligne, y ramène."""
    d = dossier(tmp_path)
    (d / "Réglages" / "Capteur").mkdir()
    p = jeu(f"""
        voir:x~archives
        clic:x/2
        voir:lu_rep={d}/Réglages
        etat:choisi
        touche:Retour
        clic:x/haut
        attendre:150
        etat:garde
        double:x/2
        voir:x=Capteur
        clic:x/0
        voir:lu_rep={d}/Réglages/Capteur
        etat:dedans
        touche:Retour
        voir:x~archives
        etat:remonte
        double:x/2
        voir:x=Capteur
        clic:vers
        touche:Ctrl+A
        taper:{d}
        touche:Entrée
        voir:x~archives
        etat:ecrit
        fermer
    """, [explorateur(d, var_="rep", pick="folder", above=False), {"id": "vers", "kind": "text", "var": "rep", "x": 10, "y": 300, "w": 440, "hideLabel": True}], manques=True)
    vu = lambda nom: p.etat(nom)["files"]["x"]  # noqa: E731
    assert p.manques and all("x/haut" in m for m in p.manques), p.manques                                # il n'y a pas de bouton à cliquer
    assert vu("choisi")["chosen"] == "Réglages" and (vu("garde")["folder"], vu("garde")["rises"]) == (str(d), False)
    assert (vu("dedans")["steps"], vu("dedans")["rises"]) == (["Mesures", "Réglages"], True)
    assert (vu("remonte")["folder"], vu("remonte")["at"], vu("remonte")["chosen"]) == (str(d), "Réglages", None)
    assert (vu("ecrit")["folder"], vu("ecrit")["chosen"]) == (str(d), None)


@a_l_ecran
def test_le_dossier_est_relu(jeu, tmp_path):
    """Un fichier que l'on vient d'écrire y paraît tout seul, sans que le repère ni le défilement ne bougent ; un dossier effacé reste
    tel qu'on l'a vu, et l'explorateur dit qu'il n'y a plus où remonter ; un dossier de départ qui manquait se montre dès qu'il est là,
    et la valeur y mène alors."""
    d = dossier(tmp_path)
    for k in range(30):
        (d / f"suite {k:02}").touch()
    (tmp_path / "parti" / "dedans").mkdir(parents=True)
    (tmp_path / "parti" / "dedans" / "reste.txt").touch()
    p = jeu(f"""
        voir:x~notes.txt
        clic:x
        taper:suite 20
        voir:lu_fichier={d}/suite 20
        clic:cible
        taper:{tmp_path}/tard/b.txt
        touche:Entrée
        voir:tard~introuvable
        voir:seul=reste.txt
        etat:avant
        voir:x~suite 200
        etat:apres
        clic:seul/haut
        attendre:300
        etat:parti
        voir:tard~a.txt
        clic:aller
        voir:lu_fichier={tmp_path}/tard/b.txt
        attendre:200
        etat:tard
        fermer
    """, [explorateur(d, above=False), explorateur(tmp_path / "tard", "tard", x=460, w=420, above=False), explorateur(tmp_path / "parti" / "dedans", "seul", "autre", y=300, h=140)], attend=False)
    avant = p.etat("avant")["files"]
    shutil.rmtree(tmp_path / "parti")
    (d / "suite 200").touch()
    apres, parti = p.etat("apres")["files"], p.etat("parti")["files"]["seul"]
    (tmp_path / "tard").mkdir()
    for nom in ("a.txt", "b.txt"):
        (tmp_path / "tard" / nom).touch()
    tard = p.etat("tard", delai=30)["files"]
    assert p.finit().code == 0
    assert avant["x"]["scroll"] > 300 and {k: apres["x"][k] for k in ("at", "chosen", "scroll", "folder")} == {k: avant["x"][k] for k in ("at", "chosen", "scroll", "folder")}
    assert [r[0] for r in apres["x"]["rows"]].index("suite 200") == [r[0] for r in avant["x"]["rows"]].index("Zone.txt")
    assert (parti["folder"], [r[0] for r in parti["rows"]], parti["note"], parti["trouble"]) == (f"{tmp_path}/parti/dedans", ["reste.txt"], f"Dossier introuvable : {tmp_path}/parti", True)
    assert (avant["tard"]["trouble"], avant["tard"]["steps"][-1]) == (True, "tard")
    assert (tard["tard"]["folder"], tard["tard"]["steps"], tard["tard"]["chosen"], tard["tard"]["trouble"]) == (f"{tmp_path}/tard", ["tard"], "b.txt", False)
    assert (tard["x"]["folder"], tard["x"]["chosen"]) == (str(d), None)


@a_l_ecran
def test_un_reglage_que_le_diagramme_ecrit(jeu, tmp_path):
    """Les sortes de fichiers que le diagramme demande s'appliquent aussitôt, et l'explorateur reste dans le dossier où l'on est."""
    d = dossier(tmp_path)
    for nom in ("gain.csv", "gain.txt"):
        (d / "Réglages" / nom).touch()
    p = jeu("voir:x~notes.txt\ndouble:x/2\nvoir:x~gain.txt\netat:avant\nclic:trier\nvoir:x=gain.csv\netat:apres\nfermer",
            [explorateur(d), {"id": "trier", "kind": "button", "var": "trier", "x": 460, "y": 10, "w": 100}])
    vu = lambda nom: (p.etat(nom)["files"]["x"]["folder"], [r[0] for r in p.etat(nom)["files"]["x"]["rows"]])  # noqa: E731
    assert (vu("avant"), vu("apres")) == ((f"{d}/Réglages", ["gain.csv", "gain.txt"]), (f"{d}/Réglages", ["gain.csv"]))


@a_l_ecran
def test_au_doigt_et_grise(jeu, tmp_path):
    """Un doigt qui glisse fait défiler la liste, et n'y choisit rien ; un doigt qui touche choisit. Un explorateur grisé se lit, et ne se
    règle pas ; un programme fini non plus. Un explorateur à peine plus haut que sa barre ne montre que son chemin."""
    d = dossier(tmp_path)
    for k in range(40):
        (d / f"suite {k}").touch()
    p = jeu(f"""
        voir:x~notes.txt
        poser:x/6
        glisser:0,-120
        attendre:100
        etat:glisse
        lacher
        etat:leve
        toucher:x/10
        attendre:80
        etat:touche
        clic:gris@0.4,0.4
        double:gris@0.4,0.2
        touche:Fin
        attendre:100
        etat:gris
        capture:gris
        clic:fin
        voir:#fin=1
        clic:x/12
        attendre:100
        etat:fini
        fermer
    """, [explorateur(d), explorateur(d, "gris", x=460, w=420, dimmed=True), explorateur(d, "bas", "autre", y=300, h=30)])
    vu = lambda nom, ident="x": p.etat(nom)["files"][ident]  # noqa: E731
    assert vu("glisse")["scroll"] > 90 and vu("leve")["chosen"] is None and vu("leve")["at"] == "" and vu("leve")["scroll"] == vu("glisse")["scroll"]
    assert vu("touche")["chosen"] == vu("touche")["rows"][10][0] and p.reglages[0] == f'fichier = "{d}/{vu("touche")["rows"][10][0]}"'
    # Il montre la même valeur que l'autre ; ce qu'on y fait n'arrive pas.
    assert (vu("gris", "gris")["chosen"], vu("gris", "gris")["scroll"] > 0) == (vu("touche")["chosen"], True) and vu("gris")["at"] == vu("touche")["at"]
    assert vu("fini")["chosen"] == vu("touche")["chosen"] and len([r for r in p.reglages if r.startswith("fichier")]) == 1
    assert "bas" in p.etat("fini")["files"]


# --- le petit dossier d'un champ ------------------------------------------------------------------------------------------------

@pytest.fixture
def zenity(tmp_path):
    """Un faux zenity, la boîte des fichiers que SDL ouvre ici : il écrit ce qu'on lui demande (demande.0, demande.1…) et répond par
    reponse.0, reponse.1… ; sans réponse, on l'a refermé. « attend » : il reste ouvert jusqu'à ce que le fichier « fini » soit là."""
    d = tmp_path / "zenity"
    d.mkdir()
    (d / "zenity").write_text(f"""#!/bin/sh
[ "$1" = --version ] && {{ echo 4.0.1; exit 0; }}
cd '{d}'
n=0; while [ -e demande.$n ]; do n=$((n + 1)); done
for a in "$@"; do printf '%s\\n' "$a"; done > demande.$n
if [ -e attend ]; then k=0; while [ ! -e fini ] && [ $k -lt 600 ]; do sleep 0.05; k=$((k + 1)); done; fi
[ -s reponse.$n ] || exit 1
cat reponse.$n
""")
    os.chmod(d / "zenity", 0o755)
    demandes = lambda: [(d / f"demande.{k}").read_text(encoding="utf-8").splitlines() for k in range(len(list(d.glob("demande.*"))))]  # noqa: E731
    yield types.SimpleNamespace(dossier=d, env={"PATH": f"{d}:{os.environ['PATH']}", "SDL_FILE_DIALOG_DRIVER": "zenity"}, demandes=demandes)
    (d / "fini").touch()


def dite(demande):
    """Ce qu'une demande dit à zenity, sans l'ordre de ses options ni la fenêtre qu'il doit suivre."""
    out, k = {}, 0
    while k < len(demande):
        nom, egal, valeur = demande[k].partition("=")
        if not egal and k + 1 < len(demande) and not demande[k + 1].startswith("--"):
            k += 1
            valeur = demande[k]
        out.setdefault(nom, []).append(valeur)
        k += 1
    for nom in ("--file-selection", "--separator", "--modal", "--attach", ""):
        out.pop(nom, None)
    return out


CHAMPS = [("lire", {}), ("ecrire", {}), ("lister", {}), ("nommer", {}), ("libre", {}), ("fichier", {"browse": "open", "files": "Mesures|*.csv;*.txt|Images|*.p?g"}), ("autre", {"browse": "folder"})]


@a_l_ecran
def test_quels_champs_ont_un_petit_dossier(jeu):
    """Un texte que le diagramme donne à un bloc de fichiers a son petit dossier, sans qu'on le demande ; « Parcourir » en donne un à un
    autre, dit autre chose que le bloc, ou l'ôte. Un champ de plusieurs lignes, un indicateur, un nombre n'en ont pas. Sa bulle dit ce
    qu'on y choisit ; il reste collé au champ, de sa hauteur."""
    elements = [{"id": nom, "kind": "text", "var": nom, "x": 10, "y": 10 + 40 * k, "w": 300, "hideLabel": True, **plus} for k, (nom, plus) in enumerate(CHAMPS)]
    elements += [{"id": "sans", "kind": "text", "var": "lire", "x": 330, "y": 10, "w": 300, "hideLabel": True, "browse": "none"}, {"id": "pave", "kind": "text", "var": "lire", "x": 330, "y": 50, "w": 300, "h": 80, "hideLabel": True, "lines": 3},
                 {"id": "lu", "kind": "text", "var": "lu_lire", "x": 330, "y": 140, "w": 300, "hideLabel": True, "browse": "open"}, {"id": "haut", "kind": "text", "var": "ecrire", "x": 330, "y": 180, "w": 300, "h": 60, "hideLabel": True, "browse": "folder"}]
    bulles = ["lire", "ecrire", "lister", "nommer", "fichier", "autre", "haut"]
    p = jeu("attendre:200\netat:vu\n" + "\n".join(f"survol:{nom}/parcourir\nattendre:700\netat:{nom}\nsurvol:#fenetre@0.99,0.5\nattendre:100" for nom in bulles) + "\nfermer", elements)
    vu = p.etat("vu")
    assert sorted(z[:-len("/parcourir")] for z in vu["zones"] if z.endswith("/parcourir")) == ["autre", "ecrire", "fichier", "haut", "lire", "lister", "nommer"]
    [page] = de_la_page("(sortes) => sortes.map((s) => WISH_TIPS[s])", [["open", "save", "folder", "any", "open", "folder", "folder"]])
    assert [p.etat(nom)["said"]["#bulle"] for nom in bulles] == page
    x0, y0, x1, y1 = vu["zones"]["lire/parcourir"]
    assert (x1, x1 - x0) == (310, 28) and vu["zones"]["lire"][0] == 10 and abs(vu["zones"]["lire"][2] - 284) <= 1 and (vu["zones"]["haut/parcourir"][3] - vu["zones"]["haut/parcourir"][1]) == 60


@a_l_ecran
def test_ce_que_dit_la_page_du_petit_dossier():
    """Le titre de la boîte et la bulle du petit dossier : les mêmes mots que la page (web/js/files.js)."""
    dits = re.findall(r'\{"(\w+)", "([^"]+)", "([^"]+)"\},', open(BUREAU, encoding="utf-8").read().split("const Choice kChoices[] = {")[1].split("};")[0])
    [page] = de_la_page("() => Object.keys(WISH_TITLES).map((k) => [k, WISH_TITLES[k], WISH_TIPS[k]])", [0])
    assert [list(x) for x in dits] == page and len(page) == 4


@a_l_ecran
def test_la_boite_des_fichiers(jeu, zenity, tmp_path):
    """Le petit dossier ouvre la boîte du système, à la souris ou par Entrée et Espace : son titre, le fichier que le champ a déjà —
    relatif, il part du dossier du programme —, les sortes de fichiers du réglage, à défaut celles du bloc. Ce qu'on y choisit est la
    valeur du champ, comme si on l'y avait tapé ; refermée, elle n'y change rien."""
    d = dossier(tmp_path)
    for k, choisi in enumerate([f"{d}/été.txt", f"{d}/neuf.csv", f"{d}/archives", None, f"{d}/essai 1.csv"]):
        if choisi:
            (zenity.dossier / f"reponse.{k}").write_text(choisi + "\n", encoding="utf-8")
    p = jeu(f"""
        clic:lire/parcourir
        voir:lire={d}/été.txt
        voir:lu_lire={d}/été.txt
        clic:ecrire
        taper:mesures/a.csv
        touche:Tab
        touche:Entrée
        voir:lu_ecrire={d}/neuf.csv
        clic:autre
        touche:Tab
        touche:Espace
        voir:lu_autre={d}/archives
        clic:lire/parcourir
        attendre:500
        voir:lu_lire={d}/été.txt
        clic:fichier/parcourir
        voir:lu_fichier={d}/essai 1.csv
        attendre:100
        etat:vu
        fermer
    """, [{"id": nom, "kind": "text", "var": nom, "x": 10, "y": 10 + 40 * k, "w": 300, "hideLabel": True, **plus} for k, (nom, plus) in enumerate(CHAMPS)], env=zenity.env)
    # Une sorte dont les motifs ne sont pas de simples extensions prend tous les fichiers : SDL n'en sait pas plus.
    ici, tous, texte = p.dossier, "Tous les fichiers | *.*", "Fichiers texte | *.[tT][xX][tT] *.[cC][sS][vV] *.[tT][sS][vV] *.[lL][oO][gG] *.[dD][aA][tT]"
    demandes = [dite(x) for x in zenity.demandes()]
    assert demandes == [
        {"--title": ["Choisir un fichier"], "--filename": [ici + "/"], "--file-filter": [texte, tous]},
        {"--title": ["Choisir un fichier à écrire"], "--filename": [ici + "/mesures/a.csv"], "--file-filter": [texte, tous], "--save": [""], "--confirm-overwrite": [""]},
        {"--title": ["Choisir un dossier"], "--filename": [ici + "/"], "--directory": [""]},
        {"--title": ["Choisir un fichier"], "--filename": [f"{d}/été.txt"], "--file-filter": [texte, tous]},
        {"--title": ["Choisir un fichier"], "--filename": [ici + "/"], "--file-filter": ["Mesures | *.[cC][sS][vV] *.[tT][xX][tT]", "Images | *.*", tous]},
    ], demandes
    assert [x for x in p.reglages if x.startswith("à lire")] == [f'à lire = "{d}/été.txt"'] and p.etat("vu")["said"].get("#etat", "") == ""


@a_l_ecran
def test_la_boite_reste_ouverte_ou_ne_s_ouvre_pas(jeu, zenity):
    """Une boîte à la fois : tant qu'elle est ouverte, un autre petit dossier n'en ouvre pas une seconde, et l'IHM continue de vivre.
    Le programme finit sans l'attendre ; ce qu'on y choisit alors ne va nulle part. Un système qui n'en a pas le dit en bas de la fenêtre,
    et le chemin se tape."""
    champs = [{"id": nom, "kind": "text", "var": nom, "x": 10, "y": 10 + 40 * k, "w": 300, "hideLabel": True} for k, nom in enumerate(("lire", "ecrire"))]
    (zenity.dossier / "attend").touch()
    (zenity.dossier / "reponse.0").write_text("/tmp/tard.txt\n")
    p = jeu("clic:lire/parcourir\nattendre:400\nclic:ecrire/parcourir\nclic:libre\ntaper:vit encore\ntouche:Entrée\nvoir:lu_libre=vit encore\nclic:fin\nvoir:#fin=1\netat:fini\nfermer",
            [*champs, {"id": "libre", "kind": "text", "var": "libre", "x": 10, "y": 100, "w": 300, "hideLabel": True}], env=zenity.env, attend=False)
    assert p.etat("fini")["said"]["lire"] == "" and len(zenity.demandes()) == 1
    assert p.finit().code == 0
    p = jeu(f"clic:lire/parcourir\nvoir:#etat~la boîte des fichiers ne s'ouvre pas\nclic:lire\ntaper:/tmp/a.txt\ntouche:Entrée\nvoir:lu_lire=/tmp/a.txt\nfermer", champs, env={"SDL_FILE_DIALOG_DRIVER": "aucun"})
    assert p.reglages[0] == 'à lire = "/tmp/a.txt"'


@a_l_ecran
def test_dans_d_autres_fenetres(jeu, zenity, tmp_path):
    """L'explorateur et le petit dossier d'un champ vivent de même dans une autre fenêtre de la vue, qu'elle s'affiche dans celle du
    programme ou à part : ce qu'on choisit dans l'un mène les autres. Une seule boîte du système à la fois, pour toutes ; ce qu'on y
    choisit se voit partout, et ce qui l'empêche de s'ouvrir se dit dans la fenêtre où l'on a cliqué. Rouverte, une fenêtre montre
    encore où l'on est."""
    d = dossier(tmp_path)
    champ = lambda nom, y, **ou: {"id": "lire_" + nom, "kind": "text", "var": "lire", "x": 10, "y": y, "w": 300, "hideLabel": True, **ou}  # noqa: E731
    e = [explorateur(d, "x_ici", h=190), champ("ici", 210), {"id": "ouvre", "kind": "goto", "x": 10, "y": 560, "w": 100, "text": "Dedans", "to": "#dedans"},
         {"id": "rouvre", "kind": "goto", "x": 120, "y": 560, "w": 100, "text": "À part", "to": "#apart"},
         {"id": "dedans", "kind": "popup", "parent": "!main", "x": 430, "y": 270, "w": 460, "h": 250}, {**explorateur(d, "x_dedans", h=190), "in": "dedans"}, champ("dedans", 210, **{"in": "dedans"}),
         {"id": "apart", "kind": "popup", "x": 60, "y": 60, "w": 460, "h": 250}, {**explorateur(d, "x_apart", h=190), "in": "apart"}, champ("apart", 210, **{"in": "apart"})]
    (zenity.dossier / "attend").touch()
    (zenity.dossier / "reponse.0").write_text(f"{d}/Zone.txt\n", encoding="utf-8")
    p = jeu(f"""
        clic:ouvre
        clic:rouvre
        voir:#ouvertes=dedans,apart
        voir:x_apart~notes.txt
        voir:x_dedans~notes.txt
        clic:x_apart/3
        voir:lu_fichier={d}/essai 1.csv
        attendre:200
        etat:choisi
        double:x_dedans/1
        attendre:300
        etat:promene
        clic:lire_apart/parcourir
        attendre:400
        clic:lire_ici/parcourir
        clic:lire_dedans/parcourir
        attendre:300
        etat:boite
        voir:lu_lire={d}/Zone.txt
        attendre:100
        etat:fait
        fermer:apart
        voir:#ouvertes=dedans
        clic:rouvre
        voir:#ouvertes=dedans,apart
        attendre:200
        etat:rouvert
        fermer
    """, e, env=zenity.env, attend=False)
    p.etat("boite")
    (zenity.dossier / "fini").touch()
    assert p.finit().code == 0
    tous = ("x_ici", "x_dedans", "x_apart")
    assert [p.etat("choisi")["files"][x]["chosen"] for x in tous] == ["essai 1.csv"] * 3
    assert [p.etat("promene")["files"][x]["folder"] for x in tous] == [str(d), f"{d}/archives", str(d)]
    assert len(zenity.demandes()) == 1 and p.etat("boite")["said"]["lire_ici"] == ""
    fait = p.etat("fait")
    assert [fait["said"]["lire_ici"], fait["said"]["lire_dedans"], fait["apart"]["apart"]["said"]["lire_apart"]] == [f"{d}/Zone.txt"] * 3
    assert (p.etat("rouvert")["files"]["x_apart"]["chosen"], p.etat("rouvert")["files"]["x_apart"]["folder"]) == ("essai 1.csv", str(d))
    p = jeu("clic:rouvre\nvoir:#ouvertes=apart\nclic:lire_apart/parcourir\nvoir:apart>#etat~la boîte des fichiers ne s'ouvre pas\netat:refus\nfermer", e, env={"SDL_FILE_DIALOG_DRIVER": "aucun"})
    assert p.etat("refus")["status"] == "" and p.etat("refus")["apart"]["apart"]["statusError"] is True


@a_l_ecran
def test_un_long_chemin_montre_sa_fin(jeu):
    """Un chemin plus long que son champ montre sa fin, le nom du fichier : deux chemins qui ne diffèrent que par leur début s'y voient
    pareils, deux chemins qui diffèrent par leur fin, non. Un texte sans petit dossier montre son début."""
    champs = [{"id": "a", "kind": "text", "var": "lire", "x": 10, "y": 10}, {"id": "b", "kind": "text", "var": "ecrire", "x": 10, "y": 50}, {"id": "c", "kind": "text", "var": "nommer", "x": 10, "y": 90},
              {"id": "d", "kind": "text", "var": "libre", "x": 10, "y": 130}, {"id": "e", "kind": "text", "var": "autre", "x": 10, "y": 170}]
    chemin = lambda debut, fin: f"/{debut}/un/chemin/bien/trop/long/pour/son/champ/{fin}.csv"  # noqa: E731
    saisies = {"a": chemin("premier", "mesures"), "b": chemin("dernier", "mesures"), "c": chemin("premier", "mesurex"), "d": chemin("premier", "mesures"), "e": chemin("premier", "mesurex")}
    p = jeu("\n".join(f"clic:{k}\ntaper:{v}\ntouche:Entrée" for k, v in saisies.items()) + "\nclic:cible\nsurvol:#fenetre@0.99,0.5\nattendre:200\ncapture:vu\nfermer", [{**e, "w": 260, "hideLabel": True} for e in champs])
    image = p.image("vu")
    dessin = lambda y: [image.pixel(x, py) for py in range(y + 3, y + 25) for x in range(16, 236)]  # noqa: E731
    assert dessin(10) == dessin(50) != dessin(90) and dessin(130) == dessin(170) != dessin(10)


@a_l_ecran
@pytest.mark.parametrize("theme", [0, 1], ids=["clair", "sombre"])
def test_les_couleurs_d_un_explorateur(jeu, tmp_path, theme):
    """Sa barre, à la teinte du type de sa variable, et le trait qui la ferme ; la ligne choisie, celle qu'on survole ; la bande où le
    disque refuse. Un fond et une encre réglés : la barre, la liste et ses lettres les prennent. La vignette d'un dossier est pleine,
    celle d'un fichier non ; le petit dossier d'un champ se voit."""
    d = dossier(tmp_path)
    couleurs = {nom: couleur_css(v)[:3] for nom, v in palettes_de_l_editeur()[theme].items() if re.fullmatch(r"#[0-9a-f]{3,6}", v.strip(), re.I)}
    fond, encre, teinte = couleurs["surface"], couleurs["ink"], couleurs["t-string"]
    p = jeu("voir:x~notes.txt\nvoir:absent~introuvable\nclic:x/4\nsurvol:x/6\nattendre:200\netat:vu\ncapture:vu\nfermer",
            [explorateur(d), explorateur(tmp_path / "parti", "absent", y=300, h=120, above=False), explorateur(d, "regle", x=460, w=420, fill="#203040", ink="#ffe9b0"),
             {"id": "petit", "kind": "text", "var": "lire", "x": 460, "y": 300, "w": 300, "hideLabel": True}], env={"FILAIRE_BUREAU_THEME": "dark"} if theme else {})
    image, zones = p.image("vu"), p.etat("vu")["zones"]
    au = lambda zone, dy=0.5, dx=-6: image.pixel(int(zones[zone][2] + dx), int(zones[zone][1] + (zones[zone][3] - zones[zone][1]) * dy))  # noqa: E731
    barre = image.pixel(int(zones["x"][2]) - 4, int(zones["x"][1]) - 8)
    assert proche(barre, melange(teinte, fond, 0.13), 2), barre
    assert proche(image.pixel(200, int(zones["x"][1]) - 1), teinte, 3), image.pixel(200, int(zones["x"][1]) - 1)
    assert proche(au("x/4"), melange(teinte, fond, 0.24), 2) and proche(au("x/6"), melange(encre, fond, 0.06), 2) and proche(au("x/5"), fond, 1), (au("x/4"), au("x/6"), au("x/5"))
    x0, y0, x1, y1 = zones["absent"]
    assert proche(image.pixel(int(x1) - 6, int(y0) + 8), couleurs["invalid"], 2) and proche(image.pixel(int(x1) - 6, int(y0)), couleurs["err"], 3), (image.pixel(int(x1) - 6, int(y0) + 8), image.pixel(int(x1) - 6, int(y0)))
    assert proche(image.pixel(int(x1) - 6, int(y1) - 6), fond, 1)
    assert any(proche(image.pixel(x, y), couleurs["err-text"], 40) for y in range(int(y0) + 2, int(y0) + 16) for x in range(int(x0) + 4, int(x0) + 90))   # ses mots
    assert proche(au("regle/5"), (0x20, 0x30, 0x40), 1)
    encres = lambda zone, de, a: {image.pixel(x, y) for y in range(int(zones[zone][1]) + 3, int(zones[zone][3]) - 3) for x in range(int(zones[zone][0]) + de, int(zones[zone][0]) + a)}  # noqa: E731
    pleine = melange(couleurs["led-amber"], fond, 0.45)
    assert [any(proche(c, pleine, 12) for c in encres(f"x/{k}", 4, 26)) for k in (0, 3)] == [True, False] and len(encres("petit/parcourir", 4, 24)) > 4
    x0, y0, x1, y1 = zones["regle/5"]
    assert sum(proche(image.pixel(x, y), (0xFF, 0xE9, 0xB0), 24) for y in range(int(y0), int(y1)) for x in range(int(x0) + 28, int(x0) + 120)) > 20


@a_l_ecran
def test_un_grand_dossier_a_une_autre_echelle(jeu, tmp_path):
    """Cinq mille fichiers, sur un écran agrandi une fois et demie : la molette et le clavier vont au bout, où il dit que tous n'y sont
    pas. Un nom trop long pour sa place se lit en entier dans une bulle. Le dossier qu'on ouvre se montre depuis son début."""
    d = tmp_path / "grand"
    d.mkdir()
    long_ = "a " + "très " * 20 + "long.txt"
    for nom in (long_, *(f"f{k}" for k in range(5000))):
        (d / nom).touch()
    p = jeu(f"""
        voir:x~très
        survol:x/0
        attendre:700
        voir:#bulle={long_}
        etat:haut
        molette:10
        etat:molette
        fermer
    """, [explorateur(d, w=400)], env={"FILAIRE_BUREAU_ECHELLE": "1.5"})
    haut, molette = p.etat("haut"), p.etat("molette")
    x0, y0, x1, y1 = haut["zones"]["x/0"]
    assert (y1 - y0, haut["zones"]["x/haut"][2] - haut["zones"]["x/haut"][0]) == (36, 42) and len(haut["files"]["x"]["rows"]) == 500
    assert "tous ses fichiers ne sont pas là" in haut["files"]["x"]["note"] and molette["files"]["x"]["scroll"] > 200
    (d / "autre").mkdir()
    for k in range(100):
        (d / "autre" / f"g{k:02}").touch()
    p = jeu(f"""
        voir:x~très
        touche:Tab
        touche:Fin
        voir:lu_fichier={d}/f4999
        attendre:100
        etat:bout
        touche:Début
        survol:x/0
        molette:10
        attendre:100
        etat:descendu
        touche:Entrée
        voir:x~g99
        etat:entre
        fermer
    """, [explorateur(d, w=400)], env={"FILAIRE_BUREAU_ECHELLE": "1.5"})
    bout, descendu, entre = (p.etat(n)["files"]["x"] for n in ("bout", "descendu", "entre"))
    assert bout["chosen"] == "f4999" and bout["scroll"] > 5000 * 36 - 450
    assert descendu["scroll"] > 200 and (entre["folder"], entre["scroll"]) == (f"{d}/autre", 0)
