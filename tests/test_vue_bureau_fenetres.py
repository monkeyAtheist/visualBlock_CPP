"""Plusieurs fenêtres dans l'IHM de bureau d'une vue (après la 0.62) : celles qui dépendent d'une autre s'affichent dans elle,
celles qui ne dépendent d'aucune sont de vraies fenêtres du système. Le banc est celui de tests/test_fenetres_ihm.py, sa vue
montrée dans une fenêtre de bureau : un programme compilé une fois, joué sur un écran virtuel par le pilote de la fenêtre
(tests/test_vue_bureau.py, qui dit ce qu'il faut pour cela). Ce qu'on attend est ce que fait la page d'une vue web, essayée par
tests/test_ui_fenetres.py : les mêmes gestes y donnent le même journal.

Une commande du banc qu'aucun élément de sa vue ne règle reçoit ici un interrupteur (avec). De vrais clics, de vraies touches :
xdotool. Sous Windows : tests/test_windows.py, par Wine.

    python3 -m pytest tests/test_vue_bureau_fenetres.py
"""
import copy
import json
import os
import shutil
import types

import pytest

from test_fenetres_ihm import EXEMPLE, MODELE, programme_du_banc
from test_vue_bureau import (  # noqa: F401 (ecran, poste : l'écran virtuel et le cache du poste, pris par leur nom)
    Lance, a_l_ecran, avec_xdotool, construit, couleur_css, ecran, joue, melange, palettes_de_l_editeur, poste, proche,
)
from test_vue_web import lit, verifie, vue_json


@pytest.fixture(scope="module")
def banc(poste, tmp_path_factory):  # noqa: F811
    """Le programme du banc, compilé une fois, et sa vue telle que le programme la porte (vue.json)."""
    d = programme_du_banc(str(tmp_path_factory.mktemp("banc")), "Banc", kind="desktop")
    return types.SimpleNamespace(exe=construit(poste, d), vue=vue_json(d))


