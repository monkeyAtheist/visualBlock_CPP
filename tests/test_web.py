"""La famille Web dans les VI (0.36) : les requêtes (lire une adresse, envoyer des données, télécharger et envoyer
des fichiers), la session et ses réglages, le serveur HTTP d'un diagramme, les adresses ; le code généré et son
programme, contre le serveur d'essai (tests/serveur_web.py) sur l'interface locale. Rien ne sort de la machine.

Et « Lancer avec des arguments », le lancement sans interpréteur de commandes de la famille Liaisons.

Les blocs sans fil entre eux s'exécutent de gauche à droite : un Plan place ses nœuds dans l'ordre où on les
pose, et cet ordre est celui du programme.

    python3 -m pytest tests/test_web.py
"""
import hashlib
import http.client
import json
import os
import shutil
import socket
import subprocess
import time

import pytest

from harness import ROOT, Server
from serveur_web import ServeurWeb, motif
from test_arrays import strict
from test_core import check, cli, make_project, node, program_output, wire
from test_liaisons import K, posix
from test_structures import generated, struct
from test_synchro import sequence, task, wait
from test_time_errors import attempt, frame
from test_variables import const, rd, show, var, wr

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    CATALOGUE = {b["id"]: b for b in json.load(_f)["blocks"]}


class Plan:
    """Un diagramme écrit ligne à ligne. Une broche reçoit la sortie d'un bloc, donnée par (bloc, broche), ou une
    valeur, posée en constante juste avant le bloc."""

    def __init__(self, prefixe="n"):
        self.prefixe, self.nodes, self.wires, self.variables = prefixe, [], [], []

    def suivant(self):
        """L'identifiant du prochain nœud posé."""
        return f"{self.prefixe}{len(self.nodes) + 1}"

    def fil(self, source, cible):
        self.wires.append(wire(f"{self.prefixe}w{len(self.wires) + 1}", source, cible))

    def pose(self, n):
        self.nodes.append(n)
        return n["id"]

    def k(self, value):
        """Une constante, du type de sa valeur ; une liste donne un tableau de chaînes."""
        nid = self.suivant()
        self.nodes.append(node(nid, "const.string_array", 0, 0, value=value) if isinstance(value, list) else K(nid, value))
        return (nid, "out")

    def bloc(self, typ, props=None, **pins):
        sources = {pin: (v if isinstance(v, tuple) else self.k(v)) for pin, v in pins.items()}
        nid = self.suivant()
        self.nodes.append(node(nid, typ, 0, 0, **(props or {})))
        for pin, source in sources.items():
            self.fil(source, (nid, pin))
        return nid

    def lit(self, reponse, emplacement, defaut=""):
        """La valeur à cet emplacement du JSON que rend la sortie « corps » d'un bloc (ou la sortie donnée)."""
        source = reponse if isinstance(reponse, tuple) else (reponse, "body")
        return (self.bloc("json.text_read", text=source, at=emplacement, fallback=defaut), "out")

    def sortie(self, name, source):
        """Une variable de sortie : le programme l'affiche à la fin, « nom = valeur »."""
        vid = f"{self.prefixe}v{len(self.variables) + 1}"
        self.variables.append(var(vid, name, scope="out"))
        self.fil(source, (self.pose(wr(self.suivant(), vid, 0, 0)), "in"))

    def affiche(self, source):
        self.fil(source, (self.pose(show(self.suivant(), 0, 0)), "x"))

    def vi(self):
        for i, n in enumerate(self.nodes):
            n["x"], n["y"] = 40 + 120 * i, 40 + 50 * (i % 5)
        return (self.nodes, self.wires, self.variables)


def lance(d, *args):
    code, out = cli("run", d, *(["--", *args] if args else []))
    assert code == 0, out
    return program_output(out), out


def valeurs(lignes):
    """« nom = valeur », ligne à ligne : un dictionnaire."""
    return dict(l.split(" = ", 1) for l in lignes if " = " in l)


def port_libre():
    """Un port où rien n'écoute : celui qu'un socket vient de rendre."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# --- les requêtes -------------------------------------------------------------------------------------------

def test_lire_envoyer_demander(tmp_path):
    """« Lire une adresse », « Envoyer des données », « Requête web », sans session : la réponse, son code, ses
    en-têtes ; le type du corps envoyé ; les encodages rendus en UTF-8 ; la compression ; les redirections ; un
    refus rendu comme une réponse quand la propriété le dit. Et les blocs d'adresse."""
    with ServeurWeb() as s:
        p = Plan()
        g = p.bloc("web.get", url=s.base + "/json")
        p.sortie("mesure", p.lit(g, "mesure", 0.0))
        p.sortie("nom", p.lit(g, "nom"))
        p.sortie("points", p.lit(g, "points[2]", 0))
        p.sortie("code", (g, "code"))
        e = p.bloc("web.post", url=s.base + "/echo", data='{"consigne": 3.3}')
        p.sortie("méthode", p.lit(e, "methode"))
        p.sortie("type json", p.lit(e, "/entetes/content-type"))
        p.sortie("corps", p.lit(e, "corps"))
        p.sortie("agent", p.lit(e, "/entetes/user-agent"))
        t = p.bloc("web.post", {"type": "text"}, url=s.base + "/echo", data="été")
        p.sortie("type texte", p.lit(t, "/entetes/content-type"))
        p.sortie("octets du texte", p.lit(t, "taille", 0))
        q = p.bloc("web.query", {"repeat": 2}, url="", name="voie", value="A 1", name2="unité", value2="m/s")
        f = p.bloc("web.post", {"type": "form"}, url=s.base + "/echo", data=(q, "out"))
        p.sortie("type formulaire", p.lit(f, "/entetes/content-type"))
        p.sortie("formulaire", p.lit(f, "corps"))
        r = p.bloc("web.request", {"method": "put", "type": "xml"}, url=s.base + "/echo?x=1&y=é", data="<a/>")
        p.sortie("méthode 2", p.lit(r, "methode"))
        p.sortie("question", p.lit(r, "question"))
        p.sortie("type xml", p.lit(r, "/entetes/content-type"))
        p.sortie("type de la réponse", p.lit((r, "headers"), "content-type"))
        p.sortie("serveur", p.lit((r, "headers"), "server"))
        sans = p.bloc("web.request", {"method": "DELETE"}, url=s.base + "/statut/204")
        p.sortie("code sans contenu", (sans, "code"))
        p.sortie("corps sans contenu", (p.bloc("str.length", s=(sans, "body")), "out"))
        tete = p.bloc("web.request", {"method": "HEAD"}, url=s.base + "/texte")
        p.sortie("code de HEAD", (tete, "code"))
        p.sortie("corps de HEAD", (p.bloc("str.length", s=(tete, "body")), "out"))
        p.sortie("longueur annoncée", p.lit((tete, "headers"), "content-length"))
        p.sortie("latin", (p.bloc("web.get", url=s.base + "/latin1"), "body"))
        p.sortie("latin sans le dire", (p.bloc("web.get", url=s.base + "/latin1-sans-le-dire"), "body"))
        z = p.bloc("web.get", url=s.base + "/gzip")
        p.sortie("décompressé", (p.bloc("str.contains", s=(z, "body"), what="texte compressé, ligne 199\n"), "out"))
        p.sortie("redirigé", (p.bloc("web.get", url=s.base + "/redirige/3"), "body"))
        refus = p.bloc("web.get", {"strict": False}, url=s.base + "/statut/404?motif=absent")
        p.sortie("refus", (refus, "body"))
        p.sortie("code du refus", (refus, "code"))
        doubles = p.bloc("web.request", url=s.base + "/doubles")
        p.sortie("en-tête répété", p.lit((doubles, "headers"), "x-double"))
        # Les adresses.
        p.sortie("adresse", (p.bloc("web.query", {"repeat": 2}, url="http://h/p", name="voie", value="A 1", name2="é", value2="x&y"), "out"))
        p.sortie("adresse suivie", (p.bloc("web.query", url="http://h/p?a=1", name="b", value="2"), "out"))
        p.sortie("encodé", (p.bloc("web.encode", text="é à/b?c"), "out"))
        p.sortie("décodé", (p.bloc("web.decode", text="%C3%A9+%41%20b"), "out"))
        d = make_project(str(tmp_path), {"Main": p.vi()})
        lignes, out = lance(d)
        journal = s.journal()
    v = valeurs(lignes)
    assert v == {
        "mesure": "12.5", "nom": "voie A", "points": "3", "code": "200",
        "méthode": "POST", "type json": "application/json", "corps": '{"consigne": 3.3}', "agent": "Filaire/0.36",
        "type texte": "text/plain; charset=utf-8", "octets du texte": "5",
        "type formulaire": "application/x-www-form-urlencoded", "formulaire": "voie=A%201&unit%C3%A9=m%2Fs",
        "méthode 2": "PUT", "question": "x=1&y=%C3%A9", "type xml": "application/xml", "type de la réponse": "application/json",
        "serveur": "ServeurDEssai/1.0",
        "code sans contenu": "204", "corps sans contenu": "0", "code de HEAD": "200", "corps de HEAD": "0", "longueur annoncée": "27",
        "latin": "été à Noël, ça coûte 5 €", "latin sans le dire": "<html><body>été à Noël</body></html>", "décompressé": "true",
        "redirigé": "arrivé", "refus": "statut 404 : absent", "code du refus": "404", "en-tête répété": "a, b",
        "adresse": "http://h/p?voie=A%201&%C3%A9=x%26y", "adresse suivie": "http://h/p?a=1&b=2", "encodé": "%C3%A9%20%C3%A0%2Fb%3Fc", "décodé": "é A b",
    }, out
    # Ce que le serveur a vu : chaque requête une fois, avec sa méthode, et les trois redirections suivies.
    assert journal[:3] == [("GET", "/json"), ("POST", "/echo"), ("POST", "/echo")], journal
    assert ("PUT", "/echo?x=1&y=%C3%A9") in journal and ("DELETE", "/statut/204") in journal and ("HEAD", "/texte") in journal, journal
    assert [c for m, c in journal if c.startswith("/redirige/")] == ["/redirige/3", "/redirige/2", "/redirige/1", "/redirige/0"], journal
    # Le projet généré amène de quoi faire les requêtes : ses fichiers, la source compilée à part, sa bibliothèque.
    gen = os.path.join(d, "build", "gen")
    for name in ("fl_web.h", "fl_http.h", "web_transport.h", "web_transport.cpp"):
        assert os.path.isfile(os.path.join(gen, name)), name
    for name in ("fl_serve.h", "fl_link.h", "link_transport.cpp"):
        assert not os.path.exists(os.path.join(gen, name)), name
    assert "web_transport.o" in out and ("-lwinhttp" in out if os.name == "nt" else "-ldl" in out), out
    cpp = generated(d)
    assert '#include "fl_web.h"' in cpp and "flrt::web_get(flrt::WebSession(), " in cpp, cpp
    strict(d)


