"""Le cadre web d'une IHM (après la 0.62 ; format 15 des vues, format 57 des VI) : une page HTML entière, avec ses styles et ses
scripts, dans un encadré. Ce que le cœur en fait : ce qui s'en enregistre, et le format qui monte alors ; ce que la vérification en
dit ; ce qu'un programme emporte quand il en a un, et quand il n'en a pas ; ses réglages sur le diagramme. Puis le programme en
marche, qui donne les pages de sa vue et du disque ; et l'outil, qui les donne à l'éditeur et à l'aperçu.

Ce qui donne ces pages, au plus près : tests/test_frame_transport.py. La page elle-même, dans son encadré, jouée par Chromium :
tests/test_ui_cadre_web.py ; dans la fenêtre de bureau : tests/test_vue_bureau_cadre_web.py.

    python3 -m pytest tests/test_cadre_web.py
"""
import json
import os
import re
import shutil
import urllib.parse

from harness import Server
from test_arrays import strict
from test_core import cli, wire
from test_evenements import STOP, cadre as volet, structure
from test_face_avant import boucle, genere, projet
from test_fenetres_ihm import choisit_bureau, enregistre
from test_frame_transport import dit, lit
from test_gestes import bilan, geste
from test_ihm import IHM, ZONE, avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_proprietes import prop
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_apercu import apercu
from test_vue_web import fichiers_de, lit as lit_fichier, verifie, vue, vue_json

# --- le programme de ces essais ------------------------------------------------------------------------------------------------

STYLE = "body { margin: 0; background: #dff5e3; color: #123; font: 14px sans-serif } h1 { font-size: 20px } @font-face { font-family: Sienne; src: url(sienne.woff2) }\n"
SCRIPT = "document.getElementById('dit').textContent = 'écrit par son script'; document.querySelector('button').onclick = (e) => { e.target.textContent = 'cliqué'; };\n"
AIDE = ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Aide</title><link rel="stylesheet" href="style.css"></head>'
        '<body><h1>Mode d\'emploi</h1><p id="dit">sans script</p><img src="images/rond.svg" width="40" height="40" alt=""><button>Essayer</button> '
        '<a id="suite" href="suite.html">La suite</a> <a id="bas" href="#fin">En bas</a><div style="height: 900px"></div><p id="fin">Fin</p><script src="script.js"></script></body></html>\n')
ROND = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="5" fill="#c02020"/></svg>\n'
FICHIERS = {"aide/index.html": AIDE, "aide/style.css": STYLE, "aide/script.js": SCRIPT, "aide/images/rond.svg": ROND,
            "aide/suite.html": "<!DOCTYPE html><title>Suite</title><p id=\"dit\">la suite</p>\n"}


def diagramme():
    """Une boucle de dix millisecondes par tour, jusqu'à « arrêter » : le texte qu'on règle (« dit ») se recopie dans « page », que
    montre un cadre web ; « changer » écrit la page et la bordure d'un autre, « fixe », et la seule bordure de « disque »."""
    dedans = [rd("rd", "dit", 40, 40), wr("wp", "page", 300, 40), rd("rc", "changer", 40, 120),
              struct("C", "case", 300, 120, 420, 160, frames=[([const("u", "string", "aide/suite.html", 20, 30), const("b", "string", "#8a2be2", 20, 90),
                                                                prop("P", 200, 20, ["=url", "=border"], {"element": "fixe"}), prop("D", 200, 100, ["=border"], {"element": "disque"})],
                                                               [wire(20, ("u", "out"), ("P", "=url")), wire(21, ("b", "out"), ("P", "=border")), wire(22, ("b", "out"), ("D", "=border"))]),
                                                              ([], [])]),
              rd("ra", "arreter", 40, 340), const("c10", "i32", 10, 40, 400), {"id": "at", "type": "time.wait", "x": 200, "y": 400}, wr("wt", "tours", 300, 460)]
    fils = [wire(1, ("rd", "out"), ("wp", "in")), wire(2, ("rc", "out"), ("C", "sel")), wire(3, ("ra", "out"), ("L", "stop")), wire(4, ("c10", "out"), ("at", "ms")),
            wire(5, ("L", "i"), ("wt", "in"))]
    variables = [var("dit", "dit", "string", "in", ""), var("page", "page", "string", "out", ""), var("changer", "changer", "bool", "in", False),
                 var("arreter", "arrêter", "bool", "in", False), var("tours", "tours", "i32", "out", 0)]
    return [{"id": "L", "type": "while", "x": 40, "y": 40, "w": 900, "h": 600, "tunnels": [], "frames": [{"nodes": dedans, "wires": fils}]}], [], variables


