"""Le serveur HTTP des programmes générés (0.36), au plus près : fl_serve.h seul, sans Filaire autour.

Un petit programme (tests/banc_serveur.cpp) sert sur l'interface locale ; les tests l'interrogent comme le
feraient un navigateur ou un autre programme, par http.client, et par des sockets nues pour ce qu'un client
poli n'envoie pas : des requêtes mal faites, coupées en deux, à la file, ou qui cherchent à sortir du dossier
servi.

    python3 -m pytest tests/test_web_serveur.py
"""
import http.client
import json
import os
import re
import socket
import subprocess
import threading
import time

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
SOURCES = [os.path.join(HERE, "banc_serveur.cpp"), os.path.join(RESOURCES, "link_transport.cpp")]

posix = pytest.mark.skipif(os.name == "nt", reason="le banc se compile et se lance comme sous Linux")
pytestmark = posix


def compile_(dossier, nom, *flags, compiler="g++"):
    exe = str(dossier / nom)
    r = subprocess.run([compiler, "-std=c++17", "-O1", "-g", *flags, "-pthread", "-I", RESOURCES, "-o", exe, *SOURCES], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:6000]
    return exe


def motif(n):
    return bytes(i % 251 for i in range(n))


class Banc:
    """Le programme qui sert, lancé ; son port ; ce qu'il a écrit, une fois arrêté."""

    def __init__(self, exe, dossier):
        self.site = dossier / "site"
        (self.site / "sous").mkdir(parents=True)
        (self.site / "index.html").write_text("<html><body>Accueil du banc</body></html>", encoding="utf-8")
        (self.site / "style.css").write_text("body { color: teal }", encoding="utf-8")
        (self.site / "sous" / "page.html").write_text("<p>été</p>", encoding="utf-8")
        (self.site / "données é.json").write_text('{"ok": true}', encoding="utf-8")
        (self.site / ".cache").write_text("caché", encoding="utf-8")
        (dossier / "secret.txt").write_text("ne doit pas sortir", encoding="utf-8")
        self.image = dossier / "courbe.png"
        self.image.write_bytes(b"\x89PNG\r\n\x1a\n" + motif(5000))
        self.p = subprocess.Popen([exe, str(self.site), str(self.image)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
        ligne = self.p.stdout.readline()
        assert ligne.startswith("port "), ligne
        self.port = int(ligne.split()[1])
        assert self.p.stdout.readline() == "serveur HTTP ouvert (le port %d)\n" % self.port
        self.sortie = None

    def demande(self, methode, chemin, corps=None, entetes=None, delai=10):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=delai)
        try:
            c.request(methode, chemin, body=corps, headers=entetes or {})
            r = c.getresponse()
            return r.status, r.reason, dict((k.lower(), v) for k, v in r.getheaders()), r.read(), r
        finally:
            c.close()

    def brut(self, octets, delai=5.0, attendre_fin=True):
        """Envoie ces octets tels quels, et rend tout ce que le serveur répond jusqu'à ce qu'il ferme (ou que le délai passe)."""
        s = socket.create_connection(("127.0.0.1", self.port), timeout=delai)
        try:
            s.sendall(octets)
            recu = b""
            while True:
                try:
                    morceau = s.recv(65536)
                except socket.timeout:
                    assert not attendre_fin, ("le serveur n'a pas fermé", recu[:300])
                    break
                if not morceau:
                    break
                recu += morceau
            return recu
        finally:
            s.close()

    def arrete(self):
        if self.sortie is None:
            try:
                self.demande("GET", "/arret")
            except OSError:
                pass
            try:
                out, err = self.p.communicate(timeout=20)
            except subprocess.TimeoutExpired:
                self.p.kill()
                out, err = self.p.communicate()
            self.sortie = (self.p.returncode, out, err)
        return self.sortie


@pytest.fixture(scope="module")
def exe(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_serveur"), "banc", *WARNINGS)


@pytest.fixture()
def banc(exe, tmp_path):
    b = Banc(exe, tmp_path)
    yield b
    code, out, err = b.arrete()
    assert code == 0 and err == "" and "faute" not in out, (code, out[-2000:], err[-2000:])


def test_repondre(banc):
    """Une réponse : son statut, ce que toute réponse dit, le type deviné d'après le corps, ou donné."""
    statut, raison, entetes, corps, _ = banc.demande("GET", "/bonjour")
    assert (statut, raison) == (200, "OK") and corps.decode("utf-8") == "bonjour, été comme hiver"
    assert entetes["content-type"] == "text/plain; charset=utf-8" and entetes["content-length"] == str(len(corps))
    assert entetes["server"] == "Filaire" and entetes["connection"] == "keep-alive" and entetes["cache-control"] == "no-cache"
    assert re.fullmatch(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun), \d\d (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) 20\d\d \d\d:\d\d:\d\d GMT", entetes["date"])
    # La date est celle de maintenant, à l'heure universelle.
    assert abs(time.mktime(time.strptime(entetes["date"], "%a, %d %b %Y %H:%M:%S GMT")) - time.mktime(time.gmtime())) < 5
    assert banc.demande("GET", "/page")[2]["content-type"] == "text/html; charset=utf-8"
    statut, _, entetes, corps, _ = banc.demande("GET", "/json")
    assert entetes["content-type"] == "application/json" and json.loads(corps) == {"tension": 12.4, "unite": "V"}
    # Des en-têtes ajoutés à la réponse : l'un remplace son homonyme, Set-Cookie se répète, une valeur vide retire.
    statut, raison, entetes, corps, r = banc.demande("POST", "/cree")
    assert (statut, raison) == (201, "Created") and corps.decode("utf-8") == "créé" and entetes["location"] == "/mesures/42"
    assert r.msg.get_all("X-Banc") == ["deux"] and r.msg.get_all("Set-Cookie") == ["a=1", "b=2"] and "x-retire" not in entetes
    # Un type donné par un en-tête l'emporte sur celui du bloc ; un statut sans corps n'en envoie pas.
    assert banc.demande("GET", "/type")[2]["content-type"] == "text/csv; charset=utf-8"
    statut, raison, entetes, corps, _ = banc.demande("GET", "/vide")
    assert (statut, raison, corps) == (204, "No Content", b"") and "content-type" not in entetes
    # Les statuts : leur nom, ou à défaut leur numéro ; un statut impossible est une erreur du diagramme.
    assert banc.demande("GET", "/statut?code=503")[:2] == (503, "Service Unavailable")
    assert banc.demande("GET", "/statut?code=299")[:2] == (299, "Statut 299")
    assert banc.demande("GET", "/statut?code=99")[0] == 404   # l'erreur levée, la requête reste sans réponse : 404
    assert "erreur -4 : statut 99 : un statut HTTP va de 100 à 599" in banc.arrete()[1]


def test_lire_la_requete(banc):
    """Ce que le client demande : la méthode, l'adresse, les paramètres de l'adresse et du formulaire, les en-têtes, le corps."""
    statut, _, _, corps, _ = banc.demande("POST", "/echo?voie=A&x=1&vide=", corps="nom=Jean+Dupont&ville=%C3%89vry",
                                           entetes={"Content-Type": "application/x-www-form-urlencoded", "X-Essai": "  valeur donnée  "})
    recu = json.loads(corps)
    assert statut == 200 and recu["methode"] == "POST" and recu["cible"] == "/echo?voie=A&x=1&vide=" and recu["chemin"] == "/echo"
    assert recu["voie"] == "A" and recu["voie_presente"] is True and recu["nom"] == "Jean Dupont"
    # (http.client écrit les en-têtes en Latin-1 : le serveur en fait de l'UTF-8, comme tout texte du diagramme.)
    assert recu["essai"] == "valeur donnée" and recu["essai_present"] is True and recu["client_local"] is True
    assert recu["hote"] == "127.0.0.1:%d" % banc.port and recu["type"] == "application/x-www-form-urlencoded" and recu["taille"] == 31
    # Sans paramètre ni en-tête : la valeur de repli, et « absent ».
    recu = json.loads(banc.demande("GET", "/echo")[3])
    assert recu["methode"] == "GET" and recu["voie"] == "(aucune)" and recu["voie_presente"] is False and recu["essai_present"] is False and recu["taille"] == 0
    # Un chemin encodé est décodé ; le corps en JSON n'est pas un formulaire.
    recu = json.loads(banc.demande("PUT", "/ech%6F?voie=%C3%A9t%C3%A9+chaud", corps='{"nom": "x"}', entetes={"Content-Type": "application/json"})[3])
    assert recu["methode"] == "PUT" and recu["chemin"] == "/echo" and recu["voie"] == "été chaud" and recu["nom"] == "(aucun)" and recu["corps"] == '{"nom": "x"}'
    # Un paramètre encodé en Latin-1 par un vieux client devient de l'UTF-8 lui aussi.
    assert json.loads(banc.demande("GET", "/echo?voie=%E9t%E9")[3])["voie"] == "été"
    # Un gros corps, entier (des octets quelconques : l'écho de son début n'est pas du texte).
    recu = json.loads(banc.demande("POST", "/echo", corps=motif(3000000))[3].decode("utf-8", "replace"))
    assert recu["taille"] == 3000000


def test_fichiers_et_dossier(banc):
    """Un fichier pour réponse ; un dossier servi, dont rien ne sort."""
    statut, _, entetes, corps, _ = banc.demande("GET", "/fichier")
    assert statut == 200 and entetes["content-type"] == "image/png" and corps == banc.image.read_bytes()
    statut, _, entetes, corps, _ = banc.demande("HEAD", "/fichier")
    assert statut == 200 and corps == b"" and entetes["content-length"] == str(banc.image.stat().st_size)
    assert banc.demande("GET", "/absent")[0] == 404
    for chemin, type_, texte in (("/", "text/html; charset=utf-8", "<html><body>Accueil du banc</body></html>"), ("/index.html", "text/html; charset=utf-8", None),
                                 ("/style.css", "text/css; charset=utf-8", "body { color: teal }"), ("/sous/page.html", "text/html; charset=utf-8", "<p>été</p>"),
                                 ("/donn%C3%A9es%20%C3%A9.json", "application/json", '{"ok": true}'), ("//sous///page.html", "text/html; charset=utf-8", "<p>été</p>")):
        statut, _, entetes, corps, _ = banc.demande("GET", chemin)
        assert statut == 200 and entetes["content-type"] == type_ and (texte is None or corps.decode("utf-8") == texte), chemin
    assert banc.demande("GET", "/sous/")[0] == 404          # un dossier sans index.html
    assert banc.demande("GET", "/rien.html")[0] == 404
    statut, _, entetes, _, _ = banc.demande("POST", "/index.html", corps="x")
    assert statut == 405 and entetes["allow"] == "GET, HEAD"
    # Sortir du dossier, lire un fichier caché, ouvrir un périphérique : rien de tout cela.
    for chemin in ("/../secret.txt", "/%2e%2e/secret.txt", "/sous/../../secret.txt", "/sous/..%2f..%2fsecret.txt", "/..%5csecret.txt", "/.cache", "/sous/.",
                   "/nul", "/NUL.txt", "/com1", "/index.html.", "/index.html%20", "/a:b", "/C:/Windows/win.ini", "/sous%00/page.html"):
        reponse = banc.brut(("GET %s HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n" % chemin).encode("ascii"))
        assert reponse.startswith(b"HTTP/1.1 404 ") or reponse.startswith(b"HTTP/1.1 400 "), (chemin, reponse[:200])
        assert b"ne doit pas sortir" not in reponse and "caché".encode("utf-8") not in reponse


def test_une_requete_une_reponse(banc):
    """Une requête que le diagramme laisse sans réponse reçoit « 404 » ; lui répondre deux fois est une erreur."""
    statut, raison, _, corps, _ = banc.demande("GET", "/oubli")
    assert (statut, raison) == (404, "Not Found") and corps.decode("utf-8") == "Rien à cette adresse.\n"
    assert banc.demande("GET", "/deux")[3] == b"une"
    assert banc.demande("GET", "/bonjour")[0] == 200   # le serveur sert toujours
    code, out, _ = banc.arrete()
    assert "erreur -11 : cette requête (GET /deux) a déjà reçu sa réponse : une requête, une réponse" in out
    # Arrêté : attendre une requête, ou répondre à une requête jamais reçue, sont des erreurs.
    assert "serveur HTTP arrêté (le port %d)" % banc.port in out
    assert "erreur -11 : serveur HTTP (le port %d) : arrêté" % banc.port in out
    assert "erreur -11 : requête jamais reçue : câblez la sortie « requête » de « Attendre une requête »" in out
    assert out.rstrip().endswith("fin")


def test_connexions(banc):
    """Une connexion sert à plusieurs requêtes ; un client peut demander qu'elle se ferme, ou parler HTTP/1.0."""
    c = http.client.HTTPConnection("127.0.0.1", banc.port, timeout=10)
    for k in range(5):
        c.request("GET", "/echo?voie=%d" % k)
        r = c.getresponse()
        assert json.loads(r.read())["voie"] == str(k) and r.getheader("Connection") == "keep-alive"
    c.close()
    reponse = banc.brut(b"GET /bonjour HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
    assert reponse.startswith(b"HTTP/1.1 200 OK\r\n") and b"Connection: close\r\n" in reponse and reponse.endswith("été comme hiver".encode("utf-8"))
    reponse = banc.brut(b"GET /bonjour HTTP/1.0\r\n\r\n")
    assert reponse.startswith(b"HTTP/1.1 200 OK\r\n") and b"Connection: close\r\n" in reponse
    # Deux requêtes à la file sur la même connexion : deux réponses, dans l'ordre.
    reponse = banc.brut(b"GET /echo?voie=un HTTP/1.1\r\nHost: x\r\n\r\nGET /echo?voie=deux HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
    assert reponse.count(b"HTTP/1.1 200 OK") == 2 and reponse.index(b'"voie": "un"') < reponse.index(b'"voie": "deux"')
    # Une requête qui arrive en plusieurs fois, octet par octet au début.
    s = socket.create_connection(("127.0.0.1", banc.port), timeout=5)
    for octet in b"POST /echo?voie=morcel":
        s.sendall(bytes([octet]))
    time.sleep(0.05)
    s.sendall(b"ee HTTP/1.1\r\nHost: x\r\nContent-Length: 10\r\nConnection: close\r\n\r\n01234")
    time.sleep(0.1)
    s.sendall(b"56789")
    reponse = b""
    while True:
        morceau = s.recv(65536)
        if not morceau:
            break
        reponse += morceau
    s.close()
    assert b'"voie": "morcelee"' in reponse and b'"taille": 10' in reponse and b'"corps": "0123456789"' in reponse
    # Des fins de ligne nues (une requête tapée à la main), et des lignes vides avant la requête.
    reponse = banc.brut(b"\r\n\nGET /bonjour HTTP/1.1\nHost: x\nConnection: close\n\n")
    assert reponse.startswith(b"HTTP/1.1 200 OK\r\n")


def test_corps_par_morceaux(banc):
    """Un corps envoyé par morceaux (chunked), et un client qui attend la permission d'envoyer (100-continue)."""
    morceaux = b"".join(b"%x\r\n%s\r\n" % (len(m), m) for m in (b"un ", b"deux ", b"trois" * 1000)) + b"0\r\n\r\n"
    reponse = banc.brut(b"POST /echo HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n" + morceaux)
    assert b'"taille": 5008' in reponse and b'"corps": "un deux troistrois' in reponse
    # Avec des en-têtes de fin, et une extension de morceau.
    reponse = banc.brut(b"POST /echo HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n5;x=1\r\nabcde\r\n0\r\nX-Fin: oui\r\n\r\n")
    assert b'"taille": 5' in reponse and b'"corps": "abcde"' in reponse
    s = socket.create_connection(("127.0.0.1", banc.port), timeout=5)
    s.sendall(b"POST /echo HTTP/1.1\r\nHost: x\r\nContent-Length: 6\r\nExpect: 100-continue\r\nConnection: close\r\n\r\n")
    assert s.recv(100) == b"HTTP/1.1 100 Continue\r\n\r\n"
    s.sendall(b"permis")
    reponse = b""
    while True:
        morceau = s.recv(65536)
        if not morceau:
            break
        reponse += morceau
    s.close()
    assert reponse.startswith(b"HTTP/1.1 200 OK") and b'"corps": "permis"' in reponse and reponse.count(b"100 Continue") == 0


def test_requetes_mal_faites(banc):
    """Ce qu'un client poli n'envoie pas : chaque refus dit pourquoi, ferme la connexion, et le serveur sert toujours."""
    cas = [
        (b"n'importe quoi\r\n\r\n", b"400 Bad Request", "Ligne de requête incomplète"),
        (b"GET /bonjour\r\n\r\n", b"400 Bad Request", "Ligne de requête incomplète"),
        (b"GET /bonjour HTTP/2.0\r\n\r\n", b"505 ", "Ce serveur parle HTTP/1.1."),
        (b"GET /bonjour FTP/1.0\r\n\r\n", b"400 Bad Request", "Ce serveur parle HTTP/1.1."),
        (b"G(T /bonjour HTTP/1.1\r\n\r\n", b"400 Bad Request", "Méthode illisible."),
        (b"GET /a%zz HTTP/1.1\r\nHost: x\r\n\r\n", b"400 Bad Request", "Adresse mal encodée."),
        (b"GET /bonjour HTTP/1.1\r\nsans deux-points\r\n\r\n", b"400 Bad Request", "En-tête illisible."),
        (b"GET /bonjour HTTP/1.1\r\nHost: x\r\n suite pliee\r\n\r\n", b"400 Bad Request", "En-tête illisible."),
        (b"GET /bonjour HTTP/1.1\r\nNom avec espace: x\r\n\r\n", b"400 Bad Request", "Nom d'en-tête illisible."),
        (b"POST /echo HTTP/1.1\r\nContent-Length: dix\r\n\r\n", b"400 Bad Request", "Taille du corps illisible."),
        (b"POST /echo HTTP/1.1\r\nContent-Length: 3\r\nContent-Length: 4\r\n\r\nabcd", b"400 Bad Request", "Deux tailles différentes"),
        (b"POST /echo HTTP/1.1\r\nContent-Length: 3\r\nTransfer-Encoding: chunked\r\n\r\n", b"400 Bad Request", "de deux façons"),
        (b"POST /echo HTTP/1.1\r\nTransfer-Encoding: gzip\r\n\r\n", b"501 Not Implemented", "par morceaux (chunked)"),
        (b"POST /echo HTTP/1.1\r\nContent-Length: 20000000\r\n\r\n", b"413 Content Too Large", "Corps de plus de 16 Mo."),
        (b"POST /echo HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\nabc\r\n0\r\n\r\n", b"400 Bad Request", "Corps par morceaux illisible"),
        (b"GET /" + b"a" * 9000 + b" HTTP/1.1\r\n\r\n", b"414 URI Too Long", "Adresse de plus de 8 Ko."),
        (b"GET /bonjour HTTP/1.1\r\nX-Long: " + b"x" * 70000 + b"\r\n\r\n", b"431 Request Header Fields Too Large", "En-têtes de plus de 64 Ko."),
    ]
    for envoi, statut, raison in cas:
        reponse = banc.brut(envoi)
        assert reponse.startswith(b"HTTP/1.1 " + statut), (envoi[:60], reponse[:200])
        assert raison.encode("utf-8") in reponse and b"Connection: close\r\n" in reponse, (envoi[:60], reponse[:400])
    assert banc.demande("GET", "/bonjour")[0] == 200


def test_personne_ne_fait_attendre_les_autres(banc):
    """Une connexion ouverte d'avance, où rien n'est demandé (ce que font les navigateurs), ne retient pas la
    requête qui arrive par une autre ; pendant qu'une requête lente est traitée, les autres patientent sans se perdre."""
    muettes = [socket.create_connection(("127.0.0.1", banc.port), timeout=5) for _ in range(5)]
    debut = time.time()
    assert banc.demande("GET", "/bonjour")[0] == 200
    assert time.time() - debut < 0.5
    resultats = []
    fils = [threading.Thread(target=lambda c=chemin: resultats.append(banc.demande("GET", c)[3])) for chemin in ("/lent", "/bonjour", "/json", "/lent")]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    assert sorted(resultats) == sorted([b"enfin", b"enfin", "bonjour, été comme hiver".encode("utf-8"), b'{"tension": 12.4, "unite": "V"}'])
    for s in muettes:
        s.close()
    # Un client qui s'en va au milieu de sa requête, ou avant d'avoir lu sa réponse : le serveur n'en dit rien.
    s = socket.create_connection(("127.0.0.1", banc.port), timeout=5)
    s.sendall(b"POST /echo HTTP/1.1\r\nContent-Length: 1000\r\n\r\ndebut seulement")
    s.close()
    s = socket.create_connection(("127.0.0.1", banc.port), timeout=5)
    s.sendall(b"GET /gros HTTP/1.1\r\nHost: x\r\n\r\n")
    s.close()
    time.sleep(0.2)
    statut, _, _, corps, _ = banc.demande("GET", "/gros")
    assert statut == 200 and corps == motif(3000000)
    # Le délai de l'attente a passé plusieurs fois pendant tout cela, sans que rien n'en souffre.
    time.sleep(0.5)
    assert int(banc.demande("GET", "/attentes")[3]) >= 2


def test_trop_de_connexions(banc):
    """Au-delà de 64 connexions à la fois, les suivantes sont refusées poliment ; les autres servent toujours."""
    ouvertes = [socket.create_connection(("127.0.0.1", banc.port), timeout=5) for _ in range(64)]
    time.sleep(0.3)   # le temps que le serveur les accepte toutes
    reponse = banc.brut(b"GET /bonjour HTTP/1.1\r\nHost: x\r\n\r\n")
    assert reponse.startswith(b"HTTP/1.1 503 Service Unavailable") and "Trop de connexions à la fois".encode("utf-8") in reponse
    # Une des 64 sert comme si de rien n'était.
    ouvertes[10].sendall(b"GET /bonjour HTTP/1.1\r\nHost: x\r\n\r\n")
    assert ouvertes[10].recv(4096).startswith(b"HTTP/1.1 200 OK")
    for s in ouvertes:
        s.close()
    time.sleep(0.3)
    assert banc.demande("GET", "/bonjour")[0] == 200


def test_patiences(tmp_path):
    """Une connexion muette est fermée, une requête inachevée reçoit « 408 » : les patiences du serveur, ici raccourcies."""
    exe = compile_(tmp_path, "banc_presse", "-DFL_SERVE_IDLE_MS=700", "-DFL_SERVE_PARTIAL_MS=400")
    banc = Banc(exe, tmp_path)
    try:
        muette = socket.create_connection(("127.0.0.1", banc.port), timeout=5)
        debut = time.time()
        assert muette.recv(100) == b"" and 0.5 < time.time() - debut < 3.0   # fermée, sans un mot
        muette.close()
        debut = time.time()
        reponse = banc.brut(b"POST /echo HTTP/1.1\r\nContent-Length: 100\r\n\r\ncommence")
        assert reponse.startswith(b"HTTP/1.1 408 Request Timeout") and "Requête inachevée.".encode("utf-8") in reponse and 0.3 < time.time() - debut < 3.0
        # Une connexion gardée ouverte entre deux requêtes rapprochées n'est pas fermée pour autant.
        c = http.client.HTTPConnection("127.0.0.1", banc.port, timeout=10)
        for _ in range(4):
            c.request("GET", "/bonjour")
            assert c.getresponse().read() and True
            time.sleep(0.3)
        c.close()
    finally:
        code, out, err = banc.arrete()
    assert code == 0 and err == "", (out, err)


def test_sans_les_taches_et_sans_avertissement(tmp_path):
    """fl_serve.h se compile avec et sans les tâches (FLRT_TASKS), avec g++ et clang++, sans avertissement ; et le
    serveur d'un programme à tâches sert de même."""
    for compiler in ("g++", "clang++"):
        for flags in ((), ("-DFLRT_TASKS",)):
            r = subprocess.run([compiler, "-std=c++17", *WARNINGS, *flags, "-pthread", "-I", RESOURCES, "-fsyntax-only", SOURCES[0]], capture_output=True, text=True,
                               timeout=600)
            assert r.returncode == 0 and r.stderr == "", (compiler, flags, r.stderr[:4000])
    exe = compile_(tmp_path, "banc_taches", "-DFLRT_TASKS", *WARNINGS)
    banc = Banc(exe, tmp_path)
    try:
        assert banc.demande("GET", "/bonjour")[0] == 200 and banc.demande("GET", "/oubli")[0] == 404
        assert json.loads(banc.demande("POST", "/echo?voie=B", corps="x")[3])["voie"] == "B"
    finally:
        code, out, err = banc.arrete()
    assert code == 0 and err == "" and out.rstrip().endswith("fin"), (out, err)


def test_sans_faute_de_memoire_ni_course(tmp_path):
    """AddressSanitizer et UndefinedBehaviorSanitizer, puis ThreadSanitizer avec les tâches : aucun rapport."""
    for nom, flags in (("banc_asan", ("-fsanitize=address,undefined", "-fno-sanitize-recover=undefined")), ("banc_tsan", ("-fsanitize=thread", "-DFLRT_TASKS"))):
        dossier = tmp_path / nom
        dossier.mkdir()
        banc = Banc(compile_(dossier, nom, *flags), dossier)
        try:
            assert banc.demande("GET", "/bonjour")[0] == 200 and banc.demande("GET", "/oubli")[0] == 404 and banc.demande("GET", "/fichier")[0] == 200
            assert json.loads(banc.demande("POST", "/echo?voie=C", corps=motif(200000))[3].decode("utf-8", "replace"))["taille"] == 200000
            assert banc.brut(b"n'importe quoi\r\n\r\n").startswith(b"HTTP/1.1 400")
            assert banc.demande("GET", "/index.html")[0] == 200 and banc.demande("GET", "/deux")[0] == 200
            muette = socket.create_connection(("127.0.0.1", banc.port), timeout=5)
            assert banc.demande("GET", "/gros")[3] == motif(3000000)
            muette.close()
        finally:
            code, out, err = banc.arrete()
        assert code == 0 and err == "", (nom, out[-1500:], err[:4000])
