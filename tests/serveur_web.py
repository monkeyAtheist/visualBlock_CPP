"""Un serveur HTTP d'essai, pour les requêtes web des programmes générés (0.36).

Il sert, sur l'interface locale et sur un port que le système choisit, de quoi éprouver un client : des
réponses de toutes sortes (texte, JSON, octets, morceaux, compressées), des redirections, des statuts, des
lenteurs, des cookies, des identifiants, des dépôts de fichiers, et un écho qui dit ce qu'il a reçu.

    python3 tests/serveur_web.py                      # écrit « port N », puis sert jusqu'à la fin de son entrée
    python3 tests/serveur_web.py --https cert.pem cle.pem

Dans les tests : `with ServeurWeb() as s:` donne `s.port` et `s.base` (« http://127.0.0.1:N »).
"""
import base64
import gzip
import hashlib
import json
import socket
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


def motif(n):
    """n octets que l'on reconnaît : 0, 1, 2… 250, 0, 1…"""
    return bytes(i % 251 for i in range(n))


class Compteurs:
    def __init__(self):
        self.verrou = threading.Lock()
        self.connexions = 0
        self.requetes = 0
        self.journal = []   # (méthode, chemin) de chaque requête


class Gestionnaire(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ServeurDEssai/1.0"
    sys_version = ""

    def log_message(self, *args):   # pas de journal sur la sortie d'erreur
        pass

    def setup(self):
        super().setup()
        with self.server.compteurs.verrou:
            self.server.compteurs.connexions += 1

    # --- outils ---

    def corps_recu(self):
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            morceaux = []
            while True:
                ligne = self.rfile.readline().split(b";")[0].strip()
                taille = int(ligne or b"0", 16)
                if taille == 0:
                    while self.rfile.readline().strip():
                        pass
                    break
                morceaux.append(self.rfile.read(taille))
                self.rfile.readline()
            return b"".join(morceaux)
        return self.rfile.read(int(self.headers.get("Content-Length", "0") or "0"))

    def repond(self, code, corps=b"", type_="text/plain; charset=utf-8", entetes=(), longueur=True):
        if isinstance(corps, str):
            corps = corps.encode("utf-8")
        self.send_response(code)
        if type_:
            self.send_header("Content-Type", type_)
        for nom, valeur in entetes:
            self.send_header(nom, valeur)
        if longueur:
            self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    def repond_json(self, code, valeur, entetes=()):
        self.repond(code, json.dumps(valeur, ensure_ascii=False), "application/json", entetes)

    # --- les adresses ---

    def route(self):
        adresse = urlsplit(self.path)
        chemin = adresse.path
        question = parse_qs(adresse.query, keep_blank_values=True)
        un = lambda nom, defaut="": question.get(nom, [defaut])[0]
        corps = self.corps_recu()
        with self.server.compteurs.verrou:
            self.server.compteurs.requetes += 1
            self.server.compteurs.journal.append((self.command, self.path))
        if self.command == "OPTIONS" and chemin != "/echo":
            return self.repond(204, b"", None, [("Allow", "GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS")])

        if chemin == "/texte":
            return self.repond(200, "bonjour, été comme hiver\n")
        if chemin == "/json":
            return self.repond_json(200, {"mesure": 12.5, "unite": "V", "points": [1, 2, 3], "ok": True, "nom": "voie A"})
        if chemin == "/echo":
            return self.repond_json(200, {
                "methode": self.command, "chemin": chemin, "question": adresse.query,
                "entetes": {nom.lower(): valeur for nom, valeur in self.headers.items()},
                "corps": corps.decode("utf-8", "replace"), "taille": len(corps), "sha256": hashlib.sha256(corps).hexdigest()})
        if chemin.startswith("/statut/"):
            code = int(chemin.rsplit("/", 1)[1])
            if code in (204, 304):
                return self.repond(code, b"", None, longueur=False)
            return self.repond(code, "statut %d : %s" % (code, un("motif", "rien de plus à dire")))
        if chemin.startswith("/redirige/"):
            reste = int(chemin.rsplit("/", 1)[1])
            if reste <= 0:
                return self.repond(200, "arrivé")
            return self.repond(302, "par ici", entetes=[("Location", "/redirige/%d" % (reste - 1))])
        if chemin == "/redirige-vers":
            return self.repond(int(un("code", "302")), "par là", entetes=[("Location", un("vers", "/texte"))])
        if chemin == "/boucle":
            return self.repond(302, "encore", entetes=[("Location", "/boucle")])
        if chemin == "/lent":
            time.sleep(int(un("ms", "1000")) / 1000.0)
            return self.repond(200, "enfin")
        if chemin == "/lent-corps":
            tout = motif(int(un("n", "20000")))
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(tout)))
            self.end_headers()
            self.wfile.write(tout[:len(tout) // 2])
            self.wfile.flush()
            time.sleep(int(un("ms", "1000")) / 1000.0)
            self.wfile.write(tout[len(tout) // 2:])
            return None
        if chemin == "/muet":
            time.sleep(int(un("ms", "30000")) / 1000.0)
            self.close_connection = True
            return None
        if chemin == "/gros":
            return self.repond(200, motif(int(un("n", "1000000"))), "application/octet-stream")
        if chemin == "/morceaux":
            nombre, taille = int(un("n", "5")), int(un("taille", "1000"))
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            if self.command != "HEAD":
                tout = motif(nombre * taille)
                for k in range(nombre):
                    morceau = tout[k * taille:(k + 1) * taille]
                    self.wfile.write(b"%x\r\n" % len(morceau) + morceau + b"\r\n")
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
            return None
        if chemin == "/gzip":
            texte = ("texte compressé, ligne %d\n" * 200 % tuple(range(200))).encode("utf-8")
            if "gzip" in self.headers.get("Accept-Encoding", ""):
                return self.repond(200, gzip.compress(texte), "text/plain; charset=utf-8", [("Content-Encoding", "gzip")])
            return self.repond(200, texte)
        if chemin == "/cookie/pose":
            return self.repond(200, "posé", entetes=[("Set-Cookie", "%s=%s; Path=/" % (un("nom", "session"), un("valeur", "abc")))])
        if chemin == "/cookie/lit":
            return self.repond(200, self.headers.get("Cookie", ""))
        if chemin == "/latin1":
            return self.repond(200, "été à Noël, ça coûte 5 €".encode("cp1252"), "text/plain; charset=windows-1252")
        if chemin == "/latin1-sans-le-dire":
            return self.repond(200, "<html><body>été à Noël</body></html>".encode("latin-1"), "text/html")
        if chemin == "/octets":
            return self.repond(200, bytes([0, 255, 254, 1, 128, 10, 13, 0]), "application/octet-stream")
        if chemin == "/ferme":
            self.close_connection = True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return None
        if chemin == "/n-importe-quoi":
            self.wfile.write(b"ceci n'est pas du HTTP\r\n\r\n")
            self.close_connection = True
            return None
        if chemin == "/basic":
            attendu = "Basic " + base64.b64encode("jean:s€cret".encode("utf-8")).decode("ascii")
            if self.headers.get("Authorization") == attendu:
                return self.repond(200, "bienvenue jean")
            return self.repond(401, "identifiants demandés", entetes=[("WWW-Authenticate", 'Basic realm="essai"')])
        if chemin == "/jeton":
            if self.headers.get("Authorization") == "Bearer abc123":
                return self.repond(200, "jeton reconnu")
            return self.repond(401, "jeton demandé")
        if chemin == "/depot":
            return self.repond_json(201, self.depot(corps))
        if chemin == "/depot-motif":
            return self.repond_json(200, {"methode": self.command, "taille": len(corps), "motif": corps == motif(len(corps))})
        if chemin == "/doubles":
            return self.repond(200, "deux fois", entetes=[("X-Double", "a"), ("X-Double", "b"), ("X-Vide", "")])
        if chemin == "/compte":
            with self.server.compteurs.verrou:
                c = self.server.compteurs
                return self.repond_json(200, {"requetes": c.requetes, "connexions": c.connexions})
        if chemin == "/page":
            return self.repond(200, "<html><head><title>Banc n° 3</title></head><body><p>Tension : <b id=\"u\">12,4 V</b></p></body></html>",
                               "text/html; charset=utf-8")
        return self.repond(404, "rien à l'adresse %s" % chemin)

    def depot(self, corps):
        """Ce qui a été déposé : un corps brut, ou les champs et les fichiers d'un formulaire « multipart »."""
        type_ = self.headers.get("Content-Type", "")
        recu = {"methode": self.command, "type": type_, "taille": len(corps), "sha256": hashlib.sha256(corps).hexdigest()}
        if not type_.startswith("multipart/form-data"):
            return recu
        limite = type_.split("boundary=", 1)[1].strip('"').encode("ascii")
        recu["champs"], recu["fichiers"] = {}, {}
        for partie in corps.split(b"--" + limite)[1:-1]:
            tete, _, contenu = partie.partition(b"\r\n\r\n")
            contenu = contenu[:-2]   # la fin de ligne qui précède la limite suivante
            entetes = {}
            for ligne in tete.decode("utf-8").split("\r\n"):
                if ":" in ligne:
                    nom, valeur = ligne.split(":", 1)
                    entetes[nom.strip().lower()] = valeur.strip()
            disposition = entetes.get("content-disposition", "")
            nom = disposition.split('name="', 1)[1].split('"', 1)[0] if 'name="' in disposition else ""
            if 'filename="' in disposition:
                recu["fichiers"][nom] = {"nom": disposition.split('filename="', 1)[1].rsplit('"', 1)[0], "taille": len(contenu),
                                         "sha256": hashlib.sha256(contenu).hexdigest(), "type": entetes.get("content-type", "")}
            else:
                recu["champs"][nom] = contenu.decode("utf-8", "replace")
        return recu

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = route


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def handle_error(self, request, client_address):   # un client parti en cours de route : rien à en dire
        pass


class ServeurWeb:
    """Le serveur d'essai, dans un fil du test. cert et cle : il parle alors HTTPS, avec ce certificat."""

    def __init__(self, cert=None, cle=None):
        self.serveur = Serveur(("127.0.0.1", 0), Gestionnaire)
        self.serveur.compteurs = Compteurs()
        self.https = bool(cert)
        if cert:
            contexte = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            contexte.load_cert_chain(cert, cle)
            self.serveur.socket = contexte.wrap_socket(self.serveur.socket, server_side=True)
        self.port = self.serveur.server_address[1]
        self.base = "%s://127.0.0.1:%d" % ("https" if cert else "http", self.port)
        self.fil = threading.Thread(target=self.serveur.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)

    def __enter__(self):
        self.fil.start()
        return self

    def __exit__(self, *exc):
        self.serveur.shutdown()
        self.serveur.server_close()

    @property
    def compteurs(self):
        return self.serveur.compteurs

    def journal(self):
        with self.compteurs.verrou:
            return list(self.compteurs.journal)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    cert = cle = None
    if arguments[:1] == ["--https"]:
        cert, cle = arguments[1], arguments[2]
    with ServeurWeb(cert, cle) as s:
        print("port %d" % s.port, flush=True)
        sys.stdin.read()   # jusqu'à ce que qui l'a lancé ferme son entrée