def cadre(ident, x, y, w=300, h=200, **plus):
    return {"id": ident, "kind": "web", "x": x, "y": y, "w": w, "h": h, "hideLabel": True, **plus}


# Ce qui tient dans un cadre dont un bouton ouvre la page (une fenêtre de bureau) : le globe, le nom, le bouton, ses mots entiers.
CARTES = {"fixe": (300, 200, "1111"), "etroit": (120, 120, "1110"), "bas": (280, 70, "0111"), "ligne": (280, 44, "0011")}
COMMANDES = [{"id": "dit", "kind": "text", "var": "dit", "x": 10, "y": 430, "w": 400, "lines": 3, "h": 60, "hideLabel": True, "when": "input"},
             {"id": "changer", "kind": "button", "var": "changer", "x": 430, "y": 430, "w": 100}, {"id": "fin", "kind": "button", "var": "arreter", "x": 540, "y": 430, "w": 100, "text": "Arrêter"},
             {"id": "tours", "kind": "field", "var": "tours", "x": 660, "y": 430, "w": 100, "hideLabel": True}]
CADRES = [cadre("vivant", 10, 10, var="page"), cadre("fixe", 320, 10, url="aide/index.html"), cadre("disque", 630, 10, url="notes/essai.html"),
          cadre("absent", 10, 220, url="tard.html"), cadre("site", 320, 220, url="http://127.0.0.1:9/"), cadre("vide", 630, 220)]


def programme_des_pages(racine, nom="Pages", genre="web", elements=(), fichiers=None, w=940, **plus):
    """Le projet du programme de ces essais ; genre : « web », la page d'une fenêtre d'Edge, ou « desktop »."""
    return vue(projet(str(racine), {"Main": diagramme()}, nom=nom),
               {"format": 15, "window": {"title": nom, "w": w, "h": 500, "stop": "arrêter", "kind": genre, **plus}, "items": [*(elements or CADRES), *COMMANDES]},
               FICHIERS if fichiers is None else fichiers)


# --- ce qui s'en enregistre ------------------------------------------------------------------------------------------------------

# Un cadre qui se sert de tout ce que dit sa fiche.
AIDE_POSEE = {"id": "aide", "kind": "web", "x": 20, "y": 20, "w": 320, "h": 200, "url": "aide/index.html#fin", "label": "Mode d'emploi", "labelInk": "#204060", "font": "serif", "size": 15, "ink": "#102030",
              "fill": "#ffffff", "border": "#8a2be2", "borderWidth": 2, "radius": 8, "dimmed": True}


def test_format_15_des_vues(tmp_path):
    """Une vue s'enregistre au format 15 dès qu'elle a un cadre web, avec une variable ou sans : un outil plus ancien refuse de la lire,
    au lieu de perdre l'élément. Ses réglages restent tels quels, dans le fichier et dans la page du programme."""
    d = vue(projet(str(tmp_path), {"Main": ([], [], [STOP, var("page", "page", "string", "out", "")])}, nom="P"), {"format": 2, "window": {"w": 500, "h": 360, "stop": "stop"}, "items": []}, FICHIERS)
    with Server(workspace=str(tmp_path)) as srv:
        def ecrit(elements):
            code, res = srv.post("/api/view/save", {"project": "P", "model": {"window": {"w": 500, "h": 360}, "items": elements}, "digest": ""})
            assert code == 200, res
            return json.loads(lit_fichier(d, "ihm", "principale", "vue.ihm.json"))
        montre = {"id": "vivant", "kind": "web", "var": "page", "x": 0, "y": 240}
        assert [ecrit([x])["format"] for x in ({"id": "t", "kind": "text", "var": "page", "x": 0, "y": 0}, {"id": "nu", "kind": "web", "x": 0, "y": 0}, montre)] == [2, 15, 15]
        assert ecrit([AIDE_POSEE, montre]) == {"format": 15, "window": {"w": 500, "h": 360}, "items": [AIDE_POSEE, montre]}
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert [{k: v for k, v in x.items() if k != "role"} for x in vue_json(d)["items"]] == [AIDE_POSEE, montre]


