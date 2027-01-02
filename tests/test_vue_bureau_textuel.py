"""L'IHM d'un projet textuel dans une fenêtre de bureau (après la 0.62). Le « main » du projet garde le premier fil et ses fonctions y
sont appelées ; la fenêtre a le sien. Le banc de tests/test_ihm_textuelle.py, qui y joue la page à la main, est ici compilé pour le
bureau, ouvert sur un écran virtuel et conduit à la souris et au clavier par le pilote de la fenêtre (tests/test_vue_bureau.py, qui
essaie le reste de la fenêtre et dit ce qu'il faut pour cela) ; puis l'exemple DemoIHMTextuelle.

    python3 -m pytest tests/test_vue_bureau_textuel.py
"""
import json
import os
import re
import shutil

import pytest

from harness import ROOT
from test_ihm_textuelle import BANC, FERMEE, OUVRE, a_la_fin, dits, ihm, lit, pose_ihm
from test_regles import SUIVEURS, SUIVI
from test_vue_bureau import a_l_ecran, construit, ecran, fenetre_de, joue, poste  # noqa: F401 (ecran, poste : pris par leur nom)

PLACES = {   # x, y, largeur, hauteur ; dans un cadre, depuis son coin
    "Menu": (0, 0, 1200, 30), "Go": (20, 50, 200, 36), "Power": (20, 100, 200), "Ready": (20, 160, 200), "Speed": (20, 210, 200), "Level": (20, 280, 200, 140), "Amount": (20, 440, 200),
    "Count": (20, 510, 200), "Mode": (20, 580, 200), "Name": (20, 650, 200), "Log": (240, 50, 220), "Lines": (240, 120, 220, 110), "Numbers": (240, 250, 220, 110), "Trend": (240, 380, 220, 170),
    "Wave": (240, 570, 220, 170), "Orbit": (480, 50, 220, 160), "Sheet": (480, 230, 220, 170), "Grid": (480, 420, 220, 140), "Topics": (480, 580, 220, 160), "Files": (720, 50, 220, 100),
    "Camera": (720, 170, 220, 80), "Title": (720, 265, 220), "Line": (720, 300, 220, 2), "Pages": (720, 320, 220, 120), "Box": (720, 460, 220, 180), "Depth": (10, 10, 180), "Flag": (10, 90, 180),
    "Clock": (960, 50, 220), "Settings": (0, 0, 220, 160), "Fast": (10, 20, 180),
}


def de_bureau(poste, d, **fenetre):
    """Le banc, chaque élément à une place où le pointeur l'atteint. Tous les avertissements demandés, et aucun."""
    vue = json.loads(json.dumps(BANC))
    vue["window"].update(kind="desktop", w=1200, h=760, **fenetre)
    for e in vue["items"]:
        e.update(zip("xywh", PLACES[e["id"]]))
    vue["items"][0]["dock"] = "top"
    pose_ihm(d, vue, {"main.c": lit(ROOT, "tests", "banc_ihm_textuelle.c")}, cstandard="c89", build={"warnings": "strict"})
    assert dits(d) == []
    return construit(poste, d)


@pytest.fixture(scope="module")
def banc(poste, tmp_path_factory):  # noqa: F811
    return de_bureau(poste, str(tmp_path_factory.mktemp("banc_bureau") / "Banc"))


def evenement(ligne):
    """Une ligne du banc : (la fonction, l'élément, le geste), puis ce que l'essai regarde de lui."""
    qui, element, geste, valeur, avant, texte, avant_dit, rang, x, y, rangee, colonne, touche, nom = re.fullmatch(
        r"(\w+) (\d+) (\d+) v=(\S+)/(\S+) t=<(.*)>/<(.*)> i=(-?\d+) x=(-?\d+),(-?\d+) c=(-?\d+),(-?\d+) k=<(.*)> n=<(.*)>", ligne).groups()
    return (qui, int(element), int(geste)), dict(valeur=float(valeur), avant=float(avant), texte=texte, avant_dit=avant_dit, rang=int(rang), ou=(int(x), int(y)), case=(int(rangee), int(colonne)), touche=touche, nom=nom)


