"""« Suit une valeur » dans la fenêtre de bureau d'une IHM (« rules » ; après la 0.62). Un programme compilé une fois, joué sur un écran
virtuel par le pilote de la fenêtre (tests/test_vue_bureau.py, qui dit ce qu'il faut pour cela).

La fenêtre refait le calcul de la page (web/js/rules.js). Ici, les deux reçoivent les mêmes règles, tirées au hasard, et les mêmes
valeurs : elles en tirent les mêmes réglages. Puis un programme qui tourne : ce que son diagramme met dans une variable change
l'élément qui la suit, sa place et sa taille comprises ; ce qu'il écrit lui-même à un réglage passe devant une règle.

Qu'un élément tourné se dessine comme dans la page, et prenne la souris là où il se voit : tests/test_vue_bureau_decors.py, la planche
« tournés ». Le format, ce que le programme reçoit : tests/test_regles.py ; la fiche, la page d'un programme : tests/test_ui_regles.py.

    python3 -m pytest tests/test_vue_bureau_regles.py
"""
import json
import random
import subprocess
import types

import pytest

from harness import ROOT
from test_face_avant import projet
from test_regles import DEDANS, TYPES, programme, regle
from test_vue_bureau import a_l_ecran, construit, joue, poste  # noqa: F401 (poste : pris par son nom)
from test_vue_bureau_decors import ecran  # noqa: F401 (pris par son nom)
from test_vue_web import verifie, vue, vue_json


@pytest.fixture(scope="module")
def regles(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Regles », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = vue(projet(str(tmp_path_factory.mktemp("regles")), {"Main": programme()}, types=TYPES, nom="Regles"),
            {"format": 17, "window": {"title": "Regles", "w": 600, "h": 400, "stop": "arrêter", "kind": "desktop"}, "items": DEDANS}, {})
    assert verifie(d) == (0, [], [])
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d))


@pytest.fixture
def jeu(regles, ecran, tmp_path):  # noqa: F811
    """Joue un scénario dans la fenêtre de « Regles » ; autres : ce que sa vue dit autrement."""
    passes = []

    def jouer(scenario, *args, **autres):
        p = joue(ecran, tmp_path / str(len(passes)), regles.exe, scenario, *args, vue={**json.loads(json.dumps(regles.vue)), **autres})
        assert p.code == 0, p.erreurs
        passes.append(p)
        return p
    return jouer


# --- le même calcul que la page ---------------------------------------------------------------------------------------------

