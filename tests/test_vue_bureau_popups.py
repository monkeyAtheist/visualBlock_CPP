"""Les popups et les notifications dans la fenêtre de bureau d'une vue (après la 0.62), qui les redessine comme la page d'une vue web
(web/js/dialogbox.js). Des programmes compilés une fois, joués sur un écran virtuel par le pilote de la fenêtre
(tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit ce qu'il faut pour cela).

La suite des popups, celle des essais dans une page, à laquelle on répond au clavier et à la souris ; celles qui se ferment au bout de
leur temps ; la couleur de chaque nature, dans les deux thèmes ; les mesures de la page, quand un navigateur est là pour les dire ; une
fenêtre trop petite, et la liste qui s'y déplie ; un trait net à une autre échelle ; les notifications dans leurs coins ; deux fenêtres,
dont une seule a le clavier.

Le cœur : tests/test_popups.py ; dans une page et dans l'éditeur : tests/test_ui_popups.py.

    python3 -m pytest tests/test_vue_bureau_popups.py
"""
import re

import pytest

from harness import chromium_des_essais
from test_core import node, wire
from test_popups import LONGUES, NATURES, RENDU, SUITE, avis, deux_fenetres, rendu, suite
from test_vue_bureau import (  # noqa: F401 (ecran, poste : l'écran virtuel et le cache du poste, pris par leur nom)
    a_l_ecran, couleur_css, ecran, joue, palettes_de_l_editeur, poste, programme_de,
)

FENETRE = {"title": "Popups", "w": 620, "h": 460}
MENUS = [("choose", dict(title=titre, text=texte, items=[f"Réponse {k}" for k in range(1, 31)], first=20, look="menu"), {"rank": rang})
         for titre, texte, rang in (("En haut", "", "un"), ("En bas", "Un\nDeux\nTrois\nQuatre\nCinq", "deux"))]
TEMPS = [("show", dict(title="Tenue", count=2, late="a", delay=1), {"button": "tenue"}),
         ("check", dict(title="Cochée d'avance", items=["un"], on=[True], late="a", delay=0.3), {"button": "tenue_cochee"}),
         ("prompt", dict(title="Tenue, par B", value="avant", late="b", delay=0.3), {"button": "tenue_b", "out": "tenue_texte"}),
         ("check", dict(title="Rien de coché", items=["un"], rule="all", late="a", delay=1), {"button": "vide", "ok": "vide_ok"}),
         ("number", dict(title="Hors de ses bornes", value=9, high=5, late="a", delay=1), {"button": "hors"}),
         ("check", dict(title="Cochée", items=["un"], rule="all", late="a", delay=2), {"button": "cochee", "ok": "cochee_ok", "all": "toutes"}),
         ("prompt", dict(title="Par B", value="avant", late="b", delay=1), {"button": "par_b", "out": "texte"})]
COULEURS = {"info": "info", "success": "ok", "warning": "warn", "error": "err", "question": "ask"}   # la variable de chaque nature, dans web/style.css