def test_un_projet_sans_web_n_amene_rien(tmp_path):
    """Sans bloc de la famille, ni requêtes ni serveur dans le projet généré, et rien de plus à l'édition des
    liens. Avec les seuls blocs d'adresse : leur en-tête, sans rien à compiler à part."""
    p = Plan()
    p.affiche(p.k("bonjour"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["bonjour"], out
    gen = os.path.join(d, "build", "gen")
    for name in ("fl_web.h", "fl_serve.h", "web_transport.h", "web_transport.cpp", "link_transport.cpp"):
        assert not os.path.exists(os.path.join(gen, name)), name
    assert "-ldl" not in out and "winhttp" not in out and "web_transport" not in out, out

    p = Plan()
    p.affiche((p.bloc("web.encode", text="a b"), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()}, name="A")
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["a%20b"], out
    gen = os.path.join(d, "build", "gen")
    assert os.path.isfile(os.path.join(gen, "fl_http.h"))
    for name in ("fl_web.h", "fl_serve.h", "web_transport.h", "web_transport.cpp", "link_transport.cpp"):
        assert not os.path.exists(os.path.join(gen, name)), name
    assert "-ldl" not in out and "web_transport" not in out, out


# --- la session ---------------------------------------------------------------------------------------------

def test_session(tmp_path):
    """Une session porte une adresse de base, des en-têtes, des identifiants ou un jeton, et garde les cookies ;
    ses réglages se choisissent à sa création. Une adresse complète l'emporte sur l'adresse de base."""
    with ServeurWeb() as s, ServeurWeb() as autre:
        p = Plan()
        ses = p.bloc("web.session", base=s.base + "/")
        h = p.bloc("web.header", web=(ses, "out"), name="X-Banc", value="trois")
        g = p.bloc("web.get", web=(h, "out"), url="echo?x=1")
        p.sortie("en-tête", p.lit(g, "/entetes/x-banc"))
        p.sortie("question", p.lit(g, "question"))
        b = p.bloc("web.auth_basic", web=(g, "out"), user="jean", password="s€cret")
        gb = p.bloc("web.get", web=(b, "out"), url="/basic")
        p.sortie("identifiants", (gb, "body"))
        j = p.bloc("web.auth_bearer", web=(gb, "out"), token="abc123")
        gj = p.bloc("web.get", web=(j, "out"), url="jeton")
        p.sortie("jeton", (gj, "body"))
        c1 = p.bloc("web.get", web=(gj, "out"), url="cookie/pose?nom=banc&valeur=7")
        c2 = p.bloc("web.get", web=(c1, "out"), url="cookie/lit")
        p.sortie("cookie", (c2, "body"))
        ailleurs = p.bloc("web.get", web=(c2, "out"), url=autre.base + "/statut/200?motif=ailleurs")
        p.sortie("adresse complète", (ailleurs, "body"))
        # Un en-tête de même nom remplace le premier, quelle que soit sa casse ; une valeur vide le retire.
        h2 = p.bloc("web.header", web=(ailleurs, "out"), name="x-banc", value="quatre")
        g2 = p.bloc("web.get", web=(h2, "out"), url="echo")
        p.sortie("en-tête remplacé", p.lit(g2, "/entetes/x-banc"))
        h3 = p.bloc("web.header", web=(g2, "out"), name="X-BANC", value="")
        g3 = p.bloc("web.get", web=(h3, "out"), url="echo")
        p.sortie("en-tête retiré", p.lit(g3, "/entetes/x-banc", "aucun"))
        # Un en-tête de type : le corps part avec lui quand la propriété du bloc dit « celui de la session ».
        h4 = p.bloc("web.header", web=(g3, "out"), name="Content-Type", value="application/vnd.banc+json")
        e4 = p.bloc("web.post", {"type": "none"}, web=(h4, "out"), url="echo", data="{}")
        p.sortie("type de la session", p.lit(e4, "/entetes/content-type"))
        e5 = p.bloc("web.post", web=(e4, "out"), url="echo", data="{}")
        p.sortie("type du bloc", p.lit(e5, "/entetes/content-type"))
        p.bloc("web.close", web=(e5, "out"))
        # Sans garder les cookies, sans suivre les redirections.
        s2 = p.bloc("web.session", {"cookies": False}, base=s.base)
        d1 = p.bloc("web.get", web=(s2, "out"), url="cookie/pose?nom=banc&valeur=8")
        d2 = p.bloc("web.get", web=(d1, "out"), url="cookie/lit")
        p.sortie("sans cookies", (p.bloc("str.length", s=(d2, "body")), "out"))
        s3 = p.bloc("web.session", {"follow": False}, base=s.base)
        r3 = p.bloc("web.get", web=(s3, "out"), url="redirige/2")
        p.sortie("sans suivre", (r3, "body"))
        p.sortie("code sans suivre", (r3, "code"))
        # Sans proxy, quoi que le système ait réglé ; et la session ordinaire, qui ne garde pas les cookies.
        s4 = p.bloc("web.session", {"proxy": "aucun"}, base=s.base)
        p.sortie("sans proxy", (p.bloc("web.get", web=(s4, "out"), url="statut/200?motif=direct"), "body"))
        p.bloc("web.get", url=s.base + "/cookie/pose?nom=banc&valeur=9")
        p.sortie("session ordinaire", (p.bloc("str.length", s=(p.bloc("web.get", url=s.base + "/cookie/lit"), "body")), "out"))
        d = make_project(str(tmp_path), {"Main": p.vi()})
        lignes, out = lance(d)
        journal, ailleurs_vu = s.journal(), autre.journal()
    assert valeurs(lignes) == {
        "en-tête": "trois", "question": "x=1", "identifiants": "bienvenue jean", "jeton": "jeton reconnu", "cookie": "banc=7",
        "adresse complète": "statut 200 : ailleurs", "en-tête remplacé": "quatre", "en-tête retiré": "aucun",
        "type de la session": "application/vnd.banc+json", "type du bloc": "application/json",
        "sans cookies": "0", "sans suivre": "par ici", "code sans suivre": "302", "sans proxy": "statut 200 : direct", "session ordinaire": "0",
    }, out
    assert ailleurs_vu == [("GET", "/statut/200?motif=ailleurs")], ailleurs_vu
    assert ("GET", "/redirige/1") not in journal, journal
    strict(d)


# --- les fichiers -------------------------------------------------------------------------------------------

def test_telecharger_et_envoyer_des_fichiers(tmp_path):
    """« Télécharger un fichier » écrit la réponse sur le disque, sous le nom donné ou, dans un dossier, sous
    celui que dit l'adresse ; « Envoyer un fichier » lit le sien à mesure, brut ou en formulaire."""
    source = tmp_path / "à envoyer.bin"
    source.write_bytes(motif(70000))
    recus = tmp_path / "reçus"
    recus.mkdir()
    ancien = tmp_path / "ancien.txt"
    ancien.write_text("ce qu'il y avait avant")
    with ServeurWeb() as s:
        p = Plan()
        d1 = p.bloc("web.download", url=s.base + "/gros?n=300000", path=str(tmp_path / "gros.bin"))
        p.sortie("fichier", (d1, "file"))
        p.sortie("taille", (d1, "size"))
        p.sortie("code", (d1, "code"))
        d2 = p.bloc("web.download", url=s.base + "/morceaux?n=40&taille=5000", path=str(recus))
        p.sortie("dans le dossier", (d2, "file"))
        p.sortie("taille par morceaux", (d2, "size"))
        d3 = p.bloc("web.download", url=s.base + "/texte", path=str(ancien))
        p.sortie("remplacé", (d3, "size"))
        d4 = p.bloc("web.download", {"strict": False}, url=s.base + "/statut/404?motif=absent", path=str(tmp_path / "refus.txt"))
        p.sortie("code du refus", (d4, "code"))
        u1 = p.bloc("web.upload", url=s.base + "/depot-motif", path=str(source))
        p.sortie("méthode", p.lit(u1, "methode"))
        p.sortie("reçu", p.lit(u1, "taille", 0))
        p.sortie("intact", p.lit(u1, "motif", False))
        u2 = p.bloc("web.upload", {"how": "post"}, url=s.base + "/depot", path=str(source))
        p.sortie("méthode 2", p.lit(u2, "methode"))
        p.sortie("type", p.lit(u2, "type"))
        p.sortie("empreinte", p.lit(u2, "sha256"))
        p.sortie("code du dépôt", (u2, "code"))
        u3 = p.bloc("web.upload", {"how": "form", "field": "pièce"}, url=s.base + "/depot", path=str(source))
        p.sortie("nom dans le formulaire", p.lit(u3, "/fichiers/pièce/nom"))
        p.sortie("taille dans le formulaire", p.lit(u3, "/fichiers/pièce/taille", 0))
        p.sortie("empreinte dans le formulaire", p.lit(u3, "/fichiers/pièce/sha256"))
        p.sortie("type dans le formulaire", p.lit(u3, "/fichiers/pièce/type"))
        d = make_project(str(tmp_path), {"Main": p.vi()})
        lignes, out = lance(d)
    empreinte = hashlib.sha256(motif(70000)).hexdigest()
    assert valeurs(lignes) == {
        "fichier": str(tmp_path / "gros.bin"), "taille": "300000", "code": "200",
        "dans le dossier": str(recus / "morceaux"), "taille par morceaux": "200000", "remplacé": "27", "code du refus": "404",
        "méthode": "PUT", "reçu": "70000", "intact": "true",
        "méthode 2": "POST", "type": "application/octet-stream", "empreinte": empreinte, "code du dépôt": "201",
        "nom dans le formulaire": "à envoyer.bin", "taille dans le formulaire": "70000", "empreinte dans le formulaire": empreinte,
        "type dans le formulaire": "application/octet-stream",
    }, out
    assert (tmp_path / "gros.bin").read_bytes() == motif(300000)
    assert (recus / "morceaux").read_bytes() == motif(200000)
    assert ancien.read_text(encoding="utf-8") == "bonjour, été comme hiver\n"
    assert (tmp_path / "refus.txt").read_text(encoding="utf-8") == "statut 404 : absent"
    # Aucun fichier inachevé ne reste.
    restes = [str(f) for f in tmp_path.rglob("*.partiel")]
    assert restes == [], restes
    strict(d)


# --- les erreurs --------------------------------------------------------------------------------------------

def essai(k, plan):
    """Une « Gestion d'erreur » autour d'un plan : son cadre « En cas d'erreur » affiche le code et le message."""
    handler = frame([show(f"e{k}c", 120, 40), show(f"e{k}m", 120, 90)],
                    [wire(f"e{k}1", (f"e{k}", "code"), (f"e{k}c", "x")), wire(f"e{k}2", (f"e{k}", "message"), (f"e{k}m", "x"))])
    nodes, wires, variables = plan.vi()
    assert not variables
    return attempt(f"e{k}", 40 + 700 * k, 40, 600, 240, frame(nodes, wires), handler)


def test_erreurs(tmp_path):
    """Une requête qui n'aboutit pas lève l'erreur −11, qui dit la requête et ce qui s'est passé ; une valeur
    refusée, −4 ; un fichier que l'on ne peut pas écrire ou lire, −3. L'adresse d'un message est montrée sans
    ce qui suit son « ? »."""
    fermé = port_libre()
    absent = tmp_path / "absent.bin"
    with ServeurWeb() as s:
        cas = []

        def un(attendu_code, attendu, construit):
            plan = Plan(f"p{len(cas)}_")
            construit(plan)
            cas.append((str(attendu_code), attendu, essai(len(cas), plan)))

        un(-11, f"requête GET http://127.0.0.1:{fermé}/x : connexion impossible à 127.0.0.1:{fermé} : rien n'y écoute, ou un pare-feu la refuse",
           lambda p: p.bloc("web.get", url=f"http://127.0.0.1:{fermé}/x"))
        un(-11, f"requête GET {s.base}/statut/500?… : le serveur a répondu 500 (Internal Server Error) : « statut 500 : panne »",
           lambda p: p.bloc("web.get", url=s.base + "/statut/500?motif=panne&cle=secrete"))
        un(-11, f"requête POST {s.base}/statut/403 : le serveur a répondu 403 (Forbidden) : « statut 403 : rien de plus à dire »",
           lambda p: p.bloc("web.post", url=s.base + "/statut/403", data="{}"))
        un(-11, f"requête GET {s.base}/lent?… : pas de réponse complète de 127.0.0.1:{s.port} dans le délai (0,3 s)",
           lambda p: p.bloc("web.get", {"timeout": 300}, url=s.base + "/lent?ms=3000"))
        un(-11, f"requête GET {s.base}/boucle : redirection impossible : plus de ",
           lambda p: p.bloc("web.get", url=s.base + "/boucle"))
        un(-11, f"requête GET {s.base}/ferme : 127.0.0.1:{s.port} a fermé la connexion sans répondre",
           lambda p: p.bloc("web.get", url=s.base + "/ferme"))
        un(-4, "l'adresse de la requête est vide", lambda p: p.bloc("web.get", url=""))
        un(-4, "adresse sans « http:// » ni « https:// » : « exemple.fr/x » (une session avec une adresse de base permet de n'en donner que la suite)",
           lambda p: p.bloc("web.get", url="exemple.fr/x"))
        un(-4, "adresse avec un nom d'utilisateur (« utilisateur@hôte ») : les identifiants se donnent par le bloc « Identifiants »",
           lambda p: p.bloc("web.get", url="http://jean:secret@127.0.0.1/x"))
        un(-4, "méthode incorrecte : « GE T » (GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS)",
           lambda p: p.bloc("web.request", {"method": "GE T"}, url=s.base + "/texte"))
        un(-4, "une requête GET n'emporte pas de corps : ce qui est câblé sur « corps » serait perdu",
           lambda p: p.bloc("web.request", url=s.base + "/texte", data="x"))
        un(-4, "délai de 0 ms : au moins 1 ms, ou −1 pour ne pas en fixer", lambda p: p.bloc("web.get", {"timeout": 0}, url=s.base + "/texte"))
        un(-4, "nom d'en-tête incorrect : « X Banc » (des lettres sans accent, des chiffres, des tirets ; ni espace ni « : »)",
           lambda p: p.bloc("web.header", web=(p.bloc("web.session"), "out"), name="X Banc", value="1"))
        un(-4, "l'adresse de base d'une session ne porte pas de « ? » : « http://h/p?… »", lambda p: p.bloc("web.session", base="http://h/p?cle=1"))
        un(-4, "proxy incorrect : « un proxy » (« proxy.exemple.fr:8080 »)", lambda p: p.bloc("web.session", {"proxy": "un proxy"}))
        un(-4, "un nom d'utilisateur ne contient pas de « : » (« a:b »)",
           lambda p: p.bloc("web.auth_basic", web=(p.bloc("web.session"), "out"), user="a:b", password="c"))
        un(-4, "texte mal encodé : un « % » doit être suivi de deux chiffres hexadécimaux (« %20 ») dans « 100 % »", lambda p: p.bloc("web.decode", text="100 %"))

        def fermee(p):
            ses = p.bloc("web.session", base=s.base)
            p.bloc("web.close", web=(ses, "out"))
            p.bloc("web.close", web=(ses, "out"))   # fermer deux fois ne fait rien
            p.bloc("web.get", web=(ses, "out"), url="texte")
        un(-11, "session web fermée : « Session web » en ouvre une autre", fermee)
        un(-3, f"impossible d'écrire le fichier « {tmp_path / 'nulle part' / 'x.bin'} » : introuvable",
           lambda p: p.bloc("web.download", url=s.base + "/texte", path=str(tmp_path / "nulle part" / "x.bin")))
        un(-11, f"requête GET {s.base}/statut/404?… : le serveur a répondu 404 (Not Found) : « statut 404 : rien ici »",
           lambda p: p.bloc("web.download", url=s.base + "/statut/404?motif=rien ici", path=str(tmp_path / "jamais.bin")))
        un(-3, f"impossible d'envoyer le fichier « {absent} » : introuvable", lambda p: p.bloc("web.upload", url=s.base + "/depot", path=str(absent)))
        un(-4, "manière d'envoyer inconnue : « patch » (put, post ou form)",
           lambda p: p.bloc("web.upload", {"how": "patch"}, url=s.base + "/depot", path=str(absent)))
        d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
        lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    # La clé donnée dans l'adresse n'est dans aucun message.
    assert "secrete" not in "\n".join(lignes)
    # Un téléchargement refusé ne laisse rien : ni le fichier, ni son ébauche.
    assert not (tmp_path / "jamais.bin").exists() and not list(tmp_path.rglob("*.partiel"))
    strict(d)


def test_une_erreur_non_attrapee_arrete_le_programme(tmp_path):
    p = Plan()
    p.bloc("web.get", url=f"http://127.0.0.1:{port_libre()}/")
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("run", d)
    assert code != 0 and "Erreur -11 : requête GET http://127.0.0.1:" in out and "connexion impossible à " in out and "VI « Main », bloc n2" in out, out


@pytest.fixture(scope="module")
def certificat(tmp_path_factory):
    """Un certificat auto-signé pour 127.0.0.1 : un client qui vérifie doit le refuser."""
    if not shutil.which("openssl"):
        pytest.skip("openssl absent : pas de certificat d'essai")
    c = tmp_path_factory.mktemp("certificat")
    r = subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(c / "cle.pem"), "-out", str(c / "cert.pem"), "-days", "3",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return str(c / "cert.pem"), str(c / "cle.pem")


def test_https_et_certificat(tmp_path, certificat):
    """En HTTPS, le certificat du serveur est vérifié : un certificat auto-signé est refusé, et le message le
    dit ; une session dont la propriété « Vérifier le certificat » est décochée l'accepte."""
    with ServeurWeb(*certificat) as s:
        assert s.base.startswith("https://")
        refuse = Plan("a")
        refuse.bloc("web.get", url=s.base + "/texte")
        p = Plan()
        ses = p.bloc("web.session", {"verify": False}, base=s.base)
        g = p.bloc("web.get", web=(ses, "out"), url="json")
        p.sortie("mesure", p.lit(g, "mesure", 0.0))
        e = p.bloc("web.post", web=(g, "out"), url="echo", data='{"a": 1}')
        p.sortie("corps", p.lit(e, "corps"))
        nodes, wires, variables = p.vi()
        d = make_project(str(tmp_path), {"Main": ([essai(0, refuse)] + nodes, wires, variables)})
        lignes, out = lance(d)
    assert lignes[0] == "-11", out
    assert lignes[1].startswith(f"requête GET {s.base}/texte : le certificat de 127.0.0.1:{s.port} n'est pas reconnu"), out
    assert lignes[2:] == ["mesure = 12.5", 'corps = {"a": 1}'], out


# --- le serveur d'un diagramme ------------------------------------------------------------------------------

def vi_serveur(dossier, fichier, combien):
    """Un VI qui sert : il affiche son port, répond à `combien` requêtes selon leur chemin, puis s'arrête."""
    def cadre(valeurs_, construit):
        p = Plan(f"c{len(cadres)}_")
        construit(p)
        nodes, wires, _ = p.vi()
        cadres.append((nodes, wires, {"values": valeurs_} if valeurs_ is not None else {"values": [], "default": True}))

    cadres = []
    R, C = ("cas", "t1"), ("cas", "t2")   # la requête, son corps

    def bonjour(p):
        nom = p.bloc("web.request_param", request=R, name="nom", fallback="personne")
        banc = p.bloc("web.request_header", request=(nom, "out"), name="x-banc")
        a = p.bloc("str.concat", {"repeat": 4}, a="bonjour ", b=(nom, "value"), b2=" (", b3=(banc, "value"), b4=")")
        p.bloc("web.reply", request=(banc, "out"), body=(a, "out"))
    cadre(["/bonjour"], bonjour)

    def infos(p):
        i = p.bloc("web.request_info", request=R)
        absent = p.bloc("web.request_param", request=(i, "out"), name="absent", fallback="défaut")
        entete = p.bloc("web.request_header", request=(absent, "out"), name="X-Absent")
        p.affiche((absent, "found"))
        p.affiche((entete, "found"))
        tout = p.bloc("arr.build", {"repeat": 6}, e=(i, "method"), e2=(i, "target"), e3=(i, "host"), e4=(i, "type"), e5=(absent, "value"), e6=C)
        h = p.bloc("web.reply_header", request=(entete, "out"), name="X-Essai", value="un")
        p.bloc("web.reply", {"type": "text"}, request=(h, "out"), body=(p.bloc("str.join", a=(tout, "out"), sep="|"), "out"), code=201)
    cadre(["/infos"], infos)
    cadre(["/json"], lambda p: p.bloc("web.reply", request=R, body='{"ok": true}'))
    cadre(["/page"], lambda p: p.bloc("web.reply", request=R, body="<p>été</p>"))
    cadre(["/fichier"], lambda p: p.bloc("web.reply_file", request=R, path=fichier))
    cadre(None, lambda p: p.affiche((p.bloc("web.reply_folder", request=R, folder=dossier), "found")))

    cas = struct("cas", "case", 300, 40, 900, 260, tunnels=[("t1", "in", 40), ("t2", "in", 80)], frames=cadres, selector="string")
    # Le port s'affiche avant que la boucle n'attende : son bloc est à gauche d'elle.
    boucle = struct("b", "for", 300, 40, 1300, 340, tunnels=[("t1", "in", 60), ("t2", "out", 30)], frames=[([
        const("bk", "i32", 10000, 20, 100), node("bw", "web.wait_request", 100, 40), cas,
    ], [
        wire("b1", ("b", "t1"), ("bw", "server")), wire("b2", ("bk", "out"), ("bw", "timeout")), wire("b3", ("bw", "request"), ("cas", "t1")),
        wire("b4", ("bw", "body"), ("cas", "t2")), wire("b5", ("bw", "path"), ("cas", "sel")), wire("b6", ("bw", "out"), ("b", "t2")),
    ])])
    nodes = [const("p0", "i32", 0, 0, 40), node("s", "web.serve", 60, 40), show("port", 180, 400), const("n", "i32", combien, 60, 0), boucle,
             node("fin", "web.stop_serving", 1600, 40), const("dit", "string", "fini", 1600, 200), show("ditfini", 1750, 200)]
    wires = [wire(1, ("p0", "out"), ("s", "port")), wire(2, ("s", "actual"), ("port", "x")), wire(3, ("s", "out"), ("b", "t1")), wire(4, ("n", "out"), ("b", "n")),
             wire(5, ("b", "t2"), ("fin", "server")), wire(6, ("dit", "out"), ("ditfini", "x"))]
    return (nodes, wires)


def demande(port, methode, chemin, corps=None, entetes=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        c.request(methode, chemin, body=corps, headers=entetes or {})
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
    finally:
        c.close()


def test_serveur_dans_un_diagramme(tmp_path):
    """« Servir (HTTP) », « Attendre une requête » et les blocs qui la lisent et y répondent : un VI sert huit
    requêtes, qu'un client d'ici lui envoie, puis s'arrête. Une requête à laquelle aucun bloc ne répond reçoit
    « 404 »."""
    dossier = tmp_path / "pages"
    dossier.mkdir()
    (dossier / "index.html").write_text("<h1>Banc n° 3</h1>", encoding="utf-8")
    (dossier / "mesures.csv").write_text("t;u\n0;12,4\n", encoding="utf-8")
    fichier = tmp_path / "relevé.json"
    fichier.write_text('{"tension": 12.4}', encoding="utf-8")
    d = make_project(str(tmp_path), {"Main": vi_serveur(str(dossier), str(fichier), 8)})
    code, out = cli("build", d)
    assert code == 0, out
    exe = os.path.join(d, "build", "bin", "P.exe" if os.name == "nt" else "P")
    prog = subprocess.Popen([exe], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        port = int(prog.stdout.readline())
        r = demande(port, "GET", "/bonjour?nom=Zo%C3%A9+B&autre=1", entetes={"X-Banc": "trois"})
        assert r[0] == 200 and r[2].decode("utf-8") == "bonjour Zoé B (trois)" and r[1]["content-type"] == "text/plain; charset=utf-8", r
        r = demande(port, "POST", "/infos?x=1", corps="consigne", entetes={"Content-Type": "text/plain", "Host": "banc.test"})
        assert r[0] == 201 and r[2].decode("utf-8") == "POST|/infos?x=1|banc.test|text/plain|défaut|consigne" and r[1]["x-essai"] == "un", r
        r = demande(port, "GET", "/json")
        assert r[0] == 200 and r[2] == b'{"ok": true}' and r[1]["content-type"] == "application/json", r
        r = demande(port, "GET", "/page")
        assert r[0] == 200 and r[2].decode("utf-8") == "<p>été</p>" and r[1]["content-type"] == "text/html; charset=utf-8", r
        r = demande(port, "GET", "/fichier")
        assert r[0] == 200 and r[2] == b'{"tension": 12.4}' and r[1]["content-type"] == "application/json", r
        r = demande(port, "GET", "/")
        assert r[0] == 200 and r[2].decode("utf-8") == "<h1>Banc n° 3</h1>" and r[1]["content-type"] == "text/html; charset=utf-8", r
        r = demande(port, "GET", "/mesures.csv")
        assert r[0] == 200 and r[2] == b"t;u\n0;12,4\n" and r[1]["content-type"].startswith("text/csv"), r
        r = demande(port, "GET", "/../relev%C3%A9.json")
        assert r[0] in (400, 404), r
        sortie, erreurs = prog.communicate(timeout=30)
    finally:
        if prog.poll() is None:
            prog.kill()
            prog.communicate()
    assert prog.returncode == 0 and erreurs == "", (prog.returncode, sortie, erreurs)
    # Un paramètre et un en-tête absents : « trouvé ? » faux. « Répondre depuis un dossier » rend vrai quand il a
    # trouvé le fichier, faux sinon.
    assert sortie.splitlines() == ["false", "false", "true", "true", "false", "fini"], sortie
    # Le projet amène le serveur et, avec lui, les liaisons ; pas les requêtes, dont il ne se sert pas.
    gen = os.path.join(d, "build", "gen")
    for name in ("fl_serve.h", "fl_http.h", "fl_link.h", "link_transport.h", "link_transport.cpp"):
        assert os.path.isfile(os.path.join(gen, name)), name
    for name in ("fl_web.h", "web_transport.cpp"):
        assert not os.path.exists(os.path.join(gen, name)), name
    strict(d)


def test_erreurs_du_serveur(tmp_path):
    """Un port déjà pris, un port qui n'existe pas, un serveur jamais ouvert, une requête jamais reçue : l'erreur
    −11, et un message qui dit quoi faire. Un délai dépassé n'en est pas une."""
    with socket.socket() as pris:
        pris.bind(("127.0.0.1", 0))
        pris.listen(1)
        occupe = pris.getsockname()[1]
        cas = []

        def un(attendu_code, attendu, construit):
            plan = Plan(f"p{len(cas)}_")
            construit(plan)
            cas.append((str(attendu_code), attendu, essai(len(cas), plan)))

        jamais = "requête jamais reçue : câblez la sortie « requête » de « Attendre une requête », et ne vous en servez que si son délai n'a pas passé"
        un(-11, f"le serveur HTTP ne s'ouvre pas : le port {occupe} est déjà pris par un autre programme", lambda p: p.bloc("web.serve", port=occupe))
        un(-11, "le serveur HTTP ne s'ouvre pas : le port 70000 n'existe pas (de 0 à 65535)", lambda p: p.bloc("web.serve", port=70000))
        un(-11, "serveur HTTP jamais ouvert : câblez la sortie de « Servir (HTTP) »",
           lambda p: p.bloc("web.wait_request", server=(p.pose(rd(p.suivant(), "vs", 0, 0)), "out"), timeout=10))
        un(-11, jamais, lambda p: p.bloc("web.reply", request=(p.pose(rd(p.suivant(), "vr", 0, 0)), "out"), body="x"))

        def delai(p):
            s = p.bloc("web.serve", port=0)
            w = p.bloc("web.wait_request", server=(s, "out"), timeout=50)
            p.affiche((w, "timedout"))
            p.affiche((w, "path"))
            p.bloc("web.reply", request=(w, "request"), body="x")
        un(-11, jamais, delai)
        d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [], [var("vs", "serveur", "web_server"), var("vr", "requête", "web_request")])})
        lignes, out = lance(d)
    # Le délai dépassé n'est pas une erreur : « délai dépassé ? » vrai, un chemin vide, et une requête à laquelle on ne répond pas.
    assert lignes[8:10] == ["true", ""], out
    del lignes[8:10]
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, message, _) in enumerate(cas):
        assert lignes[2 * k:2 * k + 2] == [code_, message], (k, lignes[2 * k:2 * k + 2])