def test_format_57_des_vi(tmp_path):
    """Un VI passe au format 57 dès que sa face-avant a un cadre web sans variable. Un indicateur de texte montré en cadre web n'en
    demande pas. Chacun prend un ID, « Page1 », comme les autres décors. Leurs réglages arrivent tels quels à la fenêtre du programme
    dont cette face-avant est l'IHM."""
    racine = str(tmp_path)
    pose_ = {**AIDE_POSEE, "id": "d1", "name": "Page1"}
    with Server(workspace=racine) as srv:
        fenetre = {"id": "d9", "kind": "popup", "name": "Loupe", "x": 0, "y": 600, "w": 200, "h": 100}
        assert [enregistre(srv, racine, f"V{k}", x)["format"] for k, x in enumerate(([pose_], [pose_, fenetre], [fenetre]))] == [57, 57, 56]
        assert enregistre(srv, racine, "Style", [{"var": "nom", "style": "web", "x": 0, "y": 0}])["format"] < 47
        sans = [{k: v for k, v in {**pose_, "id": i}.items() if k != "name"} for i in ("d1", "d2")]
        assert [x["name"] for x in enregistre(srv, racine, "Noms", sans)["panel"]["items"]] == ["Page1", "Page2"]
        # Relu, puis enregistré de nouveau : le même.
        vi = enregistre(srv, racine, "Tous", [pose_])
        code, lu = srv.get("/api/vi?project=P&vi=Tous")
        assert code == 200 and lu["panel"]["items"] == [pose_] and srv.post("/api/vi/save", {"project": "P", "vi": "Tous", "data": lu})[0] == 200
        assert json.loads(lit_fichier(os.path.join(racine, "P"), "Tous.vi.json")) == vi
    d = avec_ihm(projet(racine, {"Main": ([], [], [STOP], [pose_])}, nom="Face"), {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 360}, "stop": "stop"})
    assert cli("check", d) == (0, "Projet « Face » : 1 VI, aucune erreur.\n") and cli("gen", d)[0] == 0
    assert panel_de(genere(d, "main.cpp"))["items"] == [pose_]


# --- ce que la vérification en dit -----------------------------------------------------------------------------------------------

VUE = "La vue web « principale » : "


