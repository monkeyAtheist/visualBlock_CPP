"""L'aperçu d'une vue web, dans le cœur : ce que l'outil prépare et sert quand l'onglet « IHM » demande à voir la page
d'une vue sans compiler son programme. /api/view/preview garde ce que le programme servirait — la page, les fichiers de
la vue, les modules de l'outil, vue.json — et le sert à la racine d'une autre adresse de la boucle locale, 127.0.0.2 :
un autre site que l'éditeur pour le navigateur, qui donne alors à la page un processus à elle. Chaque aperçu prend
l'adresse suivante, parmi seize, pour ne pas hériter du processus d'une page qui ne répondrait plus. filaire.js y est
précédé du pont qui passe à l'éditeur ce que la page demande à son programme. Ce qui n'est pas enregistré est pris : le
modèle, les textes de la vue, les VI. Un aperçu remplace le précédent. Son adresse ne sert rien d'autre que ses fichiers,
sous son seul nom, et ne se laisse pas écrire.

Aucun navigateur ici. Le sous-onglet « Aperçu », la page jouée et le programme simulé sont dans
tests/test_ui_vue_apercu.py ; le programme simulé seul, dans tests/editeur.test.mjs.

    python3 -m pytest tests/test_vue_apercu.py
"""
import http.client
import json
import os
import re
import shutil
import socket
import urllib.parse

import pytest

from harness import Server
from test_core import cli
from test_face_avant import boucle, genere, projet
from test_variables import var
from test_vue_dessinee import FICHIERS, MODELE, VUE
from test_vue_web import MODELE as A_LA_MAIN
from test_vue_web import BOITES, PAGE, compteur, fichiers_de, lit, ressource

REMPLACE = "Cet aperçu a été remplacé par un autre : relancez-le depuis l'éditeur."
QUE_SES_FICHIERS = "L'aperçu d'une vue ne sert que ses fichiers : sa page parle à un programme simulé, par filaire.js."


def a_l_adresse(adresse, methode="GET", hote=None, corps=None):
    """Une requête à l'adresse de l'aperçu, sous le nom d'hôte qu'on veut : (code, type, octets)."""
    u = urllib.parse.urlsplit(adresse)
    c = http.client.HTTPConnection(u.hostname, u.port, timeout=10)
    try:
        c.putrequest(methode, (u.path or "/") + ("?" + u.query if u.query else ""), skip_host=True)
        c.putheader("Host", u.netloc if hote is None else hote)
        if corps is not None:
            c.putheader("Content-Length", str(len(corps)))
        c.endheaders(corps)
        r = c.getresponse()
        return r.status, r.getheader("Content-Type"), r.read()
    finally:
        c.close()


def du_programme(d):
    """Ce que le programme compilé servirait : {adresse: (type, octets)}, lu dans le code que l'outil génère pour une copie du
    projet. Le projet, lui, n'a pas de dossier build : l'aperçu n'en fait pas."""
    copie = shutil.copytree(d, os.path.join(os.path.dirname(os.path.dirname(d)), "copies", os.path.basename(d)))
    code, out = cli("gen", copie)
    assert code == 0, out[-3000:]
    return fichiers_de(genere(copie, "fl_ihm_page.cpp"))


def apercu(srv, nom="Compteur", **plus):
    """Demande l'aperçu de la vue d'un projet : ce que l'outil répond, quand il le prépare."""
    code, res = srv.post("/api/view/preview", {"project": nom, "overrides": {}, **plus})
    assert code == 200, res
    return res


def pont(srv, cle):
    """Le pont, tel que l'outil le place en tête de filaire.js : il y a écrit ce qui nomme l'aperçu, et l'adresse de l'éditeur
    qui l'a demandé."""
    texte = ressource("web/js/previewbridge.js").decode("utf-8")
    assert texte.count("__APERCU_CLE__") == 1 and texte.count("__APERCU_EDITEUR__") == 1
    return texte.replace("__APERCU_CLE__", cle).replace("__APERCU_EDITEUR__", srv.url).encode("utf-8")