# --- types, analyse, format ---------------------------------------------------------------------------------

def test_types_et_broches(tmp_path):
    """Une chaîne ne va pas sur une session ; une session ne va pas sur un bloc générique ; un serveur n'est pas
    une session ; l'entrée « session » des requêtes se laisse sans fil, pas celle des blocs qui la règlent ; une
    session ne se donne pas en constante."""
    code, out = check(tmp_path, {"Main": ([const("s", "string", "http://h", 0, 0), node("f", "web.close", 150, 0)], [wire(1, ("s", "out"), ("f", "web"))])})
    assert code == 1 and "session web" in out and "chaîne" in out, out
    code, out = check(tmp_path, {"Main": ([node("o", "web.session", 0, 0), show("p", 200, 0)], [wire(1, ("o", "out"), ("p", "x"))])}, name="G")
    assert code == 1 and "« Afficher » ne prend pas de session web : seuls les blocs de la famille Web s'en servent." in out, out
    code, out = check(tmp_path, {"Main": ([node("o", "web.serve", 0, 0), node("f", "web.close", 200, 0)], [wire(1, ("o", "out"), ("f", "web"))])}, name="E")
    assert code == 1 and "serveur HTTP" in out and "session web" in out, out
    code, out = check(tmp_path, {"Main": ([node("o", "web.serve", 0, 0), node("w", "web.wait_request", 200, 0), node("b", "arr.build", 400, 0)],
                                          [wire(1, ("o", "out"), ("w", "server")), wire(2, ("w", "request"), ("b", "e"))])}, name="U")
    assert code == 1 and "ne prend pas de requête reçue" in out, out
    # Sans fil sur « session » : une requête se fait, un réglage n'a rien à régler.
    code, out = check(tmp_path, {"Main": ([const("u", "string", "http://h", 0, 0), node("g", "web.get", 150, 0)], [wire(1, ("u", "out"), ("g", "url"))])}, name="S")
    assert code == 0, out
    code, out = check(tmp_path, {"Main": ([node("h", "web.header", 0, 0)], [])}, name="H")
    assert code == 1 and "« Ajouter un en-tête »" in out and "session" in out, out
    code, out = check(tmp_path, {"Main": ([node("h", "web.close", 0, 0)], [])}, name="F")
    assert code == 1 and "« Fermer la session »" in out, out
    d = make_project(str(tmp_path), {"Main": ([], [])}, name="C", globals=[{"id": "g", "name": "api", "type": "web_session", "const": True}])
    code, out = cli("check", d)
    assert code == 1 and ("La variable globale « api » ne peut pas être une constante : une session web se crée pendant l'exécution, par un bloc "
                          "de la famille Web.") in out, out