def test_une_page_que_rien_n_a(tmp_path):
    """La page d'un cadre se cherche parmi les fichiers de la vue, puis dans le dossier du projet : si elle n'est dans aucun des deux, on
    le dit. Un site, un chemin entier, du HTML ne se cherchent pas. Et un cadre sans page ni variable reste vide."""
    d = programme_des_pages(tmp_path)
    nulle_part = "qui n'est ni dans le dossier de la vue, ihm/principale, ni dans celui du projet."
    vide = VUE + "l'élément « vide » (un cadre web) ne nomme aucune page, et n'est lié à aucune variable qui en dise une : il reste vide."
    assert verifie(d) == (0, [], [VUE + f"le cadre web « disque » nomme « notes/essai.html », {nulle_part}", VUE + f"le cadre web « absent » nomme « tard.html », {nulle_part}", vide])
    nu = projet(str(tmp_path), {"Main": ([], [], [STOP])}, nom="Nu")
    for nom in ("Pages/notes/essai.html", "Nu/notes/essai.html", "Nu/notes/note #3.html", "Nu/docs/index.html"):
        os.makedirs(os.path.dirname(tmp_path / nom), exist_ok=True)
        (tmp_path / nom).write_text("<p>x</p>", encoding="utf-8")
    assert verifie(d) == (0, [], [VUE + f"le cadre web « absent » nomme « tard.html », {nulle_part}", vide])

    def dits(*pages, fichiers=None):
        """Ce que la vérification dit d'un cadre par page."""
        autre = vue(nu, {"format": 15, "window": {"w": 500, "h": 380, "stop": "stop"}, "items": [cadre(f"p{k}", 0, 40 * k, url=page) for k, page in enumerate(pages)]}, {**FICHIERS, **(fichiers or {})})
        code, erreurs, avertis = verifie(autre)
        assert (code, erreurs) == (0, [])
        return [x[len(VUE):] for x in avertis]
    trouvees = ["aide/index.html", "aide", "./aide/", "aide\\index.html", " aide/index.html#fin ", "aide?page=2#fin", "notes/essai.html", '"notes/essai.html"', "notes/note #3.html", "notes/note #3.html#bas", "docs", "docs/"]
    ailleurs = ["https://exemple.fr", "www.exemple.fr/x", "localhost:3000", "/absent/x.html", "file:///absent/x.html", "<p>du HTML</p>", "un\ntexte"]
    assert dits(*trouvees, *ailleurs) == []
    assert dits("aide/perdue.html#fin", "../voisin.html") == [f"le cadre web « p0 » nomme « aide/perdue.html#fin », {nulle_part}", f"le cadre web « p1 » nomme « ../voisin.html », {nulle_part}"]
    # Un nom que la page du programme garde pour elle : celui-là ne lui serait pas donné.
    garde = "un nom que la page du programme garde pour elle. Rangez ce fichier dans un sous-dossier de la vue, ou donnez-lui un autre nom."
    dites = dits("index.html", fichiers={"index.html": "<p>à moi</p>"})
    assert f"le cadre web « p0 » nomme « index.html », {garde}" in dites, dites


def test_un_cadre_dans_une_fenetre_de_bureau(tmp_path):
    """Elle n'a pas de navigateur : on dit ce qu'elle en montre."""
    d = programme_des_pages(tmp_path, elements=[CADRES[0], CADRES[1], {**CADRES[2], "url": "aide"}], genre="desktop")
    assert verifie(d) == (0, [], [VUE + f"le cadre web « {i} » ne montre pas sa page dans une fenêtre de bureau, qui n'a pas de navigateur. Il montre son nom, et un bouton qui l'ouvre dans celui du poste."
                                  for i in ("vivant", "fixe", "disque")])


def test_ses_gestes(tmp_path):
    """Ce qu'on fait dans la page d'un cadre est à elle : un clic, une touche n'en viennent pas au diagramme, et la vérification le dit. Le
    clavier qui y va ou la quitte se voit. Dans une fenêtre de bureau, sa carte se clique comme le reste."""
    attendus = [geste(g, element="fixe") for g in ("click", "double", "key", "focus", "blur")] + [geste("click", var="page")]
    d = vue(projet(str(tmp_path), {"Main": ([structure([volet([g]) for g in attendus], tunnels=())], [], [STOP, var("page", "page", "string", "out", "")])}, nom="Gestes"),
            {"format": 15, "window": {"w": 500, "h": 380, "stop": "stop"}, "items": [cadre("fixe", 0, 0, url="aide/index.html"), cadre("vivant", 0, 200, var="page")]}, FICHIERS)
    def pas(g, de):
        return f"avertissement [Main / E] : Un cadre de la structure d'événements attend « {g} » de « {de} », un cadre web : ce qu'on fait dans sa page est à elle, et ce geste n'en viendra pas."
    assert bilan(d) == (0, [pas("clic", "fixe"), pas("double clic", "fixe"), pas("touche", "fixe")])   # « page » est aussi un texte, sur la face-avant du VI
    choisit_bureau(d)
    assert [x for x in bilan(d)[1] if "Un cadre de la structure" in x] == []
    # Sur une face-avant, de même : un cadre sans variable, un indicateur de texte.
    face = [{**CADRES[1], "id": "d1", "name": "Page1"}, {"var": "page", "style": "web", "x": 0, "y": 300}]
    attendus = [geste("click", decor="d1"), geste("focus", decor="d1"), geste("key", var="page")]
    d = projet(str(tmp_path), {"Main": ([structure([volet([g]) for g in attendus], tunnels=())], [], [STOP, var("page", "page", "string", "out", "")], face)}, nom="Face")
    assert bilan(avec_ihm(d, {"on": True, "zone": ZONE, "stop": "stop"})) == (0, [pas("clic", "Page1"), pas("touche", "page")])


