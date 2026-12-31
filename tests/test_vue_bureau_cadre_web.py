"""Le cadre web dans la fenêtre de bureau d'une vue (après la 0.62) : la fenêtre n'a pas de navigateur, elle ne montre pas la page.
Elle la nomme, et un bouton l'ouvre dans celui du poste. Un programme compilé une fois, joué sur un écran virtuel par le pilote de
la fenêtre (tests/test_vue_bureau.py, qui essaie le reste de la fenêtre et dit ce qu'il faut pour cela) ; le navigateur est un faux
xdg-open, qui lit la page qu'on lui donne, avec ses styles et ses images.

Ce que la carte dit d'un site, d'un fichier, d'un texte, de rien ; ce qui y tient quand elle est petite ; ce que son bouton ouvre, à
la souris et au clavier ; un fichier qui manque ; ce que le diagramme y écrit. La même page dans une vue web :
tests/test_ui_cadre_web.py ; ce qui la donne : tests/test_cadre_web.py.

    python3 -m pytest tests/test_vue_bureau_cadre_web.py
"""
import json
import os
import sys
import time
import types

import pytest

from test_cadre_web import CARTES, cadre, programme_des_pages
from test_vue_bureau import Lance, a_l_ecran, au_point, construit, ecran, poste  # noqa: F401 (ecran, poste : pris par leur nom)
from test_vue_web import verifie, vue_json


@pytest.fixture(scope="module")
def pages(poste, tmp_path_factory):  # noqa: F811
    """Le programme « Pages », compilé une fois : son exécutable, et sa vue telle que le programme la porte (vue.json)."""
    d = programme_des_pages(tmp_path_factory.mktemp("pages"), "Pages", "desktop", [cadre("vivant", 10, 10, var="page"), cadre("fixe", 320, 10, url="aide/index.html"), cadre("disque", 10, 220, url="notes/essai.html"),
                                                                                              {"id": "Apart", "kind": "popup", "shown": True, "x": 0, "y": 700, "w": 320, "h": 200}, {**cadre("f_Apart", 10, 10, h=180, url="aide/index.html"), "in": "Apart"}])
    code, erreurs, avertissements = verifie(d)
    assert code == 0 and erreurs == [], erreurs
    return types.SimpleNamespace(dossier=d, exe=construit(poste, d), vue=vue_json(d), avertissements=avertissements)


@pytest.fixture
def navigateur(tmp_path):
    """Un faux navigateur : à chaque adresse que le programme ouvre, il écrit ce qu'il y a lu — la page, son type, et ce que
    nomment ses « href » et ses « src »."""
    d = tmp_path / "navigateur"
    d.mkdir()
    (d / "xdg-open").write_text(f"""#!{sys.executable}
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
quand = time.time_ns()

def lit(url):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({{}})).open(url, timeout=10) as r:
            return [r.status, r.headers.get("Content-Type"), r.read().decode("utf-8", "replace")]
    except urllib.error.HTTPError as e:
        return [e.code, None, e.read().decode("utf-8", "replace")]
    except Exception as e:
        return [0, None, repr(e)]

url = sys.argv[1]
page = lit(url) if "127.0.0." in url else [0, None, ""]
suite = {{nom: lit(urllib.parse.urljoin(url, nom)) for nom in re.findall(r'(?:href|src)=["\\']([^"\\'#]+)["\\']', page[2])}}
ici = os.path.join({str(d)!r}, str(quand))
with open(ici, "w", encoding="utf-8") as f:
    json.dump({{"url": url, "page": page, "suite": suite}}, f)
os.rename(ici, ici + ".json")
""")
    os.chmod(d / "xdg-open", 0o755)

    def ouvertes(combien, delai=15):
        """Ce qu'il a ouvert, dans l'ordre, dès qu'il y en a tant ; et rien de plus un peu après."""
        limite = time.time() + delai
        while len(list(d.glob("*.json"))) < combien:
            assert time.time() < limite, sorted(os.listdir(d))
            time.sleep(0.05)
        time.sleep(0.4)
        lues = [json.loads(x.read_text(encoding="utf-8")) for x in sorted(d.glob("*.json"))]
        assert len(lues) == combien, [x["url"] for x in lues]
        return lues
    yield types.SimpleNamespace(env={"PATH": f"{d}:{os.environ['PATH']}"}, ouvertes=ouvertes)