def avec(banc, *commandes, dans=None, x=20, y=170, change=None, **racine):  # noqa: F811
    """La vue du banc, et un interrupteur « c_<commande> » par commande nommée : dans la fenêtre du programme, ou « dans » une
    autre. change : { élément: { clé: valeur, ou None pour l'ôter } } ; racine : d'autres clés de la vue."""
    v = copy.deepcopy(banc.vue)
    for k, commande in enumerate(commandes):
        v["items"].append({"id": "c_" + commande, "kind": "switch", "var": commande, "x": x + 100 * (k % 5), "y": y + 60 * (k // 5), **({"in": dans} if dans else {})})
    for ident, cles in (change or {}).items():
        it = next(e for e in v["items"] if e["id"] == ident)
        it.update(cles)
        for cle in [c for c, valeur in cles.items() if valeur is None]:
            del it[cle]
    return {**v, **racine}


def ouvertes(etat):
    """Celles qu'on voit, et où : { fenêtre: (x, y, largeur, hauteur) } — sa place dans celle où elle s'affiche."""
    return {nom: tuple(f[k] for k in "xywh") for nom, f in etat["windows"].items() if f["seen"]}


def ecart(un, autre):
    """Ce qui sépare deux couleurs, d'un canal à l'autre."""
    return sum(abs(a - b) for a, b in zip(un, autre))


def franche(image, fond, x0, y0, x1, y1):
    """La couleur la plus éloignée du fond dans ce rectangle : celle des lettres qui y sont écrites, dont le bord est fondu."""
    return max((image.pixel(x, y) for x in range(x0, x1) for y in range(y0, y1)), key=lambda vue: ecart(vue, fond))


def journal(etat):
    """Les gestes que le diagramme a notés (tests/test_fenetres_ihm.py, ATTENDUS) : « focus reçu|Journal »…"""
    ou = etat["apart"].get("Journal", etat)
    return ou["said"]["e_texte"].splitlines()


@a_l_ecran
def test_une_fenetre_dans_une_autre(banc, ecran, tmp_path):  # noqa: F811
    """Une fenêtre qui dépend d'une autre s'affiche dans elle, à la place que disent ses réglages, sous sa barre, et prend le
    clavier. Sa croix la ferme, avec celles qui en dépendent : le diagramme n'apprend que la fermeture de celle qu'on a fermée,
    et ce qui avait le clavier le retrouve. La rouvrir ne rouvre qu'elle, là où on l'avait laissée."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        attendre:200
        etat:depart
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:ouverte
        clic:Creuse
        voir:#ouvertes=Journal,Reglages,Detail
        attendre:150
        etat:deux
        clic:e_seuil/plus
        glisser:0,200
        appuyer:Reglages/#titre@0.3,0.5
        glisser:30,20
        lacher
        clic:Reglages/#croix
        voir:#ouvertes=Journal
        attendre:150
        etat:fermee
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:rouverte
        fermer
    """)
    depart, ouverte, deux, fermee, rouverte = (p.etat(n) for n in ("depart", "ouverte", "deux", "fermee", "rouverte"))
    assert ouvertes(depart) == {"Journal": (0, 0, 360, 200)} and list(depart["apart"]) == ["Journal"]
    assert ouvertes(ouverte) == {"Reglages": (40, 60, 280, 160), "Journal": (0, 0, 360, 200)}
    assert (ouverte["front"], ouverte["focus"], ouverte["active"]) == ("Reglages", "e_nom", "")
    # Son contenu commence sous sa barre (28 px) et dans son bord (1 px) ; celle qui en dépend, dans son contenu.
    assert ouverte["items"]["Reglages"]["rect"] == [40, 60, 280 + 2, 160 + 28 + 2] and ouverte["items"]["Creuse"]["rect"][:2] == [40 + 1 + 10, 60 + 1 + 28 + 110]
    assert ouvertes(deux)["Detail"] == (100, 30, 160, 90) and deux["items"]["Finit"]["rect"][:2] == [41 + 100 + 1 + 10, 89 + 30 + 1 + 28 + 56]
    assert (deux["front"], deux["focus"]) == ("Detail", "e_seuil")
    assert ouvertes(fermee) == {"Journal": (0, 0, 360, 200)} and (fermee["front"], fermee["focus"]) == ("", "Ouvre")
    assert ouvertes(rouverte) == {"Reglages": (70, 80, 280, 160), "Journal": (0, 0, 360, 200)} and rouverte["focus"] == "e_nom"
    assert [x for x in journal(rouverte) if x.startswith("fenêtre")] == ["fenêtre fermée|Reglages"]
    assert [x for x in p.reglages if "Ouverte" in x] == [f"Ouverte de l'élément « {nom} » = {etat}" for nom, etat in
                                                         (("Reglages", "true"), ("Detail", "true"), ("Reglages", "false"), ("Reglages", "true"))]


@avec_xdotool
def test_une_vraie_fenetre(banc, ecran, tmp_path):  # noqa: F811
    """Une fenêtre qui ne dépend d'aucune est une vraie fenêtre du système, à sa taille, sous son titre : ouverte au départ, elle
    est devant celle du programme sans lui prendre le clavier. Le premier clic y agit. Alt+F4 la ferme : le diagramme l'apprend,
    et le clavier revient à celle du programme. Rouverte, elle est où on l'avait menée ; elle ne dérive pas d'une fois sur
    l'autre. Un clic au même endroit que le précédent, sans que la souris ait bougé, compte encore."""
    etapes = ["voir:#ouvertes=Journal", "attendre:300", "etat:e0", "voir:e_mode=vrai", "attendre:100", "etat:e1"]
    for k in range(2, 6):
        etapes += ["voir:#ouvertes=" + ("Journal" if k % 2 else ""), "attendre:300", f"etat:e{k}"]
    lance = Lance(ecran, tmp_path, banc.exe, "\n".join(etapes + ["voir:#ouvertes=jamais"]), vue=avec(banc, "journalise"))
    grande = "Banc des fen.*tres"
    ou = lambda e: tuple(e["apart"]["Journal"]["window"][k] for k in "xywh")  # noqa: E731
    try:
        e = lance.etat("e0")
        assert e["apart"]["Journal"]["title"] == "Journal" and ou(e)[2:] == (360, 200) and e["active"] == ""
        principale, a_part = lance.fenetre(grande), lance.fenetre("Journal")
        lance.devant(lambda w: w == principale, "au départ, la fenêtre du programme garde le clavier")
        lance.clic(a_part, e["apart"]["Journal"], "e_mode")
        e = lance.etat("e1")
        lance.devant(lambda w: w == a_part, "un clic donne le clavier à la fenêtre où il se fait")
        assert e["active"] == "Journal" and e["apart"]["Journal"]["focus"] == "e_mode" and journal(e) == ["focus reçu|Journal", "clic|Journal"]
        lance.x("windowmove", "--sync", a_part, "700", "480")
        lance.x("key", "alt+F4")
        e = lance.etat("e2")
        lance.devant(lambda w: w == principale, "la fenêtre fermée rend le clavier")
        assert e["apart"] == {} and e["active"] == ""
        lance.clic(principale, e, "c_journalise")
        places = [ou(lance.etat("e3"))]
        lance.devant(lambda w: w == a_part, "une fenêtre qui s'ouvre prend le clavier")
        lance.x("key", "alt+F4")
        lance.etat("e4")
        lance.devant(lambda w: w == principale, "la fenêtre fermée rend le clavier")
        lance.x("click", "1")
        places.append(ou(lance.etat("e5")))
        assert places[0] == places[1] and places[0][2:] == (360, 200) and abs(places[0][0] - 700) <= 4 and abs(places[0][1] - 480) <= 40, places
    finally:
        lance.tue()
        reglages = lance.p.communicate()[1]
    assert reglages.count("Ouverte de l'élément « Journal » = false") == 2


@a_l_ecran
def test_le_clavier_reste_dans_la_fenetre_devant(banc, ecran, tmp_path):  # noqa: F811
    """Tab tourne dans la fenêtre qui a le clavier, et n'en sort pas. Cliquer une fenêtre la passe devant ; sa barre laisse le
    clavier où il est — dans une fenêtre qu'elle contient, celle-ci reste devant —, son fond le lui donne. Un texte tapé est
    pris quand on passe à une autre fenêtre, et y revenir rend le clavier à ce qui l'avait. Le diagramme entend tout cela."""
    tabs = "\n".join(f"touche:Tab\nattendre:60\netat:t{k}" for k in range(1, 4))
    autres = "\n".join(f"touche:{'Maj+' if k > 3 else ''}Tab\nattendre:60\netat:j{k}" for k in range(1, 6))
    p = joue(ecran, tmp_path, banc.exe, f"""
voir:#ouvertes=Journal
clic:Ouvre
voir:#ouvertes=Journal,Reglages
clic:Creuse
voir:#ouvertes=Journal,Reglages,Detail
attendre:150
etat:t0
{tabs}
clic:Reglages/#titre@0.3,0.5
attendre:100
etat:barre
clic:Reglages@0.95,0.95
attendre:100
etat:fond
clic:e_nom
touche:Ctrl+A
taper:Zoé
clic:Journal>#fenetre@0.6,0.98
voir:e_nom=Zoé
attendre:150
etat:j0
{autres}
clic:Double
touche:Ctrl+A
taper:12
clic:Reglages/#titre@0.3,0.5
voir:e_niveau=12
attendre:150
etat:retour
fermer
""")
    assert [p.etat(f"t{k}")["focus"] for k in range(4)] == ["e_seuil", "Finit", "e_seuil", "Finit"]
    assert [(e["front"], e["focus"]) for e in map(p.etat, ("barre", "fond"))] == [("Detail", "Finit"), ("Reglages", "Reglages")]
    assert [p.etat(f"j{k}")["apart"]["Journal"]["focus"] for k in range(6)] == ["Journal", "e_mode", "Interroge", "Double", "Interroge", "e_mode"]
    assert (p.etat("j0")["active"], p.etat("j0")["focus"]) == ("Journal", "")
    retour = p.etat("retour")
    assert (retour["active"], retour["front"], retour["focus"], retour["apart"]["Journal"]["focus"]) == ("", "Reglages", "e_nom", "")
    assert [x for x in journal(retour) if x.startswith("focus")] == [f"focus {quoi}|{nom}" for quoi, nom in (
        ("reçu", "Reglages"), ("perdu", "Reglages"), ("reçu", "Reglages"), ("perdu", "Reglages"), ("reçu", "Journal"), ("perdu", "Journal"), ("reçu", "Reglages"))]
    assert 'nom = "Zoé"' in p.reglages and "niveau = 12" in p.reglages


@a_l_ecran
def test_le_clavier_revient(banc, ecran, tmp_path):  # noqa: F811
    """Fermée, une fenêtre rend le clavier à ce qui l'avait quand elle s'est ouverte ; ramenée devant, à ce qui l'avait dans elle ;
    ouverte de nouveau, elle le donne à son premier élément, qui que ce soit qui l'ait eu avant qu'elle se ferme. Une vraie fenêtre
    aussi."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:ouverte
        clic:Creuse
        voir:#ouvertes=Journal,Reglages,Detail
        attendre:150
        etat:dedans
        clic:Detail/#croix
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:revenu
        clic:e_marche
        clic:c_avance
        attendre:250
        etat:ramenee
        clic:c_replie
        voir:#ouvertes=Journal
        attendre:150
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:rouverte
        clic:Double
        clic:c_referme
        voir:#ouvertes=Reglages
        clic:c_journalise
        voir:#ouvertes=Reglages,Journal
        attendre:250
        etat:vraie
        clic:e_marche
        clic:e_mode
        clic:#fenetre@0.9,0.6
        attendre:150
        etat:par_un_clic
        clic:e_marche
        clic:e_mode
        attendre:80
        fermer:Journal
        voir:#ouvertes=Reglages
        attendre:250
        etat:de_retour
        fermer
    """, vue=avec(banc, "avance", "replie", "referme", "journalise", y=300))
    assert [p.etat(n)["focus"] for n in ("ouverte", "dedans", "revenu", "ramenee", "rouverte")] == ["e_nom", "e_seuil", "Creuse", "e_marche", "e_nom"]
    assert p.etat("vraie")["active"] == "Journal" and p.etat("vraie")["apart"]["Journal"]["focus"] == "e_mode"
    # On quitte la fenêtre du programme pour « Journal ». Un clic à côté de tout y ramène, et ne donne le clavier à rien ; « Journal »
    # fermée, il revient de lui-même à ce qui l'avait.
    assert [(p.etat(n)["active"], p.etat(n)["focus"]) for n in ("par_un_clic", "de_retour")] == [("", ""), ("", "e_marche")]


@a_l_ecran
def test_fermee_pendant_qu_on_y_appuie(banc, ecran, tmp_path):  # noqa: F811
    """Le diagramme ferme une fenêtre pendant que l'utilisateur y tient un bouton enfoncé : le bouton est relâché, comme quand un
    écran s'en va ; et de même quand une autre fenêtre, ouverte entre-temps, a pris le clavier au bouton."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        appuyer:c_replie
        voir:#ouvertes=Journal
        attendre:200
        lacher
        attendre:100
        fermer
    """, vue=avec(banc, "replie", dans="Reglages", x=170, y=66, change={"c_replie": {"kind": "button", "w": 90, "action": "switch-hold"}}))
    assert [x.split(" (")[0] for x in p.reglages if x.startswith("replie")] == ["replie = true", "replie = false"], p.reglages
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    p = joue(ecran, ailleurs, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        appuyer:c_demande
        voir:#ouvertes=Journal,Reglages,Question
        attendre:150
        touche:Tab
        touche:Espace
        voir:#ouvertes=Journal,Question
        attendre:200
        lacher
        attendre:100
        etat:fermee
        fermer
    """, vue=avec(banc, "demande", "replie", dans="Reglages", x=170, y=66, change={
        "c_demande": {"kind": "button", "w": 90, "action": "switch-hold"}, "c_replie": {"in": "Question", "x": 100, "y": 52}}))
    assert p.etat("fermee")["focus"] == "c_replie"
    assert [x.split(" (")[0] for x in p.reglages if x.startswith("demande")] == ["demande = true", "demande = false"], p.reglages


@a_l_ecran
def test_une_modale(banc, ecran, tmp_path):  # noqa: F811
    """Une fenêtre modale retient tout le reste : la fenêtre du programme, celles qui y sont, les vraies fenêtres. Rien n'y prend
    le clavier ni la souris, sous un voile ; elle, si. Un clic à côté la ramène devant. Fermée, tout est rendu."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        capture:avant
        capture:Journal>avant_j.bmp
        clic:Interroge
        voir:#ouvertes=Journal,Reglages,Question
        attendre:150
        etat:retenues
        capture:apres
        capture:Journal>apres_j.bmp
        clic:e_marche
        clic:#fenetre@0.95,0.95
        clic:Journal>#fenetre@0.1,0.85
        taper:oui
        touche:Tab
        attendre:150
        etat:dedans
        touche:Entrée
        clic:Question/#croix
        voir:#ouvertes=Journal,Reglages
        clic:e_marche
        voir:e_marche=vrai
        etat:rendues
        clic:c_demande
        voir:#ouvertes=Journal,Reglages,Question
        attendre:200
        etat:demandee
        fermer
    """, vue=avec(banc, "demande", dans="Journal", x=100, y=150, change={"Interroge": {"y": 200}, "Journal": {"h": 250}}))
    retenues, dedans, rendues = (p.etat(n) for n in ("retenues", "dedans", "rendues"))
    assert (retenues["modal"], retenues["front"], retenues["active"], retenues["focus"]) == ("Question", "Question", "", "e_reponse")
    assert retenues["still"] is False and retenues["apart"]["Journal"]["still"] is True and retenues["apart"]["Journal"]["stops"] == []
    # Au milieu de la zone où elle s'affiche, sous la barre de menus que cette zone ne compte pas.
    x, y, w, h = ouvertes(retenues)["Question"]
    assert (w, h) == (200, 90) and abs(x - (560 - 202) / 2) <= 1 and abs(y - (360 - 120) / 2) <= 1
    assert (dedans["active"], dedans["front"], dedans["focus"], dedans["said"]["e_reponse"], dedans["said"]["e_marche"]) == ("", "Question", "e_reponse", "oui", "faux")
    assert dedans["apart"]["Journal"]["said"]["e_mode"] == "faux" and rendues["modal"] == ""
    assert "marche = true" in p.reglages and [x for x in p.reglages if "Question" in x] == ["Ouverte de l'élément « Question » = true", "Ouverte de l'élément « Question » = false"]
    # Ouverte par le diagramme pendant qu'on est dans une autre : celle où elle s'affiche passe devant, où l'on voit pourquoi rien ne répond.
    demandee = p.etat("demandee")
    assert (demandee["modal"], demandee["active"], demandee["focus"]) == ("Question", "", "e_reponse")
    # Le voile : l'ombre de l'éditeur, à 16 %, sur tout ce qui est retenu — et pas sur elle.
    clair, _ = palettes_de_l_editeur()
    ombre = tuple(int(n) for n in clair["shade"].split(","))
    for avant, apres, points in (("avant", "apres", [(500, 300), (60, 200), (300, 12)]), ("avant_j", "apres_j", [(5, 190), (350, 150)])):
        for point in points:
            assert proche(p.image(apres).pixel(*point), melange(ombre, p.image(avant).pixel(*point), 41 / 255), 2), (apres, point)
    papier = couleur_css(clair["paper"])[:3]
    assert p.image("apres").pixel(int(x) + 180, int(y) + 100) == papier


@a_l_ecran
def test_qui_est_devant_dans_une_fenetre(banc, ecran, tmp_path):  # noqa: F811
    """La dernière qu'on touche passe devant, avec celle où elle est : « Détail », et « Réglages » avec elle, devant « Question »,
    qui n'est pas modale ici. « Toujours devant », « Question » y reste. Un clic où les deux se recouvrent dit laquelle est dessus."""
    scenario = """
        voir:#ouvertes=Journal
        clic:c_detaille
        voir:c_detaille=vrai
        clic:c_montre
        voir:#ouvertes=Journal,Detail,Reglages
        clic:c_demande
        voir:#ouvertes=Journal,Detail,Reglages,Question
        attendre:150
        etat:ouverte
        clic:Detail/#titre@0.15,0.5
        attendre:80
        etat:touchee
        clic:#fenetre@0.557,0.654
        attendre:80
        etat:dessus
        fermer
    """
    for cle, dessus in ((None, "Reglages"), ("top", "Question")):
        dossier = tmp_path / dessus
        dossier.mkdir()
        question = {"modal": None, "at": [200, 120], **({cle: True} if cle else {})}
        p = joue(ecran, dossier, banc.exe, scenario, vue=avec(banc, "detaille", "montre", "demande", y=300, change={"Question": question}))
        assert [p.etat(n)["front"] for n in ("ouverte", "touchee", "dessus")] == ["Question", "Detail", dessus], ouvertes(p.etat("ouverte"))


@a_l_ecran
def test_ce_qui_s_affiche_dans_une_autre(banc, ecran, tmp_path):  # noqa: F811
    """Une fenêtre qui s'affiche dans une modale reste libre, comme elle. Dans une fenêtre grisée, elle ne se règle pas plus que ce
    que celle-ci contient."""
    scenario = """
        voir:#ouvertes=Journal
        clic:c_detaille
        voir:c_detaille=vrai
        clic:c_montre
        voir:#ouvertes=Journal,Detail,Reglages
        attendre:150
        etat:offerte
        clic:e_seuil
        touche:Ctrl+A
        taper:9
        touche:Entrée
        clic:e_marche
        attendre:200
        etat:reglee
        fermer
    """
    dedans = {"e_nom", "e_marche", "Creuse", "e_seuil", "Finit"}
    for cle, attendu in (("modal", ("9", "vrai", dedans)), ("dimmed", ("2.5", "faux", set()))):
        dossier = tmp_path / cle
        dossier.mkdir()
        p = joue(ecran, dossier, banc.exe, scenario, vue=avec(banc, "montre", "detaille", change={"Reglages": {cle: True}}))
        reglee, arrets = p.etat("reglee"), set(p.etat("offerte")["stops"])
        assert (reglee["said"]["e_seuil"], reglee["said"]["e_marche"], arrets & dedans) == attendu, (cle, reglee["said"], arrets)


@a_l_ecran
def test_deplacer_et_retailler(banc, ecran, tmp_path):  # noqa: F811
    """On déplace une fenêtre par sa barre, et on la retaille par ses bords : son contenu, pas moins de 80 sur 40. Elle reste à
    portée dans celle où elle s'affiche. Une fenêtre qui ne se déplace pas, ou ne se retaille pas, reste comme elle est."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        appuyer:Reglages/#titre@0.3,0.5
        glisser:100,50
        lacher
        attendre:80
        etat:menee
        clic:Creuse
        voir:#ouvertes=Journal,Reglages,Detail
        attendre:80
        etat:dedans
        clic:Detail/#croix
        voir:#ouvertes=Journal,Reglages
        appuyer:Reglages/#droite
        glisser:40,0
        lacher
        appuyer:Reglages/#bas
        glisser:0,30
        lacher
        attendre:80
        etat:etiree
        appuyer:Reglages/#coin
        glisser:-900,-900
        lacher
        attendre:80
        etat:serree
        appuyer:Reglages/#titre@0.3,0.5
        glisser:-900,-900
        lacher
        attendre:80
        etat:au_coin
        appuyer:Reglages/#titre@0.9,0.5
        glisser:2000,2000
        lacher
        attendre:80
        etat:au_bout
        fermer
    """)
    assert ouvertes(p.etat("menee"))["Reglages"] == (140, 110, 280, 160)
    assert ouvertes(p.etat("etiree"))["Reglages"] == (140, 110, 320, 190)
    assert ouvertes(p.etat("serree"))["Reglages"] == (140, 110, 80, 40)
    # Il en reste de quoi la reprendre : 48 px de sa barre, d'un côté ou de l'autre ; jamais sa barre au-dessus du bord.
    assert ouvertes(p.etat("au_coin"))["Reglages"] == (48 - 82, 0, 80, 40)
    assert ouvertes(p.etat("au_bout"))["Reglages"] == (560 - 48, 360 - 28, 80, 40)
    # « Détail » ne se retaille pas : elle n'a pas de bords à prendre.
    zones = p.etat("dedans")["zones"]
    assert [z for z in zones if z.startswith("Reglages/")] == ["Reglages/#bas", "Reglages/#coin", "Reglages/#croix", "Reglages/#droite", "Reglages/#titre"]
    assert [z for z in zones if z.startswith("Detail/")] == ["Detail/#croix", "Detail/#titre"]