class Programmes:
    """Les programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, poste, racine):  # noqa: F811
        self.poste, self.racine, self.faits = poste, racine, {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            quoi, elements, fenetre = {
                "Suite": (suite, [], {}), "Longues": (lambda: suite(LONGUES), [], {}), "Menus": (lambda: suite(MENUS), [], {}), "Temps": (lambda: suite(TEMPS), [], {}), "Natures": (natures, [], {}),
                "Avis": (avis, [{"id": "encore", "kind": "switch", "var": "encore", "x": 20, "y": 420}], {"stop": "stop"}),
                "Fenetres": (deux_fenetres, [{"id": "note", "kind": "text", "var": "note", "x": 20, "y": 20}, {"id": "nom", "kind": "text", "var": "nom", "in": "Journal", "x": 10, "y": 10},
                                             {"id": "Journal", "kind": "popup", "x": 20, "y": 500, "w": 300, "h": 200, "text": "Journal", "shown": True},
                                             *[{"id": var + ou, "kind": "switch", "var": var, "x": 20 + 110 * k, "y": 120, **({"in": "Journal"} if ou == "La" else {})}
                                               for k, var in enumerate(("demande", "avise")) for ou in ("Ici", "La")]], {"stop": "stop"}),
            }[nom]
            _, self.faits[nom] = programme_de(self.poste, self.racine, nom, quoi(), elements, **{**FENETRE, **fenetre})
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(poste, tmp_path_factory):  # noqa: F811
    return Programmes(poste, tmp_path_factory.mktemp("popups"))


def natures():
    """Une popup de chaque nature, et une neutre ; la dernière a une image."""
    noeuds = [node(n, "popup.show", 40 + 300 * k, 40, nature=n, title=n, text="Un texte.", closable=True) for k, n in enumerate(["neutral", *NATURES])]
    noeuds += [node("i", "image.new", 1900, 300), node("image", "popup.show", 2200, 40, title="image")]
    return noeuds, [wire(1, ("i", "out"), ("image", "picture"))], []


def taille(boite):
    return round(boite[2] - boite[0]), round(boite[3] - boite[1])


def dedans(petite, grande, marge=0.5):
    return petite[0] >= grande[0] - marge and petite[1] >= grande[1] - marge and petite[2] <= grande[2] + marge and petite[3] <= grande[3] + marge


# Ce que fait « joue », dans tests/test_ui_popups.py, dit au pilote de la fenêtre. Chaque popup est relevée quand elle s'ouvre.
SCENARIO = """
    voir:#boite~Prêt ?
    voir:#clavier=boite/0
    attendre:200
    etat:p0
    touche:Échap
    attendre:100
    voir:#boite~Prêt ?
    clic:boite/2
    voir:#boite~Cochez chaque point
    voir:#clavier=boite/case1
    attendre:200
    etat:p1
    touche:Entrée
    attendre:100
    voir:#boite~Cochez chaque point
    touche:Espace
    voir:boite/note=Cochez toutes les cases pour continuer.
    clic:boite/case2
    voir:boite/note=
    clic:boite/case0
    voir:boite/note=Cochez toutes les cases pour continuer.
    clic:boite/case0
    voir:boite/note=
    touche:Entrée
    voir:#boite=Voies
    voir:boite/note=Cochez au moins une case pour continuer.
    attendre:200
    etat:p2
    clic:boite/case1
    clic:boite/0
    voir:#boite=Cycle
    voir:boite/note=Choisissez une réponse pour continuer.
    attendre:200
    etat:p3
    clic:boite/choix2
    touche:Haut
    touche:Entrée
    voir:#boite=Voie
    voir:boite/menu=Choisir…
    attendre:200
    etat:p4
    clic:boite/menu
    clic:boite/menu/2
    voir:boite/menu=B
    clic:boite/menu
    clic:boite/menu/0
    voir:boite/menu=Choisir…
    clic:boite/0
    voir:#boite=Et ensuite ?
    voir:#clavier=boite/choix0
    attendre:200
    etat:p5
    touche:Tab
    voir:#clavier=boite/choix1
    touche:Entrée
    voir:#boite=Votre nom
    voir:#clavier=boite/saisie
    voir:boite/note=Écrivez quelque chose pour continuer.
    attendre:200
    etat:p6
    taper:Zoé Martin
    touche:Entrée
    voir:#boite=Code
    attendre:200
    taper:1234
    attendre:100
    etat:p7
    clic:boite/1
    voir:#boite=Remarques
    attendre:200
    etat:p8
    taper:, deux
    touche:Entrée
    taper:trois
    touche:Ctrl+Entrée
    voir:#boite=Tension
    voir:boite/note=Un nombre de 0 à 24.
    attendre:200
    etat:p9
    taper:30
    touche:Entrée
    voir:boite/note=Un nombre de 0 à 24 est attendu.
    taper:douze
    voir:boite/note=Un nombre de 0 à 24.
    touche:Entrée
    voir:boite/note=Un nombre est attendu, par exemple 12 ou 3,5.
    taper:12,5
    touche:Entrée
    voir:#boite=Consigne
    voir:boite/curseur=5
    attendre:200
    etat:p10
    touche:Droite
    voir:boite/curseur=5.5
    touche:Droite
    touche:Entrée
    voir:#boite=Rang
    attendre:200
    etat:p11
    taper:7,5
    touche:Entrée
    voir:boite/note=Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.
    taper:0x7
    touche:Entrée
    voir:#boite=Elle se ferme seule.
    voir:boite/reste~Se ferme dans
    etat:p12
    voir:#boite=A, au bout du temps.
    voir:boite/reste~OK (
    etat:p13
    voir:#boite=Une croix
    voir:#clavier=boite/croix
    attendre:200
    etat:p14
    touche:Échap
    voir:#fin=1
    fermer
"""


@pytest.fixture(scope="module")
def jouee(programmes, ecran, tmp_path_factory):  # noqa: F811
    """La suite, répondue dans la fenêtre : ce que le programme en a rendu, et l'état de la fenêtre à chaque popup."""
    return joue(ecran, tmp_path_factory.mktemp("suite"), programmes["Suite"], SCENARIO, delai=90)


@a_l_ecran
def test_la_suite(jouee):
    """Les mêmes popups que dans une page, et les mêmes réponses. A n'agit que s'il a ce qu'il attend ; Entrée va à la ligne dans un texte
    de plusieurs lignes ; un nombre hors de ses bornes est refusé, et le dit ; une popup se ferme seule au bout de son temps."""
    assert jouee.code == 0
    assert rendu(jouee.sortie.splitlines()) == RENDU, jouee.sortie
    boites = [jouee.etat(f"p{k}")["dialog"] for k in range(len(SUITE))]
    for (_, reglages, _), b in zip(SUITE, boites):
        assert (b["title"], b["text"], b["nature"]) == (reglages.get("title", ""), reglages.get("text", ""), reglages.get("nature", "")), b
    assert boites[0]["buttons"] == ["Oui", "Non", "Plus tard"] and (boites[1]["on"], boites[2]["on"]) == ("100", "00") and boites[3]["pick"] == -1
    assert (boites[7]["value"], boites[9]["value"], boites[10]["value"], boites[11]["value"]) == ("1234", "0", "5", "2")
    # Elle a ce qui s'y règle, et rien d'autre ne se règle derrière.
    zones = [sorted(z.removeprefix("boite/") for z in jouee.etat(f"p{k}")["zones"]) for k in range(len(SUITE))]
    assert zones[0] == ["0", "1", "2"] and zones[1] == ["0", "1", "case0", "case1", "case2"] and zones[3] == ["0", "1", "choix0", "choix1", "choix2"]
    assert zones[4] == ["0", "1", "menu"] and zones[5] == ["choix0", "choix1"] and zones[6] == zones[8] == zones[9] == ["0", "1", "saisie"]
    assert zones[10] == ["0", "1", "curseur"] and zones[12] == [] and zones[13] == ["0"] and zones[14] == ["croix"]


# Dans la page d'une vue dessinée : la taille de la popup, et la place de ses boutons, de ses cases, de son champ.
MESURES = """(b) => {
  const o = b.getBoundingClientRect(), r = (e) => { const x = e.getBoundingClientRect(); return [x.left - o.left, x.top - o.top, x.right - o.left, x.bottom - o.top]; };
  const zones = {};
  const boutons = [...b.querySelectorAll('.filaire-boutons button')].reverse();
  const direct = b.querySelector('.prog-answers') ? 1 : 0;
  boutons.forEach((e, k) => { zones[String(k + direct)] = r(e); });
  b.querySelectorAll('.prog-item').forEach((e, k) => { zones[(e.querySelector('[type=radio]') ? 'choix' : 'case') + k] = r(e); });
  b.querySelectorAll('.prog-answer').forEach((e, k) => { zones['choix' + k] = r(e); });
  for (const [cle, quoi] of [['menu', 'select'], ['saisie', 'input[type=text], input[type=password], textarea'], ['croix', '.prog-cross']]) { const e = b.querySelector(quoi); if (e) zones[cle] = r(e); }
  return { taille: [o.width, o.height], zones };
}"""


@a_l_ecran
def test_les_mesures_de_la_page(jouee, programmes, tmp_path):
    """La popup de la fenêtre a la taille de celle qu'une page dessine, à deux pixels près, et ce qui s'y règle est au même endroit."""
    pytest.importorskip("playwright.sync_api", reason="il faut Playwright et un Chromium pour mesurer la page")
    from playwright.sync_api import sync_playwright
    from test_core import cli
    from test_face_avant import projet
    from test_ihm_transport import Ihm
    from test_ui_popups import joue as joue_dans_la_page
    from test_vue_web import vue
    d = vue(projet(tmp_path, {"Main": suite()}, nom="Page"), {"format": 2, "window": FENETRE, "items": []}, {})
    code, out = cli("build", d)
    assert code == 0, out
    mesures = []
    i = Ihm(f"{d}/build/bin/Page", bonjour=False, env={"FILAIRE_IHM_BROWSER": "aucun"})
    try:
        with sync_playwright() as p:
            try:
                navigateur = p.chromium.launch(executable_path=chromium_des_essais())
            except Exception as err:
                pytest.skip(f"il faut un Chromium pour mesurer la page : {str(err).splitlines()[0]}")
            page = navigateur.new_page(viewport={"width": FENETRE["w"], "height": FENETRE["h"]})
            page.goto(f"http://127.0.0.1:{i.port}/?t={i.jeton}")
            joue_dans_la_page(page, page.locator("dialog.filaire-boite"), lambda b: mesures.append(b.evaluate(MESURES)))
            navigateur.close()
    finally:
        i.tue()
    assert len(mesures) == len(SUITE)
    for k, (_, reglages, _) in enumerate(SUITE):
        etat = jouee.etat(f"p{k}")
        x, y, _, _ = etat["dialog"]["box"]
        ici, la = taille(etat["dialog"]["box"]), mesures[k]["taille"]
        assert abs(ici[0] - la[0]) <= 1 and abs(ici[1] - la[1]) <= 2, (reglages, ici, la)
        for cle, zone in mesures[k]["zones"].items():
            lue = [v - (x, y)[n % 2] for n, v in enumerate(etat["zones"]["boite/" + cle])]
            # De haut en bas : au pixel. En largeur, un bouton suit son texte, que chacune écrit avec sa police.
            assert abs(lue[1] - zone[1]) <= 2.5 and abs(lue[3] - zone[3]) <= 2.5, (reglages, cle, lue, zone)
            assert abs(lue[0] - zone[0]) <= 12 and abs(lue[2] - zone[2]) <= 12, (reglages, cle, lue, zone)


@a_l_ecran
def test_au_bout_de_son_temps(programmes, ecran, tmp_path):  # noqa: F811
    """Une popup qui se ferme comme par A se ferme sans réponse s'il manque quelque chose, ou si quelque chose ne va pas. Comme par A ou
    par B, elle rend ce qu'aurait rendu le bouton. Une fenêtre que l'on tient par sa barre de titre ne retient pas le programme : il
    se passe d'elle, et ne devine pas ce qu'on y a coché."""
    p = joue(ecran, tmp_path, programmes["Temps"], """
        voir:#boite=Tenue
        retenir:6400
        voir:#boite=Rien de coché
        voir:#boite=Cochée
        clic:boite/case0
        voir:#boite=Par B
        clic:boite/saisie
        taper:après
        voir:#fin=1
        fermer
    """)
    assert p.code == 0 and dict(ligne.split(" = ", 1) for ligne in p.sortie.splitlines()) == {
        "tenue": "1", "tenue_cochee": "-1", "tenue_b": "0", "tenue_texte": "avant",
        "vide": "-1", "vide_ok": "false", "hors": "-1", "cochee": "1", "cochee_ok": "true", "toutes": "true", "par_b": "0", "texte": "avant"}, p.sortie


@a_l_ecran
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_la_couleur_de_chaque_nature(programmes, ecran, tmp_path, theme):  # noqa: F811
    """La bande en haut d'une popup, son logo et son premier bouton ont la couleur de sa nature, celle que la page lui donne ; une popup
    neutre n'a ni bande ni logo, et son bouton est de la couleur de l'encre. L'image se dessine à sa taille, réduite s'il le faut."""
    etapes = "".join(f"\nvoir:#boite=Un texte.\nattendre:250\netat:{n}\ncapture:{n}\ntouche:Entrée\nattendre:120" for n in ("neutral", *NATURES))
    p = joue(ecran, tmp_path, programmes["Natures"], etapes + "\nvoir:#boite=image\nattendre:250\netat:image\ntouche:Entrée\nvoir:#fin=1\nfermer", env={"FILAIRE_BUREAU_THEME": theme})
    couleurs = palettes_de_l_editeur()[theme == "dark"]
    fond = couleur_css(couleurs["pop"])[:3]
    proche = lambda a, b: max(abs(x - y) for x, y in zip(a, b)) <= 2  # noqa: E731
    for n in ("neutral", *NATURES):
        etat, image = p.etat(n), p.image(n)
        assert etat["dialog"]["nature"] == ("" if n == "neutral" else n)
        x0, y0, x1, _ = (int(v) for v in etat["dialog"]["box"])
        couleur = couleur_css(couleurs[COULEURS.get(n, "ink")])[:3]
        bande = [image.pixel(x, y0 + 2) for x in range(x0 + 40, x1 - 40, 20)]
        assert all(proche(c, fond if n == "neutral" else couleur) for c in bande), (n, bande)
        bouton = [int(v) for v in etat["zones"]["boite/0"]]
        assert proche(image.pixel(bouton[0] + 6, bouton[1] + 6), couleur), (n, image.pixel(bouton[0] + 6, bouton[1] + 6), couleur)
        coin = [image.pixel(x, y) for y in range(y0 + 18, y0 + 50) for x in range(x0 + 16, x0 + 48)]
        if n == "neutral":                                                                  # son titre commence là, à l'encre
            assert not any(proche(c, couleur_css(couleurs[autre])[:3]) for c in coin for autre in COULEURS.values())
        else:
            assert 180 < sum(proche(c, couleur) for c in coin) < 640, (n, sum(proche(c, couleur) for c in coin))
    photo = p.etat("image")["zones"]["boite/image"]
    boite = p.etat("image")["dialog"]["box"]
    assert dedans(photo, boite) and taille(boite)[0] == 430
    large, haute = taille(photo)
    assert abs(large / haute - 640 / 480) < 0.02 and haute <= 0.4 * FENETRE["h"] + 1, (large, haute)


@a_l_ecran
def test_une_petite_fenetre(programmes, ecran, tmp_path):  # noqa: F811
    """Dans une fenêtre bien plus petite que son contenu, une popup reste entière : son texte, ses cases, ses réponses défilent, ses
    boutons se partagent sa largeur. La réponse du départ se voit d'emblée, au bout d'une longue liste, et celle-ci suit les flèches et la
    touche Tab."""
    p = joue(ecran, tmp_path, programmes["Longues"], """
        taille:340x300
        voir:#taille=340x300
        voir:#boite~Ligne 40
        attendre:300
        etat:texte
        touche:PageSuiv
        attendre:200
        etat:plusbas
        clic:boite/2
        voir:#boite=Cochez.
        attendre:300
        etat:cases
        touche:Entrée
        voir:#boite=Laquelle ?
        attendre:300
        etat:reponses
        touche:Bas
        touche:Bas
        touche:Bas
        touche:Bas
        touche:Bas
        touche:Bas
        attendre:200
        etat:suivante
        touche:Entrée
        attendre:300
        etat:boutons
        touche:Tab
        touche:Tab
        attendre:200
        etat:plusloin
        touche:Maj+Tab
        touche:Maj+Tab
        touche:Entrée
        voir:#fin=1
        fermer
    """)
    assert p.code == 0 and p.sortie.splitlines() == ["un = 2", "deux = 1", "trois = 26", "quatre = 9"], p.sortie
    fenetre = [0, 0, 340, 300]
    for nom in ("texte", "plusbas", "cases", "reponses", "suivante", "boutons", "plusloin"):
        assert dedans(p.etat(nom)["dialog"]["box"], fenetre), (nom, p.etat(nom)["dialog"]["box"])
    for nom, zone in (*(("texte", str(n)) for n in range(3)), ("cases", "case20"), ("reponses", "choix20"), ("suivante", "choix26"), ("boutons", "choix9"), ("plusloin", "choix11")):
        etat = p.etat(nom)
        assert "boite/" + zone in etat["zones"] and dedans(etat["zones"]["boite/" + zone], etat["dialog"]["box"]), (nom, etat["zones"])
    assert p.etat("cases")["dialog"]["at"] == "case20" and p.etat("suivante")["dialog"]["pick"] == 26 and p.etat("plusloin")["dialog"]["at"] == "choix11"
    defile = lambda nom: p.etat(nom)["scrolled"]  # noqa: E731
    assert max(defile("plusbas").values(), default=0) > max(defile("texte").values(), default=0), (defile("texte"), defile("plusbas"))


@a_l_ecran
@pytest.mark.parametrize("fenetre", ["340x300", "620x460"])
def test_une_liste_depliee_reste_dans_la_fenetre(programmes, ecran, tmp_path, fenetre):  # noqa: F811
    """La liste d'une popup à choix se déplie sous son champ, ou au-dessus s'il y a là plus de place. Dix lignes au plus ; moins quand la
    fenêtre est petite, où elle défile plutôt que d'en sortir. La réponse du départ s'y voit d'emblée, et les flèches y mènent."""
    p = joue(ecran, tmp_path, programmes["Menus"], f"taille:{fenetre}\nvoir:#taille={fenetre}\n" + "".join(f"""
        voir:boite/menu=Réponse 21
        attendre:300
        clic:boite/menu
        attendre:300
        etat:{nom}
        capture:{nom}
        touche:Bas
        touche:Bas
        touche:Entrée
        voir:boite/menu=Réponse 23
        touche:Entrée
        attendre:300
    """ for nom in ("enhaut", "enbas")) + "\nvoir:#fin=1\nfermer")
    assert p.code == 0 and p.sortie.splitlines() == ["un = 22", "deux = 22"], p.sortie
    encre, haute = couleur_css(palettes_de_l_editeur()[0]["ink"])[:3], int(fenetre.partition("x")[2])
    for nom, sens in (("enhaut", 1), ("enbas", -1)):
        zones, image = p.etat(nom)["zones"], p.image(nom)
        x, haut, _, bas = (round(v) for v in zones["boite/menu"])
        # Son bord gauche, d'un trait, depuis le champ.
        depart = bas + 3 if sens > 0 else haut - 4
        y = depart
        while 0 <= y < haute and tuple(image.pixel(x, y))[:3] == encre:
            y += sens
        liste = (bas, y) if sens > 0 else (y + 1, haut)
        assert (liste[1] - liste[0] - 2) % 24 == 0 and 3 <= (liste[1] - liste[0]) // 24 <= 10, (nom, liste)
        assert 0 < liste[0] and liste[1] < haute, (nom, liste)
        _, dessus, _, dessous = zones["boite/menu/20"]
        assert liste[0] <= dessus and dessous <= liste[1], (nom, liste, zones["boite/menu/20"])


@a_l_ecran
@pytest.mark.parametrize("echelle", ["1.25", "1.5"])
def test_un_trait_net_a_une_autre_echelle(programmes, ecran, tmp_path, echelle):  # noqa: F811
    """À 125 % et à 150 %, l'échelle de bien des portables, le bord de ce qui a des coins ronds reste net : un pixel ou deux, de sa
    couleur, et le fond aussitôt de part et d'autre."""
    p = joue(ecran, tmp_path, programmes["Suite"], "voir:#boite~Prêt ?\nattendre:300\netat:a\ncapture:a\nfermer", env={"FILAIRE_BUREAU_ECHELLE": echelle})
    etat, image, couleurs = p.etat("a"), p.image("a"), palettes_de_l_editeur()[0]
    assert etat["screenScale"] == float(echelle)
    bord, fond = (138, 148, 163), couleur_css(couleurs["pop"])[:3]
    x0, y0, x1, y1 = (round(v) for v in etat["zones"]["boite/1"])
    trait = round(float(echelle) + 0.01)                                                    # un pixel à 125 %, deux à 150 %
    attendu = [fond, *[bord] * trait, fond]
    lus = {"gauche": [(x0 - 1 + k, (y0 + y1) // 2) for k in range(trait + 2)], "droite": [(x1 - k, (y0 + y1) // 2) for k in range(trait + 2)],
           "haut": [(x0 + 12, y0 - 1 + k) for k in range(trait + 2)], "bas": [(x0 + 12, y1 - k) for k in range(trait + 2)]}
    vus = {cote: [tuple(image.pixel(*point))[:3] for point in points] for cote, points in lus.items()}
    assert all(v == attendu for v in vus.values()), vus


@a_l_ecran
def test_les_notifications(programmes, ecran, tmp_path):  # noqa: F811
    """Chacune dans son coin, la dernière au plus près de lui, cinq au plus. On agit sur ce qui est dessous ; une croix en ferme une ; celle
    qui a un temps s'en va d'elle-même, sauf sous la souris."""
    p = joue(ecran, tmp_path, programmes["Avis"], """
        taille:900x460
        voir:#taille=900x460
        voir:#avis~Avis 6
        attendre:300
        etat:toutes
        clic:avis3/croix
        attendre:200
        etat:quatre
        clic:encore
        voir:#avis~Encore
        survol:avis7
        attendre:2600
        etat:dessous
        survol:#fenetre@0.5,0.5
        attendre:2300
        etat:partie
        fermer
    """)
    assert p.code == 0
    toutes = {a["title"]: a for a in p.etat("toutes")["notices"]}
    assert list(toutes) == [f"Avis {k}" for k in range(2, 7)] and [a["corner"] for a in toutes.values()] == ["tr", "tr", "tl", "br", "bl"]
    zones = p.etat("toutes")["zones"]
    place = {k: zones[f"avis{toutes[f'Avis {k}']['id']}"] for k in range(2, 7)}
    bords = {k: tuple(round(v) for v in (z[0], z[1], 900 - z[2], 460 - z[3])) for k, z in place.items()}
    assert (bords[3][1:3], bords[4][:2], bords[5][2:], (bords[6][0], bords[6][3])) == ((12, 12), (12, 12), (12, 40), (12, 40)), bords
    assert bords[2][1] == 12 + taille(place[3])[1] + 8 and bords[2][2] == 12, bords
    assert [a["title"] for a in p.etat("quatre")["notices"]] == ["Avis 2", "Avis 4", "Avis 5", "Avis 6"]
    assert p.etat("dessous")["said"]["encore"] == "vrai" and [a["title"] for a in p.etat("dessous")["notices"]][-1] == "Encore"
    assert [a["title"] for a in p.etat("partie")["notices"]] == ["Avis 2", "Avis 4", "Avis 5", "Avis 6"]


@a_l_ecran
def test_dans_la_fenetre_qui_a_le_clavier(programmes, ecran, tmp_path):  # noqa: F811
    """Un programme à deux fenêtres : une popup, une notification se montrent dans celle qui a le clavier, et là seulement ; une
    notification y reste quand l'autre le prend."""
    p = joue(ecran, tmp_path, programmes["Fenetres"], """
        voir:#ouvertes=Journal
        clic:demandeLa
        voir:#boite=Nom
        attendre:150
        etat:la
        taper:Ada
        touche:Entrée
        voir:nom=Ada
        clic:aviseLa
        voir:#avis=Relevé
        attendre:150
        etat:avisla
        clic:aviseIci
        attendre:400
        etat:avisici
        clic:demandeIci
        voir:#boite=Nom
        attendre:150
        etat:ici
        taper:Zoé
        touche:Entrée
        voir:nom=Zoé
        fermer
    """)
    assert p.code == 0
    vue = lambda nom: [(e["dialog"] or {}).get("title") for e in (p.etat(nom), p.etat(nom)["apart"]["Journal"])]  # noqa: E731
    avertis = lambda nom: [len([z for z in e["zones"] if re.fullmatch(r"avis\d+", z)]) for e in (p.etat(nom), p.etat(nom)["apart"]["Journal"])]  # noqa: E731
    assert vue("la") == [None, "Nom"] and avertis("la") == [0, 0]
    assert vue("avisla") == [None, None] and avertis("avisla") == [0, 1] and avertis("avisici") == [1, 1]
    assert vue("ici") == ["Nom", None] and p.sortie == "nom = Zoé\n", p.sortie


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