def test_ses_rappels(tmp_path):
    """De même d'un VI de rappel, nommé dans la fiche du cadre. Son libellé se clique encore : le VI reste branché."""
    rappel = ([wr("w", "vu", 200, 40), rd("r", "x", 40, 40)], [wire(1, ("r", "out"), ("w", "in"))], [var("x", "x", "i32", "in", 0), var("vu", "vu", "i32", "out", 0)])
    d = vue(projet(str(tmp_path), {"Main": ([], [], [STOP]), "Clic": rappel}, nom="Rappels"),
            {"format": 15, "window": {"w": 500, "h": 380, "stop": "stop"}, "items": [cadre("fixe", 0, 0, url="aide/index.html", onClick="Clic", onFocus="Clic")]}, FICHIERS)
    code, dits = bilan(d)
    pas = "avertissement : La vue web « principale » : l'élément « fixe » (un cadre web) nomme le VI de rappel « Clic » (« Au clic »), que sa page n'appellera pas : ce qu'on y fait est à elle."
    assert code == 0 and pas in dits and not [x for x in dits if "Au focus reçu" in x], dits
    choisit_bureau(d)
    assert not [x for x in bilan(d)[1] if "sa page" in x and "rappel" in x]


# --- ce qu'un programme emporte --------------------------------------------------------------------------------------------------

def emporte(d, *options):
    """Le programme que l'outil génère emporte-t-il de quoi donner une page aux cadres web : ses sources, ce que dit son départ."""
    shutil.rmtree(os.path.join(d, "build"), ignore_errors=True)
    code, out = cli("gen", d, *options)
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    principal, cmake = genere(d, "face_Main_main.cpp" if "--face" in options else "main.cpp"), genere(d, "CMakeLists.txt")
    source, dite, inclus = (os.path.exists(os.path.join(gen, "frame_transport.cpp")), "&fl::frame::tools()" in principal, '#include "frame_transport.h"' in principal)
    assert source == dite == inclus == ("frame_transport.cpp" in cmake), (source, dite, inclus)
    assert not source or "link_transport.cpp" in cmake
    return source


def sans_cadres(modele):
    return {**modele, "items": [x for x in modele["items"] if x["kind"] != "web"]}


def test_ce_qu_un_programme_emporte(tmp_path):
    """Seul le programme dont l'IHM a un cadre web emporte de quoi en donner la page : une vue dessinée, une fenêtre de bureau, la
    face-avant d'un VI — un cadre sans variable, un indicateur de texte montré ainsi —, une page écrite à la main qui en nomme un."""
    d = programme_des_pages(tmp_path)
    modele = json.loads(lit_fichier(d, "ihm", "principale", "vue.ihm.json"))
    assert emporte(d) and "    ihm.frames = &fl::frame::tools();   // un cadre web y montre une page : le programme la donne, d'une adresse à elle\n" in genere(d, "main.cpp")
    strict(d, only=("main.cpp", "face_Main.cpp", "frame_transport.cpp"))
    assert not emporte(d, "--sans-ihm") and not emporte(d, "--face", "Main")
    # Sans cadre, le programme de toujours : le nœud qui vise « fixe » s'en va avec lui.
    simple = vue(projet(str(tmp_path), {"Main": boucle()}, nom="Simple"), sans_cadres({**modele, "items": []}), FICHIERS)
    assert not emporte(simple)
    avec = vue(simple, {"format": 15, "window": {"w": 500, "h": 380}, "items": [CADRES[1]]}, FICHIERS)
    assert emporte(avec)
    # La fenêtre de bureau : tout le dossier de la vue y est, puisque la page s'ouvre dans le navigateur avec ce qu'elle nomme.
    choisit_bureau(avec)
    assert emporte(avec) and ", &flrt::ihm_page, nullptr, nullptr, &fl::frame::tools(), [&]() {\n" in genere(avec, "main.cpp")
    assert sorted(fichiers_de(genere(avec, "fl_ihm_page.cpp"))) == sorted(["vue.json", *FICHIERS])
    vue(avec, {"format": 11, "window": {"w": 500, "h": 380, "kind": "desktop"}, "items": [{"id": "h", "kind": "clock", "x": 0, "y": 0}]}, FICHIERS)
    assert not emporte(avec) and sorted(fichiers_de(genere(avec, "fl_ihm_page.cpp"))) == ["vue.json"]
    # La face-avant d'un VI.
    variables = [STOP, var("page", "page", "string", "out", "")]
    for nom, face, attendu in (("Decor", [{**CADRES[1], "id": "d1", "name": "Page1"}], True), ("Style", [{"var": "page", "style": "web", "x": 0, "y": 0}], True), ("Texte", [{"var": "page", "x": 0, "y": 0}], False),
                               ("Cache", [{"var": "page", "style": "web", "x": 0, "y": 0, "hidden": True}], False)):
        p = avec_ihm(projet(str(tmp_path), {"Main": ([], [], variables, face)}, nom=nom), {"on": True, "zone": ZONE, "stop": "stop"})
        assert emporte(p) is attendu, nom
        assert not emporte(p, "--face", "Main")
    # Une page écrite à la main, qui prend les éléments de l'outil (viewpage.js) : elle ne les nomme que dans son texte.
    for kind in ("web", "text"):
        page = f'<!doctype html><script type="module">import {{ mount }} from "./filaire/js/vue.js"; mount([{{"id":"a","kind":"{kind}"}}]);</script><script src="filaire.js"></script>'
        p = vue(projet(str(tmp_path), {"Main": ([], [], [STOP])}, nom="Main_" + kind), {"format": 1, "window": {"w": 500, "h": 380}, "page": "index.html"}, {"index.html": page, **FICHIERS})
        assert emporte(p) is (kind == "web"), kind