@a_l_ecran
def test_la_croix(banc, ecran, tmp_path):  # noqa: F811
    """La croix ferme quand on y relâche la souris, pas quand on l'a quittée. Celle où s'affiche une modale ne se ferme pas, ni ne se
    déplace, avant elle."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        appuyer:Reglages/#croix
        glisser:-60,80
        lacher
        attendre:150
        etat:quittee
        clic:Creuse
        voir:#ouvertes=Journal,Reglages,Detail
        attendre:150
        clic:Reglages/#croix
        attendre:150
        appuyer:Reglages/#titre@0.3,0.5
        glisser:40,30
        lacher
        attendre:150
        etat:retenue
        clic:Detail/#croix
        voir:#ouvertes=Journal,Reglages
        attendre:150
        clic:Reglages/#croix
        voir:#ouvertes=Journal
        fermer
    """, vue=avec(banc, change={"Detail": {"modal": True}}))
    quittee, retenue = ouvertes(p.etat("quittee")), ouvertes(p.etat("retenue"))
    assert set(retenue) == {"Journal", "Reglages", "Detail"} and quittee["Reglages"] == retenue["Reglages"], (quittee, retenue)


@a_l_ecran
def test_au_milieu_de_ce_qu_on_voit(banc, ecran, tmp_path):  # noqa: F811
    """La fenêtre du programme est plus petite que ce qu'elle montre, et a défilé : une fenêtre sans place s'y ouvre au milieu de ce
    qu'on voit."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        taille:400x300
        voir:#taille=400x300
        survol:#fenetre@0.9,0.8
        molette:30
        attendre:200
        clic:c_demande
        voir:#ouvertes=Journal,Question
        attendre:200
        etat:ouverte
        fermer
    """, vue=avec(banc, "demande", dans="Journal", x=250, y=100))
    vue = p.etat("ouverte")
    (x, y, w, h), (gauche, haut) = ouvertes(vue)["Question"], vue["origin"]
    assert haut < -50 and abs(x + gauche + w / 2 - 200) <= 8 and abs(y + haut + (h + 30) / 2 - 150) <= 8, (x, y, w, h, vue["origin"])


