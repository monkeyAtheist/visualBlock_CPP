"""Les pages que montrent les cadres web d'une IHM (resources/frame_transport.cpp, après la 0.62), au plus près. Ce que dit un texte —
un site, un fichier, du HTML, rien —, et un morceau de HTML mis en page : lus comme la page les lit (web/js/webframe.js, joué par
Node). Puis le petit serveur qui donne ces pages : ce que nomme un chemin, dans la vue, dans un dossier, ailleurs ; ce qu'il donne d'un
lieu, et ce qu'il refuse ; une page faite pour la racine d'un site ; un film par morceaux ; la fin d'une longue page ; les textes du
diagramme ; bien des connexions à la fois, et comment il s'arrête.

Des fautes sont posées une à une dans la source, que ces essais doivent voir. Sous Windows, le même banc est joué par
tests/test_windows.py.

    python3 -m pytest tests/test_frame_transport.py
"""
import http.client
import json
import os
import pathlib
import random
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse

import pytest

from harness import ROOT, verifie_la_fermeture
from test_ihm_transport import ASAN, WARNINGS

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
CADRES = os.path.join(RESOURCES, "frame_transport.cpp")
SOURCES = [os.path.join(HERE, "banc_cadres.cpp"), os.path.join(RESOURCES, "link_transport.cpp")]