@a_l_ecran
def test_les_gestes(banc, ecran, tmp_path):  # noqa: F811
    """De vrais gestes appellent les fonctions du projet, avec ce qu'une page leur donnerait : un bouton pressé puis cliqué, une
    glissière, un choix, une touche par son nom anglais, un champ que le clavier quitte, une case, une branche ouverte puis refermée,
    un double clic, un onglet, un article de menu et sa barre. ui_quit ferme la fenêtre, et main finit avec son code."""
    p = joue(ecran, tmp_path / "gestes", banc, """
        voir:Speed=20
        clic:Go
        attendre:100
        clic:Speed@0.93,0.75
        voir:Speed=97
        clic:Mode
        attendre:150
        touche:Haut
        touche:Entrée
        voir:Mode=Manuel
        clic:Amount@0.3,0.7
        voir:#clavier=Amount
        touche:Ctrl+A
        taper:7.5
        touche:Entrée
        clic:Name@0.5,0.7
        voir:#clavier=Name
        touche:Fin
        taper:!
        touche:Entrée
        attendre:100
        clic:Sheet/ajouter
        voir:Sheet=0
        clic:Topics/0/repere
        voir:Topics~Vitesse
        clic:Topics/0/repere
        voir:Topics=Moteur
        double:Trend/tracé@0.5,0.5
        attendre:100
        clic:Pages/Advanced
        voir:Pages=Advanced
        clic:Menu/File
        voir:Menu=File
        clic:Menu/Quit
    """, "run")
    lignes = p.sortie.splitlines()
    assert p.code == 7 and lignes[-1] == "run 7" and p.erreurs.count("filaire") == 0, (lignes, p.erreurs)
    faits = [evenement(ligne) for ligne in lignes[:-1]]
    assert [qui for qui, _ in faits] == [
        ("any", 2, 1), ("go", 2, 3), ("any", 5, 1), ("mode", 9, 1), ("any", 7, 6), ("any", 7, 5), ("any", 7, 1), ("any", 7, 5), ("any", 7, 7), ("any", 10, 1), ("any", 17, 1), ("any", 17, 9),
        ("any", 19, 10), ("any", 19, 11), ("any", 14, 4), ("any", 24, 1), ("quit", 1, 1), ("any", 1, 1)]
    bouton, clic, vitesse, mode, _, touche, montant, entree, _, nom, _, case, ouverte, fermee, double, onglet, article, barre = [quoi for _, quoi in faits]
    assert (bouton["valeur"], bouton["avant"]) == (1, 0) and clic["ou"] == (100, 18)
    assert (vitesse["valeur"], vitesse["avant"], vitesse["texte"]) == (97, 20, "97")
    assert (mode["rang"], mode["texte"], mode["avant_dit"]) == (0, "Manuel", "Auto")
    assert (touche["touche"], entree["touche"]) == ("Ctrl+A", "Enter") and (montant["valeur"], montant["avant"], entree["valeur"]) == (7.5, 2.5, 7.5)
    assert (nom["texte"], nom["avant_dit"]) == ("Ève!", "Ève") and case["case"] == (0, 0)
    assert (ouverte["rang"], ouverte["nom"], fermee["nom"]) == (0, "Motor", "Motor") and double["ou"][0] > 0
    assert (onglet["rang"], onglet["texte"], onglet["avant_dit"]) == (1, "Advanced", "General")
    assert (article["texte"], article["rang"], barre["texte"]) == ("Quit", 1, "Quit")


SCENES = {
    # Sa propre boucle : ui_close ferme la fenêtre, le programme continue ; ou l'utilisateur la ferme.
    "loop": ("attendre:200\nclic:Speed@0.5,0.75\nattendre:200\nclic:Speed@0.93,0.75", 4, ["open", "any 5 1 v=49/20 t=<49>/<20> i=-1 x=0,0 c=-1,-1 k=<> n=<>", "any 5 1 v=97/49 t=<97>/<49> i=-1 x=0,0 c=-1,-1 k=<> n=<>", "closed 1 0 0 97"]),
    "loop, fermée": ("attendre:200\nfermer", 4, ["open", FERMEE, "closed 1 0 0 20"]),
    "timers": ("", 3, ["timer 1", "tick 0 12 1", "tick 0 12 1", "tick 0 12 1", "run 3"]),
    "quit": ("", 5, ["run 5"]),
    # La fenêtre fermée ne se rouvre pas ; le programme continue, et ses boîtes s'écrivent dans la console.
    "again": ("attendre:200\nfermer", 0, [FERMEE, "run 0", "after 0 0 3", "confirm 0"]),
}