@a_l_ecran
def test_ce_que_le_diagramme_en_fait(banc, ecran, tmp_path):  # noqa: F811
    """Les nœuds « Méthode » et « Propriétés » ouvrent une fenêtre, la passent devant, la ferment ; lisent si elle est ouverte ;
    lui donnent sa place, sa taille, son titre — dans la fenêtre du programme, et à une vraie. Une fenêtre ouverte dans une autre
    qui ne l'est pas ne se voit pas : elle attend sa parente. Un élément d'une fenêtre fermée ne prend pas le clavier."""
    sc = """
        voir:#ouvertes=Journal
        clic:c_clavier
        clic:c_detaille
        clic:c_lit
        attendre:300
        etat:attend
        clic:c_montre
        voir:#ouvertes=Journal,Detail,Reglages
        attendre:150
        etat:ouvre
        %scoin
        attendre:80
        etat:tiree
        clic:c_place
        voir:#titres=Réglages du banc
        attendre:300
        etat:place
        capture:%sla
        clic:c_avance
        attendre:300
        etat:devant
        clic:c_replie
        voir:#ouvertes=Journal
        attendre:150
        etat:ferme
        fermer
    """
    commandes = ("clavier", "detaille", "lit", "montre", "place", "avance", "replie")
    # Les interrupteurs sont dans une vraie fenêtre, à côté : aucune autre ne les couvre.
    p = joue(ecran, tmp_path / "dans", banc.exe, sc.replace("%scoin", "appuyer:Reglages/#coin\nglisser:50,40\nlacher").replace("%s", "").replace("voir:#titres=Réglages du banc\n", ""),
             vue=avec(banc, *commandes, dans="Journal", x=10, y=200, change={"Journal": {"w": 520, "h": 330}}))
    attend, ouvre, tiree, place, devant, ferme = (p.etat(n) for n in ("attend", "ouvre", "tiree", "place", "devant", "ferme"))
    assert attend["windows"]["Detail"]["open"] is True and ouvertes(attend) == {"Journal": (0, 0, 520, 330)} and attend["focus"] == ""
    assert ouvertes(ouvre) == {"Reglages": (40, 60, 280, 160), "Detail": (100, 30, 160, 90), "Journal": (0, 0, 520, 330)}
    # La taille qu'il écrit remplace celle que l'utilisateur vient de lui donner.
    assert ouvertes(tiree)["Reglages"] == (40, 60, 330, 200) and ouvertes(place)["Reglages"] == (120, 30, 240, 130)
    assert place["windows"]["Reglages"]["title"] == "Réglages du banc"
    # Le diagramme ouvre et passe devant une fenêtre de celle du programme ; il ne prend pas le clavier à une autre pour autant.
    assert devant["front"] == "Reglages" and ouvertes(ferme) == {"Journal": (0, 0, 520, 330)} and [e["active"] for e in (ouvre, place, devant, ferme)] == ["Journal"] * 4
    # « Réglages » sans parente : une vraie fenêtre ; ce que le diagramme écrit y vaut de même, et la place est celle de l'écran.
    p = joue(ecran, tmp_path / "part", banc.exe, sc.replace("%scoin", "").replace("%s", "Reglages>").replace("voir:#titres=", "voir:Reglages>#titre="),
             vue=avec(banc, *commandes, dans="Journal", x=10, y=200, change={"Journal": {"w": 520, "h": 330}, "Reglages": {"parent": None}}))
    ouvre, place, devant, ferme = (p.etat(n) for n in ("ouvre", "place", "devant", "ferme"))
    assert sorted(ouvre["apart"]) == ["Journal", "Reglages"] and ouvertes(ouvre["apart"]["Reglages"])["Detail"] == (100, 30, 160, 90) and ouvre["active"] == "Reglages"
    f = place["apart"]["Reglages"]["window"]
    assert (f["w"], f["h"]) == (240, 130) and 0 <= f["x"] - 120 <= 4 and 0 <= f["y"] - 30 <= 40 and place["apart"]["Reglages"]["title"] == "Réglages du banc", f
    assert devant["active"] == "Reglages" and list(ferme["apart"]) == ["Journal"] and ferme["active"] == "Journal"