def test_ses_reglages_sur_le_diagramme(tmp_path):
    """Un nœud « Propriétés » lit et écrit la page d'un cadre, ses lettres, son fond, sa bordure ; sur une face-avant, le cadre sans
    variable se vise par son ID. Un réglage d'une autre sorte se signale. Le C++ généré se compile sans un avertissement."""
    cles = {"url": ("std::string", "Page", '"aide/index.html#fin"'), "fill": ("std::string", "Couleur du fond", '"#ffffff"'), "borderWidth": ("int32_t", "Épaisseur de la bordure", "2"),
            "radius": ("int32_t", "Arrondi", "8")}
    sorties = [var(f"lu{k}", f"lu {k}", "string" if t == "std::string" else "i32", "out", "" if t == "std::string" else 0) for k, (t, _, _) in enumerate(cles.values())]

    def noeuds(cible):
        lus = [prop("P", 300, 40, list(cles), cible), *(wr(f"w{k}", f"lu{k}", 620, 60 * k) for k in range(len(cles)))]
        ecrits = [const("c", "string", "<p>été</p>", 40, 400), prop("Q", 300, 400, ["=url"], cible)]
        return [*lus, *ecrits], [*(wire(k, ("P", cle), (f"w{k}", "in")) for k, cle in enumerate(cles)), wire(90, ("c", "out"), ("Q", "=url"))]

    for nom, cible, cle, dite in (("Vue", {"element": "aide"}, "#aide", "de l'élément « aide »"), ("Face", {"decor": "d1"}, "#d1", "du décor « Page1 »")):
        n, f = noeuds(cible)
        if nom == "Vue":
            d = vue(projet(str(tmp_path), {"Main": (n, f, [STOP, *sorties])}, nom=nom), {"format": 15, "window": {"w": 500, "h": 360, "stop": "stop"}, "items": [AIDE_POSEE]}, FICHIERS)
        else:
            d = avec_ihm(projet(str(tmp_path), {"Main": (n, f, [STOP, *sorties], [{**AIDE_POSEE, "id": "d1", "name": "Page1"}])}, nom=nom), {"on": True, "zone": ZONE, "stop": "stop"})
        assert bilan(d) == (0, []) and cli("gen", d)[0] == 0, bilan(d)
        lues = re.findall(rf'flrt::property<([\w:]+)>\("{cle}\.(\w+)", "(.+?) {dite}", (.+?)\)\.get\(\)', genere(d, "face_Main.cpp"))
        assert {c: (t, dit_, vaut) for t, c, dit_, vaut in lues} == cles, genere(d, "face_Main.cpp")[-1500:]
        strict(d, only=("face_Main.cpp",))
    d = vue(projet(str(tmp_path), {"Main": ([prop("P", 300, 40, ["lines"], {"element": "aide"})], [], [STOP])}, nom="Autre"), {"format": 15, "window": {"w": 500, "h": 360, "stop": "stop"}, "items": [AIDE_POSEE]}, FICHIERS)
    code, dits = bilan(d)
    assert code == 0 and len(dits) == 1 and "n'est pas un réglage de l'élément « aide » (un cadre web) : cette ligne ne change rien" in dits[0], dits