def test_l_apercu_sert_ce_que_le_programme_servirait(tmp_path):
    """/api/view/preview prépare l'aperçu de la vue d'un projet et rend son adresse — une autre adresse de la boucle locale
    que celle de l'éditeur, 127.0.0.2, au port qui suit le sien — et la clé qui nomme cet aperçu. À cette adresse, chaque
    fichier que le programme compilé servirait, à l'octet près et sous le même type : la page qui dessine la vue à « / »,
    les modules de l'outil sous « filaire/ », les fichiers du dossier, vue.json — que la réponse donne aussi à l'éditeur.
    filaire.js y est précédé du pont, qui porte la clé et l'adresse de l'éditeur. Rien n'y est gardé par le navigateur.
    Rien d'autre n'y est servi — ni le modèle, ni l'éditeur, ni son API — ; rien ne s'y écrit ; un autre nom d'hôte que
    le sien est refusé, et l'adresse de l'éditeur, 127.0.0.1, n'a rien à ce port."""
    ws = tmp_path / "ws"
    d = compteur(ws, MODELE, FICHIERS)
    servis = du_programme(d)
    with Server(workspace=str(ws)) as srv:
        res = apercu(srv)
        assert sorted(res) == ["errors", "key", "ok", "origin", "url", "vue", "warnings"] and res["ok"] is True
        port = int(res["origin"].rsplit(":", 1)[1])
        assert re.fullmatch(r"[0-9a-f]{16}", res["key"]) and res["origin"] == f"http://127.0.0.2:{port}" and srv.port < port <= srv.port + 21
        assert res["url"] == f"{res['origin']}/?apercu={res['key']}"
        assert res["vue"] == json.loads(servis["vue.json"][1]) and res["vue"]["drawn"] is True and (res["errors"], res["warnings"]) == ([], [])
        # Les fichiers du programme, un par un.
        assert sorted(servis) == sorted(["index.html", "filaire.js", "vue.json", "logo.png", "perso.css", "perso.js", "filaire/style.css", "filaire/vue.css"] + [
            f"filaire/js/{m}.js" for m in ("vue", "viewsheet", "sheet", "gestures", "windows", "dialogbox", "elements", "table", "tree", "graph", "plot", "scale", "shapes", "types", "files",
                                           "decor", "filebrowser", "webframe", "rules", "util")])
        for adresse, (mime, octets) in servis.items():
            attendu = pont(srv, res["key"]) + b"\n" + octets if adresse == "filaire.js" else octets
            assert a_l_adresse(f"{res['origin']}/{adresse}") == (200, mime, attendu), adresse
        assert a_l_adresse(res["url"]) == (200, "text/html; charset=utf-8", ressource("web/vue.html"))
        # Rien n'est gardé d'une fois sur l'autre.
        c = http.client.HTTPConnection("127.0.0.2", port, timeout=10)
        c.request("GET", "/perso.css")
        r = c.getresponse()
        assert (r.status, r.getheader("Cache-Control"), r.getheader("Access-Control-Allow-Origin"), r.read()) == (200, "no-store", None, FICHIERS["perso.css"].encode("utf-8"))
        c.close()
        # Rien d'autre que ces fichiers.
        for absent in ("/vue.ihm.json", "/panel.json", "/style.css", "/js/app.js", "/js/vue.js", "/api/workspace", "/api/view?project=Compteur", "/filaire/", "/filaire/js/designer.js",
                       "/filaire/js/../../vue.ihm.json", "/state", "/hello"):
            code, mime, corps = a_l_adresse(res["origin"] + absent)
            assert code == 404 and json.loads(corps) == {"error": "introuvable : " + absent.split("?")[0]}, absent
        # Rien ne s'y écrit : ce que la page demande à son programme ne passe pas par là.
        for methode, chemin in (("POST", "/hello"), ("POST", "/set"), ("POST", "/api/view/save"), ("PUT", "/perso.css"), ("DELETE", "/perso.css"), ("POST", "/")):
            code, mime, corps = a_l_adresse(res["origin"] + chemin, methode, corps=b"{}")
            assert code == 405 and json.loads(corps) == {"error": QUE_SES_FICHIERS}, (methode, chemin)
        # Un autre nom d'hôte : une page d'ailleurs qui ferait passer son nom pour cette adresse n'y lit rien.
        for hote in ("exemple.test", f"exemple.test:{port}", f"127.0.0.1:{srv.port}", f"127.0.0.1:{port}", f"localhost:{port}", "127.0.0.2", f"127.0.0.18:{port}",
                     f"127.0.0.2:{port}0", f"[::1]:{port}", ""):
            code, mime, corps = a_l_adresse(res["url"], hote=hote)
            assert code == 403 and json.loads(corps) == {"error": "hôte refusé"}, hote
        # L'aperçu n'écoute qu'à son adresse : à celle de l'éditeur, ce port n'est à personne.
        if port != srv.port:
            with pytest.raises(OSError):
                a_l_adresse(f"http://127.0.0.1:{port}/?apercu={res['key']}")
        # L'éditeur, lui, ne sert pas l'aperçu, et ne le prépare pas sans son jeton.
        assert srv.request("GET", "/vue.json")[0] == 404
        assert srv.request("POST", "/api/view/preview", {"project": "Compteur", "overrides": {}}, token=False)[0] == 403
    assert not os.path.exists(os.path.join(d, "build"))                                    # rien n'a été compilé, ni même généré