def test_une_entree_facultative_dans_un_bloc_du_projet(tmp_path):
    """« optional » (0.36), dans le catalogue d'un projet : une entrée qui est une référence se laisse sans fil,
    et le bloc reçoit une référence non créée. La clé est refusée ailleurs, et le bloc ignoré avec un message."""
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.etat", "name": "État de la session", "category": "Perso",
         "inputs": [{"id": "s", "name": "session", "type": "web_session", "optional": True}],
         "outputs": [{"id": "out", "name": "état", "type": "string"}],
         "expr": "flrt::to_string($s)", "includes": ["\"fl_web.h\""]},
        {"id": "perso.nombre", "name": "Nombre", "inputs": [{"id": "x", "name": "x", "type": "f64", "optional": True}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$x"},
        {"id": "perso.file", "name": "File", "inputs": [{"id": "q", "name": "file", "type": "queue<string>", "optional": True}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "0.0"},
        {"id": "perso.sortie", "name": "Sortie", "outputs": [{"id": "out", "name": "o", "type": "web_session", "optional": True}],
         "expr": "flrt::WebSession()", "includes": ["\"fl_web.h\""]},
        {"id": "perso.mot", "name": "Mot", "inputs": [{"id": "s", "name": "session", "type": "web_session", "optional": "oui"}],
         "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "0.0"},
    ]}
    p = Plan()
    p.affiche((p.bloc("perso.etat"), "out"))
    p.affiche((p.bloc("perso.etat", s=(p.bloc("web.session", base="http://127.0.0.1:1"), "out")), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()}, blocs={"perso.blocks.json": lib})
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["session web ordinaire", "session web ouverte (http://127.0.0.1:1)"], out
    refus = "« optional » ne vaut que pour une entrée qui est une référence, ou une image"
    assert f"bloc « perso.nombre » ignoré — {refus} (« x »)" in out, out
    assert f"bloc « perso.file » ignoré — {refus} (« q »)" in out, out
    assert f"bloc « perso.sortie » ignoré — {refus} (« out »)" in out, out
    assert "bloc « perso.mot » ignoré — « optional » vaut true ou false (broche « s »)" in out, out
    assert "flrt::to_string(flrt::WebSession())" in generated(d), generated(d)


def test_sous_vi_variable_et_globale_de_type_web(tmp_path):
    """Une session passe en entrée et en sortie d'un sous-VI, dans une variable locale et dans une variable
    globale : ce sont des copies de la même poignée, et l'en-tête ajouté par l'une vaut pour toutes."""
    with ServeurWeb() as s:
        enfant = Plan("c")
        entree = enfant.pose(rd("cin", "s", 0, 0))
        h = enfant.bloc("web.header", web=(entree, "out"), name="X-Banc", value=(enfant.pose(rd("cq", "q", 0, 0)), "out"))
        g = enfant.bloc("web.get", web=(h, "out"), url="echo")
        enfant.fil((g, "out"), (enfant.pose(wr("co", "o", 0, 0)), "in"))
        enfant.fil(enfant.lit(g, "/entetes/x-banc"), (enfant.pose(wr("cr", "r", 0, 0)), "in"))
        nodes, wires, _ = enfant.vi()
        child = (nodes, wires, [var("s", "Session", "web_session", "in"), var("q", "Valeur", "string", "in", ""),
                                var("o", "Session suivante", "web_session", "out"), var("r", "Reçu", "string", "out")])
        p = Plan()
        ses = p.bloc("web.session", base=s.base)
        p.fil((ses, "out"), (p.pose(wr("g1", "gs", 0, 0)), "in"))
        appel = p.bloc("subvi", {"vi": "Demande"}, s=(p.pose(rd("g2", "gs", 0, 0)), "out"), q="par le sous-VI")
        p.sortie("reçu", (appel, "r"))
        p.fil((appel, "o"), (p.pose(wr("l1", "vl", 0, 0)), "in"))
        g2 = p.bloc("web.get", web=(p.pose(rd("l2", "vl", 0, 0)), "out"), url="echo")
        p.sortie("par la variable", p.lit(g2, "/entetes/x-banc"))
        p.bloc("web.close", web=(g2, "out"))
        nodes, wires, variables = p.vi()
        main = (nodes, wires, variables + [var("vl", "courante", "web_session")])
        d = make_project(str(tmp_path), {"Main": main, "Demande": child}, globals=[{"id": "gs", "name": "api", "type": "web_session"}])
        lignes, out = lance(d)
    assert lignes == ["reçu = par le sous-VI", "par la variable = par le sous-VI"], out
    header = generated(d, "vi_Demande.h")
    assert '#include "fl_web.h"' not in header and "const flrt::WebSession& " in header, header
    assert "flrt::WebSession api;" in generated(d, "fl_globals.cpp")
    strict(d)


def test_format_23(tmp_path):
    """Une variable de type session web, serveur HTTP ou requête reçue fait un VI au format 23 ; sans elle, le
    format reste celui d'avant, que les blocs de la famille ne changent pas."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        for typ in ("web_session", "web_server", "web_request"):
            data = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}, "variables": [var("v1", "banc", typ)]}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                assert json.load(f)["format"] == 23, typ
        data = {"format": 18, "description": "", "diagram": {"nodes": [node("n1", "web.session", 0, 0), node("n2", "web.close", 200, 0)],
                                                             "wires": [wire(1, ("n1", "out"), ("n2", "web"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] < 22
    code, out = cli("run", d)
    assert code == 0, out
    # Un fichier d'une version à venir n'est pas lu.
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 58, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 57 : un cadre web sans variable sur la face-avant
    code, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- des tâches ---------------------------------------------------------------------------------------------

def test_deux_taches_une_session(tmp_path):
    """Deux tâches font chacune quinze requêtes par la même session : chacune reçoit ses réponses, jamais celles
    de l'autre."""
    def demandeuse(nid, y, quoi):
        boucle = struct(nid + "b", "for", 120, 30, 520, 150, tunnels=[("t1", "in", 40), ("t2", "in", 80), ("t3", "out", 110, "index")], frames=[([
            node(nid + "q", "web.get", 140, 40),
        ], [
            wire(nid + "1", (nid + "b", "t1"), (nid + "q", "web")), wire(nid + "2", (nid + "b", "t2"), (nid + "q", "url")),
            wire(nid + "3", (nid + "q", "body"), (nid + "b", "t3")),
        ])])
        return task(nid, 400, y, 740, 220, [const(nid + "n", "i32", 15, 20, 150), const(nid + "m", "string", "statut/200?motif=" + quoi, 20, 90), boucle], [
            wire(nid + "4", (nid, "t1"), (nid + "b", "t1")), wire(nid + "5", (nid + "m", "out"), (nid + "b", "t2")),
            wire(nid + "6", (nid + "n", "out"), (nid + "b", "n")), wire(nid + "7", (nid + "b", "t3"), (nid, "t2")),
        ], tunnels=[("t1", "in", 40), ("t2", "out", 110)])

    with ServeurWeb() as s:
        nodes = [const("c", "string", s.base, 20, 40), node("p", "web.session", 160, 40), demandeuse("a", 20, "A"), demandeuse("z", 280, "Z"),
                 wr("o1", "v1", 1300, 60), wr("o2", "v2", 1300, 320),
                 struct("fin", "sequence", 1400, 40, 300, 160, tunnels=[("t1", "in", 30), ("t2", "in", 70), ("t3", "in", 110)], frames=[(
                     [node("f", "web.close", 100, 30)], [wire("f1", ("fin", "t1"), ("f", "web"))])])]
        wires = [wire(i, a, b) for i, (a, b) in enumerate([
            (("c", "out"), ("p", "base")), (("p", "out"), ("a", "t1")), (("p", "out"), ("z", "t1")), (("a", "t2"), ("o1", "in")),
            (("z", "t2"), ("o2", "in")), (("p", "out"), ("fin", "t1")), (("a", "t2"), ("fin", "t2")), (("z", "t2"), ("fin", "t3"))])]
        d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("v1", "réponses de A", scope="out"), var("v2", "réponses de Z", scope="out")])})
        lignes, out = lance(d)
        attendu = ["réponses de A = [" + ", ".join(['"statut 200 : A"'] * 15) + "]", "réponses de Z = [" + ", ".join(['"statut 200 : Z"'] * 15) + "]"]
        assert lignes == attendu, out
        exe = os.path.join(d, "build", "bin", "P")
        for _ in range(5):
            r = subprocess.run([exe], capture_output=True, text=True, timeout=60)
            assert r.returncode == 0 and r.stdout.splitlines() == attendu, r.stdout + r.stderr