@pytest.fixture
def jeu(pages, ecran, navigateur, tmp_path):  # noqa: F811
    """Joue un scénario dans la fenêtre de « Pages », où sont ces éléments, avec le texte que le diagramme recopie dans « page »
    (« dit »), de quoi changer un cadre (« changer ») et un bouton d'arrêt. attend : non, il rend le programme en marche."""
    passes = []

    def jouer(scenario, elements, *args, env=None, vue_=None, attend=True, avant=None, **options):
        menu = [{"id": "dit", "kind": "text", "var": "dit", "x": 10, "y": 560, "w": 500, "hideLabel": True, "when": "input"}, {"id": "changer", "kind": "button", "var": "changer", "x": 530, "y": 558, "w": 100},
                {"id": "fin", "kind": "button", "var": "arreter", "x": 640, "y": 558, "w": 100, "text": "Arrêter"}]
        modele = {**json.loads(json.dumps(pages.vue)), "h": 600, "end": "close", "items": [*elements, *menu], **(vue_ or {})}
        d = tmp_path / f"passe{len(passes)}"
        d.mkdir()
        if avant:
            avant(d)                                                    # le dossier d'où part le programme, avant qu'il ne parte
        p = Lance(ecran, d, pages.exe, scenario, *args, env={**navigateur.env, **(env or {})}, vue=modele)
        passes.append(p)
        if not attend:
            return p
        fini = p.finit(**options)
        assert fini.code == 0, fini.erreurs
        return fini
    yield jouer
    for p in passes:
        p.tue()


# --- ce que dit la carte ------------------------------------------------------------------------------------------------------------

def test_ce_que_dit_une_carte(jeu):
    """La page d'une fiche, un site sans ce qui ne sert pas à le reconnaître, « HTML », rien. Ce que le diagramme écrit passe devant la
    fiche ; sa propriété « Page » la change. La carte prend le fond, la bordure, l'arrondi de l'élément."""
    fini = jeu(f"""
        voir:tours~1
        etat:a
        capture:a
        clic:dit
        taper:<b>Bonjour</b>
        voir:vivant=HTML
        clic:changer
        voir:fixe=aide/suite.html
        attendre:100
        etat:b
        capture:b
        clic:dit
        touche:Ctrl+A
        taper:www.exemple.fr/
        voir:vivant=www.exemple.fr
        touche:Ctrl+A
        touche:Suppr
        voir:vivant=aucune page
        clic:fin
    """, [cadre("vivant", 10, 10, var="page"), cadre("fixe", 320, 10, url="aide/index.html"), cadre("garni", 10, 220, var="page", url="tard.html", fill="#203040", border="#ff8000", borderWidth=4, radius=20),
          cadre("site", 320, 220, url="https://exemple.fr/un/"), cadre("cite", 630, 10, w=200, url='  "C:\\Mes pages\\une page.html" '), cadre("ecrit", 630, 220, w=200, url="<h1>Titre</h1>"),
          {"id": "tours", "kind": "field", "var": "tours", "x": 660, "y": 430, "w": 100}], vue_={"w": 860})
    a, b = fini.etat("a")["said"], fini.etat("b")["said"]
    assert {n: a[n] for n in ("vivant", "fixe", "garni", "site", "cite", "ecrit")} == {"vivant": "aucune page", "fixe": "aide/index.html", "garni": "tard.html", "site": "exemple.fr/un", "cite": "C:\\Mes pages\\une page.html", "ecrit": "HTML"}
    assert [b[n] for n in ("vivant", "garni", "fixe")] == ["HTML", "HTML", "aide/suite.html"]
    avant, apres = fini.image("a"), fini.image("b")
    assert [avant.pixel(*p) for p in ((160, 222), (160, 230), (11, 221))] == [(255, 128, 0), (32, 48, 64), avant.pixel(5, 400)]      # la bordure, le fond, un coin arrondi
    assert avant.pixel(470, 10) != apres.pixel(470, 10) == (138, 43, 226)                                                         # « changer » écrit aussi la bordure