def de_la_page(elements, variables):
    """Ce que la page tire des règles de chaque élément : ruledProps (web/js/rules.js), joué par Node."""
    script = """import { ruledProps } from './web/js/rules.js';
        import { setNamedTypes } from './web/js/types.js';
        let lu = '';
        for await (const morceau of process.stdin) lu += morceau;
        const { elements, variables, types } = JSON.parse(lu);
        setNamedTypes(() => types);
        const connues = new Map(variables.map((v) => [v.id, { value: v.default, type: v.type }]));
        process.stdout.write(JSON.stringify(Object.fromEntries(elements.map((e) => [e.id, ruledProps(e, (id) => connues.get(id))]).filter(([, dits]) => Object.keys(dits).length))));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script], input=json.dumps({"elements": elements, "variables": variables, "types": TYPES}),
                       cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def au_hasard(tirage, combien):
    """Des éléments dont chacun suit une à trois variables à lui, et ces variables, avec leur valeur. Des lignes dans le désordre, au même
    endroit, qui ne disent rien (null), d'un autre type que la variable, d'un autre que le réglage ; des nombres hors des lignes,
    juste sur l'une, énormes, minuscules."""
    nombre = lambda: tirage.choice([0, 1, -1, 5, 10, 60, 100, 1e6, -2.5, 0.1, 1 / 3, 1e-9, tirage.uniform(-200, 200), tirage.randint(-300, 300)])      # noqa: E731
    mots = ["", "marche", "Marche", "arrêt", "é", "m1", "0", "true"]
    valeurs = {"bool": lambda: tirage.random() < 0.5, "string": lambda: tirage.choice(mots), "Marche": lambda: tirage.choice(["m1", "m2", "m3"]), "f64": nombre, "f32": nombre,
               "i32": lambda: tirage.randint(-300, 300), "u8": lambda: tirage.randint(0, 255), "i64": lambda: str(tirage.choice([0, 7, -60, 10**15, 2**62, -2**63])), "f64[]": lambda: [1, 2]}
    au = {"bool": lambda: tirage.random() < 0.5, "string": lambda: tirage.choice(mots), "Marche": lambda: tirage.choice(["m1", "m2", "m3", "m9"])}
    donne = {"fill": lambda: tirage.choice(["red", "green", "#2160c4", "#fff"]), "text": lambda: tirage.choice(["", "Ouverte", "Fermée"]), "invisible": lambda: tirage.random() < 0.5}
    elements, variables = [], []
    for k in range(combien):
        les_regles = []
        for n in range(tirage.randint(1, 3)):
            sorte = tirage.choice(list(valeurs))
            suivie = f"v{k}_{n}" if n == 0 or tirage.random() < 0.7 else f"v{k}_0"
            if suivie == f"v{k}_{n}":
                variables.append({"id": suivie, "name": suivie, "type": sorte, "scope": "out", "role": "indicator", "default": valeurs[sorte]()})
            sorte = next(v["type"] for v in variables if v["id"] == suivie)
            cle = tirage.choice(["fill", "text", "invisible", "angle", "angle", "x", "y", "w", "size"])
            lignes = []
            for _ in range(tirage.choice([0, 1, 2, 2, 3, 5])):
                de = au.get(sorte, nombre)() if tirage.random() < 0.93 else tirage.choice([True, "m1", 3, None])
                lignes.append([de, None if tirage.random() < 0.08 else donne.get(cle, nombre)() if tirage.random() < 0.96 else "x"])
            if sorte not in au and lignes and tirage.random() < 0.2:
                variables[-1]["default"] = lignes[0][0] if isinstance(lignes[0][0], (int, float)) and not isinstance(lignes[0][0], bool) and variables[-1]["type"] == "f64" else variables[-1]["default"]
            les_regles.append(regle(cle, suivie if tirage.random() < 0.97 else "partie", *lignes))
        elements.append({"id": f"e{k}", "kind": "label", "x": tirage.randint(0, 500), "y": tirage.randint(0, 300), "text": f"e{k}", "rules": les_regles})
    return elements, variables


@a_l_ecran
def test_le_meme_calcul_que_la_page(jeu):
    """La fenêtre tire de six cents éléments, dont les règles sont tirées au hasard, les réglages qu'en tire la page, au dernier chiffre
    près : la ligne d'une valeur, un nombre entre deux lignes, un palier, l'arrondi d'un pixel, deux règles d'un même réglage."""
    elements, variables = au_hasard(random.Random(58), 600)
    voulus = de_la_page(elements, variables)
    lus = jeu("etat:vu\nfermer", items=elements, variables=variables, types=TYPES, screens=[]).etat("vu")["ruled"]
    differents = {nom: (lus.get(nom), voulus.get(nom)) for nom in {**lus, **voulus} if lus.get(nom) != voulus.get(nom)}
    assert not differents, [(next(e for e in elements if e["id"] == nom), *deux) for nom, deux in list(differents.items())[:3]]
    # Le tirage donne à chaque réglage de quoi être comparé.
    comptes = {cle: sum(cle in dits for dits in voulus.values()) for cle in ("fill", "text", "invisible", "angle", "x", "y", "w", "size")}
    assert min(comptes.values()) > 15, comptes


# --- un programme qui tourne ------------------------------------------------------------------------------------------------