def compile_(d, nom, *options, cadres=CADRES):
    exe = os.path.join(str(d), nom)
    r = subprocess.run(["g++", "-std=c++17", *options, "-I", RESOURCES, "-o", exe, cadres, *SOURCES, "-pthread"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_cadres"), "banc_cadres", "-O1", *WARNINGS)


class Banc:
    """Le banc, à qui l'on parle ligne à ligne : b("fichier", clé, chemin) rend sa réponse."""

    def __init__(self, exe, ici=None, **plus):
        self.p = subprocess.Popen(exe if isinstance(exe, list) else [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ici, **plus)

    def __call__(self, *champs):
        ligne = "\t".join(str(c).replace("\n", "\1").replace("\t", "\2") for c in champs)
        self.p.stdin.write(ligne.encode() + b"\n")
        self.p.stdin.flush()
        dite = self.p.stdout.readline()
        assert dite, self.p.stderr.read().decode(errors="replace")[:3000]
        return json.loads(dite)

    def __enter__(self):
        return self

    def __exit__(self, erreur, *_):
        self.p.stdin.close()
        try:
            code = self.p.wait(30)
        finally:
            self.p.kill()
        dites = self.p.stderr.read().decode(errors="replace")
        self.p.stdout.close()
        self.p.stderr.close()
        if erreur is None:
            assert code == 0 and not dites, (code, dites[:3000])


def lit(url, methode="GET", **entetes):
    """Ce que le serveur répond : le code, les en-têtes — leurs noms en minuscules —, le corps."""
    u = urllib.parse.urlsplit(url)
    c = http.client.HTTPConnection(u.hostname, u.port, timeout=20)
    try:
        c.request(methode, u.path + ("?" + u.query if u.query else ""), headers={k.capitalize(): v for k, v in entetes.items()})
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
    except http.client.HTTPException as e:
        raise AssertionError(f"{url} : une réponse mal faite ({e!r})") from e
    finally:
        c.close()


def dit(url, **plus):
    """Le code, et le texte."""
    code, _, corps = lit(url, **plus)
    return code, corps.decode()


# --- ce que dit un texte ---------------------------------------------------------------------------------------------------------

def de_la_page(corps, cas):
    """Ce que la page fait de chaque cas (web/js/webframe.js, joué par Node)."""
    script = f"""import {{ readFileSync }} from 'node:fs';
        import {{ pageOf, wholePage, dressed }} from './web/js/webframe.js';
        process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map({corps})));"""
    r = subprocess.run(["node", "--input-type=module", "-e", script], input=json.dumps(cas), cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


MORCEAUX = ["", " ", "\n", "\t", "<", "</", "<!", ">", "!", "/", "\\", '"', "«", "p", "b>", "html", "HTML", "body", "Head", "header", "doctype", "http", "HTTPS", "://", "www.", "WWW.",
            "localhost", "LocalHost", ":", "80", "127", ".", "0", "192", "168", "1", "1234", "é", "#", "?", "a b", ".html", "C:", "&", ";", "{", "}"]


def au_hasard(graine, combien, morceaux):
    hasard = random.Random(graine)
    return ["".join(hasard.choice(MORCEAUX) for _ in range(hasard.randint(1, morceaux))) for _ in range(combien)]


def test_ce_que_dit_un_texte(banc):
    """Un site, que l'on complète ; un fichier ; du HTML, dès qu'il a une balise ou plusieurs lignes ; rien. La page et le programme en
    jugent de même, sur des textes tirés au hasard aussi."""
    dits = {
        "": ["", ""], " \t\n ": ["", ""], '""': ["", ""], '"  "': ["", ""],
        "https://exemple.fr/a?b=c#d": ["site", "https://exemple.fr/a?b=c#d"], " HTTP://Exemple.fr ": ["site", "HTTP://Exemple.fr"], "www.exemple.fr": ["site", "https://www.exemple.fr"],
        "localhost": ["site", "http://localhost"], "LOCALHOST:3000/x": ["site", "http://LOCALHOST:3000/x"], "192.168.1.20?x": ["site", "http://192.168.1.20?x"],
        "localhost.html": ["file", "localhost.html"], "192.168.1.20.html": ["file", "192.168.1.20.html"], "localhost:a": ["file", "localhost:a"], "1.2.3": ["file", "1.2.3"], "1234.1.1.1": ["file", "1234.1.1.1"],
        "aide/index.html": ["file", "aide/index.html"], '"C:\\Mes notes\\été.html"': ["file", "C:\\Mes notes\\été.html"], "file:///tmp/x.html": ["file", "file:///tmp/x.html"], '"': ["file", '"'],
        "ftp://exemple.fr": ["file", "ftp://exemple.fr"], "a < b": ["file", "a < b"], "a <3 b": ["file", "a <3 b"],
        "a <b>": ["html", ""], "</p": ["html", ""], "<!-- rien -->": ["html", ""], "une ligne\nune autre": ["html", ""], "https://exemple.fr\nhttps://exemple.com": ["html", ""],
    }
    textes = [*dits, *au_hasard(29, 3000, 6)]
    page = de_la_page("(t) => { const p = pageOf(t); return [p.kind, p.kind === 'html' ? '' : p.what, wholePage(t)]; }", textes)
    assert [x[:2] for x in page[:len(dits)]] == list(dits.values())
    with Banc(banc) as b:
        lus = [b("dit", t) for t in textes]
    assert lus == page, [(t, a, p) for t, a, p in zip(textes, lus, page) if a != p][:10]
    assert all(sum(x[0] == k for x in lus) > 30 for k in ("", "html", "site", "file"))


ALLURE = ["dark", "rgb(1, 2, 3)", "#ffffff", "13px 'Segoe UI', sans-serif"]


def test_un_morceau_de_html_mis_en_page(banc):
    """Il prend les lettres et le fond de son cadre ; un texte sans aucune balise garde ses lignes ; une page entière reste ce qu'elle
    est. Une allure ne peut rien écrire d'autre que ce qu'elle dit."""
    malin = ["light", "red; } </style><script>", "blue", "12px serif"]
    cas = [["<p>été</p>", *ALLURE], ["deux < trois & quatre\nlignes", *ALLURE], ["<!DOCTYPE html><p>x", *ALLURE], ["<HTML lang=fr>", *ALLURE], ["a <body\n>", *ALLURE], ["<head/>", *ALLURE], ["fin <html", *ALLURE],
           ["<header>x</header>", *ALLURE], ["<p>x", *malin]]
    page = de_la_page("([html, scheme, ink, fill, font]) => dressed(html, { scheme, ink, fill, font })", cas)
    style = ":root { color-scheme: dark; } body { margin: 8px; color: rgb(1, 2, 3); background: #ffffff; font: 13px 'Segoe UI', sans-serif;"
    assert page[0] == f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><style>{style} }}</style></head><body><p>été</p></body></html>\n'
    assert f"{style} white-space: pre-wrap; }}</style>" in page[1] and "<body>deux &lt; trois &amp; quatre\nlignes</body>" in page[1]
    assert page[2:7] == [c[0] for c in cas[2:7]] and "<body><header>x</header></body>" in page[7]
    assert "color: red  /stylescript; background: blue;" in page[8]
    cas += [[t, *ALLURE] for t in au_hasard(31, 1500, 8)]
    attendu = de_la_page("([html, scheme, ink, fill, font]) => dressed(html, { scheme, ink, fill, font })", cas)
    with Banc(banc) as b:
        lus = [b("met", *c) for c in cas]
    assert lus == attendu, [(c[0], a, p) for c, a, p in zip(cas, lus, attendu) if a != p][:5]


def test_le_type_d_un_fichier(banc):
    """D'après la fin de son nom, sans regarder les majuscules. Un navigateur ne devine pas (nosniff) : ce qu'on ne connaît pas est à
    télécharger."""
    types = {"x.html": "text/html; charset=utf-8", "X.HTM": "text/html; charset=utf-8", "a.b.css": "text/css; charset=utf-8", "m.mjs": "text/javascript; charset=utf-8", "été.svg": "image/svg+xml",
             "a.woff2": "font/woff2", "a.wasm": "application/wasm", "a.pdf": "application/pdf", "a.mp4": "video/mp4", "a.json": "application/json; charset=utf-8", "a.csv": "text/csv; charset=utf-8"}
    autres = ["html", "x", "x.", "", "x.htmlx", "x.exe", "dossier.css/x"]
    with Banc(banc) as b:
        assert {n: b("type", n) for n in types} == types
        assert {b("type", n) for n in autres} == {"application/octet-stream"}


# --- le serveur ------------------------------------------------------------------------------------------------------------------

FILM = bytes(range(256)) * 1200
SUR_LE_DISQUE = {"index.html": b"l'accueil", "racine.css": b"/* racine */", "note #3.html": b"trois", "aide/index.html": b"celle du disque", "aide/plus.html": b"plus", "notes/essai \xc3\xa9.html": b"essai",
                 "notes/style.css": b"p {}", "notes/images/rond.svg": b"<svg/>", "notes/film.mp4": FILM, "notes/releve.json": b"{}", "notes/police.woff2": b"wOF2", "site/index.html": b"site",
                 "site/logo.svg": b"<svg id='logo'/>", "site/assets/app.js": b"app()", "site/m\xc3\xa9dias/a b.css": b"a b", "site/pages/a/b.html": b"b"}
DE_LA_VUE = {"aide/index.html": b"<h1>Aide</h1>", "aide/style.css": b"h1 {}", "aide/rond.svg": b"<svg id='vue'/>", "aide/film.mp4": FILM[:5000]}


def pose(racine, fichiers):
    for nom, octets in fichiers.items():
        chemin = racine / (nom.decode() if isinstance(nom, bytes) else nom.encode("latin-1").decode() if "\xc3" in nom else nom)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(octets)


class Monde:
    """Le banc, son serveur ouvert, deux lieux : celui d'un programme (vue : les fichiers qu'il emporte, puis le dossier d'un projet), et
    ce dossier seul (nu)."""

    def __init__(self, banc, racine, adresse="127.0.0.2", **plus):
        self.dossier = racine / "Projet"
        pose(self.dossier, SUR_LE_DISQUE)
        pose(racine, {"voisin.html": b"au-dessus", "voisin.css": b"/* au-dessus */"})
        pose(racine / "emporte", DE_LA_VUE)
        self.b = Banc(banc, self.dossier, **plus)
        assert self.b("ouvre", adresse) is True
        for nom, octets in DE_LA_VUE.items():
            assert self.b("porte", nom, racine / "emporte" / nom) == len(octets)
        self.vue, self.nu = self.b("lieu", 1, self.dossier), self.b("lieu", 0, self.dossier)
        self.hote = self.b("fichier", self.vue, "aide/index.html")["url"].split("/~")[0]

    def __enter__(self):
        self.b.__enter__()
        return self

    def __exit__(self, *erreur):
        self.b.__exit__(*erreur)

    def page(self, lieu, chemin):
        return self.b("fichier", lieu, chemin)

    def url(self, lieu, reste):
        return f"{self.hote}/~{lieu}/{reste}"


def test_la_page_que_nomme_un_chemin(banc, tmp_path):
    """Un fichier de la vue d'abord, puis du dossier, puis d'ailleurs ; un dossier donne son index.html. Un fichier du disque a l'adresse de
    son dossier à lui — celui du lieu s'il y est —, la même chaque fois, et ce qui change quand on l'écrit."""
    with Monde(banc, tmp_path) as m:
        assert re.fullmatch(r"http://127\.0\.0\.2:\d+", m.hote) and all(re.fullmatch("[0-9a-f]{32}", k) for k in (m.vue, m.nu)) and m.vue != m.nu
        for chemin in ("aide/index.html", " aide\n", "./aide/", "aide//", "aide\\index.html", ".\\aide"):
            assert m.page(m.vue, chemin) == {"url": m.url(m.vue, "aide/index.html"), "stamp": "", "error": ""}, chemin
        essai = m.page(m.vue, "notes/essai é.html")
        assert essai["url"] == m.url(m.nu, "notes/essai%20%C3%A9.html") and not essai["error"] and essai["stamp"].startswith("5-")
        for chemin in (m.dossier / "notes" / "essai é.html", "./notes//../notes/essai é.html", "file://" + urllib.parse.quote(str(m.dossier / "notes" / "essai é.html")), "FILE://" + str(m.dossier) + "/notes/essai é.html"):
            assert m.page(m.vue, chemin) == essai == m.page(m.nu, chemin), chemin
        assert m.page(m.nu, "aide")["url"] == m.url(m.nu, "aide/index.html")
        assert [m.page(m.vue, x)["url"] for x in (".", "notes/..", str(m.dossier) + "/")] == [m.url(m.nu, "index.html")] * 3
        # au-dessus du dossier : un lieu à lui, le même chaque fois
        haut = m.page(m.vue, "../voisin.html")
        cle = re.fullmatch(re.escape(m.hote) + "/~([0-9a-f]{32})/voisin.html", haut["url"])[1]
        assert cle not in (m.vue, m.nu) and m.page(m.nu, tmp_path / "voisin.html") == haut and m.page(m.nu, tmp_path / "voisin.css")["url"] == m.url(cle, "voisin.css")
        # ce qui suit le nom : un endroit de la page, ce qu'on lui demande ; un nom peut avoir un « # »
        assert m.page(m.vue, "aide/index.html#fin")["url"] == m.url(m.vue, "aide/index.html#fin")
        assert m.page(m.vue, 'aide?page=été 2&x=a"b%20#fin')["url"] == m.url(m.vue, "aide/index.html?page=%C3%A9t%C3%A9%202&x=a%22b%20#fin")
        assert [m.page(m.nu, x)["url"] for x in ("note #3.html", "note #3.html#bas", "note #3.html?a#b")] == [m.url(m.nu, "note%20%233.html" + x) for x in ("", "#bas", "?a#b")]


def test_une_page_qui_n_y_est_pas(banc, tmp_path):
    """On dit où on l'a cherchée. Rien à chercher, un lieu oublié : rien à montrer."""
    with Monde(banc, tmp_path) as m:
        rien = {"url": "", "stamp": ""}
        assert m.page(m.vue, " notes/absent.html#fin ") == {**rien, "error": f"« notes/absent.html » est introuvable : ni dans la vue, ni dans {m.dossier}."}
        assert m.page(m.nu, "notes") == {**rien, "error": f"« notes » est introuvable dans {m.dossier}."}
        assert m.page(m.nu, "/absent.html") == {**rien, "error": "« /absent.html » est introuvable."} == m.page(m.vue, "file:///absent.html")
        assert m.page(m.nu, "x" * 5000)["error"].startswith("« xxx")
        ici = m.page(m.nu, "index.html")["url"]
        m.b("oublie", m.nu)
        assert [m.page(k, x) for k, x in ((m.vue, "  "), (m.nu, "index.html"), ("0" * 32, "index.html"))] == [{**rien, "error": "Il n'y a pas de page à montrer."}] * 3
        assert m.b("texte", m.nu, "c", "<p>") == {**rien, "error": "Il n'y a pas de page à montrer."} and dit(ici) == (404, "Cette page n'est plus là.")


def test_ce_que_donne_un_lieu(banc, tmp_path):
    """Ses fichiers, leur type, ni devinés ni gardés par le navigateur. Une page faite d'un texte n'a pas d'origine : elle lit ce que le
    programme emporte, un style, un script, une police ; elle montre une image du disque, et ne la lit pas."""
    with Monde(banc, tmp_path) as m:
        code, entetes, corps = lit(m.url(m.vue, "aide/index.html"))
        assert (code, corps) == (200, b"<h1>Aide</h1>")
        assert entetes == {"content-type": "text/html; charset=utf-8", "content-length": "13", "x-content-type-options": "nosniff", "cache-control": "no-store", "accept-ranges": "bytes",
                           "access-control-allow-origin": "*", "connection": "close"}
        ouverts = {}
        for lieu, noms in ((m.vue, ("aide/rond.svg", "notes/images/rond.svg")), (m.nu, ("aide/index.html", "notes/style.css", "notes/images/rond.svg", "notes/releve.json", "notes/police.woff2", "site/assets/app.js"))):
            for nom in noms:
                code, entetes, corps = lit(m.url(lieu, nom))
                assert (code, corps) == (200, (DE_LA_VUE if lieu == m.vue and nom in DE_LA_VUE else SUR_LE_DISQUE)[nom]), nom
                ouverts[(lieu == m.vue, nom)] = entetes.get("access-control-allow-origin")
        assert {k for k, v in ouverts.items() if v == "*"} == {(True, "aide/rond.svg"), (False, "notes/style.css"), (False, "notes/police.woff2"), (False, "site/assets/app.js")} and set(ouverts.values()) == {"*", None}
        assert [dit(m.url(m.nu, x)) for x in ("", "aide/", "notes/essai%20%C3%A9.html", "%69ndex.html")] == [(200, "l'accueil"), (200, "celle du disque"), (200, "essai"), (200, "l'accueil")]
        assert lit(m.url(m.nu, "notes/film.mp4"))[2] == FILM and dit(m.url(m.nu, "aide")) == (404, "« aide » est introuvable.")


def test_ce_qu_il_refuse(banc, tmp_path):
    """Rien au-dessus d'un lieu, ni par un chemin entier ; rien sans sa clé ; rien à qui le croit ailleurs ; rien ne s'y envoie. Ce qui
    n'est pas une requête n'a pas de réponse, et ne l'arrête pas."""
    with Monde(banc, tmp_path) as m:
        dehors = ["../voisin.html", "%2e%2e/voisin.html", "..%2Fvoisin.html", "notes/../../voisin.html", "notes/../index.html", "./index.html", "/etc/passwd", "%2Fetc/passwd", "notes//style.css", "index.html%00",
                  "%00", "absent.html", "index.html/", "notes"]
        for lieu in (m.nu, m.vue):
            for reste in dehors:
                assert dit(m.url(lieu, reste)) == (404, f"« {urllib.parse.unquote(reste)} » est introuvable."), reste
        assert dit(m.url("0" * 32, "index.html")) == (404, "Cette page n'est plus là.") == dit(m.url("", "index.html"))
        assert dit(m.hote + "/index.html") == (404, "« /index.html » est introuvable.") and dit(f"{m.hote}/~{m.nu}") == (404, f"« /~{m.nu} » est introuvable.")
        bonne = m.url(m.nu, "index.html")
        port = m.hote.rsplit(":", 1)[1]
        for hote in (f"localhost:{port}", f"127.0.0.1:{port}", "exemple.fr", "127.0.0.2"):
            assert dit(bonne, host=hote) == (403, "Hôte refusé."), hote
        for methode in ("POST", "PUT", "DELETE", "OPTIONS"):
            assert dit(bonne, methode=methode) == (405, "Un cadre web ne fait que lire ses fichiers : rien ne s'y envoie."), methode
        assert lit(bonne, "HEAD")[0] == 405
        for mal in (b"GET /\r\n\r\n", b"rien\r\n\r\n", b"\r\n\r\n", b"GET / HTTP/1.1\r\nX: " + b"x" * 40000, b"GET / HTT"):
            with socket.create_connection(("127.0.0.2", int(port)), timeout=20) as s:
                s.sendall(mal)
                s.shutdown(socket.SHUT_WR)
                try:
                    assert s.recv(100) == b"", mal[:20]
                except ConnectionResetError:
                    assert len(mal) > 40000
        assert dit(bonne) == (200, "l'accueil")


def test_une_page_faite_pour_la_racine_d_un_site(banc, tmp_path):
    """« /assets/app.js » : ce qu'une page nomme ainsi se cherche dans son dossier, puis dans ceux qui le contiennent, jamais au-dessus
    de son lieu. Le navigateur dit d'où il le demande."""
    with Monde(banc, tmp_path) as m:
        def vers(chemin, de):
            code, entetes, corps = lit(m.hote + chemin, **({"referer": de} if de else {}))
            assert (code, corps) == (302, b"") if code == 302 else (code == 404 and corps.decode() == f"« {urllib.parse.unquote(chemin)} » est introuvable.")
            return entetes.get("location")
        assert vers("/assets/app.js", m.url(m.nu, "site/index.html?x=/~1/a#y")) == f"/~{m.nu}/site/assets/app.js"
        assert vers("/m%C3%A9dias/a%20b.css", m.url(m.nu, "site/pages/a/b.html")) == f"/~{m.nu}/site/m%C3%A9dias/a%20b.css"
        assert vers("/logo.svg", m.url(m.nu, "site/pages/a/b.html")) == f"/~{m.nu}/site/logo.svg" and vers("/racine.css", m.url(m.nu, "site/pages/a/b.html")) == f"/~{m.nu}/racine.css"
        assert vers("/style.css", m.url(m.vue, "aide/index.html")) == f"/~{m.vue}/aide/style.css" and vers("/", m.url(m.nu, "site/index.html")) == f"/~{m.nu}/site/"
        assert vers("/style.css", m.b("texte", m.vue, "c", "<p>")["url"]) is None and vers("/aide/style.css", m.b("texte", m.vue, "c", "<p>")["url"]) == f"/~{m.vue}/aide/style.css"
        perdus = [("/voisin.css", m.url(m.nu, "site/index.html")), ("/assets/app.js", None), ("/assets/app.js", m.url("0" * 32, "site/index.html")), ("/assets/app.js", m.url(m.nu, "site/index.html").replace("127.0.0.2", "127.0.0.1")),
                  ("/assets/app.js", m.hote + "/"), ("/../voisin.css", m.url(m.nu, "site/index.html"))]
        assert [vers(*x) for x in perdus] == [None] * len(perdus)
        assert dit(m.hote + f"/~{m.nu}/site/assets/app.js") == (200, "app()")


def test_un_film_par_morceaux(banc, tmp_path):
    """Un lecteur demande les octets qu'il veut, et reprend où il est ; ceux d'après la fin n'existent pas. Ce qu'on ne comprend pas
    donne le fichier entier."""
    with Monde(banc, tmp_path) as m:
        for url, octets in ((m.url(m.nu, "notes/film.mp4"), FILM), (m.url(m.vue, "aide/film.mp4"), FILM[:5000])):
            n = len(octets)
            for demande, a, b in (("0-99", 0, 100), ("100-", 100, n), ("4990-", 4990, n), ("-50", n - 50, n), (f"-{n + 9}", 0, n), ("0-", 0, n), (f"10-{n + 500}", 10, n), (f"{n - 1}-{n - 1}", n - 1, n), (" 7 - 8 ", 7, 9)):
                code, entetes, corps = lit(url, range=f"bytes={demande}")
                assert (code, entetes.get("content-range"), entetes["content-length"]) == (206, f"bytes {a}-{b - 1}/{n}", str(b - a)) and corps == octets[a:b], demande
                assert entetes["content-type"] == "video/mp4" and entetes["accept-ranges"] == "bytes"
            for demande in (f"bytes={n}-", f"bytes={n}-{n + 5}", "bytes=-0"):
                code, entetes, corps = lit(url, range=demande)
                assert (code, entetes.get("content-range"), corps) == (416, f"bytes */{n}", b"Ce fichier n'a pas ces octets."), demande
            for demande in ("bytes=5-2", "bytes=0-1,5-6", "octets=0-1", "bytes=a-b", "bytes=-", "bytes=7", "bytes=0-99999999999999999999"):
                code, entetes, corps = lit(url, range=demande)
                assert code == 200 and corps == octets and "content-range" not in entetes, demande


def test_la_fin_d_une_longue_page(banc, tmp_path):
    """Un long fichier, un long texte du diagramme : le navigateur les lit en entier avant que le programme ferme la liaison."""
    with Monde(banc, tmp_path, "127.0.0.1") as m:
        port = int(m.hote.rsplit(":", 1)[1])
        for longue in (f"/~{m.nu}/notes/film.mp4", m.b("texte", m.vue, "c", "<p>" + "a" * 100_000)["url"][len(m.hote):]):
            verifie_la_fermeture(port, longue, f"/~{m.nu}/index.html")


def test_les_textes_du_diagramme(banc, tmp_path):
    """Un texte est gardé pour son cadre, à la place du précédent : une adresse neuve à chaque fois qu'il change, la même sinon. Un lieu
    en garde soixante-quatre : un cadre qu'on redessine prend un autre nom, et le plus ancien s'en va."""
    with Monde(banc, tmp_path) as m:
        def texte(cadre, html, lieu=m.vue):
            lu = m.b("texte", lieu, cadre, html)
            assert (lu["stamp"], lu["error"]) == ("", "")
            return lu["url"]
        un = texte("c1", "<p>été</p>")
        assert un == m.url(m.vue, "?cadre=c1&n=1") and texte("c1", "<p>été</p>") == un
        code, entetes, corps = lit(un)
        assert (code, corps.decode(), entetes["content-type"], entetes["x-content-type-options"], entetes["cache-control"]) == (200, "<p>été</p>", "text/html; charset=utf-8", "nosniff", "no-store")
        assert "access-control-allow-origin" not in entetes
        deux, autre = texte("c1", "<p>deux</p>"), texte("c2", "<p>autre</p>")
        assert (deux, autre) == (m.url(m.vue, "?cadre=c1&n=2"), m.url(m.vue, "?cadre=c2&n=3")) and dit(un) == dit(deux) == (200, "<p>deux</p>") and dit(autre) == (200, "<p>autre</p>")
        assert texte("a/é&b", "x") == m.url(m.vue, "?cadre=a____b&n=4") and texte("n" * 100, "x") == m.url(m.vue, f"?cadre={'n' * 64}&n=5")
        assert dit(m.url(m.nu, "?cadre=c1&n=2")) == (200, "") and texte("c1", "chez l'autre", m.nu) == m.url(m.nu, "?cadre=c1&n=6") and dit(deux) == (200, "<p>deux</p>")
        # ce qu'il nomme se cherche dans son lieu
        assert dit(urllib.parse.urljoin(deux, "aide/style.css")) == (200, "h1 {}")
        texte("c1", "<p>trois</p>")                                                          # le voilà le plus récent
        for k in range(60):
            texte(f"x{k}", "x")
        assert dit(autre) == (200, "<p>autre</p>")                                           # soixante-quatre : tous y sont
        texte("x60", "x")
        assert dit(autre) == (200, "") and dit(deux) == (200, "<p>trois</p>") == dit(un)     # le plus ancien est parti
        texte("x60", "y")                                                                    # celui d'un cadre qui en a un n'ôte rien
        assert dit(m.url(m.vue, "?cadre=a____b&n=4")) == (200, "x")


def test_un_fichier_qui_change(banc, tmp_path):
    """Ce que rend un fichier change avec sa taille, ou sa date ; et il n'y est plus."""
    with Monde(banc, tmp_path) as m:
        page = m.dossier / "notes" / "neuve.html"
        assert m.page(m.vue, "notes/neuve.html")["error"]
        vues = []
        for octets, date in ((b"un", 1000), (b"deux", 1000), (b"DEUX", 1000), (b"DEUX", 1001)):
            page.write_bytes(octets)
            os.utime(page, (date, date))
            lu = m.page(m.vue, "notes/neuve.html")
            vues.append(lu["stamp"])
            assert lit(lu["url"])[2] == octets
        assert vues[0] != vues[1] == vues[2] != vues[3] and "" not in vues
        page.unlink()
        assert m.page(m.vue, "notes/neuve.html")["error"] and dit(lu["url"])[0] == 404


def test_un_fichier_interdit(banc):
    """Il est là, et ne se lit pas : on le dit. L'administrateur lit tout : le banc est alors joué par « nobody »."""
    quelqu_un = {"user": 65534, "group": 65534} if os.geteuid() == 0 else {}
    with tempfile.TemporaryDirectory() as racine:
        os.chmod(racine, 0o755)
        exe = shutil.copy(banc, racine)
        with Monde(exe, pathlib.Path(racine), **quelqu_un) as m:
            url = m.page(m.nu, "index.html")["url"]
            assert dit(url) == (200, "l'accueil")
            os.chmod(m.dossier / "index.html", 0)
            assert dit(url) == (403, "Ce fichier ne se lit pas.")


def test_bien_des_connexions(banc, tmp_path):
    """Un navigateur en ouvre d'avance, où rien ne vient. Soixante-quatre à la fois ; la suivante l'apprend, et il y a de nouveau de la
    place quand elles se ferment."""
    with Monde(banc, tmp_path) as m:
        port = int(m.hote.rsplit(":", 1)[1])
        ouvertes = [socket.create_connection(("127.0.0.2", port), timeout=20) for _ in range(64)]
        try:
            assert dit(m.url(m.nu, "index.html")) == (503, "Trop de demandes à la fois.")
        finally:
            for s in ouvertes:
                s.close()
        fin = time.monotonic() + 10
        while dit(m.url(m.nu, "index.html")) != (200, "l'accueil"):
            assert time.monotonic() < fin
            time.sleep(0.05)


def test_il_s_arrete_vite(banc, tmp_path):
    """Des connexions où rien ne vient, une autre qui ne lit plus ce qu'elle a demandé : il ne les attend pas."""
    with Monde(banc, tmp_path) as m:
        port = int(m.hote.rsplit(":", 1)[1])
        (m.dossier / "gros.bin").write_bytes(bytes(40_000_000))
        vides = [socket.create_connection(("127.0.0.2", port), timeout=20) for _ in range(5)]
        lente = socket.create_connection(("127.0.0.2", port), timeout=20)
        lente.sendall(f"GET /~{m.nu}/gros.bin HTTP/1.1\r\nHost: 127.0.0.2:{port}\r\n\r\n".encode())
        assert lente.recv(12) == b"HTTP/1.1 200"
        assert dit(m.url(m.nu, "index.html")) == (200, "l'accueil")                          # le reste est servi pendant ce temps
        assert m.b("ferme") < 1000
        for s in (*vides, lente):
            s.close()


def test_l_adresse(banc):
    """127.0.0.2 : pour un navigateur, une autre machine. Là où elle ne s'ouvre pas, 127.0.0.1, à un autre port."""
    with Banc(banc) as b:
        assert b("ouvre", "192.0.2.7") is True
        assert re.fullmatch(r"http://127\.0\.0\.1:\d+/~[0-9a-f]{32}/\?cadre=c&n=1", b("texte", b("lieu", 0, ""), "c", "x")["url"])


def test_tout_a_la_fois(banc, tmp_path):
    """Une page demande d'un coup tous ses fichiers, pendant que le diagramme écrit des textes et nomme d'autres pages."""
    with Monde(banc, tmp_path) as m:
        lus, attendus = [], []

        def demande(k):
            for tour in range(25):
                nom = sorted(SUR_LE_DISQUE)[(k + tour) % len(SUR_LE_DISQUE)]
                attendus.append((200, SUR_LE_DISQUE[nom]))
                code, _, corps = lit(m.url(m.nu, urllib.parse.quote(nom.encode("latin-1") if "\xc3" in nom else nom)))
                lus.append((code, corps))
        fils = [threading.Thread(target=demande, args=(k,)) for k in range(8)]
        for f in fils:
            f.start()
        k = 0
        while any(f.is_alive() for f in fils):
            url = m.b("texte", m.vue, f"c{k % 5}", f"<p>{k}</p>")["url"]
            assert dit(url) == (200, f"<p>{k}</p>") and m.page(m.vue, "../voisin.html")["stamp"]
            k += 1
        assert k > 3 and len(lus) == 200 and sorted(lus) == sorted(attendus)


def test_les_noms_que_windows_lit_autrement(banc, tmp_path):
    """Un lecteur, le flux d'un fichier, un autre séparateur ; un point ou une espace qui finit un nom, que Windows lit sans : il y
    trouverait autre chose que ce qu'on nomme, ou plus haut. Ces noms-là existent ici, et se donnent ; la branche de Windows, jouée
    telle quelle, les refuse."""
    with open(CADRES, encoding="utf-8") as f:
        source = f.read()
    assert source.count("#if defined(_WIN32)") == 1
    (tmp_path / "frame_transport.cpp").write_text(source.replace("#if defined(_WIN32)", "#if 1"), encoding="utf-8")
    comme_windows = compile_(tmp_path, "comme_windows", "-O0", cadres=str(tmp_path / "frame_transport.cpp"))
    noms = ["C:/x", "index.html::$DATA", "aide\\index.html", "index.html.", "aide./index.html", "aide /index.html", "index.html ", ".. /x"]
    for exe, attendu in ((banc, 200), (comme_windows, 404)):
        racine = tmp_path / str(attendu)
        pose(racine / "Projet", {n: b"x" for n in noms})
        with Monde(exe, racine) as m:
            assert {n: dit(m.url(m.nu, urllib.parse.quote(n)))[0] for n in noms} == dict.fromkeys(noms, attendu)
            assert dit(m.url(m.nu, "aide/")) == (200, "celle du disque") and dit(m.url(m.nu, "notes/essai%20%C3%A9.html")) == (200, "essai")


# --- les essais voient les fautes ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def objets(tmp_path_factory):
    """Le banc et les liaisons : compilés une fois."""
    d = tmp_path_factory.mktemp("objets_du_banc")
    r = subprocess.run(["g++", "-std=c++17", "-I", RESOURCES, "-c", *SOURCES, "-pthread"], cwd=d, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:4000]
    return [str(d / (os.path.basename(s)[:-4] + ".o")) for s in SOURCES]


FAUTES = [
    ("    if (said.find('\\n') != std::string::npos) return Kind::Html;\n", "", test_ce_que_dit_un_texte),
    ("        if (isLetter(said[k + 1]) || said[k + 1] == '!' || said[k + 1] == '/') return Kind::Html;", "        if (isLetter(said[k + 1]) || said[k + 1] == '/') return Kind::Html;", test_ce_que_dit_un_texte),
    ("if (said.size() >= 2 && said.front() == '\"' && said.back() == '\"') said =", "if (false) said =", test_ce_que_dit_un_texte),
    ("            if (at == from || at - from > 3) return false;", "            if (at == from) return false;", test_ce_que_dit_un_texte),
    ("        if (at == from) return false;\n    }\n", "    }\n", test_ce_que_dit_un_texte),
    ("    return at == text.size() || text[at] == '/' || text[at] == '?' || text[at] == '#';", "    return true;", test_ce_que_dit_un_texte),
    ("next == '>' || next == '/' || next == ' '", "next == '>' || next == ' '", test_un_morceau_de_html_mis_en_page),
    ("            if (c != '<' && c != '>' && c != '{' && c != '}' && c != ';') out += c;", "            out += c;", test_un_morceau_de_html_mis_en_page),
    ("(tagged ? \"\" : \" white-space: pre-wrap;\")", "\"\"", test_un_morceau_de_html_mis_en_page),
    ("    const std::string low = lower(name);\n", "    const std::string low = name;\n", test_le_type_d_un_fichier),
    ("cut = wanted.find_last_of(\"#?\", cut - 1))", "cut = std::string::npos)", test_la_page_que_nomme_un_chemin),
    ("            wanted = decoded(wanted.substr(7));", "            wanted = wanted.substr(7);", test_la_page_que_nomme_un_chemin),
    ("        std::replace(name.begin(), name.end(), '\\\\', '/');\n", "", test_la_page_que_nomme_un_chemin),
    ("        if (fs::is_directory(p, ec)) p /= \"index.html\";\n", "", test_la_page_que_nomme_un_chemin),
    ("            for (const auto& known : places_)\n                if (!known.second->files && known.second->folder == folder) return known.first;\n", "", test_la_page_que_nomme_un_chemin),
    ("        const bool under = !at.folder.empty() && !inside.empty() && *inside.begin() != \"..\";", "        const bool under = false;", test_la_page_que_nomme_un_chemin),
    ("{ return encoded(s, \"-._~/#?&=%+:;,@!$'()*\"); }", "{ return s; }", test_la_page_que_nomme_un_chemin),
    ("            const bool own = fs::u8path(wanted).is_relative();", "            const bool own = true;", test_une_page_qui_n_y_est_pas),
    ("        places_.erase(key);\n", "", test_une_page_qui_n_y_est_pas),
    ("        if (found.carried || part) more +=", "        if (found.carried) more +=", test_ce_que_donne_un_lieu),
    ("        if (found.carried || part) more +=", "        more +=", test_ce_que_donne_un_lieu),
    ("X-Content-Type-Options: nosniff\\r\\n", "", test_ce_que_donne_un_lieu),
    ("Cache-Control: no-store\\r\\n", "", test_ce_que_donne_un_lieu),
    ("    if (name.empty() || name.find('\\0') != std::string::npos) return false;\n", "", test_ce_qu_il_refuse),
    ("        if (part == \".\" || part == \"..\" || ", "        if (part == \".\" || ", test_ce_qu_il_refuse),
    ("part == \"..\" || (part.empty() && end != name.size())) return false;", "part == \"..\") return false;", test_ce_qu_il_refuse),
    ("        if (lower(req.headers[\"host\"]) != host_) {", "        if (false) {", test_ce_qu_il_refuse),
    ("        if (req.method != \"GET\") {", "        if (false) {", test_ce_qu_il_refuse),
    ("said != req.headers.end() && begins(said->second, own + \"/\") && split(", "said != req.headers.end() && split(", test_une_page_faite_pour_la_racine_d_un_site),
    ("                    if (dir.empty()) break;\n", "                    break;\n", test_une_page_faite_pour_la_racine_d_un_site),
    ("    if (to < at) return 0;\n", "", test_un_film_par_morceaux),
    ("    if (at >= size) return -1;\n", "", test_un_film_par_morceaux),
    ("            if (in && from > 0) in.seekg(static_cast<std::streamoff>(from));\n", "", test_un_film_par_morceaux),
    ("        if (wanted == 0 || size == 0) return -1;\n", "", test_un_film_par_morceaux),
    ("        if (kept.version == 0 || kept.html != html) {", "        if (true) {", test_les_textes_du_diagramme),
    ("return a.second.version < b.second.version;", "return a.second.version > b.second.version;", test_les_textes_du_diagramme),
    ("        if (at->texts.count(name) == 0 && at->texts.size() >= kMaxTexts) {", "        if (at->texts.size() >= kMaxTexts) {", test_les_textes_du_diagramme),
    ("name += isLetter(c) || isDigit(c) || c == '-' || c == '_' ? c : '_';", "name += c;", test_les_textes_du_diagramme),
    ("    return std::to_string(size) + \"-\" + (ec", "    return std::string() + (ec", test_un_fichier_qui_change),
    ("(ec ? std::string(\"0\") : std::to_string(at.time_since_epoch().count()))", "(ec ? \"0\" : \"1\")", test_un_fichier_qui_change),
    ("                if (workers_.size() >= kMaxWorkers) {", "                if (false) {", test_bien_des_connexions),
    ("            if (stopping_ || Clock::now() >= until", "            if (Clock::now() >= until", test_il_s_arrete_vite),
    ("finish(stream, head.size() + count);", "stream.finish();", test_la_fin_d_une_longue_page),
    ("finish(stream, whole.size());", "stream.finish();", test_la_fin_d_une_longue_page),
    ("            host = \"127.0.0.1\";\n", "", test_l_adresse),
]


@pytest.mark.parametrize("ancien,nouveau,essai", FAUTES)
def test_une_faute_se_voit(objets, tmp_path, ancien, nouveau, essai):
    with open(CADRES, encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancien) == 1, ancien
    (tmp_path / "frame_transport.cpp").write_text(source.replace(ancien, nouveau), encoding="utf-8")
    exe = str(tmp_path / "banc")
    r = subprocess.run(["g++", "-std=c++17", "-I", RESOURCES, "-o", exe, str(tmp_path / "frame_transport.cpp"), *objets, "-pthread"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    (tmp_path / "ici").mkdir()
    with pytest.raises(AssertionError):
        essai(exe, *([tmp_path / "ici"] if "tmp_path" in essai.__code__.co_varnames[:2] else []))


@pytest.mark.parametrize("quoi", ["asan", "tsan"])
def test_sans_faute_de_memoire(tmp_path, quoi):
    """Les mêmes demandes, sous ASan et UBSan, puis sous TSan : chaque connexion a son fil."""
    exe = compile_(tmp_path, "banc_" + quoi, *(ASAN if quoi == "asan" else ("-O1", "-g", "-fsanitize=thread")))
    for k, essai in enumerate((test_la_page_que_nomme_un_chemin, test_ce_qu_il_refuse, test_une_page_faite_pour_la_racine_d_un_site, test_un_film_par_morceaux, test_les_textes_du_diagramme,
                               test_bien_des_connexions, test_il_s_arrete_vite, test_tout_a_la_fois)):
        (tmp_path / str(k)).mkdir()
        essai(exe, tmp_path / str(k))