# --- un programme donne ses pages ------------------------------------------------------------------------------------------------

def test_un_programme_donne_ses_pages(tmp_path, lance, monkeypatch):  # noqa: F811
    """Le programme en marche : une page de sa vue vient de lui, telle qu'il a été compilé ; une page du disque, du dossier d'où il part ;
    un texte du diagramme se garde. Il ne donne pas ce qui est à sa fenêtre ; il ne répond qu'à elle ; et ses pages s'en vont avec lui."""
    d = programme_des_pages(tmp_path, elements=CADRES[:3])
    construit(d)
    (tmp_path / "Pages" / "notes").mkdir()
    (tmp_path / "Pages" / "notes" / "essai.html").write_text("<p>du disque</p>", encoding="utf-8")
    shutil.rmtree(os.path.join(d, "ihm", "principale", "aide"))                              # il les a en lui
    monkeypatch.chdir(d)
    i = lance(programme(d), env=VITE)

    def cadre_de(**quoi):
        return i.demande("POST", f"/frame?t={i.jeton}", {"frame": "c1", **quoi})

    code, res = cadre_de(path="aide/index.html")
    assert code == 200 and set(res) == {"ok", "url"} and res["ok"] and re.fullmatch(r"http://127\.0\.0\.2:\d+/~[0-9a-f]{32}/aide/index.html", res["url"]), res
    page = res["url"]
    assert dit(page) == (200, AIDE) and dit(urllib.parse.urljoin(page, "images/rond.svg")) == (200, ROND) and lit(urllib.parse.urljoin(page, "style.css"))[1]["content-type"] == "text/css; charset=utf-8"
    code, disque = cadre_de(path="notes/essai.html", stamp="rien")
    assert (code, disque["ok"], dit(disque["url"])) == (200, True, (200, "<p>du disque</p>")) and disque["stamp"]
    assert disque["url"].split("/~")[0] == page.split("/~")[0] and page.split("/")[3] != disque["url"].split("/")[3]
    un, deux = cadre_de(text="<p>un</p>")[1], cadre_de(text="<p>deux</p>")[1]
    assert un["ok"] and un["url"] != deux["url"] and dit(deux["url"]) == (200, "<p>deux</p>") and dit(urllib.parse.urljoin(deux["url"], "aide/suite.html")) == (200, FICHIERS["aide/suite.html"])
    # Ce qui est à la fenêtre du programme ne se donne pas : ni sa page, ni son modèle, ni ses modules.
    for nom in ("index.html", "vue.json", "filaire.js", "filaire/js/vue.js"):
        assert i.brut("GET", "/" + nom)[0] == 200
        assert cadre_de(path=nom) == (200, {"ok": False, "error": f"« {nom} » est introuvable : ni dans la vue, ni dans {d}."})
        assert dit(page.replace("aide/index.html", nom))[0] == 404
    assert cadre_de(path="") == (200, {"ok": False, "error": "Il n'y a pas de page à montrer."})
    # Sans le jeton de la fenêtre, rien ; ni par un autre chemin que celui-là.
    assert i.demande("POST", "/frame", {"frame": "c1", "path": "aide/index.html"}) == (403, {"ok": False, "error": "jeton refusé"})
    assert i.demande("GET", f"/frame?t={i.jeton}") == (405, {"ok": False, "error": "méthode non permise"})
    assert i.demande("POST", f"/frame?t={i.jeton}", "[1]") == (200, {"ok": False, "error": "la demande n'est pas un objet JSON"})
    assert i.regle("arreter", True)[0] == 200
    i.attend(lambda x: x.fini)
    assert dit(page) == (200, AIDE)                                                          # la fenêtre reste sur les résultats : ses pages aussi
    i.au_revoir()
    assert i.sortie() == 0
    try:
        dit(page)
        raise AssertionError("ses pages répondent encore")
    except OSError:
        pass