@a_l_ecran
@pytest.mark.parametrize("scene", list(SCENES))
def test_la_vie_de_la_fenetre(banc, ecran, tmp_path, scene):  # noqa: F811
    """Sa propre boucle, des minuteries, ui_quit avant d'ouvrir, la fenêtre fermée avant la fin du programme : comme dans la fenêtre du
    navigateur (tests/test_ihm_textuelle.py)."""
    scenario, code, sorties = SCENES[scene]
    p = joue(ecran, tmp_path / "scene", banc, scenario, scene.split(",")[0])
    assert (p.code, p.sortie.splitlines()) == (code, sorties), p.erreurs
    assert ("Titre : Sans fenêtre" in p.erreurs) == (scene == "again")


@a_l_ecran
def test_la_fenetre_qui_reste(poste, banc, ecran, tmp_path):  # noqa: F811
    """« À la fin », « Reste ouverte » : main a fini, la fenêtre se dessine encore dans son fil. On y change d'onglet ; ce que le
    programme lirait ne se règle plus ; il rend son code quand on la ferme. De ce qu'il détruit en finissant, la fenêtre n'a rien :
    aucune fonction du runtime ne crée d'objet « static » qui ait un destructeur."""
    exe = de_bureau(poste, str(tmp_path / "Reste"), end="stay")
    p = joue(ecran, tmp_path / "reste", exe, """
        voir:#fin=1
        clic:Speed@0.93,0.75
        clic:Pages/Advanced
        voir:Pages=Advanced
        voir:Speed=20
        etat:reste
        fermer
    """, "quit")
    assert (p.code, p.sortie) == (5, "run 5\n"), p.sortie + p.erreurs
    assert p.etat("reste")["ended"] is True and p.etat("reste")["status"] == "Programme terminé"
    assert a_la_fin(exe) == a_la_fin(banc) == {OUVRE}


@a_l_ecran
def test_les_boites_et_une_fenetre_modale(banc, ecran, tmp_path):  # noqa: F811
    """Un message, une question, une saisie, une erreur attendent la réponse dans la fenêtre ; un avis n'attend pas. Une fonction peut
    ouvrir une fenêtre et l'attendre elle-même : les autres sont appelées pendant ce temps."""
    p = joue(ecran, tmp_path / "boites", banc, """
        voir:Speed=20
        clic:Go
        voir:#boite~Un message
        touche:Entrée
        voir:#boite~Continuer ?
        touche:Entrée
        voir:#boite~Votre nom
        voir:#clavier=boite/saisie
        touche:Ctrl+A
        taper:hé là, un long texte
        touche:Entrée
        voir:#boite~Une erreur
        touche:Entrée
        voir:#avis~Un avis
        fermer
    """, "dialogs")
    assert p.code == 0 and p.sortie.splitlines()[2:] == ["confirm 1", "prompt 1 <hé là>", "end", FERMEE, "run 0"], p.sortie + p.erreurs
    p = joue(ecran, tmp_path / "modale", banc, """
        voir:Speed=20
        clic:Go
        voir:#ouvertes~Settings
        clic:Speed@0.93,0.75
        voir:Speed=97
        attendre:100
        clic:Fast
        attendre:300
        etat:apres
        clic:Speed@0.5,0.75
        voir:Speed=49
        attendre:100
        fermer
    """, "modal")
    assert p.code == 0 and [ligne.split(" v=")[0] for ligne in p.sortie.splitlines()] == ["any 2 1", "go 2 3", "any 5 1", "fast 29 1", "modal end 0", "any 5 1", "close 0 2", "run 0"], p.sortie + p.erreurs
    assert p.etat("apres")["windows"]["Settings"]["open"] is False