def test_l_apercu_prend_ce_qui_n_est_pas_enregistre(tmp_path):
    """L'aperçu montre la vue telle qu'elle est dans l'éditeur. Le modèle qu'il donne (« view ») remplace celui du disque ;
    ses textes (« texts ») remplacent les fichiers de même nom, et s'ajoutent quand le fichier n'existe pas encore — la
    feuille de style et le script de l'utilisateur sont alors annoncés à la page ; ses VI (« overrides »), ceux du disque :
    une variable qu'on vient de créer est liée. Rien de cela n'est écrit. Un texte qui n'en est pas un, au nom qui sort
    du dossier, ou de plus de deux mégaoctets, est refusé."""
    ws = tmp_path / "ws"
    d = compteur(ws, MODELE, {"logo.png": FICHIERS["logo.png"], "perso.css": FICHIERS["perso.css"]})
    modele_ecrit = lit(d, "ihm", "principale", "vue.ihm.json")
    with Server(workspace=str(ws)) as srv:
        res = apercu(srv)
        assert res["vue"]["title"] == "Compteur dessiné" and res["vue"]["own"] == ["perso.css"] and a_l_adresse(res["origin"] + "/perso.js")[0] == 404
        # Le modèle de l'éditeur : un titre, un élément déplacé, un autre retiré.
        modele = json.loads(json.dumps(MODELE))
        modele["window"]["title"] = "Pas encore enregistré"
        modele["items"][1]["x"] = 77
        del modele["items"][2]
        res = apercu(srv, view=modele)
        assert res["vue"]["title"] == "Pas encore enregistré" and [e["id"] for e in res["vue"]["items"]] == [e["id"] for e in modele["items"]] and res["vue"]["items"][1]["x"] == 77
        assert json.loads(a_l_adresse(res["origin"] + "/vue.json")[2]) == res["vue"]
        # Ses textes : celui qui remplace, celui qui n'existe pas encore.
        res = apercu(srv, texts={"perso.css": "#titre { color: #c00; }\n", "perso.js": "window.neuf = true;\n"})
        assert res["vue"]["own"] == ["perso.css", "perso.js"] and res["vue"]["title"] == "Compteur dessiné"
        assert a_l_adresse(res["origin"] + "/perso.css") == (200, "text/css; charset=utf-8", b"#titre { color: #c00; }\n")
        assert a_l_adresse(res["origin"] + "/perso.js") == (200, "text/javascript; charset=utf-8", b"window.neuf = true;\n")
        assert a_l_adresse(res["origin"] + "/logo.png") == (200, "image/png", FICHIERS["logo.png"])
        # Ses VI : une sortie de plus au VI principal, qu'un élément du modèle montre déjà.
        vi = json.loads(lit(d, "Main.vi.json"))
        vi["variables"].append(var("neuve", "neuve", "f64", "out", 0.0))
        modele = json.loads(json.dumps(MODELE))
        modele["items"].append({"id": "neuve", "kind": "field", "var": "neuve", "x": 300, "y": 200})
        sans = apercu(srv, view=modele)
        assert sans["errors"] == [VUE + " : l'élément « neuve » (un champ) montre « neuve » : le VI principal « Main » n'a pas de variable « neuve » (ni de ce nom, ni de cet identifiant)."]
        code, avec = srv.post("/api/view/preview", {"project": "Compteur", "overrides": {"Main": vi}, "view": modele})
        assert code == 200 and avec["errors"] == [] and [v["name"] for v in avec["vue"]["variables"]][-1] == "neuve" and avec["vue"]["items"][-1]["var"] == "neuve"
        # Ce qui n'est pas un texte de la vue.
        for nom, texte, raison in (("../project.json", "{}", "L'aperçu ne prend pas ce texte de la vue : « ../project.json »."), ("logo.png", "x", "L'aperçu ne prend pas ce texte de la vue : « logo.png »."),
                                   ("perso.css", 3, "L'aperçu ne prend pas ce texte de la vue : « perso.css »."), ("perso.css", "a" * (2 * 1024 * 1024 + 1), "« perso.css » dépasse deux mégaoctets.")):
            assert srv.post("/api/view/preview", {"project": "Compteur", "overrides": {}, "texts": {nom: texte}}) == (400, {"error": raison}), nom
        # Un refus laisse l'aperçu d'avant en place.
        assert a_l_adresse(avec["url"])[0] == 200 and json.loads(a_l_adresse(avec["origin"] + "/vue.json")[2]) == avec["vue"]
    # Le disque n'a pas changé.
    assert lit(d, "ihm", "principale", "vue.ihm.json") == modele_ecrit and lit(d, "ihm", "principale", "perso.css") == FICHIERS["perso.css"]
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["logo.png", "perso.css", "vue.ihm.json"]
    assert "neuve" not in lit(d, "Main.vi.json")


