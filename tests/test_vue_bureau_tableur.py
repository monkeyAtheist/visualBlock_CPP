"""Un tableur et un arbre dans la fenêtre de bureau d'une vue (après la 0.62), qui les dessine comme la page d'une vue web :
mêmes mesures, mêmes couleurs, mêmes gestes. Un programme compilé une fois, joué sur un écran virtuel par le pilote de la
fenêtre (tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit ce qu'il faut pour cela). Son diagramme recopie
chaque variable dans une sortie, où l'on lit ce qu'il en a reçu, et écrit ce qu'un scénario lui demande (« ecrire »).

Le tableur : ce qu'il dessine d'un tableau de clusters, d'une grille, d'un tableau, d'un dictionnaire, dans les deux thèmes ;
les colonnes et le collage, comparés un à un avec ce que calcule la page (web/js/table.js, joué par Node) ; la saisie, les
lignes et les colonnes ajoutées, retirées, déplacées, le choix des cases, la copie — d'un programme à l'autre aussi —, la
largeur d'une colonne. Le diagramme écrit pendant une saisie, pendant un clic ; vingt mille lignes ; ce qui met fin à une
saisie.

L'arbre : ce qu'il dessine, la souris, le clavier, les branches que donne un tableau de textes, l'indicateur qui montre la
branche nommée, vingt mille branches ; ce qu'on attend est dit comme dans l'essai de la page (tests/test_ui_vue_arbre.py).

Les deux : le doigt, les bulles d'aide, le cerne du clavier, l'apparence, de vrais événements du système (xdotool) ; leurs
VI de rappel, et ce qu'ils annoncent d'un clic, d'une touche, du clavier qui vient et s'en va. Et l'exemple DemoVueTableur,
sa fenêtre réglée « de bureau » (tests/test_ui_vue_tableur.py joue les mêmes gestes dans sa page).

Sous Windows : tests/test_windows.py en joue l'essentiel par Wine. Ce que l'outil lit et vérifie d'un tableur et d'un arbre :
tests/test_vue_tableur.py.

    python3 -m pytest tests/test_vue_bureau_tableur.py
"""
import json
import os
import shutil
import subprocess
import time
import types

import pytest

from harness import ROOT
from test_core import node, wire
from test_face_avant import projet
from test_gestes import NOTE, rappel
from test_gestes_cases import PAS, banc, entier
from test_globales_ihm import globales
from test_proprietes import prop
from test_rappels import GLOBALES, execute, quitter
from test_structures import struct as cadres
from test_variables import const, rd, var, wr
from test_vue_bureau import (  # noqa: F401 (ecran, poste : l'écran virtuel et le cache du poste, pris par leur nom)
    Lance, a_l_ecran, compte, construit, couleur_css, ecran, joue, melange, palettes_de_l_editeur, poste, proche, themes_de_l_editeur,
)
from test_vue_tableur import ARBRE, TYPES, a_rappels
from test_vue_web import verifie, vue, vue_json

# Ce que le diagramme peut écrire quand un scénario le demande : [clé, type, variable].
ECRITS = [("grille", "f64[][]", "grille"), ("lignes", "string[]", "lignes"), ("chemins", "string[]", "chemins"), ("choix", "string", "choix"), ("texte", "string", "texte"), ("page", "i32", "page")]
TELECOMMANDE = """#include "fl_files.h"
#include "fl_json.h"
// Une étape se dit trois tours après avoir été écrite : ce que le diagramme en a recopié est alors, lui aussi, dans la fenêtre.
static int32_t faite = -1;
static int attente = 0;
la = attente > 0 && --attente == 0;
k = faite;
if (la || attente > 0) return;
bool ecrite = false, dossier = false;
flrt::path_exists(faite < 0 ? std::string("valeurs.json") : "ecrire" + std::to_string(faite + 1) + ".json", ecrite, dossier);
if (!ecrite) return;
attente = 3;
const std::string ici = std::to_string(++faite) + ".";
bool dite = false;
const auto lit = [&](const char* cle, auto& valeur, bool& q) { valeur = flrt::json_file_read("valeurs.json", ici + cle, valeur, q, "valeurs.json"); };
"""


def diagramme():
    dedans, fils, variables = [], [], []
    n = [100]

    def fil(de, a):
        n[0] += 1
        return wire(n[0], de, a)

    copies = [("voies", "voies", "Voie[]", "local", None), ("grille", "grille", "f64[][]", "local", [[1, 2, 3], [4, 5.5, 6]]), ("mots", "mots", "string[]", "in", ["un", "deux"]), ("lignes", "lignes", "string[]", "local", ["un", "deux"]),
              ("seuils", "seuils", "dict<string,f64>", "local", {"bas": 1, "haut": 9.5}), ("choix", "choix", "string", "local", ""), ("chemins", "chemins", "string[]", "local", []), ("texte", "texte", "string", "local", "")]
    for k, (vid, nom, sorte, portee, valeur) in enumerate(copies):
        dedans += [rd("r" + vid, vid, 40, 40 + 60 * k), wr("w" + vid, "lu" + vid, 300, 40 + 60 * k)]
        fils.append(fil(("r" + vid, "out"), ("w" + vid, "in")))
        variables += [var(vid, nom, sorte, portee, valeur), var("lu" + vid, nom + " lu", sorte, "out")]
    y = 600
    sorties = [("la", "la", "bool"), ("k", "k", "i32")]
    texte = TELECOMMANDE
    for cle, sorte, _ in ECRITS:
        sorties += [("q" + cle, "q_" + cle, "bool"), ("v" + cle, "v_" + cle, sorte)]
        texte += f'lit("{cle}", v_{cle}, q_{cle});\n'
    for cle in ("grise", "cache", "fin"):
        sorties += [("q" + cle, "q_" + cle, "bool"), ("v" + cle, "v_" + cle, "bool")]
        texte += f'lit("{cle}", v_{cle}, q_{cle});\n'
    sorties += [("qboite", "q_boite", "bool"), ("vboite", "v_boite", "string"), ("qseuils", "q_seuils", "bool"), ("vseuils", "v_seuils", "dict<string,f64>"), ("qvoies", "q_voies", "bool"), ("vvoies", "v_voies", "Voie[]")]
    texte += """lit("boite", v_boite, q_boite);
std::vector<std::string> cles;
std::vector<double> reels;
lit("seuils.cles", cles, q_seuils);
lit("seuils.valeurs", reels, dite);
for (std::size_t r = 0; r < cles.size(); ++r) v_seuils[cles[r]] = reels[r];
"""
    texte += """std::vector<std::string> noms, modes;
std::vector<double> valeurs, x, yy;
std::vector<bool> actives;
std::vector<int32_t> rangs;
lit("voies.nom", noms, q_voies);
lit("voies.valeur", valeurs, dite);
lit("voies.active", actives, dite);
lit("voies.mode", modes, dite);
lit("voies.rang", rangs, dite);
lit("voies.x", x, dite);
lit("voies.y", yy, dite);
for (std::size_t r = 0; r < noms.size(); ++r) {
    flt::Voie v;
    v.nom = noms[r];
    v.valeur = valeurs[r];
    v.active = actives[r];
    v.mode = flt::from_value(modes[r], flt::Mode::Arret, dite);
    v.rang = rangs[r];
    v.origine.x = x[r];
    v.origine.y = yy[r];
    v_voies.push_back(v);
}
"""
    dedans.append({**node("T", "code", 200, y, title="Télécommande", text=texte, inputs=[], outputs=[{"id": i, "name": nom, "type": s} for i, nom, s in sorties]), "w": 420, "h": 900})

    def si(ident, cle, y, noeuds, liens, sortie=None):
        """Une condition : ce que fait le diagramme quand l'étape dit cette clé."""
        t = [("t", "in", 60)] if sortie else []
        dedans.append(cadres("C" + ident, "case", 760, y, 320, 140, tunnels=t, frames=[(noeuds, liens), ([], [])]))
        fils.append(fil(("T", cle), ("C" + ident, "sel")))
        if sortie:
            fils.append(fil(("T", sortie), ("C" + ident, "t")))

    for k, (cle, _, vid) in enumerate(ECRITS + [("seuils", "", "seuils"), ("voies", "", "voies")]):
        si(cle, "q" + cle, 40 + 160 * k, [wr("e" + cle, vid, 160, 60)], [fil(("C" + cle, "t"), ("e" + cle, "in"))], "v" + cle)
    y2 = 40 + 160 * (len(ECRITS) + 2)
    si("grise", "qgrise", y2, [prop("PA", 160, 20, ["=dimmed"], {"var": "voies"}), prop("PB", 160, 80, ["=dimmed"], {"var": "choix"})], [fil(("Cgrise", "t"), ("PA", "=dimmed")), fil(("Cgrise", "t"), ("PB", "=dimmed"))], "vgrise")
    si("cache", "qcache", y2 + 160, [prop("PC", 160, 20, ["=invisible"], {"var": "voies"})], [fil(("Ccache", "t"), ("PC", "=invisible"))], "vcache")
    si("la", "la", y2 + 320, [wr("wk", "etape", 160, 60)], [fil(("Cla", "t"), ("wk", "in"))], "k")
    si("boite", "qboite", y2 + 480, [node("dm", "dialog.message", 160, 60)], [fil(("Cboite", "t"), ("dm", "text"))], "vboite")
    dedans += [rd("ra", "arreter", 40, y + 60), node("ou", "bool.or", 700, y - 60), const("c5", "i32", 5, 40, y + 160), node("at", "time.wait", 40, y + 240), wr("wt", "tours", 40, y + 320)]
    fils += [fil(("ra", "out"), ("ou", "x")), fil(("T", "vfin"), ("ou", "y")), fil(("ou", "out"), ("L", "stop")), fil(("c5", "out"), ("at", "ms")), fil(("L", "i"), ("wt", "in"))]
    variables += [var("etape", "étape", "i32", "out", -1), var("page", "page", "i32", "out", 0), var("tours", "tours", "i32", "out", 0), var("marque", "marque", "i32", "in", 0), var("arreter", "arrêter", "bool", "in", False)]
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 1200, "h": y2 + 900, "tunnels": [], "frames": [{"nodes": dedans, "wires": fils}]}
    return [L], [], variables