@a_l_ecran
def test_un_programme_qui_tourne(jeu):
    """Ce que le diagramme met dans une variable change l'élément qui la suit : sa couleur, son angle, sa taille, sa place, son texte, ce
    qu'on en voit, son libellé, son échelle. Un panneau emmène ce qu'il contient. Une ligne qui ne dit rien rend le réglage de la fiche.
    Quand les valeurs reviennent à celles du départ, l'image est celle du départ."""
    p = jeu("""
        voir:cadran=0
        etat:depart
        capture:depart
        clic:r_ouverte
        voir:ouverte=true
        clic:r_position
        taper:50
        touche:Entrée
        voir:cadran=50
        etat:mi
        capture:mi
        clic:r_mot
        taper:chaud
        touche:Entrée
        clic:r_grand
        taper:1000
        touche:Entrée
        clic:r_octet
        taper:100
        touche:Entrée
        clic:r_position
        taper:100
        touche:Entrée
        voir:cadran=100
        attendre:100
        etat:fin
        clic:r_mot
        taper:tiède
        touche:Entrée
        clic:r_grand
        taper:0
        touche:Entrée
        clic:r_octet
        taper:0
        touche:Entrée
        clic:r_position
        taper:0
        touche:Entrée
        clic:r_ouverte
        voir:cadran=0
        attendre:100
        etat:retour
        capture:retour
        fermer
    """.replace("voir:ouverte=true\n", "attendre:100\n"))
    depart, mi, fin = (p.etat(nom) for nom in ("depart", "mi", "fin"))
    assert depart["ruled"] == {"vanne": {"fill": "red"}, "volet": {"angle": 90}, "niveau": {"h": 10, "y": 110}, "dit": {"text": "à l'arrêt"}, "alerte": {"invisible": True}, "cadran": {"max": 100}, "tiroir": {"x": 20}}
    assert mi["ruled"] == {"vanne": {"fill": "green"}, "volet": {"angle": 45}, "niveau": {"h": 60, "y": 60}, "dit": {"text": "à l'arrêt"}, "alerte": {"invisible": True}, "cadran": {"max": 100},
                           "tiroir": {"x": 120}, "dedans": {"fill": "green"}}
    assert {**fin["ruled"], "cadran": None} == {**mi["ruled"], "volet": {"angle": 0}, "niveau": {"h": 110, "y": 10}, "alerte": {"invisible": False}, "cadran": None, "tiroir": {"x": 220}}
    assert fin["ruled"]["cadran"] == {"label": "Température", "max": 200} and fin["scales"]["cadran"]["to"] == 200 and depart["written"] == fin["written"] == {}
    # Leur place, leur angle, tels que la fenêtre les montre.
    places = [{nom: e["items"][nom]["rect"] for nom in ("niveau", "tiroir", "dedans")} for e in (depart, mi, fin)]
    assert [x["niveau"] for x in places] == [[150, 110, 40, 10], [150, 60, 40, 60], [150, 10, 40, 110]]
    assert [x["tiroir"] for x in places] == [[20, 160, 120, 60], [120, 160, 120, 60], [220, 160, 120, 60]]
    assert [x["dedans"][0] - x["tiroir"][0] for x in places] == [places[0]["dedans"][0] - 20] * 3
    assert [e["items"]["volet"].get("angle", 0) for e in (depart, mi, fin)] == [90, 45, 0]
    assert [e["looks"].get("alerte", {}).get("invisible", False) for e in (depart, mi, fin)] == [True, True, False]
    # Le fond de la vanne, à côté de son volet : du rouge, puis du vert.
    rouge, vert = (p.image(nom).pixel(40, 45) for nom in ("depart", "mi"))
    assert rouge[0] > rouge[1] + 60 and vert[1] > vert[0] + 40, (rouge, vert)
    # Revenu au départ : chaque règle part de la fiche, et non de ce qu'elle avait donné ; un mot que rien ne nomme rend le libellé.
    assert p.etat("retour")["ruled"] == depart["ruled"]
    avant, apres = p.image("depart"), p.image("retour")
    assert [(x, y) for x in range(0, 400, 2) for y in range(0, 230, 2) if avant.pixel(x, y) != apres.pixel(x, y)] == []


@a_l_ecran
def test_ce_que_le_diagramme_ecrit_l_emporte(jeu):
    """Ce que le diagramme écrit lui-même à un réglage (le nœud « Propriétés ») passe devant la règle qui le donne, quoi que devienne la
    variable qu'elle suit ; ses autres réglages la suivent toujours."""
    p = jeu("""
        voir:cadran=0
        clic:ecrire
        attendre:150
        etat:ecrit
        clic:r_ouverte
        attendre:150
        etat:ouverte
        capture:ouverte
        fermer
    """, "--teinte=blue")
    ecrit, ouverte = p.etat("ecrit"), p.etat("ouverte")
    assert (ecrit["written"], ecrit["ruled"]["vanne"]) == ({"vanne": {"fill": "blue"}}, {"fill": "red"})
    assert (ouverte["written"], ouverte["ruled"]["vanne"], ouverte["ruled"]["dedans"]) == ({"vanne": {"fill": "blue"}}, {"fill": "green"}, {"fill": "green"})
    fond = p.image("ouverte").pixel(40, 45)
    assert fond[2] > fond[0] + 60 and fond[2] > fond[1] + 30, fond