@a_l_ecran
def test_une_boite_de_dialogue(banc, ecran, tmp_path):  # noqa: F811
    """La boîte de dialogue que le programme attend se montre dans la fenêtre qui a le clavier, et là seulement ; les autres
    attendent. Si la fenêtre qui la montre se ferme, elle passe dans celle du programme. Répondue, tout est rendu."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:c_avertit
        voir:#boite=Continuer ?
        attendre:150
        etat:la
        clic:#fenetre@0.95,0.95
        attendre:100
        etat:encore
        fermer:Journal
        voir:#ouvertes=
        attendre:150
        etat:ici
        clic:boite/0
        voir:#boite=
        clic:Ouvre
        voir:#ouvertes=Reglages
        etat:rendue
        fermer
    """, vue=avec(banc, "avertit", dans="Journal", x=10, y=130))
    la, encore, ici, rendue = (p.etat(n) for n in ("la", "encore", "ici", "rendue"))
    assert la["dialog"] is None and la["still"] is True and la["apart"]["Journal"]["dialog"]["text"] == "Continuer ?" and la["active"] == "Journal"
    assert encore["active"] == "Journal" and encore["apart"]["Journal"]["dialog"]["text"] == "Continuer ?"
    assert ici["dialog"]["text"] == "Continuer ?" and ici["apart"] == {} and ici["still"] is False and rendue["dialog"] is None