@pytest.mark.skipif(os.name == "nt", reason="sous Windows, une requête en attente n'est abandonnée que lorsque le serveur donne signe de vie, ou à son délai")
def test_une_tache_priee_de_s_arreter_abandonne_sa_requete(tmp_path):
    """Une tâche attend la réponse d'un serveur qui se tait ; le VI la prie de s'arrêter. La requête tourne court,
    comme toute attente : pas d'erreur, un corps vide, le code 0. La suite de la tâche s'exécute, une requête
    faite ensuite ne part pas, et le programme rend la main sans attendre les vingt secondes du serveur."""
    with ServeurWeb() as s:
        attente = task("t", 200, 40, 1100, 220, [
            const("u", "string", s.base + "/muet?ms=20000", 20, 40), node("g", "web.get", 200, 40, timeout=-1),
            node("l", "str.length", 380, 40), show("corps", 500, 40), show("code", 500, 100),
            const("u2", "string", s.base + "/texte", 560, 150), node("g2", "web.get", 700, 40),
            node("l2", "str.length", 860, 40), show("corps2", 960, 40), show("code2", 960, 100),
            const("f", "string", "la tâche a fini", 1000, 160), show("fin", 1040, 160),
        ], [
            wire("t1", ("u", "out"), ("g", "url")), wire("t2", ("g", "body"), ("l", "s")), wire("t3", ("l", "out"), ("corps", "x")),
            wire("t4", ("g", "code"), ("code", "x")), wire("t5", ("u2", "out"), ("g2", "url")), wire("t6", ("g2", "body"), ("l2", "s")),
            wire("t7", ("l2", "out"), ("corps2", "x")), wire("t8", ("g2", "code"), ("code2", "x")), wire("t9", ("f", "out"), ("fin", "x")),
        ])
        wait_nodes, wait_wires = wait("s2", 400, 20, 40)
        seq = sequence("s1", 200, 320, 400, 160, [
            (wait_nodes, wait_wires),
            ([node("s3", "sync.stop_request", 40, 40)], [wire("s4", ("s1", "x1"), ("s3", "token"))]),
        ], tunnels=[("x1", "in", 40)])
        main = ([node("m1", "sync.stop_obtain", 20, 20), attente, seq], [wire(1, ("m1", "out"), ("t", "token")), wire(2, ("m1", "out"), ("s1", "x1"))])
        d = make_project(str(tmp_path), {"Main": main})
        code, out = cli("build", d)
        assert code == 0, out
        debut = time.monotonic()
        r = subprocess.run([os.path.join(d, "build", "bin", "P.exe" if os.name == "nt" else "P")], capture_output=True, text=True, encoding="utf-8", timeout=60)
        duree = time.monotonic() - debut
        journal = s.journal()
    assert r.returncode == 0 and r.stderr == "", r.stdout + r.stderr
    assert r.stdout.splitlines() == ["0", "0", "0", "0", "la tâche a fini"], r.stdout
    assert duree < 8, duree
    assert [c for m, c in journal] == ["/muet?ms=20000"], journal


