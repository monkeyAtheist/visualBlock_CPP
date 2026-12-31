"""Un afficheur 7 segments, une horloge et un afficheur d'image dans la fenêtre de bureau d'une vue (après la 0.62), qui les
dessine comme la page d'une vue web : mêmes mesures, mêmes couleurs. Un programme compilé une fois, joué sur un écran
virtuel par le pilote de la fenêtre (tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit ce qu'il faut pour
cela). Son diagramme recopie chaque nombre qu'on règle dans un indicateur, et dessine les images qu'on lui demande.

Les chiffres : les segments qu'allume chaque case, comparés un à un à ce que calcule la page (web/js/shapes.js, joué par
Node) ; où ils se dessinent, ceux qui sont éteints, l'unité. L'horloge : ses aiguilles, son heure et sa date écrites,
comparées de même, dans plusieurs fuseaux ; sans variable, l'heure du poste, qui avance pendant que rien d'autre ne bouge.
L'image : entière, remplissant son cadre, étirée, à sa taille ; agrandie, fondue ou nette ; ce qu'on voit au travers ;
celle qui change à chaque tour ; celle qu'on n'a pas.

Dans la page d'un programme et dans l'éditeur : tests/test_ui_indicateurs.py, qui prend ici son diagramme.

    python3 -m pytest tests/test_vue_bureau_indicateurs.py
"""
import json
import math
import os
import re
import subprocess
import time
import types

import pytest

from harness import ROOT
from test_core import node, wire
from test_face_avant import projet
from test_variables import const, rd, var, wr
from test_vue_bureau import (  # noqa: F401 (ecran, poste : l'écran virtuel et le cache du poste, pris par leur nom)
    a_l_ecran, compte, construit, couleur_css, ecran, grisee, joue, melange, palettes_de_l_editeur, poste, proche,
)
from test_vue_web import verifie, vue, vue_json

# Les images que le diagramme dessine, selon le motif demandé : 1, quatre quartiers de couleur ; 2, une petite image d'un
# pixel par couleur ; 3, des coins qu'on voit au travers, à moitié ou tout à fait ; 4, les quatre quartiers en très grand ;
# 5, les mêmes, debout ; tout autre motif, l'image vide. Et le film : une couleur unie, une autre à chaque tour.
DESSINS = """static flrt::Image gardee;
static int32_t pour = -1;
const auto peint = [](int32_t l, int32_t h, auto couleur) {
    fl::img::Raster r;
    r.width = l;
    r.height = h;
    r.rgba.reserve(static_cast<std::size_t>(l) * static_cast<std::size_t>(h) * 4);
    for (int32_t y = 0; y < h; ++y)
        for (int32_t x = 0; x < l; ++x) {
            const std::uint32_t c = couleur(x, y);
            for (const int d : {16, 8, 0, 24}) r.rgba.push_back(static_cast<std::uint8_t>((c >> d) & 255u));
        }
    return flrt::Image(std::move(r));
};
const auto quartiers = [&peint](int32_t l, int32_t h) {
    return peint(l, h, [l, h](int32_t x, int32_t y) { return x < l / 2 ? (y < h / 2 ? 0xFFE63946u : 0xFF457BFFu) : (y < h / 2 ? 0xFF2A9D8Fu : 0xFFF4A261u); });
};
if (motif != pour) {
    pour = motif;
    if (motif == 1) gardee = quartiers(120, 80);
    else if (motif == 2) gardee = peint(4, 2, [](int32_t x, int32_t y) { return (x + y) % 2 == 0 ? 0xFFE63946u : 0xFF457BFFu; });
    else if (motif == 3) gardee = peint(80, 80, [](int32_t x, int32_t y) { return x < 40 ? (y < 40 ? 0x00FFFFFFu : 0x80000000u) : 0xFF2A9D8Fu; });
    else if (motif == 4) gardee = quartiers(2400, 1600);
    else if (motif == 5) gardee = quartiers(80, 120);
    else gardee = flrt::Image();
}
photo = gardee;
film = peint(40, 30, [tour](int32_t, int32_t) { return 0xFF000000u | (static_cast<std::uint32_t>(tour) * 7u % 200u << 16) | 0x4060u; });
"""
ROUGE, VERT, BLEU, ORANGE = (0xE6, 0x39, 0x46), (0x2A, 0x9D, 0x8F), (0x45, 0x7B, 0xFF), (0xF4, 0xA2, 0x61)
NOMBRES = [("nombre", "f64"), ("entier", "i64"), ("octet", "u8"), ("instant", "f64"), ("motif", "i32")]


def diagramme():
    """Une boucle de dix millisecondes par tour, jusqu'à « arrêter » : chaque nombre qu'on règle (« nombre ») se recopie
    dans un indicateur (« nombre lu ») ; « photo » et « film » portent des images ; « tours » les compte."""
    dedans, fils, variables = [], [], [var("arreter", "arrêter", "bool", "in", False), var("tours", "tours", "i32", "out", 0),
                                       var("photo", "photo", "image", "out"), var("film", "film", "image", "out")]
    for k, (nom, sorte) in enumerate(NOMBRES):
        dedans += [rd("r" + nom, nom, 40, 40 + 60 * k), wr("w" + nom, "lu_" + nom, 300, 40 + 60 * k)]
        fils.append(wire(k + 1, ("r" + nom, "out"), ("w" + nom, "in")))
        variables += [var(nom, nom, sorte, "in", 0), var("lu_" + nom, nom + " lu", sorte, "out", 0)]
    dedans += [rd("ra", "arreter", 40, 400), const("c10", "i32", 10, 40, 460), node("at", "time.wait", 200, 460), wr("wt", "tours", 300, 520),
               {**node("D", "code", 200, 600, title="Dessins", text=DESSINS, inputs=[{"id": "motif", "name": "motif", "type": "i32"}, {"id": "tour", "name": "tour", "type": "i32"}],
                       outputs=[{"id": "photo", "name": "photo", "type": "image"}, {"id": "film", "name": "film", "type": "image"}]), "w": 420, "h": 500},
               wr("wp", "photo", 700, 620), wr("wf", "film", 700, 680)]
    fils += [wire(20, ("ra", "out"), ("L", "stop")), wire(21, ("c10", "out"), ("at", "ms")), wire(22, ("L", "i"), ("wt", "in")), wire(23, ("rmotif", "out"), ("D", "motif")),
             wire(24, ("L", "i"), ("D", "tour")), wire(25, ("D", "photo"), ("wp", "in")), wire(26, ("D", "film"), ("wf", "in"))]
    return [{"id": "L", "type": "while", "x": 40, "y": 40, "w": 1000, "h": 1200, "tunnels": [], "frames": [{"nodes": dedans, "wires": fils}]}], [], variables