def test_l_apercu_d_une_page_ecrite_a_la_main(tmp_path):
    """Une vue écrite à la main a le même aperçu : sa page à « / » et sous son nom, ses fichiers à leur chemin, filaire.js
    précédé du pont, vue.json ; des modules de l'outil, ceux qui dessinent les popups, et eux seuls, comme le programme les lui
    servirait. La page qu'on écrit dans l'éditeur et qui n'est pas enregistrée est celle qu'on voit. Une page qui ne s'appelle pas
    index.html est servie sous les deux noms."""
    ws = tmp_path / "ws"
    d = compteur(ws, A_LA_MAIN, {"index.html": PAGE, "css/style.css": "p { color: #18222e; }\n"})
    compteur(ws, {**A_LA_MAIN, "page": "accueil.html"}, {"accueil.html": PAGE.replace("Essai", "Accueil")}, nom="Accueil")
    servis = du_programme(d)
    assert sorted(servis) == sorted(BOITES + ["css/style.css", "filaire.js", "index.html", "vue.json"])
    with Server(workspace=str(ws)) as srv:
        res = apercu(srv)
        assert res["vue"] == json.loads(servis["vue.json"][1]) and "drawn" not in res["vue"] and "types" not in res["vue"] and (res["errors"], res["warnings"]) == ([], [])
        for adresse, (mime, octets) in servis.items():
            attendu = pont(srv, res["key"]) + b"\n" + octets if adresse == "filaire.js" else octets
            assert a_l_adresse(f"{res['origin']}/{adresse}") == (200, mime, attendu), adresse
        assert a_l_adresse(res["url"]) == (200, "text/html; charset=utf-8", PAGE.encode("utf-8"))
        assert a_l_adresse(res["origin"] + "/filaire/js/vue.js")[0] == 404 and a_l_adresse(res["origin"] + "/filaire/style.css")[0] == 404
        # La page telle qu'on est en train de l'écrire.
        neuve = PAGE.replace("<p id=\"p\">vue</p>", "<p id=\"p\">pas encore enregistrée</p>")
        res = apercu(srv, texts={"index.html": neuve})
        assert a_l_adresse(res["url"])[2] == neuve.encode("utf-8") and a_l_adresse(res["origin"] + "/index.html")[2] == neuve.encode("utf-8")
        assert lit(d, "ihm", "principale", "index.html") == PAGE
        # Une page sous un autre nom.
        res = apercu(srv, "Accueil")
        accueil = PAGE.replace("Essai", "Accueil").encode("utf-8")
        assert a_l_adresse(res["url"]) == (200, "text/html; charset=utf-8", accueil) and a_l_adresse(res["origin"] + "/accueil.html")[2] == accueil
        assert a_l_adresse(res["origin"] + "/index.html")[2] == accueil