# --- tous les blocs de la famille ---------------------------------------------------------------------------

def test_chaque_bloc_de_la_famille_se_compile(tmp_path):
    """Le code de chaque bloc de la famille Web, tel que le catalogue l'écrit, se compile sans le moindre
    avertissement avec g++ et clang++ : un VI qui les contient tous, câblés au plus simple, et que l'on
    n'exécute pas."""
    famille = [b for b in CATALOGUE.values() if b.get("category") == "Web"]
    assert len(famille) == 23
    nodes = [rd("sv", "vs", 0, 0), rd("ev", "ve", 0, 60), rd("rv", "vr", 0, 120), const("ks", "string", "x", 0, 180)]
    wires = []
    for i, b in enumerate(famille):
        nid = f"b{i}"
        nodes.append(node(nid, b["id"], 300 + 140 * (i % 8), 40 + 120 * (i // 8)))
        for pin in b.get("inputs", []):
            if "default" in pin or pin.get("optional"):
                continue
            source = {"web_session": ("sv", "out"), "web_server": ("ev", "out"), "web_request": ("rv", "out"), "string": ("ks", "out")}[pin["type"]]
            wires.append(wire(len(wires), source, (nid, pin["id"])))
    variables = [var("vs", "session", "web_session"), var("ve", "serveur", "web_server"), var("vr", "requête", "web_request")]
    d = make_project(str(tmp_path), {"Main": (nodes, wires, variables)})
    code, out = cli("gen", d)
    assert code == 0, out
    cpp = generated(d)
    for b in famille:
        appel = (b.get("expr") or " ".join(b.get("code", []))).split("(")[0].split()[-1]
        assert appel.startswith("flrt::") and appel + "(" in cpp, (b["id"], appel)
    strict(d)


# --- lancer un programme, avec ses arguments ----------------------------------------------------------------

@posix
def test_lancer_un_programme_avec_ses_arguments(tmp_path):
    """« Lancer avec des arguments » : le programme reçoit ses arguments tels quels, sans interpréteur de
    commandes entre les deux ; une espace, une apostrophe, un « $ » ou un « ; » n'y ont rien de particulier."""
    p = Plan()
    lance_ = p.bloc("link.process_start_args", program="printf", args=["%s|%s|%s\\n", "a b", "c'd $HOME; echo x", "été"])
    ligne = p.bloc("link.read_line", link=(lance_, "out"))
    p.sortie("arguments", (ligne, "line"))
    p.bloc("link.close", link=(ligne, "out"))
    ici = p.bloc("link.process_start_args", program="pwd", directory=str(tmp_path))
    l2 = p.bloc("link.read_line", link=(ici, "out"))
    p.sortie("dossier", (l2, "line"))
    p.bloc("link.close", link=(l2, "out"))
    # La sortie d'erreur, jointe à la sortie quand la propriété le dit.
    joint = p.bloc("link.process_start_args", {"merge": True}, program="ls", args=["/filaire-dossier-qui-n-existe-pas"])
    l3 = p.bloc("link.read_line", link=(joint, "out"))
    p.sortie("erreur jointe", (p.bloc("str.contains", s=(l3, "line"), what="filaire-dossier-qui-n-existe-pas"), "out"))
    p.bloc("link.close", link=(l3, "out"))
    nodes, wires, variables = p.vi()
    inconnu = Plan("a")
    inconnu.bloc("link.process_start_args", program="filaire-programme-inconnu", args=["x"])
    vide = Plan("b")
    vide.bloc("link.process_start_args", program="  ")
    d = make_project(str(tmp_path), {"Main": (nodes + [essai(1, inconnu), essai(2, vide)], wires, variables)})
    lignes, out = lance(d)
    assert lignes[:2] == ["-10", "lancement de « filaire-programme-inconnu » impossible : le programme « filaire-programme-inconnu » est introuvable "
                          "sur cette machine"], out
    assert lignes[2:4] == ["-10", "lancement impossible : le nom du programme est vide"], out
    assert valeurs(lignes[4:]) == {"arguments": "a b|c'd $HOME; echo x|été", "dossier": os.path.realpath(str(tmp_path)), "erreur jointe": "true"}, out
    cpp = generated(d)
    assert "flrt::link_process_start_args(" in cpp, cpp
    strict(d)


# --- l'exemple ----------------------------------------------------------------------------------------------

def test_exemple_web(tmp_path):
    """DemoWeb (0.36) : le programme sert trois requêtes par HTTP, dans une tâche, et s'interroge lui-même — une
    mesure lue en JSON, une consigne envoyée, une adresse que le serveur ne traite pas."""
    d = tmp_path / "DemoWeb"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoWeb"), d)
    code, out = cli("run", str(d))
    assert code == 0, out
    # Les sorties s'affichent dans l'ordre où le diagramme les range, de haut en bas : celui de l'histoire.
    attendu = ["tension lue = 12.4", "réponse à la consigne = consigne reçue : 3.3 V", "code d'une adresse inconnue = 404"]
    assert program_output(out) == attendu, out
    exe = os.path.join(d, "build", "bin", "DemoWeb.exe" if os.name == "nt" else "DemoWeb")
    for _ in range(10):
        r = subprocess.run([exe], capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0 and r.stdout.splitlines() == attendu, r.stdout + r.stderr
    cpp = open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()
    assert 'flrt::Task tache_a1("la tâche « Serveur »", [&] {' in cpp, cpp
    assert "flrt::web_serve(" in cpp and "flrt::web_wait_request(" in cpp and "flrt::web_reply(" in cpp and "flrt::web_stop_serving(" in cpp
    assert "flrt::web_session(" in cpp and "flrt::web_get(" in cpp and "flrt::web_post(" in cpp and "flrt::web_request(" in cpp
    strict(str(d))