@a_l_ecran
def test_la_fin_et_la_fermeture(banc, ecran, tmp_path):  # noqa: F811
    """Le diagramme finit, et les fenêtres restent sur les résultats : plus rien ne s'y règle, aucune modale ne retient plus les
    autres, et chacune se ferme — même celle qui n'avait pas de croix. Fermer celle du programme les ferme toutes, par la
    méthode du diagramme comme par un article de menu."""
    p = joue(ecran, tmp_path / "fin", banc.exe, """
        voir:#ouvertes=Journal
        fermer:Journal
        attendre:200
        clic:Ouvre
        clic:Interroge
        voir:#ouvertes=Journal,Reglages,Question
        clic:c_stop
        voir:#fin=1
        attendre:200
        etat:finie
        clic:e_marche
        clic:Question/#croix
        voir:#ouvertes=Journal,Reglages
        clic:Reglages/#croix
        voir:#ouvertes=Journal
        fermer:Journal
        voir:#ouvertes=
        etat:seule
        fermer
    """, vue=avec(banc, "stop", dans="Question", x=10, y=70, change={"Journal": {"closable": False}, "Question": {"h": 140}}))
    finie, seule = p.etat("finie"), p.etat("seule")
    assert (finie["modal"], finie["title"], finie["apart"]["Journal"]["title"], finie["apart"]["Journal"]["still"]) == ("", "Banc des fenêtres — terminé", "Journal", False)
    assert "marche = true" not in p.reglages and seule["apart"] == {} and p.code == 0
    for nom, geste in (("methode", "clic:c_ferme"), ("menu", "clic:Barre/fenetres\nattendre:100\nclic:Barre/quitter")):
        p = joue(ecran, tmp_path / nom, banc.exe, "voir:#ouvertes=Journal\n" + geste + "\nattendre:20000\netat:jamais\n", vue=avec(banc, "ferme"), delai=15)
        assert p.code == 0 and "stop = true" in p.reglages, nom


@a_l_ecran
def test_un_bouton_un_article_ouvrent_et_ferment(banc, ecran, tmp_path):  # noqa: F811
    """Un bouton d'écran et un article de menu ouvrent une fenêtre, ou ferment celle où ils sont ; une fenêtre déjà ouverte passe
    devant. Fermée par eux, le diagramme l'apprend, comme par sa croix. Un article vers une fenêtre que la vue n'a pas est
    grisé. Une vraie fenêtre s'ouvre à la place que disent ses réglages, et celle qui en dépend, dans elle."""
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Barre/fenetres
        attendre:100
        clic:Barre/perdue
        attendre:100
        etat:perdue
        clic:Barre/outils
        voir:#ouvertes=Journal,Outils
        attendre:200
        etat:outils
        clic:Journalise
        attendre:200
        etat:journal
        clic:Ouvre
        clic:Creuse
        voir:#ouvertes=Journal,Outils,Reglages,Detail
        attendre:100
        etat:creusee
        clic:Finit
        voir:#ouvertes=Journal,Outils,Reglages
        clic:c_grossit
        voir:#ouvertes=Journal,Outils,Reglages,Loupe
        attendre:150
        appuyer:Loupe/#titre
        glisser:40,40
        lacher
        clic:Loupe/#titre@0.97,0.5
        attendre:100
        etat:loupe
        fermer:Outils
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:fin
        fermer
    """, vue=avec(banc, "grossit", x=440, y=280))
    perdue, outils, journal_, loupe, fin = (p.etat(n) for n in ("perdue", "outils", "journal", "loupe", "fin"))
    assert perdue["menu"] is not None and ouvertes(perdue) == {"Journal": (0, 0, 360, 200)}
    f = outils["apart"]["Outils"]["window"]
    assert (f["w"], f["h"]) == (320, 220) and 0 <= f["x"] - 700 <= 4 and 0 <= f["y"] - 80 <= 40 and outils["active"] == "Outils", f
    assert outils["apart"]["Outils"]["focus"] == "Journalise" and (journal_["active"], journal_["apart"]["Journal"]["focus"]) == ("Journal", "e_mode")
    # Un bouton sans texte porte le titre de la fenêtre qu'il ouvre.
    assert [p.etat("creusee")["said"][b] for b in ("Ouvre", "Creuse", "Finit")] == ["Réglages…", "Détail", "Fermer"]
    # « Loupe » n'a pas de croix et ne se déplace pas ; elle est au milieu de la fenêtre dont elle dépend.
    zones = loupe["apart"]["Outils"]["zones"]
    assert "Loupe/#titre" in zones and "Loupe/#croix" not in zones and ouvertes(loupe["apart"]["Outils"])["Loupe"] == (84, 55, 150, 80)
    assert [x for x in journal(fin) if x.startswith("fenêtre")] == ["fenêtre fermée|Detail", "fenêtre fermée|Outils"]


@a_l_ecran
def test_un_graphe_dans_une_vraie_fenetre(banc, ecran, tmp_path):  # noqa: F811
    """Un graphe déroulant, dans une fenêtre qu'on ouvre plus tard : le programme en a gardé chaque écriture depuis le début."""
    v = avec(banc, "avance")
    v["items"].append({"id": "c_pas", "kind": "field", "var": "pas", "x": 220, "y": 170, "w": 120})
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:c_pas/plus
        voir:c_pas=1
        clic:c_pas/plus
        voir:c_pas=2
        clic:c_pas/plus
        voir:c_pas=3
        clic:Barre/fenetres
        attendre:100
        clic:Barre/outils
        voir:#ouvertes=Journal,Outils
        voir:e_onde~4 points
        etat:graphe
        fermer
    """, vue=v)
    assert p.etat("graphe")["apart"]["Outils"]["said"]["e_onde"].startswith("Graphe déroulant : 1 courbe, 4 points")


@a_l_ecran
def test_un_systeme_qui_n_en_montre_qu_une(banc, ecran, tmp_path):  # noqa: F811
    """Un programme en plein écran, ou un système qui n'ouvre pas une autre fenêtre : celles qui ne dépendent d'aucune
    s'affichent dans la sienne, avec leur barre et leur croix ; au départ, elle garde le clavier."""
    sc = """
        voir:#ouvertes=Journal
        attendre:300
        etat:a
        clic:e_mode
        voir:e_mode=vrai
        appuyer:Journal/#titre@0.3,0.5
        glisser:30,20
        lacher
        clic:Journal/#croix
        voir:#ouvertes=
        clic:Barre/fenetres
        attendre:100
        clic:Barre/outils
        voir:#ouvertes=Outils
        attendre:200
        etat:b
        fermer
    """
    for nom, env, v, place in (("refus", {"FILAIRE_BUREAU_SEULE": "1"}, None, (99, 65, 360, 200)), ("plein", None, avec(banc, start="fullscreen"), None)):
        p = joue(ecran, tmp_path / nom, banc.exe, sc, env=env, vue=v)
        a, b = p.etat("a"), p.etat("b")
        assert a["apart"] == b["apart"] == {} and (a["front"], a["focus"], b["front"], b["focus"]) == ("Journal", "", "Outils", "Journalise"), nom
        assert place is None or ouvertes(a)["Journal"] == place
        assert [x for x in p.reglages if "Ouverte" in x] == ["Ouverte de l'élément « Journal » = false", "Ouverte de l'élément « Outils » = true"], nom