def rangees(image, x, y, w, h):
    """Combien de choses l'une sous l'autre dans cette carte : les suites de lignes où il y a autre chose que son fond."""
    fond = image.pixel(x + 3, y + 3)
    pleines = [any(image.pixel(x + i, y + j) != fond for i in range(3, w - 3)) for j in range(3, h - 3)]
    return sum(1 for j, plein in enumerate(pleines) if plein and not (j and pleines[j - 1]))


def test_ce_qui_tient_dans_une_petite_carte(jeu):
    """Le globe s'en va, puis le nom, quand la hauteur manque ; le bouton dit « Ouvrir » quand c'est la largeur. Comme le canevas de
    l'éditeur le montre (CARTES, tests/test_cadre_web.py)."""
    places = {nom: (10 + 310 * (k % 2), 10 + 210 * (k // 2), w, h) for k, (nom, (w, h, _)) in enumerate(CARTES.items())}
    fini = jeu("voir:fixe=aide/index.html\ncapture:a\netat:a\nclic:fin", [cadre(nom, x, y, w=w, h=h, url="aide/index.html") for nom, (x, y, w, h) in places.items()])
    image, zones = fini.image("a"), fini.etat("a")["zones"]
    larges = {nom: zones[nom][2] - zones[nom][0] for nom in places}
    assert {nom: rangees(image, *places[nom]) for nom in places} == {nom: sum(map(int, tient[:3])) for nom, (_, _, tient) in CARTES.items()}
    assert {nom: larges[nom] > 120 for nom in places} == {nom: tient[3] == "1" for nom, (_, _, tient) in CARTES.items()}, larges
    for nom, (x, y, w, h) in places.items():
        gauche, haut, droite, bas = zones[nom]
        assert abs((gauche - x) - (x + w - droite)) <= 1 and y + 3 < haut < bas < y + h - 3, (nom, zones[nom])


# --- ce qu'ouvre son bouton ---------------------------------------------------------------------------------------------------------

def test_ce_qu_ouvre_son_bouton(jeu, navigateur):
    """Une page de la vue s'ouvre dans le navigateur du poste, à une adresse que le programme sert : ses styles, son script, ses images
    l'y suivent. Un site s'ouvre à la sienne. Du HTML prend les lettres et le fond de l'élément. À la souris, à Entrée, à Espace ; une
    fois à chaque fois. Rien ne s'ouvre d'un cadre grisé, ni d'un cadre qui n'a pas de page."""
    p = jeu(f"""
        clic:dit
        taper:<h2>Bonjour</h2>
        voir:vivant=HTML
        clic:fixe
        attendre:900
        touche:Entrée
        attendre:900
        touche:Espace
        attendre:900
        clic:vivant
        attendre:900
        clic:site
        attendre:900
        clic:{au_point(160, 340, 940, 600)}
        clic:{au_point(790, 340, 940, 600)}
        attendre:300
        etat:fin
        attendre:30000
    """, [cadre("vivant", 10, 10, var="page", fill="#203040", font="mono", size=16, italic=True), cadre("fixe", 320, 10, url="aide/index.html"), cadre("grise", 10, 220, url="aide/index.html", dimmed=True),
          cadre("site", 320, 220, url="www.exemple.fr/un"), cadre("vide", 630, 220)], attend=False)
    une, deux, trois, texte, site = navigateur.ouvertes(5, 40)
    etat = p.etat("fin")
    assert etat["status"] == "" and not etat["statusError"], etat
    assert une["url"].startswith("http://127.0.0.2:") and une["url"].endswith("/aide/index.html") and une["url"] == deux["url"] == trois["url"]
    assert une["page"][:2] == [200, "text/html; charset=utf-8"] and "Mode d'emploi" in une["page"][2]
    assert {nom: lu[:2] for nom, lu in une["suite"].items()} == {"style.css": [200, "text/css; charset=utf-8"], "images/rond.svg": [200, "image/svg+xml"], "suite.html": [200, "text/html; charset=utf-8"],
                                                                 "script.js": [200, "text/javascript; charset=utf-8"]}, une["suite"]
    assert texte["page"][0] == 200 and "<h2>Bonjour</h2>" in texte["page"][2] and all(dit in texte["page"][2] for dit in ("dark", "#203040", "italic", "16px", "monospace")), texte["page"][2]
    assert site["url"] == "https://www.exemple.fr/un"


def test_une_page_qui_manque(jeu, navigateur):
    """Une page que ni la vue ni le disque n'ont : la fenêtre le dit, et rien ne s'ouvre. La voilà écrite : le même bouton l'ouvre, et
    ce qui était dit s'efface. Un chemin part du dossier courant du programme."""
    p = jeu("""
        clic:absent
        attendre:200
        etat:manque
        attendre:2500
        clic:absent
        attendre:200
        etat:la
        clic:disque
        attendre:30000
    """, [cadre("absent", 10, 10, url="tard.html"), cadre("disque", 320, 10, url="notes/essai.html")], attend=False,
            avant=lambda d: ((d / "notes").mkdir(), (d / "notes" / "essai.html").write_text("<!DOCTYPE html><p>une note</p>", encoding="utf-8")))
    manque = p.etat("manque")
    assert manque["statusError"] and manque["status"] == f"« tard.html » est introuvable : ni dans la vue, ni dans {os.path.realpath(p.dossier)}.", manque["status"]
    with open(os.path.join(p.dossier, "tard.html"), "w", encoding="utf-8") as f:
        f.write("<!DOCTYPE html><p>enfin</p>")
    page, note = navigateur.ouvertes(2)
    assert [x["page"] for x in (page, note)] == [[200, "text/html; charset=utf-8", t] for t in ("<!DOCTYPE html><p>enfin</p>", "<!DOCTYPE html><p>une note</p>")]
    assert (p.etat("la")["status"], p.etat("la")["statusError"]) == ("", False)


def test_sans_navigateur(jeu):
    """Un poste qui n'a rien pour ouvrir une page : la fenêtre le dit, au lieu de se taire."""
    fini = jeu("clic:fixe\nattendre:300\netat:a\nclic:etat\nclic:fin", [cadre("fixe", 320, 10, url="aide/index.html")], env={"PATH": "/nulle/part"})
    etat = fini.etat("a")
    assert etat["statusError"] and etat["status"].startswith("le navigateur ne s'ouvre pas : "), etat["status"]


def test_depuis_une_autre_fenetre(jeu, navigateur, pages):
    """Un cadre posé dans une autre fenêtre du programme ouvre sa page de même, à la même adresse que ceux de la principale."""
    autres = [e for e in pages.vue["items"] if e["id"] in ("Apart", "f_Apart")]
    assert len(autres) == 2
    jeu("""
        attendre:300
        clic:fixe
        attendre:900
        clic:Apart>f_Apart
        attendre:30000
    """, [cadre("fixe", 320, 10, url="aide/suite.html"), *autres], attend=False)
    une, deux = navigateur.ouvertes(2)
    assert [x["page"][0] for x in (une, deux)] == [200, 200] and une["url"].rsplit("/aide/", 1)[0] == deux["url"].rsplit("/aide/", 1)[0]