# Les voies que le diagramme écrit d'abord : un tableau de clusters commence vide (VOIES, tests/test_vue_tableur.py).
VOIES = {"nom": ["Moteur", "Pompe", "Vanne"], "valeur": [12.5, -3.25, 1000], "active": [True, False, True], "mode": ["Auto", "Manuel", "Arrêt"], "rang": [1, 2, 3], "x": [1, 0, 5], "y": [2, 0, -1]}
COLONNES = [{"id": "act", "title": "En service"}, {"id": "val", "w": 60, "digits": 2}, {"id": "or", "hidden": True}]
TABLEURS = [
    {"id": "voies", "kind": "table", "var": "voies", "role": "control", "x": 20, "y": 10, "w": 460, "h": 150},
    {"id": "lues", "kind": "table", "var": "luvoies", "x": 20, "y": 180, "w": 460, "h": 130, "cols": COLONNES, "rowNums": False, "stripes": True},
    {"id": "grille", "kind": "table", "var": "grille", "role": "control", "x": 20, "y": 330, "w": 220, "h": 130},
    {"id": "seuils", "kind": "table", "var": "seuils", "role": "control", "x": 260, "y": 330, "w": 220, "h": 130},
    {"id": "fixe", "kind": "table", "var": "mots", "x": 500, "y": 10, "w": 240, "h": 90, "addRows": False, "head": False},
    {"id": "gris", "kind": "table", "var": "mots", "x": 500, "y": 110, "w": 240, "h": 90, "dimmed": True},
    {"id": "chemins", "kind": "table", "var": "chemins", "role": "control", "x": 500, "y": 210, "w": 240, "h": 110},
    {"id": "suite", "kind": "table", "var": "luchemins", "x": 500, "y": 340, "w": 240, "h": 120, "follow": True},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 480, "text": "Arrêter"},
]
FAIT = {"id": "fait", "kind": "field", "var": "etape", "x": 660, "y": 480, "w": 80, "hideLabel": True}
AUTRES = [
    {"id": "marque", "kind": "field", "var": "marque", "x": 0, "y": 0},
    {"id": "plan", "kind": "tree", "var": "choix", "role": "control", "x": 500, "y": 10, "w": 240, "h": 180, "nodes": ARBRE},
    {"id": "suivi", "kind": "tree", "var": "luchoix", "x": 500, "y": 200, "w": 240, "h": 270, "more": ["chemins"]},
    {"id": "lignes", "kind": "table", "var": "lignes", "role": "control", "x": 0, "y": 0},
    {"id": "texte", "kind": "text", "var": "texte", "role": "control", "x": 0, "y": 0},
    {"id": "onglets", "kind": "tabs", "var": "page", "x": 0, "y": 0, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
]


@pytest.fixture(scope="module")
def tableurs(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Tableurs », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = vue(projet(str(tmp_path_factory.mktemp("tableurs")), {"Main": diagramme()}, types=TYPES, nom="Tableurs"),
            {"format": 8, "window": {"title": "Relevé", "w": 760, "h": 520, "stop": "arrêter", "kind": "desktop"}, "items": TABLEURS + [FAIT] + AUTRES}, {})
    assert verifie(d) == (0, [], [])
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@pytest.fixture
def jeu(tableurs, ecran, tmp_path):  # noqa: F811
    """Joue un scénario dans la fenêtre de « Tableurs ». elements : ce que montre sa vue, à la place des tableurs d'office ;
    valeurs : ce que le diagramme écrit, étape par étape — la première avant tout geste, les autres à chaque ligne
    « ecrire » du scénario, qui attend qu'il l'ait fait (« ecrire sans attendre » : non) ; vue_ : d'autres réglages de la vue (thème, fenêtre)."""
    passes = []

    def jouer(scenario, elements=TABLEURS, valeurs=({"voies": VOIES},), vue_=None, **options):
        dossier = tmp_path / str(len(passes))
        dossier.mkdir()
        (dossier / "valeurs.json").write_text(json.dumps(dict(enumerate(valeurs))), encoding="utf-8")
        etapes, n = ["voir:fait=0"], 0
        for ligne in scenario.strip().splitlines():
            if ligne.strip() in ("ecrire", "ecrire sans attendre"):
                n += 1
                etapes += [f"etat:ecrire{n}", f"voir:fait={n}"][:2 if ligne.strip() == "ecrire" else 1]
            else:
                etapes.append(ligne.strip())
        assert n == len(valeurs) - 1
        modele_ = {**json.loads(json.dumps(tableurs.vue)), "items": [*elements, FAIT], **(vue_ or {})}
        p = joue(ecran, dossier, tableurs.exe, "\n".join(etapes), vue=modele_, **options)
        assert p.code == 0, p.erreurs
        passes.append(p)
        return p
    return jouer


def de_la_page(importe, chaque, cas):
    """Ce que calculent les modules de la page, joués par Node : « chaque », une fonction de JavaScript, pour chacun des cas."""
    script = f"""import {{ setNamedTypes }} from './web/js/types.js';
        {importe}
        const {{ types, cas }} = JSON.parse(process.argv[1]);
        setNamedTypes(() => types);
        const champs = (nom) => types.find((t) => t.name === nom)?.fields || [];
        process.stdout.write(JSON.stringify(cas.map({chaque}), (_, x) => (typeof x === 'number' && !Number.isFinite(x) ? String(x) : x)));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps({"types": TYPES, "cas": cas})], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def lignes(e, nom):
    """Les cases d'un tableur, ligne par ligne, telles qu'un relevé les dit : « vrai », « faux » pour une case à cocher."""
    return [ligne.split("\t") for ligne in e["said"][nom].split("\n")]


def titres(e, nom):
    return [c["title"] for c in e["tables"][nom]["cols"]]


def choix(e, nom):
    """Ce qu'on a choisi dans un tableur : « 1.1 », une case (ligne.colonne) ; « 1.1-2.2 », de celle où est le repère à celle
    d'en face ; « lignes 1-2 », « colonnes 3-4 »."""
    t = e["tables"][nom]
    (r, c), (r2, c2) = t["at"], t["to"]
    return f"lignes {r}-{r2}" if t["whole"] == 1 else f"colonnes {c}-{c2}" if t["whole"] == 2 else f"{r}.{c}" if [r, c] == [r2, c2] else f"{r}.{c}-{r2}.{c2}"


def saisie(e, nom):
    """La saisie ouverte dans un tableur : [ce qu'elle contient, ce qu'elle en refuse], ou rien ; une liste (« choix ») est
    dite avec le nom qu'elle montre."""
    x = e["tables"][nom]["entry"]
    return x and [x["text"], x["refusal"]] + (["liste"] if x["list"] else [])


def croix_vues(image, ardoise):
    """Les trois premières lignes de « voies » montrent-elles la croix qui les retire ? Ses deux traits, lissés, se coupent au
    milieu de ses 24 px, ou un point plus tôt sans carte graphique."""
    return [any(proche(image.pixel(x, y), ardoise, 12) for x in (454, 455)) for y in (68, 92, 116)]


def lue(p, nom):
    """Ce que le diagramme a lu en dernier d'une variable, tel que le programme l'écrit en finissant."""
    return next(x[len(nom) + 6:] for x in p.sortie.splitlines() if x.startswith(nom + " lu = "))


# --- le tableur : ce qu'il dessine ----------------------------------------------------------------------------------------

CASES = [["Moteur", "12.5", "vrai", "Auto", "1", "{x: 1, y: 2}"], ["Pompe", "-3.25", "faux", "Manuel", "2", "{x: 0, y: 0}"], ["Vanne", "1000", "vrai", "Arrêt", "3", "{x: 5, y: -1}"]]
TITRES = ["nom", "valeur", "active", "mode", "rang", "origine"]


@a_l_ecran
def test_ce_que_la_fenetre_dessine_d_un_tableur(jeu):
    """Un tableau de clusters : une colonne par champ, sous son nom ; une ligne par élément, son rang devant, à partir de 0 ;
    une case à cocher pour un booléen, le nom d'une énumération, un cluster du cluster sur une ligne. Une grille : ses
    colonnes par leur rang ; un tableau : une colonne, « Valeur » ; un dictionnaire : ses clés, puis ses valeurs, sans rang.
    Une commande a de quoi ajouter une ligne, une colonne ; un indicateur, non : vide, il le dit. La fiche règle ses
    colonnes : leur ordre, leur titre, leur largeur, leurs décimales, celles qu'on ne voit pas ; pas de rang, pas de titres.
    Ses mesures sont celles de la page : 24 px par ligne, titres compris, 32 pour les rangs, 24 pour une croix."""
    p = jeu("""
        etat:vide
        ecrire
        etat:plein
        fermer
    """, valeurs=[{}, {"voies": VOIES}])
    vide, plein = p.etat("vide"), p.etat("plein")
    assert titres(vide, "voies") == TITRES == titres(plein, "voies") and vide["said"]["voies"] == vide["said"]["lues"] == "tableau vide"
    assert lignes(plein, "voies") == CASES and titres(plein, "lues") == ["En service", "valeur", "nom", "mode", "rang"]
    assert lignes(plein, "lues") == [["vrai", "12.50", "Moteur", "Auto", "1"], ["faux", "-3.25", "Pompe", "Manuel", "2"], ["vrai", "1000.00", "Vanne", "Arrêt", "3"]]
    assert titres(plein, "grille") == ["0", "1", "2"] and lignes(plein, "grille") == [["1", "2", "3"], ["4", "5.5", "6"]]
    assert titres(plein, "seuils") == ["Clé", "Valeur"] and lignes(plein, "seuils") == [["bas", "1"], ["haut", "9.5"]]
    assert titres(plein, "fixe") == ["Valeur"] and lignes(plein, "fixe") == [["un"], ["deux"]] == lignes(plein, "gris")
    parties = lambda e, nom: {z.split("/")[1] for z in e["zones"] if z.startswith(nom + "/") and not z.split("/")[1].isdigit()}  # noqa: E731
    assert parties(plein, "voies") == {"titre", "bord", "rang", "coin", "retirer", "ajouter"} and parties(plein, "lues") == {"titre", "bord"}
    assert parties(plein, "grille") == {"titre", "bord", "rang", "coin", "retirer", "ajouter", "ajouter-colonne", "retirer-colonne"}
    assert parties(plein, "seuils") == {"titre", "bord", "retirer", "ajouter"} and parties(plein, "fixe") == {"rang"}
    # Où tout se pose, dans « voies », à (20, 10) : son libellé, 2 px de trait, les titres, puis les lignes ; un filet d'un pixel
    # ferme chaque case à droite et en bas.
    z = plein["zones"]
    assert z["voies/coin"] == [22, 32, 54, 55] and z["voies/rang/0"] == [22, 56, 54, 79] and z["voies/rang/2"] == [22, 104, 54, 127]
    assert z["voies/0/0"] == [54, 56, 153, 79] and z["voies/1/1"] == [154, 80, 231, 103] and z["voies/retirer/1"] == [443, 80, 467, 103]
    assert z["voies/titre/0"][:2] == [54, 32] and z["voies/bord/0"] == [146, 32, 153, 55]
    assert [c["w"] for c in plein["tables"]["lues"]["cols"]][1] == 60 and sum(c["w"] for c in plein["tables"]["lues"]["cols"]) == 458
    assert plein["tables"]["voies"]["rows"] == [0, 2] and vide["tables"]["voies"]["rows"] == [0, -1]


# Des tableurs réglés de bien des façons : [réglages, variable, son type, sa valeur, la largeur de l'intérieur prise par autre
# chose que ses colonnes — ses rangs, ses croix]. Aucun n'a de barre qui défile : elle lui prendrait sa part.
REGLES = [
    ({"w": 520}, "voies", 32 + 24), ({"w": 700}, "voies", 32 + 24), ({"w": 700, "rowNums": False, "addRows": False}, "voies", 0),
    ({"w": 700, "cols": [{"id": "mode", "title": "Le mode de la voie, en entier"}, {"id": "act", "w": 40}, {"id": "or", "hidden": True}]}, "voies", 32 + 24),
    ({"w": 700, "cols": [{"id": "rang", "w": 19}, {"id": "nom", "title": "  "}, {"id": "nom", "title": "Deux fois", "w": 90}, {"id": "rien", "w": 50}, {"id": "valeur", "title": "Par son nom", "digits": 1}]}, "voies", 32 + 24),
    ({"w": 330}, "grille", 32 + 24), ({"w": 331, "cols": [{"id": "1", "title": "Milieu", "w": 100}]}, "grille", 32 + 24), ({"w": 420, "cols": [{"id": "4", "title": "La cinquième"}]}, "grille", 32 + 24),
    ({"w": 300, "cols": [{"id": "0", "title": "Prix"}, {"id": "@", "title": "Article", "w": 121}]}, "seuils", 24), ({"w": 253}, "seuils", 24), ({"w": 200}, "mots", 32 + 24), ({"w": 201, "h": 110, "borderWidth": 5}, "mots", 32 + 24),
]


@a_l_ecran
def test_les_colonnes_sont_celles_de_la_page(jeu):
    """Les colonnes d'un tableur, leur ordre, leur titre et leur largeur : celles que calcule la page (columnsOf et layoutOf,
    web/js/table.js, joués par Node), pour des réglages de toute sorte — des largeurs réglées ou non, un titre plus long que
    sa colonne, une colonne cachée, nommée deux fois, inconnue ; des colonnes qu'une grille n'a pas encore."""
    vues, attendus = [], []
    types_ = {"voies": "Voie[]", "grille": "f64[][]", "seuils": "dict<string,f64>", "mots": "string[]"}
    valeurs = {"voies": [{}], "grille": [[1, 2, 3], [4, 5.5, 6]], "seuils": {"bas": 1, "haut": 9.5}, "mots": ["un", "deux"]}
    for k, (regles, variable, pris) in enumerate(REGLES):
        vues.append({"id": f"t{k}", "kind": "table", "var": variable, "x": 5 + 540 * (k % 2), "y": 5 + 105 * (k // 2), "h": 100, "hideLabel": True, **regles})
        attendus.append({"type": types_[variable], "value": valeurs[variable], "props": regles, "room": regles["w"] - 2 * regles.get("borderWidth", 2) - pris})
    p = jeu("etat:vu\nfermer", elements=vues, valeurs=[{}], vue_={"w": 1250, "h": 650})
    vu = p.etat("vu")
    page = de_la_page("import { columnsOf, layoutOf } from './web/js/table.js';", """({ type, value, props, room }) => {
        const cols = columnsOf(type, value, champs, props).filter((c) => !c.hidden);
        const { at } = layoutOf(cols, room);
        return cols.map((c, k) => ({ id: c.id, title: c.title, x: at[k].x, w: at[k].w })); }""", attendus)
    assert vu["scale"] == 1 and [vu["tables"][f"t{k}"]["cols"] for k in range(len(REGLES))] == page
    assert len({json.dumps(c) for c in page}) == len(REGLES)                         # aucun cas n'en répète un autre


@a_l_ecran
@pytest.mark.parametrize("theme", [0, 1], ids=["clair", "sombre"])
def test_les_couleurs_d_un_tableur(jeu, theme):
    """Dans les deux thèmes : les titres et les rangs sur leur fond, un filet entre les cases, une ligne sur deux rayée là où la
    fiche le demande, la case où est le repère cernée, celles qu'on a choisies teintées et leur titre avec elles, une case
    cochée pleine, sa coche dedans ; la croix d'une ligne quand le pointeur y est ; les nombres rangés à droite."""
    p = jeu("""
        capture:avant
        clic:voies/0/1
        attendre:100
        capture:un
        touche:Maj+Bas
        touche:Maj+Droite
        capture:quatre
        survol:voies/2/0
        capture:dessus
        clic:voies/titre/1@0.3,0.5
        capture:colonne
        clic:grille/0/0
        capture:ailleurs
        fermer
    """, vue_={"theme": "dark"} if theme else None)
    c, selection = themes_de_l_editeur()[theme], couleur_css(palettes_de_l_editeur()[theme]["selection"])
    avant, un, quatre, dessus, colonne, ailleurs = (p.image(nom) for nom in ("avant", "un", "quatre", "dessus", "colonne", "ailleurs"))
    encre = lambda part: melange(c["ink"], c["surface"], part)  # noqa: E731
    titre, choisie = melange(c["t-cluster"], c["surface"], 0.13), melange(selection[:3], c["surface"], selection[3] / 255)

    def valent(image, *dits):
        """Chaque point (x, y) de l'image a la couleur dite, à deux tons près : une teinte transparente s'arrondit selon le moteur."""
        vus = [(q, image.pixel(*q), couleur) for q, couleur in dits]
        assert all(proche(vue, dite, 2) for _, vue, dite in vus), [x for x in vus if not proche(x[1], x[2], 2)]

    # Un titre, le coin, un rang, une case ; les filets : sous les titres, à la couleur du type ; à droite d'un titre, d'un rang,
    # d'une case ; sous une ligne. Une ligne sur deux rayée dans « lues ».
    valent(avant, ((57, 35), titre), ((25, 35), titre), ((25, 60), encre(0.06)), ((57, 60), c["surface"]), ((57, 55), c["t-cluster"]), ((153, 35), encre(0.14)), ((53, 60), c["line"]),
           ((153, 60), encre(0.14)), ((57, 79), encre(0.14)), ((24, 227), c["surface"]), ((24, 251), encre(0.05)), ((24, 275), c["surface"]), ((24, 299), c["surface"]))
    # Une case à cocher de 14 px au milieu de la sienne : son trait ; cochée, une coche dedans.
    valent(avant, *[((x, y), c["t-bool"]) for x in (255, 268) for y in (67, 91)], ((254, 91), c["surface"]), ((269, 91), c["surface"]))
    assert compte(avant, (256, 86, 12, 10), c["surface"]) == 120 and 15 < compte(avant, (256, 62, 12, 10), c["t-bool"], 60) < 45
    # Les nombres à droite, leur titre aussi ; un texte à gauche.
    noirs = lambda x, y, large: sum(not proche(avant.pixel(i, j), avant.pixel(x, y), 40) for i in range(x, x + large) for j in range(y, y + 18))  # noqa: E731
    assert noirs(156, 59, 20) == noirs(156, 35, 16) == noirs(120, 59, 30) == 0 and noirs(195, 59, 32) > 20 and noirs(190, 35, 32) > 20 and noirs(58, 59, 40) > 20
    # Le repère, avec le clavier : un cerne de 2 px autour de sa case (154 à 231, 56 à 79), sur la teinte de ce qu'on a choisi.
    valent(un, ((154, 60), c["ink"]), ((155, 60), c["ink"]), ((156, 60), choisie), ((160, 60), choisie), ((230, 60), c["ink"]), ((160, 56), c["ink"]), ((160, 58), choisie), ((160, 78), c["ink"]), ((160, 84), c["surface"]))
    valent(quatre, ((160, 60), choisie), ((160, 84), choisie), ((236, 60), choisie), ((236, 84), choisie), ((160, 108), c["surface"]), ((298, 60), c["surface"]), ((155, 84), choisie), ((160, 35), titre))
    # La croix d'une ligne, quand le pointeur y est ou que le repère y est : deux traits au milieu de ses 24 px.
    croix = lambda image: croix_vues(image, c["slate"])  # noqa: E731
    assert croix(avant) == [False] * 3 and croix(un) == [True, False, False] and croix(dessus) == [True, False, True]
    # Une colonne entière : son titre avec elle ; sans le clavier, le repère n'a plus qu'un trait d'un pixel, sur une teinte neutre.
    valent(colonne, ((148, 35), titre), ((157, 35), melange(selection[:3], titre, selection[3] / 255)), *[((160, y), choisie) for y in (60, 84, 108)], ((154, 60), c["ink"]))
    valent(ailleurs, ((154, 60), c["slate-2"]), ((155, 60), encre(0.08)), *[((160, y), encre(0.08)) for y in (35, 60, 84, 108)])


# --- le tableur : ce qu'on y fait -------------------------------------------------------------------------------------------

@a_l_ecran
def test_saisir_dans_une_case(jeu):
    """Comme dans un tableur : taper sur une case remplace ce qu'elle dit ; Entrée valide et descend, Tab valide et va à
    droite, Échap abandonne. Entrée, F2 ou un double-clic l'ouvrent avec ce qu'elle dit. La virgule vaut le point. Ce qui ne
    convient pas reste ouvert, marqué, avec de quoi le corriger. Espace, ou un clic, coche ; une énumération se choisit dans
    une liste, où chaque flèche change la valeur sans la valider, comme les lettres ; choisie à la souris, elle vaut
    aussitôt. Une case vide se règle comme une autre. Le diagramme reçoit la valeur entière, à chaque fois."""
    p = jeu("""
        clic:voies/0/0
        taper:Turbine
        touche:Entrée
        etat:descend
        touche:Entrée
        touche:Fin
        taper: 2
        etat:ouverte
        touche:Tab
        taper:7,5
        touche:Tab
        etat:virgule
        touche:Espace
        etat:espace
        taper:f
        etat:lettre
        clic:voies/2/2
        etat:clic
        clic:voies/0/2@0.05,0.1
        etat:a_cote
        clic:voies/2/3
        touche:F2
        touche:Bas
        etat:fleche
        touche:Bas
        etat:fleche2
        touche:Entrée
        etat:choisie
        clic:voies/0/3
        taper:m
        etat:initiale
        touche:Échap
        etat:laissee
        double:voies/1/3
        etat:depliee
        clic:voies/choix/0
        etat:souris
        double:voies/0/4
        taper:abc
        touche:Entrée
        etat:refus
        touche:Retour
        etat:corrige
        touche:Échap
        etat:abandon
        double:voies/0/1
        taper:1e3
        clic:voies/1/1
        etat:quittee
        taper:rien
        clic:seuils/titre/0
        etat:perdue
        clic:voies/0/0
        touche:Fin
        double:voies/0/5
        taper:x
        etat:cluster
        touche:Début
        clic:chemins/ajouter
        etat:neuve
        taper:Four
        touche:Alt+Entrée
        taper:Zone 1
        etat:deux_lignes
        touche:Entrée
        etat:une_ligne
        clic:grille/0/0
        taper:7
        touche:Droite
        taper:8
        touche:Bas
        etat:fleches
        touche:F2
        touche:Gauche
        etat:dedans
        touche:Échap
        fermer
    """)
    e = {n: p.etat(n) for n in ("descend", "ouverte", "virgule", "espace", "lettre", "clic", "a_cote", "fleche", "fleche2", "choisie", "initiale", "laissee", "depliee", "souris", "refus", "corrige",
                                "abandon", "quittee", "perdue", "cluster", "neuve", "deux_lignes", "une_ligne", "fleches", "dedans")}
    voie = lambda n, r, c: lignes(e[n], "voies")[r][c]  # noqa: E731
    etat = lambda n: (choix(e[n], "voies"), saisie(e[n], "voies"))  # noqa: E731
    assert voie("descend", 0, 0) == "Turbine" and etat("descend") == ("1.0", None) and e["descend"]["focus"] == "voies"
    assert etat("ouverte") == ("1.0", ["Pompe 2", ""]) and e["ouverte"]["focus"] == "voies/saisie"
    assert etat("virgule") == ("1.2", None) and lignes(e["virgule"], "voies")[1] == ["Pompe 2", "7.5", "faux", "Manuel", "2", "{x: 0, y: 0}"]
    # Une case à cocher : espace, puis un clic sur la coche ; une lettre n'y fait rien ; un clic à côté la choisit seulement.
    assert voie("espace", 1, 2) == "vrai" == voie("lettre", 1, 2) and saisie(e["lettre"], "voies") is None
    assert voie("clic", 2, 2) == "faux" and voie("a_cote", 0, 2) == "vrai" and etat("a_cote") == ("0.2", None)
    # Une énumération : la liste s'ouvre, les flèches et les lettres y choisissent, Entrée valide, Échap laisse tout.
    assert etat("fleche") == ("2.3", ["Manuel", "", "liste"]) and etat("fleche2") == ("2.3", ["Auto", "", "liste"]) and voie("fleche2", 2, 3) == "Arrêt"
    assert etat("choisie") == ("2.3", None) and voie("choisie", 2, 3) == "Auto"
    assert etat("initiale") == ("0.3", ["Manuel", "", "liste"]) and etat("laissee") == ("0.3", None) and voie("laissee", 0, 3) == "Auto" and e["laissee"]["focus"] == "voies"
    assert saisie(e["depliee"], "voies") == ["Manuel", "", "liste"] and [z for z in e["depliee"]["zones"] if z.startswith("voies/choix/")] == [f"voies/choix/{k}" for k in range(3)]
    assert voie("souris", 1, 3) == "Arrêt" and etat("souris") == ("1.3", None)
    # Ce qui ne convient pas : la saisie reste, marquée ; une autre touche lève la marque ; Échap l'abandonne.
    assert etat("refus") == ("0.4", ["abc", "Un nombre."]) and etat("corrige") == ("0.4", ["ab", ""]) and etat("abandon") == ("0.4", None) and voie("abandon", 0, 4) == "1"
    # Quitter la saisie d'un clic ailleurs la valide ; ce qui ne convient pas est alors abandonné.
    assert voie("quittee", 0, 1) == "1000" and etat("quittee") == ("1.1", None) and voie("perdue", 1, 1) == "7.5" and saisie(e["perdue"], "voies") is None and e["perdue"]["focus"] == "seuils"
    # Un cluster du cluster se montre et ne se règle pas.
    assert etat("cluster") == ("0.5", None) and voie("cluster", 0, 5) == "{x: 1, y: 2}"
    # Une case vide d'un tableau de textes ; un texte de plusieurs lignes (Alt+Entrée), que la case dit sur une.
    assert lignes(e["neuve"], "chemins") == [[""]] and choix(e["neuve"], "chemins") == "0.0" and e["neuve"]["focus"] == "chemins"
    assert saisie(e["deux_lignes"], "chemins") == ["Four\nZone 1", ""] and lignes(e["une_ligne"], "chemins") == [["Four ↵ Zone 1"]]
    # Les flèches, quand on vient de commencer à taper, valident et se déplacent ; dans une saisie ouverte, elles vont dans le texte.
    assert lignes(e["fleches"], "grille") == [["7", "8", "3"], ["4", "5.5", "6"]] and choix(e["fleches"], "grille") == "1.1"
    assert saisie(e["dedans"], "grille") == ["5.5", ""] and choix(e["dedans"], "grille") == "1.1"
    assert lue(p, "voies") == ('[{nom: "Turbine", valeur: 1000, active: true, mode: Auto, rang: 1, origine: {x: 1, y: 2}}, {nom: "Pompe 2", valeur: 7.5, active: true, mode: Arrêt, rang: 2, origine: {x: 0, y: 0}}, '
                               '{nom: "Vanne", valeur: 1000, active: false, mode: Auto, rang: 3, origine: {x: 5, y: -1}}]')
    assert lue(p, "grille") == "[[7, 8, 3], [4, 5.5, 6]]" and 'chemins lu = ["Four\nZone 1"]\n' in p.sortie
    # Chaque réglage est la valeur entière, une fois : ce qu'on abandonne, ce qu'on refuse n'en est pas un.
    assert [x.split(" = ")[0] for x in p.reglages] == ["voies"] * 8 + ["chemins"] * 2 + ["grille"] * 2 + ["arrêter"]
    assert p.reglages[0] == ('voies = [{"nom":"Turbine","val":12.5,"act":true,"mode":2,"rang":1,"or":{"x":1,"y":2}},{"nom":"Pompe","val":-3.25,"act":false,"mode":1,"rang":2,"or":{"x":0,"y":0}},'
                             '{"nom":"Vanne","val":1000,"act":true,"mode":0,"rang":3,"or":{"x":5,"y":-1}}]')


@a_l_ecran
def test_des_lignes_et_des_colonnes(jeu):
    """« + Ligne » ajoute une ligne à la fin, aux valeurs de départ du type, et la choisit ; Tab, au bout de la dernière ligne,
    aussi ; Inser en met une au-dessus ; Ctrl+Suppr, ou la croix, la retire ; Alt et une flèche la déplacent. Suppr rend leur
    valeur de départ aux cases. Une grille a de même ses colonnes : « + », et leur croix. Un dictionnaire ajoute une clé, dont
    on saisit aussitôt le nom : ses clés se rangent, et ne servent qu'une fois. Un tableur dont la fiche fixe les lignes n'en
    ajoute ni n'en retire."""
    p = jeu("""
        clic:voies/ajouter
        etat:neuve
        clic:voies/3/4
        taper:9
        touche:Tab
        etat:bout
        touche:Début
        clic:chemins/ajouter
        taper:un
        touche:Tab
        taper:deux
        touche:Tab
        etat:tabulation
        clic:voies/1/0
        touche:Inser
        etat:inser
        touche:Suppr
        etat:videe
        touche:Ctrl+Suppr
        etat:retiree
        touche:Alt+Haut
        etat:montee
        touche:Alt+Haut
        etat:en_haut
        survol:voies/2/0
        clic:voies/retirer/2
        etat:croix
        clic:grille/ajouter-colonne
        etat:colonne
        touche:Début
        survol:grille/titre/1
        clic:grille/retirer-colonne/1
        etat:colonne_retiree
        touche:Début
        clic:grille/titre/0
        touche:Ctrl+Suppr
        etat:colonne_clavier
        clic:seuils/ajouter
        etat:cle
        taper:milieu
        touche:Tab
        taper:4,2
        touche:Entrée
        etat:milieu
        clic:seuils/2/1
        taper:5
        touche:Tab
        etat:cle_au_bout
        touche:Échap
        touche:Ctrl+Suppr
        etat:cle_retiree
        double:seuils/0/0
        taper:haut
        touche:Entrée
        etat:sert_deja
        touche:Ctrl+A
        taper:zéro
        touche:Entrée
        etat:renommee
        clic:fixe/1/0
        touche:Inser
        touche:Ctrl+Suppr
        touche:Alt+Haut
        taper:DEUX
        touche:Tab
        etat:fixe
        clic:gris/0/0
        taper:x
        touche:Entrée
        etat:gris
        fermer
    """)
    e = {n: p.etat(n) for n in ("neuve", "bout", "tabulation", "inser", "videe", "retiree", "montee", "en_haut", "croix", "colonne", "colonne_retiree", "colonne_clavier", "cle", "milieu", "cle_au_bout",
                                "cle_retiree", "sert_deja", "renommee", "fixe", "gris")}
    noms = lambda n: [x[0] for x in lignes(e[n], "voies")]  # noqa: E731
    assert lignes(e["neuve"], "voies") == CASES + [["voie", "0", "vrai", "Arrêt", "0", "{x: 0, y: 0}"]] and choix(e["neuve"], "voies") == "3.0"
    assert choix(e["bout"], "voies") == "3.5" and lignes(e["bout"], "voies")[3][4] == "9"          # l'origine ne se saisit pas : Tab s'y arrête, et n'ajoute rien
    assert lignes(e["tabulation"], "chemins") == [["un"], ["deux"], [""]] and choix(e["tabulation"], "chemins") == "2.0"
    assert noms("inser") == ["Moteur", "voie", "Pompe", "Vanne", "voie"] and choix(e["inser"], "voies") == "1.0"
    assert noms("videe") == ["Moteur", "", "Pompe", "Vanne", "voie"]                               # la case, pas la ligne : la valeur de départ d'un texte est vide
    assert noms("retiree") == ["Moteur", "Pompe", "Vanne", "voie"] and choix(e["retiree"], "voies") == "1.0"
    assert noms("montee") == ["Pompe", "Moteur", "Vanne", "voie"] == noms("en_haut") and choix(e["montee"], "voies") == "0.0" == choix(e["en_haut"], "voies")
    assert noms("croix") == ["Pompe", "Moteur", "voie"]
    assert lignes(e["colonne"], "grille") == [["1", "2", "3", "0"], ["4", "5.5", "6", "0"]] and choix(e["colonne"], "grille") == "0.3" and e["colonne"]["tables"]["grille"]["scroll"][0] > 0
    assert lignes(e["colonne_retiree"], "grille") == [["1", "3", "0"], ["4", "6", "0"]] and lignes(e["colonne_clavier"], "grille") == [["3", "0"], ["6", "0"]]
    # Un dictionnaire : Tab, au bout de la dernière valeur, ajoute une clé du même geste ; Échap la laisse sous le nom qu'elle a reçu.
    assert saisie(e["cle"], "seuils") == ["clé", ""] and lignes(e["cle"], "seuils") == [["bas", "1"], ["clé", "0"], ["haut", "9.5"]] and choix(e["cle"], "seuils") == "1.0"
    assert lignes(e["milieu"], "seuils") == [["bas", "1"], ["haut", "9.5"], ["milieu", "4.2"]]
    assert saisie(e["cle_au_bout"], "seuils") == ["clé", ""] and lignes(e["cle_au_bout"], "seuils") == [["bas", "1"], ["clé", "0"], ["haut", "9.5"], ["milieu", "5"]]
    assert lignes(e["cle_retiree"], "seuils") == [["bas", "1"], ["haut", "9.5"], ["milieu", "5"]] and saisie(e["cle_retiree"], "seuils") is None
    assert saisie(e["sert_deja"], "seuils") == ["haut", "Cette clé sert déjà."] and lignes(e["renommee"], "seuils") == [["haut", "9.5"], ["milieu", "5"], ["zéro", "1"]]
    # Des lignes fixes : rien n'en ajoute, rien n'en retire ; les cases se règlent. Un tableur grisé montre, et ne se règle pas.
    assert lignes(e["fixe"], "fixe") == [["un"], ["DEUX"]] and choix(e["fixe"], "fixe") == "1.0"
    assert lignes(e["gris"], "gris") == [["un"], ["DEUX"]] and e["gris"]["tables"]["gris"]["at"][0] == -1 and e["gris"]["focus"] == ""
    assert lue(p, "seuils") == '{"haut": 9.5, "milieu": 5, "zéro": 1}' and lue(p, "grille") == "[[3, 0], [6, 0]]" and lue(p, "mots") == '["un", "DEUX"]' and lue(p, "chemins") == '["un", "deux", ""]'
    assert lue(p, "voies").count("nom:") == 3 and lue(p, "voies").startswith('[{nom: "Pompe", valeur: -3.25')


@a_l_ecran
def test_choisir_des_cases(jeu):
    """Un clic choisit une case ; tirer, Maj et un clic, Maj et une flèche étendent le choix ; un rang, un titre choisissent
    leur ligne, leur colonne ; le coin et Ctrl+A, tout. Les flèches s'arrêtent aux bords, Ctrl et une flèche y mènent, comme
    Origine, Fin, Page précédente et Page suivante. Ce qu'on a choisi reste en vue, et reste choisi quand le programme change
    le tableau. Un indicateur se parcourt de même, et ne se règle pas."""
    pas = [("Gauche", "1.0"), ("Gauche", "1.0"), ("Fin", "1.5"), ("Droite", "1.5"), ("Début", "1.0"), ("Ctrl+Bas", "2.0"), ("Bas", "2.0"), ("Ctrl+Droite", "2.5"), ("Ctrl+Haut", "0.5"), ("Ctrl+Début", "0.0"),
           ("Ctrl+Fin", "2.5"), ("PagePréc", "0.5"), ("PageSuiv", "2.5")]
    p = jeu("""
        clic:voies/1/1
        etat:une
        clic:Maj+voies/2/2@0.05,0.1
        etat:quatre
        touche:Maj+Haut
        touche:Maj+Haut
        touche:Maj+Gauche
        etat:autres
        touche:Échap
        etat:repli
        appuyer:voies/0/0
        survol:voies/1/1
        lacher
        etat:tirees
        appuyer:voies/rang/1
        survol:voies/rang/2
        lacher
        etat:rangs
        clic:voies/titre/3
        etat:colonne
        clic:Maj+voies/titre/4
        etat:colonnes
        clic:voies/coin
        etat:coin
        clic:voies/0/1
        touche:Ctrl+A
        etat:tout
        clic:voies/1/1
        """ + "\n".join(f"touche:{t}\netat:pas{k}" for k, (t, _) in enumerate(pas)) + """
        touche:Ctrl+Début
        etat:retour
        clic:voies/2/1
        ecrire
        etat:deux
        touche:Tab
        etat:indicateur
        touche:Droite
        taper:x
        touche:Suppr
        touche:Inser
        touche:Entrée
        touche:Ctrl+Suppr
        etat:lu
        touche:Tab
        etat:suivant
        fermer
    """, valeurs=[{"voies": VOIES}, {"voies": {k: v[:2] for k, v in VOIES.items()}}])
    vu = lambda n, nom="voies": choix(p.etat(n), nom)  # noqa: E731
    assert [vu(n) for n in ("une", "quatre", "autres", "repli", "tirees", "rangs", "colonne", "colonnes", "coin", "tout")] == [
        "1.1", "1.1-2.2", "1.1-0.1", "1.1", "0.0-1.1", "lignes 1-2", "colonnes 3-3", "colonnes 3-4", "0.0-2.5", "0.0-2.5"]
    assert [vu(f"pas{k}") for k in range(len(pas))] == [la for _, la in pas]
    # « origine », tout à droite, est venue en vue ; et le défilement suit le retour.
    assert p.etat("pas2")["tables"]["voies"]["scroll"][0] > 0 == p.etat("pas4")["tables"]["voies"]["scroll"][0] and p.etat("retour")["tables"]["voies"]["scroll"] == [0, 0]
    # Le programme change le tableau : ce qu'on avait choisi reste sur ce qui existe encore.
    assert lignes(p.etat("deux"), "voies") == CASES[:2] and vu("deux") == "1.1" and p.etat("deux")["focus"] == "voies"
    # La touche Tab passe le tableur d'un pas. Un indicateur se parcourt aussi, et ne se règle pas.
    assert p.etat("indicateur")["focus"] == "lues" and vu("indicateur", "lues") == "0.0" and p.etat("indicateur")["focusVisible"] is True
    assert vu("lu", "lues") == "0.1" and [x[2] for x in lignes(p.etat("lu"), "lues")] == ["Moteur", "Pompe"] and saisie(p.etat("lu"), "lues") is None
    assert p.etat("suivant")["focus"] == "grille" and [x for x in p.reglages if not x.startswith("arrêter")] == []


# Ce qu'on colle dans un tableur, et où : [le texte tel qu'un autre programme le met au presse-papiers, la variable, sa
# ligne, sa colonne]. Des nombres à la française, à l'anglaise, dans d'autres bases ; des vrais et des faux de toute sorte ; des
# noms d'énumération ; des cases entre guillemets, des lignes de toutes les façons ; ce qui ne convient pas ; trop, pas assez.
COLLES = [
    ("Four\tbeaucoup\toui\tArrêt\n« deux »\t1 234,5\tpeut-être\tEn panne", "voies", 0, 0), ("7", "voies", 1, 1), ("a\tb\tc\td\te\tf\tg\th", "voies", 2, 3), ("un\ndeux\ntrois\nquatre\ncinq", "voies", 1, 0),
    ("true\nFAUX\n1\n0\nnon\nx", "voies", 0, 2), ("Manuel\nauto\n2\nMANUEL", "voies", 0, 3), ("2,0\n2,5\n-1\n99999999999\n0b11", "voies", 0, 4), ("{x: 1}\n3", "voies", 0, 5),
    ("1,5\t2.5\t1.234,5\n1,234.5\t-3e2\t0x1F", "grille", 0, 0), ("1\t2\n3\t4\n5\t6\n", "grille", 1, 2), ("\t\n\t", "grille", 0, 1), ("9\r\n8\r\n7", "grille", 0, 0), ("+4\t٣\t1_000", "grille", 1, 0),
    ("0b101\t0o17\t-0x1F\n0xG\t.5\t5.", "grille", 0, 0), ("1\u202f000\t-Infinity\t1e999", "grille", 0, 0),
    ('"une\ndeux"\t"a ""b"" c"\nseule', "lignes", 0, 0), ("un\r\ndeux\r\n", "lignes", 1, 0), ("\n\nfin", "lignes", 0, 0), ("  blancs  \ttrop", "lignes", 1, 0), ("ÉÀœ€\u00a0😀", "lignes", 0, 0),
    ("bas\t7\nneuve\t8\nbas\t9", "seuils", 0, 0), ("x\ty\nhaut\t2", "seuils", 1, 0), ("5\n6\n7", "seuils", 0, 1), ("haut", "seuils", 0, 0), ("\t3", "seuils", 1, 0),
]


@a_l_ecran
def test_coller_ce_qu_un_autre_programme_a_copie(jeu):
    """Ce qu'un collage fait d'un tableur : ce qu'en fait la page (parseCells et pasteCells, web/js/table.js, joués par Node),
    pour vingt-cinq textes venus d'ailleurs. Un nombre à la française ou à l'anglaise, un vrai de toute sorte, un nom
    d'énumération, un texte de plusieurs lignes entre guillemets y sont compris ; une case qui ne prend pas ce qu'on y colle
    garde sa valeur, le tableau grandit s'il le faut, et le pied compte ce qui est resté de côté. Le texte vient du
    presse-papiers du système : un champ de texte de la fenêtre l'y a mis, et chaque collage part des mêmes valeurs."""
    types_ = {"voies": "Voie[]", "grille": "f64[][]", "seuils": "dict<string,f64>", "lignes": "string[]"}
    valeurs = {"voies": VOIES, "grille": [[1, 2, 3], [4, 5.5, 6]], "lignes": ["un", "deux"], "seuils": {"cles": ["bas", "haut"], "valeurs": [1, 9.5]}}
    modes = ["Arrêt", "Manuel", "Auto"]
    depart = {**valeurs, "seuils": {"bas": 1, "haut": 9.5},
              "voies": [{"nom": n, "val": v, "act": a, "mode": modes.index(m), "rang": r, "or": {"x": x, "y": y}} for n, v, a, m, r, x, y in zip(*(VOIES[k] for k in ("nom", "valeur", "active", "mode", "rang", "x", "y")))]}
    elements = [{"id": "voies", "kind": "table", "var": "voies", "x": 10, "y": 10, "w": 740, "h": 180}, {"id": "grille", "kind": "table", "var": "grille", "x": 10, "y": 200, "w": 400, "h": 130},
                {"id": "seuils", "kind": "table", "var": "seuils", "x": 10, "y": 340, "w": 300, "h": 130}, {"id": "lignes", "kind": "table", "var": "lignes", "x": 420, "y": 200, "w": 330, "h": 130},
                {"id": "texte", "kind": "text", "var": "texte", "x": 420, "y": 340, "w": 330, "h": 90, "lines": 3}, {"id": "marque", "kind": "field", "var": "marque", "x": 20, "y": 480}]
    # Un clic sur les pas de « marque » sépare, dans ce que le programme dit avoir reçu, un collage du suivant.
    p = jeu("\n".join(f"""
        ecrire
        clic:marque/plus
        clic:texte
        touche:Ctrl+A
        touche:Ctrl+C
        clic:{variable}/{r}/{c}@0.1,0.2
        touche:Ctrl+V
        etat:colle{k}""" for k, (_, variable, r, c) in enumerate(COLLES)) + "\nfermer", elements=elements, valeurs=[{}, *({**valeurs, "texte": texte} for texte, *_ in COLLES)])
    recus = [[]]
    for x in p.reglages:
        nom, valeur = x.split(" = ", 1)
        recus.append([]) if nom == "marque" else recus[-1].append((nom, json.loads(valeur)))
    assert recus[0] == [] and len(recus) == len(COLLES) + 1 and all(len(x) <= 1 for x in recus[1:-1])
    page = de_la_page("import { columnsOf, parseCells, pasteCells } from './web/js/table.js';",
                      "({ texte, type, value, r, c }) => pasteCells(type, value, r, c, parseCells(texte), columnsOf(type, value, champs, {}), champs, { grow: true })",
                      [{"texte": texte, "type": types_[variable], "value": depart[variable], "r": r, "c": c} for texte, variable, r, c in COLLES])
    for k, ((texte, variable, r, c), dite) in enumerate(zip(COLLES, page, strict=True)):
        attendue = dite["value"]
        if variable == "voies":                                  # la page garde l'identifiant d'une énumération ; le programme, sa valeur
            attendue = [{**v, "mode": int(v["mode"][1]) if isinstance(v["mode"], str) else v["mode"]} for v in attendue]
        recu = [x for x in recus[k + 1] if x[0] == variable]
        assert (recu[0][1] if recu else depart[variable]) == attendue, texte
        rates, trop = dite["wrong"], dite["more"]
        note = [f"{rates} case{'s' * (rates > 1)} n'{'ont' if rates > 1 else 'a'} pas pris ce qu'on y collait."] * (rates > 0) + [f"{trop} ligne{'s' * (trop > 1)} de trop : ce tableau garde les siennes."] * (trop > 0)
        vu = p.etat(f"colle{k}")
        assert vu["tables"][variable]["note"] == " ".join(note), texte
        # Tout ce qu'on a collé est choisi ; pas dans un dictionnaire, où une clé collée a pu changer de rang.
        seule = variable == "seuils" or (dite["rows"] <= 1 and dite["cols"] <= 1)
        assert choix(vu, variable) == (f"{r}.{c}" if seule else f"{r}.{c}-{r + dite['rows'] - 1}.{c + max(1, dite['cols']) - 1}"), texte


@a_l_ecran
def test_copier_et_couper(jeu, tableurs, ecran, tmp_path):  # noqa: F811
    """Ctrl+C met au presse-papiers ce qu'on a choisi, une ligne par ligne et une tabulation entre deux cases : un tableur
    ordinaire le lit, et la fenêtre lit le sien. Les nombres prennent la virgule d'un poste qui l'écrit ; une case de
    plusieurs lignes va entre guillemets. Ctrl+X copie, puis rend aux cases leur valeur de départ ; un indicateur se copie,
    et ne se coupe ni ne se colle. Dans une saisie, c'est son texte qui se copie. Ce qu'on copie dans un programme se colle
    dans un autre."""
    copies = """
        clic:voies/0/0
        clic:Maj+voies/1/3
        touche:Ctrl+C
        clic:texte
        touche:Ctrl+V
        touche:Tab
        etat:copie
        clic:voies/0/0
        clic:Maj+voies/0/1
        touche:Ctrl+X
        etat:coupe
        clic:lignes/0/0
        touche:Ctrl+A
        touche:Ctrl+C
        clic:texte
        touche:Ctrl+A
        touche:Ctrl+V
        touche:Tab
        etat:guillemets
        clic:lignes/0/0
        touche:Ctrl+V
        etat:rendues
        double:grille/1/1
        touche:Ctrl+A
        touche:Ctrl+C
        touche:Échap
        clic:lignes/1/0
        touche:Ctrl+V
        clic:lues/1/2
        touche:Ctrl+X
        touche:Ctrl+V
        etat:indicateur
        clic:lignes/2/0
        touche:Ctrl+V
        etat:un_nom
        clic:voies/2/0
        clic:Maj+voies/2/1
        touche:Ctrl+C
        clic:ligne
        touche:Ctrl+A
        touche:Ctrl+V
        touche:Entrée
        etat:une_ligne
        fermer
    """
    elements = [{**t, "w": 600} if t["id"] == "voies" else {**t, "w": 300} if t["id"] == "grille" else t for t in TABLEURS if t["id"] in ("voies", "lues", "grille")] + [
        {"id": "lignes", "kind": "table", "var": "lignes", "x": 490, "y": 180, "w": 250, "h": 110}, {"id": "texte", "kind": "text", "var": "texte", "x": 340, "y": 330, "w": 400, "h": 100, "lines": 3},
        {"id": "ligne", "kind": "field", "var": "texte", "x": 340, "y": 440, "w": 300}]
    valeurs = [{"voies": VOIES, "lignes": ["une\ndeux", 'a\tb "c"', "simple"]}]
    p = jeu(copies, elements=elements, valeurs=valeurs, env={"FILAIRE_BUREAU_VIRGULE": "0"})
    assert p.etat("copie")["said"]["texte"] == "Moteur\t12.5\tvrai\tAuto\nPompe\t-3.25\tfaux\tManuel"
    assert lignes(p.etat("coupe"), "voies") == [["", "0", "vrai", "Auto", "1", "{x: 1, y: 2}"], *CASES[1:]] and choix(p.etat("coupe"), "voies") == "0.0-0.1"
    assert p.etat("guillemets")["said"]["texte"] == '"une\ndeux"\n"a\tb ""c"""\nsimple' and lignes(p.etat("rendues"), "lignes") == [["une ↵ deux"], ["a", 'b "c"'], ["simple"]]
    assert lignes(p.etat("indicateur"), "lues")[:2] == [["vrai", "0.00", "", "Auto", "1"], ["faux", "-3.25", "Pompe", "Manuel", "2"]] and p.etat("indicateur")["tables"]["lues"]["note"] == ""
    assert lignes(p.etat("un_nom"), "lignes") == [["une ↵ deux"], ["5.5"], ["Pompe"]] and lue(p, "grille") == "[[1, 2, 3], [4, 5.5, 6]]"
    assert p.etat("une_ligne")["said"]["ligne"] == "Vanne\t1000" and p.etat("une_ligne")["focus"] == "ligne" and not any(x.startswith("voies lu") for x in p.reglages)
    # Un poste qui écrit la virgule copie avec elle, et la relit.
    p = jeu(copies[:copies.index("etat:copie")] + "etat:copie\nclic:grille/0/0\ntouche:Ctrl+V\netat:collee\nfermer", elements=elements, valeurs=valeurs, env={"FILAIRE_BUREAU_VIRGULE": "1"})
    assert p.etat("copie")["said"]["texte"] == "Moteur\t12,5\tvrai\tAuto\nPompe\t-3,25\tfaux\tManuel" and lignes(p.etat("collee"), "grille") == [["1", "12.5", "3", "0"], ["4", "-3.25", "6", "0"]]
    # D'un programme à l'autre, par le presse-papiers du système : le premier reste ouvert le temps que le second y lise.
    for nom in ("un", "deux"):
        (tmp_path / nom).mkdir()
        (tmp_path / nom / "valeurs.json").write_text(json.dumps({"0": {"voies": VOIES}}), encoding="utf-8")
    vue_ = {**json.loads(json.dumps(tableurs.vue)), "items": [*elements, FAIT]}
    un = Lance(ecran, tmp_path / "un", tableurs.exe, "voir:fait=0\nclic:voies/1/0\nclic:Maj+voies/2/1\ntouche:Ctrl+C\netat:copie\nvoir:#titre=jamais", vue=vue_)
    un.etat("copie")
    deux = joue(ecran, tmp_path / "deux", tableurs.exe, "voir:fait=0\nclic:voies/0/0\ntouche:Ctrl+V\netat:colle\nfermer", vue=vue_)
    un.tue()
    un.finit(manques=True)
    assert [x[:2] for x in lignes(deux.etat("colle"), "voies")] == [["Pompe", "-3.25"], ["Vanne", "1000"], ["Vanne", "1000"]] and choix(deux.etat("colle"), "voies") == "0.0-1.1"


@a_l_ecran
@pytest.mark.parametrize("echelle", [1, 1.5])
def test_la_largeur_d_une_colonne(jeu, echelle):
    """Tirer le bord d'un titre règle la largeur de sa colonne ; deux appuis de suite la lui rendent. Une fenêtre qui met sa
    vue à l'échelle n'y change rien : la souris règle ce qu'on voit, et choisit la case qu'elle touche. Le programme change le
    tableau : la largeur tirée reste. Elle ne descend pas sous 24 px."""
    p = jeu(f"""
        taille:{int(760 * echelle)}x{int(520 * echelle)}
        attendre:200
        etat:depart
        appuyer:voies/bord/0
        glisser:{int(60 * echelle)},0
        lacher
        etat:tiree
        ecrire
        etat:reste
        attendre:600
        double:voies/bord/0
        etat:rendue
        attendre:600
        appuyer:voies/bord/1
        glisser:{int(-200 * echelle)},0
        lacher
        etat:etroite
        appuyer:voies/0/1
        survol:voies/1/3
        lacher
        etat:choisies
        fermer
    """, valeurs=[{"voies": VOIES}, {"voies": {k: v[:2] for k, v in VOIES.items()}}], vue_={"fit": "scale"})
    largeurs = {n: [c["w"] for c in p.etat(n)["tables"]["voies"]["cols"]] for n in ("depart", "tiree", "reste", "rendue", "etroite")}
    assert p.etat("depart")["scale"] == echelle and p.etat("reste")["tables"]["voies"]["rows"] == [0, 1]
    assert largeurs == {"depart": [100, 78, 62, 90, 64, 130], "tiree": [160, 78, 62, 90, 64, 130], "reste": [160, 78, 62, 90, 64, 130], "rendue": [100, 78, 62, 90, 64, 130], "etroite": [100, 24, 62, 90, 64, 130]}
    assert choix(p.etat("choisies"), "voies") == "0.1-1.3" and [x for x in p.reglages if x.startswith("voies")] == []


# --- le tableur et le diagramme ---------------------------------------------------------------------------------------------

@a_l_ecran
def test_une_saisie_tient_quand_le_programme_change_le_tableau(jeu):
    """Le programme écrit dans la variable qu'on est en train de régler : la saisie reste ouverte sur sa case, ce qu'elle
    contient avec ; validée, elle ne change que sa case, dans le tableau du moment. Sa ligne n'est plus là : la saisie est
    abandonnée, et le tableau reste ce que le programme en a fait. Dans un dictionnaire, elle suit sa clé."""
    quatre = {k: [*v, v[0]] for k, v in VOIES.items()}
    p = jeu("""
        clic:voies/1/1
        taper:9
        ecrire
        etat:tient
        taper:5
        touche:Entrée
        etat:validee
        double:voies/3/0
        ecrire
        etat:abandonnee
        clic:seuils/1/1
        taper:7
        ecrire
        etat:suit
        touche:Entrée
        etat:cle
        fermer
    """, valeurs=[{"voies": VOIES}, {"voies": quatre}, {"voies": {k: v[:1] for k, v in VOIES.items()}}, {"seuils": {"cles": ["alpha", "bas", "haut"], "valeurs": [0, 1, 9.5]}}])
    tient, validee, abandonnee = p.etat("tient"), p.etat("validee"), p.etat("abandonnee")
    assert saisie(tient, "voies") == ["9", ""] and len(lignes(tient, "voies")) == 4 and tient["focus"] == "voies/saisie"
    assert [x[:2] for x in lignes(validee, "voies")] == [["Moteur", "12.5"], ["Pompe", "95"], ["Vanne", "1000"], ["Moteur", "12.5"]] and choix(validee, "voies") == "2.1"
    assert saisie(abandonnee, "voies") is None and choix(abandonnee, "voies") == "0.0" and lignes(abandonnee, "voies") == CASES[:1] and abandonnee["focus"] == "voies"
    assert saisie(p.etat("suit"), "seuils") == ["7", ""] and p.etat("suit")["tables"]["seuils"]["entry"]["row"] == 2
    assert lignes(p.etat("cle"), "seuils") == [["alpha", "0"], ["bas", "1"], ["haut", "7"]] and lue(p, "seuils") == '{"alpha": 0, "bas": 1, "haut": 7}'
    assert lue(p, "voies").count("nom:") == 1


@a_l_ecran
def test_le_programme_ecrit_pendant_un_clic(jeu):
    """Un diagramme peut écrire à chaque tour le tableau que la fenêtre montre en commande. Un clic ne s'y perd pas : le bouton
    qui ajoute une ligne, la croix qui en retire une valent encore quand on relâche, le tableau récrit entre les deux ; et ce
    qu'on choisissait en tirant continue. Relâché ailleurs, un bouton ne fait rien."""
    p = jeu("""
        appuyer:chemins/ajouter
        ecrire
        lacher
        etat:ajoutee
        ecrire
        survol:chemins/0/0
        appuyer:chemins/retirer/0
        ecrire
        lacher
        etat:retiree
        appuyer:chemins/ajouter
        survol:chemins/0/0
        lacher
        etat:ailleurs
        ecrire
        appuyer:chemins/0/0
        ecrire
        survol:chemins/2/0
        lacher
        etat:tirees
        fermer
    """, valeurs=[{"chemins": ["un"]}, {"chemins": ["deux"]}, {"chemins": ["trois", "quatre"]}, {"chemins": ["cinq", "six"]}, {"chemins": ["a", "b", "c"]}, {"chemins": ["d", "e", "f"]}])
    assert lignes(p.etat("ajoutee"), "chemins") == [["deux"], [""]] and lignes(p.etat("retiree"), "chemins") == [["six"]] == lignes(p.etat("ailleurs"), "chemins")
    assert lignes(p.etat("tirees"), "chemins") == [["d"], ["e"], ["f"]] and choix(p.etat("tirees"), "chemins") == "0.0-2.0"
    assert p.reglages[:2] == ['chemins = ["deux",""]', 'chemins = ["six"]'] and len(p.reglages) == 3


@a_l_ecran
def test_un_long_tableau(jeu):
    """Vingt mille lignes : la fenêtre ne dessine que celles qu'on voit ; Ctrl+Fin mène à la dernière, une case s'y règle, et
    le défilement garde sa place quand le programme change le tableau. Un indicateur réglé pour suivre la dernière ligne la
    garde en vue quand le programme en ajoute, tant qu'on ne l'a pas fait défiler vers le haut. Tirer au-delà d'un bord fait
    défiler ce qu'on choisit."""
    grille = [[r, r / 2] for r in range(20000)]
    suite = lambda n: [f"ligne {k}" for k in range(n)]  # noqa: E731
    p = jeu("""
        etat:haut
        clic:grille/0/1
        touche:Ctrl+Fin
        etat:bout
        taper:3
        touche:Entrée
        etat:reglee
        ecrire
        etat:autre
        ecrire
        etat:suivie
        survol:suite/39/0
        molette:-20
        etat:remontee
        ecrire
        etat:reste
        molette:200
        ecrire
        etat:reprise
        appuyer:grille/19998/0
        glisser:0,-200
        attendre:500
        lacher
        etat:tiree
        fermer
    """, valeurs=[{"grille": grille}, {"grille": [[r, 0] for r in range(20000)]}, {"chemins": suite(40)}, {"chemins": suite(50)}, {"chemins": suite(60)}])
    vu = lambda n, nom: p.etat(n)["tables"][nom]  # noqa: E731
    assert vu("haut", "grille")["rows"][0] == 0 and vu("haut", "grille")["rows"][1] <= 5
    assert p.etat("haut")["zones"]["grille/coin"][2] - p.etat("haut")["zones"]["grille/coin"][0] == 54                   # cinq chiffres
    assert vu("bout", "grille")["at"] == [19999, 1] and vu("bout", "grille")["rows"][1] == 19999 and vu("bout", "grille")["rows"][1] - vu("bout", "grille")["rows"][0] <= 5
    assert json.loads(next(x for x in p.reglages if x.startswith("grille"))[9:])[19999] == [19999, 3]
    # Le défilement ne bouge pas quand le programme récrit le tableau.
    assert vu("reglee", "grille")["scroll"][1] > 470000 and vu("autre", "grille")["scroll"] == vu("reglee", "grille")["scroll"] and vu("autre", "grille")["at"] == [19999, 1]
    # Suivre la dernière ligne, puis non, puis de nouveau quand on est revenu en bas.
    assert vu("suivie", "suite")["rows"][1] == 39 and vu("remontee", "suite")["rows"][1] < 39 and vu("reste", "suite")["scroll"] == vu("remontee", "suite")["scroll"] and vu("reprise", "suite")["rows"][1] == 59
    # Tirée plus haut que le tableur : il défile, et le choix le suit.
    assert vu("tiree", "grille")["at"] == [19998, 0] and vu("tiree", "grille")["to"][0] < 19990 and vu("tiree", "grille")["scroll"][1] < vu("autre", "grille")["scroll"][1]


@a_l_ecran
def test_ce_qui_met_fin_a_une_saisie(jeu):
    """Une saisie ouverte, et le diagramme grise le tableur, le cache, montre une boîte de dialogue ou un autre onglet : elle
    est prise, comme par un clic ailleurs, et n'en revient pas. Ce qui ne convenait pas est abandonné ; une liste dépliée se
    referme sans choisir. Le programme finit, ou l'on ferme la fenêtre : elle est perdue, comme toute saisie."""
    voies = {"id": "voies", "kind": "table", "var": "voies", "x": 20, "y": 10, "w": 620, "h": 150}
    dans = [{"id": "onglets", "kind": "tabs", "var": "page", "x": 20, "y": 180, "w": 420, "h": 250, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
            {"id": "grille", "kind": "table", "var": "grille", "in": "onglets", "page": "un", "x": 10, "y": 10, "w": 380, "h": 150}]
    cas = [("grise", {"grise": True}, {"grise": False}), ("cache", {"cache": True}, {"cache": False})]
    for nom, avant, apres in cas:
        p = jeu(f"""
            clic:voies/0/1
            taper:77
            ecrire
            etat:prise
            capture:prise
            ecrire
            etat:revenue
            touche:Entrée
            taper:x
            double:voies/1/3
            ecrire
            etat:liste
            ecrire
            double:voies/0/1
            taper:rien
            ecrire
            etat:perdue
            fermer
        """, elements=[voies], valeurs=[{"voies": VOIES}, avant, apres, avant, apres, avant])
        prise, revenue, liste, perdue = (p.etat(n) for n in ("prise", "revenue", "liste", "perdue"))
        assert prise["focus"] == "" and saisie(revenue, "voies") is None and lignes(revenue, "voies")[0][1] == "77" and revenue["focus"] == "", nom
        assert not any(z.startswith("voies/choix") for z in liste["zones"]) and [x.split(" = ")[0] for x in p.reglages] == ["voies", "arrêter"], (nom, p.reglages)
        assert "valeur: 77" in lue(p, "voies") and lue(p, "voies").count("mode: Manuel") == 1
        assert prise["looks"] == {"voies": {"dimmed": nom == "grise", "invisible": nom == "cache", "flat": nom == "grise"}} and revenue["looks"] == {} and perdue["focus"] == ""
    # Une boîte de dialogue, puis un onglet qui s'en va sous la saisie.
    p = jeu("""
        clic:voies/0/1
        taper:77
        ecrire sans attendre
        voir:#boite~Prêt
        attendre:100
        etat:boite
        touche:Entrée
        voir:fait=1
        clic:grille/0/0
        taper:5
        ecrire
        etat:autre_onglet
        ecrire
        etat:retour
        fermer
    """, elements=[voies, *dans], valeurs=[{"voies": VOIES}, {"boite": "Prêt ?"}, {"page": 1}, {"page": 0}])
    assert lignes(p.etat("boite"), "voies")[0][1] == "77" and saisie(p.etat("boite"), "voies") is None and p.etat("boite")["dialog"]
    assert "grille" not in p.etat("autre_onglet")["zones"] and p.etat("autre_onglet")["focus"] == "" and lignes(p.etat("retour"), "grille")[0][0] == "5" and saisie(p.etat("retour"), "grille") is None
    # Le programme finit : plus rien ne se règle ; la fenêtre reste, et montre.
    p = jeu("""
        clic:voies/0/1
        taper:77
        ecrire sans attendre
        voir:#fin=1
        etat:fini
        double:voies/1/1
        etat:apres
        fermer
    """, elements=[voies], valeurs=[{"voies": VOIES}, {"fin": True}])
    assert lignes(p.etat("fini"), "voies") == CASES and saisie(p.etat("fini"), "voies") is None and saisie(p.etat("apres"), "voies") is None and p.reglages == []
    assert "valeur: 12.5" in lue(p, "voies")


# --- l'arbre --------------------------------------------------------------------------------------------------------------------

# Ce que montre la fenêtre des essais de l'arbre : « plan », dessiné dans sa fiche, règle « choix » ; « suivi » montre « choix
# lu » parmi les branches que donne « chemins » ; « large » règle aussi « choix », parmi les mêmes, tout ouvert ; « points », où
# un point sépare les étages, a de plus grandes lettres ; « gris », grisé ; « nom » dit la branche que le diagramme a lue.
ARBRES = [
    {"id": "large", "kind": "tree", "var": "choix", "x": 20, "y": 10, "w": 220, "h": 270, "more": ["chemins"], "unfolded": True, "label": "Tout ouvert"},
    {"id": "points", "kind": "tree", "var": "luchoix", "x": 260, "y": 10, "w": 220, "h": 130, "more": ["lignes"], "sep": ".", "size": 16},
    {"id": "gris", "kind": "tree", "var": "choix", "x": 260, "y": 160, "w": 220, "h": 100, "nodes": ARBRE, "dimmed": True},
    {"id": "plan", "kind": "tree", "var": "choix", "x": 500, "y": 10, "w": 240, "h": 180, "nodes": ARBRE},
    {"id": "suivi", "kind": "tree", "var": "luchoix", "x": 500, "y": 200, "w": 240, "h": 270, "more": ["chemins"]},
    {"id": "nom", "kind": "field", "var": "luchoix", "x": 20, "y": 480, "w": 200},
]
DESSIN = ["▾ Moteur", "  · Vitesse", "  · Couple", "▸ Pompe", "· Journal"]
CHEMINS = ["Moteur/Vitesse", "Moteur/Couple", "Pompe/Débit", "Pompe / Pression / Amont", "Pompe/Pression/Aval", "Journal", "constructor", "Moteur"]


def branches(e, nom):
    """Les lignes que montre un arbre, dites comme dans tests/test_ui_vue_arbre.py : leur étage, « ▾ » ou « ▸ » pour une branche
    ouverte ou refermée, « · » pour celle qui n'en contient pas, leur titre ; « ● » : c'est elle que le diagramme a lue ;
    « ◻ » : le repère du clavier y est."""
    arbre, dits = e["trees"][nom], e["said"][nom].split("\n")
    return ["  " * (x["level"] - 1) + {True: "▾ ", False: "▸ ", None: "· "}[x["open"]] + t.strip() + " ●" * (x["id"] == e["said"]["nom"]) + " ◻" * (x["id"] == arbre["at"])
            for x, t in zip(arbre["lines"], dits, strict=True)] if arbre["lines"] else []


@pytest.fixture
def arbres(jeu):
    """Joue un scénario dans la fenêtre des arbres."""
    return lambda scenario, valeurs=({},), elements=ARBRES, **options: jeu(scenario, elements=elements, valeurs=valeurs, **options)


@a_l_ecran
def test_ce_que_la_fenetre_dessine_d_un_arbre(arbres):
    """Une ligne par branche qu'on voit, dans l'ordre de la fiche : « Moteur » est ouvert au départ, « Pompe » non ; chaque étage
    est décalé de 16 px, une branche qui en contient d'autres a son chevron. Une branche sans titre montre son nom. Un arbre
    dont la variable n'a encore donné aucune branche le dit. Les lignes ont 24 px ; plus avec de plus grandes lettres."""
    p = arbres("""
        etat:avant
        clic:plan/3/repere
        clic:plan/5/repere
        etat:ouvert
        fermer
    """)
    avant, ouvert = p.etat("avant"), p.etat("ouvert")
    assert branches(avant, "plan") == DESSIN == branches(avant, "gris") and branches(avant, "suivi") == [] == branches(avant, "large") and avant["said"]["suivi"] == "aucune branche"
    assert branches(avant, "points") == ["· un", "· deux"]
    assert branches(ouvert, "plan")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval", "· Journal"]
    # Le trait de la commande a 2 px, celui d'un indicateur 1 ; leur libellé, 20 px au-dessus.
    z = ouvert["zones"]
    debut = lambda nom, k: z[f"{nom}/{k}"][0] - next(e["x"] for e in ARBRES if e["id"] == nom)  # noqa: E731
    assert [debut("plan", k) for k in (0, 1, 6)] == [22, 38, 54] and [z[f"plan/{k}"][1] - z["plan/0"][1] for k in (1, 6)] == [24, 144]
    assert avant["zones"]["points/1"][1] - avant["zones"]["points/0"][1] == 29 and ("plan/1/repere" in z, "plan/3/repere" in z) == (False, True)


@a_l_ecran
def test_choisir_une_branche(arbres):
    """Un clic sur le titre d'une branche la choisit : le diagramme reçoit son nom, et les autres arbres de la même variable la
    montrent. Son chevron l'ouvre ou la referme, sans la choisir ; un double-clic sur son titre aussi. Une branche grisée se
    voit et ne se choisit pas ; celles qu'elle contient, si. Refermer celle qui contient la branche choisie n'y change rien.
    Les mêmes gestes, les mêmes réponses que dans la page (tests/test_ui_vue_arbre.py)."""
    p = arbres("""
        clic:plan/1
        voir:nom=vitesse
        etat:choisie
        clic:plan/2
        attendre:60
        etat:grisee
        clic:plan/3/repere
        etat:ouverte
        attendre:500
        double:plan/5
        voir:nom=pression
        etat:double
        clic:plan/3/repere
        etat:refermee
        clic:plan/3/repere
        etat:rouverte
        clic:gris@0.2,0.1
        attendre:60
        etat:fin
        fermer
    """)
    vu = lambda nom, arbre="plan": branches(p.etat(nom), arbre)  # noqa: E731
    assert vu("choisie") == ["▾ Moteur", "  · Vitesse ● ◻", "  · Couple", "▸ Pompe", "· Journal"] == vu("choisie", "gris")
    assert vu("grisee")[1:3] == ["  · Vitesse ●", "  · Couple ◻"]
    assert vu("ouverte") == ["▾ Moteur", "  · Vitesse ●", "  · Couple ◻", "▾ Pompe", "  · Débit", "  ▸ Pression", "· Journal"]
    assert vu("double")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression ● ◻", "    · amont", "    · aval", "· Journal"]
    assert vu("refermee") == ["▾ Moteur", "  · Vitesse", "  · Couple", "▸ Pompe ◻", "· Journal"]
    assert vu("rouverte")[3:] == ["▾ Pompe ◻", "  · Débit", "  ▾ Pression ●", "    · amont", "    · aval", "· Journal"]
    assert p.reglages == ['choix = "vitesse"', 'choix = "pression"', "arrêter = true"] and lue(p, "choix") == "pression" and p.etat("fin")["said"]["nom"] == "pression"


@a_l_ecran
def test_un_arbre_au_clavier(arbres):
    """La touche Tab passe l'arbre d'un pas ; le repère y est sur la branche choisie, sinon sur la première. Haut et bas vont
    d'une ligne à l'autre et choisissent la branche, sauf une grisée ; droite ouvre une branche puis y entre ; gauche la
    referme, ou remonte à celle qui la contient ; Origine et Fin vont aux bouts. Des lettres mènent à la branche dont le
    titre commence par elles, sans accent ni majuscule ; « * » ouvre toutes ses voisines. Un indicateur se parcourt, et ne se
    règle pas. Les mêmes touches, les mêmes réponses que dans la page."""
    p = arbres("""
        touche:Tab
        touche:Tab
        touche:Tab
        etat:arrive
        touche:Bas
        voir:nom=vitesse
        etat:bas
        touche:Bas
        attendre:60
        etat:grisee
        touche:Bas
        touche:Droite
        voir:nom=pompe
        etat:ouverte
        touche:Droite
        voir:nom=debit
        touche:Droite
        attendre:60
        etat:feuille
        touche:Bas
        touche:Droite
        touche:Fin
        voir:nom=journal
        etat:bout
        touche:Haut
        touche:Gauche
        voir:nom=pression
        touche:Gauche
        etat:refermee
        touche:Gauche
        touche:Gauche
        touche:Gauche
        voir:nom=pompe
        etat:racine
        touche:Début
        voir:nom=moteur
        taper:jo
        voir:nom=journal
        attendre:800
        taper:m
        voir:nom=moteur
        touche:Gauche
        taper:*
        etat:toutes
        touche:PageSuiv
        voir:nom=pression
        touche:PagePréc
        voir:nom=moteur
        touche:Ctrl+Bas
        touche:Alt+Droite
        etat:pas_a_lui
        touche:Tab
        etat:suivant
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Fin
        touche:Entrée
        attendre:60
        etat:indicateur
        fermer
    """)
    vu = lambda nom, arbre="plan": branches(p.etat(nom), arbre)  # noqa: E731
    assert p.etat("arrive")["focus"] == "plan" and p.etat("arrive")["stops"] == ["large", "points", "plan", "suivi"] and vu("arrive")[0] == "▾ Moteur ◻"
    assert vu("bas")[:2] == ["▾ Moteur", "  · Vitesse ● ◻"] and vu("grisee")[1:3] == ["  · Vitesse ●", "  · Couple ◻"]
    assert vu("ouverte")[3:5] == ["▾ Pompe ● ◻", "  · Débit"] and vu("feuille")[4] == "  · Débit ● ◻"
    assert vu("bout")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval", "· Journal ● ◻"]
    assert vu("refermee")[5] == "  ▸ Pression ● ◻" and vu("racine")[3] == "▸ Pompe ● ◻"
    assert vu("toutes") == ["▾ Moteur ● ◻", "  · Vitesse", "  · Couple", "▾ Pompe", "  · Débit", "  ▸ Pression", "· Journal"] == vu("pas_a_lui")
    assert p.etat("suivant")["focus"] == "suivi" and p.etat("indicateur")["focus"] == "points" and vu("indicateur", "points") == ["· un", "· deux ◻"]
    assert lue(p, "choix") == "moteur"


@a_l_ecran
def test_les_branches_d_un_tableau(arbres):
    """Un tableau de textes donne les branches, un chemin par texte, dans l'ordre où il les nomme d'abord ; les blancs autour
    d'un morceau n'en sont pas. Le nom d'une branche est son texte tel que le tableau l'écrit : c'est lui que le diagramme
    reçoit, et lui qu'il écrit pour la montrer. Le séparateur se règle. Le programme change le tableau : ce qu'on avait
    ouvert le reste, et la branche choisie revient quand elle y revient."""
    p = arbres("""
        etat:donnees
        clic:large/6
        voir:nom~Amont
        etat:amont
        clic:large/5
        voir:nom=Pompe/Pression
        ecrire
        etat:partie
        ecrire
        etat:revenue
        clic:points/0/repere
        etat:points
        fermer
    """, valeurs=[{"chemins": CHEMINS}, {"chemins": ["Pompe/Débit", "Four/Zone 1"]}, {"chemins": ["Four/Zone 1", "Pompe/Pression/Aval"], "lignes": ["a.b", "a/c", "a.d.e"]}])
    vu = lambda nom, arbre="suivi": branches(p.etat(nom), arbre)  # noqa: E731
    assert vu("donnees", "large") == ["▾ Moteur", "  · Vitesse", "  · Couple", "▾ Pompe", "  · Débit", "  ▾ Pression", "    · Amont", "    · Aval", "· Journal", "· constructor"]
    assert vu("donnees") == ["▸ Moteur", "▸ Pompe", "· Journal", "· constructor"] and p.etat("amont")["said"]["nom"] == "Pompe / Pression / Amont"
    # L'indicateur s'est ouvert jusqu'à elle.
    assert vu("amont") == ["▸ Moteur", "▾ Pompe", "  · Débit", "  ▾ Pression", "    · Amont ● ◻", "    · Aval", "· Journal", "· constructor"]
    assert vu("partie") == ["▾ Pompe", "  · Débit", "▸ Four"] and p.etat("partie")["said"]["nom"] == "Pompe/Pression"
    assert vu("revenue") == ["▸ Four", "▾ Pompe", "  ▾ Pression ● ◻", "    · Aval"] and vu("points", "points") == ["▾ a ◻", "  · b", "  ▸ d", "· a/c"]


@a_l_ecran
def test_un_indicateur_montre_la_branche_nommee(arbres):
    """Un indicateur s'ouvre jusqu'à la branche que le diagramme nomme, et défile pour la montrer. On peut la refermer ensuite :
    tant que le diagramme ne nomme pas une autre branche, il ne se rouvre pas. Un nom qu'aucune branche ne porte n'en montre
    aucune. Une commande fait de même quand c'est le programme qui l'écrit."""
    p = arbres("""
        ecrire
        etat:montree
        clic:suivi/40/repere
        etat:refermee
        ecrire
        etat:reste
        ecrire
        etat:nulle_part
        ecrire
        etat:commande
        fermer
    """, valeurs=[{"chemins": [f"Groupe {g}/Voie {g}.{v}" for g in range(60) for v in range(6)]}, {"choix": "Groupe 40/Voie 40.4"}, {"lignes": ["x"]}, {"choix": "nulle part"}, {"choix": "aval"}])
    montree, refermee, reste = (p.etat(n) for n in ("montree", "refermee", "reste"))
    k = next(i for i, x in enumerate(montree["trees"]["suivi"]["lines"]) if x["id"] == "Groupe 40/Voie 40.4")
    haut, bas = montree["zones"]["suivi"][1::2]
    assert k == 45 and haut <= montree["zones"][f"suivi/{k}"][1] and montree["zones"][f"suivi/{k}"][3] <= bas and branches(montree, "suivi")[k] == "  · Voie 40.4 ● ◻"
    assert branches(refermee, "suivi")[40] == "▸ Groupe 40 ◻" and len(refermee["trees"]["suivi"]["lines"]) == 60 == len(reste["trees"]["suivi"]["lines"])
    assert not any("●" in x for nom in ("plan", "suivi", "large") for x in branches(p.etat("nulle_part"), nom))
    assert "    · aval ● ◻" in branches(p.etat("commande"), "plan") and p.reglages == ["arrêter = true"]


@a_l_ecran
def test_un_arbre_de_milliers_de_branches(arbres):
    """Vingt mille textes : la fenêtre n'en dessine que les lignes qu'on voit ; Fin mène à la dernière branche ; un indicateur
    s'ouvre jusqu'à elle, et la molette le parcourt."""
    p = arbres("""
        etat:haut
        touche:Tab
        touche:Fin
        voir:nom=Groupe 199/Voie 19999
        attendre:100
        etat:bout
        survol:suivi
        molette:-400
        etat:remonte
        fermer
    """, valeurs=[{"chemins": [f"Groupe {k // 100}/Voie {k}" for k in range(20000)]}])
    haut, bout, remonte = (p.etat(n) for n in ("haut", "bout", "remonte"))
    dessinees = lambda e, nom: len([z for z in e["zones"] if z.startswith(nom + "/") and not z.endswith("/repere")])  # noqa: E731
    assert 8 < dessinees(haut, "large") <= 16 and 8 < dessinees(haut, "suivi") <= 16
    assert "large/20199" in bout["zones"] and dessinees(bout, "large") <= 16 and bout["trees"]["large"]["at"] == bout["trees"]["suivi"]["at"] == "Groupe 199/Voie 19999"
    assert len(bout["trees"]["suivi"]["lines"]) == 300 and "suivi/299" in bout["zones"] and remonte["trees"]["suivi"]["scroll"] == [0, 0] and "suivi/0" in remonte["zones"]


@a_l_ecran
@pytest.mark.parametrize("theme", [0, 1], ids=["clair", "sombre"])
def test_les_couleurs_d_un_arbre(arbres, theme):
    """Dans les deux thèmes : la branche choisie teintée à la couleur du type de sa variable, celle que le pointeur désigne à
    peine grisée, le repère cerné quand le clavier est à l'arbre, une branche grisée plus pâle ; un arbre grisé perd ses
    couleurs."""
    p = arbres("""
        clic:plan/1
        voir:nom=vitesse
        capture:souris
        survol:plan/4
        attendre:60
        capture:dessus
        touche:Bas
        attendre:60
        capture:clavier
        fermer
    """, vue_={"theme": "dark"} if theme else None)
    c = themes_de_l_editeur()[theme]
    souris, dessus, clavier = (p.image(n) for n in ("souris", "dessus", "clavier"))
    choisie, survolee = melange(c["t-string"], c["surface"], 0.24), melange(c["ink"], c["surface"], 0.06)
    # Les lignes de « plan », à (500, 10) : 24 px chacune à partir de y = 32 ; le bout droit de chacune est à x = 737.
    ligne = lambda image, k: image.pixel(730, 32 + 24 * k + 12)  # noqa: E731
    assert proche(ligne(souris, 1), choisie) and all(proche(ligne(souris, k), c["surface"]) for k in (0, 2, 3, 4)), ligne(souris, 1)
    assert proche(ligne(dessus, 4), survolee) and proche(ligne(dessus, 1), choisie)
    # Le repère : un trait d'encre de 2 px, dans la ligne ; il n'y est pas tant qu'on n'a pas touché une touche.
    trait = lambda image, k: sum(proche(image.pixel(x, 32 + 24 * k + y), c["ink"]) for x in range(560, 730) for y in (0, 1))  # noqa: E731
    assert trait(souris, 1) == 0 and trait(clavier, 2) > 300
    # Le titre d'une branche grisée n'a rien à l'encre pleine ; celui d'une autre, si.
    encre = lambda image, k: compte(image, (542, 32 + 24 * k + 4, 60, 16), c["ink"], 40)  # noqa: E731
    assert encre(souris, 1) > 20 and encre(souris, 2) == 0


# --- les deux : le doigt, les bulles, le cerne, l'apparence, de vrais événements --------------------------------------------------

LES_DEUX = [{"id": "voies", "kind": "table", "var": "voies", "x": 20, "y": 10, "w": 460, "h": 150}, {"id": "chemins", "kind": "table", "var": "chemins", "x": 500, "y": 210, "w": 240, "h": 130},
            {"id": "plan", "kind": "tree", "var": "choix", "x": 500, "y": 10, "w": 240, "h": 110, "nodes": ARBRE}, {"id": "nom", "kind": "field", "var": "luchoix", "x": 20, "y": 480, "w": 200}]


@a_l_ecran
def test_au_doigt(jeu):
    """Un doigt qui glisse sur un tableur ou sur un arbre le fait défiler : il ne tire pas un choix de cases, et ne choisit aucune
    branche ; dans un tableur, il met le repère où il s'est posé, comme dans la page. Posé puis levé, il choisit, comme un
    clic ; deux fois de suite, il ouvre une saisie. Il tire aussi le bord d'un titre. Rien ne survole : les croix qui retirent
    une ligne se voient toujours, et aucune bulle ne se montre."""
    p = jeu("""
        capture:avant
        poser:chemins/2/0
        glisser:0,-60
        etat:pendant
        lacher
        etat:defile
        toucher:chemins/4/0
        etat:choisie
        capture:croix
        attendre:600
        toucher:chemins/5/0
        toucher:chemins/5/0
        etat:ouverte
        touche:Échap
        poser:voies/bord/0
        glisser:40,0
        lacher
        etat:largeur
        toucher:chemins/retirer/4
        etat:retiree
        poser:plan/3
        glisser:0,-30
        lacher
        etat:arbre
        toucher:plan/4
        voir:nom=journal
        attendre:900
        etat:branche
        fermer
    """, elements=LES_DEUX, valeurs=[{"voies": VOIES, "chemins": [f"ligne {k}" for k in range(30)]}])
    t = lambda n, nom="chemins": p.etat(n)["tables"][nom]  # noqa: E731
    assert t("pendant")["scroll"] == t("defile")["scroll"] == [0, 60] and choix(p.etat("defile"), "chemins") == "2.0" and saisie(p.etat("defile"), "chemins") is None
    assert choix(p.etat("choisie"), "chemins") == "4.0" and saisie(p.etat("ouverte"), "chemins") == ["ligne 5", ""] and t("ouverte")["scroll"] == [0, 62]
    assert [c["w"] for c in t("largeur", "voies")["cols"]][:2] == [140, 78] and choix(p.etat("largeur"), "voies") == "0.0"
    assert [x[0] for x in lignes(p.etat("retiree"), "chemins")[:6]] == ["ligne 0", "ligne 1", "ligne 2", "ligne 3", "ligne 5", "ligne 6"]
    assert p.etat("arbre")["trees"]["plan"]["scroll"] == [0, 30] and p.etat("arbre")["said"]["nom"] == "" and p.etat("branche")["said"]["nom"] == "journal"
    assert not any("#bulle" in p.etat(n)["zones"] for n in ("choisie", "ouverte", "branche"))
    # Les croix de « voies », que rien ne survole : aucune à la souris, trois au doigt.
    ardoise = themes_de_l_editeur()[0]["slate"]
    assert croix_vues(p.image("avant"), ardoise) == [False] * 3 and croix_vues(p.image("croix"), ardoise) == [True] * 3


@a_l_ecran
def test_les_bulles_d_aide(jeu):
    """Le pointeur s'arrête : une bulle dit en entier un texte coupé, ce que fait un bouton, pourquoi une saisie ne convient
    pas. Un texte qu'on lit en entier n'en a pas ; un clic la fait partir, et elle ne revient pas tant que le pointeur n'est pas
    allé ailleurs."""
    long_ = "Température du palier avant, côté accouplement"
    p = jeu("""
        survol:voies/0/0
        attendre:700
        etat:coupe
        capture:coupe
        survol:voies/0/1
        attendre:700
        etat:entier
        survol:voies/retirer/1
        attendre:700
        etat:croix
        survol:voies/ajouter
        attendre:700
        etat:ajouter
        survol:voies/bord/3
        attendre:700
        etat:bord
        survol:voies/titre/2
        attendre:700
        etat:titre
        survol:plan/1
        attendre:700
        etat:branche
        clic:plan/1
        attendre:700
        etat:cliquee
        survol:plan/2
        attendre:60
        survol:plan/1
        attendre:700
        etat:revenue
        double:voies/1/1
        taper:rien
        touche:Entrée
        survol:voies/saisie
        attendre:700
        etat:refusee
        fermer
    """, elements=[{**e, **({"cols": [{"id": "nom", "w": 90}, {"id": "val", "w": 70}, {"id": "or", "title": "L'origine de la voie, mesurée au repère", "w": 100}]} if e["id"] == "voies" else {}),
                    **({"nodes": [{"id": "palier", "title": "Paliers", "open": True, "items": [{"id": "avant", "title": long_}, {"id": "arriere"}]}], "w": 160} if e["id"] == "plan" else {})} for e in LES_DEUX],
        valeurs=[{"voies": {**VOIES, "nom": [long_, "Pompe", "Vanne"]}}])
    bulle = lambda n: p.etat(n)["said"].get("#bulle", "")  # noqa: E731
    assert {n: bulle(n) for n in ("coupe", "entier", "croix", "ajouter", "bord", "titre", "branche", "cliquee", "revenue")} == {
        "coupe": long_, "entier": "", "croix": "Retirer cette ligne", "ajouter": "Ajouter une ligne à la fin", "bord": "Faire glisser pour changer la largeur ; double-clic : celle d'office",
        "titre": "L'origine de la voie, mesurée au repère", "branche": long_, "cliquee": "", "revenue": long_}
    assert saisie(p.etat("refusee"), "voies")[1] == bulle("refusee") != ""
    # Elle est écrite par-dessus les cases, sous le pointeur, et tient dans la fenêtre.
    x0, y0, x1, y1 = (int(v) for v in p.etat("coupe")["zones"]["#bulle"])
    assert 0 <= x0 < x1 <= 760 and 60 < y0 < y1 <= 520 and compte(p.image("coupe"), (x0, y0, x1 - x0, y1 - y0), themes_de_l_editeur()[0]["ink"], 60) > 150


@a_l_ecran
def test_le_cerne_du_clavier(jeu):
    """Une grille, un arbre à qui un clic donne le clavier ne sont pas cernés ; la première touche les cerne. Un clic dans une
    autre case les laisse cernés, un clic sur un de leurs boutons non ; Entrée, qui valide une saisie, rend le cerne. C'est ce
    que fait la page (:focus-visible)."""
    p = jeu("""
        clic:voies/0/1
        etat:clic
        capture:sans
        touche:Bas
        etat:touche
        capture:avec
        attendre:500
        clic:voies/0/1
        etat:autre_case
        clic:voies/ajouter
        etat:bouton
        attendre:500
        clic:voies/0/1
        taper:4
        etat:saisie
        touche:Entrée
        etat:validee
        clic:plan/1
        etat:arbre
        touche:Bas
        etat:arbre_touche
        clic:plan/0
        etat:arbre_clic
        touche:Maj+Tab
        etat:tab
        fermer
    """, elements=LES_DEUX)
    cerne = {n: (p.etat(n)["focus"], p.etat(n)["focusVisible"]) for n in ("clic", "touche", "autre_case", "bouton", "saisie", "validee", "arbre", "arbre_touche", "arbre_clic", "tab")}
    assert cerne == {"clic": ("voies", False), "touche": ("voies", True), "autre_case": ("voies", True), "bouton": ("voies", False), "saisie": ("voies/saisie", True), "validee": ("voies", True),
                     "arbre": ("plan", False), "arbre_touche": ("plan", True), "arbre_clic": ("plan", True), "tab": ("chemins", True)}
    # Le cerne est autour du tableur, à deux pixels de lui.
    bande = (100, 24, 300, 5)
    assert compte(p.image("sans"), bande, p.image("sans").pixel(10, 200)) == 1500 > compte(p.image("avec"), bande, p.image("avec").pixel(10, 200)) + 500


@a_l_ecran
def test_l_apparence_d_un_tableur_et_d_un_arbre(jeu):
    """La fiche règle leurs lettres, leur fond, leur encre, leur bordure : les lignes prennent la hauteur de leurs lettres, les
    titres et les rangs restent teintés sur le fond réglé ; des coins arrondis coupent ce qu'ils contiennent. Grisés, ils
    perdent leurs couleurs et rien ne s'y règle ; invisibles, on ne les voit ni ne les atteint."""
    regles = {"size": 20, "fill": "#103050", "ink": "#ffe080", "border": "#c02020", "borderWidth": 4, "radius": 16}
    grille = {"id": "grille", "kind": "table", "var": "grille", "x": 20, "y": 10, "w": 330, "h": 180, "hideLabel": True}
    plan = {"id": "plan", "kind": "tree", "var": "choix", "x": 400, "y": 10, "w": 300, "h": 180, "nodes": ARBRE, "hideLabel": True}
    scenario = """
        clic:grille@0.4,0.5
        clic:plan@0.3,0.1
        attendre:60
        survol:#fenetre@0.95,0.6
        etat:vu
        capture:vu
        fermer
    """
    p = jeu(scenario, elements=[{**grille, **regles}, {**plan, **regles}], valeurs=[{}])
    e, image, z = p.etat("vu"), p.image("vu"), p.etat("vu")["zones"]
    fond, encre, bord = (16, 48, 80), (255, 224, 128), (192, 32, 32)
    # 34 px par ligne : 20 × 1,35 + 7 ; le bord en prend 4.
    assert [z["grille/1/0"][1] - z["grille/0/0"][1], z["plan/1"][1] - z["plan/0"][1]] == [34, 34] and z["grille/coin"][:2] == [24, 14] and e["trees"]["plan"]["at"] == "moteur"
    for x, y, w, h in ((20, 10, 330, 180), (400, 10, 300, 180)):
        assert all(image.pixel(*q) == bord for q in ((x + w // 2, y + 1), (x + 1, y + h // 2), (x + w - 2, y + h // 2), (x + w // 2, y + h - 2)))
        assert image.pixel(x + 1, y + 1) == image.pixel(5, 5) and image.pixel(x + w - 7, y + h - 7) in (fond, bord) and compte(image, (x + 4, y + 4, w - 8, h - 8), encre, 60) > 40
    t = z["grille/0/2"]
    assert proche(image.pixel(int(t[0]) + 2, int(t[1]) + 3), fond) and proche(image.pixel(700 - 8, 14 + 34 * 2 + 17), fond) and not proche(image.pixel(int(z["grille/titre/2"][0]) + 3, 18), fond)
    # Le type de la variable ne teinte plus rien qu'eux : les titres, la branche choisie.
    assert proche(image.pixel(690, 14 + 34 + 3), fond) and not proche(image.pixel(690, 14 + 3), fond)
    # Grisés, puis invisibles.
    for etat_ in ("dimmed", "invisible"):
        p = jeu(scenario, elements=[{**grille, etat_: True}, {**plan, etat_: True}], valeurs=[{}])
        e, image = p.etat("vu"), p.image("vu")
        assert e["stops"] == [] and e["focus"] == "" and choix(e, "grille") == "-1.0" and e["trees"]["plan"]["at"] == "" and p.reglages == ["arrêter = true"]
        points = {image.pixel(x, y) for x in range(10, 720, 3) for y in range(5, 200, 3)}
        assert (len(points) == 1) == (etat_ == "invisible") and all(max(q) - min(q) < 24 for q in points)


@a_l_ecran
def test_de_vrais_evenements(tableurs, ecran, tmp_path):  # noqa: F811
    """Au clavier et à la souris du système (xdotool), et non par le pilote de la fenêtre : un clic choisit une case, un
    caractère y ouvre une saisie qui le contient déjà — aucun ne se perd —, Entrée la valide ; deux clics ouvrent une saisie ;
    Ctrl+C et Ctrl+V passent par le presse-papiers, même tapés d'un trait — Ctrl lâché aussitôt la touche enfoncée, dans la
    même image : la touche se lit avec Ctrl — ; des lettres mènent à une branche."""
    (tmp_path / "valeurs.json").write_text(json.dumps({"0": {"voies": VOIES}}), encoding="utf-8")
    p = Lance(ecran, tmp_path, tableurs.exe, """
        voir:fait=0
        etat:pret
        voir:voies~72.5
        etat:reglee
        voir:voies~Moteur bis
        etat:ouverte
        voir:chemins~Moteur bis
        etat:collee
        voir:nom=journal
        etat:choisie
        fermer
    """, vue={**json.loads(json.dumps(tableurs.vue)), "items": [*LES_DEUX, FAIT]})
    pret = p.etat("pret")
    fenetre = p.fenetre("Relev.*")

    def d_un_trait(touche):
        p.x("keydown", "ctrl")
        time.sleep(0.1)
        p.x("keydown", "--delay", "0", touche, "keyup", "--delay", "0", "ctrl", "keyup", "--delay", "0", touche)

    p.clic(fenetre, pret, "voies/0/1")
    p.x("type", "--delay", "15", "72.5")
    p.x("key", "Return")
    e = p.etat("reglee")
    p.clic(fenetre, e, "voies/0/0", 0.9)
    p.clic(fenetre, e, "voies/0/0", 0.9)
    p.x("key", "End")
    p.x("type", "--delay", "15", " bis")
    p.x("key", "Return")
    e = p.etat("ouverte")
    p.x("key", "Up")
    d_un_trait("c")
    p.clic(fenetre, e, "chemins/ajouter")
    p.x("key", "Escape")
    d_un_trait("v")
    e = p.etat("collee")
    p.clic(fenetre, e, "plan/0")
    p.x("type", "--delay", "15", "jou")
    p.etat("choisie")
    fini = p.finit()
    assert lignes(p.etat("ouverte"), "voies")[0][:2] == ["Moteur bis", "72.5"] and lignes(p.etat("collee"), "chemins") == [["Moteur bis"]]
    assert fini.code == 0 and lue(fini, "choix") == "journal" and lue(fini, "chemins") == '["Moteur bis"]'


TOUS = {"on": NOTE, "onClick": NOTE, "onDouble": NOTE, "onKey": NOTE, "onFocus": NOTE, "onBlur": NOTE}
RANGES = [{"id": "mots", "kind": "table", "var": "mots", "role": "control", "x": 20, "y": 20, "w": 280, "h": 180, **TOUS},
          {"id": "branche", "kind": "tree", "var": "branche", "role": "control", "x": 20, "y": 230, "w": 280, "h": 180, "nodes": ARBRE, **TOUS},
          {"id": "Fin", "kind": "button", "var": "stop", "action": "latch-release", "text": "Quitter", "x": 20, "y": 440, "on": "Quitter"},
          {"id": "Journal", "kind": "text", "var": "g5", "x": 340, "y": 20, "w": 420, "h": 380}, {"id": "Compte", "kind": "field", "var": "g4", "x": 340, "y": 430}]


@a_l_ecran
def test_leurs_gestes(poste, ecran, tmp_path):  # noqa: F811
    """Un clic sur une case, sur une branche, un double clic, une touche frappée sur la grille ou dans une case ouverte, le
    clavier qui vient et s'en va : un tableur et un arbre d'une fenêtre de bureau les annoncent comme ceux d'une page
    (tests/test_ui_gestes.py, test_sur_un_tableur_et_un_arbre, joue les mêmes), après ce que le geste a réglé. Passer de la
    grille à sa case ouverte n'est pas perdre le clavier. À la vraie souris et au vrai clavier aussi, Ctrl+C tapé d'un trait
    compris : il se dit avec son Ctrl, lâché dans l'image même où C s'enfonce."""
    vi = execute([], [var("mots", "mots", "string[]", "in", ["un", "deux", "trois"]), var("branche", "branche", "string", "in", "")])[:3]
    d = vue(globales(projet(str(tmp_path), {"Main": vi, NOTE: rappel(), "Quitter": quitter()}, nom="Ranges"), GLOBALES),
            {"format": 9, "window": {"title": "Tableur et arbre", "w": 800, "h": 520, "stop": "", "kind": "desktop", "end": "close"}, "items": RANGES}, {})
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    p = joue(ecran, tmp_path / "pilote", exe, """
        voir:Compte=0
        clic:mots/1/0
        voir:Compte=2
        attendre:600
        double:mots/1/0
        voir:Compte=5
        touche:Z
        taper:z
        touche:Entrée
        voir:Compte=8
        touche:Q
        taper:q
        touche:Haut
        voir:Compte=11
        touche:Suppr
        voir:Compte=13
        touche:Tab
        voir:Compte=16
        touche:Bas
        voir:Compte=18
        clic:branche/3
        voir:Compte=20
        attendre:600
        double:branche/3
        voir:Compte=23
        attendre:200
        etat:fin
        clic:Fin
    """)
    liste = lambda *v: json.dumps(v, ensure_ascii=False)  # noqa: E731
    trois, z, q, vide = liste("un", "deux", "trois"), liste("un", "z", "trois"), liste("un", "z", "q"), liste("un", "", "q")
    attendues = [
        f"focus reçu|mots|{trois}|{trois}", f"clic|mots|{trois}|{trois}", *[f"{quoi}|mots|{trois}|{trois}" for quoi in ("clic", "clic", "double clic")],
        f"touche|mots|{trois}|{trois}|Z", f"changement|mots|{z}|{trois}", f"touche|mots|{z}|{z}|Entrée", f"touche|mots|{z}|{z}|Q", f"changement|mots|{q}|{z}", f"touche|mots|{q}|{q}|Haut",
        f"changement|mots|{vide}|{q}", f"touche|mots|{vide}|{vide}|Suppr", f"touche|mots|{vide}|{vide}|Tab", f"focus perdu|mots|{vide}|{vide}", "focus reçu|branche||",
        "changement|branche|vitesse|", "touche|branche|vitesse|vitesse|Bas", "changement|branche|pompe|vitesse", *[f"{quoi}|branche|pompe|pompe" for quoi in ("clic", "clic", "clic", "double clic")],
    ]

    def dites(etat):
        """Ce que « Noter » a écrit : événement, source, valeur, valeur d'avant, et la touche ; l'endroit d'un clic est dans
        l'élément."""
        lues = []
        for note in etat["said"]["Journal"].strip().split("\n"):
            quoi, source, valeur, avant, x, y, touche = note.split("|")
            assert (0 < float(x) < 280 and 0 < int(y) < 180) if "clic" in quoi else (x, y) == ("0.5", "-1"), note
            lues.append("|".join([quoi, source, valeur, avant, *([touche] if quoi == "touche" else [])]))
            assert quoi == "touche" or touche == "?", note
        return lues

    assert dites(p.etat("fin")) == attendues, p.erreurs
    assert p.code == 0 and p.sortie == "code = 7\nfermée = false\n", (p.erreurs, p.sortie)

    lance = Lance(ecran, tmp_path / "reel", exe, "voir:Compte=0\nattendre:300\netat:pret\nvoir:Compte=5\netat:copie\nvoir:Compte=8\netat:ouverte\nvoir:Compte=13\netat:choisie\nvoir:#fin=1")
    pret, f = lance.etat("pret"), lance.fenetre("Tableur et arbre")
    lance.x("windowactivate", "--sync", f)
    lance.clic(f, pret, "mots/1/0")
    lance.x("keydown", "ctrl")
    time.sleep(0.1)
    lance.x("keydown", "--delay", "0", "c", "keyup", "--delay", "0", "ctrl", "keyup", "--delay", "0", "c")
    lance.x("key", "Down", "Up")
    lance.etat("copie")
    time.sleep(0.6)
    lance.clic(f, pret, "mots/1/0")
    lance.clic(f, pret, "mots/1/0")
    lance.etat("ouverte")
    lance.x("key", "Escape")
    lance.clic(f, pret, "branche/1")
    vues = dites(lance.etat("choisie"))
    assert vues[:5] == [f"focus reçu|mots|{trois}|{trois}", f"clic|mots|{trois}|{trois}", *[f"touche|mots|{trois}|{trois}|{touche}" for touche in ("Ctrl+C", "Bas", "Haut")]], vues
    assert vues[5:] == [*[f"{quoi}|mots|{trois}|{trois}" for quoi in ("clic", "clic", "double clic")], f"touche|mots|{trois}|{trois}|Échap", f"focus perdu|mots|{trois}|{trois}",
                        "focus reçu|branche||", "changement|branche|vitesse|", "clic|branche|vitesse|vitesse"], vues
    lance.clic(f, pret, "Fin")
    assert lance.finit().code == 0


def au_pilote(gestes):
    """Des gestes d'un scénario (PAS, tests/test_gestes_cases.py), tels que le pilote de la fenêtre les joue, un par ligne : une
    touche frappée est la touche, puis le caractère qu'elle écrit."""
    lignes_ = []
    for geste in gestes.split(" "):
        verbe, quoi = geste.split(":", 1)
        lignes_ += [x for c in quoi for x in (f"touche:{c.upper()}", f"taper:{c}")] if verbe == "frapper" else [geste]
    return "\n".join(lignes_)


@a_l_ecran
def test_ce_que_font_un_tableur_et_un_arbre(poste, ecran, tmp_path):  # noqa: F811
    """Une case changée, une case choisie, une branche ouverte ou refermée : la fenêtre de bureau annonce ce qu'annonce la
    page, dans le même ordre (PAS, que tests/test_ui_gestes_cases.py joue dans la page), et rien d'autre."""
    d = banc(str(tmp_path), kind="desktop", end="close")
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    for k, (nom, pas) in enumerate(PAS.items()):
        attendues, scenario = [], ["voir:Compte=0"]
        for gestes, *dites in pas:
            attendues += [entier(x) for x in dites]
            scenario += [au_pilote(gestes), f"voir:Compte={len(attendues)}"]
        p = joue(ecran, tmp_path / f"pilote{k}", exe, "\n".join([*scenario, "etat:fin", "clic:Fin"]))
        notes = p.etat("fin")["said"]["Journal"].strip("\n").split("\n")
        assert notes == attendues, (nom, next((x for x in zip(notes, attendues) if x[0] != x[1]), (len(notes), len(attendues))), p.erreurs)
        assert p.code == 0 and p.sortie == "code = 7\nfermée = false\n", (p.erreurs, p.sortie)


# --- l'exemple ------------------------------------------------------------------------------------------------------------------

DEVIS = [["Visserie/Vis M4", "100", "0.12"], ["Main-d'œuvre", "2", "45.00"]]
CATALOGUE = ["· Main-d'œuvre", "▾ Visserie", "  · Vis M4", "  · Vis M6", "  · Écrou M4", "▾ Électricité", "  · Câble", "  · Relais"]


@a_l_ecran
def test_leurs_vi_de_rappel(poste, ecran, tmp_path):  # noqa: F811
    """Un tableur, un arbre d'une fenêtre de bureau appellent leur VI de rappel comme ceux d'une page (tests/test_vue_tableur.py),
    dont le projet est repris ici : une fois par réglage — une ligne ajoutée, une case, une branche —, avec la valeur de la
    variable, un tableau entier, et celle d'avant. Une branche choisie de nouveau ne règle rien : son VI n'est pas appelé."""
    d = a_rappels(tmp_path, w=860, h=460, kind="desktop", end="close")
    assert verifie(d) == (0, [], [])
    p = joue(ecran, tmp_path / "joue", construit(poste, d), """
        voir:vu5=0
        clic:t/ajouter
        voir:vu1=1
        etat:ligne
        clic:t/0/0
        taper:Pompe
        touche:Entrée
        voir:vu2=1
        etat:case
        clic:g/0/1
        taper:2,5
        touche:Entrée
        voir:vu5=1
        etat:grille
        clic:a/1
        voir:vu5=2
        clic:a/1
        attendre:300
        etat:branche
        clic:arret
    """)
    dits = [[p.etat(n)["said"][f"vu{k}"] for k in range(1, 6)] for n in ("ligne", "case", "grille", "branche")]
    assert dits == [["1", "0", "", "", "0"], ["1", "1", "", "", "0"], ["1", "1", "grille", "[[1, 2.5]]", "1"], ["1", "1", "branche", "vitesse", "2"]], (dits, p.erreurs)
    assert p.code == 0 and [x.split(" = ")[0] for x in p.reglages] == ["lignes", "lignes", "grille", "branche", "stop"] and p.sortie == "code = 7\nfermée = false\n", (p.reglages, p.sortie)


@a_l_ecran
def test_l_exemple_du_devis_dans_une_fenetre_de_bureau(poste, ecran, tmp_path):  # noqa: F811
    """DemoVueTableur, dont on règle la fenêtre « de bureau » sans rien y changer d'autre. Le projet se vérifie sans une remarque
    et se compile. Les gestes et ce qu'on y lit sont ceux de l'essai de sa page (tests/test_ui_vue_tableur.py) : un article
    choisi dans l'arbre et « Ajouter au devis », une ligne de plus ; sa quantité se règle dans sa case, le montant et le total
    suivent ; une clé de plus au tarif, une branche de plus au catalogue ; « × » retire une ligne ; « Arrêter » finit."""
    d = str(tmp_path / "DemoVueTableur")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVueTableur"), d)
    modele = os.path.join(d, "ihm", "principale", "vue.ihm.json")
    with open(modele, encoding="utf-8") as f:
        texte = f.read()
    assert texte.count('"stop": "v8"') == 1
    with open(modele, "w", encoding="utf-8", newline="\n") as f:
        f.write(texte.replace('"stop": "v8"', '"stop": "v8", "kind": "desktop"'))
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    v = vue_json(d)
    assert v["desktop"] is True and [x["kind"] for x in v["items"]] == ["label", "label", "tree", "button", "table", "table", "table", "big", "button"] and all("fallback" not in x for x in v["items"])
    p = joue(ecran, tmp_path / "joue", exe, """
        voir:total~102.00
        etat:depart
        clic:catalogue/7
        clic:ajouter
        voir:total~108.40
        etat:ajoute
        clic:devis/2/1
        taper:5
        touche:Entrée
        voir:total~134.00
        etat:cinq
        clic:tarif/ajouter
        taper:Électricité/Fusible
        touche:Tab
        taper:0,5
        touche:Entrée
        voir:catalogue~Fusible
        etat:fusible
        clic:catalogue/7
        clic:ajouter
        voir:total~134.50
        clic:devis/retirer/1
        voir:total~44.50
        attendre:200
        etat:retiree
        capture:retiree
        clic:arreter
    """)
    assert p.code == 0, p.erreurs
    depart, ajoute, cinq, fusible, retiree = (p.etat(n) for n in ("depart", "ajoute", "cinq", "fusible", "retiree"))
    sans_choix = lambda e: [x.rstrip(" ◻●") for x in branches({**e, "said": {"nom": None, **e["said"]}}, "catalogue")]  # noqa: E731
    assert sans_choix(depart) == CATALOGUE and lignes(depart, "devis") == DEVIS and titres(depart, "devis") == ["Article", "Quantité", "Prix (€)"]
    assert lignes(depart, "montants") == [["Visserie/Vis M4", "12.00"], ["Main-d'œuvre", "90.00"]] and titres(depart, "montants") == ["Article", "Montant (€)"]
    assert lignes(depart, "tarif") == [["Main-d'œuvre", "45.00"], ["Visserie/Vis M4", "0.12"], ["Visserie/Vis M6", "0.18"], ["Visserie/Écrou M4", "0.05"], ["Électricité/Câble", "0.90"], ["Électricité/Relais", "6.40"]]
    assert lignes(ajoute, "devis") == [*DEVIS, ["Électricité/Relais", "1", "6.40"]] and lignes(cinq, "montants")[2] == ["Électricité/Relais", "32.00"]
    assert sans_choix(fusible) == [*CATALOGUE[:7], "  · Fusible", "  · Relais"] and fusible["trees"]["catalogue"]["at"] == "Électricité/Relais"
    assert [x[0] for x in lignes(retiree, "montants")] == ["Visserie/Vis M4", "Électricité/Relais", "Électricité/Fusible"] and lignes(retiree, "devis")[2] == ["Électricité/Fusible", "1", "0.50"]