@a_l_ecran
def test_a_l_echelle(banc, ecran, tmp_path):  # noqa: F811
    """Une fenêtre dont le contenu suit la taille : celles qui s'affichent dans elle sont à son échelle, et se déplacent à
    celle-ci ; une vraie fenêtre reste à sa taille, et montre plus ou moins de son contenu. Chacune suit l'échelle de l'écran où
    elle est."""
    p = joue(ecran, tmp_path / "vue", banc.exe, """
        voir:#ouvertes=Journal
        taille:840x540
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        appuyer:Reglages/#titre@0.3,0.5
        glisser:90,60
        lacher
        taille:Journal>200x120
        attendre:200
        etat:a
        fermer
    """, vue=avec(banc, fit="scale"))
    a = p.etat("a")
    assert a["scale"] == 1.5 and ouvertes(a)["Reglages"] == (100, 100, 280, 160) and [a["zones"]["Reglages/#bas"][k] for k in (0, 2)] == [150, 150 + 282 * 1.5]
    j = a["apart"]["Journal"]
    assert j["scale"] == 1 and j["bars"] == [True, True] and j["items"]["e_mode"]["rect"][:2] == [10, 150]
    p = joue(ecran, tmp_path / "ecran", banc.exe, """
        voir:#ouvertes=Journal
        ecran:Journal>1.5
        attendre:200
        etat:journal
        ecran:1.5
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        clic:Barre/fenetres
        attendre:100
        clic:Barre/outils
        voir:#ouvertes=Journal,Reglages,Outils
        attendre:200
        etat:deux
        fermer
    """)
    j, deux = p.etat("journal"), p.etat("deux")
    assert (j["scale"], j["apart"]["Journal"]["scale"]) == (1, 1.5) and [j["apart"]["Journal"]["window"][k] for k in "wh"] == [540, 300]
    assert deux["scale"] == 1.5 and [deux["window"][k] for k in "wh"] == [840, 540] and deux["zones"]["Reglages/#droite"][1] == 90
    assert deux["apart"]["Outils"]["scale"] == 1.5 and [deux["apart"]["Outils"]["window"][k] for k in "wh"] == [480, 330]


@a_l_ecran
def test_des_ecrans_et_des_fenetres(banc, ecran, tmp_path):  # noqa: F811
    """Les écrans sont ceux de la fenêtre du programme : une autre se voit quel que soit l'écran, et le reste quand il change. Un
    bouton d'écran posé dans une vraie fenêtre change celui de la fenêtre du programme, et suit l'écran montré : au dernier,
    « Suivant » ne mène plus nulle part."""
    v = avec(banc, change={"Ouvre": {"screen": "un"}, "e_niveau": {"screen": "deux"}, "Journal": {"h": 250}})
    v["screens"] = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]
    v["items"].append({"id": "Suit", "kind": "goto", "in": "Journal", "x": 150, "y": 200, "to": "+1"})
    p = joue(ecran, tmp_path, banc.exe, """
        voir:#ouvertes=Journal
        clic:Ouvre
        voir:#ouvertes=Journal,Reglages
        attendre:150
        etat:un
        clic:Suit
        voir:#ecran=deux
        attendre:150
        etat:deux
        clic:Suit
        attendre:150
        etat:encore
        fermer
    """, vue=v)
    un, deux, encore = (p.etat(n) for n in ("un", "deux", "encore"))
    assert "Ouvre" in un["items"] and "e_niveau" not in un["items"] and "Ouvre" not in deux["items"] and "e_niveau" in deux["items"]
    assert sorted(ouvertes(un)) == sorted(ouvertes(deux)) == ["Journal", "Reglages"] and encore["screen"] == "deux"
    assert "Suit" in un["apart"]["Journal"]["stops"] and "Suit" not in deux["apart"]["Journal"]["stops"]