def test_un_apercu_remplace_le_precedent(tmp_path):
    """Il n'y a qu'un aperçu à la fois : en demander un autre — d'une autre vue, ou de la même une fois changée — remplace
    le précédent, à l'adresse suivante et sous une autre clé. La page de l'ancien, rechargée, le dit, au lieu de montrer
    l'autre vue ; ses fichiers ne sont plus servis, et ceux du nouveau ne le sont qu'à son adresse. Seize aperçus plus
    loin, la première adresse revient : la clé de l'ancien n'y ouvre rien. Une vue qui a des erreurs se regarde quand
    même, et la réponse les donne à l'éditeur, avec ses avertissements. Un projet sans vue web n'a pas d'aperçu ; un
    projet inconnu non plus."""
    ws = tmp_path / "ws"
    compteur(ws, MODELE, FICHIERS)
    autre = compteur(ws, A_LA_MAIN, {"index.html": PAGE}, nom="Autre")
    projet(ws, {"Main": boucle()}, nom="Sans")
    vue_de_l_autre = json.loads(du_programme(autre)["vue.json"][1])
    with Server(workspace=str(ws)) as srv:
        un = apercu(srv)
        assert a_l_adresse(un["origin"] + "/logo.png")[0] == 200
        deux = apercu(srv, "Autre")
        port = int(un["origin"].rsplit(":", 1)[1])
        assert (un["origin"], deux["origin"]) == (f"http://127.0.0.2:{port}", f"http://127.0.0.3:{port}") and un["key"] != deux["key"]
        code, mime, corps = a_l_adresse(un["url"])
        assert (code, mime) == (200, "text/html; charset=utf-8") and REMPLACE in corps.decode("utf-8") and "<script" not in corps.decode("utf-8")
        assert a_l_adresse(deux["url"])[2] == PAGE.encode("utf-8") and json.loads(a_l_adresse(deux["origin"] + "/vue.json")[2]) == vue_de_l_autre
        assert a_l_adresse(deux["origin"] + "/logo.png")[0] == 404 and a_l_adresse(deux["origin"] + "/filaire/js/vue.js")[0] == 404
        # À l'adresse de l'ancien : plus rien de lui, et rien du nouveau.
        for fichier in ("/logo.png", "/vue.json", "/filaire.js", "/index.html"):
            assert a_l_adresse(un["origin"] + fichier)[0] == 404, fichier
        assert REMPLACE in a_l_adresse(f"{un['origin']}/?apercu={deux['key']}")[2].decode("utf-8")
        # Sans clé, ou sous une clé inventée : la même réponse.
        for adresse in (deux["origin"] + "/", deux["origin"] + "/?apercu=", deux["origin"] + "/?apercu=0000000000000000"):
            assert REMPLACE in a_l_adresse(adresse)[2].decode("utf-8"), adresse
        # La même vue, redemandée : un autre aperçu encore.
        trois = apercu(srv, "Autre")
        assert trois["key"] != deux["key"] and REMPLACE in a_l_adresse(deux["url"])[2].decode("utf-8") and a_l_adresse(trois["url"])[2] == PAGE.encode("utf-8")
        # Seize adresses, à tour de rôle : la dix-septième demande retrouve la première, sous une clé neuve.
        suite = [apercu(srv, "Autre") for _ in range(14)]
        assert [s["origin"] for s in suite] == [f"http://127.0.0.{k}:{port}" for k in range(5, 18)] + [un["origin"]]
        assert a_l_adresse(suite[-1]["url"])[2] == PAGE.encode("utf-8") and REMPLACE in a_l_adresse(un["url"])[2].decode("utf-8")
        assert len({s["key"] for s in suite} | {un["key"], deux["key"], trois["key"]}) == 17
        # Une vue qui a une erreur et un avertissement : son aperçu est prêt, et les dit.
        bancal = {"format": 2, "items": [{"id": "libre", "kind": "switch", "x": 0, "y": 0}, {"id": "v", "kind": "field", "var": "vitesse", "x": 0, "y": 50}]}
        res = apercu(srv, view=bancal)
        assert res["errors"] == [VUE + " : l'élément « v » (un champ) montre « vitesse » : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."]
        assert res["warnings"] == [VUE + " : l'élément « libre » (un interrupteur) n'est lié à aucune variable : il est dessiné, et ne fait rien."]
        assert a_l_adresse(res["url"])[2] == ressource("web/vue.html") and [e["id"] for e in res["vue"]["items"]] == ["libre", "v"] and "var" not in res["vue"]["items"][1]
        # Pas de vue, pas d'aperçu ; et celui d'avant reste.
        assert srv.post("/api/view/preview", {"project": "Sans", "overrides": {}}) == (400, {"error": "Ce projet n'a pas d'IHM à lui."})
        code, refus = srv.post("/api/view/preview", {"project": "Inconnu", "overrides": {}})
        assert code in (400, 404) and "Inconnu" in refus["error"], refus
        assert a_l_adresse(res["url"])[0] == 200 and REMPLACE not in a_l_adresse(res["url"])[2].decode("utf-8")