def test_un_programme_sans_cadre_n_en_donne_pas(tmp_path, lance):  # noqa: F811
    d = avec_ihm(projet(str(tmp_path), {"Main": boucle()}, nom="Sans"), IHM)
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.brut("POST", f"/frame?t={i.jeton}", "{}")[0] == 405 and i.brut("GET", f"/frame?t={i.jeton}")[0] == 404


# --- l'outil les donne à l'éditeur -------------------------------------------------------------------------------------------------

def test_l_outil_donne_les_pages(tmp_path):
    """Dans l'éditeur, la page d'une face-avant demande les siennes à l'outil : un chemin part du dossier du projet, comme dans un
    programme qu'il lance. L'adresse n'est ni celle de l'éditeur, ni l'une de celles de l'aperçu."""
    d = programme_des_pages(tmp_path)
    (tmp_path / "voisin.html").write_text("au-dessus", encoding="utf-8")
    with Server(workspace=str(tmp_path)) as srv:
        def cadre_de(nom="Pages", **quoi):
            return srv.post("/api/frame", {"project": nom, "frame": "c1", **quoi})
        code, res = cadre_de(path="ihm/principale/aide/index.html")
        assert code == 200 and re.fullmatch(r"http://127\.0\.0\.18:\d+/~[0-9a-f]{32}/ihm/principale/aide/index.html", res["url"]) and res["stamp"] and dit(res["url"]) == (200, AIDE), res
        assert cadre_de(path=os.path.join(d, "ihm", "principale", "aide"))[1]["url"] == res["url"]
        assert dit(cadre_de(path="../voisin.html")[1]["url"]) == (200, "au-dessus") and dit(cadre_de(text="<p>x")[1]["url"]) == (200, "<p>x")
        assert cadre_de(path="aide/index.html") == (200, {"ok": False, "error": f"« aide/index.html » est introuvable dans {d}."})
        assert cadre_de(nom="Absent", path="x")[0] == 404 and srv.request("POST", "/api/frame", {"project": "Pages", "path": "x"}, token=False)[0] == 403
        # L'aperçu d'une vue : ses fichiers d'abord, comme le programme, puis le projet ; jamais ailleurs.
        cle = apercu(srv, "Pages")["key"]
        code, vu = cadre_de(preview=cle, path="aide/index.html")
        assert code == 200 and "stamp" not in vu and vu["url"].split("/~")[0] == res["url"].split("/~")[0] and dit(vu["url"]) == (200, AIDE), vu
        assert dit(cadre_de(preview=cle, path="ihm/principale/aide/index.html")[1]["url"]) == (200, AIDE) and dit(cadre_de(preview=cle, text="<p>y")[1]["url"]) == (200, "<p>y")
        assert cadre_de(preview=cle, path="index.html")[1] == {"ok": False, "error": f"« index.html » est introuvable : ni dans la vue, ni dans {d}."}
        for dehors in ("../voisin.html", str(tmp_path / "voisin.html"), "file://" + str(tmp_path / "voisin.html"), "aide/../../voisin.html"):
            assert cadre_de(preview=cle, path=dehors) == (200, {"ok": False, "error": "L'aperçu ne montre que les pages de la vue et du projet : le programme montrera celle-ci."}), dehors
        # Un aperçu en remplace un autre, avec ses pages.
        autre = apercu(srv, "Pages")["key"]
        assert cadre_de(preview=cle, path="aide/index.html") == (409, {"error": "Cet aperçu a été remplacé par un autre."})
        assert dit(vu["url"]) == (200, AIDE) and cadre_de(preview=autre, path="aide/index.html")[1]["ok"] and dit(vu["url"]) == (404, "Cette page n'est plus là.")
        assert dit(res["url"]) == (200, AIDE)                                                # celles du projet restent