# De quoi régler le programme, en bas de sa fenêtre : un champ par nombre.
REGLAGES = [{"id": nom, "kind": "field", "var": nom, "x": 10 + 130 * k, "y": 590, "w": 120} for k, (nom, _) in enumerate(NOMBRES)] + [
    {"id": "fin", "kind": "button", "var": "arreter", "x": 780, "y": 600, "w": 100, "text": "Arrêter"}]
D_OFFICE = [{"id": "chiffres", "kind": "seven", "var": "lu_nombre", "x": 20, "y": 20}, {"id": "heure", "kind": "clock", "x": 220, "y": 20, "hideLabel": True},
            {"id": "image", "kind": "picture", "var": "photo", "x": 400, "y": 20}]


def programme_des_indicateurs(racine, nom, genre, elements=()):
    """Le projet du programme de ces essais ; genre : « web », la page d'une fenêtre d'Edge, ou « desktop »."""
    return vue(projet(str(racine), {"Main": diagramme()}, nom=nom),
               {"format": 12, "window": {"title": nom, "w": 900, "h": 660, "stop": "arrêter", "kind": genre}, "items": [*(elements or D_OFFICE), *REGLAGES]}, {})


@pytest.fixture(scope="module")
def indicateurs(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Indicateurs », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = programme_des_indicateurs(tmp_path_factory.mktemp("indicateurs"), "Indicateurs", "desktop")
    assert verifie(d) == (0, [], [])
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@pytest.fixture
def jeu(indicateurs, ecran, tmp_path):  # noqa: F811
    """Joue un scénario dans la fenêtre d'« Indicateurs », où sont ces éléments. Une ligne « regle:nombre=12 » du scénario
    écrit ce nombre dans son champ, et attend que le diagramme l'ait recopié."""
    passes = []

    def jouer(scenario, elements, *args, env=None, vue_=None, **options):
        etapes = []
        for ligne in scenario.strip().splitlines():
            m = re.fullmatch(r"regle:(\w+)=(\S+)", ligne.strip())
            etapes += [f"clic:{m.group(1)}", "touche:Ctrl+A", f"taper:{m.group(2)}", "touche:Entrée", f"voir:temoin_{m.group(1)}={m.group(2)}"] if m else [ligne.strip()]
        temoins = [{"id": "temoin_" + nom, "kind": "field", "var": "lu_" + nom, "x": 10 + 130 * k, "y": 640, "w": 120, "hideLabel": True} for k, (nom, _) in enumerate(NOMBRES)]
        dossier = tmp_path / str(len(passes))
        modele = {**json.loads(json.dumps(indicateurs.vue)), "h": 700, "items": [*elements, *REGLAGES, *temoins], **(vue_ or {})}
        p = joue(ecran, dossier, indicateurs.exe, "\n".join(etapes), *args, env=env, vue=modele, **options)
        assert p.code == 0, p.erreurs
        passes.append(p)
        return p
    return jouer


def de_la_page(corps, cas, fuseau="UTC"):
    """Ce que la page calcule (web/js/shapes.js, joué par Node) : « corps », une fonction de JavaScript, pour chacun des cas."""
    script = f"""import {{ cellsOf, cellsWidth, clockOf, clockFrame }} from './web/js/shapes.js';
        const dit = (cells) => cells.map((c) => (c.colon ? ':' : (c.lit || '_') + (c.dot ? '.' : ''))).join(' ');
        process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map({corps})));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cas)], cwd=ROOT, env=dict(os.environ, TZ=fuseau), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# --- les chiffres à sept segments ------------------------------------------------------------------------------------------

# Des nombres, et ce que leur afficheur règle : (la variable, ce qu'on y écrit, des réglages).
CHIFFRES = [
    ("nombre", "1234.5", {}), ("nombre", "-0.75", {}), ("nombre", "-0.75", {"digits": 3}), ("nombre", "9876.54321", {"digits": 2, "places": 8}), ("nombre", "9876.54321", {"digits": 2, "places": 4}),
    ("nombre", "1e+300", {}), ("nombre", "1.5e-7", {}), ("nombre", "1.5e-7", {"places": 7}), ("nombre", "nan", {}), ("nombre", "nan", {"places": 5, "zeros": True}), ("nombre", "0", {"places": 1}),
    ("entier", "-42", {"places": 6, "zeros": True}), ("entier", "-42", {"places": 6}), ("entier", "-42", {"places": 2}), ("entier", "42", {"places": 3, "zeros": True}),
    ("entier", "9007199254740993", {"places": 16}), ("entier", "-255", {"base": "hex"}), ("entier", "42", {"places": 17}), ("entier", "42", {"places": -3}), ("entier", "42", {"places": "4"}),
    ("octet", "200", {"base": "hex"}), ("octet", "200", {"base": "hex", "places": 4, "zeros": True}), ("octet", "200", {"base": "bin"}), ("octet", "9", {"places": 2.5}), ("octet", "9", {"places": 1.4}), ("octet", "9", {"places": 12}),
]


@a_l_ecran
def test_les_segments_sont_ceux_de_la_page(jeu):
    """Les segments qu'allume un afficheur, case par case : ceux que calcule la page (cellsOf, web/js/shapes.js), pour le
    même texte et les mêmes réglages — un nombre à virgule, négatif, une puissance de dix, un entier plus grand que ce
    qu'un flottant sait compter, l'hexadécimal, le binaire ; des cases en trop, éteintes ou à zéro ; un nombre qui n'y
    tient pas, ou qui n'en est pas un : des tirets. Le texte, lui, est celui d'un champ, que les autres essais tiennent."""
    vus = {}
    # Une passe par variable : chaque valeur s'écrit à son tour, et se lit sur tous les afficheurs de cette variable. NaN ne se
    # tape pas : le programme le reçoit en partant.
    for variable in ("nombre", "entier", "octet"):
        siens = [(k, t, r) for k, (v, t, r) in enumerate(CHIFFRES) if v == variable]
        elements = [{"id": f"c{k}", "kind": "seven", "var": "lu_" + variable, "x": 10 + 220 * (n % 4), "y": 10 + 80 * (n // 4), "w": 210, "h": 70, **r} for n, (k, _, r) in enumerate(siens)]
        valeurs = [t for t in dict.fromkeys(t for _, t, _ in siens) if t != "nan"]
        p = jeu("voir:temoin_nombre=NaN\nattendre:120\netat:nan\n" + "\n".join(f"regle:{variable}={t}\nattendre:120\netat:v{n}" for n, t in enumerate(valeurs)) + "\nfermer", elements, "--nombre=nan")
        for k, t, _ in siens:
            etat = p.etat("nan" if t == "nan" else f"v{valeurs.index(t)}")
            vus[k] = (etat["said"][f"c{k}"], etat["shapes"][f"c{k}"]["cells"])
    page = de_la_page("({ texte, places, zeros }) => dit(cellsOf(texte, Math.round(Number(places)) || 0, zeros === true))",
                      [{"texte": vus[k][0], "places": r.get("places"), "zeros": r.get("zeros")} for k, (_, _, r) in enumerate(CHIFFRES)])
    assert [vus[k][1] for k in range(len(CHIFFRES))] == page
    # Ce qu'on en sait d'avance, pour quelques-uns : la page ne s'est pas trompée de question.
    assert vus[0] == ("1234.5", "bc abdeg abcdg bcfg. acdfg") and vus[4][1] == "g g g g" and vus[8][1] == "g g g" and vus[11][1] == "g abcdef abcdef abcdef bcfg abdeg"
    assert vus[20] == ("0xC8", "adef abcdefg") and vus[21][1] == "abcdef abcdef adef abcdefg" and vus[22][1] == "bc bc abcdef abcdef bc abcdef abcdef abcdef"


def dessin_des_cases(cas):
    """Où tombe le milieu de chaque segment et de chaque point d'un afficheur, dans les mesures de son dessin, et s'il est
    allumé ; et la largeur du dessin (web/js/shapes.js, joué par Node, comme elements.js s'en sert)."""
    script = """import { SEGMENTS, CELL, cellsOf, cellsWidth } from './web/js/shapes.js';
        const milieu = (coins, k) => coins.reduce((t, c) => t + c[k], 0) / coins.length;
        process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(([texte, places, zeros]) => {
          const cells = cellsOf(texte, places, zeros);
          const points = [];
          let x = CELL.high * CELL.lean;
          const pose = ([px, py], on) => points.push([x + px - CELL.lean * py, py, on]);
          for (const c of cells) {
            if (c.colon) for (const p of CELL.colons) pose(p, true);
            else {
              for (const [nom, coins] of Object.entries(SEGMENTS)) pose([milieu(coins, 0), milieu(coins, 1)], c.lit.includes(nom));
              pose(CELL.dot, c.dot);
            }
            x += c.colon ? CELL.colon : CELL.step;
          }
          return { large: cellsWidth(cells), points };
        })));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cas)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def dans_l_ecran(e, large, haut=18):
    """Le dessin d'un afficheur 7 segments sans libellé, posé dans sa boîte : ses marges — un pixel de trait et neuf sur les
    côtés, six en haut et en bas —, puis le dessin en entier, au milieu. Rend son coin et ce qu'y vaut une de ses mesures."""
    l, h = e["w"] - 20, e["h"] - 14
    u = min(l / large, h / haut)
    return e["x"] + 10 + (l - large * u) / 2, e["y"] + 7 + (h - haut * u) / 2, u


def etendue(image, zone, couleur, ecart=60):
    """Le rectangle qu'occupent, dans une zone [x, y, w, h], les points à peu près de cette couleur : ses quatre bords."""
    x0, y0, w, h = zone
    vus = [(x, y) for y in range(y0, y0 + h) for x in range(x0, x0 + w) if proche(image.pixel(x, y), couleur, ecart)]
    assert vus, couleur
    return min(x for x, _ in vus), min(y for _, y in vus), max(x for x, _ in vus) + 1, max(y for _, y in vus) + 1


@a_l_ecran
@pytest.mark.parametrize("theme", [0, 1], ids=["clair", "sombre"])
def test_ou_se_dessinent_les_segments(jeu, theme):
    """Chaque segment tombe où la page le met, à la couleur du type de la variable ou à celle qu'on règle ; un segment éteint
    se devine, à sept pour cent de l'encre, ou ne se voit pas ; un fond réglé porte une encre qui s'y lit."""
    couleurs = {nom: couleur_css(v)[:3] for nom, v in palettes_de_l_editeur()[theme].items() if re.fullmatch(r"#[0-9a-f]{3,6}", v.strip(), re.I)}
    a = {"id": "a", "kind": "seven", "var": "lu_nombre", "x": 10, "y": 10, "w": 420, "h": 110, "hideLabel": True, "digits": 2, "places": 7}
    b = {**a, "id": "b", "y": 140, "ghost": False, "color": "#c00000"}
    c = {**a, "id": "c", "y": 270, "zeros": True, "fill": "#101418", "color": "amber"}
    p = jeu("regle:nombre=-12.5\nattendre:150\ncapture:vu\nfermer", [a, b, c], env={"FILAIRE_BUREAU_THEME": "dark"} if theme else {})
    image = p.image("vu")
    [plein, zeros] = dessin_des_cases([["-12.50", 7, False], ["-12.50", 7, True]])
    for e, dessin, allume, fond, eteint in (
        (a, plein, couleurs["t-f64"], couleurs["surface"], melange(couleurs["ink"], couleurs["surface"], 0.07)),
        (b, plein, (0xC0, 0, 0), couleurs["surface"], couleurs["surface"]),
        (c, zeros, couleurs["led-amber"], (0x10, 0x14, 0x18), None),
    ):
        x, y, u = dans_l_ecran(e, dessin["large"])
        assert u > 4.5
        faux = []
        for px, py, on in dessin["points"]:
            vu = image.pixel(int(x + px * u), int(y + py * u))
            voulu = allume if on else eteint
            if voulu is None:                       # éteint, sur un fond sombre : un peu plus clair que lui
                if not (sum(fond) < sum(vu) < sum(fond) + 90):
                    faux.append((round(px, 1), py, on, vu))
            elif not proche(vu, voulu, 2):
                faux.append((round(px, 1), py, on, vu, voulu))
        assert faux == [], e["id"]
        assert proche(image.pixel(e["x"] + 5, e["y"] + 5), fond, 1)
    # D'un bord à l'autre de son cadre, à ses marges près : du tiret de la première case au coin du dernier zéro.
    x, y, u = dans_l_ecran(c, zeros["large"])
    gauche, _, droite, _ = etendue(image, (c["x"] + 3, c["y"] + 3, c["w"] - 6, c["h"] - 6), couleurs["led-amber"])   # sans son trait, de cette teinte
    assert abs(gauche - (x + 3.19 * u)) < 1.6 and abs(droite - (x + 79.34 * u)) < 1.6, (gauche, droite, x, u)


@a_l_ecran
def test_la_place_d_un_afficheur_et_son_unite(jeu):
    """Sans hauteur réglée, un afficheur a 54 pixels de haut sous son libellé ; à droite de ses chiffres, son unité, et ce
    qu'il dit la porte. Une hauteur réglée est celle de son dessin."""
    p = jeu("regle:nombre=12\nattendre:100\netat:vu\ncapture:vu\nfermer", [
        {"id": "nu", "kind": "seven", "var": "lu_nombre", "x": 10, "y": 10}, {"id": "volts", "kind": "seven", "var": "lu_nombre", "x": 200, "y": 10, "unit": "V", "digits": 1},
        {"id": "haut", "kind": "seven", "var": "lu_nombre", "x": 400, "y": 10, "w": 300, "h": 200}])
    e = p.etat("vu")
    assert [round(v, 1) for v in e["items"]["nu"]["rect"]] == [10, 10, 180, 73.8] and e["items"]["haut"]["rect"] == [400, 10, 300, 200]
    assert e["said"]["nu"] == "12" and e["said"]["volts"] == "12.0 V"
    # L'unité s'écrit à droite des chiffres, dans l'encre pâle d'un libellé.
    ardoise = {nom: couleur_css(v)[:3] for nom, v in palettes_de_l_editeur()[0].items() if nom == "slate"}["slate"]
    large = dessin_des_cases([["12.0", 0, False]])[0]["large"]
    boite = {"x": 200, "y": 29.8, "w": 180, "h": 54}
    avec = large + 1.2 + 6.6 * 0.62
    x, y, u = dans_l_ecran(boite, avec)
    droite = [int(x + (large + 0.6) * u), int(y + 10 * u), int(5 * u), int(8 * u)]
    assert compte(p.image("vu"), droite, ardoise, 60) > 8 and compte(p.image("vu"), [210, 40, int(x + large * u) - 212, 34], ardoise, 25) == 0


# --- l'horloge --------------------------------------------------------------------------------------------------------------

# Des instants, en secondes depuis 1970 : un jour quelconque et sa fraction de seconde ; le passage à l'heure d'été, puis à
# l'heure d'hiver ; un premier du mois ; une année bissextile ; minuit, midi ; avant 1970 ; l'an 5138 ; ce qui n'en est pas un.
INSTANTS = ["1798641015", "1798641015.75", "1806195599", "1806195600", "1824944399", "1824944400", "1817078400", "951782400", "951825600", "-86399.5", "100000000000", "0", "1000000000000000"]


@a_l_ecran
@pytest.mark.parametrize("fuseau", ["UTC", "Europe/Paris", "America/Sao_Paulo"])
def test_l_heure_est_celle_de_la_page(jeu, fuseau):
    """L'angle de chaque aiguille, l'heure et la date écrites : ce que calcule la page (clockOf, web/js/shapes.js) dans le même
    fuseau, pour treize instants ; sans les secondes, l'heure écrite s'arrête aux minutes. Ce qui n'est pas un instant —
    zéro, ce que vaut une variable que rien n'a encore écrite, NaN, un nombre hors du calendrier — ne montre pas d'heure."""
    p = jeu("\n".join(f"regle:instant={t}\nattendre:80\netat:v{k}" for k, t in enumerate(INSTANTS)) + "\nfermer", [
        {"id": "aiguilles", "kind": "clock", "var": "lu_instant", "x": 10, "y": 10}, {"id": "ecrite", "kind": "clock", "var": "lu_instant", "x": 200, "y": 10, "dial": "digits", "seconds": False, "date": True},
        {"id": "segments", "kind": "clock", "var": "lu_instant", "x": 400, "y": 10, "dial": "seven"}], env={"TZ": fuseau})
    page = de_la_page("""(t) => { const [long, court] = [clockOf(Number(t), true), clockOf(Number(t), false)];
        return long ? { hands: [long.hour, long.minute, long.second], dit: `${long.date}, ${long.time}`, court: `${court.date}, ${court.time}`, cells: dit(cellsOf(long.time)) }
          : { hands: null, dit: 'pas d\\'heure', court: 'pas d\\'heure', cells: dit(cellsOf('--:--:--')) }; }""", INSTANTS, fuseau)
    for k, attendu in enumerate(page):
        e = p.etat(f"v{k}")
        mains = e["shapes"]["aiguilles"]["hands"]
        assert (mains is None) == (attendu["hands"] is None) and all(abs(a - b) < 1e-6 for a, b in zip(mains or [], attendu["hands"] or [])), (INSTANTS[k], mains, attendu["hands"])
        assert [e["said"][n] for n in ("aiguilles", "ecrite", "segments")] == [attendu["dit"], attendu["court"], attendu["dit"]], INSTANTS[k]
        assert e["shapes"]["segments"]["cells"] == attendu["cells"], INSTANTS[k]
    assert [a["hands"] is None for a in page] == [False] * 11 + [True] * 2
    if fuseau == "Europe/Paris":
        assert page[0]["dit"] == "mercredi 30 décembre 2026, 15:30:15" and page[2]["dit"].endswith("01:59:59") and page[3]["dit"].endswith("03:00:00") and " 1er août 2027" in page[6]["dit"]


def point_du_cadran(e, degres, rayon, haut=100):
    """Le pixel où tombe, sur le cadran d'une horloge sans libellé, le point à cet angle (0 vers le haut, dans le sens des
    aiguilles) et à cette distance du centre, comptée dans les mesures de son dessin : cent de large, cent dix avec la date."""
    u = min(e["w"] / 100, e["h"] / haut)
    x, y = e["x"] + (e["w"] - 100 * u) / 2 + 50 * u, e["y"] + (e["h"] - haut * u) / 2 + 50 * u
    a = math.radians(degres)
    return int(x + rayon * u * math.sin(a)), int(y - rayon * u * math.cos(a))


@a_l_ecran
@pytest.mark.parametrize("theme", [0, 1], ids=["clair", "sombre"])
def test_le_cadran_d_une_horloge(jeu, theme):
    """Un cercle, un trait par heure, plus long toutes les trois heures, trois aiguilles, celle des secondes en rouge ou à la
    couleur qu'on règle ; avec les chiffres, les traits se retirent vers le bord ; sans les secondes, deux aiguilles ; sans
    heure, aucune."""
    couleurs = {nom: couleur_css(v)[:3] for nom, v in palettes_de_l_editeur()[theme].items() if re.fullmatch(r"#[0-9a-f]{3,6}", v.strip(), re.I)}
    encre, fond, rouge = couleurs["ink"], couleurs["surface"], couleurs["err"]
    a = {"id": "a", "kind": "clock", "var": "lu_instant", "x": 10, "y": 10, "w": 260, "h": 260, "hideLabel": True}
    b = {**a, "id": "b", "x": 290, "numerals": True, "date": True, "color": "#00a0c0", "h": 286}
    c = {**a, "id": "c", "x": 570, "seconds": False}
    p = jeu("attendre:200\ncapture:sans\nregle:instant=1798641015\nattendre:150\ncapture:vu\nfermer", [a, b, c],
            env={"TZ": "UTC", **({"FILAIRE_BUREAU_THEME": "dark"} if theme else {})})
    sans, vu = p.image("sans"), p.image("vu")                     # 14:30:15 : 75°, 181,5° et 90°
    couleur = lambda image, e, degres, rayon, **k: image.pixel(*point_du_cadran(e, degres, rayon, **k))  # noqa: E731
    for e, voulus in ((a, [(75, 18, encre), (181.5, 30, encre), (90, 33, rouge), (0, 0, rouge), (45, 25, fond), (0, 38, encre), (30, 40, encre), (30, 35, fond), (15, 47, encre),
                          (75, 28, fond), (0, 35, encre), (270, 35, encre), (0, 31, fond)]),
                      (c, [(75, 18, encre), (181.5, 30, encre), (90, 30, fond), (180, 38, encre)])):
        for degres, rayon, voulu in voulus:
            assert proche(couleur(vu, e, degres, rayon), voulu, 3), (e["id"], degres, rayon, couleur(vu, e, degres, rayon), voulu)
        assert proche(couleur(sans, e, 75, 18), fond, 3) and proche(couleur(sans, e, 0, 0), fond, 3) and proche(couleur(sans, e, 0, 38), encre, 3)
    for degres, rayon, voulu in ((90, 30, (0, 0xA0, 0xC0)), (0, 42, encre), (0, 38, fond), (30, 42, encre), (30, 38, fond), (75, 18, encre)):
        assert proche(couleur(vu, b, degres, rayon, haut=110), voulu, 3), (degres, rayon, couleur(vu, b, degres, rayon, haut=110), voulu)
    # Les chiffres du cadran, la date dessous.
    for heure in (3, 6, 9, 12):
        x, y = point_du_cadran(b, heure * 30, 34, haut=110)
        assert compte(vu, [x - 14, y - 12, 28, 24], encre, 60) > 12, heure
    assert compte(vu, [310, 10 + 266, 220, 18], couleurs["slate"], 60) > 60 and compte(sans, [310, 10 + 266, 220, 18], couleurs["slate"], 60) == 0


@a_l_ecran
def test_une_horloge_qui_ecrit_l_heure(jeu):
    """En chiffres, ou en sept segments, avec la date ou sans : la place que prend l'heure, sa couleur ; l'heure en chiffres
    n'a ni fond ni bordure, sauf ceux qu'on lui règle."""
    rouge, bleu = (0xC0, 0, 0), (0x10, 0x40, 0xD0)
    a = {"id": "a", "kind": "clock", "var": "lu_instant", "dial": "digits", "x": 10, "y": 10, "w": 300, "h": 70, "hideLabel": True, "color": "#c00000"}
    b = {**a, "id": "b", "y": 100, "h": 100, "date": True, "fill": "#ffffff", "border": "#1040d0"}
    c = {**a, "id": "c", "y": 230, "h": 100, "dial": "seven", "date": True}
    d = {"id": "d", "kind": "clock", "var": "lu_instant", "dial": "digits", "x": 400, "y": 10}
    e = {**d, "id": "e", "x": 600, "dial": "seven"}
    # Sans les secondes, l'heure prend leur place : ses chiffres sont plus grands. La date dessous, elle reste au milieu.
    f = {**a, "id": "f", "x": 400, "y": 100, "w": 150, "seconds": False}
    g = {**f, "id": "g", "x": 600, "w": 160, "dial": "seven"}
    i = {**c, "id": "i", "x": 400, "seconds": False}
    p = jeu("regle:instant=1798641015\nattendre:150\netat:vu\ncapture:vu\nfermer", [a, b, c, d, e, f, g, i], env={"TZ": "UTC"})
    vu, etat = p.image("vu"), p.etat("vu")
    assert compte(vu, [10, 10, 300, 70], rouge, 40) > 700 and vu.pixel(14, 14) == vu.pixel(350, 14)      # pas de boîte à elle
    assert compte(vu, [10, 100, 300, 66], rouge, 40) > 700 and vu.pixel(16, 106) == (255, 255, 255) and vu.pixel(100, 100) == bleu
    ardoise = couleur_css(palettes_de_l_editeur()[0]["slate"])[:3]
    assert compte(vu, [10, 172, 300, 24], ardoise, 60) > 60
    # Les segments de « 14:30:15 » : six chiffres et deux fois deux points, dans un dessin de vingt-six de haut avec la date.
    dessin = dessin_des_cases([["14:30:15", 0, False]])[0]
    x, y, u = dans_l_ecran(c, dessin["large"], 26)
    assert all(proche(vu.pixel(int(x + px * u), int(y + py * u)), rouge, 3) for px, py, on in dessin["points"] if on)
    assert [round(etat["items"][n]["rect"][3], 1) for n in ("d", "e")] == [67.8, 73.8]
    court = dessin_des_cases([["14:30", 0, False]])[0]
    _, haut, _, bas = etendue(vu, (f["x"], f["y"], f["w"], f["h"]), rouge)
    assert 28 <= bas - haut <= 38, (haut, bas)                                # des lettres de 18 × 150 / 60 ; de 18 × 150 / 94, elles en feraient 21
    for h, large, haut in ((g, court["large"], 18), (i, dessin["large"], 26)):
        x, y, u = dans_l_ecran(h, large, haut)
        x += (large - court["large"]) / 2 * u
        assert all(proche(vu.pixel(int(x + px * u), int(y + py * u)), rouge, 3) for px, py, on in court["points"] if on), h["id"]


@a_l_ecran
def test_une_horloge_sans_variable_montre_l_heure_du_poste(jeu):
    """Une horloge liée à rien n'est pas à lier : elle montre l'heure du poste, et la suit. La fenêtre se redessine à chaque
    seconde qui commence, et pas davantage : le diagramme fini, rien d'autre ne bouge."""
    horloge = {"id": "h", "kind": "clock", "x": 10, "y": 10, "w": 200, "h": 200, "hideLabel": True}
    # La boucle s'arrête dès son premier tour ; la fenêtre reste.
    scenario = "attendre:600\netat:a\nattendre:3000\netat:b\nfermer"
    vues = []
    for elements in ([horloge], []):
        debut = time.time()
        p = jeu(scenario, elements, "--arreter", env={"TZ": "UTC", "FILAIRE_BUREAU_CHRONO": "1"})
        images, tours = map(int, re.search(r"(\d+) images et (\d+) tours de boucle", p.erreurs).groups())
        vues.append((images, tours))
        if elements:
            ecoule = time.time() - debut
            a, b = (p.etat(n)["said"]["h"] for n in ("a", "b"))
            assert re.fullmatch(r"(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche) \d+(er)? [a-zéû]+ \d{4}, \d\d:\d\d:\d\d", a), a
            lue = [int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in (x.split(", ")[1].split(":") for x in (a, b))]
            assert (lue[1] - lue[0]) % 86400 in (3, 4), (a, b)
            assert 0 <= (lue[0] - int(debut)) % 86400 <= ecoule + 1, (a, debut)
    # Ce que l'heure lue vient de dire : une image par seconde au moins. Pas davantage : trois ou quatre images de plus qu'une
    # fenêtre où rien ne vit, dont le départ en demande de trois à cinq selon ce que la machine a d'autre à faire.
    avec, sans = vues
    assert avec[0] - sans[0] <= 6 and avec[1] - sans[1] <= 30, vues


# --- l'afficheur d'image ----------------------------------------------------------------------------------------------------

def quartiers(image, x, y, l, h, bord=3):
    """Les couleurs qu'on voit aux quatre coins et de part et d'autre du milieu d'une image de quatre quartiers posée là : les
    huit points sont à « bord » pixels des coins et du milieu."""
    x0, y0, x1, y1 = x + bord, y + bord, x + l - 1 - bord, y + h - 1 - bord
    gauche, droite, haut, bas = x + l // 2 - 1 - bord, x + l // 2 + bord, y + h // 2 - 1 - bord, y + h // 2 + bord
    return [image.pixel(int(px), int(py)) for px, py in ((x0, y0), (gauche, haut), (x1, y0), (droite, haut), (x0, y1), (gauche, bas), (x1, y1), (droite, bas))]


QUARTIERS = [ROUGE, ROUGE, VERT, VERT, BLEU, BLEU, ORANGE, ORANGE]


def bien(vues, voulues, ecart=2):
    return all(proche(a, b, ecart) for a, b in zip(vues, voulues))


@a_l_ecran
def test_les_facons_de_montrer_une_image(jeu):
    """L'image qu'écrit le diagramme se montre entière, sans se déformer, au milieu de son cadre ; ou elle le remplit, coupée ;
    ou elle s'étire ; ou elle garde sa taille. Le cadre se remplit de la surface, ou du fond qu'on lui règle, là où l'image ne va
    pas ; un arrondi la coupe. Une image plus grande que son cadre s'y réduit. Une autre image, d'une autre forme, prend sa
    place dès que le diagramme l'écrit."""
    cadre = {"kind": "picture", "var": "photo", "w": 202, "h": 202, "hideLabel": True}
    e = [{**cadre, "id": "entiere", "x": 10, "y": 10}, {**cadre, "id": "remplie", "x": 220, "y": 10, "fit": "cover"}, {**cadre, "id": "etiree", "x": 430, "y": 10, "fit": "stretch"},
         {**cadre, "id": "taille", "x": 640, "y": 10, "fit": "real", "fill": "#ffffff"}, {**cadre, "id": "ronde", "x": 10, "y": 220, "fit": "cover", "radius": 40, "border": "red", "borderWidth": 4},
         {"id": "nommee", "kind": "picture", "var": "photo", "x": 220, "y": 220, "label": "Vue de face"}, {"id": "dite", "kind": "text", "var": "photo", "x": 480, "y": 220, "w": 200},
         {"id": "panneau", "kind": "panel", "x": 480, "y": 300, "w": 200, "h": 150}, {**cadre, "id": "dedans", "in": "panneau", "x": 10, "y": 10, "w": 122, "h": 82},
         {**cadre, "id": "decoupee", "x": 690, "y": 220, "fit": "real", "radius": 30}, {**cadre, "id": "medaillon", "x": 690, "y": 430, "w": 102, "h": 102, "radius": 40}]
    p = jeu("""
        attendre:200
        etat:vide
        regle:motif=1
        attendre:250
        etat:un
        capture:un
        survol:#fenetre@0.12,0.16
        attendre:700
        etat:survolee
        survol:#fenetre@0.99,0.99
        regle:motif=4
        attendre:400
        etat:grande
        capture:grande
        regle:motif=5
        attendre:250
        etat:debout
        capture:debout
        regle:motif=4
        attendre:400
        ecran:1.5
        attendre:400
        etat:agrandie
        fermer
    """, e)
    surface = couleur_css(palettes_de_l_editeur()[0]["surface"])[:3]
    papier = couleur_css(palettes_de_l_editeur()[0]["paper"])[:3]
    rouge = couleur_css(palettes_de_l_editeur()[0]["err"])[:3]
    # Ce qu'elle en dit : sa taille, comme un texte le dirait. Sa place d'office : 240 sur 190, son nom compris.
    assert p.etat("vide")["said"]["entiere"] == "image vide" and p.etat("un")["said"]["entiere"] == p.etat("un")["said"]["dite"] == "image 120 × 80"
    assert p.etat("grande")["said"]["remplie"] == "image 2400 × 1600" and p.etat("debout")["said"]["remplie"] == "image 80 × 120"
    assert p.etat("un")["items"]["nommee"]["rect"] == [220, 220, 240, 190]
    for nom in ("un", "grande"):                                     # trois pour deux, de 120 sur 80 ou de 2 400 sur 1 600
        vu = p.image(nom)
        assert bien(quartiers(vu, 11, 11 + 33, 200, 134), QUARTIERS) and proche(vu.pixel(100, 30), surface) and proche(vu.pixel(100, 190), surface), nom
        assert bien(quartiers(vu, 221 - 50, 11, 300, 200)[1::2], QUARTIERS[1::2]) and bien([vu.pixel(223, 13), vu.pixel(418, 13), vu.pixel(223, 208), vu.pixel(418, 208)], QUARTIERS[::2]), nom
        assert bien(quartiers(vu, 431, 11, 200, 200), QUARTIERS), nom
        # Ses coins sont ceux du cadre, arrondis : dehors, le fond de la fenêtre ; le trait ; dedans, l'image.
        assert proche(vu.pixel(12, 222), papier) and proche(vu.pixel(12, 320), rouge) and proche(vu.pixel(26, 236), ROUGE, 3) and proche(vu.pixel(16, 300), ROUGE, 3), nom
        assert proche(vu.pixel(16, 226), papier) and proche(vu.pixel(10 + 202 - 7, 220 + 202 - 7), papier), nom
    un, grande, debout = p.image("un"), p.image("grande"), p.image("debout")
    # À sa taille : au milieu, un pixel pour un pixel ; plus grande que son cadre, on n'en voit que le milieu.
    assert bien(quartiers(un, 641 + 40, 11 + 60, 120, 80, 0), QUARTIERS, 0) and un.pixel(680, 100) == (255, 255, 255) == un.pixel(700, 70)
    assert bien(quartiers(grande, 641, 11, 200, 200), QUARTIERS)
    # Dans un panneau, l'image de 120 sur 80 y tient au pixel près.
    x, y = p.etat("un")["items"]["dedans"]["rect"][:2]
    assert bien(quartiers(un, int(x) + 1, int(y) + 1, 120, 80, 0), QUARTIERS, 0)
    assert bien(quartiers(debout, 11 + 33, 11, 134, 200), QUARTIERS) and proche(debout.pixel(30, 100), surface)
    assert bien(quartiers(debout, 641 + 60, 11 + 40, 80, 120, 0), QUARTIERS, 0)
    # Plus petite que son cadre aux coins arrondis, elle s'arrête à ses quatre bords.
    assert bien(quartiers(un, 691 + 40, 221 + 60, 120, 80, 0), QUARTIERS, 1)
    assert all(proche(un.pixel(x, y), surface) for x, y in ((691 + 37, 321), (691 + 163, 321), (791, 221 + 57), (791, 221 + 143))) and proche(un.pixel(693, 223), papier)
    # … et quand les arrondis la coupent aussi : couchée, 100 sur 67 ; debout, 67 sur 100.
    for vu, voulus in ((un, {(2, 35): ROUGE, (97, 64): ORANGE, (50, 13): surface, (50, 86): surface, (8, 20): ROUGE}),
                       (debout, {(35, 2): ROUGE, (64, 97): ORANGE, (13, 50): surface, (86, 50): surface, (20, 8): ROUGE})):
        for (px, py), voulu in voulus.items():
            assert proche(vu.pixel(691 + px, 431 + py), voulu, 2), (px, py, vu.pixel(691 + px, 431 + py), voulu)
    # Le pointeur s'y arrête : sa taille.
    assert p.etat("survolee")["said"]["#bulle"] == "image 120 × 80" and "#bulle" not in p.etat("un")["said"]
    # Réduite d'avance, autant que son cadre le permet ; refaite quand le diagramme en écrit une autre, ou que son cadre en montre
    # davantage — sur un écran plus fin —, et jamais autrement : elle a été dessinée des dizaines de fois.
    textures = lambda nom: {n: tuple(p.etat(nom)["shapes"][n][k] for k in ("by", "made")) for n in ("entiere", "remplie", "etiree", "taille")}  # noqa: E731
    assert "entiere" not in p.etat("vide")["shapes"] and set(textures("un").values()) == {(1, 1)}
    assert textures("grande") == {"entiere": (12, 2), "remplie": (8, 2), "etiree": (8, 2), "taille": (1, 2)}
    assert textures("agrandie") == {"entiere": (8, 5), "remplie": (5, 5), "etiree": (5, 5), "taille": (1, 4)}, textures("agrandie")


@a_l_ecran
def test_une_image_agrandie_ou_qu_on_voit_au_travers(jeu):
    """Agrandie, une image se fond, d'un pixel à l'autre ; « Pixels nets », chacun garde sa couleur jusqu'à son bord. Ce
    qu'elle a de transparent laisse voir le fond du cadre. Grisée, elle est sans couleur, à 45 %. Sans image, un dessin en
    tient la place. (Sans carte graphique, SDL n'en fond aucune : l'essai ne le regarde pas.)"""
    cadre = {"kind": "picture", "var": "photo", "w": 202, "h": 102, "hideLabel": True}
    e = [{**cadre, "id": "nette", "x": 10, "y": 10, "sharp": True}, {**cadre, "id": "fondue", "x": 230, "y": 10}, {**cadre, "id": "blanc", "x": 450, "y": 10, "h": 202, "fill": "#ffffff"},
         {**cadre, "id": "jaune", "x": 670, "y": 10, "h": 202, "fill": "#ffe000", "fit": "stretch"}, {**cadre, "id": "grise", "x": 10, "y": 130, "dimmed": True, "sharp": True},
         {**cadre, "id": "petite", "x": 230, "y": 130, "w": 60, "h": 50}]
    p = jeu("""
        attendre:200
        capture:vide
        regle:motif=2
        attendre:250
        capture:damier
        regle:motif=3
        attendre:250
        capture:trouee
        fermer
    """, e, env={"FILAIRE_BUREAU_CHRONO": "1"})
    couleurs = {nom: couleur_css(v)[:3] for nom, v in palettes_de_l_editeur()[0].items() if nom in ("surface", "paper", "slate-2")}
    vide, damier, trouee = p.image("vide"), p.image("damier"), p.image("trouee")
    # Quatre sur deux, dans deux cents sur cent : des carrés de cinquante.
    case = lambda i, j: ROUGE if (i + j) % 2 == 0 else BLEU  # noqa: E731
    for i in range(4):
        for j in range(2):
            coins = [(11 + 50 * i + a, 11 + 50 * j + b) for a in (1, 25, 48) for b in (1, 25, 48)]
            assert all(proche(damier.pixel(*c), case(i, j), 1) for c in coins), (i, j)
            assert proche(damier.pixel(231 + 50 * i + 25, 11 + 50 * j + 25), case(i, j), 6), (i, j)
            assert proche(damier.pixel(11 + 50 * i + 25, 131 + 50 * j + 25), grisee(case(i, j), couleurs["paper"]), 3), (i, j)
    if "(rendu : software)" not in p.erreurs:
        r, _, b = damier.pixel(231 + 50, 11 + 25)                    # entre un carré rouge et un carré bleu
        assert ROUGE[0] - 40 > r > BLEU[0] + 40 and BLEU[2] - 40 > b > ROUGE[2] + 40, (r, b)
    # Au travers : rien, la moitié d'un noir, un vert plein.
    for x, fond in ((450, (255, 255, 255)), (670, (0xFF, 0xE0, 0))):
        assert proche(trouee.pixel(x + 50, 60), fond, 2) and proche(trouee.pixel(x + 50, 160), melange((0, 0, 0), fond, 128 / 255), 3) and proche(trouee.pixel(x + 150, 60), VERT, 2)
    # Sans image : un paysage de 32 sur 24 au milieu ; plus petit que six dixièmes d'un petit cadre.
    assert compte(vide, [11 + 84, 11 + 38, 32, 24], couleurs["slate-2"], 30) > 90 and compte(vide, [11, 11, 80, 100], couleurs["surface"]) == 8000
    assert compte(vide, [231 + 12, 131 + 12, 35, 24], couleurs["slate-2"], 40) > 60 and compte(damier, [11 + 84, 11 + 38, 32, 24], couleurs["slate-2"], 10) == 0


@a_l_ecran
def test_une_image_qui_change_a_chaque_tour(jeu):
    """Une image que le diagramme récrit à chaque tour se suit ; quand il a fini, la dernière reste. À l'échelle d'un écran, un
    pixel de l'image en fait un et demi."""
    e = [{"id": "film", "kind": "picture", "var": "film", "x": 10, "y": 10, "w": 122, "h": 92, "hideLabel": True}, {"id": "tours", "kind": "field", "var": "tours", "x": 10, "y": 120},
         {"id": "vraie", "kind": "picture", "var": "film", "fit": "real", "x": 200, "y": 10, "w": 122, "h": 92, "hideLabel": True, "fill": "#ffffff"},
         {"id": "stop", "kind": "button", "var": "arreter", "x": 200, "y": 130, "w": 100}]
    p = jeu("attendre:300\ncapture:a\nattendre:330\ncapture:b\nclic:stop\nattendre:500\netat:c\ncapture:c\nfermer", e, env={"FILAIRE_BUREAU_ECHELLE": "1.5"}, vue_={"w": 480, "h": 240})
    a, b, c = (p.image(n).pixel(105, 80) for n in "abc")
    tour = int(p.etat("c")["said"]["tours"])
    assert a[1:] == b[1:] == c[1:] == (0x40, 0x60) and a[0] != b[0] and c[0] == tour * 7 % 200, (a, b, c, tour)
    # Quarante sur trente, au milieu de cent vingt sur quatre-vingt-dix : soixante sur quarante-cinq à cette échelle.
    x, y = 300 + 1.5 + 60, 15 + 1.5 + 45
    vue_ = p.image("c")
    assert all(vue_.pixel(int(x + i), int(y + j)) == c for i in (2, 57) for j in (2, 42)) and vue_.pixel(int(x - 3), int(y + 20)) == (255, 255, 255) == vue_.pixel(int(x + 63), int(y + 20))


# --- dans une autre fenêtre ---------------------------------------------------------------------------------------------------

@a_l_ecran
def test_dans_d_autres_fenetres(jeu):
    """Une horloge et une image vivent de même dans une autre fenêtre de la vue, qu'elle s'affiche dans celle du programme ou à
    part : l'heure y avance, l'image s'y suit, chacune dans la sienne ; le diagramme fini, la dernière reste, et une fenêtre
    qu'on rouvre la montre encore."""
    film = lambda nom, **ou: {"id": "film_" + nom, "kind": "picture", "var": "film", "w": 122, "h": 92, "hideLabel": True, "x": 10, "y": 10, **ou}  # noqa: E731
    heure = lambda nom, **ou: {"id": "heure_" + nom, "kind": "clock", "w": 120, "dial": "digits", "hideLabel": True, "x": 10, "y": 110, **ou}  # noqa: E731
    e = [film("ici"), heure("ici"), {"id": "tours", "kind": "field", "var": "tours", "x": 10, "y": 170}, {"id": "stop", "kind": "button", "var": "arreter", "x": 10, "y": 230, "w": 100},
         {"id": "ouvre", "kind": "goto", "x": 120, "y": 290, "w": 100, "text": "Dedans", "to": "#dedans"}, {"id": "rouvre", "kind": "goto", "x": 10, "y": 290, "w": 100, "text": "À part", "to": "#apart"},
         {"id": "dedans", "kind": "popup", "parent": "!main", "x": 200, "y": 40, "w": 142, "h": 160}, film("dedans", **{"in": "dedans"}), heure("dedans", **{"in": "dedans"}),
         {"id": "apart", "kind": "popup", "x": 600, "y": 300, "w": 142, "h": 160}, film("apart", **{"in": "apart"}), heure("apart", **{"in": "apart"})]
    p = jeu("""
        clic:ouvre
        clic:rouvre
        voir:#ouvertes=dedans,apart
        attendre:300
        etat:a
        capture:a
        capture:apart>a_part.bmp
        attendre:1400
        etat:b
        capture:b
        capture:apart>b_part.bmp
        clic:stop
        attendre:400
        etat:c
        capture:c
        capture:apart>c_part.bmp
        fermer:apart
        voir:#ouvertes=dedans
        clic:rouvre
        voir:#ouvertes=dedans,apart
        attendre:300
        etat:d
        capture:apart>d_part.bmp
        fermer
    """, e, vue_={"w": 480, "h": 380}, env={"TZ": "UTC"})
    ici, dedans, a_part = (70, 55), (200 + 1 + 70, 40 + 1 + 28 + 55), (70, 55)               # le milieu de chaque film : une barre de 28 px, un bord de 1 px
    couleurs = {n: [*(p.image(n).pixel(*ou) for ou in (ici, dedans)), p.image(n + "_part").pixel(*a_part)] for n in "abc"}
    assert all(c[1:] == (0x40, 0x60) for vus in couleurs.values() for c in vus), couleurs
    assert all(a[0] != b[0] for a, b in zip(couleurs["a"], couleurs["b"])), couleurs
    fin = (int(p.etat("c")["said"]["tours"]) * 7 % 200, 0x40, 0x60)
    assert couleurs["c"] == [fin] * 3 and p.image("d_part").pixel(*a_part) == fin, (couleurs, fin)
    dites = {n: [p.etat(n)["said"]["heure_ici"], p.etat(n)["said"]["heure_dedans"], p.etat(n)["apart"]["apart"]["said"]["heure_apart"]] for n in "abd"}
    # La même heure, à une seconde près : chaque fenêtre se redessine à son tour, et on les lit quand la seconde change aussi.
    secondes = lambda dite: sum(int(n) * k for n, k in zip(dite[-8:].split(":"), (3600, 60, 1)))              # noqa: E731
    assert all((secondes(b) - secondes(a) + 1) % 86400 <= 2 for vues in dites.values() for a in vues for b in vues), dites
    assert len({vues[0] for vues in dites.values()}) == 3, dites
    # Chacune a sa texture, refaite avec l'image : une par rendu, la carte graphique ne les prête pas d'une fenêtre à l'autre.
    refaites = [p.etat("b")["shapes"]["film_ici"], p.etat("b")["shapes"]["film_dedans"], p.etat("b")["apart"]["apart"]["shapes"]["film_apart"]]
    assert all(r["made"] > 20 for r in refaites), refaites