def test_l_adresse_de_l_apercu(tmp_path):
    """Les adresses de l'aperçu ne sont ouvertes qu'à la première demande, de 127.0.0.2 à 127.0.0.17, toutes au même port :
    le premier qui soit libre, sur chacune, après celui de l'éditeur — si le suivant est pris sur une seule, c'est le
    prochain. Ce port reste le même ensuite. L'outil arrêté, aucune ne répond plus."""
    ws = tmp_path / "ws"
    compteur(ws, MODELE, FICHIERS)
    srv = Server(workspace=str(ws)).start()
    pris = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        try:
            pris.bind(("127.0.0.9", srv.port + 1))
            pris.listen(1)
            occupe = True
        except OSError:
            occupe = False                                                                  # un autre programme l'a déjà : c'est tout comme
        res = apercu(srv)
        port = int(res["origin"].rsplit(":", 1)[1])
        assert srv.port + 1 < port <= srv.port + 21 if occupe else srv.port < port <= srv.port + 21
        assert res["origin"] == f"http://127.0.0.2:{port}" and a_l_adresse(res["url"])[0] == 200
        encore = apercu(srv)
        assert encore["origin"] == f"http://127.0.0.3:{port}" and a_l_adresse(encore["url"])[0] == 200
    finally:
        pris.close()
        srv.stop()
    for adresse in (res["url"], encore["url"], f"http://127.0.0.17:{port}/"):
        with pytest.raises(OSError):
            a_l_adresse(adresse)