@a_l_ecran
def test_ce_qu_elles_dessinent(banc, ecran, tmp_path):  # noqa: F811
    """Dans les deux thèmes : le bord, la barre, le fond et l'ombre d'une fenêtre qui s'affiche dans une autre, aux couleurs de
    l'éditeur et aux mesures de web/style.css ; le titre de celle qui n'est pas devant, plus pâle. Une vraie fenêtre n'a ni bord
    ni barre : son contenu remplit la sienne, sur le fond qu'elle se règle. Une fenêtre grisée : ce qu'elle montre est estompé, et ne
    se règle plus."""
    for theme, palette in zip(("light", "dark"), palettes_de_l_editeur()):
        p = joue(ecran, tmp_path / theme, banc.exe, """
            voir:#ouvertes=Journal
            clic:Ouvre
            voir:#ouvertes=Journal,Reglages
            clic:Creuse
            voir:#ouvertes=Journal,Reglages,Detail
            clic:Reglages@0.5,0.95
            attendre:200
            capture:devant
            clic:#fenetre@0.95,0.95
            attendre:200
            etat:a
            capture:a
            capture:Journal>j.bmp
            fermer
        """, vue=avec(banc, theme=theme))
        a, image, seule = p.etat("a"), p.image("a"), p.image("j")
        couleur = lambda nom: couleur_css(palette[nom])[:3]  # noqa: E731
        ombre = tuple(int(n) for n in palette["shade"].split(","))
        papier = couleur("paper")
        x, y = 40, 60
        assert image.pixel(x, y + 100) == image.pixel(x + 281, y + 100) == image.pixel(x + 150, y) == image.pixel(x + 150, y + 189) == couleur("ink"), theme
        assert image.pixel(x + 200, y + 5) == couleur("panel-2") and image.pixel(x + 200, y + 28) == couleur("ink") and image.pixel(x + 250, y + 170) == papier, theme
        assert proche(image.pixel(x + 283, y + 100), melange(ombre, papier, 46 / 255), 2) and proche(image.pixel(x + 100, y + 192), melange(ombre, papier, 46 / 255), 2), theme
        assert image.pixel(x + 100, y + 195) == papier and seule.pixel(0, 0) == seule.pixel(359, 199) == papier, theme
        titre = lambda vu: franche(vu, couleur("panel-2"), x + 8, y + 5, x + 80, y + 24)  # noqa: E731
        assert a["front"] == "" and proche(titre(image), couleur("slate"), 25) and proche(titre(p.image("devant")), couleur("ink"), 25), (theme, titre(image), titre(p.image("devant")))
        nette = franche(seule, papier, 10, 150, 60, 175)
    p = joue(ecran, tmp_path / "grise", banc.exe, """
        voir:#ouvertes=Journal
        attendre:150
        capture:Journal>j.bmp
        clic:c_equipe
        voir:#ouvertes=Journal,Outils
        attendre:150
        capture:Outils>o.bmp
        clic:Ouvre
        voir:#ouvertes=Journal,Outils,Reglages
        attendre:150
        clic:e_marche
        clic:Reglages/#croix
        appuyer:Reglages/#titre@0.3,0.5
        glisser:60,40
        lacher
        clic:e_mode
        attendre:150
        etat:a
        fermer
    """, vue=avec(banc, "equipe", theme="dark", change={"Reglages": {"dimmed": True}, "Journal": {"dimmed": True}, "Outils": {"fill": "#204060"}}))
    a, pale = p.etat("a"), franche(p.image("j"), papier, 10, 150, 60, 175)
    assert 0.3 * ecart(nette, papier) < ecart(pale, papier) < 0.7 * ecart(nette, papier), (nette, pale, papier)
    assert ouvertes(a)["Reglages"] == (40, 60, 280, 160) and (a["said"]["e_marche"], a["apart"]["Journal"]["said"]["e_mode"]) == ("faux", "faux")
    assert p.image("o").pixel(2, 2) == p.image("o").pixel(316, 216) == (0x20, 0x40, 0x60)


@a_l_ecran
def test_l_exemple_dans_des_fenetres_de_bureau(poste, ecran, tmp_path):  # noqa: F811
    """DemoVueFenetres, une étuve simulée, dont on règle la fenêtre « de bureau » sans rien y changer d'autre. Le projet se vérifie
    sans une remarque. « Réglages » s'ouvre dans la fenêtre du programme, et « Seuil d'alarme » dans « Réglages » ; la consigne au
    plus haut, le diagramme ouvre « Alarme », et « Journal », une vraie fenêtre, à sa place à l'écran ; la consigne au plus bas,
    « Alarme » se ferme seule. « Réglages » fermée par son bouton, le journal a sa seconde ligne. « Quitter », une modale, retient
    les autres fenêtres ; « Oui » finit le programme."""
    d = str(tmp_path / "DemoVueFenetres")
    shutil.copytree(EXEMPLE, d)
    modele = json.loads(lit(d, *MODELE.split("/")))
    modele["window"]["kind"] = "desktop"
    with open(os.path.join(d, *MODELE.split("/")), "w", encoding="utf-8") as f:
        json.dump(modele, f, ensure_ascii=False)
    assert verifie(d) == (0, [], [])
    exe = construit(poste, d)
    p = joue(ecran, tmp_path / "joue", exe, """
        voir:cadran~2
        clic:ouvre
        voir:#ouvertes=reglages
        clic:alarmer
        voir:#ouvertes=reglages,seuils
        attendre:150
        etat:reglages
        clic:consigne@0.5,0.6
        touche:Fin
        voir:#ouvertes=reglages,seuils,journal,alarme
        attendre:200
        etat:alarme
        clic:consigne@0.5,0.6
        touche:Début
        voir:#ouvertes=reglages,seuils,journal
        clic:referme
        voir:#ouvertes=journal
        clic:finit
        voir:#ouvertes=journal,sortie
        attendre:200
        etat:sortie
        clic:ouvre
        attendre:150
        etat:retenue
        clic:oui
    """)
    assert p.code == 0, p.erreurs
    reglages, alarme, sortie, retenue = (p.etat(n) for n in ("reglages", "alarme", "sortie", "retenue"))
    assert ouvertes(reglages) == {"reglages": (40, 50, 300, 190), "seuils": (100, 50, 180, 60)} and reglages["focus"] == "seuil"
    assert ouvertes(alarme)["alarme"] == (374, 210, 230, 70) and list(alarme["apart"]) == ["journal"]
    assert [alarme["apart"]["journal"]["window"][k] for k in "wh"] == [340, 220]
    assert list(ouvertes(sortie)) == ["journal", "sortie"] == list(ouvertes(retenue)), (ouvertes(sortie), ouvertes(retenue))