FOUR = """
        voir:Setpoint=60 °C
        clic:Power
        voir:Heater=chauffe
        clic:Program
        attendre:150
        touche:Bas
        touche:Bas
        touche:Entrée
        voir:Setpoint=120 °C
        voir:Log~Polymérisation, 120 °C
        attendre:500
        etat:chaud
        capture:chaud
        clic:Clear
        voir:Log=tableau vide
        clic:MainMenu/Help
        attendre:150
        clic:MainMenu/OpenAbout
        voir:#ouvertes~About
        attendre:150
        clic:AboutClose
        attendre:200
        etat:ferme
        clic:MainMenu/File
        attendre:150
        clic:MainMenu/Quit
        voir:#boite~Le four chauffe encore
        clic:boite/1
        attendre:200
        etat:continue
        clic:MainMenu/File
        attendre:150
        clic:MainMenu/Quit
        voir:#boite~Le four chauffe encore
        clic:boite/0
"""


@a_l_ecran
def test_un_reglage_suit_un_element(poste, ecran, tmp_path):  # noqa: F811
    """« Suit une valeur » : le code n'écrit que la valeur d'un élément, et l'aspect de ceux qui la suivent change ; ce que le code écrit
    lui-même à un réglage passe devant sa règle."""
    d = pose_ihm(str(tmp_path / "Vanne"), {**ihm(SUIVEURS, kind="desktop", w=400, h=260), "format": 17}, {"main.c": SUIVI}, build={"warnings": "strict"})
    assert dits(d) == []
    p = joue(ecran, tmp_path / "vanne", construit(poste, d), """
        voir:Said=à l'arrêt
        etat:fermee
        clic:Opening@0.72,0.75
        voir:Said=en marche
        etat:ouverte
        clic:Opening@0.5,0.75
        touche:Fin
        attendre:200
        etat:pleine
        touche:Début
        voir:Said=à l'arrêt
        attendre:200
        etat:refermee
        fermer
        """)
    assert p.code == 0, p.sortie + p.erreurs
    noms = ("fermee", "ouverte", "pleine", "refermee")
    vus = {nom: p.etat(nom)["ruled"] for nom in noms}
    angles = [vus[nom]["Butterfly"]["angle"] for nom in noms]
    assert angles[0] == angles[3] == 90 and angles[2] == 0 and 10 < angles[1] < 45, vus
    assert [vus[nom]["Butterfly"]["fill"] for nom in noms] == ["red", "green", "green", "red"], vus
    assert [vus[nom]["Said"]["text"] for nom in noms] == ["à l'arrêt", "en marche", "en marche", "à l'arrêt"], vus
    assert [p.etat(nom)["written"] for nom in noms] == [{}, {}, {"Butterfly": {"fill": "blue"}}, {"Butterfly": {"fill": "blue"}}]


@a_l_ecran
def test_l_exemple(poste, ecran, tmp_path):  # noqa: F811
    """Le four de DemoIHMTextuelle, « Fenêtre : de bureau » dans la fiche de son IHM : rien d'autre ne change, ni ses sources, ni son
    ui.h. Il part de la consigne du dessin, chauffe, trace, écrit son journal ; « À propos » ouvre sa fenêtre ; « Quitter » demande."""
    d = shutil.copytree(os.path.join(ROOT, "examples", "DemoIHMTextuelle"), str(tmp_path / "DemoIHMTextuelle"))
    livre = lit(d, "code", "ui.h")
    exe = construit(poste, fenetre_de(d, kind="desktop"))
    assert lit(d, "code", "ui.h") == livre and dits(d) == []
    p = joue(ecran, tmp_path / "four", exe, FOUR)
    assert (p.code, p.sortie) == (0, ""), p.sortie + p.erreurs
    chaud, ferme, continue_ = (p.etat(nom) for nom in ("chaud", "ferme", "continue"))
    assert chaud["said"]["Log"].splitlines()[0] == "20 °C\tLe four chauffe." and chaud["said"]["Trend"].startswith("Graphe déroulant : 2 courbes, ") and chaud["said"]["Trend"].endswith("noms=Consigne;Température")
    assert int(chaud["said"]["Temperature"].split()[0]) > 25 and ferme["windows"]["About"]["open"] is False
    assert continue_["dialog"] is None and continue_["ended"] is False
